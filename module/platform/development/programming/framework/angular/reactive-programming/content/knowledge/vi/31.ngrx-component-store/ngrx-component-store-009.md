# Kiểm thử state transition, effect và teardown

Một trang Angular có ô tìm sản phẩm. Người dùng nhập **“signal”**, kết quả HTTP chưa về thì đổi thành **“rxjs”**, bấm **Hủy**, thử lại, sau đó đóng trang. Màn hình có thể đúng khi thao tác bình thường nhưng vẫn gặp ba nhóm lỗi: **state chuyển sai**, **Effect ngừng hoạt động sau lỗi** và **subscription/HTTP không được dọn khi owner bị hủy**.

Với **NgRx ComponentStore**, cả ba rủi ro nằm gần nhau: một store cục bộ sở hữu state, công khai **updater**, **selector** và **effect**. Vì vậy, kiểm thử chỉ gọi một method rồi assert spinner là chưa đủ. Cần kiểm tra **chuỗi trạng thái**, **hành vi bất đồng bộ theo thời gian** và **teardown khi store/component hết vòng đời**.

Bài **“Kiểm thử state transition, effect và teardown”** thuộc chương **NgRx ComponentStore** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung tổ chức trạng thái và luồng sự kiện Angular bằng **Signals, RxJS, NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Bài tập trung vào **ComponentStore ở phạm vi component**; phần đối chiếu NgRx Store/Effects toàn cục và Angular Signals giúp xác định đúng owner, không thay đổi trọng tâm.

Ví dụ xuyên suốt sử dụng **Angular standalone**, **@ngrx/component-store**, **HttpClient**, **RxJS**, **Jasmine** và **HttpTestingController**. Các tên file trong khối mã minh họa cấu trúc feature của một dự án; nội dung học được trình bày trọn vẹn trong Markdown này.

## 1. Kết quả cần đạt

Bạn cần có khả năng:

1. Giải thích vòng đời **ComponentStore** khác với NgRx Store/Effects toàn cục và Angular Signal.
2. Thiết kế state **idle/loading/success/error/canceled** không có boolean mâu thuẫn.
3. Viết updater **thuần, bất biến** và có guard chống response cũ.
4. Kiểm thử các transition theo **state + input → state mới**, gồm cả thao tác không hợp lệ.
5. Kiểm tra selector Observable, selectSignal và view model.
6. Kiểm thử ComponentStore.effect với switchMap, catchError, takeUntil và HttpClient.
7. Phân biệt **replace request**, **explicit cancel**, **teardown khi destroy**, và lỗi HTTP.
8. Chứng minh Effect vẫn nhận trigger mới sau failure/cancel; không complete outer stream.
9. Kiểm tra số GET, TestRequest.cancelled, late outcome, delayed retry/polling và teardown của trigger Observable.
10. Chọn đúng lớp **unit updater**, **integration HTTP**, **component owner** và **virtual-time tests**.

## 2. ComponentStore sở hữu những gì?

Một **ComponentStore<T>** quản lý state thuộc một owner được cấp bằng Angular DI, thường là component hoặc một service scoped. API quan trọng:

| API | Vai trò | Điều cần kiểm thử |
| --- | --- | --- |
| **setState** | Thay toàn bộ state | Snapshot có đầy đủ thuộc tính, không trộn data cũ |
| **patchState** | Cập nhật một phần | Không bỏ field không liên quan |
| **updater** | Chuyển state từ state trước và input | Bất biến, guard, no-op |
| **select** | Observable dẫn xuất dữ liệu | Đúng value/emission và hoàn tất khi destroy |
| **selectSignal** | Angular Signal dẫn xuất | UI render theo state, không tạo state copy sai |
| **state** | Signal phản ánh state trong API hiện đại | Đọc snapshot, không mutate |
| **state$** | Observable của state | Subscription đúng owner |
| **effect** | Kết hợp stream trigger và side effects | Network, error, cancel, retry, teardown |
| **destroy$** | Notifier vòng đời store | Dọn external subscriptions |
| **ngOnDestroy** | Kết thúc store | Không nhận/ghi outcome sau destroy |

**Khác với NgRx Store toàn cục:** ComponentStore không yêu cầu mọi thay đổi thông qua action và reducer global; updater được gọi trực tiếp. **ComponentStore.effect** không phải **createEffect từ @ngrx/effects**: nó xử lý trigger stream và có thể cập nhật local state bằng updater, không bắt buộc phát action.

**Giống nhau:** vẫn cần RxJS concurrency phù hợp, không để một HTTP error làm chết luồng trigger, không mutate state và phải ngăn response cũ ghi đè dữ liệu hiện hành.

### 2.1. Đường dữ liệu

~~~text
Angular component
  |
  +--> store.search(query) -----------+
  |                                   |
  +--> store.cancel()                 v
  |                            ComponentStore.effect
  |                                   |
  |                   +---------------+---------------+
  |                   |                               |
  |               started updater                HTTP GET
  |                   |                          /     \
  |                   |                      success   error
  |                   |                          \     /
  |                   +----------------------> updater
  |                                              |
  +<--- selectSignal / select --------------------+
        |
        v
      Angular template

Destroy owner component
   -> ComponentStore.ngOnDestroy
   -> unsubscribe effect subscriptions
   -> pending HTTP teardown
~~~

Giá trị được HttpClient trả về không tự quyết định được hiển thị: **updater** còn phải xác nhận nó thuộc **lượt request đang hoạt động**.

## 3. State transition và các bất biến

Không nên quản loading bằng hai biến độc lập **isLoading** và **hasError** khi chúng có thể cùng true. Ta dùng các nhánh:

| Status | Dữ liệu UI | Điều kiện vào | Lệnh hợp lệ |
| --- | --- | --- | --- |
| **idle** | Chưa có kết quả | Khởi tạo/reset | Search |
| **loading** | Đang chờ, xóa data cũ theo policy | Bắt đầu request | Success, failure, cancel, replace |
| **success** | Kết quả, kể cả mảng rỗng | HTTP kết thúc hợp lệ | Search lại, reset |
| **error** | Thông báo an toàn | HTTP thất bại | Search/retry, reset |
| **canceled** | Không còn pending | Người dùng cancel | Search lại, reset |

**Success với items = []** là kết quả thành công nhưng rỗng, không phải lỗi mạng. Ứng dụng muốn giữ snapshot cũ lúc refresh có thể thêm nhánh **refreshing**, nhưng phải xác định dữ liệu nào đang stale.

### 3.1. Bất biến được kiểm tra sau mọi transition

- **S1:** status = loading thì active khác null.
- **S2:** status khác loading thì active = null.
- **S3:** status = error thì error khác null và chứa thông điệp an toàn.
- **S4:** status khác error thì error = null.
- **S5:** status = idle/canceled/loading/error thì items = [].
- **S6:** Chỉ success mới có thể cung cấp items cho template.
- **S7:** Outcome cũ không làm thay state sau cancel, replace hoặc complete.
- **S8:** Updater không mutate object/array của snapshot trước.

### 3.2. Request identity

~~~text
query = "rxjs"        // Bộ lọc của user
requestId = 12        // Lượt thứ 12 trong store instance
~~~

**Query không đủ làm identity**, vì user có thể tìm lại “rxjs” lần thứ hai và response lượt thứ nhất đến sau. Mỗi trigger search cần một **requestId mới**, kể cả cùng query. Counter trong ví dụ chỉ duy nhất trong một ComponentStore instance, không phải correlation ID toàn hệ thống.

## 4. Model, state và HTTP boundary

### 4.1. Domain type

~~~typescript
// search.models.ts
export interface ProductSummary {
  readonly id: string;
  readonly name: string;
  readonly priceCents: number;
}

export interface SearchRequest {
  readonly query: string;
  readonly requestId: number;
}

export type SearchFailureCode =
  | 'NETWORK'
  | 'UNAUTHORIZED'
  | 'SERVER'
  | 'UNKNOWN';

export interface SearchFailure {
  readonly code: SearchFailureCode;
  readonly message: string;
}
~~~

### 4.2. State union

~~~typescript
// search.state.ts
import type {
  ProductSummary,
  SearchFailure,
  SearchRequest,
} from './search.models';

export type SearchState =
  | {
      status: 'idle';
      query: string;
      items: readonly [];
      error: null;
      active: null;
    }
  | {
      status: 'loading';
      query: string;
      items: readonly [];
      error: null;
      active: SearchRequest;
    }
  | {
      status: 'success';
      query: string;
      items: readonly ProductSummary[];
      error: null;
      active: null;
    }
  | {
      status: 'error';
      query: string;
      items: readonly [];
      error: SearchFailure;
      active: null;
    }
  | {
      status: 'canceled';
      query: string;
      items: readonly [];
      error: null;
      active: null;
    };

export const INITIAL_SEARCH_STATE: SearchState = {
  status: 'idle',
  query: '',
  items: [],
  error: null,
  active: null,
};
~~~

**readonly []** là tuple rỗng dùng để biểu diễn state không-success không chứa Product. Dự án thực có thể dùng interface với readonly ProductSummary[] chung cho các status rồi dùng unit tests kiểm tra tính nhất quán; union ở đây khiến nhiều trạng thái sai bị TypeScript từ chối từ đầu.

### 4.3. HTTP service và error mapping

~~~typescript
// search.api.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';

import type {
  ProductSummary,
  SearchFailure,
} from './search.models';

@Injectable({ providedIn: 'root' })
export class ProductSearchApi {
  private readonly http = inject(HttpClient);

  search(query: string) {
    return this.http.get<readonly ProductSummary[]>(
      '/api/products/search',
      { params: { q: query } },
    );
  }
}

export function normalizeSearchError(
  error: unknown,
): SearchFailure {
  if (!(error instanceof HttpErrorResponse)) {
    return {
      code: 'UNKNOWN',
      message: 'Không thể tải kết quả tìm kiếm.',
    };
  }

  if (error.status === 0) {
    return {
      code: 'NETWORK',
      message: 'Không thể kết nối. Hãy thử lại.',
    };
  }

  if (error.status === 401) {
    return {
      code: 'UNAUTHORIZED',
      message: 'Phiên đăng nhập không còn hợp lệ.',
    };
  }

  if (error.status >= 500) {
    return {
      code: 'SERVER',
      message: 'Hệ thống đang tạm thời gặp sự cố.',
    };
  }

  return {
    code: 'UNKNOWN',
    message: 'Không thể hoàn tất tìm kiếm.',
  };
}
~~~

**HttpClient GET trả cold Observable** trong cách sử dụng thông thường: method search chưa gửi HTTP nếu chưa có subscription. ComponentStore.effect tự quản subscription cho effect stream trong vòng đời store; switchMap quản inner GET theo trigger.

**Không đưa HttpErrorResponse thô vào SearchState** vì URL, response body hoặc header có thể không thích hợp cho UI/log. **TypeScript generic của HttpClient không phải runtime JSON validator**; với endpoint cần bảo đảm schema, đặt validator ở data boundary.

## 5. Bảng chuyển trạng thái trước khi viết updater

R1 = {query:"signal", requestId:1}; R2 = {query:"rxjs", requestId:2}:

| State trước | Input | State sau | Vì sao |
| --- | --- | --- | --- |
| idle | Started(R1) | loading R1 | active=R1 |
| loading R1 | Succeeded(R1,[A]) | success([A]) | active=null |
| loading R1 | Failed(R1,NETWORK) | error | active=null |
| loading R1 | Canceled(1) | canceled | Không phải lỗi HTTP |
| loading R1 | Started(R2) | loading R2 | R1 bị thay |
| loading R2 | Succeeded(R1,[A]) | **không đổi** | Stale outcome |
| success([A]) | Canceled(1) | **không đổi** | Request đã kết thúc |
| error | Started(R2) | loading R2 | Xóa error cũ |
| canceled | Started(R2) | loading R2 | Được thử lại |
| bất kỳ | Reset | idle | Reset dữ liệu |
| idle | Succeeded(R1,[A]) | **không đổi** | Không có pending owner |

**Status loading chỉ được kết thúc bởi requestId hiện hành**. Guard vẫn cần dù effect sử dụng switchMap, vì một SDK/Promise khác có thể phát outcome trễ.

## 6. Scope provider quyết định thời điểm teardown

Không đặt một ComponentStore của widget vào root rồi kỳ vọng nó tự hủy khi widget biến mất.

~~~typescript
// search-panel.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { provideComponentStore } from '@ngrx/component-store';

import { ProductSearchStore } from './search.store';

@Component({
  standalone: true,
  selector: 'app-product-search',
  providers: [provideComponentStore(ProductSearchStore)],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './search-panel.html',
})
export class SearchPanelComponent {
  readonly store = inject(ProductSearchStore);

  search(text: string): void {
    this.store.search(text);
  }

  cancel(): void {
    this.store.cancel();
  }
}
~~~

**provideComponentStore** là cách cung cấp thích hợp khi có hook **OnStoreInit/OnStateInit**. Một provider class thông thường có thể đủ khi không dùng hook, nhưng cần giữ owner thực tế tại phạm vi widget nếu state của widget là cục bộ.

~~~text
Tạo SearchPanelComponent
    -> Injector tạo ProductSearchStore
    -> super(initialState) khởi tạo state
    -> ComponentStore.effect đăng ký pipeline
    -> lifecycle hooks nếu có
    -> search/cancel/refresh
Destroy SearchPanelComponent
    -> DI destroy store
    -> ComponentStore.ngOnDestroy
    -> effect subscriptions unsubscribed
    -> GET pending được teardown
~~~

**Router NavigationStart không đồng nghĩa fixture/component destroy**: navigation có thể bị từ chối, redirect, hoặc route được reuse. Test teardown đúng cần destroy component fixture hoặc injector thật.

### Hai panel độc lập

Hai panel tồn tại đồng thời nên có hai **ComponentStore instances** nếu hai search độc lập. Cung cấp tại root sẽ khiến panel A và B chia sẻ query/status/effect. Test isolation giữa hai instance là một test riêng, không thay bằng reset một store.


## 7. ComponentStore hoàn chỉnh: updater, Effect và hủy có chủ đích

Đây là code chính mà các phần kiểm thử sẽ dùng lại. Store cung cấp ba nhóm method: **updater để chuyển state**, **effect để gọi HTTP** và **command để điều phối cancel/reset**.

~~~typescript
// search.store.ts
import { Injectable, inject } from '@angular/core';
import { ComponentStore } from '@ngrx/component-store';
import {
  EMPTY,
  Subject,
  catchError,
  defer,
  filter,
  map,
  switchMap,
  takeUntil,
  tap,
} from 'rxjs';

import {
  ProductSearchApi,
  normalizeSearchError,
} from './search.api';
import type {
  ProductSummary,
  SearchFailure,
  SearchRequest,
} from './search.models';
import type { SearchState } from './search.state';
import { INITIAL_SEARCH_STATE } from './search.state';

@Injectable()
export class ProductSearchStore extends ComponentStore<SearchState> {
  private readonly api = inject(ProductSearchApi);
  private readonly cancelRequest$ = new Subject<number>();
  private sequence = 0;

  constructor() {
    // Khởi tạo state một lần cho mỗi store instance.
    super({ ...INITIAL_SEARCH_STATE, items: [] });
  }

  readonly started = this.updater((
    _state,
    request: SearchRequest,
  ): SearchState => ({
    status: 'loading',
    query: request.query,
    items: [],
    error: null,
    active: request,
  }));

  readonly succeeded = this.updater((
    state,
    payload: {
      request: SearchRequest;
      items: readonly ProductSummary[];
    },
  ): SearchState => {
    if (
      state.status !== 'loading' ||
      state.active.requestId !== payload.request.requestId ||
      state.active.query !== payload.request.query
    ) {
      return state;
    }

    return {
      status: 'success',
      query: state.query,
      items: [...payload.items],
      error: null,
      active: null,
    };
  });

  readonly failed = this.updater((
    state,
    payload: {
      request: SearchRequest;
      failure: SearchFailure;
    },
  ): SearchState => {
    if (
      state.status !== 'loading' ||
      state.active.requestId !== payload.request.requestId ||
      state.active.query !== payload.request.query
    ) {
      return state;
    }

    return {
      status: 'error',
      query: state.query,
      items: [],
      error: payload.failure,
      active: null,
    };
  });

  readonly canceled = this.updater((
    state,
    requestId: number,
  ): SearchState => {
    if (
      state.status !== 'loading' ||
      state.active.requestId !== requestId
    ) {
      return state;
    }

    return {
      status: 'canceled',
      query: state.query,
      items: [],
      error: null,
      active: null,
    };
  });

  readonly resetState = this.updater(
    (_state): SearchState => ({
      ...INITIAL_SEARCH_STATE,
      items: [],
    }),
  );

  readonly search = this.effect<string>((query$) =>
    query$.pipe(
      // Mỗi trigger, kể cả cùng query, tạo requestId mới.
      map((rawQuery): SearchRequest => ({
        query: rawQuery.trim(),
        requestId: ++this.sequence,
      })),

      tap((request) => this.started(request)),

      // Một search panel chỉ hiển thị query mới nhất.
      switchMap((request) =>
        defer(() => this.api.search(request.query)).pipe(
          tap((items) => {
            this.succeeded({ request, items });
          }),

          // Bắt lỗi trong INNER để outer effect tiếp tục sống.
          catchError((error: unknown) => {
            this.failed({
              request,
              failure: normalizeSearchError(error),
            });

            return EMPTY;
          }),

          // Hủy đúng HTTP của request được người dùng chọn hủy.
          takeUntil(
            this.cancelRequest$.pipe(
              filter((id) => id === request.requestId),
            ),
          ),
        ),
      ),
    ),
  );

  cancel(): void {
    const active = this.state().active;
    if (!active) return;

    // Cập nhật state trước, để late outcome bị guard từ chối.
    this.canceled(active.requestId);
    this.cancelRequest$.next(active.requestId);
  }

  reset(): void {
    const active = this.state().active;

    this.resetState();

    if (active) {
      this.cancelRequest$.next(active.requestId);
    }
  }

  readonly status$ = this.select((state) => state.status);

  readonly status = this.selectSignal(
    (state) => state.status,
  );

  readonly view = this.selectSignal((state) => ({
    status: state.status,
    query: state.query,
    items: state.status === 'success' ? state.items : [],
    error: state.status === 'error'
      ? state.error.message
      : null,
    isLoading: state.status === 'loading',
    isEmpty:
      state.status === 'success' &&
      state.items.length === 0,
  }));

  override ngOnDestroy(): void {
    // ComponentStore dọn effect/state subscriptions.
    super.ngOnDestroy();

    // Hoàn tất Subject nội bộ để release subscriber còn sót.
    this.cancelRequest$.complete();
  }
}
~~~

### 7.1. Vì sao started nằm trước switchMap?

Khi trigger B đến, updater **started(B)** chạy trước khi switchMap unsubscribe inner A. Nếu A có một **finalize** chạy do unsubscribe, **finalize đó không được mù quáng đặt loading=false**, vì sẽ làm mất spinner của B. Ví dụ tránh mọi state update trong finalize; các transition chỉ được thực hiện bởi updater có requestId guard.

Nếu cần quản **in-flight metric**, finalize có thể báo telemetry an toàn nhưng không đồng nghĩa success hoặc error. Một biến thể phức tạp hơn có thể dùng switchMap kết hợp một command event chứa requestId; bất biến vẫn là **chỉ current request được sửa state**.

### 7.2. Vì sao defer được dùng trước HTTP?

Trong phần lớn trường hợp, **api.search** trả cold Observable. **defer** bảo đảm việc tạo Observable diễn ra tại subscription của inner và biến cả lỗi đồng bộ lúc gọi factory thành error notification để **catchError ở inner** xử lý. Nếu bỏ defer, exception đồng bộ ở lúc gọi một SDK không đúng hợp đồng Observable có thể làm chuỗi effect kết thúc ngoài ý muốn.

### 7.3. Vì sao canceled/reset là command riêng?

**canceled(requestId)** chỉ sửa state. **cancel()** làm cả hai việc:

1. Chuyển status sang canceled, active=null.
2. Phát vào cancelRequest$ để **takeUntil** unsubscribe inner HTTP.

**reset()** đặt state về idle rồi hủy request cũ nếu đang pending. Nếu test chỉ gọi updater canceled trực tiếp, nó chỉ kiểm tra state, **không chứng minh HTTP đã dừng**. Vì vậy phải test command và Effect như hai mức khác nhau.

### 7.4. Vì sao vẫn cần guard dù đã switchMap?

switchMap xử lý dữ liệu đến từ Observable mà nó trực tiếp quản lý, nhưng một callback cũ có thể được tạo từ nguồn không hợp tác hủy, hoặc một method **succeeded** có thể được gọi từ nơi khác. Nếu không có requestId guard, một outcome cũ có thể ghi đè B. Guard trong updater bảo vệ state ngay tại boundary cuối cùng.

### 7.5. Giới hạn của counter

**sequence** tăng trong một ProductSearchStore instance. Khi component destroy rồi được tạo lại, counter có thể bắt đầu từ 1. Do state cục bộ cũng được tạo mới và Effect cũ bị dọn, phạm vi đó hợp lý cho ví dụ. Nếu kết quả còn được chia sẻ sang global Store/cache hay giữa các tab, phải có **scope/generation** đủ rộng; không coi requestId=1 là duy nhất toàn hệ thống.

## 8. Vòng đời Effect: outer và inner không giống nhau

**ComponentStore.effect** đăng ký một pipeline tồn tại trong vòng đời store. Mỗi lần gọi store.search(query), giá trị được đẩy vào **origin stream**; không phải mỗi lần gọi lại tạo và đăng ký một Effect class mới.

~~~text
ProductSearchStore sống
       |
       +-- Origin stream: search("signal")
       |        |
       |        +-- Inner HTTP A
       |
       +-- Origin stream: search("rxjs")
       |        |
       |        +-- switchMap unsubscribe A
       |        +-- Inner HTTP B
       |
       +-- cancel()
       |        |
       |        +-- takeUntil unsubscribe B
       |        +-- Origin stream VẪN sống
       |
       +-- search("ngrx")
       |        |
       |        +-- Inner HTTP C
       |
       +-- ngOnDestroy()
                |
                +-- Effect subscription và inner C unsubscribe
~~~

### 8.1. Không đặt takeUntil(cancel) ở cấp outer

Sai khi muốn hủy một HTTP nhưng vẫn cho store tải tiếp:

~~~typescript
// PHẢN VÍ DỤ: đừng áp mẫu này vào effect chính.
readonly badSearch = this.effect<string>((query$) =>
  query$.pipe(
    switchMap((q) => this.api.search(q)),
    takeUntil(this.cancelRequest$),
  ),
);
~~~

Khi một Cancel phát giá trị, **toàn bộ outer effect pipeline hoàn tất**; những trigger sau có thể không được xử lý như mong đợi. Chỉ nên dùng một notifier hủy toàn effect nếu chính owner đã kết thúc và pipeline không còn cần nhận sự kiện.

Đúng trong trường hợp bài:

~~~typescript
readonly goodSearch = this.effect<string>((query$) =>
  query$.pipe(
    switchMap((q) =>
      this.api.search(q).pipe(
        takeUntil(this.cancelAllForDemo$),
      ),
    ),
  ),
);
~~~

Đoạn **goodSearch** chỉ minh họa vị trí operator trong class giả định đã có cancelAllForDemo$; **không thêm cả badSearch/goodSearch vào ProductSearchStore thật**. Store chính dùng notifier **lọc theo requestId**.

### 8.2. Error phải được catch bên trong inner

Nếu catchError chỉ nằm ngoài cùng rồi trả EMPTY, outer stream thường **complete sau lần lỗi đầu**. Bài test **HTTP 500 → search lần nữa** là cách nhanh để phát hiện vấn đề này.

### 8.3. Unsubscribe không phải server rollback

Với **HTTP GET**, hủy thường giúp giảm công việc không cần thiết và ngăn kết quả cũ xuất hiện. Với **POST thanh toán/lưu dữ liệu**, unsubscribe ở client không bảo đảm server chưa nhận hoặc chưa commit. Những thao tác ghi cần idempotency, xác nhận trạng thái và reconciliation; không tự dùng switchMap latest-wins như search.

## 9. Selector Observable và Signal: cùng state, khác cách tiêu thụ

Hai cách quan sát sau đều hợp lệ:

~~~typescript
// Trong ProductSearchStore đã có:
readonly status$ = this.select((state) => state.status);

readonly status = this.selectSignal(
  (state) => state.status,
);
~~~

**status$** là Observable phù hợp với RxJS composition và subscription test. **status** là Angular Signal phù hợp với template OnPush và computed dẫn xuất.

**Tránh copy state sang một WritableSignal thứ hai** rồi đồng bộ thủ công: sẽ có hai nơi cùng sở hữu status/items, khó xác định khi nào reset/error đã được áp dụng.

### 9.1. Angular component đọc Signal

~~~html
<section>
  <label>
    Từ khóa
    <input #keyword type="search" />
  </label>

  <button type="button" (click)="search(keyword.value)">
    Tìm kiếm
  </button>
  <button type="button" (click)="cancel()">
    Hủy
  </button>

  @let vm = store.view();

  @switch (vm.status) {
    @case ('idle') {
      <p>Nhập từ khóa để bắt đầu.</p>
    }
    @case ('loading') {
      <p role="status">Đang tìm kiếm...</p>
    }
    @case ('canceled') {
      <p role="status">Đã hủy yêu cầu.</p>
    }
    @case ('error') {
      <p role="alert">{{ vm.error }}</p>
    }
    @case ('success') {
      @if (vm.isEmpty) {
        <p>Không có sản phẩm phù hợp.</p>
      } @else {
        <ul>
          @for (item of vm.items; track item.id) {
            <li>{{ item.name }}</li>
          }
        </ul>
      }
    }
  }
</section>
~~~

### 9.2. Observable selector không nhất thiết phát một lần cho mỗi assignment

Một selector Observable có thể dùng distinct behavior, batching/debounce theo cấu hình và phiên bản; **đừng viết test giả định mỗi lời gọi patchState đều khiến mọi selector phát ngay một emission**. Test thứ tự/giá trị thực khi đó là yêu cầu, hoặc dùng state snapshot để kiểm tra transition. Nếu dùng debounce selector, phải kiểm soát scheduler/Angular change detection trong test.

### 9.3. Thay đổi reference, không sửa array cũ

~~~typescript
// SAI: thay đổi dữ liệu dưới cùng reference.
const current = store.state();
(current.items as ProductSummary[]).push(newProduct);

// ĐÚNG: dùng updater trả state + array mới,
// trong nhánh status phù hợp với domain.
~~~

TypeScript readonly không chặn mọi mutation runtime. Khi test, có thể deep-freeze snapshot và khẳng định updater không sửa dữ liệu cũ.

## 10. setState, patchState và updater: khác biệt kiểm thử

**setState** thay toàn bộ state. **patchState** cập nhật một số field, phù hợp trạng thái đơn giản. **updater** thể hiện transition có điều kiện và các bất biến.

~~~typescript
// Trong một store khác có state đơn giản:
type CounterState = { count: number; label: string };

// setState cần đưa toàn bộ CounterState.
store.setState({ count: 0, label: 'Bắt đầu' });

// patchState thay chỉ count, giữ label.
store.patchState({ count: 1 });

// updater nhận state cũ và có thể thêm guard.
readonly increment = this.updater((s: CounterState) => ({
  ...s,
  count: s.count + 1,
}));
~~~

**Đây là ví dụ độc lập**, không phải code thêm vào ProductSearchStore. Với union SearchState, việc dùng patchState tùy tiện (chỉ sửa status sang error mà quên active/error/items) có thể phá tính nhất quán. Vì vậy, ví dụ search dùng updater trả một **SearchState đầy đủ**.

### 10.1. Những transition cần thêm guard

| Input | Guard | Nếu guard sai |
| --- | --- | --- |
| Succeeded(req) | status loading và active.req trùng | Stale success có thể ghi đè |
| Failed(req) | Tương tự | Error cũ có thể che dữ liệu mới |
| Canceled(reqId) | Chỉ đúng active.requestId | Cancel cũ hủy lượt mới |
| Reset | Không cần guard | Luôn về idle |
| Started(req) | Có query và ID mới do Effect cấp | Nếu caller sai, có thể duplicate/empty query |

**Started** trong ví dụ tin query đã được normalize và requestId do Effect cấp. Với query nhạy cảm hoặc input ngoài UI, nên validate tại boundary. Đừng kiểm tra thành công HTTP bằng cách giả định mọi response có Product.id hợp lệ nếu chưa xác thực dữ liệu.


## 11. Bộ công cụ kiểm thử: xác định điều muốn chứng minh

Không phải mọi kiểm thử ComponentStore đều cần Angular TestBed hoặc HTTP.

| Mức test | Đối tượng | Chứng minh được | Chưa chứng minh |
| --- | --- | --- | --- |
| **Pure transition** | Updater + state snapshot | Giá trị, guard, bất biến | HttpClient thực sự unsubscribe |
| **Selector** | select, selectSignal | Dữ liệu dẫn xuất và emissions | Backend trả đúng schema |
| **Effect isolated** | Trigger + mock API Observable | switchMap, catchError, next trigger | Angular HTTP backend teardown |
| **HTTP integration** | TestBed + HttpTestingController | URL, request count, abort, success/error | Server đã rollback |
| **Component fixture** | Provider scope + destroy fixture | ComponentStore ngOnDestroy và subscriptions | Router guard/navigation mọi trường hợp |
| **Virtual time** | TestScheduler | debounce, delay, retry, polling theo frame | Angular DI lifetime |
| **Router harness** | Route component thực | Param change, reuse, navigation | Production server behavior |

**Đặt các assertions gần boundary phù hợp.** Một updater test không chứng minh Effect đã dừng HTTP; một HTTP test với TestRequest.cancelled=true không chứng minh state đã về canceled.

## 12. Helper kiểm thử mọi bất biến của SearchState

Unit test không chỉ assert status; dùng một helper bắt những state mâu thuẫn. Dù kiểu union đã ngăn nhiều lỗi khi compile, runtime data/hydration hoặc cast không đúng vẫn có thể tạo state sai.

~~~typescript
// search.assertions.spec-helper.ts
import type { SearchState } from './search.state';

export function assertSearchState(
  state: SearchState,
): void {
  if (state.status === 'loading') {
    expect(state.active).not.toBeNull();
    expect(state.active.query).toBe(state.query);
    expect(Number.isInteger(state.active.requestId)).toBeTrue();
    expect(state.active.requestId).toBeGreaterThan(0);
  } else {
    expect(state.active).toBeNull();
  }

  if (state.status === 'error') {
    expect(state.error).not.toBeNull();
    expect(state.error.message.trim().length)
      .toBeGreaterThan(0);
  } else {
    expect(state.error).toBeNull();
  }

  if (state.status !== 'success') {
    expect(state.items).toEqual([]);
  }

  if (state.status === 'success') {
    for (const item of state.items) {
      expect(item.id.length).toBeGreaterThan(0);
    }
  }
}
~~~

**Quan trọng:** API boundary của ví dụ nhận ProductSummary theo TypeScript nhưng chưa có runtime validator, nên assertion này **phát hiện malformed item khi test**, không có nghĩa production tự chặn được response malformed. Có thể tích hợp schema validation vào ProductSearchApi nếu cần.

### 12.1. Assert sau mỗi chuyển trạng thái

~~~typescript
const snapshot1 = store.state();
assertSearchState(snapshot1);

store.started({ query: 'signal', requestId: 1 });

const snapshot2 = store.state();
assertSearchState(snapshot2);
expect(snapshot2.status).toBe('loading');
~~~

Cách này bắt lỗi **tạm thời** (ví dụ active=null khi loading) mà một action Reset sau đó có thể che đi nếu chỉ kiểm tra state cuối.

## 13. Unit test updater với TestBed và API mock

Vì ProductSearchStore inject ProductSearchApi, ta tạo một store thật trong TestBed nhưng **không kích hoạt Effect search** khi kiểm thử updater. API mock không cần có response.

### 13.1. Thiết lập

~~~typescript
// search.updaters.spec.ts
import { TestBed } from '@angular/core/testing';
import { ProductSearchStore } from './search.store';
import { ProductSearchApi } from './search.api';
import { assertSearchState } from './search.assertions.spec-helper';

describe('ProductSearchStore: updaters', () => {
  let store: ProductSearchStore;

  beforeEach(() => {
    const apiSpy = jasmine.createSpyObj<ProductSearchApi>(
      'ProductSearchApi',
      ['search'],
    );

    TestBed.configureTestingModule({
      providers: [
        ProductSearchStore,
        { provide: ProductSearchApi, useValue: apiSpy },
      ],
    });

    store = TestBed.inject(ProductSearchStore);
  });

  // Các test sau là các ca độc lập.
});
~~~

Ở đây cung cấp ProductSearchStore trực tiếp để thử method; không dùng **provideComponentStore** vì chưa có lifecycle hooks. Trong test fixture chuyên về owner teardown ở phần sau, provider được đặt **trực tiếp tại component**.

### 13.2. Khởi tạo và Started

~~~typescript
it('bắt đầu ở idle và chuyển sang loading', () => {
  const initial = store.state();

  assertSearchState(initial);
  expect(initial.status).toBe('idle');
  expect(initial.query).toBe('');

  store.started({
    query: 'signal',
    requestId: 1,
  });

  const next = store.state();

  assertSearchState(next);
  expect(next.status).toBe('loading');
  expect(next.query).toBe('signal');

  if (next.status === 'loading') {
    expect(next.active.requestId).toBe(1);
  }

  // Không mutate snapshot ban đầu.
  expect(initial.status).toBe('idle');
});
~~~

### 13.3. Loading → Success có data

~~~typescript
it('success hợp lệ lưu bản sao array và xóa active', () => {
  const request = { query: 'signal', requestId: 3 };
  const items = [
    { id: 'P-1', name: 'Signals', priceCents: 900 },
  ];

  store.started(request);
  const before = store.state();

  store.succeeded({ request, items });

  const after = store.state();

  assertSearchState(after);
  expect(after.status).toBe('success');

  if (after.status === 'success') {
    expect(after.items).toEqual(items);
    expect(after.items).not.toBe(items);
  }

  expect(after).not.toBe(before);
  expect(before.status).toBe('loading');
});
~~~

**Tại sao copy array?** Một producer khác vẫn giữ biến items rồi push thêm Product sau dispatch; state đã cập nhật không nên tự thay đổi khi không có updater chạy. Nếu DTO nested objects có thể mutate, cần ownership và freeze/clone phù hợp sâu hơn; spread array chỉ là **shallow copy**.

### 13.4. Loading → Success rỗng

~~~typescript
it('mảng rỗng là success, không phải error', () => {
  const request = { query: 'not-found', requestId: 4 };

  store.started(request);
  store.succeeded({ request, items: [] });

  const state = store.state();

  assertSearchState(state);
  expect(state.status).toBe('success');

  if (state.status === 'success') {
    expect(state.items).toEqual([]);
  }

  expect(store.view().isEmpty).toBeTrue();
});
~~~

### 13.5. Loading → Error và retry

~~~typescript
it('lỗi lưu safe message, retry xóa error cũ', () => {
  const first = { query: 'rxjs', requestId: 5 };

  store.started(first);

  store.failed({
    request: first,
    failure: {
      code: 'SERVER',
      message: 'Máy chủ đang tạm thời gặp sự cố.',
    },
  });

  const failed = store.state();

  assertSearchState(failed);
  expect(failed.status).toBe('error');

  if (failed.status === 'error') {
    expect(failed.error.code).toBe('SERVER');
  }

  store.started({ query: 'rxjs', requestId: 6 });

  const retrying = store.state();

  assertSearchState(retrying);
  expect(retrying.status).toBe('loading');
  expect(retrying.error).toBeNull();
  expect(retrying.items).toEqual([]);
});
~~~

### 13.6. Cancel hợp lệ, cancel muộn và reset

~~~typescript
it('Cancel đúng ID rồi reset không tạo error', () => {
  const request = { query: 'signal', requestId: 7 };

  store.started(request);
  store.canceled(7);

  const canceled = store.state();

  assertSearchState(canceled);
  expect(canceled.status).toBe('canceled');

  // Outcome tới sau cancel không còn quyền ghi.
  store.succeeded({
    request,
    items: [
      { id: 'LATE', name: 'Stale', priceCents: 100 },
    ],
  });

  expect(store.state()).toBe(canceled);

  store.resetState();

  assertSearchState(store.state());
  expect(store.state().status).toBe('idle');
});
~~~

Đây là unit test cho **updater canceled**, chưa test **store.cancel()** có phát notifier và teardown HTTP. Việc cancel actual request thuộc bài test integration.

## 14. Race tests: requestId và reference bất biến

### 14.1. A bị thay bằng B, response A phải bị bỏ

~~~typescript
it('stale success của A không ghi đè B', () => {
  const A = { query: 'signal', requestId: 10 };
  const B = { query: 'rxjs', requestId: 11 };

  store.started(A);
  store.started(B);

  const loadingB = store.state();

  store.succeeded({
    request: A,
    items: [
      { id: 'OLD', name: 'Old', priceCents: 10 },
    ],
  });

  expect(store.state()).toBe(loadingB);
  expect(store.state().status).toBe('loading');

  store.succeeded({
    request: B,
    items: [
      { id: 'NEW', name: 'New', priceCents: 20 },
    ],
  });

  const next = store.state();

  assertSearchState(next);
  expect(next.status).toBe('success');

  if (next.status === 'success') {
    expect(next.items[0].id).toBe('NEW');
  }
});
~~~

### 14.2. Query giống nhau nhưng requestId khác

~~~typescript
it('retry cùng query vẫn từ chối response lượt cũ', () => {
  const R1 = { query: 'rxjs', requestId: 21 };
  const R2 = { query: 'rxjs', requestId: 22 };

  store.started(R1);
  store.started(R2);

  const pending = store.state();

  store.failed({
    request: R1,
    failure: {
      code: 'NETWORK',
      message: 'Lỗi cũ không được hiện.',
    },
  });

  expect(store.state()).toBe(pending);

  store.succeeded({
    request: R2,
    items: [],
  });

  expect(store.state().status).toBe('success');
});
~~~

**Test này sẽ fail nếu updater chỉ so query**. Đây là một trong các lỗi dễ bỏ qua nhất khi implement search/retry.

### 14.3. Cancel của A không hủy state của B

~~~typescript
it('Cancel cũ không đánh dấu B là canceled', () => {
  const A = { query: 'signal', requestId: 30 };
  const B = { query: 'signal', requestId: 31 };

  store.started(A);
  store.started(B);

  const stateB = store.state();

  store.canceled(A.requestId);

  expect(store.state()).toBe(stateB);
  expect(store.state().status).toBe('loading');
});
~~~

### 14.4. Error đến sau Success

~~~typescript
it('không nhận second terminal outcome', () => {
  const request = { query: 'angular', requestId: 40 };

  store.started(request);
  store.succeeded({ request, items: [] });

  const success = store.state();

  store.failed({
    request,
    failure: {
      code: 'SERVER',
      message: 'Lỗi muộn.',
    },
  });

  expect(store.state()).toBe(success);
});
~~~

Một request không được kết thúc bằng **cả success lẫn error** trong UI. Updater guard status loading giúp ngăn action/callback trùng terminal.

## 15. Selector tests: Observable và Signal không bị trộn trạng thái

### 15.1. Signal đọc đúng state hiện hành

~~~typescript
it('selectSignal phản ánh status và viewModel', () => {
  expect(store.status()).toBe('idle');
  expect(store.view().isLoading).toBeFalse();

  const request = { query: 'signals', requestId: 51 };

  store.started(request);

  expect(store.status()).toBe('loading');
  expect(store.view().isLoading).toBeTrue();
  expect(store.view().query).toBe('signals');

  store.succeeded({ request, items: [] });

  expect(store.status()).toBe('success');
  expect(store.view().isEmpty).toBeTrue();
});
~~~

### 15.2. Observable selector có thể được subscribe và unsubscribe

~~~typescript
it('status$ phát những status đã qua', () => {
  const observed: string[] = [];

  const sub = store.status$.subscribe((status) => {
    observed.push(status);
  });

  store.started({ query: 'a', requestId: 1 });

  store.failed({
    request: { query: 'a', requestId: 1 },
    failure: {
      code: 'SERVER',
      message: 'Không tải được.',
    },
  });

  expect(observed).toEqual([
    'idle',
    'loading',
    'error',
  ]);

  sub.unsubscribe();
});
~~~

**Điều kiện:** select ở ví dụ dùng cấu hình thông thường, không bật **debounce selector**. Nếu dự án dùng cấu hình selector debounce hoặc scheduling đặc biệt, test cần kiểm soát thời điểm emission, không ép mốc microtask theo giả định.

### 15.3. View không tự đẩy state mới

~~~typescript
it('đọc view không gây updater hay HTTP', () => {
  const before = store.state();

  void store.view();
  void store.status();

  expect(store.state()).toBe(before);
});
~~~

Một selector phải là phép dẫn xuất thuần. Đừng gọi HTTP hoặc store.patchState trong projector, vì selector có thể được đánh giá nhiều lần bởi nhiều consumer.

## 16. Test input state bị freeze để phát hiện mutation

~~~typescript
function deepFreeze<T>(value: T): T {
  if (
    value !== null &&
    typeof value === 'object' &&
    !Object.isFrozen(value)
  ) {
    for (const child of Object.values(
      value as Record<string, unknown>,
    )) {
      deepFreeze(child);
    }

    Object.freeze(value);
  }

  return value;
}
~~~

~~~typescript
it('succeeded không mutate items của state trước', () => {
  const request = { query: 'immutability', requestId: 60 };

  store.started(request);

  const old = deepFreeze(store.state());

  store.succeeded({
    request,
    items: [
      { id: 'P-1', name: 'A', priceCents: 50 },
    ],
  });

  const next = store.state();

  expect(old.status).toBe('loading');
  expect(next).not.toBe(old);
  assertSearchState(next);
});
~~~

**Lưu ý:** Test trên đóng băng chính state hiện hành đã được store sở hữu, rồi cập nhật bằng updater. Vì hàm updater ví dụ luôn tạo object mới nên không cần sửa frozen state. Không dùng kỹ thuật deep-freeze này như cách xử lý dữ liệu production, và với state có Map/Set/Date hoặc cycle phải có helper riêng.


## 17. TestBed với ComponentStore owner thật và HTTP testing backend

Để chứng minh teardown theo vòng đời, store cần được cung cấp **tại component fixture** thay vì root của TestBed. Ta tạo một host component rất nhỏ, inject store từ provider của chính component.

### 17.1. Cấu hình chung

~~~typescript
// search.integration.spec.ts
import {
  Component,
  inject,
} from '@angular/core';
import {
  ComponentFixture,
  TestBed,
} from '@angular/core/testing';
import {
  provideHttpClient,
} from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { provideComponentStore } from '@ngrx/component-store';

import { ProductSearchStore } from './search.store';

@Component({
  standalone: true,
  template: '',
  providers: [provideComponentStore(ProductSearchStore)],
})
class SearchHostComponent {
  readonly store = inject(ProductSearchStore);
}

describe('ProductSearchStore: HTTP và teardown', () => {
  let fixture: ComponentFixture<SearchHostComponent>;
  let store: ProductSearchStore;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [SearchHostComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    fixture = TestBed.createComponent(SearchHostComponent);
    store = fixture.componentInstance.store;
    http = TestBed.inject(HttpTestingController);

    fixture.detectChanges();
  });

  afterEach(() => {
    // Mọi HTTP còn hoạt động phải được flush hoặc cancel.
    http.verify({ ignoreCancelled: true });
  });

  // Các ca test dưới đây dùng setup này, độc lập từng it().
});
~~~

**Thứ tự provider:** provideHttpClient() đứng trước provideHttpClientTesting(), để testing backend thay HTTP thật. Việc **ignoreCancelled: true** chỉ loại những TestRequest đã bị cancel khỏi kiểm tra pending; các GET không canceled vẫn phải được flush hoặc dọn đúng cách. Với test teardown, còn cần assert cụ thể **req.cancelled=true** trước verify để không vô tình bỏ qua rò rỉ resource.

**Điểm về teardown mặc định:** Angular TestBed thường destroy fixture và providers sau test theo cấu hình teardown. Trong những test muốn xác nhận chính xác thời điểm hủy, hãy gọi **fixture.destroy()** có chủ đích và assert ngay sau đó.

### 17.2. Trigger Effect thực sự mở một GET

~~~typescript
it('search kích hoạt GET với query đã trim', () => {
  store.search('  signal  ');

  expect(store.state().status).toBe('loading');
  expect(store.state().query).toBe('signal');

  const req = http.expectOne((request) =>
    request.url === '/api/products/search' &&
    request.params.get('q') === 'signal',
  );

  expect(req.cancelled).toBeFalse();

  req.flush([
    { id: 'P-1', name: 'Signals', priceCents: 1000 },
  ]);

  const state = store.state();

  assertSearchState(state);
  expect(state.status).toBe('success');

  if (state.status === 'success') {
    expect(state.items.map((item) => item.id)).toEqual(['P-1']);
  }
});
~~~

**Hai assertions phải đi cùng nhau:** HTTP thật sự được tạo **và** kết quả hợp lệ được đưa vào ComponentStore. Một Effect quên gọi updater vẫn gửi GET nhưng UI sẽ loading mãi; một test chỉ inspect URL sẽ bỏ qua bug đó.

### 17.3. Mảng rỗng là Success, không phải Error

~~~typescript
it('HTTP 200 với [] tạo success rỗng', () => {
  store.search('no-match');

  const req = http.expectOne((request) =>
    request.params.get('q') === 'no-match',
  );

  req.flush([]);

  const state = store.state();

  assertSearchState(state);
  expect(state.status).toBe('success');
  expect(store.view().isEmpty).toBeTrue();
  expect(store.view().error).toBeNull();
});
~~~

**Không gọi một empty response là server error**. Nếu business có trạng thái **empty** riêng, state union có thể thêm nhánh empty; test phải tách nó khỏi failure.

## 18. Test cancellation khi query thay đổi

### 18.1. switchMap hủy request cũ

~~~typescript
it('B thay A và chỉ response B được hiển thị', () => {
  store.search('signal');

  const oldRequest = http.expectOne((request) =>
    request.params.get('q') === 'signal',
  );

  store.search('rxjs');

  expect(oldRequest.cancelled).toBeTrue();
  expect(store.state().status).toBe('loading');
  expect(store.state().query).toBe('rxjs');

  const newRequest = http.expectOne((request) =>
    request.params.get('q') === 'rxjs',
  );

  newRequest.flush([
    { id: 'P-2', name: 'RxJS', priceCents: 2000 },
  ]);

  const state = store.state();

  assertSearchState(state);
  expect(state.status).toBe('success');

  if (state.status === 'success') {
    expect(state.items[0].id).toBe('P-2');
  }
});
~~~

**TestRequest.cancelled** chỉ phản ánh teardown tại **Angular HTTP testing backend**. Nó không chứng minh server đã dừng xử lý, và cũng không thay cho updater guard chống stale outcome.

### 18.2. Cùng query nhưng hai requestId khác

~~~typescript
it('tìm cùng query lần hai vẫn thay request trước', () => {
  store.search('rxjs');

  const first = http.expectOne((request) =>
    request.params.get('q') === 'rxjs',
  );

  const firstId =
    store.state().active?.requestId;

  store.search('rxjs');

  const secondId =
    store.state().active?.requestId;

  expect(first.cancelled).toBeTrue();
  expect(secondId).not.toBe(firstId);

  const second = http.expectOne((request) =>
    request.params.get('q') === 'rxjs',
  );

  second.flush([
    { id: 'P-NEW', name: 'Result', priceCents: 700 },
  ]);

  expect(store.state().status).toBe('success');
});
~~~

Nếu Effect áp **distinctUntilChanged(query)** không theo policy, retry cùng query có thể bị nuốt. Debounce/dedup thích hợp cho input typing, nhưng **nút Retry hoặc Refresh có chủ đích** phải có semantics riêng.

### 18.3. HTTP request bị cancel không được flush như request bình thường

Sau khi **TestRequest.cancelled = true**, cố gọi **req.flush(...)** trên request ấy có thể bị testing backend từ chối. Muốn test **late outcome** vẫn bị bỏ, gọi **updater.succeeded({requestId cũ,...})** trong unit test hoặc tạo fake source không hợp tác cancellation ở test isolated. Không dùng flush canceled request để giả định backend sẽ cho callback sau unsubscribe.

## 19. Test explicit cancel, reset và hồi phục

### 19.1. Cancel qua command, không chỉ updater

~~~typescript
it('Cancel vừa sửa state vừa unsubscribe GET pending', () => {
  store.search('signal');

  const req = http.expectOne((request) =>
    request.params.get('q') === 'signal',
  );

  expect(store.state().status).toBe('loading');

  store.cancel();

  expect(req.cancelled).toBeTrue();
  expect(store.state().status).toBe('canceled');
  expect(store.view().isLoading).toBeFalse();
  expect(store.view().error).toBeNull();

  assertSearchState(store.state());
});
~~~

**Nếu chỉ gọi store.canceled(id)**, state có thể đúng nhưng HTTP vẫn pending. Test command **store.cancel()** mới kiểm tra cả notifier và teardown.

### 19.2. Sau Cancel, outer Effect phải nhận search mới

~~~typescript
it('Cancel không làm effect chết vĩnh viễn', () => {
  store.search('signal');

  const first = http.expectOne((request) =>
    request.params.get('q') === 'signal',
  );

  store.cancel();

  expect(first.cancelled).toBeTrue();

  store.search('rxjs');

  const second = http.expectOne((request) =>
    request.params.get('q') === 'rxjs',
  );

  second.flush([]);

  expect(store.state().status).toBe('success');
  expect(store.view().isEmpty).toBeTrue();
});
~~~

Test này bắt lỗi **takeUntil(cancel$) đặt ngoài switchMap** khiến effect hoàn tất rồi không xử lý trigger sau nữa.

### 19.3. Reset trong khi HTTP pending

~~~typescript
it('Reset xóa state và hủy GET đang chờ', () => {
  store.search('signal');

  const pending = http.expectOne((request) =>
    request.params.get('q') === 'signal',
  );

  store.reset();

  expect(pending.cancelled).toBeTrue();

  const state = store.state();

  assertSearchState(state);
  expect(state.status).toBe('idle');
  expect(state.query).toBe('');
  expect(state.items).toEqual([]);
  expect(state.active).toBeNull();
});
~~~

### 19.4. Cancel khi đã success là no-op

~~~typescript
it('Cancel sau terminal success không đổi state', () => {
  store.search('signal');

  const req = http.expectOne((request) =>
    request.params.get('q') === 'signal',
  );

  req.flush([
    { id: 'P-1', name: 'Signals', priceCents: 800 },
  ]);

  const afterSuccess = store.state();

  store.cancel();

  expect(store.state()).toBe(afterSuccess);
  expect(store.state().status).toBe('success');
});
~~~

Đây là một semantic quan trọng: một event Cancel bấm muộn **không được xóa kết quả thành công đã được hiển thị** nếu request đã kết thúc.

## 20. Test HTTP error, retry và an toàn thông tin

### 20.1. HTTP 503 chuyển thành Error với message an toàn

~~~typescript
it('HTTP 503 chuyển sang error mà không lộ raw body', () => {
  store.search('signal');

  const req = http.expectOne((request) =>
    request.params.get('q') === 'signal',
  );

  req.flush(
    {
      debug: 'PRIVATE_INTERNAL_TRACE',
      stack: 'sensitive backend stack',
    },
    {
      status: 503,
      statusText: 'Service Unavailable',
    },
  );

  const state = store.state();

  assertSearchState(state);
  expect(state.status).toBe('error');

  if (state.status === 'error') {
    expect(state.error.code).toBe('SERVER');
    expect(state.error.message).not.toContain('PRIVATE');
    expect(JSON.stringify(state.error))
      .not.toContain('sensitive backend stack');
  }
});
~~~

**Không lưu nguyên HttpErrorResponse trong state**. Đối tượng lỗi có thể chứa URL và response body; việc log toàn state hoặc hiển thị message thô có thể lộ dữ liệu không mong muốn.

### 20.2. Sau HTTP error, Effect vẫn lắng nghe

~~~typescript
it('lỗi một request không kết thúc effect', () => {
  store.search('signal');

  const failedRequest = http.expectOne((request) =>
    request.params.get('q') === 'signal',
  );

  failedRequest.flush(
    { error: 'temporary' },
    { status: 500, statusText: 'Server Error' },
  );

  expect(store.state().status).toBe('error');

  store.search('rxjs');

  const recovered = http.expectOne((request) =>
    request.params.get('q') === 'rxjs',
  );

  recovered.flush([
    { id: 'P-3', name: 'Recovered', priceCents: 500 },
  ]);

  expect(store.state().status).toBe('success');
});
~~~

**catchError ở inner HTTP** giữ outer effect sống. Nếu catchError đứng ngoài cùng và trả EMPTY, pipeline trigger có thể complete vĩnh viễn.

### 20.3. Network error khác cancel

~~~typescript
it('HTTP status 0 là network error, không phải canceled', () => {
  store.search('network');

  const req = http.expectOne((request) =>
    request.params.get('q') === 'network',
  );

  req.error(new ProgressEvent('error'));

  const state = store.state();

  expect(state.status).toBe('error');

  if (state.status === 'error') {
    expect(state.error.code).toBe('NETWORK');
  }
});
~~~

Khi **Cancel** làm HTTP unsubscribe, effect không tự tạo error; khi backend/testing HTTP phát error, mapper tạo state **error**. Hai đường này không được gộp trong metric hoặc UI.


## 21. Teardown khi component bị destroy: test trọng tâm

**ComponentStore.effect** được quản theo vòng đời store. Khi Angular destroy injector đang sở hữu ProductSearchStore, ComponentStore hoàn tất các subscriptions liên quan. Đây là hành vi cần chứng minh bằng test, thay vì chỉ nhìn vào source code.

### 21.1. Pending HTTP bị hủy bởi fixture.destroy()

~~~typescript
it('destroy host component unsubscribes GET pending', () => {
  store.search('signal');

  const request = http.expectOne((r) =>
    r.params.get('q') === 'signal',
  );

  expect(request.cancelled).toBeFalse();

  fixture.destroy();

  expect(request.cancelled).toBeTrue();
});
~~~

**Trọng tâm:** host component khai báo provider ở phạm vi chính nó. Destroy fixture phải destroy ComponentStore; destroy ComponentStore làm Effect unsubscribe; unsubscribe HttpClient GET dẫn đến request bị cancel tại testing backend.

**Giới hạn:** TestRequest.cancelled không chứng minh server chưa nhận request. Với GET, đây thường là cleanup hợp lý. Với thao tác ghi (checkout/payment), cần idempotency và server-side status reconciliation.

### 21.2. destroy$ thông báo một lần và hoàn tất

~~~typescript
it('destroy$ phát khi ComponentStore được destroy', () => {
  const signals: string[] = [];

  const subscription = store.destroy$.subscribe({
    next: () => signals.push('destroy'),
    complete: () => signals.push('complete'),
  });

  fixture.destroy();

  expect(signals).toEqual(['destroy', 'complete']);

  subscription.unsubscribe();
});
~~~

Đây là phép kiểm tra notifier vòng đời của NgRx. **Không gọi store.ngOnDestroy() trực tiếp trong test fixture rồi tiếp tục dùng store** như thể nó còn sống; khi muốn kiểm tra owner thực, gọi **fixture.destroy()**.

### 21.3. state$ ngừng phát sau destroy

~~~typescript
it('state$ hoàn tất khi store hết vòng đời', () => {
  let completed = false;

  const sub = store.state$.subscribe({
    complete: () => {
      completed = true;
    },
  });

  fixture.destroy();

  expect(completed).toBeTrue();
  sub.unsubscribe();
});
~~~

Một Signal selector không có phương thức **complete** như Observable; kiểm tra teardown của selector Signal qua **fixture/component owner**, không tìm completion event trên Signal.

## 22. Trigger Observable cũng phải được dọn

ComponentStore.effect có thể được kích hoạt bằng **một giá trị** hoặc **Observable của các giá trị**. Đây là đặc điểm quan trọng khi một component nối route params hoặc form valueChanges vào effect.

### 22.1. Nhận một nguồn trigger bên ngoài

~~~typescript
import { Subject } from 'rxjs';

it('trigger Observable ngừng được theo dõi khi destroy', () => {
  const queries$ = new Subject<string>();

  // ComponentStore quản subscription tới origin Observable.
  store.search(queries$);

  queries$.next('signal');

  const request = http.expectOne((r) =>
    r.params.get('q') === 'signal',
  );

  fixture.destroy();

  expect(request.cancelled).toBeTrue();

  // Sau teardown, phát query mới không được mở GET mới.
  queries$.next('rxjs');

  http.expectNone((r) =>
    r.params.get('q') === 'rxjs',
  );

  queries$.complete();
});
~~~

**Vì sao test này khác test 21.1?** Nó không chỉ kiểm tra inner HTTP mà còn kiểm tra **subscription tới source trigger** không còn hoạt động sau destroy. Nếu component tự **subscribe(valueChanges)** bên ngoài ComponentStore và quên cleanup, source ngoài store có thể vẫn sống dù Effect đã dừng.

### 22.2. Component tự subscribe thì component tự sở hữu teardown

~~~typescript
// Trường hợp component cần biến đổi trước khi gọi store.
import {
  DestroyRef,
  inject,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

const destroyRef = inject(DestroyRef);

someExternalQuery$.pipe(
  takeUntilDestroyed(destroyRef),
).subscribe((query) => {
  store.search(query);
});
~~~

Đoạn này là **mảnh minh họa đặt trong injection context của component**, không phải top-level code tùy ý. **takeUntilDestroyed** dọn subscription **do component tự tạo**. Nó không tự làm GET của một **root-provided ComponentStore** ngừng; scope store vẫn phải được chọn đúng.

Trong ví dụ ProductSearchStore scoped theo component, khi component destroy thì cả subscription component và store đều được dọn theo owner tương ứng.

### 22.3. Tránh hai subscriptions đến cùng source HTTP lạnh

~~~typescript
// SAI nếu cả hai subscriptions cùng gọi một cold GET:
const result$ = api.search('signal');

result$.subscribe(updateView);
result$.subscribe(reportMetrics);
~~~

Một HttpClient Observable thường mở **một HTTP mỗi subscription**. Nếu dùng ComponentStore.effect thì ưu tiên cập nhật state và telemetry qua cùng pipeline/subscription, hoặc dùng **shareReplay** có refCount/cache policy được thiết kế rõ. Không mặc định mỗi subscriber đọc cùng HTTP response chỉ vì chúng dùng chung biến Observable.

## 23. Test hai store instances không chia sẻ state hoặc teardown

Một trang có thể hiển thị **hai search panels độc lập**. Cả hai có requestId=1 trong *instance riêng*; điều này không gây xung đột nếu mỗi instance có state và effect riêng. Nhưng nếu store vô tình là singleton, Cancel A có thể làm B mất dữ liệu.

~~~typescript
it('hai component instances sở hữu HTTP độc lập', () => {
  const secondFixture =
    TestBed.createComponent(SearchHostComponent);

  secondFixture.detectChanges();

  const firstStore = store;
  const secondStore = secondFixture.componentInstance.store;

  expect(firstStore).not.toBe(secondStore);

  firstStore.search('signal');
  secondStore.search('rxjs');

  const reqA = http.expectOne((r) =>
    r.params.get('q') === 'signal',
  );

  const reqB = http.expectOne((r) =>
    r.params.get('q') === 'rxjs',
  );

  firstStore.cancel();

  expect(reqA.cancelled).toBeTrue();
  expect(reqB.cancelled).toBeFalse();

  expect(firstStore.state().status).toBe('canceled');
  expect(secondStore.state().status).toBe('loading');

  reqB.flush([
    { id: 'P-2', name: 'RxJS', priceCents: 2000 },
  ]);

  expect(secondStore.state().status).toBe('success');

  secondFixture.destroy();
});
~~~

**Ý nghĩa:** Không thể dùng một root singleton cho state cá nhân của nhiều widget nếu chúng cần lifecycle độc lập. Nếu hai component cần dữ liệu thật sự chia sẻ, hãy chọn một **shared data service/cache** với refCount/ownership rõ, không chia sẻ nhầm toàn bộ UI status/selection.

### 23.1. RequestId trùng giữa hai stores không phải collision

Hai instance có thể cùng cấp requestId=1, nhưng mỗi instance sở hữu riêng state và Effect. Nếu gửi requestId ra hệ thống monitoring toàn cục, cần thêm **storeInstanceId hoặc correlationId đủ duy nhất**, không dùng counter nội bộ làm khóa toàn cầu duy nhất.

### 23.2. Destroy một panel không ảnh hưởng panel khác

Có thể mở rộng test: giữ cả reqA và reqB đang pending, gọi **fixture.destroy()** của panel A, xác nhận reqA.cancelled=true trong khi reqB.cancelled=false, sau đó flush B thành công. Test này đặc biệt hữu ích nếu refactor provider scope, route outlet hoặc component reuse.

## 24. Lifecycle hooks: OnStoreInit, OnStateInit và provideComponentStore

NgRx có các lifecycle hooks **OnStoreInit** và **OnStateInit** cho ComponentStore. Khi dùng hooks, cung cấp store bằng **provideComponentStore** để framework gọi đúng hooks.

### 24.1. Store chuyên minh họa hooks

~~~typescript
import { Injectable } from '@angular/core';
import {
  ComponentStore,
  OnStoreInit,
  OnStateInit,
} from '@ngrx/component-store';

type HookState = { count: number };

@Injectable()
export class HookStore extends ComponentStore<HookState>
  implements OnStoreInit, OnStateInit {

  readonly calls: string[] = [];

  constructor() {
    super({ count: 0 });
  }

  ngrxOnStoreInit(): void {
    this.calls.push('store');
  }

  ngrxOnStateInit(): void {
    this.calls.push('state');
  }
}
~~~

~~~typescript
import { Component, inject } from '@angular/core';
import { provideComponentStore } from '@ngrx/component-store';

@Component({
  standalone: true,
  template: '',
  providers: [provideComponentStore(HookStore)],
})
export class HookHostComponent {
  readonly store = inject(HookStore);
}
~~~

### 24.2. Test hooks chỉ chạy một lần cho mỗi instance

~~~typescript
it('gọi init hooks khi provideComponentStore tạo store', () => {
  TestBed.configureTestingModule({
    imports: [HookHostComponent],
  });

  const host = TestBed.createComponent(HookHostComponent);
  host.detectChanges();

  expect(host.componentInstance.store.calls).toEqual([
    'store',
    'state',
  ]);

  host.detectChanges();

  expect(host.componentInstance.store.calls).toEqual([
    'store',
    'state',
  ]);

  host.destroy();
});
~~~

**Đây là test độc lập với suite SearchHostComponent.** HookStore có provider/constructor riêng. Nếu store không có initial state lúc được tạo, thời điểm **OnStateInit** có thể phụ thuộc lần đầu setState; bài này dùng initial state trong constructor nên vòng đời rõ ràng.

**Không gọi HTTP từ constructor rồi dựa vào sleep/timing để test.** Nếu cần kích hoạt fetch khi store được khởi tạo, cân nhắc OnStoreInit/OnStateInit và mô tả side effect với API thích hợp; trong test, inject dependency và kiểm tra số lần gọi. Đừng đặt một init effect có thể chạy hai lần khi component cũng gọi search trong ngOnInit nếu chưa thiết kế dedup.

## 25. Teardown của stream không tự hoàn tất khác HTTP GET

Một ComponentStore có thể nhận **timer, WebSocket, stream progress hoặc route params** chứ không chỉ một GET sẽ tự complete. Khi owner destroy, những streams này phải được unsubscribe.

### 25.1. Một Effect nghe stream dài

~~~typescript
import { ComponentStore } from '@ngrx/component-store';
import { tap } from 'rxjs';

type ActivityState = { ticks: number };

class ActivityStore extends ComponentStore<ActivityState> {
  constructor() {
    super({ ticks: 0 });
  }

  readonly tick = this.updater(
    (s) => ({ ...s, ticks: s.ticks + 1 }),
  );

  readonly connect = this.effect<number>((ticks$) =>
    ticks$.pipe(
      tap(() => this.tick()),
    ),
  );
}
~~~

**connect(stream$)** quản nguồn bên ngoài trong vòng đời ActivityStore. Khi store destroy, source stream phải được unsubscribe. Mẫu này không cần viết thêm **subscribe thủ công** bên trong Effect rồi quên cleanup.

### 25.2. Test teardown không phụ thuộc wall-clock

~~~typescript
import { Subject } from 'rxjs';

it('store destroy ngừng nhận dữ liệu stream dài', () => {
  const store = new ActivityStore();
  const ticks$ = new Subject<number>();

  store.connect(ticks$);

  ticks$.next(1);
  expect(store.state().ticks).toBe(1);

  store.ngOnDestroy();

  // Subject có thể còn sống, nhưng store không còn consumer.
  ticks$.next(2);

  expect(ticks$.observed).toBeFalse();

  ticks$.complete();
});
~~~

**Vì sao nên kiểm tra observed thay vì state sau destroy?** Sau khi ComponentStore đã destroy, không nên dựa vào việc **state Signal có còn cho đọc snapshot hay không** như một API lifecycle contract. Với một Subject do test sở hữu, việc không còn observer chứng minh subscription được dọn.

**Lưu ý:** thuộc tính **Subject.observed** có trong các phiên bản RxJS hiện đại; nếu dự án sử dụng RxJS khác, dùng một custom Observable với teardown spy như phần tiếp theo.

### 25.3. Theo dõi teardown bằng spy thay vì chờ time

~~~typescript
import { Observable } from 'rxjs';

it('teardown callback chạy khi store destroy', () => {
  const teardown = jasmine.createSpy('teardown');

  const source$ = new Observable<number>((subscriber) => {
    subscriber.next(1);

    return () => teardown();
  });

  const store = new ActivityStore();

  store.connect(source$);

  expect(store.state().ticks).toBe(1);

  store.ngOnDestroy();

  expect(teardown).toHaveBeenCalledTimes(1);
});
~~~

Test này hữu ích cho **WebSocket wrapper, event listeners, observers và timers**: thay vì chờ thời gian thực, giả lập một Observable có teardown function. Nếu một service khác tự đăng ký resource bên trong rồi không trả cleanup Observable, ComponentStore không thể biết và tự dọn resource đó.


## 26. TestScheduler: kiểm tra thời điểm hủy bằng marble tests

Các bài test HTTP cho biết request nào bị cancel, nhưng **không cho thấy rõ thời điểm emission** của timer, debounce hoặc stream nhiều lần. RxJS **TestScheduler** dùng thời gian ảo để khẳng định các operator đúng semantics.

### 26.1. takeUntil dừng source khi notifier phát giá trị

~~~typescript
// cancellation.marble.spec.ts
import { TestScheduler } from 'rxjs/testing';
import { takeUntil } from 'rxjs';

describe('RxJS timing', () => {
  let scheduler: TestScheduler;

  beforeEach(() => {
    scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });
  });

  it('cancel trước khi value đến thì không phát value', () => {
    scheduler.run(({
      cold,
      hot,
      expectObservable,
      expectSubscriptions,
    }) => {
      const source = cold('-----v|', {
        v: 'result',
      });

      // Cancel tại frame 2, kết quả dự kiến frame 5.
      const cancel = hot('--c---|');

      const result = source.pipe(takeUntil(cancel));

      expectObservable(result).toBe('--|');
      expectSubscriptions(source.subscriptions).toBe('^-!');
    });
  });
});
~~~

**Cách đọc:** source phát ở frame 5, nhưng notifier đã phát ở frame 2. Do đó output complete ở frame 2, source unsubscribe tại frame 2. Không cần setTimeout hoặc chờ thời gian thực.

### 26.2. switchMap bỏ kết quả của request cũ

~~~typescript
import { switchMap } from 'rxjs';

it('chỉ kết quả của lựa chọn mới được emit', () => {
  scheduler.run(({ cold, hot, expectObservable }) => {
    const choices = hot('a---b-----|', {
      a: 'A',
      b: 'B',
    });

    const request = (id: string) =>
      cold('-----x|', { x: id });

    const output = choices.pipe(
      switchMap(request),
    );

    // A bắt đầu frame 0, B đến frame 4.
    // A lẽ ra trả ở frame 5, nhưng bị hủy frame 4.
    // B trả ở frame 9, stream complete frame 10.
    expectObservable(output).toBe('---------b|', {
      b: 'B',
    });
  });
});
~~~

Test này chứng minh **operator-level latest-wins**, không chứng minh một updater có requestId guard. Dùng cả marble và updater tests khi cần bảo vệ state khỏi callback không hợp tác hủy.

### 26.3. Notifier complete mà không next không hủy source

~~~typescript
it('notifier chỉ complete thì takeUntil không cancel', () => {
  scheduler.run(({ cold, hot, expectObservable }) => {
    const source = cold('-----v|', { v: 'done' });
    const onlyComplete = hot('---|');

    expectObservable(
      source.pipe(takeUntil(onlyComplete)),
    ).toBe('-----v|', { v: 'done' });
  });
});
~~~

**takeUntil chờ notifier phát một giá trị, không coi complete rỗng là cancel.** Nếu notifier phát boolean false, nó vẫn làm takeUntil dừng trừ khi đã filter trước. Khi thiết kế một cancel$ theo requestId, phải filter đúng identity trước takeUntil.

## 27. Hủy retry timer và polling, không chỉ HTTP

Một ComponentStore.effect có thể tự retry GET sau 500 ms hoặc poll mỗi 5 giây. Nếu user cancel trong lúc timer đang chờ, **cancel phải cắt được cả delay và request dự kiến**.

### 27.1. Retry có giới hạn và cancel sau retry

~~~typescript
// Variant cho GET có thể retry; không chạy cùng Effect chính.
return api.search(query).pipe(
  retry({
    count: 2,
    delay: (_error, attempt) => timer(500 * attempt),
  }),
  tap((items) => this.succeeded({ request, items })),
  catchError((error) => {
    this.failed({
      request,
      failure: normalizeSearchError(error),
    });
    return EMPTY;
  }),
  // Nằm sau retry: dừng cả GET lẫn timer delay.
  takeUntil(cancelForThisRequest$),
);
~~~

Đây là một **inner pipeline thay thế**, không phải code bổ sung vào ComponentStore chính. Với production, retry chỉ những status phù hợp (ví dụ network/429/5xx cho GET), có backoff/jitter/cap, không retry vô hạn. **Một logical search** có thể tạo nhiều HTTP attempts, nên monitoring không được đếm mỗi attempt thành một search mới.

### 27.2. Test timer không còn mở attempt sau cancel

~~~typescript
import {
  EMPTY,
  Subject,
  defer,
  retry,
  takeUntil,
  throwError,
  timer,
  catchError,
} from 'rxjs';
import { fakeAsync, tick } from '@angular/core/testing';

it('Cancel giữa retry delay không tạo attempt thứ hai', fakeAsync(() => {
  const canceled$ = new Subject<void>();
  let attempts = 0;

  const unstable$ = defer(() => {
    attempts++;

    return throwError(() => new Error('temporary'));
  });

  const subscription = unstable$.pipe(
    retry({
      count: 2,
      delay: () => timer(1000),
    }),
    catchError(() => EMPTY),
    takeUntil(canceled$),
  ).subscribe();

  expect(attempts).toBe(1);

  tick(500);
  canceled$.next();

  tick(2000);

  expect(attempts).toBe(1);

  subscription.unsubscribe();
  canceled$.complete();
}));
~~~

Test này là **operator test** chạy với Angular fakeAsync, không phải HTTP integration. Nó chứng minh **timer chờ retry đã bị unsubscribe**. Khi dùng HTTP thật trong Effect, bổ sung HttpTestingController để kiểm tra số attempts/URL.

### 27.3. Polling phải dừng outer timer và inner HTTP

~~~typescript
import {
  EMPTY,
  catchError,
  exhaustMap,
  takeUntil,
  timer,
} from 'rxjs';

// ComponentStore.effect variant khi cần polling:
const polling$ = timer(0, 5000).pipe(
  // Không mở request mới nếu request trước còn pending.
  exhaustMap(() =>
    api.search(query).pipe(
      catchError(() => EMPTY),
    ),
  ),

  // Đặt sau flattening để dừng timer và GET đang mở.
  takeUntil(stopPolling$),
);
~~~

- **switchMap** trên timer có thể hủy mọi GET chậm hơn interval.
- **mergeMap** tạo GET chồng khi backend phản hồi chậm.
- **concatMap** xếp tick vào queue và có thể backlog.
- **exhaustMap** bỏ tick trong lúc một GET còn pending, phù hợp một số use case polling.
- **takeUntil** phải bao toàn bộ công việc cần dừng, không chỉ một HTTP đơn lẻ.

### 27.4. Khi nào dùng fakeAsync, khi nào dùng TestScheduler?

| Vấn đề | Phù hợp hơn |
| --- | --- |
| RxJS operator timing thuần (delay, debounce, switchMap) | TestScheduler |
| Async scheduling tích hợp Angular component/zone | fakeAsync/tick |
| HTTP request và cancellation | HttpTestingController |
| Component provider ngOnDestroy | ComponentFixture.destroy |
| Real user-visible DOM state | ComponentFixture + detectChanges |
| Server rollback, transaction idempotency | Contract/integration test phía backend |

Không dùng sleep thực hoặc setTimeout dài để “chờ xem còn HTTP không” nếu có thể điều khiển thời gian bằng công cụ test.

## 28. State-machine test: nhiều transition liền nhau

Một lỗi có thể chỉ xuất hiện sau chuỗi **Started A → Canceled A → Started B → Failed B → Started C → Succeeded C → Reset**. Assert sau từng bước thay vì chỉ xem kết quả cuối.

### 28.1. Test deterministic theo bảng sự kiện

~~~typescript
it('chuỗi state transition luôn giữ invariant', () => {
  const A = { query: 'a', requestId: 1 };
  const B = { query: 'b', requestId: 2 };
  const C = { query: 'c', requestId: 3 };

  assertSearchState(store.state());

  store.started(A);
  assertSearchState(store.state());

  store.canceled(A.requestId);
  assertSearchState(store.state());

  store.started(B);
  assertSearchState(store.state());

  store.failed({
    request: B,
    failure: {
      code: 'NETWORK',
      message: 'Lỗi mạng.',
    },
  });
  assertSearchState(store.state());

  store.started(C);
  assertSearchState(store.state());

  store.succeeded({
    request: C,
    items: [],
  });
  assertSearchState(store.state());

  store.resetState();
  assertSearchState(store.state());

  expect(store.state().status).toBe('idle');
});
~~~

### 28.2. Seeded randomized test để khám phá tổ hợp

~~~typescript
function nextRandom(seedValue: number) {
  let seed = seedValue >>> 0;

  return (max: number): number => {
    seed = (
      Math.imul(seed, 1664525) + 1013904223
    ) >>> 0;

    return seed % max;
  };
}

it('300 bước ngẫu nhiên đều giữ invariant', () => {
  const random = nextRandom(20261216);
  let sequence = 100;

  for (let step = 0; step < 300; step++) {
    const choice = random(5);
    const active = store.state().active;

    if (choice === 0) {
      store.started({
        query: 'q-' + random(5),
        requestId: ++sequence,
      });
    } else if (choice === 1 && active) {
      store.succeeded({
        request: active,
        items: [],
      });
    } else if (choice === 2 && active) {
      store.failed({
        request: active,
        failure: {
          code: 'SERVER',
          message: 'Simulated error',
        },
      });
    } else if (choice === 3 && active) {
      store.canceled(active.requestId);
    } else if (choice === 4) {
      store.resetState();
    }

    // Mọi bước đều phải hợp lệ, không chỉ bước thứ 300.
    assertSearchState(store.state());
  }
});
~~~

**Đây là randomized test có seed**, chưa phải property-based testing đầy đủ. Nếu dùng **fast-check** hoặc công cụ tương tự, hãy sinh và shrink chuỗi input để rút một bug phức tạp thành counterexample ngắn. Khi log test fail, in **seed/step/command/requestId giả lập**, không đưa dữ liệu riêng tư vào console.

### 28.3. Vì sao assert sau mỗi action?

Giả sử một updater lỗi tạo **status=loading, active=null** ở bước 120, nhưng bước 121 Reset xóa sai trạng thái. Test chỉ kiểm tra bước cuối sẽ xanh. Helper chạy sau **mọi transition** phát hiện ngay bước đầu phá S1–S8.


## 29. Kiểm thử component OnPush và tránh trạng thái kép

Khi đã kiểm tra state và Effect, còn một câu hỏi: **Angular có render trạng thái mới không?** Một component OnPush đọc **selectSignal** có thể được test bằng DOM mà không cần tạo một subscription Observable thủ công.

### 29.1. Component test host có template tối giản

~~~typescript
import {
  Component,
  inject,
  ChangeDetectionStrategy,
} from '@angular/core';
import { provideComponentStore } from '@ngrx/component-store';
import { ProductSearchStore } from './search.store';
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

@Component({
  standalone: true,
  template: '<p data-testid="status">{{ store.status() }}</p>',
  providers: [provideComponentStore(ProductSearchStore)],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
class DisplayHostComponent {
  readonly store = inject(ProductSearchStore);
}

it('OnPush template render theo ComponentStore Signal', () => {
  TestBed.configureTestingModule({
    imports: [DisplayHostComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const host = TestBed.createComponent(DisplayHostComponent);
  const store = host.componentInstance.store;
  const http = TestBed.inject(HttpTestingController);

  host.detectChanges();

  const status = () =>
    host.nativeElement.querySelector(
      '[data-testid="status"]',
    )?.textContent?.trim();

  expect(status()).toBe('idle');

  store.search('signals');

  host.detectChanges();
  expect(status()).toBe('loading');

  const req = http.expectOne((r) =>
    r.params.get('q') === 'signals',
  );

  req.flush([]);

  host.detectChanges();
  expect(status()).toBe('success');

  host.destroy();
  http.verify();
});
~~~

**Điều test này chứng minh:** Khi Signal được đọc trong template OnPush, cập nhật state từ updater dẫn tới render status mới khi change detection được chạy. Nó **không thay cho HTTP teardown test**: request đã flush trước khi host.destroy, nên không còn pending GET để hủy.

### 29.2. Không duy trì một WritableSignal thứ hai cùng nội dung

Sai:

~~~typescript
// Hai nguồn sự thật có thể lệch nhau.
readonly uiLoading = signal(false);
readonly storeLoading = this.store.selectSignal(
  (s) => s.status === 'loading',
);
~~~

Nếu vừa sửa uiLoading trong component vừa sửa state.status trong ComponentStore, Cancel có thể làm store hết loading nhưng UI vẫn true. Nên đọc trực tiếp **store.status()** hoặc **store.view()**. Chỉ giữ Signal local riêng nếu nó biểu diễn một khái niệm **khác** (ví dụ input chưa commit, focus, open/close popover).

## 30. Các anti-pattern và dấu hiệu lỗi

| Triệu chứng | Nguyên nhân thường gặp | Test phát hiện |
| --- | --- | --- |
| Spinner không dừng sau Cancel | Chỉ unsubscribe HTTP, quên updater | Test Cancel state + HTTP |
| Spinner dừng nhưng GET vẫn pending | Chỉ gọi updater canceled | Assert TestRequest.cancelled |
| Tìm lại sau Cancel không chạy | takeUntil ở outer Effect | Cancel → search lại |
| Sau HTTP 500 không chạy lần sau | catchError ngoài cùng làm Effect complete | 500 → new search |
| Kết quả A ghi đè B | Không có requestId guard | Stale success after replace |
| Cùng query retry bị bỏ | distinctUntilChanged trên command stream | Same query new requestId |
| Response cũ hiện thành lỗi mới | failed updater không guard | Stale failed request |
| Cancel sau Success xóa data | Cancel không kiểm tra active | Terminal no-op test |
| Success [] bị báo lỗi | Gộp empty với failure | Empty HTTP test |
| Hai panel ảnh hưởng nhau | ComponentStore root singleton | Two-host isolation |
| Đóng page GET vẫn chạy | Store được provide ở root/owner sai | fixture.destroy + canceled |
| Destroy xong event stream vẫn có observer | subscribe thủ công không teardown | Observable teardown spy |
| Một click gửi hai HTTP | Hai subscriptions tới cold Observable | HttpTestingController request count |
| Input thay mà UI không render | Copy state ngoài store; OnPush chưa đọc Signal | Component template test |
| Updater thay đổi state cũ | Mutate array/object | Deep-freeze test |
| Mọi action tạo object mới | Không có no-op guard | Reference equality test |
| Retry delay còn chạy sau Cancel | takeUntil không bao toàn pipeline | fakeAsync/TestScheduler |
| Polling mở nhiều GET chồng | mergeMap trên timer quá nhanh | Concurrency/timer test |
| ComponentStore init hai lần HTTP | Hook + ngOnInit cùng trigger | Hook call count + GET count |
| Thao tác ghi được “hủy” nhưng server vẫn commit | Nhầm unsubscribe với rollback | Server idempotency contract |
| Toàn bộ raw HttpErrorResponse đi vào state | Thiếu mapper | Test safe error |
| Search Effect tự gọi subscribe trong subscribe | Mất ownership và cleanup | Teardown spy và code review |

### 30.1. Ví dụ thiếu guard gây race

~~~typescript
// SAI: không kiểm tra identity.
readonly unsafeSuccess = this.updater((
  _state,
  items: ProductSummary[],
): SearchState => ({
  status: 'success',
  query: '',
  items,
  error: null,
  active: null,
}));
~~~

Nếu A về sau B, nó có thể thay kết quả B và xóa query. Updater **succeeded** trong ví dụ chính chỉ nhận outcome khi requestId và query cùng khớp active.

### 30.2. Ví dụ lạm dụng finalize

~~~typescript
// SAI: finalize chạy cả khi complete/error/unsubscribe.
const unsafe$ = api.search('signals').pipe(
  finalize(() => {
    // Không bao giờ coi teardown là success.
    reportSuccessWithoutData();
  }),
);
~~~

Đây là **phản ví dụ khái niệm**: finalize không có dữ liệu Product hợp lệ để xác nhận thành công. Hành vi hoàn tất tác vụ phải được quyết định bởi emission và outcome có nghĩa, không phải chỉ một callback dọn dẹp.

### 30.3. Không dùng vị trí array làm request identity

~~~text
array[0] = request A
array[1] = request B
~~~

Index là vị trí trong danh sách, không phải request identity. Nếu danh sách sort/filter, **requestId** hoặc composite key ổn định hơn. Với nhiều card thật sự cần GET song song, dùng **per-key state và mergeMap/lanes theo key**, không sao chép global switchMap của search panel đơn.


## 31. Điều tra một bug theo đúng boundary

Một user báo: “Tôi bấm Hủy, trang báo đã hủy, nhưng vài giây sau kết quả cũ lại xuất hiện.” Thay vì chỉnh nhiều tầng cùng lúc, hãy xác định **thành phần nào đã phá hợp đồng**.

~~~mermaid
flowchart TD
    A["Báo lỗi ComponentStore"] --> B{"State transition đúng?"}
    B -->|Không| C["Kiểm tra updater + requestId guard"]
    B -->|Có| D{"HTTP có được gọi đúng?"}
    D -->|Không| E["Kiểm tra effect origin + provider"]
    D -->|Có| F{"Cancel/replace có unsubscribe?"}
    F -->|Không| G["Kiểm tra switchMap/takeUntil cấp inner"]
    F -->|Có| H{"Destroy fixture có hủy pending?"}
    H -->|Không| I["Kiểm tra DI owner/ngOnDestroy"]
    H -->|Có| J{"Error giết Effect?"}
    J -->|Có| K["Đặt catchError bên trong inner"]
    J -->|Không| L{"Template đọc selectSignal đúng?"}
    L -->|Không| M["Kiểm tra OnPush/duplicate state"]
    L -->|Có| N["Test retry, polling, external triggers"]
~~~

### Một quy trình debug có thể tái hiện

1. **Chụp state hợp lệ:** status, query, active.requestId, error và items trước khi user bấm Hủy.
2. **Gọi updater canceled riêng trong unit test:** state có về canceled và không nhận succeeded(requestId cũ) không?
3. **Gọi command cancel() trong HTTP test:** TestRequest.cancelled đã chuyển true chưa?
4. **Kiểm tra notifier:** có phát giá trị đúng requestId, chứ không chỉ complete hoặc phát ID cũ?
5. **Kiểm tra vị trí toán tử:** takeUntil trong inner hay ngoài toàn bộ effect?
6. **Gọi search lại sau hủy:** Effect có còn nhận trigger không?
7. **Destroy component fixture khi GET pending:** request có unsubscribe không?
8. **Kiểm tra DI scope:** store được provide tại component hay bị root-provided?
9. **Kiểm tra source ngoài:** có custom subscribe, timer hoặc WebSocket không có cleanup?
10. **Kiểm tra UI OnPush:** template có dùng store.view() hay đang giữ một bản loading riêng?
11. **Viết test regression:** tái hiện chính xác thứ tự các thao tác trước khi sửa bug.

### Điều chưa thể suy ra từ một HTTP testing backend

- Server có xử lý một POST trước khi client abort hay không.
- Một request có được proxy/CDN cache trong môi trường production hay không.
- Backend schema luôn đúng, không có field nhạy cảm hoặc ID mâu thuẫn.
- Nguồn dữ liệu từ WebSocket có luôn hợp tác unsubscribe hay không.
- Router thực tế có destroy component trong mọi trường hợp navigation hay không.

Cần contract/integration tests phù hợp khi những vấn đề này ảnh hưởng nghiệp vụ hoặc an toàn dữ liệu.

## 32. Bài tập thực hành và tự đối chiếu

Mỗi bài là **một tình huống độc lập**. Không cộng dồn số request, trạng thái hoặc thời gian giữa các bài. Hãy tự viết code/test trước khi đọc phần tự đối chiếu.

### Bài tập A — Chuyển từ idle sang loading

State ban đầu idle. User gọi search("signal"). Effect cấp requestId=1.

**Yêu cầu:** State hợp lệ ngay sau Started là gì?

**Tự đối chiếu:** **status=loading, query="signal", active={query:"signal",requestId:1}, items=[], error=null**. Assert S1–S5, không chỉ isLoading=true.

### Bài tập B — Empty success

GET trả HTTP 200 với array rỗng.

**Yêu cầu:** UI nên hiện lỗi hay trạng thái không có kết quả?

**Tự đối chiếu:** **status=success, items=[]**, isEmpty=true; không phải error. Test view.isEmpty và error=null.

### Bài tập C — Lỗi tới muộn

~~~text
Started A(requestId=7)
Started B(requestId=8)
Failed A(requestId=7)
~~~

**Yêu cầu:** State sau bước ba là gì?

**Tự đối chiếu:** **loading của B**. Updater failed kiểm tra status loading và active.requestId khớp. Nếu query giống nhau nhưng requestId khác, cũng phải bỏ failure cũ.

### Bài tập D — Cancel rồi success trễ

~~~text
Started A
Canceled A
Succeeded A
~~~

**Yêu cầu:** Có được nhận thành công không?

**Tự đối chiếu:** Không. State còn **canceled** vì active đã null; updater succeeded trả state cũ. Song song, Effect phải unsubscribe HTTP khi Cancel.

### Bài tập E — Chỉ gọi canceled updater

Component bấm Hủy và gọi store.canceled(requestId) trực tiếp, UI tắt spinner, nhưng GET vẫn pending.

**Yêu cầu:** Thiếu bước gì?

**Tự đối chiếu:** Chỉ đổi state chưa hủy HTTP. Dùng **store.cancel()** điều phối updater và **cancelRequest$.next(id)** cho takeUntil; test cả status=canceled và TestRequest.cancelled=true.

### Bài tập F — Outer takeUntil

Một Effect viết takeUntil(cancel$) **sau switchMap nhưng ngoài inner**.

**Yêu cầu:** Điều gì xảy ra nếu user cancel rồi search lại?

**Tự đối chiếu:** Outer effect có thể complete; trigger sau không được xử lý. Đặt takeUntil trong inner HTTP hoặc design lại vòng đời. Test Cancel → Search → Success.

### Bài tập G — HTTP 500 khiến Effect ngừng

Một ComponentStore.effect bắt lỗi ở outer rồi trả EMPTY. Sau failure, user search query mới nhưng không có HTTP.

**Yêu cầu:** Test tối thiểu?

**Tự đối chiếu:** Trigger GET A, req.flush(status=500), assert error; trigger GET B, http.expectOne(B), flush success, assert success. CatchError nên ở inner request.

### Bài tập H — Query trùng nhưng retry mới

Hai lần search("rxjs") liên tiếp không có trigger nào được xử lý lần hai vì distinctUntilChanged(query).

**Yêu cầu:** Đổi thiết kế thế nào?

**Tự đối chiếu:** Phân biệt input typing (có thể debounce/dedup) với **explicit Search/Retry command** (mỗi lần là lượt mới). Không áp distinctUntilChanged lên mọi request có chủ đích; cấp requestId mới mỗi lần.

### Bài tập I — Teardown theo component

ComponentSearchStore được providedIn root. Component đã destroy nhưng HTTP còn pending.

**Yêu cầu:** Sửa owner và cách test?

**Tự đối chiếu:** Cung cấp store ở **component providers** (ví dụ provideComponentStore). Tạo fixture, search, expectOne, fixture.destroy(), expect(request.cancelled).toBeTrue(). Nếu store chia sẻ nhiều consumer, cần thiết kế refCount/ownership khác.

### Bài tập J — Hai panel độc lập

Panel A và Panel B cùng search. User đóng A, B vẫn cần kết quả.

**Yêu cầu:** Phải test điều gì?

**Tự đối chiếu:** Hai store instances khác reference; destroy/cancel A hủy request A nhưng request B vẫn pending/được flush và state B success. Không dùng root singleton cho local UI state nếu không có chia sẻ chủ đích.

### Bài tập K — Promise không hợp tác cancellation

Một SDK trả Promise đã khởi chạy, effect chuyển nó bằng from(Promise).

**Yêu cầu:** Unsubscribe có ngừng Promise gốc không?

**Tự đối chiếu:** Không nhất thiết. RxJS subscriber không nhận emission sau unsubscribe, nhưng Promise vẫn có thể tính toán/tác động bên ngoài. Nếu SDK có AbortSignal/cancel handle, tích hợp tại boundary; dù vậy updater vẫn cần guard.

### Bài tập L — Retry delay bị bỏ sót

GET gặp 503, đang chờ timer 500 ms trước attempt mới. User cancel, nhưng timer vẫn mở HTTP.

**Yêu cầu:** Toán tử nào sai scope?

**Tự đối chiếu:** takeUntil chưa bao toàn bộ retry delay. Đặt takeUntil trên **inner logical request sau retry**, test bằng fakeAsync/tick hoặc TestScheduler và kiểm tra attempts không tăng sau cancel.

### Bài tập M — NgRx ComponentStore destroy$

Một unit test gọi store.ngOnDestroy() nhưng sau đó tiếp tục gọi updater và đọc state như một store đang sống.

**Yêu cầu:** Cách kiểm tra lifecycle đúng hơn?

**Tự đối chiếu:** Destroy **component fixture/injector owner**, assert destroy$ emit/complete và HTTP unsubscribe; không tiếp tục điều khiển một store đã bị destroy như runtime bình thường. Dùng một store mới cho test tiếp theo.

### Bài tập N — Monitoring nhầm finalize

Reporter coi finalize là HTTP success. User cancel, reporter ghi success nhưng UI canceled.

**Yêu cầu:** Vì sao sai và cách sửa?

**Tự đối chiếu:** finalize chạy khi complete, error hoặc unsubscribe. Ghi success khi có **next/result hợp lệ**, failure khi HTTP error, cancel khi unsubscribe trước terminal outcome và có policy phân loại. Không tự suy diễn người dùng bấm Hủy chỉ vì finalize chạy.

### Bài tập O — Deep-freeze

Một updater push trực tiếp item vào state.items rồi return state cũ.

**Yêu cầu:** Test nào bắt lỗi?

**Tự đối chiếu:** Freeze snapshot (bao gồm items array) trước update, gọi updater và assert reference/old state không thay. Kiểm tra selectSignal/selector behavior, không chỉ giá trị array cuối.

### Bài tập P — Thời gian ảo

Source cold phát Product ở frame 5; notifier Cancel phát ở frame 2.

**Yêu cầu:** Output của source.pipe(takeUntil(cancel)) là gì?

**Tự đối chiếu:** **Complete tại frame 2, không phát Product**. Marble output **--|**, source subscription **^-!** nếu bắt đầu frame 0.

### Bài tập Q — Tạo hai HTTP cho một click

Một component subscribe trực tiếp vào API search và đồng thời gọi store.search(query) cho cùng query.

**Yêu cầu:** Vì sao có thể thấy hai GET?

**Tự đối chiếu:** HttpClient GET Observable thường cold, mỗi subscription tạo HTTP riêng. Chọn một data owner; dùng ComponentStore Effect quản HTTP và selectors cho UI, hoặc dùng cache/share có policy rõ nếu nhiều consumer cần chia sẻ.

### Bài tập R — OnStoreInit/OnStateInit

Store có hai hooks; component cũng gọi search trong ngOnInit; mỗi lần mở trang thấy hai GET cùng query.

**Yêu cầu:** Kiểm thử và sửa?

**Tự đối chiếu:** Hook call count phải là một mỗi store instance; xác định ai phát **initial search**, không để hook và component cùng sở hữu command. Test http.expectOne thay vì accept hai requests; nếu cần load từ route, thống nhất owner param/query.

### Bài tập S — Chỉ assert state cuối

Một test chạy 300 steps, ở bước 120 có loading/active=null, bước 121 Reset, cuối cùng idle hợp lệ.

**Yêu cầu:** Vì sao test xanh vẫn có bug?

**Tự đối chiếu:** Reset che lỗi transition tạm thời. Assert bất biến **sau từng bước** và log seed/step/action để tái hiện.

### Bài tập T — Mutation nguy hiểm

Người dùng nhấn Pay hai lần; developer dùng switchMap vì “chỉ cần request mới nhất”.

**Yêu cầu:** Có thể coi POST cũ đã bị rollback khi unsubscribe không?

**Tự đối chiếu:** Không. Server có thể đã nhận và thực hiện POST. Phải chọn concurrency policy phù hợp, idempotency key và kiểm tra transaction status; test client cancellation không chứng minh backend rollback.


## 33. Checklist trước khi đưa ComponentStore vào production

### A. Phạm vi state và owner

1. ComponentStore được **provide ở đúng phạm vi** component, route hoặc shared service chưa?
2. Có tránh **providedIn: root** cho một state UI thực sự chỉ thuộc một widget không?
3. Nếu có hai panel cùng loại, chúng có state/HTTP độc lập khi nghiệp vụ yêu cầu không?
4. Nếu dữ liệu được chia sẻ, có **owner và refCount/cache policy** thay vì chia sẻ toàn bộ loading/selection ngoài ý muốn không?
5. Component destroy có dẫn đến **ComponentStore.ngOnDestroy** không?
6. Có test **fixture.destroy()** khi HTTP còn pending không?
7. Có kiểm tra **destroy$**, **state$ completion** và cleanup của external subscription không?
8. Có tránh gọi method trên một ComponentStore đã destroy trong workflow bình thường không?
9. Có phân biệt **component destroy** với **Router NavigationStart**, route reuse và navigation bị guard từ chối không?
10. Nếu sử dụng **OnStoreInit/OnStateInit**, có dùng provideComponentStore và test số lần khởi tạo không?

### B. State transition và updater

11. State có phân biệt **idle/loading/success/error/canceled** rõ ràng không?
12. **Success([])** có được coi là thành công rỗng, không phải error không?
13. Khi loading, active có khác null và khớp query không?
14. Sau terminal outcome, active có trở về null không?
15. Khi không ở error, trường error có là null không?
16. Nếu chọn policy xóa kết quả cũ, items có rỗng ngoài success không?
17. Các updater có **thuần, bất biến**, không gọi I/O/Date.now/Router không?
18. Có test **reference của snapshot trước không bị mutate** không?
19. Có **requestId** mới cho mỗi lần Search/Retry chủ động, kể cả cùng query không?
20. **Succeeded/Failed** có guard cả requestId và query không?
21. Cancel của request cũ có trở thành no-op đối với request mới không?
22. Cancel sau success/error có tránh xóa kết quả hợp lệ không?
23. Reset có đưa tất cả field liên quan về trạng thái ban đầu cùng lúc không?
24. Có test after-each-transition invariant thay vì chỉ state cuối không?
25. Có negative tests chứng minh helper kiểm tra bất biến thực sự bắt được state hỏng không?
26. Có tránh lạm dụng patchState với union state khiến status và error/active mâu thuẫn không?
27. Các selector có **thuần**, không dispatch, không gọi API, không mutate array không?

### C. Effect và xử lý lỗi

28. Tên effect có rõ semantics **one current search** hay **multiple independent requests** không?
29. Đã chọn **switchMap** khi query mới thay query cũ chưa?
30. Nếu nhiều entity độc lập, có tránh dùng global switchMap và chọn per-key policy không?
31. **catchError** có nằm ở inner HTTP để effect còn nhận trigger sau lỗi không?
32. Có dùng **defer** hoặc adapter phù hợp khi SDK có thể throw đồng bộ lúc tạo Observable không?
33. Lỗi có được chuyển thành **SafeError** thay vì lưu HttpErrorResponse raw không?
34. Có tránh tạo hai subscriptions tới cold GET cho cùng command không?
35. Có test **request count, URL/query params** và response mapping không?
36. Có test **HTTP 500 → search mới → success** không?
37. Có test **network error status 0 khác canceled** không?
38. Có tách nguồn input typing (debounce/dedup) khỏi explicit Search/Retry command không?
39. Có tránh dùng **finalize** làm điều kiện báo success hoặc failure không?
40. Với POST/mutation, có idempotency/reconciliation thay vì tin unsubscribe rollback không?

### D. Cancellation và teardown

41. Hủy do query mới có unsubscribe đúng HTTP cũ không?
42. **Cancel command** có vừa cập nhật state, vừa phát notifier cho HTTP không?
43. Stop notifier có filter đúng requestId, tránh cancel nhầm request mới không?
44. **takeUntil** có nằm ở inner work, không hoàn tất outer effect vĩnh viễn không?
45. Notifier có **next** khi cancel, không chỉ complete rỗng không?
46. Sau Cancel, user có thể Search lại bình thường không?
47. Sau Reset, GET pending có được abort và state trở về idle không?
48. Khi destroy store, **pending HTTP** có canceled=true không?
49. Nguồn **Observable trigger** được effect nhận có ngừng được subscribe sau destroy không?
50. Các subscriptions thủ công trong component có takeUntilDestroyed/owner cleanup không?
51. Retry delay/backoff có được hủy cùng logical work không?
52. Polling timer và inner HTTP có dừng cùng nhau không?
53. WebSocket/EventSource/custom SDK có teardown function và owner rõ không?
54. Có test custom Observable cleanup bằng teardown spy không?
55. Có tránh diễn giải unsubscribe là server rollback không?

### E. Kiểm thử Angular và chất lượng vận hành

56. Có test **OnPush DOM** với selectSignal sau state update không?
57. Có test **hai store instances** để phát hiện singleton scope sai không?
58. Có test hook init nếu store cần tự động tải dữ liệu ban đầu không?
59. Có TestScheduler hoặc fakeAsync cho những luồng **debounce/retry/polling** không?
60. Có phân biệt test updater thuần, HTTP integration và component lifecycle không?
61. Có ấn định seed cho randomized tests và assert sau mỗi bước không?
62. Khi test fail có thể tái hiện bằng requestId, command sequence và seed không?
63. Log/test fixtures có dùng **dữ liệu giả**, không chứa customer PII/token/headers không?
64. Monitoring có phân biệt **success, error, canceled, superseded, owner destroy** không?
65. Có giới hạn số retries, polling frequency và concurrency để không gây tải backend không?
66. Có owner cụ thể chịu trách nhiệm sửa state contract, Effect và teardown test khi feature thay đổi không?

## 34. Kết luận: phải kiểm thử đủ ba ranh giới

Một ComponentStore có thể trông ngắn gọn nhưng vẫn sai nếu chỉ kiểm tra kết quả cuối:

~~~text
Input / Trigger
     |
     v
ComponentStore.effect
     |
     +-- started updater -> state loading
     |
     +-- HTTP / retry / stream
     |       |
     |       +-- Success -> succeeded updater
     |       +-- Error   -> failed updater
     |       +-- Cancel  -> unsubscribe
     |
     v
State + selectors
     |
     v
Angular Signal / OnPush template

Bảo vệ thứ nhất:
  Updater guard requestId + query
  -> không nhận stale outcome

Bảo vệ thứ hai:
  RxJS switchMap + inner takeUntil
  -> hủy đúng work theo command

Bảo vệ thứ ba:
  Component/DI owner -> ComponentStore.ngOnDestroy
  -> dọn effect subscriptions và HTTP pending
~~~

**Ba lớp kiểm thử không thay thế nhau:**

1. **State transition tests** chứng minh status, items, error và active hợp lệ qua mọi input, kể cả cancel/error/late outcomes. Đây là nền tảng của sự nhất quán.
2. **Effect/HTTP tests** chứng minh yêu cầu thực sự được gọi, lỗi được catch ở inner, request cũ được cancel và Effect còn xử lý được trigger mới.
3. **Teardown/ownership tests** chứng minh component destroy hoặc store destroy làm các subscriptions dừng, không giữ HTTP/timer/WebSocket ngoài vòng đời dự kiến.

**NgRx ComponentStore** phù hợp với state cục bộ có ownership rõ. **RxJS** biểu diễn công việc bất đồng bộ và cleanup. **Signals** giúp template Angular đọc state mà không cần thêm một nguồn dữ liệu mới. Điều quan trọng nhất không phải số dòng code, mà là có thể chứng minh: **đúng trạng thái, đúng lượt request, đúng vòng đời và không còn side effect mồ côi**.

### Tài liệu chính thức để đối chiếu theo phiên bản dự án

- [NgRx ComponentStore API](https://ngrx.io/api/component-store/ComponentStore)
- [NgRx ComponentStore guide](https://ngrx.io/guide/component-store)
- [NgRx ComponentStore lifecycle](https://ngrx.io/guide/component-store/lifecycle)
- [NgRx provideComponentStore API](https://ngrx.io/api/component-store/provideComponentStore)
- [NgRx Operators: tapResponse](https://ngrx.io/api/operators/tapResponse)
- [Angular HttpClient Testing](https://angular.dev/guide/http/testing)
- [Angular RxJS interop](https://angular.dev/ecosystem/rxjs-interop)
- [RxJS TestScheduler](https://rxjs.dev/api/testing/TestScheduler)

**Phạm vi bước viết:** Những đoạn mã và test trong bài là ví dụ học tập để hiểu hợp đồng state, Effect và teardown. **Chưa chạy build, test tích hợp hoặc vòng Content QA chuyên môn** trong bước tạo Markdown; các bước kiểm tra tiếp theo sẽ xác minh tính phù hợp với phiên bản Angular/NgRx thực tế của dự án.

















