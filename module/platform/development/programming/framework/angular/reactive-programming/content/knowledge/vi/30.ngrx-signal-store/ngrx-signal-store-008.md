# Tổ chức custom feature để tái sử dụng hành vi của store

## Mục tiêu học tập

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, Angular tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Khi một dự án có nhiều màn hình quản lý danh sách, chi tiết, bộ lọc, thao tác lưu và trạng thái tải, các SignalStore thường lặp lại những nhóm hành vi gần giống nhau.

Bài thuộc chương **NgRx SignalStore** và tập trung chính xác vào đề mục **“Tổ chức custom feature để tái sử dụng hành vi của store”**. Chúng ta thiết kế **custom SignalStore feature** từ các building blocks của `@ngrx/signals`, sau đó ghép chúng vào những store có mục đích khác nhau mà không sao chép logic.

Sau khi học, bạn có thể:

1. Phân biệt `signalStore`, **built-in feature** như `withState`/`withComputed`/`withMethods`, và **custom feature** viết bằng `signalStoreFeature`.
2. Nhận diện hành vi lặp lại thực sự nên đóng thành feature; tránh biến mọi hàm tiện ích thành feature.
3. Viết custom feature **`withRequestStatus()`** gồm state, computed signals, methods và guard request lỗi thời.
4. Ghép nhiều feature vào một store và hiểu **thứ tự khai báo là thứ tự khả dụng của member**.
5. Dùng **`type<{ state: ... }>()`** để khai báo đầu vào mà feature yêu cầu từ những feature đứng trước.
6. Dùng **`withFeature`** khi custom feature cần nhận một Signal/method đã có từ store lúc ghép.
7. Quản lý **tên member**, tránh collision khi dùng lại feature hai lần trong cùng store; định nghĩa chính sách namespace khi cần.
8. Kết hợp `rxMethod`, `switchMap` và `tapResponse` để tải dữ liệu, tránh một lỗi HTTP làm chết luồng phản ứng.
9. Xác định đúng **injection context**, scope component/route/root, vòng đời `withHooks` và cleanup.
10. Viết test chứng minh feature dùng được ở hai store độc lập, phân biệt số lần HTTP, data race, lỗi/retry, trạng thái và teardown.

> **Tư tưởng chính:** Custom feature là **khối hành vi có hợp đồng đầu vào/đầu ra rõ ràng**. Nó làm cho store của từng domain dễ đọc hơn, nhưng không tự động biến một SignalStore thành NgRx Global Store, server cache hay workflow engine.

## 1. Vấn đề: các SignalStore đang lặp cùng một hành vi

Giả sử một ứng dụng có ba store:

- `CoursesSearchStore` tìm khóa học theo từ khóa.
- `LearnersStore` tải danh sách học viên.
- `InvoicesStore` tải hóa đơn.

Nếu viết riêng từng store, ta dễ lặp:

```ts
type RequestState = {
  loading: boolean;
  error: string | null;
};

const initialRequestState: RequestState = {
  loading: false,
  error: null
};

// Trong CoursesSearchStore: loading/error + begin/succeed/fail
// Trong LearnersStore:     loading/error + begin/succeed/fail
// Trong InvoicesStore:     loading/error + begin/succeed/fail
```

Sự lặp này không chỉ làm tăng số dòng code. Nó khiến **mỗi nơi xử lý lỗi, retry, hoặc response cũ hơi khác nhau**, gây khó kiểm thử và khó duy trì một chính sách thống nhất.

Giải pháp là tách phần chung:

```text
                   withRequestStatus()
                 /          |          \
                /           |           \
CoursesSearchStore    LearnersStore    InvoicesStore
       |                    |                 |
  Course data         Learner data       Invoice data
       |                    |                 |
  loadCourses()       loadLearners()     loadInvoices()
```

Mỗi store có **dữ liệu nghiệp vụ riêng**, còn feature mang **hợp đồng trạng thái request** giống nhau. Không cần copy reducer/loading methods ba lần.

### 1.1. Custom feature không phải một store instance

```ts
const CoursesSearchStore = signalStore(
  withState({ courses: [] as Course[] })
);
```

`signalStore(...)` tạo một **injectable store type/token** để Angular cung cấp và inject. Ngược lại:

```ts
const withExample = () => signalStoreFeature(
  withState({ count: 0 })
);
```

`withExample()` tạo một **feature description/composition**, **chưa phải một instance store được inject**. Nó chỉ thực sự trở thành các member của store khi dùng trong `signalStore(...)`.

### 1.2. Tên dễ nhầm

| Khái niệm | API/vai trò | Có phải cùng một thứ? |
| --- | --- | --- |
| Angular `signal` | State reactive nhỏ, nằm trong service/component | Không tự là SignalStore |
| NgRx `signalStore` | Tạo injectable store với state/methods/computed | Chủ thể ghép các features |
| `withState`, `withComputed`, `withMethods` | Building blocks do NgRx cung cấp | Các built-in features |
| `signalStoreFeature` | Ghép building blocks thành feature có thể tái sử dụng | **Trọng tâm bài** |
| `withFeature` | Kết nối dữ liệu đã có của store với một feature factory | Bổ trợ thành phần composite |
| NgRx `@ngrx/store` | Global action/reducer/selector Store | Không tự là SignalStore |
| `@ngrx/signals/entities` | Quản lý entities trong SignalStore | Tính năng tùy chọn, không thay custom feature |
| `rxMethod` | Tạo method phản ứng với giá trị, Observable hoặc Signal | Dùng trong `withMethods` khi cần RxJS |

Trong bài, **custom feature** không có nghĩa là “một tính năng Angular lazy route”, cũng không có nghĩa là `provideState` của NgRx Global Store.

## 2. Mô hình ghép feature và hợp đồng member

SignalStore được xây bằng **một chuỗi feature**.

```mermaid
flowchart LR
  A["withState"] --> B["withRequestStatus (custom)"]
  B --> C["withComputed"]
  C --> D["withMethods"]
  D --> E["signalStore: CoursesSearchStore"]
  E --> F["Angular DI: inject"]
  F --> G["Component template"]
```

Mỗi feature có thể **đóng góp**:

- State slices đọc được qua Signals.
- Computed properties dẫn xuất từ những Signals trước đó.
- Methods tác động vào state qua `patchState`.
- Props/dependencies hỗ trợ feature khác qua `withProps`.
- Lifecycle hooks qua `withHooks`.

Một feature có thể còn **yêu cầu** store đã có một số state, computed hoặc method. Đó là **hợp đồng đầu vào**.

### 2.1. Output là những tên member có thể truy cập

```ts
const CounterStore = signalStore(
  withState({ count: 0 }),

  withComputed(({ count }) => ({
    doubled: computed(() => count() * 2)
  })),

  withMethods(store => ({
    increment(): void {
      patchState(store, {
        count: store.count() + 1
      });
    }
  }))
);
```

Sau khi inject, store có những member:

```text
count: Signal<number>
doubled: Signal<number>
increment(): void
```

**Không** dùng `store.count.set(3)` nếu state mặc định được bảo vệ. State thuộc store nên được thay qua method hợp lệ, dùng `patchState` **bên trong** store/feature.

### 2.2. Thứ tự quyết định member nào dùng được

```ts
signalStore(
  withState({ count: 0 }),

  withComputed(({ count }) => ({
    doubled: computed(() => count() * 2)
  })),

  withMethods(({ count, doubled }) => ({
    // Ở đây đã có count và doubled.
    describe(): string {
      return 'count=' + count() + ', doubled=' + doubled();
    }
  }))
);
```

Ví dụ thứ hai dùng destructuring để minh họa **thứ tự**, nhưng khi cần cập nhật state hãy giữ **toàn bộ `store` parameter** và truyền nó vào `patchState`, không tạo bản clone `{...store}` không cần thiết.

Một feature nằm **trước** `withState({ count: 0 })` không thể mặc định đọc `count` mà feature phía sau chưa cung cấp. Tương tự, một custom feature cần `items` phải đứng sau feature tạo ra `items`.

### 2.3. Custom feature có nên chứa data nghiệp vụ?

Có hai nhóm thường hữu ích:

| Nhóm | Nên đưa vào custom feature? | Ví dụ |
| --- | --- | --- |
| Hành vi chung, hợp đồng ổn định | Thường có | Request status, selection theo ID, paging controls |
| Hành vi phụ thuộc interface rõ | Có, với input contract | Lọc từ `items` của store |
| HTTP endpoint cụ thể | Tùy; thường để ở feature/domain store | `/api/courses` |
| Toàn bộ workflow thanh toán | Hiếm khi là generic | Idempotency, fraud, ledger |
| Tạo một nút bấm riêng cho view | Không | Local `signal` trong component |
| Một helper thuần ngắn | Có thể chỉ cần function | `normalizeQuery`, `keyOf` |

**Đừng đóng gói quá sớm.** Khi chỉ có một store, code trực tiếp có thể rõ hơn. Trích xuất feature khi có một hợp đồng dùng lại được ở **ít nhất hai tình huống** hoặc khi ranh giới nghiệp vụ rõ ràng.

## 3. Custom feature tối giản với `signalStoreFeature`

Bắt đầu bằng một feature có state và method đơn giản:

```ts
// with-counter.ts

import {
  patchState,
  signalStoreFeature,
  withMethods,
  withState
} from '@ngrx/signals';

export function withCounter() {
  return signalStoreFeature(
    withState({ count: 0 }),

    withMethods(store => ({
      increment(): void {
        patchState(store, {
          count: store.count() + 1
        });
      },

      resetCount(): void {
        patchState(store, { count: 0 });
      }
    }))
  );
}
```

Dùng lại ở hai store **khác nhau**:

```ts
import {
  signalStore,
  withState
} from '@ngrx/signals';

const CounterAStore = signalStore(
  withCounter()
);

const CounterBStore = signalStore(
  withState({ label: 'B' }),
  withCounter()
);
```

Nếu `CounterAStore` và `CounterBStore` được inject từ hai provider/token khác nhau, mỗi instance quản lý `count` riêng; `withCounter` **không** tạo một biến global count dùng chung.

### 3.1. Vì sao không gọi `signalStore` trong `withCounter`?

Sai ý định:

```ts
function withCounterWrong() {
  // Trả một store type mới, KHÔNG phải một custom feature.
  return signalStore(
    withState({ count: 0 })
  );
}
```

Không thể coi kết quả `signalStore(...)` là một built-in feature để ghép trực tiếp vào một `signalStore(...)` khác. Để tái sử dụng logic **bên trong** store, dùng `signalStoreFeature(...)`.

### 3.2. Feature factory nên tạo state theo instance khi có object mutable

```ts
// Gợi ý khi cần tạo object/array ban đầu cho từng instance:
function withItems() {
  return signalStoreFeature(
    withState(() => ({
      items: [] as readonly string[]
    }))
  );
}
```

`withState(() => ...)` tạo initial state bằng factory chạy trong injection context. Với object/array state, factory giúp thể hiện rõ **mỗi store instance có giá trị khởi tạo riêng** và cho phép inject config khi cần.

Không dùng module-level mutable object làm một cache viết chung ngầm giữa các store.

## 4. Thiết kế feature có trách nhiệm rõ: `withRequestStatus`

Chúng ta muốn một feature cung cấp:

- `requestStatus`: metadata của **lượt request hiện hành**.
- `isLoading`, `hasRequestError`, `requestError`: các computed Signals cho UI.
- `startRequest(id)`, `succeedRequest(id)`, `failRequest(id,message)`, `resetRequest()`: những chuyển trạng thái thuần theo ID.

Feature này **không** tự gọi HTTP, không sở hữu `Course[]`, không biết URL và không điều hướng.

### 4.1. State biểu diễn một request flow

```ts
// request-status.model.ts

export type RequestPhase =
  | 'idle'
  | 'loading'
  | 'success'
  | 'error';

export interface RequestStatus {
  readonly phase: RequestPhase;
  readonly requestId: string | null;
  readonly error: string | null;
}

export const initialRequestStatus: RequestStatus = {
  phase: 'idle',
  requestId: null,
  error: null
};
```

**Bất biến:**

1. `phase='loading'` thì `requestId` của lượt đang chờ phải khác null.
2. Success/failure chỉ hợp lệ nếu ID nhận được **đúng bằng** requestId đang loading.
3. Kết quả của request cũ bị bỏ bằng no-op.
4. `resetRequest` đưa state về idle và loại quyền ghi của request cũ.
5. `error` chỉ có nội dung khi `phase='error'`; request mới clear lỗi cũ.
6. State chỉ chứa metadata serializable, **không giữ Error object, Observable, Subscription hoặc HttpClient**.

### 4.2. Mã custom feature hoàn chỉnh

```ts
// with-request-status.ts

import { computed } from '@angular/core';

import {
  patchState,
  signalStoreFeature,
  withComputed,
  withMethods,
  withState
} from '@ngrx/signals';

import {
  initialRequestStatus,
  RequestStatus
} from './request-status.model';

export function withRequestStatus() {
  return signalStoreFeature(
    withState<{ requestStatus: RequestStatus }>(() => ({
      requestStatus: { ...initialRequestStatus }
    })),

    withComputed(({ requestStatus }) => ({
      isLoading: computed(() =>
        requestStatus().phase === 'loading'
      ),

      hasRequestError: computed(() =>
        requestStatus().phase === 'error'
      ),

      requestError: computed(() =>
        requestStatus().phase === 'error'
          ? requestStatus().error
          : null
      )
    })),

    withMethods(store => ({
      startRequest(requestId: string): void {
        if (!requestId.trim()) return;

        patchState(store, {
          requestStatus: {
            phase: 'loading',
            requestId,
            error: null
          }
        });
      },

      succeedRequest(requestId: string): void {
        const current = store.requestStatus();

        if (
          current.phase !== 'loading' ||
          current.requestId !== requestId
        ) return;

        patchState(store, {
          requestStatus: {
            phase: 'success',
            requestId: null,
            error: null
          }
        });
      },

      failRequest(requestId: string, message: string): void {
        const current = store.requestStatus();

        if (
          current.phase !== 'loading' ||
          current.requestId !== requestId
        ) return;

        patchState(store, {
          requestStatus: {
            phase: 'error',
            requestId: null,
            error: message
          }
        });
      },

      resetRequest(): void {
        const current = store.requestStatus();

        if (current.phase === 'idle' &&
            current.requestId === null &&
            current.error === null) return;

        patchState(store, {
          requestStatus: { ...initialRequestStatus }
        });
      }
    }))
  );
}
```

### 4.3. Tại sao dùng `withComputed`, không lưu ba boolean writable?

`isLoading`, `hasRequestError` và `requestError` đều **dẫn xuất** từ `requestStatus`. Nếu lưu riêng nhiều cờ writable, mỗi method phải cập nhật tất cả và có thể tạo trạng thái mâu thuẫn:

```text
phase='success', isLoading=true, error='HTTP 503'   ← không hợp lý
```

Một nguồn sự thật `requestStatus` giúp các computed Signals luôn đồng bộ với trạng thái gốc.

### 4.4. Guard ID ở đâu?

Guard được đặt **trong feature method**, không yêu cầu mọi domain store tự kiểm tra:

```ts
const current = store.requestStatus();

if (
  current.phase !== 'loading' ||
  current.requestId !== requestId
) return;
```

Tất cả store dùng feature này đều áp dụng cùng chính sách: **response cũ không được ghi đè trạng thái request mới**.

### 4.5. Giới hạn của feature này

Feature chỉ quản lý **một flow request tại một thời điểm trên mỗi store instance**. Nó chưa hỗ trợ:

- Hai operation `load` và `save` chạy song song với status riêng.
- Một danh sách phân trang có mỗi page một loading/error độc lập.
- Retry/backoff/idempotency tự động.
- HTTP cancellation hoặc timeout.
- Cache theo query key, TTL, stale-while-revalidate.
- Scope nhiều user/tenant hoặc SSR data transfer.

Đó là ranh giới có chủ ý. Nếu cần nhiều flow, đừng gọi `withRequestStatus()` hai lần trong cùng store vì **tên member sẽ collision**; xem mục về naming/namespace.

## 5. Ghép feature vào một SignalStore theo domain

Ta xây `CoursesSearchStore`, sử dụng `withRequestStatus()` nhưng vẫn tự sở hữu dữ liệu khóa học và HTTP search.

### 5.1. Model và service API

```ts
// courses.models.ts

export interface Course {
  readonly id: string;
  readonly title: string;
  readonly level: 'basic' | 'advanced';
}

export interface CoursesSearchState {
  readonly query: string;
  readonly courses: readonly Course[];
}
```

```ts
// courses.api.ts

import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

import { Course } from './courses.models';

@Injectable({ providedIn: 'root' })
export class CoursesApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly Course[]> {
    return this.http.get<readonly Course[]>(
      '/api/courses',
      { params: { q: query } }
    );
  }
}
```

`GET /api/courses?q=...` là endpoint **giả định** để học; code không giả định backend thật đã có. Kiểu `Course[]` là hợp đồng TypeScript, **không thay bước validate JSON runtime** khi dữ liệu bên ngoài không đáng tin cậy.

### 5.2. Store sử dụng feature tái sử dụng

```ts
// courses-search.store.ts

import { computed, inject } from '@angular/core';
import {
  patchState,
  signalStore,
  withComputed,
  withMethods,
  withState
} from '@ngrx/signals';
import { rxMethod } from '@ngrx/signals/rxjs-interop';
import { tapResponse } from '@ngrx/operators';
import { pipe, switchMap } from 'rxjs';

import {
  CoursesSearchState
} from './courses.models';
import { CoursesApi } from './courses.api';
import { withRequestStatus } from './with-request-status';

export const CoursesSearchStore = signalStore(
  withState<CoursesSearchState>(() => ({
    query: '',
    courses: []
  })),

  withRequestStatus(),

  withComputed(({ courses }) => ({
    courseCount: computed(() => courses().length)
  })),

  withMethods((store, api = inject(CoursesApi)) => {
    // Được tạo trong factory cho từng instance Store.
    let sequence = 0;

    return {
      search: rxMethod<string>(
        pipe(
          // Chính sách: một GET search mới thay GET cũ.
          switchMap(rawQuery => {
            const query = rawQuery.trim();
            const requestId = 'courses-' + ++sequence;

            patchState(store, { query });
            store.startRequest(requestId);

            return api.search(query).pipe(
              tapResponse({
                next: courses => {
                  // Guard cho trường hợp có nguồn kết quả ngoài ý muốn.
                  const current = store.requestStatus();

                  if (
                    current.phase !== 'loading' ||
                    current.requestId !== requestId
                  ) return;

                  patchState(store, { courses });
                  store.succeedRequest(requestId);
                },

                error: () => {
                  store.failRequest(
                    requestId,
                    'Không thể tải danh sách khóa học.'
                  );
                }
              })
            );
          })
        )
      ),

      clearResults(): void {
        // Reset làm vô hiệu hóa ID request hiện hành.
        store.resetRequest();
        patchState(store, {
          query: '',
          courses: []
        });
      }
    };
  })
);
```

Đây là ví dụ xuyên suốt của bài:

- `withState` sở hữu `query` và `courses`.
- `withRequestStatus` sở hữu policy request chung.
- `withComputed` dẫn xuất `courseCount`.
- `withMethods` sở hữu logic search gắn với `CoursesApi`.
- `rxMethod` kết hợp Angular DI và RxJS, thay vì component tự subscribe.
- `tapResponse` ghi kết quả và lỗi tại **inner HTTP**, giúp luồng `search` vẫn sẵn sàng cho request tiếp theo.
- `switchMap` bỏ subscription GET cũ khi có search mới.
- `requestId` giúp phân biệt result theo lượt request; code cũng guard trước khi patch dữ liệu.

### 5.3. Vòng đời và cancellation trong ví dụ

`switchMap` chọn **kết quả mới nhất** của những input mà `rxMethod` nhận. Với `HttpClient`, unsubscribe thường hủy request đang chờ phía client.

Nhưng:

- Unsubscribe không đảm bảo backend dừng xử lý.
- Không dùng `switchMap` cho thanh toán hoặc mutation buộc phải hoàn tất.
- `clearResults()` **không trực tiếp unsubscribe request đang chạy**; nó vô hiệu hóa quyền ghi bằng `resetRequest()`. Request vẫn có thể tiêu tốn tài nguyên cho đến khi kết thúc hoặc store bị destroy.
- Nếu cần nút Cancel thực sự, thiết kế thêm luồng `takeUntil(cancel$)`, token hủy hoặc API resource tương ứng, thay vì chỉ dựa vào guard.
- Nếu sau clear người dùng search tiếp, `switchMap` sẽ thay inner GET cũ.
- Nếu backend không hỗ trợ hủy, guard bảo vệ state chứ không làm việc mạng biến mất.

### 5.4. Đừng nhân bản request logic trong từng Store

Không cần viết lại `isLoading`, `requestError`, `startRequest`, `failRequest` cho `CoursesSearchStore`. Nó chỉ cần gọi methods do feature mang lại.

Điều này giảm rủi ro một store quên clear lỗi hoặc nhận success cũ, trong khi store khác xử lý đúng.

### 5.5. Bài toán hai request đồng thời

Nếu `CoursesSearchStore` cần vừa tải danh sách vừa lưu lựa chọn, một `requestStatus` đơn lẻ không thể biểu diễn chính xác hai operation có thể song song:

```text
loadCourses(r1) đang chạy
saveSelection(r2) đang chạy
loadCourses(r1) kết thúc
saveSelection(r2) vẫn đang chạy
```

Chỉ một `isLoading` sẽ không cho biết **cái gì** đang tải. Cần state tách theo operation hoặc custom feature có tên/namespace rõ, không ép `withRequestStatus` chung cho mọi request.

## 6. Component sử dụng SignalStore custom feature

SignalStore chỉ là injectable service type. Nó phải được cung cấp trong DI với scope phù hợp.

### 6.1. Scope cấp component

```ts
// courses-search.component.ts

import { Component, inject, signal } from '@angular/core';
import { CoursesSearchStore } from './courses-search.store';

@Component({
  selector: 'app-courses-search',
  standalone: true,
  providers: [CoursesSearchStore],
  template: `
    <h2>Tìm kiếm khóa học</h2>

    <label>
      Từ khóa
      <input
        #keyword
        [value]="draftQuery()"
        (input)="draftQuery.set(keyword.value)"
      />
    </label>

    <button
      type="button"
      (click)="submitSearch()"
      [disabled]="store.isLoading()"
    >
      Tìm kiếm
    </button>

    <button type="button" (click)="store.clearResults()">
      Xóa kết quả
    </button>

    @if (store.isLoading()) {
      <p>Đang tải kết quả...</p>
    }

    @if (store.hasRequestError()) {
      <p role="alert">{{ store.requestError() }}</p>
    }

    <p>Đã có {{ store.courseCount() }} khóa học.</p>

    @for (course of store.courses(); track course.id) {
      <article>{{ course.title }}</article>
    } @empty {
      @if (!store.isLoading() && !store.hasRequestError()) {
        <p>Chưa có khóa học.</p>
      }
    }
  `
})
export class CoursesSearchComponent {
  readonly store = inject(CoursesSearchStore);
  readonly draftQuery = signal('');

  submitSearch(): void {
    this.store.search(this.draftQuery());
  }
}
```

Component có hai trạng thái khác nhau:

- `draftQuery`: UI state chỉ thuộc instance component, người dùng đang gõ.
- `store.query`: query đã được gửi đi; `courses` và `requestStatus` thuộc SignalStore.

Không cần sao chép `store.courses()` sang một WritableSignal của component; template đọc trực tiếp.

### 6.2. Vì sao không `providedIn: 'root'` cho mọi Store?

`providers: [CoursesSearchStore]` ở component tạo một instance cho **mỗi component instance** và gắn lifecycle với component provider. Điều này phù hợp khi hai cửa sổ tìm kiếm độc lập cần query riêng.

Nếu dùng:

```ts
export const CoursesSearchStore = signalStore(
  { providedIn: 'root' },
  // ...
);
```

thì có một instance ở root injector, các consumer trong app thường chia sẻ state. Thích hợp khi thực sự là global/shared state, nhưng một lần tìm kiếm ở màn hình A có thể ảnh hưởng màn hình B.

Có thể cung cấp Store ở **route.providers** nếu một feature route và các child component cần dùng chung nhưng không muốn global root. Phân biệt **scope DI** và **cache freshness**: một store root sống lâu không tự trở thành cache có TTL.

### 6.3. Một Store không cần `provideStore()` của NgRx Global Store

`CoursesSearchStore` được tạo bằng `@ngrx/signals`, **không yêu cầu** `provideStore()` hoặc `provideState()` của `@ngrx/store`. Đó là hai mô hình khác nhau.

Chúng có thể **cùng tồn tại** trong một app, nhưng đừng đăng ký một feature Global Store chỉ vì bạn muốn inject SignalStore của component.

## 7. Chứng minh tính tái sử dụng bằng Store thứ hai

Để tránh biến `withRequestStatus()` thành một helper chỉ dùng được với Course, tạo thêm `InvoicesStore`.

```ts
// invoices.store.ts

import {
  patchState,
  signalStore,
  withMethods,
  withState
} from '@ngrx/signals';

import { withRequestStatus } from './with-request-status';

interface Invoice {
  readonly id: string;
  readonly totalVnd: number;
}

export const InvoicesStore = signalStore(
  withState(() => ({
    invoices: [] as readonly Invoice[]
  })),

  withRequestStatus(),

  withMethods(store => ({
    // Demo đồng bộ: dữ liệu này được giả định là response đã validate.
    acceptInvoices(
      requestId: string,
      invoices: readonly Invoice[]
    ): void {
      const current = store.requestStatus();

      if (
        current.phase !== 'loading' ||
        current.requestId !== requestId
      ) return;

      patchState(store, { invoices });
      store.succeedRequest(requestId);
    }
  }))
);
```

`InvoicesStore` không có `Course`, không gọi `CoursesApi` và không biết endpoint `/api/courses`. Dù vậy, nó có cùng:

```ts
store.isLoading();
store.requestError();
store.startRequest('invoice-r1');
store.succeedRequest('invoice-r1');
store.failRequest('invoice-r1', '...');
store.resetRequest();
```

### 7.1. Tái sử dụng code không đồng nghĩa chia sẻ state

```text
CoursesSearchStore instance
  requestStatus: { phase:"loading", requestId:"courses-1" }

InvoicesStore instance
  requestStatus: { phase:"idle", requestId:null }
```

Hai instance có state độc lập, dù dùng **chung factory `withRequestStatus()`**.

### 7.2. Khi nào cần nâng cấp abstraction?

Nếu thực tế có hai operation song song trong `InvoicesStore`, ví dụ `loadInvoices` và `payInvoice`, hãy nâng cấp hợp đồng sang:

```ts
interface OperationStatuses {
  readonly load: RequestStatus;
  readonly pay: RequestStatus;
}
```

Hoặc dùng custom feature có namespace và typing rõ. Không sửa `withRequestStatus` bằng cách thêm những field `isPaying` chỉ phục vụ một store làm phá abstraction chung.

## 8. Thứ tự ghép: các dependencies phải có trước

Custom feature cũng chịu quy tắc **composition order** giống built-in features.

### 8.1. Đúng: feature cung cấp trước, consumer sau

```ts
const ExampleStore = signalStore(
  withRequestStatus(),

  withComputed(({ isLoading }) => ({
    statusLabel: computed(() =>
      isLoading() ? 'Đang tải' : 'Sẵn sàng'
    )
  }))
);
```

`withComputed` có thể đọc `isLoading` vì custom feature đã cung cấp member đó.

### 8.2. Sai: đọc member chưa có

```ts
// SAI về thứ tự/hợp đồng type:
const BadStore = signalStore(
  withComputed(({ isLoading }) => ({
    statusLabel: computed(() =>
      isLoading() ? 'Đang tải' : 'Sẵn sàng'
    )
  })),

  withRequestStatus()
);
```

`isLoading` được định nghĩa **sau**. TypeScript có thể cảnh báo thiếu member; đừng dùng `as any` để che vấn đề. Chuyển `withRequestStatus()` lên trước.

### 8.3. Collision giữa các tên

```ts
// SAI: cả hai feature đều đóng góp cùng tên.
const BadDuplicateStore = signalStore(
  withRequestStatus(),
  withRequestStatus()
);
```

Cả hai tạo `requestStatus`, `isLoading`, `requestError` và methods cùng tên. Tùy phiên bản/dev mode, NgRx có thể cảnh báo về member bị override; dù ứng dụng có chạy, **ngữ nghĩa đã mơ hồ**.

**Quy tắc:** trong cùng một Store, mỗi member có **một owner** và một tên rõ. Nếu muốn load status và save status, cần **hai tên khác nhau** hoặc một state map có operation keys.

### 8.4. Không overwrite member bằng `withMethods` sau đó

```ts
// SAI:
signalStore(
  withRequestStatus(),

  withMethods(() => ({
    startRequest(): void {
      // Đây là một startRequest KHÁC với contract gốc.
    }
  }))
);
```

Không dùng override ngầm để tùy biến hành vi. Hãy đưa option vào feature factory, hoặc dùng một feature khác cung cấp method có tên không xung đột.

## 9. Custom feature phụ thuộc state có sẵn: `type<...>()`

Một feature **độc lập** như `withRequestStatus()` không yêu cầu state từ feature khác. Nhưng một feature “lọc danh sách theo tiêu đề” cần một mảng `items` đã tồn tại trong store.

Thay vì ép mọi store dùng một class/concrete type, khai báo **input contract**.

### 9.1. Mã generic `withTitleFilter<T>`

```ts
// with-title-filter.ts

import { computed } from '@angular/core';

import {
  patchState,
  signalStoreFeature,
  type,
  withComputed,
  withMethods,
  withState
} from '@ngrx/signals';

export function withTitleFilter<
  T extends { readonly title: string }
>() {
  return signalStoreFeature(
    // Yêu cầu store đã có state "items" là array của T.
    type<{
      state: { items: readonly T[] }
    }>(),

    withState(() => ({
      filterTerm: ''
    })),

    withComputed(({ items, filterTerm }) => ({
      filteredItems: computed(() => {
        const needle = filterTerm()
          .trim()
          .toLocaleLowerCase();

        if (!needle) return items();

        return items().filter(item =>
          item.title.toLocaleLowerCase().includes(needle)
        );
      })
    })),

    withMethods(store => ({
      setFilterTerm(term: string): void {
        if (store.filterTerm() === term) return;

        patchState(store, {
          filterTerm: term
        });
      }
    }))
  );
}
```

`type<{ state: ... }>()` ở đây là một **type-only contract**, không tự tạo state `items`. Nếu store chưa có `items`, code composition phải bị TypeScript từ chối thay vì âm thầm đọc `undefined`.

### 9.2. Dùng feature với một store đủ hợp đồng

```ts
interface Book {
  readonly id: string;
  readonly title: string;
}

export const BooksStore = signalStore(
  withState(() => ({
    items: [] as readonly Book[]
  })),

  withTitleFilter<Book>()
);
```

Mọi member:

```text
items: Signal<readonly Book[]>
filterTerm: Signal<string>
filteredItems: Signal<readonly Book[]>
setFilterTerm(term: string): void
```

Đây là ví dụ **reuse có điều kiện**: Store tuân thủ interface `items: readonly T[]` sẽ nhận feature; Store chỉ có `courses` (tên khác) không thể dùng trực tiếp mà không map/đổi hợp đồng.

### 9.3. Vì sao không đọc `items` từ root service qua `inject` trong feature này?

Nếu mục tiêu là lọc **state của chính store**, khai báo input contract rõ hơn là lén inject một service toàn cục chỉ để lấy một mảng. Nó tránh tạo **hai nguồn sự thật** và khiến feature dễ unit test độc lập.

Nếu dữ liệu thực sự đến từ một repository shared, đó là thiết kế khác: dùng `withProps`/inject dependency hoặc nhận một Signal nguồn qua factory.

### 9.4. Tách helper thuần khỏi custom feature

Phép lọc có thể tách thành một hàm thuần:

```ts
export function filterByTitle<T extends { title: string }>(
  items: readonly T[],
  term: string
): readonly T[] {
  const needle = term.trim().toLocaleLowerCase();

  if (!needle) return items;

  return items.filter(item =>
    item.title.toLocaleLowerCase().includes(needle)
  );
}
```

Sau đó projector gọi `filterByTitle(items(), filterTerm())`. Helper này không cần `signalStoreFeature`, Angular DI hay reactive lifecycle. **Chỉ đóng gói feature** khi bạn cần cùng cả **state + method + computed**.

## 10. Kết nối custom feature với member có sẵn bằng `withFeature`

`withFeature` giải quyết trường hợp factory cần **một Signal hoặc method cụ thể từ store hiện hành**, thay vì yêu cầu tất cả consumer đổi tên property theo một interface cố định.

### 10.1. Feature nhận Signal nguồn làm tham số

```ts
// with-selection.ts

import {
  Signal,
  computed
} from '@angular/core';

import {
  patchState,
  signalStoreFeature,
  withComputed,
  withMethods,
  withState
} from '@ngrx/signals';

interface Identifiable {
  readonly id: string;
}

export function withSelection<T extends Identifiable>(
  items: Signal<readonly T[]>
) {
  return signalStoreFeature(
    withState(() => ({
      selectedId: null as string | null
    })),

    withComputed(({ selectedId }) => ({
      selectedItem: computed(() => {
        const id = selectedId();

        if (id === null) return null;

        return items().find(item => item.id === id) ?? null;
      })
    })),

    withMethods(store => ({
      selectItem(id: string | null): void {
        if (id !== null &&
            !items().some(item => item.id === id)) return;

        if (store.selectedId() === id) return;

        patchState(store, { selectedId: id });
      },

      clearSelection(): void {
        patchState(store, { selectedId: null });
      }
    }))
  );
}
```

Feature chỉ biết **một Signal của các object có ID**. Nó không biết field nguồn sẽ tên `items`, `courses` hay `products` trong các store cụ thể.

### 10.2. `withFeature` nối đúng Signal vào factory

```ts
// courses-selection.store.ts

import {
  signalStore,
  withFeature,
  withState
} from '@ngrx/signals';

interface Course {
  readonly id: string;
  readonly title: string;
}

export const CoursesSelectionStore = signalStore(
  withState(() => ({
    courses: [] as readonly Course[]
  })),

  withFeature(({ courses }) =>
    withSelection(courses)
  )
);
```

`withFeature(({ courses }) => withSelection(courses))` được thực hiện trong quá trình ghép store, khi `courses` đã có. Nó truyền **Signal courses** vào feature factory, thay vì tự gọi `inject(CoursesSelectionStore)` từ bên trong quá trình xây chính store (dễ gây vòng phụ thuộc).

### 10.3. Cách này khác với `type<...>()` ở đâu?

| Cách | Input contract | Ví dụ |
| --- | --- | --- |
| `signalStoreFeature(type<{state:{items:...}}>(), ...)` | Feature yêu cầu **tên và kiểu member đã có** | `withTitleFilter<T>()` đòi `items` |
| `withFeature(({courses}) => feature(courses))` | Store gọi factory với **member cụ thể được chọn** | `withSelection(courses)` |
| Feature độc lập | Không yêu cầu input | `withRequestStatus()` |
| `withProps`/`inject` | Feature nhận dependency từ DI/injection context | API client, logger |

Hai cách bổ sung nhau. Chọn cách dễ đọc nhất, không dùng `any`/runtime lookup tên key để né TypeScript một cách không cần thiết.

### 10.4. Thứ tự và memory identity

Đừng tạo `withSelection(store.courses)` mới trong một getter của component. Feature được xây **một lần cho mỗi store instance** ở DI lifecycle. `computed` trong feature phụ thuộc vào Signal nguồn ổn định.

Khi `courses` đổi mảng và ID đã chọn không còn tồn tại, `selectedItem()` tự trả `null` trong mô hình trên. Tuy nhiên **`selectedId()` vẫn có thể giữ ID cũ**. Nếu invariant yêu cầu selectedId luôn thuộc danh sách, bổ sung method cập nhật list đồng thời reconcile selection hoặc một state `linkedSignal`/lifecycle policy phù hợp. Không thêm một Effect chỉ để copy giá trị dẫn xuất ngược vào state một cách không kiểm soát.

## 11. Tùy biến hành vi với tham số cấu hình

Một feature có thể nhận config chỉ phục vụ hành vi của chính nó, ví dụ một giới hạn số lượng selection:

```ts
export interface SelectionOptions {
  readonly allowClear: boolean;
}

export function withSelectionOptions<T extends { id: string }>(
  items: Signal<readonly T[]>,
  options: SelectionOptions
) {
  return signalStoreFeature(
    withState(() => ({
      selectedId: null as string | null
    })),

    withMethods(store => ({
      selectItem(id: string | null): void {
        if (id === null && !options.allowClear) return;

        if (id !== null &&
            !items().some(item => item.id === id)) return;

        patchState(store, { selectedId: id });
      }
    }))
  );
}
```

Sử dụng:

```ts
signalStore(
  withState(() => ({
    products: [] as readonly { id: string }[]
  })),

  withFeature(({ products }) =>
    withSelectionOptions(products, {
      allowClear: false
    })
  )
);
```

### 11.1. Config tĩnh và reactive input khác nhau

`{ allowClear: false }` là **config tĩnh** được xác định lúc dựng feature. Nếu điều kiện clear phụ thuộc quyền người dùng có thể thay theo phiên, đừng chụp một snapshot boolean ở thời điểm khởi tạo rồi coi là luôn đúng.

Khi đó nhận **Signal<boolean>** hoặc injection dependency có phương thức kiểm tra quyền hiện hành. Backend vẫn phải xác minh quyền với thao tác thật.

### 11.2. Không thiết kế factory với hàng chục cờ

`withSelection({trackEvent:true,allowClear:false,autoLoad:true,...})` có thể nhanh chóng biến một feature thành “siêu store” khó test. Khi các cờ thay đổi logic khác nhau, cân nhắc tách feature hoặc hai policy rõ ràng.

### 11.3. Tên member động và namespace

Có thể muốn:

```ts
withRequestStatus('load')
withRequestStatus('save')
```

để store có `loadRequestStatus` và `saveRequestStatus`. **API `withRequestStatus` chúng ta tự xây ở mục 4 chưa hỗ trợ tham số tên này**. Đừng copy hai lời gọi trên vào store rồi kỳ vọng nó tự sinh member có prefix.

Muốn hỗ trợ namespace thật sự, phải:

1. Định nghĩa **type-level mapped keys** cho tên state/computed/methods được sinh từ prefix.
2. Đảm bảo tên key runtime khớp với type compile time.
3. Chống collision khi hai feature cùng prefix.
4. Kiểm thử type và behavior cho các prefix khác nhau.
5. Đảm bảo mỗi operation có request identity riêng.

Đây là một bài toán thư viện nâng cao; không cần dùng `as any` khắp nơi chỉ để tiết kiệm hai field. Một giải pháp đơn giản, an toàn khi chỉ có vài operation là dùng một state tổng:

```ts
interface OperationState {
  readonly load: RequestStatus;
  readonly save: RequestStatus;
}
```

và các methods được đặt tên rõ `startLoad`/`startSave` trong một feature có owner.

## 12. `withProps` và chia sẻ dependency giữa các features

`withProps` có thể cung cấp **giá trị/DI dependency không thuộc writable state** cho các feature tiếp theo.

### 12.1. Tập trung API dependency

```ts
// courses-with-props.store.ts

import { inject } from '@angular/core';
import {
  signalStore,
  withMethods,
  withProps,
  withState
} from '@ngrx/signals';

import { CoursesApi } from './courses.api';

export const CoursesWithPropsStore = signalStore(
  withState(() => ({
    courses: [] as readonly Course[]
  })),

  withProps(() => ({
    coursesApi: inject(CoursesApi)
  })),

  withMethods(({ coursesApi }) => ({
    // coursesApi được cung cấp bởi withProps.
    // Các methods trong ví dụ này không chạy HTTP
    // để nhấn mạnh dependency composition.
    apiReady(): boolean {
      return coursesApi !== null;
    }
  }))
);
```

`withProps` không tự lưu `coursesApi` thành một state Signal writable; đây là **property** của store. Với code thực, thích hợp hơn là giữ parameter `store` nguyên vẹn:

```ts
withMethods(store => ({
  apiReady(): boolean {
    return store.coursesApi !== null;
  }
}))
```

Nếu có nhiều methods cùng dùng một client và logger, `withProps` giúp khai báo dependency **một lần**.

### 12.2. Không dùng `withProps` làm vùng chứa secrets

Nếu một token/session secret được inject trong service, không có nghĩa nên làm nó thành public property của Store và hiển thị qua template/devtools. Tối thiểu hóa dữ liệu lộ ra, dùng service có hợp đồng encapsulation và backend authority cho quyền truy cập.

### 12.3. Khi nào không cần `withProps`?

Nếu chỉ có một `withMethods` cần `CoursesApi`, trực tiếp:

```ts
withMethods((store, api = inject(CoursesApi)) => ({
  // ...
}))
```

thường ngắn và rõ hơn. `withProps` hữu ích khi **nhiều feature/method cần cùng dependency**, không phải một bước nghi thức bắt buộc.

## 13. `withHooks`: khởi tạo và cleanup theo lifecycle instance

Custom feature có thể đóng góp hook khi cần chạy logic gắn với **một store instance**.

```ts
// with-lifecycle-trace.ts — ví dụ minh họa

import { inject, Injectable } from '@angular/core';
import {
  signalStoreFeature,
  withHooks
} from '@ngrx/signals';

@Injectable({ providedIn: 'root' })
export class StoreTracePort {
  opened(label: string): void {
    // Adapter log/metrics theo chính sách dự án.
  }

  closed(label: string): void {
    // Adapter log/metrics theo chính sách dự án.
  }
}

export function withLifecycleTrace(label: string) {
  return signalStoreFeature(
    withHooks((
      _store,
      trace = inject(StoreTracePort)
    ) => ({
      onInit(): void {
        trace.opened(label);
      },

      onDestroy(): void {
        trace.closed(label);
      }
    }))
  );
}
```

Khi ghép:

```ts
const TracedStore = signalStore(
  withState({ value: 0 }),
  withLifecycleTrace('TracedStore')
);
```

- `onInit` chạy khi store instance được khởi tạo/đăng ký lifecycle phù hợp.
- `onDestroy` chạy khi **injector sở hữu store** hủy instance.
- Nếu Store được provide ở root, không mặc định hook destroy chạy khi component con rời màn hình.
- Nếu provide ở component, lifecycle thường gắn với component injector.
- Với route provider, cần xét route/injector reuse thực tế trước khi kết luận rời URL là destroy.
- Hooks không tự biến app thành server cache hoặc tự hủy mọi Promise không hỗ trợ cancellation.

### 13.1. Vì sao tránh HTTP ngầm trong hook dùng lại?

```ts
function withAutoLoad() {
  return signalStoreFeature(
    withHooks(({ load }) => ({
      onInit(): void {
        load();
      }
    }))
  );
}
```

Đoạn rút gọn **chỉ có ý nghĩa** nếu store đã có method `load`; cần khai báo input contract phù hợp. Nếu mỗi lần TestBed inject store là API tự chạy, test trở nên khó kiểm soát. Với nhu cầu tự tải, có thể thêm option `autoLoad` và mock API tốt; ở ví dụ chính, component gọi `search` rõ ràng để tránh side effect ngay khi inject.

### 13.2. Cleanup không đồng nghĩa chỉ gọi `unsubscribe` một lần

Nếu feature tạo subscription thủ công, phải gắn nó với injector/DestroyRef đúng scope, hoặc cleanup trong `onDestroy`. Đối với `rxMethod`, sử dụng cơ chế lifecycle của API trong injection context, không tạo thêm `subscribe` lồng trong method.

Với Promise hoặc SDK không hỗ trợ hủy, destroy có thể ngừng theo dõi kết quả nhưng **không hoàn tác** tác vụ đã gửi. Nếu kết quả có thể chạy sau destroy, guard state hoặc AbortSignal phù hợp là một lớp bảo vệ riêng.

## 14. `rxMethod` và chính sách xử lý bất đồng bộ của feature

Một feature tái sử dụng nên phân biệt:

- **State transition đồng bộ**: `patchState`.
- **Luồng bất đồng bộ**: `rxMethod` và RxJS operators.
- **Nguồn HTTP**: service/repository có DI.
- **Chính sách hủy/xếp hàng**: chọn `switchMap`/`concatMap`/`mergeMap`/`exhaustMap` theo nghiệp vụ.
- **Kết quả lỗi**: xử lý trong inner pipeline, không làm toàn bộ method ngừng hoạt động.
- **Request identity**: không cho callback cũ ghi đè state mới.

### 14.1. `rxMethod` nhận những gì?

`rxMethod<T>` có thể được gọi với giá trị `T`, hoặc nhận input reactive như Signal/Observable trong những API sử dụng phù hợp; nó quản lý subscription trong injection context nơi method được tạo.

Ví dụ:

```ts
store.search('angular');
```

thực hiện một lần search từ giá trị đã đưa vào. Khi muốn tự cập nhật theo input Signal:

```ts
const query = signal('angular');

// Nếu method/feature được tạo trong injection context đúng:
store.search(query);
```

Khi dùng Signal làm input, mỗi lần giá trị Signal thay đổi theo cơ chế equality có thể tạo input mới cho method. Đừng vừa gọi `store.search(query)` **và** `store.search(query())` cho cùng luồng một cách vô ý, vì có thể tạo thêm request.

### 14.2. Sử dụng `switchMap` cho GET mới nhất

Trong `CoursesSearchStore`, `switchMap` phù hợp:

```text
search("a") ── GET A pending
search("an") ── unsubscribe A ── GET AN pending
search("angular") ── unsubscribe AN ── GET ANGULAR
```

Nhưng một feature xử lý **save bản nháp** không nên mặc định dùng `switchMap`, bởi unsubscribe ở client không đảm bảo backend đã rollback mutation. Có thể chọn:

| Operator | Chính sách | Trường hợp thường gặp |
| --- | --- | --- |
| `switchMap` | Hủy theo dõi inner cũ, nhận latest | Search GET, preview dữ liệu mới nhất |
| `concatMap` | Queue tuần tự | Lưu phiên bản theo thứ tự nếu queue là yêu cầu |
| `exhaustMap` | Bỏ input mới khi đang chạy | Chống double-submit khi không được bỏ yêu cầu trước |
| `mergeMap` | Chạy song song, có thể giới hạn concurrency | Tải entity độc lập theo ID |

Một custom feature “`withAsyncOperation`” muốn tái sử dụng cho nhiều nghiệp vụ **phải công khai concurrency policy**, không nên khóa cứng `switchMap` rồi dùng chung cho thanh toán và tìm kiếm.

### 14.3. Bắt lỗi trong inner pipeline

`tapResponse` từ `@ngrx/operators` cho phép diễn đạt `next/error/finalize` trong một RxJS pipeline mà không làm outer reactive method chết vì một HTTP error.

Ví dụ rút gọn từ store chính:

```ts
switchMap(query =>
  api.search(query).pipe(
    tapResponse({
      next: courses => {
        patchState(store, { courses });
      },
      error: () => {
        // Chuyển thành trạng thái lỗi có chủ đích.
        store.failRequest(id, 'Không tải được.');
      }
    })
  )
)
```

Đây là **minh họa**, biến `id` phải được tạo trong cùng scope callback như ví dụ đầy đủ mục 5. Nếu viết `catchError` bên ngoài toàn `rxMethod` rồi trả `EMPTY`, method có thể hoàn tất và không còn nhận những lệnh search mới. Đặt error handling đúng tầng.

### 14.4. Không viết `subscribe` lồng trong `withMethods`

```ts
// Anti-pattern:
withMethods((store, api = inject(CoursesApi)) => ({
  search(query: string): void {
    api.search(query).subscribe(courses => {
      patchState(store, { courses });
    });
  }
}))
```

Code này bỏ qua chính sách hủy, teardown, lỗi và request identity. Nếu method chỉ chạy một Promise đơn giản, có thể dùng `async/await` với try/finally và guard riêng; khi cần phản ứng với input liên tục, `rxMethod` phù hợp hơn.

### 14.5. Cleanup khi Store bị destroy

Với Store ở component scope, khi component/provider bị destroy, những subscription do `rxMethod` quản lý trong injection context phù hợp được cleanup theo lifecycle. Với `HttpClient` cold Observable, unsubscribe thường hủy request client đang chờ.

Đừng đọc một SignalStore root như thể nó được destroy mỗi lần rời route con. Và đừng dựa vào unsubscribe để “hủy” thao tác server đã commit.

## 15. Kiến trúc thư mục để tái sử dụng mà không trộn domain

Một cấu trúc minh họa:

```text
src/app/
├── shared/
│   └── signal-store-features/
│       ├── request-status.model.ts
│       ├── with-request-status.ts
│       ├── with-title-filter.ts
│       └── with-selection.ts
│
├── features/
│   ├── courses/
│   │   ├── courses.models.ts
│   │   ├── courses.api.ts
│   │   ├── courses-search.store.ts
│   │   └── courses-search.component.ts
│   │
│   └── invoices/
│       ├── invoices.models.ts
│       ├── invoices.api.ts
│       ├── invoices.store.ts
│       └── invoices-page.component.ts
│
└── core/
    └── auth/
        └── session.service.ts
```

**Quy tắc phụ thuộc:**

- `shared/signal-store-features` không import `CoursesApi`, `InvoicesApi` hoặc component feature để định nghĩa một abstraction chung.
- Domain store có thể import custom features và API/service của domain mình.
- Nếu custom feature cần dependency bên ngoài, dùng input config/Signal hay DI port có interface rõ.
- Không tạo vòng import `shared → courses → shared`.
- Không đặt dữ liệu private vào singleton module-level cache chỉ để chia sẻ giữa nhiều store.
- Tên/đường dẫn chỉ là gợi ý tổ chức, không phải Angular convention bắt buộc.

### 15.1. Bao nhiêu custom feature là hợp lý?

Một feature tốt thường có **một trách nhiệm** và một test suite nhỏ:

```text
withRequestStatus        → trạng thái 1 request flow
withTitleFilter          → filter text cho items
withSelection            → chọn item theo ID
withPagingControls       → page/pageSize metadata
```

Không cần tạo một `withEverything` vừa gọi HTTP, vừa hiện toast, vừa điều hướng, vừa reset session và vừa giữ entity cache. Những side effect có lifecycle khác nhau nên có owner tách biệt.

### 15.2. Nên có tài liệu contract ngắn ngay cạnh feature

Ví dụ `withRequestStatus` cần ghi rõ:

- Feature tạo những tên nào?
- Có yêu cầu state/method nào sẵn không?
- Có thể ghép hai lần trong cùng store không?
- Một hay nhiều request đồng thời?
- Guard lỗi thời dựa vào ID hay query?
- Được dùng root/route/component scope không?
- `startRequest` có hủy HTTP không? (Không.)
- Khi destroy có cleanup gì?
- Test nào xác minh hợp đồng?

Một vài dòng contract này có giá trị hơn một abstraction generic nhưng không ai biết giới hạn của nó.


## 16. Kiểm thử custom feature độc lập với domain và HTTP

Lợi ích lớn của custom feature là có thể kiểm thử **state contract của chính nó** mà không cần gọi `CoursesApi`, Router hoặc DOM. Feature `withRequestStatus()` có bốn methods và ba computed signals; những hành vi này phải giống nhau ở mọi store dùng feature.

### 16.1. Dựng store test tối thiểu

```ts
// with-request-status.spec.ts

import { TestBed } from '@angular/core/testing';
import { signalStore } from '@ngrx/signals';

import { withRequestStatus } from './with-request-status';

const RequestTestStore = signalStore(
  withRequestStatus()
);

describe('withRequestStatus', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [RequestTestStore]
    });
  });

  it('khởi tạo idle, không loading và không lỗi', () => {
    const store = TestBed.inject(RequestTestStore);

    expect(store.requestStatus().phase).toBe('idle');
    expect(store.requestStatus().requestId).toBeNull();
    expect(store.isLoading()).toBeFalse();
    expect(store.hasRequestError()).toBeFalse();
    expect(store.requestError()).toBeNull();
  });
});
```

Đây là **unit/integration nhỏ về custom feature**, không phải test HTTP. Trong `TestBed` mới cho mỗi test, NgRx tạo một store instance mới theo DI scope đã đăng ký.

### 16.2. Start → success

```ts
it('start rồi success cập nhật computed đúng', () => {
  const store = TestBed.inject(RequestTestStore);

  store.startRequest('r1');

  expect(store.requestStatus()).toEqual({
    phase: 'loading',
    requestId: 'r1',
    error: null
  });

  expect(store.isLoading()).toBeTrue();

  store.succeedRequest('r1');

  expect(store.requestStatus()).toEqual({
    phase: 'success',
    requestId: null,
    error: null
  });

  expect(store.isLoading()).toBeFalse();
  expect(store.hasRequestError()).toBeFalse();
});
```

Computed signals không cần được cập nhật riêng bằng `patchState`. Khi `requestStatus` thay đổi, `isLoading` đọc state mới theo dependency của nó.

### 16.3. Start → error → retry

```ts
it('lỗi r1 rồi retry r2, lỗi cũ được clear', () => {
  const store = TestBed.inject(RequestTestStore);

  store.startRequest('r1');
  store.failRequest('r1', 'HTTP 503');

  expect(store.requestStatus().phase).toBe('error');
  expect(store.hasRequestError()).toBeTrue();
  expect(store.requestError()).toBe('HTTP 503');

  store.startRequest('r2');

  expect(store.isLoading()).toBeTrue();
  expect(store.requestError()).toBeNull();

  store.succeedRequest('r2');

  expect(store.requestStatus().phase).toBe('success');
  expect(store.hasRequestError()).toBeFalse();
});
```

**Điểm cần test:** retry phải clear lỗi cũ; không được để trạng thái `phase='loading'` nhưng `requestError()='HTTP 503'`.

### 16.4. Response cũ không sửa status hiện hành

```ts
it('loại success/error của request lỗi thời', () => {
  const store = TestBed.inject(RequestTestStore);

  store.startRequest('rA1');
  store.startRequest('rB2');
  store.startRequest('rA3');

  const current = store.requestStatus();

  store.succeedRequest('rA1');
  store.failRequest('rB2', 'Lỗi cũ');

  expect(store.requestStatus()).toBe(current);
  expect(store.isLoading()).toBeTrue();
  expect(store.requestError()).toBeNull();

  store.succeedRequest('rA3');

  expect(store.requestStatus().phase).toBe('success');
});
```

Chuỗi **A → B → A** sử dụng ba **request IDs** khác nhau. Feature guard theo **lượt request**, không theo text query; đó là cách tránh một success của lần A cũ được chấp nhận chỉ vì người dùng đã quay lại query A.

### 16.5. Reset làm vô hiệu hóa request cũ

```ts
it('reset loại quyền ghi của request đang chờ', () => {
  const store = TestBed.inject(RequestTestStore);

  store.startRequest('r1');
  store.resetRequest();

  const afterReset = store.requestStatus();

  expect(afterReset.phase).toBe('idle');

  store.succeedRequest('r1');
  store.failRequest('r1', 'Lỗi sau reset');

  expect(store.requestStatus()).toBe(afterReset);
  expect(store.requestError()).toBeNull();
});
```

Reset là **guard state**, không phải bằng chứng rằng server/SDK đã hủy request đang chạy. Khi cần thật sự hủy, thêm cancellation vào tầng HTTP/RxJS.

## 17. Chứng minh tái sử dụng với hai store và hai provider tokens

Một custom feature chỉ thực sự hữu ích khi được dùng ở **nhiều store không chia sẻ state ngoài ý muốn**.

### 17.1. Hai store tạo từ cùng custom feature

```ts
import { TestBed } from '@angular/core/testing';
import { signalStore } from '@ngrx/signals';
import { withRequestStatus } from './with-request-status';

const AlphaStore = signalStore(
  withRequestStatus()
);

const BetaStore = signalStore(
  withRequestStatus()
);

describe('two stores reuse one custom feature', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [AlphaStore, BetaStore]
    });
  });

  it('mỗi token có state và request lifecycle riêng', () => {
    const alpha = TestBed.inject(AlphaStore);
    const beta = TestBed.inject(BetaStore);

    alpha.startRequest('alpha-r1');

    expect(alpha.isLoading()).toBeTrue();
    expect(beta.isLoading()).toBeFalse();

    beta.startRequest('beta-r1');
    beta.failRequest('beta-r1', 'Beta 503');

    expect(alpha.requestError()).toBeNull();
    expect(beta.requestError()).toBe('Beta 503');

    alpha.succeedRequest('alpha-r1');

    expect(alpha.requestStatus().phase).toBe('success');
    expect(beta.requestStatus().phase).toBe('error');
  });
});
```

Cùng code feature nhưng **không có biến requestStatus global**. Điều này đặc biệt quan trọng khi một app chạy nhiều phần của dashboard cùng lúc.

### 17.2. Test độc lập instance trong component scope

Nếu một component `CoursesSearchComponent` có `providers: [CoursesSearchStore]`, tạo **hai component instances** sẽ có hai instances store. Mỗi store có `sequence` riêng trong `withMethods`, nhưng request ID dạng `courses-1` không tự duy nhất giữa hai instances.

Trong ví dụ tìm kiếm, guard chỉ có ý nghĩa **trong mỗi store instance**. Nếu bạn chuyển response qua một bus global hoặc ghi vào một cache chung giữa các instances, **request ID phải được scope bằng owner/session/instance identity**, không chỉ một số thứ tự cục bộ.

### 17.3. Test feature không phụ thuộc CoursesApi

Bài test `withRequestStatus` không inject `CoursesApi`. Nếu chỉ vì test status mà phải cấu hình HttpClient, Router hoặc backend mock, custom feature đã có thể **gắn quá chặt** với domain.

## 18. Kiểm thử HTTP của Store sử dụng feature

Giờ kiểm tra `CoursesSearchStore` với `HttpTestingController`. Mục tiêu là chứng minh **feature status + domain state** phối hợp đúng khi HTTP thành công, lỗi và đổi query nhanh.

### 18.1. Cấu hình TestBed

```ts
// courses-search.store.spec.ts

import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';

import { CoursesSearchStore } from './courses-search.store';

describe('CoursesSearchStore HTTP integration', () => {
  let store: InstanceType<typeof CoursesSearchStore>;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        CoursesSearchStore,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    store = TestBed.inject(CoursesSearchStore);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  it('GET thành công cập nhật cả dữ liệu và request status', () => {
    store.search('angular');

    expect(store.query()).toBe('angular');
    expect(store.isLoading()).toBeTrue();

    const request = http.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('q') === 'angular'
    );

    request.flush([
      {
        id: 'C101',
        title: 'Angular Signals',
        level: 'basic'
      },
      {
        id: 'C202',
        title: 'RxJS Operators',
        level: 'advanced'
      }
    ]);

    expect(store.courses().map(course => course.id))
      .toEqual(['C101', 'C202']);

    expect(store.courseCount()).toBe(2);
    expect(store.isLoading()).toBeFalse();
    expect(store.requestStatus().phase).toBe('success');
  });
});
```

**Nhắc lại:** `InstanceType<typeof CoursesSearchStore>` là kiểu để chú giải biến test; không có ý định khởi tạo Store bằng `new`. Store được tạo bởi Angular DI.

### 18.2. Hai query nhanh — `switchMap` hủy HTTP cũ

```ts
it('query B thay query A khi HTTP A còn chờ', () => {
  store.search('angular');

  const requestA = http.expectOne(req =>
    req.params.get('q') === 'angular'
  );

  store.search('rxjs');

  expect(requestA.cancelled).toBeTrue();

  const requestB = http.expectOne(req =>
    req.params.get('q') === 'rxjs'
  );

  requestB.flush([
    {
      id: 'C303',
      title: 'NgRx SignalStore',
      level: 'advanced'
    }
  ]);

  expect(store.query()).toBe('rxjs');
  expect(store.courses().map(course => course.id))
    .toEqual(['C303']);

  expect(store.requestStatus().phase).toBe('success');
  expect(store.requestError()).toBeNull();
});
```

`requestA.cancelled` là quan sát **ở HTTP testing backend**, không là cam kết backend production ngừng xử lý. Với HTTP thật, response cũ ở những nguồn không thể hủy vẫn cần request identity guard.

### 18.3. HTTP lỗi rồi retry bằng cùng query

```ts
it('lỗi 503 không làm rxMethod chết; retry cùng query được', () => {
  store.search('angular');

  http.expectOne(req =>
    req.params.get('q') === 'angular'
  ).flush('Service Unavailable', {
    status: 503,
    statusText: 'Service Unavailable'
  });

  expect(store.requestStatus().phase).toBe('error');
  expect(store.requestError()).toBe(
    'Không thể tải danh sách khóa học.'
  );

  // Không có distinctUntilChanged trên input,
  // vì retry cùng query phải được phép thực hiện.
  store.search('angular');

  expect(store.isLoading()).toBeTrue();
  expect(store.requestError()).toBeNull();

  http.expectOne(req =>
    req.params.get('q') === 'angular'
  ).flush([]);

  expect(store.requestStatus().phase).toBe('success');
  expect(store.courses()).toEqual([]);
  expect(store.courseCount()).toBe(0);
});
```

Nếu bạn thêm `distinctUntilChanged()` trực tiếp vào `rxMethod` search, action retry với cùng string `'angular'` có thể bị chặn. Khi cần dedup giữa các lần search nhưng vẫn hỗ trợ retry, truyền **request intent** có `force/retry` hoặc thiết kế một method `retry()` riêng.

### 18.4. Clear kết quả khi request còn đang chờ

```ts
it('clearResults không cho response chậm ghi lại dữ liệu', () => {
  store.search('angular');

  const pending = http.expectOne(req =>
    req.params.get('q') === 'angular'
  );

  store.clearResults();

  expect(store.query()).toBe('');
  expect(store.courses()).toEqual([]);
  expect(store.requestStatus().phase).toBe('idle');

  // clearResults chưa unsubscribe, response vẫn có thể đến.
  pending.flush([
    {
      id: 'C101',
      title: 'Dữ liệu đến muộn',
      level: 'basic'
    }
  ]);

  // Guard requestStatus đã reset nên không ghi response.
  expect(store.courses()).toEqual([]);
  expect(store.requestStatus().phase).toBe('idle');
});
```

Đây là test **quyền ghi state**, không phải cancellation. Nếu hành vi sản phẩm yêu cầu không tiêu tốn network sau Clear, phải sửa implementation để cancel; khi đó test tương ứng cũng khác.

### 18.5. Lưu ý scheduler của test

Ví dụ trên được viết theo luồng đồng bộ thông dụng của `rxMethod` và `HttpTestingController`. Các phiên bản Angular/NgRx, test runner và cấu hình scheduler có thể khác nhau ở thời điểm xử lý Signal/microtask; nếu thấy request chưa xuất hiện ngay sau invocation, dùng cơ chế flush/`whenStable`/fake async phù hợp với **phiên bản thật của dự án**. Không thêm `setTimeout(500)` để ngẫu nhiên chờ cho test qua.

## 19. Kiểm thử input contract, `withFeature` và cách tổ chức type

Custom feature tốt không chỉ có unit test runtime; nó còn phải **bắt sai hợp đồng tại compile time**.

### 19.1. Store đủ `items` hợp lệ

```ts
import {
  signalStore,
  withState
} from '@ngrx/signals';

interface Book {
  readonly id: string;
  readonly title: string;
}

const BooksFixtureStore = signalStore(
  withState(() => ({
    items: [
      { id: 'B1', title: 'NgRx Signals' },
      { id: 'B2', title: 'Angular Reactive Programming' }
    ] as readonly Book[]
  })),

  withTitleFilter<Book>()
);
```

Test:

```ts
it('lọc tiêu đề bằng custom feature', () => {
  TestBed.configureTestingModule({
    providers: [BooksFixtureStore]
  });

  const store = TestBed.inject(BooksFixtureStore);

  expect(store.filteredItems().length).toBe(2);

  store.setFilterTerm('NgRx');

  expect(store.filteredItems().map(item => item.id))
    .toEqual(['B1']);

  store.setFilterTerm('');

  expect(store.filteredItems().length).toBe(2);
});
```

`filteredItems` là computed Signal, không cần một writable array thứ hai. `setFilterTerm` chỉ sửa state đầu vào.

### 19.2. Store không có `items` phải bị từ chối bởi type checker

```ts
// Ví dụ âm tính để dùng trong type test, không build vào app:

// @ts-expect-error: thiếu state "items" theo input contract.
const MissingItemsStore = signalStore(
  withState({ count: 0 }),
  withTitleFilter<Book>()
);
```

Trong một type-test suite, dùng `@ts-expect-error` **chỉ khi đã xác nhận compiler báo lỗi đúng chỗ**; nếu phiên bản API/TypeScript của dự án thay đổi, kiểm tra diagnostics thật thay vì thêm `any` hay giữ một annotation đã không còn hiệu lực.

Không đưa đoạn test âm tính vào file runtime production.

### 19.3. Test `withFeature` với tên nguồn khác `items`

```ts
const SelectionFixtureStore = signalStore(
  withState(() => ({
    courseList: [
      { id: 'C101', title: 'Signals' },
      { id: 'C202', title: 'RxJS' }
    ] as readonly Course[]
  })),

  withFeature(({ courseList }) =>
    withSelection(courseList)
  )
);
```

```ts
it('withFeature dùng Signal courseList của store', () => {
  TestBed.configureTestingModule({
    providers: [SelectionFixtureStore]
  });

  const store = TestBed.inject(SelectionFixtureStore);

  expect(store.selectedItem()).toBeNull();

  store.selectItem('C202');

  expect(store.selectedId()).toBe('C202');
  expect(store.selectedItem()?.title).toBe('RxJS');

  store.selectItem('UNKNOWN');

  // ID không có trong collection không được chấp nhận.
  expect(store.selectedId()).toBe('C202');
});
```

### 19.4. Member names là một phần public API của feature

Với `withTitleFilter`, tên `filterTerm`, `filteredItems`, `setFilterTerm` là **hợp đồng chung**. Nếu một team đổi `setFilterTerm` thành `setQuery`, tất cả consumer liên quan phải được migration có kiểm soát.

Vì thế, khi viết feature, cần cân nhắc:

- Tên có thể dùng ở nhiều domain không?
- Có đụng method đã có ở store không?
- Có thật cần public method không?
- Có nên đặt internal dependency qua private props convention?
- Type signatures có giữ generic type `T` ở computed output không?

Không để implementation detail lọt ra thành API chung chỉ vì dễ export.

### 19.5. Utility type `SignalStoreFeatureType` ở phiên bản có hỗ trợ

Ở các phiên bản NgRx mới có `SignalStoreFeatureType`, ta có thể diễn đạt feature **phụ thuộc toàn bộ output của một feature khác** mà không lặp lại từng state/method/computed type.

Ví dụ độc lập về ý tưởng:

```ts
import { computed } from '@angular/core';
import {
  SignalStoreFeatureType,
  signalStoreFeature,
  type,
  withComputed
} from '@ngrx/signals';

import { withRequestStatus } from './with-request-status';

type RequestStatusFeatureContract =
  SignalStoreFeatureType<typeof withRequestStatus>;

export function withRequestStatusLabel() {
  return signalStoreFeature(
    type<RequestStatusFeatureContract>(),

    withComputed(({ isLoading, requestError }) => ({
      statusLabel: computed(() =>
        isLoading()
          ? 'Đang tải'
          : requestError() ?? 'Sẵn sàng'
      )
    }))
  );
}
```

Ghép **sau** `withRequestStatus()`:

```ts
const LabeledStore = signalStore(
  withRequestStatus(),
  withRequestStatusLabel()
);
```

`SignalStoreFeatureType` là một utility cho cấu trúc đầu vào **được suy ra từ feature factory**; sử dụng đúng phiên bản package đã pin và kiểm tra type inference thực tế. Nếu đang dùng phiên bản cũ chưa có utility này, có thể khai báo contract bằng `type<{ state: ..., props: ..., methods: ... }>()` hoặc chỉ yêu cầu những member thật sự cần thiết.

**Không** đoán rằng một utility mới tồn tại ở mọi phiên bản `@ngrx/signals`. Khi nâng cấp NgRx, chạy type checks và xem breaking changes của release đang dùng.

## 20. Anti-pattern khi trích xuất custom feature

### 20.1. Trùng tên state, computed hoặc method

```ts
signalStore(
  withRequestStatus(),
  withState({ requestStatus: 'idle' })
);
```

Một member tên `requestStatus` vừa được feature cung cấp, vừa bị feature sau định nghĩa lần nữa. Trong dev mode, NgRx có thể đưa cảnh báo/diagnostic về override, nhưng không nên phụ thuộc vào warning runtime: đó là lỗi ownership ngay trong thiết kế.

### 20.2. Trích xuất quá rộng

```ts
function withAllAppBehavior() {
  return signalStoreFeature(
    // HTTP, auth, toast, router, cache, payment,
    // filter, selection, retry... gộp mọi thứ.
  );
}
```

Nếu một màn hình chỉ cần filter nhưng bị khởi tạo cả HTTP và analytics, custom feature đã làm tăng coupling thay vì giảm code trùng. Tách theo **trách nhiệm và vòng đời**, không theo số file muốn giảm.

### 20.3. Giữ mutable state ở module scope

```ts
// SAI nếu muốn mỗi Store instance độc lập:
let currentRequestId = 0;

export function withUnsafeRequestId() {
  // Mọi instance dùng cùng biến currentRequestId.
  return signalStoreFeature(
    // ...
  );
}
```

Một biến toàn cục có thể gây ảnh hưởng giữa store instances hoặc SSR requests. Với sequence ví dụ, đặt `let sequence = 0` **bên trong `withMethods` factory** để owner là instance. Nếu cần IDs duy nhất xuyên các instances, dùng một ID provider cấp scope rõ thay vì vô tình dùng global mutable.

### 20.4. Tạo dependency vòng khi inject chính Store đang được dựng

```ts
// SAI Ý ĐỊNH:
const ExampleStore = signalStore(
  withMethods(() => ({
    // Inject ExampleStore trong quá trình ExampleStore
    // đang được tạo có thể tạo DI cycle.
    // self: inject(ExampleStore)
  }))
);
```

Để dùng state/computed/method trước đó, dựa vào factory parameter của `withMethods` hoặc `withFeature`. Đừng inject chính store type khi nó đang khởi tạo.

### 20.5. Dùng `withHooks(onInit)` để phát request không kiểm soát

Một reusable feature tự gọi GET ngay khi DI khởi tạo có thể gây:

- Request trước khi component thực sự cần dữ liệu.
- HTTP trong unit test không mock API.
- Fetch trùng nếu component cũng gọi search.
- SSR/client double fetch nếu chưa có hydration policy.
- Tải dữ liệu private trước khi xác định session/tenant.

Nếu `autoLoad` là yêu cầu thật, phải nêu explicit contract, inject API đúng scope, cancellation và test lifecycle.

### 20.6. Biến `withComputed` thành nơi viết side effect

```ts
// SAI:
withComputed(({ filterTerm }) => ({
  results: computed(() => {
    api.search(filterTerm()).subscribe();
    return [];
  })
}))
```

Computed Signal nên là phép dẫn xuất **thuần**; subscription HTTP cần `rxMethod`, `resource` hoặc service có owner. Nếu computed bị đánh giá lại, side effect trong nó sẽ có hành vi khó dự đoán.

### 20.7. Patch state từ ngoài store để né method contract

Mặc định SignalStore bảo vệ state khỏi update từ consumer bên ngoài. Không tắt `protectedState` chỉ vì muốn component gọi `patchState(store,{...})` tùy ý. Thiết kế methods tường minh `setFilterTerm`, `startRequest` và `clearResults` để duy trì invariants.

### 20.8. Một trạng thái loading cho mọi operation

Nếu có hai HTTP chạy song song, `isLoading` duy nhất có thể về false khi HTTP A xong trong lúc HTTP B còn chờ. Muốn generic feature xử lý concurrency, phải định nghĩa **per-operation/per-key status**, không chỉ chia sẻ tên method.

### 20.9. Nhầm status guard với cancellation

`resetRequest` làm result cũ không được ghi, **không unsubscribe HTTP**. `switchMap` unsubscribe inner, nhưng không rollback server mutation. Test và tài liệu phải phân biệt.

### 20.10. Cache dữ liệu server vô hạn trong root SignalStore

Tạo Store ở root để dữ liệu sống lâu có thể hữu ích, nhưng không tự có TTL, invalidation, cache key, eviction, SSR isolation hoặc per-user scope. Nếu có nhiều query/ID, cân nhắc query cache/resource chuyên dụng.

### 20.11. Cố tái sử dụng bằng `any` và dynamic key không được type check

```ts
// Anti-pattern: lách type vì muốn reuse với mọi shape.
function withAnything(input: any): any {
  // ...
}
```

Mục tiêu của custom feature là **reuse có type contract**, không phải biến tính đúng thành chuyện kiểm tra runtime trong hàng trăm component. Nếu input source khác tên, có thể dùng `withFeature` để map Signal cụ thể.

### 20.12. Tự chép custom feature vào component khi test khó

Nếu feature chỉ test được bằng browser thao tác nhiều bước, rất có thể nó chứa quá nhiều trách nhiệm. Cố gắng tách state transitions, API port và UI consumer thành những tầng đủ nhỏ để unit/integration test.

## 21. Bài tập thực hành: đóng gói hành vi cho hai SignalStore

Xây ứng dụng Angular standalone có hai màn hình: **Tìm khóa học** và **Tìm học viên**. Hai màn hình dùng chung hành vi **request status**, nhưng dữ liệu, endpoint và component của chúng độc lập.

### 21.1. Dữ kiện thực hành

`CoursesSearchStore`:

- Endpoint giả định: `GET /api/courses?q=<term>`.
- `Course` gồm `id`, `title` và `level`.
- Các query: `angular` và `rxjs`.

`LearnersSearchStore`:

- Endpoint giả định: `GET /api/learners?q=<term>`.
- `Learner` gồm `id` và `displayName`.
- Các query: `an` và `binh`.

Custom feature chung:

- `requestStatus` gồm `phase`, `requestId`, `error`.
- `isLoading`, `hasRequestError`, `requestError` là computed.
- `startRequest`, `succeedRequest`, `failRequest`, `resetRequest` là methods.
- Không có HTTP hoặc DOM logic bên trong `withRequestStatus`.

Dữ liệu mẫu cho Courses:

```json
{
  "angular": [
    { "id": "C101", "title": "Angular Signals", "level": "basic" },
    { "id": "C202", "title": "Angular RxJS", "level": "advanced" }
  ],
  "rxjs": [
    { "id": "C303", "title": "RxJS Operators", "level": "advanced" }
  ]
}
```

Dữ liệu mẫu cho Learners:

```json
{
  "an": [
    { "id": "L101", "displayName": "An" }
  ],
  "binh": [
    { "id": "L202", "displayName": "Bình" },
    { "id": "L303", "displayName": "Bình An" }
  ]
}
```

**Đây là dữ liệu luyện tập, không có API thật được cung cấp.** Dùng `HttpTestingController`/fake API. Không suy từ các tên ví dụ ra thông tin của người dùng thật.

### 21.2. Ca A — sử dụng feature ở hai store độc lập

Khởi tạo hai instances Store trong TestBed:

1. Cả hai status ban đầu `idle`.
2. Gọi `courses.startRequest('c-r1')`.
3. `courses.isLoading()=true`; `learners.isLoading()=false`.
4. Gọi `learners.startRequest('l-r1')` rồi `learners.failRequest('l-r1','HTTP 503')`.

**Kỳ vọng:** lỗi học viên chỉ xuất hiện ở LearnersStore, không lan sang CoursesStore.

### 21.3. Ca B — Course search thành công

Một ca độc lập:

1. Gọi `courses.search('angular')`.
2. HTTP trả C101/C202.
3. `courses.courses().length=2`; `courseCount()=2`.
4. Status chuyển `loading → success`, lỗi null.

**Kỳ vọng:** component đọc trực tiếp Signals, không giữ thêm một `WritableSignal<Course[]>` bản sao.

### 21.4. Ca C — search mới hủy request cũ

Một ca độc lập:

1. Gọi `search('angular')`, HTTP A chưa trả.
2. Gọi `search('rxjs')`.
3. HTTP A bị unsubscribe theo `switchMap`.
4. HTTP B trả C303.
5. Danh sách chỉ có C303 và query hiện hành là `rxjs`.

**Kỳ vọng:** `requestA.cancelled===true` ở HTTP testing backend, nhưng **không** kết luận server production đã rollback request.

### 21.5. Ca D — lỗi và retry cùng query

Một ca độc lập:

1. Gọi `search('angular')`.
2. HTTP trả 503.
3. Status `error` và có message.
4. Gọi lại `search('angular')`.
5. HTTP tiếp theo trả mảng rỗng `[]`.

**Kỳ vọng:** retry **không bị chặn vì query string trùng**; status về `success`, error null, danh sách rỗng hợp lệ.

### 21.6. Ca E — A → B → A và request ID

Một ca độc lập, test trực tiếp `withRequestStatus`:

1. `startRequest('rA1')`.
2. `startRequest('rB2')`.
3. `startRequest('rA3')`.
4. `succeedRequest('rA1')` và `failRequest('rB2','Lỗi cũ')`.
5. `succeedRequest('rA3')`.

**Kỳ vọng:** hai response cũ không đổi status, chỉ `rA3` kết thúc flow. Không kiểm tra bằng query key trùng A; cần **request identity**.

### 21.7. Ca F — custom feature có input contract

Một ca độc lập:

1. Tạo `BooksStore` có `items: readonly Book[]`.
2. Ghép `withTitleFilter<Book>()`.
3. Đặt `filterTerm='NgRx'`.
4. `filteredItems` chỉ chứa book có title phù hợp.
5. Thử tạo store thiếu `items`.

**Kỳ vọng:** store hợp lệ cho kết quả đúng, còn trường hợp thiếu input bị chặn bởi TypeScript trong type-test phù hợp. Không dùng `any`.

### 21.8. Ca G — `withFeature` map từ tên field khác

Một ca độc lập:

1. Store có `courseList`, không có `items`.
2. Ghép `withFeature(({courseList})=>withSelection(courseList))`.
3. Gọi `selectItem('C202')` khi C202 tồn tại.
4. Gọi `selectItem('UNKNOWN')`.

**Kỳ vọng:** selected item là C202, ID lạ bị từ chối, không có mutation object của mảng courseList.

### 21.9. Ca H — lifecycle và provider scope

Một ca độc lập:

1. Component A có `providers:[CoursesSearchStore]`.
2. Component B cũng có `providers:[CoursesSearchStore]`.
3. A tìm `angular`, B tìm `rxjs`.
4. Hủy component A khi GET A còn chờ.
5. Xác minh cleanup theo lifecycle rxMethod/HTTP; B vẫn có state riêng.

**Kỳ vọng:** Store A không tiếp tục cập nhật view đã destroy; Store B không bị reset vì A bị hủy. Nếu dùng HTTP testing, xác định cancellation theo API/scheduler thực tế của phiên bản đang dùng.

### 21.10. Ca I — collision tên feature

Một ca kiến trúc độc lập:

1. Cố ghép `withRequestStatus()` hai lần trong một `signalStore`.
2. Giải thích vì sao `requestStatus`, `isLoading`, `startRequest` collision.
3. Thiết kế lại thành hai operation keys `load`/`save` hoặc một feature tên hóa đúng kiểu.
4. Nêu lý do không sửa bằng `any` hay lờ cảnh báo.

### 21.11. Yêu cầu hiện thực và bàn giao

1. Viết `withRequestStatus()` bằng `signalStoreFeature` với `withState`, `withComputed` và `withMethods`.
2. Bảo đảm state được tạo trong đúng instance context; không có mutable global state.
3. Viết hai domain stores, mỗi store ghép custom feature nhưng có model và API riêng.
4. Chọn operator phù hợp cho GET search, bắt lỗi bên trong HTTP pipeline.
5. Tạo request ID bên ngoài computed, guard success/failure cũ.
6. Viết component đọc Signals, chọn scope DI có chủ đích.
7. Viết `withTitleFilter<T>` có input contract `type<{state:{items:readonly T[]}}>()`.
8. Viết một ví dụ dùng `withFeature` để truyền Signal có tên khác.
9. Viết test state methods độc lập HTTP, test dùng feature ở hai store và test HTTP.
10. Giải thích collision khi lặp feature có cùng tên trong một store.
11. Chỉ rõ phần nào là dữ liệu server có khả năng stale, cần cache/invalidations riêng.
12. Đề xuất cách mở rộng nếu có `load` và `save` chạy song song, không ép vào một boolean loading.

### 21.12. Bảng tự đối chiếu

| Ca | Điều kiện quan trọng | Kết quả cần đạt |
| --- | --- | --- |
| A | Hai store dùng cùng feature | Status độc lập theo store instance |
| B | GET `angular` thành công | C101/C202, count=2, success |
| C | `angular → rxjs` khi A pending | A cancelled ở test, chỉ C303 |
| D | 503 rồi retry `angular` | Error clear, success với `[]` |
| E | `rA1 → rB2 → rA3` | Chỉ rA3 có quyền hoàn tất status |
| F | Feature yêu cầu `items` | Type contract đúng, lọc theo title |
| G | `courseList` truyền qua `withFeature` | Chọn C202, từ chối UNKNOWN |
| H | Hai component providers | State/cleanup độc lập theo instance |
| I | Hai features trùng tên | Không sử dụng override; thiết kế namespace |

**Các ca A–I độc lập.** Không cộng danh sách Course từ Ca B với Ca C; không dùng learner data của Ca A làm dữ liệu cho CourseStore. Mỗi ca cần reset TestBed/store instance hoặc tái tạo state fixture.

## 22. Checklist review custom SignalStore feature

- [ ] Feature giải quyết **một hành vi chung có thể tái sử dụng**, không ôm cả workflow.
- [ ] Dùng `signalStoreFeature` để đóng gói; không nhầm với `signalStore`.
- [ ] Feature có tên trạng thái, computed và methods rõ, nhất quán.
- [ ] Các member có **owner duy nhất** trong store, không collision.
- [ ] Thứ tự ghép bảo đảm dependency được cung cấp trước khi consumer sử dụng.
- [ ] Feature cần input có contract bằng `type<...>()` hoặc thông qua `withFeature`.
- [ ] Không dùng `any`/cast không kiểm soát để bỏ qua lỗi ghép feature.
- [ ] Phép dẫn xuất dùng `withComputed`/`computed`, không lưu bản sao writable.
- [ ] Các methods cập nhật state bất biến qua `patchState`.
- [ ] Giữ mặc định protected state; component không patch trực tiếp state tùy ý.
- [ ] State object/array được khởi tạo theo instance/lifecycle phù hợp.
- [ ] Không dùng biến mutable global để lưu request/sequence private.
- [ ] HTTP được gọi từ method/service có injection context, không từ computed.
- [ ] `rxMethod` có policy rõ cho search/submit/paging; không subscribe lồng.
- [ ] Lỗi HTTP được bắt ở inner, retry còn hoạt động.
- [ ] Request identity/guard ngăn stale results ghi đè status/data.
- [ ] Status một flow không bị dùng để đại diện hai operation song song.
- [ ] `withProps` chỉ khi cần chia sẻ dependency; không làm lộ secrets.
- [ ] `withHooks` không tự gây request ngoài ý định; cleanup đúng scope.
- [ ] Provider root/route/component có chủ ý; state của instance nào thuộc ai.
- [ ] Không mặc định rời route là destroy root Store.
- [ ] HTTP cancellation khác business rollback và khác stale-result guard.
- [ ] Server cache cần TTL/invalidation/key/identity/eviction riêng.
- [ ] Unit test feature không cần API thật; TestBed/HTTP test ở tầng thích hợp.
- [ ] Test feature dùng ở hai stores, result cũ, lỗi/retry và cleanup.
- [ ] Khi nâng version NgRx, kiểm tra API/type signatures theo package đã pin.

## 23. Nguồn và phạm vi phiên bản

Ví dụ dùng các API `signalStore`, `signalStoreFeature`, `withState`, `withComputed`, `withMethods`, `withProps`, `withHooks`, `withFeature`, `patchState`, `rxMethod` và `tapResponse` của hệ NgRx Signals.

Tham khảo API chính thức:

- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store)
- [NgRx — Custom Store Features](https://ngrx.io/guide/signals/signal-store/custom-store-features)
- [NgRx — RxJS Integration](https://ngrx.io/guide/signals/rxjs-integration)
- [NgRx — API Reference](https://ngrx.io/api)

Hệ sinh thái NgRx có các bản phát hành và migration liên tục. Ví dụ tập trung vào API có trong tài liệu NgRx hiện hành; **một dự án cụ thể phải dùng cùng phiên bản package và Angular tương thích**. Đặc biệt, utility `SignalStoreFeatureType` không tồn tại ở mọi phiên bản cũ và các API mới có thể thay đổi yêu cầu type hoặc import. Trước khi copy vào production, đối chiếu dependency đã pin, kiểm tra TypeScript/Angular build và kiểm thử runtime.

Bài không giả định endpoint `/api/courses` hay `/api/learners` có sẵn; chúng là hợp đồng HTTP giả định để thực hành. Kiểm tra nội dung nghiệp vụ chuyên sâu, test build và đánh giá mức phù hợp kiến trúc của dự án thuộc bước kiểm thử/QA tiếp theo.

## Ghi nhớ

- **`signalStoreFeature` đóng gói hành vi để ghép lại trong nhiều `signalStore`**; nó không tự là một store instance hoặc một Global Store reducer.
- **Feature có input contract và output members.** Dùng `type<...>()` khi cần state/method đã có, dùng `withFeature` khi cần truyền member cụ thể trong lúc composition.
- **Thứ tự khai báo rất quan trọng**: feature trước cung cấp thứ mà feature sau đọc. Một tên state/computed/method nên có đúng một owner.
- **`withRequestStatus()` minh họa một custom feature tái sử dụng**: state, computed và methods chia sẻ cùng bất biến, nhưng mỗi store instance có dữ liệu và lifecycle riêng.
- **`withComputed` chỉ dẫn xuất**, còn side effects và HTTP thuộc methods/`rxMethod`, không đặt subscribe trong computed hoặc template.
- **`rxMethod` điều phối subscription/cleanup theo injection context**; `switchMap` hợp lý cho GET mới nhất nhưng không bảo đảm rollback server mutation.
- **Request ID guard và error handling thuộc hợp đồng của workflow**: lỗi HTTP không làm chết search, kết quả cũ không được ghi đè flow mới.
- **`withProps` và `withHooks` có vai trò riêng**: chia sẻ dependency và quản lý lifecycle, không phải bước bắt buộc của mọi custom feature.
- **Feature reuse không đồng nghĩa chia sẻ state hay server cache**: root/route/component providers quyết định scope; TTL/invalidation, identity và security cần thiết kế riêng.
- **Kiểm thử cả type contract, trạng thái, composition, HTTP và lifecycle** để tái sử dụng thực sự có giá trị và không tạo coupling ẩn.
