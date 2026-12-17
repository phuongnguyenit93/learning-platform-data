# Xử lý error, complete và cancellation khi kết hợp nhiều nguồn

Khi một màn hình Angular nhận dữ liệu từ nhiều nguồn, luồng tổng hợp có thể bị ảnh hưởng bởi **giá trị mới**, **lỗi**, **hoàn thành bình thường** và **hủy đăng ký**. Ví dụ, trang danh sách khóa học cần kết hợp từ khóa người dùng, bộ lọc cấp độ, danh sách khóa học từ API và thống kê tổng số kết quả. Nếu một yêu cầu lỗi hoặc người dùng đổi bộ lọc khi request chưa xong, giao diện phải biết kết quả nào còn hợp lệ và subscription nào cần được dọn dẹp.

Bài thuộc chương **Kết hợp luồng** của module **ANGULAR_REACTIVE_PROGRAMMING**, nơi ta tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm bài này là hiểu **hợp đồng thông báo và vòng đời của luồng tổng hợp** trước khi chọn operator.

Sau bài học, bạn có thể:

1. Dự đoán khi nào `combineLatest`, `forkJoin`, `zip`, `merge`, `concat` phát `next`, `error` và `complete`.
2. Phân biệt lỗi một nhánh, hoàn thành một nhánh và hủy đăng ký của toàn chuỗi.
3. Chọn phạm vi `catchError` và cách trả dữ liệu dự phòng mà không làm mất khả năng nhận sự kiện tiếp theo.
4. Hủy request cũ bằng `switchMap`, dừng cả pipeline bằng `takeUntil` hoặc `takeUntilDestroyed`.
5. Kiểm thử các trường hợp nguồn rỗng, nguồn không kết thúc, request thất bại và cancellation bằng thời gian ảo.

## 1. Hợp đồng Observable vẫn đúng khi kết hợp nguồn

Mỗi Observable phát **0 hoặc nhiều thông báo `next`**, rồi có thể kết thúc bằng **một trong hai**: `complete` (bình thường) hoặc `error` (thất bại). Nguồn cũng có thể tồn tại vô hạn mà không phát tín hiệu kết thúc.

```text
next(value)* → complete()
            hoặc
next(value)* → error(reason)
            hoặc
next(value)* → ... (chưa kết thúc)
```

Khi ghép hai hoặc nhiều Observable, operator tạo một **Observable kết quả** có hợp đồng thông báo riêng. Không được suy ra “một nguồn con vừa complete, vậy kết quả cũng complete” hoặc “một request con bị hủy, vậy tất cả nguồn đã complete”. Câu trả lời phụ thuộc vào operator và vị trí của nó trong pipeline.

Ba khái niệm cần tách rõ:

| Khái niệm | Ai khởi phát? | Tác động lên subscriber | Có gọi callback `complete` của observer không? |
| --- | --- | --- | --- |
| `complete()` | Nguồn kết thúc bình thường | Luồng hoàn thành theo luật của operator kết hợp | Có, **nếu luồng kết quả thực sự hoàn thành** |
| `error(err)` | Nguồn thất bại | Thường làm luồng kết quả lỗi, trừ khi được xử lý/phục hồi | Không, nếu kết quả kết thúc bằng lỗi |
| `unsubscribe()` | Consumer hoặc operator hủy một subscription | Dừng nhận thông báo và thực hiện teardown tài nguyên | **Không**, chỉ hủy đăng ký không phải complete |
| `takeUntil(notifier)` gặp `next` | Notifier phát tín hiệu | Operator hoàn thành luồng đầu ra và hủy đăng ký nguồn trước nó | Có, vì chính `takeUntil` phát `complete` |

**Teardown** là công việc dọn dẹp do RxJS thực hiện khi subscription kết thúc: hủy timer, listener hoặc đăng ký HTTP. `finalize` thường được dùng để quan sát cả ba đường kết thúc: hoàn thành, lỗi hoặc bị hủy.

## 2. Bảng quyết định nhanh cho các operator kết hợp

| Operator | Điều kiện phát `next` | Khi một nguồn `complete` | Khi một nguồn `error` | Ảnh hưởng của một nguồn `NEVER` |
| --- | --- | --- | --- | --- |
| `combineLatest([A$, B$])` | Sau khi **tất cả** đã phát ít nhất một giá trị; sau đó phát khi bất kỳ nguồn nào đổi | Giữ giá trị cuối của nguồn đã complete nếu nó từng phát; luồng kết quả thường chờ các nguồn còn lại | Mặc định kết quả `error`, các nguồn khác bị hủy đăng ký | Nếu `NEVER` chưa từng phát, không tạo được bộ giá trị; có thể chờ vô hạn |
| `forkJoin([A$, B$])` | **Một lần**, khi tất cả đã complete **và mỗi nguồn có giá trị cuối** | Chờ nguồn còn lại; nguồn hoàn thành không có `next` khiến không có kết quả tổng hợp | Mặc định kết quả `error`, hủy đăng ký nguồn còn hoạt động | Nếu không có cơ chế dừng, `forkJoin` chờ vô hạn |
| `zip(A$, B$)` | Khi mỗi nguồn có một giá trị cùng thứ tự để ghép | Có thể phát những cặp còn trong hàng đợi; hoàn thành khi không thể lập thêm cặp | Mặc định kết quả `error` | Không thể tạo cặp nếu một nhánh không phát |
| `merge(A$, B$)` | Mỗi `next` của bất kỳ nguồn nào, theo thời điểm thực tế | Nguồn đó ngừng đóng góp; kết quả hoàn thành khi tất cả hoàn thành | Mặc định kết quả `error` và hủy những nguồn còn lại | Luồng kết quả có thể tiếp tục không hoàn thành |
| `concat(A$, B$)` | Toàn bộ `A` trước, chỉ đăng ký `B` sau khi `A` complete | Chuyển sang nguồn tiếp theo; hoàn thành sau nguồn cuối | Mặc định dừng chuỗi bằng `error` | Nếu nguồn hiện tại là `NEVER`, không tới nguồn sau |

Các quy tắc trên nói về **cách ghép nguồn mặc định**, trước khi thêm `catchError`, `takeUntil`, `timeout` hoặc các operator khác. Không có một chính sách error/complete chung cho mọi phép kết hợp.

Ví dụ dưới đây dùng hai nguồn minh họa:

```text
Thời điểm     t1       t2       t3       t4       t5      t6       t7
A$          next(a1)                    next(a2) complete
B$                   next(b1) next(b2)                   next(b3) complete
```

Quan sát:

- `combineLatest` phát `[a1,b1]` ở t2, `[a1,b2]` ở t3, `[a2,b2]` ở t4, `[a2,b3]` ở t6; sau đó complete ở t7.
- `forkJoin` chỉ phát `[a2,b3]` rồi complete ở t7.
- `zip` phát `[a1,b1]`, `[a2,b2]`; khi không thể lập cặp tiếp do A đã hết, luồng kết thúc, nên `b3` không được dùng.
- `merge` phát riêng lẻ `a1`, `b1`, `b2`, `a2`, `b3`; hoàn thành khi cả A và B đã hoàn thành.
- `concat(A$, B$)` đăng ký B **sau t5**. Nếu B là nguồn nóng và đã phát `b1`, `b2` trong lúc A hoạt động, subscriber của `concat` **không nhận lại** những sự kiện B trước lúc đăng ký. Nếu B là nguồn lạnh, lịch phát của B thường chỉ bắt đầu sau khi A hoàn thành.

Vì vậy, khi mô tả kết quả của `concat` trong hệ thống thật, luôn xét **nguồn nóng/lạnh** và thời điểm đăng ký. Không nên giả định mọi nguồn đều phát lại dữ liệu từ đầu.

## 3. `combineLatest`: trạng thái mới nhất của nhiều nguồn đang sống

`combineLatest` phù hợp để tạo **giá trị dẫn xuất** từ các nguồn lâu dài như lựa chọn bộ lọc, quyền hiển thị và dữ liệu đã tải. Nó chờ **mỗi nguồn phát ít nhất một lần** trước khi phát tổ hợp đầu tiên.

```ts
import { Subject, combineLatest } from 'rxjs';

const keyword$ = new Subject<string>();
const level$ = new Subject<'all' | 'advanced'>();

const subscription = combineLatest([keyword$, level$]).subscribe({
  next: ([keyword, level]) => console.log({ keyword, level }),
  error: err => console.error('Kết hợp thất bại:', err),
  complete: () => console.log('Tất cả nguồn đã hoàn thành'),
});

keyword$.next('angular');  // Chưa phát: level$ chưa có giá trị.
level$.next('all');        // { keyword: 'angular', level: 'all' }
keyword$.next('rxjs');     // { keyword: 'rxjs', level: 'all' }

keyword$.complete();      // Kết quả chưa complete: level$ còn hoạt động.
level$.next('advanced');   // { keyword: 'rxjs', level: 'advanced' }

level$.complete();        // Tất cả nguồn đã hoàn thành.
```

Nguồn `keyword$` đã hoàn thành sau khi phát `'rxjs'`, nhưng `combineLatest` vẫn có thể dùng **giá trị cuối của nó** để phối hợp với các giá trị mới của `level$`. Vì vậy việc một nhánh `complete` **không đồng nghĩa** phải dọn toàn bộ luồng tổng hợp ngay.

### Cẩn trọng với nguồn chưa có giá trị đầu tiên

Một `combineLatest` của hai `valueChanges` trong Angular có thể không phát lúc mở trang vì `FormControl.valueChanges` không tự phát giá trị hiện tại khi chỉ mới đăng ký.

```ts
import { combineLatest, startWith } from 'rxjs';

// Bên trong component có FormControl keyword và level.
const filters$ = combineLatest([
  this.keyword.valueChanges.pipe(startWith(this.keyword.value)),
  this.level.valueChanges.pipe(startWith(this.level.value)),
]);
```

Mỗi `startWith` cung cấp một mốc hiện tại để tổ hợp đầu tiên có đủ dữ liệu. Đây là state thực tế lúc tạo pipeline, khác với việc giả lập một giá trị chưa từng có. Nếu cùng một pipeline được lưu và tái đăng ký nhiều lần, cân nhắc `defer` để đọc giá trị của control **tại thời điểm đăng ký mới**.

Nếu một nguồn hoàn thành mà **không từng phát `next`**, `combineLatest` không thể tạo bộ giá trị đầy đủ. Đừng dựa vào callback `next` để xử lý trường hợp rỗng này; hãy biểu diễn kết quả rỗng bằng `of([])` hoặc một state ban đầu có ý nghĩa. Với các nguồn chưa hoàn thành như `NEVER`, tổ hợp có thể chờ vô thời hạn.

### Khi một nguồn lỗi

```ts
import { Subject, combineLatest } from 'rxjs';

const a$ = new Subject<number>();
const b$ = new Subject<number>();

const combined$ = combineLatest([a$, b$]);

combined$.subscribe({
  next: pair => console.log('next:', pair),
  error: err => console.log('error:', err.message),
  complete: () => console.log('complete'),
});

a$.next(1);
b$.next(2); // next: [1, 2]
a$.error(new Error('Nguồn A hỏng')); // error: Nguồn A hỏng
```

Mặc định `combineLatest` chuyển lỗi từ một nguồn thành lỗi của **Observable kết quả**. Subscription kết quả dọn các đăng ký con, nên những giá trị sau đó từ `b$` không còn đến observer này. Bản thân `b$` là một Subject độc lập: việc kết quả hủy đăng ký **không gọi `b$.complete()` hoặc `b$.error()`**.

## 4. `forkJoin`: chỉ có kết quả khi mọi việc cần thiết hoàn thành

`forkJoin` phù hợp khi cần **một bộ kết quả cuối**, ví dụ hai lời gọi HTTP độc lập mà màn hình chỉ được hiển thị khi cả hai có dữ liệu. Mỗi nguồn cần **phát ít nhất một giá trị và hoàn thành**.

```ts
import { forkJoin, of } from 'rxjs';

forkJoin({
  courses: of(['Angular', 'RxJS']),
  permissions: of(['read', 'edit']),
}).subscribe({
  next: result => console.log(result),
  complete: () => console.log('Đã nhận đầy đủ'),
});

// { courses: ['Angular', 'RxJS'], permissions: ['read', 'edit'] }
// Đã nhận đầy đủ
```

`forkJoin` chỉ giữ **giá trị cuối cùng** của từng nguồn khi nguồn đó hoàn thành. Nếu nguồn phát nhiều lần (chẳng hạn stream tiến độ HTTP), các giá trị trung gian không xuất hiện trong kết quả cuối.

### `EMPTY`, `NEVER` và lỗi

```ts
import { EMPTY, NEVER, forkJoin, of, throwError } from 'rxjs';

// Một nhánh complete mà chưa từng next:
forkJoin([of(1), EMPTY]).subscribe({
  next: value => console.log('unexpected:', value),
  complete: () => console.log('Hoàn thành mà không có tuple'),
});

// Một nhánh không complete: cần hủy subscription để tránh chờ mãi.
const waiting = forkJoin([of(1), NEVER]).subscribe({
  next: value => console.log(value),
  complete: () => console.log('complete'),
});
waiting.unsubscribe();

// Một nhánh lỗi: chuỗi kết thúc bằng error.
forkJoin([
  of(1),
  throwError(() => new Error('Không thể tải nguồn B')),
]).subscribe({
  next: value => console.log(value),
  error: err => console.log('error:', err.message),
});
```

Kết luận:

| Trường hợp | Kết quả của `forkJoin` |
| --- | --- |
| Mọi nguồn phát rồi complete | Phát **một** tuple/object chứa giá trị cuối; `complete` |
| Một nguồn complete mà không phát giá trị (`EMPTY`) | `complete` **không có `next`** |
| Một nguồn không bao giờ complete (`NEVER`) | Không thể phát kết quả cuối nếu không có timeout/hủy |
| Một nguồn lỗi trước khi có đủ kết quả | `error`; các subscription khác trong tổ hợp bị tháo |
| Consumer hủy khi HTTP đang chạy | Không phát `complete` vì hủy; các subscription HTTP liên quan được dọn |

Đừng dùng `EMPTY` làm fallback khi `forkJoin` cần một **giá trị hợp lệ** từ mỗi nhánh. Nếu danh sách rỗng là kết quả chấp nhận được, `of([])` thường có ý nghĩa hơn.

### Hai cách xử lý lỗi cho nhiều request

**Chính sách “cùng thành công hoặc cùng thất bại”:**

```ts
import { forkJoin } from 'rxjs';

// coursesRequest$ và permissionsRequest$ là Observable HTTP.
const allRequired$ = forkJoin({
  courses: coursesRequest$,
  permissions: permissionsRequest$,
});
```

Nếu một request lỗi, `allRequired$` lỗi. Đây là lựa chọn hợp lý khi thiếu một phần khiến cả trang không thể sử dụng. Caller cần có nhánh xử lý `error` hoặc `catchError`.

**Chính sách “cho phép thiếu dữ liệu phụ”:**

```ts
import { Observable, catchError, forkJoin, of } from 'rxjs';

interface UserPreferences {
  readonly theme: 'light' | 'dark';
}

function loadWithFallback(
  courses$: Observable<readonly string[]>,
  preferences$: Observable<UserPreferences>,
) {
  return forkJoin({
    courses: courses$, // Bắt buộc có; lỗi sẽ làm tổ hợp lỗi.
    preferences: preferences$.pipe(
      catchError(() => of<UserPreferences>({ theme: 'light' })),
    ),
  });
}
```

Nếu request cài đặt lỗi, ứng dụng vẫn có thể dùng theme dự phòng; nếu request khóa học lỗi, toàn bộ tổ hợp vẫn lỗi. **Phạm vi `catchError` thể hiện chính sách nghiệp vụ**: xử lý lỗi từng nhánh chỉ khi nhánh đó thực sự có giá trị thay thế an toàn. Nếu phải cho người dùng biết dữ liệu nào thất bại, nên trả kết quả có tag `ok/error` thay vì biến mọi lỗi thành mảng rỗng âm thầm.

## 5. `zip`, `merge`, `concat`: khác nhau ở thứ tự và điều kiện kết thúc

Ba operator này dễ bị dùng thay nhau dù chúng giải quyết ba yêu cầu khác nhau.

### 5.1. `zip`: ghép theo vị trí phát

```ts
import { of, zip } from 'rxjs';

zip(
  of('a1', 'a2', 'a3'),
  of('b1', 'b2'),
).subscribe({
  next: pair => console.log(pair),
  complete: () => console.log('complete'),
});

// ['a1', 'b1']
// ['a2', 'b2']
// complete
```

`zip` giữ hàng đợi của từng nguồn để tạo cặp thứ nhất, thứ hai, v.v. Nó **không dùng giá trị mới nhất** như `combineLatest`. Khi một nguồn đã hoàn thành và hàng đợi giá trị của nguồn đó đã hết, `zip` hoàn thành vì không thể ghép thêm tuple. Giá trị dư của nguồn kia không được phát.

Rủi ro: nếu một nguồn rất nhanh và nguồn kia rất chậm, hàng đợi chờ ghép có thể tăng; hãy đánh giá tốc độ phát và nhu cầu đồng bộ 1-1 trước khi dùng `zip`.

### 5.2. `merge`: phối hợp các sự kiện độc lập

```ts
import { merge, of } from 'rxjs';

merge(
  of('click:A', 'click:B'),
  of('shortcut:X'),
).subscribe({
  next: event => console.log(event),
  complete: () => console.log('complete'),
});
```

`merge` chuyển tiếp giá trị của mọi nguồn ngay khi nhận được. Với nguồn đồng bộ `of(...)`, thứ tự log phụ thuộc thứ tự đăng ký; với nguồn bất đồng bộ, thứ tự phụ thuộc thời điểm thực tế. `merge` **không đợi** tất cả nguồn phát một lần như `combineLatest`.

Khi một nguồn hoàn thành, các nguồn khác vẫn tiếp tục; luồng kết quả chỉ hoàn thành sau khi **tất cả** hoàn thành. Nếu một nguồn lỗi, mặc định kết quả lỗi và dọn các đăng ký con đang hoạt động.

### 5.3. `concat`: chạy luồng theo thứ tự

```ts
import { concat, of } from 'rxjs';

concat(
  of('Đã lưu nháp'),
  of('Đã gửi xác nhận'),
).subscribe({
  next: event => console.log(event),
  complete: () => console.log('Hoàn tất chuỗi'),
});
```

`concat` đăng ký tuần tự: chỉ sau khi nguồn trước hoàn thành mới chuyển sang nguồn tiếp theo. Nếu nguồn đầu lỗi, nguồn sau không được đăng ký; nếu nguồn đầu là `NEVER`, chuỗi chờ mãi.

**Cẩn trọng với nguồn nóng:** `concat` chỉ bắt đầu lắng nghe nguồn kế tiếp khi đến lượt. Các giá trị nguồn nóng đã phát trước đó thường không được tự động phát lại. Nếu hai tác vụ HTTP phải chạy tuần tự và kết quả tác vụ trước là đầu vào của tác vụ sau, đôi khi `concatMap` diễn đạt quy trình rõ hơn vì nó tuần tự hóa công việc theo từng sự kiện.

## 6. So sánh điều kiện `complete` bằng một ví dụ thống nhất

Ba nguồn RxJS đặc biệt có ích để kiểm tra điều kiện kết thúc:

- `EMPTY`: không `next`, rồi `complete` ngay.
- `NEVER`: không `next`, không `complete`, không `error`.
- `throwError(() => error)`: không `next`, phát `error` khi đăng ký.

```ts
import {
  EMPTY, NEVER, combineLatest, concat,
  forkJoin, merge, of, throwError,
} from 'rxjs';

const err$ = throwError(() => new Error('Hỏng nguồn'));

// Có thể hoàn thành mặc dù không phát next.
forkJoin([of(1), EMPTY]).subscribe({
  next: value => console.log('forkJoin:', value),
  complete: () => console.log('forkJoin complete không có tuple'),
});

// Không thể tới of(2) nếu nguồn đầu không complete.
const sequential = concat(NEVER, of(2)).subscribe({
  next: value => console.log(value),
});
sequential.unsubscribe();

// Mỗi lỗi chưa xử lý sẽ kết thúc luồng kết hợp.
merge(of(1), err$).subscribe({
  next: value => console.log('merge next:', value),
  error: err => console.log('merge error:', err.message),
});
```

Bài học từ ví dụ: **không nhận được giá trị** chưa đủ để kết luận hệ thống đang lỗi hay đã hoàn thành. Cần quan sát `error`, `complete` và trạng thái subscription. Khi UI cần hiển thị trạng thái `idle/loading/loaded/error`, hãy biểu diễn những trạng thái đó rõ ràng trong dữ liệu thay vì suy luận từ việc “chưa có `next`”.

## 7. Cancellation: hủy đăng ký khác với việc các nguồn `complete`

Cancellation có thể xảy ra khi người dùng đổi truy vấn, rời component, nhấn nút hủy hoặc khi một nguồn trong phép kết hợp lỗi. Với một Observable lạnh có teardown, `unsubscribe()` kích hoạt cleanup. Với Angular `HttpClient`, hủy đăng ký thường abort request phía client, nhưng máy chủ có thể đã bắt đầu xử lý và không nhất thiết thu hồi mọi công việc đã thực hiện.

```mermaid
flowchart TD
    A["Đăng ký luồng tổng hợp"] --> B["Đăng ký các nguồn con"]
    B --> C{"Sự kiện xảy ra"}
    C -->|"Mọi nguồn đáp ứng điều kiện hoàn thành"| D["Kết quả complete"]
    C -->|"Nguồn lỗi chưa được xử lý"| E["Kết quả error"]
    C -->|"Consumer unsubscribe"| F["Hủy subscription"]
    D --> G["Teardown"]
    E --> G
    F --> G
```

Ba hình thức kết thúc đều có thể giải phóng tài nguyên, nhưng chỉ hai đường đầu là **thông báo terminal** mà observer có thể nhận.

### 7.1. `finalize` chạy cả khi bị hủy

```ts
import { interval, finalize, take } from 'rxjs';

const finite = interval(100).pipe(
  take(2),
  finalize(() => console.log('finite finalize')),
).subscribe({
  next: value => console.log('finite next:', value),
  complete: () => console.log('finite complete'),
});

const infinite = interval(100).pipe(
  finalize(() => console.log('infinite finalize')),
).subscribe({
  next: value => console.log('infinite next:', value),
  complete: () => console.log('infinite complete'),
});

setTimeout(() => infinite.unsubscribe(), 250);
```

Thông thường, `finite` phát `0`, `1`, rồi `complete` và `finalize`. `infinite` phát một vài giá trị rồi bị hủy: `finalize` chạy nhưng **callback `complete` không chạy**. Số lần `next` của ví dụ timer phụ thuộc bộ lập lịch và thời điểm chạy thực tế.

Một lỗi có thể gây ra từ `throwError` cũng đi qua `finalize` khi subscription kết thúc. Vì vậy `finalize` hữu ích cho giải phóng tài nguyên và quan sát vòng đời; không nên dùng nó làm bằng chứng rằng tác vụ **đã thành công**.

### 7.2. `switchMap` hủy nhánh trước khi có sự kiện mới

```ts
import { Subject, switchMap, timer, map, finalize } from 'rxjs';

const input$ = new Subject<string>();

const subscription = input$.pipe(
  switchMap(text =>
    timer(500).pipe(
      map(() => `Kết quả: ${text}`),
      finalize(() => console.log(`Đã kết thúc nhánh ${text}`)),
    ),
  ),
).subscribe({
  next: result => console.log(result),
  complete: () => console.log('Hoàn thành luồng tìm kiếm'),
});

input$.next('A');
input$.next('AB'); // Nhánh A bị hủy, chưa phát kết quả.

// Dọn đăng ký của ví dụ sau khi nhánh AB có cơ hội phát kết quả.
setTimeout(() => subscription.unsubscribe(), 650);
```

Khi `AB` được phát, `switchMap` hủy subscription của nhánh `A` và chuyển sang nhánh mới. Nếu nhánh `AB` chạy đến hết 500 ms, chỉ kết quả `AB` được phát. Tuy nhiên:

- `switchMap` hủy **inner subscription**; nó không gọi `complete` cho luồng input bên ngoài.
- `input$.complete()` **có thể phải đợi inner đang hoạt động hoàn thành** trước khi toàn bộ chuỗi `switchMap` hoàn thành.
- Muốn hủy ngay cả outer và inner, hãy `subscription.unsubscribe()` hoặc đặt cơ chế hủy vòng đời **sau `switchMap`**.

Ví dụ tạo `subscription` để minh họa quyền hủy; trong ứng dụng thật phải gọi `unsubscribe()` khi kết thúc vòng đời hoặc dùng `takeUntilDestroyed`. Nếu chỉ đợi timer 500 ms, nhánh cuối sẽ hoàn thành, nhưng Subject `input$` vẫn mở cho các lần nhập sau.

### 7.3. Vị trí `takeUntil` quyết định có hủy inner đang chạy hay không

Xét yêu cầu **“bấm Hủy thì dừng request hiện tại ngay”**. Với một notifier `cancel$`:

```ts
import { Subject, switchMap, takeUntil } from 'rxjs';

const cancel$ = new Subject<void>();

// KHÔNG nên dùng để hủy ngay inner hiện tại:
// input$.pipe(takeUntil(cancel$), switchMap(query => api.search(query)));

// Đúng khi cần đóng cả chuỗi và hủy request hiện tại:
const results$ = input$.pipe(
  switchMap(query => api.search(query)),
  takeUntil(cancel$),
);
```

Trong đoạn mã trên `input$` là Observable sự kiện đầu vào và `api.search(query)` trả Observable HTTP. **`takeUntil(cancel$)` trước `switchMap`** làm nguồn ngoài hoàn thành khi `cancel$` phát, nhưng `switchMap` có thể tiếp tục chờ **inner đang chạy**. **`takeUntil(cancel$)` sau `switchMap`** hoàn thành đầu ra và tháo đăng ký của cả nhánh ngoài lẫn inner đang chạy.

Thông báo `cancel$.next()` kích hoạt `takeUntil`; chỉ gọi `cancel$.complete()` mà không có `next()` **không kích hoạt hủy**. Trong Angular, với tác vụ sở hữu bởi component, `takeUntilDestroyed(destroyRef)` ở cuối pipeline thường đơn giản và ít sai hơn một notifier tự quản lý.

> `takeUntil` phát `complete` cho **observer của kết quả** khi notifier gửi `next`; việc gọi trực tiếp `subscription.unsubscribe()` chỉ hủy subscription và không gọi callback `complete`. Hai cách cùng dọn tài nguyên nhưng khác tín hiệu mà observer nhìn thấy.

## 8. Phạm vi xử lý lỗi: một nguồn, một nhóm nguồn hay cả luồng sự kiện?

Phạm vi `catchError` quyết định **phần nào được phục hồi** và **nguồn nào còn có thể phát về sau**.

### 8.1. Một nguồn có fallback, nguồn khác là bắt buộc

```ts
import { Observable, catchError, forkJoin, of } from 'rxjs';

function loadPage(
  required$: Observable<readonly string[]>,
  optional$: Observable<number>,
) {
  return forkJoin({
    courses: required$,
    badgeCount: optional$.pipe(
      catchError(() => of(0)),
    ),
  });
}
```

Ở đây `badgeCount` không tải được vẫn có giá trị thay thế `0`. Nếu `required$` lỗi, cả `forkJoin` vẫn lỗi. **Chỉ phục hồi khi có giá trị dự phòng đúng ý nghĩa nghiệp vụ.** Nếu cần phân biệt “badgeCount thực sự bằng 0” và “API lỗi”, hãy dùng một kiểu trạng thái có tag lỗi.

### 8.2. Nhóm request lỗi nhưng luồng input còn sống

```ts
import { Subject, catchError, forkJoin, of, switchMap } from 'rxjs';

const refresh$ = new Subject<void>();

// loadCourses() và loadStats() trả về Observable của API.
const state$ = refresh$.pipe(
  switchMap(() =>
    forkJoin({
      courses: loadCourses(),
      stats: loadStats(),
    }).pipe(
      catchError(() => of({
        courses: [],
        stats: null,
      })),
    ),
  ),
);
```

`catchError` nằm **bên trong** nhánh `switchMap` để một lần refresh lỗi không làm chuỗi sự kiện `refresh$` kết thúc. Kết quả fallback chỉ là ví dụ cho dữ liệu dự phòng; trong UI thực tế nên lưu thêm trạng thái `error` để không đánh đồng lỗi với danh sách hợp lệ đang rỗng.

Nếu đặt `catchError(() => of(fallback))` **ngoài cùng sau `switchMap`**, một lỗi có thể khiến chuỗi tổng thể thay bằng Observable dự phòng rồi hoàn thành, và các lần `refresh$.next()` sau đó **không được xử lý**.

### 8.3. `retry` và cancellation

Khi muốn retry, phải xác định retry **một request** hay **toàn nhóm request**. `retry` đặt ở từng nhánh có thể thử lại đúng API thất bại; đặt bao quanh `forkJoin` có thể đăng ký lại **cả nhóm**, làm gọi lại cả API từng thành công. `switchMap` có thể hủy nhánh retry cũ khi truy vấn mới xuất hiện; `takeUntilDestroyed` ở cuối vẫn cần thiết để hủy mọi tác vụ khi màn hình bị hủy.

Không retry vô hạn một request mà không có điều kiện dừng hoặc giới hạn thời gian trong một thao tác UI. Nếu một API trả lỗi có thể dự đoán (ví dụ tham số không hợp lệ), mô hình hóa thành state lỗi phù hợp hơn so với thử lại vô điều kiện.

## 9. Ví dụ Angular đầy đủ: combineLatest bộ lọc, forkJoin HTTP, switchMap hủy request cũ

Trang khóa học có hai đầu vào: **từ khóa** và **cấp độ**. Mỗi lần bộ lọc thay đổi, nó cần lấy cả **danh sách khóa học** lẫn **tổng số kết quả** từ hai endpoint. Nếu người dùng nhập nhanh, request cũ phải bị hủy để không ghi đè dữ liệu của bộ lọc mới. Nếu một API lỗi, người dùng vẫn được tiếp tục tìm kiếm.

Đoạn ví dụ dưới dùng Angular Reactive Forms, Signals, `HttpClient` và RxJS. Hai endpoint `/api/courses` và `/api/course-summary` là minh họa; ứng dụng cần `provideHttpClient()`.

```ts
import { HttpClient } from '@angular/common/http';
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  catchError, combineLatest, distinctUntilChanged, forkJoin,
  map, of, startWith, switchMap, timer,
} from 'rxjs';

type LevelFilter = 'all' | 'beginner' | 'advanced';

interface Course {
  readonly id: string;
  readonly title: string;
}

interface CourseSummary {
  readonly total: number;
}

interface ViewState {
  readonly status: 'idle' | 'loading' | 'loaded' | 'error';
  readonly courses: readonly Course[];
  readonly total: number;
  readonly error: string | null;
}

@Component({
  selector: 'app-course-catalog',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <input [formControl]="keyword" aria-label="Từ khóa" />
    <select [formControl]="level" aria-label="Cấp độ">
      <option value="all">Tất cả</option>
      <option value="beginner">Cơ bản</option>
      <option value="advanced">Nâng cao</option>
    </select>

    @if (state().status === 'loading') {
      <p>Đang tải...</p>
    }
    @if (state().error) {
      <p role="alert">{{ state().error }}</p>
    }
    <p>Tổng số: {{ state().total }}</p>
    <ul>
      @for (course of state().courses; track course.id) {
        <li>{{ course.title }}</li>
      }
    </ul>
  `,
})
export class CourseCatalogComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  readonly keyword = new FormControl('', { nonNullable: true });
  readonly level = new FormControl<LevelFilter>('all', { nonNullable: true });

  readonly state = signal<ViewState>({
    status: 'idle',
    courses: [],
    total: 0,
    error: null,
  });

  constructor() {
    const query$ = this.keyword.valueChanges.pipe(
      startWith(this.keyword.value),
      map(value => value.trim()),
      distinctUntilChanged(),
    );
    const level$ = this.level.valueChanges.pipe(
      startWith(this.level.value),
      distinctUntilChanged(),
    );

    combineLatest([query$, level$]).pipe(
      switchMap(([query, level]) => {
        if (query === '') {
          // Phát state rỗng để xóa dữ liệu cũ; không dùng EMPTY.
          return of<ViewState>({
            status: 'idle',
            courses: [],
            total: 0,
            error: null,
          });
        }

        // Timer đặt trong switchMap ngoài: đổi bộ lọc sẽ hủy
        // ngay cả nhánh đang đợi hoặc HTTP đang chạy.
        return timer(250).pipe(
          switchMap(() =>
            forkJoin({
              courses: this.http.get<readonly Course[]>('/api/courses', {
                params: { q: query, level },
              }),
              summary: this.http.get<CourseSummary>('/api/course-summary', {
                params: { q: query, level },
              }),
            }).pipe(
              map(({ courses, summary }): ViewState => ({
                status: 'loaded',
                courses,
                total: summary.total,
                error: null,
              })),
              // Lỗi một trong hai API → một state lỗi cho lượt tìm này.
              catchError(() => of<ViewState>({
                status: 'error',
                courses: [],
                total: 0,
                error: 'Không tải được thông tin khóa học',
              })),
            ),
          ),
          startWith({
            status: 'loading',
            courses: [],
            total: 0,
            error: null,
          } as ViewState),
        );
      }),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(nextState => this.state.set(nextState));
  }
}
```

Diễn biến cụ thể:

1. `startWith` cung cấp giá trị hiện tại của mỗi `FormControl` để `combineLatest` có tổ hợp ban đầu. `distinctUntilChanged` bỏ lần phát liên tiếp không đổi theo phép so sánh mặc định.
2. Khi người dùng đổi bất kỳ bộ lọc nào, `combineLatest` phát cặp mới. `switchMap` **hủy toàn bộ nhánh cũ**, bao gồm timer chờ 250 ms và cả hai HTTP request thuộc `forkJoin` nếu đang chạy.
3. Với từ khóa rỗng, `of<ViewState>(idle)` phát **giá trị** để UI xóa kết quả. `EMPTY` không phát giá trị và có thể khiến UI giữ lại danh sách trước đó.
4. Với từ khóa có dữ liệu, nhánh mới phát `loading`, chờ 250 ms, rồi gọi hai endpoint. `forkJoin` chỉ phát `loaded` khi cả hai request đã có giá trị và hoàn thành.
5. Nếu một request lỗi, `forkJoin` lỗi và hủy subscription còn lại. `catchError` đổi lỗi của **lượt tìm kiếm đó** thành state `error`, nên chuỗi `combineLatest` bên ngoài vẫn nhận được lần thay đổi bộ lọc tiếp theo.
6. `takeUntilDestroyed` nằm sau `switchMap`, nên khi component bị hủy nó hủy cả pipeline và các request đang hoạt động.

**Giả định nghiệp vụ:** `courses` và `summary` dùng cùng bộ lọc `q/level`; hai API phải hiểu bộ lọc thống nhất. Vì hai request không nhất thiết dùng chung snapshot dữ liệu trên máy chủ, tổng số `summary.total` vẫn có thể khác số dòng trong `courses` khi có phân trang hoặc dữ liệu thay đổi. Đó là vấn đề hợp đồng API, không phải lỗi của `forkJoin`.

Ví dụ ưu tiên giải thích cancellation. Với sản phẩm thực tế, có thể có thêm trạng thái `refreshing` và giữ dữ liệu cũ trong lúc tải mới; khi đó phải thiết kế hiển thị để người dùng không nhầm dữ liệu cũ thuộc bộ lọc mới.

## 10. Chọn operator theo điều kiện kết thúc của nghiệp vụ

| Tình huống | Operator gợi ý | Lý do |
| --- | --- | --- |
| Kết hợp hai lựa chọn bộ lọc thay đổi độc lập | `combineLatest` | Cập nhật khi một trong hai có giá trị mới |
| Đợi hai HTTP request độc lập đều hoàn thành | `forkJoin` | Cần một bộ kết quả cuối, có thể fail fast |
| Ghép các giá trị thứ nhất/thứ hai của hai luồng tương ứng | `zip` | Đồng bộ theo thứ tự phát, không theo giá trị cuối |
| Gộp các loại sự kiện không cần chờ nhau | `merge` | Chuyển tiếp ngay các sự kiện đến |
| Thực hiện các nguồn hữu hạn theo thứ tự | `concat` | Nguồn sau bắt đầu khi nguồn trước complete |
| Lấy kết quả tìm kiếm **mới nhất**, bỏ tác vụ cũ | `switchMap` | Hủy nhánh cũ khi có sự kiện mới |
| Xếp hàng các thao tác phải làm theo thứ tự, không hủy | `concatMap` | Mỗi tác vụ đợi tác vụ trước |
| Bỏ thao tác mới khi một thao tác đang chạy | `exhaustMap` | Phù hợp chống nhấp gửi form lặp |
| Chạy nhiều tác vụ độc lập cùng lúc | `mergeMap` | Cho phép cạnh tranh và hoàn thành bất kỳ thứ tự nào |
| Hủy khi component bị phá hủy | `takeUntilDestroyed` hoặc `AsyncPipe` | Chủ sở hữu subscription gắn với vòng đời Angular |

Khi chọn operator, tự hỏi: **(1)** Cần giá trị mới nhất, tất cả kết quả cuối, hay từng sự kiện? **(2)** Nguồn nào có thể hoàn thành, lỗi hoặc không bao giờ kết thúc? **(3)** Tác vụ cũ phải hủy, xếp hàng, bỏ qua hay chạy song song khi sự kiện mới đến?

Một operator không thể tự thay thế cả ba quyết định này. Ví dụ `forkJoin` chỉ định cách chờ các request, còn `switchMap` mới quyết định hủy **nhóm request cũ** khi bộ lọc thay đổi.

## 11. Kiểm thử error, complete và cancellation bằng TestScheduler

Bằng thời gian ảo, có thể kiểm tra thứ tự thông báo mà không phải đợi HTTP thật. Ví dụ sử dụng cú pháp assertion của Jasmine/Jest (`expect(actual).toEqual(expected)`).

### 11.1. `combineLatest` phát khi đủ giá trị đầu tiên

```ts
import { combineLatest } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

const scheduler = new TestScheduler((actual, expected) => {
  expect(actual).toEqual(expected);
});

scheduler.run(({ cold, expectObservable }) => {
  const a$ = cold('-a---b-|', { a: 1, b: 2 });
  const b$ = cold('--x-y--|', { x: 'X', y: 'Y' });

  expectObservable(combineLatest([a$, b$])).toBe('--p-qr-|', {
    p: [1, 'X'],
    q: [1, 'Y'],
    r: [2, 'Y'],
  });
});
```

Ở frame của `a`, B chưa phát nên chưa có tổ hợp. Khi `x` xuất hiện, kết quả đầu tiên là `[1,'X']`. Các cặp tiếp theo dùng giá trị mới nhất của từng nhánh.

### 11.2. `forkJoin` chỉ phát kết quả ở thời điểm tất cả complete

```ts
import { forkJoin } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

const scheduler = new TestScheduler((actual, expected) => {
  expect(actual).toEqual(expected);
});

scheduler.run(({ cold, expectObservable }) => {
  const a$ = cold('-a--b-|', { a: 1, b: 2 });
  const b$ = cold('--x---|', { x: 'OK' });

  expectObservable(forkJoin([a$, b$])).toBe('------(r|)', {
    r: [2, 'OK'],
  });
});
```

`(r|)` nghĩa là `next(r)` và `complete` cùng frame. Nếu thay `b$` bằng một Observable hoàn thành mà không có giá trị, kết quả `forkJoin` không phát tuple.

### 11.3. `switchMap` hủy nhánh cũ

```ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

const scheduler = new TestScheduler((actual, expected) => {
  expect(actual).toEqual(expected);
});

scheduler.run(({ cold, expectObservable }) => {
  const requests$ = cold('-a--b----|');

  const result$ = requests$.pipe(
    switchMap(value => cold('----x|', { x: value })),
  );

  // Nhánh a sẽ phát ở frame 5 nhưng bị hủy khi b đến ở frame 4.
  // Chỉ b phát ở frame 8; outer và inner cùng hoàn thành frame 9.
  expectObservable(result$).toBe('--------b|');
});
```

Nếu cần xác nhận **chính xác frame subscription bị hủy**, có thể bổ sung `expectSubscriptions(inner$.subscriptions)` đối với các cold Observable được khai báo riêng và marble subscription tương ứng. Điều đó có ích khi sửa lỗi request cũ vẫn phát hoặc teardown không chạy.

### Các ca quan trọng cần bổ sung

| Tình huống | Dữ kiện đầu vào | Kỳ vọng |
| --- | --- | --- |
| Một nhánh lỗi trong `combineLatest` | Hai nguồn đã phát; A gửi `error(e)` | Kết quả nhận `error(e)`; subscription với B bị tháo |
| `forkJoin` với `EMPTY` | A phát một giá trị, B hoàn thành rỗng | Không có tuple; kết quả hoàn thành |
| `forkJoin` với `NEVER` | A hoàn thành, B im lặng | Không có kết quả/complete trước khi hủy hoặc timeout |
| `merge` có một nguồn vô hạn | A hữu hạn, B là timer vô hạn | Vẫn có giá trị từ B; luồng không tự complete |
| `takeUntil` được đặt sau `switchMap` | Notifier phát trong lúc request chạy | Luồng kết quả complete và hủy request đang chạy |
| Request lỗi rồi người dùng thay bộ lọc | Lần A lỗi; B bắt đầu sau đó | Có state `error` cho A và có thể `loaded` cho B |
| Component bị hủy | Hai HTTP đang chạy trong `forkJoin` | Không có kết quả muộn cập nhật state của màn hình |

Ngoài marble test, Angular có `HttpTestingController` để chủ động trả kết quả HTTP, tạo lỗi và quan sát thuộc tính `cancelled` của test request khi hủy. Kiểm thử nên xác nhận **kết quả và vòng đời**, không chỉ giá trị cuối cùng xuất hiện.

## 12. Bài tập: quyết định cách ghép và cách kết thúc

Một dashboard có:

- `filters$`: sự kiện thay đổi bộ lọc từ khóa và cấp độ, có thể phát nhiều lần.
- `coursesRequest$(filter)`: HTTP trả danh sách khóa học rồi complete.
- `summaryRequest$(filter)`: HTTP trả tổng số bản ghi rồi complete.
- `notifications$`: luồng sự kiện thông báo dài hạn, có thể chưa bao giờ complete.
- Người dùng có thể rời dashboard khi hai request đang chạy.

Thực hiện các yêu cầu:

1. Chọn operator phù hợp để kết hợp **hai bộ lọc đang thay đổi**, và operator để đợi **hai HTTP request** của mỗi bộ lọc. Giải thích điều kiện `next` và `complete` của từng tầng.
2. Khi bộ lọc B xuất hiện trước khi request A xong, chọn toán tử hủy nhóm request của A. Nêu điều gì xảy ra với các HTTP subscription cũ.
3. Nếu `summaryRequest$` lỗi nhưng danh sách khóa học bắt buộc vẫn tải được, đề xuất hai chính sách: **fail fast** và **dùng số dự phòng**. Đặt `catchError` ở đâu trong mỗi chính sách?
4. Nếu một nhánh trả `EMPTY`, `forkJoin` có phát đủ dữ liệu không? Nếu một nhánh trả `NEVER`, cả dashboard sẽ đợi đến khi nào?
5. `notifications$` có nên nằm trong cùng `forkJoin` với hai HTTP request không? Vì sao?
6. Mô tả khác biệt giữa `takeUntil(cancel$)` trước và sau `switchMap`, khi hủy trong lúc HTTP còn chạy.
7. Viết ba kiểm thử: một API lỗi; đổi bộ lọc hủy request cũ; rời component không còn state update muộn.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Dùng `combineLatest` cho bộ lọc (cần `startWith` nếu nguồn chưa có giá trị đầu), `forkJoin` cho hai HTTP hoàn thành một lần.
2. Đặt `switchMap` ngoài nhóm `forkJoin`; bộ lọc B làm hủy subscription nhóm request A, không cho kết quả A ghi đè B.
3. Fail fast: để lỗi của `summaryRequest$` làm `forkJoin` lỗi và bắt kết quả lỗi ở nhánh của `switchMap`. Dự phòng: thêm `catchError(() => of({ total: 0 }))` **chỉ cho summary**, nếu 0 là giả định nghiệp vụ được chấp nhận.
4. `EMPTY`: không có tuple đầy đủ; `forkJoin` complete không phát `next`. `NEVER`: không complete, nên `forkJoin` phải được hủy hoặc giới hạn thời gian để tránh đợi vô hạn.
5. Không, nếu `notifications$` là luồng dài hạn không hoàn thành. Dùng subscription/`AsyncPipe` riêng, hoặc `merge`/cơ chế phù hợp tùy ý nghĩa thông báo.
6. `takeUntil` trước `switchMap` chỉ hoàn thành outer và có thể để inner chạy nốt; đặt sau `switchMap` hủy toàn bộ nhánh đang chạy.
7. Xác nhận state lỗi được phát cho lượt lỗi nhưng outer stream còn hoạt động; `switchMap` hủy request A khi B tới; `takeUntilDestroyed` dọn subscription khi component bị hủy.

</details>

## Ghi nhớ

Khi kết hợp nhiều Observable, hãy phân biệt **điều kiện phát giá trị**, **điều kiện kết thúc** và **chủ sở hữu của quyền hủy**. `combineLatest` dùng giá trị mới nhất của các nguồn đang sống; `forkJoin` chờ mọi nguồn có kết quả cuối và complete; `zip` ghép theo thứ tự; `merge` chuyển tiếp song song; `concat` đăng ký tuần tự. Một lỗi chưa được xử lý thường kết thúc phép kết hợp và dọn subscription con; `unsubscribe` dọn tài nguyên nhưng không tự gửi `complete`. Trong Angular, đặt `catchError` đúng phạm vi, `switchMap` quanh nhóm request cần thay thế và `takeUntilDestroyed` sau luồng bất đồng bộ để trạng thái phản ánh đúng lượt yêu cầu mới nhất.
