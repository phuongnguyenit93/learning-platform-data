# Phân tích vòng phản hồi giữa effect, form, router và store

Khi người dùng nhập từ khóa vào một Reactive Form, Angular cập nhật URL, NgRx Store giữ query, NgRx Effect gọi API và một Angular Signal effect đồng bộ lại Form, ứng dụng có thể tạo **vòng phản hồi**. Biểu hiện thường gặp là nhiều GET trùng nhau, số navigation tăng bất thường, thao tác Back không như dự kiến và loading nhấp nháy. Không nên kết luận lỗi nằm ở HttpClient trước khi truy dấu từng cạnh giữa Form, Router, Store và Effect.

Bài **“Phân tích vòng phản hồi giữa effect, form, router và store”** thuộc chương **Hiệu năng và chẩn đoán** trong module **ANGULAR_REACTIVE_PROGRAMMING**. Phạm vi module: tổ chức trạng thái và luồng sự kiện Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm là **điều tra và sửa feedback loops**, không chỉ giảm thời gian debounce. Không có ghi chú đặc biệt hoặc dữ liệu case study riêng.

Các ví dụ dùng Angular standalone, Router, Reactive Forms, Signals, NgRx Store/Effects và RxJS; cần đối chiếu API theo phiên bản dự án. Tên file trong code chỉ minh họa cách tổ chức, không đòi hỏi tạo thêm file.

## 1. Mục tiêu học tập

1. Phân biệt vòng lặp logic với các emissions hợp lệ và retry có chủ đích.
2. Vẽ đồ thị các cạnh **read → write → event → read** giữa Form, Router, Store và Effect.
3. Chọn đúng **source of truth** và **single writer** cho query, state và HTTP.
4. Dùng silent hydration, equality guard, normalization và debounce đúng nghĩa.
5. Tách đường **user intent → Router commit → Store action → API outcome**.
6. Tránh dùng Angular Signal effect làm cơ chế sao chép state hai chiều.
7. Instrument action, navigation, request version, HTTP và teardown một cách không xâm lấn.
8. Kiểm thử Back/Forward, query trùng, reset, navigation bị hủy, cancel và response cũ.
9. Phân tích reference churn, subscriptions bị rò rỉ và render thừa.
10. Đo tác động sau sửa bằng số navigation attempts, Store actions, GETs và rendering.

## 2. Vòng phản hồi khác luồng dữ liệu một chiều như thế nào?

Luồng hợp lệ:

~~~text
User input
  -> FormControl.valueChanges
    -> Router.navigate
      -> ActivatedRoute.queryParamMap
        -> SearchActions.queryFromUrl
          -> NgRx reducer / Search Effect
            -> HTTP -> Success/Failed
              -> Store selectors -> UI
~~~

Vòng phản hồi:

~~~text
Form.valueChanges
  -> Router.navigate
    -> Route.queryParamMap
      -> Store QueryFromUrl
        -> Store query Signal
          -> Angular effect()
            -> Form.setValue(query)  [emitEvent:true mặc định]
              -> Form.valueChanges
                -> Router.navigate
                  -> ...
~~~

Một vòng khác không cần Form:

~~~text
Route.queryParamMap
  -> Store QueryFromUrl
    -> NgRx Effect nhận QueryFromUrl
      -> Router.navigate(q)
        -> Route.queryParamMap
          -> ...
~~~

Vòng không nhất thiết chạy vô hạn ngay. Router có thể bỏ qua cùng URL, một equality guard có thể tạm ngăn, debounce trì hoãn tác động, hoặc HTTP callback xảy ra sau một khoảng thời gian. Các dấu hiệu như **navigation attempt trùng, lịch sử trình duyệt dài, API nhiều lần và CPU tăng** đều đáng điều tra.

### 2.1. Thuật ngữ

| Thuật ngữ | Ý nghĩa | Dấu hiệu |
| --- | --- | --- |
| **Node** | Form, Router, Store, Signal, API | Giá trị được đọc/ghi |
| **Edge** | Subscription/callback chuyển event | Trace source → destination |
| **Cycle** | Đường có thể quay lại node trước | Sự kiện lặp |
| **Echo** | Value từ tầng đích phản ngược thành user event | Route → Form → Route |
| **Amplification** | Một intent gây nhiều tác vụ quá mức policy | 1 edit → 3 GET |
| **Single writer** | Một tầng có quyền commit field | URL sở hữu query |
| **Idempotence** | Value không đổi không tạo tác động mới | Same query → no-op |
| **Stale outcome** | Kết quả của request cũ | Wrong version |

### 2.2. Các sự kiện lặp hợp lệ

- Hai observers nhận cùng một Observable value là fan-out bình thường.
- Một navigation có nhiều Router events; không đếm từng event là một navigation.
- Một Store action có thể cập nhật nhiều selectors; không có nghĩa dispatch nhiều action.
- Một nút **Refresh** có thể cố ý yêu cầu API cùng query thêm lần nữa.
- Retry có giới hạn có thể tạo nhiều HTTP attempts cho một logical request.
- Form async validator có thể phát PENDING/VALID theo thiết kế.

Kết luận dựa trên **hợp đồng nghiệp vụ và số đếm đúng tầng**, không đơn thuần nhìn thấy console.log lặp.

## 3. Ai sở hữu query: Form, Router hay Store?

Với trang tìm kiếm bookmark được, chọn **URL đã commit** làm nguồn sự thật cho query. FormControl sở hữu văn bản đang gõ; NgRx Store sở hữu request status và products; NgRx Effect sở hữu HTTP subscription.

| Field | Canonical owner | Writer | Consumer |
| --- | --- | --- | --- |
| Query đã xác nhận | Router queryParamMap | Router theo user intent | Form/Store/Effect |
| Query đang gõ | FormControl | User, route hydration im lặng | Component bridge |
| Status, products, error | NgRx state | Reducer | Selectors/Signals |
| Request đang chạy | NgRx Effect | switchMap inner | Diagnostics |
| Request version | Route bridge | Một version mỗi route commit | Reducer/Effect |
| Back/Forward | Browser/Router | Navigation | Form/Store |
| UI view model | Selector/computed | Không cần writer thứ hai | Template |

~~~mermaid
flowchart LR
  U["Người dùng"] --> F["FormControl"]
  F -->|"propose"| R["Router"]
  R -->|"committed query"| B["Route bridge"]
  B -->|"setValue emitEvent:false"| F
  B -->|"QueryFromUrl"| S["NgRx reducer"]
  B -->|"QueryFromUrl"| E["NgRx Effect"]
  E -->|"HTTP outcome"| S
  S --> V["Selector / Signal / UI"]
~~~

Cạnh Router → Form phải là **silent hydration**, không được tạo valueChanges. Store không được tự điều hướng Router để ghi lại query vừa nhận. Đây là cách bẻ đường phản hồi mà vẫn giữ khả năng nhập liệu và Back/Forward.

### 3.1. Source of truth phụ thuộc nghiệp vụ

- Query bookmark/share: URL thường canonical.
- Form draft chưa Apply: Form local hoặc ComponentStore canonical.
- Shopping cart: NgRx Store/server thường canonical, URL chỉ giữ resource identity.
- Document version: server có thể canonical, URL chứa ID.

**Không áp dụng một quy tắc cho mọi field.** Mỗi field cần hợp đồng writer và commit riêng.

### 3.2. Hợp đồng số lần tác vụ (dữ liệu giả định)

| Tình huống độc lập | Navigation attempts do bridge tạo | QueryFromUrl actions | GET |
| --- | ---: | ---: | ---: |
| Mở /products?q=signals | 0 | 1 | 1 |
| Nhập q mới, ngừng 250 ms, route commit | 1 | 1 | 1 |
| Router phát lại q giống trước | 0 | 0 | 0 |
| Bấm Back đến q khác | 0 | 1 | 1 |
| Nhập q tương đương URL hiện tại | 0 | 0 | 0 |
| Xóa hết q và commit URL rỗng | 1 | 1 | 0 |
| Nhấn Refresh cùng q bằng command riêng | 0 | 0 QueryFromUrl | 1 |

Các số đếm **là kỳ vọng theo thiết kế** khi một bridge và một effect hoạt động, không retry/prefetch và navigation thành công; không phải kết quả đo từ ứng dụng thật.


## 4. Những API dễ tạo cạnh phản hồi

### 4.1. FormControl.setValue, patchValue, reset và enable/disable

Khi FormControl bị cập nhật bằng code, các Observable valueChanges/statusChanges mặc định có thể phát giá trị. Một bridge đọc Router rồi setValue mà không suy xét sẽ khiến Form subscriber hiểu việc phục hồi URL như hành động chỉnh sửa của người dùng.

~~~typescript
// Không dùng nếu valueChanges đang gọi Router.navigate:
queryControl.setValue(queryFromUrl);

// Phục hồi UI từ URL đã commit, không emit user-edit event:
queryControl.setValue(queryFromUrl, { emitEvent: false });
~~~

**emitEvent:false** không làm form mất giá trị mới; nó chỉ ngăn emission của thao tác lập trình đó. Tương tự, reset và enable/disable cũng cần cân nhắc emitEvent khi là hydration. Khi xử lý **FormGroup**, sự kiện valueChanges từ control con có thể xảy ra trước khi value tổng hợp của group được cập nhật; hãy lắng nghe đúng cấp và kiểm tra atomic update nếu nhiều filter cùng đổi.

### 4.2. ActivatedRoute và Router.navigate

Router.navigate là **yêu cầu điều hướng** và trả Promise; không phải URL đã được commit ngay. Guard có thể chặn, redirect có thể thay đích và một navigation có thể bị hủy bởi navigation sau.

- **NavigationStart:** bắt đầu một navigation attempt, không phải data đã commit.
- **NavigationEnd:** thành công; nhưng một trường query có thể vẫn giống trước.
- **NavigationCancel, NavigationError, NavigationSkipped:** phân biệt rõ; Skipped có thể là cùng URL.
- **onSameUrlNavigation:ignore:** mặc định thường bỏ qua cùng URL; không được dựa vào đó để chữa các side effects do Form/Store đã phát.
- **replaceUrl:true:** ghi đè history entry thay vì tạo entry mới, hữu ích cho search-as-you-type; không ngăn vòng.
- **queryParamsHandling:merge:** giữ các query params khác, cần thiết khi chỉ đổi q.
- **q:null:** xóa key q khi navigate; ngược với q rỗng dạng string nếu muốn URL canonical không có key.
- **route.snapshot:** chỉ là snapshot; nếu cần theo dõi Back/Forward, dùng queryParamMap Observable.

### 4.3. NgRx Store và Effects

Reducer là transition thuần, không gọi Router. Một NgRx Effect xử lý QueryFromUrl nên gọi API rồi phát Success/Failed, **không tự navigate lại q**. Nếu hiện có một Effect hai chiều Store → Router để “đồng bộ”, phải xác định rõ ai là writer, khi nào có explicit navigation intent, và loại bỏ đường tự sao chép phản hồi.

### 4.4. Angular Signals effect()

Angular effect() theo dõi **Signal reads đồng bộ** và chạy lại khi dependency thay đổi. Nó thích hợp cho đồng bộ với API imperative ngoài hệ thống Signals hoặc logging có kiểm soát, không phải cách mặc định để truyền state từ Signal sang Signal/Form/Router.

~~~typescript
// PHẢN VÍ DỤ: sao chép Store Signal sang Form bằng effect.
effect(() => {
  const query = storeQuerySignal();
  queryControl.setValue(query); // Mặc định emitEvent:true.
});

// Khi valueChanges -> Router -> Store, đường feedback đóng lại.
~~~

**computed()** dùng để suy ra value đọc được mà không tạo writer. **untracked()** chỉ bỏ dependency tracking cho Signal reads; nó **không** ngăn Form emits, Router navigations hoặc Store dispatch. Dùng untracked để che vòng mà chưa sửa hướng ghi là không đủ.

### 4.5. AsyncPipe, toSignal và shareReplay

Một subscription mới từ AsyncPipe hoặc toSignal có thể gọi lại cold HTTP nếu Observable identity không ổn định. Hai HTTP GET chưa chắc là vòng Form → Router → Store: chúng có thể là **hai subscriptions vào cold source**.

~~~typescript
// PHẢN VÍ DỤ: mỗi method call tạo một chain mới.
getProducts() {
  return this.http.get('/api/products').pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}
~~~

Nếu hai consumer gọi getProducts() riêng, có thể có hai GET. Khi chẩn đoán, phân biệt **action trùng** và **subscription trùng** bằng đếm Actions, HTTP requests và upstream subscriptions. Cần cùng Observable instance hoặc cache theo key nếu business yêu cầu chia sẻ.

## 5. Đọc đồ thị read/write để tìm cạnh khép kín

| Thành phần | Đọc | Ghi | Thức tỉnh ai? |
| --- | --- | --- | --- |
| Form subscription | valueChanges | Router.navigate | Router |
| Route bridge | queryParamMap | setValue + dispatch | Form nếu emitEvent=true, Store |
| Reducer | QueryFromUrl action | SearchState | Selector/Signal |
| Signal effect | Store selector Signal | Form hoặc Router | Form/Router |
| Search Effect | QueryFromUrl | HTTP + result action | Reducer |
| Template | Selector/Signal | DOM | Không phát business command |

Tìm đường **Form → Router → Route → Store → Signal effect → Form**. Bẻ cạnh bằng **Route → Form im lặng** và **cấm Store selector tự navigate** thay vì thêm delay để vòng chậm đi.

### 5.1. Mười bất biến cho thiết kế và test

1. **Single writer:** chỉ bridge nhận user intent đề xuất URL query.
2. **Silent hydration:** route → Form không phát valueChanges.
3. **Idempotence:** q tương đương URL hiện tại không tạo navigation.
4. **Commit semantics:** QueryFromUrl chỉ đến từ route canonical.
5. **Latest wins:** query mới hủy HTTP cũ.
6. **Stale guard:** Success/Failed version cũ không ghi Store.
7. **Cleanup:** bridge destroy dọn subscriptions Form/Route.
8. **Non-interference:** diagnostics không dispatch, navigate hoặc subscribe API dư.
9. **History:** search-as-you-type không đẩy nhiều entries không mong muốn.
10. **Privacy:** không đưa token/PII vào query URL, action log hoặc trace.

### 5.2. Timeline của một bug giả định

~~~text
00.0ms  FORM_CHANGED        q=signals    origin=user
00.1ms  NAV_ATTEMPT         q=signals    attempt=1
12.0ms  NAV_END             q=signals    navId=42
12.2ms  QUERY_FROM_URL      q=signals    version=7
12.4ms  FORM_SET_VALUE      q=signals    emitEvent=true
12.5ms  FORM_CHANGED        q=signals    origin=echo
12.6ms  NAV_ATTEMPT         q=signals    attempt=2
13.0ms  NAV_SKIPPED         same URL
13.4ms  QUERY_FROM_URL      q=signals    version=8  [một code path sai]
13.5ms  API_GET_START       q=signals    version=8
~~~

**Đây là dữ liệu minh họa, không phải profiling thật.** Dòng FORM_SET_VALUE cho thấy cạnh đóng vòng. Nếu còn một handler dispatch từ NavigationSkipped, lại có action/version mới dù route canonical không thay đổi. Phải sửa cả hai chỗ thay vì chỉ kiểm tra số GET cuối.

### 5.3. Không sửa bằng một cờ boolean chung thiếu semantics

~~~typescript
// Dễ sai nếu nhiều callback hoặc async navigation chồng lấn:
let syncing = false;

route$.subscribe((value) => {
  syncing = true;
  form.setValue(value);
  syncing = false;
});

form.valueChanges.subscribe((value) => {
  if (!syncing) {
    navigate(value);
  }
});
~~~

Cờ trên chỉ hoạt động trong một cửa sổ đồng bộ hẹp. Khi có debounce, Promise navigation, user edit đồng thời hoặc subscriber khác, **syncing=false** có thể xảy ra trước callback echo. **emitEvent:false**, source ownership và equality guard là biểu diễn rõ ràng hơn cho hành vi mong muốn.

## 6. Một hàm normalize, một phép so sánh idempotent

Policy ví dụ: trim hai đầu và gộp whitespace liên tiếp thành một khoảng trắng, **không tự lower-case** vì chưa có bằng chứng domain cho phép.

~~~typescript
// search-query.ts
export function normalizeQuery(
  value: string | null | undefined,
): string {
  return (value ?? '').trim().replace(/\s+/g, ' ');
}

export function shouldNavigateForQuery(
  proposed: string,
  currentUrlQuery: string | null,
): boolean {
  return normalizeQuery(proposed) !==
    normalizeQuery(currentUrlQuery);
}
~~~

~~~typescript
// search-query.spec.ts
describe('normalizeQuery', () => {
  it('chuẩn hóa whitespace ổn định', () => {
    expect(normalizeQuery('  angular   rxjs  '))
      .toBe('angular rxjs');
    expect(normalizeQuery(null)).toBe('');
    expect(normalizeQuery('')).toBe('');
  });

  it('bỏ qua query tương đương URL', () => {
    expect(shouldNavigateForQuery(
      '  signals  ',
      'signals',
    )).toBeFalse();

    expect(shouldNavigateForQuery(
      'signals rxjs',
      'signals',
    )).toBeTrue();
  });

  it('không tự thay đổi letter case', () => {
    expect(shouldNavigateForQuery(
      'RxJS',
      'rxjs',
    )).toBeTrue();
  });
});
~~~

**Không dùng JSON.stringify toàn bộ FormGroup value để so equality**: thứ tự keys, kiểu number/string, undefined/null và các field không liên quan có thể tạo khác biệt không cần thiết. Với nhiều filter, xây **FilterKey** có các field chuẩn hóa và so đúng fields.

## 7. Gắn request version vào action để chống stale data

Khi route commit một query khác, bridge cấp version tăng dần cho **instance của bridge**. Đây không phải navigation ID toàn hệ thống; nếu store/global feature sống qua nhiều bridge instances, cần đảm bảo generation không bị trùng với request cũ còn hoạt động hoặc reset state theo owner. Ví dụ tiếp theo chọn một bridge và một feature instance, với version bắt đầu từ 1.

### 7.1. Actions

~~~typescript
// search.actions.ts
import { createActionGroup, props } from '@ngrx/store';

export interface Product {
  readonly id: string;
  readonly title: string;
}

export const SearchActions = createActionGroup({
  source: 'Search Page',
  events: {
    'Query From Url': props<{
      query: string;
      version: number;
    }>(),
    'Search Succeeded': props<{
      query: string;
      version: number;
      items: readonly Product[];
    }>(),
    'Search Failed': props<{
      query: string;
      version: number;
      code: 'NETWORK' | 'SERVER' | 'UNKNOWN';
    }>(),
  },
});
~~~

### 7.2. State và reducer có guard

~~~typescript
// search.reducer.ts
import { createReducer, on } from '@ngrx/store';
import { SearchActions, Product } from './search.actions';

export interface SearchState {
  readonly query: string;
  readonly version: number;
  readonly status: 'idle' | 'loading' | 'success' | 'error';
  readonly items: readonly Product[];
  readonly errorCode: 'NETWORK' | 'SERVER' | 'UNKNOWN' | null;
}

export const initialSearchState: SearchState = {
  query: '',
  version: 0,
  status: 'idle',
  items: [],
  errorCode: null,
};

export const searchReducer = createReducer(
  initialSearchState,

  on(SearchActions.queryFromUrl, (_s, { query, version }) => ({
    query,
    version,
    status: query ? 'loading' : 'idle',
    items: [],
    errorCode: null,
  } as SearchState)),

  on(SearchActions.searchSucceeded, (
    state, { query, version, items },
  ): SearchState => {
    if (
      version !== state.version ||
      query !== state.query ||
      state.status !== 'loading'
    ) {
      return state;
    }

    return {
      ...state,
      status: 'success',
      items: [...items],
      errorCode: null,
    };
  }),

  on(SearchActions.searchFailed, (
    state, { query, version, code },
  ): SearchState => {
    if (
      version !== state.version ||
      query !== state.query ||
      state.status !== 'loading'
    ) {
      return state;
    }

    return {
      ...state,
      status: 'error',
      items: [],
      errorCode: code,
    };
  }),
);
~~~

**Reducer không gọi Router hoặc HTTP.** QueryFromUrl đồng bộ query/status; outcome chỉ được nhận nếu **version, query và status hiện hành khớp**. Nếu request A bị hủy rồi trả kết quả muộn từ SDK không hợp tác hủy, updater/reducer vẫn có đường bảo vệ cuối.

### 7.3. Lưu ý version phải có phạm vi rõ ràng

Giả định một bridge per feature và store reset theo owner. Với global Store sống lâu hơn component hoặc nhiều tab/panels cùng dispatch action, **counter local có thể bị trùng hoặc thấp hơn version trước**. Cần scope key (feature instance/session/tenant) và generation phù hợp; không dùng một counter cục bộ rồi tuyên bố nó là correlation ID duy nhất toàn hệ thống.


## 8. NgRx Search Effect: API chạy theo URL commit, không viết ngược URL

Effect chỉ nghe **Query From Url** và gọi API. Khi query mới đến, switchMap hủy HTTP cũ; khi query rỗng, Effect cũng phải đi qua switchMap để hủy request cũ trước khi trả EMPTY.

### 8.1. API port

~~~typescript
// search.api.ts
import { Injectable, inject } from '@angular/core';
import {
  HttpClient,
  HttpErrorResponse,
} from '@angular/common/http';
import { Observable } from 'rxjs';
import type { Product } from './search.actions';

@Injectable({ providedIn: 'root' })
export class SearchApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly Product[]> {
    return this.http.get<readonly Product[]>(
      '/api/products',
      { params: { q: query } },
    );
  }
}

export function safeError(
  error: unknown,
): 'NETWORK' | 'SERVER' | 'UNKNOWN' {
  if (!(error instanceof HttpErrorResponse)) {
    return 'UNKNOWN';
  }
  if (error.status === 0) return 'NETWORK';
  if (error.status >= 500) return 'SERVER';
  return 'UNKNOWN';
}
~~~

API trả một cold Observable theo cách dùng GET thông thường. TypeScript generic không phải JSON runtime validator. Nếu response chưa đáng tin, cần validate ở boundary. Không đưa raw HttpErrorResponse, backend stack hoặc token vào Store/trace.

### 8.2. Effect latest-wins

~~~typescript
// search.effects.ts
import { Injectable, inject } from '@angular/core';
import {
  Actions,
  createEffect,
  ofType,
} from '@ngrx/effects';
import {
  EMPTY,
  catchError,
  defer,
  map,
  of,
  switchMap,
} from 'rxjs';

import { SearchActions } from './search.actions';
import { SearchApi, safeError } from './search.api';

@Injectable()
export class SearchEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(SearchApi);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(SearchActions.queryFromUrl),

      switchMap(({ query, version }) => {
        // Query rỗng vẫn cắt request trước.
        if (!query) return EMPTY;

        return defer(() => this.api.search(query)).pipe(
          map((items) =>
            SearchActions.searchSucceeded({
              query,
              version,
              items,
            }),
          ),

          // Inner catchError giữ outer Actions sống.
          catchError((error: unknown) =>
            of(SearchActions.searchFailed({
              query,
              version,
              code: safeError(error),
            })),
          ),
        );
      }),
    ),
  );
}
~~~

**Không thêm navigation vào Effect này.** Nếu Effect nghe QueryFromUrl rồi lại router.navigate cùng query, nó trở thành writer thứ hai cho URL; đó là một cạnh phản hồi dù Router có thể skip same-URL attempt.

~~~typescript
// PHẢN VÍ DỤ để phân tích, không áp dụng:
readonly mirrorUrl$ = createEffect(() =>
  this.actions$.pipe(
    ofType(SearchActions.queryFromUrl),
    tap(({ query }) => {
      void this.router.navigate([], {
        queryParams: { q: query },
      });
    }),
  ),
  { dispatch: false },
);
~~~

Đoạn trên giả định lớp có Router được inject; nó chỉ mô tả lỗi thiết kế. API Effect thật chỉ gọi GET, không emit Router command.

## 9. Component bridge: Form đề xuất URL, Router commit, Store nhận canonical query

Component dưới đây là ví dụ xuyên suốt cho một field q. Route listener hydrate Form im lặng và dispatch Action. Form listener sử dụng debounce 250 ms để đề nghị navigate, **không tự dispatch QueryFromUrl**.

### 9.1. Standalone component

~~~typescript
// search-page.component.ts
import {
  Component,
  DestroyRef,
  inject,
} from '@angular/core';
import {
  FormControl,
  ReactiveFormsModule,
} from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import { Store } from '@ngrx/store';
import {
  Subject,
  distinctUntilChanged,
  map,
  switchMap,
  takeUntil,
  timer,
} from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

import { SearchActions } from './search.actions';
import {
  normalizeQuery,
  shouldNavigateForQuery,
} from './search-query';

@Component({
  standalone: true,
  selector: 'app-search-page',
  imports: [ReactiveFormsModule],
  template:
    '<label>Tìm kiếm <input [formControl]="queryControl"></label>',
})
export class SearchPageComponent {
  readonly queryControl = new FormControl('', {
    nonNullable: true,
  });

  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly store = inject(Store);
  private readonly destroyRef = inject(DestroyRef);

  private readonly routeChanged$ = new Subject<void>();
  private version = 0;
  private navigationAttempt = 0;

  constructor() {
    // Hướng A: URL canonical -> Form và Store.
    this.route.queryParamMap.pipe(
      map((params) => normalizeQuery(params.get('q'))),
      distinctUntilChanged(),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe((query) => {
      // Hủy lần gõ đang debounce khi Router vừa thay query.
      this.routeChanged$.next();

      // Vô hiệu hóa rollback của navigation cũ.
      this.navigationAttempt++;

      this.queryControl.setValue(query, {
        emitEvent: false,
      });

      this.store.dispatch(SearchActions.queryFromUrl({
        query,
        version: ++this.version,
      }));
    });

    // Hướng B: chỉ user edit -> Router proposal.
    this.queryControl.valueChanges.pipe(
      switchMap((raw) =>
        timer(250).pipe(
          map(() => normalizeQuery(raw)),
          // Notifier chỉ dừng timer của một edit,
          // KHÔNG complete cả valueChanges stream.
          takeUntil(this.routeChanged$),
        ),
      ),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe((query) => {
      const current =
        this.route.snapshot.queryParamMap.get('q');

      if (!shouldNavigateForQuery(query, current)) {
        return; // Same normalized q: no-op.
      }

      const attempt = ++this.navigationAttempt;

      void this.router.navigate([], {
        relativeTo: this.route,
        queryParams: {
          q: query === '' ? null : query,
        },
        queryParamsHandling: 'merge',
        replaceUrl: true,
      }).then(
        (committed) => {
          if (!committed) this.restoreIfCurrent(attempt);
        },
        () => this.restoreIfCurrent(attempt),
      );
    });

    this.destroyRef.onDestroy(() => {
      this.routeChanged$.complete();
    });
  }

  private restoreIfCurrent(attempt: number): void {
    if (attempt !== this.navigationAttempt) return;

    // Router từ chối navigation -> UI trở về URL canonical.
    this.queryControl.setValue(
      normalizeQuery(
        this.route.snapshot.queryParamMap.get('q'),
      ),
      { emitEvent: false },
    );
  }
}
~~~

### 9.2. Vì sao dùng takeUntil bên trong switchMap của Form?

Người dùng vừa gõ một query, timer 250 ms đang chờ. Trước khi timer phát, người dùng bấm Back. Nếu không hủy pending timer, một thao tác nhập cũ có thể **ghi đè URL vừa Back đến**. Route listener phát vào routeChanged$, làm inner timer hiện hành ngừng; outer valueChanges vẫn lắng nghe input mới.

### 9.3. Vì sao không đặt distinctUntilChanged sau Form valueChanges?

Route hydration dùng emitEvent:false, nên stream Form không biết giá trị vừa đến từ Back/Forward. Giả sử emission Form cuối là query A, Router Back đổi thành B im lặng, user gõ lại A. Một distinctUntilChanged chỉ nhớ lịch sử Form emissions có thể nuốt A dù URL đang là B. **So query với route snapshot tại thời điểm quyết định navigate** là điều kiện đúng cho ví dụ này.

Ngược lại, trên **route.queryParamMap**, distinctUntilChanged sau normalization hợp lệ: query q không đổi thì không cần action mới dù một query key khác (sort/page) có thể đổi. Nếu search thật phụ thuộc sort/page, phải so một normalized composite key, không chỉ q.

### 9.4. Navigation Promise không phải commit

Router.navigate trả Promise<boolean>; false hoặc rejection có thể do guard/cancel/error. Chỉ khi **route queryParamMap emit canonical query** mới dispatch QueryFromUrl. Nếu navigation thất bại, method restoreIfCurrent dùng snapshot của Route để phục hồi Form im lặng, nhưng chỉ khi attempt vẫn mới nhất.

**Giới hạn:** Trong ứng dụng có redirect/guard phức tạp, cần integration test với Router thật. Token navigationAttempt giúp tránh Promise cũ ghi đè một route commit mới, nhưng không thay server-side validation hay router navigation semantics.

### 9.5. Giới hạn của version local

Một component instance được route reuse có thể giữ counter liên tục. Nhưng nếu component mới được tạo khi **global Store còn giữ version từ instance trước**, một counter local khởi động lại có nguy cơ trùng version. Production cần phiên/generation từ owner rộng hơn hoặc reset state đúng scope. Ví dụ hiện tại giả định **một bridge hiện hành** và state được quản phù hợp với tuổi của nó.


## 10. Tách user intent, URL commit và API outcome bằng timeline

~~~text
T0 Route q=rxjs, Form q=rxjs, Store q=rxjs
T1 User gõ signal; Form đổi, Router/Store vẫn giữ rxjs
T2 Timer 250 ms hết; Form đề xuất navigate(q=signal)
T3 Router xác nhận; queryParamMap emit signal
T4 Bridge setValue(signal, emitEvent:false)
T5 Bridge dispatch QueryFromUrl(signal, version=9)
T6 Reducer set loading, Effect mở GET version=9
T7 API Success(version=9), reducer nhận
T8 Selector/Signal hiển thị products
~~~

Ở T1–T2, Form draft khác query đã commit **không phải inconsistency**. Nếu user bấm Back tại T2, routeChanged$ hủy pending timer để một edit cũ không ghi đè URL mới.

**Hai boundary cần test riêng:**

- **Intent boundary:** một user edit có tạo đúng một navigation proposal không; hydrate Form có zero navigation không?
- **Commit boundary:** URL query thật đổi có tạo đúng một QueryFromUrl action/HTTP không; navigation bị từ chối có zero canonical action mới không?

### 10.1. Tại sao Router.navigate count và NavigationEnd count khác nhau?

router.navigate là **attempt**; một attempt có thể bị guard từ chối, redirect hoặc bị navigation khác thay thế. NavigationEnd là **thành công**, nhưng cùng một q có thể tồn tại qua nhiều navigation tới trang khác. Vì vậy cần cả **navigation attempts, committed navigation IDs và normalized query changes**.

### 10.2. Query rỗng là transition hợp lệ

Khi user xóa q, bridge đề xuất queryParams q:null. Router commit URL không có q, bridge dispatch QueryFromUrl với query rỗng và version mới; reducer về idle, Effect switchMap hủy GET cũ rồi trả EMPTY. Không giữ loading của query trước chỉ vì user xóa ô nhập.

## 11. Event trace: ghi theo boundary và giới hạn dữ liệu

Ghi log rời rạc dễ làm mất quan hệ nhân quả. Trace hữu ích nên có **sequence, timestamp monotonic, loại sự kiện, request version, navigation ID**, và tuyệt đối không ghi raw query/token/PII vào production logs.

### 11.1. Trace có bộ đệm giới hạn

~~~typescript
// reactive-trace.ts
import { Injectable, isDevMode } from '@angular/core';

export type TraceKind =
  | 'form-edit'
  | 'form-hydrate'
  | 'nav-attempt'
  | 'nav-start'
  | 'nav-end'
  | 'nav-cancel'
  | 'nav-skipped'
  | 'nav-error'
  | 'route-commit'
  | 'store-action'
  | 'http-start'
  | 'http-success'
  | 'http-error'
  | 'http-teardown';

export interface TraceRecord {
  readonly sequence: number;
  readonly milliseconds: number;
  readonly kind: TraceKind;
  readonly version?: number;
  readonly navigationId?: number;
  readonly queryLength?: number;
}

@Injectable({ providedIn: 'root' })
export class ReactiveTrace {
  private sequence = 0;
  private readonly records: TraceRecord[] = [];
  private readonly capacity = 200;

  record(entry: Omit<
    TraceRecord, 'sequence' | 'milliseconds'
  >): void {
    if (!isDevMode()) return;

    this.records.push({
      ...entry,
      sequence: ++this.sequence,
      milliseconds: performance.now(),
    });

    if (this.records.length > this.capacity) {
      this.records.shift();
    }
  }

  snapshot(): readonly TraceRecord[] {
    return [...this.records];
  }

  reset(): void {
    this.records.length = 0;
    this.sequence = 0;
  }
}
~~~

Đây là trace **dev-only trong browser**. Khi chạy SSR/server hoặc môi trường thiếu Performance API, inject clock/guard platform; đừng giả định global performance luôn phù hợp. Buffer hữu hạn giúp log không gây memory growth hoặc méo profiling. queryLength không dùng làm identity; khi cần correlation an toàn, dùng **opaque session-local ID**, không hash dữ liệu nhạy cảm bằng thuật toán dễ dò.

### 11.2. Chèn tại đúng boundary, không tạo effect mới để log

~~~typescript
// Các dòng minh họa vị trí trong SearchPageComponent;
// giả định đã inject một ReactiveTrace tên trace.
trace.record({
  kind: 'form-hydrate',
  queryLength: query.length,
  version: this.version,
});

trace.record({
  kind: 'nav-attempt',
  queryLength: query.length,
});

trace.record({
  kind: 'route-commit',
  queryLength: query.length,
  version: this.version,
});
~~~

Đây là **mảnh minh họa**, không phải một class độc lập đã khai báo trace. Trong code thật, record form-hydrate sau setValue im lặng, record nav-attempt chỉ sau equality guard, record route-commit khi q canonical mới emit. **Logger không được dispatch, navigate hoặc subscribe HTTP.**

### 11.3. Router events: group theo navigation ID

~~~typescript
// Mảnh đặt trong injection context của component/service.
import {
  NavigationCancel,
  NavigationEnd,
  NavigationError,
  NavigationSkipped,
  NavigationStart,
  Router,
} from '@angular/router';
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ReactiveTrace } from './reactive-trace';

const router = inject(Router);
const destroyRef = inject(DestroyRef);
const trace = inject(ReactiveTrace);

router.events.pipe(
  takeUntilDestroyed(destroyRef),
).subscribe((event) => {
  if (event instanceof NavigationStart) {
    trace.record({
      kind: 'nav-start',
      navigationId: event.id,
    });
  } else if (event instanceof NavigationEnd) {
    trace.record({
      kind: 'nav-end',
      navigationId: event.id,
    });
  } else if (event instanceof NavigationCancel) {
    trace.record({
      kind: 'nav-cancel',
      navigationId: event.id,
    });
  } else if (event instanceof NavigationSkipped) {
    trace.record({
      kind: 'nav-skipped',
      navigationId: event.id,
    });
  } else if (event instanceof NavigationError) {
    trace.record({
      kind: 'nav-error',
      navigationId: event.id,
    });
  }
});
~~~

**NavigationSkipped** có thể do same URL. Dùng event code phù hợp phiên bản nếu cần phân loại ổn định; không dựa vào reason text vì nội dung có thể đổi. Không log event.url thô nếu URL chứa dữ liệu người dùng.

## 12. Đếm đúng tầng để không đổ lỗi nhầm cho Effect

| Metric | Điểm tăng | Đo được điều gì |
| --- | --- | --- |
| Form edit events | Form.valueChanges thuộc user intent | Số lần input phát |
| Navigate attempts | Trước router.navigate nếu qua guard | Echo/no-op proposals |
| Navigation commits | NavigationEnd, theo navigation ID | Navigation thành công |
| Normalized route changes | queryParamMap sau map + distinct | Query canonical thực đổi |
| QueryFromUrl actions | bridge dispatch | Số trigger effect |
| HTTP source subscriptions | defer/test spy hoặc backend | Số công việc được subscribe |
| HTTP GET | HttpTestingController hoặc Network | Số network attempts |
| HTTP teardown | finalize/cleanup spy | Số subscriptions kết thúc |
| Render work | Angular DevTools/Browser Performance | Chi phí UI |

Khi có retry, một QueryFromUrl action có thể tạo nhiều GET attempts. Khi hai Effects cùng nghe một action, cũng có thể có hai GET. Khi hai components cùng subscribe một cold Observable không share, có thể có hai GET dù chỉ một Store action. **Không đồng nhất action count với HTTP count.**

### 12.1. Traces giả định cho thấy khác biệt

~~~text
user edits:               1
navigate attempts:        3
navigation commits:       1
QueryFromUrl actions:     2
HTTP GETs:                2
~~~

Nếu chỉ assert URL cuối cùng đúng, test vẫn có thể xanh dù **ba attempts** là vấn đề. Cần assert từng boundary. Các con số trên là **một trace giả định để luyện chẩn đoán**, không phải đo production.

### 12.2. Network panel và SSR có thể gây nhiễu

Network GET có thể do cache miss, HTTP retry, route resolver, prefetch, service worker hoặc SSR/hydration. Nếu số GET tăng mà QueryFromUrl actions không tăng, điều tra **subscriptions và network owner** trước khi sửa Form. Dùng request version/correlation ID không nhạy cảm để ghép các bước; không gộp các tình huống độc lập vào một mẫu đếm.


## 13. Instrument inner HTTP để chứng minh teardown

Bảng Network ghi request bị canceled là một dấu hiệu tốt, nhưng muốn biết chính xác **source subscribe lúc nào và bị hủy ở đâu**, nên đo ở boundary của NgRx Effect.

### 13.1. Một biến thể Effect có trace

~~~typescript
// Mảnh thay thế inner Observable trong SearchEffects.
// Giả định SearchEffects đã inject ReactiveTrace tên trace.
return defer(() => {
  this.trace.record({
    kind: 'http-start',
    version,
    queryLength: query.length,
  });

  return this.api.search(query);
}).pipe(
  tap({
    next: () => this.trace.record({
      kind: 'http-success',
      version,
    }),
    error: () => this.trace.record({
      kind: 'http-error',
      version,
    }),
  }),

  map((items) =>
    SearchActions.searchSucceeded({
      query,
      version,
      items,
    }),
  ),

  catchError((error) =>
    of(SearchActions.searchFailed({
      query,
      version,
      code: safeError(error),
    })),
  ),

  finalize(() => {
    this.trace.record({
      kind: 'http-teardown',
      version,
    });
  }),
);
~~~

Đây là **biến thể inner pipeline**, không phải một Effect thứ hai. Với TypeScript, cần import tap/finalize từ RxJS. Hãy giữ outer switchMap và không tạo thêm subscription từ logger.

### 13.2. finalization không đồng nghĩa success hoặc cancel

~~~text
complete bình thường    -> finalize
HTTP error              -> finalize
switchMap unsubscribe   -> finalize
component/owner destroy -> finalize
~~~

Nếu chỉ đếm finalize thì chưa biết request kết thúc vì lý do gì. Muốn phân biệt **success/error/superseded/canceled/destroy**, ghi các events nghiệp vụ riêng và một terminal flag nếu cần. Khi HTTP A bị B thay thế, A có teardown nhưng **không có Success action**.

### 13.3. Performance API chỉ là công cụ đo, không phải điều khiển

Có thể đặt performance.mark lúc bắt đầu logical request và performance.measure ở terminal outcome. Gắn ID/version duy nhất, tránh trùng mark giữa hai instances, và dọn các entries khi đo số mẫu lớn. Đừng đặt Router.navigate hoặc Store.dispatch trong callback đo đạc. Baseline nên được thu trong cùng cấu hình trình duyệt, devtools, network throttling và data size.

## 14. Unit test component bridge với ActivatedRoute giả

Để phát hiện vòng Form → Route → Form, không cần HTTP. Test chỉ cần **ActivatedRoute queryParamMap giả**, **Router.navigate spy** và **Store.dispatch spy**. Nhờ vậy chúng ta có thể assert số lần navigate và dispatch mà không khởi tạo NgRx Effects thật.

### 14.1. TestBed setup

~~~typescript
// search-page.component.spec.ts
import {
  ComponentFixture,
  TestBed,
  fakeAsync,
  tick,
} from '@angular/core/testing';
import {
  ActivatedRoute,
  convertToParamMap,
  ParamMap,
  Router,
} from '@angular/router';
import { Store } from '@ngrx/store';
import { BehaviorSubject } from 'rxjs';

import { SearchPageComponent } from './search-page.component';
import { SearchActions } from './search.actions';

describe('SearchPageComponent route bridge', () => {
  let routeParams$: BehaviorSubject<ParamMap>;
  let routeStub: {
    queryParamMap: ReturnType<
      BehaviorSubject<ParamMap>['asObservable']
    >;
    snapshot: { queryParamMap: ParamMap };
  };
  let routerSpy: jasmine.SpyObj<Router>;
  let storeSpy: jasmine.SpyObj<Store>;

  function emitRoute(q: string | null): void {
    const params = convertToParamMap(
      q === null ? {} : { q },
    );

    // Fake giống behavior Router: snapshot được cập nhật
    // trước khi listener xử lý queryParamMap.
    routeStub.snapshot.queryParamMap = params;
    routeParams$.next(params);
  }

  beforeEach(() => {
    const initial = convertToParamMap({ q: 'alpha' });

    routeParams$ = new BehaviorSubject<ParamMap>(initial);

    routeStub = {
      queryParamMap: routeParams$.asObservable(),
      snapshot: { queryParamMap: initial },
    };

    routerSpy = jasmine.createSpyObj<Router>(
      'Router',
      ['navigate'],
    );
    routerSpy.navigate.and.returnValue(Promise.resolve(true));

    storeSpy = jasmine.createSpyObj<Store>(
      'Store',
      ['dispatch'],
    );

    TestBed.configureTestingModule({
      imports: [SearchPageComponent],
      providers: [
        { provide: ActivatedRoute, useValue: routeStub },
        { provide: Router, useValue: routerSpy },
        { provide: Store, useValue: storeSpy },
      ],
    });
  });

  afterEach(() => {
    routeParams$.complete();
  });

  // Các it tiếp theo dùng chung setup này.
});
~~~

Đoạn này tạo một **fake ActivatedRoute có snapshot và Observable đồng bộ với nhau**. Nếu fake chỉ phát queryParamMap nhưng không cập nhật snapshot, test Form → Router có thể đọc dữ liệu cũ và cho kết quả giả. **Không dùng HTTP testing trong suite này**, vì nó cần chứng minh hướng dữ liệu trước.

### 14.2. Hydrate ban đầu không làm navigate

~~~typescript
it('URL alpha hydrate Form và dispatch đúng một action', fakeAsync(() => {
  const fixture = TestBed.createComponent(SearchPageComponent);
  fixture.detectChanges();

  expect(fixture.componentInstance.queryControl.value)
    .toBe('alpha');

  expect(routerSpy.navigate).not.toHaveBeenCalled();

  expect(storeSpy.dispatch).toHaveBeenCalledTimes(1);
  expect(storeSpy.dispatch).toHaveBeenCalledWith(
    SearchActions.queryFromUrl({
      query: 'alpha',
      version: 1,
    }),
  );

  tick(1000);

  // Không có một echo navigation bị trì hoãn.
  expect(routerSpy.navigate).not.toHaveBeenCalled();

  fixture.destroy();
}));
~~~

**Điểm quan trọng:** Ngay cả sau 1.000 ms, route hydration không được làm phát một Form edit đang debounce. Assertion này bắt lỗi setValue thiếu emitEvent:false.

### 14.3. User edit tạo một navigation proposal, chưa dispatch Store

~~~typescript
it('typing khác URL chỉ navigate sau 250 ms', fakeAsync(() => {
  const fixture = TestBed.createComponent(SearchPageComponent);
  fixture.detectChanges();

  fixture.componentInstance.queryControl
    .setValue('  beta  ');

  tick(249);
  expect(routerSpy.navigate).not.toHaveBeenCalled();
  expect(storeSpy.dispatch).toHaveBeenCalledTimes(1);

  tick(1);
  expect(routerSpy.navigate).toHaveBeenCalledTimes(1);

  const extras = routerSpy.navigate.calls.mostRecent()
    .args[1];

  expect(extras?.queryParams).toEqual({ q: 'beta' });
  expect(extras?.replaceUrl).toBeTrue();

  // Form không được giả vờ rằng URL đã commit.
  expect(storeSpy.dispatch).toHaveBeenCalledTimes(1);

  // Router fake sau đó phát canonical URL beta.
  emitRoute('beta');

  expect(storeSpy.dispatch).toHaveBeenCalledTimes(2);
  expect(storeSpy.dispatch).toHaveBeenCalledWith(
    SearchActions.queryFromUrl({
      query: 'beta',
      version: 2,
    }),
  );

  tick(1000);
  expect(routerSpy.navigate).toHaveBeenCalledTimes(1);

  fixture.destroy();
}));
~~~

Chỉ khi **emitRoute('beta')** được fake, Store mới nhận action thứ hai. Nếu code dispatch ngay trong valueChanges, test này phát hiện qua số lần dispatch trước commit.

## 15. Regression tests: Back, same-value và pending debounce

### 15.1. Back/Forward hydrate im lặng

~~~typescript
it('Back đổi URL, không có navigate ngược', fakeAsync(() => {
  const fixture = TestBed.createComponent(SearchPageComponent);
  fixture.detectChanges();

  emitRoute('previous');

  expect(fixture.componentInstance.queryControl.value)
    .toBe('previous');

  expect(storeSpy.dispatch).toHaveBeenCalledTimes(2);

  tick(500);
  expect(routerSpy.navigate).not.toHaveBeenCalled();

  fixture.destroy();
}));
~~~

Một Back là **Router-origin event**, không phải user edit từ Form. Bridge không được gọi router.navigate để phản chiếu chính giá trị vừa nhận.

### 15.2. Same normalized query không navigate

~~~typescript
it('query tương đương URL là no-op', fakeAsync(() => {
  const fixture = TestBed.createComponent(SearchPageComponent);
  fixture.detectChanges();

  fixture.componentInstance.queryControl
    .setValue('  alpha  ');

  tick(250);

  expect(routerSpy.navigate).not.toHaveBeenCalled();
  expect(storeSpy.dispatch).toHaveBeenCalledTimes(1);

  fixture.destroy();
}));
~~~

Không được dùng so sánh object tham chiếu hoặc so raw text để thay thế normalization contract. Cùng query theo policy phải là no-op.

### 15.3. Route mới hủy user edit cũ đang debounce

~~~typescript
it('Back trước khi hết debounce hủy pending edit', fakeAsync(() => {
  const fixture = TestBed.createComponent(SearchPageComponent);
  fixture.detectChanges();

  fixture.componentInstance.queryControl
    .setValue('not-yet-committed');

  tick(100); // Chưa đủ 250 ms.

  emitRoute('back-result'); // Router là canonical.

  tick(1000); // Nếu timer cũ còn, sẽ navigate sai.

  expect(routerSpy.navigate).not.toHaveBeenCalled();

  expect(fixture.componentInstance.queryControl.value)
    .toBe('back-result');

  expect(storeSpy.dispatch).toHaveBeenCalledTimes(2);

  fixture.destroy();
}));
~~~

**Phản ví dụ thường gặp:** Form.valueChanges.debounceTime(250) đơn thuần vẫn có emission đang chờ ngay cả khi route đã hydrate Form bằng emitEvent:false. Vì vậy cần thiết kế cách **cancel pending edit** khi route thực sự đổi, hoặc xác minh lại identity/owner của edit khi timer phát.

### 15.4. Re-emission cùng normalized route không tạo action

~~~typescript
it('route phát alpha thêm lần nữa không dispatch', fakeAsync(() => {
  const fixture = TestBed.createComponent(SearchPageComponent);
  fixture.detectChanges();

  emitRoute('  alpha  ');

  expect(storeSpy.dispatch).toHaveBeenCalledTimes(1);
  expect(routerSpy.navigate).not.toHaveBeenCalled();

  fixture.destroy();
}));
~~~

Route stream đã map normalize rồi distinctUntilChanged, nên một query key q tương đương không tạo QueryFromUrl action mới. Khi phụ thuộc page/sort, phải so **composite key** thay vì chỉ q.

### 15.5. Sau destroy, stream không được viết Router/Store

~~~typescript
it('component destroy dọn Form và Route subscriptions', fakeAsync(() => {
  const fixture = TestBed.createComponent(SearchPageComponent);
  fixture.detectChanges();

  const control = fixture.componentInstance.queryControl;
  const dispatched = storeSpy.dispatch.calls.count();

  fixture.destroy();

  control.setValue('after-destroy');
  emitRoute('another-url');
  tick(500);

  expect(routerSpy.navigate).not.toHaveBeenCalled();
  expect(storeSpy.dispatch.calls.count()).toBe(dispatched);
}));
~~~

Test này xác minh **component-owned subscriptions** được dọn bởi takeUntilDestroyed. Nó **không khẳng định root-provided NgRx Effects bị destroy khi component rời trang**; lifecycle của Effects và HTTP đang chạy được kiểm tra riêng.

## 16. Navigation bị từ chối và race của Promise

Một bridge không nên dispatch QueryFromUrl cho navigation mà Router từ chối. Trong ví dụ, QueryFromUrl đến từ queryParamMap; Promise trả false chỉ làm **rollback Form draft** nếu attempt vẫn hiện hành.

### 16.1. Test navigation false

~~~typescript
it('guard từ chối navigation thì Form rollback im lặng', fakeAsync(() => {
  routerSpy.navigate.and.returnValue(Promise.resolve(false));

  const fixture = TestBed.createComponent(SearchPageComponent);
  fixture.detectChanges();

  fixture.componentInstance.queryControl.setValue('beta');

  tick(250); // Timer phát và Promise resolve.

  expect(routerSpy.navigate).toHaveBeenCalledTimes(1);

  // Route fake chưa commit beta, canonical vẫn alpha.
  expect(fixture.componentInstance.queryControl.value)
    .toBe('alpha');

  expect(storeSpy.dispatch).toHaveBeenCalledTimes(1);

  fixture.destroy();
}));
~~~

Nếu app có redirect đến query khác, cần mock một route commit sau redirect, không chỉ true/false. **NavigationStart không được tự dispatch QueryFromUrl** vì URL cuối có thể không trùng proposal.

### 16.2. Chặn rollback từ một Promise cũ

Trong component bridge có navigationAttempt token. Khi route đã đổi hoặc user tạo một attempt mới, một Promise resolve false của attempt cũ **không được phục hồi Form dựa trên snapshot cũ**. Test bằng hai Deferred Promises: phát two edits đủ debounce; giữ Promise A pending; Router commit B rồi resolve A=false; expect Form vẫn bằng B. Đây là test race riêng cho routing integration, không cần HTTP.


## 17. Test Effect: một URL change tạo một GET và hủy GET cũ

Bridge tests không gọi HTTP, nên chưa kiểm chứng Effect. Ở lớp này, ta dùng **provideMockActions**, API Observable giả và subscription vào effect Observable để kiểm tra switchMap, error recovery và request version.

### 17.1. Isolated Effect setup

~~~typescript
// search.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { Action } from '@ngrx/store';
import { provideMockActions } from '@ngrx/effects/testing';
import {
  Subject,
  Subscription,
  of,
} from 'rxjs';

import { SearchActions, Product } from './search.actions';
import { SearchApi } from './search.api';
import { SearchEffects } from './search.effects';

describe('SearchEffects', () => {
  let input$: Subject<Action>;
  let api: jasmine.SpyObj<SearchApi>;
  let output: Action[];
  let subscription: Subscription;

  beforeEach(() => {
    input$ = new Subject<Action>();
    output = [];

    api = jasmine.createSpyObj<SearchApi>(
      'SearchApi',
      ['search'],
    );

    TestBed.configureTestingModule({
      providers: [
        SearchEffects,
        provideMockActions(() => input$.asObservable()),
        { provide: SearchApi, useValue: api },
      ],
    });

    const effects = TestBed.inject(SearchEffects);

    // Unit test subscribe đúng một pipeline.
    subscription = effects.load$.subscribe((a) => {
      output.push(a);
    });
  });

  afterEach(() => {
    subscription.unsubscribe();
    input$.complete();
  });
});
~~~

**Không đăng ký provideEffects(SearchEffects) trong isolated suite này** rồi subscribe thêm effects.load$: như vậy một action có thể đi vào pipeline hai lần và API bị nhân đôi. Ở đây TestBed chỉ inject class/MockActions, test sở hữu subscription.

### 17.2. A bị B thay, stale result không tạo outcome

~~~typescript
it('B thay A thì A không còn subscriber', () => {
  const A = new Subject<readonly Product[]>();
  const B = new Subject<readonly Product[]>();

  api.search.and.returnValues(
    A.asObservable(),
    B.asObservable(),
  );

  input$.next(SearchActions.queryFromUrl({
    query: 'a',
    version: 1,
  }));

  expect(A.observed).toBeTrue();

  input$.next(SearchActions.queryFromUrl({
    query: 'b',
    version: 2,
  }));

  expect(A.observed).toBeFalse();
  expect(B.observed).toBeTrue();

  A.next([{ id: 'OLD', title: 'Stale' }]);
  expect(output).toEqual([]);

  B.next([{ id: 'NEW', title: 'Current' }]);

  expect(output).toEqual([
    SearchActions.searchSucceeded({
      query: 'b',
      version: 2,
      items: [{ id: 'NEW', title: 'Current' }],
    }),
  ]);

  A.complete();
  B.complete();
});
~~~

**Bài test này chứng minh Effect-level latest-wins**, không chứng minh reducer đã guard đúng version. Test reducer riêng ở phần sau. Thuộc tính Subject.observed dùng ở RxJS phiên bản hiện đại; khi cần chính xác thời điểm unsubscribe, dùng Observable teardown spy hoặc TestScheduler.expectSubscriptions.

### 17.3. Query rỗng phải cắt HTTP đang pending

~~~typescript
it('clear query hủy GET cũ và không mở GET mới', () => {
  const pending = new Subject<readonly Product[]>();
  api.search.and.returnValue(pending.asObservable());

  input$.next(SearchActions.queryFromUrl({
    query: 'signals',
    version: 5,
  }));

  expect(pending.observed).toBeTrue();

  input$.next(SearchActions.queryFromUrl({
    query: '',
    version: 6,
  }));

  expect(pending.observed).toBeFalse();
  expect(api.search).toHaveBeenCalledTimes(1);
  expect(output).toEqual([]);
});
~~~

Nếu code đặt **filter(query => query.length > 0)** bên ngoài switchMap thì action query rỗng có thể bị bỏ qua trước khi hủy request cũ. Trong thiết kế đúng, switchMap nhận mọi QueryFromUrl, kể cả query rỗng, rồi trả EMPTY.

### 17.4. Lỗi rồi query mới không làm Effect chết

~~~typescript
import {
  HttpErrorResponse,
} from '@angular/common/http';
import { throwError } from 'rxjs';

it('HTTP 503 rồi Search mới vẫn thành công', () => {
  api.search.and.returnValues(
    throwError(() => new HttpErrorResponse({
      status: 503,
      statusText: 'Service Unavailable',
    })),
    of([{ id: 'P-2', title: 'Recovered' }]),
  );

  input$.next(SearchActions.queryFromUrl({
    query: 'broken',
    version: 10,
  }));

  input$.next(SearchActions.queryFromUrl({
    query: 'working',
    version: 11,
  }));

  expect(api.search).toHaveBeenCalledTimes(2);
  expect(output).toEqual([
    SearchActions.searchFailed({
      query: 'broken',
      version: 10,
      code: 'SERVER',
    }),
    SearchActions.searchSucceeded({
      query: 'working',
      version: 11,
      items: [{ id: 'P-2', title: 'Recovered' }],
    }),
  ]);
});
~~~

Nếu catchError nằm bên ngoài outer stream rồi trả EMPTY, Error đầu có thể làm Effect complete và lượt tiếp theo không còn mở GET. Test một Error đơn lẻ không phát hiện bug này.

## 18. Pure reducer tests bảo vệ state trước response cũ

~~~typescript
// search.reducer.spec.ts
import {
  initialSearchState,
  searchReducer,
} from './search.reducer';
import { SearchActions } from './search.actions';

it('stale success của A không ghi đè B', () => {
  let state = searchReducer(
    initialSearchState,
    SearchActions.queryFromUrl({
      query: 'a',
      version: 1,
    }),
  );

  state = searchReducer(
    state,
    SearchActions.queryFromUrl({
      query: 'b',
      version: 2,
    }),
  );

  const pendingB = state;

  state = searchReducer(
    state,
    SearchActions.searchSucceeded({
      query: 'a',
      version: 1,
      items: [{ id: 'OLD', title: 'Old' }],
    }),
  );

  expect(state).toBe(pendingB);
  expect(state.query).toBe('b');
  expect(state.status).toBe('loading');

  state = searchReducer(
    state,
    SearchActions.searchSucceeded({
      query: 'b',
      version: 2,
      items: [{ id: 'NEW', title: 'Current' }],
    }),
  );

  expect(state.status).toBe('success');
  expect(state.items[0].id).toBe('NEW');
});
~~~

**Hai lớp bảo vệ cần đồng thời:** switchMap ngắt subscription A; reducer guard không cho stale Success/Failed A ghi state B. Một event từ nguồn khác hoặc SDK không hợp tác hủy vẫn phải được reducer từ chối.

### 18.1. Query rỗng và empty success khác nhau

~~~typescript
it('query rỗng về idle, không phải success rỗng', () => {
  const state = searchReducer(
    initialSearchState,
    SearchActions.queryFromUrl({
      query: '',
      version: 20,
    }),
  );

  expect(state.status).toBe('idle');
  expect(state.items).toEqual([]);
});

it('HTTP 200 với [] là success cho nonempty query', () => {
  let state = searchReducer(
    initialSearchState,
    SearchActions.queryFromUrl({
      query: 'missing',
      version: 21,
    }),
  );

  state = searchReducer(
    state,
    SearchActions.searchSucceeded({
      query: 'missing',
      version: 21,
      items: [],
    }),
  );

  expect(state.status).toBe('success');
  expect(state.items).toEqual([]);
});
~~~

Nếu UI phân biệt empty result với idle, test phải giữ hai trường hợp độc lập. Không dùng một boolean isLoading với quá nhiều nhánh mâu thuẫn.

### 18.2. Bất biến state sau mọi transition

~~~typescript
import type { SearchState } from './search.reducer';

function assertSearchState(state: SearchState): void {
  if (state.status === 'loading') {
    expect(state.query.length).toBeGreaterThan(0);
    expect(state.errorCode).toBeNull();
    expect(state.items).toEqual([]);
  }

  if (state.status === 'error') {
    expect(state.errorCode).not.toBeNull();
  } else {
    expect(state.errorCode).toBeNull();
  }

  if (state.status !== 'success') {
    expect(state.items).toEqual([]);
  }
}
~~~

Một state machine test tốt gọi helper này **sau từng action**, không chỉ sau Reset cuối cùng; Reset có thể che một trạng thái sai tạm thời.

## 19. Integration với Router thật, NgRx Store thật và HttpTestingController

Unit test Router giả xác nhận bridge, còn unit test Effect xác nhận stream. Muốn kiểm tra wiring và navigation query params thật, sử dụng **RouterTestingHarness** với **provideRouter** và **provideStore/provideEffects**.

### 19.1. TestBed cho feature

~~~typescript
// search.integration.spec.ts
import { TestBed } from '@angular/core/testing';
import {
  Router,
  provideRouter,
} from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { Store, provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

import { SearchPageComponent } from './search-page.component';
import { SearchEffects } from './search.effects';
import {
  SearchState,
  searchReducer,
} from './search.reducer';

describe('Router Form Store Effect integration', () => {
  let harness: RouterTestingHarness;
  let http: HttpTestingController;
  let store: Store<{ search: SearchState }>;

  beforeEach(async () => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([
          {
            path: 'products',
            component: SearchPageComponent,
          },
        ]),
        provideStore({ search: searchReducer }),
        provideEffects(SearchEffects),
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    harness = await RouterTestingHarness.create();
    http = TestBed.inject(HttpTestingController);
    store = TestBed.inject(Store) as Store<{
      search: SearchState;
    }>;
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });
});
~~~

**Suite này không dùng provideMockActions hay tự subscribe SearchEffects.load$.** NgRx runtime sở hữu pipeline và dispatch outcome. HttpTestingController thay backend; provideHttpClient() phải đứng trước provideHttpClientTesting().

### 19.2. Navigation thực, GET thực trong testing backend

~~~typescript
it('route commit tạo một GET và reducer success', async () => {
  const page = await harness.navigateByUrl(
    '/products?q=signals',
    SearchPageComponent,
  );

  expect(page.queryControl.value).toBe('signals');

  const req = http.expectOne((request) =>
    request.method === 'GET' &&
    request.url === '/api/products' &&
    request.params.get('q') === 'signals',
  );

  const snapshot = store.selectSignal(
    (root) => root.search,
  );

  expect(snapshot().status).toBe('loading');

  req.flush([{ id: 'P-1', title: 'Signals' }]);

  expect(snapshot().status).toBe('success');
  expect(snapshot().items[0].id).toBe('P-1');
});
~~~

Với test này, URL → Form → Store → Effect → HttpClient → Store là một luồng thực. Một Router fake có thể không tái hiện đủ guard/query-param behavior; harness giúp phát hiện lỗi wiring.

### 19.3. Back-like navigation mới hủy GET cũ

~~~typescript
it('route q mới cancel HTTP q cũ', async () => {
  await harness.navigateByUrl(
    '/products?q=a',
    SearchPageComponent,
  );

  const requestA = http.expectOne((r) =>
    r.params.get('q') === 'a',
  );

  const page = await harness.navigateByUrl(
    '/products?q=b',
    SearchPageComponent,
  );

  expect(page.queryControl.value).toBe('b');
  expect(requestA.cancelled).toBeTrue();

  const requestB = http.expectOne((r) =>
    r.params.get('q') === 'b',
  );

  requestB.flush([{ id: 'B', title: 'Latest' }]);

  const state = store.selectSignal(
    (root) => root.search,
  );

  expect(state().query).toBe('b');
  expect(state().status).toBe('success');
  expect(state().items[0].id).toBe('B');
});
~~~

Đây là một navigation bằng harness đến q mới, mô phỏng trạng thái route thay đổi như Back/Forward; **nó chưa kiểm tra browser history stack hoặc popstate thật**. Khi cần đặc tả Back/Forward chính xác, bổ sung integration/E2E test có history semantics.

### 19.4. Điều chưa được chứng minh bởi HTTP testing

- Request bị cancel trên client **không bảo đảm server đã dừng xử lý**.
- Mock backend không chứng minh server authorization và JSON schema trong production.
- Route harness không mặc nhiên tái hiện service worker, SSR/hydration hoặc browser tab thứ hai.
- Một GET có response đúng không tự chứng minh không có rendering thừa; dùng Angular DevTools/Performance khi hiệu năng là mục tiêu.


## 20. Nhiều filter: q, sort và page cần một composite key

Khi một trang có thêm sort, page hoặc category, chỉ so q là chưa đủ: thay sort cần GET mới. Nếu mỗi FormControl tự navigate, thao tác đổi sort rồi reset page có thể mở **hai navigations** cho một intent. Cần normalize/commit tất cả fields liên quan một lần.

~~~typescript
// search-filters.ts
import { ParamMap } from '@angular/router';
import { normalizeQuery } from './search-query';

export type SortMode = 'relevance' | 'price';

export interface SearchFilters {
  readonly q: string;
  readonly sort: SortMode;
  readonly page: number;
}

export function fromRouteParams(
  params: ParamMap,
): SearchFilters {
  const sort: SortMode = params.get('sort') === 'price'
    ? 'price'
    : 'relevance';

  const raw = Number(params.get('page') ?? '1');

  const page = Number.isSafeInteger(raw) && raw >= 1
    ? Math.min(raw, 500)
    : 1;

  return {
    q: normalizeQuery(params.get('q')),
    sort,
    page,
  };
}

export function filtersKey(filters: SearchFilters): string {
  return JSON.stringify([
    filters.q,
    filters.sort,
    filters.page,
  ]);
}
~~~

Composite key này là policy cho filter không nhạy cảm, **không phải cơ chế authorization**. Nếu data còn phụ thuộc tenant, currency hoặc session, key/cache scope phải thêm ngữ cảnh.

### 20.1. Route listener cho multi-field

~~~typescript
// Mảnh thay thế cho component q-only ở phần 9.
this.route.queryParamMap.pipe(
  map(fromRouteParams),
  distinctUntilChanged((a, b) =>
    filtersKey(a) === filtersKey(b),
  ),
  takeUntilDestroyed(this.destroyRef),
).subscribe((filters) => {
  this.routeChanged$.next();

  this.searchForm.patchValue(filters, {
    emitEvent: false,
  });

  this.store.dispatch(
    FiltersActions.filtersFromUrl({
      filters,
      version: ++this.version,
    }),
  );
});
~~~

Mảnh trên giả định searchForm và FiltersActions thuộc feature multi-filter. Nó không được cài đồng thời với q-only bridge, vì như vậy có **hai listeners dispatch trùng**.

### 20.2. Đổi sort và page cùng một intent

~~~typescript
onSortSelected(sort: SortMode): void {
  const proposal: SearchFilters = {
    ...this.searchForm.getRawValue(),
    sort,
    page: 1,
  };

  this.searchForm.patchValue(proposal, {
    emitEvent: false,
  });

  this.proposeNavigation(proposal); // Một Router proposal.
}
~~~

Đoạn này giả định helper proposeNavigation đã được định nghĩa cho feature multi-field. Lợi ích là sort và page có **một commit đồng bộ**, không tạo navigation với trạng thái trung gian.

~~~typescript
import { convertToParamMap } from '@angular/router';

it('sort đổi vẫn tạo composite key mới', () => {
  const a = fromRouteParams(convertToParamMap({
    q: 'rxjs',
    sort: 'relevance',
    page: '1',
  }));

  const b = fromRouteParams(convertToParamMap({
    q: 'rxjs',
    sort: 'price',
    page: '1',
  }));

  expect(a.q).toBe(b.q);
  expect(filtersKey(a)).not.toBe(filtersKey(b));
});
~~~

## 21. Signals và referential churn gây các lượt xử lý thừa

Angular Signals mặc định so Object.is; RxJS distinctUntilChanged mặc định so tham chiếu; NgRx selectors memoize theo input. Một computed tạo view object từ query và loading có thể đổi reference khi loading đổi dù query giữ nguyên.

~~~typescript
// PHẢN VÍ DỤ: loading thay đổi cũng tạo Router navigate.
readonly searchView = computed(() => ({
  query: this.querySignal(),
  loading: this.loadingSignal(),
}));

constructor() {
  effect(() => {
    const view = this.searchView();

    void this.router.navigate([], {
      queryParams: { q: view.query },
    });
  });
}
~~~

**Cách sửa không phải thêm equality guard vào effect để chữa vòng**, mà là bỏ hẳn writer Router từ view model. Template đọc computed; Form bridge nhận user intent và đề xuất URL.

~~~typescript
// Dẫn xuất dữ liệu cho template, không ghi tầng khác.
readonly isEmpty = computed(() =>
  this.statusSignal() === 'success' &&
  this.itemsSignal().length === 0,
);
~~~

Với FormGroup.valueChanges trả object mới, so các normalized primitive fields thay vì chỉ distinctUntilChanged mặc định:

~~~typescript
form.valueChanges.pipe(
  map((value) => ({
    q: normalizeQuery(value.q),
    sort: value.sort,
    page: value.page,
  })),
  distinctUntilChanged((a, b) =>
    a.q === b.q &&
    a.sort === b.sort &&
    a.page === b.page,
  ),
);
~~~

Đoạn trên chỉ minh họa phép so sánh, không có subscription/navigation. Với q-only Form bridge, việc so với **Router snapshot hiện hành** còn quan trọng hơn, vì hydrate im lặng từ Back không xuất hiện trong lịch sử Form emissions.

## 22. Form.enable/disable và validator cũng có thể gây echo

Một API Success action có thể làm code enable ô tìm kiếm; lúc loading thì disable. Nhưng FormControl.enable/disable có thể phát valueChanges mặc định và tạo một navigation mới.

~~~typescript
// PHẢN VÍ DỤ nếu Form.valueChanges đang navigate:
storeLoading$.subscribe((loading) => {
  if (loading) queryControl.disable();
  else queryControl.enable();
});
~~~

Nếu đây chỉ là đồng bộ UI, dùng:

~~~typescript
storeLoading$.pipe(
  distinctUntilChanged(),
  takeUntilDestroyed(this.destroyRef),
).subscribe((loading) => {
  if (loading) {
    this.queryControl.disable({ emitEvent: false });
  } else {
    this.queryControl.enable({ emitEvent: false });
  }
});
~~~

Đây là một **biến thể UI**, không thêm vào ví dụ search chính: ở đó input vẫn nhập được khi loading để switchMap có thể hủy GET cũ. Async validators có thể tạo request riêng cho validation; hai HTTP khác mục đích không nhất thiết là feedback loop. Kiểm tra endpoint, Initiator và owner trước khi kết luận. Với FormGroup, callback control con có thể phát trước khi aggregate parent value được cập nhật, vì vậy nên commit một normalized composite key thay vì đọc parent quá sớm.


## 23. Rò rỉ subscription có thể nhân số vòng phản hồi sau mỗi lần mở trang

Một lỗi chỉ lộ ra sau khi người dùng vào/ra route nhiều lần có thể không phải vòng dữ liệu thuần, mà là **nhiều subscription cũ còn sống**. Mỗi lần mount, code tạo một Form hoặc Router listener mới. Một input có thể bị xử lý N lần khi N listeners tồn tại.

~~~typescript
// PHẢN VÍ DỤ: thiếu cleanup ở các subscriptions tự tạo.
constructor() {
  this.route.queryParamMap.subscribe((params) => {
    this.store.dispatch(/* action */);
  });

  this.queryControl.valueChanges.subscribe((query) => {
    void this.router.navigate([], {
      queryParams: { q: query },
    });
  });
}
~~~

Không phải mọi subscription như trên đều tự động tồn tại mãi; nếu Observable owner complete theo lifecycle, nó có thể kết thúc. Nhưng **đừng dựa vào giả định đó** với external Subjects, root services hoặc nguồn vô hạn. Dùng **takeUntilDestroyed(DestroyRef)** cho subscription do component quản lý hoặc AsyncPipe/toSignal có owner phù hợp.

### 23.1. Bài test mount/unmount

~~~text
Mount A  -> listeners của A active
Destroy A -> listeners của A được dọn
Mount B  -> listeners của B active
Destroy B -> listeners của B được dọn
Mount C  -> listeners của C active
Edit C một lần -> đúng một navigation proposal
~~~

Một test có thể dùng external Subject giả và teardown spy. Sau fixture.destroy(), phát thêm route/query events rồi assert **không có navigate/dispatch từ component đã hủy**. Nếu EventSource/WebSocket do SDK tự sở hữu, cần kiểm tra **dispose/close** của SDK, không chỉ Subject.observed.

### 23.2. Root Effect không tự destroy khi rời route

NgRx Effects được provide ở root có vòng đời application. Khi component tìm kiếm rời trang, **NavigationStart không đồng nghĩa Effect instance bị destroy**, bởi navigation có thể bị guard từ chối hoặc route reuse. Nếu query mới cần hủy HTTP cũ, phải có action/query change/cancel policy rõ, hoặc scope Effect theo owner phù hợp, không hy vọng Router tự dọn mọi nguồn.

### 23.3. shareReplay có thể giữ nguồn vô hạn

Một Observable interval dùng **shareReplay(1)** trong nhiều phiên bản RxJS mặc định refCount:false, nên nguồn có thể tiếp tục sống dù tất cả AsyncPipe consumers đã unsubscribe. Đây là **vấn đề ownership/cache policy**, không nhất thiết là vòng Form → Router. Dùng shareReplay với refCount:true nếu muốn unsubscribe khi zero consumers trước completion, hoặc owner stop riêng cho nguồn sống lâu.

## 24. Router history, navigation skip và NgRx router-store

### 24.1. History spam khác navigation spam

- **History spam:** mỗi ký tự gõ tạo một history entry, khiến Back đi từng ký tự. Có thể giảm bằng debounce + replaceUrl:true theo UX policy.
- **Navigation spam:** nhiều navigate attempts tới cùng URL bị skip, dù history không tăng. Cần normalized equality guard và single writer.
- **HTTP spam:** nhiều GET có thể do nhiều Store actions, duplicate Effects, retry hoặc nhiều subscriptions vào cold Observable. Cần trace đến API boundary.

Giải pháp cho ba triệu chứng **khác nhau**; không phải chỉ tăng debounce từ 250 ms lên 1000 ms.

### 24.2. onSameUrlNavigation không phải biện pháp chữa feedback

~~~text
onSameUrlNavigation = ignore
  same URL -> thường bị skipped
  không xóa form/store callbacks đã phát trước attempt

onSameUrlNavigation = reload
  same URL -> Router có thể reprocess
  không tự recreate component nếu route reuse vẫn bật
  có thể kích hoạt thêm guards/resolvers tùy cấu hình
~~~

Đổi Router config để che bug Form → Router → Store có thể làm behavior phức tạp hơn. Bắt buộc xác định cạnh loop bằng trace và sửa data ownership.

### 24.3. Khi dùng NgRx router-store

Nếu dự án tích hợp **@ngrx/router-store**, Router có thể phát các actions liên quan navigation vào Store. Nếu cùng lúc component bridge tự dispatch QueryFromUrl và một Effect khác cũng nghe router-store navigation để phát QueryFromUrl, **một URL commit có thể sinh hai Search actions**.

~~~text
Router navigation success
  +--> component bridge dispatch QueryFromUrl
  +--> router-store action -> another Effect -> QueryFromUrl
                                      |
                          Hai triggers -> hai GET
~~~

Chọn **một nguồn chuyển URL thành query action**: hoặc bridge, hoặc adapter dựa trên router-store. Nếu cần hai consumers, cả hai **chỉ đọc kết quả** thay vì cùng dispatch hành vi load. Cần kiểm tra action trace bằng NgRx DevTools để biết nguồn nào phát lặp.

### 24.4. URL merge và thao tác xóa param

~~~typescript
void router.navigate([], {
  relativeTo: route,
  queryParams: {
    q: null,
    sort: 'relevance',
    page: 1,
  },
  queryParamsHandling: 'merge',
  replaceUrl: true,
});
~~~

Dùng q:null để xóa query key khi input rỗng; dùng merge để giữ params không được sửa. Nếu đổi sort làm page không còn hợp lệ, reset page trong **cùng navigate**. Không tạo một navigation cho q, một navigation cho sort và một navigation khác cho page.

### 24.5. Trình duyệt Back/Forward và redirect

Back/Forward là **Router-origin**: Form phải hydrate từ URL và không navigate ngược. Redirect/guard có thể đổi query khác proposal, nên chỉ dispatch từ route state sau khi Router xử lý. Với ngữ nghĩa history cụ thể, dùng RouterTestingHarness cho route state và E2E test khi phải xác minh browser popstate/history stack.

## 25. Quy trình chẩn đoán theo tầng: khoanh đúng nguyên nhân

Một người có thể thấy “API gọi ba lần” và sửa nhầm Effect khi loop thật nằm ở Form. Dùng cây quyết định:

~~~mermaid
flowchart TD
  A["GET trùng"] --> B{"QueryFromUrl actions có trùng?"}
  B -->|Có| C{"Route canonical q đổi nhiều lần?"}
  C -->|Không| D["Kiểm tra bridge, router-store, duplicate dispatch"]
  C -->|Có| E{"Một user edit tạo nhiều navigate?"}
  E -->|Có| F["Form echo, Signal writer, FormGroup multi-field"]
  E -->|Không| G["Guard, redirects, Back, route events"]
  B -->|Không| H{"Có nhiều Effect/subscription HTTP?"}
  H -->|Có| I["Duplicate provideEffects, cold source, retry, cache identity"]
  H -->|Không| J["Resolver, validator, service worker, prefetch, SSR"]
  D --> K["Sửa owner rồi regression test"]
  F --> K
  G --> K
  I --> K
  J --> K
~~~

### 25.1. Mười bước thực hành điều tra

1. **Tái hiện một thao tác** và ghi điều kiện: URL ban đầu, input, navigation, feature owner.
2. **Đếm Form events**: user edit hay setValue/enable/disable bằng code?
3. **Đếm navigate attempts**: có guard equality trước khi gọi không?
4. **Đếm Router commits** và phân loại Cancel/Skipped/Error.
5. **Đếm normalized route query changes**: route có thật sự đổi q không?
6. **Đếm Store actions**: có hai nguồn dispatch cho một query change không?
7. **Đếm Effect subscriptions**: có duplicate provideEffects hoặc effect pipelines bị subscribe nhiều lần không?
8. **Đếm HTTP GET/attempts** theo request version, kể cả retry và resolver.
9. **Đếm teardown** của request cũ và subscribers khi component destroy.
10. **Sửa một writer hoặc cạnh echo**, chạy lại test từng boundary và so kết quả.

Sau khi sửa, vẫn phải test query rỗng, Back/Forward, retry error, navigation bị chặn và user input nhanh; một bug chỉ biến mất ở happy path chưa đủ.

## 26. Tính đúng và hiệu năng: một bảng scenario kiểm thử

| Scenario | Hành vi mong đợi | Test boundary |
| --- | --- | --- |
| URL ban đầu q=A | Form A, Store loading A, một GET | Router + HTTP |
| User gõ B rất nhanh qua nhiều ký tự | Sau debounce chỉ một proposal B | fakeAsync/tick |
| Router phát cùng q=A hai lần | QueryFromUrl một lần | ActivatedRoute fake |
| User nhập q tương đương URL | Zero navigate | Pure guard + component |
| Route đổi A→B do Back | Form B im lặng; HTTP A cancel | Router + Effect |
| Route B đến khi edit A pending | Pending debounce A bị hủy | fakeAsync/tick |
| Navigation bị guard từ chối | Store không commit q mới | Router harness/spy |
| Query đổi B→empty | Store idle; GET B cancel; no GET empty | Effect + reducer |
| API A về sau B | Store không ghi stale A | Effect + reducer |
| HTTP 503 rồi query C | Failed rồi Success C | Effect unit |
| Form enable/disable từ loading | Không tạo user-edit navigation | Form component |
| Đổi sort và reset page | Một normalized filters commit | Multi-filter |
| Mở/đóng trang ba lần | Không tăng listeners hoặc duplicate navigate | Fixture lifecycle |
| Root cache vẫn còn sau logout | Không lộ dữ liệu user cũ | Auth/cache integration |
| Two inputs same URL but explicit Refresh | Một Refresh GET theo command riêng | NgRx action semantics |

**Đừng cộng dồn các hàng của bảng** thành một con số tổng expected: mỗi hàng là một kịch bản có state ban đầu và policy riêng.

### 26.1. Test ít nhưng đúng boundary tốt hơn test dài mơ hồ

Một minimum regression suite nên có: initial route hydration, user edit → navigation, Back silent, pending debounce cancel, route query empty cancels GET, stale API outcome guard và teardown khi component destroy. Khi thêm router-store/SSR/cache, tăng test coverage tương ứng.

## 27. Đo trước/sau: phân biệt performance improvement với thay đổi semantics

Một báo cáo cải tiến cần ghi **baseline, workload, môi trường, metric, kỳ vọng**. Ví dụ minh họa có số giả định:

| Metric cho 1 user edit đã debounce | Trước sửa (giả định) | Sau sửa (mục tiêu) |
| --- | ---: | ---: |
| Form user-edit events | 1 | 1 |
| Router navigate attempts | 3 | 1 |
| Router committed query changes | 1 | 1 |
| QueryFromUrl actions | 3 | 1 |
| HTTP GET (không retry) | 3 | 1 |
| Stale HTTP teardown | Không kiểm soát | Có theo switchMap |
| Back tạo echo navigation | Có | Không |
| Result cuối hiển thị | Đúng nhưng chậm | Đúng và nhất quán |

**Những số liệu trên chỉ để minh họa cách báo cáo**, không phải hiệu năng thực tế của Rental App hay một ứng dụng cụ thể. Để đo thực tế, chạy cùng tập thao tác, cùng cấu hình browser/devtools/network, thu nhiều mẫu và kiểm soát cache/SSR.

### 27.1. Các công cụ phù hợp theo lớp

- **Angular DevTools:** Profiler/change detection, signal graph để phát hiện computed/effect dependencies.
- **NgRx Store DevTools:** thứ tự actions, state transitions, action trùng từ component và router-store.
- **Router events/withDebugTracing:** phân biệt Start, End, Cancel, Skipped (chỉ bật tracing chi tiết trong dev).
- **Chrome DevTools Network:** Initiator, Timing, canceled GET, cache status.
- **Chrome Performance:** long tasks, main-thread time, change detection và rendering cost.
- **Jasmine + fakeAsync:** debounce/route event test không ngủ thật.
- **TestScheduler:** subscriptions và cancel theo frame ảo.
- **HttpTestingController:** request count, params, cancellation và state sau flush.

### 27.2. Tối ưu sai cách có thể làm mất chức năng

- Debounce quá dài làm input kém nhạy, nhưng không sửa writer sai.
- distinctUntilChanged chỉ theo query có thể nuốt explicit Refresh hoặc thay sort/page.
- shareReplay root có thể cache stale/private data xuyên session.
- Dùng exhaustMap để giảm GET sẽ bỏ search B trong lúc A pending.
- Dùng switchMap cho mutation quan trọng không có nghĩa backend đã rollback mutation A.
- Tắt toàn bộ valueChanges làm mất user-edit workflow.
- Bỏ mọi Store actions từ Router khiến Back/Forward không cập nhật UI.

Tối ưu tốt vừa giảm số công việc thừa, vừa giữ **ngữ nghĩa của các intent hợp lệ**.

## 28. SSR, hydration, privacy và điều kiện biên

Khi ứng dụng dùng SSR/hydration, cùng dữ liệu có thể được đọc ở server và sau đó ở client. Nếu thấy HTTP có vẻ được gọi hai lần, cần kiểm tra **transfer/cache policy và thời điểm Effects đăng ký**, không kết luận ngay Form loop. Tránh trace performance.now hoặc access browser APIs trên server khi chưa có platform guard.

### 28.1. Đừng đưa thông tin nhạy cảm vào URL hoặc trace

Query string có thể bị lưu trong history, analytics, browser logs và server access logs. Không đưa session token, credential hoặc dữ liệu cá nhân nhạy cảm vào URL chỉ để đồng bộ Form/Store. Nếu giá trị có thể chứa thông tin nhạy cảm, giữ trong state phù hợp và chỉ dùng opaque key trên URL. Trace ví dụ dùng **queryLength**, không dùng raw query.

### 28.2. NavigationCancel không luôn đồng nghĩa component destroy

Guards có thể từ chối một navigation, route có thể được reuse, hoặc navigation mới thay navigation cũ. Một root-provided NgRx Effect có tuổi thọ khác component. Test cancellation theo **action/query transition** và cleanup theo **actual owner destroy**, không đồng nhất các lifecycle events.

### 28.3. Một request chưa hủy được vẫn cần stale guard

Một Promise hoặc SDK không hỗ trợ AbortSignal có thể tiếp tục chạy sau unsubscribe ở RxJS wrapper. Nếu side effect đã xảy ra phía server, client cancellation không hoàn tác nó. Reducer guard theo version/query và server idempotency/transaction contract vẫn là lớp bảo vệ cần thiết.


## 29. Bài tập thực hành và tự đối chiếu

Các bài A–X bên dưới là **những tình huống độc lập**. Mỗi bài có giả định và dữ liệu riêng, không cộng dồn số navigation, query actions hay HTTP requests giữa các bài. Hãy viết một hypothesis và test có thể xác nhận trước khi đọc phần tự đối chiếu.

### Bài tập A — Chỉ có một user edit nhưng ba GET

Trace cho biết: Form edit=1; navigate attempts=3; route changes=1; QueryFromUrl actions=3; HTTP GET=3.

**Yêu cầu:** Khả năng nào đáng kiểm tra đầu tiên?

**Tự đối chiếu:** Không kết luận “HttpClient lỗi”. Kiểm tra **Form/Route echo** và **hai nơi dispatch QueryFromUrl**. Vì route changes chỉ 1 nhưng actions=3, có code dispatch trực tiếp từ Form/Router events hoặc từ router-store song song. Đặt trace ở đúng nơi dispatch.

### Bài tập B — Router hydrate Form gây echo

Route đang là q=signals. Listener gọi **form.setValue('signals')**, Form.valueChanges đã subscribe để navigate.

**Yêu cầu:** Sửa cạnh nào?

**Tự đối chiếu:** Route → Form nên dùng **setValue(value,{emitEvent:false})**. Form user-edit stream vẫn sống; không tắt valueChanges toàn cục. Test route emission → zero navigate.

### Bài tập C — Signal effect sao chép Store xuống Form

Signal effect đọc Store query và gọi Form.setValue mặc định; Form listener navigate URL; URL change dispatch Store.

**Yêu cầu:** Vì sao debounce không phải giải pháp gốc?

**Tự đối chiếu:** Có hai writers gây **cycle**. Debounce chỉ thay timing. Loại Signal effect sao chép state, dùng Router bridge hydrate Form im lặng và computed cho dữ liệu dẫn xuất.

### Bài tập D — Same query không cần navigation

URL q=rxjs; user nhập ba khoảng trắng ở đầu/cuối rồi dừng gõ.

**Yêu cầu:** Có nên navigate?

**Tự đối chiếu:** Theo normalization policy của bài, **không**: normalize ra cùng q=rxjs. Unit test shouldNavigateForQuery phải trả false; bridge không tạo action mới.

### Bài tập E — Refresh cùng query là command riêng

URL q=rxjs; user bấm nút Refresh để lấy dữ liệu mới từ backend.

**Yêu cầu:** Có nên dựa vào queryParamMap đổi để tạo GET?

**Tự đối chiếu:** Không. Một query chưa đổi không nhất thiết phát lại route event. Tạo **RefreshRequested** action có identity riêng và Effect xử lý theo policy; đừng bỏ refresh bằng distinctUntilChanged trên command stream.

### Bài tập F — Back trong lúc đang debounce

Form vừa đổi sang q=new, còn 100/250 ms chờ debounce; user bấm Back đưa URL sang q=old.

**Yêu cầu:** Điều gì có thể xảy ra nếu không cancel pending debounce?

**Tự đối chiếu:** Timer cũ có thể phát q=new sau Back và navigate ngược, khiến Back không giữ được old. Route change phải hủy timer đang chờ và hydrate Form im lặng. Test fakeAsync tick sau Back rồi assert zero navigate.

### Bài tập G — distinctUntilChanged ở Form nuốt ý định hợp lệ

Form stream đã từng emit A. URL sau đó Back thành B, Form hydrate B im lặng. User gõ lại A.

**Yêu cầu:** Vì sao distinctUntilChanged chỉ theo Form edits có thể sai?

**Tự đối chiếu:** Form stream nhớ emission cuối vẫn là A, vì B hydrate không emit. Nó có thể nuốt A mới. So proposal với **current route snapshot q** tại lúc quyết định navigate; không so với lịch sử Form riêng.

### Bài tập H — Navigation bị guard từ chối

URL q=alpha; user đề xuất beta; Router Promise trả false, route không emit beta.

**Yêu cầu:** Store có được dispatch beta không?

**Tự đối chiếu:** **Không.** QueryFromUrl chỉ đến từ canonical route. UI có thể rollback Form về alpha im lặng khi attempt còn hiện hành. Test zero Store action mới.

### Bài tập I — Promise cũ resolve sau route mới

Attempt A đang pending; user tạo attempt B và Router commit B. Promise A resolve false muộn.

**Yêu cầu:** Có được rollback Form về route snapshot của A không?

**Tự đối chiếu:** **Không.** Gắn attempt token; callback A thấy token không còn mới nhất nên không sửa Form. Test với Deferred Promise, xác nhận Form vẫn là B.

### Bài tập J — Hai URL changes cùng q

Route phát q='signals', sau đó một query param unrelated như sort đổi nhưng q vẫn signals. Feature chỉ có q.

**Yêu cầu:** Có dispatch QueryFromUrl lần thứ hai không?

**Tự đối chiếu:** Không theo q-only policy. Map normalize q rồi distinctUntilChanged. Nếu feature search phụ thuộc sort, phải dùng composite FilterKey thay vì bỏ thay đổi sort.

### Bài tập K — Sort đổi, page phải về 1

Filter hiện tại q=rxjs, sort=relevance, page=5. User đổi sort=price, page cần reset về 1.

**Yêu cầu:** Tạo mấy navigation proposals?

**Tự đối chiếu:** **Một** proposal chứa sort=price và page=1 cùng lúc. Hydrate FormGroup im lặng khi cập nhật nhiều fields; không navigate từng field.

### Bài tập L — Query xóa rỗng

User xóa q và Router commit URL không có q; GET của q cũ đang pending.

**Yêu cầu:** Effect có được bỏ qua action rỗng bằng filter trước switchMap không?

**Tự đối chiếu:** Không, vì nếu filter sớm thì GET cũ vẫn chạy. Cho query rỗng đi vào switchMap, nó unsubscribe request cũ rồi trả EMPTY; reducer về idle.

### Bài tập M — Success A đến trễ sau B

Store loading q=B/version=8; một action Success q=A/version=7 đến từ SDK không hợp tác hủy.

**Yêu cầu:** Reducer xử lý thế nào?

**Tự đối chiếu:** **Trả nguyên state B**, vì version/query không khớp. Test reference equality và không có Product A xuất hiện. switchMap chỉ là tuyến phòng vệ trước, reducer guard là tuyến cuối.

### Bài tập N — HTTP 503 làm Effect chết

NgRx Effect bắt catchError ở ngoài cùng rồi trả EMPTY. User query A lỗi 503, sau đó query B nhưng không GET.

**Yêu cầu:** Test và cách sửa?

**Tự đối chiếu:** Unit test **Failed A → QueryFromUrl B → Success B**. Đặt catchError trong inner HTTP để outer Actions sống. Không sửa bằng retry vô hạn.

### Bài tập O — GET trùng nhưng chỉ một action

Trace: QueryFromUrl actions=1; HTTP GET=2; navigation attempts=1.

**Yêu cầu:** Điều tra đâu trước?

**Tự đối chiếu:** Kiểm tra **duplicate Effect registrations**, nhiều subscriptions vào cold Observable, API request từ resolver/validator hoặc retry. Đừng sửa Form nếu action đã đúng một lần.

### Bài tập P — NgRx router-store và component bridge

Cả component bridge và một NgRx Effect nghe router-store navigation đều dispatch QueryFromUrl.

**Yêu cầu:** Số GET có thể tăng như thế nào và cách sửa?

**Tự đối chiếu:** Một route commit có thể tạo **hai QueryFromUrl actions → hai GET**. Chọn **một adapter URL→query action**; các consumer khác chỉ đọc canonical state.

### Bài tập Q — enable/disable phát valueChanges

Store loading thay từ false sang true, code disable query FormControl mà không đặt emitEvent:false.

**Yêu cầu:** Vì sao có thể gây navigate?

**Tự đối chiếu:** FormControl.disable mặc định có thể phát valueChanges, bị subscriber hiểu là input mới. Nếu chỉ thay UI state, gọi disable({emitEvent:false}); test zero navigate sau loading transition.

### Bài tập R — Selector tạo object mới

Selector/computed trả {query,loading}. Loading thay đổi, effect đọc object rồi navigate cùng query.

**Yêu cầu:** Loại bug gì?

**Tự đối chiếu:** **Sai writer/Signal effect propagation**, có thể bị khuếch đại bởi reference churn. Bỏ navigation khỏi effect; chỉ Form user intent bridge đề xuất Router. Equality guard là lớp bảo vệ thêm, không phải giải pháp ownership duy nhất.

### Bài tập S — Component rò rỉ subscription

Mở/đóng search page ba lần; một lần nhập tạo ba navigate attempts.

**Yêu cầu:** Test gì?

**Tự đối chiếu:** Dùng fixtures mount/destroy nhiều lần với external source, assert listeners cũ đã unsubscribe. Dùng takeUntilDestroyed hoặc owner cleanup; kiểm tra không có nhiều component instances cùng xử lý một stream ngoài ý muốn.

### Bài tập T — Router NavigationSkipped

User đề xuất đúng cùng URL; Router phát NavigationSkipped.

**Yêu cầu:** Có được dispatch một QueryFromUrl mới từ NavigationSkipped không?

**Tự đối chiếu:** Không theo q-only contract: canonical q không đổi. Thêm normalized equality guard trước navigate và chỉ dispatch từ route query changes thực. NavigationSkipped không phải committed data mới.

### Bài tập U — History phình to nhưng API chỉ một GET

Mỗi ký tự tạo một history entry, nhưng logic search debounce chỉ mở GET sau cùng.

**Yêu cầu:** Đang có vấn đề gì?

**Tự đối chiếu:** **History UX/performance bug**, không phải HTTP duplication. Đặt debounce đúng trước proposal, dùng replaceUrl:true khi hợp policy và test số navigation attempts/history behavior.

### Bài tập V — shareReplay qua session

Root service shareReplay cache sản phẩm riêng của user A; A logout rồi B login, cùng Observable success vẫn được replay.

**Yêu cầu:** Có an toàn không?

**Tự đối chiếu:** Không. Cache phải invalidate hoặc phân vùng theo user/tenant/session; backend tiếp tục authorization. Không coi cache operator là security boundary.

### Bài tập W — SSR và hydration

Page tải dữ liệu trên server và client, Network thấy hai requests nhưng chỉ một QueryFromUrl action ở client.

**Yêu cầu:** Có chắc là Form loop không?

**Tự đối chiếu:** Không. Kiểm tra SSR transfer cache, hydration và source of GET. Đo trên client và server riêng, rồi quyết định cache/transfer policy. Đừng gán tất cả duplicate network work cho Router.

### Bài tập X — Cancel POST quan trọng

User thực hiện thao tác ghi dữ liệu; navigation mới khiến client unsubscribe HTTP POST cũ.

**Yêu cầu:** Có thể kết luận backend chưa xử lý POST không?

**Tự đối chiếu:** Không. Unsubscribe không đảm bảo transaction rollback. Thiết kế idempotency key, server status reconciliation và test contract cho tác vụ ghi. Không áp search latest-wins một cách máy móc cho mutation quan trọng.


## 30. Checklist chẩn đoán và ngăn feedback loops trước production

### A. Hợp đồng và source of truth

1. Đã xác định **canonical owner** cho từng field: query, sort, page, selection, loading, results chưa?
2. Có duy nhất một lối commit URL cho query không?
3. Đã tách **Form draft** khỏi **URL confirmed query** chưa?
4. Store có chỉ lưu query/status từ action, không tự navigate trong reducer không?
5. NgRx Search Effect có chỉ gọi API/phát outcome, không mirror URL không?
6. Angular Signal effect có được tránh dùng để copy Store query ngược vào Form không?
7. Nếu một field cần đồng bộ hai chiều thật, có protocol phân xử **origin, version, equality** rõ ràng không?
8. Có mô tả rõ Refresh cùng query là command riêng, không giả vờ QueryFromUrl mới không?
9. Các field q/sort/page/category có cùng composite key theo business policy không?
10. Có phân biệt case-sensitive và whitespace normalization bằng tests không?
11. Với page reset khi đổi sort, có một atomic proposal thay vì nhiều navigations không?
12. Có phân biệt owner của session/tenant với query key trong cache không?

### B. Reactive Forms và UI events

13. Route → Form có dùng **emitEvent:false** khi hydrate programmatically không?
14. Có test route hydration không phát valueChanges và không navigate không?
15. Form user edit có tạo proposal sau debounce đúng thời điểm không?
16. Có equality guard so normalized proposed query với **current URL query** không?
17. Có tránh distinctUntilChanged chỉ nhớ Form history khi Router hydrate im lặng không?
18. Có hủy pending Form debounce khi Back/Forward đưa route mới đến không?
19. Có test Back giữa debounce rồi chờ quá interval mà vẫn không navigate sai không?
20. reset/enable/disable do code có emitEvent:false khi không phải user intent không?
21. Có test status loading/async validator không vô ý tạo navigation mới không?
22. Có tránh đọc aggregate FormGroup value quá sớm từ callback của control con không?
23. Có dùng typed FormControls/Group và normalize số, sort enum, null/undefined đúng chưa?
24. Có giữ accessibility/input behavior khi loading và khi navigation bị guard từ chối không?

### C. Router, URL và history

25. Có phân biệt **navigate attempt** với **committed route change** không?
26. QueryFromUrl action có chỉ phát từ canonical Route query stream không?
27. Có test navigation false/guard reject không dispatch QueryFromUrl mới không?
28. Có token/generation tránh Promise navigation cũ rollback input mới không?
29. Có phân biệt NavigationEnd, Cancel, Error và Skipped trong trace không?
30. Có test same URL q không tạo navigate proposal mới không?
31. Có test Router Back/Forward hydrate Form im lặng không?
32. Có hiểu NavigationStart không đồng nghĩa component destroy không?
33. replaceUrl:true có được dùng khi search-as-you-type cần tránh history spam không?
34. Có hiểu replaceUrl không ngăn feedback loop không?
35. queryParamsHandling:merge có bảo toàn filter keys không liên quan không?
36. Khi xóa q có dùng null/URL policy phù hợp, không giữ q rỗng ngoài ý muốn không?
37. Với onSameUrlNavigation reload, có hiểu nó không tự sửa data ownership không?
38. Với RouteReuseStrategy/guards/resolvers, có integration tests khi policy khác mặc định không?
39. Có tránh log nguyên URL chứa thông tin nhạy cảm trong Router diagnostics không?

### D. NgRx state, Effect và HTTP

40. Một URL commit có tạo đúng một query action theo hợp đồng không?
41. Nếu có NgRx router-store, có tránh duplicate bridge và router-store dispatch không?
42. Có tránh hai Effects cùng nghe một action rồi tạo GET giống nhau không?
43. Reducer có guard query + request version + status trước Success/Failed không?
44. Có test stale response của request cũ bị reducer bỏ không?
45. Query rỗng có hủy HTTP cũ và chuyển state về idle không?
46. Search Effect có dùng switchMap theo latest-wins policy không?
47. Có test A pending → B tới → A unsub, B success không?
48. catchError có nằm ở inner để outer Actions tiếp tục sau lỗi không?
49. Có test HTTP 503 → query mới → Success không?
50. Có phân biệt Success([]), Error, Idle và Loading không?
51. API JSON có được runtime validate nếu feature yêu cầu không?
52. Có tránh lưu raw HttpErrorResponse trong action/state không?
53. Có phân biệt logical search, retry attempts và downstream deliveries không?
54. Có test HTTP GET thực bằng HttpTestingController thay vì chỉ spy method không?
55. Có kiểm tra HTTP cancellation và không coi unsubscribe là server rollback không?
56. Nếu dùng shareReplay, cache Observable identity/refCount và session invalidation có rõ không?
57. Có phân biệt GET từ Search Effect với validator/resolver/service worker/SSR không?

### E. Subscription lifecycle và Angular Signals

58. Form/Route subscriptions có takeUntilDestroyed hoặc owner cleanup rõ không?
59. Có test fixture.destroy rồi phát event mới không còn callback không?
60. Có tránh tạo nhiều toSignal/AsyncPipe subscriptions tới cold Observable không được share không?
61. NgRx root Effects có cancellation policy đúng tuổi của root, không mặc định route destroy không?
62. Angular Signal effect có chỉ dùng cho side effects phù hợp, không propagate state vòng tròn không?
63. Có hiểu untracked chỉ bỏ Signal dependency reads, không chặn Router/Form/Store events không?
64. Các selectors/computeds có tránh object churn không cần thiết hoặc so equality phù hợp không?
65. Có test FormGroup object changes bằng field comparator, không chỉ reference không?
66. Với WebSocket/interval, có teardown spy và refCount/owner stop policy không?
67. Có kiểm tra số subscriptions không tăng sau nhiều lần mount/unmount không?

### F. Diagnostics, privacy và hiệu năng

68. Có trace **sequence, navigation ID, request version, event kind và monotonic time** không?
69. Trace có bounded buffer và chỉ được bật ở môi trường chẩn đoán không?
70. Logger có tránh dispatch, navigate hoặc subscribe HTTP thêm không?
71. Có tránh raw query, token, PII và full URL trong production traces không?
72. Có đo cùng lúc navigation attempts, successful commits, query actions và GETs không?
73. Có so baseline và kết quả trên cùng workload/environment không?
74. Có phân biệt main-thread rendering cost với backend latency không?
75. Có dùng Angular DevTools/NgRx DevTools/Network để xác minh nguyên nhân theo lớp không?
76. Có thử negative cases: Cancel, Back giữa debounce, error, route reuse và guard reject không?
77. Có ghi rõ số liệu minh họa khác số liệu benchmark thật không?
78. Có test multi-tenant/session boundary để không replay cache private data qua logout không?
79. Có test SSR/hydration nếu app dùng rendering phía server không?
80. Khi tối ưu, có giữ user intent hợp lệ như Refresh, sort/page change và mutation semantics không?

## 31. Kết luận: sửa quyền ghi trước khi tối ưu operator

Một vấn đề “API bị gọi trùng” không nhất thiết là lỗi HTTP; nó có thể là hệ quả của **một đường truyền sự kiện tự quay lại nơi bắt đầu**:

~~~text
THIẾT KẾ SAI
  Form.valueChanges -> navigate
       ^
       |
  form.setValue <- Signal effect <- Store <- Route
                                     |
                                     +-> HTTP Effect

THIẾT KẾ CÓ OWNER
  User input -> Form
                  |
              propose URL
                  |
               Router commit
                  |
            Route bridge
              |        |
   setValue silent       QueryFromUrl Action
                        |
                    Store Reducer
                        |
                    Search Effect
                        |
                  HTTP outcome
                        |
                    Store/UI

Back/Forward -> Route bridge -> Form silent + Store
HTTP A pending -> query B commit -> switchMap unsub A
Result A đến trễ -> reducer version guard bỏ qua
~~~

**Ba nguyên tắc cốt lõi:**

1. **Xác định một writer cho mỗi canonical field.** URL sở hữu query đã commit; Form giữ draft; Store giữ trạng thái tải/kết quả; Effect sở hữu công việc HTTP. Không dùng Signal effect hoặc NgRx Effect để mirror query ngược lên Router nếu không có intent mới.
2. **Kiểm soát echo và race, không chỉ số lần emission.** Form hydration im lặng, normalized equality guard, cancel pending debounce khi route đổi, switchMap latest-wins và version guard ở reducer là những lớp bảo vệ có trách nhiệm khác nhau.
3. **Đo ở đúng boundary và test cả trường hợp khó.** Navigation attempt khác committed URL; QueryFromUrl action khác HTTP subscription; teardown khác success/error. Test Back/Forward, stale response, guard reject và component destroy để chứng minh vòng phản hồi không quay trở lại.

Điểm cần ghi nhớ: **một tác động chỉ được lặp nếu có một intent hợp lệ mới hoặc policy đã cho phép lặp.** Nếu chỉ đổi status/loading mà Router lại navigate, hoặc chỉ Back một lần mà Form lập tức navigate ngược, ứng dụng đang có một cạnh feedback cần sửa trong đồ thị dữ liệu.

### Tài liệu chính thức và nguồn đối chiếu

- [Angular Reactive Forms: controlling event emission](https://angular.dev/guide/forms/reactive-forms)
- [Angular FormControl API](https://angular.dev/api/forms/FormControl)
- [Angular Signals: effects và side effects](https://angular.dev/guide/signals/effect)
- [Angular Signals: dependencies, equality và untracked](https://angular.dev/guide/signals)
- [Angular Router: read route state](https://angular.dev/guide/routing/read-route-state)
- [Angular Router lifecycle events](https://angular.dev/guide/routing/lifecycle-and-events)
- [Angular Router API](https://angular.dev/api/router/Router)
- [Angular Router NavigationExtras](https://angular.dev/api/router/NavigationExtras)
- [Angular RouterTestingHarness](https://angular.dev/guide/routing/testing)
- [Angular HttpClient Testing](https://angular.dev/guide/http/testing)
- [NgRx Effects Guide](https://ngrx.io/guide/effects)
- [NgRx Store Selectors Guide](https://ngrx.io/guide/store/selectors)
- [RxJS TestScheduler](https://rxjs.dev/api/testing/TestScheduler)

**Phạm vi bước tạo nội dung:** Những đoạn mã/test trong bài dùng để hướng dẫn thiết kế và cách kiểm tra. **Chưa chạy build, test suite hoặc vòng Content QA học thuật** trong bước viết Markdown; khi tích hợp cần kiểm tra types, lifecycle và API theo phiên bản Angular/NgRx/RxJS thực tế của dự án.



















