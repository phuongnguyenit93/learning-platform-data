# Tách truy vấn dữ liệu khỏi lệnh cập nhật khi có lợi

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, ứng dụng Angular cần quản lý giá trị hiện tại bằng **Signals**, điều phối sự kiện và công việc bất đồng bộ bằng **RxJS**, đồng thời có thể dùng **NgRx** cho trạng thái tập trung. Khi nhiều component cùng dùng một dịch vụ trạng thái, câu hỏi không chỉ là “lưu Signal ở đâu?” mà còn là: **người dùng dịch vụ được phép *đọc* những gì và được phép *ra lệnh thay đổi* những gì?**

Một dịch vụ vừa công bố `WritableSignal` cho mọi component tự sửa, vừa tải HTTP mỗi khi có ai đọc, vừa lưu dữ liệu lên server trong một `computed` sẽ khó dự đoán. Với những state có quy tắc nghiệp vụ hoặc được nhiều consumer sử dụng, ta có thể **tách truy vấn dữ liệu (queries)** khỏi **lệnh cập nhật (commands)**: phía đọc trả về giá trị hoặc giá trị dẫn xuất; phía ghi nhận ý định, kiểm tra bất biến và thay đổi trạng thái theo một đường rõ ràng.

Bài thuộc chương **Dịch vụ trạng thái**, tập trung vào chữ **“khi có lợi”**. Đây là nguyên tắc tách trách nhiệm tại ranh giới dịch vụ (thường gọi là *Command–Query Separation*, CQS), **không bắt buộc** dùng hai database, hai ứng dụng hay triển khai kiến trúc CQRS hoàn chỉnh. Chúng ta sẽ quyết định khi nào tách, khi nào giữ đơn giản, cách viết API với Signals, xử lý HTTP/cancellation và kiểm thử các chuyển đổi trạng thái.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **query** trả lời “trạng thái hiện tại là gì?” với **command** thể hiện “hãy thực hiện thay đổi này”.
2. Nhận diện trường hợp đáng tách API đọc/ghi: nhiều consumer, nhiều bất biến, I/O bất đồng bộ, yêu cầu audit hoặc cần test độc lập.
3. Thiết kế dịch vụ Angular giữ `WritableSignal` **private**, công bố `Signal<T>`/`computed` để đọc và method có tên nghiệp vụ để ghi.
4. Phân biệt query **đọc state trong bộ nhớ** với query **lấy dữ liệu từ backend** để không che giấu I/O trong getter.
5. Mô hình hóa command đồng bộ, command bất đồng bộ và phản hồi `loading/success/error`; lựa chọn `switchMap`, `concatMap`, `mergeMap`, `exhaustMap` theo yêu cầu.
6. Giữ rõ **một nguồn sự thật**, quyền sở hữu subscription và vòng đời của component, flow hoặc root service.
7. Kiểm thử tính thuần của query, bất biến của command, chính sách hủy request và kết quả đến muộn.

## 2. Query và command: hai hợp đồng khác nhau

**Query** là thao tác **hỏi/đọc**. Nó không nên làm thay đổi dữ liệu nghiệp vụ chỉ vì có consumer muốn biết một giá trị:

- “Có bao nhiêu sản phẩm trong giỏ?”
- “Tổng tiền hiện tại là bao nhiêu?”
- “Bản nháp đang hợp lệ không?”
- “Trạng thái lần lưu gần nhất là gì?”

**Command** là thao tác **yêu cầu thay đổi** và có thể bị từ chối theo quy tắc nghiệp vụ:

- “Thêm sản phẩm 7 với số lượng 2.”
- “Đổi số lượng mặt hàng 7 thành 4.”
- “Xóa sản phẩm 7.”
- “Lưu bản nháp hiện tại lên server.”

```text
                    COMPONENT / UI
                          │
            ┌─────────────┴──────────────┐
            ▼                            ▼
     QUERY / READ API             COMMAND / WRITE API
     lines()                      addProduct(...)
     subtotalVnd()                changeQuantity(...)
     canSave()                    removeProduct(...)
     savePhase()                  requestSave(...)
            │                            │
            │                     validate / execute
            │                            │
            └────────> STATE OWNER <─────┘
                      private signals
                          │
                  (khi cần I/O)
                          ▼
                    RxJS / HTTP
```

Một contract hữu ích: **gọi query không tạo ra thay đổi nghiệp vụ**, còn **gọi command có thể tạo thay đổi** và nên có tên diễn đạt ý định. Điều này giúp người đọc code không phải đoán xem `getCart()` có bí mật xóa cart, mở WebSocket hay gửi request ghi dữ liệu không.

### 2.1. CQS ở mức dịch vụ không đồng nghĩa CQRS toàn hệ thống

| Khái niệm | Ý nghĩa thực tế trong bài |
| --- | --- |
| **Command–Query Separation (CQS)** | Quy ước API: phía đọc không tự làm thay đổi state nghiệp vụ, phía ghi có đường cập nhật rõ ràng. |
| **CQRS** | Mẫu kiến trúc rộng hơn, có thể tách read model/write model, pipeline hoặc kho lưu trữ. Không bắt buộc cho state Angular. |
| **NgRx Store** | Một lựa chọn có action/reducer/selector rõ; có thể giúp tách đọc/ghi, nhưng không phải điều kiện để áp dụng CQS. |
| **Signal service** | Một service có private writable Signal, public read-only Signal/`computed` và các command methods. |
| **Server-state query** | Có thể cần I/O khi đăng ký vào Observable; phải biểu diễn thời điểm tải, cache, lỗi và vòng đời, không giả vờ rằng đó chỉ là getter đồng bộ. |

Mục tiêu là **giảm sự mơ hồ trong quyền đọc/ghi**, không thêm tầng abstraction chỉ để tuân một khẩu hiệu kiến trúc.

## 3. Khi nào tách mang lại lợi ích?

| Tình huống | Nếu không tách | Lợi ích khi tách |
| --- | --- | --- |
| Nhiều component cùng dùng giỏ hàng | Mỗi nơi có thể `set` một dạng state khác nhau. | Command tập trung kiểm tra số lượng, định dạng và invariant. |
| Một phép tính dùng ở nhiều template | Có người tự cập nhật `total` sai hoặc quên cập nhật. | `computed` đọc state nguồn, không có setter cho tổng tiền. |
| Lưu form có loading/error | `save()` vừa trả data vừa bí mật subscribe, dễ gọi lặp. | Lệnh lưu và query trạng thái lưu là hai API dễ kiểm thử. |
| HTTP trả kết quả lỗi thời | Component tự subscribe nhiều request. | Chọn `switchMap`/version guard ở owner của công việc. |
| Quyền cập nhật theo nghiệp vụ | UI sửa trực tiếp private fields hoặc object đang được share. | Chỉ cho phép `add`, `remove`, `confirm` qua command method. |
| Cần audit một số thao tác | Nhìn state cuối không biết thao tác nào đã diễn ra. | Command/event có danh tính riêng; state chỉ biểu diễn kết quả. |
| Dữ liệu phục vụ nhiều luồng | Khó biết ai chịu trách nhiệm reset và cleanup. | Scope owner và query/command API được xác định rõ. |

Ngược lại, **một toggle cục bộ** chỉ được một component dùng thường không cần tạo service riêng:

```ts
import { signal } from '@angular/core';

const isOpen = signal(false);

function toggle(): void {
  isOpen.update(value => !value);
}

console.log(isOpen()); // Đọc state hiện tại.
```

Đây đã là một sự tách trách nhiệm đủ rõ: `isOpen()` để đọc, `toggle()` để đổi. Không cần dựng CommandBus, QueryBus, ba lớp interface và event store chỉ để mở một popup.

## 4. Anti-pattern: một API vừa đọc vừa tự thay đổi state

Giả sử component gọi `getItems()` trong template hoặc `computed`:

```ts
// KHÔNG NÊN: hàm tưởng là query nhưng lại có side effect.
class UnsafeCart {
  private readonly _items = signal<readonly string[]>([]);

  getItems(): readonly string[] {
    if (this._items().length === 0) {
      this._items.set(['sản phẩm mặc định']); // Ghi lén state khi đọc.
    }
    return this._items();
  }
}
```

Với thiết kế này, **lần đọc đầu tiên** có thể thay đổi state. Một test, một component khác hoặc một lần change detection có thể vô tình kích hoạt hành vi ghi. API không còn dễ hiểu và kiểm thử query không còn độc lập với command.

Lỗi nghiêm trọng hơn là khởi tạo HTTP trong getter:

```ts
// KHÔNG NÊN: giả định đã có http và signal items.
function getItems(): readonly ItemDto[] {
  http.get<readonly ItemDto[]>('/api/items')
    .subscribe(response => items.set(response));
  return items();
}
```

Nếu template gọi `getItems()` nhiều lần, mỗi lần có thể khởi tạo **một HTTP subscription mới**. Đồng thời kết quả trả về là **snapshot cũ**, không phải response vừa fetch. Tách ra:

- Query: `items()` hoặc `visibleItems()` trả state đã có.
- Command/trigger tải: `loadItems()`, thay đổi query/search intent hoặc một resource pipeline được tạo một lần.
- Trạng thái bất đồng bộ: `loading/error/success` có kiểu rõ, không dựa vào “mảng rỗng” để đại diện mọi trường hợp.

**Không đặt POST hoặc HTTP trong `computed`** chỉ vì nó đọc Signal. `computed` cần tính toán thuần và có thể lazy/memoized; I/O cần owner, trigger, error handling và teardown riêng.

## 5. Dịch vụ trạng thái đồng bộ: read model và command rõ ràng

Ta xây dựng một giỏ hàng bản nháp trong một màn hình. Các quy tắc minh họa:

- Mã sản phẩm phải là số nguyên dương; tên không được rỗng; đơn giá VND phải hữu hạn và không âm.
- Mỗi loại sản phẩm có số lượng nguyên từ **1 đến 99**.
- Thêm một sản phẩm đã có sẽ tăng số lượng, không thêm dòng trùng mã.
- Thao tác không hợp lệ phải **không đổi state** và trả một kết quả có kiểu, để UI xử lý rõ.
- Component được phép đọc danh sách và tổng tiền nhưng không được gọi `set` vào nguồn sự thật.

### 5.1. Mô hình typed

```ts
// cart-draft.state.ts — kiểu dữ liệu
export interface CatalogProduct {
  readonly id: number;
  readonly name: string;
  readonly priceVnd: number;
}

export interface CartLine {
  readonly productId: number;
  readonly name: string;
  readonly unitPriceVnd: number;
  readonly quantity: number;
}

export type CartCommandResult =
  | { ok: true }
  | {
      ok: false;
      reason: 'invalid-product' | 'invalid-quantity' |
              'quantity-limit' | 'not-found';
    };
```

`CartCommandResult` biểu diễn command có thể **được chấp nhận hoặc bị từ chối**. Nó không nhất thiết dùng exception cho một lỗi validation bình thường. Sau này nếu có server, phải tách kết quả **chấp nhận command tại client** khỏi **server xác nhận thành công**.

### 5.2. Service: private writable Signal, public query, named commands

```ts
// cart-draft.state.ts — triển khai đầy đủ
import {
  Injectable, Signal, computed, signal
} from '@angular/core';

export interface CatalogProduct {
  readonly id: number;
  readonly name: string;
  readonly priceVnd: number;
}

export interface CartLine {
  readonly productId: number;
  readonly name: string;
  readonly unitPriceVnd: number;
  readonly quantity: number;
}

export type CartCommandResult =
  | { ok: true }
  | { ok: false; reason: 'invalid-product' | 'invalid-quantity' |
                        'quantity-limit' | 'not-found' };

@Injectable()
export class CartDraftState {
  private readonly _lines = signal<readonly CartLine[]>([]);
  private readonly _version = signal(0);

  // QUERY API: đọc state và các giá trị dẫn xuất.
  readonly lines: Signal<readonly CartLine[]> = this._lines.asReadonly();
  readonly version = this._version.asReadonly();

  readonly distinctProductCount = computed(() => this._lines().length);

  readonly totalQuantity = computed(() =>
    this._lines().reduce((sum, line) => sum + line.quantity, 0)
  );

  readonly subtotalVnd = computed(() =>
    this._lines().reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    )
  );

  readonly canSave = computed(() => this._lines().length > 0);

  // Query trả snapshot. Đọc lại khi muốn dữ liệu mới.
  getLineSnapshot(productId: number): CartLine | undefined {
    const line = this._lines().find(x => x.productId === productId);
    return line ? { ...line } : undefined;
  }

  // COMMAND API: cập nhật có kiểm tra nghiệp vụ.
  addProduct(product: CatalogProduct, quantity = 1): CartCommandResult {
    if (
      !Number.isInteger(product.id) || product.id <= 0 ||
      !product.name.trim() ||
      !Number.isFinite(product.priceVnd) || product.priceVnd < 0
    ) {
      return { ok: false, reason: 'invalid-product' };
    }
    if (!Number.isInteger(quantity) || quantity < 1) {
      return { ok: false, reason: 'invalid-quantity' };
    }

    const existing = this._lines().find(
      line => line.productId === product.id
    );
    if ((existing?.quantity ?? 0) + quantity > 99) {
      return { ok: false, reason: 'quantity-limit' };
    }

    this._lines.update(current => {
      if (existing) {
        return current.map(line =>
          line.productId === product.id
            ? { ...line, quantity: line.quantity + quantity }
            : line
        );
      }

      return [
        ...current,
        {
          productId: product.id,
          name: product.name.trim(),
          unitPriceVnd: product.priceVnd,
          quantity
        }
      ];
    });
    this.bumpVersion();
    return { ok: true };
  }

  changeQuantity(productId: number, quantity: number): CartCommandResult {
    if (!Number.isInteger(quantity) || quantity < 1 || quantity > 99) {
      return { ok: false, reason: 'invalid-quantity' };
    }
    if (!this._lines().some(line => line.productId === productId)) {
      return { ok: false, reason: 'not-found' };
    }

    this._lines.update(current => current.map(line =>
      line.productId === productId
        ? { ...line, quantity }
        : line
    ));
    this.bumpVersion();
    return { ok: true };
  }

  removeProduct(productId: number): CartCommandResult {
    if (!this._lines().some(line => line.productId === productId)) {
      return { ok: false, reason: 'not-found' };
    }
    this._lines.update(current =>
      current.filter(line => line.productId !== productId)
    );
    this.bumpVersion();
    return { ok: true };
  }

  clear(): void {
    if (this._lines().length === 0) return;
    this._lines.set([]);
    this.bumpVersion();
  }

  private bumpVersion(): void {
    this._version.update(current => current + 1);
  }
}
```

**Nhìn vào bề mặt API:** Consumer có thể đọc `draft.lines()`, `draft.totalQuantity()`, `draft.subtotalVnd()`, `draft.canSave()` nhưng **không có quyền** gọi `draft.lines.set(...)`. Muốn thay đổi, nó gọi `addProduct`, `changeQuantity`, `removeProduct` hoặc `clear`.

Đây là một ví dụ **tách đọc/ghi mà không cần NgRx**. `computed` tính tổng tiền từ các dòng hiện hành; không có Signal tổng tiền riêng phải tự đồng bộ bằng `effect`.

Giá `priceVnd` trong ví dụ là **giá để hiển thị bản nháp ở client**, không phải giá được backend chấp nhận thanh toán. Khi thực hiện giao dịch thật, backend phải tự kiểm tra sản phẩm, giá, quyền mua và tồn kho thay vì tin trực tiếp số tiền gửi từ trình duyệt.

### 5.3. Vì sao không trực tiếp trả WritableSignal?

Nếu công bố `readonly lines = signal<CartLine[]>([])` dưới dạng public writable Signal, một component có thể gọi:

```ts
// KHÔNG NÊN nếu component tự ghi vào Signal dịch vụ:
draft.lines.set([
  { productId: 7, name: 'Ghế', unitPriceVnd: -1000, quantity: -3 }
]);
```

Nó bỏ qua validation và có thể làm tổng tiền sai. Với mô hình ở trên, quyền ghi được giới hạn ở **command methods**, nên quy tắc “quantity 1..99, giá không âm” nằm tại một nơi.

`asReadonly()` ngăn sửa **qua API Signal**, **không deep-freeze object hoặc array**. Vì thế `CartLine` có các thuộc tính `readonly`, `lines` dùng `readonly CartLine[]`, và mỗi command tạo object/mảng mới. Trong hệ thống có dữ liệu object lồng nhau, cần clone trên đường dẫn thay đổi và cẩn trọng với tham chiếu object rò rỉ ra ngoài.

### 5.4. Query trả snapshot khác query có tính phản ứng

`draft.getLineSnapshot(7)` trả một **object tại thời điểm gọi**. Nếu sau đó command cập nhật quantity, object đã trả về **không tự thay đổi**. Ngược lại, `draft.lines` là một Signal: đọc `draft.lines()` trong template hoặc `computed` sẽ tạo dependency phù hợp.

```ts
// Trong một consumer đã có draft: CartDraftState.
const oldLine = draft.getLineSnapshot(7);
draft.changeQuantity(7, 4);

console.log(oldLine?.quantity); // Snapshot trước đó.
console.log(draft.getLineSnapshot(7)?.quantity); // 4, nếu có sản phẩm 7.
```

Một query method **có đọc Signal bên trong** vẫn có thể tham gia dependency tracking nếu được gọi trong `computed`/template, nhưng để API rõ ràng, những giá trị dùng liên tục trong view nên được công bố dưới dạng `Signal<T>`/`computed` thay vì getter có hành vi khó đoán.

## 6. Cách component sử dụng dịch vụ đọc/ghi

```ts
// cart-draft.component.ts
import { Component, inject, signal } from '@angular/core';
import {
  CartDraftState, CartCommandResult
} from './cart-draft.state';
import { CartDraftSaveService } from './cart-draft-save.service';
import { CartSaveButtonComponent } from './cart-save-button.component';

@Component({
  selector: 'app-cart-draft',
  standalone: true,
  imports: [CartSaveButtonComponent],
  providers: [CartDraftState, CartDraftSaveService],
  template: `
    <button type="button" (click)="addChair()">
      Thêm ghế
    </button>

    @for (line of draft.lines(); track line.productId) {
      <p>
        {{ line.name }}: {{ line.quantity }} × {{ line.unitPriceVnd }}
        <button type="button" (click)="increase(line.productId)">
          +1
        </button>
        <button type="button" (click)="remove(line.productId)">
          Xóa
        </button>
      </p>
    } @empty {
      <p>Giỏ đang trống.</p>
    }

    <p>Số lượng: {{ draft.totalQuantity() }}</p>
    <p>Tạm tính (VND): {{ draft.subtotalVnd() }}</p>
    @if (feedback()) {
      <p role="status">{{ feedback() }}</p>
    }
    <app-cart-save-button />
  `
})
export class CartDraftComponent {
  readonly draft = inject(CartDraftState);
  readonly feedback = signal('');

  addChair(): void {
    this.report(this.draft.addProduct({
      id: 7, name: 'Ghế', priceVnd: 200_000
    }));
  }

  increase(id: number): void {
    const current = this.draft.getLineSnapshot(id);
    if (!current) return;
    this.report(this.draft.changeQuantity(id, current.quantity + 1));
  }

  remove(id: number): void {
    this.report(this.draft.removeProduct(id));
  }

  private report(result: CartCommandResult): void {
    this.feedback.set(
      result.ok ? '' : 'Không thực hiện được: ' + result.reason
    );
  }
}
```

Template **chỉ đọc queries** để hiển thị. Event handlers phát **commands** theo ý định, không tự sửa mảng. Phần `feedback` là state trình bày của component, không cần đặt chung vào domain service. Với `providers: [CartDraftState, CartDraftSaveService]`, mỗi instance `CartDraftComponent` sở hữu **một cặp dịch vụ chung cho giỏ và nút Lưu con**. Thành phần `CartSaveButtonComponent` ở mục 8 inject đúng `CartDraftSaveService` này, còn service Lưu inject **cùng `CartDraftState`** từ injector cha.

Nếu các bước của một checkout cần cùng bản nháp, chuyển **cả hai provider** lên component cha của flow (hoặc scope feature phù hợp) và không khai báo provider trùng ở component con. Nếu đặt `providedIn: 'root'` chỉ để “chia sẻ cho tiện”, dễ giữ bản nháp từ flow/phiên trước khi người dùng đã rời màn hình. Cần thiết kế **reset**, logout và scope theo quyền sở hữu dữ liệu.

## 7. Không phải mọi thứ “đọc” đều là truy vấn đồng bộ thuần

Có hai lớp đọc cần phân biệt:

1. **Đọc trạng thái đã có ở client:** `lines()`, `subtotalVnd()`, `canSave()`. Những query này nên thuần, đồng bộ, không I/O.
2. **Yêu cầu dữ liệu từ server:** `http.get(...)`, search, refresh, polling. Đây là **I/O bất đồng bộ** dù HTTP method tên là GET. Cần owner để khởi tạo, hủy, ghi nhận lỗi, cache và làm mới.

Trong RxJS, một Observable HTTP thường **cold**: gọi `http.get` tạo mô tả request, **subscribe** mới bắt đầu thực thi. Vì vậy API kiểu `fetchProducts(): Observable<ProductDto[]>` có thể là một *server query*, nhưng subscriber vẫn phải biết rằng mỗi lần subscribe có thể gửi request mới. Đừng coi “tên method là get” là bằng chứng hoàn toàn không có side effect.

### 7.1. Tách resource API và state hiển thị

```ts
// products-api.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface ProductDto {
  id: number;
  name: string;
}

@Injectable({ providedIn: 'root' })
export class ProductsApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly ProductDto[]> {
    return this.http.get<readonly ProductDto[]>('/api/products', {
      params: { q: query }
    });
  }
}
```

Lớp này định nghĩa **hợp đồng lấy dữ liệu từ server**. Nó không có một getter trả dữ liệu đã tải mà bí mật gọi `subscribe()`. Consumer hoặc resource service quyết định **khi nào subscribe, hủy và xử lý kết quả**.

### 7.2. Signal giữ query hiện tại; RxJS sở hữu thời gian và I/O

```ts
// product-search.state.ts
import { Injectable, computed, inject, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import {
  catchError, debounceTime, distinctUntilChanged,
  map, of, startWith, switchMap
} from 'rxjs';
import { ProductsApi, ProductDto } from './products-api.service';

type SearchState =
  | { status: 'idle' }
  | { status: 'loading'; query: string }
  | { status: 'success'; query: string; items: readonly ProductDto[] }
  | { status: 'error'; query: string; message: string };

@Injectable()
export class ProductSearchState {
  private readonly api = inject(ProductsApi);

  private readonly _query = signal('');

  // READ API
  readonly query = this._query.asReadonly();

  private readonly result$ = toObservable(this._query).pipe(
    map(query => query.trim()),
    debounceTime(300),
    distinctUntilChanged(),
    switchMap(query => {
      if (query.length < 2) {
        return of<SearchState>({ status: 'idle' });
      }

      return this.api.search(query).pipe(
        map((items): SearchState => ({
          status: 'success', query, items
        })),
        catchError(() => of<SearchState>({
          status: 'error',
          query,
          message: 'Không thể tải sản phẩm'
        })),
        startWith({ status: 'loading', query } as SearchState)
      );
    })
  );

  readonly state = toSignal(this.result$, {
    initialValue: { status: 'idle' } as SearchState
  });

  readonly resultCount = computed(() => {
    const current = this.state();
    return current.status === 'success' ? current.items.length : 0;
  });

  // WRITE API
  setQuery(query: string): void {
    this._query.set(query);
  }
}
```

`ProductSearchState` nên được provide trong **scope màn hình/tính năng** (ví dụ `providers` của component). `toSignal` subscribe **ngay khi được tạo trong injection context** và mặc định dọn subscription theo vòng đời context. `switchMap` chỉ quan sát inner request mới nhất; request cũ chưa hoàn thành được unsubscribe khi query mới qua pipeline. `catchError` nằm trong inner để lỗi một lần tải không làm chết luồng tìm kiếm về sau.

**Ở đây có hai loại command rất khác nhau:**

- `setQuery('ghế')`: command **đồng bộ** đổi query state của UI. Nó không hứa rằng HTTP đã thành công.
- Việc subscribe HTTP: **tác vụ bất đồng bộ** do pipeline tài nguyên sở hữu, được kích hoạt theo query hiện hành đã đi qua `debounceTime`/`distinctUntilChanged`.

`toObservable(signal)` quan sát **state đã ổn định**, nhiều lần `set` đồng bộ có thể được gộp. Với tìm kiếm latest-only, đó thường là hành vi mong muốn. Nếu nghiệp vụ cần ghi nhận **mọi event** của người dùng, phải tạo event/command stream riêng ở ranh giới thao tác, không suy từ mọi lần phát `toObservable`.

## 8. Command bất đồng bộ: “đã nhận lệnh” khác “đã lưu thành công”

Với dữ liệu gửi lên server, method `save()` không nên trả một giá trị khiến consumer tưởng yêu cầu đã hoàn tất ngay khi nó chỉ mới được nhận tại client. Hãy tách:

- **Command đầu vào:** người dùng nhấn Lưu; kiểm tra dữ liệu và trạng thái đang gửi.
- **I/O:** một subscription duy nhất thực hiện HTTP theo chính sách rõ ràng.
- **Query kết quả:** `savePhase()` cho biết `idle/saving/saved/outdated/error`.

Ví dụ dưới đây cố ý chọn chính sách **không nhận yêu cầu Lưu thứ hai khi yêu cầu thứ nhất còn chạy**. Điều này phù hợp với nút “Lưu bản nháp”, nhưng **không phù hợp** với command bắt buộc xử lý mọi lần (thanh toán/audit), nơi cần queue/ack riêng.

### 8.1. Typed trạng thái lưu

```ts
// cart-draft-save.service.ts — kiểu minh họa
export type SavePhase =
  | { status: 'idle' }
  | { status: 'saving'; snapshotVersion: number }
  | { status: 'saved'; snapshotVersion: number; serverRevision: string }
  | { status: 'outdated'; snapshotVersion: number; serverRevision: string }
  | { status: 'error'; snapshotVersion: number; message: string };

export type SaveCommandResult =
  | { ok: true }
  | { ok: false; reason: 'empty-draft' | 'busy' };
```

`outdated` nghĩa là **server xác nhận lưu snapshot cũ**, nhưng người dùng đã chỉnh bản nháp trong lúc request chạy; vì thế **không được tuyên bố bản nháp đang hiển thị là đã được lưu**.

### 8.2. Service gửi một command trên mỗi lần Lưu hợp lệ

```ts
// cart-draft-save.service.ts
import {
  DestroyRef, Injectable, computed, inject, signal
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  Subject, catchError, exhaustMap, map, of
} from 'rxjs';
import { CartDraftState, CartLine } from './cart-draft.state';

interface SaveRequest {
  localVersion: number;
  lines: readonly CartLine[];
}
interface SaveResponse {
  serverRevision: string;
}

type SavePhase =
  | { status: 'idle' }
  | { status: 'saving'; snapshotVersion: number }
  | { status: 'saved'; snapshotVersion: number; serverRevision: string }
  | { status: 'outdated'; snapshotVersion: number; serverRevision: string }
  | { status: 'error'; snapshotVersion: number; message: string };

type SaveCommandResult =
  | { ok: true }
  | { ok: false; reason: 'empty-draft' | 'busy' };

@Injectable()
export class CartDraftSaveService {
  private readonly http = inject(HttpClient);
  private readonly draft = inject(CartDraftState);
  private readonly destroyRef = inject(DestroyRef);

  private readonly saveRequests$ = new Subject<SaveRequest>();
  private readonly _phase = signal<SavePhase>({ status: 'idle' });

  // QUERY API: trạng thái hiện tại của công việc đang sở hữu.
  readonly phase = this._phase.asReadonly();
  readonly isSaving = computed(() => this._phase().status === 'saving');

  constructor() {
    this.saveRequests$.pipe(
      exhaustMap(request => {
        this._phase.set({
          status: 'saving',
          snapshotVersion: request.localVersion
        });

        return this.http.post<SaveResponse>(
          '/api/cart-draft',
          { lines: request.lines }
        ).pipe(
          map(response => ({
            ok: true as const,
            request,
            response
          })),
          catchError(() => of({
            ok: false as const,
            request
          }))
        );
      }),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(result => {
      if (!result.ok) {
        this._phase.set({
          status: 'error',
          snapshotVersion: result.request.localVersion,
          message: 'Không lưu được bản nháp'
        });
      } else if (this.draft.version() !== result.request.localVersion) {
        this._phase.set({
          status: 'outdated',
          snapshotVersion: result.request.localVersion,
          serverRevision: result.response.serverRevision
        });
      } else {
        this._phase.set({
          status: 'saved',
          snapshotVersion: result.request.localVersion,
          serverRevision: result.response.serverRevision
        });
      }
    });
  }

  // COMMAND API: chỉ tiếp nhận yêu cầu, KHÔNG hứa đã lưu thành công.
  requestSave(): SaveCommandResult {
    if (!this.draft.canSave()) {
      return { ok: false, reason: 'empty-draft' };
    }
    if (this.isSaving()) {
      return { ok: false, reason: 'busy' };
    }

    const request: SaveRequest = {
      localVersion: this.draft.version(),
      // Chụp dữ liệu lúc ra lệnh; không giữ mutable array đang được sửa.
      lines: this.draft.lines().map(line => ({ ...line }))
    };

    this.saveRequests$.next(request);
    return { ok: true };
  }
}
```

Ví dụ này minh họa một **owner duy nhất của I/O**:

1. `requestSave()` là command, kiểm tra điều kiện và phát **một ý định** cho `Subject` đã có consumer trong constructor.
2. `exhaustMap` xử lý một request và **không chạy chồng** request trong thời gian `saving`. `requestSave()` còn chủ động trả `busy` để UI biết lệnh thứ hai không được chấp nhận.
3. `catchError` nằm trong từng request, chuyển lỗi mạng thành kết quả có kiểu; một lỗi không dừng cả subscription theo dõi command.
4. `takeUntilDestroyed` được đặt ở cuối chuỗi, nên khi owner bị hủy, cả subscription ngoài và HTTP inner đang chạy được dọn.
5. `phase()` và `isSaving()` là query; component đọc để hiển thị trạng thái hoặc disable nút, **không có getter tự gửi HTTP**.
6. `version()` ghi nhận phiên bản chỉnh sửa cục bộ. Khi server trả kết quả của snapshot cũ, phase là `outdated`, không hiển thị “Đã lưu bản nháp mới nhất” một cách sai lệch.

### 8.3. Component gọi command và đọc phase

```ts
// cart-save-button.component.ts
import { Component, inject, signal } from '@angular/core';
import {
  CartDraftSaveService
} from './cart-draft-save.service';

@Component({
  selector: 'app-cart-save-button',
  standalone: true,
  template: `
    <button
      type="button"
      [disabled]="save.isSaving()"
      (click)="saveDraft()"
    >
      Lưu bản nháp
    </button>
    <p>Trạng thái lưu: {{ save.phase().status }}</p>
    @if (message()) {
      <p role="status">{{ message() }}</p>
    }
  `
})
export class CartSaveButtonComponent {
  readonly save = inject(CartDraftSaveService);
  readonly message = signal('');

  saveDraft(): void {
    const acceptance = this.save.requestSave();
    this.message.set(
      acceptance.ok ? 'Đã nhận yêu cầu lưu' :
      'Không thể tiếp nhận: ' + acceptance.reason
    );
  }
}
```

Ở mục 6, `CartDraftComponent` provide **cả `CartDraftState` và `CartDraftSaveService`** rồi render nút Lưu bên trong, nên nút và phần giỏ thực sự chia sẻ một owner. **Đừng** thêm `CartDraftState` vào `providers` của riêng nút Lưu: nó sẽ lấy một bản nháp khác với phần còn lại của trang. Với các thao tác ghi cần tiếp tục sau khi view đóng, owner HTTP phải có scope dài hơn hoặc cơ chế tác vụ riêng, thay vì mặc định hủy cùng component.

**Lưu ý backend:** Mã trên chỉ tránh đánh dấu *snapshot hiện tại* thành `saved` khi đã chỉnh sửa tiếp; nó **không giải quyết tranh chấp giữa hai tab hoặc hai người dùng**. Để tránh cập nhật mất (lost update), backend cần revision/ETag/`If-Match` hoặc cơ chế đồng thời phù hợp. POST/PUT còn có rủi ro đã xử lý ở server nhưng client bị abort hoặc timeout; retry cần idempotency key khi nghiệp vụ yêu cầu.

## 9. Chọn chính sách xử lý command bất đồng bộ

Một nguyên tắc quan trọng: **tách đọc và ghi không tự chọn giúp toán tử RxJS**. Cần nêu rõ hợp đồng nghiệp vụ khi có lệnh mới trong lúc công việc cũ chưa hoàn thành:

| Operator | Khi lệnh mới đến trong lúc inner cũ đang chạy | Dùng khi |
| --- | --- | --- |
| `switchMap` | Hủy subscription inner cũ; theo dõi inner mới nhất. | Query/search GET chỉ cần dữ liệu mới nhất. |
| `concatMap` | Xếp các inner theo thứ tự; đợi inner trước hoàn tất. | Mọi command cần đi qua pipeline **theo thứ tự**; inner hữu hạn. |
| `mergeMap(project, concurrency)` | Chạy đồng thời đến giới hạn; phần khác chờ. | Các công việc độc lập, có giới hạn tải, không yêu cầu thứ tự hoàn thành. |
| `exhaustMap` | Bỏ qua lệnh mới khi inner trước còn chạy. | Một nút chỉ nên có một request active, và **được phép không nhận** những lần bấm thêm. |

Với ví dụ `requestSave()`, `exhaustMap` và guard `busy` phản ánh chính sách “chỉ một lần Lưu tại một thời điểm”. Với event **phải được xử lý tất cả** (ví dụ thanh toán hoặc audit), dùng `exhaustMap` hoặc `switchMap` có thể **làm mất ý định**. Cân nhắc `concatMap` hoặc hàng đợi có ACK, và quan trọng hơn: có **lưu bền vững**, chính sách retry, idempotency và xác nhận server nếu “không mất event” là yêu cầu bắt buộc.

Một queue RxJS chỉ ở RAM **không tự bền vững**: khi component/service bị hủy, trang reload, inner lỗi hoặc client offline, những command chưa được xử lý có thể biến mất. `unsubscribe()` request ở client cũng không bảo đảm rollback ở server.

## 10. Event là lệnh; state là kết quả hiện tại

Giả sử người dùng tăng số lượng ba lần:

```ts
const count = signal(0);

count.update(n => n + 1);
count.update(n => n + 1);
count.update(n => n + 1);

console.log(count()); // 3.
```

State cuối là `3` nhưng không chứng minh **ba lệnh** đã được server tiếp nhận. `toObservable(count)` phản ánh trạng thái theo cơ chế stabilization của Angular; nhiều `set/update` đồng bộ có thể chỉ phát giá trị cuối.

Nếu mỗi thao tác cần audit, phải tạo **event ở nơi nhận command**:

```ts
import { Subject } from 'rxjs';

interface QuantityChangedEvent {
  productId: number;
  before: number;
  after: number;
  sequence: number;
}

const changes = new Subject<QuantityChangedEvent>();
const changes$ = changes.asObservable();

let sequence = 0;

function recordQuantityChange(
  productId: number,
  before: number,
  after: number
): void {
  changes.next({ productId, before, after, sequence: ++sequence });
}
```

Đoạn ví dụ chỉ diễn tả **event stream** trong bộ nhớ: subscriber đến muộn không nhận lại event cũ; khi không có subscriber, `Subject` không lưu event. Trong thực tế, command owner cần phối hợp **validation và phát event** trong một đường xử lý thống nhất. Nếu cần audit đáng tin cậy, sự kiện phải được lưu và xác nhận ở một tầng bền vững; gọi `Subject.next` chưa phải bằng chứng backend đã ghi nhận.

Ngược lại, với query hiển thị giá trị **hiện hành**, không cần gửi notification cho mọi trạng thái trung gian. Chọn nguồn dữ liệu đúng trước khi chọn operator.

## 11. Tách đọc/ghi trong NgRx

NgRx đã có một cấu trúc tương ứng:

- **Selector / `store.selectSignal`**: truy vấn dữ liệu từ Store hoặc suy ra read model; projection nên thuần.
- **`store.dispatch(action)`**: phát hành một command/event để reducer/Effect xử lý.
- **Reducer**: chuyển state cũ và action thành state mới một cách thuần, không I/O.
- **NgRx Effect**: điều phối HTTP, đồng bộ backend, hủy/retry, phát action success/failure.

Ví dụ component:

```ts
import { Component, inject } from '@angular/core';
import { Store, createAction, props } from '@ngrx/store';

interface CartLine {
  productId: number;
  quantity: number;
}
interface AppState {
  cart: { lines: readonly CartLine[] };
}

const selectTotalUnits = (state: AppState) =>
  state.cart.lines.reduce((sum, line) => sum + line.quantity, 0);

const addItem = createAction(
  '[Cart] Add Item',
  props<{ productId: number }>()
);

@Component({
  selector: 'app-ngrx-cart-count',
  standalone: true,
  template: `
    <p>Số lượng: {{ totalUnits() }}</p>
    <button type="button" (click)="addChair()">Thêm ghế</button>
  `
})
export class NgrxCartCountComponent {
  private readonly store = inject(Store<AppState>);

  // QUERY: tín hiệu chỉ đọc từ Store.
  readonly totalUnits = this.store.selectSignal(selectTotalUnits);

  // COMMAND: component dispatch một action có ý nghĩa.
  addChair(): void {
    this.store.dispatch(addItem({ productId: 7 }));
  }
}
```

Đoạn code minh họa **bề mặt component**, giả định feature đã đăng ký reducer xử lý `addItem`. Gọi `dispatch` không chứng minh backend đã xử lý một POST; Effect và result action (nếu có) mới xác định vòng đời I/O.

**Tránh hai nguồn sự thật:** Nếu Store sở hữu cart, đừng tạo thêm một writable Signal trong component rồi tự đồng bộ hai chiều qua `effect`. Dùng selector cho query và action/domain service cho command. Component vẫn có thể giữ **state UI cục bộ** riêng như `isCouponPanelOpen`.

### 11.1. Khi nào không cần NgRx?

Một wizard ngắn dùng chung trong một route có thể chỉ cần `CartDraftState` với private Signals và command methods. Nếu việc cập nhật phức tạp hơn, nhiều feature cùng dùng state, cần công cụ debug/điều phối action nhất quán hoặc team đã có kiến trúc Store phù hợp, NgRx có thể đem lại lợi ích. **Tách query và command là quyết định API, không phải yêu cầu phải dùng thư viện nào.**

## 12. Query, cache và chính sách làm mới

Việc truy vấn không có side effect nghiệp vụ **không có nghĩa** mọi query trả dữ liệu vĩnh viễn đúng. Với dữ liệu backend, phải có cơ chế làm mới:

- **Query snapshot trong client:** `draft.subtotalVnd()` luôn suy từ phiên bản draft hiện tại.
- **Query HTTP server:** có thể trả dữ liệu khác giữa các lần gọi, lỗi hoặc chậm; trình bày `loading/error/success`.
- **Cached server query:** có thể chia sẻ upstream bằng `shareReplay` khi nhiều consumer cần cùng resource, nhưng cần `cache key`, vòng đời và invalidation.
- **Command cập nhật server:** sau xác nhận thành công, thường cần cập nhật hoặc invalidate read model để tránh UI hiển thị dữ liệu cũ.

### 12.1. Vì sao `shareReplay` không thay cho command refresh?

```ts
import { shareReplay } from 'rxjs';

// Trong service có http: HttpClient đã inject:
const product$ = http.get('/api/products/7').pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
```

Nếu HTTP đã phát response và hoàn thành, cùng một instance `product$` có thể replay giá trị cũ cho consumer sau, **kể cả khi `refCount: true`**. Tùy chọn `refCount` chủ yếu quyết định khi nào **ngắt upstream chưa hoàn thành** nếu không còn subscriber; nó không tự tạo TTL/refetch khi sản phẩm đổi.

Để dữ liệu mới nhất sau command cập nhật, phải có một **đường invalidation/refresh** rõ ràng hoặc dùng Store/reducer cập nhật snapshot được xác nhận. Không để UI tùy ý “gọi lại getter” và tin rằng cache đã tự biến mất.

### 12.2. Cache key phải theo scope và quyền truy cập

Nếu một server query phụ thuộc `productId`, `tenantId`, `userId` hoặc phân quyền, cache cần được phân vùng phù hợp. Root service giữ một Observable cache cho user cũ có thể làm rò dữ liệu khi đổi tài khoản. Khi logout/đổi tenant, phải invalidate state nhạy cảm; backend vẫn phải **xác thực và phân quyền** mọi request.

Đây cũng là lý do cần phân biệt **state ownership** với việc tổ chức method: một dịch vụ có read/write API rất đẹp vẫn có thể sai nếu sống quá lâu hoặc giữ dữ liệu không đúng phiên.

## 13. Vòng đời service và quyền sở hữu subscription

### 13.1. Component-local, flow-scoped hay root?

| Scope | Dùng khi | Rủi ro nếu chọn sai |
| --- | --- | --- |
| `providers` của component | State/command chỉ thuộc một widget. | Chuyển bước có thể làm mất bản nháp. |
| Provider ở component cha/flow | Nhiều bước dùng chung bản nháp; flow có owner rõ. | Nếu flow không bị hủy khi tưởng đã đóng, cần reset tường minh. |
| Provider theo route/feature | Dữ liệu dùng chung nhiều routed component. | Vòng đời route injector có thể khác kỳ vọng; cần kiểm tra reuse/reset. |
| `providedIn: 'root'` | State/service thật sự toàn ứng dụng. | Cache và subscription sống lâu hơn view; dữ liệu phiên cũ có thể còn. |

**Subscription thuộc nơi tạo consumer**: `toSignal` trong service root thường sống theo service root; `AsyncPipe` thuộc view; `takeUntilDestroyed` dừng subscription theo `DestroyRef` được dùng. Hủy một component không mặc nhiên hủy HTTP do root NgRx Effect hoặc service khác sở hữu.

### 13.2. Một dịch vụ command không nên tự subscribe mỗi lần được đọc

Một phương thức kiểu sau rất dễ nhân request:

```ts
// KHÔNG NÊN: một query được gọi nhiều lần nhưng gửi I/O mỗi lần.
getSaveStatus() {
  this.http.get('/api/save-status').subscribe(...);
  return this._saveStatus();
}
```

Thiết kế nên có **một nơi tạo subscription** với teardown rõ, hoặc trả Observable cho consumer nhận ownership rõ ràng, thay vì lén subscribe trong getter. Khi một consumer đọc lại `phase()`, chỉ nên nhận state hiện tại, không tạo request mới.

### 13.3. `onDestroy` không phải “tự động gửi hết queue”

Nếu service có `concatMap` command queue đang chờ, `takeUntilDestroyed` hoặc hủy injector sẽ dừng subscription và có thể hủy request đang chạy. Nó **không tự flush mọi lệnh** hay đảm bảo ACK trước khi rời trang. Với lệnh quan trọng, cần lifecycle dài hơn view hoặc durable queue phù hợp, cùng chiến lược gửi lại có chống trùng.

## 14. Kiểm thử query riêng, command riêng

Điểm mạnh rõ nhất của tách API là kiểm thử một phần **không cần mock I/O**, rồi kiểm thử tầng HTTP/command async khi cần.

### 14.1. Test quy tắc cập nhật và query dẫn xuất

```ts
// cart-draft.state.spec.ts
import { CartDraftState } from './cart-draft.state';

describe('CartDraftState', () => {
  it('addProduct cập nhật cả danh sách và tổng tiền', () => {
    const draft = new CartDraftState();
    const chair = { id: 7, name: 'Ghế', priceVnd: 200_000 };

    expect(draft.addProduct(chair, 2)).toEqual({ ok: true });
    expect(draft.distinctProductCount()).toBe(1);
    expect(draft.totalQuantity()).toBe(2);
    expect(draft.subtotalVnd()).toBe(400_000);

    expect(draft.addProduct(chair, 1)).toEqual({ ok: true });
    expect(draft.lines()[0].quantity).toBe(3);
    expect(draft.subtotalVnd()).toBe(600_000);
  });

  it('từ chối command sai mà không thay đổi state', () => {
    const draft = new CartDraftState();
    const chair = { id: 7, name: 'Ghế', priceVnd: 200_000 };

    expect(draft.addProduct(chair, 99)).toEqual({ ok: true });
    const snapshot = draft.lines();
    const version = draft.version();

    expect(draft.addProduct(chair, 1)).toEqual({
      ok: false, reason: 'quantity-limit'
    });
    expect(draft.changeQuantity(7, -2)).toEqual({
      ok: false, reason: 'invalid-quantity'
    });

    expect(draft.lines()).toBe(snapshot);
    expect(draft.version()).toBe(version);
    expect(draft.subtotalVnd()).toBe(19_800_000);
  });

  it('query snapshot không được mutate khi command chạy', () => {
    const draft = new CartDraftState();
    const chair = { id: 7, name: 'Ghế', priceVnd: 200_000 };
    draft.addProduct(chair);

    const before = draft.getLineSnapshot(7);
    draft.changeQuantity(7, 4);

    expect(before?.quantity).toBe(1);
    expect(draft.getLineSnapshot(7)?.quantity).toBe(4);
    expect(draft.totalQuantity()).toBe(4);
  });
});
```

Không cần HTTP hay TestBed vì `CartDraftState` minh họa chỉ có Signals thuần và không dùng DI trong constructor. Mỗi test tạo **instance riêng** để tránh state tràn từ test trước.

### 14.2. Kiểm thử command HTTP và trạng thái saving

```ts
// cart-draft-save.service.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { CartDraftState } from './cart-draft.state';
import { CartDraftSaveService } from './cart-draft-save.service';

describe('CartDraftSaveService', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        CartDraftState,
        CartDraftSaveService,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  it('không có draft thì không phát request', () => {
    const save = TestBed.inject(CartDraftSaveService);
    const httpMock = TestBed.inject(HttpTestingController);

    expect(save.requestSave()).toEqual({
      ok: false, reason: 'empty-draft'
    });
    httpMock.expectNone('/api/cart-draft');
    httpMock.verify();
  });

  it('một request và trạng thái saved sau ACK', () => {
    const draft = TestBed.inject(CartDraftState);
    const save = TestBed.inject(CartDraftSaveService);
    const httpMock = TestBed.inject(HttpTestingController);

    draft.addProduct({ id: 7, name: 'Ghế', priceVnd: 200_000 });
    expect(save.requestSave()).toEqual({ ok: true });
    expect(save.phase().status).toBe('saving');
    expect(save.requestSave()).toEqual({
      ok: false, reason: 'busy'
    });

    const request = httpMock.expectOne('/api/cart-draft');
    expect(request.request.body.lines.length).toBe(1);
    request.flush({ serverRevision: 'rev-1' });

    expect(save.phase()).toEqual({
      status: 'saved',
      snapshotVersion: 1,
      serverRevision: 'rev-1'
    });
    httpMock.verify();
  });

  it('ACK của snapshot cũ không xác nhận bản nháp mới', () => {
    const draft = TestBed.inject(CartDraftState);
    const save = TestBed.inject(CartDraftSaveService);
    const httpMock = TestBed.inject(HttpTestingController);

    draft.addProduct({ id: 7, name: 'Ghế', priceVnd: 200_000 });
    save.requestSave(); // Snapshot version 1.

    const request = httpMock.expectOne('/api/cart-draft');
    draft.changeQuantity(7, 2); // Local version 2 trong lúc chờ.
    request.flush({ serverRevision: 'rev-1' });

    expect(save.phase()).toEqual({
      status: 'outdated',
      snapshotVersion: 1,
      serverRevision: 'rev-1'
    });
    expect(draft.subtotalVnd()).toBe(400_000);
    httpMock.verify();
  });
});
```

Ở test thứ hai, `expectOne` xác nhận **chỉ một HTTP request** dù người dùng thử Lưu lần nữa. Test thứ ba xác nhận kết quả server đến muộn không được diễn giải nhầm thành bản nháp mới nhất đã được lưu. Muốn kiểm tra cleanup, giữ HTTP chưa `flush` rồi hủy injector/scope thích hợp; kiểm tra `TestRequest.cancelled` và dùng `verify({ ignoreCancelled: true })` khi cố ý hủy request.

### 14.3. Kiểm thử scope của state

Với `CartDraftComponent` có `providers: [CartDraftState]`, tạo **hai fixture** rồi lấy `CartDraftState` từ injector của từng component. Hai instance phải khác nhau: command ở A không làm đổi read model của B. Ngược lại, nếu nhiều child component trong một flow được cung cấp service ở ancestor chung, cả hai phải đọc **cùng instance**.

Đây là test về **ownership**, không chỉ về kết quả arithmetic của reducer. Nếu bị sai scope, read/write API đúng vẫn có thể trả về state của người dùng hoặc flow không mong muốn.

## 15. Những lỗi thiết kế thường gặp

| Triệu chứng | Nguyên nhân | Hướng khắc phục |
| --- | --- | --- |
| Mỗi lần render lại gọi API. | Getter/query bí mật subscribe HTTP. | Tạo resource pipeline một lần; query chỉ đọc state. |
| Hai component ghi giỏ theo quy tắc khác nhau. | Công bố `WritableSignal` công khai. | Private writable + command methods có validation. |
| Tổng tiền bị lệch so với danh sách. | Có hai writable state phải tự sync. | Dùng `computed` trên một nguồn sự thật. |
| Nút Lưu báo thành công trước response. | Đồng nhất “command accepted” với “server ACK”. | Query phase `saving/saved/error`; phản hồi accepted riêng. |
| ACK cũ làm UI báo dữ liệu mới đã lưu. | Không gắn snapshot/version vào request. | Capture version, kiểm tra khi response về; backend dùng revision khi cần. |
| Tìm kiếm trả kết quả của query cũ. | Subscribe lặp không hủy inner. | `toObservable`/`switchMap` hoặc khóa request. |
| Bấm nhiều lần làm lệnh ghi mất. | Dùng `switchMap`/`exhaustMap` cho event phải xử lý đủ. | Chọn `concatMap`/queue + ACK/idempotency theo nghiệp vụ. |
| `shareReplay` giữ dữ liệu cũ sau mutation. | Cache không có refresh/invalidation. | Thiết kế command success → invalidate/update read model. |
| Logout rồi dữ liệu cũ vẫn hiện. | Root cache/state chưa reset, thiếu khóa phiên. | Scope theo user/tenant, clear/invalidate khi đổi phiên. |
| Hủy component nhưng request vẫn chạy. | Owner là service/Effect scope lớn hơn. | Quyết định vòng đời I/O theo nghiệp vụ; test teardown. |
| Component A và B đáng lẽ chung state lại có hai bản khác nhau. | Service được provide riêng từng component con. | Đặt provider ở ancestor/flow phù hợp. |
| Query đọc snapshot không tự cập nhật. | Snapshot là object thường, không phải Signal. | Dùng public `Signal<T>`/`computed` cho UI phản ứng. |
| Test chỉ kiểm tra UI cuối, không thấy request trùng. | Không đếm subscription HTTP và phase. | Test request count, busy policy, error/cancel/outdated. |

## 16. Bài tập thực hành

### Bài 1 — Phân loại query/command

Với một giỏ hàng, hãy phân loại: `lines()`, `subtotalVnd()`, `addProduct(product)`, `removeProduct(id)`, `requestSave()`, `savePhase()` và `getLineSnapshot(id)`. Nếu một method `getCart()` vừa trả state vừa gọi HTTP, hợp đồng nào bị vi phạm?

### Bài 2 — Một nguồn sự thật

Service có hai writable Signal: `items` và `totalPrice`. Mỗi lần xóa item, một component nhớ cập nhật cả hai nhưng component khác chỉ xóa item. Thiết kế lại bằng private `items` và `computed` cho `totalPrice`; nêu method command nên có.

### Bài 3 — Quy tắc số lượng

Theo giả định mỗi dòng có quantity từ 1 tới 99, gọi `addProduct(chair, 99)` thành công, rồi `addProduct(chair, 1)`. Kết quả command thứ hai và state phải thế nào? Vì sao không nên tự đẩy quantity 100 vào mảng được trả về từ query?

### Bài 4 — Read API cho UI và API HTTP

Một trang cần tìm kiếm sản phẩm theo query hiện tại và hiển thị trạng thái loading/error/success. Hãy đề xuất read API (`query`, `state`, `resultCount`), command `setQuery` và ranh giới nơi `HttpClient.get` được phép chạy. Khi nhập `'ab'` rồi `'abc'` rất nhanh, bạn chọn operator nào nếu chỉ cần kết quả mới nhất?

### Bài 5 — Command Lưu và phiên bản snapshot

Người dùng gửi snapshot version 4; trước khi server ACK, họ sửa bản nháp thành version 5. Server xác nhận đã lưu version 4. UI nên hiển thị `saved` hay `outdated`? API command trả `{ok:true}` ngay khi nhận có tương đương server ACK không?

### Bài 6 — Phân biệt hành vi của RxJS flattening

Có ba command ghi dữ liệu bắt buộc thực hiện theo thứ tự. So sánh `concatMap`, `mergeMap`, `switchMap` và `exhaustMap`. Chọn operator phù hợp, rồi nêu **một giới hạn** của hàng đợi chỉ ở RAM và một yêu cầu phía server để retry an toàn.

### Bài 7 — Cùng nguyên tắc trên NgRx

Một component NgRx phải hiển thị tổng số lượng trong giỏ và cho phép bấm “Thêm ghế”. API nào là query? API nào là command? Ai thay đổi Store? Ai thực hiện HTTP? Có nên copy Store sang một writable Signal độc lập rồi dùng `effect` để sync không?

### Bài 8 — Kiểm thử và scope

Viết ít nhất bốn kỳ vọng test: command sai không đổi version; query tổng tiền đúng sau ba lệnh; nút Lưu bị từ chối khi đang saving; response của snapshot cũ không đánh dấu bản nháp mới là saved. Nếu hai checkout khác nhau phải độc lập, cần kiểm tra injector/service instance thế nào?

<details>
<summary>Gợi ý đáp án tự đối chiếu</summary>

1. `lines()`, `subtotalVnd()`, `savePhase()`, `getLineSnapshot` là query; `addProduct`, `removeProduct`, `requestSave` là command. `getCart()` bí mật gửi HTTP làm thao tác đọc có side effect và lifecycle khó kiểm soát.
2. Chỉ lưu `items` là writable source of truth, `totalPrice = computed(() => items().reduce(...))`. Component gọi `addProduct`/`removeProduct`/`changeQuantity`; không tự `set` totalPrice.
3. Command thứ hai trả `{ok:false, reason:'quantity-limit'}`, số lượng vẫn 99 và version không đổi. Viết qua query sẽ bỏ kiểm tra bất biến và làm các consumer khác có thể nhận state không hợp lệ.
4. `query` là read-only Signal, `state` là typed `idle/loading/success/error`, `resultCount` là `computed`; `setQuery` ghi query. RxJS `toObservable` + `debounceTime` + `switchMap` điều phối GET và bỏ request cũ còn chờ.
5. Phase phải là `outdated` (server mới chỉ lưu version 4), không phải `saved` của version 5. `{ok:true}` chỉ có nghĩa command đã được nhận tại client; thành công mạng cần ACK trong phase.
6. `concatMap` là lựa chọn khởi đầu khi cần gửi tuần tự đủ mọi command hữu hạn; `mergeMap` có thể đảo thứ tự hoàn thành; `switchMap` hủy inner cũ; `exhaustMap` bỏ command mới khi bận. Queue RAM mất khi reload/đóng app; server nên có idempotency key, ACK và kiểm soát trùng.
7. Selector/`store.selectSignal` là query; `store.dispatch(addItem(...))` là command/event; reducer cập nhật state thuần, NgRx Effect/service làm I/O và dispatch kết quả. Tránh hai nguồn sự thật ghi được cho cùng cart.
8. Test command validation/query bằng service thuần; test save HTTP bằng `HttpTestingController` để kiểm tra trạng thái saving/busy/outdated. Tạo hai component có provider `CartDraftState` riêng, so sánh instance khác nhau; nếu cùng flow owner, các child phải dùng chung một instance.

</details>

## 17. Checklist trước khi tách query và command

1. **Mục tiêu:** Có nhiều consumer, nhiều bất biến, I/O phức tạp hoặc cần test/trace đủ để việc tách đem lại lợi ích chưa?
2. **Nguồn sự thật:** Trường nào writable, giá trị nào chỉ cần `computed`, state nào thật sự thuộc backend/Store?
3. **Read API:** Đọc có thuần, không tự mutate hoặc lén subscribe không? Snapshot và Signal được phân biệt rõ chưa?
4. **Write API:** Command có tên theo ý định, validate input và trả kết quả từ chối minh bạch không?
5. **Async:** Đã tách “accepted” khỏi “server ACK”, có loading/error/version guard và xử lý request cũ chưa?
6. **Event policy:** Có phải xử lý mọi command, hay cho phép chỉ giữ mới nhất/bỏ qua khi bận? Operator RxJS có phản ánh đúng không?
7. **Lifecycle:** Owner ở component, flow, route hay root; subscription nào được dọn khi scope bị hủy?
8. **Cache và quyền:** Đã có invalidation, cache key, logout/tenant cleanup và backend authorization chưa?
9. **Kiểm thử:** Có test command bị từ chối, query không mutate, request count, hủy HTTP, ACK lỗi thời và scope độc lập không?

**Kết luận:** Tách truy vấn khỏi lệnh cập nhật **khi có lợi** không nhất thiết đòi CQRS hay NgRx. Với một service Angular, điều đó thường đơn giản là **private WritableSignal + public read-only Signal/`computed` + named command methods**. Query cho biết **state hiện tại**, command diễn đạt **ý định thay đổi**, còn RxJS/HTTP/NgRx Effects chịu trách nhiệm **I/O, thứ tự, hủy và xác nhận**. Khi ranh giới này phù hợp với phạm vi sở hữu và vòng đời của dữ liệu, ứng dụng sẽ dễ hiểu hơn, giảm ghi state tùy tiện, tránh response lỗi thời và có thể kiểm thử cả công thức đọc lẫn đường cập nhật một cách độc lập.
