# Thiết kế service sở hữu state với API đọc và lệnh cập nhật rõ

Một component Angular có thể bắt đầu rất đơn giản: vài Signal cho danh sách, tổng tiền, trạng thái loading và lỗi. Nhưng khi nhiều component cùng đọc hoặc thay đổi dữ liệu, việc để bất kỳ component nào cũng có thể gọi `set`/`update` sẽ làm **quy tắc nghiệp vụ bị phân tán**. Một nơi tăng số lượng, nơi khác xóa item, nơi khác quên cập nhật tổng tiền hoặc gửi HTTP trùng. Lúc ấy, vấn đề không nằm ở Signals hay RxJS mà ở **quyền sở hữu state**.

Giải pháp nền tảng là thiết kế một **service sở hữu state**: dữ liệu có thể ghi nằm ở bên trong, bên ngoài chỉ đọc những giá trị đã công bố và thực hiện thay đổi thông qua **lệnh (command) có tên, đầu vào, quy tắc và kết quả rõ ràng**. Service quyết định cách cập nhật bất biến, điều kiện hợp lệ, ai chịu trách nhiệm side effect và khi nào tài nguyên được dọn.

Bài này thuộc chương **Dịch vụ trạng thái** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy request lỗi thời và kiểm thử các chuyển trạng thái. Trọng tâm của bài là **thiết kế ranh giới API giữa service và các component tiêu thụ**, không phải chỉ thay một biến thường bằng `signal()`.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **state nguồn**, **state dẫn xuất**, **event/command** và **side effect** khi thiết kế service.
- Giữ `WritableSignal` ở phạm vi private; công bố `Signal<T>` chỉ đọc, `computed` và các method cập nhật có chủ đích.
- Thiết kế lệnh như `addProduct`, `setQuantity`, `removeProduct`, `clear` thay vì buộc component biết cấu trúc lưu trữ bên trong.
- Duy trì invariant nghiệp vụ bằng **immutable update**, kiểm tra đầu vào, no-op hợp lý và một nguồn sự thật.
- Chọn **DI scope** cho service: một instance theo component/feature, theo route hay toàn ứng dụng.
- Phân biệt lệnh đồng bộ với công việc HTTP: dùng RxJS để xử lý event, cancellation, lỗi và lifecycle; không gắn side effect ngầm vào getter.
- Hiểu giới hạn của `asReadonly()` và kiểu `readonly`: chúng không tự đóng băng object lồng nhau ở runtime.
- Kiểm thử state qua nhiều chuỗi thao tác, no-op, cập nhật bất biến, request lỗi thời và việc các component chia sẻ đúng instance service.

## 1. State có chủ sở hữu nghĩa là gì?

Một service sở hữu state là nơi **quyền ghi và quy tắc chuyển trạng thái được tập trung**. Component không quyết định bằng cách nào để sửa dữ liệu bên trong store; nó chỉ gửi **ý định nghiệp vụ**.

Ví dụ component cần thêm sản phẩm vào giỏ hàng:

~~~ts
// Cách tổ chức không rõ quyền sở hữu:
cartItems.update(items => [...items, product]);

// API theo ý định nghiệp vụ:
cartStore.addProduct(product);
~~~

Ở dòng đầu, bất kỳ nơi nào có `cartItems` cũng có thể thêm item, nhưng ai chịu trách nhiệm nếu sản phẩm đã tồn tại, số lượng không hợp lệ hoặc cần cập nhật lại tổng tiền?

Ở dòng thứ hai, service có thể định nghĩa hợp đồng: sản phẩm đã có thì tăng quantity; sản phẩm chưa có thì thêm một dòng mới; đầu vào không hợp lệ thì từ chối; tổng tiền được `computed` tự suy diễn. Component không cần biết chi tiết ấy.

### 1.1. Bốn loại dữ liệu/hành động cần tách bạch

| Thành phần | Ví dụ | Ai nên sở hữu? |
| --- | --- | --- |
| **State nguồn có thể ghi** | Danh sách `CartLine[]`, ID đang chọn | Service/feature owner |
| **State dẫn xuất** | Tổng số lượng, tổng tiền, nút lưu có được bật không | `computed` trong service hoặc component |
| **Command/event** | Người dùng nhấn Thêm, Xóa, Tìm, Thử lại | Method rõ tên, `Subject`/action khi cần xử lý mỗi lần |
| **Side effect** | HTTP, điều hướng, analytics, lưu xuống server | Service/effect có lifecycle và concurrency rõ |

State trả lời: **“Bây giờ dữ liệu là gì?”**. Event/command trả lời: **“Một yêu cầu thực hiện đã xảy ra.”**. Hai lần nhấn “Tải lại” với cùng query vẫn là hai event, trong khi `query.set(query())` có thể không phải một thay đổi state.

### 1.2. Sơ đồ ranh giới

~~~mermaid
flowchart LR
  A[Component A] -->|addProduct| C[CartStore]
  B[Component B] -->|removeProduct| C
  C --> D[private WritableSignal]
  D --> E[public readonly Signal]
  D --> F[computed totals]
  E --> A
  E --> B
  F --> A
  F --> B
~~~

Mũi tên đọc hướng **từ service ra component**; mũi tên command hướng **từ component vào service**. Component không cần biết `WritableSignal` hay chi tiết immutable update được thực hiện như thế nào.

## 2. Thiết kế API tối thiểu: private Signal, public readonly và command

Bắt đầu từ một ví dụ nhỏ: bộ đếm không được âm.

~~~ts
import { Injectable, computed, signal } from '@angular/core';

@Injectable()
export class CounterStore {
  private readonly countSource = signal(0);

  readonly count = this.countSource.asReadonly();
  readonly isEmpty = computed(() => this.count() === 0);

  increment(): void {
    this.countSource.update(current => current + 1);
  }

  decrement(): void {
    this.countSource.update(current =>
      Math.max(0, current - 1),
    );
  }

  reset(): void {
    this.countSource.set(0);
  }
}
~~~

Bên sử dụng:

~~~ts
const store = new CounterStore();

console.log(store.count()); // 0
console.log(store.isEmpty()); // true

store.increment();
store.increment();

console.log(store.count()); // 2

store.decrement();
console.log(store.count()); // 1
~~~

Bên ngoài **không có API hợp lệ** kiểu `store.count.set(-5)`, vì `count` được công bố dưới dạng `Signal<number>` chỉ đọc. Muốn giảm, caller phải dùng `decrement()`; method bảo vệ invariant `count >= 0`.

### 2.1. Vì sao không public `WritableSignal`?

~~~ts
// Khó kiểm soát:
readonly count = signal(0);
~~~

Nếu field trên được public, component bất kỳ có thể gọi:

~~~ts
store.count.set(-999);
store.count.update(value => value * 100);
~~~

Với state đơn giản nội bộ một component, public WritableSignal đôi lúc là lựa chọn có chủ đích. Nhưng khi service đóng vai trò **ranh giới nghiệp vụ giữa nhiều consumer**, việc để mọi consumer có quyền ghi sẽ làm mất giá trị lớn nhất của service: **một chỗ kiểm soát luật thay đổi**.

### 2.2. `asReadonly()` không đồng nghĩa deep-freeze

~~~ts
interface Profile {
  name: string;
  settings: { notifications: boolean };
}

const profileSource = signal<Profile>({
  name: 'Mai',
  settings: { notifications: true },
});

const profile = profileSource.asReadonly();
~~~

`profile.set(...)` không hợp lệ về type, nhưng `profile().settings.notifications = false` vẫn có thể sửa object tại runtime nếu dữ liệu mutable. `asReadonly()` **chỉ loại quyền cập nhật Signal qua API**, không tự sao chép hoặc đóng băng sâu object mà Signal chứa.

Để giảm rủi ro:

- Công bố kiểu dữ liệu có `readonly` ở từng cấp cần thiết.
- Không đưa raw mutable object của nguồn bên ngoài vào store nếu các nơi khác còn giữ quyền sửa nó.
- Tạo **snapshot bất biến** khi thực hiện command; không mutate object được Signal lưu.
- Với ranh giới cần bảo vệ cứng ở runtime, cân nhắc clone/freeze hoặc data structure chuyên biệt, kèm chính sách hiệu năng.

## 3. API đọc nên ổn định, dễ hiểu và không tạo side effect

Một public API tốt giúp component trả lời rõ:

- **Giá trị hiện tại:** `store.items()`, `store.selectedId()`.
- **Giá trị dẫn xuất:** `store.total()`, `store.canCheckout()`.
- **Hành động:** `store.addProduct(...)`, `store.clear()`.
- **Kết quả async:** `store.loadState()` với các nhánh có kiểu.

Không nên yêu cầu component tự biết “sau khi sửa `items` thì phải cập nhật `total` và bật `canCheckout`”. Hai giá trị này nên được suy ra từ **một state nguồn**.

### 3.1. `computed` thay cho copy state

~~~ts
import { computed, signal } from '@angular/core';

const quantity = signal(2);
const unitPrice = signal(120_000);

// Đúng: tổng luôn được suy diễn từ state nguồn hiện tại.
const total = computed(() => quantity() * unitPrice());
~~~

Không cần:

~~~ts
const totalWritable = signal(0);

// Anti-pattern khi chỉ dùng effect để copy state:
effect(() => {
  totalWritable.set(quantity() * unitPrice());
});
~~~

Với state thuần, effect tạo thêm một nơi có quyền ghi, có thể phát sinh trạng thái trung gian không nhất quán. `computed` được thiết kế để dẫn xuất giá trị đồng bộ, lazy và memoized.

### 3.2. Tránh getter khởi chạy công việc

~~~ts
// Tránh trong service state:
get products$() {
  return this.http.get('/api/products');
}
~~~

Mỗi lần caller truy cập getter có thể tạo một Observable HTTP cold mới. Nếu template hay component subscribe nhiều lần, nó có thể phát sinh nhiều request, dù tên getter trông giống một field đọc.

Nếu muốn cung cấp Observable, dùng một property có tham chiếu ổn định và **nói rõ policy subscription/cache**. Nếu muốn đọc state, dùng Signal. Nếu muốn tải lại, cung cấp **command `refresh()`**.

### 3.3. API đọc và lệnh không nên nhập làm một

~~~ts
// Không nên khiến việc đọc dữ liệu âm thầm tạo request:
get currentProducts() {
  this.refresh();
  return this.products();
}
~~~

Một lần change detection không nên bị biến thành command tải dữ liệu. Caller cần có thể đọc state nhiều lần mà không gây ghi, HTTP hoặc analytics ngoài dự đoán.

## 4. Thiết kế command: đặt tên theo nghiệp vụ, không theo field

So sánh hai kiểu API:

| API theo field | API theo ý định | Lợi ích |
| --- | --- | --- |
| `setItems(items)` ở mọi nơi | `addProduct(product)`, `removeProduct(id)` | Kiểm soát trùng item và invariant |
| `setQuantityRaw(n)` | `increase(id)`, `decrease(id)`, `setQuantity(id,n)` | Rõ quy tắc số lượng |
| `setLoading(true)` từ component | `search()`/`refresh()` | Service sở hữu state machine HTTP |
| `setUser(null)` rải rác | `logout()` | Tập trung reset state phiên |
| `setSelectedId(anyId)` | `selectExisting(id)` | Bảo đảm ID hợp lệ |
| `setStatus('success')` trước HTTP | `save()` rồi xử lý response | Không báo thành công trước xác nhận |

**Command là hợp đồng.** Mỗi method nên quy định đầu vào nào hợp lệ, nếu không có gì để thay đổi thì làm gì, trạng thái nào phải duy trì và có side effect nào được thực hiện.

### 4.1. Phân biệt `set` và `update` bên trong service

~~~ts
reset(): void {
  this.counterSource.set(0);
}

increment(): void {
  this.counterSource.update(current => current + 1);
}
~~~

`set` phù hợp khi biết trạng thái đích. `update` phù hợp khi trạng thái tiếp theo phụ thuộc **giá trị mới nhất tại thời điểm cập nhật**.

Không nên chụp snapshot trước `await` rồi dùng nó ghi đè giá trị hiện tại:

~~~ts
async function incrementAfterWork(work: () => Promise<void>) {
  const before = counterSource();

  await work();

  counterSource.set(before + 1); // Có thể dùng snapshot cũ.
}
~~~

Khi ý định là “cộng một sau khi việc hoàn tất”, dùng:

~~~ts
async function incrementAfterWork(work: () => Promise<void>) {
  await work();
  counterSource.update(current => current + 1);
}
~~~

Điều này tránh **mất lượt tăng trên cùng Signal**, nhưng không tạo transaction phía server và không thay chính sách xử lý nhiều HTTP response.

## 5. Ví dụ đầy đủ: CartStore sở hữu state và mọi lệnh chỉnh sửa

Ta xây dựng giỏ hàng với các quy tắc:

1. Mỗi sản phẩm chỉ có **một dòng** phân biệt bằng `productId`.
2. Thêm cùng sản phẩm thì **tăng số lượng**.
3. Số lượng phải là số nguyên dương; đặt số lượng về **0** có nghĩa là xóa dòng.
4. Giá đơn vị là số nguyên không âm (đơn vị tiền nhỏ nhất trong ví dụ).
5. **Không mutate** mảng hoặc item đã được công bố.
6. Tổng số lượng và tổng tiền là **giá trị dẫn xuất**, không phải state viết riêng.
7. Xóa ID không tồn tại là **no-op**, không tạo mảng mới ngoài ý định.

### 5.1. Model chỉ đọc

~~~ts
export interface Product {
  readonly id: string;
  readonly name: string;
  readonly unitPrice: number;
}

export interface CartLine {
  readonly productId: string;
  readonly name: string;
  readonly unitPrice: number;
  readonly quantity: number;
}
~~~

Cả hai model khai báo `readonly` giúp TypeScript ngăn code vô tình gán field từ các consumer có kiểu đúng. Quy tắc immutable update vẫn cần được tuân thủ trong runtime.

### 5.2. Triển khai CartStore

~~~ts
import {
  Injectable,
  computed,
  signal,
} from '@angular/core';

@Injectable()
export class CartStore {
  private readonly lineSource = signal<readonly CartLine[]>([]);

  // Public: chỉ đọc. Component không có .set/.update.
  readonly lines = this.lineSource.asReadonly();

  readonly itemCount = computed(() =>
    this.lines().reduce(
      (total, line) => total + line.quantity,
      0,
    ),
  );

  readonly totalPrice = computed(() =>
    this.lines().reduce(
      (total, line) =>
        total + line.unitPrice * line.quantity,
      0,
    ),
  );

  readonly isEmpty = computed(() =>
    this.lines().length === 0,
  );

  addProduct(product: Product): void {
    this.assertValidProduct(product);

    this.lineSource.update(current => {
      const exists = current.some(
        line => line.productId === product.id,
      );

      if (exists) {
        return current.map(line =>
          line.productId === product.id
            ? { ...line, quantity: line.quantity + 1 }
            : line,
        );
      }

      return [
        ...current,
        {
          productId: product.id,
          name: product.name,
          unitPrice: product.unitPrice,
          quantity: 1,
        },
      ];
    });
  }

  increase(productId: string): void {
    this.lineSource.update(current => {
      if (!current.some(line => line.productId === productId)) {
        return current;
      }

      return current.map(line =>
        line.productId === productId
          ? { ...line, quantity: line.quantity + 1 }
          : line,
      );
    });
  }

  decrease(productId: string): void {
    this.lineSource.update(current => {
      const found = current.find(
        line => line.productId === productId,
      );

      if (!found) return current;

      // Quy tắc: giảm từ 1 -> xóa dòng.
      if (found.quantity === 1) {
        return current.filter(
          line => line.productId !== productId,
        );
      }

      return current.map(line =>
        line.productId === productId
          ? { ...line, quantity: line.quantity - 1 }
          : line,
      );
    });
  }

  setQuantity(productId: string, quantity: number): void {
    if (!Number.isInteger(quantity) || quantity < 0) {
      throw new RangeError('Số lượng phải là số nguyên >= 0');
    }

    this.lineSource.update(current => {
      const found = current.find(
        line => line.productId === productId,
      );

      if (!found) return current;

      if (quantity === 0) {
        return current.filter(
          line => line.productId !== productId,
        );
      }

      if (found.quantity === quantity) {
        return current;
      }

      return current.map(line =>
        line.productId === productId
          ? { ...line, quantity }
          : line,
      );
    });
  }

  removeProduct(productId: string): void {
    this.lineSource.update(current => {
      const exists = current.some(
        line => line.productId === productId,
      );

      return exists
        ? current.filter(line => line.productId !== productId)
        : current;
    });
  }

  clear(): void {
    this.lineSource.update(current =>
      current.length === 0 ? current : [],
    );
  }

  private assertValidProduct(product: Product): void {
    if (
      product.id.trim() === '' ||
      product.name.trim() === '' ||
      !Number.isInteger(product.unitPrice) ||
      product.unitPrice < 0
    ) {
      throw new Error('Sản phẩm không hợp lệ');
    }
  }
}
~~~

### 5.3. Phân tích các thiết kế có chủ đích

**Một Signal có quyền ghi:** `lineSource` là nguồn sự thật của giỏ hàng. `itemCount`, `totalPrice` và `isEmpty` chỉ suy ra từ nguồn này.

**Không trùng ID:** `addProduct` kiểm tra trước khi thêm. Nếu ID đã tồn tại, chỉ tạo object mới cho dòng ấy và tăng số lượng. Không để component tự quyết định có cần gộp dòng hay không.

**Không sửa state cũ:** `map`, `filter` và cú pháp spread tạo mảng mới. Những dòng không thay đổi được giữ cùng tham chiếu: **structural sharing**.

**No-op rõ ràng:** xóa ID không tồn tại, tăng ID không có hoặc đặt lại đúng quantity cũ đều trả `current`. Khi dùng equality mặc định `Object.is`, trả cùng tham chiếu tránh invalidation không cần thiết.

**Tham số được kiểm tra ở biên:** số lượng không nguyên/âm hoặc giá không hợp lệ bị từ chối. Nếu ứng dụng tính giá cho tiền tệ thực tế, còn phải chọn quy tắc đơn vị tiền, làm tròn và chính sách giá từ server.

**Quyền sở hữu đơn giá:** ví dụ giả định giá từ `Product` đã được xác thực. Trong ứng dụng mua bán thật, **server phải kiểm tra giá và số lượng khi checkout**, không được tin giá do client gửi chỉ vì CartStore đã validate kiểu dữ liệu.

### 5.4. Vì sao `readonly lines` chưa làm dữ liệu an toàn tuyệt đối?

~~~ts
const firstLine = store.lines()[0];
~~~

Mã tiêu thụ có thể đang cầm một object runtime. `CartLine` có các thuộc tính `readonly` ở cấp TypeScript, nhưng JavaScript không có cơ chế tự động freeze từ khai báo type ấy. Để bảo vệ ranh giới giữa module không đáng tin hoặc thư viện mutable, có thể chuẩn hóa đầu vào, tạo clone cần thiết hoặc freeze snapshot; đây là một quyết định thiết kế dữ liệu riêng.

Trong dự án Angular thông thường, mô hình **private state + readonly types + immutable commands + test** là điểm khởi đầu rõ ràng và thực dụng.

## 6. Component chỉ phát ý định và đọc state

Với CartStore trên, component không cần `subscribe`, không gán tổng bằng tay và không truy cập `lineSource`.

~~~ts
import { CurrencyPipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';

@Component({
  selector: 'app-cart-panel',
  standalone: true,
  imports: [CurrencyPipe],
  providers: [CartStore],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h2>Giỏ hàng</h2>

    <button type="button" (click)="addExample()">
      Thêm sách Angular
    </button>
    <button type="button" (click)="store.clear()">
      Xóa giỏ hàng
    </button>

    <p>Số lượng: {{ store.itemCount() }}</p>
    <p>
      Tổng tiền:
      {{ store.totalPrice() | currency:'VND':'symbol':'1.0-0' }}
    </p>

    <ul>
      @for (line of store.lines(); track line.productId) {
        <li>
          {{ line.name }} × {{ line.quantity }}

          <button
            type="button"
            (click)="store.decrease(line.productId)"
          >
            Giảm
          </button>

          <button
            type="button"
            (click)="store.increase(line.productId)"
          >
            Tăng
          </button>

          <button
            type="button"
            (click)="store.removeProduct(line.productId)"
          >
            Xóa
          </button>
        </li>
      } @empty {
        <li>Giỏ hàng chưa có sản phẩm.</li>
      }
    </ul>
  `,
})
export class CartPanelComponent {
  readonly store = inject(CartStore);

  addExample(): void {
    this.store.addProduct({
      id: 'book-angular',
      name: 'Sách Angular',
      unitPrice: 120_000,
    });
  }
}
~~~

### 6.1. Điều gì xảy ra khi người dùng nhấn nút?

~~~mermaid
sequenceDiagram
  participant U as Người dùng
  participant C as CartPanel
  participant S as CartStore
  participant D as computed
  U->>C: Click "Thêm sách"
  C->>S: addProduct(product)
  S->>S: lineSource.update(current => next)
  D->>S: Đọc lines() khi cần tính lại
  S-->>C: lines(), itemCount(), totalPrice()
  C-->>U: UI phản ánh state mới
~~~

Component gọi `store.addProduct(...)` như một command. `CartStore` cập nhật state nguồn; Angular theo dõi các Signal đã được template đọc và cập nhật view `OnPush` theo cơ chế reactivity.

**Không cần để component tự gọi `markForCheck()` chỉ vì đọc Signal trong template.** Nếu dữ liệu đến từ API ngoài Angular hoặc bên ngoài cơ chế change detection, vấn đề tích hợp có thể khác, nhưng với flow Signal chuẩn ở đây, việc render được điều khiển bởi Signal.

### 6.2. Vì sao dùng `track line.productId`?

`@for` nên có định danh ổn định cho item. Khi service trả mảng mới theo immutable update, Angular có thể đối chiếu các dòng dựa trên ID thay vì hiểu rằng toàn bộ danh sách phải bị dựng lại. Giá trị ID phải là duy nhất theo hợp đồng state.

### 6.3. Đừng tạo service tùy tiện bằng `new` trong component

~~~ts
// Không ưu tiên khi đã thiết kế DI:
readonly store = new CartStore();
~~~

Cách `new` có thể phù hợp trong test logic đơn giản của class không có dependency. Nhưng trong ứng dụng Angular, **inject qua DI** cho phép thay provider, mock dependency và quản lý scope. Khi store sau này cần `HttpClient` hoặc `DestroyRef`, khởi tạo thủ công sẽ không cung cấp injection context thích hợp.

## 7. DI scope quyết định những component nào chia sẻ state

Một class có annotation `@Injectable()` chưa tự nói rõ **một hay nhiều instance** sẽ tồn tại. Việc provide service quyết định quyền sở hữu vòng đời.

| Vị trí provider | Instance/lifetime điển hình | Dùng khi |
| --- | --- | --- |
| `@Injectable({ providedIn: 'root' })` | Một instance trong root injector ứng dụng | State phiên/người dùng hoặc dữ liệu chung toàn app |
| `providers: [CartStore]` ở component cha | Một instance cho component cha và subtree tìm được provider ấy | State cục bộ của một feature instance |
| `providers: [CartStore]` ở mỗi component con | Mỗi con có instance riêng | Mỗi con cần state độc lập |
| Route/feature providers | Theo environment injector của route/feature | State dùng trong feature có lifecycle tương ứng |
| TestBed provider | Theo test injector | Cô lập và thay thế dependency trong test |

### 7.1. Chia sẻ state giữa hai component con

~~~ts
@Component({
  standalone: true,
  selector: 'app-cart-feature',
  providers: [CartStore],
  imports: [CartListComponent, CartSummaryComponent],
  template: `
    <app-cart-list />
    <app-cart-summary />
  `,
})
export class CartFeatureComponent {}
~~~

Nếu `CartListComponent` và `CartSummaryComponent` đều `inject(CartStore)` mà **không tự provide lại CartStore**, chúng có thể nhận **cùng instance của parent**. Một bên gọi command, bên kia đọc `totalPrice()` đã đổi.

Nếu mỗi child tự thêm `providers: [CartStore]`, mỗi child có một store mới; số lượng ở danh sách có thể khác tổng ở thanh tóm tắt. Đó là lỗi **scope**, không phải lỗi `computed`.

### 7.2. Root store không phù hợp cho mọi trạng thái

Dùng root provider cho state giỏ hàng toàn phiên là một quyết định có thể hợp lý. Nhưng dùng root provider cho “bộ lọc tạm của một modal đang mở” có thể khiến dữ liệu cũ còn sau khi đóng/mở modal; nếu service có subscription dài hạn, nó cũng có thể tồn tại lâu hơn UI.

Hãy xác định **scope ngắn nhất đáp ứng đúng nhu cầu chia sẻ**. Ranh giới DI còn ảnh hưởng tới **cleanup** của RxJS `toSignal`, `DestroyRef` hoặc resource do service tạo.

### 7.3. Thay đổi route có luôn destroy route provider?

Không nên suy rằng mỗi lần điều hướng đều hủy toàn bộ provider hay cache ngay lập tức. Vòng đời phụ thuộc cấu trúc route, cách dùng environment injector và chiến lược tái sử dụng route của ứng dụng. Với một feature cần dọn chính xác khi đóng phiên, hãy thiết kế owner/shutdown rõ ràng và **kiểm thử trên cấu hình router thực tế**.

## 8. Command API có kiểm tra invariant và kết quả lỗi

Một method tốt phải có chính sách với các tình huống **không hợp lệ**:

- Số lượng âm → ném lỗi, trả lỗi có kiểu, hoặc bỏ qua?
- ID không tồn tại → no-op, trả boolean, hay báo lỗi?
- Một action đang bận → xếp hàng, bỏ qua, hay hủy action cũ?
- Người dùng chưa có quyền → từ chối trước khi thay state hay phải xác nhận từ server?

Không có một câu trả lời đúng cho mọi domain. Điều quan trọng là **định nghĩa và kiểm thử nhất quán**.

### 8.1. No-op và validation nên được phân biệt

~~~ts
// Với CartStore mẫu:
store.removeProduct('unknown'); // No-op hợp lệ.

store.setQuantity('book-angular', -2);
// Không hợp lệ -> RangeError.
~~~

Một ID không tồn tại trong lệnh xóa có thể coi là hành động không cần làm, trong khi số lượng âm là lỗi nhập liệu. Trả trạng thái rõ ràng giúp component biết khi nào cần hiển thị lỗi.

### 8.2. Trả kết quả khi caller cần biết command có được chấp nhận

Một biến thể API:

~~~ts
type SelectResult =
  | { ok: true }
  | { ok: false; reason: 'not-found' | 'disabled' };

selectProduct(id: string): SelectResult {
  const item = this.products().find(x => x.id === id);

  if (!item) {
    return { ok: false, reason: 'not-found' };
  }

  if (item.disabled) {
    return { ok: false, reason: 'disabled' };
  }

  this.selectedIdSource.set(id);
  return { ok: true };
}
~~~

Đây là đoạn method minh họa trong một service đã có `products` và `selectedIdSource`. Khi caller cần phân biệt các lý do từ chối, trả **discriminated union** rõ hơn một boolean không có ngữ cảnh.

Nếu command cần đợi server, một kết quả `ok: true` chỉ được trả sau khi **xác định mức thành công nào được bảo đảm** (ví dụ request đã được server chấp nhận). Không nên đặt state “đã lưu” chỉ vì người dùng bấm nút.

### 8.3. Luật domain không được dựa vào template

~~~html
<!-- Điều kiện UI hữu ích, nhưng không phải validation domain -->
<button [disabled]="quantity < 1" (click)="store.save()">
  Lưu
</button>
~~~

Một lệnh vẫn có thể được gọi từ component khác, unit test, keyboard shortcut hoặc API service. **Button disabled là tín hiệu UX, không thay thế validation ở biên command**; các ràng buộc bảo mật/tiền tệ quan trọng vẫn phải được server kiểm tra.

## 9. State đồng bộ và event bất đồng bộ có vai trò khác nhau

Một giỏ hàng cục bộ có thể cập nhật bằng Signal thuần. Nhưng service tìm kiếm sản phẩm phải gửi HTTP và quản lý luồng request.

Không nên thiết kế nút refresh như sau:

~~~ts
// Không đáng tin để biểu diễn mỗi lần refresh:
refresh(): void {
  this.query.set(this.query());
}
~~~

Theo equality mặc định, `set` cùng giá trị không phải một thay đổi state có ý nghĩa. Hai lần nhấn Refresh vẫn là hai **event** và phải được xử lý theo hợp đồng công việc riêng.

Tạo một nguồn event và một nguồn state:

~~~ts
private readonly querySource = signal('');
private readonly refreshRequested = new Subject<string>();
~~~

- `querySource`: từ khóa hiện tại.
- `refreshRequested`: mỗi yêu cầu thực hiện search/reload cần được xử lý.
- Response HTTP được ánh xạ thành **view-model state** có kiểu.

Đừng phân phối một `Subject` public cho mọi component có thể gọi `next` tùy ý nếu service cần kiểm soát validation và concurrency. Giữ Subject private và công bố method `search()`/`refresh()`.

## 10. Ví dụ đầy đủ: ProductSearchStore điều phối HTTP bằng RxJS

Yêu cầu:

1. Component nhập từ khóa vào một **draft Signal**.
2. Chỉ nhấn Tìm mới tạo HTTP request.
3. Nhấn Tìm lại khi đang tải hủy đăng ký request cũ theo chính sách **latest-only**.
4. Nếu từ khóa quá ngắn, state trở về `idle` và công việc đang chạy bị hủy.
5. Có state `idle/loading/ready/empty/error`.
6. Nếu một HTTP lỗi, lần tìm tiếp theo vẫn hoạt động.
7. Nút Thử lại dùng **query đã gửi gần nhất**, không bất ngờ dùng draft vừa nhập nhưng chưa gửi.
8. Subscription và tài nguyên thuộc **service instance**, được dọn khi scope của service bị hủy.

### 10.1. Kiểu dữ liệu của state

~~~ts
interface SearchProduct {
  readonly id: string;
  readonly name: string;
}

type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'ready'; query: string; items: readonly SearchProduct[] }
  | { kind: 'empty'; query: string }
  | { kind: 'error'; query: string; message: string };
~~~

Việc phân biệt empty với error tránh lỗi “HTTP 500 nhưng màn hình hiển thị không có sản phẩm”. Kết quả `readonly SearchProduct[]` chỉ là quy ước kiểu, không tự deep-freeze runtime data.

### 10.2. Service: API đọc và command có ranh giới

~~~ts
import { HttpClient } from '@angular/common/http';
import {
  Injectable,
  computed,
  inject,
  signal,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  Subject,
  catchError,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

@Injectable()
export class ProductSearchStore {
  private readonly http = inject(HttpClient);

  // State đồng bộ, sở hữu bởi service.
  private readonly draftSource = signal('');
  private readonly submittedSource = signal('');

  readonly draft = this.draftSource.asReadonly();
  readonly submittedQuery = this.submittedSource.asReadonly();

  // Command event không được công bố để caller tự next().
  private readonly searchRequested = new Subject<string>();

  // Chỉ tạo một bridge và một subscription theo scope service.
  readonly state = toSignal(
    this.searchRequested.pipe(
      switchMap(query => {
        if (query.length < 2) {
          return of<SearchState>({ kind: 'idle' });
        }

        return this.http.get<SearchProduct[]>('/api/products', {
          params: { q: query },
        }).pipe(
          map((items): SearchState =>
            items.length === 0
              ? { kind: 'empty', query }
              : { kind: 'ready', query, items },
          ),
          catchError(() => of<SearchState>({
            kind: 'error',
            query,
            message: 'Không tải được sản phẩm. Hãy thử lại.',
          })),
          startWith({
            kind: 'loading' as const,
            query,
          }),
        );
      }),
    ),
    {
      initialValue: { kind: 'idle' } as SearchState,
    },
  );

  readonly isLoading = computed(
    () => this.state().kind === 'loading',
  );

  readonly resultCount = computed(() => {
    const current = this.state();

    return current.kind === 'ready'
      ? current.items.length
      : 0;
  });

  setDraft(query: string): void {
    this.draftSource.set(query);
  }

  submitSearch(): void {
    const query = this.draftSource().trim();

    this.submittedSource.set(query);
    this.searchRequested.next(query);
  }

  retryLastSearch(): void {
    const query = this.submittedSource();

    if (query.length >= 2) {
      this.searchRequested.next(query);
    }
  }

  clearSearch(): void {
    this.draftSource.set('');
    this.submittedSource.set('');
    this.searchRequested.next('');
  }
}
~~~

**Điểm cần thấy:** `toSignal` subscribe **ngay khi service instance được tạo** trong Angular injection context. Nó quản lý subscription theo `DestroyRef` của injector sở hữu service, không cần thêm `subscribe()` thủ công.

### 10.3. Luồng dữ liệu của một lượt tìm kiếm

~~~mermaid
flowchart TB
  A[Component input] --> B[setDraft]
  B --> C[draftSource Signal]
  D[Click Tìm] --> E[submitSearch]
  C --> E
  E --> F[submittedSource Signal]
  E --> G[searchRequested Subject]
  G --> H[switchMap theo query]
  H --> I[HttpClient GET]
  I --> J[map/catchError/startWith]
  J --> K[toSignal state]
  K --> L[isLoading/resultCount computed]
  K --> M[Angular template]
  L --> M
~~~

Ví dụ này chọn chính sách **“mỗi lần nhấn Tìm mới gửi request”**. Draft thay đổi không tự tạo request. Nếu người dùng bấm Tìm với query B trong lúc request A đang chạy, `switchMap` unsubscribe inner HTTP A và bắt đầu HTTP B.

### 10.4. Vì sao `catchError` nằm trong inner?

~~~ts
searchRequested.pipe(
  switchMap(query =>
    api.load(query).pipe(
      catchError(() => of({ kind: 'error' as const })),
    ),
  ),
);
~~~

Nếu một request lỗi, lỗi được chuyển thành **state error** cho lượt đó. Subscription ở outer `searchRequested` vẫn sống, nên người dùng có thể bấm Tìm lại.

Ngược lại, đặt `catchError` ngoài toàn pipeline và trả `of(errorVm)` có thể làm outer stream hoàn tất sau lỗi đầu. Khi đó command tiếp theo không còn được nhận; đây là lỗi chỉ lộ khi kiểm thử **lỗi → retry → thành công**.

### 10.5. Vì sao retry dùng submitted query?

Giả sử người dùng đã gửi `angular`, request lỗi, sau đó sửa ô nhập thành `rxjs` nhưng **chưa nhấn Tìm**. Nút Thử lại trong thông báo lỗi nên thử lại request `angular` đã thất bại, không âm thầm gửi `rxjs`.

Nếu sản phẩm muốn nút Retry dùng draft mới nhất, vẫn có thể làm khác; quan trọng là định nghĩa **hợp đồng** của lệnh, rồi kiểm thử.

### 10.6. Hủy request ở client không hoàn tác server

`switchMap` chỉ **unsubscribe** request cũ ở client. Với GET đọc dữ liệu, điều này thường đúng ý định. Với POST tạo đơn hàng hoặc thanh toán, server có thể đã xử lý dù component unsubscribe. **Không dùng cùng chính sách latest-only cho mọi command ghi**. Xem mục 12 về concurrency và idempotency.

## 11. Component tiêu thụ ProductSearchStore

Component không trực tiếp gọi `HttpClient`, không tự làm `subscribe` và không sửa `state`.

~~~ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';

@Component({
  selector: 'app-product-search',
  standalone: true,
  providers: [ProductSearchStore],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="query">Từ khóa</label>
    <input
      id="query"
      [value]="store.draft()"
      (input)="onInput($event)"
    />

    <button type="button" (click)="store.submitSearch()">
      Tìm
    </button>

    <button type="button" (click)="store.clearSearch()">
      Xóa tìm kiếm
    </button>

    @if (store.state(); as vm) {
      @switch (vm.kind) {
        @case ('idle') {
          <p>Nhập ít nhất hai ký tự rồi nhấn Tìm.</p>
        }
        @case ('loading') {
          <p role="status">Đang tìm "{{ vm.query }}"...</p>
        }
        @case ('ready') {
          <p>Có {{ vm.items.length }} sản phẩm.</p>
          <ul>
            @for (item of vm.items; track item.id) {
              <li>{{ item.name }}</li>
            }
          </ul>
        }
        @case ('empty') {
          <p>Không có sản phẩm phù hợp.</p>
        }
        @case ('error') {
          <p role="alert">{{ vm.message }}</p>
          <button
            type="button"
            (click)="store.retryLastSearch()"
          >
            Thử lại
          </button>
        }
      }
    }
  `,
})
export class ProductSearchComponent {
  readonly store = inject(ProductSearchStore);

  onInput(event: Event): void {
    const input = event.target as HTMLInputElement | null;

    if (input) {
      this.store.setDraft(input.value);
    }
  }
}
~~~

Giả định ứng dụng đã đăng ký `provideHttpClient()` và endpoint `GET /api/products?q=...` trả mảng sản phẩm. Store được provide ở **component scope**: mỗi instance màn hình có state và HTTP subscription riêng; destroy component thì service injector tương ứng cũng được dọn.

### 11.1. Một màn hình có hai component con thì sao?

Nếu ô tìm kiếm và danh sách kết quả nằm ở hai component con, đặt `providers: [ProductSearchStore]` tại component feature cha rồi để cả hai child inject cùng store. **Không provide lại store ở từng child** trừ khi chủ ý muốn mỗi child có state độc lập.

### 11.2. Trạng thái rỗng là gì?

`idle` nghĩa là chưa có query hợp lệ đã gửi; `empty` nghĩa là HTTP đã trả thành công một danh sách rỗng. Hai trạng thái này khác nhau, dù template có thể đều không có item để render.

### 11.3. Hai lần nhấn Tìm cùng query thì sao?

Hai command phát hai lần `searchRequested.next(query)`, nên `switchMap` có thể tạo request mới cho mỗi lần xử lý, kể cả query không đổi. Nếu policy sản phẩm là bỏ các lần nhấn trùng đang pending, có thể thay đổi command semantics hoặc dùng operator/disable button. **Không cố ép hai command thành một Signal set cùng giá trị.**

## 12. Concurrency phải gắn với loại command

Một service có thể sở hữu cả state đọc và thao tác ghi, nhưng chúng cần **chính sách bất đồng bộ khác nhau**.

| Tình huống | Chính sách thường phù hợp | Operator |
| --- | --- | --- |
| GET tìm kiếm, chỉ quan tâm kết quả mới nhất | Hủy request đọc lỗi thời | `switchMap` |
| Lưu từng lần chỉnh sửa đã được chấp nhận theo thứ tự | Xếp hàng | `concatMap` |
| Submit form, bỏ click mới khi đang xử lý | Khóa một công việc | `exhaustMap` |
| Tải nhiều tệp độc lập, được phép song song | Xử lý song song có giới hạn | `mergeMap(project, concurrency)` |

### 12.1. Sai lầm: dùng `switchMap` cho thanh toán

~~~ts
// Không chọn mặc định cho mỗi giao dịch phải được bảo toàn:
payClicks.pipe(
  switchMap(command => paymentApi.charge(command)),
);
~~~

Khi click mới đến, unsubscribe phía client có thể xảy ra nhưng **backend vẫn đã trừ tiền**. Tùy nghiệp vụ, cần chặn click khi đang xử lý, dùng idempotency key, mã giao dịch và xác nhận trạng thái từ server.

### 12.2. State loading thuộc lượt công việc nào?

Một lỗi khác:

~~~ts
requestA$.pipe(
  finalize(() => loading.set(false)),
);
~~~

Nếu A bị hủy vì B bắt đầu, `finalize` của A chạy và có thể tắt loading dù B vẫn đang chờ. Với `ProductSearchStore`, mỗi inner phát `loading(query)` rồi `ready/error(query)`; vì vậy state được **gắn với lượt request hiện hành**, tránh một cờ loading không rõ chủ sở hữu.

### 12.3. State sự kiện và state hiển thị không phải một

NgRx Action và `Subject` phù hợp với “đã yêu cầu lưu lần thứ N”. `Signal`, `computed` phù hợp với “tình trạng lưu hiện tại là loading/error/success”. Không nên dùng Signal làm nhật ký bắt buộc ghi nhận mọi event trùng giá trị, cũng không nên ép mỗi state change thành một side effect.

## 13. NgRx Store và service Signals: cùng nguyên tắc ownership

Khi ứng dụng lớn, có thể dùng **NgRx Store**, reducers, selectors và Effects thay cho một hoặc nhiều state service tự viết. Nhưng nguyên tắc vẫn tương tự:

| Trách nhiệm | Service Signals | NgRx |
| --- | --- | --- |
| State nguồn | `private signal(...)` | Store state |
| Cập nhật đồng bộ | Method dùng `set`/`update` | Action → reducer |
| Giá trị dẫn xuất | `computed` | Selector |
| Event nghiệp vụ | Command method/`Subject` | Action |
| Tác vụ HTTP | Service/RxJS pipeline | Effect/service |
| Quyền ghi từ component | Không sửa private state | Không mutate Store trực tiếp |
| Kiểm thử | Command → Signal/DOM | Action → reducer/selector/effect |

**Không cần NgRx cho mọi service.** Một store giỏ hàng cục bộ dùng Signals với API rõ có thể đủ. Khi domain có nhiều feature, cần audit action, quy tắc nhất quán ở phạm vi ứng dụng hoặc Effects phức tạp, NgRx giúp tổ chức và quan sát luồng dữ liệu theo quy ước.

### 13.1. Reducer cũng tránh mutation

~~~ts
import {
  createAction,
  createReducer,
  on,
  props,
} from '@ngrx/store';

interface CounterState {
  readonly count: number;
}

const increment = createAction(
  '[Counter] Increment',
  props<{ amount: number }>(),
);

const initialState: CounterState = { count: 0 };

const reducer = createReducer(
  initialState,
  on(increment, (state, { amount }) => ({
    ...state,
    count: state.count + amount,
  })),
);
~~~

Một reducer thuần trả state mới thay vì sửa object cũ. Đây là cùng nguyên tắc giúp `computed` và các consumer Signal/RxJS nhận thấy state thay đổi đúng cách.

### 13.2. Tránh duy trì hai nguồn sự thật không có lý do

Nếu NgRx Store đã sở hữu danh sách sản phẩm toàn ứng dụng, không nên tạo một service Signal giữ **bản sao có thể ghi độc lập** chỉ để template đọc; hai nơi có thể lệch nhau khi action hoặc HTTP cập nhật.

Nếu cần Signal cho template, hãy sử dụng khả năng selector/interop của phiên bản NgRx/Angular đang dùng hoặc một adapter **chỉ đọc** theo scope, thay vì nhân bản quyền sở hữu.

## 14. Kiểm thử CartStore: command, invariant và immutable update

Unit test state đồng bộ không cần browser hay HTTP. Mỗi test nên tạo **instance độc lập** để tránh phụ thuộc thứ tự.

### 14.1. Test chuỗi thêm, tăng, giảm, xóa

~~~ts
describe('CartStore', () => {
  const book: Product = {
    id: 'book-angular',
    name: 'Sách Angular',
    unitPrice: 120_000,
  };

  it('giữ đúng số lượng và tổng tiền qua nhiều lệnh', () => {
    const store = new CartStore();

    expect(store.itemCount()).toBe(0);
    expect(store.totalPrice()).toBe(0);
    expect(store.isEmpty()).toBe(true);

    store.addProduct(book);
    expect(store.itemCount()).toBe(1);
    expect(store.totalPrice()).toBe(120_000);

    store.addProduct(book);
    expect(store.lines().length).toBe(1);
    expect(store.itemCount()).toBe(2);
    expect(store.totalPrice()).toBe(240_000);

    store.decrease('book-angular');
    expect(store.itemCount()).toBe(1);
    expect(store.totalPrice()).toBe(120_000);

    store.decrease('book-angular');
    expect(store.isEmpty()).toBe(true);
    expect(store.totalPrice()).toBe(0);
  });
});
~~~

Bài test chứng minh sản phẩm trùng ID không tạo thêm một dòng và tổng là **dẫn xuất** từ state cuối mỗi lệnh.

### 14.2. Test không mutate snapshot cũ

~~~ts
it('tạo mảng và item mới cho dòng bị thay đổi', () => {
  const store = new CartStore();

  store.addProduct({
    id: 'A',
    name: 'A',
    unitPrice: 100,
  });

  store.addProduct({
    id: 'B',
    name: 'B',
    unitPrice: 50,
  });

  const before = store.lines();
  const beforeA = before[0];
  const beforeB = before[1];

  store.increase('A');

  const after = store.lines();

  expect(after).not.toBe(before);
  expect(after[0]).not.toBe(beforeA);
  expect(after[1]).toBe(beforeB);

  expect(beforeA.quantity).toBe(1);
  expect(after[0].quantity).toBe(2);
  expect(store.totalPrice()).toBe(250);
});
~~~

`beforeA.quantity` vẫn là 1 vì method không mutate object cũ. Dòng B giữ cùng tham chiếu vì không bị thay đổi.

### 14.3. Test no-op và validation

~~~ts
it('xóa ID không tồn tại là no-op', () => {
  const store = new CartStore();

  store.addProduct({
    id: 'A',
    name: 'A',
    unitPrice: 100,
  });

  const before = store.lines();

  store.removeProduct('missing');

  expect(store.lines()).toBe(before);
  expect(store.totalPrice()).toBe(100);
});

it('không chấp nhận số lượng âm', () => {
  const store = new CartStore();

  store.addProduct({
    id: 'A',
    name: 'A',
    unitPrice: 100,
  });

  expect(() => store.setQuantity('A', -1))
    .toThrowError(RangeError);

  expect(store.itemCount()).toBe(1);
});
~~~

Kiểm tra không chỉ exception mà cả **state không bị sửa sau lệnh lỗi**.

### 14.4. Test invariant qua nhiều chuỗi

~~~ts
function expectCartInvariant(store: CartStore): void {
  const lines = store.lines();

  expect(
    new Set(lines.map(line => line.productId)).size,
  ).toBe(lines.length);

  expect(
    lines.every(line =>
      Number.isInteger(line.quantity) &&
      line.quantity > 0,
    ),
  ).toBe(true);

  expect(store.itemCount()).toBe(
    lines.reduce((sum, line) => sum + line.quantity, 0),
  );

  expect(store.totalPrice()).toBe(
    lines.reduce(
      (sum, line) =>
        sum + line.unitPrice * line.quantity,
      0,
    ),
  );
}
~~~

Gọi helper sau mỗi lệnh trong chuỗi `add → increase → setQuantity → remove → clear`. Đây là cách bảo vệ quy tắc domain khi sau này có nhiều component gọi commands khác nhau.

## 15. Kiểm thử Angular DI scope và giao diện

### 15.1. Hai child phải dùng chung store của feature

Với một feature parent provide `CartStore` và hai component con inject từ parent, kiểm thử cần xác nhận **cùng instance**:

~~~ts
const listStore = listFixture.componentInstance.store;
const summaryStore = summaryFixture.componentInstance.store;

expect(listStore).toBe(summaryStore);
~~~

Đây là ý tưởng assertion; **hai fixture tạo độc lập không tự chia sẻ injector component cha**. Để test thật, hãy dựng **một host parent** chứa cả hai child, lấy child instances từ fixture đó (ví dụ qua `DebugElement.query`), rồi assert object identity. Nếu mỗi child tự provide store, test sẽ fail và giúp phát hiện lỗi scope.

### 15.2. Test DOM theo command

~~~ts
import { TestBed } from '@angular/core/testing';

it('cập nhật view khi command thay giỏ hàng', () => {
  TestBed.configureTestingModule({
    imports: [CartPanelComponent],
  });

  const fixture = TestBed.createComponent(CartPanelComponent);
  const component = fixture.componentInstance;

  fixture.detectChanges();

  expect(fixture.nativeElement.textContent)
    .toContain('Giỏ hàng chưa có sản phẩm.');

  component.addExample();
  fixture.detectChanges();

  expect(component.store.itemCount()).toBe(1);
  expect(fixture.nativeElement.textContent)
    .toContain('Sách Angular');

  component.store.clear();
  fixture.detectChanges();

  expect(component.store.isEmpty()).toBe(true);
  expect(fixture.nativeElement.textContent)
    .toContain('Giỏ hàng chưa có sản phẩm.');

  fixture.destroy();
});
~~~

Test này kiểm tra giao diện sau command, nhưng **không thay** unit test bất biến và identity. Không nên dùng số lần Angular chạy change detection làm hợp đồng nghiệp vụ; assert **kết quả hiển thị** tại những điểm quan sát đã định nghĩa.

## 16. Kiểm thử ProductSearchStore: HTTP cancellation và phục hồi lỗi

Với service dùng `HttpClient` và `toSignal`, dùng `HttpTestingController` để điều khiển response, hủy và lỗi.

### 16.1. Hai request chồng nhau: A bị hủy khi B đến

~~~ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

it('chỉ giữ kết quả GET mới nhất', () => {
  TestBed.configureTestingModule({
    providers: [
      ProductSearchStore,
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const store = TestBed.inject(ProductSearchStore);
  const http = TestBed.inject(HttpTestingController);

  store.setDraft('angular');
  store.submitSearch();

  const requestA = http.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('q') === 'angular',
  );

  expect(store.state().kind).toBe('loading');

  store.setDraft('rxjs');
  store.submitSearch();

  // A đang pending, B đã thay A:
  expect(requestA.cancelled).toBe(true);

  const requestB = http.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('q') === 'rxjs',
  );

  requestB.flush([
    { id: 'p1', name: 'RxJS căn bản' },
  ]);

  expect(store.state().kind).toBe('ready');
  expect(store.resultCount()).toBe(1);

  http.verify({ ignoreCancelled: true });
});
~~~

`requestA.cancelled` chứng minh Angular HTTP subscription bị hủy ở client. Nó **không chứng minh server đã bỏ request**; nếu đây là POST ghi dữ liệu, không thể dùng assertion ấy như bằng chứng chưa có side effect trên server.

### 16.2. Test lỗi → retry → thành công

~~~ts
it('lỗi một lần không làm mất khả năng retry', () => {
  TestBed.configureTestingModule({
    providers: [
      ProductSearchStore,
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const store = TestBed.inject(ProductSearchStore);
  const http = TestBed.inject(HttpTestingController);

  store.setDraft('angular');
  store.submitSearch();

  const first = http.expectOne(req =>
    req.params.get('q') === 'angular',
  );

  first.flush('Service unavailable', {
    status: 503,
    statusText: 'Service Unavailable',
  });

  expect(store.state().kind).toBe('error');

  // Người dùng sửa draft nhưng chưa gửi:
  store.setDraft('ngrx');

  store.retryLastSearch();

  const retry = http.expectOne(req =>
    req.params.get('q') === 'angular',
  );

  retry.flush([
    { id: 'p1', name: 'Angular' },
  ]);

  expect(store.state().kind).toBe('ready');
  expect(store.submittedQuery()).toBe('angular');

  http.verify();
});
~~~

Kịch bản này xác nhận retry **đúng query đã gửi** và `catchError` ở trong inner, nên luồng nhận command vẫn hoạt động sau lỗi.

### 16.3. Test scope destroy: active subscription được dọn

Với một service được provide ở component, `toSignal` mặc định quản lý subscription theo injection context của owner. Có thể test với nguồn Observable vô hạn có teardown đếm số subscriber: tạo component → active tăng; `fixture.destroy()` → active về 0.

Với HTTP pending, test component owner destroy cũng có thể assert `TestRequest.cancelled === true`. **Không** suy rằng chỉ vì một component unsubscribed thì một root service được dùng chung cũng bị destroy; test scope phải khớp nơi resource được provide.

## 17. Quy tắc vòng đời subscription trong service

Khi service chỉ dùng Signals đồng bộ và `computed`, không có HTTP subscription cần dọn. Khi service bắt đầu tạo Observable, callback, timer hoặc Angular `effect`, phải xác định **owner**.

| Nguồn trong service | Tạo resource lúc nào? | Dọn bằng gì? |
| --- | --- | --- |
| `private signal(...)` | Khi store instance khởi tạo | Theo vòng đời object; không có RxJS subscription |
| `computed(() => ...)` | Khi tạo Signal dẫn xuất, tính khi được đọc | Angular quản lý dependency |
| `toSignal(observable$)` | Subscribe ngay khi gọi | Mặc định theo `DestroyRef` của injection context |
| `AsyncPipe` trong template | Khi pipe hoạt động trong view | View/pipe destroy hoặc nguồn đổi |
| `subscribe()` thủ công | Khi code gọi | `takeUntilDestroyed` hoặc explicit unsubscribe |
| `toObservable(signal)` | Tạo Angular effect khi chuyển đổi | Effect theo injector tạo bridge; subscriber có lifecycle riêng |
| `setInterval` tạo thủ công | Khi gọi `setInterval` | `clearInterval` qua owner cleanup |
| SDK callback thủ công | Khi đăng ký callback | Dispose/off/unlisten đúng callback |
| HTTP GET qua `switchMap` | Khi event/params kích hoạt inner | Hủy inner cũ và hủy outer khi owner destroy |

### 17.1. Root service có thể sống lâu hơn màn hình

Một service `providedIn: 'root'` thường sống trong suốt vòng đời root injector. Nếu một màn hình khởi tạo công việc riêng nhưng chỉ dựa vào cleanup của root service, công việc có thể tồn tại lâu hơn UI.

Với state theo màn hình, nên provide service ở component/feature scope. Với state toàn ứng dụng, root có thể đúng, nhưng phải chủ động quản lý logout, kết nối chung và chính sách cache.

### 17.2. Không tạo nhiều subscription từ command đăng ký lặp

~~~ts
// Dễ sai nếu method này được gọi nhiều lần:
startListening(): void {
  this.events$.subscribe(event => {
    this.applyEvent(event);
  });
}
~~~

Mỗi lần gọi có thể tạo một subscription mới. Dù thêm `takeUntilDestroyed`, các subscription vẫn cùng tồn tại **cho tới lúc owner destroy** nếu không có cơ chế dừng phiên cũ. Tốt hơn là tạo một subscription/bridge theo lifecycle khi service khởi tạo hoặc xây API `start/stop` rõ ràng.

### 17.3. `takeUntilDestroyed` trong higher-order stream

~~~ts
this.events$.pipe(
  switchMap(event => this.api.load(event)),
  takeUntilDestroyed(this.destroyRef),
).subscribe(result => this.applyResult(result));
~~~

Đặt lifecycle **sau** `switchMap` giúp unsubscribe toàn chain, bao gồm inner đang hoạt động. Nếu đặt `takeUntilDestroyed` trước flattening operator, outer có thể complete trong khi inner dài hạn vẫn còn sống. Với `toSignal` auto-cleanup làm consumer cuối, thường không cần thêm một `takeUntilDestroyed` vào cùng chain chỉ để dọn lặp.

## 18. Những anti-pattern dễ gặp

| Anti-pattern | Vấn đề | Cách thay |
| --- | --- | --- |
| Public `signal(items)` từ service | Component nào cũng sửa được | Private WritableSignal, public `asReadonly` |
| Component gọi `store.items().push(...)` | Mutate object/array tại chỗ, không báo đúng dependency | Command dùng immutable `update` |
| Lưu `totalPrice` dưới dạng WritableSignal riêng | Dữ liệu dẫn xuất dễ lệch | `computed` từ lines |
| Component biết mọi luật gộp/xóa item | Duplicate domain logic | `addProduct`, `removeProduct` trong service |
| Method `getItems()` âm thầm gửi HTTP | Việc đọc tạo side effect | Field đọc ổn định + command `refresh` |
| `set(query())` để giả lập refresh | State không đổi nhưng event có xảy ra | Subject/action hoặc command refresh |
| `catchError` ngoài toàn search stream | Một lỗi làm mất khả năng retry | Catch trong inner request |
| Dùng `switchMap` cho mọi POST | Có thể bỏ command client nhưng server đã xử lý | Chọn policy + idempotency |
| Root store cho state của một modal | State tồn tại lâu hơn UI | Scope theo feature/modal |
| Provide store ở từng child đáng lẽ dùng chung | Các child đọc hai nguồn sự thật | Provide ở parent scope |
| `asReadonly` bị hiểu là deep immutable | Có thể mutate object bên trong | Readonly model và immutable commands |
| Dùng `effect` để copy state dẫn xuất | Nhiều nguồn có quyền ghi | `computed` |
| Tạo `toSignal` nhiều lần với HTTP cold | Duplicate subscription/request | Một bridge chung, đúng scope |
| Component báo thành công ngay khi click | Chưa có xác nhận server | State machine, chờ acknowledgement |
| Kiểm thử chỉ nhìn HTML cuối | Bỏ sót mutation, request trùng, leak | Unit state + HTTP + lifecycle tests |

## 19. Checklist thiết kế service sở hữu state

Trước khi coi một service là hoàn chỉnh, hãy trả lời:

1. **Ai sở hữu state?** Component, feature, route hay toàn ứng dụng?
2. **Trường nào thật sự có thể ghi?** Có thể giữ chúng private không?
3. **Component cần đọc gì?** Signal hiện tại, `computed`, view-model hay Observable?
4. **Command có tên theo ý định nghiệp vụ không?** Hay chỉ lộ setter cho mọi field?
5. **Mỗi command có invariant nào?** Đầu vào không hợp lệ xử lý ra sao?
6. **State có được cập nhật bất biến không?** Snapshot trước có bị mutate?
7. **No-op có được thiết kế chủ đích không?** Xóa ID không tồn tại, set cùng quantity?
8. **State suy diễn có bị lưu hai lần không?** Tổng tiền/số lượng nên dùng `computed`?
9. **Có cần xử lý mọi event trùng giá trị không?** Nếu có, dùng handler/Subject/action.
10. **Có HTTP không?** Source là cold hay hot, ai subscribe, lúc nào teardown?
11. **Concurrency đúng nghiệp vụ chưa?** GET latest-only khác POST command.
12. **Error/empty/loading được phân biệt không?** Có khả năng retry sau lỗi?
13. **DI scope có đúng không?** Component con phải chia sẻ hay độc lập?
14. **Service có tạo callback, timer hoặc subscription dài hạn không?** Có cleanup theo đúng owner?
15. **Có test cả logic domain lẫn HTTP/DOM không?** Đừng chỉ test một trạng thái cuối.
16. **Có cần server xác thực invariant không?** Đặc biệt giá, quyền truy cập và giao dịch.

### Bộ nguyên tắc thiết kế ngắn gọn

- **Đọc công khai, ghi có chủ sở hữu.**
- **Command nói lên ý định; service giữ luật chuyển trạng thái.**
- **Dẫn xuất bằng `computed`; không nhân bản nguồn sự thật.**
- **Immutable update để bảo vệ snapshot và dependency.**
- **DI scope và RxJS subscription là một phần của hợp đồng lifecycle.**
- **Event nghiệp vụ và state hiện tại không thể thay thế cho nhau.**
- **Kiểm thử theo chuỗi, invariant và teardown, không chỉ kết quả render cuối.**

## 20. Bài tập tự luyện

**Bài 1 — Đóng API ghi.** Cho service public `items = signal<Product[]>([])`. Hãy chuyển sang private WritableSignal và public Signal chỉ đọc. Viết method `addProduct` đảm bảo không có ID trùng.

**Bài 2 — Định nghĩa command.** Một component muốn tăng, giảm, xóa và reset số lượng sản phẩm. Viết bảng command với đầu vào, invariant và hành vi no-op/lỗi cho mỗi method.

**Bài 3 — Immutable update.** Một người viết `store.lines()[0].quantity++` rồi gọi `store.lines.set(store.lines())`. Vì sao có thể sai cả về quyền ghi lẫn equality và snapshot? Viết lại bằng `update` tạo array và item mới.

**Bài 4 — Giá trị dẫn xuất.** Một service lưu `items`, `totalCount` và `totalPrice` thành ba WritableSignal khác nhau. Hãy sửa để chỉ giữ `items` là nguồn viết, còn hai giá trị kia là `computed`. Viết test sau khi thêm hai item và xóa một item.

**Bài 5 — Scope DI.** Component cha chứa danh sách và phần tóm tắt giỏ hàng. Hai component con đều `inject(CartStore)`. Nơi nào nên provide service để dùng một giỏ? Nếu mỗi child tự provide, hành vi sai có thể là gì?

**Bài 6 — Tìm kiếm.** Một service có Signal `draft` nhưng chỉ được gọi HTTP khi nhấn Tìm. Hãy thiết kế một Subject event private, method `submitSearch()` và RxJS `switchMap` để hủy GET cũ, đồng thời cung cấp state loading/ready/empty/error.

**Bài 7 — Retry giữ đúng snapshot.** Người dùng đã gửi query A; request lỗi, rồi thay draft thành B nhưng chưa submit. Nút Retry cần tìm lại A. Cần lưu thêm state nào và đọc ở method nào? Viết test HTTP xác nhận request Retry mang A.

**Bài 8 — Lệnh ghi.** Nút “Xác nhận thanh toán” bị nhấn hai lần nhanh. Tại sao không dùng `switchMap` như GET search? Đề xuất policy ngăn gửi trùng hoặc xử lý theo idempotency key, và state UI tương ứng.

**Bài 9 — Kiểm thử bất biến.** Viết helper kiểm tra mọi line có quantity nguyên dương, ID không trùng, `itemCount` và `totalPrice` đúng. Gọi helper sau chuỗi `add → increase → setQuantity → remove → clear`.

**Bài 10 — Lifecycle.** Một root service tạo `interval(1000)` khi màn hình mở. Rời màn hình rồi vào lại thấy timer chạy hai lần. Nêu lỗi ownership và đề xuất service scope/component cleanup thích hợp.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Giữ `private readonly itemsSource = signal<readonly Product[]>([])`, công bố `readonly items = itemsSource.asReadonly()`. `addProduct` kiểm tra ID bằng `some` trước khi nối phần tử mới hoặc cập nhật phần tử hiện có theo luật domain.
2. Ví dụ: `increase(id)` và `decrease(id)` dựa state hiện tại; `setQuantity(id,n)` kiểm tra số nguyên không âm, n=0 có thể xóa; `removeProduct(id)` no-op nếu không tìm thấy; `clear()` đưa về mảng rỗng.
3. Bên ngoài không được gọi `set` trên API readonly; mutation object không làm mảng đổi identity và còn sửa snapshot cũ. Trong service: `itemsSource.update(items => items.map(item => item.id === target ? {...item, quantity:item.quantity+1} : item))`.
4. `totalCount = computed(() => items().reduce(...))`, `totalPrice = computed(() => items().reduce(...))`. Assert sau mỗi command thay vì chỉ state cuối.
5. Provide một `CartStore` ở parent feature, child chỉ inject. Provide riêng ở từng child tạo hai instance, summary có thể không phản ánh danh sách.
6. Dùng private `Subject<string>` nhận query snapshot khi submit; `switchMap` tạo HTTP inner, `catchError` trong inner; dùng `toSignal` hoặc Observable/view-model ổn định để đọc.
7. Giữ `submittedQuery` độc lập với `draft`. `retryLastSearch` đọc submitted query, không đọc draft. Test lỗi A → sửa draft B → retry → request q=A.
8. Cancel ở client không bảo đảm server chưa xử lý. Có thể dùng `exhaustMap` để bỏ click khi bận, disable button và mã idempotency phía server; không đánh dấu success trước response hợp lệ.
9. Tính oracle độc lập từ `lines()`: tổng quantity, tổng price và số ID duy nhất; chạy sau từng action, đồng thời kiểm tra snapshot trước không bị mutate.
10. Root service sống lâu hơn một màn hình; nếu mỗi lần mở lại thêm subscription thì chúng tích lũy. Dùng owner component/feature, `takeUntilDestroyed`, `toSignal` auto-cleanup hoặc một connection root chỉ đăng ký một lần có policy start/stop rõ.

</details>

## Ghi nhớ

Một service sở hữu state tốt **không chỉ che một field bằng từ khóa `private`**. Nó phải có **hợp đồng đọc và lệnh cập nhật** cho phép mọi consumer dùng chung một cách nhất quán.

- **WritableSignal được giữ private**, bên ngoài đọc qua `asReadonly` hoặc `computed`.
- **Command có tên theo nghiệp vụ** và là nơi duy trì validation, invariant, cập nhật bất biến và hành vi no-op.
- **Một nguồn sự thật:** tổng số lượng, tổng tiền và điều kiện UI nên là derived state, không bị lưu thành nhiều WritableSignal độc lập.
- **Event khác state:** hai lần nhấn Refresh cùng query vẫn là hai yêu cầu, nên dùng event stream/command rõ ràng khi cần xử lý mọi lần.
- **HTTP cần lifecycle và concurrency:** `switchMap` cho GET latest-only, chính sách khác cho command ghi; catch lỗi từng inner để có thể retry.
- **DI scope quyết định owner:** root, route, component hay feature; việc destroy một consumer không mặc nhiên destroy service ở scope khác.
- **Kiểm thử cả trước và sau:** giá trị dẫn xuất, object identity, invariant, HTTP cancellation, lỗi/khôi phục và chia sẻ đúng store instance.

Khi component **chỉ đọc state và gửi ý định**, còn service **sở hữu dữ liệu và luật thay đổi**, ứng dụng Angular có thể kết hợp Signals, RxJS và NgRx mà vẫn giữ các chuyển trạng thái dễ dự đoán, dễ bảo trì và dễ kiểm thử.
