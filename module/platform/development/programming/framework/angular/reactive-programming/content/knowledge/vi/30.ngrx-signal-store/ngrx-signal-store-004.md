# Công khai dữ liệu đọc đồng thời giới hạn quyền cập nhật

## 1. Bài toán: đọc trạng thái chung nhưng không ai được tùy ý sửa

Một ứng dụng Angular có màn hình chọn dự án. Danh sách dự án được tải từ API, một bộ lọc từ khóa đang áp dụng, dự án được chọn và trạng thái `idle/loading/ready/failed`. Nhiều consumer cần đọc cùng dữ liệu: danh sách dự án, dòng thông tin về dự án đang chọn và bộ đếm kết quả.

Nếu mọi consumer đều có quyền trực tiếp sửa mảng dự án, ghi `selectedId` hoặc tự đánh dấu `status='ready'`, ứng dụng khó bảo toàn các bất biến:

- Mục đang chọn phải tồn tại trong danh sách **hiện hành và đang hiển thị**.
- Kết quả tải lỗi không được giả là thành công.
- Danh sách do API cung cấp không bị component thay bằng dữ liệu tùy ý.
- Thay bộ lọc phải làm mất lựa chọn không còn hợp lệ.
- Một request cũ không được ghi đè response mới hơn.

**NgRx SignalStore** giúp biểu đạt mô hình **đọc rộng, ghi có kiểm soát**. Store công khai các Signal cho consumer quan sát, nhưng tập hợp các phương thức ghi được thiết kế riêng và triển khai bằng `patchState` *bên trong Store*. Consumer không nhận một WritableSignal hay hàm sửa bất kỳ state nào.

Bài nằm trong chương **NgRx SignalStore** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung tổ chức trạng thái và luồng sự kiện Angular với Signals, RxJS và NgRx; kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm bài này là **quyền đọc và quyền cập nhật**, không phải sao chép công thức xây một Store rồi để mọi lớp tự viết vào nó.

### Mục tiêu học tập

1. Phân biệt state Signal có thể **đọc**, method có quyền **ghi** và dữ liệu dẫn xuất `computed` chỉ đọc.
2. Thiết kế `signalStore` với `withState`, `withComputed`, `withMethods` và `patchState` để đảm bảo những bất biến nghiệp vụ.
3. Hiểu ý nghĩa của cơ chế **protected state** và giới hạn của TypeScript `readonly`; không nhầm API-level encapsulation với xác thực/phân quyền.
4. Giới hạn khả năng của consumer bằng interface và Angular `InjectionToken` cho read port/command port khi ứng dụng cần.
5. Chọn phạm vi DI: Store theo component, route hay root; tránh vô tình chia sẻ state giữa màn hình/ngữ cảnh khác.
6. Quản lý kết quả HTTP trong Store bằng `rxMethod` và `switchMap`, xử lý lỗi, cancellation và kết quả đến muộn.
7. Kiểm thử quyền ghi bằng hành vi: input sai bị bỏ qua, mảng state bất biến, response đúng mới được áp dụng, component không tự patch.
8. Nhận diện những bẫy như trả ra `WritableSignal`, dùng `protectedState:false` không có chủ đích hoặc expose phương thức `setState` quá rộng.

## 2. Bản đồ các quyền trong SignalStore

| Thành phần | Người dùng làm được | Người dùng không nên làm | API liên quan |
| --- | --- | --- | --- |
| **State signals** | Đọc `store.projects()`, `store.query()`, `store.loadStatus()`. | `store.projects.set(...)` hoặc sửa object/mảng trả về. | `withState` |
| **Computed signals** | Đọc `store.visibleProjects()`, `store.selectedProject()`. | Ghi trực tiếp computed, lưu bản sao mutable ở component. | `withComputed`, Angular `computed` |
| **Command methods** | Gọi `store.setQuery(...)`, `store.selectProject(...)`, `store.resetView()`. | Truyền payload không hợp lệ rồi giả định Store luôn chấp nhận. | `withMethods` |
| **Private implementation** | Được gọi trong closures của Store. | Consumer không tự thao tác `patchState` hoặc giữ tham chiếu tới updater nội bộ. | `patchState` |
| **Remote workflow** | Gọi `store.reload()` theo intent hợp lệ. | Tự gửi HTTP rồi gán `projects` và `loadStatus` không theo quy tắc. | `rxMethod`, RxJS `switchMap` |
| **Read-only port** | Nhận subset Signals cần đọc qua DI. | Gọi những command không có trong interface. | `InjectionToken<Reader>` |

**Read-only không có nghĩa dữ liệu bí mật được bảo vệ.** Mọi dữ liệu client đã tải về có thể được kiểm tra bằng DevTools hoặc trình duyệt. SignalStore hạn chế cách cập nhật trạng thái trong code ứng dụng; **server vẫn phải xác thực và kiểm tra quyền** cho từng GET/mutation. Cũng không nên đưa access token hay credential vào state chỉ vì component tiện đọc.

### Sơ đồ quan hệ

```mermaid
flowchart LR
    API["GET /api/projects"] --> R["rxMethod reload"]
    UI["UI intent: tìm/chọn/reset"] --> M["withMethods commands"]
    R --> P["patchState trong Store"]
    M --> P
    P --> S["withState: signals chỉ đọc"]
    S --> C["withComputed: dẫn xuất"]
    S --> A["Read Port"]
    C --> A
    A --> V["Component, badge, panel"]
```

Điểm quan trọng của sơ đồ: **chỉ hai nhánh có quyền ghi state** là logic cập nhật có chủ đích bên trong Store (command method hoặc kết quả async mà Store sở hữu). Selector, computed và component đọc dữ liệu; chúng không tự biến state đã đọc thành một lệnh ghi mới.

## 3. SignalStore khác gì WritableSignal đặt trong service?

Một service Angular có thể tự triển khai:

```ts
import { Injectable, signal } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class WeakProjectService {
  // Anti-pattern: consumer nào inject service cũng thấy WritableSignal.
  readonly projects = signal<string[]>([]);
}

// Bất kỳ consumer nào có service:
// service.projects.set(['Dự án tùy ý']);
// service.projects().push('Sửa mảng tại chỗ');
```

Chỉ gắn `readonly` cho **thuộc tính** `projects` nghĩa là consumer không thể gán lại field đó, **không** ngăn gọi `projects.set(...)` vì giá trị của field vẫn là một `WritableSignal`.

Nếu dùng service thuần Angular, có thể che WritableSignal:

```ts
import { Injectable, signal } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class SaferProjectService {
  private readonly _projects = signal<readonly string[]>([]);

  // Consumer chỉ thấy Signal<T>, không thấy các hàm set/update.
  readonly projects = this._projects.asReadonly();

  replaceFromTrustedSource(names: readonly string[]): void {
    this._projects.set([...names]);
  }
}
```

`NgRx SignalStore` đưa cách tổ chức tương tự vào mô hình composable gồm state, computed, methods, hooks và extensions. Sự khác biệt không nằm ở “SignalStore tự an toàn tuyệt đối”, mà ở **quy ước rõ**: state và computed để đọc, methods để thi hành ý định và một nơi duy nhất quyết định cập nhật.

## 4. Data model: trạng thái nguồn và bất biến trước khi viết code

Ví dụ xuyên suốt dùng dự án có ID ổn định và trạng thái:

| ID | Tên | Trạng thái |
| --- | --- | --- |
| P01 | Cổng khách hàng | active |
| P02 | Dữ liệu báo cáo | active |
| P03 | Nền tảng đời cũ | archived |

Ta định nghĩa hợp đồng dữ liệu:

```ts
// project.model.ts
export type ProjectStatus = 'active' | 'archived';

export interface Project {
  readonly id: string;
  readonly name: string;
  readonly status: ProjectStatus;
}

export type LoadStatus = 'idle' | 'loading' | 'ready' | 'failed';

export interface ProjectPickerState {
  readonly projects: readonly Project[];
  readonly query: string;
  readonly activeOnly: boolean;
  readonly selectedId: string | null;
  readonly loadStatus: LoadStatus;
  readonly error: string | null;
}

export const INITIAL_PICKER_STATE: ProjectPickerState = {
  projects: [],
  query: '',
  activeOnly: false,
  selectedId: null,
  loadStatus: 'idle',
  error: null,
};

export const SAMPLE_PROJECTS: readonly Project[] = [
  { id: 'P01', name: 'Cổng khách hàng', status: 'active' },
  { id: 'P02', name: 'Dữ liệu báo cáo', status: 'active' },
  { id: 'P03', name: 'Nền tảng đời cũ', status: 'archived' },
];
```

### Các bất biến trong bài

1. `selectedId` là `null` hoặc ID của **một project đang hiển thị** trong state `ready`.
2. `projects` chỉ được thay bằng response đã xác nhận từ API; một method UI như `setQuery` không thể sửa danh sách gốc.
3. `query` được `trim()` và giới hạn 80 ký tự; query giống nhau về nghĩa không tạo bản ghi state mới không cần thiết.
4. `activeOnly` chỉ điều chỉnh tập dẫn xuất; không xóa dự án archived khỏi state gốc.
5. `loadStatus==='ready'` chỉ xuất hiện sau response thành công; `projects=[]` trong `ready` là kết quả rỗng thật.
6. Khi reload, lựa chọn được xóa; mảng cũ có thể còn trong state, nhưng UI **không render như kết quả mới** trong `loading` hoặc `failed`.
7. Mọi update giữ nguyên tắc bất biến: không mutate mảng hay object đã phát ra cho consumer.

Nếu sản phẩm muốn giữ selection khi danh sách đổi, phải bổ sung quy tắc bảo toàn ID và kiểm tra lại membership. Ở đây **chọn chính sách đơn giản, có kiểm thử:** reload bắt đầu thì bỏ selection; không tự giữ một ID có thể không còn tồn tại.

## 5. Tách hàm thuần khỏi quyền ghi state

Chuẩn hóa input và xác nhận lựa chọn là logic có thể test **không cần TestBed**.

```ts
// project.rules.ts
import type { Project } from './project.model';

export function normalizeQuery(input: string): string {
  return input.trim().slice(0, 80);
}

export function filterProjects(
  projects: readonly Project[],
  query: string,
  activeOnly: boolean,
): readonly Project[] {
  const text = normalizeQuery(query).toLocaleLowerCase('vi');
  return projects.filter(project =>
    (!activeOnly || project.status === 'active') &&
    project.name.toLocaleLowerCase('vi').includes(text),
  );
}

export function canSelectProject(
  projects: readonly Project[],
  query: string,
  activeOnly: boolean,
  selectedId: string,
): boolean {
  return filterProjects(projects, query, activeOnly)
    .some(project => project.id === selectedId);
}
```

**Phân biệt hàm thuần và method cập nhật:** `filterProjects` không biết Store, không gọi `patchState` và không dispatch action. Method `selectProject` trong Store **sẽ** gọi hàm thuần này, kiểm tra trạng thái ready, sau đó mới quyết định có ghi `selectedId` không.

### Kết quả dẫn xuất không phải state nguồn

Không cần lưu thêm `visibleProjects` vào `ProjectPickerState`. Nếu giữ cả `projects` và `visibleProjects` như hai field writable, mọi lần reload/query/filter phải nhớ đồng bộ hai mảng, tạo nguy cơ dữ liệu không nhất quán. `withComputed` sẽ tính danh sách hiển thị từ nguồn chính.

## 6. Ba building blocks chính: `withState`, `withComputed` và `withMethods`

### `withState`: công khai giá trị đọc theo field

Trong SignalStore, `withState(INITIAL_PICKER_STATE)` tạo các Signal cho `projects`, `query`, `activeOnly`, `selectedId`, `loadStatus` và `error`. Consumer đọc bằng cách gọi Signal:

```ts
// Trong consumer đã inject ProjectPickerStore:
const status = picker.loadStatus();
const currentQuery = picker.query();
const projects = picker.projects();
```

Không gọi `picker.loadStatus.set('ready')`: các field signal được cung cấp qua API thông thường là **đọc**, không phải WritableSignal của Angular.

### `withComputed`: tạo dữ liệu chỉ đọc theo dependency

`visibleProjects` phụ thuộc `projects`, `query` và `activeOnly`. `selectedProject` phụ thuộc danh sách hiển thị và `selectedId`. Khi bất kỳ dependency nào đổi, Angular Signals đánh dấu giá trị dẫn xuất cần đánh giá lại; không cần tự subscribe và “đẩy” danh sách vào một state mới.

### `withMethods`: đặt tên quyền ghi theo nghiệp vụ

Thay vì một method `setState(patch: Partial<ProjectPickerState>)`, ta sẽ công khai những command hẹp:

- `setQuery(query: string)`: chuẩn hóa input, xóa selection khi query đổi.
- `setActiveOnly(enabled: boolean)`: bật/tắt lọc, xóa selection khi bộ lọc đổi.
- `selectProject(id: string)`: chỉ nhận ID hợp lệ trong view ready.
- `clearSelection()`: xóa lựa chọn, không ảnh hưởng danh sách.
- `resetView()`: khôi phục query/filter/selection; **không gọi HTTP**.
- `reload()`: bắt đầu GET mới nhất thắng; chỉ Store được nhận response để cập nhật projects/status.

Consumer **không** có `setProjects(...)` hay `patchAnyField(...)`. Nếu dữ liệu server thay đổi, đường cập nhật đi qua `reload()` và adapter HTTP có trách nhiệm rõ.

## 7. Khác biệt giữa quyền truy cập kiểu dữ liệu và quyền truy cập thật

| Lớp kiểm soát | Có thể bảo vệ | Không bảo đảm |
| --- | --- | --- |
| `Signal<T>` thay vì `WritableSignal<T>` | Consumer typed bình thường không có `set/update` trên Signal. | Không ngăn sửa object lồng bên trong nếu runtime vẫn mutable. |
| `readonly Project[]` / `readonly id` | TypeScript từ chối `push`/gán field khi kiểm tra kiểu. | JavaScript runtime không tự đóng băng object; `as any` có thể phá hợp đồng. |
| State protection của SignalStore | Hạn chế thay đổi state từ ngoài Store theo API chính thức. | Không phải sandbox hay permission của người dùng cuối. |
| `withMethods` có validation | Những command hợp lệ giữ bất biến nghiệp vụ. | Không xác thực quyền server chỉ từ ID đã chọn. |
| Read-only DI token | Giới hạn API mà consumer thấy theo kiểu/interface. | Không phải ranh giới bảo mật trước code độc hại chạy cùng ứng dụng. |
| Backend authorization | Chặn truy cập tài nguyên không có quyền. | Không tự dọn state cũ đang nằm trong browser. |

**Không tắt state protection chỉ để tiện viết trong component.** Các phiên bản NgRx SignalStore hiện đại bảo vệ state theo mặc định; một số phiên bản có cấu hình `protectedState`. Khi cần dùng cấu hình này, kiểm tra tài liệu đúng phiên bản dự án. Hợp đồng của bài là **chỉ methods của Store được phép cập nhật**, bất kể cấu hình cụ thể.

## 8. Tại sao “đọc Signal” không cho phép thay đổi dữ liệu nguồn?

Hãy xét:

```ts
const list = picker.projects();   // Giá trị snapshot hiện tại.
const first = list[0];            // Object đọc được.
const visible = picker.visibleProjects(); // Giá trị dẫn xuất.
```

Không có cách được hỗ trợ để gọi `picker.visibleProjects.set(...)`, vì `computed` chỉ đọc. Nhưng nếu `first` là một object có thể sửa trong runtime, code không an toàn vẫn có thể thực hiện:

```ts
// ANTI-PATTERN: ép kiểu để phá hợp đồng readonly.
(first as { name: string }).name = 'Tên đã bị sửa ngầm';
```

Đó là lý do ta cần **hai hàng rào**: API công khai chỉ đọc **và** dữ liệu state được cập nhật bất biến, sao chép ở boundary thích hợp. `readonly` bảo vệ lúc compile, không tự động deep-freeze runtime. Nếu môi trường cần chống mutation nghiêm ngặt, cân nhắc immutable runtime checks hoặc `Object.freeze` trên object phù hợp trong development/testing; đừng coi một cast `as const` là chức năng bảo mật.

Ngoài ra, không trả một `Map`, `Set` hay object class mutable cho consumer rồi mong `Signal<T>` ngăn được `map.set(...)`. Những cấu trúc ấy có thao tác mutation riêng. Có thể chuyển sang plain immutable records hoặc chỉ công khai dữ liệu copy, tùy kích thước và hợp đồng hiệu năng của ứng dụng.

## 9. HTTP adapter: dữ liệu server đi qua một ranh giới xác định

API adapter chỉ có nhiệm vụ tạo request và định kiểu response. Nó **không** nhận một WritableSignal hoặc reference `patchState` để sửa Store từ bên ngoài.

```ts
// project.api.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type { Project } from './project.model';

@Injectable({ providedIn: 'root' })
export class ProjectApi {
  private readonly http = inject(HttpClient);

  listAll(): Observable<readonly Project[]> {
    return this.http.get<readonly Project[]>('/api/projects');
  }
}
```

`HttpClient.get<T>` khai báo kiểu kỳ vọng ở client, **không xác thực runtime JSON**. Với API bên ngoài vùng tin cậy, cần kiểm tra schema, ID duy nhất và allow-list trạng thái trước khi đưa kết quả vào Store. Chỉ sử dụng `map(project => ({ ...project }))` như ví dụ sau có tác dụng **sao chép**, chứ không tự bảo đảm dữ liệu đã đúng schema.

**Backend authorization:** người dùng không được phép đọc dự án P03 vẫn có thể tự sửa request hoặc truy cập endpoint. Ngăn component cập nhật SignalStore không thay thế việc server xác thực quyền truy cập, phân quyền theo tenant và lọc dữ liệu trước khi trả về.

## 10. Một SignalStore hoàn chỉnh: chỉ công khai những command cần thiết

Đây là implementation chủ đạo của bài. Mọi phép ghi `projects`, `loadStatus` và `error` được thực hiện ở bên trong Store. UI chỉ có thể yêu cầu các thao tác đã đặt tên.

```ts
// project-picker.store.ts
import { computed, inject } from '@angular/core';
import {
  patchState,
  signalStore,
  withComputed,
  withMethods,
  withState,
} from '@ngrx/signals';
import { rxMethod } from '@ngrx/signals/rxjs-interop';
import {
  EMPTY,
  catchError,
  pipe,
  switchMap,
  tap,
} from 'rxjs';

import {
  INITIAL_PICKER_STATE,
} from './project.model';
import type {
  Project,
  ProjectPickerState,
} from './project.model';
import {
  canSelectProject,
  filterProjects,
  normalizeQuery,
} from './project.rules';
import { ProjectApi } from './project.api';

export const ProjectPickerStore = signalStore(
  // Không dùng providedIn:'root' ở đây:
  // ví dụ sẽ cung cấp một instance theo component.
  withState<ProjectPickerState>(INITIAL_PICKER_STATE),

  withComputed(({ projects, query, activeOnly, selectedId, loadStatus }) => {
    const visibleProjects = computed(() =>
      filterProjects(projects(), query(), activeOnly()),
    );

    return {
      visibleProjects,

      visibleCount: computed(() => visibleProjects().length),

      selectedProject: computed((): Project | null => {
        if (loadStatus() !== 'ready') return null;
        const id = selectedId();
        if (id === null) return null;
        return visibleProjects().find(project => project.id === id) ?? null;
      }),
    };
  }),

  withMethods((store, api = inject(ProjectApi)) => ({
    setQuery(input: string): void {
      const query = normalizeQuery(input);
      if (query === store.query()) return;

      patchState(store, {
        query,
        selectedId: null,
      });
    },

    setActiveOnly(enabled: boolean): void {
      if (enabled === store.activeOnly()) return;

      patchState(store, {
        activeOnly: enabled,
        selectedId: null,
      });
    },

    selectProject(id: string): void {
      if (store.loadStatus() !== 'ready') return;
      if (!canSelectProject(
        store.projects(),
        store.query(),
        store.activeOnly(),
        id,
      )) return;
      if (id === store.selectedId()) return;

      patchState(store, { selectedId: id });
    },

    clearSelection(): void {
      if (store.selectedId() === null) return;
      patchState(store, { selectedId: null });
    },

    resetView(): void {
      if (
        store.query() === '' &&
        store.activeOnly() === false &&
        store.selectedId() === null
      ) return;

      // Không xóa projects, không thay loadStatus, không gửi GET.
      patchState(store, {
        query: '',
        activeOnly: false,
        selectedId: null,
      });
    },

    // Đây là command bất đồng bộ được công khai.
    // rxMethod quản lý subscription theo vòng đời Store.
    reload: rxMethod<void>(
      pipe(
        tap(() => patchState(store, {
          loadStatus: 'loading',
          error: null,
          selectedId: null,
        })),

        switchMap(() =>
          api.listAll().pipe(
            tap(projects => {
              // Sao chép mảng và object để Store sở hữu snapshot riêng.
              const snapshot: readonly Project[] =
                projects.map(project => ({ ...project }));

              patchState(store, {
                projects: snapshot,
                loadStatus: 'ready',
                error: null,
              });
            }),
            catchError(() => {
              patchState(store, {
                loadStatus: 'failed',
                error: 'Không thể tải danh sách dự án.',
              });
              return EMPTY;
            }),
          ),
        ),
      ),
    ),
  })),
);
```

### Luồng ghi của Store

```mermaid
sequenceDiagram
    participant U as Component
    participant M as withMethods
    participant S as withState
    participant C as withComputed
    participant API as ProjectApi
    U->>M: reload()
    M->>S: patchState(loading)
    M->>API: GET /api/projects
    API-->>M: danh sách server
    M->>S: patchState(projects, ready)
    S->>C: dependencies changed
    C-->>U: visibleProjects(), selectedProject()
```

**Component không có phương thức `setProjects`.** Nó gọi `reload()`, còn Store mới quyết định lúc nào dữ liệu server được chấp nhận và state chuyển từ loading sang ready/failed. Các phép `patchState` nằm trong closure `withMethods` nên không trở thành một function public qua API `ProjectPickerStore`.

### Vì sao kiểm tra ở method chứ không kiểm tra trong template?

Template có thể disable nút khi `loadStatus !== 'ready'`, nhưng component khác có thể vẫn gọi `selectProject('P99')`. Validation trong method là **hợp đồng chung** cho mọi consumer. UI disable chỉ là trải nghiệm, không phải hàng rào đảm bảo logic.

### Vì sao `resetView` không xóa `projects`?

Đây là **soft reset**: đưa bộ lọc và lựa chọn về mặc định. Nếu nó xóa cả dữ liệu, người dùng có thể mất danh sách đã tải và phải gửi GET không cần thiết. Ngược lại, khi **đăng xuất/chuyển tài khoản**, cần một quy trình reset toàn bộ private data với cancellation/cache invalidation khác; xem phần 22.

## 11. Giải thích từng phép cập nhật `patchState`

`patchState(store, {query, selectedId:null})` tạo một transition dựa trên các field được khai báo, không cần tạo một object state đầy đủ mới theo kiểu thủ công.

| Method | State được phép ghi | State không được đụng tới |
| --- | --- | --- |
| `setQuery` | `query`, `selectedId` | `projects`, `loadStatus`, `error`, `activeOnly` |
| `setActiveOnly` | `activeOnly`, `selectedId` | `projects`, `loadStatus`, `error`, `query` |
| `selectProject` | `selectedId` sau khi validate | Tất cả field còn lại |
| `clearSelection` | `selectedId=null` | Tất cả field còn lại |
| `resetView` | `query=''`, `activeOnly=false`, `selectedId=null` | `projects`, `loadStatus`, `error` |
| `reload` bắt đầu | `loadStatus=loading`, `error=null`, `selectedId=null` | `query`, `activeOnly` và danh sách gốc cũ |
| `reload` thành công | `projects`, `loadStatus=ready`, `error=null` | `query`, `activeOnly`, selection đã clear |
| `reload` thất bại | `loadStatus=failed`, `error` an toàn | `query`, `activeOnly`, danh sách cache cũ |

**Ví dụ bất biến:** nếu `activeOnly=true` và P03 là dự án archived, `selectProject('P03')` phải **không ghi state**. Nếu người dùng đã chọn P01 rồi bật activeOnly, selection bị xóa; đây là quy tắc đơn giản giúp không có mục đang chọn nhưng ẩn khỏi view.

### Chặn no-op ngay trong method

`setQuery(' Angular ')` được chuẩn hóa; nếu `store.query()==='Angular'`, method trả về mà không gọi `patchState`. Không cần hiệu ứng “đồng bộ” để liên tục patch lại giá trị bằng chính nó.

### Dùng cập nhật dựa trên state hiện hành khi cần

Nếu chuyển từ command `setActiveOnly(enabled)` sang `toggleActiveOnly()`, có thể viết:

```ts
// Minh họa phần method bên trong withMethods, không phải file riêng:
toggleActiveOnly(): void {
  patchState(store, current => ({
    activeOnly: !current.activeOnly,
    selectedId: null,
  }));
}
```

`patchState` có thể nhận một updater function để tính patch dựa trên snapshot state hiện hành. Đó là cách diễn đạt tốt cho các thao tác phụ thuộc giá trị cũ. Nhưng **không expose chính updater function** cho component; component chỉ biết tên command `toggleActiveOnly()`.

## 12. Tại sao `withComputed` là nơi công khai dữ liệu đọc dẫn xuất?

Giả sử sau GET, Store có:

```text
projects = [P01(active), P02(active), P03(archived)]
query = ''
activeOnly = false
selectedId = null
loadStatus = ready
```

Consumer nhận `visibleProjects()` có cả ba project. Khi gọi `setQuery('dữ liệu')`, method chỉ patch `query`; `visibleProjects` tự dẫn xuất thành [P02] từ `projects` và `query`. Không phải patch cả `visibleProjects` lẫn `projects`.

Khi `setActiveOnly(true)`, computed lọc các project archived mà không xóa P03 trong state gốc. Khi `selectProject('P02')` được chấp nhận, `selectedProject()` trả object P02 đang nằm trong dữ liệu hiện hành.

### Computed là read model, không phải quyền ghi

Không làm:

```ts
// Anti-pattern về ý tưởng:
effect(() => {
  const visible = picker.visibleProjects();
  picker.setQuery(visible.length === 0 ? '' : picker.query());
});
```

Đoạn này biến **đọc dữ liệu dẫn xuất** thành một nguồn lệnh ghi ngược. Khi danh sách đổi, effect có thể tự reset query và làm thay đổi lại danh sách, gây vòng phản hồi khó theo dõi. Nếu sản phẩm thực sự muốn reset query khi không có kết quả, đó phải là **một quy tắc nghiệp vụ có owner và điều kiện rõ** trong method/handler, không phải tác dụng phụ của việc đọc `computed`.

### Dẫn xuất có thể dùng trong nhiều consumer

Một badge chỉ cần `visibleCount()`, panel chi tiết chỉ cần `selectedProject()`. Các Signal ấy phản ứng theo dependency phù hợp; consumer không cần tự subscribe `projects` rồi lưu thêm mảng/bộ đếm mutable của mình. Các phép dẫn xuất nhiều consumer cùng dùng nên đặt trong `withComputed`; những tính toán chỉ liên quan trình bày rất cục bộ có thể là `computed` tại component.

## 13. Vòng đời DI: Store của một màn hình hay toàn ứng dụng?

Ví dụ chính **không** khai báo `{providedIn:'root'}` cho `ProjectPickerStore`, vì muốn mỗi instance màn hình có danh sách và lựa chọn riêng:

```ts
// Trong @Component:
@Component({
  selector: 'app-project-picker',
  standalone: true,
  providers: [ProjectPickerStore], // Tạo Store cho instance component.
  template: `<p>{{ picker.visibleCount() }} dự án</p>`,
})
export class ProjectPickerComponent {
  readonly picker = inject(ProjectPickerStore);
}
```

Ở đây `Component` và `inject` cần import từ `@angular/core`, `ProjectPickerStore` cần import từ file store; đoạn này chỉ minh họa **provider scope**, component đầy đủ ở phần 15.

Với Store cấp component:

- Hai instance của component có **hai state độc lập**.
- Component con được tạo trong subtree injector tương ứng có thể inject cùng instance được cung cấp ở cha.
- Khi provider và các consumer của nó bị destroy, những subscription do `rxMethod` quản lý trong cùng injection context được dọn theo vòng đời đó.
- Khi mở lại component, state mới bắt đầu từ initial; nó không tự lấy lại data cũ trừ khi được thiết kế tải/hydrate.

Với Store dùng chung toàn ứng dụng, có thể dùng:

```ts
export const SharedProjectStore = signalStore(
  { providedIn: 'root' },
  withState<ProjectPickerState>(INITIAL_PICKER_STATE),
  // ...withComputed, withMethods...
);
```

Đây là **biến thể thay thế**, không phải code được đăng ký song song với store chính. Với scope root, feature cần xử lý **session/account switch**, dọn cache và hủy request thủ công khi người dùng đăng xuất mà app vẫn sống. Không coi việc một component bị destroy là đã xóa data trong root Store.

### Bảng quyết định phạm vi

| Phạm vi | Khi phù hợp | Rủi ro nếu chọn sai |
| --- | --- | --- |
| Component | Bộ lọc, selection và tải dữ liệu chỉ phục vụ một view. | Mỗi instance có request/cache riêng, không chia sẻ giữa các view. |
| Route | Các thành phần trong một route muốn chia sẻ dữ liệu trong vòng đời route. | Route destroy sẽ làm mất state nếu muốn cache dài hạn. |
| Root | Nhiều màn hình dùng chung một trạng thái có policy chung rõ. | Rò dữ liệu ngữ cảnh cũ, state sống quá lâu, cần reset/session isolation. |

Lựa chọn scope **là một phần của quyền sở hữu cập nhật**: nếu component A và B đáng ra độc lập nhưng cùng inject root Store, một lệnh `setQuery` từ A có thể làm thay bộ lọc của B. Trước khi thêm root provider vì tiện, hãy xác định ai **sở hữu bộ lọc và selection**.

## 14. Định nghĩa quyền truy cập: reader, commands, admin workflow

Trong ví dụ chính, Store công khai bốn command UI và một command HTTP. Có thể phân tách nhu cầu của consumer hơn nữa:

| Vai trò | Cần đọc | Command cần dùng |
| --- | --- | --- |
| Badge số kết quả | `visibleCount` | Không có |
| Danh sách dự án | `visibleProjects`, `selectedProject`, `loadStatus` | `selectProject` |
| Form bộ lọc | `query`, `activeOnly` | `setQuery`, `setActiveOnly`, `resetView` |
| Màn hình cha | Tất cả state cần trình bày | `reload` và điều phối view |
| Auth/session coordinator | Scope hiện hành, xác nhận phiên | Một API invalidate/reset toàn phiên riêng nếu Store sống qua logout |

**Một API hẹp không cần khiến mọi component có khả năng gọi mọi command.** Khi ứng dụng lớn, có thể dùng các injection token/interface làm **hợp đồng capability** cho consumer. Nhưng đây là hàng rào thiết kế và typing, không phải lớp bảo mật chống code chạy cùng quyền trong trình duyệt.

## 15. Component hoàn chỉnh: chỉ phát intent, không sở hữu state ghi

Component nhận Store qua Angular DI, dùng `ReactiveFormsModule` cho bản nháp tìm kiếm và gọi những command công khai. Nó **không** gọi `patchState` hay `ProjectApi`.

```ts
// project-picker.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  effect,
  inject,
} from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { ProjectPickerStore } from './project-picker.store';
import { normalizeQuery } from './project.rules';

@Component({
  selector: 'app-project-picker',
  standalone: true,
  imports: [ReactiveFormsModule],
  providers: [ProjectPickerStore],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h1>Chọn dự án</h1>

    <form (submit)="applyQuery($event)">
      <label for="project-query">Từ khóa</label>
      <input
        id="project-query"
        type="search"
        [formControl]="queryDraft"
      />
      <button id="search-button" type="submit">Lọc</button>
    </form>

    <label for="active-only">
      <input
        id="active-only"
        type="checkbox"
        [checked]="picker.activeOnly()"
        (change)="changeActiveOnly($event)"
      />
      Chỉ dự án đang hoạt động
    </label>

    <button
      id="reset-button"
      type="button"
      (click)="resetView()"
    >Đặt lại bộ lọc</button>

    <button
      id="reload-button"
      type="button"
      (click)="picker.reload()"
    >Tải lại từ máy chủ</button>

    @switch (picker.loadStatus()) {
      @case ('idle') {
        <p>Chưa tải danh sách.</p>
      }
      @case ('loading') {
        <p role="status">Đang tải danh sách dự án...</p>
      }
      @case ('failed') {
        <p role="alert">{{ picker.error() }}</p>
      }
      @case ('ready') {
        <p id="visible-count">
          Có {{ picker.visibleCount() }} dự án phù hợp.
        </p>

        @if (picker.visibleCount() === 0) {
          <p>Không có dự án phù hợp.</p>
        } @else {
          <ul>
            @for (project of picker.visibleProjects(); track project.id) {
              <li>
                <button
                  type="button"
                  [attr.data-project-id]="project.id"
                  [attr.aria-pressed]="
                    picker.selectedProject()?.id === project.id
                  "
                  (click)="picker.selectProject(project.id)"
                >
                  {{ project.name }}
                </button>
              </li>
            }
          </ul>
        }

        @if (picker.selectedProject(); as selected) {
          <aside aria-label="Dự án đang chọn">
            Đã chọn: {{ selected.name }}
          </aside>
        }
      }
    }
  `,
})
export class ProjectPickerComponent implements OnInit {
  readonly picker = inject(ProjectPickerStore);

  // Bản nháp người dùng nhập, chưa phải query áp dụng trong Store.
  readonly queryDraft = new FormControl('', { nonNullable: true });

  constructor() {
    // Chỉ đồng bộ chiều Store -> FormControl khi applied query đổi.
    // Effect ở đây KHÔNG patchState hoặc gọi lại Store command.
    effect(() => {
      const applied = this.picker.query();
      if (this.queryDraft.value !== applied) {
        this.queryDraft.setValue(applied, { emitEvent: false });
      }
    });
  }

  ngOnInit(): void {
    this.picker.reload();
  }

  applyQuery(event: Event): void {
    event.preventDefault();
    const query = normalizeQuery(this.queryDraft.value);
    this.queryDraft.setValue(query, { emitEvent: false });
    this.picker.setQuery(query);
  }

  changeActiveOnly(event: Event): void {
    const enabled = (event.target as HTMLInputElement).checked;
    this.picker.setActiveOnly(enabled);
  }

  resetView(): void {
    // Nếu applied query đã rỗng, Store resetView() có thể no-op.
    // Vì vậy xóa cả draft chưa submit ngay trong UI intent.
    this.queryDraft.setValue('', { emitEvent: false });
    this.picker.resetView();
  }
}
```

### Những điều component được phép và không được phép

- **Đọc:** `picker.projects()`, `picker.visibleProjects()`, `picker.selectedProject()`, `picker.loadStatus()`.
- **Gọi command:** `setQuery`, `setActiveOnly`, `selectProject`, `resetView` và `reload`.
- **Không có API công khai theo thiết kế:** `picker.projects.set(...)`, `picker.patchState(...)`, `picker.forceReady(...)` hoặc `picker.replaceAllFromAnyComponent(...)`.
- **Không xử lý HTTP thủ công:** component không subscribe `api.listAll()` rồi tự ghi state.

### Vì sao đọc Signal trong template phù hợp với OnPush?

Khi template đọc `picker.visibleProjects()` hay `picker.loadStatus()`, Angular theo dõi những Signal đó trong quá trình render. Khi giá trị thay đổi, Angular đánh dấu view liên quan để được kiểm tra theo cơ chế change detection; không cần tự chép state qua một Subject hoặc gọi `markForCheck()` sau mỗi `patchState`.

Điều này **không có nghĩa DOM luôn được paint đồng bộ ngay tại dòng `patchState`**. Khi viết test cần gọi `fixture.detectChanges()` hoặc cơ chế ổn định của Angular/test runner.

### Vì sao `effect` trong constructor không tạo vòng phản hồi?

Effect của Angular ở đây chỉ **đồng bộ Signal đã áp dụng sang FormControl**, dùng `emitEvent:false`. Nó không nghe `valueChanges` để gọi lại `setQuery`; do đó không có vòng Store → Form → Store. Nếu người dùng đang gõ query nhưng chưa submit, `queryDraft` thay đổi mà `picker.query()` vẫn giữ nguyên, nên effect này không chạy chỉ vì mỗi phím.

Nếu component được giữ sống khi tài khoản/workspace thay đổi, cần bổ sung điều kiện reset draft **theo context**, kể cả khi query trước/sau đều là chuỗi rỗng. Bài này dùng Store cấp component; khi instance bị destroy, cả state và FormControl đi theo vòng đời màn hình.

## 16. Read port: consumer chỉ được nhìn thấy dữ liệu đọc

Với ứng dụng lớn, một badge nằm trong layout có thể **chỉ** cần `visibleCount()`; nó không nên được trao cả bộ command chỉ để render một con số.

Ta tạo một interface mô tả **những Signal có thể đọc**:

```ts
// project-ports.ts
import { InjectionToken, type Signal } from '@angular/core';
import type { Project, LoadStatus } from './project.model';

export interface ProjectReadPort {
  readonly visibleProjects: Signal<readonly Project[]>;
  readonly visibleCount: Signal<number>;
  readonly selectedProject: Signal<Project | null>;
  readonly loadStatus: Signal<LoadStatus>;
  readonly query: Signal<string>;
  readonly activeOnly: Signal<boolean>;
}

export interface ProjectFilterCommands {
  readonly setQuery: (query: string) => void;
  readonly setActiveOnly: (enabled: boolean) => void;
  readonly selectProject: (id: string) => void;
  readonly resetView: () => void;
  readonly clearSelection: () => void;
}

export const PROJECT_READ_PORT =
  new InjectionToken<ProjectReadPort>('PROJECT_READ_PORT');

export const PROJECT_FILTER_COMMANDS =
  new InjectionToken<ProjectFilterCommands>('PROJECT_FILTER_COMMANDS');
```

**Không có `setProjects` trong cả hai interface.** `ProjectReadPort` không có bất kỳ method ghi nào. `ProjectFilterCommands` chỉ có các hành động giao diện hợp lệ; một component chỉ cần lọc không bắt buộc thấy `reload`.

### Gắn token tới cùng instance Store

Trong component cha, cung cấp một `ProjectPickerStore` và hai token trỏ tới **cùng đối tượng**, không tạo hai Store độc lập:

```ts
import { Component } from '@angular/core';
import { ProjectPickerStore } from './project-picker.store';
import {
  PROJECT_READ_PORT,
  PROJECT_FILTER_COMMANDS,
} from './project-ports';

@Component({
  selector: 'app-project-shell',
  standalone: true,
  providers: [
    ProjectPickerStore,
    { provide: PROJECT_READ_PORT, useExisting: ProjectPickerStore },
    { provide: PROJECT_FILTER_COMMANDS, useExisting: ProjectPickerStore },
  ],
  template: `
    <app-project-filter-form />
    <app-project-count-badge />
    <app-project-list />
  `,
})
export class ProjectShellComponent {}
```

Các component con `app-project-filter-form`, `app-project-count-badge` và `app-project-list` là phần mở rộng minh họa; cần import hoặc cấu hình template dependencies tương ứng trong ứng dụng thật. Trong bài này, khối component ở phần 15 là **phiên bản độc lập**, còn shell/token là **phương án kiến trúc thay thế**, không ghép hai phiên bản như thể mỗi ví dụ tự động cung cấp cùng một Store.

### Badge chỉ có read capability

```ts
// project-count-badge.component.ts
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { PROJECT_READ_PORT } from './project-ports';

@Component({
  selector: 'app-project-count-badge',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<span>Phù hợp: {{ reader.visibleCount() }}</span>`,
})
export class ProjectCountBadgeComponent {
  readonly reader = inject(PROJECT_READ_PORT);
}
```

Ở mức **TypeScript interface**, badge có thể đọc `visibleCount()` nhưng không có `setQuery(...)` hoặc `reload()` để gọi. Nếu badge chỉ cần count, có thể thu nhỏ interface tiếp thành `Pick<ProjectReadPort,'visibleCount'>` hoặc một token chuyên biệt.

### Form chỉ nhận đúng command

```ts
// Đoạn minh họa consumer ở trong một component khác.
import { inject } from '@angular/core';
import { PROJECT_FILTER_COMMANDS } from './project-ports';

const commands = inject(PROJECT_FILTER_COMMANDS);
commands.setQuery('Angular');   // Được phép theo interface.
commands.selectProject('P01');  // Store vẫn xác thực ID.

// Không hợp đồng:
// commands.reload();
// commands.setProjects([]);
// commands.patchState({ loadStatus: 'ready' });
```

**Tác dụng chính của ports:** dễ review dependency và dễ mock khi test component. Nó cũng tránh consumer phụ thuộc vào mọi field/method của implementation. Tuy nhiên consumer chạy cùng injector và có import concrete Store vẫn có thể inject Store thật hoặc dùng ép kiểu; token/interface **không phải biện pháp sandbox chống code độc hại**.

## 17. Phân biệt `protectedState`, private methods và read-only ports

Ba lớp thường bị nhầm thành một:

**1. Protected state của NgRx SignalStore.** Cơ chế này hạn chế việc bên ngoài Store cập nhật state theo API chính thức, trong khi implementation của `withMethods` có thể gọi `patchState`. Tùy phiên bản, hành vi/cấu hình `protectedState` cần được đối chiếu với docs. Không có lý do để bật chế độ cho phép external mutation chỉ nhằm tiết kiệm một method.

**2. Implementation closure không export.** Một helper `replaceProjectsFromApi` hoặc `normalizeAndPatch` được định nghĩa **bên trong factory `withMethods`** và không trả trong object methods thì không trở thành một method public của Store. Nó khác với việc trả `{setProjects: helper}` rồi hy vọng component “sẽ không gọi”.

**3. Ports/DI interface.** Read port chỉ liệt kê những property consumer thấy. Nó giúp hạn chế coupling ở compile-time, nhưng runtime object có thể vẫn là instance Store đầy đủ.

### Những API nên tránh

```ts
// Không thiết kế method công khai như vậy:
withMethods(store => ({
  setAnything(patch: Partial<ProjectPickerState>): void {
    patchState(store, patch); // Consumer có thể ép ready với projects giả.
  },
}));
```

Hay một method nhận callback do consumer tự định nghĩa:

```ts
// Cũng quá rộng: consumer quyết định bất kỳ transition nào.
updateAll(updater: (old: ProjectPickerState) => ProjectPickerState): void {
  patchState(store, updater);
}
```

Trong những ví dụ anti-pattern này, `withMethods` vẫn được sử dụng nhưng **hợp đồng ghi bị mở quá rộng**. Việc “cập nhật chỉ thông qua methods” không đủ nếu method cho phép bất kỳ patch. Quyền cập nhật phải mang tên **sự kiện/command nghiệp vụ**, có validation và phạm vi field rõ.

## 18. Immutable updates: đừng cấp quyền ghi ngầm qua reference

Ngay cả khi `store.projects` là Signal chỉ đọc, kết quả `store.projects()` vẫn chứa những object JavaScript. Nếu reference của một dự án được một component giữ rồi mutate, dữ liệu trong Store có thể thay đổi **không phát một lần Signal update nào**:

```ts
// Chỉ để nhận diện lỗi, phải ép kiểu để vượt qua readonly:
const p = picker.projects()[0];
(p as { name: string }).name = 'Tên mới không qua Store';
```

Các nguyên tắc bổ sung:

1. **State type là immutable:** dùng `readonly Project[]` và các thuộc tính `readonly`.
2. **Copy dữ liệu ở boundary:** Store ví dụ tạo `projects.map(p => ({...p}))` khi nhận response.
3. **Update bằng patch snapshot mới:** nếu có workflow đổi tên, method nội bộ phải map tạo mảng/object mới, không sửa reference cũ.
4. **Đừng expose mutable Map/Set/class:** ưu tiên plain immutable values hoặc read-only projection đã chủ động copy.
5. **Runtime check khi cần:** test có thể freeze dữ liệu cũ để chắc chắn method không mutate; `Object.freeze` nông, cần đóng băng lồng nhau đúng cách nếu yêu cầu deep immutability.

### Khi có command đổi tên dự án thực sự

Việc đổi tên thường là **mutation server**, không chỉ patch local. Nếu sản phẩm cho phép optimistic UI, Store cần quản lý pending/success/failure và rollback có điều kiện hoặc reconciliation. Không mở `setProjects` cho component để “đổi tên cho nhanh”. Đặt tên method như `renameProject(id,newName)`, validate input/permission ở server và định nghĩa rõ xử lý đồng thời.

## 19. Không lưu computed result vào state chỉ để tiện ghi

Một thiết kế dễ rơi vào tình huống:

```ts
interface BadState {
  projects: Project[];
  visibleProjects: Project[];
  visibleCount: number;
}
```

Sau khi `projects` hoặc `query` thay đổi, phải cập nhật đồng thời `visibleProjects` và `visibleCount`. Nếu một code path chỉ cập nhật mảng gốc, consumer hiển thị count sai. Với `withComputed`, count và danh sách được **suy ra** từ state và dependency, nên không tồn tại lệnh “đặt count thành 999” không qua dữ liệu.

Những gì nên lưu trong state là **thông tin nguồn** do người dùng hoặc API xác nhận, ví dụ query đã áp dụng, bộ lọc activeOnly, danh sách từ server, status/error. Những gì chỉ là hàm của state nguồn nên được dẫn xuất, ví dụ visibleProjects, visibleCount và selectedProject.

## 20. Cập nhật bất đồng bộ và quyền sở hữu subscription

Một điểm mạnh của `rxMethod` là nhận một input/mệnh lệnh và quản lý pipeline RxJS trong injection context của SignalStore. Khi `reload()` được gọi:

1. Pipeline đặt `loadStatus='loading'`, xóa lỗi và selection.
2. `switchMap` subscribe GET mới.
3. Nếu `reload()` được gọi lần nữa khi GET cũ đang pending, `switchMap` unsubscribe inner cũ và theo dõi GET mới.
4. Response mới được Store copy thành snapshot rồi `patchState` ready.
5. Nếu HTTP lỗi, `catchError` nằm **bên trong inner GET**, Store ghi failed và outer pipeline vẫn có thể nhận lệnh reload về sau.
6. Khi Store bị destroy, `rxMethod` dọn subscription do nó quản lý.

**Điều `rxMethod` không làm:** nó không tự xác thực quyền server, không tự bảo đảm một request mutation đã rollback khi unsubscribe, và không ngăn những cập nhật state đến từ **một luồng khác** không đi qua cùng pipeline. Các hệ thống nhiều producer thường cần thêm request ID/context generation hoặc một controller chấp nhận kết quả có owner rõ.

### Lỗi thường gặp: bắt lỗi ngoài `switchMap`

```ts
// Anti-pattern rút gọn:
rxMethod<void>(
  pipe(
    switchMap(() => api.listAll()),
    catchError(() => EMPTY), // Outer pipeline có thể complete vì lỗi.
  ),
);
```

Trong phiên bản đúng ở phần 10, `catchError` nằm trong `api.listAll().pipe(...)`, nên một lỗi được xử lý cho lượt hiện hành mà không làm mất khả năng nhận `reload()` tiếp theo.

### State cùng lúc được nhiều consumer đọc

Một consumer đọc `projects()`, một consumer đọc `visibleCount()` và một consumer đọc `selectedProject()`. Khi `patchState` cập nhật `projects` và `loadStatus` theo một transition, những read models này được tính từ cùng nguồn Store. Không cần tự gửi `Subject.next(...)` cho từng consumer; đó sẽ là một nguồn trạng thái song song khó kiểm soát.

## 21. Reset cứng khi đổi phiên: đừng chỉ patch state trong lúc GET cũ vẫn chạy

Ví dụ chính có **component-scoped Store**: khi route/component bị destroy, Store và pipeline `rxMethod` cũng được hủy. Nhưng nhiều ứng dụng giữ root Store **sống lâu hơn phiên đăng nhập**. Khi đó chỉ làm:

```ts
// Sai về lifecycle nếu GET cũ vẫn có thể trả kết quả:
patchState(store, INITIAL_PICKER_STATE);
// GET user A có thể về sau và lại patch projects của A vào Store user B.
```

thì chưa đủ. Một phương án mở rộng là chuyển **lệnh reload và invalidate** qua cùng một luồng điều phối, để invalidate cũng đến `switchMap` và **unsubscribe inner cũ**.

### Mẫu điều phối hai intent (biến thể thay thế)

```ts
// Ví dụ kỹ thuật nằm TRONG factory withMethods(store, api):
type RemoteIntent =
  | { readonly type: 'reload' }
  | { readonly type: 'invalidate' };

const executeRemote = rxMethod<RemoteIntent>(
  pipe(
    switchMap(intent => {
      if (intent.type === 'invalidate') {
        return EMPTY; // Hủy GET trước, không mở GET mới.
      }

      patchState(store, {
        loadStatus: 'loading',
        selectedId: null,
        error: null,
      });

      return api.listAll().pipe(
        tap(projects => patchState(store, {
          projects: projects.map(project => ({ ...project })),
          loadStatus: 'ready',
          error: null,
        })),
        catchError(() => {
          patchState(store, {
            loadStatus: 'failed',
            error: 'Không thể tải dữ liệu.',
          });
          return EMPTY;
        }),
      );
    }),
  ),
);

return {
  // Trong object return của factory withMethods:
  reload(): void {
    executeRemote({ type: 'reload' });
  },

  clearForSessionChange(): void {
    executeRemote({ type: 'invalidate' });
    patchState(store, INITIAL_PICKER_STATE);
  },

  // ...các command UI đã được định nghĩa trong Store chính...
};
```

Đoạn này là **mô hình biến thể**, không phải một khối có thể chèn thêm vào cuối implementation `withMethods` ở phần 10 mà không thay cấu trúc. Khi sử dụng thực tế, **thay** property `reload: rxMethod<void>` bằng một luồng `executeRemote` chung và trả các command như trên. Việc gọi `executeRemote({type:'invalidate'})` làm `switchMap` unsubscribe GET trước rồi mới xóa state.

### Tại sao vẫn có thể cần generation?

Nếu có websocket, cache, một Effect/Store khác hoặc server push cũng cập nhật cùng dữ liệu, hủy **một `rxMethod`** không ngăn mọi producer cũ. Khi chuyển từ tài khoản A sang B nhưng root Store sống tiếp, state/action hoặc response cần gắn **session generation / tenant scope** và Store chỉ nhận kết quả của generation hiện hành. Với API chỉ nằm trong một luồng `executeRemote` và không có producer khác, cancellation giúp giải quyết nguồn đó; không nên khẳng định đã giải quyết mọi nguồn.

### Ai được gọi `clearForSessionChange`?

Session Coordinator/Auth boundary phải quyết định khi nào phiên đổi và chủ động gọi phương thức. Trong TypeScript, một method public của Store vẫn có thể được gọi bởi mọi consumer có concrete Store; **không nên coi tên method là quyền bảo mật**. Khi cần hạn chế coupling, chỉ expose capability này tới coordinator theo hợp đồng DI/architecture; quyền thật với dữ liệu vẫn do server enforce.

## 22. Unit test các hàm thuần: chuẩn hóa và membership

Trước khi tạo Angular TestBed, kiểm tra chính xác input nào được chấp nhận.

```ts
// project.rules.spec.ts
import { SAMPLE_PROJECTS } from './project.model';
import {
  canSelectProject,
  filterProjects,
  normalizeQuery,
} from './project.rules';

describe('project rules', () => {
  it('trim query và giới hạn độ dài', () => {
    expect(normalizeQuery('  Dữ liệu  ')).toBe('Dữ liệu');
    expect(normalizeQuery('x'.repeat(100)).length).toBe(80);
    expect(normalizeQuery('   ')).toBe('');
  });

  it('lọc theo tên và trạng thái mà không sửa danh sách gốc', () => {
    const visible = filterProjects(
      SAMPLE_PROJECTS,
      'nền tảng',
      false,
    );
    expect(visible.map(project => project.id)).toEqual(['P03']);
    expect(SAMPLE_PROJECTS.map(project => project.id))
      .toEqual(['P01', 'P02', 'P03']);
  });

  it('activeOnly loại dự án archived, dù ID có trong danh sách', () => {
    expect(canSelectProject(SAMPLE_PROJECTS, '', false, 'P03'))
      .toBeTrue();
    expect(canSelectProject(SAMPLE_PROJECTS, '', true, 'P03'))
      .toBeFalse();
    expect(canSelectProject(SAMPLE_PROJECTS, '', false, 'P99'))
      .toBeFalse();
  });

  it('query có thể làm ID hợp lệ trở nên không selectable', () => {
    expect(canSelectProject(SAMPLE_PROJECTS, 'Dữ liệu', false, 'P02'))
      .toBeTrue();
    expect(canSelectProject(SAMPLE_PROJECTS, 'Dữ liệu', false, 'P01'))
      .toBeFalse();
  });
});
```

**Điều test này chứng minh:** quy tắc nghiệp vụ ở hàm thuần hoạt động với dữ kiện đã biết. Nó **chưa** chứng minh `ProjectPickerStore.selectProject` thực sự gọi validation trước khi `patchState`; đó là trách nhiệm test Store.

### Lưu ý dữ liệu tiếng Việt

`toLocaleLowerCase('vi')` giúp so sánh chữ hoa/chữ thường theo locale, nhưng **không tự bỏ dấu**. Chuỗi `'Du lieu'` không nhất thiết khớp `'Dữ liệu'`. Nếu cần tìm kiếm không dấu, định nghĩa thêm bước normalize Unicode và test riêng trước khi đưa vào hàm filter. Không mở quyền sửa mảng `projects` chỉ vì muốn tối ưu tìm kiếm.

## 23. Test SignalStore thật: command hợp lệ, no-op và state bất biến

Test dưới đây dùng `ProjectPickerStore` đúng implementation ở phần 10, đồng thời thay `ProjectApi` bằng một fake trả Observable đồng bộ. Nó tập trung vào **quyền cập nhật** và dữ liệu dẫn xuất:

```ts
// project-picker.store.spec.ts
import { TestBed } from '@angular/core/testing';
import { of } from 'rxjs';
import { ProjectPickerStore } from './project-picker.store';
import { ProjectApi } from './project.api';
import { SAMPLE_PROJECTS } from './project.model';

describe('ProjectPickerStore commands', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        ProjectPickerStore,
        {
          provide: ProjectApi,
          useValue: {
            listAll: () => of(SAMPLE_PROJECTS),
          },
        },
      ],
    });
  });

  it('reload nhận dữ liệu và công khai các Signal chỉ đọc', () => {
    const picker = TestBed.inject(ProjectPickerStore);

    expect(picker.loadStatus()).toBe('idle');
    expect(picker.projects()).toEqual([]);
    expect(picker.visibleCount()).toBe(0);
    expect(picker.selectedProject()).toBeNull();

    picker.reload();
    expect(picker.loadStatus()).toBe('ready');
    expect(picker.projects().map(p => p.id))
      .toEqual(['P01', 'P02', 'P03']);
    expect(picker.visibleCount()).toBe(3);

    // Array snapshot do Store sở hữu, không giữ reference mảng fake API.
    expect(picker.projects()).not.toBe(SAMPLE_PROJECTS);
    expect(picker.projects()[0]).not.toBe(SAMPLE_PROJECTS[0]);
  });

  it('UI không thể chọn ID ngoài view hoặc trước khi load xong', () => {
    const picker = TestBed.inject(ProjectPickerStore);

    picker.selectProject('P01');
    expect(picker.selectedId()).toBeNull();

    picker.reload();
    picker.selectProject('P99');
    expect(picker.selectedId()).toBeNull();

    picker.setActiveOnly(true);
    picker.selectProject('P03'); // archived, đang bị ẩn.
    expect(picker.selectedId()).toBeNull();

    picker.selectProject('P01');
    expect(picker.selectedId()).toBe('P01');
    expect(picker.selectedProject()?.id).toBe('P01');
  });

  it('đổi bộ lọc làm selection bị xóa, không sửa projects gốc', () => {
    const picker = TestBed.inject(ProjectPickerStore);
    picker.reload();

    const projectsBefore = picker.projects();
    picker.selectProject('P01');
    picker.setQuery('  Dữ liệu  ');

    expect(picker.query()).toBe('Dữ liệu');
    expect(picker.selectedId()).toBeNull();
    expect(picker.visibleProjects().map(p => p.id)).toEqual(['P02']);
    expect(picker.visibleCount()).toBe(1);
    expect(picker.projects()).toBe(projectsBefore);
    expect(picker.loadStatus()).toBe('ready');
  });

  it('setQuery tương đương là no-op về nguồn state', () => {
    const picker = TestBed.inject(ProjectPickerStore);
    picker.reload();
    picker.setQuery('Dữ liệu');
    const projectsBefore = picker.projects();
    const selectedBefore = picker.selectedId();

    picker.setQuery(' Dữ liệu ');

    expect(picker.query()).toBe('Dữ liệu');
    expect(picker.projects()).toBe(projectsBefore);
    expect(picker.selectedId()).toBe(selectedBefore);
  });

  it('resetView giữ dữ liệu nguồn và selection về mặc định', () => {
    const picker = TestBed.inject(ProjectPickerStore);
    picker.reload();

    picker.setQuery('Cổng');
    picker.selectProject('P01');
    picker.setActiveOnly(true);
    picker.resetView();

    expect(picker.query()).toBe('');
    expect(picker.activeOnly()).toBeFalse();
    expect(picker.selectedId()).toBeNull();
    expect(picker.visibleCount()).toBe(3);
    expect(picker.loadStatus()).toBe('ready');
  });
});
```

**Phạm vi:** các phép `patchState` được kiểm chứng bằng những Signal Store trả về, không cần truy cập internals. Test component/HTTP sẽ kiểm tra khi nào API được gọi thực và khi nào request bị unsubscribe.

### Không nên thử kiểm tra “không có `patchState` bằng cách gọi `any`”

`(picker as any).projects.set(...)` hoặc `(picker as any).patchState(...)` không phải cách chứng minh API hẹp hoạt động: ép kiểu `any` cố ý tắt bảo vệ TypeScript. Hãy dùng test type/build (phần 26) và test hành vi cho từng command. Nếu yêu cầu bảo vệ trước mã không đáng tin, đó là bài toán sandbox/security khác, không phải khả năng của NgRx SignalStore.

## 24. HttpTestingController: nhiều reload và lỗi HTTP

Kiểm thử này dùng Angular HTTP testing backend để xác minh **quyền cập nhật bất đồng bộ thuộc về Store**. Không gọi API thật.

```ts
// project-picker.http.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { ProjectPickerStore } from './project-picker.store';
import { SAMPLE_PROJECTS } from './project.model';

describe('ProjectPickerStore with HttpClient', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        ProjectPickerStore,
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('loading chỉ chuyển ready sau response thành công', () => {
    const picker = TestBed.inject(ProjectPickerStore);
    const backend = TestBed.inject(HttpTestingController);

    picker.reload();
    expect(picker.loadStatus()).toBe('loading');
    expect(picker.projects()).toEqual([]);

    const request = backend.expectOne('/api/projects');
    expect(request.request.method).toBe('GET');

    request.flush(SAMPLE_PROJECTS);

    expect(picker.loadStatus()).toBe('ready');
    expect(picker.visibleCount()).toBe(3);
    expect(picker.error()).toBeNull();
    backend.verify();
  });

  it('reload mới hủy GET cũ; chỉ response mới cập nhật state', () => {
    const picker = TestBed.inject(ProjectPickerStore);
    const backend = TestBed.inject(HttpTestingController);

    picker.reload();
    const requestA = backend.expectOne('/api/projects');

    picker.reload();
    expect(requestA.cancelled).toBeTrue();
    const requestB = backend.expectOne('/api/projects');

    requestB.flush([
      { id: 'P02', name: 'Dữ liệu báo cáo', status: 'active' },
    ]);

    expect(picker.projects().map(p => p.id)).toEqual(['P02']);
    expect(picker.loadStatus()).toBe('ready');
    backend.verify({ ignoreCancelled: true });
  });

  it('GET lỗi chuyển failed, lần reload sau vẫn hoạt động', () => {
    const picker = TestBed.inject(ProjectPickerStore);
    const backend = TestBed.inject(HttpTestingController);

    picker.reload();
    backend.expectOne('/api/projects').flush('unavailable', {
      status: 503,
      statusText: 'Service Unavailable',
    });

    expect(picker.loadStatus()).toBe('failed');
    expect(picker.error()).toBe('Không thể tải danh sách dự án.');

    picker.reload();
    expect(picker.loadStatus()).toBe('loading');
    backend.expectOne('/api/projects').flush(SAMPLE_PROJECTS);

    expect(picker.loadStatus()).toBe('ready');
    expect(picker.error()).toBeNull();
    backend.verify();
  });

  it('resetView không làm hủy GET hiện hành, cũng không tạo GET mới', () => {
    const picker = TestBed.inject(ProjectPickerStore);
    const backend = TestBed.inject(HttpTestingController);

    picker.reload();
    const request = backend.expectOne('/api/projects');
    picker.setQuery('Dữ liệu');
    picker.resetView();

    expect(request.cancelled).toBeFalse();
    expect(picker.loadStatus()).toBe('loading');
    backend.expectNone('/api/projects');

    request.flush(SAMPLE_PROJECTS);
    expect(picker.loadStatus()).toBe('ready');
    expect(picker.query()).toBe('');
    backend.verify();
  });
});
```

**Cần phân biệt:** `HttpTestingController` cho biết client đã unsubscribe request trong backend kiểm thử của Angular; nó **không chứng minh server thực tế đã dừng xử lý**. Với GET latest-wins trong bài, bỏ kết quả cũ ở client thường là đủ. Với mutation dữ liệu, cần idempotency key/operation ID và xác nhận server.

### Vì sao test không dùng `setTimeout`?

Ta chủ động chọn thời điểm response qua `request.flush(...)`. Điều này cho phép tái hiện một lượt loading, hủy GET cũ, lỗi rồi retry, không phụ thuộc vào độ trễ mạng/CI. `rxMethod` có lifecycle theo injection context; nếu muốn kiểm tra destroy component, test phải đặt Store ở **component injector**, không chỉ root injector của TestBed.

## 25. DOM test: nút chỉ phát command, template chỉ đọc Signal

Khi test component, không nên giả định rằng một button **đã được gắn đúng method** chỉ vì unit test Store thành công. Hãy đi qua DOM event thực, dùng HTTP testing backend cho response và kiểm tra view.

```ts
// project-picker.component.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { ProjectPickerComponent } from './project-picker.component';
import { SAMPLE_PROJECTS } from './project.model';

describe('ProjectPickerComponent', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [ProjectPickerComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('GET -> list -> filter -> selection -> reset bằng command của Store', () => {
    const fixture = TestBed.createComponent(ProjectPickerComponent);
    const backend = TestBed.inject(HttpTestingController);
    fixture.detectChanges(); // ngOnInit gọi picker.reload().

    const request = backend.expectOne('/api/projects');
    expect(fixture.nativeElement.textContent)
      .toContain('Đang tải danh sách dự án');
    request.flush(SAMPLE_PROJECTS);
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent)
      .toContain('Có 3 dự án phù hợp');

    const input = fixture.nativeElement.querySelector(
      '#project-query',
    ) as HTMLInputElement;
    const form = fixture.nativeElement.querySelector('form') as HTMLFormElement;

    // Bản nháp chỉ thay FormControl, chưa làm bộ lọc của Store đổi.
    input.value = 'Dữ liệu';
    input.dispatchEvent(new Event('input', { bubbles: true }));
    fixture.detectChanges();
    expect(fixture.componentInstance.picker.query()).toBe('');

    form.dispatchEvent(new Event('submit', {
      bubbles: true,
      cancelable: true,
    }));
    fixture.detectChanges();

    expect(fixture.componentInstance.picker.query()).toBe('Dữ liệu');
    expect(fixture.nativeElement.textContent)
      .toContain('Có 1 dự án phù hợp');
    expect(fixture.nativeElement.textContent)
      .not.toContain('Cổng khách hàng');

    const choose = fixture.nativeElement.querySelector(
      '[data-project-id="P02"]',
    ) as HTMLButtonElement;
    choose.click();
    fixture.detectChanges();

    expect(fixture.nativeElement.querySelector('aside').textContent)
      .toContain('Dữ liệu báo cáo');
    expect(choose.getAttribute('aria-pressed')).toBe('true');

    const reset = fixture.nativeElement.querySelector(
      '#reset-button',
    ) as HTMLButtonElement;
    reset.click();
    fixture.detectChanges();

    expect(input.value).toBe('');
    expect(fixture.componentInstance.picker.selectedId()).toBeNull();
    expect(fixture.nativeElement.textContent)
      .toContain('Có 3 dự án phù hợp');
    backend.expectNone('/api/projects'); // Reset không gọi GET.

    fixture.destroy();
    backend.verify();
  });

  it('destroy component hủy GET mà Store theo component sở hữu', () => {
    const fixture = TestBed.createComponent(ProjectPickerComponent);
    const backend = TestBed.inject(HttpTestingController);
    fixture.detectChanges();

    const request = backend.expectOne('/api/projects');
    expect(request.cancelled).toBeFalse();

    fixture.destroy();
    expect(request.cancelled).toBeTrue();
    backend.verify({ ignoreCancelled: true });
  });
});
```

### Điều test DOM chứng minh

1. Khi `ngOnInit` kích hoạt `reload`, status loading xuất hiện trước response.
2. Nhập chữ vào FormControl **chưa** thay query applied trong Store.
3. Submit gọi `setQuery`, computed tự lọc danh sách; không có GET vì đây là lọc cục bộ.
4. Click dự án hợp lệ gọi `selectProject`, selection chỉ xuất hiện trong read model.
5. Reset trả bộ lọc về mặc định, không xóa danh sách và không gửi GET.
6. Store cấp component bị destroy thì subscription GET đang pending do `rxMethod` được dọn.

**Giới hạn:** test này không chứng minh backend authorization, chỉ kiểm tra ứng dụng client với API fake. Không suy ra rằng việc nhận `readonly Project[]` bảo vệ dữ liệu khỏi mã độc trong trình duyệt; đó là trách nhiệm ở ranh giới server và môi trường tin cậy.

## 26. Type-level test: consumer chỉ nhìn thấy API đã cấp

TypeScript có thể giúp phát hiện consumer vô tình sử dụng một khả năng mà interface không cấp. Những ví dụ dưới đây là **kiểm tra lúc compile**, không phải test runtime:

```ts
// project-ports.type-test.ts (minh họa contract)
import type { ProjectReadPort, ProjectFilterCommands } from './project-ports';
import type { Project } from './project.model';
import type { ProjectPickerStore } from './project-picker.store';

declare const reader: ProjectReadPort;
declare const commands: ProjectFilterCommands;
declare const concrete: InstanceType<typeof ProjectPickerStore>;

const projects: readonly Project[] = reader.visibleProjects();
const count: number = reader.visibleCount();

commands.setQuery('Dữ liệu');
commands.selectProject('P02');

// @ts-expect-error: read port không có command cập nhật.
reader.setQuery('Hãy ghi state');

// @ts-expect-error: Signal<T> của read port không có set().
reader.visibleProjects.set([]);

// @ts-expect-error: state Signal của Store không công khai set().
concrete.projects.set([]);

// @ts-expect-error: readonly Project[] không có push().
projects.push({
  id: 'P99',
  name: 'Dữ liệu tùy ý',
  status: 'active',
});

// @ts-expect-error: command port không được thay trực tiếp danh sách.
commands.setProjects([]);

void count;
```

Một lệnh TypeScript `tsc --noEmit` trong môi trường bài tập sẽ xác nhận những dòng gắn `@ts-expect-error` **phải thực sự phát sinh lỗi kiểu**; nếu không, compiler báo directive không cần thiết. Worker không chạy build/test trên project người dùng trong bước soạn nội dung này, nên đây là **hướng dẫn kiểm thử**, không phải kết quả test đã được thực thi.

### Kiểm thử đúng instance khi dùng `useExisting`

```ts
// project-ports.di.spec.ts
import { TestBed } from '@angular/core/testing';
import { of } from 'rxjs';
import { ProjectPickerStore } from './project-picker.store';
import { ProjectApi } from './project.api';
import {
  PROJECT_READ_PORT,
  PROJECT_FILTER_COMMANDS,
} from './project-ports';

describe('project read/command ports', () => {
  it('cả hai port trỏ cùng một Store, nhưng công khai kiểu khác nhau', () => {
    TestBed.configureTestingModule({
      providers: [
        ProjectPickerStore,
        {
          provide: ProjectApi,
          useValue: { listAll: () => of([]) },
        },
        { provide: PROJECT_READ_PORT, useExisting: ProjectPickerStore },
        { provide: PROJECT_FILTER_COMMANDS, useExisting: ProjectPickerStore },
      ],
    });

    const store = TestBed.inject(ProjectPickerStore);
    const reader = TestBed.inject(PROJECT_READ_PORT);
    const commands = TestBed.inject(PROJECT_FILTER_COMMANDS);

    expect(reader).toBe(store);
    expect(commands).toBe(store);

    commands.setQuery(' Angular ');
    expect(reader.query()).toBe('Angular');
  });
});
```

Test này chứng minh **cùng object reference**, không chứng minh runtime object thiếu các method ngoài interface. `InjectionToken<ProjectReadPort>` chỉ giới hạn quyền nhìn thấy **theo kiểu compile-time** của code dùng token. Không gọi nó là sandbox security hay authorization.

## 27. Lựa chọn giữa SignalStore, NgRx Store và service Signals

Mục tiêu **read broadly / write narrowly** không phụ thuộc hoàn toàn vào một thư viện; mỗi công cụ cho cách hiện thực khác nhau:

| Cách | Read API | Write API điển hình | Khi phù hợp |
| --- | --- | --- | --- |
| Angular service + private WritableSignal | `asReadonly()`, `computed` | Method service gọi `set/update` | State nhỏ, ít workflow, muốn tự tổ chức. |
| NgRx SignalStore | Signals từ `withState`/`withComputed` | `withMethods`, `patchState`, `rxMethod` | Feature state có nhiều command và lifecycle tương đối rõ. |
| NgRx Store truyền thống | `store.select`, `selectSignal`, selector | `store.dispatch(action)` → reducer | Cần action log, reducers, Effects, DevTools và nhiều feature chung. |
| NgRx ComponentStore | `select`/`selectSignal` tùy API phiên bản | updater/effect của instance | State có scope component/service, codebase đã dùng ComponentStore. |

Không có quy tắc “SignalStore luôn tốt hơn NgRx Store” hay “mọi WritableSignal đều sai”. Lựa chọn phụ thuộc owner state, số consumer, workflow async, khả năng test, conventions của đội và cách chia scope.

### Một nguyên tắc chuyển đổi quan trọng

Nếu codebase đang dùng NgRx Store với action/reducer/Effects, đừng đưa thêm một SignalStore chỉ để **chép cùng dữ liệu vào state mới và cho cả hai ghi**. Khi áp dụng hai mô hình cùng lúc, xác định rõ nguồn sự thật: ví dụ global Store sở hữu entity cache, SignalStore cấp route chỉ sở hữu bộ lọc/draft và đọc cache qua adapter; tránh đồng bộ hai chiều không có owner.

## 28. Những lỗi thường gặp khi giới hạn quyền cập nhật

### Lỗi 1: Expose một WritableSignal qua property `readonly`

`readonly projects = signal([])` chỉ khóa reference field, không khóa `projects.set`. Dùng `Signal<T>`/`asReadonly()` hoặc SignalStore protected state.

### Lỗi 2: Dùng `protectedState:false` chỉ để component gọi `patchState`

Việc bỏ hàng rào state protection vì tiện một dòng sẽ khiến bất kỳ consumer nào có Store đều dễ sửa các field không liên quan. Đặt command trong `withMethods` thay vì cho phép external mutation.

### Lỗi 3: Expose `setState(Partial<State>)`

Một method viết bất kỳ field nào có thể ép `loadStatus='ready'` trong khi HTTP chưa thành công, hoặc gán selected ID không thuộc danh sách. Thay bằng những command có ý nghĩa và validation riêng.

### Lỗi 4: Trả updater callback ra ngoài Store

`update(updater)` cho consumer quyết định toàn bộ transition. Nếu yêu cầu là giới hạn quyền cập nhật, method này làm mất ranh giới. Giữ updater trong implementation và chỉ trả command rõ.

### Lỗi 5: Cho component gọi HTTP rồi tự ghi danh sách

State nguồn có thể bị cập nhật từ nhiều nơi và response tới sai thứ tự. Đưa HTTP pipeline và xử lý trạng thái vào một command như `reload` với owner rõ.

### Lỗi 6: Sửa nested object đọc từ Signal

`Signal<readonly Project[]>` không tự deep-freeze các project bên trong. Mutable reference có thể phá state mà không có notification. Dùng kiểu readonly, snapshot bất biến và test mutation.

### Lỗi 7: Lưu `visibleProjects` và `visibleCount` dưới dạng state có thể ghi

Đây là dữ liệu dẫn xuất từ projects/filter. Nếu lưu nhiều bản sao, một command quên cập nhật count có thể khiến UI mâu thuẫn. Dùng `withComputed`.

### Lỗi 8: Validation chỉ nằm ở template

Ẩn hoặc disable nút “Chọn” cho ID không hợp lệ không ngăn code khác gọi command. `selectProject` vẫn phải kiểm tra status và membership.

### Lỗi 9: Reset view làm mất cả danh sách tải từ API

Khi reset chỉ là đặt lại bộ lọc, giữ dữ liệu gốc và request đang chạy. Xóa cả `projects` không có lý do sẽ tạo thêm GET và đánh mất cache hợp lệ.

### Lỗi 10: Chỉ patch initial state khi logout nhưng không hủy GET pending

GET từ tài khoản cũ có thể ghi lại dữ liệu sau reset. Hủy pipeline/teardown và gắn context generation cho các producer khác nếu cần.

### Lỗi 11: Root Store cho hai màn hình độc lập

Bộ lọc của màn hình A có thể làm thay dữ liệu đang hiển thị của B. Cấp Store theo component/route nếu hai màn hình cần state riêng.

### Lỗi 12: Tạo hai Store khác nhau khi định chia sẻ

Hai token cung cấp bằng hai factory tạo instance riêng có thể khiến badge và list nhìn state khác nhau. Dùng `useExisting` để các port cùng trỏ một instance.

### Lỗi 13: Coi type-only read port là access control runtime

TypeScript interface bị xóa khi build và có thể bypass bằng ép kiểu. Port hữu ích cho kiến trúc và test, nhưng không xác thực quyền người dùng; server mới là ranh giới bảo mật.

### Lỗi 14: Bắt lỗi ngoài `switchMap`

Một GET lỗi có thể khiến toàn pipeline `rxMethod` hoàn tất, lần reload sau không chạy. Bắt lỗi **trong inner request**.

### Lỗi 15: Coi unsubscribe là server đã rollback

`switchMap` hủy subscription client; backend có thể đã xử lý request. Với mutation cần idempotency và xác nhận kết quả.

### Lỗi 16: Gọi `rxMethod` nhiều lần và nghĩ nó tự dedupe

`rxMethod` không tự biết hai lượt reload có ý nghĩa như nhau. Trong ví dụ, reload mới chủ động hủy lượt cũ. Nếu cần bỏ click trùng mà giữ GET hiện tại, phải có **guard trước switchMap**, không chỉ reducer/state no-op.

### Lỗi 17: Dùng `effect` Angular để cập nhật Store từ chính computed vừa đọc

Store → computed → effect → Store có thể trở thành vòng phản hồi. Chỉ dùng effect cho đồng bộ với API không-reactive khi thực sự cần; các command mới được quyết định quyền ghi.

### Lỗi 18: Không test quyền cập nhật âm

Test chỉ kiểm tra `selectProject('P01')` thành công mà không kiểm tra `P99`, ID đang ẩn, trước khi tải, no-op khi trùng hoặc khi request còn pending sẽ bỏ sót các hàng rào quan trọng.

### Lỗi 19: Để SignalStore root sống qua nhiều phiên mà không reset

Khi người dùng chuyển account, component mới vẫn có thể nhận danh sách cũ qua root Store. Phải thiết kế scope/session invalidation và cache authorization riêng.

### Lỗi 20: Dùng `readonly` rồi coi dữ liệu trình duyệt là bí mật

Người dùng có thể xem/đọc dữ liệu đã tải trên client. Backend phải không gửi tài nguyên không được phép, và không đặt token/credential trong public Store.

## 29. Bài tập thực hành: hai consumer, một Store, quyền ghi không giống nhau

**Bối cảnh:** Ứng dụng Angular có danh sách dự án với dữ liệu được cung cấp từ API:

```text
P01 | Cổng khách hàng   | active
P02 | Dữ liệu báo cáo   | active
P03 | Nền tảng đời cũ   | archived

State ban đầu:
  projects=[]
  query=''
  activeOnly=false
  selectedId=null
  loadStatus=idle
  error=null
```

Mỗi tình huống A–F bên dưới **độc lập**, bắt đầu từ initial state hoặc tình trạng được nêu riêng. Không cộng dồn số GET/selected ID của tình huống này sang tình huống khác.

### Tình huống A — Reader không có quyền sửa

Tạo `ProjectCountBadgeComponent` chỉ inject `PROJECT_READ_PORT`.

1. Badge hiển thị `visibleCount()`.
2. Thêm một method `tryRenameProject` vào badge là lỗi kiến trúc, vì badge là consumer chỉ đọc.
3. Một component form độc lập inject `PROJECT_FILTER_COMMANDS` và gọi `setQuery('Dữ liệu')`.
4. Badge phải đổi count từ 3 sang 1 khi Store đã ready, **không** cần inject HTTP hoặc tự tính một bản sao dữ liệu.

**Câu hỏi:** Vì sao cả hai token có thể `useExisting` cùng Store mà interface của badge vẫn chỉ có quyền đọc? Điều này có ngăn mã JavaScript độc hại chạy trong browser sửa dữ liệu runtime không?

### Tình huống B — Quy tắc chọn mục

Từ Store đã ready với cả ba dự án:

1. Gọi `selectProject('P99')`. State không đổi.
2. Gọi `setActiveOnly(true)`, rồi `selectProject('P03')`. State không đổi vì P03 archived.
3. Gọi `selectProject('P01')`. Selection thành P01.
4. Gọi `setQuery('Dữ liệu')`. Query được áp dụng và selection trở về null.
5. `visibleProjects()` chỉ còn P02.
6. Gọi `selectProject('P01')`. State tiếp tục từ chối vì P01 không nằm trong view.
7. Gọi `selectProject('P02')`. Selection thành P02.

**Câu hỏi:** Những validation nào phải ở Store method dù template đã ẩn những dự án không phù hợp? Dữ liệu gốc `projects` có bị xóa trong quá trình lọc không?

### Tình huống C — Reset bộ lọc và tải lại là hai command khác

1. Store ready với cả ba dự án.
2. Người dùng đặt query `'Nền tảng'` và bật activeOnly: view không còn dự án nào phù hợp.
3. Gọi `resetView()`: query rỗng, activeOnly false, selection null, danh sách gốc giữ ba project.
4. Gọi `reload()`: state chuyển loading; API nhận GET mới.
5. API trả [P01,P02] và Store chuyển ready.

**Yêu cầu:** chứng minh bước 3 **không tạo GET**; bước 4 có GET; bước 5 state chỉ còn [P01,P02]. Không được gọi `setProjects(...)` từ component để làm bước 5 xảy ra.

### Tình huống D — Hai GET hoàn tất sai thứ tự

1. `reload()` lần một tạo GET A nhưng chưa response.
2. `reload()` lần hai tạo GET B; `switchMap` unsubscribe A.
3. B trả [P02], Store thành ready với [P02].
4. A đáng lẽ trả [P01,P03] muộn hơn.

**Yêu cầu:** dùng `HttpTestingController` xác nhận `requestA.cancelled===true` và state cuối chỉ có P02. Giải thích tại sao điều đó **không chứng minh server đã rollback** A. Nếu còn websocket/producer khác có thể cập nhật state, bổ sung hợp đồng session generation hoặc request ID.

### Tình huống E — Lộ dữ liệu do mutable reference

Store chứa P01, P02, P03. Component đọc:

```ts
const first = picker.projects()[0];
// Ai đó cố ép kiểu rồi sửa first.name mà không gọi command.
```

**Yêu cầu:** xác định vì sao `readonly` ở TypeScript không phải deep-freeze runtime; viết test freeze một snapshot để phát hiện mutation; sửa nơi cập nhật để tạo **mảng và object mới**. Không mở `setState(Partial<ProjectPickerState>)` như một “cách sửa nhanh”.

### Tình huống F — Đăng xuất khi Store root vẫn đang tải

1. Root Store có dữ liệu riêng của user A và GET A đang pending.
2. User A logout, user B login mà ứng dụng không reload toàn trang.
3. Nếu chỉ patch state về initial, GET A có thể trả muộn và ghi dữ liệu của A vào Store dùng cho B.

**Yêu cầu:** tổ chức `reload/invalidate` qua cùng stream `rxMethod` hoặc tạo cơ chế cancel tương đương, xóa cache và bản nháp đúng scope, bổ sung generation nếu có nhiều producer. Giải thích tại sao server authorization phải độc lập với mọi protected state của client.

### Tự đối chiếu

| Ca | Điều kiện thành công |
| --- | --- |
| A | Badge chỉ đọc qua port; một command ở form làm badge thấy count mới từ cùng Store. |
| B | ID P99/P03 đang ẩn/P01 không khớp query bị từ chối; P02 hợp lệ được chọn. |
| C | `resetView` không gọi API; `reload` mới gọi GET; response được Store patch. |
| D | GET A bị unsubscribe; kết quả B được nhận; không dùng kết quả A cũ. |
| E | Không có mutation âm thầm qua object reference; update bất biến. |
| F | Logout hủy nguồn cũ, reset state và cache riêng; dữ liệu user A không tái xuất hiện khi user B đọc. |

**Bài tập mở rộng:** viết một `ProjectReadPort` chỉ chứa `visibleCount` và `loadStatus` cho badge; một `ProjectFilterCommands` chỉ chứa `setQuery`, `setActiveOnly` và `resetView` cho bộ lọc. Kiểm tra bằng TypeScript rằng badge không gọi được `reload` và form không gọi được `patchState` theo hợp đồng.

## 30. Checklist review quyền đọc và quyền ghi

1. **Có một state source:** `projects`, `query`, `activeOnly`, `selectedId`, `loadStatus` và `error` sống trong Store; không có bản sao writable song song không có owner.
2. **Chỉ công khai Signal đọc:** `withState` và `withComputed` để consumer quan sát; không expose WritableSignal hoặc hàm patch tổng quát.
3. **Method có tên nghiệp vụ:** `setQuery`, `selectProject`, `resetView`, `reload` mô tả hành động hợp lệ.
4. **Validation nằm trong Store:** không nhận ID ngoài tập visible, không chọn khi chưa ready, chuẩn hóa query và bỏ no-op.
5. **Một method chỉ ghi field liên quan:** đổi query không sửa projects; reset view không xóa danh sách.
6. **Dữ liệu dẫn xuất là computed:** không lưu `visibleProjects`/`visibleCount` dưới dạng state có thể ghi.
7. **Immutability:** state arrays và fields readonly; copy ở API boundary; không mutate object đang được Signal trả ra.
8. **Không tắt protected state vì tiện:** nếu cấu hình có `protectedState`, giữ chính sách giới hạn write và kiểm tra tài liệu phiên bản thực tế.
9. **DI đúng phạm vi:** component/route khi state cục bộ; root chỉ khi có owner dùng chung và session invalidation.
10. **Ports đúng nhu cầu:** badge có read port, form có command port, dùng `useExisting` khi cần cùng instance.
11. **Không nhầm typing với bảo mật:** InjectionToken và readonly hỗ trợ kiến trúc; quyền đọc dữ liệu thật ở backend.
12. **rxMethod có lifecycle:** hủy pending GET khi reload mới tới; dọn subscription khi Store bị destroy.
13. **Bắt lỗi trong inner:** một GET lỗi không làm mất khả năng reload sau đó.
14. **Trạng thái loading/ready/failed có ý nghĩa:** không dùng `ready([])` giả trước response; UI không trình bày cache cũ là dữ liệu vừa được tải.
15. **Root Store có chính sách logout:** hủy request, clear state/cache/private form; generation khi có nhiều producer.
16. **HTTP client không xác thực JSON runtime:** validate API response nếu vùng dữ liệu không đáng tin.
17. **Không lộ secret:** token, cookie phiên, mật khẩu và dữ liệu riêng không đưa vào state/log tùy tiện.
18. **Kiểm thử rule và method:** cả trường hợp hợp lệ lẫn ID sai/ẩn/đang loading/no-op.
19. **Kiểm thử HTTP:** đếm request, cancellation, lỗi rồi reload, không phát GET vì reset.
20. **Kiểm thử DOM và DI:** input draft, selection, badge/read port, không vô tình tạo hai Store.
21. **Kiểm thử compile-time:** `Signal<T>` không có `set`, read port không có command; không dùng `any` để “pass”.
22. **Kiểm tra version:** imports `@ngrx/signals`, `@ngrx/signals/rxjs-interop` và semantics `rxMethod`/state protection theo NgRx thực tế của dự án.

## 31. Tổng kết

**Công khai dữ liệu đọc đồng thời giới hạn quyền cập nhật** là một nguyên tắc thiết kế API cho state, không phải mẹo syntax:

- `withState` cho consumer những Signal phản ánh state hiện hành; `withComputed` cung cấp dữ liệu dẫn xuất như danh sách lọc, bộ đếm và mục đang chọn.
- `withMethods` định nghĩa **những command hợp lệ duy nhất** được phép gọi `patchState`. Mỗi command có validation, scope field và xử lý no-op rõ ràng.
- `readonly` và protected state hạn chế cách viết ở compile-time/API, nhưng object JavaScript lồng nhau vẫn cần cập nhật bất biến. Không nhầm “read-only interface” với “bí mật được bảo vệ”.
- `rxMethod` giữ quyền xử lý HTTP trong Store: command reload, trạng thái loading, success/failure và `switchMap` hủy request cũ có cùng owner.
- Component với `OnPush` chỉ đọc Signal và phát intent qua method, không tự gọi API rồi sửa dữ liệu nguồn.
- Khi nhiều consumer có nhu cầu khác nhau, có thể công khai **read port** và **command port** qua Angular DI để giảm coupling, dùng `useExisting` giữ chung instance Store.
- Provider scope quyết định dữ liệu sống bao lâu và ai chia sẻ nó. Store cấp root phải có session invalidation; reset trong RAM không tự làm sạch mọi cache hoặc bảo đảm server rollback.
- Test phải chứng minh **cả quyền được làm và hành động không được làm**: ID sai bị bỏ, no-op không sửa dữ liệu, consumer không có API ghi, request lỗi thời bị hủy và state dẫn xuất luôn nhất quán.

### Tài liệu tham khảo chính thức để đối chiếu phiên bản

- [NgRx Signals — SignalStore và các thành phần](https://ngrx.io/guide/signals/signal-store).
- [NgRx Signals — State management](https://ngrx.io/guide/signals).
- [NgRx Signals API](https://ngrx.io/api/signals).
- [NgRx Signals RxJS interop — rxMethod](https://ngrx.io/guide/signals/rxjs-integration).
- [Angular Signals](https://angular.dev/guide/signals).
- [Angular Dependency Injection — providers](https://angular.dev/guide/di/dependency-injection-providers).
- [Angular HTTP Testing](https://angular.dev/guide/http/testing).
- [RxJS — higher-order Observables và cancellation](https://rxjs.dev/guide/observable).

**Nguyên tắc cuối:** **bất kỳ consumer nào cũng có thể đọc đúng phần state cần thiết, nhưng chỉ những command được định nghĩa trong Store mới được phép tạo transition hợp lệ**. Nếu quyền ghi, phạm vi state và vòng đời request đều có chủ sở hữu rõ ràng, Angular Signals và NgRx SignalStore sẽ giúp giao diện phản ứng nhất quán mà không mở đường cho các cập nhật tùy tiện.
