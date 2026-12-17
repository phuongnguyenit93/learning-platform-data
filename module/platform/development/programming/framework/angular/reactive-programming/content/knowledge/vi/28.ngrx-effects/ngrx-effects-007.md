# Thiết kế effect không dispatch khi chỉ cần side effect được kiểm soát

## Mục tiêu học tập

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, Angular tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS và NgRx**. Chúng ta kết hợp dữ liệu đồng bộ với bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trong chương **NgRx Effects**, có một trường hợp rất dễ bị hiểu sai: **một Effect cần thực hiện side effect nhưng không cần phát action mới vào Store**.

Bài học này giải quyết trực tiếp đề mục **“Thiết kế effect không dispatch khi chỉ cần side effect được kiểm soát”**.

Sau bài, bạn có thể:

1. Phân biệt **effect mặc định có dispatch** với **non-dispatching effect** dùng `createEffect(..., { dispatch: false })`.
2. Chọn đúng tình huống cho side effect không đổi state: thông báo giao diện, analytics được phép, điều hướng được điều phối hoặc tích hợp một dịch vụ ngoại vi.
3. Hiểu vai trò của `ofType`, `tap`, `filter`, `concatLatestFrom` và flattening operator trong một Effect không dispatch.
4. Tránh vòng lặp dispatch vô tình, `subscribe` lồng trong `tap`, Promise bị bỏ quên, và lỗi làm ngừng lắng nghe action.
5. Tách **sự kiện nghiệp vụ**, **trạng thái do reducer sở hữu**, **HTTP/side effect** và **phản hồi kết quả** với hợp đồng rõ.
6. Kiểm soát thông báo lỗi thời, action lặp, consent analytics, bảo mật và vòng đời đăng ký Effect.
7. Kiểm thử non-dispatch Effect bằng `provideMockActions`, spy service, mock Store, và bài kiểm thử tích hợp với HTTP.
8. Biết khi nào **không nên tạo Effect**: side effect chỉ thuộc component, `RouterLink` đơn giản, `computed`/selector thuần hoặc logic thuộc HTTP effect đã có.

> **Quy tắc:** `dispatch: false` nghĩa là **NgRx không tự dispatch các giá trị mà Effect phát ra**. Nó **không** có nghĩa Effect không được có side effect, không bao giờ lỗi, hay bảo đảm thao tác ngoài hệ thống thành công.

## 1. Từ action đến hai dạng Effect

NgRx Store vận hành quanh **action** và **reducer**:

```text
Component → dispatch(action) → Reducer → State mới → Selector
                           │
                           └──────→ Effects
                                      │
                                      ├── HTTP → success/failure action
                                      │             └── dispatch → Reducer
                                      │
                                      └── Toast / Analytics / Navigation
                                                (không cần action mới)
```

Hai Effect có thể lắng nghe cùng action `saveSucceeded` nhưng khác mục đích:

- Reducer đã nhận `saveSucceeded` và cập nhật `status='saved'`.
- Một non-dispatch Effect phát thông báo **“Lưu thành công”**.
- Một non-dispatch Effect khác gửi telemetry đã được người dùng cho phép.
- Không nhất thiết cần action `toastDisplayed` hay `analyticsCalled` trong Store.

Ngược lại, khi tải dữ liệu từ API, kết quả tải cần cập nhật state. Effect xử lý HTTP nên phát action `loadSucceeded` hoặc `loadFailed`, không nên im lặng rồi ghi thẳng vào state qua một service bất kỳ.

### 1.1. Sơ đồ ý định

```mermaid
flowchart TB
  A["Action từ UI / hệ thống"] --> B["NgRx Actions stream"]
  B --> C["Reducer: transition thuần"]
  C --> S["State / selector / Signal"]
  B --> D{"Mục tiêu Effect?"}
  D -->|"Cần state transition mới"| E["Effect dispatch action kết quả"]
  E --> F["Success / Failure Action"]
  F --> C
  D -->|"Chỉ thao tác phụ"| G["Effect dispatch:false"]
  G --> H["Toast / Analytics / Navigation"]
```

Một Effect không dispatch **vẫn là một consumer của Actions stream**, không phải một reducer. Callback của nó có thể thực hiện side effect, nhưng không được tự làm giảm tính minh bạch của state tree bằng các mutation ngầm.

### 1.2. Bảng ra quyết định

| Tình huống | Có cần phát action mới? | Cách xử lý thường phù hợp |
| --- | --- | --- |
| GET danh sách hoàn thành và UI cần dữ liệu | **Có** | Effect phát `loadSucceeded/loadFailed` |
| Save hoàn thành và phải chuyển `saving → saved` | **Có** | Effect phát `saveSucceeded/saveFailed` |
| Sau `saveSucceeded`, hiển thị toast | Không nhất thiết | Non-dispatch Effect |
| Sau `sessionExpired`, điều hướng tới đăng nhập | Có thể không | Non-dispatch Effect có kiểm soát; kiểm tra Router/UX |
| Sau action `courseViewed`, gửi analytics đã cho phép | Không nhất thiết | Non-dispatch Effect hoặc telemetry service |
| User mở một tooltip chỉ thuộc component | Không | Local `signal`/template, không cần Effect |
| Giá trị tổng tiền tính từ cart | Không | Selector / `computed` thuần |
| Form cần autocomplete HTTP | Tùy owner | RxJS pipeline, resource hoặc Effect có action kết quả |
| Thanh toán HTTP cần trạng thái thành công/thất bại | **Có** | Effect dispatch kết quả + backend idempotency |
| DOM focus vào input của một component | Thường không | Component/directive lifecycle hoặc view API |

**Điểm then chốt:** cần hỏi **có state transition hay kết quả nghiệp vụ nào phải được mô tả trong Store không?** Không chọn `dispatch: false` chỉ để viết ít action hơn.

## 2. Cú pháp cơ bản: `createEffect` với `dispatch: false`

Một non-dispatch Effect điển hình:

```ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { tap } from 'rxjs';

import { DraftApiActions } from './draft.actions';
import { NotificationService } from './notification.service';

@Injectable()
export class DraftNotificationsEffects {
  private readonly actions$ = inject(Actions);
  private readonly notifications = inject(NotificationService);

  readonly showSaveError$ = createEffect(
    () => this.actions$.pipe(
      ofType(DraftApiActions.saveFailed),
      tap(({ message }) => {
        this.notifications.error(message);
      })
    ),
    { dispatch: false }
  );
}
```

Ở đây `NotificationService` là service giao diện của ứng dụng, giả định `error(message)` là thao tác đồng bộ trả `void`. Hiện toast có thể được thực hiện bởi thư viện UI hoặc một service do dự án định nghĩa.

### 2.1. Đọc từng phần

- `Actions` cung cấp luồng các action ứng dụng được dispatch.
- `ofType` chọn những action mà Effect chịu trách nhiệm.
- `tap` chạy thao tác phụ nhưng **không thay giá trị emission**.
- `{ dispatch: false }` báo NgRx **không dispatch emission của Effect** như một action mới.
- `createEffect` đăng ký metadata để hệ Effects quản lý khi provider được kích hoạt.
- `@Injectable()` cho phép DI trong class Effect, nhưng **chỉ khai báo class không tự kích hoạt Effect**; cần `provideEffects` hoặc cấu hình tương ứng.

### 2.2. `dispatch: false` không có nghĩa Observable không phát

```ts
this.actions$.pipe(
  ofType(DraftApiActions.saveFailed),
  tap(action => this.notifications.error(action.message))
)
```

Observable trên vẫn có thể **phát chính action `saveFailed`** tới người subscribe. Điểm khác biệt là **NgRx Effects runner không đưa emission đó trở lại Store** khi metadata có `dispatch: false`.

Vì vậy test gọi `effect.showSaveError$.subscribe(...)` có thể nhận emission mặc dù Effect không dispatch. Đừng kết luận “non-dispatch nghĩa là Observable rỗng”.

### 2.3. `tap`, `map` và giá trị trả về

```ts
// ĐÚNG với thao tác đồng bộ trả void:
tap(action => this.notifications.error(action.message))
```

`tap` chỉ quan sát emission. Nếu callback `return someAction`, RxJS **không** dùng giá trị trả về đó làm emission mới:

```ts
// SAI nếu bạn tưởng NgRx sẽ nhận action được return:
tap(() => {
  return DraftUiActions.toastShown();
})
```

Nếu nghiệp vụ cần `toastShown` như một sự kiện khác, dùng Effect dispatch phù hợp với `map`/`mergeMap`. Nếu không cần action khác, đừng tạo action chỉ để biểu diễn việc một toast đã mở.

## 3. Lỗi đặc biệt nguy hiểm: quên `dispatch: false`

Mặc định, `createEffect` dùng **`dispatch: true`** cho Effect phát action. Xem đoạn sau:

```ts
// SAI: tap không thay emission; action gốc vẫn đi qua.
readonly bad$ = createEffect(() =>
  this.actions$.pipe(
    ofType(DraftApiActions.saveFailed),
    tap(({ message }) => this.notifications.error(message))
  )
);
```

Với mặc định dispatch true:

1. Store dispatch `saveFailed`.
2. Effect nhận action ấy.
3. `tap` gọi notification, nhưng nguồn vẫn phát **chính `saveFailed`**.
4. Effects runner dispatch giá trị emission ấy trở lại Store.
5. Effect tiếp tục nhận `saveFailed`, lại gọi notification, lại dispatch…

Đó có thể tạo **vòng lặp action vô hạn**, request/toast trùng, sử dụng CPU cao hoặc làm ứng dụng không phản hồi.

### 3.1. Đúng: non-dispatch Effect

```ts
readonly correct$ = createEffect(
  () => this.actions$.pipe(
    ofType(DraftApiActions.saveFailed),
    tap(({ message }) => this.notifications.error(message))
  ),
  { dispatch: false }
);
```

### 3.2. Đúng: Effect chủ động phát một action kết quả khác

```ts
readonly persist$ = createEffect(() =>
  this.actions$.pipe(
    ofType(DraftPageActions.saveClicked),
    concatMap(action =>
      this.api.save(action.draftId, action.payload).pipe(
        map(response =>
          DraftApiActions.saveSucceeded({
            draftId: action.draftId,
            requestId: action.requestId,
            savedAtIso: response.savedAtIso
          })
        ),
        catchError(() =>
          of(DraftApiActions.saveFailed({
            draftId: action.draftId,
            requestId: action.requestId,
            message: 'Không lưu được bản nháp.'
          }))
        )
      )
    )
  )
  // dispatch true là mặc định.
);
```

Mẫu thứ hai **thực hiện công việc làm thay đổi state**: kết quả HTTP phải được reducer ghi nhận bằng action success/failure.

### 3.3. Không dùng `map(() => void 0)` để “tắt dispatch”

```ts
// SAI nếu quên { dispatch: false }:
createEffect(() =>
  this.actions$.pipe(
    ofType(DraftApiActions.saveFailed),
    map(() => undefined)
  )
);
```

Effect mặc định có dispatch cần phát **action hợp lệ**. Trả `undefined` hay object không có `type` là sai hợp đồng và có thể bị TypeScript/runtime validation phát hiện. Dùng metadata `dispatch: false` để biểu đạt đúng ý định.

## 4. Side effect nào phù hợp để không dispatch?

Không phải mọi side effect đều thuộc Effect, và không phải mọi Effect đều cần dispatch. Phạm vi điển hình:

### 4.1. Thông báo giao diện

```ts
readonly showLoadError$ = createEffect(
  () => this.actions$.pipe(
    ofType(CoursesApiActions.loadFailed),
    tap(() => this.notifications.error(
      'Không tải được danh sách khóa học.'
    ))
  ),
  { dispatch: false }
);
```

Toast là **phản hồi tạm** cho người dùng; reducer đã có thể lưu `status='error'` để template render thông báo bền hơn. Nếu toast biến mất, state lỗi vẫn có thể còn trong Store.

### 4.2. Telemetry / analytics

```ts
readonly trackCourseSelected$ = createEffect(
  () => this.actions$.pipe(
    ofType(CoursesPageActions.courseSelected),
    tap(({ id }) =>
      this.analytics.track('course_selected', {
        courseId: id
      })
    )
  ),
  { dispatch: false }
);
```

Đây chỉ phù hợp khi có **căn cứ/đồng ý thu thập dữ liệu và giới hạn dữ liệu gửi** theo chính sách sản phẩm. Không gửi email, token, nội dung form nhạy cảm hoặc dữ liệu cá nhân vào action/analytics ngoài nhu cầu thực sự.

### 4.3. Điều hướng sau một kết quả đã được xác nhận

```ts
readonly navigateAfterSave$ = createEffect(
  () => this.actions$.pipe(
    ofType(DraftApiActions.saveSucceeded),
    tap(({ draftId }) => {
      void this.router.navigate(['/drafts', draftId]);
    })
  ),
  { dispatch: false }
);
```

Đoạn rút gọn trên có một **vấn đề cần xử lý trước production**: `router.navigate(...)` trả về `Promise<boolean>`. Dùng `void` chỉ làm rõ rằng code không đợi Promise; nó **không bắt lỗi Promise rejection** và không xử lý kết quả điều hướng `false`. Mục 10 đưa ra một mẫu xử lý Promise có kiểm soát.

### 4.4. Đồng bộ với một SDK bên ngoài

Ví dụ SDK hỗ trợ cập nhật tiêu đề app ngoài Store hoặc thiết lập một chủ đề UI đã được xác nhận:

```ts
readonly syncThemeToHost$ = createEffect(
  () => this.actions$.pipe(
    ofType(PreferencesActions.themeChanged),
    tap(({ theme }) => {
      this.hostTheme.apply(theme);
    })
  ),
  { dispatch: false }
);
```

Chú ý: nếu nhu cầu chỉ là thay class/theme của **một component**, local Signal hoặc class binding thường đơn giản hơn. Chỉ dùng Effect khi thao tác **phục vụ một event toàn feature/app** và có owner rõ.

### 4.5. Khai báo những action dùng trong các ví dụ độc lập

Các đoạn code ngắn về khóa học, điều hướng và theme ở những mục khác là **minh họa độc lập** với feature Draft hoàn chỉnh ở mục 6. Nếu muốn ghép chúng vào dự án, trước tiên cần có action creator và service tương ứng. Ví dụ:

```ts
import {
  createActionGroup,
  props
} from '@ngrx/store';

export const CoursesPageActions = createActionGroup({
  source: 'Courses Page',
  events: {
    'Course Selected': props<{ id: string }>()
  }
});

export const CoursesApiActions = createActionGroup({
  source: 'Courses API',
  events: {
    'Load Succeeded': props<{
      courses: readonly { id: string; title: string }[];
    }>(),
    'Load Failed': props<{ message: string }>()
  }
});

export const CoursePageActions = createActionGroup({
  source: 'Course Page',
  events: {
    'Open Clicked': props<{ id: string }>()
  }
});

export const PreferencesActions = createActionGroup({
  source: 'Preferences',
  events: {
    'Theme Changed': props<{
      theme: 'light' | 'dark'
    }>()
  }
});
```

Đoạn này chỉ minh họa **hợp đồng action**. Các cổng `AnalyticsService`, `LoggerService`, `HostThemeService`, selectors consent và các module import cần được triển khai/đăng ký theo cấu trúc dự án thực tế. Không nên copy nhiều khai báo action trùng source/type vào cùng feature.

## 5. Không nên dùng non-dispatch Effect để che state transition

Giả sử một thao tác `saveClicked` phải đi qua:

```text
idle → saving → saved / error
```

Cách không phù hợp:

```ts
// Anti-pattern: kết quả save bị xử lý ngầm, không có action.
readonly saveSilently$ = createEffect(
  () => this.actions$.pipe(
    ofType(DraftPageActions.saveClicked),
    tap(action => {
      this.http.put('/api/drafts/' + action.draftId, action.payload)
        .subscribe();
    })
  ),
  { dispatch: false }
);
```

Các vấn đề:

- Side effect HTTP bị tạo bằng một **subscription lồng trong `tap`**, không thuộc chuỗi RxJS của Effect.
- NgRx không kiểm soát được hoàn tất/hủy/error của subscription đó.
- Không có action kết quả để reducer cập nhật `saved/error`.
- Nếu người dùng click nhiều lần, các PUT có thể chạy song song và ghi đè sai thứ tự.
- Khi Effect bị teardown, subscription con có thể tiếp tục ngoài ý muốn.
- Nếu HTTP lỗi, rất dễ bị lỗi không được xử lý.

**Thay vào đó:** dùng dispatching Effect với `concatMap`/`exhaustMap`/`switchMap` theo nghiệp vụ, phát action kết quả, rồi non-dispatch Effect lắng nghe **kết quả** để hiện notification.

### 5.1. Khi nào không cần action kết quả?

Nếu thao tác chỉ là ghi telemetry không bắt buộc xác nhận vào state, bạn có thể không cần success/failure action. Nhưng vẫn cần:

- Chính sách lỗi: telemetry thất bại có được bỏ qua không?
- Chính sách concurrency: sự kiện nào cần theo thứ tự, có thể song song hay bỏ qua?
- Consent và bảo vệ dữ liệu.
- Teardown/timeout.
- Có cần theo dõi retry/ack để đáp ứng nghĩa vụ nghiệp vụ không?

Nếu thao tác là **lưu dữ liệu người dùng quan trọng** hoặc có audit bắt buộc, **không** dùng “fire-and-forget” chỉ vì không muốn khai báo nhiều action.

## 6. Ví dụ hoàn chỉnh: lưu bản nháp và thông báo kết quả

Ta xây feature bản nháp có hai pipeline:

1. **`DraftEffects.save$`**: HTTP `PUT`, phát action `saveSucceeded/saveFailed` để reducer cập nhật trạng thái.
2. **`DraftUiEffects.showSuccess$/showFailure$`**: chỉ hiện toast khi **action kết quả thực sự thuộc request hiện hành**, không dispatch action mới.

API giả định:

```text
PUT /api/drafts/D42

Request:
{
  "title": "Signals và RxJS",
  "notes": "Bản nháp của khóa học"
}

Response 200:
{ "savedAtIso": "2026-12-16T08:00:00Z" }
```

Các thời điểm trên chỉ là **dữ liệu minh họa**. Bài không dựa vào server có thật. Ví dụ giả định `PUT` trả thành công **sau khi server đã commit**. Nếu API chỉ trả `202 Accepted`, trạng thái phải phản ánh “đã tiếp nhận” thay vì “đã lưu bền vững”.

### 6.1. Mô hình và action

```ts
// draft.models.ts

export interface DraftPayload {
  readonly title: string;
  readonly notes: string;
}

export interface SaveResponse {
  readonly savedAtIso: string;
}

export type SaveStatus = 'idle' | 'saving' | 'saved' | 'error';

export interface DraftState {
  readonly activeDraftId: string | null;
  readonly activeRequestId: string | null;
  readonly status: SaveStatus;
  readonly lastSettledRequestId: string | null;
  readonly savedAtIso: string | null;
  readonly error: string | null;
}

export const initialDraftState: DraftState = {
  activeDraftId: null,
  activeRequestId: null,
  status: 'idle',
  lastSettledRequestId: null,
  savedAtIso: null,
  error: null
};
```

```ts
// draft.actions.ts

import {
  createActionGroup,
  props
} from '@ngrx/store';
import { DraftPayload } from './draft.models';

export const DraftPageActions = createActionGroup({
  source: 'Draft Page',
  events: {
    'Save Clicked': props<{
      draftId: string;
      requestId: string;
      payload: DraftPayload;
    }>()
  }
});

export const DraftApiActions = createActionGroup({
  source: 'Draft API',
  events: {
    'Save Succeeded': props<{
      draftId: string;
      requestId: string;
      savedAtIso: string;
    }>(),
    'Save Failed': props<{
      draftId: string;
      requestId: string;
      message: string;
    }>()
  }
});
```

`requestId` được tạo **bên ngoài reducer**, gắn vào cả action bắt đầu và kết quả. Nó phân biệt lượt save hiện hành với những lượt cũ, ngay cả khi cùng `draftId`.

**Scope giả định:** ví dụ cho một editor/session có một queue save, không thay thế optimistic concurrency giữa hai tab/thiết bị. Với nhiều editor hoặc nhiều tenant, cần thêm scoping/version đúng nghiệp vụ.

### 6.2. Reducer thuần, có guard kết quả cũ

```ts
// draft.reducer.ts

import {
  createFeature,
  createReducer,
  on
} from '@ngrx/store';

import {
  DraftApiActions,
  DraftPageActions
} from './draft.actions';

import {
  DraftState,
  initialDraftState
} from './draft.models';

function isCurrent(
  state: DraftState,
  draftId: string,
  requestId: string
): boolean {
  return state.status === 'saving' &&
    state.activeDraftId === draftId &&
    state.activeRequestId === requestId;
}

const reducer = createReducer(
  initialDraftState,

  on(DraftPageActions.saveClicked, (
    state,
    { draftId, requestId }
  ): DraftState => ({
    ...state,
    activeDraftId: draftId,
    activeRequestId: requestId,
    status: 'saving',
    lastSettledRequestId: null,
    error: null
  })),

  on(DraftApiActions.saveSucceeded, (
    state,
    { draftId, requestId, savedAtIso }
  ): DraftState => {
    if (!isCurrent(state, draftId, requestId)) {
      return state;
    }

    return {
      ...state,
      activeRequestId: null,
      status: 'saved',
      lastSettledRequestId: requestId,
      savedAtIso,
      error: null
    };
  }),

  on(DraftApiActions.saveFailed, (
    state,
    { draftId, requestId, message }
  ): DraftState => {
    if (!isCurrent(state, draftId, requestId)) {
      return state;
    }

    return {
      ...state,
      activeRequestId: null,
      status: 'error',
      lastSettledRequestId: requestId,
      error: message
    };
  })
);

export const draftFeature = createFeature({
  name: 'draft',
  reducer
});
```

**Giải thích:** nếu người dùng đã tạo request mới, response của request cũ không được phép thay trạng thái UI hiện hành. Guard này cũng giúp non-dispatch Effect ở bước sau tránh hiện thông báo “Đã lưu” hoặc “Lỗi” không còn liên quan.

Trong ví dụ, `saveClicked` cập nhật state sang saving ngay. Khi nhiều command được xếp hàng, request đang gửi và ý định mới nhất có thể khác nhau; vì vậy nên xem `activeRequestId` là **ID kết quả mà giao diện đang chờ để xác nhận**, không bắt buộc là request hiện đang ở network. Nếu sản phẩm cần phân biệt **queued vs in-flight**, mở rộng mô hình state thay vì suy từ field này.

### 6.3. Dispatching Effect xử lý HTTP

```ts
// draft.effects.ts

import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  Actions,
  createEffect,
  ofType
} from '@ngrx/effects';
import {
  catchError,
  concatMap,
  map,
  of
} from 'rxjs';

import {
  DraftApiActions,
  DraftPageActions
} from './draft.actions';

import {
  SaveResponse
} from './draft.models';

@Injectable()
export class DraftEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly save$ = createEffect(() =>
    this.actions$.pipe(
      ofType(DraftPageActions.saveClicked),

      // Chính sách ví dụ: PUT cùng bản nháp phải tuần tự.
      concatMap(({ draftId, requestId, payload }) =>
        this.http.put<SaveResponse>(
          '/api/drafts/' + encodeURIComponent(draftId),
          payload
        ).pipe(
          map(response =>
            DraftApiActions.saveSucceeded({
              draftId,
              requestId,
              savedAtIso: response.savedAtIso
            })
          ),

          // Bắt lỗi ở inner: request sau vẫn được xử lý.
          catchError(() =>
            of(DraftApiActions.saveFailed({
              draftId,
              requestId,
              message: 'Không lưu được bản nháp.'
            }))
          )
        )
      )
    )
  );
}
```

Vì `save$` phải đưa kết quả vào Store, nó **không** dùng `dispatch: false`. Mỗi response được chuyển thành action tương ứng.

**Lưu ý nghiệp vụ:** `concatMap` tuần tự hóa mọi `saveClicked` đi qua instance Effect; nếu cần save nhiều draft độc lập cùng lúc, hãy thiết kế queue **theo draft ID**. Nếu các request PUT có thể được gửi từ nhiều tab, thứ tự client đơn lẻ chưa đủ; cần `ETag`/`If-Match` hoặc version server để chống lost update.

### 6.4. Notification service (cổng side effect)

```ts
// notification.service.ts

import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class NotificationService {
  // Adapter tới thư viện toast của ứng dụng.
  success(message: string): void {
    // Ví dụ: this.toastLibrary.success(message);
  }

  error(message: string): void {
    // Ví dụ: this.toastLibrary.error(message);
  }
}
```

Đây là một **port/adapter minh họa**; implementation thật phụ thuộc thư viện toast. Effect chỉ biết hợp đồng `success/error` trả `void`, không cần truy cập DOM trực tiếp.

Khi tích hợp thư viện thật, các method phải có error policy rõ. Nếu service ném exception, `tap` có thể làm Effect gặp lỗi; mục 9 xử lý trường hợp này.

### 6.5. Non-dispatch Effect chỉ thông báo kết quả hiện hành

Một lỗi rất khó phát hiện là **toast lỗi thời**. Giả sử:

```text
T1: Save S1 bắt đầu.
T2: Người dùng sửa và tạo S2 khi S1 còn chờ.
T3: S1 thành công nhưng S2 chưa hoàn tất.
```

Ở T3, nếu cứ thấy `saveSucceeded(S1)` rồi hiện “Đã lưu”, thông báo sẽ gây hiểu nhầm. Reducer của chúng ta **không** xác nhận S1 là request hiện hành khi S2 đã được yêu cầu.

Ta để non-dispatch Effect đọc **state sau khi action được reducer xử lý** và chỉ thông báo khi action kết quả trùng `lastSettledRequestId`:

```ts
// draft-ui.effects.ts

import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import {
  Actions,
  createEffect,
  ofType
} from '@ngrx/effects';
import { concatLatestFrom } from '@ngrx/operators';
import {
  filter,
  tap
} from 'rxjs';

import { DraftApiActions } from './draft.actions';
import { draftFeature } from './draft.reducer';
import { NotificationService } from './notification.service';

@Injectable()
export class DraftUiEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly notifications = inject(NotificationService);

  readonly showSaveSuccess$ = createEffect(
    () => this.actions$.pipe(
      ofType(DraftApiActions.saveSucceeded),

      // Dùng selector state hiện tại sau reducer.
      concatLatestFrom(() =>
        this.store.select(draftFeature.selectDraftState)
      ),

      filter(([action, state]) =>
        state.status === 'saved' &&
        state.activeDraftId === action.draftId &&
        state.lastSettledRequestId === action.requestId
      ),

      tap(() => {
        this.notifications.success(
          'Đã lưu bản nháp hiện tại.'
        );
      })
    ),
    { dispatch: false }
  );

  readonly showSaveFailure$ = createEffect(
    () => this.actions$.pipe(
      ofType(DraftApiActions.saveFailed),

      concatLatestFrom(() =>
        this.store.select(draftFeature.selectDraftState)
      ),

      filter(([action, state]) =>
        state.status === 'error' &&
        state.activeDraftId === action.draftId &&
        state.lastSettledRequestId === action.requestId
      ),

      tap(([action]) => {
        this.notifications.error(action.message);
      })
    ),
    { dispatch: false }
  );
}
```

### 6.6. Vì sao Effect không tự cập nhật state?

`showSaveSuccess$` và `showSaveFailure$` chỉ gọi `NotificationService`. Chúng **không**:

- Gọi `store.dispatch(...)` bên trong `tap`.
- Gọi `store.setState(...)`.
- Tự set `draft.status` bằng một WritableSignal khác.
- Gọi HTTP save thêm lần nữa.
- Đọc DOM của một component cụ thể.
- Tạo subscription con.

Reducer là nguồn quyết định đã nhận hay bỏ qua action kết quả. Effect thông báo dựa trên **kết quả đã được reducer chấp nhận**.

### 6.7. Đừng nhầm request ID client với version server

`requestId` chỉ giúp phân biệt lượt xử lý trong một scope client. Nó không ngăn một tab khác ghi lên bản nháp cùng ID. Nếu dữ liệu quan trọng, backend cần version/ETag hoặc hợp đồng ghi có thứ tự, cộng với quy tắc xử lý conflict.

## 7. Đăng ký root và feature Effects đúng phạm vi

Trong ứng dụng Angular standalone, root Store/Effects được thiết lập một lần:

```ts
// app.config.ts

import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideRouter } from '@angular/router';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { routes } from './app.routes';

export const appConfig: ApplicationConfig = {
  providers: [
    provideRouter(routes),
    provideHttpClient(),
    provideStore(),
    provideEffects()
  ]
};
```

Lazy feature đăng ký state và cả hai class Effects ở route cha:

```ts
// drafts.routes.ts

import { Routes } from '@angular/router';
import { provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

import { draftFeature } from './draft.reducer';
import { DraftEffects } from './draft.effects';
import { DraftUiEffects } from './draft-ui.effects';

export const DRAFT_ROUTES: Routes = [
  {
    path: '',
    providers: [
      provideState(draftFeature),
      provideEffects(DraftEffects, DraftUiEffects)
    ],
    loadComponent: () =>
      import('./draft-editor.component')
        .then(m => m.DraftEditorComponent)
  }
];
```

**Không** đăng ký `DraftUiEffects` vừa ở `app.config.ts` vừa trong `DRAFT_ROUTES`. Nếu cùng Effect được khởi chạy nhiều instance và cùng lắng nghe `saveFailed`, **một action có thể tạo nhiều toast hoặc telemetry event**.

### 7.1. Provider owner có nghĩa gì?

- **Root**: thao tác toàn ứng dụng như consent analytics/session được điều phối ở app scope.
- **Feature route**: side effect đặc thù của feature như toast/save status bản nháp.
- **Component**: thao tác thuộc riêng view như focus, animation; thường dùng component/directive, không đăng ký một NgRx feature Effect chỉ vì cần truy cập phần tử DOM.

`provideState`/`provideEffects` là environment providers; đặt ở app hoặc route environment injector thích hợp, **không** đặt tùy tiện trong `Component.providers`.

### 7.2. Rời route có tự tắt Effect không?

Không nên giả định. Thời gian tồn tại của route injector và registration phụ thuộc router/reuse/lifecycle. Hơn nữa, Store state không mặc định reset chỉ vì URL đã đổi.

Nếu một non-dispatch Effect không được phép thông báo khi feature không còn hoạt động, hãy xác định:

- Nó còn được đăng ký khi route đã rời không?
- Action kết quả cũ có thể còn phát không?
- Toast có cần gắn với màn hình đang active?
- Điều hướng khác có làm action lỗi thời không?
- Reset/feature visibility phải được mô hình hóa ở đâu?

**Không** dùng `takeUntilDestroyed` với `DestroyRef` root để giả vờ nó hủy khi một component con biến mất. Owner subscription cần đúng scope thực tế.

### 7.3. NgModule tương ứng

Trong dự án NgModule:

```ts
// Root:
StoreModule.forRoot({}),
EffectsModule.forRoot([]);

// Feature module:
StoreModule.forFeature(
  draftFeature.name,
  draftFeature.reducer
),
EffectsModule.forFeature([
  DraftEffects,
  DraftUiEffects
]);
```

Đây là cú pháp **imports** của NgModule, không phải các lệnh đặt trần trong một file component. Khi migration sang standalone, tránh đăng ký cùng class Effects ở cả `forFeature` và `provideEffects`.

## 8. Khi nào một toast nên được kích hoạt?

Việc Effect không dispatch không giải quyết **ngữ nghĩa event**. Chọn action nào để lắng nghe vẫn là quyết định nghiệp vụ.

| Action được nghe | Toast/side effect có thể đúng | Rủi ro |
| --- | --- | --- |
| `saveClicked` | “Đang lưu…” nếu UX cần | Không được nói “Đã lưu” |
| `saveSucceeded` | “Đã lưu” nếu request còn hiệu lực | Response cũ có thể đến sau edit mới |
| `saveFailed` | “Lưu thất bại” nếu lỗi liên quan hiện tại | Lỗi request cũ gây nhiễu |
| `loadFailed` | Cảnh báo tải danh sách lỗi | Có thể trùng với inline error |
| `sessionExpired` | Hướng dẫn đăng nhập lại | Có thể chạy lặp nếu nhiều 401 cùng lúc |
| `courseSelected` | Tracking chọn khóa học | Có thể tracking mọi click trùng |

Một UI chỉ hiện thông báo **nổi** cho thất bại nghiêm trọng đôi khi tốt hơn toast thành công sau mọi lần autosave. Autosave phát nhiều `saveSucceeded` có thể gây “toast storm”.

### 8.1. Hạn chế thông báo trùng theo ý nghĩa

Có thể áp dụng một trong các chiến lược:

- Từ action success/failure đã được reducer guard theo request ID.
- Đưa vào state một `notificationVersion` hoặc `status` nếu cần thông báo đúng một lần mỗi trạng thái nghiệp vụ.
- Throttling/debouncing notification event **với ràng buộc UX rõ**; không xóa mất thông báo lỗi quan trọng.
- Dồn nhiều lỗi giống nhau theo `group key` hoặc `error code`, không log/hiện một toast cho mỗi request 401.
- Giữ một notification owner duy nhất.

`distinctUntilChanged` trên chuỗi message có thể bỏ một thông báo lặp **mà người dùng thực sự cần** sau lần thử mới. Nếu dedupe, hãy dùng khóa gồm **loại sự kiện + request/operation identity + cửa sổ thời gian phù hợp**, không chỉ so text.

### 8.2. Hiện toast không phải state bền vững

Nếu cần hiện `status='error'` cho tới khi retry thành công, đó là **state** và phải được reducer/feature giữ. Toast là một side effect tạm. Người dùng bỏ lỡ toast vẫn phải nhìn được tình trạng lỗi trong UI quan trọng.

## 9. Ngoại lệ đồng bộ trong `tap`: phải cô lập lỗi

Một callback `tap` có thể ném lỗi. Ví dụ thư viện toast có bug hoặc SDK chưa khởi tạo:

```ts
readonly risky$ = createEffect(
  () => this.actions$.pipe(
    ofType(DraftApiActions.saveFailed),
    tap(action => this.notifications.error(action.message))
  ),
  { dispatch: false }
);
```

Nếu `notifications.error` ném exception, lỗi đi vào **Observable chain**. NgRx có cơ chế xử lý lỗi Effect và có thể thử subscribe lại trong phạm vi giới hạn theo cấu hình, nhưng **không** nên dựa vào resubscribe để bảo đảm thông báo được phát đúng một lần hoặc mọi action đều không mất.

### 9.1. Tách lỗi UI khỏi action stream

Một cách an toàn cho service đồng bộ có thể ném lỗi:

```ts
readonly safeToast$ = createEffect(
  () => this.actions$.pipe(
    ofType(DraftApiActions.saveFailed),
    tap(({ message }) => {
      try {
        this.notifications.error(message);
      } catch (error) {
        // Logger là adapter được thiết kế không làm hỏng luồng.
        this.logger.warn('Không hiển thị được toast.', error);
      }
    })
  ),
  { dispatch: false }
);
```

`logger` ở đây là một logging port do ứng dụng cung cấp. Hợp đồng của port phải tránh ném exception tiếp làm Effect sập. Có thể dùng một method an toàn `recordNonFatal` thay vì truyền dữ liệu nhạy cảm vào log.

**Đừng** biến lỗi toast thành `saveFailed` mới: HTTP save có thể đã thành công; lỗi UI side effect không được giả làm lỗi nghiệp vụ lưu dữ liệu.

### 9.2. Vì sao `catchError` ngoài cùng chưa đủ?

```ts
// Cần thận trọng:
this.actions$.pipe(
  ofType(DraftApiActions.saveFailed),
  tap(() => dangerousToast()),
  catchError(() => EMPTY)
);
```

`EMPTY` tại outer `catchError` **kết thúc subscription pipeline** sau lỗi, khiến action sau có thể không được lắng nghe nữa. Trả `caught` để resubscribe cũng phải được thiết kế cẩn thận về side effect trùng, vòng lặp hoặc nguồn lỗi lặp lại.

Đối với thao tác đồng bộ trong `tap`, **try/catch tại callback** là ranh giới lỗi dễ hiểu. Với thao tác trả Promise/Observable, dùng **inner Observable** và `catchError` bên trong flattening operator (mục 10–11).

### 9.3. Khi nào được bỏ lỗi?

Không phải mọi lỗi side effect đều có thể im lặng bỏ:

- Toast trang trí không thành công: có thể ghi nonfatal và tiếp tục.
- Analytics tự nguyện: có thể bỏ nếu mạng lỗi, tùy chính sách.
- Điều hướng bắt buộc sau session hết hạn: phải có UX fallback đáng tin.
- Ghi nhật ký audit bắt buộc theo luật/hợp đồng: không được coi là telemetry tùy chọn, cần backend durable workflow.
- Thanh toán: bắt buộc state/error và idempotency, không “fire-and-forget”.

## 10. Promise trong Effect: `router.navigate` cần được theo dõi

`Router.navigate(...)` trả `Promise<boolean>`:

- `true`: điều hướng hoàn tất thành công.
- `false`: điều hướng không thành công/cancel theo ngữ nghĩa Router.
- Promise có thể reject nếu có lỗi điều hướng.

Nếu callback `tap` chỉ gọi `router.navigate` và bỏ Promise, lỗi bất đồng bộ có thể trở thành **unhandled rejection**. Cần chuyển Promise thành Observable để theo dõi.

### 10.1. Mẫu điều hướng không dispatch, bắt lỗi trong inner

Giả sử người dùng bấm “Đến màn hình chi tiết” và yêu cầu **không nhận click lặp khi điều hướng đang tiến hành**.

```ts
import { Injectable, inject } from '@angular/core';
import { Router } from '@angular/router';
import {
  Actions,
  createEffect,
  ofType
} from '@ngrx/effects';
import {
  EMPTY,
  catchError,
  defer,
  exhaustMap,
  from,
  ignoreElements,
  tap
} from 'rxjs';

import { CoursePageActions } from './course.actions';
import { NotificationService } from './notification.service';

@Injectable()
export class CourseNavigationEffects {
  private readonly actions$ = inject(Actions);
  private readonly router = inject(Router);
  private readonly notifications = inject(NotificationService);

  readonly openCourse$ = createEffect(
    () => this.actions$.pipe(
      ofType(CoursePageActions.openClicked),

      // Đang điều hướng thì bỏ click lặp.
      exhaustMap(({ id }) =>
        defer(() =>
          from(this.router.navigate(['/courses', id]))
        ).pipe(
          tap(navigated => {
            if (!navigated) {
              this.notifications.error(
                'Không thể mở khóa học.'
              );
            }
          }),
          catchError(() => {
            this.notifications.error(
              'Điều hướng thất bại.'
            );
            return EMPTY;
          }),

          // Không cần truyền boolean ra phía Effects runner.
          ignoreElements()
        )
      )
    ),
    { dispatch: false }
  );
}
```

### 10.2. Đọc chính sách đồng thời của ví dụ

`exhaustMap` bỏ event `openClicked` mới **trong lúc Promise điều hướng trước chưa settle**. Điều này phù hợp nếu người dùng bấm lặp cùng hành động.

Nhưng nếu người dùng bấm khóa học C101 rồi lập tức C202, **bỏ C202** có thể **không đúng UX**. Khi đó chọn:

- `switchMap` nếu chỉ muốn lắng nghe kết quả navigation mới nhất; lưu ý unsubscribe Promise **không bảo đảm điều hướng trước bị hủy**.
- `concatMap` nếu thật sự muốn xếp hàng mọi yêu cầu điều hướng (thường không cần).
- Một handler cục bộ/`RouterLink` trong component nếu điều hướng là hành vi UI đơn giản.
- Một state machine điều hướng có quy tắc hủy/ưu tiên rõ khi có nhiều nguồn.

**Không chọn operator vì tên quen thuộc; chọn theo việc có được phép bỏ, hủy hoặc xếp hàng event mới không.**

### 10.3. Vì sao `ignoreElements`?

Inner `from(Promise<boolean>)` phát một boolean khi Promise resolve. Với non-dispatch Effect, giá trị boolean **không được dispatch** vì đã có `dispatch: false`.

`ignoreElements()` biểu đạt thêm ý định: **đây là công việc chỉ cần hoàn tất, không cần phát dữ liệu ra output**. Nó vẫn chuyển tiếp lỗi nếu lỗi không được catch và vẫn hoàn tất khi inner hoàn tất.

`ignoreElements` **không thay cho `dispatch: false`**. Nếu metadata mặc định dispatch true, một stream không phát action có thể tránh redispatch nhưng sẽ làm ý nghĩa Effect mơ hồ và dễ sai nếu code đổi; khai báo `dispatch:false` là hợp đồng chính.

### 10.4. Xử lý failure của thông báo trong `catchError`

Ví dụ ở trên giả định `NotificationService.error` **không ném**. Nếu thư viện notification có thể ném, bọc nó bằng một adapter an toàn như mục 9, không để lỗi của UI side effect làm dừng toàn bộ Effect.

## 11. Non-dispatch Effect cho Promise hoặc Observable từ SDK

`tap` không subscribe một cold Observable và cũng không tự chờ Promise:

```ts
// SAI: nếu send$() trả Observable lạnh, không có subscribe.
tap(event => {
  this.analytics.send$(event); // chỉ tạo Observable
})
```

```ts
// CŨNG KHÔNG ĐỦ: bỏ qua rejection của Promise.
tap(event => {
  void this.analytics.send(event);
})
```

Thay vào đó, **flatten** công việc bất đồng bộ vào Effect, bắt lỗi từng event và định nghĩa concurrency.

### 11.1. Analytics không cần cập nhật Store

Ví dụ SDK của ứng dụng trả Observable hoàn tất sau khi gửi event:

```ts
import {
  EMPTY,
  catchError,
  ignoreElements,
  mergeMap,
  timeout
} from 'rxjs';

readonly sendAnalytics$ = createEffect(
  () => this.actions$.pipe(
    ofType(CoursesPageActions.courseSelected),

    // Tối đa ba lần gửi telemetry đồng thời.
    mergeMap(({ id }) =>
      this.analytics.send$({
        eventName: 'course_selected',
        courseId: id
      }).pipe(
        // SDK phải trả finite Observable; có timeout phòng treo.
        timeout({ first: 4000 }),
        catchError(error => {
          this.logger.recordNonFatal(
            'Telemetry không gửi được.',
            error
          );
          return EMPTY;
        }),
        ignoreElements()
      ),
      3
    )
  ),
  { dispatch: false }
);
```

Các interface `analytics.send$` và `logger.recordNonFatal` là port do ứng dụng cung cấp. `send$` được giả định **hoàn tất** sau khi gửi hoặc lỗi; nếu nó là stream dài hạn, cần thiết kế riêng để đóng subscription.

### 11.2. Vì sao `mergeMap(..., 3)`?

Analytics event độc lập có thể gửi song song; giới hạn concurrency 3 tránh quá nhiều request cùng lúc. Nhưng:

- Nếu event phải **theo thứ tự**, dùng `concatMap` với timeout/error policy.
- Nếu chỉ lấy event gần nhất, `switchMap` có thể phù hợp nhưng có thể bỏ telemetry quan trọng.
- Nếu không muốn nhận nhiều lệnh lặp trong lúc đang gửi, `exhaustMap` có thể làm mất event hợp lệ.
- Nếu sau logout phải hủy/không gửi telemetry private, cần kiểm soát scope/consent, không chỉ giới hạn concurrency.

### 11.3. `timeout({ first })` không phải bảo đảm thành công

Timeout chỉ đặt ranh giới **chờ emission đầu tiên**; nó có thể kết thúc một request/client subscription, nhưng không đảm bảo server/SDK chưa nhận event. Nếu operation trả Observable có nhiều emission, phải xác định khi nào được xem là hoàn tất và có cần `take(1)`, `last` hoặc contract đơn-emission. Không dùng timeout một cách mù quáng cho tác vụ cần xác nhận bền vững.

### 11.4. Promise có thể không hủy được

Với:

```ts
mergeMap(event =>
  from(this.analytics.send(event))
)
```

unsubscribe khỏi Observable chuyển từ Promise thường chỉ dừng **quan sát kết quả**; Promise/SDK action có thể tiếp tục. Không quảng cáo `switchMap` là “undo telemetry” hoặc “rollback navigation”.

### 11.5. `ignoreElements` cho công việc không phát action

`ignoreElements` thích hợp khi bản thân completion/error đã đủ, còn output value không có ý nghĩa cho action stream. Bạn vẫn phải giữ `catchError` trong **inner** để một lần gửi thất bại không làm chết non-dispatch Effect của các action sau.

## 12. Kiểm soát analytics consent và dữ liệu nhạy cảm

“Không dispatch” không có nghĩa tác vụ ngoài Store được phép gửi mọi dữ liệu. Telemetry phải theo chính sách bảo mật, đồng ý của người dùng và tối thiểu hóa dữ liệu.

### 12.1. Đọc consent tại thời điểm action đến

```ts
import { concatLatestFrom } from '@ngrx/operators';
import { filter, tap } from 'rxjs';

readonly trackSelected$ = createEffect(
  () => this.actions$.pipe(
    ofType(CoursesPageActions.courseSelected),

    concatLatestFrom(() =>
      this.store.select(selectAnalyticsAllowed)
    ),

    filter(([, allowed]) => allowed),

    tap(([action]) =>
      this.analytics.track('course_selected', {
        courseId: action.id
      })
    )
  ),
  { dispatch: false }
);
```

`selectAnalyticsAllowed` là selector của một state consent/permission được quản lý rõ. Mẫu này phù hợp với một API `analytics.track` **đồng bộ, có adapter xử lý lỗi**. Nếu gửi qua Promise/Observable, dùng flattening như mục 11.

### 12.2. Khi consent bị thu hồi trong lúc gửi

Kiểm tra consent lúc bắt đầu **không tự hủy** telemetry đã gửi hoặc một Promise đang chạy. Nếu nghĩa vụ pháp lý/sản phẩm yêu cầu ngừng gửi ngay khi consent đổi:

- Tách luồng theo consent và áp dụng cancellation nếu transport hỗ trợ.
- Không queue lại sự kiện của người đã thu hồi consent.
- Xóa event pending chưa được gửi theo quy tắc.
- Định nghĩa retention/privacy và dữ liệu nào đã rời thiết bị.
- Không suy ra backend sẽ xóa event chỉ vì client unsubscribed.

### 12.3. Nguyên tắc dữ liệu tối thiểu

Nên ưu tiên:

```ts
{ eventName: 'course_selected', courseId: 'C101' }
```

Không tự gửi toàn bộ:

```ts
{
  email: user.email,
  token: accessToken,
  privateForm: form.getRawValue()
}
```

Ngay cả ID cũng có thể nhạy cảm tùy domain. Kiểm tra chính sách tracking, tránh token/secret và không lưu thông tin cá nhân trong action history/devtools nếu không thật sự cần.

### 12.4. Không coi client analytics là hệ thống audit bền vững

Browser có thể mất mạng, đóng tab, crash hoặc tắt tracking. Effect không dispatch **không bảo đảm exactly-once delivery**. Nếu nghiệp vụ cần audit có thể kiểm chứng, ghi nhận tại backend theo transaction/outbox/idempotency tương ứng, không lấy toast/analytics client làm bằng chứng pháp lý.

## 13. Hạn chế side effect trùng khi Effect được đăng ký nhiều lần

Một class Effect có thể có nhiều instance nếu ứng dụng đăng ký nó ở nhiều injector. Khi hai instance lắng nghe cùng Actions stream, một action phát hai notification.

### 13.1. Triệu chứng

```text
User click "Lưu"
    ↓
HTTP save trả 200
    ↓
saveSucceeded dispatch một lần
    ↓
Toast "Đã lưu" xuất hiện hai lần
```

Không nhất thiết là reducer chạy hai lần. Có thể:

- `DraftUiEffects` đăng ký trong root **và** feature route.
- Component cũng gọi trực tiếp `notifications.success` và Effect gọi lại.
- Hai Effect khác nhau đều lắng nghe cùng action success.
- Hai lần save được dispatch ngoài ý muốn.
- Một analytics SDK đã có listener riêng ngoài NgRx.

### 13.2. Cách giải quyết

1. Xác định **một owner** cho mỗi notification/analytics workflow.
2. Tìm nơi `provideEffects(DraftUiEffects)` hoặc `EffectsModule.forFeature` được đăng ký; giữ đúng một vị trí trong phạm vi mong muốn.
3. Dùng Action/Effect logging có kiểm soát để xác định **số action** và **số instances**.
4. Nếu component cũng hiện notification, bỏ một trong hai, không “chữa” bằng `distinctUntilChanged(message)` vô điều kiện.
5. Với side effect cần thực sự idempotent, thêm **operation identity**; đừng phụ thuộc vào “mình thấy cùng string” để chống trùng.

### 13.3. OnInitEffects không thay lifecycle policy

NgRx hỗ trợ những lifecycle interface đặc thù như `OnInitEffects` trong các phiên bản phù hợp. Chúng cho phép một Effect phát action khởi tạo khi đăng ký, **không** bảo đảm một class tự có đúng một instance trong toàn app và không thay việc quản lý route/provider.

Nếu cần chạy thao tác **chỉ một lần cho cả ứng dụng**, đặt owner ở root một lần hoặc thiết kế idempotency ở tầng nghiệp vụ; đừng dựa vào registration trùng rồi hy vọng tác vụ chỉ xảy ra một lần.

## 14. Xác định phạm vi: Effect, component hay service?

Một cách ra quyết định:

| Câu hỏi | Gợi ý |
| --- | --- |
| Side effect gắn với **action nghiệp vụ** ở nhiều màn hình? | NgRx Effect có thể là owner |
| Chỉ thuộc một component đang hiển thị? | Component, directive hoặc local service |
| Cần biết DOM element/ViewChild? | Component/directive; Effect không nên chạm DOM |
| Chỉ tính giá trị từ state hiện có? | `createSelector` hoặc `computed`, không side effect |
| Gửi HTTP và phải lưu kết quả vào Store? | Dispatching Effect |
| Gửi telemetry không cần state? | Non-dispatch Effect hoặc analytics service |
| Điều hướng từ một nút/link đơn giản? | `RouterLink` / handler UI |
| Điều hướng sau logout/sessionExpired từ nhiều nguồn? | Non-dispatch Effect có thể hợp lý |
| Cần theo dõi request success/failure bền? | Action kết quả + reducer; không fire-and-forget |
| Có request đang chạy khi người dùng đổi input? | RxJS flattening và cancellation policy rõ |

### 14.1. Không lạm dụng Effect cho mọi thao tác UI

```ts
// Thường không cần NgRx action + Effect:
readonly detailsOpen = signal(false);

openDetails(): void {
  this.detailsOpen.set(true);
}
```

Một modal local được bật bằng Signal có owner đơn giản hơn:

```text
click → local signal → template
```

so với:

```text
click → dispatch(action) → Effect → service → DOM
```

chỉ để bật modal.

### 14.2. Đừng dùng `effect` của Angular Signals như bản thay thế tự động

Angular `effect(() => ...)` có mục đích và lifecycle khác NgRx Effects. Dùng Angular effect để đồng bộ một API bên ngoài theo Signal đôi khi đúng, nhưng không tự có `ofType`, action semantics, HTTP concurrency hay error policy như RxJS pipeline.

Một `computed` vẫn phải **thuần**. Không biến nó thành nơi gọi notification hoặc subscribe HTTP. Chọn owner theo sự kiện nguồn và vòng đời thao tác.

## 15. Mẫu logout và điều hướng được điều phối

Sau khi session hết hạn, nhiều HTTP có thể trả 401 cùng thời điểm. Nếu mỗi Effect riêng đều điều hướng/tạo toast, người dùng có thể thấy nhiều thông báo.

### 15.1. Một action session duy nhất

```ts
export const SessionActions = createActionGroup({
  source: 'Session',
  events: {
    Expired: emptyProps()
  }
});
```

Với ranh giới này, nguồn HTTP/interceptor có thể cần cơ chế **gộp sự kiện hết hạn**. Reducer session phản ánh trạng thái hết hạn, còn Effect navigation có thể lắng nghe action `expired`.

### 15.2. Non-dispatch Effect chỉ xử lý thao tác phụ

```ts
readonly redirectAfterExpired$ = createEffect(
  () => this.actions$.pipe(
    ofType(SessionActions.expired),
    exhaustMap(() =>
      defer(() =>
        from(this.router.navigate(['/sign-in']))
      ).pipe(
        catchError(error => {
          this.logger.recordNonFatal(
            'Điều hướng sau hết phiên thất bại.',
            error
          );
          return EMPTY;
        }),
        ignoreElements()
      )
    )
  ),
  { dispatch: false }
);
```

Giả định `logger.recordNonFatal` là adapter an toàn. Ví dụ ngăn điều hướng trùng **khi Promise trước chưa settle**, nhưng nếu có nhiều `expired` sau khi lần đầu settle, navigation có thể chạy lại. Nếu yêu cầu chỉ một lần mỗi session, hãy dùng **session generation/state guard** hoặc idempotency ở owner session.

### 15.3. Reset dữ liệu riêng tư là trách nhiệm khác

Non-dispatch navigation Effect **không** thay reducer action reset session hoặc chính sách clear private server cache. Nếu người dùng A logout rồi B login trên cùng tab, cần xóa data private A, hủy request A còn chờ và cô lập identity trong query cache. Không chỉ điều hướng là đã an toàn.

## 16. Non-dispatch Effect với side effect bất đồng bộ: bảng chọn operator

| Operator | Khi action mới xuất hiện lúc inner còn chạy | Phù hợp với side effect nào? | Nguy cơ |
| --- | --- | --- | --- |
| `concatMap` | Xếp hàng, chạy tuần tự | Gửi event cần giữ thứ tự, xử lý file job theo thứ tự | Queue dài, phải có timeout/lỗi policy |
| `mergeMap` | Chạy song song, có thể giới hạn | Telemetry độc lập, upload độc lập | Có thể hoàn tất đảo thứ tự |
| `switchMap` | Unsubscribe inner cũ, giữ kết quả mới nhất | Preview/đọc dữ liệu phụ mới nhất | Không rollback Promise/HTTP mutation |
| `exhaustMap` | Bỏ event mới khi inner đang bận | Chống click lặp điều hướng/submit | Có thể mất event mới có ý nghĩa |
| `tap` | Không quản lý inner | Side effect **đồng bộ** trả void | Không chờ Promise/Observable |
| `ignoreElements` | Bỏ các emission giá trị | Chỉ cần completion/error | Không thay flattening hoặc dispatch metadata |

### 16.1. Không gộp nghiệp vụ chỉ bằng chọn operator

Đối với action `orderPaid`:

- Nếu muốn gửi analytics tùy chọn, non-dispatch Effect có thể nhận action.
- Nếu cần ghi biên nhận bền vững, đó là một nghiệp vụ mới cần trạng thái/ack từ backend.
- Nếu cần cập nhật tài khoản người dùng, reducer/action tương ứng phải được mô hình hóa.
- Nếu chỉ cần toast sau khi thanh toán được server xác nhận, non-dispatch Effect phù hợp.

Một action không nên chứa **nhiều tác vụ side effect không liên quan** mà không có ranh giới lỗi riêng; nếu notification lỗi không nên làm telemetry dừng, hãy tách Effect hoặc isolate lỗi từng inner.

### 16.2. Đừng vô tình serialize mọi tác vụ ở root

Một `concatMap` duy nhất lắng nghe mọi analytics của app có thể biến một request treo thành nút nghẽn cho toàn bộ telemetry. Đặt concurrency theo **phạm vi nghiệp vụ** và thêm deadline/timeout hợp lý.

## 17. Kiểm thử non-dispatch Effect bằng `provideMockActions`

NgRx cho phép inject một stream Actions giả. Với effect chỉ gọi service đồng bộ và không phụ thuộc Store, test dễ thực hiện bằng `Subject<Action>` và Jasmine spy.

Đầu tiên, xét một Effect đơn giản phục vụ lỗi tải danh sách:

```ts
import { Injectable, inject } from '@angular/core';
import {
  Actions,
  createEffect,
  ofType
} from '@ngrx/effects';
import { tap } from 'rxjs';

@Injectable()
export class CoursesNotificationEffects {
  private readonly actions$ = inject(Actions);
  private readonly notifications = inject(NotificationService);

  readonly showLoadError$ = createEffect(
    () => this.actions$.pipe(
      ofType(CoursesApiActions.loadFailed),
      tap(() => this.notifications.error(
        'Không tải được danh sách khóa học.'
      ))
    ),
    { dispatch: false }
  );
}
```

### 17.1. Test chỉ đúng action mới kích hoạt toast

```ts
import { TestBed } from '@angular/core/testing';
import { Action } from '@ngrx/store';
import { provideMockActions } from '@ngrx/effects/testing';
import { Subject } from 'rxjs';

describe('CoursesNotificationEffects', () => {
  let actions$: Subject<Action>;
  let notifications: jasmine.SpyObj<NotificationService>;
  let effects: CoursesNotificationEffects;

  beforeEach(() => {
    actions$ = new Subject<Action>();
    notifications = jasmine.createSpyObj(
      'NotificationService',
      ['success', 'error']
    );

    TestBed.configureTestingModule({
      providers: [
        CoursesNotificationEffects,
        provideMockActions(() => actions$),
        {
          provide: NotificationService,
          useValue: notifications
        }
      ]
    });

    effects = TestBed.inject(CoursesNotificationEffects);
  });

  afterEach(() => {
    actions$.complete();
  });

  it('hiện toast cho loadFailed nhưng không cho loadSucceeded', () => {
    const sub = effects.showLoadError$.subscribe();

    actions$.next(CoursesApiActions.loadSucceeded({
      courses: []
    }));

    expect(notifications.error).not.toHaveBeenCalled();

    actions$.next(CoursesApiActions.loadFailed({
      message: 'HTTP 503'
    }));

    expect(notifications.error)
      .toHaveBeenCalledOnceWith(
        'Không tải được danh sách khóa học.'
      );

    sub.unsubscribe();
  });
});
```

**Quan trọng:** trong unit test, chúng ta **subscribe trực tiếp** vào Observable của Effect để nó chạy. Đây không phải Effects runner production; vì thế test spy ở đây xác minh logic `ofType/tap`, chưa tự chứng minh rằng metadata `dispatch:false` đã được NgRx runtime tôn trọng.

### 17.2. Kiểm thử metadata dispatch

Có thể dùng `getEffectsMetadata` từ `@ngrx/effects` trong một unit test:

```ts
import { getEffectsMetadata } from '@ngrx/effects';

it('khai báo effect không dispatch', () => {
  const metadata = getEffectsMetadata(effects);

  expect(metadata.showLoadError$.dispatch).toBeFalse();
});
```

Test này kiểm tra **hợp đồng metadata**; nó không đo số lần toast hoặc sự phù hợp của nghiệp vụ.

### 17.3. Vì sao không nhất thiết dùng marble test?

Với side effect đồng bộ trả `void`, một `Subject<Action>` và spy thường đủ để khẳng định:

- Action nào kích hoạt.
- Thao tác nào được gọi.
- Gọi bao nhiêu lần.
- Luồng có còn nhận action tiếp theo không.

Marble test có ích khi logic có **debounce, delay, retry, concurrency, cancellation** hoặc các khoảng thời gian ảo cần kiểm tra. Không dùng marble chỉ để tăng độ phức tạp cho một `tap` đơn giản.

## 18. Test non-dispatch Effect có guard trạng thái

Effect `DraftUiEffects` trong mục 6 dùng `concatLatestFrom` với selector nên test cần mock Store.

### 18.1. Chuẩn bị state fixture

```ts
import {
  provideMockStore,
  MockStore
} from '@ngrx/store/testing';

const currentSavedState: DraftState = {
  activeDraftId: 'D42',
  activeRequestId: null,
  status: 'saved',
  lastSettledRequestId: 'r2',
  savedAtIso: '2026-12-16T08:00:00Z',
  error: null
};
```

### 18.2. Test kết quả cũ không hiện thông báo

```ts
describe('DraftUiEffects request guard', () => {
  let actions$: Subject<Action>;
  let store: MockStore;
  let effects: DraftUiEffects;
  let notifications: jasmine.SpyObj<NotificationService>;

  beforeEach(() => {
    actions$ = new Subject<Action>();
    notifications = jasmine.createSpyObj(
      'NotificationService',
      ['success', 'error']
    );

    TestBed.configureTestingModule({
      providers: [
        DraftUiEffects,
        provideMockActions(() => actions$),
        provideMockStore({
          selectors: [
            {
              selector: draftFeature.selectDraftState,
              value: currentSavedState
            }
          ]
        }),
        {
          provide: NotificationService,
          useValue: notifications
        }
      ]
    });

    store = TestBed.inject(MockStore);
    effects = TestBed.inject(DraftUiEffects);
  });

  afterEach(() => {
    actions$.complete();
  });

  it('không hiện saved cho request r1 khi state xác nhận r2', () => {
    const sub = effects.showSaveSuccess$.subscribe();

    actions$.next(DraftApiActions.saveSucceeded({
      draftId: 'D42',
      requestId: 'r1',
      savedAtIso: '2026-12-16T07:59:00Z'
    }));

    expect(notifications.success).not.toHaveBeenCalled();

    actions$.next(DraftApiActions.saveSucceeded({
      draftId: 'D42',
      requestId: 'r2',
      savedAtIso: '2026-12-16T08:00:00Z'
    }));

    expect(notifications.success).toHaveBeenCalledOnceWith(
      'Đã lưu bản nháp hiện tại.'
    );

    sub.unsubscribe();
  });
});
```

Trong test này, selector được mock trả `currentSavedState` của request r2. Nếu reducer không có guard và action r1 cũ đã bị ghi đè vào state trước, non-dispatch Effect **không tự sửa được dữ liệu sai**; phải kiểm thử reducer song song.

### 18.3. Test lỗi không làm Effect mất subscription

Với adapter notification đồng bộ có thể ném, test bản `safeToast$` ở mục 9:

1. Spy `notifications.error` được cấu hình ném lỗi ở lần gọi đầu.
2. Dispatch hai action `saveFailed` liên tiếp qua `Subject`.
3. Assert logger ghi lỗi nonfatal ở lần đầu.
4. Assert action thứ hai vẫn được xử lý.
5. Test không cần HTTP hoặc browser.

Nếu test bản không có try/catch, subscription trực tiếp có thể kết thúc khi throw; đó là **hành vi cần được phát hiện**, không nên chỉ dựa vào cơ chế auto-resubscribe runtime để test “xanh”.

## 19. Test tích hợp: reducer + dispatching Effect + non-dispatch Effect

Unit test notification không chứng minh toàn bộ chuỗi đã được nối đúng. Test tích hợp có thể cung cấp Store, feature reducer, cả hai Effects, HttpClient testing và spy notification.

### 19.1. TestBed cung cấp đúng provider

```ts
import { TestBed } from '@angular/core/testing';
import {
  Store,
  provideStore,
  provideState
} from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';

describe('Draft Effects integration', () => {
  let store: Store;
  let httpMock: HttpTestingController;
  let notifications: jasmine.SpyObj<NotificationService>;

  beforeEach(() => {
    notifications = jasmine.createSpyObj(
      'NotificationService',
      ['success', 'error']
    );

    TestBed.configureTestingModule({
      providers: [
        provideStore(),
        provideState(draftFeature),
        provideEffects(DraftEffects, DraftUiEffects),
        provideHttpClient(),
        provideHttpClientTesting(),
        {
          provide: NotificationService,
          useValue: notifications
        }
      ]
    });

    store = TestBed.inject(Store);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify({ ignoreCancelled: true });
  });

  it('saveSucceeded cập nhật Store và chỉ hiện một toast', () => {
    store.dispatch(DraftPageActions.saveClicked({
      draftId: 'D42',
      requestId: 'r1',
      payload: {
        title: 'Signals và RxJS',
        notes: 'Bản nháp của khóa học'
      }
    }));

    const request = httpMock.expectOne(
      '/api/drafts/D42'
    );

    expect(request.request.method).toBe('PUT');
    expect(request.request.body.title)
      .toBe('Signals và RxJS');

    request.flush({
      savedAtIso: '2026-12-16T08:00:00Z'
    });

    const state = store.selectSignal(
      draftFeature.selectDraftState
    );

    expect(state().status).toBe('saved');
    expect(state().lastSettledRequestId).toBe('r1');

    expect(notifications.success).toHaveBeenCalledOnceWith(
      'Đã lưu bản nháp hiện tại.'
    );

    expect(notifications.error).not.toHaveBeenCalled();
  });
});
```

Test này thể hiện một chuỗi:

```text
saveClicked → HTTP PUT → saveSucceeded → reducer saved
                                  └── non-dispatch toast
```

Nếu trong phiên bản NgRx/Angular hoặc runner của dự án, Effects được kích hoạt theo scheduling khác, test cần flush scheduler/microtask phù hợp. **Không** thêm `setTimeout(1000)` trong production/test để “chữa” race do chưa hiểu thứ tự khởi tạo.

### 19.2. Test sau lỗi còn hoạt động

Thêm test:

```ts
it('sau HTTP 503 vẫn xử lý lần save tiếp theo', () => {
  store.dispatch(DraftPageActions.saveClicked({
    draftId: 'D42',
    requestId: 'r1',
    payload: { title: 'Bản 1', notes: '' }
  }));

  httpMock.expectOne('/api/drafts/D42').flush(
    'Service Unavailable',
    {
      status: 503,
      statusText: 'Service Unavailable'
    }
  );

  const state = store.selectSignal(
    draftFeature.selectDraftState
  );

  expect(state().status).toBe('error');
  expect(notifications.error).toHaveBeenCalledTimes(1);

  store.dispatch(DraftPageActions.saveClicked({
    draftId: 'D42',
    requestId: 'r2',
    payload: { title: 'Bản 2', notes: '' }
  }));

  httpMock.expectOne('/api/drafts/D42').flush({
    savedAtIso: '2026-12-16T08:01:00Z'
  });

  expect(state().status).toBe('saved');
  expect(state().lastSettledRequestId).toBe('r2');
  expect(notifications.success).toHaveBeenCalledTimes(1);
});
```

Kết quả quan trọng: HTTP lỗi được chuyển thành `saveFailed` trong **inner catchError**, nên `DraftEffects.save$` còn sống để nhận action r2.

### 19.3. Test non-dispatch không tạo action lặp

Ngoài metadata test, có thể dùng `spyOn(store, 'dispatch').and.callThrough()` trong test tích hợp với non-dispatch Effect **chỉ nghe action**, dispatch **một action từ test** và kiểm tra không có lần dispatch thêm do notification.

Nhưng cần phân biệt:

- NgRx Effects runner dispatch qua cơ chế nội bộ, không nhất thiết gọi method `store.dispatch` theo cách spy bạn dự kiến.
- Test metadata `dispatch:false` có ý nghĩa trực tiếp và ít brittle hơn.
- Test kết quả UI/service spy xác minh hành vi side effect.
- Nếu cần phát hiện vòng lặp toàn hệ thống, có thể quan sát Actions stream với giới hạn số event và teardown trong test integration.

Không coi một spy `Store.dispatch` là bằng chứng duy nhất rằng hệ Effects không redispatch.

## 20. Sự khác nhau giữa non-dispatch Effect và `tap` trong dispatching Effect

Một Effect có dispatch cũng có thể dùng `tap`:

```ts
readonly save$ = createEffect(() =>
  this.actions$.pipe(
    ofType(DraftPageActions.saveClicked),
    concatMap(action =>
      this.api.save(action.draftId, action.payload).pipe(
        tap(() => this.logger.debug('Save HTTP completed.')),
        map(response =>
          DraftApiActions.saveSucceeded({
            draftId: action.draftId,
            requestId: action.requestId,
            savedAtIso: response.savedAtIso
          })
        ),
        catchError(() =>
          of(DraftApiActions.saveFailed({
            draftId: action.draftId,
            requestId: action.requestId,
            message: 'Không lưu được.'
          }))
        )
      )
    )
  )
);
```

Mẫu này có thể đúng cho logging rất gần HTTP, nhưng có hai điểm cần cân nhắc:

1. **Nếu `tap` ném lỗi**, `catchError` bên trong có thể biến “logger lỗi” thành `saveFailed` dù HTTP thật đã hoàn tất. Đây là hiểu sai nghiệp vụ.
2. Notification phụ thuộc vào **action đã được reducer chấp nhận** có thể cần một Effect riêng nghe `saveSucceeded` và guard state, thay vì chạy ngay khi HTTP vừa trả.

Tách thành non-dispatch Effect là hữu ích khi side effect là **một reaction độc lập với action kết quả**, có trách nhiệm lỗi/lifecycle riêng.

### 20.1. Khi nào không cần tách?

Nếu việc gọi một adapter đồng bộ, an toàn và gần logic thực hiện là một chi tiết nhỏ, chưa chắc cần một class Effect thứ hai. Quan trọng là:

- Side effect không phá luồng HTTP nghiệp vụ.
- Không tạo subscription ngoài scope.
- Không làm reducer mất tính thuần.
- Có test/error handling thích hợp.

Thiết kế tốt không đồng nghĩa luôn phải có **mỗi toast một Effect riêng**; nhóm các trách nhiệm có cùng owner và lifecycle một cách hợp lý.

## 21. Những lỗi thường gặp

### 21.1. Quên `{ dispatch: false }`

`tap` vẫn để action gốc đi qua, Effects runner có thể dispatch lại action đó vô hạn. Khai báo non-dispatch metadata tường minh.

### 21.2. Dùng `map` trả `undefined` để giả vờ không dispatch

Effect mặc định có dispatch cần action hợp lệ. Không tạo output vô nghĩa; dùng `dispatch:false`.

### 21.3. Gọi `http.get(...).subscribe()` bên trong `tap`

Subscription con không thuộc flattening pipeline, khó teardown và không có policy hủy/lỗi rõ. Dùng `switchMap/concatMap/mergeMap/exhaustMap`.

### 21.4. Bỏ Promise từ `router.navigate`

Không bắt Promise rejection; UI có thể không biết navigation thất bại. Dùng `defer(() => from(...))` rồi `catchError` tại inner nếu cần quản lý kết quả.

### 21.5. Đặt `catchError(() => EMPTY)` ngoài toàn Actions stream

Sau lỗi, outer Observable có thể complete và không còn nhận action mới. Bắt lỗi tại inner hoặc cô lập callback sync bằng try/catch.

### 21.6. Cho notification failure biến thành HTTP failure

Nếu toast/analytics lỗi sau khi server đã commit, đừng phát `saveFailed` giả. Side effect trang trí không thay đổi kết quả nghiệp vụ.

### 21.7. Dùng action `saveClicked` để hiện “Đã lưu”

Action click chỉ nói người dùng yêu cầu lưu. Chỉ hiện thành công khi có kết quả server được chấp nhận.

### 21.8. Không guard request cũ

Success S1 tới sau khi S2 đã yêu cầu có thể khiến toast “Đã lưu” quá sớm. Đối chiếu ID/revision/state hiện hành.

### 21.9. Đăng ký cùng Effect hai lần

Một action có thể tạo hai toast hoặc hai telemetry request. Xác định provider owner và tránh root + route trùng.

### 21.10. Gọi SDK analytics khi người dùng chưa consent

`dispatch:false` không làm telemetry tự hợp lệ. Lọc theo consent/identity, tối thiểu hóa dữ liệu và tuân thủ quyền riêng tư.

### 21.11. Dùng `switchMap` cho mutation vì “chỉ cần mới nhất”

Unsubscribe client không bảo đảm server rollback PUT/POST. Chọn concurrency theo nghiệp vụ và server version/idempotency.

### 21.12. Lạm dụng Effect thay local Signal hoặc `RouterLink`

Không cần action+Effect cho một tab local hoặc link điều hướng bình thường. Giữ owner nhỏ nhất có thể.

### 21.13. Gửi event bắt buộc bằng fire-and-forget

Audit, thanh toán hoặc save quan trọng cần ack/state và idempotency; non-dispatch client side effect không bảo đảm exactly once.

### 21.14. Test chỉ kiểm tra toast được gọi

Cần kiểm tra đúng action, đúng request hiện hành, không dispatch, lỗi không làm chết luồng, registration duy nhất và không rò dữ liệu giữa user scope.

### 21.15. Tưởng `ignoreElements` thay được metadata `dispatch:false`

`ignoreElements` chỉ điều khiển emissions trong Observable; `dispatch:false` biểu đạt hợp đồng với NgRx Effects runner. Dùng cả hai khi cần và hiểu rõ mục đích.

## 22. Bài tập thực hành

Bạn xây màn hình **biên tập bản nháp khóa học** với NgRx Store và Effects. Backend giả hỗ trợ `PUT /api/drafts/:id`. Các dữ kiện dưới đây **chỉ phục vụ bài học**, không yêu cầu API thật.

### 22.1. Dữ liệu khởi đầu

```ts
const draftId = 'D42';

const payloadV1 = {
  title: 'Angular Signals',
  notes: 'Bản 1'
};

const payloadV2 = {
  title: 'Angular Signals và RxJS',
  notes: 'Bản 2'
};
```

Hai action `saveClicked` được dispatch theo thứ tự:

| Mốc | Action | Request ID | Ý nghĩa |
| --- | --- | --- | --- |
| T1 | `saveClicked(D42, payloadV1)` | `r1` | Yêu cầu lưu bản 1 |
| T2 | `saveClicked(D42, payloadV2)` | `r2` | Yêu cầu lưu bản 2 |
| T3 | HTTP r1 trả thành công | `r1` | Chưa chứng minh bản 2 đã lưu |
| T4 | HTTP r2 trả thành công | `r2` | Bản hiện hành đã được xác nhận |

Giả định một hàng đợi `concatMap`, HTTP r2 **chưa bắt đầu trước khi r1 hoàn tất**.

### 22.2. Ca A — notification có guard

Yêu cầu:

1. Reducer lưu `activeRequestId='r2'` ngay khi action thứ hai được dispatch.
2. HTTP r1 thành công tạo `saveSucceeded(r1)` nhưng reducer bỏ qua kết quả cho current UI.
3. Non-dispatch Effect **không** hiện “Đã lưu” cho r1.
4. HTTP r2 thành công tạo `saveSucceeded(r2)`; reducer chuyển sang `saved`.
5. Non-dispatch Effect hiện **đúng một** toast “Đã lưu bản nháp hiện tại”.

**Không** thêm một action `toastShown` nếu sản phẩm chỉ cần hiển thị toast.

### 22.3. Ca B — HTTP lỗi, không làm chết Effect

Một ca **độc lập**:

1. `saveClicked(D42,r1,payloadV1)`.
2. HTTP r1 trả `503 Service Unavailable`.
3. `DraftEffects` phát `saveFailed(r1)`; reducer `status='error'`.
4. `DraftUiEffects` chỉ hiện một toast lỗi.
5. Người dùng bấm lưu lại, tạo `saveClicked(D42,r2,payloadV2)`.
6. HTTP r2 trả thành công; reducer `status='saved'`, toast thành công.

Yêu cầu: `catchError` phải nằm trong inner HTTP để stream save còn hoạt động. Không thay lỗi nghiệp vụ bằng lỗi của toast.

### 22.4. Ca C — chọn khóa học và analytics consent

Một ca **độc lập** với bản nháp:

- Có action `courseSelected({id:'C101'})`.
- Khi consent analytics là `false`, không gọi SDK.
- Sau khi consent là `true`, action `courseSelected({id:'C202'})` được tracking đúng một lần.
- Nếu SDK trả cold Observable, test phải chứng minh nó được subscribe qua flattening operator; `tap(() => sdk.send$())` không đủ.
- Không gửi token/email hoặc toàn bộ dữ liệu form vào event.

### 22.5. Ca D — điều hướng Promise

Một ca **độc lập**:

1. Action `openClicked({id:'C101'})`.
2. Router mock trả `Promise.resolve(true)`.
3. Non-dispatch Effect theo dõi completion.
4. Action tiếp theo tạo Promise bị reject.
5. Effect bắt lỗi trong inner và vẫn có thể nhận action thứ ba.

Yêu cầu: không tạo unhandled Promise rejection, không dispatch giá trị boolean điều hướng và không để một lỗi làm chết toàn bộ stream.

### 22.6. Ca E — registration và vòng đời

1. Ứng dụng có root `provideStore()` và `provideEffects()`.
2. Route Drafts đăng ký `provideState(draftFeature)` và `provideEffects(DraftEffects,DraftUiEffects)`.
3. Chỉ một owner có quyền hiển thị notification cho action save kết quả.
4. Thử cố tình đăng ký `DraftUiEffects` thêm ở root trong nhánh thử nghiệm.
5. Quan sát hiện tượng toast trùng, rồi loại bỏ registration thừa.

Yêu cầu bổ sung: mô tả vì sao việc điều hướng khỏi route không mặc định là một cam kết “state đã reset và không còn action nào xử lý”.

### 22.7. Yêu cầu hiện thực

1. Định nghĩa typed `DraftPayload`, `DraftState` và action `saveClicked/saveSucceeded/saveFailed` có `requestId`.
2. Viết reducer thuần cập nhật `saving/saved/error` và guard result theo `requestId/draftId`.
3. Viết **dispatching Effect** lưu qua HTTP với `concatMap`, inner `catchError`.
4. Viết **non-dispatch Effect** cho toast với `tap`, `{dispatch:false}`.
5. Đọc state hiện hành bằng `concatLatestFrom`, bỏ thông báo của request lỗi thời.
6. Viết Effect analytics có `filter(consent)` và xử lý async completion/error nếu SDK trả Observable.
7. Viết Effect navigation dùng `from/defer` và catch rejection, không phát action.
8. Đăng ký provider đúng scope; tránh duplicate effects.
9. Viết unit test dùng `provideMockActions` và spy service, thêm test metadata `getEffectsMetadata`.
10. Viết test tích hợp `HttpTestingController` để kiểm tra reducer và toast sau `PUT`.
11. Giải thích vì sao không được dùng Effect không dispatch để thanh toán hoặc lưu quan trọng mà không có action kết quả/ack.
12. Trình bày cách bảo vệ dữ liệu cá nhân trong analytics và trạng thái sau logout.

### 22.8. Tự đối chiếu

| Ca | Hành vi đúng | Điểm kiểm chứng |
| --- | --- | --- |
| A | Chỉ toast sau r2 | Guard theo request ID và state đã được reducer xác nhận |
| B | HTTP 503 tạo error, lần r2 tiếp theo còn hoạt động | Inner `catchError` + action kết quả |
| C | Consent false: không track; true: track một lần | `concatLatestFrom` + `filter` |
| D | Promise reject được bắt, luồng vẫn sống | Inner `catchError` + `dispatch:false` |
| E | Chỉ một Effect owner cho toast | Provider registration không trùng |

**Các ca A, B, C, D, E độc lập.** Không cộng số toast/request hoặc trạng thái giữa các ca. T1–T4 ở Ca A chỉ mô tả thứ tự để kiểm thử hàng đợi; không phải timestamp của backend.

## 23. Checklist trước khi merge non-dispatch Effect

- [ ] Side effect không cần một state transition/action kết quả mới.
- [ ] Effect có `{ dispatch: false }` tường minh.
- [ ] `ofType` chỉ nhận những event có ý nghĩa nghiệp vụ phù hợp.
- [ ] Callback `tap` chỉ dùng cho thao tác đồng bộ có error policy rõ.
- [ ] Promise/Observable được flatten và theo dõi; không subscribe lồng.
- [ ] Error async được catch trong inner, không kết thúc Actions stream.
- [ ] Không dùng `ignoreElements` như bản thay thế cho dispatch metadata.
- [ ] Notification chỉ hiện theo kết quả đã được reducer chấp nhận, không theo response cũ.
- [ ] Có guard `requestId/queryKey/identity` nếu hành vi phụ thuộc phiên hiện tại.
- [ ] Không phát toast thành công ở action “requested” khi HTTP chưa xác nhận.
- [ ] Không để lỗi toast/analytics biến thành lỗi save/checkout nghiệp vụ.
- [ ] Side effect có một owner, không register cùng Effect hai lần.
- [ ] Provider root/feature đúng phạm vi; lifecycle/route reuse được hiểu.
- [ ] Concurrency operator được chọn theo việc bỏ/hủy/xếp hàng event có được phép không.
- [ ] Analytics tuân theo consent, dữ liệu tối thiểu và chính sách log.
- [ ] Logout/đổi user có reset dữ liệu private, không chỉ điều hướng.
- [ ] Không hứa exactly-once hoặc rollback server nhờ unsubscribe.
- [ ] Test action filtering, số lần spy gọi, metadata dispatch, guard kết quả cũ.
- [ ] Test HTTP error/retry và lỗi Promise không làm chết Effect.
- [ ] Ưu tiên component/`RouterLink`/`computed` nếu Effect không cần thiết.

## Ghi nhớ

- **`createEffect(..., { dispatch: false })`** dành cho Effect chỉ cần side effect được kiểm soát, không phát action mới vào NgRx Store.
- **`tap` không thay emission**. Nếu quên `dispatch:false`, Effect có thể redispatch chính action gốc và tạo vòng lặp.
- **Side effect tạm như toast/analytics có thể không cần action mới**, nhưng HTTP mutation cần state/ack vẫn phải có dispatching Effect và reducer xử lý kết quả.
- **Non-dispatch không có nghĩa không lỗi.** Callback đồng bộ có thể throw; Promise/Observable phải được theo dõi bằng flattening và catch lỗi đúng scope.
- **`ignoreElements` làm rỗng output Observable, không thay metadata của Effect.** `concatMap/mergeMap/switchMap/exhaustMap` tiếp tục quyết định concurrency.
- **Thông báo phải phản ánh kết quả hiện hành.** Lắng nghe action success/failure đã được reducer chấp nhận; guard `requestId` để tránh toast của request cũ.
- **Đăng ký Effect đúng một owner** để tránh toast/telemetry trùng. Side effect chỉ thuộc DOM component thường không cần NgRx Effect.
- **Quyền riêng tư và idempotency là yêu cầu riêng.** Telemetry cần consent; unsubscribe không hoàn tác tác vụ ngoài client, non-dispatch không bảo đảm exactly once.
- **Kiểm thử cả metadata và hành vi:** `provideMockActions`, spy service, `getEffectsMetadata`, mock Store, test HTTP/error và integration providers.
