# `mergeMap` để xử lý đồng thời với mức concurrency được kiểm soát

Trong **ANGULAR_REACTIVE_PROGRAMMING**, ứng dụng Angular thường nhận một luồng ID, action hoặc sự kiện, rồi khởi chạy công việc bất đồng bộ cho từng giá trị: lấy thông tin nhiều sản phẩm, tải từng tệp, gọi API cho các tác vụ độc lập hoặc đồng bộ dữ liệu. Nếu xử lý tuần tự, tổng thời gian có thể kéo dài; nếu khởi chạy tất cả cùng lúc, trình duyệt và máy chủ có thể bị quá tải. Toán tử **RxJS `mergeMap`** cho phép nhiều tác vụ đang hoạt động đồng thời và đặt giới hạn cho số tác vụ đó.

Bài học thuộc chương **Luồng bậc cao**: nguồn ngoài phát giá trị, mỗi giá trị được ánh xạ thành một **Observable bên trong** (*inner Observable*), rồi các lần phát từ inner được hợp nhất thành một luồng kết quả. Trọng tâm là chọn mức **concurrency**, hiểu chính xác hàng đợi, thứ tự phát, xử lý lỗi và hủy subscription, sau đó áp dụng với **Signals, RxJS và NgRx**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa `map` tạo `Observable<Observable<T>>` và `mergeMap` gộp các inner thành `Observable<T>`.
2. Dự đoán thời điểm bắt đầu, số inner đang chạy và thứ tự kết quả khi sử dụng `mergeMap(project, concurrency)`.
3. Chọn mức concurrency phù hợp khi gọi HTTP độc lập, hiểu rằng giới hạn này **không phải** giới hạn tổng số phần tử chờ trong bộ nhớ.
4. Đặt `catchError`, `takeUntilDestroyed` và cơ chế chia sẻ subscription đúng vị trí để giữ luồng hoạt động hoặc hủy tác vụ theo vòng đời Angular.
5. Phân biệt `mergeMap` với `concatMap`, `switchMap` và `exhaustMap` theo chính sách xử lý công việc.
6. Viết kiểm thử kiểm tra kết quả đến khác thứ tự, giới hạn đồng thời và hành vi hủy.

## 2. Vì sao cần Observable bậc cao?

Giả sử `ids$` phát `101`, `102`, `103`, còn `http.get` trả một Observable cho mỗi ID. Dùng `map` sẽ tạo **luồng phát ra các luồng**, chưa tự theo dõi kết quả HTTP:

```ts
import { HttpClient } from '@angular/common/http';
import { Observable, map, mergeMap } from 'rxjs';

interface ProductDto {
  id: number;
  title: string;
}

function demonstrate(ids$: Observable<number>, http: HttpClient) {
  const nested$: Observable<Observable<ProductDto>> = ids$.pipe(
    map(id => http.get<ProductDto>('/api/products/' + id))
  );

  const products$: Observable<ProductDto> = ids$.pipe(
    mergeMap(id => http.get<ProductDto>('/api/products/' + id))
  );

  return { nested$, products$ };
}
```

- `map` chỉ biến `id` thành `Observable<ProductDto>`, rồi phát **đối tượng Observable** đó.
- `mergeMap` vừa tạo inner Observable, vừa đăng ký vào inner để nhận các `ProductDto`, rồi chuyển chúng xuống subscriber của `products$`.
- Khi có nhiều inner, `mergeMap` có thể **giữ nhiều subscription inner cùng hoạt động**. Giá trị kết quả được phát khi từng inner phát, không đợi những inner được tạo trước.

Mô hình:

```text
Nguồn ngoài:       101 ── 102 ── 103 ──────────────── |
                     │     │      │
             project │     │      │
                     ▼     ▼      ▼
Inner HTTP:       [GET101] [GET102] [GET103]
                       ╲     │     ╱
                        ╲    │    ╱
mergeMap kết quả:       ProductDto theo thời điểm hoàn thành
```

Phép biến đổi ở đây là **động**: giá trị từ nguồn ngoài tạo ra công việc mới. Nếu chỉ muốn biến đổi dữ liệu đồng bộ `ProductDto → ProductVm`, dùng `map` bên trong inner là phù hợp; không cần thêm một tầng flattening.

## 3. `mergeMap(project, concurrency)` hoạt động thế nào?

Hình thức thường dùng trong RxJS:

```ts
import { mergeMap } from 'rxjs';

// Hình thức sử dụng: source$.pipe(mergeMap(project, concurrency))
const result$ = source$.pipe(
  mergeMap(value => createInnerObservable(value), 3)
);
```

Ví dụ trên giả định `source$` và `createInnerObservable` được định nghĩa ở nơi sử dụng. Tham số:

- **`project`**: hàm nhận mỗi giá trị từ outer stream, trả về một Observable hoặc đầu vào có thể chuyển thành Observable như Promise/Iterable. Trong thực hành Angular, thường trả về `HttpClient.get()`.
- **`concurrency`**: số inner subscription tối đa được phép cùng hoạt động **trong một subscription của pipeline**. Chọn số nguyên dương hữu hạn, ví dụ `2`, `3` hoặc `4`.
- **Mặc định** khi bỏ tham số: `Infinity`, tức RxJS không đặt giới hạn đồng thời ở toán tử này.

Quy trình đối với `concurrency = 2`:

1. Outer phát A, `mergeMap` đăng ký inner A.
2. Outer phát B, `mergeMap` đăng ký inner B: đang có hai inner.
3. Outer phát C và D khi cả hai inner chưa xong: các giá trị C, D **đợi trong hàng đợi nội bộ**.
4. Khi B hoàn thành, một suất trống xuất hiện: `mergeMap` lấy C ra xử lý và đăng ký inner C.
5. Khi inner kế tiếp kết thúc, D được đưa vào xử lý. Kết quả từ mọi inner đang hoạt động được phát ngay khi chúng đến.

Giới hạn concurrency tính theo **inner đang được subscribe**, không phải tổng số request đã từng gửi, tổng số outer value hoặc tổng số subscriber của cả ứng dụng.

### 3.1. Một timeline có thể tính bằng tay

```ts
import { from, map, mergeMap, timer } from 'rxjs';

interface Job {
  id: string;
  durationMs: number;
}

const jobs: readonly Job[] = [
  { id: 'A', durationMs: 400 },
  { id: 'B', durationMs: 100 },
  { id: 'C', durationMs: 150 },
  { id: 'D', durationMs: 80 }
];

from(jobs).pipe(
  mergeMap(job =>
    timer(job.durationMs).pipe(map(() => job.id)),
    2
  )
).subscribe(id => console.log('Hoàn thành:', id));

// Với bộ lập lịch lý tưởng, thứ tự kết quả: B, C, D, A.
```

`from(jobs)` phát A, B, C, D đồng bộ tại thời điểm gần `t = 0`. Vì concurrency bằng 2, chỉ **A và B bắt đầu ngay**:

| Thời điểm tương đối | Inner hoàn thành | Inner mới bắt đầu | Đang hoạt động sau mốc |
| --- | --- | --- | --- |
| `0 ms` | — | A (400 ms), B (100 ms) | A, B; C và D đang chờ |
| `100 ms` | B | C (150 ms) | A, C |
| `250 ms` | C | D (80 ms) | A, D |
| `330 ms` | D | — | A |
| `400 ms` | A | — | Không còn; pipeline hoàn thành |

Do đó thứ tự phát **B → C → D → A**, khác thứ tự gốc **A → B → C → D**. `mergeMap` không tự sắp xếp lại kết quả để giống thứ tự nguồn ngoài. Đây là hành vi dự kiến và là điểm quan trọng khi cập nhật giao diện.

### 3.2. Khi nào toàn bộ luồng hoàn thành?

Thông thường, kết quả của `mergeMap` hoàn thành sau khi **outer đã hoàn thành**, **hàng đợi đã được xử lý** và **mọi inner đang chạy đã hoàn thành**. Nếu outer là `interval()` vô hạn hoặc có inner vô hạn không hoàn thành, luồng kết quả sẽ không tự hoàn thành.

```ts
import { from, interval, mergeMap, take } from 'rxjs';

// Mỗi inner là nguồn vô hạn; hai inner đầu có thể giữ cả hai suất mãi.
const stuck$ = from([1, 2, 3]).pipe(
  mergeMap(() => interval(1_000), 2)
);

// Sửa theo mục đích: mỗi inner chỉ lấy 2 tick rồi hoàn thành.
const finite$ = from([1, 2, 3]).pipe(
  mergeMap(() => interval(1_000).pipe(take(2)), 2)
);
```

Trong `stuck$`, inner của `1` và `2` không kết thúc, vì thế giá trị `3` tiếp tục nằm trong hàng đợi và không bao giờ được xử lý. Với công việc vốn là luồng dài hạn (WebSocket, sự kiện DOM, `interval`), cần chủ động xác định điều kiện kết thúc hoặc chọn cách tổ chức khác.

## 4. Concurrency là giới hạn công việc đang chạy, không phải backpressure

`mergeMap(..., 3)` cho phép tối đa ba inner subscription đồng thời **mỗi lần subscribe vào pipeline đó**. Khi outer phát nhanh hơn khả năng xử lý, những outer value chưa được phục vụ vẫn có thể tích lũy trong **hàng đợi không có giới hạn cố định** do `mergeMap` quản lý.

Ví dụ một đầu vào phát 10.000 job trong vài mili giây, trong khi mỗi HTTP mất 2 giây: với concurrency bằng 3, chỉ ba HTTP được khởi chạy lúc đầu nhưng hàng nghìn job còn lại vẫn có thể tồn tại trong bộ nhớ. Thời gian chờ của job cuối có thể rất lớn.

Vì vậy, khi chọn concurrency cần cân nhắc hai giới hạn khác nhau:

- **Số công việc đang chạy**: `mergeMap(project, N)` kiểm soát được, với điều kiện tất cả công việc liên quan đều đi qua **cùng một subscription/pipeline**.
- **Số công việc được nhận vào và chờ**: cần kiểm soát ở nguồn hoặc kiến trúc hàng đợi bằng phân trang, giới hạn số job, rate limiting, queue bền vững, hoặc cơ chế từ chối/backoff theo nghiệp vụ.

Mức `N` không có giá trị tốt cho mọi hệ thống. Với HTTP, cân nhắc giới hạn từ backend, số kết nối trình duyệt, độ nặng mỗi request, thời gian xử lý và yêu cầu tài nguyên. Đặt `N` nhỏ giúp hạn chế đột biến; nhưng nếu quá nhỏ có thể tăng độ trễ tổng. Hãy đo ở môi trường thực tế trước khi tăng mức song song.

### 4.1. Nguy cơ tạo nhiều giới hạn độc lập

```ts
const batch$ = from(jobs).pipe(
  mergeMap(job => runJob(job), 3)
);

// Hai subscriber vào cùng Observable cold có thể tạo hai lần thực thi:
batch$.subscribe();
batch$.subscribe();
```

Ở đây `jobs` và `runJob` đại diện cho dữ liệu và hàm tạo inner đã có sẵn. Nếu `runJob` thực hiện HTTP cold, hai subscription có thể tạo **hai lần gọi cho cùng job**; mỗi lần có giới hạn 3, dẫn đến **tối đa 6 inner đang chạy**. Khi nghiệp vụ yêu cầu một tập công việc dùng chung, cần một instance và một cơ chế chia sẻ phù hợp, chẳng hạn `share()` hoặc giữ state/công việc trong service có chủ sở hữu duy nhất. Đừng mặc định rằng mỗi nơi gọi cùng hàm tạo stream sẽ dùng chung hàng đợi.

## 5. So sánh với `concatMap`, `switchMap` và `exhaustMap`

Bốn toán tử đều *flatten* các Observable con, nhưng xử lý một nguồn ngoài phát nhanh theo những chính sách khác nhau.

| Operator | Khi inner cũ còn chạy và outer phát giá trị mới | Số inner đồng thời | Trường hợp điển hình |
| --- | --- | --- | --- |
| `mergeMap(project, N)` | Chạy ngay nếu còn suất; nếu hết suất thì đưa vào hàng đợi. | Tối đa `N`. | Nhiều tác vụ độc lập, cần xử lý tất cả, cho phép kết quả khác thứ tự. |
| `concatMap(project)` | Xếp hàng đợi đến khi inner trước hoàn thành. | 1. | Ghi thay đổi cần giữ thứ tự, tránh request chồng nhau. |
| `switchMap(project)` | Hủy subscription inner cũ để chuyển sang inner mới. | 1 inner được theo dõi tại một thời điểm. | Tìm kiếm hoặc dữ liệu mà chỉ kết quả mới nhất còn giá trị. |
| `exhaustMap(project)` | Bỏ qua giá trị outer mới cho đến khi inner hiện tại hoàn thành. | 1. | Tránh gửi nhiều lần khi đang xử lý một thao tác, như nút xác nhận. |

**`concatMap(project)` tương đương về chính sách tuần tự với `mergeMap(project, 1)`**, nhưng dùng `concatMap` giúp người đọc nhận ra mục tiêu duy trì thứ tự và một tác vụ tại một thời điểm.

Tình huống chọn operator:

- **Tải dữ liệu 30 ID độc lập:** `mergeMap(..., 4)` giúp xử lý nhiều ID cùng lúc, giới hạn bốn request. Nếu cần hiện kết quả theo đúng thứ tự ID, phải thêm bước sắp xếp.
- **Tìm kiếm khi người dùng gõ liên tục:** `switchMap` thường phù hợp hơn; kết quả tìm từ khóa cũ không nên ghi đè kết quả mới.
- **Ghi nhiều thay đổi vào cùng bản ghi theo thứ tự:** thường chọn `concatMap` để tránh request đến server đảo thứ tự; `mergeMap` có thể gây race.
- **Ngăn người dùng bấm “Thanh toán” nhiều lần trong khi đang gửi:** `exhaustMap` có thể bỏ qua các lần bấm bổ sung cho đến khi request trước xong.

Việc hủy subscription trong `switchMap` hoặc khi component bị hủy thường hủy HTTP đang chờ ở phía client, nhưng **không bảo đảm server chưa nhận hoặc chưa xử lý**. Khi gọi API ghi dữ liệu, phải xét idempotency và chính sách nghiệp vụ thay vì coi unsubscribe là hoàn tác.

## 6. Ví dụ Angular: tải nhiều sản phẩm, giới hạn ba request

Một màn hình có danh sách ID và muốn hiển thị kết quả ngay khi từng sản phẩm về. `HttpClient.get` trả Observable cold: chỉ khi inner được subscribe thì request mới bắt đầu.

### 6.1. Định nghĩa dữ liệu và kết quả

```ts
// product-lookup.model.ts
export interface ProductDto {
  id: number;
  name: string;
  priceVnd: number;
}

export interface ProductVm {
  id: number;
  label: string;
  formattedPrice: string;
}

export type LookupResult =
  | { kind: 'success'; id: number; product: ProductVm }
  | { kind: 'failure'; id: number; message: string };

const vndFormatter = new Intl.NumberFormat('vi-VN', {
  style: 'currency',
  currency: 'VND'
});

export function toProductVm(dto: ProductDto): ProductVm {
  return {
    id: dto.id,
    label: dto.name.trim(),
    formattedPrice: vndFormatter.format(dto.priceVnd)
  };
}
```

Đầu ra dạng union có thuộc tính `kind` giúp UI phân biệt dữ liệu thành công và lỗi của **từng ID**. Không cần ném lỗi làm dừng toàn bộ luồng chỉ vì một sản phẩm không tải được.

### 6.2. Service thực thi ba request cùng lúc

```ts
// products-api.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, catchError, from, map, mergeMap, of } from 'rxjs';
import {
  LookupResult, ProductDto, toProductVm
} from './product-lookup.model';

@Injectable({ providedIn: 'root' })
export class ProductsApiService {
  private readonly http = inject(HttpClient);

  loadMany(ids: readonly number[]): Observable<LookupResult> {
    return from(ids).pipe(
      mergeMap(id =>
        this.http.get<ProductDto>('/api/products/' + id).pipe(
          map((dto): LookupResult => ({
            kind: 'success',
            id,
            product: toProductVm(dto)
          })),
          catchError(() => of<LookupResult>({
            kind: 'failure',
            id,
            message: 'Không thể tải sản phẩm'
          }))
        ),
        3
      )
    );
  }
}
```

Cách đọc pipeline: `from(ids)` phát từng ID; mỗi giá trị được biến thành HTTP cold; `mergeMap(..., 3)` giữ tối đa ba request đồng thời; `map` biến DTO thành dữ liệu giao diện; `catchError` **bên trong từng inner** biến lỗi một request thành kết quả `failure` để các ID khác tiếp tục.

Do các inner hoàn thành theo thứ tự bất kỳ, `loadMany` phát `LookupResult` ngay khi từng request xong; **không cam kết đúng thứ tự `ids`**. Generic `http.get<ProductDto>` giúp TypeScript kiểm tra lúc biên dịch nhưng không xác thực JSON tại runtime. Với API không đáng tin cậy, cần thêm kiểm tra dữ liệu trước khi chuyển DTO.

### 6.3. Component cập nhật Signals và hủy batch cũ

Giả sử người dùng chọn một nhóm ID mới khi nhóm cũ còn đang tải. Ta có **hai cấp chính sách**: `mergeMap` xử lý song song *các ID trong một nhóm*, còn `switchMap` ở cấp *nhóm được chọn* chỉ giữ nhóm mới nhất.

```ts
// product-batch.component.ts
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject, switchMap, tap } from 'rxjs';
import { ProductsApiService } from './products-api.service';
import { LookupResult } from './product-lookup.model';

@Component({
  selector: 'app-product-batch',
  standalone: true,
  template: `
    <button type="button" (click)="load([101, 102, 103, 104])">
      Tải bốn sản phẩm
    </button>
    <p>Đã nhận {{ results().length }} kết quả</p>
    @for (item of results(); track item.id) {
      <p>{{ item.kind }}: {{ item.id }}</p>
    }
  `
})
export class ProductBatchComponent {
  private readonly api = inject(ProductsApiService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly selectedIds$ = new Subject<readonly number[]>();

  readonly results = signal<readonly LookupResult[]>([]);

  constructor() {
    this.selectedIds$.pipe(
      tap(() => this.results.set([])),
      switchMap(ids => this.api.loadMany(ids)),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(result =>
      this.results.update(current => [...current, result])
    );
  }

  load(ids: readonly number[]): void {
    this.selectedIds$.next(ids);
  }
}
```

Nếu người dùng bấm tải nhóm ID mới, `switchMap` hủy subscription của `loadMany` trước đó, bao gồm các HTTP inner đang chạy và ID còn đợi trong hàng đợi cũ. `takeUntilDestroyed` đặt **sau toàn bộ `switchMap`** để khi component bị hủy, subscription kết quả và các inner hiện tại đều được dọn.

Điểm đáng chú ý về thứ tự operator: nếu viết `source$.pipe(takeUntilDestroyed(destroyRef), mergeMap(...))`, việc hoàn thành upstream khi component hủy **có thể vẫn chờ các inner hoàn thành**; đặt hủy ở cuối pipeline khi muốn ngắt toàn bộ công việc. Với ví dụ này, Signal `results` hiển thị thứ tự hoàn thành của request. Nếu UI cần thứ tự ID ban đầu, phải gắn chỉ số để sắp xếp hoặc đợi nhận đủ kết quả.

## 7. Giữ thứ tự đầu ra khi cần

`mergeMap` được chọn vì khả năng chạy đồng thời; việc kết quả đến khác thứ tự là một phần của thiết kế. Nếu nghiệp vụ yêu cầu **một mảng cuối theo thứ tự input** và input hữu hạn, giữ chỉ số gốc rồi thu kết quả bằng `toArray`:

```ts
import { Observable, from, map, mergeMap, toArray } from 'rxjs';

interface Row {
  id: number;
  title: string;
}

// Hàm trả Observable<Row> cho một ID, ví dụ HttpClient.get<Row>().
declare function loadRow(id: number): Observable<Row>;

function loadOrdered(ids: readonly number[]): Observable<readonly Row[]> {
  return from(ids.map((id, index) => ({ id, index }))).pipe(
    mergeMap(({ id, index }) =>
      loadRow(id).pipe(map(row => ({ index, row }))),
      3
    ),
    toArray(),
    map(results =>
      results.sort((a, b) => a.index - b.index).map(item => item.row)
    )
  );
}
```

Ở đây `toArray()` chỉ phát khi toàn bộ outer và inner hoàn thành. Vì đầu vào là một mảng ID hữu hạn và mỗi `loadRow` phải hoàn thành, cách này phù hợp để dựng một báo cáo cuối cùng. Với stream vô hạn, `toArray` sẽ không phát; với lỗi HTTP chưa xử lý, cả batch sẽ thất bại. Nếu cần kết quả từng phần ngay khi đến, hãy phát từng `{ index, result }` và sắp xếp phía component/store thay vì chờ `toArray`.

Không dùng `concatMap` chỉ để lấy thứ tự đầu ra nếu yêu cầu vẫn cần chạy đồng thời: nó làm mất lợi ích song song. Ngược lại, nếu tác vụ **phụ thuộc lẫn nhau** hoặc phải ghi theo thứ tự, `concatMap` có thể là lựa chọn đúng hơn.

## 8. Phát lỗi, hủy đăng ký và vòng đời

### 8.1. Đặt `catchError` ở đâu?

```ts
import { catchError, from, mergeMap, of } from 'rxjs';

// http và ProductDto được khai báo trong phạm vi Angular phù hợp.
const safe$ = from([1, 2, 3]).pipe(
  mergeMap(id =>
    http.get<ProductDto>('/api/products/' + id).pipe(
      catchError(() => of(null)) // Chỉ thay thế inner thất bại.
    ),
    2
  )
);
```

Khi `catchError` đặt **bên trong** callback `mergeMap`, một inner phát lỗi có thể được chuyển thành giá trị dự phòng. `mergeMap` vẫn xử lý các giá trị outer khác. Nếu để lỗi inner truyền ra ngoài không bắt, **luồng kết quả `mergeMap` lỗi và hủy những inner đang hoạt động còn lại**; các giá trị đang chờ không được xử lý. Nếu đặt `catchError` ngoài toàn bộ `mergeMap`, callback có thể thay bằng Observable dự phòng, nhưng pipeline nguồn cũ đã kết thúc, không tự quay lại xử lý phần hàng đợi cũ.

Không nên biến mọi lỗi thành `null` một cách ngầm định trong ứng dụng thật: dùng `Result` phân biệt thành công/thất bại, ghi log phù hợp và xử lý retry theo giới hạn. Retry HTTP ghi dữ liệu cần quan tâm idempotency; retry không giới hạn có thể giữ một suất concurrency rất lâu.

### 8.2. Ngắt source và ngắt inner là hai việc khác nhau

Ví dụ:

```ts
import { interval, mergeMap, take } from 'rxjs';

const requests$ = interval(100).pipe(
  take(3),
  mergeMap(id => http.get<ProductDto>('/api/products/' + id), 2)
);
```

Sau ba tick, `take(3)` hoàn thành **outer** nhưng `mergeMap` vẫn có thể chờ hai HTTP đang chạy và request còn trong hàng đợi, rồi mới hoàn thành kết quả. Nếu cần **dừng ngay toàn bộ**, hãy hủy subscription vào `requests$` (hoặc dùng `takeUntilDestroyed`/`takeUntil` ở cuối pipeline). Với `HttpClient`, thao tác hủy client thường abort request đang chờ nhưng không bảo đảm backend đã ngừng xử lý.

### 8.3. Kiểm soát tài nguyên của inner dài hạn

`mergeMap` phù hợp với công việc hữu hạn, chẳng hạn HTTP GET một lần. Nếu inner là `fromEvent`, `interval` hoặc WebSocket không kết thúc, mỗi subscription có thể tồn tại rất lâu; hàng đợi không có cơ hội giảm nếu đã chạm giới hạn concurrency. Cần `take`, `takeUntil`, `timeout` hoặc một tín hiệu vòng đời thích hợp cho mỗi inner.

`finalize` giúp quan sát teardown:

```ts
import { finalize, mergeMap } from 'rxjs';

const monitored$ = ids$.pipe(
  mergeMap(id =>
    loadRow(id).pipe(
      finalize(() => console.log('Inner đã kết thúc/hủy:', id))
    ),
    3
  )
);
```

`finalize` chạy cả khi inner hoàn thành, lỗi hoặc bị hủy; nó không tự phân biệt ba nguyên nhân. Để theo dõi chính xác, cần đo riêng trạng thái hoàn thành/lỗi và chủ sở hữu subscription.

## 9. NgRx Effects: giới hạn đồng thời trên luồng action

Một Effect có thể nhận nhiều action `Load One` và gọi API cho từng action. Nếu các action độc lập và đều phải được xử lý, đặt `mergeMap(..., 3)` **trực tiếp trên luồng action cùng Effect** sẽ áp giới hạn ba inner HTTP cho *mỗi subscription của Effect*:

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { createActionGroup, props } from '@ngrx/store';
import { catchError, from, map, mergeMap, of } from 'rxjs';

interface ItemDto {
  id: number;
  title: string;
}

const itemActions = createActionGroup({
  source: 'Items',
  events: {
    'Load One': props<{ id: number }>(),
    'Load Many': props<{ ids: readonly number[] }>(),
    'Load One Success': props<{ item: ItemDto }>(),
    'Load One Failure': props<{ id: number; message: string }>()
  }
});

@Injectable()
export class ItemEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly loadOne$ = createEffect(() =>
    this.actions$.pipe(
      ofType(itemActions.loadOne),
      mergeMap(({ id }) =>
        this.http.get<ItemDto>('/api/items/' + id).pipe(
          map(item => itemActions.loadOneSuccess({ item })),
          catchError(() => of(
            itemActions.loadOneFailure({
              id,
              message: 'Không thể tải dữ liệu'
            })
          ))
        ),
        3
      )
    )
  );
}
```

Phần reducer có thể nhận action success/failure để cập nhật trạng thái theo ID; selector hoặc Signal dùng trạng thái này để hiển thị. Effect xử lý công việc bất đồng bộ, còn reducer vẫn thuần.

Một lỗi thường gặp:

```ts
// Hàm minh họa dùng các khai báo Actions, HttpClient và itemActions phía trên.
function nestedConcurrency(actions$: Actions, http: HttpClient) {
  // Không áp giới hạn 3 cho TOÀN BỘ các nhóm loadMany.
  return actions$.pipe(
    ofType(itemActions.loadMany),
    mergeMap(({ ids }) =>
      from(ids).pipe(
        mergeMap(id => http.get<ItemDto>('/api/items/' + id), 3)
      )
    )
  );
}

function sharedConcurrency(actions$: Actions, http: HttpClient) {
  // Tất cả ID cùng đi qua một mergeMap, giới hạn 3 request/Effect.
  return actions$.pipe(
    ofType(itemActions.loadMany),
    mergeMap(({ ids }) => from(ids)),
    mergeMap(id => http.get<ItemDto>('/api/items/' + id), 3)
  );
}
```

Trong `nestedConcurrency`, nếu có nhiều action `loadMany` đồng thời, mỗi action có **hàng đợi con riêng** tối đa ba request vì `mergeMap` ở cấp ngoài không giới hạn. Tổng số HTTP có thể vượt ba. `sharedConcurrency` trải phẳng các ID vào **một luồng chung** rồi áp một `mergeMap(..., 3)` ở cấp đó; hoặc khi có nhiều pipeline độc lập, dùng một scheduler/queue được chia sẻ ở service.

## 10. Kiểm thử concurrency và thứ tự với `TestScheduler`

Khi kiểm thử luồng bậc cao, nên xác nhận **khi nào các inner được subscribe**, **bao nhiêu inner hoạt động**, **thứ tự kết quả** và **khi nào luồng hoàn thành**. `TestScheduler` mô phỏng thời gian ảo, giúp kiểm thử ổn định mà không phải chờ timer thật.

### 10.1. Marble test: hai inner tối đa và kết quả theo thứ tự hoàn thành

```ts
import { mergeMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('mergeMap chỉ đăng ký hai inner cùng lúc', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable }) => {
    // A, B, C, D đến tại các frame 1, 2, 3, 4.
    const tasks$ = hot('-abcd---|', {
      a: 'A', b: 'B', c: 'C', d: 'D'
    });

    const result$ = tasks$.pipe(
      // Mỗi inner tồn tại 4 frame rồi phát và hoàn thành.
      mergeMap(task => cold('----(x|)', { x: task }), 2)
    );

    // A kết thúc ở frame 5, B ở 6;
    // C chỉ bắt đầu ở 5, D ở 6, nên kết thúc ở 9 và 10.
    expectObservable(result$).toBe('-----ab--c(d|)', {
      a: 'A', b: 'B', c: 'C', d: 'D'
    });
  });
});
```

Hai giá trị đầu kích hoạt inner ngay. C và D phải đợi đến khi A/B kết thúc; kết quả vì vậy không được phát cùng nhịp như khi concurrency không giới hạn. `(d|)` nghĩa là D phát và Observable kết quả hoàn thành trong cùng frame.

### 10.2. Dùng `defer`/`finalize` để kiểm tra giới hạn thực tế

```ts
import {
  Subject, defer, finalize, mergeMap
} from 'rxjs';

it('không vượt quá hai inner đang hoạt động', () => {
  const tasks$ = new Subject<number>();
  const pending = new Map<number, Subject<number>>();
  const started: number[] = [];
  const received: number[] = [];
  let active = 0;
  let maxActive = 0;

  for (const id of [1, 2, 3, 4]) {
    pending.set(id, new Subject<number>());
  }

  const subscription = tasks$.pipe(
    mergeMap(id => defer(() => {
      started.push(id);
      active++;
      maxActive = Math.max(maxActive, active);
      return pending.get(id)!.pipe(finalize(() => active--));
    }), 2)
  ).subscribe(value => received.push(value));

  tasks$.next(1);
  tasks$.next(2);
  tasks$.next(3);
  tasks$.next(4);
  tasks$.complete();

  expect(started).toEqual([1, 2]);
  expect(maxActive).toBe(2);

  pending.get(2)!.next(2);
  pending.get(2)!.complete(); // Giải phóng một suất cho 3.
  expect(started).toEqual([1, 2, 3]);

  pending.get(3)!.next(3);
  pending.get(3)!.complete(); // Giải phóng một suất cho 4.
  pending.get(4)!.next(4);
  pending.get(4)!.complete();
  pending.get(1)!.next(1);
  pending.get(1)!.complete();

  expect(received).toEqual([2, 3, 4, 1]);
  expect(maxActive).toBe(2);
  expect(active).toBe(0);
  expect(subscription.closed).toBeTrue();
});
```

Phép thử này điều khiển thời điểm mỗi inner hoàn thành bằng `Subject`; không phụ thuộc request thật. `defer` bảo đảm biến `active` tăng khi **inner được đăng ký**, không phải khi outer chỉ phát giá trị đang chờ. `finalize` giảm biến đếm sau khi inner hoàn thành hoặc bị hủy.

### 10.3. Kiểm thử HTTP trong Angular

Với `ProductsApiService.loadMany([1, 2, 3, 4])`, có thể dùng `HttpTestingController`:

1. Subscribe vào `loadMany` và xác nhận ban đầu chỉ có request cho ID 1, 2, 3.
2. `flush()` response ID 2, xác nhận request ID 4 mới bắt đầu vì một suất đã trống.
3. `flush()` ID 4 trước ID 1, kiểm tra thứ tự `LookupResult` tương ứng với thứ tự response, không phải thứ tự input.
4. Với một request lỗi, `flush(...)` kèm mã HTTP lỗi và xác nhận một kết quả `failure` được phát trong khi các ID khác vẫn xử lý.
5. Hủy subscription trước khi flush và kiểm tra các request đang hoạt động được đánh dấu `cancelled` ở phía client; những request còn trong hàng đợi không được tạo.

Sau khi xác nhận trạng thái cuối, gọi `HttpTestingController.verify()` để phát hiện request không mong đợi; tùy tình huống hủy có chủ đích, cần chọn cấu hình xác minh phù hợp. Những phép thử này trực tiếp kiểm tra chính sách concurrency mà code sản phẩm yêu cầu.

## 11. Sai lầm thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Phát nhiều request cùng lúc, server quá tải. | `mergeMap` mặc định `Infinity`. | Truyền concurrency hữu hạn, đo tải thực tế. |
| Đặt concurrency = 3 nhưng toàn ứng dụng có nhiều hơn 3 request. | Có nhiều subscription/pipeline hoặc mỗi outer action tạo một queue con riêng. | Gom tác vụ qua một điểm quản lý chung nếu cần giới hạn toàn cục. |
| Kết quả hiển thị sai thứ tự ID. | `mergeMap` phát theo thời điểm inner phát. | Gắn chỉ số input và sắp xếp khi cần, hoặc dùng `concatMap` nếu phải xử lý tuần tự. |
| Job mới chờ mãi dù còn giá trị ở outer. | Các inner đầu chạy mãi, không giải phóng suất. | Thiết kế kết thúc, `take`, `timeout` hoặc một toán tử khác. |
| Bộ nhớ tăng dù concurrency nhỏ. | Hàng đợi outer có thể tăng không giới hạn. | Giới hạn tốc độ nhận, số job, hoặc dùng queue/backpressure của tầng khác. |
| Một HTTP thất bại làm dừng mọi request. | Lỗi inner được truyền ra `mergeMap`. | Bắt lỗi **trong inner**, phát kiểu kết quả phân biệt lỗi/thành công. |
| Rời component nhưng HTTP vẫn chạy. | Subscription còn sống, hoặc hủy chỉ đặt trước `mergeMap` khiến inner được chờ hoàn thành. | Quản lý teardown ở cuối pipeline bằng `takeUntilDestroyed` hoặc `AsyncPipe`. |
| Kết quả cũ ghi đè kết quả của lựa chọn mới. | Dùng `mergeMap` để xử lý các tìm kiếm phụ thuộc lựa chọn hiện tại. | `switchMap` ở cấp cần “chỉ kết quả mới nhất”. |
| Ghi dữ liệu cùng bản ghi bị đảo thứ tự. | Nhiều write chạy đồng thời. | Dùng `concatMap` hoặc serialization theo key. |
| Nghĩ unsubscribe tương đương rollback server. | Abort ở client không bảo đảm hoàn tác công việc backend. | Thiết kế idempotency và trạng thái xác nhận của nghiệp vụ. |

## 12. Bài tập thực hành

### Bài 1 — Tính timeline

Nguồn phát A, B, C, D đồng bộ. Inner A mất 500 ms, B mất 100 ms, C mất 200 ms, D mất 50 ms. Với `mergeMap(project, 2)`, hãy ghi lúc bắt đầu và kết thúc từng inner, thứ tự kết quả. Nếu thay concurrency thành `1`, tổng thời gian và thứ tự thay đổi thế nào?

### Bài 2 — Chọn operator

Ba yêu cầu độc lập: (a) tải hình đại diện cho 100 người dùng và tối đa 4 HTTP đồng thời; (b) tìm kiếm theo ký tự vừa nhập, chỉ hiển thị kết quả mới; (c) gửi các bước cập nhật cùng đơn hàng theo đúng thứ tự. Với mỗi trường hợp, chọn `mergeMap`, `switchMap` hay `concatMap` và giải thích.

### Bài 3 — Nhận diện hàng đợi tiềm ẩn

Một `Subject` phát 1.000 công việc mỗi giây; mỗi công việc mất trung bình 2 giây và `mergeMap` có concurrency bằng 5. Sau 10 giây, hàng đợi có xu hướng tăng hay giảm? Việc nâng concurrency lên 10 có tự bảo đảm không tăng backlog không? Nêu hai phương án giải quyết ở tầng nguồn/kiến trúc.

### Bài 4 — Viết service có lỗi từng phần

Viết service nhận `readonly number[]`, gọi `http.get<ItemDto>()` với concurrency bằng 3, rồi phát union `{kind:'success', id, item} | {kind:'failure', id}` cho từng ID. Một HTTP trả lỗi 404 không được làm hủy các request khác. Chỉ rõ chỗ đặt `catchError`.

### Bài 5 — Scope concurrency trong NgRx

Một Effect nhận các action `LoadMany`, mỗi action chứa 20 ID. Effect có `mergeMap` bên ngoài không giới hạn, và mỗi nhóm có `from(ids).pipe(mergeMap(getOne, 3))`. Nếu 4 action đến cùng lúc, tối đa bao nhiêu HTTP có thể đang chạy? Bạn sửa cấu trúc luồng thế nào để giới hạn ba HTTP **trên toàn Effect**?

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. Concurrency 2: A/B bắt đầu ở 0 ms; B xong 100 ms, C bắt đầu 100 ms và xong 300 ms; D bắt đầu 300 ms, xong 350 ms; A xong 500 ms. Kết quả B, C, D, A và tổng gần 500 ms. Concurrency 1: A xong 500 ms, B xong 600 ms, C xong 800 ms, D xong 850 ms; kết quả A, B, C, D.
2. (a) `mergeMap(getAvatar, 4)` vì tất cả tác vụ độc lập cần chạy; (b) `switchMap` vì request cũ không còn giá trị; (c) `concatMap` vì thứ tự ghi quan trọng.
3. Nguồn tạo 1.000 job/s, mức xử lý trung bình của 5 inner khoảng 2,5 job/s, nên backlog tăng rất nhanh. Mức 10 cũng chỉ xử lý khoảng 5 job/s, không giải quyết được chênh lệch. Cần giảm/tạm dừng nguồn, chia batch, giới hạn hàng đợi hoặc dùng queue bền vững có xác nhận.
4. Dùng `from(ids).pipe(mergeMap(id => http.get<ItemDto>(...).pipe(map(item => ({kind:'success' as const,id,item})), catchError(() => of({kind:'failure' as const,id}))), 3))`. `catchError` nằm **bên trong** mỗi request để lỗi một ID không kết thúc toàn luồng.
5. Có thể tới `4 × 3 = 12` HTTP nếu bốn nhóm đều đang hoạt động. Đưa các ID từ mọi action vào một stream chung, chẳng hạn `actions$.pipe(ofType(loadMany), mergeMap(action => from(action.ids)), mergeMap(id => getOne(id), 3))`; khi đó chỉ một `mergeMap` cuối quản lý ba HTTP trên subscription của Effect.

</details>

## 13. Checklist thiết kế

Trước khi chọn `mergeMap`, hãy trả lời: **Mỗi tác vụ có độc lập không? Có cần giữ mọi kết quả không? Có thể chấp nhận thứ tự hoàn thành khác thứ tự nguồn không?** Sau đó xác định **mức concurrency**, tốc độ đầu vào và giới hạn hàng đợi; bảo đảm inner có điều kiện hoàn thành; đặt xử lý lỗi bên trong inner khi cần tiếp tục tác vụ khác; gắn quyền sở hữu subscription và tín hiệu hủy với vòng đời Angular; kiểm thử tình huống request đến không theo thứ tự và component bị hủy.

`mergeMap` giúp tận dụng tính đồng thời của RxJS mà vẫn có một trần công việc cụ thể **trong pipeline**. Khi kết hợp đúng với `map` để biến đổi dữ liệu, `switchMap` để thay thế một nhóm yêu cầu đã lỗi thời, Signals/NgRx để lưu trạng thái và `TestScheduler` để kiểm tra thứ tự, ta có thể xây dựng luồng Angular dễ dự đoán, kiểm soát tài nguyên và xác minh được các chuyển đổi trạng thái.
