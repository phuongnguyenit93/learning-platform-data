# Tránh mutate đối tượng được nhiều subscriber dùng chung

Trong Angular, cùng một giá trị RxJS có thể đi tới nhiều nơi: danh sách sản phẩm, bộ đếm, bộ lọc, thông báo hoặc một màn hình khác. Nếu các consumer nhận **cùng tham chiếu tới object** và một consumer sửa object đó tại chỗ (*mutation*), những consumer còn lại có thể nhìn thấy dữ liệu đã thay đổi dù nguồn chưa phát giá trị mới. Kết quả là trạng thái khó dự đoán, `distinctUntilChanged` bỏ sót cập nhật, UI không đồng bộ và bài kiểm thử phụ thuộc vào thứ tự đăng ký.

Bài thuộc chương **Biến đổi và lọc** của module **ANGULAR_REACTIVE_PROGRAMMING**, nơi tổ chức trạng thái và luồng sự kiện Angular bằng Signals, RxJS và NgRx. Từ bài toán dữ liệu đồng bộ dùng chung, ta xây quy tắc biến đổi bất biến để xử lý cả kết quả API bất đồng bộ, kiểm soát subscription, hủy yêu cầu lỗi thời và kiểm thử các lần chuyển trạng thái.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao multicast và replay có thể khiến nhiều subscriber cùng giữ một tham chiếu object.
2. Phân biệt thay đổi **giá trị object** với phát một **emission mới** từ Observable.
3. Nhận diện các phương thức gây mutation như `push`, `sort`, `splice`, gán thuộc tính lồng nhau và `Map.set`.
4. Dùng `map`, `filter`, `scan` và các thao tác sao chép để tạo state hoặc view model mới mà không sửa input.
5. Biết giới hạn của `readonly`, `Readonly<T>`, spread syntax, `Object.freeze` và việc sao chép sâu.
6. Thiết kế producer, Angular Signals và NgRx reducer có quyền ghi rõ ràng, còn consumer chỉ đọc dữ liệu.
7. Viết kiểm thử chứng minh trạng thái đầu vào không đổi, tham chiếu được thay đúng cấp và các consumer cùng nhận state nhất quán.

## 2. Cùng một object, nhiều nơi đọc

Xét một nguồn phát danh sách sản phẩm:

```ts
import { BehaviorSubject } from 'rxjs';

type Product = {
  id: string;
  name: string;
  stock: number;
};

const source = new BehaviorSubject<Product[]>([
  { id: 'p1', name: 'Bàn phím', stock: 5 },
]);

const products$ = source.asObservable();

const first = products$.subscribe(products => {
  // Consumer thứ nhất tự ý chỉnh giá trị được chia sẻ:
  products[0].stock = 0;
});

const second = products$.subscribe(products => {
  console.log(products[0].stock); // 0, không còn là 5.
});

console.log(source.value[0].stock); // 0
first.unsubscribe();
second.unsubscribe();
```

`BehaviorSubject` giữ giá trị hiện tại và gửi cùng tham chiếu object cho subscriber. Người nghe đầu tiên sửa phần tử; người nghe thứ hai và `source.value` đều nhìn thấy thay đổi vì dùng cùng object trong bộ nhớ. **Không có lệnh `source.next(...)` mới nào để báo rằng state đã thay đổi**.

Điều này tạo hai loại lỗi:

- **State bị sửa ngầm:** các consumer khác nhận dữ liệu không còn giống snapshot mà producer đã phát.
- **Không có emission thông báo:** operator lọc theo thay đổi và Angular UI có thể không tính toán lại đúng lúc; một lần render tình cờ về sau mới cho thấy dữ liệu đã bị sửa.

Nếu đảo thứ tự đăng ký hai consumer, log có thể thành `5`. Đó là một dấu hiệu nguy hiểm: **thứ tự thực thi subscriber quyết định dữ liệu mà người khác quan sát được**.

### 2.1. Khi nào các tham chiếu được dùng chung?

| Nguồn hoặc thao tác | Cách dữ liệu đến subscriber | Rủi ro khi mutate |
| --- | --- | --- |
| `Subject<T>` | Một lần `next(object)` gửi cùng tham chiếu cho các subscriber đang hoạt động. | Subscriber trước có thể sửa object mà subscriber sau nhận. |
| `BehaviorSubject<T>` | Ngoài emission mới còn giữ tham chiếu giá trị gần nhất. | Subscriber đến sau nhận lại giá trị có thể đã bị consumer khác sửa. |
| `ReplaySubject<T>(1)` | Giữ và phát lại emission gần nhất. | Cache phát lại cùng object đã bị sửa tại chỗ. |
| `share()` | Các subscriber đồng thời dùng chung một subscription upstream. | Cùng emission upstream có thể được chia sẻ theo tham chiếu. |
| `shareReplay({ bufferSize: 1, refCount: true })` | Chia sẻ upstream và replay object đã cache. | Object bị mutate có thể ảnh hưởng cả subscriber đến sau. |
| `HttpClient.get<T>()` được subscribe độc lập | Observable HTTP thông thường tạo request riêng cho từng subscription. | Không mặc định chung object giữa hai request độc lập, nhưng object của **mỗi** emission vẫn mutable nếu type cho phép. |
| NgRx selector / Signal lưu object | Các consumer đọc state hoặc giá trị derived được lưu. | Mutation ngoài cơ chế cập nhật phá vỡ quy tắc dựa trên tham chiếu. |

Điểm cốt lõi là **tham chiếu tới object**, không phải tên `Subject` hay `shareReplay`. Ngay cả một luồng chỉ có một subscriber cũng nên tuân thủ bất biến nếu dữ liệu còn được lưu trong cache, Store hoặc truyền cho bên khác.

### 2.2. Dòng dữ liệu dễ bị sai

```mermaid
flowchart TD
    A[Producer tạo object] --> B[Subject hoặc shareReplay]
    B --> C[Subscriber A]
    B --> D[Subscriber B]
    B --> E[Cache / subscriber đến sau]
    C --> F[Mutate object tại chỗ]
    F -. cùng tham chiếu .-> D
    F -. cùng tham chiếu .-> E
    G[Không có next mới] -.-> H[UI / distinctUntilChanged không nhận thông báo]
```

Đừng nhầm **Observable chỉ đọc** với **payload bất biến**. `asObservable()` ẩn `next`/`complete` khỏi consumer nhưng vẫn phát object gốc. Nếu payload là mảng hoặc object mutable, consumer vẫn có thể đổi nó khi code không có ràng buộc bổ sung.

## 3. Ba nguyên tắc biến đổi an toàn

Khi biến đổi dữ liệu dùng chung, áp dụng đồng thời ba nguyên tắc:

1. **Không sửa input:** callback của `map`, `filter`, `scan` hay `tap` không được vô tình biến đổi giá trị nhận từ upstream.
2. **Tạo tham chiếu mới tại những cấp thực sự đổi:** đổi phần tử trong mảng thì tạo mảng mới và object phần tử mới; đổi thuộc tính lồng nhau thì tạo mới các object trên đường dẫn tới thuộc tính đó.
3. **Giữ một chủ sở hữu quyền cập nhật:** producer/service/Store quyết định state mới; consumer nhận view model chỉ đọc và yêu cầu thay đổi qua action hoặc phương thức nghiệp vụ.

Ví dụ sửa tồn kho theo sản phẩm:

```ts
type Product = Readonly<{
  id: string;
  name: string;
  stock: number;
}>;

function changeStock(
  products: readonly Product[],
  id: string,
  newStock: number,
): readonly Product[] {
  if (!Number.isInteger(newStock) || newStock < 0) {
    return products;
  }

  if (!products.some(p => p.id === id && p.stock !== newStock)) {
    return products;
  }

  return products.map(product =>
    product.id === id
      ? { ...product, stock: newStock }
      : product,
  );
}

const original: readonly Product[] = [
  { id: 'p1', name: 'Bàn phím', stock: 5 },
  { id: 'p2', name: 'Chuột', stock: 8 },
];

const updated = changeStock(original, 'p1', 2);

console.log(original[0].stock); // 5
console.log(updated[0].stock);  // 2
console.log(updated === original);       // false
console.log(updated[0] === original[0]); // false
console.log(updated[1] === original[1]); // true: phần tử không đổi được chia sẻ an toàn.
```

Hàm này trả cùng tham chiếu nếu không có thay đổi hợp lệ; nếu có thay đổi, nó tạo một mảng và một object mới cho phần tử cần sửa. **Structural sharing** nghĩa là giữ lại các nhánh không thay đổi, với điều kiện những nhánh đó được coi là bất biến. Không cần sao chép toàn bộ cây dữ liệu sau mỗi cập nhật.

## 4. Phân biệt phép biến đổi và phép sửa tại chỗ

JavaScript có nhiều phương thức trông giống nhau nhưng khác nhau về mutation:

| Mục đích | Dễ sửa dữ liệu đầu vào | Cách an toàn khi input được chia sẻ |
| --- | --- | --- |
| Thêm phần tử vào array | `items.push(newItem)` | `[...items, newItem]` |
| Xóa một phần tử | `items.splice(index, 1)` | `items.filter(item => item.id !== id)` |
| Đổi một phần tử | `items[index] = changed` | `items.map(item => item.id === id ? changed : item)` |
| Sắp xếp | `items.sort(compare)` | `[...items].sort(compare)` hoặc `toSorted` khi runtime hỗ trợ. |
| Đảo thứ tự | `items.reverse()` | `[...items].reverse()` hoặc `toReversed` khi runtime hỗ trợ. |
| Sửa field object | `product.stock = 0` | `{ ...product, stock: 0 }` |
| Đổi `Map` | `map.set(key, value)` | `new Map(map).set(key, value)` |
| Đổi `Set` | `set.add(value)` | `new Set([...set, value])` |

Với đối tượng `Date`, gọi `setDate`/`setHours` cũng mutate object hiện có. Nếu date nằm trong state dùng chung, tạo một `Date` mới trước khi thay đổi hoặc dùng kiểu biểu diễn bất biến như timestamp/string được chuẩn hóa.

### 4.1. `map` là biến đổi một emission, không cho phép tự ý sửa emission

Sai:

```ts
const view$ = products$.pipe(
  map(products => {
    products.sort((a, b) => a.name.localeCompare(b.name));
    return products;
  }),
);
```

`sort` thay đổi **mảng đầu vào**. Nếu mảng đó đang nằm trong `BehaviorSubject` hoặc cache của `shareReplay`, mọi consumer khác có thể thấy thứ tự bị đổi mà producer chưa phát emission mới.

Đúng:

```ts
const view$ = products$.pipe(
  map(products => [...products].sort((a, b) =>
    a.name.localeCompare(b.name),
  )),
);
```

Mảng kết quả là mảng mới, còn từng `Product` được giữ nguyên vì code chỉ đọc `name`. Nếu cần thêm thuộc tính hiển thị, tạo object view model mới:

```ts
interface ProductView {
  readonly id: string;
  readonly label: string;
  readonly inStock: boolean;
}

const view$ = products$.pipe(
  map(products => products.map((p): ProductView => ({
    id: p.id,
    label: p.name.trim(),
    inStock: p.stock > 0,
  }))),
);
```

Với `filter` có **hai nghĩa** cần phân biệt:

- `products.filter(predicate)` của JavaScript trả **mảng mới** chứa các tham chiếu phần tử được chọn. Nó không sửa mảng, nhưng cũng **không clone các phần tử**.
- Operator RxJS `filter(predicate)` bỏ qua **cả một emission** nếu không đạt điều kiện. Nó không tạo ra bản sao object cho emission được giữ lại.

```ts
import { filter, map } from 'rxjs';

// Giữ các emissions có ít nhất một sản phẩm còn hàng:
const onlyNonEmptyEmissions$ = products$.pipe(
  filter(products => products.some(product => product.stock > 0)),
);

// Phát mọi lần cập nhật nhưng danh sách con chỉ gồm hàng còn bán:
const availableProducts$ = products$.pipe(
  map(products => products.filter(product => product.stock > 0)),
);
```

Hai luồng này khác nhau khi không có sản phẩm nào còn hàng. Luồng đầu có thể **không phát** gì; luồng thứ hai phát mảng rỗng để UI hiển thị trạng thái “không có sản phẩm”. Đừng dùng `filter` của RxJS để vô tình giấu đi một state rỗng hợp lệ.

### 4.2. `tap` chỉ quan sát, không âm thầm biến đổi

Sai:

```ts
const normalized$ = products$.pipe(
  tap(products => {
    products.forEach(product => {
      product.stock = Math.max(0, product.stock);
    });
  }),
);
```

`tap` nhận chính giá trị upstream; phép gán `product.stock` có thể sửa dữ liệu của mọi subscriber khác. `tap` thích hợp cho log, đo đạc hoặc side effect được quản lý rõ ràng, không phải nơi bí mật cập nhật state.

Đúng:

```ts
const normalized$ = products$.pipe(
  map(products => products.map(product => ({
    ...product,
    stock: Math.max(0, product.stock),
  }))),
);
```

Nếu nghiệp vụ yêu cầu dữ liệu gốc không được có tồn kho âm, producer nên chuẩn hóa dữ liệu **tại ranh giới nhận dữ liệu** trước khi đưa vào state dùng chung; projection của một consumer không thể thay thế kiểm tra invariant của producer.

## 5. Object lồng nhau: spread chỉ sao chép một cấp

`Readonly<T>` của TypeScript và `{ ...object }` đều dễ bị hiểu quá mức. Với một object lồng nhau, spread chỉ sao chép object ở cấp đang spread:

```ts
type Address = Readonly<{ city: string; country: string }>;
type Customer = Readonly<{ name: string; address: Address }>;

const customer: Customer = {
  name: 'Lan',
  address: { city: 'Hà Nội', country: 'VN' },
};

const copied = { ...customer };

console.log(copied !== customer);                 // true
console.log(copied.address === customer.address); // true
```

Dù `copied` là object mới, `copied.address` vẫn cùng tham chiếu với `customer.address`. Nếu một consumer hoặc thư viện dùng kiểu mutable và sửa `copied.address.city`, dữ liệu gốc cũng bị thay đổi.

Để cập nhật cấp lồng nhau, sao chép **mọi cấp trên đường dẫn thay đổi**:

```ts
function changeCustomerCity(
  customer: Customer,
  city: string,
): Customer {
  if (customer.address.city === city) return customer;

  return {
    ...customer,
    address: {
      ...customer.address,
      city,
    },
  };
}

const moved = changeCustomerCity(customer, 'Đà Nẵng');

console.log(customer.address.city); // 'Hà Nội'
console.log(moved.address.city);    // 'Đà Nẵng'
console.log(moved.address === customer.address); // false
```

Tương tự, nếu state là một mảng đơn hàng và cần đổi địa chỉ của một đơn, ta sao chép mảng, đơn, customer và address, nhưng có thể giữ nguyên các đơn không đổi.

### 5.1. `readonly` ở compile time, `Object.freeze` ở runtime

`readonly Task[]`, `Readonly<T>` và `as const` giúp TypeScript phát hiện nhiều phép gán sai. Nhưng:

- Chúng không đóng băng đối tượng JavaScript ở runtime.
- `Readonly<T>` thông thường là **shallow**: thuộc tính object lồng bên trong có thể vẫn mutable nếu kiểu của nó không được đánh dấu readonly.
- `Object.freeze(object)` là ràng buộc runtime **một cấp**, không tự đóng băng mọi object lồng bên trong.
- `structuredClone(value)` có thể sao chép nhiều cấu trúc dữ liệu nhưng không thay thế thiết kế cập nhật bất biến; nó có giới hạn với một số loại object, có thể tốn chi phí và không phải giải pháp mặc định cho mọi emission.

Ở ranh giới nhận dữ liệu từ một thư viện có khả năng mutate, cân nhắc sao chép có chọn lọc, chuẩn hóa DTO hoặc sử dụng cấu trúc bất biến. Sau khi tạo snapshot, đừng trả lại tham chiếu mutable để code ngoài chỉnh sửa trực tiếp.

## 6. Dùng Subject private và giao diện đọc công khai

Một facade Angular có thể sở hữu trạng thái danh sách đơn và phát snapshot mới từ các phương thức nghiệp vụ. Cách này kết hợp **quyền ghi tập trung** với **payload bất biến**.

```ts
import { Injectable } from '@angular/core';
import {
  BehaviorSubject,
  Observable,
  distinctUntilChanged,
  map,
} from 'rxjs';

export type OrderStatus = 'pending' | 'paid';
export type Order = Readonly<{
  id: string;
  total: number;
  status: OrderStatus;
}>;

@Injectable({ providedIn: 'root' })
export class OrdersFacade {
  private readonly ordersSubject =
    new BehaviorSubject<readonly Order[]>([]);

  readonly orders$: Observable<readonly Order[]> =
    this.ordersSubject.asObservable();

  readonly paidTotal$: Observable<number> = this.orders$.pipe(
    map(orders => orders
      .filter(order => order.status === 'paid')
      .reduce((total, order) => total + order.total, 0)),
    distinctUntilChanged(),
  );

  addOrder(input: Order): void {
    const current = this.ordersSubject.value;
    if (!input.id || !Number.isFinite(input.total) || input.total < 0) {
      return;
    }
    if (current.some(order => order.id === input.id)) {
      return;
    }

    // Tạo snapshot thay vì lưu tham chiếu tới object do caller sở hữu.
    const added: Order = {
      id: input.id,
      total: input.total,
      status: input.status,
    };
    this.ordersSubject.next([...current, added]);
  }

  markPaid(id: string): void {
    const current = this.ordersSubject.value;
    if (!current.some(order =>
      order.id === id && order.status !== 'paid'
    )) {
      return;
    }

    this.ordersSubject.next(current.map(order =>
      order.id === id
        ? { ...order, status: 'paid' as const }
        : order,
    ));
  }
}
```

Các điểm cần chú ý:

1. `ordersSubject` là private, nên component không được gọi `next(...)` tùy ý; `orders$` chỉ là `Observable` đọc.
2. `addOrder` nhận input từ caller nhưng **chép các trường dữ liệu** vào object mới. Với model có cấu trúc lồng nhau, cần sao chép cả các cấp có thể bị bên ngoài mutate.
3. `markPaid` không sửa object đơn hàng gốc. Khi state thực sự đổi, nó phát một mảng mới chứa object mới cho đơn được đánh dấu.
4. Nếu không có đơn tương ứng hoặc đơn đã `paid`, method không tạo emission thừa.
5. `paidTotal$` dẫn xuất từ `orders$`, tránh duy trì một `BehaviorSubject` thứ hai cho bộ đếm/tổng tiền vốn có thể tính từ state hiện tại.

Đơn vị của `total` trong ví dụ là một giá trị số đã chuẩn hóa; ứng dụng thanh toán thực tế cần quy tắc đơn vị tiền, độ chính xác và kiểm tra đầu vào phù hợp. Tránh dùng `number` với phép cộng dấu phẩy động như một chiến lược kế toán tiền tệ chung.

### Consumer chỉ đọc; mọi cập nhật qua facade

```ts
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';

@Component({
  selector: 'app-orders',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    @if (facade.orders$ | async; as orders) {
      @for (order of orders; track order.id) {
        <p>
          {{ order.id }} – {{ order.status }}
          <button (click)="facade.markPaid(order.id)">Đánh dấu đã trả</button>
        </p>
      }
    }
    <p>Tổng giá trị đã trả: {{ facade.paidTotal$ | async }}</p>
  `,
})
export class OrdersComponent {
  readonly facade = inject(OrdersFacade);
}
```

Hai `AsyncPipe` ở template là hai subscription cho **hai Observable** từ cùng `BehaviorSubject`. Chúng không gây hai HTTP request vì ở đây nguồn là một state Subject do facade sở hữu. Khi view bị hủy, `AsyncPipe` tự unsubscribe; việc một consumer rời đi không kết thúc nguồn của consumer khác.

Nếu dữ liệu ban đầu đến từ HTTP, hãy để service/Effect nhận kết quả, chuẩn hóa thành snapshot mới và cập nhật state một lần theo quyền sở hữu của producer. Đừng cho component vừa mutate object nhận từ HTTP vừa phát lại chúng vào một Subject dùng chung.

## 7. `scan` và reducer: trả trạng thái mới cho mỗi action

`scan` có thể duy trì state tích lũy từ một luồng action. Vì accumulator được dùng làm input cho lần chạy tiếp theo, **mutate accumulator** có thể làm thay đổi cả state đã phát ở những lần trước.

Ví dụ sai:

```ts
const cart$ = actions$.pipe(
  scan((items: CartLine[], action: AddAction) => {
    items.push({ sku: action.sku, quantity: 1 });
    return items;
  }, []),
);
```

`items.push` sửa cùng mảng ở mọi action. Một subscriber giữ snapshot trước đó có thể thấy nó tự thay đổi sau action mới, trong khi `distinctUntilChanged` mặc định vẫn nhận cùng tham chiếu.

Dạng đúng dùng reducer thuần:

```ts
import { Subject, scan, shareReplay, startWith } from 'rxjs';

type CartLine = Readonly<{ sku: string; quantity: number }>;
type CartState = Readonly<{ lines: readonly CartLine[] }>;
type CartAction =
  | { type: 'add'; sku: string }
  | { type: 'remove'; sku: string };

const cartActions$ = new Subject<CartAction>();
const initialCart: CartState = { lines: [] };

function reduceCart(state: CartState, action: CartAction): CartState {
  if (action.type === 'remove') {
    if (!state.lines.some(line => line.sku === action.sku)) {
      return state;
    }

    return {
      ...state,
      lines: state.lines.filter(line => line.sku !== action.sku),
    };
  }

  const existing = state.lines.find(line => line.sku === action.sku);
  if (!existing) {
    return {
      ...state,
      lines: [...state.lines, { sku: action.sku, quantity: 1 }],
    };
  }

  return {
    ...state,
    lines: state.lines.map(line => line.sku === action.sku
      ? { ...line, quantity: line.quantity + 1 }
      : line),
  };
}

const cart$ = cartActions$.pipe(
  scan(reduceCart, initialCart),
  startWith(initialCart),
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

Mỗi action tạo state mới khi có thay đổi; các nhánh không đổi được chia sẻ an toàn. `shareReplay` giúp nhiều subscriber đồng thời dùng một nguồn tính toán và nhận state gần nhất. Khi subscriber cuối cùng rời đi, `refCount: true` có thể hủy subscription upstream; nếu toàn bộ subscriber cùng rời đi, state do `scan` giữ trong pipeline này có thể không được duy trì như một Store độc lập. **Nếu giỏ hàng phải tồn tại xuyên qua việc đóng/mở view, hãy đặt chủ sở hữu state ở service hoặc NgRx Store có vòng đời thích hợp**, thay vì giả định một luồng `refCount` là kho dữ liệu bền vững.

Với `scan`, việc không mutate còn bảo vệ lịch sử state trong log, devtools, test và các subscriber đang xử lý chậm.

## 8. `distinctUntilChanged` và phát hiện thay đổi bằng tham chiếu

Mặc định `distinctUntilChanged()` so sánh hai emission kề nhau bằng `===`. Điều này hữu ích khi producer giữ nguyên tham chiếu đối với state không đổi và phát **tham chiếu mới** khi state thay đổi. Nó gây sai khi producer mutate object tại chỗ rồi phát lại cùng object.

```ts
import { BehaviorSubject, distinctUntilChanged } from 'rxjs';

const state = { count: 0 };
const subject = new BehaviorSubject(state);

const values: number[] = [];
const subscription = subject.pipe(
  distinctUntilChanged(),
).subscribe(value => values.push(value.count));

state.count = 1;
subject.next(state); // Cùng tham chiếu với giá trị trước.

console.log(values); // [0] — emission có count = 1 bị chặn.
subscription.unsubscribe();
```

`distinctUntilChanged` không phải công cụ phát hiện mutation sâu. Dùng một comparator theo nội dung có thể giải quyết một vài trường hợp, nhưng nếu comparator giữ **chính object trước đó** và object đó đã bị mutate, nó cũng mất snapshot để so sánh.

Cách nhất quán hơn là phát snapshot bất biến:

```ts
const immutableState$ = new BehaviorSubject<Readonly<{ count: number }>>({
  count: 0,
});

const changed$ = immutableState$.pipe(distinctUntilChanged());

immutableState$.next({
  ...immutableState$.value,
  count: 1,
});
```

Với dữ liệu lớn, có thể dẫn xuất primitive hoặc slice cụ thể trước khi so sánh:

```ts
const paidCount$ = orders$.pipe(
  map(orders => orders.filter(order => order.status === 'paid').length),
  distinctUntilChanged(),
);
```

Trong đoạn này `orders$` là Observable danh sách đơn đã được producer bảo đảm bất biến. Phép `map` chỉ tính số, không sửa input. Sau khi biến đổi thành primitive, `distinctUntilChanged` có ngữ nghĩa rõ ràng hơn.

## 9. Tác động tới Angular Signals và NgRx

### 9.1. Signals: dùng `set`/`update` với object mới

Signal thường dùng so sánh đồng nhất theo `Object.is` theo mặc định. Việc mutate object mà signal đang giữ không phải một thao tác cập nhật signal hợp lệ:

```ts
import { Injectable, signal } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class ProductState {
  private readonly productsState = signal<readonly Product[]>([]);

  readonly products = this.productsState.asReadonly();

  setStock(id: string, stock: number): void {
    this.productsState.update(products =>
      changeStock(products, id, stock),
    );
  }
}
```

Ở đây `Product` và `changeStock` đã được định nghĩa trong các mục trước. Consumer đọc `products()` nhưng không được gọi `set`/`update` vì public signal là giao diện chỉ đọc. `changeStock` tạo mảng mới khi có thay đổi thực sự, khiến phụ thuộc `computed` và template có cơ hội được cập nhật.

**Không sửa trực tiếp `state()[0].stock`**, ngay cả khi vì `any` hoặc API bên ngoài mà phép gán vẫn chạy được: signal không tự biết rằng dữ liệu lồng bên trong đã thay đổi. `asReadonly()` không đóng băng sâu payload.

Nếu chuyển một Observable bất biến sang signal bằng `toSignal(orders$)`, các nguyên tắc về tham chiếu vẫn giữ nguyên. `toSignal` quản lý subscription theo vòng đời của injection context; nó không tự clone hay deep freeze dữ liệu nhận được.

### 9.2. NgRx reducer phải là hàm cập nhật bất biến

NgRx Store là nguồn sự thật cấp ứng dụng hoặc feature. Component đọc state qua selector và gửi action; reducer thực hiện cập nhật:

```ts
import { createReducer, on } from '@ngrx/store';

interface OrdersState {
  readonly orders: readonly Order[];
}

const initialState: OrdersState = { orders: [] };

export const ordersReducer = createReducer(
  initialState,
  on(OrdersActions.markPaid, (state, { id }): OrdersState => ({
    ...state,
    orders: state.orders.map(order =>
      order.id === id
        ? { ...order, status: 'paid' as const }
        : order,
    ),
  })),
);
```

Ví dụ giả định `OrdersActions.markPaid` đã được khai báo với payload `{ id: string }`, và `Order` đã được định nghĩa ở phần facade. Reducer tạo object state và mảng mới, sửa đúng phần tử cần thiết. Để giảm emission không cần thiết, có thể kiểm tra no-op và trả lại `state` cũ khi đơn đã `paid` hoặc không tồn tại.

Không làm như sau:

```ts
// Sai: mutate state mà Store đang nắm giữ.
on(OrdersActions.markPaid, (state, { id }) => {
  const order = state.orders.find(order => order.id === id);
  if (order) {
    (order as { status: OrderStatus }).status = 'paid';
  }
  return state;
});
```

Ép kiểu ở đoạn sai chỉ minh họa hành vi cần tránh. Mutation phá vỡ giả định của selector memoization, phép so sánh tham chiếu, devtools và kiểm thử; cấu hình runtime checks của NgRx có thể phát hiện một số trường hợp nhưng không thay thế kỷ luật code.

Nếu đã dùng NgRx làm chủ state, không cần nhân bản state vào một `BehaviorSubject` khác rồi cố giữ hai nơi đồng bộ. Dẫn xuất bằng selector khi có thể, chỉ dùng Subject riêng cho nguồn sự kiện khác có hợp đồng rõ ràng.

## 10. Biến đổi bất biến không thay thế hủy yêu cầu cũ

Giả sử người dùng chọn đơn `A`, rồi chuyển sang `B` khi HTTP của `A` còn đang chạy. Hai vấn đề **độc lập** có thể xảy ra:

- Nếu kết quả `A` đến sau `B` và vẫn được ghi vào state, màn hình hiển thị dữ liệu lỗi thời. Giải quyết bằng chính sách chấp nhận kết quả: `switchMap`, action hủy hoặc kiểm tra request ID.
- Nếu consumer sửa object của `B` tại chỗ, các subscriber khác có thể bị ảnh hưởng mà không có emission mới. Giải quyết bằng cập nhật bất biến và phân quyền producer/consumer.

Một luồng trạng thái kết hợp cả hai:

```ts
import { Observable, of } from 'rxjs';
import {
  catchError,
  distinctUntilChanged,
  map,
  startWith,
  switchMap,
} from 'rxjs/operators';

type DetailState<T> =
  | Readonly<{ status: 'loading'; id: string }>
  | Readonly<{ status: 'ready'; id: string; data: T }>
  | Readonly<{ status: 'error'; id: string; message: string }>;

function detailState$(
  selectedId$: Observable<string>,
  api: { getById(id: string): Observable<Order> },
): Observable<DetailState<Order>> {
  return selectedId$.pipe(
    distinctUntilChanged(),
    switchMap(id => api.getById(id).pipe(
      map(order => ({
        status: 'ready',
        id,
        data: {
          id: order.id,
          total: order.total,
          status: order.status,
        },
      } as const)),
      catchError(() => of<DetailState<Order>>({
        status: 'error',
        id,
        message: 'Không tải được đơn hàng.',
      })),
      startWith({
        status: 'loading',
        id,
      } as const),
    )),
  );
}
```

`switchMap` unsubscribe request cũ khi một ID mới đi qua luồng. Trong `map`, state `ready` chứa snapshot dữ liệu mới được xây từ response; nó không chỉnh object trả về từ HTTP. `catchError` nằm ở inner stream để lỗi một request không làm kết thúc nguồn `selectedId$` đang tồn tại lâu dài.

Với lệnh ghi dữ liệu như thanh toán, unsubscribe HTTP **không bảo đảm backend hoàn tác tác vụ đã nhận**. Cần chọn operator và cơ chế idempotency phù hợp nghiệp vụ, đồng thời chỉ dùng mutation bất biến khi cập nhật state local.

## 11. Kiểm thử để bắt lỗi tham chiếu dùng chung

Kiểm thử nên bảo vệ hai hợp đồng: **state cũ không thay đổi** và **state mới phát đúng khi có hành động hợp lệ**. Chỉ so sánh nội dung state cuối cùng sẽ bỏ sót mutation đã làm bẩn snapshot trước đó.

### 11.1. Kiểm tra input giữ nguyên và structural sharing đúng cấp

```ts
describe('changeStock', () => {
  it('tạo object mới ở phần thay đổi, giữ input và phần không đổi', () => {
    const original: readonly Product[] = [
      { id: 'p1', name: 'Bàn phím', stock: 5 },
      { id: 'p2', name: 'Chuột', stock: 8 },
    ];

    const updated = changeStock(original, 'p1', 2);

    expect(original[0].stock).toBe(5);
    expect(updated[0].stock).toBe(2);

    expect(updated).not.toBe(original);
    expect(updated[0]).not.toBe(original[0]);
    expect(updated[1]).toBe(original[1]);
  });

  it('trả cùng tham chiếu nếu không có thay đổi hợp lệ', () => {
    const original: readonly Product[] = [
      { id: 'p1', name: 'Bàn phím', stock: 5 },
    ];

    expect(changeStock(original, 'p1', 5)).toBe(original);
    expect(changeStock(original, 'unknown', 2)).toBe(original);
    expect(changeStock(original, 'p1', -1)).toBe(original);
  });
});
```

Các test này kiểm tra trạng thái trước/sau và danh tính object. Nó bắt lỗi một implementation dùng `products[0].stock = 2` rồi trả lại `products`, dù so sánh giá trị cuối cùng có thể vô tình đúng.

### 11.2. Kiểm tra hai subscriber nhận snapshot hợp lệ

```ts
import { BehaviorSubject, distinctUntilChanged } from 'rxjs';

it('phát state mới tới nhiều consumer mà không sửa state cũ', () => {
  const initial: readonly Product[] = [
    { id: 'p1', name: 'Bàn phím', stock: 5 },
  ];
  const subject = new BehaviorSubject<readonly Product[]>(initial);

  const seenA: (readonly Product[])[] = [];
  const seenB: (readonly Product[])[] = [];

  const a = subject.pipe(distinctUntilChanged()).subscribe(value => {
    seenA.push(value);
  });
  const b = subject.pipe(distinctUntilChanged()).subscribe(value => {
    seenB.push(value);
  });

  const updated = changeStock(subject.value, 'p1', 2);
  subject.next(updated);

  expect(seenA).toHaveLength(2);
  expect(seenB).toHaveLength(2);

  expect(seenA[0][0].stock).toBe(5);
  expect(seenB[0][0].stock).toBe(5);
  expect(seenA[1][0].stock).toBe(2);
  expect(seenB[1][0].stock).toBe(2);
  expect(seenA[0]).not.toBe(seenA[1]);

  a.unsubscribe();
  b.unsubscribe();
});
```

Nếu producer mutate `initial[0].stock`, cả `seenA[0]` và `seenB[0]` có thể bị bẩn. Test lưu snapshot theo tham chiếu ở đây cố ý bắt hậu quả đó; nó không deep clone dữ liệu trước mỗi phép so sánh.

### 11.3. Dùng freeze có chủ đích trong test

Có thể dùng `Object.freeze` cho các fixture để phép gán nhầm sớm thất bại:

```ts
const initial = Object.freeze([
  Object.freeze({ id: 'p1', name: 'Bàn phím', stock: 5 }),
]);

const next = changeStock(initial, 'p1', 2);

expect(next[0].stock).toBe(2);
expect(initial[0].stock).toBe(5);
```

Trong test TypeScript/ES module chạy strict mode, phép gán vào thuộc tính frozen thường ném `TypeError`. Ví dụ chỉ đóng băng mảng và **phần tử cấp đầu**; nếu phần tử chứa object lồng nhau, cần chủ động freeze các cấp đó nếu muốn kiểm thử bảo vệ sâu. Không deep freeze tất cả dữ liệu production nếu không có lý do và đánh giá hiệu năng.

### 11.4. Kịch bản tích hợp Angular cần có

| Kịch bản | Điều cần chứng minh |
| --- | --- |
| Component A dùng dữ liệu từ facade, component B cũng subscribe | A chỉ đọc hoặc tạo view model mới; state B nhận vẫn đúng. |
| Sắp xếp hoặc lọc danh sách ở một view | Danh sách gốc trong facade không đổi thứ tự hoặc phần tử. |
| Reducer sửa một đơn trong NgRx | State cũ và các nhánh cũ không bị mutate; selector quan sát được state mới. |
| Signal cập nhật thuộc tính lồng nhau | `computed` và template có cập nhật hợp lệ theo tham chiếu mới. |
| HTTP A đang chờ, người dùng chọn B | Kết quả A không ghi đè state B; các object B không bị consumer sửa. |
| Subscriber đến sau với `shareReplay` | Đọc được snapshot được cache mà không bị consumer trước thay đổi. |

Trong kiểm thử ứng dụng, dùng `HttpTestingController` hoặc fake API để điều khiển thứ tự response, và dùng các phép so sánh tham chiếu để quan sát mutation. Đừng đánh đồng test “đã unsubscribe” với test “state không bị mutate”: hai tính chất độc lập.

## 12. Bài thực hành: dashboard đơn hàng có ba consumer

Một dashboard Angular dùng chung danh sách đơn hàng cho ba khu vực:

- **Danh sách:** sắp xếp đơn theo tổng giá trị giảm dần.
- **Bảng tổng hợp:** đếm đơn `paid` và tổng giá trị `paid`.
- **Bộ lọc xuất dữ liệu:** chỉ lấy đơn có `status = 'pending'` và chuẩn hóa mã hiển thị.

Nguồn dữ liệu được đặt trong service hoặc NgRx Store; mỗi lần backend trả về danh sách, các consumer đọc qua Observable. Giả sử snapshot ban đầu:

| id | status | total |
| --- | --- | ---: |
| `O-01` | `pending` | 120 |
| `O-02` | `paid` | 80 |
| `O-03` | `paid` | 200 |

Các giá trị `total` là đơn vị minh họa đồng nhất, chưa gắn với loại tiền tệ. Không có giao dịch thực tế trong bài tập.

**Yêu cầu:**

1. Viết ba luồng dẫn xuất bằng `map` để sắp xếp, tính tổng và lọc danh sách. Mỗi luồng phải giữ nguyên state nguồn, không gọi `sort` hoặc sửa `total` trên input chung.
2. Viết phương thức `markPaid('O-01')` theo kiểu immutable, không phát emission nếu đơn đã `paid`. Tự tính số đơn đã trả và tổng giá trị mới.
3. Chỉ ra tối thiểu hai lỗi có thể xuất hiện nếu danh sách view dùng `sort` trực tiếp và bộ xuất dữ liệu sửa `id` tại chỗ.
4. Viết test chứng minh snapshot trước action vẫn giữ dữ liệu ban đầu, snapshot sau action có tham chiếu mới, và consumer xuất dữ liệu không làm bẩn dữ liệu của danh sách.
5. Giả sử người dùng chọn lọc `A` rồi ngay lập tức `B` trong lúc hai HTTP request có thể về khác thứ tự. Giải thích vì sao cần cả một chính sách “kết quả mới nhất hợp lệ” lẫn cập nhật state bất biến.

### Gợi ý tự đối chiếu

- Luồng danh sách: `map(orders => [...orders].sort((a, b) => b.total - a.total))`.
- Luồng tổng hợp: `map(orders => orders.filter(o => o.status === 'paid'))` rồi tính `count` và `total`, hoặc dùng một lần `reduce` để tạo object summary.
- Luồng xuất dữ liệu: `map(orders => orders.filter(...).map(order => ({ ...order, displayId: order.id.toUpperCase() })))`. Cần tạo object projection mới thay vì ghi đè field `id`.
- Sau `markPaid('O-01')`, có **3 đơn đã trả** và tổng giá trị **400** theo dữ liệu minh họa (`120 + 80 + 200`).
- Có thể dùng `switchMap` cho truy vấn mà chỉ kết quả của lựa chọn mới nhất được phép hiển thị; mutation vẫn phải bị ngăn độc lập với quyết định hủy HTTP.

## 13. Checklist khi review phép biến đổi và lọc

- [ ] Callback của `map`, `filter`, `scan`, `tap` không mutate dữ liệu upstream.
- [ ] Các phép `sort`, `reverse`, `push`, `splice` được thay bằng phép tạo mảng mới khi làm việc với state chia sẻ.
- [ ] Đã sao chép mọi cấp object trên đường dẫn đến thuộc tính đổi, không dừng ở spread shallow.
- [ ] Mỗi thay đổi hợp lệ tạo state mới; no-op có thể giữ cùng tham chiếu để tránh emission thừa.
- [ ] Kiểu public dùng `readonly`/`Readonly<T>` phù hợp, producer giữ quyền phát state và consumer chỉ đọc.
- [ ] Đã phân biệt `asObservable()`, `shareReplay()` và bất biến payload: mỗi cơ chế giải quyết một vấn đề khác nhau.
- [ ] `distinctUntilChanged` và selector được dùng trên các snapshot có kỷ luật tham chiếu rõ ràng.
- [ ] Signal dùng `set`/`update` với giá trị mới; NgRx reducer trả state mới mà không mutate state trước.
- [ ] Kết quả API cũ được hủy hoặc kiểm tra hợp lệ; object kết quả mới không bị mutate bởi consumer.
- [ ] Test kiểm tra state cũ, state mới, danh tính tham chiếu, nhiều subscriber và các state bất đồng bộ đến trễ.

**Ghi nhớ:** Nhiều subscriber có thể cùng giữ **một tham chiếu**, nên một phép sửa object tại chỗ không còn là việc riêng của consumer đang thực hiện nó. Hãy xem emission như một snapshot bất biến: đọc để tính toán, tạo object mới khi cần thay đổi và để producer/Store quản lý đường phát dữ liệu. Kết hợp thói quen này với chính sách hủy đúng của RxJS giúp Angular Signals, RxJS và NgRx duy trì trạng thái có thể kiểm thử và dự đoán được.
