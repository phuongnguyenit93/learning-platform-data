# Quan sát thứ tự thực thi khi có nhiều subscription

Trong RxJS, cùng một Observable có thể được nhiều nơi đăng ký, nhưng điều đó **không tự động có nghĩa tất cả đang dùng chung một lần thực thi**. Với nguồn *cold*, mỗi lời gọi subscribe thường kích hoạt một lần chạy riêng. Với nguồn *hot*, nhiều subscriber có thể nhận cùng một emission, còn người đăng ký muộn có thể bỏ lỡ các giá trị trước đó. Hiểu rõ điều này giúp tránh gọi HTTP trùng, hiển thị kết quả sai thời điểm và nhầm lẫn khi đọc log trong Angular.

Bài thuộc chương **Observable** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Ở bài này, chúng ta dùng ví dụ RxJS có thể chạy độc lập để **quan sát chính xác thứ tự đăng ký, phát giá trị, hoàn tất và dọn tài nguyên**, sau đó áp dụng cho component Angular.

## Mục tiêu

Sau bài học, người học có thể:

1. Giải thích sự khác biệt giữa **Observable**, **Observer** và **Subscription**.
2. Dự đoán thứ tự log với nhiều subscription đồng bộ, bất đồng bộ và lồng nhau.
3. Phân biệt **cold unicast** với **hot multicast**, và ảnh hưởng của thời điểm đăng ký.
4. Nêu được lúc nào producer được khởi chạy, lúc nào xảy ra next/error/complete, và khi nào teardown chạy.
5. Nhận diện việc subscribe trùng vào HTTP Observable trong Angular; chọn cách chia sẻ nguồn và quản lý vòng đời phù hợp.
6. Viết kiểm thử dựa trên thứ tự sự kiện hoặc thời gian ảo thay vì dựa vào độ trễ thực tế.

## 1. Trước khi quan sát log: mô hình thực thi

Observable mô tả **cách tạo ra một chuỗi thông báo theo thời gian**. Một Observer cung cấp các hàm nhận thông báo:

- **next(value):** nhận một giá trị. Có thể được gọi 0, 1 hoặc nhiều lần.
- **error(err):** thông báo lỗi kết thúc luồng; không có next/complete tiếp theo cho subscription đó.
- **complete():** thông báo luồng kết thúc bình thường; không có next/error tiếp theo cho subscription đó.

Lời gọi **subscribe(observer)** tạo một **Subscription** đại diện cho lần đăng ký cụ thể. Khi producer đồng bộ, code bên trong producer và các callback next có thể chạy **ngay trong lúc gọi subscribe**. Khi producer bất đồng bộ, subscribe thường trả về trước khi có giá trị.

~~~mermaid
flowchart TD
    D["Khai báo Observable"] --> O["Đối tượng Observable"]
    O --> A["subscribe(A)"]
    O --> B["subscribe(B)"]
    A --> PA["Lần thực thi A nếu nguồn cold"]
    B --> PB["Lần thực thi B nếu nguồn cold"]
    PA --> NA["next / error / complete cho A"]
    PB --> NB["next / error / complete cho B"]
    NA --> TA["Teardown A"]
    NB --> TB["Teardown B"]
~~~

**Khai báo Observable không đồng nghĩa bắt đầu thực thi producer.** Đây là đặc điểm thường gặp của cold Observable, bao gồm Observable HTTP do Angular HttpClient trả về. Ngoài ra, Observable có thể lấy dữ liệu từ Subject, event DOM hoặc một nguồn *hot* đang hoạt động, khi đó cơ chế chia sẻ khác đi.

### Phân biệt các thuật ngữ

| Thuật ngữ | Ý nghĩa thực tế |
| --- | --- |
| Observable | Định nghĩa hoặc giao diện truy cập luồng dữ liệu |
| Producer | Code phát giá trị; có thể chạy một lần cho mỗi subscriber hoặc dùng chung |
| Observer | Các callback nhận next, error, complete |
| Subscription | Tài nguyên của **một** lần đăng ký; có thể unsubscribe |
| Cold | Mỗi subscription thường có quá trình phát dữ liệu độc lập |
| Hot | Nguồn phát hoạt động độc lập với từng subscriber; nhiều observer có thể quan sát chung |
| Teardown | Thao tác dọn sau complete, error hoặc unsubscribe |

Lưu ý: **Observable không mặc định đồng nghĩa với bất đồng bộ**. Ví dụ of(1, 2) phát đồng bộ; interval(1000) phát theo lịch bất đồng bộ.

## 2. Trường hợp cơ bản: hai subscription với nguồn cold đồng bộ

Chạy mã TypeScript/RxJS sau và **dự đoán console trước khi xem đáp án**:

~~~typescript
import { Observable } from 'rxjs';

const source$ = new Observable<number>(subscriber => {
  console.log('producer: bắt đầu');
  subscriber.next(1);
  subscriber.next(2);
  subscriber.complete();
  console.log('producer: kết thúc hàm');

  return () => console.log('teardown: dọn tài nguyên');
});

console.log('trước A');
source$.subscribe({
  next: value => console.log('A: ' + value),
  complete: () => console.log('A: complete')
});

console.log('giữa A và B');
source$.subscribe({
  next: value => console.log('B: ' + value),
  complete: () => console.log('B: complete')
});
console.log('sau B');
~~~

**Kết quả theo đúng thứ tự:**

~~~text
trước A
producer: bắt đầu
A: 1
A: 2
A: complete
producer: kết thúc hàm
teardown: dọn tài nguyên
giữa A và B
producer: bắt đầu
B: 1
B: 2
B: complete
producer: kết thúc hàm
teardown: dọn tài nguyên
sau B
~~~

**Vì sao?**

1. Biến source$ chỉ giữ một Observable; code producer chưa chạy khi tạo biến.
2. subscribe(A) vào **nguồn cold đồng bộ** chạy producer từ đầu; next(1), next(2), complete gọi callback của A ngay.
3. Sau complete, producer vẫn chạy dòng log còn lại trong chính hàm tạo nguồn. Hàm trả về teardown; vì subscription đã kết thúc, teardown được thực thi ngay khi nó được đăng ký.
4. Chỉ sau khi subscribe(A) trả về, dòng “giữa A và B” mới xuất hiện.
5. subscribe(B) khởi chạy **lần thực thi thứ hai**, phát lại 1, 2 cho B. Không có chuyện B nhận các giá trị vì A đã lưu sẵn chúng.

Ở ví dụ này, có **hai subscription, hai lần chạy producer và hai lần teardown**. Việc dùng cùng một biến Observable không biến nguồn cold thành dữ liệu chia sẻ.

### Dấu hiệu quan trọng trong log

| Quan sát | Kết luận |
| --- | --- |
| “producer: bắt đầu” xuất hiện hai lần | Mỗi subscription khởi tạo lại producer |
| Cả A và B đều nhận 1 rồi 2 | Mỗi subscriber nhận chuỗi riêng từ đầu |
| “giữa A và B” xuất hiện sau teardown A | Lần subscribe(A) đồng bộ hoàn tất trước khi chạy dòng tiếp theo |
| A complete và B complete độc lập | Một subscription hoàn tất không làm subscription khác dùng chung trạng thái kết thúc |

## 3. Subscribe lồng nhau làm thay đổi thứ tự log

Nếu lời gọi subscribe(B) được đặt **ngay trong callback next của A**, nó tạo một lần thực thi đồng bộ **lồng trong** lần đang chạy.

~~~typescript
import { of } from 'rxjs';

const numbers$ = of(1, 2);

numbers$.subscribe(value => {
  console.log('A: ' + value);

  if (value === 1) {
    numbers$.subscribe(inner => console.log('B: ' + inner));
  }
});
~~~

Kết quả:

~~~text
A: 1
B: 1
B: 2
A: 2
~~~

A nhận 1 trước. Trong khi callback của A còn đang chạy, việc subscribe(B) kích hoạt một luồng cold đồng bộ mới: B nhận 1 và 2 xong thì callback của A mới kết thúc. Producer đầu tiên sau đó phát 2 cho A.

**Điều cần nhớ:** “A đăng ký trước B” không có nghĩa “A phải nhận hết mọi giá trị trước B” trong mọi chương trình. Thứ tự còn phụ thuộc **vị trí gọi subscribe và nơi callback tạo công việc mới**. Trong ứng dụng thực tế, lồng subscribe cũng có thể gây khó khăn cho xử lý lỗi, hủy và theo dõi thứ tự; thường nên tổ chức luồng bằng switchMap, concatMap hoặc toán tử phù hợp.

## 4. Nguồn cold bất đồng bộ: cùng Observable, hai lịch phát riêng

Thay producer đồng bộ bằng interval:

~~~typescript
import { interval, take } from 'rxjs';

const ticks$ = interval(100).pipe(take(2));

const subscriptionA = ticks$.subscribe(value => {
  console.log('A: ' + value);
});

setTimeout(() => {
  ticks$.subscribe(value => console.log('B: ' + value));
}, 50);
~~~

Về mặt **thời gian tương đối**, nếu A bắt đầu tại t≈0 ms và B tại t≈50 ms:

| Thời điểm gần đúng | Log | Nguyên nhân |
| --- | --- | --- |
| t≈100 ms | A: 0 | Lịch interval riêng của A phát lần đầu |
| t≈150 ms | B: 0 | Lịch interval riêng của B phát lần đầu |
| t≈200 ms | A: 1 | Lịch A phát lần hai, take(2) hoàn tất A |
| t≈250 ms | B: 1 | Lịch B phát lần hai, take(2) hoàn tất B |

Hai subscription cùng đọc ticks$ nhưng **không dùng chung một đồng hồ interval**. Thời gian thực tế có thể lệch do event loop, trình duyệt hoặc hệ thống; bảng này là lịch kỳ vọng, không phải cam kết độ chính xác mili giây.

~~~mermaid
sequenceDiagram
    participant A as Subscriber A
    participant OA as Interval riêng A
    participant B as Subscriber B
    participant OB as Interval riêng B
    A->>OA: subscribe tại t≈0
    B->>OB: subscribe tại t≈50
    OA-->>A: next(0) tại t≈100
    OB-->>B: next(0) tại t≈150
    OA-->>A: next(1) tại t≈200
    Note over A,OA: A hoàn tất và dọn timer
    OB-->>B: next(1) tại t≈250
    Note over B,OB: B hoàn tất và dọn timer
~~~

Để chứng minh thứ tự thời gian trong test, ưu tiên **TestScheduler với thời gian ảo**, thay vì chờ bằng setTimeout ngoài đời thực.

## 5. Nguồn hot: một Subject phát cho các subscriber hiện có

Subject vừa là Observable để người khác subscribe, vừa có thể nhận lời gọi next để phát giá trị. Khi gọi next trên một Subject đơn giản, các observer đang đăng ký nhận cùng emission. Người đăng ký sau không tự động nhận lại giá trị cũ.

~~~typescript
import { Subject } from 'rxjs';

const events$ = new Subject<number>();

events$.subscribe(value => console.log('A: ' + value));
events$.next(1);

events$.subscribe(value => console.log('B: ' + value));
events$.next(2);
events$.complete();
~~~

Kết quả:

~~~text
A: 1
A: 2
B: 2
~~~

A đăng ký khi 1 được phát nên nhận 1. B chỉ đăng ký **sau** emission 1, do đó không nhận lại 1; cả hai cùng nhận 2. Với trường hợp tuyến tính đơn giản này, các observer được thông báo theo thứ tự đăng ký.

~~~mermaid
flowchart TD
    S[("Subject: nguồn phát chung")]
    S -->|"next(1): lúc này chỉ có A"| A["Subscriber A"]
    S -->|"next(2): lúc này đã có A và B"| A
    S -->|"next(2)"| B["Subscriber B"]
~~~

**Không biến thứ tự callback giữa nhiều observer thành hợp đồng nghiệp vụ.** Nếu một observer phát tiếp giá trị vào Subject ngay trong callback của chính nó, các callback có thể lồng nhau và thứ tự nhìn thấy sẽ khác với trực giác.

Ví dụ:

~~~typescript
const bus$ = new Subject<string>();
bus$.subscribe(value => {
  console.log('A: ' + value);
  if (value === 'first') bus$.next('second');
});
bus$.subscribe(value => console.log('B: ' + value));
bus$.next('first');
~~~

Với cách gọi đồng bộ trên, log là:

~~~text
A: first
A: second
B: second
B: first
~~~

Đây là **reentrancy**: A xử lý “first” rồi gọi một lượt next mới trước khi Subject kịp chuyển “first” tới B. Tránh để các subscriber ghi ngược hoặc phát tiếp vào cùng Subject mà không có quy tắc điều phối rõ ràng.

### BehaviorSubject và giá trị hiện tại

BehaviorSubject giữ **một giá trị hiện tại** và phát giá trị đó ngay khi có subscriber mới (trong khi Subject thường không phát lại).

~~~typescript
import { BehaviorSubject } from 'rxjs';

const status$ = new BehaviorSubject<number>(0);
status$.subscribe(value => console.log('A: ' + value));
status$.next(1);
status$.subscribe(value => console.log('B: ' + value));
status$.next(2);
~~~

Kết quả:

~~~text
A: 0
A: 1
B: 1
A: 2
B: 2
~~~

Đừng nhầm **phát giá trị hiện tại cho subscriber mới** với việc chạy lại producer cold. BehaviorSubject không tạo lại lịch sử sự kiện và không thực hiện lại logic HTTP mỗi lần đăng ký. ReplaySubject có thể giữ nhiều giá trị hơn tùy cấu hình bộ đệm; điều này cũng khác với cold Observable chạy lại từ đầu.

## 6. Chia sẻ một nguồn cold bằng shareReplay

Khi cùng dữ liệu phải được đọc bởi nhiều nơi, đôi khi ta muốn dùng **một lần thực thi nguồn**. shareReplay có thể chia sẻ một subscription ở phía nguồn và phát lại các giá trị gần nhất theo kích thước bộ đệm.

~~~typescript
import { Observable, shareReplay } from 'rxjs';

const cold$ = new Observable<number>(subscriber => {
  console.log('producer: chạy');
  subscriber.next(42);
  subscriber.complete();
});

const shared$ = cold$.pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);

shared$.subscribe(value => console.log('A: ' + value));
shared$.subscribe(value => console.log('B: ' + value));
~~~

Kết quả:

~~~text
producer: chạy
A: 42
B: 42
~~~

Trong ví dụ trên, A làm nguồn cold chạy và hoàn tất. shared$ giữ giá trị 42 trong bộ đệm, do đó B đăng ký sau vẫn nhận 42 **mà không khởi tạo lại producer**.

| Mẫu | Hai subscriber liên tiếp vào cùng biến | Hệ quả |
| --- | --- | --- |
| cold$ không chia sẻ | Mỗi lần subscribe chạy producer | Có thể gọi HTTP hoặc khởi tạo timer riêng |
| Subject thuần | Cùng theo dõi một nguồn phát | Subscriber muộn bỏ lỡ dữ liệu trước đó |
| BehaviorSubject | Cùng nguồn và có giá trị hiện tại | Subscriber mới nhận ngay giá trị hiện tại |
| shared$ dùng shareReplay(1) | Dùng chung nguồn và giữ giá trị gần nhất | Subscriber muộn có thể nhận dữ liệu đã cache |

Với shareReplay({ bufferSize: 1, refCount: true }), nếu số subscriber giảm về 0 **trước khi nguồn hoàn tất**, subscription nguồn được hủy và một lần đăng ký sau có thể khởi động nguồn lại. Nếu nguồn **đã hoàn tất thành công**, bộ đệm thường vẫn giữ lại dữ liệu hoàn tất cho subscriber tới sau trong vòng đời của shared$.

**Phạm vi chia sẻ là biến Observable đã tạo.** Nếu mỗi lần gọi một method lại tạo mới http.get(...).pipe(shareReplay(...)), mỗi lời gọi method có bộ đệm riêng; toán tử không biến mọi request có cùng URL thành một request toàn cục. Cần quyết định rõ lúc nào dữ liệu cache hết hiệu lực nếu query/filter thay đổi.

## 7. Teardown, complete và unsubscribe: không phải một thao tác

Ba sự kiện cần phân biệt khi quan sát thứ tự thực thi:

- **complete:** producer kết thúc bình thường, gọi callback complete của observer.
- **error:** producer kết thúc vì lỗi, gọi callback error của observer.
- **unsubscribe:** người tiêu thụ chủ động dừng nhận; **không gọi callback complete** chỉ vì unsubscribe.

Cả ba đường đều có thể đưa subscription tới trạng thái đóng và gọi thao tác **teardown**. Toán tử finalize được chạy khi chuỗi observable được hoàn tất, lỗi hoặc bị hủy.

~~~typescript
import { interval, finalize } from 'rxjs';

const stream$ = interval(1000).pipe(
  finalize(() => console.log('finalize: đã đóng đăng ký'))
);

const subscription = stream$.subscribe({
  next: value => console.log('next: ' + value),
  complete: () => console.log('complete')
});

// Khi không còn cần dữ liệu:
subscription.unsubscribe();
console.log('đã gọi unsubscribe');
~~~

Vì unsubscribe được gọi ngay sau subscribe, trước khi timer phát giá trị đầu tiên, log là:

~~~text
finalize: đã đóng đăng ký
đã gọi unsubscribe
~~~

Không có “complete” vì ta **hủy** subscription. Nếu để interval tiếp tục chạy mà không giới hạn thì nó không tự complete; cần hủy khi không còn dùng hoặc đưa vào pipeline toán tử kết thúc phù hợp như take.

Một teardown ở nguồn thường dọn timer, listener hoặc kết nối:

~~~typescript
import { Observable } from 'rxjs';

const ticks$ = new Observable<number>(subscriber => {
  let count = 0;
  const id = setInterval(() => subscriber.next(count++), 1000);

  return () => {
    clearInterval(id);
    console.log('timer đã dọn');
  };
});

const a = ticks$.subscribe(value => console.log('A: ' + value));
const b = ticks$.subscribe(value => console.log('B: ' + value));

// Mỗi subscription cold có timer riêng.
a.unsubscribe(); // Chỉ dọn timer A.
b.unsubscribe(); // Dọn timer B.
~~~

Với stream chia sẻ, teardown của nguồn diễn ra theo quy tắc refCount/chia sẻ đã cấu hình, **không nhất thiết xảy ra khi chỉ một trong nhiều subscriber unsubscribe**.

## 8. observeOn và subscribeOn thay đổi thời điểm nào?

RxJS cho phép điều chỉnh lịch thực thi. Hai toán tử thường bị nhầm:

- **observeOn(scheduler):** lên lịch việc **gửi thông báo next/error/complete** xuống phía observer.
- **subscribeOn(scheduler):** lên lịch việc **đăng ký vào upstream**, làm trễ thời điểm khởi chạy producer.

Ví dụ với observeOn(asyncScheduler):

~~~typescript
import { Observable, asyncScheduler, observeOn } from 'rxjs';

const source$ = new Observable<number>(subscriber => {
  console.log('producer');
  subscriber.next(7);
  subscriber.complete();
});

console.log('trước subscribe');
source$
  .pipe(observeOn(asyncScheduler))
  .subscribe({
    next: value => console.log('next: ' + value),
    complete: () => console.log('complete')
  });
console.log('sau subscribe');
~~~

Thứ tự log:

~~~text
trước subscribe
producer
sau subscribe
next: 7
complete
~~~

Producer vẫn chạy ngay khi subscribe, nhưng observer nhận các notification đã được lên lịch **sau** dòng “sau subscribe”.

Nếu thay bằng subscribeOn(asyncScheduler), việc gọi subscribe vào producer cũng được lên lịch chạy sau; với producer đồng bộ trên, thứ tự sẽ là “trước subscribe”, “sau subscribe”, rồi “producer”, “next: 7”, “complete”.

**Không đồng nhất asyncScheduler với microtask Promise.** Các scheduler có chiến lược lên lịch riêng. Khi cần chắc chắn về thứ tự thời gian, viết test bằng scheduler phù hợp thay vì suy từ thứ tự setTimeout/Promise một cách cảm tính.

## 9. Ứng dụng trong Angular: tránh subscription HTTP trùng

Một Observable từ Angular HttpClient thường là **cold**: mỗi lần subscribe độc lập có thể gửi một HTTP request mới. Ví dụ sau dễ gây hai request dù dùng cùng biến:

~~~typescript
import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';

interface Course {
  id: number;
  title: string;
}

@Injectable({ providedIn: 'root' })
export class CourseService {
  private readonly http = inject(HttpClient);

  loadTwice(): void {
    const courses$ = this.http.get<Course[]>('/api/courses');

    courses$.subscribe(courses => console.log('A:', courses.length));
    courses$.subscribe(courses => console.log('B:', courses.length));
    // Hai subscription vào HttpClient Observable: thường là hai HTTP request.
  }
}
~~~

Trong ứng dụng, cùng một Observable có thể bị subscribe ở **async pipe của template**, **toSignal** trong component và **subscribe thủ công** trong service. Nếu nguồn là HTTP cold, các đăng ký riêng có thể gửi request trùng.

Khi **thật sự cần chia sẻ một kết quả** giữa nhiều nơi, service có thể giữ một Observable đã áp dụng shareReplay:

~~~typescript
import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { shareReplay } from 'rxjs';

interface Course {
  id: number;
  title: string;
}

@Injectable({ providedIn: 'root' })
export class CachedCourseService {
  private readonly http = inject(HttpClient);

  readonly courses$ = this.http.get<Course[]>('/api/courses').pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );
}
~~~

Ở đây, những subscriber của cùng thuộc tính courses$ chia sẻ một request đang hoạt động và có thể nhận kết quả cache. Mô hình này phù hợp cho dữ liệu tương đối ổn định; khi dữ liệu phải làm mới, cần thêm chính sách invalidate/refresh thay vì giữ kết quả cũ vô thời hạn.

### Async pipe, toSignal và quản lý vòng đời

Trong Angular:

- **async pipe** tự subscribe Observable mà template sử dụng và unsubscribe khi view tương ứng bị hủy hoặc input Observable thay đổi.
- **toSignal** subscribe Observable khi được tạo trong injection context và thường tự dọn khi ngữ cảnh tạo ra nó bị phá hủy; tùy chọn initialValue xác định giá trị trước emission đầu tiên.
- **takeUntilDestroyed** hỗ trợ những subscription chủ động cần đóng theo vòng đời một component/service phù hợp.

Ví dụ dùng subscription thủ công vì thật sự cần xử lý một side effect:

~~~typescript
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { interval } from 'rxjs';

@Component({
  selector: 'app-ticker',
  standalone: true,
  template: '<p>Giá trị: {{ tick() }}</p>'
})
export class TickerComponent {
  private readonly destroyRef = inject(DestroyRef);
  readonly tick = signal(0);

  constructor() {
    interval(1000)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(value => this.tick.set(value));
  }
}
~~~

Nếu màn hình có hai instance TickerComponent, mỗi instance subscribe vào **interval cold riêng**, mỗi bộ đếm có lịch chạy của nó. Nếu muốn một đồng hồ dùng chung, đưa nguồn lên service và thiết kế cách chia sẻ phù hợp; phải cân nhắc khi subscriber đến muộn và thời điểm dọn nguồn.

**Signals không phải một cơ chế tự động chia sẻ mọi Observable.** toSignal sở hữu một subscription vào nguồn được truyền cho nó. Tạo hai toSignal từ cùng một cold Observable có thể tạo hai subscription. Khi một Signal đã được tạo, nhiều chỗ đọc cùng Signal đó không vì thế tạo thêm subscription.

## 10. Kiểm thử thứ tự thực thi

### 10.1. Kiểm thử đồng bộ bằng danh sách sự kiện

Không cần timer cho trường hợp cold đồng bộ:

~~~typescript
import { Observable } from 'rxjs';

describe('cold Observable', () => {
  it('chạy producer riêng cho từng subscriber', () => {
    let starts = 0;
    const events: string[] = [];

    const source$ = new Observable<number>(subscriber => {
      starts++;
      events.push('producer ' + starts);
      subscriber.next(starts);
      subscriber.complete();
      return () => events.push('teardown ' + starts);
    });

    source$.subscribe(value => events.push('A ' + value));
    source$.subscribe(value => events.push('B ' + value));

    expect(starts).toBe(2);
    expect(events).toEqual([
      'producer 1', 'A 1', 'teardown 1',
      'producer 2', 'B 2', 'teardown 2'
    ]);
  });
});
~~~

**Điểm cần kiểm tra:** test nói về **hai lần khởi chạy producer** và hai Subscription khác nhau. Chỉ kiểm tra A/B có cùng dữ liệu là chưa đủ để chứng minh nguồn có chia sẻ hay không.

### 10.2. Kiểm thử thời gian bằng TestScheduler

Với luồng bất đồng bộ, thời gian ảo giúp kiểm tra từng vị trí phát, không phụ thuộc độ trễ máy:

~~~typescript
import { TestScheduler } from 'rxjs/testing';

describe('nhiều subscription theo thời gian ảo', () => {
  it('mỗi subscription cold bắt đầu chuỗi riêng', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ cold, expectObservable }) => {
      const source$ = cold('--a-b|', { a: 1, b: 2 });

      // A đăng ký ở frame 0.
      expectObservable(source$).toBe('--a-b|', { a: 1, b: 2 });

      // B bắt đầu ở frame 3, nhận cùng chuỗi nhưng dời thời điểm.
      expectObservable(source$, '---^').toBe(
        '-----a-b|', { a: 1, b: 2 }
      );
    });
  });
});
~~~

Trong marble diagram, dấu gạch ngang biểu thị một frame thời gian ảo, chữ a/b là emission, dấu gạch đứng là complete và dấu mũ biểu diễn thời điểm subscription. Nếu B subscribe muộn ba frame, các notification của **cold source** cũng dịch sang muộn ba frame. Đây chính là hành vi hai lịch độc lập đã quan sát với interval.

### 10.3. Bộ kịch bản cần có trong Angular

| Kịch bản | Thao tác | Điều phải xác nhận |
| --- | --- | --- |
| Cold HTTP bị subscribe hai lần | Hai subscriber cùng gọi subscribe | Có hai lượt request, trừ khi đã chia sẻ |
| Observable HTTP dùng shareReplay | Hai subscriber theo dõi cùng shared$ | Có một request nguồn trong phạm vi chia sẻ |
| Subscriber đến sau với Subject | A đăng ký, phát x, rồi B đăng ký | B không nhận lại x |
| Subscriber đến sau với BehaviorSubject | State thay đổi trước khi B đăng ký | B nhận ngay giá trị hiện tại |
| unsubscribe trước emission | Đăng ký interval rồi hủy | Không có next/complete tự phát do lệnh hủy; tài nguyên được dọn |
| Component bị hủy | Phá hủy view có async pipe/toSignal/takeUntilDestroyed | Subscription theo vòng đời dừng đúng lúc |
| Nhiều yêu cầu tìm kiếm | Phát query mới khi HTTP cũ chưa xong | Với switchMap, kết quả cũ không ghi đè query mới |

Không dựa vào tốc độ request thật để chứng minh hủy/đăng ký chính xác. Với HttpClient, sử dụng công cụ mock HTTP hoặc test Observable có điều khiển để thấy rõ số subscription và các lần hủy.

## 11. Các lỗi thường gặp khi đọc thứ tự log

| Nhận định sai | Điều đúng cần nhớ |
| --- | --- |
| “Đã tạo Observable nên producer đã chạy.” | Cold producer thường chỉ chạy khi có subscribe. |
| “Cùng một Observable nên các subscriber đương nhiên chia sẻ nguồn.” | Cold source thường chạy riêng; cần multicast nếu muốn chia sẻ. |
| “Người đăng ký trước luôn nhận toàn bộ trước.” | Với callback lồng nhau hoặc async, thứ tự có thể đan xen. |
| “Subject lưu tất cả event cho người đến sau.” | Subject thuần không replay emission đã xảy ra. |
| “Unsubscribe đồng nghĩa complete.” | Unsubscribe dọn tài nguyên nhưng không gọi callback complete do chính thao tác hủy. |
| “shareReplay luôn làm HTTP mới mỗi khi không còn subscriber.” | Với nguồn đã complete, kết quả có thể vẫn được cache; phải có chiến lược refresh. |
| “Hai async pipe vào một HTTP cold source không ảnh hưởng số request.” | Mỗi async pipe có thể tạo subscription riêng; cần xem cơ chế chia sẻ. |
| “next luôn đến sau dòng code tiếp theo subscribe.” | Với nguồn đồng bộ, next có thể xảy ra ngay trong subscribe. |
| “Kết quả A trả trước B là chắc chắn.” | Thứ tự HTTP phụ thuộc lịch và mạng; luồng cần chiến lược chống kết quả cũ. |

## 12. Bài tập tự thực hành

### Đề bài A — Dự đoán log

Không chạy code trước khi trả lời:

~~~typescript
import { defer, of, tap } from 'rxjs';

let attempts = 0;
const request$ = defer(() => {
  attempts++;
  console.log('khởi tạo ' + attempts);
  return of('OK').pipe(
    tap(value => console.log('nguồn phát ' + value))
  );
});

request$.subscribe(value => console.log('A: ' + value));
console.log('giữa');
request$.subscribe(value => console.log('B: ' + value));
console.log('tổng lượt: ' + attempts);
~~~

Hãy nêu toàn bộ log theo thứ tự, giải thích vì sao defer chạy hai lần, sau đó dự đoán kết quả nếu tạo một biến shared$ bằng request$.pipe(shareReplay({ bufferSize: 1, refCount: true })) và subscribe cả A/B vào shared$.

### Đề bài B — Thiết kế luồng Angular

Một component hiển thị số thông báo chưa đọc bằng async pipe; service cũng subscribe cùng nguồn HTTP để ghi log. Khi người dùng chuyển trang, subscription template bị hủy. Hãy:

1. Vẽ sơ đồ **nguồn HTTP → hai subscriber** và đánh dấu chỗ có thể tạo request trùng.
2. Đề xuất đặt Observable dùng chung ở đâu và chọn **shareReplay**, **toSignal** hay một cơ chế lưu trạng thái thống nhất theo nhu cầu nghiệp vụ.
3. Giải thích điều gì xảy ra với request đang chạy khi một subscriber unsubscribe nhưng subscriber còn lại vẫn theo dõi.
4. Viết ba tình huống kiểm thử: hai người cùng subscribe, người đến muộn sau khi nguồn complete, và cả hai unsubscribe trước khi HTTP trả về.

### Tự đối chiếu

Với đề A dùng request$ nguyên bản, log là:

~~~text
khởi tạo 1
nguồn phát OK
A: OK
giữa
khởi tạo 2
nguồn phát OK
B: OK
tổng lượt: 2
~~~

Nếu A/B cùng subscribe vào shared$ dùng shareReplay(1), producer chỉ khởi chạy **một lần** trong tình huống Observable phát đồng bộ và complete như trên: “khởi tạo 1” cùng “nguồn phát OK” chỉ xuất hiện một lần, A và B đều nhận OK; attempts bằng 1.

Với đề B, trước hết đếm **subscription thật** tới HttpClient. Nếu shareReplay với refCount và cả hai cùng theo dõi một request chưa hoàn tất, người thứ nhất unsubscribe không làm upstream ngừng khi người thứ hai còn đăng ký; khi tất cả rời đi trước complete, upstream có thể được hủy. Khi nguồn đã complete, cache có thể vẫn được đọc bởi subscriber muộn. Cần xét riêng thời điểm và cơ chế refresh dữ liệu.

## Tổng kết

Để dự đoán thứ tự thực thi khi có nhiều subscription, phải biết **nguồn cold hay hot, lúc đăng ký, emission đồng bộ hay bất đồng bộ, có subscribe lồng nhau không, có share/cache không và khi nào tài nguyên được dọn**. Những yếu tố này quyết định một đoạn code tạo một hay nhiều lần HTTP request, observer muộn có nhận dữ liệu cũ hay không, và UI Angular đang hiển thị giá trị từ lần thực thi nào. Hãy biến dự đoán thành danh sách log hoặc marble test: khi mô tả được chính xác thứ tự next, complete và teardown, ta có thể kiểm soát luồng phản ứng đáng tin cậy hơn.
