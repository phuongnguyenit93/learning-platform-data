# Loading flag bị cập nhật sai khi yêu cầu cũ bị hủy

Trong một màn hình tìm kiếm Angular, người dùng gõ **"an"**, sau đó đổi nhanh thành **"angular"**. Ứng dụng dùng RxJS `switchMap` để hủy đăng ký request cũ và chỉ lấy kết quả mới nhất. Tuy vậy, spinner biến mất ngay khi request mới vừa bắt đầu, hoặc nút tìm kiếm được bật lại khi vẫn còn HTTP đang chờ. Giao diện hiển thị **`loading = false` dù request hiện hành chưa hoàn tất**.

Đây là một *reactive antipattern*: một cờ Boolean dùng chung bị thay đổi bởi **vòng đời của yêu cầu cũ**, trong khi giao diện cần mô tả **vòng đời của yêu cầu mới nhất**.

Bài thuộc chương **Mẫu và lỗi thường gặp** của module **ANGULAR_REACTIVE_PROGRAMMING**. Ta sẽ phân tích thứ tự thực thi của `tap`, `switchMap` và `finalize`; thiết kế trạng thái `idle/loading/success/error`; kết hợp Angular Signals, RxJS và NgRx; và viết test tái hiện lỗi hủy request trước khi sửa.

## 1. Nhận diện đúng lỗi

Một luồng tìm kiếm thường có các yêu cầu nghiệp vụ:

- Khi **chưa có truy vấn hợp lệ**, màn hình ở trạng thái rảnh (`idle`), không hiển thị spinner.
- Khi **yêu cầu hiện hành** đang chờ, màn hình ở trạng thái `loading`.
- Khi yêu cầu hiện hành trả dữ liệu, màn hình chuyển sang `success` với dữ liệu của **đúng truy vấn đó**.
- Khi yêu cầu hiện hành thất bại, màn hình chuyển sang `error`; người dùng có thể tìm tiếp.
- Khi một truy vấn mới thay thế truy vấn cũ, kết quả và thao tác kết thúc của truy vấn cũ **không được xóa trạng thái của truy vấn mới**.

Bất biến cần kiểm chứng là:

> Đối với luồng **chỉ lấy kết quả mới nhất**, trạng thái loading phải mô tả truy vấn đang được xử lý tại thời điểm quan sát. Việc hủy truy vấn A không được tắt loading của truy vấn B đang chờ.

Ví dụ trục thời gian:

| Thời điểm | Hành động | HTTP còn được quan sát bởi màn hình | Loading mong muốn |
| --- | --- | --- | --- |
| `t0` | Gửi truy vấn A | A | `true` |
| `t1` | Truy vấn B thay thế A | B; A đã bị unsubscribe | `true` |
| `t2` | B nhận response thành công | Không còn request của màn hình | `false` |
| `t3` | Người dùng xóa từ khóa | Không gửi request | `false` |

Điểm dễ nhầm là **"request A được hủy"** không tương đương **"toàn bộ thao tác tìm kiếm đã kết thúc"**. Hai sự kiện thuộc hai phạm vi khác nhau.

## 2. `finalize` chạy khi complete, error **và unsubscribe**

Trong RxJS, `finalize(callback)` đăng ký một callback chạy khi subscription kết thúc: nguồn hoàn tất, nguồn lỗi hoặc subscription bị unsubscribe. Nó **không** có nghĩa hẹp là "HTTP trả response thành công".

Với Angular `HttpClient`, Observable HTTP thường là nguồn *cold*: subscribe kích hoạt request, unsubscribe trước khi có response có thể hủy request từ phía client. Tuy nhiên, server có thể đã nhận và tiếp tục xử lý request; không được hiểu unsubscribe là đảm bảo rollback công việc server.

`switchMap` chỉ giữ **một inner subscription đang hoạt động cho mỗi outer subscription**. Khi có giá trị mới từ nguồn ngoài, nó unsubscribe inner cũ, rồi tạo inner mới. Vì vậy, một `finalize` nằm trong inner cũ sẽ chạy khi có truy vấn mới.

```ts
import { finalize, Subject, switchMap } from 'rxjs';

const queries$ = new Subject<string>();

const subscription = queries$.pipe(
  switchMap(query =>
    api.search(query).pipe(
      finalize(() => console.log('inner ended:', query)),
    ),
  ),
).subscribe();

queries$.next('an');      // Subscribe HTTP cho "an"
queries$.next('angular'); // Unsubscribe "an" -> finalize("an")
                             // Sau do subscribe HTTP "angular"

subscription.unsubscribe();
```

Ở ví dụ, `api` là service cung cấp `search(query: string): Observable<Product[]>`. Khi unsubscribe toàn bộ chuỗi, inner hiện hành cũng được dọn dẹp; `finalize` của nó sẽ chạy.

**Kết luận quan trọng:** callback trong `finalize` cần biết nó đang hoàn tất **request nào**, đặc biệt nếu nó đụng tới trạng thái chia sẻ. Dùng `finalize(() => loading.set(false))` mà không xét phạm vi có thể gây sai khi có chuyển đổi request.

## 3. Antipattern: bật loading trước `switchMap`, tắt trong inner `finalize`

Một cách viết tưởng như hợp lý:

```ts
import { signal } from '@angular/core';
import { Subject, finalize, switchMap, tap } from 'rxjs';

const loading = signal(false);
const query$ = new Subject<string>();

const subscription = query$.pipe(
  tap(() => loading.set(true)),            // (1) Bat cho moi query moi
  switchMap(query =>                        // (2) Huy inner cu
    api.search(query).pipe(
      finalize(() => loading.set(false)), // (3) Tat ca khi bi huy
    ),
  ),
).subscribe();
```

Hãy quan sát **thứ tự** khi `query$` phát A rồi B:

```mermaid
sequenceDiagram
    participant Q as query$
    participant T as tap
    participant S as switchMap
    participant A as HTTP A
    participant B as HTTP B
    participant L as loading

    Q->>T: A
    T->>L: true
    T->>S: A
    S->>A: subscribe
    Note over L: loading = true

    Q->>T: B
    T->>L: true
    T->>S: B
    S-->>A: unsubscribe A
    A->>L: finalize A -> false
    S->>B: subscribe B
    Note over B,L: HTTP B dang cho, loading = false (SAI)
```

Cụ thể:

1. Truy vấn A tới, `tap` đặt `loading = true`, sau đó `switchMap` subscribe HTTP A.
2. Truy vấn B tới, `tap` lại đặt `loading = true`.
3. `switchMap` unsubscribe HTTP A trước khi subscribe HTTP B; `finalize` của A đặt `loading = false`.
4. HTTP B bắt đầu, nhưng không còn lệnh bật loading nào sau đó. **Spinner tắt trong lúc B vẫn đang chạy.**

Đây là lỗi về **vị trí của side effect trong pipeline**. Gọi `loading.set(true)` trước `switchMap` không đủ, vì một teardown xảy ra **sau** lệnh bật cờ.

Lỗi còn dễ xuất hiện hơn khi code tách thành nhiều service hoặc operator trung gian: người đọc chỉ thấy `tap(() => loading.set(true))` và `finalize(() => loading.set(false))`, nhưng không để ý rằng `finalize` cũng được gọi vì cancellation.

### Không phải mọi lần spinner tắt đều là race này

Cần phân biệt ít nhất bốn trường hợp:

- Request hiện hành complete hoặc error: tắt loading là hợp lý.
- Request A bị hủy **không có request thay thế** (người dùng rời trang): tắt loading cục bộ thường hợp lý.
- Request A bị hủy **vì B thay thế**: màn hình phải tiếp tục loading cho B.
- Hai request **được phép chạy song song**: tắt loading khi A kết thúc trong lúc B vẫn chạy là lỗi khác, thường phải dùng bộ đếm hoặc trạng thái riêng từng request.

## 4. Cách sửa tối thiểu: bật cờ sau khi inner cũ đã teardown

Trong chuỗi `switchMap` đơn giản chỉ có một yêu cầu đang hoạt động, có thể di chuyển lệnh bật loading **vào hàm projection của `switchMap`**:

```ts
import { catchError, finalize, of, Subject, switchMap } from 'rxjs';
import { signal } from '@angular/core';

const query$ = new Subject<string>();
const loading = signal(false);
const errorMessage = signal<string | null>(null);
const results = signal<Product[]>([]);

const subscription = query$.pipe(
  switchMap(query => {
    // Khi projection nay duoc goi, inner truoc do da unsubscribe.
    loading.set(true);
    errorMessage.set(null);

    return api.search(query).pipe(
      catchError(() => {
        errorMessage.set('Không tải được kết quả');
        return of([] as Product[]);
      }),
      finalize(() => loading.set(false)),
    );
  }),
).subscribe(items => results.set(items));
```

Với thứ tự này, lúc B xuất hiện:

1. `switchMap` unsubscribe A, chạy `finalize` của A và đặt loading false.
2. Hàm projection cho B được gọi, đặt loading true.
3. Subscribe HTTP B. Loading giữ true cho đến khi B kết thúc hoặc bị hủy.

Đây là **bản sửa nhỏ** có thể áp dụng cho pipeline tuyến tính, nơi tất cả thao tác thay thế đều đi qua **cùng một `switchMap`** và không có nơi khác ghi đè `loading`. `catchError` đặt trong inner để lỗi HTTP không làm outer stream tìm kiếm chết hẳn.

Nhưng Boolean và các lệnh ghi side effect vẫn rải ở nhiều nơi. Khi thêm debounce, cache, nhiều loại request hoặc màn hình phải giữ kết quả cũ trong lúc tải mới, một mô hình trạng thái rõ ràng thường an toàn hơn.

## 5. Mô hình tốt hơn: mỗi request phát một trạng thái hoàn chỉnh

Thay vì quản lý riêng `loading`, `error` và `results`, tạo **một luồng trạng thái**. Mỗi lần có query mới:

- `switchMap` loại subscription của query trước.
- Luồng mới phát `{ kind: 'loading', query, items: [] }` bằng `startWith`.
- HTTP thành công phát `success`.
- HTTP thất bại phát `error`; `catchError` nằm trong inner để truy vấn tiếp theo vẫn hoạt động.

Không có `finalize` nào được phép thay đổi Boolean dùng chung.

### Service HTTP cho ví dụ

```ts
// product-search.api.ts
import { HttpClient, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

export interface Product {
  id: number;
  name: string;
}

@Injectable({ providedIn: 'root' })
export class ProductSearchApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<Product[]> {
    const params = new HttpParams().set('q', query);
    return this.http.get<Product[]>('/api/products/search', {
      params,
    });
  }
}
```

`HttpParams` mã hóa query phù hợp; không cần tự nối trực tiếp input vào URL.

### Trạng thái phân biệt (discriminated union)

```ts
// search-state.ts
import { Product } from './product-search.api';

export type SearchState =
  | { kind: 'idle'; query: string; items: Product[] }
  | { kind: 'loading'; query: string; items: Product[] }
  | { kind: 'success'; query: string; items: Product[] }
  | {
      kind: 'error';
      query: string;
      items: Product[];
      message: string;
    };
```

`kind` cho biết giai đoạn duy nhất của request; `query` liên kết UI với yêu cầu đang hiển thị; `items` là dữ liệu của trạng thái đó. Ví dụ đặt `items: []` khi bắt đầu tìm kiếm để không vô tình hiển thị kết quả query cũ như dữ liệu query mới. Nếu sản phẩm muốn giữ dữ liệu cũ trong lúc refresh, cần biểu diễn rõ `previousItems` hoặc `refreshing` theo chính sách UI, thay vì mặc định suy đoán từ một Boolean.

### Angular component dùng Signals và RxJS

```ts
// product-search.component.ts
import { Component, inject, signal } from '@angular/core';
import {
  toObservable,
  toSignal,
} from '@angular/core/rxjs-interop';
import {
  catchError,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
  timer,
} from 'rxjs';
import { ProductSearchApi } from './product-search.api';
import { SearchState } from './search-state';

@Component({
  selector: 'app-product-search',
  standalone: true,
  template: `
    <label for="query">Tìm sản phẩm</label>
    <input
      id="query"
      [value]="query()"
      (input)="changeQuery($any($event.target).value)"
    />

    @if (state(); as view) {
      @switch (view.kind) {
        @case ('idle') {
          <p>Nhập từ khóa để tìm kiếm.</p>
        }
        @case ('loading') {
          <p role="status">Đang tìm "{{ view.query }}"...</p>
        }
        @case ('error') {
          <p role="alert">Không tải được kết quả.</p>
        }
        @case ('success') {
          <p>Đã tìm thấy {{ view.items.length }} sản phẩm.</p>
          @for (item of view.items; track item.id) {
            <p>{{ item.name }}</p>
          }
        }
      }
    }
  `,
})
export class ProductSearchComponent {
  private readonly api = inject(ProductSearchApi);

  readonly query = signal('');

  readonly state = toSignal(
    toObservable(this.query).pipe(
      map(query => query.trim()),
      distinctUntilChanged(),
      switchMap((query) => {
        if (!query) {
          return of<SearchState>({
            kind: 'idle',
            query: '',
            items: [],
          });
        }

        return timer(250).pipe(
          switchMap(() => this.api.search(query)),
          map((items): SearchState => ({
            kind: 'success',
            query,
            items,
          })),
          catchError(() =>
            of<SearchState>({
              kind: 'error',
              query,
              items: [],
              message: 'Không tải được kết quả',
            }),
          ),
          startWith({
            kind: 'loading',
            query,
            items: [],
          } as SearchState),
        );
      }),
    ),
    {
      initialValue: {
        kind: 'idle',
        query: '',
        items: [],
      } as SearchState,
    },
  );

  changeQuery(nextValue: string): void {
    this.query.set(nextValue);
  }
}
```

**Tại sao đặt `timer(250)` bên trong `switchMap` ngoài cùng?**

Khi query B xuất hiện, `switchMap` ngoài cùng hủy ngay nhánh A (kể cả HTTP A nếu A đã được subscribe) và phát trạng thái `loading B`. Sau đó đợi 250 ms trước khi bắt đầu HTTP B. Nếu query C xuất hiện trong khoảng chờ này, timer B được hủy nên không gửi HTTP B.

Cách này khác với:

```ts
query$.pipe(
  debounceTime(250),
  switchMap(query => api.search(query)),
);
```

Ở biến thể đặt `debounceTime` **trước** `switchMap`, HTTP A có thể còn hoạt động trong 250 ms kể từ lần nhập B vì B chưa đi tới `switchMap`. Trong khoảng đó, response A vẫn có thể được quan sát. Đây không nhất thiết là lỗi nếu nghiệp vụ cho phép, nhưng nếu yêu cầu là **hủy A ngay khi có input mới**, đặt khoảng chờ ở bên trong nhánh bị thay thế sẽ rõ ý nghĩa hơn.

`toObservable` phản ánh các lần cập nhật ổn định của Signal theo lịch Angular, do đó nhiều lệnh `query.set` liên tiếp trong cùng một lượt đồng bộ có thể được gộp; đừng giả định một lệnh `set` luôn sinh một HTTP.

**Ưu điểm của luồng trạng thái:** Khi `switchMap` hủy A, A đơn giản là ngừng phát trạng thái tới màn hình. B đã có `loading B` và chỉ chính nhánh B mới có thể phát `success/error B`. Không có `finalize A` để ghi đè `loading B`.

## 6. Dùng `finalize` đúng phạm vi

`finalize` vẫn hữu ích để thu hồi resource, ghi metrics kết thúc subscription hoặc dừng spinner **gắn riêng với một request**. Sai lầm xảy ra khi nó trực tiếp đặt cờ **chia sẻ** thành false mà không xét các request khác.

### Một request riêng, không có thay thế

```ts
loading.set(true);

api.loadProfile().pipe(
  finalize(() => loading.set(false)),
).subscribe({
  next: profile => this.profile.set(profile),
  error: () => this.error.set('Không tải được hồ sơ'),
});
```

Đoạn trên minh họa một thao tác độc lập. Khi dùng trong component, subscription vẫn cần gắn với vòng đời phù hợp; khi có nhiều lần gọi chồng nhau, mô hình Boolean này không còn đủ.

### Nếu bắt buộc quản lý request thủ công, dùng identity

Ví dụ ứng dụng đang có một imperative API và chưa thể chuyển ngay sang một state stream:

```ts
import { Component, inject, OnDestroy, signal } from '@angular/core';
import { finalize, Subscription } from 'rxjs';
import { Product, ProductSearchApi } from './product-search.api';

@Component({
  selector: 'app-manual-search',
  standalone: true,
  template: `<p>{{ loading() ? 'Đang tải' : 'Đã xử lý' }}</p>`,
})
export class ManualSearchComponent implements OnDestroy {
  private readonly api = inject(ProductSearchApi);
  private active?: Subscription;
  private currentRequestId = 0;

  readonly loading = signal(false);
  readonly items = signal<Product[]>([]);
  readonly error = signal<string | null>(null);

  load(query: string): void {
    const requestId = ++this.currentRequestId;

    this.active?.unsubscribe(); // Huy request truoc
    this.loading.set(true);
    this.error.set(null);

    this.active = this.api.search(query).pipe(
      finalize(() => {
        // Chi request hien hanh duoc thay doi loading.
        if (requestId === this.currentRequestId) {
          this.loading.set(false);
        }
      }),
    ).subscribe({
      next: items => {
        if (requestId === this.currentRequestId) {
          this.items.set(items);
        }
      },
      error: () => {
        if (requestId === this.currentRequestId) {
          this.error.set('Không tải được kết quả');
        }
      },
    });
  }

  ngOnDestroy(): void {
    ++this.currentRequestId; // Vo hieu hoa callback cu
    this.active?.unsubscribe();
  }
}
```

`currentRequestId` là **generation token**: chỉ request thuộc thế hệ hiện tại được ghi kết quả và trạng thái. Tăng token **trước khi** unsubscribe request cũ ngăn `finalize` cũ tắt loading của request mới. Khi component hủy, token được đổi để callback muộn không ghi vào trạng thái đã hết vòng đời.

Đoạn code này là **phương án cho code thủ công đang tồn tại**. Với tìm kiếm thuần RxJS, state stream ở phần 5 thường ít nhánh điều kiện hơn và thể hiện quy tắc "latest wins" trực tiếp hơn.

### Phân biệt hủy ở tầng subscription và xử lý phía server

Nếu Observable HTTP được chia sẻ qua `shareReplay({ refCount: false, bufferSize: 1 })`, việc một consumer unsubscribe có thể **không hủy HTTP nguồn** vì shared subscription vẫn sống. Kết quả A không còn đến consumer đã bị `switchMap` loại bỏ, nhưng request A có thể tiếp tục chạy ở mạng.

Nếu đặt `finalize` sau `shareReplay`, nó quan sát vòng đời **subscription của consumer**; nếu đặt trước, nó quan sát vòng đời **nguồn được chia sẻ**. Đừng dùng một trong hai để suy ra nhầm rằng tất cả client/server đã kết thúc request. Chỉ cần loading phục vụ một component thì trạng thái nên theo **consumer hiện hành** của component đó.

## 7. Hai request chạy song song: Boolean chung không đủ

`switchMap` giải quyết yêu cầu **chỉ giữ kết quả mới nhất**. Nhưng nhiều màn hình cần tải **nhiều tài nguyên độc lập** đồng thời, ví dụ danh sách đơn hàng và hồ sơ người dùng:

```ts
loading.set(true);

api.loadOrders().pipe(
  finalize(() => loading.set(false)),
).subscribe();

api.loadProfile().pipe(
  finalize(() => loading.set(false)),
).subscribe();
```

Nếu orders xong trước profile, `loading` thành false dù profile còn đang chạy. Với tải song song, có hai cách tùy nghĩa của UI:

1. **Loading theo từng vùng:** `ordersState` và `profileState` riêng, mỗi component render độc lập.
2. **Loading toàn màn hình:** Đếm số request còn active; `isLoading = pendingCount() > 0`.

Ví dụ bộ đếm cho các subscription được quản lý tại cùng phạm vi service:

```ts
import { computed, Injectable, signal } from '@angular/core';
import { defer, finalize, Observable } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class LoadingTracker {
  private readonly activeCount = signal(0);
  readonly loading = computed(() => this.activeCount() > 0);

  track<T>(source: Observable<T>): Observable<T> {
    return defer(() => {
      this.activeCount.update(n => n + 1);

      return source.pipe(
        finalize(() => this.activeCount.update(n => n - 1)),
      );
    });
  }
}
```

Ví dụ sử dụng:

```ts
const orders$ = tracker.track(api.loadOrders());
const profile$ = tracker.track(api.loadProfile());

orders$.subscribe();
profile$.subscribe();

// activeCount luc hai subscription dang cho = 2.
// Khi orders ket thuc, activeCount = 1 -> loading van true.
// Khi profile ket thuc, activeCount = 0 -> loading false.
```

`defer` làm bộ đếm tăng **khi subscribe thực sự**, không phải khi tạo biến Observable. `finalize` giảm bộ đếm cho mỗi subscription kết thúc. Mỗi subscription được tăng một lần và giảm một lần; tránh giảm thủ công thêm ở `next`, `error` hoặc `ngOnDestroy`.

Nếu hai consumer subscribe vào **cùng** HTTP shared Observable rồi mỗi consumer gọi `track` riêng, bộ đếm sẽ đếm **consumer đang chờ**, không phải số request mạng. Cần định nghĩa rõ điều đang đếm; với spinner toàn màn hình, số thao tác consumer đang chờ có thể hợp lý, nhưng với metrics network thì phải đếm ở tầng nguồn.

## 8. Kiểm thử tái hiện lỗi bằng `HttpTestingController`

Một regression test tốt phải làm rõ **request B đang pending ở thời điểm loading bị tắt**. Chỉ test "một HTTP thành công thì loading false" sẽ không phát hiện lỗi này.

Dưới đây là test Jasmine/Angular xác nhận thứ tự khi `tap` nằm trước `switchMap`. Vì chúng ta muốn quan sát hiện tượng, test đầu cố ý assert **hành vi sai**; test thứ hai assert cách sửa.

```ts
// cancelled-request-loading.spec.ts
import { HttpClient, HttpParams, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import {
  catchError,
  finalize,
  map,
  of,
  startWith,
  Subject,
  switchMap,
  tap,
} from 'rxjs';

interface Product {
  id: number;
  name: string;
}

interface RequestState {
  kind: 'loading' | 'success' | 'error';
  query: string;
  items: Product[];
}

describe('loading khi switchMap huy request cu', () => {
  let http: HttpClient;
  let httpMock: HttpTestingController;

  const requestFor = (query: string) =>
    httpMock.expectOne(req =>
      req.url === '/api/products/search' &&
      req.params.get('q') === query,
    );

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpClient);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('tai hien bug: finalize A tat loading khi B con pending', () => {
    const terms$ = new Subject<string>();
    const loading = signal(false);

    const sub = terms$.pipe(
      tap(() => loading.set(true)),
      switchMap(query =>
        http.get<Product[]>('/api/products/search', {
          params: new HttpParams().set('q', query),
        }).pipe(
          finalize(() => loading.set(false)),
        ),
      ),
    ).subscribe();

    terms$.next('an');
    const reqA = requestFor('an');
    expect(loading()).toBeTrue();

    terms$.next('angular');
    const reqB = requestFor('angular');

    expect(reqA.cancelled).toBeTrue();
    expect(reqB.cancelled).toBeFalse();
    expect(loading()).toBeFalse(); // BUG: B chua duoc flush

    reqB.flush([{ id: 1, name: 'Angular' }]);
    sub.unsubscribe();
  });

  it('giu loading B sau khi da unsubscribe request A', () => {
    const terms$ = new Subject<string>();
    const states: RequestState[] = [];

    const sub = terms$.pipe(
      switchMap(query =>
        http.get<Product[]>('/api/products/search', {
          params: new HttpParams().set('q', query),
        }).pipe(
          map((items): RequestState => ({
            kind: 'success',
            query,
            items,
          })),
          catchError(() =>
            of<RequestState>({
              kind: 'error',
              query,
              items: [],
            }),
          ),
          startWith({
            kind: 'loading',
            query,
            items: [],
          } as RequestState),
        ),
      ),
    ).subscribe(state => states.push(state));

    const latest = () => states[states.length - 1];

    terms$.next('an');
    const reqA = requestFor('an');
    expect(latest()?.kind).toBe('loading');
    expect(latest()?.query).toBe('an');

    terms$.next('angular');
    const reqB = requestFor('angular');

    expect(reqA.cancelled).toBeTrue();
    expect(reqB.cancelled).toBeFalse();
    expect(latest()?.kind).toBe('loading');
    expect(latest()?.query).toBe('angular');

    reqB.flush([{ id: 2, name: 'Signals' }]);

    expect(latest()?.kind).toBe('success');
    expect(latest()?.query).toBe('angular');
    expect(latest()?.items).toEqual([
      { id: 2, name: 'Signals' },
    ]);

    sub.unsubscribe();
  });

  it('loi HTTP khong lam query stream chet', () => {
    const terms$ = new Subject<string>();
    const observed: RequestState[] = [];

    const sub = terms$.pipe(
      switchMap(query =>
        http.get<Product[]>('/api/products/search', {
          params: new HttpParams().set('q', query),
        }).pipe(
          map((items): RequestState => ({
            kind: 'success',
            query,
            items,
          })),
          catchError(() =>
            of<RequestState>({
              kind: 'error',
              query,
              items: [],
            }),
          ),
          startWith({
            kind: 'loading',
            query,
            items: [],
          } as RequestState),
        ),
      ),
    ).subscribe(state => observed.push(state));

    terms$.next('an');
    requestFor('an').flush(
      { message: 'server unavailable' },
      { status: 503, statusText: 'Service Unavailable' },
    );
    expect(observed[observed.length - 1]?.kind).toBe('error');

    terms$.next('angular');
    requestFor('angular').flush([{ id: 3, name: 'RxJS' }]);
    expect(observed[observed.length - 1]?.kind).toBe('success');

    sub.unsubscribe();
  });
});
```

**Vì sao test đầu lại assert `false`?** Đó là test **tái hiện lỗi hiện có**, dùng để chứng minh điều gì sai. Khi chuyển production code sang cách sửa, test hồi quy chính thức phải assert **loading của B vẫn là true** khi B đang chờ, hoặc dùng trạng thái `kind === 'loading'` như test thứ hai. Không giữ kỳ vọng sai thành đặc tả hành vi mong muốn.

**Cách đọc các assertion:**

- `reqA.cancelled` xác nhận phía client đã unsubscribe request A.
- `reqB.cancelled === false` và việc chưa `flush` B mô tả B vẫn đang chờ.
- `states` chứa trạng thái của consumer hiện hành; sau khi B tới, không được bị hoàn thành/hủy A ghi đè.
- `httpMock.verify()` xác nhận các request chưa xử lý không bị bỏ sót trong test; các request đã được `expectOne` lấy ra không còn nằm trong tập request chờ của controller.
- `catchError` nằm **trong** `switchMap` nên lỗi của một HTTP được đổi thành state error và outer `terms$` tiếp tục nhận truy vấn sau.

Các test ở đây cố ý **không thêm debounce** để cô lập đúng thứ tự cancellation. Nếu code thực dùng `timer` hoặc `debounceTime`, bổ sung `fakeAsync/tick` hoặc RxJS `TestScheduler` kiểm tra: thay A bằng B trước hết thời gian chờ không phát HTTP A/B thừa, và UI giữ trạng thái hợp lệ trong lúc chờ.

## 9. Lỗi tương tự với `loading` khi kết hợp NgRx

Trong NgRx, hai nơi dispatch `search` hoặc `load` liên tiếp. Effect dùng `switchMap` hủy request A và bắt đầu request B. Nếu reducer chỉ có action chung `loadStarted` và `loadFinished`, một effect/interceptor phát `loadFinished(A)` sau khi B đã bắt đầu có thể đặt `loading = false` sai.

Nguyên tắc vẫn là **gắn kết quả với request hiện hành**, hoặc thiết kế trạng thái chỉ được cập nhật từ nhánh request mới nhất.

Ví dụ state chứa request key:

```ts
interface ProductsState {
  activeRequestId: string | null;
  loading: boolean;
  items: Product[];
  error: string | null;
}

function start(state: ProductsState, id: string): ProductsState {
  return {
    ...state,
    activeRequestId: id,
    loading: true,
    error: null,
  };
}

function finishIfCurrent(
  state: ProductsState,
  id: string,
  items: Product[],
): ProductsState {
  if (state.activeRequestId !== id) return state;

  return {
    ...state,
    loading: false,
    items,
  };
}
```

Đoạn trên minh họa **logic reducer thuần**. Trong ứng dụng thật, `id` phải được tạo một lần khi bắt đầu yêu cầu rồi được chuyển nguyên vẹn qua action success/failure. Action của request cũ không được hoàn tất request mới. Tùy cách thiết kế effect, không cần dispatch action canceled cho mọi `switchMap` teardown; nếu có, reducer cũng phải kiểm tra identity.

Các toán tử xử lý cạnh tranh có ngữ nghĩa khác nhau:

| Toán tử | Khi action/query mới đến | Ý nghĩa với loading |
| --- | --- | --- |
| `switchMap` | Unsubscribe inner cũ, chuyển sang inner mới | Loading gắn với **request mới nhất** |
| `mergeMap` | Cho phép nhiều inner chạy đồng thời | Loading toàn cục nên theo **số request còn chạy** |
| `concatMap` | Xếp hàng và chạy tuần tự | Phải phân biệt **đang xử lý** và **còn trong queue** |
| `exhaustMap` | Bỏ qua giá trị mới khi inner cũ còn hoạt động | Loading gắn với request đang được chấp nhận |

Không chọn `exhaustMap` chỉ để tránh việc spinner nhấp nháy; nó có thể **bỏ qua tìm kiếm mới của người dùng**, trái với UX "latest wins". Chọn toán tử theo nghiệp vụ, rồi xây loading state phù hợp với toán tử đó.

## 10. Những sửa chữa dễ gây lỗi mới

### (1) Đặt `loading.set(true)` trong `tap` ngay trước `switchMap`

Đây chính là thứ tự gây lỗi được tái hiện ở phần 3. `tap` chạy trước khi `switchMap` teardown inner cũ, nên `finalize` cũ có thể ghi đè.

### (2) Thêm `setTimeout` để bật lại spinner

```ts
finalize(() => {
  loading.set(false);
  setTimeout(() => loading.set(true), 0);
});
```

Đây là cách vá bằng timing, dễ sai khi HTTP hoàn tất nhanh, component bị hủy hoặc người dùng nhập liên tiếp. Hãy sửa **thứ tự hoặc mô hình trạng thái**, không dựa vào một timer làm biến trạng thái "đúng lại".

### (3) Chỉ bật loading khi HTTP đã emit response

```ts
api.search(query).pipe(
  tap(() => loading.set(true)),
);
```

`tap` này chạy khi có response, quá muộn để hiển thị trạng thái chờ. Nếu request lỗi trước emission thành công, `tap` còn có thể không chạy.

### (4) Đưa `catchError` ra ngoài `switchMap`

```ts
query$.pipe(
  switchMap(query => api.search(query)),
  catchError(() => of([] as Product[])),
);
```

Lỗi HTTP làm phần pipeline upstream kết thúc và được thay bằng Observable phát một array rồi complete. **Các query mới về sau sẽ không còn được xử lý** qua subscription đó. Đưa `catchError` vào từng inner để lỗi một request không làm chết toàn bộ tính năng tìm kiếm.

### (5) Dựa vào `finalize` để đoán request đã thành công

`finalize` không phân biệt complete/error/cancel. Nếu phải ghi metrics chính xác, dùng các sự kiện trạng thái riêng hoặc phân loại ở nơi biết nguyên nhân kết thúc. Không ghi tất cả `finalize` là "success".

### (6) Dùng `shareReplay` để xử lý thứ tự trạng thái

`shareReplay` giúp chia sẻ nguồn và replay giá trị nhưng không tự biết request nào là *latest* của người dùng. Khi đặt `refCount: false`, nguồn có thể tiếp tục chạy sau khi consumer cũ đã unsubscribe. Không coi việc request mạng vẫn đang chạy là bằng chứng spinner consumer phải hiển thị.

### (7) Bỏ qua lifecycle component

Subscription thủ công phải được dọn khi component/service hết vòng đời; `takeUntilDestroyed`, `AsyncPipe` hoặc `toSignal` có thể hỗ trợ tùy cách tổ chức. Dọn subscription có thể kích hoạt `finalize`; nếu callback đó ghi vào một loading chung còn được nơi khác sử dụng, bug có thể xuất hiện khi đổi route hoặc đóng dialog.

## 11. Ma trận test chống hồi quy

| Trường hợp | Hành động | Điều cần khẳng định |
| --- | --- | --- |
| Chạy request đơn A | A pending | Trạng thái loading cho A |
| A bị B thay thế | Chưa flush A, phát B | A canceled; loading vẫn thuộc B |
| B thành công | Flush B | Dữ liệu/query B, trạng thái success |
| B thất bại | Flush HTTP 500 | Error B, không còn loading B |
| Lỗi A rồi tìm B | Phát B sau lỗi A | Outer stream vẫn hoạt động |
| Nhập A rồi B rất nhanh | Hai lần nhập trong thời gian debounce | Chỉ request phù hợp cuối cùng được gửi |
| Xóa query | Emit query rỗng | Trở về idle; không hiển thị lỗi/loading cũ |
| Component hủy | Unsubscribe khi HTTP pending | Không ghi state của view đã hủy |
| Hai request độc lập song song | A xong trước B | Loading toàn cục vẫn true khi B pending |
| Request cũ trả muộn hoặc callback ở API không abort được | A hoàn tất sau B | Không ghi đè kết quả và trạng thái của B |

**Quy trình debug thực tế:**

1. Bật DevTools Network, lọc endpoint tìm kiếm; ghi thời điểm gửi A/B và request `canceled`.
2. Log query id trong `tap`, lúc bắt đầu inner và `finalize`; đối chiếu thời điểm thay đổi `loading`.
3. Xem vị trí `tap` **trước hay trong** `switchMap`, đồng thời xem có `subscribe` phụ nào ghi loading không.
4. Kiểm tra `catchError` ở trong từng request và cách hủy khi component bị destroy.
5. Dùng `HttpTestingController` ép A chưa hoàn tất, phát B, rồi assert trạng thái **trước khi flush B**. Đây là điểm kiểm chứng lỗi rõ nhất.

Không đánh đồng một request hiện `canceled` trên Network với lỗi ứng dụng: `switchMap` thường hủy request cũ **có chủ đích**. Bug là trạng thái UI sai hoặc kết quả cũ ghi đè, không phải bản thân hành vi hủy.

## 12. Bài thực hành tự kiểm tra

Ứng dụng cho người dùng lọc đơn hàng bằng từ khóa. Một developer viết:

```ts
const input$ = new Subject<string>();
const loading = signal(false);
const orders = signal<Order[]>([]);

input$.pipe(
  tap(() => loading.set(true)),
  switchMap(text =>
    api.searchOrders(text).pipe(
      finalize(() => loading.set(false)),
    ),
  ),
).subscribe(result => orders.set(result));
```

Giả sử `searchOrders` tạo HTTP cold, không có retry/cache, `input$` phát đồng bộ và chỉ một subscription vào pipeline.

**Các tình huống độc lập:**

- **Ca A:** Phát `"a"`, HTTP chưa trả kết quả. Giá trị `loading` là gì?
- **Ca B:** Sau A, phát `"ab"` trước khi A trả. A bị hủy, B còn pending. Giá trị `loading` là gì? Có đúng không?
- **Ca C:** Sau B, B thành công. Giá trị `loading` là gì?
- **Ca D:** Có hai request **độc lập** đang chạy bằng `mergeMap`, A xong trước B. Nếu cả hai cùng dùng `finalize(() => loading.set(false))`, cờ có phản ánh đúng tất cả request chưa hoàn tất không?

Hãy sửa luồng để nhận trạng thái `idle/loading/success/error` và viết một test nhận diện chính xác bug ở ca B.

### Tự đối chiếu

- **A:** `loading === true`. `tap` bật cờ trước khi subscribe A.
- **B:** `loading === false`, **sai**. `tap` bật true cho B, sau đó `switchMap` hủy A khiến `finalize A` đặt false.
- **C:** `loading === false`, lúc này đúng vì B đã hoàn tất; nhưng kết quả này không chứng minh logic trong thời gian chờ là đúng.
- **D:** **Sai**. A hoàn tất khiến cờ false dù B vẫn đang chạy; cần state riêng theo vùng hoặc bộ đếm request đang chờ.

**Bản sửa tối thiểu cho ca B:**

```ts
input$.pipe(
  switchMap(text => {
    loading.set(true);
    return api.searchOrders(text).pipe(
      finalize(() => loading.set(false)),
    );
  }),
).subscribe(result => orders.set(result));
```

**Bản sửa dài hạn:** Phát `loading` từ `startWith` của **inner hiện hành**, `success` từ `map` response, `error` từ `catchError` trong inner; để template hiển thị theo `kind`. Cách này làm rõ quan hệ giữa query và UI, tránh phải cho mọi callback ghi vào cùng Boolean.

## 13. Ghi nhớ

- `finalize` chạy cả khi request **bị unsubscribe/hủy**, không chỉ khi complete thành công.
- Với `tap` ở **trước** `switchMap`, thứ tự có thể là *loading B = true → finalize A = false → B vẫn pending*.
- Với tìm kiếm "latest wins", trạng thái cần gắn với **request mới nhất**. Một stream `idle/loading/success/error` thường biểu diễn điều đó rõ hơn một cờ Boolean chia sẻ.
- Nếu dùng Boolean trong code thủ công, cần thiết kế đúng thứ tự teardown và/hoặc so sánh **request identity**; với nhiều yêu cầu chạy song song, cần bộ đếm hoặc state riêng.
- Test quan trọng nhất là **thay A bằng B trước khi A hoàn tất, rồi kiểm tra loading ngay khi B chưa trả response**.
- Khi dùng Signals, RxJS và NgRx cùng nhau, tính đúng đắn đến từ **quy tắc chuyển đổi trạng thái và hủy yêu cầu**, không chỉ từ việc thêm spinner hay toán tử vào pipeline.

**Tài liệu tham khảo chính thức:**

- [Angular — Signals](https://angular.dev/guide/signals)
- [Angular — RxJS interop with Signals](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [RxJS — finalize](https://rxjs.dev/api/operators/finalize)
- [RxJS — startWith](https://rxjs.dev/api/operators/startWith)
- [NgRx — Effects](https://ngrx.io/guide/effects)

