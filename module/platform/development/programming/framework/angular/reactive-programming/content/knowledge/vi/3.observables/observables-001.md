# Observable, Observer, Subscription và hợp đồng thông báo

Trong Angular, dữ liệu có thể xuất hiện theo thời gian: người dùng nhập chữ, HTTP trả phản hồi, WebSocket gửi bản tin hoặc một bộ đếm phát nhịp. **Observable** của RxJS biểu diễn một nguồn thông báo theo thời gian; **Observer** nhận các thông báo ấy; **Subscription** đại diện cho quan hệ đăng ký và quyền dừng công việc đang diễn ra. Phân biệt được ba vai trò này giúp lập trình viên tổ chức trạng thái, xử lý bất đồng bộ và tránh để tác vụ cũ tiếp tục cập nhật giao diện.

Bài thuộc chương **Observable** của module **ANGULAR_REACTIVE_PROGRAMMING**, tập trung vào tổ chức trạng thái và luồng sự kiện trong Angular bằng Signals, RxJS và NgRx, kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Ở đây, mục tiêu trước hết là hiểu **hợp đồng thông báo** mà các cơ chế đó dựa vào.

Sau bài này, bạn có thể:

1. Giải thích khác nhau giữa Observable, Observer và Subscription.
2. Dự đoán chính xác chuỗi thông báo `next`, `error`, `complete` và kết quả của `unsubscribe`.
3. Tạo Observable có hàm dọn dẹp tài nguyên và biết khi nào hàm đó chạy.
4. Nhận diện nguồn cold/hot, tác động của việc đăng ký nhiều lần và cách dùng Observable trong Angular.
5. Kiểm tra hành vi hoàn thành, lỗi, hủy và chuyển đổi luồng bằng các ví dụ có thể chạy.

## 1. Một luồng thông báo là gì?

Giá trị thông thường được đọc tại một thời điểm; Observable mô tả **cách các giá trị và tín hiệu kết thúc được phát ra theo thời gian**. Mỗi lần gọi `subscribe` thiết lập một quan hệ giữa nguồn và người nhận; nguồn có thể gửi không, một hoặc nhiều giá trị trước khi kết thúc, hoặc tiếp tục vô thời hạn.

```text
Giá trị đồng bộ:       getTotal() ───────► 42

Luồng Observable:     subscribe
                         │
Thời gian  ──────────────┼── next(2) ── next(4) ── next(6) ── complete()
```

Ví dụ một lần gọi HTTP thường phát một response rồi hoàn thành. Một luồng sự kiện `click` có thể liên tục phát các lần nhấp và không tự hoàn thành khi trang vẫn còn hoạt động. Một luồng timer cũng có thể được thiết kế để phát mãi cho đến khi người dùng hủy đăng ký.

### Ba đối tượng có trách nhiệm khác nhau

| Khái niệm | Trách nhiệm | Thao tác thường gặp |
| --- | --- | --- |
| **Observable** (`Observable<T>`) | Mô tả nguồn thông báo và cách đăng ký nguồn | Tạo bằng `new Observable`, `of`, `interval`, `fromEvent`, `HttpClient.get`; biến đổi với `pipe` |
| **Observer** (`Observer<T>` hoặc observer một phần) | Nhận thông báo từ nguồn | Cung cấp callback `next`, `error`, `complete` cho `subscribe` |
| **Subscription** (`Subscription`) | Nắm quyền hủy quan hệ đăng ký và dọn tài nguyên | Nhận từ `subscribe`, gọi `unsubscribe`, xem `closed` |

Sơ đồ quan hệ:

```mermaid
flowchart LR
    S["Observable (nguồn)"] -->|"next / error / complete"| O["Observer (người nhận)"]
    O -. "subscribe(observer)" .-> S
    S -->|"trả về"| U["Subscription"]
    U -. "unsubscribe()" .-> S
    S -. "teardown tài nguyên" .-> R["Timer, listener, request..."]
```

**Đừng đồng nhất Observer và Subscription.** Observer quyết định *xử lý thông báo thế nào*; Subscription quyết định *có tiếp tục nhận thông báo và giữ tài nguyên hay không*. RxJS có kiểu `Subscriber` nội bộ tích hợp khả năng nhận thông báo và quản lý đăng ký, nhưng mã ứng dụng thường chỉ cần truyền observer cho `subscribe` và giữ `Subscription` trả về.

## 2. Hợp đồng thông báo: `next`, `error`, `complete`

Một Observable tuân thủ hợp đồng sau:

```text
next(value)* → [complete() | error(reason)]
```

Ký hiệu `*` nghĩa là phát `next` từ **0 đến nhiều lần**; phần trong ngoặc vuông là **tùy chọn** vì có nguồn không tự kết thúc. Nếu có tín hiệu kết thúc, nguồn chỉ được chọn **một trong hai**: `complete` hoặc `error`. Sau tín hiệu kết thúc, observer không nhận thêm thông báo nào.

| Thông báo | Ý nghĩa | Có giá trị dữ liệu? | Có kết thúc luồng? |
| --- | --- | --- | --- |
| `next(value)` | Có một giá trị mới | Có: `value` | Không |
| `error(reason)` | Nguồn thất bại và chấm dứt | Có: đối tượng lỗi/nguyên nhân | Có, kết thúc bất thường |
| `complete()` | Nguồn kết thúc bình thường | Không | Có, kết thúc bình thường |

Các chuỗi hợp lệ:

```text
A:  next(1) ── next(2) ── complete()
B:  next(1) ── error("Mất kết nối")
C:  complete()                    // không phát giá trị nào
D:  next(1) ── next(2) ── ...     // chưa có tín hiệu kết thúc
```

Các chuỗi như `complete() → next(3)`, `error(e) → complete()` hoặc `complete() → error(e)` đều **vi phạm hợp đồng thông báo**. Khi nguồn đã đóng, RxJS không chuyển các thông báo muộn ấy đến observer.

Có ba điểm dễ nhầm:

- **`complete` không có nghĩa là “đã nhận một giá trị”.** Một Observable có thể hoàn thành mà chưa từng phát `next`, như `EMPTY`.
- **`error` là một thông báo kết thúc, không phải giá trị `next`.** Nếu muốn hiển thị lỗi như dữ liệu trạng thái, cần chuyển nó thành giá trị bằng cơ chế thích hợp, chẳng hạn `catchError(() => of({ status: 'error' }))`.
- **`unsubscribe` không phải thông báo thứ tư.** Đây là hành động của phía đăng ký để dừng nhận và dọn tài nguyên. Nó **không tự gọi** callback `complete` của observer.

## 3. Observable được tạo và chạy khi nào?

Xét một Observable tự tạo. Producer phát ba số, mỗi số cách nhau khoảng 250 ms, rồi hoàn thành:

```ts
import { Observable } from 'rxjs';

const numbers$ = new Observable<number>(observer => {
  console.log('Bắt đầu producer');

  let value = 0;
  const timerId = setInterval(() => {
    value += 1;
    observer.next(value);

    if (value === 3) {
      observer.complete();
    }
  }, 250);

  // Teardown: dọn timer khi hoàn thành, lỗi hoặc hủy đăng ký.
  return () => {
    clearInterval(timerId);
    console.log('Đã dọn timer');
  };
});

console.log('Đã tạo Observable');
```

Ở thời điểm định nghĩa `numbers$`, đoạn callback truyền cho `new Observable` **chưa chạy**. Với Observable lạnh tự tạo này, mỗi lần `subscribe` sẽ chạy producer một lần:

```ts
const subscription = numbers$.subscribe({
  next: value => console.log('Giá trị:', value),
  error: error => console.error('Lỗi:', error),
  complete: () => console.log('Hoàn thành'),
});
```

Kết quả thông thường:

```text
Bắt đầu producer
Giá trị: 1
Giá trị: 2
Giá trị: 3
Hoàn thành
Đã dọn timer
```

`subscribe` trả về `Subscription` ngay sau khi việc đăng ký được thiết lập. Với timer bất đồng bộ, có thể giữ biến này để dừng trước hạn. Với nguồn **đồng bộ** như `of(1, 2, 3)`, toàn bộ `next` và `complete` có thể xảy ra **ngay trong lúc gọi `subscribe`**; khi hàm trả về, Subscription đã đóng.

> Observable thường được mô tả là *lazy*: định nghĩa luồng chưa tự chạy việc phát sinh dữ liệu. Tuy nhiên, việc subscribe có tạo producer độc lập hay kết nối vào nguồn đang hoạt động còn phụ thuộc vào tính **cold/hot** của nguồn; không phải mọi Observable đều phát lại cùng một lịch sử giá trị.

## 4. Observer: viết bộ xử lý cho từng loại thông báo

Observer đầy đủ có ba callback:

```ts
import { Observer, of } from 'rxjs';

const receiver: Observer<number> = {
  next: value => console.log('Nhận', value),
  error: err => console.error('Nhận lỗi', err),
  complete: () => console.log('Nguồn hoàn thành'),
};

of(10, 20, 30).subscribe(receiver);
```

Trong ứng dụng, RxJS cho phép truyền **observer một phần**, nghĩa là chỉ khai báo các callback cần dùng:

```ts
of(10, 20).subscribe({
  next: value => console.log(value),
});
```

Dù `error` có thể bỏ qua về mặt cú pháp, **nguồn có khả năng lỗi nên có chiến lược xử lý lỗi**: cung cấp `error` hoặc xử lý trong pipeline. Nếu luồng phát lỗi mà không có handler, RxJS sẽ báo lỗi chưa được xử lý; không nên để mặc định như một cách quản lý lỗi ứng dụng.

Một `Observer` **không** điều khiển `next` nào được gửi. Nguồn quyết định lúc phát, operator biến đổi hoặc lọc, còn observer xử lý những thông báo đã tới. `Observer` cũng không phải chính `Observable`: một bên là đối tượng nhận, một bên là nguồn có thể đăng ký.

### Ví dụ lỗi và kết thúc loại trừ nhau

```ts
import { Observable } from 'rxjs';

const source$ = new Observable<number>(observer => {
  observer.next(1);
  observer.error(new Error('Nguồn bị lỗi'));

  // Hai dòng này không đến observer vì nguồn đã kết thúc bằng error.
  observer.next(2);
  observer.complete();
});

source$.subscribe({
  next: value => console.log('next:', value),
  error: err => console.log('error:', err.message),
  complete: () => console.log('complete'),
});
```

Kết quả:

```text
next: 1
error: Nguồn bị lỗi
```

Nếu sự cố xuất hiện trong callback bất đồng bộ do bạn tự quản lý (như listener hoặc timer), hãy đưa sự cố đó vào kênh `observer.error(err)` và bảo đảm tài nguyên được dọn. Một exception tự phát sinh trong callback bất đồng bộ bên ngoài cơ chế RxJS không mặc nhiên biến thành thông báo `error` cho subscriber.

## 5. Subscription: hủy không đồng nghĩa hoàn thành

Thử chạy **riêng** tình huống dừng sớm với `numbers$` đã định nghĩa ở phần 3:

```ts
import { finalize } from 'rxjs';

const subscription = numbers$.pipe(
  finalize(() => console.log('finalize đã chạy')),
).subscribe({
  next: value => console.log('Nhận:', value),
  complete: () => console.log('Hoàn thành'),
});

setTimeout(() => {
  subscription.unsubscribe();
  console.log('Đã đóng?', subscription.closed);
}, 600);
```

Thông thường, khi hủy ở mốc 600 ms, observer đã nhận `1` và `2`, nhưng chưa nhận `3`. Lúc đó:

- `unsubscribe()` ngăn phát thêm giá trị đến subscriber đã hủy.
- Teardown của `numbers$` chạy để xóa `setInterval`.
- `finalize` chạy vì luồng bị tháo đăng ký.
- Callback `complete` **không chạy**, do nguồn chưa hoàn thành.
- `subscription.closed` là `true`.

Mốc thời gian trên chỉ để minh họa; thời điểm thực tế phụ thuộc bộ lập lịch JavaScript.

### Dọn tài nguyên là một phần của hợp đồng đăng ký

Hàm được trả từ constructor `new Observable(...)` là **teardown logic**. Nó có thể xóa timer, gỡ DOM listener, đóng kết nối hoặc giải phóng tài nguyên do producer tạo ra. Khi `complete`, `error` hoặc `unsubscribe` làm đăng ký kết thúc, RxJS sẽ dọn các teardown liên quan. Không nên dựa vào việc callback `complete` tự dọn mọi tài nguyên: khi `unsubscribe` xảy ra, callback đó không được gọi.

```ts
import { Observable } from 'rxjs';

const resize$ = new Observable<number>(observer => {
  const onResize = () => observer.next(window.innerWidth);

  window.addEventListener('resize', onResize);

  // Mỗi đăng ký sở hữu listener của riêng nó.
  return () => window.removeEventListener('resize', onResize);
});

const resizeSubscription = resize$.subscribe({
  next: width => console.log('Chiều rộng:', width),
});

// Khi không cần lắng nghe nữa:
resizeSubscription.unsubscribe();
```

Trong RxJS, gọi `unsubscribe()` lặp lại trên một `Subscription` đã đóng không làm đăng ký hoạt động lại. Có thể dùng `Subscription.add(child)` để nhóm nhiều đăng ký hoặc tài nguyên dọn dẹp dưới cùng một chủ sở hữu:

```ts
import { interval, Subscription } from 'rxjs';

const parent = new Subscription();

parent.add(interval(1000).subscribe(value => console.log('A', value)));
parent.add(interval(1500).subscribe(value => console.log('B', value)));

// Dừng cả hai đăng ký con.
parent.unsubscribe();
```

`finalize(callback)` có ích khi cần hành vi dọn dẹp chung cho cả ba trường hợp `complete`, `error` và `unsubscribe`, ví dụ tắt trạng thái xử lý hoặc ghi thông tin quan sát. Callback này **không** thay thế `error` handler và **không** biến hủy đăng ký thành `complete`.

## 6. Cold và hot: nhiều `subscribe` có chia sẻ nguồn không?

Hợp đồng `next/error/complete` giống nhau, nhưng cách một nguồn được tạo hoặc chia sẻ có thể khác:

| Đặc điểm | Cold Observable | Hot Observable |
| --- | --- | --- |
| Quan hệ với subscriber | Mỗi đăng ký thường khởi tạo producer riêng | Nhiều subscriber quan sát cùng nguồn đang phát |
| Lịch sử giá trị | Có thể bắt đầu chuỗi riêng từ đầu cho từng đăng ký | Người đến sau thường bỏ lỡ các giá trị đã phát nếu không có cơ chế replay |
| Ví dụ | `of(...)`, `interval(...)`, `HttpClient.get(...)` thông thường | Sự kiện DOM thực, WebSocket chia sẻ, `Subject` |
| Cần chú ý | Đăng ký nhiều lần có thể tạo nhiều timer hoặc HTTP request | Cần kiểm soát chia sẻ, vòng đời kết nối, đăng ký muộn |

Ví dụ `interval(1000)` là nguồn cold: đăng ký A trước, đăng ký B sau thì mỗi nguồn đếm bắt đầu từ `0` ở lịch riêng của nó.

Ngược lại, `Subject` vừa có thể nhận `next` từ phía ngoài vừa cho nhiều người đăng ký quan sát cùng các giá trị:

```ts
import { Subject } from 'rxjs';

const changes$ = new Subject<string>();

changes$.next('trước khi ai đăng ký'); // Không có ai nhận.

const a = changes$.subscribe(value => console.log('A:', value));
changes$.next('một'); // A nhận.

const b = changes$.subscribe(value => console.log('B:', value));
changes$.next('hai'); // Cả A và B nhận.

a.unsubscribe();
b.unsubscribe();
changes$.complete();
```

Không nên suy diễn rằng “Observable luôn cold” hoặc “Subject phát lại giá trị gần nhất”. `Subject` thông thường không lưu và phát lại dữ liệu trước lúc đăng ký; `BehaviorSubject`, `ReplaySubject` hay các operator chia sẻ/replay có quy tắc riêng.

**Trong Angular:** mỗi lần đăng ký một Observable tạo bởi `HttpClient.get` thường kích hoạt **một yêu cầu HTTP riêng**. Nếu hai nơi cùng đăng ký vào một stream HTTP lạnh, bạn có thể gửi hai request. Chỉ chia sẻ kết quả khi nhu cầu thực sự yêu cầu, với thiết kế rõ ràng về vòng đời cache và đăng ký.

## 7. `pipe` thay đổi luồng, còn `subscribe` kích hoạt việc nhận

Operator tạo một Observable mới có thêm quy tắc biến đổi; bản thân việc nối operator bằng `pipe` thường chưa làm nguồn cold chạy.

```ts
import { filter, map, of, tap } from 'rxjs';

const values$ = of(1, 2, 3, 4).pipe(
  filter(value => value % 2 === 0),
  map(value => value * 10),
  tap(value => console.log('Quan sát trong luồng:', value)),
);

// Khi subscribe, observer nhận 20 và 40 rồi complete.
values$.subscribe({
  next: value => console.log('Observer nhận:', value),
  complete: () => console.log('Xong'),
});
```

Ở đây `filter` và `map` biến đổi dữ liệu; `tap` cho phép quan sát side effect như logging. Không dùng `tap` để âm thầm sao chép giá trị sang nhiều state khác nhau khi có thể dùng giá trị dẫn xuất (`computed` hoặc selector).

Một ví dụ khác về **xử lý lỗi**:

```ts
import { catchError, map, of, throwError } from 'rxjs';

const result$ = throwError(() => new Error('Hỏng API')).pipe(
  map(() => 'Dữ liệu thành công'),
  catchError(() => of('Hiển thị dữ liệu dự phòng')),
);

result$.subscribe({
  next: text => console.log(text), // Hiển thị dữ liệu dự phòng
  complete: () => console.log('Luồng thay thế đã hoàn thành'),
});
```

`catchError` ở ví dụ này **thay** luồng lỗi bằng Observable `of(...)`, nên observer ở cuối nhận giá trị dự phòng rồi `complete`. Điều này khác với một observer nhận callback `error` mà không có phục hồi. Khi lắng nghe nguồn sự kiện dài hạn, vị trí đặt `catchError` rất quan trọng: bắt lỗi ở nhánh request con có thể cho phép các sự kiện tiếp theo tiếp tục hoạt động, trong khi thay toàn bộ luồng bên ngoài có thể khiến nguồn lắng nghe hoàn thành.

## 8. Kết nối Observable với Angular, Signals và hủy HTTP cũ

Trong Angular, một sự kiện nhập liệu có thể đi qua luồng RxJS, kích hoạt HTTP, sau đó cập nhật Signals để giao diện đọc state mới. Ví dụ sau minh họa toàn bộ vòng đời của một subscription do component sở hữu. Endpoint `/api/courses` là minh họa; ứng dụng cần cấu hình `provideHttpClient()`.

```ts
import { HttpClient } from '@angular/common/http';
import {
  Component, DestroyRef, inject, signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject, catchError, distinctUntilChanged, map, of, switchMap, timer } from 'rxjs';

interface Course {
  readonly id: string;
  readonly title: string;
}

type SearchResult =
  | { readonly kind: 'ready'; readonly courses: readonly Course[] }
  | { readonly kind: 'error'; readonly message: string };

@Component({
  selector: 'app-course-search',
  standalone: true,
  template: `
    <input #queryInput (input)="search(queryInput.value)"
           placeholder="Tìm khóa học" />
    @if (error()) {
      <p role="alert">{{ error() }}</p>
    }
    <ul>
      @for (course of courses(); track course.id) {
        <li>{{ course.title }}</li>
      }
    </ul>
  `,
})
export class CourseSearchComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);
  private readonly queryChanges$ = new Subject<string>();

  readonly courses = signal<readonly Course[]>([]);
  readonly error = signal<string | null>(null);

  constructor() {
    this.queryChanges$.pipe(
      map(query => query.trim()),
      distinctUntilChanged(),
      // Mỗi từ khóa mới hủy nhánh chờ và HTTP của từ khóa trước.
      switchMap(query => {
        if (!query) {
          return of<SearchResult>({ kind: 'ready', courses: [] });
        }

        return timer(250).pipe(
          switchMap(() =>
            this.http.get<readonly Course[]>('/api/courses', {
              params: { q: query },
            }).pipe(
              map(courses => ({ kind: 'ready', courses } as const)),
              catchError(() => of({
                kind: 'error',
                message: 'Không tải được khóa học',
              } as const)),
            ),
          ),
        );
      }),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(result => {
      if (result.kind === 'ready') {
        this.courses.set(result.courses);
        this.error.set(null);
      } else {
        this.courses.set([]);
        this.error.set(result.message);
      }
    });
  }

  search(query: string): void {
    this.queryChanges$.next(query);
  }
}
```

Điểm cần quan sát trong ví dụ:

1. `queryChanges$` là nguồn sự kiện, phát giá trị qua `next(query)`; nó không tự phát `complete` cho mỗi lần nhập.
2. `switchMap` chỉ quan tâm nhánh mới nhất. Một truy vấn mới sẽ hủy đăng ký nhánh cũ ngay khi sự kiện vào luồng, kể cả khi nhánh cũ đang chờ 250 ms hoặc đang gọi HTTP.
3. `HttpClient.get` trả Observable; hủy đăng ký thường làm Angular hủy request phía client. Điều này **không bảo đảm** máy chủ đảo ngược mọi công việc đã thực hiện, nhưng kết quả cũ không còn được chuyển cho subscription đã hủy.
4. `catchError` được đặt **bên trong** nhánh HTTP. Khi một request lỗi, nó chuyển lỗi thành `SearchResult` để luồng theo dõi các lần nhập tiếp theo còn hoạt động.
5. `subscribe` cuối cùng cập nhật Signals. `takeUntilDestroyed` đóng subscription theo vòng đời component; không cần gọi `unsubscribe` bằng tay trong `ngOnDestroy`.

**Một khác biệt tinh tế:** HTTP Observable bên trong thường `complete` sau khi trả dữ liệu, nhưng Observable bên ngoài của `queryChanges$` vẫn tiếp tục lắng nghe các từ khóa khác. Vì thế callback `complete` của observer gắn vào chuỗi **ngoài cùng** không chạy sau mỗi request thành công.

Nếu chỉ cần trình bày giá trị từ Observable trong template, Angular `AsyncPipe` cũng có thể đăng ký, trả giá trị mới và hủy đăng ký khi view bị hủy; không cần tự viết `subscribe`. Với phép tính đồng bộ trên state đã có, ưu tiên `computed` của Signals. Với trạng thái chia sẻ qua NgRx, đặt HTTP ở Effect và biến đổi state thuần ở reducer/selector; hợp đồng thông báo RxJS vẫn được giữ nguyên.

## 9. Kiểm thử hợp đồng và vòng đời

Có thể kiểm tra các hành vi này độc lập với giao diện. Ví dụ sử dụng `TestScheduler` để kiểm tra thứ tự giá trị, phép biến đổi và tín hiệu hoàn thành bằng thời gian ảo:

```ts
import { TestScheduler } from 'rxjs/testing';
import { map } from 'rxjs';

const scheduler = new TestScheduler((actual, expected) => {
  expect(actual).toEqual(expected);
});

scheduler.run(({ cold, expectObservable }) => {
  const source$ = cold('--a-b-|', { a: 1, b: 2 });
  const doubled$ = source$.pipe(map(value => value * 2));

  expectObservable(doubled$).toBe('--a-b-|', {
    a: 2,
    b: 4,
  });
});
```

Ký hiệu `a`, `b` chỉ giá trị `next`; dấu `|` chỉ `complete`; dấu `#` thường biểu diễn `error` trong marble diagram. Thời gian ảo giúp kiểm tra luồng mà không phải chờ timer thật.

| Trường hợp kiểm tra | Chuỗi/hành động | Kỳ vọng |
| --- | --- | --- |
| Hoàn thành bình thường | `next(1) → next(2) → complete` | Observer nhận hai giá trị, rồi callback `complete`; teardown chạy |
| Lỗi | `next(1) → error(e)` | Nhận giá trị rồi callback `error`; không có `complete`; teardown chạy |
| Hủy sớm | `next(1) → unsubscribe` | Không nhận giá trị tiếp; không gọi `complete`; teardown chạy |
| Nguồn cold đăng ký hai lần | Hai subscriber đăng ký `interval` ở thời điểm khác nhau | Mỗi subscriber có lịch đếm riêng |
| Request bị thay thế | Truy vấn A đang chạy, xuất hiện truy vấn B | Nhánh A bị hủy; chỉ kết quả nhánh phù hợp còn được dùng |
| Vòng đời component | Component bị hủy | Subscription gắn với `takeUntilDestroyed` được tháo |
| Phục hồi sau lỗi | Request A lỗi, người dùng nhập B | Luồng nhập vẫn hoạt động, request B có thể thành công |

Không nên chỉ kiểm tra “đã nhận đúng giá trị” rồi bỏ qua việc hủy đăng ký. Với producer giữ timer, DOM listener hoặc kết nối lâu dài, **teardown** là một phần quan trọng của tính đúng đắn.

## 10. Bài tập thực hành và tự đối chiếu

### Bài tập

Một trang khóa học nhận từ khóa từ ô tìm kiếm. Khi người dùng nhập, trang gọi API sau 300 ms, hiển thị danh sách kết quả hoặc thông báo lỗi. Người dùng có thể rời trang trong lúc request chưa hoàn thành.

1. Phân loại Observable, Observer và Subscription trong luồng tìm kiếm trên. Thành phần nào nên sở hữu việc hủy đăng ký?
2. Một API trả về ba kết quả theo từng đợt, rồi phát `complete`. Hãy viết chuỗi thông báo hợp lệ với `next` cho ba đợt.
3. Nếu request A bị `unsubscribe` do xuất hiện truy vấn B, callback `complete` của A có được gọi không? Hàm teardown có chạy không?
4. Viết `new Observable<number>` phát một số mỗi giây, dừng sau năm số và có hàm dọn `setInterval`.
5. Nếu request lỗi nhưng người dùng vẫn phải nhập truy vấn khác, nên đặt `catchError` ở đâu so với `switchMap`? Vì sao?
6. Đề xuất hai kiểm thử: một ca lỗi/hoàn thành, một ca hủy request cũ khi có truy vấn mới.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Luồng sự kiện/HTTP là Observable; callback nhận giá trị là Observer; quan hệ đăng ký trả về `Subscription`. Component hoặc đối tượng theo vòng đời của màn hình sở hữu việc hủy.
2. `next(batch1) → next(batch2) → next(batch3) → complete()`.
3. `unsubscribe` không thông báo `complete`; teardown của nhánh đăng ký được chạy.
4. Dùng biến đếm trong producer, phát `observer.next(...)`, khi bằng `5` gọi `observer.complete()`, và `return () => clearInterval(timerId)`.
5. Đặt `catchError` trong Observable của request do `switchMap` tạo ra để một lỗi không làm hoàn thành nguồn theo dõi sự kiện nhập.
6. Kiểm tra callback `next/error/complete` theo hợp đồng và xác nhận subscription/request A đã bị hủy khi B bắt đầu, không thể cập nhật state bằng kết quả cũ.

</details>

## Ghi nhớ

- **Observable** mô tả nguồn thông báo theo thời gian; **Observer** nhận thông báo; **Subscription** quản lý đăng ký và hủy.
- Hợp đồng là `next` từ 0 đến nhiều lần, sau đó **tối đa một** trong `error` hoặc `complete`; một số nguồn không tự kết thúc.
- `unsubscribe` không phát `complete`, nhưng kích hoạt dọn tài nguyên. `finalize` có thể chạy trong cả trường hợp hoàn thành, lỗi và hủy.
- Đăng ký nhiều lần có thể chạy nhiều producer cold hoặc cùng quan sát một nguồn hot; với Angular HTTP cold, mỗi đăng ký thường tạo request riêng.
- Hiểu hợp đồng thông báo là nền tảng để dùng `switchMap`, `takeUntilDestroyed`, Signals và NgRx đúng vòng đời, đặc biệt khi có request bất đồng bộ và trạng thái cần kiểm thử.
