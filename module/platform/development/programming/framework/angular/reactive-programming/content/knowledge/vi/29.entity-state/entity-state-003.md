# Thêm, cập nhật, xóa và upsert với ranh giới bất biến

Trong một ứng dụng Angular quản lý sản phẩm, danh sách có thể được tải từ HTTP, một hàng được chỉnh sửa giá, một sản phẩm mới được tạo, và một sản phẩm khác bị xóa. Nếu dữ liệu lưu dưới dạng một mảng lớn, lập trình viên thường dùng `findIndex`, `splice` hoặc sửa trực tiếp `products[index].price`. Cách viết đó dễ dẫn đến **mutation trên state**, làm selectors trả kết quả cũ, OnPush không được thông báo như mong đợi, hoặc kết quả HTTP đến muộn ghi đè một thay đổi vừa lưu.

**NgRx Entity** cung cấp `createEntityAdapter` và các thao tác chuẩn hóa như `addOne`, `updateOne`, `removeOne`, `upsertOne`. Adapter giúp viết reducer bất biến nhất quán nhưng **không tự giải quyết mọi quy tắc nghiệp vụ**: thêm trùng ID, định danh từ backend, cập nhật trường lồng nhau, phản hồi mạng đến muộn, bộ lọc, quyền theo tenant và chính sách cache vẫn cần được xác định.

Bài thuộc chương **Entity state** của module `ANGULAR_REACTIVE_PROGRAMMING`. Module hướng tới tổ chức trạng thái và luồng sự kiện Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, hủy yêu cầu cũ, kiểm soát vòng đời và kiểm thử các chuyển đổi trạng thái. Nội dung tập trung vào **thêm, cập nhật, xóa, upsert với ranh giới bất biến**: hiểu chính xác từng thao tác, sử dụng trong reducer và chứng minh bằng test rằng state nguồn không bị sửa trực tiếp.

**Sau bài học, bạn có thể:**

- Giải thích vì sao `EntityState<T>` chuẩn hóa `ids` và `entities`.
- Tạo adapter với `selectId`, chọn `sortComparer` phù hợp.
- Phân biệt `addOne`, `updateOne`, `removeOne`, `upsertOne` với `setOne`, `setAll` và thao tác hàng loạt.
- Xử lý ID không tồn tại, ID trùng, thay đổi khóa định danh, trường lồng nhau và dữ liệu mutable ngoài reducer.
- Kết hợp adapter với `createReducer/createFeature`, typed Actions, selectors, `store.selectSignal` và Angular OnPush.
- Phối hợp Effects/`HttpClient` theo chính sách optimistic hoặc pessimistic, tránh GET cũ ghi đè mutation mới.
- Viết unit tests về nội dung, tham chiếu, tính bất biến, selection sau khi xóa và response lỗi thời.

## 1. Vấn đề: collection dạng mảng dễ làm rối cập nhật

Giả sử các sản phẩm ban đầu:

| ID | Tên | Giá | Tồn kho |
|---|---|---:|---:|
| P01 | Bàn phím | 400 | 12 |
| P02 | Chuột | 250 | 0 |
| P03 | Màn hình | 2.500 | 6 |

Nếu state chỉ có một array:

```ts
interface Product {
  id: string;
  name: string;
  price: number;
  stock: number;
}

interface OldProductsState {
  products: readonly Product[];
}
```

Cách cập nhật sau **không an toàn**:

```ts
// KHÔNG làm trong reducer:
const item = state.products.find(p => p.id === 'P01');
if (item) {
  item.price = 420; // Đổi object mà state trước đó đang trỏ tới.
}

// Hoặc:
(state.products as Product[]).splice(1, 1); // Mutation array.
```

Hậu quả có thể xuất hiện ngay hoặc trễ:

- State trước và sau cùng chia sẻ tham chiếu đã bị sửa, khiến debug/time-travel không đáng tin.
- Selector memoize theo input reference có thể không chạy lại.
- Component khác đang đọc một entity có thể thấy dữ liệu bị sửa mà **không có action/reducer transition hợp lệ**.
- Nếu cần cập nhật theo ID, mỗi nơi lại tự viết phép tìm, thêm, xóa khác nhau.

Ta có thể viết lại array bất biến bằng `map/filter`, và với danh sách nhỏ điều đó vẫn hợp lý. NgRx Entity trở nên hữu ích khi **nhiều thao tác theo ID lặp đi lặp lại, cần các selectors chuẩn hóa và nhiều feature cùng theo một quy ước**.

## 2. Entity state là cấu trúc chuẩn hóa, không phải cơ sở dữ liệu

Một collection entity thường được biểu diễn:

```ts
{
  ids: ['P01', 'P02', 'P03'],
  entities: {
    P01: { id: 'P01', name: 'Bàn phím', price: 400, stock: 12 },
    P02: { id: 'P02', name: 'Chuột', price: 250, stock: 0 },
    P03: { id: 'P03', name: 'Màn hình', price: 2500, stock: 6 }
  }
}
```

`ids` là **danh sách khóa** (và thứ tự collection). `entities` là **dictionary theo khóa**.

```text
Products EntityState
       |
       +-- ids: ['P01', 'P02', 'P03']
       |                 |
       |                 v
       +-- entities: { 'P01': Product,
                       'P02': Product,
                       'P03': Product }

Component / Selector
       |
       +-- lấy một entity: entities[id]
       +-- lấy danh sách: ids.map(id => entities[id])
       +-- lọc/sắp xếp: selector thuần, không mutate state
```

### 2.1. Lợi ích của chuẩn hóa

- Truy cập một entity theo ID bằng dictionary, không cần tìm trong toàn bộ array ở mọi chỗ.
- Thêm, xóa, cập nhật được gom vào adapter methods có contract thống nhất.
- Selector `selectIds`, `selectEntities`, `selectAll`, `selectTotal` có thể được adapter tạo sẵn.
- Dữ liệu hiện tại và entity đang chọn có thể tách: lưu `selectedId`, còn entity được **dẫn xuất**.

### 2.2. Hai invariant quan trọng

Một collection bình thường nên giữ:

1. Mỗi khóa trong `ids` có entity tương ứng trong `entities`.
2. ID trong entity phải nhất quán với key được `selectId` trích xuất.

Adapter hỗ trợ giữ hai cấu trúc đồng bộ khi dùng đúng methods. Nhưng nếu component/reducer sửa `state.ids.push(...)` hoặc đổi `entity.id` bằng tham chiếu cũ, invariant có thể bị phá.

### 2.3. EntityState không tự cấp freshness hay persistence

`EntityState<T>` là **hình dạng dữ liệu client**. Nó không tự:

- Gọi GET hoặc ghi POST/PUT/PATCH/DELETE.
- Gắn TTL, cache key theo tenant hoặc invalidation.
- Kiểm quyền người dùng.
- Đồng bộ nhiều tab/thiết bị.
- Lưu durable audit log.
- Hủy một request HTTP do route đổi.

Những trách nhiệm đó thuộc data-access, Effects, Router và backend theo kiến trúc ứng dụng.

## 3. Định nghĩa kiểu dữ liệu và adapter

Ta dùng một `Product` có trường lồng nhau để nhìn rõ **ranh giới bất biến**.

```ts
// products.model.ts
export interface Product {
  id: string;
  name: string;
  price: number;
  stock: number;
  details: {
    category: string;
    tags: readonly string[];
  };
}

export type ListLoad =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'ready' }
  | { kind: 'error'; message: string };
```

### 3.1. Khởi tạo `createEntityAdapter`

```ts
// products.adapter.ts
import { createEntityAdapter } from '@ngrx/entity';
import { Product } from './products.model';

export const productsAdapter = createEntityAdapter<Product>({
  selectId: product => product.id,
  sortComparer: false
});
```

Ở đây:

- `selectId` chỉ ra **khóa ổn định** để nhận dạng một entity.
- `sortComparer: false` giữ adapter ở chế độ **không tự sort theo comparator**; việc sắp xếp cho UI có thể thực hiện trong selector.
- `createEntityAdapter<Product>` tạo bộ hàm thao tác và tạo selectors dành cho `Product`.

Nếu domain sử dụng ID số, kiểu `selectId` có thể trả `number`. Trong ví dụ này ID là string `P01`, `P02`.

### 3.2. Không chọn ID theo index của array

```ts
// Sai về identity nếu danh sách có thể đổi vị trí:
selectId: (_, index) => index
```

`selectId` làm việc theo **entity**, không phải một index biến đổi theo sắp xếp/trang. Tránh dùng thứ tự UI làm identity. Một hàng được chuyển vị trí nhưng vẫn là cùng sản phẩm; key phải giữ nguyên.

### 3.3. Composite key khi nhiều tenant có cùng ID

Nếu sản phẩm `P01` có thể tồn tại ở hai tenant khác nhau trong cùng collection:

```ts
interface TenantProduct {
  tenantId: string;
  id: string;
  name: string;
}

const tenantProductsAdapter =
  createEntityAdapter<TenantProduct>({
    selectId: product =>
      product.tenantId + '::' + product.id
  });
```

Trong production, hãy dùng encoding không va chạm hoặc tuple-key serialization rõ ràng nếu thành phần ID có thể chứa delimiter `::`. Ngoài việc chọn key đúng, còn phải **reset data khi logout/chuyển tenant và kiểm phân quyền ở backend**.

## 4. Kết hợp `EntityState<Product>` với metadata feature

Thông tin collection không phải toàn bộ state của trang. Ta cần thêm ID đang chọn, trạng thái GET và mã request đang chờ.

```ts
// products.state.ts
import { EntityState } from '@ngrx/entity';
import { Product, ListLoad } from './products.model';
import { productsAdapter } from './products.adapter';

export interface ProductsState extends EntityState<Product> {
  selectedId: string | null;
  listLoad: ListLoad;
  pendingListRequestId: string | null;
}

export const initialProductsState: ProductsState =
  productsAdapter.getInitialState({
    selectedId: null,
    listLoad: { kind: 'idle' },
    pendingListRequestId: null
  });
```

`getInitialState({...})` tạo `ids: []`, `entities: {}` và **giữ các property bổ sung**. Adapter operations cũng giữ những property ngoài collection khi không bị reducer chủ động đổi.

### 4.1. Vì sao không lưu `selectedProduct`?

Nếu state có cả `selectedId` và `selectedProduct` writable, chúng dễ lệch khi:

- Entity bị xóa nhưng `selectedProduct` còn giữ object cũ.
- Giá thay đổi mà bản sao `selectedProduct` không cập nhật.
- Bộ lọc thay đổi khiến UI điều hướng giữa ID khác.

Chỉ lưu `selectedId` là **ý định chọn**; selector sẽ lấy `entities[selectedId]`, không cần đồng bộ thêm bản sao object.

### 4.2. Metadata riêng có vòng đời riêng

`pendingListRequestId` là ID của **lượt tải danh sách**, không phải ID một sản phẩm. Một request load nhiều sản phẩm có thể được hủy hoặc mất hiệu lực khi mutation mới xảy ra. Đừng dùng `selectedId` như request ID, vì cùng sản phẩm có thể được tải nhiều lần.

## 5. Bảng ngữ nghĩa các phương thức quan trọng

| Adapter method | Khi ID chưa có | Khi ID đã có | Có thể xóa record khác? |
|---|---|---|---|
| `addOne(entity, state)` | **Thêm** | Giữ entity cũ; không overwrite bằng add | Không |
| `addMany(entities, state)` | Thêm các ID chưa có | Bỏ qua ID đã có theo hợp đồng add | Không |
| `updateOne({id, changes}, state)` | Không tạo entity mới | **Cập nhật nông** các field trong `changes` | Không |
| `updateMany(updates, state)` | Không tạo ID chưa có | Cập nhật những ID tìm thấy | Không |
| `removeOne(id, state)` | Không có gì để xóa | Xóa entity và khóa khỏi collection | Không xóa ID khác |
| `removeMany(ids, state)` | Bỏ qua ID không có | Xóa các ID được chỉ rõ | Không xóa ID ngoài danh sách |
| `upsertOne(entity, state)` | **Thêm** | **Cập nhật** các field của entity theo merge nông | Không |
| `upsertMany(entities, state)` | Thêm mới | Cập nhật entity hiện có | Không |
| `setOne(entity, state)` | Thêm | **Thay thế** record tại ID ấy bằng entity cung cấp | Không |
| `setMany(entities, state)` | Thêm | Thay thế record tại ID ấy | Không |
| `setAll(entities, state)` | Tạo collection từ input | Thay toàn bộ collection bằng input | **Có**, bỏ các record không nằm trong input |
| `removeAll(state)` | Collection rỗng | Xóa mọi entity/ID | **Có**, toàn bộ collection |

**Điểm phải phân biệt:** `add`, `update`, `upsert` và `set` có **ngữ nghĩa khác nhau**; đừng đổi chỗ chỉ để code ngắn hơn. Những phương thức này thao tác **state trong bộ nhớ**; tên `upsertOne` không đồng nghĩa với HTTP PUT, UPSERT SQL hay đảm bảo server đã commit.

### 5.1. Nhìn dưới góc một entity P01

Đầu vào:

```ts
const oldP01 = {
  id: 'P01',
  name: 'Bàn phím',
  price: 400,
  stock: 12,
  details: { category: 'peripheral', tags: ['keyboard'] }
};
```

Các trường hợp:

- `addOne({id:'P01', price:450, ...})`: nếu P01 đã tồn tại, **không dùng add để sửa giá**.
- `updateOne({id:'P01', changes:{price:450}})`: đổi giá, giữ `name`, `stock` và `details`.
- `removeOne('P01')`: không còn key P01 trong `entities` và `ids`.
- `upsertOne(fullP01)`: nếu chưa tồn tại thì thêm; nếu đã tồn tại thì cập nhật nông từ dữ liệu cung cấp.
- `setOne(fullP01)`: nếu đã tồn tại thì **thay record**, thích hợp với snapshot đầy đủ có thẩm quyền.

### 5.2. “Nông” nghĩa là gì?

Adapter không tự đệ quy merge vào `details.tags`. Nếu `changes.details` xuất hiện, hãy cung cấp một object `details` mới và đầy đủ theo contract. Không kỳ vọng adapter tự cộng dồn tag cũ/mới, cộng số tồn kho hay giải quyết conflict phiên bản.

## 6. `addOne` và `addMany`: thêm mà không ghi đè ID cũ

### 6.1. Thêm một entity đã có ID

```ts
import { productsAdapter } from './products.adapter';
import { initialProductsState } from './products.state';

const keyboard = {
  id: 'P01',
  name: 'Bàn phím',
  price: 400,
  stock: 12,
  details: {
    category: 'peripheral',
    tags: ['keyboard']
  }
};

const afterAdd = productsAdapter.addOne(
  keyboard,
  initialProductsState
);

// afterAdd.ids có 'P01'
// afterAdd.entities['P01'] chứa sản phẩm vừa thêm.
// initialProductsState.ids vẫn rỗng.
```

`addOne` hoạt động với **entity đã có ID**. Nếu server là bên cấp ID, đừng giả định request POST đã trả ID trước khi server phản hồi. Đợi kết quả thành công (pessimistic update) hoặc dùng **temporary ID** cùng quy tắc reconcile riêng nếu chọn optimistic UI.

### 6.2. Thêm trùng không phải cập nhật

```ts
const duplicate = {
  ...keyboard,
  price: 999
};

const twice = productsAdapter.addOne(
  duplicate,
  afterAdd
);

// Với ID P01 đã tồn tại, addOne không thay price thành 999.
```

Không dùng `addOne` như một thao tác “đặt giá trị mới nếu tồn tại” trong event đồng bộ server. Khi backend gửi record có thể mới **hoặc** cập nhật, dùng `upsertOne` hoặc `setOne` theo contract.

### 6.3. Thêm hàng loạt

```ts
const afterBulk = productsAdapter.addMany(
  [
    {
      id: 'P02',
      name: 'Chuột',
      price: 250,
      stock: 0,
      details: {
        category: 'peripheral',
        tags: ['mouse']
      }
    },
    {
      id: 'P03',
      name: 'Màn hình',
      price: 2500,
      stock: 6,
      details: {
        category: 'display',
        tags: []
      }
    }
  ],
  afterAdd
);
```

`addMany` phù hợp khi bạn thực sự muốn **giữ những record đã có** và chỉ thêm các record chưa tồn tại. Nó không có nghĩa “GET mới nhất là toàn bộ danh sách” — với full snapshot API, phải cân nhắc `setAll`.

### 6.4. Độ tin cậy của dữ liệu đầu vào

Adapter không tự validate sản phẩm:

- `id` rỗng hoặc sai format?
- `price` âm?
- `stock` không phải số nguyên?
- `details.tags` có dữ liệu lạ?
- Hai record từ backend trùng ID nhưng mâu thuẫn?

Hãy parse/validate ở **API boundary/domain layer** hoặc policy tương ứng. Đừng đặt trách nhiệm sửa lỗi dữ liệu runtime vào selector, và đừng kỳ vọng adapter tự nhận biết ID có quyền thuộc tenant nào.

## 7. `updateOne`: cập nhật một phần mà không thêm record mới

`updateOne` nhận một đối tượng `Update<T>` gồm `id` và `changes`.

```ts
import { Update } from '@ngrx/entity';
import { Product } from './products.model';

const change: Update<Product> = {
  id: 'P01',
  changes: {
    price: 420,
    stock: 10
  }
};

const afterUpdate = productsAdapter.updateOne(change, afterAdd);
```

Kết quả mong muốn:

- P01 vẫn có cùng `id` và `name`.
- `price` đổi thành `420`.
- `stock` đổi thành `10`.
- P02/P03 nếu có thì không bị mất.
- State trước đó không bị mutate.

### 7.1. Nếu ID không tồn tại?

```ts
const missing = productsAdapter.updateOne(
  { id: 'P99', changes: { price: 100 } },
  afterAdd
);

// Không có P99 mới được tạo.
```

**Đây là điểm khác `upsertOne`.** Một response PATCH có ID không thuộc collection hiện tại cần policy:

- Bỏ qua vì feature đang hiển thị danh sách giới hạn?
- Request refetch entity?
- Chuyển thành upsert nếu response là full entity có thẩm quyền?
- Báo lỗi vì invariant domain bị phá?

Đừng tự đổi `updateOne` sang `upsertOne` rồi vô tình tạo entity chỉ có `price` mà thiếu `name`/`details`.

### 7.2. Cập nhật nhiều ID với `updateMany`

```ts
const next = productsAdapter.updateMany(
  [
    { id: 'P01', changes: { stock: 5 } },
    { id: 'P02', changes: { stock: 20 } }
  ],
  afterBulk
);
```

Dùng `updateMany` khi **một nghiệp vụ/batch response** thực sự chứa nhiều cập nhật. Trong một hệ thống nhiều command độc lập, cần biết response nào cũ/mới; đưa mọi event vào một batch không tự giải quyết race.

### 7.3. Cập nhật thuộc tính lồng nhau: shallow merge

Giả sử bạn muốn thêm tag `sale` cho P01, đồng thời giữ category và các tag cũ.

```ts
const current = afterAdd.entities['P01'];

if (current) {
  const updated = productsAdapter.updateOne(
    {
      id: 'P01',
      changes: {
        details: {
          ...current.details,
          tags: [...current.details.tags, 'sale']
        }
      }
    },
    afterAdd
  );
}
```

Ở đây cả `details` và `tags` đều được tạo mới. Adapter chỉ merge **field `details` ở tầng Product**; trách nhiệm merge sâu nằm ở code lập thay đổi. Các lệnh sau **sai**:

```ts
// SAI: sửa mảng trong object đang được Store dùng.
const item = state.entities['P01'];
if (item) {
  (item.details.tags as string[]).push('sale');
}

// SAI: đổi property entity trước rồi mới gọi adapter.
if (item) {
  item.price = 420;
  return productsAdapter.updateOne(
    { id: item.id, changes: { price: item.price } },
    state
  );
}
```

`readonly` trong TypeScript giúp hạn chế mutation tại compile time nhưng **không biến dữ liệu thành deep-frozen ở runtime**. Cast sai kiểu hoặc thư viện bên ngoài vẫn có thể sửa object.

### 7.4. Không đổi ID bằng một patch thông thường

ID là **khóa định danh**, không phải field UI để cập nhật tùy tiện.

```ts
// KHÔNG chọn làm pattern chung:
{ id: 'P01', changes: { id: 'P02' } }
```

Nếu domain cho phép đổi mã, cần một nghiệp vụ **rename/migrate identity** riêng: kiểm collision, cập nhật references/selection/cache keys, quan hệ liên quan và backend. Với hệ thống thông thường, giữ `id` bất biến từ lúc entity được tạo.

## 8. `removeOne`, `removeMany` và `removeAll`

### 8.1. Xóa một entity khỏi collection

```ts
const afterRemove = productsAdapter.removeOne('P02', afterBulk);

// ids không còn P02.
// entities không còn key P02.
```

`removeOne` chỉ thay **collection trong state**. Nó **không** gọi DELETE lên server. Nếu bạn xóa record khỏi Store trước khi server xác nhận, đó là **optimistic delete** với nghĩa vụ rollback khi thất bại.

### 8.2. Xóa ID không tồn tại

```ts
const unchangedContent = productsAdapter.removeOne(
  'NOT-EXIST',
  afterBulk
);
```

Không có dữ liệu nào cho khóa đó để xóa. Đừng dùng sự kiện `removeOne` local làm bằng chứng backend đã xóa resource. Nếu DELETE trả 404, phải tuân theo contract nghiệp vụ: có API xem delete là idempotent và coi “đã không tồn tại” là kết quả mong muốn, có API báo lỗi.

### 8.3. Xóa nhiều và xóa toàn bộ

```ts
const afterManyRemovals = productsAdapter.removeMany(
  ['P01', 'P03'],
  afterBulk
);

const emptyCollection = productsAdapter.removeAll(
  afterBulk
);
```

`removeAll` xóa `ids/entities` nhưng **không tự xóa tất cả metadata bổ sung** như `selectedId` hay `listLoad`. Reducer cần reset các field đó có chủ đích; nếu không, bạn có thể giữ `selectedId='P01'` dù collection đã rỗng.

### 8.4. Selection phải được xử lý đồng bộ

Khi xóa sản phẩm đang được chọn:

```ts
function removeSelectedSafely(
  state: ProductsState,
  id: string
): ProductsState {
  const next = productsAdapter.removeOne(id, state);

  return next.selectedId === id
    ? { ...next, selectedId: null }
    : next;
}
```

Đây là quy tắc trong **reducer/domain state**, không cần một Effect phát action “clear selection” riêng sau khi selector nhận null. Một selector không được dispatch action để tự sửa state.

## 9. `upsertOne` và `upsertMany`: thêm hoặc cập nhật

*Upsert* là hợp nhất **insert + update theo ID**. NgRx Entity nhận entity có ID:

```ts
const remote = {
  id: 'P03',
  name: 'Màn hình',
  price: 2400,
  stock: 8,
  details: { category: 'display', tags: ['new'] }
};

const next = productsAdapter.upsertOne(
  remote,
  afterBulk
);
```

Nếu P03 chưa có → được thêm. Nếu đã có → các field mà `remote` cung cấp được dùng để cập nhật entity hiện tại. NgRx Entity áp dụng **merge nông cho upsert của record đã tồn tại**, không deep-merge object lồng nhau.

### 9.1. Khi nào upsert phù hợp?

- Server gửi **một entity đầy đủ** có thể mới hoặc đã tồn tại.
- Ứng dụng nhận sự kiện đồng bộ từ WebSocket: “Product snapshot changed”.
- Mutation API trả một entity canonical do backend xác định.
- Feature hiển thị collection có thể chưa tải hết, nhưng một entity đã được cập nhật qua thao tác độc lập.

### 9.2. Cần entity đầy đủ để insert

```ts
// Không tự tạo object Product chỉ có id + price:
productsAdapter.upsertOne(
  { id: 'P99', price: 300 } as Product,
  state
);
```

Ép kiểu `as Product` che mất các field bắt buộc và có thể đưa một entity không hợp lệ vào Store khi P99 chưa có. Nếu chỉ nhận **patch** từ backend, dùng `updateOne` cho ID đã tồn tại hoặc fetch full entity trước khi chấp nhận insert.

### 9.3. Upsert không phải tự động xử lý xung đột

Giả sử:

```text
t0: GET /products/P01 trả version=4 (còn trên mạng)
t1: User save giá mới thành công version=5
t2: Response GET version=4 đến muộn
t3: upsertOne(response version=4)  -> GHI ĐÈ GIÁ MỚI!
```

`upsertOne` chỉ biết ID và dữ liệu, **không biết response nào mới hơn**. Nếu domain có `version` hoặc `updatedAt` đáng tin từ backend, reducer/data layer phải so policy đó. Nếu request thuộc một view session, có thể dùng `requestId`/cancellation để từ chối response cũ. Điều này sẽ được kiểm ở phần 16–18.

### 9.4. Upsert nhiều entity

```ts
const afterSync = productsAdapter.upsertMany(
  [remote, anotherFullProduct],
  afterBulk
);
```

`anotherFullProduct` là một `Product` hợp lệ đã được định nghĩa trong scope gọi. `upsertMany` thích hợp với một batch delta chứa cả insert lẫn update. Nó **không xóa** record không có trong batch — khác `setAll`.

## 10. `setOne` và `setAll`: thay thế, không phải merge tùy ý

Trong API Entity, `setOne` và `setAll` là một lựa chọn khác về **ngữ nghĩa snapshot**.

### 10.1. `setOne` thay record theo ID

```ts
const updated = productsAdapter.setOne(
  serverProductSnapshot,
  state
);
```

Nếu ID chưa tồn tại, record được thêm; nếu đã tồn tại, record ở ID ấy được **thay bằng** entity đưa vào, thay vì diễn đạt “chỉ patch những field trong changes”.

Vì vậy `serverProductSnapshot` phải là **Product đầy đủ và đáng tin cậy**. Không dùng `setOne` với payload PATCH chỉ có một số field.

### 10.2. `setAll` thay cả collection

```ts
const afterFullRefresh = productsAdapter.setAll(
  fullListFromServer,
  state
);
```

Nếu `state` có P01, P02, P03 nhưng `fullListFromServer` chỉ có P01 và P03, P02 sẽ **biến mất khỏi collection**. Đây có thể là đúng khi API trả **toàn bộ danh sách có thẩm quyền**, nhưng sẽ sai khi API chỉ trả **một trang phân trang**, một filter hoặc một batch delta.

### 10.3. Cạm bẫy phân trang

API `GET /products?page=2` trả 20 record; nếu reducer dùng `setAll` vào một collection vốn giữ dữ liệu page 1, page 1 bị xóa. Có ba lựa chọn tùy contract:

- Store chỉ đại diện **trang đang xem** → `setAll` là hợp lý, kèm page/filter/request key.
- Store giữ **tất cả entities đã từng tải** → `upsertMany` để merge, cộng với các indexes theo query/page.
- Có query cache riêng theo page/filter → mỗi query giữ danh sách IDs và freshness độc lập, entity dictionary có owner riêng.

Một adapter không quyết định chiến lược cache/pagination thay cho kiến trúc.

### 10.4. Đừng suy “setOne nhanh hơn upsertOne nên dùng set”

Chọn method theo **ý nghĩa dữ liệu**:

- *Add*: tạo mới nếu chưa có.
- *Update*: sửa một phần record **đã có**.
- *Upsert*: payload đầy đủ có thể mới hoặc đã có, merge các field.
- *Set*: đặt snapshot thay thế record hoặc cả collection.

Tính đúng và contract backend quan trọng hơn micro-optimization của một lời gọi reducer.

## 11. Ranh giới bất biến thật sự nằm ở đâu?

NgRx Entity adapter trả ra **state mới khi thao tác làm thay đổi collection**, và không cần tự mutate `state.ids`/`state.entities`. Nhưng tính bất biến **còn phụ thuộc đầu vào và người tiêu thụ**.

```text
HTTP DTO / WebSocket / user input
             |
     Validate + normalize
     (tách mutable references nếu cần)
             |
        Typed Action
             |
     NgRx Reducer + Entity Adapter
             |
     State ids/entities bất biến
             |
         Selector
             |
      selectSignal / AsyncPipe
             |
    OnPush template chỉ đọc
```

### 11.1. Adapter không deep-clone mọi entity

Ví dụ:

```ts
const incoming = {
  id: 'P09',
  name: 'Tai nghe',
  price: 800,
  stock: 2,
  details: {
    category: 'audio',
    tags: ['wireless']
  }
};

const added = productsAdapter.addOne(incoming, initialProductsState);

// Nếu ai đó giữ reference incoming rồi làm:
// incoming.details.tags.push('discount');
//
// Có nguy cơ sửa cùng object/mảng mà Store đang tham chiếu.
// Không được xem adapter là một deep-clone boundary.
```

Vấn đề này còn xảy ra với `updateOne`:

```ts
const newDetails = {
  category: 'audio',
  tags: ['premium']
};

const next = productsAdapter.updateOne(
  { id: 'P09', changes: { details: newDetails } },
  added
);

// Nếu code khác sửa newDetails.tags, Store có thể bị ảnh hưởng.
```

### 11.2. Normalize/copy tại boundary khi source có thể mutable

```ts
type ProductDto = {
  id: string;
  name: string;
  price: number;
  stock: number;
  details: {
    category: string;
    tags: string[];
  };
};

function normalizeProduct(dto: ProductDto): Product {
  return {
    id: dto.id,
    name: dto.name.trim(),
    price: dto.price,
    stock: dto.stock,
    details: {
      category: dto.details.category,
      tags: [...dto.details.tags]
    }
  };
}
```

Đây là shallow copy có chủ đích cho cấu trúc cụ thể (sao chép thêm `details.tags`). Nếu DTO có nhiều tầng sâu, cần clone/validation phù hợp; không vô điều kiện `JSON.stringify/parse` với Date, BigInt, Map hoặc dữ liệu có vòng tham chiếu.

### 11.3. Selector không có quyền mutate Store

```ts
const product = store.selectSignal(selectSelectedProduct)();

if (product) {
  // KHÔNG làm:
  // product.stock -= 1;
  // (product.details.tags as string[]).sort();

  // Thay bằng dispatch Action hoặc gọi facade method có nghĩa.
}
```

Một selector trả object tham chiếu từ `entities`. `readonly Signal` chỉ cấm consumer gọi `set/update` trên Signal; **không tự biến object trả về thành immutable tại runtime**.

### 11.4. Không dựa vào tham chiếu của state bị sửa sau reducer

Reducer thuần nhận state/action và tạo output. Nếu test muốn xác minh immutability, hãy giữ `before` rồi kiểm `before` không đổi sau action. Đừng đánh giá bằng “array trông giống nhau” trong Chrome console sau một mutation đã xảy ra; console có thể hiển thị reference ở thời điểm inspect.

## 12. Reducer hoàn chỉnh cho thêm, cập nhật, xóa, upsert

Ta giữ cùng `Product`, `ProductsState` và `productsAdapter` đã định nghĩa. Actions đại diện cho **kết quả đã xác nhận** của API hoặc sự kiện cập nhật có quyền; requests HTTP sẽ có actions riêng ở phần sau.

### 12.1. Khai báo actions có kiểu

```ts
// products.actions.ts
import { createAction, props } from '@ngrx/store';
import { Update } from '@ngrx/entity';
import { Product } from './products.model';

export const productsListRequested = createAction(
  '[Products Page] List Requested',
  props<{ requestId: string }>()
);

export const productsListSucceeded = createAction(
  '[Products API] List Succeeded',
  props<{ requestId: string; products: readonly Product[] }>()
);

export const productsListFailed = createAction(
  '[Products API] List Failed',
  props<{ requestId: string; message: string }>()
);

export const productCreated = createAction(
  '[Products API] Created',
  props<{ product: Product }>()
);

export const productPatched = createAction(
  '[Products API] Patched',
  props<{ update: Update<Product> }>()
);

export const productDeleted = createAction(
  '[Products API] Deleted',
  props<{ id: string }>()
);

export const productUpserted = createAction(
  '[Products API] Upserted',
  props<{ product: Product }>()
);

export const productSelected = createAction(
  '[Products Page] Product Selected',
  props<{ id: string | null }>()
);

export const productsCleared = createAction(
  '[Products Scope] Cleared'
);
```

### 12.2. Mọi mutation mới làm GET snapshot cũ mất hiệu lực

Giả sử GET list đã bắt đầu với `r1`. Trong lúc đó, POST tạo mới P04 thành công. Nếu GET `r1` trả **snapshot trước P04** rồi reducer `setAll`, P04 sẽ bị xóa khỏi Store dù vừa được tạo.

Trong ví dụ này, quy tắc là:

> Khi một mutation entity đã được xác nhận, **vô hiệu hóa list request đang chờ**, để response từ snapshot cũ không được commit.

```ts
function invalidatePendingList(state: ProductsState): ProductsState {
  if (state.pendingListRequestId === null) {
    return state;
  }

  return {
    ...state,
    pendingListRequestId: null,
    // 'idle' ở đây nghĩa snapshot đang chờ đã mất hiệu lực.
    // Data hiện có vẫn được giữ; UI có thể yêu cầu refresh mới.
    listLoad: { kind: 'idle' }
  };
}
```

Hàm này **không thật sự abort HTTP**; nó ngăn reducer chấp nhận response cũ. Muốn tiết kiệm network thì Effect có thêm cancellation/invalidation policy theo action.

Nếu hệ thống có nhiều bộ lọc/trang đồng thời, một `pendingListRequestId` chung không đủ; cần request IDs hoặc query cache **theo key**. Ví dụ đang cố ý mô hình **một danh sách hiện hành**.

### 12.3. `createReducer` dùng adapter operations

```ts
// products.reducer.ts
import { createFeature, createReducer, on } from '@ngrx/store';
import { productsAdapter } from './products.adapter';
import {
  ProductsState, initialProductsState
} from './products.state';
import {
  productsListRequested, productsListSucceeded,
  productsListFailed, productCreated, productPatched,
  productDeleted, productUpserted,
  productSelected, productsCleared
} from './products.actions';

function invalidatePendingList(state: ProductsState): ProductsState {
  return state.pendingListRequestId === null
    ? state
    : {
        ...state,
        pendingListRequestId: null,
        listLoad: { kind: 'idle' }
      };
}

export const productsFeature = createFeature({
  name: 'products',
  reducer: createReducer(
    initialProductsState,

    on(productsListRequested, (state, { requestId }) => ({
      ...state,
      pendingListRequestId: requestId,
      listLoad: { kind: 'loading' as const }
    })),

    on(productsListSucceeded, (state, { requestId, products }) => {
      if (state.pendingListRequestId !== requestId ||
          state.listLoad.kind !== 'loading') {
        return state; // List response cũ không được ghi đè mutation.
      }

      return productsAdapter.setAll(products, {
        ...state,
        pendingListRequestId: null,
        listLoad: { kind: 'ready' as const }
      });
    }),

    on(productsListFailed, (state, { requestId, message }) => {
      if (state.pendingListRequestId !== requestId) {
        return state;
      }

      return {
        ...state,
        pendingListRequestId: null,
        listLoad: { kind: 'error' as const, message }
      };
    }),

    on(productCreated, (state, { product }) =>
      productsAdapter.addOne(
        product,
        invalidatePendingList(state)
      )
    ),

    on(productPatched, (state, { update }) =>
      productsAdapter.updateOne(
        update,
        invalidatePendingList(state)
      )
    ),

    on(productUpserted, (state, { product }) =>
      productsAdapter.upsertOne(
        product,
        invalidatePendingList(state)
      )
    ),

    on(productDeleted, (state, { id }) => {
      const next = productsAdapter.removeOne(
        id,
        invalidatePendingList(state)
      );

      return next.selectedId === id
        ? { ...next, selectedId: null }
        : next;
    }),

    on(productSelected, (state, { id }) => ({
      ...state,
      selectedId: id
    })),

    on(productsCleared, state =>
      productsAdapter.removeAll({
        ...state,
        selectedId: null,
        pendingListRequestId: null,
        listLoad: { kind: 'idle' }
      })
    )
  )
});
```

**Chú ý:** `invalidatePendingList` chỉ chạy khi có action mutation. Vì các action `productCreated/productPatched/productUpserted/productDeleted` ở đây đại diện cho **mutation đã được xác nhận**, ta không vô hiệu hóa list chỉ vì user vừa bấm “Lưu” nhưng request có thể thất bại. Nếu chọn optimistic update, thời điểm invalidation và rollback phải được thiết kế lại.

### 12.4. Bảng quyết định theo action

| Action reducer nhận | Thao tác | Ý nghĩa |
|---|---|---|
| `productsListRequested(r1)` | Đặt loading/requestId | Đang chờ snapshot list |
| `productsListSucceeded(r1, all)` | `setAll` khi r1 hiện hành | Thay snapshot danh sách |
| `productCreated(product)` | `addOne` | Thêm entity đã được backend xác nhận |
| `productPatched(update)` | `updateOne` | Chỉ sửa ID đã tồn tại |
| `productUpserted(product)` | `upsertOne` | Sáp nhập entity canonical từ backend |
| `productDeleted(id)` | `removeOne` + clear selection nếu cần | Bỏ entity khỏi collection |
| `productsCleared` | `removeAll` + reset metadata | Ranh giới phiên/tenant |
| `productSelected(id)` | Chỉ đổi `selectedId` | Không mutate entities |

Khi thêm một loại event, **chọn adapter operation theo contract** rồi test trường hợp ID chưa có/đã có, không tùy ý dùng `upsertOne` cho tất cả.

## 13. Selectors đọc EntityState, không sao chép dữ liệu

Adapter cung cấp các selectors cốt lõi. Kết hợp với `createFeature` để chọn đúng feature slice.

```ts
// products.selectors.ts
import { createSelector } from '@ngrx/store';
import { productsAdapter } from './products.adapter';
import { productsFeature } from './products.reducer';

export const {
  selectIds,
  selectEntities,
  selectAll,
  selectTotal
} = productsAdapter.getSelectors(
  productsFeature.selectProductsState
);

export const selectSelectedProduct = createSelector(
  selectEntities,
  productsFeature.selectSelectedId,
  (entities, id) => id === null ? null : entities[id] ?? null
);

export const selectAvailableProducts = createSelector(
  selectAll,
  products => products.filter(product => product.stock > 0)
);

export const selectAvailableCount = createSelector(
  selectAvailableProducts,
  products => products.length
);
```

`selectAll` dựa vào `ids` và `entities`. `selectTotal` là số entity trong collection **đã được Store giữ**, không mặc định là tổng số sản phẩm trên toàn server khi backend phân trang.

### 13.1. Chọn entity sau khi đã xóa

Nếu P02 đang được chọn rồi reducer nhận `productDeleted({id:'P02'})`:

- `removeOne` xóa P02 khỏi dictionary.
- Reducer đặt `selectedId: null`.
- `selectSelectedProduct` trả `null`.
- Component đọc Signal mới và không còn hiển thị chi tiết P02.

Không cần thêm một `effect` Angular làm việc “nếu selected không tồn tại thì dispatch clear” — đó là vòng phản ứng không cần thiết. Ràng buộc này thuộc reducer.

### 13.2. Giữ reference khi dữ liệu không liên quan đổi

Nếu một action chỉ đổi `selectedId`, dictionary entities không cần được tạo lại. `selectAll` có thể dùng lại kết quả nếu đầu vào liên quan giữ nguyên; `selectSelectedProduct` cập nhật theo ID mới.

Memoization của selectors **không phải server cache**. Nó tối ưu phép chiếu từ state; TTL/refetch vẫn phải do data layer quyết định.

### 13.3. Không `sort` trực tiếp array từ selector

```ts
// Không mutate array được memoize:
const bad = createSelector(
  selectAll,
  products => products.sort((a, b) => a.price - b.price)
);

// Đúng:
const selectSortedByPrice = createSelector(
  selectAll,
  products => [...products].sort((a, b) => a.price - b.price)
);
```

Dù `selectAll` tạo array từ `ids`, selector khác có thể đang chia sẻ chính reference ấy. `sort` tại chỗ làm thay đổi dữ liệu read model ngoài một hành động cập nhật Store.

## 14. Angular OnPush đọc Store qua `selectSignal`

Component không cần subscribe vào Store chỉ để gán một array writable.

```ts
// products-page.component.ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { Store } from '@ngrx/store';
import {
  productSelected, productsListRequested
} from './products.actions';
import {
  selectAll, selectAvailableCount,
  selectSelectedProduct
} from './products.selectors';

@Component({
  selector: 'app-products-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button type="button" (click)="refresh()">
      Tải danh sách
    </button>

    <p>Số sản phẩm còn hàng: {{ availableCount() }}</p>

    <ul>
      @for (product of products(); track product.id) {
        <li>
          <button type="button" (click)="choose(product.id)">
            {{ product.name }} — {{ product.price }}
          </button>
        </li>
      }
    </ul>

    @if (selected(); as item) {
      <h2>Đang chọn: {{ item.name }}</h2>
      <p>Tồn kho: {{ item.stock }}</p>
    }
  `
})
export class ProductsPageComponent {
  private readonly store = inject(Store);
  private nextRequest = 0;

  readonly products = this.store.selectSignal(selectAll);
  readonly availableCount =
    this.store.selectSignal(selectAvailableCount);
  readonly selected =
    this.store.selectSignal(selectSelectedProduct);

  refresh(): void {
    this.nextRequest += 1;
    this.store.dispatch(productsListRequested({
      requestId: 'products-list-' + this.nextRequest
    }));
  }

  choose(id: string): void {
    this.store.dispatch(productSelected({ id }));
  }
}
```

`requestId` ở đây chỉ là ví dụ đơn giản trong **vòng đời một component**. Nếu một feature có nhiều nguồn dispatch hoặc có thể tạo lại component trong khi request cũ còn phát kết quả, dùng một ID generator có scope đủ rộng/duy nhất thay vì reset counter về 0. Không dùng ID ví dụ làm security token hoặc correlation ID toàn hệ thống.

### 14.1. Vì sao Signal hữu ích?

`store.selectSignal(selector)` cung cấp Signal đọc từ Store. Angular biết khi template OnPush đọc Signal được cập nhật; không cần gọi `ChangeDetectorRef.detectChanges()` sau mỗi action thành công.

### 14.2. Có cần một Signal khác giữ toàn bộ `products`?

Không, trừ khi đó là một **draft UI riêng** có owner rõ. Mẫu:

```ts
// Tránh sao chép cùng một source of truth một cách âm thầm:
readonly products = signal<Product[]>([]);

constructor() {
  store.select(selectAll).subscribe(items =>
    this.products.set([...items])
  );
}
```

sinh thêm subscription và có thể khiến UI vô tình sửa array không đồng bộ với Store. Nếu cần sửa một form draft, hãy tạo bản sao **có chủ đích** và chỉ dispatch update khi submit thành công.

## 15. Entity mutation và HTTP: xác nhận trước hay optimistic?

`productsAdapter.removeOne(...)` chỉ sửa client Store. Nó **không gửi DELETE**. Đừng dispatch action `productDeleted` từ click handler rồi gọi HTTP mà không có policy rollback.

### 15.1. Pessimistic update

```text
User nhấn "Xóa P02"
  |
productDeleteRequested(P02)
  |
Effect gọi DELETE /products/P02
  |                       |
Success                Failure
  |                       |
productDeleted(P02)    productDeleteFailed(P02, message)
  |
Reducer removeOne
```

Đây là lựa chọn đơn giản khi UI có thể chờ server xác nhận. Trong lúc chờ, nút có operation state `deleting(P02)`, không nên chỉ xóa item ngay để rồi không có cách rollback.

### 15.2. Optimistic update

```text
User nhấn "Xóa P02"
  |
productDeleteRequested(P02, r1)
  |
Reducer removeOne tạm thời
  |
Effect DELETE...
  |                       |
Success                Failure
  |                       |
Giữ trạng thái xóa      Khôi phục snapshot đúng phiên/version
```

Optimistic UI cần thêm:

- Snapshot/entity trước khi xóa, gắn `requestId`/version.
- Policy rollback khi DELETE thất bại.
- Tránh khôi phục P02 nếu user đã thực hiện thao tác khác mới hơn.
- Cách xử lý server trả 409/404 hoặc một command đã commit dù client timeout.
- Tránh giữ snapshot trong action/log có dữ liệu nhạy cảm không cần thiết.

**Kết luận:** adapter giúp thao tác bất biến nhưng **không tự rollback và không tự giải quyết conflict**.

### 15.3. Upsert response thành công từ backend

Khi backend trả entity đầy đủ, một Effect có thể phát:

```ts
productUpserted({ product: canonicalProduct });
```

Reducer `upsertOne` thêm hoặc cập nhật theo ID, giảm sự phụ thuộc vào việc entity đó đã có trong collection hay chưa. Nhưng nếu response cũ đến muộn, vẫn cần request ID/version guard.

## 16. Ví dụ Effects kết nối API với reducer

Ta viết một gateway nhỏ cho list/create/update/delete và các actions yêu cầu riêng. Ví dụ này dùng **pessimistic mutation**: chỉ dispatch kết quả `productCreated/productUpserted/productDeleted` sau khi server đã trả thành công.

### 16.1. Hợp đồng data-access

```ts
// products.api.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { Product } from './products.model';

export type NewProduct = Omit<Product, 'id'>;
export type ProductPatch =
  Partial<Pick<Product, 'name' | 'price' | 'stock' | 'details'>>;

@Injectable({ providedIn: 'root' })
export class ProductsApi {
  private readonly http = inject(HttpClient);
  private readonly base = '/api/products';

  list(): Observable<Product[]> {
    return this.http.get<Product[]>(this.base);
  }

  create(input: NewProduct): Observable<Product> {
    return this.http.post<Product>(this.base, input);
  }

  patch(id: string, changes: ProductPatch): Observable<Product> {
    return this.http.patch<Product>(
      this.base + '/' + encodeURIComponent(id),
      changes
    );
  }

  remove(id: string): Observable<void> {
    return this.http.delete<void>(
      this.base + '/' + encodeURIComponent(id)
    );
  }
}
```

HTTP trả `Product` theo contract. Trong hệ thống thực, cần validate/normalize DTO trước khi đưa vào Store nếu nguồn không đảm bảo runtime schema hoặc có các object mutable chia sẻ.

### 16.2. Actions yêu cầu từ UI

```ts
// products-commands.actions.ts
import { createAction, props } from '@ngrx/store';
import { NewProduct, ProductPatch } from './products.api';

export const productCreateRequested = createAction(
  '[Products Page] Create Requested',
  props<{ requestId: string; input: NewProduct }>()
);

export const productPatchRequested = createAction(
  '[Products Page] Patch Requested',
  props<{
    requestId: string;
    id: string;
    changes: ProductPatch;
  }>()
);

export const productDeleteRequested = createAction(
  '[Products Page] Delete Requested',
  props<{ requestId: string; id: string }>()
);

export const productCommandFailed = createAction(
  '[Products API] Command Failed',
  props<{
    requestId: string;
    id: string | null;
    operation: 'create' | 'patch' | 'delete';
    message: string;
  }>()
);
```

Ở đây `productCommandFailed` là action lỗi dùng chung, ví dụ chưa mô hình `pendingMutationsById`; production cần operation state theo key khi nhiều hàng đang lưu/xóa đồng thời.

### 16.3. Effect tải danh sách và tạo entity

```ts
// products.effects.ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError, concatMap, map, of, switchMap
} from 'rxjs';
import { ProductsApi } from './products.api';
import {
  productsListRequested, productsListSucceeded,
  productsListFailed, productCreated, productDeleted,
  productUpserted
} from './products.actions';
import {
  productCreateRequested, productPatchRequested,
  productDeleteRequested, productCommandFailed
} from './products-commands.actions';

@Injectable()
export class ProductsEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(ProductsApi);

  readonly loadList$ = createEffect(() =>
    this.actions$.pipe(
      ofType(productsListRequested),
      switchMap(({ requestId }) =>
        this.api.list().pipe(
          map(products => productsListSucceeded({
            requestId, products
          })),
          catchError(() => of(productsListFailed({
            requestId,
            message: 'Không thể tải danh sách'
          })))
        )
      )
    )
  );

  readonly create$ = createEffect(() =>
    this.actions$.pipe(
      ofType(productCreateRequested),
      concatMap(({ requestId, input }) =>
        this.api.create(input).pipe(
          map(product => productCreated({ product })),
          catchError(() => of(productCommandFailed({
            requestId,
            id: null,
            operation: 'create',
            message: 'Không tạo được sản phẩm'
          })))
        )
      )
    )
  );

  readonly patch$ = createEffect(() =>
    this.actions$.pipe(
      ofType(productPatchRequested),
      concatMap(({ requestId, id, changes }) =>
        this.api.patch(id, changes).pipe(
          // Server trả FULL Product canonical; upsert hợp lệ.
          map(product => productUpserted({ product })),
          catchError(() => of(productCommandFailed({
            requestId, id,
            operation: 'patch',
            message: 'Không cập nhật được sản phẩm'
          })))
        )
      )
    )
  );

  readonly delete$ = createEffect(() =>
    this.actions$.pipe(
      ofType(productDeleteRequested),
      concatMap(({ requestId, id }) =>
        this.api.remove(id).pipe(
          map(() => productDeleted({ id })),
          catchError(() => of(productCommandFailed({
            requestId, id,
            operation: 'delete',
            message: 'Không xóa được sản phẩm'
          })))
        )
      )
    )
  );
}
```

**Giải thích:**

- `loadList$` dùng `switchMap` vì UI chỉ cần **lượt tải danh sách hiện hành**. Ngay cả khi request cũ không hủy được từ một đường khác, reducer còn so `pendingListRequestId`.
- `create$/patch$/delete$` minh họa `concatMap`: các command **cùng loại trong từng Effect** được xử lý tuần tự, tránh drop vì `switchMap`. Chúng **không** tự đồng bộ chéo ba Effect với nhau; nếu một entity có thể được patch rồi delete chồng lấn, cần coordination/version policy rõ hơn.
- `catchError` nằm trong inner, nên lỗi một HTTP không kết thúc outer action stream.
- `productCreated`/`productUpserted`/`productDeleted` chỉ được phát sau HTTP thành công.
- `productCommandFailed` phải được một reducer/notification handler có chủ đích xử lý trong ứng dụng đầy đủ; mã ở phần 12 chỉ quản lý collection và list-load, **chưa** thiết kế toàn bộ UI command status.

### 16.4. Cấu hình providers

```ts
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore, provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { productsFeature } from './products.reducer';
import { ProductsEffects } from './products.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore(),
    provideState(productsFeature),
    provideEffects(ProductsEffects)
  ]
};
```

Đây là ví dụ root registration. Với lazy route có providers feature riêng, dùng `provideState`/`provideEffects` ở đúng route scope và kiểm lifetime thực tế; rời route không mặc định khiến root Store mất slice ngay.

## 17. Race condition: GET cũ không được ghi đè mutation mới

Một lỗi thường bị bỏ qua khi dùng `setAll`:

```text
t0: productsListRequested('r1') → GET list bắt đầu
t1: productCreated(P04)         → POST đã thành công, addOne P04
t2: GET r1 trả snapshot cũ      → nếu setAll không guard, P04 mất!
```

Reducer phần 12 xử lý bằng cách:

1. `productCreated` gọi `invalidatePendingList`.
2. `pendingListRequestId` chuyển từ `'r1'` sang `null`.
3. `productsListSucceeded({requestId:'r1'})` tới sau sẽ **bị bỏ qua**.
4. P04 vẫn nằm trong collection.

### 17.1. Request ID chỉ bảo vệ identity của lượt, không bảo vệ version domain

Có hai tình huống khác:

- GET A và GET B cùng load list; `switchMap` ưu tiên B, request ID tránh chấp nhận A.
- Một patch giá v5 đã commit, nhưng một sự kiện đồng bộ từ cache v4 tới sau; nếu đều `productUpserted` mà không có version check, v4 vẫn có thể ghi đè v5.

Với yêu cầu đồng bộ nhiều nguồn, cân nhắc `version`/`updatedAt` do backend cung cấp. Chỉ tin vào timestamp **có hợp đồng về độ tin cậy**, không dùng `Date.now()` trên client để phán đoán thứ tự commit server.

### 17.2. Không upsert một bản ghi mà không kiểm context

Nếu hai tenant đều có `P01`, một action upsert từ context A đến sau khi app chuyển sang B có thể làm lộ dữ liệu. Cần:

- Identity key theo tenant.
- Reset cache khi auth context đổi.
- Request/session/tenant guard ở reducer/effect.
- Backend authorization cho mọi request.

Adapter chỉ làm việc với key mà bạn cung cấp, không biết user nào có quyền đọc dữ liệu.

### 17.3. Mutation optimistic cần khôi phục đúng phiên

Giả sử user xóa P02 tạm thời, server trả lỗi, nhưng trong lúc chờ user đã tải list mới nơi P02 thật sự không còn tồn tại. Một rollback ngây thơ `addOne(oldP02)` có thể **hồi sinh entity sai**. Rollback phải kiểm `requestId`/version hoặc refetch snapshot có thẩm quyền.

## 18. Unit test adapter và reducer với Jasmine

Điểm mạnh của Entity adapter là reducer có thể được test **như hàm thuần**: không cần HTTP, Router hay TestBed.

### 18.1. Test fixture thuần và rõ

```ts
// products.reducer.spec.ts
import {
  initialProductsState
} from './products.state';
import {
  productsFeature
} from './products.reducer';
import {
  productCreated, productPatched, productDeleted,
  productUpserted, productSelected,
  productsListRequested, productsListSucceeded
} from './products.actions';
import { Product } from './products.model';

const reducer = productsFeature.reducer;

const p01: Product = {
  id: 'P01',
  name: 'Bàn phím',
  price: 400,
  stock: 12,
  details: { category: 'peripheral', tags: ['keyboard'] }
};

const p02: Product = {
  id: 'P02',
  name: 'Chuột',
  price: 250,
  stock: 0,
  details: { category: 'peripheral', tags: ['mouse'] }
};

const p03: Product = {
  id: 'P03',
  name: 'Màn hình',
  price: 2500,
  stock: 6,
  details: { category: 'display', tags: [] }
};
```

### 18.2. Test addOne không mutate đầu vào

```ts
describe('Products reducer - add', () => {
  it('thêm P01 với ids/entities đồng bộ', () => {
    const before = initialProductsState;
    const after = reducer(
      before,
      productCreated({ product: p01 })
    );

    expect(after.ids).toEqual(['P01']);
    expect(after.entities['P01']).toEqual(p01);

    // State trước không bị adapter sửa trực tiếp.
    expect(before.ids).toEqual([]);
    expect(before.entities['P01']).toBeUndefined();
    expect(after).not.toBe(before);
  });

  it('add trùng ID không phải update price', () => {
    const first = reducer(
      initialProductsState,
      productCreated({ product: p01 })
    );

    const duplicate: Product = { ...p01, price: 999 };
    const second = reducer(
      first,
      productCreated({ product: duplicate })
    );

    expect(second.ids).toEqual(['P01']);
    expect(second.entities['P01']?.price).toBe(400);
  });
});
```

Không assert mọi no-op luôn trả **cùng root object reference** ở mọi phiên bản adapter; test nội dung và bất biến là hợp đồng cần thiết. Nếu dự án dựa vào identity optimization cụ thể, kiểm với version thực.

### 18.3. Test updateOne chỉ sửa ID tồn tại

```ts
it('update P01 mà giữ P02 và state cũ', () => {
  const withP01 = reducer(
    initialProductsState,
    productCreated({ product: p01 })
  );
  const before = reducer(
    withP01,
    productCreated({ product: p02 })
  );

  const after = reducer(
    before,
    productPatched({
      update: { id: 'P01', changes: { price: 420 } }
    })
  );

  expect(after.entities['P01']?.price).toBe(420);
  expect(after.entities['P01']?.name).toBe('Bàn phím');
  expect(after.entities['P02']).toBe(before.entities['P02']);

  expect(before.entities['P01']?.price).toBe(400);
  expect(after.entities['P01']).not.toBe(before.entities['P01']);
});

it('update ID chưa tồn tại không sinh entity thiếu field', () => {
  const after = reducer(
    initialProductsState,
    productPatched({
      update: { id: 'P99', changes: { price: 100 } }
    })
  );

  expect(after.entities['P99']).toBeUndefined();
  expect(after.ids).toEqual([]);
});
```

### 18.4. Test remove và selection invariant

```ts
it('xóa selected P02 thì selection được clear', () => {
  let state = reducer(
    initialProductsState,
    productCreated({ product: p02 })
  );

  state = reducer(state, productSelected({ id: 'P02' }));
  const after = reducer(state, productDeleted({ id: 'P02' }));

  expect(after.ids).not.toContain('P02');
  expect(after.entities['P02']).toBeUndefined();
  expect(after.selectedId).toBeNull();
  expect(state.selectedId).toBe('P02');
});
```

Test này bắt lỗi chỉ xóa `entities` mà quên `ids` hoặc quên clear `selectedId`. Nếu UI muốn giữ selectedId dù entity bị xóa (ví dụ hiển thị thông báo “đơn đã bị xóa”), đó là **policy khác cần biểu diễn rõ trong state**.

### 18.5. Test upsert cho cả ID mới và ID cũ

```ts
it('upsert thêm P03 và cập nhật P01', () => {
  const first = reducer(
    initialProductsState,
    productCreated({ product: p01 })
  );

  const inserted = reducer(
    first,
    productUpserted({ product: p03 })
  );

  expect(inserted.ids).toContain('P03');
  expect(inserted.entities['P03']).toEqual(p03);

  const changedP01: Product = {
    ...p01,
    price: 450,
    stock: 11
  };
  const updated = reducer(
    inserted,
    productUpserted({ product: changedP01 })
  );

  expect(updated.ids.filter(id => id === 'P01').length).toBe(1);
  expect(updated.entities['P01']?.price).toBe(450);
  expect(first.entities['P01']?.price).toBe(400);
});
```

### 18.6. Test nested update không mutate tags cũ

```ts
it('thêm tag bất biến ở details', () => {
  const before = reducer(
    initialProductsState,
    productCreated({ product: p01 })
  );
  const original = before.entities['P01'];
  if (!original) throw new Error('Fixture thiếu P01');

  const after = reducer(
    before,
    productPatched({
      update: {
        id: 'P01',
        changes: {
          details: {
            ...original.details,
            tags: [...original.details.tags, 'sale']
          }
        }
      }
    })
  );

  expect(after.entities['P01']?.details.tags)
    .toEqual(['keyboard', 'sale']);
  expect(before.entities['P01']?.details.tags)
    .toEqual(['keyboard']);
  expect(after.entities['P01']?.details)
    .not.toBe(before.entities['P01']?.details);
});
```

**Quan trọng:** test này chứng minh đoạn code update **có tạo nested object/array mới**. Nó không chứng minh adapter tự deep clone mọi entity. Trong test khác có thể `Object.freeze` fixture lồng nhau để phát hiện mutation ngoài ý muốn, nhưng freeze phải có chủ đích.

## 19. Test response GET cũ không xóa entity vừa được tạo

Đây là một test rất quan trọng về **state transition**, khác với test tính bất biến.

```ts
it('GET list r1 cũ không ghi đè productCreated P04', () => {
  const p04: Product = {
    id: 'P04',
    name: 'Loa',
    price: 1000,
    stock: 5,
    details: { category: 'audio', tags: [] }
  };

  const loading = reducer(
    initialProductsState,
    productsListRequested({ requestId: 'r1' })
  );

  const afterCreate = reducer(
    loading,
    productCreated({ product: p04 })
  );

  expect(afterCreate.entities['P04']).toEqual(p04);
  expect(afterCreate.pendingListRequestId).toBeNull();

  // Snapshot cũ không chứa P04 và trả muộn.
  const afterStaleList = reducer(
    afterCreate,
    productsListSucceeded({
      requestId: 'r1',
      products: [p01, p02]
    })
  );

  expect(afterStaleList).toBe(afterCreate);
  expect(afterStaleList.entities['P04']).toEqual(p04);
  expect(afterStaleList.entities['P01']).toBeUndefined();
});
```

Tại sao P01 vẫn vắng mặt? Vì reducer **bỏ cả snapshot `r1` đã lỗi thời**, không merge một phần của nó. Sau mutation, ứng dụng có thể dispatch `productsListRequested(r2)` để lấy snapshot mới có thẩm quyền.

### 19.1. Test request mới được chấp nhận

```ts
it('GET list mới r2 có thể setAll', () => {
  let state = reducer(
    initialProductsState,
    productsListRequested({ requestId: 'r1' })
  );
  state = reducer(state, productCreated({ product: p03 }));
  state = reducer(
    state,
    productsListRequested({ requestId: 'r2' })
  );

  const next = reducer(
    state,
    productsListSucceeded({
      requestId: 'r2',
      products: [p01, p02, p03]
    })
  );

  expect(next.ids).toEqual(['P01', 'P02', 'P03']);
  expect(next.listLoad.kind).toBe('ready');
  expect(next.pendingListRequestId).toBeNull();
});
```

Nếu backend có phân trang hoặc filters, test `setAll` phải dùng **đúng hợp đồng snapshot**. Không khẳng định page 2 là “toàn bộ danh sách” trong khi có nhiều trang.

## 20. HTTP integration tests cho mutation pessimistic

Reducer tests chỉ kiểm biến đổi state; chúng không bảo đảm Effect thật sự gọi endpoint đúng URL/method hay chỉ dispatch result sau success.

### 20.1. Cấu hình TestBed

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { Store, provideState, provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { productsFeature } from './products.reducer';
import { ProductsEffects } from './products.effects';
import { productCreated } from './products.actions';
import { Product } from './products.model';
import {
  productCreateRequested, productPatchRequested,
  productDeleteRequested
} from './products-commands.actions';

const p01: Product = {
  id: 'P01',
  name: 'Bàn phím',
  price: 400,
  stock: 12,
  details: { category: 'peripheral', tags: ['keyboard'] }
};

describe('Products Effects + EntityState', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore(),
        provideState(productsFeature),
        provideEffects(ProductsEffects),
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  afterEach(() => {
    TestBed.inject(HttpTestingController)
      .verify({ ignoreCancelled: true });
  });

  // Các test dưới đây thuộc describe này.
});
```

`provideHttpClientTesting` phải được cấp sau `provideHttpClient` để mock backend thay HTTP transport. Nếu ứng dụng có interceptors/feature route providers, cấu hình test cần bao phủ chúng theo yêu cầu tích hợp.

### 20.2. Create chỉ thêm sau HTTP thành công

```ts
it('POST trả entity đầy đủ rồi addOne', () => {
  const store = TestBed.inject(Store);
  const http = TestBed.inject(HttpTestingController);

  store.dispatch(productCreateRequested({
    requestId: 'create-1',
    input: {
      name: 'Bàn phím',
      price: 400,
      stock: 12,
      details: { category: 'peripheral', tags: ['keyboard'] }
    }
  }));

  // Pessimistic: trước khi server trả, entity chưa có.
  const before = store.selectSignal(
    productsFeature.selectEntities
  )();
  expect(before['P01']).toBeUndefined();

  const req = http.expectOne('/api/products');
  expect(req.request.method).toBe('POST');

  req.flush({
    id: 'P01',
    name: 'Bàn phím',
    price: 400,
    stock: 12,
    details: { category: 'peripheral', tags: ['keyboard'] }
  });

  const after = store.selectSignal(
    productsFeature.selectEntities
  )();
  expect(after['P01']?.price).toBe(400);
});
```

### 20.3. Patch trả canonical full entity rồi upsert

```ts
it('PATCH chỉ commit entity sau success', () => {
  const store = TestBed.inject(Store);
  const http = TestBed.inject(HttpTestingController);

  store.dispatch(productPatchRequested({
    requestId: 'patch-1',
    id: 'P01',
    changes: { price: 420 }
  }));

  const req = http.expectOne('/api/products/P01');
  expect(req.request.method).toBe('PATCH');
  expect(req.request.body).toEqual({ price: 420 });

  // API trả full snapshot canonical, không chỉ { price }.
  req.flush({
    id: 'P01',
    name: 'Bàn phím',
    price: 420,
    stock: 12,
    details: { category: 'peripheral', tags: ['keyboard'] }
  });

  expect(store.selectSignal(
    productsFeature.selectEntities
  )()['P01']?.price).toBe(420);
});
```

Vì Effect dùng `productUpserted`, P01 có thể được thêm nếu collection chưa có (ví dụ chưa tải danh sách). Nếu yêu cầu business chỉ được sửa một ID đã tải, hãy thay đổi contract/reducer để xử lý tình huống đó một cách có chủ đích.

### 20.4. Delete thất bại không được xóa local entity

```ts
it('DELETE 500 không dispatch productDeleted', () => {
  const store = TestBed.inject(Store);
  const http = TestBed.inject(HttpTestingController);

  // Preload fixture bằng action success đã được định nghĩa.
  store.dispatch(productCreated({ product: p01 }));

  store.dispatch(productDeleteRequested({
    requestId: 'delete-1',
    id: 'P01'
  }));

  const req = http.expectOne('/api/products/P01');
  expect(req.request.method).toBe('DELETE');

  req.flush(
    { message: 'Server error' },
    { status: 500, statusText: 'Server Error' }
  );

  expect(store.selectSignal(
    productsFeature.selectEntities
  )()['P01']).toEqual(p01);
});
```

`productCreated` và fixture `p01` đã được khai báo ở đầu file spec trong phần 20.1. Test chỉ xác minh **collection không bị xóa khi HTTP thất bại**; ứng dụng hoàn chỉnh còn cần assert `productCommandFailed` được hiển thị/ghi nhận ở operation state.

### 20.5. DELETE thành công mới remove entity

```ts
it('DELETE 204 xóa P01 khỏi collection', () => {
  const store = TestBed.inject(Store);
  const http = TestBed.inject(HttpTestingController);

  store.dispatch(productCreated({ product: p01 }));
  store.dispatch(productDeleteRequested({
    requestId: 'delete-2',
    id: 'P01'
  }));

  http.expectOne('/api/products/P01')
    .flush(null, { status: 204, statusText: 'No Content' });

  expect(store.selectSignal(
    productsFeature.selectEntities
  )()['P01']).toBeUndefined();
});
```

Nếu backend trả 200 với body hoặc 204 không body, test phải phản ánh contract thực. `HttpClient.delete<void>` không đòi nội dung body ở response 204.

## 21. Sorted adapter và thứ tự hiển thị

`createEntityAdapter` có thể nhận `sortComparer`:

```ts
const sortedProductsAdapter = createEntityAdapter<Product>({
  selectId: p => p.id,
  sortComparer: (a, b) =>
    a.name.localeCompare(b.name, 'vi-VN')
});
```

Khi dùng sorted adapter, thứ tự `ids` phục vụ collection theo comparator (và thao tác cập nhật có thể ảnh hưởng vị trí nếu sort key đổi). Nhưng:

- Nếu UI cho user đổi `sortBy='price'|'name'`, một comparator cố định trong adapter không biểu diễn được mọi lựa chọn; cân nhắc selector sort.
- Nếu backend trả đúng thứ tự ranking/pagination, sort tự động trong adapter có thể phá thứ tự sản phẩm do server quyết định.
- Comparator nên có kết quả nhất quán, không phụ thuộc mutable global như `currentLocale` nếu locale không được đưa vào state/contract.
- Đừng sửa trực tiếp `ids.sort(...)` trong selector/component để ép thứ tự.

Trong ví dụ xuyên suốt, `sortComparer:false` và `selectSortedByPrice` là cách có chủ đích để sắp xếp **read model** theo UI mà không thay entity state gốc.

## 22. Những lỗi thường gặp khi thêm/cập nhật/xóa/upsert

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Gọi `addOne` nhưng giá P01 không đổi | Add bỏ qua ID đã có | Dùng `updateOne`, `upsertOne` hoặc `setOne` đúng contract |
| `updateOne` P99 không tạo hàng | Update chỉ sửa entity hiện có | Nếu có full entity mới, dùng upsert/add có chủ đích |
| `upsertOne` tạo entity thiếu name/details | Ép kiểu patch thành `Product` đầy đủ | Không insert từ partial patch |
| Một trường `details` khác biến mất | Merge **nông**, object nested bị thay | Tạo `details:{...old.details,...}` theo domain |
| Xóa entity nhưng detail vẫn hiển thị | `selectedId`/read model còn cũ | Clear selection trong reducer hoặc policy not-found rõ |
| `setAll(page2)` làm mất page1 | Xem một trang là full snapshot | Dùng cache theo query/page hoặc upsertMany |
| GET cũ ghi đè sản phẩm vừa tạo | Thiếu request ID/version guard | Vô hiệu hóa pending snapshot, refetch |
| WebSocket event cũ upsert đè giá mới | Không so version server | Version guard/ordering policy |
| Giá đổi nhưng selector không phản ứng | Mutation cùng reference | Immutable update qua adapter |
| Dùng `sort` trên mảng selector | Mutate read model memoized | Copy array rồi sort |
| Truyền object mutable vào `addOne` rồi sửa sau | Adapter không deep clone | Normalize/copy ở input boundary |
| Update `id` bằng patch | Sai identity/index, có thể collision | Domain migration có kiểm soát |
| Key P01 đụng giữa tenant A/B | Identity thiếu tenant | Composite key, scope reset, auth checks |
| Reducer trực tiếp gọi POST/DELETE | Mất purity, khó test | Effect/gateway I/O, result action |
| Dispatch `productDeleted` ngay khi click nhưng không rollback | Optimistic update chưa có policy | Pessimistic hoặc optimistic có snapshot/version |
| Dùng `switchMap` cho mọi save | Hủy consumer, không rollback backend | Concurrency theo nghiệp vụ, idempotency |
| Dùng một `isSaving` cho nhiều hàng | Hàng B tắt spinner của A | Operation state theo key/request ID |
| ListLoad error nhưng reducer dùng `setAll([])` | Che lỗi network thành danh sách rỗng | Trạng thái error riêng |
| Lỗi HTTP làm Effect ngừng nhận action | `catchError` ngoài outer stream | `catchError` trong từng inner |
| Không reset dữ liệu sau logout | Store/cache sống xuyên session | `removeAll` + reset metadata + invalidate requests |
| Unit test chỉ kiểm kết quả cuối | Không phát hiện mutation input và race | Assert trước/sau, references, late response |
| Component root đọc lazy feature chưa đăng ký | Slice `products` chưa có | Scope selectors theo feature đã đăng ký |
| Tưởng adapter tự gọi server | Nhầm state update với I/O | Tách action request/result và gateway |

### 22.1. Trình tự chẩn đoán khi entity “biến mất”

```text
Entity P04 vừa tạo bỗng mất?
           |
  Backend POST đã thành công?
       /             \
     Không            Có
      |                |
  UI optimistic?   productCreated đã dispatch?
                       |
                 Reducer addOne có chạy?
                       |
               Sau đó có setAll/clear không?
                       |
                GET cũ có requestId guard?
                       |
               Cache key/tenant có đúng?
                       |
                Selector selectEntities đúng?
                       |
               OnPush template đọc Signal?
```

Đừng vội thêm `detectChanges()` hoặc refresh toàn trang; trước hết xác định **record có còn trong Store không**, action nào đã cập nhật collection và có một snapshot lỗi thời đến sau không.

## 23. Bài tập thực hành

### Bài A — Phân biệt add, update, upsert, set

Cho collection ban đầu có P01 giá 400, P02 giá 250. Hãy trả lời kết quả:

1. `addOne(P01 giá 500)`.
2. `updateOne({id:'P01',changes:{price:500}})`.
3. `updateOne({id:'P09',changes:{price:100}})`.
4. `upsertOne(P03 đầy đủ)`.
5. `setAll([P02 đầy đủ])`.

Tại sao `setAll` nguy hiểm nếu response là page 2 của một danh sách có nhiều trang?

<details>
<summary>Đáp án bài A</summary>

1. `addOne` gặp ID đã tồn tại, giữ bản P01 cũ (không dùng add để thay giá).
2. `updateOne` đổi P01 thành giá 500, giữ các field khác.
3. `updateOne` không tạo P09 vì chưa tồn tại.
4. `upsertOne` thêm P03 vì chưa có; nếu P03 đã có, áp dụng merge nông các field.
5. `setAll` chỉ giữ collection gồm P02; P01 và những entity không nằm trong snapshot bị xóa khỏi `ids/entities`.

Nếu API chỉ trả page 2, `setAll` sẽ làm mất page 1 đã cache. Cần chọn collection theo page, cache theo query key, hoặc merge đúng bằng `upsertMany` kèm indexes riêng.

</details>

### Bài B — Cập nhật nested data bất biến

State có:

```ts
const current: Product = {
  id: 'P01',
  name: 'Bàn phím',
  price: 400,
  stock: 12,
  details: {
    category: 'peripheral',
    tags: ['keyboard']
  }
};
```

Hãy viết `Update<Product>` để thêm tag `sale` mà **không sửa** `current.details.tags`. Trả lời vì sao `details.tags.push('sale')` là sai và adapter không tự deep clone.

<details>
<summary>Đáp án bài B</summary>

```ts
import { Update } from '@ngrx/entity';

const update: Update<Product> = {
  id: current.id,
  changes: {
    details: {
      ...current.details,
      tags: [...current.details.tags, 'sale']
    }
  }
};

// Trong reducer:
const next = productsAdapter.updateOne(update, state);
```

`push` sửa mảng cũ, có thể là mảng mà `state.entities['P01']` và selectors đang giữ. `updateOne` chỉ merge field cấp entity; nó không tự clone/merge sâu mọi cấu trúc lồng nhau. Cần tạo object `details` và array `tags` mới có chủ đích.

</details>

### Bài C — GET stale ghi đè mutation

Chuỗi sự kiện:

```text
t0 productsListRequested({requestId:'r1'})
t1 productCreated({product:P04})
t2 productsListSucceeded({requestId:'r1', products:[P01,P02]})
t3 productsListRequested({requestId:'r2'})
t4 productsListSucceeded({requestId:'r2', products:[P01,P02,P04]})
```

Hãy xác định state sau `t2` và `t4` theo reducer ở phần 12. Vì sao chỉ dùng `switchMap` trong một Effect chưa đủ làm quy tắc commit của mọi nguồn?

<details>
<summary>Đáp án bài C</summary>

Ở `t1`, reducer thêm P04 và đặt `pendingListRequestId=null` để vô hiệu hóa snapshot đang chờ. Ở `t2`, action `r1` không còn khớp nên reducer **bỏ qua** `setAll`: P04 vẫn tồn tại, P01/P02 chưa tự xuất hiện nếu trước đó Store chưa giữ.

Ở `t3`, r2 là request mới. Ở `t4`, requestId khớp, reducer `setAll([P01,P02,P04])` và `listLoad.kind='ready'`.

`switchMap` quản lý subscription trong **một pipeline**. Kết quả cũ vẫn có thể được dispatch từ cache, service khác, WebSocket hoặc mutation song song. Reducer guard giữ invariant tại **nơi commit state**.

</details>

### Bài D — Chọn pessimistic hay optimistic delete

Một sản phẩm P02 đang được chọn. Người dùng nhấn “Xóa” nhưng server có thể trả HTTP 500. Product có version do backend cung cấp; trong lúc chờ DELETE, người dùng có thể vào màn hình khác. Hãy đề xuất:

1. Phương án đơn giản an toàn nhất.
2. Nếu cần optimistic UI, phải lưu gì để rollback?
3. Thao tác adapter và selection sau DELETE thành công.
4. Các test tối thiểu.

<details>
<summary>Đáp án bài D</summary>

1. Phương án đơn giản là **pessimistic**: dispatch `productDeleteRequested`; chỉ sau server success mới dispatch `productDeleted` và gọi `removeOne` trong reducer. HTTP thất bại thì entity vẫn ở Store và UI hiện lỗi.
2. Optimistic cần lưu snapshot/version trước khi xóa, `requestId`, key tenant/entity và thứ tự tương tác để rollback **chỉ khi lượt xóa đó còn có quyền thay đổi state**. Nếu response lỗi đến sau một snapshot mới có thẩm quyền, không khôi phục mù quáng bằng `addOne(oldProduct)`.
3. `removeOne('P02')` và nếu `selectedId === 'P02'` thì đặt `selectedId=null`; selectors dẫn xuất trả null.
4. Test DELETE success → remove entity/clear selection; DELETE 500 → giữ entity; một GET cũ không hồi sinh entity sau delete; response/request cũ không ghi đè lượt mới; tenant reset không cho dữ liệu phiên trước quay lại.

</details>

## 24. Checklist thực thi và kiểm thử ranh giới bất biến

**Entity model và identity**

- [ ] `Product.id` có ổn định và nhất quán với `selectId` không?
- [ ] ID trùng/thiếu/khác tenant có được validate và xử lý theo contract?
- [ ] `ids`, `entities` có được thao tác qua adapter thay vì tự sửa từng cấu trúc?
- [ ] Có lưu `selectedId` thay vì một `selectedProduct` writable trùng lặp?
- [ ] Có phân biệt một page/filter response với full collection snapshot không?

**Ngữ nghĩa thao tác**

- [ ] `addOne` chỉ dùng khi muốn thêm ID chưa có; không kỳ vọng overwrite?
- [ ] `updateOne` chỉ dùng để sửa record đã có; không kỳ vọng insert?
- [ ] `upsertOne` chỉ dùng với entity đầy đủ có thể insert và merge nông?
- [ ] `setOne/setAll` chỉ dùng khi payload là snapshot có thẩm quyền phù hợp?
- [ ] `removeOne/removeAll` có xử lý thêm selectedId, errors, request metadata?
- [ ] `updateMany/upsertMany/removeMany` có đúng ngữ nghĩa batch, không giấu race condition?
- [ ] Có tránh đổi ID trong `changes` mà không có migration policy?

**Immutability**

- [ ] Reducer và selector không gọi `push/splice/sort` trực tiếp trên mảng trong state?
- [ ] Nested `details/tags` có được tạo object/array mới khi sửa?
- [ ] API/SDK có thể mutate object đầu vào không? Nếu có, normalize/copy ở boundary?
- [ ] Component chỉ đọc entity qua selector, gửi ý định qua action?
- [ ] Có test state **trước** không đổi sau add/update/delete/upsert?
- [ ] Có hiểu `Readonly<T>`/read-only Signal không bảo đảm deep freeze runtime?

**HTTP, cache và concurrency**

- [ ] Có tách `Requested` khỏi `Succeeded/Failed` để không commit trước server?
- [ ] Nếu optimistic update, có snapshot/version và rollback guard?
- [ ] GET list cũ có thể `setAll` đè mutation mới không? Đã dùng requestId/version guard?
- [ ] `switchMap/concatMap/mergeMap/exhaustMap` được chọn theo nghiệp vụ, không dùng mặc định cho mọi command?
- [ ] Có phân biệt client unsubscribe với backend đã rollback?
- [ ] Cache key có tính tenant/filter/page/locale khi API phụ thuộc các trường đó?
- [ ] Logout/chuyển tenant có `removeAll`/reset metadata và hủy hoặc bỏ result cũ?
- [ ] Lỗi HTTP được biểu diễn thành error state, không giả thành danh sách rỗng?

**Angular và NgRx**

- [ ] `provideStore/provideState/provideEffects` đã đăng ký đúng scope?
- [ ] Selectors `selectAll/selectEntities/selectSelectedProduct` không mutate output?
- [ ] Component OnPush đọc `store.selectSignal` hoặc `AsyncPipe` đúng cách?
- [ ] Không giả định lazy route unmount tự dọn hết root Store/entity cache?
- [ ] Không đặt HTTP hoặc dispatch trong selector/reducer?

**Kiểm thử**

- [ ] Test add mới, add trùng, update có/không có ID, remove có/không có ID?
- [ ] Test upsert vừa insert vừa update, setAll loại record không có trong snapshot?
- [ ] Test nested update giữ tags/state cũ nguyên vẹn?
- [ ] Test selection được clear khi xóa entity đang chọn?
- [ ] Test response GET stale không xóa mutation mới?
- [ ] Test HTTP POST/PATCH/DELETE chỉ dispatch result sau success và xử lý lỗi?
- [ ] Test OnPush/selector render theo state mới khi cần tích hợp?

**Ghi nhớ:** `@ngrx/entity` giúp cập nhật **`ids/entities` theo một bộ thao tác bất biến chuẩn**, nhưng không suy ra phép nào từ tên HTTP. `addOne` thêm nếu chưa có, `updateOne` sửa record đã có, `removeOne` xóa theo ID, `upsertOne` thêm hoặc cập nhật theo ID với **merge nông**; `setOne/setAll` là thao tác **thay thế snapshot**. Adapter **không deep clone toàn bộ entity**, không kiểm quyền, không tạo cache có TTL và không tự bảo vệ khỏi response đến muộn. Hãy đặt **validation ở data boundary, I/O ở Effect/gateway, invariant ở reducer và phép dẫn xuất ở selector**, rồi xác nhận bằng unit/integration tests. Đó là ranh giới bất biến giúp Angular Signals, RxJS và NgRx phối hợp mà không tạo các nguồn trạng thái mâu thuẫn.

---

### Tài liệu tham khảo

- [NgRx — Entity](https://ngrx.io/guide/entity): `EntityState`, `createEntityAdapter` và thao tác collection.
- [NgRx — EntityAdapter API](https://ngrx.io/api/entity/EntityAdapter): `addOne`, `updateOne`, `removeOne`, `upsertOne`, `setOne`, `setAll`.
- [NgRx — Entity selectors](https://ngrx.io/guide/entity/adapter): `getSelectors` và normalized state.
- [NgRx — Feature creators](https://ngrx.io/guide/store/feature-creators): `createFeature` và selectors nền.
- [NgRx — Store](https://ngrx.io/guide/store): Actions, Reducers, Selectors và state transitions.
- [NgRx — Effects](https://ngrx.io/guide/effects): điều phối I/O và result actions.
- [Angular — Signals](https://angular.dev/guide/signals): Signals và OnPush.
- [Angular — Testing HTTP](https://angular.dev/guide/http/testing): `HttpTestingController` và `provideHttpClientTesting`.
- [Angular — HttpClient](https://angular.dev/guide/http): cold Observables và request lifecycle.
- [RxJS — Operators](https://rxjs.dev/guide/operators): `switchMap`, `concatMap`, `mergeMap`, `catchError` và cancellation.
