# Theo dõi action và effect để chẩn đoán lỗi theo trình tự

Người dùng mở khóa học A, chuyển sang B, rồi quay về A. Trang đôi khi hiển thị thông báo lỗi của B, hoặc một phản hồi A cũ ghi đè nội dung A mới. Trong NgRx DevTools, bạn nhìn thấy các action `Opened`, `Load Started` và `Load Succeeded` nhưng không rõ request nào bị hủy, Effect nào phát response, hoặc vì sao reducer lại đổi state. Khi chỉ nhìn giá trị cuối cùng, lỗi dạng này rất khó tái hiện; khi **lập lại chuỗi sự kiện theo nguồn, thứ tự và correlation ID**, nguyên nhân trở nên rõ ràng.

Bài **“Theo dõi action và effect để chẩn đoán lỗi theo trình tự”** thuộc chương **NgRx Effects** trong module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung tổ chức trạng thái và luồng sự kiện Angular bằng **Signals, RxJS và NgRx**; phối hợp dữ liệu đồng bộ/bất đồng bộ, quản lý subscription, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Bài này xây dựng một phương pháp chẩn đoán có thể lặp lại: **tái dựng timeline UI → action → reducer → Effect → HTTP → result action → reducer → selector → view**, sau đó dùng test để xác nhận hoặc bác bỏ giả thuyết.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt bằng chứng **action đã được dispatch**, **Effect đã bắt đầu xử lý**, **HTTP đã được subscribe** và **state đã được reducer cập nhật**.
2. Đặt tên action theo nguồn: UI, Effects/API, router hoặc server push; truyền `traceId` và `requestId` để đối chiếu từng attempt.
3. Đọc timeline trong Redux/NgRx DevTools và hiểu giới hạn: DevTools không tự hiển thị HTTP đã hủy hay công việc server đã hoàn tất.
4. Instrument Effect và HttpClient theo kiểu có kiểm soát, gắn log với từng request, tránh lộ dữ liệu và không biến log thành side effect nghiệp vụ.
5. Chẩn đoán race A → B → A, `switchMap`/`concatMap`/`mergeMap`/`exhaustMap`, `catchError` sai vị trí, subscription không được dọn và kết quả stale.
6. Phân tích thứ tự `Opened`, `Started`, `Succeeded/Failed` và lý do reducer giữ nguyên state khi `requestId` không khớp.
7. Viết các unit test thuần reducer, Effect test bằng `HttpTestingController` và RxJS marble test để xác nhận thứ tự emission/hủy.
8. Tạo bảng trace tối thiểu có thể tái hiện lỗi, chỉ rõ phạm vi và giới hạn của từng tín hiệu quan sát.

## 1. Chẩn đoán theo timeline, không đoán qua ảnh chụp state cuối

Giả sử hệ thống phát:

~~~text
[Course Detail Page] Opened             (courseId=A)
[Courses API] Detail Load Started       (courseId=A, requestId=r1)
[Course Detail Page] Opened             (courseId=B)
[Courses API] Detail Load Started       (courseId=B, requestId=r2)
[Courses API] Detail Load Succeeded     (courseId=A, requestId=r1)
[Courses API] Detail Load Succeeded     (courseId=B, requestId=r2)
~~~

Có nhiều câu hỏi **không thể trả lời chỉ bằng các dòng trên**:

- Result `A/r1` tới từ Effect hiện hành, một Effect độc lập, WebSocket adapter hay một callback không hỗ trợ hủy?
- Khi user chọn B, HTTP A có thực sự bị unsubscribe không? Hay chỉ là một writer khác còn hoạt động?
- Reducer có kiểm tra `activeRequestId` trước khi lưu A/r1 không?
- Nếu reducer bỏ action stale, một Effect thông báo/toast khác có vẫn phản ứng với `Succeeded(A/r1)` không?
- Selector đang chọn entity theo `activeCourseId` hay đang giữ một bản sao `selectedCourse` cũ?
- Có hai lần mở A (A1 và A2) nhưng cả hai chỉ có cùng `courseId=A` nên bị nhầm không?

Muốn chẩn đoán chính xác, ta cần dữ liệu **ai phát, lúc nào, thuộc lần yêu cầu nào, và có quyền ghi state không**.

### Bốn loại bằng chứng không nên gộp

| Bằng chứng | Điều nó xác nhận | Điều **chưa** thể kết luận |
| --- | --- | --- |
| Action `Opened(A)` trong DevTools | Một action UI đã được đưa qua Store | HTTP đã được gửi |
| Action `Detail Load Started(A,r1)` | Workflow/Effect đã phát sự kiện bắt đầu attempt | Máy chủ đã nhận gói tin |
| Event ở interceptor `HTTP observed/request subscribed` | Pipeline HttpClient đã được subscribe và interceptor đã thấy request | Server đã hoàn thành hay commit |
| Action `Detail Load Succeeded(A,r1)` | Một producer đã dispatch action kết quả | Reducer nhất định đã chấp nhận result hoặc API version là mới nhất |

**Nguyên tắc:** mỗi tầng chỉ khẳng định những gì tầng đó thực sự quan sát được. Không đọc tên `Succeeded` rồi suy rằng máy chủ đã xử lý một lệnh ghi như ý nếu hợp đồng API chỉ trả `202 Accepted`; không thấy `Failed` cũng không chứng minh một request chưa từng bị hủy.

### Sơ đồ chẩn đoán

~~~mermaid
flowchart LR
    UI["Component / Router"]
    ACT["UI action"]
    RED1["Reducer: intent/active ID"]
    EFF["Effect"]
    HTTP["HTTP Observable"]
    RES["API result action"]
    RED2["Reducer: guard + commit"]
    SEL["Selector / Signal"]
    VIEW["OnPush view"]
    UI --> ACT
    ACT --> RED1
    ACT --> EFF
    EFF --> HTTP
    HTTP --> EFF
    EFF --> RES
    RES --> RED2
    RED2 --> SEL
    SEL --> VIEW
~~~

Trong NgRx Store điển hình, Effects quan sát action sau khi reducer đã xử lý action ấy qua pipeline Store. Effect phát action kết quả **mới**, reducer lại xử lý action mới đó. Sơ đồ là luồng logic, không phải phép đo chính xác thời gian từng bước.

## 2. Ba lớp timeline: action, side effect và state

### Lớp 1 — action timeline

Mỗi action có `type` và payload có ngữ nghĩa:

~~~typescript
{
  type: '[Course Detail Page] Reload Clicked',
  courseId: 'course-101',
  traceId: 'flow-42'
}
~~~

NgRx DevTools rất hữu ích để quan sát chuỗi action và ảnh chụp state trước/sau (tùy cấu hình). Nhưng **không có lời hứa DevTools tự quan sát các subscribe/unsubscribe nội bộ của RxJS**.

### Lớp 2 — Effect/HTTP timeline

Điểm này cần biết:

~~~text
Effect nhận flow-42.
Effect tạo attempt requestId=detail-17.
HTTP Observable được subscribe.
HTTP được trả thành công hoặc lỗi.
Subscription hoàn tất hoặc teardown trước khi có kết quả.
~~~

Một `finalize` của RxJS chạy cả khi **complete**, **error** và **unsubscribe**. Vì vậy log `finalize called` không đủ để kết luận “request đã bị hủy”; phải xét **terminal event đã quan sát được hay chưa** và các action thay intent xung quanh.

### Lớp 3 — reducer/selector/view timeline

Một `Detail Load Succeeded(A,r1)` có thể tồn tại trong action log nhưng reducer **bỏ qua**, vì màn hình đã chuyển sang B hoặc attempt hiện hành là A/r3. Khi đó việc UI không thay đổi là **đúng**.

Ngược lại, nếu reducer nhận kết quả A/r1 rồi UI vẫn hiển thị B, vấn đề có thể nằm trong **selector, nguồn state thứ hai, hoặc view lifecycle**. Phải điều tra bằng chứng ở tầng tương ứng, không sửa Effect vô điều kiện.

## 3. Định danh trace: courseId, traceId, requestId, revision

Một lỗi thường xảy ra là dùng mỗi `courseId` làm identity cho cả entity và HTTP attempt:

~~~text
T0: mở A → GET A1
T1: mở B → GET B
T2: mở A → GET A2
T3: GET A1 tới muộn
~~~

Ở T3, `courseId=A` đúng với màn hình, **nhưng A1 không phải lần tải A2**.

| Trường | Diễn giải | Phạm vi |
| --- | --- | --- |
| `courseId` | Entity đang được yêu cầu | Khóa học, ổn định qua nhiều request |
| `traceId` | Một lần user intent/luồng thao tác | Từ UI action đến các event/side effect liên quan |
| `requestId` | Một lần attempt HTTP hoặc tác vụ riêng | Phân biệt retry và A1/A2 |
| `revision`/`etag` | Phiên bản dữ liệu authoritative (nếu server hỗ trợ) | Bảo vệ khỏi response cũ dù attempt đang hợp lệ |
| `ownerId` | View/component instance hoặc feature scope (khi nhiều owner) | Tránh một view hủy request của view khác |

**Tại sao cần cả traceId lẫn requestId?** Một lần click “Thử lại” có thể tạo một chuỗi retry HTTP: cùng flow/trace nhưng mỗi attempt có ID riêng. Ngược lại, retry do người dùng bấm lần mới thường là **intent mới**, có traceId mới. Thiết kế cụ thể phải nhất quán trong cả Effect, action result và log.

### ID generator đơn giản cho ví dụ

~~~typescript
// flow-ids.service.ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class FlowIds {
  private traceSequence = 0;
  private requestSequence = 0;

  nextTrace(): string {
    return 'flow-' + String(++this.traceSequence);
  }

  nextRequest(): string {
    return 'detail-' + String(++this.requestSequence);
  }
}
~~~

Counter này đủ phân biệt các event **trong một phiên chạy của một app instance**. Nó không phải distributed tracing ID hay idempotency key trên server. Nếu cần theo dõi xuyên tab, server, worker hoặc telemetry nhiều process, phải chọn giao thức ID có uniqueness và quyền truy cập phù hợp.

### Vì sao không sinh requestId bên trong reducer?

Reducer cần có tính thuần và tái hiện được:

~~~typescript
// ĐÚNG: reducer chỉ nhận requestId từ action.
// { type: '[Courses API] Detail Load Started',
//   courseId: 'A', traceId: 'flow-1', requestId: 'detail-1' }

// SAI: reducer gọi Math.random(), Date.now() hoặc HTTP
// để tự tạo metadata, khiến replay action không deterministic.
~~~

`FlowIds` thuộc **boundary điều phối** (UI adapter/Effect), không thuộc reducer. Metadata đưa vào action nên là string/number serializable, không phải đối tượng `Subscription` hoặc `HttpRequest`.

## 4. Hợp đồng action cho một phiên chẩn đoán

Tạo hai nhóm action phản ánh **nguồn sự kiện**.

~~~typescript
// course-trace.actions.ts
import {
  createActionGroup, emptyProps, props
} from '@ngrx/store';

export interface Course {
  readonly id: string;
  readonly title: string;
  readonly instructorId: string;
}

export const DetailPageActions = createActionGroup({
  source: 'Course Detail Page',
  events: {
    'Opened': props<{
      courseId: string;
      traceId: string;
    }>(),
    'Reload Clicked': props<{
      courseId: string;
      traceId: string;
    }>(),
    'Closed': emptyProps()
  }
});

export const DetailApiActions = createActionGroup({
  source: 'Courses API',
  events: {
    'Detail Load Started': props<{
      courseId: string;
      traceId: string;
      requestId: string;
    }>(),
    'Detail Load Succeeded': props<{
      courseId: string;
      traceId: string;
      requestId: string;
      course: Course;
    }>(),
    'Detail Load Failed': props<{
      courseId: string;
      traceId: string;
      requestId: string;
      message: string;
    }>()
  }
});
~~~

Một action `Opened` chỉ nói user/router muốn xem Course; `Detail Load Started` do workflow phát khi tạo attempt; `Succeeded/Failed` có correlation để reducer chấp nhận hoặc bỏ.

~~~typescript
DetailPageActions.opened({
  courseId: 'A', traceId: 'flow-1'
});

DetailApiActions.detailLoadStarted({
  courseId: 'A',
  traceId: 'flow-1',
  requestId: 'detail-1'
});

DetailApiActions.detailLoadSucceeded({
  courseId: 'A',
  traceId: 'flow-1',
  requestId: 'detail-1',
  course: {
    id: 'A',
    title: 'Angular Signals',
    instructorId: 'teacher-7'
  }
});
~~~

**Không dùng một action `[Courses] Set Data` cho cả nhiều nguồn**, vì khi đọc DevTools sẽ không biết dữ liệu đến từ HTTP, cache, WebSocket hay UI optimistic edit. Source của action là thỏa thuận kiến trúc: TypeScript không có cơ chế ngăn mọi caller khác tự dispatch `Succeeded`, nên reducer vẫn phải kiểm tra payload/identity.

## 5. State machine: yêu cầu hiện hành và dữ liệu cache

Một state đủ để chẩn đoán màn hình GET chi tiết:

~~~typescript
// course-trace.reducer.ts — phần model
import { Course } from './course-trace.actions';

export type DetailStatus =
  | 'idle'
  | 'loading'
  | 'success'
  | 'error';

export interface DetailState {
  readonly activeCourseId: string | null;
  readonly activeTraceId: string | null;
  readonly activeRequestId: string | null;
  readonly status: DetailStatus;
  readonly errorMessage: string | null;
  readonly entities: Readonly<Record<string, Course | undefined>>;
}

export const initialDetailState: DetailState = {
  activeCourseId: null,
  activeTraceId: null,
  activeRequestId: null,
  status: 'idle',
  errorMessage: null,
  entities: Object.create(null) as Record<string, Course | undefined>
};
~~~

`entities` có thể giữ cache Course A sau khi chuyển sang B; `activeCourseId` không nhất thiết trùng mọi ID trong bảng. Một action success chỉ được **ghi** khi khớp cả request hiện hành; riêng `revision` của Course có thể cần một guard bổ sung nếu WebSocket đồng thời sửa entity.

### Reducer có guard ở thời điểm commit

~~~typescript
// course-trace.reducer.ts — nối tiếp phần model
import { createReducer, on } from '@ngrx/store';
import {
  DetailPageActions, DetailApiActions
} from './course-trace.actions';

function isActive(
  state: DetailState,
  event: {
    readonly courseId: string;
    readonly traceId: string;
    readonly requestId: string;
  }
): boolean {
  return state.status === 'loading' &&
    state.activeCourseId === event.courseId &&
    state.activeTraceId === event.traceId &&
    state.activeRequestId === event.requestId;
}

export const detailReducer = createReducer(
  initialDetailState,
  on(
    DetailPageActions.opened,
    DetailPageActions.reloadClicked,
    (state, { courseId, traceId }): DetailState => ({
      ...state,
      activeCourseId: courseId,
      activeTraceId: traceId,
      activeRequestId: null,
      status: 'loading',
      errorMessage: null
    })
  ),
  on(DetailApiActions.detailLoadStarted,
    (state, event): DetailState => {
      if (state.activeCourseId !== event.courseId ||
          state.activeTraceId !== event.traceId) return state;

      return {
        ...state,
        activeRequestId: event.requestId,
        status: 'loading',
        errorMessage: null
      };
    }
  ),
  on(DetailApiActions.detailLoadSucceeded,
    (state, event): DetailState => {
      if (!isActive(state, event) ||
          event.course.id !== event.courseId) {
        return state;
      }

      return {
        ...state,
        status: 'success',
        errorMessage: null,
        entities: {
          ...state.entities,
          [event.course.id]: event.course
        }
      };
    }
  ),
  on(DetailApiActions.detailLoadFailed,
    (state, event): DetailState =>
      isActive(state, event)
        ? {
            ...state,
            status: 'error',
            errorMessage: event.message
          }
        : state
  ),
  on(DetailPageActions.closed,
    (state): DetailState => ({
      ...state,
      activeCourseId: null,
      activeTraceId: null,
      activeRequestId: null,
      status: 'idle',
      errorMessage: null
    })
  )
);
~~~

Một phần quan trọng của chẩn đoán là **action result có thể xuất hiện trong action timeline nhưng reducer trả nguyên state**. Khi `Succeeded(A,r1)` đến sau `Started(A,r3)`, reducer bỏ action r1: đây là trạng thái **được bảo vệ đúng**, không phải “ngẫu nhiên mất dữ liệu”.

Guard còn đòi `status==='loading'`: sau khi attempt đã kết thúc bằng `success` hoặc `error`, một result thứ hai có cùng request ID không được đảo lại trạng thái. Khi chủ động retry, UI phát action mới rồi Effect tạo request ID mới. Đây là policy **mỗi attempt chỉ có một terminal outcome** của màn hình GET; một workflow phát nhiều partial results cần state machine khác phù hợp.

### Reducer không phát log side effect

Hàm reducer phải thuần. Nếu muốn biết nó đã nhận hay từ chối action nào, test trực tiếp hàm reducer hoặc dùng instrumentation của Store ở chế độ debug. Tránh `console.log`, `Date.now()`, dịch vụ HTTP hoặc tạo ID bên trong reducer production: replay action sẽ khó kiểm soát và log có thể chạy lại khi công cụ DevTools tái dựng state.

## 6. Chẩn đoán sự kiện A → B → A

Giả sử mỗi lần mở route là một trace và một HTTP attempt mới:

~~~text
01 UI Opened(A, flow-1)
02 API Started(A, flow-1, detail-1)
03 HTTP subscribe A/detail-1
04 UI Opened(B, flow-2)
05 HTTP teardown A/detail-1, chưa có terminal outcome
06 API Started(B, flow-2, detail-2)
07 HTTP subscribe B/detail-2
08 UI Opened(A, flow-3)
09 HTTP teardown B/detail-2, chưa có terminal outcome
10 API Started(A, flow-3, detail-3)
11 HTTP subscribe A/detail-3
12 API Succeeded(A, flow-1, detail-1) do một writer cũ (giả định)
13 Reducer bỏ result detail-1: active request là detail-3
14 API Succeeded(A, flow-3, detail-3)
15 Reducer chấp nhận result detail-3
~~~

**Cần phân biệt rõ:** nếu cả ba GET chạy trong **cùng Effect có `switchMap` đúng cách**, HTTP A/detail-1 đã bị unsubscribe nên thông thường sẽ **không phát `Succeeded(A,detail-1)`** từ chính pipeline đó. Bước 12 mô tả *một nguồn phát độc lập hoặc callback không tuân thủ cancellation*, nhằm kiểm thử **guard bổ sung ở reducer**.

~~~mermaid
sequenceDiagram
    actor U as User/Router
    participant Store as NgRx Store
    participant Effect as Effect
    participant HTTP as HttpClient
    U->>Store: Opened(A, flow-1)
    Store->>Effect: UI action sau reducer
    Effect->>Store: Started(A, detail-1)
    Effect->>HTTP: GET A
    U->>Store: Opened(B, flow-2)
    Store->>Effect: UI action
    Effect-->>HTTP: unsubscribe A
    Effect->>Store: Started(B, detail-2)
    Effect->>HTTP: GET B
    U->>Store: Opened(A, flow-3)
    Effect-->>HTTP: unsubscribe B
    Effect->>Store: Started(A, detail-3)
    Effect->>HTTP: GET A mới
    Note over Store,Effect: Result A/detail-1 từ nguồn độc lập là stale
    HTTP-->>Effect: A/detail-3 thành công
    Effect->>Store: Succeeded(A, detail-3)
    Store->>Store: guard requestId, lưu A mới
~~~

Nếu chỉ log `courseId=A` mà không log `traceId`/`requestId`, một người phân tích có thể nhầm response A1 là của A3, sửa sai `switchMap` hoặc reducer. Từ timeline có correlation, mỗi sự kiện có nguồn rõ.

## 7. Một hệ thống trace cục bộ có giới hạn và không lưu payload nhạy cảm

Khi DevTools mới cho biết danh sách action, ta có thể thêm một **diagnostic recorder** để ghi những mốc chỉ có Effect/HTTP biết. Recorder không quyết định state nghiệp vụ, không dispatch action và không lưu toàn bộ response.

### Event trace tối thiểu

~~~typescript
// trace-recorder.service.ts
import { Injectable, isDevMode } from '@angular/core';

export type TraceStage =
  | 'effect_received'
  | 'http_subscribed'
  | 'api_decoded'
  | 'api_error'
  | 'inner_teardown'
  | 'interceptor_seen'
  | 'http_response'
  | 'interceptor_error'
  | 'interceptor_teardown';

export interface TraceEntry {
  readonly ordinal: number;
  readonly stage: TraceStage;
  readonly courseId: string;
  readonly traceId: string;
  readonly requestId: string;
  readonly outcome?: 'success' | 'error' | 'unsettled';
  readonly httpStatus?: number;
}

type NewTraceEntry = Omit<TraceEntry, 'ordinal'>;

@Injectable({ providedIn: 'root' })
export class TraceRecorder {
  private sequence = 0;
  private readonly buffer: TraceEntry[] = [];
  private readonly capacity = 200;

  record(entry: NewTraceEntry): void {
    if (!isDevMode()) return; // Ví dụ chỉ thu thập ở development.

    this.buffer.push({
      ordinal: ++this.sequence,
      ...entry
    });
    if (this.buffer.length > this.capacity) {
      this.buffer.shift();
    }
  }

  snapshot(): readonly TraceEntry[] {
    return [...this.buffer];
  }

  clear(): void {
    this.buffer.length = 0;
  }
}
~~~

Ý nghĩa:

- `ordinal` là thứ tự **recorder local đã ghi nhận**, không phải global order qua browser, backend và nhiều tab.
- `capacity=200` ngăn một recorder root giữ log vô hạn trong memory.
- Không ghi response body, token, cookie, URL đầy đủ hoặc lỗi raw. Những field nhận dạng như `courseId` cũng phải được xem xét trong chính sách dữ liệu của sản phẩm; nếu chúng nhạy cảm, hãy pseudonymize/giới hạn môi trường log.
- Ghi log ở development không có nghĩa được mặc định gửi telemetry ra bên ngoài.
- `isDevMode()` chỉ phù hợp ví dụ; hệ thống production nếu thật sự cần telemetry phải có sampling, bảo mật, retention và consent/control đúng chính sách tổ chức.

**Cảnh báo:** một recorder thêm log không làm HTTP chậm lại theo ý nghĩa nghiệp vụ, nhưng bản thân instrumentation vẫn tốn CPU/memory. Hãy tắt hoặc giảm lượng thông tin ở production và tránh gọi `console.log` với toàn bộ state ở mỗi action.

## 8. HTTP service: decode payload trước khi phát success

NgRx Effect không nên coi mọi HTTP 200 là dữ liệu đúng. Ta tạo service nhận `courseId` và context trace, rồi kiểm tra JSON.

~~~typescript
// course-api.service.ts
import {
  HttpClient, HttpContext, HttpContextToken,
  HttpErrorResponse
} from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { map, Observable } from 'rxjs';
import { Course } from './course-trace.actions';

export interface CourseRequestContext {
  readonly courseId: string;
  readonly traceId: string;
  readonly requestId: string;
}

export const COURSE_TRACE_CONTEXT =
  new HttpContextToken<CourseRequestContext | null>(() => null);

function decodeCourse(value: unknown, expectedId: string): Course {
  if (!value || typeof value !== 'object') {
    throw new Error('Course response không phải object');
  }
  const row = value as Record<string, unknown>;
  const id = row['id'];
  const title = row['title'];
  const instructorId = row['instructorId'];

  if (id !== expectedId ||
      typeof title !== 'string' ||
      typeof instructorId !== 'string') {
    throw new Error('Response sai schema hoặc không khớp Course ID');
  }
  return { id: expectedId, title, instructorId };
}

export function toSafeCourseError(error: unknown): string {
  if (error instanceof HttpErrorResponse) {
    if (error.status === 404) return 'Không tìm thấy khóa học.';
    if (error.status === 0) {
      return 'Không kết nối được máy chủ.';
    }
  }
  return 'Không tải được khóa học. Hãy thử lại.';
}

@Injectable({ providedIn: 'root' })
export class CourseApi {
  private readonly http = inject(HttpClient);

  getDetail(
    courseId: string,
    context: CourseRequestContext
  ): Observable<Course> {
    return this.http.get<unknown>(
      '/api/courses/' + encodeURIComponent(courseId),
      {
        context: new HttpContext().set(
          COURSE_TRACE_CONTEXT,
          context
        )
      }
    ).pipe(
      map(raw => decodeCourse(raw, courseId))
    );
  }
}
~~~

**Phạm vi của HttpContext:** metadata ở `HttpContext` được truyền **trong request pipeline của Angular HttpClient**, không tự chuyển thành HTTP header gửi qua mạng. Nếu một hệ thống distributed tracing cần liên hệ với backend, phải thiết kế header/tracing propagation được phép và phù hợp với chính sách bảo mật.

Thực tế, một `HttpInterceptor` có thể nhìn thấy status 200 trước khi `decodeCourse` chạy. Do đó **interceptor nhận HTTP 200** và **Effect phát Succeeded** là hai sự kiện khác nhau. Nếu body sai schema, service ném error và Effect phải phát `Failed` dù transport trả 200.

## 9. Instrument Effect mà không biến recorder thành nguồn state thứ hai

Effect sẽ ghi mốc `effect_received`, `http_subscribed`, `api_decoded`, `api_error` và `inner_teardown`.

~~~typescript
// course-trace.effects.ts
import { inject } from '@angular/core';
import { Action } from '@ngrx/store';
import {
  Actions, createEffect, ofType
} from '@ngrx/effects';
import {
  catchError, concat, defer, finalize, map,
  Observable, of, switchMap, takeUntil, tap
} from 'rxjs';
import {
  DetailPageActions, DetailApiActions
} from './course-trace.actions';
import { CourseApi, toSafeCourseError } from './course-api.service';
import { FlowIds } from './flow-ids.service';
import { TraceRecorder } from './trace-recorder.service';

export function courseDetailFlow(
  actions$: Observable<Action>,
  api: CourseApi,
  ids: FlowIds,
  diagnostics: TraceRecorder
): Observable<Action> {
  return actions$.pipe(
    ofType(
      DetailPageActions.opened,
      DetailPageActions.reloadClicked
    ),
    switchMap(({ courseId, traceId }) => {
      const requestId = ids.nextRequest();
      const key = { courseId, traceId, requestId };
      let terminal: 'pending' | 'success' | 'error' = 'pending';

      diagnostics.record({
        ...key,
        stage: 'effect_received'
      });

      const result$ = defer(() => {
        // Đúng thời điểm Observable được subscribe,
        // không chỉ lúc tạo một function HTTP.
        diagnostics.record({
          ...key,
          stage: 'http_subscribed'
        });
        return api.getDetail(courseId, key);
      }).pipe(
        tap({
          next: () => diagnostics.record({
            ...key,
            stage: 'api_decoded'
          })
        }),
        map(course => {
          terminal = 'success';
          return DetailApiActions.detailLoadSucceeded({
            ...key,
            course
          });
        }),
        catchError(error => {
          terminal = 'error';
          diagnostics.record({
            ...key,
            stage: 'api_error'
          });
          return of(DetailApiActions.detailLoadFailed({
            ...key,
            message: toSafeCourseError(error)
          }));
        }),
        finalize(() => {
          diagnostics.record({
            ...key,
            stage: 'inner_teardown',
            outcome:
              terminal === 'pending' ? 'unsettled' : terminal
          });
        })
      );

      return concat(
        of(DetailApiActions.detailLoadStarted(key)),
        result$
      ).pipe(
        // Hủy inner của lượt xem này khi page đóng.
        takeUntil(actions$.pipe(
          ofType(DetailPageActions.closed)
        ))
      );
    })
  );
}

export const loadCourseDetailEffect = createEffect(
  (
    actions$ = inject(Actions),
    api = inject(CourseApi),
    ids = inject(FlowIds),
    diagnostics = inject(TraceRecorder)
  ) => courseDetailFlow(actions$, api, ids, diagnostics),
  { functional: true }
);

export const courseTraceEffects = {
  loadCourseDetailEffect
};
~~~

### Vì sao phải có defer?

`HttpClient.get` trả cold Observable. Việc tạo Observable chưa đồng nghĩa có HTTP đang chạy. `defer` đặt mốc `http_subscribed` ngay khi phần HTTP pipeline trong inner được subscribe. Từ đó ta không nhầm một action UI đã dispatch với một request mà code thực sự subscribe.

### Vì sao Started nằm trước HTTP?

`concat(of(Started), result$)` emit action `Started` rồi mới subscribe `result$`. Nhờ vậy trong **luồng output của Effect**, `Started` có trước `Succeeded/Failed`, kể cả một fake API trả `of(course)` đồng bộ. Đây là **thứ tự emission**, không bảo đảm máy chủ đã nhận request khi reducer hiển thị loading.

### Vì sao catchError nằm trong HTTP inner?

`catchError` bắt lỗi `HttpClient` và cả lỗi `decodeCourse` (nếu ném trong Observable pipeline), chuyển chúng thành `Detail Load Failed` **mà không làm hoàn tất outer Actions stream**. Nếu đặt `catchError` ở ngoài toàn bộ `actions$.pipe(...)` rồi trả một `of(Failed)`, effect có thể complete sau lần lỗi đầu tiên và không xử lý lần click tiếp theo.

### Finalize đang ghi gì?

`inner_teardown` được record khi response pipeline đóng:

- `outcome='success'`: pipeline đã emit success trước teardown.
- `outcome='error'`: pipeline đã bắt lỗi và emit failed trước teardown.
- `outcome='unsettled'`: pipeline đóng **trước khi quan sát terminal success/error**. Thường do `switchMap` thay intent hoặc `Closed`, nhưng cũng có thể do owner teardown hoặc nguồn khác unsubscribe.

**Không viết `finalize(() => dispatch(Failed))`.** Hủy một GET cũ để tải GET mới không phải lỗi HTTP. Nếu cần phân biệt lý do cancellation chính xác, instrumentation phải có event/metadata lifecycle riêng và quan sát action nguyên nhân; `finalize` tự thân không cung cấp lý do.

### Chi tiết quan trọng về lỗi:

Đoạn code `catchError` phát failed rồi để result$ complete. Effect root vẫn sống; `takeUntil(Closed)` đặt trên **inner** không làm outer complete. Đây là hai quyết định ở đúng ranh giới vòng đời.

## 10. Quan sát HttpClient bằng interceptor

Khi cần kiểm tra “Effect có thực sự đi qua HttpClient?”, dùng interceptor như một **điểm đo bổ sung**, không coi nó là server log.

~~~typescript
// course-trace.interceptor.ts
import { inject } from '@angular/core';
import {
  HttpEventType, HttpInterceptorFn
} from '@angular/common/http';
import { finalize, tap } from 'rxjs';
import {
  COURSE_TRACE_CONTEXT
} from './course-api.service';
import { TraceRecorder } from './trace-recorder.service';

export const courseTraceInterceptor: HttpInterceptorFn =
  (request, next) => {
    const key = request.context.get(COURSE_TRACE_CONTEXT);
    if (!key) return next(request);

    const diagnostics = inject(TraceRecorder);
    diagnostics.record({
      ...key,
      stage: 'interceptor_seen'
    });

    return next(request).pipe(
      tap({
        next: event => {
          if (event.type === HttpEventType.Response) {
            diagnostics.record({
              ...key,
              stage: 'http_response',
              httpStatus: event.status
            });
          }
        },
        error: () => diagnostics.record({
          ...key,
          stage: 'interceptor_error'
        })
      }),
      finalize(() => diagnostics.record({
        ...key,
        stage: 'interceptor_teardown'
      }))
    );
  };
~~~

Đăng ký ở ứng dụng standalone:

~~~typescript
// app.config.ts — ví dụ tối thiểu
import {
  ApplicationConfig, isDevMode
} from '@angular/core';
import {
  provideHttpClient, withInterceptors
} from '@angular/common/http';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import {
  provideStoreDevtools
} from '@ngrx/store-devtools';
import { detailReducer } from './course-trace.reducer';
import { courseTraceEffects } from './course-trace.effects';
import { courseTraceInterceptor } from './course-trace.interceptor';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(
      withInterceptors([courseTraceInterceptor])
    ),
    provideStore({ courseDetail: detailReducer }),
    provideEffects(courseTraceEffects),
    ...(isDevMode()
      ? [provideStoreDevtools({
          maxAge: 50,
          trace: true,
          traceLimit: 20
        })]
      : [])
  ]
};
~~~

`provideStoreDevtools` cần gói `@ngrx/store-devtools` được cài đặt tương ứng với phiên bản NgRx. `trace:true` có chi phí thu thập stack trace; chỉ bật khi chẩn đoán. Không đưa DevTools instrumentation vào production chỉ để dễ đọc lỗi rồi vô tình giữ payload nhạy cảm.

### Phải đọc log interceptor như thế nào?

| Mốc | Diễn giải cẩn trọng |
| --- | --- |
| `interceptor_seen` | Request đã đi vào functional interceptor |
| `http_response(status=200)` | Interceptor quan sát response HTTP 200 |
| `api_decoded` | Service đã validate/convert payload và emit Course |
| `inner_teardown(outcome=success)` | Response pipeline Effect đã emit success và dọn |
| `interceptor_teardown` | Pipeline interceptor đã đóng; có thể complete/error/unsubscribe |

Nếu có `http_response(200)` nhưng **không có `api_decoded`**, hãy kiểm tra `decodeCourse` hoặc operator sau interceptor. Nếu chỉ có `http_subscribed` mà **không có `interceptor_seen`**, cần kiểm tra cấu hình provider, interceptor chain, fake service, hoặc request có thực sự dùng instance HttpClient đã cấu hình hay không.

**Lưu ý:** thứ tự `finalize` ở những tầng nested không phải bằng chứng tổng quát về server delivery. Log local chỉ là điểm quan sát trong code client; để biết server có nhận/hoàn thành request, cần server-side instrumentation/correlation được triển khai có chủ đích.

## 11. Component chỉ phát action UI, không tự tạo API result

Một component Angular `OnPush` có thể chuyển ý định từ Router và nút Tải lại thành action. Nó không gọi API trực tiếp, không dispatch `Succeeded` từ click handler, và chỉ đọc state từ Store selector.

### Selector cho giao diện

~~~typescript
// course-trace.selectors.ts
import {
  createFeatureSelector, createSelector
} from '@ngrx/store';
import { Course } from './course-trace.actions';
import { DetailState } from './course-trace.reducer';

export type DetailView =
  | { kind: 'idle' }
  | { kind: 'loading'; courseId: string }
  | { kind: 'ready'; courseId: string; course: Course }
  | { kind: 'error'; courseId: string; message: string };

export const selectDetailState =
  createFeatureSelector<DetailState>('courseDetail');

export const selectDetailView = createSelector(
  selectDetailState,
  (state): DetailView => {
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
    if (state.status === 'success' && course) {
      return { kind: 'ready', courseId: id, course };
    }
    return { kind: 'idle' };
  }
);
~~~

Selector hoàn toàn **thuần** và không biết HTTP nào đang hoạt động. Trong ví dụ, nếu GET lỗi, state vẫn có thể giữ Course cũ trong `entities`, nhưng selector hiện `error` theo policy màn hình. Một ứng dụng muốn stale-while-revalidate có thể đưa `cachedCourse` vào union rõ ràng thay vì tự kết luận bất kỳ cached entity nào cũng là response mới.

### Component standalone

~~~typescript
// course-detail-page.component.ts
import {
  ChangeDetectionStrategy, Component,
  inject, OnDestroy
} from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { Store } from '@ngrx/store';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { distinctUntilChanged, map } from 'rxjs';
import { DetailPageActions } from './course-trace.actions';
import { FlowIds } from './flow-ids.service';
import { selectDetailView } from './course-trace.selectors';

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
          <button type="button" (click)="reload()">
            Thử tải lại
          </button>
        }
        @case ('ready') {
          <h1>{{ current.course.title }}</h1>
          <p>Mã khóa: {{ current.courseId }}</p>
          <button type="button" (click)="reload()">
            Tải lại
          </button>
        }
        @case ('error') {
          <p role="alert">{{ current.message }}</p>
          <button type="button" (click)="reload()">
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
  private readonly ids = inject(FlowIds);

  readonly view = this.store.selectSignal(selectDetailView);

  constructor() {
    this.route.paramMap.pipe(
      map(params => params.get('id')),
      distinctUntilChanged(),
      takeUntilDestroyed()
    ).subscribe(courseId => {
      if (courseId === null) {
        this.store.dispatch(DetailPageActions.closed());
        return;
      }
      this.store.dispatch(DetailPageActions.opened({
        courseId,
        traceId: this.ids.nextTrace()
      }));
    });
  }

  reload(): void {
    const current = this.view();
    if (current.kind === 'idle') return;

    this.store.dispatch(DetailPageActions.reloadClicked({
      courseId: current.courseId,
      traceId: this.ids.nextTrace()
    }));
  }

  ngOnDestroy(): void {
    this.store.dispatch(DetailPageActions.closed());
  }
}
~~~

**Chú ý về chủ sở hữu:** ví dụ giả định chỉ có **một trang chi tiết** dùng feature `courseDetail` tại một thời điểm. Nếu nhiều panel cùng hiển thị các Course, một `Closed` không có `ownerId` có thể vô tình hủy request của panel khác. Khi đó phải phân vùng state/Effect theo owner, hoặc dùng `Closed({ownerId})` và chỉ hủy đúng owner.

### Router reuse và traceId

Angular Router có thể tái sử dụng cùng component khi `:id` đổi. Vì vậy component nghe `paramMap` (không chỉ đọc snapshot lần đầu), và mỗi lần ID đổi tạo **traceId mới**. `distinctUntilChanged` loại những emission cùng ID liên tiếp nếu UI không thực sự đổi entity. Nút Tải lại vẫn tạo action riêng dù ID không đổi.

Trong một ứng dụng có route khác được active mà component này bị destroy, `Closed` xóa quyền ghi của request cũ. NgRx Effect root vẫn sống; khi mở lại, action `Opened` mới vẫn được xử lý.

## 12. Đọc NgRx DevTools theo chuỗi thay vì chỉ chọn action cuối

Một phiên điều tra có thể thực hiện theo trình tự:

1. **Tái hiện đầu vào**: ghi rõ người dùng làm gì, route nào, tốc độ mạng/throttling và dữ liệu ID.
2. **Chọn action nguồn**: tìm `[Course Detail Page] Opened` hoặc `Reload Clicked` của lượt thao tác.
3. **Đối chiếu correlation**: xem `traceId` trong action UI; tìm `Started` có cùng trace, và `requestId` mà Effect tạo.
4. **Kiểm tra state ngay sau Started**: `activeCourseId`/`activeTraceId`/`activeRequestId` phải khớp.
5. **Xem log Effect/HTTP**: có `http_subscribed` không, có HTTP response hay error không, có teardown unsettled không?
6. **Tìm result action**: `Succeeded/Failed` có cùng trace/request không? Nó đến trước hay sau action mở route khác?
7. **Đối chiếu state trước/sau result**: reducer chấp nhận hay trả nguyên state khi correlation không khớp?
8. **Nếu state đúng mà view sai**: kiểm tra selector, Signal bridge, OnPush template, local copy và `track` theo entity ID.
9. **Kết luận với bằng chứng**: chỉ rõ tại mốc nào dự kiến và thực tế bắt đầu khác nhau.

### Bảng quan sát ví dụ

| Thứ tự | Action DevTools | Correlation | State sau reducer |
| --- | --- | --- | --- |
| 1 | `Opened(A)` | `flow-1` | `active=A, trace=flow-1, req=null, loading` |
| 2 | `Started(A)` | `flow-1/detail-1` | `active=A, req=detail-1` |
| 3 | `Opened(B)` | `flow-2` | `active=B, req=null, loading` |
| 4 | `Started(B)` | `flow-2/detail-2` | `active=B, req=detail-2` |
| 5 | `Succeeded(A)` từ writer cũ | `flow-1/detail-1` | **Không đổi** |
| 6 | `Succeeded(B)` | `flow-2/detail-2` | `active=B, success, entities[B] mới` |

Nếu ở hàng 5 state **có đổi**, cần xem guard reducer, source action khác và cách merge entity. Nếu ở hàng 6 state đúng nhưng template vẫn hiện A, cần chuyển sang kiểm tra selector/view thay vì tiếp tục sửa request A.

### Vì sao không thấy HTTP trong DevTools?

DevTools chủ yếu quan sát **Redux/NgRx actions và state transitions**, không tự theo dõi toàn bộ pipeline `HttpClient`, RxJS subscription hay network tab. Hãy bổ sung bằng:

- Browser Network tab: URL/method/status/timing, trạng thái client cancellation nếu công cụ hiển thị.
- Interceptor `HttpContext`: request đã qua pipeline và response transport.
- Effect diagnostics: subscribe, decode, error, teardown.
- Server-side logs/traces: đã nhận request, query đã chạy, transaction đã commit hay chưa.

**Không đồng nhất đồng hồ của những hệ thống khác nhau.** Một timestamp client và timestamp server có offset/độ trễ mạng; correlation và quan hệ nhân quả giữa event thường đáng tin hơn việc chỉ sort nhiều log theo thời gian đồng hồ tuyệt đối. Trong cùng Recorder, `ordinal` cho biết thứ tự ghi vào buffer local, không phải total order toàn hệ thống.

## 13. Bảng chẩn đoán theo điểm mất tín hiệu

| Triệu chứng | Kiểm tra trước tiên | Giả thuyết thường gặp |
| --- | --- | --- |
| Click không có UI action | Event handler, disabled state, overlay, test DOM event | Click không đi tới `dispatch` |
| Có UI action, không có Started | `provideEffects`, `ofType`, Effect có bị complete không | Effect chưa đăng ký, filter action sai hoặc outer stream chết |
| Có Started, không có `http_subscribed` | `concat`/`switchMap`/`takeUntil`, đường return | Inner chưa subscribe, bị hủy đồng bộ, hoặc Effect logic rẽ nhánh |
| Có `http_subscribed`, không có interceptor | Provider HttpClient, fake API, interceptor registration | Sai HttpClient instance/chain, hoặc request chưa đi qua interceptor |
| Có interceptor HTTP 200, không có `api_decoded` | Runtime decode, operator sau HTTP | Payload sai schema hoặc decoder ném lỗi |
| Có `api_error` và Failed, nhưng click sau không chạy | Placement `catchError` | Outer Effect bị hoàn tất/throw ra ngoài |
| HTTP A bị teardown unsettled khi mở B | `switchMap` và action Opened(B) | Hủy A theo chính sách latest-only — thường bình thường |
| Có Succeeded trong DevTools nhưng state không đổi | Guard `requestId/traceId/courseId` | Reducer chủ động bỏ stale result |
| State đổi đúng, UI không đổi | Selector, NgRx registration key, local state copy, Signal binding | View không đọc đúng state hoặc selector memoize sai do mutation |
| UI nhảy lại A sau B | Nhiều writer, Promise không abort, thiếu guard | Stale A ghi vào state |
| Lỗi của A hiện trên trang B | Notification Effect không kiểm tra correlation | Toast/listener toàn cục xử lý Failed stale |
| API gọi hai lần cho một click | Nhiều Effects/subscriptions, duplicated dispatch, interceptor retry | Không xác định được owner/request source |
| Test bị treo khi destroy | `takeUntilDestroyed`/subscription teardown, fakeAsync timer | Inner timer/Observable chưa dọn hoặc clock test chưa flush |

**Cách dùng bảng:** chọn **mốc đầu tiên không xuất hiện** trong timeline dự kiến; không sửa cả năm tầng khi chỉ có một boundary bị sai.

## 14. Những sai lầm về operator làm timeline khó hiểu

### switchMap: mới nhất thắng cho GET detail

~~~typescript
source$.pipe(
  switchMap(id => api.getDetail(id))
);
~~~

Nhận B thì subscription của inner A bị đóng; nếu A chưa emit thì kết quả A không đi tiếp trong pipeline này. Phù hợp GET theo route/query khi UI chỉ cần dữ liệu mới nhất.

### concatMap: giữ thứ tự các intent

~~~typescript
source$.pipe(
  concatMap(command => api.sendCommand(command))
);
~~~

Lệnh B đợi A hoàn tất rồi mới được subscribe. Nếu A là request rất lâu hoặc không complete, B có thể bị chặn. Phù hợp khi các command phải tuần tự, **không phải** mặc định tốt cho tìm kiếm tức thời.

### exhaustMap: bỏ click mới khi đang bận

~~~typescript
source$.pipe(
  exhaustMap(() => api.submitOnce())
);
~~~

Các click trong khi một inner đang chạy bị bỏ. Phù hợp chống double-click submit trong phạm vi một subscription, nhưng nếu người dùng thực sự muốn thay query mới, `exhaustMap` sẽ bỏ lựa chọn mới và dễ tạo giao diện không khớp ý định.

### mergeMap: giữ các công việc đồng thời

~~~typescript
source$.pipe(
  mergeMap(id => api.getDetail(id))
);
~~~

Cả A và B có thể chạy; B trả trước A nhưng A có thể phát success **sau**. Nếu cần parallel prefetch thì hợp lý, nhưng kết quả màn hình active phải có correlation/reducer guard; `mergeMap` không tự áp dụng “latest wins”.

### Bảng quyết định theo timeline

| Operator | A đang chạy, B tới | Khi nào thường chọn |
| --- | --- | --- |
| `switchMap` | A bị unsubscribe, B bắt đầu | GET theo route/query, chỉ cần mới nhất |
| `concatMap` | B xếp hàng sau A | Lệnh bắt buộc tuần tự |
| `exhaustMap` | B bị bỏ qua | Submit không nhận click mới khi pending |
| `mergeMap` | A và B chạy song song | Công việc độc lập, có correlation |

**Không dùng `switchMap` cho mọi POST/PUT/DELETE mà không xét side effect:** unsubscribe client không đảm bảo server rollback. Với mutation cần action kết quả theo từng command, idempotency và đối soát; nhiều khi `concatMap`/`exhaustMap` thích hợp hơn.

## 15. Vị trí debounce và switchMap có thể thay đổi thời điểm hủy

Giả sử UI có search nhập từ khóa. Hai pipeline có thể đều “debounce 300 ms” nhưng hành vi hủy request đang chạy **khác nhau**.

**Mẫu A — debounce trước switchMap:**

~~~typescript
query$.pipe(
  debounceTime(300),
  switchMap(query => http.get('/api/search', {
    params: { q: query }
  }))
);
~~~

Khi người dùng gõ một ký tự mới, `switchMap` **chưa nhận query mới** cho đến khi debounce xong, nên HTTP của query cũ có thể tiếp tục chạy trong 300 ms đó. Không nên khẳng định “cứ gõ là hủy request cũ ngay”.

**Mẫu B — switchMap trước timer:**

~~~typescript
import {
  switchMap, timer
} from 'rxjs';

query$.pipe(
  switchMap(query =>
    timer(300).pipe(
      switchMap(() => http.get('/api/search', {
        params: { q: query }
      }))
    )
  )
);
~~~

Ở mẫu B, mỗi event query mới làm **outer switchMap hủy toàn bộ inner trước**, gồm timer và HTTP request của query cũ; HTTP mới được bắt đầu sau 300 ms. Mẫu này hữu ích khi nghiệp vụ yêu cầu **vô hiệu hóa yêu cầu cũ ngay lúc người dùng thay input**. Hãy ghi rõ sự khác biệt này trong timeline khi chẩn đoán “vì sao kết quả cũ vẫn lóe lên sau lần gõ mới”.

Nếu có external state restore bằng `form.patchValue(...,{emitEvent:false})`, luồng `form.valueChanges` **không phát event** để hủy timer đang chờ; cần đưa external event vào cùng kênh điều phối hoặc có guard request/version rõ ràng.

## 16. Lỗi HTTP không nên làm Effect root kết thúc

Một anti-pattern:

~~~typescript
// PHẢN VÍ DỤ: catchError ở ngoài toàn bộ action stream.
const brokenEffect$ = actions$.pipe(
  ofType(DetailPageActions.opened),
  switchMap(action => api.getDetail(action.courseId)),
  catchError(() => of(
    // Một action Failed, rồi outer stream có thể complete.
    { type: '[Courses API] Detail Load Failed' }
  ))
);
~~~

Ngay sau lần lỗi đầu, Observable có thể đã chuyển sang `of(Failed)` và **hoàn tất**, không còn nghe `Opened` tiếp theo. Triệu chứng trong DevTools: lần đầu có Started/Failed, lần hai có UI Opened nhưng **không còn Started**.

**Hướng đúng:** `catchError` đặt trong từng inner `api.getDetail(...).pipe(...)`; lỗi A biến thành Failed(A) và outer `actions$` vẫn sống. Không bỏ qua error hoàn toàn chỉ để tránh crash — cần action lỗi có correlation để UI render đúng và có thể retry.

### Error ở tầng khác có thể làm đoạn trace ngừng

Ngoài HTTP:

- Decoder JSON có thể ném lỗi khi response sai schema.
- `map`/`tap` trong Effect có thể ném vì code bug.
- Logger hoặc interceptor không phòng vệ có thể tự ném exception.
- Một subscription ngoài Store/Effect có thể ném và không được `catchError` của Effect này bắt.

Vì thế, test cả lỗi HTTP 503 lẫn response 200 với payload sai schema, rồi xác nhận **lần reload sau vẫn tạo request mới**. Nếu code logging có thể ném, nó có thể biến một luồng nghiệp vụ tốt thành lỗi chỉ vì instrumentation; diagnostic sink nên giữ thao tác đơn giản và được kiểm soát.

## 17. Một trace không phải một transaction server

Một HTTP status 200 không luôn đồng nghĩa nghiệp vụ hoàn tất:

~~~text
UI Export Clicked
→ API Export Requested
→ POST /exports
→ HTTP 202 { jobId: 'job-9', status: 'queued' }
→ API Export Accepted
→ WebSocket/Polling thông báo Export Completed hoặc Export Failed
~~~

Gọi action ngay sau 202 là `Export Completed` sẽ làm timeline sai. Với POST/PUT, mất kết nối sau khi request đã gửi có thể để kết quả commit **chưa rõ**; không được mặc định failed = server không lưu và retry tùy tiện. Nên có command ID/idempotency policy trên backend và action `Outcome Unknown` nếu domain cần phân biệt.

Trong bài này, `Detail Load Succeeded` chỉ áp dụng cho **GET có payload đã validate**; nó không phải bằng chứng một giao dịch ghi dữ liệu đã commit.

## 18. Kiểm thử reducer: tách vấn đề stale action khỏi HTTP

Reducer là hàm thuần; ta có thể tạo timeline bằng cách lần lượt truyền action vào hàm để xem state nào được nhận và action nào bị bỏ.

~~~typescript
// course-trace.reducer.spec.ts
import {
  DetailPageActions, DetailApiActions
} from './course-trace.actions';
import {
  detailReducer, initialDetailState
} from './course-trace.reducer';

const courseA = {
  id: 'A',
  title: 'Angular Signals',
  instructorId: 'teacher-7'
};

describe('detailReducer: quyền ghi theo attempt', () => {
  it('Opened chỉ đặt intent, không tạo success giả', () => {
    const requested = detailReducer(
      initialDetailState,
      DetailPageActions.opened({
        courseId: 'A',
        traceId: 'flow-1'
      })
    );

    expect(requested.activeCourseId).toBe('A');
    expect(requested.activeTraceId).toBe('flow-1');
    expect(requested.activeRequestId).toBeNull();
    expect(requested.status).toBe('loading');
    expect(requested.entities['A']).toBeUndefined();
    expect(initialDetailState.status).toBe('idle');
  });

  it('Started rồi Succeeded khớp correlation mới có quyền commit', () => {
    const opened = detailReducer(
      initialDetailState,
      DetailPageActions.opened({
        courseId: 'A', traceId: 'flow-1'
      })
    );
    const started = detailReducer(
      opened,
      DetailApiActions.detailLoadStarted({
        courseId: 'A',
        traceId: 'flow-1',
        requestId: 'detail-1'
      })
    );
    const succeeded = detailReducer(
      started,
      DetailApiActions.detailLoadSucceeded({
        courseId: 'A',
        traceId: 'flow-1',
        requestId: 'detail-1',
        course: courseA
      })
    );

    expect(started.status).toBe('loading');
    expect(succeeded.status).toBe('success');
    expect(succeeded.entities['A']).toEqual(courseA);
    expect(started.entities['A']).toBeUndefined();
    expect(succeeded.entities).not.toBe(started.entities);
  });

  it('A1 cũ không ghi đè A3 mới sau A → B → A', () => {
    let state = initialDetailState;
    state = detailReducer(
      state,
      DetailPageActions.opened({
        courseId: 'A', traceId: 'flow-1'
      })
    );
    state = detailReducer(
      state,
      DetailApiActions.detailLoadStarted({
        courseId: 'A',
        traceId: 'flow-1',
        requestId: 'detail-1'
      })
    );
    state = detailReducer(
      state,
      DetailPageActions.opened({
        courseId: 'B', traceId: 'flow-2'
      })
    );
    state = detailReducer(
      state,
      DetailApiActions.detailLoadStarted({
        courseId: 'B',
        traceId: 'flow-2',
        requestId: 'detail-2'
      })
    );
    state = detailReducer(
      state,
      DetailPageActions.opened({
        courseId: 'A', traceId: 'flow-3'
      })
    );
    state = detailReducer(
      state,
      DetailApiActions.detailLoadStarted({
        courseId: 'A',
        traceId: 'flow-3',
        requestId: 'detail-3'
      })
    );

    const stale = detailReducer(
      state,
      DetailApiActions.detailLoadSucceeded({
        courseId: 'A',
        traceId: 'flow-1',
        requestId: 'detail-1',
        course: {
          ...courseA,
          title: 'Bản cũ'
        }
      })
    );
    expect(stale).toBe(state);
    expect(stale.entities['A']).toBeUndefined();

    const good = detailReducer(
      state,
      DetailApiActions.detailLoadSucceeded({
        courseId: 'A',
        traceId: 'flow-3',
        requestId: 'detail-3',
        course: courseA
      })
    );
    expect(good.status).toBe('success');
    expect(good.entities['A']?.title).toBe('Angular Signals');
  });

  it('lỗi của B không che một request A mới', () => {
    let state = detailReducer(
      initialDetailState,
      DetailPageActions.opened({
        courseId: 'B', traceId: 'flow-2'
      })
    );
    state = detailReducer(
      state,
      DetailApiActions.detailLoadStarted({
        courseId: 'B',
        traceId: 'flow-2',
        requestId: 'detail-2'
      })
    );
    state = detailReducer(
      state,
      DetailPageActions.opened({
        courseId: 'A', traceId: 'flow-3'
      })
    );
    state = detailReducer(
      state,
      DetailApiActions.detailLoadStarted({
        courseId: 'A',
        traceId: 'flow-3',
        requestId: 'detail-3'
      })
    );

    const afterOldError = detailReducer(
      state,
      DetailApiActions.detailLoadFailed({
        courseId: 'B',
        traceId: 'flow-2',
        requestId: 'detail-2',
        message: 'HTTP 503'
      })
    );
    expect(afterOldError).toBe(state);
    expect(afterOldError.status).toBe('loading');
    expect(afterOldError.errorMessage).toBeNull();
  });

  it('một attempt không được nhận hai terminal outcomes', () => {
    let state = detailReducer(
      initialDetailState,
      DetailPageActions.opened({
        courseId: 'A', traceId: 'flow-1'
      })
    );
    state = detailReducer(
      state,
      DetailApiActions.detailLoadStarted({
        courseId: 'A',
        traceId: 'flow-1',
        requestId: 'detail-1'
      })
    );
    state = detailReducer(
      state,
      DetailApiActions.detailLoadSucceeded({
        courseId: 'A',
        traceId: 'flow-1',
        requestId: 'detail-1',
        course: courseA
      })
    );
    expect(state.status).toBe('success');

    const duplicateFailure = detailReducer(
      state,
      DetailApiActions.detailLoadFailed({
        courseId: 'A',
        traceId: 'flow-1',
        requestId: 'detail-1',
        message: 'Lỗi đến sau success'
      })
    );
    expect(duplicateFailure).toBe(state);
    expect(duplicateFailure.status).toBe('success');
  });

  it('Closed vô hiệu hóa kết quả request cũ', () => {
    let state = detailReducer(
      initialDetailState,
      DetailPageActions.opened({
        courseId: 'A', traceId: 'flow-1'
      })
    );
    state = detailReducer(
      state,
      DetailApiActions.detailLoadStarted({
        courseId: 'A',
        traceId: 'flow-1',
        requestId: 'detail-1'
      })
    );
    const closed = detailReducer(
      state,
      DetailPageActions.closed()
    );
    expect(closed.activeRequestId).toBeNull();
    expect(closed.activeCourseId).toBeNull();

    const late = detailReducer(
      closed,
      DetailApiActions.detailLoadSucceeded({
        courseId: 'A',
        traceId: 'flow-1',
        requestId: 'detail-1',
        course: courseA
      })
    );
    expect(late).toBe(closed);
  });
});
~~~

**Test này không gửi HTTP.** Nó chỉ xác minh reducer phản ứng đúng nếu một action stale xuất hiện. Điều đó quan trọng vì sự hiện diện của `Succeeded` trong DevTools **không chứng minh** reducer đã chấp nhận action ấy.

### Test hiệu lực của request ID hơn là timestamp

Hai event cùng `courseId=A` có thể có `traceId` và `requestId` khác nhau. Nếu reducer chỉ kiểm tra ID entity, A1 cũ vẫn có thể được ghi khi A3 đang chạy. Test A → B → A bắt lỗi đó mà không cần mô phỏng độ trễ thực.

## 19. Effect test: một action Started trước khi HTTP trả

Sử dụng `HttpTestingController` để điều khiển thời điểm API trả dữ liệu. Đây là bài kiểm tra đúng tầng của Effect và pipeline HTTP.

~~~typescript
// course-trace.effects.spec.ts
import {
  HttpClient, provideHttpClient
} from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Action } from '@ngrx/store';
import { Subject } from 'rxjs';
import {
  DetailPageActions, DetailApiActions
} from './course-trace.actions';
import {
  courseDetailFlow
} from './course-trace.effects';
import { CourseApi } from './course-api.service';
import { FlowIds } from './flow-ids.service';
import { TraceRecorder } from './trace-recorder.service';

describe('courseDetailFlow', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  it('Opened tạo Started, chỉ sau flush HTTP mới có Succeeded', () => {
    const api = TestBed.inject(CourseApi);
    const ids = TestBed.inject(FlowIds);
    const recorder = TestBed.inject(TraceRecorder);
    const testing = TestBed.inject(HttpTestingController);
    const actions$ = new Subject<Action>();
    const emitted: Action[] = [];

    const sub = courseDetailFlow(
      actions$, api, ids, recorder
    ).subscribe(action => emitted.push(action));

    actions$.next(DetailPageActions.opened({
      courseId: 'A', traceId: 'flow-1'
    }));

    expect(emitted.map(a => a.type)).toEqual([
      DetailApiActions.detailLoadStarted.type
    ]);

    const started = emitted[0] as ReturnType<
      typeof DetailApiActions.detailLoadStarted
    >;
    expect(started.courseId).toBe('A');
    expect(started.traceId).toBe('flow-1');
    expect(started.requestId).toMatch(/^detail-/);

    const request = testing.expectOne('/api/courses/A');
    // Chưa flush: không có action success.
    expect(emitted.length).toBe(1);
    request.flush({
      id: 'A',
      title: 'Angular Signals',
      instructorId: 'teacher-7'
    });

    expect(emitted.map(a => a.type)).toEqual([
      DetailApiActions.detailLoadStarted.type,
      DetailApiActions.detailLoadSucceeded.type
    ]);
    const result = emitted[1] as ReturnType<
      typeof DetailApiActions.detailLoadSucceeded
    >;
    expect(result.requestId).toBe(started.requestId);
    expect(result.traceId).toBe(started.traceId);
    expect(result.course.id).toBe('A');

    sub.unsubscribe();
    testing.verify();
  });

  it('HTTP 503 thành Failed; lần retry sau vẫn thành công', () => {
    const api = TestBed.inject(CourseApi);
    const ids = TestBed.inject(FlowIds);
    const recorder = TestBed.inject(TraceRecorder);
    const testing = TestBed.inject(HttpTestingController);
    const actions$ = new Subject<Action>();
    const emitted: Action[] = [];
    const sub = courseDetailFlow(
      actions$, api, ids, recorder
    ).subscribe(action => emitted.push(action));

    actions$.next(DetailPageActions.opened({
      courseId: 'A', traceId: 'flow-1'
    }));
    testing.expectOne('/api/courses/A').flush(
      'Unavailable',
      { status: 503, statusText: 'Service Unavailable' }
    );
    expect(emitted.map(a => a.type)).toEqual([
      DetailApiActions.detailLoadStarted.type,
      DetailApiActions.detailLoadFailed.type
    ]);

    actions$.next(DetailPageActions.reloadClicked({
      courseId: 'A', traceId: 'flow-2'
    }));
    testing.expectOne('/api/courses/A').flush({
      id: 'A',
      title: 'Sau retry',
      instructorId: 'teacher-7'
    });
    expect(emitted.map(a => a.type)).toEqual([
      DetailApiActions.detailLoadStarted.type,
      DetailApiActions.detailLoadFailed.type,
      DetailApiActions.detailLoadStarted.type,
      DetailApiActions.detailLoadSucceeded.type
    ]);

    const firstStarted = emitted[0] as ReturnType<
      typeof DetailApiActions.detailLoadStarted
    >;
    const secondStarted = emitted[2] as ReturnType<
      typeof DetailApiActions.detailLoadStarted
    >;
    expect(secondStarted.requestId).not.toBe(
      firstStarted.requestId
    );

    sub.unsubscribe();
    testing.verify();
  });

  it('HTTP 200 nhưng payload sai ID trở thành Failed', () => {
    const api = TestBed.inject(CourseApi);
    const ids = TestBed.inject(FlowIds);
    const recorder = TestBed.inject(TraceRecorder);
    const testing = TestBed.inject(HttpTestingController);
    const actions$ = new Subject<Action>();
    const emitted: Action[] = [];
    const sub = courseDetailFlow(
      actions$, api, ids, recorder
    ).subscribe(action => emitted.push(action));

    actions$.next(DetailPageActions.opened({
      courseId: 'A', traceId: 'flow-1'
    }));
    testing.expectOne('/api/courses/A').flush({
      id: 'B',
      title: 'Sai entity',
      instructorId: 'teacher-9'
    });
    expect(emitted[1].type)
      .toBe(DetailApiActions.detailLoadFailed.type);

    sub.unsubscribe();
    testing.verify();
  });
});
~~~

Test đầu chứng minh một điều rất thực tế: **có Started không đồng nghĩa đã có Succeeded**. Chừng nào `TestRequest.flush` chưa được gọi, test HTTP vẫn pending. Test 503 chứng minh một lỗi không làm Effect outer ngừng nghe lần reload; test payload sai chứng minh HTTP transport 200 chưa đủ để API success.

## 20. Test A → B: kiểm tra teardown thay vì suy đoán

~~~typescript
// Một spec bổ sung trong describe cùng cấu hình ở mục 19.
it('Opened(B) unsubscribe HTTP(A), chỉ result B được phát', () => {
  const api = TestBed.inject(CourseApi);
  const ids = TestBed.inject(FlowIds);
  const recorder = TestBed.inject(TraceRecorder);
  const testing = TestBed.inject(HttpTestingController);
  const actions$ = new Subject<Action>();
  const emitted: Action[] = [];

  const sub = courseDetailFlow(
    actions$, api, ids, recorder
  ).subscribe(action => emitted.push(action));

  actions$.next(DetailPageActions.opened({
    courseId: 'A', traceId: 'flow-1'
  }));
  const reqA = testing.expectOne('/api/courses/A');

  actions$.next(DetailPageActions.opened({
    courseId: 'B', traceId: 'flow-2'
  }));
  expect(reqA.cancelled).toBeTrue();
  const reqB = testing.expectOne('/api/courses/B');

  reqB.flush({
    id: 'B',
    title: 'RxJS trong Angular',
    instructorId: 'teacher-8'
  });

  expect(emitted.map(a => a.type)).toEqual([
    DetailApiActions.detailLoadStarted.type,
    DetailApiActions.detailLoadStarted.type,
    DetailApiActions.detailLoadSucceeded.type
  ]);
  const result = emitted[2] as ReturnType<
    typeof DetailApiActions.detailLoadSucceeded
  >;
  expect(result.courseId).toBe('B');
  expect(result.traceId).toBe('flow-2');

  // Trong test Angular dev mode, recorder ghi các mốc của
  // hai attempt để phân biệt hủy và hoàn tất thành công.
  const attemptA = emitted[0] as ReturnType<
    typeof DetailApiActions.detailLoadStarted
  >;
  const attemptB = emitted[1] as ReturnType<
    typeof DetailApiActions.detailLoadStarted
  >;
  const trace = recorder.snapshot();
  expect(trace.some(entry =>
    entry.requestId === attemptA.requestId &&
    entry.stage === 'inner_teardown' &&
    entry.outcome === 'unsettled'
  )).toBeTrue();
  expect(trace.some(entry =>
    entry.requestId === attemptB.requestId &&
    entry.stage === 'inner_teardown' &&
    entry.outcome === 'success'
  )).toBeTrue();

  sub.unsubscribe();
  testing.verify({ ignoreCancelled: true });
});
~~~

`reqA.cancelled` là **bằng chứng client testing backend đã nhận việc hủy**. Nó không chứng minh một API server thật đã ngừng xử lý request A. Đặc biệt với một POST, server có thể đã commit dù `unsubscribe` xảy ra; không dùng kết quả test GET này để suy ra transaction đã rollback.

Các assert recorder trong test này giả định Angular chạy ở **development mode**, vì `TraceRecorder.record` được tắt ở production theo ví dụ mục 7. Ở test runner chủ động bật production mode, hãy cấu hình một diagnostic sink giả cho unit test thay vì yêu cầu recorder production thu thập dữ liệu.

### Test Closed hủy request nhưng không làm chết Effect

~~~typescript
it('Closed hủy inner hiện hành, Opened sau đó vẫn chạy', () => {
  const api = TestBed.inject(CourseApi);
  const ids = TestBed.inject(FlowIds);
  const recorder = TestBed.inject(TraceRecorder);
  const testing = TestBed.inject(HttpTestingController);
  const actions$ = new Subject<Action>();
  const emitted: Action[] = [];

  const sub = courseDetailFlow(
    actions$, api, ids, recorder
  ).subscribe(action => emitted.push(action));

  actions$.next(DetailPageActions.opened({
    courseId: 'A', traceId: 'flow-1'
  }));
  const reqA = testing.expectOne('/api/courses/A');

  actions$.next(DetailPageActions.closed());
  expect(reqA.cancelled).toBeTrue();

  actions$.next(DetailPageActions.opened({
    courseId: 'B', traceId: 'flow-2'
  }));
  testing.expectOne('/api/courses/B').flush({
    id: 'B',
    title: 'RxJS',
    instructorId: 'teacher-8'
  });

  expect(emitted[emitted.length - 1].type)
    .toBe(DetailApiActions.detailLoadSucceeded.type);
  sub.unsubscribe();
  testing.verify({ ignoreCancelled: true });
});
~~~

Nếu `takeUntil(Closed)` bị đặt **ngoài cùng** của Effect root, test trên có thể thất bại: lần mở B không có request. Đây là một cách kiểm chứng placement của cancellation operator thay vì sửa mò.

## 21. Kiểm thử interceptor và recorder

Một test interceptor có thể trả HTTP 200, quan sát stage `http_response`, rồi tách biệt nó khỏi stage `api_decoded` của Effect.

~~~typescript
// course-trace.interceptor.spec.ts
import {
  provideHttpClient, withInterceptors
} from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { isDevMode } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { CourseApi } from './course-api.service';
import { TraceRecorder } from './trace-recorder.service';
import {
  courseTraceInterceptor
} from './course-trace.interceptor';

it('HTTP context gắn được vào interceptor log', () => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(
        withInterceptors([courseTraceInterceptor])
      ),
      provideHttpClientTesting()
    ]
  });
  const api = TestBed.inject(CourseApi);
  const recorder = TestBed.inject(TraceRecorder);
  const testing = TestBed.inject(HttpTestingController);

  const context = {
    courseId: 'A',
    traceId: 'flow-1',
    requestId: 'detail-1'
  };
  const received: string[] = [];
  const sub = api.getDetail('A', context)
    .subscribe(course => received.push(course.id));

  testing.expectOne('/api/courses/A').flush({
    id: 'A', title: 'Angular', instructorId: 'teacher-7'
  });
  expect(received).toEqual(['A']);

  if (isDevMode()) {
    const entries = recorder.snapshot()
      .filter(entry => entry.requestId === 'detail-1');
    expect(entries.some(entry =>
      entry.stage === 'interceptor_seen'
    )).toBeTrue();
    expect(entries.some(entry =>
      entry.stage === 'http_response' &&
      entry.httpStatus === 200
    )).toBeTrue();
    expect(entries.some(entry =>
      entry.stage === 'interceptor_teardown'
    )).toBeTrue();
  }

  sub.unsubscribe();
  testing.verify();
});
~~~

Test chỉ gọi `CourseApi`, không chạy Effect; vì vậy **không yêu cầu** có `api_decoded` do Effect recorder ghi, dù service đã decode payload. Điều này giúp phân biệt **một probe không thấy event vì chưa chạy đúng tầng** với **lỗi thật**.

## 22. Marble test: quan sát trực tiếp thời điểm subscribe và unsubscribe

`HttpTestingController` kiểm tra từng request cụ thể. RxJS `TestScheduler` cho phép mô tả quan hệ thời gian của stream bằng marble, đặc biệt hữu ích khi nghi lỗi do đặt `debounceTime`/`switchMap` sai thứ tự.

### Thí nghiệm A → B

~~~typescript
// rxjs-cancellation.spec.ts
import {
  TestScheduler
} from 'rxjs/testing';
import { switchMap } from 'rxjs';

describe('switchMap cancellation', () => {
  it('A không emit nếu B tới trước khi A có response', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({
      hot, cold, expectObservable, expectSubscriptions
    }) => {
      // A ở frame 0, B ở frame 3, nguồn complete frame 8.
      const intents$ = hot('a--b----|', {
        a: 'A',
        b: 'B'
      });
      // Mỗi request cần 5 frame mới trả result.
      const requestA$ = cold('-----x|', { x: 'result-A' });
      const requestB$ = cold('-----y|', { y: 'result-B' });

      const results$ = intents$.pipe(
        switchMap(id =>
          id === 'A' ? requestA$ : requestB$
        )
      );

      expectObservable(results$).toBe('--------y|', {
        y: 'result-B'
      });
      // A subscribe frame 0, bị B hủy frame 3.
      expectSubscriptions(requestA$.subscriptions)
        .toBe('^--!');
      // B subscribe frame 3, emit frame 8 và complete frame 9.
      expectSubscriptions(requestB$.subscriptions)
        .toBe('---^-----!');
    });
  });
});
~~~

**Ý nghĩa:** output không có `result-A` vì request A bị unsubscribe trước frame 5. Đây là bằng chứng về **semantics RxJS cancellation** trong test, không phải bằng chứng server thật đã ngừng xử lý.

### Đừng diễn giải nguồn complete là mọi inner hoàn tất

Trong marble trên, nguồn `intents$` complete frame 8 nhưng B vẫn cần hoàn tất inner tới frame 9; `switchMap` chờ inner hiện hành complete trước khi output complete. Nếu test dự đoán output complete ngay frame 8 thì kỳ vọng sẽ sai. Khi debug stream, luôn nhìn cả **outer completion** lẫn **inner completion**.

### Test cho debounce

Một bài tập nhỏ có thể dùng chính `TestScheduler` để so sánh:

~~~typescript
const oldPipeline = query$.pipe(
  debounceTime(300),
  switchMap(query => api.search(query))
);

const immediateInvalidation = query$.pipe(
  switchMap(query =>
    timer(300).pipe(
      switchMap(() => api.search(query))
    )
  )
);
~~~

Ở đây `query$`, `api.search` và import `debounceTime`/`switchMap`/`timer` thuộc test harness/ứng dụng thực, snippet nhằm so sánh kiến trúc. Trong bài tự kiểm tra, hãy assert **thời điểm teardown của HTTP cũ** ở hai pipeline, không chỉ assert output cuối có cùng query.

## 23. Test component: nguồn action của UI không bị trộn vào API

Một component có thể dispatch `Opened` khi route `:id` đổi, `Reload Clicked` khi người dùng bấm nút và `Closed` khi destroy. Nếu test thấy component tự dispatch `Succeeded`, ranh giới action source đang bị vi phạm.

~~~typescript
// course-detail-page.component.spec.ts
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
  DetailPageActions, DetailApiActions
} from './course-trace.actions';
import {
  DetailView
} from './course-trace.selectors';

it('route và reload chỉ tạo UI-origin actions', () => {
  const routeParams$ = new BehaviorSubject(
    convertToParamMap({ id: 'A' })
  );
  const displayed = signal<DetailView>({ kind: 'idle' });
  const actions: Action[] = [];

  const fakeStore = {
    selectSignal: () => displayed.asReadonly(),
    dispatch: (action: Action) => actions.push(action)
  };

  TestBed.configureTestingModule({
    imports: [CourseDetailPageComponent],
    providers: [
      { provide: Store, useValue: fakeStore },
      {
        provide: ActivatedRoute,
        useValue: { paramMap: routeParams$.asObservable() }
      }
    ]
  });

  const fixture = TestBed.createComponent(
    CourseDetailPageComponent
  );
  fixture.detectChanges();

  expect(actions[0].type).toBe(DetailPageActions.opened.type);
  const firstOpened = actions[0] as ReturnType<
    typeof DetailPageActions.opened
  >;
  expect(firstOpened.courseId).toBe('A');

  // Angular Router có thể reuse cùng component cho B.
  routeParams$.next(convertToParamMap({ id: 'B' }));
  const secondOpened = actions[1] as ReturnType<
    typeof DetailPageActions.opened
  >;
  expect(secondOpened.courseId).toBe('B');
  expect(secondOpened.traceId).not.toBe(firstOpened.traceId);

  displayed.set({ kind: 'loading', courseId: 'B' });
  fixture.componentInstance.reload();
  const reload = actions[2] as ReturnType<
    typeof DetailPageActions.reloadClicked
  >;
  expect(reload.courseId).toBe('B');
  expect(reload.traceId).not.toBe(secondOpened.traceId);

  fixture.destroy();
  expect(actions[3].type).toBe(DetailPageActions.closed.type);
  expect(actions.some(action =>
    action.type === DetailApiActions.detailLoadSucceeded.type
  )).toBeFalse();
});
~~~

Test này không cài Store/Efffect thật vì mục đích chỉ là kiểm tra **nguồn action UI**. Trường `traceId` ở ví dụ được cấp bởi `FlowIds` root trong test injector; đừng so cứng “flow-1” nếu nhiều test dùng cùng injector hoặc tạo ID theo một chính sách khác. Chỉ cần assert **ID của hai intent khác nhau**.

## 24. Dùng một bảng trace thống nhất để tái hiện lỗi

Khi ghép DevTools action timeline, recorder Effect, Network tab và state transition, đừng chỉ copy log thô. Tạo một **bảng sự kiện** có những trường nhất quán:

| # | Source | Event | Course | Trace | Request | Bằng chứng |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | UI/Store | Opened | A | flow-1 | — | DevTools action |
| 2 | Effect | effect_received | A | flow-1 | detail-1 | Recorder |
| 3 | Effect/API | Started | A | flow-1 | detail-1 | DevTools action |
| 4 | HTTP | http_subscribed | A | flow-1 | detail-1 | Recorder/Network |
| 5 | UI/Store | Opened | B | flow-2 | — | DevTools action |
| 6 | Effect | inner_teardown unsettled | A | flow-1 | detail-1 | Recorder |
| 7 | Effect/API | Started | B | flow-2 | detail-2 | DevTools action |
| 8 | HTTP | http_subscribed | B | flow-2 | detail-2 | Recorder |
| 9 | HTTP | http_response(200) | B | flow-2 | detail-2 | Interceptor |
| 10 | Effect/API | Succeeded | B | flow-2 | detail-2 | DevTools action |
| 11 | Store | status success, entity B | B | flow-2 | detail-2 | State diff |

**Lưu ý:** bảng trên là timeline logic để điều tra, được ghép từ nhiều nguồn. Nếu dùng số `ordinal` của recorder cho tất cả các dòng thì sai: recorder **không ghi mỗi DevTools action**. Đánh số # sau khi đối chiếu causal order và những mốc đáng tin, không giả vờ một đồng hồ local là đồng hồ toàn hệ thống.

### Câu hỏi kết luận phải trả lời được

1. Action đầu tiên phát đúng một lần không?
2. Effect nào nhận action, dùng operator gì, và attempt ID nào được tạo?
3. GET có được subscribe hay chỉ được tạo Observable?
4. Nếu không có result, inner bị cancel, error hay chưa từng complete?
5. Nếu có result, reducer có cho nó quyền ghi state không?
6. Nếu reducer chấp nhận, selector/view có đọc đúng entity không?
7. Có writer nào khác phát action cùng nguồn nhưng không cùng trace không?
8. Có dữ liệu đủ để phân biệt lỗi client với backend không?

Chỉ sau khi xác định **mốc đầu tiên có khác biệt** giữa expected và actual timeline mới nên sửa code.

## 25. Những lỗi logging tự tạo thêm vấn đề

Instrumentation là công cụ hỗ trợ, nhưng có thể gây lỗi mới:

| Cách làm | Rủi ro | Giải pháp |
| --- | --- | --- |
| Log toàn bộ response/Store trong production | Lộ dữ liệu, tốn memory/băng thông | Redact + sampling + môi trường phù hợp |
| Đưa `HttpErrorResponse` raw vào action | Có thể chứa headers, URL và object không cần serializable | Chuẩn hóa error code/message |
| Dùng `console.log` trong mọi projector selector | Log dày, khó phân biệt cache hit | Dùng test spy/profiler theo mục tiêu |
| Dùng `Date.now()` bên trong reducer để trace | Replay không deterministic | Timestamp/correlation tạo tại boundary |
| Dispatch action `Failed` từ `finalize` | Hủy bình thường bị coi là lỗi | Phân biệt completion/error/unsubscribe |
| Cho diagnostic sink ném exception | Làm hỏng pipeline nghiệp vụ | Sink đơn giản, kiểm soát lỗi |
| Gán một traceId chung cho mọi click trong phiên | Không phân biệt intent | Trace theo từng user flow |
| Chỉ log courseId | A1 bị nhầm là A3 | RequestId riêng từng attempt |
| Tắt DevTools rồi khẳng định action không có | Không đủ bằng chứng | Test dispatch, Store observer, dev-only config |
| Dùng browser network cancellation để kết luận backend rollback | Sai phạm vi | Server tracing và idempotency/transaction |
| Lấy timestamp của nhiều thiết bị rồi sort tuyệt đối | Clock skew | Correlation và quan hệ nhân quả |
| Một global `Closed` cho nhiều panel | Hủy request không thuộc owner | Thêm ownerId hoặc scope feature |

### Không dùng traceId như chứng cứ xác thực

`traceId` và `requestId` là metadata chẩn đoán. Chúng **không cấp quyền** đọc entity, không chứng minh một user sở hữu Course, và không thay việc backend xác thực/ủy quyền. Đừng dùng giá trị do client tự tạo làm security token hoặc lấy trace log làm nguồn dữ liệu nghiệp vụ canonical.

## 26. Một runbook chẩn đoán theo trình tự

Khi nhận báo cáo “đổi khóa học nhanh thì nội dung sai”:

1. **Ghi điều kiện tái hiện:** route từ A sang B rồi A, độ trễ mạng, thiết bị, app/build version (nếu sẵn), trạng thái cache.
2. **Mở DevTools trong môi trường được phép:** lọc source UI/API liên quan, chọn đúng thời gian phiên lỗi.
3. **Đối chiếu intent:** mỗi `Opened/ReloadClicked` có traceId riêng? Có duplicate action do hai handlers không?
4. **Tìm Started:** có Started cho mỗi intent hợp lệ? Không có thì kiểm tra `provideEffects`, `ofType` và outer Effect còn sống.
5. **Tìm HTTP subscribe:** nếu không có, xem `concat/defer/takeUntil`, nhánh điều kiện và vị trí hủy; nếu có thì kiểm tra Network/interceptor.
6. **Tìm result/teardown:** success, failed, hay unsettled? Nếu unsettled, có intent mới/Closed trước đó không?
7. **So correlation ở reducer:** `activeCourseId/activeTraceId/activeRequestId` có khớp result không? Nếu không, việc bỏ result là đúng.
8. **Xem state diff:** nếu request hợp lệ mà reducer không cập nhật, kiểm tra validation/guard; nếu state đúng thì kiểm tra selector và OnPush view.
9. **Kiểm tra side writer:** WebSocket, cache service, Promise SDK hoặc một Effect khác có ghi cùng entity không? Có cần revision/version?
10. **Viết test cho lỗi đã tìm thấy:** test reducer stale action, Effect cancellation, HTTP lỗi/invalid body hoặc template binding tùy tầng.
11. **Giảm instrumentation sau khi xác nhận:** xóa log tạm không cần thiết, giữ guard/test và event schema hữu ích.

**Nguyên tắc kết thúc điều tra:** không ghi “đã fix vì thêm `switchMap`” nếu chưa chứng minh response cũ không còn ghi state, request mới vẫn thành công và một lỗi HTTP không làm Effect ngừng hoạt động.

## 27. Bài tập thực hành: lỗi “mở A → B → A thì sai nội dung”

### Bối cảnh

Trang chi tiết khóa học sử dụng Angular `OnPush`, NgRx Store và Effect gọi `GET /api/courses/:id`. Người dùng điều hướng nhanh:

~~~text
/courses/A
/courses/B
/courses/A
~~~

Mỗi lần yêu cầu có correlation riêng:

| Ý định | Entity | Trace | HTTP attempt |
| --- | --- | --- | --- |
| Mở A lần đầu | A | `flow-1` | `detail-1` |
| Mở B | B | `flow-2` | `detail-2` |
| Mở A lần hai | A | `flow-3` | `detail-3` |

Bug report có một chuỗi action chưa hoàn chỉnh:

~~~text
01 [Course Detail Page] Opened A, flow-1
02 [Courses API] Detail Load Started A, flow-1, detail-1
03 [Course Detail Page] Opened B, flow-2
04 [Courses API] Detail Load Started B, flow-2, detail-2
05 [Course Detail Page] Opened A, flow-3
06 [Courses API] Detail Load Started A, flow-3, detail-3
07 [Courses API] Detail Load Succeeded A, flow-1, detail-1
08 [Courses API] Detail Load Failed B, flow-2, detail-2
09 [Courses API] Detail Load Succeeded A, flow-3, detail-3
~~~

Các action 07–08 **giả định đến từ một writer độc lập** hoặc một pipeline chưa triển khai cancellation phù hợp; đề bài không khẳng định chúng được phát từ `courseDetailFlow` có `switchMap` đúng như mục 9. Đây chính là điều cần điều tra.

### Phần A — Dựng timeline theo nguồn

Điền những cột sau cho từng action:

~~~text
ordinal | source | event | courseId | traceId | requestId
        | activeRequestId trước event
        | reducer chấp nhận? | state sau event
~~~

Phân loại action nào xuất phát từ UI, action nào là kết quả của API/Effect. Không mặc định mọi `Succeeded` đều được reducer chấp nhận.

### Phần B — Viết state và reducer guard

~~~typescript
interface DetailState {
  readonly activeCourseId: string | null;
  readonly activeTraceId: string | null;
  readonly activeRequestId: string | null;
  readonly status: 'idle' | 'loading' | 'success' | 'error';
  readonly errorMessage: string | null;
  readonly entities: Readonly<Record<string, Course | undefined>>;
}
~~~

Trong đó `Course` là entity `{id, title, instructorId}` đã định nghĩa ở mục 4. Phải xử lý:

- `Detail Load Started`: ghi attempt ID chỉ khi course/trace khớp ý định hiện hành.
- `Detail Load Succeeded`: ghi entity chỉ khi state đang loading, cùng course/trace/request và entity ID khớp.
- `Detail Load Failed`: chỉ ghi lỗi thuộc attempt hiện hành.
- `Closed`: vô hiệu hóa correlation cũ, nhưng có thể giữ cache entity.

### Phần C — Chọn operator RxJS theo nghiệp vụ

Chọn và giải thích operator cho:

1. GET chi tiết khóa mới nhất theo route ID.
2. POST submit không chấp nhận click trùng khi đang pending.
3. Hàng đợi thay đổi phải gửi tuần tự.
4. Nhiều tác vụ tải trước hình ảnh độc lập.

Với câu 1, vẽ subscribe/unsubscribe của A1, B và A3. Với câu 2, giải thích vì sao hủy subscription không bảo đảm rollback một POST ở server.

### Phần D — Test ở các tầng khác nhau

- **Reducer:** đưa `Succeeded(A,flow-1,detail-1)` vào khi active là `A,flow-3,detail-3`; reducer phải trả cùng state.
- **Effect/HTTP:** dùng `HttpTestingController` mở A rồi B; assert request A `cancelled` và chỉ có result B.
- **Component:** thay route param trong cùng instance; mỗi `Opened` có traceId mới, component không dispatch API `Succeeded`.
- **Recovery:** flush HTTP 503 rồi Reload; lần mới có Started và Success.
- **Duplicate terminal:** sau Success của detail-3, Failed cùng request ID không được đảo status sang error.

### Phần E — Phân tích trace ở Effect và interceptor

~~~text
effect_received(A, flow-3, detail-3)
http_subscribed(A, flow-3, detail-3)
interceptor_seen(A, flow-3, detail-3)
http_response(200, A, flow-3, detail-3)
api_decoded(A, flow-3, detail-3)
inner_teardown(success, A, flow-3, detail-3)
~~~

Hãy trả lời: mốc nào chứng minh interceptor thấy request? Mốc nào chứng minh DTO qua decoder? Mốc nào chứng minh reducer chấp nhận result? Nếu có HTTP 200 nhưng thiếu `api_decoded`, nên kiểm tra chỗ nào? Có thể dùng `inner_teardown(success)` để khẳng định một POST server đã commit không?

**Gợi ý quan trọng:** không stage nào trong danh sách trên chứng minh reducer đã commit. Phải đối chiếu **action result, reducer guard và state diff**.

## 28. Tự đối chiếu kết quả chẩn đoán

Với state machine của bài và chuỗi 01–09:

| Mốc | Correlation | Quyết định |
| --- | --- | --- |
| 02 | A / flow-1 / detail-1 | Khởi tạo attempt A1 |
| 04 | B / flow-2 / detail-2 | B thay thế quyền ghi A1 |
| 06 | A / flow-3 / detail-3 | A3 thay thế quyền ghi B |
| 07 | A / flow-1 / detail-1 | **Bỏ qua**: trace/request không khớp A3 |
| 08 | B / flow-2 / detail-2 | **Bỏ qua**: B không còn active |
| 09 | A / flow-3 / detail-3 | **Chấp nhận**: đúng active course/trace/request |

Sau mốc 09:

~~~text
activeCourseId = 'A'
activeTraceId = 'flow-3'
activeRequestId = 'detail-3'
status = 'success'
errorMessage = null
entities['A'] = dữ liệu hợp lệ từ attempt detail-3
~~~

Reducer giữ `activeRequestId` để tiện đối chiếu sau khi success, nhưng chỉ chấp nhận result khi `status==='loading'`; terminal event thứ hai không có quyền đổi state. Nếu nghiệp vụ cần lưu riêng `lastCompletedRequestId`/`completedAt`, hãy tạo field metadata rõ thay vì diễn giải `activeRequestId` sau completion theo nhiều nghĩa.

**Đối với Effect có `switchMap` duy nhất:** nếu request A1/B chưa trả trước khi intent mới tới, chúng thường bị unsubscribe và **không phát result action trong cùng stream**. Khi vẫn thấy action 07–08, hãy tìm một writer khác:

- Effect thứ hai cũng nghe `Opened` và gọi cùng endpoint?
- Promise/SDK không hủy được vẫn dispatch sau khi hoàn tất?
- Subscription thủ công trong component/facade chưa dọn?
- Shared HTTP Observable còn subscriber khác?
- Action replay/test harness hoặc server push bị đặt sai source?

Không kết luận “`switchMap` không hoạt động” chỉ vì thấy action A cũ ở DevTools; action đó có thể không thuộc Effect đang kiểm tra.

## 29. Câu hỏi tự đánh giá

### 1. Có Opened nhưng không thấy Started?

Kiểm tra Effect đã đăng ký chưa, `ofType` có đúng type không, outer Effect còn sống không, và có operator chặn event trước khi phát Started không. Chỉ sau khi xác nhận Started đã có mới điều tra HTTP subscription.

### 2. Có Started nhưng Network tab không có GET?

Kiểm tra `http_subscribed`, `defer`, `takeUntil`, provider HttpClient và fake API. Started được phát trước khi subscribe HTTP; một inner bị hủy quá sớm có thể chưa gửi request ra mạng.

### 3. HTTP status 200 nhưng Effect phát Failed?

Kiểm tra runtime decoder, mapping/validation và các operator sau transport. HTTP 200 không đảm bảo body đúng schema/domain. Tìm `http_response(200)` rồi xem có `api_decoded` hay không.

### 4. Chuyển A → B → A; reducer nhận đúng courseId A mà bỏ result?

Đây có thể là hành vi đúng nếu trace/request ID thuộc A1 chứ không phải A3. So `activeTraceId`, `activeRequestId` và `status`, không chỉ so entity ID.

### 5. finalize có nghĩa HTTP lỗi?

Không. `finalize` chạy khi complete, error hoặc unsubscribe. Cần terminal marker và các action UI xung quanh mới đưa ra giả thuyết về nguyên nhân.

### 6. Vì sao không dispatch Failed khi switchMap hủy GET A?

Đổi từ A sang B là intent mới; hủy A là hành vi bình thường của latest-only flow, không phải lỗi HTTP. Failed(A) lúc đó có thể gây toast sai màn hình và làm sai thống kê lỗi.

### 7. Effect đã dispatch Succeeded nhưng UI không cập nhật?

Kiểm tra reducer nhận hay bỏ action, state diff, key đăng ký feature, selector và Angular template binding. Không tiếp tục sửa HTTP nếu state đã cập nhật đúng.

### 8. Có nên log toàn bộ action/HTTP response ở production?

Không mặc định. Logging cần bảo vệ dữ liệu, giới hạn môi trường, retention, sampling và quyền truy cập. Không đưa token, cookie hoặc thông tin nhạy cảm vào action logs/telemetry.

## 30. Checklist cuối trước khi kết luận đã sửa lỗi

1. Action UI có đúng source và `traceId` riêng mỗi lượt thao tác chưa?
2. Effect tạo `requestId` cho mỗi attempt và truyền qua Started/Succeeded/Failed chưa?
3. Started có trước response trong Effect output không?
4. Có bằng chứng HTTP **được subscribe**, không chỉ tạo Observable?
5. `catchError` ở inner có giúp lỗi một request không làm chết Effect?
6. `takeUntil(Closed)` dọn inner mà vẫn giữ outer Effect cho lần mở sau?
7. `switchMap` hủy GET cũ đúng thời điểm nghiệp vụ?
8. Result stale từ writer khác có bị reducer từ chối theo trace/request/revision?
9. Result thứ hai cùng request ID có bị từ chối sau khi attempt đã settle?
10. HTTP 200 sai DTO có chuyển thành lỗi validation thay vì success giả?
11. State diff có khớp action được reducer chấp nhận?
12. Selector và `Store.selectSignal` có đọc đúng state cho UI OnPush?
13. Nếu nhiều view cùng tồn tại, cancellation có scope theo owner?
14. Với POST/PUT, đã phân biệt unsubscribe với rollback backend?
15. Test bao phủ Started-before-HTTP, HTTP error recovery, cancellation, A → B → A và cleanup?
16. Diagnostic instrumentation được giới hạn dữ liệu/retention, không ảnh hưởng logic nghiệp vụ?

## Tài liệu đối chiếu

- [NgRx — Effects](https://ngrx.io/guide/effects): `createEffect`, `Actions`, `ofType` và side effects.
- [NgRx — Store Actions](https://ngrx.io/guide/store/actions): nguồn action, sự kiện và action creators.
- [NgRx — Reducers](https://ngrx.io/guide/store/reducers): chuyển state thuần, immutable updates.
- [NgRx — Store DevTools](https://ngrx.io/guide/store-devtools): action/state timeline.
- [NgRx — Selectors](https://ngrx.io/guide/store/selectors): derived state và memoization.
- [Angular — HTTP requests](https://angular.dev/guide/http/making-requests): HttpClient Observables và cancellation.
- [Angular — HTTP Interceptors](https://angular.dev/guide/http/interceptors): functional interceptors và HttpContext.
- [Angular — HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController` và `cancelled`.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `takeUntilDestroyed` và Signals.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap), [finalize](https://rxjs.dev/api/operators/finalize), [TestScheduler](https://rxjs.dev/api/testing/TestScheduler): operator hủy và thời gian ảo.

## Tổng kết

**Theo dõi action và Effect để chẩn đoán lỗi theo trình tự** là khôi phục đúng mối quan hệ giữa **ý định UI, kết quả side effect và state đã được commit**. Một action xuất hiện trong DevTools không chứng minh HTTP đã chạy; HTTP 200 không tự bảo đảm payload hợp lệ; `finalize` không đồng nghĩa lỗi; và action `Succeeded` cũng không bắt reducer phải chấp nhận. Hãy gắn `traceId` cho user intent, `requestId` cho từng attempt, ghi các mốc subscribe/result/teardown có kiểm soát rồi đối chiếu state diff ở reducer. Kết hợp `switchMap`/`takeUntil` đúng phạm vi, `catchError` trong inner, guard stale tại điểm ghi và kiểm thử marble/`HttpTestingController` giúp xác định **mốc đầu tiên timeline thực tế khác timeline mong đợi** — từ đó sửa đúng nguyên nhân thay vì chỉ che triệu chứng trên giao diện.
