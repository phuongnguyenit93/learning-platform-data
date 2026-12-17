# Tạo view model từ state và dữ liệu bên ngoài

Một màn hình quản lý thiết bị cho thuê nhận danh sách từ máy chủ. Người dùng có thể nhập từ khóa, lọc theo thành phố, chỉ xem thiết bị đang sẵn sàng, thay thứ tự sắp xếp, chọn một thiết bị và chuyển trang. **Danh sách gốc đến từ bên ngoài**, nhưng những lựa chọn trên chỉ phục vụ màn hình hiện tại. Nếu mỗi lần nhập lại gọi HTTP, hoặc copy cùng danh sách vào nhiều biến rồi tự đồng bộ, ta dễ tạo request thừa, trạng thái không nhất quán và lỗi hiển thị dữ liệu cũ.

Bài học thuộc chương **Trạng thái cục bộ** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tổ chức trạng thái và luồng sự kiện Angular bằng **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Trọng tâm của bài là **tạo view model từ state cục bộ cùng dữ liệu bên ngoài**, chọn đúng nơi tính toán, đúng nơi điều phối HTTP và đúng vòng đời subscription.

Ở đây, *view model* (VM) là **hợp đồng dữ liệu dành cho giao diện**, không nhất thiết là một class riêng. VM có thể chứa pha tải dữ liệu, danh sách đã lọc/sắp xếp, số kết quả, trang đang hiển thị và bản ghi được chọn. VM **được suy ra** từ nguồn dữ liệu và state, thay vì là một bản sao state thứ hai phải cập nhật thủ công.

Các ví dụ dùng Angular standalone, TypeScript `strict`, Signals và RxJS 7. Endpoint `GET /api/equipment` và dữ liệu thiết bị là giả lập có đủ kiểu cho việc học. Nếu triển khai mã HTTP, ứng dụng phải cấu hình `provideHttpClient()`.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **state cục bộ của UI**, **dữ liệu từ bên ngoài** và **view model dẫn xuất**.
2. Thiết kế trạng thái tải `idle/loading/success/failure`, không coi lỗi HTTP là kết quả rỗng.
3. Kết hợp các Signal cục bộ với dữ liệu bất đồng bộ bằng `toSignal` và `computed` mà không tự tạo thêm subscription cho từng phép lọc.
4. Tạo VM nhất quán cho tìm kiếm, bộ lọc, sắp xếp, phân trang và lựa chọn thiết bị.
5. Biết khi nào bộ lọc nên chạy **tại client**, khi nào phải gửi lên server và dùng `switchMap` để hủy yêu cầu cũ.
6. Tránh lưu trùng state, mutate mảng nguồn, đặt side effect trong `computed`, hoặc tạo Observable trong getter của template.
7. Chọn phạm vi DI để nhiều view chia sẻ đúng dữ liệu mà không chia sẻ nhầm state cục bộ.
8. Kiểm thử cả phép dẫn xuất thuần lẫn luồng HTTP, lỗi, hủy request và render giao diện.

## 2. Ba loại dữ liệu không nên trộn thành một

Giả sử backend trả toàn bộ thiết bị mà tài khoản hiện tại được phép xem. Màn hình có hai nguồn:

- **Dữ liệu bên ngoài:** danh sách thiết bị; tính đúng đắn phụ thuộc HTTP/API, quyền truy cập và thời điểm tải.
- **State cục bộ:** từ khóa nhập, thành phố được chọn, cờ chỉ xem còn hàng, kiểu sắp xếp, trang đang xem và ID đang chọn.
- **View model:** kết quả kết hợp hai nguồn trên, gồm danh sách hiển thị, số kết quả, trang hợp lệ, bản ghi được chọn và trạng thái giao diện.

```mermaid
flowchart TD
  A[HTTP / nguồn dữ liệu bên ngoài] --> B[RemoteState: idle/loading/success/failure]
  C[Signal: query, city, onlyAvailable] --> E[computed: CatalogVm]
  D[Signal: sort, page, selectedId] --> E
  B --> E
  E --> F[Template OnPush: @if / @for / click]
  F -->|Sự kiện người dùng| C
  F -->|Sự kiện người dùng| D
  F -->|Lệnh tải lại| G[RxJS reload trigger]
  G --> A
```

| Nhóm | Ví dụ | Ai sở hữu? | Có nên lưu bản sao khác? |
|---|---|---|---|
| Dữ liệu từ API | `Equipment[]` của lần tải thành công | API service/remote state | Không sao chép vào biến `visibleItems` rồi tự cập nhật |
| UI state cục bộ | `query`, `cityId`, `sortBy`, `page` | Component hoặc facade gắn với trang | Không tạo thêm `BehaviorSubject` song song nếu không cần |
| Giá trị dẫn xuất | `filteredItems`, `pageCount`, `selectedEquipment` | `computed` hoặc selector | Không dùng `effect` chỉ để ghi các giá trị này sang Signal khác |
| Lệnh bất đồng bộ | `reload()`, `save()` | Phương thức/action/Observable lệnh | Không coi lệnh bắt buộc thực thi là snapshot state có thể gộp |

Nguyên tắc **một nguồn sự thật cho mỗi loại dữ liệu** giúp việc cập nhật trở nên dự đoán được: khi HTTP trả danh sách mới, VM được tính lại; khi người dùng đổi bộ lọc, VM cũng được tính lại **mà không phải gọi lại HTTP**, nếu dữ liệu đang có đủ để lọc tại client.

## 3. View model khác dữ liệu miền như thế nào?

Một thiết bị trong domain có thể chỉ chứa ID, tên, thành phố, trạng thái sẵn sàng và giá. Nhưng template còn cần biết có đang tải không, số kết quả là bao nhiêu, trang hiện tại có hợp lệ không và lý do danh sách rỗng.

```ts
// equipment.models.ts
export interface Equipment {
  readonly id: string;
  readonly title: string;
  readonly cityId: string;
  readonly available: boolean;
  readonly pricePerDayVnd: number;
}

export type SortBy = 'title-asc' | 'price-asc' | 'price-desc';

export interface LocalFilters {
  readonly query: string;
  readonly cityId: string | null;
  readonly onlyAvailable: boolean;
  readonly sortBy: SortBy;
  readonly page: number;
  readonly selectedId: string | null;
}
```

`Equipment` mô tả một bản ghi nghiệp vụ. `LocalFilters` mô tả trạng thái thao tác của người dùng với **một màn hình**; nó không phải JSON response, và không nên vô điều kiện đưa tất cả trường lên endpoint.

**View model không nhất thiết chứa mọi field của domain.** Nó chỉ cần những gì template sử dụng. Một danh sách thẻ có thể cần `title` và `pricePerDayVnd`, còn hộp chi tiết có thể cần `selected` đầy đủ. Nếu muốn chuyển đổi Equipment thành một loại `EquipmentCardVm` riêng, có thể dùng computed hoặc một hàm thuần `toCardVm`; tránh làm mất key `id` dùng cho `@for track`.

### Ví dụ dữ liệu đã nhận

| ID | Thiết bị | Thành phố | Sẵn sàng | Giá/ngày |
|---|---|---|---|---:|
| `E-01` | Xe đạp địa hình | `HCM` | Có | 60.000 VND |
| `E-02` | Máy ảnh | `HN` | Có | 120.000 VND |
| `E-03` | Ống kính | `HCM` | Không | 90.000 VND |
| `E-04` | Bàn làm việc | `HCM` | Có | 50.000 VND |

Với lọc `cityId = 'HCM'` và `onlyAvailable = true`, kết quả là `E-01`, `E-04`; `E-03` bị loại vì không còn sẵn sàng, `E-02` bị loại vì khác thành phố. Nếu sau đó chọn sắp giá tăng dần, thứ tự thành `E-04`, `E-01`.

## 4. Biểu diễn dữ liệu bên ngoài dưới dạng remote state

HTTP có thể chưa bắt đầu, đang tải, thành công hoặc thất bại. Thay vì giữ các cờ độc lập như `isLoading`, `hasError`, `items`, dùng **discriminated union** để ngăn những tổ hợp không hợp lệ.

```ts
export type RemoteState =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading' }
  | { readonly kind: 'success'; readonly items: readonly Equipment[] }
  | { readonly kind: 'failure'; readonly message: string };
```

| `kind` | Ý nghĩa | Có danh sách hợp lệ mới nhất trong trạng thái này? |
|---|---|---|
| `idle` | Chưa bắt đầu tải | Không |
| `loading` | Đang chờ phản hồi của lần tải | Không, theo chính sách ví dụ này |
| `success` | Lần tải đã thành công | Có, kể cả khi `items: []` |
| `failure` | Lần tải đã thất bại | Không, theo chính sách ví dụ này |

Trong thiết kế này, **khi reload bắt đầu, dữ liệu cũ không được hiển thị**: state chuyển hẳn sang `loading`. Đây là lựa chọn UX đơn giản, không phải yêu cầu cho mọi sản phẩm. Nếu cần *stale-while-revalidate* (vẫn giữ dữ liệu cũ khi refresh), hãy chọn một hợp đồng khác có trường `items` đã lưu và trạng thái `refreshing` rõ ràng; không tự lén giữ dữ liệu trong một biến thứ hai rồi khiến template hiển thị không nhất quán.

Không biến mọi lỗi thành `of([])`: một HTTP 503 và một HTTP 200 trả danh sách rỗng cần hai thông điệp khác nhau. Chỉ `success({ items: [] })` có nghĩa “không có dữ liệu”; `failure` có nghĩa người dùng cần thử lại hoặc kiểm tra kết nối.

### Tránh ba Boolean có thể mâu thuẫn

```ts
// Dễ tạo tổ hợp không hợp lệ:
const loading = signal(false);
const failed = signal(false);
const items = signal<readonly Equipment[]>([]);

// loading=true, failed=true, items vẫn còn từ lần trước:
// template nên hiển thị nhánh nào?
```

Một union `RemoteState` làm rõ các pha trong thiết kế **không giữ stale data**. Còn bộ lọc, phân trang, ID đang chọn vẫn là những Signal cục bộ độc lập vì chúng không phải các pha tải dữ liệu.

## 5. Thiết kế hợp đồng `CatalogVm` cho template

Từ `RemoteState` và `LocalFilters`, ta suy ra một VM có **các trường điều khiển chung** và nhánh kết quả riêng. Giữ union giúp template không thể đọc danh sách thành công trong nhánh lỗi.

```ts
export interface VmBase {
  readonly query: string;
  readonly cityId: string | null;
  readonly onlyAvailable: boolean;
  readonly sortBy: SortBy;
  readonly page: number;
  readonly pageSize: number;
}

export type CatalogVm =
  | (VmBase & { readonly kind: 'idle' })
  | (VmBase & { readonly kind: 'loading' })
  | (VmBase & {
      readonly kind: 'failure';
      readonly message: string;
    })
  | (VmBase & {
      readonly kind: 'success';
      readonly items: readonly Equipment[];
      readonly totalMatches: number;
      readonly pageCount: number;
      readonly selected: Equipment | null;
      readonly emptyReason: 'no-data' | 'no-matches' | null;
    });
```

`VmBase` chứa giá trị người dùng đang chọn để template binding luôn dùng cùng nguồn. Nhánh `success` bổ sung danh sách **đã lọc/sắp xếp/cắt trang**, số kết quả **trước phân trang**, số trang, thiết bị đang được chọn và lý do danh sách rỗng.

Phân biệt rõ:

- `totalMatches` là **tổng thiết bị khớp các bộ lọc cục bộ**, không phải số phần tử của trang hiện tại.
- `items` là **phần tử của trang hiện tại**, không phải toàn bộ response HTTP.
- `pageCount` có thể bằng `0` nếu không có kết quả; khi đó VM vẫn có `page = 1` để UI không hiển thị số trang âm/vô nghĩa.
- `selected` được tìm từ danh sách dữ liệu gốc đã tải thành công, không mặc định bị mất khi thiết bị tạm thời không nằm trong trang hiện tại.
- `emptyReason = 'no-data'` nghĩa là API thành công nhưng không có thiết bị nào; `'no-matches'` nghĩa là có dữ liệu từ API nhưng **không bản ghi nào khớp bộ lọc hiện tại**.

Các định nghĩa này là **hợp đồng hiển thị**, không phải cấu trúc bắt buộc của mọi backend. Khi server đã phân trang, VM phải dựa vào tổng số do server trả; không được lấy `items.length` của **một trang server** làm số kết quả toàn hệ thống.

## 6. Lớp truy cập dữ liệu: HTTP là nguồn bất đồng bộ

Data-access service nhận danh sách từ backend và trả `Observable<readonly Equipment[]>`. Nó biết endpoint/định dạng response, nhưng không cần biết ô tìm kiếm trong component có giá trị nào hay trang UI đang ở số mấy.

```ts
// equipment-api.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, map } from 'rxjs';

function isEquipment(value: unknown): value is Equipment {
  if (typeof value !== 'object' || value === null) return false;
  const item = value as Record<string, unknown>;
  const price = item['pricePerDayVnd'];

  return typeof item['id'] === 'string'
    && typeof item['title'] === 'string'
    && typeof item['cityId'] === 'string'
    && typeof item['available'] === 'boolean'
    && typeof price === 'number'
    && Number.isFinite(price)
    && price >= 0;
}

function parseEquipmentList(payload: unknown): readonly Equipment[] {
  if (!Array.isArray(payload) || !payload.every(isEquipment)) {
    throw new Error('Danh sách thiết bị không đúng định dạng');
  }
  return payload;
}

@Injectable({ providedIn: 'root' })
export class EquipmentApiService {
  private readonly http = inject(HttpClient);

  list(): Observable<readonly Equipment[]> {
    return this.http.get<unknown>('/api/equipment').pipe(
      map(parseEquipmentList),
    );
  }
}
```

**Vì sao dùng `unknown`?** Kiểu generic `http.get<Equipment[]>()` chỉ khai báo cho trình biên dịch, không xác minh JSON thật. Parser ở biên đảm bảo danh sách trước khi vào state đã có các trường cần thiết. Nếu response sai, lỗi ném trong `map` đi qua kênh `error` của Observable; facade sẽ biến lỗi ấy thành trạng thái `failure` cho UI.

`list()` **không gọi `subscribe()` nội bộ**. Caller có quyền điều phối vòng đời, tải lại, hủy request và bắt lỗi theo nhu cầu. Tránh viết phương thức trả mảng ngay rồi subscribe HTTP ở bên trong: hàm sẽ thường trả mảng trước khi HTTP hoàn thành.

## 7. Facade sở hữu local state và điều phối remote state

Facade của trang sở hữu các Signal cục bộ. Nó cũng có **một nguồn reload** để tải lại danh sách; `switchMap` bảo đảm khi có lệnh reload mới, HTTP trước đó (nếu còn hoạt động) bị unsubscribe. `toSignal` chuyển RemoteState Observable thành Signal **một lần** trong injection context.

```ts
// equipment-catalog.facade.ts
import { Injectable, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  Observable, Subject, catchError, concat, map, of,
  startWith, switchMap,
} from 'rxjs';

@Injectable()
export class EquipmentCatalogFacade {
  private readonly api = inject(EquipmentApiService);
  private readonly reloadCommands = new Subject<void>();

  private readonly queryState = signal('');
  private readonly cityState = signal<string | null>(null);
  private readonly onlyAvailableState = signal(false);
  private readonly sortState = signal<SortBy>('title-asc');
  private readonly pageState = signal(1);
  private readonly selectedIdState = signal<string | null>(null);
  private readonly pageSize = 2;

  private readonly remoteState$: Observable<RemoteState> =
    this.reloadCommands.pipe(
      startWith(void 0),
      switchMap(() => {
        const response$: Observable<RemoteState> = this.api.list().pipe(
          map((items): RemoteState => ({ kind: 'success', items })),
          catchError(() => of<RemoteState>({
            kind: 'failure',
            message: 'Không thể tải thiết bị. Hãy thử lại.',
          })),
        );

        return concat(
          of<RemoteState>({ kind: 'loading' }),
          response$,
        );
      }),
    );

  readonly remote = toSignal(this.remoteState$, {
    initialValue: { kind: 'idle' } as RemoteState,
  });

  readonly vm = computed<CatalogVm>(() => {
    const remote = this.remote();

    const base: VmBase = {
      query: this.queryState(),
      cityId: this.cityState(),
      onlyAvailable: this.onlyAvailableState(),
      sortBy: this.sortState(),
      page: this.pageState(),
      pageSize: this.pageSize,
    };

    if (remote.kind === 'idle') {
      return { ...base, kind: 'idle' };
    }
    if (remote.kind === 'loading') {
      return { ...base, kind: 'loading' };
    }
    if (remote.kind === 'failure') {
      return { ...base, kind: 'failure', message: remote.message };
    }

    // Chỉ nhánh success mới có danh sách dữ liệu hợp lệ.
    const normalizedQuery = base.query.trim().toLocaleLowerCase('vi');
    const filtered = remote.items.filter(item =>
      item.title.toLocaleLowerCase('vi').includes(normalizedQuery)
      && (base.cityId === null || item.cityId === base.cityId)
      && (!base.onlyAvailable || item.available)
    );

    // Không sort trực tiếp remote.items: đó là nguồn dữ liệu đầu vào.
    const sorted = [...filtered].sort((a, b) => {
      if (base.sortBy === 'price-asc') {
        return a.pricePerDayVnd - b.pricePerDayVnd
          || a.id.localeCompare(b.id);
      }
      if (base.sortBy === 'price-desc') {
        return b.pricePerDayVnd - a.pricePerDayVnd
          || a.id.localeCompare(b.id);
      }
      return a.title.localeCompare(b.title, 'vi')
        || a.id.localeCompare(b.id);
    });

    const totalMatches = sorted.length;
    const pageCount = Math.ceil(totalMatches / base.pageSize);
    const actualPage = Math.min(Math.max(1, base.page), pageCount || 1);
    const firstIndex = (actualPage - 1) * base.pageSize;

    const selected = remote.items.find(
      item => item.id === this.selectedIdState()
    ) ?? null;

    return {
      ...base,
      kind: 'success',
      page: actualPage,
      items: sorted.slice(firstIndex, firstIndex + base.pageSize),
      totalMatches,
      pageCount,
      selected,
      emptyReason: remote.items.length === 0
        ? 'no-data'
        : totalMatches === 0 ? 'no-matches' : null,
    };
  });

  setQuery(value: string): void {
    this.queryState.set(value);
    this.pageState.set(1);
  }

  setCity(cityId: string | null): void {
    this.cityState.set(cityId);
    this.pageState.set(1);
  }

  setOnlyAvailable(value: boolean): void {
    this.onlyAvailableState.set(value);
    this.pageState.set(1);
  }

  setSort(value: SortBy): void {
    this.sortState.set(value);
    this.pageState.set(1);
  }

  setPage(page: number): void {
    if (!Number.isInteger(page) || page < 1) return;
    this.pageState.set(page);
  }

  selectEquipment(id: string | null): void {
    if (id === null) {
      this.selectedIdState.set(null);
      return;
    }
    const remote = this.remote();
    if (remote.kind === 'success'
      && remote.items.some(item => item.id === id)) {
      this.selectedIdState.set(id);
    }
  }

  reload(): void {
    this.reloadCommands.next();
  }
}
```

Trình tự khi facade được Angular tạo:

1. Các Signal cục bộ nhận giá trị mặc định. Chưa có thuật toán lọc hay sắp xếp nào chạy HTTP.
2. `toSignal` **subscribe ngay** vào `remoteState$`, kích hoạt `startWith(void 0)` và lệnh tải đầu tiên.
3. `switchMap` chuyển sang inner của lượt tải; `concat` phát `loading` rồi subscribe `api.list()`.
4. HTTP thành công phát `RemoteState{kind:'success', items}`. HTTP hoặc parser lỗi được `catchError` **bên trong inner** chuyển thành `failure`, nên lần `reload()` tiếp theo vẫn hoạt động.
5. Lệnh reload mới hủy subscription inner cũ trước khi mở inner mới. Hủy HTTP phía client không bảo đảm backend chưa nhận request.
6. `toSignal` giữ trạng thái cuối để các computed và template có thể đọc đồng bộ; mặc định Angular dọn subscription cùng injection context.

**Tại sao không dùng `shareReplay` ở đây?** Chỉ có **một** subscriber vào `remoteState$`: chính `toSignal`. Các computed và template đọc `remote()` mà không subscribe HTTP thêm. Nếu một service khác còn cần Observable remote riêng, lúc đó hãy thiết kế multicast ở **một instance nguồn dùng chung**, không thêm `shareReplay` máy móc.

**`Subject<void>` không giữ lệnh trước khi có subscriber.** Trong facade này, `toSignal` subscribe khi facade khởi tạo nên nút reload trên view đã hoạt động sẽ được nhận. Nếu cần lưu lệnh offline hoặc qua vòng đời view, phải thiết kế hàng đợi bền vững chứ không dựa vào `Subject`.

## 8. Đọc từng bước của `computed<CatalogVm>`

Phần quan trọng nhất của ví dụ không phải một cú pháp mới, mà là **thứ tự biến đổi và phạm vi sở hữu state**.

### Bước A: lấy snapshot từ hai loại nguồn

`remote()` trả trạng thái HTTP hiện tại; `queryState()`, `cityState()`, `onlyAvailableState()`, `sortState()` và `pageState()` trả trạng thái cục bộ. `computed` ghi nhận những Signal được đọc trong lượt tính rồi cache kết quả; khi một dependency thay đổi, kết quả được tính lại lúc có consumer cần đọc.

`selectedIdState()` chỉ được đọc trong nhánh `success`, vì trước khi có dữ liệu, VM không có `selected` có ý nghĩa. Dependency của `computed` **có thể là động** tùy nhánh đã chạy; điều này khác với việc khai báo một danh sách phụ thuộc cố định bằng tay.

### Bước B: tách pha tải trước khi thao tác mảng

Nếu `remote.kind` là `idle`, `loading` hoặc `failure`, computed trả nhánh tương ứng và **không giả vờ có dữ liệu**. Chỉ khi `success` mới lọc/sắp xếp/đếm phần tử. Nhờ đó, template không cần tự quyết định “mảng rỗng vì chưa tải, vì lọc không khớp hay vì lỗi?”.

### Bước C: lọc trên nguồn thành công

```ts
const normalizedQuery = base.query.trim().toLocaleLowerCase('vi');
const filtered = remote.items.filter(item =>
  item.title.toLocaleLowerCase('vi').includes(normalizedQuery)
  && (base.cityId === null || item.cityId === base.cityId)
  && (!base.onlyAvailable || item.available)
);
```

`base` và `remote` trong snippet này là các biến đã được khai báo trong `computed` ở mục 7. Việc lọc cục bộ là phù hợp khi API đã trả **đủ tập dữ liệu cần xét**, kích thước mảng hợp lý và điều kiện lọc không đòi hỏi một phép truy vấn chuyên sâu ở server.

Nếu dữ liệu có hàng trăm nghìn bản ghi hoặc phân quyền phụ thuộc tìm kiếm, đừng tải toàn bộ chỉ để lọc trong component. Khi đó, API phải nhận điều kiện truy vấn và server chịu trách nhiệm lọc/phân trang; nguyên tắc tạo VM vẫn giữ nguyên nhưng nguồn dữ liệu và định nghĩa `totalMatches` thay đổi (mục 12).

### Bước D: sort dữ liệu dẫn xuất, không mutate nguồn

`Array.prototype.sort()` thay đổi chính array được gọi. Vì dữ liệu từ API có thể được dùng bởi nhiều computed/view, việc `remote.items.sort(...)` có thể gây side effect khó dự đoán. Dùng bản sao:

```ts
const sorted = [...filtered].sort(
  (a, b) => a.pricePerDayVnd - b.pricePerDayVnd
);
```

Ở đây `filtered` đã là array mới, nhưng sao chép trước sort còn thể hiện rõ **không mutate dữ liệu đầu vào**. Đoạn mã đầy đủ có thêm cách sắp giá giảm dần, tên tiếng Việt và fallback theo ID để kết quả nhất quán khi hai item bằng nhau.

### Bước E: phân trang sau khi lọc và sắp xếp

Nếu chia trang trước rồi mới lọc, trang có thể rỗng trong khi bản ghi phù hợp nằm ở trang khác. Thứ tự đúng cho danh sách đã tải đầy đủ là:

```text
Danh sách API đầy đủ
   → lọc theo query/city/availability
   → sắp xếp
   → đếm totalMatches
   → tính pageCount và trang hợp lệ
   → slice lấy items của trang hiện tại
```

Khi số trang mà người dùng đã chọn vượt quá `pageCount` sau khi dữ liệu đổi, VM **clamp** số trang về trang cuối hợp lệ. Với `totalMatches = 0`, `pageCount = 0` và `page` hiển thị là `1` nhưng template không nên hiện điều hướng trang.

`pageState` vẫn giữ lựa chọn thô nếu backend reload làm số trang giảm; VM chỉ đưa ra **trang có thể hiển thị**. Các phương thức thay đổi bộ lọc trong ví dụ chủ động gọi `pageState.set(1)` để tránh giữ trang cũ khi query/giá trị lọc đổi. Không gọi `pageState.set(...)` **từ bên trong `computed`**: computed nên là phép tính thuần, không phải nơi sửa state nguồn.

### Bước F: thiết bị được chọn là giá trị dẫn xuất

`selectedIdState` lưu **ý định chọn ID**, không lưu bản sao mutable của `Equipment`. `selected` được tra từ danh sách mới nhất đã tải; nếu thiết bị bị xóa khỏi kết quả API, `selected` thành `null` và template không hiển thị thông tin cũ.

Chính sách ở đây là **giữ ID đang chọn nhưng không hiển thị dữ liệu không còn tồn tại**. Một sản phẩm khác có thể muốn xóa ID khi reload xác nhận thiết bị đã biến mất; nếu vậy, hãy đặt một thao tác cập nhật state có chủ đích ở tầng điều phối, không sửa Signal trong computed để đồng bộ “ẩn”.

## 9. Phân biệt “chưa có dữ liệu”, “không khớp lọc” và “lỗi”

Ba trường hợp có thể cùng dẫn tới **không có item trên màn hình**, nhưng cần thông điệp UX khác nhau:

| Điều kiện | VM | Thông điệp phù hợp |
|---|---|---|
| Chưa có subscription hoặc chưa bắt đầu | `kind: 'idle'` | “Chưa tải danh sách.” |
| HTTP đang chạy | `kind: 'loading'` | “Đang tải thiết bị…” |
| HTTP 503 hoặc response sai cấu trúc | `kind: 'failure'` | Thông báo lỗi + nút “Thử lại” |
| HTTP 200, payload `[]` | `kind: 'success', emptyReason: 'no-data'` | “Chưa có thiết bị trong hệ thống.” |
| HTTP 200 có dữ liệu, bộ lọc loại tất cả | `kind: 'success', emptyReason: 'no-matches'` | “Không có thiết bị phù hợp bộ lọc.” |
| HTTP 200 có kết quả | `kind: 'success', emptyReason: null` | Danh sách + tổng số + phân trang |

Không dùng logic kiểu `vm.items.length === 0` để quyết định màn hình đang lỗi hay đã tải rỗng. Trước khi đọc `items`, template cần biết nó đang ở nhánh `success`. Ngay cả trong nhánh `success`, lý do rỗng cũng có thể khác nhau.

Với UX muốn **giữ dữ liệu cũ khi refresh**, có thể thay RemoteState bằng một mô hình khác, ví dụ:

```ts
type RemoteStateWithCache =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly previous: readonly Equipment[] | null }
  | { readonly kind: 'success'; readonly items: readonly Equipment[] }
  | {
      readonly kind: 'failure';
      readonly message: string;
      readonly previous: readonly Equipment[] | null;
    };
```

Đây là **biến thể thiết kế**, không phải kiểu dùng trong facade mục 7. Nó cho phép template hiển thị dữ liệu đã cũ cùng trạng thái đang làm mới/lỗi. Cần ghi rõ dữ liệu là `previous`, không gọi đó là dữ liệu mới đã xác nhận, và phải xóa cache khi quyền truy cập hoặc tài khoản thay đổi.

## 10. Component và template chỉ đọc VM, phát hành động

Một component `OnPush` có thể chỉ inject facade và không tự quản lý HTTP, subscription hoặc biến danh sách thứ hai.

```ts
// equipment-catalog.component.ts
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';

@Component({
  selector: 'app-equipment-catalog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [EquipmentCatalogFacade],
  templateUrl: './equipment-catalog.component.html',
})
export class EquipmentCatalogComponent {
  readonly facade = inject(EquipmentCatalogFacade);
}
```

```html
<!-- equipment-catalog.component.html -->
@if (facade.vm(); as vm) {
  <section aria-label="Bộ lọc thiết bị">
    <label for="query">Tìm kiếm</label>
    <input #query id="query" type="search"
           [value]="vm.query"
           (input)="facade.setQuery(query.value)" />

    <label for="city">Thành phố</label>
    <select #city id="city" [value]="vm.cityId ?? ''"
            (change)="facade.setCity(city.value || null)">
      <option value="">Tất cả</option>
      <option value="HCM">TP. Hồ Chí Minh</option>
      <option value="HN">Hà Nội</option>
    </select>

    <label>
      <input #available type="checkbox" [checked]="vm.onlyAvailable"
             (change)="facade.setOnlyAvailable(available.checked)" />
      Chỉ thiết bị sẵn sàng
    </label>

    <label for="sort">Sắp xếp</label>
    <select #sort id="sort" [value]="vm.sortBy"
            (change)="facade.setSort(
              sort.value === 'price-asc' ? 'price-asc'
              : sort.value === 'price-desc' ? 'price-desc'
              : 'title-asc'
            )">
      <option value="title-asc">Tên A–Z</option>
      <option value="price-asc">Giá tăng dần</option>
      <option value="price-desc">Giá giảm dần</option>
    </select>

    <button type="button" (click)="facade.reload()">Tải lại</button>
  </section>

  @if (vm.kind === 'idle') {
    <p>Chưa tải danh sách thiết bị.</p>
  } @else if (vm.kind === 'loading') {
    <p role="status">Đang tải thiết bị…</p>
  } @else if (vm.kind === 'failure') {
    <p role="alert">{{ vm.message }}</p>
    <button type="button" (click)="facade.reload()">Thử lại</button>
  } @else if (vm.kind === 'success') {
    @if (vm.emptyReason === 'no-data') {
      <p>Chưa có thiết bị trong hệ thống.</p>
    } @else if (vm.emptyReason === 'no-matches') {
      <p>Không có thiết bị phù hợp bộ lọc.</p>
    } @else {
      <p>Khớp {{ vm.totalMatches }} thiết bị.</p>
      @for (item of vm.items; track item.id) {
        <article>
          <h3>{{ item.title }}</h3>
          <p>{{ item.pricePerDayVnd }} VND/ngày</p>
          <button type="button"
                  (click)="facade.selectEquipment(item.id)">
            Xem chi tiết
          </button>
        </article>
      }
    }

    @if (vm.pageCount > 1) {
      <nav aria-label="Phân trang">
        <button type="button" [disabled]="vm.page <= 1"
                (click)="facade.setPage(vm.page - 1)">Trước</button>
        <span>Trang {{ vm.page }}/{{ vm.pageCount }}</span>
        <button type="button" [disabled]="vm.page >= vm.pageCount"
                (click)="facade.setPage(vm.page + 1)">Sau</button>
      </nav>
    }

    @if (vm.selected; as selected) {
      <aside>
        <h3>Đang chọn: {{ selected.title }}</h3>
        <button type="button" (click)="facade.selectEquipment(null)">
          Bỏ chọn
        </button>
      </aside>
    }
  }
}
```

Template dùng **một lần đọc `facade.vm()`** cho toàn bộ nhánh giao diện. Angular theo dõi Signal đã đọc và đánh dấu view `OnPush` cần được kiểm tra khi VM thay đổi; các giá trị đồng bộ như `query` hoặc `sortBy` không cần gọi `detectChanges()` bằng tay.

`@for (...; track item.id)` giữ danh tính view của từng thiết bị khi sort hoặc chuyển trang. `track` không phải bộ lọc RxJS và không thay thế việc cập nhật mảng bất biến. Khi `facade.vm()` thay đổi, Angular đánh giá binding; DOM được cập nhật ở lượt render thích hợp, không nhất thiết ngay trong cùng call stack với `signal.set()`.

## 11. Chọn lọc cục bộ hay tìm kiếm trên server

**Lọc tại client** chỉ đúng nếu danh sách từ nguồn bên ngoài đại diện cho **toàn bộ tập dữ liệu mà UI đang cần xét**. Nếu API trả một trang trong hàng nghìn bản ghi rồi client tự lọc trang ấy, số kết quả và phân trang sẽ sai: thiết bị khớp điều kiện ở một trang khác bị bỏ qua.

| Tiêu chí | Lọc cục bộ bằng `computed` | Lọc/phân trang tại server bằng RxJS |
|---|---|---|
| Dữ liệu đã tải | Đủ tập dữ liệu nhỏ/vừa cần xét | Chỉ một trang, một khoảng dữ liệu hoặc truy vấn tùy điều kiện |
| Đổi bộ lọc | Tính lại ngay, không gửi HTTP | Thường tạo truy vấn mới |
| Điều phối request | Không cần `switchMap` cho lần thay filter | Dùng `switchMap` nếu chỉ cần kết quả mới nhất |
| Đếm kết quả | Đếm mảng đã lọc trong client | Lấy `totalCount` từ API, không suy từ số item của trang |
| Xử lý lỗi | Lỗi của lần tải danh sách gốc | Lỗi theo mỗi bộ điều kiện/query |
| Quyền truy cập | API vẫn phải kiểm soát dữ liệu được trả | API kiểm soát truy vấn và dữ liệu theo quyền |
| Chi phí | CPU/bộ nhớ client, ít request khi lọc | Nhiều request hơn, ít dữ liệu tải xuống |

Khi bộ lọc chuyển sang server, **VM vẫn có thể chứa state cục bộ** như tab mở, chế độ xem lưới/bảng, lựa chọn thẻ và thông tin trình bày. Nhưng kết quả server phải được gắn với **điều kiện đã dùng khi request được tạo**, tránh hiển thị kết quả của A như thể thuộc B.

### Ví dụ thiết kế cho server-side filtering

```ts
import { Injectable, computed, inject, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import {
  Observable, catchError, concat, distinctUntilChanged, map, of, switchMap,
} from 'rxjs';

type ServerCriteria = Readonly<{
  query: string;
  cityId: string | null;
  page: number;
}>;

interface EquipmentPage {
  readonly items: readonly Equipment[];
  readonly totalCount: number;
}

type ServerView =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly criteria: ServerCriteria }
  | ({ readonly kind: 'success'; readonly criteria: ServerCriteria }
      & EquipmentPage)
  | {
      readonly kind: 'failure';
      readonly criteria: ServerCriteria;
      readonly message: string;
    };

// Token data-access: ứng dụng phải cung cấp implementation phù hợp.
abstract class ServerEquipmentApi {
  abstract search(criteria: ServerCriteria): Observable<EquipmentPage>;
}

@Injectable()
class ServerEquipmentSearchFacade {
  private readonly api = inject(ServerEquipmentApi);
  readonly query = signal('');
  readonly cityId = signal<string | null>(null);
  readonly page = signal(1);

  // Đặt những trường ảnh hưởng request vào chính criteria.
  readonly criteria = computed<ServerCriteria>(() => ({
    query: this.query().trim(),
    cityId: this.cityId(),
    page: this.page(),
  }));

  private readonly criteria$ = toObservable(this.criteria).pipe(
    distinctUntilChanged((a, b) =>
      a.query === b.query
      && a.cityId === b.cityId
      && a.page === b.page
    ),
  );

  private readonly result$ = this.criteria$.pipe(
    switchMap(current => concat(
      of<ServerView>({ kind: 'loading', criteria: current }),
      this.api.search(current).pipe(
        map((data): ServerView => ({
          kind: 'success',
          criteria: current,
          items: data.items,
          totalCount: data.totalCount,
        })),
        catchError(() => of<ServerView>({
          kind: 'failure',
          criteria: current,
          message: 'Không thể tìm thiết bị.',
        })),
      ),
    )),
  );

  readonly result = toSignal(this.result$, {
    initialValue: { kind: 'idle' } as ServerView,
  });
}
```

Trong ví dụ này, `ServerEquipmentApi` là token cần được cấu hình provider với lớp data-access cụ thể; lớp đó có nhiệm vụ kiểm tra response và cung cấp `totalCount` từ backend. `ServerEquipmentSearchFacade` được Angular tạo trong injection context nên có thể khởi tạo `toObservable` và `toSignal` tại field initializer. Chương trình thật cần validate `page`, chuẩn hóa bộ lọc và quy định hành vi khi từ khóa rỗng; đoạn code tập trung vào ranh giới **computed criteria → Observable request → Signal kết quả**.

Hai điều cần nhớ:

1. Khi `toObservable(criteria)` phát bộ điều kiện mới, `switchMap` ngắt inner cũ ở phía client. Vì bridge Signal có thể phát theo lịch ổn định của Angular, thao tác `query.set(...)` không bảo đảm hủy HTTP **ngay trong cùng call stack**; kiểm thử thời điểm thực sự quan trọng.
2. Trường `totalCount` do server trả là tổng số **trên toàn tập kết quả theo điều kiện**, khác `items.length` của trang được trả. Không dùng `computed(() => result().items.length)` như thể nó là tổng kết quả khi backend đã phân trang.

Nếu backend tự trả sorting/paging, đừng tiếp tục `sort/slice` trên đúng một trang nữa rồi gọi nó là thứ tự/tổng số toàn hệ thống.

## 12. Không cần chuyển qua lại Signals và RxJS cho phép tính thuần

Trong facade mục 7, luồng từ HTTP kết thúc ở **một** `toSignal`. Từ đó, VM được tính trực tiếp bằng `computed`. Tránh chuỗi:

```ts
// Anti-pattern: danh sách đã ở Signal nhưng lại tạo thêm bridge
// chỉ để lọc đồng bộ rồi chuyển ngược về Signal.
const source$ = toObservable(remoteItems);
const filtered$ = combineLatest([source$, toObservable(query)]).pipe(
  map(([items, text]) =>
    items.filter(item => item.title.includes(text))
  ),
);
const filtered = toSignal(filtered$, { initialValue: [] });
```

Snippet là minh họa ý tưởng; `remoteItems` và `query` giả định là các Signal, `combineLatest/map` từ `rxjs`, và các bridge phải ở injection context. Nếu lọc chỉ là phép tính đồng bộ, thay toàn bộ bằng:

```ts
const filtered = computed(() => {
  const text = query().trim().toLocaleLowerCase('vi');
  return remoteItems().filter(item =>
    item.title.toLocaleLowerCase('vi').includes(text)
  );
});
```

Trong ví dụ trên, `Equipment[]` và query là dữ liệu đồng bộ hiện có; không phát HTTP, không cần một subscription mới hoặc lịch effect của `toObservable`. `computed` cache kết quả và ghi nhận dependency theo lần đọc. Nó không chạy lại phép lọc chỉ vì template gọi `filtered()` nhiều lần khi các Signal đầu vào vẫn giữ nguyên.

Ngược lại, nếu **từ đầu đã có các Observable** như `FormControl.valueChanges` và `api.list()`, có thể giữ toàn bộ biến đổi ở RxJS rồi đưa VM ra template bằng `AsyncPipe`:

```ts
import { combineLatest, map } from 'rxjs';

const vm$ = combineLatest([catalogState$, filterState$]).pipe(
  map(([catalog, filters]) =>
    buildCatalogVm(catalog, filters)
  ),
);
```

Ở đây `catalogState$` và `filterState$` là Observable đã có, `buildCatalogVm` là hàm thuần chuyển hai giá trị thành VM. Đoạn này là **biến thể RxJS-first**; không cần thêm `toSignal` nếu template chỉ đọc `vm$ | async`. Nếu có nhiều subscriber vào một nguồn lạnh, cân nhắc `shareReplay` **trên cùng một instance pipeline**, không đặt nó trong getter tạo Observable mới.

### Hàm thuần giúp dùng lại và test dễ hơn

`computed` không bắt buộc chứa toàn bộ thuật toán trong callback. Có thể trích logic lọc/sắp xếp/phân trang thành một hàm:

```ts
function filterEquipment(
  items: readonly Equipment[],
  criteria: Pick<LocalFilters, 'query' | 'cityId' | 'onlyAvailable'>,
): readonly Equipment[] {
  const normalized = criteria.query.trim().toLocaleLowerCase('vi');
  return items.filter(item =>
    item.title.toLocaleLowerCase('vi').includes(normalized)
    && (criteria.cityId === null || item.cityId === criteria.cityId)
    && (!criteria.onlyAvailable || item.available)
  );
}
```

Hàm này không gọi HTTP, không đọc global state, không mutate array và không subscribe; có thể được gọi từ `computed` hoặc RxJS `map` tùy đầu vào. Quan trọng là **chỉ chọn một nơi sở hữu nguồn sự thật**, tránh duy trì song song hai phiên bản kết quả tự cập nhật không đồng bộ.

## 13. Khi dữ liệu bên ngoài đến từ NgRx Store hoặc nguồn sự kiện

Dữ liệu bên ngoài không nhất thiết là HTTP gọi trực tiếp trong facade. Nó có thể được **NgRx Store** sở hữu sau khi Effect đã điều phối HTTP, hoặc là dữ liệu đến qua WebSocket, IndexedDB hay SDK của nền tảng.

### NgRx Store là nguồn sự thật, Signal cục bộ chỉ lo trình bày

Nếu ứng dụng đã lưu danh sách thiết bị trong Store, không cần sao chép danh sách vào `signal([...])` của component:

```ts
import {
  ChangeDetectionStrategy, Component, computed, inject, signal,
} from '@angular/core';
import { Store } from '@ngrx/store';

// selectEquipmentList là selector của feature,
// trả readonly Equipment[] từ store.
@Component({
  selector: 'app-store-equipment-list',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './store-equipment-list.component.html',
})
export class StoreEquipmentListComponent {
  private readonly store = inject(Store);

  readonly equipment = this.store.selectSignal(selectEquipmentList);
  readonly query = signal('');
  readonly onlyAvailable = signal(false);

  readonly visible = computed(() => {
    const text = this.query().trim().toLocaleLowerCase('vi');
    return this.equipment().filter(item =>
      item.title.toLocaleLowerCase('vi').includes(text)
      && (!this.onlyAvailable() || item.available)
    );
  });
}
```

`store.selectSignal(...)` đã là Signal; không cần `toObservable(...).pipe(map(...))` rồi `toSignal(...)` chỉ để lọc danh sách. Với **loading/error** do Store giữ, thêm selector trạng thái và tạo VM union tương tự mục 5; không suy “mảng rỗng” tức là tải thành công.

Trách nhiệm được tách rõ: Effect xử lý API, Reducer lưu state nghiệp vụ toàn feature, selector cung cấp dữ liệu từ Store, còn component giữ **state cục bộ không cần chia sẻ** như từ khóa của một view. Nếu lựa chọn lọc cần tồn tại qua nhiều route hoặc được deep-link bằng URL, xem xét đưa nó lên route query params hoặc tầng state chung phù hợp thay vì để hoàn toàn trong component.

### Nguồn sự kiện liên tục

Với WebSocket hay SDK stream, lớp truy cập dữ liệu thường cung cấp `Observable<EquipmentEvent>`. Nếu cần tích lũy danh sách, có thể dùng `scan` trong RxJS hoặc một reducer/store có chính sách cập nhật bất biến, rồi đưa **snapshot hiện tại** sang `toSignal` cho VM.

Không tự gọi `subscribe()` trong computed. Các luồng sự kiện dài hạn cần teardown khi view/scope bị hủy; `toSignal` mặc định dọn subscription theo injection context. Nếu một Signal chỉ là bản sao dữ liệu đã nằm trong Store, cân nhắc bỏ bản sao và đọc Store trực tiếp.

## 14. Phạm vi DI, chia sẻ dữ liệu và nguy cơ state cục bộ “rò” giữa các trang

Trong ví dụ, `EquipmentApiService` là service root tương đối **stateless**: nó biết cách tải dữ liệu, không giữ bộ lọc UI. `EquipmentCatalogFacade` được cung cấp ở `providers` của component, nên mỗi instance màn hình có một bộ lọc và một subscription của `toSignal` riêng.

| Vị trí state | Phạm vi sử dụng thường phù hợp | Lưu ý |
|---|---|---|
| Signal cục bộ trong component | Chỉ một view | Bị hủy khi component hủy |
| Facade cung cấp tại component | Host và cây component con | Hai instance host có state độc lập |
| Facade cung cấp tại route | Nhiều component trong cùng tính năng | Vòng đời theo route/injector phù hợp |
| Service root có dữ liệu dùng chung | Toàn ứng dụng | Cần invalidation/cache theo user/tenant |
| NgRx Store | State rộng, nhiều feature cùng đọc | Quy tắc action/reducer/selector nhất quán |

Nếu một facade root giữ `queryState` của **hai màn hình tìm kiếm độc lập**, đổi query ở A có thể làm B thay đổi không mong muốn. Nếu cùng hai bảng phải chia sẻ một danh sách server, đặt hai facade cục bộ riêng **có thể tạo hai HTTP request**; khi đó chọn một data cache/store chung cho nguồn ngoài, nhưng vẫn giữ state lọc riêng cho từng view.

**Phân biệt chia sẻ dữ liệu ngoài và chia sẻ state tương tác.** Nhu cầu dùng chung danh sách thiết bị không tự động có nghĩa tất cả màn hình phải dùng chung `selectedId`, `page` hay `query`.

Với dữ liệu theo tài khoản, quyền hoặc tenant, cache phải được giới hạn theo phạm vi an toàn và được xóa khi logout/chuyển tài khoản. `shareReplay` không tự xóa giá trị đã cache chỉ vì identity của người dùng thay đổi.

## 15. Tối ưu hiệu năng của VM mà vẫn giữ tính đúng

`computed` giúp cache kết quả và tránh chạy lại lọc/sort trên mọi lượt change detection **nếu các Signal dependency không đổi**. Nhưng nó không biến thuật toán `O(n log n)` thành miễn phí; với danh sách lớn hoặc cập nhật liên tục, cần xác định độ lớn dữ liệu và tần suất thay đổi trước khi tối ưu.

Một số biện pháp thực tế:

- **Lọc trước, sort sau, phân trang cuối** đối với dữ liệu client đầy đủ. Đếm `totalMatches` trước khi cắt trang.
- Không mutate `remote.items`; dùng bản sao trước `sort` và update bất biến ở nguồn state.
- Không dựng Observable, `toSignal` hoặc subscription bên trong getter được template gọi.
- Với phép biến đổi tốn kém, có thể tách computed thành `filtered`, `sorted`, `pageItems` để từng phần có cache theo dependency riêng; tránh tự nhân đôi state.
- Với danh sách cực lớn, cần phân trang/server query hoặc virtualization; không tải toàn bộ dữ liệu chỉ để một computed chạy chậm hơn.
- Không coi `track item.id` là cách thay thế dữ liệu bất biến: `track` giữ view identity khi render danh sách.
- Đo số request thật và thời gian tính toán trước khi thêm comparator `equal` sâu có chi phí lớn.

Nếu cần tách nhiều computed để tránh sort lại khi chỉ đổi `selectedId`, có thể viết:

```ts
const filtered = computed(() =>
  filterEquipment(remoteItems(), {
    query: query(),
    cityId: cityId(),
    onlyAvailable: onlyAvailable(),
  })
);

const sorted = computed(() =>
  [...filtered()].sort(compareBySort(sortBy()))
);

const selected = computed(() =>
  remoteItems().find(item => item.id === selectedId()) ?? null
);
```

Các tên Signal và `compareBySort` ở đây là minh họa cho phép tách trong cùng facade; `compareBySort` phải là hàm trả comparator thuần và không mutate nguồn. `selected` không phụ thuộc bộ lọc/sort, nên đổi lựa chọn không cần tính lại danh sách đã sắp xếp. Đây là một **tối ưu có mục tiêu**, không bắt buộc khi dữ liệu nhỏ.

Quan trọng hơn tối ưu là **cách định nghĩa giá trị**: nếu local UI filter thay đổi, nó cần ảnh hưởng tới VM; nhưng nó không nên tự phát HTTP khi dữ liệu ngoại đã đủ để lọc.

## 16. Kiểm thử nguồn HTTP và phép dẫn xuất local state

`EquipmentCatalogFacade` mục 7 có một lợi thế khi kiểm thử: `toSignal` subscribe ngay khi facade được tạo, nên test có thể giả lập HTTP đầu tiên rồi thay từng Signal qua các phương thức và đọc `facade.vm()` một cách đồng bộ.

### 16.1. Bộ dữ liệu kiểm thử

```ts
const equipmentFixture: readonly Equipment[] = [
  {
    id: 'E-01',
    title: 'Xe đạp địa hình',
    cityId: 'HCM',
    available: true,
    pricePerDayVnd: 60000,
  },
  {
    id: 'E-02',
    title: 'Máy ảnh',
    cityId: 'HN',
    available: true,
    pricePerDayVnd: 120000,
  },
  {
    id: 'E-03',
    title: 'Ống kính',
    cityId: 'HCM',
    available: false,
    pricePerDayVnd: 90000,
  },
  {
    id: 'E-04',
    title: 'Bàn làm việc',
    cityId: 'HCM',
    available: true,
    pricePerDayVnd: 50000,
  },
];
```

Với 4 bản ghi trên và `pageSize = 2`, các kết quả cần chứng minh:

| Thao tác | `totalMatches` | Dữ liệu trang 1 khi giá tăng dần |
|---|---:|---|
| Không lọc | 4 | `E-04`, `E-01` |
| Chỉ `HCM` | 3 | `E-04`, `E-01` |
| `HCM` và chỉ còn sẵn sàng | 2 | `E-04`, `E-01` |
| `HCM`, còn sẵn sàng, từ khóa “xe” | 1 | `E-01` |
| Thành phố không tồn tại trong tập dữ liệu | 0 | `items: []`, `emptyReason: 'no-matches'` |

Đây là các con số **trước phân trang**; không cộng dồn các hàng với nhau. `E-03` bị loại chỉ khi bật `onlyAvailable`. Giá không quyết định số khớp; nó chỉ quyết định thứ tự khi sắp.

### 16.2. Test facade: đổi bộ lọc không gửi HTTP thêm

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('EquipmentCatalogFacade', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        EquipmentApiService,
        EquipmentCatalogFacade,
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('tạo VM từ remote data và lọc/sắp xếp cục bộ', () => {
    const facade = TestBed.inject(EquipmentCatalogFacade);
    const http = TestBed.inject(HttpTestingController);

    expect(facade.vm().kind).toBe('loading');
    const firstRequest = http.expectOne('/api/equipment');
    firstRequest.flush(equipmentFixture);

    const initial = facade.vm();
    if (initial.kind !== 'success') {
      throw new Error('Mong đợi thành công sau khi flush HTTP');
    }
    expect(initial.totalMatches).toBe(4);
    expect(initial.pageCount).toBe(2);

    facade.setCity('HCM');
    facade.setOnlyAvailable(true);
    facade.setSort('price-asc');
    const filtered = facade.vm();
    if (filtered.kind !== 'success') {
      throw new Error('VM phải giữ trạng thái success khi chỉ đổi bộ lọc');
    }
    expect(filtered.totalMatches).toBe(2);
    expect(filtered.items.map(item => item.id)).toEqual(['E-04', 'E-01']);
    expect(filtered.pageCount).toBe(1);

    facade.setQuery(' XE ');
    const searched = facade.vm();
    if (searched.kind !== 'success') {
      throw new Error('Mong đợi success sau khi lọc từ khóa');
    }
    expect(searched.totalMatches).toBe(1);
    expect(searched.items[0].id).toBe('E-01');

    // Không có request mới: tất cả thao tác trên là local state.
    http.expectNone('/api/equipment');
    http.verify();
  });

  it('reload hủy HTTP cũ, failure rồi vẫn reload lại được', () => {
    const facade = TestBed.inject(EquipmentCatalogFacade);
    const http = TestBed.inject(HttpTestingController);

    const oldRequest = http.expectOne('/api/equipment');
    facade.reload();
    expect(oldRequest.cancelled).toBeTrue();

    const failed = http.expectOne('/api/equipment');
    failed.flush(
      { message: 'Tạm thời không khả dụng' },
      { status: 503, statusText: 'Service Unavailable' },
    );
    expect(facade.vm().kind).toBe('failure');

    facade.reload();
    const recovered = http.expectOne('/api/equipment');
    recovered.flush([]);

    const latest = facade.vm();
    if (latest.kind !== 'success') {
      throw new Error('Sau reload thành công, VM phải là success');
    }
    expect(latest.totalMatches).toBe(0);
    expect(latest.emptyReason).toBe('no-data');

    http.verify({ ignoreCancelled: true });
  });
});
```

Test đầu tiên không chỉ xem kết quả đúng; nó còn xác nhận **không có HTTP mới** khi người dùng thay đổi bộ lọc cục bộ. Test thứ hai xác nhận một lượt tải đang chạy bị ngắt khi reload, sau lỗi vẫn có thể reload, và thành công rỗng khác trạng thái `failure`.

`toSignal` được tạo trong injection context của facade do `TestBed.inject` khởi tạo, nên các thao tác `startWith` và đăng ký HTTP xảy ra khi service được tạo. Vì không có `debounceTime` hoặc `toObservable` ở giữa, request từ `startWith` được đăng ký đồng bộ; test có thể dùng `expectOne` ngay. Với facade dùng bridge Signal → Observable để điều phối HTTP, cần đồng bộ lịch effect tương ứng trước khi kiểm tra request.

### 16.3. Test component: DOM cập nhật sau phép dẫn xuất

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('EquipmentCatalogComponent', () => {
  it('render kết quả đã lọc trong component OnPush', async () => {
    await TestBed.configureTestingModule({
      imports: [EquipmentCatalogComponent],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();

    const fixture = TestBed.createComponent(EquipmentCatalogComponent);
    const http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();

    http.expectOne('/api/equipment').flush(equipmentFixture);
    await fixture.whenStable();
    fixture.detectChanges();

    const text = () =>
      (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text()).toContain('Khớp 4 thiết bị');

    fixture.componentInstance.facade.setCity('HCM');
    fixture.componentInstance.facade.setOnlyAvailable(true);
    await fixture.whenStable();
    fixture.detectChanges();

    expect(text()).toContain('Khớp 2 thiết bị');
    expect(text()).toContain('Xe đạp địa hình');
    expect(text()).toContain('Bàn làm việc');
    expect(text()).not.toContain('Máy ảnh');
    expect(text()).not.toContain('Ống kính');

    fixture.destroy();
    http.verify();
  });
});
```

Test thể hiện toàn bộ đường đi: **HTTP → RemoteState → toSignal → computed VM → template OnPush → DOM**. Nó không cần đoán rằng DOM đã đổi ngay sau `setCity()`: `whenStable()` và `detectChanges()` đồng bộ lượt render phù hợp.

Nếu component có nhánh `@if` phụ thuộc view, test có thể lấy `querySelector('article')` để đếm chính xác số thẻ; tránh đếm các chữ “thiết bị” trong nút hoặc tiêu đề vì không tương đương số bản ghi. Có thể thêm test click “Xem chi tiết” và kiểm tra `vm.selected` tra từ remote data.

### 16.4. Kiểm thử phép điều phối khi chuyển sang server-side query

Khi lọc chạy trên server, dùng marble test `TestScheduler` để chứng minh **request cũ bị unsubscribe khi query mới phát**:

```ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

const scheduler = new TestScheduler((actual, expected) => {
  expect(actual).toEqual(expected);
});

scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
  const queries = hot('a---b------|', { a: 'A', b: 'B' });
  const requestA = cold('------x|', { x: 'old' });
  const requestB = cold('--y|', { y: 'new' });

  const result = queries.pipe(
    switchMap(query => query === 'A' ? requestA : requestB),
  );

  expectObservable(result).toBe('------n----|', { n: 'new' });
  expectSubscriptions(requestA.subscriptions).toBe('^---!');
  expectSubscriptions(requestB.subscriptions).toBe('----^--!');
});
```

Test này không cần Angular, vì điều cần xác minh là **chính sách RxJS** chứ không phải render. Nếu outer đến từ `toObservable(signal)`, thêm test integration cho **lịch phát của bridge** để không nhầm thời điểm `signal.set(B)` với thời điểm `switchMap` thực sự nhận B.

## 17. Những lỗi thiết kế thường gặp

| Hiện tượng | Nguyên nhân | Cách sửa |
|---|---|---|
| Gõ từ khóa làm gọi HTTP mỗi ký tự dù đã tải đủ dữ liệu | Bộ lọc cục bộ bị đưa vào luồng request không cần thiết | Lọc bằng `computed` từ RemoteState thành công |
| API chỉ trả một trang nhưng UI dùng `items.length` làm tổng kết quả | Nhầm trang server với toàn bộ dữ liệu | Dùng `totalCount` từ backend, phân trang tại server |
| UI báo “Không có thiết bị” khi mạng lỗi | `catchError(() => of([]))` gộp lỗi với thành công rỗng | Dùng `failure` riêng, `success([])` cho dữ liệu rỗng |
| Đang loading nhưng vẫn đọc `items` từ biến cũ | Nhiều cờ/biến rời nhau không có hợp đồng trạng thái | Dùng union RemoteState và CatalogVm |
| Thay sort làm thay đổi chính dữ liệu nguồn | Gọi `remote.items.sort(...)` | Copy mảng trước sort; giữ đầu vào bất biến |
| Lọc sau khi phân trang và xuất hiện trang trống khó hiểu | Sai thứ tự biến đổi | Lọc → sort → count → paginate |
| Chọn trang 5, lọc còn 1 trang nhưng UI hiển thị trang 5 | Không reset/clamp trang | Reset trong action và clamp trang dẫn xuất |
| Kết quả từ API mới về nhưng hộp chi tiết giữ object cũ | Lưu bản sao `selectedEquipment` thay vì ID | Lưu `selectedId`, tìm bản ghi trong nguồn mới |
| Một thiết bị bị lọc khỏi trang làm mất lựa chọn dù người dùng chưa bỏ chọn | Dùng danh sách trang hiện tại làm nguồn tra selection | Tra trong danh sách nguồn nếu nghiệp vụ muốn giữ lựa chọn |
| Một lần reload lỗi khiến lần reload sau không chạy | `catchError` nằm ngoài `switchMap` của luồng lệnh dài hạn | Bắt lỗi trong inner request |
| Nút reload bấm nhưng không tạo request | Lệnh bị lọc qua comparator của điều kiện | Tách trigger lệnh khỏi local filter |
| Mở hai trang làm bộ lọc ảnh hưởng lẫn nhau | Facade có state UI đặt ở root ngoài ý muốn | Đặt state cục bộ ở component/route phù hợp |
| Hai component cùng cần danh sách nhưng gọi hai HTTP | Nhiều subscription vào Observable lạnh hoặc hai cache riêng | Chia sẻ data layer tại đúng scope, không bắt buộc chia sẻ filter |
| Getter của template tạo `http.get(...).pipe(...)` mới | `AsyncPipe` nhận Observable khác tham chiếu và resubscribe | Tạo pipeline một lần ở thuộc tính/facade |
| `computed` liên tục ghi sang Signal khác | Dùng side effect để “đồng bộ” dữ liệu dẫn xuất | Giữ computed thuần và đọc trực tiếp |
| Cache root còn dữ liệu của tài khoản trước | Không invalidate khi logout/đổi tenant | Tách/xóa cache theo quyền và vòng đời |
| Đổi query nhưng vẫn thấy response cũ | Request cũ chưa hủy hoặc cập nhật state ngoài nguồn điều phối | `switchMap`, kiểm tra ID/phiên bản khi cần |
| `@for` tạo lại nhiều view sau sort | `track` không ổn định hoặc dùng index sai mục đích | Dùng `track item.id` duy nhất và ổn định |

### Checklist trước khi triển khai một VM

Khi review code, hãy xác nhận:

1. **Nguồn sự thật:** Bản ghi gốc đang ở API response, store hay Signal nào? Có bị lưu trùng không?
2. **Phạm vi:** Bộ lọc và selection chỉ thuộc một màn hình hay cần dùng chung qua nhiều route?
3. **Trạng thái async:** Có phân biệt loading, failure, success rỗng và dữ liệu đã cũ không?
4. **Thứ tự biến đổi:** Lọc/sort/đếm/phân trang đang diễn ra ở client hay server, theo đúng tổng dữ liệu nào?
5. **Subscription:** Ai subscribe, ai hủy khi view bị destroy, và request cũ được xử lý thế nào?
6. **Kiểu dữ liệu:** Response từ bên ngoài có được kiểm tra trước khi đưa vào VM không?
7. **Kiểm thử:** Có test đổi local filter không gửi HTTP mới, test lỗi rồi retry, và test DOM sau cập nhật không?

Nếu những câu hỏi này đã có câu trả lời rõ ràng, view model thường có thể được biểu diễn bằng **một hoặc vài computed thuần**, không cần thêm một “mini-store” tự ghi `items/loading/error` vào nhiều nơi.

## 18. Bài tập thực hành: xây trang danh sách thiết bị thuê

Một màn hình Angular hiển thị các thiết bị cho thuê. Endpoint `GET /api/equipment` trả **toàn bộ danh sách thiết bị mà người dùng hiện tại được phép xem**, không phân trang tại server. Người dùng có thể:

- Tìm theo tên thiết bị (không phân biệt hoa/thường, bỏ khoảng trắng hai đầu).
- Chọn `cityId` là `null`, `HCM` hoặc `HN`.
- Chỉ xem thiết bị `available === true`.
- Sắp xếp `title-asc`, `price-asc` hoặc `price-desc`.
- Xem tối đa **2 thiết bị trên một trang**, chọn một thiết bị để xem chi tiết, và bấm “Tải lại”.

Dữ liệu giả lập lần tải đầu tiên:

| ID | Tên | Thành phố | `available` | Giá/ngày |
|---|---|---|---|---:|
| `E-01` | Xe đạp địa hình | `HCM` | `true` | 60.000 VND |
| `E-02` | Máy ảnh | `HN` | `true` | 120.000 VND |
| `E-03` | Ống kính | `HCM` | `false` | 90.000 VND |
| `E-04` | Bàn làm việc | `HCM` | `true` | 50.000 VND |

**Phần A — Thiết kế state và view model**

1. Khai báo `Equipment`, `RemoteState`, các Signal cục bộ và `CatalogVm`. Chỉ nhánh thành công mới có `items`, `totalMatches`, `pageCount` và `selected`.
2. Khai báo API service trả `Observable<readonly Equipment[]>`, kiểm tra JSON ở runtime. Không subscribe ngay trong API service.
3. Dùng một lệnh tải đầu tiên và nút reload tạo một pipeline `switchMap` với `loading/success/failure`. Bắt lỗi từng HTTP trong inner.
4. Chuyển remote state sang Signal bằng `toSignal` **một lần**. Tạo `computed<CatalogVm>` lọc/sort/phân trang theo Signal UI, không dùng effect để sao chép các giá trị dẫn xuất.
5. Viết template `@if` cho các pha dữ liệu và `@for (...; track item.id)` cho thiết bị. Nút đổi bộ lọc chỉ sửa local state, không gọi HTTP.

**Phần B — Các hành vi cần chứng minh**

6. Chọn `cityId = HCM`, `onlyAvailable = true`, `sortBy = price-asc`. Tính `totalMatches`, danh sách trang 1 và số trang.
7. Tiếp tục nhập `' XE '`. Xác nhận sau chuẩn hóa chỉ còn `E-01` và số trang vẫn có nghĩa. Xóa từ khóa rồi chuyển sang trang 2 nếu đủ kết quả.
8. Chọn `E-03` trước khi bật lọc sẵn sàng, sau đó bật lọc. Giải thích vì sao VM có thể vẫn giữ `selected = E-03` dù thiết bị không có trong `items` của trang hiện tại, và cách đổi chính sách nếu UX yêu cầu chỉ chọn item đang hiển thị.
9. Giả sử lần reload sau server bỏ `E-03` khỏi danh sách. Giải thích vì sao computed `selected` trả `null`, và vì sao không nên giữ một object `selectedEquipment` cũ độc lập.
10. Giả lập HTTP 503 ở lần reload tiếp theo, sau đó bấm “Thử lại” và nhận `[]`. UI phải phân biệt trạng thái lỗi với thành công nhưng không có dữ liệu.

**Phần C — Kiểm thử và mở rộng**

11. Viết test `HttpTestingController` xác nhận lọc/sort/page không tạo request bổ sung, nhưng reload tạo request mới và có thể hủy request cũ đang chờ.
12. Viết test `TestBed` xác nhận component `OnPush` hiển thị đúng hai thẻ ở `HCM` khi bật `onlyAvailable`.
13. Nếu server chỉ trả **một trang 20 thiết bị** từ hàng nghìn bản ghi, đề xuất hợp đồng response mới có `totalCount` và chuyển lọc/phân trang nào sang server. Không lấy `items.length` của trang server làm tổng khớp.
14. Nếu nhiều route phải đọc chung danh sách từ NgRx Store nhưng mỗi route có bộ lọc riêng, đề xuất nơi đặt dữ liệu server và nơi đặt các Signal cục bộ.

### Đáp án định hướng để tự đối chiếu

Với bộ lọc `HCM` + `onlyAvailable = true` + giá tăng dần, thiết bị khớp là `E-04` (50.000 VND) và `E-01` (60.000 VND). Do `pageSize = 2`, `totalMatches = 2`, `pageCount = 1`, `items` trang 1 gồm `[E-04, E-01]`. Thêm query `' XE '` chỉ còn `E-01` vì phép so sánh không phân biệt hoa/thường và bỏ khoảng trắng hai đầu. **Không có request HTTP mới** trong các bước này.

Nếu lọc `HCM` nhưng **không** bật `onlyAvailable`, có 3 thiết bị khớp và `pageCount = 2`: phân trang được áp dụng **sau khi lọc/sắp xếp**. Lựa chọn `E-03` không bị xóa chỉ vì bộ lọc ẩn nó nếu hợp đồng của màn hình cho phép giữ selection; sau khi server thực sự xóa `E-03`, `selected` không còn dữ liệu hợp lệ để hiển thị.

Lỗi HTTP phải tạo `failure`; response thành công `[]` phải tạo `success` với `emptyReason = 'no-data'`. Khi backend đã phân trang, `totalCount` do backend trả là nguồn đúng cho tổng kết quả. **Nguyên tắc cốt lõi:** dữ liệu ngoài là nguồn, local state mô tả thao tác, VM dẫn xuất nối hai nguồn; không nhân đôi state hay trộn lẫn các pha dữ liệu.

## 19. Ghi nhớ

**Tạo view model từ state và dữ liệu bên ngoài nghĩa là lấy một snapshot nhất quán để hiển thị, không phải lưu thêm một bản sao dữ liệu.** Dữ liệu API/Store có vòng đời và lỗi riêng; bộ lọc, kiểu sắp xếp, phân trang và lựa chọn là state cục bộ. Kết hợp chúng bằng `computed` hoặc một hàm dẫn xuất thuần, giữ các trạng thái async rõ ràng và chỉ đọc `items` khi dữ liệu tải thành công.

Khi dataset đủ nhỏ và được tải đầy đủ, hãy **lọc → sắp xếp → đếm → phân trang** ở client mà không phát thêm HTTP. Khi server đã quản lý query/page, để RxJS `switchMap` điều phối request mới nhất, dùng tổng số từ backend và tránh xử lý một trang như toàn bộ tập dữ liệu. `toSignal` kết nối Observable bên ngoài với state đồng bộ cho template; `AsyncPipe` là lựa chọn khác nếu UI đã làm việc trực tiếp với Observable. Với NgRx, Store có thể sở hữu dữ liệu dùng chung còn Signals cục bộ chỉ sở hữu tương tác của một view.

Cuối cùng, kiểm thử không chỉ nội dung danh sách mà cả **số request, thời điểm hủy, pha loading/failure/success, dữ liệu rỗng, trang hợp lệ và selection sau reload**. Một view model tốt giúp giao diện phản ứng đúng mà không biến mỗi event thành một lần gọi API hoặc một lần tự đồng bộ thủ công.
