# Tổ chức state biểu mẫu, tab, bộ lọc và vùng chọn

Một bảng sản phẩm Angular có ô tìm kiếm, bộ lọc danh mục, các chế độ xem dạng tab và checkbox chọn nhiều dòng. Khi người dùng gõ từ khóa, đổi tab hoặc chọn một dòng, giao diện phải cập nhật nhất quán. Nếu người dùng ẩn một dòng bằng bộ lọc, dòng đã chọn có bị bỏ chọn hay không? Nếu HTTP trả kết quả chậm từ một truy vấn cũ, kết quả đó có được phép ghi đè danh sách đang hiển thị? Và khi rời trang, những state nào cần mất đi, những state nào cần khôi phục?

Đó là các câu hỏi về **quyền sở hữu, phạm vi và quan hệ giữa các state cục bộ**. Chúng không được giải quyết chỉ bằng cách chọn `signal` hay `FormControl`. Mỗi loại state có một nguồn sự thật, cách cập nhật, cách dẫn xuất và chính sách vòng đời khác nhau.

Bài nằm trong chương **Trạng thái cục bộ** của module **ANGULAR_REACTIVE_PROGRAMMING**, tập trung tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy yêu cầu lỗi thời và kiểm thử chuyển đổi trạng thái.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân loại state biểu mẫu, tab, bộ lọc, vùng chọn thành **state nguồn**, **state dẫn xuất** và **event**.
2. Chọn `FormControl`/`FormGroup` cho tương tác biểu mẫu và Signal cho trạng thái UI đồng bộ không cần cấu trúc form.
3. Dùng `computed` để tạo danh sách hiển thị từ dữ liệu, tab, điều kiện lọc và các ID được chọn, không sao chép nhiều bản dữ liệu.
4. Quản lý lựa chọn một hoặc nhiều dòng bằng **ID ổn định** và cập nhật bất biến, kể cả khi lọc hoặc đổi trang.
5. Xác định chính sách giữ/bỏ lựa chọn khi thay bộ lọc, thay tập dữ liệu, đổi workspace hoặc rời view.
6. Dùng `toSignal`/`toObservable` khi cần nối Reactive Forms, Signals và RxJS; nhận biết giới hạn của mỗi phép chuyển.
7. Tổ chức truy vấn từ xa với `switchMap`, state `idle/loading/ready/error` và cleanup theo vòng đời.
8. Quyết định khi nào state nằm trong component, component-scoped facade, query parameters, root service hay NgRx Store.
9. Viết kiểm thử xác nhận tab/filter/selection nhất quán, dữ liệu không bị mutate và request cũ không ghi đè state mới.

## 2. Ba lớp dữ liệu cần tách ngay từ đầu

Trong ví dụ bảng sản phẩm, có thể chia state như sau:

| Lớp | Ví dụ | Ai quyết định thay đổi? | Có cần lưu bản sao riêng không? |
| --- | --- | --- | --- |
| **State nguồn** | Giá trị `FormControl`, tab hiện tại, `selectedIds`, danh sách sản phẩm đã tải | Người dùng hoặc kết quả từ nguồn dữ liệu có thẩm quyền | Có một owner rõ ràng cho từng phần |
| **State dẫn xuất** | Từ khóa đã trim, các dòng đang hiển thị, số dòng đã chọn, trạng thái “không có kết quả” | `computed`/selector thuần từ state nguồn | **Không** cần bản sao có thể ghi độc lập |
| **Event** | Người dùng bấm reset, chọn một dòng, yêu cầu tải lại, xác nhận xóa | Event handler, command/event stream | Không biến mỗi click thành một Signal `lastEvent` nếu phải ghi đủ mọi lần |

Ví dụ: `visibleProducts` nên được **tính từ** `products`, `filters`, `activeTab` và `selectedIds`. Nếu vừa lưu `products`, vừa lưu `filteredProducts` bằng một Writable Signal độc lập, bạn phải nhớ cập nhật cả hai mỗi khi dữ liệu hoặc bộ lọc thay đổi. Đó là nguồn gốc thường gặp của trạng thái lệch nhau.

```mermaid
flowchart TD
    F[Reactive Form: query / category] --> N[Normalized filters]
    T[Signal: activeTab] --> V[computed: visibleProducts]
    N --> V
    D[Signal: products] --> V
    S[Signal: selectedIds] --> V
    S --> C[computed: selectedCount]
    D --> C
    V --> UI[Angular template]
    C --> UI
    E[User events] --> F
    E --> T
    E --> S
```

Cấu trúc trên có **luồng dữ liệu một chiều**: người dùng đổi nguồn, các giá trị dẫn xuất được tính lại, template đọc kết quả. Không dùng `effect` chỉ để sao chép dữ liệu từ một Signal nguồn sang một Signal dẫn xuất khác.

### 2.1. Mỗi state cần một owner

| State | Owner ứng viên | Khi nào nên sống lâu hơn component? |
| --- | --- | --- |
| Text đang gõ, `dirty`/`touched`, validation của form | FormGroup trong component hoặc facade theo host | Khi cần bản nháp được khôi phục |
| Tab/chế độ hiển thị | Signal của component | Khi tab cần được chia sẻ qua URL hoặc mở lại liên kết |
| Bộ lọc local | FormGroup hoặc Signal của view | Khi yêu cầu share link, back/forward hoặc giữ khi quay lại |
| Vùng chọn nhiều dòng | Signal/Set ID của widget | Khi có thao tác hàng loạt qua nhiều trang hoặc qua route |
| Catalog sản phẩm | Service/query cache/NgRx Store nếu dùng chung | Khi nhiều màn hình cần cùng dữ liệu, có TTL/invalidation |
| HTTP loading/error theo truy vấn | View state gắn query key | Khi feature có nhiều consumer cùng chờ một request |

“Local” không nhất thiết là **một biến nằm trong component**; nó nghĩa là state có **phạm vi và vòng đời được giới hạn có chủ đích**. Một component-scoped service cũng là owner state cục bộ hợp lệ.

## 3. Chọn Reactive Forms hay Signal cho biểu mẫu?

Angular Reactive Forms cung cấp `FormControl`, `FormGroup`, validator, `statusChanges`, trạng thái `touched`, `dirty`, `disabled`, cũng như tích hợp input thông qua `ReactiveFormsModule`. Signals cung cấp API đọc đồng bộ, cập nhật state bằng `set`/`update` và dẫn xuất với `computed`.

Không có quy tắc “mọi ô input phải đổi sang Signal”. Nếu ứng dụng đã dùng Reactive Forms, nó thường là **nguồn sự thật phù hợp cho giá trị và validation của form**; Signals có thể đọc một snapshot phục vụ tính toán UI.

| Nhu cầu | Giải pháp thường phù hợp | Vì sao |
| --- | --- | --- |
| Input có validator, touched/dirty, nhóm trường, disabled | `FormControl`/`FormGroup` | Có sẵn lifecycle và metadata biểu mẫu |
| Tab đang mở, drawer mở/đóng | `signal<TabId>`/`signal<boolean>` | State UI nhỏ, đọc đồng bộ |
| Giá trị dẫn xuất từ các trường form | `toSignal(form.valueChanges)` + `computed` hoặc RxJS projection | Không tạo bản sao writable không cần thiết |
| Tác vụ tìm kiếm từ xa theo thay đổi form | `valueChanges` hoặc `toObservable` + RxJS | Có debounce, hủy request cũ, lỗi và loading |
| Sự kiện submit phải xử lý từng lần | `(ngSubmit)` hoặc luồng command | Không suy số lần submit từ một giá trị Signal hiện hành |
| Cần giữ form qua lần destroy component | Owner rộng hơn hoặc persistence có key | FormGroup local biến mất cùng instance |

### 3.1. Khai báo form typed và không nullable

```ts
import { FormControl, FormGroup } from '@angular/forms';

type Category = 'all' | 'hardware' | 'service';

const filtersForm = new FormGroup({
  query: new FormControl('', { nonNullable: true }),
  category: new FormControl<Category>('all', {
    nonNullable: true,
  }),
});
```

Sử dụng `nonNullable: true` giúp giá trị của control không bị thêm `null` theo hợp đồng TypeScript thông thường và làm `reset()` dùng giá trị khởi tạo phù hợp. Nhưng **reset theo nghiệp vụ** vẫn nên chỉ định rõ giá trị cần quay về, nhất là khi có trường phụ thuộc hoặc dữ liệu nạp từ URL.

```ts
filtersForm.reset({
  query: '',
  category: 'all',
});
```

### 3.2. Form value, raw value và disabled control

Với `FormGroup`, `value` có thể không chứa các control đang disabled; kiểu TypeScript thường thể hiện phần giá trị đó bằng `Partial`. `getRawValue()` lấy snapshot gồm cả giá trị của các control disabled.

```ts
filtersForm.controls.category.disable();

console.log(filtersForm.value);
// Có thể chỉ chứa query, tùy trạng thái enabled/disabled.

console.log(filtersForm.getRawValue());
// Chứa cả query và category.
```

Đừng tự động dùng `getRawValue()` cho payload gửi server nếu disabled nghĩa là người dùng **không được phép** chọn hay gửi trường đó. Việc hiển thị input disabled không thay thế xác thực quyền ở backend. Chọn `value` hay `getRawValue()` theo hợp đồng nghiệp vụ.

### 3.3. `valueChanges` là một luồng, không phải state hiện tại tự đủ

`valueChanges` phát khi giá trị được cập nhật theo cơ chế của form. Subscriber mới **không tự nhận giá trị đang có** chỉ vì subscribe; muốn có snapshot đầu, có thể dùng `startWith` hoặc truyền `initialValue` khi chuyển sang Signal.

```ts
import { map, startWith } from 'rxjs';

const filters$ = filtersForm.valueChanges.pipe(
  map(() => filtersForm.getRawValue()),
  startWith(filtersForm.getRawValue()),
);
```

Một điểm dễ sai: `valueChanges` của **control con** có thể phát trước khi giá trị tổng của `FormGroup` được cập nhật trong cùng tiến trình cập nhật; nếu cần snapshot của cả nhóm, thường đọc từ `FormGroup.valueChanges` thay vì ghép các callback từng control rồi đọc parent quá sớm.

## 4. Kết nối Reactive Forms với Signals mà không tạo hai nguồn sự thật

Nếu template hoặc `computed` cần đọc bộ lọc đồng bộ, hãy biến luồng giá trị form thành một **Signal chỉ đọc** bằng `toSignal`.

```ts
import { Component, computed } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormControl, FormGroup } from '@angular/forms';
import { map } from 'rxjs';

@Component({
  selector: 'app-filter-example',
  standalone: true,
  template: '',
})
export class FilterExampleComponent {
  readonly form = new FormGroup({
    query: new FormControl('', { nonNullable: true }),
    category: new FormControl<'all' | 'hardware'>('all', {
      nonNullable: true,
    }),
  });

  // toSignal subscribe ngay trong injection context của component.
  // FormGroup tiếp tục là owner của giá trị form.
  readonly rawFilters = toSignal(
    this.form.valueChanges.pipe(
      map(() => this.form.getRawValue()),
    ),
    { initialValue: this.form.getRawValue() },
  );

  readonly normalizedQuery = computed(() =>
    this.rawFilters().query.trim().toLocaleLowerCase('vi'),
  );
}
```

**Quan hệ quyền sở hữu:**

- `FormGroup` là nơi người dùng nhập và code gọi `setValue`, `patchValue`, `reset`.
- `rawFilters` là **ảnh chụp gần nhất của form dưới dạng Signal**, không phải nơi nên gọi `set` trực tiếp.
- `normalizedQuery` dẫn xuất từ `rawFilters`; không cần writable signal riêng cho từ khóa đã chuẩn hóa.
- `toSignal` subscribe ngay khi được tạo; theo mặc định subscription được dọn theo injection context của component.

Mẫu sai là tạo thêm `signal({query:'',category:'all'})` writable rồi dùng hai `effect` đồng bộ qua lại giữa Signal và FormGroup. Cách đó dễ tạo vòng cập nhật, nhiều emission và quy tắc ưu tiên không rõ khi cả hai cùng đổi.

### 4.1. Thận trọng với `emitEvent: false`

```ts
this.form.patchValue(
  { query: 'angular' },
  { emitEvent: false },
);
```

Lệnh trên cập nhật giá trị trong form nhưng không phát `valueChanges` như thông thường. Một Signal đọc qua `toSignal(form.valueChanges)` vì vậy **có thể chưa biết giá trị mới**. Nếu cần giữ form và Signal projection nhất quán, không tùy tiện tắt emission, hoặc phải có một lệnh cập nhật state được tổ chức chủ động.

`emitEvent: false` hữu ích khi tránh vòng lặp trong một quy trình đồng bộ được thiết kế kỹ, nhưng không nên dùng như một cách tối ưu “cho đỡ chạy”.

### 4.2. Không dùng effect để duy trì bản sao của bộ lọc đã chuẩn hóa

```ts
// Anti-pattern nếu chỉ muốn có giá trị tính toán.
effect(() => {
  this.normalizedQueryState.set(
    this.rawFilters().query.trim().toLowerCase(),
  );
});
```

Nó thêm một Signal nguồn thứ hai và một side effect cập nhật state. Hãy dùng:

```ts
readonly normalizedQuery = computed(() =>
  this.rawFilters().query.trim().toLowerCase(),
);
```

`computed` biểu diễn dependency đúng, không cần thao tác dọn subscription và tránh trạng thái trung gian bị lệch.

## 5. Tab là state điều hướng trong phạm vi nào?

Một tab hoặc chế độ xem có thể chỉ là state UI nhỏ:

```ts
import { signal } from '@angular/core';

type PanelTab = 'all' | 'in-stock' | 'selected';

readonly activeTab = signal<PanelTab>('all');

setTab(tab: PanelTab): void {
  this.activeTab.set(tab);
}
```

Đây là các thành viên minh họa trong một component. Không cần Subject để “phát một event chọn tab” nếu nghiệp vụ chỉ quan tâm **tab nào đang mở hiện tại**. Signal cho phép template đọc ngay `activeTab()`.

### 5.1. Tab và bộ lọc là hai chiều dữ liệu độc lập

Một trường hợp có ý nghĩa:

- Bộ lọc form: `query = 'bàn'`, `category = 'hardware'`.
- Chế độ tab: `selected`.
- Danh sách hiển thị: những sản phẩm vừa khớp filter vừa đang được chọn.

**Không** tự động xóa query mỗi khi chuyển tab nếu sản phẩm yêu cầu bộ lọc được giữ. Nhưng nếu thiết kế UX quy định mỗi tab có filter riêng thì cần model rõ, chẳng hạn `filtersByTab` keyed theo tab.

```ts
type TabFilterState = Readonly<{
  query: string;
  category: 'all' | 'hardware' | 'service';
}>;

type FiltersByTab = Readonly<Record<PanelTab, TabFilterState>>;
```

Không cần triển khai cấu trúc phức tạp này nếu ba tab dùng chung một bộ lọc. Mỗi bản sao state tạo thêm quy tắc reset, lưu và đồng bộ cần kiểm thử.

### 5.2. Tab thật và nút chuyển chế độ không hoàn toàn giống nhau

Về accessibility, nếu UI được trình bày như **ARIA tabs** có `tablist`/`tab`/`tabpanel`, cần triển khai đúng focus management và điều hướng bằng phím mũi tên theo pattern tabs. Nếu chỉ là các **nút lọc chế độ**, dùng button thông thường với `aria-pressed` có thể đơn giản và đúng ngữ nghĩa hơn.

Ví dụ:

```html
<nav aria-label="Chế độ xem sản phẩm">
  <button
    type="button"
    [attr.aria-pressed]="activeTab() === 'all'"
    (click)="setTab('all')"
  >Tất cả</button>
  <button
    type="button"
    [attr.aria-pressed]="activeTab() === 'selected'"
    (click)="setTab('selected')"
  >Đã chọn</button>
</nav>
```

Đây là **nút chuyển chế độ**, không tự nhận là đầy đủ ARIA tabs. Khi thiết kế yêu cầu bộ tab chuẩn với panel và thao tác bàn phím, cần bổ sung focus/keyboard behavior tương ứng hoặc dùng thành phần truy cập được hỗ trợ bởi thư viện UI.

### 5.3. Khi đổi tab làm hủy một vùng con

Nếu template dùng `@switch (activeTab())` để tạo **những component con khác nhau**, Angular có thể destroy view con cũ khi nhánh thay đổi. Khi đó state **bên trong component con bị hủy** sẽ mất; nhưng state đặt ở host cha vẫn tồn tại.

| Đặt state ở đâu? | Khi chuyển tab tạo/destroy view con |
| --- | --- |
| Host component chứa tab | Giữ nguyên nếu host còn tồn tại |
| Component con riêng của từng tab | Có thể reset khi view con được tạo lại |
| Component-scoped facade provide ở host | Các view con đủ điều kiện dùng chung một instance |
| Root Store/service | Không tự reset chỉ vì đổi tab hoặc đóng host |

Muốn giữ bản nháp của một tab khi người dùng chuyển sang tab khác, đừng đặt bản nháp chỉ trong một child thường xuyên bị destroy mà không có cơ chế giữ state.

## 6. Bộ lọc: lưu điều kiện, dẫn xuất kết quả

Một bộ lọc local thường gồm:

- `query`: từ khóa người dùng nhập;
- `category`: danh mục;
- `inStockOnly`: có chỉ hiển thị hàng còn không;
- `sort`: thứ tự sắp xếp.

Tất cả là **giá trị điều kiện**, không phải bản sao của danh sách đã lọc.

```ts
type FilterState = Readonly<{
  query: string;
  category: 'all' | 'hardware' | 'service';
  inStockOnly: boolean;
}>;

function matchesProduct(
  product: Product,
  filter: FilterState,
): boolean {
  const query = filter.query.trim().toLocaleLowerCase('vi');
  const name = product.name.toLocaleLowerCase('vi');

  if (query && !name.includes(query)) return false;
  if (filter.category !== 'all' &&
      product.category !== filter.category) return false;
  if (filter.inStockOnly && !product.inStock) return false;

  return true;
}
```

`Product` là kiểu dữ liệu danh mục được định nghĩa trong ví dụ đầy đủ ở mục 8. Hàm `matchesProduct` thuần: cùng input cho cùng output, không ghi vào Signal hay khởi động HTTP. Có thể kiểm thử độc lập mà không cần tạo component.

### 6.1. Dữ liệu dẫn xuất nên dùng `computed`

```ts
readonly filteredProducts = computed(() => {
  const filter = this.filterState();
  return this.products().filter(product =>
    matchesProduct(product, filter),
  );
});
```

Điểm mạnh: khi `products` hoặc `filterState` đổi, `filteredProducts` được dẫn xuất lại khi cần. Không cần event handler nào cũng nhớ gọi `updateFilteredProducts()`.

### 6.2. Đừng mutate dữ liệu nguồn

```ts
// Anti-pattern: làm thay đổi thứ tự của mảng nguồn.
this.products().sort((a, b) => a.name.localeCompare(b.name));
```

Mảng đã được `signal` trả về vẫn là object JavaScript. Việc sửa trực tiếp như `sort`/`push` có thể thay đổi dữ liệu mà không thông báo đúng cho hệ thống reactive, gây sai lệch với consumer khác.

Sửa bằng cách tạo mảng mới:

```ts
readonly sortedProducts = computed(() =>
  [...this.filteredProducts()].sort((a, b) =>
    a.name.localeCompare(b.name, 'vi'),
  ),
);
```

Với dữ liệu rất lớn, việc lọc/sort mỗi lần có chi phí; cân nhắc phân trang, virtual scrolling hoặc gửi điều kiện lọc xuống server. Nhưng vẫn cần giữ **nguồn sự thật rõ ràng**.

### 6.3. Điều kiện lọc local và server khác nhau

- **Local filtering:** Danh sách `products` hiện có trong client là tập dữ liệu đủ theo hợp đồng; lọc bằng `computed`.
- **Server filtering:** Bộ lọc trở thành query key cho API; thay đổi điều kiện có thể làm HTTP mới, cần `loading/error`, hủy request cũ và xử lý stale data.
- **Hybrid:** Server phân trang/lọc theo một số điều kiện, client lọc tiếp trong tập trang hiện có. Phải giải thích UI đang đếm dữ liệu **của trang** hay **toàn bộ kết quả**.

Ví dụ, nếu API chỉ trả 20 sản phẩm một trang, `filteredProducts().length` không được trình bày thành “tổng số sản phẩm thỏa bộ lọc trong hệ thống” nếu backend không gửi tổng số đó.

## 7. Vùng chọn: ID là danh tính, không phải index

Một danh sách có thể thay đổi thứ tự hoặc bị lọc. Vì vậy lựa chọn một dòng nên dựa vào **ID ổn định**, không dựa vào vị trí hiện tại trong mảng.

### 7.1. Chọn một dòng

```ts
readonly selectedId = signal<string | null>(null);

selectOne(id: string | null): void {
  this.selectedId.set(id);
}
```

Khi user chọn sản phẩm mới, ID hiện hành thay đổi. Nếu dữ liệu sản phẩm tương ứng được tải HTTP, `switchMap` theo `selectedId` có thể hủy request của ID trước.

### 7.2. Chọn nhiều dòng với `ReadonlySet`

```ts
import { signal } from '@angular/core';

const selectedIds = signal<ReadonlySet<string>>(new Set<string>());

function toggleSelection(id: string): void {
  selectedIds.update(current => {
    const next = new Set(current);

    if (next.has(id)) {
      next.delete(id);
    } else {
      next.add(id);
    }

    return next;
  });
}
```

`Set` có tra cứu `has` thuận tiện. Mỗi lần update phải trả **Set mới** để Angular thấy tham chiếu thay đổi. Đừng mutate trực tiếp:

```ts
// Anti-pattern: sửa Set đang nằm trong Signal.
selectedIds().add('P01');

// Không làm thế rồi trông cậy vào:
selectedIds.set(selectedIds());
```

Cùng tham chiếu có thể được equality mặc định xem là không thay đổi. Type `ReadonlySet` ngăn gọi `add/delete` trên biến được TypeScript kiểm tra, nhưng không đóng băng sâu object runtime; giữ Writable Signal private để consumer chỉ đọc.

### 7.3. Đừng chọn theo index

```ts
// Anti-pattern:
readonly selectedIndexes = signal(new Set<number>([2]));
```

Nếu user lọc hoặc sắp xếp lại, index `2` có thể trỏ tới một sản phẩm khác. `@for (product of products; track product.id)` giúp Angular giữ danh tính DOM theo ID, nhưng bản thân `track` **không sửa được** một selection model đang lưu index.

### 7.4. Vùng chọn nên sống qua filter không?

Có hai hợp đồng hợp lệ:

| Hợp đồng | Khi một dòng bị ẩn bởi filter | Trường hợp phù hợp |
| --- | --- | --- |
| **Giữ selection theo ID** | Dòng vẫn được chọn, chỉ tạm không hiển thị | Chọn nhiều mục qua phân trang/bộ lọc để thao tác hàng loạt |
| **Selection chỉ trong tập hiển thị** | Dòng bị loại khỏi vùng chọn khi không còn hiện | Một số workflow chỉ xử lý các dòng đang nhìn thấy |

Không được để người dùng tự đoán. Nếu giữ selection qua filter, hiển thị **tổng số mục đã chọn** và có cách xem/xóa những mục đang ẩn. Nếu tự bỏ selection, có thể cần thông báo khi đổi điều kiện lọc để tránh xóa lựa chọn ngoài ý muốn.

### 7.5. Dữ liệu biến mất hoặc quyền truy cập thay đổi

Nếu API trả tập sản phẩm mới không còn chứa ID đã chọn, cần một chính sách rõ:

- **Prune:** loại các ID không còn hợp lệ khi thay tập dữ liệu authoritative.
- **Giữ chờ xác minh:** nếu chỉ đổi trang, không thể kết luận ID ở trang khác đã bị xóa.
- **Xác nhận tại thời điểm hành động:** với thao tác hàng loạt quan trọng, backend kiểm tra lại quyền và tình trạng entity ngay khi thực thi.

Không gọi `pruneSelection()` chỉ vì user lọc ra một tập con; tập filtered **không phải** tập entity authoritative.

## 8. Ví dụ Angular đầy đủ: form, tab, filter và multi-select

Ta xây component standalone cho một tập sản phẩm đã có sẵn trong memory để tập trung vào **tính nhất quán của local state**. Mục 11 sẽ mở rộng sang dữ liệu từ HTTP.

### 8.1. Kiểu dữ liệu và tập mẫu

```ts
export type ProductCategory = 'hardware' | 'service';
export type CategoryFilter = 'all' | ProductCategory;
export type PanelTab = 'all' | 'in-stock' | 'selected';

export type Product = Readonly<{
  id: string;
  name: string;
  category: ProductCategory;
  inStock: boolean;
  price: number;
}>;

export const SAMPLE_PRODUCTS: readonly Product[] = [
  { id: 'P01', name: 'Bàn làm việc', category: 'hardware', inStock: true, price: 150 },
  { id: 'P02', name: 'Chuột không dây', category: 'hardware', inStock: true, price: 20 },
  { id: 'P03', name: 'Bàn phím', category: 'hardware', inStock: false, price: 45 },
  { id: 'P04', name: 'Dịch vụ lắp đặt', category: 'service', inStock: true, price: 30 },
  { id: 'P05', name: 'Màn hình', category: 'hardware', inStock: false, price: 200 },
];
```

ID ở đây là khóa ổn định trong dữ liệu mô phỏng, không phải index. Giá là con số minh họa để đặt vào bảng, chưa gắn đơn vị tiền tệ hay quy tắc format của một hệ thống thực tế.

### 8.2. Component và template

```ts
import { Component, computed, signal } from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule } from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import { map } from 'rxjs';

// Product, PanelTab, CategoryFilter và SAMPLE_PRODUCTS
// đã được định nghĩa ở mục 8.1 và cần được import khi tách file.

@Component({
  selector: 'app-inventory-panel',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <section aria-label="Bảng sản phẩm">
      <h2>Sản phẩm</h2>

      <form [formGroup]="filtersForm" (submit)="$event.preventDefault()">
        <label for="product-query">Từ khóa</label>
        <input id="product-query" type="search" formControlName="query" />

        <label for="product-category">Danh mục</label>
        <select id="product-category" formControlName="category">
          <option value="all">Tất cả danh mục</option>
          <option value="hardware">Thiết bị</option>
          <option value="service">Dịch vụ</option>
        </select>
        <button type="button" (click)="resetFilters()">Đặt lại bộ lọc</button>
      </form>

      <nav aria-label="Chế độ xem sản phẩm">
        <button type="button"
          [attr.aria-pressed]="activeTab() === 'all'"
          (click)="setTab('all')">Tất cả</button>
        <button type="button"
          [attr.aria-pressed]="activeTab() === 'in-stock'"
          (click)="setTab('in-stock')">Còn hàng</button>
        <button type="button"
          [attr.aria-pressed]="activeTab() === 'selected'"
          (click)="setTab('selected')">Đã chọn</button>
      </nav>

      <p>
        Hiển thị {{ visibleProducts().length }} sản phẩm,
        đã chọn {{ selectedCount() }} sản phẩm.
      </p>

      <button type="button"
        [disabled]="selectedCount() === 0"
        (click)="clearSelection()">Bỏ tất cả lựa chọn</button>

      <ul>
        @for (product of visibleProducts(); track product.id) {
          <li>
            <label>
              <input type="checkbox"
                [checked]="selectedIds().has(product.id)"
                (change)="toggleSelected(product.id)" />
              {{ product.name }}
              @if (!product.inStock) {
                <span>(Hết hàng)</span>
              }
            </label>
          </li>
        } @empty {
          <li>Không có sản phẩm thỏa điều kiện.</li>
        }
      </ul>
    </section>
  `,
})
export class InventoryPanelComponent {
  readonly filtersForm = new FormGroup({
    query: new FormControl('', { nonNullable: true }),
    category: new FormControl<CategoryFilter>('all', {
      nonNullable: true,
    }),
  });

  // FormGroup vẫn là nguồn sự thật của dữ liệu biểu mẫu.
  private readonly formValue = toSignal(
    this.filtersForm.valueChanges.pipe(
      map(() => this.filtersForm.getRawValue()),
    ),
    { initialValue: this.filtersForm.getRawValue() },
  );

  readonly products = signal<readonly Product[]>(SAMPLE_PRODUCTS);
  readonly activeTab = signal<PanelTab>('all');

  private readonly selectedState =
    signal<ReadonlySet<string>>(new Set<string>());

  readonly selectedIds = this.selectedState.asReadonly();

  readonly normalizedFilter = computed(() => {
    const value = this.formValue();

    return {
      query: value.query.trim().toLocaleLowerCase('vi'),
      category: value.category,
    };
  });

  readonly visibleProducts = computed(() => {
    const { query, category } = this.normalizedFilter();
    const tab = this.activeTab();
    const selected = this.selectedIds();

    return this.products().filter(product => {
      const matchesText =
        product.name.toLocaleLowerCase('vi').includes(query);

      const matchesCategory =
        category === 'all' || product.category === category;

      const matchesTab =
        tab === 'all' ||
        (tab === 'in-stock' && product.inStock) ||
        (tab === 'selected' && selected.has(product.id));

      return matchesText && matchesCategory && matchesTab;
    });
  });

  readonly selectedCount = computed(() => {
    const ids = this.selectedIds();
    return this.products().filter(product => ids.has(product.id)).length;
  });

  setTab(tab: PanelTab): void {
    this.activeTab.set(tab);
  }

  toggleSelected(id: string): void {
    // Không chọn ID không còn thuộc tập dữ liệu authoritative local.
    if (!this.products().some(product => product.id === id)) return;

    this.selectedState.update(current => {
      const next = new Set(current);

      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }

      return next;
    });
  }

  clearSelection(): void {
    this.selectedState.set(new Set<string>());
  }

  resetFilters(): void {
    this.filtersForm.reset({
      query: '',
      category: 'all',
    });
    // Không tự xóa selection: selection là một chiều state riêng.
  }

  replaceProducts(nextProducts: readonly Product[]): void {
    this.products.set([...nextProducts]);

    // Ví dụ này coi nextProducts là toàn bộ tập authoritative.
    const validIds = new Set(nextProducts.map(product => product.id));

    this.selectedState.update(current =>
      new Set([...current].filter(id => validIds.has(id))),
    );
  }
}
```

Component minh họa dùng danh sách local đã biết đầy đủ. Trong trường hợp production có phân trang server, **không được** dùng `replaceProducts(pageItems)` để prune ID thuộc các trang chưa tải. Cần phân biệt *toàn bộ catalog authoritative* với *các mục của trang hiện tại*.

### 8.3. Phân tích luồng state

```text
FormGroup: query/category
      │ valueChanges
      ▼
toSignal(formValue)
      │
      ▼
computed(normalizedFilter) ─────┐
                                │
Signal(products) ───────────────┤
Signal(activeTab) ──────────────┤──► computed(visibleProducts) ──► template
Signal(selectedIds) ────────────┘
            │
            └──► computed(selectedCount) ───────────────────────► template
```

Đặc điểm quan trọng của thiết kế:

1. Giá trị form chỉ có một owner: `filtersForm`.
2. Tab chỉ có một owner: `activeTab`.
3. Vùng chọn chỉ có một owner ghi: `selectedState` private.
4. Danh sách hiện ra là `computed`, không có setter.
5. Số lượng đã chọn tính trên **toàn bộ tập sản phẩm hợp lệ**, không chỉ những dòng đang hiện sau bộ lọc.
6. Bộ lọc, tab và selection có thể đổi độc lập mà không cần cập nhật lẫn nhau.
7. `@for (...; track product.id)` dùng ID ổn định, tránh nhầm danh tính DOM khi thứ tự/tập hiển thị đổi.

### 8.4. Vì sao `selectedCount` không dùng `visibleProducts().length`?

`visibleProducts().length` là **số dòng đang hiển thị**, không phải số mục được chọn. Khi tab `selected` đang mở, số dòng hiển thị có thể **nhỏ hơn** số mục đã chọn nếu filter đang ẩn một số mục.

Ví dụ chọn P03, sau đó lọc `query='chuột'`:

- P03 vẫn nằm trong `selectedIds` nếu chính sách là giữ selection qua filter.
- `selectedCount() === 1`.
- Trong tab `selected`, `visibleProducts().length === 0` vì P03 không khớp “chuột”.
- Nút “Bỏ tất cả lựa chọn” vẫn hoạt động để người dùng không bị kẹt với selection bị ẩn.

Trường hợp này nên có nội dung UI bổ sung như “1 mục đã chọn hiện đang bị ẩn bởi bộ lọc” hoặc một thao tác “Xem các mục đã chọn” có quy tắc reset filter rõ ràng.

## 9. Tương tác state: đặt quy tắc reset minh bạch

Không nên tự động buộc mọi sự kiện phải làm thay đổi mọi state liên quan. Mỗi thao tác cần một hợp đồng rõ:

| Hành động | Query/category | Tab | Vùng chọn | Dữ liệu sản phẩm |
| --- | --- | --- | --- | --- |
| Gõ từ khóa | Đổi | Giữ | Giữ theo ID | Giữ |
| Chọn danh mục | Đổi | Giữ | Giữ theo ID | Giữ |
| Chuyển tab | Giữ | Đổi | Giữ | Giữ |
| Chọn/bỏ một dòng | Giữ | Giữ | Đổi | Giữ |
| Bấm “Đặt lại bộ lọc” | Về mặc định | Giữ (theo ví dụ) | Giữ | Giữ |
| Bấm “Bỏ tất cả lựa chọn” | Giữ | Giữ | Thành tập rỗng | Giữ |
| Thay toàn bộ tập sản phẩm authoritative | Giữ | Giữ | Prune ID không còn tồn tại | Thay |
| Đổi workspace/tenant | Theo hợp đồng mới | Theo hợp đồng mới | **Reset hoặc key lại** | Tải dữ liệu mới |

Cách này tránh anti-pattern phổ biến: một handler `onFilterChange` vừa set query, vừa set tab, vừa clear selection, vừa gọi HTTP, nhưng không có yêu cầu UX giải thích vì sao.

### 9.1. Giữ selection khi đổi filter hay không là quyết định sản phẩm

Nếu đặc tả đòi clear selection khi filter đổi, hãy làm **thành một quyết định chủ động** với test:

```ts
onFilterContextChanged(): void {
  this.selectedState.set(new Set<string>());
}
```

Nhưng nếu form đã điều khiển bằng Reactive Forms, không đặt một `effect` tùy tiện đọc formValue rồi clear selection trong lúc Angular đang tính toán view: dễ tạo state update lan truyền và khiến lần đọc đầu vô tình xóa selection. Có thể xử lý tại một command cập nhật filter nhất quán hoặc một subscription có cleanup rõ, ghi lý do nghiệp vụ và kiểm thử.

### 9.2. Xóa dòng dữ liệu là một command, không chỉ là sửa selection

Xóa sản phẩm khỏi backend cần một command/HTTP với trạng thái kết quả riêng. Việc xóa ID khỏi `selectedIds` chỉ là cập nhật UI cục bộ; nó không chứng minh API đã xóa thành công.

Khi thực hiện thao tác hàng loạt, backend phải kiểm tra lại quyền và tồn tại của từng ID. Không tin rằng một checkbox đang checked nghĩa là người dùng vẫn được phép sửa entity tại thời điểm gửi lệnh.

## 10. State nên nằm ở component, URL hay Store?

Câu trả lời phụ thuộc vào **phạm vi chia sẻ** và **yêu cầu khôi phục**.

### 10.1. Component state

Dùng khi state chỉ có nghĩa trong một instance view và có thể mất khi view bị destroy:

```ts
readonly activeTab = signal<PanelTab>('all');
readonly selectedIds = signal<ReadonlySet<string>>(new Set());
```

Ưu điểm: đơn giản, không làm các màn hình khác phụ thuộc. Nhược điểm: nếu router destroy component rồi tạo lại, tab và selection có thể trở về mặc định.

### 10.2. URL query parameters

Dùng cho state có ý nghĩa **chia sẻ liên kết, bookmark, back/forward** như bộ lọc tìm kiếm, tab đang mở hoặc sort. Không nên đưa mọi ID đã chọn vào URL nếu đó là dữ liệu nhạy cảm, có quá nhiều mục hoặc URL phải ngắn.

Một cách để tránh hai nguồn sự thật cho tab là để **URL là nguồn hiện hành**, còn click tab là yêu cầu điều hướng:

```ts
import { Component, inject } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import { map } from 'rxjs';

type Tab = 'all' | 'selected';

function parseTab(value: string | null): Tab {
  return value === 'selected' ? 'selected' : 'all';
}

@Component({
  selector: 'app-url-tab',
  standalone: true,
  template: `
    <button [attr.aria-pressed]="tab() === 'all'"
      (click)="choose('all')">Tất cả</button>
    <button [attr.aria-pressed]="tab() === 'selected'"
      (click)="choose('selected')">Đã chọn</button>
  `,
})
export class UrlTabComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  readonly tab = toSignal(
    this.route.queryParamMap.pipe(
      map(params => parseTab(params.get('tab'))),
    ),
    {
      initialValue: parseTab(
        this.route.snapshot.queryParamMap.get('tab'),
      ),
    },
  );

  choose(next: Tab): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { tab: next },
      queryParamsHandling: 'merge',
    });
  }
}
```

Ở đây:

- `tab()` đến từ query parameter của URL, không có thêm writable `tabState` song song.
- Back/forward và deep link làm `queryParamMap` phát giá trị mới.
- `parseTab` chấp nhận giá trị hợp lệ và chuẩn hóa dữ liệu URL không tin cậy về một tab mặc định.
- `router.navigate` là một command có thể thất bại/được hủy bởi navigation mới; ứng dụng cần xử lý lỗi nếu điều hướng là bước nghiệp vụ quan trọng.

Nếu URL chỉ là **đầu vào khởi tạo** và sau đó state hoàn toàn local, mô tả hợp đồng đó rõ. Không nên có effect hai chiều “URL cập nhật tab” và “tab cập nhật URL” mà thiếu quy tắc tránh loop.

### 10.3. Component-scoped facade

Một form phức tạp có nhiều component con cùng đọc state có thể dùng một facade provide ở host:

```ts
import { Component, Injectable, signal, inject } from '@angular/core';

@Injectable()
export class PanelStateFacade {
  private readonly activeTabState = signal<PanelTab>('all');
  readonly activeTab = this.activeTabState.asReadonly();

  setTab(tab: PanelTab): void {
    this.activeTabState.set(tab);
  }
}

@Component({
  selector: 'app-panel-host',
  standalone: true,
  providers: [PanelStateFacade],
  template: '<ng-content />',
})
export class PanelHostComponent {
  readonly facade = inject(PanelStateFacade);
}
```

Đây là một **instance facade trên mỗi host component có provider**, không tự động là một instance cho mọi panel trong ứng dụng. Các child được phép nhìn provider của host có thể dùng cùng facade; hai host độc lập có state riêng.

Nếu host sử dụng content projection phức tạp, hãy kiểm tra quy tắc `providers` và `viewProviders` về khả năng nhìn thấy từ projected content. Nếu state là toàn app, root service hoặc Store có thể phù hợp hơn.

### 10.4. NgRx Store/ComponentStore/SignalStore

Khi một feature phải chia sẻ state giữa nhiều màn hình hoặc cần workflow action/effect, NgRx có thể hữu ích. Nhưng không cần đưa từng giá trị `touched`, focus của input hay tab chỉ dùng một component vào global Store.

| Cần state | Phạm vi hợp lý |
| --- | --- |
| Focus, touched, dirty, pending validation của form | Reactive Forms tại component |
| Tab/chế độ xem của một widget | Signal tại host/component-scoped facade |
| Bộ lọc cần bookmark | URL query parameters |
| Bộ lọc cần nhớ trong một feature qua điều hướng | Feature state/facade/Store theo khóa |
| Danh sách entity và kết quả tải dùng nhiều màn hình | Query cache/NgRx Store |
| Selection dùng cho thao tác xuyên trang | Feature-scoped keyed selection hoặc Store theo phiên |
| Giỏ hàng hoặc danh sách yêu thích toàn app | Store/service với owner rõ ràng |

Một Store lớn không làm state tự đúng. Vẫn phải có **ID/key**, action cập nhật, selector dẫn xuất, quy tắc reset và các test invariant.

## 11. Khi bộ lọc cần dữ liệu từ server: RxJS giữ lifecycle

Đến đây, ví dụ dùng dữ liệu local. Nếu bộ lọc quyết định một HTTP request, nó cần trạng thái bất đồng bộ và **hủy request lỗi thời**.

### 11.1. Key truy vấn từ form

```ts
type SearchKey = Readonly<{
  query: string;
  category: CategoryFilter;
}>;

readonly searchKey = computed<SearchKey>(() => {
  const filter = this.normalizedFilter();

  return {
    query: filter.query,
    category: filter.category,
  };
});
```

`searchKey` là dữ liệu dẫn xuất. Không đưa `selectedIds` vào query key nếu vùng chọn chỉ là state UI và không ảnh hưởng tập dữ liệu backend; làm vậy khiến mỗi lần tick checkbox gây request mới không cần thiết.

### 11.2. API và remote state

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class ProductApi {
  private readonly http = inject(HttpClient);

  search(key: SearchKey): Observable<readonly Product[]> {
    return this.http.get<readonly Product[]>('/api/products', {
      params: {
        q: key.query,
        category: key.category,
      },
    });
  }
}

type RemoteState =
  | Readonly<{ kind: 'idle' }>
  | Readonly<{ kind: 'loading'; key: SearchKey }>
  | Readonly<{ kind: 'ready'; key: SearchKey; items: readonly Product[] }>
  | Readonly<{ kind: 'error'; key: SearchKey; message: string }>;
```

API giả định có endpoint và schema tương ứng, cần cấu hình `provideHttpClient()` trong Angular app. Backend vẫn kiểm tra quyền và không phụ thuộc client để quyết định người dùng được thấy sản phẩm nào.

### 11.3. Pipeline remote theo key mới nhất

```ts
import { toObservable } from '@angular/core/rxjs-interop';
import {
  catchError,
  distinctUntilChanged,
  map,
  of,
  shareReplay,
  startWith,
  switchMap,
  timer,
} from 'rxjs';

// Trong component/facade đã có searchKey và api:
readonly remoteState$ = toObservable(this.searchKey).pipe(
  distinctUntilChanged((a, b) =>
    a.query === b.query && a.category === b.category,
  ),
  switchMap(key => {
    if (key.query.length < 2) {
      return of<RemoteState>({ kind: 'idle' });
    }

    return timer(250).pipe(
      switchMap(() => this.api.search(key).pipe(
        map((items): RemoteState => ({
          kind: 'ready',
          key,
          items,
        })),
        catchError(() => of<RemoteState>({
          kind: 'error',
          key,
          message: 'Không tải được sản phẩm.',
        })),
      )),
      startWith({ kind: 'loading', key } as RemoteState),
    );
  }),
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

**Đọc từ ngoài vào trong:**

1. `searchKey` chỉ phản ánh query/category **hiện hành**.
2. `toObservable` phát state đã ổn định; không bảo đảm mỗi lần `set` trung gian sẽ trở thành emission riêng.
3. `distinctUntilChanged` so sánh **nội dung key**, tránh request dư khi computed trả object mới tương đương.
4. `switchMap` bên ngoài hủy timer/HTTP của key cũ ngay **khi key mới đã được Observable phát**.
5. `timer(250)` chờ 250 ms trước khi gọi HTTP mới.
6. `catchError` nằm trong inner request để lỗi một lần không làm ngừng các lần đổi filter sau.
7. `startWith(loading(key))` phát loading gắn đúng key hiện hành.
8. `shareReplay({ refCount: true })` giúp nhiều consumer cùng dùng một pipeline và ngắt upstream đang chạy khi subscriber cuối rời đi.

### 11.4. Vì sao debounce đặt bên trong `switchMap`?

Nếu viết:

```ts
toObservable(this.searchKey).pipe(
  debounceTime(250),
  switchMap(key => this.api.search(key)),
);
```

thì request của key cũ **có thể vẫn đang chạy** trong 250 ms đợi key mới vượt qua debounce. Với yêu cầu “ngay khi key mới được phát phải hủy HTTP cũ”, đặt debounce **bên trong outer `switchMap`** như mẫu mục 11.3.

Đừng diễn giải “ngay khi key mới được phát” thành “ngay trong cùng lệnh `signal.set(...)`”: `toObservable` sử dụng cơ chế ổn định của Angular. Nếu cần hủy đồng bộ ngay tại thao tác người dùng, phải thiết kế đường command/cancellation phù hợp thay vì chỉ dựa vào effect scheduler.

### 11.5. Không ghép response cũ với filter mới

Trong khoảng giữa lần sửa input và lần emission mới của `toObservable`, `remoteState$` có thể vẫn giữ `ready` của key trước. Khi hiển thị, cần kiểm tra khóa:

```html
@if (remoteState$ | async; as remote) {
  @if (remote.kind === 'ready') {
    @if (
      remote.key.query === searchKey().query &&
      remote.key.category === searchKey().category
    ) {
      <p>Nhận {{ remote.items.length }} kết quả hợp lệ.</p>
    } @else {
      <p>Đang cập nhật điều kiện...</p>
    }
  }
}
```

Đây là snippet minh họa, cần `AsyncPipe` trong component. Không chỉ check query nếu API còn phụ thuộc tenant, project, sort hoặc các tham số khác; key phải chứa tất cả yếu tố quyết định dữ liệu remote.

### 11.6. Selection khi dữ liệu remote đổi

Nếu backend chỉ trả **trang hiện tại**, đừng prune selection theo các ID của trang đó. Có thể dùng lựa chọn theo khóa gồm `tenantId`, `queryScope` và `productId` tùy nghiệp vụ. Nếu thao tác hàng loạt là “chọn tất cả kết quả trong query”, một `Set` các ID hiện có trên trang không đủ để đại diện hàng nghìn kết quả chưa tải.

Hai mô hình khác nhau:

- **Explicit selection:** tập ID người dùng đã chọn cụ thể; có thể giữ qua trang.
- **Select all matching query:** một predicate/key truy vấn kèm tập ID loại trừ hoặc token chọn do backend xác nhận.

Không âm thầm đổi từ mô hình thứ nhất sang mô hình thứ hai chỉ bằng checkbox “Chọn tất cả” khi danh sách đã phân trang.

## 12. Điều phối form, tab và selection theo state machine

Một màn hình có thể biểu diễn một phần state bằng các trạng thái hữu hạn:

```ts
type LoadState =
  | { kind: 'idle' }
  | { kind: 'loading'; requestKey: string }
  | { kind: 'ready'; requestKey: string }
  | { kind: 'error'; requestKey: string; message: string };
```

Nhưng không cần trộn **mọi chiều local state** vào một union khổng lồ. Một cách hợp lý là:

- `filtersForm`: state input/validation.
- `activeTab`: state navigation local.
- `selectedIds`: state selection.
- `remoteState$`: state quá trình tải cho một query.
- `visibleProducts`: dữ liệu hiển thị dẫn xuất từ nguồn authoritative và các chiều trên.

### 12.1. Invariant trước khi viết code

| Invariant | Cách bảo vệ |
| --- | --- |
| Một sản phẩm chỉ được chọn theo ID ổn định | `selectedIds: ReadonlySet<string>` |
| Không có ID đã chọn bị gán sang sản phẩm khác khi reorder | Không lưu index |
| Filter không tự đổi selection nếu UX không yêu cầu | Chỉ handler selection cập nhật Set |
| Đổi tab không tự mất dữ liệu form | FormGroup nằm ở host |
| Danh sách hiển thị luôn khớp filter và tab hiện tại | `computed` một chiều |
| Không trưng dữ liệu của query cũ như dữ liệu query mới | Response state mang request key; UI so khớp key |
| Không có hai request trùng chỉ vì có hai consumer cùng view state | Cùng Observable instance + chia sẻ phù hợp |
| Đóng view dừng subscription thuộc view | `AsyncPipe`, `toSignal` hoặc `takeUntilDestroyed` |
| Selection qua pagination không bị xóa nhầm | Phân biệt tập authoritative với page items |
| Chuyển user/tenant không giữ selection trái quyền | Reset/key theo phạm vi mới, backend xác thực lại |

Invariant là cơ sở kiểm thử, không chỉ là mô tả bằng lời.

## 13. Vòng đời component và service cục bộ

### 13.1. `AsyncPipe` và `toSignal`

Nếu template dùng `remoteState$ | async`, `AsyncPipe` subscribe và unsubscribe theo vòng đời view. Nếu dùng:

```ts
readonly remoteState = toSignal(this.remoteState$, {
  initialValue: { kind: 'idle' } as RemoteState,
});
```

thì `toSignal` subscribe **ngay khi được tạo** trong injection context và theo mặc định dọn subscription khi context bị destroy. Chọn **một cách tiêu thụ chính** để tránh tạo thêm subscription không cần thiết, hoặc chia sẻ `remoteState$` nếu thật sự có nhiều consumer.

### 13.2. Subscribe thủ công với `takeUntilDestroyed`

```ts
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

// Trong component/facade:
private readonly destroyRef = inject(DestroyRef);

startTracking(): void {
  this.remoteState$.pipe(
    takeUntilDestroyed(this.destroyRef),
  ).subscribe(state => this.telemetry.recordState(state.kind));
}
```

Đoạn này là khung thành viên của class đã có `remoteState$` và `telemetry`. Đừng gọi `startTracking()` nhiều lần để tạo nhiều subscription song song. `takeUntilDestroyed` giải quyết vòng đời hủy, nhưng không thay chính sách `switchMap` cho request cũ.

Nếu thêm higher-order operator tạo inner vào cùng pipeline, đặt `takeUntilDestroyed` **sau** operator đó để phạm vi hủy bao phủ inner cần dọn.

### 13.3. Local state sẽ mất khi nào?

- Component bị destroy rồi tạo lại: `FormGroup`, Signal và `Set` khởi tạo tại component có thể về giá trị ban đầu.
- Component được Router **tái sử dụng** khi chỉ đổi route parameter: cùng instance state có thể tiếp tục sống; không dựa vào `ngOnDestroy` để reset theo ID.
- Component bị ẩn bằng CSS nhưng không destroy: state và subscription của nó có thể vẫn tồn tại.
- State được provide tại host của nhiều tab: chuyển tab child không làm mất state của host.
- State root/Store: không tự reset khi view rời đi; cần chính sách clear/invalidation có chủ đích.

Khi cần khôi phục form sau khi rời view, có thể lưu snapshot lên URL, feature Store hoặc storage phù hợp. Không đưa thông tin nhạy cảm hoặc quá dài vào URL mà không xem xét quyền và chia sẻ liên kết.

## 14. Khi form phức tạp: validation và trạng thái UI không được trộn

`FormControl` còn sở hữu các metadata như `valid`, `invalid`, `pending`, `dirty`, `touched` và lỗi xác thực. Các metadata này không tương đương với dữ liệu bộ lọc đang áp dụng.

Ví dụ một form nhập khoảng giá:

```ts
import { FormControl, FormGroup, Validators } from '@angular/forms';

const priceForm = new FormGroup({
  minPrice: new FormControl(0, {
    nonNullable: true,
    validators: [Validators.min(0)],
  }),
  maxPrice: new FormControl(1000, {
    nonNullable: true,
    validators: [Validators.min(0)],
  }),
});
```

Đây chưa phải validation hoàn chỉnh vì `minPrice <= maxPrice` là quy tắc **giữa các trường**; cần group-level validator hoặc logic tương đương. Không coi `priceForm.valid` là bằng chứng dữ liệu server hợp lệ; backend phải kiểm tra lại điều kiện.

### 14.1. Draft filter và applied filter có thể là hai state khác nhau

Trong một UI có nút **Áp dụng**, người dùng chỉnh form nhưng dữ liệu không nên đổi cho tới khi bấm nút. Khi đó có **hai giá trị khác ý nghĩa**:

- **Draft filter**: form đang gõ và có thể invalid.
- **Applied filter**: bộ lọc cuối cùng đã được xác nhận và dùng cho query.

```ts
type AppliedFilter = Readonly<{
  query: string;
  category: CategoryFilter;
}>;

readonly appliedFilter = signal<AppliedFilter>({
  query: '',
  category: 'all',
});

applyFilters(): void {
  if (this.filtersForm.invalid) return;

  const raw = this.filtersForm.getRawValue();

  this.appliedFilter.set({
    query: raw.query.trim(),
    category: raw.category,
  });
}
```

Đây không phải duplicate state vô ý: hai state có **hợp đồng khác nhau**. `appliedFilter` chỉ thay đổi khi người dùng xác nhận, còn draft thay đổi ngay khi nhập. Với auto-apply filter, không cần tầng applied thứ hai.

### 14.2. Khi đang edit, đừng để filter gây reset form

Dùng một `effect` đọc query áp dụng rồi `form.reset(...)` mỗi khi dữ liệu từ server đến có thể xóa trạng thái `dirty/touched` hoặc ghi đè input người dùng đang gõ. Xác định rõ khi nào được hydrate form từ dữ liệu ngoài (ví dụ load bản nháp ban đầu), và phân biệt hydrate một lần với cập nhật liên tục.

## 15. Kiểm thử state cục bộ: bắt đầu từ hàm thuần

### 15.1. Test bộ lọc không cần Angular

```ts
describe('matchesProduct', () => {
  const sample: Product = {
    id: 'P01',
    name: 'Bàn làm việc',
    category: 'hardware',
    inStock: true,
    price: 150,
  };

  it('khớp query sau trim và hạ chữ hoa', () => {
    expect(matchesProduct(sample, {
      query: '  BÀN  ',
      category: 'all',
      inStockOnly: false,
    })).toBeTrue();
  });

  it('loại khi danh mục không khớp', () => {
    expect(matchesProduct(sample, {
      query: '',
      category: 'service',
      inStockOnly: false,
    })).toBeFalse();
  });
});
```

Mỗi hàm thuần chỉ xét input và output, không cần `TestBed` hay đồng hồ ảo.

### 15.2. Test form + computed trong component

```ts
import { TestBed } from '@angular/core/testing';

describe('InventoryPanelComponent', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [InventoryPanelComponent],
    });
  });

  it('lọc từ khóa theo FormGroup và Signal', () => {
    const fixture = TestBed.createComponent(InventoryPanelComponent);
    const component = fixture.componentInstance;

    fixture.detectChanges();

    expect(component.visibleProducts().length).toBe(5);

    component.filtersForm.controls.query.setValue('  BÀN  ');
    fixture.detectChanges();

    expect(component.visibleProducts().map(p => p.id))
      .toEqual(['P01', 'P03']);

    fixture.destroy();
  });
});
```

Vì `toSignal` subscribe vào `valueChanges` khi component được tạo, việc `setValue` phát emission và `computed` nhận snapshot form mới. Test kiểm tra **kết quả dẫn xuất** thay vì giả định một event handler thủ công phải cập nhật danh sách.

### 15.3. Test chuyển tab không làm mất selection

```ts
it('giữ lựa chọn khi một dòng bị ẩn bởi tab hoặc filter', () => {
  const fixture = TestBed.createComponent(InventoryPanelComponent);
  const component = fixture.componentInstance;

  component.toggleSelected('P03');
  expect(component.selectedCount()).toBe(1);

  component.setTab('in-stock');
  expect(component.visibleProducts().some(p => p.id === 'P03'))
    .toBeFalse();

  component.filtersForm.controls.query.setValue('chuột');
  component.setTab('selected');

  expect(component.visibleProducts()).toEqual([]);
  expect(component.selectedCount()).toBe(1);
  expect(component.selectedIds().has('P03')).toBeTrue();

  component.resetFilters();
  expect(component.visibleProducts().map(p => p.id)).toEqual(['P03']);

  fixture.destroy();
});
```

Ở đây tab `selected` được giữ khi reset form, nên sau khi reset filter, P03 lại hiển thị. Nếu sản phẩm yêu cầu reset tab cùng filter, hãy thay đổi hợp đồng và test một cách tường minh.

### 15.4. Test bất biến của `Set`

```ts
it('tạo Set mới, không mutate snapshot đã đọc', () => {
  const fixture = TestBed.createComponent(InventoryPanelComponent);
  const component = fixture.componentInstance;

  const before = component.selectedIds();
  expect(before.size).toBe(0);

  component.toggleSelected('P01');

  const after = component.selectedIds();
  expect(after).not.toBe(before);
  expect(before.size).toBe(0);
  expect(after.has('P01')).toBeTrue();

  component.toggleSelected('P01');
  expect(component.selectedCount()).toBe(0);

  fixture.destroy();
});
```

Phép kiểm tra `before.size === 0` đảm bảo mã không vô tình thêm ID vào cùng Set trước đó. Điều này quan trọng vì nhiều consumer có thể giữ tham chiếu snapshot để so sánh.

### 15.5. Test dữ liệu authoritative thay thế và prune

```ts
it('loại selection không còn thuộc toàn tập dữ liệu', () => {
  const fixture = TestBed.createComponent(InventoryPanelComponent);
  const component = fixture.componentInstance;

  component.toggleSelected('P01');
  component.toggleSelected('P03');

  component.replaceProducts([
    { id: 'P01', name: 'Bàn làm việc',
      category: 'hardware', inStock: true, price: 150 },
  ]);

  expect(component.selectedCount()).toBe(1);
  expect([...component.selectedIds()]).toEqual(['P01']);

  fixture.destroy();
});
```

Test này đúng vì `replaceProducts` của ví dụ được định nghĩa là nhận **toàn bộ danh sách authoritative**. Đừng áp test tương tự cho việc đổi page data của server, nơi P03 có thể vẫn tồn tại ở trang khác.

### 15.6. Test vòng đời và request hủy khi query đổi

Với ví dụ remote ở mục 11, dùng `provideHttpClient()` và `provideHttpClientTesting()`:

```ts
import { TestBed, fakeAsync, tick } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

// Giả định RemoteInventoryPanelComponent sử dụng remoteState$ ở mục 11
// và template có AsyncPipe để tạo subscription.
it('hủy request A sau khi key B trở thành hiện hành', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [RemoteInventoryPanelComponent],
    providers: [provideHttpClient(), provideHttpClientTesting()],
  });

  const fixture = TestBed.createComponent(RemoteInventoryPanelComponent);
  const http = TestBed.inject(HttpTestingController);
  fixture.detectChanges();

  fixture.componentInstance.filtersForm.controls.query
    .setValue('angular');
  fixture.detectChanges();
  tick(250);

  const requestA = http.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('q') === 'angular',
  );

  fixture.componentInstance.filtersForm.controls.query
    .setValue('rxjs');
  fixture.detectChanges();

  expect(requestA.cancelled).toBeTrue();

  tick(250);
  const requestB = http.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('q') === 'rxjs',
  );

  requestB.flush([]);
  fixture.destroy();
  http.verify();
}));
```

**Phạm vi snippet:** `RemoteInventoryPanelComponent` là biến thể minh họa cần được định nghĩa khi thực hành tích hợp mục 11; đây **không phải** class `InventoryPanelComponent` chỉ lọc dữ liệu local ở mục 8. Không thể chạy nguyên test nếu chưa xây biến thể remote. Với Angular runtime/zoneless, cần dùng cơ chế flush/synchronization được TestBed hỗ trợ để `toObservable` phát key mới trước khi assert request. `TestRequest.cancelled` chứng minh request bị unsubscribe ở **client**, không phải backend đã rollback.

### 15.7. Ma trận kiểm thử đề xuất

| Tình huống | Điều cần kiểm chứng |
| --- | --- |
| Form khởi tạo | Query rỗng, category `all`, danh sách hiển thị đúng |
| Nhập query có khoảng trắng/chữ hoa | Lọc sau chuẩn hóa, không mutate nguồn |
| Đổi tab | Chỉ thay điều kiện hiển thị, không tự xóa form/selection |
| Chọn/bỏ chọn cùng ID | Tập selection thêm/xóa đúng một ID |
| Lọc ẩn dòng đã chọn | Selection và tổng số chọn theo hợp đồng |
| Reset form | Chỉ những state được đặc tả mới reset |
| Thay toàn bộ tập authoritative | Prune ID không hợp lệ; selection khác vẫn giữ |
| Đổi trang server | Không prune selection toàn cục chỉ vì dòng không thuộc trang |
| Input dùng `emitEvent:false` | Projection từ `valueChanges` có thể không được cập nhật; không để trạng thái lệch |
| Đổi key trong lúc HTTP chờ | Request cũ unsubscribe; state mới mang key đúng |
| HTTP lỗi | Có `error` cho query hiện hành; lần tìm sau vẫn chạy |
| Rời view khi HTTP pending | Subscription view đóng; không nhận update tiếp |
| URL back/forward đổi tab | Tab hiện hành phản ánh URL |
| Tạo hai host component có local facade | State giữa hai host độc lập, child cùng host chia sẻ khi cần |
| Truy vấn “chọn tất cả kết quả” nhiều trang | Không nhầm với chọn mọi row đang có trên một trang |

## 16. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Giữ `filteredProducts` như Writable Signal độc lập với `products` và filter | Dễ quên đồng bộ khi state đổi | Dùng `computed` hoặc selector thuần |
| Dùng một Signal writable thứ hai sao chép toàn `FormGroup` và sync hai chiều | Vòng cập nhật, state không có owner rõ | FormGroup làm nguồn, `toSignal` chỉ đọc |
| Tùy tiện dùng `emitEvent:false` khi form đổi | Signal/Observable projection không biết thay đổi | Dùng emission bình thường hoặc quy trình sync có chủ đích |
| Dùng `FormGroup.value` như object đầy đủ dù có disabled control | Giá trị thiếu trường không mong muốn | Chọn `value`/`getRawValue` theo hợp đồng |
| Lưu ID được chọn bằng index | Reorder/filter làm chọn sai entity | Dùng ID ổn định |
| Mutate Set trong Signal | Không phát hiện cập nhật đúng qua equality | Sao chép `new Set(current)` rồi return |
| Lấy số mục đã chọn từ `visibleProducts.length` | Lọc ẩn selection khiến số đếm sai | Tính từ selected IDs và authoritative dataset |
| Tự clear selection mỗi lần đổi filter | Người dùng mất lựa chọn ngoài ý muốn | Quy định chính sách selection rõ |
| Prune selection theo page items của server | Mất lựa chọn ở các trang khác | Chỉ prune khi có bằng chứng entity không còn hợp lệ |
| Thêm `@for (...; track $index)` cho danh sách động | DOM identity sai khi reorder | `track product.id` |
| Dùng một `loading` boolean cho mọi request khác nhau | Cleanup request cũ có thể tác động request mới | Union state có request key |
| Bắt lỗi HTTP ngoài cùng luồng filter dài hạn | Một lỗi có thể kết thúc khả năng tìm kiếm tiếp | `catchError` trong inner `switchMap` |
| Đưa selection và mọi metadata form vào root Store | Phức tạp và chia sẻ sai phạm vi | Giữ UI ephemeral state cục bộ |
| Dùng hai nguồn sự thật: Signal tab local và URL tab sync vòng tròn | Back/forward và refresh sai | Chọn một nguồn authoritative; còn lại dẫn xuất |
| Coi đổi route param là chắc chắn destroy component | State cũ vẫn có thể sống | Xử lý `paramMap`/key và reset theo ngữ cảnh |
| Dùng `AsyncPipe` và `toSignal` với cùng cold HTTP không chia sẻ | Có thể tạo request thừa | Chọn consumer chính hoặc `shareReplay` có chính sách |
| Dùng checkbox “chọn tất cả” với trang 20 dòng rồi xử lý toàn query | Sai phạm vi thao tác hàng loạt | Định nghĩa explicit IDs hay select-all-matching rõ |

## 17. Bài thực hành: bảng sản phẩm với filter, tab và selection

Một bảng sản phẩm có dữ liệu sau (các ID là duy nhất):

| ID | Tên | Danh mục | Còn hàng |
| --- | --- | --- | --- |
| P01 | Bàn làm việc | hardware | Có |
| P02 | Chuột không dây | hardware | Có |
| P03 | Bàn phím | hardware | Không |
| P04 | Dịch vụ lắp đặt | service | Có |
| P05 | Màn hình | hardware | Không |

Ban đầu: `query=''`, `category='all'`, `activeTab='all'`, `selectedIds={}`. Chính sách sản phẩm: **giữ lựa chọn theo ID khi đổi filter/tab**, chỉ xóa lựa chọn nếu người dùng yêu cầu hoặc dữ liệu authoritative xác nhận ID không còn tồn tại.

### 17.1. Timeline mô phỏng

| Mốc | Hành động | Kỳ vọng cần phân tích |
| --- | --- | --- |
| `t0` | Mở bảng | Hiện đủ 5 sản phẩm, chưa chọn dòng nào |
| `t1` | Nhập `query=' bàn '` | Hiện P01 và P03 |
| `t2` | Chọn P03 | `selectedIds={P03}` |
| `t3` | Chuyển tab `in-stock` | Hiện P01; P03 đang được chọn nhưng bị ẩn |
| `t4` | Đổi `query=' chuột '` | Hiện P02; selection P03 vẫn giữ |
| `t5` | Chuyển tab `selected` | Không có dòng hiện vì P03 không khớp query |
| `t6` | Reset filter về mặc định; giữ tab `selected` | P03 hiện lại |
| `t7` | Tập dữ liệu authoritative mới loại bỏ P03 | Selection được prune về rỗng |
| `t8` | Chọn danh mục `service` | Theo tab/filter hiện hành, tính lại danh sách |

Các mốc chỉ biểu diễn **thứ tự tương tác local**; không có HTTP trong phần chính của bài tập.

### 17.2. Nhiệm vụ

1. Khai báo typed `FormGroup` cho query/category và một Signal đọc snapshot form bằng `toSignal`.
2. Tạo `activeTab: Signal<'all'|'in-stock'|'selected'>` và `selectedIds: ReadonlySet<string>` có owner ghi riêng.
3. Viết `computed` cho `visibleProducts` và `selectedCount`, không tạo một Writable Signal thứ hai chứa filtered list.
4. Tính danh sách và số lượng hiển thị tại từng mốc t0–t8; giải thích vì sao `selectedCount` có thể lớn hơn `visibleProducts().length` trong tab `selected`.
5. Chứng minh lựa chọn P03 không biến thành lựa chọn P02 sau khi filter/reorder: không lưu selection bằng index.
6. Viết chức năng reset filter không tự clear selection và chức năng prune chỉ nhận tập dữ liệu authoritative.
7. Viết ít nhất bốn test: chuẩn hóa query, giữ selection qua filter, cập nhật bất biến `Set`, prune khi ID bị xóa.
8. Mở rộng bài toán: thay dữ liệu local bằng API tìm kiếm; dùng `switchMap` hủy request A khi filter B có hiệu lực, state chứa query key. Thêm test `HttpTestingController` kiểm tra request cũ bị hủy.
9. Chọn state nào đưa vào URL nếu người dùng muốn chia sẻ link mở đúng tab/filter; nêu lý do không đưa lịch sử thao tác hoặc thông tin nhạy cảm vào query parameters.

### 17.3. Gợi ý tự đối chiếu

- `t0`: danh sách [P01, P02, P03, P04, P05], `selectedCount=0`.
- `t1`: query sau trim là `'bàn'`; danh sách [P01, P03].
- `t2`: chọn P03, danh sách vẫn [P01, P03], `selectedCount=1`.
- `t3`: tab `in-stock` với query bàn còn [P01]; P03 vẫn trong selection.
- `t4`: query chuột và tab in-stock còn [P02]; P03 vẫn được chọn.
- `t5`: tab selected + query chuột cho danh sách rỗng, nhưng `selectedCount=1`.
- `t6`: reset query/category trong khi tab selected, danh sách [P03].
- `t7`: tập authoritative loại P03, selection trở thành rỗng, danh sách tab selected rỗng.
- `t8`: category service nhưng tab vẫn selected và selection rỗng, nên vẫn không có dòng hiện. Nếu chuyển sang tab all sau đó, P04 là sản phẩm danh mục service.

Điểm quan trọng không phải “dòng nào hiện ra” một cách độc lập, mà là **mỗi kết quả được dẫn xuất nhất quán từ cùng các nguồn state** và chính sách giữ/xóa lựa chọn đã được định nghĩa.

## 18. Checklist review local state

- [ ] Đã phân biệt state nguồn, state dẫn xuất và event.
- [ ] FormGroup là nguồn sự thật của giá trị biểu mẫu; không tạo hai bản ghi writable đồng bộ hai chiều không cần thiết.
- [ ] Form validation, touched/dirty/disabled không bị nhầm với bộ lọc đã áp dụng.
- [ ] Tab có kiểu union và quyền sở hữu rõ, không tự reset filter ngoài đặc tả.
- [ ] Filter được chuẩn hóa có chủ đích; derived list dùng `computed`/selector, không mutate source.
- [ ] Selection dùng ID ổn định, không dùng index hay tham chiếu object dễ lỗi thời.
- [ ] `ReadonlySet`/mảng được cập nhật bất biến; consumer không có quyền tự mutate owner state.
- [ ] Có chính sách giữ selection khi lọc, đổi trang, đổi dataset, đổi user/tenant.
- [ ] Số dòng hiển thị và số mục được chọn được tính từ đúng phạm vi dữ liệu.
- [ ] Nếu state cần URL/back-forward, đã chọn một nguồn authoritative và parse input an toàn.
- [ ] Nếu state cần sống qua component destroy, đã chọn facade/Store/persistence có key phù hợp.
- [ ] Với HTTP, state có request key và `switchMap` xử lý hủy dữ liệu lỗi thời; lỗi không làm chết luồng ngoài ngoài ý muốn.
- [ ] `AsyncPipe`/`toSignal`/`takeUntilDestroyed` quản lý vòng đời subscription theo owner.
- [ ] Test bao phủ filter/tab/selection, bất biến dữ liệu, reset, stale HTTP và cleanup.
- [ ] Không dùng local UI state hoặc selection client thay cho kiểm tra authorization từ backend.

**Ghi nhớ:** Một giao diện có biểu mẫu, tab, bộ lọc và vùng chọn sẽ dễ duy trì hơn khi **mỗi state nguồn có một chủ sở hữu**, **mọi dữ liệu hiển thị được dẫn xuất bằng hàm thuần hoặc `computed`**, và **mọi thao tác reset/giữ state có hợp đồng rõ ràng**. Reactive Forms xử lý giá trị/validation của biểu mẫu, Signals biểu diễn state UI hiện hành, RxJS điều phối HTTP và subscription, còn NgRx hoặc URL tham gia khi phạm vi chia sẻ/khôi phục vượt quá một component. Tách đúng các vai trò đó giúp tránh state lệch nhau, selection biến mất và request cũ ghi đè dữ liệu mới.
