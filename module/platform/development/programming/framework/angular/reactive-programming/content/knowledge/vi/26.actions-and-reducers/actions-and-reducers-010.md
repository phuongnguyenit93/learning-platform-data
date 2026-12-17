# Định nghĩa invariant và kiểm thử chuỗi action

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, Angular tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu lỗi thời và kiểm thử các chuyển đổi trạng thái. Khi sử dụng **NgRx Store**, mỗi action đại diện một sự kiện hoặc ý định thay đổi; **reducer** nhận state hiện tại và action để trả về state kế tiếp.

Một reducer chạy được không đồng nghĩa reducer **đúng**. Giả sử giỏ hàng có cùng `productId` xuất hiện hai lần, số lượng âm hoặc `selectedProductId` trỏ tới một sản phẩm đã bị xóa. Từng lệnh có thể trông hợp lệ khi thử riêng, nhưng **một chuỗi action** như *thêm → chọn → tăng số lượng → xóa → làm rỗng* vẫn có thể tạo state mâu thuẫn.

Bài thuộc chương **Action và reducer**, tập trung vào hai kỹ năng gắn chặt với nhau:

1. **Định nghĩa invariant** — những điều kiện phải đúng ở mọi state hợp lệ mà reducer có thể tạo ra.
2. **Kiểm thử chuỗi action** — không chỉ xem state cuối, mà kiểm tra **sau từng bước chuyển**, tính bất biến của dữ liệu nguồn và việc xử lý action không hợp lệ.

Ta sẽ viết một ví dụ NgRx có thể đọc độc lập, kiểm thử bằng Jasmine/TypeScript, rồi mở rộng sang luồng HTTP qua RxJS/Effects để nhận diện những invariant thuộc backend và những bất biến thuộc client.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **invariant**, **precondition**, **postcondition**, **transition rule** và **derived state**.
2. Viết invariant rõ ràng cho state normalized, số lượng, lựa chọn hiện hành và các trạng thái bất đồng bộ.
3. Thiết kế action creators typed bằng `createAction`/`props`, reducer thuần và cập nhật bất biến bằng `createReducer`/`on`.
4. Quyết định hành vi với action không hợp lệ: **no-op**, action rejection riêng, hay xử lý lỗi tại command boundary.
5. Viết hàm `assertCartInvariants(state)` kiểm tra **mỗi state trung gian** trong một kịch bản nhiều action.
6. Kiểm tra reducer không mutate state/action cũ, giữ tham chiếu nhánh không đổi, và cho kết quả xác định với cùng input.
7. Tạo test sinh **nhiều chuỗi action** có seed tái lập, so sánh với mô hình tham chiếu hoặc property-based testing khi phù hợp.
8. Tách invariant của Store khỏi tính đúng của I/O HTTP, xử lý request lỗi thời và command cần ACK ở Effects.
9. Đưa read model vào Angular qua `store.selectSignal`, giữ tổng số lượng dưới dạng selector thay vì một writable field thứ hai.

## 2. Từ invariant đến hợp đồng state machine

Một **invariant** là mệnh đề đúng với mọi state hợp lệ được tạo ra từ initial state qua những chuyển đổi mà hệ thống cho phép.

Với reducer thuần:

\[
S_{n+1} = R(S_n, A_n)
\]

Ta muốn:

\[
I(S_0)=\mathrm{true}
\]

và với mọi state hợp lệ cùng action được xử lý:

\[
I(S_n) \Longrightarrow I(R(S_n,A_n))
\]

Nếu cả hai điều kiện được giữ, mọi state đạt tới qua chuỗi action từ `S₀` sẽ thỏa invariant. Đây là tư duy **quy nạp trên các bước chuyển trạng thái**, không phải chỉ là một phép kiểm tra ở cuối chuỗi.

### 2.1. Các thuật ngữ cần phân biệt

| Khái niệm | Câu hỏi | Ví dụ giỏ hàng |
| --- | --- | --- |
| **Invariant** | Luôn phải đúng với state đã được chấp nhận? | Số lượng mỗi dòng là số nguyên từ 1 tới 99. |
| **Precondition** | Điều kiện nào cần có trước khi áp dụng một command? | Chỉ đổi số lượng cho product đang có trong giỏ. |
| **Transition rule** | State thay đổi như thế nào? | Thêm product đã có thì tăng quantity, không tạo dòng trùng. |
| **Postcondition** | Điều gì đúng sau một action được áp dụng? | Xóa product đang chọn thì `selectedProductId` trở thành `null`. |
| **Derived state** | Giá trị nào tính từ nguồn? | `totalQuantity = sum(line.quantity)`. |
| **Side effect** | Công việc nào không thuộc reducer thuần? | Gọi HTTP, ghi storage, điều hướng, gửi analytics. |

Một reducer có thể được mô tả như **hàm chuyển trạng thái**. Nó không tự xác nhận ý định người dùng đã được server thực hiện: state client thay đổi và HTTP mutation có ACK là **hai chuyện khác nhau**.

### 2.2. Invariant phải diễn đạt được thành phép kiểm tra

“State giỏ hàng luôn hợp lý” quá mơ hồ. Các quy tắc kiểm tra được tốt hơn:

- Mỗi `productId` xuất hiện **nhiều nhất một lần** trong `ids`.
- Mỗi ID trong `ids` có đúng một entry trong `entities`, và không có entry mồ côi.
- Mỗi `quantity` là số nguyên trong **[1, 99]**.
- Nếu `selectedProductId !== null`, nó phải là ID đang có trong `entities`.
- Nếu giỏ hàng rỗng, `selectedProductId === null`.

Các điều kiện này có thể được biến thành **hàm assert** dùng chung cho nhiều test, thay vì viết lại kỳ vọng rời rạc ở từng trường hợp.

## 3. Bài toán xuyên suốt: giỏ hàng có selection

Giả định một giỏ hàng **chỉ giữ ID và số lượng**. Giá, tên, tồn kho và quyền mua thuộc catalog/backend; chúng không được ngầm suy từ ID và không được coi là đã được backend xác nhận chỉ vì reducer thêm dòng thành công.

Mỗi product ID trong ví dụ có dạng `p-7`, `p-42` hoặc `p-chair_1`. Đây là **quy ước đầu vào** cho bài học; hệ thống thật sẽ định nghĩa ID theo hợp đồng API.

### 3.1. State tối thiểu

```ts
// cart.models.ts
export interface CartLine {
  readonly productId: string;
  readonly quantity: number;
}

export interface CartState {
  readonly ids: readonly string[];
  readonly entities: Readonly<Record<string, CartLine>>;
  readonly selectedProductId: string | null;
}

export const initialCartState: CartState = {
  ids: [],
  entities: {},
  selectedProductId: null
};
```

`ids` giữ thứ tự hiển thị, `entities` giữ các dòng theo khóa; `selectedProductId` là lựa chọn độc lập của người dùng. Ta **không lưu** `totalQuantity`, `isEmpty`, `selectedLine` vì có thể suy ra từ nguồn.

### 3.2. Tập invariant chính thức

| Mã | Invariant | Khi nào dễ vi phạm? |
| --- | --- | --- |
| **I1** | `ids` không chứa phần tử trùng. | Thêm cùng product bằng cách `ids.push` mỗi lần. |
| **I2** | `Set(ids)` bằng tập `Object.keys(entities)`. | Xóa ID nhưng quên xóa entity, hoặc ngược lại. |
| **I3** | `entities[id].productId === id` và ID hợp lệ. | Upsert nhầm key hoặc action mang ID sai shape. |
| **I4** | Mọi `quantity` là số nguyên thuộc `[1, 99]`. | Cộng quá giới hạn, nhận `NaN`, số thập phân hoặc số âm. |
| **I5** | `selectedProductId === null` hoặc tồn tại trong `entities`. | Xóa dòng đang chọn nhưng không xóa selection. |
| **I6** | Giỏ rỗng thì selection bằng `null`. | Clear chỉ xóa mảng, giữ ID đang chọn. |
| **I7** | Reducer không mutate state/action đầu vào. | `push/splice/sort` hoặc sửa object con. |

**I1–I6** là bất biến **về nội dung state**. **I7** là một hợp đồng **về cách chuyển state**, không thể xác minh đầy đủ chỉ bằng việc kiểm tra một snapshot cuối: cần so sánh dữ liệu/tham chiếu trước và sau action, runtime checks hoặc freeze input.

### 3.3. Sơ đồ trạng thái và hành vi

```text
                     add(p-7, 2)
EMPTY ---------------------------------> HAS_ITEMS
ids=[]                                    ids=[p-7]
selected=null                             quantity=2
                                             │
                                        select(p-7)
                                             ▼
                                         SELECTED
                                        selected=p-7
                                             │
                                        remove(p-7)
                                             ▼
                                           EMPTY
                                        selected=null

add invalid quantity / select unknown ID
    └── no-op: state hiện tại giữ nguyên.
```

Ta chủ động chọn policy: **action không thỏa precondition trả về state cũ (no-op)** trong ví dụ local reducer. Nếu UI cần biết tại sao lệnh bị từ chối, command boundary hoặc Effect/domain layer phải có kết quả rejection riêng; reducer không thể dùng return value trực tiếp để trả phản hồi cho component dispatch action.

## 4. Định nghĩa action có kiểu

Action nên biểu diễn **ý định cụ thể**, có payload plain/serializable, thay vì một action `setEverything({state: any})` khiến mọi nơi tự ý thay state không qua quy tắc.

```ts
// cart.actions.ts
import { createAction, props } from '@ngrx/store';

export const addProduct = createAction(
  '[Cart Page] Add Product',
  props<{ productId: string; quantity: number }>()
);

export const setProductQuantity = createAction(
  '[Cart Page] Set Product Quantity',
  props<{ productId: string; quantity: number }>()
);

export const removeProduct = createAction(
  '[Cart Page] Remove Product',
  props<{ productId: string }>()
);

export const selectProduct = createAction(
  '[Cart Page] Select Product',
  props<{ productId: string | null }>()
);

export const clearCart = createAction(
  '[Cart Page] Clear Cart'
);
```

Ví dụ:

```ts
const a1 = addProduct({ productId: 'p-7', quantity: 2 });
const a2 = selectProduct({ productId: 'p-7' });
const a3 = setProductQuantity({
  productId: 'p-7', quantity: 4
});
const a4 = removeProduct({ productId: 'p-7' });

// Mỗi action có trường type và các field payload plain.
console.log(a1.type); // [Cart Page] Add Product
```

`props` xác định **kiểu TypeScript** của action ở thời điểm compile. Nó không có nghĩa action nhận từ JSON, DevTools hoặc một nguồn ngoài chắc chắn hợp lệ ở runtime. Vì vậy reducer ví dụ vẫn kiểm tra ID và quantity trước khi cập nhật. API backend cần kiểm tra thêm product tồn tại, tồn kho và quyền của người dùng.

### 4.1. Phân biệt action event và command

Trong NgRx, action có thể mô tả **ý định** (ví dụ `'[Cart Page] Add Product'`) hoặc **sự kiện đã xảy ra** (ví dụ `'[Cart API] Save Success'`). Đừng đặt tên `SaveSuccess` khi client mới chỉ **bắt đầu** gửi HTTP. Sau một command bất đồng bộ nên có action `Requested/Success/Failure` phù hợp.

Một reducer thuần chỉ biết **state hiện tại + action**. Nó không tự biết backend đã chấp nhận thao tác hay chưa. Đây là ranh giới quan trọng giữa invariant của **bản nháp local** và invariant của **đơn hàng đã được server xác nhận**.

## 5. Reducer bảo toàn invariant sau mọi action

### 5.1. Helper kiểm tra tham số

Ta định nghĩa các precondition nhỏ, thuần:

```ts
// cart.validation.ts
export const MAX_QUANTITY = 99;

export function isValidProductId(id: string): boolean {
  return /^p-[A-Za-z0-9_-]{1,64}$/.test(id);
}

export function isValidQuantity(quantity: number): boolean {
  return Number.isSafeInteger(quantity) &&
    quantity >= 1 &&
    quantity <= MAX_QUANTITY;
}

export function hasOwnLine(
  entities: Readonly<Record<string, unknown>>,
  id: string
): boolean {
  return Object.prototype.hasOwnProperty.call(entities, id);
}
```

Quy ước ID trong ví dụ không bắt buộc ứng dụng thật dùng cùng regex. Vai trò của regex là giúp khẳng định **mọi key do reducer tạo thuộc cùng miền hợp lệ**; giới hạn `p-...` cũng tránh các khóa đặc biệt của prototype khi dùng một plain object làm dictionary.

### 5.2. Code reducer hoàn chỉnh

```ts
// cart.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  addProduct, clearCart, removeProduct,
  selectProduct, setProductQuantity
} from './cart.actions';
import { CartLine, CartState, initialCartState } from './cart.models';
import {
  hasOwnLine, isValidProductId, isValidQuantity, MAX_QUANTITY
} from './cart.validation';

export const cartReducer = createReducer(
  initialCartState,

  on(addProduct, (state, { productId, quantity }): CartState => {
    if (
      !isValidProductId(productId) ||
      !isValidQuantity(quantity)
    ) return state;

    const exists = hasOwnLine(state.entities, productId);
    const oldLine = exists ? state.entities[productId] : undefined;

    if (oldLine && oldLine.quantity + quantity > MAX_QUANTITY) {
      return state; // Precondition fail: không mutate, không ghi.
    }

    if (oldLine) {
      return {
        ...state,
        entities: {
          ...state.entities,
          [productId]: {
            ...oldLine,
            quantity: oldLine.quantity + quantity
          }
        }
      };
    }

    const newLine: CartLine = { productId, quantity };
    return {
      ...state,
      ids: [...state.ids, productId],
      entities: {
        ...state.entities,
        [productId]: newLine
      }
    };
  }),

  on(setProductQuantity, (state, {
    productId, quantity
  }): CartState => {
    if (
      !isValidProductId(productId) ||
      !isValidQuantity(quantity) ||
      !hasOwnLine(state.entities, productId)
    ) return state;

    const oldLine = state.entities[productId];
    if (oldLine.quantity === quantity) return state;

    return {
      ...state,
      entities: {
        ...state.entities,
        [productId]: { ...oldLine, quantity }
      }
    };
  }),

  on(removeProduct, (state, { productId }): CartState => {
    if (!hasOwnLine(state.entities, productId)) {
      return state;
    }

    // Delete trên BẢN SAO MỚI: không sửa state.entities.
    const nextEntities: Record<string, CartLine> = {
      ...state.entities
    };
    delete nextEntities[productId];

    return {
      ...state,
      ids: state.ids.filter(id => id !== productId),
      entities: nextEntities,
      selectedProductId:
        state.selectedProductId === productId
          ? null
          : state.selectedProductId
    };
  }),

  on(selectProduct, (state, { productId }): CartState => {
    if (productId === state.selectedProductId) {
      return state;
    }
    if (
      productId !== null &&
      !hasOwnLine(state.entities, productId)
    ) {
      return state;
    }
    return { ...state, selectedProductId: productId };
  }),

  on(clearCart, (state): CartState => {
    if (state.ids.length === 0 && state.selectedProductId === null) {
      return state;
    }
    return {
      ids: [],
      entities: {},
      selectedProductId: null
    };
  })
);
```

Để bảo toàn invariant, giả thiết đầu vào là **state ban đầu hợp lệ**, và reducer chỉ được cập nhật qua các action của feature. Nếu một cơ chế rehydration hoặc meta-reducer đưa **state hỏng** vào Store, các handler trên không nhất thiết tự chữa mọi lỗi. Dữ liệu được hydrate phải được validate/normalize tại ranh giới nhập.

### 5.3. Chứng minh ngắn theo từng action

| Action | Tại sao giữ invariant? |
| --- | --- |
| `addProduct` mới | Chỉ chấp nhận ID/quantity hợp lệ; thêm cùng ID một lần vào `ids` và `entities`. |
| `addProduct` đã tồn tại | Chỉ thay quantity khi tổng không vượt 99; không thêm ID trùng. |
| `setProductQuantity` | Chỉ sửa dòng đang có bằng quantity thuộc [1,99]; không đổi danh sách key. |
| `removeProduct` | Đồng thời bỏ ID và entity; nếu xóa item đang chọn, selection trở thành `null`. |
| `selectProduct` | Chỉ nhận `null` hoặc ID đã tồn tại. |
| `clearCart` | Đưa cả `ids`, `entities` và selection về state rỗng hợp lệ. |
| Action không thuộc feature | `createReducer` trả state không đổi nếu không có handler; invariant tiếp tục đúng. |

**Quan trọng:** Việc không mutate input không tự động chứng minh invariant nội dung. Ví dụ một reducer có thể trả object mới nhưng `quantity=-3`; đó vẫn là vi phạm I4. Ngược lại, một reducer có thể tính được nội dung state cuối đúng nhưng mutate object cũ, vi phạm I7. Cần kiểm thử **cả hai chiều**.

## 6. Hành vi với lệnh không hợp lệ: no-op hay rejection?

Trong ví dụ, action `addProduct({productId:'p-7',quantity:100})` không thỏa precondition. Reducer chọn **no-op**:

```ts
const before = initialCartState;
const after = cartReducer(
  before,
  addProduct({ productId: 'p-7', quantity: 100 })
);

console.log(after === before); // true.
```

No-op phù hợp với một state machine cục bộ đơn giản, nhưng có một giới hạn: **caller dispatch không nhận được lý do từ chối**. `store.dispatch(...)` không phải một lời gọi command trả kết quả nghiệp vụ; nó đưa action vào luồng Store.

Nếu UI cần hiển thị “Vượt giới hạn 99 sản phẩm”, có thể chọn một trong những cách sau tùy kiến trúc:

1. **Kiểm tra đầu vào ở command boundary** (facade/domain service) và trả result typed trước khi dispatch.
2. **Phát action rejected** từ một Effect/service điều phối, kèm lý do plain serializable, khi quy tắc cần ghi nhận tập trung.
3. Để **backend là authority** cho quy tắc như tồn kho/quyền mua; nhận success/failure có ACK rồi phản ánh vào Store.

Tránh dùng một `effect` theo dõi Store rồi dispatch vô hạn để “sửa” các state hỏng sau mỗi action. Cách tốt hơn là chặn điều kiện sai **trước hoặc ngay trong phép chuyển state**, với hợp đồng rõ cho UI.

### 6.1. Nếu quy tắc phức tạp, tách function thuần

Khi logic phức tạp hơn, đưa phần tính state vào một hàm:

```ts
import { CartState } from './cart.models';
import { cartReducer } from './cart.reducer';
import { addProduct } from './cart.actions';

export function tryAddProduct(
  state: CartState,
  productId: string,
  quantity: number
): CartState {
  return cartReducer(state, addProduct({ productId, quantity }));
}
```

Hàm trên chỉ minh họa cách chạy **cùng một quy tắc reducer** trong test hoặc logic thuần; nó không tự trả lý do bị từ chối. Với nghiệp vụ thật, domain function có thể trả `{ok:true,nextState} | {ok:false,reason}`, còn reducer dùng `nextState` khi thành công. Không tạo **hai bộ validation khác nhau** ở component và reducer rồi để chúng mâu thuẫn.

## 7. Selector suy ra thông tin từ state nguồn

Khi state đã bảo toàn invariant, các phép đọc có thể đơn giản. Ví dụ `selectedProductId` hợp lệ sẽ trỏ tới entry hiện có; `totalQuantity` là kết quả cộng các dòng.

```ts
// cart.selectors.ts
import {
  createFeatureSelector, createSelector
} from '@ngrx/store';
import { CartState } from './cart.models';

export const selectCartState =
  createFeatureSelector<CartState>('cart');

export const selectCartLines = createSelector(
  selectCartState,
  state => state.ids.map(id => state.entities[id])
);

export const selectTotalQuantity = createSelector(
  selectCartLines,
  lines => lines.reduce(
    (sum, line) => sum + line.quantity,
    0
  )
);

export const selectIsEmpty = createSelector(
  selectCartState,
  state => state.ids.length === 0
);

export const selectSelectedLine = createSelector(
  selectCartState,
  state => state.selectedProductId === null
    ? null
    : state.entities[state.selectedProductId] ?? null
);

export const selectCanCheckout = createSelector(
  selectCartState,
  state => state.ids.length > 0
);
```

`createFeatureSelector('cart')` yêu cầu reducer được đăng ký dưới đúng key `'cart'`. Ví dụ `selectCanCheckout` mới kiểm tra **giỏ có ít nhất một dòng**; đây không phải validation tồn kho, giá, quyền mua hoặc thanh toán. Các rule đó cần dữ liệu nguồn và backend xác nhận riêng.

### 7.1. Không lưu thêm `totalQuantity` trong Store

```text
State canonical:
  ids, entities, selectedProductId
             │
             ├─> selectCartLines
             │       └─> selectTotalQuantity
             ├─> selectIsEmpty
             └─> selectSelectedLine
```

Nếu lưu `totalQuantity` thành một writable field, mọi action `addProduct`, `setProductQuantity`, `removeProduct`, `clearCart` lại có thêm invariant phải cập nhật. Selector loại bỏ **nguồn ghi trùng**; không cần một `effect` để tự chép kết quả vào Signal riêng.

### 7.2. Tham chiếu state quan trọng với memoization

Action không làm đổi dữ liệu nên trả **cùng object `state`** là một lựa chọn hợp lý để tránh các phát/đánh giá lại không cần thiết. Khi chỉ đổi quantity của `p-7`, reducer sao chép state root, `entities` và dòng `p-7`; `ids` và các dòng khác giữ tham chiếu.

Tuy nhiên, **reference identity không phải toàn bộ invariant**. Nếu lỡ mutate state cũ rồi trả một root object mới, selector có thể phát giá trị nhưng time-travel/debug vẫn sai. Phải giữ cả **nội dung hợp lệ** lẫn **không sửa dữ liệu cũ**.

## 8. Tích hợp Store với Angular component và Signals

Khi dùng NgRx, component chỉ cần dispatch action có ý nghĩa và đọc query từ Store. Không cho component tự sửa `entities`.

```ts
// cart-panel.component.ts
import { Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import {
  addProduct, clearCart, removeProduct,
  selectProduct, setProductQuantity
} from './cart.actions';
import {
  selectCartLines, selectSelectedLine, selectTotalQuantity
} from './cart.selectors';

@Component({
  selector: 'app-cart-panel',
  standalone: true,
  template: `
    <h1>Bản nháp giỏ hàng</h1>
    <button type="button" (click)="addChair()">
      Thêm p-7
    </button>

    @for (line of lines(); track line.productId) {
      <article>
        <p>{{ line.productId }} — số lượng {{ line.quantity }}</p>
        <button type="button" (click)="select(line.productId)">
          Chọn
        </button>
        <button type="button" (click)="increase(line.productId, line.quantity)">
          Tăng số lượng
        </button>
        <button type="button" (click)="remove(line.productId)">
          Xóa
        </button>
      </article>
    } @empty {
      <p>Giỏ đang trống.</p>
    }

    <p>Tổng số lượng: {{ totalQuantity() }}</p>
    @if (selected(); as line) {
      <p>Đang chọn: {{ line.productId }}</p>
    }

    <button type="button" (click)="clear()">Xóa toàn bộ</button>
  `
})
export class CartPanelComponent {
  private readonly store = inject(Store);

  readonly lines = this.store.selectSignal(selectCartLines);
  readonly totalQuantity =
    this.store.selectSignal(selectTotalQuantity);
  readonly selected = this.store.selectSignal(selectSelectedLine);

  addChair(): void {
    this.store.dispatch(addProduct({
      productId: 'p-7',
      quantity: 1
    }));
  }

  select(productId: string): void {
    this.store.dispatch(selectProduct({ productId }));
  }

  increase(productId: string, currentQuantity: number): void {
    this.store.dispatch(setProductQuantity({
      productId,
      quantity: currentQuantity + 1
    }));
  }

  remove(productId: string): void {
    this.store.dispatch(removeProduct({ productId }));
  }

  clear(): void {
    this.store.dispatch(clearCart());
  }
}
```

Để ví dụ chạy, app phải đăng ký `provideStore({ cart: cartReducer })` hoặc feature tương đương. Component đang hiển thị **ID và số lượng**, chưa có giá/tên sản phẩm từ catalog. `Store` giữ dữ liệu canonical; `selectSignal` đọc selector thành Signals; các event từ UI là action.

`store.dispatch(...)` không trả một kết quả kiểu `{ok:false,reason:'quantity-limit'}` cho component. Với số lượng vượt 99, reducer sẽ no-op; trong hệ thống cần phản hồi người dùng, thêm một lớp command/facade có rejection rõ như mục 6.

### 8.1. Cấu hình Store và runtime checks

```ts
// app.config.ts
import { ApplicationConfig } from '@angular/core';
import { provideStore } from '@ngrx/store';
import { cartReducer } from './cart.reducer';

export const appConfig: ApplicationConfig = {
  providers: [
    provideStore(
      { cart: cartReducer },
      {
        runtimeChecks: {
          strictStateImmutability: true,
          strictActionImmutability: true,
          strictStateSerializability: true,
          strictActionSerializability: true
        }
      }
    )
  ]
};
```

Runtime checks có thể phát hiện những mutation/giá trị không phù hợp với NgRx Store tại runtime tùy phiên bản và cấu hình, nhưng **không tự chứng minh I1–I6**. Ví dụ `quantity=-2` vẫn là số serializable; chỉ validation/invariant tests của domain mới xác định nó bị cấm. Tương tự, action chứa một `productId` lạ vẫn là plain data; backend phải kiểm tra quyền thao tác thật.

## 9. Chuỗi action và bảng trace dự kiến

Test theo action đơn lẻ giúp bắt lỗi một handler; test chuỗi action kiểm tra **tương tác giữa các handler**. Hãy xét chín bước từ initial state.

| Bước | Action | IDs / quantities sau bước | Selection | Total | Điều cần chú ý |
| --- | --- | --- | --- | ---: | --- |
| S0 | Initial | Trống | `null` | 0 | I1–I6 đúng. |
| 1 | `add(p-7, 2)` | `p-7:2` | `null` | 2 | Thêm ID vào cả `ids` và `entities`. |
| 2 | `add(p-8, 1)` | `p-7:2, p-8:1` | `null` | 3 | Hai ID khác nhau. |
| 3 | `select(p-7)` | Không đổi | `p-7` | 3 | Selection trỏ tới ID tồn tại. |
| 4 | `setQuantity(p-7, 4)` | `p-7:4, p-8:1` | `p-7` | 5 | Chỉ cập nhật một dòng. |
| 5 | `add(p-8, 99)` | Không đổi | `p-7` | 5 | `1 + 99 > 99`: no-op. |
| 6 | `select(p-missing)` | Không đổi | `p-7` | 5 | ID lạ: no-op. |
| 7 | `remove(p-7)` | `p-8:1` | `null` | 1 | Xóa selection cùng ID. |
| 8 | `setQuantity(p-8, 0)` | Không đổi | `null` | 1 | Quantity 0 bị từ chối. |
| 9 | `clearCart()` | Trống | `null` | 0 | Kết thúc ở state rỗng hợp lệ. |

Hai bước 5 và 8 là **invalid inputs**; bước 6 là **invalid selection**. Nếu chỉ assert state cuối trống, reducer sai ở giữa vẫn có thể không bị phát hiện vì `clearCart` che mất lỗi. Vì vậy cần kiểm tra **sau mọi bước**.

### 9.1. Trace không phải nhật ký của selector

Một selector `selectTotalQuantity` có thể không phát notification cho ba action no-op, dù **ba action đã được dispatch**. Nếu cần audit từng ý định người dùng, phải theo dõi **action/command stream** tại owner phù hợp, không suy từ số lần selector phát hay số lần computed được đánh giá.

Khi chuỗi action được lấy từ server/queue, thời gian hoặc tính đồng thời ảnh hưởng thứ tự action đến reducer. Test cần kiểm tra **đúng thứ tự mong muốn**, không giả định mọi response HTTP đến theo thứ tự đã gửi.

## 10. Tạo bộ kiểm tra invariant dùng chung

Thay vì copy nhiều `expect` vào mỗi test, viết một hàm **thuần** trả danh sách vi phạm. Trong production có thể dùng nó làm công cụ phát hiện dữ liệu hydrate lỗi hoặc trong test; đừng gọi nó để tự động “sửa” state bằng mutation.

```ts
// cart.invariants.ts
import { CartState } from './cart.models';
import {
  hasOwnLine, isValidProductId, isValidQuantity
} from './cart.validation';

export function cartInvariantErrors(
  state: CartState
): readonly string[] {
  const errors: string[] = [];
  const ids = state.ids;
  const entityKeys = Object.keys(state.entities);

  if (new Set(ids).size !== ids.length) {
    errors.push('I1: ids có phần tử trùng');
  }

  // I2: khi IDs là duy nhất, so sánh tập key giữa hai phía.
  if (
    ids.length !== entityKeys.length ||
    ids.some(id => !hasOwnLine(state.entities, id))
  ) {
    errors.push('I2: ids và entities không đồng bộ');
  }

  for (const id of entityKeys) {
    const line = state.entities[id];
    if (
      !isValidProductId(id) ||
      line.productId !== id
    ) {
      errors.push('I3: key/productId không hợp lệ: ' + id);
    }
    if (!isValidQuantity(line.quantity)) {
      errors.push('I4: quantity không hợp lệ: ' + id);
    }
  }

  const selected = state.selectedProductId;
  if (
    selected !== null &&
    !hasOwnLine(state.entities, selected)
  ) {
    errors.push('I5: selectedProductId không tồn tại');
  }

  if (ids.length === 0 && selected !== null) {
    errors.push('I6: giỏ trống nhưng còn selection');
  }

  return errors;
}
```

Đây là hàm assert **về nội dung** I1–I6. Nó giả định đối tượng `state` có shape cơ bản `CartState`; nếu đầu vào là JSON không đáng tin có `entities=null` hoặc `ids` không phải mảng, cần **validate schema runtime trước** rồi mới gọi invariant checker. Các invariant về thời gian, tính bất biến, không phát side effect hoặc quan hệ với server cần test riêng.

### 10.1. Vì sao so sánh cả `ids` và `entities`?

Ví dụ state:

```ts
const broken = {
  ids: ['p-7'],
  entities: {
    'p-7': { productId: 'p-7', quantity: 2 },
    'p-8': { productId: 'p-8', quantity: 1 }
  },
  selectedProductId: null
};
```

Mỗi dòng có ID/quantity hợp lệ nhưng `p-8` là **entity mồ côi**, không nằm trong `ids`. Chỉ kiểm tra quantity mà không kiểm tra tính tương ứng của hai cấu trúc sẽ bỏ qua lỗi này.

### 10.2. Lưu ý về test helper

Hàm trả các lỗi dạng chuỗi để báo rõ invariant nào vi phạm. Khi test, dùng:

```ts
import { cartInvariantErrors } from './cart.invariants';
import { initialCartState } from './cart.models';

expect(cartInvariantErrors(initialCartState)).toEqual([]);
```

Ở đây `expect` là assertion trong Jasmine; `cartInvariantErrors` không phụ thuộc Jasmine nên có thể tái sử dụng ở các test và công cụ chẩn đoán khác. Đừng đặt các side effect như `console.log`/HTTP/dispatch ngay trong helper nếu mục tiêu là kiểm tra một hàm thuần.

## 11. Kiểm thử một chuỗi action theo từng bước

Một test reducer thuần không cần Angular TestBed, HTTP hoặc DI. Ta gọi trực tiếp `cartReducer` với initial state, action đầu tiên, state mới và action tiếp theo:

```text
S0 --A1--> S1 --A2--> S2 --A3--> ... --A9--> S9
 │           │           │                  │
 I(S0)       I(S1)       I(S2)              I(S9)
```

Mỗi mũi tên phải đáp ứng **hai nhóm kiểm tra**: nội dung `I(Sn)` sau bước và bảo đảm reducer **không sửa Sn-1 hoặc action An** trong khi tính Sn.

### 11.1. Bộ test timeline đầy đủ

```ts
// cart.sequence.spec.ts
import { Action } from '@ngrx/store';
import {
  addProduct, clearCart, removeProduct,
  selectProduct, setProductQuantity
} from './cart.actions';
import { cartInvariantErrors } from './cart.invariants';
import { CartState, initialCartState } from './cart.models';
import { cartReducer } from './cart.reducer';

interface ScenarioStep {
  readonly label: string;
  readonly action: Action;
  readonly expectedIds: readonly string[];
  readonly expectedTotal: number;
  readonly expectedSelection: string | null;
  readonly shouldBeNoOp?: boolean;
}

const scenario: readonly ScenarioStep[] = [
  {
    label: '1. Thêm p-7 x2',
    action: addProduct({ productId: 'p-7', quantity: 2 }),
    expectedIds: ['p-7'],
    expectedTotal: 2,
    expectedSelection: null
  },
  {
    label: '2. Thêm p-8 x1',
    action: addProduct({ productId: 'p-8', quantity: 1 }),
    expectedIds: ['p-7', 'p-8'],
    expectedTotal: 3,
    expectedSelection: null
  },
  {
    label: '3. Chọn p-7',
    action: selectProduct({ productId: 'p-7' }),
    expectedIds: ['p-7', 'p-8'],
    expectedTotal: 3,
    expectedSelection: 'p-7'
  },
  {
    label: '4. Chuyển p-7 thành 4',
    action: setProductQuantity({ productId: 'p-7', quantity: 4 }),
    expectedIds: ['p-7', 'p-8'],
    expectedTotal: 5,
    expectedSelection: 'p-7'
  },
  {
    label: '5. Vượt giới hạn p-8',
    action: addProduct({ productId: 'p-8', quantity: 99 }),
    expectedIds: ['p-7', 'p-8'],
    expectedTotal: 5,
    expectedSelection: 'p-7',
    shouldBeNoOp: true
  },
  {
    label: '6. Chọn sản phẩm lạ',
    action: selectProduct({ productId: 'p-missing' }),
    expectedIds: ['p-7', 'p-8'],
    expectedTotal: 5,
    expectedSelection: 'p-7',
    shouldBeNoOp: true
  },
  {
    label: '7. Xóa sản phẩm đang chọn',
    action: removeProduct({ productId: 'p-7' }),
    expectedIds: ['p-8'],
    expectedTotal: 1,
    expectedSelection: null
  },
  {
    label: '8. Từ chối quantity 0',
    action: setProductQuantity({ productId: 'p-8', quantity: 0 }),
    expectedIds: ['p-8'],
    expectedTotal: 1,
    expectedSelection: null,
    shouldBeNoOp: true
  },
  {
    label: '9. Xóa giỏ',
    action: clearCart(),
    expectedIds: [],
    expectedTotal: 0,
    expectedSelection: null
  }
];

function totalQuantity(state: CartState): number {
  return state.ids.reduce(
    (sum, id) => sum + state.entities[id].quantity,
    0
  );
}

describe('Cart reducer - chuỗi action', () => {
  it('bảo toàn mọi invariant và kết quả ở từng bước', () => {
    let current = initialCartState;
    expect(cartInvariantErrors(current)).toEqual([]);

    for (const step of scenario) {
      const inputSnapshot = JSON.stringify(current);
      const actionSnapshot = JSON.stringify(step.action);
      const before = current;
      const next = cartReducer(current, step.action);

      // I1-I6: kiểm tra NỘI DUNG sau TỪNG action.
      expect(cartInvariantErrors(next))
        .withContext(step.label).toEqual([]);

      // Hợp đồng cụ thể của mỗi action, không chỉ invariant.
      expect(next.ids)
        .withContext(step.label).toEqual(step.expectedIds);
      expect(next.selectedProductId)
        .withContext(step.label).toBe(step.expectedSelection);
      expect(totalQuantity(next))
        .withContext(step.label).toBe(step.expectedTotal);

      // I7: không sửa state/action đã được truyền vào.
      expect(JSON.stringify(before))
        .withContext(step.label).toBe(inputSnapshot);
      expect(JSON.stringify(step.action))
        .withContext(step.label).toBe(actionSnapshot);

      if (step.shouldBeNoOp) {
        expect(next)
          .withContext(step.label).toBe(before);
      }

      current = next;
    }

    expect(current.ids).toEqual([]);
    expect(current.entities).toEqual({});
    expect(current.selectedProductId).toBeNull();
  });
});
```

Test này cố tình có **cả expectation tổng quát lẫn kỳ vọng nghiệp vụ cụ thể**. Một reducer sai kiểu “luôn trả initial state” có thể thỏa invariant I1–I6, nhưng sẽ thất bại ở bước 1 vì total/ids không đúng. Ngược lại, reducer cho ra đúng total ở bước 4 nhưng để `selectedProductId` mồ côi sẽ thất bại ở invariant checker.

### 11.2. Tại sao phải kiểm tra mỗi bước?

Giả sử reducer sai ở `removeProduct`:

```ts
// SAI: chỉ xóa entity, không xóa ID và không clear selection.
import { CartState } from './cart.models';

const current: CartState = {
  ids: ['p-7'],
  entities: {
    'p-7': { productId: 'p-7', quantity: 2 }
  },
  selectedProductId: 'p-7'
};

const brokenAfterRemove = {
  ...current,
  entities: { ...current.entities }
};
delete brokenAfterRemove.entities['p-7'];
```

Nếu test chỉ gọi tiếp `clearCart`, state cuối lại rỗng và trông hợp lệ. Kiểm tra **ngay sau remove** sẽ phát hiện I2 (IDs/entities lệch) và I5 (selection trỏ vào ID đã xóa). Đây là lý do chính của bài: **invariant phải được giữ ở từng transition**, không chỉ sau khi workflow kết thúc.

### 11.3. Kiểm thử no-op theo reference identity

Với precondition không hợp lệ, code mẫu chủ động trả **cùng state object**. Việc kiểm tra `next === previous` không phải invariant nội dung, mà là **hợp đồng về hiệu quả cập nhật và memoization**:

```ts
import { cartReducer } from './cart.reducer';
import { initialCartState } from './cart.models';
import { addProduct, removeProduct } from './cart.actions';

it('invalid actions là no-op cả về tham chiếu', () => {
  const one = cartReducer(initialCartState, addProduct({
    productId: 'p-7', quantity: 1
  }));

  const overLimit = cartReducer(one, addProduct({
    productId: 'p-7', quantity: 99
  }));
  const unknownRemove = cartReducer(one, removeProduct({
    productId: 'p-not-found'
  }));

  expect(overLimit).toBe(one);
  expect(unknownRemove).toBe(one);
  expect(one.entities['p-7'].quantity).toBe(1);
});
```

Nếu thiết kế muốn ghi **mỗi lần rejected command** vào Store (ví dụ đếm validation failure), invalid action có thể tạo state khác mà vẫn bảo toàn I1–I6. Khi đó **không áp dụng expectation `toBe(previous)`**; hãy đổi test cho phù hợp contract mới.

## 12. Kiểm thử immutability, structural sharing và tính xác định

### 12.1. Không sửa object của state cũ

```ts
// cart.immutability.spec.ts
import { cartReducer } from './cart.reducer';
import { initialCartState } from './cart.models';
import { addProduct, setProductQuantity } from './cart.actions';

it('chỉ thay nhánh entities bị cập nhật', () => {
  const afterA = cartReducer(initialCartState, addProduct({
    productId: 'p-7', quantity: 2
  }));
  const before = cartReducer(afterA, addProduct({
    productId: 'p-8', quantity: 1
  }));

  const oldLine7 = before.entities['p-7'];
  const oldLine8 = before.entities['p-8'];
  const oldIds = before.ids;

  const next = cartReducer(before, setProductQuantity({
    productId: 'p-7', quantity: 4
  }));

  expect(next).not.toBe(before);
  expect(next.ids).toBe(oldIds);
  expect(next.entities).not.toBe(before.entities);
  expect(next.entities['p-7']).not.toBe(oldLine7);
  expect(next.entities['p-8']).toBe(oldLine8);
  expect(oldLine7.quantity).toBe(2);
  expect(next.entities['p-7'].quantity).toBe(4);
});
```

Không cần deep clone toàn bộ state. Trong ví dụ chỉ sửa `p-7`, mảng IDs và object `p-8` vẫn có thể dùng chung tham chiếu cũ vì reducer không mutate chúng.

### 12.2. Freeze input để phát hiện mutation khi test

```ts
import { CartState } from './cart.models';
import { cartReducer } from './cart.reducer';
import { setProductQuantity } from './cart.actions';

it('giữ nguyên state được freeze', () => {
  const line = Object.freeze({
    productId: 'p-7',
    quantity: 2
  });
  const state: CartState = Object.freeze({
    ids: Object.freeze(['p-7']),
    entities: Object.freeze({ 'p-7': line }),
    selectedProductId: 'p-7'
  });

  const next = cartReducer(state, setProductQuantity({
    productId: 'p-7', quantity: 5
  }));

  expect(state.entities['p-7'].quantity).toBe(2);
  expect(next.entities['p-7'].quantity).toBe(5);
  expect(next.selectedProductId).toBe('p-7');
});
```

`Object.freeze` chỉ shallow-freeze từng object; ví dụ đã freeze các cấp liên quan. Với state lớn, dùng helper deep-freeze trong test hoặc bật `strictStateImmutability` đúng phiên bản NgRx. Tuy nhiên runtime checks/freeze **không** kiểm tra mọi rule nghiệp vụ về quantity và selection: vẫn phải chạy invariant checker.

### 12.3. Cùng initial state + cùng actions cho cùng kết quả

```ts
import { Action } from '@ngrx/store';
import { CartState, initialCartState } from './cart.models';
import { cartReducer } from './cart.reducer';
import {
  addProduct, selectProduct, removeProduct
} from './cart.actions';

function replay(actions: readonly Action[]): CartState {
  return actions.reduce<CartState>(
    (current, action) => cartReducer(current, action),
    initialCartState
  );
}

it('replay cùng chuỗi action cho state bằng nhau', () => {
  const actions: readonly Action[] = [
    addProduct({ productId: 'p-7', quantity: 2 }),
    selectProduct({ productId: 'p-7' }),
    removeProduct({ productId: 'p-7' })
  ];

  expect(replay(actions)).toEqual(replay(actions));
  expect(replay(actions)).toEqual(initialCartState);
});
```

Test này có ích nhưng một reducer có thể sai nhất quán; **determinism không đồng nghĩa correctness**. Vì vậy phải kết hợp với timeline cụ thể và invariant checks. Reducer không được gọi `Date.now()`, `Math.random()` hay HTTP trong handler; nếu cần ID/timestamp, tạo chúng tại ranh giới phát action hoặc từ response backend rồi đưa vào payload plain.

### 12.4. Test action serializability

```ts
import { addProduct } from './cart.actions';

it('payload action là plain JSON data', () => {
  const action = addProduct({
    productId: 'p-7', quantity: 3
  });

  expect(JSON.parse(JSON.stringify(action))).toEqual(action);
});
```

Đây chỉ là một test round-trip cho **payload đã biết là plain**; `JSON.stringify` không phải bộ kiểm tra serializability tổng quát. Ví dụ `Map` có thể bị stringify thành `{}` và mất dữ liệu mà không ném lỗi. Với ứng dụng thật, có thể bật `strictStateSerializability`/`strictActionSerializability` và validate dữ liệu đầu vào.

## 13. Kiểm thử nhiều chuỗi action với seed tái lập

Ví dụ timeline ở mục 11 có chủ đích kiểm tra những đường nghiệp vụ đã chọn. Nhưng người dùng có thể bấm một chuỗi khác: *thêm p-1 → chọn p-1 → xóa p-1 → chọn p-2 → clear → thêm lại p-1*.

Một cách mở rộng test là **sinh nhiều chuỗi action có seed cố định**, rồi kiểm tra invariant sau từng bước. Không cần framework bổ sung để hiểu ý tưởng; một bộ tạo số giả ngẫu nhiên có seed giúp tái lập lỗi.

### 13.1. Bộ sinh chuỗi có seed

```ts
// cart.random-sequence.spec.ts
import { Action } from '@ngrx/store';
import {
  addProduct, clearCart, removeProduct,
  selectProduct, setProductQuantity
} from './cart.actions';
import { cartReducer } from './cart.reducer';
import { initialCartState } from './cart.models';
import { cartInvariantErrors } from './cart.invariants';

function seededRandom(seed: number): () => number {
  let current = seed >>> 0;
  return () => {
    current = (
      Math.imul(current, 1_664_525) + 1_013_904_223
    ) >>> 0;
    return current;
  };
}

function randomAction(next: () => number): Action {
  const ids = ['p-1', 'p-2', 'p-3', 'p-missing'];
  const id = ids[next() % ids.length];
  const quantity = (next() % 105) - 2; // Có cả input sai.

  switch (next() % 5) {
    case 0:
      return addProduct({ productId: id, quantity });
    case 1:
      return setProductQuantity({ productId: id, quantity });
    case 2:
      return removeProduct({ productId: id });
    case 3:
      return selectProduct({
        productId: next() % 4 === 0 ? null : id
      });
    default:
      return clearCart();
  }
}

describe('Cart reducer: random sequences with seed', () => {
  for (const seed of [1, 7, 2026, 123_456]) {
    it('giữ invariant với seed ' + seed, () => {
      const next = seededRandom(seed);
      let state = initialCartState;

      for (let index = 0; index < 500; index++) {
        const action = randomAction(next);
        const beforeJson = JSON.stringify(state);
        const actionJson = JSON.stringify(action);

        const updated = cartReducer(state, action);

        expect(cartInvariantErrors(updated))
          .withContext('seed=' + seed + ', step=' + index)
          .toEqual([]);
        expect(JSON.stringify(state)).toBe(beforeJson);
        expect(JSON.stringify(action)).toBe(actionJson);

        state = updated;
      }
    });
  }
});
```

Đoạn test tạo **4 chuỗi × 500 action**, có cả những quantity ngoài khoảng. Nếu thất bại, seed và index giúp tái hiện. Không dùng `Math.random()` không seed khiến lỗi khó lặp lại.

**Giới hạn quan trọng:** Việc mọi invariant đều đúng không chứng minh từng action có hành vi mong muốn. Một reducer “luôn trả state rỗng” sẽ qua được nhiều invariant-only tests. Do đó luôn có:

- **Example-based tests**: trace cụ thể, kiểm tra postcondition từng bước (mục 11).
- **Invariant/property tests**: kiểm tra trên nhiều chuỗi và biên dữ liệu (mục 13).
- **Integration tests**: kiểm tra UI, Store, Effects, HTTP khi cần (các mục sau).

### 13.2. Sinh action không phải tạo dữ liệu hoàn toàn vô hạn

Bộ sinh chỉ chọn bốn IDs và năm loại action; nó không bao phủ mọi payload runtime như `undefined`, `NaN`, object giả mạo hay request từ mạng. Với domain quan trọng, có thể dùng một thư viện property-based testing có hỗ trợ **shrinking** để tìm chuỗi nhỏ nhất gây lỗi, hoặc bổ sung fuzz corpus cho các giá trị biên. Ở STEP_4, ví dụ này nhằm làm rõ cách **kiểm tra state machine qua chuỗi**, không khẳng định đã chứng minh đúng tuyệt đối.

## 14. Mở rộng invariant sang luồng action bất đồng bộ

Trong UI phản ứng, chuỗi action không chỉ đến từ click đồng bộ. HTTP có thể phát `Success`/`Failure` **sau nhiều action khác**. Nếu không gắn kết quả với request hiện hành, một response cũ có thể ghi đè dữ liệu mới.

Ví dụ:

```text
t0  searchRequested(query="ghế", requestId="r1")
t1  searchRequested(query="bàn", requestId="r2")
t2  searchSucceeded("bàn", r2, itemsB)     ──> kết quả hiện hành
t3  searchSucceeded("ghế", r1, itemsA)     ──> KẾT QUẢ LỖI THỜI
```

Với search latest-only, invariant không còn chỉ là số lượng hay ID hợp lệ. Ta cần:

**A1.** Khi `status='success'`, items gắn với đúng `query` và `requestId` được chấp nhận gần nhất.

**A2.** Response success/failure mang `requestId` khác request hiện hành **không được phép thay state đang hiển thị**.

**A3.** Lỗi request cũ không được đưa màn hình request mới về error.

**A4.** Trạng thái `loading/success/error` có shape nhất quán, không lưu ba boolean độc lập dễ mâu thuẫn.

### 14.1. Action creators cho search

```ts
// search.actions.ts
import { createAction, props } from '@ngrx/store';

export interface ProductDto {
  readonly id: string;
  readonly name: string;
}

export const searchRequested = createAction(
  '[Search Page] Search Requested',
  props<{ query: string; requestId: string }>()
);

export const searchSucceeded = createAction(
  '[Search API] Search Succeeded',
  props<{
    query: string;
    requestId: string;
    items: readonly ProductDto[];
  }>()
);

export const searchFailed = createAction(
  '[Search API] Search Failed',
  props<{
    query: string;
    requestId: string;
    message: string;
  }>()
);
```

`requestId` là **ID của một lần yêu cầu**, được tạo ở command boundary trước khi dispatch. Trong ví dụ nó là string để action serializable. Không tạo ID random trong reducer; cùng state/action phải cho cùng next state. Trong ứng dụng thật cần quy ước ID không bị tái sử dụng sai sau reload/đổi scope, đặc biệt nếu có nhiều owner cùng dispatch search.

### 14.2. Reducer chỉ nhận kết quả khớp request hiện hành

```ts
// search.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  ProductDto, searchFailed,
  searchRequested, searchSucceeded
} from './search.actions';

export type SearchState =
  | { readonly status: 'idle' }
  | {
      readonly status: 'loading';
      readonly query: string;
      readonly requestId: string;
    }
  | {
      readonly status: 'success';
      readonly query: string;
      readonly requestId: string;
      readonly items: readonly ProductDto[];
    }
  | {
      readonly status: 'error';
      readonly query: string;
      readonly requestId: string;
      readonly message: string;
    };

export const initialSearchState: SearchState = {
  status: 'idle'
};

export const searchReducer = createReducer(
  initialSearchState,

  on(searchRequested, (_state, {
    query, requestId
  }): SearchState => ({
    status: 'loading',
    query,
    requestId
  })),

  on(searchSucceeded, (state, {
    query, requestId, items
  }): SearchState => {
    if (
      state.status !== 'loading' ||
      state.requestId !== requestId ||
      state.query !== query
    ) return state;

    return {
      status: 'success',
      query,
      requestId,
      items: items.map(item => ({ ...item }))
    };
  }),

  on(searchFailed, (state, {
    query, requestId, message
  }): SearchState => {
    if (
      state.status !== 'loading' ||
      state.requestId !== requestId ||
      state.query !== query
    ) return state;

    return {
      status: 'error',
      query,
      requestId,
      message
    };
  })
);
```

Reducer này được dùng cho một **lượt search mỗi lần**:

- `searchRequested` thay state hiện hành thành `loading` cùng query/requestId.
- `searchSucceeded` chỉ chấp nhận khi **còn loading đúng requestId/query**.
- `searchFailed` có điều kiện tương tự.
- Một success lỗi thời bị **no-op** thay vì ghi đè kết quả hiện hành.

Điểm tinh tế: sau khi success r2 đã được chấp nhận, state `status='success'`. Một **success trùng** cùng r2 đến lần nữa sẽ bị bỏ vì state không còn `loading`. Đây là lựa chọn **mỗi request chỉ được chốt một lần**; nếu giao thức hỗ trợ streaming nhiều partial result cho cùng request, cần state machine khác, không lấy nguyên reducer này rồi kỳ vọng nhận nhiều chunks.

### 14.3. Test chuỗi bất đồng bộ đảo thứ tự

```ts
// search.reducer.spec.ts
import {
  searchFailed, searchRequested, searchSucceeded
} from './search.actions';
import {
  initialSearchState, searchReducer
} from './search.reducer';

describe('searchReducer: latest-only invariants', () => {
  it('success của r1 không ghi đè request r2', () => {
    const loadingR1 = searchReducer(
      initialSearchState,
      searchRequested({ query: 'ghế', requestId: 'r1' })
    );
    const loadingR2 = searchReducer(
      loadingR1,
      searchRequested({ query: 'bàn', requestId: 'r2' })
    );

    const stale = searchReducer(
      loadingR2,
      searchSucceeded({
        query: 'ghế',
        requestId: 'r1',
        items: [{ id: 'p-1', name: 'Ghế' }]
      })
    );
    expect(stale).toBe(loadingR2);

    const completedR2 = searchReducer(
      stale,
      searchSucceeded({
        query: 'bàn',
        requestId: 'r2',
        items: [{ id: 'p-2', name: 'Bàn' }]
      })
    );

    expect(completedR2).toEqual({
      status: 'success',
      query: 'bàn',
      requestId: 'r2',
      items: [{ id: 'p-2', name: 'Bàn' }]
    });

    const tooLate = searchReducer(
      completedR2,
      searchFailed({
        query: 'ghế',
        requestId: 'r1',
        message: 'Timeout'
      })
    );
    expect(tooLate).toBe(completedR2);
  });

  it('failure hợp lệ chuyển đúng request sang error', () => {
    const loading = searchReducer(
      initialSearchState,
      searchRequested({
        query: 'bàn',
        requestId: 'r3'
      })
    );

    expect(searchReducer(loading, searchFailed({
      query: 'bàn',
      requestId: 'r3',
      message: 'Không thể tải kết quả'
    }))).toEqual({
      status: 'error',
      query: 'bàn',
      requestId: 'r3',
      message: 'Không thể tải kết quả'
    });
  });
});
```

Test mô phỏng các action success/failure được phát đến reducer theo thứ tự có chủ đích, **không cần HTTP thật**. Đây là kiểm thử **logic bảo vệ state trước response lỗi thời**, bổ sung cho test hủy subscription ở Effect.

## 15. RxJS Effect điều phối GET và hủy yêu cầu cũ

Reducer nên chỉ xử lý dữ liệu; Effect sở hữu HTTP. Với search latest-only, `switchMap` là một chính sách phù hợp:

```ts
// search.effects.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, map, of, switchMap } from 'rxjs';
import {
  ProductDto, searchFailed,
  searchRequested, searchSucceeded
} from './search.actions';

@Injectable()
export class SearchEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly load$ = createEffect(() => this.actions$.pipe(
    ofType(searchRequested),
    switchMap(({ query, requestId }) =>
      this.http.get<readonly ProductDto[]>(
        '/api/products',
        { params: { q: query } }
      ).pipe(
        map(items => searchSucceeded({
          query, requestId, items
        })),
        catchError(() => of(searchFailed({
          query,
          requestId,
          message: 'Không thể tải sản phẩm'
        })))
      )
    )
  ));
}
```

Ở đây:

- Mỗi `searchRequested` mới khiến `switchMap` **unsubscribe inner GET cũ**.
- Lỗi được xử lý **bên trong inner**, thành `searchFailed`. Một lỗi không kết thúc toàn bộ pipeline actions để lần search tiếp theo vẫn hoạt động.
- Reducer còn kiểm tra `requestId/query` để chống các action kết quả lỗi thời từ **những nguồn khác** hoặc trường hợp logic phát success muộn ngoài pipeline này.
- `HttpClient.get<T>` chỉ gán **kiểu compile-time** cho response, **không tự validate runtime JSON**. Có thể thêm API adapter/schema validation khi dữ liệu không đáng tin hoặc hợp đồng server phức tạp.
- Vì Effect này có thể sống theo scope feature/root, việc component rời trang không mặc nhiên hủy một HTTP do Effect sở hữu. Muốn cancel theo feature exit/logout, phải đưa trigger/owner đó vào pipeline và test phù hợp.

`switchMap` chỉ bảo vệ GET **latest-only**. Nếu chuyển action sang **POST/PATCH phải xử lý đủ**, không dùng nó vô điều kiện: việc unsubscribe ở client không chắc backend đã rollback. Khi cần xử lý mọi command theo thứ tự, cân nhắc `concatMap` cùng ACK/idempotency/persistence; khi độc lập và cho phép song song, `mergeMap` với giới hạn phù hợp.

### 15.1. Trước khi dispatch search request

Một component có thể tạo requestId theo counter local của owner:

```ts
// Trong component có store: Store đã inject.
let localCounter = 0;

function requestSearch(query: string): void {
  const requestId = 'search-' + (++localCounter);
  store.dispatch(searchRequested({ query, requestId }));
}
```

Đây là **snippet minh họa một owner**; `store` và `searchRequested` đến từ DI/import của component, không phải biến global của cả ứng dụng. Nếu nhiều component cùng phát search vào **cùng một Store slice**, counter riêng có thể trùng. Khi đó tạo ID ở **một facade owner chung**, kèm session/scope, hoặc dùng UUID có chính sách phù hợp.

Nếu thêm `debounceTime` cho input, trong khoảng chờ debounce có thể xảy ra: người dùng đã nhập query mới nhưng action `searchRequested` mới **chưa được dispatch**, nên success query cũ vẫn có thể xuất hiện trong Store trong chốc lát. Có thể:

- Dispatch một action `queryChanged` ngay khi input đổi để read model biết query mới;
- Hoặc kiểm tra query đã hiển thị ở computed/view layer, chỉ hiển thị items khi `searchState.query` khớp query đang nhập;
- Hoặc chấp nhận stale-while-revalidate có nhãn rõ, nếu UX chủ đích.

**Cancellation và consistency của UI là hai kiểm tra liên quan nhưng không đồng nhất**. Reducer requestId guard không thay thế việc cancel GET; cancel GET cũng không thay thế việc biểu diễn loading/error đúng ở UI.

### 15.2. Test Effect HTTP bằng request bị hủy

```ts
// search.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { provideStore, Store } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { SearchEffects } from './search.effects';
import { searchRequested } from './search.actions';
import { searchReducer, SearchState } from './search.reducer';
import { createFeatureSelector } from '@ngrx/store';

describe('SearchEffects + Store', () => {
  let http: HttpTestingController;
  let store: Store;

  const selectSearch =
    createFeatureSelector<SearchState>('search');

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore({ search: searchReducer }),
        provideEffects(SearchEffects),
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    http = TestBed.inject(HttpTestingController);
    store = TestBed.inject(Store);
  });

  afterEach(() => http.verify({ ignoreCancelled: true }));

  it('request mới hủy GET cũ và Store nhận kết quả mới', () => {
    store.dispatch(searchRequested({
      query: 'ghế',
      requestId: 'r1'
    }));
    const oldGet = http.expectOne(req =>
      req.url === '/api/products' &&
      req.params.get('q') === 'ghế'
    );

    store.dispatch(searchRequested({
      query: 'bàn',
      requestId: 'r2'
    }));
    expect(oldGet.cancelled).toBeTrue();

    http.expectOne(req =>
      req.url === '/api/products' &&
      req.params.get('q') === 'bàn'
    ).flush([{ id: 'p-2', name: 'Bàn' }]);

    let current: SearchState = { status: 'idle' };
    const sub = store.select(selectSearch)
      .subscribe(value => current = value);

    expect(current).toEqual({
      status: 'success',
      query: 'bàn',
      requestId: 'r2',
      items: [{ id: 'p-2', name: 'Bàn' }]
    });
    sub.unsubscribe();
  });
});
```

`TestRequest.cancelled` chứng minh subscription phía client bị hủy. Không cố `flush` oldGet đã cancelled. Với action kết quả từ một nguồn khác có thể đến muộn, **test reducer riêng ở mục 14.3** bảo đảm nó vẫn bị từ chối. Hai tầng test kiểm tra hai cơ chế khác nhau.

## 16. Invariant thuộc domain, Store và server: tránh hứa sai

Reducer có thể bảo toàn invariant của **bản nháp** nhưng không thể tự chứng minh mọi điều về **giao dịch thật**.

| Quy tắc | Có thể bảo đảm chỉ bằng reducer local? | Owner cuối cùng |
| --- | --- | --- |
| `ids` không trùng, quantity trong [1,99] | Có, từ initial state hợp lệ và action hợp lệ. | Reducer/domain local. |
| Selection chỉ trỏ ID còn trong giỏ | Có. | Reducer. |
| `totalQuantity` đúng theo lines | Có, nếu suy ra từ state nguồn. | Selector/derived state. |
| Giá sản phẩm đang bán là bao nhiêu | Không thể suy từ product ID. | Backend/catalog read model. |
| Sản phẩm còn tồn kho | Không, trừ khi chỉ là ước lượng cache. | Backend tại thời điểm xác nhận. |
| Người dùng được quyền mua | Không chỉ nhờ payload/action plain. | Backend/auth policy. |
| PATCH được server ghi thành công | Không chỉ từ việc dispatch. | HTTP ACK và hợp đồng API. |
| Hai phiên/tabs không ghi đè dữ liệu nhau | Không với một reducer trong một tab. | Revision/ETag/transaction/concurrency policy. |
| Action không mất khi reload/offline | Không với event queue chỉ ở RAM. | Durable queue/ACK khi nghiệp vụ yêu cầu. |

Một reducer **thuần, immutable, serializable và đúng invariant local** vẫn có thể sai nghiệp vụ nếu một lệnh checkout dùng giá stale, session cũ hoặc không kiểm tra quyền tại backend.

### 16.1. Hydration từ dữ liệu ngoài có thể phá invariant ban đầu

Nếu dùng `localStorage` hoặc một cache đã lưu để khôi phục `CartState`, dữ liệu JSON có thể chứa:

```json
{
  "ids": ["p-7", "p-7"],
  "entities": {
    "p-7": { "productId": "p-7", "quantity": -3 }
  },
  "selectedProductId": "p-999"
}
```

Reducer hiện tại **không có nghĩa vụ tự sửa** state đầu vào không hợp lệ. Trước khi hydrate, cần:

1. Kiểm tra shape và schema version của dữ liệu lưu.
2. Phân biệt dữ liệu thuộc **user/tenant/session** nào.
3. Reject hoặc normalize các bản ghi có duplicate IDs, quantity không hợp lệ, selection mồ côi.
4. Chỉ đưa **state hợp lệ** vào Store bằng một đường khởi tạo/hydration được kiểm soát.
5. Kiểm thử cả **invalid persisted data**, không chỉ các action tạo từ UI.

Hàm `cartInvariantErrors` là lớp kiểm tra **sau khi đối tượng đã có đúng shape**. Đừng gọi `Object.keys(state.entities)` trên một value bất kỳ chưa được validate rồi coi exception là cơ chế xử lý dữ liệu ngoài an toàn.

### 16.2. Scope đăng nhập là một invariant xuyên feature

Nếu giỏ hàng thuộc từng user, khi chuyển từ user A sang user B, invariant còn có thể là: **state của user A không được hiển thị trong phiên B**. Điều này không nằm trong I1–I6; cần reset theo auth/session, cache key theo scope hoặc feature state mang `ownerUserId` phù hợp. Reducer `clearCart` có thể là một phần của logout workflow, nhưng logout cần phối hợp cả HTTP watchers, Store slices và cache owner khác.

### 16.3. Không lạm dụng action success để khẳng định kết quả server

```text
User click Save
    │
    ▼
saveRequested
    │
    ├── Effect gửi HTTP PATCH
    │        ├── success ACK → saveSucceeded
    │        └── error       → saveFailed
    │
    ▼
Reducer đổi save state theo action kết quả.
```

`saveRequested` không phải `saveSucceeded`. Nếu dùng optimistic update, phải có snapshot/revision để rollback hoặc reconcile khi failure/conflict. Ngay cả khi client hủy subscription, backend có thể đã commit; retry an toàn cần idempotency key khi nghiệp vụ đòi hỏi.

## 17. Chiến lược tổ chức kiểm thử state machine

Một bộ test cân đối dùng **các cấp khác nhau** để bắt những lỗi khác nhau:

| Cấp kiểm thử | Nên khẳng định | Không cần kiểm tra tại đây |
| --- | --- | --- |
| **Pure validation** | ID, quantity, schema/rule biên đúng. | Angular DI/HTTP. |
| **Pure reducer, một action** | Precondition, postcondition, immutable update. | Router/DOM. |
| **Reducer, action sequence** | Invariant sau **mỗi bước**, no-op, selection lifecycle. | Nội dung render cụ thể. |
| **Seeded/property test** | Nhiều chuỗi input khác nhau luôn giữ invariant. | Không thay thế semantic expectations. |
| **Selector test** | Dữ liệu dẫn xuất đúng khi nguồn đổi. | Mọi action HTTP. |
| **Store integration test** | Reducer/selector được đăng ký đúng key, component nhận state. | Mọi chi tiết backend. |
| **Effect + HttpTestingController** | Request count, success/failure, switchMap cancellation. | Server transaction hay permissions thật. |
| **API/contract/e2e test** | Phân quyền, concurrency, session, flow đầu cuối. | Mọi trường hợp reducer unit đã kiểm tra. |

### 17.1. Test selector đơn lẻ

Selector là một hàm suy ra read model. Với input state đã thỏa invariant, có thể kiểm thử phép tính mà không cần Store:

```ts
import {
  selectCartLines, selectTotalQuantity,
  selectSelectedLine
} from './cart.selectors';
import { CartState } from './cart.models';

it('selector tính total và selected từ một nguồn', () => {
  const state: CartState = {
    ids: ['p-7', 'p-8'],
    entities: {
      'p-7': { productId: 'p-7', quantity: 4 },
      'p-8': { productId: 'p-8', quantity: 1 }
    },
    selectedProductId: 'p-7'
  };

  const lines = selectCartLines.projector(state);
  expect(selectTotalQuantity.projector(lines)).toBe(5);
  expect(selectSelectedLine.projector(state)).toEqual({
    productId: 'p-7',
    quantity: 4
  });
});
```

Ở đây `selectCartLines` và `selectSelectedLine` có một input là `selectCartState`, nên `projector(state)` hợp lệ. `selectTotalQuantity` có một input là `selectCartLines`, nên truyền `lines` vào projector. Test riêng như vậy giúp tìm lỗi selector mà không cần dựng cả Angular app.

### 17.2. Test tích hợp Store với action và selector

```ts
// cart.store.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideStore, Store } from '@ngrx/store';
import { cartReducer } from './cart.reducer';
import { addProduct, removeProduct } from './cart.actions';
import {
  selectSelectedLine, selectTotalQuantity
} from './cart.selectors';

it('Store dispatch action rồi selector phản ánh state mới', () => {
  TestBed.configureTestingModule({
    providers: [provideStore({ cart: cartReducer })]
  });
  const store = TestBed.inject(Store);

  let total = -1;
  const sub = store.select(selectTotalQuantity)
    .subscribe(value => total = value);

  store.dispatch(addProduct({ productId: 'p-7', quantity: 2 }));
  store.dispatch(addProduct({ productId: 'p-8', quantity: 1 }));
  expect(total).toBe(3);

  store.dispatch(removeProduct({ productId: 'p-7' }));
  expect(total).toBe(1);

  let selected: unknown = 'unread';
  const selectedSub = store.select(selectSelectedLine)
    .subscribe(value => selected = value);
  expect(selected).toBeNull();

  sub.unsubscribe();
  selectedSub.unsubscribe();
});
```

Test này kiểm tra reducer được đăng ký dưới đúng feature key `'cart'` và selector đọc từ Store; nó **không thay thế** test từng bước/immutability của reducer. Nếu ứng dụng sử dụng `provideState` theo route hoặc lazy feature, cần cấu hình TestBed tương ứng.

### 17.3. Kế hoạch bao phủ theo invariant

| Invariant | Test ví dụ | Test chuỗi/biên |
| --- | --- | --- |
| I1: ID duy nhất | Add cùng ID hai lần. | 500 action ngẫu nhiên với add lặp. |
| I2: IDs/entries đồng bộ | Add/remove và so sánh key. | Mọi bước với `cartInvariantErrors`. |
| I3: ID hợp lệ/khớp key | Add `'invalid'` no-op. | Corpus ID rỗng/khác format. |
| I4: Quantity [1,99] | 0, 1, 99, 100, NaN, số thập phân. | Chuỗi có tăng + set bất kỳ. |
| I5: Selected tồn tại | Select ID lạ no-op. | Select rồi remove/clear. |
| I6: Empty → selected null | Clear từ state có selection. | Bước cuối của timeline. |
| I7: Immutable input | Compare JSON trước/sau, freeze, identity. | Kiểm tra input sau mỗi bước. |
| Async request guard | R2 rồi R1 success đến muộn. | Test requestId của reducer. |
| Effect cancel | GET A chưa flush → dispatch B. | `HttpTestingController.cancelled`. |

Không nhất thiết mỗi test chạy ở mọi cấp. Với một dự án lớn, test quá nhiều bản sao giống nhau làm pipeline chậm và khó bảo trì; dùng **pure tests** bao phủ quy tắc nhiều nhất, thêm integration tests tại những ranh giới có I/O hoặc DI.

## 18. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách kiểm tra/sửa |
| --- | --- | --- |
| Thêm cùng product tạo hai dòng. | Reducer luôn append ID. | I1 + test add ID lặp; cập nhật quantity ở entry hiện có. |
| `ids` có sản phẩm nhưng `entities[id]` không có. | Remove chỉ xóa dictionary hoặc list. | I2 sau từng action; thay cả hai cấu trúc trong cùng transition. |
| Giỏ rỗng nhưng vẫn còn dòng được chọn. | Clear/remove không reset selection. | I5/I6; test select → remove → clear. |
| Quantity 100 lọt vào state. | Chỉ validate ở component; reducer tin action. | Validate tại domain/reducer, test giới hạn [1,99]. |
| Total trên template sai. | Lưu total như writable source thứ hai. | Dùng selector từ entities/ids. |
| Reducer chạy nhưng UI không nhận cập nhật. | Mutate state/array rồi giữ tham chiếu. | Freeze/runtime checks, immutable update, identity tests. |
| Test cuối cùng pass nhưng ở giữa từng có state hỏng. | Chỉ assert sau `clearCart`. | Trace invariant sau **mỗi** action. |
| Random test lúc pass lúc fail, khó tái hiện. | `Math.random()` không seed và không log trace. | Seeded generator + ghi seed/index/action. |
| Property test pass dù reducer luôn rỗng. | Chỉ test invariant, bỏ postcondition. | Timeline kỳ vọng nội dung + model tham chiếu. |
| Error GET lần đầu khiến các query sau không tải. | `catchError` kết thúc outer Effect. | Bắt lỗi trong inner HTTP. |
| GET A ghi đè GET B. | Thiếu `switchMap` hoặc reducer requestId guard. | Kiểm tra cả cancellation và stale success. |
| Search success r1 đến lúc view đang chờ r2. | Không gắn kết quả với request key/id. | Test r1/r2 đảo thứ tự và no-op. |
| Lệnh PATCH bị bỏ khi request mới đến. | Dùng `switchMap` cho command phải xử lý đủ. | Chọn queue/concurrency theo nghiệp vụ. |
| Store hợp lệ nhưng server từ chối order. | Nhầm invariant local với authority backend. | Tách draft/ACK, validate quyền, tồn kho/giá tại server. |
| Sau logout còn giỏ của user trước. | Chưa reset Store/cache theo phiên. | Action reset, invalidate cache, hủy owner subscription cũ. |
| Test mở lại state từ storage bị exception. | Chưa validate shape/schema hydration. | Validate trước `cartInvariantErrors`/reducer; migrate/reject. |
| Action rejected không hiển thị lý do. | Reducer no-op không phản hồi dispatch caller. | Command boundary result hoặc rejection action riêng. |

## 19. Bài tập thực hành

Các bài tập dùng mô hình giỏ hàng ở mục 3–6 và luồng search ở mục 14–15. Hãy tự xây dựng input và expected state **trước khi** đọc phần đáp án.

### Bài 1 — Phát biểu invariant

State:

```ts
{
  ids: ['p-7', 'p-8'],
  entities: {
    'p-7': { productId: 'p-7', quantity: 2 },
    'p-8': { productId: 'p-8', quantity: 3 }
  },
  selectedProductId: 'p-7'
}
```

Hãy viết ít nhất năm invariant có thể kiểm tra bằng code. Chỉ ra hai invariant **về nội dung** và một hợp đồng **về cách reducer tạo state**.

### Bài 2 — Tìm lỗi trong reducer xóa sản phẩm

```ts
// KHÔNG NÊN:
on(removeProduct, (state, { productId }) => {
  delete (state.entities as Record<string, unknown>)[productId];
  return { ...state };
});
```

Hãy tìm ít nhất ba lỗi: mutation, tương quan `ids/entities` và selection. Viết hướng sửa bảo toàn I1–I7.

### Bài 3 — Thêm product trùng và vượt giới hạn

Từ state rỗng:

1. `addProduct('p-7', 60)`.
2. `addProduct('p-7', 39)`.
3. `addProduct('p-7', 1)`.

Hãy ghi số lượng sau mỗi bước, xem action nào no-op, và `ids` có bao nhiêu phần tử sau bước 3. State phải có điều kiện gì để tránh overflow/số lượng lẻ?

### Bài 4 — Selection là một invariant liên trường

Cho giỏ có `p-7` và `p-8`, người dùng chọn `p-7` rồi xóa `p-7`. Giá trị `selectedProductId` sau xóa là gì? Nếu reducer chỉ thay `ids` và `entities` nhưng không sửa selection, invariant nào bị phá?

### Bài 5 — Hoàn thiện test chuỗi action

Từ `initialCartState`, thực hiện: thêm `p-7×2`, thêm `p-8×1`, chọn `p-8`, đổi `p-8` thành 5, xóa `p-8`, clear. Với mỗi bước, hãy ghi expected IDs, selected ID, total và assert `cartInvariantErrors(state)` là mảng rỗng.

### Bài 6 — Vì sao chỉ test state cuối chưa đủ?

Một reducer sai để `selectedProductId='p-7'` sau khi xóa p-7, nhưng chuỗi test có action `clearCart` ngay sau đó. Vì sao test `expect(finalState).toEqual(initialCartState)` có thể vẫn pass? Bạn sẽ thêm assertion ở đâu?

### Bài 7 — No-op và lỗi validation

UI gọi `store.dispatch(addProduct({productId:'p-7',quantity:100}))`. Reducer trả state cũ. Có thể đọc lý do `quantity-limit` trực tiếp từ giá trị trả về của `dispatch` không? Hãy đề xuất một contract trả lỗi typed từ command boundary mà vẫn giữ reducer thuần.

### Bài 8 — Immutability và reference identity

Giỏ có `p-7` và `p-8`. Action chỉ đổi quantity của p-7. Hãy nêu **những tham chiếu cần thay** và **những tham chiếu nên giữ**. Viết test `toBe`/`not.toBe` tương ứng.

### Bài 9 — Selector và dữ liệu dẫn xuất

Một developer thêm `totalQuantity: number` vào `CartState` và cập nhật nó ở `addProduct` nhưng quên `removeProduct`. Hãy giải thích invariant mới nào bị tạo ra, rủi ro và cách thay bằng `createSelector`.

### Bài 10 — Viết một invariant checker

Cho state có `ids=['p-7','p-7']`, `entities={'p-7':{productId:'p-7',quantity:0}}` và `selectedProductId='p-999'`. Hãy chỉ ra những invariant bị vi phạm. Hàm checker nên trả những thông báo nào?

### Bài 11 — Action stream khác state snapshot

Người dùng dispatch ba action: `selectProduct('p-7')`, `selectProduct('p-7')`, `selectProduct('p-7')`. Selector `selectSelectedLine` có bắt buộc phát **ba giá trị khác nhau** không? Nếu cần audit ba thao tác click, theo dõi ở đâu?

### Bài 12 — Sinh chuỗi action có seed

Viết bộ tạo số giả ngẫu nhiên có seed và sinh 300 action gồm add/set/remove/select/clear, có cả quantity âm và >99. Hãy kiểm tra invariant **sau từng action** và ghi seed/index nếu thất bại. Vì sao property test như vậy vẫn chưa chứng minh postcondition của `addProduct`?

### Bài 13 — Reducer xác định

Đồng nghiệp viết reducer tạo `createdAtIso: new Date().toISOString()` khi nhận `addProduct`. Cùng state/action có thể cho hai kết quả khác nhau không? Chuyển trách nhiệm tạo timestamp sang đâu để bảo đảm replay ổn định?

### Bài 14 — Response HTTP đến sai thứ tự

Từ `initialSearchState`:

1. Dispatch `searchRequested('ghế','r1')`.
2. Dispatch `searchRequested('bàn','r2')`.
3. Dispatch `searchSucceeded('ghế','r1',itemsA)`.
4. Dispatch `searchSucceeded('bàn','r2',itemsB)`.

Kết quả sau bước 3 và bước 4 phải là gì? Vì sao `requestId` là một điều kiện hữu ích bên cạnh `switchMap`?

### Bài 15 — Phân biệt hủy GET và ghi dữ liệu

Hai GET tìm kiếm có thể dùng `switchMap`, nhưng hai POST đặt hàng là hai command bắt buộc xác nhận. Nếu cũng dùng `switchMap` cho POST, điều gì có thể bị hủy ở client? Server đã chắc chắn rollback chưa? Nêu một chính sách xử lý hai command ghi.

### Bài 16 — Hydration đầu vào hỏng

Người dùng đăng nhập, client hydrate từ storage state có duplicate ID và quantity `-2`. Nếu reducer đã viết đúng invariant, liệu việc đưa state hỏng thẳng vào Store có an toàn không? Hãy đề xuất các bước validate/normalize và reset theo session.

### Bài 17 — Chọn cấp kiểm thử

Hãy phân loại năm bài kiểm tra: (a) regex ID; (b) thêm/chọn/xóa action liên tiếp; (c) selector sum; (d) Effect GET bị canceled; (e) backend từ chối mua vượt tồn kho. Mỗi bài thuộc pure validation, reducer sequence, selector, integration HTTP hay API/contract?

### Bài 18 — Mở rộng quy tắc

Thêm yêu cầu: người dùng chỉ được chọn một sản phẩm **nếu số lượng của nó ít nhất 2**. Cần sửa invariant I5, transition `selectProduct` và hành vi `setProductQuantity`/`addProduct`/`removeProduct` thế nào? Viết thêm ít nhất hai test chuỗi liên quan.

## 20. Hướng dẫn đáp án tự đối chiếu

<details>
<summary>Mở đáp án và gợi ý kiểm tra</summary>

1. Invariant: IDs unique (I1); IDs/keys khớp (I2); key=`productId` và ID hợp lệ (I3); quantity số nguyên [1,99] (I4); selected null hoặc tồn tại (I5); empty→null (I6). Các invariant nội dung là I1–I6; I7 là **không mutate input** của reducer.
2. `delete state.entities[...]` mutate state cũ; `ids` còn giữ ID, vi phạm I2; `selectedProductId` có thể trỏ ID đã xóa, vi phạm I5. Sửa bằng tạo `nextEntities = {...state.entities}` rồi delete trên bản sao, `ids.filter` và reset selection nếu cùng ID.
3. Bước 1 quantity 60, bước 2 quantity 99, bước 3 **no-op** vì 99+1>99. `ids` chỉ có một phần tử `p-7`. Dùng `Number.isSafeInteger` và giới hạn [1,99] trước khi ghi.
4. `selectedProductId` phải về `null` khi xóa p-7. Nếu còn `p-7` thì I5 sai; nếu xóa dòng cuối còn selection thì I6 cũng sai.
5. Các total lần lượt 2, 3, 3, 7, 2, 0. Sau chọn p-8, selected=p-8; sau xóa p-8, selected=null; sau clear, IDs rỗng. Kiểm tra `cartInvariantErrors` sau mỗi bước, không chỉ lúc cuối.
6. `clearCart` có thể sửa hết sai lệch thành state rỗng, khiến test cuối pass. Phải kiểm tra invariant **ngay sau remove p-7**, đặc biệt I2 và I5.
7. Không. `dispatch` không phải domain command trả rejection typed. Có thể dùng facade `tryAdd(id,qty): {ok:true} | {ok:false,reason:'invalid-quantity'|'quantity-limit'|'unknown-product'}` validate theo quy tắc chung rồi dispatch khi hợp lệ; hoặc Effect/domain layer phát rejection action để UI chọn selector trạng thái lỗi.
8. Root state và `entities` mới, object `entities['p-7']` mới; `ids` và `entities['p-8']` giữ tham chiếu. Test `expect(next).not.toBe(before)`, `expect(next.entities).not.toBe(before.entities)`, `expect(next.entities['p-7']).not.toBe(before.entities['p-7'])`, `expect(next.ids).toBe(before.ids)`, `expect(next.entities['p-8']).toBe(before.entities['p-8'])`.
9. Tạo invariant `totalQuantity === sum(entities[id].quantity)` phải duy trì ở mọi action. Nếu quên remove, count stale. Thay bằng `selectTotalQuantity = createSelector(selectCartLines, lines => lines.reduce((sum,x)=>sum+x.quantity,0))`.
10. Trùng `p-7` vi phạm I1; `ids` có hai phần tử nhưng entities một key vi phạm I2; quantity 0 vi phạm I4; selected `p-999` không có entry vi phạm I5. Nếu giỏ không rỗng thì I6 không nhất thiết bị vi phạm. Checker nên trả mã và lý do cho từng lỗi.
11. Không. Hai action chọn cùng ID là **no-op**, selector biểu diễn state chứ không đếm click. Audit theo dõi từng **action/command** ở một boundary phù hợp; nếu cần không mất, lưu log bền vững/ACK.
12. Dùng PRNG với seed cố định, phát nhiều action và kiểm tra `cartInvariantErrors(next).length===0` sau mỗi bước; ghi seed/index/action. Reducer luôn trả state rỗng cũng giữ invariant, nên cần **test semantic outcomes**/reference model cho add/set/remove.
13. Có thể. Timestamp do reducer tự tạo phụ thuộc thời gian ngoài state/action, phá tính xác định. Tạo timestamp trong command handler/Effect trước khi dispatch hoặc lấy thời gian ACK từ backend; reducer chỉ đọc giá trị action plain.
14. Sau bước 3, state **vẫn loading r2** vì success r1 có requestId/query không khớp. Sau bước 4, state `success` của `'bàn'` với `r2/itemsB`. `requestId` bảo vệ trước action result đến muộn từ nguồn khác hoặc trường hợp cancellation không được kiểm soát hoàn toàn.
15. `switchMap` unsubscribe inner POST cũ khi command mới đến; client có thể ngừng theo dõi hoặc abort truyền tải nhưng server **vẫn có thể đã commit**. Với command phải tuần tự, cân nhắc `concatMap` + ACK, retry/idempotency key; nếu phải sống qua reload, dùng durable queue.
16. Không. Invariant của reducer dựa trên **initial state hợp lệ**; hydration là một ranh giới nhập khác. Parse schema, kiểm tra IDs unique, quantity, selected, session/tenant và version; reject/migrate/normalize hợp lệ trước khi khởi tạo Store; reset khi logout/đổi user.
17. (a) Pure validation; (b) reducer sequence; (c) selector unit; (d) Effect + HttpTestingController; (e) API/contract/server integration test.
18. Invariant mới: selected null hoặc entity tồn tại **và quantity≥2**. `selectProduct` chỉ chọn line đủ quantity; `setProductQuantity` có thể làm selected line xuống 1 nên cần reset selection trong cùng transition; `removeProduct` vẫn reset khi xóa; `addProduct` không tự chọn, nhưng nếu có chính sách tự chọn phải thỏa quantity≥2. Test ví dụ `add 1 → select (no-op) → set 2 → select (success)` và `select line qty2 → set qty1 → selected null`, kiểm tra sau mỗi bước.

</details>

## 21. Checklist trước khi chấp nhận một reducer

1. **State contract:** Đã liệt kê các invariant có thể kiểm tra, không chỉ mô tả “state hợp lệ” chung chung chưa?
2. **Initial state:** `S0` có thỏa toàn bộ invariant không? Dữ liệu hydration từ bên ngoài có được validate trước không?
3. **Action semantics:** Từng action là ý định hay sự kiện đã xác nhận? Payload có plain/serializable và có ý nghĩa rõ không?
4. **Preconditions:** Hành vi với ID lạ, quantity âm, số thập phân, `NaN`, vượt giới hạn hoặc action lặp đã được xác định chưa?
5. **Atomic transitions:** Khi thay một field, có những field liên quan như `ids/entities/selection` phải thay cùng không?
6. **Immutability:** Reducer có giữ nguyên state/action cũ và chỉ copy những nhánh thay đổi không?
7. **Derived state:** Có writable field nào như `totalQuantity`, `selectedLine`, `isEmpty` có thể thay bằng selector không?
8. **Temporal invariants:** Với async response, có request ID/key/version guard để ngăn success/failure lỗi thời không?
9. **Effect policy:** `switchMap` có đang dùng đúng cho GET latest-only? Lệnh ghi có chính sách ACK, retry và hủy phù hợp không?
10. **Testing:** Có test từng action, chuỗi action **với assert sau mọi bước**, input freeze/snapshot, replay và seed tái lập chưa?
11. **Scope:** Có reset theo user/tenant/flow, dọn subscriptions và bảo vệ dữ liệu phiên cũ không?
12. **Server authority:** Có phân biệt invariant của bản nháp local với tồn kho, giá, phân quyền và xác nhận giao dịch ở backend không?

## 22. Tổng kết

**Định nghĩa invariant và kiểm thử chuỗi action** biến một tập reducer từ các callback rời rạc thành **một state machine có hợp đồng rõ**. Invariant trả lời “điều gì phải luôn đúng”, precondition/postcondition trả lời “action này được phép chuyển state thế nào”, và **test sau từng bước** chứng minh các handler phối hợp với nhau mà không làm hỏng dữ liệu trung gian.

Trong Angular, **NgRx reducer** giữ state thuần và bất biến, **selector/`store.selectSignal`** suy ra thông tin để template đọc, còn **RxJS Effects** sở hữu HTTP, cancellation và các action kết quả. Những requestId/key/version guard mở rộng invariant từ **nội dung snapshot** sang **thứ tự sự kiện bất đồng bộ**. Kết hợp các bài test ví dụ cụ thể, kiểm tra invariant trên nhiều chuỗi có seed, kiểm thử reference identity và test HTTP giúp phát hiện lỗi sớm mà không đánh đồng reducer đúng với backend đã xác nhận thành công.
