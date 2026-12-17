# Giữ state tối thiểu và suy ra thông tin còn lại

Trong **ANGULAR_REACTIVE_PROGRAMMING**, Angular có thể lưu dữ liệu đồng bộ bằng **Signals**, biểu diễn các tác vụ bất đồng bộ bằng **RxJS** và quản lý state dùng chung bằng **NgRx**. Nhưng trước khi chọn thư viện, cần trả lời câu hỏi nền tảng của chương **Thiết kế trạng thái**: **những thông tin nào thực sự cần được lưu, và những thông tin nào có thể suy ra một cách nhất quán từ dữ liệu đã có?**

Ví dụ, một giỏ hàng đã lưu các dòng sản phẩm cùng số lượng thì **tổng số lượng**, **tổng tiền** và **giỏ có rỗng không** thường là các giá trị dẫn xuất. Nếu lại lưu cả ba thành những writable state độc lập, mỗi lệnh thêm/xóa/đổi số lượng phải cập nhật bốn nơi. Chỉ cần bỏ sót một nơi, giao diện có thể hiển thị “3 sản phẩm” nhưng tổng tiền được tính theo hai sản phẩm.

Nguyên tắc của bài: **lưu lượng state nhỏ nhất đủ để mô tả sự thật nghiệp vụ và các lựa chọn độc lập; suy ra phần còn lại bằng các phép tính thuần**. “Tối thiểu” không có nghĩa nhồi mọi dữ liệu vào một object, hay từ chối lưu thông tin lịch sử thật sự cần thiết. Nó nghĩa là tránh những **bản sao ghi được** của cùng một sự thật.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **nguồn sự thật (source of truth)**, **state độc lập**, **state dẫn xuất (derived state)**, **event** và **cache**.
2. Nhận diện các field thừa như `total`, `isEmpty`, `selectedProduct`, `filteredItems` hay `canSubmit` khi chúng có thể tính từ dữ liệu nguồn.
3. Dùng `signal` cho state cần ghi, `computed` cho giá trị dẫn xuất, đồng thời bảo đảm tính thuần, immutability và dependency tracking.
4. Thiết kế một dịch vụ state có **private WritableSignal**, **public read-only Signal/`computed`** và các command có kiểm tra bất biến.
5. Dùng **discriminated union** để tránh những tổ hợp bất khả thi của `loading`, `error`, `data` khi xử lý HTTP bằng RxJS.
6. Phân biệt dữ liệu chỉ thuộc một component, state của URL/form, state server và state NgRx để không tạo thêm nguồn sự thật.
7. Kiểm thử công thức dẫn xuất, cập nhật bất biến, chuyển trạng thái bất đồng bộ và điều kiện hủy yêu cầu lỗi thời.

## 2. State độc lập khác state dẫn xuất

Giả sử một giao diện danh sách sản phẩm có:

```text
products      = [A, B, C, D]      ← dữ liệu nguồn
query         = "bàn"              ← lựa chọn độc lập của người dùng
sortDirection = "asc"              ← lựa chọn độc lập của người dùng
selectedId    = 3                  ← lựa chọn độc lập của người dùng

visibleProducts = filter(products, query)      ← suy ra
sortedProducts  = sort(visibleProducts, sort)  ← suy ra
visibleCount    = sortedProducts.length       ← suy ra
selectedProduct = find(products, selectedId)  ← suy ra
hasSelection    = selectedProduct != null     ← suy ra
```

Nếu `products`, `query`, `sortDirection` và `selectedId` đã có, việc lưu thêm writable state cho năm dòng bên dưới làm tăng số nơi cần đồng bộ nhưng **không bổ sung thông tin độc lập**.

### 2.1. Bốn câu hỏi trước khi tạo một writable state

1. **Thông tin này có được người dùng/hệ thống lựa chọn độc lập không?** Ví dụ query người dùng nhập, tab được chọn, ID đang xem.
2. **Có thể tính lại từ các state nguồn một cách xác định không?** Nếu có, ưu tiên `computed`/selector.
3. **Có phải dữ liệu trả từ backend hoặc một sự kiện có danh tính riêng không?** Nếu có, cần giữ nguồn/phiên bản/ACK đúng, không giả làm phép tính từ UI.
4. **Vòng đời của nó thuộc ai?** Component, form, route, feature, session hay server?

| Dữ liệu | Cần lưu riêng? | Lý do |
| --- | --- | --- |
| Danh sách sản phẩm do HTTP trả về | Có, trong read model/cache thích hợp | Không thể tái tạo response server chỉ từ bộ lọc. |
| Từ khóa đang nhập | Có | Là lựa chọn độc lập của người dùng. |
| Kết quả lọc tại client | Thường không | Tính được từ danh sách + query. |
| Số kết quả đã lọc | Không | Bằng độ dài kết quả lọc. |
| Product ID đang chọn | Có | Là một lựa chọn. |
| Object sản phẩm đang chọn | Thường không | Có thể tra từ ID và danh sách hiện hành. |
| Trạng thái hộp thoại mở/đóng | Có nếu thực sự do UI điều khiển | Không nhất thiết suy ra từ dữ liệu server. |
| Nút Lưu được bật không | Thường không | Có thể suy từ form validity, dirty, quyền và trạng thái đang lưu. |
| Bản ghi audit của từng thao tác | Có thể cần lưu như event | State cuối không xác định được mọi thao tác đã xảy ra. |

**Một giá trị suy ra không nhất thiết rẻ để tính.** Cân nhắc chi phí ở mục tối ưu hóa; trước hết hãy xác định quan hệ dữ liệu đúng.

## 3. Vì sao lưu state dẫn xuất dạng writable dễ sai?

### 3.1. Anti-pattern: ba nguồn sự thật cho một phép tính

```ts
import { signal } from '@angular/core';

const quantities = signal([2, 1]);
const totalQuantity = signal(3);
const isEmpty = signal(false);

function removeFirstLine(): void {
  quantities.update(list => list.slice(1));
  // Quên cập nhật totalQuantity và isEmpty.
}

removeFirstLine();
console.log(quantities());    // [1]
console.log(totalQuantity()); // 3 — SAI, phải là 1.
console.log(isEmpty());       // false: hiện vẫn đúng, nhưng có thể sai sau.
```

Mỗi command giờ có nghĩa vụ duy trì một **bất biến liên trường**:

```text
totalQuantity === sum(quantities)
isEmpty       === (totalQuantity === 0)
```

Việc “nhớ cập nhật tất cả field ở mọi nơi” không phải cơ chế bảo vệ vững chắc, nhất là khi ứng dụng có nhiều component, nhiều action và response HTTP đến không theo thứ tự.

### 3.2. Sửa bằng `computed`

```ts
import { computed, signal } from '@angular/core';

const quantities = signal<readonly number[]>([2, 1]);

const totalQuantity = computed(() =>
  quantities().reduce((sum, quantity) => sum + quantity, 0)
);
const isEmpty = computed(() => totalQuantity() === 0);

function removeFirstLine(): void {
  quantities.update(list => list.slice(1));
}

removeFirstLine();
console.log(totalQuantity()); // 1.
console.log(isEmpty());       // false.
```

Chỉ `quantities` cần ghi. `totalQuantity` và `isEmpty` trở thành các **công thức có thể đọc như Signal**; không có lệnh `totalQuantity.set(...)` để một component vô tình làm chúng lệch với dữ liệu gốc.

Đây là một kiểu **chuẩn hóa state**: lưu thông tin không thể suy ra, thay vì cất giữ cả thông tin lẫn những kết quả tính lại từ nó.

## 4. `computed`: phép tính thuần, lazy và có cache

`computed(() => expression)` tạo một Signal dẫn xuất. Angular theo dõi những Signal được **đọc trong lần tính hiện hành**, đánh dấu giá trị dẫn xuất cần được tính lại khi dependency thay đổi, và giữ kết quả để các lần đọc không phải tính lại vô điều kiện.

### 4.1. Ví dụ lọc, sắp xếp và đếm

```ts
import { computed, signal } from '@angular/core';

interface Product {
  readonly id: number;
  readonly name: string;
  readonly priceVnd: number;
}

type SortMode = 'name' | 'price';

const products = signal<readonly Product[]>([
  { id: 1, name: 'Bàn học', priceVnd: 500_000 },
  { id: 2, name: 'Ghế', priceVnd: 200_000 },
  { id: 3, name: 'Bàn ăn', priceVnd: 900_000 }
]);
const query = signal('');
const sortMode = signal<SortMode>('name');

const visibleProducts = computed(() => {
  const keyword = query().trim().toLocaleLowerCase('vi-VN');
  const matched = products().filter(product =>
    product.name.toLocaleLowerCase('vi-VN').includes(keyword)
  );

  return [...matched].sort((left, right) =>
    sortMode() === 'price'
      ? left.priceVnd - right.priceVnd
      : left.name.localeCompare(right.name, 'vi-VN')
  );
});

const visibleCount = computed(() => visibleProducts().length);

query.set('bàn');
console.log(visibleProducts().map(product => product.id)); // [3, 1] theo tên.
console.log(visibleCount()); // 2.

sortMode.set('price');
console.log(visibleProducts().map(product => product.id)); // [1, 3].
```

**Đừng sort mảng nguồn tại chỗ:** `products().sort(...)` có thể mutate array do các consumer khác đang dùng. Ví dụ tạo mảng mới bằng `[...matched].sort(...)`; bản thân `filter` đã tạo mảng mới nên spread ở đây còn giúp nhấn mạnh chủ đích không sửa state nguồn.

Lưu ý `localeCompare` có thể có thứ tự phụ thuộc locale/collation; bài minh họa sử dụng quy tắc sắp xếp client. Nếu backend cũng sort phân trang, **không được sort riêng từng trang** rồi coi đó là thứ tự toàn bộ dữ liệu — khi ấy sort là một **tham số truy vấn server**, không chỉ một computed ở client.

### 4.2. Lazy/memoized không đồng nghĩa “chạy ngay khi `set`”

`computed` thường chỉ tính khi được **đọc**, và có thể sử dụng kết quả đã lưu nếu các dependency không đổi. Vì vậy:

- `query.set('bàn')` không phải lời hứa callback của `visibleProducts` chạy đồng bộ ngay trong `set`.
- Đọc `visibleProducts()` khi cần mới là cách yêu cầu giá trị dẫn xuất hiện tại.
- `computed` **không phải event log** và không chạy cho từng thao tác ghi theo một hợp đồng notification.
- Không dùng số lần chạy của callback `computed` làm số lượt tương tác của người dùng.

Trong ví dụ kiểm tra memoization đôi khi người dạy tăng một biến đếm bên ngoài callback. Đó chỉ là **instrumentation kiểm thử**, không phải thiết kế production: một computed nghiệp vụ nên là **hàm thuần**, không ghi log giao dịch, gọi HTTP hay thay đổi một Signal khác.

### 4.3. Dependency động

```ts
import { computed, signal } from '@angular/core';

const showPrice = signal(false);
const priceVnd = signal(500_000);

const priceLabel = computed(() => {
  if (!showPrice()) return 'Đang ẩn giá';
  return priceVnd().toLocaleString('vi-VN') + ' ₫';
});
```

Khi `showPrice()` là `false`, callback **không đọc `priceVnd()`**, nên `priceVnd` không phải dependency của lần tính đó. Khi bật hiển thị, lần tính mới đọc giá và bắt đầu theo dõi nó. Hãy để dependency tự phản ánh nhánh logic hiện tại thay vì tạo thêm writable `priceLabel` và một effect “đồng bộ” thủ công.

### 4.4. Không dùng `computed` để thực hiện I/O

```ts
// KHÔNG NÊN:
const result = computed(() => {
  const keyword = query();
  return fetch('/api/search?q=' + encodeURIComponent(keyword));
});
```

Đoạn trên tạo Promise như một kết quả của `computed`, nhưng không có hợp đồng rõ về cancellation, loading/error hay việc Promise trả về muộn. Computed là nơi **suy ra giá trị đồng bộ**, không phải nơi điều phối tác vụ. Dùng RxJS/`toObservable`/`switchMap`/`toSignal` hoặc resource service được thiết kế phù hợp để sở hữu I/O.

## 5. Tối thiểu không có nghĩa chỉ một Signal cho cả ứng dụng

Mô hình state tốt thường có nhiều **nguồn độc lập**, mỗi nguồn có scope rõ:

```text
Backend                  → catalog products, server revision
URL / ActivatedRoute     → productId, page, filter cần deep link
FormControl/FormGroup    → input values, dirty, touched, validity
Component Signal         → modalOpen, selectedTab
Flow service Signal      → draft theo nhiều bước
NgRx Store               → shared domain state nếu thật sự cần

Computed / selector:
  visibleProducts, selectedProduct, hasItems, canSubmit, totalAmount...
```

“State tối thiểu” **không** có nghĩa sao chép tất cả nguồn trên vào một global service “cho tiện”. Một component có thể đọc URL và Store rồi tạo computed cho UI, mà không sở hữu bản sao ghi được của cả hai.

### 5.1. Tiêu chí chọn nguồn sự thật

| Nhu cầu | Nguồn sự thật điển hình | Derived state điển hình |
| --- | --- | --- |
| Dialog đang mở | Signal của component | `ariaExpanded`, nhãn nút. |
| Trang/filter dùng Back/Forward | URL/query params | Mô tả bộ lọc, query key. |
| Trạng thái nhập form | `FormGroup` | `canSubmit` từ valid + dirty + saving. |
| Danh sách sản phẩm | Backend + read model/cache | Kết quả lọc hiện hành, số lượng. |
| Giỏ nhiều màn hình | Domain service hoặc NgRx Store | Tổng số lượng, subtotal, `isEmpty`. |
| Thao tác audit từng lần | Event/command log | Tổng đếm từ những event đã ghi nhận. |
| Quyền/phiên hiện hành | Auth/session layer | `canEdit` hoặc `canDelete` theo policy. |

### 5.2. Chỉ lưu key, suy ra object được chọn

```ts
import { computed, signal } from '@angular/core';

interface Item {
  readonly id: number;
  readonly title: string;
}

const items = signal<readonly Item[]>([
  { id: 10, title: 'Bàn' },
  { id: 20, title: 'Ghế' }
]);
const selectedId = signal<number | null>(10);

const selectedItem = computed(() => {
  const id = selectedId();
  if (id === null) return null;
  return items().find(item => item.id === id) ?? null;
});
```

Nếu tên sản phẩm 10 đổi trong `items`, `selectedItem` sẽ suy ra đối tượng mới. Nếu giữ thêm writable `selectedItem = signal(items[0])`, đối tượng đó có thể trở nên lỗi thời khi danh sách cập nhật từ backend. Chỉ lưu **ID lựa chọn** khi đó là sự thật độc lập.

**Ngoại lệ hữu ích:** Nếu nghiệp vụ yêu cầu “giữ một bản chụp sản phẩm tại thời điểm tạo báo giá”, snapshot cũ là **thông tin lịch sử có ý nghĩa riêng**. Khi ấy phải lưu snapshot cùng `quotedAt`/revision và quy tắc hiệu lực, không xem nó là “thừa” chỉ vì có sản phẩm hiện tại.

## 6. Dịch vụ state: private nguồn ghi, public giá trị dẫn xuất

Ví dụ tiếp theo là một **giỏ hàng bản nháp cục bộ**. Dữ liệu cần lưu:

- `catalog`: read model các sản phẩm đã biết từ server/cấu hình, không giả làm giá backend đang bảo đảm.
- `lines`: product ID và quantity do người dùng chọn.
- `couponPercent`: lựa chọn chiết khấu trong **ví dụ tính toán**, từ 0–20%.

Không cần lưu thêm `totalQuantity`, `subtotalVnd`, `discountVnd`, `grandTotalVnd`, `isEmpty` và `canCheckout` dưới dạng writable state.

### 6.1. Mô hình typed và các bất biến

```ts
// cart-draft.state.ts — kiểu dùng bên dưới
export interface CatalogProduct {
  readonly id: number;
  readonly name: string;
  readonly unitPriceVnd: number;
}

export interface CartLine {
  readonly productId: number;
  readonly quantity: number;
}

export interface DisplayCartLine {
  readonly product: CatalogProduct;
  readonly quantity: number;
  readonly lineTotalVnd: number;
}

export type CartCommandResult =
  | { readonly ok: true }
  | {
      readonly ok: false;
      readonly reason:
        | 'unknown-product'
        | 'invalid-quantity'
        | 'quantity-limit'
        | 'invalid-discount';
    };
```

Giả định: quantity là số nguyên từ **1 đến 99** mỗi product; coupon từ **0 đến 20** là số nguyên. Để tránh vấn đề sai số của tiền, ví dụ dùng đơn vị VND nguyên và `Math.round` cho số giảm giá. Ứng dụng có nhiều loại tiền, thuế hoặc quy tắc làm tròn riêng phải đưa chúng vào mô hình nghiệp vụ phù hợp.

### 6.2. Service hoàn chỉnh

```ts
// cart-draft.state.ts
import { Injectable, computed, signal } from '@angular/core';

export interface CatalogProduct {
  readonly id: number;
  readonly name: string;
  readonly unitPriceVnd: number;
}

export interface CartLine {
  readonly productId: number;
  readonly quantity: number;
}

export interface DisplayCartLine {
  readonly product: CatalogProduct;
  readonly quantity: number;
  readonly lineTotalVnd: number;
}

export type CartCommandResult =
  | { readonly ok: true }
  | {
      readonly ok: false;
      readonly reason:
        | 'unknown-product'
        | 'invalid-quantity'
        | 'quantity-limit'
        | 'invalid-discount';
    };

@Injectable()
export class CartDraftState {
  private readonly _catalog = signal<readonly CatalogProduct[]>([]);
  private readonly _lines = signal<readonly CartLine[]>([]);
  private readonly _couponPercent = signal(0);

  // READ: các nguồn độc lập được công bố ở dạng chỉ đọc.
  readonly catalog = this._catalog.asReadonly();
  readonly lines = this._lines.asReadonly();
  readonly couponPercent = this._couponPercent.asReadonly();

  readonly productById = computed(() =>
    new Map(this._catalog().map(product => [product.id, product]))
  );

  readonly displayLines = computed<readonly DisplayCartLine[]>(() =>
    this._lines().flatMap(line => {
      const product = this.productById().get(line.productId);
      return product
        ? [{
            product,
            quantity: line.quantity,
            lineTotalVnd: product.unitPriceVnd * line.quantity
          }]
        : [];
    })
  );

  // Không để lệnh checkout bỏ qua sản phẩm không có dữ liệu giá.
  readonly missingProductCount = computed(() =>
    this._lines().length - this.displayLines().length
  );

  readonly totalQuantity = computed(() =>
    this._lines().reduce((sum, line) => sum + line.quantity, 0)
  );

  readonly subtotalVnd = computed(() =>
    this.displayLines().reduce(
      (sum, line) => sum + line.lineTotalVnd,
      0
    )
  );

  readonly discountVnd = computed(() =>
    Math.round(
      this.subtotalVnd() * this._couponPercent() / 100
    )
  );

  readonly grandTotalVnd = computed(() =>
    this.subtotalVnd() - this.discountVnd()
  );

  readonly isEmpty = computed(() => this._lines().length === 0);

  readonly canCheckout = computed(() =>
    !this.isEmpty() &&
    this.missingProductCount() === 0 &&
    this.grandTotalVnd() >= 0
  );

  // WRITE: cập nhật catalog bằng một nguồn tin cậy của ứng dụng.
  // Backend vẫn phải kiểm tra sản phẩm và giá khi đặt hàng.
  setCatalog(products: readonly CatalogProduct[]): void {
    const valid = products.every(product =>
      Number.isSafeInteger(product.id) && product.id > 0 &&
      product.name.trim().length > 0 &&
      Number.isSafeInteger(product.unitPriceVnd) &&
      product.unitPriceVnd >= 0
    );
    const uniqueIds = new Set(products.map(product => product.id));
    if (!valid || uniqueIds.size !== products.length) {
      throw new Error('Catalog không hợp lệ hoặc có ID trùng');
    }
    this._catalog.set(products.map(product => ({ ...product })));
  }

  addProduct(productId: number, quantity = 1): CartCommandResult {
    if (!this.productById().has(productId)) {
      return { ok: false, reason: 'unknown-product' };
    }
    if (!Number.isInteger(quantity) || quantity < 1) {
      return { ok: false, reason: 'invalid-quantity' };
    }

    const existing = this._lines().find(
      line => line.productId === productId
    );
    if ((existing?.quantity ?? 0) + quantity > 99) {
      return { ok: false, reason: 'quantity-limit' };
    }

    this._lines.update(current =>
      existing
        ? current.map(line =>
            line.productId === productId
              ? { ...line, quantity: line.quantity + quantity }
              : line
          )
        : [...current, { productId, quantity }]
    );
    return { ok: true };
  }

  changeQuantity(productId: number, quantity: number): CartCommandResult {
    if (!Number.isInteger(quantity) || quantity < 1 || quantity > 99) {
      return { ok: false, reason: 'invalid-quantity' };
    }
    if (!this._lines().some(line => line.productId === productId)) {
      return { ok: false, reason: 'unknown-product' };
    }
    this._lines.update(current =>
      current.map(line =>
        line.productId === productId
          ? { ...line, quantity }
          : line
      )
    );
    return { ok: true };
  }

  removeProduct(productId: number): void {
    this._lines.update(current =>
      current.filter(line => line.productId !== productId)
    );
  }

  applyCoupon(percent: number): CartCommandResult {
    if (!Number.isInteger(percent) || percent < 0 || percent > 20) {
      return { ok: false, reason: 'invalid-discount' };
    }
    this._couponPercent.set(percent);
    return { ok: true };
  }

  clear(): void {
    this._lines.set([]);
    this._couponPercent.set(0);
  }
}
```

**Quan sát cấu trúc:** có **ba writable nguồn**: catalog, lines, coupon. Các phép tính còn lại là `computed`. Khi giá sản phẩm từ catalog đổi, `subtotalVnd` và `grandTotalVnd` tự suy ra theo giá mới mà không cần một lệnh `recalculateTotals()`.

Tuy nhiên, đây là mô hình **hiển thị bản nháp**, không phải bằng chứng backend chấp nhận đơn giá. Backend phải kiểm tra giá, tồn kho, quyền truy cập, coupon và giao dịch khi đặt hàng. Với tích hợp HTTP thực, `setCatalog` nên chỉ được gọi từ owner dữ liệu đã qua validation; component không thể kiểm chứng “đáng tin” chỉ bằng kiểu TypeScript.

### 6.3. Ví dụ tính toán cụ thể

Với catalog:

| Product ID | Tên | Đơn giá |
| --- | --- | ---: |
| 10 | Bàn | 500.000 VND |
| 20 | Ghế | 200.000 VND |

Và hai command `addProduct(10, 2)`, `addProduct(20, 1)`:

\[
\text{subtotal}=2 \times 500\,000 + 1 \times 200\,000 = 1\,200\,000\ \text{VND}
\]

Giả sử coupon là **10%**:

\[
\text{discount}=1\,200\,000 \times 0.10=120\,000\ \text{VND}
\]

\[
\text{grandTotal}=1\,200\,000-120\,000=1\,080\,000\ \text{VND}
\]

Ba phép tính là **giá trị dẫn xuất**. State cần lưu vẫn chỉ là lựa chọn sản phẩm/số lượng, catalog hiện hành và phần trăm coupon.

### 6.4. Component sử dụng read model

```ts
// cart-panel.component.ts
import { Component, inject } from '@angular/core';
import { CartDraftState } from './cart-draft.state';

@Component({
  selector: 'app-cart-panel',
  standalone: true,
  providers: [CartDraftState],
  template: `
    <button type="button" (click)="addChair()">Thêm ghế</button>

    @for (line of cart.displayLines(); track line.product.id) {
      <p>
        {{ line.product.name }} × {{ line.quantity }}
        = {{ line.lineTotalVnd }} VND
      </p>
    } @empty {
      <p>Chưa có sản phẩm hiển thị.</p>
    }

    <p>Tổng số lượng: {{ cart.totalQuantity() }}</p>
    <p>Tạm tính: {{ cart.subtotalVnd() }} VND</p>
    <p>Giảm giá: {{ cart.discountVnd() }} VND</p>
    <p>Phải trả: {{ cart.grandTotalVnd() }} VND</p>

    @if (cart.missingProductCount() > 0) {
      <p role="alert">Có sản phẩm chưa tải được thông tin.</p>
    }

    <button type="button" [disabled]="!cart.canCheckout()">
      Tiếp tục đặt hàng
    </button>
  `
})
export class CartPanelComponent {
  readonly cart = inject(CartDraftState);

  constructor() {
    // Catalog demo: không phải dữ liệu giá do server xác nhận.
    this.cart.setCatalog([
      { id: 10, name: 'Bàn', unitPriceVnd: 500_000 },
      { id: 20, name: 'Ghế', unitPriceVnd: 200_000 }
    ]);
  }

  addChair(): void {
    this.cart.addProduct(20);
  }
}
```

Component chỉ đọc các query như `cart.grandTotalVnd()` để render. Một click gọi command `cart.addProduct(20)`. Nó **không** gọi `grandTotalVnd.set(...)` vì giá trị dẫn xuất không có setter. Với `providers: [CartDraftState]`, mỗi instance panel sở hữu bản nháp riêng; nếu nhiều bước cùng dùng giỏ, chuyển provider lên ancestor của flow thay vì tạo nhiều instance vô tình.

### 6.5. Tại sao không chọn một writable `CartViewModel`?

Một phương án khác là lưu object `{ lines, total, discount, canCheckout }` và cập nhật toàn bộ trong reducer. Nếu reducer **luôn** tính lại nhất quán tại một chỗ, nó có thể hoạt động, nhưng vẫn tạo thêm dữ liệu phải duy trì. Hãy chỉ lưu `lines` và `couponPercent`, rồi có thể tạo **một computed view model** duy nhất để template đọc:

```ts
// Trong CartDraftState (minh họa phần bổ sung):
readonly summary = computed(() => ({
  totalQuantity: this.totalQuantity(),
  subtotalVnd: this.subtotalVnd(),
  discountVnd: this.discountVnd(),
  grandTotalVnd: this.grandTotalVnd(),
  canCheckout: this.canCheckout()
}));
```

Object `summary()` là **derived snapshot read-only**. Nó được tính trên các Signal khác và không phải một nơi có thể tự `set`. Nhờ vậy UI có thể nhận một view model thuận tiện mà vẫn giữ một nguồn sự thật.

## 7. Immutability, equality và tham chiếu object

Ngay cả khi đã bỏ các field trùng, các giá trị dẫn xuất vẫn có thể sai nếu mutate dữ liệu nguồn tại chỗ.

### 7.1. Mutation làm mất tín hiệu thay đổi

```ts
import { computed, signal } from '@angular/core';

interface Item {
  readonly id: number;
  readonly quantity: number;
}

const items = signal<readonly Item[]>([{ id: 1, quantity: 2 }]);
const total = computed(() =>
  items().reduce((sum, item) => sum + item.quantity, 0)
);

// KHÔNG NÊN (mở khóa kiểu chỉ để minh họa anti-pattern):
(items() as Item[]).push({ id: 2, quantity: 3 });
// Signal không được set/update; consumer có thể vẫn dùng cache cũ.

// NÊN:
items.update(current => [
  ...current,
  { id: 3, quantity: 4 }
]);
```

`asReadonly()` chỉ bảo vệ **API Signal**, không tự deep-freeze mảng/object. TypeScript `readonly` ngăn sửa trong code đã được kiểm tra kiểu, nhưng không biến dữ liệu runtime thành bất biến tuyệt đối. Khi thiết kế state có object lồng nhau, hãy tạo bản sao trên nhánh bị thay đổi, hoặc dùng chiến lược immutable update rõ ràng.

### 7.2. Equality của Signal

Theo cấu hình mặc định, Signals dùng so sánh kiểu `Object.is`. Vì vậy `set` lại **chính object/mảng đang giữ** thường không tạo thay đổi có ý nghĩa, dù nội dung object đã bị mutate bên trong. Đừng dựa vào việc “đụng vào object” mà không thay tham chiếu.

Angular có hỗ trợ cấu hình equality cho Signal/computed trong những trường hợp nhất định. Tránh lạm dụng deep equality chỉ để che giấu mutation: deep comparison trên object lớn có chi phí, và còn có thể bỏ qua những thay đổi mà consumer thực sự muốn biết. **Mô hình bất biến rõ ràng** thường dễ dự đoán hơn.

### 7.3. Tránh kết quả `computed` trả object mới trong vòng lặp?

Một computed có thể tạo object/mảng mới khi dependency thay đổi:

```ts
const view = computed(() => ({
  count: items().length,
  total: total()
}));
```

Đây **không phải lỗi mặc định**. Vì computed memoized, những lần đọc liên tiếp khi dependency chưa đổi có thể dùng lại kết quả. Chỉ tối ưu bằng selector nhỏ hơn, index theo ID hoặc memoization bổ sung khi có bằng chứng về chi phí tính toán/render đáng kể.

## 8. Mô hình bất đồng bộ: một union state thay vì nhiều boolean độc lập

Nguyên tắc “ít state nhất” còn áp dụng cho HTTP. Một thiết kế dễ tạo trạng thái mâu thuẫn:

```ts
// KHÔNG NÊN khi từng field được ghi độc lập ở nhiều callback.
const loading = signal(false);
const hasError = signal(false);
const errorMessage = signal('');
const data = signal<readonly ProductDto[]>([]);
const isEmpty = signal(false);
const isSuccess = signal(false);
```

Các tổ hợp có thể xảy ra nếu logic quên cập nhật:

- `loading=true` và `isSuccess=true`: đang tải hay đã xong?
- `hasError=true` nhưng `errorMessage=''`: lỗi gì?
- `isEmpty=true` nhưng `data` có ba sản phẩm: nguồn sự thật nào đúng?
- `isSuccess=true` cùng `hasError=true`: lần request nào thực sự có kết quả?

Một kiểu **discriminated union** giới hạn các trường hợp hợp lệ:

```ts
export type RequestState<T> =
  | { readonly status: 'idle' }
  | { readonly status: 'loading'; readonly query: string }
  | {
      readonly status: 'success';
      readonly query: string;
      readonly data: T;
    }
  | {
      readonly status: 'error';
      readonly query: string;
      readonly message: string;
    };
```

Chỉ lưu **một biến request state** có `status` làm phân biệt. Khi `status='success'`, TypeScript biết `data` tồn tại; ở `error` có `message`. Các giá trị như `isLoading`, `canShowResults`, `isEmptyResult` là **derived queries**, không cần Signal writable riêng.

**Trade-off cần hiểu:** Union trên biểu diễn một request có trạng thái **loại trừ lẫn nhau**. Nếu UI muốn **giữ data đã tải trong khi refreshing**, trạng thái cần mô tả hai ý nghĩa độc lập: ví dụ `{data: T | null, refreshStatus: 'idle'|'refreshing'|'error'}`. Không cố ép mọi ứng dụng vào một union làm mất thông tin stale-but-visible có chủ đích.

### 8.1. Dẫn xuất UI từ union

```ts
import { computed, signal } from '@angular/core';

type RequestState<T> =
  | { status: 'idle' }
  | { status: 'loading'; query: string }
  | { status: 'success'; query: string; data: T }
  | { status: 'error'; query: string; message: string };

interface Product {
  readonly id: number;
  readonly name: string;
}

const request = signal<RequestState<readonly Product[]>>({
  status: 'idle'
});

const isLoading = computed(() => request().status === 'loading');

const hasResults = computed(() => {
  const state = request();
  return state.status === 'success' && state.data.length > 0;
});

const emptyMessage = computed(() => {
  const state = request();
  return state.status === 'success' && state.data.length === 0
    ? 'Không tìm thấy sản phẩm'
    : null;
});
```

`request` ở đoạn này chỉ minh họa **mô hình dữ liệu**. Trong triển khai HTTP, hãy để một owner xử lý tất cả chuyển trạng thái chứ không cho nhiều component tùy ý gọi `request.set`. Một biến có **cấu trúc đúng** vẫn có thể bị sai nếu response lỗi thời từ request cũ được phép ghi lên state mới.

## 9. Kết hợp Signals và RxJS: chỉ lưu nguồn query, suy ra kết quả

Ví dụ một màn hình tìm sản phẩm. Người dùng nhập `query`; backend trả dữ liệu theo từ khóa. Ta cần lưu:

1. **`query`**: lựa chọn độc lập của người dùng.
2. **`RequestState`**: kết quả bất đồng bộ không thể tự suy ra chỉ từ chuỗi query, vì còn phụ thuộc server.

Không cần lưu riêng `hasResults`, `isEmptyResult` hay `resultCount`. Chúng là computed từ `RequestState`.

### 9.1. Service typed, hủy yêu cầu cũ

```ts
// product-search.state.ts
import { Injectable, computed, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import {
  catchError, debounceTime, distinctUntilChanged,
  map, of, startWith, switchMap
} from 'rxjs';

export interface ProductDto {
  readonly id: number;
  readonly name: string;
}

export type SearchState =
  | { readonly status: 'idle' }
  | { readonly status: 'loading'; readonly query: string }
  | {
      readonly status: 'success';
      readonly query: string;
      readonly items: readonly ProductDto[];
    }
  | {
      readonly status: 'error';
      readonly query: string;
      readonly message: string;
    };

@Injectable()
export class ProductSearchState {
  private readonly http = inject(HttpClient);
  private readonly _query = signal('');

  readonly query = this._query.asReadonly();

  private readonly request$ = toObservable(this._query).pipe(
    map(raw => raw.trim()),
    debounceTime(250),
    distinctUntilChanged(),
    switchMap(query => {
      if (query.length < 2) {
        return of<SearchState>({ status: 'idle' });
      }

      return this.http.get<readonly ProductDto[]>(
        '/api/products',
        { params: { q: query } }
      ).pipe(
        map((items): SearchState => ({
          status: 'success',
          query,
          items
        })),
        catchError(() => of<SearchState>({
          status: 'error',
          query,
          message: 'Không tải được sản phẩm'
        })),
        startWith({
          status: 'loading',
          query
        } as SearchState)
      );
    })
  );

  private readonly _request = toSignal(this.request$, {
    initialValue: { status: 'idle' } as SearchState
  });

  // VIEW: không cho kết quả query cũ hiển thị như query mới.
  readonly view = computed<SearchState>(() => {
    const currentQuery = this._query().trim();
    const state = this._request();

    if (currentQuery.length < 2) {
      return { status: 'idle' };
    }
    if (state.status === 'idle' || state.query !== currentQuery) {
      return { status: 'loading', query: currentQuery };
    }
    return state;
  });

  readonly resultCount = computed(() => {
    const current = this.view();
    return current.status === 'success' ? current.items.length : 0;
  });

  readonly hasResults = computed(() => this.resultCount() > 0);

  readonly isLoading = computed(() =>
    this.view().status === 'loading'
  );

  // COMMAND: người dùng thay đổi nguồn query.
  setQuery(text: string): void {
    this._query.set(text);
  }
}
```

Ở đây:

- `_query` là **state nguồn**. `query()` cho snapshot đồng bộ.
- `toObservable(_query)` kết nối state sang RxJS; những lần `set` liên tiếp trước khi Angular ổn định **có thể được gộp**. Với tìm kiếm latest-only, đây là hành vi hợp lý.
- `debounceTime(250)` giới hạn GET khi gõ nhanh, `distinctUntilChanged` bỏ các query giống hệt sau khi trim.
- `switchMap` hủy subscription GET lỗi thời khi query mới qua pipeline, tránh một response cũ cập nhật request stream sau khi inner bị hủy.
- `catchError` **trong inner** biến lỗi thành dữ liệu; lỗi một GET không khiến luồng query vĩnh viễn kết thúc.
- `toSignal` subscribe một lần khi service được Angular tạo trong **injection context**, mặc định dọn subscription khi owner bị hủy.
- `view` là **computed** từ query hiện tại và request state. Ngay cả trong thời gian debounce hoặc stabilization chưa đẩy query mới vào HTTP, nó không cho success của query cũ được trình bày như kết quả của query mới.
- `resultCount`, `hasResults` và `isLoading` đều **suy ra**, không tạo thêm các lệnh cập nhật.

Đó là một điểm cần phân biệt: **request state là dữ liệu bất đồng bộ thật** (phải lưu/quan sát response), nhưng **status hiển thị và các con số từ response** thường có thể suy ra.

### 9.2. Component chỉ đọc view, không lưu bản sao danh sách

```ts
// product-search.component.ts
import { Component, inject } from '@angular/core';
import { ProductSearchState } from './product-search.state';

@Component({
  selector: 'app-product-search',
  standalone: true,
  providers: [ProductSearchState],
  template: `
    <label>
      Từ khóa
      <input
        [value]="search.query()"
        (input)="onInput($event)"
      />
    </label>

    @if (search.view(); as view) {
      @switch (view.status) {
        @case ('idle') {
          <p>Nhập ít nhất hai ký tự.</p>
        }
        @case ('loading') {
          <p role="status">Đang tải cho: {{ view.query }}</p>
        }
        @case ('error') {
          <p role="alert">{{ view.message }}</p>
        }
        @case ('success') {
          <p>{{ search.resultCount() }} kết quả</p>
          @for (product of view.items; track product.id) {
            <p>{{ product.name }}</p>
          } @empty {
            <p>Không tìm thấy sản phẩm.</p>
          }
        }
      }
    }
  `
})
export class ProductSearchComponent {
  readonly search = inject(ProductSearchState);

  onInput(event: Event): void {
    this.search.setQuery(
      (event.target as HTMLInputElement).value
    );
  }
}
```

Không có `products = signal(...)` mới trong component để chép từ service. Service là owner của request state; template dùng `search.view()`. Nếu nhiều widget trong cùng một màn hình cần cùng kết quả tìm kiếm, **provide service ở ancestor chung** thay vì mỗi widget khai báo `providers: [ProductSearchState]` tạo hai consumer HTTP độc lập.

### 9.3. Hủy GET không giống hủy command ghi

`switchMap` phù hợp với GET latest-only. Không dùng cùng policy để lặng lẽ hủy POST/PUT/PATCH mà nghiệp vụ yêu cầu xử lý **mọi lệnh**. Với command ghi, chọn `concatMap`, `mergeMap` hoặc `exhaustMap` theo hợp đồng, thiết kế ACK và idempotency khi cần. Unsubscribe khỏi `HttpClient` có thể abort phía client, nhưng **không bảo đảm backend chưa nhận/commit**.

## 10. State tối thiểu trong biểu mẫu và Router

Không phải lúc nào Signal cũng là nơi sở hữu dữ liệu nguồn.

### 10.1. FormGroup đã giữ value, dirty, touched và validity

```ts
// profile-form.component.ts
import { Component } from '@angular/core';
import {
  FormControl, FormGroup, ReactiveFormsModule, Validators
} from '@angular/forms';

@Component({
  selector: 'app-profile-form',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <form [formGroup]="form" (ngSubmit)="submit()">
      <label>
        Họ tên
        <input formControlName="name" />
      </label>
      <button
        type="submit"
        [disabled]="form.invalid || !form.dirty"
      >
        Lưu
      </button>
    </form>
  `
})
export class ProfileFormComponent {
  readonly form = new FormGroup({
    name: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required]
    })
  });

  submit(): void {
    if (this.form.invalid) return;
    const payload = { name: this.form.controls.name.value };
    console.log('Save intent:', payload);
  }
}
```

`FormGroup` đã sở hữu state nhập liệu và validation. Không cần `name = signal(...)` cùng `form.controls.name` rồi dùng hai effect/subscribe để chép qua lại, trừ khi có **một hợp đồng đồng bộ rõ**.

Nếu cần đưa tính hợp lệ của form thành Signal, không được viết một computed đơn giản `computed(() => form.valid)` và mong nó tự theo dõi thay đổi — `form.valid` **không phải Signal**. Hãy dùng bridge từ `statusChanges`/`events` hoặc API form tương ứng; bảo đảm những thuộc tính như `dirty` cũng có **nguồn notification** phù hợp. Với template đơn giản, đọc trực tiếp `form.invalid` và `form.dirty` thường đủ.

Khi một form thuộc wizard nhiều bước, có thể chuyển **bản nháp đã chọn** sang flow service lúc “Tiếp tục” và khởi tạo lại form từ draft khi quay lại. Đừng tự động copy mọi trạng thái `touched/dirty` vào NgRx Store nếu chúng không cần tồn tại qua vòng đời form.

### 10.2. URL là nguồn của bộ lọc cần deep link

```ts
// products-page.component.ts — phác thảo có DI context.
import { Component, computed, inject } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import { map } from 'rxjs';

@Component({
  selector: 'app-products-page',
  standalone: true,
  template: `
    <p>Trang: {{ page() }}</p>
    <button type="button" (click)="nextPage()">Trang tiếp</button>
  `
})
export class ProductsPageComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  readonly page = toSignal(
    this.route.queryParamMap.pipe(
      map(params => {
        const value = params.get('page') ?? '1';
        const parsed = Number(value);
        return Number.isSafeInteger(parsed) && parsed > 0
          ? parsed : 1;
      })
    ),
    { initialValue: 1 }
  );

  nextPage(): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { page: this.page() + 1 },
      queryParamsHandling: 'merge'
    });
  }
}
```

Ở đây `page()` là **Signal dẫn từ URL**, không phải một writable source thứ hai. Nút Trang tiếp **cập nhật URL**; `queryParamMap` phát giá trị mới; các consumer đọc `page()` tương ứng. Nút Back/Forward có thể hoạt động đúng, thay vì URL là page 2 nhưng local writable `page` vẫn giữ page 3.

**Nguồn sự thật cần khớp yêu cầu:** bộ lọc không cần chia sẻ/khôi phục có thể nằm trong component; bộ lọc cần deep link nên thuộc URL. “Giữ tối thiểu” nghĩa là **không nhân đôi quyền ghi** của cùng một dữ liệu ở cả URL và local Signal.

## 11. NgRx: reducer lưu nguồn, selector suy ra phần còn lại

Trong ứng dụng có NgRx, nguyên tắc tương tự `signal`/`computed`:

- Reducer cập nhật **state canonical** từ action theo cách thuần và bất biến.
- Selector `createSelector` suy ra `total`, `isEmpty`, `selectedItem`, filtered list.
- Component đọc qua `store.selectSignal(selector)` hoặc Observable từ `store.select`.
- NgRx Effect xử lý I/O; không đặt HTTP trong selector/reducer.

### 11.1. Ví dụ feature state tối thiểu

```ts
// cart.feature.ts
import {
  createAction, createFeatureSelector, createReducer,
  createSelector, on, props
} from '@ngrx/store';

export interface CartLine {
  readonly productId: number;
  readonly quantity: number;
}

export interface CartFeatureState {
  readonly lines: readonly CartLine[];
  readonly selectedProductId: number | null;
}

export const addOne = createAction(
  '[Cart] Add One',
  props<{ productId: number }>()
);

export const selectProduct = createAction(
  '[Cart] Select Product',
  props<{ productId: number | null }>()
);

const initialState: CartFeatureState = {
  lines: [],
  selectedProductId: null
};

export const cartReducer = createReducer(
  initialState,
  on(addOne, (state, { productId }): CartFeatureState => {
    const exists = state.lines.some(
      line => line.productId === productId
    );
    return {
      ...state,
      lines: exists
        ? state.lines.map(line =>
            line.productId === productId
              ? { ...line, quantity: line.quantity + 1 }
              : line
          )
        : [...state.lines, { productId, quantity: 1 }]
    };
  }),
  on(selectProduct, (state, { productId }) => ({
    ...state,
    selectedProductId: productId
  }))
);

export const selectCartFeature =
  createFeatureSelector<CartFeatureState>('cart');

export const selectCartLines = createSelector(
  selectCartFeature,
  state => state.lines
);

export const selectTotalQuantity = createSelector(
  selectCartLines,
  lines => lines.reduce(
    (sum, line) => sum + line.quantity, 0
  )
);

export const selectIsEmpty = createSelector(
  selectCartLines,
  lines => lines.length === 0
);

export const selectSelectedProductId = createSelector(
  selectCartFeature,
  state => state.selectedProductId
);
```

Trong ví dụ, **Store chỉ lưu `lines` và `selectedProductId`**, không có field `totalQuantity` hay `isEmpty`. `selectTotalQuantity` và `selectIsEmpty` là các selector memoized tính lại khi input của chúng đổi. Để sử dụng thật, feature phải được đăng ký dưới key `'cart'` bằng cấu hình Store phù hợp; mã chỉ trình bày định nghĩa state/reducer/selector.

Giới hạn minh họa: reducer `addOne` ở đây **chưa giới hạn số lượng 99 hoặc xác nhận sản phẩm tồn tại**; ví dụ service mục 6 đã minh họa validation. Trong nghiệp vụ thật, đặt giới hạn theo một quy tắc nhất quán ở command/domain layer và backend, thay vì tin vào việc component luôn dispatch action đúng.

### 11.2. Component không cần writable state thứ hai

```ts
// cart-total.component.ts
import { Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { addOne, selectTotalQuantity } from './cart.feature';

@Component({
  selector: 'app-cart-total',
  standalone: true,
  template: `
    <p>Số lượng: {{ totalQuantity() }}</p>
    <button type="button" (click)="addChair()">Thêm ghế</button>
  `
})
export class CartTotalComponent {
  private readonly store = inject(Store);
  readonly totalQuantity = this.store.selectSignal(selectTotalQuantity);

  addChair(): void {
    this.store.dispatch(addOne({ productId: 20 }));
  }
}
```

**Không nên:** `const localTotal = signal(0); effect(() => localTotal.set(store.selectSignal(selectTotal)()))` rồi cho một nút khác `localTotal.update(...)`. Đó là hai nguồn sự thật ghi được cho cùng một số lượng. Nếu Store là owner, dùng selector để đọc và action để yêu cầu thay đổi.

### 11.3. Khi nào không cần NgRx?

Một dialog hoặc wizard ngắn trong một màn hình có thể chỉ dùng component-local Signals hoặc flow-scoped service. **Số field không phải tiêu chí duy nhất.** Chọn NgRx khi state có scope chia sẻ, luồng action và nhu cầu debug/kiểm thử khiến Store đem lại lợi ích. Nguyên tắc “lưu nguồn, suy ra phần còn lại” áp dụng cho cả NgRx lẫn service nhỏ.

## 12. Normalize entity state để tránh lưu object trùng

Trong các tính năng nhiều entity, một lỗi khác là giữ **cùng sản phẩm** ở nhiều mảng/object có thể ghi độc lập:

```text
productsList[0]        → { id: 7, name: 'Bàn A' }
selectedProduct        → { id: 7, name: 'Bàn A' }
recentlyViewed[2]      → { id: 7, name: 'Bàn A' }
cartLines[0].product   → { id: 7, name: 'Bàn A' }
```

Sau khi server đổi tên `Bàn A` thành `Bàn B`, phải cập nhật bốn bản sao. Một mô hình normalized:

```ts
interface Product {
  readonly id: number;
  readonly name: string;
}

interface ProductEntityState {
  readonly entities: Readonly<Record<number, Product>>;
  readonly listIds: readonly number[];
  readonly selectedId: number | null;
  readonly recentIds: readonly number[];
}
```

Thay vì giữ bốn object, giữ **một bảng entity theo ID**, và các mảng ID tham chiếu tới bảng đó. `selectedProduct` và `recentlyViewedProducts` là selector/computed theo IDs:

```ts
import { computed, signal } from '@angular/core';

const entities = signal<Readonly<Record<number, Product>>>({
  7: { id: 7, name: 'Bàn A' },
  8: { id: 8, name: 'Ghế' }
});
const selectedId = signal<number | null>(7);

const selectedProduct = computed(() => {
  const id = selectedId();
  return id === null ? null : entities()[id] ?? null;
});

entities.update(current => ({
  ...current,
  7: { id: 7, name: 'Bàn B' }
}));

console.log(selectedProduct()?.name); // Bàn B.
```

**Cẩn trọng:** normalization không đồng nghĩa tất cả dữ liệu *đều phải hợp nhất*. Một object product **được chốt giá trong hóa đơn** khác product catalog hiện hành, dù cùng ID. Bản ghi hóa đơn phải giữ snapshot giá/tên có hiệu lực tại thời điểm giao dịch; đó là một sự thật lịch sử độc lập. Tương tự, bản nháp chưa được server xác nhận có thể cần giữ riêng với entity server để hỗ trợ rollback/conflict resolution.

## 13. Khi nào *nên* lưu cả giá trị có thể tính lại?

Nguyên tắc tối thiểu là mặc định, **không phải điều cấm tuyệt đối**. Có những trường hợp một giá trị trông giống derived nhưng thật ra có **ý nghĩa riêng**:

| Tình huống | Có thể lưu riêng? | Vì sao |
| --- | --- | --- |
| Tổng tiền của **giỏ đang chỉnh** | Thường không | Tính từ dòng hàng và quy tắc giá hiện tại. |
| **Tổng tiền hóa đơn đã chốt** | Có | Là snapshot pháp lý/nghiệp vụ tại thời điểm xác nhận; giá sau này có thể đổi. |
| Giá trị trung bình tính rất tốn tài nguyên trên tập lớn | Có, nếu là materialized view/cache có chính sách đồng bộ | Cần đo hiệu năng, version/invalidation và owner rõ. |
| Số lượt click trong phiên chỉ để hiển thị | Có thể suy từ reducer event nếu event còn đầy đủ; hoặc lưu counter từ event | Không nhất thiết giữ toàn bộ lịch sử nếu không cần audit. |
| Audit “từng lần nhấn Lưu” | Có | State cuối không tái tạo đủ từng sự kiện. |
| Form draft trước server ACK | Có | Là ý định chưa được xác nhận, khác snapshot server. |
| Kết quả HTTP GET/cache | Có | Không thể tính từ query nếu chưa hỏi server; phải có TTL/invalidation. |
| Tổng đơn hàng được backend trả kèm revision | Có thể là server state | Dù client tính lại được, backend có quy tắc authoritative riêng. |

Nếu quyết định **lưu một materialized derived value**, phải ghi rõ:

1. **Owner** của nguồn và bản materialized value là ai?
2. Khi nào giá trị bị đánh dấu stale và ai có quyền tính lại?
3. Nó có thể sai khác bao lâu trước khi làm mới?
4. Phép so sánh revision/ETag hoặc checksum nào xác nhận nó khớp nguồn?
5. Test nào bảo đảm invalidation và recomputation đúng?

Lưu một giá trị tính lại **có chủ đích, có chính sách consistency** khác hẳn lưu `total` tùy tiện rồi hy vọng mọi command nhớ cập nhật.

## 14. Kiểm thử: chứng minh state tối thiểu luôn nhất quán

Một thiết kế đẹp trên giấy nhưng sai sau một lệnh cập nhật là chưa đạt mục tiêu. Bộ test cần kiểm tra:

1. **Dữ liệu nguồn** thay đổi qua command hợp lệ và không thay đổi với command bị từ chối.
2. **Giá trị dẫn xuất** tương ứng ngay với dữ liệu nguồn sau mọi thao tác, không cần gọi “recalculate”.
3. **Tham chiếu dữ liệu cũ** không bị mutate khi cập nhật immutable.
4. **Hai owner** độc lập không chia sẻ state vô tình; những consumer cùng flow phải đọc đúng một owner.
5. **HTTP bất đồng bộ** có trạng thái loading/success/error và kết quả cũ không ghi đè query hiện tại.
6. **Đường hủy request** được kiểm thử ở tầng RxJS/`HttpClient`, không chỉ nhìn số lượng kết quả trên template.

### 14.1. Test các công thức derived của giỏ hàng

```ts
// cart-draft.state.spec.ts
import { CartDraftState } from './cart-draft.state';

describe('CartDraftState - nguồn và giá trị dẫn xuất', () => {
  let cart: CartDraftState;

  beforeEach(() => {
    cart = new CartDraftState();
    cart.setCatalog([
      { id: 10, name: 'Bàn', unitPriceVnd: 500_000 },
      { id: 20, name: 'Ghế', unitPriceVnd: 200_000 }
    ]);
  });

  it('tính tất cả tổng từ lines và coupon', () => {
    expect(cart.addProduct(10, 2)).toEqual({ ok: true });
    expect(cart.addProduct(20, 1)).toEqual({ ok: true });
    expect(cart.applyCoupon(10)).toEqual({ ok: true });

    expect(cart.lines().length).toBe(2);
    expect(cart.totalQuantity()).toBe(3);
    expect(cart.subtotalVnd()).toBe(1_200_000);
    expect(cart.discountVnd()).toBe(120_000);
    expect(cart.grandTotalVnd()).toBe(1_080_000);
    expect(cart.isEmpty()).toBeFalse();
    expect(cart.canCheckout()).toBeTrue();
  });

  it('command bị từ chối không làm sai bất biến', () => {
    expect(cart.addProduct(20, 99)).toEqual({ ok: true });

    const beforeLines = cart.lines();
    const beforeTotal = cart.grandTotalVnd();

    expect(cart.addProduct(20, 1)).toEqual({
      ok: false,
      reason: 'quantity-limit'
    });
    expect(cart.applyCoupon(80)).toEqual({
      ok: false,
      reason: 'invalid-discount'
    });

    expect(cart.lines()).toBe(beforeLines);
    expect(cart.grandTotalVnd()).toBe(beforeTotal);
    expect(cart.totalQuantity()).toBe(99);
  });

  it('đổi catalog tự cập nhật tổng, không ghi total riêng', () => {
    cart.addProduct(10, 2);
    expect(cart.subtotalVnd()).toBe(1_000_000);

    cart.setCatalog([
      { id: 10, name: 'Bàn', unitPriceVnd: 600_000 },
      { id: 20, name: 'Ghế', unitPriceVnd: 200_000 }
    ]);

    expect(cart.lines()).toEqual([
      { productId: 10, quantity: 2 }
    ]);
    expect(cart.subtotalVnd()).toBe(1_200_000);
  });

  it('thiếu sản phẩm nguồn không tự coi checkout hợp lệ', () => {
    cart.addProduct(10, 2);

    cart.setCatalog([
      { id: 20, name: 'Ghế', unitPriceVnd: 200_000 }
    ]);

    expect(cart.lines().length).toBe(1);
    expect(cart.displayLines().length).toBe(0);
    expect(cart.missingProductCount()).toBe(1);
    expect(cart.canCheckout()).toBeFalse();
  });

  it('cập nhật quantity không mutate mảng/object cũ', () => {
    cart.addProduct(10, 1);

    const oldArray = cart.lines();
    const oldLine = oldArray[0];

    expect(cart.changeQuantity(10, 4)).toEqual({ ok: true });

    expect(cart.lines()).not.toBe(oldArray);
    expect(cart.lines()[0]).not.toBe(oldLine);
    expect(oldLine.quantity).toBe(1);
    expect(cart.lines()[0].quantity).toBe(4);
    expect(cart.totalQuantity()).toBe(4);
  });

  it('xóa dòng cuối tự đưa isEmpty về true', () => {
    cart.addProduct(20);
    expect(cart.isEmpty()).toBeFalse();
    cart.removeProduct(20);

    expect(cart.lines()).toEqual([]);
    expect(cart.totalQuantity()).toBe(0);
    expect(cart.subtotalVnd()).toBe(0);
    expect(cart.isEmpty()).toBeTrue();
    expect(cart.canCheckout()).toBeFalse();
  });
});
```

Bộ test này không cần HTTP hay `TestBed` vì `CartDraftState` chỉ tạo Signals và không `inject()` dependency trong constructor/field initializer. Mỗi test khởi tạo một instance riêng. Khi service được bổ sung DI, cần chuyển sang `TestBed.inject` để có injection context.

**Điểm chính:** Test không “đặt lại” `totalQuantity`, `subtotalVnd` hay `canCheckout` sau khi thay đổi lines. Các derived state phải tự phản ánh bất biến từ nguồn, đó chính là lợi ích của mô hình tối thiểu.

### 14.2. Test hai owner độc lập

```ts
import { TestBed } from '@angular/core/testing';
import { CartPanelComponent } from './cart-panel.component';
import { CartDraftState } from './cart-draft.state';

it('hai panel có bản nháp khác nhau', () => {
  TestBed.configureTestingModule({
    imports: [CartPanelComponent]
  });

  const first = TestBed.createComponent(CartPanelComponent);
  const second = TestBed.createComponent(CartPanelComponent);

  const cartA = first.debugElement.injector.get(CartDraftState);
  const cartB = second.debugElement.injector.get(CartDraftState);

  expect(cartA).not.toBe(cartB);

  cartA.addProduct(10, 1);
  expect(cartA.totalQuantity()).toBe(1);
  expect(cartB.totalQuantity()).toBe(0);

  first.destroy();
  second.destroy();
});
```

Với component ở mục 6, `providers: [CartDraftState]` tạo service riêng cho từng instance, do đó phép kiểm tra trên phản ánh đúng **scope owner**. Nếu yêu cầu là hai component con **cùng một checkout flow**, đặt provider ở ancestor chung và test hai child inject **cùng một instance**.

### 14.3. Test HTTP cancellation tách khỏi test công thức

Thay vì phụ thuộc vào việc `toObservable(signal)` phát khi nào trong mỗi phiên bản Angular, ta có thể kiểm tra trực tiếp **chính sách RxJS** với một nguồn query Observable kiểm soát được và `HttpTestingController`:

```ts
// switch-search.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient, HttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { Subject, switchMap } from 'rxjs';

interface ProductDto {
  readonly id: number;
  readonly name: string;
}

it('query mới hủy GET cũ trước khi response về', () => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const http = TestBed.inject(HttpClient);
  const httpMock = TestBed.inject(HttpTestingController);
  const querySource = new Subject<string>();
  const names: string[] = [];

  const subscription = querySource.pipe(
    switchMap(query => http.get<readonly ProductDto[]>(
      '/api/products',
      { params: { q: query } }
    ))
  ).subscribe(items => names.push(items[0]?.name ?? ''));

  querySource.next('ab');
  const requestA = httpMock.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('q') === 'ab'
  );

  querySource.next('abc');
  expect(requestA.cancelled).toBeTrue();

  const requestB = httpMock.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('q') === 'abc'
  );
  requestB.flush([{ id: 1, name: 'Sản phẩm B' }]);

  expect(names).toEqual(['Sản phẩm B']);
  subscription.unsubscribe();
  httpMock.verify({ ignoreCancelled: true });
});
```

Ở test này, `Subject.next` phát query đồng bộ nên hành vi `switchMap` được cô lập. Nó chứng minh **cancellation của inner HTTP**, **không phải** timing/debounce của `toObservable`. Với `ProductSearchState` thật, bổ sung test tích hợp tạo component bằng `TestBed.createComponent()`, điều khiển Angular stabilization và đồng hồ ảo cho `debounceTime`, rồi kiểm tra `view` không hiển thị response của query cũ.

**Lưu ý quan trọng:** `TestRequest.cancelled` chứng minh consumer phía client đã hủy request; nó không thể chứng minh server không nhận yêu cầu. Trong kiểm thử mutation, cần thêm kiểm thử backend/API về ACK, retry, idempotency và revision nếu nghiệp vụ đòi hỏi.

### 14.4. Test selector NgRx không cần khởi động cả Store

```ts
import {
  CartFeatureState, selectTotalQuantity, selectIsEmpty
} from './cart.feature';

it('selector suy ra đúng từ cart feature state', () => {
  const cart: CartFeatureState = {
    lines: [
      { productId: 10, quantity: 2 },
      { productId: 20, quantity: 1 }
    ],
    selectedProductId: 10
  };

  expect(selectTotalQuantity.projector(cart.lines)).toBe(3);
  expect(selectIsEmpty.projector(cart.lines)).toBeFalse();
});
```

Ở đây test gọi `projector` của các selector có đúng một input là `lines`, để kiểm tra phép tính thuần mà không cần Store runtime. Thử nghiệm reducer riêng sẽ kiểm tra action tạo state mới mà không mutate state cũ; test integration Store/Effect chỉ cần thiết cho logic phối hợp thật.

## 15. Chi phí hiệu năng: suy ra không có nghĩa tính lại vô điều kiện

Một băn khoăn phổ biến: “Nếu không lưu `total` riêng, mỗi lần render sẽ tính lại toàn bộ mảng?”. Với `computed`/`createSelector`, kết quả thường được **memoize** theo dependency. Tuy nhiên, cần hiểu giới hạn thực tế:

- Khi `lines` thay đổi, computed `totalQuantity` sẽ cần đánh giá lại khi được đọc; phép `reduce` có chi phí tuyến tính theo số dòng.
- Khi người dùng chỉ mở/đóng dialog không liên quan đến `lines`, derived total thường không cần tính lại do dependency không đổi.
- Nếu một computed gọi nhiều helper tạo mảng rất lớn, vẫn có thể tốn CPU vào lần dependency thay đổi.
- Các `computed` lồng nhau có thể giúp phân chia phép tính và tái sử dụng; tránh tạo quá nhiều tầng chỉ để “trông reactive”.
- Không tối ưu bằng cách nhân đôi writable totals khi chưa đo hiệu năng và xác định chính sách nhất quán.

### 15.1. Dữ liệu lớn: dùng index và lựa chọn chiến lược

Nếu tìm `selectedItem` bằng `items().find(...)` trên 100.000 phần tử mỗi lần nguồn đổi, có thể tạo **computed index**:

```ts
import { computed, signal } from '@angular/core';

interface Item {
  readonly id: number;
  readonly name: string;
}

const items = signal<readonly Item[]>([]);
const selectedId = signal<number | null>(null);

const byId = computed(() => new Map(
  items().map(item => [item.id, item])
));

const selectedItem = computed(() => {
  const id = selectedId();
  return id === null ? null : byId().get(id) ?? null;
});
```

`byId` được xây lại khi `items` thay đổi, còn tìm theo ID là thao tác gần hằng số trong trường hợp thông thường. Với bảng lớn có phân trang server, không cần tải toàn bộ chỉ để làm index client; giữ scope data tương ứng phần đã tải.

### 15.2. Khi nào materialize total?

Trong backend hoặc state engine có hàng triệu bản ghi, tổng tiền có thể được lưu dưới dạng **materialized aggregate** để đọc nhanh. Khi đó phải có **invariant cập nhật tập trung**, transaction/reducer và test đồng bộ. “Giữ state tối thiểu” ở tầng UI không phủ nhận thiết kế read model/materialized view có version và consistency policy ở tầng khác.

Không nên dùng `effect(() => total.set(calc(...)))` như một cách tối ưu hóa mặc định: nó tạo thêm writable state có scheduling và tăng số điều kiện race. Nếu `computed` là đủ, hãy dùng computed.

## 16. Lỗi thiết kế thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Tổng tiền không khớp giỏ hàng. | Lưu `total` và `lines` độc lập, quên sync. | Suy ra tổng từ lines + giá + discount. |
| Đổi sản phẩm đã chọn nhưng phần tên vẫn cũ. | Giữ cả `selectedId` và writable `selectedProduct`. | Chỉ giữ ID, tra object hiện hành bằng computed/selector. |
| Filter đổi nhưng `visibleCount` không đổi. | Có writable count cập nhật thủ công. | `computed(() => visibleProducts().length)`. |
| Sửa giá sản phẩm nhưng dòng giỏ vẫn giá cũ ngoài ý định. | Dữ liệu catalog bị copy vào nhiều object giỏ. | Tham chiếu product ID và suy ra giá, **trừ khi** cần snapshot hóa đơn đã chốt. |
| UI đồng thời hiện loading, success và error. | Nhiều boolean/Signal độc lập. | Typed union state hoặc mô hình async có ràng buộc rõ. |
| GET của query cũ ghi đè kết quả mới. | Subscribe HTTP lồng nhau, thiếu cancel/key guard. | `switchMap`, typed request state và view check query. |
| Một request lỗi khiến những query sau không tải. | `catchError` làm kết thúc outer stream. | Bắt lỗi trong inner HTTP, chuyển thành error state. |
| `computed` tự gửi nhiều request hoặc side effect khó dự đoán. | Đặt I/O trong hàm tính lazy. | Tách I/O sang RxJS/service/NgRx Effect. |
| Có vòng ghi Signal dẫn xuất. | `effect` tự chép state qua lại. | Dùng `computed`/selector; chỉ cho một owner ghi nguồn. |
| Push vào mảng nhưng template/derived không cập nhật đúng. | Mutate tham chiếu source tại chỗ. | Cập nhật immutable bằng `set/update` với object/mảng mới. |
| UI không phản ánh nút Back/Forward. | Có cả writable URL state và local state. | URL làm nguồn sự thật khi cần deep link. |
| Form dirty/valid không khớp Signal tự tạo. | Copy FormGroup thành writable Signals riêng. | Giữ FormGroup là owner hoặc bridge notification rõ. |
| Một request GET được gửi nhiều lần. | Nhiều `AsyncPipe`/`toSignal` subscribe vào cold source khác nhau. | Chia sẻ stream ở owner phù hợp; cache theo key khi cần. |
| Component bị hủy mà polling vẫn chạy. | Subscription thuộc root service hoặc không teardown. | Chọn owner đúng, dùng `takeUntilDestroyed`/`AsyncPipe`/`toSignal`. |
| Hai phiên đăng nhập dùng chung dữ liệu cũ. | Root cache/Store chưa reset theo user/tenant. | Phân vùng và invalidate theo phiên, backend phân quyền. |
| Không biết đã xảy ra mấy lần click dù state cuối đúng. | Dùng state snapshot như event log. | Phát event/command riêng tại handler và lưu khi cần. |

## 17. Bài tập thực hành

### Bài 1 — Phân loại state nguồn và dẫn xuất

Một ứng dụng danh sách sản phẩm giữ: `products`, `query`, `sortMode`, `selectedId`, `filteredProducts`, `visibleCount`, `selectedProduct` và `hasSelection`. Hãy phân loại field nào cần lưu/được người dùng chọn độc lập và field nào nên dùng `computed`. Nếu API server xử lý filter và sort, mô hình thay đổi thế nào?

### Bài 2 — Sửa giỏ hàng có ba writable Signals

Cho code:

```ts
const lines = signal([{ id: 1, quantity: 2 }]);
const totalQuantity = signal(2);
const isEmpty = signal(false);
```

Viết lại để chỉ `lines` là writable; `totalQuantity` và `isEmpty` suy ra từ nó. Sau đó thêm command `removeItem(id)` bằng immutable update và kiểm tra kết quả khi xóa item cuối.

### Bài 3 — Tính toán giỏ hàng

Giả sử có bàn ID 10 giá **500.000 VND**, ghế ID 20 giá **200.000 VND**. Giỏ gồm **2 bàn, 1 ghế**, coupon **10%**. Tính tổng số lượng, subtotal, discount, grand total và nêu rõ thông tin nào cần lưu như state nguồn. Nếu giá bàn đổi thành 600.000 VND trước checkout, phép computed hiện hành sẽ cho kết quả gì?

### Bài 4 — Object được chọn bị stale

Ứng dụng giữ `selectedProductId = 7` và một writable `selectedProduct` chứa object `{id:7,name:'Bàn A'}`. Một HTTP GET mới cập nhật catalog thành `{id:7,name:'Bàn B'}`, nhưng selectedProduct vẫn là “Bàn A”. Hãy sửa mô hình với `computed` hoặc selector. Trường hợp nào việc giữ bản chụp “Bàn A” vẫn có ý nghĩa?

### Bài 5 — Mô hình loading/error/success

Đề xuất TypeScript union type cho màn hình tìm kiếm với các trạng thái `idle/loading/success/error`, trong đó success có `items` và error có `message`. Từ type này, viết `computed` cho `isLoading` và `resultCount`. Vì sao lưu thêm writable `isSuccess` và `hasError` là không cần thiết?

### Bài 6 — Search query và response lỗi thời

Người dùng gõ `ab`, rồi nhanh chóng đổi thành `abc`. GET `ab` đang chờ; GET `abc` đến sau. Hãy tổ chức luồng `query Signal → toObservable → debounceTime → distinctUntilChanged → switchMap(GET) → toSignal`, chỉ ra owner subscription và cách không cho response của `ab` hiển thị như kết quả của `abc`.

### Bài 7 — Form state và URL state

Một trang có form nhập email, filter có deep link `?page=3` và một modal đang mở. Hãy chọn owner đúng cho `email`, `form.valid`, `page`, `isModalOpen`. Field nào có thể là derived? Khi người dùng nhấn Back, điều gì phải thay đổi?

### Bài 8 — NgRx reducer và selector

Store giữ `lines` cùng `selectedProductId`. Hãy viết selector `selectTotalQuantity`, `selectIsEmpty` và `selectSelectedProduct` (giả sử Store có product entities). Tại sao không thêm `totalQuantity` vào reducer state rồi cập nhật trong mọi action?

### Bài 9 — Ngoại lệ hợp lệ

Một đơn hàng đã chốt lưu `unitPriceAtPurchase` và `grandTotalAtPurchase`, dù catalog hiện tại cũng có `price` và client có công thức tính. Có nên xóa các giá trị của hóa đơn để “tối thiểu hóa” không? Hãy giải thích về lịch sử, rounding, revision và nguồn sự thật.

### Bài 10 — Kiểm thử consistency

Với `CartDraftState`, hãy viết test: (a) hai lệnh add cho hai sản phẩm tạo tổng đúng; (b) command quantity 100 bị từ chối và không đổi state; (c) đổi giá trong catalog khiến subtotal computed đổi; (d) xóa product từ catalog trong khi giỏ còn tham chiếu khiến `canCheckout` false.

### Bài 11 — Event khác state

Hai kịch bản tạo cùng `count() === 3`: (A) một lệnh `set(3)`; (B) ba lần `update(n => n+1)`. Nếu nghiệp vụ cần audit **từng hành động người dùng**, có thể suy ra số event từ count cuối hay số lần `computed` chạy không? Cần giữ gì tại command handler?

### Bài 12 — Hiệu năng và materialized derived value

Một selector tổng hợp trên 200.000 phần tử tốn CPU khi nguồn liên tục đổi. Hãy liệt kê ít nhất ba lựa chọn trước khi tạo một writable `total` độc lập: chọn nguồn dữ liệu nhỏ hơn, index/normalize, memoization, phân trang/aggregation server, hoặc materialized view với chính sách version/invalidation.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. `products` là dữ liệu nguồn từ server/read model; `query`, `sortMode`, `selectedId` là lựa chọn độc lập. `filteredProducts`, `visibleCount`, `selectedProduct`, `hasSelection` là derived. Nếu filter/sort ở server, query/sort trở thành **request key**, còn response HTTP là một source bất đồng bộ riêng.
2. `const totalQuantity = computed(() => lines().reduce((s, x) => s + x.quantity, 0)); const isEmpty = computed(() => lines().length === 0);`; `removeItem(id) { lines.update(current => current.filter(item => item.id !== id)); }`. Xóa dòng cuối → quantity 0, isEmpty true.
3. Tổng số lượng **3**, subtotal **1.200.000 VND**, discount **120.000 VND**, grand total **1.080.000 VND**. State nguồn gồm catalog/giá hiện hành, dòng hàng/số lượng và coupon. Khi bàn tăng lên 600.000 VND: subtotal `2×600.000 + 200.000 = 1.400.000`; discount 140.000; grand total **1.260.000 VND**, nếu quy tắc “bản nháp theo giá catalog mới” được áp dụng.
4. Chỉ giữ `selectedId` và một nguồn `entities/products`; `selectedProduct = computed(() => entities()[selectedId()] ?? null)`. Giữ snapshot cũ khi đó là **giá/tên đã chốt tại một giao dịch**, được version hóa và có ý nghĩa lịch sử.
5. Dùng union `{status:'idle'} | {status:'loading',query} | {status:'success',query,items} | {status:'error',query,message}`. `isLoading = computed(() => state().status === 'loading')`; `resultCount = computed(() => state().status === 'success' ? state().items.length : 0)` (nên đọc state một lần để TypeScript narrow đúng). Hai boolean ghi độc lập tạo tổ hợp bất khả thi.
6. `switchMap` unsubscribe GET `ab` khi upstream phát `abc`, không cho inner cũ ghi response qua pipeline; `toSignal` sở hữu subscription trong service/component DI context. Trong thời gian debounce, computed view còn kiểm tra `request.query === query().trim()` để không hiển thị success cũ dưới query mới.
7. `FormGroup` sở hữu email và validation; `valid` suy từ form rule, không cần Signal copy. URL là owner của page để Back/Forward hoạt động; component-local Signal giữ modal state. Khi Back, `ActivatedRoute.queryParamMap` đổi và view/request phải phản ánh page mới.
8. Các selector dùng `createSelector` từ `lines`/entities để suy ra quantity, empty và selectedProduct. Thêm writable total chỉ làm tăng invariant cần duy trì, dễ lệch nếu reducer bỏ sót một action.
9. **Không.** Giá và tổng tiền hóa đơn đã chốt là **thông tin lịch sử authoritative** gắn với thời điểm, revision, chính sách thuế/làm tròn và xác nhận server; catalog hiện tại không được phép thay đổi hóa đơn cũ.
10. Tính đúng các kỳ vọng số học trong test mục 14; test quantity 100 từ chối, references không đổi; setCatalog giá mới tự làm subtotal cập nhật; thiếu product khiến `missingProductCount > 0` và `canCheckout === false`.
11. Không thể suy ra các action riêng chỉ từ state cuối hoặc số lần computed callback chạy. Phát event có `type`, `id/sequence`, `occurredAt` và payload tại **command handler**; nếu không được mất, cần durable log/ACK và idempotency.
12. Đo lại chi phí trước; giới hạn nguồn dữ liệu, dùng index theo ID, memoization/selector chia nhỏ, server aggregate hoặc pagination. Nếu materialize total, phải có owner, transaction/reducer, version/invalidation và test consistency rõ ràng.

</details>

## 18. Checklist trước khi thêm một field vào state

Mỗi khi định thêm một `signal(...)`, một property Store hoặc một biến trong service, hãy tự hỏi:

1. **Nguồn sự thật:** Đây là dữ liệu thực cần giữ hay là công thức từ field đã tồn tại?
2. **Quyền ghi:** Ai là owner? Có bất kỳ consumer nào khác cũng đang giữ một bản sao writable của cùng thông tin không?
3. **Dẫn xuất:** Có thể dùng `computed`/selector để suy ra đồng bộ từ nguồn không? Có phải kết quả cần ghi lịch sử riêng?
4. **Async:** Giá trị phụ thuộc HTTP server, hay chỉ phụ thuộc state client? Có loading/error/version của request đúng không?
5. **Trạng thái hợp lệ:** Có boolean nào tạo ra tổ hợp bất khả thi? Discriminated union có rõ hơn không?
6. **Mutability:** Update có tạo object/array mới? `asReadonly` có bị hiểu nhầm thành deep-freeze không?
7. **Scope:** Component, FormGroup, Router URL, flow service, NgRx Store hay backend mới là owner?
8. **Events:** Đang cần snapshot hiện tại hay bắt buộc giữ **từng thao tác**? Có event stream/ACK tương ứng chưa?
9. **Performance:** Đã đo chi phí của phép dẫn xuất chưa? Memoization/index có giải quyết được trước khi phải materialize không?
10. **Tests:** Có test từ chối command, tính lại derived, stale response, teardown và hai owner độc lập chưa?

## 19. Tổng kết

**Giữ state tối thiểu và suy ra thông tin còn lại** là cách giảm số nguồn sự thật mà ứng dụng phải giữ nhất quán. Với Angular, những lựa chọn độc lập và dữ liệu nguồn thuộc **`signal`/FormGroup/URL/Store/backend** tùy vòng đời; những giá trị tính được từ chúng thuộc **`computed` hoặc NgRx selector**. RxJS và `toSignal` điều phối **kết quả server bất đồng bộ** với loading/error và hủy GET lỗi thời, không buộc ta nhân thêm các writable totals hoặc boolean status mâu thuẫn.

Nguyên tắc này không xóa các **sự thật lịch sử, event bắt buộc, snapshot đã chốt hoặc cache có version**. Khi một giá trị cần được lưu riêng vì nghiệp vụ hoặc hiệu năng, hãy đặt owner và chính sách cập nhật/invalidation rõ ràng. Kết quả là mô hình trạng thái **ít dư thừa, dễ đọc, tránh vòng đồng bộ bằng effect, không lẫn dữ liệu cũ với mới và dễ kiểm thử các chuyển đổi trạng thái**.
