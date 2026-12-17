# Kết hợp pipeline RxJS qua rxMethod hoặc cơ chế được hỗ trợ

Một trang chi tiết khóa học Angular có hai nhu cầu: giao diện muốn đọc `course()`, `status()` và `error()` như **Signals**; trong khi tải dữ liệu lại là một công việc **bất đồng bộ** cần hủy yêu cầu cũ, xử lý lỗi HTTP và retry. Nếu chỉ dùng `signal` rồi gọi `subscribe` thủ công trong từng click handler, rất dễ quên hủy subscription hoặc để response khóa A đến muộn ghi đè khóa B. Nếu chỉ dùng Observable trong mọi component, bạn có thể phải duy trì thêm logic chuyển trạng thái giao diện vốn rất tự nhiên với Signals.

**NgRx SignalStore** giải quyết ranh giới này bằng cách tổ chức state, derived state và methods trong một store có vòng đời rõ ràng. Khi một method cần pipeline RxJS, **`rxMethod`** từ `@ngrx/signals/rxjs-interop` cho phép kết nối giá trị, Signal hoặc Observable đầu vào với các operator `switchMap`, `exhaustMap`, `debounceTime` và xử lý kết quả qua `patchState`. Đó là **một lựa chọn có hỗ trợ**, không phải mệnh lệnh chuyển mọi Signal thành Observable hoặc giấu toàn bộ side effects trong một `effect` của Angular.

Bài học **“Kết hợp pipeline RxJS qua rxMethod hoặc cơ chế được hỗ trợ”** nằm trong chương **NgRx SignalStore** của module **ANGULAR_REACTIVE_PROGRAMMING**. Phạm vi module là tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Bài sử dụng một trang **Course Detail** làm ví dụ xuyên suốt và một trang **Course Search** để giải thích debounce, cùng các test kiểm tra hủy, lỗi và freshness.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt vai trò `withState`, `withComputed`, `withMethods`, `withHooks` và `patchState` trong SignalStore.
2. Biết lúc nào chọn **method đồng bộ thông thường**, `rxMethod`, `signalMethod` hoặc cách tích hợp Angular/RxJS được hỗ trợ khác.
3. Gọi `rxMethod<T>` với **giá trị tĩnh**, **Signal/computation** hoặc **Observable**, hiểu mỗi dạng đầu vào tạo nguồn thay đổi như thế nào.
4. Xây một `rxMethod` gọi `HttpClient`, dùng `switchMap` để hủy GET cũ, `tapResponse` để cập nhật success/error và giữ method hoạt động sau lỗi.
5. Gắn `requestId`/generation guard ở điểm ghi để chống callback stale từ nhiều writer, không chỉ dựa vào hủy ở một pipeline.
6. Chọn `switchMap`, `concatMap`, `exhaustMap` và `mergeMap` theo tính chất của GET, search hay mutation.
7. Nhận biết thay đổi ý nghĩa khi đặt `debounceTime` trước hoặc sau ranh giới hủy, và khi dùng `distinctUntilChanged` với nút retry cùng ID.
8. Phân biệt **vòng đời store**, **vòng đời nguồn đầu vào** và **vòng đời request HTTP**; dùng injection context/injector đúng khi gắn Signal hoặc Observable.
9. Kiểm thử bằng `TestBed` và `HttpTestingController` cho các chuyển đổi `idle → loading → success/error`, A → B và destroy.
10. Không nhầm `rxMethod` với Observable trả response, Promise có thể `await`, NgRx Store `dispatch`, hoặc cơ chế tự động cache/persist dữ liệu.

## 1. Bài toán: Signals giữ state, RxJS điều phối công việc

Giả sử URL thay đổi:

~~~text
/courses/A  →  /courses/B  →  /courses/A
~~~

HTTP GET A lần đầu mất 700 ms, GET B mất 100 ms, rồi GET A lần hai mất 180 ms. UI chỉ được hiển thị **kết quả thuộc lượt yêu cầu hiện hành**, không phải response nào đến sau cùng trên đồng hồ.

Ta cần ba lớp rõ ràng:

| Lớp | Công việc | Ví dụ |
| --- | --- | --- |
| SignalStore state | Trả lời UI đang có dữ liệu/trạng thái gì | `selectedCourseId`, `course`, `status`, `error` |
| RxJS pipeline | Quyết định xử lý khi input mới đến | `switchMap` hủy GET A cũ, `catchError` giữ stream sống |
| HTTP/domain boundary | Gọi API và xác thực payload | `HttpClient.get<unknown>` → decode Course |

~~~mermaid
flowchart LR
    ROUTER["Route :id / UI Reload"]
    INPUT["rxMethod input"]
    RX["RxJS pipeline"]
    HTTP["HttpClient GET"]
    PATCH["patchState"]
    STATE["SignalStore state"]
    COMPUTED["withComputed"]
    VIEW["OnPush template"]
    ROUTER --> INPUT
    INPUT --> RX
    RX --> HTTP
    HTTP --> RX
    RX --> PATCH
    PATCH --> STATE
    STATE --> COMPUTED
    COMPUTED --> VIEW
~~~

Đặc biệt, `rxMethod` **không tự gọi HTTP**: pipeline do bạn định nghĩa quyết định liệu có `http.get(...)` hay không. `patchState` **không tự persist**: nó cập nhật state phía client. HTTP thành công cũng không tự bảo đảm body đúng kiểu TypeScript nếu chưa validate runtime.

## 2. SignalStore gồm những phần nào?

Một store tối giản:

~~~typescript
// counter.store.ts
import { computed } from '@angular/core';
import {
  patchState, signalStore, withComputed,
  withMethods, withState
} from '@ngrx/signals';

export const CounterStore = signalStore(
  withState({ count: 0 }),
  withComputed(({ count }) => ({
    double: computed(() => count() * 2)
  })),
  withMethods(store => ({
    increment(): void {
      patchState(store, { count: store.count() + 1 });
    }
  }))
);
~~~

~~~typescript
// Trong component hoặc service có injection context:
const counter = inject(CounterStore);
counter.increment();           // Method đồng bộ.
console.log(counter.count());   // Signal.
console.log(counter.double());  // Computed Signal.
~~~

Các vai trò:

- `withState` công bố những state Signals của store.
- `withComputed` công bố **derived Signals**; không nên lưu dư `double` thành writable state.
- `withMethods` cung cấp thao tác có quyền cập nhật qua `patchState`.
- `withHooks` gắn hành vi tạo/hủy store khi cần (xem mục 14).
- `rxMethod` là **một method reactive đặt trong `withMethods`**, không phải state Signal hoặc reducer NgRx.

**Lưu ý về provider:** mặc định `signalStore(...)` tạo một injectable class nhưng **không tự đăng ký toàn cục**. Muốn scope theo component, dùng `providers: [CounterStore]`; muốn scope toàn ứng dụng, cấu hình `signalStore({ providedIn: 'root' }, ...)`. Vòng đời này ảnh hưởng trực tiếp đến request đang chạy và tài nguyên mà `rxMethod` sở hữu.

## 3. rxMethod đến từ package nào và trả cái gì?

~~~typescript
import { rxMethod } from '@ngrx/signals/rxjs-interop';
import { tapResponse } from '@ngrx/operators';
import { patchState, signalStore } from '@ngrx/signals';
import { switchMap, pipe } from 'rxjs';
~~~

`rxMethod<Input>` nhận **một generator tạo pipeline Observable**. Trong các ví dụ:

~~~typescript
// Chữ ký ý tưởng; kiểu chính xác có thể khác qua các phiên bản:
const load = rxMethod<string>(
  pipe(
    switchMap(id => service.getById(id))
  )
);
~~~

Giá trị trả từ `rxMethod` là **một hàm có thể gọi với input**, có quản lý vòng đời; **không phải** `Observable<Course>` hay `Promise<Course>`. Đừng viết:

~~~typescript
// SAI: rxMethod không có hợp đồng trả dữ liệu HTTP
// const course = await store.loadById('A');
// store.loadById('A').subscribe(...);
~~~

Mẫu đúng:

~~~typescript
store.loadById('A');          // Khởi phát input.
const loading = store.status(); // Đọc Signal.
const course = store.course();  // Đọc state sau khi response đến.
~~~

**API phiên bản:** các ví dụ dưới đây áp dụng API `@ngrx/signals/rxjs-interop`, `withMethods` và `tapResponse({ next, error })` thuộc NgRx Signals hiện hành; cần dùng các gói `@ngrx/*` cùng phiên bản tương thích Angular dự án. Trong NgRx mới, cách gọi reactive method với Signal/Observable ngoài injection context **không có injector** đã bị cảnh báo deprecation; hãy gọi trong injection context hoặc truyền `{ injector }` tường minh. Không sao chép ví dụ dùng `tapResponse(successCallback, errorCallback)` đã bị thay bằng object signature.

### Điều gì xảy ra khi gọi nhiều lần?

~~~typescript
store.loadById('A');
store.loadById('B');
store.loadById('A');
~~~

Đây là ba **input emissions** đi vào pipeline method. Nếu pipeline có `switchMap`, mỗi input mới sẽ unsubscribe inner HTTP trước đó; nếu có `concatMap`, chúng được xếp hàng; nếu có `exhaustMap`, các input phát trong lúc inner đang chạy có thể bị bỏ qua.

**Vì vậy tên `rxMethod` không tự quy định concurrency.** Quyết định quan trọng nằm ở operator của generator.

## 4. Ba kiểu input: giá trị, Signal, Observable

`rxMethod<T>` có thể được gọi bằng **một giá trị T**, **một Signal/computation trả về T** hoặc **một Observable<T>**.

### Giá trị trực tiếp — một lần kích hoạt

~~~typescript
store.loadById('course-101');
store.loadById('course-202');
~~~

Mỗi lời gọi đưa **một input** vào pipeline method. Đây là lựa chọn hợp lý cho click **Tải lại**, submit hành vi đơn lẻ, hoặc một lệnh điều phối từ handler.

### Signal — theo dõi những lần thay đổi được quan sát

~~~typescript
import { signal, Injector, inject } from '@angular/core';

// Trong component có injection context:
const injector = inject(Injector);
const selectedId = signal('course-101');
store.loadById(selectedId, { injector });

// Sau đó:
selectedId.set('course-202');
~~~

`rxMethod` thiết lập theo dõi nguồn Signal qua cơ chế được hỗ trợ. Mọi lần source Signal đổi theo tín hiệu cập nhật của Angular sẽ cung cấp input mới cho method. Lưu ý Signals/effects có scheduling và equality riêng: **đừng mặc định callback chạy đồng bộ ngay giữa dòng `set(...)`**; test nên dùng cơ chế ổn định change detection/flush effects phù hợp phiên bản Angular.

### Observable — dùng trực tiếp luồng sự kiện

~~~typescript
import { Subject } from 'rxjs';

const routeIds$ = new Subject<string>();
const binding = store.loadById(routeIds$, { injector });

routeIds$.next('course-101');
routeIds$.next('course-202');

binding.destroy(); // Ngắt liên kết nguồn Observable này.
~~~

`binding.destroy()` hủy **subscription lấy input từ routeIds$**. Điều đó **không nhất thiết** hủy GET đã được kích hoạt bởi input trước đó nếu pipeline `rxMethod` vẫn còn sống trong một store root: inner HTTP là tài nguyên của **method pipeline**, không phải luôn thuộc riêng subscription của source input. Muốn đảm bảo hủy công việc đang chạy khi đóng màn hình, nên scope store theo vòng đời màn hình hoặc thiết kế một cancellation event/request owner rõ ràng (mục 15).

### Tránh subscribe hai lần vì hiểu nhầm

~~~typescript
// Không cần:
// routeIds$.subscribe(id => store.loadById(id));
// store.loadById(routeIds$); // ...đồng thời!
~~~

Hai cách nối nguồn cùng tồn tại sẽ tạo **hai emissions cho một sự kiện**. Chọn **một** nơi sở hữu subscription/cầu nối.

## 5. Ví dụ xuyên suốt: Course Detail Store

Ta thiết kế store cho **một trang chi tiết** với vòng đời theo component. Chính sách của ví dụ:

- Mỗi lần `loadById(id)` là một attempt, kể cả retry cùng ID.
- Khi bắt đầu tải mới, hiển thị loading và **xóa course cũ ở view** để không nhầm nội dung A thành B.
- GET mới nhất thắng trong **cùng pipeline** nhờ `switchMap`.
- `requestId` xác định một attempt, bảo vệ điểm commit nếu có callback bất thường hoặc nhiều writer.
- Lỗi HTTP/parse được chuyển thành `status='error'` nhưng **method vẫn nghe retry**.
- Store sống cùng component; khi component bị hủy, pipeline và HTTP đang chờ cũng được teardown.

### State và view model

~~~typescript
// course-detail.models.ts
export interface Course {
  readonly id: string;
  readonly title: string;
  readonly instructorId: string;
}

export type DetailStatus =
  | 'idle'
  | 'loading'
  | 'success'
  | 'error';

export interface CourseDetailState {
  readonly selectedCourseId: string | null;
  readonly activeRequestId: string | null;
  readonly course: Course | null;
  readonly status: DetailStatus;
  readonly error: string | null;
}

export const initialCourseDetailState: CourseDetailState = {
  selectedCourseId: null,
  activeRequestId: null,
  course: null,
  status: 'idle',
  error: null
};
~~~

Không lưu thêm writable `isLoading` vì đã có `status`. Có thể derive từ `computed(() => status()==='loading')`, tránh hai cờ mâu thuẫn. `course=null` khi loading là **chính sách cụ thể** của bài; sản phẩm muốn stale-while-revalidate có thể giữ cache và gắn nhãn `stale`/`reloading` rõ ràng.

### HTTP service và validate runtime

~~~typescript
// courses-api.service.ts
import {
  HttpClient, HttpErrorResponse
} from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { map, Observable } from 'rxjs';
import { Course } from './course-detail.models';

function decodeCourse(raw: unknown, requestedId: string): Course {
  if (typeof raw !== 'object' || raw === null) {
    throw new Error('Phản hồi không phải đối tượng Course');
  }
  const value = raw as Record<string, unknown>;
  const id = value['id'];
  const title = value['title'];
  const instructorId = value['instructorId'];

  if (id !== requestedId ||
      typeof title !== 'string' ||
      typeof instructorId !== 'string') {
    throw new Error('Response sai schema hoặc không đúng ID');
  }

  return { id: requestedId, title, instructorId };
}

export function safeCourseError(error: unknown): string {
  if (error instanceof HttpErrorResponse) {
    if (error.status === 404) return 'Không tìm thấy khóa học.';
    if (error.status === 0) return 'Không kết nối được máy chủ.';
  }
  return 'Không tải được khóa học. Hãy thử lại.';
}

@Injectable({ providedIn: 'root' })
export class CoursesApi {
  private readonly http = inject(HttpClient);

  getById(id: string): Observable<Course> {
    return this.http.get<unknown>(
      '/api/courses/' + encodeURIComponent(id)
    ).pipe(
      map(raw => decodeCourse(raw, id))
    );
  }
}
~~~

`http.get<unknown>` nhấn mạnh dữ liệu từ mạng chưa được TypeScript runtime xác minh. `map` ném lỗi khi ID/body không hợp lệ, để pipeline lỗi đi qua handler `tapResponse.error`. Không đưa raw `HttpErrorResponse` hoặc token vào state/log khi chỉ cần thông báo gọn cho người học.

### Sinh requestId cục bộ

~~~typescript
// detail-attempt-ids.service.ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class DetailAttemptIds {
  private sequence = 0;

  next(): string {
    return 'detail-' + String(++this.sequence);
  }
}
~~~

ID này phân biệt attempts **trong một app runtime**. Nếu request ID cần đối chiếu với server, nhiều tab hoặc distributed tracing, phải dùng giao thức ID phù hợp hơn. Không coi ID local là token cấp quyền truy cập hay idempotency key của backend.

## 6. Định nghĩa SignalStore với rxMethod và tapResponse

Đây là phần ghép đầy đủ của state, computed Signals và RxJS pipeline.

~~~typescript
// course-detail.store.ts
import { computed, inject } from '@angular/core';
import {
  patchState, signalStore, withComputed,
  withMethods, withState
} from '@ngrx/signals';
import { rxMethod } from '@ngrx/signals/rxjs-interop';
import { tapResponse } from '@ngrx/operators';
import { pipe, switchMap } from 'rxjs';
import {
  CourseDetailState, initialCourseDetailState
} from './course-detail.models';
import {
  CoursesApi, safeCourseError
} from './courses-api.service';
import {
  DetailAttemptIds
} from './detail-attempt-ids.service';

export const CourseDetailStore = signalStore(
  withState<CourseDetailState>(initialCourseDetailState),

  withComputed(({ status, course }) => ({
    isLoading: computed(() => status() === 'loading'),
    canRetry: computed(() => status() === 'error'),
    titleForView: computed(() =>
      course()?.title ?? '(Chưa có dữ liệu)'
    )
  })),

  withMethods((
    store,
    api = inject(CoursesApi),
    ids = inject(DetailAttemptIds)
  ) => {
    const isCurrent = (courseId: string, requestId: string) =>
      store.selectedCourseId() === courseId &&
      store.activeRequestId() === requestId &&
      store.status() === 'loading';

    return {
      loadById: rxMethod<string>(
        pipe(
          switchMap(courseId => {
            const requestId = ids.next();

            // Mỗi input, kể cả retry cùng ID, tạo attempt mới.
            patchState(store, {
              selectedCourseId: courseId,
              activeRequestId: requestId,
              course: null,
              status: 'loading',
              error: null
            });

            return api.getById(courseId).pipe(
              tapResponse({
                next: course => {
                  if (!isCurrent(courseId, requestId)) return;

                  patchState(store, {
                    course,
                    status: 'success',
                    error: null
                  });
                },
                error: (error: unknown) => {
                  if (!isCurrent(courseId, requestId)) return;

                  patchState(store, {
                    course: null,
                    status: 'error',
                    error: safeCourseError(error)
                  });
                }
              })
            );
          })
        )
      )
    };
  })
);
~~~

### Đọc pipeline theo từng bước

1. `loadById(id)` đẩy ID vào nguồn input do `rxMethod` sở hữu.
2. `switchMap` unsubscribe inner HTTP trước đó, nếu nó còn đang chạy, rồi nhận ID mới.
3. `ids.next()` tạo ID riêng cho attempt; `patchState` đưa UI vào `loading` và xác lập quyền ghi.
4. `api.getById` trả cold Observable; khi được subscribe nó mới bắt đầu công việc HTTP.
5. `tapResponse.next` chỉ được gọi khi service đã phát một `Course` hợp lệ.
6. `tapResponse.error` chuẩn hóa lỗi và ghi `error`, không để lỗi HTTP kết thúc **toàn bộ method pipeline**.
7. Trước mỗi `patchState` từ response, `isCurrent` kiểm tra ID khóa, request ID và trạng thái đang tải.

**Vì sao không có `distinctUntilChanged` trên `loadById`?** Nếu user đang xem A rồi bấm **Thử lại**, ID đầu vào vẫn là A. Nếu toàn bộ pipeline dùng `distinctUntilChanged()`, input A lần hai có thể bị loại, khiến retry **không tạo HTTP mới**. Trong trường hợp route param, có thể lọc trùng **ở nguồn Router**, giữ method nhận những lần retry cùng ID có ý nghĩa.

### Vì sao nên xử lý error bằng tapResponse?

`tapResponse` từ `@ngrx/operators` có cách dùng được hỗ trợ:

~~~typescript
tapResponse({
  next: value => { /* cập nhật state thành công */ },
  error: (error: unknown) => { /* cập nhật state lỗi */ }
});
~~~

Nó được thiết kế cho side-effect handlers trong RxJS và xử lý error theo hướng không làm outer reactive method chết. **Không dùng callback overload cũ**; các phiên bản NgRx mới sử dụng object signature. Với code không dùng `tapResponse`, bạn có thể dùng `catchError` **bên trong inner** và trả một giá trị fallback có kiểu, nhưng tuyệt đối không vô tình đặt catchError ngoài nguồn `rxMethod` rồi làm method ngừng nhận input sau lỗi.

### Tránh patchState trong finalize một cách mù quáng

~~~typescript
// PHẢN VÍ DỤ: không tự động giả định mọi finalize = hoàn tất thành công.
// finalize(() => patchState(store, { status: 'success' }));
~~~

`finalize` của Observable chạy khi **complete**, **error** hoặc **unsubscribe**. Trong `switchMap`, unsubscribe vì route đổi là bình thường. Nếu finalize của A ghi `success` sau khi B đã bắt đầu loading (đặc biệt trong một thiết kế nhiều writer hoặc scheduler khác), state có thể sai. Nếu cần dọn `isLoading` tại terminal, hãy kiểm tra request ID/trạng thái hiện hành và phân biệt outcome với cancellation.

### State transition mong đợi

~~~mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Loading: loadById(A)
    Loading --> Loading: loadById(B) thay A
    Loading --> Success: GET đúng attempt thành công
    Loading --> Error: GET đúng attempt thất bại
    Error --> Loading: retry cùng ID
    Success --> Loading: reload cùng ID
    Loading --> [*]: owner Store bị destroy
    Error --> [*]: owner Store bị destroy
    Success --> [*]: owner Store bị destroy
~~~

Store có thể được tạo và hủy nhiều lần theo Router, nên sơ đồ chỉ mô tả **vòng đời một instance**. Việc destroy store là kết thúc owner, không có nghĩa trạng thái `status` tự chuyển thành một giá trị cuối mới trước khi instance biến mất.

## 7. Angular OnPush component: Router Observable → rxMethod

Ví dụ component cung cấp store **ngay tại component**, vì request GET chi tiết chỉ thuộc màn hình đó.

~~~typescript
// course-detail-page.component.ts
import {
  ChangeDetectionStrategy, Component, inject, Injector
} from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import {
  distinctUntilChanged, filter, map
} from 'rxjs';
import { CourseDetailStore } from './course-detail.store';

@Component({
  selector: 'app-course-detail-page',
  standalone: true,
  providers: [CourseDetailStore],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @switch (store.status()) {
      @case ('idle') {
        <p>Chưa chọn khóa học.</p>
      }
      @case ('loading') {
        <p role="status">
          Đang tải {{ store.selectedCourseId() }}...
        </p>
      }
      @case ('success') {
        @if (store.course(); as course) {
          <h1>{{ course.title }}</h1>
          <p>Mã: {{ course.id }}</p>
          <button type="button" (click)="retry()">
            Tải lại
          </button>
        }
      }
      @case ('error') {
        <p role="alert">{{ store.error() }}</p>
        <button type="button" (click)="retry()">
          Thử lại
        </button>
      }
    }
  `
})
export class CourseDetailPageComponent {
  readonly store = inject(CourseDetailStore);
  private readonly route = inject(ActivatedRoute);
  private readonly injector = inject(Injector);

  constructor() {
    const courseId$ = this.route.paramMap.pipe(
      map(params => params.get('id')),
      filter((id): id is string =>
        id !== null && id.trim().length > 0
      ),
      distinctUntilChanged()
    );

    // Kết nối Observable input với rxMethod đúng lifecycle.
    this.store.loadById(courseId$, {
      injector: this.injector
    });
  }

  retry(): void {
    const id = this.store.selectedCourseId();
    if (id !== null) {
      this.store.loadById(id); // Static input; retry cùng ID vẫn chạy.
    }
  }
}
~~~

**Vì sao không gọi `subscribe` trong component?** Lời gọi `loadById(courseId$, { injector })` tạo cầu nối reactive tới method; component không cần một subscription thủ công thứ hai để chỉ gọi `loadById(id)`. Store là provider của component và Input subscription được gắn với injector của component; sau khi view bị hủy, các nguồn reactive/method của instance này được teardown.

**Giới hạn của ví dụ:** route `/courses/:id` đảm bảo `id` tồn tại khi màn hình hoạt động. Nếu `id` biến mất nhưng component vẫn ở nguyên instance, `filter` sẽ bỏ emission `null` mà **không tự hủy request cũ**. Trong màn hình có route ID tùy chọn, thiết kế `rxMethod<string | null>` với nhánh `null` để reset/cancel và state `idle` phù hợp, không im lặng bỏ qua.

### Router reuse và retry

- `paramMap` có thể phát ID mới khi Router tái sử dụng cùng component; `distinctUntilChanged` tránh lặp GET do route chỉ emit lại cùng ID.
- `retry()` gọi method với **giá trị tĩnh**, nên dù ID không đổi vẫn tạo attempt mới.
- `store.status()`, `store.error()` và `store.course()` là Signals; template `OnPush` theo dõi chúng qua Angular.
- Không cần một writable `component.course` sao chép từ store: như vậy tạo hai nguồn sự thật.

## 8. Timeline A → B → A và hủy request cũ

Nếu các GET chưa hoàn tất, `switchMap` làm việc theo thứ tự:

~~~text
t0   route A         -> rxMethod nhận A
     status=loading, requestId=detail-1
     HttpClient subscribe GET /api/courses/A

t1   route B         -> rxMethod nhận B
     unsubscribe GET A/detail-1
     status=loading, requestId=detail-2
     HttpClient subscribe GET /api/courses/B

t2   route A         -> rxMethod nhận A lần mới
     unsubscribe GET B/detail-2
     status=loading, requestId=detail-3
     HttpClient subscribe GET /api/courses/A

t3   A/detail-3 trả về hợp lệ
     isCurrent(A,detail-3)=true
     status=success, course=A phiên mới
~~~

~~~mermaid
sequenceDiagram
    actor U as User/Router
    participant S as SignalStore
    participant R as rxMethod/switchMap
    participant H as HttpClient
    U->>S: A
    S->>R: loadById(A)
    R->>S: loading, detail-1
    R->>H: GET A
    U->>S: B
    S->>R: loadById(B)
    R-->>H: unsubscribe A
    R->>S: loading, detail-2
    R->>H: GET B
    U->>S: A
    S->>R: loadById(A)
    R-->>H: unsubscribe B
    R->>S: loading, detail-3
    R->>H: GET A mới
    H-->>R: A/detail-3 success
    R->>S: patchState success nếu isCurrent
~~~

Trong **cùng RxJS pipeline có `switchMap`**, response A/detail-1 sau khi unsubscribed sẽ không emit vào subscriber này. Nhưng cancellation ở client **không đảm bảo backend đã ngừng xử lý**. Nếu một SDK/Promise độc lập tự patch state mà không theo subscription, `switchMap` của method này không thể ngăn callback đó: phải bảo vệ mọi writer bằng cơ chế version/owner/correlation tương ứng.

### RequestId và ID entity khác nhau

~~~text
A1: courseId=A, requestId=detail-1
B : courseId=B, requestId=detail-2
A2: courseId=A, requestId=detail-3
~~~

Kiểm tra mỗi `courseId===A` là chưa đủ với A1 và A2. `requestId` giúp xác định **thế hệ của lần tải**, đồng thời giúp đọc log và test dễ dàng.

## 9. Khi thay đổi selection, có nên giữ dữ liệu cũ?

Hai chính sách UI hợp lệ:

| Chính sách | Khi tải B sau A thành công | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| **Reset-on-load** (ví dụ chính) | `course=null`, `status=loading` | Không hiển thị nhầm A như dữ liệu B | Có thể nhấp nháy/loading skeleton |
| **Stale-while-revalidate** | Giữ A hoặc cache B có gắn nhãn stale | Ít gián đoạn | UI phải phân biệt dữ liệu cũ và ID đang xem |

Trong ứng dụng có cache entity theo ID, state có thể là:

~~~typescript
interface DetailWithCache {
  readonly requestedCourseId: string | null;
  readonly activeRequestId: string | null;
  readonly status: 'idle' | 'loading' | 'success' | 'error';
  readonly entities: Readonly<Record<string, Course | undefined>>;
  readonly error: string | null;
}
~~~

Khi requested ID là B nhưng cache mới có A, **không** lấy “bản ghi bất kỳ gần nhất” làm B. Selector phải lookup `entities[requestedCourseId]` với guard `undefined`, đồng thời hiển thị freshness/loading rõ ràng.

**Không dùng `isLoading=false` như bằng chứng đã có dữ liệu.** Nó cũng có thể có nghĩa idle hoặc error. Với SignalStore, dựa trên `status` và sự hiện diện của Course hợp lệ khi render.

## 10. rxMethod cho ô tìm kiếm: debounce đặt ở đâu?

Trang tìm kiếm thường muốn đợi khoảng 300 ms sau lần gõ cuối rồi mới gọi HTTP. Có hai pipeline trông giống nhau nhưng **khác thời điểm hủy GET cũ**.

### Mẫu A — debounce trước switchMap

~~~typescript
rxMethod<string>(
  pipe(
    debounceTime(300),
    distinctUntilChanged(),
    switchMap(query => api.search(query))
  )
);
~~~

Giả sử GET cho `angular` vẫn chạy. User gõ thêm ký tự thành `angular s` ở thời điểm t=0. Vì `debounceTime` **chưa emit query mới** cho `switchMap`, GET `angular` có thể tiếp tục chạy từ t=0 đến t=300 ms, thậm chí emit data cũ trong khoảng đó. Với nhiều UI đây có thể chấp nhận được nếu selector/guard không cho stale data che intent mới; nhưng **không thể tuyên bố request cũ được hủy ngay lúc gõ**.

### Mẫu B — outer switchMap hủy ngay cả timer và HTTP

~~~typescript
rxMethod<string>(
  pipe(
    switchMap(query =>
      timer(300).pipe(
        switchMap(() => api.search(query))
      )
    )
  )
);
~~~

Ở mẫu B, nguồn `rxMethod` nhận query mới là outer `switchMap` unsubscribe toàn bộ inner cũ **ngay lúc input mới đến**, gồm timer chờ hoặc GET đang chạy; sau 300 ms không có input mới mới bắt đầu GET query tiếp theo.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant M as rxMethod
    participant T as timer(300)
    participant H as HttpClient
    U->>M: query = angular
    M->>T: bắt đầu timer
    T-->>M: qua 300ms
    M->>H: GET angular
    U->>M: query = angular s
    M-->>H: unsubscribe GET angular
    M->>T: timer mới 300ms
    T-->>M: qua 300ms
    M->>H: GET angular s
~~~

**Nguyên tắc:** chọn placement dựa trên yêu cầu freshness/hủy thực sự. Nếu sản phẩm cần giữ kết quả cũ hiển thị trong lúc debounce, hãy tách state `typedQuery` với `committedQuery` và gắn nhãn dữ liệu stale thay vì giấu khoảng trễ vào operator rồi suy diễn sai.

## 11. Một Search SignalStore có hủy tức thời và trạng thái rõ ràng

Ta minh họa cách đóng gói toàn bộ pipeline này trong một SignalStore thứ hai; không dùng cùng instance với trang chi tiết ở mục 6.

### Search API

~~~typescript
// course-search-api.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { map, Observable } from 'rxjs';
import { Course } from './course-detail.models';

function isCourse(row: unknown): row is Course {
  if (typeof row !== 'object' || row === null) return false;
  const value = row as Record<string, unknown>;
  return typeof value['id'] === 'string' &&
    typeof value['title'] === 'string' &&
    typeof value['instructorId'] === 'string';
}

@Injectable({ providedIn: 'root' })
export class CourseSearchApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly Course[]> {
    return this.http.get<unknown>('/api/courses', {
      params: { q: query }
    }).pipe(
      map(raw => {
        if (!Array.isArray(raw) || !raw.every(isCourse)) {
          throw new Error('Danh sách Course sai schema');
        }
        return raw as Course[];
      })
    );
  }
}
~~~

### Search state và reactive method

~~~typescript
// course-search.store.ts
import { computed, inject } from '@angular/core';
import {
  patchState, signalStore, withComputed,
  withMethods, withState
} from '@ngrx/signals';
import { rxMethod } from '@ngrx/signals/rxjs-interop';
import { tapResponse } from '@ngrx/operators';
import { EMPTY, pipe, switchMap, timer } from 'rxjs';
import { Course } from './course-detail.models';
import { CourseSearchApi } from './course-search-api.service';
import { safeCourseError } from './courses-api.service';

interface SearchState {
  readonly query: string;
  readonly results: readonly Course[];
  readonly status: 'idle' | 'loading' | 'success' | 'error';
  readonly error: string | null;
}

export const CourseSearchStore = signalStore(
  withState<SearchState>({
    query: '',
    results: [],
    status: 'idle',
    error: null
  }),
  withComputed(({ results, status }) => ({
    resultCount: computed(() => results().length),
    isLoading: computed(() => status() === 'loading')
  })),
  withMethods((store, api = inject(CourseSearchApi)) => ({
    search: rxMethod<string>(
      pipe(
        switchMap(rawQuery => {
          const query = rawQuery.trim().toLocaleLowerCase('vi');

          // Đổi query tức thì làm hủy timer/HTTP cũ.
          patchState(store, {
            query,
            results: [],
            status: query ? 'loading' : 'idle',
            error: null
          });

          if (!query) return EMPTY; // Không gửi GET rỗng.

          return timer(300).pipe(
            switchMap(() =>
              api.search(query).pipe(
                tapResponse({
                  next: results =>
                    patchState(store, {
                      results,
                      status: 'success',
                      error: null
                    }),
                  error: (error: unknown) =>
                    patchState(store, {
                      results: [],
                      status: 'error',
                      error: safeCourseError(error)
                    })
                })
              )
            )
          );
        })
      )
    )
  }))
);
~~~

Hàm `search` không có `distinctUntilChanged` ở đầu, nên **retry cùng query** vẫn chạy được. Component dùng nguồn `valueChanges` có thể đặt `distinctUntilChanged` **chỉ ở nguồn user typing** để tránh lặp từ form; nút “Tìm lại” gọi `store.search(store.query())` như một action khác.

### Phân biệt loading và debouncing

Store mẫu đặt `status='loading'` ngay khi nhận input mới, **bao gồm 300 ms chờ timer**. Đây là lựa chọn UX. Nếu cần hiển thị “đang chờ người dùng gõ xong” tách với “HTTP đang chạy”, có thể thêm `status='debouncing'` rồi chuyển `loading` trong nhánh sau `timer`. Đừng đặt tên “HTTP đã bắt đầu” cho 300 ms chưa subscribe HTTP.

**Lưu ý:** policy này reset `results=[]` khi query đổi. Nếu muốn giữ results cũ trong lúc chờ, cần có `displayedQuery`/`resultQuery` hoặc stale marker rõ để không hiển thị thẻ của `angular` như thể chúng là kết quả `angular s`.

### Test tư duy về timing

~~~text
t0     input "an"   → outer switchMap tạo timer-1
t100   input "ang"  → timer-1 bị hủy; tạo timer-2
t250   input "angu" → timer-2 bị hủy; tạo timer-3
t550   timer-3 emit → mới subscribe GET q=angu
t600   input "angul"→ GET q=angu bị hủy; timer-4 bắt đầu
t900   timer-4 emit → GET q=angul
~~~

Mỗi input mới **hủy ngay công việc chưa hoàn tất của input trước**, không đợi một lượt debounce mới rồi mới unsubscribe. Điều này khác mẫu A ở mục 10.

## 12. RxJS operator không phải một lựa chọn chung cho mọi mutation

`rxMethod` cho phép nhiều toán tử higher-order. Ý nghĩa nghiệp vụ khác nhau:

| Operator | Khi A đang chạy mà B tới | Tình huống thường phù hợp |
| --- | --- | --- |
| `switchMap` | Hủy inner A, chạy B | GET theo selection/search mới nhất |
| `exhaustMap` | B bị bỏ nếu A chưa hoàn tất | Submit form chống double-click một lượt |
| `concatMap` | B xếp hàng sau A | Những lệnh cần đảm bảo thứ tự |
| `mergeMap` | A và B có thể chạy đồng thời | Công việc độc lập, có correlation |

### Với POST, unsubscribe không có nghĩa rollback

~~~text
UI Submit(A) → HTTP POST A được gửi
UI Submit(B) → switchMap unsubscribe POST A
Server đã commit A trước khi nhận hủy
UI chỉ quan sát kết quả B và tưởng A chưa được lưu
~~~

Đây là cách đánh mất khả năng đối soát. Nếu mỗi lệnh ghi phải được xử lý, có thể chọn `concatMap`; nếu không muốn thêm lệnh trong lúc pending, cân nhắc `exhaustMap`; nếu các lệnh độc lập, có thể chọn `mergeMap` kèm request/command ID. **Không operator nào tự cấp idempotency cho backend.**

### Ví dụ mutation bằng exhaustMap

~~~typescript
// course-save.store.ts — một store độc lập cho ví dụ mutation
import { inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  patchState, signalStore, withMethods, withState
} from '@ngrx/signals';
import { rxMethod } from '@ngrx/signals/rxjs-interop';
import { tapResponse } from '@ngrx/operators';
import { exhaustMap, pipe } from 'rxjs';

interface SaveCommand {
  readonly courseId: string;
  readonly title: string;
}

interface SavedCourse {
  readonly id: string;
  readonly title: string;
}

export const CourseSaveStore = signalStore(
  withState({
    saving: false,
    savedTitle: null as string | null,
    error: null as string | null
  }),
  withMethods((store, http = inject(HttpClient)) => ({
    save: rxMethod<SaveCommand>(
      pipe(
        exhaustMap(command => {
          patchState(store, { saving: true, error: null });

          return http.put<SavedCourse>(
            '/api/courses/' + encodeURIComponent(command.courseId),
            { title: command.title }
          ).pipe(
            tapResponse({
              next: saved => patchState(store, {
                saving: false,
                savedTitle: saved.title,
                error: null
              }),
              error: () => patchState(store, {
                saving: false,
                error: 'Không xác nhận được kết quả lưu.'
              })
            })
          );
        })
      )
    )
  }))
);
~~~

**Giới hạn của ví dụ SaveStore:** endpoint được giả định trả record đã commit; `http.put<SavedCourse>` chỉ khai báo kiểu, chưa validate runtime. Ngắt kết nối sau khi gửi PUT có thể khiến kết quả commit **chưa xác định**, vì vậy thông báo cố ý không khẳng định “server chưa lưu”. Khi cần retry đúng nghiệp vụ, bổ sung command ID/idempotency, kiểm tra version/ETag và query trạng thái backend. `exhaustMap` chỉ chống input mới trong một **inner đang chạy**, không chống trùng giữa tab/refresh hoặc khi server đã xử lý nhưng client không biết.

### Khi kết quả API là 202 Accepted

HTTP `202 Accepted` cho một job `queued` chỉ xác nhận server nhận lệnh, **không** chứng minh job đã hoàn tất. Đặt state `queued`/`running` rồi theo dõi `jobId` bằng polling hoặc server events; không đặt `saving=false`/`success=true` cho công việc nghiệp vụ dài chỉ vì 202 nếu hợp đồng chưa xác nhận completion.

## 13. Vì sao các lỗi đặt catchError sai vị trí làm rxMethod ngừng chạy?

Phản ví dụ dùng `catchError` ở ngoài các inner requests:

~~~typescript
// SAI về lifetime: lỗi của một HTTP có thể thay thế
// toàn bộ source pipeline bằng một Observable hoàn tất.
rxMethod<string>(
  pipe(
    switchMap(id => api.getById(id)),
    catchError(() => EMPTY)
  )
);
~~~

Sau lỗi đầu tiên, outer Observable đã chuyển sang `EMPTY` và complete. Khi gọi method lần sau, nguồn `rxMethod` có thể không còn subscription xử lý giá trị mới. Kết quả: lần đầu lỗi 503, lần bấm **Thử lại** tiếp theo không gửi HTTP.

Mẫu tự xử lý error trong inner:

~~~typescript
rxMethod<string>(
  pipe(
    switchMap(id =>
      api.getById(id).pipe(
        tapResponse({
          next: course => handleSuccess(course),
          error: (error: unknown) => handleError(error)
        })
      )
    )
  )
);
~~~

`handleSuccess`/`handleError` trong đoạn này là **callback ví dụ** đã định nghĩa trong owner method. Trong code thực hành, chúng gọi `patchState` có guard đúng ID/request. Sự khác biệt là vị trí bắt lỗi: **inner HTTP có thể lỗi mà outer source tiếp tục nhận input**.

### Không che lỗi lập trình bằng catchError quá rộng

Một error do HTTP/decoder cần được chuyển thành thông báo UI; một error do code bug trong logic patching/logger cần được quan sát chẩn đoán và sửa, không tự động nuốt mãi rồi báo “không có kết quả”. Với `tapResponse.error`, hãy tránh đưa raw error có thông tin nhạy cảm ra template. Test cả HTTP 503 và payload status 200 sai schema.

## 14. withHooks và tự động nối một Signal đầu vào

Nếu một store có state `query` riêng và muốn mọi lần `query` đổi tự chạy search, bạn có thể dùng `withHooks.onInit` để nối nguồn Signal **một lần khi store được tạo**.

~~~typescript
// Minh họa cấu trúc, dùng như phần mở rộng của SearchStore:
import {
  signalStore, withState, withMethods,
  withHooks, patchState
} from '@ngrx/signals';
import { rxMethod } from '@ngrx/signals/rxjs-interop';
import { switchMap, EMPTY } from 'rxjs';

export const AutoQueryStore = signalStore(
  withState({ query: '' }),
  withMethods(store => ({
    changeQuery(query: string): void {
      patchState(store, { query });
    },
    onQuery: rxMethod<string>(
      switchMap(() => {
        // Gọi API/patchState ở đây nếu query hợp lệ.
        // Ví dụ lifecycle chỉ minh họa tính reactivity.
        return EMPTY;
      })
    )
  })),
  withHooks({
    onInit(store) {
      // Truyền Signal, KHÔNG phải snapshot store.query().
      store.onQuery(store.query);
    }
  })
);
~~~

Trong ví dụ:

- `store.onQuery(store.query)` nối **Signal**; khi `changeQuery` patch query, reactive method nhận input mới.
- `store.onQuery(store.query())` chỉ truyền **giá trị hiện tại**, không theo dõi thay đổi trong tương lai.
- `withHooks.onInit` chạy trong lifecycle store; không đặt liên kết lại trong một method được gọi nhiều lần nếu không cần.
- `onQuery` ở đây trả `EMPTY`, không thực sự gọi API; nội dung đầy đủ có API nằm ở `CourseSearchStore` mục 11.

**Tránh vòng lặp:** nếu pipeline nhận `store.query` rồi mỗi lần input chạy lại `patchState(store,{query})`, việc cập nhật query từ bên trong chính watcher có thể tạo vòng phản ứng hoặc chạy thừa tùy equality. Cầu nối tốt thường **đọc query Signal** và cập nhật **result/status Signals**, không tự sửa lại query nếu giá trị chưa đổi.

### Lifecycle store và onDestroy

`withHooks.onDestroy` phù hợp cho cleanup **tài nguyên riêng** store tự tạo (ví dụ timer/SDK có hàm giải phóng), còn reactive method do `rxMethod` tạo đã có lifecycle cleanup theo cơ chế của thư viện. Không nên tự gọi `rxMethod.destroy()` tùy tiện từ một component nếu nó đang là method dùng chung cho các nguồn khác trong cùng store.

## 15. Ba vòng đời khác nhau: owner Store, nguồn input và HTTP inner

Đây là một trong những điểm khó nhất của `rxMethod`:

~~~mermaid
flowchart TB
    STORE["SignalStore owner / Injector"]
    METHOD["rxMethod source pipeline"]
    CALLER["Caller Input: Signal/Observable"]
    BIND["Input subscription / watcher"]
    HTTP["Inner GET via switchMap"]
    STORE --> METHOD
    CALLER --> BIND
    BIND --> METHOD
    METHOD --> HTTP
~~~

| Thứ bị hủy | Điều thường dừng | Điều **không được tự suy diễn** |
| --- | --- | --- |
| `binding.destroy()` từ lời gọi Observable | Subscription **đưa input từ Observable ấy vào method** | GET đã được source phát trước đó chắc chắn bị hủy |
| `binding.destroy()` từ lời gọi Signal | Watcher của Signal input đó | Inner GET đang chạy trong method chắc chắn bị hủy |
| Store component-scoped bị destroy | Method pipeline của instance và các inner mà pipeline sở hữu | Backend ngừng xử lý request |
| Method bị gọi với input mới dưới `switchMap` | Inner Observable trước đó bị unsubscribe | Promise/SDK bên ngoài pipeline tự dừng |
| `store.loadById.destroy()` | **Toàn bộ method source pipeline** của store instance | Method còn có thể dùng như mới sau khi destroy |

### Vì sao hủy input không hủy công việc đã bắt đầu?

`rxMethod` có nguồn input nội bộ; lời gọi với Observable/Signal **nối nguồn đó** vào pipeline dùng chung của method instance. Khi Observable input phát một giá trị, nó đã khởi động inner HTTP theo operator. Sau đó chỉ ngắt subscription của Observable input, **không có gì bắt buộc phát một giá trị mới** để `switchMap` unsubscribe inner. Inner có thể tiếp tục cho tới khi HTTP xong, một input mới đến, hoặc method/store bị destroy.

Ví dụ:

~~~typescript
const input$ = new Subject<string>();
const ref = store.loadById(input$, { injector });
input$.next('A');  // GET A đã được khởi tạo.
ref.destroy();     // Chỉ ngắt nguồn input$ này.

// ĐỪNG suy ra GET A đã bị hủy ở đây.
// Nếu store/method vẫn sống, GET A có thể hoàn tất.
~~~

**Thiết kế khuyến nghị cho trang riêng:** cung cấp `CourseDetailStore` trong `providers` của component. Khi Router destroy component, store instance và method pipeline thuộc injector component được dọn. Khi cần store root vì cache dùng chung, hãy thiết kế **cancellation theo owner/request** để không vô tình dừng công việc của feature khác.

### Có nên dùng store root cho mọi request?

Không. Một root store tồn tại cho tới khi app được phá hủy, không tự biến mất khi component tạm rời view. Nếu store root có một `rxMethod` nhận các input từ nhiều panel, `switchMap` **kết nối chúng vào cùng nguồn method**: panel B có thể hủy GET của panel A. Điều đó chỉ đúng nếu nghiệp vụ là **một selection toàn cục duy nhất**.

Khi nhiều panel độc lập:

- Cung cấp store theo component hoặc route.
- Hoặc thiết kế nhiều method/stream theo `ownerId`, mỗi owner có quyền và cancellation riêng.
- Không lấy `selectedCourseId` toàn cục duy nhất để quyết định response của nhiều panel đồng thời.
- Nếu cần cache entity canonical chung, phân tách **entity cache** khỏi **request/view state**.

### Không nhầm ngắt source với ngắt shared HTTP

Nếu `api.getById` được bọc bằng `shareReplay` và còn subscriber khác, unsubscribe của một consumer có thể không hủy network upstream tùy `refCount` và chính sách chia sẻ. Muốn kết luận request thật bị hủy ở client, hãy test đúng HTTP subscription và cấu hình sharing; đừng suy đoán từ việc UI biến mất.

## 16. Injection context trong NgRx hiện đại

NgRx sử dụng Angular injection context để tạo watcher/subscription có vòng đời. Khi tạo `rxMethod` bên trong `withMethods`, factory này được gọi trong injection context của store.

Ngược lại, khi **gọi reactive method với Signal hoặc Observable**, cần xác định injector sở hữu input watcher. Cách rõ ràng:

~~~typescript
import { Injector, inject } from '@angular/core';

class ExampleOwner {
  private readonly injector = inject(Injector);
  private readonly store = inject(CourseDetailStore);
  private readonly selectedCourseId = signal('A');

  constructor() {
    this.store.loadById(this.selectedCourseId, {
      injector: this.injector
    });
  }
}
~~~

Đây là **minh họa trong class có Angular injection context**, không phải class được tự tạo bằng `new ExampleOwner()` ở ngoài DI. Nếu dùng trong component thực, khai báo class bằng `@Component` hoặc `@Injectable` và cung cấp các providers phù hợp.

**Quy tắc:**

- Lời gọi **giá trị trực tiếp** như `store.loadById('A')` không thiết lập watcher reactive mới; có thể dùng trong click handler thông thường.
- Lời gọi **Signal/Observable** có thể tạo watcher/subscription gắn injector; nên gọi trong constructor/field initializer/onInit có context hoặc truyền `{ injector }`.
- Một số phiên bản NgRx cũ có thể âm thầm fallback injector khi gọi ngoài context, nhưng deprecation warning của phiên bản mới báo đây không phải mẫu nên tiếp tục phụ thuộc.
- Khi dùng một service root kết nối Observable từ component, truyền đúng **injector của component**, không tùy tiện dùng root injector rồi mong source tự dọn khi component destroy.
- Nếu dùng `runInInjectionContext`, hãy bảo đảm context thật sự thuộc owner mong muốn, không dùng nó để giấu một vòng đời chưa xác định.

### Một ví dụ sai về constructor

~~~typescript
// SAI: reactive method gọi ngoài injection context và không
// chỉ định injector là cách dễ gây cảnh báo lifecycle.
function wireUpFromPlainCallback(
  store: InstanceType<typeof CourseDetailStore>,
  routeId$: Observable<string>
) {
  store.loadById(routeId$);
}
~~~

Đoạn này còn dùng `InstanceType<typeof CourseDetailStore>` để mô tả type, nhưng kiểu ấy không giải quyết vấn đề runtime. Sửa bằng cách **truyền `Injector` từ owner** và gọi `store.loadById(routeId$, { injector })`, hoặc gọi trong component constructor có context.

## 17. Các cơ chế khác được hỗ trợ: không phải mọi thứ đều cần rxMethod

| Công việc | Lựa chọn | Khi nào hợp lý |
| --- | --- | --- |
| Tăng biến đếm, chọn tab, sửa filter đồng bộ | `withMethods` với `patchState` | Không cần RxJS hay một async pipeline |
| Derived state thuần | `withComputed`/`computed` | Không có side effect |
| Đồng bộ hóa Signal đầu vào bằng callback đơn giản | `signalMethod` (nếu API của phiên bản dự án hỗ trợ) hoặc method thông thường | Không cần time-based operators |
| Async HTTP cùng input thay đổi, debounce/cancel/retry | `rxMethod` | Cần RxJS concurrency operators |
| Một HTTP GET dạng resource với status/value/error do Angular quản lý | `httpResource` | View chủ yếu **đọc** dữ liệu theo reactive request |
| Observable loader nhưng muốn Resource API | `rxResource` | Dữ liệu đọc gắn reactive params và resource lifecycle |
| Một Observable chỉ cần render | `AsyncPipe` hoặc `toSignal` tại owner | Không nhất thiết phải patch vào SignalStore |
| App đã dùng NgRx Store/Actions/Effects | NgRx Effect + selectors | Giữ kiến trúc global action hiện có |
| Đơn giản chỉ cần một Promise | `async` method trong `withMethods` | Có error handling và guard lifecycle phù hợp |

**Không có nghĩa thay `rxMethod` bằng `signalMethod` cho mọi HTTP.** `signalMethod` không tự cung cấp các operator `switchMap/debounceTime/retry/concatMap` cần thiết cho đồng thời bất đồng bộ. Tương tự, Angular `effect` phù hợp khi thực hiện side effects liên quan Signal, nhưng không nên dùng nó làm cơ chế sao chép derived state bằng `set` vô tội vạ; derived state thuộc `computed`.

### Ví dụ method đồng bộ

~~~typescript
// Minh họa trong withMethods của store có query Signal:
withMethods(store => ({
  changeQuery(query: string): void {
    if (store.query() !== query) {
      patchState(store, { query });
    }
  }
}));
~~~

Không cần `rxMethod` chỉ để gán một string. Khi query thay đổi dẫn tới HTTP, một reactive method đã được nối vào query Signal (qua `withHooks`) có thể tự điều phối tải; hai trách nhiệm này nên tách nếu muốn test rõ.

### Angular httpResource / rxResource khác với SignalStore method

`httpResource` (Angular) thường cung cấp trực tiếp **request, status, value và error** cho một GET theo reactive input; `rxResource` nhận một Observable loader để có Resource API. Với bài toán *đọc dữ liệu* chỉ thuộc một view, resource có thể đơn giản hơn một store chứa nhiều state fields và thủ công patch loading/error.

Tuy nhiên:

- Resource **không tự quyết định** caching/normalization toàn ứng dụng hay mutation domain.
- Cần đọc đúng `status`/`hasValue()` trước khi gọi `value()` theo hợp đồng Resource; đặc biệt `value()` có thể throw khi Resource ở error.
- Với HTTP GET cần validate schema runtime, dùng cơ chế parse/transform mà resource cho phép, không coi generic type của HTTP là kiểm tra JSON.
- Nếu source là Observable nhiều emission hoặc muốn gộp nhiều input, hãy xét tính chất loader và completion/cancellation của `rxResource` theo phiên bản Angular.
- Đừng dùng cả Resource **và** một SignalStore writable cache riêng cho cùng dữ liệu mà không xác định rõ đâu là canonical source.

### Với NgRx Events plugin

NgRx Signals có hướng **event-based state** qua package events. Trong NgRx mới, tên feature handler được hỗ trợ là `withEventHandlers` thay cho tên cũ `withEffects` trong package events. Đây **không phải** `@ngrx/effects` của Global Store; cũng không thay thế nhu cầu chọn operator/guard đúng cho tác vụ. Khi dự án dùng event API, chọn tài liệu đúng phiên bản, tránh trộn những import chưa tồn tại vào một bài `rxMethod`.

## 18. RxJS bridges: tránh tạo hai nguồn sự thật

Angular có `toSignal` và `toObservable` khi cần chuyển dữ liệu qua ranh giới:

~~~typescript
import { toSignal } from '@angular/core/rxjs-interop';
import { Observable } from 'rxjs';

// Trong component/service có injection context:
declare const status$: Observable<'idle' | 'loading'>;
const status = toSignal(status$, {
  initialValue: 'idle'
});
~~~

Đây là **snippet về chuyển đổi**, giả định `status$` đã được cung cấp; nó không phải một file độc lập tạo ra status từ hư không. Nếu chỉ cần render Observable bằng `AsyncPipe`, có thể không cần `toSignal`.

### Điều không nên làm

~~~typescript
// PHẢN VÍ DỤ — tạo hai state writable cùng dữ liệu:
// rxMethod(...tap(course => patchState(store, { course })))
// plus componentCourse.set(course) in a separate subscribe
// plus another effect syncing componentCourse back to store...
~~~

Một vòng copy như vậy dễ sinh phản ứng lặp, stale data và thứ tự không rõ. Khi SignalStore là nguồn canonical, template chỉ đọc `store.course()`; khi Resource là nguồn canonical, derive view từ resource; khi NgRx Store giữ entity toàn cục, đọc selector thay vì tạo một bản writable khác.

### Khi kết hợp toObservable với rxMethod

Nếu một Signal đầu vào có thể truyền **trực tiếp** vào `rxMethod`, thường không cần `toObservable` trước:

~~~typescript
// Đủ:
store.loadById(selectedId, { injector });

// Không cần xây thêm cầu nối hai lần:
// store.loadById(toObservable(selectedId), { injector });
~~~

Chỉ dùng `toObservable` khi pipeline ngoài method thật sự cần thao tác trên Observable chung với các nguồn khác, hoặc API bên ngoài bắt buộc nhận Observable. Mỗi bridge thêm một nơi cần hiểu scheduling và lifecycle.

## 19. Debug một rxMethod bằng các mốc thực

Khi người dùng báo “click tải lại nhưng không thấy gì”, hãy kiểm tra theo thứ tự:

~~~mermaid
flowchart TB
    CLICK["Click / route event"]
    INPUT{"rxMethod nhận input?"}
    OP{"Operator cho qua?"}
    SUB{"HTTP được subscribe?"}
    RES{"Có next/error?"}
    GUARD{"requestId còn đúng?"}
    STATE{"patchState thay state?"}
    VIEW["Template đọc Signals"]
    CLICK --> INPUT
    INPUT -->|Có| OP
    OP -->|Có| SUB
    SUB -->|Có| RES
    RES -->|Có| GUARD
    GUARD -->|Có| STATE
    STATE -->|Có| VIEW
~~~

| Triệu chứng | Nơi kiểm tra |
| --- | --- |
| Click không tạo request | Handler, input ref, injection context, `distinctUntilChanged` |
| Request bị trì hoãn 300 ms | Vị trí `debounceTime` hoặc `timer` |
| GET A vẫn đến sau khi B được gõ | Debounce trước switchMap, shared Observable, SDK ngoài pipeline |
| HTTP 503 rồi retry không chạy | `catchError` nằm ngoài inner và làm source complete |
| Có HTTP 200 nhưng status error | Decoder/schema sai; HTTP transport success chưa phải domain success |
| Có response nhưng UI không đổi | `isCurrent` loại stale, sai store instance/provider, OnPush template đọc nhầm |
| Khi destroy component GET vẫn chạy | Store có phải root? Input ref bị hủy nhưng pipeline còn sống? |
| Hai GET cho một route event | Hai kết nối input hoặc hai store owner cùng gọi |
| Bấm retry cùng ID không có GET | `distinctUntilChanged` nằm sai vị trí trên method |
| Loading không tắt khi cancel | State policy khi đổi input hoặc guard/finalize sai |

### Không xem finalize là bằng chứng lỗi

~~~typescript
source$.pipe(
  finalize(() => {
    // Chạy khi complete, error hoặc unsubscribe.
  })
);
~~~

Muốn phân biệt hủy với lỗi, cần ghi terminal `next/error/complete` và lý do input mới/owner destroy. Log có thể dùng `requestId` nhưng **không đưa raw HTTP body/token vào DevTools**. Với GET A bị hủy vì selection B, đó là trạng thái điều phối hợp lệ, không phải lỗi server.

## 20. Test CourseDetailStore: loading chỉ đổi thành success sau HTTP

Unit test cho `rxMethod` không cần một Browser chạy thật; dùng `TestBed` để tạo SignalStore trong injection context và `HttpTestingController` để điều khiển response.

### Setup TestBed

~~~typescript
// course-detail.store.spec.ts
import {
  provideHttpClient
} from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  Injector
} from '@angular/core';
import {
  TestBed
} from '@angular/core/testing';
import { Subject } from 'rxjs';
import { CourseDetailStore } from './course-detail.store';

describe('CourseDetailStore rxMethod', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        CourseDetailStore
      ]
    });
  });

  it('giá trị tĩnh: loading → success chỉ sau flush', () => {
    const store = TestBed.inject(CourseDetailStore);
    const http = TestBed.inject(HttpTestingController);

    expect(store.status()).toBe('idle');
    expect(store.course()).toBeNull();
    expect(store.isLoading()).toBeFalse();

    store.loadById('course-101');
    const firstRequestId = store.activeRequestId();

    expect(store.selectedCourseId()).toBe('course-101');
    expect(store.status()).toBe('loading');
    expect(store.isLoading()).toBeTrue();
    expect(firstRequestId).toMatch(/^detail-/);
    expect(store.course()).toBeNull();

    const req = http.expectOne('/api/courses/course-101');
    // Chưa flush: tuyệt đối chưa được khai báo success.
    expect(store.status()).toBe('loading');

    req.flush({
      id: 'course-101',
      title: 'Angular Signals',
      instructorId: 'teacher-7'
    });

    expect(store.status()).toBe('success');
    expect(store.error()).toBeNull();
    expect(store.course()?.title).toBe('Angular Signals');
    expect(store.titleForView()).toBe('Angular Signals');
    expect(store.activeRequestId()).toBe(firstRequestId);
    http.verify();
  });

  it('HTTP 503 thành error, retry cùng ID vẫn tạo request mới', () => {
    const store = TestBed.inject(CourseDetailStore);
    const http = TestBed.inject(HttpTestingController);

    store.loadById('course-101');
    const firstAttempt = store.activeRequestId();
    http.expectOne('/api/courses/course-101').flush(
      'Service unavailable',
      { status: 503, statusText: 'Service Unavailable' }
    );

    expect(store.status()).toBe('error');
    expect(store.isLoading()).toBeFalse();
    expect(store.canRetry()).toBeTrue();
    expect(store.course()).toBeNull();
    expect(store.error()).toContain('Không tải');

    // Không có distinctUntilChanged trên method:
    // chính ID course-101 vẫn là retry hợp lệ.
    store.loadById('course-101');
    expect(store.activeRequestId()).not.toBe(firstAttempt);
    expect(store.status()).toBe('loading');
    expect(store.error()).toBeNull();

    http.expectOne('/api/courses/course-101').flush({
      id: 'course-101',
      title: 'Kết quả sau retry',
      instructorId: 'teacher-7'
    });

    expect(store.status()).toBe('success');
    expect(store.course()?.title).toBe('Kết quả sau retry');
    http.verify();
  });

  it('HTTP 200 sai schema hoặc sai Course ID thành error', () => {
    const store = TestBed.inject(CourseDetailStore);
    const http = TestBed.inject(HttpTestingController);

    store.loadById('course-101');
    http.expectOne('/api/courses/course-101').flush({
      id: 'course-202',
      title: 'Sai khóa học',
      instructorId: 'teacher-8'
    });

    expect(store.status()).toBe('error');
    expect(store.course()).toBeNull();
    expect(store.error()).toContain('Không tải');

    // Decoder error không làm chết pipeline:
    store.loadById('course-202');
    http.expectOne('/api/courses/course-202').flush({
      id: 'course-202',
      title: 'Đúng khóa',
      instructorId: 'teacher-8'
    });
    expect(store.status()).toBe('success');
    http.verify();
  });

  it('A → B → A: chỉ request mới nhất được ghi vào state', () => {
    const store = TestBed.inject(CourseDetailStore);
    const http = TestBed.inject(HttpTestingController);

    store.loadById('A');
    const requestA1 = http.expectOne('/api/courses/A');
    const idA1 = store.activeRequestId();

    store.loadById('B');
    expect(requestA1.cancelled).toBeTrue();
    const requestB = http.expectOne('/api/courses/B');
    const idB = store.activeRequestId();

    store.loadById('A');
    expect(requestB.cancelled).toBeTrue();
    const requestA2 = http.expectOne('/api/courses/A');
    const idA2 = store.activeRequestId();

    expect(idA1).not.toBe(idB);
    expect(idB).not.toBe(idA2);
    expect(idA1).not.toBe(idA2);

    requestA2.flush({
      id: 'A',
      title: 'Phiên bản A hiện hành',
      instructorId: 'teacher-7'
    });
    expect(store.selectedCourseId()).toBe('A');
    expect(store.status()).toBe('success');
    expect(store.course()?.title).toBe(
      'Phiên bản A hiện hành'
    );

    http.verify({ ignoreCancelled: true });
  });

  it('Observable input: destroy binding không tự hủy GET đang chạy', () => {
    const store = TestBed.inject(CourseDetailStore);
    const http = TestBed.inject(HttpTestingController);
    const injector = TestBed.inject(Injector);
    const ids$ = new Subject<string>();

    const binding = store.loadById(ids$, { injector });
    ids$.next('A');
    const requestA = http.expectOne('/api/courses/A');

    binding.destroy(); // Dừng nhận ID từ Subject.
    expect(requestA.cancelled).toBeFalse();

    ids$.next('B');
    http.expectNone('/api/courses/B');

    requestA.flush({
      id: 'A', title: 'A vẫn có thể hoàn tất',
      instructorId: 'teacher-7'
    });
    expect(store.status()).toBe('success');
    expect(store.course()?.id).toBe('A');

    ids$.complete();
    http.verify();
  });
});
~~~

**Điều được chứng minh bởi test:**

- `loadById('A')` phát input trực tiếp; store vào loading trước HTTP response.
- HTTP 503 không phá reactive method; retry **cùng ID** vẫn chạy.
- Status 200 không đồng nghĩa payload đúng runtime schema.
- `switchMap` hủy **HTTP A1 và B ở client testing backend** khi A2 tới.
- Ngắt **Observable input binding** chỉ ngắt nguồn đó; inner đang chạy vẫn có thể hoàn tất nếu Store vẫn sống.

**Không được kết luận:** các assert `cancelled` ở testing backend chứng minh server ngừng xử lý. Chúng chỉ xác minh RxJS/HttpClient teardown phía client trong môi trường test.

### Vì sao test không dùng subscribe trên kết quả rxMethod?

`store.loadById(...)` không có contract `Observable<Course>`. Bộ test phải đọc state qua `store.status()`/`store.course()` và điều khiển các request bằng `HttpTestingController`, đúng với thiết kế **Signals nắm state, RxJS nắm công việc**.

## 21. Component test: store theo component destroy phải dọn GET

Store được cung cấp trong `providers: [CourseDetailStore]` của component. Khi destroy fixture, Angular destroy injector của component, nên pipeline của method thuộc store instance bị teardown.

~~~typescript
// course-detail-page.component.spec.ts
import {
  provideHttpClient
} from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  TestBed
} from '@angular/core/testing';
import {
  ActivatedRoute, convertToParamMap
} from '@angular/router';
import { BehaviorSubject } from 'rxjs';
import {
  CourseDetailPageComponent
} from './course-detail-page.component';
import { CourseDetailStore } from './course-detail.store';

it('Router đổi ID và destroy dọn HTTP theo lifecycle view', () => {
  const routeParams$ = new BehaviorSubject(
    convertToParamMap({ id: 'A' })
  );
  TestBed.configureTestingModule({
    imports: [CourseDetailPageComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      {
        provide: ActivatedRoute,
        useValue: { paramMap: routeParams$.asObservable() }
      }
    ]
  });

  const http = TestBed.inject(HttpTestingController);
  const fixture = TestBed.createComponent(
    CourseDetailPageComponent
  );
  fixture.detectChanges();
  const store = fixture.debugElement.injector.get(
    CourseDetailStore
  );

  const first = http.expectOne('/api/courses/A');
  expect(store.status()).toBe('loading');

  routeParams$.next(convertToParamMap({ id: 'B' }));
  expect(first.cancelled).toBeTrue();
  const second = http.expectOne('/api/courses/B');
  expect(store.selectedCourseId()).toBe('B');

  // Destroy component-scoped store khi B còn pending.
  fixture.destroy();
  expect(second.cancelled).toBeTrue();

  routeParams$.complete();
  http.verify({ ignoreCancelled: true });
});
~~~

Test này kiểm tra **hai trục hủy**: đổi ID khi instance còn sống → `switchMap`; destroy component → `rxMethod` source pipeline teardown bởi owner injector. Nếu dùng root provider thay vì component provider, **đừng sao chép kỳ vọng `fixture.destroy()` hủy request**; store root có thể tiếp tục hoạt động.

### Test retry cùng route

Trong một test khác, flush GET A với status 503, rồi gọi `fixture.componentInstance.retry()` và xác nhận `HttpTestingController.expectOne('/api/courses/A')` bắt được GET thứ hai. Điều đó kiểm tra UI click tạo một static input mới; nếu vô tình thêm `distinctUntilChanged` trong method, test sẽ phát hiện retry bị nuốt.

## 22. Test SearchStore: debounce và cancel phải đúng thời điểm

Vì `CourseSearchStore` dùng `timer(300)`, có thể dùng `fakeAsync`/`tick` để kiểm soát đồng hồ mà không chờ thời gian thực.

~~~typescript
// course-search.store.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  TestBed, fakeAsync, tick
} from '@angular/core/testing';
import { CourseSearchStore } from './course-search.store';

describe('CourseSearchStore timer + switchMap', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        CourseSearchStore
      ]
    });
  });

  it('chỉ GET query cuối cùng sau 300ms không đổi', fakeAsync(() => {
    const store = TestBed.inject(CourseSearchStore);
    const http = TestBed.inject(HttpTestingController);

    store.search('an');
    tick(100);
    store.search('ang');
    tick(100);
    store.search('angular');
    expect(store.status()).toBe('loading');

    tick(299);
    http.expectNone(req => req.url === '/api/courses');

    tick(1);
    const req = http.expectOne(request =>
      request.url === '/api/courses' &&
      request.params.get('q') === 'angular'
    );
    req.flush([{
      id: 'c101',
      title: 'Angular Signals',
      instructorId: 'i7'
    }]);

    expect(store.status()).toBe('success');
    expect(store.resultCount()).toBe(1);
    expect(store.results()[0].id).toBe('c101');
    http.verify();
  }));

  it('input mới hủy GET đã subscribe NGAY, không đợi 300ms', fakeAsync(() => {
    const store = TestBed.inject(CourseSearchStore);
    const http = TestBed.inject(HttpTestingController);

    store.search('angular');
    tick(300);
    const first = http.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('q') === 'angular'
    );

    store.search('rxjs');
    expect(first.cancelled).toBeTrue();
    expect(store.query()).toBe('rxjs');
    expect(store.status()).toBe('loading');

    // Một HTTP mới chưa được tạo ngay.
    http.expectNone(req =>
      req.url === '/api/courses' &&
      req.params.get('q') === 'rxjs'
    );

    tick(300);
    const second = http.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('q') === 'rxjs'
    );
    second.flush([{
      id: 'c202',
      title: 'RxJS trong Angular',
      instructorId: 'i7'
    }]);

    expect(store.results().map(course => course.id))
      .toEqual(['c202']);
    http.verify({ ignoreCancelled: true });
  }));

  it('query rỗng hủy GET cũ, không tạo GET mới', fakeAsync(() => {
    const store = TestBed.inject(CourseSearchStore);
    const http = TestBed.inject(HttpTestingController);

    store.search('angular');
    tick(300);
    const first = http.expectOne(req =>
      req.params.get('q') === 'angular'
    );

    store.search('   ');
    expect(first.cancelled).toBeTrue();
    expect(store.status()).toBe('idle');
    expect(store.results()).toEqual([]);

    tick(500);
    http.expectNone(req => req.url === '/api/courses');
    http.verify({ ignoreCancelled: true });
  }));
});
~~~

**Điểm chính:** `fakeAsync/tick` chỉ dùng điều khiển thời gian ảo của timer trong test. HTTP vẫn được điều khiển bằng `flush` của `HttpTestingController`; không cần HTTP server thật. Test thứ hai giúp phân biệt pipeline **timer nằm trong switchMap** với pipeline `debounceTime` nằm trước switchMap.

## 23. Test một mutation dùng exhaustMap

Mục tiêu: hai lần submit khi HTTP thứ nhất pending thì lần thứ hai **không được tự động khởi chạy**. Sau khi request A hoàn tất, một submit B mới có thể chạy.

~~~typescript
// course-save.store.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { CourseSaveStore } from './course-save.store';

it('exhaustMap bỏ submit chồng trong lúc đang lưu', () => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      CourseSaveStore
    ]
  });
  const store = TestBed.inject(CourseSaveStore);
  const http = TestBed.inject(HttpTestingController);

  store.save({ courseId: 'A', title: 'Tiêu đề 1' });
  const first = http.expectOne(req =>
    req.url === '/api/courses/A' && req.method === 'PUT'
  );
  expect(store.saving()).toBeTrue();

  store.save({ courseId: 'B', title: 'Tiêu đề 2' });
  http.expectNone(req =>
    req.url === '/api/courses/B' && req.method === 'PUT'
  );

  first.flush({ id: 'A', title: 'Tiêu đề 1' });
  expect(store.savedTitle()).toBe('Tiêu đề 1');
  expect(store.saving()).toBeFalse();

  // Submit mới sau khi inner trước đã complete.
  store.save({ courseId: 'B', title: 'Tiêu đề 2' });
  http.expectOne(req =>
    req.url === '/api/courses/B' && req.method === 'PUT'
  ).flush({ id: 'B', title: 'Tiêu đề 2' });

  expect(store.savedTitle()).toBe('Tiêu đề 2');
  http.verify();
});
~~~

Test xác nhận **cách `exhaustMap` điều phối input ở client**, không xác nhận backend xử lý idempotency hoặc tránh double-submit giữa nhiều tab/thiết bị.

## 24. Promise/SDK không abort được: vẫn phải kiểm tra thế hệ kết quả

`switchMap` chỉ điều phối Observable nằm **trong pipeline mà nó sở hữu**. Nếu thư viện SDK bên ngoài trả Promise không hỗ trợ abort và callback tự cập nhật state, hủy một HTTP khác bằng `switchMap` không bảo vệ được writer Promise ấy.

### Cơ chế generation guard minh họa

~~~typescript
// sdk-course.store.ts — store độc lập khi SDK chỉ trả Promise
import {
  DestroyRef, InjectionToken, inject
} from '@angular/core';
import {
  patchState, signalStore, withMethods, withState
} from '@ngrx/signals';
import { Course } from './course-detail.models';

// Contract được cung cấp bởi adapter của dự án.
interface CourseSdk {
  lookup(id: string): Promise<Course>;
}

// Ví dụ dùng một token DI do adapter khai báo và cung cấp.
export const COURSE_SDK = new InjectionToken<CourseSdk>('COURSE_SDK');

export const SdkCourseStore = signalStore(
  withState({
    selectedId: null as string | null,
    status: 'idle' as 'idle' | 'loading' | 'success' | 'error',
    course: null as Course | null,
    error: null as string | null
  }),
  withMethods((
    store,
    sdk = inject(COURSE_SDK),
    destroyRef = inject(DestroyRef)
  ) => {
    let generation = 0;
    let alive = true;

    destroyRef.onDestroy(() => {
      alive = false;
      generation++;
    });

    return {
      async load(id: string): Promise<void> {
        const mine = ++generation;
        patchState(store, {
          selectedId: id,
          status: 'loading',
          course: null,
          error: null
        });

        try {
          const course = await sdk.lookup(id);
          if (!alive || mine !== generation ||
              store.selectedId() !== id) return;

          if (course.id !== id) {
            throw new Error('SDK trả sai ID Course');
          }

          patchState(store, {
            status: 'success',
            course,
            error: null
          });
        } catch {
          if (!alive || mine !== generation ||
              store.selectedId() !== id) return;

          patchState(store, {
            status: 'error',
            course: null,
            error: 'Không đọc được dữ liệu từ SDK.'
          });
        }
      },
      invalidatePending(): void {
        generation++;
      }
    };
  })
);
~~~

Ở store này:

- `generation` là số thứ tự **trong store instance**, tăng khi có input mới.
- Promise A cũ có thể tiếp tục hoàn thành, nhưng chỉ Promise có `mine===generation` mới được patch.
- `invalidatePending()` ngăn callback trước đó patch state, **không dừng chính Promise**.
- `DestroyRef.onDestroy` đánh dấu `alive=false` và tăng thế hệ khi owner bị hủy; callback Promise đến sau sẽ **không patch** vào store đã destroy. Cách này vẫn **không dừng Promise/SDK**.

**Không lắp song song `SdkCourseStore.load` và `CourseDetailStore.loadById` cùng sửa một state không có arbitration chung.** Mỗi writer có generation/request ID riêng không thể biết bản ghi của writer khác mới hơn. Nếu nhiều nguồn cùng cập nhật một entity, cần một owner commit chung, hoặc revision/version authoritative từ backend.

## 25. Các anti-pattern khi trộn SignalStore và RxJS

| Anti-pattern | Hệ quả | Hướng sửa |
| --- | --- | --- |
| Mỗi click `http.get(...).subscribe` trong component | Quên cleanup, response stale | Dùng `rxMethod` hoặc cơ chế observable owner rõ |
| Viết `await store.loadById(id)` | Nhầm method với Promise trả Course | Đọc `store.status()/course()` |
| Gọi `store.loadById(signal())` rồi chờ tự theo dõi | Chỉ truyền snapshot tĩnh | Truyền `signal` (không có `()`) khi muốn theo dõi |
| Mỗi lần click lại gọi `store.loadById(signal)` | Tạo nhiều watchers cho một nguồn | Nối Signal/Observable một lần theo lifecycle |
| Gọi reactive method ngoài injection context, không injector | Cảnh báo lifecycle ở NgRx mới | Gọi trong owner context hoặc truyền `{ injector }` |
| Nghĩ `binding.destroy()` chắc chắn dừng HTTP inner | Hủy input nhưng HTTP vẫn có thể chạy | Scope store hoặc cancellation theo request/owner |
| Root store dùng chung một `switchMap` cho nhiều panel | Panel B hủy công việc của panel A | Store theo component hoặc stream theo owner |
| `distinctUntilChanged` trên method xử lý retry | Retry cùng ID bị lọc mất | Chỉ dedupe route/valueChanges ở nguồn phù hợp |
| `debounceTime` trước `switchMap` rồi kỳ vọng hủy ngay | GET cũ có cửa sổ 300 ms còn chạy | Dùng outer `switchMap` chứa timer khi cần |
| `catchError` ngoài pipeline source | Lỗi một request kết thúc cả method | `tapResponse`/`catchError` trong từng inner |
| Trong `finalize` luôn patch success | Cancel bị hiểu sai là thành công | Kiểm tra terminal outcome + request guard |
| HTTP 200 là tự động valid Course | JSON sai vẫn lọt vào UI | Runtime decoder trong API service |
| `http.get<Course>` thay cho validate schema | TypeScript không kiểm tra runtime | GET `unknown` rồi parse |
| Một writable `isLoading` riêng cùng `status` | Cờ có thể mâu thuẫn | `computed` từ status |
| Dùng `effect` để sao chép `course` sang local writable | Hai nguồn state cạnh tranh | Template đọc SignalStore trực tiếp |
| Dùng `switchMap` cho mọi PUT/POST | Có thể bỏ mất kết quả command đã commit | Chọn operator và idempotency theo domain |
| Giữ stale course A khi hiển thị B mà không gắn nhãn | Người dùng tưởng A là B | Reset hoặc cache lookup theo B + freshness |
| Hủy GET trên client và tuyên bố backend rollback | Sai phạm vi bằng chứng | Dùng server logs/tracing nếu cần |
| Tạo store root chỉ vì tiện inject | Tài nguyên tồn tại lâu, owner không rõ | Chọn provider scope có chủ đích |
| Store local và global cùng sửa cùng một entity không arbitration | Cập nhật chéo, stale winner | Chỉ một nguồn canonical hoặc version-aware writer |
| Gắn Observable vào method nhưng vẫn subscribe thủ công cùng nguồn | Hai request cho một input | Một bridge sở hữu nguồn |

## 26. Checklist khi chọn và triển khai rxMethod

Trước khi đưa một SignalStore method vào production:

1. **Mục đích:** thật sự cần RxJS operators hay chỉ là `patchState` đồng bộ?
2. **Nguồn:** method nhận giá trị tĩnh, Signal, computation hay Observable? Mỗi loại có semantics khác nhau chưa?
3. **Provider scope:** store root, route hay component? Ai destroy nó?
4. **Reactive caller:** Signal/Observable được gắn injector nào? Có được gọi ngoài injection context không?
5. **Subscription ownership:** nếu hủy input binding, HTTP đang chạy sẽ ra sao?
6. **Concurrency:** GET latest-only dùng `switchMap` hay cần parallel `mergeMap`/sequential `concatMap`?
7. **Retry:** có thể gọi cùng input lần nữa không? `distinctUntilChanged` có vô tình chặn retry?
8. **Debounce:** request cũ cần hủy ngay khi gõ hay chỉ sau debounce?
9. **Error boundary:** `tapResponse` hoặc `catchError` có nằm trong inner để method sống qua lỗi?
10. **Schema:** HTTP body có được validate runtime trước khi patch state?
11. **State:** status/error/data có phân biệt idle, loading, success, error và stale?
12. **Stale guard:** nhiều writer có cần request ID, generation hoặc server revision?
13. **Mutations:** side effect backend có được đối soát khi mất kết nối, có idempotency không?
14. **Cleanup:** component destroy có thực sự dọn inner HTTP trong scope mong đợi?
15. **Tests:** có test success, 503 retry, HTTP 200 sai schema, A → B → A, destroy, debounce và operator mutation chưa?
16. **Security:** errors và logs có tránh body, token hoặc dữ liệu nhạy cảm?
17. **Đồng nhất API:** `@ngrx/signals`, `@ngrx/operators` và Angular packages tương thích về phiên bản?
18. **Nguồn sự thật:** có vô tình nhân đôi writable state giữa Resource, SignalStore, component và Global Store không?

## 27. Bài tập tổng hợp: màn hình tìm kiếm và chi tiết khóa học

### Đề bài

Bạn phát triển một ứng dụng Angular có hai màn hình:

~~~text
/courses?q=<keyword>
/courses/:id
~~~

API ví dụ:

~~~text
GET /api/courses?q=...
GET /api/courses/:id
PUT /api/courses/:id
~~~

Dữ liệu khóa học hợp lệ:

~~~json
{
  "id": "course-101",
  "title": "Angular Signals",
  "instructorId": "teacher-7"
}
~~~

Yêu cầu nghiệp vụ:

- Form tìm kiếm đợi 300 ms trước khi bắt đầu GET.
- Khi gõ query mới, GET query cũ phải **bị unsubscribe ngay**, không đợi hết 300 ms.
- Người dùng có thể bấm **Tìm lại** với cùng query.
- Trang chi tiết route A → B → A không được dùng kết quả A1 cũ thay cho A2 mới.
- HTTP 503 phải hiển thị lỗi và cho phép retry cùng ID.
- HTTP 200 với ID sai không được coi là success.
- Đóng trang chi tiết phải dọn request của riêng trang đó.
- PUT thay tiêu đề không được tùy tiện tuyên bố backend rollback khi browser hủy subscription.

### Phần A — Lựa chọn công cụ

Phân loại:

1. Thay đổi `includeArchived` trong local UI.
2. Tính `courseCount` từ mảng Course trong state.
3. GET tìm kiếm với debounce và cancellation.
4. Một GET chi tiết có status/value/error do Angular Resource quản lý.
5. PUT sửa tiêu đề với quy tắc chống double-submit.
6. Render một Observable đã có từ một service khác.

Với mỗi mục, giải thích khi nào `withMethods`/`withComputed`/`rxMethod`/`httpResource`/`AsyncPipe` phù hợp và vì sao không có lựa chọn duy nhất cho mọi công việc.

### Phần B — Thiết kế SignalStore

1. Định nghĩa `status` theo union `idle/loading/success/error`, `course`, `error`, `selectedCourseId` và `activeRequestId`.
2. Tạo `withComputed` cho `isLoading`, `canRetry` và title của course.
3. Viết `loadById: rxMethod<string>` với `switchMap` và `tapResponse({next,error})`.
4. Đặt `patchState` loading **trước khi subscribe GET**, không khai báo success trước HTTP.
5. Kiểm tra `courseId/requestId` tại điểm commit.
6. Gắn route Observable vào method một lần với injector của component.
7. Giải thích vì sao bấm retry phải truyền giá trị tĩnh cùng ID và không dùng `distinctUntilChanged` trên toàn method.

### Phần C — Vẽ timeline

Với các event:

~~~text
t0    loadById('A') → requestId=R1
t10   loadById('B') → requestId=R2
t20   loadById('A') → requestId=R3
t25   callback SDK cũ của R1 trả về A phiên cũ
t40   HTTP R3 trả về A phiên mới
~~~

Hãy chỉ rõ:

- Khi t10, GET R1 trong `switchMap` bị unsubscribe thế nào?
- Khi t20, GET R2 bị unsubscribe thế nào?
- Một callback SDK ngoài pipeline có được `switchMap` bảo vệ không?
- Guard nào bảo đảm R1 cũ không ghi đè dữ liệu R3?
- Sau t40, `selectedCourseId`, `activeRequestId`, `status` và `course.title` cần là gì?

### Phần D — Test

Viết ít nhất:

1. Test loading trước khi `HttpTestingController.flush`.
2. Test HTTP 503 rồi retry cùng ID hoạt động.
3. Test 200 sai Course ID dẫn đến error và lần load sau vẫn chạy.
4. Test A → B → A; assert R1/R2 `cancelled` phía client và chỉ R3 cập nhật state.
5. Test component destroy khi GET pending; assert request `cancelled` khi store component-scoped.
6. Test `timer(300)` bằng `fakeAsync/tick`: input mới hủy GET cũ ngay và chỉ GET query cuối được gửi.
7. Test `exhaustMap`: submit B trong lúc PUT A đang chạy không sinh PUT B.

### Phần E — Phân tích anti-pattern

Phát hiện lỗi trong đoạn:

~~~typescript
// PHẢN VÍ DỤ:
const load = rxMethod<string>(
  pipe(
    debounceTime(300),
    distinctUntilChanged(),
    switchMap(id => api.getById(id)),
    catchError(() => EMPTY)
  )
);
~~~

Gợi ý:

- Nếu `id` đổi trong khi request cũ đang chạy, GET cũ được hủy **ngay hay sau 300 ms**?
- Nếu user retry cùng ID, `distinctUntilChanged` có thể làm gì?
- Khi HTTP lỗi, `catchError` ở đâu và ảnh hưởng lifecycle source thế nào?
- Có state loading/success/error rõ ràng và schema validation chưa?
- Ai sở hữu method, và HTTP inner được hủy khi đóng view không?

## 28. Đáp án tự đối chiếu

| Tình huống | Kết quả đúng |
| --- | --- |
| Sửa local boolean `includeArchived` | Method đồng bộ `patchState` |
| Tính `isLoading` từ status | `computed`, không writable trùng |
| GET search muốn cancel tức thì nhưng debounce 300 ms | Outer `switchMap` chứa `timer(300)` và GET |
| Route A → B → A | GET A1, B bị unsubscribe; A2 mới được chấp nhận |
| HTTP 503 | Status error; method vẫn nghe retry |
| HTTP 200 sai ID | Decoder báo lỗi; không patch success |
| Retry cùng ID | Gọi giá trị tĩnh; tránh dedupe ở method |
| Hủy Observable input binding | Không đồng nghĩa HTTP inner đã hủy |
| Destroy component-scoped store | Teardown method pipeline/inner thuộc instance |
| PUT A đang chạy khi B tới với `exhaustMap` | B bị bỏ; không tạo request B |
| Mất kết nối sau PUT | Không đủ bằng chứng kết luận server chưa commit |

### Trả lời phản ví dụ

Trong snippet `debounceTime → distinctUntilChanged → switchMap → catchError`:

1. `debounceTime` khiến `switchMap` **chưa thấy input mới ngay**; GET cũ có thể còn chạy trong cửa sổ 300 ms.
2. `distinctUntilChanged` có thể lọc retry cùng ID.
3. `catchError` ở ngoài cùng có thể khiến reactive method source complete sau lỗi đầu tiên.
4. Chưa có mô hình state, error handling và runtime decoding rõ.
5. Chưa xác định owner Store, input injector và cleanup khi đóng view.

Hướng sửa: đặt `switchMap` ở outer để quản lý cả timer/HTTP khi cần cancel ngay; dùng `tapResponse`/`catchError` trong inner; tách route dedupe khỏi retry, có state rõ và chọn provider lifecycle phù hợp.

## 29. Tài liệu chính thức để đối chiếu API theo phiên bản

- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store): `withState`, `withComputed`, `withMethods`, `withHooks` và ví dụ `rxMethod`.
- [NgRx — RxJS Integration](https://ngrx.io/guide/signals/rxjs-integration): reactive methods, static/Signal/Observable input và injector lifecycle.
- [NgRx — API reference](https://ngrx.io/api): danh sách API công khai theo version.
- [NgRx — rxMethod source](https://github.com/ngrx/platform/blob/main/modules/signals/rxjs-interop/src/rx-method.ts): tham khảo ngữ nghĩa input binding, `destroy` và vòng đời, cần đối chiếu đúng release đang dùng.
- [NgRx — tapResponse](https://ngrx.io/guide/operators/operators): object-style `next/error/finalize` khi dùng với HTTP.
- [Angular — Signals](https://angular.dev/guide/signals): `signal` và `computed`.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal`, `toObservable` và `takeUntilDestroyed`.
- [Angular — httpResource](https://angular.dev/api/common/http/httpResource): Reactive GET và Resource API.
- [Angular — rxResource](https://angular.dev/api/core/rxjs-interop/rxResource): Observable-based Resource loader.
- [Angular — HTTP testing](https://angular.dev/guide/http/testing): `provideHttpClientTesting` và `HttpTestingController`.
- [RxJS — Operators](https://rxjs.dev/guide/operators): `switchMap`, `concatMap`, `exhaustMap`, `mergeMap`, `debounceTime` và `catchError`.

## Tổng kết

**Kết hợp pipeline RxJS qua rxMethod hoặc cơ chế được hỗ trợ** nghĩa là đặt đúng trách nhiệm ở đúng tầng: **SignalStore giữ canonical state và derived Signals**, còn **RxJS điều phối công việc bất đồng bộ, concurrency, debounce và cancellation**. `rxMethod` nhận giá trị tĩnh, Signal hoặc Observable, nhưng **không trả response HTTP để await**; giao diện đọc `status()/course()/error()` qua Signals. Dùng `switchMap` và `tapResponse` đúng vị trí giúp GET mới nhất thay request cũ và một lỗi HTTP không giết method. Chọn injector/provider theo vòng đời, phân biệt hủy nguồn input với hủy inner HTTP, kiểm tra request ID khi có writer khác và không coi unsubscribe của PUT là rollback server. Khi bài toán chỉ cần cập nhật đồng bộ hoặc reactive GET đơn giản, `withMethods`/`computed`, `httpResource`, `rxResource` hoặc `AsyncPipe` có thể phù hợp hơn. **Bằng chứng cuối cùng luôn đến từ state transition và kiểm thử thực tế**, không chỉ từ việc đã dùng một operator RxJS quen thuộc.
