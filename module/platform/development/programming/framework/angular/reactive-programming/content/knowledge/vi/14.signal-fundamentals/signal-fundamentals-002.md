# Cập nhật bằng set, update và nguyên tắc bất biến

Angular Signals cho phép biểu diễn **trạng thái hiện tại** dưới dạng một giá trị mà Angular có thể theo dõi khi được đọc. Để thay đổi trạng thái của một `WritableSignal`, hai thao tác nền tảng là **`set(newValue)`** và **`update(current => newValue)`**. Chúng có vẻ đơn giản, nhưng khi state là object, array hoặc cấu trúc lồng nhau, cách cập nhật sai có thể khiến `computed`, component `OnPush` hoặc các thành phần tiêu thụ khác không nhận biết thay đổi.

Nguyên tắc quan trọng nhất: **thay giá trị Signal thông qua API cập nhật và tạo tham chiếu mới cho phần cấu trúc đã thay đổi**. Không nên sửa trực tiếp object hoặc array đang được Signal giữ rồi mong hệ thống tự hiểu rằng dữ liệu đã đổi.

Bài học thuộc chương **Signals** của module **ANGULAR_REACTIVE_PROGRAMMING**. Trọng tâm là cập nhật trạng thái đồng bộ một cách dễ dự đoán; sau đó đặt Signals đúng vai trò khi kết hợp **RxJS** cho công việc bất đồng bộ, **NgRx** cho state có quy ước tập trung, và kiểm thử chuyển trạng thái.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **Signal đọc được** với **WritableSignal**, đọc giá trị bằng `count()` và cập nhật bằng `set`/`update`.
- Chọn `set` khi biết giá trị đích, `update` khi giá trị tiếp theo phụ thuộc **giá trị hiện tại**.
- Giải thích cơ chế so sánh mặc định theo `Object.is` và tại sao **mutate tại chỗ** có thể không kích hoạt cập nhật phụ thuộc.
- Viết cập nhật bất biến cho **object**, **array**, **phần tử trong array**, **object lồng nhau**, **Map** và **Set**.
- Thiết kế feature state có API cập nhật rõ, đọc qua `asReadonly()` và suy diễn bằng `computed`.
- Tránh snapshot cũ trong callback bất đồng bộ, side effect trong updater, state suy diễn bị nhân bản và cập nhật ngoài ý muốn.
- Kiểm thử `set`/`update`, `computed`, danh sách không đổi tham chiếu khi không thay đổi và giao diện Angular.

## 1. Một Signal là gì?

Signal là một **wrapper phản ứng** quanh giá trị hiện tại. Giá trị được đọc bằng cách **gọi Signal như một hàm**:

~~~ts
import { signal } from '@angular/core';

const count = signal(0);

console.log(count()); // 0

count.set(5);
console.log(count()); // 5

count.update(current => current + 1);
console.log(count()); // 6
~~~

`signal(0)` tạo ra một `WritableSignal<number>`. Bên đọc dùng `count()` để lấy số, còn bên sở hữu trạng thái có quyền dùng `set` và `update` để viết giá trị tiếp theo.

**Đừng nhầm:**

~~~ts
const current = count(); // Đây là snapshot number tại thời điểm đọc.

count.set(10);

console.log(current); // Vẫn là 6.
console.log(count()); // 10.
~~~

Biến `current` chỉ là **giá trị đã đọc**, không phải một đường dẫn tự cập nhật khi Signal đổi. Khi một `computed` hoặc template Angular đọc `count()` trong ngữ cảnh phản ứng, Angular mới có thể theo dõi dependency ấy và cập nhật khi Signal phát thông báo thay đổi.

### 1.1. Signal, WritableSignal và derived state

~~~ts
import {
  Signal,
  WritableSignal,
  computed,
  signal,
} from '@angular/core';

const quantity: WritableSignal<number> = signal(2);

const doubled: Signal<number> = computed(
  () => quantity() * 2,
);

console.log(doubled()); // 4

quantity.set(3);
console.log(doubled()); // 6
~~~

`computed` là **Signal chỉ đọc và suy diễn từ dependency**. Bạn không gọi `doubled.set(10)`; muốn thay đổi kết quả, hãy thay đổi nguồn `quantity` hoặc công thức suy diễn theo nghiệp vụ.

Một bảng phân biệt:

| Khái niệm | Câu hỏi trả lời | Cách dùng |
| --- | --- | --- |
| `signal(initial)` | Giá trị state nào được sở hữu và có thể thay? | Tạo `WritableSignal` |
| `value()` | Giá trị hiện tại là gì? | Đọc trong TypeScript, template hoặc `computed` |
| `value.set(next)` | Tôi biết trạng thái đích chính xác là gì? | Thay thế giá trị |
| `value.update(current => next)` | Trạng thái mới phụ thuộc trạng thái đang có thế nào? | Cập nhật hàm từ state hiện tại |
| `computed(() => expression)` | Có thể suy ra giá trị từ state khác không? | Đọc state dẫn xuất, không tự ghi |
| `effect(...)` | Khi dependency đổi, cần chạy side effect nào? | Cân nhắc kỹ vòng đời và side effect, không dùng làm kho copy state |

## 2. `set`: thay giá trị bằng một giá trị đích

`set` phù hợp khi bạn **đã biết giá trị mới** mà không cần tính nó từ state cũ:

~~~ts
import { signal } from '@angular/core';

const selectedTab = signal<'overview' | 'details'>('overview');
const query = signal('');

selectedTab.set('details');
query.set('angular');

console.log(selectedTab()); // details
console.log(query());       // angular
~~~

Một vài tình huống thường dùng:

- Người dùng chọn một option cụ thể.
- Reset form state về giá trị khởi tạo.
- Chuyển `loading` sang `success` hoặc `error` bằng một object state mới.
- Nhận một snapshot đã được xác định từ API rồi thay state hiện tại, khi quy tắc nghiệp vụ thực sự là **replace**.

~~~ts
type LoadState =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'success'; items: readonly string[] }
  | { kind: 'error'; message: string };

const state = signal<LoadState>({ kind: 'idle' });

state.set({ kind: 'loading' });
state.set({ kind: 'success', items: ['RxJS', 'Signals'] });
~~~

Dùng **discriminated union** cho state giúp tránh các tổ hợp mâu thuẫn như `isLoading = true` đồng thời `hasError = true`; đồng thời template Angular có thể phân nhánh rõ ràng bằng `@switch`.

### 2.1. `set` vẫn có thể tính từ snapshot, nhưng cần cẩn thận

~~~ts
const counter = signal(0);

counter.set(counter() + 1);
~~~

Đây là code hợp lệ: tại thời điểm chạy, đọc `counter()` rồi set giá trị mới. Tuy nhiên, cách viết này tách **lúc lấy snapshot** khỏi **lúc cập nhật**. Khi thao tác phức tạp hơn hoặc được dùng qua ranh giới bất đồng bộ, snapshot có thể đã cũ.

Nếu ý định là **“tăng một từ giá trị mới nhất khi thao tác được thực hiện”**, `update` mô tả đúng hơn:

~~~ts
counter.update(current => current + 1);
~~~

## 3. `update`: tính giá trị tiếp theo từ trạng thái hiện tại

`update` nhận một hàm có tham số là giá trị hiện tại của Signal và **phải trả về giá trị mới**:

~~~ts
import { signal } from '@angular/core';

const counter = signal(10);

counter.update(current => current + 5);
console.log(counter()); // 15

counter.update(current => Math.max(0, current - 3));
console.log(counter()); // 12
~~~

Hàm `update` được chạy **đồng bộ khi gọi `update`**. Nó không phải một hàng đợi command bất đồng bộ và không tự bảo đảm thứ tự thao tác với server.

### 3.1. Khi nào nên ưu tiên `update`?

| Yêu cầu | Gợi ý | Lý do |
| --- | --- | --- |
| Chọn tab `details` | `tab.set('details')` | Giá trị đích đã biết |
| Reset bộ đếm về 0 | `counter.set(0)` | Không cần đọc state cũ |
| Tăng số lượt nhấn | `counter.update(v => v + 1)` | Phụ thuộc giá trị mới nhất |
| Bật/tắt trạng thái | `open.update(v => !v)` | Phụ thuộc trạng thái hiện tại |
| Thêm một item vào danh sách | `items.update(list => [...list, item])` | Cần state cũ và mảng mới |
| Đổi một thuộc tính object | `profile.update(p => ({ ...p, name }))` | Giữ các thuộc tính không đổi |
| Tính tổng từ danh sách | `computed(() => ...)` | Đây là dữ liệu suy diễn, không phải state độc lập |

### 3.2. Updater nên là hàm thuần

Một updater tốt chỉ **đọc current**, tính và **trả next**:

~~~ts
const total = signal(0);

// Dễ dự đoán và dễ kiểm thử.
total.update(current => current + 1);
~~~

Tránh đặt HTTP, router navigation, timer hoặc cập nhật một Signal khác vào updater:

~~~ts
// Không nên viết kiểu này:
total.update(current => {
  sendAnalyticsEvent(); // Side effect bị trộn vào logic state.
  return current + 1;
});
~~~

Điều này khiến logic state khó kiểm thử và khó tái sử dụng. Hãy tách tác động phụ tại service/handler/effect có quyền sở hữu rõ, còn updater dùng để tạo **giá trị state kế tiếp**. Khi có một event nghiệp vụ cần xử lý mọi lần, event stream RxJS hoặc action NgRx có hợp đồng riêng phù hợp hơn việc giấu event trong một phép cập nhật state.

### 3.3. Cập nhật không đổi thì nên trả lại giá trị cũ

~~~ts
interface Item {
  id: string;
  label: string;
}

const items = signal<readonly Item[]>([
  { id: 'a', label: 'A' },
]);

function removeItem(id: string): void {
  items.update(current => {
    const exists = current.some(item => item.id === id);
    return exists
      ? current.filter(item => item.id !== id)
      : current;
  });
}

const before = items();
removeItem('missing');
console.log(items() === before); // true
~~~

Nếu không có item nào để xóa, trả về **chính tham chiếu mảng cũ** giúp tránh tạo ra một lần thay đổi không cần thiết. Ngược lại, nếu thật sự có thay đổi, `filter` tạo một mảng mới để Signal nhận biết.

## 4. Quy tắc so sánh mặc định: `Object.is` và identity

Theo mặc định, Angular Signals dùng cơ chế so sánh **`Object.is`** để xác định giá trị mới có khác giá trị trước hay không. Với primitive, điều này thường giống việc so sánh giá trị. Với object/array, điều quan trọng là **identity — tham chiếu object**, không phải nội dung bên trong.

~~~ts
import { signal } from '@angular/core';

const name = signal('Mai');

name.set('Mai'); // Object.is('Mai', 'Mai') === true.
name.set('Linh');

const person = signal({ name: 'Mai' });
const first = person();

person.set(first);             // Cùng object reference.
person.set({ name: 'Mai' });   // Object mới, dù nội dung tương tự.
~~~

**Ý nghĩa:**

- `person.set(first)` với **cùng object** không cung cấp một giá trị khác theo phép so sánh mặc định.
- `person.set({ name: 'Mai' })` tạo **tham chiếu mới**, nên có thể báo cho các consumer phụ thuộc dù nội dung nhìn bằng mắt vẫn giống.
- Không có cơ chế **tự quan sát mọi property** bên trong object. Angular không tự biết bạn đã gán `person().name = 'Linh'`.
- Với số, `Object.is(NaN, NaN)` là true và `Object.is(-0, 0)` là false; khi dùng custom equality, hãy nhận thức chính sách so sánh có thể ảnh hưởng notification.

### 4.1. Tại sao mutate tại chỗ là lỗi khó thấy?

~~~ts
import { computed, signal } from '@angular/core';

const cart = signal([
  { id: 'book', quantity: 1 },
]);

const totalQuantity = computed(() =>
  cart().reduce((sum, item) => sum + item.quantity, 0),
);

console.log(totalQuantity()); // 1; computed được tính và cache.

// Sai: thay đổi object con trực tiếp.
cart()[0].quantity = 3;

console.log(cart()[0].quantity); // 3: object thật đã bị sửa.
console.log(totalQuantity());    // Có thể vẫn là 1: không có tín hiệu thay đổi.
~~~

Ở đây, **giá trị bên trong object đã bị mutate**, nhưng `cart` không được cập nhật bằng một tham chiếu mới và không phát tín hiệu thay đổi. `computed` có thể tiếp tục sử dụng kết quả đã cache, template phụ thuộc vào `cart` có thể không được đánh dấu cần cập nhật.

Một lệnh `cart.set(cart())` cũng không giải quyết bản chất vấn đề vì đó vẫn là **cùng tham chiếu mảng**.

**Cách đúng:** tạo mảng mới và phần tử mới cho item thay đổi:

~~~ts
cart.update(current =>
  current.map(item =>
    item.id === 'book'
      ? { ...item, quantity: 3 }
      : item,
  ),
);

console.log(totalQuantity()); // 3.
~~~

`map` tạo mảng mới; object của item `book` cũng được tạo mới. Những item không thay đổi được phép **giữ nguyên tham chiếu** để tận dụng structural sharing.

### 4.2. Đừng trông chờ `set([...old])` sau mutation như một thói quen

Một cách “chữa cháy” thường thấy:

~~~ts
const current = cart();
current[0].quantity = 5; // Đã mutate state đang được chia sẻ.
cart.set([...current]);   // Tạo mảng mới sau khi đã sửa object cũ.
~~~

Tham chiếu mảng mới có thể làm các consumer tính lại. Nhưng **object con đã bị sửa từ trước**, nghĩa là một nơi khác đang giữ snapshot `current[0]` cũng bị thay đổi ngoài ý muốn. Điều này phá vỡ tính dự đoán của state, làm khó memoization, history/undo, so sánh before/after và kiểm thử.

Nên tạo **giá trị mới ngay trong updater**, không sửa dữ liệu cũ rồi mới clone vỏ ngoài.

## 5. Cập nhật object bất biến

Với object một cấp, toán tử spread `...` là công cụ dễ đọc:

~~~ts
import { signal } from '@angular/core';

interface Profile {
  id: string;
  name: string;
  city: string;
  verified: boolean;
}

const profile = signal<Profile>({
  id: 'u-42',
  name: 'Mai',
  city: 'Hà Nội',
  verified: false,
});

profile.update(current => ({
  ...current,
  city: 'Đà Nẵng',
}));

console.log(profile());
// { id: 'u-42', name: 'Mai', city: 'Đà Nẵng', verified: false }
~~~

`...current` copy các property cấp đầu; sau đó `city` ghi đè lên bản sao. Object cũ không bị sửa. Điều này phù hợp với mục tiêu **mỗi giá trị state đã quan sát là một snapshot logic riêng**.

### 5.1. Cập nhật hai trường đồng thời

~~~ts
profile.update(current => ({
  ...current,
  name: current.name.trim(),
  verified: true,
}));
~~~

Nên tính các field liên quan trong **một lần update** nếu đó là một chuyển trạng thái thống nhất. Không phải vì mỗi `set`/`update` lúc nào cũng render ngay một lần; Angular có thể lên lịch và gom cập nhật giao diện. Lợi ích chính là **một phép biến đổi state rõ ràng**, tránh các trạng thái trung gian không hợp lệ.

### 5.2. Cập nhật object lồng nhau

~~~ts
interface Preferences {
  theme: 'light' | 'dark';
  notifications: {
    email: boolean;
    push: boolean;
  };
}

interface UserState {
  id: string;
  preferences: Preferences;
}

const user = signal<UserState>({
  id: 'u-42',
  preferences: {
    theme: 'light',
    notifications: {
      email: true,
      push: false,
    },
  },
});

user.update(current => ({
  ...current,
  preferences: {
    ...current.preferences,
    notifications: {
      ...current.preferences.notifications,
      push: true,
    },
  },
}));
~~~

Các tầng có dữ liệu **thực sự được thay đổi** đều cần tham chiếu mới: `user`, `preferences`, `notifications`. Thuộc tính khác được giữ lại qua spread.

Sơ đồ:

~~~mermaid
flowchart LR
  A[UserState cũ] --> B[preferences cũ]
  B --> C[notifications cũ]
  A2[UserState mới] --> B2[preferences mới]
  B2 --> C2[notifications mới]
  C2 --> D[push = true]
~~~

**Spread là sao chép nông**, không phải deep clone. Nếu chỉ copy object ngoài cùng nhưng mutate object sâu bên trong, vẫn có nguy cơ chia sẻ mutable reference giữa state trước và sau.

### 5.3. Không phải lúc nào cũng cần deep clone toàn bộ

Nếu chỉ đổi `push`, không cần clone dữ liệu lớn ở nhánh hoàn toàn không thay đổi. Giữ lại tham chiếu của các nhánh bất biến là **structural sharing**:

~~~ts
interface DashboardState {
  profile: Profile;
  stats: { views: number; likes: number };
}

const dashboard = signal<DashboardState>({
  profile: {
    id: 'u-42',
    name: 'Mai',
    city: 'Hà Nội',
    verified: false,
  },
  stats: { views: 0, likes: 0 },
});

dashboard.update(current => ({
  ...current,
  stats: {
    ...current.stats,
    likes: current.stats.likes + 1,
  },
}));

// current.profile được tái sử dụng: nhánh này không đổi.
~~~

Sao chép nông theo từng tầng bị thay đổi là cách thực dụng. Thư viện hỗ trợ immutable update như Immer có thể giảm độ dài mã nếu dự án chọn dùng, nhưng phải hiểu quy tắc **kết quả trả về phải là state mới** và không gây mutation ngoài ý muốn; bài này không yêu cầu thêm thư viện.

## 6. Cập nhật array: thêm, xóa, sửa, sắp xếp

Mảng trong JavaScript có nhiều method **thay đổi tại chỗ** như `push`, `splice`, `sort`, `reverse`. Khi mảng được Signal giữ, gọi trực tiếp các method đó trên `items()` là nguồn lỗi phổ biến.

~~~ts
const items = signal(['A', 'B']);

// Sai: mutate mảng mà Signal đang giữ.
items().push('C');
items().sort();
~~~

Thay bằng các phép tạo mảng mới:

~~~ts
const items = signal<readonly string[]>(['A', 'B']);

// Thêm:
items.update(current => [...current, 'C']);

// Xóa:
items.update(current =>
  current.filter(value => value !== 'A'),
);

// Thay một phần tử:
items.update(current =>
  current.map(value => value === 'B' ? 'B2' : value),
);

// Sắp xếp, không sửa mảng nguồn:
items.update(current =>
  [...current].sort((a, b) => a.localeCompare(b)),
);
~~~

Khai báo kiểu `readonly string[]` giúp TypeScript cảnh báo nếu code cố gọi `push` trên giá trị đang được giữ. Nhưng `readonly` chỉ là **bảo vệ ở thời điểm biên dịch**, không đóng băng mảng ở runtime.

### 6.1. Danh sách object: thay đúng phần tử, không mutate object cũ

~~~ts
interface Todo {
  readonly id: string;
  readonly title: string;
  readonly done: boolean;
}

const todos = signal<readonly Todo[]>([
  { id: 't1', title: 'Học Signals', done: false },
  { id: 't2', title: 'Luyện RxJS', done: false },
]);

function toggleTodo(id: string): void {
  todos.update(current =>
    current.map(todo =>
      todo.id === id
        ? { ...todo, done: !todo.done }
        : todo,
    ),
  );
}
~~~

Khi gọi `toggleTodo('t1')`, Angular thấy mảng mới và `computed` phụ thuộc danh sách sẽ được làm mất hiệu lực cache. Item `t2` không đổi nên giữ cùng tham chiếu object, không cần clone.

Nếu không tìm thấy id, code trên vẫn tạo mảng mới dù nội dung không đổi. Để tránh notification không cần thiết, có thể chủ động kiểm tra:

~~~ts
function toggleTodoIfExists(id: string): void {
  todos.update(current => {
    const found = current.some(todo => todo.id === id);
    if (!found) return current;

    return current.map(todo =>
      todo.id === id
        ? { ...todo, done: !todo.done }
        : todo,
    );
  });
}
~~~

**Cân bằng:** Đừng tối ưu việc tránh tạo array mới quá sớm nếu nó khiến code phức tạp vô ích. Nhưng khi muốn biểu diễn “không có thay đổi”, **trả lại current** có nghĩa ngữ nghĩa rõ ràng.

### 6.2. Các API array mới không mutate

Trong môi trường JavaScript hiện đại, các method như `toSorted`, `toReversed` và `toSpliced` có thể tạo array mới thay vì sửa mảng hiện tại. Tuy nhiên, việc sử dụng phụ thuộc vào target runtime/polyfill và cấu hình TypeScript của dự án. Biểu thức `[...current].sort(...)` dễ tương thích hơn trong nhiều cấu hình.

### 6.3. Map và Set vẫn cần tạo instance mới

Object container `Map` và `Set` có các method `set`, `delete`, `add` thao tác tại chỗ; Signal không tự biết những thay đổi đó.

~~~ts
import { signal } from '@angular/core';

const selectedIds = signal<ReadonlySet<string>>(
  new Set<string>(),
);

function select(id: string): void {
  selectedIds.update(current => {
    if (current.has(id)) return current;

    const next = new Set(current);
    next.add(id);
    return next;
  });
}

function unselect(id: string): void {
  selectedIds.update(current => {
    if (!current.has(id)) return current;

    const next = new Set(current);
    next.delete(id);
    return next;
  });
}
~~~

Đối với Map:

~~~ts
const prices = signal<ReadonlyMap<string, number>>(
  new Map<string, number>(),
);

function setPrice(productId: string, price: number): void {
  prices.update(current => {
    if (Object.is(current.get(productId), price) &&
        current.has(productId)) {
      return current;
    }

    const next = new Map(current);
    next.set(productId, price);
    return next;
  });
}
~~~

`ReadonlySet` và `ReadonlyMap` giúp hạn chế thao tác mutate qua type public, nhưng không thay việc clone khi cập nhật. Với các object có method mutable đặc biệt (như `Date`), cũng cần hiểu khả năng chia sẻ reference; tạo instance mới nếu trạng thái thời gian thay đổi.

## 7. Ví dụ Angular đầy đủ: state giỏ hàng dùng `set`, `update` và `computed`

Ta xây dựng một store giỏ hàng tại service. Yêu cầu:

1. Người dùng thêm sản phẩm; nếu đã có, tăng số lượng.
2. Có thể tăng, giảm số lượng và xóa item.
3. Không cho số lượng giảm dưới 1; giảm từ 1 sẽ xóa item.
4. Tổng số lượng và tổng tiền luôn được **tính từ danh sách**, không lưu bản sao độc lập.
5. Component chỉ được **đọc state**, mọi cập nhật qua method của store.
6. Mọi lần thay đổi trả array/object mới, không sửa item cũ.

### 7.1. Model và state service

~~~ts
import {
  Injectable,
  computed,
  signal,
} from '@angular/core';

interface Product {
  readonly id: string;
  readonly name: string;
  readonly price: number;
}

interface CartLine {
  readonly productId: string;
  readonly name: string;
  readonly unitPrice: number;
  readonly quantity: number;
}

@Injectable({ providedIn: 'root' })
export class CartStore {
  private readonly lineState = signal<readonly CartLine[]>([]);

  // API chỉ đọc: component không có .set/.update từ reference này.
  readonly lines = this.lineState.asReadonly();

  readonly itemCount = computed(() =>
    this.lines().reduce((sum, line) => sum + line.quantity, 0),
  );

  readonly total = computed(() =>
    this.lines().reduce(
      (sum, line) => sum + line.unitPrice * line.quantity,
      0,
    ),
  );

  add(product: Product): void {
    this.lineState.update(current => {
      const existing = current.some(
        line => line.productId === product.id,
      );

      if (existing) {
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
          unitPrice: product.price,
          quantity: 1,
        },
      ];
    });
  }

  decrease(productId: string): void {
    this.lineState.update(current => {
      const found = current.find(
        line => line.productId === productId,
      );

      if (!found) return current;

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

  remove(productId: string): void {
    this.lineState.update(current => {
      const found = current.some(
        line => line.productId === productId,
      );

      return found
        ? current.filter(line => line.productId !== productId)
        : current;
    });
  }

  clear(): void {
    this.lineState.set([]);
  }
}
~~~

Đây là một feature state service đơn giản. Nếu ứng dụng có **hai giỏ hàng độc lập** ở cùng một màn hình, provider root không phải là scope phù hợp; có thể cấp `CartStore` ở component vỏ của từng giỏ hoặc một feature injector được thiết kế riêng.

### 7.2. Component Angular hiển thị state

~~~ts
import { CurrencyPipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';

@Component({
  selector: 'app-cart',
  standalone: true,
  imports: [CurrencyPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h2>Giỏ hàng</h2>

    <button type="button" (click)="addExample()">
      Thêm sách
    </button>
    <button type="button" (click)="store.clear()">
      Xóa tất cả
    </button>

    <p>Số lượng: {{ store.itemCount() }}</p>
    <p>
      Tổng:
      {{ store.total() | currency:'VND':'symbol':'1.0-0' }}
    </p>

    <ul>
      @for (line of store.lines(); track line.productId) {
        <li>
          {{ line.name }} × {{ line.quantity }}
          <button
            type="button"
            (click)="store.decrease(line.productId)"
          >
            Giảm / xóa
          </button>
          <button
            type="button"
            (click)="store.remove(line.productId)"
          >
            Bỏ sản phẩm
          </button>
        </li>
      } @empty {
        <li>Giỏ hàng trống.</li>
      }
    </ul>
  `,
})
export class CartComponent {
  readonly store = inject(CartStore);

  addExample(): void {
    this.store.add({
      id: 'book-42',
      name: 'Sách Angular',
      price: 120_000,
    });
  }
}
~~~

Khi template đọc `store.lines()`, `store.itemCount()` và `store.total()`, Angular theo dõi các Signal được sử dụng trong view. Khi `lineState` thay đổi, `computed` liên quan bị đánh dấu cần tính lại và component `OnPush` đọc Signal có thể được cập nhật theo cơ chế phản ứng của Angular.

**Không cần `subscribe()` để lấy các giá trị đồng bộ này.** Việc chia sẻ kết quả tính toán nằm ở `computed`, không phải ép tổng tiền thành một Signal viết được rồi đồng bộ thủ công.

### 7.3. Luồng dữ liệu và nguyên tắc một nguồn sự thật

~~~mermaid
flowchart LR
  A[Người dùng bấm Thêm/Giảm/Xóa] --> B[CartStore methods]
  B --> C[lineState.update / set]
  C --> D[lines read-only]
  D --> E[computed itemCount]
  D --> F[computed total]
  D --> G[Angular template]
  E --> G
  F --> G
~~~

**Một nguồn sự thật:** `lineState` là state có quyền ghi; `itemCount` và `total` là dẫn xuất. Không có code kiểu “sau khi add phải nhớ tăng itemCount và cập nhật total bằng tay”, nên tránh lệch giá trị khi thêm những hành động mới.

### 7.4. Vì sao `asReadonly()` chưa phải deep immutability?

`this.lineState.asReadonly()` loại bỏ quyền gọi `set` và `update` khỏi API public theo kiểu Signal. Nhưng nó **không deep-freeze** object được Signal trả về. Nếu một bên dùng ép kiểu hoặc một object lồng nhau vẫn có API mutate, dữ liệu bên trong có thể bị sửa.

Trong ví dụ, `readonly CartLine[]` và các property `readonly` giúp TypeScript cảnh báo một số thao tác sai. Đối với dữ liệu nhận từ SDK/HTTP có object mutable, cần quyết định **ownership**, tạo snapshot bất biến hoặc sử dụng cấu trúc immutable được quy ước trong dự án. Không nên tuyên bố `asReadonly()` đủ để bảo vệ hoàn toàn runtime state khỏi mutation.

## 8. `computed`, dependency và lỗi nhân bản state

`computed` thích hợp để tính giá trị thuần từ các Signal khác:

~~~ts
import { computed, signal } from '@angular/core';

const firstName = signal('Mai');
const lastName = signal('Nguyễn');

const fullName = computed(
  () => firstName() + ' ' + lastName(),
);

console.log(fullName()); // Mai Nguyễn.

firstName.set('Linh');
console.log(fullName()); // Linh Nguyễn.
~~~

`computed` có cơ chế **memoization** và được tính lại khi được đọc sau khi dependency liên quan thay đổi. Các dependency được theo dõi theo **những Signal thực sự được đọc trong lần tính hiện tại**.

Ví dụ dependency động:

~~~ts
const showDetails = signal(false);
const title = signal('Tài liệu Angular');
const description = signal('Học về trạng thái');

const label = computed(() => {
  if (!showDetails()) return title();

  return title() + ': ' + description();
});
~~~

Khi `showDetails()` là false, `description()` không được đọc trong lượt tính đó nên nó không phải dependency của lượt tính hiện tại. Khi bật chi tiết, `description` trở thành dependency. Đây là lý do dependency tracking chính xác hơn việc chỉ suy từ “code có nhắc tới tên biến”.

### 8.1. Tránh ghi dữ liệu suy diễn bằng `effect`

Một anti-pattern:

~~~ts
const quantity = signal(2);
const price = signal(50);
const total = signal(0);

// Không nên chỉ để copy state suy diễn:
effect(() => {
  total.set(quantity() * price());
});
~~~

State `total` có thể bị thiếu nhất quán tạm thời so với `quantity`/`price`, và effect tạo thêm một bước ghi không cần thiết.

Cách trực tiếp hơn:

~~~ts
const total = computed(() => quantity() * price());
~~~

Nếu cần gọi API hoặc ghi analytics khi trạng thái đổi, đó là **side effect**, không phải dẫn xuất. Cân nhắc một effect có cleanup đúng hoặc một luồng sự kiện rõ ràng; đừng dùng effect như cơ chế mặc định để truyền state giữa các Signal.

### 8.2. Signal update không tự chuyển thành “mọi event”

Nếu thực hiện:

~~~ts
const currentPage = signal(1);

currentPage.set(1);
currentPage.set(1);
~~~

Theo equality mặc định, giá trị không đổi thì không tạo state change có ý nghĩa. Nếu hai lần bấm nút “Tải lại trang 1” **đều cần phát request**, phải có **event stream** hoặc callback của handler rõ ràng; không thể coi `set(1)` hai lần là hai command khác nhau.

Phân biệt:

- **State:** “trang đang chọn là 1”.
- **Event:** “người dùng yêu cầu tải lại trang 1 lần này”.

RxJS `Subject`, các operator flatten và NgRx actions có thể biểu diễn event. Signal phù hợp với state hiện tại.

## 9. Cập nhật Signals khi có tác vụ bất đồng bộ

### 9.1. Snapshot cũ qua ranh giới `await`

Đây là lỗi có thể xảy ra khi nhiều tác vụ bất đồng bộ cùng thay đổi một bộ đếm:

~~~ts
import { signal } from '@angular/core';

const completedJobs = signal(0);

async function markDoneIncorrectly(
  work: () => Promise<void>,
): Promise<void> {
  const captured = completedJobs(); // Đọc quá sớm.

  await work();

  completedJobs.set(captured + 1);
}
~~~

Nếu hai lời gọi cùng đọc `captured === 0` rồi chờ hai Promise, cả hai có thể lần lượt `set(1)`. **Mất một lần tăng** dù hai công việc đã hoàn tất.

Cách phù hợp khi ý định là “cộng một vào giá trị hiện tại lúc hoàn thành”:

~~~ts
async function markDone(
  work: () => Promise<void>,
): Promise<void> {
  await work();

  completedJobs.update(current => current + 1);
}
~~~

`update` đọc state mới nhất **tại thời điểm nó chạy**, nên tránh lỗi snapshot cũ trên Signal đó trong ví dụ này. Tuy nhiên, **nó không tạo transaction phân tán**, không bảo đảm thứ tự response HTTP và không tự xử lý race liên quan nhiều nguồn dữ liệu.

### 9.2. HTTP GET: request cũ có thể trả muộn

Giả sử người dùng tìm `angular` rồi nhanh chóng tìm `rxjs`. Nếu hai request độc lập hoàn tất sai thứ tự và đều `set` state kết quả, UI có thể hiển thị danh sách cũ.

Với dữ liệu chỉ cần kết quả mới nhất, có thể tổ chức luồng RxJS:

~~~ts
import {
  Subject,
  catchError,
  map,
  of,
  switchMap,
} from 'rxjs';

type SearchState =
  | { kind: 'loading'; query: string }
  | { kind: 'ready'; query: string; products: Product[] }
  | { kind: 'error'; query: string };

const queries = new Subject<string>();

const searchState$ = queries.pipe(
  switchMap(query =>
    http.get<Product[]>('/api/products', {
      params: { q: query },
    }).pipe(
      map((products): SearchState => ({
        kind: 'ready',
        query,
        products,
      })),
      catchError(() => of<SearchState>({
        kind: 'error',
        query,
      })),
    ),
  ),
);
~~~

Đoạn này minh họa pipeline bên trong service/component đã có `http` và `Product`. Để hiển thị state ở Angular, dùng `toSignal(searchState$, { initialValue: ... })` hoặc `AsyncPipe`; để có loading cho mỗi request, thêm `startWith({kind:'loading', query})` trong inner. `switchMap` quyết định hủy đăng ký request cũ ở client khi query mới đến.

**Không nên giải quyết race chỉ bằng `state.update(...)`.** Một phép cập nhật state thuần không biết request nào đã lỗi thời; cần **quy tắc concurrency** như `switchMap`, request ID hoặc version guard. Với thao tác ghi, hủy ở client không đồng nghĩa rollback server, nên có thể phải dùng `concatMap`/`exhaustMap` và idempotency.

### 9.3. Đừng mutate dữ liệu nhận từ HTTP mà nhiều consumer dùng chung

Khi một service cache response và nhiều component tham chiếu cùng object, mutate object đó trong một component có thể âm thầm ảnh hưởng nơi khác. Cần quy tắc rõ:

1. API/service sở hữu raw response hay state đã chuẩn hóa?
2. Component có được phép viết trực tiếp không?
3. Khi chỉnh sửa, có tạo **snapshot mới** cho state không?
4. Những cập nhật nào cần gửi server, và theo thứ tự nào?

Với state nhỏ, service có Signal private và method `update` là đủ. Với state lớn có nhiều feature thay đổi, có thể cân nhắc NgRx Store để thống nhất hành động, reducer và selector.

## 10. Liên hệ NgRx: reducer cũng dựa trên bất biến

NgRx Store thường cập nhật state bằng **reducer thuần**, nhận state cũ và action rồi trả state mới. Quy tắc bất biến ở reducer giống lý do ta dùng `set`/`update` tạo object mới với Signals.

~~~ts
import { createAction, createReducer, on, props } from '@ngrx/store';

interface CounterState {
  readonly count: number;
}

const incrementBy = createAction(
  '[Counter] Increment By',
  props<{ amount: number }>(),
);

const initialState: CounterState = { count: 0 };

export const counterReducer = createReducer(
  initialState,
  on(incrementBy, (state, { amount }) => ({
    ...state,
    count: state.count + amount,
  })),
);
~~~

Ở đây reducer không mutate `state.count`. Nó trả về object mới với `count` mới. NgRx selectors giữ state hiện tại/derived state; NgRx Effects quản lý side effect và request bất đồng bộ nếu ứng dụng dùng mô hình NgRx.

| Trách nhiệm | Signals + service | NgRx |
| --- | --- | --- |
| State được sở hữu | `signal` private trong service | Store state |
| Thay state | `set` hoặc `update` theo method | Reducer trả state mới |
| State suy diễn | `computed` | Selector |
| Event/command | Handler, Subject/Observable riêng khi cần | Action có kiểu |
| Tác vụ bất đồng bộ | Service/RxJS pipeline | Effect và service |
| Quy tắc bất biến | Không mutate giá trị cũ | Reducer không mutate state cũ |

**Không cần chuyển mọi Signal đơn giản sang NgRx.** Điểm chung đáng học là: **luồng cập nhật có chủ sở hữu rõ, phép biến đổi state thuần, state dẫn xuất không nhân bản, tác động phụ có ranh giới riêng**.

## 11. Kiểm thử cập nhật đúng và phát hiện mutation

### 11.1. Test `set` và `update` trên primitive

~~~ts
import { signal } from '@angular/core';

it('set đặt giá trị và update dựa trên giá trị hiện tại', () => {
  const count = signal(1);

  count.set(5);
  expect(count()).toBe(5);

  count.update(current => current + 2);
  expect(count()).toBe(7);
});
~~~

Test xác minh cả **giá trị đích** và **giá trị dẫn xuất từ current**.

### 11.2. Test bất biến object

~~~ts
import { signal } from '@angular/core';

it('không mutate snapshot cũ khi đổi profile', () => {
  const profile = signal({
    name: 'Mai',
    city: 'Hà Nội',
  });

  const before = profile();

  profile.update(current => ({
    ...current,
    city: 'Đà Nẵng',
  }));

  const after = profile();

  expect(after).not.toBe(before);
  expect(before.city).toBe('Hà Nội');
  expect(after.city).toBe('Đà Nẵng');
});
~~~

`expect(after).not.toBe(before)` kiểm tra identity. `expect(before.city)...` kiểm tra **snapshot cũ không bị sửa** — quan trọng hơn việc chỉ assert state mới.

### 11.3. Test cập nhật item trong array

~~~ts
import { signal } from '@angular/core';

it('chỉ thay item cần sửa, tạo mảng mới', () => {
  const items = signal([
    { id: 'a', quantity: 1 },
    { id: 'b', quantity: 2 },
  ]);

  const before = items();
  const unchanged = before[1];

  items.update(current =>
    current.map(item =>
      item.id === 'a'
        ? { ...item, quantity: item.quantity + 1 }
        : item,
    ),
  );

  const after = items();

  expect(after).not.toBe(before);
  expect(after[0]).not.toBe(before[0]);
  expect(after[1]).toBe(unchanged);
  expect(before[0].quantity).toBe(1);
  expect(after[0].quantity).toBe(2);
});
~~~

Test xác minh **mảng mới**, **item thay đổi là object mới**, **item không đổi được chia sẻ** và **snapshot trước không bị mutate**.

### 11.4. Test `computed` và mutation tại chỗ

~~~ts
import { computed, signal } from '@angular/core';

it('computed đọc thay đổi khi state được cập nhật đúng', () => {
  const entries = signal([
    { quantity: 1 },
  ]);

  const total = computed(() =>
    entries().reduce((sum, x) => sum + x.quantity, 0),
  );

  expect(total()).toBe(1);

  entries.update(current => [
    { ...current[0], quantity: 3 },
  ]);

  expect(total()).toBe(3);
});
~~~

Nếu code mutate `entries()[0].quantity` mà không update tham chiếu, test sử dụng computed đã cache có thể không thấy giá trị mới. Đây là lý do test **trạng thái cuối** thôi chưa đủ: nên kiểm tra cách state được cập nhật và các consumer phụ thuộc nhận thay đổi.

### 11.5. Test CartStore

~~~ts
import { TestBed } from '@angular/core/testing';

it('thêm, giảm và xóa giỏ hàng đúng cách', () => {
  TestBed.configureTestingModule({
    providers: [CartStore],
  });

  const store = TestBed.inject(CartStore);
  store.clear();

  store.add({ id: 'a', name: 'Sách A', price: 10 });
  store.add({ id: 'a', name: 'Sách A', price: 10 });

  expect(store.itemCount()).toBe(2);
  expect(store.total()).toBe(20);
  expect(store.lines()).toEqual([{
    productId: 'a',
    name: 'Sách A',
    unitPrice: 10,
    quantity: 2,
  }]);

  store.decrease('a');
  expect(store.itemCount()).toBe(1);
  expect(store.total()).toBe(10);

  store.decrease('a'); // Số lượng 1 -> xóa.
  expect(store.lines()).toEqual([]);
  expect(store.itemCount()).toBe(0);
  expect(store.total()).toBe(0);
});
~~~

Bài test chỉ minh họa logic store. Trong test component Angular, có thể dùng `TestBed.createComponent(CartComponent)`, gọi `store.add(...)` rồi `fixture.detectChanges()` để xác nhận template render theo Signal. Nếu service root được dùng giữa các test, bảo đảm injector và state được cô lập/reset để test không phụ thuộc thứ tự.

### 11.6. Test no-op không đổi tham chiếu

~~~ts
it('xóa id không tồn tại không tạo mảng mới', () => {
  const store = new CartStore();
  const before = store.lines();

  store.remove('missing');

  expect(store.lines()).toBe(before);
});
~~~

Test này minh họa chính sách của method `remove`: không có item thì không có state change. Không phải mọi thao tác đều phải cố giữ tham chiếu cũ, nhưng hành vi **no-op** nên có hợp đồng có thể kiểm chứng.

## 12. Những lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| Array đã thêm item nhưng template không cập nhật | `items().push(...)` mutate tại chỗ | `items.update(a => [...a, item])` |
| Object con đã đổi nhưng `computed` vẫn trả số cũ | Gán `state().nested.value = x` | Clone đường dẫn object bị thay đổi trong `update` |
| Gọi `set(state())` nhưng UI vẫn không thấy thay đổi | Cùng object reference theo `Object.is` | Trả object/mảng mới; tránh mutate trước đó |
| Hai async callback cùng tăng count nhưng kết quả chỉ +1 | Đọc snapshot trước `await` rồi `set(snapshot + 1)` | `update(v => v + 1)` sau `await` |
| Tổng tiền lệch danh sách hàng | Lưu tổng như state riêng, quên cập nhật đồng bộ | `computed` từ danh sách |
| Một lần bấm Tải lại không khởi chạy vì query không đổi | Dùng Signal state làm event | Dùng handler/event stream có ý nghĩa riêng |
| Nhiều item không đổi cũng bị clone | Deep clone toàn bộ dữ liệu mỗi lần | Structural sharing: clone đúng nhánh đổi |
| State no-op vẫn khiến tính lại không cần thiết | Luôn trả mảng mới dù không có thay đổi | Trả `current` nếu xác định không có thay đổi |
| Component sửa state từ bên ngoài service | Public WritableSignal hoặc object mutable bị lộ | Private signal + method + `asReadonly`/readonly model |
| `asReadonly` bị hiểu là deep freeze | API chỉ hạn chế quyền ghi vào Signal, không khóa object runtime | Không để bên đọc mutate object/array; quy ước ownership |
| Response cũ ghi đè query mới | Không có chiến lược concurrency | `switchMap` cho read latest hoặc request ID guard |
| Người dùng bấm lưu nhiều lần nhưng một số request bị hủy | Dùng `switchMap` cho command ghi | Chọn operator theo nghiệp vụ, dùng revision/idempotency |
| `effect` liên tục gán state dẫn xuất | Nhân bản state bằng side effect | Dùng `computed` |
| Updater gọi HTTP hoặc callback khác | Trộn side effect vào chuyển trạng thái | Đưa side effect về service/effect/handler có vòng đời rõ |

## 13. Checklist khi viết `set` và `update`

Trước khi sửa một Signal, hãy tự hỏi:

1. **Tôi biết giá trị đích hay cần đọc state hiện tại?** Giá trị đích → `set`; biến đổi current → `update`.
2. **State mới có thật sự khác state cũ không?** Nếu không thay đổi, trả `current` có phù hợp không?
3. **Tôi đang sửa object/array cũ hay tạo tham chiếu mới?** Tránh `push`, `splice`, gán property trực tiếp.
4. **Có cấu trúc lồng nhau không?** Clone mọi tầng nằm trên đường dẫn thay đổi; các nhánh không đổi có thể giữ tham chiếu.
5. **Giá trị này là state nguồn hay state suy diễn?** Dùng `computed` cho số lượng, tổng tiền, điều kiện hiển thị.
6. **Có side effect trong updater không?** Cần tách HTTP/log/timer khỏi hàm biến đổi state.
7. **Có `await` hoặc HTTP response đến muộn không?** `update` tránh snapshot cũ cục bộ nhưng không thay chiến lược concurrency.
8. **Ai có quyền ghi?** Service/domain owner giữ private WritableSignal, bên ngoài chỉ đọc.
9. **Có hành động lặp cùng giá trị vẫn phải xử lý không?** Dùng event, không trông chờ Signal phát sự kiện trùng giá trị.
10. **Đã kiểm thử snapshot cũ không bị mutate chưa?** Ngoài kiểm tra giá trị mới, assert identity và state cũ.

## 14. Bài tập tự luyện

**Bài 1 — Chọn `set` hoặc `update`.** Với Signal `page = signal(1)` và `isOpen = signal(false)`, hãy viết thao tác (a) chuyển tới trang 5, (b) chuyển sang trang kế tiếp, (c) đảo trạng thái mở/đóng, (d) reset về trang 1. Giải thích vì sao chọn mỗi phương thức.

**Bài 2 — Tìm mutation.** Cho mã:

~~~ts
const todos = signal([
  { id: 'a', done: false },
  { id: 'b', done: false },
]);

todos()[0].done = true;
todos.set(todos());
~~~

Hãy nêu vì sao `computed(() => todos().filter(t => t.done).length)` có thể không được cập nhật. Viết lại để không sửa array hay object cũ.

**Bài 3 — Cập nhật lồng nhau.** Cho state:

~~~ts
const preferences = signal({
  theme: 'light',
  alerts: {
    email: true,
    push: false,
  },
});
~~~

Viết `update` để chỉ đổi `alerts.push` thành `true` và giữ snapshot trước không bị mutate. Kiểm tra những tham chiếu nào phải khác.

**Bài 4 — Giỏ hàng.** Với `CartStore` ở mục 7, thêm method `increase(productId)`: nếu id tồn tại thì tăng quantity; nếu không tồn tại không làm gì. Trả mảng cũ khi không tìm thấy item và viết unit test kiểm tra itemCount, total, identity của item được thay đổi.

**Bài 5 — Bất đồng bộ.** Hai Promise cùng đọc `count() === 0` trước khi `await`, rồi mỗi Promise `set(snapshot + 1)`. Kết quả cuối có thể là bao nhiêu? Sửa bằng `update` và giải thích giới hạn của giải pháp nếu hai HTTP request còn cập nhật một bản ghi chung trên server.

**Bài 6 — State hay event?** Một nút “Làm mới” cần gọi HTTP mỗi lần bấm, ngay cả khi filter và page không thay đổi. Có nên dùng `page.set(page())` để kích hoạt yêu cầu? Hãy chọn cách biểu diễn event và state rõ ràng.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. (a) `page.set(5)`; (b) `page.update(p => p + 1)`; (c) `isOpen.update(v => !v)`; (d) `page.set(1)`. `set` cho đích đã biết, `update` cho biến đổi dựa trên current.
2. Object con bị mutate và `set` nhận cùng mảng reference. Sửa bằng `todos.update(current => current.map(t => t.id === 'a' ? { ...t, done: true } : t))`.
3. `preferences.update(p => ({ ...p, alerts: { ...p.alerts, push: true } }))`. Object ngoài và `alerts` có tham chiếu mới; snapshot cũ giữ `push: false`.
4. Kiểm tra id trong `current`; nếu không có trả `current`; nếu có `map` tạo object mới tại item trùng id. Test tổng quantity và số tiền sau increase; no-op phải giữ tham chiếu mảng.
5. Có thể chỉ là **1** thay vì **2** nếu hai tác vụ đều dùng snapshot `0`. Dùng `count.update(v => v + 1)` tại lúc hoàn thành; vẫn cần version/idempotency/điều phối với server nếu ghi dữ liệu.
6. Không. `page` là state và set cùng giá trị thường không phát thông báo mới. Dùng click handler/`Subject<void>` hoặc action `refreshRequested` riêng; kết hợp filter/page hiện tại khi thực hiện.

</details>

## Ghi nhớ

- **`set(value)`** thay Signal bằng giá trị đích; **`update(current => next)`** biểu diễn phép biến đổi từ giá trị mới nhất khi hàm chạy.
- **Equality mặc định dùng `Object.is`**. Với object/array, mutate tại chỗ không làm đổi identity nên có thể khiến dependency không được thông báo.
- **Immutable update** nghĩa là không sửa state cũ; tạo object/array mới cho nhánh thay đổi, giữ các nhánh không đổi bằng structural sharing.
- **`computed`** dành cho state suy diễn như tổng tiền hoặc tổng số lượng, tránh giữ bản sao và cập nhật thủ công.
- **`asReadonly()`** giới hạn quyền gọi `set`/`update`, **không** deep-freeze object ở runtime.
- **`update` không thay thế RxJS concurrency hoặc NgRx action**: nó không đảm bảo hủy HTTP cũ, thứ tự server hay xử lý mọi event cùng giá trị.
- **Kiểm thử cần nhìn cả state trước và sau**: giá trị đúng, tham chiếu đúng, snapshot cũ không bị mutate và no-op không tạo thay đổi ngoài ý định.

Một phép cập nhật Signal đáng tin cậy trả lời rõ ba câu hỏi: **ai sở hữu state, giá trị mới được tạo từ đâu và dữ liệu cũ có được giữ nguyên hay không?** Nắm chắc `set`, `update` và bất biến sẽ giúp code Angular dùng Signals, RxJS và NgRx dễ dự đoán và kiểm thử hơn.
