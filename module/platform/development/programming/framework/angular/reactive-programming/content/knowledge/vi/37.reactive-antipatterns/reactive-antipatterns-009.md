# Dùng effect để sao chép state có thể dẫn xuất

Một màn hình Angular có danh sách sản phẩm, bộ lọc “chỉ còn hàng”, từ khóa tìm kiếm và lựa chọn sản phẩm. Dữ liệu gốc ở `signal(products)`, nhưng lập trình viên lại tạo thêm `signal(filteredProducts)` và dùng `effect` để “đồng bộ” bản sao:

```ts
// Phản ví dụ: dữ liệu có thể tính từ source lại
// được lưu thành writable state riêng.
readonly products = signal<readonly Product[]>([]);
readonly onlyInStock = signal(false);
readonly filteredProducts = signal<readonly Product[]>([]);

constructor() {
  effect(() => {
    this.filteredProducts.set(
      this.products().filter(
        p => !this.onlyInStock() || p.stock > 0
      )
    );
  });
}
```

Vấn đề không chỉ là thừa một mảng. Ứng dụng đã có **hai nơi giữ trạng thái có thể lệch nhau**: nguồn `products/onlyInStock` và bản sao `filteredProducts`. Khi nguồn đổi, bản sao không phải là phép đọc dẫn xuất đồng bộ tại chỗ; nó phụ thuộc một lần chạy `effect` do Angular lên lịch. Các đoạn code khác có thể đọc bản sao trước khi effect kịp đồng bộ. Nếu có nơi khác còn được phép `filteredProducts.set(...)`, bạn cũng không còn biết ai là chủ sở hữu cuối cùng.

Với dữ liệu có thể tính thuần từ những Signals khác, phần lớn trường hợp chỉ cần:

```ts
readonly filteredProducts = computed(() =>
  this.products().filter(
    p => !this.onlyInStock() || p.stock > 0
  )
);
```

`computed` biểu diễn đúng quan hệ phụ thuộc, tạo một **Signal chỉ đọc**, tính lazy và memoize. Khi bộ lọc hoặc nguồn thay đổi, lần đọc kế tiếp sẽ nhận kết quả mới theo dependency graph, không cần một tác vụ sao chép trung gian.

Bài thuộc chương **Mẫu và lỗi thường gặp** của module **ANGULAR_REACTIVE_PROGRAMMING**, tập trung vào tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy request cũ và kiểm thử chuyển đổi trạng thái. Chủ đề trực tiếp là **“Dùng effect để sao chép state có thể dẫn xuất”**. Chúng ta sẽ chỉ ra khi nào đây là anti-pattern, cách thay bằng `computed` hoặc `linkedSignal`, khi nào phải giữ state writable thực sự, và khi nào `effect` là lựa chọn đúng để giao tiếp với hệ thống ngoài.

> **Phạm vi phiên bản:** ví dụ dùng Angular Signals và TypeScript hiện đại; `linkedSignal` stable từ Angular v20. Các dự án cũ cần đối chiếu API theo version thực cài. Một số chi tiết scheduling khác nhau giữa các Angular releases; **không** xây correctness dựa trên một số lượt effect hoặc số vòng change detection cố định. Dữ liệu sản phẩm/giá VND trong bài là ví dụ giả định. `SPECIAL_NOTE` rỗng; không có `PRACTICE_CONTEXT` được cung cấp riêng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện một `effect` đang **sao chép/lan truyền state** thay vì thực hiện side effect có chủ đích.
2. Phân biệt **source of truth**, **read-only derivation**, **writable state theo ý định người dùng** và **external side effect**.
3. Giải thích vì sao `effect(() => target.set(source()))` có thể tạo state lệch, feedback loop, render thừa hoặc hành vi khó kiểm thử.
4. Dùng `computed()` cho lọc, sắp xếp, đếm, tổng tiền minh họa, nhãn và permission được suy ra.
5. Dùng `linkedSignal()` khi state vừa phụ thuộc một nguồn vừa cần **set/update** hợp lệ, như lựa chọn sản phẩm.
6. Viết logic reset/preserve selection với `linkedSignal({source,computation})` và previous value.
7. Không lạm dụng `linkedSignal` để tạo hai writable owners đồng bộ hai chiều cho cùng một dữ kiện.
8. Phân biệt dữ liệu **thực sự độc lập** với dữ liệu chỉ có thể tính lại từ state khác.
9. Dùng `input()`, Signals từ Store và computed selectors theo luồng một chiều, không “mirror” bằng effect.
10. Tránh side effects bên trong `computed`, kể cả HTTP, logging và mutation.
11. Nhận diện dependency động, equality/mutation, `untracked` và các giới hạn của việc đọc state trong callback async.
12. Dùng đúng `effect` cho localStorage, SDK imperative, analytics có contract và resource teardown.
13. Thay chain `Signal → effect → Subject/Store → effect → Signal` bằng một owner và projections rõ ràng.
14. Thiết kế HTTP search `switchMap`/`toSignal` và stale guard thay vì dùng effect viết một “state kết quả dẫn xuất” tùy tiện.
15. Kiểm thử pure computed/linkedSignal, DOM, effect port và cancellation mà không phụ thuộc `sleep` hoặc số lần chạy nội bộ.
16. Phân tích timeline A/B, selection reset, lỗi API và auth switch; đưa ra giải pháp theo từng lớp.
17. Nhận diện khi nào một side effect thật sự phải phát theo **mỗi command** chứ không theo giá trị Signal mới nhất.
18. Áp dụng checklist refactor và viết bài giải có thể kiểm chứng bằng trạng thái cuối.

## 2. Bốn khái niệm cần tách từ đầu

| Loại dữ liệu/hành vi | Ý nghĩa | Ví dụ | Công cụ chính |
| --- | --- | --- | --- |
| **Nguồn sự thật** | Được ghi bởi owner/command rõ ràng | `products` từ API, `query` đã commit, `onlyInStock` | Writable `signal`, Store reducer, FormControl |
| **Dữ liệu dẫn xuất** | Xác định hoàn toàn từ nguồn khác | `visibleProducts`, `count`, `totalShownVnd`, `canCheckout` | `computed`, NgRx selector |
| **State vừa phụ thuộc nguồn vừa có thể chỉnh** | Có giá trị mặc định/reset khi nguồn đổi nhưng nhận lựa chọn user | `selectedProductId` | `linkedSignal` hoặc state machine/command |
| **Tác động ra hệ ngoài** | Làm việc với API không phải Signal | storage, chart, event listener, log | `effect`, `afterRenderEffect`, Event/Effect owner, port |

Câu hỏi phân loại quan trọng: **Nếu xóa trường state đang có, ta có tính lại chính xác giá trị hiện hành chỉ từ những nguồn khác không?** Nếu câu trả lời là “có” và không có user override riêng, rất có thể nó phải là `computed`, không phải writable Signal được effect chép sang.

### 2.1. Một nguồn, nhiều phép chiếu

```mermaid
flowchart TD
  SERVER["HTTP success: products[]"] --> SOURCE["products Signal / Store"]
  UI["User intent: query, sort, onlyInStock"] --> SOURCE2["Filter Signals"]
  SOURCE --> DERIVED["computed visibleProducts"]
  SOURCE2 --> DERIVED
  DERIVED --> COUNT["computed visibleCount"]
  DERIVED --> SUM["computed totalShownVnd"]
  DERIVED --> SEL["linkedSignal selectedId"]
  SEL --> DETAIL["computed selectedProduct"]
  DERIVED --> TEMPLATE["Template / DOM"]
  DETAIL --> TEMPLATE
```

`visibleProducts`, `visibleCount` và `totalShownVnd` không cần writable setter riêng. `selectedId` là trường hợp đặc biệt: người dùng có thể chọn sản phẩm khác, nhưng khi danh sách hợp lệ đổi, lựa chọn phải được kiểm tra/reset.

### 2.2. Anti-pattern tạo thêm owner không cần thiết

```mermaid
flowchart LR
  A["source: products/query"] --> E1["effect copy"]
  E1 --> B["writable filteredProducts"]
  B --> E2["effect copy"]
  E2 --> C["writable itemCount"]
  B --> S["another setter"]
  S --> E1
  C --> T["Template"]
```

Mỗi bản sao làm tăng số trạng thái phải giữ nhất quán. Nếu template có thể đọc ở khoảng giữa các bước, hoặc một effect khác đọc lại bản sao, kết quả có thể thay đổi theo lịch và thứ tự điều phối thay vì quan hệ dữ liệu.

## 3. Vì sao `effect` sao chép state là một anti-pattern?

### 3.1. “State trung gian” có thể lệch

Tưởng tượng `query='angular'`, `filteredProducts` đang chứa P-101. User đổi query thành `rxjs`:

```text
t0    query.set('rxjs')
t0+   query() đã là 'rxjs'
t0+   filteredProducts() có thể vẫn là [P-101]
tCD   Angular đồng bộ effect của component
tCD   effect tính lại, filteredProducts.set([P-202])
tCD+  UI đọc bản sao mới nếu lịch CD phù hợp
```

Đây là một **cửa sổ lệch** giữa nguồn và bản sao. Angular có thể batch/re-run các effects trong một đợt synchronization, và view effect có các bảo đảm riêng; không được tuyên bố “mỗi lần set chắc chắn UI sai một frame”. Điều đúng cần nhớ là **bản sao không còn một phép tính thuần tại thời điểm đọc**, nên những consumer đọc nó ngoài template (validator, event handler, test, reducer bridge) có thể thấy trạng thái cũ.

Với `computed(() => filter(query(), products()))`, đọc dẫn xuất sau `query.set(...)` phản ánh dependency mới ngay khi được truy vấn; không có một writable copy đợi effect.

### 3.2. Bản sao có thể bị ghi bởi bên thứ hai

```ts
// Anti-pattern mở cửa cho nơi khác làm lệch state.
this.filteredProducts.set([]); // "Reset nhanh" từ một handler.
this.query.set('angular');      // Effect sau đó lại ghi đè.
```

Bây giờ hành vi phụ thuộc việc “reset” có được coi là command hợp lệ không, effect chạy khi nào, và mảng rỗng giữ bao lâu. Nếu muốn biểu diễn **đang tải** hoặc **chưa có kết quả**, hãy mô hình hóa chúng là trạng thái có ý nghĩa (`idle/loading/success/error`), không xóa một bản sao derived vô căn cứ.

### 3.3. Vòng phản hồi có thể tự xuất hiện

```ts
// PHẢN VÍ DỤ — không dùng trong production.
effect(() => {
  filtered.set(filter(products(), query()));
});

effect(() => {
  if (filtered().length === 0) {
    query.set('');
  }
});
```

Effect 1 đọc `query` và ghi `filtered`; Effect 2 đọc `filtered` và ghi lại `query`. Đây là **vòng phản hồi giữa hai nguồn writable**. Tùy equality/guards, vòng có thể tự chấm dứt, chạy thêm đợt synchronization hoặc gây lỗi/cycles. Angular documentation cảnh báo không dùng effects để lan truyền state vì có thể gây vòng cập nhật, render thừa và lỗi change detection. Không nên “chữa” bằng cách thêm `untracked` bừa bãi để ẩn dependency thật.

### 3.4. Lazy computed và số lần effect là hai ngữ nghĩa khác

`computed` tính khi được đọc, memoize và track dependencies động. `effect` là consumer có side effect, được Angular scheduling trong change detection; một hay nhiều lần chạy của nó không tạo hợp đồng “mỗi `set` có đúng một event”. Nếu sản phẩm cần ghi log mỗi click, dùng **command stream**; nếu cần giá trị hiện hành, dùng **state/derived value**.

### 3.5. Test trở nên giòn hơn

Một bài test kiểu:

```ts
source.set(newValue);
await new Promise(r => setTimeout(r, 50));
expect(copy()).toEqual(expected);
expect(effectSpy).toHaveBeenCalledTimes(2);
```

đang kiểm lịch chạy nội bộ và thời gian máy, không kiểm mô hình. Thay bằng pure computed assertion đồng bộ hoặc Angular `fixture.whenStable()` khi xác minh template/side effect ngoài.

## 4. Tình huống xuyên suốt: catalog và bộ dữ kiện

Các ví dụ dùng đúng ba sản phẩm minh họa:

| ID | Tên | Giá hiển thị (VND) | Stock |
| --- | --- | ---: | ---: |
| P-101 | Angular Signals | 180.000 | 5 |
| P-202 | RxJS Operators | 230.000 | 0 |
| P-303 | NgRx Patterns | 260.000 | 2 |

Quy tắc:

- Ban đầu `query=''`, `onlyInStock=false`, `sort='name'`.
- Chỉ còn hàng nghĩa `stock > 0`.
- `sort='name'` xếp theo tên: P-101, P-303, P-202.
- `sort='priceDesc'` xếp theo giá giảm: P-303, P-202, P-101 trước khi lọc.
- Lọc còn hàng, giá giảm: P-303 rồi P-101.
- `query='rxjs'` trả P-202 nếu không bật lọc tồn kho; nếu bật lọc thì không có sản phẩm phù hợp.
- Query chuẩn hóa `trim().toLocaleLowerCase('vi')`; ví dụ chỉ dùng ASCII.
- `selectedId` mặc định là ID đầu tiên trong danh sách đang hiển thị; user được chọn một ID hợp lệ; khi danh sách đổi, giữ lựa chọn nếu còn, nếu không chọn ID đầu tiên, danh sách rỗng chọn `null`.

**Đơn giá hiển thị** của P-101 và P-303 cộng là **440.000 VND**; của cả ba là **670.000 VND**. Đây chỉ là phép tính trên danh sách, không phải tổng giỏ hàng/receipt. Backend phải xác nhận lại giá, thuế, tồn kho, quyền và các khoản điều chỉnh khi giao dịch.

## 5. Model đúng: một nguồn và `computed` dẫn xuất

### 5.1. Mô hình typed, không cần DI

```ts
// catalog-model.ts
import {
  computed,
  linkedSignal,
  signal
} from '@angular/core';

export interface Product {
  readonly id: string;
  readonly name: string;
  readonly priceVnd: number;
  readonly stock: number;
}

export type SortMode = 'name' | 'priceDesc';

export const PRODUCTS: readonly Product[] = [
  {
    id: 'P-101',
    name: 'Angular Signals',
    priceVnd: 180_000,
    stock: 5
  },
  {
    id: 'P-202',
    name: 'RxJS Operators',
    priceVnd: 230_000,
    stock: 0
  },
  {
    id: 'P-303',
    name: 'NgRx Patterns',
    priceVnd: 260_000,
    stock: 2
  }
];

export function normalizeQuery(raw: string): string {
  return raw.trim().replace(/\s+/g, ' ')
    .toLocaleLowerCase('vi');
}

export class CatalogModel {
  private readonly _products =
    signal<readonly Product[]>([...PRODUCTS]);

  readonly products = this._products.asReadonly();
  readonly query = signal('');
  readonly onlyInStock = signal(false);
  readonly sort = signal<SortMode>('name');

  readonly visible = computed<readonly Product[]>(() => {
    const query = normalizeQuery(this.query());
    const onlyStocked = this.onlyInStock();
    const mode = this.sort();

    const result = this.products().filter(product => {
      const matchesName = normalizeQuery(
        product.name
      ).includes(query);

      return matchesName &&
        (!onlyStocked || product.stock > 0);
    });

    return [...result].sort((a, b) =>
      mode === 'priceDesc'
        ? b.priceVnd - a.priceVnd
        : a.name.localeCompare(b.name)
    );
  });

  readonly visibleCount = computed(() =>
    this.visible().length
  );

  readonly totalShownVnd = computed(() =>
    this.visible().reduce(
      (total, p) => total + p.priceVnd,
      0
    )
  );

  // Selection có thể user set, nhưng phải hợp lệ khi
  // 'visible' thay đổi: linkedSignal là công cụ thích hợp.
  readonly selectedId = linkedSignal<
    readonly Product[],
    string | null
  >({
    source: this.visible,
    computation: (items, previous) => {
      const last = previous?.value;

      if (
        last !== null &&
        last !== undefined &&
        items.some(item => item.id === last)
      ) {
        return last;
      }

      return items[0]?.id ?? null;
    }
  });

  readonly selectedProduct = computed(() => {
    const id = this.selectedId();
    return this.visible().find(item => item.id === id) ?? null;
  });

  readonly canAddSelectedToCart = computed(() => {
    const product = this.selectedProduct();
    return product !== null && product.stock > 0;
  });

  updateProducts(rows: readonly Product[]): void {
    // Bảo vệ nguồn khỏi accidental reference sharing.
    this._products.set([...rows]);
  }

  chooseProduct(id: string): void {
    if (!this.visible().some(item => item.id === id)) {
      return;
    }

    this.selectedId.set(id);
  }

  clearFilters(): void {
    this.query.set('');
    this.onlyInStock.set(false);
    this.sort.set('name');
  }
}
```

### 5.2. Vai trò của từng thuộc tính

| Thuộc tính | Được ghi bởi | Có cần writable copy khác? |
| --- | --- | --- |
| `_products` | API success/command update source | Không |
| `query` | Người dùng nhập hoặc Router committed query | Không; nếu URL là owner thì Signal phải là projection |
| `onlyInStock`, `sort` | UI intent | Không |
| `visible` | `computed` từ products + filters | Không |
| `visibleCount` | `computed` từ visible | Không |
| `totalShownVnd` | `computed` từ visible | Không |
| `selectedId` | User selection, tự reset hợp lệ theo visible | `linkedSignal` có mục đích |
| `selectedProduct` | `computed` từ visible + selectedId | Không |
| `canAddSelectedToCart` | `computed` từ selected product | Không |

### 5.3. Kiểm chứng đồng bộ không cần `effect`

```ts
// catalog-model.spec.ts
import { CatalogModel } from './catalog-model';

it('lọc/sort/tổng giá đều theo nguồn hiện hành', () => {
  const model = new CatalogModel();

  expect(model.visible().map(p => p.id)).toEqual([
    'P-101',
    'P-303',
    'P-202'
  ]);
  expect(model.visibleCount()).toBe(3);
  expect(model.totalShownVnd()).toBe(670_000);

  model.onlyInStock.set(true);
  model.sort.set('priceDesc');

  expect(model.visible().map(p => p.id)).toEqual([
    'P-303',
    'P-101'
  ]);
  expect(model.visibleCount()).toBe(2);
  expect(model.totalShownVnd()).toBe(440_000);
});
```

Test này không có `sleep`, `TestBed` hay spy đếm lượt tính `computed`. Các assertion bám vào state nghiệp vụ cuối.

### 5.4. Không mutate nguồn tại chỗ

```ts
// PHẢN VÍ DỤ:
model.products()[0].stock = 0;

// Với signal giữ cùng reference và không set/update,
// việc mutate sâu có thể KHÔNG thông báo cho computed.
```

Trong ví dụ `Product.stock` readonly nên TypeScript đã ngăn gán nếu không ép kiểu. Với dữ liệu thực từ API, đừng cast `as any` để mutate: dùng `updateProducts` với mảng/object mới hoặc model immutable, và test reactivity qua `visible()`/DOM. `asReadonly()` giới hạn setter, **không deep-freeze object**.

## 6. `linkedSignal`: lựa chọn vừa phụ thuộc nguồn vừa do user chỉnh

Với `visibleProducts`, `computed` đủ vì người dùng không sửa danh sách đã lọc. Với `selectedProductId`, họ **có quyền chọn**, nhưng ID đã chọn phải còn hợp lệ khi danh sách đổi. Đây là bài toán của `linkedSignal`.

### 6.1. Vì sao reset selection bằng effect không lý tưởng?

```ts
// PHẢN VÍ DỤ:
readonly selectedId = signal<string | null>(null);

constructor() {
  effect(() => {
    const items = this.visible();

    if (!items.some(item => item.id === this.selectedId())) {
      this.selectedId.set(items[0]?.id ?? null);
    }
  });
}
```

Effect vừa đọc `visible`, vừa đọc/ghi `selectedId`. Nó dùng một tác động bất đồng bộ theo lịch Angular để mô phỏng **quy tắc reset**, khiến một event handler có thể đọc selection chưa hợp lệ trước khi effect đồng bộ. Nếu có hai effects điều chỉnh selection, thứ tự ghi còn khó đoán hơn.

### 6.2. Viết lại bằng `linkedSignal`

Trong `CatalogModel` mục 5:

```ts
readonly selectedId = linkedSignal<
  readonly Product[],
  string | null
>({
  source: this.visible,
  computation: (items, previous) => {
    const last = previous?.value;

    if (
      last !== null &&
      last !== undefined &&
      items.some(item => item.id === last)
    ) {
      return last;
    }

    return items[0]?.id ?? null;
  }
});
```

`source` là tập choices hợp lệ. `previous?.value` giúp giữ lựa chọn nếu vẫn có trong source. Nếu không còn, lựa chọn về ID đầu tiên; danh sách rỗng chọn `null`. Người dùng chọn bằng `selectedId.set(id)` thông qua method có validation. **Đây không phải bản sao writable của `visible`**, mà là một state có ý nghĩa riêng, vừa derived vừa manual.

### 6.3. Test preserve và reset đồng bộ

```ts
import { CatalogModel } from './catalog-model';

it('giữ lựa chọn hợp lệ và reset khi nguồn đổi', () => {
  const model = new CatalogModel();

  expect(model.selectedId()).toBe('P-101');

  model.chooseProduct('P-303');
  expect(model.selectedId()).toBe('P-303');

  model.onlyInStock.set(true);
  expect(model.selectedId()).toBe('P-303');

  model.query.set('angular');
  expect(model.visible().map(p => p.id)).toEqual(['P-101']);
  expect(model.selectedId()).toBe('P-101');

  model.query.set('not-found');
  expect(model.visible()).toEqual([]);
  expect(model.selectedId()).toBeNull();

  model.query.set('');
  expect(model.selectedId()).toBe('P-101');
});

it('không chọn sản phẩm đã bị filter loại', () => {
  const model = new CatalogModel();

  model.onlyInStock.set(true);
  model.chooseProduct('P-202');

  expect(model.selectedId()).toBe('P-101');
});
```

Không cần `sleep` hoặc fixture: đây là quan hệ Signals đồng bộ. Test chứng minh **hành vi chọn** thay vì đếm computation đã chạy mấy lượt.

### 6.4. Không biến mọi writable state thành `linkedSignal`

Một FormControl đang soạn query **chưa submit** là draft state có nghĩa khác với committed query của Router. Nếu draft phải giữ nguyên khi nguồn đổi, không dùng linkedSignal reset nó vô điều kiện. Nếu product yêu cầu một lựa chọn reset theo source, linkedSignal phù hợp; nếu không, cần state machine/command và chính sách rõ.

Angular phiên bản mới có overload `linkedSignal` với `set` custom để **write-through** về nguồn canonical (ví dụ quy đổi Fahrenheit/Celsius). Đây là facade có contract, không phải hai writable copies độc lập. Kiểm tra Angular version và test chuyển đổi nếu dùng overload ấy.

## 7. Khi nào `computed`, writable state hay `linkedSignal`?

### 7.1. Cây quyết định

```mermaid
flowchart TD
  A["Giá trị suy ra hoàn toàn từ các sources khác?"] -->|Không| W["Writable source hoặc event owner"]
  A -->|Có| B{"Có override/selection user hợp lệ?"}
  B -->|Không| C["computed() / NgRx selector"]
  B -->|Có| D{"Override phụ thuộc/reset khi nguồn đổi?"}
  D -->|Có| L["linkedSignal() hoặc state machine"]
  D -->|Không| S["Writable riêng nhưng nghĩa riêng: draft/override"]
  W --> X{"Cần tác động API ngoài reactive?"}
  X -->|Có| E["effect() / command owner / external port"]
  X -->|Không| F["Không cần effect"]
```

### 7.2. Bảng phân loại nhanh

| Nhu cầu | Anti-pattern | Thường nên làm |
| --- | --- | --- |
| Tên đầy đủ từ first/last | Effect set `fullName` | `computed` |
| Tổng giá quantity × unitPrice | Effect set `total` | `computed` |
| `canEdit` từ role/permissions | Effect copy boolean | Selector/`computed` |
| “Hết hàng” theo `stock` | Effect set label | Template/`computed` |
| Lọc/sort sản phẩm | Effect set writable array | `computed`/selector |
| Chọn item trong visible list | Effect kiểm rồi set selected ID | `linkedSignal` |
| Query form chưa commit | Effect ép form = URL liên tục | Draft và canonical intent tách nghĩa |
| HTTP loading/success/error | Effects chép mỗi field thành một writable source | Request state machine, `toSignal`/reducer |
| Theme đổi trong chart SDK | `computed(() => sdk.setTheme(...))` | `effect`/`afterRenderEffect` |
| Mỗi click thanh toán | Effect theo last-click Signal | Command/action stream và idempotency |
| WebSocket price event | Effect copy price tính từ nguồn khác | External event source + derived projection |

### 7.3. Cách chứng minh một writable field là cần thiết

Hãy điền câu: **“Trường này không thể tính hoàn toàn từ các source khác vì…”**. Ví dụ “draft do người dùng sửa chưa commit”, “manual override có lifetime riêng”, “kết quả HTTP có trạng thái bất đồng bộ”, “selected ID mang intent của user”. Nếu chỉ nói “template cần hiển thị”, đó **không** phải lý do để tạo writable copy.

## 8. `computed` phải thuần, không đẩy anti-pattern sang chỗ khác

### 8.1. Không ghi Signal khác trong computed

```ts
// PHẢN VÍ DỤ: có thể gây lỗi reactive context.
const subtotal = signal(0);

const total = computed(() => {
  subtotal.set(unitPrice() * quantity());
  return subtotal();
});
```

`computed` chỉ nên trả giá trị:

```ts
const total = computed(() =>
  unitPrice() * quantity()
);
```

Nếu số lượng/đơn giá đổi, cập nhật **source** từ command, để total được suy ra. Đừng dùng computation để ghi vào dependency graph đang chạy.

### 8.2. Không gửi HTTP/analytics trong computed

```ts
// PHẢN VÍ DỤ:
const visibleProducts = computed(() => {
  analytics.track('filter', filter());
  api.search(filter()).subscribe();
  return products().filter(p => p.stock > 0);
});
```

`computed` **lazy**: nếu không consumer đọc nó, analytics/HTTP có thể không chạy. Khi có nhiều consumers hoặc invalidations, side effects có thể chạy khác số user commands. Analytics cho **mỗi click** thuộc handler; HTTP thuộc RxJS/Effect command boundary có cancel/teardown.

### 8.3. Không mutate array nguồn trong computed

```ts
// SAI: sort() mutate mảng gốc.
const sortedInPlace = computed(() =>
  products().sort((a, b) => a.priceVnd - b.priceVnd)
);

// ĐÚNG: copy trước.
const sorted = computed(() =>
  [...products()].sort((a, b) => a.priceVnd - b.priceVnd)
);
```

`signal` mặc định dùng `Object.is` để quyết định thông báo thay đổi. Mutate lồng sâu có thể không invalidate cached computation. `asReadonly()` không deep-freeze, nên vẫn cần immutable updates.

### 8.4. Nhiều computed lồng nhau là hợp lệ

`visible → visibleCount → summary` là đồ thị derived thuần, không phải code smell nếu không vòng phụ thuộc. Angular memoize kết quả; không dùng effect để “cache” một derived value khi đã có computed. Nếu lo hiệu năng, profile với dữ liệu thực thay vì giả định nhiều computed luôn đắt.

## 9. Dynamic dependencies, equality và `untracked`

### 9.1. Dependency graph có nhánh động

```ts
import { signal, computed } from '@angular/core';

it('computed theo nhánh đang active', () => {
  const useSale = signal(false);
  const standardPrice = signal(200_000);
  const salePrice = signal(150_000);

  const displayed = computed(() =>
    useSale() ? salePrice() : standardPrice()
  );

  expect(displayed()).toBe(200_000);

  salePrice.set(140_000);
  expect(displayed()).toBe(200_000);

  useSale.set(true);
  expect(displayed()).toBe(140_000);

  standardPrice.set(250_000);
  expect(displayed()).toBe(140_000);
});
```

Angular chỉ theo dõi Signals được đọc trong lần computation hiện hành. Đừng dùng effect copy + `untracked` để cố “ngăn tính quá nhiều”; nếu source ảnh hưởng output, dependency phải được giữ.

### 9.2. Custom equality phải đúng ngữ nghĩa

```ts
const selectedProduct = signal<Product>(
  PRODUCTS[0],
  {
    equal: (a, b) => a.id === b.id
  }
);
```

Nếu UI hiển thị `stock/priceVnd`, so ID có thể bỏ qua thay đổi stock/price của cùng sản phẩm. Equality này hợp hơn cho **selected ID**, không cho cả record nếu các fields còn lại mang ý nghĩa. Khởi đầu với immutable source + equality mặc định, chỉ tối ưu sau khi có bằng chứng.

### 9.3. `untracked` dùng cho incidental reads, không “chữa” vòng

```ts
import { effect, untracked } from '@angular/core';

effect(() => {
  const id = currentUserId();

  // Logger có thể đọc Signals khác; những lần đọc ấy
  // không được trở thành dependency của effect này.
  untracked(() => logger.writeUserChange(id));
});
```

`untracked` ngăn thu thập dependency bên trong callback. Nó **không** biến writable copy thành derived, không tự xử lý race HTTP và không được dùng để che dependency có ý nghĩa.

### 9.4. Signal reads sau `await` không được track mặc định

```ts
// PHẢN VÍ DỤ:
effect(async () => {
  await sdk.ready();
  sdk.apply(theme()); // Read sau await không được track.
});
```

Reactive context chỉ active trong phần đồng bộ của effect. Nếu cần SDK async, đọc Signal trước boundary và cleanup rõ:

```ts
effect(onCleanup => {
  const value = theme();
  const controller = new AbortController();

  void sdk.applyAsync(value, controller.signal)
    .catch(error => {
      if (!controller.signal.aborted) {
        reportSdkError(error);
      }
    });

  onCleanup(() => controller.abort());
});
```

Đoạn này **phác họa interface SDK** hỗ trợ AbortSignal, không phải Angular API mặc định. `effect` hợp lý vì cập nhật **SDK imperative bên ngoài**, không sao chép derived state sang Signal. Nếu SDK không hỗ trợ abort, dùng request generation/ignore stale completion và tài liệu hóa giới hạn.

## 10. Refactor chuỗi bản sao thành đồ thị derived

### 10.1. Trước: nhiều writable mirrors

```ts
// PHẢN VÍ DỤ:
readonly filtered = signal<Product[]>([]);
readonly count = signal(0);
readonly summary = signal('');

constructor() {
  effect(() => {
    this.filtered.set(this.products().filter(
      p => p.stock > 0
    ));
  });
  effect(() => {
    this.count.set(this.filtered().length);
  });
  effect(() => {
    this.summary.set(
      'Có ' + this.count() + ' sản phẩm'
    );
  });
}
```

Từng effect lan truyền một bản sao; consumer có thể đọc các trạng thái trung gian không nhất quán. Thứ tự scheduling không phải contract nghiệp vụ.

### 10.2. Sau: chỉ có computed projections

```ts
readonly filtered = computed(() =>
  this.products().filter(p => p.stock > 0)
);
readonly count = computed(() => this.filtered().length);
readonly summary = computed(() =>
  'Có ' + this.count() + ' sản phẩm'
);
```

Đây là dependency graph có hướng và không vòng, không có các writable mirrors. Nếu user muốn reset filters, gọi method cập nhật source trực tiếp. Nếu cần một manual selection reset theo source, dùng `linkedSignal`.

### 10.3. Quy trình refactor an toàn

1. Liệt kê mọi source và mọi nơi `target.set/update` đang được gọi.
2. Nếu `target` suy ra thuần, viết `computed` và chuyển consumers sang Signal mới.
3. Xóa setter của derived target, không để hai implementations cùng ghi.
4. Nếu có setter có nghĩa nghiệp vụ, phân loại thành **command**, **draft**, **override** hay **selection**.
5. Đưa reset/preserve selection sang `linkedSignal` hoặc state machine.
6. Đưa dữ liệu bất đồng bộ sang request state owner (`loading/success/error`).
7. Đưa persistence/chart/analytics thực sang external port hoặc event owner.
8. Kiểm DOM, URL/Router, HTTP cancel và auth scope theo trách nhiệm mỗi tầng.
9. Đảm bảo teardown của subscriptions/effects cũ sau khi refactor.
10. Giữ nguyên business behavior bằng unit tests trên dữ liệu cụ thể.

## 11. Input, Router và form draft: tránh effect mirror hai chiều

### 11.1. InputSignal là nguồn reactive

```ts
// product-card.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  input
} from '@angular/core';
import { Product } from './catalog-model';

@Component({
  selector: 'app-product-card',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h3>{{ product().name }}</h3>
    <p>{{ availability() }}</p>
  `
})
export class ProductCardComponent {
  readonly product = input.required<Product>();

  readonly availability = computed(() =>
    this.product().stock > 0 ? 'Còn hàng' : 'Hết hàng'
  );
}
```

Không dùng effect copy `product()` sang một writable `currentProduct` nếu không có edit model riêng. Component test nên dùng `fixture.componentRef.setInput('product', value)` để thông báo cho OnPush/zoneless theo Angular.

### 11.2. URL phải là owner của committed query nếu có deep link

```ts
// Mảnh minh họa trong component/injection context:
import { ActivatedRoute } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import { computed, inject } from '@angular/core';
import { map } from 'rxjs';

const route = inject(ActivatedRoute);
const params = toSignal(
  route.queryParamMap.pipe(
    map(p => ({
      q: normalizeQuery(p.get('q') ?? ''),
      page: Math.max(1, Number(p.get('page') ?? 1) || 1)
    }))
  ),
  { initialValue: { q: '', page: 1 } }
);
const currentQuery = computed(() => params().q);
```

Đây là **fragment** cho ý tưởng Router → Observable → Signal → computed, không phải file component standalone hoàn chỉnh. Code thực cần query codec với giới hạn/validation chặt chẽ. Không cần `effect(() => localQuery.set(currentQuery()))` để sao chép. Nếu người dùng nhập **draft chưa submit**, draft là state khác nghĩa; có chính sách commit qua Router, Back/Forward và dirty form rõ.

### 11.3. Hai effects đối xứng là rủi ro feedback

```ts
// PHẢN VÍ DỤ:
effect(() => query.set(routeQuery()));
effect(() => {
  void router.navigate([], {
    queryParams: { q: query() }
  });
});
```

Một navigation Back có thể bị write-back phủ mất; nhiều redirects có thể tạo history spam. Dùng Router làm canonical committed query, user submit phát navigation command; nếu live search thì thiết kế debounce, replaceUrl, cancel policy và test Router riêng.

## 12. Trường hợp hợp lệ: `effect` đồng bộ API ngoài Signals

### 12.1. ThemePort là external imperative boundary

```ts
// theme.port.ts
import { InjectionToken } from '@angular/core';

export type Theme = 'light' | 'dark';

export interface ThemePort {
  apply(theme: Theme): void;
}

export const THEME_PORT = new InjectionToken<ThemePort>(
  'ThemePort'
);
```

```ts
// theme-panel.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  effect,
  inject,
  signal
} from '@angular/core';
import { THEME_PORT, Theme } from './theme.port';

@Component({
  selector: 'app-theme-panel',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button (click)="choose('dark')">Dark</button>
    <button (click)="choose('light')">Light</button>
    <p>Theme: {{ theme() }}</p>
  `
})
export class ThemePanelComponent {
  private readonly port = inject(THEME_PORT);
  readonly theme = signal<Theme>('light');

  constructor() {
    effect(() => this.port.apply(this.theme()));
  }

  choose(value: Theme): void {
    this.theme.set(value);
  }
}
```

Effect này **không tạo writable copy**. Nó đẩy giá trị theme hiện hành vào port bên ngoài không tự hiểu reactive Signals.

### 12.2. Test port theo output cuối

```ts
// theme-panel.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { THEME_PORT, Theme } from './theme.port';
import {
  ThemePanelComponent
} from './theme-panel.component';

it('port áp dụng lựa chọn cuối, không đếm lượt effect', async () => {
  const applied: Theme[] = [];
  TestBed.configureTestingModule({
    providers: [{
      provide: THEME_PORT,
      useValue: {
        apply: (t: Theme) => applied.push(t)
      }
    }]
  });

  const fixture = TestBed.createComponent(
    ThemePanelComponent
  );
  await fixture.whenStable();

  const panel = fixture.componentInstance;
  panel.choose('dark');
  panel.choose('light');
  panel.choose('dark');

  await fixture.whenStable();

  expect(panel.theme()).toBe('dark');
  expect(applied.at(-1)).toBe('dark');
  expect(
    fixture.nativeElement.querySelector('p')?.textContent
  ).toContain('Theme: dark');
});
```

Đừng assert `effectSpy` chạy đúng ba lần. Angular có thể coalesce updates. Nếu mỗi click phải gửi một **analytics event** riêng, phát từ handler/command stream và kiểm count theo contract, không dùng effect theo state làm event log.

### 12.3. LocalStorage cần policy hydration

Lưu preference `theme` vào storage là side effect hợp lệ khi **owner và thời điểm hydrate** được xác định rõ. Nếu effect ghi default `light` trước khi đọc persisted `dark`, có thể phá dữ liệu cũ. Dùng browser-only port (`isPlatformBrowser`, `try/catch`), runtime schema validation và hydrate read-only trước khi persist user changes. Không đọc `window.localStorage` ở module top level trong SSR. Test fake port: hydration không echo write; user commit mới write.

### 12.4. Canvas/chart cần biết lifecycle DOM

Nếu SDK cần DOM đã render, dùng `afterRenderEffect`/`afterNextRender` theo Angular phase/version thích hợp và có cleanup. Không đưa `canvas.draw(...)` vào `computed`, cũng không tạo một writable `chartDataCopy` chỉ để effect khác đọc. Giữ computed chart model và một imperative renderer bridge rõ ràng.

## 13. `effect(onCleanup)` đúng chỗ: subscription vào một nguồn ngoài

Một SDK cập nhật giá thị trường theo product ID là **nguồn dữ liệu thực sự mới**, không thể tính thuần từ `visibleProducts`. Vì vậy listener từ SDK và cleanup có ý nghĩa; tuy nhiên **giá đã nhận và giá dẫn xuất để hiển thị** vẫn phải được phân tách.

### 13.1. Port bên ngoài và component

```ts
// quote-feed.port.ts
import { InjectionToken } from '@angular/core';

export interface QuoteFeedPort {
  subscribe(
    productId: string,
    onQuote: (priceVnd: number) => void
  ): () => void;
}

export const QUOTE_FEED = new InjectionToken<QuoteFeedPort>(
  'QuoteFeed'
);
```

```ts
// quote-panel.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  signal
} from '@angular/core';
import { CatalogModel } from './catalog-model';
import { QUOTE_FEED } from './quote-feed.port';

interface Quote {
  readonly productId: string;
  readonly priceVnd: number;
}

@Component({
  selector: 'app-quote-panel',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p>Đang chọn: {{ model.selectedId() ?? 'không có' }}</p>
    <p id="quote">
      Giá live: {{ livePrice() ?? 'chưa có' }}
    </p>
  `
})
export class QuotePanelComponent {
  private readonly feed = inject(QUOTE_FEED);

  readonly model = new CatalogModel();

  // Quote này là dữ liệu nguồn từ SDK,
  // KHÔNG phải bản sao của computed visible().
  private readonly latestQuote = signal<Quote | null>(null);

  // Chỉ hiển thị quote thuộc lựa chọn hiện hành.
  readonly livePrice = computed(() => {
    const id = this.model.selectedId();
    const quote = this.latestQuote();
    return quote?.productId === id ? quote.priceVnd : null;
  });

  constructor() {
    effect(onCleanup => {
      const id = this.model.selectedId();
      if (id === null) return;

      const unsubscribe = this.feed.subscribe(
        id,
        priceVnd => {
          // SDK có thể phát callback trong lúc Angular
          // chưa kịp chạy effect cleanup sau selection đổi.
          if (this.model.selectedId() !== id) return;

          this.latestQuote.set({
            productId: id,
            priceVnd
          });
        }
      );

      onCleanup(unsubscribe);
    });
  }

  choose(id: string): void {
    this.model.chooseProduct(id);
  }
}
```

Ý nghĩa: effect chỉ **đăng ký/hủy tài nguyên ngoài** khi `selectedId` đổi. Callback của SDK nhận **dữ liệu mới** nên được phép cập nhật một Signal nguồn của riêng nó. `livePrice` chỉ là computed projection kiểm ID, không có effect nào chép `selectedId` sang Signal khác.

**Cần lưu ý về freshness:** Ví dụ đối chiếu ID nên một quote cũ của chính ID ấy có thể được hiển thị trở lại khi user chọn lại ID trước khi có quote mới. Nếu nghiệp vụ yêu cầu “mỗi lần chọn phải chờ quote mới”, thêm `selectionGeneration`/subscription epoch và cache TTL, so cả epoch trong derived value. Không coi cùng ID là bảo đảm cùng session/freshness.

### 13.2. Fake port để test cleanup bằng hành vi

```ts
// fake-quote-feed.ts
import { QuoteFeedPort } from './quote-feed.port';

export class FakeQuoteFeed implements QuoteFeedPort {
  private readonly listeners = new Map<
    string,
    Set<(priceVnd: number) => void>
  >();

  subscribe(
    productId: string,
    callback: (priceVnd: number) => void
  ): () => void {
    const callbacks = this.listeners.get(productId)
      ?? new Set<(priceVnd: number) => void>();

    callbacks.add(callback);
    this.listeners.set(productId, callbacks);

    return () => {
      callbacks.delete(callback);
      if (callbacks.size === 0) {
        this.listeners.delete(productId);
      }
    };
  }

  publish(productId: string, priceVnd: number): void {
    for (const callback of this.listeners.get(productId) ?? []) {
      callback(priceVnd);
    }
  }
}
```

```ts
// quote-panel.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { QUOTE_FEED } from './quote-feed.port';
import { FakeQuoteFeed } from './fake-quote-feed';
import { QuotePanelComponent } from './quote-panel.component';

it('chọn ID mới cleanup listener cũ', async () => {
  const feed = new FakeQuoteFeed();

  TestBed.configureTestingModule({
    providers: [{ provide: QUOTE_FEED, useValue: feed }]
  });

  const fixture = TestBed.createComponent(
    QuotePanelComponent
  );
  await fixture.whenStable();

  const panel = fixture.componentInstance;

  feed.publish('P-101', 180_000);
  expect(panel.livePrice()).toBe(180_000);

  panel.choose('P-303');
  await fixture.whenStable();

  feed.publish('P-101', 190_000);
  expect(panel.livePrice()).toBeNull();

  feed.publish('P-303', 260_000);
  expect(panel.livePrice()).toBe(260_000);

  fixture.destroy();

  feed.publish('P-303', 270_000);
  // Sau destroy không có listener mới ghi vào Signal.
  expect(panel.livePrice()).toBe(260_000);
});
```

Không assert effect callback chạy đúng hai lần. Hãy kiểm **không còn stale updates** và **resource teardown**. Nếu giả lập có thể phát callback đã queue sau unsubscribe, cần kiểm correlation/generation guard của callback ấy nữa.

### 13.3. Tránh dùng effect như một bộ điều phối event business

`effect` quan sát **giá trị state**; nhiều `signal.set` liên tiếp có thể được Angular gộp trước synchronization. Với “mỗi click Mua phát một command”, phát event trong handler/NgRx Action và kiểm đúng số accepted commands. Không mô phỏng mỗi click bằng `effect(() => api.buy(lastClicked()))`: Angular scheduling không cam kết một effect run cho mỗi event trung gian. Với POST, cần backend idempotency và receipt, không coi client event count là exactly-once transaction.

## 14. NgRx Store: dùng selector thay vì effect mirror

Một ứng dụng đã có NgRx Store thường có một **canonical owner**: reducer giữ dữ liệu và các query filters. Tạo thêm `signal(visibleProducts)` rồi trong component gọi effect `set(store.selectSignal(...))` chỉ khiến Store và component cạnh tranh khi state đổi.

### 14.1. Một reducer và các selectors thuần

```ts
// catalog-ui.store.ts
import {
  createActionGroup,
  createFeature,
  createReducer,
  createSelector,
  on,
  props
} from '@ngrx/store';
import {
  Product,
  PRODUCTS,
  normalizeQuery
} from './catalog-model';

interface CatalogUiState {
  readonly products: readonly Product[];
  readonly query: string;
  readonly onlyInStock: boolean;
}

const initialState: CatalogUiState = {
  products: PRODUCTS,
  query: '',
  onlyInStock: false
};

export const CatalogUiActions = createActionGroup({
  source: 'Catalog UI',
  events: {
    'Query Changed': props<{ query: string }>(),
    'Stock Filter Changed': props<{ enabled: boolean }>(),
    'Products Received': props<{
      rows: readonly Product[];
    }>()
  }
});

export const catalogUiReducer = createReducer(
  initialState,
  on(CatalogUiActions.queryChanged, (
    state,
    { query }
  ) => ({
    ...state,
    query
  })),
  on(CatalogUiActions.stockFilterChanged, (
    state,
    { enabled }
  ) => ({
    ...state,
    onlyInStock: enabled
  })),
  on(CatalogUiActions.productsReceived, (
    state,
    { rows }
  ) => ({
    ...state,
    products: [...rows]
  }))
);

export const catalogUiFeature = createFeature({
  name: 'catalogUi',
  reducer: catalogUiReducer
});

export const selectVisibleProducts = createSelector(
  catalogUiFeature.selectProducts,
  catalogUiFeature.selectQuery,
  catalogUiFeature.selectOnlyInStock,
  (products, query, onlyInStock) => {
    const q = normalizeQuery(query);

    return products.filter(product =>
      normalizeQuery(product.name).includes(q) &&
      (!onlyInStock || product.stock > 0)
    );
  }
);

export const selectVisibleCount = createSelector(
  selectVisibleProducts,
  products => products.length
);
```

Reducer sở hữu state; selectors là **pure projections**. Đừng ghi HTTP hoặc localStorage trong selector. `Products Received` ở ví dụ này là kết quả đã được owner chấp nhận; production có requestId/scope/generation nếu nguồn có thể đến muộn. Nếu app có entities normalized, dùng `@ngrx/entity` selectors rồi compose, không mirror vào array thứ hai.

### 14.2. Component đọc `selectSignal` thay vì effect copy

```ts
// catalog-page.component.ts
import { Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import {
  CatalogUiActions,
  selectVisibleProducts,
  selectVisibleCount
} from './catalog-ui.store';

@Component({
  selector: 'app-catalog-page',
  standalone: true,
  template: `
    <p id="count">{{ count() }} kết quả</p>
    @for (p of rows(); track p.id) {
      <p class="product">{{ p.name }}</p>
    }
  `
})
export class CatalogPageComponent {
  private readonly store = inject(Store);

  readonly rows = this.store.selectSignal(selectVisibleProducts);
  readonly count = this.store.selectSignal(selectVisibleCount);

  setQuery(query: string): void {
    this.store.dispatch(
      CatalogUiActions.queryChanged({ query })
    );
  }

  setStockFilter(enabled: boolean): void {
    this.store.dispatch(
      CatalogUiActions.stockFilterChanged({ enabled })
    );
  }
}
```

Không có `effect(() => this.rowsCopy.set(this.rows()))`. Store chỉ có một canonical filter/rows owner; template đọc Signal selector. Nếu component có form draft trước khi commit, draft giữ tên và lifecycle riêng; chỉ dispatch `Query Changed` khi user thực sự xác nhận.

### 14.3. Pure reducer/selector test

```ts
import {
  CatalogUiActions,
  catalogUiReducer,
  selectVisibleProducts
} from './catalog-ui.store';

it('selector phản ánh filter trong Store mới', () => {
  const initial = catalogUiReducer(undefined, {
    type: '@@INIT'
  });

  const filtered = catalogUiReducer(
    initial,
    CatalogUiActions.stockFilterChanged({
      enabled: true
    })
  );

  const result = selectVisibleProducts.projector(
    filtered.products,
    filtered.query,
    filtered.onlyInStock
  );

  expect(result.map(p => p.id)).toEqual([
    'P-101', 'P-303'
  ]);
  expect(filtered.onlyInStock).toBeTrue();
});
```

Một `createSelector` projector thuần có thể test mà không tạo NgRx Store thật. Với integration, `provideStore({ catalogUi: catalogUiReducer })` và `Store.selectSignal` kiểm DOM nếu cần. `provideMockStore` phù hợp consumer tests, nhưng dispatch vào MockStore **không** chứng minh reducer thật chạy.

## 15. NgRx SignalStore: `withComputed` thay cho `withMethods` mirror

### 15.1. Mô hình đúng

```ts
// catalog.signal-store.ts
import { computed } from '@angular/core';
import {
  patchState,
  signalStore,
  withComputed,
  withMethods,
  withState
} from '@ngrx/signals';
import {
  Product,
  PRODUCTS,
  normalizeQuery
} from './catalog-model';

interface CatalogUiState {
  readonly products: readonly Product[];
  readonly query: string;
  readonly onlyInStock: boolean;
}

export const CatalogSignalStore = signalStore(
  withState<CatalogUiState>({
    products: PRODUCTS,
    query: '',
    onlyInStock: false
  }),

  withComputed(({ products, query, onlyInStock }) => ({
    visible: computed(() => {
      const q = normalizeQuery(query());

      return products().filter(p =>
        normalizeQuery(p.name).includes(q) &&
        (!onlyInStock() || p.stock > 0)
      );
    })
  })),

  withMethods(store => ({
    setQuery(value: string): void {
      patchState(store, { query: value });
    },
    setOnlyInStock(enabled: boolean): void {
      patchState(store, { onlyInStock: enabled });
    },
    replaceProducts(rows: readonly Product[]): void {
      patchState(store, {
        products: [...rows]
      });
    }
  }))
);
```

- `withState` chứa **nguồn writable**.
- `withComputed` trả readonly derived Signals.
- `withMethods` nhận **lệnh ghi nguồn**; không cần method để cập nhật `visible`.
- Nếu dùng `rxMethod` cho HTTP, logic loading/success/error và cancellation có owner riêng, không dùng effect mirror một mảng visible.
- Với feature cùng loại trong NgRx Store và SignalStore, chọn một writable owner; component-local SignalStore có thể giữ draft/selection khác nghĩa, không phải bản sao đồng cấp của Store global.

### 15.2. Test theo public API

```ts
import { TestBed } from '@angular/core/testing';
import {
  CatalogSignalStore
} from './catalog.signal-store';

it('SignalStore derived tự cập nhật khi method đổi source', () => {
  TestBed.configureTestingModule({
    providers: [CatalogSignalStore]
  });

  const store = TestBed.inject(CatalogSignalStore);

  expect(store.visible().map(p => p.id)).toEqual([
    'P-101', 'P-303', 'P-202'
  ]);

  store.setOnlyInStock(true);
  expect(store.visible().map(p => p.id)).toEqual([
    'P-101', 'P-303'
  ]);

  store.setQuery('ngrx');
  expect(store.visible().map(p => p.id)).toEqual([
    'P-303'
  ]);
});
```

Không test số lượt `withComputed` chạy hoặc số lần `patchState` được gọi **nếu đó không phải contract bên ngoài**. Test đúng kết quả và xử lý state ownership theo lifecycle (component/route/root).

## 16. HTTP bất đồng bộ: không phải mọi thứ là derived từ query

`query` là input, nhưng **response HTTP** phụ thuộc mạng, quyền, thứ tự kết quả, lỗi và trạng thái tải. Không thể tính một mảng rows authoritative chỉ từ `query()`. Vì vậy cần một **async owner**, không chỉ `computed`.

### 16.1. Sai: effect “copy” query sang nhiều writable states

```ts
// PHẢN VÍ DỤ: bỏ qua các chi tiết hủy và session guard.
effect(() => {
  const q = this.query();
  this.loading.set(true);

  this.api.search(q).subscribe(rows => {
    this.results.set(rows);
    this.loading.set(false);
    this.count.set(rows.length);
  });
});
```

Những vấn đề chính: subscription chồng nhau, A có thể về sau B; thiếu error handler; `count` là bản sao dẫn xuất; không có teardown onCleanup, session guard hoặc loading state machine. Trong trường hợp HTTP mutation, client unsubscribe còn **không đồng nghĩa server rollback**.

### 16.2. API adapter typed

```ts
// search-api.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { Product } from './catalog-model';

@Injectable({ providedIn: 'root' })
export class SearchApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly Product[]> {
    return this.http.get<readonly Product[]>(
      '/api/catalog/search',
      { params: { q: query } }
    );
  }
}
```

`HttpClient.get<readonly Product[]>` chỉ là annotation TypeScript, không validate JSON thực tế. Production dùng parser/runtime schema ở API boundary, authz phía backend và phân loại lỗi transport/business.

### 16.3. Đúng: một request-state Observable, `toSignal` và computed projections

```ts
// search-page.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  Subject,
  catchError,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';
import {
  Product,
  normalizeQuery
} from './catalog-model';
import { SearchApi } from './search-api';

export type SearchState =
  | { readonly kind: 'idle' }
  | {
      readonly kind: 'loading';
      readonly query: string;
    }
  | {
      readonly kind: 'success';
      readonly query: string;
      readonly rows: readonly Product[];
    }
  | {
      readonly kind: 'error';
      readonly query: string;
    };

@Component({
  selector: 'app-search-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button (click)="search('angular')">Angular</button>
    <button (click)="search('rxjs')">RxJS</button>

    @if (state().kind === 'loading') {
      <p>Đang tải...</p>
    } @else if (state().kind === 'error') {
      <p role="alert">Không thể tìm kiếm.</p>
    } @else if (state().kind === 'success') {
      <p id="count">{{ resultCount() }} kết quả</p>
      @for (row of results(); track row.id) {
        <p class="item" [attr.data-id]="row.id">
          {{ row.name }}
        </p>
      }
    }
  `
})
export class SearchPageComponent {
  private readonly api = inject(SearchApi);
  private readonly searchCommands = new Subject<string>();

  readonly state = toSignal(
    this.searchCommands.pipe(
      map(normalizeQuery),
      distinctUntilChanged(),
      switchMap(query => {
        if (query.length === 0) {
          return of({
            kind: 'idle'
          } as SearchState);
        }

        return this.api.search(query).pipe(
          map((rows): SearchState => ({
            kind: 'success',
            query,
            rows
          })),
          startWith({
            kind: 'loading',
            query
          } as SearchState),
          catchError(() => of({
            kind: 'error',
            query
          } as SearchState))
        );
      })
    ),
    {
      initialValue: {
        kind: 'idle'
      } as SearchState
    }
  );

  // Không cần effect set một resultsCopy/countCopy.
  readonly results = computed<readonly Product[]>(() => {
    const state = this.state();
    return state.kind === 'success' ? state.rows : [];
  });

  readonly resultCount = computed(() =>
    this.results().length
  );

  search(query: string): void {
    this.searchCommands.next(query);
  }
}
```

`searchCommands` là **event/intent source**, `state` là **kết quả I/O có lifecycle**, còn `results` và `resultCount` là derived projections. `toSignal` subscribe trong injection context component và cleanup theo component lifetime. `switchMap` unsubscribe GET trước khi chuyển qua request mới; `catchError` nằm trong inner để các tìm kiếm sau lỗi vẫn hoạt động.

**Policy cần xác định:** `distinctUntilChanged` làm hai commands search cùng query liên tiếp chỉ xử lý một lần. Nếu UI có nút “Làm mới” dù query không đổi, tách `refreshRequested` hoặc đưa request ID vào command; không dùng effect ép một writable mirror “đổi” để kích hoạt retry.

### 16.4. Dữ liệu private, session và cache là một lớp bảo vệ khác

Nếu user đổi account/tenant trong khi GET đang pending, query giống nhau **không** có nghĩa kết quả thuộc cùng phiên. Với Store/shared cache, outcome cần correlation (`requestId,scopeKey,generation`), reducer từ chối stale result, auth coordinator clear private caches và Effect cancel request cũ. Một component-local `switchMap` chỉ bảo vệ **consumer của chính pipeline đó**, không chặn mọi producer khác ghi root Store. Backend tiếp tục kiểm authorization độc lập.

## 17. Kiểm thử HTTP không cần effect spy

### 17.1. Kiểm GET A bị cancel, chỉ B hiện trên DOM

```ts
// search-page.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { SearchPageComponent } from './search-page.component';

describe('SearchPageComponent', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  it('B hủy A, count là projection từ result B', async () => {
    const fixture = TestBed.createComponent(
      SearchPageComponent
    );
    const http = TestBed.inject(HttpTestingController);

    await fixture.whenStable();

    const page = fixture.componentInstance;
    page.search('angular');

    const reqA = http.expectOne(req =>
      req.method === 'GET' &&
      req.url === '/api/catalog/search' &&
      req.params.get('q') === 'angular'
    );

    page.search('rxjs');
    expect(reqA.cancelled).toBeTrue();

    const reqB = http.expectOne(req =>
      req.url === '/api/catalog/search' &&
      req.params.get('q') === 'rxjs'
    );

    reqB.flush([{
      id: 'P-202',
      name: 'RxJS Operators',
      priceVnd: 230_000,
      stock: 0
    }]);

    await fixture.whenStable();

    expect(page.resultCount()).toBe(1);
    expect(page.results().map(row => row.id))
      .toEqual(['P-202']);

    const ids = Array.from(
      fixture.nativeElement.querySelectorAll(
        '.item'
      ) as NodeListOf<HTMLElement>
    ).map(node => node.getAttribute('data-id'));

    expect(ids).toEqual(['P-202']);
    http.verify();
  });
});
```

Test này kiểm **teardown HTTP client** và **kết quả cuối trên state/DOM**. Nó không đo số lượt effect hoặc chờ thời gian thật. `TestRequest.cancelled` không chứng minh server đã dừng công việc; nếu đây là POST/PATCH, cần idempotency/transaction/receipt phía server.

### 17.2. Kiểm lỗi không biến thành success rỗng

```ts
it('HTTP 503 tạo error và lần search sau vẫn hoạt động', async () => {
  const fixture = TestBed.createComponent(
    SearchPageComponent
  );
  const http = TestBed.inject(HttpTestingController);
  const page = fixture.componentInstance;

  await fixture.whenStable();

  page.search('angular');
  http.expectOne(req =>
    req.params.get('q') === 'angular'
  ).flush(
    { message: 'Unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(page.state().kind).toBe('error');

  page.search('rxjs');
  http.expectOne(req =>
    req.params.get('q') === 'rxjs'
  ).flush([{
    id: 'P-202',
    name: 'RxJS Operators',
    priceVnd: 230_000,
    stock: 0
  }]);

  await fixture.whenStable();

  expect(page.state().kind).toBe('success');
  expect(page.resultCount()).toBe(1);
  http.verify();
});
```

Không coi `rows=[]` của HTTP failure là success empty. Một request-state union biểu diễn rõ `loading/success/error` và projection count chỉ dùng rows khi success.

### 17.3. `toObservable(signal)` không phải event log

Một cách khác để live search là `toObservable(querySignal).pipe(debounceTime(...),switchMap(...))`. `toObservable` được Angular scheduling qua effect, có thể gộp nhiều updates liên tiếp. Điều đó phù hợp cho **query state mới nhất**, nhưng không phù hợp nếu yêu cầu “mỗi click thanh toán phát một command”. Dùng Subject/Actions cho những events không được mất, và TestScheduler cho debounce/timeout; đừng viết thêm effect copy query sang một Subject rồi coi mọi `signal.set` chắc chắn là một event.

## 18. Test Angular DOM và computed chứ không đếm lượt render

### 18.1. Component đơn giản tiêu thụ `CatalogModel`

```ts
// stock-board.component.ts
import {
  ChangeDetectionStrategy,
  Component
} from '@angular/core';
import { CatalogModel } from './catalog-model';

@Component({
  selector: 'app-stock-board',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button (click)="model.onlyInStock.set(true)">
      Chỉ còn hàng
    </button>
    <button (click)="model.sort.set('priceDesc')">
      Giá giảm dần
    </button>

    <p id="count">{{ model.visibleCount() }} sản phẩm</p>
    @for (p of model.visible(); track p.id) {
      <p class="row" [attr.data-id]="p.id">
        {{ p.name }}
      </p>
    }
  `
})
export class StockBoardComponent {
  readonly model = new CatalogModel();
}
```

### 18.2. Test UI sau sự kiện thật

```ts
// stock-board.component.spec.ts
import { TestBed } from '@angular/core/testing';
import {
  StockBoardComponent
} from './stock-board.component';

it('click filters hiển thị đúng ID theo thứ tự', async () => {
  const fixture = TestBed.createComponent(
    StockBoardComponent
  );
  await fixture.whenStable();

  const buttons = Array.from(
    fixture.nativeElement.querySelectorAll(
      'button'
    ) as NodeListOf<HTMLButtonElement>
  );

  buttons[0].click();
  buttons[1].click();
  await fixture.whenStable();

  const ids = Array.from(
    fixture.nativeElement.querySelectorAll(
      '.row'
    ) as NodeListOf<HTMLElement>
  ).map(node => node.getAttribute('data-id'));

  expect(ids).toEqual(['P-303', 'P-101']);
  expect(
    fixture.nativeElement.querySelector('#count')
      ?.textContent
  ).toContain('2 sản phẩm');
});
```

Angular `fixture.whenStable()` đợi những cập nhật Angular đang theo dõi; nó không tự hoàn tất HTTP chưa `flush` hoặc Promise SDK chưa được điều khiển. Pure `computed` tests mục 5 có thể assert **ngay** sau `signal.set`; DOM/effect tests cần đồng bộ theo Angular. Không dùng `setTimeout(100)` hay `detectChanges()` lặp nhiều lần để che lỗi thiếu notification.

## 19. Các trường hợp không nên sửa bằng một effect khác

### 19.1. Derived state cần persistence/cache

Một giá trị derived có thể được **lưu tạm hoặc cache ở hệ ngoài**, nhưng persisted copy không được tự trở thành **writable owner ngang hàng**. Cần xác định cache key, version, TTL, partition theo user/tenant và invalidation. `computed`/NgRx selector đã có memoization cho derived value trong ứng dụng; việc `effect(() => cached.set(computedValue()))` chưa phải là một chính sách cache đúng.

### 19.2. Manual override khác derived copy

```ts
import { computed, signal } from '@angular/core';

type Theme = 'light' | 'dark';

const systemTheme = signal<Theme>('light');
const manualTheme = signal<Theme | null>(null);
const effectiveTheme = computed<Theme>(() =>
  manualTheme() ?? systemTheme()
);
```

Hai nguồn writable ở đây có **nghĩa khác nhau**: hệ thống đề xuất một theme, user có thể override. Khi người dùng chọn “Theo hệ thống”, gọi `manualTheme.set(null)`. `effectiveTheme` vẫn thuần dẫn xuất, không phải writable mirror cần một effect sao chép.

### 19.3. Reset theo command là transition, không là propagation

Nếu người dùng nhấn “Xóa bộ lọc”, handler gọi `model.clearFilters()` để cập nhật các sources có chủ đích. Trong NgRx, một action `FiltersReset` có thể thực hiện một reducer transition. Khác với đó, một effect theo dõi `query` rồi ghi `sort` hoặc `onlyInStock` không có command explicit có thể reset ngoài mong muốn khi user đi Back hoặc khi server hydrate query cũ.

### 19.4. Cache equality không được bỏ qua field có ý nghĩa

Nếu comparator coi hai arrays bằng nhau chỉ vì cùng `length`, đổi P-101 thành P-999 mà count không đổi sẽ làm stale UI. Nếu comparator trên Product chỉ so `id`, stock và price thay đổi có thể không notify. Chọn equality theo ngữ nghĩa; bắt đầu với immutable source và `Object.is`, profile trước khi tối ưu.

### 19.5. Subscription là source mới, không phải bản sao

Giá live được SDK phát vào `latestQuote` thực sự là một nguồn dữ liệu **không thể suy ra từ selectedId**. Effect đăng ký/cleanup listener là đúng. `livePrice` lại là computed từ quote + selectedId. Đây là ví dụ cho việc **không phải mọi Signal được cập nhật bởi callback ngoài đều là anti-pattern**: hãy kiểm nguồn dữ liệu thật và owner.

### 19.6. Tránh lạm dụng `untracked`

`untracked` chỉ thay cách Angular thu thập dependencies. Nó không sửa vòng `query→filteredCopy→query`, không cấp auth cho state và không làm Promise tự hủy. Khi code chỉ pass sau khi thêm `untracked` ở nhiều nơi, đó có thể là dấu hiệu dependency graph/owner đang sai.

### 19.7. User event ≠ state snapshot

`computed(total)` hoặc `effect(()=>analytics.track(quantity()))` không là ledger của từng click. Nếu người dùng nhấn “Mua” hai lần, business có thể cần hai commands và backend idempotency riêng. Dùng handler/Subject/NgRx Actions thay vì đếm `effect` đã chạy mấy lượt.

### 19.8. SSR và browser-only side effects

Một `computed` thuần thường có thể chạy trên server với inputs hợp lệ. Effect đụng storage, canvas/DOM hoặc SDK browser cần port/guard và lifecycle render phù hợp. Nếu hydrate trước/sau SSR có hai trạng thái ban đầu khác nhau, giải quyết bằng **thứ tự ưu tiên dữ liệu chính thức**, không tạo hai effects đồng bộ server↔client vô hạn.

## 20. Bảng review cho `effect(() => c.set(f(a(),b())))`

Khi gặp đoạn code:

```ts
effect(() => {
  const next = f(a(), b());
  c.set(next);
});
```

hãy trả lời:

1. Có thể bỏ `c` và đọc `computed(() => f(a(),b()))` mà không mất dữ liệu do user tự nhập hay async outcome không?
2. Ngoài effect, có handler khác cũng `c.set/update` không? Nếu có, ai sẽ thắng khi hai đường ghi cạnh tranh?
3. Nếu `a.set` xong, consumer cần `c` đúng **ngay cùng call stack** không? Nếu cần, effect mirror không đáp ứng chắc chắn.
4. Có vòng gián tiếp nào từ `c` quay về `a/b` không?
5. Test kiểm **giá trị cuối/hành vi ngoài** hay khóa số lần Angular effect chạy?
6. Nếu `c` có manual override, quy tắc reset/preserve đã được mô tả đủ để dùng `linkedSignal` chưa?
7. Nếu `c` là response HTTP, có async state machine/cancellation/session guard thay vì giả response là derived không?
8. Nếu cần persistence, side effect port có xử lý lỗi, hydration, SSR và cleanup không?

### 20.1. Ma trận owner

| Dữ liệu | Chủ sở hữu có quyền ghi | Phép chiếu | Tác động ngoài |
| --- | --- | --- | --- |
| Products | API success/Store reducer | `visible, count, total` | HTTP GET từ command |
| Query committed | Router hoặc Store theo policy | Filter predicates | Navigation do user commit |
| Query draft | FormControl/local Signal | Button disabled/validation | Không bắt buộc |
| Selection | `linkedSignal` hoặc reducer command | Selected product/canBuy | SDK subscription |
| Theme | User/system preference owners | Effective theme | Renderer/storage port |
| HTTP search | Request state owner | Result rows/count | HttpClient + cancellation |
| Account/tenant | Auth coordinator | Permissions/canView | Cache reset/authz server |
| Cart | Command/reducer | Subtotal/quantity label | Checkout command + receipt |

**Refactor an toàn:** tìm tất cả setter của bản sao. Nếu không có user intent riêng hoặc async source riêng, chuyển nó thành computed/selector. Nếu có setter, xác định rõ nó thuộc source nào, không giữ một mirror chỉ vì trong code cũ có nơi gọi `set`.

## 21. Bài thực hành: xác định sai lầm và viết lại

Sử dụng dữ kiện mục 4. **Mỗi ca độc lập**, không cộng kết quả của hai lượt tìm kiếm thay thế nhau như một hóa đơn.

### 21.1. Ca A — Timeline CatalogModel

| Mốc | Sự kiện |
| --- | --- |
| A0 | Tạo CatalogModel, query='', onlyInStock=false, sort=name |
| A1 | Chọn P-303 |
| A2 | onlyInStock=true |
| A3 | sort='priceDesc' |
| A4 | query='rxjs' (onlyInStock vẫn true) |
| A5 | onlyInStock=false (query vẫn rxjs) |
| A6 | query='' (sort vẫn priceDesc) |
| A7 | User chọn P-101, sau đó query='ngrx' |

Hãy trả lời:

1. A0 có những IDs nào theo thứ tự, count và tổng đơn giá hiển thị bao nhiêu?
2. A1–A3, selection có được giữ không, danh sách và tổng tiền thay đổi thế nào?
3. A4, vì sao không còn rows và selection thành `null`?
4. A5, sản phẩm nào xuất hiện, selection reset thế nào?
5. A6, sắp giá giảm và giữ selection theo rule `linkedSignal` thế nào?
6. A7, ID được chọn cuối cùng là gì?
7. Viết `canAddSelectedToCart` bằng computed, không dùng effect.
8. Viết pure unit test sau A3 và A4, không dùng sleep.

### 21.2. Ca B — Vòng phản hồi

```ts
// PHẢN VÍ DỤ:
effect(() => filteredCopy.set(
  products().filter(p =>
    normalizeQuery(p.name).includes(query())
  )
));

effect(() => {
  if (filteredCopy().length === 0) query.set('');
});
```

9. Chỉ ra vòng phụ thuộc trong hai effects.
10. Tại sao kết quả của `filteredCopy()` không được bảo đảm cập nhật cùng call stack sau `query.set`?
11. Nếu user search không có kết quả, effect tự reset query có thể phá UX như thế nào?
12. Viết lại bằng `computed` và một method `clearSearch()` explicit.
13. Dùng `untracked` thay code sai có giúp sửa nguồn sự thật không?

### 21.3. Ca C — HTTP A/B và logout

| Mốc | Sự kiện |
| --- | --- |
| C0 | Search angular → GET A pending |
| C1 | Search rxjs → GET B pending, `switchMap` unsubscribe A |
| C2 | B trả P-202 |
| C3 | Một producer khác dispatch outcome A [P-101] vào root Store |
| C4 | Logout A/gen3, login B/gen5 cùng query rxjs |

14. C1, `reqA.cancelled` phải là gì? Điều đó không chứng minh gì ở backend?
15. C2, state, resultCount, product ID hiển thị là gì?
16. C3, vì sao chỉ `switchMap` trong view chưa đủ, cần reducer guard fields nào?
17. C4, B có được reuse dữ liệu private A không?
18. `catchError` ở đâu để lỗi GET A không làm chết stream search B?

### 21.4. Ca D — External SDK và quote cleanup

| Mốc | Sự kiện |
| --- | --- |
| D0 | QuotePanel chọn P-101, chưa có quote |
| D1 | feed.publish(P-101,180000) |
| D2 | Chọn P-303, await Angular stable |
| D3 | feed.publish(P-101,190000) |
| D4 | feed.publish(P-303,260000) |
| D5 | Destroy component, feed.publish(P-303,270000) |

19. `livePrice` ở mỗi mốc là gì?
20. Vì sao effect trong QuotePanel hợp lệ dù bài cảnh báo dùng effect?
21. ID-only guard có đủ khi user chọn P-101→P-303→P-101 rất nhanh không? Cần metadata gì nếu policy đòi quote mới sau mỗi selection?
22. Test cleanup không dùng `sleep` bằng cách nào?

### 21.5. Ca E — NgRx và SignalStore

23. Khi Store đã sở hữu `products/query/onlyInStock`, vì sao component `rowsCopy=signal([])` + effect copy selector gây rủi ro?
24. `selectVisibleProducts.projector` trả IDs gì khi onlyInStock=true?
25. Trong SignalStore, phân loại field nào vào `withState`, field nào vào `withComputed`?
26. HTTP search effect/`rxMethod` nên giữ outcome ở đâu, và vì sao không patch `visible`?
27. Nếu form draft chưa submit, có cần push nó lên root Store ngay không?

### 21.6. Ca F — Theme và user events

28. System theme light, manual override null → effective theme gì? Manual dark rồi reset null thì thế nào?
29. Hai lần click Mua có phải hai `effect` callbacks không? Muốn audit đủ clicks thì làm gì?
30. Ba lần `counter.set(1);set(2);set(3)` trong một turn có bắt buộc effect chạy ba lần không?
31. Persist effect ghi default light trước khi hydrate dark có nguy cơ gì?
32. Renderer SDK cần DOM đã vẽ; Angular API nào có thể phù hợp?

### 21.7. Bài nộp tối thiểu

Cần một test pure `computed/linkedSignal`, một test DOM với `fixture.whenStable()`, một HTTP test với `HttpTestingController`, một fake SDK cleanup test, một pure NgRx selector/SignalStore test, một bảng phân biệt owner/derived/external side effect. Không dùng `sleep(100)` để suy ra một event sẽ không bao giờ tới; chủ động `req.flush`, `feed.publish` và dispatch stale outcomes.

## 22. Đáp án và giải thích dữ kiện

### 22.1. Ca A — Kết quả chính xác

| Mốc | Visible IDs theo thứ tự | Selected ID | Count | Tổng đơn giá (VND) |
| --- | --- | --- | ---: | ---: |
| A0 | P-101, P-303, P-202 | P-101 | 3 | 670.000 |
| A1 | P-101, P-303, P-202 | P-303 | 3 | 670.000 |
| A2 | P-101, P-303 | P-303 | 2 | 440.000 |
| A3 | P-303, P-101 | P-303 | 2 | 440.000 |
| A4 | *(rỗng)* | null | 0 | 0 |
| A5 | P-202 | P-202 | 1 | 230.000 |
| A6 | P-303, P-202, P-101 | P-202 | 3 | 670.000 |
| A7 | P-303 | P-303 | 1 | 260.000 |

A2 giữ P-303 vì stock2; A4 P-202 match `rxjs` nhưng stock0 nên bị lọc. A5 tắt lọc, linkedSignal chọn P-202. A6 mở rộng danh sách, P-202 vẫn hợp lệ nên giữ. A7 chọn P-101 rồi query `ngrx` khiến nó không còn hợp lệ, reset P-303. `canAddSelectedToCart` là computed trong model: có selected product và stock lớn hơn 0. Số tiền trên bảng là **phép cộng đơn giá hiển thị**, không phải hóa đơn.

### 22.2. Ca B — Không effect copy/feedback

Vòng là `query → effect1 → filteredCopy → effect2 → query`. Bản sao writable phụ thuộc lịch effect nên không có bảo đảm cập nhật cùng call stack. Tự reset input khi không có rows khiến user không thể xem “không có kết quả” và chỉnh query. Viết:

```ts
readonly filtered = computed(() =>
  products().filter(p =>
    normalizeQuery(p.name).includes(
      normalizeQuery(query())
    )
  )
);

clearSearch(): void {
  query.set('');
}
```

`untracked` chỉ thay tracking, không sửa quy tắc nghiệp vụ hoặc split-brain state.

### 22.3. Ca C — HTTP và session

C1 `reqA.cancelled===true` chứng minh client unsubscribe, không chứng minh backend rollback. C2 `SearchState.kind='success'`, rows `[P-202]`, `resultCount=1`. C3 root reducer kiểm `requestId, scopeKey, generation` và `viewId` khi view scoped; `switchMap` của một component không bảo vệ outcomes từ producers khác. C4 clear cache private A, không reuse cho B/gen5. `catchError` nằm trong **inner HTTP Observable** để outer command stream tiếp tục nhận search mới.

### 22.4. Ca D — Quote cleanup

| Mốc | `livePrice()` | Nguyên nhân |
| --- | ---: | --- |
| D0 | null | Chưa có quote |
| D1 | 180.000 | Feed P-101 phát |
| D2 | null | Selection P-303, quote cũ không còn đúng ID |
| D3 | null | Listener P-101 đã được cleanup |
| D4 | 260.000 | Feed P-303 phát |
| D5 | 260.000 | Component destroy hủy listener |

Effect ở đây quản lý resource của API **ngoài Signals**, không copy derived state. Nếu cần quote mới sau mỗi lần tái chọn ID cũ, dùng `selectionGeneration/subscriptionEpoch` kết hợp quote timestamp hoặc server revision; ID đơn thuần không đủ. Fake port chủ động phát event sau switch/destroy để chứng minh không còn ảnh hưởng, không sleep.

### 22.5. Ca E — NgRx/SignalStore

`rowsCopy` thừa writable owner nếu component đã đọc selector. Selector với onlyInStock=true trả P-101/P-303. `withState` giữ products/query/onlyInStock; `withComputed` giữ visible/count. HTTP giữ request state (`loading/success/error`) và cancellation ở Effect/`rxMethod` hay owner tương ứng; không patchState visible từ một computation khác. Draft chưa commit có thể local FormControl/Signal và chỉ dispatch lên Store khi user xác nhận.

### 22.6. Ca F — Theme và event log

`effectiveTheme` lần lượt light → dark → light, là computed. Hai clicks Mua là **hai intents**; phát events trong handler/Actions thay vì dựa vào số lượt effect theo state. Ba lần set trong một turn không bắt buộc ba effect runs. Persist default trước hydrate có thể ghi đè dark đã lưu; hydration/persistence phải có ordering. Chart cần DOM sau render cân nhắc `afterRenderEffect` hoặc `afterNextRender`, cleanup resource rõ ràng.

### 22.7. Tự đối chiếu bằng assertions ngắn

```ts
// Test pure Signal:
const model = new CatalogModel();
model.onlyInStock.set(true);
model.sort.set('priceDesc');
expect(model.visible().map(p => p.id))
  .toEqual(['P-303', 'P-101']);
expect(model.totalShownVnd()).toBe(440_000);

model.chooseProduct('P-303');
model.query.set('angular');
expect(model.selectedId()).toBe('P-101');

// Angular integration theo ví dụ ở mục 18:
// await fixture.whenStable();
// expect(displayedIds).toEqual(['P-303','P-101']);

// HTTP integration theo mục 17:
// const a = http.expectOne(...);
// page.search('rxjs');
// expect(a.cancelled).toBeTrue();
// http.expectOne(...).flush([P_202]);

// SDK cleanup theo mục 13:
// panel.choose('P-303');
// await fixture.whenStable();
// feed.publish('P-101', 190_000);
// expect(panel.livePrice()).toBeNull();
```

Các dòng `...` là **pseudocode tham chiếu**, không phải một test chạy nguyên khối. Code đầy đủ nằm ở những phần trước, mỗi test chỉ dựng đúng owner/dependency tương ứng.

### 22.8. Tiêu chí tự chấm

Bài đạt khi chỉ ra được feedback loop, thay mirrors bằng computed/linkedSignal đúng; giữ một owner cho Router/Store; có test selection reset, HTTP cancel và SDK teardown; không dùng custom equality bỏ mất dữ liệu; biết phân biệt async state machine với derived data; không lấy số lần effect hoặc giấc ngủ làm correctness oracle.

## 23. Những anti-pattern đi kèm và cách sửa

### 23.1. Coi `effect` là phiên bản writable của `computed`

`effect(() => target.set(derive(source())))` tạo một bản sao có lịch cập nhật riêng. **Sửa:** `readonly target = computed(() => derive(source()))`.

### 23.2. Tạo `filteredProducts` writable dù chỉ có một công thức filter

Sẽ có hai nguồn cần giữ đồng bộ. **Sửa:** một `products` owner, `computed visibleProducts`; filter inputs là sources khác nghĩa.

### 23.3. Hai effects ghi ngược nhau

`A → effect → B → effect → A` tạo vòng feedback và có thể phá Back/Forward/selection. **Sửa:** chọn một canonical owner, command chỉ ghi owner, projections readonly.

### 23.4. Đọc bản sao ngay sau source update rồi mong nó mới

`source.set(...)` đồng bộ, `effect` được Angular lên lịch. **Sửa:** đọc `computed` trực tiếp nếu cần dữ liệu dẫn xuất đúng ở thời điểm đọc.

### 23.5. Dùng `untracked` để che circular dependency

`untracked` thay dependency tracking, không giải quyết việc hai owners tranh quyền ghi. **Sửa:** bỏ mirror, thiết kế data flow một chiều.

### 23.6. Ghi state khác bên trong `computed`

Đánh mất tính thuần và có thể gặp lỗi trong reactive context. **Sửa:** computation trả giá trị; mutations thuộc commands/reducers.

### 23.7. Subscribe HTTP bên trong `computed`

Vì computed lazy/memoized, request không còn gắn với user intent rõ. **Sửa:** RxJS pipeline/NgRx Effect/rxMethod theo async state machine.

### 23.8. Subscribe HTTP trong effect mà không cleanup

Nhiều query có thể mở chồng GET, response A tới sau B. **Sửa:** command stream + `switchMap`/correct flattening operator; `takeUntilDestroyed` hoặc lifecycle owner rõ, reducer stale guard khi shared state.

### 23.9. Chỉ sao chép `count` sau khi response về

`count` không độc lập nếu luôn là `rows.length`. **Sửa:** `computed`/selector từ request state success rows, không giữ một writable count thứ hai.

### 23.10. Lưu `loading` và `error` bằng những effects ngầm đọc nhau

Có thể tạo tổ hợp `loading=true` và `success rows` sai nghĩa, hoặc lỗi cũ dính query mới. **Sửa:** một discriminated union request state, explicit events/transitions.

### 23.11. `linkedSignal` reset selection vô điều kiện

Nếu user vừa chọn P-303 nhưng source đổi sort (P-303 vẫn hợp lệ), reset về mục đầu sẽ phá intent. **Sửa:** dùng overload source/computation/previous và preserve khi còn ID.

### 23.12. Dùng `linkedSignal` cho một form draft cần giữ nguyên

Nếu source thay đổi, linkedSignal có thể reset dữ liệu user đang nhập. **Sửa:** draft/committed tách nghĩa và quy tắc reconcile rõ.

### 23.13. So equality chỉ theo length/ID dù giá và tồn kho có nghĩa

Có thể giữ stale UI. **Sửa:** immutable updates, equality dựa đúng các fields ảnh hưởng consumer.

### 23.14. Mutate mảng trong computed bằng `sort`

Làm thay đổi source reference mà không thông báo reactivity phù hợp. **Sửa:** `[...rows].sort(...)`, không mutate source.

### 23.15. Cho NgRx selector hoặc SignalStore computed thực hiện side effects

Projector có thể memoize/recompute theo consumer, không theo user event. **Sửa:** selector/`withComputed` thuần; Effects/method/port thực hiện side effects có owner.

### 23.16. SignalStore và NgRx Store cùng ghi một collection

Hai writable owners gây split-brain và reset/cache không nhất quán. **Sửa:** một owner canonical; component chỉ giữ draft/selection khác nghĩa hoặc đọc Store Signal.

### 23.17. Copy Router params vào Signal rồi effect ghi lại URL

Dễ làm navigation loop hoặc Back bị phủ. **Sửa:** Router là committed owner; input draft giữ riêng; user submit mới navigate.

### 23.18. Dùng Signal state như event log chính xác

Angular có thể coalesce effects/`toObservable` updates. **Sửa:** Subject/NgRx Action/handler cho từng business command phải được xử lý.

### 23.19. Dùng effect persist default trước hydration

Có thể ghi đè preference đã lưu. **Sửa:** hydrate read-only theo schema và priority, persist khi user thực sự commit hoặc sau policy initialization rõ.

### 23.20. Viết trực tiếp `window/localStorage` trong effect không SSR guard

SSR thiếu browser globals, storage có thể throw. **Sửa:** browser port, `isPlatformBrowser`, try/catch, fake port test, không nhúng secret.

### 23.21. Đếm lượt effect như số user clicks

Không có bảo đảm mỗi set là một callback run. **Sửa:** test user commands/output events, không test internal scheduling count.

### 23.22. Dùng `sleep(100)` để chờ effect, HTTP hoặc Promise

Mốc thời gian máy không xác nhận completion. **Sửa:** `fixture.whenStable()` cho Angular scheduling, `HttpTestingController.flush` cho HTTP, controlled Promise/`await` cho SDK và TestScheduler cho RxJS time operators.

### 23.23. Cho rằng `switchMap` cancel GET có nghĩa backend đã rollback

Client unsubscribe không bảo đảm server dừng xử lý mutation. **Sửa:** backend transaction/idempotency/receipt, state correlation guard và server authorization.

### 23.24. Cache result chung cho nhiều account không partition

Một query giống nhau dưới A và B có thể trả dữ liệu private khác nhau. **Sửa:** account/tenant/session-generation aware invalidation, backend authz và test switch account.

### 23.25. Mọi derived field đều phải nằm trong Store snapshot

Store giữ sources và business state; selector/computed suy ra fields để tránh cập nhật đồng bộ nhiều nơi. **Sửa:** chỉ persist derived field khi có một contract riêng, giải thích được version/source-of-truth và invalidation.

## 24. Checklist khi review một PR Angular Reactive

Trước khi đồng ý merge, hãy kiểm:

- **Nguồn:** Mỗi field có một canonical owner và lifecycle rõ chưa?
- **Dẫn xuất:** Nếu giá trị có công thức thuần từ state khác, đã dùng `computed` hoặc selector?
- **Selection:** Nếu user được quyền chọn, có rule preserve/reset và dùng `linkedSignal`/state machine đúng?
- **Writable duplicate:** Có field copy lại Store, InputSignal, Router hoặc Signal khác chỉ để hiển thị không?
- **Commands:** Những thay đổi đồng thời của nhiều sources có được biểu diễn bằng một user intent/reducer transition?
- **Feedback:** Có đường `A → effect → B → effect → A` không?
- **Purity:** `computed/selector` có HTTP, analytics, mutation array, navigation hoặc storage không?
- **Dynamic deps:** Các branches của computed có đọc đúng Signals cần theo dõi?
- **Equality:** Comparator có bỏ mất thay đổi tên/giá/stock quan trọng?
- **Immutability:** Có mutate object/array từ Signals hoặc Store tại chỗ không?
- **untracked:** Chỉ dùng cho incidental reads, không để che dependency bắt buộc?
- **Injection:** Effect và `toSignal` được tạo trong injection context hợp lệ?
- **Teardown:** Effect đăng ký listener, timer, SDK hoặc request có cleanup?
- **External effect:** Có thật sự đồng bộ với API ngoài reactive thay vì một Signal copy?
- **After render:** SDK DOM/canvas có dùng hook đúng thời điểm, không giả DOM đã ổn định?
- **Storage:** Có hydration/version/SSR/error policy, không echo writes từ external event?
- **Router:** Canonical committed query và draft khác nghĩa, Back/Forward không bị write-back?
- **NgRx:** Reducers/selectors thuần; component đọc `store.selectSignal` thay vì mirror?
- **SignalStore:** `withState` cho sources, `withComputed` cho derived, `withMethods/rxMethod` cho commands?
- **HTTP:** Request state có loading/success/error và đúng operator cancellation/concurrency?
- **Errors:** HTTP failure không bị coi là success empty; outer stream còn sống?
- **Auth:** Shared outcomes có correlation, cache private được reset khi session/tenant đổi?
- **Server:** Client cancel không được coi là authorization/rollback?
- **Tests pure:** Có test computed/linkedSignal ngay sau update, không sleep?
- **Tests Angular:** Có `fixture.whenStable()` khi kiểm DOM và `componentRef.setInput` cho inputs?
- **Tests I/O:** HTTP dùng `HttpTestingController`, SDK dùng fake port/deferred Promise?
- **Tests performance:** Không khóa một count của computed/effect thành correctness oracle?
- **Data:** Số liệu từng scenario được tính riêng, không cộng kết quả search khác phiên thành một hóa đơn?
- **Migration:** Đã xóa effect copy cũ, không để đường ghi cạnh tranh sau refactor?

## 25. Nguồn tham khảo chính thức và kết luận

### 25.1. Angular Signals

- [Angular — Signals overview: computed, lazy/memoization, dynamic dependencies](https://angular.dev/guide/signals).
- [Angular — Effects: appropriate side effects và cảnh báo propagation](https://angular.dev/guide/signals/effect).
- [Angular — Dependent state với linkedSignal](https://angular.dev/guide/signals/linked-signal).
- [Angular — linkedSignal API và các overload](https://angular.dev/api/core/linkedSignal).
- [Angular — Reactive context: signal writes trong computed](https://angular.dev/errors/NG0600).
- [Angular — Input signals](https://angular.dev/guide/components/inputs).
- [Angular — RxJS interop, toSignal và toObservable](https://angular.dev/ecosystem/rxjs-interop).
- [Angular — Side effects sau render](https://angular.dev/guide/components/dom-apis).
- [Angular — afterRenderEffect](https://angular.dev/api/core/afterRenderEffect).
- [Angular — Testing components](https://angular.dev/guide/testing/components-scenarios).
- [Angular — Zoneless](https://angular.dev/guide/zoneless).
- [Angular — HTTP testing](https://angular.dev/guide/http/testing).

### 25.2. RxJS và NgRx

- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap).
- [RxJS — catchError](https://rxjs.dev/api/operators/catchError).
- [RxJS — Marble testing](https://rxjs.dev/guide/testing/marble-testing).
- [NgRx — Store](https://ngrx.io/guide/store).
- [NgRx — Selectors](https://ngrx.io/guide/store/selectors).
- [NgRx — Effects](https://ngrx.io/guide/effects).
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store).
- [NgRx — SignalStore RxJS integration](https://ngrx.io/guide/signals/rxjs-integration).
- [NgRx — Store testing](https://ngrx.io/guide/store/testing).

### 25.3. Tổng kết

**Ghi nhớ:** `effect` không phải công cụ để lưu thêm một bản sao của dữ liệu đã suy ra được từ Signals khác. Với mối quan hệ thuần **source → derived**, dùng `computed` hoặc NgRx selector; khi **user có lựa chọn writable cần reset/preserve theo source**, cân nhắc `linkedSignal`; khi xuất hiện **tác động lên SDK/storage/DOM ngoài hệ reactive**, dùng effect hoặc lifecycle/command owner có cleanup phù hợp. HTTP response là **async source có trạng thái và cancellation**, không phải một computed thuần từ query. Hãy chọn **một nguồn sự thật**, kiểm kết quả quan sát được, phân biệt draft/command và state, và không dùng vòng effects để duy trì dữ liệu có thể tính trực tiếp.
