# Tách state giao diện tạm thời khỏi dữ liệu cần đồng bộ máy chủ

Trong một trang Angular quản lý công việc, người dùng có thể mở một hàng, gõ từ khóa tìm kiếm, chuyển tab, mở hộp thoại chỉnh sửa và bấm lưu. Những hành động đó có vẻ đều là “thay đổi state”, nhưng **không phải tất cả đều là thay đổi dữ liệu trên máy chủ**. Khi người dùng chỉ mở một accordion, ứng dụng không cần gửi `PATCH /tasks/:id`. Khi họ sửa tiêu đề trong ô nhập nhưng chưa bấm “Lưu”, bản ghi đã được máy chủ xác nhận cũng không nên bị thay ngay.

Nếu đặt trạng thái đóng/mở, bản nháp đang gõ, dữ liệu HTTP và dữ liệu dùng chung của nhiều màn hình vào một đối tượng writable duy nhất, ứng dụng dễ gặp các lỗi: gửi API không cần thiết, bản nháp ghi đè dữ liệu thật, kết quả từ request cũ làm màn hình đổi ngược, mất chỉnh sửa khi refresh, hoặc giao diện người B vẫn nhìn thấy dữ liệu người A sau khi A đăng xuất.

Bài thuộc chương **Trạng thái cục bộ** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**. Mô-đun hướng đến việc tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ với bất đồng bộ, kiểm soát đăng ký, hủy request cũ và kiểm thử các chuyển đổi trạng thái. Trọng tâm của bài là **“Tách state giao diện tạm thời khỏi dữ liệu cần đồng bộ máy chủ”** — xác định nơi sở hữu mỗi giá trị, vòng đời của nó, ai được quyền ghi và thời điểm cần giao tiếp với backend.

**Nguyên tắc xuyên suốt:** *UI state là ý định hoặc trạng thái hiển thị tạm thời của một consumer; server state là dữ liệu được backend xác nhận; bản nháp chỉnh sửa là một đề xuất thay đổi, không phải bản ghi chính thức.* Khi ba lớp này tách rõ, luồng dữ liệu dễ kiểm thử và hạn chế việc đồng bộ hai bản sao writable không có chủ sở hữu rõ ràng.

Sau bài này, bạn sẽ có thể:

- Phân loại trạng thái theo **owner**, **vòng đời**, **độ bền** và **nguồn chân lý**.
- Phân biệt bộ lọc, hàng mở rộng, lựa chọn tạm, bản nháp biểu mẫu với dữ liệu API cần lưu.
- Dùng `signal` và `computed` cho state giao diện mà không phát HTTP mỗi lần thay đổi nhỏ.
- Dùng `HttpClient`, RxJS và `toSignal` cho state server, hủy GET lỗi thời bằng `switchMap`.
- Tổ chức quy trình **mở bản nháp → chỉnh sửa → lưu → nhận xác nhận → làm mới dữ liệu**.
- Xử lý thao tác ghi thất bại, request trả muộn và xung đột phiên bản.
- Cân nhắc khi nào cần URL query state, NgRx Store/SignalStore, cache theo phiên hoặc optimistic update.
- Kiểm thử việc state UI không gây mutation server ngoài ý muốn và việc đổi trang/đăng xuất không giữ dữ liệu sai.

## 1. Bốn loại state thường xuất hiện trên cùng một màn hình

Một trang danh sách đơn hàng có thể chứa đồng thời bốn nhóm:

| Loại state | Ví dụ | Nguồn chân lý | Ai thường được ghi? | Có cần lưu máy chủ? |
|---|---|---|---|---|
| **UI tạm thời** (*ephemeral UI*) | Accordion đang mở, menu, modal, hover, tab chưa cần deep link | Component hoặc view | Event handler của component | Thường không |
| **Ý định xem dữ liệu** (*view/query intent*) | Từ khóa, bộ lọc, trang, kiểu sắp xếp | Người dùng/URL khi có deep link | Component hoặc router | Không nhất thiết; có thể ảnh hưởng GET |
| **Bản nháp chỉnh sửa** (*draft*) | Tiêu đề đang gõ, checkbox chưa xác nhận, nội dung form chưa lưu | Phiên chỉnh sửa cục bộ | Form hoặc writable Signal của editor | **Chỉ khi Save/command hợp lệ** |
| **Dữ liệu backend** (*server state*) | Đơn hàng, tồn kho, giá được duyệt, quyền truy cập, trạng thái thanh toán | Server/API và state cache đã được xác nhận | Backend thông qua command và phản hồi | Có |

Ví dụ trang nhiệm vụ:

~~~text
Server:  task #17 = { title: "Soạn báo cáo", done: false, version: 4 }
UI:      expandedTaskId = "17"
Query:   onlyOpen = true
Draft:   editingTaskId = "17", draftTitle = "Soạn báo cáo tháng 6"

Người dùng mở hàng / bật bộ lọc: không có PATCH.
Người dùng gõ bản nháp: không có PATCH.
Người dùng bấm Lưu: mới gửi command đến API.
Server xác nhận: mới cập nhật nguồn dữ liệu đã được xác nhận.
~~~

**Không phải mọi state cục bộ đều là UI tạm thời.** Một giỏ hàng khách chưa đăng nhập có thể chỉ tồn tại trong browser nhưng vẫn có ý nghĩa lâu dài. Ngược lại, dữ liệu HTTP được cache trong bộ nhớ component vẫn là **server state**, vì nguồn chân lý nằm ở backend. Phân loại theo **ý nghĩa và quyền sở hữu**, không chỉ theo nơi object được lưu.

### Cần phân biệt thứ gì được coi là “đã lưu”

| Thời điểm | Tiêu đề bản nháp | Tiêu đề server | Có được báo “Đã lưu”? |
|---|---|---|---|
| Mở editor | Bản sao từ server | Giá trị đã tải | Không phải một lần lưu mới |
| Người dùng đang gõ | Có thể khác server | Chưa đổi | **Không** |
| Vừa bấm Save, request pending | Giá trị người dùng muốn lưu | Chưa có xác nhận mới | **Không** |
| Server trả success hợp lệ | Có thể đóng editor | Dữ liệu canonical được refresh hoặc cập nhật có kiểm tra | Có, theo hợp đồng API |
| Server trả 409/lỗi | Giữ bản nháp để sửa | Vẫn theo giá trị server đã xác nhận | Không; phải báo lỗi/xung đột |

Mẫu này loại bỏ một nhóm lỗi rất nguy hiểm: ghi thẳng từng ký tự nhập vào object server đang hiển thị rồi quên điều kiện xác nhận.

## 2. Ba câu hỏi để chọn nơi giữ state

Hãy xác định cho mỗi trường:

1. **Ai là nguồn chân lý?** Người dùng vừa thao tác, Router URL, hay backend? Nếu có hai nơi đều được phép chỉnh cùng một sự thật thì phải định nghĩa rõ quy trình giải quyết xung đột.
2. **Ai cần đọc và trong bao lâu?** Chỉ một modal, cả route, các route khác, toàn ứng dụng, hay sau khi refresh browser?
3. **Thay đổi này có cần tạo side effect?** Mở menu chỉ đổi hiển thị; lưu bản ghi mới yêu cầu HTTP; gõ vào ô tìm kiếm có thể dẫn đến GET sau debounce nhưng không phải mutation.

~~~mermaid
flowchart TD
    A["Một giá trị mới cần quản lý"] --> B{"Server có phải nguồn chân lý?"}
    B -->|"Có"| C["Server state / API cache"]
    C --> D["Đọc qua HTTP/RxJS/Resource/Store"]
    D --> E["Gửi mutation bằng command rõ ràng"]
    B -->|"Không"| F{"Người dùng đang soạn bản nháp?"}
    F -->|"Có"| G["FormControl hoặc draft Signal"]
    G --> H["Chỉ commit tại Save/Submit"]
    F -->|"Không"| I{"Cần URL/deep link hay chia sẻ liên trang?"}
    I -->|"Có"| J["Router query/Store theo owner phù hợp"]
    I -->|"Không"| K["Local component Signal"]
    C --> L["View model = computed / selector"]
    G --> L
    J --> L
    K --> L
~~~

**Một ngoại lệ quan trọng:** giá trị do người dùng nhập có thể trực tiếp là dữ liệu đã lưu nếu sản phẩm quy định *auto-save*. Khi đó đây vẫn là **mutation server**, cần debounce/queue, trạng thái save, xử lý lỗi và xung đột. Không thể dùng mỗi `effect(() => http.patch(...))` mà bỏ qua semantics của lưu dữ liệu.

### Ma trận nhanh: nên dùng công cụ nào?

| Nhu cầu | Mẫu phổ biến trong Angular | Lưu ý |
|---|---|---|
| Đóng/mở menu | `signal(false)` | Owner là component/menu |
| Danh sách lọc từ dữ liệu đã tải | `computed(() => filter(items(), query()))` | Không sao chép vào writable thứ hai |
| Bản nháp form | `FormControl`/`FormGroup` hoặc `signal<Draft>` | Chỉ gửi mutation khi có hành động rõ |
| Tìm kiếm server | `HttpClient` + RxJS `debounceTime`/`switchMap` + `toSignal` | GET có state loading/error |
| Dữ liệu dùng chung nhiều route | Service owner hoặc NgRx Store/SignalStore | Không đồng nghĩa phải đưa UI modal toàn cục lên Store |
| Bộ lọc cần link chia sẻ | Router query params | URL là nguồn đáng cân nhắc; cần parse/validate |
| Trạng thái giữ qua reload | Storage/URL/backend theo nghiệp vụ | Có chính sách privacy/retention |
| Lưu thay đổi | Command/Effect/service gọi POST/PATCH | Cần response/rollback/conflict handling |

## 3. Phản ví dụ: trộn UI toggle với object server và lưu quá sớm

Giả sử API trả object `Task`, lập trình viên thêm field `isExpanded` vào cùng object, rồi gọi hàm `saveTask` mỗi khi object thay đổi.

~~~typescript
interface Task {
  id: string;
  title: string;
  done: boolean;
}

// PHẢN VÍ DỤ: trộn API DTO và trạng thái hiển thị.
interface MixedTask extends Task {
  isExpanded: boolean;
  draftTitle: string;
}

const tasks = signal<MixedTask[]>([]);

function toggleExpanded(id: string): void {
  tasks.update((current) =>
    current.map((task) =>
      task.id === id
        ? { ...task, isExpanded: !task.isExpanded }
        : task
    )
  );

  // Sai ý định: chỉ mở giao diện cũng kích hoạt lưu backend.
  saveEverythingToServer(tasks());
}
~~~

Sai ở ít nhất bốn điểm:

- `isExpanded` là trạng thái **hiển thị**, không thuộc DTO backend; gửi nó sang server làm lẫn hợp đồng API.
- `draftTitle` là **nội dung chưa xác nhận**; đưa vào object đã lưu khiến user hoặc component khác tưởng dữ liệu chính thức đã đổi.
- Một thao tác giao diện phát lệnh ghi, làm tăng network traffic và nguy cơ ghi dữ liệu không mong muốn.
- Khi GET refresh thay mảng từ server, hai field UI có thể biến mất hoặc gây code đồng bộ phức tạp.

Một anti-pattern khác:

~~~typescript
// PHẢN VÍ DỤ mang tính kiến trúc:
effect(() => {
  // Khi bất kỳ field phụ thuộc trong tasks() đổi,
  // tự động PATCH toàn bộ dữ liệu đến server.
  http.patch('/api/tasks', tasks()).subscribe();
});
~~~

Effect có thể chạy lại do thay đổi không liên quan, tạo nhiều subscription, request chồng nhau và vòng phản hồi nếu response lại cập nhật `tasks`. Nếu muốn auto-save thật, phải thiết kế **command và chính sách concurrency có chủ đích**, không sao chép một lệnh PATCH vào effect chung của mọi state.

### Cấu trúc tối thiểu đúng hướng

~~~typescript
interface Task {
  readonly id: string;
  readonly title: string;
  readonly done: boolean;
}

const serverTasks = signal<readonly Task[]>([]);

// State hiển thị không nằm trong Task DTO:
const expandedId = signal<string | null>(null);
const onlyIncomplete = signal(false);

// State bản nháp chỉ tồn tại khi chỉnh sửa:
const editingId = signal<string | null>(null);
const draftTitle = signal('');

// Không có serverTasks.set(...) chỉ vì mở một hàng:
function toggleExpanded(id: string): void {
  expandedId.update((current) => current === id ? null : id);
}
~~~

Đoạn code chỉ minh họa cách phân chia. Với dữ liệu thật chưa tải, `serverTasks = signal([])` có thể nhầm “chưa tải” với “đã tải mảng rỗng”; ở ví dụ hoàn chỉnh ta sẽ dùng union state để biểu diễn `idle/loading/ready/error`.

## 4. Vòng đời và phạm vi: local không có nghĩa là vĩnh viễn

Cùng một field `selectedId` có thể thuộc nhiều phạm vi khác nhau tùy tính năng:

| Phạm vi | Ví dụ | Khi nào nên reset? |
|---|---|---|
| Một tooltip/popover | `isOpen`, hover index | Khi tooltip đóng hoặc view bị hủy |
| Một component/card | `expanded`, lỗi validation cục bộ | Khi card/component bị hủy |
| Một route | Bộ lọc, hàng chọn, tab riêng màn hình | Khi route bị thay hoặc khi tham số route/owner đổi |
| Một wizard | Bản nháp qua nhiều bước | Khi kết thúc/hủy wizard; cần scope owner của wizard |
| Nhiều route dùng chung | Giỏ hàng, quyền truy cập hiện hành | Theo service/Store owner và sự kiện nghiệp vụ |
| Browser/tab | Cấu hình công khai muốn giữ qua reload | Khi chính sách persistence/TTL yêu cầu |
| Server | Bản ghi nghiệp vụ, quyền, tồn kho | Khi backend xác nhận mutation |

Với Angular, đưa service vào `providers` của component giúp tạo instance state riêng theo component:

~~~typescript
import {
  Component,
  Injectable,
  inject,
  signal,
} from '@angular/core';

@Injectable()
export class DrawerUiState {
  readonly open = signal(false);

  toggle(): void {
    this.open.update((value) => !value);
  }
}

@Component({
  selector: 'app-local-drawer',
  standalone: true,
  providers: [DrawerUiState], // Không dùng singleton root.
  template: `
    <button type="button" (click)="drawer.toggle()">
      Đóng/mở
    </button>

    @if (drawer.open()) {
      <aside>Bảng điều khiển</aside>
    }
  `,
})
export class LocalDrawerComponent {
  readonly drawer = inject(DrawerUiState);
}
~~~

Nếu `DrawerUiState` được đăng ký `providedIn: 'root'`, một tab bật ở màn hình trước có thể vẫn mở khi người dùng đến màn hình khác. Điều đó có thể đúng cho sidebar toàn ứng dụng, nhưng sai với modal của một route. **Chọn scope theo vòng đời mong muốn**, không mặc định mọi state đều ở root vì “dễ inject”.

### DestroyRef và tự dọn tài nguyên

Khi chỉ có `signal(false)`, không cần tự `unsubscribe` để đọc Signal. Nhưng nếu component còn tạo `setInterval`, listener ngoài Angular, WebSocket hoặc subscription RxJS, những tài nguyên đó phải được dọn theo owner. Các lựa chọn như `DestroyRef.onDestroy`, `takeUntilDestroyed`, `AsyncPipe` hoặc `toSignal` giúp tách vòng đời consumer khỏi nguồn toàn ứng dụng.

Một `RootService` có `takeUntilDestroyed` vẫn gắn với **DestroyRef của root**, không phải mỗi route consumer. Nếu cần subscription riêng cho route, hãy gắn teardown với route/component hoặc dùng `AsyncPipe` trong view.

## 5. Source state và derived state: đừng tạo thêm writable để đồng bộ

Giả sử server trả 50 nhiệm vụ. Người dùng chọn bộ lọc “chưa xong” và nhập từ khóa. Danh sách đang hiển thị được **tính** từ danh sách đã tải và hai ý định UI, không cần một writable `filteredTasks` tự đồng bộ mỗi lần đầu vào thay đổi.

~~~typescript
import { computed, signal } from '@angular/core';

interface Task {
  readonly id: string;
  readonly title: string;
  readonly done: boolean;
}

const tasks = signal<readonly Task[]>([
  { id: '1', title: 'Báo cáo tháng', done: false },
  { id: '2', title: 'Chốt hợp đồng', done: true },
]);

const keyword = signal('');
const onlyOpen = signal(false);

const visible = computed(() => {
  const search = keyword().trim().toLowerCase();

  return tasks().filter((task) =>
    task.title.toLowerCase().includes(search)
    && (!onlyOpen() || !task.done)
  );
});

const visibleCount = computed(() => visible().length);

onlyOpen.set(true);
console.log(visible().map((task) => task.id)); // ['1'].

keyword.set('hợp đồng');
console.log(visibleCount()); // 0.
~~~

Không có `visible.set(...)`. Nếu server dữ liệu mới về, `tasks.set(newTasks)` là đủ để `visible` cập nhật khi được đọc; nếu keyword đổi, kết quả cũng tính theo keyword mới nhất.

### Phân biệt dữ liệu server đã lọc với lọc cục bộ

- **Lọc cục bộ:** chỉ xử lý danh sách đã tải trong memory. Phù hợp tập dữ liệu nhỏ và API trả **toàn bộ tập cần hiển thị**.
- **Lọc ở backend:** tham số `query`/`page` nằm trong GET; kết quả chỉ đại diện cho **một phần** dữ liệu. Thay query tạo request mới, phải quản lý loading/cancel.
- **Kết hợp:** backend trả một trang; UI có thể tiếp tục lọc trong trang ấy, nhưng **không được nói tổng số kết quả toàn hệ thống bằng `visible().length`** nếu dữ liệu đã phân trang trên server.

Đây là khác biệt lớn giữa một thao tác chỉ thay presentation và thao tác làm phát sinh GET. **GET đọc dữ liệu không phải PATCH/POST ghi nghiệp vụ.**

## 6. Ví dụ Angular: tổ chức một trang công việc với ba lớp state

Xây dựng trang độc lập có các khả năng:

1. Chọn dự án, GET danh sách nhiệm vụ bằng `HttpClient`.
2. Lọc từ khóa, bật “chỉ chưa hoàn thành”, mở rộng hàng — **chỉ thay state giao diện**.
3. Mở editor tiêu đề — tạo **bản nháp** từ bản ghi đã tải.
4. Bấm Save — gửi **PATCH rõ ràng**, chờ server xác nhận rồi tải lại danh sách.
5. Chuyển dự án khi GET cũ còn chờ — bỏ theo dõi request cũ bằng `switchMap`.
6. Rời component — subscription GET và PATCH của component được teardown theo vòng đời.

Giả định API demo:

- `GET /api/projects/:projectId/tasks` trả `Task[]`.
- `PATCH /api/projects/:projectId/tasks/:taskId` nhận `{title, expectedVersion}`; server kiểm tra version và trả Task đã lưu, hoặc HTTP 409 nếu xung đột.
- Backend chịu trách nhiệm xác thực, phân quyền và thay đổi bản ghi; phía client chỉ biểu diễn intent và kết quả.

### Kiểu dữ liệu và các trạng thái

~~~typescript
interface Task {
  readonly id: string;
  readonly projectId: string;
  readonly title: string;
  readonly done: boolean;
  readonly version: number;
}

type TasksState =
  | { status: 'idle' }
  | { status: 'loading'; projectId: string }
  | { status: 'ready'; projectId: string; items: readonly Task[] }
  | { status: 'error'; projectId: string; message: string };

type SaveState =
  | { status: 'idle' }
  | { status: 'saving' }
  | { status: 'error'; message: string };
~~~

Không có `isExpanded` hay `draftTitle` trong `Task` vì server không sở hữu hai trường đó. Có `TasksState` để phân biệt request chưa bắt đầu với mảng rỗng **đã được xác nhận**.

### Component hoàn chỉnh (standalone, OnPush)

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  inject,
  signal,
} from '@angular/core';
import {
  HttpClient,
  HttpErrorResponse,
} from '@angular/common/http';
import {
  takeUntilDestroyed,
  toObservable,
  toSignal,
} from '@angular/core/rxjs-interop';
import {
  catchError,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

interface Task {
  readonly id: string;
  readonly projectId: string;
  readonly title: string;
  readonly done: boolean;
  readonly version: number;
}

type TasksState =
  | { status: 'idle' }
  | { status: 'loading'; projectId: string }
  | { status: 'ready'; projectId: string; items: readonly Task[] }
  | { status: 'error'; projectId: string; message: string };

type SaveState =
  | { status: 'idle' }
  | { status: 'saving' }
  | { status: 'error'; message: string };

@Component({
  selector: 'app-project-tasks',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <nav aria-label="Dự án">
      <button type="button" (click)="changeProject('alpha')">
        Dự án Alpha
      </button>
      <button type="button" (click)="changeProject('beta')">
        Dự án Beta
      </button>
    </nav>

    <label for="task-query">Tìm trong danh sách đã tải</label>
    <input
      id="task-query"
      type="search"
      [value]="searchText()"
      (input)="onSearchInput($event)"
    />

    <label>
      <input
        type="checkbox"
        [checked]="onlyOpen()"
        (change)="toggleOnlyOpen()"
      />
      Chỉ nhiệm vụ chưa hoàn thành
    </label>

    @if (displayState(); as vm) {
      @switch (vm.status) {
        @case ('idle') {
          <p>Chưa bắt đầu tải danh sách.</p>
        }
        @case ('loading') {
          <p role="status">Đang tải dự án {{ vm.projectId }}...</p>
        }
        @case ('error') {
          <p role="alert">{{ vm.message }}</p>
          <button type="button" (click)="refresh()">Thử lại</button>
        }
        @case ('ready') {
          <p>Đã tải {{ vm.items.length }} nhiệm vụ.</p>

          <ul>
            @for (task of visibleTasks(); track task.id) {
              <li>
                <button
                  type="button"
                  (click)="toggleExpanded(task.id)"
                >
                  {{ expandedId() === task.id ? 'Thu gọn' : 'Mở' }}
                </button>
                {{ task.title }}

                @if (expandedId() === task.id) {
                  <small>Mã: {{ task.id }}; phiên bản: {{ task.version }}</small>
                }

                <button type="button" (click)="beginEdit(task)">
                  Đổi tiêu đề
                </button>
              </li>
            } @empty {
              <li>Không có nhiệm vụ khớp bộ lọc.</li>
            }
          </ul>
        }
      }
    }

    @if (editingId() !== null) {
      <section aria-label="Chỉnh sửa tiêu đề">
        <label for="draft-title">Tiêu đề mới</label>
        <input
          id="draft-title"
          [value]="draftTitle()"
          (input)="onDraftInput($event)"
        />

        <button
          type="button"
          [disabled]="saveState().status === 'saving'"
          (click)="saveTitle()"
        >
          Lưu
        </button>

        <button
          type="button"
          [disabled]="saveState().status === 'saving'"
          (click)="cancelEdit()"
        >
          Hủy sửa
        </button>

        @if (saveState(); as save) {
          @if (save.status === 'saving') {
            <p role="status">Đang lưu...</p>
          } @else if (save.status === 'error') {
            <p role="alert">{{ save.message }}</p>
          }
        }
      </section>
    }
  `,
})
export class ProjectTasksComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);
  // Định danh đời editor: chặn callback của lượt chỉnh sửa cũ.
  private editorEpoch = 0;

  // 1. Ý định chọn phạm vi dữ liệu từ server.
  readonly projectId = signal('alpha');
  private readonly refreshVersion = signal(0);

  // 2. UI state: không nằm trong Task DTO.
  readonly searchText = signal('');
  readonly onlyOpen = signal(false);
  readonly expandedId = signal<string | null>(null);

  // 3. Bản nháp: chỉ dùng cho editor.
  readonly editingId = signal<string | null>(null);
  readonly draftTitle = signal('');
  readonly saveState = signal<SaveState>({ status: 'idle' });

  // 4. Tham số GET được suy ra, không đồng bộ bằng effect.
  private readonly requestParams = computed(() => ({
    projectId: this.projectId(),
    refreshVersion: this.refreshVersion(),
  }));

  // 5. Server state: chỉ HTTP response được xác nhận mới là ready.
  private readonly fetchedState = toSignal(
    toObservable(this.requestParams).pipe(
      switchMap(({ projectId }) =>
        this.http.get<Task[]>(
          '/api/projects/' + encodeURIComponent(projectId) + '/tasks'
        ).pipe(
          map((items): TasksState => ({
            status: 'ready',
            projectId,
            items,
          })),
          startWith<TasksState>({ status: 'loading', projectId }),
          catchError(() =>
            of<TasksState>({
              status: 'error',
              projectId,
              message: 'Không tải được danh sách.',
            })
          )
        )
      )
    ),
    { initialValue: { status: 'idle' } as TasksState }
  );

  // 6. Không hiển thị dữ liệu dự án cũ khi projectId vừa đổi
  //    nhưng Observable chưa phát state mới.
  readonly displayState = computed<TasksState>(() => {
    const state = this.fetchedState();
    const currentProject = this.projectId();

    if (state.status === 'idle') {
      return state;
    }

    return state.projectId === currentProject
      ? state
      : { status: 'loading', projectId: currentProject };
  });

  // 7. Derived UI, không có visibleTasks.set(...).
  readonly visibleTasks = computed(() => {
    const state = this.displayState();

    if (state.status !== 'ready') {
      return [] as readonly Task[];
    }

    const q = this.searchText().trim().toLowerCase();

    return state.items.filter((task) =>
      task.title.toLowerCase().includes(q)
      && (!this.onlyOpen() || !task.done)
    );
  });

  changeProject(nextId: string): void {
    if (nextId === this.projectId()) {
      return;
    }

    // Chuyển owner/phạm vi: dọn UI và draft của dự án trước.
    this.editorEpoch += 1;
    this.expandedId.set(null);
    this.searchText.set('');
    this.onlyOpen.set(false);
    this.editingId.set(null);
    this.draftTitle.set('');
    this.saveState.set({ status: 'idle' });
    this.projectId.set(nextId);
  }

  toggleExpanded(taskId: string): void {
    this.expandedId.update((current) =>
      current === taskId ? null : taskId
    );
    // Không gọi HTTP.
  }

  onSearchInput(event: Event): void {
    this.searchText.set(
      (event.target as HTMLInputElement).value
    );
    // Chỉ lọc danh sách đã tải, không PATCH.
  }

  toggleOnlyOpen(): void {
    this.onlyOpen.update((value) => !value);
  }

  beginEdit(task: Task): void {
    if (this.saveState().status === 'saving'
        || task.projectId !== this.projectId()) {
      return;
    }

    const current = this.displayState();

    if (current.status !== 'ready'
        || !current.items.some((item) => item.id === task.id)) {
      return;
    }

    this.editorEpoch += 1;
    this.editingId.set(task.id);
    this.draftTitle.set(task.title);
    this.saveState.set({ status: 'idle' });
  }

  onDraftInput(event: Event): void {
    this.draftTitle.set(
      (event.target as HTMLInputElement).value
    );
    // Không cập nhật Task đã được server xác nhận.
  }

  cancelEdit(): void {
    if (this.saveState().status === 'saving') {
      return;
    }

    this.editorEpoch += 1;
    this.editingId.set(null);
    this.draftTitle.set('');
    this.saveState.set({ status: 'idle' });
  }

  saveTitle(): void {
    if (this.saveState().status === 'saving') {
      return; // Chặn double-submit trong editor này.
    }

    const state = this.displayState();
    const taskId = this.editingId();
    const title = this.draftTitle().trim();
    const projectId = this.projectId();
    const capturedEditorEpoch = this.editorEpoch;

    if (state.status !== 'ready' || taskId === null) {
      return;
    }

    if (title.length === 0) {
      this.saveState.set({
        status: 'error',
        message: 'Tiêu đề không được để trống.',
      });
      return;
    }

    const original = state.items.find(
      (item) => item.id === taskId
    );

    if (!original) {
      return;
    }

    this.saveState.set({ status: 'saving' });

    // Command ghi server với version được GET trước đó xác nhận.
    this.http.patch<Task>(
      '/api/projects/' + encodeURIComponent(projectId)
      + '/tasks/' + encodeURIComponent(taskId),
      {
        title,
        expectedVersion: original.version,
      }
    ).pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe({
      next: () => {
        // Nếu user đã chuyển project/editor, không ghi kết quả
        // của callback cũ vào UI hiện hành.
        if (this.projectId() !== projectId
            || this.editingId() !== taskId
            || this.editorEpoch !== capturedEditorEpoch) {
          return;
        }

        this.editingId.set(null);
        this.draftTitle.set('');
        this.saveState.set({ status: 'idle' });

        // Server là nguồn chân lý: yêu cầu GET lại.
        this.refreshVersion.update((value) => value + 1);
      },
      error: (error: HttpErrorResponse) => {
        if (this.projectId() !== projectId
            || this.editingId() !== taskId
            || this.editorEpoch !== capturedEditorEpoch) {
          return;
        }

        this.saveState.set({
          status: 'error',
          message: error.status === 409
            ? 'Dữ liệu đã được người khác sửa. Hãy tải lại và đối chiếu.'
            : 'Không thể lưu. Bản nháp vẫn được giữ.',
        });
      },
    });
  }

  refresh(): void {
    this.refreshVersion.update((value) => value + 1);
  }
}
~~~

Ứng dụng phải đăng ký `provideHttpClient()` và backend demo có hai endpoint đã nêu. Code dùng Angular standalone component và cú pháp template control flow hiện đại. `HttpClient.get<T>()` cung cấp kiểu ở compile time, không tự validate toàn bộ JSON ở runtime; ứng dụng thật nên xác thực/kiểm tra DTO theo nhu cầu.

### Sơ đồ ba lớp trong component

~~~mermaid
flowchart LR
    PI["projectId, refreshVersion
    Ý định tải"] --> RX["toObservable + switchMap + HttpClient GET"]
    RX --> SS["fetchedState
    Server state (Signal)"]
    SS --> VM["displayState + visibleTasks
    computed"]
    UI["searchText / onlyOpen / expandedId
    UI tạm thời"] --> VM
    VM --> T["Angular template"]

    SS --> ED["beginEdit: tạo draft"]
    DR["editingId / draftTitle
    Bản nháp"] --> CMD["Save command"]
    ED --> DR
    CMD --> HTTP["HttpClient PATCH"]
    HTTP -->|"success"| PI
    HTTP -->|"error"| DR
~~~

Trong sơ đồ, hành động `Save` nối **bản nháp** đến **command PATCH**, nhưng mở rộng hàng, bật checkbox bộ lọc hoặc gõ bản nháp **không có đường trực tiếp đến PATCH**.

## 7. Giải thích các ranh giới dữ liệu trong ví dụ

### 7.1. Local UI không tác động đến nguồn server

`searchText`, `onlyOpen` và `expandedId` được cập nhật bởi event handler. Chúng không xuất hiện trong `requestParams`, vì vậy gõ tìm kiếm cục bộ hoặc mở hàng **không tạo GET mới**, càng không tạo mutation server.

`visibleTasks` là `computed` đọc `displayState` và các bộ lọc; không có `visibleTasks = signal(...)` rồi dùng effect để sao chép kết quả lọc.

**Lưu ý khi API chỉ trả một trang:** ví dụ giả định GET trả danh sách của dự án cần lọc hoàn toàn trong bộ nhớ. Nếu backend phân trang, `visibleTasks` chỉ đại diện trang đã tải; muốn tìm trên toàn bộ dự án cần đưa query vào GET và thiết kế debounce/hủy thích hợp.

### 7.2. Bản nháp không thay Task DTO

`beginEdit(task)` sao chép `task.title` sang `draftTitle`. Khi người dùng sửa ô nhập, chỉ `draftTitle` thay đổi. Nếu hủy sửa, `draftTitle` được xóa; dữ liệu server trong `fetchedState` không đổi.

Điều này có nghĩa khi đang gõ một tiêu đề mới, những nơi khác hiển thị `Task.title` vẫn nhìn thấy giá trị server đã xác nhận. Đó thường là hành vi đúng. Nếu UX muốn preview tạm, có thể tạo `computed` kết hợp bản nháp vào **view model của editor** mà vẫn không ghi nó trở lại Task canonical.

### 7.3. Server state đến từ GET, không phải từ toggle

GET trả `Task[]` rồi component đổi sang `{status:'ready', items}`. Nếu API trả mảng rỗng, đó là **đã tải và rỗng**, không phải chưa có dữ liệu; state `loading` được phát riêng khi request đang chờ.

`switchMap` hủy subscription GET cũ khi `projectId` hoặc `refreshVersion` thay đổi và lượt params mới đến pipeline. Điều này giúp giảm khả năng response A cập nhật một màn hình đang xem B. Việc đọc `projectId` trong `displayState` còn bảo vệ một khoảng ngắn trước khi Observable đã phát trạng thái mới — view không được render dữ liệu dự án cũ theo scope mới.

### 7.4. Lưu là một command, không phải một effect phản ứng với draft

Lời gọi `PATCH` chỉ tồn tại trong `saveTitle()`, được kích hoạt bởi nút “Lưu”. Một request thành công sẽ đóng editor và tăng `refreshVersion` để GET lại dữ liệu canonical. Nếu lỗi, editor vẫn mở và giữ bản nháp.

Trong ví dụ, `expectedVersion` là giả định của **hợp đồng backend**. Nếu server không kiểm tra version hoặc ETag, chỉ gửi con số từ client không tự ngăn mất cập nhật. Phải triển khai optimistic concurrency ở cả API/backend.

### 7.5. Hủy GET và hủy PATCH không có cùng nghĩa nghiệp vụ

GET thay bởi tham số mới có thể được hủy mà không gây thay đổi dữ liệu server. Với PATCH, dù subscription bị `unsubscribe()` khi component hủy, **backend vẫn có thể đã lưu thành công**. Không được tự thông báo “Lưu đã hủy và server không đổi” chỉ vì client ngừng chờ. Với thao tác ghi quan trọng, cần cơ chế truy vấn lại trạng thái, idempotency key hoặc command tracking ở service có vòng đời phù hợp.

Trong ví dụ, khi người dùng chuyển dự án giữa lúc PATCH pending, callback sẽ **không cập nhật editor của dự án mới** nhờ kiểm tra ID dự án/task. Nhưng thao tác lưu cũ vẫn có thể được server xử lý; backend cần bảo đảm phân quyền, version và kết quả nhất quán.

## 8. Tách bản nháp và dữ liệu server khi form có nhiều trường

Với nhiều trường, `FormGroup` là một owner tự nhiên của **bản nháp**. Không nên dùng trực tiếp object `Task` của cache làm dữ liệu mutable hai chiều; hãy khởi tạo/đặt form từ snapshot đã được server xác nhận.

~~~typescript
import {
  FormControl,
  FormGroup,
  Validators,
} from '@angular/forms';

interface Profile {
  readonly displayName: string;
  readonly email: string;
  readonly version: number;
}

const form = new FormGroup({
  displayName: new FormControl('', {
    nonNullable: true,
    validators: [Validators.required],
  }),
  email: new FormControl('', {
    nonNullable: true,
    validators: [Validators.required, Validators.email],
  }),
});

// Được gọi khi mở editor hoặc chủ động bỏ bản nháp:
function openEditor(profile: Profile): void {
  form.reset({
    displayName: profile.displayName,
    email: profile.email,
  });
}

// Chỉ tạo command khi user Submit và form hợp lệ:
function buildSavePayload(expectedVersion: number) {
  if (form.invalid) {
    return null;
  }

  return {
    ...form.getRawValue(),
    expectedVersion,
  };
}
~~~

Ở đây `form` là **bản nháp**, còn `profile` là snapshot đã xác nhận. `form.valueChanges` có thể dùng để kiểm tra dirty state, preview hoặc autosave có chủ đích, nhưng không nên để một effect bất kỳ coi mỗi lần gõ là một PATCH toàn bộ object.

**Bản nháp có cần được cập nhật khi GET refresh?** Không có đáp án duy nhất:

- Nếu form **chưa dirty**, có thể cập nhật từ response mới.
- Nếu form **đã dirty**, ghi đè form bằng response sẽ làm mất nội dung người dùng vừa nhập; nên giữ bản nháp và hiện cảnh báo phiên bản mới.
- Nếu bản ghi bị xóa/không còn quyền xem, cần vô hiệu hóa Save, không cho gửi dữ liệu vào đối tượng không hợp lệ.
- Nếu muốn merge tự động, phải định nghĩa quy tắc theo field và xử lý xung đột, không để hai effect thay nhau ghi form và server state.

Với Reactive Forms, `setValue/patchValue` có thể phát `valueChanges` theo cấu hình; nếu dùng bridge sang Signals, cần thiết kế rõ chiều cập nhật để tránh vòng form → signal → form.

## 9. Chống kết quả trả muộn: tham số GET khác với lượt Save

Có hai loại công việc bất đồng bộ, nên cần hai chiến lược khác nhau:

**GET thay đổi theo dự án:** chọn Alpha rồi Beta trước khi Alpha trả kết quả. Mục tiêu chỉ hiển thị dữ liệu **phạm vi hiện hành**. `switchMap` phù hợp vì khi nguồn phát tham số mới, nó unsubscribe inner GET trước đó.

**PATCH ghi thay đổi:** người dùng bấm “Lưu”, rồi chuyển dự án trước khi response trở lại. Server có thể đã xử lý PATCH. Mục tiêu không phải tuyên bố PATCH chưa từng diễn ra, mà là **không để callback của editor Alpha ghi lên editor Beta**, trong khi vẫn có phương án xác minh kết quả lưu.

~~~text
             GET Alpha (pending) ----X unsubscribe
projectId:  Alpha -----------------> Beta
                                    |
                                    +--> GET Beta --> ready(Beta)

             PATCH Alpha (pending) ------------------> response Alpha
                                                     |
                                                     +--> không ghi vào UI Beta
                                                          (guard project + editor epoch)
~~~

Mã ví dụ đã dùng `editorEpoch` để phân biệt **đời chỉnh sửa**:

~~~typescript
// Mẫu rút gọn từ component ở mục 6.
private editorEpoch = 0;

beginNewEditSession(): void {
  this.editorEpoch += 1;
}

save(): void {
  const capturedEpoch = this.editorEpoch;

  // ... gửi PATCH theo command hiện tại ...
  // Khi callback trả về:
  // if (this.editorEpoch !== capturedEpoch) return;
}
~~~

Đây là một **generation guard**: nếu editor cũ đã đóng, chuyển dự án, hoặc mở phiên chỉnh sửa mới, callback của phiên trước không được can thiệp vào UI hiện tại. `editorEpoch` không phải session token bảo mật; chỉ là định danh đời editor trong một instance component. Với dữ liệu riêng tư, guard cần kiểm tra thêm user/tenant/session epoch nếu các phạm vi đó có thể thay đổi khi component/service còn sống.

### Tại sao không dùng switchMap cho mọi PATCH?

`switchMap` hủy subscription inner cũ khi có emission mới. Với thao tác đọc, đó thường là chính sách hợp lý. Với thao tác **ghi**, hủy subscription trên client không đảm bảo backend chưa ghi; có thể dẫn đến trường hợp người dùng tưởng chỉ thao tác cuối được lưu, trong khi server đã xử lý cả hai.

| Hợp đồng nghiệp vụ | Toán tử/cơ chế có thể phù hợp | Giới hạn |
|---|---|---|
| GET tìm kiếm, chỉ cần kết quả mới nhất | `switchMap` | Hủy subscription không hoàn tác server |
| Ghi tuần tự các thay đổi bắt buộc giữ thứ tự | `concatMap` hoặc command queue | Phải xử lý lỗi, retry/idempotency, giới hạn queue |
| Không nhận thao tác lưu mới khi đang lưu | `exhaustMap` hoặc nút disabled + guard | Phải báo rõ thao tác nào bị bỏ qua |
| Mutation có thể chạy độc lập đồng thời | `mergeMap` với kiểm soát concurrency | Có thể xảy ra race/vi phạm thứ tự theo entity |
| Lưu nháp auto-save | `debounceTime` kết hợp chiến lược ghi rõ ràng | Đòi hỏi quy tắc giải quyết kết quả đến muộn |

**Không chọn toán tử chỉ vì tên của nó.** Phải xác định rõ thao tác ghi có được hủy, xếp hàng, bỏ qua hoặc gửi đồng thời hay không, và backend có hợp đồng tương ứng.

## 10. Khi backend báo 409: bản nháp và dữ liệu canonical phải tách

Giả sử hai nhân viên cùng mở nhiệm vụ T phiên bản 4:

~~~text
Người A xem: title = "Lập kế hoạch", version = 4
Người B xem: title = "Lập kế hoạch", version = 4

B lưu: "Kế hoạch quý 3"
Server: version = 5

A vẫn đang gõ: "Kế hoạch tháng 7"
A gửi PATCH {title: ..., expectedVersion: 4}
Server kiểm tra 4 != 5 -> 409 Conflict
~~~

Cách phản ứng không an toàn là tự động gửi lại PATCH bỏ qua version, hoặc thay object cache bằng bản nháp của A để che lỗi. Cách an toàn hơn:

1. **Giữ bản nháp A** để không làm mất công sức đang nhập.
2. Thông báo rằng bản ghi trên server đã thay đổi.
3. Tải giá trị canonical mới và trình bày sự khác biệt nếu nghiệp vụ cần.
4. Cho người dùng chọn **hủy bản nháp**, **sửa lại trên bản mới** hoặc **xác nhận ghi đè** bằng một command được backend cho phép.
5. Nếu gửi lại, sử dụng **version mới/ETag** hoặc quy tắc merge có chủ đích.

~~~typescript
type SaveState =
  | { status: 'idle' }
  | { status: 'saving' }
  | { status: 'saved' }
  | {
      status: 'conflict';
      message: string;
      serverVersion: number | null;
    }
  | { status: 'error'; message: string };

// Gợi ý mô hình rõ hơn khi editor cần UX giải quyết conflict.
// Không dùng chỉ một cờ boolean isSaving và xóa draft khi 409.
~~~

Bài ví dụ ở mục 6 dùng `SaveState` tối giản với error message; trong sản phẩm thực, một nhánh `conflict` riêng có thể thuận tiện nếu cần UI merge.

### HTTP status không thay thế hợp đồng ứng dụng

Không phải backend nào cũng trả 409; có hệ thống dùng `412 Precondition Failed` cùng `If-Match`/ETag. Điều quan trọng là **cả client và backend thống nhất giao thức kiểm soát cạnh tranh**. Chỉ lưu `version` trong JSON của client mà backend không kiểm tra thì không ngăn lost update.

**Server state là nguồn chân lý không có nghĩa phải bỏ mọi thay đổi local khi server cập nhật.** Chính vì có bản nháp riêng, ứng dụng có thể giữ ý định người dùng để giải quyết xung đột mà không làm nhiễm dữ liệu đã được xác nhận.

## 11. Optimistic UI: cho phép phản hồi nhanh nhưng phải có ranh giới

Có tình huống người dùng mong đợi giao diện cập nhật **trước** khi server trả lời, ví dụ đánh dấu nhiệm vụ hoàn thành hoặc nhấn thích. Đó là **optimistic update**, không phải lý do để trộn tất cả state UI và server vào một writable.

So sánh:

| Cách hiển thị | Khi bấm thay đổi | Khi server báo thành công | Khi server báo lỗi |
|---|---|---|---|
| **Pessimistic** | Hiện saving, giữ dữ liệu canonical cũ | Refresh hoặc áp response đã xác minh | Giữ bản nháp, hiện lỗi |
| **Optimistic** | Hiển thị một **lớp dự đoán** trên dữ liệu canonical | Gỡ pending và chấp nhận kết quả server | Rollback/reconcile dự đoán, báo lỗi |

Một mô hình tách lớp optimistic:

~~~typescript
import { computed, signal } from '@angular/core';

interface Task {
  readonly id: string;
  readonly done: boolean;
  readonly version: number;
}

// Được cập nhật khi GET/response đã được xác nhận.
const confirmed = signal<readonly Task[]>([
  { id: 't1', done: false, version: 3 },
]);

// Chỉ lưu các thay đổi đang chờ xác nhận.
const optimisticDone = signal<
  Readonly<Record<string, boolean>>
>({});

const displayed = computed(() =>
  confirmed().map((task) => {
    const predicted = optimisticDone()[task.id];

    return predicted === undefined
      ? task
      : { ...task, done: predicted };
  })
);

function predictDone(taskId: string, done: boolean): void {
  optimisticDone.update((previous) => ({
    ...previous,
    [taskId]: done,
  }));
}

function clearPrediction(taskId: string): void {
  optimisticDone.update((previous) => {
    const next = { ...previous };
    delete next[taskId];
    return next;
  });
}
~~~

Ở đây, `confirmed` và `optimisticDone` có **ý nghĩa khác nhau**: một là snapshot đã được xác nhận, một là dự đoán tạm thời đang chờ. `displayed` là kết quả suy ra để render. Khi request thành công, cập nhật nguồn canonical theo response hoặc refetch, **sau đó** mới gỡ dự đoán để không bị flicker; khi lỗi, gỡ dự đoán và báo trạng thái thất bại.

Đoạn code là mô hình dữ liệu, chưa thực hiện HTTP. Ứng dụng thật cần:

- Gắn mỗi dự đoán với `requestId`, `entityId` và nếu cần `expectedVersion`.
- Không để **rollback của request cũ** gỡ mất dự đoán mới hơn trên cùng entity.
- Xác định điều gì xảy ra khi người dùng bấm liên tục, offline, retry hoặc server từ chối vì hết quyền.
- Không optimistic hóa những nghiệp vụ cần xác nhận mạnh như chuyển tiền mà chưa có hợp đồng xử lý bất nhất rõ ràng.

**Quan trọng:** optimistic state là **lớp hiển thị tạm**, không được báo “đã lưu thành công” trước khi API thực sự xác nhận nếu UI không phân biệt “đang đồng bộ”.

## 12. Khi nào đưa bộ lọc/tab vào URL thay vì chỉ local Signal?

Một bộ lọc thường là ý định UI tạm. Nhưng nếu sản phẩm cần **chia sẻ đường dẫn**, **quay lại trang bằng nút Back** hoặc **khôi phục màn hình sau refresh**, thì Router URL có thể là nơi sở hữu thích hợp hơn.

Ví dụ:

~~~text
/tasks?status=open&q=angular&page=2
~~~

Trong trường hợp này, `status`, `q` và `page` có thể được parse từ `ActivatedRoute.queryParamMap`, chuẩn hóa/validate và dùng để tính GET hoặc filter. Nút đổi bộ lọc điều hướng bằng `Router.navigate(..., { queryParams: ... })` thay vì sửa một Signal writable không liên quan URL.

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import { map } from 'rxjs';

type StatusFilter = 'all' | 'open' | 'closed';

function parseStatus(input: string | null): StatusFilter {
  return input === 'open' || input === 'closed'
    ? input
    : 'all';
}

@Component({
  selector: 'app-tasks-query-filter',
  standalone: true,
  template: `
    <p>Bộ lọc hiện hành: {{ status() }}</p>
    <button type="button" (click)="choose('open')">Đang mở</button>
    <button type="button" (click)="choose('all')">Tất cả</button>
  `,
})
export class TasksQueryFilterComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  readonly status = toSignal(
    this.route.queryParamMap.pipe(
      map((params) => parseStatus(params.get('status')))
    ),
    {
      initialValue: parseStatus(
        this.route.snapshot.queryParamMap.get('status')
      ),
    }
  );

  choose(status: StatusFilter): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { status, page: 1 },
      queryParamsHandling: 'merge',
    });
  }
}
~~~

Ở đây URL là nguồn chọn bộ lọc; không có effect luôn ghi ngược từ `status` vào URL rồi lại đọc route và ghi vào Signal. `toSignal` chuyển Observable route thành Signal cho template.

**Không đưa mọi UI state vào URL.** Hover, trạng thái đang gõ mật khẩu, bản nháp chứa PII, token bí mật hoặc nội dung modal nhạy cảm thường không phù hợp vì URL có thể bị ghi vào lịch sử, log, analytics và được chia sẻ. Chỉ cho vào URL các trường cần deep link và an toàn để xuất hiện công khai theo chính sách của sản phẩm.

### Query parameters ảnh hưởng đến server request

Nếu backend phân trang theo `page` và lọc theo `status`, những giá trị URL này nên nằm trong key/query của GET. Nếu chúng chỉ lọc một tập dữ liệu đã tải đầy đủ, dùng `computed` cũng được. **Chọn một nguồn chân lý** cho cùng bộ lọc; đừng để URL và writable component signal tự ghi qua lại bằng hai effect vô điều kiện.

## 13. Khi nào state nên ở component, service, NgRx Store hoặc SignalStore?

Sự tồn tại của NgRx không có nghĩa **mọi state đều phải lên Store**. Một popup chỉ phục vụ một component thường dễ hiểu hơn khi ở ngay component. Ngược lại, số dư và danh sách nhiệm vụ cùng được nhiều route đọc có thể được quản lý tập trung.

| Công cụ/phạm vi | Phù hợp | Không nên mặc định |
|---|---|---|
| `signal` trong component | Menu, tab, bộ lọc cục bộ, bản nháp ngắn hạn | Dữ liệu backend cần chia sẻ qua nhiều route nhưng mỗi nơi tự fetch/cache riêng |
| Service cung cấp ở component | State của một widget phức tạp/cây con | Singleton toàn ứng dụng nếu chỉ phục vụ widget |
| Service `providedIn:'root'` | Data/cache được chia sẻ có chính sách owner rõ | Modal per-route hoặc private cache không reset khi logout |
| NgRx Store | Dữ liệu chia sẻ, action/reducer rõ, cần debug/chia tầng | Mỗi hover flag/tooltip của mọi component |
| NgRx SignalStore | Kết hợp state, computed, methods theo một owner cụ thể | Biến mọi derived state thành writable copy |
| Router | Trạng thái cần deep link/back/forward | Dữ liệu nhạy cảm hoặc thao tác rất tạm thời |

### Selector NgRx biểu diễn derived state, không phải bản sao local

~~~typescript
import {
  createFeatureSelector,
  createSelector,
} from '@ngrx/store';

interface Task {
  readonly id: string;
  readonly title: string;
  readonly done: boolean;
}

interface TasksFeatureState {
  readonly items: readonly Task[];
}

export const selectTasksFeature =
  createFeatureSelector<TasksFeatureState>('tasks');

export const selectAllTasks = createSelector(
  selectTasksFeature,
  (state) => state.items
);
~~~

Trong component:

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  signal,
} from '@angular/core';
import { Store } from '@ngrx/store';
import { selectAllTasks } from './task.selectors';

@Component({
  selector: 'app-tasks-badge',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<p>Đang mở: {{ openCount() }}</p>`,
})
export class TasksBadgeComponent {
  private readonly store = inject(Store);

  // Store là nguồn chung của server state.
  readonly tasks = this.store.selectSignal(selectAllTasks);

  // Ý định xem cục bộ và derived.
  readonly onlyOpen = signal(true);

  readonly visible = computed(() =>
    this.onlyOpen()
      ? this.tasks().filter((task) => !task.done)
      : this.tasks()
  );

  readonly openCount = computed(() =>
    this.tasks().filter((task) => !task.done).length
  );
}
~~~

Không cần `localTasks = signal<Task[]>([])` rồi subscribe `store.select(...)` để gọi `localTasks.set(...)`. Đó là thêm một bản sao writable server state mà không có lý do. Component nên giữ **ý định UI**, còn Store giữ **bản ghi đã được xác nhận** theo chính sách cập nhật riêng.

### NgRx Effects cho I/O, reducer cho state, component cho UI tạm

NgRx Effects thường điều phối `Requested → HTTP → Succeeded/Failed`. Reducer cập nhật server state. Component có thể đọc selector qua `Store.selectSignal(...)` hoặc `AsyncPipe`, rồi tính `computed` để hiển thị. Không cần effect trong component phát `UpdateRequested` mỗi khi người dùng mở modal.

Với `@ngrx/signals`, SignalStore dùng `withState` và `withComputed` để phân chia source/derived; `withMethods` hoặc `rxMethod` xử lý các thao tác có mục đích. **Scope của store** (root hay component) vẫn phải được lựa chọn theo vòng đời, kể cả khi dùng API mới.

## 14. Dữ liệu riêng tư và logout: state UI không được giữ sai phiên

Một application root có thể sống qua nhiều lần đăng nhập. Vì vậy, khi tài khoản A đăng xuất và B đăng nhập, cần tách hai yêu cầu:

1. **Private server state/cache của A** phải bị vô hiệu hóa/reset theo chính sách, không được replay lại trong view của B.
2. **UI state/draft của A** (hàng đã chọn, draft đang gõ, bộ lọc có ý nghĩa riêng tư) cũng phải được xóa hoặc gắn đúng session/tenant. Đừng mặc định “chỉ là state giao diện” nên có thể giữ qua logout.

Ví dụ:

~~~typescript
import { Injectable, signal } from '@angular/core';

interface SessionScope {
  readonly userId: string;
  readonly epoch: number;
}

@Injectable({ providedIn: 'root' })
export class SessionBoundary {
  readonly scope = signal<SessionScope | null>(null);

  private nextEpoch = 0;

  beginVerifiedSession(userId: string): void {
    this.nextEpoch += 1;
    this.scope.set({ userId, epoch: this.nextEpoch });
  }

  endLocalSession(): void {
    this.nextEpoch += 1;
    this.scope.set(null);
  }
}
~~~

Mã trên chỉ quản lý **ranh giới state trên client**; xác thực, token/cookie và thu hồi phiên phía server phải do auth layer thực hiện. `userId` phải xuất phát từ dữ liệu xác thực đáng tin cậy.

Ở component/service giữ dữ liệu riêng tư, hãy dùng session scope để:

- Không phát lại `shareReplay` cache của A cho B.
- Không nhận callback HTTP A đến muộn vào state của B (guard epoch/identity).
- Dọn bản nháp và lựa chọn thuộc A khi scope không còn hợp lệ.
- Đổi key của truy vấn GET theo user/tenant/session và kiểm soát quyền backend.
- Không lưu PII vào URL/localStorage một cách vô tình; nếu có persist thì phải có retention và invalidation.

**Unsubscribe GET không xóa object A đã lưu trong Signal hoặc Store.** Reset dữ liệu riêng tư là một hành động state riêng, không được suy ra từ việc request đã ngừng. Ngược lại, xóa UI state cũng không thu hồi quyền truy cập ở backend.

## 15. Kiểm thử kiến trúc: toggle không PATCH, draft không mutate server

Với Angular `TestBed` và `HttpTestingController`, có thể kiểm tra **phân cách hành vi**, không chỉ kiểm tra một đoạn template.

### 15.1. Kiểm tra tương tác UI không gửi request mới

Ví dụ giả định `ProjectTasksComponent` ở mục 6 được export từ file tương ứng. Angular app dùng `provideHttpClient`; test thêm `provideHttpClientTesting` theo đúng thứ tự.

~~~typescript
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { ProjectTasksComponent } from './project-tasks.component';

describe('UI state isolation', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [ProjectTasksComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('mở hàng và lọc local không tạo PATCH/GET mới', () => {
    const fixture = TestBed.createComponent(ProjectTasksComponent);
    fixture.detectChanges();
    TestBed.tick();

    const http = TestBed.inject(HttpTestingController);

    const get = http.expectOne(
      '/api/projects/alpha/tasks'
    );

    get.flush([
      {
        id: 't1',
        projectId: 'alpha',
        title: 'Soạn báo cáo',
        done: false,
        version: 3,
      },
    ]);

    TestBed.tick();

    const page = fixture.componentInstance;

    page.toggleExpanded('t1');
    page.toggleOnlyOpen();
    page.onSearchInput({
      target: { value: 'báo cáo' },
    } as unknown as Event);

    expect(page.expandedId()).toBe('t1');
    expect(page.visibleTasks().length).toBe(1);

    // Không có mutation hoặc GET mới khi chỉ thay presentation.
    http.expectNone(
      (req) => req.method === 'PATCH'
        || req.method === 'POST'
        || req.method === 'GET'
    );

    http.verify();
    fixture.destroy();
  });
});
~~~

Đoạn test dùng `TestBed.tick()` trong các phiên bản Angular có API đồng bộ hóa test này; với phiên bản khác có thể dùng công cụ ổn định hóa fixture và microtask tương ứng. Điều cần chứng minh là **không phát thêm network request** sau các thao tác presentation-only.

### 15.2. Bản nháp giữ nguyên DTO cho đến khi Save

~~~typescript
it('chỉ gửi PATCH tại Save và giữ draft nếu server báo 409', () => {
  const fixture = TestBed.createComponent(ProjectTasksComponent);
  fixture.detectChanges();
  TestBed.tick();

  const http = TestBed.inject(HttpTestingController);

  const task = {
    id: 't1',
    projectId: 'alpha',
    title: 'Bản server',
    done: false,
    version: 4,
  };

  http.expectOne('/api/projects/alpha/tasks').flush([task]);
  TestBed.tick();

  const page = fixture.componentInstance;

  page.beginEdit(task);
  page.onDraftInput({
    target: { value: 'Bản chưa lưu' },
  } as unknown as Event);

  expect(page.draftTitle()).toBe('Bản chưa lưu');
  expect(page.displayState().status).toBe('ready');
  const unchanged = page.displayState();
  if (unchanged.status === 'ready') {
    expect(unchanged.items[0]?.title).toBe('Bản server');
  }

  // Không có PATCH trước lúc người dùng bấm Save.
  http.expectNone((req) => req.method === 'PATCH');

  page.saveTitle();

  const save = http.expectOne(
    (req) => req.method === 'PATCH'
      && req.url === '/api/projects/alpha/tasks/t1'
  );

  expect(save.request.body).toEqual({
    title: 'Bản chưa lưu',
    expectedVersion: 4,
  });

  save.flush(
    { message: 'Version conflict' },
    { status: 409, statusText: 'Conflict' }
  );

  expect(page.saveState().status).toBe('error');
  expect(page.draftTitle()).toBe('Bản chưa lưu');

  // Chưa có GET refresh do lưu chưa thành công.
  http.expectNone((req) => req.method === 'GET');

  http.verify();
  fixture.destroy();
});
~~~

Test thứ hai đặt trong cùng `describe`/`beforeEach` của ví dụ trước. Nếu dùng runner khác Jasmine, đổi cú pháp assertion tương ứng. Một test tích hợp bổ sung nên kiểm tra `PATCH` thành công kích hoạt đúng **một lần refresh GET**, trong khi mở modal không có request. Test cần đóng hoặc hoàn tất toàn bộ request đang chờ trước `verify()`.

### 15.3. Kiểm thử các nhánh còn lại

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Vừa tạo trang, GET chưa trả | UI ở loading/idle phù hợp; không tuyên bố dữ liệu rỗng |
| GET trả `[]` | Hiển thị “đã tải nhưng không có nhiệm vụ”, không nhầm với pending |
| Nhấn mở/đóng hàng | Chỉ `expandedId` thay đổi, không có HTTP |
| Gõ từ khóa client-side | `visibleTasks` đổi, không tạo PATCH |
| Mở editor, thay draft rồi Cancel | Snapshot đã xác nhận không đổi; editor xóa bản nháp |
| Save lỗi 409 | Giữ draft và thông báo xung đột |
| Save success | Sau xác nhận mới refresh hoặc cập nhật canonical; không báo thành công sớm |
| Đổi project Alpha → Beta khi GET Alpha pending | GET Alpha bị unsubscribe; view không hiển thị dữ liệu Alpha như của Beta |
| Đổi project khi PATCH Alpha pending | Callback Alpha không sửa editor của Beta; xác minh backend riêng |
| Đóng component khi GET đang chờ | Subscription GET được teardown |
| Đăng xuất trong lúc editor còn mở | Xóa dữ liệu riêng tư, draft; callback từ phiên cũ không được commit |
| Hai tab cùng sửa một bản ghi | Version conflict/merge theo hợp đồng server, không last-write-wins ngẫu nhiên |

**Kiểm thử loại trừ tương tác là kiểm thử kiến trúc quan trọng:** không chỉ test “đã gọi PATCH khi Save” mà còn phải test “**không** gọi PATCH khi chỉ mở modal, gõ draft hoặc đổi filter”.

## 16. Các lỗi phổ biến khi phân chia local và server state

| Triệu chứng | Sai sót gốc | Hướng sửa |
|---|---|---|
| Mở accordion làm server nhận PATCH | UI field nằm trong object được auto-save | Tách `expandedId` khỏi DTO; command chỉ phát khi Save |
| Gõ bản nháp làm nơi khác thấy tiêu đề chưa lưu | Form thao tác trực tiếp trên object canonical | Tạo bản nháp riêng bằng FormControl/Signal |
| Hủy editor nhưng dữ liệu server trên màn hình đã đổi | Dùng chung tham chiếu mutable | Sao chép draft và cập nhật bất biến |
| GET refresh làm mất bản nháp chưa lưu | Mỗi response đều `form.reset(...)` | Tôn trọng dirty state, cảnh báo conflict |
| Hai writable Signal phải đồng bộ bằng effect | Duplicate derived state | `computed`/selector, một nguồn chân lý |
| Lọc local tạo GET không cần thiết | Đưa mọi UI flag vào request params | Chỉ GET theo tham số ảnh hưởng dữ liệu server |
| Trang đã chuyển Beta nhưng còn thấy Alpha | Không gắn scope vào server state, request trả muộn | `switchMap` + guard identity trước render |
| Bấm Save hai lần tạo mutation trùng | Không khóa UI/chặn double-submit | Guard saving, command policy, backend idempotency |
| Lưu lỗi vẫn hiện “Đã lưu” | Coi optimistic view là xác nhận | Phân biệt pending/success/error |
| A và B cùng sửa task, A ghi đè B | Không kiểm tra version/ETag | Optimistic concurrency 409/412 |
| Một callback lưu cũ đóng editor vừa mở lại | Chỉ kiểm tra cùng task ID | Editor generation/operation ID guard |
| Root Store giữ mọi popup của mọi trang | Scope quá rộng | Component state, scoped service |
| Reload browser mất bộ lọc cần deep link | Chỉ giữ trong component Signal | URL query params hoặc persistence theo yêu cầu |
| URL chứa draft/token riêng tư | Đưa sai loại state vào URL | Chỉ đưa dữ liệu an toàn để chia sẻ |
| Logout A nhưng root cache và draft vẫn còn A | Không có reset theo phiên | Auth scope + invalidate cache/draft |
| GET dùng `shareReplay` một lần xuyên nhiều tài khoản | Server cache sống dài hơn auth scope | Cache key theo user/session, reset/logout |
| Một page có 5 nơi tự cache cùng entity | Không rõ owner canonical | Chọn service/Store/query cache làm nguồn chung |

## 17. Bài thực hành: chọn đúng nơi sở hữu state cho trang đơn hàng

Một ứng dụng Angular có trang đơn hàng với những yêu cầu:

- GET `/api/orders?status=open&page=2` trả 20 đơn của trang thứ hai cùng `totalCount` của server.
- Người dùng đổi tab `open/closed`, sắp xếp theo cột và mở rộng một dòng.
- Người dùng mở form sửa địa chỉ giao hàng. Khi đang gõ, chưa được thay đổi địa chỉ lưu trên server.
- Bấm “Lưu” gửi PATCH kèm `expectedVersion`; backend có thể trả HTTP 409.
- Khi đang xem trang 2 của dự án Alpha, người dùng chuyển sang dự án Beta trước khi GET Alpha trả.
- Khi logout A và B login cùng tab, không được phép hiển thị đơn hàng hoặc bản nháp của A.
- Bộ lọc `status` và `page` cần có thể chia sẻ qua URL; trạng thái hover và modal không cần deep link.

**Câu hỏi:**

1. Phân loại `isRowExpanded`, `hoveredRowId`, `statusFilter`, `page`, `sort`, `orders`, `totalCount`, `draftAddress`, `saveStatus` và `sessionScope` thành UI tạm, query/URL, draft, server hoặc auth scope.
2. Với `orders` và `totalCount` được backend trả về, vì sao không nên suy `totalCount = visibleOrders().length` khi đang phân trang?
3. Khi người dùng mở rộng một đơn, HTTP nào được gửi? Nếu code hiện tại gửi PATCH, bạn sẽ refactor điểm nào?
4. Khi form đang dirty mà một GET refresh trả địa chỉ mới hơn, cần làm gì với bản nháp?
5. Khi Save trả 409, nên giữ hay xóa draft? Vì sao?
6. Nếu A GET pending và người dùng chuyển sang Beta, `switchMap` giải quyết điều gì và nó không giải quyết điều gì?
7. Nếu A PATCH pending rồi người dùng mở editor B trên cùng route, guard theo taskId có đủ không? Khi nào cần operation/editor epoch?
8. Đối với `status` và `page` cần deep link, URL hay component Signal nên là nguồn chân lý? Đối với hover thì sao?
9. Có nên đưa mọi field này vào NgRx Store không? Hãy chỉ rõ trường nào nên nằm local và trường nào chia sẻ.
10. Đề xuất bốn test chứng minh giao diện không ghi server ngoài ý định, không mất draft và không hiển thị sai phiên.

### Gợi ý tự đối chiếu

1. `isRowExpanded`/`hoveredRowId` là UI tạm; `statusFilter`/`page` nên theo URL trong yêu cầu này; `sort` có thể local hoặc URL tùy cần deep link; `orders`/`totalCount` là server state; `draftAddress` là draft; `saveStatus` là trạng thái tiến trình command trong editor; `sessionScope` là auth context được xác minh.
2. Backend phân trang nên `totalCount` thuộc toàn bộ tập kết quả theo truy vấn; `visibleOrders().length` chỉ là số đơn client có trên trang đang tải, không thể suy tổng toàn hệ thống.
3. Chỉ cập nhật Signal mở rộng hàng; không có PATCH. Nếu đang auto-save toàn bộ object khi một UI flag đổi, hãy tách DTO/command.
4. Không tự reset một form đã dirty. Giữ draft, thông báo dữ liệu canonical thay đổi và cho giải quyết conflict/merge theo nghiệp vụ.
5. Giữ draft để người dùng sửa lại hoặc so sánh; PATCH chưa thành công nên không được coi dữ liệu đã lưu.
6. `switchMap` unsubscribe GET cũ khi scope mới đến, hạn chế response Alpha ghi vào view Beta. Nó không hủy mọi callback Promise khác, không tự xóa cache và không thay thế phân quyền server.
7. Nếu chỉ kiểm tra taskId mà editor mới cũng sửa cùng ID, response của đời editor cũ vẫn có thể đóng editor mới; dùng `editorEpoch` hoặc `requestId` cho mọi callback write.
8. URL là nguồn phù hợp cho `status`/`page` vì cần Back/Forward/deep link; hover giữ local.
9. Dữ liệu đơn dùng chung nhiều route có thể vào Store/query cache; tooltip/modal/editor ngắn hạn ở component, không đưa vào Store chỉ để “quản lý tất cả”.
10. Test: mở rộng hàng không POST/PATCH; edit/cancel không mutate canonical; save 409 giữ draft; chuyển scope/logout không hiển thị dữ liệu hoặc callback cũ.

## 18. Checklist trước khi thiết kế một state mới

- [ ] Giá trị này là **dữ liệu server đã xác nhận**, **bản nháp**, **ý định xem**, hay **UI tạm thời**?
- [ ] Nguồn chân lý của nó nằm ở backend, Router, Form hay component?
- [ ] Ai được quyền cập nhật? Có tạo hai writable owner cho cùng một sự thật không?
- [ ] Nếu chỉ là phép tính từ nguồn, đã dùng `computed` hoặc selector chưa?
- [ ] Mở modal, toggle, hover và gõ draft có đang **không** phát mutation server không?
- [ ] Khi Save, có trạng thái pending/success/error rõ, không báo thành công trước response không?
- [ ] Backend có version/ETag/409 hoặc quy tắc giải quyết ghi đè phù hợp không?
- [ ] Nếu refresh khi form dirty, có giữ draft hoặc hỏi người dùng thay vì ghi đè không?
- [ ] GET cũ được hủy khi tham số/scope thay đổi; callback ghi cũ có guard theo operation identity không?
- [ ] Dữ liệu đã tải có được phân biệt với loading, empty, error không?
- [ ] Bộ lọc cần deep link đã được đặt tại URL thay vì chỉ giữ tạm trong RAM chưa?
- [ ] Service/Store có phạm vi sống đúng với component, route, user hay toàn ứng dụng chưa?
- [ ] Khi logout/đổi tenant, dữ liệu riêng tư và draft có được reset, cache có được cô lập không?
- [ ] UI optimistic có lớp pending/rollback riêng, không lẫn với dữ liệu confirmed không?
- [ ] Kiểm thử có chứng minh **không có HTTP ghi** ở các tương tác chỉ đổi presentation không?

**Điểm cần ghi nhớ:** **giữ UI state gần nơi hiển thị, giữ draft riêng cho phiên chỉnh sửa và giữ server state theo owner/cơ chế xác nhận của backend**. Signals biểu diễn trạng thái đồng bộ hiện tại; `computed`/selector tạo view model; RxJS quản lý GET/async và teardown; NgRx giúp tổ chức dữ liệu chia sẻ; command HTTP thể hiện ý định ghi thực sự. Khi ranh giới này rõ ràng, ứng dụng tránh được việc một lần bấm mở menu làm thay đổi dữ liệu, một request cũ ghi ngược state hoặc bản nháp chưa lưu bị trình bày như sự thật trên server.

### Tài liệu tham khảo

- [Angular — Signals](https://angular.dev/guide/signals)
- [Angular — computed](https://angular.dev/api/core/computed)
- [Angular — RxJS interop with Signals](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — DestroyRef](https://angular.dev/api/core/DestroyRef)
- [Angular — takeUntilDestroyed](https://angular.dev/ecosystem/rxjs-interop/take-until-destroyed)
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests)
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing)
- [Angular — Reactive Forms](https://angular.dev/guide/forms/reactive-forms)
- [Angular — Router query parameters](https://angular.dev/guide/routing/read-route-state)
- [Angular — Component providers and dependency injection](https://angular.dev/guide/di/hierarchical-dependency-injection)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [RxJS — concatMap](https://rxjs.dev/api/operators/concatMap)
- [RxJS — exhaustMap](https://rxjs.dev/api/operators/exhaustMap)
- [NgRx — Store](https://ngrx.io/guide/store)
- [NgRx — Selectors](https://ngrx.io/guide/store/selectors)
- [NgRx — Effects](https://ngrx.io/guide/effects)
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store)
- [MDN — HTTP 409 Conflict](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/409)
- [MDN — HTTP conditional requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Conditional_requests)


