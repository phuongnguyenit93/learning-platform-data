# Quan sát cặp giá trị liên tiếp bằng pairwise

Trong một ứng dụng Angular, nhiều quyết định không chỉ phụ thuộc vào **giá trị hiện tại** mà còn phụ thuộc vào **giá trị ngay trước đó**. Ví dụ: từ khóa tìm kiếm vừa đổi từ gì sang gì, số lượng sản phẩm tăng hay giảm, trạng thái tải chuyển từ `loading` sang `success` hay người dùng vừa bật một tùy chọn. RxJS cung cấp toán tử `pairwise()` để quan sát chính xác những chuyển đổi kiểu này.

Bài thuộc chương **Biến đổi và lọc** của module **ANGULAR_REACTIVE_PROGRAMMING**. Phạm vi module là tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx; kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm ở đây là dùng `pairwise` để đọc cặp giá trị liên tiếp **trên cùng một chuỗi thông báo**, phân biệt giữa theo dõi chuyển đổi và xử lý side effect, rồi áp dụng đúng trong Angular.

Sau bài học, bạn có thể:

1. Dự đoán các cặp `[previous, current]` mà `pairwise()` tạo ra.
2. Giải thích vì sao giá trị đầu tiên chưa tạo ra kết quả và cách thêm mốc ban đầu bằng `startWith`.
3. Nhận diện sự khác biệt khi đặt `pairwise` trước hoặc sau `filter`, `map`, `distinctUntilChanged`.
4. Theo dõi thay đổi form, chuyển trạng thái UI và luồng sự kiện trong Angular.
5. Viết kiểm thử để xác nhận cặp giá trị, thời điểm phát và hành vi khi nguồn hoàn thành, lỗi hoặc bị hủy.

## 1. `pairwise` làm gì?

`pairwise()` là toán tử biến đổi của RxJS. Nó quan sát các giá trị `next` liên tiếp từ **Observable đầu vào**, giữ lại giá trị vừa nhận trước đó, rồi phát ra một mảng có đúng hai phần tử:

```ts
[previous, current]
```

Cách dùng cơ bản:

```ts
import { of, pairwise } from 'rxjs';

of(10, 12, 9, 15).pipe(
  pairwise(),
).subscribe(([previous, current]) => {
  console.log({ previous, current, delta: current - previous });
});
```

Đầu ra:

```text
{ previous: 10, current: 12, delta: 2 }
{ previous: 12, current: 9,  delta: -3 }
{ previous: 9,  current: 15, delta: 6 }
```

Bảng tương ứng:

| Lần phát từ nguồn | Giá trị mới | Giá trị trước đó đã có? | Kết quả từ `pairwise` |
| --- | --- | --- | --- |
| 1 | `10` | Chưa | Không phát |
| 2 | `12` | `10` | `[10, 12]` |
| 3 | `9` | `12` | `[12, 9]` |
| 4 | `15` | `9` | `[9, 15]` |

Mỗi giá trị mới sau giá trị đầu tiên tạo đúng **một cặp với giá trị liền trước**. Vì thế, với nguồn đã phát đủ `n` giá trị rồi hoàn thành bình thường, `pairwise` phát `max(n - 1, 0)` cặp. Đây không phải toán tử gom hai giá trị thành các nhóm không chồng lấp: giá trị `12` xuất hiện trong cả `[10, 12]` lẫn `[12, 9]`.

```mermaid
flowchart LR
    A["Nguồn: 10 → 12 → 9 → 15"] --> B["pairwise()"]
    B --> C["[10,12] → [12,9] → [9,15]"]
```

**Điều cốt lõi:** “liên tiếp” nghĩa là liên tiếp **trong các thông báo đến toán tử**, không nhất thiết là mọi thay đổi vật lý từng xảy ra trong ứng dụng. Các toán tử lọc, debounce, đồng bộ hóa Signal hoặc nguồn sự kiện phía trước có thể đã làm giảm số thông báo.

## 2. Hợp đồng phát giá trị và các trường hợp biên

`pairwise` không tự tạo giá trị đầu tiên, không đo thời gian và không phát một giá trị mặc định. Nó cần **hai thông báo `next`** để phát cặp đầu tiên.

```ts
import { EMPTY, NEVER, of, pairwise, throwError } from 'rxjs';

// Chỉ một giá trị: không có cặp, sau đó complete.
of('A').pipe(pairwise()).subscribe({
  next: pair => console.log('single next:', pair),
  complete: () => console.log('single complete'),
});

// Không có giá trị: chỉ complete.
EMPTY.pipe(pairwise()).subscribe({
  next: pair => console.log('empty next:', pair),
  complete: () => console.log('empty complete'),
});

// Lỗi trước khi có đủ hai next: không có cặp, chuyển tiếp error.
throwError(() => new Error('Hỏng nguồn')).pipe(
  pairwise(),
).subscribe({
  next: pair => console.log('error next:', pair),
  error: err => console.log('error:', err.message),
});
```

Kết quả:

```text
single complete
empty complete
error: Hỏng nguồn
```

| Nguồn đầu vào | `pairwise` phát gì? | Trạng thái kết thúc |
| --- | --- | --- |
| `of(1, 2, 3)` | `[1,2]`, `[2,3]` | `complete` |
| `of(1)` | Không có cặp | `complete` |
| `EMPTY` | Không có cặp | `complete` |
| `NEVER` | Không có cặp | Không tự kết thúc |
| `throwError(() => err)` | Không có cặp | `error(err)` |
| Một nguồn phát `1` rồi `error(err)` | Không có cặp | `error(err)` |

`pairwise` chuyển tiếp `complete` hoặc `error` của nguồn theo hợp đồng Observable. Khi nguồn bị `unsubscribe`, chuỗi ngừng hoạt động và dọn đăng ký liên quan; **hủy không tự gọi callback `complete`**.

### Không đồng nhất với `bufferCount(2)`

`pairwise` có cửa sổ **trượt một phần tử**. Một toán tử gom cặp không chồng lấp sẽ tạo `[10,12]` rồi `[9,15]`, trong khi `pairwise` còn tạo `[12,9]`. Nếu dùng `bufferCount(2, 1)`, có thể tạo các cửa sổ trượt, nhưng cần xét kỹ việc nó có thể phát một bộ đệm chưa đủ hai phần tử khi nguồn hoàn thành. `pairwise()` nêu trực tiếp mục đích “chỉ cần các cặp đầy đủ, liền kề”.

## 3. Lấy chênh lệch, hướng thay đổi và chuyển trạng thái

Một ứng dụng thực tế thường kết hợp `pairwise()` với `map` hoặc `filter`:

```ts
import { map, of, pairwise } from 'rxjs';

of(120, 125, 121, 121, 140).pipe(
  pairwise(),
  map(([previous, current]) => ({
    previous,
    current,
    difference: current - previous,
    direction:
      current > previous ? 'increase'
      : current < previous ? 'decrease'
      : 'unchanged',
  })),
).subscribe(change => console.log(change));
```

Các kết quả lần lượt biểu thị `+5`, `-4`, `0`, `+19`. Khi cần phản ứng với **một loại chuyển đổi** cụ thể, lọc trực tiếp trên cặp:

```ts
import { filter, of, pairwise } from 'rxjs';

of('idle', 'loading', 'success', 'loading', 'error').pipe(
  pairwise(),
  filter(([before, after]) => before === 'loading' && after === 'success'),
).subscribe(() => {
  console.log('Một lần tải đã thành công');
});

// In một lần: Một lần tải đã thành công
```

Ở đây `pairwise` diễn đạt một **sự kiện chuyển trạng thái** cụ thể. Chỉ kiểm tra `after === 'success'` sẽ không nói được nó đến từ trạng thái nào.

Với thao tác thuần tính toán, ưu tiên `map` để tạo dữ liệu chuyển đổi. Nếu cần phát analytics, thông báo hoặc cập nhật một hệ thống bên ngoài, đặt side effect tại điểm tiêu thụ rõ ràng và quản lý vòng đời của subscription. Không đặt lệnh gửi HTTP không kiểm soát trong hàm ánh xạ một giá trị dẫn xuất.

## 4. Giá trị đầu tiên và `startWith`

Vì cặp đầu tiên cần hai `next`, lần phát đầu tiên từ nguồn thường bị giữ lại. Khi nghiệp vụ có **mốc ban đầu hợp lệ**, có thể dùng `startWith(initialValue)` **trước `pairwise`**:

```ts
import { of, pairwise, startWith } from 'rxjs';

of(3, 5, 8).pipe(
  startWith(0),
  pairwise(),
).subscribe(pair => console.log(pair));
```

Kết quả:

```text
[0, 3]
[3, 5]
[5, 8]
```

`startWith(0)` tự phát giá trị `0` vào đầu luồng tại thời điểm đăng ký. Nó **không truy xuất giá trị trước đó từ lịch sử của hệ thống**; `0` chỉ là mốc mà chính bạn cung cấp. Nếu giá trị đó không có ý nghĩa nghiệp vụ, cặp `[0,3]` có thể gây hiểu lầm.

So sánh thứ tự toán tử:

```ts
import { of, pairwise, startWith } from 'rxjs';

const source$ = of(3, 5);

source$.pipe(
  startWith(0),
  pairwise(),
).subscribe(pair => console.log('A:', pair));
// A: [0, 3]
// A: [3, 5]

source$.pipe(
  pairwise(),
  startWith([0, 0] as [number, number]),
).subscribe(pair => console.log('B:', pair));
// B: [0, 0]
// B: [3, 5]
```

Trong phương án B, `startWith` chạy **sau khi đã tạo cặp**, nên nó chèn một **cặp giả** `[0,0]`, không thể tạo cặp `[0,3]` từ nguồn đầu vào. Khi mục tiêu là so sánh giá trị đầu tiên với mốc gốc, thứ tự đúng là `startWith(initialValue) → pairwise()`.

## 5. Thứ tự với `filter`, `map` và `distinctUntilChanged`

Vị trí `pairwise` trong pipeline quyết định **những giá trị nào được xem là liền nhau**.

### 5.1. `filter` trước hay sau?

```ts
import { filter, of, pairwise } from 'rxjs';

const numbers$ = of(1, 2, 3, 4, 5);

numbers$.pipe(
  filter(value => value % 2 === 0),
  pairwise(),
).subscribe(pair => console.log('A:', pair));
// A: [2, 4]

numbers$.pipe(
  pairwise(),
  filter(([, current]) => current % 2 === 0),
).subscribe(pair => console.log('B:', pair));
// B: [1, 2]
// B: [3, 4]
```

- **A:** lọc lấy `2,4` trước; `pairwise` chỉ thấy hai giá trị đó, nên cặp `[2,4]` là *liền kề trong luồng đã lọc*.
- **B:** tạo các cặp trên nguồn gốc rồi chọn cặp có giá trị hiện tại chẵn; các cặp còn giữ mối quan hệ liền kề ban đầu.

Nếu yêu cầu là “phát hiện thay đổi từ giá trị bất kỳ sang số chẵn”, B phù hợp. Nếu yêu cầu là “so sánh hai sự kiện chẵn liên tiếp”, A phù hợp.

### 5.2. `distinctUntilChanged` trước hay sau?

```ts
import { distinctUntilChanged, of, pairwise } from 'rxjs';

const labels$ = of('A', 'A', 'B', 'B');

labels$.pipe(pairwise()).subscribe(pair => console.log('Gốc:', pair));
// Gốc: ['A', 'A']
// Gốc: ['A', 'B']
// Gốc: ['B', 'B']

labels$.pipe(
  distinctUntilChanged(),
  pairwise(),
).subscribe(pair => console.log('Thay đổi:', pair));
// Thay đổi: ['A', 'B']
```

Đặt `distinctUntilChanged()` **trước** `pairwise()` để chỉ quan sát **những lần giá trị thay đổi** theo quy tắc so sánh của `distinctUntilChanged`. Nếu đặt `distinctUntilChanged()` **sau** `pairwise()` mà không truyền comparator, mỗi cặp là một **mảng mới**, nên phép so sánh theo tham chiếu của operator thường **không loại được** các cặp trùng về nội dung.

Với object, cần nhớ `distinctUntilChanged()` mặc định so sánh **tham chiếu (`===`)**, không tự so sánh sâu. Nếu chỉ quan tâm ID:

```ts
import { distinctUntilChanged, pairwise } from 'rxjs';

interface SelectedCourse {
  readonly id: string;
  readonly title: string;
}

// selectedCourses$ là Observable<SelectedCourse> do ứng dụng cung cấp.
const transitions$ = selectedCourses$.pipe(
  distinctUntilChanged((previous, current) => previous.id === current.id),
  pairwise(),
);
```

Comparator này làm các lần phát cùng `id` không tạo một thay đổi lựa chọn mới, dù object được cấp phát lại.

### 5.3. `map` trước hay sau?

```ts
import { map, of, pairwise } from 'rxjs';

of(
  { id: 1, price: 100 },
  { id: 2, price: 125 },
  { id: 3, price: 120 },
).pipe(
  map(item => item.price),
  pairwise(),
  map(([before, after]) => after - before),
).subscribe(delta => console.log(delta));
// 25
// -5
```

`map` trước `pairwise` chỉ giữ lại thuộc tính cần so sánh, giúp biểu thức đơn giản và tránh giữ tham chiếu đến toàn bộ object nếu không cần thiết. `map` sau `pairwise` tính toán dựa trên **cả hai thời điểm**. Bạn có thể dùng cả hai như ví dụ.

## 6. Dùng `pairwise` với Angular Reactive Forms

Một `FormControl.valueChanges` phát các giá trị mỗi khi control thay đổi và có sự kiện tương ứng. Nó **không mặc định phát giá trị hiện tại chỉ vì bạn vừa đăng ký**. Vì vậy nếu muốn cặp đầu tiên là **giá trị ban đầu → lần nhập đầu**, hãy thêm `startWith(control.value)`.

Ví dụ component theo dõi từ khóa trước/sau. Ứng dụng phải có Reactive Forms và component import `ReactiveFormsModule`:

```ts
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { map, pairwise, startWith } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

interface KeywordChange {
  readonly previous: string;
  readonly current: string;
  readonly changedCharacters: number;
}

@Component({
  selector: 'app-keyword-history',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label for="keyword">Từ khóa</label>
    <input id="keyword" type="text" [formControl]="keyword" />

    @if (lastChange(); as change) {
      <p>Trước: {{ change.previous }}</p>
      <p>Sau: {{ change.current }}</p>
      <p>Chênh lệch độ dài: {{ change.changedCharacters }}</p>
    }
  `,
})
export class KeywordHistoryComponent {
  private readonly destroyRef = inject(DestroyRef);

  readonly keyword = new FormControl('', { nonNullable: true });
  readonly lastChange = signal<KeywordChange | null>(null);

  constructor() {
    this.keyword.valueChanges.pipe(
      startWith(this.keyword.value),
      pairwise(),
      map(([previous, current]) => ({
        previous,
        current,
        changedCharacters: current.length - previous.length,
      })),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(change => this.lastChange.set(change));
  }
}
```

Giả sử giá trị ban đầu là `''`, người dùng lần lượt nhập `'a'`, `'an'` và xóa thành `'a'`; các cặp là `['', 'a']`, `['a', 'an']`, `['an', 'a']`. Biến `lastChange` ở đây ghi nhận **lần chuyển đổi gần nhất** để UI hiển thị; không phải bản sao tính toán thuần của `keyword.value`. Từ **chỉ giá trị hiện tại** của form, ta không thể suy ra chắc chắn người dùng đã nhập gì ngay trước đó.

Trong ví dụ, subscription được tạo một lần trong constructor; `takeUntilDestroyed(this.destroyRef)` tháo đăng ký khi component bị hủy. Điều này đặc biệt quan trọng nếu nguồn sống lâu hoặc được chia sẻ. Không nên tạo subscription mới mỗi lần event `(input)` xảy ra.

**Lưu ý về `startWith`:** `startWith(this.keyword.value)` đánh giá giá trị lúc pipeline được tạo. Nếu cùng một pipeline được lưu rồi nhiều người subscribe ở những thời điểm khác nhau, mốc đầu có thể bị cũ. Khi cần lấy giá trị form **tại mỗi lần subscribe**, tạo pipeline bằng `defer`:

```ts
import { defer, pairwise, startWith } from 'rxjs';

// Mỗi subscribe đọc lại giá trị hiện tại trước khi lắng nghe thay đổi.
const changes$ = defer(() =>
  this.keyword.valueChanges.pipe(
    startWith(this.keyword.value),
    pairwise(),
  ),
);
```

Đoạn sau minh họa bên trong một class có thuộc tính `keyword` như ví dụ component trước. Bạn chỉ cần thêm độ phức tạp này nếu thực sự có nhiều lần đăng ký và cần mốc ban đầu đúng thời điểm.

## 7. Theo dõi thay đổi trạng thái tải mà không lưu thừa state

`pairwise` rất hữu ích khi một thông báo phụ thuộc vào **chuyển trạng thái**, không phải chỉ giá trị hiện tại:

```ts
import { distinctUntilChanged, filter, pairwise } from 'rxjs';

type RequestStatus = 'idle' | 'loading' | 'loaded' | 'error';

// status$ là Observable<RequestStatus> từ state của màn hình.
const completedRequests$ = status$.pipe(
  distinctUntilChanged(),
  pairwise(),
  filter(([before, after]) => before === 'loading' && after === 'loaded'),
);

completedRequests$.subscribe(() => {
  console.log('Vừa tải xong dữ liệu thành công');
});
```

Với chuỗi:

```text
idle → loading → loaded → loading → error → loading → loaded
```

sẽ có **hai** lần `loading → loaded`. Vì `distinctUntilChanged()` loại trạng thái lặp liền kề, chỉ những thay đổi thực chất mới được xét.

Điều này khác với một giá trị dẫn xuất đơn giản như `isLoading = status === 'loading'`: giá trị dẫn xuất trả lời **trạng thái hiện tại**; `pairwise` trả lời **cách trạng thái vừa chuyển từ A sang B**.

Nếu cần số lần tải thành công, có thể đếm những chuyển đổi đã phát bằng `scan`, hoặc lưu một metric theo nghiệp vụ. Đừng dùng `pairwise` để tự động nhân bản toàn bộ state sang một nguồn mutable khác; hãy dùng nó cho những phép so sánh có yêu cầu về lịch sử liền kề.

## 8. `pairwise` với luồng tìm kiếm HTTP: chỉ để quan sát, `switchMap` để hủy

`pairwise()` **không hủy HTTP** và **không xử lý lỗi**. Nó chỉ biến đổi dữ liệu thành cặp. Với tìm kiếm Angular, hủy yêu cầu cũ là trách nhiệm của toán tử ánh xạ luồng như `switchMap` cùng việc quản lý vòng đời subscription.

Ví dụ đoạn xử lý từ khóa:

```ts
import {
  catchError, distinctUntilChanged, map, of,
  pairwise, startWith, switchMap, tap,
} from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

// Bên trong component có các trường:
// searchControl = new FormControl('', { nonNullable: true });
// api.search(query): Observable<readonly Course[]>
// destroyRef = inject(DestroyRef)
// results = signal<readonly Course[]>([])

this.searchControl.valueChanges.pipe(
  map(query => query.trim()),
  distinctUntilChanged(),
  startWith(this.searchControl.value.trim()),
  pairwise(),
  tap(([previous, current]) => {
    console.log(`Từ khóa đổi: "${previous}" → "${current}"`);
  }),
  map(([, current]) => current),
  switchMap(query =>
    query
      ? this.api.search(query).pipe(
          catchError(() => of([] as readonly Course[])),
        )
      : of([] as readonly Course[]),
  ),
  takeUntilDestroyed(this.destroyRef),
).subscribe(courses => this.results.set(courses));
```

`Course` là interface do ứng dụng định nghĩa, `api.search(query)` là Observable HTTP của service. Đoạn mã minh họa vị trí các operator, giả sử caller đã cấu hình `provideHttpClient()` và chỉ tạo một subscription trong vòng đời màn hình.

Diễn biến:

1. `valueChanges` cung cấp từ khóa; `map` chuẩn hóa, `distinctUntilChanged` bỏ các lần phát giống nhau sau chuẩn hóa.
2. `startWith` đặt mốc ban đầu để lần nhập đầu tạo được cặp.
3. `pairwise` phát `[previous, current]`, dùng để log/analytics.
4. `map(([, current]) => current)` trả về từ khóa mới phục vụ tìm kiếm.
5. `switchMap` hủy nhánh request trước khi có từ khóa mới; `catchError` nằm **trong request con** để một lỗi HTTP không chấm dứt luồng nhập.
6. `takeUntilDestroyed` gắn subscription với vòng đời component.

**Điểm cần lưu ý về lần đầu:** `pairwise` không tự phát kết quả chỉ từ giá trị `startWith`. Nếu trang cần thực hiện **tìm kiếm ngay khi khởi tạo**, đoạn pipeline trên sẽ chưa gửi request cho giá trị ban đầu; nó chỉ bắt đầu tìm khi có thay đổi tiếp theo. Khi cần cả “tìm kiếm ngay lúc mở trang” và “ghi nhận cặp thay đổi”, nên tách **luồng thực hiện search** khỏi **luồng quan sát chuyển đổi**, hoặc có logic phát kết quả khởi tạo riêng. Không giả lập một thay đổi bằng cách tùy tiện chèn `startWith` hai lần.

Một mẫu rõ ràng hơn trong ứng dụng phức tạp là đặt `pairwise` ở **nhánh audit riêng**, còn nhánh search dùng toàn bộ truy vấn, bao gồm truy vấn đầu. Dù chọn cách nào, đừng vô tình để `pairwise` làm mất sự kiện đầu tiên nếu sự kiện đó phải kích hoạt hành động.

## 9. Kết nối Signals và NgRx: phân biệt “giá trị đã lưu” với “giá trị được phát”

### 9.1. Khi nguồn là Angular Signal

`toObservable(signal)` trong `@angular/core/rxjs-interop` cho phép dùng Signal như một nguồn RxJS:

```ts
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed, toObservable } from '@angular/core/rxjs-interop';
import { distinctUntilChanged, pairwise } from 'rxjs';

@Component({
  selector: 'app-quantity-tracker',
  standalone: true,
  template: `
    <button (click)="increase()">Tăng</button>
    <p>Số lượng: {{ quantity() }}</p>
  `,
})
export class QuantityTrackerComponent {
  private readonly destroyRef = inject(DestroyRef);

  readonly quantity = signal(0);

  constructor() {
    toObservable(this.quantity).pipe(
      distinctUntilChanged(),
      pairwise(),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(([before, after]) => {
      console.log(`Số lượng: ${before} → ${after}`);
    });
  }

  increase(): void {
    this.quantity.update(value => value + 1);
  }
}
```

**Giới hạn quan trọng:** `toObservable` dựa trên cơ chế ổn định và thông báo của Signal. Nếu nhiều lần `.set()`/`.update()` diễn ra đồng bộ trước khi Angular phát giá trị quan sát được, một số trạng thái trung gian có thể **không phát thành từng `next` riêng biệt**. `pairwise` vì vậy theo dõi các giá trị **thực sự được Observable phát**, không bảo đảm ghi lại mọi lệnh `.set()`.

Nếu cần lịch sử **mọi hành động**, hãy theo dõi trực tiếp luồng sự kiện/action tại thời điểm chúng xảy ra; Signal hiện tại phù hợp để biểu diễn trạng thái mới nhất.

### 9.2. Khi nguồn là NgRx Store

Với NgRx, selector cung cấp Observable trạng thái được chọn:

```ts
import { distinctUntilChanged, filter, pairwise } from 'rxjs';

// Bên trong component/service có Store và selector của feature.
const successfulTransitions$ = this.store.select(selectLoadStatus).pipe(
  distinctUntilChanged(),
  pairwise(),
  filter(([before, after]) => before === 'loading' && after === 'loaded'),
);
```

Selector được dùng để đọc state; `pairwise` trên selector nhìn thấy **những lần selector phát**, không nhất thiết là mọi action đã dispatch. Nếu nhiều action không làm thay đổi giá trị được chọn, sẽ không có cặp mới cho chúng. Muốn quan sát chính xác **chuỗi action**, dùng luồng action thích hợp trong Effect, kết hợp reducer/selector cho giá trị dẫn xuất thuần.

### 9.3. Khi giá trị nguồn là object có thể thay đổi

`pairwise` giữ **tham chiếu** đến giá trị trước đó; nó không sao chép sâu object. Nếu cùng một object bị sửa trực tiếp rồi phát lại, cả `previous` và `current` có thể cùng trỏ đến object đã bị thay đổi:

```ts
import { Subject, map, pairwise } from 'rxjs';

const state$ = new Subject<{ count: number }>();
const mutable = { count: 1 };

state$.pipe(pairwise()).subscribe(([before, after]) => {
  console.log('before:', before.count, 'after:', after.count);
});

state$.next(mutable);
mutable.count = 2;
state$.next(mutable);

// before: 2 after: 2 (cùng một object bị sửa!)
```

Để quan sát biến đổi chính xác, dùng state bất biến hoặc snapshot thuộc tính cần theo dõi **trước `pairwise`**:

```ts
state$.pipe(
  map(state => state.count),
  pairwise(),
).subscribe(([before, after]) => {
  console.log('before:', before, 'after:', after);
});
```

Khi nguồn thực sự phát snapshot số ở các thời điểm riêng, kết quả sẽ phản ánh các giá trị tại lúc phát. Đây cũng là lý do reducer NgRx nên trả state mới, không sửa trực tiếp state hiện tại.

## 10. Phạm vi đăng ký và các vấn đề vòng đời

Mỗi subscription tạo bằng `source$.pipe(pairwise()).subscribe(...)` có **bộ nhớ “previous” riêng**. Chẳng hạn với một `Subject` phát sự kiện đang hoạt động, subscriber A đến trước subscriber B:

```ts
import { Subject, pairwise } from 'rxjs';

const source$ = new Subject<number>();

const a = source$.pipe(pairwise()).subscribe(pair => console.log('A:', pair));
source$.next(1);
source$.next(2); // A: [1, 2]

const b = source$.pipe(pairwise()).subscribe(pair => console.log('B:', pair));
source$.next(3); // A: [2, 3]; B chưa phát vì mới thấy một giá trị.
source$.next(4); // A: [3, 4]; B: [3, 4]

a.unsubscribe();
b.unsubscribe();
source$.complete();
```

B không nhận được giá trị `1` hoặc `2` trước khi đăng ký, nên cặp đầu tiên của B là `[3,4]`. `pairwise` **không** lưu lịch sử chung cho mọi consumer.

Một pipeline được chia sẻ bằng `share` hoặc `shareReplay` có hành vi phụ thuộc vị trí `pairwise` và cấu hình chia sẻ. Ví dụ `source$.pipe(pairwise(), share())` đặt `pairwise` **trước điểm multicast**, nên các subscriber đồng thời quan sát cùng một chuỗi cặp được tạo ở upstream. Ngược lại, `source$.pipe(share(), pairwise())` đặt bộ nhớ trước/sau riêng cho mỗi subscriber ở downstream. Khi cần dữ liệu lịch sử cho subscriber muộn, phải thiết kế replay có giới hạn; chỉ thêm `pairwise()` không tạo lịch sử dùng chung.

Cũng cần tránh giả định `pairwise` tự làm sạch mọi tài nguyên nguồn: nó chỉ giữ một giá trị trước đó và dọn theo subscription. Một Observable từ timer, DOM event hoặc HTTP vẫn cần được hủy ở vòng đời thích hợp; với Angular nên dùng `AsyncPipe`, `takeUntilDestroyed`, hoặc cơ chế dọn subscription tương ứng.

## 11. Kiểm thử `pairwise` bằng thời gian ảo

`TestScheduler` giúp xác nhận **giá trị, thời điểm phát và thông báo kết thúc** một cách độc lập với timer thật.

```ts
import { pairwise, startWith } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('pairwise', () => {
  it('phát từ giá trị thứ hai và hoàn thành cùng nguồn', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ cold, expectObservable }) => {
      const source$ = cold('-a-b-c-|', {
        a: 1,
        b: 4,
        c: 3,
      });

      expectObservable(source$.pipe(pairwise())).toBe('---x-y-|', {
        x: [1, 4],
        y: [4, 3],
      });
    });
  });

  it('có thể tạo cặp với mốc ban đầu', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ cold, expectObservable }) => {
      const source$ = cold('-a-b-|', { a: 2, b: 5 });

      // startWith(0) phát tại frame 0; a ở frame 1, b ở frame 3.
      expectObservable(source$.pipe(
        startWith(0),
        pairwise(),
      )).toBe('-x-y-|', {
        x: [0, 2],
        y: [2, 5],
      });
    });
  });

  it('không phát cặp khi nguồn chỉ có một next', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ cold, expectObservable }) => {
      const source$ = cold('--a--|', { a: 1 });
      expectObservable(source$.pipe(pairwise())).toBe('-----|');
    });
  });
});
```

Trong marble diagram: `-` là một khoảng thời gian ảo, `a/b/c` là giá trị `next`, `|` là `complete` và `#` là `error`. Trong ví dụ đầu, giá trị `a` ở frame đầu tiên chỉ được ghi nhớ; chỉ khi `b` đến mới phát `x = [1,4]`. Giá trị `c` tạo `y = [4,3]`.

Các ca kiểm thử nên bổ sung:

| Tình huống | Đầu vào / hành động | Kỳ vọng |
| --- | --- | --- |
| Nguồn không có giá trị | `EMPTY` | Không `next`; vẫn `complete` |
| Nguồn lỗi trước giá trị thứ hai | `next(1) → error(e)` | Không có cặp; nhận `error(e)` |
| Có giá trị trùng | `1 → 1 → 2` | Mặc định phát `[1,1]`, `[1,2]` |
| `distinctUntilChanged` trước cặp | `1 → 1 → 2` | Chỉ phát `[1,2]` |
| `filter` trước cặp | `1 → 2 → 3 → 4` lọc số chẵn | Phát `[2,4]` |
| Đăng ký muộn vào Subject | A đã nhận 1,2; B mới subscribe; phát 3,4 | A có `[2,3]`, `[3,4]`; B chỉ có `[3,4]` |
| Hủy vòng đời | Component bị hủy | Không còn subscription phản ứng với event sau khi hủy |

Với HTTP, dùng `HttpTestingController` để xác nhận `switchMap` đã hủy request cũ và dữ liệu cũ không ghi đè state. Không cần gọi API thật để kiểm thử chuỗi giá trị và chuyển trạng thái.

## 12. Bài tập thực hành: phân tích chuyển đổi số lượng và từ khóa

Một trang quản lý khóa học có:

- `quantity$` phát lần lượt: `3`, `5`, `5`, `2`, `7`.
- `query$` phát lần lượt: `''`, `'a'`, `'an'`, `'a'` và người dùng có thể rời trang bất kỳ lúc nào.
- `loadStatus$` phát: `idle`, `loading`, `loaded`, `loading`, `error`, `loading`, `loaded`.

**Yêu cầu:**

1. Liệt kê mọi cặp mà `quantity$.pipe(pairwise())` phát ra. Tính chênh lệch cho từng cặp.
2. Áp dụng `distinctUntilChanged()` trước `pairwise()`. Kết quả thay đổi ra sao?
3. Viết pipeline chỉ phát những lần `quantity` **giảm**, dưới dạng object `{ before, after, delta }`.
4. Với `query$`, giải thích hai cách xử lý lần nhập đầu: không có mốc, và dùng `startWith('')`. Khi nào không nên thêm mốc giả?
5. Với `loadStatus$`, viết pipeline nhận diện đúng chuyển đổi `loading → loaded`, sau đó nêu số lần phát.
6. Trong Angular, nếu có `FormControl.valueChanges`, bạn đăng ký/hủy thế nào để không tích lũy subscription sau mỗi lần nhập?
7. Nếu `quantity$` phát cùng tham chiếu object được sửa trực tiếp, `pairwise` có thể quan sát sai giá trị cũ vì sao? Đề xuất cách khắc phục.
8. Viết một kiểm thử TestScheduler cho `quantity$` để xác nhận thời điểm và thứ tự các cặp.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Các cặp: `[3,5]` (+2), `[5,5]` (0), `[5,2]` (-3), `[2,7]` (+5).
2. Nguồn sau `distinctUntilChanged`: `3,5,2,7`; cặp `[3,5]`, `[5,2]`, `[2,7]`.
3. Ví dụ:

   ```ts
   quantity$.pipe(
     pairwise(),
     filter(([before, after]) => after < before),
     map(([before, after]) => ({ before, after, delta: after - before })),
   );
   ```

4. Với `query$` đã phát `''` đầu tiên, không có `startWith` thì cặp đầu là `['', 'a']`. Nếu thêm `startWith('')` **cho chính nguồn đó**, cặp đầu sẽ là `['', '']` rồi mới đến `['', 'a']`. Chỉ cần thêm mốc `''` khi nguồn chưa tự phát giá trị ban đầu (ví dụ `valueChanges` bắt đầu bằng lần nhập `'a'`) và mốc đó phản ánh đúng trạng thái thực tế.
5. `loadStatus$.pipe(pairwise(), filter(([a,b]) => a === 'loading' && b === 'loaded'))` phát **hai** lần.
6. Tạo subscription một lần trong constructor hoặc dùng template `AsyncPipe`; khi tự subscribe, gắn với `takeUntilDestroyed(this.destroyRef)`.
7. `pairwise` giữ tham chiếu cũ, object bị mutate làm “previous” cũng thay đổi. Dùng state bất biến hoặc `map(state => state.quantity)` trước `pairwise`.
8. Dùng nguồn marble với 5 giá trị và kỳ vọng đúng 4 cặp, xuất hiện ở các frame của giá trị thứ hai đến thứ năm.

</details>

## Ghi nhớ

`pairwise()` biến các thông báo liên tiếp của một Observable thành `[previous, current]`. Nó **không phát từ giá trị đầu tiên**, không tự cung cấp trạng thái gốc, không hủy HTTP và không lưu lịch sử cho subscriber chưa đăng ký. Vị trí của `filter`, `distinctUntilChanged`, `map` và `startWith` quyết định cặp nào được tạo. Trong Angular, hãy dùng toán tử này khi cần quan sát **một chuyển đổi thực sự**, gắn subscription với vòng đời component và kiểm thử chính xác những thông báo mà nguồn phát.
