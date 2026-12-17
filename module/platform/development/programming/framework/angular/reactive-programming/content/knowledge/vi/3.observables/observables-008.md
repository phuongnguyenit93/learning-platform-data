# Phân biệt Observable với Promise, iterable và callback

Trong Angular, cùng một nhu cầu “nhận dữ liệu” có thể được biểu diễn bằng nhiều cơ chế JavaScript/TypeScript: một **callback** được gọi khi có sự kiện, một **Promise** trả kết quả bất đồng bộ, một **iterable** cho phép duyệt tuần tự các phần tử, hoặc một **Observable** tạo luồng thông báo theo thời gian. Bốn cơ chế đều có cách chuyển dữ liệu từ nơi sản xuất sang nơi sử dụng, nhưng khác nhau ở **ai chủ động yêu cầu giá trị, khi nào công việc bắt đầu, có bao nhiêu giá trị, khi nào kết thúc và cách giải phóng tài nguyên**.

Bài này thuộc chương **Observable** của module **ANGULAR_REACTIVE_PROGRAMMING**. Trong phạm vi tổ chức trạng thái và luồng sự kiện với **Signals, RxJS và NgRx**, việc phân biệt các cơ chế trên giúp kết hợp dữ liệu đồng bộ và bất đồng bộ, chọn cách đăng ký/hủy thích hợp, tránh kết quả HTTP cũ ghi đè kết quả mới, đồng thời kiểm thử chính xác các chuyển đổi trạng thái.

Sau khi học, bạn có thể:

- Phân biệt **Promise**, **iterable**, **callback**, **Observable** và biến thể **AsyncIterable** bằng mô hình thực thi cụ thể.
- Giải thích sự khác nhau giữa **pull** (bên nhận yêu cầu giá trị) và **push** (bên phát chủ động gửi giá trị).
- Xác định lúc nào một Observable bắt đầu chạy, cách nó phát **next**, **error**, **complete** và tác dụng thật sự của **unsubscribe**.
- Nhận diện hai loại Observable **cold** và **hot**, không đánh đồng chúng với “đồng bộ” và “bất đồng bộ”.
- Chuyển đổi giữa các cơ chế khi cần, hiểu giới hạn về hủy yêu cầu và mất thông tin.
- Chọn đúng cơ chế trong Angular: **HttpClient**, sự kiện giao diện, tìm kiếm, state bằng **Signals** và side effect bằng **RxJS/NgRx**.

## 1. Bức tranh tổng quan: một giá trị hay một luồng?

Giả sử ứng dụng quản lý các khóa học có bốn hoạt động:

1. Đọc ba khóa học đã có sẵn trong một mảng.
2. Gọi API để lấy thông tin một khóa học.
3. Theo dõi mỗi lần người dùng nhập ký tự vào ô tìm kiếm.
4. Tìm kiếm lại khi bộ lọc thay đổi và chỉ chấp nhận kết quả của yêu cầu mới nhất.

Mảng có thể được duyệt bằng **iterable**. Một API bất đồng bộ trong JavaScript thuần thường được sử dụng qua **Promise**. Sự kiện nhập liệu của DOM vốn dựa trên **callback/listener**. Trong Angular, một luồng tìm kiếm gồm nhiều sự kiện, nhiều yêu cầu HTTP, hủy yêu cầu cũ và kết quả mới thường được diễn đạt thuận tiện bằng **Observable** cùng các toán tử RxJS.

Điều này không có nghĩa Observable luôn tốt hơn các cơ chế khác. Chúng có **hợp đồng thực thi** khác nhau; lựa chọn phụ thuộc vào hợp đồng cần biểu diễn.

| Tiêu chí | Callback | Promise | Iterable | Observable |
| --- | --- | --- | --- | --- |
| Cách bên nhận lấy giá trị | Đăng ký/truyền hàm để bên phát gọi | Gắn **then/catch** hoặc **await** | Gọi **next()**, thường qua **for...of** | Gọi **subscribe()**, nhận **next/error/complete** |
| Chiều điều khiển chính | Bên phát gọi lại: **push** | Bên phát quyết định kết quả cuối: **push một kết quả** | Bên duyệt yêu cầu từng phần tử: **pull** | Bên phát gửi thông báo: **push** |
| Số giá trị trong một lượt sử dụng | Một hoặc nhiều, tùy API | Một kết quả fulfilled hoặc một lý do rejected | Không, một hoặc nhiều phần tử | Không, một hoặc nhiều lần **next** |
| Thời điểm chạy | Theo cách API được gọi/đăng ký | Executor của **new Promise** chạy ngay khi tạo; công việc đã khởi động không chờ **then** | Tùy iterable; iterator/generator có thể tạo giá trị theo từng lần **next** | **Cold** thường bắt đầu khi subscribe; **hot** có thể đã chạy từ trước |
| Kết thúc | Do quy ước của API | Settled: fulfilled/rejected một lần | **done: true** hoặc lỗi khi duyệt | **complete** hoặc **error**; có thể không kết thúc |
| Lỗi | Theo quy ước: callback lỗi, throw, sự kiện lỗi... | Rejection; **catch/try...catch** | **throw** trong quá trình duyệt | Kênh **error**, hoặc chuyển lỗi thành giá trị bằng toán tử |
| Dừng/giải phóng | Phụ thuộc API: **removeEventListener**, hàm cleanup... | Bản thân Promise không có **cancel()** chuẩn | Có thể dừng duyệt; iterator có thể hỗ trợ **return()** | **unsubscribe()** thực thi teardown nếu nguồn cung cấp |
| Điển hình trong Angular | DOM/event hoặc API truyền callback | **async/await**, API trả Promise | Duyệt collection trong xử lý đồng bộ | **HttpClient**, router events, form changes, luồng tương tác |

**AsyncIterable** là một biến thể quan trọng của iterable: bên nhận vẫn chủ động gọi **next()**, nhưng mỗi lần nhận kết quả thông qua Promise, thường bằng **for await...of**. Nó có thể cung cấp nhiều giá trị bất đồng bộ mà vẫn giữ mô hình **pull**. Vì vậy, “nhiều giá trị bất đồng bộ” không phải đặc điểm chỉ Observable mới có.

## 2. Callback: lời gọi ngược theo hợp đồng riêng

Callback là một **hàm được chuyển vào nơi khác để nơi đó gọi khi thích hợp**. Ví dụ, một nút bấm sử dụng listener:

~~~typescript
const button = document.querySelector<HTMLButtonElement>('#search');

if (button) {
  const onClick = () => console.log('Người dùng bấm tìm kiếm');

  button.addEventListener('click', onClick);

  // Khi không còn cần theo dõi:
  button.removeEventListener('click', onClick);
}
~~~

Lệnh **addEventListener** đăng ký hàm. Mỗi lần có sự kiện, trình duyệt gọi **onClick**; callback này có thể chạy nhiều lần. Để dọn tài nguyên, phải giữ tham chiếu hàm và gọi **removeEventListener** tương ứng.

Một callback khác chỉ được gọi đúng một lần, chẳng hạn hàm nhận kết quả sau một phép tính bất đồng bộ:

~~~typescript
function loadName(
  id: number,
  done: (error: Error | null, name?: string) => void,
): void {
  setTimeout(() => {
    if (id <= 0) {
      done(new Error('id không hợp lệ'));
      return;
    }

    done(null, 'Khóa học ' + id);
  }, 100);
}

loadName(7, (error, name) => {
  if (error) {
    console.error(error.message);
    return;
  }

  console.log(name);
});
~~~

Cả hai ví dụ đều là callback nhưng **không chia sẻ một giao thức chung** về lỗi, hoàn tất hay hủy. Một API dùng tham số **(error, value)**, API khác dùng hai hàm **onSuccess/onError**, API khác chỉ gửi event. Nếu cần phối hợp nhiều nguồn callback, lập trình viên phải tự định nghĩa trình tự và vòng đời.

Callback cũng có thể nhận giá trị đồng bộ: “callback” **không đồng nghĩa với bất đồng bộ**. Ví dụ, **[1, 2].forEach(value => console.log(value))** gọi callback ngay khi duyệt mảng.

**Khi dùng callback:** khi API đòi listener/hàm xử lý, hoặc khi một thao tác nhỏ cần truyền hành vi vào hàm. Nếu cần ghép nhiều sự kiện, điều tiết tốc độ, xử lý lỗi và dọn đăng ký thống nhất, Observable thường giúp biểu diễn luồng thuận tiện hơn.

## 3. Promise: một kết quả bất đồng bộ

Promise là một đối tượng biểu diễn kết quả sẽ được **fulfilled** với một giá trị hoặc **rejected** với một lý do. Khi đã settled, Promise giữ kết quả đó; nhiều nơi gọi **then** sẽ cùng quan sát một kết quả, không tự chạy lại tác vụ.

~~~typescript
const namePromise = new Promise<string>((resolve) => {
  console.log('A: bắt đầu công việc');
  setTimeout(() => resolve('Angular'), 100);
});

console.log('B: Promise đã được tạo');

namePromise.then((name) => {
  console.log('C: kết quả', name);
});
~~~

**A** xuất hiện trước **B**: executor truyền vào **new Promise(...)** chạy ngay khi đối tượng được tạo. Kết quả **C** chỉ xuất hiện sau khi Promise hoàn tất và callback **then** được lên lịch.

Một đặc điểm khác: callback của **then** được chạy như **microtask**, ngay cả khi Promise đã fulfilled:

~~~typescript
console.log('1');
Promise.resolve('2').then(console.log);
console.log('3');

// Thứ tự: 1, 3, 2
~~~

Với Promise, **await** giúp đọc mã tuần tự hơn:

~~~typescript
async function getCourseTitle(id: number): Promise<string> {
  const response = await fetch('/api/courses/' + id);

  if (!response.ok) {
    throw new Error('HTTP ' + response.status);
  }

  const course = (await response.json()) as { title: string };
  return course.title;
}

try {
  const title = await getCourseTitle(7);
  console.log(title);
} catch (error) {
  console.error('Không tải được khóa học', error);
}
~~~

Hàm **async** luôn trả Promise. Phần thân của nó bắt đầu thực thi khi **gọi hàm**, rồi tạm dừng ở **await** nếu cần; không chờ đến khi có người gắn **then**.

### Promise có hủy được không?

**Promise không định nghĩa thao tác cancel chuẩn**. Sau khi gọi **fetch**, bỏ qua Promise hoặc không gắn **then** không có nghĩa yêu cầu mạng tự ngừng. Một số API có **cơ chế hủy riêng**, ví dụ **AbortController**:

~~~typescript
const controller = new AbortController();

const request = fetch('/api/courses', {
  signal: controller.signal,
});

// Khi không còn cần kết quả:
controller.abort();

request.catch((error) => {
  if ((error as Error).name === 'AbortError') {
    console.log('Yêu cầu đã bị hủy');
    return;
  }
  console.error(error);
});
~~~

Ở đây, **AbortController** yêu cầu **fetch** dừng; không phải Promise tự hủy. Việc công việc bên server đã chạy có bị đảo ngược hay không là chuyện khác.

**Khi dùng Promise:** một tác vụ bất đồng bộ có một kết quả, ví dụ xác nhận một thao tác, đọc một cấu hình, hoặc sử dụng thư viện chỉ cung cấp Promise. Trong Angular, Promise vẫn hữu ích, nhưng việc chuyển mọi Observable thành Promise có thể làm mất khả năng nhận nhiều giá trị và điều khiển vòng đời đăng ký.

## 4. Iterable: bên nhận kéo từng giá trị

Một đối tượng **iterable** triển khai **Symbol.iterator** để trả về một iterator. Iterator có phương thức **next()** trả đối tượng dạng **{ value, done }**. Lệnh **for...of** gọi **next()** để lấy lần lượt các phần tử.

~~~typescript
const courses = ['Angular', 'RxJS', 'NgRx'];

for (const course of courses) {
  console.log(course);
}
~~~

Mảng là iterable; các phần tử đã nằm trong bộ nhớ. Nhưng generator có thể tạo phần tử khi được yêu cầu:

~~~typescript
function* courseIds(): Generator<number> {
  console.log('Bắt đầu generator');
  yield 101;
  console.log('Sau phần tử 101');
  yield 102;
}

const iterator = courseIds();

console.log('A: generator đã được tạo');
console.log(iterator.next()); // value: 101, done: false
console.log(iterator.next()); // value: 102, done: false
console.log(iterator.next()); // value: undefined, done: true
~~~

Trong ví dụ, khi chỉ gọi **courseIds()**, thân generator chưa chạy. Mỗi lần **next()** kéo thêm một giá trị. Khác biệt cốt lõi với Observable là **người duyệt điều khiển thời điểm yêu cầu giá trị kế tiếp**.

Một iterator có thể kết thúc tự nhiên hoặc bị dừng sớm:

~~~typescript
function* numbers() {
  try {
    yield 1;
    yield 2;
    yield 3;
  } finally {
    console.log('Đã dọn generator');
  }
}

for (const value of numbers()) {
  console.log(value);
  if (value === 2) break;
}
~~~

Lệnh **break** khiến **for...of** gọi cơ chế **return()** của iterator khi có, nhờ vậy **finally** của generator chạy. Tuy nhiên, không phải mọi iterable đều sở hữu tài nguyên phải dọn; khả năng dừng một nguồn dữ liệu phụ thuộc cách iterator được triển khai.

### AsyncIterable: kéo dữ liệu, nhưng chờ bất đồng bộ

Khi nguồn có thể cung cấp từng phần tử sau một khoảng chờ, JavaScript hỗ trợ **AsyncIterable**:

~~~typescript
async function* progress(): AsyncGenerator<number> {
  yield 10;

  await new Promise<void>((resolve) => {
    setTimeout(resolve, 100);
  });

  yield 50;
  yield 100;
}

async function showProgress() {
  for await (const percent of progress()) {
    console.log(percent + '%');
  }
}

void showProgress();
~~~

**for await...of** đợi mỗi lần **next()** của async iterator. Dù dữ liệu đến bất đồng bộ, bên nhận vẫn quyết định khi nào yêu cầu giá trị tiếp theo. Điều này phù hợp với đọc luồng tuần tự và mô hình backpressure theo tốc độ tiêu thụ. Việc dừng sớm có thể gọi **return()**; khả năng hủy hoạt động bên dưới vẫn phụ thuộc vào nguồn.

**Khi dùng iterable/AsyncIterable:** khi người nhận cần điều khiển vòng duyệt, xử lý tuần tự, tạo dữ liệu theo yêu cầu hoặc đọc từng phần theo tốc độ tiêu thụ. Trong Angular, iterable phù hợp với tập dữ liệu để render; Observable phù hợp hơn khi phải phản ứng liên tục với các sự kiện đẩy tới từ nhiều nguồn.

## 5. Observable: luồng thông báo với vòng đời rõ ràng

Một **Observable<T>** trong RxJS là mô hình nguồn phát **0, 1 hoặc nhiều giá trị** theo thời gian. Bên tiêu thụ gọi **subscribe()** với một **Observer** (hoặc các callback tương đương) để nhận ba loại thông báo:

- **next(value)**: có thêm một giá trị; có thể diễn ra nhiều lần.
- **error(reason)**: nguồn kết thúc vì lỗi; sau đó không còn **next** hay **complete**.
- **complete()**: nguồn kết thúc bình thường; sau đó không còn giá trị mới.

Ngoài kết thúc bình thường/lỗi, người tiêu thụ có thể **unsubscribe()** để ngừng quan sát và yêu cầu thực hiện phần dọn tài nguyên (**teardown**). **Unsubscribe không phát thông báo complete**.

~~~typescript
import { Observable } from 'rxjs';

const ticks$ = new Observable<number>((subscriber) => {
  let value = 0;

  console.log('Đăng ký: bắt đầu timer');

  const timerId = setInterval(() => {
    subscriber.next(++value);
  }, 1000);

  return () => {
    clearInterval(timerId);
    console.log('Hủy đăng ký: dọn timer');
  };
});

const subscription = ticks$.subscribe({
  next: (value) => console.log('Tick:', value),
  error: (error) => console.error('Lỗi:', error),
  complete: () => console.log('Đã hoàn tất'),
});

// Ví dụ: ở một sự kiện khác, khi không cần theo dõi:
subscription.unsubscribe();
~~~

Đoạn Observable trên bắt đầu timer khi **subscribe**; trả về teardown để **unsubscribe** dọn timer. Vì không gọi **complete()**, timer có thể chạy liên tục cho tới khi bị hủy. Các hàm dọn tài nguyên cần đặt ở nguồn nếu nguồn sử dụng timer, listener, socket hoặc request có thể hủy.

**Quan trọng:** Observable không tự tạo luồng chạy riêng, không tự bất đồng bộ và cũng không bảo đảm mọi nguồn đều hủy được công việc ở bên ngoài. Nó cung cấp **giao thức đăng ký và thông báo**; hành vi cụ thể phụ thuộc nguồn.

### Observable có thể phát đồng bộ

~~~typescript
import { of } from 'rxjs';

console.log('A');

of(10, 20).subscribe((value) => {
  console.log('Giá trị:', value);
});

console.log('B');

// Thứ tự: A, Giá trị: 10, Giá trị: 20, B
~~~

**of(10, 20)** phát đồng bộ ngay trong lúc gọi **subscribe**. Trái với Promise, callback **next** của Observable không mặc định chạy trong microtask. Một Observable khác, chẳng hạn timer hoặc HTTP, sẽ phát bất đồng bộ. Các **scheduler** của RxJS cũng có thể thay đổi thời điểm phát.

### Observable có thể hoàn tất hoặc không hoàn tất

~~~typescript
import { EMPTY, interval, of, take } from 'rxjs';

EMPTY.subscribe({ complete: () => console.log('Không có giá trị') });

of('A').subscribe({
  next: console.log,
  complete: () => console.log('Hoàn tất sau một giá trị'),
});

interval(1000).pipe(take(3)).subscribe({
  next: console.log,
  complete: () => console.log('Hoàn tất sau ba giá trị'),
});
~~~

**EMPTY** phát **0 next rồi complete**. **of('A')** phát **1 next rồi complete**. **interval(...).pipe(take(3))** phát **3 next rồi complete**. Một **interval** không có cơ chế giới hạn sẽ không tự hoàn tất.

Tính “0 hoặc nhiều giá trị” là khác biệt lớn với Promise; nhưng để biết khi nào đợi dữ liệu và lúc nào giải phóng tài nguyên, ta phải đọc cả **điều kiện complete** và **teardown**.

## 6. Cold và hot: hai nguồn Observable khác nhau

Mệnh đề “Observable chỉ chạy khi subscribe” **đúng với Observable cold nhưng không đúng cho mọi Observable**.

### Cold: mỗi lần đăng ký có thể bắt đầu công việc riêng

~~~typescript
import { Observable } from 'rxjs';

let runs = 0;

const cold$ = new Observable<number>((subscriber) => {
  runs++;
  subscriber.next(runs);
  subscriber.complete();
});

console.log(runs); // 0: chưa có subscriber

cold$.subscribe((value) => console.log('Người A:', value)); // 1
cold$.subscribe((value) => console.log('Người B:', value)); // 2
~~~

Mỗi subscription chạy lại phần tạo nguồn. Với **HttpClient** ở chế độ nhận body HTTP thông thường, Observable thường là cold: **mỗi lần subscribe có thể phát một request HTTP mới**. Vì vậy, hai **subscribe** độc lập vào cùng HTTP Observable có thể tạo hai request.

### Hot: nguồn có thể phát độc lập với từng subscriber

~~~typescript
import { Subject } from 'rxjs';

const updates$ = new Subject<number>();

updates$.next(1); // Chưa có subscriber nên không ai nhận giá trị này.

const a = updates$.subscribe((value) => console.log('A:', value));

updates$.next(2); // A nhận 2.

const b = updates$.subscribe((value) => console.log('B:', value));

updates$.next(3); // A và B đều nhận 3.

a.unsubscribe();
b.unsubscribe();
~~~

**Subject** vừa là Observer vừa là Observable, có thể phát tới nhiều subscriber đang lắng nghe. Subscriber đến sau **không tự nhận các giá trị Subject đã phát trước đó**. Nếu cần lưu/phát lại trạng thái gần nhất, phải chọn cấu trúc phù hợp, ví dụ **BehaviorSubject**, **ReplaySubject** hoặc một Signal lưu state.

Một Observable lấy từ **fromEvent** thường có hành vi quan sát sự kiện bên ngoài: sự kiện của DOM có thể xảy ra trước khi người dùng subscribe. Observable wrapper có thể chỉ thêm listener lúc subscribe, nhưng nguồn sự kiện là hệ thống đang hoạt động độc lập. Cần phân biệt **sự kiện vốn có sẵn bên ngoài** với **subscription tạo công việc mới**.

Tính **hot/cold** độc lập với **sync/async**: cold có thể phát đồng bộ (như **of**), hot có thể phát bất đồng bộ (như sự kiện chuột). Khi cần chia sẻ một request cold cho nhiều người nhận, có thể dùng toán tử chia sẻ như **shareReplay**; phải xác định rõ chiến lược cache, **refCount**, thời gian sống dữ liệu và lúc cần làm mới.

## 7. Trực quan hóa bốn cơ chế bằng dòng thời gian

~~~text
Thời gian →
Callback DOM:
    đăng ký listener ── click ──── click ─────────── click ── hủy listener
                         │          │                 │
                         ▼          ▼                 ▼
                       callback   callback          callback

Promise:
    tạo/gọi tác vụ ────────────────── fulfilled(value)
                                           │
                                           └── then/await: một kết quả

Iterable/generator:
    tạo iterator ─ next() ─ next() ─ next() ─ done
                      │        │        │
                    value 1  value 2  value 3
                  (bên duyệt kéo từng giá trị)

Observable cold:
    tạo mô tả ─ subscribe() ─ next ─ next ─ next ─ unsubscribe()
                   │                                │
                   └── bắt đầu nguồn                 └── teardown
~~~

Sơ đồ cho thấy sự khác nhau giữa **nguồn có thể đã chạy trước khi người nhận quan tâm** và **nguồn được tạo cho từng lượt đăng ký**. Với iterable, bên tiêu thụ gọi **next** khi muốn phần tử tiếp theo; với Observable, bên phát chủ động đẩy thông báo sau khi được đăng ký.

Observable không có cơ chế backpressure tổng quát ngay trong giao thức **subscribe**. Nếu nguồn phát nhanh hơn người tiêu thụ xử lý, ứng dụng thường cần **debounceTime**, **throttleTime**, **buffer**, **sample**, giới hạn tải hoặc một cấu trúc khác. AsyncIterable có sẵn nhịp tiêu thụ tuần tự qua **await next()**, nhưng khả năng hạn chế nguồn thực sự vẫn tùy cách nguồn được cài đặt.

## 8. Chuyển đổi giữa các cơ chế: được gì, mất gì?

RxJS cung cấp các hàm để kết nối các giao thức. Chuyển đổi giúp tích hợp, nhưng **không tự bổ sung tính năng mà nguồn gốc không có**.

### 8.1. Promise → Observable

~~~typescript
import { defer, from } from 'rxjs';

const started = fetch('/api/courses');

// Request bắt đầu ngay ở câu lệnh fetch phía trên.
const alreadyStarted$ = from(started);

// Với defer, mỗi lần subscribe mới gọi fetch và tạo request mới.
const onSubscription$ = defer(() => from(fetch('/api/courses')));
~~~

**from(promise)** đưa kết quả Promise vào Observable: một **next** khi fulfilled rồi **complete**, hoặc **error** khi rejected. Nó **không khiến Promise đã chạy trở nên lazy**, và **unsubscribe khỏi from(Promise) không tự hủy công việc Promise**. **defer** chỉ hoãn việc *tạo* Promise đến lúc subscribe; muốn abort một request đã bắt đầu vẫn phải dùng cơ chế hủy của nguồn (hoặc nguồn Observable được viết để hỗ trợ teardown).

Với **fetch**, khi cần hủy theo subscription, có thể gắn **AbortController** vào teardown:

~~~typescript
import { Observable } from 'rxjs';

function fetchJson$<T>(url: string): Observable<T> {
  return new Observable<T>((subscriber) => {
    const controller = new AbortController();

    fetch(url, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) {
          throw new Error('HTTP ' + response.status);
        }
        return response.json() as Promise<T>;
      })
      .then((data) => {
        if (subscriber.closed) return;
        subscriber.next(data);
        subscriber.complete();
      })
      .catch((error) => {
        if (!subscriber.closed) {
          subscriber.error(error);
        }
      });

    // RxJS gọi hàm này khi unsubscribe/complete/error.
    return () => controller.abort();
  });
}
~~~

Đây là ví dụ về cách **kết nối vòng đời Observable với khả năng hủy của API gốc**, không phải yêu cầu phải tự viết lại **HttpClient**. Trong Angular, nên dùng **HttpClient** cho HTTP vì nó đã tích hợp việc hủy yêu cầu khi subscription bị hủy ở phía client.

### 8.2. Iterable → Observable

~~~typescript
import { defer, from } from 'rxjs';

const list$ = from([10, 20, 30]);

list$.subscribe(console.log); // 10, 20, 30 (đồng bộ)

function* createIds() {
  yield 1;
  yield 2;
}

// Mỗi subscription tạo generator mới.
const freshIds$ = defer(() => from(createIds()));
~~~

**from(iterable)** duyệt iterable để phát **next** rồi **complete**. Với mảng có thể duyệt lại, nhiều subscription đều nhận các phần tử. Với **generator iterator** là đối tượng chỉ duyệt một lượt, nếu tạo iterator *bên ngoài* rồi truyền vào **from**, subscription sau có thể gặp iterator đã cạn. Dùng **defer(() => from(createIds()))** khi cần tạo iterable mới cho từng subscription.

### 8.3. Callback/event → Observable

~~~typescript
import { fromEvent, map } from 'rxjs';

const input = document.querySelector<HTMLInputElement>('#search');

if (input) {
  const keywords$ = fromEvent<Event>(input, 'input').pipe(
    map(() => input.value),
  );

  const subscription = keywords$.subscribe((keyword) => {
    console.log('Người dùng nhập:', keyword);
  });

  // Ở thời điểm màn hình không còn cần nguồn sự kiện:
  subscription.unsubscribe();
}
~~~

**fromEvent** đăng ký listener khi có subscriber và gỡ listener khi subscription tương ứng bị hủy. Nó biến callback DOM thành luồng có thể dùng **map**, **filter**, **debounceTime**, **switchMap** và những toán tử khác.

Với API callback do bạn tự viết, cũng có thể bọc bằng **new Observable** rồi trả hàm gỡ listener:

~~~typescript
import { Observable } from 'rxjs';

function watchCounter(
  onCount: (count: number) => void,
): () => void {
  let value = 0;
  const id = setInterval(() => onCount(++value), 1000);
  return () => clearInterval(id);
}

const count$ = new Observable<number>((subscriber) =>
  watchCounter((value) => subscriber.next(value)),
);
~~~

Nếu API callback gốc không cung cấp cách tháo đăng ký, Observable wrapper không thể tự hủy tác vụ thực sự; nó chỉ có thể ngừng chuyển thông báo cho subscriber đã đóng, trừ khi API có cơ chế khác.

### 8.4. Observable → Promise

~~~typescript
import { firstValueFrom, interval, lastValueFrom, of, take } from 'rxjs';

const first = await firstValueFrom(of(10, 20, 30)); // 10
const last = await lastValueFrom(of(10, 20, 30));   // 30

const threeTicks = interval(1000).pipe(take(3));
const lastTick = await lastValueFrom(threeTicks); // 2
~~~

- **firstValueFrom** resolve với giá trị **next** đầu tiên và hủy subscription sau khi nhận; nếu Observable complete mà không phát giá trị, mặc định Promise bị reject với **EmptyError** (trừ khi cung cấp giá trị mặc định).
- **lastValueFrom** đợi **complete** để trả giá trị cuối; nếu nguồn không bao giờ complete, Promise có thể chờ mãi.
- Cả hai chỉ giữ **một** giá trị trong khi Observable gốc có thể có nhiều giá trị. Khi chuyển, bạn bỏ đi hợp đồng “nhận liên tục”.
- Nếu nguồn lỗi trước khi giá trị cần thiết có mặt, Promise sẽ reject.

**Không dùng lastValueFrom trực tiếp với luồng sự kiện vô hạn** như **valueChanges** hoặc **interval** không giới hạn. Nếu thực sự cần Promise, đặt giới hạn bằng **take(1)**, **timeout**, hoặc điều kiện hoàn tất phù hợp.

## 9. Ví dụ Angular: tìm kiếm và hủy kết quả cũ

Đây là trường hợp Observable giải quyết vấn đề mà một Promise đơn lẻ không mô hình hóa hết: người dùng nhập liên tục, mỗi lần nhập tạo một ý định mới, yêu cầu cũ cần nhường chỗ cho yêu cầu mới.

Giả sử API trả **Product[]**. Màn hình có bốn trạng thái hiển thị: **idle**, **loading**, **success/empty** và **error**. **Signal** lưu trạng thái đồng bộ cho template; **Subject** nhận các sự kiện người dùng; **switchMap** liên kết sự kiện với HTTP. Ví dụ sử dụng một component Angular standalone và cần cấu hình **provideHttpClient()** ở ứng dụng.

~~~typescript
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  Subject,
  catchError,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
  timer,
} from 'rxjs';

type Product = {
  id: number;
  name: string;
};

type ViewState =
  | { status: 'idle' }
  | { status: 'loading'; query: string }
  | { status: 'success'; query: string; items: readonly Product[] }
  | { status: 'empty'; query: string }
  | { status: 'error'; query: string; message: string };

@Component({
  standalone: true,
  selector: 'app-product-search',
  templateUrl: './product-search.html',
})
export class ProductSearchComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);
  private readonly queries = new Subject<string>();

  readonly state = signal<ViewState>({ status: 'idle' });

  constructor() {
    this.queries.pipe(
      map((query) => query.trim()),
      distinctUntilChanged(),
      switchMap((query) =>
        timer(300).pipe(
          switchMap(() =>
            this.http.get<Product[]>('/api/products', {
              params: { q: query },
            }).pipe(
              map((items): ViewState =>
                items.length > 0
                  ? { status: 'success', query, items }
                  : { status: 'empty', query },
              ),
              catchError(() =>
                of<ViewState>({
                  status: 'error',
                  query,
                  message: 'Không tải được sản phẩm.',
                }),
              ),
            ),
          ),
          startWith({ status: 'loading', query } as ViewState),
        ),
      ),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe((nextState) => this.state.set(nextState));
  }

  onQueryChange(query: string): void {
    this.queries.next(query);
  }
}
~~~

Template có thể đọc **state()** để vẽ giao diện:

~~~html
<label for="keyword">Tìm sản phẩm</label>
<input
  id="keyword"
  #keyword
  type="search"
  (input)="onQueryChange(keyword.value)"
/>

@let view = state();

@switch (view.status) {
  @case ('idle') {
    <p>Nhập từ khóa để tìm.</p>
  }
  @case ('loading') {
    <p role="status">Đang tìm kiếm...</p>
  }
  @case ('success') {
    <ul>
      @for (item of view.items; track item.id) {
        <li>{{ item.name }}</li>
      }
    </ul>
  }
  @case ('empty') {
    <p>Không có kết quả phù hợp.</p>
  }
  @case ('error') {
    <p role="alert">{{ view.message }}</p>
  }
}
~~~

### Vì sao kết hợp như vậy?

1. **(input)** trên DOM là sự kiện callback. Component chuyển dữ liệu thô thành sự kiện **queries.next(query)**.
2. **Subject** biến nhiều lần nhập thành một Observable để áp dụng toán tử.
3. **distinctUntilChanged** bỏ các truy vấn trùng nhau liên tiếp. **timer(300)** trì hoãn lúc gọi HTTP; vì timer nằm **bên trong switchMap theo ý định nhập**, ngay khi có truy vấn khác, chuỗi chờ và HTTP của truy vấn trước được hủy đăng ký.
4. **startWith** phát trạng thái **loading** cho truy vấn hiện tại ngay khi luồng con được đăng ký.
5. **HttpClient.get** cung cấp Observable HTTP; ở chế độ nhận response body thông thường, nó phát kết quả và hoàn tất. **switchMap** đảm bảo kết quả yêu cầu cũ không tiếp tục cập nhật state sau khi đã chuyển sang truy vấn mới.
6. **catchError** nằm trong luồng HTTP: lỗi được chuyển thành một trạng thái **error**, trong khi Observable nhận truy vấn vẫn còn hoạt động.
7. **takeUntilDestroyed** tự dọn subscription gốc khi component bị hủy.
8. **Signal** cung cấp state hiện tại cho template; template chỉ cần đọc một nguồn trạng thái, không cần tự đăng ký HTTP.

Ví dụ này coi mỗi lần nhập là **thay thế toàn bộ truy vấn**. Khi cần **retry** cùng từ khóa, **refresh** dữ liệu đang hiển thị, hoặc giữ kết quả cũ trong lúc refresh, hãy mô hình hóa thêm **loại ý định** và **snapshot dữ liệu**, thay vì dựa vào **distinctUntilChanged** để phát lại từ khóa y hệt.

**Giới hạn của hủy HTTP:** hủy subscription có thể yêu cầu client dừng HTTP, nhưng không đảm bảo server đảo ngược một tác vụ đã nhận. Do đó, **switchMap** phù hợp với **GET tìm kiếm mà kết quả mới nhất thắng**, không mặc định phù hợp với nhiều thao tác ghi phải được xử lý đủ.

### Tại sao không chỉ dùng Promise cho từng lần nhập?

Có thể gọi **fetch** trong handler rồi **await**, nhưng nếu người dùng nhập “ang” rồi “angular”, phản hồi “ang” có thể về sau và ghi đè dữ liệu của “angular”. Muốn tránh, bạn phải tự tổ chức **requestId**, **AbortController**, xử lý lỗi, vòng đời component và trạng thái UI.

RxJS không khiến race condition biến mất một cách kỳ diệu; nó cung cấp các toán tử biểu đạt chính sách đồng thời. **switchMap** thể hiện “yêu cầu mới nhất thắng”; **concatMap** thể hiện “xử lý lần lượt”; **exhaustMap** thể hiện “bỏ yêu cầu mới khi đang bận”; **mergeMap** thể hiện “xử lý song song”. Chọn toán tử theo nghiệp vụ, nhất là với thao tác ghi.

## 10. Observable liên hệ thế nào với Angular Signals và NgRx?

**Signals** và **Observable** không phải hai cách viết đồng nghĩa. Một Signal lưu/trình bày **giá trị hiện thời có thể đọc đồng bộ**; một Observable biểu diễn **chuỗi thông báo có đăng ký, lỗi, hoàn tất và teardown**. Có thể dùng Observable để xử lý tương tác và chuyển kết quả sang Signal làm state màn hình như ví dụ trên.

Trong các màn hình đơn giản, có thể dùng **toSignal** để đọc Observable trong template:

~~~typescript
import { Component, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toSignal } from '@angular/core/rxjs-interop';
import { map } from 'rxjs';

@Component({
  standalone: true,
  selector: 'app-course-count',
  template: '<p>Số khóa học: {{ count() ?? "Đang tải..." }}</p>',
})
export class CourseCountComponent {
  private readonly http = inject(HttpClient);

  readonly count = toSignal(
    this.http.get<{ count: number }>('/api/courses/count').pipe(
      map((result) => result.count),
    ),
  );
}
~~~

**toSignal** đăng ký Observable khi tạo trong injection context và quản lý đăng ký theo vòng đời phù hợp; nó có thể trả **undefined** trước giá trị đầu tiên nếu không truyền **initialValue**. Với nguồn có thể **error**, nên xử lý lỗi ở luồng Observable trước khi chuyển sang Signal, hoặc thiết kế cách biểu diễn lỗi rõ ràng.

**NgRx** dùng cùng tư duy về luồng sự kiện khi state cần chia sẻ và truy vết: component phát **action**; **effect** kết hợp action Observable với HTTP; **reducer** cập nhật state bất biến; **selector** cung cấp dữ liệu cho giao diện. Việc chọn **switchMap/concatMap/exhaustMap/mergeMap** trong effect phải dựa trên quy tắc xử lý action của nghiệp vụ, không chỉ dựa vào việc API trả Observable.

Một kiến trúc thường thấy là:

~~~mermaid
flowchart LR
    A["Sự kiện UI / callback"] --> B["Observable sự kiện"]
    B --> C["RxJS: debounce, switchMap, lỗi, hủy"]
    C --> D["Signal state hoặc NgRx action/reducer"]
    D --> E["Template Angular"]
    E --> A
~~~

**Nguyên tắc:** chọn nơi sở hữu trạng thái chính và dùng các lớp còn lại để cung cấp sự kiện/biến đổi. Tránh duy trì đồng thời một Signal và một Observable với hai bộ logic chuyển trạng thái độc lập cho cùng dữ liệu, vì chúng có thể lệch nhau.

## 11. Các lỗi tư duy thường gặp

| Nhầm lẫn | Điều đúng cần nhớ |
| --- | --- |
| “Observable luôn bất đồng bộ” | **of** và nhiều nguồn khác phát đồng bộ khi subscribe; nguồn HTTP hoặc timer thường bất đồng bộ. |
| “Observable luôn lazy” | **Cold** thường tạo tác vụ theo subscription; **hot** có thể đã phát trước khi có subscriber. |
| “Chỉ Observable mới nhận được nhiều giá trị” | Callback có thể gọi nhiều lần; iterable/AsyncIterable có thể tạo nhiều phần tử. Observable nổi bật ở giao thức push và toán tử RxJS. |
| “Promise chỉ chạy khi await” | Promise executor chạy khi được tạo; tác vụ **async/fetch** đã bắt đầu ở thời điểm gọi, không đợi await. |
| “Unsubscribe = complete” | Unsubscribe dừng quan sát và chạy teardown; **không tự gửi complete** cho observer. |
| “from(Promise) giúp hủy Promise” | Hủy subscription không tự dừng tác vụ đã tạo ra Promise. |
| “Subscribe hai lần luôn chỉ gửi một HTTP request” | Với HttpClient cold, hai subscription có thể tạo hai request riêng. |
| “Observable có backpressure mặc định” | RxJS Observable không có cơ chế yêu cầu từng phần tử như AsyncIterable; cần toán tử/chính sách điều tiết riêng. |
| “Mọi lỗi callback đều tự vào kênh error” | Chỉ có kênh **error** khi nguồn Observable/chuyển đổi chuyển lỗi vào đó; callback API có quy tắc riêng. |
| “Đổi Observable sang Promise giữ nguyên hành vi” | Chỉ còn một kết quả; có thể mất nhiều giá trị, logic hủy và khả năng theo dõi liên tục. |

### Phân biệt complete, error và unsubscribe

Một Observable có thể kết thúc bình thường bằng **complete**, kết thúc lỗi bằng **error**, hoặc bị bên nhận **unsubscribe** trước khi hai tình huống đó xảy ra. **finalize** của RxJS có thể chạy trong cả ba trường hợp, nên không được coi mọi lần finalize là “tác vụ đã thành công”.

~~~typescript
import { finalize, interval, take } from 'rxjs';

const subscription = interval(1000).pipe(
  take(5),
  finalize(() => console.log('Đã dọn luồng')),
).subscribe((value) => console.log(value));

// Nếu hủy sớm, finalize vẫn chạy.
subscription.unsubscribe();
~~~

Trong Angular, nếu dùng **takeUntilDestroyed**, phần hủy xảy ra khi vòng đời component/directive/service phù hợp kết thúc. Nếu dùng **AsyncPipe** trong template, Angular sẽ quản lý subscription của biểu thức đó. Không nhất thiết viết **subscribe** thủ công chỉ để gán giá trị nếu một cơ chế binding có thể thực hiện việc ấy rõ ràng hơn.

## 12. Chọn cơ chế theo bài toán

| Bài toán | Lựa chọn tự nhiên | Lý do |
| --- | --- | --- |
| Duyệt danh sách có sẵn hoặc generator | **Iterable** | Người dùng code chủ động yêu cầu từng phần tử |
| Đọc dữ liệu theo từng phần với nhịp tiêu thụ | **AsyncIterable** | **for await...of** có thể chờ từng phần tử |
| Một thao tác async trả một kết quả | **Promise** | **await** rõ ràng, xử lý fulfilled/rejected trực tiếp |
| Tích hợp API DOM có listener | **Callback** hoặc **fromEvent** | Callback là hợp đồng gốc; Observable khi cần ghép/biến đổi sự kiện |
| Angular **HttpClient** | **Observable** | Tích hợp RxJS, unsubscribe và operator HTTP |
| Tìm kiếm gõ liên tục, ưu tiên kết quả mới | **Observable + switchMap** | Thể hiện rõ hủy yêu cầu cũ và chỉ nhận kết quả mới |
| Hiển thị giá trị hiện tại trên Angular template | **Signal**, có thể lấy từ Observable | Đọc đồng bộ và dẫn xuất state |
| Nhiều màn hình chia sẻ state/action, cần truy vết | **NgRx** cùng Observable/effect/selector | Chuẩn hóa luồng sự kiện và cập nhật trạng thái |

Không nên chuyển đổi chỉ vì muốn mọi API có cùng một kiểu trả về. Hãy giữ cơ chế phù hợp với **vòng đời và số lượng giá trị**; chỉ chuyển ở ranh giới cần tích hợp.

## 13. Bài tập thực hành và tự đối chiếu

### Bài tập A — Dự đoán thứ tự và số lần chạy

Không chạy mã trước khi dự đoán kết quả:

~~~typescript
import { Observable } from 'rxjs';

let runs = 0;

const stream$ = new Observable<number>((subscriber) => {
  runs++;
  subscriber.next(runs);
  subscriber.complete();
});

const promise = new Promise<number>((resolve) => {
  runs++;
  resolve(runs);
});

console.log('Đầu:', runs);
stream$.subscribe((value) => console.log('S1:', value));
stream$.subscribe((value) => console.log('S2:', value));
promise.then((value) => console.log('P:', value));
console.log('Cuối:', runs);
~~~

Hãy xác định thứ tự log và giải thích vì sao **promise.then** chạy sau các log đồng bộ.

**Tự đối chiếu:** Promise executor làm **runs = 1** ngay lúc tạo. Log **Đầu: 1**; subscription 1 làm **runs = 2** và phát **S1: 2**; subscription 2 làm **runs = 3** và phát **S2: 3**; **Cuối: 3** được ghi đồng bộ; cuối cùng microtask của Promise ghi **P: 1**. Promise và hai subscription có vòng đời thực thi khác nhau.

### Bài tập B — Tìm lỗi hủy yêu cầu

Xem đoạn mã:

~~~typescript
import { from, Subject, switchMap } from 'rxjs';

const queries = new Subject<string>();

queries.pipe(
  switchMap((query) => from(fetch('/api/search?q=' + query))),
).subscribe(console.log);
~~~

Hãy trả lời:

1. Khi truy vấn B đến sau truy vấn A, Observable nào không còn được quan sát?
2. Việc **unsubscribe** khỏi **from(fetch(...))** có chắc chắn khiến **fetch A** bị hủy ở mức mạng không?
3. Trong Angular, thay đổi nào giúp kết nối hủy request với vòng đời Observable?

**Tự đối chiếu:** **switchMap** hủy subscription của luồng A và chuyển sang luồng B, nên phản hồi A không còn đi tiếp đến subscriber của chuỗi. Tuy nhiên, **from(Promise)** không tự hủy **fetch** đã bắt đầu; để abort fetch phải dùng **AbortController** như ví dụ trước, hoặc sử dụng **HttpClient** Observable của Angular với cơ chế hủy theo subscription.

### Bài tập C — Chọn cơ chế

Gán cơ chế thích hợp và giải thích ít nhất một lý do:

1. Render 100 phần tử của mảng có sẵn.
2. Chờ một lời xác nhận từ hộp thoại của thư viện trả Promise.
3. Theo dõi các lần thay đổi **FormControl.valueChanges** và yêu cầu API theo giá trị mới.
4. Đọc tuần tự từng khối từ nguồn cung cấp AsyncIterator.
5. Lắng nghe một nút bấm rồi gỡ listener khi component bị hủy.
6. Lưu trạng thái **loading/success/error** hiện tại để template đọc.

**Tự đối chiếu:** (1) iterable; (2) Promise; (3) Observable với RxJS phù hợp, cân nhắc **switchMap**; (4) AsyncIterable; (5) callback DOM hoặc **fromEvent** kết hợp quản lý hủy; (6) Signal hoặc state quản lý bởi NgRx. Mỗi câu có thể có hơn một cách cài đặt, nhưng phải giữ đúng hợp đồng dữ liệu và vòng đời.

## 14. Checklist ghi nhớ

Trước khi chọn cơ chế nhận dữ liệu trong Angular, hãy tự hỏi:

1. Một tác vụ tạo **một kết quả**, hay nhiều giá trị có thể xuất hiện theo thời gian?
2. Bên nhận muốn **kéo từng giá trị** hay để nguồn **đẩy thông báo**?
3. Tác vụ bắt đầu **khi tạo đối tượng**, **khi gọi hàm**, hay **khi subscribe**?
4. Nguồn có thể **error**, **complete** hay tiếp tục vô hạn?
5. Có cơ chế hủy công việc bên dưới, hay chỉ ngừng quan sát?
6. Hai người nhận có cần chia sẻ cùng nguồn, hay mỗi người tạo một lượt thực thi riêng?
7. Khi thao tác mới đến, cần **hủy cũ, xếp hàng, bỏ mới hay chạy song song**?
8. Angular template cần một **giá trị hiện tại** hay cần xử lý một **chuỗi sự kiện**?
9. Có kiểm thử được thứ tự phát, điều kiện hoàn tất, lỗi và thời điểm teardown không?

**Promise** diễn đạt một kết quả bất đồng bộ; **iterable/AsyncIterable** đặt nhịp lấy phần tử ở bên tiêu thụ; **callback** là cách truyền hàm để nguồn gọi lại; **Observable** chuẩn hóa chuỗi thông báo được đẩy tới cùng đăng ký và teardown. Hiểu đúng các hợp đồng này giúp kết hợp **Signals**, **RxJS** và **NgRx** trong Angular mà không đánh mất ý nghĩa của dữ liệu, thời gian hay vòng đời tài nguyên.

