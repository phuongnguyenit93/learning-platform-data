# Kiểu dữ liệu, giá trị khởi tạo và trạng thái chưa có dữ liệu

Khi xây dựng giao diện Angular, một Signal có thể lưu **giá trị hiện tại** của số lượng đơn hàng, danh sách sản phẩm, người dùng đăng nhập hoặc kết quả API. Nhưng một câu hỏi xuất hiện ngay khi tạo Signal: **nó chứa giá trị gì trước khi dữ liệu thực sự có mặt?**

Ví dụ, ứng dụng vừa mở trang danh sách. HTTP vẫn chưa trả kết quả, nhưng component khởi tạo `signal<Product[]>([])`. Template thấy mảng rỗng và hiển thị “Không có sản phẩm”. Vài trăm mili giây sau, API mới trả danh sách. Về mặt kiểu dữ liệu, `[]` là một mảng hợp lệ; về mặt nghiệp vụ, ứng dụng đã **đánh đồng “chưa tải” với “đã tải và không có kết quả”**.

Bài học thuộc chương **Signals** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**, tập trung tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Chủ đề trực tiếp là **kiểu dữ liệu, giá trị khởi tạo và trạng thái chưa có dữ liệu**: cách TypeScript kiểm soát kiểu của Signal, cách mô hình hóa những tình huống chưa biết, và cách bảo đảm UI chỉ hiển thị thông tin đúng với trạng thái thực tế.

Sau khi học, bạn sẽ có thể:

- Khai báo `signal<T>(initialValue)` và hiểu suy luận kiểu của TypeScript.
- Phân biệt `null`, `undefined`, `[]`, `0`, `false`, chuỗi rỗng và trạng thái tải dữ liệu.
- Thiết kế union state có phân biệt `idle/loading/success/empty/error` để không cần “giá trị giả”.
- Dùng `computed`, `asReadonly` và cập nhật bất biến theo đúng chủ sở hữu.
- Kết hợp `toSignal` với `HttpClient`, `BehaviorSubject` hoặc `FormControl.valueChanges` mà không tạo giá trị ban đầu sai nghĩa.
- Kiểm thử quá trình từ chưa có dữ liệu sang đang tải, thành công, rỗng hoặc lỗi.

## 1. Signal biểu diễn giá trị hiện tại, không phải lời hứa về dữ liệu tương lai

Angular Signal là một đơn vị dữ liệu phản ứng có thể **đọc đồng bộ**. Writable Signal tạo bằng `signal(...)` có API `set(...)` và `update(...)`; Signal suy ra từ `computed(...)` có khả năng theo dõi phụ thuộc để tính lại khi giá trị nguồn thay đổi.

~~~typescript
import { computed, signal } from '@angular/core';

const quantity = signal(1);
const unitPrice = signal(120_000);
const totalPrice = computed(() => quantity() * unitPrice());

console.log(quantity());   // 1, đọc đồng bộ.
console.log(totalPrice()); // 120000.

quantity.set(3);
console.log(totalPrice()); // 360000.

unitPrice.update((current) => current + 10_000);
console.log(totalPrice()); // 390000.
~~~

Một `signal(1)` có **giá trị hiện tại ngay khi tạo**, chứ không phải một `Observable` phải chờ emission. Việc đọc `quantity()` không yêu cầu tự tạo subscription RxJS. Trong template Angular, một Signal được đọc sẽ giúp Angular theo dõi phụ thuộc để cập nhật giao diện khi cần.

Tuy nhiên, Signal **không tự biết** rằng `1` là giá trị nghiệp vụ hợp lệ, `0` là giá trị chưa tải hay `null` nghĩa là gì. **Kiểu dữ liệu và cách khởi tạo là một phần của hợp đồng nghiệp vụ**, không chỉ là chi tiết cú pháp.

### Phân biệt dữ liệu đang có với quá trình nạp dữ liệu

| Câu hỏi | Thuộc loại thông tin nào? | Mẫu biểu diễn |
|---|---|---|
| Hiện có bao nhiêu sản phẩm trong giỏ? | State hiện tại có giá trị hợp lệ | `signal(0)` nếu ban đầu chắc chắn giỏ rỗng |
| Có bao nhiêu sản phẩm trên server? | Dữ liệu bất đồng bộ chưa biết | Signal chứa `LoadState<Product[]>` |
| Người dùng chưa đăng nhập? | Trạng thái xác thực đã xác nhận | Union `signedOut`/`signedIn` |
| Đang xác minh phiên đăng nhập? | Trạng thái chưa có kết luận | Union `checking` hoặc `loading` |
| Người dùng vừa nhấn nút? | Sự kiện | DOM event, `Subject` hoặc action phù hợp |
| API trả lỗi? | Trạng thái thất bại | `{ status: 'error', message: ... }` |

Chọn giá trị khởi tạo là **một quyết định mô hình hóa**: nó cần phản ánh điều ứng dụng thực sự biết tại thời điểm tạo component/service.

## 2. TypeScript suy luận kiểu từ giá trị khởi tạo

Hàm `signal<T>(initialValue: T)` cho phép khai báo kiểu tổng quát tường minh hoặc để TypeScript suy luận từ giá trị đầu tiên.

~~~typescript
import { signal } from '@angular/core';

// TypeScript suy ra WritableSignal<number>.
const count = signal(0);
count.set(5); // Hợp lệ.
// count.set('5'); // Lỗi kiểu: string không phải number.

// TypeScript suy ra WritableSignal<boolean>.
const enabled = signal(false);
enabled.set(true);

// Có thể truyền generic để mô tả phạm vi kiểu cần giữ.
const progress = signal<number>(0);
progress.update((current) => Math.min(100, current + 10));
~~~

Với số lượng và cờ boolean có giá trị khởi tạo rõ ràng, suy luận tự động thường đủ. Nhưng có hai trường hợp cần đặc biệt chú ý: **khởi tạo bằng `null`** và **khởi tạo bằng mảng rỗng**.

### 2.1. signal(null) không tự mang nghĩa “chưa có User”

~~~typescript
import { signal } from '@angular/core';

interface User {
  id: string;
  displayName: string;
}

// Với TypeScript strictNullChecks:
// writable Signal này chỉ mang kiểu null.
const untypedUser = signal(null);

// untypedUser.set({ id: 'u1', displayName: 'An' });
// Lỗi kiểu: object không gán được cho null.

// Cần khai báo đúng phạm vi kiểu nghiệp vụ:
const user = signal<User | null>(null);
user.set({ id: 'u1', displayName: 'An' });
user.set(null);
~~~

`signal(null)` không phải một “Signal chờ bất kỳ object nào”. Nếu dự kiến lưu `User` về sau, bạn phải khai báo `User | null` hoặc một kiểu trạng thái phù hợp ngay từ đầu.

### 2.2. signal([]) dễ suy luận kiểu phần tử quá hẹp

~~~typescript
import { signal } from '@angular/core';

interface Product {
  id: number;
  name: string;
}

// Không dựa vào inference của [] khi sẽ thêm phần tử về sau:
const products = signal<Product[]>([]);

products.set([
  { id: 1, name: 'Angular Guide' },
]);

products.update((current) => [
  ...current,
  { id: 2, name: 'RxJS Handbook' },
]);
~~~

Trong ngữ cảnh TypeScript nghiêm ngặt, literal mảng trống có thể dẫn đến suy luận kiểu phần tử `never` hoặc một kiểu không như mong muốn, tùy vị trí và cấu hình suy luận. Viết `signal<Product[]>([])` diễn đạt rõ kiểu phần tử và tránh lỗi khi thêm object. **Dù kiểu đã đúng, `[]` vẫn mang nghĩa “mảng rỗng”, không tự có nghĩa “đang tải từ server”.**

### 2.3. Object state cũng cần kiểu đủ rộng

~~~typescript
import { signal } from '@angular/core';

type RequestPhase =
  | 'idle'
  | 'loading'
  | 'success'
  | 'error';

interface RequestInfo {
  status: RequestPhase;
  attempts: number;
}

const request = signal<RequestInfo>({
  status: 'idle',
  attempts: 0,
});

request.set({ status: 'loading', attempts: 1 });
request.update((previous) => ({
  ...previous,
  status: 'success',
}));
~~~

Nếu chỉ viết `signal({ status: 'idle', attempts: 0 })`, property `status` trong object mutable có thể được suy luận thành `string` rộng hơn literal `'idle'`. Kiểu `RequestInfo` giúp đảm bảo chỉ các trạng thái đã định nghĩa được gán. Khi số lượng nhánh khác nhau về dữ liệu, hãy tiến thêm một bước với **discriminated union**.

## 3. null, undefined, [] và trạng thái rỗng không phải cùng một chuyện

Khi thiết kế state, cần đặt nghĩa cụ thể cho từng giá trị:

| Giá trị khởi tạo | Có thể là giá trị thật khi nào? | Nguy cơ nếu dùng cho trạng thái chưa tải |
|---|---|---|
| `0` | Giỏ hàng thật sự có 0 món; tổng tiền ban đầu là 0 | Tưởng đã tải và số đơn từ server là 0 |
| `false` | Tính năng thực sự tắt, checkbox mặc định bỏ chọn | Hiểu “chưa kiểm tra quyền” thành “không có quyền” |
| `''` | Ô nhập mặc định rỗng | Hiểu tên người dùng chưa tải thành tên rỗng |
| `[]` | API đã xác nhận không có phần tử | Hiểu chưa tải thành đã tải, không có kết quả |
| `null` | Đã biết không có object, ví dụ chưa chọn bản ghi | Nhầm “chưa xác minh tài khoản” với “đã đăng xuất” |
| `undefined` | Chưa có giá trị được gán hoặc dữ liệu tùy chọn vắng mặt | Không giải thích được đang tải, lỗi, hay chưa từng yêu cầu |
| `{ status: 'loading' }` | Đang thực hiện thao tác tải | Trình bày rõ quy trình, không giả lập dữ liệu |
| `{ status: 'idle' }` | Chưa bắt đầu thao tác | Phân biệt chưa yêu cầu với đang yêu cầu |

Không có quy tắc “phải tránh `null` và `undefined` bằng mọi giá”. Chúng là các giá trị hợp lệ **nếu miền nghiệp vụ định nghĩa rõ**. Ví dụ `selectedProductId = signal<string | null>(null)` có thể chính xác vì `null` nghĩa là chưa chọn sản phẩm, hoàn toàn không liên quan việc tải API.

### Ví dụ: một cờ boolean không đủ diễn tả xác thực

~~~typescript
import { signal } from '@angular/core';

// Có thể gây hiểu sai: false là "chưa đăng nhập"
// hay "chưa kiểm tra xong"?
const isAuthenticated = signal(false);

// Thay bằng state có ngữ nghĩa rõ ràng:
type AuthenticationState =
  | { status: 'checking' }
  | { status: 'signedOut' }
  | { status: 'signedIn'; userId: string }
  | { status: 'error'; message: string };

const auth = signal<AuthenticationState>({ status: 'checking' });
~~~

Ngay sau khi ứng dụng mở, `checking` cho biết kết luận chưa có. Nếu dùng `false` ngay, UI có thể hiện nút đăng nhập/điều hướng nhầm trước khi phiên hiện hành được xác minh. Khi server trả lời, mới chuyển sang `signedIn` hoặc `signedOut`.

### Chưa tải không nhất thiết là “loading”

Còn có trạng thái **chưa từng yêu cầu**. Ví dụ người dùng chưa nhập từ khóa tìm kiếm: app không gọi HTTP và cũng không nên hiển thị spinner. `idle` là trạng thái thật của lúc này; `loading` chỉ được dùng sau khi quyết định bắt đầu công việc.

~~~text
Component được tạo
      |
      v
    idle  --người dùng yêu cầu--> loading
                                    |
                               +----+------+
                               |           |
                            success       error
                               |
                        có thể rỗng hoặc có dữ liệu

"Không có request" khác "request đang chạy".
"Success với []" khác "error".
~~~

## 4. Discriminated union: mô hình hóa từng trạng thái có dữ kiện riêng

Khi một kết quả API có nhiều giai đoạn, nên lưu cả trạng thái và giá trị trong **một Signal** có kiểu union rõ ràng.

Ví dụ danh sách sản phẩm:

~~~typescript
interface Product {
  id: number;
  name: string;
  available: boolean;
}

type ProductListState =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'empty' }
  | { status: 'success'; items: readonly Product[] }
  | { status: 'error'; message: string };

const productsState = signal<ProductListState>({
  status: 'idle',
});
~~~

TypeScript biết:

- Khi `status === 'success'`, state **có** `items`.
- Khi `status === 'error'`, state **có** `message`.
- Khi `status === 'loading'`, state **không nên có** danh sách sản phẩm được hiểu là đã tải thành công.
- Khi `status === 'empty'`, kết quả API đã xác nhận không có sản phẩm, không phải chưa tải.
- Khi `status === 'idle'`, yêu cầu chưa bắt đầu.

~~~typescript
function describeState(state: ProductListState): string {
  switch (state.status) {
    case 'idle':
      return 'Chưa yêu cầu tải dữ liệu';
    case 'loading':
      return 'Đang tải';
    case 'empty':
      return 'Không có sản phẩm';
    case 'success':
      return 'Có ' + state.items.length + ' sản phẩm';
    case 'error':
      return state.message;
  }
}

console.log(describeState(productsState()));
// "Chưa yêu cầu tải dữ liệu"
~~~

Với union này, truy cập `state.items` ở nhánh `loading` bị TypeScript từ chối. Điều đó giúp tránh các lỗi đọc `undefined` hoặc render dữ liệu không phù hợp với giai đoạn hiện tại.

### Vì sao không luôn dùng ba Signal riêng lẻ?

Một thiết kế như dưới đây có thể sinh các tổ hợp mâu thuẫn:

~~~typescript
const loading = signal(false);
const products = signal<Product[]>([]);
const error = signal<string | null>(null);

// Có thể vô tình tạo trạng thái:
// loading = true;
// products = [dữ liệu của request trước];
// error = "Request trước bị lỗi";
~~~

Ba Signal writable độc lập có thể cùng tồn tại với các trạng thái không nhất quán nếu code cập nhật thiếu hoặc sai thứ tự. Một `signal<ProductListState>` buộc consumer nhìn vào **một state có ngữ nghĩa tổng thể**. Tuy nhiên, nếu nghiệp vụ muốn vừa hiển thị dữ liệu cũ vừa refresh, có thể thêm một trường `previousItems` hoặc một loại trạng thái `refreshing` *có chủ đích*; không phải giấu dữ liệu cũ trong một Signal khác.

### Một kiểu generic dùng lại cho nhiều API

~~~typescript
export type LoadState<T> =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'success'; value: T }
  | { status: 'error'; message: string };

interface Account {
  id: string;
  name: string;
}

const account = signal<LoadState<Account>>({
  status: 'idle',
});

const total = signal<LoadState<number>>({
  status: 'idle',
});
~~~

Một generic `LoadState<T>` thuận tiện để tái sử dụng. Tuy nhiên, khái niệm **empty** có ngữ nghĩa đặc thù theo kiểu dữ liệu: với mảng là `value.length === 0`; với object tra cứu không tồn tại, backend có thể dùng HTTP 404; với chuỗi có thể là `''`. Vì vậy, không bắt buộc mọi loại `T` đều phải có nhánh `empty`. Chỉ thêm nhánh này khi nó giúp nghiệp vụ phân biệt một trường hợp quan trọng.

## 5. Render theo state trong Angular template, không đoán từ truthiness

Angular có thể đọc Signal trực tiếp trong template bằng lời gọi `productsState()`. Nên lưu giá trị đó vào biến của control flow để **narrowing theo `status`** được rõ ràng.

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  signal,
} from '@angular/core';

interface Product {
  id: number;
  name: string;
}

type ListState =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'empty' }
  | { status: 'success'; items: readonly Product[] }
  | { status: 'error'; message: string };

@Component({
  selector: 'app-product-list-state',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button type="button" (click)="loadDemo()">
      Nạp ví dụ
    </button>

    @if (state(); as vm) {
      @switch (vm.status) {
        @case ('idle') {
          <p>Chưa yêu cầu danh sách.</p>
        }
        @case ('loading') {
          <p role="status">Đang tải...</p>
        }
        @case ('empty') {
          <p>Không có sản phẩm.</p>
        }
        @case ('success') {
          <ul>
            @for (product of vm.items; track product.id) {
              <li>{{ product.name }}</li>
            }
          </ul>
        }
        @case ('error') {
          <p role="alert">{{ vm.message }}</p>
        }
      }
    }
  `,
})
export class ProductListStateComponent {
  readonly state = signal<ListState>({ status: 'idle' });

  loadDemo(): void {
    this.state.set({ status: 'loading' });

    // Minh họa trường hợp API hoàn tất với một phần tử:
    this.state.set({
      status: 'success',
      items: [{ id: 1, name: 'Angular Guide' }],
    });
  }
}
~~~

Ví dụ trên chuyển trạng thái đồng bộ để minh họa kiểu. Trong ứng dụng thật, thao tác `loading → success/error` thường cách nhau bởi HTTP response. Không cần dùng `setTimeout` giả lập để hiểu cách type narrowing hoạt động.

### Tránh kiểm tra truthiness cho số, boolean hoặc chuỗi hợp lệ

~~~typescript
const count = signal<number | null>(0);

// Sai nếu muốn biết "đã có số":
if (count()) {
  // 0 bị coi là false dù là giá trị hợp lệ.
}

// Đúng: kiểm tra null tường minh.
const currentCount = count();
if (currentCount !== null) {
  console.log('Số lượng:', currentCount); // 0.
}
~~~

Cũng như vậy, `false` và `''` không nhất thiết là “chưa có dữ liệu”. Đừng dùng điều kiện truthy để xác định trạng thái tải khi các giá trị falsy có nghĩa nghiệp vụ.

## 6. readonly Signal và quyền sở hữu trạng thái

Một service thường nên nắm quyền **ghi**, còn component khác chỉ được **đọc**. Angular cung cấp `asReadonly()` cho writable Signal:

~~~typescript
import {
  Injectable,
  computed,
  signal,
} from '@angular/core';

interface CartItem {
  id: string;
  quantity: number;
}

@Injectable({ providedIn: 'root' })
export class CartStateService {
  private readonly itemsState =
    signal<readonly CartItem[]>([]);

  readonly items = this.itemsState.asReadonly();

  readonly totalQuantity = computed(() =>
    this.items().reduce(
      (sum, item) => sum + item.quantity,
      0
    )
  );

  add(item: CartItem): void {
    this.itemsState.update((current) => [
      ...current,
      { ...item },
    ]);
  }

  clear(): void {
    this.itemsState.set([]);
  }
}
~~~

Ví dụ này **có thể khởi tạo giỏ hàng bằng `[]`** nếu nghiệp vụ đã xác định giỏ hàng mới thực sự rỗng (ví dụ sau khi người dùng tạo giỏ trống). Nếu giỏ được khôi phục từ server và chưa biết nội dung, cần một `LoadState<readonly CartItem[]>` thay vì giả vờ nó rỗng.

`asReadonly()` ngăn consumer gọi `set` hoặc `update` qua API công khai. Nhưng nó **không deep-freeze object hoặc mảng bên trong**. Code khác có thể đột biến dữ liệu bằng tham chiếu nếu không có quy ước bất biến; dùng `readonly` trong TypeScript và tạo object/mảng mới khi cập nhật là chiến lược tốt hơn.

**Phạm vi chia sẻ:** service `providedIn: 'root'` thường dùng chung một instance trong toàn ứng dụng. Nếu service được khai báo trong `providers` của một component, state có thể chỉ thuộc instance component đó. Quyết định phạm vi sở hữu này cũng quan trọng như quyết định kiểu Signal.

## 7. Object/mảng và equality: thay đổi tham chiếu mới kích hoạt phản ứng mong đợi

Signal mặc định sử dụng cơ chế so sánh tính bằng nhau theo `Object.is`. Với kiểu primitive, thay đổi từ 1 sang 2 hoặc `false` sang `true` là rõ ràng. Với object/mảng, việc sửa nội dung **trực tiếp trên tham chiếu hiện tại** có thể không tạo một thay đổi được hệ thống phát hiện.

~~~typescript
import { computed, signal } from '@angular/core';

interface Todo {
  id: string;
  done: boolean;
}

const todos = signal<readonly Todo[]>([]);
const completedCount = computed(
  () => todos().filter((todo) => todo.done).length
);

// Tạo mảng mới:
todos.update((current) => [
  ...current,
  { id: 't1', done: false },
]);

// Thay phần tử bằng object mới thay vì đột biến tại chỗ:
todos.update((current) =>
  current.map((todo) =>
    todo.id === 't1'
      ? { ...todo, done: true }
      : todo
  )
);

console.log(completedCount()); // 1.
~~~

Một cách dễ sai:

~~~typescript
const editable = signal<{ name: string }>({ name: 'A' });

// Không nên kỳ vọng mutation này được theo dõi:
editable().name = 'B';

// Ngay cả set lại cùng tham chiếu cũng có thể bị coi là không đổi:
// editable.set(editable());

// Cập nhật đúng:
editable.update((previous) => ({
  ...previous,
  name: 'B',
}));
~~~

Ở ví dụ cuối, nếu trước đó đã mutation `name = 'B'`, lệnh tạo object mới sau đó vẫn báo thay đổi tham chiếu, nhưng logic nghiệp vụ đã từng bị chỉnh ngoài cơ chế state. Cách tốt nhất là **không thực hiện bước mutation ban đầu**.

Điều này liên quan trực tiếp đến dữ liệu “chưa có”: nếu state chứa object với `status` hoặc `items` và bạn đột biến một trường tại chỗ, Angular có thể không cập nhật đúng nơi đọc. Hãy dùng `state.set({...})` hoặc `state.update(previous => ({...previous, ...}))` để tạo một state hợp lệ mới.

## 8. computed: giá trị suy ra không cần một seed thứ hai

`computed` phù hợp cho các giá trị suy ra từ state khác. Nếu đã có `ProductListState`, ta có thể tính số sản phẩm hoặc có cho phép đặt hàng không mà không tạo thêm Signal writable rồi cố đồng bộ thủ công.

~~~typescript
import { computed, signal } from '@angular/core';

interface Product {
  id: number;
  available: boolean;
}

type State =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'empty' }
  | { status: 'success'; items: readonly Product[] }
  | { status: 'error'; message: string };

const state = signal<State>({ status: 'idle' });

const itemCount = computed(() => {
  const current = state();

  return current.status === 'success'
    ? current.items.length
    : null;
});

const availableCount = computed(() => {
  const current = state();

  if (current.status !== 'success') {
    return null;
  }

  return current.items.filter((item) => item.available).length;
});

console.log(itemCount()); // null: chưa biết số lượng.

state.set({
  status: 'success',
  items: [{ id: 1, available: true }],
});

console.log(itemCount());      // 1.
console.log(availableCount()); // 1.
~~~

Ở đây `null` trong computed `itemCount` mang nghĩa **“số lượng chưa có kết luận”**, không phải 0. Đây là một giá trị có nghĩa vì kiểu kết quả `number | null` đã được lựa chọn rõ ràng.

Nếu template muốn tách cả trạng thái lỗi và đang tải, vẫn cần đọc `state()`. Không nên cố dùng duy nhất `itemCount === null` để kết luận đang tải, vì `null` còn xuất hiện khi `idle` hoặc `error`.

**Nguyên tắc:** một giá trị hoàn toàn suy ra từ state đang có thường nên là `computed`; một trạng thái thực sự có vòng đời riêng (đang tải, lỗi, kết quả server) cần được mô hình hóa như dữ liệu được sở hữu và cập nhật tại đúng nơi.

## 9. toSignal với Observable: lúc đầu có thể chưa nhận được emission nào

Khác với `signal<T>(initialValue)`, một Observable không nhất thiết phát ngay khi được subscribe. `HttpClient.get()` thường phải chờ HTTP response; `FormControl.valueChanges` đợi thay đổi; `Subject` thuần chỉ phát khi có `next()`. Khi chuyển Observable sang Signal bằng `toSignal`, phải quyết định xử lý **giai đoạn trước emission đầu tiên**.

### 9.1. Không có initialValue: kiểu có thêm undefined

~~~typescript
import { Component, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toSignal } from '@angular/core/rxjs-interop';

interface Product {
  id: number;
  name: string;
}

@Component({
  selector: 'app-products-optional',
  standalone: true,
  template: `
    @if (products(); as list) {
      <p>Đã nhận {{ list.length }} sản phẩm.</p>
    } @else {
      <p>Chưa có response.</p>
    }
  `,
})
export class ProductsOptionalComponent {
  private readonly http = inject(HttpClient);

  // Kiểu kết quả: Signal<Product[] | undefined>.
  readonly products = toSignal(
    this.http.get<Product[]>('/api/products')
  );
}
~~~

`undefined` là **giá trị Signal trước emission đầu tiên** nếu không truyền `initialValue`. Sau khi HTTP phát mảng rỗng `[]`, mảng đó vẫn là giá trị **đã nhận response** và truthy trong JavaScript, nên có thể được phân biệt với `undefined`. Tuy nhiên, một nguồn báo lỗi cần được xử lý theo thiết kế; ví dụ trên chỉ minh họa kiểu và thời điểm nhận dữ liệu.

### 9.2. initialValue: có một giá trị trước khi Observable phát

~~~typescript
import { toSignal } from '@angular/core/rxjs-interop';
import { of } from 'rxjs';

interface Product {
  id: number;
  name: string;
}

const products$ = of<Product[]>([
  { id: 1, name: 'Angular' },
]);

// Đặt trong injection context của Angular khi dùng mặc định:
const products = toSignal(products$, {
  initialValue: [] as Product[],
});
~~~

`initialValue` giải quyết vấn đề **có gì để đọc trước emission đầu tiên**, nhưng không tự bảo đảm rằng giá trị seed đúng nghiệp vụ. Đối với API chưa được gọi hoặc chưa có response, `[]` vẫn có thể là **seed sai nghĩa** vì người dùng có thể hiểu rằng server đã trả kết quả rỗng.

**Giải pháp tốt hơn cho API:** đưa cả quá trình tải vào Observable dưới dạng `LoadState<T>`, rồi dùng `initialValue: {status: 'idle'}` hoặc `{status: 'loading'}` phù hợp.

### 9.3. requireSync chỉ dùng khi nguồn bảo đảm phát đồng bộ

Với `BehaviorSubject<T>` đang hoạt động, giá trị hiện tại được phát **ngay khi subscribe**, vì vậy `toSignal(..., { requireSync: true })` có thể đưa ra kiểu `Signal<T>` không có `undefined`:

~~~typescript
import { BehaviorSubject } from 'rxjs';
import { toSignal } from '@angular/core/rxjs-interop';

const selectedPage$ = new BehaviorSubject<number>(1);

// Phải được tạo trong injection context hợp lệ của Angular.
const selectedPage = toSignal(selectedPage$, {
  requireSync: true,
});

console.log(selectedPage()); // 1.
~~~

Không dùng `requireSync: true` cho `HttpClient.get()`, `Subject` mới tạo hoặc `valueChanges` chưa có emission, vì những nguồn đó **không bảo đảm phát đồng bộ** khi subscribe. Angular có thể báo lỗi runtime nếu nguồn không đáp ứng hợp đồng này.

| Cách tạo Signal từ Observable | Trước emission đầu tiên | Kiểu thường thấy | Dùng khi |
|---|---|---|---|
| `toSignal(source$)` | `undefined` | `Signal<T \| undefined>` | Chấp nhận chưa có dữ liệu và xử lý tường minh |
| `toSignal(source$, { initialValue: seed })` | `seed` | `Signal<T \| typeof seed>` | Có seed mang nghĩa nghiệp vụ |
| `toSignal(source$, { requireSync: true })` | Nguồn phải phát đồng bộ | `Signal<T>` | Nguồn bảo đảm sync, như BehaviorSubject đang hoạt động |

**Lưu ý thêm:** `toSignal` subscribe vào Observable ngay khi tạo. Mặc định nó cần injection context và tự quản lý teardown theo vòng đời context. Đừng tạo `toSignal` nhiều lần cho cùng một cold HTTP Observable trong các hàm được template gọi; mỗi instance có thể sinh một subscription hoặc request mới. Nếu Observable phát `error` mà chưa xử lý, việc đọc Signal có thể ném lỗi, chứ không tự đổi thành `{status:'error'}`. Observable complete không làm Signal tự trở về trạng thái rỗng; Signal thường giữ giá trị đã nhận cuối cùng.

## 10. Ví dụ Angular hoàn chỉnh: trạng thái tìm kiếm sản phẩm qua HTTP

Xây một màn hình tìm kiếm chỉ gọi API khi có từ khóa. Dữ liệu hiển thị cần phân biệt rõ:

- `idle`: ô tìm kiếm trống, chưa gọi API.
- `loading`: đã phát lệnh tìm kiếm và đang chờ response.
- `empty`: HTTP thành công nhưng mảng trả về rỗng.
- `success`: HTTP thành công và có sản phẩm.
- `error`: HTTP lỗi.

Giả sử backend hỗ trợ `GET /api/products?q=...` trả `Product[]`. Component sử dụng **Signal cho từ khóa**, **RxJS để điều phối request** và **Signal cho view model**. Nhờ đó, không cần đặt `products = signal<Product[]>([])` như một trạng thái ngầm định.

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  inject,
  signal,
} from '@angular/core';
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
  id: number;
  name: string;
  available: boolean;
}

type ProductSearchState =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'empty' }
  | { status: 'success'; items: readonly Product[] }
  | { status: 'error'; message: string };

@Component({
  selector: 'app-product-search',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="query">Tìm sản phẩm</label>
    <input
      id="query"
      type="search"
      [value]="query()"
      (input)="changeQuery($event)"
    />

    @if (result(); as vm) {
      @switch (vm.status) {
        @case ('idle') {
          <p>Nhập từ khóa để tìm.</p>
        }
        @case ('loading') {
          <p role="status">Đang tìm kiếm...</p>
        }
        @case ('empty') {
          <p>Không tìm thấy sản phẩm.</p>
        }
        @case ('success') {
          <ul>
            @for (item of vm.items; track item.id) {
              <li>{{ item.name }}</li>
            }
          </ul>
        }
        @case ('error') {
          <p role="alert">{{ vm.message }}</p>
        }
      }
    }
  `,
})
export class ProductSearchComponent {
  private readonly http = inject(HttpClient);

  readonly query = signal('');

  readonly result = toSignal(
    toObservable(this.query).pipe(
      map((value) => value.trim()),
      debounceTime(250),
      distinctUntilChanged(),
      switchMap((value) => {
        if (value.length === 0) {
          return of<ProductSearchState>({ status: 'idle' });
        }

        return this.http.get<Product[]>('/api/products', {
          params: { q: value },
        }).pipe(
          map((items): ProductSearchState =>
            items.length === 0
              ? { status: 'empty' }
              : { status: 'success', items }
          ),
          startWith<ProductSearchState>({ status: 'loading' }),
          catchError(() =>
            of<ProductSearchState>({
              status: 'error',
              message: 'Không tải được sản phẩm.',
            })
          )
        );
      })
    ),
    {
      initialValue: {
        status: 'idle',
      } as ProductSearchState,
    }
  );

  changeQuery(event: Event): void {
    this.query.set((event.target as HTMLInputElement).value);
  }
}
~~~

Để chạy trong dự án, cần cấu hình `provideHttpClient()` và backend có hợp đồng trả mảng đúng như ví dụ. Component dùng cú pháp control flow hiện đại của Angular.

### Diễn tiến dữ liệu

~~~text
Component vừa tạo:
  query() = ""
  result().status = "idle"   <-- seed mang nghĩa "chưa tìm"

Người dùng nhập "angular":
  query.set("angular")
      |
      v
  debounceTime(250) + distinctUntilChanged
      |
      v
  switchMap -> HTTP request
      |
      +-> startWith({ status: "loading" })
      |
      +-> HTTP thành công:
            []             -> { status: "empty" }
            [Product, ...] -> { status: "success", items }
      |
      +-> HTTP lỗi -> { status: "error", message }
~~~

Đây là mô hình hóa **trạng thái theo vòng đời request**, không phải cách biến dữ liệu chưa biết thành `[]`.

**Những chi tiết quan trọng:**

1. `toSignal(..., {initialValue: {status:'idle'}})` giúp template đọc ngay state hợp lệ, kể cả trước emission đầu từ `toObservable(query)`.
2. `toObservable(signal)` có cơ chế ổn định hóa Signal; nhiều thay đổi đồng bộ liên tiếp có thể chỉ phản ánh giá trị cuối. Nó không phải nhật ký của từng lần `set`.
3. `debounceTime` giãn nhịp truy vấn. Vì đặt trước `switchMap`, khi người dùng mới bắt đầu gõ, request cũ có thể còn hoạt động đến khi từ khóa mới đi qua cửa sổ debounce. Nếu sản phẩm yêu cầu **ẩn kết quả cũ ngay khi gõ**, cần thêm chính sách UI phù hợp.
4. `switchMap` unsubscribe request cũ khi từ khóa mới đã đến toán tử, giảm khả năng kết quả truy vấn cũ ghi đè truy vấn mới. Nó không đồng nghĩa server chắc chắn ngừng mọi công việc đã nhận.
5. `catchError` ở trong mỗi request biến lỗi thành state, không làm chết toàn bộ luồng tìm kiếm; người dùng vẫn có thể nhập từ khóa khác sau một lần lỗi.
6. `startWith` ở **trong** HTTP tạo trạng thái loading cho **từng request**, chứ không phải seed một mảng giả cho danh sách.
7. Kết quả `[]` được chuyển thành `empty` **chỉ sau response thành công**, nên template không nhầm với loading.

### Khi HTTP trả null hoặc dữ liệu không đúng hợp đồng

Generic `http.get<Product[]>()` giúp TypeScript kiểm tra **cách code của bạn sử dụng response**, nhưng **không xác thực JSON từ server tại runtime**. Nếu API có thể trả `null`, HTTP 204 hoặc object khác với mảng, phải chuẩn hóa/validate theo hợp đồng thật. Đừng gán `[]` âm thầm cho mọi kết quả không hợp lệ rồi hiển thị “không có sản phẩm”; có thể cần một trạng thái lỗi dữ liệu riêng.

## 11. valueChanges và BehaviorSubject: nguồn Observable nào đã có giá trị đầu?

Một `FormControl` có `value`, nhưng `valueChanges` thông thường không phát lại giá trị đó ngay khi subscribe. Khi chuyển sang Signal, có thể chủ động cấp `initialValue`:

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  computed,
} from '@angular/core';
import {
  FormControl,
  ReactiveFormsModule,
} from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-filter-value',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <input [formControl]="filter" aria-label="Bộ lọc" />
    <p>{{ label() }}</p>
  `,
})
export class FilterValueComponent {
  readonly filter = new FormControl('', {
    nonNullable: true,
  });

  readonly value = toSignal(this.filter.valueChanges, {
    initialValue: this.filter.value,
  });

  readonly label = computed(() =>
    this.value().trim() === ''
      ? 'Chưa lọc'
      : 'Đang lọc: ' + this.value()
  );
}
~~~

`initialValue: this.filter.value` thể hiện **giá trị thực của control** khi tạo Signal. Với một control mặc định `''`, đây là seed chính xác vì bản thân ô nhập đang rỗng. Khác với HTTP products chưa tải, ta không cần biểu diễn nó thành một `loading`.

Nếu form bị thay đổi qua `setValue(..., { emitEvent: false })`, Observable `valueChanges` không phát sự kiện; Signal `value` chuyển đổi từ nó cũng sẽ không biết về thay đổi đó. Khi thiết kế interop, cần bảo đảm luồng cập nhật có phát theo hợp đồng mong muốn.

### BehaviorSubject: nguồn có current value

~~~typescript
import { BehaviorSubject } from 'rxjs';
import { toSignal } from '@angular/core/rxjs-interop';

// Đoạn dưới đặt trong injection context.
const selectedTab$ =
  new BehaviorSubject<'overview' | 'details'>('overview');

const selectedTab = toSignal(selectedTab$, {
  requireSync: true,
});

console.log(selectedTab()); // 'overview'.
selectedTab$.next('details');
console.log(selectedTab()); // 'details'.
~~~

`BehaviorSubject` đã có giá trị hiện tại nên không cần seed giả. Nhưng nếu state của nó là `BehaviorSubject<User | null>(null)`, Signal tạo ra vẫn cần xử lý `null` theo ngữ nghĩa nghiệp vụ. `requireSync` **không tự loại bỏ null** trong miền kiểu; nó chỉ bảo đảm nguồn phát đồng bộ khi subscribe.

## 12. Trạng thái đăng nhập và bảo vệ dữ liệu khi đổi phiên

Với dữ liệu tài khoản, khởi tạo `signal<User | null>(null)` đôi khi không đủ: `null` có thể được hiểu là chưa đăng nhập, trong khi ứng dụng mới khởi động **chưa biết phiên có hợp lệ hay không**. Một union state giúp UI không vội hiển thị dữ liệu của người trước hoặc kết luận sai.

~~~typescript
import { Injectable, signal } from '@angular/core';

interface User {
  id: string;
  displayName: string;
}

type SessionState =
  | { status: 'checking' }
  | { status: 'signedOut' }
  | { status: 'signedIn'; user: User }
  | { status: 'error'; message: string };

@Injectable({ providedIn: 'root' })
export class SessionUiState {
  private readonly stateWritable = signal<SessionState>({
    status: 'checking',
  });

  readonly state = this.stateWritable.asReadonly();

  markSignedOut(): void {
    // Loại bỏ dữ liệu người trước khỏi state hiện tại.
    this.stateWritable.set({ status: 'signedOut' });
  }

  markSignedIn(user: User): void {
    this.stateWritable.set({
      status: 'signedIn',
      user: { ...user },
    });
  }

  beginChecking(): void {
    this.stateWritable.set({ status: 'checking' });
  }
}
~~~

Trong dự án thật, việc chuyển `signedIn` chỉ được phép khi auth layer xác nhận người dùng tin cậy. Không dùng một object từ query parameter làm chứng cứ xác thực. Nếu request từ phiên cũ trả về **sau logout**, phải dùng chính sách hủy như `switchMap` và/hoặc kiểm tra session epoch trước khi ghi state; reset Signal không tự chặn một callback đến muộn.

**Một điều kiện bắt buộc về quyền riêng tư:** dữ liệu cá nhân của tài khoản A không được giữ trong một singleton Signal để hiển thị cho B sau khi A đăng xuất. Điều này liên quan trực tiếp đến giá trị khởi tạo khi bắt đầu **phiên mới**: không tái sử dụng state `signedIn(A)` làm seed cho UI của B.

## 13. NgRx và SignalStore: khởi tạo state ở một chủ sở hữu rõ ràng

Khi state chia sẻ nhiều tính năng và có luồng cập nhật phức tạp, NgRx Store hoặc NgRx SignalStore có thể giúp quy định rõ cách chuyển trạng thái. Dù dùng công cụ nào, vấn đề kiểu dữ liệu vẫn còn:

- State khởi tạo phải có nghĩa: `idle`, `checking` hay một dữ liệu thật đã biết.
- Action/Method cập nhật từ `loading` sang `success/error`, không lấp dữ liệu chưa biết bằng giá trị giả.
- Selector hoặc computed đưa ra dữ liệu suy ra; reducer/method mới là nơi đổi state.
- Khi logout/đổi workspace, các private state cần reset; kết quả bất đồng bộ cũ phải được ngăn commit.

Ví dụ một reducer NgRx đơn giản cho danh sách sản phẩm:

~~~typescript
import {
  createActionGroup,
  createReducer,
  emptyProps,
  on,
  props,
} from '@ngrx/store';

interface Product {
  id: number;
  name: string;
}

type ProductState =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'success'; items: readonly Product[] }
  | { status: 'error'; message: string };

export const ProductsActions = createActionGroup({
  source: 'Products',
  events: {
    'Load Requested': emptyProps(),
    'Load Succeeded': props<{ items: Product[] }>(),
    'Load Failed': props<{ message: string }>(),
    'Cleared': emptyProps(),
  },
});

const initialState: ProductState = { status: 'idle' };

export const productReducer = createReducer(
  initialState,
  on(ProductsActions.loadRequested, () => ({
    status: 'loading' as const,
  })),
  on(ProductsActions.loadSucceeded, (_state, { items }) => ({
    status: 'success' as const,
    items,
  })),
  on(ProductsActions.loadFailed, (_state, { message }) => ({
    status: 'error' as const,
    message,
  })),
  on(ProductsActions.cleared, () => initialState)
);
~~~

Ở ví dụ này, `success` với `items: []` vẫn là một trạng thái **đã tải thành công nhưng không có phần tử**. Nếu UI muốn nhánh `empty` độc lập, reducer có thể kiểm tra `items.length === 0` và chuyển sang `empty`; cần sửa union tương ứng, không chỉ thêm chuỗi trạng thái mà quên khai báo kiểu.

Với `Store.selectSignal(selector)`, Angular component có thể đọc state hiện tại từ Store dưới dạng Signal. Với `@ngrx/signals` SignalStore, cấu trúc tương tự được biểu diễn bằng state và computed methods. **Việc đổi thư viện không xóa bỏ yêu cầu xác định giá trị ban đầu và các trạng thái hợp lệ.** Tránh giữ một Store, một BehaviorSubject và một writable Signal song song mà cả ba tự cập nhật cùng một dữ liệu.

## 14. Phân biệt kiểu compile-time và dữ liệu runtime

TypeScript kiểm tra kiểu **tại thời điểm phát triển/biên dịch**, còn server trả dữ liệu **tại runtime**. Một cast `as Product[]` hoặc annotation `http.get<Product[]>()` không tự biến response bất kỳ thành một mảng đúng cấu trúc.

~~~typescript
interface Product {
  id: number;
  name: string;
}

function isProduct(value: unknown): value is Product {
  if (typeof value !== 'object' || value === null) {
    return false;
  }

  const candidate = value as Record<string, unknown>;

  return typeof candidate.id === 'number'
    && typeof candidate.name === 'string';
}

function isProductArray(value: unknown): value is Product[] {
  return Array.isArray(value) && value.every(isProduct);
}

const response: unknown = [
  { id: 1, name: 'Angular' },
];

if (isProductArray(response)) {
  console.log(response[0]?.name);
} else {
  console.error('Response không đúng Product[]');
}
~~~

Khi API có hợp đồng ổn định và client/server cùng được kiểm soát, có thể dựa nhiều hơn vào DTO typed. Với dữ liệu không tin cậy hoặc cần bảo vệ chặt chẽ, validate bằng cơ chế runtime phù hợp trước khi đưa vào state `success`.

### nullish coalescing khác logical OR

Khi lựa chọn fallback, cần phân biệt `??` và `||`:

~~~typescript
const zero: number | null = 0;
const disabled: boolean | undefined = false;

// ?? chỉ thay thế null hoặc undefined:
console.log(zero ?? 10);     // 0.
console.log(disabled ?? true); // false.

// || còn coi 0, false và chuỗi rỗng là falsy:
console.log(zero || 10);       // 10, có thể sai nghiệp vụ.
console.log(disabled || true); // true, có thể sai nghiệp vụ.
~~~

`??` có ích khi giá trị 0/false là thật; nhưng **nó cũng không cho biết lý do dữ liệu vắng mặt**. Nếu cần phân biệt idle/loading/error/notFound, hãy dùng union state thay vì chỉ một phép fallback.

## 15. Kiểm thử chuyển đổi state và giá trị ban đầu

Kiểm thử nên tập trung vào các trường hợp **đọc ngay khi khởi tạo** và **chuyển trạng thái sau khi có dữ liệu**, không chỉ kiểm tra UI sau khi request đã hoàn tất.

### 15.1. Signal đọc đồng bộ và computed phân biệt 0 với chưa biết

~~~typescript
import { computed, signal } from '@angular/core';

describe('typed signals', () => {
  it('khởi tạo bằng idle thay vì ngầm định mảng rỗng', () => {
    type State =
      | { status: 'idle' }
      | { status: 'loading' }
      | { status: 'success'; items: number[] }
      | { status: 'error'; message: string };

    const state = signal<State>({ status: 'idle' });
    const count = computed(() => {
      const current = state();

      return current.status === 'success'
        ? current.items.length
        : null;
    });

    expect(state()).toEqual({ status: 'idle' });
    expect(count()).toBeNull();

    state.set({ status: 'loading' });
    expect(count()).toBeNull();

    state.set({ status: 'success', items: [] });
    expect(count()).toBe(0); // 0 khác null.

    state.set({ status: 'success', items: [1, 2] });
    expect(count()).toBe(2);

    state.set({ status: 'error', message: 'API lỗi' });
    expect(count()).toBeNull();
  });

  it('giữ false và 0 là các giá trị hợp lệ', () => {
    const enabled = signal<boolean | null>(false);
    const quantity = signal<number | null>(0);

    expect(enabled()).toBe(false);
    expect(quantity()).toBe(0);
    expect(quantity() ?? 99).toBe(0);
  });
});
~~~

### 15.2. toSignal: giá trị chưa có và requireSync

`toSignal` cần injection context khi sử dụng chế độ dọn dẹp mặc định. `TestBed.runInInjectionContext(...)` cho phép tạo Signal từ Observable trong một ngữ cảnh Angular hợp lệ.

~~~typescript
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';
import { BehaviorSubject, Subject } from 'rxjs';

describe('toSignal initial emission', () => {
  it('dùng initialValue trước emission của Subject', () => {
    const source = new Subject<number>();

    const value = TestBed.runInInjectionContext(() =>
      toSignal(source, { initialValue: -1 })
    );

    expect(value()).toBe(-1);
    source.next(5);
    expect(value()).toBe(5);

    source.complete();
  });

  it('BehaviorSubject đáp ứng requireSync', () => {
    const source = new BehaviorSubject<number>(0);

    const current = TestBed.runInInjectionContext(() =>
      toSignal(source, { requireSync: true })
    );

    expect(current()).toBe(0);

    source.next(3);
    expect(current()).toBe(3);

    source.complete();
  });
});
~~~

Ở đây `-1` chỉ là seed minh họa cho test của API. Trong sản phẩm thật, nếu `-1` không có ý nghĩa, không nên dùng nó thay cho một union `idle/loading`. Điều cần kiểm tra là **mỗi seed được hiểu nhất quán** với kiểu/UX đã chọn.

### 15.3. HTTP testing: chưa trả response không phải empty

Với `HttpTestingController`, một bài test tích hợp có thể:

1. Tạo component/facade và xác nhận state ban đầu là `idle`.
2. Thay từ khóa, cho timer debounce đi qua bằng công cụ kiểm soát thời gian phù hợp.
3. Khi request còn pending, xác nhận state là `loading`, **chưa phải `empty`**.
4. `flush([])` để mô phỏng HTTP 200 trả mảng rỗng, xác nhận state chuyển thành `empty`.
5. Cho một request khác trả một mảng sản phẩm, xác nhận `success` có đúng items.
6. `flush(..., {status: 500, statusText: 'Server Error'})` hoặc giả lập lỗi thích hợp, xác nhận `error` và kiểm tra luồng còn dùng được khi người dùng thử lại.
7. Phát một truy vấn mới khi request trước chưa hoàn tất và xác minh request cũ bị hủy/theo dõi đúng chính sách `switchMap`.

Khi test thực tế, Angular `provideHttpClient()` được khai báo trước `provideHttpClientTesting()`; cần dọn fixture/subscription và `verify()` các request theo quy tắc HTTP testing. Không lấy thời điểm thực của mạng làm tiêu chí duy nhất trong unit test.

## 16. Các lỗi thường gặp khi khởi tạo và dùng Signal

| Triệu chứng | Nguyên nhân | Hướng xử lý |
|---|---|---|
| `user.set(userObject)` báo lỗi TypeScript | Khởi tạo bằng `signal(null)`, kiểu quá hẹp | Khai báo `signal<User \| null>(null)` hoặc union state |
| Không thêm được object vào mảng Signal | `signal([])` suy luận kiểu phần tử không như dự kiến | Khai báo `signal<Product[]>([])` |
| API chưa trả nhưng UI hiển thị “Không có sản phẩm” | Seed `[]` bị hiểu như response rỗng | Dùng `idle/loading/empty/success/error` |
| Phiên chưa được kiểm tra nhưng UI báo đã đăng xuất | `isAuthenticated = signal(false)` | Dùng `checking/signedIn/signedOut` |
| Bộ đếm hợp lệ bằng 0 bị coi là chưa có dữ liệu | Kiểm tra truthiness | Kiểm tra `null/undefined` tường minh |
| Cờ `false` bị thay thành `true` bởi fallback | Dùng `||` thay vì `??` | Dùng `??` khi chỉ muốn fallback nullish |
| `computed`/template không cập nhật sau sửa mảng | Đột biến dữ liệu giữ cùng tham chiếu | Tạo object/mảng mới |
| `toSignal(http$)` trả `undefined` lúc đầu | HTTP chưa phát emission | Xử lý `undefined` hoặc cấp trạng thái ban đầu hợp lệ |
| `toSignal(..., {requireSync:true})` ném lỗi | Nguồn không bảo đảm phát đồng bộ | Dùng `initialValue` hoặc xử lý `undefined` |
| `valueChanges` không cập nhật khi setValue không emit | Gọi `setValue(..., {emitEvent:false})` | Thống nhất hợp đồng phát của nguồn dữ liệu |
| API trả lỗi khiến đọc Signal ném lỗi | Observable `error` chưa chuyển thành dữ liệu trạng thái | Dùng `catchError` để đưa lỗi thành `LoadState` |
| Signal chứa dữ liệu A sau khi A đăng xuất | Root state không reset hoặc response cũ về muộn | Reset theo phiên, hủy/kiểm tra scope trước commit |
| Nhiều request HTTP giống nhau | Tạo `toSignal` lặp hoặc nhiều subscribe vào cold Observable | Tạo một lần và thiết kế chia sẻ/cache có ranh giới |
| Object được cast đúng kiểu nhưng runtime sai | Chỉ có type annotation, không validate dữ liệu thực | Kiểm tra hợp đồng API và validate khi cần |

## 17. Bài thực hành: thiết kế state cho trang quản lý đơn hàng

Một ứng dụng Angular có ba khu vực độc lập:

- **Danh sách đơn hàng:** gọi `GET /api/orders`. Khi mới vào trang chưa gửi request; sau đó có thể đang tải, thành công với mảng rỗng, thành công với đơn hàng hoặc lỗi.
- **Bộ lọc:** người dùng chọn `'all' | 'open' | 'closed'`; mặc định `'all'` và có thể đổi bất kỳ lúc nào.
- **Phiên đăng nhập:** khi ứng dụng khởi động chưa biết đã đăng nhập hay chưa; sau kiểm tra có thể có người dùng hoặc không. Khi đăng xuất, dữ liệu riêng tư phải được xóa và request từ phiên cũ không được ghi vào màn hình.

Giả sử kiểu dữ liệu:

~~~typescript
interface Order {
  id: string;
  status: 'open' | 'closed';
  amount: number;
}

interface User {
  id: string;
  displayName: string;
}
~~~

**Yêu cầu:**

1. Viết kiểu `OrderListState` có các trạng thái `idle`, `loading`, `empty`, `success` và `error`. Chỉ nhánh `success` có danh sách khác rỗng theo hợp đồng nghiệp vụ.
2. Tạo Signal cho bộ lọc. Có cần dùng `null` để biểu diễn giá trị ban đầu không? Vì sao?
3. Tạo state phiên với `checking`, `signedOut` và `signedIn`. Vì sao `signal<User | null>(null)` có thể chưa đủ?
4. Nếu HTTP trả `[]`, kết quả là `empty` hay `loading`? Nếu HTTP chưa trả gì, kết quả là gì?
5. Viết một `computed` trả số đơn `number | null`, trong đó `null` nghĩa là **chưa có kết luận**, còn `0` là đã xác nhận rỗng.
6. Với `HttpClient.get<Order[]>()` chuyển qua `toSignal`, bạn nên chọn `initialValue` nào? Khi nào `requireSync: true` sẽ sai?
7. Khi người dùng đổi filter nhanh, bạn có nên dùng `switchMap` cho request mới nhất hay `concatMap` để xếp mọi request cũ? Giải thích theo mục tiêu nghiệp vụ.
8. Thiết kế test cho trạng thái ban đầu, HTTP mảng rỗng, HTTP lỗi, và logout giữa chừng.

### Gợi ý tự đối chiếu

1. Có thể dùng union:

   ~~~typescript
   type OrderListState =
     | { status: 'idle' }
     | { status: 'loading' }
     | { status: 'empty' }
     | { status: 'success'; items: readonly Order[] }
     | { status: 'error'; message: string };
   ~~~

   Nếu invariant “success chỉ chứa mảng khác rỗng” là quan trọng, code xử lý response phải kiểm tra `items.length > 0` trước khi tạo nhánh `success`; TypeScript `Order[]` không tự chứng minh điều đó. Có thể bổ sung kiểu tuple không rỗng hoặc validation nếu nghiệp vụ thực sự cần enforce ở cấp kiểu.

2. `const filter = signal<'all' | 'open' | 'closed'>('all')` là hợp lý vì `'all'` là giá trị ban đầu có nghĩa của bộ lọc. Không cần `null`.
3. `checking` thể hiện chưa xác minh phiên, còn `signedOut` là kết luận đã biết. Một `null` duy nhất có thể khiến UI trộn hai giai đoạn.
4. HTTP trả `[]` thành công → `empty`. HTTP còn pending → `loading` nếu request đã bắt đầu; trước request → `idle`.
5. `computed(() => state().status === 'success' ? state().items.length : state().status === 'empty' ? 0 : null)` diễn đạt ý định, nhưng nên đọc `const current = state()` một lần để TypeScript narrowing rõ ràng.
6. Dùng `toSignal(sourceState$, { initialValue: { status: 'idle' } as OrderListState })` hoặc trạng thái tải đúng hợp đồng. Không dùng `requireSync: true` cho HTTP thông thường vì nó phát bất đồng bộ.
7. Với tìm kiếm/bộ lọc chỉ cần dữ liệu mới nhất, `switchMap` thường phù hợp; `concatMap` giữ các request cũ và có thể làm kết quả mới bị chậm.
8. Test xác nhận state ban đầu không phải empty, mảng rỗng dẫn tới empty, lỗi thành error; khi logout cần reset state và chặn result phiên cũ. Dùng `HttpTestingController` và kiểm soát thời gian của RxJS để test ổn định.

## 18. Checklist thiết kế Signal trước khi viết component

- [ ] Tôi đang lưu **giá trị hiện tại** hay **quá trình tải dữ liệu**?
- [ ] Seed `0`, `false`, `''` hoặc `[]` có thực sự là dữ liệu đã biết, hay chỉ là “chưa biết”?
- [ ] Kiểu `signal<T>` có đủ rộng cho mọi giá trị hợp lệ về sau không?
- [ ] Có cần phân biệt `idle`, `loading`, `empty`, `success`, `error` không?
- [ ] Nhánh `success` có trường dữ liệu bắt buộc, nhánh `error` có thông báo lỗi phù hợp không?
- [ ] Type narrowing của `computed` và template có dựa trên discriminant `status` không?
- [ ] Các object/mảng được cập nhật bất biến, không sửa tham chiếu tại chỗ không?
- [ ] Consumer có nhận readonly Signal, còn owner giữ quyền cập nhật không?
- [ ] `toSignal` có initialValue hợp nghĩa hoặc nguồn bảo đảm `requireSync` không?
- [ ] HTTP error đã được chuyển thành state nếu UI cần hiển thị thay vì ném khi đọc Signal chưa?
- [ ] Có chọn một nguồn chân lý giữa Signal, BehaviorSubject và NgRx Store không?
- [ ] Khi component/phiên kết thúc, subscription và state cá nhân đã có chính sách teardown/reset chưa?
- [ ] Đã kiểm thử dữ liệu chưa tải, dữ liệu rỗng, lỗi, request cạnh tranh và đăng xuất chưa?

**Điểm cần nhớ:** `signal<T>(initialValue)` buộc bạn chọn một **giá trị hiện tại có kiểu** ngay từ khi tạo. Đừng dùng một giá trị hợp lệ như `[]`, `0`, `false` hoặc `null` để đại diện mơ hồ cho mọi trường hợp chưa biết. Với dữ liệu bất đồng bộ, mô hình hóa trạng thái đúng nghĩa bằng union như `idle/loading/success/error`, thêm `empty` khi nghiệp vụ cần phân biệt dữ liệu rỗng đã được xác nhận. Angular Signals quản lý state đồng bộ; RxJS quản lý nhịp sự kiện và I/O; NgRx giúp tổ chức quyền sở hữu, nhưng **kiểu dữ liệu và state ban đầu vẫn phải được thiết kế chính xác**.

### Tài liệu tham khảo

- [Angular — Signals](https://angular.dev/guide/signals)
- [Angular — Signal API](https://angular.dev/api/core/Signal)
- [Angular — WritableSignal API](https://angular.dev/api/core/WritableSignal)
- [Angular — RxJS interop with Signals](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — toSignal](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — Reactive Forms](https://angular.dev/guide/forms/reactive-forms)
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests)
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing)
- [TypeScript — Narrowing](https://www.typescriptlang.org/docs/handbook/2/narrowing.html)
- [TypeScript — Unions and intersections](https://www.typescriptlang.org/docs/handbook/unions-and-intersections.html)
- [RxJS — BehaviorSubject](https://rxjs.dev/api/index/class/BehaviorSubject)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [NgRx — Store](https://ngrx.io/guide/store)
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store)


