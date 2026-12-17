# Thiết kế derived state thay vì đồng bộ hai writable signal

Một ứng dụng Angular lưu giỏ hàng trong `items = signal<CartItem[]>([])`. Vì cần hiển thị tổng số sản phẩm và tổng tiền, lập trình viên tạo thêm `totalQuantity = signal(0)` và `totalPrice = signal(0)`, rồi mỗi khi thay đổi giỏ hàng đều cố gắng gọi `set(...)` trên cả ba Signal. Cách này hoạt động ở lần thử đầu, nhưng dễ sinh lỗi: khi áp mã giảm giá, cập nhật số lượng từ API, hoặc xử lý xóa hàng, một nhánh code quên tính lại tổng tiền. Hai writable Signal từng đúng với nhau bỗng trở thành hai bản sao trạng thái mâu thuẫn.

Giải pháp thông thường không phải bổ sung nhiều `effect` để “đồng bộ” các bản sao, mà là **chỉ lưu giá trị gốc cần chỉnh sửa và tính giá trị phụ thuộc bằng `computed`**. Trong trường hợp một giá trị vừa *phụ thuộc đầu vào* vừa *được phép thay đổi tạm thời bởi người dùng* (ví dụ mục đang chọn trong danh sách sản phẩm), Angular có `linkedSignal` để diễn tả quan hệ đó rõ ràng hơn hai writable Signal độc lập.

Bài thuộc chương **Giá trị dẫn xuất** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm ở đây là **“Thiết kế derived state thay vì đồng bộ hai writable signal”** — tìm nguồn chân lý (*single source of truth*), thiết kế các phép tính thuần, xác định điểm cần writable state thực sự và bảo vệ tính nhất quán khi dữ liệu thay đổi.

Sau bài này, bạn có thể:

- Phân biệt **source state**, **derived state**, **user intent** và **side effect**.
- Nhận diện lỗi tạo hai writable Signal lưu cùng một thông tin.
- Viết `computed` có kiểu rõ ràng, phụ thuộc động, tính toán thuần và cập nhật bất biến.
- Chọn `linkedSignal` cho trạng thái **được phép ghi nhưng ràng buộc bởi một nguồn khác**, thay vì lạm dụng `effect`.
- Dùng Signals với Reactive Forms, RxJS/HTTP và NgRx mà không tạo bản sao writable khó đồng bộ.
- Kiểm thử các chuỗi cập nhật, dữ liệu rỗng và việc thay nguồn làm giá trị lựa chọn không còn hợp lệ.

## 1. Source state, derived state và side effect khác nhau ở đâu?

**Source state** là dữ liệu mà ứng dụng hoặc người dùng có thể thay đổi độc lập theo quy tắc nghiệp vụ: danh sách mặt hàng, số lượng, đơn giá, bộ lọc đã nhập, trạng thái xác thực hoặc kết quả API. Với Angular Signals, nguồn có thể là `WritableSignal<T>`, một Signal đọc từ NgRx Store, hoặc kết quả chuyển đổi từ RxJS.

**Derived state** là dữ liệu **có thể tính hoàn toàn** từ những nguồn hiện tại. Ví dụ tổng tiền được tính bằng danh sách mặt hàng và mức giảm giá; số kết quả được tính bằng danh sách đã lọc; nút “Thanh toán” có được bật không được tính từ giỏ hàng và trạng thái hợp lệ. Không có lý do nghiệp vụ để người dùng trực tiếp gán tổng tiền nếu tổng tiền luôn bị chi phối bởi các nguồn trên.

**Side effect** là hành động tương tác với thế giới bên ngoài phép tính thuần: ghi log, gửi analytics, thao tác DOM không thuần, lưu vào localStorage, gọi API hoặc kết nối một thư viện imperative. Side effect không nên được dùng làm cơ chế mặc định để sao chép dữ liệu từ Signal này sang Signal khác.

| Ví dụ | Phân loại | Cách biểu diễn thường phù hợp |
|---|---|---|
| Danh sách dòng giỏ hàng | Source state | Writable Signal hoặc Store state |
| Tổng số lượng trong giỏ | Derived state | `computed(() => ...)` |
| Tổng tiền sau giảm giá | Derived state | `computed(() => ...)` |
| Từ khóa người dùng nhập | Source/user intent | Writable Signal hoặc FormControl |
| Danh sách khớp với từ khóa | Derived state | `computed(...)` hoặc selector |
| Lựa chọn hiện tại, được đổi bằng click nhưng phải hợp lệ khi options đổi | Writable dependent state | `linkedSignal(...)` |
| Gửi sự kiện analytics khi hoàn tất thanh toán | Side effect | Handler, Effect hoặc integration phù hợp |
| Kết quả HTTP cùng loading/error | Source state đến từ bất đồng bộ | Observable/`toSignal`/NgRx state có trạng thái rõ ràng |

Một quy tắc xét nhanh: **nếu biết tất cả nguồn đầu vào, ta có thể tái tạo hoàn toàn giá trị này mà không cần ghi riêng không?** Nếu câu trả lời là có, hãy ưu tiên derived state.

## 2. Phản ví dụ: hai writable Signal dễ lệch nhau

Giả sử giá bán thay đổi khi nhập số lượng và người dùng có thể cập nhật số lượng từ nhiều nơi:

~~~typescript
import { Component, signal } from '@angular/core';

@Component({
  selector: 'app-wrong-total',
  standalone: true,
  template: `
    <p>Số lượng: {{ quantity() }}</p>
    <p>Tổng tiền: {{ total() }} VND</p>
    <button type="button" (click)="increase()">Thêm một</button>
  `,
})
export class WrongTotalComponent {
  readonly unitPrice = signal(120_000);
  readonly quantity = signal(1);

  // Sai mô hình: tổng tiền là bản sao writable
  // của hai trạng thái đã có.
  readonly total = signal(120_000);

  increase(): void {
    this.quantity.update((value) => value + 1);
    this.total.set(this.quantity() * this.unitPrice());
  }

  changePrice(nextPrice: number): void {
    this.unitPrice.set(nextPrice);
    // Quên cập nhật total => UI tự mâu thuẫn.
  }
}
~~~

Khi giá tăng từ 120.000 lên 150.000, `total` vẫn giữ số cũ. Để sửa, tác giả có thể thêm một `effect`:

~~~typescript
import { Component, effect, signal } from '@angular/core';

@Component({
  selector: 'app-sync-with-effect',
  standalone: true,
  template: `<p>{{ total() }} VND</p>`,
})
export class SyncWithEffectComponent {
  readonly quantity = signal(1);
  readonly unitPrice = signal(120_000);
  readonly total = signal(0);

  constructor() {
    // ANTI-PATTERN khi total chỉ là phép tính dẫn xuất.
    effect(() => {
      this.total.set(this.quantity() * this.unitPrice());
    });
  }
}
~~~

Đoạn code này tạo **hai cơ chế trạng thái**: người gọi có thể tự gán `total.set(...)`, còn `effect` lại ghi đè sau đó. Các effect do Angular quản lý không có nghĩa luôn chạy ngay trong chính lời gọi `quantity.set(...)`; việc dựa vào thứ tự effect để duy trì một invariant đồng bộ tạo nguy cơ đọc giá trị trung gian và những lần cập nhật không cần thiết.

**Thiết kế đúng cho trường hợp này:**

~~~typescript
import { computed, signal } from '@angular/core';

const quantity = signal(1);
const unitPrice = signal(120_000);

// Không có total.set(...), vì total không phải state gốc.
const total = computed(() => quantity() * unitPrice());

console.log(total()); // 120000.

quantity.set(2);
console.log(total()); // 240000.

unitPrice.set(150_000);
console.log(total()); // 300000.
~~~

Không còn nhánh cập nhật bị bỏ sót. Mỗi lần consumer đọc `total()`, Angular bảo đảm giá trị suy ra phù hợp với các Signal mà phép tính phụ thuộc đã quan sát.

### Vì sao effect không nên là “computed có set”?

- `effect` chủ yếu phục vụ việc kết nối state với tác động bên ngoài; không phải cách đơn giản nhất để tính một giá trị.
- Việc ghi writable Signal trong effect tạo thêm một trạng thái độc lập có thể bị sửa sai.
- Một chuỗi effect ghi vào nhau có thể tạo vòng lặp, thứ tự phức tạp hoặc cập nhật trung gian.
- Derived state thuần có thể kiểm thử dễ dàng hơn, không phụ thuộc vào thời điểm chạy effect.
- Nếu trạng thái cần được sửa độc lập, hãy xác định **user intent** đó là nguồn thật, hoặc cân nhắc `linkedSignal` theo trường hợp.

Không có nghĩa `effect` tuyệt đối không được ghi Signal trong bất cứ hoàn cảnh nào. Điều quan trọng là **đừng dùng effect để truyền một phép tính thuần sang bản sao writable** khi `computed` có thể biểu diễn trực tiếp.

## 3. computed: chỉ đọc, phụ thuộc tự động và ghi nhớ kết quả

`computed` tạo một **Signal chỉ đọc** từ một hàm tính toán. Hàm này được Angular theo dõi các Signal đã đọc để biết khi nào kết quả có thể đã lỗi thời.

~~~typescript
import { computed, signal } from '@angular/core';

const price = signal(100_000);
const quantity = signal(2);

let calculations = 0;

const total = computed(() => {
  calculations += 1;
  return price() * quantity();
});

console.log(calculations); // 0: computed được tính khi cần đọc.
console.log(total());      // 200000.
console.log(calculations); // 1.

console.log(total());      // 200000: dùng kết quả ghi nhớ.
console.log(calculations); // 1.

quantity.set(3);           // Đánh dấu kết quả dẫn xuất có thể đã cũ.
console.log(total());      // 300000: tính lại khi đọc.
console.log(calculations); // 2.
~~~

Các tính chất:

1. **Lười tính (lazy):** Angular không cần chạy callback `computed` ngay khi khai báo, nếu chưa có consumer đọc.
2. **Memoization:** sau khi đã tính, kết quả được ghi nhớ đến khi nguồn phụ thuộc khiến nó không còn chắc chắn hợp lệ.
3. **Theo dõi dependency:** không phải khai báo thủ công danh sách phụ thuộc; Angular nhận biết các Signal được đọc trong lần tính.
4. **Đọc đồng bộ:** `total()` trả kết quả hiện tại, không phải một Promise hay Observable chờ `next`.
5. **Chỉ đọc:** consumer không có API `total.set(...)`. Nếu cố sửa derived value, bạn đang cần thay đổi một nguồn hoặc mô hình hóa một user intent khác.

### computed phải thuần

Callback `computed` nên tính toán từ giá trị đã biết và **trả kết quả**, không phát HTTP request, gọi `set` lên Signal khác, tạo subscription hoặc ghi vào storage:

~~~typescript
import { computed, signal } from '@angular/core';

const price = signal(100_000);
const discountRate = signal(0.1);

// Đúng: cùng đầu vào cho cùng kết quả.
const discountedPrice = computed(() => {
  const gross = price();
  const discount = Math.max(0, Math.min(1, discountRate()));

  return Math.round(gross * (1 - discount));
});
~~~

Hàm thuần giúp hệ thống tái đánh giá khi cần mà không làm phát sinh hành động ngoài dự kiến. Logic tính hóa đơn cũng phải được backend kiểm tra lại: giá hiển thị ở client không phải dữ liệu đáng tin cậy để server quyết định thu tiền.

## 4. Dependency của computed là động theo nhánh thực sự được đọc

Một tính chất quan trọng: `computed` **không cố định tất cả dependency từng xuất hiện trong source code**. Nó theo dõi những Signal thực sự được đọc trong lần tính gần nhất.

~~~typescript
import { computed, signal } from '@angular/core';

const isAdvanced = signal(false);
const basePrice = signal(100_000);
const advancedFee = signal(20_000);

const displayedPrice = computed(() => {
  const price = basePrice();

  if (!isAdvanced()) {
    return price;
  }

  return price + advancedFee();
});

console.log(displayedPrice()); // 100000.

// Hiện tại computed không cần đọc advancedFee().
advancedFee.set(30_000);
console.log(displayedPrice()); // Vẫn 100000.

isAdvanced.set(true);
console.log(displayedPrice()); // 130000.

advancedFee.set(50_000);
console.log(displayedPrice()); // 150000.
~~~

Trong chế độ không nâng cao, `advancedFee()` không được đọc, vì thế thay đổi phí không yêu cầu thay đổi kết quả của nhánh đó. Khi `isAdvanced` chuyển sang `true`, phép tính đọc thêm `advancedFee` và có thể bắt đầu theo dõi phụ thuộc này.

**Ứng dụng thực tế:** menu hiển thị cấu hình nâng cao, dữ liệu phân nhánh theo trạng thái xác thực, hoặc các loại giá được tính khác nhau theo phương thức giao hàng.

**Cảnh báo:** không nên tạo dependency động bằng cách đọc lén state ở một đoạn code không kiểm soát, rồi giả định mọi Signal đều luôn được theo dõi. Viết hàm `computed` dễ đọc, với điều kiện rõ và phụ thuộc phản ánh đúng công thức nghiệp vụ.

## 5. Ví dụ Angular đầy đủ: giỏ hàng có một nguồn chân lý

Thay vì tạo ba writable Signal cho danh sách, tổng số lượng và tổng tiền, chỉ lưu danh sách cùng mức giảm giá. Tất cả tổng hợp còn lại được suy ra.

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  Injectable,
  computed,
  inject,
  signal,
} from '@angular/core';

interface CartLine {
  readonly id: string;
  readonly name: string;
  readonly unitPrice: number;
  readonly quantity: number;
}

@Injectable()
export class CartState {
  private readonly linesWritable =
    signal<readonly CartLine[]>([]);

  private readonly discountRateWritable = signal(0);

  readonly lines = this.linesWritable.asReadonly();
  readonly discountRate = this.discountRateWritable.asReadonly();

  readonly itemCount = computed(() =>
    this.lines().reduce((sum, line) => sum + line.quantity, 0)
  );

  readonly subtotal = computed(() =>
    this.lines().reduce(
      (sum, line) => sum + line.quantity * line.unitPrice,
      0
    )
  );

  readonly total = computed(() =>
    Math.max(0, Math.round(
      this.subtotal() * (1 - this.discountRate())
    ))
  );

  readonly canCheckout = computed(() =>
    this.itemCount() > 0 && this.total() >= 0
  );

  addLine(line: CartLine): void {
    this.linesWritable.update((current) => [
      ...current,
      { ...line },
    ]);
  }

  changeQuantity(id: string, nextQuantity: number): void {
    if (!Number.isInteger(nextQuantity) || nextQuantity < 0) {
      return;
    }

    this.linesWritable.update((current) =>
      nextQuantity === 0
        ? current.filter((line) => line.id !== id)
        : current.map((line) =>
            line.id === id
              ? { ...line, quantity: nextQuantity }
              : line
          )
    );
  }

  changeDiscountRate(nextRate: number): void {
    if (!Number.isFinite(nextRate)) {
      return;
    }

    this.discountRateWritable.set(
      Math.min(1, Math.max(0, nextRate))
    );
  }

  clear(): void {
    this.linesWritable.set([]);
  }
}

@Component({
  selector: 'app-cart-summary',
  standalone: true,
  imports: [],
  providers: [CartState],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button type="button" (click)="addSample()">
      Thêm sản phẩm mẫu
    </button>
    <button type="button" (click)="cart.clear()">
      Xóa giỏ
    </button>

    <ul>
      @for (line of cart.lines(); track line.id) {
        <li>
          {{ line.name }}:
          {{ line.quantity }} × {{ line.unitPrice }} VND
          <button
            type="button"
            (click)="cart.changeQuantity(line.id, line.quantity + 1)"
          >
            +1
          </button>
        </li>
      } @empty {
        <li>Giỏ hàng trống.</li>
      }
    </ul>

    <p>Số lượng: {{ cart.itemCount() }}</p>
    <p>Tạm tính: {{ cart.subtotal() }} VND</p>
    <p>Sau giảm giá: {{ cart.total() }} VND</p>
    <button [disabled]="!cart.canCheckout()">
      Thanh toán
    </button>
  `,
})
export class CartSummaryComponent {
  readonly cart = inject(CartState);

  addSample(): void {
    this.cart.addLine({
      id: 'book-angular',
      name: 'Sách Angular',
      unitPrice: 150_000,
      quantity: 1,
    });
  }
}
~~~

**Điểm đáng chú ý:**

- `linesWritable` là state chính cần cập nhật; `subtotal`, `itemCount`, `total` và `canCheckout` chỉ có thể đọc.
- Phép đổi số lượng tạo **mảng và object mới**, không đột biến trực tiếp các phần tử của Signal.
- `discountRateWritable` là một nguồn độc lập vì người dùng/quy tắc nghiệp vụ thực sự có thể đổi mức giảm giá.
- Thay danh sách hoặc mức giảm giá khiến các phép tính liên quan được tính lại khi được đọc. Không có hàm `recalculateTotal()` phải nhớ gọi ở mọi nhánh.
- `providers: [CartState]` tạo trạng thái riêng cho component này. Nếu giỏ cần chia sẻ xuyên route, thay scope bằng service/Store ở nơi sở hữu phù hợp.
- `canCheckout` ở đây chỉ minh họa ràng buộc dữ liệu; hệ thống thật có thể thêm kiểm tra tồn kho, trạng thái tải, điều kiện giảm giá và server-side validation.

**Lưu ý về các bất biến khác:** ví dụ `addLine` có thể thêm hai dòng trùng `id` nếu người dùng bấm hai lần. Nếu nghiệp vụ yêu cầu `id` duy nhất, thao tác thêm phải hợp nhất hoặc từ chối bản ghi trùng; `computed` không tự xử lý vi phạm invariant của source state.

## 6. Bộ lọc, sắp xếp và phân trang: chỉ lưu ý định của người dùng

Giả sử trang sản phẩm có danh sách đã tải, từ khóa tìm kiếm, tùy chọn “chỉ còn hàng”, kiểu sắp xếp và số trang muốn xem. Hầu hết dữ liệu hiển thị đều **suy ra** từ những nguồn này.

~~~typescript
import { computed, signal } from '@angular/core';

interface Product {
  readonly id: string;
  readonly name: string;
  readonly price: number;
  readonly available: boolean;
}

const products = signal<readonly Product[]>([
  { id: 'p1', name: 'Angular', price: 200, available: true },
  { id: 'p2', name: 'RxJS', price: 120, available: false },
  { id: 'p3', name: 'NgRx', price: 180, available: true },
]);

const keyword = signal('');
const onlyAvailable = signal(false);
const sortBy = signal<'name' | 'price'>('name');
const requestedPage = signal(1);
const pageSize = 2;

const filtered = computed(() => {
  const normalized = keyword().trim().toLowerCase();

  return products().filter((product) =>
    product.name.toLowerCase().includes(normalized)
    && (!onlyAvailable() || product.available)
  );
});

const sorted = computed(() => {
  const criterion = sortBy();

  // Không sort trực tiếp mảng thuộc source Signal.
  return [...filtered()].sort((a, b) =>
    criterion === 'price'
      ? a.price - b.price
      : a.name.localeCompare(b.name)
  );
});

const pageCount = computed(() =>
  Math.max(1, Math.ceil(sorted().length / pageSize))
);

const effectivePage = computed(() =>
  Math.min(Math.max(1, requestedPage()), pageCount())
);

const visible = computed(() => {
  const offset = (effectivePage() - 1) * pageSize;
  return sorted().slice(offset, offset + pageSize);
});

function changeKeyword(next: string): void {
  keyword.set(next);
  // Đây là quy tắc event: khi filter đổi, chủ động quay trang 1.
  requestedPage.set(1);
}
~~~

Có **một ý định writable** là `requestedPage` và **một giá trị hợp lệ suy ra** là `effectivePage`. Nếu danh sách còn 1 trang nhưng `requestedPage = 3`, UI hiển thị trang 1 mà không cần một `effect` khác ghi đè `requestedPage`. Tùy yêu cầu sản phẩm, việc giữ `requestedPage` cũ có thể làm trang tự nhảy khi danh sách lớn trở lại; vì vậy mẫu trên còn có `changeKeyword(...)` để reset **ngay trong sự kiện thay filter**.

Điểm khác biệt: logic đặt lại trang được gọi tại **lúc user intent thay đổi**, không phải một effect theo dõi nhiều Signal để “sửa” kết quả derived sau đó.

### Nếu dữ liệu source còn loading?

Không nên khởi tạo `products = signal<Product[]>([])` rồi kết luận API đã trả rỗng. Dùng union `idle/loading/success/error`; chỉ tạo `filtered` khi đã có trạng thái `success`. Derived state không thể thay thế việc mô hình hóa đúng dữ liệu bất đồng bộ.

## 7. Tính toán từ state bất đồng bộ: không nhân bản loading và dữ liệu

RxJS phù hợp để phối hợp HTTP, hủy request cũ hoặc điều tiết sự kiện. Một cách làm rõ trách nhiệm là: **Observable/`toSignal` cung cấp view state bất đồng bộ**, sau đó `computed` suy ra những giá trị đồng bộ từ view state ấy.

~~~typescript
import { Component, computed, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  toObservable,
  toSignal,
} from '@angular/core/rxjs-interop';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

interface Product {
  readonly id: string;
  readonly name: string;
  readonly available: boolean;
}

type SearchState =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'success'; products: readonly Product[] }
  | { status: 'error'; message: string };

@Component({
  selector: 'app-search-summary',
  standalone: true,
  template: `
    <input [value]="query()" (input)="setQuery($event)" />
    <p>{{ summary() }}</p>
  `,
})
export class SearchSummaryComponent {
  private readonly http = inject(HttpClient);

  readonly query = signal('');

  // Một Signal duy nhất mang lifecycle của kết quả.
  readonly search = toSignal(
    toObservable(this.query).pipe(
      map((text) => text.trim()),
      debounceTime(250),
      distinctUntilChanged(),
      switchMap((text) => {
        if (text === '') {
          return of<SearchState>({ status: 'idle' });
        }

        return this.http.get<Product[]>('/api/products', {
          params: { q: text },
        }).pipe(
          map((products): SearchState => ({
            status: 'success',
            products,
          })),
          startWith<SearchState>({ status: 'loading' }),
          catchError(() =>
            of<SearchState>({
              status: 'error',
              message: 'Không tải được sản phẩm',
            })
          )
        );
      })
    ),
    { initialValue: { status: 'idle' } as SearchState }
  );

  // Không cần writableSignal<number> cộng một effect để đếm.
  readonly matchCount = computed(() => {
    const current = this.search();
    return current.status === 'success'
      ? current.products.length
      : null;
  });

  readonly summary = computed(() => {
    const current = this.search();
    switch (current.status) {
      case 'idle': return 'Chưa tìm kiếm';
      case 'loading': return 'Đang tìm kiếm...';
      case 'error': return current.message;
      case 'success':
        return current.products.length === 0
          ? 'Không có kết quả'
          : 'Có ' + current.products.length + ' kết quả';
    }
  });

  setQuery(event: Event): void {
    this.query.set((event.target as HTMLInputElement).value);
  }
}
~~~

Trong dự án thật, cấu hình `provideHttpClient()` và API `GET /api/products?q=...` phải phù hợp. `toSignal` được tạo một lần trong injection context và tự dọn subscription theo vòng đời component ở chế độ mặc định.

**Trạng thái chưa biết:** `matchCount` có kiểu `number | null`, trong đó `null` nghĩa là chưa có kết quả thành công; `0` nghĩa là API thành công và trả mảng rỗng. Tránh dùng `0` thay cho “đang tải”, vì đó là dữ kiện khác nhau.

**Hủy request:** `switchMap` unsubscribe request cũ khi query mới đến nó. Do `debounceTime` đứng trước `switchMap`, request cũ có thể còn chạy trong khoảng debounce; nếu yêu cầu là ẩn kết quả cũ ngay khi người dùng gõ, UI cần chính sách trạng thái bổ sung. Hủy HTTP phía client không bảo đảm backend hoàn tác một thao tác ghi đã nhận.

## 8. Derived state và linkedSignal: giống nhau ở nguồn, khác nhau ở quyền ghi

Có những giá trị **phụ thuộc dữ liệu khác** nhưng vẫn cần cho phép người dùng thay đổi độc lập trong phạm vi hợp lệ. Ví dụ:

- Danh sách phương thức giao hàng được thay theo địa chỉ; người dùng được chọn một phương thức khác mặc định.
- Bộ sản phẩm thay theo danh mục; người dùng được chọn một sản phẩm trong danh sách.
- Tập các tab phụ thuộc quyền; người dùng được chuyển tab, nhưng tab không còn hợp lệ khi quyền đổi phải được xử lý.

Nếu chỉ dùng `computed(() => options()[0])`, người dùng **không thể ghi** lựa chọn khác vì computed chỉ đọc. Nếu dùng `selectedId = signal(...)` và một `effect` để sửa `selectedId` mỗi khi options đổi, ta lại quay về vòng đồng bộ writable state khó kiểm soát.

`linkedSignal` phù hợp với **writable state có mối liên hệ rõ với source**: giá trị được tính từ source khi source thay đổi, nhưng vẫn có thể `set`/`update` khi người dùng thực sự muốn ghi.

| Tiêu chí | `computed` | `linkedSignal` | Writable `signal` độc lập |
|---|---|---|---|
| Nguồn giá trị | Hàm suy ra từ Signals | Hàm suy ra từ Signals/source liên kết | Giá trị được owner khởi tạo và cập nhật |
| Có thể `set`/`update` trực tiếp? | Không | Có | Có |
| Khi dependency/source đổi | Tính lại giá trị dẫn xuất khi cần | Tính lại theo quan hệ liên kết | Không tự đổi chỉ vì Signal khác đổi |
| Ý nghĩa | Pure derived value, không có lựa chọn độc lập | Lựa chọn writable có mặc định/quy tắc hợp lệ theo source | State độc lập thực sự |
| Ví dụ | Tổng tiền, danh sách lọc | Phương thức giao hàng đang chọn | Từ khóa người dùng nhập |

**Không nên thay mọi `computed` bằng `linkedSignal`.** Nếu tổng tiền là giá trị suy ra và không được ghi, dùng `computed` sẽ bảo vệ invariant tốt hơn. Chỉ dùng `linkedSignal` khi việc người dùng cập nhật giá trị **là yêu cầu nghiệp vụ**.

## 9. linkedSignal: lựa chọn writable phụ thuộc danh sách hợp lệ

Giả sử trang thanh toán có các phương thức giao hàng do server hoặc chính sách địa chỉ quyết định. Người dùng phải được chọn một phương thức, nhưng khi đổi địa chỉ, những lựa chọn không còn được hỗ trợ phải bị loại bỏ. Đây là state **có thể thay đổi trực tiếp** nhưng vẫn **liên kết với nguồn options**.

### 9.1. Trường hợp đơn giản: chọn mặc định đầu tiên

~~~typescript
import { linkedSignal, signal } from '@angular/core';

interface ShippingOption {
  readonly id: string;
  readonly label: string;
}

const options = signal<readonly ShippingOption[]>([
  { id: 'standard', label: 'Giao tiêu chuẩn' },
  { id: 'express', label: 'Giao nhanh' },
]);

const selectedId = linkedSignal<string | null>(
  () => options()[0]?.id ?? null
);

console.log(selectedId()); // 'standard'.

// Người dùng đổi lựa chọn hợp lệ:
selectedId.set('express');
console.log(selectedId()); // 'express'.

// Danh sách nguồn đổi: linkedSignal đánh giá lại giá trị mặc định.
options.set([
  { id: 'pickup', label: 'Nhận tại cửa hàng' },
]);
console.log(selectedId()); // 'pickup'.
~~~

`linkedSignal(() => options()[0]?.id ?? null)` không có cùng ý nghĩa với `computed(() => options()[0]?.id ?? null)`. Với `computed`, không thể gọi `selectedId.set('express')`. Với `linkedSignal`, người dùng có thể thay lựa chọn hiện tại; khi source thay đổi, giá trị được liên kết sẽ được tính lại.

**Giới hạn của mẫu đơn giản:** mọi lần options được xem là thay đổi có thể làm selection trở lại phần tử đầu, kể cả khi lựa chọn hiện tại vẫn còn hợp lệ. Nếu UX yêu cầu **giữ lựa chọn cũ khi nó vẫn có trong danh sách mới**, dùng dạng `source/computation` để đọc giá trị trước đó.

### 9.2. Giữ lựa chọn cũ nếu vẫn hợp lệ

~~~typescript
import { linkedSignal, signal } from '@angular/core';

interface Option {
  readonly id: string;
  readonly label: string;
}

const options = signal<readonly Option[]>([
  { id: 'standard', label: 'Tiêu chuẩn' },
  { id: 'express', label: 'Nhanh' },
]);

const selectedId = linkedSignal({
  source: () => options(),
  computation: (currentOptions, previous) => {
    const oldSelectedId = previous?.value ?? null;

    if (
      oldSelectedId !== null
      && currentOptions.some((option) => option.id === oldSelectedId)
    ) {
      return oldSelectedId;
    }

    return currentOptions[0]?.id ?? null;
  },
});

console.log(selectedId()); // 'standard'.

selectedId.set('express');
console.log(selectedId()); // 'express'.

// Options thay đổi, 'express' còn: giữ nguyên lựa chọn.
options.set([
  { id: 'express', label: 'Giao nhanh' },
  { id: 'pickup', label: 'Nhận tại cửa hàng' },
]);
console.log(selectedId()); // 'express'.

// Options thay đổi, 'express' mất: dùng phần tử đầu.
options.set([
  { id: 'pickup', label: 'Nhận tại cửa hàng' },
]);
console.log(selectedId()); // 'pickup'.

// Không có lựa chọn hợp lệ.
options.set([]);
console.log(selectedId()); // null.
~~~

Trong dạng này, `previous` giúp truy cập **giá trị `linkedSignal` ở lần tính trước**, qua `previous?.value`; `previous?.source` cũng có thể hữu ích khi cần biết nguồn trước đó. Đây là một quan hệ gần với “giá trị do người dùng chọn, nếu vẫn hợp lệ; nếu không, lấy mặc định”, khác với phép tính thuần bắt buộc một kết quả duy nhất.

**Không tự suy ra có validation cho mọi lệnh set:** `selectedId.set('invalid')` vẫn có thể làm state không hợp lệ nếu code cho phép. `linkedSignal` giúp tái tính khi **source** thay đổi, không phải hệ thống ủy quyền/kiểm tra giá trị cho mọi phương thức ghi. Hãy chỉ cho phép chọn ID tồn tại trong nguồn.

~~~typescript
function chooseOption(id: string): void {
  if (options().some((option) => option.id === id)) {
    selectedId.set(id);
  }
}
~~~

Với state dùng chung cho nhiều component, nên đóng gói `linkedSignal` bên trong service/Store và chỉ xuất một API lệnh chọn có kiểm tra, tránh để consumer nào cũng có thể ghi tùy ý.

## 10. Thay phạm vi nguồn: đừng giữ lựa chọn cũ sai người dùng hoặc workspace

Một lựa chọn có vẻ hợp lệ theo `id` vẫn có thể **không hợp lệ về mặt phạm vi**. Ví dụ workspace A và B đều có một tab với ID `'overview'` nhưng trạng thái/ý nghĩa khác nhau, hoặc hai khách hàng có phương thức thanh toán trùng ID nội bộ. Khi chuyển workspace, ta có thể cần **bắt buộc reset về lựa chọn mặc định**, kể cả khi ID cũ xuất hiện trong danh sách mới.

Dạng `linkedSignal({source, computation})` cho phép đưa phạm vi vào cùng một nguồn:

~~~typescript
import { linkedSignal, signal } from '@angular/core';

interface Option {
  readonly id: string;
  readonly label: string;
}

const workspaceId = signal('workspace-A');

const availableOptions = signal<readonly Option[]>([
  { id: 'overview', label: 'Tổng quan A' },
  { id: 'details', label: 'Chi tiết A' },
]);

const selection = linkedSignal({
  source: () => ({
    workspace: workspaceId(),
    options: availableOptions(),
  }),
  computation: (source, previous) => {
    const sameWorkspace =
      previous?.source.workspace === source.workspace;

    const oldId = sameWorkspace
      ? previous?.value ?? null
      : null;

    if (
      oldId !== null
      && source.options.some((option) => option.id === oldId)
    ) {
      return oldId;
    }

    return source.options[0]?.id ?? null;
  },
});

selection.set('details');

// Chuyển workspace và options theo sự kiện nghiệp vụ.
workspaceId.set('workspace-B');
availableOptions.set([
  { id: 'overview', label: 'Tổng quan B' },
  { id: 'reports', label: 'Báo cáo B' },
]);

console.log(selection()); // 'overview'.
~~~

**Điểm đáng chú ý về tính nguyên tử:** trong ví dụ, `workspaceId.set(...)` và `availableOptions.set(...)` là **hai phép ghi**. Nếu code khác đọc `selection()` ở giữa hai bước, nó có thể thấy tổ hợp “workspace B nhưng options A”. Với nghiệp vụ bảo mật hoặc chọn quyền truy cập, nên lưu **phạm vi và danh sách options đã xác minh** trong **một source state thống nhất**, rồi thay state bằng một lệnh `set(...)`:

~~~typescript
import { linkedSignal, signal } from '@angular/core';

interface Option {
  readonly id: string;
  readonly label: string;
}

interface WorkspaceOptions {
  readonly workspace: string;
  readonly options: readonly Option[];
}

const sourceState = signal<WorkspaceOptions>({
  workspace: 'workspace-A',
  options: [
    { id: 'overview', label: 'Tổng quan A' },
    { id: 'details', label: 'Chi tiết A' },
  ],
});

const selectedId = linkedSignal({
  source: () => sourceState(),
  computation: (current, previous) => {
    const canKeepOld =
      current.workspace === previous?.source.workspace
      && current.options.some(
        (option) => option.id === previous?.value
      );

    return canKeepOld
      ? previous!.value
      : current.options[0]?.id ?? null;
  },
});

sourceState.set({
  workspace: 'workspace-B',
  options: [{ id: 'overview', label: 'Tổng quan B' }],
});
~~~

Trong ví dụ thứ hai, dữ liệu cùng thuộc một phiên/phạm vi được thay cùng lúc. Đây là cách thiết kế tốt hơn khi một bất biến nghiệp vụ phụ thuộc nhiều field phải nhất quán.

**Cảnh báo:** `linkedSignal` không phải cơ chế xác thực hoặc phân quyền. Backend vẫn phải kiểm tra quyền của tài khoản và workspace. Với thông tin riêng tư, khi logout cần xóa dữ liệu thuộc phiên cũ và chặn request cũ ghi lại state; không dựa vào selection đã được tính lại để bảo đảm an toàn dữ liệu.

## 11. Khi nào nên dùng linkedSignal và khi nào nên giữ writable độc lập?

Không phải mọi trạng thái “liên quan đến giá trị khác” đều cần `linkedSignal`.

| Câu hỏi thiết kế | Chọn gì? | Vì sao? |
|---|---|---|
| Giá trị luôn tính hoàn toàn từ source, không có quyền sửa riêng? | `computed` | Chỉ một công thức, không có bản sao mutable |
| Người dùng được sửa một giá trị có mặc định và phải reset/reconcile khi source đổi? | `linkedSignal` | Vừa writable vừa có quan hệ với source |
| Giá trị là đầu vào độc lập, source khác không quyết định nó? | `signal` | Bản thân là nguồn chân lý |
| Dữ liệu đến qua HTTP/Observable, có loading/error/teardown? | Observable/`toSignal`/Store state | Cần xử lý thời gian và lỗi trước khi tính derived |
| Muốn gửi analytics hay tích hợp API imperative khi state thay đổi? | Event handler hoặc `effect` có cleanup | Side effect, không phải phép tính thuần |
| Chọn giá trị trong FormControl được Reactive Forms sở hữu? | Giữ FormControl làm source hoặc thiết kế bridge có owner | Tránh hai writable state cùng sở hữu một ô nhập |

**Ví dụ ngược:** nếu một ô nhập nhận “giá tối đa người dùng tự đặt”, đừng tạo `linkedSignal(() => lowestPrice() * 2)` trừ khi nghiệp vụ thực sự yêu cầu giá tối đa **tự đặt lại** khi dữ liệu sản phẩm đổi. Một giá trị người dùng nhập có thể cần được **giữ nguyên** khi danh sách refresh; khi đó dùng writable `signal` độc lập và một `computed` như `isPriceValid` sẽ rõ ràng hơn.

~~~typescript
import { computed, signal } from '@angular/core';

const userPriceLimit = signal(500_000);
const allowedMaximum = signal(1_000_000);

const isValid = computed(() =>
  userPriceLimit() >= 0
  && userPriceLimit() <= allowedMaximum()
);

// Việc userPriceLimit còn cao hơn mức mới khi policy đổi
// là trạng thái "cần người dùng chỉnh", không bắt buộc phải reset.
allowedMaximum.set(300_000);

console.log(userPriceLimit()); // 500000.
console.log(isValid());        // false.
~~~

Ở đây auto-reset giá người dùng nhập có thể làm mất ý định của họ. `computed` cảnh báo trạng thái không hợp lệ; hành động xác nhận hoặc sửa tiếp do UX quyết định.

## 12. Reactive Forms: tránh hai nguồn writable cùng quản lý ô nhập

Một anti-pattern khác thường gặp trong Angular là để `FormControl` và writable Signal **độc lập** cùng giữ giá trị của một ô tìm kiếm:

~~~typescript
import { FormControl } from '@angular/forms';
import { signal } from '@angular/core';

// Phản ví dụ: hai nguồn writable cùng mô tả một giá trị.
const searchControl = new FormControl('', { nonNullable: true });
const searchText = signal('');

// Một listener cập nhật control -> signal.
// Một listener khác cập nhật signal -> control.
// Cần quản lý vòng lặp phát event, lifecycle và giá trị bị lệch.
~~~

Thay vì tạo đồng bộ hai chiều tùy tiện, chọn **một owner**:

**Reactive Forms là owner:** dùng `FormControl` cho việc nhập và validation; nếu cần đọc giá trị bằng Signals để tính derived state, chuyển `valueChanges` sang một Signal **chỉ đọc từ góc nhìn consumer**, có seed là giá trị thật của control.

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  computed,
} from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-search-input',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <input
      type="search"
      aria-label="Tìm sản phẩm"
      [formControl]="searchControl"
    />
    <p>Từ khóa chuẩn hóa: {{ normalized() }}</p>
  `,
})
export class SearchInputComponent {
  readonly searchControl = new FormControl('', {
    nonNullable: true,
  });

  readonly text = toSignal(this.searchControl.valueChanges, {
    initialValue: this.searchControl.value,
  });

  readonly normalized = computed(() =>
    this.text().trim().toLowerCase()
  );
}
~~~

`normalized` không có `set()`; giá trị thay đổi khi `searchControl.valueChanges` phát. Lưu ý: `searchControl.setValue(..., {emitEvent: false})` cố ý bỏ emission, vì vậy bridge Observable/Signal sẽ không tự thấy thay đổi ấy. Nếu cần điều chỉnh control từ code, hãy thống nhất quy ước phát event, tránh viết thêm một Signal writable không có owner rõ ràng.

**Signal là owner:** nếu form rất đơn giản, có thể dùng `signal('')` cùng binding sự kiện `(input)`. Khi cần validation/phân nhóm/form controls phức tạp, Reactive Forms có thể phù hợp hơn. Hai công cụ có thể phối hợp, nhưng cần chỉ rõ dữ liệu nào được phép ghi và nơi nào chỉ suy ra.

## 13. NgRx Store và SignalStore: selector là derived state ở quy mô ứng dụng

Khi nhiều component cần một loại derived state, NgRx selector hoặc `Store.selectSignal(...)` có thể tạo **cách tính tập trung** từ Store state, tránh mỗi component sao chép dữ liệu ra một writable Signal rồi tự cập nhật.

~~~typescript
import {
  createFeatureSelector,
  createSelector,
} from '@ngrx/store';

interface CartLine {
  readonly id: string;
  readonly unitPrice: number;
  readonly quantity: number;
}

interface CartFeatureState {
  readonly lines: readonly CartLine[];
}

export const selectCartState =
  createFeatureSelector<CartFeatureState>('cart');

export const selectSubtotal = createSelector(
  selectCartState,
  (state) => state.lines.reduce(
    (sum, line) => sum + line.unitPrice * line.quantity,
    0
  )
);

export const selectItemCount = createSelector(
  selectCartState,
  (state) => state.lines.reduce(
    (sum, line) => sum + line.quantity,
    0
  )
);
~~~

Component có thể tiêu thụ các selector dưới dạng Signal:

~~~typescript
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { selectItemCount, selectSubtotal } from './cart.selectors';

@Component({
  selector: 'app-cart-badge',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p>{{ count() }} món</p>
    <p>Tổng: {{ subtotal() }} VND</p>
  `,
})
export class CartBadgeComponent {
  private readonly store = inject(Store);

  readonly count = this.store.selectSignal(selectItemCount);
  readonly subtotal = this.store.selectSignal(selectSubtotal);
}
~~~

Nếu đã dùng Store làm **source state**, không cần thêm `localSubtotal = signal(0)` trong mỗi component rồi `subscribe` selector để gọi `localSubtotal.set(...)`. Selector đã là nguồn derived, component chỉ đọc kết quả.

Với **NgRx SignalStore**, ý tưởng tương tự: phần writable state được owner cập nhật qua methods, còn `withComputed` định nghĩa các giá trị suy ra. Ví dụ cấu trúc minh họa:

~~~typescript
import { computed } from '@angular/core';
import {
  signalStore,
  withComputed,
  withState,
} from '@ngrx/signals';

interface CartLine {
  readonly id: string;
  readonly unitPrice: number;
  readonly quantity: number;
}

interface CartState {
  readonly lines: readonly CartLine[];
}

export const CartSignalStore = signalStore(
  withState<CartState>({ lines: [] }),
  withComputed(({ lines }) => ({
    itemCount: computed(() =>
      lines().reduce((sum, line) => sum + line.quantity, 0)
    ),
    subtotal: computed(() =>
      lines().reduce(
        (sum, line) => sum + line.quantity * line.unitPrice,
        0
      )
    ),
  }))
);
~~~

Đoạn này tập trung vào derived state, chưa định nghĩa method thay đổi giỏ; ứng dụng thực cần bổ sung `withMethods` và `patchState` để kiểm soát các thao tác ghi. Cách tổ chức source/derived state vẫn giữ nguyên dù dùng Signals thuần, Store selectors hay SignalStore.

**NgRx Effects** phù hợp việc điều phối action với API, hủy request cũ hoặc xử lý lỗi. Nó không nên trở thành một hệ thống sao chép mọi selector sang một writable Signal khác. Với data async, hãy để Store/SignalStore phản ánh `idle/loading/success/error` rồi dùng selector/computed tính view model.

## 14. Performance và consistency: computed nhanh hơn “đồng bộ thủ công” ở điểm nào?

Không nên coi `computed` là phép tối ưu hiệu năng tự động cho **mọi** tình huống. Giá trị chính của nó là **nguồn chân lý và invalidation có kiểm soát**; lazy evaluation và memoization thường giúp tránh tính lại khi không cần, nhưng một phép tính lớn vẫn có thể tốn CPU mỗi khi dependency thực sự đổi.

### 14.1. Chỉ đọc khi cần, không tự nhân bản dữ liệu

~~~typescript
import { computed, signal } from '@angular/core';

const allPrices = signal<readonly number[]>([10, 20, 30]);

let computationCount = 0;

const sum = computed(() => {
  computationCount++;
  return allPrices().reduce((total, price) => total + price, 0);
});

// Nếu không ai đọc sum, chưa cần tính.
console.log(computationCount); // 0.
console.log(sum());            // 60.
console.log(sum());            // 60, dùng memoized result.
console.log(computationCount); // 1.

allPrices.set([10, 20, 30, 40]);
console.log(sum());            // 100.
console.log(computationCount); // 2.
~~~

Đừng nhầm **giảm số lần tính không cần thiết** với việc đẩy CPU work sang thread khác. `computed` vẫn chạy logic JavaScript trong ngữ cảnh thông thường; nếu xử lý hàng triệu phần tử gây đứng UI, cần tối ưu thuật toán, chia nhỏ hoặc cân nhắc Web Worker.

### 14.2. Không đột biến array/object đang nằm trong source

~~~typescript
import { computed, signal } from '@angular/core';

interface Product {
  readonly id: string;
  readonly price: number;
}

const products = signal<readonly Product[]>([
  { id: 'a', price: 100 },
]);

const sum = computed(() =>
  products().reduce((acc, product) => acc + product.price, 0)
);

// Sai: biến đổi tham chiếu chứa trong Signal có thể không báo thay đổi:
// (products() as Product[])[0].price = 200;

// Đúng:
products.update((current) =>
  current.map((product) =>
    product.id === 'a'
      ? { ...product, price: 200 }
      : product
  )
);

console.log(sum()); // 200.
~~~

Signal mặc định so sánh bằng cơ chế giống `Object.is`. Giữ nguyên tham chiếu rồi sửa nội dung có thể không tạo notification cho phụ thuộc. Cấu trúc `readonly` và phép thay object giúp giới hạn rủi ro, dù TypeScript readonly không phải deep-freeze runtime.

### 14.3. Cẩn thận equality tùy biến

Angular có tùy chọn equality cho Signals/computed trong những phiên bản hỗ trợ. Nếu coi hai giá trị “bằng nhau” theo một phép so sánh tùy biến, các consumer có thể không nhận ra một thay đổi mà nghiệp vụ thực sự quan tâm. Không dùng deep equality như một phương thuốc mặc định để che việc tạo dữ liệu trùng hoặc mutation sai; đo hiệu năng trước và bảo đảm quy tắc equality phản ánh đúng dữ liệu quan sát được.

### 14.4. Tránh xây dependency lớn hơn nhu cầu

Nếu chỉ một thành phần UI cần tổng tiền, đừng dựng một `computed` khổng lồ vừa sắp xếp toàn bộ 100.000 sản phẩm vừa tải dữ liệu bên ngoài. Tách derived state theo phần dữ liệu thực sự phụ thuộc: `filtered`, `sorted`, `pageCount`, `visible` hoặc các selector có trách nhiệm rõ ràng. Điều này giúp kiểm thử và tối ưu mỗi bước dễ hơn, nhưng cũng cần tránh tạo quá nhiều lớp `computed` không có ý nghĩa riêng.

## 15. Kiểm thử: không còn hai writable state bị lệch

Một test trực tiếp cho `computed` chứng minh rằng dù cập nhật nguồn theo thứ tự nào, tổng tiền luôn tương ứng với nguồn hiện tại.

~~~typescript
import { computed, signal } from '@angular/core';

describe('derived state', () => {
  it('giữ tổng tiền nhất quán sau mọi thay đổi', () => {
    const quantity = signal(1);
    const unitPrice = signal(100_000);
    const discount = signal(0);

    const total = computed(() =>
      Math.round(
        quantity() * unitPrice() * (1 - discount())
      )
    );

    expect(total()).toBe(100_000);

    quantity.set(3);
    expect(total()).toBe(300_000);

    unitPrice.set(120_000);
    expect(total()).toBe(360_000);

    discount.set(0.1);
    expect(total()).toBe(324_000);

    quantity.set(0);
    expect(total()).toBe(0);
  });

  it('memoize khi đọc lại mà source không đổi', () => {
    const source = signal(5);
    let calls = 0;

    const doubled = computed(() => {
      calls += 1;
      return source() * 2;
    });

    expect(calls).toBe(0);
    expect(doubled()).toBe(10);
    expect(doubled()).toBe(10);
    expect(calls).toBe(1);

    source.set(7);
    expect(doubled()).toBe(14);
    expect(calls).toBe(2);
  });
});
~~~

### Kiểm thử linkedSignal khi options thay đổi

~~~typescript
import { linkedSignal, signal } from '@angular/core';

interface Option {
  readonly id: string;
}

describe('linked selection', () => {
  it('giữ selection hợp lệ và fallback khi không còn', () => {
    const options = signal<readonly Option[]>([
      { id: 'standard' },
      { id: 'express' },
    ]);

    const selected = linkedSignal({
      source: () => options(),
      computation: (current, previous) => {
        const oldId = previous?.value ?? null;

        return current.some((option) => option.id === oldId)
          ? oldId
          : current[0]?.id ?? null;
      },
    });

    expect(selected()).toBe('standard');

    selected.set('express');
    expect(selected()).toBe('express');

    options.set([
      { id: 'express' },
      { id: 'pickup' },
    ]);
    expect(selected()).toBe('express');

    options.set([{ id: 'pickup' }]);
    expect(selected()).toBe('pickup');

    options.set([]);
    expect(selected()).toBeNull();
  });

  it('không giữ selection xuyên workspace', () => {
    const source = signal({
      workspace: 'A',
      ids: ['overview', 'details'] as readonly string[],
    });

    const selected = linkedSignal({
      source: () => source(),
      computation: (current, previous) => {
        const canReuse =
          previous?.source.workspace === current.workspace
          && current.ids.includes(previous.value);

        return canReuse
          ? previous!.value
          : current.ids[0] ?? null;
      },
    });

    selected.set('details');

    source.set({
      workspace: 'B',
      ids: ['overview', 'details'],
    });

    expect(selected()).toBe('overview');
  });
});
~~~

**Các test thực tế cần thêm:**

- Thay đổi danh sách rỗng → có lựa chọn → rỗng; `selected` không trỏ đến phần tử không tồn tại.
- Các source đổi liên tiếp, giá trị derived luôn là kết quả mới nhất, không bị effect ghi đè trễ.
- Người dùng chọn một lựa chọn không hợp lệ: API chọn phải từ chối, không chỉ trông đợi `linkedSignal` tự ngăn `set`.
- HTTP trả kết quả cũ sau truy vấn mới: `switchMap` hoặc session guard ngăn ghi dữ liệu cũ.
- Đăng xuất và chuyển user/workspace: source riêng tư reset đúng phạm vi, selection linked không giữ dữ liệu phiên trước.
- Template sử dụng `@if`/`@switch` hiển thị đúng nhánh loading/error/success mà không cần writable copy.

**Không cần dùng effect để kiểm thử kết quả của computed.** Có thể đọc trực tiếp `derived()` sau khi cập nhật nguồn. Với `toSignal`, HTTP hay Effect, dùng `TestBed`/`HttpTestingController` và công cụ flush phù hợp để kiểm tra lifecycle bất đồng bộ.

## 16. Những lỗi thường gặp khi thiết kế derived state

| Triệu chứng | Nguyên nhân | Hướng sửa |
|---|---|---|
| Tổng tiền hiển thị sai sau một nhánh update | Hai writable Signal phải cập nhật thủ công | Giữ source; tạo `computed` cho tổng tiền |
| Effect cập nhật writable gây phát sinh nhiều lượt render | Dùng effect truyền dữ liệu thay vì suy ra | Đổi sang `computed` |
| Người dùng không thể đổi lựa chọn hiện tại | Dùng `computed` cho dữ liệu vốn cần ghi | Xem `linkedSignal` hoặc writable intent riêng |
| Options đổi khiến selection trỏ ID đã xóa | Writable selection không ràng buộc options | `linkedSignal` với fallback/validation |
| Selection bị reset dù ID vẫn hợp lệ | LinkedSignal đơn giản chọn phần tử đầu mỗi lần source đổi | Dùng `source/computation` và kiểm tra `previous.value` |
| Đổi workspace nhưng vẫn giữ lựa chọn từ workspace trước | Chỉ kiểm tra ID, không kiểm tra source identity | Đưa workspace vào source và reset theo ranh giới |
| Code chọn ID tùy ý làm state không hợp lệ | Cho phép gọi `selected.set(...)` mọi nơi | Đóng gói writable, cung cấp method kiểm tra |
| FormControl và Signal không khớp nhau | Hai writable owner cho cùng một ô nhập | Chọn một owner; bridge read-only qua `toSignal` |
| Giỏ hàng sửa trực tiếp object/mảng nhưng UI không đổi | Mutation giữ tham chiếu cũ | Dùng `update` với mảng/object mới |
| UI hiển thị không có kết quả khi API còn pending | Dùng `[]` làm trạng thái chưa tải | Mô hình hóa `idle/loading/success/error` |
| API kết thúc nhưng một effect vẫn giữ bản sao dữ liệu cũ | Derived được lưu writable và không được reset | `computed` từ một state hiện hành |
| CPU nặng dù dùng computed | Phép tính quá lớn vẫn chạy trên JS thread | Tối ưu, phân lô hoặc dùng Worker/backend |
| Root Store và local Signal cùng có quyền sửa giỏ | Nhiều nguồn chân lý không được điều phối | Chọn Store hoặc service owner, consumer chỉ đọc |
| Computed có gọi HTTP/analytics | Trộn phép tính thuần với side effect | Dùng service, Effect, handler hoặc effect có cleanup |
| NgRx selector bị copy qua writable trong component | Subscribe để set state đã có sẵn từ Store | `Store.selectSignal(selector)` hoặc `AsyncPipe` |

## 17. Bài thực hành: từ hai writable Signal sang một nguồn chân lý

Một màn hình Angular quản lý đăng ký khóa học có các dữ kiện:

- `courses` là danh sách khóa học đã tải, mỗi khóa có `id`, `title` và `price`.
- Người dùng chọn một khóa học trong danh sách.
- Có thể áp mã giảm giá làm thay đổi `discountRate`, từ 0 đến 1.
- Khi danh sách khóa học đổi, lựa chọn hiện tại được giữ **nếu ID còn hợp lệ**; nếu không, chọn khóa đầu tiên hoặc `null` nếu danh sách rỗng.
- Khi chuyển `workspaceId`, lựa chọn từ workspace cũ phải **reset**, kể cả hai workspace có trùng ID.
- Cần hiển thị số khóa học, giá cuối của khóa đang chọn và trạng thái có thể thanh toán.
- Dữ liệu khóa học đến từ API; trước response, màn hình phải hiển thị `loading` thay vì “không có khóa”.

**Yêu cầu:**

1. Phân loại `courses`, `discountRate`, `selectedId`, `courseCount`, `selectedCourse`, `payablePrice`, `canCheckout` thành source, linked writable hoặc derived state.
2. Chỉ ra lỗi của thiết kế `courseCount = signal(0)` và `payablePrice = signal(0)` được cập nhật thủ công sau mỗi lần gọi `courses.set(...)`.
3. Viết `computed` cho số lượng khóa học, khóa học đang chọn và giá sau giảm giá.
4. Dùng `linkedSignal({source, computation})` để chọn ID, giữ nếu còn hợp lệ trong cùng workspace và reset khi workspace đổi.
5. Phân biệt thay đổi “mã giảm giá” với thay đổi “khóa học đang chọn”: trường nào là source và trường nào là derived?
6. Nếu muốn cho người dùng tự gõ **giá muốn trả** nhưng hệ thống chỉ kiểm tra hạn mức, có nên đặt giá gõ đó trong `computed`/`linkedSignal` không? Vì sao?
7. Thêm kiểu `LoadState<readonly Course[]>` với `loading` và `success`, bảo đảm API chưa trả không bị hiểu nhầm thành `[]`.
8. Đề xuất ít nhất ba test: giá cập nhật đúng sau thay khóa/giảm giá, selection fallback đúng và reset khi workspace đổi.

### Gợi ý tự đối chiếu

1. `courses`, `discountRate` và `workspaceId` là nguồn thật; `selectedId` có thể dùng `linkedSignal` vì người dùng được chọn nhưng sự hợp lệ phụ thuộc source. `courseCount`, `selectedCourse`, `payablePrice` và `canCheckout` là các phép suy ra nên dùng `computed`.
2. Bất kỳ nhánh code nào quên cập nhật `courseCount` hoặc `payablePrice` đều làm state mâu thuẫn; viết effect để sửa chỉ tạo bản sao writable và phụ thuộc thêm vào thời điểm chạy.
3. Có thể viết:

   ~~~typescript
   import { computed } from '@angular/core';

   // Giả sử courses(), selectedId(), discountRate()
   // đã là các Signal thích hợp.

   const courseCount = computed(() => courses().length);

   const selectedCourse = computed(() =>
     courses().find((course) => course.id === selectedId()) ?? null
   );

   const payablePrice = computed(() => {
     const course = selectedCourse();
     return course === null
       ? null
       : Math.round(course.price * (1 - discountRate()));
   });
   ~~~

   `payablePrice` trả `number | null` để không nhầm trường hợp chưa chọn với giá `0` hợp lệ.

4. Tạo một source gồm `workspaceId` và `courses` (cùng trạng thái phiên), dùng `previous?.source.workspaceId` để xác định có được giữ `previous?.value` không. Khi workspace khác, luôn fallback hoặc `null`; khi cùng workspace, chỉ giữ ID nếu xuất hiện trong danh sách mới. Không cho `set` ID không tồn tại.
5. `discountRate` có thể được đổi độc lập theo mã giảm giá nên là source. Giá sau giảm giá được tính từ khóa đang chọn và mức giảm giá nên là derived.
6. “Giá muốn trả” là **ý định nhập độc lập**. Dùng `signal` hoặc FormControl làm owner, `computed` để kiểm tra điều kiện hợp lệ; không auto-reset nếu nghiệp vụ cần giữ ý định người dùng.
7. Dùng `{status:'loading'}` trước response và `{status:'success', value: courses}` sau khi nhận dữ liệu. `[]` chỉ thể hiện API xác nhận không có khóa, không phải đang tải.
8. Test thay `discountRate` phải cập nhật `payablePrice` mà không cần `set(payablePrice)`; khi xóa khóa đang chọn, `selectedId` fallback; khi đổi workspace, selection reset kể cả ID cũ vẫn xuất hiện.

## 18. Checklist trước khi thêm một writable Signal mới

- [ ] Giá trị này có được tính hoàn toàn từ những state hiện có không? Nếu có, dùng `computed`.
- [ ] Tôi có đang tạo hai writable Signal cho cùng một sự thật và cần đồng bộ thủ công không?
- [ ] Có đang dùng `effect` chỉ để copy source sang derived writable không?
- [ ] Giá trị có thật sự cần quyền `set` độc lập bởi người dùng không?
- [ ] Nếu cần writable và source thay đổi, `linkedSignal` có phản ánh đúng quy tắc reset/giữ lựa chọn không?
- [ ] Source có bao gồm user/workspace/tenant nếu những ranh giới đó ảnh hưởng lựa chọn không?
- [ ] Method ghi có từ chối selection không hợp lệ, thay vì để consumer tùy ý `set` không?
- [ ] State bất đồng bộ có `idle/loading/success/error`, tránh dùng mảng rỗng như seed giả không?
- [ ] Mảng/object được cập nhật bất biến để Angular nhận biết dependency thay đổi không?
- [ ] Trong Reactive Forms và NgRx, đã chọn **một chủ sở hữu writable** duy nhất chưa?
- [ ] Các giá trị suy ra có được giữ readonly, có type phù hợp với `null/undefined` chưa?
- [ ] Đã kiểm thử thay đổi nhiều source, reset selection, dữ liệu rỗng và chuyển phiên chưa?

**Nguyên tắc ghi nhớ:** **Source state là thứ cần được cập nhật; derived state là thứ cần được tính.** Giữ một nguồn chân lý và dùng `computed` để loại bỏ việc đồng bộ các bản sao writable. Chỉ dùng `linkedSignal` khi một giá trị vừa cần **người dùng được ghi** vừa có quy tắc **tái tính khi source đổi**. Sự tách bạch này giúp các luồng Signals, RxJS và NgRx trong Angular dễ nhất quán, dễ kiểm thử và giảm nguy cơ trạng thái cũ xuất hiện ở sai thời điểm.

### Tài liệu tham khảo

- [Angular — Signals](https://angular.dev/guide/signals)
- [Angular — computed](https://angular.dev/api/core/computed)
- [Angular — linkedSignal](https://angular.dev/guide/signals/linked-signal)
- [Angular — linkedSignal API](https://angular.dev/api/core/linkedSignal)
- [Angular — WritableSignal](https://angular.dev/api/core/WritableSignal)
- [Angular — RxJS interop with Signals](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — Reactive Forms](https://angular.dev/guide/forms/reactive-forms)
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests)
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing)
- [NgRx — Store selectors](https://ngrx.io/guide/store/selectors)
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)


