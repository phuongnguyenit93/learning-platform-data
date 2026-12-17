# Thiết kế request state theo từng truy vấn hoặc thực thể

Một trang Angular có danh sách sản phẩm, bảng thống kê và hộp xem chi tiết. Người dùng tìm **“signals”**, rồi chuyển sang **“rxjs”**; đồng thời hai thẻ sản phẩm P-1 và P-2 được mở. Nếu toàn bộ ứng dụng chỉ lưu:

~~~typescript
const loading = signal(false);
const data = signal<readonly Product[]>([]);
const error = signal<string | null>(null);
~~~

thì một request trả về có thể **tắt loading của request khác**, lỗi của P-1 có thể xuất hiện trong panel P-2, hoặc response của từ khóa cũ ghi đè danh sách hiện tại. Vấn đề cốt lõi không chỉ là thiếu **switchMap**, mà là **request state chưa có danh tính**: ta không biết trạng thái loading/error/data này đang thuộc **truy vấn hay thực thể nào**.

**Thiết kế request state theo từng truy vấn hoặc thực thể** là gắn mỗi lần tải và kết quả của nó với **một key có ý nghĩa nghiệp vụ**, rồi tổ chức **status, data, error, requestId, thời điểm cập nhật và chính sách cache** theo key đó. Một request mới chỉ được phép cập nhật bucket mà nó sở hữu. Request trùng key có thể được dùng chung hoặc thay thế theo chính sách; các key khác nhau có thể chạy song song.

Bài thuộc chương **HTTP phản ứng** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý subscription, hủy yêu cầu cũ và kiểm thử chuyển trạng thái. Trọng tâm là **phạm vi của request state**, không phải học lại cú pháp HTTP GET đơn lẻ.

Sau bài học, bạn sẽ có thể:

1. Phân biệt **key truy vấn** (query/filter/page/sort) với **key thực thể** (id và phạm vi dữ liệu).
2. Mô hình hóa **idle, loading, success, empty, refreshing, error, canceled/stale** mà không dùng các boolean dễ mâu thuẫn.
3. Chọn một trong ba chính sách cho request cùng key: **deduplicate**, **replace/cancel**, hoặc **queue** khi nghiệp vụ cần.
4. Giữ nhiều request khác key chạy đồng thời mà không cho request của key A thay đổi trạng thái key B.
5. Xây dựng một **Signals store** với **Map bất biến**, **HttpClient**, **requestId**, **teardown** và **cache freshness** theo key.
6. Biết khi nào chỉ cần **switchMap** cho một truy vấn hiện hành, khi nào cần nhiều bucket/selector và khi nào nên dùng **NgRx**.
7. Kiểm thử **số request**, **hủy đúng key**, **late response**, **refresh lỗi nhưng giữ dữ liệu cũ**, **TTL** và **vòng đời owner**.

## 1. Vì sao một loading/error chung không đủ?

Giả sử trang chủ tải hai nguồn độc lập:

~~~typescript
this.productsApi.loadProducts().subscribe({
  next: (items) => {
    this.products.set(items);
    this.loading.set(false);
  },
});

this.statsApi.loadStats().subscribe({
  next: (stats) => {
    this.stats.set(stats);
    this.loading.set(false);
  },
});
~~~

Nếu **loadProducts** trả trước còn **loadStats** vẫn pending, **loading = false** đã sai. Tương tự, nếu hai truy vấn tìm kiếm chạy song song và đều ghi vào **products**, truy vấn trả cuối cùng sẽ thắng **bất kể đó có còn là truy vấn người dùng đang xem không**.

Sơ đồ race:

~~~text
t0: Chọn query A      -> Request A START -> loading[A] = true
t1: Chọn query B      -> Request B START -> loading[B] = true
t2: Request B trả về  -> success[B] = dữ liệu B
t3: Request A trả về  -> success[A] = dữ liệu A

UI đang chọn B phải đọc state[B], KHÔNG đọc một biến data toàn cục
có thể đã bị response A ghi đè.
~~~

Có hai giải pháp khác nhau, tùy mục đích:

- **Chỉ có một truy vấn được phép hiện hành**: dùng **switchMap** để hủy request cũ khi truy vấn mới đến; một state cho *current query* có thể đủ nếu không cần cache theo key.
- **Nhiều truy vấn/thực thể cần tồn tại đồng thời**: dùng các **request state buckets theo key**. Hủy/cập nhật A không ảnh hưởng B. Có thể thêm switchMap hoặc requestId **bên trong phạm vi từng key**.

**Không nên** chọn một global **isLoading** như bằng chứng mọi việc đã hoàn tất, cũng không nên thay nó bằng một global **activeCount** nếu UI thật sự cần báo loading/error độc lập cho từng thẻ. **activeCount** có ích cho chỉ báo tổng thể, nhưng không thay trạng thái chi tiết của từng key.

## 2. Xác định identity của một request

**Key** phải trả lời: *hai lượt tải này có thể dùng cùng dữ liệu và cùng chính sách cache hay không?* Nếu câu trả lời là không, chúng không nên có cùng key.

### 2.1. Entity key — truy cập một thực thể

~~~text
GET /api/products/P-1  -> entity key "product:P-1"
GET /api/products/P-2  -> entity key "product:P-2"
~~~

**productId** là phần chính của key. Nhưng nếu giá, tên hoặc quyền xem thay đổi theo **tenant**, **đơn vị tiền**, **ngôn ngữ** hoặc **phiên đăng nhập**, những chiều đó cũng có thể ảnh hưởng identity:

~~~text
["product", "tenant-A", "P-1", "VND", "vi"]
["product", "tenant-B", "P-1", "USD", "en"]
~~~

Đừng cache dữ liệu người dùng A dưới cùng một key mà người dùng B sẽ đọc sau logout/login. **Keying và invalidation theo session** là yêu cầu cả về tính đúng lẫn bảo mật.

### 2.2. Query key — kết quả phụ thuộc bộ lọc

~~~text
GET /api/products?q=angular&page=1&sort=price
GET /api/products?q=angular&page=2&sort=price
GET /api/products?q=rxjs&page=1&sort=price
~~~

Ba kết quả là **ba query khác nhau**. Nếu cache key chỉ chứa **q**, trang 1 và trang 2 bị ghi đè nhau. Với phân trang bằng cursor, **cursor** cũng thuộc key nếu server trả một tập kết quả khác.

### 2.3. Chuẩn hóa key trước khi dùng làm index

~~~typescript
export type ProductQuery = {
  keyword: string;
  category: string;
  page: number;
};

export function normalizeProductQuery(
  input: ProductQuery,
): ProductQuery {
  return {
    keyword: input.keyword.trim(),
    category: input.category.trim() || 'all',
    page:
      Number.isInteger(input.page) && input.page >= 1
        ? input.page
        : 1,
  };
}

export function productQueryKey(input: ProductQuery): string {
  const q = normalizeProductQuery(input);

  // Array có thứ tự phần tử xác định: tránh mơ hồ khi nối chuỗi.
  return JSON.stringify([q.keyword, q.category, q.page]);
}
~~~

Ví dụ:

~~~typescript
const a = productQueryKey({
  keyword: 'angular',
  category: 'all',
  page: 1,
});

const b = productQueryKey({
  keyword: ' angular ',
  category: '',
  page: 1,
});

console.log(a === b); // true sau chuẩn hóa.
~~~

**Không tự ý lower-case keyword** nếu backend có phân biệt chữ hoa/thường: hai truy vấn chỉ được hợp nhất khi **hợp đồng API** đảm bảo chúng tương đương. Tương tự, không tự bỏ **sort**, **pageSize**, **locale** hoặc **filter trạng thái** khỏi key nếu chúng ảnh hưởng response.

Nếu key có scope user/tenant, hãy bổ sung vào hàm tạo key hoặc tách cache cho từng phiên. Đừng nhầm **key ổn định** với **key có thể công khai**: không đưa token/password vào key hoặc log telemetry.

### 2.4. Phân biệt query key với requestId

| Khái niệm | Ví dụ | Trả lời câu hỏi |
| --- | --- | --- |
| **Query key** | ["angular","all",1] | Dữ liệu thuộc tập điều kiện nào? |
| **Entity key** | product:P-1 | Dữ liệu thuộc thực thể nào? |
| **RequestId** | 104, 105 | Lượt tải nào hiện đang có quyền ghi vào bucket? |
| **Cache version / receivedAt** | 1760000000000 | Snapshot này có còn được chấp nhận là mới không? |
| **Consumer identity** | ProductList A, Summary B | Ai đang quan sát kết quả, cần giữ nguồn hay không? |

**Cùng một key có thể có nhiều requestId theo thời gian** (lần đầu, refresh, retry). **Hai key khác nhau có thể có request chạy song song**. Không dùng requestId thay cho key, cũng không dùng key thay cho requestId khi cần chặn response cũ của **cùng một key**.

## 3. Dùng một kiểu trạng thái phân biệt rõ từng trường hợp

Dùng các cờ độc lập như **loading**, **hasError**, **loaded**, **data** dễ tạo tổ hợp phi lý: vừa loading vừa có error cũ, hoặc data đang hiển thị không rõ thuộc query nào.

Một **discriminated union** rõ hơn:

~~~typescript
export type RequestState<T> =
  | { status: 'idle' }
  | {
      status: 'loading';
      requestId: number;
      startedAt: number;
    }
  | {
      status: 'success';
      data: T;
      receivedAt: number;
    }
  | {
      status: 'refreshing';
      requestId: number;
      data: T; // Snapshot cũ được giữ có chủ đích.
      receivedAt: number;
    }
  | {
      status: 'error';
      requestId: number;
      message: string;
      stale?: {
        data: T;
        receivedAt: number;
      };
    };
~~~

Ý nghĩa:

- **idle**: chưa tải hoặc đã hủy/xóa yêu cầu và chưa có dữ liệu.
- **loading**: tải lần đầu hoặc tải lại khi không có snapshot trước; chưa có dữ liệu để hiện.
- **success**: loader trả kết quả hợp lệ. Với danh sách, **data = []** vẫn là **success**.
- **refreshing**: đang tải lại nhưng có **dữ liệu cũ được giữ**; UI có thể hiển thị dữ liệu đó kèm nhãn *đang làm mới*.
- **error**: lượt tải lỗi. Có thể có **stale** từ trước để UI hiển thị cùng cảnh báo, nhưng **không coi stale là dữ liệu mới nhất**.

**Cancellation** là một sự kiện vòng đời. Khi request đang loading bị hủy mà không có snapshot trước, có thể đưa bucket về **idle**; khi đang refreshing, có thể khôi phục **success với data cũ** và timestamp cũ. Nếu nghiệp vụ phải lưu lịch sử cancel, thêm trạng thái **canceled** hoặc event riêng với lý do; không đồng nhất **cancel** với **error** hoặc **success**.

### Vì sao không lưu isEmpty như một nguồn state riêng?

~~~typescript
type Product = { id: string; name: string };

function isEmpty(
  state: RequestState<readonly Product[]>,
): boolean {
  return state.status === 'success' && state.data.length === 0;
}
~~~

**Empty** là tính chất của **kết quả success** ở domain danh sách, không nhất thiết là trạng thái request độc lập. Với API chi tiết, “không tìm thấy” có thể là **404** và được map sang state **notFound** riêng nếu UX yêu cầu. Hãy định nghĩa theo hợp đồng endpoint thay vì mặc định mọi **404** đồng nghĩa array rỗng.

### Một bảng chuyển trạng thái

| State trước | Sự kiện | State sau | Có giữ dữ liệu cũ? |
| --- | --- | --- | --- |
| idle | load(key) | loading | Không |
| loading | success(data) | success | Dữ liệu mới |
| loading | failure(error) | error | Không |
| success | refresh(key) | refreshing | Có, gắn nhãn stale |
| refreshing | success(data mới) | success | Thay bằng dữ liệu mới |
| refreshing | failure(error) | error với stale | Có, nhưng phải cảnh báo |
| loading | cancel | idle | Không |
| refreshing | cancel | success với snapshot cũ | Có, giữ receivedAt cũ |
| success | invalidate | idle hoặc xóa bucket | Không nếu xóa cache |
| bất kỳ | session reset | idle/xóa bucket | Không giữ dữ liệu phiên cũ |

Không nên biến **retry** thành thay đổi key giả. **Retry cùng key** tạo **requestId mới**. Nếu muốn tạo trạng thái **refreshing** từ success, việc đó phải dựa trên sự tồn tại của snapshot hợp lệ trước.

## 4. Lưu mỗi bucket theo key: Map, Record hay store adapter?

Một lựa chọn đơn giản với Signals:

~~~typescript
import { computed, signal } from '@angular/core';

type Product = { id: string; name: string };
type Bucket = RequestState<readonly Product[]>;

const activeQuery = signal<ProductQuery>({
  keyword: '',
  category: 'all',
  page: 1,
});

const buckets = signal<ReadonlyMap<string, Bucket>>(new Map());

const activeState = computed(() => {
  const key = productQueryKey(activeQuery());
  return buckets().get(key) ?? ({ status: 'idle' } as const);
});
~~~

**activeState** là một *selector* cho bucket hiện hành. Khi người dùng đổi query từ A sang B, template đọc **state[B]**, chứ không đọc một biến data global bị response A ghi đè.

### Bắt buộc thay Map bằng reference mới

~~~typescript
function putBucket(key: string, state: Bucket): void {
  buckets.update((current) => {
    const next = new Map(current);
    next.set(key, state);
    return next;
  });
}

function removeBucket(key: string): void {
  buckets.update((current) => {
    if (!current.has(key)) return current;
    const next = new Map(current);
    next.delete(key);
    return next;
  });
}
~~~

**Sai** nếu dùng:

~~~typescript
buckets().set(key, state); // Mutation Map tại chỗ.
// Signal chưa được báo thay đổi theo reference mặc định.
~~~

**ReadonlyMap** trong kiểu TypeScript giúp ngăn một số thao tác sửa từ nơi chỉ được đọc, nhưng **không tự deep-freeze các object**. Store nên sở hữu các lệnh cập nhật, còn consumer chỉ nhận readonly selector.

### Khi nào chọn Record thay vì Map?

~~~typescript
type Buckets = Readonly<Record<string, Bucket>>;

const byKey = signal<Buckets>({});

function updateKey(key: string, state: Bucket): void {
  byKey.update((current) => ({
    ...current,
    [key]: state,
  }));
}
~~~

**Record** thuận tiện cho reducer/serialization, nhưng phải bảo vệ key đặc biệt, chính sách cache và tránh copy một object quá lớn ở mỗi update. **Map** hỗ trợ xóa/đọc key trực tiếp và quản lý một tập động; cập nhật bất biến với **new Map(old)** cũng có chi phí tỷ lệ với số entry. Khi cache rất lớn, cần cân nhắc normalized entity store, eviction, query library hoặc cấu trúc phù hợp hơn.

### Entity state và query state thường nên tách

~~~text
Entity bucket:
  entities["P-1"] -> { id, name, price } và metadata thực thể

Query bucket:
  queries[["angular","all",1]] ->
    { status, ids: ["P-1","P-9"], receivedAt }

Selector:
  query.ids -> đọc entities[id] -> danh sách hiển thị
~~~

Mô hình chuẩn hóa này hữu ích khi **một thực thể xuất hiện trong nhiều danh sách**. Nếu một sản phẩm được cập nhật, nhiều query có thể tái sử dụng cùng bản ghi entity. Nhưng **query response và entity detail response** có thể có độ đầy đủ khác nhau; cần versioning/merge rule, không mặc định mọi partial payload đều ghi đè toàn bộ entity.


## 5. Ba chính sách khi một key được yêu cầu nhiều lần

Giữ trạng thái theo key mới là **phần dữ liệu**. Ta còn phải chọn **chính sách công việc** cho mỗi key.

| Chính sách | Hai lần load(key A) khi A còn pending | Thích hợp | Rủi ro |
| --- | --- | --- | --- |
| **Deduplicate / join** | Lượt sau dùng chung lượt đang chạy | GET cùng key, cache dữ liệu tham chiếu | Nếu một consumer cần dữ liệu mới bắt buộc, không được im lặng dùng lượt cũ |
| **Replace / cancel** | Hủy lượt A cũ, khởi tạo requestId mới | Search mới-thắng-cũ, reload thủ công | HTTP cũ có thể đã tới server; không dùng tùy tiện cho ghi bắt buộc |
| **Queue / serialize** | Chờ lượt trước hoàn tất rồi chạy lượt sau | Mutation theo thứ tự, công việc mỗi lượt đều phải xử lý | Dễ tạo hàng đợi dài và response chậm |
| **Parallel nhiều version** | Cả hai chạy, dùng requestId/version quyết định kết quả hợp lệ | So sánh nhiều phiên bản, background refresh chuyên biệt | Phức tạp; dễ gây lãng phí GET nếu không cần |

Bảng áp dụng cho **cùng key**. Nếu key A và key B khác nhau, ứng dụng có thể chạy **song song** (đôi khi giới hạn concurrency tổng để giảm tải server). **Global switchMap** trên một stream chứa cả A và B có thể vô tình hủy B chỉ vì A xuất hiện, dù chúng là hai bucket độc lập.

### Cách lựa chọn điển hình cho HTTP GET

- **load(key)**: nếu key đã có request pending, dùng chung; nếu có dữ liệu mới còn trong TTL, đọc cache; nếu chưa có, bắt đầu GET.
- **refresh(key)**: hủy request đang pending **của key đó**, bắt đầu GET mới, giữ snapshot cũ nếu có.
- **cancel(key)**: dừng request của key đó; phục hồi trạng thái cache trước hoặc trở về idle.
- **invalidate(key)**: hủy request và xóa cache của key đó để lần sau bắt đầu lại.
- **clearSession()**: hủy nhiều request và xóa mọi bucket thuộc phiên khi logout/đổi tenant.

Đây là hợp đồng minh họa phù hợp cho đọc dữ liệu. Một hệ thống thực tế có thể chọn **stale-while-revalidate**, **retry với backoff** hoặc **prefetch**; cần đặt tên phương thức sao cho hành vi không gây bất ngờ.

## 6. Xây dựng Angular query store bằng Signals và HttpClient

Ta triển khai một **CatalogQueryStore** có thể phục vụ nhiều widget cùng một thời điểm. Store có hai phần:

1. **Reactive state buckets**: ReadonlyMap key → RequestState.
2. **Imperative in-flight registry**: Map key → subscription + requestId; chỉ dùng nội bộ để chống request trùng và hủy đúng lượt.

Ví dụ giả định các kiểu/hàm **ProductQuery**, **normalizeProductQuery**, **productQueryKey** ở phần 2 được đặt trong **query-key.ts**, còn **RequestState** ở phần 3 trong **request-state.ts**.

### 6.1. Helpers: lấy snapshot cũ khi refresh

~~~typescript
// request-state.ts
export type RequestState<T> =
  | { status: 'idle' }
  | { status: 'loading'; requestId: number; startedAt: number }
  | { status: 'success'; data: T; receivedAt: number }
  | {
      status: 'refreshing';
      requestId: number;
      data: T;
      receivedAt: number;
    }
  | {
      status: 'error';
      requestId: number;
      message: string;
      stale?: { data: T; receivedAt: number };
    };

export function snapshotFrom<T>(
  state: RequestState<T> | undefined,
): { data: T; receivedAt: number } | undefined {
  if (!state) return undefined;

  if (state.status === 'success' || state.status === 'refreshing') {
    return {
      data: state.data,
      receivedAt: state.receivedAt,
    };
  }

  if (state.status === 'error') {
    return state.stale;
  }

  return undefined;
}
~~~

Từ **error có stale**, một lượt refresh tiếp theo vẫn có thể giữ data cũ và báo refreshing. Từ **loading lần đầu**, không có snapshot hợp lệ để giữ.

### 6.2. Store chính: một request đang chạy cho mỗi key

~~~typescript
// catalog-query.store.ts
import {
  DestroyRef,
  Injectable,
  Signal,
  computed,
  inject,
  signal,
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Subscription, finalize } from 'rxjs';

import {
  normalizeProductQuery,
  productQueryKey,
} from './query-key';
import type { ProductQuery } from './query-key';
import { snapshotFrom } from './request-state';
import type { RequestState } from './request-state';

export type Product = {
  id: string;
  name: string;
  price: number;
};

type CatalogState = RequestState<readonly Product[]>;
type ActiveJob = {
  requestId: number;
  subscription: Subscription;
};

const IDLE: CatalogState = { status: 'idle' };
const FRESH_MS = 30_000;

@Injectable()
export class CatalogQueryStore {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  private readonly states = signal<ReadonlyMap<string, CatalogState>>(
    new Map(),
  );

  private readonly selectedQuery = signal<ProductQuery>({
    keyword: '',
    category: 'all',
    page: 1,
  });

  // Registry chỉ dùng để quản lý tài nguyên, không phải state cho template.
  private readonly inFlight = new Map<string, ActiveJob>();
  private sequence = 0;

  readonly query = this.selectedQuery.asReadonly();

  readonly current = computed(() => {
    const key = productQueryKey(this.selectedQuery());
    return this.states().get(key) ?? IDLE;
  });

  constructor() {
    this.destroyRef.onDestroy(() => {
      // Hủy toàn bộ HTTP mà chính instance store đang sở hữu.
      for (const job of [...this.inFlight.values()]) {
        job.subscription.unsubscribe();
      }
      this.inFlight.clear();
    });
  }

  // Selector cho một query cố định; tạo một lần trong component/service.
  stateFor(raw: ProductQuery): Signal<CatalogState> {
    const key = productQueryKey(raw);
    return computed(() => this.states().get(key) ?? IDLE);
  }

  select(raw: ProductQuery): void {
    const q = normalizeProductQuery(raw);

    if (productQueryKey(this.selectedQuery()) !== productQueryKey(q)) {
      this.selectedQuery.set(q);
    }

    this.load(q);
  }

  load(raw: ProductQuery, force = false): void {
    const q = normalizeProductQuery(raw);
    const key = productQueryKey(q);
    const running = this.inFlight.get(key);

    // Lượt GET giống hệt đang chạy: không tạo request thứ hai.
    if (running && !force) return;

    const previous = this.states().get(key);
    const previousData = snapshotFrom(previous);

    if (!force && !running && previous?.status === 'success') {
      const age = Date.now() - previous.receivedAt;

      // Cache thành công còn hạn: không phải GET lại.
      if (age >= 0 && age < FRESH_MS) return;
    }

    // Force reload chỉ hủy công việc của key này.
    if (running) {
      running.subscription.unsubscribe();
    }

    const requestId = ++this.sequence;

    this.write(
      key,
      previousData
        ? {
            status: 'refreshing',
            requestId,
            data: previousData.data,
            receivedAt: previousData.receivedAt,
          }
        : {
            status: 'loading',
            requestId,
            startedAt: Date.now(),
          },
    );

    // Đăng ký job trước khi subscribe HTTP: an toàn cả với
    // interceptor có thể trả Observable complete đồng bộ.
    const holder = new Subscription();
    this.inFlight.set(key, {
      requestId,
      subscription: holder,
    });

    const request$ = this.http.get<readonly Product[]>('/api/products', {
      params: {
        q: q.keyword,
        category: q.category,
        page: String(q.page),
      },
    }).pipe(
      finalize(() => {
        // Teardown của lượt cũ không được xóa job mới của cùng key.
        if (this.isCurrent(key, requestId)) {
          this.inFlight.delete(key);
        }
      }),
    );

    holder.add(request$.subscribe({
      next: (data) => {
        if (!this.isCurrent(key, requestId)) return;

        this.write(key, {
          status: 'success',
          data,
          receivedAt: Date.now(),
        });
      },
      error: () => {
        if (!this.isCurrent(key, requestId)) return;

        this.write(key, {
          status: 'error',
          requestId,
          message: 'Không thể tải danh sách sản phẩm.',
          ...(previousData ? { stale: previousData } : {}),
        });
      },
    }));
  }

  refresh(raw: ProductQuery): void {
    this.load(raw, true);
  }

  cancel(raw: ProductQuery): void {
    const key = productQueryKey(raw);
    const job = this.inFlight.get(key);
    if (!job) return;

    const previousData = snapshotFrom(this.states().get(key));

    job.subscription.unsubscribe();

    this.write(
      key,
      previousData
        ? {
            status: 'success',
            data: previousData.data,
            receivedAt: previousData.receivedAt,
          }
        : IDLE,
    );
  }

  invalidate(raw: ProductQuery): void {
    const key = productQueryKey(raw);
    this.inFlight.get(key)?.subscription.unsubscribe();

    this.states.update((current) => {
      if (!current.has(key)) return current;

      const next = new Map(current);
      next.delete(key);
      return next;
    });
  }

  clearSession(): void {
    for (const job of [...this.inFlight.values()]) {
      job.subscription.unsubscribe();
    }
    this.inFlight.clear();
    this.states.set(new Map());
  }

  private isCurrent(key: string, requestId: number): boolean {
    return this.inFlight.get(key)?.requestId === requestId;
  }

  private write(key: string, state: CatalogState): void {
    this.states.update((current) => {
      const next = new Map(current);
      next.set(key, state);
      return next;
    });
  }
}
~~~

**Thiết kế của ví dụ:**

- **selectedQuery** phục vụ UI hiện tại; **states** giữ snapshot của nhiều query.
- **inFlight** ngăn GET trùng key khi pending, nhưng cho phép **các key khác nhau chạy song song**.
- **requestId** kiểm tra quyền ghi; callback đến muộn của lượt cũ không được ghi vào bucket nếu đã có lượt mới.
- **finalize** chỉ xóa registry của **đúng lượt**; nó có thể chạy do complete/error/unsubscribe. Không hiểu nó là thành công.
- **refresh()** chủ động bỏ cache freshness và thay thế request đang chạy của đúng key.
- **cancel()** không xóa mọi query; nó dừng đúng job đang chạy và giữ lại snapshot trước khi refresh nếu có.
- **invalidate()** xóa cache và dừng job của key; **clearSession()** dọn tất cả (ví dụ khi logout).
- **DestroyRef** thuộc instance store. Nếu store được cung cấp trong component, các request được hủy khi scope provider bị destroy; nếu cung cấp tại root, lifetime sẽ dài hơn.

**Hai biện pháp bảo vệ trong code:** đăng ký holder vào **inFlight trước khi subscribe HTTP**, và chỉ xóa holder trong finalize **nếu requestId còn là lượt hiện hành**. Đây là cách tránh lỗi tinh vi khi interceptor phát dữ liệu/error **đồng bộ** hoặc khi một lượt cũ được unsubscribe trong lúc lượt mới đang bắt đầu.

### 6.3. Dữ liệu đã cache không có nghĩa luôn còn mới

Ví dụ dùng TTL 30 giây cho trạng thái **success**. Nhưng TTL là một **chính sách client**, không chứng minh server chưa đổi dữ liệu. Nếu cần nhất quán mạnh, có thể bắt buộc refresh khi người dùng vào trang, dùng ETag/version hoặc invalidation theo action ghi.

Bộ đếm **Date.now()** phụ thuộc đồng hồ hệ thống. Với cache cần độ chính xác hoặc thời hạn dài, cân nhắc clock abstraction và kiểm thử clock. **FRESH_MS** có thể khác giữa entity detail và query list, không nên tự áp một TTL toàn ứng dụng nếu domain khác nhau.

Bộ ví dụ cố ý **không** có giới hạn số entry. Một query cache không có chính sách eviction có thể tăng bộ nhớ liên tục khi người dùng tạo nhiều key; production nên thêm LRU/TTL eviction và cân nhắc giới hạn cả in-flight concurrency.

## 7. Hiển thị đúng trạng thái của query hiện hành

Component cung cấp store ở đúng scope và các widget đọc cùng instance:

~~~typescript
// catalog-search.component.ts
import { Component, inject, signal } from '@angular/core';
import { CatalogQueryStore } from './catalog-query.store';

@Component({
  standalone: true,
  selector: 'app-catalog-search',
  providers: [CatalogQueryStore],
  templateUrl: './catalog-search.html',
})
export class CatalogSearchComponent {
  readonly store = inject(CatalogQueryStore);
  readonly keywordInput = signal('');

  search(): void {
    this.store.select({
      keyword: this.keywordInput(),
      category: 'all',
      page: 1,
    });
  }

  refresh(): void {
    this.store.refresh(this.store.query());
  }
}
~~~

~~~html
<label for="search-keyword">Từ khóa sản phẩm</label>
<input
  id="search-keyword"
  #input
  type="search"
  [value]="keywordInput()"
  (input)="keywordInput.set(input.value)"
/>

<button type="button" (click)="search()">Tìm</button>
<button type="button" (click)="refresh()">Tải lại</button>

@let state = store.current();

@switch (state.status) {
  @case ('idle') {
    <p>Chưa có kết quả cho truy vấn này.</p>
  }

  @case ('loading') {
    <p role="status">Đang tải dữ liệu...</p>
  }

  @case ('success') {
    @if (state.data.length === 0) {
      <p>Tìm thành công, không có sản phẩm phù hợp.</p>
    } @else {
      <ul>
        @for (item of state.data; track item.id) {
          <li>{{ item.name }}: {{ item.price }}</li>
        }
      </ul>
    }
  }

  @case ('refreshing') {
    <p role="status">Đang làm mới; dữ liệu dưới đây có thể cũ.</p>
    <ul>
      @for (item of state.data; track item.id) {
        <li>{{ item.name }}: {{ item.price }}</li>
      }
    </ul>
  }

  @case ('error') {
    <p role="alert">{{ state.message }}</p>
    @if (state.stale; as previous) {
      <p>Đang hiển thị dữ liệu cũ:</p>
      @for (item of previous.data; track item.id) {
        <p>{{ item.name }}</p>
      }
    }
  }
}
~~~

**Cách hoạt động:** người dùng chọn query A, kết quả A được lưu ở bucket A. Chuyển sang B làm **store.current()** dẫn xuất bucket B; việc request A về sau **không thay đổi current khi đang chọn B**. Khi quay lại A, **load(A)** có thể dùng cache nếu còn trong TTL hoặc refresh nếu quá hạn.

**Không đánh đồng toàn bộ dữ liệu được cache với dữ liệu của selection hiện tại.** Một API thống kê tổng có thể đọc cả hai bucket nếu được thiết kế như vậy, nhưng widget hiển thị query hiện hành phải đọc đúng key qua selector.

### Spinner tổng thể và spinner theo key

Nếu ứng dụng cần một đèn báo “đang có network”, có thể dẫn xuất tổng số bucket **loading/refreshing**:

~~~typescript
const activeRequestCount = computed(() =>
  Array.from(states().values()).filter(
    (state) =>
      state.status === 'loading' ||
      state.status === 'refreshing',
  ).length,
);
~~~

Đây là ví dụ minh họa trong cùng scope có quyền đọc **states**. Tuy nhiên, **activeRequestCount** chỉ tính những bucket đang loading, không nhất thiết bằng **số request HTTP thực** nếu có retry, prefetch, interceptor hoặc fetch khác nằm ngoài store. Nó cũng không cho biết spinner **của key nào** phải dừng. UI chi tiết vẫn cần **stateFor(key)** hoặc **current**.


## 8. Request state theo entity ID: mỗi thẻ chi tiết độc lập

**Query list** và **entity detail** không nhất thiết có cùng vòng đời. Một trang có thể đồng thời mở chi tiết P-1 và P-2. Nếu sử dụng duy nhất **selectedProduct + loading + error**, việc đóng thẻ P-1 hoặc lỗi của P-2 có thể phá trạng thái thẻ còn lại.

~~~text
Entity view P-1 ──> requestStateById["P-1"]
Entity view P-2 ──> requestStateById["P-2"]
Entity view P-3 ──> requestStateById["P-3"]

P-1: success   (data hợp lệ)
P-2: loading   (đang đợi API)
P-3: error     (API lỗi, có thể retry)
~~~

Tại mỗi thẻ, selector đọc đúng bucket:

~~~typescript
import { Component, input, computed, inject } from '@angular/core';
import { ProductEntityStore } from './product-entity.store';

@Component({
  standalone: true,
  selector: 'app-product-detail-card',
  templateUrl: './product-detail-card.html',
})
export class ProductDetailCardComponent {
  readonly productId = input.required<string>();
  readonly entities = inject(ProductEntityStore);

  readonly request = computed(() =>
    this.entities.stateForId(this.productId()),
  );

  retry(): void {
    this.entities.refresh(this.productId());
  }
}
~~~

Trong ví dụ này, **ProductEntityStore** là abstraction minh họa có phương thức **stateForId(id)** trả **RequestState<Product> ngay tại thời điểm đọc**. Nếu implementation trả **Signal<RequestState<Product>>** thay vì giá trị, component cần đọc Signal đó và tạo selector có lifecycle thích hợp. Hãy định nghĩa **một hợp đồng nhất quán** trong dự án, tránh tạo computed mới trong template ở mọi lần render.

~~~html
@let state = request();

@switch (state.status) {
  @case ('idle') {
    <p>Chưa tải sản phẩm {{ productId() }}.</p>
  }
  @case ('loading') {
    <p role="status">Đang tải {{ productId() }}...</p>
  }
  @case ('success') {
    <h3>{{ state.data.name }}</h3>
    <p>Giá: {{ state.data.price }}</p>
  }
  @case ('refreshing') {
    <p role="status">Đang cập nhật giá sản phẩm...</p>
    <h3>{{ state.data.name }}</h3>
  }
  @case ('error') {
    <p role="alert">{{ state.message }}</p>
    <button type="button" (click)="retry()">Thử lại</button>
  }
}
~~~

**Lưu ý:** ví dụ giả định nguồn tải được kích hoạt khi thẻ được mở (trong parent/store) hoặc qua một command riêng. **Đọc một selector không nên mặc định phát HTTP** nếu kiến trúc muốn phân biệt read và load; tránh gọi **load(id)** bên trong **computed** thuần.

### Cùng một entity ở nhiều widget

Hai widget hiển thị P-1 có thể **chia sẻ một bucket và một GET**. Nếu một widget rời đi, có nên hủy request chung? Điều đó tùy policy:

- Nếu request do **store cache cấp feature** sở hữu, việc widget rời đi không nhất thiết hủy GET vì widget khác vẫn cần.
- Nếu request do một **detail card component** sở hữu, khi card bị destroy có thể hủy lượt đó.
- Nếu một service có **subscription ref counting** cho consumer, chỉ dừng nguồn khi consumer cuối rời; nhưng **không được nhầm số consumer với số key**.

**Key xác định dữ liệu**, còn **owner xác định vòng đời công việc**. Hai khái niệm cần thiết kế cùng nhau.

### List payload và detail payload có thể khác nhau

Một API list trả:

~~~typescript
type ProductListItem = {
  id: string;
  name: string;
};

type ProductDetail = ProductListItem & {
  description: string;
  inventory: number;
};
~~~

Nếu list response thiếu description/inventory, không gán nó đè toàn bộ **ProductDetail** đã tải. Có thể:

- Lưu **list entities** và **detail entities** riêng nếu hợp đồng khác rõ.
- Giữ một normalized entity store với merge rule tôn trọng **field availability** và **version/timestamp**.
- Gắn **field set** vào key nếu một query “detail đầy đủ” khác với “summary”.

Một bucket **GET /products/:id?include=inventory** khác với bucket **GET /products/:id** nếu response hoặc quyền truy cập khác nhau.

## 9. Khác biệt giữa global switchMap và điều phối theo từng key

**switchMap** hủy **inner trước** khi outer phát giá trị mới. Điều đó rất tốt cho **một tìm kiếm đang được chọn**, nhưng có thể sai nếu outer chứa request từ **nhiều key độc lập**.

### 9.1. Một tìm kiếm hiện hành: switchMap là đủ

~~~typescript
import { Component, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  Subject,
  catchError,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

type Product = { id: string; name: string };
type ViewState =
  | { status: 'idle' }
  | { status: 'loading'; keyword: string }
  | { status: 'success'; keyword: string; items: readonly Product[] }
  | { status: 'error'; keyword: string; message: string };

@Component({
  standalone: true,
  selector: 'app-one-search',
  templateUrl: './one-search.html',
})
export class OneSearchComponent {
  private readonly http = inject(HttpClient);
  private readonly queries = new Subject<string>();

  readonly rawKeyword = signal('');

  readonly view = toSignal(
    this.queries.pipe(
      switchMap((keyword) =>
        this.http.get<readonly Product[]>('/api/products', {
          params: { q: keyword },
        }).pipe(
          map((items): ViewState => ({
            status: 'success',
            keyword,
            items,
          })),
          catchError(() =>
            of<ViewState>({
              status: 'error',
              keyword,
              message: 'Không tải được kết quả.',
            }),
          ),
          startWith({
            status: 'loading',
            keyword,
          } as ViewState),
        ),
      ),
    ),
    { initialValue: { status: 'idle' } as ViewState },
  );

  search(): void {
    this.queries.next(this.rawKeyword().trim());
  }
}
~~~

Ở đây luôn chỉ có **một query hiện hành**. Khi sự kiện query B phát ra, switchMap unsubscribe request A ngay khi xử lý emission B; khi component bị destroy, toSignal dọn subscription theo owner Angular.

**Nhưng đoạn này không cache nhiều query.** Quay lại A sẽ phát một lượt GET mới, trừ khi có một data cache bên ngoài. Nếu yêu cầu chỉ hiển thị “tìm kiếm mới nhất”, đó có thể là thiết kế đơn giản và đúng nhất.

### 9.2. Nhiều entity đồng thời: global switchMap là sai

~~~typescript
// SAI nếu P-1 và P-2 cần tải đồng thời:
loadActions$.pipe(
  switchMap((id) => this.http.get<Product>('/api/products/' + id)),
);
~~~

Nếu P-2 được yêu cầu sau P-1, **P-1 bị hủy**, dù cả hai thẻ đều đang mở. Với các yêu cầu độc lập khác key, có thể dùng **mergeMap** cho song song và **map kết quả về đúng key**, đồng thời dùng requestId để bảo vệ cùng key:

~~~typescript
loadActions$.pipe(
  mergeMap(({ id, requestId }) =>
    this.http.get<Product>(
      '/api/products/' + encodeURIComponent(id),
    ).pipe(
      map((product) => ({
        id,
        requestId,
        product,
      })),
    ),
  ),
);
~~~

Đoạn này chỉ minh họa **flattening theo key**, chưa bao gồm error handling, cancellation từng key và dedup. Nếu nhiều request cùng một ID phát sinh, **mergeMap** cho phép cả hai chạy; cần **requestId guard** khi ghi state, hoặc thiết kế một lane riêng cho mỗi key.

### 9.3. groupBy + switchMap theo key: hữu ích nhưng phải quản vòng đời

~~~typescript
import {
  groupBy,
  mergeMap,
  switchMap,
} from 'rxjs';

// requestEvents$: Observable<{ key: string; ... }>.
requestEvents$.pipe(
  groupBy((event) => event.key),
  mergeMap((group$) =>
    group$.pipe(
      // Chỉ thay request cũ bên trong CÙNG một key.
      switchMap((event) => loadForEvent(event)),
    ),
  ),
);
~~~

**loadForEvent(event)** là hàm minh họa trả Observable có teardown. Hai key A và B có **hai nhóm**, nên không hủy nhau; hai event A liên tiếp trong nhóm A sử dụng switchMap để thay inner A cũ.

**Cảnh báo:** **groupBy** mặc định có thể giữ nhiều nhóm đến khi source kết thúc. Nếu key động không giới hạn và source sống lâu, phải thiết kế **durationSelector/eviction**, concurrency, cleanup và error handling phù hợp. Đôi khi **Map<key, Subscription>** hoặc một thư viện query cache mang hợp đồng rõ ràng sẽ dễ kiểm soát hơn.

### 9.4. Không dùng exhaustMap toàn cục để chống request trùng theo key

~~~typescript
loadEvents$.pipe(
  exhaustMap((request) => this.api.load(request.key)),
);
~~~

Khi request A còn chạy, **exhaustMap bỏ qua mọi request mới**, kể cả B là key hoàn toàn khác. Đây không phải “dedup theo key”, mà là **chặn toàn cục** trong lúc một inner đang hoạt động. Nếu người dùng cần tải nhiều thẻ cùng lúc, nên dùng scope theo key.

**concatMap** toàn cục cũng khiến B phải chờ A dù độc lập; đôi khi có chủ đích để giới hạn tài nguyên, nhưng không nên chọn chỉ vì muốn tránh race.

## 10. Loading và error có thể cùng tồn tại ở những key khác nhau

Một ví dụ bốn bucket:

~~~text
queries["angular", page=1]
  status = success, data = [A1, A2]

queries["rxjs", page=1]
  status = refreshing, data cũ = [R1]

entities["P-1"]
  status = error, message = "Không tải được"

entities["P-2"]
  status = loading, chưa có dữ liệu
~~~

Đây là **trạng thái hoàn toàn hợp lệ**. Nếu toàn ứng dụng có một error chung, lỗi P-1 có thể bị hiển thị trong tab P-2. Nếu có một loading chung, spinner không biết thuộc request nào.

### Chỉ báo tổng hợp là derived state

Có thể xây:

~~~typescript
const anyLoading = computed(() =>
  [...queryStates().values()].some(
    (state) =>
      state.status === 'loading' ||
      state.status === 'refreshing',
  ),
);
~~~

Tuy nhiên, đây là **đèn báo tổng hợp**, không thay **per-key status**. Một query có error không nhất thiết phải làm danh sách của query khác chuyển error.

### Trạng thái rỗng phải gắn với key

Ví dụ **success([])** ở query A không có nghĩa entity P-1 không tồn tại. Kết quả rỗng của filter A chỉ nói **không có sản phẩm nào phù hợp A**. Nếu UI chuyển sang filter B, nó phải đọc bucket B, không tái sử dụng nhãn “Không tìm thấy” từ A trừ khi B cũng resolved empty.

Với màn hình phân trang, dữ liệu trang 1 rỗng có thể có ý nghĩa khác trang 10 vượt số trang hiện tại. Nếu server trả tổng số, cursor hoặc hasNextPage, giữ metadata đó trong data payload và query key phù hợp.

## 11. Giữ dữ liệu cũ khi refresh: stale-while-revalidate có điều kiện

**Refreshing** hữu ích nếu request cùng key đã từng thành công. Khi người dùng nhấn “Làm mới” kết quả A, UI có thể tiếp tục hiển thị A cũ, nhưng cần nói rõ nó đang có khả năng **stale**.

~~~text
A: success(data_v1, receivedAt=t1)
   └─ refresh(A)
A: refreshing(data_v1, receivedAt=t1, requestId=17)
   ├─ success(data_v2) -> success(data_v2, receivedAt=t2)
   └─ error            -> error(stale=data_v1)
~~~

Không nên dùng **dữ liệu A cũ** làm kết quả chắc chắn của **key B khác**. Nếu nghiệp vụ thực sự muốn giữ UI cũ trong lúc đổi filter (để tránh nhấp nháy), cần gắn nhãn rõ **“hiển thị kết quả truy vấn trước trong lúc tải truy vấn mới”**, đồng thời cấm những thao tác chỉ hợp lệ trên dữ liệu hiện hành.

### Hai chính sách sau refresh thất bại

| Chính sách | UI | Khi thích hợp |
| --- | --- | --- |
| **Error + stale data** | Hiện cảnh báo, vẫn có danh sách cũ kèm nhãn stale | Dashboard, tham khảo, offline-friendly |
| **Error, ẩn dữ liệu cũ** | Hiện lỗi và nút retry | Dữ liệu nhạy với độ mới, thao tác đòi tính chính xác |

Đừng tự trả **[]** trong catchError chỉ để giữ stream sống rồi gọi đó là “tải thành công nhưng rỗng”. Lỗi mạng và kết quả rỗng phải là hai nhánh khác nhau.

### TTL và invalidation không thay cho nhau

- **TTL**: cho biết một snapshot còn được chấp nhận là “fresh” trong bao lâu.
- **Invalidation**: tuyên bố snapshot không còn đáng tin vì một sự kiện (ví dụ cập nhật sản phẩm) dù TTL chưa hết.
- **Refetch**: thực hiện HTTP mới.
- **Eviction**: xóa entry khỏi bộ nhớ để tránh cache không giới hạn.
- **Optimistic update**: thay đổi hiển thị trước khi server xác nhận, cần rollback/reconciliation riêng.

Một **receivedAt** dùng cho TTL không đảm bảo tính đúng nếu server cập nhật trong thời gian TTL. Khi mutation ảnh hưởng tới entity P-1, những query chứa P-1 có thể phải được invalidated hoặc cập nhật theo rule của domain.

## 12. Error, retry, cancel và request ownership

**Mỗi error phải trả về đúng bucket.** Không đặt lỗi của key A vào một global **lastError** rồi dùng nó làm thông báo trong mọi thẻ.

### Phân loại lỗi theo nghiệp vụ

| Sự kiện | Kỳ vọng về bucket | Cách xử lý |
| --- | --- | --- |
| GET A trả HTTP 500 | error[A]; B giữ nguyên | Nút retry A, telemetry phù hợp |
| GET A bị hủy do refresh A | RequestId A cũ hết hiệu lực | Lượt mới A quyết định status |
| GET A bị hủy do user đóng thẻ A | idle[A] hoặc success stale[A] tùy policy | Không báo error A là lỗi server |
| API trả HTTP 404 cho entity P-1 | error/notFound[P-1] | Phân biệt “không tồn tại” với lỗi mạng |
| Hết quyền với dữ liệu của tenant cũ | Xóa scope cache cũ | Không hiển thị stale data vượt quyền |
| HTTP A timeout | error[A], có thể retry | Không làm B chuyển error |
| HTTP A có retry nhiều lần | Một công việc logical, nhiều HTTP attempts | Đo đúng cả attempt và request state |

**Error message cho người dùng** nên có nội dung an toàn, thân thiện; không hiển thị nguyên token, URL nhạy cảm hoặc stack trace. Có thể giữ mã lỗi/metadata trong tầng telemetry riêng nếu cần hỗ trợ.

### Retry cùng key tạo một requestId mới

~~~typescript
// Sau một lần GET A lỗi:
store.refresh(queryA);

// Đây là một công việc mới cho CÙNG query key.
// Không thay query thành giá trị giả để buộc HTTP chạy.
~~~

Nếu dùng retry tự động trong RxJS:

~~~typescript
this.http.get<Product>('/api/products/P-1').pipe(
  retry({ count: 2, delay: 500 }),
);
~~~

Một **request state logical** có thể trải qua **nhiều HTTP attempts**. **requestId** đại diện một chiến dịch tải logic; **HttpTestingController** vẫn thấy các request/attempt riêng khi retry diễn ra. Nếu UI cần hiện **attempt 2/3**, đó là metadata bổ sung, không được nhầm số attempt với số key.

### Hủy ở client không chứng minh backend rollback

Với GET, unsubscribe thường phù hợp để ngừng nhận response. Với mutation POST/PATCH, **unsubscribe không cam kết server chưa ghi dữ liệu**. Đừng chọn switchMap hoặc chính sách replace một thao tác ghi chỉ để “mỗi key còn một request”: có thể mất khả năng xác định kết quả giao dịch.

Nếu một thao tác ghi phải đủ lượt, cân nhắc **concatMap**, tính idempotent, reconciliation, request IDs phía server và trạng thái giao dịch riêng. Request state **đọc dữ liệu** và state của **lệnh ghi nghiệp vụ** không cần có cùng chính sách cancellation.


## 13. Kiểm thử Angular HttpClient: đếm request và bảo vệ từng key

Một test chỉ thấy **dữ liệu cuối cùng đúng** chưa chứng minh thiết kế per-key đúng. Cần xác nhận cả:

- **Bao nhiêu request HTTP** được khởi tạo cho từng key?
- **Key A và B** có đồng thời ở trạng thái riêng không?
- **Hủy A** có để B tiếp tục không?
- **Refresh A** có hủy chính request A cũ và giữ dữ liệu A cũ không?
- **Lỗi B** có vô tình thay data/error của A không?
- Khi **owner bị destroy**, những GET đang chạy có bị hủy không?

Sử dụng **HttpTestingController** để kiểm tra network requests của **HttpClient**, không dùng request thật. Giả định **CatalogQueryStore** ở phần 6 có source file **catalog-query.store.ts**, còn kiểu/hàm query từ **query-key.ts**.

### 13.1. Test setup

~~~typescript
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

import { CatalogQueryStore } from './catalog-query.store';
import type { ProductQuery } from './query-key';

describe('CatalogQueryStore keyed requests', () => {
  let store: CatalogQueryStore;
  let http: HttpTestingController;

  const A: ProductQuery = {
    keyword: 'angular',
    category: 'all',
    page: 1,
  };

  const B: ProductQuery = {
    keyword: 'rxjs',
    category: 'all',
    page: 1,
  };

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        CatalogQueryStore,
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    store = TestBed.inject(CatalogQueryStore);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  // Các test ở những mục tiếp theo có thể đặt tại đây.
});
~~~

**Quan trọng:** thứ tự provider là **provideHttpClient()** trước **provideHttpClientTesting()**, để HTTP testing backend thay thế backend thật. Bộ test này cung cấp store trong **TestBed injector**, nên việc destroy một component không tự destroy store ở root của TestBed. Test scope riêng ở mục 13.6 sẽ dùng component-level provider.

### 13.2. Hai key chạy song song và kết thúc theo thứ tự ngược

~~~typescript
it('không để kết quả key B thay đổi loading/data của A', () => {
  const stateA = store.stateFor(A);
  const stateB = store.stateFor(B);

  store.load(A);
  store.load(B);

  const requestA = http.expectOne(
    (req) =>
      req.url === '/api/products' &&
      req.params.get('q') === 'angular',
  );

  const requestB = http.expectOne(
    (req) =>
      req.url === '/api/products' &&
      req.params.get('q') === 'rxjs',
  );

  expect(stateA().status).toBe('loading');
  expect(stateB().status).toBe('loading');

  // B kết thúc trước A.
  requestB.flush([
    { id: 'B1', name: 'RxJS', price: 200 },
  ]);

  expect(stateB().status).toBe('success');
  expect(stateA().status).toBe('loading');

  requestA.flush([
    { id: 'A1', name: 'Signals', price: 100 },
  ]);

  expect(stateA().status).toBe('success');
  expect(stateB().status).toBe('success');

  const finalA = stateA();
  const finalB = stateB();

  if (finalA.status === 'success') {
    expect(finalA.data[0].id).toBe('A1');
  }
  if (finalB.status === 'success') {
    expect(finalB.data[0].id).toBe('B1');
  }
});
~~~

Trong một số phiên bản TypeScript, gọi **stateA()** lặp lại trong một nhánh **if** không giữ được narrowing của kiểu union. Có thể lấy snapshot vào một biến local ngay trước assertion:

~~~typescript
const a = stateA();
const b = stateB();

if (a.status === 'success' && b.status === 'success') {
  expect(a.data[0].id).toBe('A1');
  expect(b.data[0].id).toBe('B1');
}
~~~

**Bất biến:** khi B hoàn tất, A vẫn loading. Một boolean **global loading** không thể biểu đạt tình huống đó; hai bucket có thể.

### 13.3. Cùng key đang pending chỉ tạo một GET

~~~typescript
it('deduplicate hai lời gọi load cùng query key', () => {
  const state = store.stateFor(A);

  store.load(A);

  // Sau chuẩn hóa, đây vẫn là cùng key.
  store.load({
    keyword: ' angular ',
    category: 'all',
    page: 1,
  });

  const request = http.expectOne(
    (req) => req.params.get('q') === 'angular',
  );

  expect(state().status).toBe('loading');

  request.flush([{ id: 'P1', name: 'Angular', price: 10 }]);

  expect(state().status).toBe('success');

  // Success vừa tải xong và còn trong TTL: không khởi tạo GET mới.
  store.load(A);
  http.expectNone('/api/products');
});
~~~

**Lưu ý:** **expectOne** báo lỗi khi có **0 hoặc hơn 1 request phù hợp**, nên nó giúp phát hiện duplicate network attempt; chỉ nhìn data của state không làm được điều đó.

### 13.4. Refresh cùng key hủy request cũ nhưng không hủy key khác

~~~typescript
it('refresh A chỉ hủy lượt cũ của A', () => {
  const stateA = store.stateFor(A);
  const stateB = store.stateFor(B);

  store.load(A);
  store.load(B);

  const oldA = http.expectOne(
    (req) => req.params.get('q') === 'angular',
  );
  const requestB = http.expectOne(
    (req) => req.params.get('q') === 'rxjs',
  );

  store.refresh(A);

  expect(oldA.cancelled).toBeTrue();
  expect(requestB.cancelled).toBeFalse();

  const newA = http.expectOne(
    (req) => req.params.get('q') === 'angular',
  );

  expect(stateA().status).toBe('loading');
  expect(stateB().status).toBe('loading');

  requestB.flush([{ id: 'B1', name: 'RxJS', price: 30 }]);
  newA.flush([{ id: 'A1', name: 'Signals', price: 40 }]);

  expect(stateA().status).toBe('success');
  expect(stateB().status).toBe('success');
});
~~~

Test này rất quan trọng vì một **global switchMap** có thể hủy request của B khi có event refresh A. **Per-key registry** giữ hai vòng đời độc lập.

### 13.5. Refresh lỗi giữ dữ liệu cũ có nhãn stale

~~~typescript
it('refresh lỗi chỉ đặt error của A, giữ snapshot A cũ', () => {
  const stateA = store.stateFor(A);
  const stateB = store.stateFor(B);

  store.load(A);
  store.load(B);

  http.expectOne(
    (req) => req.params.get('q') === 'angular',
  ).flush([{ id: 'A1', name: 'Bản A', price: 50 }]);

  http.expectOne(
    (req) => req.params.get('q') === 'rxjs',
  ).flush([{ id: 'B1', name: 'Bản B', price: 100 }]);

  store.refresh(A);

  const duringRefresh = stateA();
  expect(duringRefresh.status).toBe('refreshing');
  if (duringRefresh.status === 'refreshing') {
    expect(duringRefresh.data[0].name).toBe('Bản A');
  }

  http.expectOne(
    (req) => req.params.get('q') === 'angular',
  ).flush(
    { message: 'Server error' },
    { status: 500, statusText: 'Internal Server Error' },
  );

  const afterError = stateA();
  expect(afterError.status).toBe('error');

  if (afterError.status === 'error') {
    expect(afterError.stale?.data[0].name).toBe('Bản A');
  }

  const unaffected = stateB();
  expect(unaffected.status).toBe('success');

  if (unaffected.status === 'success') {
    expect(unaffected.data[0].name).toBe('Bản B');
  }
});
~~~

**Refreshing → error có stale** không tương đương **success**. Giao diện phải cho người dùng thấy dữ liệu A có thể đã cũ và request làm mới gặp lỗi. Lỗi của A không làm B mất kết quả.

### 13.6. Hủy theo owner: component-scoped provider

Để kiểm tra store gắn với **vòng đời component**, tạo một host riêng:

~~~typescript
import { Component, inject } from '@angular/core';
import { CatalogQueryStore } from './catalog-query.store';

@Component({
  standalone: true,
  selector: 'app-query-store-host',
  providers: [CatalogQueryStore],
  template: '',
})
export class QueryStoreHostComponent {
  readonly store = inject(CatalogQueryStore);
}
~~~

Trong một test đã cấu hình **provideHttpClient()** và **provideHttpClientTesting()**:

~~~typescript
it('hủy HTTP thuộc owner khi component bị destroy', () => {
  const fixture = TestBed.createComponent(QueryStoreHostComponent);
  const panelStore = fixture.componentInstance.store;

  panelStore.load(A);

  const pending = http.expectOne(
    (req) => req.params.get('q') === 'angular',
  );

  expect(pending.cancelled).toBeFalse();

  fixture.destroy();

  expect(pending.cancelled).toBeTrue();
});
~~~

**Vì sao không kiểm tra destroy với store lấy bằng TestBed.inject(CatalogQueryStore)?** Instance đó do **TestBed injector** sở hữu. Destroy của một component ngẫu nhiên không phải là destroy của root/TestBed injector. Muốn chứng minh owner component, phải cấp store tại component và lấy chính instance đó.

### 13.7. Cancel key A không xóa state key B

~~~typescript
it('cancel A không ảnh hưởng B', () => {
  const stateA = store.stateFor(A);
  const stateB = store.stateFor(B);

  store.load(A);
  store.load(B);

  const requestA = http.expectOne(
    (req) => req.params.get('q') === 'angular',
  );
  const requestB = http.expectOne(
    (req) => req.params.get('q') === 'rxjs',
  );

  store.cancel(A);

  expect(requestA.cancelled).toBeTrue();
  expect(stateA().status).toBe('idle');

  expect(requestB.cancelled).toBeFalse();
  expect(stateB().status).toBe('loading');

  requestB.flush([{ id: 'B1', name: 'RxJS', price: 15 }]);

  expect(stateB().status).toBe('success');
});
~~~

### 13.8. Kiểm tra query selection không làm lẫn cache

~~~typescript
it('đổi query hiện hành chỉ đổi bucket được select', () => {
  store.load(A);
  store.load(B);

  http.expectOne(
    (req) => req.params.get('q') === 'angular',
  ).flush([{ id: 'A1', name: 'Angular', price: 10 }]);

  http.expectOne(
    (req) => req.params.get('q') === 'rxjs',
  ).flush([{ id: 'B1', name: 'RxJS', price: 20 }]);

  store.select(A);
  const viewA = store.current();

  store.select(B);
  const viewB = store.current();

  expect(viewA.status).toBe('success');
  expect(viewB.status).toBe('success');

  if (viewA.status === 'success' && viewB.status === 'success') {
    expect(viewA.data[0].id).toBe('A1');
    expect(viewB.data[0].id).toBe('B1');
  }

  // Vì hai bucket vừa tải còn fresh, select không gọi GET mới.
  http.expectNone('/api/products');
});
~~~

Điều này chứng minh **active selection** không cần tạo một bản sao **global data**. UI chỉ chọn bucket phù hợp, còn cache theo key độc lập với người dùng đang xem key nào.

### 13.9. Những gì HttpTestingController không thể tự chứng minh

- **TestRequest.cancelled = true** chứng minh client đã hủy request test, không chứng minh server chưa xử lý hoặc đã rollback.
- **HttpTestingController** kiểm tra request của **HttpClient** được cấu hình qua Angular testing backend; nó **không tự chặn fetch() gốc** gọi trực tiếp trong một Promise loader.
- Test HTTP thường không phát response sau khi subscription đã unsubscribe; để chứng minh **requestId guard với nguồn không hợp tác hủy**, nên test thêm **pure reducer/state transition** hoặc fake API callback có thể phát kết quả muộn.
- Nếu dùng **retry**, số HTTP attempts có thể lớn hơn số logical requestIds; nên test cả mức network và mức state.
- Test **cache TTL** cần kiểm soát clock hoặc kiểm tra trường hợp cache còn tươi mà không suy ra hành vi sau hết hạn từ một test chạy ngay.


## 14. Mô hình cùng ý tưởng trong NgRx: entity request state theo ID

Với một feature lớn, nhiều component ở nhiều route có thể cùng dispatch hành động **loadProduct(id)**. Nếu cần action history, reducer thuần và nhiều Effects, **NgRx** là lựa chọn đáng cân nhắc.

Quy tắc không thay đổi: **state của request P-1 và P-2 phải độc lập**. Action **loadSucceeded(P-1)** chỉ được phép hoàn tất bucket P-1 **và chỉ khi requestId còn hiện hành**.

### 14.1. Actions mang id và requestId

~~~typescript
// product-entity.actions.ts
import { createActionGroup, props } from '@ngrx/store';
import type { Product } from './catalog-query.store';

export const ProductEntityActions = createActionGroup({
  source: 'Product Detail API',
  events: {
    'Load Requested': props<{
      id: string;
      requestId: number;
    }>(),
    'Load Succeeded': props<{
      id: string;
      requestId: number;
      data: Product;
      receivedAt: number;
    }>(),
    'Load Failed': props<{
      id: string;
      requestId: number;
      message: string;
    }>(),
  },
});
~~~

**Một requestId phải được cấp nhất quán trước khi dispatch Load Requested**; có thể dùng một orchestrator/command service hoặc cơ chế sinh ID được chia sẻ. Không để nhiều component tự khởi tạo bộ đếm từ 1 rồi tạo requestId trùng nhau cho cùng entity. Với cache qua nhiều phiên, requestId còn cần được gắn với **session generation/scope** hoặc reset guard để kết quả cũ không lọt vào phiên mới.

### 14.2. Reducer chỉ sửa bucket hiện hành của đúng ID

~~~typescript
// product-entity.reducer.ts
import { createReducer, on } from '@ngrx/store';
import { ProductEntityActions } from './product-entity.actions';
import type { Product } from './catalog-query.store';

export type EntityRequest =
  | { status: 'idle' }
  | { status: 'loading'; requestId: number }
  | {
      status: 'success';
      data: Product;
      receivedAt: number;
    }
  | {
      status: 'error';
      requestId: number;
      message: string;
    };

export type EntityFeatureState = {
  byId: Readonly<Record<string, EntityRequest>>;
};

export const initialEntityState: EntityFeatureState = {
  byId: {},
};

export const productEntityReducer = createReducer(
  initialEntityState,

  on(ProductEntityActions.loadRequested, (
    state,
    { id, requestId },
  ): EntityFeatureState => ({
    ...state,
    byId: {
      ...state.byId,
      [id]: { status: 'loading', requestId },
    },
  })),

  on(ProductEntityActions.loadSucceeded, (
    state,
    { id, requestId, data, receivedAt },
  ): EntityFeatureState => {
    const current = state.byId[id];

    if (
      current?.status !== 'loading' ||
      current.requestId !== requestId
    ) {
      return state; // Không chấp nhận response của lượt cũ.
    }

    return {
      ...state,
      byId: {
        ...state.byId,
        [id]: {
          status: 'success',
          data,
          receivedAt,
        },
      },
    };
  }),

  on(ProductEntityActions.loadFailed, (
    state,
    { id, requestId, message },
  ): EntityFeatureState => {
    const current = state.byId[id];

    if (
      current?.status !== 'loading' ||
      current.requestId !== requestId
    ) {
      return state;
    }

    return {
      ...state,
      byId: {
        ...state.byId,
        [id]: {
          status: 'error',
          requestId,
          message,
        },
      },
    };
  }),
);
~~~

Reducer **không gọi HTTP**, **không dùng Date.now()** và **không mutate state cũ**. Timestamp được cấp ở tầng phát action hoặc Effect để reducer vẫn là hàm thuần, dễ kiểm thử.

Ví dụ rút gọn chưa thể hiện **refreshing + stale**; nếu feature cần giữ dữ liệu cũ khi refresh, thêm nhánh **refreshing** vào EntityRequest và giữ snapshot trong action/reducer theo đúng chính sách. Không sửa kiểu state chỉ để “cho khớp” với một UI spinner global.

### 14.3. NgRx Effect cho các entity chạy song song

~~~typescript
// product-entity.effects.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, map, mergeMap, of } from 'rxjs';

import { ProductEntityActions } from './product-entity.actions';
import type { Product } from './catalog-query.store';

@Injectable()
export class ProductEntityEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(ProductEntityActions.loadRequested),
      mergeMap(({ id, requestId }) =>
        this.http.get<Product>(
          '/api/products/' + encodeURIComponent(id),
        ).pipe(
          map((data) =>
            ProductEntityActions.loadSucceeded({
              id,
              requestId,
              data,
              receivedAt: Date.now(),
            }),
          ),
          catchError(() =>
            of(ProductEntityActions.loadFailed({
              id,
              requestId,
              message: 'Không thể tải sản phẩm.',
            })),
          ),
        ),
      ),
    ),
  );
}
~~~

**mergeMap** cho phép các entity P-1/P-2 chạy song song. Nếu có **hai request cùng P-1**, cả hai vẫn chạy, nhưng reducer ở trên chỉ chấp nhận response của **requestId hiện hành**. Điều đó bảo vệ state, song **không tiết kiệm HTTP** khi cùng key bị gọi trùng; muốn dedup/cancel per-key cần thêm policy trong Effect hoặc một data service keyed.

Để giới hạn tải server, có thể dùng **mergeMap(project, concurrency)**; nhưng concurrency giới hạn tổng các request đang chạy, **không tự deduplicate từng key**. Nếu muốn hủy request cùng ID mà không ảnh hưởng ID khác, cần nhóm theo key hoặc registry tương đương và quản vòng đời nhóm.

### 14.4. Unit test chứng minh requestId guard

~~~typescript
import {
  initialEntityState,
  productEntityReducer,
} from './product-entity.reducer';
import { ProductEntityActions } from './product-entity.actions';

it('bỏ qua response của requestId cũ cho cùng entity', () => {
  const first = productEntityReducer(
    initialEntityState,
    ProductEntityActions.loadRequested({
      id: 'P-1',
      requestId: 1,
    }),
  );

  const second = productEntityReducer(
    first,
    ProductEntityActions.loadRequested({
      id: 'P-1',
      requestId: 2,
    }),
  );

  // Kết quả request 1 đến SAU khi request 2 đã bắt đầu.
  const stale = productEntityReducer(
    second,
    ProductEntityActions.loadSucceeded({
      id: 'P-1',
      requestId: 1,
      data: { id: 'P-1', name: 'Cũ', price: 100 },
      receivedAt: 100,
    }),
  );

  expect(stale).toBe(second);

  const fresh = productEntityReducer(
    stale,
    ProductEntityActions.loadSucceeded({
      id: 'P-1',
      requestId: 2,
      data: { id: 'P-1', name: 'Mới', price: 120 },
      receivedAt: 200,
    }),
  );

  expect(fresh.byId['P-1']).toEqual({
    status: 'success',
    data: { id: 'P-1', name: 'Mới', price: 120 },
    receivedAt: 200,
  });
});
~~~

Đây là ca mà **HttpTestingController với request đã unsubscribe** không biểu diễn rõ: một tác vụ ngoài có thể trả kết quả muộn, nhưng reducer vẫn có **rào chắn requestId** ở tầng state.

### Khi nào không cần NgRx?

Nếu chỉ có một panel với hai truy vấn độc lập và GET đơn giản, một service Signals có state theo key có thể đủ. NgRx thêm giá trị khi **nhiều feature/action/side effect** cần phối hợp và nhóm muốn truy vết chuyển trạng thái. **Dùng NgRx không tự làm cache đúng key hoặc tự hủy request cũ**; bạn vẫn phải chọn chính sách điều phối và invalidation.

## 15. Chuẩn hóa dữ liệu: query bucket, entity cache và các phiên bản bản ghi

Với dữ liệu lớn, lưu nguyên mảng Product trong mọi query bucket có thể dẫn tới nhiều bản sao của cùng sản phẩm.

Ví dụ:

~~~text
query A: ["P-1", "P-2", "P-3"]
query B: ["P-2", "P-4"]
detail P-2: phiên bản đầy đủ hơn với description/inventory
~~~

Một state chuẩn hóa có thể gồm:

~~~typescript
type Product = {
  id: string;
  name: string;
  price: number;
};

type QueryResult = {
  ids: readonly string[];
  total: number;
};

type CatalogState = {
  entities: Readonly<Record<string, Product>>;
  queries: Readonly<
    Record<string, RequestState<QueryResult>>
  >;
};
~~~

**entities** giữ dữ liệu theo ID, **queries** giữ **danh sách ID và trạng thái request theo query key**. Khi một request list thành công, reducer/store có thể:

1. Chuẩn hóa mỗi bản ghi vào **entities** (với merge rule rõ).
2. Lưu **ids/total** vào bucket của query tương ứng.
3. Cấp **receivedAt/version** phù hợp cho cache/query state.
4. Selector đọc **queries[key].ids** và ánh xạ qua entities để hiển thị.

### Nhưng normalization không cho phép merge tùy tiện

Một response cũ hơn có thể đến sau response mới; một list endpoint có thể không có trường description. Nếu luôn spread payload mới lên entity theo thứ tự arrival, bạn có thể ghi đè giá mới bằng giá cũ hoặc mất trường detail.

Cần xét:

- **Version/ETag/updatedAt từ server**, nếu có.
- **Field completeness**: partial list DTO khác full detail DTO.
- **Scope quyền truy cập**: tenant/user/locale và dữ liệu hiển thị theo vai trò.
- **Conflict policy**: response cũ có được phép ghi đè bản ghi mới không?
- **Optimistic changes**: khi server xác nhận, ghép/rollback bằng transactionId phù hợp.

**RequestId theo query** bảo vệ bucket query. Nó **không tự là quy tắc version cho mọi entity dùng chung**; normalized cache còn cần chính sách hợp nhất dữ liệu ở cấp entity.

### Pagination và infinite scroll

Đối với phân trang thông thường, **page** thuộc query key. Đối với infinite scroll, state có thể lưu **một danh sách page keys và thứ tự merge**. Khi page 3 trả về trước page 2, UI cần ghép theo **thứ tự trang/cursor**, không theo thời điểm request trả về.

~~~text
Page key 1 -> ids [P-1, P-2] (success)
Page key 2 -> ids [P-3, P-4] (loading)
Page key 3 -> ids [P-5, P-6] (success)

Ghép danh sách phải dựa trên page/cursor, không chỉ append
mỗi lần một response đến.
~~~

Nếu filter thay đổi trong lúc nhiều page cũ đang chạy, phải phân biệt **filter generation** trong key hoặc hủy/invalidate những page thuộc filter cũ. Không cho page cũ được append vào danh sách của filter mới.

## 16. Phạm vi owner, DI và quyền truy cập dữ liệu

Một keyed store đặt ở đâu có tác động đến **bao nhiêu consumer dùng chung**, **khi nào GET bị hủy** và **khi nào cache bị xóa**.

| Provider scope | Đặc trưng | Ví dụ hợp lý |
| --- | --- | --- |
| **Component** | Một instance cho panel và các descendant | Hai widget trong panel cần chung query cache |
| **Route/feature** | Nhiều view trong phạm vi feature truy cập state | Wizard/danh sách/chi tiết của một feature |
| **Root** | Nhiều route dùng cùng cache trong vòng đời ứng dụng | Danh mục công khai, metadata có TTL |
| **User session** (thiết kế riêng) | Cache/key/reset gắn với phiên | Dữ liệu cá nhân/tenant, hủy khi logout |

### Component-scoped service

~~~typescript
import { Component } from '@angular/core';
import { CatalogQueryStore } from './catalog-query.store';

@Component({
  standalone: true,
  selector: 'app-query-panel',
  providers: [CatalogQueryStore],
  template: '<p>Panel dùng request state riêng</p>',
})
export class QueryPanelComponent {}
~~~

Khi component này bị destroy, DestroyRef của store được cung cấp tại panel có thể dọn các HTTP còn chạy. Nếu hai panel có hai store riêng, hai query giống nhau có thể tạo **hai GET** — đúng nếu phiên cần độc lập nhưng không tối ưu nếu muốn dedup toàn cục. Có thể tách **query selection state** theo panel và **data cache** chung theo key ở service có scope rộng hơn.

### Root service không tự reset khi user đổi tài khoản

Nếu chuyển CatalogQueryStore sang **providedIn: 'root'**, các bucket và inFlight registry có thể sống qua nhiều route. Khi logout hoặc đổi tenant cần gọi **clearSession()** và cắt quyền truy cập tới dữ liệu cũ. Việc cache key có include user ID **không thay thế** xóa dữ liệu khi phiên kết thúc; một bug selector hoặc cache leak vẫn có thể lộ dữ liệu.

**Bảo mật** không chỉ là việc cất token: dữ liệu user A đang giữ trong bộ nhớ client có thể không được phép hiển thị cho user B trên cùng máy. Server phải kiểm tra quyền cho từng request; client phải quản lý cache theo phiên.

### SSR và hydration

Nếu dùng SSR và đưa kết quả HTTP vào HTML/TransferState, hãy xác định bucket thuộc người dùng nào. **Dữ liệu riêng tư** không nên được cache/serialize và chia sẻ qua nhiều phiên chỉ vì cùng query key dạng text. Trong môi trường browser, việc reload trang thường làm mới root injector; trong môi trường SSR, cần cô lập injector/state theo request để tránh cross-request leakage.

### URL state và query key

Nếu người dùng cần bookmark hoặc Back/Forward, **URL query params** nên tham gia ranh giới đầu vào cho query key. Hãy parse/validate URL, chuẩn hóa keyword/page/sort rồi tính key. Không duy trì hai nguồn sự thật độc lập — một từ URL, một từ store — rồi đồng bộ hai chiều không kiểm soát.

Ví dụ quy tắc:

~~~text
URL: /products?q=angular&page=2
      |
      v
parse + validate + normalize
      |
      v
ProductQuery { keyword: "angular", page: 2, category: "all" }
      |
      v
key -> query bucket -> request state -> template
~~~


## 17. Giới hạn cache, concurrency và quan sát vận hành

Một keyed store không thể chỉ **thêm bucket** mãi. Nếu người dùng đổi filter, page và search liên tục, số key trong cache có thể tăng không giới hạn.

### 17.1. TTL, invalidation và eviction

- **TTL**: quy định snapshot được chấp nhận là “fresh” bao lâu. Giá/tồn kho có thể có TTL khác danh mục tham chiếu.
- **Invalidation**: đánh dấu cache không đáng tin do một sự kiện (ví dụ cập nhật P-1), ngay cả khi TTL chưa hết.
- **Refetch**: thực hiện request mới.
- **Eviction**: loại entry khỏi memory (LRU, giới hạn số item, xóa sau logout).
- **Session reset**: hủy request đang chạy và xóa toàn bộ bucket thuộc user/tenant cũ.

Không xóa cache entry mà **bỏ quên HTTP in-flight**, vì callback muộn có thể hồi sinh bucket vừa bị invalidated nếu thiếu requestId guard. Trong ví dụ store ở phần 6, **invalidate(raw)** hủy subscription của key trước khi xóa cache, còn **clearSession()** hủy mọi job rồi xóa toàn bộ state.

### 17.2. Giới hạn network concurrency khác với deduplicate

~~~text
50 key entity khác nhau -> có thể tạo 50 HTTP GET cùng lúc.

Hai điều kiện độc lập:
  dedup:         một key P-1 đang pending chỉ một GET.
  concurrency:   toàn feature chỉ N GET hoạt động cùng lúc.
~~~

**mergeMap(project, N)** giúp giới hạn số inner Observable đồng thời trong một pipeline. Nhưng giới hạn concurrency không tự giải quyết **duplicate key**, cũng không tự hủy các request đã vào hàng đợi khi người dùng chuyển màn hình. Thiết kế queue có thể cần ưu tiên key trong viewport, bỏ key không còn consumer và tránh starvation.

### 17.3. Đo đúng logical load, network attempt và consumer

| Chỉ số | Vì sao quan trọng? |
| --- | --- |
| **query/entity key** được làm sạch | Biết request state thuộc nhóm nào |
| **requestId** | Biết kết quả thuộc lượt tải nào của cùng key |
| **consumer count** | Ai đang xem dữ liệu? Có thể cần ref counting |
| **source subscriptions** | Nguồn RxJS bị subscribe bao nhiêu lần |
| **HTTP attempts** | Retry có thể tạo nhiều request cho một logical load |
| **cache hits / dedup events** | Đo khả năng giảm network thực tế |
| **startedAt / receivedAt / duration** | Đo latency và freshness |
| **success/error/cancel** | Không hiểu teardown thành thành công |
| **owner/scope** | Truy vết subscription sống lâu hơn view |

Không ghi raw token, dữ liệu cá nhân hoặc query nhạy cảm vào logs chỉ để đếm key. Có thể hash/ẩn danh key và dùng correlation ID server riêng. **HTTP unsubscribe** không chứng minh backend chưa xử lý request.

## 18. Anti-pattern và quy trình chẩn đoán lỗi

| Dấu hiệu | Sai lầm thường gặp | Sửa ở đâu? |
| --- | --- | --- |
| Spinner của P-1 tắt khi P-2 hoàn tất | Dùng một **global isLoading** | State **per entity ID** |
| Lỗi query A hiển thị trong query B | Một biến **error** dùng chung | **error[key]**, selector theo key |
| Trang 1 và 2 dùng cùng dữ liệu | Key bỏ **page/pageSize/sort** | Hàm normalize/key |
| Query quay lại A mà nhận B | State current không gắn với key | Selector current = stateByKey[selectedKey] |
| GET A cũ ghi đè refresh A mới | Chỉ so key, không so generation | **requestId** guard |
| Mở P-2 làm P-1 bị abort | **switchMap toàn cục** | Phân tách lane theo key |
| GET cùng key bị gọi hai lần | Hai observable/service instance | **dedup inFlight** hoặc cache dùng chung |
| Map đổi nhưng computed không chạy | **Map.set** trực tiếp vào Signal | Tạo **new Map(old)** |
| GET lỗi hiển thị “Không có kết quả” | catchError trả **[]** | Error state riêng |
| Hủy một consumer dừng nguồn của consumer khác | Ownership sai | Dùng sharing/refCount hoặc owner chung |
| Cache root còn dữ liệu user A khi user B login | Thiếu session scope/reset | Key theo scope và **clearSession** |
| Response list cũ làm mất field detail | Merge normalized entity sai | Field completeness/version policy |
| Dữ liệu trang 3 hiển thị trước trang 2 | Merge theo arrival | Ghép theo page/cursor |
| Memory tăng theo số filter | Không có eviction | TTL/LRU và giới hạn cache |
| POST bị hủy tưởng đã rollback | Nhầm client unsubscribe và giao dịch | Idempotency/reconciliation phía server |

### Cùng key nhưng khác requestId

~~~text
t0  load P-1, requestId 41
t1  refresh P-1, requestId 42
t2  response 42: price = 120  -> success(P-1, 120)
t3  callback 41: price = 100  -> PHẢI BỎ QUA
~~~

**Cả hai response đều có entity id P-1**, vì vậy chỉ kiểm tra **response.id === selectedId** là chưa đủ. Cần quyền ghi theo **requestId** hoặc chính sách latest-wins tương đương.

### Quy trình debug ngắn

1. In danh sách **key** và **requestId** tại lúc request bắt đầu.
2. Kiểm tra kết quả được ghi vào **bucket nào**; có bị ghi vào state toàn cục không?
3. Với cùng key, có bao nhiêu GET đang pending và ai được phép ghi?
4. Khi cancel, có unsubscribe **đúng key** và clear inFlight entry không?
5. Đối chiếu số **HTTP attempts** với **logical loads** (có retry không?).
6. Xác nhận **status** còn đúng sau khi B hoàn tất trước A.
7. Kiểm tra TTL/session/normalization trước khi kết luận server trả dữ liệu sai.

## 19. Bài tập tình huống và tự đối chiếu

### Bài tập A — Hai thẻ độc lập

Trang có P-1 và P-2. Cả hai phát GET tại 0 ms. P-2 trả lúc 100 ms; P-1 vẫn pending tới 400 ms.

**Yêu cầu:** Trạng thái lúc 150 ms là gì? Tại sao một boolean loading chung không đúng?

**Tự đối chiếu:** **state[P-2] = success** và **state[P-1] = loading**. Một boolean global có thể bị đặt false khi P-2 trả, khiến spinner P-1 biến mất dù còn request.

### Bài tập B — Key bỏ qua trang

Hai GET tìm “angular” ở trang 1 và 2 cùng cache dưới key “angular”.

**Yêu cầu:** Chỉ ra lỗi và đề xuất key.

**Tự đối chiếu:** Hai tập kết quả bị ghi vào cùng bucket. Key phải chứa **keyword, category, page, sort/pageSize** nếu các chiều đó ảnh hưởng response. Ví dụ **JSON.stringify(['angular','all',1,'price'])** khác **JSON.stringify(['angular','all',2,'price'])**.

### Bài tập C — Cùng key, response cũ đến sau

~~~text
load P-1 với requestId 7
refresh P-1 với requestId 8
response 8 -> giá 120
callback 7 -> giá 100
~~~

**Yêu cầu:** Kết quả cuối nào hợp lệ? So sánh gì trước khi ghi?

**Tự đối chiếu:** **Giá 120**. Callback của requestId 7 đã mất quyền ghi, dù entity key vẫn là P-1. Phải kiểm tra **key và requestId hiện hành**, không chỉ so id của sản phẩm.

### Bài tập D — Refresh lỗi có dữ liệu cũ

Bucket A đã success(data_v1). Refresh A bị HTTP 503.

**Yêu cầu:** Khi nào giữ data_v1? Phải hiển thị trạng thái nào?

**Tự đối chiếu:** Có thể hiển thị **error với stale=data_v1**, kèm thông báo làm mới thất bại và nhãn dữ liệu cũ; hoặc ẩn data_v1 nếu nghiệp vụ cần dữ liệu chắc chắn mới. Không biến lỗi thành **success([])**.

### Bài tập E — Cancel A khi B vẫn chạy

A và B đang loading; user đóng panel A.

**Yêu cầu:** Test những bất biến nào?

**Tự đối chiếu:** **requestA.cancelled = true**, **requestB.cancelled = false**, state[A] về idle/snapshot cũ theo policy, state[B] vẫn loading, rồi B có thể hoàn tất success. Không được dùng unsubscribe toàn cục phá request B.

### Bài tập F — Entity xuất hiện ở nhiều danh sách

P-1 có trong query A và B. API detail trả **description**, nhưng list GET cũ chỉ trả **id/name**.

**Yêu cầu:** Có nên ghi nguyên list item đè entity detail không?

**Tự đối chiếu:** Không. Cần **merge rule theo field completeness và version**, hoặc tách summary/detail cache. Query key và requestId không thay thế version guard ở entity normalized cache.

### Bài tập G — Logout và tenant

User A xem order 10. A logout, B login trong cùng tab; B cũng có order ID 10 nhưng thuộc tenant khác.

**Yêu cầu:** Hai biện pháp client tối thiểu là gì?

**Tự đối chiếu:** Phân vùng **key/scope theo user/tenant** khi dữ liệu phụ thuộc quyền; **hủy request và xóa cache của phiên A** lúc logout. Kiểm tra quyền trên server vẫn là bắt buộc.

### Bài tập H — Retry và số HTTP thật

GET có **retry({ count: 2 })**, hai attempt đầu lỗi, attempt thứ ba thành công.

**Yêu cầu:** Bao nhiêu logical load và network attempts?

**Tự đối chiếu:** Có thể có **một logical load/requestId** nhưng **ba HTTP attempts**. Test ở tầng HttpTestingController/interceptor nếu muốn đo network; không chỉ đếm trạng thái loading.

### Bài tập I — Chọn switchMap hay keyed store

Một ô search chỉ cần kết quả mới nhất, không cần cache. Dashboard khác hiển thị tám thẻ entity đồng thời và muốn nhớ kết quả mỗi thẻ.

**Yêu cầu:** Chọn mô hình cho từng trường hợp.

**Tự đối chiếu:** Search đơn giản dùng **switchMap + một view state hiện hành** là đủ. Dashboard cần **per-entity request state**, hỗ trợ nhiều key đồng thời, dedup/refresh/cancel theo key và TTL/eviction; không nhất thiết dùng NgRx nếu service Signals đáp ứng.

### Bài tập J — Thao tác thanh toán

Người dùng gửi hai lệnh thanh toán; implementation dùng **switchMap** để “chỉ còn request cuối”.

**Yêu cầu:** Vì sao nguy hiểm và request state per-key có đủ không?

**Tự đối chiếu:** Unsubscribe không cam kết server chưa xử lý lệnh đầu. Cần **idempotency key, chống gửi trùng hoặc queue** theo hợp đồng và xác nhận kết quả từ server. Read request state per-key không thay thế state giao dịch.

## 20. Checklist thiết kế request state theo key

1. **Key thuộc truy vấn hay entity nào?** Đã bao gồm toàn bộ chiều ảnh hưởng response chưa?
2. Query có được **normalize đúng hợp đồng server** và không gộp hai yêu cầu khác nhau không?
3. **User/tenant/permission/locale** có ảnh hưởng tới identity và cache key không?
4. **RequestId/generation** có phân biệt các lượt tải liên tiếp của cùng key không?
5. Có tách **idle, loading, success, refreshing, error** và cancel theo chính sách không?
6. **Success([])** có khác **idle/error** không?
7. UI có đọc **stateFor(key)** hoặc selector current đúng key không?
8. Với cùng key, đã chọn **dedup / replace / queue** rõ ràng chưa?
9. Với hai key khác nhau, có tránh global switchMap/exhaustMap khi phải chạy song song không?
10. Cancel/refresh A có dọn **đúng HTTP A** mà không tác động B không?
11. Callback đến muộn của cùng key có bị **requestId guard** loại bỏ không?
12. Có dùng **finalize** đúng nghĩa teardown, không đánh dấu success khi unsubscribe không?
13. Error có được đưa vào **đúng bucket**, với thông điệp an toàn không?
14. Khi refresh thất bại, có chính sách giữ/ẩn stale data và gắn nhãn rõ chưa?
15. TTL, invalidation, eviction và concurrency limit có được quy định theo domain không?
16. Normalized entity cache có **merge/version/field completeness** policy không?
17. Phân trang có ghép dữ liệu theo **page/cursor** thay vì arrival không?
18. **DestroyRef/owner** của store có đúng vòng đời yêu cầu không?
19. Khi logout/đổi tenant, có **hủy inflight và clear cache cũ** không?
20. Với SSR, có cô lập dữ liệu giữa user/request và tránh serialize dữ liệu riêng tư sai không?
21. Mutation POST/PATCH/DELETE có chính sách **idempotency/reconciliation** riêng không?
22. Test có phủ **hai key song song, một key dedup, refresh, error, cancel, destroy, cache hit và requestId cũ** không?
23. Telemetry có phân biệt **consumer, logical load, HTTP attempt, cache hit và cancel** không?

## 21. Kết luận: request state cần có danh tính

Thiết kế HTTP phản ứng bắt đầu từ câu hỏi **“trạng thái này thuộc yêu cầu nào?”**. Với một tìm kiếm hiện hành, **switchMap + một view state** có thể đơn giản và đúng nhất. Khi nhiều truy vấn hoặc thực thể cần tồn tại đồng thời, mỗi bucket phải có **key riêng**, mỗi lượt tải cần **requestId** và có chính sách rõ cho **cache, refresh, retry, cancel, invalidation và vòng đời owner**.

~~~text
Input/URL/Entity ID
      |
      v
Normalize -> Query/Entity KEY
      |
      +---> Read per-key state (idle/loading/success/error)
      |
      v
Decide policy: dedup / refresh / cache hit / cancel
      |
      v
Create requestId + HttpClient GET
      |
      +---> Complete / Error / Canceled
      |             |
      |             v
      |       Check key + requestId still current
      |             |
      |             v
      |       Update ONLY matching bucket
      |
      v
Angular template / Signal / NgRx selector for selected KEY
~~~

**Signals** giữ và dẫn xuất trạng thái, **RxJS** điều phối công việc và hủy theo key, còn **NgRx** phù hợp khi nhiều feature cần action/reducer/effect chung để truy vết. Dù chọn công cụ nào, **không để request A thay mặt B báo loading/error/data, và không để response cũ của cùng key ghi đè response mới**.

Các ví dụ trong bài minh họa hợp đồng thiết kế và test; QA nội dung chuyên môn cùng chạy kiểm thử tích hợp thuộc bước kiểm tra tiếp theo của quy trình.











