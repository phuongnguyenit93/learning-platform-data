# Phân biệt local state, feature state, global state và server cache

## Mục tiêu học tập

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, chúng ta tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ, bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Một quyết định kiến trúc ảnh hưởng lâu dài đến tất cả những chủ đề đó là: **mỗi loại dữ liệu nên sống ở đâu và ai sở hữu quyền thay đổi?**

Bài thuộc chương **Thiết kế trạng thái**, với đề mục **“Phân biệt local state, feature state, global state và server cache”**. Bốn nhóm này không phải bốn thư viện và không nên phân biệt chỉ bằng việc “có dùng NgRx hay không”. Chúng khác nhau về **phạm vi chia sẻ, thời gian tồn tại, nguồn sự thật, cách cập nhật và chiến lược đồng bộ**.

Sau bài học, bạn có thể:

1. Giải thích rõ **local state**, **feature state**, **global state** và **server cache** bằng cùng một ví dụ ứng dụng Angular.
2. Lựa chọn chủ sở hữu dựa trên **ai đọc, ai ghi, khi nào reset và nơi nào có dữ liệu chuẩn**.
3. Dùng `signal`, `computed` và service có DI scope đúng cho local/feature/global state.
4. Phân biệt **dữ liệu server đã được tải** với **bản sao trạng thái client có thể tự quyết định**; hiểu các chính sách **query key, freshness, TTL, deduplication và invalidation**.
5. Tránh đưa mọi dữ liệu vào singleton/root Store chỉ vì nhiều component cần đọc, hoặc tự tạo HTTP riêng ở mọi component.
6. Kết hợp RxJS và NgRx khi có luồng tải bất đồng bộ, đồng thời không dùng `effect` để sao chép dữ liệu dẫn xuất giữa các tầng.
7. Kiểm thử ranh giới giữa các loại state, HTTP cache, hủy request cũ và reset dữ liệu theo người dùng.

> **Quy tắc nền tảng:** vị trí lưu state phải xuất phát từ **ý nghĩa và vòng đời dữ liệu**, không xuất phát từ API nào trông tiện nhất.

## 1. Bản đồ bốn loại trạng thái

Giả sử một ứng dụng quản lý khóa học có các màn hình: danh sách khóa học, chi tiết, giỏ hàng, quản trị tài khoản và bộ lọc tìm kiếm.

| Nhóm | Ví dụ điển hình | Ai sở hữu? | Khi nào thường kết thúc? | Nguồn sự thật |
| --- | --- | --- | --- | --- |
| **Local state** | Modal đang mở, tab đang chọn, input tìm kiếm chưa áp dụng, hover, lựa chọn tạm trong một component | Component hoặc view con | Khi component bị hủy hoặc thao tác được reset | Chính component |
| **Feature state** | Bộ lọc đã áp dụng trong khu vực danh sách, bước wizard đăng ký, lựa chọn tạm được nhiều component trong feature dùng | Feature facade/store tại route/component cha | Khi rời feature, hoàn tất quy trình hoặc reset chủ đích | Client trong phạm vi feature |
| **Global state** | Thông tin phiên đăng nhập dùng chung, ngôn ngữ giao diện, cấu hình chủ đề chung, trạng thái kết nối cấp ứng dụng | App-level service/store, thường root scope | Khi phiên ứng dụng kết thúc hoặc người dùng đổi phiên | Tùy trường; ứng dụng hoặc phiên đã xác minh |
| **Server cache** | Thông tin khóa học từ API, danh sách kết quả tìm kiếm, trạng thái đơn hàng được server trả về | Repository/query cache, có thể chia sẻ qua nhiều feature | Theo TTL, invalidation, identity, policy truy cập hoặc lifecycle cache | **Server** là nguồn có thẩm quyền |

Một thứ có thể được **đọc toàn ứng dụng** mà vẫn là **server cache**, không tự biến thành global client state. Ví dụ, 20 component cùng hiển thị tên khóa học đã tải từ server: tên đó vẫn là **dữ liệu thuộc server** và cần chiến lược stale/invalidate.

Ngược lại, một modal chỉ có một component đọc nhưng nội dung được lấy qua HTTP: trạng thái **modal mở/đóng** là local, còn **response HTTP** là server state/cache, dù cùng xuất hiện trong một component.

### 1.1. Sơ đồ kiến trúc

```mermaid
flowchart TB
  UI["Angular components"]
  LOCAL["Local Signals / Form state"]
  FEATURE["Feature facade / route-scoped store"]
  GLOBAL["Global app/session state"]
  CACHE["Server cache / query repository"]
  API["Backend API — source of truth"]
  UI --> LOCAL
  UI --> FEATURE
  UI --> GLOBAL
  UI --> CACHE
  FEATURE --> CACHE
  CACHE <-->|"load / refresh / invalidate"| API
```

Các mũi tên biểu diễn **quyền sử dụng/truy cập**, không bắt buộc mọi ứng dụng phải có đủ tất cả các tầng. Với màn hình nhỏ, local Signals và một HTTP request có thể là đủ. Khi nhiều component cùng làm việc trên một quy trình, feature facade giúp tập trung quyền ghi; khi cần chia sẻ server response, query cache tránh tải trùng.

### 1.2. Câu hỏi ra quyết định nhanh

Với mỗi dữ liệu, hãy hỏi theo thứ tự:

1. **Dữ liệu gốc thuộc về đâu?** Server, URL/router, người dùng đang nhập hay trạng thái giao diện?
2. **Ai cần đọc và thay đổi nó?** Một component, các component của một tính năng, hay nhiều feature độc lập?
3. **Vòng đời mong muốn?** Một lượt render, một màn hình, một phiên đăng nhập, hay đến khi cache stale?
4. **Có thể tính từ dữ liệu khác không?** Nếu có, ưu tiên `computed`/selector, không tạo thêm nguồn writable.
5. **Khi server hoặc một tab khác thay đổi dữ liệu, làm sao cập nhật?** Invalidate, refetch, websocket, polling, reconciliation hay optimistic update?
6. **Nếu người dùng đăng xuất hoặc đổi tenant, dữ liệu nào phải bị xóa?** Đây là câu hỏi bắt buộc với server cache và app state có phạm vi người dùng.

## 2. “Scope”, “nguồn sự thật” và “cache” là các trục khác nhau

Một lỗi phổ biến là xem bốn nhóm state như **một trục duy nhất**, ví dụ:

```text
local → feature → global → server cache
```

Đó không phải một thứ tự độ lớn chuẩn. **Server cache** mô tả **nguồn dữ liệu và chính sách đồng bộ**, trong khi **local/feature/global** mô tả **chủ sở hữu và phạm vi client**.

Ví dụ:

- Một HTTP cache có thể thuộc **riêng component** chi tiết, không phải cache global.
- Một cache theo khóa có thể nằm trong root service nhưng mỗi entry vẫn thuộc **một user/tenant**.
- Dữ liệu “người dùng hiện tại” là global view metadata nhưng được server xác minh; các thông tin hồ sơ sâu hơn có thể vẫn được tải qua query cache.
- Một feature state có thể chứa **bộ lọc client** và **tham chiếu tới kết quả server cache**, nhưng không nên lưu một bản sao độc lập của tất cả response nếu không có nhu cầu.

### 2.1. Ma trận hai chiều

| Dữ liệu | Phạm vi client | Authority | Hướng xử lý |
| --- | --- | --- | --- |
| `isDialogOpen` | Local | Component | `signal(false)` |
| `draftSearchTerm` | Local | Form input | `FormControl` hoặc `signal` |
| `appliedFilters` | Feature | Người dùng / router | Feature state hoặc URL, chọn một nguồn |
| `checkoutStep` | Feature | Luồng thao tác client | Feature facade/store |
| `theme` | Global | Preference người dùng | Root state, đồng bộ persistence nếu cần |
| `currentPrincipal` | Global | Phiên đã xác minh | Session service; server quyết định quyền thật |
| `courseDetail(id)` | Tùy vị trí tiêu thụ | Server | HTTP resource hoặc cache theo ID |
| `orders(query)` | Tùy vị trí tiêu thụ | Server | Keyed cache có trạng thái loading/error/freshness |

**Ý chính:** không phải mọi dữ liệu “dùng chung” đều là global business state; cũng không phải cứ đặt trong root service là cache đã có TTL, hủy hoặc đồng bộ.

## 3. Local state: giới hạn trong một component hoặc view

Local state mô tả tương tác chỉ có ý nghĩa với một vùng UI, không cần các phần khác điều phối.

Ví dụ trong bộ lọc khóa học:

- Có mở panel lọc hay không.
- Tab “Danh sách” hay “Dạng lưới”.
- Từ khóa người dùng **đang gõ nhưng chưa bấm Áp dụng**.
- Một item đang được highlight.
- Form control đang `touched`, `dirty` hoặc có lỗi local.

### 3.1. Standalone component với Signals

```ts
import { Component, computed, signal } from '@angular/core';

type DisplayMode = 'list' | 'grid';

@Component({
  selector: 'app-course-search-panel',
  standalone: true,
  template: `
    <button type="button" (click)="filtersOpen.update(v => !v)">
      {{ filtersOpen() ? 'Ẩn bộ lọc' : 'Hiện bộ lọc' }}
    </button>

    @if (filtersOpen()) {
      <label>
        Từ khóa tạm
        <input
          #keywordInput
          [value]="draftTerm()"
          (input)="draftTerm.set(keywordInput.value)"
        />
      </label>
      <p>Từ khóa chuẩn hóa: {{ normalizedTerm() }}</p>
    }

    <button type="button" (click)="displayMode.set('list')">
      Danh sách
    </button>
    <button type="button" (click)="displayMode.set('grid')">
      Dạng lưới
    </button>
    <p>Chế độ: {{ displayMode() }}</p>
  `
})
export class CourseSearchPanelComponent {
  readonly filtersOpen = signal(false);
  readonly displayMode = signal<DisplayMode>('list');
  readonly draftTerm = signal('');

  readonly normalizedTerm = computed(() =>
    this.draftTerm().trim()
  );
}
```

Không cần root service hoặc NgRx action chỉ để đóng/mở panel. State được tạo **một lần theo instance component**, và không cần tồn tại sau khi component bị hủy.

### 3.2. Reactive Forms cũng có local state

```ts
import { FormControl, FormGroup, Validators } from '@angular/forms';

readonly form = new FormGroup({
  title: new FormControl('', {
    nonNullable: true,
    validators: [Validators.required]
  }),
  category: new FormControl('all', { nonNullable: true })
});
```

`FormGroup` giữ dữ liệu và metadata của form đang biên tập. Không nhất thiết sao chép từng `FormControl.valueChanges` vào root store. Nếu người dùng đang sửa một **draft có thể sống qua nhiều route**, lúc đó cần chủ ý thiết kế feature state hoặc persistence; không tự nâng mọi form local thành global.

### 3.3. Khi nào local state cần được “nâng” lên feature?

Nếu một modal edit và danh sách ở component anh em cần cùng biết bản ghi đang sửa, đặt `selectedCourseId` trong feature facade hoặc component cha có thể hợp lý. Nhưng đừng nâng cả `isTooltipVisible` hoặc giá trị focus vào cùng store nếu chúng chỉ thuộc một view.

**Quy tắc:** nâng state tới **chủ sở hữu chung nhỏ nhất** có thể đáp ứng những consumer thực sự cần nó.

## 4. Feature state: phối hợp một quy trình hoặc khu vực nghiệp vụ

Feature state mô tả những lựa chọn và bước xử lý **dùng chung trong một tính năng**. Nó thường không nên sống vĩnh viễn ở root.

Ví dụ feature “Khám phá khóa học” có:

- Thanh tìm kiếm.
- Sidebar bộ lọc.
- Danh sách kết quả.
- Component đếm số điều kiện lọc.
- Trang con xem chi tiết rồi quay lại danh sách.

Các component này cần **cùng bộ lọc đã áp dụng** nhưng không nhất thiết các feature “Thanh toán” và “Quản trị tài khoản” phải đọc hoặc viết bộ lọc đó.

### 4.1. Feature facade đóng gói mutation

```ts
import { Injectable, computed, signal } from '@angular/core';

type Category = 'all' | 'angular' | 'rxjs';
type Sort = 'recent' | 'title';

interface CourseFilters {
  readonly term: string;
  readonly category: Category;
  readonly sort: Sort;
}

@Injectable()
export class CourseExplorerState {
  private readonly _filters = signal<CourseFilters>({
    term: '',
    category: 'all',
    sort: 'recent'
  });

  readonly filters = this._filters.asReadonly();

  readonly activeFilterCount = computed(() => {
    const f = this._filters();
    return Number(f.term.trim().length > 0) +
      Number(f.category !== 'all') +
      Number(f.sort !== 'recent');
  });

  readonly queryKey = computed(() => {
    const f = this._filters();
    return JSON.stringify([f.term.trim(), f.category, f.sort]);
  });

  applyFilters(next: CourseFilters): void {
    // Một lần ghi cho toàn bộ query, tránh trạng thái giữa chừng.
    this._filters.set({
      term: next.term,
      category: next.category,
      sort: next.sort
    });
  }

  reset(): void {
    this._filters.set({
      term: '',
      category: 'all',
      sort: 'recent'
    });
  }
}
```

`_filters` là nguồn writable private. Component chỉ được `filters()` hoặc gọi `applyFilters(...)`. `activeFilterCount` và `queryKey` là giá trị dẫn xuất; không tạo `signal` ghi thứ hai rồi dùng `effect` để đồng bộ.

### 4.2. Cung cấp service ở route/feature scope

```ts
import { Routes } from '@angular/router';
import { CourseExplorerState } from './course-explorer.state';
import { CoursesShellComponent } from './courses-shell.component';

export const routes: Routes = [
  {
    path: 'courses',
    component: CoursesShellComponent,
    providers: [CourseExplorerState],
    children: [
      {
        path: '',
        loadComponent: () =>
          import('./course-list.component')
            .then(m => m.CourseListComponent)
      },
      {
        path: ':id',
        loadComponent: () =>
          import('./course-detail.component')
            .then(m => m.CourseDetailComponent)
      }
    ]
  }
];
```

Các component dưới cây route được kích hoạt có thể inject **cùng instance** `CourseExplorerState` nếu resolve qua injector feature tương ứng. Scope và thời điểm hủy thực tế phụ thuộc route activation/reuse strategy và injector của router; không giả định mọi route-scoped service luôn bị hủy ngay khi URL rời route trong mọi cấu hình.

Một lựa chọn khác là đặt `providers: [CourseExplorerState]` ở component cha, nếu toàn bộ consumer nằm trong cây component đó.

### 4.3. Khi nào feature state nên giữ qua điều hướng?

Có sản phẩm muốn quay lại danh sách vẫn giữ `term/category/sort`, có sản phẩm muốn reset khi rời feature. Đây là **quy tắc UX**:

- Quay lại từ chi tiết trong cùng khu vực: có thể muốn giữ filter.
- Rời tính năng hoàn toàn: có thể reset.
- Reload trang hoặc chia sẻ URL: nếu filter cần khôi phục, xem xét **router query params**.
- Quay lại từ thanh toán: có thể cần giữ wizard draft nhưng không giữ dropdown đang mở.

Không nên chọn root singleton **chỉ** để giữ filter qua điều hướng, nếu URL hoặc route-level state là nguồn thích hợp hơn.

### 4.4. Feature state không nhất thiết giữ toàn bộ dữ liệu server

Feature store có thể giữ:

```ts
interface ExplorerUiState {
  readonly selectedCourseId: string | null;
  readonly filters: CourseFilters;
  readonly displayMode: 'list' | 'grid';
}
```

Trong khi response `Course[]` của API có thể nằm trong query cache. Feature state giữ **ý định tìm kiếm** và **lựa chọn UI**, cache giữ **dữ liệu server cho query**. Không nhất thiết copy response sang một array writable độc lập trong feature store chỉ để template đọc.

## 5. Global state: thông tin xuyên nhiều tính năng

Global state hữu ích khi nhiều feature độc lập cùng cần một sự thật client-level và thời gian tồn tại rộng hơn một route.

Ví dụ:

- Thông tin tài khoản/phiên **đã được xác minh** dùng để hiển thị tên, avatar và điều hướng.
- Locale/ngôn ngữ giao diện.
- Theme toàn ứng dụng.
- Một cấu hình client cần nhất quán ở mọi màn hình.
- Cờ trạng thái network/offline dùng chung, nếu sản phẩm có nhu cầu.

Global state **không phải nơi chứa mọi input, modal, lỗi HTTP và danh sách server**.

### 5.1. Session metadata service ở root

```ts
import { Injectable, computed, signal } from '@angular/core';

interface Principal {
  readonly userId: string;
  readonly displayName: string;
  readonly roles: readonly string[];
}

@Injectable({ providedIn: 'root' })
export class SessionState {
  private readonly _principal = signal<Principal | null>(null);

  readonly principal = this._principal.asReadonly();

  readonly signedIn = computed(() =>
    this._principal() !== null
  );

  readonly displayName = computed(() =>
    this._principal()?.displayName ?? 'Khách'
  );

  // Chỉ nhận dữ liệu từ luồng xác minh phiên có kiểm soát.
  setVerifiedPrincipal(principal: Principal): void {
    this._principal.set({
      userId: principal.userId,
      displayName: principal.displayName,
      roles: [...principal.roles]
    });
  }

  clearSession(): void {
    this._principal.set(null);
  }
}
```

Các property này **không tự xác thực** người dùng. Server vẫn phải xác minh token/session và phân quyền trên từng API. Việc ẩn nút khi `roles` không phù hợp chỉ là UX, không phải kiểm soát quyền truy cập tin cậy.

### 5.2. Đăng xuất là ranh giới của cả global state và server cache

Khi người dùng A đăng xuất và người dùng B đăng nhập trên cùng phiên browser:

1. Global `SessionState` đổi danh tính.
2. Các UI feature riêng của A phải reset hoặc bị hủy.
3. Các server cache chứa dữ liệu riêng tư của A phải **clear/invalidate**.
4. Những request A còn chờ không được phép ghi lại vào cache đang phục vụ B.
5. Hệ thống nên bảo đảm query key có đủ **tenant/user scope**, và quyền truy cập vẫn được server kiểm tra.

Chỉ gọi `session.clearSession()` không tự xóa một `Map` cache nằm trong repository khác. Cần có **logout workflow** phối hợp các owner đúng thứ tự. Không đưa token/secret vào Signal/log/debug tool vô cớ.

### 5.3. Khi nào NgRx phù hợp với global state?

NgRx Store là lựa chọn hợp lý nếu trạng thái toàn ứng dụng có nhiều action/feature, effect cần phối hợp và lợi ích từ reducer, selector, devtools. Tuy nhiên root Signals service cũng đủ cho theme/locale/session metadata nhỏ.

**Chọn NgRx vì nhu cầu quản lý trạng thái và luồng action**, không phải vì dữ liệu được gọi là “global”. Một tập state quá nhỏ không tự tốt hơn chỉ vì dùng Store.

## 6. Server cache: bản sao dữ liệu có nguồn sự thật ở server

Server cache chứa những dữ liệu **được tải từ API** để giảm request trùng và cải thiện UX. Khác với client state thuần, cache phải trả lời: **dữ liệu này còn mới không, thuộc query nào, có cần tải lại không, và khi nào phải quên nó?**

Ví dụ:

```text
GET /api/courses/C101
→ { id: "C101", title: "Angular Signals", priceVnd: 250000 }
```

Đây là giá trị **do server quyết định**. Nếu người dùng sửa khóa học từ một màn hình khác, bản cache trước đó có thể không còn đúng. Một `signal<Course>` trong root service không tự có chính sách revalidate.

### 6.1. Những đặc tính của cache thực thụ

| Khía cạnh | Câu hỏi phải trả lời |
| --- | --- |
| **Query key** | Hai request nào tương đương? Có đủ ID, filter, sort, page, user/tenant chưa? |
| **Fetch policy** | Khi nào tải đầu tiên, khi nào tải lại? |
| **Freshness** | Dữ liệu còn “fresh” trong bao lâu? TTL có áp dụng không? |
| **Stale data** | Có được hiển thị trong lúc refetch không? UI có ghi rõ đang làm mới không? |
| **Deduplication** | Hai component yêu cầu cùng key đồng thời có dùng chung một request không? |
| **Invalidation** | Sau mutation, entry nào cần đánh dấu cũ hoặc refetch? |
| **Cancellation** | Request cũ bị hủy khi key/scope thay đổi ra sao? |
| **Error semantics** | HTTP lỗi có giữ dữ liệu cache cũ không, thông báo gì? |
| **Ownership/GC** | Cache sống đến khi nào, giới hạn số entry, có memory leak không? |
| **Identity/security** | Có dữ liệu riêng tư qua ranh giới đăng nhập/tenant không? |

**Một HTTP response đưa vào NgRx Store không tự biến thành server cache hoàn chỉnh.** Cache là **hợp đồng chính sách**, không phải tên nơi lưu.

### 6.2. Phân biệt cache với dữ liệu được client chỉnh sửa

```text
source of truth: backend course record
        │
        ├── GET → server cache entry
        │         ├── loading / ready / error
        │         └── fetchedAt / stale / invalidation
        │
        └── PATCH/PUT → backend xác nhận cập nhật
                        └── cache invalidate hoặc reconcile
```

Nếu form edit đang sửa tiêu đề chưa lưu, **nội dung form đó là draft client/feature**, không phải “giá trị server mới”. Chỉ sau khi backend xác nhận, có thể cập nhật cache theo response hoặc yêu cầu refetch.

## 7. Query key, TTL và invalidation: đừng dùng một mảng chung cho mọi truy vấn

Giả sử người dùng tìm kiếm khóa học:

```text
GET /api/courses?q=angular&sort=recent&page=1
GET /api/courses?q=rxjs&sort=recent&page=1
GET /api/courses?q=angular&sort=title&page=1
```

Đó là **ba query khác nhau**. Nếu cache chỉ dùng key `'courses'` thì response có thể bị ghi đè sai và khi quay lại màn hình, danh sách thuộc bộ lọc cũ bị trình bày như của bộ lọc mới.

### 7.1. Key từ tham số thực sự thay đổi response

```ts
interface CourseQuery {
  readonly term: string;
  readonly sort: 'recent' | 'title';
  readonly page: number;
  readonly pageSize: number;
  readonly tenantId: string | null;
}

function queryKey(q: CourseQuery): string {
  return JSON.stringify([
    q.tenantId,
    q.term.trim(),
    q.sort,
    q.page,
    q.pageSize
  ]);
}
```

Khi `tenantId` ảnh hưởng quyền truy cập dữ liệu, phải được đưa vào key hoặc toàn bộ cache phải tách theo security scope khác. Nếu response còn phụ thuộc locale, permission, API version hoặc danh mục, bổ sung tương ứng.

**Lưu ý:** query key chỉ giúp client tổ chức cache; backend vẫn chịu trách nhiệm kiểm tra quyền và không được tin `tenantId` client cung cấp để cho phép truy cập.

### 7.2. TTL không giống vòng đời của một component

- `TTL = 60 giây`: một chính sách **freshness**, nghĩa là sau 60 giây entry có thể được coi là stale.
- Component bị hủy: một sự kiện **lifecycle**; không nhất thiết phải xóa cache nếu màn hình khác dùng chung.
- User đăng xuất: một sự kiện **identity** có thể cần xóa **ngay lập tức**, bất kể entry mới được tải cách đây 1 giây.
- Mutation thành công: một sự kiện **invalidation/reconciliation**, cũng có thể cần tải lại trước khi TTL hết.

Đừng hiểu `TTL` là “xóa entry sau 60 giây” nếu code chỉ thực hiện **stale-on-access**. TTL chỉ hoạt động theo cách mà implementation định nghĩa.

### 7.3. Bản ghi có thể cũ mà vẫn hữu ích

Với UI danh sách công khai, có thể dùng **stale-while-revalidate**:

1. Hiển thị dữ liệu cache cũ có nhãn “Đang làm mới”.
2. Gửi một request revalidate.
3. Khi thành công, thay bằng dữ liệu mới.
4. Nếu lỗi, giữ dữ liệu cũ và hiển thị cảnh báo.

Với giá thanh toán hoặc quyền truy cập, cách này có thể không phù hợp; server phải xác nhận dữ liệu **tại thời điểm thực hiện giao dịch**. Không dùng cache stale làm quyết định nghiệp vụ nhạy cảm.

## 8. Ví dụ server cache theo ID với Signals và HttpClient

Để phân biệt rõ server cache với feature state, ta xây một repository **dùng chung thông tin khóa học theo ID**. Những nguyên tắc:

- Mỗi ID có một **entry Signal ổn định**.
- Hai component hỏi cùng ID khi HTTP đầu còn chờ **không tạo hai request**.
- Dữ liệu có `loadedAt`, với TTL minh họa 60 giây.
- Khi entry hết hạn **và được truy cập qua `watch`**, repository tải lại; không có timer tự chạy nền.
- `invalidate(id)` yêu cầu refetch và giữ người đang đọc cùng Signal.
- `clearAll()` ngắt request còn chờ, reset dữ liệu trước khi bỏ entry, phù hợp ở ranh giới logout.
- Chỉ repository có quyền cập nhật cache entry.

Đây là implementation minh họa quy mô nhỏ, không tự có giới hạn số entry, LRU eviction, cache persistence hay sync nhiều tab. Với ứng dụng lớn, nên cân nhắc một thư viện query/cache chuyên dụng hoặc chiến lược state phù hợp đã có.

### 8.1. Kiểu dữ liệu và trạng thái

```ts
import {
  Injectable,
  Signal,
  WritableSignal,
  signal,
  inject
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Subscription } from 'rxjs';

interface Course {
  readonly id: string;
  readonly title: string;
  readonly priceVnd: number;
}

type CacheState<T> =
  | { kind: 'idle'; data: null }
  | { kind: 'loading'; data: T | null }
  | { kind: 'ready'; data: T; loadedAt: number }
  | { kind: 'error'; data: T | null; message: string };

interface CacheEntry<T> {
  writable: WritableSignal<CacheState<T>>;
  readable: Signal<CacheState<T>>;
  loadedAt: number;
  requestId: number;
  inFlight: Subscription | null;
}
```

Tách `data` và trạng thái `loading/error` cho phép UI biết một giá trị có phải đang được revalidate không. Nếu `data !== null` trong lúc loading, đó là **dữ liệu cũ tạm giữ**; UI không nên tuyên bố dữ liệu mới đã được server xác nhận.

### 8.2. Repository

```ts
@Injectable({ providedIn: 'root' })
export class CourseCacheRepository {
  private readonly http = inject(HttpClient);

  private readonly entries = new Map<string, CacheEntry<Course>>();
  private readonly ttlMs = 60_000;

  // Chỉ gọi tại setup component/service/handler có chủ đích,
  // không gọi lặp lại từ template hoặc computed().
  watch(rawId: string): Signal<CacheState<Course>> {
    const id = rawId.trim();

    if (!id) {
      throw new Error('Course ID không được rỗng.');
    }

    let entry = this.entries.get(id);

    if (!entry) {
      const writable = signal<CacheState<Course>>({
        kind: 'idle',
        data: null
      });

      entry = {
        writable,
        readable: writable.asReadonly(),
        loadedAt: 0,
        requestId: 0,
        inFlight: null
      };

      this.entries.set(id, entry);
      this.load(id, entry);
    } else if (
      entry.loadedAt > 0 &&
      Date.now() - entry.loadedAt >= this.ttlMs &&
      entry.inFlight === null
    ) {
      // TTL được kiểm tra khi consumer gọi watch() lại.
      this.load(id, entry);
    }

    return entry.readable;
  }

  // Sau PUT/PATCH thành công: revalidate đúng bản ghi đã sửa.
  invalidate(rawId: string): void {
    const id = rawId.trim();
    const entry = this.entries.get(id);

    if (!entry) return;

    entry.loadedAt = 0;
    this.load(id, entry);
  }

  // Phục vụ logout/đổi identity hoặc ranh giới dữ liệu riêng tư.
  clearAll(): void {
    for (const entry of this.entries.values()) {
      entry.requestId++;
      entry.inFlight?.unsubscribe();
      entry.inFlight = null;
      entry.loadedAt = 0;
      entry.writable.set({ kind: 'idle', data: null });
    }

    this.entries.clear();
  }

  private load(id: string, entry: CacheEntry<Course>): void {
    // Hủy lượt cũ (nếu có), rồi tạo request identity mới.
    entry.requestId++;
    const mine = entry.requestId;

    entry.inFlight?.unsubscribe();
    entry.inFlight = null;

    const previous = entry.writable().data;

    entry.writable.set({
      kind: 'loading',
      data: previous
    });

    const request = this.http.get<Course>(
      '/api/courses/' + encodeURIComponent(id)
    ).subscribe({
      next: course => {
        if (entry.requestId !== mine) return;

        if (
          course.id !== id ||
          !Number.isFinite(course.priceVnd)
        ) {
          entry.writable.set({
            kind: 'error',
            data: previous,
            message: 'Phản hồi không đúng hợp đồng dữ liệu.'
          });
          return;
        }

        const loadedAt = Date.now();
        entry.loadedAt = loadedAt;
        entry.writable.set({
          kind: 'ready',
          data: course,
          loadedAt
        });
      },
      error: () => {
        if (entry.requestId !== mine) return;

        entry.inFlight = null;
        entry.writable.set({
          kind: 'error',
          data: previous,
          message: 'Không tải được khóa học.'
        });
      },
      complete: () => {
        if (entry.requestId === mine) {
          entry.inFlight = null;
        }
      }
    });

    // Hỗ trợ cả nguồn trả đồng bộ trong unit test.
    entry.inFlight = request.closed ? null : request;
  }
}
```

### 8.3. Đọc cache ở hai consumer

```ts
// Trong component A, thuộc injection context Angular:
private readonly cache = inject(CourseCacheRepository);

readonly course = this.cache.watch('C101');

// Trong component B cùng dùng root repository:
private readonly cache = inject(CourseCacheRepository);

readonly course = this.cache.watch('C101');
```

Hai component **khác instance** có field riêng nhưng nhận **cùng reference Signal trong entry** nếu repository và key giống nhau. Khi HTTP đang chờ, `watch` lần hai không tạo request mới. Khi HTTP hoàn tất, cả hai đọc cùng kết quả.

**Không đặt `cache.watch('C101')` trực tiếp trong template**: method có thể kiểm tra TTL và khởi động refetch, nên không phải phép tính thuần dành cho render. Khởi tạo một lần ở field hoặc thông qua facade có lifecycle rõ.

### 8.4. Những gì cache mẫu chưa hỗ trợ

Không nên xem mẫu này là production cache hoàn chỉnh:

- Không có **LRU/max entries**; `Map` có thể tăng theo mọi ID từng truy cập.
- Không tự refresh bằng timer khi TTL hết; chỉ kiểm tra stale **khi gọi `watch`**.
- Không có **query cache theo filter/page**, chỉ theo ID.
- Không có cơ chế dedupe giữa **nhiều tab/browser/server instances**.
- Không có chiến lược xử lý collision, rate limit hay retry có backoff.
- Không có validation schema đầy đủ: việc kiểm tra `id` và `priceVnd` chỉ minh họa.
- Không có phiên bản server/ETag; không giải quyết concurrent writes.
- Sau `clearAll()`, consumer còn giữ Signal cũ sẽ thấy `idle`; muốn tải lại dưới phiên mới phải tạo/đăng ký entry phù hợp.
- Không phân tách cache theo user/tenant; chỉ dùng được cho dữ liệu công khai hoặc khi **clearAll** được phối hợp nghiêm ngặt. Với dữ liệu riêng tư, cần security scope rõ ngay trong key/cache owner.

Mục tiêu là hiểu **đặc tính** cache, không phải viết một query library từ đầu.

## 9. Tích hợp bốn nhóm state trong cùng một màn hình

Giả sử một màn hình “Khám phá khóa học” có:

- Một sidebar có thể mở/đóng.
- Bộ lọc đã áp dụng và cách hiển thị danh sách.
- Tên người dùng trên app header.
- Kết quả HTTP của danh sách và chi tiết.

Phân loại:

| Giá trị | Nơi đề xuất | Vì sao |
| --- | --- | --- |
| `sidebarOpen` | Local `signal` trong sidebar/component | Chỉ điều khiển UI tạm thời |
| `draftSearchTerm` | Local `FormControl` | Người dùng chưa commit |
| `appliedFilters` | Feature `CourseExplorerState` | Sidebar và list cùng dùng |
| `selectedCourseId` | Feature hoặc route parameter | Cần phối hợp navigation/detail |
| `displayMode` | Local hoặc feature tùy số consumer và UX | Không tự cần global |
| `currentPrincipal` | Global `SessionState` | Header/nhiều feature cần |
| `courseDetail(id)` | Server cache hoặc HTTP resource | Server là source of truth |
| `courseList(query)` | Server cache theo query hoặc HTTP pipeline | Kết quả phụ thuộc filter, page, tenant |
| `visibleCourseCount` | `computed`/selector | Dẫn xuất từ dữ liệu đang hiển thị |
| `isRefreshing` | Trạng thái query/cache | Phản ánh vòng đời HTTP, không nên đặt global chung |

### 9.1. Luồng dữ liệu đề xuất

```mermaid
flowchart TD
  RAW["Local form draft / sidebarOpen"]
  APPLY["User áp dụng bộ lọc"]
  FEATURE["Feature filters Signal"]
  QUERY["Query key"]
  REPO["Server query cache / RxJS HTTP pipeline"]
  SERVER["API"]
  RESULT["Readonly remote result"]
  DERIVED["computed: visible / count / hasResults"]
  VIEW["Angular template"]
  GLOBAL["Global session metadata"]
  RAW --> APPLY
  APPLY --> FEATURE
  FEATURE --> QUERY
  QUERY --> REPO
  REPO <-->|"GET / invalidate / refetch"| SERVER
  REPO --> RESULT
  RESULT --> DERIVED
  DERIVED --> VIEW
  GLOBAL --> VIEW
  RAW --> VIEW
```

### 9.2. Đừng tạo vòng hai chiều không có chủ sở hữu

Anti-pattern:

```ts
// Local Signal → effect → feature WritableSignal
// feature Signal → effect khác → global WritableSignal
// global Signal → effect thứ ba → local Signal
```

Ba nguồn ghi có thể cùng đại diện một filter, tạo loop, delay và trạng thái mâu thuẫn. Hãy xác định **một nguồn** cho “applied filters”; local form chỉ giữ bản nháp tạm. Khi bấm Áp dụng, chuyển snapshot vào feature command:

```ts
apply(): void {
  this.explorer.applyFilters({
    term: this.form.controls.term.value,
    category: this.form.controls.category.value,
    sort: this.form.controls.sort.value
  });
}
```

`computed` tính các giá trị từ nguồn; không dùng effect chỉ để sao chép một state đã có.

## 10. Khi nào URL là nguồn trạng thái?

Bộ lọc tìm kiếm, ID record và số trang đôi khi phải tồn tại sau reload hoặc chia sẻ được bằng link:

```text
/courses?term=angular&sort=recent&page=2
```

URL không phải “global state” theo nghĩa root Store; nó là **trạng thái điều hướng** do Router quản lý. Trong một màn hình tìm kiếm có bookmark, router có thể là **nguồn được commit** cho filter/page, còn form local giữ dữ liệu người dùng đang chỉnh.

### 10.1. Sơ đồ tránh vòng lặp

```text
Router query params (committed)
         |
         v
Feature read model (query)
         |
         v
HTTP query key → result/cache

Form input local (draft)
         |
  [Apply / Search]
         |
         v
Router.navigate(...) thay query params
```

Không cần đồng bộ cả hai chiều bằng hai effect vô điều kiện. Dùng command có ranh giới rõ:

- Route thay đổi (Back/Forward): đọc params, dựng query và tải dữ liệu.
- Người dùng bấm Áp dụng: cập nhật URL; route trở thành truy vấn đã cam kết.
- Nhập vài ký tự nhưng chưa bấm: chỉ thay local draft.

Nếu sản phẩm muốn search-as-you-type, có thể cập nhật router sau debounce hoặc quản lý “raw” vs “committed” filter. Đừng gán dữ liệu của filter cũ thành kết quả của input mới.

### 10.2. Tham số URL không mặc định đáng tin

URL do người dùng tự sửa được. Hãy parse/validate page, sort, category trước khi dùng. Một `page=-999` hoặc `sort=unknown` không nên làm state vi phạm invariant hoặc tạo request vô hạn.

## 11. RxJS ở ranh giới bất đồng bộ, Signals ở bề mặt trạng thái

Không có quy tắc “Signals cho local, NgRx cho global, RxJS cho server” áp dụng cứng nhắc. Đây là ba công cụ có vai trò bổ sung:

- **Signals**: biểu diễn trạng thái đồng bộ có thể đọc ngay, `computed` cho giá trị dẫn xuất.
- **RxJS**: điều phối luồng event và HTTP, đặc biệt **debounce/cancel/retry/concurrency**.
- **NgRx**: tổ chức action/reducer/selector/effect khi ứng dụng cần state và nghiệp vụ có cấu trúc lớn.

### 11.1. Ví dụ feature filter → HTTP → Signal

```ts
import { Component, computed, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

interface Course {
  readonly id: string;
  readonly title: string;
}

type ListState =
  | { kind: 'loading'; key: string }
  | { kind: 'ready'; key: string; items: readonly Course[] }
  | { kind: 'error'; key: string; message: string };

@Component({
  selector: 'app-courses-by-feature-filter',
  standalone: true,
  template: `
    @if (view(); as state) {
      @if (state.kind === 'loading') {
        <p>Đang tải...</p>
      } @else if (state.kind === 'error') {
        <p role="alert">{{ state.message }}</p>
      } @else {
        <p>{{ count() }} kết quả.</p>
        @for (course of state.items; track course.id) {
          <p>{{ course.title }}</p>
        }
      }
    }
  `
})
export class CoursesByFilterComponent {
  private readonly http = inject(HttpClient);
  private readonly explorer = inject(CourseExplorerState);

  // Một bridge được tạo một lần, không tạo lại trong template.
  private readonly filters$ = toObservable(this.explorer.filters);

  private readonly list$ = this.filters$.pipe(
    distinctUntilChanged((a, b) =>
      JSON.stringify([a.term.trim(), a.category, a.sort]) ===
      JSON.stringify([b.term.trim(), b.category, b.sort])
    ),
    switchMap(filters => {
      const key = JSON.stringify([
        filters.term.trim(),
        filters.category,
        filters.sort
      ]);

      return this.http.get<readonly Course[]>('/api/courses', {
        params: {
          q: filters.term.trim(),
          category: filters.category,
          sort: filters.sort
        }
      }).pipe(
        map((items): ListState => ({
          kind: 'ready',
          key,
          items
        })),
        startWith({ kind: 'loading', key } as ListState),
        // Lỗi trong inner: bộ lọc mới vẫn kích hoạt HTTP.
        catchError(() => of<ListState>({
          kind: 'error',
          key,
          message: 'Không tải được khóa học.'
        }))
      );
    })
  );

  readonly state = toSignal(this.list$, {
    initialValue: {
      kind: 'loading',
      key: this.explorer.queryKey()
    } as ListState
  });

  // Khi form/feature đã commit filter mới nhưng toObservable
  // chưa kịp phát, không trình bày response cũ cho query mới.
  readonly view = computed<ListState>(() => {
    const key = this.explorer.queryKey();
    const state = this.state();

    return state.key === key
      ? state
      : { kind: 'loading', key };
  });

  readonly count = computed(() => {
    const state = this.view();
    return state.kind === 'ready'
      ? state.items.length
      : 0;
  });
}
```

Ví dụ này là **HTTP pipeline cho một màn hình**, không có cache theo query key giữa nhiều component. Khi nhiều màn hình dùng lại cùng query, có thể bổ sung repository/cache ở scope phù hợp. Ngược lại, nếu chỉ một component dùng dữ liệu, không bắt buộc phải xây cache phức tạp.

### 11.2. `switchMap` chỉ hủy inner khi query mới đã phát

`toObservable` phát theo cơ chế ổn định Signal; nếu có debounce, một HTTP cũ có thể hoàn tất trong khoảng người dùng vừa chọn filter mới nhưng pipeline chưa nhận emission. `view` dùng key từ Signal feature hiện hành để **che response không còn khớp**.

`switchMap` dọn subscription HTTP cũ khi emission mới tới. Unsubscribe không bảo đảm backend đã rollback mutation; mẫu này dùng **GET đọc dữ liệu**.

### 11.3. `toSignal` không có cache theo key tự động

`toSignal(this.list$)` tạo một Signal nhận emission từ Observable đang subscribe. Nó không mặc định lưu mọi lần truy vấn `angular/rxjs` để lần sau quay lại sử dụng cache đã có. **Query cache** cần key, policy freshness và entry được sở hữu riêng.

## 12. NgRx: local/feature/global không được xác định bằng tên Store

NgRx Store thường được dùng cho feature/global state, nhưng lựa chọn đó không bắt buộc trong mọi dự án.

### 12.1. Các tầng NgRx quen thuộc

```text
Component
  │ dispatch action
  ▼
Reducer (state client do feature/global sở hữu)
  │
  ├── Selector / selectSignal → component
  │
  └── NgRx Effect (action → HTTP → success/failure action)
                                 │
                                 ▼
                              Reducer
```

Trong feature quản lý danh sách:

- Reducer có thể sở hữu `appliedFilters`, `selectedId` và một số UI state quan trọng.
- Selector dẫn xuất `queryKey` và `activeFilterCount`.
- Effect tải dữ liệu theo action, có concurrency policy.
- Response server có thể được lưu trong Store **nếu có query identity, freshness/invalidation và quyền cập nhật rõ**, hoặc để ở một cache chuyên biệt.

### 12.2. Facade mỏng dùng `selectSignal`

```ts
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';

// CourseActions và selectors là thành phần giả định của feature.

@Injectable()
export class CourseExplorerFacade {
  private readonly store = inject(Store);

  readonly filters = this.store.selectSignal(selectExplorerFilters);
  readonly selectedId = this.store.selectSignal(selectSelectedCourseId);

  applyFilters(filters: CourseFilters): void {
    this.store.dispatch(
      CourseActions.filtersApplied({ filters })
    );
  }

  selectCourse(id: string): void {
    this.store.dispatch(
      CourseActions.courseSelected({ id })
    );
  }
}
```

Facade giúp component không cần biết action/reducer chi tiết và giữ API nghiệp vụ thống nhất. Nhưng **đưa cùng `filters` vào Signal writable cục bộ rồi tự đồng bộ ngược vào NgRx** là một nguồn trùng không cần thiết.

### 12.3. Khi nào dùng NgRx Entity?

NgRx Entity hữu ích cho **collection chuẩn hóa** theo ID:

```ts
interface CourseEntities {
  readonly ids: readonly string[];
  readonly entities: Readonly<Record<string, Course>>;
}
```

Chuẩn hóa giúp tránh lưu cùng object ở nhiều nơi, nhưng **`entities` không tự giải quyết invalidation/cache freshness**. Nếu server thay đổi một khóa học, bạn vẫn phải biết:

- Key query nào cần refresh?
- Lần response nào còn hợp lệ?
- Có nên giữ dữ liệu stale hay clear?
- Nếu user đổi phiên, entity nào được phép giữ?

Không nên gọi một danh sách NgRx Entity là “server cache hoàn chỉnh” chỉ vì nó có `id`.

### 12.4. Global Store vẫn có feature boundary

Dù dùng một NgRx Store cấp root, các feature slice vẫn có thể được đăng ký/lazy-loaded và có ranh giới nghiệp vụ. “Một Store” ở runtime không đồng nghĩa mọi state đều có **cùng owner hoặc lifecycle** về mặt thiết kế.

## 13. Mutation server, optimistic update và invalidation

Một tình huống hay tạo sự trùng lặp state là sửa một khóa học:

- Form edit cục bộ có `titleDraft`.
- Feature state biết `editingCourseId`.
- Server cache có dữ liệu hiện tại `Course`.
- Người dùng bấm Lưu.

### 13.1. Dòng dữ liệu chuẩn

```text
Local draft (chưa lưu)
        │
        ▼
User bấm Save / autosave command
        │
        ▼
HTTP PATCH/PUT + version nếu có
        │
        ├── Thành công → cập nhật/invalidate cache
        │                 └── những consumer khác nhận data mới
        │
        └── Thất bại → giữ draft, báo lỗi, cho retry
```

Đừng gán `courseCache.set(form.getRawValue())` như dữ liệu đã lưu trước khi server xác nhận nếu UX không tuyên bố rõ đó là **optimistic** và có rollback/reconciliation.

### 13.2. Ba chiến lược sau mutation

| Chiến lược | Cách làm | Khi phù hợp | Rủi ro |
| --- | --- | --- | --- |
| **Invalidate + refetch** | Sau save thành công, đánh dấu cache cũ và gửi GET lại | Server có nhiều quy tắc transform/validation | Thêm round-trip |
| **Update cache từ response server** | Dùng object đã được server trả sau commit | Server trả bản canonical đầy đủ | Phải bảo đảm response thuộc đúng ID/version |
| **Optimistic update** | Hiển thị thay đổi ngay trước HTTP; nếu lỗi thì rollback/reconcile | Thao tác nhanh, tỷ lệ thành công cao | Race giữa mutation, rollback, dữ liệu đến từ nơi khác |

Với optimistic update, chỉ lưu “old value” rồi rollback thẳng sau lỗi **không đủ** nếu có mutation mới hơn đã hoàn tất trong lúc chờ. Cần **mutation ID/version**, hoặc rollback có điều kiện, hoặc refetch để không ghi đè kết quả mới hơn.

### 13.3. Không nhầm state pending với server cache mới

Khi edit đang pending:

```ts
type CourseEditStatus =
  | { kind: 'editing'; draft: CourseDraft }
  | { kind: 'saving'; draft: CourseDraft }
  | { kind: 'error'; draft: CourseDraft; message: string }
  | { kind: 'saved'; savedId: string };
```

`draft` vẫn là **client work in progress**. Cache chỉ được coi là canonical sau response xác nhận, hoặc được gắn nhãn optimistic/stale để consumer biết trạng thái chưa chắc chắn.

### 13.4. Hủy HTTP không phải hoàn tác server

`switchMap` phù hợp cho các **GET theo ID mới nhất**, nhưng có thể nguy hiểm nếu dùng tùy tiện cho các `PUT` cùng record: unsubscribe ở client không bảo đảm server dừng ghi. Với cập nhật cần giữ thứ tự, xem `concatMap`, ETag/If-Match hoặc idempotency theo hợp đồng backend.

## 14. Vòng đời DI, reset và giới hạn bộ nhớ

Một kiến trúc state đúng còn phải trả lời **khi nào tài nguyên được dọn**.

| Scope | Công cụ thường dùng | Khi cần chú ý |
| --- | --- | --- |
| Local component | Field `signal`/FormGroup, `DestroyRef` | Khi view bị hủy, subscription/listener phải teardown |
| Feature | Component/route `providers`, feature Store/facade | Router reuse có thể giữ scope lâu hơn dự đoán |
| Global | `providedIn: 'root'`, root NgRx Store | Đổi user/logout phải reset dữ liệu phù hợp |
| Server cache | Repository/cache layer hoặc query library | TTL, eviction, refcount, identity, invalidation |
| URL navigation | Angular Router | Back/Forward, reload, route params, lịch sử trình duyệt |

### 14.1. Cùng tên service không có nghĩa cùng instance

```ts
@Injectable({ providedIn: 'root' })
export class ExampleStateService {}
```

Nếu một component khai báo `providers: [ExampleStateService]`, component đó nhận **instance riêng**, che instance root trong injector hierarchy. Những component con có thể dùng instance riêng đó, nhưng sibling ở scope khác vẫn nhận root hoặc provider khác.

Vì vậy khi review “feature state đang bị reset sai”, cần xem **nơi provider được khai báo** chứ không chỉ file service.

### 14.2. Dùng `takeUntilDestroyed` ở subscription thuộc component/feature

```ts
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

private readonly destroyRef = inject(DestroyRef);

ngOnInit(): void {
  this.form.valueChanges.pipe(
    takeUntilDestroyed(this.destroyRef)
  ).subscribe(value => {
    // Một side effect có owner là component.
  });
}
```

`DestroyRef` của một singleton root service sống khác với `DestroyRef` của component. Hủy component **không tự hủy** HTTP do root cache/service đang sở hữu nếu request đó không được gắn vòng đời component.

### 14.3. LRU, eviction và reference của Signal

Trong ví dụ `CourseCacheRepository`, `Map` không có eviction. Nếu hàng chục nghìn ID được truy cập trong một phiên dài, các entry có thể tích lũy và tốn bộ nhớ.

Nếu bổ sung LRU/eviction, cần phân biệt:

- Xóa entry khỏi `Map` chỉ ngăn lookup mới tìm thấy entry; consumer còn giữ `Signal` cũ vẫn có thể đọc dữ liệu cũ.
- Nếu consumer đang dùng entry cũ, cần hợp đồng `subscription/refCount` hoặc thông báo stale/idle để tránh hiển thị giá trị không còn được quản lý.
- Xóa cache theo user phải reset dữ liệu private còn trong những Signal đã trả cho consumer, không chỉ `entries.clear()`.

Dữ liệu có mức nhạy cảm cao có thể cần teardown toàn bộ view/feature khi logout và không giữ entry quá vòng đời người dùng.

## 15. SSR, hydration và ranh giới người dùng

Server-side rendering làm rõ một nguyên tắc: **global trong mã nguồn không nhất thiết global theo từng người dùng**.

### 15.1. Nguy hiểm của biến module-level hoặc singleton process

```ts
// KHÔNG nên dùng để giữ dữ liệu riêng tư trong SSR server process.
const sharedUserCache = new Map<string, unknown>();
```

Nếu biến module-level được chia sẻ bởi nhiều SSR request, dữ liệu của người dùng A có thể tồn tại trong bộ nhớ và bị truy cập khi render người dùng B. Trong môi trường server, phạm vi DI/cache phải cô lập theo request hoặc theo identity có kiểm soát; không giả định singleton Node process an toàn cho dữ liệu session.

### 15.2. Hydration không có nghĩa mọi cache tự được tái sử dụng

SSR có thể đã tải dữ liệu để render HTML, nhưng nếu client khởi động một repository khác mà không có cơ chế transfer/hydration cache phù hợp, nó vẫn có thể gửi HTTP lại. Cần chọn các cơ chế Angular hỗ trợ (ví dụ transfer cache theo điều kiện và hợp đồng của `HttpClient`) nếu tối ưu lần tải đầu là mục tiêu.

**Không** tự nhúng token/secret hoặc dữ liệu không phù hợp vào HTML chỉ để tránh request thứ hai. Cân nhắc quyền riêng tư và cache-control khi dữ liệu theo người dùng.

### 15.3. Đổi identity trong cùng tab

Bài test quan trọng:

```text
A đăng nhập → GET khóa học riêng tư A → cache có A
A đăng xuất → clear session + clear private query cache
B đăng nhập → GET cùng path/key nghiệp vụ → phải nhận dữ liệu B
```

Không dùng `key='my-courses'` đơn thuần rồi tái sử dụng response của A cho B. Nếu HTTP A còn chờ khi logout, cần hủy/gắn request identity để phản hồi A không ghi lại vào cache B.

## 16. Chiến lược kiểm thử: kiểm tra ranh giới, không chỉ nội dung cuối

Các nhóm state cần các loại test khác nhau:

| State | Test quan trọng |
| --- | --- |
| Local | Hai instance component không chia sẻ UI state vô tình |
| Feature | Component trong cùng scope dùng chung filter; scope mới được reset theo policy |
| Global | Hai feature đọc cùng session metadata; logout làm clear |
| Server cache | Hai consumer cùng key chỉ tạo một request; key khác request khác; invalidate refetch |
| Derived | `computed`/selector trả kết quả mới ngay khi nguồn đổi |
| Async flow | Hủy request cũ, catchError đúng scope, không trộn stale response |
| Security/lifecycle | User A logout rồi B login không thấy dữ liệu riêng của A |

### 16.1. Kiểm thử local Signals độc lập

```ts
import { signal } from '@angular/core';

it('hai state instance không chia sẻ vô tình', () => {
  const first = signal(false);
  const second = signal(false);

  first.set(true);

  expect(first()).toBeTrue();
  expect(second()).toBeFalse();
});
```

Đây là test minh họa bản chất **instance ownership**. Khi triển khai thật, tạo hai component fixture để bảo đảm hai `CourseSearchPanelComponent` không vô tình inject chung một local state đã được đặt ở root.

### 16.2. Kiểm thử feature facade và computed

```ts
import { TestBed } from '@angular/core/testing';

describe('CourseExplorerState', () => {
  let explorer: CourseExplorerState;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [CourseExplorerState]
    });

    explorer = TestBed.inject(CourseExplorerState);
  });

  it('lọc là một nguồn, các giá trị khác được dẫn xuất', () => {
    expect(explorer.activeFilterCount()).toBe(0);

    explorer.applyFilters({
      term: 'signals',
      category: 'angular',
      sort: 'title'
    });

    expect(explorer.activeFilterCount()).toBe(3);
    expect(explorer.queryKey()).toBe(
      JSON.stringify(['signals', 'angular', 'title'])
    );

    explorer.reset();

    expect(explorer.activeFilterCount()).toBe(0);
  });
});
```

Không cần flush effect: `computed` tính đồng bộ khi được đọc. Bài test không chứng minh router scope; muốn test vòng đời route, cần test routing/injector riêng.

### 16.3. Kiểm thử cache: hai consumer, một HTTP

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';

describe('CourseCacheRepository', () => {
  let repository: CourseCacheRepository;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        CourseCacheRepository,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    repository = TestBed.inject(CourseCacheRepository);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify({ ignoreCancelled: true });
  });

  it('cùng key chỉ có một request trong lúc chờ', () => {
    const consumerA = repository.watch('C101');
    const consumerB = repository.watch('C101');

    // Cùng entry, cùng Signal public.
    expect(consumerA).toBe(consumerB);

    const request = httpMock.expectOne('/api/courses/C101');
    expect(request.request.method).toBe('GET');
    httpMock.expectNone('/api/courses/C101');

    request.flush({
      id: 'C101',
      title: 'Angular Signals',
      priceVnd: 250_000
    });

    expect(consumerA().kind).toBe('ready');
    expect(consumerB().data?.title).toBe('Angular Signals');
  });
});
```

Bài test cho thấy **không tạo HTTP trùng khi hai component cùng hỏi ID** trong phạm vi một repository. Nó không khẳng định cache có mọi chính sách freshness/identity mà production cần.

### 16.4. Kiểm thử invalidate và refresh cùng Signal

```ts
it('invalidate refetch và giữ cùng Signal của consumer', () => {
  const state = repository.watch('C101');

  httpMock.expectOne('/api/courses/C101').flush({
    id: 'C101',
    title: 'Bản đầu',
    priceVnd: 250_000
  });

  expect(state().data?.title).toBe('Bản đầu');

  repository.invalidate('C101');

  expect(state().kind).toBe('loading');

  // Trong lúc refetch, có thể giữ data cũ (stale).
  expect(state().data?.title).toBe('Bản đầu');

  httpMock.expectOne('/api/courses/C101').flush({
    id: 'C101',
    title: 'Bản sau',
    priceVnd: 260_000
  });

  expect(state().kind).toBe('ready');
  expect(state().data?.title).toBe('Bản sau');
});
```

Trong file test thực, đặt `it` này **trong cùng `describe`** ở mục 16.3 để dùng các biến `repository` và `httpMock` đã setup.

### 16.5. Kiểm thử logout: hủy và xóa dữ liệu cache

```ts
it('clearAll hủy request và làm rỗng Signal cũ', () => {
  const privateState = repository.watch('C999');

  const pending = httpMock.expectOne('/api/courses/C999');

  repository.clearAll();

  expect(pending.cancelled).toBeTrue();
  expect(privateState()).toEqual({
    kind: 'idle',
    data: null
  });

  // Sau khi scope/identity mới bắt đầu, lookup tạo entry mới.
  const stateForNewScope = repository.watch('C999');

  expect(stateForNewScope).not.toBe(privateState);

  httpMock.expectOne('/api/courses/C999').flush({
    id: 'C999',
    title: 'Dữ liệu thuộc scope mới',
    priceVnd: 300_000
  });

  expect(stateForNewScope().kind).toBe('ready');
});
```

**Giới hạn của test:** mẫu repository là keyed cache công khai theo ID, nên `clearAll` mô phỏng reset scope. Trong ứng dụng thật có dữ liệu riêng tư, test phải xác minh **identity thực tế trong URL/header/authorization và cache key**, không chỉ gọi `clearAll` trước khi truy cập lại cùng path.

### 16.6. Kiểm thử race với filter và HTTP

Ở `CoursesByFilterComponent` mục 11:

1. Feature filter ban đầu là A; chờ HTTP A.
2. Gọi `applyFilters(B)`.
3. Đối chiếu `view()` không còn cho phép response A hiển thị như B **ngay sau command**.
4. Chạy lượt ổn định Signal phù hợp với Angular version, xác nhận HTTP A bị unsubscribe/cancel.
5. Flush HTTP B; `view()` trả các bản ghi của B.
6. Không flush một `TestRequest` đã cancelled để cố mô phỏng “A về muộn”; nếu muốn kiểm tra callback không tuân thủ abort, dùng deferred Promise/Subject test riêng.

### 16.7. Kiểm thử Scope DI

Một test tích hợp cần chứng minh:

- Hai component con trong cùng `providers: [CourseExplorerState]` dùng **cùng instance**.
- Một shell khác có `providers` riêng nhận **instance khác**.
- Service root `SessionState` được chia sẻ trong một app injector.
- Hủy shell không làm mất session root, nhưng không còn giữ feature state nếu scope thực sự kết thúc.

Không kiểm tra chuyện này bằng việc chỉ so tên class. Có thể inject và so identity trong TestBed có fixture cha/con để khẳng định instance thực.

## 17. Khi nào phải thay đổi kiến trúc?

Tín hiệu cho thấy state đang đặt sai chỗ:

| Triệu chứng | Khả năng | Hướng xem xét |
| --- | --- | --- |
| Mở modal ở màn hình A làm modal ở B mở | UI state bị đặt quá rộng | Đưa `isOpen` về local |
| Reload một route làm mất wizard cần khôi phục | Vòng đời quá ngắn so với UX | Feature persistence/URL/draft storage phù hợp |
| Hai feature cùng ghi vào một bộ lọc không liên quan | Root state trộn nhiều owner | Chia feature scope |
| Mỗi card gửi một HTTP cùng ID | Không có shared query ownership | Keyed cache/repository/facade |
| Quay lại list thấy dữ liệu cũ vô hạn | Không có stale/invalidation policy | TTL, refetch, cache invalidation |
| Đổi user thấy tên/danh sách của user trước | Rò identity trong state/cache | Clear private data và tách key theo scope |
| `computed` đọc HTTP bằng subscribe | Side effect trong derived computation | Chuyển HTTP sang RxJS/resource; computed chỉ đọc |
| Redux/NgRx slice chứa hàng nghìn object trùng | Bản sao server state | Normalize hoặc query cache đúng owner |
| Một request A trả muộn ghi đè B | Race/thiếu identity | `switchMap` hoặc requestId, guard theo key |
| HTTP cache không bao giờ được giải phóng | Thiếu eviction | LRU/TTL/refCount/invalidation policy |
| Test phải chờ render để tổng tiền đổi | Derived state bị copy bằng effect | Dùng `computed`/selector |

**Đừng refactor sang global state chỉ để component khác đọc được một giá trị.** Thường bắt đầu bằng đặt owner ở component cha/route, rồi chỉ nâng scope khi có nhu cầu thực tế.

## 18. Bài tập thực hành

Một ứng dụng Angular quản lý đăng ký khóa học có ba vùng: **Danh sách**, **Chi tiết**, **Giỏ hàng**. Người dùng cũng có thể đăng nhập/đăng xuất và đổi theme.

Các dữ kiện sau thuộc một tình huống học tập độc lập:

| Ký hiệu | Dữ liệu ban đầu |
| --- | --- |
| `sidebarOpen` | `false` ở màn Danh sách |
| `draftTerm` | `'angular'`, đang nhập nhưng chưa áp dụng |
| `appliedTerm` | `''`; bộ lọc đã dùng cho query hiện tại |
| `category` | `'all'` |
| `currentUser` | `{ userId: 'U1', displayName: 'An' }` |
| `theme` | `'light'` |
| `course C101` | Server trả `{id:'C101',title:'Angular Signals',priceVnd:250000}` |
| `course C202` | Server trả `{id:'C202',title:'RxJS',priceVnd:180000}` |
| TTL cache chi tiết | 60 giây, **chỉ** refresh khi được truy cập lại hoặc invalidate |
| Bối cảnh | Hai component cùng muốn xem C101; một request đang chờ |

### 18.1. Phân loại state

Với mỗi dữ liệu, chỉ ra **nguồn sự thật**, **owner**, **scope DI** và **chính sách reset**:

1. `sidebarOpen`.
2. `draftTerm` đang nhập.
3. `appliedTerm` và `category` dùng cho danh sách.
4. `currentUser` và `theme`.
5. Response HTTP của C101/C202.
6. `selectedCourseId` dùng cho detail và list.
7. `visibleCourseCount` tính từ kết quả.
8. Thời gian `loadedAt`, `loading/error` cho một cache entry.
9. Biểu mẫu edit title của C101 chưa được lưu.

### 18.2. Thiết kế Angular

1. Viết component có `signal` local cho sidebar và input draft; chỉ cập nhật feature filter khi bấm **Áp dụng**.
2. Viết `CourseExplorerState` với `private _filters`, `asReadonly()`, `computed queryKey` và `applyFilters`.
3. Cung cấp feature state ở component cha hoặc route; chứng minh sibling consumer dùng cùng instance.
4. Viết `SessionState` root giữ metadata phiên có kiểm soát.
5. Xây/cache thông tin C101 theo ID, bảo đảm hai component cùng ID **không tạo hai GET** khi HTTP đầu còn chờ.
6. Sau khi PATCH C101 thành công, thực hiện `invalidate('C101')`; các consumer đang dùng cùng Signal nhận trạng thái loading rồi ready mới.
7. Khi U1 logout, clear cache có dữ liệu riêng tư và không để request cũ ghi lại dưới phiên mới.
8. Dùng `computed` cho số lượng, không lưu một Signal ghi riêng chỉ để nhân bản kết quả.

### 18.3. Kiểm thử có điều khiển

**Ca A — Local và feature**

- Mở sidebar ở instance 1: instance 2 vẫn đóng.
- Đổi `draftTerm` chưa commit: `appliedTerm` chưa thay.
- Bấm Áp dụng: `appliedTerm='angular'`; list và sidebar đọc cùng filter trong feature.

**Ca B — Shared HTTP cache**

- Hai component cùng gọi cache `watch('C101')` trong cùng owner.
- Chỉ có **một `GET /api/courses/C101`** đang chờ.
- Flush response C101 giá 250.000 VND; cả hai đọc cùng giá trị.
- Invalidate C101; một GET mới trả giá 260.000 VND; cả hai cùng nhận giá mới.

**Ca C — Identity và logout**

- U1 tải dữ liệu riêng tư, HTTP khác còn chờ.
- Đăng xuất U1: cache riêng tư được reset, request đang chờ bị hủy.
- Đăng nhập U2: không hiển thị bản ghi riêng tư của U1.
- Không suy luận quyền truy cập từ cache key client; backend vẫn cần kiểm tra quyền.

### 18.4. Tự đối chiếu

| Giá trị | Nhóm đề xuất | Lý do |
| --- | --- | --- |
| `sidebarOpen`, `draftTerm` | Local | Tương tác trong một view |
| `appliedTerm/category` | Feature hoặc Router (theo UX) | Nhiều component cùng một tính năng cần |
| `currentUser/theme` | Global | Nhiều feature độc lập cần |
| `course C101/C202` | Server cache | Server authoritative, cần freshness/invalidation |
| `selectedCourseId` | Feature/route | Chia sẻ phạm vi điều hướng, không tự là global |
| `visibleCourseCount` | Computed/selector | Dẫn xuất, không phải nguồn ghi |
| `loadedAt/loading/error` | Metadata server cache | Gắn từng query entry |
| `edit draft` chưa lưu | Local/feature draft | Chưa phải response server canonical |

**Kết quả kiểm tra Ca B:** trong cùng cache instance, hai consumer cùng key chỉ có **một GET ban đầu**; sau invalidation mới có **một GET revalidate**. Giá C101 thay từ **250.000** sang **260.000 VND**. Đây là hai trạng thái kế tiếp của **cùng bản ghi**, không cộng hai số tiền với nhau.

**Kết quả kiểm tra Ca C:** reset phải xảy ra ở **cả session state và private cache**, không chỉ ở một biến `currentUser`. Request cũ bị hủy ở client nhưng server vẫn chịu trách nhiệm phân quyền. Những ca A, B, C là các kiểm thử độc lập, không cộng dồn số request hoặc trạng thái giữa các ca.

## 19. Checklist thiết kế state trước khi đưa vào sản phẩm

- [ ] Mỗi dữ liệu có **một nguồn sự thật** và owner được ghi rõ.
- [ ] Local UI state không bị nâng lên root chỉ vì tiện inject.
- [ ] Feature state có DI scope, chính sách giữ/reset rõ ràng.
- [ ] Global state chỉ chứa những gì nhiều feature thật sự cần.
- [ ] Server response được xử lý như **dữ liệu có thể stale**, không là client authority vĩnh viễn.
- [ ] Query key chứa mọi tham số ảnh hưởng response và identity.
- [ ] Có chính sách dedup, retry, TTL/stale và invalidation phù hợp.
- [ ] Mutation server có đường reconcile cache và xử lý conflict.
- [ ] Derived values dùng `computed`/selector, không nhân bản writable state.
- [ ] `toSignal`/`toObservable` tạo ở scope ổn định, không tạo lặp trong template.
- [ ] HTTP lỗi thời bị hủy/bỏ kết quả theo key và request identity.
- [ ] Logout/đổi tenant reset dữ liệu private và ngắt yêu cầu còn chờ.
- [ ] SSR không giữ dữ liệu riêng tư trong process-wide static cache.
- [ ] Có test về **scope, concurrency, freshness và isolation**, không chỉ test kết quả UI thành công.

## Ghi nhớ

- **Local state** dành cho tương tác tạm của một view; ưu tiên `signal` hoặc Reactive Forms ngay trong component.
- **Feature state** phối hợp nhiều thành phần cùng một chức năng, thường dùng service/facade theo route hoặc component cha và công khai giao diện đọc.
- **Global state** là thông tin cần nhất quán xuyên nhiều feature, như session metadata và theme; root scope không có nghĩa mọi state đều nên đưa lên đó.
- **Server cache** mô tả bản sao dữ liệu có nguồn chuẩn ở server, với query key, freshness, dedup, invalidation, error/loading và identity. Cache có thể thuộc bất kỳ scope client nào.
- **Phạm vi chia sẻ** và **nguồn có thẩm quyền** là hai câu hỏi khác nhau. Một server response được nhiều component đọc vẫn là server data.
- **Signals để biểu diễn và dẫn xuất; RxJS để điều phối HTTP; NgRx khi cần action/reducer/selector/effect có cấu trúc.** Công cụ không thay quyết định về owner.
- **Không tạo hai nguồn ghi cho cùng thông tin.** Dùng `computed` cho dữ liệu có thể tính, command API cho mutation và cache invalidation cho server response.
- **Kiểm thử cả vòng đời:** hai component cùng scope, hai scope độc lập, một GET cho cùng key, invalidate/refetch, request bị hủy khi đổi identity và cache cũ không lọt qua phiên đăng nhập khác.
