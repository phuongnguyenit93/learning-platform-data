# Giới hạn số giá trị bằng take, first và các điều kiện phù hợp

Trong lập trình phản ứng, không phải lúc nào ta cũng cần quan sát một luồng mãi mãi. Một ứng dụng Angular có thể chỉ cần **hai thông báo đầu tiên**, **giá trị đầu tiên thỏa điều kiện**, hoặc **nhận dữ liệu cho đến khi màn hình bị hủy**. RxJS cung cấp các toán tử để diễn đạt những giới hạn đó ngay trong pipeline.

Bài học thuộc chương **Biến đổi và lọc** của module `ANGULAR_REACTIVE_PROGRAMMING`. Ta sẽ tìm hiểu `take`, `first` và các toán tử giới hạn theo điều kiện, đồng thời liên hệ với **Signals**, **RxJS**, **NgRx** và việc kiểm soát subscription, yêu cầu HTTP đến muộn, cũng như kiểm thử chuyển đổi trạng thái trong Angular.

## 1. Vì sao cần giới hạn một stream?

`Observable<T>` phát các thông báo `next(value)` theo thời gian, rồi có thể `complete()`, `error(error)` hoặc tiếp tục không xác định thời điểm kết thúc. Một subscriber chỉ cần một phần của stream sẽ phải trả lời:

1. **Cần bao nhiêu giá trị?** Ví dụ tối đa ba lần cập nhật.
2. **Có điều kiện chọn không?** Ví dụ lần đầu trạng thái chuyển thành `ready`.
3. **Khi nào ngừng quan sát?** Ví dụ component biến mất, người dùng bấm Hủy hoặc hết phiên.
4. **Điều gì xảy ra nếu nguồn không có giá trị phù hợp?** Hoàn tất lặng lẽ, phát mặc định hay báo lỗi?
5. **Dừng quan sát có dừng công việc nguồn không?** Tùy teardown và loại nguồn, đặc biệt với Promise và HTTP.

Ví dụ đơn giản:

```ts
import { from, first, take } from 'rxjs';

const numbers$ = from([3, 7, 10, 14]);

numbers$.pipe(take(2)).subscribe(value => console.log('take:', value));
// take: 3
// take: 7

numbers$.pipe(first(value => value >= 10)).subscribe(value => {
  console.log('first:', value);
});
// first: 10
```

Cùng một nguồn nhưng ý nghĩa khác nhau:

- `take(2)` nhận **hai giá trị đầu tiên**, bất kể nội dung.
- `first(value => value >= 10)` tìm **giá trị đầu tiên đạt điều kiện**, bỏ qua các giá trị trước đó.
- Cả hai đều có thể **hoàn tất luồng kết quả sớm** và hủy subscription tới nguồn khi mục tiêu đã đạt.

Có thể hình dung:

```text
Nguồn:           --3--7--10--14--16--|
take(2):         --3--7|
first(x >= 10):  --------10|
                                         |: complete
```

Các sơ đồ thời gian trong bài mang tính khái niệm; những nguồn `from(array)` thông thường thực tế phát đồng bộ khi subscribe.

## 2. `take(n)`: lấy tối đa n giá trị đầu tiên

`take(n)` cho phép tối đa `n` thông báo `next` của nguồn đi qua, theo đúng thứ tự. Khi đã nhận đủ, Observable sau toán tử `take` sẽ `complete` và ngừng subscription phía nguồn.

```ts
import { of, take } from 'rxjs';

of('A', 'B', 'C', 'D').pipe(
  take(2)
).subscribe({
  next: value => console.log(value),
  complete: () => console.log('Hoàn tất')
});

// A
// B
// Hoàn tất
```

Giá trị `C` và `D` không đi vào subscriber cuối. Mục đích là giới hạn **số lần phát**, không phải lọc dựa trên dữ liệu.

### 2.1. Ít giá trị hơn giới hạn, nguồn rỗng và `take(0)`

```ts
import { EMPTY, of, take } from 'rxjs';

of('A').pipe(take(3)).subscribe({
  next: value => console.log('A:', value),
  complete: () => console.log('A complete')
});
// A: A
// A complete

EMPTY.pipe(take(1)).subscribe({
  next: value => console.log('B:', value),
  complete: () => console.log('B complete')
});
// Chỉ có B complete

of(1, 2, 3).pipe(take(0)).subscribe({
  next: value => console.log('C:', value),
  complete: () => console.log('C complete')
});
// Chỉ có C complete
```

| Trường hợp | Số lần `next` đầu ra | Khi nào hoàn tất? |
|---|---:|---|
| `of(1, 2, 3).pipe(take(2))` | 2 | Sau giá trị thứ hai |
| `of(1).pipe(take(3))` | 1 | Khi nguồn kết thúc |
| `EMPTY.pipe(take(1))` | 0 | Khi nguồn rỗng hoàn tất |
| `of(1, 2).pipe(take(0))` | 0 | Ngay lập tức, không cần nhận giá trị nguồn |

`take(n)` **không đảm bảo sẽ nhận đủ n giá trị**. Nó chỉ đặt **giới hạn trên**. Nếu nguồn chỉ phát một lần hoặc hoàn tất rỗng, `take(3)` không tự tạo thêm dữ liệu và không báo lỗi vì thiếu giá trị.

### 2.2. Với nguồn vô hạn

`interval(1000)` phát các số `0, 1, 2, ...` theo mỗi 1.000 ms. `take(3)` khiến subscriber tự kết thúc sau ba lần phát:

```ts
import { interval, take } from 'rxjs';

interval(1000).pipe(
  take(3)
).subscribe({
  next: value => console.log(value),
  complete: () => console.log('Đủ ba lần phát')
});

// Sau khoảng 1 giây: 0
// Sau khoảng 2 giây: 1
// Sau khoảng 3 giây: 2
// Đủ ba lần phát
```

Không cần tự đặt bộ đếm và gọi `unsubscribe()` trong callback. Toán tử đã diễn đạt hợp đồng **“nhận tối đa ba giá trị, sau đó hoàn tất”**.

### 2.3. `take` và việc dừng nguồn

`take` không chỉ bỏ bớt giá trị ở cuối pipeline; khi đạt giới hạn, nó còn **hủy subscription đến nguồn**. Nếu nguồn có teardown thích hợp, teardown sẽ được chạy:

```ts
import { interval, finalize, take } from 'rxjs';

interval(1000).pipe(
  finalize(() => console.log('Nguồn đã được dọn')),
  take(2)
).subscribe(value => console.log(value));

// 0
// 1
// Nguồn đã được dọn
```

`finalize` chạy khi subscription kết thúc do hoàn tất, lỗi hoặc hủy đăng ký. Việc dọn tài nguyên của một Observable có teardown **không đồng nghĩa** có thể hủy mọi tác vụ bên ngoài: Promise đã bắt đầu vẫn có thể chạy, và thao tác ghi dữ liệu đã tới backend có thể vẫn được thực hiện.

## 3. `first()`: chỉ nhận giá trị đầu tiên

Không truyền predicate, `first()` nhận lần phát `next` đầu tiên rồi hoàn tất.

```ts
import { of, first } from 'rxjs';

of('idle', 'loading', 'ready').pipe(
  first()
).subscribe(value => console.log(value));

// idle
```

Nếu nguồn phát giá trị đầu tiên, kết quả của `take(1)` và `first()` giống nhau. Tuy nhiên, **khi nguồn rỗng chúng khác nhau**.

### 3.1. `first()` báo lỗi nếu nguồn hoàn tất mà chưa phát gì

```ts
import { EMPTY, first, take } from 'rxjs';

EMPTY.pipe(take(1)).subscribe({
  next: value => console.log('take:', value),
  complete: () => console.log('take complete')
});
// take complete

EMPTY.pipe(first()).subscribe({
  next: value => console.log('first:', value),
  error: error => console.log('first error:', error.name),
  complete: () => console.log('first complete')
});
// first error: EmptyError
```

| Tiêu chí | `take(1)` | `first()` |
|---|---|---|
| Có một hoặc nhiều giá trị | Lấy giá trị đầu tiên, hoàn tất | Lấy giá trị đầu tiên, hoàn tất |
| Nguồn hoàn tất không có `next` | Hoàn tất bình thường | Phát lỗi `EmptyError` |
| Muốn diễn đạt | “Tối đa một giá trị là đủ” | “Phải có giá trị đầu tiên; thiếu là lỗi” |

Đây là lựa chọn có ý nghĩa nghiệp vụ: một nơi chấp nhận “không có kết quả” có thể dùng `take(1)`; nơi yêu cầu bắt buộc xuất hiện dữ liệu đầu tiên có thể dùng `first()` để phát hiện điều kiện thiếu.

### 3.2. `first(predicate)`: tìm lần phát đầu tiên thỏa điều kiện

`first` nhận một hàm điều kiện. Các giá trị không thỏa được bỏ qua; khi gặp giá trị đầu tiên thỏa, luồng kết quả phát nó và hoàn tất ngay.

```ts
import { from, first } from 'rxjs';

interface Notification {
  id: string;
  read: boolean;
}

const notifications: Notification[] = [
  { id: 'N01', read: true },
  { id: 'N02', read: true },
  { id: 'N03', read: false },
  { id: 'N04', read: false }
];

from(notifications).pipe(
  first(notification => !notification.read)
).subscribe(notification => {
  console.log(notification.id); // N03
});
```

Điều kiện ở đây áp dụng cho **từng giá trị được phát**, không phải cho cả Observable một lần. `N01` và `N02` không thỏa; `N03` thỏa, nên `N04` không cần được xét tiếp.

Nếu không có phần tử nào thỏa trước khi nguồn complete, `first(predicate)` phát `EmptyError`:

```ts
import { of, first } from 'rxjs';

of(2, 4, 6).pipe(
  first(value => value > 10)
).subscribe({
  next: value => console.log(value),
  error: error => console.log(error.name) // EmptyError
});
```

### 3.3. `first(predicate, defaultValue)`: giá trị thay thế khi không có kết quả

Khi việc không tìm thấy là một tình huống bình thường, có thể cung cấp giá trị mặc định:

```ts
import { of, first } from 'rxjs';

of(2, 4, 6).pipe(
  first(value => value > 10, -1)
).subscribe(value => console.log(value));

// -1
```

`defaultValue` chỉ được phát khi nguồn **hoàn tất mà không có giá trị phù hợp**. Nó không được phát ngay khi subscriber bắt đầu và không làm một nguồn **không bao giờ hoàn tất** tự có kết quả.

```ts
import { NEVER, first } from 'rxjs';

NEVER.pipe(
  first(value => value === 1, -1)
).subscribe(value => console.log(value));

// Không in gì: NEVER không phát giá trị và cũng không complete.
```

Với bài toán tải dữ liệu, nên dùng union type hoặc `null` làm mặc định khi `-1` có thể trùng với dữ liệu hợp lệ:

```ts
import { from, first } from 'rxjs';

const prices$ = from([100, 200, 300]);

prices$.pipe(
  first(price => price > 1000, null)
).subscribe(price => {
  if (price === null) {
    console.log('Không có giá phù hợp');
  } else {
    console.log('Giá tìm thấy:', price);
  }
});
```

**Lưu ý:** giá trị thay thế không sửa lỗi thật của nguồn. Nếu upstream `error`, lỗi vẫn được chuyển tiếp; `defaultValue` chỉ xử lý trường hợp nguồn hoàn tất mà chưa tìm được `next` thỏa điều kiện.

## 4. `filter` kết hợp `take` khác với `first(predicate)` như thế nào?

Một công thức thường gặp:

```ts
import { from, filter, take, first } from 'rxjs';

const scores$ = from([30, 40, 75, 90]);

scores$.pipe(
  filter(score => score >= 70),
  take(1)
).subscribe(value => console.log('A:', value));
// A: 75

scores$.pipe(
  first(score => score >= 70)
).subscribe(value => console.log('B:', value));
// B: 75
```

Trong trường hợp có giá trị thỏa, hai pipeline cho kết quả giống nhau. Nhưng khi **không có giá trị thỏa**:

- `filter(predicate)` + `take(1)`: hoàn tất **không phát gì**.
- `first(predicate)`: phát lỗi **`EmptyError`**.
- `first(predicate, fallback)`: phát `fallback` rồi hoàn tất.

`first(predicate)` cũng biểu diễn ý định “tôi yêu cầu một kết quả phù hợp” cô đọng hơn, trong khi `filter + take(1)` phù hợp khi việc không tìm thấy được phép im lặng.

### 4.1. Thứ tự các toán tử thay đổi kết quả

```ts
import { of, filter, take } from 'rxjs';

const source$ = of(1, 2, 3, 4, 5, 6);

source$.pipe(
  filter(value => value % 2 === 0),
  take(2)
).subscribe(value => console.log('A:', value));
// A: 2
// A: 4

source$.pipe(
  take(2),
  filter(value => value % 2 === 0)
).subscribe(value => console.log('B:', value));
// B: 2
```

| Pipeline | Giá trị đầu vào được xét | Giá trị đầu ra |
|---|---|---|
| `filter(chẵn) → take(2)` | Xét cho đến khi có hai số chẵn | `2, 4` |
| `take(2) → filter(chẵn)` | Chỉ hai số đầu `1, 2` rồi mới lọc | `2` |

**Quy tắc:** Nếu yêu cầu là “lấy tối đa hai **giá trị phù hợp**”, đặt `filter` **trước** `take(2)`. Nếu yêu cầu là “chỉ kiểm tra hai thông báo đầu tiên, rồi chọn những thông báo thỏa”, đặt `take(2)` trước.

### 4.2. Đừng nhầm giới hạn số giá trị với giới hạn thời gian

`take(3)` không đồng nghĩa “chờ ba giây” và `first()` không đặt deadline. Nếu một Observable im lặng không bao giờ phát và không hoàn tất, các toán tử này có thể tiếp tục chờ.

Để kết thúc theo thời gian, sử dụng cơ chế khác như `takeUntil(timer(...))` hoặc `timeout(...)` khi cần báo lỗi nếu quá hạn; chúng có ngữ nghĩa khác với `take(n)`.

## 5. `takeWhile(predicate)`: nhận dữ liệu khi điều kiện còn đúng

`takeWhile` giữ các giá trị đầu dòng **trong khi** predicate còn đúng. Ngay khi gặp giá trị đầu tiên **không thỏa**, nó kết thúc luồng và hủy upstream. Các giá trị sau đó **không được kiểm tra** nữa.

```ts
import { from, takeWhile } from 'rxjs';

from([1, 2, 3, 2, 1]).pipe(
  takeWhile(value => value < 3)
).subscribe(value => console.log(value));

// 1
// 2
```

Số `3` đầu tiên khiến luồng hoàn tất. Dù phía sau còn `2`, `1` nhỏ hơn 3, chúng cũng không đến subscriber vì `takeWhile` **đã dừng vĩnh viễn**.

So sánh với `filter`:

```ts
import { from, filter, takeWhile } from 'rxjs';

from([1, 2, 3, 2, 1]).pipe(
  filter(value => value < 3)
).subscribe(value => console.log('filter:', value));
// filter: 1, 2, 2, 1 (bốn dòng)

from([1, 2, 3, 2, 1]).pipe(
  takeWhile(value => value < 3)
).subscribe(value => console.log('takeWhile:', value));
// takeWhile: 1, 2 (hai dòng)
```

`filter` chọn **mọi giá trị** thỏa trong suốt vòng đời của nguồn. `takeWhile` kiểm tra **điều kiện tiếp tục** và ngừng ngay khi điều kiện thất bại.

### 5.1. Tham số `inclusive`: có giữ giá trị làm điều kiện sai không?

`takeWhile(predicate, true)` cho phép phát thêm **chính giá trị đầu tiên làm predicate sai**, rồi hoàn tất.

```ts
import { of, takeWhile } from 'rxjs';

of(10, 20, 30, 40).pipe(
  takeWhile(value => value < 30)
).subscribe(value => console.log('A:', value));
// A: 10
// A: 20

of(10, 20, 30, 40).pipe(
  takeWhile(value => value < 30, true)
).subscribe(value => console.log('B:', value));
// B: 10
// B: 20
// B: 30
```

Cách dùng phù hợp, ví dụ, khi cần ghi nhận **cả thông báo kết thúc phiên** rồi mới ngừng theo dõi. Tuy nhiên, nếu thông báo kết thúc cần được xử lý bởi một nhánh riêng hoặc cập nhật trạng thái nghiệp vụ, phải thiết kế đường xử lý rõ ràng; đừng dùng `inclusive` mà không xét ý nghĩa của sự kiện dừng.

### 5.2. Cẩn thận với điều kiện “cờ đang hoạt động”

Một cách viết dễ gây hiểu nhầm:

```ts
// Chỉ mang tính minh họa bẫy, không khuyến khích dùng để dọn component.
source$.pipe(
  takeWhile(() => componentAlive)
);
```

`takeWhile` chỉ đánh giá predicate **khi nguồn phát giá trị**. Nếu `componentAlive` đã chuyển thành `false` nhưng nguồn im lặng, subscription **chưa bị hủy ngay**, nên có thể giữ tài nguyên.

Để dừng theo **một sự kiện độc lập** (component bị destroy, người dùng hủy, hết phiên), dùng `takeUntil` hoặc trong Angular dùng `takeUntilDestroyed`. Điều kiện “sự kiện nào xuất hiện” khác với điều kiện “giá trị hiện tại còn thỏa hay không”.

## 6. `takeUntil(notifier)`: ngừng khi một nguồn khác phát tín hiệu

`takeUntil(notifier$)` cho dữ liệu từ nguồn chính đi qua **cho đến khi notifier$ phát một giá trị `next`**. Khi đó output complete và hủy subscription tới nguồn chính.

```ts
import { interval, takeUntil, timer } from 'rxjs';

const ticks$ = interval(1000);
const stop$ = timer(2500);

ticks$.pipe(
  takeUntil(stop$)
).subscribe({
  next: value => console.log(value),
  complete: () => console.log('Dừng theo tín hiệu')
});

// Khoảng giây thứ 1: 0
// Khoảng giây thứ 2: 1
// Khoảng giây thứ 2,5: Dừng theo tín hiệu
```

Có thể hình dung:

```text
Nguồn:       ---0---1---2---3---4--- ...
Notifier:    ---------STOP
takeUntil:   ---0---1|
```

Thời điểm `STOP` là nơi notifier phát `next`, không cần notifier tự `complete`.

### 6.1. Notifier chỉ hoàn tất thì sao?

Khác biệt thường bị bỏ sót: **`takeUntil` phản ứng với `next` của notifier, không phải chỉ với `complete`**.

```ts
import { EMPTY, of, takeUntil } from 'rxjs';

of(1, 2, 3).pipe(
  takeUntil(EMPTY)
).subscribe(value => console.log(value));
// 1
// 2
// 3
```

`EMPTY` complete ngay nhưng không `next`. Vì vậy không có tín hiệu dừng, nguồn chính vẫn phát bình thường.

Ngược lại:

```ts
of(1, 2, 3).pipe(
  takeUntil(of('STOP'))
).subscribe({
  next: value => console.log(value),
  complete: () => console.log('Hoàn tất ngay')
});

// Chỉ có: Hoàn tất ngay
```

Vì notifier `of('STOP')` phát đồng bộ ngay khi subscribe, `takeUntil` có thể đóng output trước khi nguồn chính được đăng ký.

Nếu notifier **phát lỗi**, lỗi đó được chuyển đến output thay vì hoàn tất bình thường; chỉ một `complete` rỗng của notifier thì không đủ để dừng.

### 6.2. Dùng Subject làm tín hiệu Hủy

```ts
import { Subject, interval, takeUntil } from 'rxjs';

const cancel$ = new Subject<void>();

const subscription = interval(1000).pipe(
  takeUntil(cancel$)
).subscribe({
  next: value => console.log('Tick:', value),
  complete: () => console.log('Đã dừng')
});

// Khi người dùng bấm Hủy:
cancel$.next();
cancel$.complete();
```

Gọi `cancel$.next()` mới là hành động khiến `takeUntil` dừng. `cancel$.complete()` sau đó giúp kết thúc notifier mà ta sở hữu; chỉ gọi `complete()` **không** kích hoạt dừng subscription đã có.

Cần quản lý vòng đời và quyền phát của `cancel$` rõ ràng. Với component Angular hiện đại, có tiện ích chuyên dụng để gắn vòng đời destroy, không cần tự tạo một Subject chỉ để dọn đăng ký.

## 7. So sánh các toán tử bằng ý nghĩa yêu cầu

| Toán tử | Quy tắc nhận | Nếu nguồn kết thúc trước khi đủ điều kiện | Tình huống điển hình |
|---|---|---|---|
| `take(n)` | Tối đa n lần `next` đầu tiên | Complete bình thường, dù nhận ít hơn n | Chỉ lấy ba thông báo đầu |
| `take(1)` | Tối đa một lần `next` | Complete bình thường nếu rỗng | Nhận một kết quả nếu có |
| `first()` | Lần `next` đầu tiên | `EmptyError` nếu rỗng | Bắt buộc phải có kết quả đầu |
| `first(predicate)` | Giá trị đầu tiên thỏa | `EmptyError` nếu không khớp | Đợi trạng thái đầu tiên đạt điều kiện |
| `first(predicate, fallback)` | Giá trị đầu tiên thỏa; nếu không có thì fallback | Phát fallback rồi complete | Có cách xử lý “không tìm thấy” |
| `filter(predicate), take(n)` | Tối đa n giá trị **thỏa** | Complete bình thường khi nguồn kết thúc | Lấy ba bản ghi hợp lệ đầu |
| `takeWhile(predicate)` | Các giá trị liên tục còn thỏa, tính từ đầu | Complete bình thường | Đọc thông báo đến khi gặp trạng thái dừng |
| `takeUntil(notifier$)` | Giá trị nguồn cho đến khi notifier phát `next` | Nguồn tự complete nếu notifier chưa báo | Dừng khi hủy thao tác, rời trang hoặc hết phiên |

Chọn theo **hợp đồng dữ liệu** trước khi chọn theo độ ngắn của code. Đặc biệt, khác biệt giữa “không có kết quả” và “phải có một kết quả” tác động trực tiếp đến xử lý lỗi.

## 8. Angular: giới hạn subscription theo vòng đời component

Một component dùng `FormControl.valueChanges` có thể phát nhiều giá trị trong suốt thời gian màn hình tồn tại. Nếu subscribe thủ công, cần đảm bảo subscription được dọn khi component bị hủy.

Angular cung cấp `takeUntilDestroyed` từ `@angular/core/rxjs-interop`. Nó gắn subscription với vòng đời `DestroyRef`, có mục tiêu tương tự `takeUntil(destroy$)` nhưng không cần tự quản lý Subject tín hiệu hủy.

```ts
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { filter, map, take } from 'rxjs';

@Component({
  selector: 'app-profile-editor',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <input [formControl]="nameControl" placeholder="Tên hiển thị" />
    <p>Tên hợp lệ đầu tiên: {{ firstValidName() ?? 'Chưa có' }}</p>
  `
})
export class ProfileEditorComponent {
  private readonly destroyRef = inject(DestroyRef);

  readonly nameControl = new FormControl('', { nonNullable: true });
  readonly firstValidName = signal<string | null>(null);

  constructor() {
    this.nameControl.valueChanges.pipe(
      map(name => name.trim()),
      filter(name => name.length >= 3),
      take(1),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(name => this.firstValidName.set(name));
  }
}
```

Chuỗi trên có **hai điều kiện dừng độc lập**:

1. `take(1)` dừng sau **tên hợp lệ đầu tiên**. Hai ký tự đầu không được tính vì `filter` đứng trước.
2. `takeUntilDestroyed(this.destroyRef)` dừng subscription nếu component bị hủy trước khi có tên hợp lệ.

`firstValidName` là Signal giữ **giá trị hiện tại đã chốt** để template đọc; nó không còn tự đổi sau khi `take(1)` hoàn tất. Trường hợp sản phẩm muốn cập nhật liên tục tên người dùng, hãy bỏ `take(1)`.

Ví dụ dùng `filter + take(1)` vì việc component kết thúc trước khi người dùng nhập tên hợp lệ là một tình huống bình thường. Nếu dùng `first(name => name.length >= 3)`, hãy nhớ `first` có thể báo `EmptyError` khi nguồn thực sự **complete** mà không có tên hợp lệ. Khi subscription bị hủy theo destroy ở downstream, đó là cơ chế dừng quan sát, không phải một giá trị hợp lệ đã xuất hiện.

### 8.1. Có cần `takeUntilDestroyed` khi đã dùng `take(1)` không?

Nếu nguồn chắc chắn phát trong vòng đời component, `take(1)` sẽ tự kết thúc. Nhưng một luồng sự kiện có thể **không bao giờ phát**: người dùng có thể rời trang mà không nhập gì. Khi đó `takeUntilDestroyed` bảo vệ vòng đời subscription.

Nếu nguồn là `HttpClient.get<T>()` thông thường, nó hay phát một response rồi tự complete. Không cần thêm `take(1)` chỉ để lấy response duy nhất trong trường hợp đơn giản; vẫn phải chú ý vòng đời nếu component có thể biến mất khi HTTP đang chạy. Khi dùng `observe: 'events'`, một HTTP Observable có thể phát **nhiều sự kiện tiến trình**; thêm `take(1)` lúc này có thể lấy sự kiện đầu tiên thay vì body phản hồi mong muốn.

### 8.2. Khi nào không cần subscribe thủ công?

Angular có thể tiêu thụ Observable qua `AsyncPipe` trong template hoặc chuyển Observable thành Signal bằng `toSignal` trong ngữ cảnh injection. Chúng có cơ chế quản lý subscription phù hợp với vòng đời sử dụng, giảm số đoạn subscribe thủ công cần viết.

```ts
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { HttpClient } from '@angular/common/http';
import { map } from 'rxjs';

interface Profile {
  displayName: string;
}

@Component({
  selector: 'app-current-profile',
  standalone: true,
  template: `<p>{{ displayName() }}</p>`
})
export class CurrentProfileComponent {
  private readonly http = inject(HttpClient);

  readonly displayName = toSignal(
    this.http.get<Profile>('/api/profile').pipe(
      map(profile => profile.displayName)
    ),
    { initialValue: 'Đang tải...' }
  );
}
```

Giả định ứng dụng đã cấu hình `provideHttpClient()`. `toSignal` giữ giá trị mới nhất cho template đọc; nếu API có thể lỗi, ứng dụng cần mô hình hóa loading/error rõ ràng. Ví dụ chỉ minh họa đường chuyển Observable → Signal.

## 9. Tình huống bất đồng bộ: `take(1)` không thay `switchMap`

Giả sử người dùng gõ `"a"`, `"an"`, `"ang"`. Mỗi lần tìm kiếm HTTP trả về **một danh sách** rồi complete. Thêm `take(1)` vào **từng** HTTP request chỉ lấy một response từ **mỗi request**; nó **không quyết định request nào còn phù hợp khi từ khóa thay đổi**.

Cần xử lý theo luồng thay đổi từ khóa:

```ts
import { HttpClient } from '@angular/common/http';
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  catchError, debounceTime, distinctUntilChanged,
  map, of, switchMap
} from 'rxjs';

interface Product {
  id: string;
  name: string;
}

@Component({
  selector: 'app-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <input [formControl]="queryControl" placeholder="Tìm sản phẩm" />
    <ul>
      @for (product of products(); track product.id) {
        <li>{{ product.name }}</li>
      }
    </ul>
  `
})
export class SearchComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  readonly queryControl = new FormControl('', { nonNullable: true });
  readonly products = signal<readonly Product[]>([]);

  constructor() {
    this.queryControl.valueChanges.pipe(
      map(query => query.trim()),
      debounceTime(300),
      distinctUntilChanged(),
      switchMap(query =>
        query
          ? this.http.get<Product[]>('/api/products', {
              params: { q: query }
            }).pipe(catchError(() => of([] as Product[])))
          : of([] as Product[])
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(products => this.products.set(products));
  }
}
```

Trong ví dụ:

- `debounceTime(300)` chỉ đưa từ khóa đi tiếp khi người dùng tạm dừng gõ khoảng 300 ms.
- `distinctUntilChanged()` bỏ các từ khóa liên tiếp giống nhau.
- `switchMap` hủy subscription tới HTTP cũ **khi một từ khóa mới đi đến nó**, nhờ đó kết quả từ subscription cũ không ghi đè kết quả từ truy vấn mới.
- `takeUntilDestroyed` dọn cả pipeline khi component bị hủy.
- `products` là Signal giữ **giá trị hiện tại**; các chuyển đổi bất đồng bộ được điều phối bởi RxJS.

Lưu ý: trong khoảng debounce, truy vấn cũ vẫn có thể hoàn thành và hiển thị. Nếu yêu cầu giao diện nghiêm ngặt rằng kết quả phải luôn khớp với **ký tự vừa nhập**, hãy gắn kết quả với từ khóa đã gửi rồi kiểm tra lại trước khi hiển thị hoặc đổi chính sách hủy. `switchMap` bảo vệ thứ tự tại **đầu vào sau debounce**, không hủy ngay khi người dùng gõ ký tự chưa đi qua pipeline.

Với **POST tạo đơn/thanh toán**, ngừng subscription không đảm bảo backend ngừng xử lý yêu cầu. Không mặc định dùng `switchMap` hoặc `take(1)` để giải quyết chuyện chống gửi trùng; cần chính sách xử lý command, concurrency và idempotency phù hợp nghiệp vụ.

## 10. NgRx: đợi một trạng thái, hay quan sát trạng thái liên tục?

Trong NgRx, `store.select(selector)` trả Observable các giá trị trạng thái được chọn. Cần phân biệt:

- **Đọc giá trị hiện tại**: có thể dùng `store.selectSignal(selector)` trong component và gọi Signal để đọc.
- **Quan sát mọi thay đổi tiếp theo**: `store.select(selector)` và xử lý liên tục theo vòng đời.
- **Đợi lần đầu thỏa điều kiện**: `store.select(selector).pipe(filter(...), take(1))` hoặc `first(predicate)` với ý nghĩa lỗi khác nhau.

Ví dụ trong một service thao tác riêng biệt:

```ts
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { filter, firstValueFrom, map, take } from 'rxjs';

interface AuthState {
  userId: string | null;
  ready: boolean;
}

// Giả định selector đã được định nghĩa và đăng ký trong Store.
declare const selectAuthState: (state: unknown) => AuthState;

@Injectable({ providedIn: 'root' })
export class AuthWaiter {
  private readonly store = inject(Store);

  // Promise hoàn thành khi có userId hợp lệ đầu tiên.
  async waitForUserId(): Promise<string> {
    return firstValueFrom(
      this.store.select(selectAuthState).pipe(
        filter((state): state is AuthState & { userId: string } =>
          state.ready && state.userId !== null
        ),
        take(1),
        map(state => state.userId)
      )
    );
  }
}
```

Đoạn trên là ví dụ **có chủ đích về sự chờ đợi**. Chỉ dùng mô hình này khi yêu cầu “đợi có userId” thực sự phù hợp. Nếu Store **không bao giờ** chuyển sang trạng thái thỏa, Promise của `firstValueFrom` **không tự kết thúc**; trong ứng dụng cần deadline, hủy hoặc trạng thái lỗi tương ứng. Đây không phải cách khuyên dùng để đọc mọi trạng thái trên UI; hiển thị liên tục thường nên dùng selector/Signal trực tiếp.

Cũng cần lưu ý rằng `firstValueFrom` sẽ **reject với `EmptyError`** nếu Observable hoàn tất mà chưa phát giá trị. Ngay cả khi upstream có `take(1)` và không báo lỗi, chính `firstValueFrom` vẫn yêu cầu lấy được giá trị đầu tiên để resolve. Như vậy, semantics của **toán tử** và semantics của **chuyển đổi Observable → Promise** là hai lớp riêng.

### Khi dùng Effect trong NgRx

Effect có thể dùng `take(1)` hoặc `first(predicate)` để đọc dữ liệu nguồn trong một tình huống rất cụ thể. Nhưng “lấy một giá trị” **không tự động** xử lý concurrency của nhiều action đầu vào. Với một quy trình nhiều lần phát action, hãy chọn `switchMap`, `concatMap`, `mergeMap` hoặc `exhaustMap` theo yêu cầu nghiệp vụ, và bảo đảm luồng dữ liệu không bị kết thúc sớm khiến Effect ngừng nghe action.

## 11. Những lỗi phổ biến và cách sửa

### Lỗi 1: Dùng `first()` nhưng coi nguồn rỗng là bình thường

```ts
import { EMPTY, first } from 'rxjs';

EMPTY.pipe(first()).subscribe(); // Nếu không xử lý lỗi, EmptyError không được tiếp nhận.
```

Nếu kết quả có thể vắng mặt, dùng `take(1)` hoặc `first(predicate, fallback)`; nếu thiếu kết quả là lỗi thật, xử lý kênh `error` và cung cấp phản hồi phù hợp.

### Lỗi 2: Đặt `take(1)` trước `filter`

```ts
source$.pipe(
  take(1),
  filter(isValid)
);
```

Pipeline chỉ kiểm tra **giá trị đầu tiên của nguồn**. Nếu giá trị đó không hợp lệ, toàn bộ output hoàn tất và không bao giờ xét giá trị sau. Muốn lấy **giá trị hợp lệ đầu tiên**, đổi thành `filter(isValid), take(1)` hoặc `first(isValid)`.

### Lỗi 3: Dùng `takeWhile` để dọn subscription khi component bị hủy

`takeWhile(() => alive)` chỉ kiểm tra lại khi nguồn phát. Sau khi component biến mất, nếu nguồn không phát thêm, subscription có thể vẫn sống. Dùng `takeUntilDestroyed` hoặc notifier `next` rõ ràng.

### Lỗi 4: Chỉ gọi `destroy$.complete()`

`takeUntil(destroy$)` chỉ ngừng khi `destroy$` phát `next`, không phải chỉ khi nó complete. Nếu tự quản lý notifier, cần `destroy$.next()` trước khi complete; trong Angular nên ưu tiên `takeUntilDestroyed`.

### Lỗi 5: Tưởng `take(1)` cho phép chọn đúng response HTTP mới nhất

Mỗi HTTP request có thể đều phát một response rồi complete. `take(1)` không biết từ khóa nào hiện tại, không hủy các request độc lập trước đó và không chống ghi đè bởi phản hồi muộn. Dùng toán tử chuyển luồng như `switchMap` theo nguồn thay đổi từ khóa.

### Lỗi 6: Chỉ cần thời hạn nhưng dùng `take(1)`

Một source không phát sẽ vẫn có subscription đang chờ. Dùng `takeUntil(timer(ms))` nếu muốn **hoàn tất khi hết hạn**, hoặc `timeout` nếu muốn **báo lỗi khi quá hạn**. Đồng thời xử lý trường hợp không nhận giá trị trước deadline.

### Lỗi 7: Giới hạn stream rồi nghĩ backend đã hủy giao dịch

`unsubscribe()` có thể dọn tài nguyên phía client hoặc ngừng phát tới subscriber, nhưng không đảm bảo rollback thao tác ghi đã tới server. Với lệnh nghiệp vụ, phải xét trạng thái server, retry, hủy thực sự và idempotency.

## 12. Kiểm thử số lần phát, lỗi và điều kiện dừng

Những trường hợp đồng bộ có thể kiểm tra trực tiếp bằng Jasmine hoặc framework kiểm thử tương đương.

### 12.1. `take` giới hạn đúng số lượng

```ts
import { of, take } from 'rxjs';

describe('take', () => {
  it('phát nhiều nhất hai giá trị rồi complete', () => {
    const received: number[] = [];
    let completed = false;

    of(1, 2, 3, 4).pipe(take(2)).subscribe({
      next: value => received.push(value),
      complete: () => { completed = true; }
    });

    expect(received).toEqual([1, 2]);
    expect(completed).toBeTrue();
  });
});
```

### 12.2. Nguồn rỗng: `take(1)` và `first()` cho kết quả khác nhau

```ts
import { EMPTY, first, take } from 'rxjs';

describe('empty source', () => {
  it('take(1) hoàn tất mà không phát', () => {
    let nextCount = 0;
    let completed = false;

    EMPTY.pipe(take(1)).subscribe({
      next: () => nextCount++,
      complete: () => { completed = true; }
    });

    expect(nextCount).toBe(0);
    expect(completed).toBeTrue();
  });

  it('first() báo EmptyError', () => {
    let errorName: string | undefined;

    EMPTY.pipe(first()).subscribe({
      error: (error: Error) => { errorName = error.name; }
    });

    expect(errorName).toBe('EmptyError');
  });
});
```

### 12.3. `takeUntil` chỉ dừng khi notifier phát

```ts
import { Subject, takeUntil } from 'rxjs';

describe('takeUntil', () => {
  it('dừng sau notifier.next', () => {
    const source$ = new Subject<number>();
    const stop$ = new Subject<void>();
    const received: number[] = [];
    let completed = false;

    source$.pipe(takeUntil(stop$)).subscribe({
      next: value => received.push(value),
      complete: () => { completed = true; }
    });

    source$.next(1);
    source$.next(2);
    stop$.next();
    source$.next(3);

    expect(received).toEqual([1, 2]);
    expect(completed).toBeTrue();

    stop$.complete();
    source$.complete();
  });
});
```

Kiểm thử với nguồn thời gian/bất đồng bộ nên chủ động kiểm soát lịch phát, chẳng hạn dùng `TestScheduler`/marble test cho RxJS hoặc `fakeAsync`/`tick` trong bài test Angular phù hợp. Những ca quan trọng gồm: source complete sớm; source không phát; predicate không bao giờ đúng; notifier chỉ complete; notifier `next` khi source đang chạy; component destroy trước khi có giá trị; phản hồi HTTP cũ đến sau truy vấn mới.

## 13. Bài tập tự thực hành

### Bài A — Dự đoán giá trị và cách kết thúc

Với nguồn `of(1, 2, 3, 4, 5)`, hãy dự đoán output:

```ts
import { of, filter, first, take, takeWhile } from 'rxjs';

const source$ = of(1, 2, 3, 4, 5);

const a$ = source$.pipe(take(3));
const b$ = source$.pipe(first(value => value > 3));
const c$ = source$.pipe(filter(value => value % 2 === 0), take(2));
const d$ = source$.pipe(takeWhile(value => value < 3, true));
```

<details>
<summary>Đáp án bài A</summary>

- `a$` phát `1, 2, 3` rồi complete.
- `b$` phát `4` rồi complete.
- `c$` phát `2, 4` rồi complete.
- `d$` phát `1, 2, 3` rồi complete. `3` là giá trị đầu tiên làm điều kiện sai, nhưng được bao gồm vì `inclusive = true`.

</details>

### Bài B — Nguồn rỗng và fallback

Một stream `from([2, 4, 6])` không có số lớn hơn 10. Hãy chọn giữa ba kết quả:

1. Hoàn tất mà không phát giá trị.
2. Phát `null` rồi hoàn tất.
3. Phát `EmptyError` để yêu cầu bên gọi xử lý dữ liệu bị thiếu.

<details>
<summary>Đáp án bài B</summary>

```ts
import { from, filter, first, take } from 'rxjs';

const numbers$ = from([2, 4, 6]);

// 1. Không có giá trị, complete bình thường.
const optional$ = numbers$.pipe(
  filter(x => x > 10),
  take(1)
);

// 2. Có fallback null.
const withFallback$ = numbers$.pipe(
  first(x => x > 10, null)
);

// 3. Yêu cầu bắt buộc có dữ liệu phù hợp.
const required$ = numbers$.pipe(
  first(x => x > 10)
);
```

</details>

### Bài C — Notifier đã complete nhưng subscriber vẫn chạy

```ts
import { Subject, takeUntil } from 'rxjs';

const source$ = new Subject<number>();
const stop$ = new Subject<void>();
const received: number[] = [];

source$.pipe(takeUntil(stop$)).subscribe(value => received.push(value));
source$.next(1);
stop$.complete();
source$.next(2);
```

Mảng `received` có gì? Muốn dừng sau giá trị `1` cần sửa thế nào?

<details>
<summary>Đáp án bài C</summary>

`received` là `[1, 2]` vì `stop$.complete()` không phát tín hiệu `next`. Cần gọi `stop$.next()` sau `source$.next(1)` rồi mới `stop$.complete()`. Khi đó `received` là `[1]`.

</details>

### Bài D — Chọn toán tử theo yêu cầu Angular

Một component có luồng `notifications$` phát trạng thái `'idle'`, `'loading'`, `'ready'`. Component sẽ bị hủy nếu người dùng rời trang. Hãy mô tả pipeline để:

- Chỉ lấy trạng thái `'ready'` đầu tiên.
- Nếu người dùng rời trang trước lúc `'ready'` thì dừng quan sát.
- Không coi việc người dùng rời trang là lỗi thiếu trạng thái.

<details>
<summary>Gợi ý bài D</summary>

```ts
import { filter, take } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

// Trong component, đã có destroyRef = inject(DestroyRef):
notifications$.pipe(
  filter(status => status === 'ready'),
  take(1),
  takeUntilDestroyed(destroyRef)
).subscribe(() => {
  // Ghi nhận lần đầu trạng thái sẵn sàng.
});
```

`filter` đứng trước `take(1)` để bỏ `idle` và `loading`. `takeUntilDestroyed` xử lý trường hợp component bị hủy trước khi sự kiện sẵn sàng đến.

</details>

## 14. Checklist chọn toán tử giới hạn

- [ ] Mục tiêu là **tối đa n thông báo** hay **n thông báo thỏa predicate**?
- [ ] Đã đặt `filter` đúng vị trí so với `take` chưa?
- [ ] Thiếu giá trị đầu tiên là tình huống bình thường hay phải báo lỗi `EmptyError`?
- [ ] Nếu dùng `first(predicate, fallback)`, nguồn có cơ chế hoàn tất khi không có giá trị không?
- [ ] Điều kiện cần kiểm tra trên **mỗi giá trị** (`takeWhile`) hay một **sự kiện độc lập** (`takeUntil`)?
- [ ] Nếu dùng `takeWhile`, có hiểu rằng nó không kiểm tra lại predicate khi nguồn im lặng không?
- [ ] Notifier của `takeUntil` có thực sự phát `next` hay chỉ complete?
- [ ] Subscription gắn vòng đời Angular đã được dọn bằng `takeUntilDestroyed`, `AsyncPipe`, `toSignal` hoặc cơ chế phù hợp chưa?
- [ ] Đã phân biệt hủy quan sát ở client với hủy công việc Promise/HTTP/backend chưa?
- [ ] Với kết quả HTTP, đã xử lý truy vấn mới đến sau/trước và response muộn bằng toán tử chuyển luồng thích hợp chưa?
- [ ] Với NgRx, đã phân biệt việc chụp trạng thái một lần với quan sát selector liên tục chưa?
- [ ] Đã kiểm thử nguồn rỗng, không thỏa điều kiện, notifier, hoàn tất và vòng đời destroy chưa?

**Ghi nhớ:** `take(n)` giới hạn **số lượng**; `first(predicate)` yêu cầu **giá trị phù hợp đầu tiên** và có thể báo `EmptyError`; `filter + take` cho phép **không tìm thấy** mà vẫn hoàn tất bình thường; `takeWhile` dừng tại giá trị đầu tiên phá vỡ điều kiện; `takeUntil` dừng khi **nguồn notifier phát tín hiệu**. Chọn đúng ngữ nghĩa giúp code Angular vừa ngắn gọn vừa kiểm soát được subscription, phản hồi muộn và chuyển đổi trạng thái.
