# Kiểm thử effect với nguồn action và API giả

Một trang Angular có ô tìm sản phẩm: người dùng tìm **“signal”** rồi đổi sang **“rxjs”** khi HTTP đầu tiên còn pending. API của lượt đầu có thể về muộn; sau đó người dùng bấm Cancel, thử lại và gặp lỗi mạng. Nếu chỉ test rằng effect đã gọi hàm API, chúng ta chưa chứng minh **action đầu ra đúng**, **nguồn cũ được hủy**, hoặc **effect vẫn lắng nghe sau lỗi**.

Bài **“Kiểm thử effect với nguồn action và API giả”** thuộc chương **Kiểm thử NgRx** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module hướng tới tổ chức trạng thái và luồng sự kiện Angular bằng **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm bài này là **NgRx Effects** với **Actions stream giả** và **API service giả**. Phần đối chiếu reducer, selector và HTTP integration giúp chọn đúng ranh giới test.

Ví dụ sử dụng Angular standalone, **@ngrx/store**, **@ngrx/effects**, **@ngrx/effects/testing**, RxJS 7 và Jasmine. Cần đối chiếu API theo phiên bản thật của dự án trước khi tích hợp. Các tên tệp mã trong ví dụ chỉ diễn tả cách chia feature; toàn bộ nội dung nằm trong bài Markdown này.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **input action**, **effect output action**, **API Observable subscription** và **state do reducer cập nhật**.
2. Cấu hình **provideMockActions** làm nguồn action giả và **API spy** trả về Observable điều khiển được.
3. Kiểm tra **ofType**: effect xử lý đúng action, bỏ qua action không liên quan.
4. Assert đúng tham số API và action Success/Failed sau response/error.
5. Kiểm tra **catchError ở cấp inner** giúp effect không chết sau một HTTP error.
6. Kiểm thử **switchMap/latest-wins**, API cũ bị unsubscribe khi action tìm kiếm mới đến.
7. Kiểm thử **Cancel theo requestId** và Page Reset hủy HTTP nhưng không complete outer effect.
8. Sử dụng **Subject**, **cold/hot marbles** và **expectSubscriptions** để test race/cancellation.
9. Phân biệt unit test Effect với **reducer tests**, **MockStore**, **functional effects**, **dispatch:false** và **HTTP integration**.
10. Kiểm tra retry, polling, concurrency và teardown ở đúng owner khi feature mở rộng.
11. Tránh các test tưởng đúng nhưng thực tế **chỉ đếm method call**, tạo duplicate subscriptions hoặc bỏ sót late responses.
12. Xây bộ regression tests có timeline và kết quả kỳ vọng độc lập, không phụ thuộc network thật.

## 2. Dữ liệu đi qua NgRx Effects như thế nào?

~~~text
UI / Router / API callback
          |
          v
    dispatch(action)
          |
          v
       Reducer ----------------> NgRx Store State
          |                            |
          v                            v
      Actions stream             select / selectSignal
          |
          v
      createEffect
          |
       ofType(...)
          |
       API service ----------> HTTP Observable
          |                         |
          +------- outcome <--------+
          |
          v
      Success/Failed Action
          |
          v
   (NgRx runtime dispatch)
          |
          v
       Reducer
~~~

**NgRx Effect không phải reducer:** Effect điều phối side effects và thường phát action mới. Reducer quyết định state mới một cách đồng bộ, thuần. **ComponentStore.effect** là cơ chế khác: nó thường gọi local updater và không bắt buộc phát global action.

Trong **unit test effect**, chúng ta đăng ký subscription trực tiếp vào Observable do **createEffect** tạo để kiểm tra **action phát ra**. Không nên tự suy luận rằng state trong NgRx Store đã thay đổi nếu test chưa chạy reducers/runtime dispatch.

### 2.1. Đo đúng bốn đại lượng

| Đại lượng | Dụng cụ đo | Không đồng nghĩa với |
| --- | --- | --- |
| Input actions | Subject hoặc hot marbles | HTTP calls |
| API method calls | Jasmine spy | Observable thực sự được subscribe |
| API source subscriptions | Teardown spy, cold expectSubscriptions | Số output actions |
| Effect emissions | Subscribe effect$ hoặc expectObservable | State đã render lên UI |

Một request có thể có nhiều **HTTP attempts** nếu được retry. Hai observers của cùng output effect có thể tạo **hai subscription tới pipeline** nếu test tự subscribe hai lần; điều đó khác việc NgRx runtime chỉ đăng ký effect một lần.

## 3. Hợp đồng của một effect tìm kiếm latest-wins

Ví dụ có một panel tìm kiếm hiện hành. Mỗi lần Search Requested đều có **query** và **requestId** mới, kể cả refresh cùng query.

| Input | API phải làm gì? | Effect output |
| --- | --- | --- |
| Search Requested(A, 1) | Subscribe API search(A) | Success(A,1,items) hoặc Failed(A,1,code) |
| Search Requested(B, 2) khi A pending | Unsubscribe API A; subscribe B | Chỉ outcome của B |
| API của B lỗi | Trả Failed(B,2,code) | Outer effect tiếp tục sống |
| Search Canceled(requestId=2) | Unsubscribe B | Không phát Success/Failed cho B |
| Search Canceled(requestId=1) khi B pending | Không hủy B | B vẫn có thể thành công |
| Page Reset | Hủy current search | Không phát outcome của pending search |
| Selection Changed | Không mở API search | Không phát outcome |
| Search Requested sau lỗi/Cancel | Mở request mới | Có outcome mới |

### 3.1. Vì sao phải dùng requestId?

~~~text
t0  Search Requested("rxjs", requestId=10)
t1  Search Requested("rxjs", requestId=11)
t2  Response từ 10
t3  Response từ 11

Cùng query nhưng khác LƯỢT:
- switchMap bỏ subscription 10 khi 11 bắt đầu.
- reducer cần guard current requestId nếu nhận outcome từ nguồn khác.
~~~

Trong bài test, dùng ID có giá trị xác định như 10, 11; không tạo ID bằng Date.now hoặc random làm kết quả khó tái hiện.

## 4. Domain model và Action Groups

### 4.1. Product và error code

~~~typescript
// products.model.ts
export interface Product {
  readonly id: string;
  readonly name: string;
}

export type SearchErrorCode =
  | 'NETWORK'
  | 'SERVER'
  | 'UNAUTHORIZED'
  | 'UNKNOWN';
~~~

### 4.2. Action definitions

~~~typescript
// products.actions.ts
import {
  createActionGroup,
  emptyProps,
  props,
} from '@ngrx/store';
import type {
  Product,
  SearchErrorCode,
} from './products.model';

export const ProductsPageActions = createActionGroup({
  source: 'Products Page',
  events: {
    'Search Requested': props<{
      query: string;
      requestId: number;
    }>(),
    'Search Canceled': props<{
      requestId: number;
    }>(),
    'Page Reset': emptyProps(),
    'Selection Changed': props<{
      productId: string;
    }>(),
  },
});

export const ProductsApiActions = createActionGroup({
  source: 'Products API',
  events: {
    'Search Succeeded': props<{
      query: string;
      requestId: number;
      products: readonly Product[];
    }>(),
    'Search Failed': props<{
      query: string;
      requestId: number;
      code: SearchErrorCode;
    }>(),
  },
});
~~~

**Action là sự kiện có ngữ nghĩa:** Page phát yêu cầu tìm kiếm; API outcome mô tả kết quả. Cancel và Reset được reducer xử lý để dừng loading; Effect quan sát chúng để unsubscribe HTTP. Khi thiết kế thêm optimistic update hoặc request theo nhiều key, cần bổ sung identity tương ứng.

### 4.3. API thật trả cold Observable

~~~typescript
// products.api.ts
import { Injectable, inject } from '@angular/core';
import {
  HttpClient,
  HttpErrorResponse,
} from '@angular/common/http';
import { Observable } from 'rxjs';
import type {
  Product,
  SearchErrorCode,
} from './products.model';

@Injectable({ providedIn: 'root' })
export class ProductsApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly Product[]> {
    return this.http.get<readonly Product[]>(
      '/api/products',
      { params: { q: query } },
    );
  }
}

export function toSearchErrorCode(
  error: unknown,
): SearchErrorCode {
  if (!(error instanceof HttpErrorResponse)) {
    return 'UNKNOWN';
  }

  if (error.status === 0) return 'NETWORK';
  if (error.status === 401) return 'UNAUTHORIZED';
  if (error.status >= 500) return 'SERVER';

  return 'UNKNOWN';
}
~~~

**HttpClient.get<Product[]>() là khai báo kiểu tĩnh, không phải runtime JSON validation.** Nếu API trả dữ liệu thiếu ID, cần validator ở boundary trước khi emit Success. Mapper error chỉ đưa mã an toàn vào Store, không đưa raw HTTP response/URL/token/stack vào action.


## 5. Effect chính: switchMap, inner catchError và Cancel theo ID

~~~typescript
// products.effects.ts
import { Injectable, inject } from '@angular/core';
import {
  Actions,
  createEffect,
  ofType,
} from '@ngrx/effects';
import {
  catchError,
  defer,
  filter,
  map,
  of,
  switchMap,
  takeUntil,
} from 'rxjs';

import {
  ProductsPageActions,
  ProductsApiActions,
} from './products.actions';
import {
  ProductsApi,
  toSearchErrorCode,
} from './products.api';

@Injectable()
export class ProductsEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(ProductsApi);

  readonly search$ = createEffect(() =>
    this.actions$.pipe(
      ofType(ProductsPageActions.searchRequested),

      // Một panel chỉ quan tâm yêu cầu mới nhất.
      switchMap(({ query, requestId }) =>
        defer(() => this.api.search(query)).pipe(
          map((products) =>
            ProductsApiActions.searchSucceeded({
              query,
              requestId,
              products,
            }),
          ),

          // Error của một HTTP không kết thúc outer Actions.
          catchError((error: unknown) =>
            of(ProductsApiActions.searchFailed({
              query,
              requestId,
              code: toSearchErrorCode(error),
            })),
          ),

          // Cancel đúng request hoặc Reset cả panel.
          takeUntil(
            this.actions$.pipe(
              ofType(
                ProductsPageActions.searchCanceled,
                ProductsPageActions.pageReset,
              ),
              filter((action) =>
                action.type === ProductsPageActions.pageReset.type ||
                ('requestId' in action &&
                 action.requestId === requestId),
              ),
            ),
          ),
        ),
      ),
    ),
  );
}
~~~

### 5.1. Các ranh giới teardown

- **Actions ở outer:** Effect lắng nghe khi được NgRx runtime đăng ký hoặc unit test subscribe trực tiếp.
- **switchMap:** Search Requested mới làm unsubscribe API request cũ, trước khi tiếp tục với inner mới.
- **defer:** Lời gọi API xảy ra khi inner được subscribe; nếu API adapter throw đồng bộ trước khi trả Observable, nó thành error notification để catchError xử lý.
- **catchError trong inner:** HTTP lỗi tạo một Search Failed action; outer Actions tiếp tục chờ sự kiện sau.
- **takeUntil trong inner:** Cancel/Reset dừng request đang chạy mà không complete cả effect; Cancel ID cũ không hủy ID mới.
- **RequestId ở output:** Reducer có thể từ chối kết quả trễ từ các nguồn không trực tiếp thuộc RxJS inner subscription.

**Không coi unsubscribe là backend rollback.** Một HTTP GET chưa hoàn tất có thể được hủy phía client, nhưng một POST quan trọng có thể đã được server xử lý trước khi client hủy. Khi test mutation, cần contract phía server và idempotency, không chỉ assert hủy subscription.

### 5.2. Vì sao không dùng finalize để phát success?

~~~typescript
// PHẢN VÍ DỤ, KHÔNG dùng trong Effect thật:
api.search(query).pipe(
  finalize(() => {
    // finalize cũng chạy khi error hoặc unsubscribe.
    logAsSuccessfulSearch();
  }),
);
~~~

**finalize không phân biệt nguyên nhân kết thúc.** Dùng hành động có ngữ nghĩa Success khi nhận response hợp lệ, Failed khi lỗi, và command Cancel cho người dùng chủ động hủy. Với request bị superseded, có thể ghi telemetry theo event riêng thay vì coi nó là failure.

### 5.3. Một effect được đăng ký chạy khác với một effect Observable trong test

Khi ứng dụng khai báo **provideEffects(ProductsEffects)**, NgRx runtime đăng ký và subscribe các effects, rồi dispatch output action về Store. Trong unit test dưới đây, **không gọi provideEffects**; ta tự subscribe **effects.search$** và lưu những action đã phát. Nếu vừa provideEffects vừa subscribe thủ công, một action input có thể bị xử lý hai lần do **hai subscriptions vào pipeline**, làm số API calls tăng giả.

## 6. Setup unit test: provideMockActions và API spy

### 6.1. TestBed thiết lập một nguồn Actions điều khiển được

~~~typescript
// products.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { Action } from '@ngrx/store';
import { provideMockActions } from '@ngrx/effects/testing';
import { Subject, Subscription } from 'rxjs';

import { ProductsEffects } from './products.effects';
import { ProductsApi } from './products.api';
import {
  ProductsPageActions,
  ProductsApiActions,
} from './products.actions';

describe('ProductsEffects with mocked Actions/API', () => {
  let actionsSubject: Subject<Action>;
  let apiSpy: jasmine.SpyObj<ProductsApi>;
  let effects: ProductsEffects;
  let outputSubscription: Subscription;
  let emitted: Action[];

  beforeEach(() => {
    actionsSubject = new Subject<Action>();

    apiSpy = jasmine.createSpyObj<ProductsApi>(
      'ProductsApi',
      ['search'],
    );

    emitted = [];

    TestBed.configureTestingModule({
      providers: [
        ProductsEffects,
        provideMockActions(() => actionsSubject.asObservable()),
        {
          provide: ProductsApi,
          useValue: apiSpy,
        },
      ],
    });

    effects = TestBed.inject(ProductsEffects);

    // Một subscription để quan sát một effect.
    outputSubscription = effects.search$.subscribe((action) => {
      emitted.push(action);
    });
  });

  afterEach(() => {
    outputSubscription.unsubscribe();
    actionsSubject.complete();
  });

  // Mỗi it ở các phần tiếp theo là một ca độc lập.
});
~~~

**provideMockActions** thay token **Actions** bằng stream do test kiểm soát. Nó **không biến API thật thành API giả**: phải cung cấp ProductsApi spy đúng token như trên.

**Thứ tự:** TestBed được cấu hình trước khi inject Effects; khi test gửi **actionsSubject.next(...)**, effect đã có một subscription nhận action. Các test dùng những giá trị output trong **emitted** để khẳng định behavior mà không đụng tới Store.

### 6.2. Những provider không cần cho test này

| Provider / API | Có cần không? | Lý do |
| --- | --- | --- |
| ProductsEffects | Có | Class under test |
| provideMockActions | Có | Input actions giả |
| ProductsApi spy | Có | Tránh HTTP thật, điều khiển outcomes |
| provideStore | Không | Effect chính chưa đọc selectors |
| provideMockStore | Không | Chưa có state selector dependency |
| provideEffects | Không | Đã subscribe effects.search$ thủ công |
| HttpTestingController | Không | Chưa dùng HttpClient thật |

Khi effect dùng selector hoặc cần kiểm tra dispatch → reducer → effect, thêm tầng test tương ứng; không dùng mọi provider trong tất cả bài test.

### 6.3. Vì sao phải unsubscribe test subscription?

Một HTTP Observable giả chưa complete có thể vẫn được effect subscribe. Nếu test không hủy **outputSubscription**, teardown xảy ra muộn do TestBed và có thể tạo test phụ thuộc thứ tự. Mỗi spec phải tự sở hữu và dọn subscriptions của nó. Không dùng một **Subject toàn cục** cho nhiều specs.

## 7. Happy path: đúng action, đúng API payload, đúng output

### 7.1. Trả thành công đồng bộ với of()

~~~typescript
import { of } from 'rxjs';
import type { Product } from './products.model';

it('Search Requested gọi API và phát Search Succeeded', () => {
  const products: readonly Product[] = [
    { id: 'P-1', name: 'Signals' },
    { id: 'P-2', name: 'RxJS' },
  ];

  apiSpy.search.and.returnValue(of(products));

  actionsSubject.next(
    ProductsPageActions.searchRequested({
      query: 'angular',
      requestId: 101,
    }),
  );

  expect(apiSpy.search).toHaveBeenCalledTimes(1);
  expect(apiSpy.search).toHaveBeenCalledOnceWith('angular');

  expect(emitted).toEqual([
    ProductsApiActions.searchSucceeded({
      query: 'angular',
      requestId: 101,
      products,
    }),
  ]);
});
~~~

**Ba assertion khác nhau:** đúng action làm effect kích hoạt, **API được gọi đúng payload**, và **output action** có cùng query/requestId và data. Chỉ spy **api.search** mà không assert output có thể bỏ sót lỗi map outcome.

### 7.2. API trả danh sách rỗng

~~~typescript
it('API trả [] vẫn là Search Succeeded', () => {
  apiSpy.search.and.returnValue(of([]));

  actionsSubject.next(
    ProductsPageActions.searchRequested({
      query: 'missing',
      requestId: 102,
    }),
  );

  expect(emitted).toEqual([
    ProductsApiActions.searchSucceeded({
      query: 'missing',
      requestId: 102,
      products: [],
    }),
  ]);
});
~~~

**Success([])** không đồng nghĩa HTTP error; reducer/UI có thể coi đó là trang trống. Không phát Failed chỉ vì danh sách không có sản phẩm.

### 7.3. Action không liên quan phải được bỏ qua

~~~typescript
it('Selection Changed không gọi API search', () => {
  actionsSubject.next(
    ProductsPageActions.selectionChanged({
      productId: 'P-9',
    }),
  );

  expect(apiSpy.search).not.toHaveBeenCalled();
  expect(emitted).toEqual([]);
});
~~~

Nếu bỏ **ofType**, một action không có query có thể đi vào code HTTP và làm sai params hoặc phát lỗi. Đây là test đơn giản nhưng có giá trị khi Effect được refactor.

### 7.4. Chỉ gọi method API chưa chắc HTTP đã được tạo

Spy **api.search** đếm số lần phương thức được gọi. Với HttpClient thật, search trả **cold Observable** và HTTP được gửi khi Observable có subscription. Trong Effect dùng **switchMap**, việc subscribe inner làm GET thực sự được tạo. Nhưng test spy không chứng minh network request ở Angular backend; dùng **HttpTestingController** ở một bài integration riêng.

## 8. Error path: catchError không được giết effect

### 8.1. Một HTTP error phải tạo Failed action an toàn

~~~typescript
import {
  throwError,
} from 'rxjs';
import { HttpErrorResponse } from '@angular/common/http';

it('503 tạo Failed với code SERVER', () => {
  apiSpy.search.and.returnValue(
    throwError(() => new HttpErrorResponse({
      status: 503,
      statusText: 'Service Unavailable',
    })),
  );

  actionsSubject.next(
    ProductsPageActions.searchRequested({
      query: 'signals',
      requestId: 201,
    }),
  );

  expect(emitted).toEqual([
    ProductsApiActions.searchFailed({
      query: 'signals',
      requestId: 201,
      code: 'SERVER',
    }),
  ]);
});
~~~

**Không assert nguyên raw error object trong output**: test ở đây bảo đảm mapper chỉ lưu error code an toàn. Một mapper trả message stack trace từ backend vào state là rủi ro riêng.

### 8.2. HTTP error thứ nhất rồi success ở request thứ hai

~~~typescript
it('sau error vẫn xử lý Search Requested tiếp theo', () => {
  apiSpy.search.and.returnValues(
    throwError(() => new Error('temporary')),
    of([{ id: 'P-3', name: 'Recovered' }]),
  );

  actionsSubject.next(
    ProductsPageActions.searchRequested({
      query: 'first',
      requestId: 202,
    }),
  );

  actionsSubject.next(
    ProductsPageActions.searchRequested({
      query: 'second',
      requestId: 203,
    }),
  );

  expect(apiSpy.search).toHaveBeenCalledTimes(2);

  expect(emitted).toEqual([
    ProductsApiActions.searchFailed({
      query: 'first',
      requestId: 202,
      code: 'UNKNOWN',
    }),
    ProductsApiActions.searchSucceeded({
      query: 'second',
      requestId: 203,
      products: [{ id: 'P-3', name: 'Recovered' }],
    }),
  ]);
});
~~~

Một test chỉ gọi HTTP error rồi assert Failed **không phát hiện** được lỗi phổ biến:

~~~typescript
// SAI: catchError ở outer có thể complete effect:
readonly badSearch$ = createEffect(() =>
  this.actions$.pipe(
    ofType(ProductsPageActions.searchRequested),
    switchMap(({ query }) => this.api.search(query)),
    catchError(() => of(/* chỉ một action failed */)),
  ),
);
~~~

Sau khi catchError ngoài cùng thay thế stream và nó complete, những Search Requested tiếp theo **không còn được xử lý**. Test **error → new search** phát hiện thiếu sót này.

### 8.3. Lỗi đồng bộ ở API factory cũng cần được chuẩn hóa

~~~typescript
it('API spy throw đồng bộ vẫn thành Failed action', () => {
  apiSpy.search.and.throwError('sync adapter failure');

  actionsSubject.next(
    ProductsPageActions.searchRequested({
      query: 'runtime',
      requestId: 204,
    }),
  );

  expect(emitted).toEqual([
    ProductsApiActions.searchFailed({
      query: 'runtime',
      requestId: 204,
      code: 'UNKNOWN',
    }),
  ]);
});
~~~

**defer** trong Effect giúp lỗi throw trong factory đi vào stream và được catch ở inner. Đây là một boundary defensive cho adapter/SDK không luôn trả Observable đúng hợp đồng; không phải lời khuyên để API service thường xuyên throw đồng bộ.

## 9. Kết quả đến muộn và việc hủy Observable thật sự

Test happy path với **of()** hoàn tất đồng bộ, nên không thể tạo tình huống hai request chồng lấn. Để kiểm tra race, trả **Subject** chưa complete từ API spy.

### 9.1. A pending rồi B bắt đầu: Subject A mất subscriber

~~~typescript
import { Subject } from 'rxjs';
import type { Product } from './products.model';

it('switchMap unsubscribe A khi B thay thế', () => {
  const resultA$ = new Subject<readonly Product[]>();
  const resultB$ = new Subject<readonly Product[]>();

  apiSpy.search.and.callFake((query) =>
    query === 'signal'
      ? resultA$.asObservable()
      : resultB$.asObservable(),
  );

  actionsSubject.next(
    ProductsPageActions.searchRequested({
      query: 'signal',
      requestId: 301,
    }),
  );

  expect(resultA$.observed).toBeTrue();

  actionsSubject.next(
    ProductsPageActions.searchRequested({
      query: 'rxjs',
      requestId: 302,
    }),
  );

  expect(resultA$.observed).toBeFalse();
  expect(resultB$.observed).toBeTrue();

  // Một producer khác vẫn phát vào Subject A.
  resultA$.next([{ id: 'OLD', name: 'Stale' }]);
  expect(emitted).toEqual([]);

  resultB$.next([{ id: 'NEW', name: 'Latest' }]);

  expect(emitted).toEqual([
    ProductsApiActions.searchSucceeded({
      query: 'rxjs',
      requestId: 302,
      products: [{ id: 'NEW', name: 'Latest' }],
    }),
  ]);

  resultA$.complete();
  resultB$.complete();
});
~~~

**Subject.observed** có trong các RxJS phiên bản mới. Nó là chỉ báo hữu ích cho unit test, nhưng **test teardown spy** hoặc **expectSubscriptions** là bằng chứng rõ ràng hơn khi cần xác định số lần subscription/unsubscription.

### 9.2. Vì sao không flush một HTTP request đã cancel?

Trong HttpTestingController, khi một TestRequest đã **cancelled**, việc cố **flush** nó không tương đương với một server callback vẫn có thể đi qua subscription. Để test late results, dùng **Subject/fake SDK** như trên hoặc **gọi reducer trực tiếp với stale outcome**. Việc một Subject vẫn phát giá trị không có nghĩa subscriber bị hủy sẽ nhận giá trị ấy.

### 9.3. Thay cùng query vẫn phải hủy request cũ

~~~typescript
it('cùng query nhưng requestId mới thay Observable cũ', () => {
  const first$ = new Subject<readonly Product[]>();
  const second$ = new Subject<readonly Product[]>();

  apiSpy.search.and.returnValues(
    first$.asObservable(),
    second$.asObservable(),
  );

  actionsSubject.next(
    ProductsPageActions.searchRequested({
      query: 'rxjs',
      requestId: 310,
    }),
  );

  actionsSubject.next(
    ProductsPageActions.searchRequested({
      query: 'rxjs',
      requestId: 311,
    }),
  );

  expect(apiSpy.search).toHaveBeenCalledTimes(2);
  expect(first$.observed).toBeFalse();
  expect(second$.observed).toBeTrue();

  second$.next([]);

  expect(emitted).toEqual([
    ProductsApiActions.searchSucceeded({
      query: 'rxjs',
      requestId: 311,
      products: [],
    }),
  ]);
});
~~~

Không thêm **distinctUntilChanged(query)** vào luồng **explicit Search Requested** nếu người dùng có quyền Refresh/Retry cùng query; nó có thể vô tình nuốt lượt yêu cầu mới.


## 10. Cancel đúng requestId và Page Reset

### 10.1. Cancel request đang chạy không phát Failed

~~~typescript
it('Cancel current ID hủy API và không emit outcome', () => {
  const pending$ = new Subject<readonly Product[]>();

  apiSpy.search.and.returnValue(pending$.asObservable());

  actionsSubject.next(
    ProductsPageActions.searchRequested({
      query: 'signals',
      requestId: 401,
    }),
  );

  expect(pending$.observed).toBeTrue();

  actionsSubject.next(
    ProductsPageActions.searchCanceled({
      requestId: 401,
    }),
  );

  expect(pending$.observed).toBeFalse();
  expect(emitted).toEqual([]);

  // Producer ngoài vẫn có thể phát nhưng subscriber đã dọn.
  pending$.next([{ id: 'P-LATE', name: 'Late' }]);
  expect(emitted).toEqual([]);

  pending$.complete();
});
~~~

**Cancel không phải API error.** Effect không sinh Search Succeeded/Failed khi HTTP bị unsubscribe; Search Canceled là action do Page phát và reducer có thể dùng để đổi status. Test không được kỳ vọng Cancel tự biến thành Failed.

### 10.2. Cancel ID cũ không hủy search mới

~~~typescript
it('Cancel của A không dừng request B', () => {
  const a$ = new Subject<readonly Product[]>();
  const b$ = new Subject<readonly Product[]>();

  apiSpy.search.and.returnValues(
    a$.asObservable(),
    b$.asObservable(),
  );

  actionsSubject.next(
    ProductsPageActions.searchRequested({
      query: 'a',
      requestId: 410,
    }),
  );

  actionsSubject.next(
    ProductsPageActions.searchRequested({
      query: 'b',
      requestId: 411,
    }),
  );

  expect(a$.observed).toBeFalse();
  expect(b$.observed).toBeTrue();

  actionsSubject.next(
    ProductsPageActions.searchCanceled({
      requestId: 410,
    }),
  );

  // Lệnh hủy cũ bị lọc theo ID.
  expect(b$.observed).toBeTrue();

  b$.next([{ id: 'NEW', name: 'B' }]);

  expect(emitted).toEqual([
    ProductsApiActions.searchSucceeded({
      query: 'b',
      requestId: 411,
      products: [{ id: 'NEW', name: 'B' }],
    }),
  ]);

  b$.complete();
});
~~~

Nếu takeUntil dùng mọi Search Canceled mà **không lọc requestId**, lệnh Cancel cũ vẫn có thể dừng B, nhất là khi nhiều widget cùng dùng global Actions stream.

### 10.3. Reset hủy mọi pending search

~~~typescript
it('Page Reset unsubscribes current HTTP', () => {
  const pending$ = new Subject<readonly Product[]>();

  apiSpy.search.and.returnValue(pending$.asObservable());

  actionsSubject.next(
    ProductsPageActions.searchRequested({
      query: 'rxjs',
      requestId: 420,
    }),
  );

  expect(pending$.observed).toBeTrue();

  actionsSubject.next(ProductsPageActions.pageReset());

  expect(pending$.observed).toBeFalse();
  expect(emitted).toEqual([]);
});
~~~

**Reset request không phải destroy Effect.** Outer pipeline vẫn tiếp tục nhận Search Requested mới. Nếu Reset xảy ra lúc logout, reducer/session manager còn phải xóa data riêng tư và cache theo scope chứ không chỉ unsubscribe GET.

### 10.4. Search mới sau Cancel vẫn hoạt động

~~~typescript
it('Cancel không giết outer effect', () => {
  const first$ = new Subject<readonly Product[]>();

  apiSpy.search.and.returnValues(
    first$.asObservable(),
    of([{ id: 'P-2', name: 'Recovered' }]),
  );

  actionsSubject.next(
    ProductsPageActions.searchRequested({
      query: 'first',
      requestId: 430,
    }),
  );

  actionsSubject.next(
    ProductsPageActions.searchCanceled({
      requestId: 430,
    }),
  );

  expect(first$.observed).toBeFalse();

  actionsSubject.next(
    ProductsPageActions.searchRequested({
      query: 'second',
      requestId: 431,
    }),
  );

  expect(emitted).toEqual([
    ProductsApiActions.searchSucceeded({
      query: 'second',
      requestId: 431,
      products: [{ id: 'P-2', name: 'Recovered' }],
    }),
  ]);
});
~~~

Nếu đặt **takeUntil** ở outer thay vì trong switchMap inner, Cancel có thể complete toàn effect và test trên sẽ fail. Effect đúng hủy một request mà không phá subscription nghe Actions của các lượt tiếp theo.

## 11. Teardown spy: đo unsubscribe thay vì chỉ đo value

Subject.observed cho biết còn subscriber hay không. Với SDK có dispose handle, một **Observable trả cleanup function** giúp kiểm tra ownership rõ hơn.

~~~typescript
import { Observable } from 'rxjs';

it('switchMap chạy cleanup của API A khi B thay thế', () => {
  const cleanupA = jasmine.createSpy('cleanup A');
  const cleanupB = jasmine.createSpy('cleanup B');

  const responseA$ = new Observable<readonly Product[]>(
    () => () => cleanupA(),
  );

  const responseB$ = new Observable<readonly Product[]>(
    () => () => cleanupB(),
  );

  apiSpy.search.and.returnValues(responseA$, responseB$);

  actionsSubject.next(
    ProductsPageActions.searchRequested({
      query: 'a',
      requestId: 501,
    }),
  );

  actionsSubject.next(
    ProductsPageActions.searchRequested({
      query: 'b',
      requestId: 502,
    }),
  );

  expect(cleanupA).toHaveBeenCalledTimes(1);
  expect(cleanupB).not.toHaveBeenCalled();

  actionsSubject.next(
    ProductsPageActions.searchCanceled({
      requestId: 502,
    }),
  );

  expect(cleanupB).toHaveBeenCalledTimes(1);
  expect(emitted).toEqual([]);
});
~~~

Teardown chạy khi complete/error **hoặc** unsubscribe, không chỉ khi người dùng Cancel. Để phân loại nguyên nhân trong telemetry, theo dõi một event/context riêng. Teardown hai lần có thể là dấu hiệu test tạo hai subscriptions vào cùng effect pipeline.

### 11.1. Hủy chính output subscription của unit test

~~~typescript
it('unsubscribing effect output dừng pending API', () => {
  const cleanup = jasmine.createSpy('API disposed');

  apiSpy.search.and.returnValue(
    new Observable<readonly Product[]>(() =>
      () => cleanup(),
    ),
  );

  actionsSubject.next(
    ProductsPageActions.searchRequested({
      query: 'pending',
      requestId: 503,
    }),
  );

  outputSubscription.unsubscribe();

  expect(cleanup).toHaveBeenCalledTimes(1);
});
~~~

**Đây là test subscription do unit test sở hữu**, không phải bằng chứng Angular injector đã destroy một Effect trong route. Integration test phải dùng provider/owner tương đương ứng dụng thật; không giả định rời URL luôn destroy root-provided Effects.


## 12. TestScheduler: Actions hot và API cold

Các test với Subject tạo được race, nhưng khi cần xác nhận **frame emit** và **lúc unsubscribe chính xác**, dùng RxJS TestScheduler:

- **hot(...)** mô phỏng action stream đã/đang phát tại các frame nhất định.
- **cold(...)** mô phỏng API Observable tính lịch phát **từ thời điểm được subscribe**.
- **expectObservable** kiểm tra outcome actions và completion/error.
- **expectSubscriptions** kiểm tra khoảng thời gian source API được subscribe, từ đó chứng minh unsubscribe.

### 12.1. Marble notation

| Ký hiệu | Ý nghĩa |
| --- | --- |
| a, b, s, f | Một emission tại một frame |
| - | Một frame thời gian ảo |
| &#124; | Complete |
| # | Error |
| ^ | Subscribe trong subscription marbles |
| ! | Unsubscribe |
| (ab) | Hai emissions trong một frame |

Không dùng **setTimeout/sleep** để mô phỏng thời gian nếu TestScheduler có thể mô tả toàn bộ thứ tự.

### 12.2. B thay A: API A thật sự unsubscribe

~~~typescript
// products.effects.marble.spec.ts
import { TestBed } from '@angular/core/testing';
import { Action } from '@ngrx/store';
import { provideMockActions } from '@ngrx/effects/testing';
import { Observable } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

import { ProductsEffects } from './products.effects';
import { ProductsApi } from './products.api';
import type { Product } from './products.model';
import {
  ProductsPageActions,
  ProductsApiActions,
} from './products.actions';

it('marble: B thay A và A bị unsubscribe', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    const input$: Observable<Action> = hot('a---b------|', {
      a: ProductsPageActions.searchRequested({
        query: 'a',
        requestId: 1,
      }),
      b: ProductsPageActions.searchRequested({
        query: 'b',
        requestId: 2,
      }),
    });

    const old$ = cold('------p|', {
      p: [{ id: 'OLD', name: 'Old' }],
    });

    const latest$ = cold('--p|', {
      p: [{ id: 'NEW', name: 'New' }],
    });

    const spy = jasmine.createSpyObj<ProductsApi>(
      'ProductsApi',
      ['search'],
    );
    spy.search.and.callFake((q) =>
      q === 'a' ? old$ : latest$,
    );

    TestBed.configureTestingModule({
      providers: [
        ProductsEffects,
        provideMockActions(() => input$),
        { provide: ProductsApi, useValue: spy },
      ],
    });

    const effects = TestBed.inject(ProductsEffects);

    // A đăng ký frame 0, B đến frame 4.
    // A dự kiến emit frame 6, nhưng đã bị cắt frame 4.
    // B emit frame 4+2 = 6, input complete frame 11.
    expectObservable(effects.search$).toBe(
      '------s----|',
      {
        s: ProductsApiActions.searchSucceeded({
          query: 'b',
          requestId: 2,
          products: [{ id: 'NEW', name: 'New' }],
        }),
      },
    );

    expectSubscriptions(old$.subscriptions).toBe('^---!');
    expectSubscriptions(latest$.subscriptions).toBe('----^--!');
  });
});
~~~

**Hai assertions cùng cần:** expectObservable chứng minh chỉ B phát outcome; expectSubscriptions chứng minh **API A được unsubscribe tại frame 4**. Một test chỉ dùng output có thể bỏ sót nguồn A vẫn tiêu tốn công việc nhưng bị filter ở một tầng khác.

**Tổ chức file test:** Đây là spec độc lập với suite phần 6. Không vừa sử dụng setup phần 6 (đã subscribe Effect) vừa cấu hình TestBed thêm trong cùng spec; mỗi scenario có injector và nguồn action riêng.

### 12.3. Marble: API error rồi action sau vẫn được xử lý

~~~typescript
it('marble: A failed rồi B success', () => {
  const scheduler = new TestScheduler((a, b) => {
    expect(a).toEqual(b);
  });

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    const actions$ = hot('a----b--|', {
      a: ProductsPageActions.searchRequested({
        query: 'a',
        requestId: 1,
      }),
      b: ProductsPageActions.searchRequested({
        query: 'b',
        requestId: 2,
      }),
    });

    const failed$ = cold<readonly Product[]>(
      '--#',
      {},
      new Error('temporary'),
    );

    const okay$ = cold('-p|', {
      p: [{ id: 'OK', name: 'Recovered' }],
    });

    const spy = jasmine.createSpyObj<ProductsApi>(
      'ProductsApi',
      ['search'],
    );
    spy.search.and.callFake((q) =>
      q === 'a' ? failed$ : okay$,
    );

    TestBed.configureTestingModule({
      providers: [
        ProductsEffects,
        provideMockActions(() => actions$),
        { provide: ProductsApi, useValue: spy },
      ],
    });

    const effects = TestBed.inject(ProductsEffects);

    // A frame 0, error frame 2; B frame 5,
    // B success frame 6; outer complete frame 8.
    expectObservable(effects.search$).toBe(
      '--f---s-|',
      {
        f: ProductsApiActions.searchFailed({
          query: 'a',
          requestId: 1,
          code: 'UNKNOWN',
        }),
        s: ProductsApiActions.searchSucceeded({
          query: 'b',
          requestId: 2,
          products: [{ id: 'OK', name: 'Recovered' }],
        }),
      },
    );

    expectSubscriptions(failed$.subscriptions).toBe('^-!');
    expectSubscriptions(okay$.subscriptions).toBe('-----^-!');
  });
});
~~~

Marble này phát hiện bug **catchError ngoài cùng**: nếu outer effect complete khi A lỗi, không thể có Success của B ở frame 6.

### 12.4. Marble: Cancel trước khi response

~~~typescript
it('marble: Cancel cắt inner, outer sống tới cuối input', () => {
  const scheduler = new TestScheduler((a, b) => {
    expect(a).toEqual(b);
  });

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    const input$ = hot('a---c----|', {
      a: ProductsPageActions.searchRequested({
        query: 'pending',
        requestId: 77,
      }),
      c: ProductsPageActions.searchCanceled({
        requestId: 77,
      }),
    });

    const api$ = cold('-------p|', {
      p: [{ id: 'LATE', name: 'Never emitted' }],
    });

    const spy = jasmine.createSpyObj<ProductsApi>(
      'ProductsApi',
      ['search'],
    );
    spy.search.and.returnValue(api$);

    TestBed.configureTestingModule({
      providers: [
        ProductsEffects,
        provideMockActions(() => input$),
        { provide: ProductsApi, useValue: spy },
      ],
    });

    const effects = TestBed.inject(ProductsEffects);

    // Không output; outer hoàn tất khi Actions complete
    // tại frame 9, chứ không phải tại Cancel frame 4.
    expectObservable(effects.search$).toBe('---------|');
    expectSubscriptions(api$.subscriptions).toBe('^---!');
  });
});
~~~

Để kiểm tra **Cancel → Search tiếp**, thêm một Search Requested sau c trong hot Actions, trả API B và assert outcome. Trường hợp trên chỉ cô lập hành vi hủy một request.

## 13. Khi test API giả, phải kiểm soát cả lần subscription

Một lỗi thường gặp là:

~~~typescript
const result$ = of([{ id: 'P-1', name: 'A' }]);
apiSpy.search.and.returnValue(result$);

expect(apiSpy.search).toHaveBeenCalledTimes(0);
~~~

Dòng assert này, nếu chạy trước trigger, chỉ chứng minh **chưa gọi method**. Nó không chứng minh **sẽ có HTTP khi trigger**. Trong các test integration, dùng HttpTestingController; trong unit test dùng Observable mock với counter:

~~~typescript
import { defer, of } from 'rxjs';

it('một Search Requested tạo một API subscription', () => {
  let subscribed = 0;

  apiSpy.search.and.returnValue(
    defer(() => {
      subscribed++;
      return of([{ id: 'P-1', name: 'A' }]);
    }),
  );

  expect(subscribed).toBe(0);

  actionsSubject.next(
    ProductsPageActions.searchRequested({
      query: 'a',
      requestId: 600,
    }),
  );

  expect(apiSpy.search).toHaveBeenCalledTimes(1);
  expect(subscribed).toBe(1);
  expect(emitted.length).toBe(1);
});
~~~

**Đây là hai phép đo khác nhau:** method call count ở API boundary và Observable subscribe count trong fake. Với API thật, mỗi cold HttpClient subscription thường tạo một request HTTP; HttpTestingController chứng minh điều đó chính xác hơn.


## 14. Kiểm thử reducer riêng: effect output chưa phải state

Một effect có thể phát đúng Search Succeeded nhưng reducer quên kiểm tra requestId và lưu dữ liệu cũ. Ngược lại, reducer có guard đúng nhưng effect dùng mergeMap làm cả request cũ lẫn mới tiếp tục. Vì vậy hai tầng cần test riêng.

### 14.1. Reducer có guard query và requestId

~~~typescript
// products.reducer.ts
import { createReducer, on } from '@ngrx/store';

import type {
  Product,
  SearchErrorCode,
} from './products.model';
import {
  ProductsPageActions,
  ProductsApiActions,
} from './products.actions';

export interface ProductsState {
  readonly status:
    | 'idle' | 'loading' | 'success'
    | 'error' | 'canceled';
  readonly query: string;
  readonly activeRequestId: number | null;
  readonly products: readonly Product[];
  readonly errorCode: SearchErrorCode | null;
}

export const initialProductsState: ProductsState = {
  status: 'idle',
  query: '',
  activeRequestId: null,
  products: [],
  errorCode: null,
};

export const productsReducer = createReducer(
  initialProductsState,

  on(ProductsPageActions.searchRequested, (
    _state,
    { query, requestId },
  ): ProductsState => ({
    status: 'loading',
    query,
    activeRequestId: requestId,
    products: [],
    errorCode: null,
  })),

  on(ProductsApiActions.searchSucceeded, (
    state,
    { query, requestId, products },
  ): ProductsState => {
    if (
      state.status !== 'loading' ||
      state.activeRequestId !== requestId ||
      state.query !== query
    ) {
      return state;
    }

    return {
      status: 'success',
      query,
      activeRequestId: null,
      products: [...products],
      errorCode: null,
    };
  }),

  on(ProductsApiActions.searchFailed, (
    state,
    { query, requestId, code },
  ): ProductsState => {
    if (
      state.status !== 'loading' ||
      state.activeRequestId !== requestId ||
      state.query !== query
    ) {
      return state;
    }

    return {
      status: 'error',
      query,
      activeRequestId: null,
      products: [],
      errorCode: code,
    };
  }),

  on(ProductsPageActions.searchCanceled, (
    state,
    { requestId },
  ): ProductsState => {
    if (
      state.status !== 'loading' ||
      state.activeRequestId !== requestId
    ) {
      return state;
    }

    return {
      ...state,
      status: 'canceled',
      activeRequestId: null,
      products: [],
      errorCode: null,
    };
  }),

  on(ProductsPageActions.pageReset,
    (): ProductsState => ({
      ...initialProductsState,
      products: [],
    }),
  ),
);
~~~

**Tại sao reducer vẫn guard?** Một outcome có thể đến từ SDK không hợp tác hủy, action replay, hoặc Effect khác. Guard tại reducer bảo vệ state cuối cùng khỏi stale success và stale failure.

### 14.2. Unit reducer test cho stale outcome

~~~typescript
it('reducer giữ B khi Success của A tới trễ', () => {
  const A = ProductsPageActions.searchRequested({
    query: 'a',
    requestId: 1,
  });
  const B = ProductsPageActions.searchRequested({
    query: 'b',
    requestId: 2,
  });

  let state = productsReducer(initialProductsState, A);
  state = productsReducer(state, B);

  const pendingB = state;

  state = productsReducer(
    state,
    ProductsApiActions.searchSucceeded({
      query: 'a',
      requestId: 1,
      products: [{ id: 'OLD', name: 'Stale' }],
    }),
  );

  expect(state).toBe(pendingB);
  expect(state.status).toBe('loading');

  state = productsReducer(
    state,
    ProductsApiActions.searchSucceeded({
      query: 'b',
      requestId: 2,
      products: [{ id: 'NEW', name: 'Latest' }],
    }),
  );

  expect(state.status).toBe('success');
  expect(state.products[0].id).toBe('NEW');
});
~~~

**Reducer test không cần provideMockActions, HttpClient hay API spy.** Nó kiểm tra pure function state transition. Effect tests ở phần 7–12 kiểm tra action flow/cancellation; phối hợp mới cho thấy toàn feature được bảo vệ.

### 14.3. Helper assert state invariant sau mỗi transition

~~~typescript
export function assertProductsState(
  state: ProductsState,
): void {
  if (state.status === 'loading') {
    expect(state.activeRequestId).not.toBeNull();
    expect(state.errorCode).toBeNull();
    expect(state.products).toEqual([]);
  } else {
    expect(state.activeRequestId).toBeNull();
  }

  if (state.status === 'error') {
    expect(state.errorCode).not.toBeNull();
  } else {
    expect(state.errorCode).toBeNull();
  }

  if (state.status !== 'success') {
    expect(state.products).toEqual([]);
  }
}
~~~

Không chỉ assert state cuối sau Reset: một action trước đó có thể đã tạo status=loading nhưng activeRequestId=null; Reset làm state hợp lệ trở lại và che lỗi nếu test không kiểm tra sau từng bước.

## 15. Integration: Store thật + Effect thật + HttpTestingController

Unit test với API giả chứng minh Effect gọi đúng method và phát đúng output. Integration test kiểm tra NgRx runtime **dispatch outcome**, reducer cập nhật state và **HTTP request thật trong testing backend** được hủy đúng.

### 15.1. Setup: không dùng provideMockActions

~~~typescript
// products.integration.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { Store, provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

import { ProductsPageActions } from './products.actions';
import { ProductsEffects } from './products.effects';
import {
  ProductsState,
  productsReducer,
} from './products.reducer';

describe('Products NgRx integration', () => {
  let store: Store<{ products: ProductsState }>;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore({
          products: productsReducer,
        }),
        provideEffects(ProductsEffects),
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    store = TestBed.inject(Store);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });
});
~~~

**Khác unit test:** không inject API spy, không provideMockActions, và **không subscribe effects.search$ thủ công**. NgRx runtime đã sở hữu subscription vào Effect và tự dispatch outcome. Với HttpClient, **provideHttpClient() phải đứng trước provideHttpClientTesting()**.

### 15.2. Dispatch → GET → reducer success

~~~typescript
it('Search Requested dẫn đến HTTP và state success', () => {
  const current = store.selectSignal(
    (root) => root.products,
  );

  store.dispatch(
    ProductsPageActions.searchRequested({
      query: 'signals',
      requestId: 701,
    }),
  );

  expect(current().status).toBe('loading');

  const req = http.expectOne((r) =>
    r.method === 'GET' &&
    r.url === '/api/products' &&
    r.params.get('q') === 'signals',
  );

  req.flush([{ id: 'P-1', name: 'Signals' }]);

  expect(current().status).toBe('success');
  expect(current().products).toEqual([
    { id: 'P-1', name: 'Signals' },
  ]);
  assertProductsState(current());
});
~~~

**Test này đi qua nhiều tầng:** dispatch action → reducer loading → Effect API GET → HTTP testing response → Effect Success → NgRx dispatch → reducer success. Nó không thay thế unit tests nhưng phát hiện lỗi DI/provider/registration.

### 15.3. B hủy GET A và chỉ lưu B

~~~typescript
it('request B cancel A và only B changes Store', () => {
  const current = store.selectSignal(
    (root) => root.products,
  );

  store.dispatch(
    ProductsPageActions.searchRequested({
      query: 'a',
      requestId: 710,
    }),
  );

  const reqA = http.expectOne((r) =>
    r.params.get('q') === 'a',
  );

  store.dispatch(
    ProductsPageActions.searchRequested({
      query: 'b',
      requestId: 711,
    }),
  );

  expect(reqA.cancelled).toBeTrue();

  const reqB = http.expectOne((r) =>
    r.params.get('q') === 'b',
  );

  reqB.flush([{ id: 'P-B', name: 'B' }]);

  expect(current().query).toBe('b');
  expect(current().status).toBe('success');
  expect(current().products[0].id).toBe('P-B');
});
~~~

**Không flush một TestRequest đã cancel để giả lập response muộn.** Muốn kiểm tra stale outcome, gọi reducer trực tiếp hoặc dùng một API Subject giả không hợp tác hủy.

### 15.4. Reset hủy HTTP pending và xóa loading

~~~typescript
it('Page Reset cancel HTTP và reset state', () => {
  const current = store.selectSignal(
    (root) => root.products,
  );

  store.dispatch(
    ProductsPageActions.searchRequested({
      query: 'rx',
      requestId: 720,
    }),
  );

  const pending = http.expectOne((r) =>
    r.url === '/api/products' &&
    r.params.get('q') === 'rx',
  );

  store.dispatch(ProductsPageActions.pageReset());

  expect(pending.cancelled).toBeTrue();
  expect(current().status).toBe('idle');
  expect(current().activeRequestId).toBeNull();
  expect(current().products).toEqual([]);
});
~~~

### 15.5. HTTP 503 đi qua reducer mà không lưu raw response

~~~typescript
it('503 tạo safe error state', () => {
  const current = store.selectSignal(
    (root) => root.products,
  );

  store.dispatch(
    ProductsPageActions.searchRequested({
      query: 'broken',
      requestId: 730,
    }),
  );

  const req = http.expectOne((r) =>
    r.params.get('q') === 'broken',
  );

  req.flush(
    { internalTrace: 'SENSITIVE_DEBUG' },
    { status: 503, statusText: 'Unavailable' },
  );

  expect(current().status).toBe('error');
  expect(current().errorCode).toBe('SERVER');
  expect(JSON.stringify(current()))
    .not.toContain('SENSITIVE_DEBUG');
});
~~~

**Cancellation tại HttpTestingController chỉ là teardown ở client.** Nó không chứng minh server đã rollback một POST/PUT/DELETE; các thao tác ghi cần contract integration/idempotency riêng.


## 16. MockStore khi Effect phụ thuộc selector

Một số Effects cần đọc **workspaceId**, quyền truy cập hoặc filter hiện hành từ Store. Khi đó unit test vẫn dùng Actions/API giả, nhưng thêm **provideMockStore** để trả selector value có kiểm soát.

### 16.1. Ví dụ Effect đọc workspace hiện hành

~~~typescript
// workspace-search.effects.ts — ví dụ độc lập.
import { Injectable, inject } from '@angular/core';
import {
  Actions,
  createEffect,
  ofType,
} from '@ngrx/effects';
import {
  Store,
  createSelector,
} from '@ngrx/store';
import { concatLatestFrom } from '@ngrx/operators';
import {
  Observable,
  catchError,
  map,
  of,
  switchMap,
} from 'rxjs';

import type { Product } from './products.model';
import {
  ProductsPageActions,
  ProductsApiActions,
} from './products.actions';

interface RootState {
  session: {
    workspaceId: string;
  };
}

export const selectWorkspaceId = createSelector(
  (state: RootState) => state.session,
  (session) => session.workspaceId,
);

// API port: production có thể cài đặt bằng HttpClient,
// unit test sẽ provide một spy cho token này.
export abstract class WorkspaceProductsApi {
  abstract search(
    workspaceId: string,
    query: string,
  ): Observable<readonly Product[]>;
}

@Injectable()
export class WorkspaceSearchEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store<RootState>);
  private readonly api = inject(WorkspaceProductsApi);

  readonly search$ = createEffect(() =>
    this.actions$.pipe(
      ofType(ProductsPageActions.searchRequested),

      // Mỗi action lấy state mới nhất ngay lúc xử lý.
      concatLatestFrom(() =>
        this.store.select(selectWorkspaceId),
      ),

      switchMap(([action, workspaceId]) =>
        this.api.search(workspaceId, action.query).pipe(
          map((products) =>
            ProductsApiActions.searchSucceeded({
              query: action.query,
              requestId: action.requestId,
              products,
            }),
          ),
          catchError(() =>
            of(ProductsApiActions.searchFailed({
              query: action.query,
              requestId: action.requestId,
              code: 'UNKNOWN',
            })),
          ),
        ),
      ),
    ),
  );
}
~~~

**Đây là Effect thay thế để minh họa selector dependency**, không đăng ký cùng ProductsEffects chính cho cùng Search Requested nếu không muốn tạo hai GET. concatLatestFrom từ **@ngrx/operators** được dùng để lấy state khi action đến; không giữ snapshot context tại lúc tạo Effect.

**Ranh giới tenant:** Capture workspaceId rồi gọi API chưa đủ để chống cross-tenant data khi người dùng đổi workspace lúc GET còn pending. Cần action/generation làm invalidation và server luôn xác thực quyền; đây là một test bổ sung cho session-aware effect.

### 16.2. Test provideMockStore và API spy

~~~typescript
// workspace-search.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { Action } from '@ngrx/store';
import {
  MockStore,
  provideMockStore,
} from '@ngrx/store/testing';
import { provideMockActions } from '@ngrx/effects/testing';
import {
  Subject,
  of,
} from 'rxjs';

it('Effect lấy workspaceId từ selector giả', () => {
  const actions$ = new Subject<Action>();
  const api = jasmine.createSpyObj<WorkspaceProductsApi>(
    'WorkspaceProductsApi',
    ['search'],
  );

  api.search.and.returnValue(
    of([{ id: 'P-1', name: 'Workspace Product' }]),
  );

  TestBed.configureTestingModule({
    providers: [
      WorkspaceSearchEffects,
      provideMockActions(() => actions$.asObservable()),
      provideMockStore({
        selectors: [
          { selector: selectWorkspaceId, value: 'W-42' },
        ],
      }),
      { provide: WorkspaceProductsApi, useValue: api },
    ],
  });

  const effect = TestBed.inject(WorkspaceSearchEffects);
  const mockStore = TestBed.inject(MockStore);
  const output: Action[] = [];

  const sub = effect.search$.subscribe((a) => output.push(a));

  actions$.next(
    ProductsPageActions.searchRequested({
      query: 'signals',
      requestId: 801,
    }),
  );

  expect(api.search)
    .toHaveBeenCalledOnceWith('W-42', 'signals');

  expect(output).toEqual([
    ProductsApiActions.searchSucceeded({
      query: 'signals',
      requestId: 801,
      products: [{ id: 'P-1', name: 'Workspace Product' }],
    }),
  ]);

  sub.unsubscribe();
  actions$.complete();
  mockStore.resetSelectors();
});
~~~

**MockStore không chạy reducer thật.** Nó cung cấp giá trị selector xác định cho Effect. Nếu trong cùng test muốn thay workspace, có thể dùng **mockStore.overrideSelector(selectWorkspaceId, 'W-43')** và **mockStore.refreshState()** trước Search Requested mới.

Nếu Effect không đọc Store thì **không cần provideMockStore**, giữ setup nhỏ. Nếu muốn chứng minh selector được tính từ reducer state thật, dùng integration test với provideStore.

## 17. Functional Effects: nguồn action và DI giả vẫn có thể test

NgRx có hình thức **functional effects** thay vì class-based effect. Hợp đồng đầu vào/đầu ra không thay đổi: Actions stream vào, output action ra; khác là DI context và cách gọi effect factory trong test.

### 17.1. Functional effect đơn giản

~~~typescript
// health.effects.ts
import { inject } from '@angular/core';
import {
  Actions,
  createEffect,
  ofType,
} from '@ngrx/effects';
import {
  createActionGroup,
  emptyProps,
} from '@ngrx/store';
import { map } from 'rxjs';

export const HealthActions = createActionGroup({
  source: 'Health',
  events: {
    Ping: emptyProps(),
    Pong: emptyProps(),
  },
});

export const pingEffect = createEffect(
  (actions$ = inject(Actions)) =>
    actions$.pipe(
      ofType(HealthActions.ping),
      map(() => HealthActions.pong()),
    ),
  { functional: true },
);
~~~

### 17.2. Test functional effect trong injection context

~~~typescript
it('functional effect Ping -> Pong', () => {
  const input$ = new Subject<Action>();

  TestBed.configureTestingModule({
    providers: [
      provideMockActions(() => input$.asObservable()),
    ],
  });

  // inject(Actions) cần một Angular injection context.
  const result$ = TestBed.runInInjectionContext(
    () => pingEffect(),
  );

  const emitted: Action[] = [];
  const subscription = result$.subscribe((a) => {
    emitted.push(a);
  });

  input$.next(HealthActions.ping());

  expect(emitted).toEqual([HealthActions.pong()]);

  subscription.unsubscribe();
  input$.complete();
});
~~~

Với functional effect dùng thêm API dependency, test vẫn thay API token bằng spy trong providers rồi gọi factory qua **TestBed.runInInjectionContext**. Không cần convert functional effect thành class chỉ để test.

### 17.3. Không đồng nhất factory invocation với input action count

Nếu gọi **pingEffect()** hai lần và subscribe cả hai Observable, bạn đã tạo hai pipelines riêng trong unit test. Ở app thật, **provideEffects(...)** quyết định cách đăng ký. Để đếm một lần dispatch, test chỉ nên subscribe một output effect observable, trừ khi đang cố kiểm tra multi-subscriber behavior.

## 18. Effects dispatch:false: kiểm tra side effect, không kiểm tra action dispatch

Một effect có thể thực hiện **telemetry, localStorage, navigation** mà không phát một NgRx action mới. Với **dispatch:false**, runtime không dispatch emissions; unit test nên assert **side effect API được gọi**.

~~~typescript
// audit.effects.ts — ví dụ độc lập.
import { Injectable, inject } from '@angular/core';
import {
  Actions,
  createEffect,
  ofType,
} from '@ngrx/effects';
import { tap } from 'rxjs';

import { ProductsPageActions } from './products.actions';

export abstract class AuditPort {
  abstract recordSearch(query: string): void;
}

@Injectable()
export class AuditEffects {
  private readonly actions$ = inject(Actions);
  private readonly audit = inject(AuditPort);

  readonly record$ = createEffect(() =>
    this.actions$.pipe(
      ofType(ProductsPageActions.searchRequested),
      tap(({ query }) => this.audit.recordSearch(query)),
    ),
    { dispatch: false },
  );
}
~~~

~~~typescript
it('dispatch false ghi telemetry đúng một lần', () => {
  const actions$ = new Subject<Action>();
  const audit = jasmine.createSpyObj<AuditPort>(
    'AuditPort',
    ['recordSearch'],
  );

  TestBed.configureTestingModule({
    providers: [
      AuditEffects,
      provideMockActions(() => actions$.asObservable()),
      { provide: AuditPort, useValue: audit },
    ],
  });

  const effects = TestBed.inject(AuditEffects);
  const sub = effects.record$.subscribe();

  actions$.next(
    ProductsPageActions.searchRequested({
      query: 'signals',
      requestId: 901,
    }),
  );

  expect(audit.recordSearch)
    .toHaveBeenCalledOnceWith('signals');

  sub.unsubscribe();
  actions$.complete();
});
~~~

**Tinh tế:** Observable phía trong một dispatch:false Effect vẫn có thể emit **input action** khi unit test subscribe (tap không biến stream thành EMPTY). Cấu hình **dispatch:false** chỉ nói với **NgRx Effects runtime** rằng không dispatch emission ấy. Vì vậy không test bằng cách kỳ vọng Observable thô không phát next; test spy và metadata, hoặc integration test xác nhận không có action lặp.

### 18.1. Metadata test hữu ích khi refactor

~~~typescript
import { getEffectsMetadata } from '@ngrx/effects';

it('audit effect có dispatch false', () => {
  const metadata = getEffectsMetadata(
    TestBed.inject(AuditEffects),
  );

  expect(metadata.record$.dispatch).toBeFalse();
});
~~~

Test metadata này thuộc suite có provider AuditEffects ở trên. Nó bảo vệ một thay đổi cấu hình có thể vô tình biến action vào thành action được dispatch lại, gây vòng lặp.


## 19. Concurrency policy: cùng API giả nhưng outcome khác nhau

Chọn flattening operator không chỉ là quyết định hiệu năng mà còn là **business semantics**. Test phải nêu rõ yêu cầu trước khi assert số lần API được gọi.

| Operator | Khi B đến trong lúc A pending | Thường dùng cho | Assertion trọng tâm |
| --- | --- | --- | --- |
| **switchMap** | Unsubscribe A, subscribe B | Search/latest-wins | A teardown; chỉ B output |
| **exhaustMap** | B bị bỏ qua | Chống double-click submit | API gọi 1 lần khi A pending |
| **concatMap** | B được xếp hàng | Lưu tuần tự theo thứ tự | B chỉ bắt đầu sau A complete |
| **mergeMap** | A và B chạy song song | Công việc độc lập | Có 2 subscriptions; cả 2 outcomes |
| **groupBy + per-key operator** | Tùy từng entity key | Nhiều entity độc lập | A/B cùng key và khác key có policy riêng |

**Không thay switchMap search bằng exhaustMap chỉ để giảm API calls**: khi người dùng nhập query mới, exhaustMap có thể bỏ qua query mới và tiếp tục hiển thị query cũ. Ngược lại, dùng switchMap cho thao tác thanh toán có thể ngăn client nhận kết quả của request cũ nhưng **không rollback giao dịch trên server**.

### 19.1. Effect submit theo exhaustMap

~~~typescript
// drafts.effects.ts — ví dụ độc lập.
import { Injectable, inject } from '@angular/core';
import {
  Actions,
  createEffect,
  ofType,
} from '@ngrx/effects';
import {
  createActionGroup,
  props,
} from '@ngrx/store';
import {
  Observable,
  catchError,
  exhaustMap,
  map,
  of,
} from 'rxjs';

export const DraftActions = createActionGroup({
  source: 'Draft Editor',
  events: {
    'Save Requested': props<{ draftId: string }>(),
    'Save Succeeded': props<{ draftId: string }>(),
    'Save Failed': props<{ draftId: string }>(),
  },
});

export abstract class DraftApi {
  abstract saveDraft(draftId: string): Observable<void>;
}

@Injectable()
export class DraftEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(DraftApi);

  readonly save$ = createEffect(() =>
    this.actions$.pipe(
      ofType(DraftActions.saveRequested),

      // Khi A pending, bỏ những yêu cầu Save khác.
      exhaustMap(({ draftId }) =>
        this.api.saveDraft(draftId).pipe(
          map(() =>
            DraftActions.saveSucceeded({ draftId }),
          ),
          catchError(() =>
            of(DraftActions.saveFailed({ draftId })),
          ),
        ),
      ),
    ),
  );
}
~~~

### 19.2. Test double-click: B không gọi API khi A pending

~~~typescript
it('exhaustMap bỏ Save B trong lúc Save A đang chạy', () => {
  const actions$ = new Subject<Action>();
  const pendingA$ = new Subject<void>();
  const api = jasmine.createSpyObj<DraftApi>(
    'DraftApi',
    ['saveDraft'],
  );

  api.saveDraft.and.returnValue(pendingA$.asObservable());

  TestBed.configureTestingModule({
    providers: [
      DraftEffects,
      provideMockActions(() => actions$.asObservable()),
      { provide: DraftApi, useValue: api },
    ],
  });

  const effects = TestBed.inject(DraftEffects);
  const results: Action[] = [];
  const sub = effects.save$.subscribe((a) => results.push(a));

  actions$.next(DraftActions.saveRequested({ draftId: 'A' }));
  actions$.next(DraftActions.saveRequested({ draftId: 'B' }));

  // B bị bỏ, không vào hàng đợi.
  expect(api.saveDraft).toHaveBeenCalledTimes(1);
  expect(api.saveDraft).toHaveBeenCalledOnceWith('A');

  pendingA$.next(undefined);
  pendingA$.complete();

  expect(results).toEqual([
    DraftActions.saveSucceeded({ draftId: 'A' }),
  ]);

  // Sau A complete, lượt Save mới được nhận.
  api.saveDraft.and.returnValue(of(undefined));
  actions$.next(DraftActions.saveRequested({ draftId: 'C' }));

  expect(api.saveDraft).toHaveBeenCalledTimes(2);
  expect(results).toEqual([
    DraftActions.saveSucceeded({ draftId: 'A' }),
    DraftActions.saveSucceeded({ draftId: 'C' }),
  ]);

  sub.unsubscribe();
  actions$.complete();
});
~~~

**Mối nguy business:** exhaustMap bỏ Save B có thể không phù hợp nếu A/B là **hai draft khác nhau** và cả hai đều phải được lưu. Khi đó cần queue hoặc per-entity concurrency policy, không chọn toán tử theo thói quen.

### 19.3. concatMap: B đợi A, không bị bỏ

~~~typescript
// Thay EXHAUST bằng CONCAT trong một effect độc lập:
readonly saveSequentially$ = createEffect(() =>
  this.actions$.pipe(
    ofType(DraftActions.saveRequested),
    concatMap(({ draftId }) =>
      this.api.saveDraft(draftId).pipe(
        map(() => DraftActions.saveSucceeded({ draftId })),
        catchError(() =>
          of(DraftActions.saveFailed({ draftId })),
        ),
      ),
    ),
  ),
);
~~~

**Đoạn này là lựa chọn thay thế**, không đăng ký cả save$ và saveSequentially$ cho cùng Save Requested, vì sẽ gửi hai yêu cầu ghi dữ liệu. Khi test, trả Subject A chưa complete, gửi A rồi B, assert API mới có **một call**; complete A, assert B bắt đầu và **call count thành hai**. Output order phải là A rồi B.

### 19.4. mergeMap: hai job độc lập song song

~~~typescript
// Thay flattening operator bằng mergeMap trong một
// effect khác khi hai Save thực sự độc lập.
readonly saveIndependent$ = createEffect(() =>
  this.actions$.pipe(
    ofType(DraftActions.saveRequested),
    mergeMap(({ draftId }) =>
      this.api.saveDraft(draftId).pipe(
        map(() => DraftActions.saveSucceeded({ draftId })),
        catchError(() =>
          of(DraftActions.saveFailed({ draftId })),
        ),
      ),
    ),
  ),
);
~~~

Với hai Subjects API A/B pending, test mong đợi **hai calls**, rồi phát B trước A để chứng minh outcomes có thể **đảo thứ tự hoàn tất**. Nếu thứ tự ghi dữ liệu có ý nghĩa, mergeMap có thể sai dù test “nhận đủ hai Success” vẫn xanh.

### 19.5. Thay operator phải thay cả tests

Mỗi thay đổi từ switchMap → exhaustMap/concatMap/mergeMap làm đổi hợp đồng cancellation/concurrency. Khi code review, đòi hỏi test có tình huống **hai request overlap**, không chỉ một request thành công. Một test đơn lẻ với of(...) thường complete đồng bộ và **không phân biệt được bốn operator**.

## 20. Retry và số lần gọi API: một action không luôn bằng một attempt

Ví dụ search thêm retry cho GET idempotent:

~~~typescript
// Inner pipeline thay thế, không thêm cả hai vào Effect chính.
return defer(() => this.api.search(query)).pipe(
  retry({
    count: 2,
    delay: (_error, attempt) => timer(200 * attempt),
  }),
  map((products) =>
    ProductsApiActions.searchSucceeded({
      query,
      requestId,
      products,
    }),
  ),
  catchError((error) =>
    of(ProductsApiActions.searchFailed({
      query,
      requestId,
      code: toSearchErrorCode(error),
    })),
  ),
  takeUntil(cancelCurrentRequest$),
);
~~~

Trong file sử dụng variant này, cần import **retry, timer** từ RxJS. **takeUntil đặt sau retry** để Cancel dừng cả request và timer chờ attempt tiếp theo, không chỉ một inner subscription đơn lẻ.

### 20.1. Phân biệt method calls và subscriptions khi retry

Với **defer(() => api.search(query))**, mỗi retry subscription gọi lại factory, nên spy method có thể tăng **nhiều lần**. Nếu không có defer và dùng một Observable đã được tạo trước retry, **method API có thể chỉ được gọi một lần** nhưng cold source bên trong vẫn subscribe nhiều lần và tạo nhiều HTTP attempts.

Vì vậy, một test retry nên đo **ít nhất một trong hai**:

- **Số upstream subscriptions/HTTP attempts thực sự** bằng defer counter, expectSubscriptions hoặc HttpTestingController.
- **Outcome cuối cùng** là Success hoặc Failed đúng requestId sau số attempts cho phép.

**Không gắn cứng expectation “1 Search Requested = 1 api.search call”** khi retry là một phần được thiết kế của Effect.

### 20.2. Hủy trong khoảng retry delay

~~~typescript
// Operator-level test độc lập, không cần TestBed:
import {
  EMPTY,
  Subject,
  catchError,
  defer,
  retry,
  takeUntil,
  throwError,
  timer,
} from 'rxjs';
import {
  fakeAsync,
  tick,
} from '@angular/core/testing';

it('Cancel trước retry delay không tạo attempt mới', fakeAsync(() => {
  const canceled$ = new Subject<void>();
  let attempts = 0;

  const source$ = defer(() => {
    attempts++;
    return throwError(() => new Error('temporary'));
  });

  const sub = source$.pipe(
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

  sub.unsubscribe();
  canceled$.complete();
}));
~~~

Đây là **unit test cho operator timing**, không phải integration HTTP. Nó chứng minh việc hủy trong lúc **timer đang chờ**, khi chưa có response HTTP mới. Khi tích hợp Effect thật, thêm test HttpTestingController để kiểm tra số GET attempts.

### 20.3. Chọn retry policy cẩn thận

- Với **GET idempotent**, có thể retry chọn lọc lỗi mạng/429/5xx với backoff và giới hạn.
- Với **POST/PUT/PATCH**, retry không kèm idempotency/version contract có thể tạo thao tác lặp.
- Với HTTP 401, thông thường cần xử lý session/authorization, không tự retry vô hạn.
- Không đưa toàn bộ HttpErrorResponse vào output action chỉ để phân loại metric.
- Error cuối cùng sau hết retry phải phát **một Failed action** đúng requestId, không hoàn tất outer effect.

## 21. Test duplicate subscriptions và Effect runner ownership

Một test có thể vô tình tạo **hai subscriptions** vào cùng một Effect, khiến API gọi hai lần, rồi đổ lỗi cho share/NgRx.

~~~typescript
// SAI khi không có chủ đích test multicast:
const subA = effects.search$.subscribe();
const subB = effects.search$.subscribe();

actionsSubject.next(
  ProductsPageActions.searchRequested({
    query: 'a',
    requestId: 950,
  }),
);

// Với API cold, hai subscriptions vào pipeline có thể
// gọi api.search('a') hai lần.
~~~

**createEffect metadata không tự biến Observable thành multicast cache.** Trong unit test, chỉ subscribe một lần để kiểm tra hành vi. Trong integration test, để NgRx runtime sở hữu subscription qua provideEffects và **không tự subscribe lần thứ hai**.

### 21.1. Khi một Effect phát output rồi nhận lại action

Ví dụ một effect sai xuất ra đúng **Search Requested** mà nó đang lọc, runtime dispatch lại có thể tạo vòng lặp. NgRx phát hiện một số lỗi effect invalid action/runtime, nhưng **không nên dựa vào framework để sửa logic business**.

Test tốt assert **exact action type** của output, không chỉ assert object truthy, để tránh emit nhầm input action hoặc output không hợp lệ.

### 21.2. No-action effects nên dùng dispatch:false

Một effect chỉ ghi telemetry mà trả lại nguyên Search Requested qua tap, nếu thiếu dispatch:false thì runtime có thể dispatch action đầu vào thêm lần nữa. Với một unit test tự subscribe, hãy kiểm tra metadata **dispatch=false** và spy telemetry; không khẳng định chỉ vì có output value là NgRx sẽ dispatch nó.


## 22. Anti-pattern: vì sao test xanh mà Effect sai?

| Dấu hiệu | Nguyên nhân | Test hoặc sửa chữa |
| --- | --- | --- |
| API spy chưa được gọi | Effect chưa được subscribe trong isolated test | Subscribe effects.search$ trước khi next |
| API được gọi hai lần cho một action | provideEffects runtime và subscribe thủ công | Chỉ một owner cho effect pipeline |
| API không nhận action nào sau test trước | Actions Subject bị dùng lại giữa các tests | beforeEach tạo source mới |
| Action không liên quan cũng mở GET | Thiếu ofType | Selection Changed → zero API |
| Success thiếu requestId | Output mapper làm mất identity | Assert exact output action |
| Lỗi đầu làm Effect chết | catchError ngoài switchMap | Failed A → Success B |
| A ghi đè B | mergeMap hoặc thiếu reducer guard | Subject A/B + reducer stale test |
| Cancel A hủy B | takeUntil không lọc requestId | Cancel old ID → B still pending |
| Cancel làm Effect không nhận action mới | takeUntil trên outer Actions | Cancel → new Search |
| Reset state nhưng GET vẫn pending | Effect không quan sát Reset | HTTP cancelled assertion |
| Test với of không thấy khác nhau giữa flattening operators | Nguồn complete đồng bộ | API Subject pending |
| Marble test chỉ assert output | API A có thể vẫn chạy ngầm | expectSubscriptions API A |
| API method count=1 nhưng HTTP retries=2 | Cold source được resubscribe | Đếm HTTP attempts |
| MockStore trả workspace cũ | Thiếu overrideSelector/refreshState | Test context update |
| Effect emit Success nhưng Store không đổi | Unit test chưa chạy reducers/runtime | provideStore + provideEffects |
| dispatch:false bị coi là Observable không emit | tap vẫn phát original action | Side-effect spy + metadata |
| Functional Effect injection error | Gọi effect factory ngoài context | TestBed.runInInjectionContext |
| Failed action chứa HTTP body nhạy cảm | Không map error code | Assert safe payload |
| Hai effects cùng nghe Search Requested | Duplicate provider/effect | Integration assert request count |
| Retry làm nhiều Failed actions | Retry/catchError sai thứ tự | Assert one terminal outcome |
| POST cancel được coi rollback | Nhầm unsubscribe với backend transaction | Server contract/idempotency |
| Tests không unsubscribe | Fake API còn observer | afterEach teardown |
| HTTP verify pass nhưng không chứng minh cancel | ignoreCancelled mà thiếu assertion | Assert TestRequest.cancelled |
| URL matcher fail do encoding | Khớp URL quá cứng | Predicate r.url + r.params |
| Test chỉ nhìn cuối chuỗi | Reset che transition sai tạm thời | Assert sau mỗi step |

### 22.1. Không dùng sleep để đợi dữ liệu đồng bộ

~~~typescript
// KÉM ỔN ĐỊNH: trì hoãn không cần thiết.
setTimeout(() => {
  expect(emitted.length).toBe(1);
  done();
}, 100);
~~~

Với **of()** và **Subject.next()**, emission từ pipeline của ví dụ là đồng bộ. Với timer/debounce/retry, dùng **fakeAsync/tick** hoặc **TestScheduler**. Với Promise/microtask, kiểm soát microtasks rõ thay vì ngủ một khoảng thời gian bất định.

### 22.2. Không phát Subject trước khi Effect subscribe

~~~typescript
// SAI: Subject thuần không replay emission quá khứ.
const response$ = new Subject<readonly Product[]>();

response$.next([{ id: 'P-1', name: 'Lost' }]);

apiSpy.search.and.returnValue(response$.asObservable());

actionsSubject.next(
  ProductsPageActions.searchRequested({
    query: 'a',
    requestId: 1,
  }),
);
~~~

Muốn fake API trả ngay, dùng **of(products)**. Muốn điều khiển response sau khi request bắt đầu, gọi **response$.next(products)** sau khi gửi Search Requested. Muốn lịch thời gian, dùng **cold marble**. Đừng dùng sleep để chữa lỗi test setup.

### 22.3. Đếm đúng nguồn request

Nếu application có hai Effects xử lý cùng Search Requested, unit test isolated của mỗi Effect có thể vẫn pass nhưng integration test mở hai GET. **NgRx Effect không tự bảo đảm chỉ có một handler cho mỗi action type**; test provider registration với đủ Effects và assert số requests thực.

## 23. Ma trận regression tests cho Effect tìm kiếm

| Case | Action input | API giả | Output | Subscription |
| --- | --- | --- | --- | --- |
| Success | Search A/id1 | of(products) | Success A/id1 | Một source |
| Empty | Search A/id1 | of([]) | Success [] | Complete |
| HTTP 503 | Search A/id1 | throwError(503) | Failed SERVER | Catch inner |
| Network status0 | Search A/id1 | throwError(0) | Failed NETWORK | Outer sống |
| Unrelated | Selection Changed | Không mở API | None | Zero calls |
| Replace | A rồi B | Subject A/B | Chỉ B | A unsub |
| Same-query refresh | A/id1 → A/id2 | Hai Subjects | Chỉ id2 | id1 unsub |
| Cancel current | A rồi Cancel A | Subject A | None | A unsub |
| Cancel old | A → B → Cancel A | Subject B | B success | B còn subscribed |
| Reset | Search rồi Reset | Subject | None | Unsub |
| Error→retry | A error → B | throwError + of | Failed A, Success B | Outer sống |
| API factory throw | A | spy throw sync | Failed UNKNOWN | Inner catch |
| Teardown | Test unsub effect$ | Infinite fake API | None | API cleanup |
| Reducer stale | B loading, Success A | Không cần API | State B không đổi | Pure reducer |
| Store integration | Dispatch Search | HttpClient testing | State success | Một GET thực |
| Workspace context | Search + selector MockStore | Scoped API spy | Success | Đúng workspace |
| Submit double click | Save A/B | Pending A | Theo exhaustMap policy | B không gọi API |

**Mỗi case là một kịch bản độc lập**, không cộng dồn counters/actions từ case khác. Ghi rõ timeline, output expected, API call count, và (khi có hủy) status subscription. Đừng nhét tất cả cases vào một test dài rồi chỉ xem kết quả cuối.


## 24. State machine: kiểm tra chuỗi action thực tế

Một chuỗi thao tác có thể là:

~~~text
1. Search Requested("angular", id=10)
2. Search Requested("rxjs", id=11)
3. Search Canceled(id=10)
4. API id=11 success([])
5. Search Requested("rxjs", id=12)
6. API id=12 error(503)
7. Page Reset
8. Search Requested("ngrx", id=13)
9. API id=13 success([{id:"P-1"}])
~~~

**Bất biến cần kiểm sau từng bước:**

1. Sau bước 1: reducer loading id10, API id10 pending.
2. Sau bước 2: API id10 unsubscribe; reducer loading id11.
3. Sau bước 3: Cancel cũ không làm id11 bị hủy.
4. Sau bước 4: Success id11 với data rỗng; không phát Failed.
5. Sau bước 5: cùng query vẫn có requestId mới.
6. Sau bước 6: Failed id12 SERVER; outer Effect còn hoạt động.
7. Sau bước 7: state idle, không còn pending request.
8. Sau bước 8: GET cho id13 được tạo.
9. Sau bước 9: Success id13 và một sản phẩm.

### 24.1. Helper để assert state invariant

~~~typescript
function assertSearchInvariants(
  state: ProductsState,
): void {
  if (state.status === 'loading') {
    expect(state.activeRequestId).not.toBeNull();
    expect(state.products).toEqual([]);
    expect(state.errorCode).toBeNull();
  } else {
    expect(state.activeRequestId).toBeNull();
  }

  if (state.status === 'error') {
    expect(state.errorCode).not.toBeNull();
  } else {
    expect(state.errorCode).toBeNull();
  }

  if (state.status !== 'success') {
    expect(state.products).toEqual([]);
  }
}
~~~

**Gọi helper sau mỗi dispatch/flush** trong integration test, không chỉ sau bước 9: một trạng thái sai ở bước 3 có thể bị bước 7 Reset vô tình che mất. Các giả định trên thuộc một **search panel hiện hành**, không tự mở rộng thành cache mọi workspace.

### 24.2. Khi nào dùng test ngẫu nhiên có seed?

Nếu effect/reducer có nhiều action variants, có thể sinh sequences với seed cố định gồm Search, Cancel, Reset, Success, Failed rồi assert invariant sau mỗi transition. Khi lỗi, ghi seed, event index, requestId giả lập và action type để tái hiện; không log response chứa dữ liệu khách hàng.

State-machine test giúp phát hiện tổ hợp sự kiện. **Marble test vẫn cần** khi muốn chứng minh thời điểm unsubscribe một HTTP nguồn; hai loại test không thay thế nhau.

## 25. Ownership: fake source và Effect chạy trong test

~~~text
Isolated unit test
    |
    +-- Actions Subject              (test sở hữu)
    |
    +-- effects.search$ subscription (test sở hữu)
            |
            +-- API Observable fake
                  |
                  +-- teardown on cancel/replace
                  +-- teardown on complete/error

NgRx integration
    |
    +-- provideStore
    +-- provideEffects / EffectsRunner (runtime sở hữu)
            |
            +-- emitted outcome -> Store dispatch
            +-- HttpClient testing backend
~~~

**Trong unit tests**: afterEach unsubscribe outputSubscription và complete Actions Subject. **Trong integration tests**: Angular TestBed teardown injector/providers, nhưng test phải assert cancellation cụ thể khi cần. **Trong production**: root Effects có thể sống suốt application lifetime; chuyển route không mặc định destroy root Effect.

### 25.1. MockActions không tự chạy reducer

Nếu gửi một Search Succeeded vào Actions Subject của isolated Effect, Effect search chỉ lọc Search Requested nên thường bỏ qua Success. Điều đó **không chứng minh reducer đã nhận outcome**. Muốn kiểm tra reducer, gọi pure reducer hoặc dispatch vào Store integration.

### 25.2. Những dependency khác Actions/API

Một Effect có thể đọc Router, Store selectors, timer, WebSocket, SDK, browser storage hoặc inject một service lưu state. Khi đó giả lập Actions và một API chưa đủ; phải thay đúng dependency/token cần kiểm soát và test teardown của nguồn sống dài. Đừng mock cả Effect class, vì lúc đó bạn không còn kiểm thử logic RxJS bên trong nó.

### 25.3. Bàn giao test theo ranh giới trách nhiệm

~~~text
Effect unit:
  - action in -> output action
  - API spy params/attempts
  - cancellation/teardown/concurrency

Reducer unit:
  - action -> next state
  - stale requestId guard
  - immutability/selection/status

Selector unit:
  - state -> view model
  - empty/error/loading distinct

Integration:
  - dispatch -> registered Effects -> HttpClient
  - HTTP -> outcome dispatch -> reducer
  - DI provider scope, teardown

Backend contract:
  - authorization + idempotency
  - actual transaction rollback/status
  - response JSON schema and error codes
~~~

**Bất cứ khi nào một test fail**, đọc boundary nó thực sự đo trước khi sửa code. Một test bị timeout vì không subscribe effect không phải bằng chứng API chậm; một test effect Success đúng không tự chứng minh UI cập nhật.


## 26. Bài tập thực hành và tự đối chiếu

Mỗi bài dưới đây là **một tình huống độc lập**. Tự xác định **input actions → API source → effect output → subscription lifecycle** trước khi đọc phần tự đối chiếu. Không cộng dồn số request hoặc timeline từ những bài khác.

### Bài tập A — ofType không phản ứng với action lạ

Input Action stream chỉ có Selection Changed(P-1), API spy chưa được cấu hình trả Observable.

**Yêu cầu:** Effect search có được gọi API không? Viết assertion tối thiểu.

**Tự đối chiếu:** Không, vì ofType chỉ nghe Search Requested. Assert **apiSpy.search.not.toHaveBeenCalled()** và **emitted=[]**. Nếu effect không lọc action, test có thể phát hiện ngay.

### Bài tập B — Success thông thường

Input Search Requested(query="signals", requestId=11). API trả of([{id:"P-1",name:"Signals"}]).

**Yêu cầu:** API args và output action?

**Tự đối chiếu:** API search nhận **"signals" một lần**; effect phát duy nhất Search Succeeded(query="signals",requestId=11,products=[P-1]). Không assert một state success vì isolated Effect không chạy reducer.

### Bài tập C — Empty response

API trả of([]) cho requestId=12.

**Yêu cầu:** Là Success hay Failed?

**Tự đối chiếu:** **Search Succeeded** với products=[], vì HTTP thành công nhưng không có data. Empty không tương đương error.

### Bài tập D — HTTP 503

API fake phát throwError(new HttpErrorResponse({status:503})).

**Yêu cầu:** Output và dữ liệu không nên đưa vào action?

**Tự đối chiếu:** **Search Failed** với code="SERVER", query/requestId gốc; không chứa raw HttpErrorResponse, stack, token, backend response body. API mapper giúp output ổn định.

### Bài tập E — Error thứ nhất rồi Search thứ hai

Actions: Search A, API A throwError; sau đó Search B, API B of([P-2]).

**Yêu cầu:** API được gọi mấy lần và Effect có được complete sau lỗi A không?

**Tự đối chiếu:** **Hai API calls**, output **Failed A** rồi **Succeeded B**. Outer effect phải còn sống. catchError thuộc inner; catch ở outer và trả EMPTY có thể ngăn B.

### Bài tập F — Hai API chồng lấn

Search A(id21) mở Subject A pending; Search B(id22) mở Subject B pending. Sau đó Subject A emit, Subject B emit.

**Yêu cầu:** Subject nào còn observer khi A emit? Output?

**Tự đối chiếu:** Với switchMap, A đã bị unsubscribe khi B bắt đầu; A.observed=false, B.observed=true. A emit không tạo action; B emit **Succeeded B/id22**.

### Bài tập G — Retry cùng query

Search("rxjs", id30) rồi Search("rxjs", id31), trong khi id30 pending.

**Yêu cầu:** Tại sao so query không đủ?

**Tự đối chiếu:** Query giống nhau nhưng là hai lượt khác nhau. Effect switchMap cắt subscription id30 và mở id31; reducer guard requestId để bỏ stale outcome. Nếu dùng distinctUntilChanged trên command search, lượt id31 có thể bị nuốt.

### Bài tập H — Cancel đang chạy

Search id40 rồi Search Canceled(id40) trước response.

**Yêu cầu:** Có phát Failed vì unsubscribe không? Có cần action khác chuyển UI sang canceled?

**Tự đối chiếu:** **Không phát Failed**. Cancel là intent riêng và reducer xử lý Search Canceled để đổi state. Assert API source bị unsubscribe, output Effect rỗng.

### Bài tập I — Cancel cũ lúc B đang chạy

Search A(id50), Search B(id51), Cancel id50; API B success.

**Yêu cầu:** Cancel id50 có dừng B không?

**Tự đối chiếu:** **Không**. Notifier trong takeUntil có filter requestId hoặc Page Reset; B còn subscribed và Success B được phát. Nếu filter theo action type mà bỏ ID, test phải fail.

### Bài tập J — Reset

Search A pending rồi Page Reset.

**Yêu cầu:** Có những thay đổi nào ngoài việc Effect unsubscribe A?

**Tự đối chiếu:** Effect bỏ pending API A, không phát outcome; reducer phải reset state/load/selection theo policy. Chỉ test Effect không đủ để khẳng định state đã về idle; dùng reducer/integration test.

### Bài tập K — API spy throw đồng bộ

ProductsApi.search được stub bằng throwError? Không, **hàm tự throw Error** trước khi trả Observable.

**Yêu cầu:** Có thể bắt thành Failed không?

**Tự đối chiếu:** Có nếu việc gọi API nằm trong **defer** và catchError ở inner. Unit test dùng **apiSpy.search.and.throwError(...)**, assert Failed UNKNOWN, rồi test Effect vẫn nhận Search mới.

### Bài tập L — Test chỉ đếm API calls

Một test assert apiSpy.search calledOnceWith("signals") và pass, nhưng Effect không phát Search Succeeded.

**Yêu cầu:** Bổ sung test gì?

**Tự đối chiếu:** Subscribe Effect output, assert action **Search Succeeded** đầy đủ query/requestId/products. Method call count không chứng minh output action mapping đúng.

### Bài tập M — Two subscriptions into effect$

Test tự gọi effects.search$.subscribe() hai lần, rồi gửi một Search Requested.

**Yêu cầu:** Vì sao API spy có thể báo hai calls?

**Tự đối chiếu:** Mỗi subscription vào effect pipeline có thể xử lý cùng input và subscribe API riêng. Chọn **một** test-owned subscription, hoặc để NgRx runtime sở hữu trong integration test. Không mặc định createEffect multicast.

### Bài tập N — Marble race

Actions hot: A tại frame 0, B tại frame 4. Cold API A phát ở +6; API B phát ở +2.

**Yêu cầu:** Output frame và số subscription windows?

**Tự đối chiếu:** Chỉ B success ở **frame 6**. API A subscribe [0,4), API B subscribe [4,7) nếu cold B complete ở +3. Dùng **expectObservable** cho Success B và **expectSubscriptions** cho hai khoảng nguồn.

### Bài tập O — HTTP integration

Unit test Effect pass; trong app thật Effect chưa được đăng ký nên GET không chạy khi dispatch Search.

**Yêu cầu:** Test nào bắt lỗi?

**Tự đối chiếu:** Integration TestBed có provideStore, provideEffects, provideHttpClient, provideHttpClientTesting. Dispatch Search qua Store, expectOne GET, flush rồi assert reducer state. Unit test provideMockActions không chứng minh runtime registration.

### Bài tập P — MockStore selector

Effect phải đọc workspaceId, input Search Requested chỉ có query/requestId.

**Yêu cầu:** Giả lập workspaceId ở đâu?

**Tự đối chiếu:** Dùng **provideMockStore** override selector **selectWorkspaceId** trả W-42; API spy nhận W-42 + query. Với sự kiện đổi workspace, overrideSelector/refreshState và test context mới. Server vẫn xác thực authorization.

### Bài tập Q — dispatch:false telemetry

Effect dùng tap để ghi audit, cấu hình dispatch:false, unit test subscribe effect raw.

**Yêu cầu:** Có phải Observable tuyệt đối không phát next?

**Tự đối chiếu:** **Không.** tap vẫn truyền original action xuống Observable; **NgRx runtime bỏ dispatch** do metadata. Test spy audit và metadata dispatch=false, không assert raw stream rỗng.

### Bài tập R — Double click Save với exhaustMap

A Save pending, B Save đến ngay sau, A complete, C Save đến.

**Yêu cầu:** API call count và output?

**Tự đối chiếu:** **Hai calls**: A và C; B bị bỏ vì A pending lúc B đến. Outputs Success A và Success C nếu cả hai API thành công. Nếu B không được phép bị bỏ, policy exhaustMap không phù hợp.

### Bài tập S — Queue Save với concatMap

A Save pending, B Save đến; A hoàn tất, B bắt đầu.

**Yêu cầu:** Khi A còn pending đã có mấy API calls?

**Tự đối chiếu:** **Một**. concatMap xếp B vào queue, chỉ gọi API B sau khi A complete; test thứ tự call và outcome. Khác exhaustMap, B không bị bỏ.

### Bài tập T — Hai Saves độc lập bằng mergeMap

A và B là hai draft khác nhau, cả hai API pending, B trả kết quả trước A.

**Yêu cầu:** Output order có bắt buộc A trước B không?

**Tự đối chiếu:** **Không.** mergeMap chạy song song và outcomes theo thời điểm hoàn tất; B có thể Success trước A. Nếu cần thứ tự domain, chọn concatMap hoặc per-key ordering.

### Bài tập U — Retry source

Một Search Requested tạo logical GET. Attempt đầu lỗi, retry một lần và success; API được bọc trong defer.

**Yêu cầu:** Có bao nhiêu logical requests, method calls và terminal outcomes?

**Tự đối chiếu:** **Một logical request**, **hai lần gọi method API** nếu retry subscribe lại vào defer và factory được thực thi mỗi lần, **một terminal Success**. Nếu method được gọi một lần để tạo cold Observable rồi Observable được retry, method-call count có thể là một nhưng HTTP subscriptions vẫn là hai. Phải đo đúng đại lượng.

### Bài tập V — Cancel giữa retry delay

GET lỗi, chuẩn bị retry sau 1 giây, nhưng user Cancel sau 500 ms.

**Yêu cầu:** Tác vụ nào phải được dọn?

**Tự đối chiếu:** **HTTP subscription đã lỗi và timer retry đang chờ**. takeUntil bao toàn pipeline retry để hủy delay; test bằng fakeAsync/tick hoặc TestScheduler. Không tạo attempt mới sau Cancel.

### Bài tập W — Nguồn Actions nóng

Một test tạo hot Actions phát Search ở frame 1, nhưng subscription vào Effect bắt đầu frame 5.

**Yêu cầu:** Search ở frame 1 có được Effect nhận không?

**Tự đối chiếu:** **Không** với hot stream không replay, vì Effect chưa subscribe. Khi test marble, mô tả subscription frame và timeline chính xác; đừng tưởng mọi action quá khứ sẽ tự được replay.

### Bài tập X — Trạng thái trung gian sai

Một reducer tạm chuyển status=loading nhưng activeRequestId=null; action sau Reset lại cho idle hợp lệ.

**Yêu cầu:** Vì sao test chỉ assert state cuối vẫn xanh?

**Tự đối chiếu:** Reset che lỗi tạm thời. Assert **sau mỗi transition**, dùng state invariant helper; khi cần temporal behavior, thêm marble/integration tests.


## 27. Checklist kiểm thử Effect với nguồn Action và API giả

### A. Hợp đồng và ownership

1. **Effect under test** đã có hợp đồng rõ input actions, API params, output actions chưa?
2. Đã phân biệt **Effect phát action** với **Reducer áp dụng action vào state** chưa?
3. Trong unit test, có dùng **provideMockActions** hoặc Actions Observable giả có owner rõ không?
4. API dependency đã được fake bằng đúng **Angular provider token** chưa?
5. Có tránh gọi HTTP thật trong isolated unit test không?
6. Có hiểu rằng isolated Effect chỉ chạy khi **effect Observable được subscribe** không?
7. Có tránh subscribe effect hai lần hoặc vừa dùng provideEffects vừa subscribe thủ công không?
8. Có afterEach unsubscribe test-owned subscription và complete Subject không?
9. Có test **action không liên quan** không gọi API không?
10. Có test **action đúng type nhưng payload khác nhau** gọi API đúng args không?
11. Có phân biệt requestId, query và resource scope trong payload/outcome không?
12. Có tránh dùng thời gian/random không kiểm soát để cấp ID trong test không?

### B. Thành công và lỗi

13. Có assert **exact Success action** gồm query, requestId, data không?
14. Response rỗng có được test là **Success([])**, không phải Failed không?
15. Có assert **một HTTP response hợp lệ** không phát cả Success lẫn Failed không?
16. HTTP 503 có được map thành safe error code SERVER không?
17. HTTP status 0 có được map thành NETWORK theo policy không?
18. Error action có tránh raw HttpErrorResponse, headers, stack, token, PII không?
19. Có test API **throw đồng bộ** khi dùng defer trong Effect không?
20. Có test **Error → Search mới → Success** để chứng minh inner catchError không giết outer không?
21. Có tránh trả EMPTY ở catchError ngoài cùng rồi làm Effect ngừng nhận actions không?
22. Có biết retry policy và mock API có thể thay đổi số attempts không?
23. Có phân biệt **logical request**, **API method call** và **API Observable subscription** không?
24. Nếu API có JSON validator, có test malformed payload chuyển Failed thay vì Success không?

### C. Concurrency, cancel và teardown

25. Với search latest-wins, có test A pending → B đến → A unsub không?
26. Có assert **output A không xuất hiện** khi B đã thay thế không?
27. Có test **cùng query nhưng requestId mới** không?
28. Cancel đúng requestId có unsubscribe current API không?
29. Cancel cũ có **không hủy request mới** không?
30. Cancel có **không tạo một HTTP Failed giả** không?
31. Sau Cancel, Effect có nhận Search mới không?
32. Page Reset có hủy GET pending không?
33. Có test teardown bằng **Observable cleanup spy** không?
34. Có kiểm tra **API source subscriptions** bằng expectSubscriptions, không chỉ output không?
35. Có tránh dùng finalize để khẳng định Success không?
36. Có hiểu unsubscribe HTTP client không phải transaction rollback server không?
37. Với submit double-click, có test exhaustMap semantics không?
38. Với công việc cần thứ tự, có test concatMap queue không?
39. Với công việc độc lập, có test mergeMap completion order không?
40. Với per-entity concurrency, có tránh dùng một global switchMap cho mọi entity không?
41. Nếu dùng retry delay, có cancel toàn **retry + timer** trước attempt mới không?
42. Với polling/WebSocket, có source teardown và owner lifecycle test không?

### D. TestScheduler, MockStore và Angular integration

43. Có dùng **hot actions/cold API** để tạo race xác định không?
44. Có dùng **expectObservable** để assert thời điểm outcome không?
45. Có dùng **expectSubscriptions** để assert thời điểm unsubscribe API không?
46. Có mô tả action và request ở **frame chính xác**, không chỉ “cùng tick” không?
47. Có tránh dùng setTimeout/sleep thực khi marble/fakeAsync xử lý được không?
48. Nếu Effect đọc selector, có dùng **provideMockStore** với selector output đúng không?
49. Khi đổi selector value, có gọi **overrideSelector/refreshState** và test context mới không?
50. Functional effect có được gọi trong **injection context** của TestBed không?
51. dispatch:false effect có test spy side effect và **metadata dispatch false** không?
52. Có phân biệt **unit effect setup** với **provideEffects runtime integration** không?
53. Integration có đăng ký **provideStore + provideEffects + HttpTestingController** không?
54. Integration có kiểm tra request **HTTP GET thực** và reducer state sau flush không?
55. Khi search mới đến, integration có assert **TestRequest.cancelled** của GET cũ không?
56. Có test Page Reset/cancel qua Store thật, không chỉ Subject unit test không?
57. Test suite có tránh duplicate Effect registrations cùng action type không?
58. Có kiểm tra provider scope và session/tenant isolation nếu Effect dùng cache context không?

### E. Bảo trì và đánh giá chất lượng

59. Có giữ mỗi scenario độc lập, tạo spy/Subject mới trong beforeEach không?
60. Test có assert ít nhất một **negative path** (ignored action, stale, cancel hoặc error) không?
61. Có test reducer **stale outcome guard** tách khỏi Effect latest-wins không?
62. Có state invariant helper và gọi sau **từng transition** không?
63. Khi test fail, có thể tái hiện bằng action sequence, requestId và marble frames không?
64. Có tách tests nhanh khỏi những integration test dùng HTTP/Angular DI nặng không?
65. Có tránh log raw API response hoặc dữ liệu khách hàng trong test output không?
66. Có kiểm tra contracts theo **phiên bản Angular/NgRx/RxJS** được dự án dùng không?
67. Có tài liệu hóa rõ **cancellation vs error vs superseded** cho telemetry không?
68. Có một owner chịu trách nhiệm cập nhật effect tests khi action names/payload/API thay đổi không?

## 28. Tóm tắt quy trình kiểm thử tối thiểu

Khi một Effect mới được thêm vào feature, có thể áp dụng quy trình sau:

~~~text
Bước 1 — Viết contract:
  Search Requested(query,id)
    -> API search(query)
    -> Search Succeeded/Failed(query,id)

Bước 2 — Isolated test:
  provideMockActions(Action Subject)
  ProductsApi spy trả of/throwError/Subject

Bước 3 — Assert:
  đúng action type
  đúng API args/call count
  đúng output action/identity

Bước 4 — Race:
  A pending -> B requested
  A unsub
  B success

Bước 5 — Cancel:
  Cancel current -> API unsub
  Cancel old -> B không bị hủy
  Cancel -> Search lại thành công

Bước 6 — Error:
  HTTP lỗi -> safe Failed
  action sau lỗi vẫn được xử lý

Bước 7 — Integration:
  provideStore + provideEffects
  HttpTestingController
  action dispatch -> response -> reducer state
~~~

### 28.1. Bốn test đầu tiên nên ưu tiên

Nếu thời gian của một feature nhỏ có hạn, tối thiểu hãy có:

1. **Search success:** đúng API args, đúng Success action.
2. **API error rồi retry:** đúng Failed action và Effect không chết.
3. **A → B overlap:** A unsubscribe, chỉ B output.
4. **Integration dispatch → HTTP → state:** đăng ký Effects/Store đúng, reducer nhận output.

Sau đó bổ sung Cancel/Reset, requestId guard, selectors, functional/MockStore hoặc submit concurrency nếu tính năng đòi hỏi.

## 29. Kết luận: test đúng luồng, đúng thời điểm và đúng ranh giới

Một NgRx Effect tốt không chỉ trả dữ liệu; nó phải tuân thủ hợp đồng về **action source**, **side effect subscription**, **output action** và **lifetime**:

~~~text
Test-generated Actions
    |
    +-- Search A ---------> API A pending
    |                          |
    +-- Search B ---------> API A unsub
    |                     -> API B pending
    |                          |
    |                     -> API B success
    |                          |
    |                     -> Search Succeeded B
    |
    +-- Cancel B ---------> nếu B đã complete: no-op
    |
    +-- Search C ---------> API C error
                               |
                          Search Failed C
                               |
                          outer Effect vẫn sống
~~~

Ba điều cần nhớ:

1. **Test Effect như một hàm của streams.** Dùng provideMockActions cho input, API Observable giả để điều khiển next/error/unsubscribe và assert exact output actions. Đừng chỉ spy số lần gọi method.
2. **Test race bằng thời gian và ownership.** switchMap/latest-wins, Cancel theo requestId và catchError inner cần Subject hoặc TestScheduler. Đếm API subscriptions/teardowns chứ không chỉ nhìn output cuối.
3. **Không lẫn Effect với Store/UI.** Isolated Effect test chứng minh output; reducer test chứng minh state transition; integration test chứng minh NgRx registration, HTTP và dispatch thực. Signals và selectors là phần đọc state ở tầng Angular, không tự thay thế Effect cancellation.

**Một outcome chỉ đúng khi nó đúng request, được phát đúng thời điểm và không đến từ tác vụ đã mất quyền ghi.** Đây là tiêu chuẩn mà các test của bài hướng tới.

### Tài liệu chính thức nên đối chiếu theo phiên bản dự án

- [NgRx Effects Guide](https://ngrx.io/guide/effects)
- [NgRx Effects Testing](https://ngrx.io/guide/effects/testing)
- [NgRx Effects API](https://ngrx.io/api/effects)
- [NgRx provideMockActions](https://ngrx.io/api/effects/testing/provideMockActions)
- [NgRx MockStore](https://ngrx.io/guide/store/testing)
- [NgRx Operators concatLatestFrom](https://ngrx.io/api/operators/concatLatestFrom)
- [Angular HTTP Testing](https://angular.dev/guide/http/testing)
- [RxJS TestScheduler](https://rxjs.dev/api/testing/TestScheduler)

**Phạm vi của bước viết:** Các đoạn mã, action fixtures và expected outputs được cung cấp để người học hiểu và tự tích hợp test. Bước này **chưa chạy build, unit tests, integration tests hoặc vòng Content QA chuyên môn**; việc kiểm tra API theo phiên bản thực tế và review chất lượng học thuật được thực hiện ở các bước sau.





















