# Phân biệt action do UI phát với action kết quả từ API

Một học viên mở trang chi tiết khóa học **Angular Signals** và nhấn **Tải lại**. Component biết rằng *người dùng yêu cầu tải lại*, nhưng ở thời điểm đó nó **chưa biết** máy chủ có trả dữ liệu thành công hay không. Nếu component lập tức dispatch một action tên `courseLoaded`, ứng dụng sẽ biến **ý định của người dùng** thành **kết quả đã xảy ra**. Khi HTTP gặp lỗi 503, store có thể vẫn đang ở trạng thái “đã tải thành công” dù không hề có dữ liệu hợp lệ.

Ngược lại, nếu component dispatch `courseReloadClicked`, một NgRx Effect có thể nhận ý định đó, gửi HTTP, rồi dispatch `courseLoadSucceeded` hoặc `courseLoadFailed` **theo kết quả thực tế**. Reducer xử lý những action này để chuyển trạng thái từ đang tải sang thành công hoặc lỗi. Những action khác nhau không chỉ giúp đặt tên dễ đọc: chúng phân định **nguồn sự thật, trách nhiệm, thời điểm và quyền ghi state**.

Bài học thuộc chương **Action và reducer** trong module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện của Angular bằng **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ/bất đồng bộ; kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm bài là **“Phân biệt action do UI phát với action kết quả từ API”**. Ta sử dụng một màn hình chi tiết khóa học xuyên suốt từ click, route, Effect, `HttpClient`, reducer đến Angular `OnPush` và test.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **action mô tả tương tác/ý định UI** với **action ghi nhận kết quả API đã quan sát được**.
2. Đặt tên action có `source` và sự kiện rõ nghĩa; chọn payload tối thiểu, đủ correlation, không nhập nhằng giữa request và response.
3. Giải thích vai trò của **component**, **Effect**, **HTTP service**, **reducer** và **selector** trên một luồng dữ liệu một chiều.
4. Dùng `createActionGroup` để tách action theo nguồn `Course Detail Page` và `Courses API`.
5. Xây Effect có `switchMap`, phát `started/succeeded/failed`, xử lý lỗi trong inner Observable và hủy yêu cầu cũ đúng phạm vi.
6. Viết reducer thuần có trạng thái `idle/loading/success/error` và kiểm tra `requestId` để bỏ action API stale.
7. Hiểu khi nào cần giữ lại dữ liệu cũ, khi nào reset, và vì sao kết quả HTTP của A không có quyền ghi vào màn hình B.
8. Phân biệt GET có thể thay thế với POST/PUT/DELETE có side effect server, optimistic update và idempotency.
9. Kiểm thử độc lập action, reducer, Effect, hủy HTTP và hành vi UI, không lẫn các tầng bằng chứng.

## 1. Một action phải nói rõ “điều gì xảy ra”

Trong NgRx, action là một object có `type` và thường có payload:

~~~typescript
{
  type: '[Course Detail Page] Reload Clicked',
  courseId: 'course-101'
}
~~~

Object trên diễn đạt **một sự kiện ở giao diện**: người dùng đã bấm nút tải lại khóa `course-101`. Nó **không** nói request đã bắt đầu gửi, HTTP đã thành công hay backend đã lưu gì.

Khi Effect quan sát phản hồi API:

~~~typescript
{
  type: '[Courses API] Detail Load Succeeded',
  courseId: 'course-101',
  requestId: 'detail-17',
  course: {
    id: 'course-101',
    title: 'Angular Signals'
  }
}
~~~

Action thứ hai là **sự kiện kết quả**: một request xác định đã trả về payload hợp lệ theo hợp đồng API. `requestId` cho phép reducer biết kết quả đó có còn thuộc yêu cầu hiện hành hay không. Ngay cả action này cũng **không tự chứng minh toàn bộ nghiệp vụ thành công** nếu API chỉ trả `202 Accepted` cho một tác vụ vẫn đang xử lý; phải đặt tên theo *hợp đồng API thật*.

| Câu hỏi | Action UI | Action kết quả API |
| --- | --- | --- |
| Ai biết sự kiện đã xảy ra? | Component, route adapter hoặc UI handler | Effect/service quan sát response hoặc lỗi |
| Thời điểm? | Khi click, submit, chọn item, route thay đổi | Sau khi request bắt đầu/thành công/thất bại |
| Payload điển hình | ID được chọn, giá trị input, intent | ID/correlation, response đã validate, lỗi chuẩn hóa |
| Có khẳng định backend đã xử lý? | **Không** | Chỉ theo đúng những gì response/transport chứng minh |
| Ai thường xử lý? | Reducer đặt trạng thái chờ; Effect khởi động công việc | Reducer lưu dữ liệu, đổi trạng thái và lỗi |
| Có thể phát nhiều lần? | Mỗi tương tác đều có thể là một event riêng | Mỗi attempt/request có vòng đời riêng |
| Rủi ro khi nhầm? | UI tự khai báo thành công trước HTTP | Kết quả cũ hoặc sai ngữ cảnh ghi đè state mới |

**Không nhất thiết mọi action đều thuộc hai nhóm trên.** Hệ thống còn có action từ router, websocket, đồng hồ, background sync, scheduler, hoặc domain event. Điều cốt lõi là **source và sự kiện có ý nghĩa thật**, không tùy tiện giả làm nguồn khác.

## 2. Luồng chuẩn: UI → Effect → API → reducer → selector

~~~mermaid
flowchart LR
    UI["UI / Router"]
    REQ["Action: Page Opened / Reload Clicked"]
    EFFECT["NgRx Effect"]
    HTTP["HttpClient / Backend"]
    RESULT["API: Load Succeeded / Failed"]
    REDUCER["Pure reducer"]
    STORE["NgRx Store"]
    SELECT["Selector / selectSignal"]
    VIEW["Angular OnPush view"]
    UI --> REQ
    REQ --> EFFECT
    REQ --> REDUCER
    EFFECT --> HTTP
    HTTP --> EFFECT
    EFFECT --> RESULT
    RESULT --> REDUCER
    REDUCER --> STORE
    STORE --> SELECT
    SELECT --> VIEW
~~~

**Hướng dữ liệu có tính một chiều**:

1. Component phát action theo hành vi UI.
2. Reducer có thể phản ứng tức thì với action UI, ví dụ cập nhật `requestedCourseId` và hiển thị loading.
3. Effect quan sát action UI rồi tạo HTTP request.
4. Effect phát action **API result** khi HTTP trả thành công hoặc lỗi, kèm request/correlation ID.
5. Reducer chỉ nhận kết quả có quyền ghi state và giữ bất biến.
6. Selector tạo dữ liệu hiển thị; component đọc bằng `Store.selectSignal` hoặc `Store.select`/`AsyncPipe`.

**Reducer không gọi HTTP và không trả Promise.** Reducer phải là phép chuyển state đồng bộ và thuần: cùng state/action đầu vào → cùng state mới, không side effect.

## 3. Phân loại action bằng nguồn, không bằng tên chung chung

Tên action tốt nên cho biết **nguồn** và **sự kiện**:

| Action | Nguồn | Diễn giải |
| --- | --- | --- |
| `[Course Detail Page] Opened` | UI/router page | Màn hình bắt đầu quan sát một course ID |
| `[Course Detail Page] Reload Clicked` | UI click | Người dùng muốn thử tải lại |
| `[Course Detail Page] Closed` | Lifecycle UI | Màn hình không còn cần luồng chi tiết |
| `[Courses API] Detail Load Started` | Effect/HTTP workflow | Một attempt tải đã được cấp ID |
| `[Courses API] Detail Load Succeeded` | Effect/API boundary | Attempt đã trả dữ liệu được chấp nhận |
| `[Courses API] Detail Load Failed` | Effect/API boundary | Attempt thất bại hoặc trả lỗi xác định |
| `[Course Editor] Save Clicked` | UI command | Người dùng yêu cầu lưu thay đổi |
| `[Courses API] Save Succeeded` | API outcome | Server xác nhận ghi theo hợp đồng |
| `[Courses API] Save Failed` | API outcome | Có lỗi được phát hiện; có thể cần đối soát |

Ví dụ đặt tên không tốt:

~~~typescript
// KHÔNG NÊN: tên không chỉ rõ nguyên nhân và trạng thái.
{ type: '[Courses] Set Courses', courses: [] }
{ type: '[Courses] Do Fetch' }
{ type: '[Courses] OK' }
{ type: '[Courses] Update' }
~~~

`Set Courses` diễn đạt một phép gán kỹ thuật thay vì một sự kiện domain. Nó không cho biết dữ liệu đến từ GET danh sách, GET chi tiết, cache, user edit hay server push. Vì vậy, một reducer/Effect nghe action dễ bị kết hợp sai ý nghĩa.

### “Request action” có phải action UI?

Không hoàn toàn. Một action `loadRequested` có thể được phát bởi route guard, service, timer hoặc một Effect khác. **Nguồn phát thật** mới là sự thật. Nếu action chỉ có một mục đích dùng lại giữa nhiều UI, có thể tổ chức như action domain/workflow `[Course Load] Requested` và ghi rõ owner; đừng gắn nhãn `Page Reload Clicked` nếu không có người dùng bấm.

Với ví dụ trong bài:

- `Page Opened` và `Reload Clicked` là **UI-origin**.
- `API Detail Load Started/Succeeded/Failed` là **workflow/API-origin**.
- Mỗi action có một hợp đồng riêng, reducer/Effect không suy đoán source bằng payload.

## 4. Khai báo action với createActionGroup

NgRx `createActionGroup` giúp tổ chức action theo source nhất quán, có typing payload.

~~~typescript
// course-detail.actions.ts
import {
  createActionGroup, emptyProps, props
} from '@ngrx/store';

export interface Course {
  readonly id: string;
  readonly title: string;
  readonly instructorId: string;
}

export const CourseDetailPageActions = createActionGroup({
  source: 'Course Detail Page',
  events: {
    'Opened': props<{ courseId: string }>(),
    'Reload Clicked': props<{ courseId: string }>(),
    'Closed': emptyProps()
  }
});

export const CoursesApiActions = createActionGroup({
  source: 'Courses API',
  events: {
    'Detail Load Started': props<{
      courseId: string;
      requestId: string;
    }>(),
    'Detail Load Succeeded': props<{
      courseId: string;
      requestId: string;
      course: Course;
    }>(),
    'Detail Load Failed': props<{
      courseId: string;
      requestId: string;
      errorMessage: string;
    }>()
  }
});
~~~

Tên biến tạo ra bởi `createActionGroup` dùng camelCase từ event name:

~~~typescript
CourseDetailPageActions.opened({ courseId: 'course-101' });
CourseDetailPageActions.reloadClicked({ courseId: 'course-101' });
CourseDetailPageActions.closed();

CoursesApiActions.detailLoadStarted({
  courseId: 'course-101',
  requestId: 'detail-17'
});
CoursesApiActions.detailLoadSucceeded({
  courseId: 'course-101',
  requestId: 'detail-17',
  course: {
    id: 'course-101',
    title: 'Angular Signals',
    instructorId: 'teacher-7'
  }
});
~~~

TypeScript giúp kiểm tra payload của action creator. Nhưng **payload từ HTTP vẫn cần validate runtime** trước khi tin nó. `http.get<Course>(...)` chỉ cung cấp typing cho code; nó không tự chứng minh JSON server đã đúng schema.

### Vì sao action UI không mang response?

Tại thời điểm click, UI chỉ biết `courseId` người dùng muốn xem. Cho UI tạo ngay `detailLoadSucceeded({course: ...})` từ dữ liệu cũ hoặc payload giả sẽ làm **sai timeline**. Nếu UI thực hiện một thao tác local không cần API, có thể có action khác như `[Course Editor] Draft Edited`; không được gọi đó là kết quả API.

### Vì sao API action mang cả courseId lẫn requestId?

`course.id` xác định entity; `courseId` xác định đối tượng được yêu cầu; `requestId` xác định **một lần tải cụ thể**. Khi ID đổi A → B → A:

~~~text
Request A1: courseId = A, requestId = detail-1
Request B : courseId = B, requestId = detail-2
Request A2: courseId = A, requestId = detail-3
~~~

Nếu response A1 đến sau A2, so sánh chỉ `courseId === A` **không đủ**. Reducer cần kiểm tra request ID hoặc version/generation phù hợp mới chấp nhận kết quả.

## 5. Một action mô tả event hay command?

Trong tài liệu và code thực tế, có hai cách nói:

- **Event-oriented:** `[Course Detail Page] Reload Clicked` — điều đã xảy ra ở UI.
- **Command/request-oriented:** `[Course Load] Requested` — yêu cầu một workflow thực thi.

Cả hai có thể hợp lý nếu tên diễn đạt **nguồn và ý nghĩa thực sự**. Action UI thường mang tính event (“Clicked”, “Submitted”, “Opened”); Effect có thể ánh xạ sang workflow request nếu cần nhiều nguồn cùng yêu cầu tải.

**Không nhất thiết phát cả `Reload Clicked` và `Load Requested` nếu chỉ để lặp lại cùng một ý định mà không thêm giá trị.** Trong ví dụ, Effect lắng nghe trực tiếp Page Opened/Reload Clicked. Khi nhiều feature cần chung workflow, một action `[Course Load] Requested` với `origin`/correlation có thể giúp chuẩn hóa ownership.

### Những action nên là sự thật đã xảy ra

Tên `Succeeded` hoặc `Failed` là **kết quả quan sát được**:

~~~text
UI Reload Clicked
   ├── HTTP GET → 200 + payload hợp lệ → API Detail Load Succeeded
   └── HTTP GET → error/parse thất bại → API Detail Load Failed
~~~

Không nên “lạc quan” phát `Succeeded` trước khi server xác nhận rồi gọi đó là kết quả API. Nếu sản phẩm cần optimistic UI, hãy định nghĩa một state/action riêng như `Save Optimistically Applied` hoặc `Save Pending`, cùng quy tắc xác nhận/rollback. Phần này được phân tích ở mục mutation.

## 6. Timeline: hành động UI và kết quả API cách nhau một khoảng bất đồng bộ

~~~mermaid
sequenceDiagram
    actor U as Học viên
    participant C as Angular Component
    participant A as Actions stream
    participant E as NgRx Effect
    participant H as HttpClient
    participant R as Reducer/Store
    participant V as selectSignal / View
    U->>C: Bấm Tải lại
    C->>A: Page Reload Clicked(id)
    A->>R: Requested context / loading
    A->>E: Effect quan sát intent
    E->>A: API Detail Load Started(id, requestId)
    A->>R: Loading theo requestId
    E->>H: GET /api/courses/:id
    alt API trả dữ liệu
      H-->>E: Response hợp lệ
      E->>A: API Detail Load Succeeded(id, requestId, course)
      A->>R: Kiểm tra requestId và lưu entity
    else HTTP lỗi
      H-->>E: Error
      E->>A: API Detail Load Failed(id, requestId, error)
      A->>R: Kiểm tra requestId, lưu lỗi
    end
    R-->>V: State mới qua selector
    V-->>C: Render loading/ready/error
~~~

Không có action nào tự làm máy chủ chạy. Action chỉ là **sự kiện trong luồng store**; Effect/service mới thực sự tạo HTTP request. Tên action giúp kiểm tra logic trong DevTools và unit test, nhưng side effect vẫn phải đặt đúng nơi.

## 7. Thiết kế state để reducer nhận biết request hiện hành

Để hiểu rõ các action sẽ tác động thế nào, định nghĩa một state cho màn hình chi tiết:

~~~typescript
// course-detail.reducer.ts — phần model
import { Course } from './course-detail.actions';

export type CourseLoadStatus =
  | 'idle'
  | 'loading'
  | 'success'
  | 'error';

export interface CourseDetailState {
  readonly activeCourseId: string | null;
  readonly activeRequestId: string | null;
  readonly status: CourseLoadStatus;
  readonly errorMessage: string | null;
  readonly entities: Readonly<Record<string, Course | undefined>>;
}

export const initialCourseDetailState: CourseDetailState = {
  activeCourseId: null,
  activeRequestId: null,
  status: 'idle',
  errorMessage: null,
  entities: {}
};
~~~

Các trường có ý nghĩa khác nhau:

| Field | Câu hỏi nó trả lời |
| --- | --- |
| `activeCourseId` | UI hiện đang muốn xem khóa học nào? |
| `activeRequestId` | Kết quả của lần tải nào đang được phép commit? |
| `status` | Lần tải hiện hành chưa bắt đầu, đang chạy, thành công hay lỗi? |
| `errorMessage` | Có lỗi được chuẩn hóa của request hiện hành không? |
| `entities` | Dữ liệu khóa học đã tải được, tra cứu bằng ID |

**Không nhầm `entities[id]` tồn tại với “HTTP lần này thành công”.** Cache có thể chứa dữ liệu cũ trong lúc đang tải lại. Nếu muốn hiển thị dữ liệu cũ kèm spinner, state cần phân biệt `reloading` hoặc “cached + loading”; nếu UX yêu cầu không hiển thị stale data, selector có thể tạm chỉ hiện loading khi `status==='loading'`.

### Một identity, nhiều attempts

Giữ `activeCourseId` riêng `activeRequestId` cho phép reducer phân biệt:

- Mở course A lần đầu.
- Mở course B khi request A chưa trả.
- Quay lại course A và gửi request A2.
- Một API result A1 cũ đến sau A2.
- Đóng màn hình rồi một callback cũ vẫn dispatch API result.

Không cần thêm writable `isLoading` nếu nó suy ra từ `status`; mỗi field trùng nghĩa là một khả năng state mâu thuẫn.

## 8. Reducer: action UI đặt ngữ cảnh, action API xác nhận kết quả

Reducer là nơi duy nhất trong feature này quyết định **kết quả nào được ghi vào state**. Nó không biết HTTP đang chạy thế nào; nó chỉ nhận action và state hiện hành.

~~~typescript
// course-detail.reducer.ts — phần reducer, nối tiếp phần model
import { createReducer, on } from '@ngrx/store';
import {
  CourseDetailPageActions, CoursesApiActions
} from './course-detail.actions';

export const courseDetailReducer = createReducer(
  initialCourseDetailState,

  // UI có quyền nói "đang muốn xem khóa A", nhưng chưa
  // có quyền nói "API đã tải khóa A thành công".
  on(
    CourseDetailPageActions.opened,
    CourseDetailPageActions.reloadClicked,
    (state, { courseId }): CourseDetailState => ({
      ...state,
      activeCourseId: courseId,
      activeRequestId: null,
      status: 'loading',
      errorMessage: null
    })
  ),

  // Effect tạo một attempt mới có requestId.
  on(CoursesApiActions.detailLoadStarted,
    (state, { courseId, requestId }): CourseDetailState => {
      if (state.activeCourseId !== courseId) return state;
      return {
        ...state,
        activeRequestId: requestId,
        status: 'loading',
        errorMessage: null
      };
    }
  ),

  on(CoursesApiActions.detailLoadSucceeded,
    (state, { courseId, requestId, course }): CourseDetailState => {
      if (state.activeCourseId !== courseId ||
          state.activeRequestId !== requestId ||
          course.id !== courseId) {
        return state; // Kết quả stale hoặc không đúng entity.
      }
      return {
        ...state,
        status: 'success',
        errorMessage: null,
        entities: {
          ...state.entities,
          [course.id]: course
        }
      };
    }
  ),

  on(CoursesApiActions.detailLoadFailed,
    (state, { courseId, requestId, errorMessage }): CourseDetailState => {
      if (state.activeCourseId !== courseId ||
          state.activeRequestId !== requestId) {
        return state; // Lỗi cũ không được che kết quả mới.
      }
      return {
        ...state,
        status: 'error',
        errorMessage
      };
    }
  ),

  // Đóng màn hình không xóa cache entity nếu không có yêu cầu
  // nghiệp vụ; nhưng xóa quyền ghi của request cũ.
  on(CourseDetailPageActions.closed,
    (state): CourseDetailState => ({
      ...state,
      activeCourseId: null,
      activeRequestId: null,
      status: 'idle',
      errorMessage: null
    })
  )
);
~~~

### Vì sao phải kiểm tra cả course ID và request ID?

Trong một chuỗi điều hướng:

~~~text
A1: [Page] Opened(A)            → activeCourseId = A
    [API] Started(A, detail-1)   → activeRequestId = detail-1
B : [Page] Opened(B)            → activeCourseId = B
    [API] Started(B, detail-2)   → activeRequestId = detail-2
A2: [Page] Opened(A)            → activeCourseId = A
    [API] Started(A, detail-3)   → activeRequestId = detail-3

[API] Succeeded(A, detail-1): loại bỏ, dù courseId vẫn là A.
[API] Succeeded(A, detail-3): chấp nhận nếu payload.course.id = A.
~~~

**Đây là bảo vệ tại điểm commit**, bổ sung cho `switchMap`. Nếu Effect đã hủy thành công request cũ thì action cũ thường không tới reducer; nhưng hệ thống thực tế có thể có nhiều Effects, nguồn WebSocket, SDK Promise không abort hoặc action được replay. Reducer không nên tin mọi action result đều có quyền ghi.

### API failed không được xóa dữ liệu đúng cách chỉ vì lỗi

Reducer giữ `entities` khi HTTP fail, nhưng chuyển `status='error'` và lưu thông báo. Đây là một chính sách có chủ đích: cache entity cũ vẫn còn để có thể hiển thị **stale data** nếu UI chọn. Selector ở ví dụ tiếp theo chỉ hiển thị trạng thái lỗi cho request hiện hành; không trộn cached content vào `success`. Nếu sản phẩm muốn “reload lỗi nhưng vẫn xem bản đã tải trước”, cần state/view có nhãn stale rõ ràng.

### Còn action result được dispatch từ nơi khác thì sao?

Action ở NgRx là object; TypeScript **không ngăn một caller bất kỳ dispatch** `CoursesApiActions.detailLoadSucceeded`. Quy tắc nguồn là hợp đồng kiến trúc, không phải quyền truy cập được compiler bảo đảm. Vì vậy:

- Component **chỉ dispatch action UI** phù hợp.
- Effect/adapter ở boundary API phát action kết quả.
- Reducer vẫn kiểm tra identity/correlation và bất biến.
- Code review, lint rule hoặc kiến trúc facade giúp hạn chế việc dispatch sai nguồn.

## 9. Effect: nơi biến ý định thành request và kết quả

NgRx Effect xử lý side effect. Nó nghe action UI, gọi `HttpClient` rồi phát action kết quả. Một Effect **không tự mutate Store**; mọi state transition diễn ra khi reducer nhận action được dispatch.

### Service HTTP và kiểm tra payload runtime

~~~typescript
// courses-api.service.ts
import {
  HttpClient, HttpErrorResponse
} from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { map, Observable } from 'rxjs';
import { Course } from './course-detail.actions';

function decodeCourse(raw: unknown, expectedId: string): Course {
  if (typeof raw !== 'object' || raw === null) {
    throw new Error('Course response không phải object');
  }

  const value = raw as Record<string, unknown>;
  const id = value['id'];
  const title = value['title'];
  const instructorId = value['instructorId'];
  if (id !== expectedId ||
      typeof title !== 'string' ||
      typeof instructorId !== 'string') {
    throw new Error('Course response sai schema hoặc sai ID');
  }

  return {
    id: expectedId,
    title,
    instructorId
  };
}

export function courseErrorMessage(error: unknown): string {
  if (error instanceof HttpErrorResponse) {
    if (error.status === 404) return 'Khóa học không tồn tại.';
    if (error.status === 0) {
      return 'Không kết nối được máy chủ.';
    }
  }
  return 'Không tải được khóa học. Hãy thử lại.';
}

@Injectable({ providedIn: 'root' })
export class CoursesApi {
  private readonly http = inject(HttpClient);

  getDetail(courseId: string): Observable<Course> {
    return this.http.get<unknown>(
      '/api/courses/' + encodeURIComponent(courseId)
    ).pipe(
      map(raw => decodeCourse(raw, courseId))
    );
  }
}
~~~

`getDetail` trả một cold Observable. `http.get<unknown>` thể hiện rằng dữ liệu thực tế đến từ mạng là **chưa được xác thực**; `decodeCourse` kiểm tra những trường cần thiết và ID của response, rồi mới trả `Course`. Trong dự án lớn, hãy dùng schema validator chuyên dụng thay vì ép kiểu từng trường.

**Không phát thông tin nhạy cảm từ response lỗi ra UI action.** Hàm `courseErrorMessage` chỉ trả thông báo ổn định; nếu cần chẩn đoán, có thể log error với correlation ID trong cơ chế telemetry được kiểm soát, không gửi raw stack/token vào state công khai.

### Sinh requestId cho từng attempt

~~~typescript
// course-request-ids.service.ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class CourseRequestIds {
  private sequence = 0;

  next(): string {
    this.sequence++;
    return 'detail-' + String(this.sequence);
  }
}
~~~

Mẫu này dùng counter đơn điệu trong **cùng runtime ứng dụng**. Nó đủ để phân biệt các attempt của Effect trong một lần chạy trang. Nếu request ID được chia sẻ xuyên tab, lưu server, hoặc đối chiếu distributed tracing, cần ID có phạm vi duy nhất rộng hơn (ví dụ UUID/correlation token được xác định bởi giao thức). Đừng coi counter local là ID giao dịch của backend.

### Helper Effect thuần luồng để có thể kiểm thử

~~~typescript
// course-detail.effects.ts
import { inject } from '@angular/core';
import { Action } from '@ngrx/store';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError, concat, map, Observable, of,
  switchMap, takeUntil
} from 'rxjs';
import {
  CourseDetailPageActions, CoursesApiActions
} from './course-detail.actions';
import { CoursesApi, courseErrorMessage } from './courses-api.service';
import { CourseRequestIds } from './course-request-ids.service';

export function courseDetailEvents(
  actions$: Observable<Action>,
  api: CoursesApi,
  ids: CourseRequestIds
): Observable<Action> {
  return actions$.pipe(
    ofType(
      CourseDetailPageActions.opened,
      CourseDetailPageActions.reloadClicked
    ),
    switchMap(({ courseId }) => {
      const requestId = ids.next();

      return concat(
        // Started là một fact của workflow, không do UI tự tạo.
        of(CoursesApiActions.detailLoadStarted({
          courseId,
          requestId
        })),

        api.getDetail(courseId).pipe(
          map(course => CoursesApiActions.detailLoadSucceeded({
            courseId, requestId, course
          })),
          // Đặt catchError bên trong inner:
          // request lỗi không làm chết Actions stream.
          catchError(error => of(
            CoursesApiActions.detailLoadFailed({
              courseId,
              requestId,
              errorMessage: courseErrorMessage(error)
            })
          ))
        )
      ).pipe(
        // Closed chỉ hủy request của lượt xem hiện tại.
        // Không complete toàn bộ Effect root mãi mãi.
        takeUntil(actions$.pipe(
          ofType(CourseDetailPageActions.closed)
        ))
      );
    })
  );
}

export const loadCourseDetailEffect = createEffect(
  (
    actions$ = inject(Actions),
    api = inject(CoursesApi),
    ids = inject(CourseRequestIds)
  ) => courseDetailEvents(actions$, api, ids),
  { functional: true }
);

export const courseDetailEffects = { loadCourseDetailEffect };
~~~

Phân tích operator:

1. `ofType(Page.opened, Page.reloadClicked)` chỉ chọn **action khởi phát workflow**.
2. `switchMap` hủy inner tải cũ ngay khi một intent mới tới, trước khi tạo inner của intent mới.
3. `ids.next()` tạo ID **mỗi lần attempt**; không dùng `courseId` làm request ID.
4. `concat(of(Started), api.getDetail(...))` phát `Started` trước khi subscribe GET, giúp reducer có correlation ID khi response tới. Ở đây “Started” có nghĩa **attempt được Effect khởi tạo**, không chứng minh gói tin đã đến máy chủ.
5. `map` chỉ phát `Succeeded` **sau khi** `decodeCourse` trong service trả dữ liệu hợp lệ.
6. `catchError` nằm **trong inner HTTP** để một lần GET lỗi vẫn cho phép action UI sau đó tiếp tục khởi động request mới.
7. `takeUntil(Closed)` đặt trên **toàn bộ inner**, hủy request đang chạy khi page đóng nhưng giữ outer Effect tiếp tục lắng nghe những lần page mở lại.

### Vì sao không để takeUntil(Closed) ngoài cùng?

~~~typescript
// PHẢN VÍ DỤ — Effect này sẽ hoàn tất hẳn
// sau lần Closed đầu tiên và không xử lý lần Opened sau:
const badEffect$ = actions$.pipe(
  ofType(CourseDetailPageActions.opened),
  switchMap(({ courseId }) => api.getDetail(courseId)),
  takeUntil(actions$.pipe(ofType(CourseDetailPageActions.closed)))
);
~~~

Ở phản ví dụ, `takeUntil` bên ngoài `switchMap` kết thúc **cả Effect** khi closed. Tương tự, nếu đặt `catchError` ở ngoài cùng rồi trả về một `of(Failed)`, stream có thể complete sau lần lỗi đầu tiên. Trong NgRx, những lỗi này làm feature ngừng phản ứng cho các tương tác tiếp theo.

### Khi hủy HTTP có phải action Failed?

**Không.** Khi `switchMap` unsubscribe request A vì người dùng chọn B, không có lý do phải phát `Detail Load Failed(A)`. Hủy do thay intent là diễn biến bình thường, không phải API lỗi. UI đã nhận action `Opened(B)` và `Started(B, requestId)`, nên trạng thái request mới phản ánh điều người dùng đang làm.

Nếu sản phẩm cần đo tỷ lệ request bị hủy, instrumentation có thể ghi riêng `cancelled` với lý do (`replaced`, `pageClosed`, `userCancelled`). Nhưng **`finalize` chạy khi complete, error hoặc unsubscribe**; chỉ nhìn thấy finalize không đủ xác định cancellation.

## 10. Angular OnPush: component phát ý định, chỉ đọc selector

Một trang chi tiết có thể nhận course ID từ Router. Nó không gọi HTTP trực tiếp và không dispatch `Succeeded`:

~~~typescript
// course-detail.selectors.ts
import {
  createFeatureSelector, createSelector
} from '@ngrx/store';
import {
  CourseDetailState
} from './course-detail.reducer';
import { Course } from './course-detail.actions';

export type CourseDetailView =
  | { kind: 'idle' }
  | { kind: 'loading'; courseId: string }
  | { kind: 'ready'; courseId: string; course: Course }
  | { kind: 'error'; courseId: string; message: string };

const selectCourseDetailState =
  createFeatureSelector<CourseDetailState>('courseDetail');

export const selectCourseDetailView = createSelector(
  selectCourseDetailState,
  (state): CourseDetailView => {
    const id = state.activeCourseId;
    if (id === null) return { kind: 'idle' };

    if (state.status === 'loading') {
      return { kind: 'loading', courseId: id };
    }

    if (state.status === 'error') {
      return {
        kind: 'error',
        courseId: id,
        message: state.errorMessage ?? 'Có lỗi không xác định.'
      };
    }

    const course = state.entities[id];
    return state.status === 'success' && course
      ? { kind: 'ready', courseId: id, course }
      : { kind: 'idle' };
  }
);
~~~

Selector là phép tính **thuần từ state**. Nó không gọi `store.dispatch`, HTTP hoặc `signal.set`. Nếu `entities` có cache cũ nhưng đang tải mới, view vẫn hiện `loading` vì policy ở đây không hiển thị cache trong lúc tải; một sản phẩm muốn dùng stale-while-revalidate có thể mở rộng union.

~~~typescript
// course-detail-page.component.ts
import {
  ChangeDetectionStrategy, Component, inject,
  OnDestroy
} from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { Store } from '@ngrx/store';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { distinctUntilChanged, map } from 'rxjs';
import {
  CourseDetailPageActions
} from './course-detail.actions';
import { selectCourseDetailView } from './course-detail.selectors';

@Component({
  selector: 'app-course-detail-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (view(); as current) {
      @switch (current.kind) {
        @case ('idle') {
          <p>Chưa chọn khóa học.</p>
        }
        @case ('loading') {
          <p role="status">
            Đang tải {{ current.courseId }}...
          </p>
        }
        @case ('ready') {
          <h1>{{ current.course.title }}</h1>
          <p>Mã: {{ current.course.id }}</p>
          <button type="button" (click)="retry()">
            Tải lại
          </button>
        }
        @case ('error') {
          <p role="alert">{{ current.message }}</p>
          <button type="button" (click)="retry()">
            Thử lại
          </button>
        }
      }
    }
  `
})
export class CourseDetailPageComponent implements OnDestroy {
  private readonly store = inject(Store);
  private readonly route = inject(ActivatedRoute);

  readonly view = this.store.selectSignal(selectCourseDetailView);

  constructor() {
    // Route cùng config có thể reuse component khi :id đổi.
    this.route.paramMap.pipe(
      map(params => params.get('id')),
      distinctUntilChanged(),
      takeUntilDestroyed()
    ).subscribe(courseId => {
      if (courseId === null) {
        this.store.dispatch(CourseDetailPageActions.closed());
      } else {
        this.store.dispatch(
          CourseDetailPageActions.opened({ courseId })
        );
      }
    });
  }

  retry(): void {
    const current = this.view();
    if (current.kind === 'idle') return;

    this.store.dispatch(
      CourseDetailPageActions.reloadClicked({
        courseId: current.courseId
      })
    );
  }

  ngOnDestroy(): void {
    this.store.dispatch(CourseDetailPageActions.closed());
  }
}
~~~

**Điểm quan trọng về lifecycle:**

- `route.paramMap` là Observable theo dõi thay đổi `:id` khi Angular Router **tái sử dụng cùng component**; chỉ đọc `route.snapshot` trong constructor một lần có thể bỏ sót ID mới.
- `takeUntilDestroyed` dọn subscription router khi component bị hủy.
- `ngOnDestroy` phát action `Closed` của **UI lifecycle**; Effect dùng nó để hủy request đang chạy và reducer vô hiệu hóa `activeRequestId`.
- `Store.selectSignal` cho Angular template đọc state hiện hành; component không giữ writable `course` riêng chỉ để sao chép selector.
- `OnPush` không tự tạo persistence và không thay thế hủy subscription.

**Giới hạn phạm vi:** ví dụ giả định **chỉ một** màn hình chi tiết sở hữu feature state tại một thời điểm. Nếu nhiều màn hình/instance cùng tồn tại (tabs/panels), `Closed` của màn hình này không được hủy request màn hình kia: cần `ownerId`/view instance ID hoặc feature store tách theo identity, và action `Closed({ownerId})`. Đừng dùng một action `Closed` không có owner trong một hệ thống thật sự đa instance.

### Đăng ký store/effect ở ứng dụng standalone

~~~typescript
// app.config.ts — đoạn minh họa các provider cần thiết
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import {
  courseDetailReducer
} from './course-detail.reducer';
import {
  courseDetailEffects
} from './course-detail.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore({
      courseDetail: courseDetailReducer
    }),
    provideEffects(courseDetailEffects)
  ]
};
~~~

Đây là một cấu hình độc lập minh họa; nếu app đã có các provider `provideStore` hoặc `provideEffects` ở cấp root/feature, hãy **tích hợp vào cấu hình hiện có** thay vì tạo hai root stores. Tên feature key `courseDetail` phải khớp chính xác với `createFeatureSelector('courseDetail')`.

## 11. Phân chia trách nhiệm theo nơi thực hiện

| Thành phần | Nên làm | Không nên làm |
| --- | --- | --- |
| Component / Router adapter | Đọc tương tác, route ID; dispatch UI action; render selector | Tự dispatch `ApiSucceeded` khi click |
| Action creator | Định nghĩa type/payload/source rõ | Gọi HTTP hoặc thay state |
| Effect | Dùng `ofType`; thực thi HTTP; phát Started/Success/Failed; hủy request cũ | Trực tiếp mutate store object, render UI |
| HTTP service | Gọi endpoint, decode/validate payload, trả Observable/Promise | Dispatch action UI giả hoặc tự quyết định màn hình nào đang mở |
| Reducer | Pure transition, kiểm tra request ID và dữ liệu hợp lệ | Gọi HTTP, đọc `Date.now()` tùy ý, tạo timer |
| Selector | Join/derive view model từ state canonical | Side effect, dispatch action, sửa Signal |
| Browser/server | Trả response, quyền truy cập và giao dịch authoritative | Phụ thuộc cách UI đặt tên action |

Sự tách biệt này giúp kiểm thử **mỗi tầng bằng đúng bằng chứng**: reducer test không cần mạng; Effect test dùng fake HTTP; component test xác nhận nó phát UI action; backend test kiểm tra kết quả nghiệp vụ.

## 12. Kiểm thử action: type, source và payload phải có nghĩa

Action creator chỉ tạo object, nên có thể kiểm tra thuần mà không cần Angular TestBed:

~~~typescript
// course-detail.actions.spec.ts
import {
  CourseDetailPageActions, CoursesApiActions
} from './course-detail.actions';

describe('Phân biệt source của action', () => {
  it('Page Reload Clicked chỉ diễn đạt ý định UI', () => {
    const action = CourseDetailPageActions.reloadClicked({
      courseId: 'course-101'
    });

    expect(action).toEqual({
      type: '[Course Detail Page] Reload Clicked',
      courseId: 'course-101'
    });
    expect(action.type)
      .not.toBe(CoursesApiActions.detailLoadSucceeded.type);
  });

  it('API Succeeded mang correlation và response', () => {
    const course = {
      id: 'course-101',
      title: 'Angular Signals',
      instructorId: 'teacher-7'
    };

    const action = CoursesApiActions.detailLoadSucceeded({
      courseId: 'course-101',
      requestId: 'detail-17',
      course
    });

    expect(action).toEqual({
      type: '[Courses API] Detail Load Succeeded',
      courseId: 'course-101',
      requestId: 'detail-17',
      course
    });
  });
});
~~~

Action creator không thực thi reducer, Effect hay HTTP. Test này chứng minh **hợp đồng mô tả event**, không phải việc API đã thành công.

## 13. Kiểm thử reducer thuần: trạng thái và quyền ghi

Test reducer bằng cách gọi hàm thuần, không cần `provideStore` hoặc HTTP:

~~~typescript
// course-detail.reducer.spec.ts
import {
  CourseDetailPageActions, CoursesApiActions
} from './course-detail.actions';
import {
  courseDetailReducer, initialCourseDetailState
} from './course-detail.reducer';

const courseA = {
  id: 'course-A',
  title: 'Angular',
  instructorId: 'teacher-7'
};
const courseB = {
  id: 'course-B',
  title: 'RxJS',
  instructorId: 'teacher-8'
};

describe('courseDetailReducer', () => {
  it('UI Opened chỉ làm loading, chưa thể có API success', () => {
    const next = courseDetailReducer(
      initialCourseDetailState,
      CourseDetailPageActions.opened({ courseId: 'course-A' })
    );

    expect(next.activeCourseId).toBe('course-A');
    expect(next.activeRequestId).toBeNull();
    expect(next.status).toBe('loading');
    expect(next.entities['course-A']).toBeUndefined();
    expect(initialCourseDetailState.status).toBe('idle');
  });

  it('Started rồi Succeeded mới đưa request hiện hành về success', () => {
    const requested = courseDetailReducer(
      initialCourseDetailState,
      CourseDetailPageActions.opened({ courseId: 'course-A' })
    );
    const started = courseDetailReducer(
      requested,
      CoursesApiActions.detailLoadStarted({
        courseId: 'course-A',
        requestId: 'r1'
      })
    );
    const completed = courseDetailReducer(
      started,
      CoursesApiActions.detailLoadSucceeded({
        courseId: 'course-A',
        requestId: 'r1',
        course: courseA
      })
    );

    expect(started.status).toBe('loading');
    expect(started.activeRequestId).toBe('r1');
    expect(completed.status).toBe('success');
    expect(completed.entities['course-A']).toEqual(courseA);
    expect(started.entities['course-A']).toBeUndefined();
    expect(completed.entities).not.toBe(started.entities);
  });

  it('API failure của request hiện hành đặt lỗi, không giả success', () => {
    const requested = courseDetailReducer(
      initialCourseDetailState,
      CourseDetailPageActions.opened({ courseId: 'course-A' })
    );
    const started = courseDetailReducer(
      requested,
      CoursesApiActions.detailLoadStarted({
        courseId: 'course-A', requestId: 'r1'
      })
    );
    const failed = courseDetailReducer(
      started,
      CoursesApiActions.detailLoadFailed({
        courseId: 'course-A',
        requestId: 'r1',
        errorMessage: 'Không kết nối được máy chủ.'
      })
    );

    expect(failed.status).toBe('error');
    expect(failed.errorMessage).toBe('Không kết nối được máy chủ.');
    expect(failed.entities['course-A']).toBeUndefined();
  });

  it('A1 cũ không thắng A2 mới trong A → B → A', () => {
    let state = initialCourseDetailState;
    state = courseDetailReducer(
      state, CourseDetailPageActions.opened({ courseId: 'course-A' })
    );
    state = courseDetailReducer(
      state, CoursesApiActions.detailLoadStarted({
        courseId: 'course-A', requestId: 'A1'
      })
    );
    state = courseDetailReducer(
      state, CourseDetailPageActions.opened({ courseId: 'course-B' })
    );
    state = courseDetailReducer(
      state, CoursesApiActions.detailLoadStarted({
        courseId: 'course-B', requestId: 'B1'
      })
    );
    state = courseDetailReducer(
      state, CourseDetailPageActions.opened({ courseId: 'course-A' })
    );
    state = courseDetailReducer(
      state, CoursesApiActions.detailLoadStarted({
        courseId: 'course-A', requestId: 'A2'
      })
    );

    const stale = courseDetailReducer(
      state, CoursesApiActions.detailLoadSucceeded({
        courseId: 'course-A', requestId: 'A1', course: courseA
      })
    );
    expect(stale).toBe(state); // Reducer từ chối stale action.
    expect(stale.entities['course-A']).toBeUndefined();

    const wrongEntity = courseDetailReducer(
      state, CoursesApiActions.detailLoadSucceeded({
        courseId: 'course-A', requestId: 'A2', course: courseB
      })
    );
    expect(wrongEntity).toBe(state);

    const accepted = courseDetailReducer(
      state, CoursesApiActions.detailLoadSucceeded({
        courseId: 'course-A', requestId: 'A2', course: courseA
      })
    );
    expect(accepted.status).toBe('success');
    expect(accepted.entities['course-A']).toEqual(courseA);
  });

  it('Closed vô hiệu hóa kết quả đến muộn nhưng giữ cache', () => {
    let state = courseDetailReducer(
      initialCourseDetailState,
      CourseDetailPageActions.opened({ courseId: 'course-A' })
    );
    state = courseDetailReducer(
      state,
      CoursesApiActions.detailLoadStarted({
        courseId: 'course-A', requestId: 'r1'
      })
    );
    state = courseDetailReducer(
      state,
      CoursesApiActions.detailLoadSucceeded({
        courseId: 'course-A', requestId: 'r1', course: courseA
      })
    );
    state = courseDetailReducer(
      state,
      CourseDetailPageActions.opened({ courseId: 'course-B' })
    );
    state = courseDetailReducer(
      state,
      CoursesApiActions.detailLoadStarted({
        courseId: 'course-B', requestId: 'r2'
      })
    );
    const closed = courseDetailReducer(
      state, CourseDetailPageActions.closed()
    );

    expect(closed.activeCourseId).toBeNull();
    expect(closed.activeRequestId).toBeNull();
    expect(closed.status).toBe('idle');
    expect(closed.entities['course-A']).toEqual(courseA);

    const afterLateSuccess = courseDetailReducer(
      closed,
      CoursesApiActions.detailLoadSucceeded({
        courseId: 'course-B', requestId: 'r2', course: courseB
      })
    );
    expect(afterLateSuccess).toBe(closed);
    expect(afterLateSuccess.entities['course-A']).toEqual(courseA);
  });
});
~~~

**Điểm cần phân biệt:** reducer test tự đưa một action `Succeeded` vào hàm. Điều đó chỉ để kiểm chứng **phản ứng của reducer nếu action xuất hiện**; test không nói đã có HTTP. Một test riêng ở mục 14 mới kiểm tra Effect thực sự chỉ phát success sau response.

### Những assert có giá trị hơn snapshot lớn

Một reducer test tốt nên xác nhận:

- `status` và `errorMessage` tại mỗi bước.
- `activeRequestId` có đúng attempt vừa phát hay không.
- API result sai ID/sai request ID có giữ **nguyên reference state** không.
- Reducer không mutate `initialState`/state trước.
- Dữ liệu được lưu vào đúng `entities[course.id]`, không thêm bản sao sai identity.

Đừng chỉ kiểm tra `expect(next).toBeTruthy()` hoặc snapshot cuối cùng mà bỏ qua **thứ tự các transition**. 

## 14. Kiểm thử Effect với HttpTestingController

Để kiểm thử phân biệt UI action và API outcome, cung cấp một **Action stream giả** và HTTP testing backend. Ta sử dụng helper `courseDetailEvents` ở mục 9, nên không cần chạy toàn bộ Store. Các action do Effect phát được ghi nhận vào mảng.

~~~typescript
// course-detail.effects.spec.ts
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Action } from '@ngrx/store';
import { Subject } from 'rxjs';
import {
  CourseDetailPageActions, CoursesApiActions
} from './course-detail.actions';
import { courseDetailEvents } from './course-detail.effects';
import { CoursesApi } from './courses-api.service';
import { CourseRequestIds } from './course-request-ids.service';

describe('courseDetailEvents', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  it('UI intent → Started → HTTP response → Succeeded', () => {
    const api = TestBed.inject(CoursesApi);
    const ids = TestBed.inject(CourseRequestIds);
    const testing = TestBed.inject(HttpTestingController);
    const actions$ = new Subject<Action>();
    const emitted: Action[] = [];

    const sub = courseDetailEvents(actions$, api, ids)
      .subscribe(action => emitted.push(action));

    actions$.next(CourseDetailPageActions.opened({
      courseId: 'course-101'
    }));

    // Đã có Started, nhưng CHƯA có Succeeded khi HTTP pending.
    expect(emitted.length).toBe(1);
    expect(emitted[0].type)
      .toBe(CoursesApiActions.detailLoadStarted.type);
    const requestId = (
      emitted[0] as ReturnType<
        typeof CoursesApiActions.detailLoadStarted
      >
    ).requestId;

    const req = testing.expectOne('/api/courses/course-101');
    req.flush({
      id: 'course-101',
      title: 'Angular Signals',
      instructorId: 'teacher-7'
    });

    expect(emitted.length).toBe(2);
    expect(emitted[1]).toEqual(
      CoursesApiActions.detailLoadSucceeded({
        courseId: 'course-101',
        requestId,
        course: {
          id: 'course-101',
          title: 'Angular Signals',
          instructorId: 'teacher-7'
        }
      })
    );

    sub.unsubscribe();
    testing.verify();
  });

  it('HTTP 503 phát Failed và một lần retry sau vẫn hoạt động', () => {
    const api = TestBed.inject(CoursesApi);
    const ids = TestBed.inject(CourseRequestIds);
    const testing = TestBed.inject(HttpTestingController);
    const actions$ = new Subject<Action>();
    const emitted: Action[] = [];
    const sub = courseDetailEvents(actions$, api, ids)
      .subscribe(action => emitted.push(action));

    actions$.next(CourseDetailPageActions.opened({
      courseId: 'course-101'
    }));
    testing.expectOne('/api/courses/course-101').flush(
      'Service unavailable',
      { status: 503, statusText: 'Service Unavailable' }
    );

    expect(emitted.map(action => action.type)).toEqual([
      CoursesApiActions.detailLoadStarted.type,
      CoursesApiActions.detailLoadFailed.type
    ]);
    const failed = emitted[1] as ReturnType<
      typeof CoursesApiActions.detailLoadFailed
    >;
    expect(failed.errorMessage).toBe(
      'Không tải được khóa học. Hãy thử lại.'
    );

    actions$.next(CourseDetailPageActions.reloadClicked({
      courseId: 'course-101'
    }));
    testing.expectOne('/api/courses/course-101').flush({
      id: 'course-101',
      title: 'Lần thử sau',
      instructorId: 'teacher-7'
    });

    expect(emitted.map(action => action.type)).toEqual([
      CoursesApiActions.detailLoadStarted.type,
      CoursesApiActions.detailLoadFailed.type,
      CoursesApiActions.detailLoadStarted.type,
      CoursesApiActions.detailLoadSucceeded.type
    ]);
    sub.unsubscribe();
    testing.verify();
  });

  it('payload sai ID không được giả làm API success', () => {
    const api = TestBed.inject(CoursesApi);
    const ids = TestBed.inject(CourseRequestIds);
    const testing = TestBed.inject(HttpTestingController);
    const actions$ = new Subject<Action>();
    const emitted: Action[] = [];
    const sub = courseDetailEvents(actions$, api, ids)
      .subscribe(action => emitted.push(action));

    actions$.next(CourseDetailPageActions.opened({
      courseId: 'course-101'
    }));
    testing.expectOne('/api/courses/course-101').flush({
      id: 'course-202',
      title: 'Sai entity',
      instructorId: 'teacher-9'
    });

    expect(emitted[1].type)
      .toBe(CoursesApiActions.detailLoadFailed.type);
    sub.unsubscribe();
    testing.verify();
  });
});
~~~

**Ý nghĩa test:** `HttpTestingController` chỉ trả response khi test gọi `flush`. Vì vậy test thứ nhất chứng minh **không có `Succeeded` trước khi HTTP được trả**. Test thứ hai chứng minh lỗi được chuyển thành `Failed` và lần retry sau vẫn được Effect nhận. Test thứ ba chứng minh một HTTP status 200 chứa payload **sai ID** không được tự động coi là dữ liệu hợp lệ.

### Test A → B: request cũ bị đóng

~~~typescript
it('A bị hủy khi UI mở B, chỉ có API result của B', () => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });
  const api = TestBed.inject(CoursesApi);
  const ids = TestBed.inject(CourseRequestIds);
  const testing = TestBed.inject(HttpTestingController);
  const actions$ = new Subject<Action>();
  const emitted: Action[] = [];
  const sub = courseDetailEvents(actions$, api, ids)
    .subscribe(action => emitted.push(action));

  actions$.next(CourseDetailPageActions.opened({
    courseId: 'course-A'
  }));
  const first = testing.expectOne('/api/courses/course-A');

  actions$.next(CourseDetailPageActions.opened({
    courseId: 'course-B'
  }));
  expect(first.cancelled).toBeTrue();

  const second = testing.expectOne('/api/courses/course-B');
  second.flush({
    id: 'course-B', title: 'RxJS', instructorId: 'teacher-7'
  });

  expect(emitted.map(action => action.type)).toEqual([
    CoursesApiActions.detailLoadStarted.type,  // A
    CoursesApiActions.detailLoadStarted.type,  // B
    CoursesApiActions.detailLoadSucceeded.type // Chỉ B
  ]);
  const success = emitted[2] as ReturnType<
    typeof CoursesApiActions.detailLoadSucceeded
  >;
  expect(success.courseId).toBe('course-B');

  sub.unsubscribe();
  testing.verify({ ignoreCancelled: true });
});
~~~

`first.cancelled === true` ở **HttpClient testing backend** chứng minh client teardown đã tới request A. Nó **không** chứng minh server đã hủy xử lý hay database đã rollback. Trong ứng dụng có nhiều subscriber chia sẻ bằng `shareReplay`, một subscriber rời đi còn có thể **không** hủy upstream nếu subscriber khác vẫn nghe.

### Test Closed hủy current request, nhưng Effect vẫn sống

~~~typescript
it('Closed dừng request hiện tại, lần Opened sau vẫn được nghe', () => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });
  const api = TestBed.inject(CoursesApi);
  const ids = TestBed.inject(CourseRequestIds);
  const testing = TestBed.inject(HttpTestingController);
  const actions$ = new Subject<Action>();
  const emitted: Action[] = [];
  const sub = courseDetailEvents(actions$, api, ids)
    .subscribe(action => emitted.push(action));

  actions$.next(CourseDetailPageActions.opened({
    courseId: 'course-A'
  }));
  const first = testing.expectOne('/api/courses/course-A');

  actions$.next(CourseDetailPageActions.closed());
  expect(first.cancelled).toBeTrue();

  actions$.next(CourseDetailPageActions.opened({
    courseId: 'course-B'
  }));
  testing.expectOne('/api/courses/course-B').flush({
    id: 'course-B', title: 'RxJS', instructorId: 'teacher-7'
  });

  expect(emitted[emitted.length - 1].type)
    .toBe(CoursesApiActions.detailLoadSucceeded.type);
  sub.unsubscribe();
  testing.verify({ ignoreCancelled: true });
});
~~~

Test này phát hiện lỗi thường gặp **đặt `takeUntil(Closed)` ngoài cùng** khiến Effect hoàn tất vĩnh viễn sau lần đóng page đầu tiên.

## 15. Kiểm thử component chỉ dispatch action UI

Không cần HTTP thật cho test này. Ta giả Store và `ActivatedRoute` để xác minh component phát action đúng nguồn, kể cả khi Router reuse instance khi `:id` đổi.

~~~typescript
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import {
  ActivatedRoute, convertToParamMap
} from '@angular/router';
import { Action, Store } from '@ngrx/store';
import { BehaviorSubject } from 'rxjs';
import {
  CourseDetailPageComponent
} from './course-detail-page.component';
import {
  CourseDetailView
} from './course-detail.selectors';
import {
  CourseDetailPageActions, CoursesApiActions
} from './course-detail.actions';

it('route/retry chỉ tạo Page actions, không tự tạo API result', () => {
  const routeParams = new BehaviorSubject(
    convertToParamMap({ id: 'course-A' })
  );
  const dispatched: Action[] = [];
  const viewState = signal<CourseDetailView>({ kind: 'idle' });
  const fakeStore = {
    selectSignal: () => viewState.asReadonly(),
    dispatch: (action: Action) => dispatched.push(action)
  };

  TestBed.configureTestingModule({
    imports: [CourseDetailPageComponent],
    providers: [
      { provide: Store, useValue: fakeStore },
      {
        provide: ActivatedRoute,
        useValue: { paramMap: routeParams.asObservable() }
      }
    ]
  });

  const fixture = TestBed.createComponent(CourseDetailPageComponent);
  fixture.detectChanges();

  expect(dispatched[0]).toEqual(
    CourseDetailPageActions.opened({ courseId: 'course-A' })
  );

  // Cùng component instance nhận route param mới.
  routeParams.next(convertToParamMap({ id: 'course-B' }));
  expect(dispatched[1]).toEqual(
    CourseDetailPageActions.opened({ courseId: 'course-B' })
  );

  viewState.set({
    kind: 'ready',
    courseId: 'course-B',
    course: {
      id: 'course-B',
      title: 'RxJS',
      instructorId: 'teacher-7'
    }
  });
  fixture.componentInstance.retry();
  expect(dispatched[2]).toEqual(
    CourseDetailPageActions.reloadClicked({
      courseId: 'course-B'
    })
  );

  fixture.destroy();
  expect(dispatched[3]).toEqual(
    CourseDetailPageActions.closed()
  );
  expect(dispatched.some(action =>
    action.type === CoursesApiActions.detailLoadSucceeded.type
  )).toBeFalse();
});
~~~

Test này chứng minh **component chỉ phát action UI**. Nó không kiểm tra reducer hoặc Effect, nên được giữ độc lập với những test ở mục 13–14. Khi sử dụng Router thật, cần test thêm route navigation/guard nếu behavior phụ thuộc định tuyến.

## 16. GET tải dữ liệu khác với POST/PUT ghi dữ liệu

Từ khóa “kết quả API” phải được hiểu theo **ngữ nghĩa nghiệp vụ của endpoint**, không chỉ theo việc Observable emit hay HTTP status nằm trong khoảng 2xx.

Với GET chi tiết khóa học, hành vi mong muốn thường là **chỉ hiển thị kết quả của selection hiện hành**. `switchMap` đóng request A khi selection B xuất hiện, và action success A không nên được dispatch xuống cùng Effect.

Với POST/PUT/DELETE, yêu cầu có thể **đã tạo side effect phía server** ngay cả khi browser rời trang hoặc unsubscribe. Dùng `switchMap` vô điều kiện để thay thế mutation cũ có thể khiến UI không biết lệnh cũ đã commit chưa.

| Công việc | Cách xử lý stream thường xem xét | Ý nghĩa action kết quả |
| --- | --- | --- |
| GET tìm kiếm theo query | `switchMap` | Kết quả mới nhất phù hợp query hiện hành |
| GET chi tiết theo route ID | `switchMap` | Response của yêu cầu/ID đang còn hiệu lực |
| POST submit form, chống bấm lặp | `exhaustMap` khi đang pending | Lệnh đã được server xác nhận hoặc từ chối theo API |
| Gửi các command phải giữ thứ tự | `concatMap` | Mỗi attempt/command có result riêng |
| Các mutation độc lập | `mergeMap` với kiểm soát concurrency | Mỗi command trả kết quả của chính nó |
| Job dài, API trả 202 | Điều phối job ID + polling/websocket | `Accepted`, không phải `Completed` |

**Không có một operator RxJS đúng cho mọi API.** `switchMap` bảo vệ subscription downstream nhưng không đảo ngược một POST đã được máy chủ xử lý. Tương tự, `exhaustMap` chống duplicate click **trong một subscription đang hoạt động**, không thay thế idempotency ở backend nếu người dùng reload, thiết bị khác gửi trùng hoặc mạng retry.

### Cách đặt action cho mutation

~~~typescript
// course-editor.actions.ts
import {
  createActionGroup, props
} from '@ngrx/store';

export interface CourseDraft {
  readonly title: string;
}

export const CourseEditorActions = createActionGroup({
  source: 'Course Editor',
  events: {
    'Save Clicked': props<{
      courseId: string;
      draft: CourseDraft;
    }>()
  }
});

export const CourseSaveApiActions = createActionGroup({
  source: 'Courses API',
  events: {
    'Save Started': props<{
      courseId: string;
      commandId: string;
    }>(),
    'Save Succeeded': props<{
      courseId: string;
      commandId: string;
      savedTitle: string;
    }>(),
    'Save Failed': props<{
      courseId: string;
      commandId: string;
      message: string;
    }>(),
    'Save Outcome Unknown': props<{
      courseId: string;
      commandId: string;
    }>()
  }
});
~~~

Ở ví dụ này, `Save Clicked` chứa **draft người dùng yêu cầu lưu**. `Save Succeeded` chỉ được phát khi hợp đồng API xác nhận server đã lưu, ví dụ endpoint trả record được commit. `Save Failed` cần được định nghĩa rõ trong hệ thống: khi server xác nhận validation/rejection, có thể gọi “rejected” chính xác hơn; khi kết nối mất giữa chừng, **không thể luôn kết luận server chưa commit**. Vì vậy ví dụ có `Save Outcome Unknown` để yêu cầu đối soát.

### HTTP 202 Accepted không phải “đã hoàn tất”

~~~text
UI Save Clicked
    ↓
POST /api/exports
    ↓
HTTP 202 { jobId: "job-9", status: "queued" }
    ↓
API Export Accepted(job-9)       (KHÔNG phải Export Completed)
    ↓
Polling / server event
    ├── Export Completed(job-9, fileId)
    └── Export Failed(job-9, reason)
~~~

Tên action phải phản ánh **điều API đã chứng minh tại thời điểm đó**. Nếu API chỉ xác nhận queue nhận lệnh, phát `Completed` là tuyên bố sai về trạng thái nghiệp vụ.

## 17. Optimistic UI: cập nhật tạm khác kết quả API xác nhận

Một màn hình sửa tiêu đề khóa học muốn hiển thị giá trị mới ngay khi người dùng bấm Lưu, không chờ mạng. Đây là **optimistic update**.

Nếu reducer áp dụng draft ngay khi `Save Clicked`:

~~~typescript
// Pseudocode cho optimistic state transition:
on(CourseEditorActions.saveClicked, (state, { courseId, draft }) => ({
  ...state,
  // optimistic: hiển thị draft ngay, chưa phải API result.
  // Lưu baseline/revision/commandId để có thể giải quyết khi fail.
  pendingCourseId: courseId,
  pendingTitle: draft.title,
  status: 'saving'
}));
~~~

thì UI **đang hiển thị một giả định tạm thời**, chưa thể gọi là server-confirmed data. Cần làm rõ:

- `pendingTitle` là bản tạm; entity canonical đã được backend xác nhận ở `savedTitle` sau success mới là authoritative theo hợp đồng.
- Khi request fail, có nên rollback, giữ draft với thông báo lỗi hay hỏi người dùng?
- Nếu có một edit thứ hai sau edit thứ nhất, rollback nguyên snapshot cũ có làm mất edit mới không?
- Nếu người dùng rời màn hình, lệnh có tiếp tục chạy trong service hay được đối soát từ backend?
- Nếu backend từ chối vì version conflict, có cần hiển thị phiên bản server để merge?

### Vòng đời state khi optimistic

~~~mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Optimistic: UI Save Clicked
    Optimistic --> Committed: API Save Succeeded
    Optimistic --> Rejected: API Save Rejected / Failed rõ ràng
    Optimistic --> Unknown: Mất kết nối, chưa rõ commit
    Rejected --> Idle: Sửa lại / reset draft
    Unknown --> Committed: Query trạng thái xác nhận đã lưu
    Unknown --> Rejected: Query trạng thái xác nhận chưa lưu
    Committed --> Idle: Sẵn sàng edit tiếp
~~~

**Không nên đơn giản gọi `Save Succeeded` từ click handler để đạt hiệu ứng optimistic.** Nếu cần hiển thị ngay, đặt tên action/state riêng cho giả định tạm. Lúc API xác nhận, phát action kết quả thật; khi từ chối, thực hiện logic giải quyết xung đột đúng domain.

### Idempotency và command ID

Một `commandId` ổn định cho **cùng lệnh nghiệp vụ** giúp phía server nhận biết retry nếu backend hỗ trợ idempotency. Nguyên tắc:

1. Một user intent “Lưu tiêu đề X” tạo một logical command ID.
2. Các lần retry của **chính command đó** dùng lại cùng ID theo hợp đồng backend.
3. Một user intent mới “Lưu tiêu đề Y” dùng command ID mới.
4. Server thực thi kiểm tra idempotency/transaction, không dựa vào NgRx action type để biết lệnh đã commit.
5. UI chỉ phát `Succeeded` sau khi kết quả authoritative đã được xác minh.

`requestId` của GET dùng để bảo vệ response hiện hành ở client; `commandId` của mutation có thể là ID nghiệp vụ cần đối soát ở server. Có hệ thống dùng cùng một token cho cả hai mục đích, nhưng phải **định nghĩa rõ hợp đồng**; không mặc định chúng đồng nghĩa.

## 18. Nhiều người dùng hoặc nhiều nguồn cùng cập nhật một entity

Ngay cả khi request ID đúng, dữ liệu backend có thể stale so với một nguồn khác:

~~~text
t0: HTTP GET trả version 12, chưa commit xuống store.
t1: WebSocket phát course version 13, store cập nhật.
t2: Action GET Succeeded(version 12) đến sau.
~~~

`requestId` kiểm tra “có phải request hiện hành của màn hình không”, **không nhất thiết kiểm tra dữ liệu này có mới nhất trong toàn hệ thống không**. Nếu nhiều writer cập nhật cùng entity, cần **server revision/version** hoặc chính sách reconciliation:

~~~typescript
interface VersionedCourse {
  readonly id: string;
  readonly title: string;
  readonly revision: number;
}

function chooseNewest(
  previous: VersionedCourse | undefined,
  incoming: VersionedCourse
): VersionedCourse {
  if (previous && previous.revision > incoming.revision) {
    return previous;
  }
  if (previous && previous.revision === incoming.revision &&
      previous.title !== incoming.title) {
    throw new Error('Cùng revision nhưng nội dung mâu thuẫn');
  }
  return incoming;
}
~~~

**Giả định:** revision tăng đơn điệu do một nguồn authoritative quản lý. Nếu backend không có revision đáng tin, một phép so sánh số do client tự gán không giải quyết race. Tương tự, ETag/optimistic concurrency ở server là phần quan trọng để chống lost update khi hai người cùng sửa.

### Action từ WebSocket không nên giả làm API GET success

Nếu server đẩy một thay đổi sau khi giảng viên sửa tên:

~~~text
[Courses WebSocket] Course Updated
~~~

Đây là một **source khác** với `[Courses API] Detail Load Succeeded`; action nên chứa ID và version của event mới. Cả hai có thể được xử lý bởi cùng reducer/helper `upsertVersionedCourse`, nhưng **không cần đổi tên WebSocket event thành GET success** chỉ để tái sử dụng logic.

## 19. Metadata của action: giữ serializable và có ích để debug

Action thường được ghi trong NgRx DevTools, test logs hoặc instrumentation. Vì vậy payload cần có **dữ liệu đủ để tái hiện logic** nhưng không chứa object runtime không thích hợp.

| Nên có | Tránh đưa vào action nếu không cần |
| --- | --- |
| ID entity, requestId, commandId | `HttpClient` instance, `Subscription` |
| Dữ liệu domain đã được validate | `AbortController`, Promise, callback |
| Error code, message đã chuẩn hóa | Raw `HttpErrorResponse` có nhiều trường không serializable hoặc nhạy cảm |
| Timestamp có nguồn xác định khi cần nghiệp vụ | `Date.now()` được gọi bên trong reducer |
| Version/revision theo server | DOM `Event`, `HTMLElement` |
| Field thay đổi thực sự | Toàn bộ tree state bị clone vào action |

Ví dụ tốt:

~~~typescript
{
  type: '[Courses API] Detail Load Failed',
  courseId: 'course-101',
  requestId: 'detail-17',
  errorMessage: 'Không tải được khóa học. Hãy thử lại.'
}
~~~

Ví dụ cần tránh:

~~~typescript
// Không dispatch nguyên event DOM hoặc đối tượng client:
// store.dispatch(saveClicked({ event: clickEvent, api: http }));
// store.dispatch(loadFailed({ error: rawHttpErrorResponse }));
~~~

**Action source không phải một cơ chế bảo mật.** Đừng đưa token, mật khẩu, dữ liệu nhạy cảm hay raw header authorization vào action logs/devtools. Mọi payload server phải được xác thực/ủy quyền ở backend; phía client chỉ tổ chức state, không tự chứng minh quyền truy cập qua ID.

## 20. Các tình huống “kết quả API” dễ gọi sai tên

| Kết quả thực tế | Action nên diễn đạt | Vì sao |
| --- | --- | --- |
| GET 200 với object hợp lệ | `Detail Load Succeeded` | Dữ liệu đã nhận/validate |
| GET 200 nhưng thiếu ID hoặc sai schema | `Detail Load Failed` hoặc validation-failed event | Không được coi payload sai là success |
| GET 404 | `Detail Not Found` hoặc `Detail Load Failed` với code phù hợp | Có thể là trạng thái domain riêng |
| HTTP timeout trước khi có response | `Detail Load Failed` theo client context | Client không nhận dữ liệu; server có thể vẫn chạy |
| GET A bị `switchMap` thay bằng B | Thường không phát result A | Hủy hợp lệ, không phải lỗi hiển thị A |
| POST 201 với record đã commit | `Save Succeeded` | Backend xác nhận save |
| POST 202 cho job queued | `Save Accepted` hoặc `Job Queued` | Chưa phải completed |
| POST bị mạng ngắt sau khi gửi | `Save Outcome Unknown` nếu không thể phân định | Có thể đã commit |
| API trả 200 nhưng business response `success:false` | Action rejected/failed theo schema domain | Transport success khác nghiệp vụ success |
| HTTP response stale theo revision | Action nhận được nhưng reducer bỏ qua, hoặc event stale riêng nếu cần | Response đến sau không chứng minh mới hơn |

### HTTP error từ request cũ có nên hiện toast?

Nếu người dùng đã rời course A sang B, lỗi A thường không nên đẩy một toast “Tải A thất bại” lên màn hình B. Với `switchMap`, request A bị unsubscribe thì lỗi của inner A không còn phát vào downstream; nếu một callback/Effect khác vẫn dispatch `Failed(A)`, reducer phải bỏ nếu không khớp request ID.

Nếu có hệ thống notification toàn cục phản ứng với mọi `Failed`, nó cũng cần biết **ý nghĩa source và correlation** để không hiển thị lỗi stale. Chặn stale ở **store reducer** nhưng để một Effect khác tự bắn toast từ mọi action failed vẫn có thể gây UX sai.

## 21. Không biến reducer thành nơi thực thi lệnh

Reducer tốt:

~~~typescript
const next = courseDetailReducer(state, action);
// Không HTTP, không timer, không dispatch phụ.
~~~

Reducer có vấn đề:

~~~typescript
// PHẢN VÍ DỤ — không viết reducer như vậy:
function wrongReducer(state: CourseDetailState, action: Action) {
  if (action.type === CourseDetailPageActions.opened.type) {
    // http.get(...).subscribe(...);
    // store.dispatch(...);
    // setTimeout(...);
  }
  return state;
}
~~~

Một reducer là hàm thuần giúp:

- Unit test nhanh và deterministic.
- Debug action timeline trong DevTools.
- Reproduce state transition từ action log với dữ liệu đủ.
- Tránh các side effects chạy lại ngoài ý muốn.
- Tách hành vi “đã được yêu cầu” khỏi “đã hoàn tất”.

**Không dùng `Date.now()` hoặc tạo request ID ngẫu nhiên bên trong reducer** để gắn metadata cho event. Nếu một timestamp/ID cần là một phần state transition có thể replay, hãy tạo nó ở boundary (UI adapter, Effect, service) rồi truyền qua action payload.

## 22. Khi nhiều action result đến liên tiếp: giải thích bằng timeline

Để phân biệt rõ **action phát sinh tại UI** và **action kết quả từ API**, hãy thử đọc một phiên có ba lượt tải:

| Thời điểm | Action hoặc sự kiện | State hợp lệ sau bước đó |
| --- | --- | --- |
| t0 | `[Page] Opened(A)` | `activeCourseId=A`, `status=loading`, chưa có response |
| t1 | `[API] Started(A, r1)` | `activeRequestId=r1` |
| t2 | `[Page] Opened(B)` | `activeCourseId=B`; action success r1 không còn quyền ghi |
| t3 | `[API] Started(B, r2)` | `activeRequestId=r2` |
| t4 | `[Page] Reload Clicked(B)` | Request mới được yêu cầu, r2 trở thành cũ |
| t5 | `[API] Started(B, r3)` | `activeRequestId=r3` |
| t6 | `[API] Succeeded(B, r2)` từ writer khác | Reducer **bỏ qua**, r2 không hiện hành |
| t7 | `[API] Failed(B, r3)` | `status=error`, error thuộc r3 |
| t8 | `[Page] Reload Clicked(B)` | UI yêu cầu retry, lỗi cũ được xóa cho lượt mới |
| t9 | `[API] Started(B, r4)` | `activeRequestId=r4` |
| t10 | `[API] Succeeded(B, r4)` | `status=success`, entity B được lưu |

### State transition phải nhất quán

~~~mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Loading: Page Opened + API Started
    Loading --> Loading: Page Reload Clicked / Started lần mới
    Loading --> Success: API Succeeded đúng requestId
    Loading --> Error: API Failed đúng requestId
    Error --> Loading: Page Reload Clicked
    Success --> Loading: Page Reload Clicked
    Loading --> Idle: Page Closed
    Error --> Idle: Page Closed
    Success --> Idle: Page Closed
    note right of Loading
      API result sai requestId
      không đổi state
    end note
~~~

Đây là state machine **của màn hình GET detail**. Trạng thái `loading` trong reducer có thể xuất hiện ngay khi UI phát `Opened`, trước khi HTTP thực sự subscribe; nếu sản phẩm cần phân biệt “đã nhận intent” và “request đã bắt đầu”, hãy bổ sung trạng thái `requested` hoặc `queued`, thay vì gọi mọi giai đoạn là một sự kiện giống nhau.

## 23. Những lỗi triển khai dễ gặp

| Cách viết/giả định | Hậu quả | Cách thiết kế tốt hơn |
| --- | --- | --- |
| Component dispatch `ApiSucceeded` ngay khi click | UI báo thành công giả | Component chỉ phát Page Clicked/Submitted |
| Effect dispatch `Reload Clicked` sau khi HTTP success | Trộn source và có thể gọi lại request | Effect phát Api Succeeded |
| Cùng tên `[Courses] Update` cho mọi event | Không biết nguồn/ngữ nghĩa | Action theo source + sự kiện |
| Reducer gọi HTTP trực tiếp | Side effect trong pure transition | Chuyển sang Effect/service |
| Reducer tự gọi `Date.now()` để tạo request ID | Không deterministic/replay | Sinh metadata ở boundary |
| Một HTTP 503 làm outer Effect error | Những click sau không hoạt động | Đặt `catchError` trong inner |
| `takeUntil(Page Closed)` đặt ngoài cùng Effect root | Effect không nghe lần mở lại | Hủy inner của từng lượt xem |
| Mỗi response success đều ghi store | A cũ ghi đè B hoặc A mới | Kiểm tra `courseId` và `requestId` |
| Chỉ so `courseId` khi response | A1 vẫn ghi đè A2 cùng ID | Correlation theo attempt |
| Dùng `switchMap` để hủy mọi mutation | Server có thể đã commit POST cũ | Operator và idempotency theo domain |
| HTTP 202 coi là completed | Báo hoàn tất khi job mới queued | Action Accepted, đợi job completion |
| Mạng ngắt coi là POST chưa thực hiện | Retry có thể tạo duplicate | Outcome unknown + status/idempotency |
| Bản nháp optimistic giả làm API success | Cache canonical sai khi server reject | Pending/optimistic state riêng |
| API trả 200 nhưng JSON sai ID vẫn coi success | Entity sai được lưu | Validate payload ở HTTP boundary |
| Action chứa raw `HttpErrorResponse` | Payload khó serialize/chứa dữ liệu nhạy cảm | Error code/message đã chuẩn hóa |
| Selector dispatch action khi được đọc | Loop render/side effect | Selector thuần, component dispatch từ event |
| Component dùng writable Signal copy Store | Hai nguồn sự thật | `Store.selectSignal`/selector |
| Root action `Closed` dùng cho nhiều page instance | Một page hủy request của page khác | Owner ID/feature state theo instance |
| Toast mọi action `Failed` bất kể stale | Báo lỗi A trên màn hình B | Correlate notification với view/request |
| Đã `unsubscribe` nên khẳng định backend dừng | Lẫn client teardown với server | Server logs và cancellation hợp tác |
| Unit test chỉ assert payload success | Bỏ sót action timing và lỗi | Test cả Started, Failed, cancel, retry |

## 24. Checklist code review cho action và reducer

Trước khi duyệt một feature NgRx gọi API:

1. **Nguồn action:** action có tên thể hiện Page/Component, API, WebSocket hay domain workflow thật không?
2. **Ngữ nghĩa:** `Clicked/Opened` có bị gọi nhầm thành `Succeeded` không?
3. **Payload:** UI action có đủ intent và identity nhưng không chứa kết quả giả hoặc DOM event không?
4. **HTTP boundary:** response được validate và error được chuẩn hóa trước khi phát API result không?
5. **Correlation:** mỗi attempt có request ID? A → B → A có được phân biệt không?
6. **Reducer:** mọi transition pure, immutable, không timer/HTTP/random/time phụ thuộc môi trường?
7. **Guards:** action success/failed sai ID hoặc request ID có bị loại tại điểm ghi?
8. **Error recovery:** HTTP fail có làm outer Effect chết không? Có thể retry không?
9. **Cancellation:** `switchMap` có thay GET theo input mới? Closed có hủy inner mà không dừng Effect root?
10. **Cache:** success lưu entity thế nào, có giữ/xóa dữ liệu cũ khi reload theo chính sách rõ không?
11. **UI binding:** component đọc qua selector/Signals và chỉ phát user intent phù hợp?
12. **Concurrent writers:** nếu WebSocket/POST/GET cùng cập nhật entity, revision có được bảo vệ không?
13. **Mutations:** side effect server có dùng idempotency/status khi kết nối không chắc chắn?
14. **Test:** action, reducer, Effect, HTTP cancel, component được kiểm tra đúng tầng?
15. **Bảo mật:** action logs/DevTools có vô tình chứa PII/token hoặc lỗi raw không?
16. **Scoping:** action `Closed` có biết đúng view owner nếu nhiều instance đồng thời không?

### Hỏi đúng trước khi dispatch một action

~~~text
Tôi sắp dispatch "Course Loaded".

1. Tôi đang ở click handler trước HTTP?
   → Đây là intent "Reload Clicked", không phải Loaded.
2. Tôi đang ở Effect sau HTTP 200 với dữ liệu đã validate?
   → Đây có thể là "API Detail Load Succeeded".
3. API chỉ trả 202 queued?
   → Đây là "Accepted", chưa phải completed.
4. Tôi đang áp dụng dữ liệu optimistic trước server?
   → Đây là "Optimistic Applied/Pending".
5. Tôi đang nhận WebSocket push?
   → Đây là action source WebSocket/Server Event.
6. Response có còn đúng activeRequestId và revision?
   → Reducer phải kiểm tra trước khi ghi.
~~~

## 25. Bài tập thực hành: danh sách và chi tiết khóa học

**Tình huống:** ứng dụng Angular/NgRx có hai màn hình:

~~~text
/courses
/courses/:id
~~~

Trang danh sách có nút **Làm mới**. Trang chi tiết mở course theo `:id` và có nút **Tải lại**. API:

~~~text
GET /api/courses
GET /api/courses/:id
PUT /api/courses/:id
~~~

Đầu vào ví dụ cho GET chi tiết:

~~~json
{
  "id": "course-101",
  "title": "Angular Signals",
  "instructorId": "teacher-7"
}
~~~

Giả định:

- GET danh sách trả mảng những Course hợp lệ theo schema trên.
- GET chi tiết có thể trả 200, 404, 503 hoặc body sai ID.
- Router có thể reuse cùng component khi `:id` đổi.
- Khi chuyển từ A sang B, request GET A không còn quyền cập nhật màn hình.
- Khi chọn A → B → A, request A cũ không được ghi đè request A mới.
- Khi người dùng sửa tiêu đề và gửi PUT, server có thể đã lưu dù client mất kết nối.

### Phần A — Phân loại action theo nguồn

Hãy đặt tên và xác định payload cho các sự kiện:

1. Trang danh sách vừa mở.
2. Người dùng bấm **Làm mới danh sách**.
3. HTTP GET danh sách bắt đầu.
4. HTTP GET danh sách thành công với `Course[]`.
5. HTTP GET danh sách trả lỗi 503.
6. Router chuyển từ `/courses/course-101` sang `/courses/course-202`.
7. Người dùng nhấn Tải lại course đang xem.
8. HTTP GET chi tiết trả thành công kèm `requestId`.
9. Người dùng bấm Lưu tiêu đề mới qua PUT.
10. Browser mất kết nối sau khi đã gửi PUT; chưa rõ backend commit hay chưa.

**Không dùng cùng một action `[Courses] Loaded` cho cả bước 1, 2, 4 và 8.** Mỗi bước có source, dữ liệu và thời điểm riêng.

### Phần B — Tạo reducer và Effect

- Dùng `createActionGroup` cho UI actions và API result actions.
- Định nghĩa state gồm `activeCourseId`, `activeRequestId`, `status`, `errorMessage` và `entities`.
- Viết reducer `on(Page.opened)` chỉ đặt ngữ cảnh đang yêu cầu, không tự gán `status='success'`.
- Viết reducer `on(Api.succeeded)` chỉ nhận result trùng `courseId` và `requestId`.
- Viết Effect GET chi tiết có `switchMap`, `catchError` trong inner và `takeUntil(Closed)` trong lượt tải.
- Dùng `Store.selectSignal` hoặc `AsyncPipe` để render theo selector.
- Giải thích vì sao PUT cần commandId/idempotency/status riêng, không tự coi `switchMap` là rollback.

### Phần C — Test bắt buộc

~~~text
T0  UI Opened(A)
T1  API Started(A, r1)
T2  UI Opened(B)
T3  API Started(B, r2)
T4  API Succeeded(A, r1, dataA) [ngoại lai/stale]
T5  API Succeeded(B, r2, dataB)
T6  UI Opened(A)
T7  API Started(A, r3)
T8  API Failed(B, r2, "503") [stale]
T9  API Succeeded(A, r1, dataA) [stale]
T10 API Succeeded(A, r3, dataA_moi)
~~~

Hãy xác nhận:

- Sau T1: `status=loading` và chưa có `success`.
- Sau T4: request A cũ **không** ghi entity A/đổi status của B.
- Sau T5: B thành công.
- Sau T8 và T9: trạng thái A3 **không** bị lỗi B hoặc success A1 làm thay đổi.
- Sau T10: chỉ A3 được ghi nhận là kết quả hiện hành.
- Với `HttpTestingController`, GET A pending bị đánh dấu `cancelled` khi input B đến.
- Sau HTTP 503, một lần reload mới vẫn phát được API success.
- Khi component destroy, nó dispatch `Closed`, nhưng không phát `Succeeded` giả.

### Gợi ý tự đối chiếu: bảng action

| Sự kiện | Nhóm action đề xuất | Source |
| --- | --- | --- |
| Mở danh sách | `List Page Opened` | Courses List Page |
| Click làm mới | `List Refresh Clicked` | Courses List Page |
| Bắt đầu GET danh sách | `List Load Started` | Courses API/workflow |
| GET danh sách thành công | `List Load Succeeded` | Courses API |
| GET danh sách lỗi | `List Load Failed` | Courses API |
| Route chọn course | `Detail Page Opened` | Course Detail Page |
| Tải lại chi tiết | `Detail Reload Clicked` | Course Detail Page |
| GET chi tiết thành công | `Detail Load Succeeded` | Courses API |
| Người dùng lưu PUT | `Save Clicked` | Course Editor |
| Chưa rõ PUT commit | `Save Outcome Unknown` | Courses API/command workflow |

Các tên trên minh họa ngữ nghĩa và có thể khác source strings trong code mẫu, miễn **nhất quán và có diễn giải rõ**. Nếu danh sách và chi tiết dùng hai request đồng thời, **không dùng chung một `activeRequestId` đơn lẻ cho cả hai workflow**; tách state theo list/detail hoặc theo query/owner.

### Tự kiểm tra qua Jasmine

~~~typescript
const opened = courseDetailReducer(
  initialCourseDetailState,
  CourseDetailPageActions.opened({ courseId: 'course-101' })
);
expect(opened.status).toBe('loading');
expect(opened.entities['course-101']).toBeUndefined();

const started = courseDetailReducer(
  opened,
  CoursesApiActions.detailLoadStarted({
    courseId: 'course-101',
    requestId: 'r1'
  })
);

const oldResponse = courseDetailReducer(
  started,
  CoursesApiActions.detailLoadSucceeded({
    courseId: 'course-101',
    requestId: 'r0',
    course: {
      id: 'course-101',
      title: 'Bản cũ',
      instructorId: 'teacher-7'
    }
  })
);

expect(oldResponse).toBe(started); // Loại response stale.
~~~

Các assert chỉ kiểm thử reducer: muốn xác nhận request thực sự được gọi/hủy, hãy dùng **test Effect với `HttpTestingController`**; muốn biết server đã commit PUT hay chưa, cần test/instrumentation backend và giao thức đối soát, không suy ra từ action UI.

## 26. Tài liệu đối chiếu

- [NgRx — Store](https://ngrx.io/guide/store): state, actions và reducer.
- [NgRx — Actions](https://ngrx.io/guide/store/actions): action creators và `createActionGroup`.
- [NgRx — Reducers](https://ngrx.io/guide/store/reducers): phép chuyển state thuần bằng `createReducer`/`on`.
- [NgRx — Effects](https://ngrx.io/guide/effects): lắng nghe action, xử lý side effect và phát result actions.
- [NgRx — Selectors](https://ngrx.io/guide/store/selectors): derived state và memoization.
- [Angular — HTTP requests](https://angular.dev/guide/http/making-requests): `HttpClient` và Observable lifecycle.
- [Angular — HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController`, `TestRequest.cancelled`.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `takeUntilDestroyed` và Signals bridges.

## Tổng kết

**Action do UI phát ghi nhận điều người dùng hoặc màn hình đã yêu cầu; action kết quả từ API ghi nhận điều một request thật sự trả về hoặc không trả về.** Một click **không phải** API success. NgRx Effect làm cầu nối bất đồng bộ, `HttpClient` trả dữ liệu hoặc lỗi, reducer thuần kiểm tra `courseId/requestId` rồi mới cập nhật state, còn selector/`Store.selectSignal` cung cấp dữ liệu cho Angular `OnPush`. Với GET, `switchMap` có thể ngăn kết quả cũ đi vào cùng stream; với mutation, phải phân biệt optimistic state, xác nhận commit, kết quả chưa rõ và idempotency của backend. Thiết kế action theo **đúng source, đúng thời điểm, đúng payload**, sau đó kiểm thử từng tầng, sẽ giúp ứng dụng không báo thành công giả, không ngừng Effect sau một lỗi và không để response cũ ghi đè trạng thái mới.
