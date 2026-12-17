# Signals trong template và quan hệ với cập nhật view

Trong một màn hình Angular, người dùng chọn khu vực và danh sách tin cho thuê phải thay đổi. Với cách viết imperative, lập trình viên có thể tự giữ biến `visibleItems`, tính lại danh sách, gọi `markForCheck()` và lo rằng component dùng `OnPush` không cập nhật. **Signals** giúp mô hình hóa giá trị thay đổi theo thời gian để Angular biết phần nào đang phụ thuộc vào giá trị ấy. Nhưng cần phân biệt **Signal thay đổi**, **view được đánh dấu cần kiểm tra**, và **DOM đã được cập nhật**: đó không phải ba sự kiện đồng nghĩa.

Bài thuộc chương **Signals** của module **ANGULAR_REACTIVE_PROGRAMMING**. Trong phạm vi module, Signals phục vụ trạng thái đồng bộ và dữ liệu dẫn xuất; RxJS điều phối các luồng sự kiện, HTTP bất đồng bộ, hủy request cũ; NgRx phù hợp khi state cần chia sẻ và quy tắc cập nhật có phạm vi lớn. Bài tập trung vào **cách template đọc Signal, Angular ghi nhận dependency và tác động đến change detection/view**, đồng thời đặt nó đúng vị trí trong kiến trúc reactive của Angular.

Ví dụ dùng Angular hiện đại với standalone component, control flow `@if`/`@for` và cú pháp TypeScript `strict`. Những đoạn code riêng lẻ có thể cần import các kiểu được giới thiệu ở phần trước khi ghép vào ứng dụng; các đoạn quan trọng sẽ nêu đầy đủ giả định.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đọc `WritableSignal<T>` và `Signal<T>` trong template bằng cú pháp gọi hàm `value()`, thay vì xem Signal như một giá trị thường.
2. Mô tả quá trình Angular ghi nhận Signal được đọc trong template, đánh dấu component cần kiểm tra và cập nhật giao diện ở một lần render thích hợp.
3. Giải thích sự khác nhau giữa `signal`, `computed` và `effect` khi xây dựng view model.
4. Dự đoán khi nào `OnPush` vẫn cập nhật khi Signal thay đổi, và khi nào thay đổi object tại chỗ có thể không tạo thông báo.
5. Dùng `@if`, `@for`, `@let` và `computed` để hiển thị dữ liệu dẫn xuất, không giữ các bản sao state thủ công.
6. Phân biệt đọc Signal trong template với chụp một giá trị đồng bộ vào thuộc tính thường.
7. Kết hợp Signals với RxJS `AsyncPipe` hoặc `toSignal` để hiển thị HTTP và giữ chính sách hủy yêu cầu cũ.
8. Viết test chứng minh DOM cập nhật khi Signal được `set()/update()` và không cập nhật sai do mutation hoặc quy tắc equality.

## 2. Signal là một nguồn giá trị có thể theo dõi

Một Signal giữ một giá trị hiện tại. Ta **đọc** giá trị bằng cách gọi Signal như một hàm, chẳng hạn `count()`. Với `WritableSignal`, có thể cập nhật bằng `set(...)` hoặc `update(...)`. Với `computed`, giá trị được suy ra từ các Signal khác và không được `set` trực tiếp.

```ts
import { computed, signal } from '@angular/core';

const count = signal(0); // WritableSignal<number>
const doubled = computed(() => count() * 2); // Signal<number>

console.log(count());   // 0
console.log(doubled()); // 0

count.set(3);
console.log(count());   // 3
console.log(doubled()); // 6

count.update(current => current + 1);
console.log(doubled()); // 8
```

`computed` khai báo mối quan hệ `doubled = count * 2`. Khi `count` thay đổi, lần đọc tiếp theo của `doubled()` sẽ nhận giá trị suy ra phù hợp. Angular quản lý dependency và bộ nhớ đệm của computed; không phải mỗi lần gọi `doubled()` đều chạy lại phép tính nếu các dependency chưa thay đổi.

Phân biệt loại:

| Khái niệm | Đọc | Ghi | Dùng cho |
|---|---|---|---|
| `signal(initialValue)` | `value()` | `value.set(next)`, `value.update(fn)` | Trạng thái nguồn do component/service sở hữu |
| `computed(() => expression)` | `derived()` | Không ghi trực tiếp | Giá trị dẫn xuất cho template |
| `effect(() => ...)` | Đọc Signal trong callback | Không phải nguồn state dẫn xuất | Tác dụng phụ khi dependency thay đổi, có vòng đời |
| Thuộc tính thường `count: number` | `count` | Gán trực tiếp | Dữ liệu không cần cơ chế theo dõi Signal |

**Signal không phải Observable.** Nó không có các thông báo terminal `complete`/`error`, cũng không được đọc bằng `subscribe()` như RxJS Observable. Khi cần điều phối HTTP, timer, hủy nguồn cũ hoặc xử lý nhiều emission, RxJS vẫn là công cụ thích hợp; Signal chủ yếu cung cấp giá trị hiện tại và dependency đồng bộ.

## 3. Đọc Signal trong template đúng cách

Một component đếm đơn giản:

```ts
import { ChangeDetectionStrategy, Component, signal } from '@angular/core';

@Component({
  selector: 'app-counter',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p data-testid="value">Giá trị: {{ count() }}</p>
    <button type="button" (click)="increment()">Tăng</button>
  `,
})
export class CounterComponent {
  readonly count = signal(0);

  increment(): void {
    this.count.update(current => current + 1);
  }
}
```

Điểm khác biệt giữa `{{ count }}` và `{{ count() }}` rất quan trọng. `count` là **đối tượng Signal có thể gọi**, còn `count()` là **giá trị số hiện tại**. Cách viết đúng trong interpolation là `{{ count() }}`. Trong các binding, logic cũng tương tự:

```html
<button [disabled]="count() >= 10">
  Số lần đã chọn: {{ count() }}
</button>
```

Khi Angular đánh giá template và đọc `count()`, Signal được ghi nhận là dependency của view. Lần gọi `increment()` thực hiện `update`; nếu giá trị mới khác theo quy tắc equality của Signal, Angular biết view đã đọc Signal đó cần được kiểm tra lại.

**Không có thao tác `subscribe()` thủ công trong template.** Cơ chế đọc và theo dõi Signal được tích hợp với template của Angular. Mặc dù cú pháp Signal giống hàm, việc đọc `count()` không có nghĩa mỗi lần lại tạo một Observable, Subscription hoặc request HTTP.

### Đọc Signal ngoài template không tự tạo binding

```ts
readonly count = signal(1);
readonly initialCount = this.count(); // Chỉ là snapshot number = 1.
readonly doubleCount = computed(() => this.count() * 2);
```

Sau khi `count.set(2)`, `initialCount` vẫn bằng `1` vì đây chỉ là number đã chụp lúc khởi tạo. `doubleCount()` trả `4` vì computed theo dõi dependency của nó. Nếu template hiển thị `{{ initialCount }}`, biểu thức đó **không tự biến thành một liên kết reactive** chỉ vì giá trị khởi tạo xuất phát từ Signal. Hãy giữ Signal hoặc computed trong view model nếu cần theo dõi cập nhật.

## 4. Từ `set()` đến DOM: chuỗi sự kiện thực tế

Một cách hiểu chính xác hơn “Signal đổi là DOM lập tức đổi”:

```mermaid
flowchart TD
  A[Angular render: template đọc count()] --> B[Angular ghi nhận dependency của view]
  B --> C[Người dùng hoặc mã ứng dụng gọi count.set/update]
  C --> D{Giá trị mới có khác theo equal?}
  D -->|Không| E[Không có thông báo thay đổi mới từ Signal]
  D -->|Có| F[Signal thông báo các consumer phụ thuộc]
  F --> G[Angular đánh dấu view cần được kiểm tra]
  G --> H[Chu kỳ kiểm tra/render thích hợp]
  H --> I[Đánh giá binding và cập nhật phần DOM cần thay đổi]
```

Ở cấp lập trình:

1. **Lần đọc:** template hiện hành gọi `count()` và Angular ghi nhận quan hệ phụ thuộc.
2. **Lần ghi:** code gọi `count.set(next)` hoặc `count.update(fn)`.
3. **Kiểm tra tương đương:** Signal xác định lần ghi có thực sự tạo giá trị mới không. Mặc định dùng quy tắc equality tương đương `Object.is`.
4. **Thông báo thay đổi:** các computed và view đã phụ thuộc vào Signal trở nên cần đánh giá lại.
5. **Kiểm tra view:** Angular lên lịch/chạy change detection theo cơ chế ứng dụng; các binding được đọc lại và DOM được cập nhật khi giá trị hiển thị thay đổi.

**`set()` là thao tác cập nhật giá trị Signal, không phải một lệnh render DOM đồng bộ.** Việc đọc `count()` ngay sau `set(5)` nhận `5`, nhưng một truy vấn DOM chạy ngay trong cùng call stack có thể còn nhìn thấy nội dung của lần render trước. Trong unit test, dùng `fixture.detectChanges()`/`fixture.whenStable()` theo ngữ cảnh để đồng bộ việc cập nhật view.

`OnPush` không vô hiệu hóa Signals. Khi template của một component `OnPush` đọc Signal, Angular theo dõi Signal đó và đánh dấu component để kiểm tra khi nó thay đổi. Chính cơ chế này giúp component có thể cập nhật dù không nhận một `@Input()` tham chiếu mới. Tuy nhiên, view bị detach hoặc bị phá hủy có các quy tắc vòng đời riêng; không suy rằng tất cả DOM ở mọi nơi đều phải lập tức đổi.

## 5. `OnPush`, Default và các nguyên nhân view được kiểm tra

`ChangeDetectionStrategy.OnPush` giúp giới hạn những lần kiểm tra không cần thiết, nhưng nó không đồng nghĩa “chỉ cập nhật khi input object đổi tham chiếu”. Angular còn nhận thông báo từ nhiều nguồn:

| Tình huống | Component `OnPush` có cơ sở để được kiểm tra? | Giải thích |
|---|---|---|
| Template đã đọc `count()`, rồi `count.set(1)` từ giá trị khác | Có | Signal đánh dấu consumer view phụ thuộc |
| Người dùng click nút có Angular event listener trong view | Có | Event được Angular xử lý, là một nguyên nhân kích hoạt kiểm tra |
| Parent truyền input mới theo cơ chế binding | Có | Angular xem xét thay đổi input của component |
| `AsyncPipe` nhận emission mới | Có | Pipe đánh dấu view cho việc cập nhật |
| Sửa trực tiếp thuộc tính object đang giữ trong Signal, không gọi `set`/`update` đúng cách | Không thể dựa vào Signal để thông báo | Không có lần ghi Signal hợp lệ tạo thay đổi để theo dõi |
| Một biến thường bị đổi từ callback ngoài cơ chế thông báo Angular | Không nên mặc định kỳ vọng | Cần Signal, `markForCheck` hoặc tích hợp lịch kiểm tra thích hợp |

Ở chế độ Default, Angular có thể kiểm tra component qua nhiều chu kỳ change detection hơn; Signals vẫn có ích cho việc mô tả dependency, equality và dẫn xuất. Ở `OnPush`, việc đọc Signal trong template đặc biệt quan trọng vì Angular có thể đánh dấu chính view phụ thuộc khi giá trị Signal thay đổi.

Sơ đồ tư duy:

```text
Thay đổi dữ liệu trong code
    |
    +-- Ghi Signal có thay đổi thực sự --> consumer được đánh dấu --> Angular kiểm tra view
    |
    +-- Chỉ sửa object ngoài Signal --> không có thông báo Signal
    |
    +-- Observable phát qua AsyncPipe --> AsyncPipe đánh dấu view
    |
    +-- Event/Input thông thường --> cơ chế kiểm tra theo Angular
```

Không nên dùng `ChangeDetectorRef.detectChanges()` sau **mọi** lần `signal.set()`. Việc làm đó bỏ qua mục đích của reactive binding, có thể tạo render không cần thiết và làm khó xác định thời điểm kiểm tra. `markForCheck()` cũng không phải bước bắt buộc khi view đã đọc Signal và Angular đang theo dõi dependency đó.

### `markForCheck()` và `detectChanges()` không giống nhau

- `markForCheck()` đánh dấu view cần được kiểm tra ở lần change detection thích hợp; bản thân nó không đồng nghĩa DOM đổi ngay lập tức.
- `detectChanges()` chủ động kiểm tra view/cây view liên quan tại thời điểm gọi, thường dành cho trường hợp đặc biệt hoặc test. Tránh gọi tùy tiện trong các hook đang render.
- `signal.set()` thông báo consumer phụ thuộc theo mô hình Signals; nó không thay cho mọi API change detection trong những tích hợp imperative không dùng Signals.

Nếu một nguồn dữ liệu ngoài Angular cập nhật giá trị, lựa chọn rõ ràng là đưa giá trị đó vào Signal hoặc Observable mà template theo dõi, thay vì gọi thủ công nhiều API kiểm tra view ở khắp nơi.

## 6. `computed` là nơi tạo view model dẫn xuất

Giả sử người dùng chọn thành phố và template cần hiển thị danh sách đã lọc, số kết quả, tổng giá. Không cần giữ ba biến mutable rồi tự đồng bộ mỗi khi bộ lọc đổi. `computed` tạo **giá trị dẫn xuất** từ các Signal nguồn.

```ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  signal,
} from '@angular/core';

interface Listing {
  readonly id: string;
  readonly title: string;
  readonly cityId: string;
  readonly pricePerDayVnd: number;
}

@Component({
  selector: 'app-listing-summary',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './listing-summary.component.html',
})
export class ListingSummaryComponent {
  readonly listings = signal<readonly Listing[]>([
    { id: 'L1', title: 'Xe đạp', cityId: 'HCM', pricePerDayVnd: 60_000 },
    { id: 'L2', title: 'Máy ảnh', cityId: 'HN', pricePerDayVnd: 120_000 },
    { id: 'L3', title: 'Ống kính', cityId: 'HCM', pricePerDayVnd: 90_000 },
  ]);
  readonly cityId = signal<string | null>(null);

  readonly visibleListings = computed(() => {
    const city = this.cityId();
    return city === null
      ? this.listings()
      : this.listings().filter(item => item.cityId === city);
  });

  readonly visibleCount = computed(() => this.visibleListings().length);
  readonly totalPriceVnd = computed(() =>
    this.visibleListings().reduce((total, item) => total + item.pricePerDayVnd, 0)
  );

  selectCity(city: string | null): void {
    this.cityId.set(city);
  }
}
```

```html
<!-- listing-summary.component.html -->
<button type="button" (click)="selectCity(null)">Tất cả</button>
<button type="button" (click)="selectCity('HCM')">TP. Hồ Chí Minh</button>
<button type="button" (click)="selectCity('HN')">Hà Nội</button>

<p>Đang xem: {{ visibleCount() }} tin</p>
<p>Tổng giá theo ngày: {{ totalPriceVnd() }} VND</p>

@if (visibleCount() === 0) {
  <p>Không có tin phù hợp.</p>
} @else {
  @for (item of visibleListings(); track item.id) {
    <article>
      <h3>{{ item.title }}</h3>
      <span>{{ item.pricePerDayVnd }} VND/ngày</span>
    </article>
  }
}
```

Khi chọn `HCM`, `cityId` đổi; `visibleListings` phụ thuộc vào `cityId` và `listings` nên kết quả mới gồm `L1`, `L3`; `visibleCount()` bằng `2`, `totalPriceVnd()` bằng `150000`. Angular chỉ cần biết những giá trị nào được đọc để quyết định kiểm tra view, còn `computed` giúp tránh viết logic tính lại thủ công trong `selectCity()`.

Một số điểm cần lưu ý:

- `computed` được tính **lười (lazy)** và có cache; nó tính lại khi dependency thay đổi và khi giá trị được cần đến, không chạy lại phép lọc chỉ vì mỗi lần template gọi `visibleListings()`.
- Dependency được xác định **động** từ những Signal thực sự được đọc trong lần tính, không phải chỉ từ tên xuất hiện trong mã nguồn.
- `computed` nên là hàm dẫn xuất **thuần**: không gọi HTTP, không `subscribe()`, không mutate Signal khác để “đồng bộ trạng thái”.
- Nếu một bộ lọc có chi phí lớn, gom các phép dẫn xuất ở computed/selector phù hợp; không viết cùng phép lọc phức tạp lặp trong nhiều binding template.

## 7. Dependency động khi template có nhánh điều kiện

Angular chỉ có thể theo dõi dependency mà view thực sự đọc trong quá trình đánh giá. Cả `computed` lẫn cách template đọc Signal đều cần được hiểu trong ngữ cảnh **nhánh điều kiện**.

```ts
readonly showDetails = signal(false);
readonly ownerName = signal('An');
readonly summary = computed(() =>
  this.showDetails() ? this.ownerName() : 'Đã ẩn'
);
```

Với `showDetails() === false`, lần tính `summary()` không cần đọc `ownerName()`. Thay đổi `ownerName` lúc này có thể **không làm `summary` mất hiệu lực**, vì nó chưa là dependency trong nhánh đã chạy. Khi `showDetails` thành `true`, `summary` tính lại, đọc `ownerName` và bắt đầu theo dõi nó.

Trong template:

```html
<button (click)="showDetails.update(v => !v)">Ẩn/hiện</button>

@if (showDetails()) {
  <p>Chủ sở hữu: {{ ownerName() }}</p>
}
```

Khi nhánh `@if` không hiển thị, biểu thức `ownerName()` trong nhánh đó không được đánh giá để render. Khi nhánh xuất hiện trở lại, Angular sẽ đọc giá trị mới nhất. Không cần buộc nhánh đã ẩn phải cập nhật DOM trong khi nó không tồn tại.

Đây là lý do **đừng giả định mọi Signal được khai báo trong component đều là dependency của mọi view**. Dependency liên quan đến việc *đọc*, không phải chỉ tồn tại hoặc được import. Việc đọc Signal một lần trong constructor, một callback hoặc một hàm thường không tự biến template thành consumer của Signal đó.

## 8. `@for` và `track`: Signal làm mới dữ liệu, `track` giữ danh tính DOM

Khi Signal chứa danh sách, template thường dùng `@for`:

```html
@for (item of visibleListings(); track item.id) {
  <app-listing-card [listing]="item" />
} @empty {
  <p>Không có tin.</p>
}
```

Hai cơ chế khác nhau đang phối hợp:

1. `visibleListings()` là **đọc Signal/computed**, giúp Angular theo dõi thay đổi của danh sách.
2. `track item.id` cung cấp **khóa ổn định cho từng phần tử**, giúp Angular tái sử dụng view/DOM tương ứng khi thứ tự hoặc danh sách thay đổi.

Không nên nhầm `track` là một toán tử RxJS hoặc phép comparator của Signal. Một danh sách mới có thể khiến computed và template được đánh giá lại, nhưng `track` giúp Angular không phải hủy/tạo lại toàn bộ các node khi chỉ một phần tử thay đổi vị trí. Dùng ID thực sự ổn định và duy nhất cho từng item. Nếu dùng chỉ số index cho danh sách có thể chèn/xóa/đảo thứ tự, component con có state cục bộ có thể bị gắn với sai bản ghi.

Với Angular template hỗ trợ khai báo biến cục bộ, có thể dùng `@let` để đặt tên cho kết quả đã đọc:

```html
@let visible = visibleListings();
<p>Tổng số: {{ visible.length }}</p>
@for (item of visible; track item.id) {
  <p>{{ item.title }}</p>
}
```

`@let` chỉ tạo biến theo phạm vi template. Nó không phải một nguồn state có thể ghi; giá trị biểu thức `visibleListings()` vẫn được Angular theo dõi trong khi đánh giá template. Nếu Angular version của dự án chưa hỗ trợ `@let`, dùng computed rồi gọi trong template như bình thường.

## 9. Không mutate object/array đang giữ trong Signal

Signals mặc định dùng equality tương đương `Object.is`. Với object và array, điều đó phụ thuộc chủ yếu vào **tham chiếu**; sửa nội dung của cùng một array **không tự tạo lần ghi Signal**.

```ts
import { signal } from '@angular/core';

interface Item {
  readonly id: string;
  readonly title: string;
}

const items = signal<readonly Item[]>([{ id: 'A', title: 'Xe đạp' }]);

// Sai: sửa trực tiếp array dưới lớp ép kiểu, bỏ qua API Signal.
// (items() as Item[]).push({ id: 'B', title: 'Máy ảnh' });
// Không có set/update nào thông báo rằng Signal thay đổi.

// Đúng: tạo array mới và cập nhật Signal.
items.update(previous => [
  ...previous,
  { id: 'B', title: 'Máy ảnh' },
]);
```

Ngay cả cách `items.set(items())` sau khi mutate cũng không bảo đảm có thông báo: theo equality tham chiếu mặc định, giá trị cũ và mới vẫn là **cùng array**. Tương tự, một nested object bị sửa tại chỗ rồi truyền lại cùng tham chiếu có thể khiến computed và view giữ dữ liệu dẫn xuất cũ.

Thay đổi bất biến theo cấp cần sửa:

```ts
interface ListingState {
  readonly cityId: string;
  readonly selectedIds: readonly string[];
}

const filters = signal<ListingState>({
  cityId: 'HCM',
  selectedIds: [],
});

filters.update(previous => ({
  ...previous,
  selectedIds: [...previous.selectedIds, 'L1'],
}));
```

Một Signal có `readonly` ở kiểu TypeScript không đồng nghĩa object đã bị đóng băng lúc chạy. Kỷ luật **không mutate tại chỗ** giúp equality, computed và giao diện hoạt động nhất quán, đồng thời tương thích với cách cập nhật bất biến của NgRx.

## 10. Quy tắc bằng nhau ảnh hưởng trực tiếp đến view

`signal` và `computed` có thể được tạo với tùy chọn `equal` để xác định hai giá trị có **tương đương về mặt quan sát** hay không. Nếu comparator coi giá trị mới là bằng giá trị cũ, Signal sẽ không thông báo thay đổi đó cho các consumer phụ thuộc. Điều này giúp giảm cập nhật dư, nhưng cũng có thể **giấu thay đổi nghiệp vụ** khi comparator thiếu trường quan trọng.

```ts
import { signal } from '@angular/core';

type SearchFilter = Readonly<{
  keyword: string;
  cityId: string | null;
}>;

function sameFilter(a: SearchFilter, b: SearchFilter): boolean {
  return a.keyword === b.keyword && a.cityId === b.cityId;
}

const filter = signal<SearchFilter>(
  { keyword: '', cityId: null },
  { equal: sameFilter },
);

filter.set({ keyword: '', cityId: null });
// Tương đương với giá trị trước theo sameFilter:
// không thông báo các consumer rằng state đã đổi.

filter.set({ keyword: 'xe đạp', cityId: null });
// keyword thay đổi: consumer phụ thuộc cần cập nhật.
```

Một vài tình huống cần nhận diện:

| Hai giá trị | So sánh mặc định tương đương `Object.is` | Hệ quả thông thường |
|---|---|---|
| `1` → `1` | Bằng nhau | Không thông báo thay đổi giá trị |
| `0` → `-0` | Khác nhau | Có thể thông báo thay đổi |
| `NaN` → `NaN` | Bằng nhau | Không thông báo thay đổi |
| Cùng một object reference | Bằng nhau | Không biết các thuộc tính nội bộ có bị sửa hay không |
| Hai object riêng có cùng nội dung | Khác nhau | Mặc định thông báo khi `set` object mới |

Với `computed`, kết quả dẫn xuất có thể được so sánh bằng quy tắc riêng trước khi thông báo tiếp cho các consumer. Việc phụ thuộc của Signal vẫn được theo dõi, nhưng không phải mọi lần đầu vào thay đổi đều phải dẫn tới DOM đổi nếu **giá trị thực sự hiển thị** không thay đổi.

**Đừng so sánh quá hẹp.** Ví dụ, một Signal chứa `{ keyword, cityId, sortBy }` mà comparator chỉ so `keyword` sẽ khiến đổi thành phố hoặc kiểu sắp xếp không được các consumer nhìn thấy. Ngược lại, so sánh sâu một danh sách rất lớn trên mọi lần cập nhật có thể tốn nhiều CPU hơn phần render tiết kiệm được. Chọn comparator theo **mọi trường mà view và nghiệp vụ phụ thuộc**, rồi kiểm thử các trường hợp biên.

### Quan hệ với `distinctUntilChanged` của RxJS

`equal` là quy tắc tương đương tại **Signal**; `distinctUntilChanged` lọc các emission của **Observable**. Hai công cụ có mục đích giống nhau về giảm cập nhật lặp nhưng đứng ở vị trí khác:

```ts
const query$ = form.valueChanges.pipe(
  map(value => value.trim()),
  distinctUntilChanged(),
  switchMap(query => api.search(query)),
);
```

Ở snippet này, `form` là `FormControl<string>`, còn `api.search` trả Observable HTTP. Nếu muốn **tránh HTTP trùng**, phải loại truy vấn lặp **trước `switchMap`**. Chỉ đặt equality ở Signal nhận kết quả phía sau không thể hoàn tác HTTP đã gửi.

## 11. Signal input giúp component con theo dõi dữ liệu từ cha

Khi một component con nhận dữ liệu qua API `input()` hoặc `input.required()`, đầu vào được biểu diễn bằng **Signal chỉ đọc đối với component nhận**. Component con có thể đọc trực tiếp trong template hoặc xây dựng computed dựa trên input đó.

```ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  input,
} from '@angular/core';

@Component({
  selector: 'app-listing-card',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <article>
      <h3>{{ listing().title }}</h3>
      <p>{{ priceText() }}</p>
    </article>
  `,
})
export class ListingCardComponent {
  readonly listing = input.required<Listing>();

  readonly priceText = computed(
    () => this.listing().pricePerDayVnd + ' VND/ngày',
  );
}
```

Ở đây `Listing` là interface đã định nghĩa ở mục 6. Một component cha có thể dùng:

```html
@for (item of visibleListings(); track item.id) {
  <app-listing-card [listing]="item" />
}
```

Cha truyền **giá trị `item`**, không phải `Signal<Listing>`, vào binding `[listing]`. Angular ghi giá trị mới vào input của con theo cơ chế binding; component con đọc `listing()` và `priceText()` như các Signal khác. Khi dữ liệu đầu vào thay đổi đúng cách, con `OnPush` được cập nhật mà không cần tự tạo subscription trong component con.

Input Signal về cơ bản là **read-only từ phía component con**: không dùng `this.listing.set(...)` trong con. Nếu con cần yêu cầu cha thay đổi giá trị, có thể phát output event. Với một số tình huống hai chiều như số lượng, Angular còn có API `model()`; dùng nó khi hợp đồng hai chiều thực sự cần thiết, không thay mọi input thành state có thể ghi từ cả hai nơi.

**Bẫy vẫn còn là mutation.** Cha sửa `item.title` trên cùng một object reference mà không tạo cập nhật được Angular nhận biết thì không nên kỳ vọng con `OnPush` tự đổi DOM. Quản lý collection/object bất biến và truyền giá trị mới giúp luồng thay đổi minh bạch.

## 12. `effect` không phải công cụ chính để cập nhật template

`effect` cũng theo dõi Signal được đọc, nhưng mục tiêu của nó là **tác dụng phụ**, ví dụ logging có kiểm soát, đồng bộ một hệ thống bên ngoài hoặc tương tác với thư viện imperative. Nó không nên trở thành vòng lặp tự gán những giá trị dẫn xuất mà `computed` có thể mô tả.

```ts
import { Component, computed, effect, signal } from '@angular/core';

@Component({
  selector: 'app-filter-status',
  standalone: true,
  template: '<p>{{ label() }}</p>',
})
export class FilterStatusComponent {
  readonly cityId = signal<string | null>(null);

  // Dẫn xuất cho view: dùng computed.
  readonly label = computed(() =>
    this.cityId() === null ? 'Tất cả khu vực' : this.cityId()!
  );

  constructor() {
    // Tác dụng phụ minh họa (tránh log dữ liệu nhạy cảm ở production).
    effect(() => {
      console.log('Bộ lọc khu vực:', this.cityId());
    });
  }
}
```

Trong component, `effect` có vòng đời gắn với injection context. Các lần chạy của effect được Angular điều phối trong quá trình đồng bộ/change detection, không nên dựa vào giả định callback sẽ chạy **ngay trong cùng call stack** với `set()` hay luôn sau khi DOM đã cập nhật. Nếu cần thao tác DOM sau render, hãy dùng cơ chế render/lifecycle thích hợp của Angular và kiểm tra tài liệu phiên bản dự án.

Mẫu dễ gây lỗi:

```ts
// Tránh truyền state qua effect khi chỉ là phép tính thuần.
effect(() => {
  this.total.set(this.items().length);
});

// Thay bằng:
readonly total = computed(() => this.items().length);
```

Ở ví dụ rút gọn, `items` là Signal danh sách. Việc gán từ effect có thể tạo thêm vòng đồng bộ, trạng thái trung gian và các tình huống khó dự đoán khi dependency thay đổi. `computed` diễn đạt trực tiếp **total phụ thuộc items**, nên thường đúng hơn cho template.

Đặc biệt không gọi `subscribe()`, `http.get()` hoặc `toSignal()` trong getter/template để thực hiện side effect mỗi khi Angular kiểm tra view. Subscription cần được tạo ở vị trí có vòng đời và chủ đích rõ ràng.

## 13. Hiển thị dữ liệu bất đồng bộ: `AsyncPipe` hoặc `toSignal`

Signals luôn có một giá trị hiện tại để đọc, nhưng HTTP trả kết quả **bất đồng bộ** và có thể thất bại. Có hai cách phổ biến đưa trạng thái HTTP lên template:

1. Giữ `Observable<SearchView>` rồi dùng `AsyncPipe`.
2. Chuyển Observable thành Signal bằng `toSignal` **một lần trong injection context**, rồi đọc `view()`.

Trong cả hai cách, việc hủy request cũ và xử lý lỗi của từng lượt nên nằm trong pipeline RxJS.

### Một facade nhỏ với `switchMap` và lỗi theo trạng thái

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  BehaviorSubject,
  Observable,
  catchError,
  concat,
  distinctUntilChanged,
  map,
  of,
  shareReplay,
  switchMap,
} from 'rxjs';

type SearchView =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly query: string }
  | {
      readonly kind: 'success';
      readonly query: string;
      readonly items: readonly Listing[];
    }
  | {
      readonly kind: 'failure';
      readonly query: string;
      readonly message: string;
    };

@Injectable()
export class ListingSearchFacade {
  private readonly http = inject(HttpClient);
  private readonly querySubject = new BehaviorSubject('');

  readonly state$: Observable<SearchView> = this.querySubject.pipe(
    map(value => value.trim()),
    distinctUntilChanged(),
    switchMap(query => {
      if (query === '') {
        return of<SearchView>({ kind: 'idle' });
      }

      const response$: Observable<SearchView> = this.http
        .get<readonly Listing[]>('/api/listings', {
          params: { q: query },
        })
        .pipe(
          map((items): SearchView => ({
            kind: 'success',
            query,
            items,
          })),
          catchError(() => of<SearchView>({
            kind: 'failure',
            query,
            message: 'Không thể tải tin. Vui lòng thử lại.',
          })),
        );

      return concat(
        of<SearchView>({ kind: 'loading', query }),
        response$,
      );
    }),
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  setQuery(query: string): void {
    this.querySubject.next(query);
  }
}
```

Ở đây `Listing` là interface mục 6. `querySubject` giữ giá trị đầu vào; `distinctUntilChanged` bỏ chuỗi chuẩn hóa lặp liên tiếp. `switchMap` ngắt subscription HTTP cũ khi **query mới có ý nghĩa** xuất hiện; `catchError` đặt **bên trong inner** biến lỗi HTTP thành state `failure` mà không làm dòng query ngừng hoạt động.

`shareReplay` cho các subscriber vào **cùng instance `state$`** nhận trạng thái gần nhất và chia sẻ upstream khi cần. `HttpClient.get<readonly Listing[]>` là khai báo kiểu lúc biên dịch, không tự xác thực JSON runtime; API dữ liệu ngoài thực tế nên được parse/validate tại lớp truy cập dữ liệu.

Đây là ví dụ tối giản **không có debounce** để thể hiện thời điểm hủy request rõ ràng. Nếu đặt `debounceTime` trước `switchMap`, request cũ chỉ bị hủy khi query mới **đi qua debounce**, không phải tức thì lúc người dùng gõ. Nếu UX cần ngắt request ngay nhưng trì hoãn request mới, có thể đặt `timer` trong inner của `switchMap` bên ngoài.

### Component `OnPush` chuyển state sang Signal

```ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-listing-search',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [ListingSearchFacade],
  templateUrl: './listing-search.component.html',
})
export class ListingSearchComponent {
  private readonly facade = inject(ListingSearchFacade);
  private readonly initialState: SearchView = { kind: 'idle' };

  readonly view = toSignal(this.facade.state$, {
    initialValue: this.initialState,
  });

  setQuery(query: string): void {
    this.facade.setQuery(query);
  }
}
```

```html
<!-- listing-search.component.html -->
<input
  #keywordInput
  type="search"
  aria-label="Tìm tin cho thuê"
  (input)="setQuery(keywordInput.value)"
/>

@if (view(); as state) {
  @if (state.kind === 'idle') {
    <p>Nhập từ khóa để bắt đầu.</p>
  } @else if (state.kind === 'loading') {
    <p role="status">Đang tìm: {{ state.query }}</p>
  } @else if (state.kind === 'failure') {
    <p role="alert">{{ state.message }}</p>
  } @else if (state.kind === 'success') {
    @if (state.items.length === 0) {
      <p>Không có tin phù hợp.</p>
    } @else {
      @for (item of state.items; track item.id) {
        <article>{{ item.title }} — {{ item.pricePerDayVnd }} VND/ngày</article>
      }
    }
  }
}
```

`toSignal` subscribe ngay khi được tạo và mặc định dọn subscription theo vòng đời injection context. Nhờ `initialValue`, `view()` có kiểu `SearchView` trước response đầu tiên. Khi `state$` phát `loading`, `success` hoặc `failure`, Signal bên trong bridge thay đổi, template đang đọc `view()` được Angular đánh dấu cần kiểm tra. Không cần gọi `ChangeDetectorRef.detectChanges()` sau mỗi HTTP response.

**Không gọi `toSignal(facade.state$)` trong getter hoặc trong template.** Mỗi lần gọi có thể tạo thêm subscription và thậm chí thiếu injection context. Nếu chỉ muốn hiển thị Observable, `AsyncPipe` đơn giản hơn:

```html
@if (facade.state$ | async; as state) {
  <p>Trạng thái: {{ state.kind }}</p>
}
```

Đoạn `AsyncPipe` trên giả định facade được công khai cho template và `AsyncPipe` có trong `imports` của component. `AsyncPipe` cũng đánh dấu view khi có emission và tự dọn theo vòng đời view. Chọn **một nguồn dữ liệu có chủ đích**, không vừa dùng nhiều bridge độc lập vừa subscribe HTTP riêng cho mỗi vùng giao diện.

## 14. Signal, lịch cập nhật view và ứng dụng không dùng Zone.js

Một thắc mắc thường gặp: “Nếu Angular không dựa vào Zone.js, Signal có cập nhật template được không?”. Signals cung cấp **thông báo thay đổi** trực tiếp khi giá trị bị ghi; Angular có cơ chế lên lịch/kiểm tra view dựa trên thông báo đó. Trong các cấu hình Angular hỗ trợ chạy *zoneless*, việc đọc Signal trong template là một trong những nguồn thông báo quan trọng giúp framework biết cần render.

Tuy nhiên, cần phân biệt:

- **Cơ chế thông báo:** Signal đổi làm consumer view cần được kiểm tra; event listener, `AsyncPipe`, `markForCheck` và cập nhật input cũng là những nguồn thông báo khác.
- **Cơ chế lên lịch:** thời điểm Angular thực hiện kiểm tra phụ thuộc cấu hình ứng dụng, phiên bản framework, render scheduler và các công việc đang chờ.
- **Cơ chế DOM:** chỉ khi view được kiểm tra và binding thay đổi thì DOM mới được cập nhật theo kết quả mới.

Không suy rằng `set()` phải **chỉnh DOM đồng bộ** hoặc một callback ngoài Angular sửa biến thường sẽ tự cập nhật view trong mọi cấu hình. Trong ứng dụng có tích hợp thư viện DOM/JavaScript bên ngoài, hãy nối dữ liệu vào Signal/Observable được Angular theo dõi hoặc sử dụng API đánh dấu view khi thật sự cần.

Nếu component/view đã **detach** qua API change detection hoặc đã bị destroy, việc một Signal trước đó từng được đọc trong template không có nghĩa DOM không còn active cũng phải render. Vòng đời view vẫn là ranh giới kiểm soát cập nhật.

Để kiểm tra kết quả trong test, chủ động dùng `fixture.detectChanges()` hoặc chờ fixture ổn định theo môi trường kiểm thử thay vì đặt `setTimeout` tùy ý và suy đoán thứ tự event loop.

## 15. Kiểm thử DOM cập nhật khi Signal thay đổi

Kiểm thử Signal thuần có thể chỉ cần gọi `set()`, `update()` và đọc `computed()`. Nhưng bài này quan tâm tới **template/view**, nên cần ít nhất một test qua Angular `TestBed`.

### Kiểm tra component `OnPush` đọc Signal

```ts
import { TestBed } from '@angular/core/testing';

describe('CounterComponent', () => {
  it('cập nhật DOM sau khi Signal thay đổi', async () => {
    await TestBed.configureTestingModule({
      imports: [CounterComponent],
    }).compileComponents();

    const fixture = TestBed.createComponent(CounterComponent);
    fixture.detectChanges();

    const text = () =>
      (fixture.nativeElement as HTMLElement)
        .querySelector('[data-testid="value"]')?.textContent;

    expect(text()).toContain('Giá trị: 0');

    fixture.componentInstance.count.set(5);
    expect(fixture.componentInstance.count()).toBe(5);

    // Đồng bộ một lượt kiểm tra view thay vì đoán DOM đã đổi tức thì.
    await fixture.whenStable();
    fixture.detectChanges();

    expect(text()).toContain('Giá trị: 5');
    fixture.destroy();
  });
});
```

Test này không dựa vào việc biến `count` được truyền qua `@Input`. Component dùng `OnPush`, template đọc `count()`, rồi thao tác ghi Signal khiến binding được đánh giá lại. Nếu muốn kiểm thử luồng click, có thể lấy button từ `fixture.nativeElement`, gọi `click()`, đồng bộ fixture và kiểm tra giá trị tăng.

### Kiểm tra computed và lọc danh sách

```ts
describe('ListingSummaryComponent', () => {
  it('cập nhật số tin và DOM khi chọn thành phố', async () => {
    await TestBed.configureTestingModule({
      imports: [ListingSummaryComponent],
    }).compileComponents();

    const fixture = TestBed.createComponent(ListingSummaryComponent);
    fixture.detectChanges();

    expect(fixture.componentInstance.visibleCount()).toBe(3);

    fixture.componentInstance.selectCity('HCM');
    await fixture.whenStable();
    fixture.detectChanges();

    expect(fixture.componentInstance.visibleCount()).toBe(2);
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Đang xem: 2 tin');
    expect(text).toContain('Xe đạp');
    expect(text).not.toContain('Máy ảnh');
    fixture.destroy();
  });
});
```

Test cũng xác nhận `computed` thay đổi theo đầu vào. Khi cần kiểm tra `@for` giữ danh tính DOM, có thể chèn/đổi thứ tự danh sách bằng immutable update, lấy tham chiếu các node trước và sau rồi so sánh; không nên dùng số lần Angular gọi template như đại diện duy nhất cho hiệu năng.

### Kiểm tra cập nhật từ HTTP thông qua `toSignal`

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('ListingSearchComponent', () => {
  it('render success sau khi HTTP trả dữ liệu', async () => {
    await TestBed.configureTestingModule({
      imports: [ListingSearchComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    }).compileComponents();

    const fixture = TestBed.createComponent(ListingSearchComponent);
    const http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();

    const input = (fixture.nativeElement as HTMLElement)
      .querySelector('input') as HTMLInputElement;
    input.value = 'xe đạp';
    input.dispatchEvent(new Event('input', { bubbles: true }));
    fixture.detectChanges();

    const request = http.expectOne(req =>
      req.url === '/api/listings' && req.params.get('q') === 'xe đạp',
    );
    request.flush([{
      id: 'L1',
      title: 'Xe đạp địa hình',
      cityId: 'HCM',
      pricePerDayVnd: 60_000,
    }]);

    await fixture.whenStable();
    fixture.detectChanges();

    expect((fixture.nativeElement as HTMLElement).textContent)
      .toContain('Xe đạp địa hình');

    fixture.destroy();
    http.verify();
  });
});
```

Trong test này, `ListingSearchFacade` được cung cấp bởi component, còn HTTP testing providers đặt ở `TestBed`. Khi API phản hồi, Observable phát `success`, `toSignal` nhận giá trị mới và template được cập nhật sau lượt kiểm tra phù hợp. Đây là test tích hợp quan trọng vì nó kiểm tra cả **sự kiện đầu vào → HTTP → Observable state → Signal → DOM**.

Các test bổ sung nên có: nhập truy vấn A, trước khi A hoàn tất nhập B và xác nhận A bị hủy; HTTP trả lỗi `failure` rồi người dùng nhập C vẫn nhận `success`; xóa input chuyển về `idle`; thay array bất biến khiến `@for` render phần tử mới, còn mutation trực tiếp không được dùng như cơ chế cập nhật.

## 16. Lỗi thường gặp

| Dấu hiệu | Nguyên nhân | Cách sửa |
|---|---|---|
| Template hiển thị đối tượng Signal thay vì giá trị | Viết `{{ count }}` thay vì `{{ count() }}` | Gọi Signal bằng `()` khi đọc |
| `count.set(5)` rồi đọc DOM ngay vẫn thấy giá trị cũ | Signal cập nhật đồng bộ nhưng render không nhất thiết đồng bộ cùng call stack | Chờ/trigger lượt change detection thích hợp; trong test dùng fixture |
| Component `OnPush` không thấy thay đổi object | Mutate object/array cùng reference, không có cập nhật Signal hợp lệ | Dùng `set()/update()` và tạo bản sao bất biến |
| Chọn thành phố nhưng view bị giữ kết quả cũ | Snapshot `initialCount` hoặc phép tính một lần thay vì `computed` | Khai báo computed phụ thuộc Signal |
| Thêm `effect` để gán mọi biến dẫn xuất | Dùng side effect cho việc mà computed giải quyết thuần | Dùng `computed` cho view model |
| Tạo nhiều HTTP khi render | Getter gọi HTTP hoặc `toSignal` mỗi lần | Giữ một Observable/Signal ổn định theo vòng đời |
| Signal equality làm mất thay đổi quan trọng | Comparator bỏ qua trường mà UI phụ thuộc | So sánh đủ các trường cần render |
| Danh sách đảo thứ tự làm component con mất state | `@for` dùng index không phù hợp làm khóa | Dùng `track item.id` ổn định |
| Dùng Signal nhưng request cũ vẫn ghi kết quả | Tạo HTTP nhiều nơi ngoài một pipeline điều phối | Dùng `switchMap` hoặc cơ chế requestId ở tầng ứng dụng |
| HTTP lỗi làm view ngừng nhận dữ liệu mới | `catchError` ở ngoài luồng bậc cao hoặc không xử lý lỗi | Bắt lỗi theo inner, chuyển thành state failure |
| Mong Signal tự hủy HTTP | Signal quản lý giá trị, không thay thế chiến lược hủy request | Dùng RxJS `switchMap`, vòng đời subscription |
| Signal đổi nhưng một view đã detach không render | Vòng đời/chiến lược kiểm tra riêng của view | Kiểm tra trạng thái view, reattach khi đúng nghiệp vụ |
| Callback ngoài Angular sửa biến thường mà UI không đổi | Không có thông báo reactive phù hợp | Cập nhật Signal hoặc đánh dấu view theo cấu hình |

## 17. Bài tập thực hành: trang tìm thiết bị cho thuê

Một trang Angular quản lý danh sách thiết bị cho thuê có ba tin ban đầu:

| ID | Tên | Thành phố | Giá/ngày |
|---|---|---|---:|
| `E-01` | Xe đạp | `HCM` | 60.000 VND |
| `E-02` | Máy ảnh | `HN` | 120.000 VND |
| `E-03` | Ống kính | `HCM` | 90.000 VND |

Người dùng chọn `cityId: string | null`, trong đó `null` nghĩa là tất cả. Khi có dữ liệu từ backend, trang chuyển giữa `idle`, `loading`, `success`, `failure`. Có một component con hiển thị thẻ thiết bị và một nút xóa bộ lọc.

**Yêu cầu:**

1. Tạo `listings = signal<readonly Listing[]>(...)`, `cityId = signal<string | null>(null)` và `visibleListings = computed(...)`. Hiển thị số lượng bằng computed khác.
2. Viết template `@if` cho danh sách rỗng và `@for (item of visibleListings(); track item.id)` cho danh sách còn dữ liệu. Giải thích vai trò của đọc Signal và của `track`.
3. Dự đoán số tin khi chọn lần lượt `null → HCM → HN` và tổng giá/ngày tương ứng. Sau đó thêm tin `E-04` ở `HCM` bằng `listings.update(previous => [...previous, newItem])`.
4. Cố ý thử mutate `listings()` trực tiếp trong một bản thử nghiệm tách biệt; giải thích vì sao không thể dựa vào mutation ấy để kích hoạt Signal tracking. Sửa lại bằng immutable update.
5. Tạo `app-equipment-card` nhận dữ liệu qua `input.required<Listing>()` và hiển thị `listing().title`. Giải thích vì sao component con `OnPush` vẫn cập nhật khi input đổi đúng cách.
6. Viết API service `search(criteria): Observable<readonly Listing[]>` rồi dùng facade điều phối HTTP bằng `switchMap` và `catchError` bên trong. Chọn `AsyncPipe` **hoặc** `toSignal` để đưa state ra template.
7. Thử hai sự kiện: truy vấn A đang tải thì người dùng đổi sang B; sau đó request B thất bại và người dùng tìm C. Mô tả trạng thái và subscription mà UI phải nhìn thấy.
8. Viết test Angular `TestBed` cho `OnPush`: render lần đầu, gọi `cityId.set('HCM')`, đồng bộ fixture và xác nhận DOM còn hai tin. Thêm test HTTP trả kết quả rồi DOM chuyển `loading → success`.

**Gợi ý tự đối chiếu:** Ở `null` có 3 tin, tổng `270000` VND/ngày; ở `HCM` có `E-01` và `E-03`, tổng `150000`; ở `HN` có `E-02`, tổng `120000`. Thêm `E-04` tại HCM bằng immutable update làm computed của danh sách HCM nhận một snapshot mới khi được đọc. `@for` dùng ID giúp duy trì danh tính view; `switchMap` giải quyết subscription HTTP cũ; `catchError` theo từng request giữ luồng tìm kiếm sống; Signal hoặc `AsyncPipe` chỉ là cách trình bày state đã được điều phối.

## 18. Ghi nhớ

**Template đọc Signal bằng `value()` và Angular theo dõi dependency của view.** Khi một Signal thay đổi theo quy tắc equality, Angular biết những consumer view phụ thuộc cần được kiểm tra; điều này áp dụng cả cho component `OnPush`. Nhưng **giá trị Signal thay đổi không đồng nghĩa DOM được cập nhật đồng bộ ngay trong cùng dòng lệnh**. Hãy phân biệt thao tác ghi state, thông báo dependency, thời điểm change detection và kết quả DOM.

Sử dụng `computed` để mô tả dữ liệu dẫn xuất, `set()/update()` với cập nhật bất biến để giữ thông báo thay đổi rõ ràng, `@if` để biểu diễn nhánh UI và `@for` với khóa ổn định để giữ danh tính danh sách. Dùng `effect` cho tác dụng phụ cần thiết, không dùng nó thay computed. Với dữ liệu bất đồng bộ, RxJS quản lý HTTP, lỗi và hủy nguồn cũ; `AsyncPipe` hoặc `toSignal` kết nối state đã điều phối với template. Kiểm thử cả **giá trị Signal, chuyển pha trạng thái và DOM sau render** để biết giao diện thật sự cập nhật đúng.
