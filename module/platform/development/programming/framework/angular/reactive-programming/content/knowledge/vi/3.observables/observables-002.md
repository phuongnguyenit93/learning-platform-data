# Next, error, complete và sự khác nhau giữa hoàn tất với ngắt đăng ký

Trong Angular, cùng một luồng có thể trả dữ liệu HTTP một lần rồi kết thúc, phát giá trị từ ô tìm kiếm liên tục, hoặc bị hủy giữa chừng khi người dùng đổi trang. Ba tình huống ấy không có cùng vòng đời. Một lỗi rất phổ biến là coi **`complete`**, **`error`** và **`unsubscribe()`** như ba cách tương đương để “dừng Observable”. Cách hiểu đó dẫn tới thông báo thành công sai, spinner kẹt, request cũ cập nhật dữ liệu mới, hoặc subscription còn tồn tại sau khi component bị hủy.

Bài thuộc chương **Observable** của module **ANGULAR_REACTIVE_PROGRAMMING**. Trong phạm vi tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS và NgRx**, ta cần biết một subscription nhận những tín hiệu nào, lúc nào phải dọn tài nguyên, lúc nào request cũ bị hủy và cách kiểm thử chuyển đổi trạng thái đồng bộ lẫn bất đồng bộ. Bài này tập trung vào hợp đồng `next`–`error`–`complete` và sự khác biệt với thao tác **ngắt đăng ký**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích ý nghĩa của `next(value)`, `error(reason)` và `complete()` trong hợp đồng của một Observable.
2. Đọc được timeline phát xạ, chỉ ra thông báo kết thúc và trường hợp luồng không bao giờ tự kết thúc.
3. Phân biệt **kết thúc thành công**, **kết thúc do lỗi**, **hủy subscription** và **chạy hàm dọn dẹp (teardown)**.
4. Dự đoán khi nào callback `complete`, `error`, `finalize` chạy qua các toán tử `take`, `takeUntil`, `switchMap` và `catchError`.
5. Áp dụng đúng vòng đời cho `HttpClient`, `FormControl.valueChanges`, `takeUntilDestroyed` và NgRx Effects.
6. Viết kiểm thử chứng minh không nhận giá trị sau khi hủy và request cũ không còn cập nhật trạng thái.

## 2. Observable phát thông báo gì?

Một Observable có thể phát ba loại thông báo cho mỗi **subscription**:

| Thông báo | Có mang gì? | Ý nghĩa | Có kết thúc subscription? |
| --- | --- | --- | --- |
| `next(value)` | Một giá trị kiểu `T` | Có dữ liệu mới để xử lý | Không |
| `error(reason)` | Đối tượng lỗi/nguyên nhân | Luồng này thất bại, không tiếp tục phát dữ liệu | Có |
| `complete()` | Không có payload | Luồng đã kết thúc bình thường | Có |

Có thể hình dung giao diện của `Observer<T>` bằng mã rút gọn sau:

```ts
interface Observer<T> {
  next(value: T): void;
  error(reason: unknown): void;
  complete(): void;
}
```

Ta truyền một *partial observer* vào `subscribe`: không bắt buộc khai báo cả ba callback.

```ts
import { of } from 'rxjs';

const numbers$ = of(10, 20, 30);

numbers$.subscribe({
  next: value => console.log('next:', value),
  error: reason => console.error('error:', reason),
  complete: () => console.log('complete')
});

// next: 10
// next: 20
// next: 30
// complete
```

Đây là nguồn đồng bộ: khi gọi `subscribe`, các giá trị và thông báo `complete` được phát trước khi lời gọi kết thúc. Ngược lại, `interval` hay HTTP thường liên quan đến thời gian/bất đồng bộ.

Hợp đồng cốt lõi của một subscription là:

- Có thể có **0, 1 hoặc nhiều `next`**.
- Có thể có **một thông báo kết thúc**: **`error` hoặc `complete`**, không phải cả hai.
- Sau `error` hoặc `complete`, subscription đã đóng; các `next`, `error` hoặc `complete` muộn hơn không được gửi tới observer đó.
- Observable có thể **không bao giờ tự phát thông báo kết thúc**, chẳng hạn một luồng sự kiện liên tục.
- `unsubscribe()` là **lệnh của bên tiêu thụ để dừng nhận và dọn tài nguyên**, không phải loại thông báo thứ tư của Observable.

Trong RxJS, quy tắc trên được áp dụng tại ranh giới của **mỗi subscription**. Các toán tử có thể biến đổi vòng đời: source gốc còn chạy nhưng Observable phía sau `take(2)` đã `complete`; một HTTP request cũ bị `switchMap` hủy trong khi luồng tìm kiếm tổng thể vẫn hoạt động.

## 3. Đọc vòng đời qua timeline

Ký hiệu đơn giản theo phong cách marble:

- `1`, `2`, `A`: một sự kiện `next`.
- `|`: thông báo `complete`.
- `#`: thông báo `error`.
- `-`: thời gian trôi qua.
- `^`: bắt đầu đăng ký; `!`: hủy đăng ký (đây là chú thích vòng đời, **không phải thông báo Observable**).

```text
Thành công:
source$       --1--2--3--|
observer      --1--2--3--|

Thất bại:
source$       --1--2--#
observer      --1--2--#       (không có complete)

Không tự kết thúc:
source$       --1--2--3--4--5--6--...

Người dùng hủy:
subscription      ^---------!
source$           --1--2--3--4--5--6--...
observer          --1--2-        (không nhận thêm sau !)
```

Dòng cuối rất quan trọng. Nguồn có thể vẫn tồn tại, nhất là khi đó là một nguồn nóng được chia sẻ như `Subject` hoặc WebSocket; ta chỉ khẳng định **subscription đã hủy không tiếp tục nhận dữ liệu**. Việc nguồn có ngừng thực hiện công việc hay không phụ thuộc cách nó được tạo và cách chia sẻ.

### 3.1. Không có `next` vẫn có thể `complete`

```ts
import { EMPTY, NEVER, throwError } from 'rxjs';

EMPTY.subscribe({
  next: () => console.log('next'),
  complete: () => console.log('đã complete')
});
// Chỉ in "đã complete".

NEVER.subscribe({
  complete: () => console.log('không chạy')
});
// Không phát next/error/complete và không tự kết thúc.

throwError(() => new Error('API lỗi')).subscribe({
  error: e => console.log(e.message)
});
// In "API lỗi"; không chạy callback complete.
```

**Kết thúc bình thường không đồng nghĩa có dữ liệu**. Vì vậy trạng thái giao diện “tải thành công nhưng danh sách rỗng” phải được xử lý riêng; không nên đoán có dữ liệu từ việc `complete` xảy ra.

### 3.2. `error` không phải một giá trị `next`

Ví dụ khi tìm kiếm thất bại, hai cách biểu diễn có nghĩa khác nhau:

```ts
// Kênh lỗi thực sự: stream sẽ kết thúc bằng error.
throwError(() => new Error('Không kết nối được'));

// Kênh dữ liệu: stream phát một trạng thái lỗi nghiệp vụ rồi complete.
of({ status: 'error' as const, message: 'Không kết nối được' });
```

Cách thứ hai **không kích hoạt callback `error`** của observer: nó là dữ liệu bình thường nhận qua `next`. Kỹ thuật này hữu ích khi UI cần duy trì một luồng trạng thái liên tục qua nhiều lần tìm kiếm, nhưng không được nhầm trạng thái lỗi nghiệp vụ với cơ chế thông báo lỗi của RxJS.

## 4. `subscribe` tạo một subscription có thể quản lý

`subscribe` trả về một `Subscription`. Đối tượng này có thể dùng để hủy việc nhận dữ liệu:

```ts
import { interval } from 'rxjs';

const subscription = interval(1000).subscribe({
  next: value => console.log('tick', value),
  complete: () => console.log('luồng hoàn tất')
});

// Khi không cần nhận tick nữa:
subscription.unsubscribe();

// Có thể kiểm tra subscription đã đóng.
console.log(subscription.closed); // true
```

Trong ví dụ trên, `interval` thông thường không tự `complete`. Callback `complete` **không chạy** khi ta gọi `subscription.unsubscribe()`. Sau khi hủy, việc gọi `unsubscribe()` thêm lần nữa an toàn: subscription đã đóng và không tiếp tục gửi giá trị.

**Một Observable và một subscription không phải cùng một thứ.** Cùng một Observable lạnh có thể tạo công việc riêng cho từng `subscribe`. Với nguồn chia sẻ, nhiều subscriber có thể cùng quan sát một producer; hủy một subscriber không có nghĩa hủy tất cả.

Ví dụ với `Subject`:

```ts
import { Subject } from 'rxjs';

const events$ = new Subject<number>();

const a = events$.subscribe(value => console.log('A', value));
const b = events$.subscribe(value => console.log('B', value));

events$.next(1);   // A 1, B 1
a.unsubscribe();
events$.next(2);   // Chỉ B 2
events$.complete(); // Subject thông báo complete tới B.
```

`a.unsubscribe()` không gọi `events$.complete()` và không buộc `b` dừng. Ngược lại, `events$.complete()` là thông báo kết thúc **nguồn Subject**, được chuyển tới những subscriber còn đang hoạt động.

## 5. Teardown: công việc dọn dẹp khác với thông báo kết thúc

Khi tự tạo Observable, ta có thể trả về một hàm **teardown** để giải phóng timer, event listener, kết nối hoặc tài nguyên khác.

```ts
import { Observable } from 'rxjs';

function countdown$(): Observable<number> {
  return new Observable<number>(subscriber => {
    let count = 0;

    const timerId = setInterval(() => {
      count += 1;
      subscriber.next(count);

      if (count === 3) {
        subscriber.complete();
      }
    }, 1000);

    // RxJS gọi teardown khi complete, error hoặc unsubscribe.
    return () => clearInterval(timerId);
  });
}

countdown$().subscribe({
  next: value => console.log(value), // 1, 2, 3
  complete: () => console.log('Xong')
});
```

Hàm trả về được RxJS quản lý theo vòng đời subscription. Nếu người dùng hủy sau giá trị đầu tiên, timer được dọn trước khi đến 2 và 3; callback `complete` của observer không được gọi. Nếu đếm tới 3, Observable gọi `complete()` và RxJS cũng dọn timer.

Sự khác biệt:

- **`complete`**: producer hoặc toán tử thông báo *luồng quan sát đã kết thúc bình thường*.
- **`error`**: producer hoặc toán tử thông báo *luồng quan sát kết thúc do lỗi*.
- **`unsubscribe`**: consumer hoặc toán tử *ngừng theo dõi subscription*.
- **Teardown**: *giải phóng tài nguyên* liên quan đến subscription, chạy khi subscription đóng bởi các đường trên.

Teardown có thể chạy dù observer không bao giờ nhận `complete`. Ngược lại, không nên gọi `complete` chỉ để “dọn dẹp”; nếu mục tiêu là giải phóng tài nguyên, hãy đăng ký teardown đúng cách.

### 5.1. `finalize` chạy trong cả ba trường hợp

Toán tử `finalize` dùng để thực thi công việc khi một subscription kết thúc, bất kể nguyên nhân:

```ts
import { finalize, interval, take } from 'rxjs';

// Đường hoàn tất bình thường:
interval(100).pipe(
  take(2),
  finalize(() => console.log('dọn subscription'))
).subscribe({
  next: value => console.log('value', value),
  complete: () => console.log('complete callback')
});

// Đường hủy chủ động:
const subscription = interval(1000).pipe(
  finalize(() => console.log('dọn sau unsubscribe'))
).subscribe();

subscription.unsubscribe(); // In "dọn sau unsubscribe".
```

Cùng một phép `finalize` có thể chạy sau `complete`, `error` hoặc `unsubscribe`. Nó **không mang thông tin lý do** mà subscription đóng.

| Công việc | Callback/toán tử thích hợp | Vì sao? |
| --- | --- | --- |
| Hiển thị giá trị mới | `next` | Giá trị còn có thể tiếp tục được phát |
| Ghi nhận luồng kết thúc bình thường | `complete` | Chỉ chạy khi observer nhận terminal completion |
| Xử lý lỗi kênh Observable | `error` hoặc `catchError` | Chỉ liên quan đến terminal error trên luồng đang xét |
| Dọn timer, trạng thái tạm, bộ đo tài nguyên | Teardown/`finalize` | Cần chạy cả khi hủy giữa chừng |
| Ghi nhận nghiệp vụ “đơn hàng thành công” | Một action hoặc response thành công cụ thể | Không thể suy từ `finalize` hoặc `complete` một cách tổng quát |

Một request bị hủy có thể chạy `finalize` mà **không có kết quả thành công**. Vì thế đừng đưa logic “lưu đơn đã thành công” vào `finalize`.

## 6. So sánh trực diện: `complete`, `error` và `unsubscribe`

| Tiêu chí | `complete` | `error` | `unsubscribe()` |
| --- | --- | --- | --- |
| Bản chất | Thông báo kết thúc bình thường | Thông báo kết thúc do lỗi | Thao tác ngắt đăng ký |
| Ai chủ động? | Producer/toán tử | Producer/toán tử | Consumer/toán tử quản lý subscription |
| Callback `next` sau đó | Không | Không | Không, đối với subscription đã hủy |
| Callback `complete` chạy? | Có, nếu thông báo đến observer đang đăng ký | Không | Không, chỉ vì gọi `unsubscribe` |
| Callback `error` chạy? | Không | Có, nếu observer còn đăng ký | Không, chỉ vì gọi `unsubscribe` |
| `finalize`/teardown chạy? | Có | Có | Có |
| Bản thân source chia sẻ bị kết thúc? | Có nếu source thực sự phát complete; còn có thể là complete do toán tử | Có nếu source thực sự phát error; còn có thể là lỗi do toán tử | Không nhất thiết; có thể chỉ một consumer tách khỏi nguồn |
| Có phải tín hiệu thành công nghiệp vụ? | Không tự động | Không | Không |

Cần phân biệt **complete mà observer thấy** với **complete do source gốc phát**. Ví dụ:

```ts
import { interval, take } from 'rxjs';

interval(1000).pipe(
  take(2)
).subscribe({
  next: console.log,
  complete: () => console.log('Hoàn tất sau hai giá trị')
});
```

`interval` gốc không có điểm kết thúc tự nhiên, nhưng `take(2)` phát `complete` cho observer khi nhận đủ hai giá trị và hủy subscription vào nguồn gốc. Kết quả là callback `complete` chạy ở **đầu ra của `take`**, dù source gốc không tự complete.

## 7. Toán tử thay đổi cách luồng kết thúc

### 7.1. `take(n)`: tự hoàn tất đầu ra sau đủ giá trị

`take(3)` chuyển một luồng liên tục thành một luồng hữu hạn: sau `next` thứ ba, nó gửi `complete` xuống dưới và hủy đăng ký nguồn ở trên. Với `take(0)`, đầu ra hoàn tất ngay mà không cần lấy giá trị.

```ts
const firstThree$ = interval(500).pipe(take(3));
// Giá trị: 0, 1, 2; sau đó complete.
```

Đừng nhầm “upstream bị hủy” với “downstream không nhận complete”. Một toán tử có thể **gửi complete xuống dưới** đồng thời **hủy upstream**.

### 7.2. `takeUntil(notifier$)`: notifier phát `next` thì đầu ra hoàn tất

```ts
import { Subject, interval, takeUntil } from 'rxjs';

const stop$ = new Subject<void>();

const subscription = interval(500).pipe(
  takeUntil(stop$)
).subscribe({
  next: value => console.log(value),
  complete: () => console.log('Đầu ra đã complete')
});

// Sau một thời gian:
stop$.next(); // Đầu ra complete, subscription với interval bị hủy.
```

Chi tiết dễ quên: nếu `stop$` chỉ gọi `complete()` mà **không phát `next`**, `takeUntil` **không dừng** luồng nguồn. Bởi vậy notifier phải phát một giá trị để báo điều kiện dừng. Với notifier báo lỗi, `takeUntil` chuyển lỗi đó ra đầu ra.

### 7.3. `switchMap`: hủy luồng con trước, không hoàn tất luồng ngoài

Khi người dùng nhập tìm kiếm mới, yêu cầu cũ thường không còn giá trị. `switchMap` nhận từng giá trị của nguồn ngoài và chuyển sang Observable mới; khi nguồn ngoài phát giá trị tiếp theo, nó **unsubscribe khỏi Observable bên trong trước đó**.

```ts
import { Subject, switchMap, finalize } from 'rxjs';

const query$ = new Subject<string>();

const results$ = query$.pipe(
  switchMap(query =>
    api.search(query).pipe(
      finalize(() => console.log('Đóng request của:', query))
    )
  )
);

const subscription = results$.subscribe({
  next: products => console.log(products),
  complete: () => console.log('Luồng tìm kiếm kết thúc')
});

query$.next('angular');
query$.next('rxjs'); // Hủy inner request "angular" nếu còn hoạt động.
// callback complete của results$ không chạy chỉ vì request cũ bị hủy.
```

Dòng log `finalize` cho `angular` có thể xuất hiện do **hủy**, không có nghĩa tìm kiếm `angular` thành công. Sau đó `results$` tiếp tục nhận query mới. Nếu nguồn ngoài `query$` hoàn tất, `switchMap` còn chờ Observable con hiện hành kết thúc mới hoàn tất đầu ra (trừ khi đầu ra đã bị hủy bởi cơ chế khác).

Đối với `HttpClient`, unsubscribe thường hủy request ở phía client; không thể mặc định server đã hoàn tác xử lý. Nếu request là thao tác ghi phải thực hiện đầy đủ, không nên chọn `switchMap` chỉ vì muốn “lấy kết quả mới nhất”.

### 7.4. `catchError`: thay terminal error bằng một Observable khác

Khi source phát `error`, `catchError` có thể chuyển sang Observable thay thế:

```ts
import { catchError, of } from 'rxjs';

const safeResult$ = api.search('angular').pipe(
  catchError(error => {
    console.error('Search failed:', error);
    return of([]); // Phát [] qua next, sau đó complete.
  })
);
```

Observer của `safeResult$` sẽ nhận `next([])` rồi `complete` nếu request lỗi; **không nhận terminal `error` cũ**. Nếu trả `EMPTY`, đầu ra sẽ complete mà không phát giá trị thay thế. Nếu trả `throwError(() => error)`, lỗi vẫn tiếp tục đi xuống. `catchError` không tự động biến lỗi thành một “success” hợp lệ; việc chọn fallback phải phù hợp nghiệp vụ.

**Vị trí của `catchError` quyết định luồng nào sống tiếp.** Với form tìm kiếm:

```ts
// KHÔNG PHÙ HỢP nếu muốn vẫn nghe lần nhập tiếp theo sau một request lỗi:
const result$ = query$.pipe(
  switchMap(query => api.search(query)),
  catchError(() => of([]))
);
// Sau khi một HTTP lỗi, Observable thay thế of([]) sẽ hoàn tất,
// và kết quả của các query tiếp theo không còn đi qua subscription này.
```

Giải pháp thường dùng là bắt lỗi **bên trong** từng Observable con:

```ts
const result$ = query$.pipe(
  switchMap(query =>
    api.search(query).pipe(
      catchError(() => of([]))
    )
  )
);
// Một request lỗi chỉ kết thúc inner tương ứng;
// subscription vào query$ vẫn có thể nhận từ khóa mới.
```

Trong ứng dụng thực tế, dùng một trạng thái `error` riêng tốt hơn việc trả `[]` chung cho cả “không tìm thấy dữ liệu” và “mất kết nối”.

### 7.5. Nguồn chia sẻ: hủy một người nghe chưa chắc dừng producer

```ts
import { interval, shareReplay } from 'rxjs';

const sharedTicks$ = interval(1000).pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);

const a = sharedTicks$.subscribe(value => console.log('A', value));
const b = sharedTicks$.subscribe(value => console.log('B', value));

a.unsubscribe(); // B còn nhận tick.
b.unsubscribe(); // Không còn người nghe; refCount ngắt upstream.
```

`refCount: true` có nghĩa khi số subscriber về 0, luồng chia sẻ ngắt subscription ở upstream. Nếu dùng cấu hình chia sẻ khác hoặc một nguồn bên ngoài như WebSocket tự quản lý, hủy một observer có thể không giải phóng producer chung. Vì vậy khi thấy tài nguyên vẫn chạy, kiểm tra **quyền sở hữu subscription và cách chia sẻ**, không chỉ tìm chỗ gọi `unsubscribe`.

## 8. Angular: vòng đời luồng dữ liệu thường gặp

| Nguồn/đường xử lý | Đặc điểm thường gặp | Cách quản lý |
| --- | --- | --- |
| `HttpClient.get<T>()` | Thường phát một response rồi `complete`; lỗi thì `error` | Với subscription thủ công, vẫn cân nhắc hủy khi component mất hiệu lực hoặc yêu cầu cũ không còn cần thiết |
| `FormControl.valueChanges` | Phát theo tương tác, không tự hoàn tất chỉ vì người dùng ngừng nhập | Dùng vòng đời component, `takeUntilDestroyed`, hoặc chuyển thành Signal |
| `Router.events` | Luồng sự kiện điều hướng kéo dài trong lúc ứng dụng hoạt động | Quản lý subscription theo nhu cầu vòng đời |
| `interval`/WebSocket | Có thể chạy rất lâu hoặc không kết thúc tự nhiên | Có cơ chế hủy/teardown rõ ràng |
| `toSignal(observable$)` | Chuyển giá trị Observable sang Signal, tự quản lý subscription theo injection context mặc định | Dùng injection context phù hợp; chú ý trạng thái ban đầu và lỗi đầu vào |
| NgRx `Actions`/Effects | Xử lý nhiều action xuyên suốt vòng đời tính năng/ứng dụng | Đảm bảo một lần IO lỗi không vô tình kết thúc chuỗi xử lý yêu cầu tiếp theo |

### 8.1. `takeUntilDestroyed` và điểm đặt toán tử

Trong Angular hiện đại, `takeUntilDestroyed` từ `@angular/core/rxjs-interop` dùng `DestroyRef` để dừng Observable khi ngữ cảnh bị hủy:

```ts
import { Component, DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { interval } from 'rxjs';

@Component({ selector: 'app-counter', template: '' })
class CounterComponent {
  private readonly destroyRef = inject(DestroyRef);

  constructor() {
    interval(1000).pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe({
      next: value => console.log(value),
      complete: () => console.log('Hoàn tất ở đầu ra takeUntilDestroyed')
    });
  }
}
```

Tại thời điểm destroy, notifier nội bộ khiến **đầu ra của `takeUntilDestroyed` complete** và upstream bị hủy. Điều này **không đồng nghĩa `interval` gốc tự phát complete**. Đây là ví dụ rõ nhất cho khác biệt giữa hoàn tất tại một tầng của chuỗi và hoàn tất của nguồn gốc.

Khi dùng toán tử tạo subscription con như `switchMap`, thường đặt `takeUntilDestroyed` **sau** chuỗi xử lý đó để việc hủy toàn bộ subscription cuối cùng cũng hủy request con đang chạy:

```ts
this.queryControl.valueChanges.pipe(
  switchMap(query => this.api.search(query)),
  takeUntilDestroyed(this.destroyRef)
).subscribe(...);
```

Nếu đặt `takeUntilDestroyed` trước `switchMap`, khi nguồn ngoài complete do destroy, `switchMap` có thể tiếp tục chờ inner Observable hiện hành kết thúc. Vị trí toán tử vì thế ảnh hưởng trực tiếp tới vòng đời tác vụ bất đồng bộ.

### 8.2. Một ví dụ Angular hoàn chỉnh: tìm kiếm và trạng thái rõ ràng

Tình huống: người dùng nhập từ khóa; kết quả chỉ hợp lệ cho từ khóa mới nhất; component bị hủy thì request đang chờ không được cập nhật giao diện. Ta cần phân biệt `idle`, `loading`, `success` và `error`.

Ví dụ giả định ứng dụng đã cấu hình `provideHttpClient()`:

```ts
import { Component, DestroyRef, inject, Injectable, signal } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { HttpClient } from '@angular/common/http';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  Observable,
  of,
  startWith,
  switchMap
} from 'rxjs';

interface Product {
  id: string;
  name: string;
}

type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'success'; items: Product[] }
  | { kind: 'error'; message: string };

@Injectable({ providedIn: 'root' })
export class ProductApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<Product[]> {
    return this.http.get<Product[]>('/api/products', {
      params: { q: query }
    });
  }
}

@Component({
  selector: 'app-product-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <input [formControl]="queryControl" aria-label="Tìm sản phẩm" />
    @if (state().kind === 'loading') {
      <p>Đang tải...</p>
    } @else if (state().kind === 'error') {
      <p>Không tải được sản phẩm.</p>
    } @else if (state().kind === 'success') {
      <p>Đã tải kết quả.</p>
    }
  `
})
export class ProductSearchComponent {
  private readonly api = inject(ProductApi);
  private readonly destroyRef = inject(DestroyRef);

  readonly queryControl = new FormControl('', { nonNullable: true });
  readonly state = signal<SearchState>({ kind: 'idle' });

  constructor() {
    this.queryControl.valueChanges.pipe(
      startWith(this.queryControl.value),
      debounceTime(250),
      map(query => query.trim()),
      distinctUntilChanged(),
      switchMap(query => {
        if (!query) {
          return of<SearchState>({ kind: 'idle' });
        }

        return this.api.search(query).pipe(
          map(items => ({ kind: 'success', items } as const)),
          catchError(() =>
            of<SearchState>({
              kind: 'error',
              message: 'Không thể tải sản phẩm'
            })
          ),
          startWith({ kind: 'loading' } as const)
        );
      }),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(state => this.state.set(state));
  }
}
```

Diễn giải vòng đời:

1. `valueChanges` phát khi người dùng nhập. `debounceTime` giảm số lần tìm kiếm; `distinctUntilChanged` bỏ giá trị trùng sau chuẩn hóa.
2. `switchMap` dừng theo dõi request trước nếu có query mới. Kết quả cũ không đi qua subscriber cuối.
3. `startWith` ở trong request phát trạng thái `loading` cho mỗi từ khóa hợp lệ.
4. `catchError` ở **trong** request chuyển HTTP error thành trạng thái `error`, nhờ vậy luồng input vẫn sống để nghe lần gõ tiếp theo.
5. `takeUntilDestroyed` đóng subscription của component và request con hiện hành khi destroy.
6. Luồng response thành công phát `SearchState` qua `next`. Nó hoàn tất ở cấp request HTTP, nhưng luồng toàn cục `valueChanges → switchMap` vẫn tiếp tục nghe input. Không cần dùng `complete` để đánh dấu một lượt tìm kiếm thành công.

**Một lựa chọn thiết kế:** khi tải query mới, ví dụ này thay state cũ bằng `loading`. Nếu cần giữ kết quả cũ trên giao diện trong lúc tải, mô hình trạng thái phải ghi rõ đó là dữ liệu cũ. Không nên trộn chúng với kết quả chính thức của query mới.

### 8.3. Không gắn trạng thái thành công vào `finalize`

Đoạn code sau dễ sinh lỗi khi request bị hủy:

```ts
// PHẢN VÍ DỤ: finalize không chứng minh request thành công.
this.api.search(query).pipe(
  finalize(() => this.status.set('success'))
).subscribe(items => this.products.set(items));
```

Nếu người dùng đổi từ khóa và `switchMap` hủy request cũ, `finalize` vẫn chạy và có thể đặt trạng thái `success` sai. Tương tự, bật/tắt một spinner dùng chung bằng `finalize(() => loading.set(false))` từ nhiều request song song có thể khiến request cũ tắt spinner của request mới.

Hãy chuyển trạng thái theo **sự kiện kết quả cụ thể**: `loading` khi bắt đầu lượt tìm, `success` trong `next` của kết quả hợp lệ, `error` khi nhận lỗi tương ứng. Dùng `finalize` để dọn tài nguyên hoặc ghi telemetry; nếu bắt buộc tác động lên trạng thái dùng chung, cần kiểm tra `requestId` còn là lượt hiện hành.

## 9. NgRx: xử lý lỗi để luồng action tiếp tục hoạt động

Trong NgRx, effect thường nghe nhiều action từ `Actions`. Nếu hiệu ứng IO ném terminal error ra ngoài chuỗi xử lý, subscription của effect đang chạy sẽ bị ảnh hưởng. NgRx có cơ chế xử lý lỗi effect mặc định trong một số cấu hình, nhưng mã nên **chủ động bắt lỗi ở mức request** thay vì dựa vào tái đăng ký tự động.

Ví dụ ý tưởng:

```ts
readonly loadProducts$ = createEffect(() =>
  this.actions$.pipe(
    ofType(ProductActions.loadRequested),
    switchMap(({ query }) =>
      this.api.search(query).pipe(
        map(items =>
          ProductActions.loadSucceeded({ query, items })
        ),
        catchError(() =>
          of(ProductActions.loadFailed({
            query,
            message: 'Không thể tải dữ liệu'
          }))
        )
      )
    )
  )
);
```

Với cách này:

- Mỗi `loadRequested` phát sinh một request tương ứng.
- `switchMap` hủy theo dõi request cũ khi cần ưu tiên yêu cầu mới nhất.
- Thành công/lỗi được biểu diễn bằng **action qua `next`**, để reducer cập nhật `success` hoặc `error`.
- `catchError` nằm trong luồng con nên một lần lỗi không buộc effect ngừng nghe các action tiếp theo.
- `complete` của từng HTTP request không đồng nghĩa toàn bộ effect hoàn tất; người dùng còn có thể dispatch yêu cầu khác.

Nếu nghiệp vụ yêu cầu *mọi lệnh ghi* được hoàn thành, cần cân nhắc `concatMap` hoặc chiến lược phù hợp thay vì `switchMap`. Toán tử quyết định quyền hủy tác vụ, nên phải khớp với yêu cầu nghiệp vụ.

## 10. Lỗi thường gặp khi hiểu sai vòng đời

| Nhầm lẫn | Hậu quả | Cách sửa |
| --- | --- | --- |
| “`unsubscribe` sẽ gọi callback `complete`.” | Không chạy logic tưởng rằng ở `complete` khi component destroy | Dùng `finalize`/teardown cho dọn tài nguyên; xử lý kết quả thành công bằng sự kiện riêng |
| “`finalize` nghĩa là request xong thành công.” | Cập nhật success sau khi hủy hoặc lỗi | Ghi success từ response hợp lệ hoặc action thành công |
| “Mọi Observable đều tự complete.” | Subscription dài hạn có thể tồn tại sau khi UI không còn cần | Dùng `takeUntilDestroyed`, unsubscribe hoặc cơ chế quản lý vòng đời thích hợp |
| “HTTP complete thì người dùng đã nhận dữ liệu hợp lệ.” | Xóa trạng thái lỗi/rỗng; coi complete như payload | Kiểm tra `next`/body và state nghiệp vụ |
| “`takeUntil` dừng khi notifier complete.” | Luồng nguồn vẫn chạy | Notifier cần phát `next` để kích hoạt kết thúc |
| “`switchMap` cancel inner thì outer cũng complete.” | UI không tiếp tục nghe tìm kiếm mới | Hiểu vòng đời riêng của outer và inner |
| “Đặt `catchError` ngoài `switchMap` không ảnh hưởng lượt sau.” | Một request lỗi làm luồng thay thế kết thúc, mất khả năng nghe input mới | Bắt lỗi trong từng inner request |
| “Dùng `EMPTY` để bỏ lỗi là đủ.” | UI có thể kẹt ở `loading` vì không có trạng thái kết quả được phát | Phát trạng thái lỗi rõ ràng, hoặc có chính sách retry xác định |
| “Hủy một subscription sẽ tắt mọi subscriber.” | Những subscriber khác vẫn chạy hoặc nguồn chia sẻ bị hiểu sai | Kiểm tra `Subject`, `shareReplay` và quyền sở hữu nguồn |
| “Exception trong callback `next` là thông báo `error` của producer.” | Dựa sai vào `catchError` để bắt lỗi từ chính code xử lý trong observer | Bắt lỗi ở đúng biên ứng dụng; phân biệt lỗi logic callback với lỗi kênh Observable |

Một lưu ý khi xử lý callback: nếu code trong hàm `next` của chính observer ném exception, đó không phải là cách hợp lệ để phát thông báo `error` từ source. `catchError` được đặt trên chuỗi Observable không mặc nhiên trở thành bộ bắt exception cho mọi đoạn mã chạy ngoài chuỗi toán tử.

## 11. Kiểm thử khác biệt giữa hoàn tất và hủy

Vòng đời Observable nên được kiểm thử qua **thông báo nhận được**, **số lần teardown** và **dữ liệu bị chặn sau khi hủy**. Các ví dụ dưới đây theo phong cách Jasmine/Jest với RxJS, không cần HTTP thực.

### 11.1. Hủy không gọi `complete` nhưng vẫn chạy `finalize`

```ts
import { Subject, finalize } from 'rxjs';

it('unsubscribe không phát complete', () => {
  const source$ = new Subject<number>();
  const received: number[] = [];
  let completed = 0;
  let finalized = 0;

  const subscription = source$.pipe(
    finalize(() => finalized++)
  ).subscribe({
    next: value => received.push(value),
    complete: () => completed++
  });

  source$.next(1);
  subscription.unsubscribe();
  source$.next(2);
  source$.complete();

  expect(received).toEqual([1]);
  expect(completed).toBe(0);
  expect(finalized).toBe(1);
  expect(subscription.closed).toBe(true);
});
```

Nhận xét: `source$.complete()` diễn ra **sau** khi subscription này hủy nên observer không nhận thông báo. `finalize` chạy đúng một lần khi subscription đóng.

### 11.2. Complete và error là hai đường terminal khác nhau

```ts
import { of, throwError, finalize } from 'rxjs';

it('complete và error không chạy cùng một callback terminal', () => {
  const events: string[] = [];

  of(1).pipe(
    finalize(() => events.push('finalized-success'))
  ).subscribe({
    next: () => events.push('next'),
    error: () => events.push('error'),
    complete: () => events.push('complete')
  });

  throwError(() => new Error('failed')).pipe(
    finalize(() => events.push('finalized-error'))
  ).subscribe({
    error: () => events.push('error')
  });

  expect(events).toEqual([
    'next',
    'complete',
    'finalized-success',
    'error',
    'finalized-error'
  ]);
});
```

### 11.3. Request cũ bị hủy nhưng luồng tìm kiếm chưa complete

```ts
import { Subject, switchMap, finalize } from 'rxjs';

it('switchMap bỏ inner cũ khi query mới đến', () => {
  const query$ = new Subject<'old' | 'new'>();
  const oldResponse$ = new Subject<string>();
  const newResponse$ = new Subject<string>();
  const received: string[] = [];
  let oldFinalized = 0;
  let outerCompleted = 0;

  const subscription = query$.pipe(
    switchMap(query =>
      query === 'old'
        ? oldResponse$.pipe(
            finalize(() => oldFinalized++)
          )
        : newResponse$
    )
  ).subscribe({
    next: value => received.push(value),
    complete: () => outerCompleted++
  });

  query$.next('old');
  query$.next('new');    // Inner "old" bị unsubscribe.
  oldResponse$.next('stale');
  newResponse$.next('fresh');

  expect(oldFinalized).toBe(1);
  expect(received).toEqual(['fresh']);
  expect(outerCompleted).toBe(0);

  subscription.unsubscribe();
});
```

Kiểm thử này chứng minh đồng thời ba điều: hủy inner làm `finalize` chạy; kết quả cũ bị bỏ qua; và việc chuyển inner không tự gửi `complete` cho observer ngoài.

Đối với thao tác theo thời gian thực, có thể dùng `TestScheduler`/marble để kiểm tra thứ tự phát xạ và subscription. Với Angular HTTP testing, xác minh các request được gửi, request cũ bị hủy ở client, kết quả mới cập nhật đúng state và destroy không còn cập nhật component.

### 11.4. Những trường hợp bổ sung nên thử

- `EMPTY` complete mà không có `next`; `NEVER` không phát và không tự complete.
- `take(2)` tạo đúng hai giá trị, complete đầu ra và dọn subscription upstream.
- Notifier của `takeUntil` chỉ complete, **không có next**: nguồn vẫn chạy.
- Notifier `takeUntilDestroyed` phát do destroy: đầu ra complete và inner request bị hủy.
- `catchError` nằm bên trong `switchMap`: request đầu lỗi, query tiếp theo vẫn có thể trả thành công.
- Hai subscriber của `Subject`: hủy một subscriber không làm subscriber kia ngừng nhận.
- Request A trả chậm hơn B sau khi người dùng đổi bộ lọc: chỉ kết quả của B được hiển thị.
- Một luồng được chia sẻ: subscriber cuối hủy thì upstream giải phóng khi `refCount: true`.

## 12. Bài thực hành: dự đoán thông báo và dọn dẹp

Giả sử trang tìm khóa học dùng `query$`, `switchMap` và `api.search(q)`. Mỗi lời gọi API trả về Observable HTTP chỉ phát **một lần** rồi hoàn tất nếu thành công. Có logging trong `finalize` của mỗi request, và logging trong callback `complete` của subscription ngoài:

```ts
const results$ = query$.pipe(
  switchMap(q =>
    api.search(q).pipe(
      finalize(() => console.log('teardown', q))
    )
  ),
  takeUntilDestroyed(destroyRef)
);

results$.subscribe({
  next: courses => console.log('next', courses),
  error: err => console.log('error', err),
  complete: () => console.log('complete outer')
});
```

Dữ kiện giả lập:

1. `t = 0 ms`: `query$` phát `'angular'`, request A bắt đầu.
2. `t = 100 ms`: `query$` phát `'rxjs'`, request B bắt đầu khi A chưa phản hồi.
3. `t = 180 ms`: phía server có thể vẫn xử lý A và trả kết quả, nhưng subscription A đã bị hủy.
4. `t = 250 ms`: B trả về mảng khóa học và hoàn tất.
5. `t = 400 ms`: component bị destroy; `query$` chưa tự complete.

**Yêu cầu:**

1. Có bao nhiêu lần `next` từ hai request được gửi tới observer ngoài? Giá trị thuộc request nào?
2. `finalize` cho A và B chạy trong trường hợp nào? Nó có chứng minh thành công không?
3. Callback `complete outer` có chạy khi B hoàn tất không? Có chạy khi component destroy không? Vì sao?
4. Nếu B lỗi mà không có `catchError`, callback nào chạy? `query$` phát từ khóa mới sau đó có còn được xử lý bởi subscription này không?
5. Sửa đoạn mã để lỗi của một request được chuyển thành `{ kind: 'error' }` và những lần tìm kiếm kế tiếp vẫn hoạt động.

### Tự đối chiếu

1. **Một lần `next`** được chuyển tới observer ngoài, đến từ B tại `t = 250 ms`. Kết quả A không đi qua vì subscription A bị `switchMap` hủy ở `t = 100 ms`.
2. `finalize(A)` chạy do **unsubscribe** tại `t = 100 ms`. `finalize(B)` chạy do B **complete** sau response ở `t = 250 ms`. Cả hai cùng log teardown nhưng lý do khác nhau.
3. B complete chỉ kết thúc **inner**, không complete toàn bộ `results$`. Khi component bị destroy, `takeUntilDestroyed` phát điều kiện dừng làm **đầu ra của nó complete**, nên callback `complete outer` chạy trong kịch bản này. `query$` gốc vẫn có thể tồn tại.
4. Nếu B phát terminal `error` không được bắt, observer ngoài nhận `error`, không nhận `complete`; subscription ngoài đóng, nên query mới không còn được xử lý bởi subscription ấy.
5. Đặt `catchError` trong inner:

```ts
const results$ = query$.pipe(
  switchMap(q =>
    api.search(q).pipe(
      map(courses => ({ kind: 'success' as const, courses })),
      catchError(() => of({ kind: 'error' as const })),
      finalize(() => console.log('teardown', q))
    )
  ),
  takeUntilDestroyed(destroyRef)
);
```

Trong cách sửa, trạng thái lỗi được phát qua `next`; inner hoàn tất; luồng ngoài vẫn tiếp tục nghe các query sau đó.

## 13. Checklist trước khi review code Observable

- Mỗi `subscribe` nhận **`next`, `error` hay `complete`** ở đâu? Luồng có điểm kết thúc tự nhiên không?
- Logic thành công nghiệp vụ đã đặt tại response/action đúng thay vì `complete` hoặc `finalize` chưa?
- Timer, event listener, WebSocket, subscription dài hạn có đường teardown rõ ràng chưa?
- Có kiểm tra trường hợp subscription bị **hủy** mà callback `complete` không chạy không?
- `takeUntilDestroyed` có nằm ở vị trí đảm bảo hủy các inner Observable còn hoạt động không?
- `catchError` có ở đúng phạm vi để một HTTP lỗi không kết thúc cả chuỗi xử lý đầu vào không?
- Khi `switchMap` đổi request, kết quả cũ có bị chặn không? Khi cần thực hiện mọi tác vụ ghi, đã chọn toán tử đồng thời phù hợp chưa?
- Một sự kiện “danh sách rỗng” có được biểu diễn là dữ liệu/thành công hợp lệ, tách khỏi lỗi và hoàn tất luồng không?
- Test có phân biệt callback `complete`, `error`, `finalize`; theo dõi số lần teardown và xác minh không có `next` sau unsubscribe chưa?

**Điều cần nhớ:** `next` truyền dữ liệu, `error` và `complete` là hai thông báo kết thúc loại trừ nhau, còn `unsubscribe` là hành động ngừng theo dõi. **Teardown/`finalize` có thể chạy trong cả ba đường**, vì vậy việc một tài nguyên được dọn không cho biết yêu cầu đã thành công. Phân biệt đúng các vòng đời này giúp tổ chức luồng Angular với Signals, RxJS và NgRx rõ ràng, chủ động hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái một cách chính xác.
