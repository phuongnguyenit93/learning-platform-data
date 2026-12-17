# Thu nhóm giá trị bằng `buffer` hoặc `window` theo mục tiêu

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, Angular có thể nhận liên tục dữ liệu từ thao tác người dùng, WebSocket, biểu mẫu hoặc luồng cập nhật trạng thái. Đôi khi xử lý từng giá trị ngay lập tức là quá tốn kém: ví dụ gửi nhiều sự kiện phân tích lên máy chủ, kết xuất danh sách theo nhịp, hoặc tính một chỉ số cho mỗi khoảng thời gian. **RxJS `buffer` và `window`** giúp chia một luồng liên tiếp thành những nhóm có ranh giới xác định.

Bài này thuộc chương **Biến đổi và lọc**. Trọng tâm không chỉ là nhớ tên operator mà là **chọn đúng cách thu nhóm theo mục tiêu**, hiểu khi nào một nhóm được mở/đóng, tính đến dữ liệu cuối cùng, quản lý vòng đời subscription và giữ kiểu dữ liệu rõ ràng khi dùng cùng Signals, NgRx, hoặc HTTP trong Angular.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt `buffer` trả về **mảng các giá trị** với `window` trả về **Observable con** cho từng nhóm.
2. Chọn ranh giới nhóm dựa trên **số lượng**, **thời gian**, **tín hiệu đóng**, hoặc **tín hiệu mở/đóng**.
3. Dự đoán giá trị nằm trong những nhóm **không chồng lấp**, **chồng lấp**, hoặc **có khoảng trống**; giải thích cách xử lý nhóm cuối chưa đủ phần tử.
4. Kết hợp toán tử thu nhóm với `filter`, `mergeMap`, `reduce`, `concatMap`, `takeUntilDestroyed` và dữ liệu Angular mà không làm mất kiểm soát vòng đời.
5. Kiểm thử nhóm và lịch đóng bằng `TestScheduler`, đồng thời đánh giá chi phí bộ nhớ, độ trễ và nguy cơ mất sự kiện.

## 2. Hai câu hỏi độc lập khi thiết kế nhóm

Mọi quyết định thu nhóm có thể tách thành hai trục:

**Trục A — Kết quả bạn cần là gì?**

- **`buffer*`**: tích lũy các giá trị rồi phát **một mảng `T[]`** khi nhóm đóng. Phù hợp khi công việc phải nhận trọn một lô, ví dụ một lần gửi HTTP chứa nhiều sự kiện.
- **`window*`**: khi nhóm bắt đầu, phát **một Observable con `Observable<T>`**. Người nhận có thể subscribe vào nhóm đó và xử lý các giá trị **ngay khi chúng đến**; khi ranh giới đóng, Observable con hoàn thành. Phù hợp khi cần xử lý từng nhóm theo dạng stream, tích lũy trạng thái riêng, hoặc áp dụng một pipeline cho mỗi nhóm.

**Trục B — Khi nào nhóm được đóng hoặc mở?**

- Theo **số phần tử**: `bufferCount` / `windowCount`.
- Theo **thời gian**: `bufferTime` / `windowTime`.
- Theo **notifier phát sự kiện**: `buffer` / `window`.
- Theo **một Observable điều khiển thời điểm kết thúc cho mỗi nhóm**: `bufferWhen` / `windowWhen`.
- Theo **cặp tín hiệu mở và đóng**: `bufferToggle` / `windowToggle`.

Sơ đồ khái niệm:

```text
Nguồn T:              A ─ B ─ C ─ D ─ E ─ |
Ranh giới nhóm:              ↑       ↑

buffer (Observable<T[]>):    [A,B]   [C,D]   [E]
window (Observable<Observable<T>>):
                             W1 ───  W2 ───  W3
                             A,B     C,D      E

| = nguồn hoàn thành; thời điểm phát nhóm phụ thuộc cách đặt ranh giới.
```

Khi nguồn hoàn thành, những nhóm còn mở được kết thúc; một bộ đệm còn phần tử thường được phát lần cuối. Khi một subscription bị **hủy trước lúc đóng nhóm**, phần dữ liệu đang giữ trong buffer **không tự động được gửi ra**. Đây là điểm quan trọng với nghiệp vụ ghi dữ liệu.

### 2.1. Kiểu TypeScript cho biết cấu trúc kết quả

```ts
import { Observable, bufferCount, windowCount } from 'rxjs';

declare const events$: Observable<number>;

const batches$: Observable<number[]> = events$.pipe(
  bufferCount(3)
);

const windows$: Observable<Observable<number>> = events$.pipe(
  windowCount(3)
);
```

Không nhầm `Observable<T[]>` (mỗi lần phát là một mảng) với `Observable<Observable<T>>` (mỗi lần phát là một luồng con). Nếu một phép toán ở phía sau cần một `number` nhưng nhận `number[]` hoặc `Observable<number>`, đó là tín hiệu cần kiểm tra lại cấp dữ liệu đang xử lý.

## 3. Thu nhóm theo số lượng: `bufferCount`

`bufferCount(bufferSize)` thu tối đa `bufferSize` phần tử rồi phát mảng. Ví dụ:

```ts
import { bufferCount, from } from 'rxjs';

from([10, 20, 30, 40, 50]).pipe(
  bufferCount(2)
).subscribe(batch => console.log(batch));

// [10, 20]
// [30, 40]
// [50]
```

Hai nhóm đầu đủ 2 phần tử. Khi nguồn `from([...])` hoàn thành, nhóm cuối `[50]` vẫn được phát mặc dù chưa đủ 2 phần tử. Ngược lại, nếu nguồn phát liên tục và **không bao giờ hoàn thành**, nhóm chưa đủ kích thước sẽ chờ mãi nếu không có cơ chế đóng khác.

### 3.1. `startBufferEvery` điều khiển độ chồng lấp

Chữ ký thường dùng là `bufferCount(bufferSize, startBufferEvery?)`. Khi bỏ `startBufferEvery`, mặc định nó bằng `bufferSize`: các nhóm nối tiếp, không trùng nhau. Tham số thứ hai quyết định **bao nhiêu giá trị thì mở một nhóm mới**.

```ts
import { bufferCount, from } from 'rxjs';

const values = [1, 2, 3, 4, 5];

from(values).pipe(bufferCount(3, 2)).subscribe(console.log);
// [1, 2, 3]
// [3, 4, 5]
// [5]
```

| Cấu hình | Nhóm mở tại vị trí | Kết quả với `1,2,3,4,5` |
| --- | --- | --- |
| `bufferCount(3)` | 1, 4, ... | `[1,2,3]`; `[4,5]` |
| `bufferCount(3, 2)` | 1, 3, 5, ... | `[1,2,3]`; `[3,4,5]`; `[5]` |
| `bufferCount(2, 3)` | 1, 4, ... | `[1,2]`; `[4,5]` |

Ba trường hợp dẫn đến ba mục tiêu khác nhau:

- `startBufferEvery === bufferSize`: các lô liên tiếp, thích hợp gửi hoặc xử lý theo từng `N` bản ghi.
- `startBufferEvery < bufferSize`: nhóm **chồng lấp**, cùng một giá trị có thể thuộc nhiều nhóm; hữu ích cho cửa sổ trượt phát hiện xu hướng.
- `startBufferEvery > bufferSize`: có **khoảng trống**, một số giá trị không thuộc nhóm nào; chỉ phù hợp khi đây là hành vi được chủ động chọn.

Với `bufferCount(3, 2)`, số `3` nằm trong cả nhóm `[1,2,3]` và `[3,4,5]`. Cần cảnh giác khi dùng nhóm chồng lấp để **gửi dữ liệu**: nếu không có cơ chế khử trùng lặp, cùng một sự kiện có thể được gửi hơn một lần.

### 3.2. Không thể chỉ dùng `bufferCount` để bảo đảm độ trễ tối đa

Một nguồn thưa, chẳng hạn chỉ phát hai sự kiện trong một giờ, sẽ chưa đóng `bufferCount(100)` nếu nguồn chưa hoàn thành. Trong nghiệp vụ cần “gửi khi đủ 100 phần tử **hoặc** sau 5 giây”, phải kết hợp thêm ranh giới thời gian, ví dụ `bufferTime(5_000, undefined, 100)`, hoặc thiết kế tín hiệu flush riêng theo nhu cầu.

## 4. Thu nhóm theo thời gian: `bufferTime`

`bufferTime(bufferTimeSpan)` mở bộ đệm và đóng nó theo một khoảng thời gian, tính bằng mili giây. Khoảng này bắt đầu khi luồng được **subscribe** trong trường hợp dùng cấu hình mặc định.

```ts
import { bufferTime, filter, interval, map, take } from 'rxjs';

const events$ = interval(300).pipe(
  map(index => index + 1),
  take(7)
);

events$.pipe(
  bufferTime(1_000),
  filter(batch => batch.length > 0)
).subscribe({
  next: batch => console.log('Nhóm:', batch),
  complete: () => console.log('Nguồn đã hoàn thành')
});

// Với bộ lập lịch lý tưởng:
// Gần 1 giây: Nhóm [1, 2, 3]
// Gần 2 giây: Nhóm [4, 5, 6]
// Gần 2,1 giây, khi nguồn hoàn thành: Nhóm [7]
```

Trong thực tế, thời điểm timer có thể trễ do event loop hoặc trình duyệt hạn chế timer ở tab nền. Ví dụ trên minh họa thời điểm tương đối, không cam kết chính xác ở từng mili giây.

**Nhóm rỗng:** khi không có phần tử trong một khoảng, `bufferTime` có thể phát `[]`. Nếu downstream chỉ muốn xử lý lô có dữ liệu, sử dụng `filter(batch => batch.length > 0)`. Điều này đặc biệt cần thiết trước `http.post` để tránh gửi request vô ích.

### 4.1. Mở nhiều bộ đệm theo khoảng thời gian riêng

Chữ ký phổ biến:

```ts
bufferTime(bufferTimeSpan, bufferCreationInterval?, maxBufferSize?)
```

- `bufferTimeSpan`: khoảng tối đa một buffer tồn tại.
- `bufferCreationInterval`: nhịp mở buffer mới. Nếu khoảng mở **ngắn hơn** khoảng tồn tại, các buffer có thể chồng lấp và một sự kiện được đưa vào nhiều buffer.
- `maxBufferSize`: buộc một buffer đóng sớm khi nó đã thu đủ số phần tử, ngay cả trước khi hết thời gian.

Ví dụ `bufferTime(3_000, 1_000)` mở một buffer mới khoảng mỗi 1 giây, mỗi buffer tồn tại khoảng 3 giây. Sau khi hệ thống chạy ổn định có thể tồn tại nhiều buffer cùng lúc. Một sự kiện rơi vào khoảng chồng lấp có thể được phát ở nhiều mảng khác nhau.

Khi mục tiêu chỉ là **một lô liên tiếp sau mỗi 5 giây hoặc đủ 100 sự kiện**, không cần chủ động tạo buffer mới chồng lấp; có thể dùng:

```ts
import { bufferTime, filter } from 'rxjs';

const nonEmptyBatches$ = events$.pipe(
  bufferTime(5_000, undefined, 100),
  filter(batch => batch.length > 0)
);
```

Trong ví dụ này, `events$` là một `Observable<T>` được định nghĩa ở nơi sử dụng. Giới hạn số phần tử giúp giới hạn kích thước **mỗi lô**, nhưng không giải quyết hoàn toàn tình huống tốc độ đầu vào cao hơn tốc độ xử lý các lô sau đó.

## 5. Đóng nhóm bằng tín hiệu: `buffer` và `bufferWhen`

Nhịp thời gian cố định không luôn phù hợp. Một giao diện có thể cần “gom thao tác từ lần flush trước đến lúc người dùng nhấn Gửi”; hoặc một kết nối truyền dữ liệu cần đóng nhóm theo sự kiện riêng.

### 5.1. `buffer(closingNotifier$)`

`buffer` thu giá trị nguồn cho đến khi Observable đóng nhóm **phát một giá trị**. Sau mỗi lần đóng, nó lại bắt đầu nhóm tiếp theo. **Giá trị** do notifier phát thường không nằm trong mảng kết quả; đó chỉ là tín hiệu đóng.

```ts
import { Subject, buffer } from 'rxjs';

const actions$ = new Subject<string>();
const flush$ = new Subject<void>();

const subscription = actions$.pipe(
  buffer(flush$)
).subscribe(batch => console.log(batch));

actions$.next('A');
actions$.next('B');
flush$.next();  // ['A', 'B']

actions$.next('C');
flush$.next();  // ['C']

subscription.unsubscribe();
actions$.complete();
flush$.complete();
```

**Tín hiệu phải phát giá trị.** Việc chỉ truyền một Observable nhưng Observable ấy không `next` thì buffer không đóng theo notifier. Nếu nguồn hoàn thành trước, RxJS phát phần buffer còn lại rồi hoàn thành theo quy tắc của nguồn.

### 5.2. `bufferWhen(closingSelector)`

`bufferWhen` gọi hàm `closingSelector` để lấy một Observable kết thúc **nhóm hiện tại**. Khi nhóm đóng, nó mở nhóm tiếp theo và lại gọi selector. Điều này giúp mỗi nhóm có hạn chót riêng:

```ts
import { Observable, bufferWhen, filter, timer } from 'rxjs';

// Nguồn đầu vào của ví dụ này được cung cấp độc lập với ví dụ trước.
declare const incoming$: Observable<string>;

const batches$ = incoming$.pipe(
  bufferWhen(() => timer(2_000)),
  filter(batch => batch.length > 0)
);
```

Khác với một notifier `Subject` chia sẻ, mỗi lần gọi `timer(2_000)` tạo mốc kết thúc mới cho nhóm vừa mở. Tránh trả về một notifier phát/hoàn thành **đồng bộ ngay tức thì** ở mọi lần gọi selector, vì quá trình đóng rồi mở liên tục có thể tạo vòng lặp không mong muốn.

### 5.3. `bufferToggle(openings$, closingSelector)`

`bufferToggle` tách rõ hai sự kiện: **mở nhóm mới** và **đóng nhóm tương ứng**. Nó hữu ích khi muốn thu dữ liệu trong các phiên làm việc, một lượt ghi âm hoặc vài giây sau từng thao tác:

```ts
import { Subject, bufferToggle, timer } from 'rxjs';

interface Metric { value: number }

const metrics$ = new Subject<Metric>();
const startCapture$ = new Subject<void>();

const captures$ = metrics$.pipe(
  bufferToggle(
    startCapture$,
    () => timer(3_000) // Mỗi tín hiệu mở tạo cửa sổ thu trong 3 giây.
  )
);

captures$.subscribe(batch => console.log('Capture', batch));
```

Nếu hai tín hiệu mở đến cách nhau một giây, **hai nhóm có thể cùng hoạt động** trong khoảng tiếp theo và một metric có thể xuất hiện ở cả hai mảng. Trước khi dùng trong hệ thống tính tiền hoặc lưu log chính thức, phải quyết định rõ có cho phép lặp sự kiện giữa các nhóm hay không.

## 6. `window`: nhóm là Observable con có thể xử lý ngay

Trong khi `bufferCount(3)` phát `number[]` sau khi đủ ba số, `windowCount(3)` phát **một luồng con ngay từ lúc nhóm được mở**. Người nhận subscribe vào luồng con để xử lý các giá trị khi chúng tới; lúc đủ ba phần tử, luồng con hoàn thành.

```ts
import { from, map, mergeMap, reduce, windowCount } from 'rxjs';

const sums$ = from([4, 6, 10, 2, 3]).pipe(
  windowCount(3),
  mergeMap((group$, index) =>
    group$.pipe(
      reduce((total, value) => total + value, 0),
      map(total => ({ index, total }))
    )
  )
);

sums$.subscribe(console.log);
// { index: 0, total: 20 }
// { index: 1, total: 5 }
```

`reduce` ở đây **không lưu cả mảng**; mỗi luồng con chỉ giữ tổng cộng dồn, sau đó phát tổng khi nhóm hoàn thành. Với nhóm rất lớn, điều này có thể tiết kiệm bộ nhớ hơn lưu toàn bộ phần tử trong buffer.

### 6.1. Vì sao cần `mergeMap` hoặc subscribe vào mỗi window?

Kiểu của `windowCount` là `Observable<Observable<T>>`. Nếu chỉ viết:

```ts
const nested$ = from([1, 2, 3, 4, 5]).pipe(
  windowCount(2)
);
```

thì subscriber của `nested$` nhận **Observable con**, chưa phải từng số trong nhóm. Để tính tổng, thu mảng hoặc phân tích giá trị, phải **subscribe vào từng inner Observable**:

```ts
import { mergeMap, toArray, windowCount } from 'rxjs';

const collected$ = from([1, 2, 3, 4, 5]).pipe(
  windowCount(2),
  mergeMap(group$ => group$.pipe(toArray()))
);

collected$.subscribe(console.log);
// [1, 2]
// [3, 4]
// [5]
```

`mergeMap` subscribe ngay vào các window đang mở. Trong trường hợp cửa sổ **chồng lấp**, nhiều inner Observable có thể đang hoạt động đồng thời. Kết quả tổng hợp được phát theo **thời điểm từng window hoàn thành**, không nhất thiết theo thời điểm mở; khi cần thứ tự nhóm, hãy gắn chỉ số hoặc mã phiên và xử lý sắp xếp thích hợp.

Không mặc định dùng `concatMap` với mọi cửa sổ: `concatMap` chờ inner trước hoàn thành rồi mới đăng ký inner tiếp theo. Window được chia sẻ như **Subject hot** có thể đã phát giá trị trong thời gian chờ; subscriber đến muộn có thể bỏ lỡ chúng. Dùng `mergeMap` để subscribe các window ngay, hoặc thiết kế lại khi yêu cầu tuần tự và không được bỏ dữ liệu.

### 6.2. Các operator window tương ứng

| Operator | Khi mở/đóng cửa sổ | Đầu ra |
| --- | --- | --- |
| `windowCount(3)` | Đóng mỗi 3 giá trị, mở cửa sổ kế. | `Observable<Observable<T>>` |
| `windowCount(3, 2)` | Mở cửa sổ mỗi 2 giá trị, mỗi cửa sổ thu tối đa 3 giá trị. | Các cửa sổ có thể chồng lấp. |
| `windowTime(2_000)` | Đóng/mở theo khoảng 2 giây. | Cửa sổ xử lý được theo thời gian. |
| `window(boundary$)` | Khi boundary phát, đóng cửa sổ cũ và mở cửa sổ mới. | Các cửa sổ theo tín hiệu. |
| `windowWhen(() => notifier$)` | Tạo notifier đóng cho từng cửa sổ mới. | Ranh giới động theo từng cửa sổ. |
| `windowToggle(openings$, close)` | Mở theo sự kiện, đóng theo notifier cho từng lần mở. | Có thể có nhiều cửa sổ hoạt động cùng lúc. |

Những biến thể có cùng logic chia ranh giới với họ `buffer` tương ứng nhưng cung cấp **quyền xử lý trực tuyến bên trong mỗi nhóm**. `windowTime` có thể mở các cửa sổ trống khi không có dữ liệu; nếu chỉ muốn lưu kết quả có giá trị, có thể lọc nhóm theo số lần nhận được hoặc dùng nhánh xử lý thích hợp.

## 7. So sánh theo yêu cầu nghiệp vụ

| Mục tiêu | Lựa chọn xuất phát | Lý do và điều cần kiểm tra |
| --- | --- | --- |
| Cứ đủ 100 bản ghi thì xử lý một lô. | `bufferCount(100)` | Phát mảng khi đủ số lượng; chú ý lô cuối nếu nguồn không hoàn thành. |
| Mỗi 2 giây cập nhật một danh sách sự kiện gần đây. | `bufferTime(2_000)` | Nhận mảng theo nhịp, có thể lọc nhóm rỗng. |
| Nhấn “Gửi” để chốt các thao tác đã thu. | `buffer(flush$)` | Tín hiệu nghiệp vụ đóng lô; cần xử lý các thao tác còn tồn khi component bị hủy. |
| Theo dõi rolling 5 giá trị sau mỗi 1 giá trị mới. | `bufferCount(5, 1)` | Nhóm chồng lấp; có thể phát một kết quả mới sau mỗi phần tử. |
| Tính tổng/trung bình mỗi 1.000 sự kiện mà không giữ mọi sự kiện. | `windowCount(1_000)` + `reduce` | Xử lý ngay trong từng Observable con, chỉ giữ trạng thái tổng hợp. |
| Phân tích dữ liệu 3 giây sau mỗi lần bấm “Bắt đầu”. | `windowToggle` hoặc `bufferToggle` | Mở cửa sổ theo sự kiện, đóng theo timer riêng; cân nhắc chồng lấp. |
| Gửi log định kỳ nhưng phải giới hạn kích thước mỗi lô. | `bufferTime(5_000, undefined, 100)` | Đóng theo thời gian hoặc đủ số lượng; cần chiến lược retry và giữ dữ liệu khi rời trang. |

**Quy tắc lựa chọn:** Nếu công việc phía sau yêu cầu **trọn lô** trước khi bắt đầu, ưu tiên `buffer`. Nếu cần **xử lý dần** các phần tử của từng nhóm, ưu tiên `window`. Sau đó chọn ranh giới nhóm theo yêu cầu thời gian, kích thước hoặc sự kiện. Không dùng một operator chỉ vì tên nghe giống bài toán: kiểm tra cả kiểu đầu ra và hành vi nhóm cuối.

## 8. Dùng `buffer` trong Angular với Signals

Ví dụ: người dùng bấm nút và giao diện cập nhật **lô thao tác gần nhất mỗi 2 giây**. `Subject` là nguồn sự kiện hot; `bufferTime` gom chúng thành mảng, còn Signal giữ lô mới nhất cho template:

```ts
import { Component, DestroyRef, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject, bufferTime, filter } from 'rxjs';

interface ClickEvent {
  at: number;
  label: string;
}

@Component({
  selector: 'app-click-batches',
  standalone: true,
  template: `
    <button type="button" (click)="recordClick()">Ghi thao tác</button>
    <p>Lô gần nhất: {{ latestCount() }} thao tác</p>
    @for (item of latestBatch(); track $index) {
      <p>{{ item.label }} — {{ item.at }}</p>
    }
  `
})
export class ClickBatchesComponent {
  private readonly destroyRef = inject(DestroyRef);
  private readonly clicks$ = new Subject<ClickEvent>();

  readonly latestBatch = signal<readonly ClickEvent[]>([]);
  readonly latestCount = computed(() => this.latestBatch().length);

  constructor() {
    this.clicks$.pipe(
      bufferTime(2_000),
      filter(batch => batch.length > 0),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(batch => this.latestBatch.set(batch));
  }

  recordClick(): void {
    this.clicks$.next({
      at: Date.now(),
      label: 'Nhấn nút'
    });
  }
}
```

Giải thích vòng đời:

1. Constructor tạo subscription nên `bufferTime` bắt đầu tính chu kỳ từ thời điểm component được khởi tạo.
2. Mỗi click tạo một sự kiện đồng bộ thông qua `Subject.next`; các sự kiện xảy ra trước subscription sẽ không được thu.
3. Khi đủ khoảng 2 giây, buffer phát mảng cho Signal. `computed` suy ra số lượng và Angular cập nhật giao diện.
4. Khi component bị hủy, `takeUntilDestroyed` tự hủy subscription và bộ timer. **Các sự kiện còn nằm trong buffer tại thời điểm hủy sẽ không tự phát thành lô cuối.** Với ứng dụng mà mọi sự kiện phải được lưu, cần thiết kế flush và cơ chế lưu bền vững theo yêu cầu.

Nếu chỉ cần hiển thị Observable trong template, có thể giữ `readonly batches$ = clicks$.pipe(...)` và dùng `AsyncPipe` để quản lý subscription. Nếu chuyển Observable thành Signal bằng `toSignal`, cần nhớ `toSignal` **đăng ký ngay khi được tạo**, không chờ template đọc giá trị. Hãy chọn scope tạo Signal/Observable thống nhất để tránh tạo nhiều bộ buffer lệch nhau.

## 9. Gom sự kiện và gửi HTTP theo lô

Trong ứng dụng thực tế, nguồn sự kiện có thể phát nhanh hơn tốc độ HTTP. Cần xem việc **gom lô** và việc **gửi lô** là hai trách nhiệm khác nhau.

```ts
import { DestroyRef, Injectable, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  EMPTY, Subject, bufferTime, catchError, concatMap,
  filter, tap
} from 'rxjs';

interface ActivityEvent {
  type: 'view' | 'click';
  createdAt: number;
}

@Injectable()
export class ActivityUploadService {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);
  private readonly events$ = new Subject<ActivityEvent>();

  readonly uploadError = signal<string | null>(null);

  constructor() {
    this.events$.pipe(
      // Đóng lô sau 5 giây hoặc khi đã có 50 sự kiện.
      bufferTime(5_000, undefined, 50),
      filter(batch => batch.length > 0),
      // Gửi lô theo thứ tự, không chạy hai request đồng thời.
      concatMap(batch => this.http.post<void>('/api/activity/batch', batch).pipe(
        tap(() => this.uploadError.set(null)),
        catchError(() => {
          this.uploadError.set('Không thể gửi một lô sự kiện');
          return EMPTY; // Ví dụ: bỏ qua lô lỗi và tiếp tục các lô khác.
        })
      )),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe();
  }

  record(type: ActivityEvent['type']): void {
    this.events$.next({ type, createdAt: Date.now() });
  }
}
```

Đoạn ví dụ minh họa cấu trúc luồng và cần cung cấp service trong injection context phù hợp, chẳng hạn `providers` của component. Các điểm cần cân nhắc:

- `bufferTime` giới hạn **thời gian đợi hoặc số phần tử trong một lô**. Nó không bảo đảm lô luôn đủ 50 bản ghi và cũng không bảo đảm server đã nhận dữ liệu.
- `concatMap` giữ **thứ tự gửi lô** bằng cách xếp request vào hàng đợi, nhưng hàng đợi có thể tăng vô hạn nếu sự kiện đến nhanh hơn tốc độ mạng. Với lưu lượng lớn, cần giới hạn/đo backlog, chính sách tải, retry hoặc một cơ chế queue có xác nhận.
- Nếu dùng `mergeMap`, các request có thể chạy song song và hoàn thành sai thứ tự. `switchMap` có thể hủy request lô cũ khi lô mới đến; `exhaustMap` có thể bỏ hoàn toàn lô mới khi request đang chạy. Chỉ chọn các chính sách đó nếu nghiệp vụ cho phép.
- `catchError` nằm **bên trong** `concatMap` giúp một lỗi HTTP không làm chết luồng gom nhóm. Tuy nhiên ví dụ dùng `EMPTY` nên **lô lỗi bị bỏ qua**, không được retry. Đây chưa phải cơ chế gửi log đáng tin cậy.
- Khi subscription bị hủy, bộ đệm chưa flush và request đang chạy có thể bị hủy ở client. Dữ liệu quan trọng cần lưu bền vững, chờ xác nhận và xử lý lúc đóng ứng dụng; `bufferTime` đơn lẻ không cung cấp những bảo đảm này.

Trong NgRx, một Effect có thể nhận các action dạng sự kiện, gom thành lô rồi gửi API. Tuy nhiên, đừng gom bừa mọi action thành một lô: cần xác định action nào cùng phạm vi nghiệp vụ, quyền của người dùng và điều kiện hủy. Reducer/selector chỉ nên tính trạng thái thuần; việc gọi API và lập lịch nằm ở Effect hoặc service chuyên trách. Với dữ liệu NgRx Store đã lưu ở trạng thái hiện hành, đôi khi selector hoặc `computed` là đủ và **không cần buffer**.

## 10. Bộ nhớ, thứ tự và thời điểm hoàn thành

### 10.1. Buffer không phải cơ chế backpressure

`buffer` có thể làm giảm số lần gọi hàm hoặc request bằng cách xử lý nhiều sự kiện trong một lô, nhưng nó vẫn **nhận mọi sự kiện upstream** khi đang mở. Nếu chưa có tín hiệu đóng và nguồn liên tục phát, mảng có thể tăng mãi. Nếu downstream xử lý chậm, các lô đã đóng vẫn có thể xếp hàng trong `concatMap`.

`window` cho phép xử lý dần, ví dụ dùng `reduce` chỉ lưu tổng và bộ đếm của mỗi nhóm, nhưng nếu mở nhiều cửa sổ chồng lấp mà không kiểm soát, hệ thống vẫn giữ nhiều subscription và trạng thái nhóm cùng lúc.

Thực hành cần thiết là đặt **giới hạn kích thước**, **giới hạn thời gian**, chính sách dành cho **nhóm rỗng/nhóm cuối** và quyết định rõ có được **bỏ, lặp, chờ hay retry** sự kiện hay không. Với hệ thống yêu cầu không mất dữ liệu, sử dụng hàng đợi có xác nhận hoặc lưu bền vững, thay vì xem một mảng buffer trong bộ nhớ là đủ.

### 10.2. Nguồn cold/hot ảnh hưởng đến ranh giới nhóm

`bufferCount` và `windowCount` không tự biến mọi nguồn thành hot hoặc tạo một nơi lưu dữ liệu dùng chung. Với nguồn cold như `interval(100)`, mỗi lần subscribe vào `interval(...).pipe(bufferCount(5))` tạo một bộ đếm và nhóm riêng. Với `Subject` hot, các sự kiện có thể phát trước khi ai đó đăng ký và không được lưu lại.

Muốn nhiều component nhận **cùng một kết quả batch** của một pipeline, nên giữ một Observable instance ở service phù hợp rồi dùng cơ chế chia sẻ như `shareReplay({ bufferSize: 1, refCount: true })` khi thật sự cần replay nhóm gần nhất. Lưu ý `bufferSize: 1` trong `shareReplay` là **số thông báo được cache**, không phải `bufferSize` của `bufferCount`; đây là hai khái niệm khác nhau.

### 10.3. Kết thúc tự nhiên khác với hủy đăng ký

- **Nguồn hoàn thành**: các nhóm đang mở được đóng, phần dữ liệu còn lại thường được phát rồi luồng kết quả hoàn thành.
- **Nguồn lỗi**: operator thông thường lan truyền lỗi; không nên giả định dữ liệu đang giữ được lưu hoặc phát như khi hoàn thành.
- **`unsubscribe()`**: giải phóng subscription/timer, không kích hoạt callback `complete` và **không tự ép buffer phát lô cuối**.
- **Notifier phát**: `buffer`/`window` đóng nhóm theo tín hiệu, nguồn chính có thể tiếp tục hoạt động.

Nếu có nghĩa vụ gửi mọi bản ghi, cần kiểm thử riêng tình huống hủy/đóng màn hình và lựa chọn cơ chế flush/ack phù hợp, không chỉ thử luồng hoàn thành bình thường.

## 11. Kiểm thử kết quả nhóm bằng `TestScheduler`

Một lợi ích của toán tử nhóm là ta có thể diễn tả chính xác ranh giới ở mỗi thời điểm. `TestScheduler` giúp kiểm tra timeline và hoàn thành mà không đợi đồng hồ thật.

### 11.1. Kiểm thử `bufferCount` và lô cuối

```ts
import { bufferCount } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('gom mỗi 2 giá trị và phát lô cuối khi nguồn hoàn thành', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('-a-b-c-d-e-|', {
      a: 1, b: 2, c: 3, d: 4, e: 5
    });

    expectObservable(source$.pipe(bufferCount(2))).toBe(
      '---x---y---(z|)',
      { x: [1, 2], y: [3, 4], z: [5] }
    );
  });
});
```

Ở đây `x` xuất hiện ngay khi nhận giá trị thứ hai, `y` khi nhận giá trị thứ tư; `z` là nhóm cuối chỉ có một phần tử và được phát **cùng frame** với `complete`. Cú pháp `(z|)` biểu thị cùng thời điểm phát và hoàn thành.

### 11.2. Kiểm thử `windowCount` theo cùng ranh giới

```ts
import { mergeMap, toArray, windowCount } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('thu từng window rồi phát mảng khi window đóng', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('-a-b-c-d-e-|', {
      a: 1, b: 2, c: 3, d: 4, e: 5
    });

    const groups$ = source$.pipe(
      windowCount(2),
      mergeMap(group$ => group$.pipe(toArray()))
    );

    expectObservable(groups$).toBe(
      '---x---y---(z|)',
      { x: [1, 2], y: [3, 4], z: [5] }
    );
  });
});
```

Hai kiểm thử cho mảng như nhau, nhưng cơ chế khác nhau: `bufferCount` giữ mảng ở operator, còn `windowCount` phát inner Observable và `toArray` thu các giá trị **bên trong** từng window.

### 11.3. Kiểm thử đóng nhóm theo thời gian

```ts
import { bufferTime, filter } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('gom sự kiện theo cửa sổ thời gian 5 ms', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable }) => {
    // a=1 ms, b=3 ms, c=6 ms, d=8 ms; hoàn thành tại 11 ms.
    const source$ = cold('-a-b--c-d--|', {
      a: 'A', b: 'B', c: 'C', d: 'D'
    });

    const grouped$ = source$.pipe(
      bufferTime(5),
      filter(batch => batch.length > 0)
    );

    expectObservable(grouped$).toBe(
      '5ms x 4ms y |',
      { x: ['A', 'B'], y: ['C', 'D'] }
    );
  });
});
```

Trong `TestScheduler.run`, thời gian ảo được biểu diễn bằng các chuỗi như `5ms`. Dấu phát giá trị trong marble cũng chiếm một frame; vì thế sau `x` ở frame 5 dùng `4ms` để đến `y` ở frame 10. Khi nguồn hoàn thành ở frame 11, buffer đang mở là rỗng và đã bị `filter` loại.

Khi kiểm thử tích hợp Angular HTTP, dùng `HttpTestingController` để xác nhận số request, cấu trúc từng lô và cách xử lý request lỗi; đồng thời kiểm thử teardown khi component bị hủy. Với nguồn liên tục, thêm phép thử trường hợp **chưa đủ số lượng và chưa hết thời gian** để chắc chắn chưa phát nhóm quá sớm.

## 12. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Nghĩ `bufferCount(3)` sẽ phát ba lần. | Nhầm giữa **ba giá trị trong một mảng** và **ba lần phát**. | Nhìn kiểu `Observable<T[]>`; log cả `batch.length`. |
| Không thấy dữ liệu dù nguồn vẫn phát. | Buffer chưa đủ số lượng, chưa đến hạn hoặc notifier chưa phát. | Xem lại điều kiện đóng; bổ sung ranh giới thời gian/nút flush khi cần. |
| Một sự kiện xuất hiện trong nhiều lô. | Cấu hình mở buffer/window chồng lấp. | Đọc tham số thứ hai của `bufferCount`/`bufferTime` hoặc dùng nhóm không chồng lấp. |
| Một số giá trị biến mất khỏi các lô. | `startBufferEvery > bufferSize` tạo khoảng trống; hoặc subscription bị hủy trước flush. | Xác nhận chính sách nhóm và vòng đời. |
| Tưởng `windowCount` trực tiếp cho mảng. | Nó cho `Observable<Observable<T>>`. | Subscribe inner bằng `mergeMap`; dùng `toArray` nếu cần mảng. |
| Nhóm window mất dữ liệu khi xử lý tuần tự. | Đăng ký inner quá muộn với `concatMap` hoặc không đăng ký. | Subscribe inner ngay bằng `mergeMap` hoặc thay thiết kế. |
| Request lô bị gửi quá nhiều. | `bufferTime` phát mảng rỗng hoặc nhiều component tạo các pipeline khác nhau. | Lọc mảng rỗng, dùng chung một Observable instance khi đúng nghiệp vụ. |
| Bộ nhớ tăng dù có buffering. | Không có ranh giới đóng hoặc hàng đợi upload lớn. | Đặt giới hạn kích thước/thời gian, theo dõi backlog, đưa vào queue bền vững khi cần. |
| Lô cuối mất khi rời trang. | `unsubscribe` không tự flush. | Thiết kế tín hiệu flush hoặc lưu dữ liệu trước khi component hủy. |
| Luồng ngừng sau một lỗi HTTP. | `catchError` đặt ngoài cả pipeline hoặc lỗi chưa được xử lý. | Đặt xử lý lỗi trong inner request theo chính sách nghiệp vụ. |

## 13. Bài tập tự đối chiếu

### Bài 1 — Dự đoán nhóm chồng lấp

Nguồn `from([1, 2, 3, 4, 5])` đi qua `bufferCount(3, 2)`. Hãy viết tất cả các mảng được phát, giải thích vì sao có phần tử lặp và vì sao nhóm cuối chỉ có một phần tử.

### Bài 2 — Chọn cách đóng nhóm

Một màn hình nhập dữ liệu chỉ có 2–3 thay đổi mỗi phút, nhưng người dùng muốn gửi mỗi lần đủ 100 thay đổi **hoặc** sau tối đa 5 giây. `bufferCount(100)` có đáp ứng yêu cầu không? Hãy chọn operator phù hợp, cho biết vì sao cần loại nhóm rỗng và chuyện gì xảy ra nếu đóng component giữa khoảng chờ.

### Bài 3 — Tính toán theo window

Nguồn phát các số `4, 6, 10, 2, 3`. Hãy chia theo `windowCount(3)` và tính **tổng** mỗi window mà không lưu toàn bộ mảng. Viết pipeline với `mergeMap` và `reduce`, mô tả đầu ra và kiểu của nó.

### Bài 4 — Tính đúng đắn của upload

Ứng dụng gom 50 log vào một lô và gửi bằng `concatMap`. Mạng rất chậm; trong thời gian chờ một request, nguồn vẫn tạo hàng trăm lô. Hãy xác định nguy cơ bộ nhớ. Nếu có yêu cầu **không được mất log** khi rời trang, liệu chỉ dùng `bufferTime`, `takeUntilDestroyed` và `catchError(() => EMPTY)` đã đủ chưa? Nêu cơ chế còn thiếu.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. Ba mảng lần lượt `[1,2,3]`, `[3,4,5]`, `[5]`. Buffer mới mở mỗi 2 giá trị, nhưng mỗi buffer cần 3 giá trị để đóng. Phần tử `3` nằm trong hai buffer đầu, còn buffer bắt đầu tại `5` được phát khi nguồn hoàn thành.
2. `bufferCount(100)` có thể chờ rất lâu khi nguồn thưa. Có thể dùng `bufferTime(5_000, undefined, 100)` để đóng theo thời gian hoặc kích thước, rồi `filter(batch => batch.length > 0)`. Nếu component hủy subscription trước lúc flush, dữ liệu còn giữ trong buffer không tự được gửi; cần xử lý flush hoặc lưu bền vững riêng.
3. `windowCount(3)` mở hai window chứa `[4,6,10]` và `[2,3]`. Dùng `windowCount(3), mergeMap(group$ => group$.pipe(reduce((sum, n) => sum + n, 0)))` sẽ phát `20`, `5`; kiểu cuối là `Observable<number>`.
4. `concatMap` xếp lô chờ xử lý và có thể tạo backlog lớn khi tốc độ đến vượt tốc độ upload. Chưa đủ để bảo đảm không mất log: dữ liệu trong buffer, hàng đợi và request đều có thể mất khi đóng trang hoặc lỗi mạng. Cần queue/lưu bền vững, ack, retry có giới hạn, chiến lược chống gửi trùng và chính sách tiếp tục sau khi khởi động lại.

</details>

## 14. Ghi nhớ khi chọn `buffer` hay `window`

Hãy bắt đầu từ **sản phẩm đầu ra**: cần một **mảng trọn lô** hay một **luồng con xử lý dần**? Sau đó xác định **ranh giới**: số lượng, thời gian, sự kiện đóng, hay cặp tín hiệu mở/đóng. Cuối cùng kiểm tra **nhóm chồng lấp**, **nhóm cuối khi nguồn hoàn thành**, **nhóm chưa đóng khi unsubscribe**, chi phí bộ nhớ và khả năng xử lý chậm của downstream.

Trong Angular, Signals và NgRx giúp giữ và suy ra **trạng thái hiện tại**, còn RxJS `buffer`/`window` tổ chức **các sự kiện theo nhóm** trước khi cập nhật trạng thái hoặc kích hoạt công việc bất đồng bộ. Một thiết kế rõ ràng về kiểu dữ liệu, vòng đời subscription và chính sách gửi lô sẽ dễ quan sát, dễ kiểm thử và tránh bỏ sót hoặc xử lý lặp sự kiện ngoài ý muốn.
