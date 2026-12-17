# Tổ chức Observable trong component, service và lớp truy cập dữ liệu

Một màn hình Angular cho phép tìm tin cho thuê theo từ khóa và thành phố. Nếu component vừa quản lý biểu mẫu, vừa gọi `HttpClient`, tự `subscribe()`, giữ các biến `loading`, `items`, `error` và xử lý request cũ, mỗi tính năng mới sẽ khiến mã nguồn khó kiểm thử hơn. Hai component cùng đọc dữ liệu cũng có thể vô tình tạo hai HTTP request hoặc nhận hai kết quả khác thời điểm.

Trong chương **RxJS trong Angular** của module **ANGULAR_REACTIVE_PROGRAMMING**, bài này trình bày cách phân tách **component**, **service/facade điều phối trạng thái** và **lớp truy cập dữ liệu**. Mục tiêu của module là tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Nguyên tắc chính: **mỗi lớp có một trách nhiệm, ý định người dùng đi vào qua phương thức rõ nghĩa, dữ liệu và trạng thái đi ra qua Observable chỉ đọc**. Đây là một cách tổ chức phù hợp với ứng dụng có nhiều trạng thái và nguồn bất đồng bộ; không phải mọi màn hình nhỏ đều bắt buộc có đủ ba lớp.

Các ví dụ dùng Angular standalone, TypeScript `strict` và RxJS 7. Các tệp được chú thích trong code chỉ là **cách tách mã minh họa**, không phải yêu cầu tạo tệp phụ trong bài thực hành. Khi chạy trong ứng dụng thật, hãy cấu hình `provideHttpClient()` và các thành phần Angular được sử dụng.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Trình bày vai trò của component, facade/service và data-access service trong một luồng Angular có HTTP.
2. Phân biệt tạo `Observable`, thực hiện `subscribe()`, hủy `Subscription` và chia sẻ một upstream giữa nhiều subscriber.
3. Viết API service trả `Observable<T>` lạnh, nhận tham số truy vấn, kiểm tra dữ liệu từ backend mà không subscribe nội bộ.
4. Viết facade có trạng thái `idle/loading/success/failure`, hỗ trợ tải lại, hủy request cũ và tiếp tục sau một lần HTTP thất bại.
5. Đưa Observable vào template bằng `AsyncPipe` hoặc sang Signals bằng `toSignal` với vòng đời rõ ràng.
6. Chọn phạm vi provider theo quyền sở hữu trạng thái, thay vì mặc định mọi service đều là singleton toàn ứng dụng.
7. Đánh giá khi nào giữ facade, khi nào dùng NgRx, và khi nào thêm cache/multicast.
8. Kiểm thử riêng lớp dữ liệu, luồng trạng thái và số lần gọi HTTP.

## 2. Kiến trúc dòng dữ liệu một chiều

Một cách hình dung:

```mermaid
flowchart TB
  U[Người dùng nhập / Tải lại] --> C[Component: biểu mẫu và giao diện]
  C -->|setCriteria / reload| F[Facade: điều phối RxJS và state]
  F -->|search(criteria)| A[API service: HTTP và xác thực response]
  A --> H[Backend]
  H -->|JSON hoặc lỗi| A
  A -->|Observable dữ liệu có kiểu| F
  F -->|Observable trạng thái| C
  C -->|AsyncPipe / toSignal| V[Template]
```

| Lớp | Sở hữu điều gì? | Không nên gánh điều gì? |
|---|---|---|
| **Component** | Input/form, sự kiện click, trình bày và vòng đời view | Cấu trúc URL API, retry HTTP phức tạp, phối hợp nhiều request cạnh tranh |
| **Facade/service ứng dụng** | Điều kiện hiện tại, lệnh thực thi, chuyển pha, `switchMap`, quy tắc lỗi và chia sẻ state | DOM, CSS, chi tiết giao thức HTTP không liên quan nghiệp vụ |
| **API service / repository** | Endpoint, query params, DTO, kiểm tra response, trả Observable cho caller | Chọn UI hiện loading hay failure, tự sửa state của component |

Theo chiều **ý định**, component gửi lệnh xuống facade; facade quyết định có cần API hay không. Theo chiều **dữ liệu**, API phát kết quả/lỗi; facade biến thành một **hợp đồng trạng thái** mà component có thể đọc. Điều này giúp thay backend mà ít sửa UI, hoặc thay component mà không viết lại quy tắc xử lý request.

Một component chỉ tải một tài nguyên và không có trạng thái phức tạp có thể inject API service rồi khai báo một `readonly data$`; tách facade trở nên có ích khi có lọc, chuyển nguồn, retry, tải lại, nhiều view hoặc workflow cần test độc lập.

## 3. Quyền sở hữu Observable và Subscription

Định nghĩa một Observable **chưa nhất thiết là thực thi nguồn**. Với Observable lạnh từ `HttpClient`, việc subscribe thường mới khởi tạo request; hai subscription độc lập thường thực hiện hai request.

```ts
import { defer, of } from 'rxjs';

let executions = 0;
const cold$ = defer(() => {
  executions++;
  return of('ready');
});

console.log(executions); // 0: chưa subscribe.

const a = cold$.subscribe(console.log);
const b = cold$.subscribe(console.log);
console.log(executions); // 2: hai lần thực thi nguồn.

a.unsubscribe();
b.unsubscribe();
```

`of('ready')` hoàn tất đồng bộ; gọi `unsubscribe()` sau khi hoàn tất không có tác dụng thêm. Với luồng dài hạn như `valueChanges` hoặc WebSocket, subscription có thể tồn tại cho đến khi bị hủy hoặc nguồn kết thúc.

Sơ đồ trách nhiệm:

| Hành động | Đơn vị chịu trách nhiệm |
|---|---|
| Khai báo pipeline HTTP | API service |
| Quyết định request nào còn phù hợp | Facade, thông qua `switchMap` hoặc toán tử khác |
| Tạo subscription khi view cần kết quả | `AsyncPipe` hoặc `toSignal` |
| Dọn subscription khi view bị hủy | Angular view/injection context; hoặc `takeUntilDestroyed` cho subscription thủ công |
| Cho nhiều người đọc dùng chung upstream | Một Observable multicast được tạo ở scope phù hợp |
| Gửi lệnh mới từ người dùng | Component gọi facade method, không gọi `next` trên Subject công khai |

Tên biến kết thúc bằng `$` là **quy ước** dành cho Observable, không phải kỹ thuật chia sẻ request. Dù hai nơi đọc cùng `data$`, nếu đây là nguồn HTTP lạnh chưa multicast thì mỗi subscription vẫn có thể gửi request riêng.

## 4. Kiểu dữ liệu: phân biệt điều kiện, kết quả và trạng thái UI

Ta dùng một ví dụ tìm kiếm tin cho thuê:

```ts
// listing.models.ts
export interface Listing {
  readonly id: string;
  readonly title: string;
  readonly pricePerDayVnd: number;
}

export interface SearchCriteria {
  readonly keyword: string;
  readonly cityId: string | null;
}

export type SearchView =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly criteria: SearchCriteria }
  | {
      readonly kind: 'success';
      readonly criteria: SearchCriteria;
      readonly items: readonly Listing[];
    }
  | {
      readonly kind: 'failure';
      readonly criteria: SearchCriteria;
      readonly message: string;
    };
```

`SearchCriteria` biểu thị **người dùng muốn truy vấn gì**; `SearchView` biểu thị **lần truy vấn hiện tại đang ở pha nào**. `success` với `items: []` là thành công không có kết quả, khác với `failure`. Union có trường phân biệt `kind` giúp template chỉ đọc `items` ở nhánh `success`, hoặc `message` ở nhánh `failure`.

Chuẩn hóa từ khóa và so sánh điều kiện có thể dùng lại giữa các lớp:

```ts
export function normalizeCriteria(value: SearchCriteria): SearchCriteria {
  return {
    keyword: value.keyword.trim().replace(/\s+/g, ' '),
    cityId: value.cityId,
  };
}

export function sameCriteria(
  previous: SearchCriteria,
  current: SearchCriteria,
): boolean {
  return previous.keyword === current.keyword
    && previous.cityId === current.cityId;
}
```

`distinctUntilChanged(sameCriteria)` bỏ **điều kiện tương đương liên tiếp**; nó không ngăn lượt tải lại chủ động với cùng điều kiện, cũng không loại các điều kiện từng xuất hiện từ lâu trước đó. Nếu request còn phụ thuộc `sortBy`, `page` hoặc giá tối thiểu, comparator phải bao gồm các trường này.

## 5. Data-access service: chỉ trả Observable, không subscribe

API service biết URL, `HttpParams` và hợp đồng response. Nó không cần biết template hiển thị gì khi lỗi. Dữ liệu mạng không đáng tin cậy nên ví dụ lấy `unknown` và kiểm tra trước khi đưa vào domain.

```ts
// listing-api.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable, map } from 'rxjs';

function isListing(value: unknown): value is Listing {
  if (typeof value !== 'object' || value === null) {
    return false;
  }

  const item = value as Record<string, unknown>;
  const price = item['pricePerDayVnd'];
  return typeof item['id'] === 'string'
    && typeof item['title'] === 'string'
    && typeof price === 'number'
    && Number.isFinite(price);
}

function parseListings(input: unknown): readonly Listing[] {
  if (!Array.isArray(input)) {
    throw new Error('Response không phải danh sách');
  }

  const rows: unknown[] = input;
  if (!rows.every(isListing)) {
    throw new Error('Response chứa tin không hợp lệ');
  }
  return rows;
}

@Injectable({ providedIn: 'root' })
export class ListingApiService {
  private readonly http = inject(HttpClient);

  search(criteria: SearchCriteria): Observable<readonly Listing[]> {
    let params = new HttpParams().set('q', criteria.keyword);
    if (criteria.cityId !== null) {
      params = params.set('cityId', criteria.cityId);
    }

    return this.http.get<unknown>('/api/listings', { params }).pipe(
      map(parseListings),
    );
  }
}
```

Các điểm quan trọng:

1. `search()` **trả về** `Observable<readonly Listing[]>`. Caller mới quyết định subscribe, hủy, retry hoặc phối hợp với các nguồn khác.
2. `HttpParams` là bất biến; `set` trả một instance mới, nên phải gán lại biến `params`.
3. `get<unknown>` nhắc rằng `get<Listing[]>()` chỉ khai báo kiểu TypeScript, **không tự validate JSON runtime**. Hàm parse có thể ném lỗi; lỗi này đi qua kênh `error` của Observable.
4. Lớp dữ liệu không tự `catchError(() => of([]))` cho mọi lỗi, bởi điều đó biến một lỗi backend thành “tìm thành công nhưng không có tin”.
5. Không đặt trạng thái `loading` của component vào đây: trạng thái ấy thuộc về **một lượt xử lý** ở lớp ứng dụng, không phải giao thức HTTP.

Không phải lúc nào cũng cần tự viết validator như trên: ứng dụng có thể dùng schema validation phù hợp. Ý nghĩa kiến trúc vẫn là API layer chịu trách nhiệm kiểm tra dữ liệu ở ranh giới bên ngoài.

### Không tự dựng cache mỗi lần gọi method

```ts
const first$ = api.search({ keyword: 'xe', cityId: null });
const second$ = api.search({ keyword: 'xe', cityId: null });

// first$ và second$ là hai Observable riêng.
// Mỗi nơi subscribe có thể tạo request HTTP khác nhau.
```

Nếu có hai component cần cùng một kết quả, không nên nghĩ rằng thêm `shareReplay` **trong mỗi lần gọi `search()`** tự tạo cache chung: mỗi lời gọi vẫn là một pipeline/bộ đệm mới. Ví dụ tiếp theo tạo **một instance `state$` dùng chung** ở facade.

## 6. Facade: đầu vào là điều kiện và lệnh, đầu ra là trạng thái

Facade nhận sự kiện UI, quản lý điều kiện hiện tại và kết hợp với API service. Ở đây `BehaviorSubject` giữ **điều kiện**, `Subject<void>` nhận **lệnh tải lại**, còn `state$` là Observable chỉ đọc dẫn xuất từ chúng.

```ts
// listing-search.facade.ts
import { Injectable, inject } from '@angular/core';
import {
  BehaviorSubject, Observable, Subject, catchError, concat,
  distinctUntilChanged, map, merge, of, shareReplay,
  switchMap, withLatestFrom,
} from 'rxjs';

@Injectable()
export class ListingSearchFacade {
  private readonly api = inject(ListingApiService);

  private readonly criteriaSubject = new BehaviorSubject<SearchCriteria>({
    keyword: '',
    cityId: null,
  });
  private readonly reloadCommands = new Subject<void>();

  private readonly normalizedCriteria$: Observable<SearchCriteria> =
    this.criteriaSubject.pipe(
      map(normalizeCriteria),
      distinctUntilChanged(sameCriteria),
      shareReplay({ bufferSize: 1, refCount: true }),
    );

  private readonly requests$: Observable<SearchCriteria> = merge(
    this.normalizedCriteria$,
    this.reloadCommands.pipe(
      withLatestFrom(this.normalizedCriteria$),
      map(([, criteria]) => criteria),
    ),
  );

  readonly state$: Observable<SearchView> = this.requests$.pipe(
    switchMap(criteria => {
      if (criteria.keyword === '') {
        return of<SearchView>({ kind: 'idle' });
      }

      const response$: Observable<SearchView> = this.api.search(criteria).pipe(
        map((items): SearchView => ({
          kind: 'success',
          criteria,
          items,
        })),
        catchError(() => of<SearchView>({
          kind: 'failure',
          criteria,
          message: 'Không thể tải tin. Vui lòng thử lại.',
        })),
      );

      return concat(
        of<SearchView>({ kind: 'loading', criteria }),
        response$,
      );
    }),
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  setCriteria(criteria: SearchCriteria): void {
    this.criteriaSubject.next(criteria);
  }

  reload(): void {
    this.reloadCommands.next();
  }
}
```

Trình tự:

1. Người đầu tiên subscribe `state$` làm kết nối pipeline; `BehaviorSubject` phát điều kiện ban đầu, dẫn tới `idle`.
2. `setCriteria(...)` phát điều kiện mới; `map(normalizeCriteria)` và `distinctUntilChanged` bỏ những thay đổi không có ý nghĩa cho request.
3. Với từ khóa khác rỗng, `switchMap` hủy subscription HTTP cũ nếu còn chạy; `concat` phát `loading` rồi theo dõi HTTP.
4. Kết quả hợp lệ phát `success`. Nếu lỗi HTTP hoặc parse response, `catchError` **nằm trong inner** nên phát `failure` mà không làm outer ngừng lắng nghe.
5. `reload()` là một **lệnh mới**, không phải thay đổi điều kiện: nó phát qua `merge` và được phép tải lại dù điều kiện không đổi.
6. `shareReplay` cuối pipeline cho nhiều subscriber của **cùng `state$`** dùng chung upstream và nhận trạng thái mới nhất.

`withLatestFrom` cần luồng điều kiện đã phát. Khi một subscriber kết nối `state$`, nhánh đầu của `merge` đăng ký vào `normalizedCriteria$` trước nhánh reload, nhận giá trị đồng bộ từ `BehaviorSubject`; nhánh reload sau đó dùng snapshot đã có. `normalizedCriteria$` cũng được chia sẻ để hai nhánh không tạo logic nguồn riêng biệt.

Nếu gọi `reload()` lúc **không có subscriber** vào `state$`, `Subject` thông thường không lưu lệnh. Khi có subscriber mới, giá trị hiện tại từ `BehaviorSubject` vẫn được phát, và một tìm kiếm sẽ được khởi tạo nếu từ khóa khác rỗng. Đó là chính sách phù hợp cho nút “Tải lại” khi view đang hoạt động, không phải hàng đợi lệnh offline.

**Vị trí bắt lỗi là thiết yếu:** nếu `catchError` ở ngoài `switchMap` và trả một Observable fallback hữu hạn, lỗi đầu tiên có thể làm toàn bộ pipeline hoàn tất. Đặt trong từng request giúp thao tác sau tiếp tục. **Chính sách hủy** của `switchMap` phù hợp với truy vấn chỉ cần kết quả mới nhất; không tự áp dụng cho thao tác ghi bắt buộc hoàn tất.

## 7. Component: sở hữu form và hiển thị, không sở hữu HTTP

Component nhận input và thao tác click. Nó có thể có **một subscription có chủ đích** chuyển giá trị Reactive Form vào facade; `takeUntilDestroyed` dọn subscription ấy khi component bị phá hủy. Kết quả được template theo dõi qua `AsyncPipe`.

```ts
// listing-search.component.ts
import { AsyncPipe } from '@angular/common';
import { Component, DestroyRef, inject } from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { map, startWith } from 'rxjs';

@Component({
  selector: 'app-listing-search',
  standalone: true,
  imports: [AsyncPipe, ReactiveFormsModule],
  providers: [ListingSearchFacade],
  templateUrl: './listing-search.component.html',
})
export class ListingSearchComponent {
  private readonly destroyRef = inject(DestroyRef);
  readonly facade = inject(ListingSearchFacade);

  readonly filters = new FormGroup({
    keyword: new FormControl('', { nonNullable: true }),
    cityId: new FormControl<string | null>(null),
  });

  readonly state$ = this.facade.state$;

  constructor() {
    this.filters.valueChanges.pipe(
      startWith(this.filters.getRawValue()),
      map((): SearchCriteria => this.filters.getRawValue()),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(criteria => this.facade.setCriteria(criteria));
  }

  reload(): void {
    this.facade.reload();
  }
}
```

Ở đây `map(() => this.filters.getRawValue())` luôn lấy đủ hai trường, kể cả khi kiểu `valueChanges` của FormGroup có thuộc tính optional. Nếu ứng dụng cần loại controls đã bị disabled khỏi yêu cầu, nên quy định rõ thay vì dùng `getRawValue`. `takeUntilDestroyed(this.destroyRef)` có tham số vì subscription được tạo trong constructor; viết rõ `DestroyRef` cũng giúp hiểu vòng đời.

Thuộc tính `readonly state$` luôn là **cùng một instance Observable** qua các lần change detection. Nếu mỗi lần template gọi một getter tạo `this.facade.state$.pipe(...)` mới, `AsyncPipe` có thể unsubscribe/resubscribe do đầu vào đổi tham chiếu.

```html
<!-- listing-search.component.html -->
<form [formGroup]="filters">
  <label for="keyword">Từ khóa</label>
  <input id="keyword" type="search" formControlName="keyword" />

  <label for="cityId">Khu vực</label>
  <select id="cityId" formControlName="cityId">
    <option [ngValue]="null">Tất cả</option>
    <option value="HCM">TP. Hồ Chí Minh</option>
    <option value="HN">Hà Nội</option>
  </select>

  <button type="button" (click)="reload()">Tải lại</button>
</form>

@if (state$ | async; as state) {
  @if (state.kind === 'idle') {
    <p>Nhập từ khóa để bắt đầu.</p>
  } @else if (state.kind === 'loading') {
    <p role="status">Đang tìm: {{ state.criteria.keyword }}</p>
  } @else if (state.kind === 'failure') {
    <p role="alert">{{ state.message }}</p>
  } @else if (state.kind === 'success') {
    @if (state.items.length === 0) {
      <p>Không có tin phù hợp.</p>
    } @else {
      @for (item of state.items; track item.id) {
        <article>
          <h3>{{ item.title }}</h3>
          <p>{{ item.pricePerDayVnd }} VND/ngày</p>
        </article>
      }
    }
  }
}
```

`AsyncPipe` tạo/dọn subscription theo vòng đời view. Một lần dùng `@if (state$ | async; as state)` rồi tái sử dụng `state` cũng tránh tạo thêm các `AsyncPipe` độc lập trong cùng template. Component không biết URL, không cần gọi `HttpClient` và không cần tự xử lý lỗi HTTP.

**Phạm vi DI:** `providers: [ListingSearchFacade]` tạo facade riêng cho mỗi instance màn hình, để bộ lọc của hai trang độc lập không bị dùng chung. `ListingApiService` vẫn là service root **không giữ form state**. Nếu cần dùng chung state giữa nhiều component trong một route, đặt facade ở provider chung phù hợp thay vì mỗi component tạo một instance.

## 8. Giới hạn về thời gian, hủy request và lệnh người dùng

Ví dụ trên cập nhật điều kiện ngay khi `FormGroup.valueChanges` phát. Nếu thêm `debounceTime(300)` **trước** khi gọi `setCriteria`, `switchMap` chỉ biết truy vấn mới **sau khi debounce kết thúc**. Trong khoảng chờ, request cũ có thể trả về và được hiển thị.

Nếu UX yêu cầu **ngắt request cũ ngay khi người dùng gõ nhưng chỉ bắt đầu request mới sau một khoảng im lặng**, hãy để outer `switchMap` nhìn thấy điều kiện mới trước timer; có thể đưa `timer(300)` vào inner. Đây là thay đổi về chính sách thời gian, không chỉ tối ưu hiệu năng.

Khi query trở thành chuỗi rỗng, luồng vẫn phải chuyển `criteria` vào `switchMap` để phát `idle` và ngắt request cũ. Không `filter` bỏ chuỗi rỗng trước khi chuyển nguồn, nếu muốn việc xóa ô tìm kiếm hủy tác vụ đang chạy.

Lệnh `reload()` cũng phải được xử lý **ngay cả khi cùng query**. Nếu nối nó trở lại dòng điều kiện rồi đặt `distinctUntilChanged` sau `merge`, lượt tải lại có thể bị lọc. Tách **giá trị điều kiện** khỏi **lệnh thực thi** là lựa chọn an toàn hơn.

## 9. Chia sẻ Observable không giống với cache vĩnh viễn

Có hai yêu cầu khác nhau:

- **Giữ cùng danh tính Observable** để `AsyncPipe` không liên tục đổi subscription theo mỗi lần render.
- **Chia sẻ thực thi nguồn** giữa nhiều subscriber để tránh tạo nhiều HTTP request.

```ts
const source$ = http.get<readonly Listing[]>('/api/listings');
// Hai subscriber vào nguồn HTTP lạnh có thể tạo hai request.

const shared$ = source$.pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
// Nhiều subscriber của CÙNG shared$ có thể dùng chung nguồn.
```

`http` ở đây là một `HttpClient` đã inject, còn `shareReplay` được import từ `rxjs`. Nếu `shared$` được tạo trong getter mà getter chạy nhiều lần, mỗi lần lại có một bộ cache riêng, nên không giải quyết được vấn đề.

Với `shareReplay({ bufferSize: 1, refCount: true })`, upstream đang chạy có thể bị unsubscribe khi subscriber cuối rời đi. Với HTTP chưa hoàn tất, request phía client thường bị hủy. Sau khi HTTP hoàn tất thành công, `shareReplay` thường **giữ kết quả đã cache** cho subscriber đến muộn; `refCount: true` không tự đặt TTL hoặc vô hiệu hóa cache khi dữ liệu trên máy chủ đổi.

Ở facade ví dụ, `state$` là luồng dài hạn từ `BehaviorSubject`; sau khi mọi view unsubscribe, kết nối upstream có thể được dựng lại khi có view mới. Chính sách này không thay thế một kho dữ liệu lâu dài, cũng không tự bảo đảm cache đúng phạm vi user/session.

Kết quả chia sẻ phải có phạm vi và chính sách làm mới được xác định rõ.

## 10. Phạm vi Dependency Injection quyết định phạm vi state

`@Injectable({ providedIn: 'root' })` thường cung cấp một instance ở root injector, nhưng `providers` ở component hoặc route có thể tạo instance trong injector riêng. Service không mặc nhiên là “singleton toàn hệ thống” chỉ vì có decorator `@Injectable`.

| Nơi cung cấp | Vòng đời/phạm vi điển hình | Ví dụ |
|---|---|---|
| Root injector | Dùng chung trong ứng dụng | API client stateless, tiện ích HTTP |
| `providers` của component | Mỗi instance host có một instance riêng, có thể chia sẻ cho cây con | Facade sở hữu bộ lọc của một màn hình |
| Provider của route | Scope theo route injector và cấu hình router | State của một tính năng gồm nhiều màn hình con |
| NgRx Store/feature state | Theo phạm vi Store, action và feature đã cấu hình | Dữ liệu nghiệp vụ nhiều trang cùng cần |

Nếu để `ListingSearchFacade` chứa `BehaviorSubject<SearchCriteria>` ở root, màn hình A thay bộ lọc có thể khiến màn hình B nhìn thấy bộ lọc đó, dù hai màn hình độc lập. Ngược lại, nếu cả bảng kết quả và thẻ thống kê tự khai báo `providers: [ListingSearchFacade]`, mỗi component có một state riêng và có thể gửi hai request.

Một số câu hỏi trước khi chọn provider:

1. Bộ lọc và kết quả này thuộc **một view**, **một route**, hay **nhiều tính năng**?
2. Người dùng quay lại trang có cần giữ state hay phải tải mới?
3. Có cần chia sẻ cache giữa hai vị trí không? Nếu có, cache làm mới theo nút bấm, thời gian, thay đổi dữ liệu hay sự kiện gì?
4. Dữ liệu có phụ thuộc tài khoản, quyền hoặc tenant không? Khi logout/đổi tài khoản có phải xóa cache và hủy request?
5. Một người dùng có thể mở hai instance cùng component với bộ lọc khác nhau không?

**Không chia sẻ state theo thói quen.** Một API service stateless có thể nằm ở root; facade có state theo người dùng, route hoặc view cần được đặt ở đúng quyền sở hữu. Thay đổi phạm vi có thể làm thay đổi số request, thời điểm hủy subscription và khả năng giữ dữ liệu khi điều hướng.

## 11. Tích hợp Signals mà không tạo thêm subscription vô thức

Angular Signals thích hợp để đọc trạng thái đồng bộ trong template và tính dữ liệu dẫn xuất với `computed`. RxJS vẫn đặc biệt phù hợp để xử lý luồng thời gian, hủy request cũ, retry và nhiều nguồn bất đồng bộ.

Nếu muốn chuyển `facade.state$` thành Signal, sử dụng `toSignal` **một lần** trong injection context:

```ts
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-listing-search-signal',
  standalone: true,
  providers: [ListingSearchFacade],
  template: '<p>{{ state().kind }}</p>',
})
export class ListingSearchSignalComponent {
  private readonly facade = inject(ListingSearchFacade);
  private readonly initialState: SearchView = { kind: 'idle' };

  readonly state = toSignal(this.facade.state$, {
    initialValue: this.initialState,
  });
}
```

`toSignal` tạo subscription ngay khi được gọi và mặc định gắn với vòng đời injection context. `state()` chỉ đọc snapshot của Signal; mỗi lần render không tạo thêm subscription. `initialValue` giúp Signal có một trạng thái hợp lệ trước khi nhận emission đầu tiên.

Không đặt `toSignal(...)` trong getter hoặc trong hàm chạy theo change detection: mỗi lần gọi có thể tạo subscription mới và thậm chí gặp lỗi do thiếu injection context. `requireSync: true` chỉ phù hợp khi nguồn bảo đảm phát đồng bộ khi subscribe; không giả định HTTP đáp ứng điều đó.

Nếu đầu vào là Signal (ví dụ Signal input hoặc state từ một component), `toObservable(signal)` đưa các thay đổi đã ổn định thành một Observable để dùng `switchMap`. Bridge này cũng nên tạo một lần. **Không dùng bridge Signal như hàng đợi bắt buộc ghi nhận mọi lệnh riêng biệt**, vì nhiều cập nhật đồng bộ có thể được gộp vào một giá trị ổn định; những lệnh cần xử lý từng lần nên đi qua một nguồn sự kiện có nghĩa tương ứng.

Ví dụ state đồng bộ thuần với Signal:

```ts
import { computed, signal } from '@angular/core';

const listings = signal<readonly Listing[]>([]);
const visibleCount = computed(() => listings().length);
```

`computed` là phép tính dẫn xuất; không phải nơi thích hợp để `subscribe()` HTTP. Nếu tác vụ HTTP được bắt đầu **trước** khi kết quả đi vào Signal, chỉ dùng equality của Signal không thể hủy request đã gửi.

## 12. Khi nào nên dùng NgRx thay cho facade cục bộ?

Facade là một **ranh giới giao tiếp**, không nhất thiết phải là nơi lưu state cuối cùng. Với tính năng lớn, facade có thể bọc NgRx selectors/actions; còn logic nghiệp vụ và side effect được tổ chức trong Store.

| Nhu cầu | Facade với RxJS | NgRx Store và Effects |
|---|---|---|
| Bộ lọc và dữ liệu của một màn hình | Thường gọn và đủ dùng | Có thể quá nặng nếu state đơn giản |
| Nhiều trang cùng phụ thuộc một nguồn sự thật | Có thể làm được nếu scope/store được quản lý rõ | Hữu ích khi cần action/reducer/selector chung |
| Trạng thái cần lịch sử chuyển pha, công cụ debug, quy ước nhóm lớn | Phải tự đặt quy ước | Action và reducer giúp tổ chức nhất quán |
| Tác vụ bất đồng bộ | `switchMap`/`mergeMap` trong facade | Các toán tử tương tự trong Effect |
| Presentation | `state$` hoặc `toSignal` | `store.select(...)` hoặc `store.selectSignal(...)` |

Trong NgRx, component nên **dispatch action** hoặc gọi một facade bọc action, còn Effect gọi API và reducer quyết định state. Một Effect tìm kiếm rút gọn:

```ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, map, of, switchMap } from 'rxjs';

@Injectable()
export class ListingEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(ListingApiService);

  readonly load$ = createEffect(() => this.actions$.pipe(
    ofType(ListingActions.requested),
    switchMap(({ criteria }) => this.api.search(criteria).pipe(
      map(items => ListingActions.succeeded({ criteria, items })),
      catchError(() => of(ListingActions.failed({
        criteria,
        message: 'Không thể tải dữ liệu',
      }))),
    )),
  ));
}
```

`ListingActions` là một nhóm action của ứng dụng: `requested` mang `SearchCriteria`, `succeeded` mang điều kiện và danh sách, `failed` mang điều kiện và thông điệp. Effect được đăng ký theo cấu hình `provideEffects` hoặc `EffectsModule`. `catchError` nằm trong inner vì lỗi của một HTTP không nên làm luồng action kết thúc.

NgRx không tự làm cho mọi lần gọi HTTP giống nhau thành cùng một request. Nếu hai Effect hoặc hai tác vụ cùng gọi data service, chúng vẫn có thể tạo request riêng. Tương tự, không cần bọc **mọi selector** bằng `shareReplay`; selector và Store đã có các cơ chế riêng để cung cấp state/memoization.

Trong hệ thống hỗn hợp, nên quy định **một nguồn sự thật cho mỗi loại state**. Đừng vừa lưu `items` vào `BehaviorSubject` của facade vừa lưu một bản khác trong NgRx và đồng bộ thủ công hai chiều mà không có quy tắc rõ ràng.

## 13. Anti-pattern: chỗ nào không nên đặt tác dụng phụ?

### API service tự subscribe rồi trả một mảng

```ts
// Sai với HTTP bất đồng bộ:
getListings(): readonly Listing[] {
  let items: readonly Listing[] = [];
  this.http.get<readonly Listing[]>('/api/listings')
    .subscribe(value => { items = value; });
  return items; // Thường trả [] trước khi HTTP phản hồi.
}
```

Hàm trên che giấu bản chất bất đồng bộ và làm caller không thể chủ động hủy/retry. Hợp đồng phù hợp là `Observable<readonly Listing[]>` hoặc một abstraction async khác, không phải giá trị giả chờ callback điền vào.

### Getter hoặc hàm render tạo Observable mới

```ts
// Có thể làm AsyncPipe liên tục thay subscription:
get state$(): Observable<SearchView> {
  return this.facade.state$.pipe(
    map(state => state),
  );
}
```

Mỗi lượt getter chạy lại tạo wrapper Observable khác tham chiếu. `AsyncPipe` unsubscribe nguồn cũ và subscribe nguồn mới nếu input đổi. Không phải từ khóa `get` gây lỗi: getter chỉ **trả cùng tham chiếu đã lưu** và không có side effect thì thường an toàn. Tuy nhiên, một `readonly state$ = this.facade.state$` dễ hiểu và dễ kiểm thử hơn.

### Component tự subscribe cho mỗi sự kiện tìm kiếm

```ts
search(query: string): void {
  this.http.get<readonly Listing[]>('/api/listings', {
    params: { q: query },
  }).subscribe(items => {
    this.items = items;
  });
}
```

Người dùng gọi `search('xe')` rồi `search('máy')`; request `'xe'` có thể trả muộn hơn và ghi đè `'máy'`. Một subscription được dọn khi component hủy **không tự ngắt request cũ ngay khi query đổi**. Với “chỉ kết quả mới nhất”, hãy tạo một luồng query ổn định và dùng `switchMap` ở tầng điều phối.

### Bỏ mất tín hiệu reset hoặc lệnh retry

```ts
// Không ổn nếu cần xóa query để hủy HTTP cũ:
const filtered$ = query$.pipe(
  filter(query => query !== ''),
  switchMap(query => api.search({ keyword: query, cityId: null })),
);
```

Nếu query rỗng không tới `switchMap`, request cũ vẫn có thể phản hồi; UI không chuyển về `idle`. Tương tự, đặt `distinctUntilChanged` **sau khi đã trộn lệnh reload và giá trị query** sẽ có nguy cơ lọc mất lệnh “Tải lại” cùng điều kiện.

### Dùng sai toán tử cho thao tác ghi

`switchMap` hủy subscription inner cũ; `HttpClient` thường hủy request phía client khi chưa hoàn tất, nhưng **không bảo đảm backend hoàn tác**. Không mặc định dùng `switchMap` cho gửi đơn thuê, thanh toán hoặc lưu dữ liệu phải hoàn tất. Chọn `concatMap` nếu cần đúng thứ tự, `mergeMap` nếu các tác vụ độc lập có thể song song, hoặc `exhaustMap` để bỏ lần nhấn lặp trong lúc một lượt đang chạy.

## 14. Kiểm thử riêng API service bằng `HttpTestingController`

API service có thể test mà không cần component. `HttpTestingController` cho phép kiểm tra URL, tham số, phương thức HTTP và payload giả lập.

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('ListingApiService', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        ListingApiService,
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('tạo request đúng và nhận danh sách đã kiểm tra', () => {
    const service = TestBed.inject(ListingApiService);
    const http = TestBed.inject(HttpTestingController);
    const results: (readonly Listing[])[] = [];

    service.search({ keyword: 'xe đạp', cityId: 'HCM' })
      .subscribe(items => results.push(items));

    const request = http.expectOne(req =>
      req.url === '/api/listings'
        && req.params.get('q') === 'xe đạp'
        && req.params.get('cityId') === 'HCM',
    );
    expect(request.request.method).toBe('GET');

    request.flush([{
      id: 'L-1', title: 'Xe đạp địa hình', pricePerDayVnd: 90000,
    }]);

    expect(results).toEqual([[
      { id: 'L-1', title: 'Xe đạp địa hình', pricePerDayVnd: 90000 },
    ]]);
    http.verify();
  });

  it('phát lỗi cho HTTP 200 nhưng response sai schema', () => {
    const service = TestBed.inject(ListingApiService);
    const http = TestBed.inject(HttpTestingController);
    let failed = false;

    service.search({ keyword: 'máy ảnh', cityId: null }).subscribe({
      error: () => { failed = true; },
    });

    const request = http.expectOne(req =>
      req.url === '/api/listings'
        && req.params.get('q') === 'máy ảnh'
        && !req.params.has('cityId'),
    );
    request.flush([{
      id: 'L-2', title: 'Máy ảnh', pricePerDayVnd: 'không rõ',
    }]);

    expect(failed).toBeTrue();
    http.verify();
  });
});
```

Test thứ hai xác minh API service không xem lời khai `get<unknown>` là đủ để tin vào cấu trúc JSON. Sau khi schema validation phát lỗi, **facade** mới quyết định hiển thị `failure`; đó là ranh giới giữa dữ liệu và trạng thái ứng dụng.

## 15. Kiểm thử facade: dùng chung HTTP, hủy cũ, lỗi rồi tải lại

Facade có thể được test độc lập với template, vì giao diện chỉ làm việc với `setCriteria`, `reload` và `state$`.

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('ListingSearchFacade', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        ListingSearchFacade,
        ListingApiService,
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('hai subscriber dùng chung một request; người đến muộn nhận state', () => {
    const facade = TestBed.inject(ListingSearchFacade);
    const http = TestBed.inject(HttpTestingController);
    const a: SearchView[] = [];
    const b: SearchView[] = [];
    const late: SearchView[] = [];

    facade.setCriteria({ keyword: 'xe đạp', cityId: null });
    const subA = facade.state$.subscribe(value => a.push(value));
    const subB = facade.state$.subscribe(value => b.push(value));

    const request = http.expectOne(req =>
      req.url === '/api/listings'
        && req.params.get('q') === 'xe đạp',
    );
    request.flush([{
      id: 'L-3', title: 'Xe đạp', pricePerDayVnd: 60000,
    }]);

    const subLate = facade.state$.subscribe(value => late.push(value));
    http.expectNone('/api/listings');

    expect(a[a.length - 1].kind).toBe('success');
    expect(b[b.length - 1]).toEqual(a[a.length - 1]);
    expect(late[0]).toEqual(a[a.length - 1]);

    subA.unsubscribe();
    subB.unsubscribe();
    subLate.unsubscribe();
    http.verify();
  });

  it('hủy request cũ và cho phép tải lại sau lỗi', () => {
    const facade = TestBed.inject(ListingSearchFacade);
    const http = TestBed.inject(HttpTestingController);
    const states: SearchView[] = [];
    const subscription = facade.state$.subscribe(value => states.push(value));

    facade.setCriteria({ keyword: 'xe', cityId: null });
    const oldRequest = http.expectOne(req =>
      req.url === '/api/listings' && req.params.get('q') === 'xe',
    );

    facade.setCriteria({ keyword: 'máy ảnh', cityId: null });
    expect(oldRequest.cancelled).toBeTrue();

    const failed = http.expectOne(req =>
      req.url === '/api/listings' && req.params.get('q') === 'máy ảnh',
    );
    failed.flush(
      { message: 'Tạm thời lỗi' },
      { status: 503, statusText: 'Service Unavailable' },
    );
    expect(states[states.length - 1].kind).toBe('failure');

    facade.reload(); // Cùng điều kiện nhưng đây là lệnh mới.
    const retry = http.expectOne(req =>
      req.url === '/api/listings' && req.params.get('q') === 'máy ảnh',
    );
    retry.flush([]);

    const latest = states[states.length - 1];
    expect(latest.kind).toBe('success');
    if (latest.kind === 'success') {
      expect(latest.items).toEqual([]); // Thành công rỗng khác failure.
    }

    subscription.unsubscribe();
    http.verify({ ignoreCancelled: true });
  });
});
```

Ở test thứ nhất, hai subscriber chồng lấn dùng chung **một instance `state$`**, còn subscriber muộn nhận `success` gần nhất. Ở test thứ hai, một request bị ngắt khi điều kiện mới tới; một HTTP 503 tạo trạng thái `failure`; lệnh reload vẫn tạo request mới và có thể trả `success([])`. Những ca này xác minh đúng trách nhiệm điều phối của facade, không cần render HTML.

Nếu cần kiểm tra chính xác thời điểm unsubscribe, dùng `TestScheduler` và marble test:

```ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

const scheduler = new TestScheduler((actual, expected) => {
  expect(actual).toEqual(expected);
});

scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
  const input = hot('-a--b------|', { a: 'A', b: 'B' });
  const a$ = cold('------x|', { x: 'old' });
  const b$ = cold('--y|', { y: 'new' });

  const output = input.pipe(
    switchMap(id => id === 'A' ? a$ : b$),
  );

  expectObservable(output).toBe('------y----|', { y: 'new' });
  expectSubscriptions(a$.subscriptions).toBe('-^--!');
  expectSubscriptions(b$.subscriptions).toBe('----^--!');
});
```

Marble test này chứng minh inner A bị unsubscribe ở thời điểm B xuất hiện và chỉ giá trị `new` đi ra. Trong Angular, có thể kiểm tra cùng ý nghĩa bằng `HttpTestingController` và cờ `cancelled` của request cũ.

## 16. Chẩn đoán khi luồng bị lặp hoặc trạng thái không nhất quán

| Dấu hiệu | Câu hỏi cần hỏi | Kiểm tra/sửa |
|---|---|---|
| Một lần nhập sinh nhiều HTTP | Có nhiều subscriber vào nguồn lạnh hoặc nhiều facade instance không? | Test số HTTP với `expectOne`; chọn scope đúng và chia sẻ instance |
| HTTP lặp theo change detection | Getter hoặc method template có dựng Observable mới không? | Giữ pipeline trong thuộc tính `readonly` |
| Lỗi một lần rồi nhập tiếp không có request | `catchError` có nằm ngoài `switchMap` không? | Chuyển vào inner; test lỗi A rồi thành công B |
| Đổi query nhưng nhận dữ liệu cũ | Có request độc lập tự subscribe ngoài `switchMap` không? | Gom điều phối vào một nguồn query |
| Nhấn Tải lại nhưng không có gì xảy ra | Lệnh có bị comparator điều kiện lọc mất không? | Tách `Subject<void>` của lệnh |
| View bị hủy nhưng WebSocket/timer còn chạy | Ai sở hữu subscription dài hạn? | Dùng `AsyncPipe`, `toSignal` hoặc `takeUntilDestroyed` |
| Một màn hình đổi filter, màn hình khác tự đổi | Scope provider của facade có rộng quá không? | Đưa facade về component/route phù hợp |
| Subscriber muộn nhận dữ liệu cũ | Cache có chính sách invalidation không? | Refresh theo trigger, user/session và thời hạn |
| Tất cả trạng thái đều được lưu ở nhiều nơi | Có hơn một nguồn sự thật cho cùng state không? | Quy định facade hoặc Store là nơi sở hữu state |

`tap` và `finalize` hữu ích khi chẩn đoán:

```ts
const traced$ = source$.pipe(
  tap(value => console.log('next:', value)),
  finalize(() => console.log('complete, error hoặc unsubscribe')),
);
```

`tap` và `finalize` được import từ `rxjs`, còn `source$` là luồng cần theo dõi. `finalize` chạy cả khi bị unsubscribe, nên không xem nó là dấu hiệu HTTP thành công. Đừng ghi log dữ liệu nhạy cảm như token, thông tin hợp đồng hoặc truy vấn cá nhân một cách vô kiểm soát.

## 17. Bài tập vận dụng

Một trang quản lý **yêu cầu thuê thiết bị** có form `keyword: string` và `status: 'all' | 'pending' | 'approved'`. API trả `GET /api/rental-requests?q=...&status=...` với các bản ghi gồm `id: string`, `deviceName: string`, `status: 'pending' | 'approved'` và `totalVnd: number`.

Hai khu vực **bảng danh sách** và **thẻ tổng số yêu cầu đang chờ** cần cùng dữ liệu. Người dùng có thể đổi bộ lọc, bấm “Tải lại” dù điều kiện không đổi, rời trang rồi quay lại. HTTP có thể thành công rỗng, lỗi hoặc trả kết quả cũ sau khi bộ lọc đã đổi.

**Yêu cầu:**

1. Định nghĩa `RentalRequest`, `RequestCriteria` và union view model `idle/loading/success/failure`. Phân biệt `success([])` và `failure`.
2. Viết `RentalRequestApiService.search(criteria): Observable<readonly RentalRequest[]>` dùng `HttpClient`, tạo query params và kiểm tra runtime response. Không subscribe trong lớp dữ liệu.
3. Viết `RentalRequestsFacade` nhận bộ lọc và lệnh tải lại, dùng `switchMap` để hủy request cũ, `catchError` trong inner và `shareReplay` cho state đầu ra.
4. Đặt provider cho facade nếu bộ lọc chỉ thuộc trang; đặt API service ở đâu để không giữ state UI không liên quan?
5. Viết component Reactive Forms và template dùng `AsyncPipe` đọc cùng state cho bảng và thẻ thống kê, không tạo Observable trong getter.
6. Thêm lệnh “Tải lại” sau lỗi. Bảo đảm một bộ lọc không đổi vẫn có thể gửi request mới qua lệnh.
7. Viết test HTTP chứng minh hai subscriber chồng lấn chỉ có một request; request cũ bị hủy; HTTP lỗi không làm ngừng luồng; subscriber muộn nhận state gần nhất.
8. Nếu dữ liệu phải dùng chung nhiều route, giải thích điều kiện khiến bạn chuyển sang facade theo route hoặc NgRx Store, đồng thời nêu cách invalidation cache khi logout.

**Gợi ý tự đối chiếu:** API service chỉ biết HTTP và dạng dữ liệu; facade sở hữu điều kiện, lệnh, thứ tự request, trạng thái và chính sách lỗi; component sở hữu form, sự kiện và template. `shareReplay` phải nằm trên **cùng Observable instance** mà các view đọc, còn `distinctUntilChanged` chỉ lọc thay đổi điều kiện, không được lọc các lệnh tải lại. Đối với thao tác ghi đơn thuê, cân nhắc chiến lược làm phẳng khác `switchMap` nếu cần bảo đảm không bỏ một lượt xử lý.

## 18. Ghi nhớ

**Tổ chức Observable trong Angular là tổ chức quyền sở hữu dữ liệu, trạng thái và subscription.** API service trả một Observable có kiểu và có thể kiểm tra response; facade điều phối sự kiện, hủy request cũ, xử lý lỗi từng lượt và tạo một Observable trạng thái cho UI; component gửi ý định, hiển thị bằng `AsyncPipe` hoặc `toSignal` và quản lý vòng đời view.

Khi thiết kế, hãy hỏi: **Ai tạo nguồn? Ai subscribe và dọn? Ai quyết định lượt HTTP nào còn hợp lệ? Có cần nhiều người đọc cùng upstream không? State thuộc một component, một route hay toàn ứng dụng?** Trả lời được các câu hỏi đó sẽ giúp đặt đúng `switchMap`, `catchError`, `shareReplay`, Signals hoặc NgRx. Không cần thêm tầng chỉ để đủ mẫu kiến trúc; hãy thêm tầng khi nó làm ranh giới và phép kiểm thử rõ ràng hơn.
