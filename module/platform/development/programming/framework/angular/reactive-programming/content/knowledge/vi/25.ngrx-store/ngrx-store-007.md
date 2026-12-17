# Runtime checks và các lỗi chúng có thể giúp phát hiện

> **Chương:** NgRx Store  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Một reducer NgRx có thể trả kết quả trông đúng trong lần chạy đầu tiên nhưng lại chứa lỗi khó phát hiện: sửa trực tiếp `state.items`, thay đổi object nằm trong action, đưa `Date` hoặc `HttpErrorResponse` vào Store, hay dispatch action từ callback bên ngoài Angular zone. Những lỗi này làm việc so sánh tham chiếu, memoization của selector, kiểm thử, phát lại action và quan sát trạng thái trở nên thiếu tin cậy. **Runtime checks** của `@ngrx/store` là lớp cảnh báo ở thời điểm chạy nhằm phát hiện một số vi phạm như vậy sớm hơn.

Bài học giải thích từng nhóm kiểm tra, cách bật chúng trong ứng dụng Angular, lỗi nào chúng phát hiện và **những gì chúng không kiểm tra được**. Ta xây một giỏ hàng NgRx nhỏ, cố ý tạo lỗi bất biến/khả năng tuần tự hóa, sửa chúng bằng state thuần và action có payload rõ ràng; sau đó liên hệ với RxJS Effects, Signals và kiểm thử chuyển đổi trạng thái. Mục tiêu không phải bật mọi cờ một cách máy móc, mà là dùng chúng để bảo vệ những quy tắc của một hệ thống trạng thái phản ứng.

> **Phạm vi phiên bản:** Tên cấu hình ở đây dùng API `runtimeChecks` của NgRx Store hiện đại. Danh sách cờ và giá trị mặc định có thể khác giữa các phiên bản hoặc kiểu cấu hình; ví dụ chủ động khai báo các cờ cần dùng để dễ đọc, thay vì dựa vào mặc định không được kiểm tra. Runtime checks chủ yếu là hàng rào trong **development mode**, không thay thế validation, type checking hoặc kiểm tra quyền ở production.

## 1. Runtime checks nằm ở đâu trong luồng NgRx?

Luồng cơ bản của NgRx Store:

```mermaid
flowchart LR
    UI[Component / Facade] -->|dispatch Action| A[Action stream]
    E[NgRx Effect] -->|dispatch Result Action| A
    A --> RC[Runtime checks / meta-reducers]
    RC --> R[Reducer thuần]
    R --> S[State mới]
    S --> Q[Selector / selectSignal]
    Q --> UI
    A --> E
```

Reducer nhận **state trước** và **action**, sau đó trả **state sau**:

```ts
type Reducer<S, A> = (state: S, action: A) => S;
```

NgRx giả định reducer hoạt động theo phong cách **pure function**: không sửa trực tiếp state/action đầu vào, không thực hiện HTTP và không tạo side effect. Runtime checks có thể kiểm tra một số giả định **trong lúc ứng dụng đang chạy**. Chúng không tự xác nhận rằng toàn bộ nghiệp vụ là đúng.

Phân biệt các lớp bảo vệ:

| Lớp | Kiểm tra gì? | Ví dụ lỗi |
| --- | --- | --- |
| **TypeScript** | Kiểu dữ liệu tại thời điểm biên dịch | Truyền chuỗi cho `quantity: number` |
| **NgRx runtime checks** | Một số hành vi/giá trị thực tế khi chạy | `state.items.push(item)`, action chứa `Date` khi bật serializability |
| **Decoder/validator** | Payload từ API/người dùng có hợp đồng hợp lệ | Server gửi `quantity: "10"` |
| **Unit/integration test** | Kết quả nghiệp vụ và chuyển đổi trạng thái | Cộng sai tổng tiền, kết quả HTTP cũ ghi đè |
| **Backend authorization** | Người dùng có quyền thực hiện thao tác không | Sửa đơn hàng không thuộc quyền |

**Quan trọng:** Dù bật mọi runtime check, bạn vẫn có thể viết một reducer **không mutate nhưng tính sai tiền**, hoặc một Effect dùng toán tử sai làm mất yêu cầu của người dùng. Runtime checks là công cụ chẩn đoán **một loại lỗi cụ thể**, không phải một bộ kiểm thử toàn diện.

## 2. Các runtime check phổ biến

`@ngrx/store` hỗ trợ những tùy chọn dưới đây trong cấu hình `runtimeChecks`:

| Cờ | Mục đích chính | Ví dụ vi phạm |
| --- | --- | --- |
| `strictStateImmutability` | Phát hiện **state bị mutate** trong quá trình xử lý | `state.lines.push(line)` hoặc `state.user.name = ...` |
| `strictActionImmutability` | Phát hiện **action/payload bị mutate** | Reducer sửa `action.line.quantity` |
| `strictStateSerializability` | Kiểm tra state có cấu trúc phù hợp để tuần tự hóa | Lưu `Date`, `Map`, class instance trong state |
| `strictActionSerializability` | Kiểm tra action có cấu trúc phù hợp để tuần tự hóa | Dispatch payload chứa `Error` hoặc `File` |
| `strictActionWithinNgZone` | Phát hiện dispatch action ngoài Angular zone trong ứng dụng dùng zone | Callback chạy trong `runOutsideAngular()` rồi dispatch |
| `strictActionTypeUniqueness` | Phát hiện việc **đăng ký trùng action type string** | Hai action creator cùng `'[Cart] Item Added'` |

Đừng nhầm **“action type uniqueness”** với “chỉ được dispatch action đó một lần”. Một action type được phép dispatch nhiều lần; điều bị xem là không ổn là **nhiều action creator** không chủ ý cùng khai báo một chuỗi `type`, làm việc lần theo sự kiện trong DevTools và Effects trở nên nhập nhằng.

### Mặc định nên hiểu thế nào?

Trong nhiều phiên bản NgRx hiện đại, các kiểm tra bất biến của state và action đã được bật sẵn ở development mode. Tuy nhiên, **không suy ra tất cả các cờ còn lại đều mặc định bật**: việc kiểm tra serializability, zone hoặc unique action type có thể cần cấu hình tường minh. Khi nâng cấp dự án, hãy kiểm tra tài liệu và phiên bản `@ngrx/store` đang sử dụng thay vì chép nguyên một bảng default của phiên bản khác.

Mỗi kiểm tra đều có chi phí chạy và có thể chỉ áp dụng trong development. Hãy sử dụng cờ trong môi trường phát triển/kiểm thử để bắt lỗi sớm, đồng thời giữ nguyên các quy tắc thiết kế dữ liệu và validation trong production.

## 3. Bật runtime checks trong Angular

### 3.1. Ứng dụng standalone với `provideStore()`

Ví dụ root Store dùng reducer `cartReducer` được định nghĩa ở phần sau:

```ts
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
          strictActionSerializability: true,
          strictActionWithinNgZone: true,
          strictActionTypeUniqueness: true
        }
      }
    )
  ]
};
```

Đây là cấu hình **chủ đích nghiêm ngặt** để học và chẩn đoán. Nếu ứng dụng đã dùng zoneless change detection, cần xem lại `strictActionWithinNgZone` ở phần 9, không mặc định cấu hình trên đúng cho mọi kiến trúc Angular.

**Vị trí cấu hình:** khai báo runtime checks tại **root Store**. Nếu ứng dụng đăng ký feature riêng bằng `provideState('cart', cartReducer)`, vẫn cần `provideStore()` ở root (có thể là `provideStore()` không reducer) và giữ runtime checks tại root, không cấu hình rời rạc cho từng component.

### 3.2. Ứng dụng NgModule với `StoreModule.forRoot()`

```ts
import { NgModule } from '@angular/core';
import { StoreModule } from '@ngrx/store';
import { cartReducer } from './cart.reducer';

@NgModule({
  imports: [
    StoreModule.forRoot(
      { cart: cartReducer },
      {
        runtimeChecks: {
          strictStateImmutability: true,
          strictActionImmutability: true,
          strictStateSerializability: true,
          strictActionSerializability: true,
          strictActionTypeUniqueness: true
        }
      }
    )
  ]
})
export class AppStoreModule {}
```

Hai cú pháp là hai cách cấu hình root tương ứng với kiến trúc ứng dụng; **không cần cài cả hai root Store trong cùng ứng dụng**. Nếu đã có root Store, sửa cấu hình hiện hữu thay vì thêm root Store thứ hai.

### 3.3. Tại sao phải bật thêm serializability trong bài này?

Một trạng thái NgRx có dữ liệu thuần như `string`, `number`, `boolean`, `null`, array và plain object thường dễ kiểm thử, ghi log và phát lại. Khi lưu một object đặc biệt như `Date` hoặc `Map`, một số thao tác serialize/rehydrate có thể mất hành vi hoặc không bảo toàn cấu trúc. Bật hai cờ `strict*Serializability` giúp phát hiện quyết định dữ liệu như vậy sớm.

**Không phải cứ `JSON.stringify(value)` không ném lỗi là đạt:** có đối tượng có thể chuyển sang chuỗi JSON nhưng khi đọc lại không giữ nguyên kiểu và ngữ nghĩa. Ví dụ `Date` thường thành chuỗi ISO; object được hồi phục không còn phương thức `getTime()`. NgRx áp dụng quy tắc serializability của runtime check, không đơn thuần gọi `JSON.stringify()` cho mọi trường rồi xem kết quả là đủ.

## 4. Mô hình giỏ hàng NgRx làm ví dụ

Một tính năng giỏ hàng có các dữ kiện **nguồn**: danh sách dòng hàng, đơn giá theo VND và số lượng. Tổng số sản phẩm và tổng tiền được tính bằng selector, không lưu lặp thành hai biến có thể ghi.

```ts
// cart.models.ts
export interface CartLine {
  readonly productId: string;
  readonly quantity: number;
  readonly unitPriceVnd: number;
}

export interface CartState {
  readonly lines: readonly CartLine[];
  readonly selectedProductId: string | null;
}

export const initialCartState: CartState = {
  lines: [],
  selectedProductId: null
};
```

Các action mô tả **sự kiện hoặc ý định**, payload chỉ gồm dữ liệu thuần:

```ts
// cart.actions.ts
import { createAction, props } from '@ngrx/store';
import { CartLine } from './cart.models';

export const lineAdded = createAction(
  '[Cart Page] Line Added',
  props<{ line: CartLine }>()
);

export const quantityChanged = createAction(
  '[Cart Page] Quantity Changed',
  props<{ productId: string; quantity: number }>()
);

export const lineRemoved = createAction(
  '[Cart Page] Line Removed',
  props<{ productId: string }>()
);

export const selectedProductChanged = createAction(
  '[Cart Page] Selected Product Changed',
  props<{ productId: string | null }>()
);
```

Reducer tốt trả object mới khi dữ liệu thay đổi và **không sửa object đầu vào**:

```ts
// cart.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  initialCartState, CartLine, CartState
} from './cart.models';
import {
  lineAdded, lineRemoved, quantityChanged,
  selectedProductChanged
} from './cart.actions';

function validQuantity(value: number): boolean {
  return Number.isSafeInteger(value) && value > 0;
}

export const cartReducer = createReducer(
  initialCartState,

  on(lineAdded, (state, { line }) => {
    if (!validQuantity(line.quantity) ||
        !Number.isSafeInteger(line.unitPriceVnd) ||
        line.unitPriceVnd < 0 ||
        state.lines.some(item => item.productId === line.productId)) {
      return state;
    }

    return {
      ...state,
      lines: [...state.lines, { ...line }]
    };
  }),

  on(quantityChanged, (state, { productId, quantity }) => {
    if (!validQuantity(quantity)) return state;
    if (!state.lines.some(item => item.productId === productId)) {
      return state;
    }
    return {
      ...state,
      lines: state.lines.map(item =>
        item.productId === productId
          ? { ...item, quantity }
          : item
      )
    };
  }),

  on(lineRemoved, (state, { productId }) => ({
    ...state,
    lines: state.lines.filter(item => item.productId !== productId),
    selectedProductId:
      state.selectedProductId === productId
        ? null
        : state.selectedProductId
  })),

  on(selectedProductChanged, (state, { productId }) => ({
    ...state,
    selectedProductId: productId
  }))
);
```

Hàm `validQuantity()` là một kiểm tra nghiệp vụ bổ sung — **runtime checks không biết số lượng phải dương**. Với sản phẩm thật, action cho dữ liệu từ server cần được validate trước khi vào Store; reducer có thể từ chối dữ liệu sai hoặc điều hướng sang trạng thái lỗi theo hợp đồng. Nếu giá hàng cần chốt theo phiên giao dịch, phải quyết định nơi xác nhận giá và lúc nào được cập nhật, không tin giá gửi từ client là giá thanh toán.

Selector thuần tính từ state:

```ts
// cart.selectors.ts
import { createFeatureSelector, createSelector } from '@ngrx/store';
import { CartState } from './cart.models';

const selectCartState = createFeatureSelector<CartState>('cart');

export const selectCartLines = createSelector(
  selectCartState,
  state => state.lines
);

export const selectCartTotalQuantity = createSelector(
  selectCartLines,
  lines => lines.reduce((sum, line) => sum + line.quantity, 0)
);

export const selectCartTotalVnd = createSelector(
  selectCartLines,
  lines => lines.reduce(
    (sum, line) => sum + line.quantity * line.unitPriceVnd,
    0
  )
);
```

**Vì sao immutability quan trọng ở đây?** Selector NgRx memoize theo input và thường dựa vào **tham chiếu**. Nếu reducer sửa `state.lines[0].quantity` tại chỗ rồi trả state cũ, selector có thể nhận cùng tham chiếu và **không tính lại**, khiến tổng tiền/tổng số lượng sai dù object bên trong đã đổi. Runtime check bắt kiểu sửa dữ liệu này trước khi nó gây lỗi khó tái hiện.

## 5. `strictStateImmutability` phát hiện mutation trong reducer

Anti-pattern thường gặp:

```ts
// Không sử dụng: sửa thẳng mảng thuộc state.
const brokenCartReducer = createReducer(
  initialCartState,
  on(lineAdded, (state, { line }) => {
    (state.lines as CartLine[]).push(line);
    return state;
  })
);
```

Mã cố ý ép `readonly CartLine[]` về mảng có thể ghi để minh họa lỗi runtime mà TypeScript có thể không ngăn trong dự án cũ, khi có `any` hoặc thư viện mutable. Với `strictStateImmutability` trong development, NgRx có thể đóng băng state; câu lệnh `push()` có thể ném lỗi dạng “object is not extensible” hoặc “cannot assign to read only property”.

Điều runtime check phát hiện không chỉ ở mảng cấp một:

```ts
// Không sử dụng: mutate object con.
on(quantityChanged, (state, { productId, quantity }) => {
  const target = state.lines.find(x => x.productId === productId);
  if (target) {
    (target as { quantity: number }).quantity = quantity;
  }
  return state;
});
```

Reducer đúng:

```ts
on(quantityChanged, (state, { productId, quantity }) => ({
  ...state,
  lines: state.lines.map(line =>
    line.productId === productId
      ? { ...line, quantity }
      : line
  )
}));
```

Không chỉ có `push()` hoặc gán trực tiếp: các thao tác `sort()`, `reverse()`, `splice()` trên array **sửa chính mảng gốc**. Nếu muốn sắp xếp từ Store:

```ts
// Sai khi items là array thuộc state:
// state.lines.sort((a, b) => a.productId.localeCompare(b.productId));

// Đúng: sắp xếp bản sao; có thể làm ở selector nếu chỉ phục vụ UI.
const sorted = [...state.lines].sort(
  (a, b) => a.productId.localeCompare(b.productId)
);
```

Một rủi ro khác là mutate **sau khi action đã hoàn thành** thông qua reference:

```ts
const line = {
  productId: 'P-1',
  quantity: 1,
  unitPriceVnd: 120000
};

store.dispatch(lineAdded({ line }));

// Không nên: line có thể đang được action/state tham chiếu
// hoặc bị runtime checks làm cho read-only ở development.
// line.quantity = 10;
```

Reducer minh họa dùng `{ ...line }` để tránh giữ chính tham chiếu đầu vào. Với object lồng sâu, spread chỉ sao chép **một cấp**; nếu payload chứa nested array/object mà chúng có thể bị mutate từ bên ngoài, cần tạo dữ liệu mới tại đúng ranh giới hoặc chuẩn hóa bất biến theo cấu trúc phù hợp.

## 6. `strictActionImmutability` phát hiện action/payload bị sửa

Action là **sự kiện đã xảy ra hoặc ý định đã dispatch**, được gửi qua nhiều phần của ứng dụng: reducer, Effects và DevTools. Thay đổi payload sau khi dispatch làm sự kiện mất nghĩa ổn định.

Ví dụ lỗi cố ý:

```ts
// Không dùng trong reducer:
on(lineAdded, (state, action) => {
  // Cast ở đây chỉ để minh họa lỗi mà dự án có any/cast
  // vẫn có thể viết ra dù type CartLine là readonly.
  (action.line as { quantity: number }).quantity = 999;
  return state;
});
```

Khi `strictActionImmutability` được bật, việc ghi vào action/payload có thể bị chặn bởi runtime freeze. Lỗi cũng có thể xuất hiện nếu một Effect hoặc service cố mutate object action sau khi đã dispatch.

**Cách đúng:** action mang thông tin đầu vào, reducer tính state mới mà **không sửa cả action lẫn state**. Nếu phải chuẩn hóa payload, tạo object mới:

```ts
on(lineAdded, (state, { line }) => {
  const normalized: CartLine = {
    productId: line.productId.trim(),
    quantity: line.quantity,
    unitPriceVnd: line.unitPriceVnd
  };
  return {
    ...state,
    lines: [...state.lines, normalized]
  };
});
```

Trong ví dụ chuẩn hóa độc lập này, cần bổ sung điều kiện dữ liệu hợp lệ, tránh trùng ID như reducer đầy đủ ở phần 4. Mục đích đoạn mã ngắn là chỉ rõ **tạo giá trị mới** khác với mutate payload.

### Dữ liệu bên ngoài là mutable thì sao?

Một thư viện UI có thể gửi object event mutable, ví dụ `MouseEvent`, hoặc một Date object. Không nên dispatch nguyên object sự kiện chỉ để biết người dùng chọn sản phẩm nào. Thay vào đó, trích **dữ liệu nghiệp vụ tối thiểu**:

```ts
// Không nên:
// store.dispatch(buttonClicked({ event: mouseEvent }));

// Nên:
store.dispatch(selectedProductChanged({ productId: 'P-1' }));
```

Phần này vừa giảm mutation risk, vừa tăng tính tuần tự hóa, bảo mật và khả năng test action độc lập khỏi DOM.

## 7. `strictStateSerializability`: state phải có dạng dữ liệu phù hợp

Đây là nhóm lỗi **khác** với immutability. Một object có thể không bị mutate nhưng vẫn không phù hợp để tuần tự hóa và phát lại một cách ổn định.

### 7.1. Ví dụ state chứa `Date`

```ts
// Không nên khi bật strictStateSerializability:
interface BadRentalState {
  readonly rentalId: string;
  readonly dueAt: Date;
}

const badState: BadRentalState = {
  rentalId: 'R-41',
  dueAt: new Date('2026-12-19T10:00:00.000Z')
};
```

`Date` là một object có prototype và hành vi; dù `JSON.stringify` có thể chuyển nó thành string, khi parse lại nó không còn là Date. Một biểu diễn Store đơn giản và dễ phát lại hơn:

```ts
interface RentalState {
  readonly rentalId: string;
  readonly dueAtIso: string; // ISO-8601 UTC theo hợp đồng API.
}

const state: RentalState = {
  rentalId: 'R-41',
  dueAtIso: '2026-12-19T10:00:00.000Z'
};

// Chỉ tạo đối tượng Date khi thực sự cần biểu diễn/tính toán.
const dueDate = new Date(state.dueAtIso);
```

Một **ngày lịch** không có thời điểm, như `2026-12-19`, nên được lưu theo loại “date-only” riêng. Đừng tự thêm `T00:00:00Z` rồi format theo local timezone nếu quy tắc nghiệp vụ không quy định như vậy.

### 7.2. Các kiểu giá trị cần cân nhắc

| Giá trị đưa vào Store | Vấn đề có thể gặp | Biểu diễn thay thế thường phù hợp |
| --- | --- | --- |
| `Date` | Mất kiểu sau serialize/rehydrate | ISO string/date-only string |
| `Map`, `Set` | Không phải plain JSON data | Object/map-by-ID hoặc array |
| Class instance có phương thức | Prototype/phương thức không được phục hồi | Plain object và hàm domain thuần |
| `Observable`, `Subject` | Không phải snapshot dữ liệu | Giữ stream trong service/Effect, Store chỉ giữ state |
| `FormGroup`, `FormControl` | Có trạng thái nội bộ và vòng đời UI | Form ở component; Store nhận DTO/draft thuần khi cần |
| `HTMLElement`/DOM Event | Dữ liệu UI và reference trình duyệt | ID, string, boolean có ý nghĩa nghiệp vụ |
| `Blob`, `File` | Không phù hợp replay và có thể rất lớn | Xử lý ở upload service, Store chỉ giữ metadata/status |
| `BigInt` | JSON thông thường không hỗ trợ trực tiếp | Decimal string với contract rõ |
| Object có circular reference | Không thể JSON hóa đơn giản | Chuẩn hóa ID/tham chiếu, tránh vòng object |

Đừng biến serializability thành mục tiêu duy nhất: **dữ liệu JSON thuần vẫn có thể sai nghiệp vụ**. Ví dụ `{ totalVnd: -1000 }` là object dễ serialize nhưng không hợp lệ nếu tổng tiền phải không âm.

### 7.3. State chuẩn hóa và selector

Thay vì lưu một graph với nhiều object trỏ vòng về nhau, có thể chuẩn hóa theo ID:

```ts
interface OrdersState {
  readonly ids: readonly string[];
  readonly entities: Readonly<Record<string, {
    readonly id: string;
    readonly customerId: string;
    readonly totalVnd: number;
  }>>;
  readonly selectedOrderId: string | null;
}
```

Selector lấy order theo `selectedOrderId`. Cách này thường giúp tránh reference vòng, dễ cập nhật bất biến và tránh một object selected copy lỗi thời. NgRx Entity có thể hỗ trợ phần chuẩn hóa, nhưng nó **không thay thế** việc validate JSON từ server.

## 8. `strictActionSerializability`: action nên mang dữ liệu thuần

Ví dụ phổ biến: một HTTP Effect gặp lỗi, rồi dispatch nguyên `HttpErrorResponse`:

```ts
// Không nên:
// catchError(error => of(loadProductsFailed({ error })))
// nếu error là HttpErrorResponse/Error object.
```

`HttpErrorResponse` chứa nhiều thông tin hạ tầng, có thể có object không thuần, header và nội dung nhạy cảm. Tốt hơn nên chuẩn hóa thành payload có nghĩa cho nghiệp vụ:

```ts
import { HttpErrorResponse } from '@angular/common/http';
import { createAction, props } from '@ngrx/store';

export interface UiLoadError {
  readonly code: 'NETWORK' | 'UNAUTHORIZED' | 'NOT_FOUND' | 'SERVER';
  readonly httpStatus: number | null;
  readonly message: string;
}

export const productsLoadFailed = createAction(
  '[Products API] Load Failed',
  props<{ requestKey: string; failure: UiLoadError }>()
);

export function toUiLoadError(error: unknown): UiLoadError {
  if (!(error instanceof HttpErrorResponse)) {
    return {
      code: 'SERVER',
      httpStatus: null,
      message: 'Không tải được dữ liệu.'
    };
  }

  const code: UiLoadError['code'] =
    error.status === 0 ? 'NETWORK' :
    error.status === 401 || error.status === 403 ? 'UNAUTHORIZED' :
    error.status === 404 ? 'NOT_FOUND' : 'SERVER';

  return {
    code,
    httpStatus: error.status || null,
    message: 'Không tải được dữ liệu.'
  };
}
```

Ánh xạ lỗi ở đây **không sao chép toàn bộ server response** vào Store và không lộ thông báo kỹ thuật tới UI. Tùy nghiệp vụ có thể giữ correlation ID hoặc mã lỗi server đã được kiểm tra, nhưng không đặt token, cookie, mật khẩu hoặc dữ liệu cá nhân không cần thiết trong action có thể được log bởi DevTools.

### Action từ thao tác upload

Không nên dùng `fileSelected({ file: File })` như một action cần log/replay nếu bật strict serializability. Thường form/component/upload service quản lý đối tượng `File` tạm thời; sau khi upload thành công, dispatch:

```ts
export const uploadCompleted = createAction(
  '[Upload API] Completed',
  props<{
    uploadId: string;
    fileName: string;
    sizeBytes: number;
  }>()
);
```

Nếu kiến trúc buộc phải điều phối một đối tượng không serializable qua action, hãy ghi rõ ranh giới đặc biệt và đánh giá chính sách runtime checks của dự án; **không tắt tất cả kiểm tra** chỉ để tránh một payload có thể được thiết kế lại.

## 9. `strictActionWithinNgZone`: phát hiện dispatch ngoài Angular zone

Trong ứng dụng Angular dùng `zone.js`/`NgZone`, callback từ thư viện bên ngoài hoặc `runOutsideAngular()` có thể dispatch action ngoài zone. Điều này có thể ảnh hưởng tới cách ứng dụng phát hiện thay đổi và lên lịch render, đặc biệt ở những cấu hình phụ thuộc NgZone.

```ts
import { Injectable, NgZone, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { selectedProductChanged } from './cart.actions';

@Injectable()
export class ExternalWidgetBridge {
  private readonly zone = inject(NgZone);
  private readonly store = inject(Store);

  onExternalSelection(productId: string): void {
    // Nếu callback thực sự xảy ra ngoài Angular zone:
    this.zone.run(() => {
      this.store.dispatch(
        selectedProductChanged({ productId })
      );
    });
  }
}
```

Một ví dụ cần phân biệt:

```ts
// Trong code chạy trong Angular zone:
zone.runOutsideAngular(() => {
  // Đoạn này cố ý ở ngoài zone; nếu bật strictActionWithinNgZone,
  // dispatch trực tiếp ở đây có thể bị kiểm tra chặn/cảnh báo.
  // store.dispatch(selectedProductChanged({ productId: 'P-1' }));
});
```

**Không dùng `zone.run()` như một câu thần chú cho mọi ứng dụng.** Angular có cấu hình zoneless; khi không dựa vào NgZone, việc đòi dispatch “bên trong Angular zone” có thể không phù hợp hoặc không mang ý nghĩa như ở ứng dụng zone-based. Trước khi bật cờ này, kiểm tra kiến trúc change detection và phiên bản NgRx/Angular của dự án. Trong hệ thống zoneless, hãy dùng cơ chế thông báo thay đổi và Signal/Store phù hợp thay vì tạo một zone giả chỉ để làm hài lòng kiểm tra.

Kiểm tra NgZone **không** xác nhận action payload hợp lệ hay reducer thuần, và cũng không bảo đảm UI luôn hiển thị đúng khi một request bất đồng bộ đến muộn.

## 10. `strictActionTypeUniqueness`: tránh trùng chuỗi action type

Action trong NgRx được nhận diện bởi trường `type`, ví dụ `'[Cart Page] Line Added'`. Nếu hai nhóm khác nhau dùng cùng chuỗi, DevTools và Effect lọc theo type có thể hiểu nhầm ý nghĩa sự kiện.

```ts
// Hai action creator khác nhau nhưng cố ý đặt cùng type:
const cartLineAdded = createAction(
  '[Cart] Added',
  props<{ productId: string }>()
);

const wishlistLineAdded = createAction(
  '[Cart] Added',
  props<{ productId: string }>()
);
// Không nên: cùng '[Cart] Added' cho hai sự kiện khác nhau.
```

Thiết kế tốt đặt nguồn/sự kiện dễ phân biệt:

```ts
const cartItemAdded = createAction(
  '[Cart Page] Item Added',
  props<{ productId: string }>()
);

const wishlistItemAdded = createAction(
  '[Wishlist Page] Item Added',
  props<{ productId: string }>()
);
```

`strictActionTypeUniqueness` hỗ trợ phát hiện việc **đăng ký action type trùng**. Tùy phiên bản và giai đoạn đăng ký, lỗi có thể xuất hiện khi các action creator được khởi tạo hoặc khi Store/feature được cấu hình. Điều đó không có nghĩa hai lần dispatch **cùng một** `cartItemAdded` là lỗi — chúng có thể tương ứng hai thao tác thực sự khác nhau.

**Đặt tên action có nghĩa:** Cách thường dùng là `'[Nguồn] Sự kiện'`, ví dụ `'[Cart Page] Item Added'` và `'[Cart API] Save Succeeded'`. Tên rõ ràng giúp trace sự kiện khi đọc log, nhưng runtime check không thể đánh giá một tên action “đã diễn đạt đúng nghiệp vụ hay chưa”.

## 11. Những lỗi runtime checks không thể bắt thay cho bạn

### 11.1. Reducer thuần nhưng tính sai

```ts
// Không mutate state/action, nhưng công thức sai:
const wrongTotalVnd = (lines: readonly CartLine[]) =>
  lines.reduce((sum, line) => sum + line.unitPriceVnd, 0);

// Đúng phải tính cả quantity:
const totalVnd = (lines: readonly CartLine[]) =>
  lines.reduce(
    (sum, line) => sum + line.quantity * line.unitPriceVnd,
    0
  );
```

Hai hàm trên đều trả number thuần và dễ serialize; runtime checks không biết “đơn giá phải nhân số lượng”. Cần **unit test theo invariant nghiệp vụ**.

### 11.2. Side effect bất định trong reducer

```ts
// Không dùng trong reducer:
on(lineAdded, state => ({
  ...state,
  // generatedAtIso: new Date().toISOString()
  // randomId: Math.random().toString()
}));
```

Nếu action/reducer gọi `Date.now()` hoặc `Math.random()` rồi lưu một **chuỗi/số serializable**, runtime checks có thể không phản đối. Tuy nhiên reducer không còn deterministic khi replay cùng action/state. Nên tạo ID/timestamp ở **ranh giới action hoặc Effect** rồi đưa vào action dạng dữ liệu thuần để test/replay có đầu vào rõ ràng.

### 11.3. Effect chọn sai toán tử, gây race

Khi người dùng đổi bộ lọc `A → B`, Effect dùng `mergeMap` cho tìm kiếm “chỉ kết quả mới nhất” có thể cho cả hai HTTP request chạy và response A ghi đè B. Action/state vẫn immutable và serializable, nên runtime checks **không phát hiện lỗi thứ tự**.

```ts
// Với thao tác truy vấn mới nhất, ưu tiên switchMap:
search$ = createEffect(() =>
  this.actions$.pipe(
    ofType(searchChanged),
    switchMap(({ query }) =>
      this.api.search(query).pipe(
        map(items => searchSucceeded({ query, items })),
        catchError(() => of(
          searchFailed({ query, message: 'Tải thất bại.' })
        ))
      )
    )
  )
);
```

Đây là **phác thảo Effect**, giả định đã có `actions$`, `api`, `createEffect`, `ofType` và các action/kiểu phù hợp. Reducer nên giữ `requestedQuery` hoặc `requestKey` và chỉ chấp nhận success khớp selection hiện hành, phòng khi có nguồn result khác hoặc cache có kết quả cũ. Kiểm thử phải chủ động cho B về trước A để bảo đảm dữ liệu không bị trộn.

### 11.4. Dữ liệu ngoài sai contract

`HttpClient.get<Product>()` chỉ là generic TypeScript, không tự kiểm tra JSON. Action chứa object plain có `priceVnd: -5000` vẫn có thể vượt qua runtime checks về serialization/immutability. Dùng decoder/validator ở API adapter và kiểm tra nghiệp vụ ở ranh giới thích hợp.

### 11.5. Rò rỉ thông tin qua DevTools/log

Một action hoàn toàn serializable vẫn có thể chứa access token, email không cần thiết, địa chỉ riêng tư hoặc bí mật. Runtime checks không biết payload nào nên được log. Cần áp dụng **data minimization**, tắt/lọc DevTools ở môi trường phù hợp và phân quyền/ghi log an toàn.

### 11.6. Hiệu năng và số request thừa

Hai component cùng dispatch `loadProducts()` có thể tạo hai HTTP GET dù Store và action đều hợp lệ. Thiết kế ownership của việc tải, kiểm tra `status`/request key và test `HttpTestingController.expectOne()`; runtime checks không có nhiệm vụ tự dedup HTTP.

## 12. Debug lỗi runtime checks theo dấu vết

Khi một cờ ném exception trong development, đừng chỉ tắt cờ đó ngay. Dùng quy trình:

1. **Xác định loại check** trong lỗi/stack trace: state/action immutability hay serializability, zone hoặc action type.
2. **Xác định phần tử liên quan:** action type, reducer đang chạy, property path trong state hoặc payload.
3. **Dò điểm ghi nguồn:** `push/splice/sort`, gán object con, getter trả tham chiếu mutable, payload chứa Date/Map, hoặc callback ngoài NgZone.
4. **Sửa ở ranh giới đúng:** reducer tạo state mới; API adapter normalize; Effect ánh xạ lỗi; service đồng bộ zone khi cần.
5. **Viết test hồi quy:** chứng minh behavior và invariant, không chỉ “không còn exception”.
6. **Chạy lại toàn bộ luồng:** gồm trạng thái loading/error, route/filter đổi nhanh và consumer đọc qua selector/Signal.

| Dấu hiệu thường gặp | Nguyên nhân đáng nghi | Hướng kiểm tra |
| --- | --- | --- |
| `Cannot add property ... object is not extensible` | Gọi `push()` trên mảng đã freeze | Xem reducer và reference của action/state |
| `Cannot assign to read only property ...` | Gán trực tiếp vào object bị freeze | Dò nested object, `sort/splice`, reducer hoặc helper |
| Lỗi “not serializable” tại đường dẫn state | Có Date/Map/instance hoặc object ngoài schema | Chuyển về plain data ở adapter |
| Lỗi “not serializable” trong action | Payload chứa Error/File/event/Observable | Dispatch ID, status, message hoặc metadata đã chuẩn hóa |
| Lỗi dispatch ngoài NgZone | Callback chạy ở zone không phù hợp | Kiểm tra `NgZone` và chế độ zoneless |
| Action type đã đăng ký | Hai creator có cùng chuỗi `type` | Đặt tên nguồn và sự kiện duy nhất |
| Selector không cập nhật dù action đã chạy | State mutate hoặc dependency selector sai | Cập nhật immutable, test projector/input |
| Dữ liệu A xuất hiện ở màn B | Race Effect/HTTP hoặc response thiếu key guard | `switchMap` và reducer chỉ nhận key hiện hành |

**Về thông báo lỗi:** Chuỗi exact của exception phụ thuộc phiên bản JavaScript engine, NgRx và bundler. Hãy dựa vào **nhóm check, action type và đường dẫn trong stack**, không viết test gắn chặt vào từng chữ của thông báo lỗi nếu không cần.

## 13. Kiểm thử: chứng minh bất biến thay vì chỉ dựa vào runtime checks

Runtime checks hoạt động tốt khi được bật trong Store development/test, nhưng **reducer thuần cũng phải có unit test**. Nên kết hợp hai kiểu test:

- Test reducer/selector trực tiếp để xác minh công thức và tham chiếu đầu vào không bị sửa.
- Test tích hợp Store với runtime checks để phát hiện mã vi phạm lúc dispatch, đặc biệt với code cũ hoặc helper mutable.

### 13.1. Unit test reducer không mutate

```ts
import { cartReducer } from './cart.reducer';
import { lineAdded, quantityChanged } from './cart.actions';
import { initialCartState } from './cart.models';

describe('cartReducer - immutable updates', () => {
  it('thêm dòng hàng tạo state mới, không sửa state cũ', () => {
    const before = initialCartState;
    const action = lineAdded({
      line: {
        productId: 'P-1',
        quantity: 2,
        unitPriceVnd: 120000
      }
    });

    const after = cartReducer(before, action);

    expect(after).not.toBe(before);
    expect(after.lines).not.toBe(before.lines);
    expect(before.lines).toEqual([]);
    expect(after.lines).toEqual([action.line]);
    expect(action.line.quantity).toBe(2);
  });

  it('đổi số lượng không làm biến đổi bản ghi cũ', () => {
    const before = {
      lines: [{
        productId: 'P-1',
        quantity: 2,
        unitPriceVnd: 120000
      }],
      selectedProductId: null
    };
    const oldLine = before.lines[0];

    const after = cartReducer(
      before,
      quantityChanged({ productId: 'P-1', quantity: 3 })
    );

    expect(oldLine.quantity).toBe(2);
    expect(after.lines[0].quantity).toBe(3);
    expect(after.lines[0]).not.toBe(oldLine);
  });
});
```

Test này không cần TestBed. Nó kiểm tra **kết quả nghiệp vụ và bất biến reference**, nên vẫn có giá trị kể cả khi runtime checks bị tắt trong một build cụ thể.

### 13.2. Test Store runtime checks chặn reducer lỗi

```ts
import { TestBed } from '@angular/core/testing';
import {
  Store, createAction, createReducer, on, provideStore
} from '@ngrx/store';

const increment = createAction('[Counter Test] Increment');

interface CounterState {
  readonly value: number;
  readonly history: readonly number[];
}

const counterInitial: CounterState = {
  value: 0,
  history: []
};

// Reducer CỐ Ý lỗi: chỉ để thử runtime check.
const brokenCounterReducer = createReducer(
  counterInitial,
  on(increment, state => {
    (state.history as number[]).push(state.value + 1);
    return { ...state, value: state.value + 1 };
  })
);

describe('runtime checks - mutation detection', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore(
          { counter: brokenCounterReducer },
          {
            runtimeChecks: {
              strictStateImmutability: true,
              strictActionImmutability: true
            }
          }
        )
      ]
    });
  });

  it('báo lỗi khi reducer sửa mảng state', () => {
    const store = TestBed.inject(Store);
    // Ở setup development, reducer chạy qua runtime check
    // và mutation vào mảng state bị freeze sẽ phát sinh lỗi.
    expect(() => store.dispatch(increment())).toThrow();
  });
});
```

Test tích hợp này minh họa cách runtime check phát hiện bug ngay tại dispatch. Trong những setup NgRx khác, việc xử lý lỗi/đồng bộ state có thể theo lịch và bộ kiểm thử riêng; nếu `toThrow()` không quan sát được lỗi theo cách đồng bộ, hãy dùng cơ chế bắt lỗi phù hợp với phiên bản đang chạy thay vì thêm timeout thực. Điều quan trọng nhất là **không dùng reducer lỗi ở production** và vẫn giữ unit test bất biến cho reducer thật.

### 13.3. Test selector tổng tiền đúng nghiệp vụ

```ts
import {
  selectCartTotalQuantity,
  selectCartTotalVnd
} from './cart.selectors';

describe('cart selectors', () => {
  const lines = [
    { productId: 'P-1', quantity: 2, unitPriceVnd: 120000 },
    { productId: 'P-2', quantity: 1, unitPriceVnd: 50000 }
  ];

  it('tính đúng quantity và tổng VND', () => {
    expect(selectCartTotalQuantity.projector(lines)).toBe(3);
    expect(selectCartTotalVnd.projector(lines)).toBe(290000);
  });
});
```

Kết quả `2 × 120.000 + 1 × 50.000 = 290.000` VND không được kiểm tra bởi serializability hay immutability. Vì vậy test logic và runtime checks phải **bổ sung** nhau.

### 13.4. Test action có payload không serializable

```ts
const badTimeLoaded = createAction(
  '[Time API Test] Loaded',
  props<{ at: Date }>()
);

it('không nên dispatch Date trong action strict-serializable', () => {
  const action = badTimeLoaded({
    at: new Date('2026-12-19T10:00:00.000Z')
  });

  // Khi Store được cấu hình strictActionSerializability: true,
  // dispatch action này phải bị kiểm tra theo quy tắc của NgRx.
  // Trong code thật, thay payload bằng { atIso: string }.
  expect(action.at instanceof Date).toBeTrue();
});
```

Test ngắn này chỉ **định danh payload không mong muốn**, chưa gọi Store để assert runtime exception; muốn xác nhận cờ hoạt động, cần khởi tạo TestBed/Store với `strictActionSerializability: true` và dispatch action đó trong môi trường development. Không lẫn lộn “kiểu payload là Date” với một test đã chứng minh runtime check cụ thể.

## 14. Khi kết hợp Signals, RxJS và NgRx

Runtime checks bảo vệ các **action và state đi qua NgRx Store**. Chúng không tự kiểm soát mọi writable Signal trong component hoặc mọi Subject/Observable trong service.

### NgRx selector sang Signal

```ts
import { Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import {
  selectCartTotalQuantity, selectCartTotalVnd
} from './cart.selectors';

@Component({
  selector: 'app-cart-summary',
  standalone: true,
  template: `
    <p>{{ totalQuantity() }} sản phẩm</p>
    <p>Tổng: {{ totalVnd() }} VND</p>
  `
})
export class CartSummaryComponent {
  private readonly store = inject(Store);

  readonly totalQuantity = this.store.selectSignal(
    selectCartTotalQuantity
  );
  readonly totalVnd = this.store.selectSignal(
    selectCartTotalVnd
  );
}
```

Component chỉ **đọc selector qua Signal**; không cần giữ thêm `signal(0)` rồi subscribe để chép tổng tiền. Runtime checks giúp reducer không mutate state mà selector đang đọc, nhưng việc tính đúng/đủ của selector vẫn cần unit test.

### Chuyển state đồng bộ và bất đồng bộ

Một Effect có thể nhận action `loadProductsRequested`, gọi HTTP và dispatch `loadProductsSucceeded` hoặc `loadProductsFailed`. Dữ liệu nhận từ API cần được chuẩn hóa thành plain DTO/domain trước khi vào action; khi cần “chỉ truy vấn mới nhất”, dùng `switchMap` và test cancellation. Nếu tải nhiều khóa độc lập có thể chạy đồng thời, cần chính sách `mergeMap` hoặc cache theo key; runtime checks không quyết định giúp bạn.

Một phản hồi thành công rỗng phải khác với loading hoặc error. Một union trong state như `'idle' | 'loading' | 'success' | 'error'` là **thiết kế nghiệp vụ** mà runtime checks không tự tạo, nhưng rất cần cho Angular template và kiểm thử.

## 15. Bài thực hành: phát hiện lỗi trong Store quản lý đơn thuê

Một dự án thuê thiết bị có feature NgRx `rentals`. State hiện tại dự kiến chứa:

```ts
interface RentalItem {
  readonly id: string;
  readonly equipmentId: string;
  readonly dailyRateVnd: number;
  readonly days: number;
  readonly dueAtIso: string;
}

interface RentalsState {
  readonly items: readonly RentalItem[];
  readonly selectedId: string | null;
  readonly loadStatus: 'idle' | 'loading' | 'success' | 'error';
  readonly errorMessage: string | null;
}
```

Một nhánh mã cũ có các thao tác:

```ts
// Các ví dụ CỐ Ý SAI để tìm lỗi:
// 1. (state.items as RentalItem[]).push(newItem);
// 2. (action.item as { days: number }).days = 30;
// 3. state.selectedAt = new Date();
// 4. store.dispatch(loadFailed({ error: httpErrorResponse }));
// 5. zone.runOutsideAngular(() => store.dispatch(rentalSelected({ id })));
// 6. createAction('[Rentals] Loaded') được định nghĩa trùng ở hai file.
```

**Nhiệm vụ:**

1. Với mỗi lỗi, chỉ ra cờ runtime check liên quan. Xác định lỗi nào có thể bị **hơn một cờ** phát hiện (ví dụ object non-serializable đồng thời bị mutate).
2. Sửa reducer theo hướng cập nhật bất biến và không mutate action. Dùng `map`, `filter`, spread hoặc entity adapter cho mảng bản ghi.
3. Chuyển `Date` sang ISO string, chuyển `HttpErrorResponse` sang payload gồm `code`, `status` và message công khai; không đưa token hoặc thông tin nhạy cảm vào action.
4. Đặt tên action type theo nguồn/sự kiện rõ ràng; kiểm tra cấu hình `strictActionWithinNgZone` có thực sự phù hợp chế độ change detection của ứng dụng.
5. Viết selector tính `totalVnd = Σ(dailyRateVnd × days)` mà không lưu tổng ở state. Viết unit test với hai đơn có đơn giá `120.000 VND/ngày × 2 ngày` và `50.000 VND/ngày × 1 ngày`.
6. Giả lập người dùng chuyển bộ lọc đang tải; kiểm thử response cũ đến sau không ghi đè kết quả mới. Giải thích vì sao **runtime checks không đủ** để bắt lỗi này.
7. Viết test tích hợp Store development có bật các kiểm tra cần thiết và test reducer thuần để đảm bảo invariant vẫn đúng khi nâng cấp NgRx.

**Tự đối chiếu:** Tổng đúng trong ví dụ là `2 × 120.000 + 1 × 50.000 = 290.000 VND`. `strictStateImmutability` liên quan mutation của `state.items`; `strictActionImmutability` liên quan mutation của `action.item`; serializability liên quan `Date` trong state và object error trong action; NgZone check liên quan dispatch ngoài zone ở ứng dụng zone-based; uniqueness liên quan chuỗi action type trùng. Không cờ nào tự chứng minh phép tính 290.000 VND hay ngăn hoàn toàn race của Effect chọn sai toán tử.

## 16. Checklist khi bật runtime checks

1. **Đã xác định phiên bản NgRx?** Kiểm tra API `runtimeChecks` và giá trị mặc định của phiên bản đang dùng.
2. **Có bật immutability?** Reducer/action không bị mutate, kể cả nested arrays/objects.
3. **Có xem xét strict serializability?** State/action chứa plain data, không vô tình mang Date/Map/Error/File/Observable.
4. **Có đúng NgZone architecture?** Chỉ bật `strictActionWithinNgZone` theo kiến trúc zone-based phù hợp; đánh giá riêng nếu zoneless.
5. **Action type có duy nhất và rõ nghĩa?** Phân biệt nguồn sự kiện, không nhầm uniqueness với giới hạn số lần dispatch.
6. **Có tránh dữ liệu nhạy cảm trong action/state?** Runtime checks không tự kiểm tra bảo mật hoặc quyền.
7. **Có validate dữ liệu từ server?** TypeScript và runtime checks không thay thế runtime schema validation.
8. **Reducer có deterministic?** Không dùng Date.now/Math.random/HTTP trong reducer.
9. **Selector có tính đúng invariant?** Kiểm thử công thức nghiệp vụ và memoization theo tham chiếu.
10. **Effect có xử lý đúng concurrency?** `switchMap`/`concatMap`/`exhaustMap`/`mergeMap` theo semantics, có test race/cancellation.
11. **Có kiểm soát phạm vi state?** Không lưu dữ liệu UI tạm hoặc đối tượng có lifecycle riêng vào Store chung nếu không cần.
12. **Có test lỗi trước khi sửa?** Tái hiện hành vi mutation, serialization, zone hoặc duplicate type để ngăn tái diễn.
13. **Có giữ checks trong dev/test?** Không tắt toàn bộ chỉ vì một lỗi mapping, sửa tại nguồn trước.
14. **Có phân biệt lỗi kỹ thuật với nghiệp vụ?** Lỗi runtime check không có nghĩa tất cả trạng thái/nghiệp vụ đã đúng.

## Kết luận

Runtime checks là một trong những công cụ có giá trị nhất khi học và vận hành **NgRx Store**: chúng giúp phát hiện sớm **mutation của state/action**, **dữ liệu không phù hợp để serialize**, **dispatch ngoài NgZone trong kiến trúc tương ứng** và **action type trùng**. Chúng đặc biệt hữu ích vì lỗi bất biến thường chỉ biểu hiện gián tiếp qua selector memoization, template không cập nhật hoặc trạng thái khó phát lại. Tuy vậy, runtime checks không xác minh logic nghiệp vụ, không validate JSON ngoài, không bảo vệ dữ liệu nhạy cảm và không tự giải quyết lỗi thứ tự request bất đồng bộ. Hãy kết hợp cấu hình phù hợp phiên bản, reducer thuần, action payload rõ, selector dẫn xuất, RxJS Effects đúng semantics và các unit/integration tests có kiểm tra chuyển trạng thái. Đó là nền tảng để xây dựng state đáng tin cậy trong `ANGULAR_REACTIVE_PROGRAMMING`.

## Tài liệu tham khảo

- NgRx — [Runtime checks trong cấu hình Store](https://ngrx.io/guide/store/configuration/runtime-checks): các cờ immutability, serializability, zone và action type.
- NgRx — [Store](https://ngrx.io/guide/store): luồng action/reducer, đăng ký feature và selector.
- NgRx — [Reducers](https://ngrx.io/guide/store/reducers): cập nhật state theo hướng pure và immutable.
- NgRx — [Selectors](https://ngrx.io/guide/store/selectors): memoization và derived state.
- NgRx — [Effects](https://ngrx.io/guide/effects): quản lý side effects và luồng HTTP bất đồng bộ.
- Angular — [Signals](https://angular.dev/guide/signals): đọc dữ liệu phản ứng và dẫn xuất trạng thái.
