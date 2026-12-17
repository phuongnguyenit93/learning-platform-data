# Tránh dispatch nhiều action chỉ để sao chép một thao tác nội bộ

> **Chương:** Action và reducer  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

NgRx Store giúp nhiều phần của ứng dụng Angular cùng hiểu **điều gì đã xảy ra** thông qua action và quyết định **state thay đổi thế nào** trong reducer. Nhưng có một cách dùng khiến kiến trúc ngày càng khó bảo trì: mỗi lần người dùng click, component dispatch hàng loạt action chỉ để diễn tả từng bước cập nhật nội bộ:

~~~ts
// Anti-pattern: một ý định của người dùng bị tách thành
// nhiều lệnh điều khiển chi tiết trạng thái.
save(): void {
  this.store.dispatch(clearProfileError());
  this.store.dispatch(setProfileLoading({ loading: true }));
  this.store.dispatch(setSaveButtonDisabled({ disabled: true }));
  this.store.dispatch(profileSaveRequested({ draft: this.form.getRawValue() }));
}
~~~

Hành động thực sự của người dùng là **yêu cầu lưu hồ sơ**. Xóa lỗi cũ, bật trạng thái đang lưu và vô hiệu hóa nút chỉ là **hệ quả đồng bộ của một transition**. Khi những hệ quả ấy bị biến thành nhiều action riêng, người đọc log rất khó biết chúng thuộc một thao tác nào, và reducer có thể tạo các trạng thái trung gian mâu thuẫn.

Thiết kế thường rõ hơn:

~~~ts
requestSave(): void {
  this.store.dispatch(profileSaveRequested({
    profileId: this.profileId,
    draft: this.readDraftSnapshot(),
    operationId: this.createOperationId()
  }));
}
~~~

Một action đủ để nói lên **ý định**. Reducer xử lý các field state phải thay đổi đồng thời; Effect gửi HTTP và phát **action mới khi có sự kiện mới thật sự xảy ra**, ví dụ server xác nhận lưu thành công. Template lấy `loading` hoặc `canSave` từ selector/ViewModel, không cần component dispatch một action chỉ để đổi nhãn nút.

**Nguyên tắc trung tâm:** *Không đánh đồng số lần cập nhật field với số sự kiện nghiệp vụ cần dispatch.* Ngược lại, cũng **không** áp dụng cứng nhắc “một click chỉ được một action”: các kết quả bất đồng bộ, những sự kiện domain độc lập và hành động tiếp theo có nguồn chứng cứ riêng vẫn xứng đáng có action của chúng.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **ý định người dùng**, **event domain**, **thay đổi state nội bộ** và **kết quả HTTP**.
2. Nhận diện action thừa như `clearError`, `setLoading`, `recalculateTotal` khi chúng chỉ sao chép hệ quả của một thao tác đã biết.
3. Thiết kế một action có payload mang đủ thông tin và reducer thực hiện **một transition đồng bộ, bất biến**.
4. Phân biệt action `Requested` và `Succeeded/Rejected/Unconfirmed` khi có xử lý bất đồng bộ.
5. Sử dụng selectors/`computed` cho dữ liệu dẫn xuất thay vì phát thêm action để cập nhật bản sao.
6. Quyết định thời điểm giữ UI state trong component Signals/RxJS service, và thời điểm dispatch NgRx action cho trạng thái dùng chung.
7. Tránh chuỗi Effect dispatch action vòng vo chỉ để đồng bộ state kỹ thuật; xử lý concurrency theo đúng scope.
8. Kiểm thử action contract, pure reducer, Effect, correlation ID và số request mà không lệ thuộc template.
9. Giải thích khi nào **nhiều action thực sự có ý nghĩa** thay vì đếm action như một chỉ tiêu tối ưu.

## 1. Action nên diễn đạt một sự kiện, không phải từng phép gán

Một action NgRx là một object mô tả điều đã được yêu cầu hoặc điều đã xảy ra trong hệ thống. Ví dụ:

~~~ts
import { createAction, props } from '@ngrx/store';

export const filterChanged = createAction(
  '[Catalog Page] Filter Changed',
  props<{ filter: 'all' | 'available' }>()
);

export const profileSaveRequested = createAction(
  '[Profile Editor] Save Requested',
  props<{
    profileId: string;
    draft: { displayName: string; email: string };
    operationId: string;
  }>()
);

export const profileSaveSucceeded = createAction(
  '[Profile API] Save Succeeded',
  props<{
    profileId: string;
    operationId: string;
    revision: number;
  }>()
);
~~~

Các action có **nghĩa khi xuất hiện trong lịch sử sự kiện**:

- `Filter Changed`: người dùng chọn cách lọc khác.
- `Save Requested`: một yêu cầu lưu được gửi vào workflow.
- `Save Succeeded`: API xác nhận một operation cụ thể thành công.

Ngược lại:

~~~ts
export const setLoading = createAction(
  '[Profile] Set Loading',
  props<{ value: boolean }>()
);

export const setErrorText = createAction(
  '[Profile] Set Error Text',
  props<{ text: string | null }>()
);

export const disableSaveButton = createAction(
  '[Profile] Disable Save Button',
  props<{ value: boolean }>()
);
~~~

Không phải mọi action có tên `Set X` đều sai. Nhưng những action trên có nguy cơ để component/Effect **chỉ đạo cách reducer sửa từng field**, thay vì reducer tự bảo vệ một transition có ý nghĩa. Khi code cứ dispatch những action này theo cụm cố định, rất có thể chúng nên được gộp vào logic xử lý **một action có ngữ nghĩa**.

### 1.1. Phân biệt bốn thứ thường bị trộn

| Khái niệm | Ví dụ | Nơi thường xử lý |
| --- | --- | --- |
| **Ý định người dùng** | “Lưu bản nháp này” | Handler → action/command |
| **Event từ nguồn bên ngoài** | “Server xác nhận revision 9” | Effect/API adapter → action kết quả |
| **Transition nội bộ** | Xóa error cũ và đặt trạng thái saving | Reducer khi nhận một action |
| **Dữ liệu dẫn xuất** | `canSave = valid && !saving` | Selector/`computed`/ViewModel |

Hai khái niệm sau thường **không cần action riêng** nếu chúng chỉ là hệ quả của cùng một event.

### 1.2. Action không phải RPC gọi setter

Đây là tư duy “gọi store như object mutable từ xa”:

~~~ts
this.store.dispatch(setCurrentId({ id }));
this.store.dispatch(setDetailsVisible({ visible: true }));
this.store.dispatch(clearDetailsError());
this.store.dispatch(markDetailsNotLoaded());
~~~

Trong domain, có thể người dùng chỉ vừa yêu cầu **mở chi tiết sản phẩm**:

~~~ts
this.store.dispatch(productDetailsOpened({ productId: id }));
~~~

Reducer có thể chọn ID, đặt trạng thái details về trạng thái cần tải và dọn lỗi cũ trong **một transition**. Nhưng nếu “mở chi tiết” thực ra chỉ mở một tooltip cục bộ không có consumer khác, một Angular Signal trong component có thể còn đơn giản hơn NgRx.

### 1.3. Từ “một action” không suy ra “một field”

Một action có thể được xử lý bởi nhiều reducers khác nhau. Một reducer cũng có thể cập nhật nhiều field trong một lần trả về object mới. Không có quy tắc một action chỉ được đổi một giá trị.

~~~ts
interface DetailsState {
  selectedId: string | null;
  loading: boolean;
  error: string | null;
}

// Một transition tự nhất quán cho một event có ý nghĩa.
const next: DetailsState = {
  selectedId: id,
  loading: true,
  error: null
};
~~~

Điểm cần bảo đảm là **bất biến của state trước và sau transition**, không phải giữ cho reducer “mỗi case chỉ sửa một field”.

## 2. Vì sao dispatch nhiều action kỹ thuật cho một click gây hại?

### 2.1. Tạo ra các trạng thái trung gian không có nghĩa

Giả sử một click Lưu cần thay `error=null` và `status='saving'`. Nếu dispatch riêng hai action:

~~~text
State trước:    { status: 'error', error: 'Hết phiên' }
clearError      { status: 'error', error: null }
setSaving       { status: 'saving', error: null }
~~~

Giữa hai dispatch, store đã có một state `status='error'` nhưng `error=null`. Component, Effect hoặc DevTools có thể quan sát trạng thái đó. Nếu invariant yêu cầu `status='error'` phải có message, ta vừa vi phạm invariant dù sau cùng UI có thể trông đúng.

Một reducer xử lý `saveRequested` sẽ trả thẳng:

~~~ts
return {
  ...state,
  save: { kind: 'saving', operationId }
};
~~~

Không có trạng thái trung gian “error mà không có error”.

### 2.2. Mất mối liên hệ giữa ý định và hệ quả

Trong lịch sử action:

~~~text
Clear Error
Set Loading True
Disable Save
Save Requested
Set Loading False
Update Revision
Show Success Toast
~~~

Khó biết action nào thuộc cùng một lần lưu, và một side effect phát lỗi có thể bỏ sót `Set Loading False`. Ngược lại:

~~~text
[Profile Editor] Save Requested   operation=op-21
[Profile API] Save Succeeded      operation=op-21, revision=9
~~~

Action trail nói rõ **ý định → kết quả**. Reducer quyết định state tương ứng; UI quyết định nút nào disabled và thông báo nào hiển thị từ ViewModel.

### 2.3. Tăng coupling và số thứ cần sửa khi đổi UI

Nếu đổi từ nút “Lưu” sang autosave, logic action cũ có thể chứa nhiều chi tiết giao diện như `setButtonDisabled` hoặc `closeSpinner`. Những action ấy vốn không phải hợp đồng domain; giờ Effect, reducer và các component đều bị buộc sửa theo.

Một `saveRequested` có thể được tái sử dụng bởi nút Lưu, phím tắt Ctrl+S hoặc autosave policy mà **không thay ý nghĩa**.

### 2.4. Dễ tạo vòng lặp và chuỗi Effect khó theo dõi

~~~text
Save Requested
  -> Effect A dispatch Set Loading
  -> Effect B dispatch Clear Error
  -> Effect C dispatch Start HTTP
  -> Effect D dispatch Update Revision
  -> Effect E dispatch Recalculate Display
  -> Effect F dispatch Finish Loading
~~~

Khi nhiều Effects phản ứng với action chỉ để điều phối trạng thái kỹ thuật, một thay đổi nhỏ có thể gây race hoặc vòng dispatch khó lần theo. **Effects nên điều phối side effect và các event thực sự phát sinh**, reducers nên thay đổi state đồng bộ và selectors nên dẫn xuất dữ liệu.

### 2.5. Debugging không tốt lên chỉ vì số action tăng

DevTools có nhiều dòng hơn không đồng nghĩa hệ thống dễ truy vết hơn. Action history hữu ích khi một dòng cho biết **điều gì xảy ra**, payload có correlation và reducer có logic rõ. Các action `Set Flag True/False` rải rác thường tạo nhiễu thay vì cung cấp bằng chứng.

## 3. Kỹ thuật đầu tiên: gộp các cập nhật cùng nguyên nhân vào một reducer

Xét trang giỏ hàng lưu một danh sách mặt hàng **cục bộ trong client**. Người dùng bấm “Thêm vào giỏ”. Tính năng chưa gọi HTTP và chưa cần kết nối store với backend.

### 3.1. Cách nhiều action

~~~ts
addToCart(product: Product): void {
  this.store.dispatch(cartItemAdded({ product }));
  this.store.dispatch(cartCountIncremented());
  this.store.dispatch(cartSubtotalRecalculated());
  this.store.dispatch(cartEmptyFlagChanged({ empty: false }));
}
~~~

Ba action cuối không biểu đạt sự kiện mới: chúng là những hệ quả của việc thêm một sản phẩm. Nếu `cartItemAdded` bị từ chối vì sản phẩm không hợp lệ mà những action còn lại vẫn chạy, count/subtotal có thể lệch.

### 3.2. Một action cho một ý định

~~~ts
import { createAction, props } from '@ngrx/store';

export interface CartProduct {
  id: string;
  name: string;
  unitPriceCents: number;
}

export const cartItemAdded = createAction(
  '[Product List] Cart Item Added',
  props<{ product: CartProduct }>()
);

export const cartQuantityChanged = createAction(
  '[Cart Page] Quantity Changed',
  props<{ productId: string; quantity: number }>()
);
~~~

Tên action mô tả sự kiện: sản phẩm được thêm, người dùng đổi số lượng. Nó không chỉ đạo store phải set ba cờ nào.

### 3.3. Reducer chỉ lưu nguồn sự thật

~~~ts
import { createReducer, on } from '@ngrx/store';

export interface CartLine {
  productId: string;
  name: string;
  unitPriceCents: number;
  quantity: number;
}

export interface CartState {
  lines: readonly CartLine[];
}

export const initialCartState: CartState = {
  lines: []
};

export const cartReducer = createReducer(
  initialCartState,
  on(cartItemAdded, (state, { product }): CartState => {
    if (
      !product.id.trim() ||
      !Number.isSafeInteger(product.unitPriceCents) ||
      product.unitPriceCents < 0
    ) {
      return state;
    }

    const existing = state.lines.find(
      line => line.productId === product.id
    );

    const lines: CartLine[] = existing
      ? state.lines.map(line => line.productId === product.id
        ? { ...line, quantity: line.quantity + 1 }
        : line
      )
      : [...state.lines, {
          productId: product.id,
          name: product.name,
          unitPriceCents: product.unitPriceCents,
          quantity: 1
        }];

    return { ...state, lines };
  }),
  on(cartQuantityChanged, (state, { productId, quantity }): CartState => {
    if (!Number.isSafeInteger(quantity) || quantity < 1) {
      return state;
    }
    if (!state.lines.some(line => line.productId === productId)) {
      return state;
    }

    return {
      ...state,
      lines: state.lines.map(line => line.productId === productId
        ? { ...line, quantity }
        : line
      )
    };
  })
);
~~~

`cartReducer` không tự dispatch action tiếp. Một lần xử lý `cartItemAdded` tạo ra một CartState mới, không mutate mảng cũ và không để một action kỹ thuật khác “hoàn thiện” transition.

**Giới hạn của ví dụ:** đây là logic giỏ hàng client đơn giản, chưa xử lý khuyến mãi, thuế, tồn kho, giới hạn số lượng hay giá sản phẩm xác thực tại backend. Giá cuối cùng khi thanh toán phải do server xác nhận. Với dữ liệu tiền, số cent nguyên là cách minh họa tránh lỗi số thực phổ biến, nhưng sản phẩm thật vẫn cần policy tiền tệ và giới hạn tràn số.

### 3.4. Selector tính các field dẫn xuất

~~~ts
import { createFeatureSelector, createSelector } from '@ngrx/store';

export const selectCartState =
  createFeatureSelector<CartState>('cart');

export const selectCartLines = createSelector(
  selectCartState,
  state => state.lines
);

export const selectCartItemCount = createSelector(
  selectCartLines,
  lines => lines.reduce((count, line) => count + line.quantity, 0)
);

export const selectCartSubtotalCents = createSelector(
  selectCartLines,
  lines => lines.reduce(
    (subtotal, line) =>
      subtotal + line.unitPriceCents * line.quantity,
    0
  )
);

export const selectCartIsEmpty = createSelector(
  selectCartLines,
  lines => lines.length === 0
);
~~~

Không cần `cartCountChanged`, `subtotalUpdated` hay `emptyFlagChanged`. Chúng là **hàm dẫn xuất từ cùng nguồn sự thật**. Memoized selectors giúp tái sử dụng biểu thức theo state input, nhưng không phải cớ để chứa side effect trong selector.

### 3.5. Component chỉ dispatch sự kiện thật

~~~ts
addToCart(product: CartProduct): void {
  this.store.dispatch(cartItemAdded({ product }));
}
~~~

Template có thể đọc `store.selectSignal(selectCartItemCount)`, `selectCartSubtotalCents` và `selectCartIsEmpty`. Mọi giá trị cùng phản ánh kết quả của một transition thay vì chờ một chuỗi cập nhật rời rạc.

## 4. Không phải event nào cũng cần NgRx action

Một click có thể là **chi tiết UI cục bộ** không có ý nghĩa với các feature khác. Nếu một modal chỉ cần mở/đóng tab, một Angular Signal là đủ:

~~~ts
import { Component, signal } from '@angular/core';

type Tab = 'summary' | 'details';

@Component({
  selector: 'app-item-modal',
  standalone: true,
  template: `
    <button type="button" (click)="selectTab('summary')">
      Tổng quan
    </button>
    <button type="button" (click)="selectTab('details')">
      Chi tiết
    </button>
    @if (activeTab() === 'summary') {
      <p>Đang xem tổng quan.</p>
    } @else {
      <p>Đang xem chi tiết.</p>
    }
  `
})
export class ItemModalComponent {
  readonly activeTab = signal<Tab>('summary');

  selectTab(tab: Tab): void {
    this.activeTab.set(tab);
  }
}
~~~

Không cần:

~~~ts
this.store.dispatch(modalTabChangeRequested({ tab }));
this.store.dispatch(modalTabChanged({ tab }));
this.store.dispatch(modalTabChangeCompleted());
~~~

Nếu tab chỉ nằm trong modal, ba action ấy không tăng tính đúng đắn. Nếu tab phải được bookmark, có thể route/query parameter là nguồn sự thật tốt hơn Store; nếu nhiều feature cần đồng bộ tab, lúc ấy đánh giá phạm vi sở hữu và action phù hợp.

### 4.1. Checklist ba câu hỏi trước khi dispatch

1. **Có điều gì mới thật sự xảy ra hoặc được yêu cầu không?** Nếu chỉ là cập nhật cờ theo event đã biết, để reducer/selector lo.
2. **Ai cần biết điều này?** Nếu chỉ một component tạm thời, dùng Signal/local state khi phù hợp.
3. **Có nguồn chứng cứ hoặc vòng đời độc lập không?** HTTP trả kết quả, payment được xác nhận hoặc người dùng đổi filter là event riêng; tính lại subtotal không phải event độc lập.

## 5. Khi có HTTP: một request action không thay thế các event kết quả

Tránh dispatch dư thừa **không có nghĩa chỉ phát một action cho cả vòng đời HTTP**. Đây là ba thời điểm có ý nghĩa khác nhau:

1. Người dùng **yêu cầu** lưu một snapshot.
2. Server **xác nhận** đã lưu, kèm revision.
3. Hoặc server từ chối, hoặc kết quả không thể xác minh qua kết nối hiện tại.

Một handler **không được tự dispatch success** ngay sau khi dispatch request. Nếu HTTP còn pending, UI chưa được báo “Đã lưu”.

### 5.1. Mô hình kết quả để tránh những cờ trái nhau

~~~ts
export interface ProfileDraft {
  displayName: string;
  email: string;
}

export type ProfileSaveState =
  | { kind: 'idle' }
  | {
      kind: 'saving';
      operationId: string;
      profileId: string;
      submitted: ProfileDraft;
    }
  | {
      kind: 'saved';
      operationId: string;
      profileId: string;
      submitted: ProfileDraft;
      revision: number;
    }
  | {
      kind: 'rejected';
      operationId: string;
      message: string;
    }
  | {
      kind: 'unconfirmed';
      operationId: string;
      profileId: string;
      submitted: ProfileDraft;
    };

export interface ProfileFeatureState {
  save: ProfileSaveState;
}

export const initialProfileState: ProfileFeatureState = {
  save: { kind: 'idle' }
};
~~~

Union loại bỏ các tổ hợp như `loading=true`, `success=true` và `error=true` cùng lúc. Cũng không cần action `clearError` vì một state mới với `kind:'saving'` **đã không còn mang field error**.

### 5.2. Các action chỉ đại diện cho các bước có ý nghĩa

~~~ts
import { createAction, props } from '@ngrx/store';

export const profileSaveRequested = createAction(
  '[Profile Editor] Save Requested',
  props<{
    profileId: string;
    operationId: string;
    draft: ProfileDraft;
  }>()
);

export const profileSaveSucceeded = createAction(
  '[Profile API] Save Succeeded',
  props<{
    profileId: string;
    operationId: string;
    revision: number;
  }>()
);

export const profileSaveRejected = createAction(
  '[Profile API] Save Rejected',
  props<{
    operationId: string;
    message: string;
  }>()
);

export const profileSaveUnconfirmed = createAction(
  '[Profile API] Save Unconfirmed',
  props<{
    profileId: string;
    operationId: string;
  }>()
);
~~~

`Save Requested` xuất phát từ người dùng; ba action sau xuất phát từ **kết quả quan sát được sau khi gọi backend**. Một HTTP status chỉ được coi là `Rejected` nếu API contract bảo đảm thao tác ghi chưa được áp dụng (ví dụ validation rejection trước commit). Với lỗi mạng/timeout/HTTP không có cam kết rõ, client nên biểu diễn `Unconfirmed` và có đường **đối soát**.

### 5.3. Reducer cập nhật các field liên quan trong cùng transition

~~~ts
import { createReducer, on } from '@ngrx/store';

export const profileReducer = createReducer(
  initialProfileState,

  on(profileSaveRequested, (
    state,
    { profileId, operationId, draft }
  ): ProfileFeatureState => {
    // Một editor chỉ chấp nhận một save đang chạy.
    if (state.save.kind === 'saving' ||
        state.save.kind === 'unconfirmed') {
      return state;
    }
    if (!profileId.trim() || !operationId.trim()) return state;

    return {
      ...state,
      save: {
        kind: 'saving',
        profileId,
        operationId,
        submitted: { ...draft }
      }
    };
  }),

  on(profileSaveSucceeded, (
    state,
    { profileId, operationId, revision }
  ): ProfileFeatureState => {
    const current = state.save;
    if (current.kind !== 'saving' ||
        current.operationId !== operationId ||
        current.profileId !== profileId ||
        !Number.isSafeInteger(revision) ||
        revision < 0) {
      return state; // Kết quả cũ/sai entity không ghi đè.
    }

    return {
      ...state,
      save: {
        kind: 'saved',
        profileId,
        operationId,
        submitted: current.submitted,
        revision
      }
    };
  }),

  on(profileSaveRejected, (
    state,
    { operationId, message }
  ): ProfileFeatureState => {
    if (state.save.kind !== 'saving' ||
        state.save.operationId !== operationId) return state;

    return {
      ...state,
      save: {
        kind: 'rejected',
        operationId,
        message
      }
    };
  }),

  on(profileSaveUnconfirmed, (
    state,
    { profileId, operationId }
  ): ProfileFeatureState => {
    const current = state.save;
    if (current.kind !== 'saving' ||
        current.operationId !== operationId ||
        current.profileId !== profileId) return state;

    return {
      ...state,
      save: {
        kind: 'unconfirmed',
        operationId,
        profileId,
        submitted: current.submitted
      }
    };
  })
);
~~~

Điểm cần nhìn là **reducer không dispatch** `setLoading(false)` hay `clearError()`. Mỗi event có nghĩa tạo **một state nhất quán**. `operationId` ngăn response thuộc một lần lưu cũ cập nhật state của lần lưu mới.

**Giới hạn minh họa:** reducer trên quản lý **một editor/một operation tại một thời điểm**. Nó chưa có flow đối soát `unconfirmed` và chưa chứa business version guard đầy đủ. Một feature hỗ trợ nhiều profile song song cần state **theo `profileId`** với policy concurrency cho mỗi entity, không dùng một `save` toàn cục.

### 5.4. Effect điều phối HTTP, không nhân bản trạng thái của reducer

~~~ts
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { Store } from '@ngrx/store';
import { concatLatestFrom } from '@ngrx/operators';
import {
  catchError,
  exhaustMap,
  filter,
  map,
  of
} from 'rxjs';

@Injectable({ providedIn: 'root' })
export class ProfileApi {
  private readonly http = inject(HttpClient);

  update(
    profileId: string,
    draft: ProfileDraft,
    operationId: string
  ) {
    return this.http.put<{ revision: number }>(
      '/api/profiles/' + encodeURIComponent(profileId),
      draft,
      { headers: { 'Idempotency-Key': operationId } }
    );
  }
}

@Injectable()
export class ProfileEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly api = inject(ProfileApi);

  readonly save$ = createEffect(() =>
    this.actions$.pipe(
      ofType(profileSaveRequested),
      // Lấy state sau khi action request được reducer xử lý.
      concatLatestFrom(() => this.store.select(selectProfileSave)),
      filter(([action, save]) =>
        save.kind === 'saving' &&
        save.operationId === action.operationId &&
        save.profileId === action.profileId
      ),
      // Chính sách ở đây CHỈ cho một editor/profile cùng lúc.
      exhaustMap(([action]) =>
        this.api.update(
          action.profileId,
          action.draft,
          action.operationId
        ).pipe(
          map(response => profileSaveSucceeded({
            profileId: action.profileId,
            operationId: action.operationId,
            revision: response.revision
          })),
          catchError((error: unknown) => {
            if (error instanceof HttpErrorResponse &&
                error.status === 422) {
              // Chỉ đúng nếu hợp đồng API xác nhận 422
              // là từ chối trước commit.
              return of(profileSaveRejected({
                operationId: action.operationId,
                message: 'Dữ liệu không được chấp nhận.'
              }));
            }
            return of(profileSaveUnconfirmed({
              profileId: action.profileId,
              operationId: action.operationId
            }));
          })
        )
      )
    )
  );
}
~~~

Giả định `selectProfileSave` là selector đọc đúng `ProfileSaveState` trong feature đã được đăng ký. `concatLatestFrom` (trong `@ngrx/operators` của các phiên bản tương ứng) giúp Effect kiểm tra **request đã được reducer chấp nhận** trước khi gọi API; request không hợp lệ hoặc đã bị guard không tự kích hoạt HTTP. `exhaustMap` bỏ các request trùng phát khi inner đang hoạt động trong scope một editor. Không đặt `catchError` ngoài toàn bộ Effect nếu muốn action stream tiếp tục nhận lệnh về sau.

**Chú ý:** trường `Idempotency-Key` ở ví dụ là một **giao ước giả định với backend**, không mặc nhiên được mọi API hỗ trợ. Chỉ gửi header không tạo ra idempotency nếu server không thực thi deduplication. Những request timeout cần một API đối soát hoặc retry cùng logical operation có bảo đảm phía server.

### 5.5. Một action được xử lý đồng bộ trước khi Effect gọi API

Theo luồng NgRx thông thường, `saveRequested` được giảm vào Store rồi Effect theo dõi action phát ra. Việc lấy SaveState sau reducer giúp tránh tình huống:

~~~text
Yêu cầu B trong khi A đang saving
Reducer: từ chối B, giữ operation A
Effect: nhận B nhưng xác minh activeOperation != B
Effect: KHÔNG gửi HTTP B
~~~

Nếu Effect chỉ dùng `exhaustMap` mà reducer lại vô điều kiện đặt operation B thành saving, UI có thể kẹt ở trạng thái “đang lưu B” dù Effect đã **bỏ B**. Do đó **reducer và Effect phải nhất quán về điều kiện chấp nhận**. Với workflow phức tạp hơn, có thể dùng action `Save Accepted/Started` riêng khi owner thực sự tiếp nhận command, hoặc tổ chức command owner theo entity để một policy kiểm soát cả hai nơi.

### 5.6. Action kết quả phải giữ correlation

Ví dụ user gửi A rồi B trong các thời điểm hợp lệ; response A đến muộn vì một transport khác/replay. Nếu reducer chỉ lắng nghe:

~~~ts
on(profileSaveSucceeded, state => ({
  ...state,
  save: { kind: 'saved' }
}))
~~~

thì không biết success ấy thuộc A hay B. Guard bằng `operationId`, `profileId` và revision theo contract giúp **không để kết quả cũ chiếm state mới**. Một action có ý nghĩa nhưng payload thiếu correlation vẫn là thiết kế chưa an toàn.

## 6. Selector/ViewModel thay cho action cập nhật trạng thái hiển thị

Từ `ProfileSaveState`, template cần biết:

- Nút Lưu có đang bận không.
- Có thể bắt đầu request mới không.
- Nhãn cần hiển thị.
- Thông báo vừa lưu hay cần đối soát.

Không tạo các action `disableButton`, `showSpinner`, `showSuccessLabel` chỉ để cập nhật UI.

### 6.1. Một selector chỉ đọc remote save state

~~~ts
import {
  createFeatureSelector,
  createSelector
} from '@ngrx/store';

export const selectProfileFeature =
  createFeatureSelector<ProfileFeatureState>('profile');

export const selectProfileSave = createSelector(
  selectProfileFeature,
  state => state.save
);

export const selectSaveStatusVm = createSelector(
  selectProfileSave,
  save => ({
    isSaving: save.kind === 'saving',
    needsReconciliation: save.kind === 'unconfirmed',
    statusText:
      save.kind === 'saving' ? 'Đang lưu...' :
      save.kind === 'saved' ? 'Đã lưu phiên bản ' + save.revision :
      save.kind === 'rejected' ? save.message :
      save.kind === 'unconfirmed'
        ? 'Chưa xác minh được kết quả lưu.'
        : null
  })
);
~~~

Khi reducer nhận `profileSaveRequested`, selector tự đổi `isSaving`. Khi success về, selector tự hiển thị revision. **Không có action thứ hai để bật/tắt spinner**.

### 6.2. Kết hợp với draft của Reactive Forms

Một editor có thể giữ `FormGroup` cục bộ, còn NgRx giữ **trạng thái lưu từ server**. Nếu muốn disable nút khi form chưa valid hoặc user không có quyền:

~~~ts
import { computed } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { map, startWith } from 'rxjs';

// Fragment bên trong component đã inject Store và sở hữu form.
readonly formSnapshot = toSignal(
  this.form.events.pipe(
    startWith(null),
    map(() => ({
      valid: this.form.status === 'VALID',
      dirty: this.form.dirty
    }))
  ),
  { requireSync: true }
);

readonly saveState = this.store.selectSignal(selectProfileSave);

readonly canSave = computed(() => {
  const form = this.formSnapshot();
  const save = this.saveState();

  return form.valid &&
    form.dirty &&
    save.kind !== 'saving' &&
    save.kind !== 'unconfirmed';
});
~~~

`form.events` được quan sát một lần qua `toSignal`; `computed` tạo điều kiện disable theo cả form và state ghi. Không cần action `setSaveButtonEnabled` mỗi lần form VALID/PENDING hoặc HTTP đổi phase. `canSave` trong một ứng dụng thật còn cần xét permission, snapshot đã xác nhận và chính sách reset.

### 6.3. Tránh lưu những giá trị dẫn xuất như “nguồn sự thật” thứ hai

~~~ts
// Anti-pattern: ba fields có thể bị cập nhật không đồng bộ.
interface ProfileUiFlags {
  isSaving: boolean;
  isButtonDisabled: boolean;
  showSpinner: boolean;
}
~~~

Nếu spinner và disabled đều được xác định bởi SaveState, lưu chúng thành fields editable khiến reducer phải quản lý ba bản sao của cùng một ý nghĩa. Tính chúng qua selector/`computed` giúp tránh dispatch thêm action và ngăn stale flags.

## 7. Action naming: “yêu cầu”, “đã xảy ra” và “kết quả” phải đúng nguồn

Một action tên `Profile Saved` nhưng được dispatch ngay khi click sẽ **nói sai điều đã xảy ra**. Để xem action trail như lịch sử đáng tin, tên và source phải đúng:

| Tình huống | Tên action phù hợp | Ai biết chắc điều đó? |
| --- | --- | --- |
| User click Lưu | `[Profile Editor] Save Requested` | Component |
| API xác nhận lưu xong | `[Profile API] Save Succeeded` | API/Effect |
| API từ chối theo hợp đồng | `[Profile API] Save Rejected` | API/Effect |
| Kết quả thao tác ghi không xác định | `[Profile API] Save Unconfirmed` | Transport/Effect |
| User đổi filter local | `[Catalog Page] Filter Changed` | Component |
| Server push cập nhật entity version | `[Entity Stream] Version Observed` | Adapter của stream |
| Tính lại số lượng sau thay đổi lines | **Không cần action** | Selector |
| Xóa lỗi cũ khi bắt đầu lưu | **Không cần action riêng** | Reducer xử lý Requested |

Nên sử dụng namespace nguồn như `[Feature UI]`, `[API]` hay `[Router]` theo conventions của dự án. Không biến source prefix thành nhãn kỹ thuật tùy tiện; ý nghĩa của event phải có thể giải thích cho reviewer và người kiểm thử.

### 7.1. Command và event: hai góc nhìn bổ sung

Một số action tên `Requested` mang tính command: hệ thống **đề nghị thực hiện**. Action tên `Succeeded` hoặc `Changed` biểu diễn **sự kiện đã xảy ra**. Cả hai có thể dùng trong NgRx, nhưng phải tránh nhầm lẫn:

- Command có thể **bị từ chối**, bị trì hoãn hoặc chưa có kết quả.
- Event kết quả phải gắn với **bằng chứng đúng** của operation.
- Reducer không được cho rằng mọi command đã được server chấp nhận.

### 7.2. Không dispatch action để kể lại chính action vừa xảy ra

~~~ts
// Anti-pattern: chỉ đổi tên mà không thêm sự kiện.
onSaveRequested$ = createEffect(() =>
  this.actions$.pipe(
    ofType(profileSaveRequested),
    map(action => profileSaveStarted({
      operationId: action.operationId
    }))
  )
);
~~~

Nếu `Started` chỉ đồng nghĩa “đã nhận action Requested” và không có policy nhận/từ chối ở giữa, Effect này thường không thêm thông tin: reducer có thể chuyển state sang saving ngay trong `on(Requested)`.

**Ngoại lệ hợp lý:** nếu hệ thống có queue/worker/admission control, `Requested` và `Accepted/Started` là **hai sự kiện khác nhau**. Ví dụ một job chỉ bắt đầu sau khi slot worker được cấp; action `Started` khi ấy là kết quả thật sự chứ không phải “đổi nhãn action”.

## 8. Khi nào nhiều action thực sự đúng?

Mục tiêu không phải đạt số lượng action ít nhất. Mục tiêu là **mỗi action đại diện cho một ý nghĩa có thể kiểm chứng và cần được tiêu thụ độc lập**.

### 8.1. Một ý định có vòng đời bất đồng bộ

~~~text
User click Lưu
  → Save Requested              (ý định)
      → HTTP PUT
          → Save Succeeded      (bằng chứng server đã lưu)
          hoặc Save Rejected    (server từ chối theo contract)
          hoặc Save Unconfirmed (không biết kết quả ghi)
~~~

Các action kết quả ở đây **không phải action thừa**: chúng phản ánh những thời điểm và nguồn sự thật khác nhau. Reducer không thể biết revision server trước khi API trả lời.

### 8.2. Một quy trình có các mốc nghiệp vụ độc lập

Một đơn hàng có thể trải qua:

~~~text
Order Submitted
Payment Authorized
Inventory Reserved
Order Confirmed
Shipment Dispatched
~~~

Đó là các sự kiện thực sự khác nhau, có thể do các dịch vụ khác nhau xác nhận. Không nên gộp chúng thành một action `orderCompleted` ngay khi user click thanh toán, vì mỗi bước có thể chưa xảy ra hoặc thất bại độc lập.

Ngược lại, nếu khi `Payment Authorized` reducer cần đổi `paymentStatus`, `lastUpdatedAt` và `canCancel` dẫn xuất, nó không cần dispatch ba action setter tiếp theo.

### 8.3. Một click có thể tạo nhiều logical operations độc lập

Người dùng chọn “Lưu và gửi thông báo”:

- Lưu hồ sơ vào backend.
- Sau khi server xác nhận lưu, gửi một thông báo tới người quản lý.

Đây có thể là **một workflow** với command ban đầu:

~~~ts
this.store.dispatch(profileSaveAndNotifyRequested({
  profileId,
  draft,
  operationId
}));
~~~

Effect/worker điều phối: lưu xong phát `Profile Save Succeeded`; khi thông báo được backend tiếp nhận hoặc gửi thành công, có thể phát `Notification Sent` theo contract. Nếu một bước thất bại, trạng thái phải diễn đạt rõ bước nào đã xảy ra. Không thay các mốc đó bằng `setLoading(false)` và `showToast(true)`.

Nếu hai thao tác thực sự **độc lập** (ví dụ một lần click chọn hai báo cáo để tải về, không có phụ thuộc giữa chúng), hai command/action cũng có thể hợp lệ. Điều quan trọng là phân tích **semantics và cách xử lý lỗi riêng**, không chỉ đếm click.

### 8.4. Các bounded contexts có thể cùng phản ứng với một event

Một event `Order Placed` có thể được nhiều phần của ứng dụng quan sát để:

- Cập nhật entity order.
- Vô hiệu hóa phần giỏ đã dùng.
- Khởi động telemetry phù hợp.
- Điều hướng sau khi kết quả thực sự được xác nhận.

Không cần component tự dispatch `updateOrder`, `clearCart`, `markCheckoutSuccess`, `navigateCheckoutDone` theo một trình tự giả định. Một action nghiệp vụ đã xảy ra có thể được nhiều reducer/Effect tiêu thụ.

**Cảnh báo:** nếu các bounded contexts cần **tính nguyên tử của giao dịch trên server**, một action NgRx không thay thế transaction backend. Store chỉ cập nhật trạng thái client; dữ liệu authoritative và quyền truy cập vẫn do backend kiểm soát.

### 8.5. Reducer nhiều feature có thể xử lý một action

Ví dụ application store có `cart` và `orders`. Một action `orderPlaced` đến sau xác nhận backend có thể được xử lý bởi:

~~~ts
const cartReducer = createReducer(
  initialCartState,
  on(orderPlaced, state => ({
    ...state,
    lines: []
  }))
);

const ordersReducer = createReducer(
  initialOrdersState,
  on(orderPlaced, (state, { order }) => ({
    ...state,
    entities: {
      ...state.entities,
      [order.id]: order
    }
  }))
);
~~~

Hai reducers đều phản ứng với cùng **một sự kiện có nghĩa**. Điều này khác với việc component dispatch hai setter actions vì không muốn viết reducer đúng.

### 8.6. Không dùng “batch action” giả để che việc thiếu thiết kế

~~~ts
// Anti-pattern: một action chỉ là hộp chứa chuỗi setter.
dispatchManyInternalSteps({
  actions: [
    clearError(),
    startLoading(),
    disableButton(),
    setSelectedId({ id })
  ]
});
~~~

Chuyển bốn action vào một mảng không tạo ra domain model tốt hơn. Hãy tìm **sự kiện gốc** (ví dụ `Details Opened`) và cho reducer xử lý hệ quả cần nhất quán. Một API thực sự cần batch/transaction là vấn đề khác, phải có hợp đồng và đặc tính atomicity rõ.

## 9. Tránh action choreography trong Effects

**Action choreography** là khi Effect A phát action B, Effect B phát C, Effect C phát D... để thực hiện những cập nhật nội bộ vốn có thể nằm trong một reducer hoặc một pipeline HTTP.

### 9.1. Một flow cồng kềnh

~~~ts
// Minh họa anti-pattern, không phải implementation đề xuất.
saveClicked$ = createEffect(() =>
  this.actions$.pipe(
    ofType(profileSaveRequested),
    map(() => profileClearError())
  )
);

clearError$ = createEffect(() =>
  this.actions$.pipe(
    ofType(profileClearError),
    map(() => profileSetLoading({ loading: true }))
  )
);

setLoading$ = createEffect(() =>
  this.actions$.pipe(
    ofType(profileSetLoading),
    map(() => profileStartHttp())
  )
);
~~~

Tại sao nguy hiểm?

- Mục đích thật nằm ở `profileSaveRequested` nhưng HTTP chỉ bắt đầu sau nhiều action kỹ thuật.
- Mỗi Effect tạo cơ hội thêm event chen vào, lỗi, guard không đồng nhất hoặc vòng lặp.
- Nếu `profileSetLoading` được dispatch từ nguồn khác, HTTP có thể chạy ngoài ý định.
- Test phải dựng một chuỗi phức tạp chỉ để chứng minh “user click thì PUT được gửi”.

Thiết kế lại: Reducer nhận `profileSaveRequested` để chuyển state sang saving; **cùng action ấy** kích hoạt Effect gọi HTTP. Effect trả action kết quả.

### 9.2. Không dùng Effect cho phép biến đổi thuần

~~~ts
// Không cần Effect để cập nhật flag.
readonly setLoading$ = createEffect(() =>
  this.actions$.pipe(
    ofType(profileSaveRequested),
    map(() => loadingChanged({ loading: true }))
  )
);
~~~

Nếu `loading` chỉ là phase khi request được chấp nhận, reducer nên xử lý trực tiếp action đó. Nếu loading là trạng thái từ **một worker độc lập** báo tiến độ, event `Worker Job Started` lại có ngữ nghĩa riêng và hợp lý để phát action.

### 9.3. Side effect thật vẫn thuộc Effect

Những tác vụ sau có thể thuộc Effect/service I/O:

- Gửi HTTP theo action request.
- Đọc route state và gọi API theo query đã thay đổi.
- Lắng nghe WebSocket và chuyển dữ liệu validated thành domain event.
- Gọi router/navigation sau một kết quả đã xác nhận, nếu phù hợp kiến trúc.
- Gửi telemetry khi một event có ý nghĩa xảy ra theo chính sách bảo mật.

Effect không nên sửa trực tiếp object state hoặc truyền lệnh setter nội bộ theo chuỗi chỉ để giả lập một reducer.

### 9.4. Toast và navigation: nên đặt ở đâu?

Nếu toast chỉ là phản hồi presentation khi `profileSaveSucceeded` xảy ra, có thể:

1. Render trạng thái success từ ViewModel.
2. Hoặc có một Effect **không dispatch** để gọi notification service một lần theo sự kiện kết quả.

~~~ts
readonly notifyOnSave$ = createEffect(
  () => this.actions$.pipe(
    ofType(profileSaveSucceeded),
    tap(() => this.notifications.success('Đã lưu hồ sơ.'))
  ),
  { dispatch: false }
);
~~~

Đoạn này giả định `notifications` được inject trong Effect. Không nên phát `showToastRequested` chỉ để một Effect khác nhận rồi gọi notification service, trừ khi thông báo là một workflow có queue, deduplication, audit hoặc actor độc lập xứng đáng có event riêng.

Nếu người dùng điều hướng theo nút `Save and Close`, cần lưu ý **không điều hướng trước khi server xác nhận** và phân biệt operation của đúng màn hình; không để một success cũ đóng form mới.

### 9.5. Không sinh vòng dispatch khi nhiều Effect nghe cùng action

~~~text
Action A → Effect 1 dispatch B
Action B → Effect 2 dispatch A
Action A → ...
~~~

Vòng này có thể gây xử lý vô hạn hoặc spam request. Định nghĩa **action đầu vào và action kết quả**, kiểm tra graph các Effects, tránh dùng chung action name để vừa biểu thị request vừa biểu thị completion.

## 10. Concurrency quyết định điều gì là một operation, không phải số action

Khi có HTTP, nhiều thao tác đến gần nhau cần chính sách thời gian đúng domain:

| Operator | Ngữ nghĩa chung | Trường hợp minh họa |
| --- | --- | --- |
| `switchMap` | Chỉ giữ kết quả từ inner mới nhất, unsubscribe inner cũ | GET tìm kiếm theo từ khóa |
| `concatMap` | Xếp hàng inner theo thứ tự | Các thay đổi cần ghi tuần tự |
| `mergeMap` | Chạy inner song song; có thể giới hạn concurrency | Tải nhiều tài nguyên độc lập |
| `exhaustMap` | Bỏ command mới khi inner đang hoạt động | Chặn double-submit trong một editor |

### 10.1. Một action request không bảo đảm chỉ một HTTP

Giả sử component dispatch `saveRequested` hai lần. Reducer và Effect cần policy:

- Guard UI tránh click lặp.
- Reducer chỉ nhận command hợp lệ với phase hiện hành.
- Effect không gửi HTTP cho command chưa được chấp nhận.
- Backend giữ invariant/idempotency của thao tác ghi.

Chỉ “dispatch một action trong method” không có nghĩa hành động không thể bị gọi hai lần từ keyboard, component khác hay do reconnect.

### 10.2. Dùng `exhaustMap` toàn cục sai phạm vi có thể mất command

Giả sử một Effect theo dõi:

~~~text
saveRequested(profile=A)
saveRequested(profile=B) ngay sau đó
~~~

Nếu A đang chạy mà Effect dùng một `exhaustMap` cho **toàn stream**, action B có thể bị bỏ dù B độc lập. Bản thiết kế ở mục 5 **cố ý giới hạn một editor/một operation**.

Nếu nhiều entity được phép lưu song song nhưng cùng entity không được trùng, cần:

- State per entity/operation ID.
- Concurrency theo key/profile ID, có cleanup khi hết nhóm.
- Guard reducer hoặc action acceptance theo đúng key.
- Test A và B song song, nhưng A/A bị chặn hoặc xếp hàng theo yêu cầu.

`groupBy` + operator trong từng nhóm là một lựa chọn RxJS, nhưng với stream lâu sống có nhiều key cần policy giải phóng nhóm; không tạo vô hạn Subject cho mọi entity từng xuất hiện.

### 10.3. Hủy subscription client không rollback server write

`switchMap` có thể unsubscribe một HTTP PUT đang chạy, nhưng server vẫn có thể đã commit. Không gọi action `Save Cancelled` rồi coi request đã được server rollback khi chỉ có bằng chứng client ngừng nghe.

Với thao tác ghi có rủi ro trùng, dùng logical operation ID, version/If-Match và idempotency theo hợp đồng backend. Nếu mất kết nối sau khi gửi, có thể cần state `unconfirmed` và API kiểm tra operation status trước khi gửi thêm.

### 10.4. Correlation ID quan trọng hơn chuỗi action setter

Một trace ngắn nhưng có ID sẽ hữu ích:

~~~text
Save Requested   op-17 / profile-42
Save Succeeded   op-17 / profile-42 / revision=12
Save Requested   op-18 / profile-42
Save Unconfirmed op-18 / profile-42
~~~

Trong khi chuỗi dài `Set Loading, Clear Error, Set Revision...` không có ID làm người điều tra khó nhận biết kết quả nào thuộc lần lưu nào. Nên phân biệt event log/correlation metadata với payload riêng tư: **không log toàn bộ draft chứa PII**.

## 11. Giữ boundaries: Signal, RxJS service và NgRx không phải ba nơi cùng lưu một state

Một ứng dụng Angular có thể kết hợp nhiều công cụ:

| Trạng thái / luồng | Owner có thể phù hợp |
| --- | --- |
| Tab của một modal | Component `signal` |
| Giá trị người dùng đang gõ trong form | `FormGroup` trong component |
| Bộ lọc hiển thị chỉ thuộc một page | Local Signal hoặc route/query param |
| HTTP search với debounce/cancel | Feature RxJS service/facade |
| Entity nhiều route cùng đọc và cập nhật | NgRx Store hoặc feature store |
| Kết quả ghi cần audit/revision | Operation owner/Store, có correlation ID |
| Tổng tiền/số lượng từ danh sách hiện hành | Selector/`computed` |

### 11.1. Không đưa mọi click lên global Store chỉ vì đã cài NgRx

Một local panel có thể tự quản lý `isOpen` và `activeTab` bằng Signals. Nếu team dispatch `togglePanelRequested`, `panelToggled`, `setPanelOpen` chỉ vì cần một biến trong template, đó là **tăng coupling không có lợi ích**.

Tuy nhiên, nếu trạng thái panel phải được chia sẻ giữa hai route, lưu URL/bookmark hoặc audit, owner có thể cần khác. Quyết định phải dựa trên **phạm vi và nguồn sự thật**, không theo sở thích tool.

### 11.2. Không “mirror” một state vào cả Signal lẫn NgRx rồi đồng bộ bằng actions

~~~ts
// Anti-pattern: hai writable owners cho cùng một selection.
this.selectedId.set(id);
this.store.dispatch(selectedIdChanged({ id }));
~~~

Nếu Signal bị reset khi component đóng nhưng Store vẫn giữ ID cũ, hai màn hình có thể nhận state khác nhau. Chọn một owner và để phía còn lại **đọc dẫn xuất**:

~~~ts
// Store là owner:
readonly selectedId = this.store.selectSignal(selectSelectedId);
~~~

Hoặc khi selection thực sự cục bộ, chỉ dùng một Signal, không dispatch vào Store.

### 11.3. Một event có thể tái sử dụng qua selectors và Effects

Khi `cartItemAdded` được reducer xử lý, components đọc các selectors sẽ thấy quantity/count/subtotal mới. Nếu analytics cần ghi “add to cart requested” hoặc “added” theo semantics, một Effect có thể lắng nghe action phù hợp với `dispatch:false`. Không cần một action khác chỉ để thông báo các component rằng count đã đổi.

### 11.4. Ranh giới facade giảm coupling với Store

Nếu team dự kiến có thể đổi local service sang NgRx hoặc NgRx SignalStore, facade có thể công bố:

~~~ts
interface CartVm {
  itemCount: number;
  subtotalCents: number;
  empty: boolean;
}

interface CartCommands {
  add(product: CartProduct): void;
  setQuantity(productId: string, quantity: number): void;
}
~~~

Component gọi `add` và đọc ViewModel, không biết implementation đang dispatch một action hay cập nhật Signal nội bộ. Không nhất thiết tạo facade interface cho mọi toggle nhỏ; dùng nó khi **nhiều consumers hoặc migration** khiến abstraction mang lại lợi ích.

## 12. Unit test: một action tạo một transition nhất quán

Để chứng minh một thao tác không cần loạt action setter, hãy test **state sau action có nghĩa** và **giá trị từ selector**. Không cần render HTML hay khởi tạo Effect nếu bài toán chỉ là đồng bộ trong reducer.

### 12.1. Thêm một sản phẩm bằng một action

~~~ts
describe('cartReducer', () => {
  const book: CartProduct = {
    id: 'P1',
    name: 'Sách Reactive Programming',
    unitPriceCents: 12500
  };

  it('một cartItemAdded tạo line và selectors tự tính số lượng', () => {
    const state = cartReducer(
      initialCartState,
      cartItemAdded({ product: book })
    );

    expect(state.lines).toEqual([{
      productId: 'P1',
      name: 'Sách Reactive Programming',
      unitPriceCents: 12500,
      quantity: 1
    }]);
    expect(selectCartItemCount.projector(state.lines)).toBe(1);
    expect(selectCartSubtotalCents.projector(state.lines))
      .toBe(12500);
    expect(selectCartIsEmpty.projector(state.lines)).toBeFalse();
  });

  it('thêm lần hai chỉ tăng quantity của cùng sản phẩm', () => {
    const once = cartReducer(
      initialCartState,
      cartItemAdded({ product: book })
    );
    const twice = cartReducer(
      once,
      cartItemAdded({ product: book })
    );

    expect(twice.lines.length).toBe(1);
    expect(twice.lines[0].quantity).toBe(2);
    expect(selectCartItemCount.projector(twice.lines)).toBe(2);
    expect(selectCartSubtotalCents.projector(twice.lines))
      .toBe(25000);
    expect(initialCartState.lines).toEqual([]);
  });
});
~~~

Test chứng minh cả count/subtotal/isEmpty được **dẫn xuất từ một lần giảm state**. Nó không assert sự tồn tại của `countChanged`, vì action đó không có lý do tồn tại trong mô hình này.

### 12.2. Action không hợp lệ giữ nguyên state

~~~ts
it('bỏ qua quantity không hợp lệ mà không phát sinh state mới', () => {
  const state: CartState = {
    lines: [{
      productId: 'P1',
      name: 'Sách',
      unitPriceCents: 12500,
      quantity: 2
    }]
  };

  const result = cartReducer(
    state,
    cartQuantityChanged({ productId: 'P1', quantity: 0 })
  );

  expect(result).toBe(state);
  expect(result.lines[0].quantity).toBe(2);
});
~~~

Trong Redux/NgRx, reducer trả lại đúng reference khi không có thay đổi giúp selectors tránh tính lại không cần thiết. Cũng quan trọng hơn, nó bảo vệ invariant “quantity ít nhất là 1” mà không yêu cầu component dispatch một action `undoInvalidQuantity` sau đó.

### 12.3. Một Save Requested phải thay phase trong một bước

~~~ts
describe('profileReducer', () => {
  const draft: ProfileDraft = {
    displayName: 'An Bình',
    email: 'an@example.test'
  };

  it('Requested thay error cũ bằng saving trong một transition', () => {
    const before: ProfileFeatureState = {
      save: {
        kind: 'rejected',
        operationId: 'op-older',
        message: 'Lỗi validation.'
      }
    };

    const next = profileReducer(
      before,
      profileSaveRequested({
        profileId: 'profile-101',
        operationId: 'op-1',
        draft
      })
    );

    expect(next.save).toEqual({
      kind: 'saving',
      profileId: 'profile-101',
      operationId: 'op-1',
      submitted: draft
    });
    expect(before.save.kind).toBe('rejected');
  });

  it('không nhận operation mới khi operation cũ còn saving', () => {
    const saving: ProfileFeatureState = {
      save: {
        kind: 'saving',
        operationId: 'op-1',
        profileId: 'profile-101',
        submitted: draft
      }
    };

    const next = profileReducer(
      saving,
      profileSaveRequested({
        profileId: 'profile-101',
        operationId: 'op-2',
        draft: { ...draft, displayName: 'An Bình Mới' }
      })
    );

    expect(next).toBe(saving);
    expect(next.save.kind).toBe('saving');
  });
});
~~~

Không cần assert reducer gọi `clearError` hay `setSaving`: reducer là một pure function nhận một action và trả state. Kết quả saving tự nó không có message lỗi.

### 12.4. Response cũ không được ghi đè operation đang xử lý

~~~ts
it('bỏ qua Save Succeeded của operation cũ', () => {
  const saving: ProfileFeatureState = {
    save: {
      kind: 'saving',
      profileId: 'profile-101',
      operationId: 'op-2',
      submitted: {
        displayName: 'Bản mới',
        email: 'an@example.test'
      }
    }
  };

  const stale = profileReducer(
    saving,
    profileSaveSucceeded({
      profileId: 'profile-101',
      operationId: 'op-1',
      revision: 8
    })
  );

  expect(stale).toBe(saving);

  const current = profileReducer(
    saving,
    profileSaveSucceeded({
      profileId: 'profile-101',
      operationId: 'op-2',
      revision: 9
    })
  );

  expect(current.save.kind).toBe('saved');
  if (current.save.kind === 'saved') {
    expect(current.save.revision).toBe(9);
    expect(current.save.submitted.displayName).toBe('Bản mới');
  }
});
~~~

Đây là **bảo vệ consistency**, không chỉ là tối ưu ít action. Nếu một action success không mang operation ID, reducer không có đủ dữ liệu để phân biệt kết quả đúng với kết quả đến muộn.

### 12.5. Test nút click chỉ dispatch một action

Khi component có handler `addToCart(product)`, có thể spy vào Store:

~~~ts
it('một click phát Cart Item Added với payload đúng', () => {
  const dispatch = spyOn(store, 'dispatch');

  component.addToCart({
    id: 'P1',
    name: 'Sách',
    unitPriceCents: 12500
  });

  expect(dispatch).toHaveBeenCalledOnceWith(
    cartItemAdded({
      product: {
        id: 'P1',
        name: 'Sách',
        unitPriceCents: 12500
      }
    })
  );
});
~~~

Đây là **fragment assertion**: để chạy cần khởi tạo component/Store fake hoặc TestBed trước. Test nhằm kiểm tra **giao diện dispatch của handler**, không chứng minh selector hay HTTP. Các tầng ấy có test riêng.

## 13. NgRx integration test: action được chấp nhận mới tạo HTTP

Unit test reducer không chứng minh Effect đã gọi HTTP đúng số lần. Với mẫu `ProfileEffects` ở mục 5, có thể dựng Store + Effect + HTTP test provider để kiểm tra toàn flow.

### 13.1. Một request, một kết quả và trạng thái tự đổi

~~~ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideEffects } from '@ngrx/effects';
import { Store, provideStore } from '@ngrx/store';

it('Save Requested gọi PUT và Success cập nhật Store', () => {
  TestBed.configureTestingModule({
    providers: [
      provideStore({ profile: profileReducer }),
      provideEffects(ProfileEffects),
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const store = TestBed.inject(Store);
  const httpMock = TestBed.inject(HttpTestingController);
  const save = store.selectSignal(selectProfileSave);

  store.dispatch(profileSaveRequested({
    profileId: 'profile-101',
    operationId: 'op-10',
    draft: {
      displayName: 'An Bình',
      email: 'an@example.test'
    }
  }));

  expect(save().kind).toBe('saving');

  const request = httpMock.expectOne(
    '/api/profiles/profile-101'
  );
  expect(request.request.method).toBe('PUT');
  expect(request.request.headers.get('Idempotency-Key'))
    .toBe('op-10');
  expect(request.request.body).toEqual({
    displayName: 'An Bình',
    email: 'an@example.test'
  });

  request.flush({ revision: 9 });
  const finalSave = save();
  expect(finalSave.kind).toBe('saved');
  if (finalSave.kind === 'saved') {
    expect(finalSave.revision).toBe(9);
  }

  httpMock.verify();
});
~~~

Test không dispatch `setLoading(false)` hay `updateRevision`. Store reducer nhận action kết quả từ Effect, selectors phản ánh state mới.

### 13.2. Hai requests khác operation trong lúc đang lưu

~~~ts
it('request B không tạo PUT khi A đang chạy', () => {
  TestBed.configureTestingModule({
    providers: [
      provideStore({ profile: profileReducer }),
      provideEffects(ProfileEffects),
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const store = TestBed.inject(Store);
  const httpMock = TestBed.inject(HttpTestingController);
  const save = store.selectSignal(selectProfileSave);

  const draftA: ProfileDraft = {
    displayName: 'A',
    email: 'an@example.test'
  };
  const draftB: ProfileDraft = {
    displayName: 'B',
    email: 'an@example.test'
  };

  store.dispatch(profileSaveRequested({
    profileId: 'profile-101',
    operationId: 'op-A',
    draft: draftA
  }));
  const first = httpMock.expectOne('/api/profiles/profile-101');

  store.dispatch(profileSaveRequested({
    profileId: 'profile-101',
    operationId: 'op-B',
    draft: draftB
  }));

  const duringA = save();
  expect(duringA.kind).toBe('saving');
  if (duringA.kind === 'saving') {
    expect(duringA.operationId).toBe('op-A');
  }
  httpMock.expectNone('/api/profiles/profile-101');

  first.flush({ revision: 1 });
  expect(save().kind).toBe('saved');

  // Sau khi A hoàn tất, người dùng có thể chủ động yêu cầu B lại.
  store.dispatch(profileSaveRequested({
    profileId: 'profile-101',
    operationId: 'op-B2',
    draft: draftB
  }));
  const second = httpMock.expectOne('/api/profiles/profile-101');
  expect(second.request.body).toEqual(draftB);
  second.flush({ revision: 2 });

  httpMock.verify();
});
~~~

Trong ví dụ, request B đầu tiên **bị bỏ có chủ đích** vì policy “một editor chỉ có một save pending”. Điều này chỉ an toàn nếu UI cho phép người dùng submit lại bản sửa sau khi A hoàn tất, hoặc policy sản phẩm xác định rõ việc click B lúc pending không được xếp hàng. Nếu yêu cầu “mọi lần sửa được lưu theo thứ tự”, `concatMap` hoặc workflow queue sẽ phù hợp hơn.

### 13.3. Network error tạo Unconfirmed, không tự gọi PUT lần nữa

~~~ts
it('timeout/error chưa rõ kết quả không được tự retry PUT', () => {
  TestBed.configureTestingModule({
    providers: [
      provideStore({ profile: profileReducer }),
      provideEffects(ProfileEffects),
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const store = TestBed.inject(Store);
  const httpMock = TestBed.inject(HttpTestingController);
  const save = store.selectSignal(selectProfileSave);

  store.dispatch(profileSaveRequested({
    profileId: 'profile-101',
    operationId: 'op-unknown',
    draft: {
      displayName: 'An Bình',
      email: 'an@example.test'
    }
  }));

  const request = httpMock.expectOne('/api/profiles/profile-101');
  request.error(new ProgressEvent('error'));

  expect(save().kind).toBe('unconfirmed');

  store.dispatch(profileSaveRequested({
    profileId: 'profile-101',
    operationId: 'op-new',
    draft: {
      displayName: 'An Bình',
      email: 'an@example.test'
    }
  }));

  // Reducer không nhận op-new; Effect cũng phải từ chối API.
  httpMock.expectNone('/api/profiles/profile-101');
  httpMock.verify();
});
~~~

Test chứng minh **policy phía client**, chưa chứng minh server đã/không commit PUT. Một implementation production cần command/API đối soát để rời state `unconfirmed`, hoặc retry **cùng logical operation** theo hợp đồng idempotency thực tế.

### 13.4. Lưu ý về scope và setup

Các test trên giả định:

- Feature `profile` được đăng ký đúng key để selector `selectProfileFeature` đọc được.
- Mỗi TestBed được teardown giữa các tests.
- `ProfileEffects` chỉ xử lý **một editor** như phạm vi ví dụ.
- Backend hỗ trợ đường dẫn/HTTP schema minh họa.

Nếu app dùng lazy feature providers, phải cấu hình mock environment phản ánh đúng provider scope. Nếu có nhiều profiles cùng lúc, cần thay thiết kế state/effect thành per-entity trước khi sao chép test double-submit.

## 14. Marble test: một lệnh cần bao nhiêu inner operations?

Với RxJS `TestScheduler`, có thể kiểm tra concurrency **không phụ thuộc NgRx/Angular TestBed**. Ví dụ:

~~~ts
import { exhaustMap, map } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('exhaustMap bỏ command mới khi inner cũ còn hoạt động', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  const accepted: string[] = [];

  scheduler.run(({ hot, cold, expectObservable }) => {
    const commands$ = hot('-a-b-----c----|', {
      a: 'A',
      b: 'B',
      c: 'C'
    });

    const results$ = commands$.pipe(
      exhaustMap(operationId => {
        accepted.push(operationId);
        return cold('---r|').pipe(
          map(() => operationId)
        );
      })
    );

    expectObservable(results$).toBe('----a-------c-|', {
      a: 'A',
      c: 'C'
    });
  });

  expect(accepted).toEqual(['A', 'C']);
});
~~~

Ở bài này B tới khi A còn chạy nên `exhaustMap` không tạo inner B. C tới sau A hoàn tất nên được nhận. Nếu B là công việc khác entity hoặc phải giữ tất cả thao tác, test này giúp phát hiện **đang dùng sai operator/scope**, không phải mặc định mọi command bị bỏ đều có lợi.

### 14.1. Test action có ý nghĩa, không test số lượng action một cách máy móc

Một test chỉ viết:

~~~ts
expect(dispatch).toHaveBeenCalledTimes(1);
~~~

chưa đủ. Có thể component chỉ dispatch một action `setEverything({ ... })` nhưng action ấy chứa hàng chục chi tiết state nội bộ, vi phạm ý định của bài.

Hãy assert:

- **Tên/loại event** nói lên hành vi hợp lệ.
- **Payload** đủ cho transition, snapshot và correlation.
- Reducer giữ bất biến, không cần action setter phụ.
- Effect chỉ tạo side effect khi action được chấp nhận.
- Kết quả bất đồng bộ phát event khác đúng bằng chứng.

## 15. Quy trình refactor một feature đang dispatch quá nhiều action

Không nên chỉ tìm kiếm mọi action tên `Set...` rồi xóa hàng loạt. Trước tiên phải hiểu **nguồn và ý nghĩa** của từng action, side effects đang lắng nghe chúng, và invariant của state cần được giữ.

### 15.1. Bước 1 — Vẽ action trail hiện tại

Ví dụ một trang tìm kiếm sản phẩm:

~~~text
(input): "rxjs"
  → Set Query("rxjs")
  → Clear Results
  → Clear Error
  → Set Loading(true)
  → Start Search Request
  → Set Results([...])
  → Set Loading(false)
  → Set Result Count(3)
~~~

Hãy phân loại:

| Action hiện có | Nó thể hiện gì? | Hướng xử lý |
| --- | --- | --- |
| `Set Query` | User đổi từ khóa | Đổi thành `Query Changed` hoặc local form state |
| `Clear Results` | Hệ quả chính sách khi query đổi | Cùng reducer với Query Changed |
| `Clear Error` | Hệ quả cùng transition | Cùng reducer |
| `Set Loading(true)` | Hệ quả khi GET bắt đầu theo policy | Reducer xử lý Requested/Accepted |
| `Start Search Request` | Command I/O | Effect phản ứng với query/request action |
| `Set Results` | Kết quả API đã có | `Search Succeeded` có query/request ID |
| `Set Loading(false)` | Hệ quả success/failure | Reducer xử lý result action |
| `Set Result Count` | Dữ liệu dẫn xuất | Selector |

Nếu search được kích hoạt ngay khi query đổi và không cần một bước acceptance độc lập:

~~~text
Query Changed("rxjs")   → reducer query/loading + effect GET
Search Succeeded(...)   → reducer results/success
~~~

Nếu có debounce, “query thay đổi” và “request đã bắt đầu” có thể khác thời điểm; có thể giữ query ở FormControl/local state, chỉ dispatch `Search Requested` sau debounce. Không bắt buộc global Store ghi mọi phím gõ.

### 15.2. Bước 2 — Viết invariant trước khi xóa actions

~~~ts
type SearchState =
  | { kind: 'idle'; query: '' }
  | { kind: 'loading'; query: string; requestId: string }
  | {
      kind: 'success';
      query: string;
      requestId: string;
      items: readonly CartProduct[];
    }
  | {
      kind: 'error';
      query: string;
      requestId: string;
      message: string;
    };
~~~

Một nguồn sự thật cho phase tránh `loading=true` nhưng `errorText='...'` từ request cũ; query/request ID giúp một response cũ không ghi đè query mới. State phải được tạo **bằng một transition thuần**, không qua nhiều action setter với trạng thái trung gian.

### 15.3. Bước 3 — Tách derived state khỏi state cần lưu

Số kết quả, cờ empty, nhãn loading, `canRetry`, `canSave` thường là dữ liệu dẫn xuất từ state nguồn và các policy khác. Đưa vào selectors/`computed` trước khi xóa action tính lại số lượng.

### 15.4. Bước 4 — Chuyển I/O vào đúng Effect hoặc command service

Từ action request được chấp nhận, một Effect gọi API và phát result action có correlation. Đặt `catchError` trong inner để một lỗi không giết toàn bộ stream nhận commands. Lựa chọn `switchMap/concatMap/mergeMap/exhaustMap` theo nghiệp vụ, không vì cố giảm action.

### 15.5. Bước 5 — Giữ hành vi bằng characterization tests

Trước khi refactor, test:

- Người dùng nhập query A rồi B: kết quả cuối phải thuộc B.
- API trả []: đây là success rỗng, không phải error.
- API A lỗi: vẫn có thể tìm lại query B.
- Query B làm query A không còn hợp lệ: result A không được ghi đè B.
- Chuyển route/component destroy: subscription/owner cleanup đúng.
- Số request và action result tương ứng đúng contract.

Sau refactor, chạy lại các test đó; thêm unit tests reducer và selectors. **Giảm số action** mà làm mất retry hoặc cache policy đúng không phải cải thiện.

### 15.6. Bước 6 — Di chuyển consumer từng phần, tránh hai owners

Trong migration, không vừa dispatch action mới vừa tiếp tục dispatch các setter cũ **cho cùng một nguồn sự thật**, nếu hai đường có thể thay đổi state độc lập. Tạo facade hoặc ranh giới chuyển đổi tạm **một chiều**, xác định điểm tắt luồng cũ và xóa subscribers lỗi thời sau khi có test.

### 15.7. Bước 7 — Đánh giá kết quả bằng chi phí hiểu hệ thống

So sánh trước/sau:

- Một reviewer mất bao lâu để hiểu đường `click → state → HTTP → result`?
- Có còn state trung gian không hợp lệ không?
- Có thể lần trace theo operation ID không?
- Một thay đổi business rule cần sửa bao nhiêu nơi?
- Unit test có kiểm chứng invariant mà không cần dựng cả app không?
- Có tăng nguy cơ mất PII vào action log/DevTools không?

Không đặt mục tiêu “giảm 60% action” mà không đo lợi ích. Một workflow thanh toán có thể **tăng** số action domain đúng nghĩa sau refactor vì trước đó các kết quả quan trọng bị giấu sau các setter chung.

## 16. Những anti-pattern và ngoại lệ cần phân biệt

| Dấu hiệu | Vì sao có vấn đề | Thiết kế thay thế |
| --- | --- | --- |
| Một click dispatch `Clear Error` + `Set Loading` + `Save Requested` | Các bước là hệ quả của cùng intent | Một Requested action, reducer cập nhật phase |
| Component dispatch success ngay khi click | Chưa có bằng chứng backend | Effect/API phát Succeeded khi xác nhận |
| Reducer chỉ đổi một field và đòi action khác đổi field liên quan | Trạng thái trung gian mâu thuẫn | Một transition bất biến, atomic ở mức reducer |
| Action `Recalculate Total` mỗi khi lines đổi | Bản sao dữ liệu dẫn xuất dễ lệch | Selector/`computed` |
| Action `Set Button Disabled` từ Effect | Store gắn vào chi tiết DOM | Dẫn xuất `canSave` từ state |
| Action `Set Error Null` được dispatch từ nhiều component | Policy lỗi phân tán | Reducer trên event có ý nghĩa |
| Effect A dispatch B rồi C chỉ để bắt đầu HTTP | Action choreography, nhiều cơ hội race | Effect nghe trực tiếp event yêu cầu phù hợp |
| Effect dispatch action khác chỉ để tạo toast | Tạo action trung gian không thêm thông tin | ViewModel hoặc Effect `dispatch:false` |
| Trùng `selectedId` ở local Signal và Store | Hai nguồn sự thật | Chọn một owner, phía kia chỉ đọc |
| Dispatch mọi keypress lên global Store khi chỉ local | Coupling và log quá mức | Reactive Form/Signal local |
| `saveRequested` không mang snapshot | Effect có thể lấy dữ liệu mutable muộn | Payload immutable tại thời điểm command |
| Success action không mang operation/entity ID | Kết quả cũ có thể chiếm state mới | Correlation ID/revision và reducer guard |
| `exhaustMap` toàn cục cho nhiều entities | Bỏ nhầm command hợp lệ | Concurrency theo scope/key |
| `switchMap` cho POST chỉ vì muốn hủy thao tác cũ | Client cancel không rollback server | Idempotency/version/operation policy |
| Reducer có HTTP/notification/navigation | Không còn pure, khó replay/test | Effect/service side effect |
| Selector mutate state hoặc dispatch action | Derived computation gây side effect | Pure selector |
| Một action “Set Everything” với hàng chục fields UI | Ít action nhưng vẫn mất domain semantics | Action theo intent/event, reducer own transition |
| Một action “Batch Setters” bọc chuỗi setter | Không sửa vấn đề chính | Tìm root event và invariant |
| Chuyển mọi thao tác thành action toàn app | Store phình to, lifecycle sai | Local Signals/feature state khi đủ |
| Xóa hết actions Requested/Result để tối giản | Mất ý nghĩa async lifecycle | Giữ events có bằng chứng độc lập |
| Ghép nhiều mốc domain thành một success giả | Che partial failure | Nhiều result events thật |
| Không phân loại timeout của thao tác ghi | Retry có thể double commit | Unconfirmed + đối soát |
| Action log chứa toàn bộ form draft nhạy cảm | Rò dữ liệu, retention dài | Chỉ payload cần thiết và redaction/devtools controls |
| Test chỉ spy `dispatch()` một lần | Không test state, HTTP, duplicate | Pure reducer + Effect/HTTP integration |

### 16.1. Những tình huống action setter vẫn có thể hợp lý

Một API settings editor có thể cần command `Preference Value Set` khi **chính thao tác đặt giá trị** là nghiệp vụ. Một data-table state có thể cho phép `Sort Changed` với payload cụ thể. Không được cấm mọi action tên `Set`; hãy hỏi:

- Setter ấy có **ngữ nghĩa riêng** đối với consumer khác không?
- Nó có được gọi độc lập, không luôn theo sau một event khác không?
- Nó có tạo ra invariant hợp lệ hay chỉ làm một bước trung gian?
- Cần audit/replay nguyên nhân hay chỉ cần trạng thái hiển thị?

Một action có tên không lý tưởng nhưng thực sự biểu diễn hành động có nghĩa **ít nguy hiểm hơn** một action đẹp tên nhưng làm sai domain.

### 16.2. Phân biệt UI command và domain event trong audit

Nếu audit yêu cầu biết “ai đã yêu cầu thay đổi” và “backend có chấp nhận không”, cả `Requested` và `Succeeded/Rejected` đều có giá trị. Việc loại bỏ các action này để ép “một click một action” làm giảm khả năng truy vết và có thể dẫn đến UI báo sai sự thật.

### 16.3. Không cho action count quyết định hiệu năng

Dispatch nhiều action setter có thể tạo thêm các lần phát state/selector, nhưng không mặc định đó là bottleneck chính. HTTP trùng, tính toán selector tốn CPU, mutation sai và dữ liệu stale thường nghiêm trọng hơn. Hãy đo/tìm vấn đề cụ thể, sau đó tối ưu; **thiết kế event có nghĩa** là mục tiêu trước tiên.

## 17. Bài tập thực hành

Các bài dưới đây **độc lập với nhau**. Không mang dữ liệu hay trạng thái của bài trước sang bài sau. Mỗi bài cho đủ giả định để tự giải, sau đó đối chiếu đáp án ở mục 18.

### 17.1. Bài A — Một click đang dispatch sáu action

Một component quản lý hồ sơ có handler:

~~~ts
requestSave(): void {
  this.store.dispatch(profileErrorCleared());
  this.store.dispatch(profileLoadingChanged({ loading: true }));
  this.store.dispatch(saveButtonDisabled({ disabled: true }));
  this.store.dispatch(profileDraftCopied({
    draft: this.form.getRawValue()
  }));
  this.store.dispatch(profileSaveRequested());
  this.store.dispatch(profileSpinnerShown());
}
~~~

Giả định: chỉ có **một form** và một API PUT. Reducer có thể nhận payload snapshot của form, Effect sở hữu HTTP. Nút có thể disabled theo `save.kind`; error cũ không cần lưu khi chuyển saving.

**Yêu cầu:**

1. Chỉ ra những action đang diễn tả bước kỹ thuật thay vì event độc lập.
2. Viết handler mới với một `Save Requested` có đủ payload.
3. Cho biết reducer làm gì **ngay** sau action ấy.
4. Cho biết Effect làm gì và action nào phát ra khi HTTP success hoặc validation bị server từ chối.
5. Nêu ít nhất hai invariant được cải thiện so với phiên bản cũ.

### 17.2. Bài B — Một giỏ hàng, nhiều giá trị dẫn xuất

Giỏ hàng ban đầu rỗng, có hai sản phẩm:

~~~ts
const P1: CartProduct = {
  id: 'P1', name: 'Sách Angular', unitPriceCents: 12500
};
const P2: CartProduct = {
  id: 'P2', name: 'Sách RxJS', unitPriceCents: 7500
};
~~~

Các action theo thứ tự:

1. `cartItemAdded({product:P1})`.
2. `cartItemAdded({product:P2})`.
3. `cartItemAdded({product:P1})`.
4. `cartQuantityChanged({productId:'P2',quantity:3})`.

**Yêu cầu:**

- Tính `lines`, itemCount, subtotalCents và isEmpty sau bước 3, sau bước 4.
- Có cần dispatch `cartCountChanged`, `subtotalRecalculated` sau mỗi action không?
- Phân biệt itemCount với số dòng trong mảng.
- Nếu quantity=0 được gửi vào reducer ví dụ, state nên ra sao?
- Vì sao không nên gửi giá client tính làm số tiền thanh toán authoritative lên backend?

### 17.3. Bài C — State trung gian không hợp lệ

State ban đầu:

~~~ts
const before = {
  status: 'error',
  error: 'Hết phiên',
  loading: false
};
~~~

Component dispatch `clearError()` rồi `setLoading(true)` rồi `saveRequested()`. Giả định UI render và các Effects có thể quan sát state sau mỗi dispatch; invariant của feature là khi `status='error'` thì phải có thông báo lỗi khác null.

**Yêu cầu:**

1. Mô tả state sau `clearError()` nếu chỉ field error được sửa.
2. Invariant bị vi phạm như thế nào?
3. Đề xuất một union state tốt hơn.
4. Thiết kế một action và một reducer transition thay cho chuỗi setters.
5. Viết một unit test quan trọng.

### 17.4. Bài D — Request A/B/C và kết quả đến muộn

Giả sử reducer/Effect của mục 5 chỉ cho **một editor** lưu tại một thời điểm. Chúng dùng `operationId` và không tự retry khi kết quả chưa xác định.

| Thời điểm | Sự kiện |
| --- | --- |
| 0 ms | `saveRequested(op-A, draft='A')` được chấp nhận; HTTP A bắt đầu |
| 20 ms | `saveRequested(op-B, draft='B')` trong khi A đang chạy |
| 100 ms | HTTP A trả success revision 7 |
| 120 ms | `saveRequested(op-C, draft='C')` |
| 150 ms | Một event `saveSucceeded(op-A, revision 7)` đến muộn/lặp |
| 200 ms | HTTP C trả success revision 8 |

**Yêu cầu:** mỗi mốc state `save.kind`/`operationId` là gì? Bao nhiêu PUT thật sự bắt đầu? Vì sao event op-A tại 150 ms không được phép đánh dấu đã lưu? Cần làm gì nếu user muốn lưu cả draft B mà click ở 20 ms đã bị bỏ?

### 17.5. Bài E — Khi nào nhiều action là đúng?

Một checkout có các mốc: user nhấn Thanh toán, Payment API xác nhận ủy quyền, Inventory API xác nhận giữ hàng, Order API xác nhận đơn, Shipper API cập nhật vận chuyển. Đồng thời template cần hiện `isBusy`, `canCancel`, số sản phẩm và tổng tiền.

**Yêu cầu:**

1. Những mốc nào cần action/event độc lập vì có nguồn chứng cứ riêng?
2. Những field nào chỉ nên dẫn xuất từ state?
3. Vì sao không dispatch `paymentSucceeded` ngay khi click?
4. Một action `Order Confirmed` có thể được nhiều reducers tiêu thụ không?
5. Nếu backend thanh toán thất bại sau khi đã giữ tồn kho, event/state nào cần diễn đạt rõ để đối soát?

### 17.6. Bài F — Modal cục bộ hay NgRx?

Hai tính năng:

- **F1:** Modal có hai tab, chỉ modal ấy đọc và ghi active tab; đóng modal thì bỏ state.
- **F2:** Bộ lọc sản phẩm được chia sẻ ở ba route, cần đồng bộ URL, kết quả API và cho phép bookmark.

**Yêu cầu:** chọn owner cho mỗi trường hợp và nêu action nào thực sự cần. Có nên phát `tabChangedRequested`, `tabChangedSucceeded` và `updateTabLabel` trong F1 không? Với F2, URL hay Store có thể làm nguồn sự thật ở những phương án nào?

### 17.7. Bài G — `exhaustMap` và nhiều entity

Một Effect lắng nghe `saveRequested({profileId})` từ toàn bộ trang quản trị. Khi save A còn pending, save B đến. Hai profile khác nhau được phép lưu song song, nhưng click trùng **cùng profile** phải được ngăn.

**Yêu cầu:**

1. Một `exhaustMap` toàn cục sẽ xử lý A/B như thế nào?
2. Vì sao điều này không đúng yêu cầu?
3. Đề xuất scope trạng thái và concurrency thích hợp.
4. Nêu ba test cần có cho A/A, A/B và response cũ của A.
5. Có thể chỉ dispatch ít action hơn để sửa vấn đề này không?

### 17.8. Bài H — Action name, nguồn chứng cứ và audit

Chọn tên action cho năm sự kiện:

1. Người dùng click nút Lưu nhưng chưa có HTTP response.
2. API xác nhận revision 12 đã ghi.
3. HTTP PUT timeout sau khi request đã được gửi; không rõ server commit chưa.
4. Người dùng đổi filter `'all'` thành `'available'`.
5. Selector tính ra số mặt hàng mới từ array đã cập nhật.

**Yêu cầu:** đặt tên, source và payload tối thiểu; mục nào **không cần action**? Nếu payload draft chứa dữ liệu nhạy cảm, cần biện pháp nào cho DevTools/telemetry?

### 17.9. Bài I — Kiểm thử refactor NgRx

Một feature cũ dispatch `Save Requested`, `Set Loading`, `Clear Error`, `Set Revision` và `Show Success Toast`. Sau refactor, handler chỉ dispatch Requested, reducer quản lý SaveState union, Effect phát result action, selector tạo nhãn UI.

**Yêu cầu:** thiết kế test phù hợp ở năm tầng:

- Handler component.
- Pure reducer.
- Selector.
- Effect + HTTP integration.
- Backend/API contract.

Mỗi tầng nêu assertion cụ thể, không chỉ nói “test thành công”. Nếu chỉ spy `dispatch()` một lần, còn bỏ sót rủi ro gì?

### 17.10. Bài J — Refactor action trail tìm kiếm

Feature tìm kiếm dùng:

~~~text
Set Query
Clear Results
Clear Error
Set Loading True
Start GET
Set Results
Set Loading False
Set Count
~~~

Người dùng nhập query `A` rồi `B`. API B trả trước A. Yêu cầu nghiệp vụ: **chỉ kết quả B được hiển thị**, user được tìm tiếp sau lỗi, count phải phản ánh đúng danh sách mới nhất.

**Yêu cầu:**

1. Đề xuất một action request/query và các action kết quả thực sự cần.
2. Reducer làm gì ở request/success/error?
3. Count nên lưu riêng hay tính bằng selector?
4. Nên dùng toán tử RxJS nào cho GET tìm kiếm và vì sao?
5. Cần correlation ID hoặc query guard như thế nào?
6. Viết một trace ngắn thể hiện event A đến muộn nhưng không ghi đè B.

## 18. Gợi ý đáp án và tự đối chiếu

### 18.1. Bài A — Gộp action theo intent

Các action `profileErrorCleared`, `profileLoadingChanged`, `saveButtonDisabled`, `profileDraftCopied` và `profileSpinnerShown` chỉ mô tả hệ quả kỹ thuật của yêu cầu lưu. Chúng không có một event nghiệp vụ mới độc lập trong dữ kiện bài.

Handler phù hợp:

~~~ts
requestSave(): void {
  this.store.dispatch(profileSaveRequested({
    profileId: this.profileId,
    operationId: this.newOperationId(),
    draft: {
      displayName: this.form.controls.displayName.value,
      email: this.form.controls.email.value
    }
  }));
}
~~~

Đây là fragment handler với `newOperationId()` và FormGroup được component cung cấp. Nó cần guard form valid/permission và policy chống gửi trùng trong implementation thật.

Reducer **một lần** chuyển từ idle/rejected/saved sang `saving` và xóa error cũ thông qua shape union, không có action `clearError` thứ hai. Effect gọi PUT và phát `Save Succeeded` khi server xác nhận, `Save Rejected` khi API chắc chắn từ chối, hoặc `Save Unconfirmed` khi kết quả ghi chưa biết.

Hai invariant được cải thiện: không có `status=error` mà `error=null` giữa các dispatch; không có `isSaving=true` trong khi nút/spinner lại phản ánh cờ riêng không đồng bộ. Cả nút và spinner có thể đọc derived state từ cùng `save.kind`.

### 18.2. Bài B — Giỏ hàng và selectors

Sau bước 3:

| Dữ liệu | Giá trị |
| --- | --- |
| P1 | quantity = 2, unitPriceCents = 12.500 |
| P2 | quantity = 1, unitPriceCents = 7.500 |
| Số dòng `lines.length` | 2 |
| `itemCount` | 3 |
| `subtotalCents` | 32.500 |
| `isEmpty` | false |

Sau bước 4:

| Dữ liệu | Giá trị |
| --- | --- |
| P1 | quantity = 2 |
| P2 | quantity = 3 |
| Số dòng | 2 |
| `itemCount` | 5 |
| `subtotalCents` | 47.500 |
| `isEmpty` | false |

Không cần `cartCountChanged` hoặc `subtotalRecalculated` vì cả hai được tính từ `lines` trong selectors. `itemCount` là **tổng quantity**, không phải số sản phẩm phân biệt theo ID. Quantity=0 bị reducer của ví dụ từ chối và giữ state cũ; nếu nghiệp vụ muốn 0 nghĩa là xóa dòng thì cần **định nghĩa riêng policy** thay vì âm thầm thay thế.

Giá/tổng ở client chỉ hỗ trợ hiển thị. Backend phải xác nhận giá, thuế, giảm giá, tồn kho và số tiền cuối khi thanh toán, không tin payload subtotal do client tự gửi.

### 18.3. Bài C — Một transition tránh state trung gian sai

Sau `clearError()`, nếu reducer chỉ set `error=null`:

~~~ts
{ status: 'error', error: null, loading: false }
~~~

State này vi phạm invariant “status error luôn có message”. Một union tốt hơn:

~~~ts
type SaveUiState =
  | { kind: 'idle' }
  | { kind: 'saving'; operationId: string }
  | { kind: 'saved'; revision: number }
  | { kind: 'error'; message: string };
~~~

Dispatch `saveRequested({operationId,draft})` một lần, reducer trả `{kind:'saving',operationId}`. Không có giai đoạn status error mà message null. Unit test: bắt đầu với `{kind:'error',message:'Hết phiên'}`, reduce `saveRequested` và assert kết quả saving, không phải chuỗi setter trung gian; reducer không mutate state đầu vào.

### 18.4. Bài D — A/B/C theo thời gian

| Thời điểm | Trạng thái sau xử lý | PUT đã bắt đầu |
| --- | --- | ---: |
| 0 ms | saving op-A | 1 (A) |
| 20 ms | saving op-A; op-B bị bỏ | 1 |
| 100 ms | saved op-A, revision 7 | 1 |
| 120 ms | saving op-C | 2 (A, C) |
| 150 ms | saving op-C; late op-A bị từ chối | 2 |
| 200 ms | saved op-C, revision 8 | 2 |

Kết quả cũ op-A ở 150 ms **không khớp operationId hiện hành op-C**, nên reducer trả state cũ. Nếu user thực sự cần lưu draft B, click B đã bị bỏ theo policy hiện tại; UI nên cho phép họ submit lại sau khi A xong, hoặc đặc tả lại workflow dùng **queue/concatMap** để không làm mất intent. Không thể giả định mọi thao tác bị `exhaustMap` bỏ đều là click trùng vô hại.

### 18.5. Bài E — Sự kiện checkout độc lập

Cần phân biệt ít nhất: `Payment Requested` (ý định), `Payment Authorized` (payment backend xác nhận), `Inventory Reserved` (inventory backend xác nhận), `Order Confirmed` (Order API xác nhận), `Shipment Dispatched` (shipping backend xác nhận). Mỗi mốc có thể thất bại/delay, phải có correlation/order ID.

`isBusy`, `canCancel`, số sản phẩm và tổng tiền có thể dẫn xuất từ status + danh sách lines + policy; không cần action riêng để cập nhật từng UI flag. Dispatch `paymentSucceeded` khi click sẽ tạo báo cáo sai nếu thanh toán chưa được chấp nhận.

Một action `Order Confirmed` có thể được orders reducer, cart reducer và Effect notification cùng xử lý. Nếu payment fail sau khi đã reserve inventory, workflow phải biểu diễn **thất bại và yêu cầu giải phóng/đối soát tồn kho**, không chỉ set một boolean error; backend phải bảo đảm compensating operation theo contract.

### 18.6. Bài F — Phạm vi owner

**F1:** một component Signal `activeTab` là đủ. Không cần `tabChangedRequested/Success/updateTabLabel` vì thay tab là đồng bộ, chỉ một modal sử dụng và nhãn được dẫn xuất. Nếu user đóng modal thì state mất theo lifecycle, phù hợp yêu cầu.

**F2:** có thể dùng URL/query parameter làm nguồn sự thật của filter để hỗ trợ bookmark, và feature facade/NgRx đọc route rồi phát request GET. Nếu Store làm owner filter vì nhiều route cần phản ứng chung, cần chính sách **đồng bộ URL một chiều hoặc hai chiều có guard** để tránh vòng navigation–dispatch. Trong cả hai cách, một `Filter Changed` có nghĩa hơn một chuỗi `Set Query/Set Loading/Clear Data`. Chọn theo tính chất route, không mặc định Store luôn ưu tiên.

### 18.7. Bài G — Concurrency theo key

1. Một `exhaustMap` toàn cục bắt đầu PUT A và **bỏ B** khi A chưa xong.
2. Đây là lỗi vì A/B thuộc hai profile độc lập, yêu cầu cho phép song song.
3. Cần state map theo `profileId`, mỗi profile có active operation ID; Effect/coordinator giới hạn concurrency **theo key** hoặc giữ in-flight Map. Các entity khác được chạy cùng lúc.
4. Test A/A: click lặp cùng A khi pending tạo tối đa một request (hoặc xếp hàng nếu policy yêu cầu). Test A/B: hai request bắt đầu song song. Test stale A: response op cũ không ghi đè version/op mới.
5. Không. **Ít action hơn không giải quyết scope của operator**. Cần thay cấu trúc state/coordinator và operation correlation.

### 18.8. Bài H — Action và nguồn chứng cứ

| Event | Action hoặc derived value |
| --- | --- |
| Click Lưu | `[Profile Editor] Save Requested`, payload profileId, draft snapshot, operationId |
| API xác nhận revision 12 | `[Profile API] Save Succeeded`, payload profileId, operationId, revision=12 |
| HTTP timeout, kết quả không rõ | `[Profile API] Save Unconfirmed`, payload operationId, profileId |
| User đổi filter | `[Catalog Page] Filter Changed`, payload filter='available' |
| Selector tính count từ lines | **Không cần action**: pure selector/`computed` |

Với payload có PII, không log raw draft vào analytics/action history tùy tiện; hạn chế DevTools môi trường, cấu hình redact/sanitize phù hợp, chỉ ghi correlation hoặc metadata thật sự cần thiết, có retention/access policy.

### 18.9. Bài I — Ma trận test

| Tầng | Assertion cụ thể |
| --- | --- |
| Handler | Một click hợp lệ dispatch đúng `Save Requested` và snapshot/operationId; không dispatch các setters |
| Reducer | Requested chuyển từ error sang saving **trong một transition**; stale result không đổi state |
| Selector | Saving ⇒ `isSaving=true` và nhãn “Đang lưu”; Saved ⇒ revision; Count/tổng từ dữ liệu nguồn |
| Effect + HTTP | Một accepted action tạo đúng một PUT, success action đến khi response trả; duplicate không tạo PUT; network error tạo unconfirmed |
| Backend/API contract | operation ID/idempotency, version conflict, quyền ghi, phân biệt rejected trước commit với unknown |

Chỉ spy `dispatch()` một lần không cho biết reducer có tạo state mâu thuẫn hay không, Effect có gửi hai request hay không, kết quả cũ có ghi đè dữ liệu mới hay không, và server có double-commit hay không.

### 18.10. Bài J — Search latest wins

Một thiết kế hợp lý:

~~~text
[Search Form] Search Requested(q=A, requestId=A1)
  → reducer: loading(A, A1), error cũ không còn
  → Effect: GET A
[Search Form] Search Requested(q=B, requestId=B1)
  → reducer: loading(B, B1), error cũ không còn
  → Effect: switchMap unsubscribe GET A, GET B
[Search API] Search Succeeded(B, B1, items=[...])
  → reducer: success(B, B1)
[Search API] Search Succeeded(A, A1, items=[...]) đến muộn
  → reducer: reject do active requestId không còn A1
~~~

Nếu HTTP A error, một event `Search Failed(A, A1, message)` cũng phải được guard để không ghi lỗi của A vào kết quả B. Result count là `items.length` được tính bằng selector, không dispatch `Set Count`.

`switchMap` phù hợp GET latest-query-wins; khi query mới đến, HTTP subscription cũ bị unsubscribe. Việc guard bằng request ID vẫn hữu ích vì kết quả có thể đến qua một đường event khác, do replay, hoặc do thay đổi implementation sau này.

Không nên dispatch `Search Succeeded` giả với `items=[]` khi HTTP bị lỗi: **success rỗng** khác **failure**. Một lỗi phải được xử lý trong inner để command stream tiếp tục nhận query mới.

## 19. Checklist review: mỗi action có xứng đáng xuất hiện trong lịch sử?

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| **Sự kiện thật là gì?** | Action nói lên intent, domain event hoặc kết quả có nguồn chứng cứ |
| **Đây có phải thao tác gán field nội bộ không?** | Nếu chỉ là hệ quả của action khác, đưa vào reducer |
| **Một click đang dispatch bao nhiêu action?** | Không đếm máy móc; kiểm tra ý nghĩa của từng action |
| **Có action nào luôn theo sau action khác mà không mang thông tin mới?** | Cân nhắc gộp transition hoặc loại bỏ action trung gian |
| **Đã tách Requested và Succeeded chưa?** | Success chỉ sau bằng chứng từ API/domain source |
| **Có đang báo success từ handler/`finalize` không?** | Không; cleanup và user intent không chứng minh server success |
| **State có nhiều boolean mâu thuẫn không?** | Dùng union/transition bất biến khi phases loại trừ nhau |
| **Một event cần sửa nhiều field?** | Reducer cập nhật tất cả trong một lần trả state mới |
| **Có dispatch action để clearError/setLoading không?** | Chỉ giữ nếu thật sự có ý nghĩa độc lập; nếu không gộp vào event gốc |
| **Count/total/empty có được lưu và update thủ công không?** | Ưu tiên selector/`computed` khi từ cùng source |
| **Action có payload snapshot đúng lúc không?** | Không truyền DOM event hoặc mutable form object cần đọc về sau |
| **Kết quả bất đồng bộ có correlation ID không?** | Entity ID + logical operation/request ID, version theo contract |
| **Có chặn response cũ ghi đè mới không?** | Reducer guard theo active operation, request/query hoặc revision |
| **Một action bị reducer từ chối có còn gây HTTP không?** | Effect có admission guard/owner phù hợp, test xác nhận |
| **Flattening operator có đúng policy không?** | GET latest wins khác ordered writes và double-submit |
| **Concurrency có đúng scope không?** | Không dùng một `exhaustMap` toàn cục cho mọi entity độc lập |
| **Client unsubscribe có bị coi là rollback không?** | Không; server consistency/idempotency độc lập |
| **Timeout của thao tác ghi xử lý sao?** | Unknown/unconfirmed + đối soát theo backend contract |
| **Reducer có side effects không?** | Pure function, không HTTP/toast/navigation |
| **Effect có action chain chỉ để sửa flags không?** | I/O trong Effect; synchronous transitions trong reducer |
| **Effect lắng nghe source action nào?** | Có ý nghĩa, không gây vòng dispatch vô hạn |
| **Toast cần một action riêng không?** | Thường ViewModel hoặc Effect `dispatch:false` là đủ |
| **UI local có bị đưa vào global Store quá mức không?** | Signals/FormGroup/route state vẫn có owner rõ |
| **Có hai writable owners cho cùng một state không?** | Chỉ một source of truth; adapter/facade đọc dẫn xuất |
| **Có event/domain action dùng ở nhiều reducers không?** | Phản ứng với cùng event; không nhân bản setters ở component |
| **Có nhiều mốc business cần action riêng không?** | Giữ mốc độc lập như Authorized/Reserved/Confirmed |
| **Có audit và thông tin nhạy cảm không?** | Action trail rõ, payload giới hạn và DevTools/log được bảo vệ |
| **Bộ test bao phủ ranh giới nào?** | Handler + pure reducer + selector + Effect/HTTP + backend |
| **Việc refactor có làm mất hành vi đúng cũ không?** | Characterization tests về error, retry, cancel, concurrency |
| **Lợi ích cụ thể là gì?** | Ít state trung gian sai hơn, dễ hiểu intent → result, tests rõ hơn |

### 19.1. Mẫu quyết định cho một pull request

~~~text
Feature: Profile Editor
Local draft owner: Reactive Form trong component
Shared operation owner: NgRx ProfileFeatureState
User action: [Profile Editor] Save Requested
Result actions: Save Succeeded / Rejected / Unconfirmed
Payload: profileId, immutable draft, operationId
Reducer: Requested -> saving; result -> saved/rejected/unconfirmed
Selectors: isSaving, canSave, statusText
Effect: PUT một editor; guard accepted operation; catchError inner
Server contract: idempotency/version/authorization tùy API
Removed internal setters: Clear Error, Set Loading,
                          Disable Button, Set Spinner
Tests: pure reducer, selector, HTTP request count,
       stale result, unknown outcome, duplicate-click policy
Scope limitation: hiện chỉ một editor; nhiều entity phải tách key
~~~

Reviewer có thể chỉ ra ngay action nào biểu thị **ý định**, action nào biểu thị **bằng chứng mới**, và giá trị nào chỉ được tính từ state. Những lý do này bền vững hơn mục tiêu giảm số lượng file hoặc dòng code.

### 19.2. Bốn câu hỏi ghi nhớ

1. **Sự kiện nào thật sự xảy ra hoặc được yêu cầu?** → Đó là ứng viên action.
2. **State cần đổi ra sao khi có event ấy?** → Reducer làm trong một transition.
3. **Giá trị nào có thể tính từ state?** → Selector/`computed`, không action setter.
4. **Khi nào có thông tin mới từ I/O hoặc nghiệp vụ khác?** → Khi ấy mới cân nhắc action kết quả độc lập.

**Kết luận:** Trong Angular kết hợp NgRx, Signals và RxJS, action là **ngôn ngữ của ý định và sự kiện**, không phải danh sách từng phép gán. Dispatch một loạt `clearError/setLoading/disableButton/updateCount` để sao chép một thao tác nội bộ khiến action history nhiễu, state có thể rơi vào các tổ hợp trung gian không hợp lệ và Effects dễ hình thành chuỗi phụ thuộc vòng vo. Thay vào đó, dùng **một action có ý nghĩa cho một intent**, để reducer cập nhật nhất quán nhiều field, selectors dẫn xuất UI, và Effects phát **những action kết quả mới khi nguồn bên ngoài thực sự xác nhận điều gì đó**. Không ép số lượng action về mức tối thiểu: một workflow bất đồng bộ hoặc nhiều mốc nghiệp vụ độc lập vẫn cần sự kiện riêng, có correlation, concurrency đúng scope và kiểm thử theo từng ranh giới. Tiêu chí thành công là **mô hình trạng thái rõ hơn và hành vi đáng tin hơn**, không phải đếm được ít action hơn.









