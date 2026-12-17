# Kiểm thử số lần gọi, hủy yêu cầu và thứ tự phản hồi

Người dùng nhập `angular` vào ô tìm kiếm, hệ thống gửi HTTP A. Khi HTTP A còn chờ, người dùng đổi thành `rxjs`, hệ thống gửi HTTP B. Backend có thể trả **B trước A**. Nếu component vô tình giữ cả hai subscription và chấp nhận mọi response, giao diện có thể hiển thị kết quả `angular` dưới ô tìm kiếm đang là `rxjs`. Nếu thêm nhiều `AsyncPipe` hoặc tạo nhiều Observable cold cho cùng dữ liệu, ứng dụng lại có thể gửi **nhiều HTTP request hơn dự kiến**.

Để kiểm tra đúng một pipeline Angular Reactive Programming, chỉ test rằng “sau cùng có sản phẩm B” là chưa đủ. Cần chứng minh **số lần gọi**, **lúc nào request bị hủy**, và **kết quả nào có quyền cập nhật state khi các response đến đảo thứ tự**.

Bài thuộc chương **HTTP phản ứng** của module **ANGULAR_REACTIVE_PROGRAMMING**, trong phạm vi tổ chức trạng thái và sự kiện Angular với Signals, RxJS và NgRx; phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển trạng thái. Trọng tâm là bộ công cụ kiểm thử HTTP của Angular và các hợp đồng RxJS tạo ra hành vi mạng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **gọi phương thức API**, **subscribe Observable**, **HTTP request thực sự được tạo** và **response thành công**.
2. Cấu hình `provideHttpClient()` và `provideHttpClientTesting()` đúng thứ tự; dùng `HttpTestingController` mà không gọi backend thật.
3. Dùng `expectOne`, `expectNone`, `match` và `verify` để xác minh **số request** cùng URL, method, query parameters và body.
4. Chủ động điều khiển thời gian bằng `fakeAsync`/`tick` để kiểm tra debounce, timer và retry.
5. Chứng minh `switchMap` hủy request cũ trước khi response về, bằng `TestRequest.cancelled`.
6. Phân biệt response đến **ngoài thứ tự** khi dùng `mergeMap` với chính sách latest-only của `switchMap`, cũng như hành vi `concatMap` và `exhaustMap`.
7. Kiểm tra `shareReplay` chia sẻ request cho nhiều consumer, đồng thời không nhầm replay cache sau complete với việc refCount về 0.
8. Kiểm tra đường lỗi, recovery, hủy lúc view destroy và trạng thái không bị dữ liệu cũ ghi đè.
9. Nhận diện giới hạn của kiểm thử HTTP client: hủy subscription **không chứng minh backend đã rollback**.
10. Áp dụng cùng tư duy khi input đến từ Signals/`toObservable` hoặc action NgRx.

## 2. Ba đại lượng cần đếm riêng

Một lệnh gọi hàm không tương đương một request đang chạy. Angular `HttpClient` thông thường trả về **cold Observable**: request được khởi động khi Observable được subscribe.

| Đại lượng | Cách quan sát trong test | Không được suy ra |
| --- | --- | --- |
| **Lần gọi phương thức** `api.search(term)` | Spy vào `api.search` nếu cần. | Không bảo đảm đã có subscription và HTTP. |
| **Subscription tới Observable cold** | Spy teardown/producer, hoặc kiểm tra request phát sinh. | Không nhất thiết thành nhiều HTTP nếu có chia sẻ upstream. |
| **HTTP request trong testing backend** | `HttpTestingController.expectOne` hoặc `match`. | Không chứng minh backend production đã nhận request. |
| **HTTP response được phát** | Chủ động `flush(...)` hoặc `error(...)`. | Một request không được flush có thể đang pending hoặc đã bị hủy. |
| **Consumer nhận dữ liệu** | Subscribe vào view state, assert emission/DOM. | Có thể có response không hợp lệ nếu xử lý race sai. |

Ví dụ:

```ts
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

function findProducts(
  http: HttpClient,
  term: string,
): Observable<readonly Product[]> {
  return http.get<readonly Product[]>('/api/products', {
    params: { q: term },
  });
}

const data$ = findProducts(http, 'angular');
// Đã gọi hàm tạo Observable; chưa nhất thiết có HTTP.

const subA = data$.subscribe();
const subB = data$.subscribe();
// Với cold HttpClient, thông thường khởi động 2 request.

subA.unsubscribe();
subB.unsubscribe();
```

`Product` là kiểu dữ liệu feature định nghĩa. Khi dùng `shareReplay` hoặc một query cache đúng, hai consumer có thể dùng **một HTTP upstream**; muốn xác minh phải assert số request **ở testing backend**, không chỉ số lần component đọc một property.

### 2.1. “Không có request đang chờ” khác “chưa từng gửi request”

`httpMock.expectNone('/api/products')` tìm request **còn nằm trong tập chưa được match** tại thời điểm gọi. Nó hữu ích để phát hiện request không mong muốn, nhưng không phải bộ đếm lịch sử vĩnh viễn. Nếu một test đã dùng `expectOne` hoặc `match` lấy request ra khỏi testing controller, một lệnh `expectNone` sau đó không có nghĩa là URL ấy chưa từng được request.

Để kiểm tra tổng số request tạo trong một kịch bản, có thể:

- Dùng `match` đúng một lần sau khi phát sinh các request và assert `length`.
- Dùng `expectOne` cho từng giai đoạn và giữ các `TestRequest` đã lấy để kiểm tra trạng thái của chúng.
- Spy vào tầng API/transport khi muốn đo **toàn bộ số lần gọi trong một chuỗi thời gian**; tách số lần gọi phương thức khỏi request thực sự.
- Kiểm tra `verify()` cuối test để không còn request chưa được xử lý ngoài ý muốn.

## 3. Công cụ kiểm thử HTTP của Angular

### 3.1. Providers và thứ tự cấu hình

```ts
import { TestBed } from '@angular/core/testing';
import { HttpClient } from '@angular/common/http';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

beforeEach(() => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });
});

const http = TestBed.inject(HttpClient);
const httpMock = TestBed.inject(HttpTestingController);
```

**Thứ tự quan trọng:** `provideHttpClient()` trước `provideHttpClientTesting()` để testing provider ghi đè backend đúng cách. Không cần tạo server thật. Trong ứng dụng có thêm interceptor, auth provider hay retry policy, phải cung cấp đúng cấu hình cần kiểm thử.

Dùng provider của hệ thống đang được test, không bỏ qua các interceptor quan trọng rồi tuyên bố đã kiểm tra đầy đủ request cuối cùng được gửi ra transport.

### 3.2. `expectOne`: chính xác một request chưa được match

```ts
http.get<{ total: number }>('/api/count').subscribe();

const request = httpMock.expectOne('/api/count');

expect(request.request.method).toBe('GET');
request.flush({ total: 3 });

httpMock.verify();
```

`expectOne` thất bại nếu không tìm được **chính xác một** request phù hợp, kể cả khi có hai request cùng URL. Nó trả `TestRequest` để test có thể inspect, flush hoặc phát lỗi.

### 3.3. Kiểm tra query parameters bằng predicate

```ts
http.get('/api/products', {
  params: { q: 'angular', page: 2 },
}).subscribe();

const request = httpMock.expectOne(req =>
  req.method === 'GET' &&
  req.url === '/api/products' &&
  req.params.get('q') === 'angular' &&
  req.params.get('page') === '2',
);

request.flush([]);
httpMock.verify();
```

`req.url` là URL cơ sở; `req.urlWithParams` chứa chuỗi query đã serialize. So khớp `req.params.get(...)` thường rõ hơn và không phụ thuộc thứ tự tham số trong URL. Nếu yêu cầu thật sự phụ thuộc encoding, ký tự đặc biệt hoặc interceptor biến đổi URL, có thể assert thêm `urlWithParams`.

### 3.4. `match`: lấy toàn bộ request phù hợp

```ts
http.get('/api/items/A').subscribe();
http.get('/api/items/B').subscribe();

const requests = httpMock.match(req =>
  req.method === 'GET' && req.url.startsWith('/api/items/'),
);

expect(requests.length).toBe(2);
expect(requests.map(x => x.request.url)).toEqual([
  '/api/items/A',
  '/api/items/B',
]);

requests[1].flush({ id: 'B' });
requests[0].flush({ id: 'A' });
httpMock.verify();
```

`match` trả một mảng `TestRequest` phù hợp; không tự flush chúng. Khi gọi `match`, các request được lấy ra khỏi tập request còn mở của controller. **Phải flush hoặc kiểm tra/hủy chúng phù hợp**, không chỉ dựa vào `verify()` sau khi đã lấy chúng ra.

### 3.5. `expectNone` và `verify`

```ts
httpMock.expectNone(req =>
  req.url === '/api/products' &&
  req.params.get('q') === 'unexpected',
);

httpMock.verify();
```

- `expectNone`: không có request **chưa được match** nào phù hợp tại thời điểm gọi.
- `verify()`: kiểm tra không còn request chưa được xử lý theo chính sách của controller.
- `verify({ ignoreCancelled: true })` có thể hữu ích trong một số kịch bản cố tình không match request đã hủy, nhưng **không thay thế** việc assert `TestRequest.cancelled` tại điểm cần chứng minh hủy; lạm dụng có thể che lỗi vòng đời.

Nên gọi `verify()` trong `afterEach`, sau khi fixture được hủy. Như vậy một request bất ngờ không được match sẽ làm test thất bại.

### 3.6. `flush`, `error` và `cancelled`

| Thao tác | Ý nghĩa |
| --- | --- |
| `req.flush(body)` | Giả lập HTTP response thành công mặc định và đẩy body tới subscriber. |
| `req.flush(body, { status, statusText })` | Giả lập response với HTTP status cụ thể, ví dụ 503. |
| `req.error(new ProgressEvent('error'))` | Giả lập network-level failure của transport. |
| `req.cancelled` | Cho biết request đã bị hủy phía client (do unsubscribe/cancellation). |

Ví dụ lỗi server:

```ts
http.get('/api/fail').subscribe({
  next: () => fail('Không được coi 503 là thành công'),
  error: error => expect(error.status).toBe(503),
});

httpMock.expectOne('/api/fail').flush(
  { code: 'TEMP_UNAVAILABLE' },
  { status: 503, statusText: 'Service Unavailable' },
);

httpMock.verify();
```

Khi request đã bị hủy, không nên tiếp tục `flush(...)` lên `TestRequest` ấy để giả lập “response A về muộn”; testing backend có thể từ chối flush request đã cancel. Nếu muốn mô phỏng response **ngoài thứ tự**, hãy dùng một pipeline **giữ hai request cùng hoạt động** (chẳng hạn `mergeMap`), rồi chủ động flush B trước A.

## 4. Cấu trúc ca thử: arrange, act, assert theo thời điểm

Một bài kiểm thử đáng tin cậy cần có bốn điểm kiểm soát:

1. **Arrange:** tạo fixture/service, subscribe vào đầu ra, cấu hình HTTP testing backend.
2. **Act:** tạo sự kiện đầu vào (gõ từ khóa, đổi ID, bấm retry).
3. **Inspect before response:** kiểm tra request nào đã được tạo, request nào bị cancel và state loading ra sao.
4. **Deliver response:** gọi `flush` theo thứ tự chủ động, rồi assert state/DOM cuối cùng.

```text
Input A -----► request A đang chờ
                   │
Input B ------------┼────► request B đang chờ
                   │           │
                   ├? cancel   ▼
                   │       response B
                   ▼
             response A ?
```

Câu hỏi trung tâm:

- Theo contract, **A còn được phép hoạt động không** sau khi B xuất hiện?
- Nếu B trả về trước A, kết quả A có thể **ghi đè B** không?
- Khi component bị destroy, request còn pending có bị unsubscribe không?
- Nếu có hai consumer cho cùng một state, có phát sinh **một hay hai HTTP request**?

## 5. Ví dụ xuyên suốt: Angular search có debounce và hủy request

Ta xây một feature **tìm sản phẩm** để kiểm thử đầy đủ hành vi.

Yêu cầu nghiệp vụ:

- Query từ input được chuẩn hóa `trim()` và `toLowerCase()`.
- Ít hơn hai ký tự: không gọi HTTP, state `idle`.
- Query hợp lệ: phát `loading` và chờ **300 ms** rồi mới gọi API.
- Khi query mới đến, hủy **cả timer và request HTTP** của query cũ ngay khi `FormControl.valueChanges` phát.
- HTTP thành công: `ready` có query và items.
- HTTP lỗi: `error` có query; thay query sau đó vẫn tìm được.
- Hai consumer cùng xem `state$` của một facade không tạo request trùng.
- Khi component bị hủy và không còn consumer, HTTP pending phải dừng phía client.

### 5.1. Kiểu dữ liệu và API service

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

export type Product = Readonly<{
  id: string;
  name: string;
}>;

@Injectable({ providedIn: 'root' })
export class ProductApi {
  private readonly http = inject(HttpClient);

  search(term: string): Observable<readonly Product[]> {
    return this.http.get<readonly Product[]>('/api/products', {
      params: { q: term },
    });
  }
}
```

`ProductApi.search` chỉ **tạo Observable của request**, không tự subscribe hay lưu loading state. Backend được giả định có endpoint tương ứng; TypeScript generic không tự kiểm tra schema JSON hoặc quyền truy cập.

### 5.2. State có khóa truy vấn

```ts
export type SearchState =
  | Readonly<{ kind: 'idle' }>
  | Readonly<{ kind: 'loading'; term: string }>
  | Readonly<{
      kind: 'ready';
      term: string;
      items: readonly Product[];
    }>
  | Readonly<{
      kind: 'error';
      term: string;
      message: string;
    }>;
```

Một response `ready(term='angular')` không được xem là kết quả hợp lệ của `term='rxjs'`. Gắn term vào state giúp phát hiện sai ngữ cảnh trong test và template.

### 5.3. Facade dùng `FormControl.valueChanges`, không chờ component tự subscribe

```ts
import { Injectable, inject } from '@angular/core';
import { FormControl } from '@angular/forms';
import {
  Observable,
  catchError,
  distinctUntilChanged,
  map,
  of,
  shareReplay,
  startWith,
  switchMap,
  timer,
} from 'rxjs';

@Injectable()
export class SearchFacade {
  private readonly api = inject(ProductApi);

  readonly termControl = new FormControl('', {
    nonNullable: true,
  });

  readonly state$: Observable<SearchState> =
    this.termControl.valueChanges.pipe(
      startWith(this.termControl.value),
      map(value => value.trim().toLowerCase()),
      distinctUntilChanged(),

      switchMap(term => {
        if (term.length < 2) {
          return of<SearchState>({ kind: 'idle' });
        }

        // Outer switchMap hủy timer/HTTP của term trước
        // NGAY khi valueChanges phát term mới.
        return timer(300).pipe(
          switchMap(() => this.api.search(term).pipe(
            map((items): SearchState => ({
              kind: 'ready',
              term,
              items,
            })),
            catchError(() => of<SearchState>({
              kind: 'error',
              term,
              message: 'Không tìm được dữ liệu.',
            })),
          )),
          startWith({ kind: 'loading', term } as SearchState),
        );
      }),

      // Cùng instance state$ => các consumer chia sẻ HTTP.
      shareReplay({ bufferSize: 1, refCount: true }),
    );
}
```

**Lựa chọn đặt timer có chủ đích:** `switchMap` bên ngoài nhận mọi **term đã chuẩn hóa** từ `valueChanges`. Khi term mới phát, nó unsubscribe inner cũ **trước khi** tạo timer mới. Điều này khác với đặt `debounceTime(300)` trước outer `switchMap`: trong cách đó HTTP cũ có thể còn chạy **trong suốt 300 ms chờ term mới**.

`FormControl.valueChanges` phát đồng bộ khi gọi `setValue` theo cấu hình mặc định; test có thể assert hủy HTTP ngay sau lệnh ấy. Khi input đến từ Signal qua `toObservable`, mốc phát term có thể trễ hơn do Angular stabilization — xem mục 14.

### 5.4. Component standalone dùng `AsyncPipe`

```ts
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { ReactiveFormsModule } from '@angular/forms';

@Component({
  selector: 'app-product-search',
  standalone: true,
  imports: [ReactiveFormsModule, AsyncPipe],
  providers: [SearchFacade],
  template: `
    <label for="term">Tìm sản phẩm</label>
    <input
      id="term"
      type="search"
      [formControl]="facade.termControl"
    />

    @if (facade.state$ | async; as state) {
      @switch (state.kind) {
        @case ('idle') {
          <p>Nhập ít nhất 2 ký tự.</p>
        }
        @case ('loading') {
          <p>Đang tìm {{ state.term }}...</p>
        }
        @case ('error') {
          <p role="alert">{{ state.message }}</p>
        }
        @case ('ready') {
          <p>Kết quả cho {{ state.term }}</p>
          @for (item of state.items; track item.id) {
            <p>{{ item.name }}</p>
          } @empty {
            <p>Không có kết quả.</p>
          }
        }
      }
    }
  `,
})
export class ProductSearchComponent {
  readonly facade = inject(SearchFacade);
}
```

`providers: [SearchFacade]` tạo một facade cho **mỗi instance component**. `AsyncPipe` tự subscribe và unsubscribe theo vòng đời view. Khi test thay `termControl` bằng `setValue`, template nhận state mới qua subscription; không phải tạo thủ công một subscription khác để HTTP khởi động.

## 6. TestBed chung cho component và HTTP

Đây là bộ khung sử dụng ở các test sau:

```ts
import {
  ComponentFixture,
  TestBed,
  fakeAsync,
  tick,
} from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('ProductSearchComponent HTTP contract', () => {
  let fixture: ComponentFixture<ProductSearchComponent>;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [ProductSearchComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    fixture = TestBed.createComponent(ProductSearchComponent);
    httpMock = TestBed.inject(HttpTestingController);
    fixture.detectChanges(); // AsyncPipe bắt đầu subscribe state$.
  });

  afterEach(() => {
    fixture.destroy();
    httpMock.verify();
  });

  function expectSearch(term: string) {
    return httpMock.expectOne(request =>
      request.method === 'GET' &&
      request.url === '/api/products' &&
      request.params.get('q') === term,
    );
  }

  // Các test ở những mục sau được đặt tại đây.
});
```

Các snippet `it(...)` từ mục 7–11 dùng lại **beforeEach**, `fixture`, `httpMock` và helper `expectSearch` ở trên. Chúng không phải các file test hoàn toàn độc lập nếu thiếu khung này.

**Kiểm tra provider:** Nếu component còn inject API khác, hoặc một interceptor cần token phụ trợ, phải cung cấp mock/provider phù hợp. Không tạo HTTP backend thật trong unit test.

## 7. Kiểm thử số lần gọi HTTP

### 7.1. Không gọi request khi query dưới hai ký tự

```ts
it('không HTTP khi query quá ngắn', fakeAsync(() => {
  const facade = fixture.componentInstance.facade;

  facade.termControl.setValue('a');
  tick(1000);
  fixture.detectChanges();

  httpMock.expectNone(request =>
    request.url === '/api/products',
  );

  expect(fixture.nativeElement.textContent)
    .toContain('Nhập ít nhất 2 ký tự.');
}));
```

Bài test này xác minh **không có request** sau khi thời gian chờ đã qua. Nếu chỉ assert DOM hiển thị `idle`, một request bị phát ngầm rồi không phản ánh lên UI sẽ không bị phát hiện.

### 7.2. Debounce đúng tại ngưỡng 299/300 ms

```ts
it('đợi đủ 300ms rồi mới tạo HTTP', fakeAsync(() => {
  const facade = fixture.componentInstance.facade;

  facade.termControl.setValue('angular');

  tick(299);
  httpMock.expectNone(req => req.url === '/api/products');

  tick(1);
  const request = expectSearch('angular');

  expect(request.request.method).toBe('GET');
  expect(request.request.params.get('q')).toBe('angular');

  request.flush([{ id: 'P01', name: 'Angular căn bản' }]);
  fixture.detectChanges();

  expect(fixture.nativeElement.textContent)
    .toContain('Angular căn bản');
}));
```

`fakeAsync` tạo môi trường đồng hồ giả cho timer được quản lý trong zone kiểm thử; `tick(299)` chưa kích hoạt timer 300 ms, còn `tick(1)` đưa tổng thời gian tới 300 ms. Nếu ứng dụng dùng zoneless hoặc scheduler khác không thuộc `fakeAsync`, hãy dùng cơ chế đồng bộ hóa/test scheduler được runtime hỗ trợ thay vì giả định `tick` luôn điều khiển mọi tác vụ.

### 7.3. Nhiều lần nhập trước debounce chỉ tạo request cuối

```ts
it('gõ nhanh chỉ gọi HTTP cho term cuối', fakeAsync(() => {
  const facade = fixture.componentInstance.facade;

  facade.termControl.setValue('an');
  tick(100);

  facade.termControl.setValue('angu');
  tick(100);

  facade.termControl.setValue('angular');
  tick(299);

  httpMock.expectNone(req => req.url === '/api/products');

  tick(1);
  const request = expectSearch('angular');

  // Không có request khác đang chờ.
  httpMock.expectNone(req => req.url === '/api/products');

  request.flush([]);
}));
```

Ở đây `an` và `angu` bị thay trước khi timer của chúng phát; không có HTTP cho hai term ấy. Tuy nhiên, `expectNone` chỉ xét các request chưa được match. Với nhu cầu đếm tất cả request đã phát trong từng giai đoạn, hãy dùng `match`/spy và kiểm tra ở những mốc tương ứng, không chỉ một `expectNone` cuối.

### 7.4. Hai request giống nhau có thể do hai Observable khác instance

```ts
it('hai subscription cold độc lập tạo hai HTTP', () => {
  const api = TestBed.inject(ProductApi);

  const first$ = api.search('angular');
  const second$ = api.search('angular');

  const subA = first$.subscribe();
  const subB = second$.subscribe();

  const requests = httpMock.match(req =>
    req.url === '/api/products' &&
    req.params.get('q') === 'angular',
  );

  expect(requests.length).toBe(2);

  requests[0].flush([]);
  requests[1].flush([]);

  subA.unsubscribe();
  subB.unsubscribe();
});
```

Hai lần gọi `api.search` trả hai cold Observable khác nhau, rồi hai subscription kích hoạt hai request. `match` cho phép nhìn thấy đúng hai request trước khi test flush chúng.

### 7.5. Một Observable được share: một request cho hai consumer

```ts
import { shareReplay } from 'rxjs';

it('shareReplay giảm hai consumer thành một HTTP upstream', () => {
  const api = TestBed.inject(ProductApi);

  const shared$ = api.search('angular').pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  const a: Array<readonly Product[]> = [];
  const b: Array<readonly Product[]> = [];

  const subA = shared$.subscribe(items => a.push(items));
  const subB = shared$.subscribe(items => b.push(items));

  const request = expectSearch('angular');

  // expectOne sẽ lỗi nếu lúc này có hai HTTP trùng key.
  request.flush([{ id: 'P01', name: 'Angular' }]);

  expect(a[0].map(x => x.id)).toEqual(['P01']);
  expect(b[0].map(x => x.id)).toEqual(['P01']);

  subA.unsubscribe();
  subB.unsubscribe();
});
```

`shareReplay` có hiệu quả vì cả hai subscriber cùng nhận **một biến `shared$`**. Nếu mỗi lần gọi một method trả `http.get(...).pipe(shareReplay(...))` mới, mỗi lần có bộ chia sẻ riêng và vẫn có thể phát request trùng.

### 7.6. Subscribe muộn sau HTTP complete

```ts
it('HTTP hữu hạn đã complete: subscriber muộn nhận cache replay', () => {
  const api = TestBed.inject(ProductApi);

  const once$ = api.search('angular').pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  const first: string[] = [];
  once$.subscribe(items => first.push(items[0].id));

  expectSearch('angular').flush([
    { id: 'P01', name: 'Angular' },
  ]);

  const late: string[] = [];
  once$.subscribe(items => late.push(items[0].id));

  expect(first).toEqual(['P01']);
  expect(late).toEqual(['P01']);
  httpMock.expectNone(req =>
    req.url === '/api/products' &&
    req.params.get('q') === 'angular',
  );
});
```

HTTP đã **complete thành công**, nên cache của `shareReplay` có thể được giữ và replay cho consumer sau. Nhưng `state$` của `SearchFacade` có outer `termControl.valueChanges` sống lâu: khi consumer cuối rời, `refCount: true` có thể ngắt pipeline và lần subscribe sau tạo HTTP mới. **Không áp kết luận cache sau complete của HTTP trực tiếp vào mọi pipeline outer dài hạn.**

## 8. Kiểm thử hủy request cũ bằng `switchMap`

### 8.1. Request A pending, đổi sang B

```ts
it('hủy HTTP A khi term B xuất hiện', fakeAsync(() => {
  const facade = fixture.componentInstance.facade;

  facade.termControl.setValue('angular');
  tick(300);
  const requestA = expectSearch('angular');

  expect(requestA.cancelled).toBeFalse();

  // FormControl.valueChanges phát đồng bộ.
  facade.termControl.setValue('rxjs');

  expect(requestA.cancelled).toBeTrue();

  tick(299);
  httpMock.expectNone(req =>
    req.url === '/api/products' &&
    req.params.get('q') === 'rxjs',
  );

  tick(1);
  const requestB = expectSearch('rxjs');

  requestB.flush([{ id: 'P02', name: 'RxJS thực hành' }]);
  fixture.detectChanges();

  const rendered = fixture.nativeElement.textContent;
  expect(rendered).toContain('RxJS thực hành');
  expect(rendered).not.toContain('Angular căn bản');
}));
```

Đây là **hai phép kiểm tra khác nhau**:

1. `requestA.cancelled === true` chứng minh Angular client đã unsubscribe request A.
2. DOM chỉ chứa kết quả B chứng minh state cuối có ý nghĩa đúng với term B.

Không gọi `requestA.flush(...)` sau khi request đã hủy: đó không còn là request hợp lệ để testing backend phát response. Nếu muốn kiểm tra trường hợp response A trả sau B **khi A vẫn còn hoạt động**, cần dùng mô hình `mergeMap` ở mục 9.

### 8.2. Hủy timer trước khi HTTP hình thành

```ts
it('đổi term trong 300ms đầu: timer cũ bị hủy', fakeAsync(() => {
  const facade = fixture.componentInstance.facade;

  facade.termControl.setValue('angular');
  tick(200);

  facade.termControl.setValue('rxjs');
  tick(100);

  // Đủ 300ms kể từ angular, nhưng mới 100ms kể từ rxjs.
  httpMock.expectNone(req => req.url === '/api/products');

  tick(200);
  expectSearch('rxjs').flush([]);
}));
```

Mẫu test này không cần `TestRequest.cancelled` cho HTTP A vì **HTTP A chưa từng được tạo**. Điều đúng cần assert là **không có request A** và chỉ có request B sau cửa sổ debounce mới.

### 8.3. Đổi từ query hợp lệ về query ngắn

```ts
it('query ngắn làm hủy HTTP đang chờ và về idle', fakeAsync(() => {
  const facade = fixture.componentInstance.facade;

  facade.termControl.setValue('angular');
  tick(300);
  const requestA = expectSearch('angular');

  facade.termControl.setValue('a');

  expect(requestA.cancelled).toBeTrue();

  fixture.detectChanges();
  expect(fixture.nativeElement.textContent)
    .toContain('Nhập ít nhất 2 ký tự.');
}));
```

Ngay cả khi B không tạo request mới, việc outer `switchMap` nhận một term ngắn vẫn unsubscribe inner A và phát `idle`.

### 8.4. `finalize` không cho biết nguyên nhân kết thúc

```ts
import { finalize } from 'rxjs';

const events: string[] = [];

const observed$ = api.search('angular').pipe(
  finalize(() => events.push('teardown')),
);
```

Callback `finalize` chạy khi subscription **complete, error hoặc unsubscribe**. Assert `events = ['teardown']` chưa đủ để kết luận HTTP bị **hủy do query mới**, vì HTTP thành công bình thường cũng teardown.

Khi test nguyên nhân, kết hợp:

- `TestRequest.cancelled` cho request cũ.
- `complete/error` observer nếu cần phân biệt terminal notification.
- Số request đang chờ và state nhận được.
- Ngữ cảnh thời điểm đổi input hoặc destroy component.

## 9. Kiểm thử thứ tự response: `mergeMap` khác `switchMap`

HTTP không cam kết request nào khởi động trước thì response tới trước. Testing controller cho phép test **chủ động flush B trước A**, không dùng sleep hoặc mạng thật.

### 9.1. `mergeMap`: B có thể về trước A

Ví dụ trong test đã cấu hình `HttpClient`/`HttpTestingController`:

```ts
import { Subject, mergeMap } from 'rxjs';
import { HttpClient } from '@angular/common/http';

it('mergeMap cho phép response B về trước A', () => {
  const http = TestBed.inject(HttpClient);
  const selectedId$ = new Subject<'A' | 'B'>();

  const received: string[] = [];
  let visibleId = '';

  const sub = selectedId$.pipe(
    mergeMap(id =>
      http.get<{ id: string }>('/api/items/' + id),
    ),
  ).subscribe(item => {
    received.push(item.id);
    visibleId = item.id;
  });

  selectedId$.next('A');
  selectedId$.next('B');

  const requestA = httpMock.expectOne('/api/items/A');
  const requestB = httpMock.expectOne('/api/items/B');

  expect(requestA.cancelled).toBeFalse();
  expect(requestB.cancelled).toBeFalse();

  // Server B nhanh hơn A:
  requestB.flush({ id: 'B' });
  requestA.flush({ id: 'A' });

  expect(received).toEqual(['B', 'A']);
  expect(visibleId).toBe('A'); // Kết quả cũ ghi đè giao diện!

  sub.unsubscribe();
});
```

`mergeMap` **không sai**: nó đúng khi cần chạy hai request độc lập. Sai là dùng kết quả của mọi request để cập nhật **một vùng hiển thị chỉ dành cho ID mới nhất** mà không có guard.

### 9.2. `switchMap`: A bị hủy trước khi B về

```ts
import { Subject, switchMap } from 'rxjs';
import { HttpClient } from '@angular/common/http';

it('switchMap chỉ chấp nhận kết quả của ID hiện hành', () => {
  const http = TestBed.inject(HttpClient);
  const selectedId$ = new Subject<'A' | 'B'>();

  const received: string[] = [];

  const sub = selectedId$.pipe(
    switchMap(id =>
      http.get<{ id: string }>('/api/items/' + id),
    ),
  ).subscribe(item => received.push(item.id));

  selectedId$.next('A');
  const requestA = httpMock.expectOne('/api/items/A');

  selectedId$.next('B');
  expect(requestA.cancelled).toBeTrue();

  const requestB = httpMock.expectOne('/api/items/B');
  requestB.flush({ id: 'B' });

  expect(received).toEqual(['B']);
  sub.unsubscribe();
});
```

Test không cần flush A sau B. Việc A đã được unsubscribe là **chính sách ngăn kết quả cũ** của `switchMap`. Trong mạng thật, server có thể vẫn xử lý A, nhưng client subscription đã đóng nên response A không được phát qua inner đó tới consumer.

### 9.3. `concatMap`: thực hiện theo thứ tự, không chạy đồng thời

```ts
import { Subject, concatMap } from 'rxjs';
import { HttpClient } from '@angular/common/http';

it('concatMap không mở B trước khi A hoàn tất', () => {
  const http = TestBed.inject(HttpClient);
  const command$ = new Subject<'A' | 'B'>();
  const received: string[] = [];

  const sub = command$.pipe(
    concatMap(id => http.get<{ id: string }>('/api/items/' + id)),
  ).subscribe(item => received.push(item.id));

  command$.next('A');
  command$.next('B');

  const requestA = httpMock.expectOne('/api/items/A');
  httpMock.expectNone('/api/items/B');

  requestA.flush({ id: 'A' });
  httpMock.expectOne('/api/items/B').flush({ id: 'B' });

  expect(received).toEqual(['A', 'B']);
  sub.unsubscribe();
});
```

`concatMap` phù hợp với lệnh cần xử lý **đủ và theo thứ tự**, nhưng nếu A không complete, B có thể phải đợi; nếu A error chưa được bắt, cả pipeline có thể kết thúc. Nó không bảo đảm lưu hàng đợi qua reload/crash.

### 9.4. `exhaustMap`: bỏ B khi A đang chạy

```ts
import { Subject, exhaustMap } from 'rxjs';
import { HttpClient } from '@angular/common/http';

it('exhaustMap bỏ command B trong lúc A pending', () => {
  const http = TestBed.inject(HttpClient);
  const refresh$ = new Subject<'A' | 'B' | 'C'>();
  const received: string[] = [];

  const sub = refresh$.pipe(
    exhaustMap(id => http.get<{ id: string }>('/api/items/' + id)),
  ).subscribe(item => received.push(item.id));

  refresh$.next('A');
  refresh$.next('B'); // B bị bỏ qua.

  const requestA = httpMock.expectOne('/api/items/A');
  httpMock.expectNone('/api/items/B');

  requestA.flush({ id: 'A' });

  refresh$.next('C');
  httpMock.expectOne('/api/items/C').flush({ id: 'C' });

  expect(received).toEqual(['A', 'C']);
  sub.unsubscribe();
});
```

`exhaustMap` hợp lý cho nút tránh refresh chồng nếu chấp nhận bỏ lệnh phát thêm trong lúc pending; không phù hợp nếu mỗi lệnh phải được thực hiện đầy đủ.

### 9.5. Ma trận bảo đảm thứ tự

| Operator | A đang chờ, B đến | Có thể có A và B pending đồng thời? | Khi B hoàn tất trước A |
| --- | --- | --- | --- |
| `mergeMap` | Giữ A, bắt đầu B | **Có** | B phát trước; A còn có thể phát muộn. |
| `switchMap` | Unsubscribe A, bắt đầu B | Không còn subscription A hoạt động sau chuyển | Chỉ B được phát qua inner hiện hành. |
| `concatMap` | Xếp B đợi A | **Không** | B chưa được bắt đầu cho tới khi A kết thúc. |
| `exhaustMap` | Bị bỏ qua | **Không** | Không có request B nếu A vẫn pending. |

Không có operator “tốt nhất” cho mọi nghiệp vụ. Với tìm kiếm chỉ cần kết quả mới nhất, `switchMap` thường khớp contract. Với thao tác ghi phải xử lý đủ, `concatMap`/`mergeMap` hoặc hàng đợi bền vững có thể phù hợp hơn.

## 10. Test lỗi, phục hồi và việc không nhận nhầm dữ liệu rỗng

### 10.1. Một HTTP 503 phát `error`, nhưng stream tìm kiếm vẫn sống

```ts
it('HTTP A lỗi, query B vẫn tìm được', fakeAsync(() => {
  const facade = fixture.componentInstance.facade;

  facade.termControl.setValue('angular');
  tick(300);

  expectSearch('angular').flush(
    { code: 'TEMPORARY_FAILURE' },
    { status: 503, statusText: 'Service Unavailable' },
  );
  fixture.detectChanges();

  expect(fixture.nativeElement.textContent)
    .toContain('Không tìm được dữ liệu.');

  facade.termControl.setValue('rxjs');
  tick(300);

  expectSearch('rxjs').flush([
    { id: 'P02', name: 'RxJS thực hành' },
  ]);
  fixture.detectChanges();

  expect(fixture.nativeElement.textContent)
    .toContain('RxJS thực hành');
}));
```

`catchError` nằm **trong inner HTTP**, nên lỗi của A thành giá trị `SearchState.error` còn outer `termControl.valueChanges` tiếp tục hoạt động. Nếu đặt `catchError(() => of(errorState))` sau cả outer pipeline, subscription có thể complete sau fallback và không nghe term B nữa.

### 10.2. Response rỗng thành công khác lỗi

```ts
it('200 với [] là ready rỗng, không phải error', fakeAsync(() => {
  const facade = fixture.componentInstance.facade;

  facade.termControl.setValue('khongco');
  tick(300);

  expectSearch('khongco').flush([]);
  fixture.detectChanges();

  expect(fixture.nativeElement.textContent)
    .toContain('Không có kết quả.');
  expect(fixture.nativeElement.textContent)
    .not.toContain('Không tìm được dữ liệu.');
}));
```

Nếu mock mọi lỗi bằng `catchError(() => of([]))`, test không phân biệt được “API hợp lệ không có dữ liệu” với “request thất bại”. Với UI cần retry/telemetry, đó là lỗi mô hình state.

### 10.3. Không tự động retry mãi

Khi pipeline có `retry({ count: 2, delay: 500 })`, có thể có tối đa **ba attempt** cho một command: attempt đầu + hai lần thử lại. Số HTTP **được phép lớn hơn số lần người dùng bấm** theo contract retry.

Ví dụ riêng:

```ts
import { retry } from 'rxjs';

const resilient$ = api.search('angular').pipe(
  retry({ count: 2, delay: 500 }),
);
```

Đây chỉ là mô hình thử lại cho request GET được xem là phù hợp để retry; cần thêm `catchError` để biến lỗi cuối thành state. Đừng tự động áp retry lên mutation không idempotent hoặc lỗi 401/403 mà không xét authorization.

## 11. Test số request khi có retry và timer

Ví dụ dùng lại `HttpTestingController` nhưng điều khiển thời gian của retry:

```ts
import { HttpClient } from '@angular/common/http';
import { retry } from 'rxjs';

it('retry 2 lần tạo 3 request khi cả 3 attempt lỗi', fakeAsync(() => {
  const http = TestBed.inject(HttpClient);

  let errorsSeen = 0;

  const sub = http.get('/api/retry-demo').pipe(
    retry({ count: 2, delay: 500 }),
  ).subscribe({
    error: () => { errorsSeen++; },
  });

  const first = httpMock.expectOne('/api/retry-demo');
  first.flush('temporary', {
    status: 503, statusText: 'Service Unavailable',
  });

  tick(499);
  httpMock.expectNone('/api/retry-demo');
  tick(1);

  const second = httpMock.expectOne('/api/retry-demo');
  second.flush('temporary', {
    status: 503, statusText: 'Service Unavailable',
  });

  tick(500);
  const third = httpMock.expectOne('/api/retry-demo');
  third.flush('temporary', {
    status: 503, statusText: 'Service Unavailable',
  });

  expect(errorsSeen).toBe(1); // Một error cuối cho consumer.
  sub.unsubscribe();
}));
```

**Bằng chứng số request:** ba lệnh `expectOne` ở ba mốc nhận **ba HTTP request thực sự**. Một subscription consumer không có nghĩa một request nếu operator retry resubscribe upstream.

### 11.1. Hủy trong cửa sổ retry

```ts
it('unsubscribe trước retry timer ngăn request tiếp theo', fakeAsync(() => {
  const http = TestBed.inject(HttpClient);

  const sub = http.get('/api/retry-demo').pipe(
    retry({ count: 2, delay: 500 }),
  ).subscribe({ error: () => undefined });

  httpMock.expectOne('/api/retry-demo').flush('fail', {
    status: 503, statusText: 'Service Unavailable',
  });

  tick(200);
  sub.unsubscribe();

  tick(1000);
  httpMock.expectNone('/api/retry-demo');
}));
```

Ở đây lần đầu đã lỗi nên subscription gốc đang ở **khoảng chờ retry**. Unsubscribe trước khi timer phát phải chặn request tiếp theo. Đây là test hữu ích khi một request search cũ bị thay bằng query mới trong lúc đang đợi backoff.

## 12. Test vòng đời component: consumer cuối đóng request

### 12.1. Hủy fixture khi HTTP đang chờ

```ts
it('destroy view hủy HTTP pending', fakeAsync(() => {
  const facade = fixture.componentInstance.facade;

  facade.termControl.setValue('angular');
  tick(300);

  const pending = expectSearch('angular');
  expect(pending.cancelled).toBeFalse();

  fixture.destroy();

  expect(pending.cancelled).toBeTrue();
}));
```

Trong bộ khung ở mục 6, `afterEach` cũng gọi `fixture.destroy()`; Angular fixture thường bảo vệ việc destroy lặp, nhưng có thể điều chỉnh teardown helper để tránh lặp trong một suite thực tế.

`AsyncPipe` là consumer của `state$`. Khi view destroy và không còn consumer khác, `shareReplay({ refCount: true })` ngắt upstream dài hạn của `FormControl.valueChanges` và unsubscribe inner HTTP đang chờ.

### 12.2. Rời một subscriber không được hủy HTTP chung nếu còn người khác

```ts
it('chỉ hủy HTTP khi subscriber cuối rời', fakeAsync(() => {
  const facade = fixture.componentInstance.facade;

  const a = facade.state$.subscribe();
  const b = facade.state$.subscribe();

  facade.termControl.setValue('angular');
  tick(300);

  const pending = expectSearch('angular');

  a.unsubscribe();
  expect(pending.cancelled).toBeFalse();

  b.unsubscribe();
  // AsyncPipe trong fixture vẫn đang subscribe.
  expect(pending.cancelled).toBeFalse();

  fixture.destroy(); // Consumer cuối.
  expect(pending.cancelled).toBeTrue();
}));
```

Một subscriber riêng lẻ unsubscribe không đồng nghĩa **upstream chung dừng ngay**. Phải tính toàn bộ consumer của **cùng Observable instance**. Điều này đặc biệt quan trọng khi một view đọc `state$` bằng `AsyncPipe` và một component khác hoặc service cũng đang subscribe.

### 12.3. `takeUntilDestroyed` và vị trí operator

Với subscription thủ công, có thể dùng:

```ts
this.selectedId$.pipe(
  switchMap(id => this.api.loadById(id)),
  takeUntilDestroyed(this.destroyRef),
).subscribe(state => this.accept(state));
```

`takeUntilDestroyed` từ `@angular/core/rxjs-interop` dừng **toàn pipeline sau `switchMap`** khi injection context bị hủy. Đặt nó trước `switchMap` có thể chỉ làm outer complete, trong khi inner chưa complete vẫn sống.

Nếu testing host dùng `toSignal` thay cho `AsyncPipe`, `toSignal` cũng subscribe ngay và mặc định cleanup theo injection context. Test cần tính đúng **số consumer**, không giả định template chỉ có một khi component còn tạo thêm bridge.

## 13. Kiểm thử số request trong chuỗi có nhiều consumer

### 13.1. `shareReplay` phải đặt đúng cấp

Hai pipeline sau có hành vi khác nhau:

```ts
// Đúng nếu muốn chia sẻ cả việc tạo HTTP theo query:
const sharedSearch$ = query$.pipe(
  switchMap(term => api.search(term)),
  shareReplay({ bufferSize: 1, refCount: true }),
);

// Chỉ chia sẻ query emission, nhưng mỗi subscriber downstream
// vẫn có thể tự tạo một HTTP inner.
const notSharedHttp$ = query$.pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
  switchMap(term => api.search(term)),
);
```

Muốn kiểm thử, tạo **hai subscription** tới output và dùng `expectOne`/`match` để đếm HTTP. Chỉ nhìn tên `shareReplay` trong code không chứng minh request đã được chia sẻ đúng vị trí.

### 13.2. Test đủ rõ cho hai subscriber vào cùng facade

Trong suite ở mục 6:

```ts
it('hai observer cùng state$ vẫn chỉ có một HTTP', fakeAsync(() => {
  const facade = fixture.componentInstance.facade;

  const statesA: SearchState[] = [];
  const statesB: SearchState[] = [];

  const a = facade.state$.subscribe(state => statesA.push(state));
  const b = facade.state$.subscribe(state => statesB.push(state));

  facade.termControl.setValue('angular');
  tick(300);

  const request = expectSearch('angular');
  request.flush([{ id: 'P01', name: 'Angular' }]);

  expect(statesA.at(-1)?.kind).toBe('ready');
  expect(statesB.at(-1)?.kind).toBe('ready');

  a.unsubscribe();
  b.unsubscribe();
}));
```

Kết quả từ cùng một HTTP được multicast tới cả hai observer và `AsyncPipe`. Nếu vô tình tạo `facade.getState$()` mới mỗi lần gọi, test cần sửa cách khởi tạo consumer để phát hiện mỗi lần tạo pipeline riêng.

### 13.3. Đếm lời gọi API và request thực: khi nào spy hữu ích?

```ts
const api = TestBed.inject(ProductApi);
const searchSpy = spyOn(api, 'search').and.callThrough();

// Sau các thao tác tạo request:
expect(searchSpy).toHaveBeenCalledWith('angular');
expect(searchSpy).toHaveBeenCalledTimes(1);
```

Spy trả lời “phương thức `search` được gọi mấy lần?”. HTTP testing controller trả lời “transport test nhận bao nhiêu HTTP request?”. Hai con số có thể khác khi hàm chỉ tạo cold Observable mà chưa subscribe, khi có retry resubscribe **cùng Observable**, hoặc khi có request được chia sẻ. Nên biết mình cần đo đại lượng nào.

Đặt spy **trước khi hành động cần đo diễn ra**; nếu method bị gọi trong constructor, thiết lập spy sau khi tạo fixture có thể bỏ lỡ lượt đầu. Không suy số lần gọi từ log console của component.

## 14. Signals, `toObservable` và những lần thay đổi được gộp

Trong Angular hiện đại, form có thể được biểu diễn bằng Signal thay vì `FormControl`:

```ts
import { Component, signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-signal-query',
  standalone: true,
  template: '',
})
export class SignalQueryComponent {
  readonly term = signal('');
  readonly term$ = toObservable(this.term);
}
```

`toObservable` dùng cơ chế effect để đưa **state đã ổn định** của Signal sang Observable. Nhiều lần `term.set(...)` đồng bộ liên tiếp có thể chỉ tạo emission cuối; nó **không phải event log** của mọi thao tác gõ.

```ts
component.term.set('an');
component.term.set('angu');
component.term.set('angular');

// Đọc trực tiếp component.term() hiện tại trả 'angular'.
// Không khẳng định term$ phải phát đủ cả ba giá trị.
```

### 14.1. Cách kiểm thử khi input là Signal

Với `toObservable`, không assert HTTP đã bị hủy ngay trong cùng dòng `signal.set(...)`. Đầu tiên cho Angular chạy đợt đồng bộ hóa/effect bằng cơ chế TestBed phù hợp, rồi mới kiểm tra request cũ đã `cancelled`.

Quy trình:

1. Tạo component và subscription.
2. `signal.set('A')` rồi **flush effect/synchronization**; nếu có debounce, điều khiển timer tới lúc HTTP A được tạo.
3. `signal.set('B')` rồi flush effect/synchronization.
4. Assert request A đã bị unsubscribe **sau khi B thực sự được Observable phát**.
5. Điều khiển timer B, flush HTTP B, assert state mang key B.

Ở runtime có `TestBed.tick()` để đồng bộ hóa pending work, dùng API đó nếu phù hợp; ở test component có thể cần `fixture.detectChanges()` hoặc phương án tương ứng. Đừng dựa vào thời gian thực hoặc kỳ vọng mọi `set` lập tức tạo request.

### 14.2. State hiện tại khác command từng lần

Nếu người dùng bấm Refresh ba lần nhưng Signal hiện tại vẫn là `'refresh'`, `toObservable(signal)` không bảo đảm có ba emission. Nếu phải xử lý từng click, dùng DOM event, `Subject` hoặc action NgRx.

Test số lần gọi phải phản ánh **ngữ nghĩa đúng**: với search chỉ cần term mới nhất, ít request hơn số thao tác gõ có thể là đúng; với lệnh phải ghi đủ từng occurrence, việc mất lệnh là lỗi cần sửa ở nguồn event.

## 15. NgRx Effect: kiểm thử action, concurrency và HTTP

NgRx Effect cũng nhận event stream là `Actions` rồi điều phối HTTP. Việc test không thay đổi bản chất: **đếm HTTP, chủ động đổi thứ tự response và kiểm tra hủy**.

Ví dụ Effect theo ID mới nhất:

```ts
// Khung minh họa trong một class Effect đã inject Actions và ProductApi:
readonly loadProduct$ = createEffect(() => this.actions$.pipe(
  ofType(productSelected),
  switchMap(({ id }) =>
    this.api.loadById(id).pipe(
      map(product => productLoaded({ id, product })),
      catchError(() => of(productLoadFailed({ id }))),
    ),
  ),
));
```

`productSelected`, `productLoaded`, `productLoadFailed` và `loadById` là các action/API feature đã khai báo. Trong test Effect thực, có thể cung cấp action stream giả, phát `productSelected({id:'A'})` rồi `productSelected({id:'B'})` và kiểm tra request A bị hủy khi B đến, sau đó `flush` B và kiểm tra action success có ID B.

**Đừng chỉ kiểm tra reducer cuối là B:** nếu Effect dùng `mergeMap`, A và B có thể đều phát action success rồi reducer tạm thời nhận response A muộn. Đối với latest-only, cần assert chính sách cancellation/ID guard ở đúng tầng.

### 15.1. Khi `mergeMap` là lựa chọn có chủ đích

Với hai command độc lập, cả hai response phải được xử lý dù đến đảo thứ tự. Khi đó test nên:

- Bắt đủ hai request A/B.
- Flush B trước A.
- Assert có **hai** action/outcome.
- Assert reducer lưu kết quả **theo ID** hoặc request key, không dùng một ô `currentResult` không khóa.

Đây là bài toán khác với bộ lọc search latest-only. Phân biệt hai hợp đồng trước khi chọn operator.

## 16. Kiểm thử không đồng bộ đáng tin: thời gian ảo, không sleep

### 16.1. `fakeAsync` và `tick`

`fakeAsync`/`tick` thường phù hợp với `timer(300)`, `debounceTime`, retry delay hoặc các promise/timer do zone kiểm thử quản lý.

```ts
it('đồng hồ ảo tách trước/sau 300ms', fakeAsync(() => {
  facade.termControl.setValue('angular');

  tick(299);
  httpMock.expectNone(req => req.url === '/api/products');

  tick(1);
  const pending = expectSearch('angular');
  pending.flush([]);
}));
```

Đây là snippet giả định nằm trong suite đã tạo `facade` và `httpMock`. Khi test sử dụng scheduler được inject riêng, RxJS `TestScheduler` hoặc zoneless, phải điều khiển **đúng scheduler** thay vì dùng `tick` không tương thích.

### 16.2. Điều gì làm test flaky?

| Anti-pattern | Vì sao không đáng tin | Cách thay |
| --- | --- | --- |
| `setTimeout(() => expect(...), 1000)` | Phụ thuộc độ trễ CPU và CI. | `fakeAsync/tick` hoặc scheduler ảo. |
| Chờ HTTP test bằng mạng thật | Không kiểm soát latency/thứ tự. | `HttpTestingController` và `flush`. |
| Assert ngay sau `signal.set(...)` với `toObservable` | Effect có thể chưa chạy. | Chờ synchronization được TestBed hỗ trợ. |
| Chỉ kiểm tra kết quả cuối | Có thể bỏ lọt request dư hoặc response lỗi thời. | Assert request count/cancelled ở các mốc. |
| Dùng `expectNone` sau khi đã `match` hết request | Không chứng minh lịch sử không có request. | Đếm `match.length` hoặc spy đúng phạm vi. |
| `verify({ignoreCancelled:true})` mà không assert cancel | Có thể che rò request. | Kiểm tra `TestRequest.cancelled` riêng. |
| Quên flush request sau `expectOne` | Còn subscription pending hoặc test teardown sai. | Flush/error/cancel theo contract. |
| Dùng `flush()` của testing clock như `TestRequest.flush` | Hai API khác nhau. | Đọc đúng kiểu đối tượng đang gọi. |

### 16.3. Khi test không cần Angular component

Nếu kiểm tra riêng tính chất `switchMap`/`mergeMap` với một `Subject` đầu vào và service API, có thể tạo unit test RxJS nhỏ dùng testing backend mà không render DOM. Nếu cần kiểm tra `AsyncPipe`, injector scope và hủy khi view destroy, phải có integration test với fixture.

Đừng buộc mọi test phải khởi tạo toàn bộ giao diện; nhưng cũng đừng chỉ test operator rồi suy ra component đã unsubscribe đúng.

## 17. Phân biệt hủy phía client với rollback phía server

Đối với `HttpClient`, unsubscribe thường làm request bị hủy phía browser/transport nếu còn pending. Nhưng **việc server có ngừng xử lý hay không** phụ thuộc giao thức, trạng thái request, reverse proxy và logic backend.

```text
UI đổi query A -> B
    │
    ├── Angular unsubscribe HTTP A
    │      └── TestRequest.cancelled = true
    │
    └── Backend có thể đã nhận A và vẫn xử lý xong.
```

Test `cancelled` chứng minh **vòng đời RxJS/HTTP client**, không chứng minh:

- Server chưa từng nhận HTTP A.
- Giao dịch A được rollback.
- Dữ liệu backend không bị thay đổi.
- Mọi hệ thống downstream ngừng công việc A.
- Không còn bất kỳ network packet nào liên quan A.

Đặc biệt với POST/PUT/PATCH/DELETE, nếu kết quả nghiệp vụ quan trọng thì cần idempotency key, xác nhận trạng thái và chiến lược retry tương ứng. Không áp `switchMap` cho thanh toán chỉ vì nó giúp test cancel request A.

## 18. Các lỗi kiểm thử thường gặp

| Sai sót | Kết quả sai | Cách sửa |
| --- | --- | --- |
| Chỉ spy method API mà khẳng định số HTTP | Observable cold có thể chưa subscribe hoặc retry nhiều lần. | Đếm `HttpTestingController` request. |
| Chỉ assert UI sau cùng | Không phát hiện request dư/cancel sai. | Assert các mốc trước và sau response. |
| Dùng `expectOne` cho URL thiếu query quan trọng | Không kiểm tra đúng search key. | Predicate theo method, URL, params. |
| Dùng `match` rồi quên flush các request trả về | Có thể để subscription pending. | Flush/error/cancel mọi request theo test. |
| Gọi `flush` lên request đã cancel | Không phản ánh contract RxJS và có thể bị testing backend từ chối. | Kiểm tra `cancelled`; dùng `mergeMap` nếu cần out-of-order. |
| Dùng `switchMap` để test response A về sau B | A đã bị unsubscribed, không còn response cho consumer. | Tách test cancellation và test ordering với hai active request. |
| Dùng `mergeMap` cho UI latest-only mà không guard key | Response A muộn ghi đè B. | `switchMap` hoặc kiểm tra request ID/key. |
| Đặt debounce trước `switchMap` nhưng yêu cầu cancel sớm | A còn chạy trong khoảng đợi debounce mới. | Đặt timer bên trong outer `switchMap` nếu cần. |
| Hai `AsyncPipe` trên hai cold Observable khác instance | Tạo HTTP trùng. | Giữ một `state$` được share ở owner phù hợp. |
| Tưởng `shareReplay` tự cache theo URL across methods | Mỗi Observable instance có replay riêng. | Keyed cache hoặc chia sẻ Observable instance. |
| Bắt lỗi ngoài cùng stream dài hạn | Lỗi đầu làm ngừng xử lý term mới. | `catchError` trong inner HTTP. |
| Dùng fallback `[]` cho mọi lỗi | Không phân biệt empty success và error. | Union state rõ `ready/error`. |
| Quên `fixture.destroy()`/`httpMock.verify()` | Rò subscription hoặc request ngoài ý muốn. | Teardown và verify trong `afterEach`. |
| Coi `Request.cancelled` nghĩa là backend rollback | Đánh giá sai bảo đảm hệ thống. | Phân biệt client cancellation và backend outcome. |
| Assert notification đồng bộ từ `toObservable` sau `signal.set` | Test phụ thuộc timing của effect. | Flush Angular synchronization trước khi đo. |
| Dùng sleep thật để mô phỏng B về trước A | Thứ tự không ổn định trên CI. | Giữ hai request bằng `mergeMap` rồi `flush(B)` trước `flush(A)`. |

## 19. Bài thực hành: tìm kiếm có debounce, chuyển ID và chia sẻ kết quả

Một bảng tìm kiếm sản phẩm có thời gian chờ **300 ms**. Người dùng có thể mở panel **Danh sách** và **Tổng quan** cùng xem một `state$`. Endpoint là `GET /api/products?q={term}`. Ngoài search, nút “Chọn sản phẩm” có thể tải `GET /api/items/{id}`.

### 19.1. Dữ kiện cố định

| Mốc tương đối | Tác động | Backend giả định |
| --- | --- | --- |
| `t=0ms` | Người dùng nhập `an`. | Chưa có HTTP, bắt đầu timer 300 ms. |
| `t=100ms` | Người dùng nhập `angu`. | Timer `an` bị hủy. |
| `t=200ms` | Người dùng nhập `angular`. | Timer `angu` bị hủy. |
| `t=499ms` | Kiểm tra trước khi hết timer cuối. | Chưa có HTTP. |
| `t=500ms` | Đủ 300 ms từ `angular`. | HTTP A cho `angular` bắt đầu, chưa trả. |
| `t=560ms` | Người dùng đổi thành `rxjs`. | HTTP A phải bị unsubscribe khi valueChanges phát B. |
| `t=860ms` | Đủ debounce của `rxjs`. | HTTP B bắt đầu. |
| `t=930ms` | B trả response `[P02]`. | Giao diện hiển thị B, không nhận kết quả A. |
| `t=940ms` | Danh sách và Tổng quan cùng đọc `state$`. | Không tạo request trùng nếu dùng chung một Observable share. |
| `t=1000ms` | Người dùng rời trang khi có một request khác pending. | Consumer cuối unsubscribe, request pending bị hủy. |

Giả định mỗi input thay đổi được phát đồng bộ từ `FormControl.valueChanges` như trong ví dụ. Nếu dùng Signal/`toObservable`, cần thêm mốc Angular ổn định trước khi tính cửa sổ debounce.

### 19.2. Đề bài

1. Viết `SearchFacade` chuẩn hóa term, dùng `switchMap` bên ngoài và `timer(300)` để **hủy request A ngay khi term B được phát**.
2. Dùng `HttpTestingController` chứng minh tại `t=499ms` chưa có request và `t=500ms` có đúng một request A.
3. Đổi term tại `t=560ms` và kiểm tra `requestA.cancelled === true` **trước khi** B bắt đầu.
4. Đến `t=860ms` kiểm tra request B. `flush` B bằng `[{id:'P02',name:'RxJS'}]` và assert DOM/state mang term `rxjs`.
5. Viết thêm một pipeline `mergeMap` độc lập cho hai ID A/B cùng đang chạy. `flush(B)` trước `flush(A)` và assert thứ tự emission `[B,A]`; giải thích vì sao nó nguy hiểm nếu view chỉ có một `currentItem`.
6. Thay `mergeMap` bằng `switchMap`, assert A bị cancel và chỉ còn B. Không cố flush A sau khi đã cancel.
7. Tạo hai consumer cùng một `state$` với `shareReplay({bufferSize:1,refCount:true})`, kiểm tra không có HTTP trùng key.
8. Trong lúc HTTP C pending, hủy một consumer rồi hủy consumer cuối; kiểm tra chỉ lần hủy cuối mới ngắt request chung.
9. Mô phỏng HTTP 503 bằng `flush(errorBody,{status:503,statusText:'Service Unavailable'})` rồi đổi query; khẳng định outer stream vẫn hoạt động.
10. Viết test query quá ngắn, test response rỗng thành công, và test retry tạo ba HTTP attempt khi `count:2`.

### 19.3. Gợi ý tự đối chiếu

- `t=499ms`: chưa HTTP nào; timer `angular` còn 1 ms.
- `t=500ms`: một HTTP A. Không có HTTP `an` hay `angu`.
- `t=560ms`: A đã bị unsubscribe; `cancelled=true` là bằng chứng client cancellation.
- `t=860ms`: B bắt đầu; response B ở `t=930ms` tạo `ready(term='rxjs', items=[P02])`.
- Với hai consumer dùng đúng **một `state$`**, `shareReplay` chia sẻ upstream. Nếu hai consumer mỗi bên gọi một method tạo Observable khác, yêu cầu “một HTTP” không được bảo đảm.
- `mergeMap` giữ A/B cùng hoạt động, nên `flush(B)` rồi `flush(A)` dẫn tới emission `B` rồi `A`. Với một ô state latest-only, A có nguy cơ ghi đè B.
- `switchMap` ngắt A khi B đến; test cancel A và flush B, **không** thử flush response A đã hủy.
- HTTP lỗi phải sinh `error` state, không âm thầm biến thành danh sách rỗng hợp lệ. Với `catchError` đúng vị trí inner, term mới vẫn tìm được.
- Hủy request phía client không đồng nghĩa backend đã dừng/rollback thao tác.

## 20. Checklist trước khi chấp nhận test HTTP phản ứng

- [ ] Đã phân biệt method calls, subscriptions, actual HTTP và delivered responses.
- [ ] `provideHttpClient()` đặt trước `provideHttpClientTesting()`.
- [ ] Có `httpMock.verify()` ở teardown; các request mong đợi đều được flush/error/cancel hợp lý.
- [ ] Request được match theo method, URL, params và body khi cần.
- [ ] `expectOne`/`match` được dùng để chứng minh số request, không chỉ kiểm tra DOM.
- [ ] Test debounce kiểm tra hai mốc ngay trước và ngay tại ngưỡng thời gian.
- [ ] Test gõ nhanh kiểm chứng không gửi request thừa cho query bị thay trước timer.
- [ ] Test `switchMap` assert `TestRequest.cancelled` của request A.
- [ ] Test response ngoài thứ tự dùng hai request còn hoạt động; không flush request đã cancel.
- [ ] `mergeMap`, `concatMap`, `exhaustMap` được test theo đúng contract concurrency.
- [ ] State kết quả mang term/ID/query key để không nhận nhầm dữ liệu cũ.
- [ ] HTTP 503 và response rỗng 200 được phân biệt bằng trạng thái khác nhau.
- [ ] Retry được đếm theo số **attempt HTTP**, không chỉ lệnh của người dùng.
- [ ] Hai consumer chia sẻ cùng Observable instance có đúng số HTTP kỳ vọng.
- [ ] Hủy một consumer chưa làm ngắt HTTP nếu còn consumer khác.
- [ ] Hủy consumer cuối/destroy view dừng request đang chờ phía client.
- [ ] Nếu input là Signal, test có mốc ổn định Angular trước khi assert emission HTTP.
- [ ] NgRx Effect kiểm thử cả action nhận được, request count, cancel và kết quả theo key.
- [ ] Không suy từ `cancelled` rằng backend rollback hoặc không xử lý request.
- [ ] Các test không dùng sleep thật, network thật hoặc giả định thứ tự response cố định.

**Ghi nhớ:** Một pipeline HTTP phản ứng chỉ đáng tin khi **số request** khớp chính sách chia sẻ/debounce/retry, **yêu cầu lỗi thời** được hủy hoặc loại khỏi state đúng lúc, và **thứ tự response** không làm dữ liệu cũ ghi đè lựa chọn mới. Dùng `HttpTestingController` để quan sát request thực và tự quyết định thời điểm `flush`; dùng `fakeAsync/tick` để điều khiển timer; dùng `switchMap`/các flattening operator theo contract nghiệp vụ; và kiểm tra cleanup theo vòng đời Angular. Các nguyên tắc này áp dụng nhất quán cho input từ Reactive Forms, Signals cũng như action NgRx.
