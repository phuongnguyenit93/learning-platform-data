# Quản lý reset, khôi phục và lưu bền state theo chính sách

Một người dùng đang chỉnh sửa khóa học **A** trên ứng dụng Angular. Họ nhập tiêu đề mới nhưng chưa bấm **Lưu**, sau đó tải lại trang, chuyển sang khóa học **B**, quay lại **A** hoặc đăng xuất. Mỗi tình huống đặt ra một câu hỏi khác nhau:

- **Reset:** trường nào phải quay về giá trị mặc định khi đổi thực thể, đổi tài khoản, hủy chỉnh sửa hoặc lưu thành công?
- **Khôi phục (*restore*):** khi mở lại trang, có nên đưa bản nháp đang dở về giao diện không, và có thể tin tưởng nó đến mức nào?
- **Lưu bền (*persist*):** state nào đáng ghi vào URL, `sessionStorage`, `localStorage`, IndexedDB hoặc máy chủ, ghi khi nào và xóa lúc nào?
- **Đồng bộ:** dữ liệu server, bản nháp local và trạng thái đang hiển thị có thể thay đổi ở các thời điểm khác nhau; nguồn nào là **nguồn chân lý**?

Bài học trực tiếp của chương **Thiết kế trạng thái** là **“Quản lý reset, khôi phục và lưu bền state theo chính sách”**. Bài thuộc module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Chúng ta không cố “lưu toàn bộ Store xuống trình duyệt”. Thay vào đó, sẽ xác định **chính sách vòng đời cho từng phần state**, viết reducer thuần áp dụng quy tắc reset/restore, đặt việc đọc-ghi storage ở lớp side effect, ngăn phản hồi HTTP cũ ghi đè state mới và kiểm thử các tình huống phục hồi thực tế.

Sau bài học, bạn có thể:

1. Phân biệt **reset**, **restore**, **rehydrate**, **persist**, **invalidate** và **clear**.
2. Chọn scope và nơi lưu phù hợp cho state tạm, bản nháp, URL filter, lựa chọn giao diện và dữ liệu server.
3. Đặt thứ tự ưu tiên khi **URL, server và storage** chứa giá trị khác nhau.
4. Thiết kế định dạng lưu có **schema version**, **TTL**, **entity key** và kiểm tra dữ liệu đầu vào.
5. Dùng Signals và hàm chuyển trạng thái thuần, tránh đưa đọc-ghi storage vào `computed`.
6. Lưu bản nháp sau thay đổi có kiểm soát, `debounceTime` hợp lý và flush khi đổi thực thể.
7. Đảm bảo `sessionStorage`/`localStorage` không làm hỏng SSR/hydration.
8. Giữ dữ liệu của A không bị áp lên B, kể cả trong chuỗi **A → B → A**.
9. Xử lý mất kết nối, storage bị chặn, dữ liệu hỏng, xung đột phiên bản và đăng xuất.
10. Kiểm thử reset/restore/persist bằng unit test và Angular Router/HTTP testing.

## 1. Ba hành động giống tên nhưng khác ý nghĩa

**Reset** là thay state hiện tại bằng một state khác theo quy tắc. Nó không mặc nhiên xóa dữ liệu đã lưu.

**Restore** là khôi phục một giá trị đã được lưu trước đó vào state hiện hành. Nó không mặc nhiên chứng minh giá trị đó còn tương thích với server.

**Persist** là ghi một phần state vào một nơi có tuổi thọ dài hơn state trong RAM. Nó không mặc nhiên đồng nghĩa dữ liệu đã được máy chủ xác nhận.

Ví dụ:

```text
Mở /courses/A
    ↓
GET A từ server: title="Angular", revision=8
    ↓
Người dùng nhập title="Angular nâng cao"
    ↓
Persist bản nháp riêng của A vào sessionStorage
    ↓
Refresh trang
    ↓
GET A từ server + Restore bản nháp nếu revision vẫn khớp
    ↓
Giao diện cho phép tiếp tục chỉnh sửa
```

Nhưng khi chuyển A → B:

```text
A: draft="Angular nâng cao"
   ├── Có thể giữ nháp A trong kho theo khóa "A"
   └── Reset state editor trong RAM cho entity B
                           ↓
                   GET B + Restore nháp B (nếu có)
```

Điều sai là mang nguyên `draftTitle` của A qua component đang hiển thị B.

### Thuật ngữ

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Reset** | Đưa một state trở về điểm khởi đầu theo một sự kiện | Đổi entity → editor về `loading`, draft rỗng |
| **Restore** | Áp một snapshot đã lưu vào state hiện hành | Tiếp tục tiêu đề chưa lưu sau reload |
| **Rehydrate** | Tái dựng state runtime từ nguồn lưu bền khi khởi tạo | Đọc sessionStorage trước khi cho người dùng chỉnh sửa |
| **Persist** | Ghi giá trị vào nơi sống lâu hơn component | Ghi một bản nháp hợp lệ vào sessionStorage |
| **Invalidate** | Đánh dấu dữ liệu cũ không còn đủ tin cậy | Server revision đổi → không tự áp draft cũ |
| **Clear** | Xóa dữ liệu lưu hoặc bỏ quyền truy cập nó | Hủy nháp, lưu thành công, logout |
| **Reconcile** | Hòa giải hai phiên bản dữ liệu | Draft viết trên revision 8 nhưng server đang revision 9 |

**Không gộp chúng thành một hàm `resetEverything()`**: việc reset form hiện hành, xóa draft đã lưu, invalidate cache và logout có hậu quả khác nhau.

## 2. Chính sách phải xác định trước công cụ

Một state không đáng được persist chỉ vì nó đã được đặt trong Signal/Store. Trước khi chọn storage, hãy trả lời:

1. **Ai sở hữu?** Component, entity, route URL, feature, tài khoản hay toàn ứng dụng?
2. **Bao lâu?** Chỉ trong render hiện tại, khi còn ở route, sau refresh, sau đóng tab hay giữa các thiết bị?
3. **Nguồn chân lý là gì?** Người dùng nhập, URL, server hay một giá trị dẫn xuất?
4. **Khi nào reset?** Khi đổi entity, đổi bộ lọc, save, discard, logout, hết hạn hoặc server revision đổi?
5. **Khi nào restore?** Ngay khi boot, sau khi có dữ liệu server, sau xác nhận của người dùng hay không bao giờ?
6. **Khi nào ghi?** Mỗi sự kiện, debounce, blur, route leave hoặc khi server xác nhận?
7. **Có được lưu không?** Dữ liệu cá nhân, secret, token hoặc thông tin nhạy cảm cần chính sách bảo mật riêng.

### Ma trận chính sách gợi ý

| Loại state | Nguồn chân lý | Nơi lưu thường hợp lý | Reset/khôi phục |
| --- | --- | --- | --- |
| `isDropdownOpen`, hover, tooltip | UI hiện tại | RAM/Signal | Reset khi đóng component; không persist |
| `isLoading`, `error`, pending subscription | Trạng thái request đang chạy | RAM | Không khôi phục pending HTTP cũ sau refresh |
| Từ khóa, trang, sort muốn chia sẻ link | URL | Router query params | Khôi phục từ URL; không nhân bản owner trong localStorage |
| Layout `grid/list`, mật độ hiển thị | Người dùng | `localStorage` nếu cho phép | Giữ qua refresh; reset theo yêu cầu người dùng |
| Bản nháp chỉnh sửa chưa lưu | Người dùng/Entity | `sessionStorage`, IndexedDB hoặc server draft | Restore theo **entity key**, version và consent |
| Course đã lưu thành công | Backend | HTTP/query cache tạm | Server là canonical; invalidate/refetch khi cần |
| Lịch sử nghiệp vụ, đơn hàng | Backend | Server DB | Không thay bằng dữ liệu trong trình duyệt |
| Access/refresh token, secret | Hệ thống xác thực | Theo thiết kế bảo mật riêng | Không tùy tiện lưu trong app-defined localStorage |
| Bộ lọc bảng dùng chung trong feature | URL hoặc feature Store | Chọn **một owner** | Không lưu ở hai nơi rồi đồng bộ vòng tròn |

**Quy tắc:** quyết định nơi dữ liệu *được phép tồn tại* trước khi chọn `effect`, `shareReplay`, `BehaviorSubject` hoặc `signal`.

## 3. Scope là điều kiện tiên quyết của reset đúng

Một trang editor có thể hiển thị `/courses/A` và `/courses/B` bằng **cùng một instance component** do Angular Router tái sử dụng cùng cấu hình route. Vì thế component không nhất thiết bị destroy khi ID đổi.

```ts
const routes: Routes = [
  { path: 'courses/:courseId', component: CourseDraftComponent },
];
```

Nếu state chỉ có:

```ts
readonly draftTitle = signal('');
```

thì `draftTitle` không cho biết nó đang thuộc A hay B. Khi `courseId` đổi nhưng component còn sống, nháp cũ có thể xuất hiện trên entity mới.

Ta cần ít nhất:

```ts
interface ScopeIdentity {
  readonly entityId: string;
  readonly generation: number;
}
```

- `entityId`: ID nghiệp vụ từ route.
- `generation`: lượt mở/tải entity, được cấp ở **lớp điều phối**. Nó phân biệt A lần đầu với A sau chuỗi **A → B → A**.

Một entity có thể thuộc nhiều workspace/tenant. Nếu vậy, `courseId` đơn lẻ không đủ:

```ts
interface CompoundScope {
  readonly workspaceId: string;
  readonly courseId: string;
}
```

Hai khóa học cùng mã `A` ở hai workspace **không được dùng chung bản nháp**. Demo dùng `courseId` để ngắn gọn; triển khai production cần khóa scope đủ cả tài khoản/workspace/entity và quy định clear khi logout.

### Tác động của route và query parameter

```text
/courses/A?tab=overview
/courses/A?tab=activity
/courses/B?tab=overview
```

Nếu **entity identity** nằm ở path `:courseId`, thay `?tab=` không nên xóa bản nháp A. Nhưng A → B cần reset editor theo B. Nếu tab thuộc URL, Router là nguồn chân lý của tab; không thêm một WritableSignal độc lập giữ tab rồi liên tục sao chép hai chiều.

**Reset theo identity có nghĩa nghiệp vụ**, không reset theo mọi `NavigationStart` hoặc mỗi chuỗi URL thay đổi. Navigation có thể bị guard từ chối hoặc redirect.

## 4. Vòng đời khởi tạo: khi nào restore mới an toàn?

Một sai lầm là khôi phục draft vào Signal **trước khi biết dữ liệu server hiện tại**, rồi ghi đè response server lên nó. Sai lầm ngược lại là hiển thị form rỗng, ngay sau đó mới restore, khiến người dùng thấy giao diện nhấp nháy.

Chọn quy trình rõ ràng:

```mermaid
flowchart TD
  A["Route phát entity A"] --> B["Reset editor -> loading(A, generation)"]
  B --> C["GET A từ server"]
  C -->|"Lỗi"| E["error(A), không nhận draft làm canonical"]
  C -->|"Thành công"| D["ready với dữ liệu server"]
  D --> F{"Có draft đã lưu cho A?"}
  F -->|"Không"| I["Hiển thị server title"]
  F -->|"Có"| G{"Draft đúng schema / TTL / revision?"}
  G -->|"Hợp lệ"| H["Restore draft và đánh dấu đã khôi phục"]
  G -->|"Không"| J["Giữ server title; báo xung đột hoặc bỏ bản lưu lỗi"]
  H --> K["Cho phép sửa và lưu"]
  I --> K
  J --> K
```

Trong ứng dụng ví dụ, storage đọc **đồng bộ** sau khi GET đã thành công. Người dùng chỉ thấy màn editor ở trạng thái `ready` khi dữ liệu server đã về, nên bản nháp có thể được khôi phục trước khi giao diện hoàn tất lượt render tiếp theo.

Với IndexedDB hoặc server draft (bất đồng bộ), cần trạng thái **`restoring`/`checkingDraft`** riêng hoặc cơ chế hiển thị chờ, tránh cho người dùng bắt đầu nhập rồi response restore đến muộn và ghi đè nội dung vừa nhập.

### Ưu tiên nguồn dữ liệu

Đối với `Course` trên server:

1. **Router URL:** xác định **entity nào** đang mở.
2. **Backend response:** xác định phiên bản đã lưu (`revision`) và nội dung canonical.
3. **Draft storage:** gợi ý nội dung chưa lưu, **chỉ restore** nếu scope, schema, hạn và revision phù hợp.
4. **Form/Signal hiện hành:** những chỉnh sửa mới sau thời điểm restore có quyền ưu tiên so với một restore đến muộn.
5. **Derived state:** `dirty`, `canSave`, `displayTitle` được tính từ các nguồn trên, không tự có kho lưu.

Khi hai nguồn mâu thuẫn, phải có policy. Không dựa vào “callback nào chạy cuối cùng thì thắng”.

## 5. Thiết kế state có trạng thái rõ ràng

Ví dụ editor chỉ sửa **tiêu đề**; một state có union giúp không truy cập `server` khi chưa tải:

```ts
// course-draft-state.ts
export interface Course {
  readonly id: string;
  readonly title: string;
  readonly revision: number;
}

export type EditorState =
  | {
      readonly kind: 'unbound';
      readonly entityId: null;
      readonly generation: number;
    }
  | {
      readonly kind: 'loading';
      readonly entityId: string;
      readonly generation: number;
    }
  | {
      readonly kind: 'loadError';
      readonly entityId: string;
      readonly generation: number;
      readonly message: string;
    }
  | {
      readonly kind: 'ready';
      readonly entityId: string;
      readonly generation: number;
      readonly server: Course;
      readonly draftTitle: string;
      readonly recovery: 'none' | 'restored' | 'conflict';
      readonly saveStatus: 'idle' | 'saving' | 'saved' | 'error';
      readonly saveMessage: string | null;
    };

export const initialEditorState: EditorState = {
  kind: 'unbound',
  entityId: null,
  generation: 0,
};
```

Không cần lưu một `dirty` boolean nếu đã biết `draftTitle` và `server.title`. `dirty` là dữ liệu dẫn xuất:

```ts
const dirty = computed(() => {
  const s = state();
  return s.kind === 'ready' && s.draftTitle !== s.server.title;
});
```

### Bất biến

1. `kind: 'ready'` ⇒ `server.id === entityId`.
2. `kind: 'unbound'` ⇒ không có entity/draft hiện hành.
3. Đổi `entityId` ⇒ không thể giữ draft, thông báo lỗi hoặc trạng thái save của entity cũ trong editor mới.
4. `loadSucceeded/loadFailed` chỉ được nhận nếu **cả ID và generation** phù hợp.
5. Restore chỉ được áp cho đúng entity, đúng base revision và khi draft hiện tại **chưa bị người dùng sửa**.
6. `saveSucceeded` chỉ được nhận sau đúng mutation đang diễn ra; không áp response A lên editor B.
7. `dirty` tính ra từ snapshot, không lưu bền riêng một bản sao dễ lệch.
8. `loading`, `loadError` và `saveStatus` là **trạng thái runtime**, không nằm trong payload draft storage.

Đây là một hợp đồng cụ thể cho ví dụ học tập, không phải bắt mọi dự án phải dùng cùng kiểu union.

## 6. Đặt reset/restore trong một hàm chuyển trạng thái thuần

Mô hình **`next = reduceEditor(previous, action)`** giúp tách việc quyết định state mới khỏi Router, HTTP và storage.

```ts
// Tiếp tục trong course-draft-state.ts
export type EditorAction =
  | {
      readonly type: 'scopeChanged';
      readonly entityId: string | null;
      readonly generation: number;
    }
  | {
      readonly type: 'loadSucceeded';
      readonly entityId: string;
      readonly generation: number;
      readonly course: Course;
    }
  | {
      readonly type: 'loadFailed';
      readonly entityId: string;
      readonly generation: number;
      readonly message: string;
    }
  | {
      readonly type: 'restoreDraft';
      readonly entityId: string;
      readonly generation: number;
      readonly title: string;
      readonly baseRevision: number;
    }
  | {
      readonly type: 'restoreConflict';
      readonly entityId: string;
      readonly generation: number;
    }
  | { readonly type: 'editTitle'; readonly title: string }
  | { readonly type: 'discardDraft' }
  | {
      readonly type: 'saveStarted';
      readonly entityId: string;
      readonly generation: number;
    }
  | {
      readonly type: 'saveSucceeded';
      readonly entityId: string;
      readonly generation: number;
      readonly course: Course;
    }
  | {
      readonly type: 'saveFailed';
      readonly entityId: string;
      readonly generation: number;
      readonly message: string;
    };

function isCurrentReady(
  state: EditorState,
  entityId: string,
  generation: number,
): state is Extract<EditorState, { readonly kind: 'ready' }> {
  return state.kind === 'ready'
    && state.entityId === entityId
    && state.generation === generation;
}

export function reduceEditor(
  previous: EditorState,
  action: EditorAction,
): EditorState {
  switch (action.type) {
    case 'scopeChanged':
      // Reset *một lần* khi owner đổi; không mang draft qua entity khác.
      return action.entityId === null
        ? {
            kind: 'unbound',
            entityId: null,
            generation: action.generation,
          }
        : {
            kind: 'loading',
            entityId: action.entityId,
            generation: action.generation,
          };

    case 'loadSucceeded':
      if (
        previous.kind !== 'loading'
        || previous.entityId !== action.entityId
        || previous.generation !== action.generation
      ) {
        return previous;
      }

      if (action.course.id !== action.entityId) {
        return {
          kind: 'loadError',
          entityId: action.entityId,
          generation: action.generation,
          message: 'API trả dữ liệu không khớp thực thể.',
        };
      }

      return {
        kind: 'ready',
        entityId: previous.entityId,
        generation: previous.generation,
        server: action.course,
        draftTitle: action.course.title,
        recovery: 'none',
        saveStatus: 'idle',
        saveMessage: null,
      };

    case 'loadFailed':
      return previous.kind === 'loading'
        && previous.entityId === action.entityId
        && previous.generation === action.generation
        ? {
            kind: 'loadError',
            entityId: action.entityId,
            generation: action.generation,
            message: action.message,
          }
        : previous;

    case 'restoreDraft':
      if (!isCurrentReady(
        previous, action.entityId, action.generation,
      )) {
        return previous;
      }

      if (
        previous.saveStatus !== 'idle'
        || previous.draftTitle !== previous.server.title
      ) {
        // Không ghi đè nội dung mà người dùng đã bắt đầu nhập.
        return previous;
      }

      if (action.baseRevision !== previous.server.revision) {
        return { ...previous, recovery: 'conflict' };
      }

      return {
        ...previous,
        draftTitle: action.title,
        recovery: 'restored',
      };

    case 'restoreConflict':
      return isCurrentReady(
        previous, action.entityId, action.generation,
      )
        ? { ...previous, recovery: 'conflict' }
        : previous;

    case 'editTitle':
      if (
        previous.kind !== 'ready'
        || previous.saveStatus === 'saving'
      ) {
        return previous;
      }

      return previous.draftTitle === action.title
        ? previous
        : {
            ...previous,
            draftTitle: action.title,
            saveStatus: 'idle',
            saveMessage: null,
          };

    case 'discardDraft':
      return previous.kind === 'ready'
        && previous.saveStatus !== 'saving'
        ? {
            ...previous,
            draftTitle: previous.server.title,
            recovery: 'none',
            saveStatus: 'idle',
            saveMessage: null,
          }
        : previous;

    case 'saveStarted':
      return isCurrentReady(
        previous, action.entityId, action.generation,
      ) && previous.saveStatus !== 'saving'
        && previous.draftTitle !== previous.server.title
        && previous.draftTitle.trim().length > 0
        ? {
            ...previous,
            saveStatus: 'saving',
            saveMessage: null,
          }
        : previous;

    case 'saveSucceeded':
      if (
        !isCurrentReady(
          previous, action.entityId, action.generation,
        )
        || previous.saveStatus !== 'saving'
        || action.course.id !== previous.entityId
      ) {
        return previous;
      }

      return {
        ...previous,
        server: action.course,
        draftTitle: action.course.title,
        recovery: 'none',
        saveStatus: 'saved',
        saveMessage: 'Máy chủ đã xác nhận lưu.',
      };

    case 'saveFailed':
      return isCurrentReady(
        previous, action.entityId, action.generation,
      ) && previous.saveStatus === 'saving'
        ? {
            ...previous,
            saveStatus: 'error',
            saveMessage: action.message,
          }
        : previous;

    default: {
      const unreachable: never = action;
      return unreachable;
    }
  }
}
```

### Ranh giới thuần

`reduceEditor` không gọi `HttpClient`, `sessionStorage`, Router, `Date.now()`, `Signal.set()` hoặc `console.log()`. Khi cùng state/action, nó cho cùng kết quả.

- **Reset** là nhánh `scopeChanged` và `discardDraft`.
- **Restore** là nhánh `restoreDraft` với guard scope/revision.
- **Persist** hoàn toàn **không nằm trong reducer**; đây là công việc của lớp điều phối sau một event.
- **Save** có action bắt đầu/thành công/thất bại, nhưng việc gửi PATCH nằm bên ngoài.

Đừng chuyển việc ghi storage vào `computed()`: computed phải là phép dẫn xuất. `effect()` có thể đồng bộ Signal với API ngoài theo tài liệu Angular, nhưng **persist mọi lần Signal chạy** không tương đương chính sách “chỉ ghi bản nháp có ý nghĩa”; phần 10 giải thích vì sao ví dụ chọn cách explicit.

## 7. Chọn nơi lưu: URL, RAM, sessionStorage, localStorage hay server?

Các công cụ có tuổi thọ và ý nghĩa khác nhau.

| Nơi lưu | Phạm vi và tuổi thọ thường gặp | Hợp với | Cần chú ý |
| --- | --- | --- | --- |
| Signal/Store RAM | Trong owner đang sống | Loading, form state, tạm chọn | Mất khi reload; route reuse có thể giữ |
| URL query params | Theo đường dẫn/history/share link | Search, filter, page, sort | Không đặt secret; URL có thể bị log/chia sẻ |
| `sessionStorage` | Theo origin và phiên tab; thường qua reload | Bản nháp ngắn hạn không quá nhạy cảm | Không được coi là kho dữ liệu bền tuyệt đối |
| `localStorage` | Theo origin, còn qua lần mở browser | Preference nhỏ, layout | Dữ liệu chia sẻ giữa tab; quota; XSS |
| IndexedDB | Kho bất đồng bộ có cấu trúc trong browser | Bản nháp lớn, offline queue, attachment metadata | Migration, transaction, quota, đồng bộ |
| Backend | Nguồn dữ liệu giữa thiết bị | Bản ghi đã lưu, bản nháp server | Auth, version, conflict, retry và API |

**Không có một nơi lưu tối ưu cho mọi state.** `localStorage` không phải database nghiệp vụ, và `sessionStorage` không bảo đảm xóa sạch trong mọi cơ chế session restore của trình duyệt.

Trong ví dụ chính, ta chọn **`sessionStorage`** cho **tiêu đề bản nháp ngắn**, tối đa **24 giờ**, theo khóa entity. Đó chỉ là một chính sách minh họa; production cần cân nhắc độ nhạy cảm của nội dung và yêu cầu sản phẩm.

### Không serialize toàn bộ application state

Phản ví dụ:

```ts
// Không nên áp dụng máy móc:
localStorage.setItem('all-state', JSON.stringify(storeSnapshot));
```

`storeSnapshot` có thể chứa token, dữ liệu quyền, cache server, thông báo lỗi, các cờ request đang chạy, entity từ tài khoản cũ và nhiều field vốn không được lưu.

Chọn một **allowlist** nhỏ:

```ts
interface DraftPayload {
  readonly title: string;
  readonly baseRevision: number;
}
```

Persist `title` và `baseRevision`, **không** persist `loading/error`, object HTTP, Observable, effect/subscription hoặc toàn bộ `Course` từ server.

## 8. Định dạng lưu có version, TTL và scope key

Một object JSON cũ không nên được `as DraftPayload` rồi áp ngay vào UI. Dữ liệu trong browser storage có thể bị sửa, lỗi, thuộc schema trước hoặc quá hạn.

Ta dùng envelope:

```ts
// session-draft.repository.ts
export interface DraftPayload {
  readonly title: string;
  readonly baseRevision: number;
}

export interface DraftEnvelope {
  readonly schemaVersion: 2;
  readonly entityId: string;
  readonly savedAt: number;
  readonly expiresAt: number;
  readonly draft: DraftPayload;
}
```

Ý nghĩa:

- `schemaVersion`: biết cách decode dữ liệu; không nhầm với revision server.
- `entityId`: xác nhận payload thuộc đúng entity đã yêu cầu.
- `savedAt`/`expiresAt`: phục vụ hạn dùng.
- `baseRevision`: phiên bản **server** tại lúc người dùng bắt đầu sửa.
- `draft.title`: dữ liệu thực sự muốn phục hồi.

Ví dụ một bản lưu hợp lệ:

```json
{
  "schemaVersion": 2,
  "entityId": "A",
  "savedAt": 1890000000000,
  "expiresAt": 1890086400000,
  "draft": {
    "title": "Angular nâng cao",
    "baseRevision": 8
  }
}
```

Các mốc thời gian trong JSON là dữ liệu minh họa. Khi ghi thật, repository tạo chúng bằng đồng hồ tại **lớp side effect**.

### Khóa lưu phải chứa identity

```ts
export function draftStorageKey(entityId: string): string {
  return 'course-draft:v2:' + encodeURIComponent(entityId);
}
```

Không dùng một key chung như `'currentDraft'` cho mọi khóa học; điều đó khiến bản nháp A rất dễ được restore vào B.

Nếu có nhiều tài khoản hoặc workspace, mở rộng key bằng identity của namespace; tránh lộ thông tin nhạy cảm trong tên key và bắt buộc clear dữ liệu phù hợp khi logout. `encodeURIComponent` chỉ hỗ trợ biểu diễn key, **không mã hóa bảo mật**.

### TTL không phải bảo mật

Hạn 24 giờ là **chính sách UX/lưu trữ**. Nếu dữ liệu nhạy cảm không được phép persist, đừng lưu nó rồi tin rằng TTL sẽ bảo vệ: bản ghi vẫn có thể tồn tại cho tới khi được đọc/xóa, và JavaScript cùng origin có thể truy cập.

## 9. Decode phải kiểm tra shape; không tin JSON như TypeScript

Một kiểu `as DraftEnvelope` chỉ là lời hứa với compiler, không kiểm tra runtime.

```ts
// Tiếp tục trong session-draft.repository.ts
type DecodeResult =
  | { readonly kind: 'found'; readonly envelope: DraftEnvelope }
  | { readonly kind: 'none' }
  | { readonly kind: 'invalid' }
  | { readonly kind: 'expired' };

function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null
    && typeof value === 'object'
    && !Array.isArray(value);
}

export function decodeDraft(
  raw: string | null,
  expectedEntityId: string,
  now: number,
): DecodeResult {
  if (raw === null) {
    return { kind: 'none' };
  }

  let parsed: unknown;

  try {
    parsed = JSON.parse(raw);
  } catch {
    return { kind: 'invalid' };
  }

  if (!isRecord(parsed) || !isRecord(parsed['draft'])) {
    return { kind: 'invalid' };
  }

  const draft = parsed['draft'];

  if (
    parsed['schemaVersion'] !== 2
    || parsed['entityId'] !== expectedEntityId
    || typeof parsed['savedAt'] !== 'number'
    || !Number.isFinite(parsed['savedAt'])
    || typeof parsed['expiresAt'] !== 'number'
    || !Number.isFinite(parsed['expiresAt'])
    || parsed['expiresAt'] <= parsed['savedAt']
    || typeof draft['title'] !== 'string'
    || draft['title'].length > 200
    || typeof draft['baseRevision'] !== 'number'
    || !Number.isSafeInteger(draft['baseRevision'])
    || draft['baseRevision'] < 0
  ) {
    return { kind: 'invalid' };
  }

  const envelope: DraftEnvelope = {
    schemaVersion: 2,
    entityId: expectedEntityId,
    savedAt: parsed['savedAt'],
    expiresAt: parsed['expiresAt'],
    draft: {
      title: draft['title'],
      baseRevision: draft['baseRevision'],
    },
  };

  return envelope.expiresAt <= now
    ? { kind: 'expired' }
    : { kind: 'found', envelope };
}
```

**Chính sách tại ranh giới:** chỉ dữ liệu có đúng schema và entity mới đi vào app state. Bản sai schema/hết hạn sẽ được loại và xóa có kiểm soát.

### Versioning có ba lựa chọn

1. **Reject version cũ** và bắt đầu fresh (đơn giản nhất, chấp nhận mất draft cũ).
2. **Migrate** từ v1 → v2 bằng hàm thuần được test, giữ thông tin có thể khôi phục.
3. **Giữ riêng draft cũ để người dùng export**, rồi tạo dữ liệu phiên bản mới.

Trong demo, `schemaVersion !== 2` bị coi `invalid`. Nếu nâng cấp sản phẩm thực, nên quyết định migration **trước khi deploy** để không làm mất bản nháp người dùng ngoài ý muốn.

**Một bản nháp có thể tạm thời không hợp lệ để submit.** Chẳng hạn người dùng xóa toàn bộ tiêu đề rồi đang nhập lại: `draft.title === ''` vẫn là một trạng thái chỉnh sửa có thể cần khôi phục. Vì vậy decoder cho phép chuỗi rỗng nhưng giới hạn độ dài, còn `canSave`/validation ở tầng giao diện **không cho gửi PATCH với tiêu đề rỗng**. Đừng dùng điều kiện validation của bản ghi đã lưu trên server để vô tình làm mất nội dung bản nháp đang soạn.

## 10. Repository thích nghi SSR và lỗi storage

`window.sessionStorage` chỉ tồn tại ở browser, có thể bị chặn bởi thiết lập riêng tư, chính sách trình duyệt hoặc throw khi vượt quota. Dù `getItem()` thông thường là đồng bộ, **nó không phải thao tác chắc chắn thành công**.

Tạo một adapter duy nhất, kiểm tra nền tảng:

```ts
// session-draft.repository.ts
import { Injectable, PLATFORM_ID, inject } from '@angular/core';
import { isPlatformBrowser } from '@angular/common';

const DRAFT_TTL_MS = 24 * 60 * 60 * 1000;

export type ReadDraftResult =
  | DecodeResult
  | { readonly kind: 'unavailable' };

@Injectable({ providedIn: 'root' })
export class SessionDraftRepository {
  private readonly platformId = inject(PLATFORM_ID);

  private getStorage(): Storage | null {
    if (!isPlatformBrowser(this.platformId)) {
      return null;
    }

    try {
      return window.sessionStorage;
    } catch {
      return null;
    }
  }

  read(entityId: string): ReadDraftResult {
    const storage = this.getStorage();
    if (storage === null) {
      return { kind: 'unavailable' };
    }

    const key = draftStorageKey(entityId);

    try {
      const raw = storage.getItem(key);
      const result = decodeDraft(raw, entityId, Date.now());

      if (result.kind === 'invalid' || result.kind === 'expired') {
        // Dọn riêng dữ liệu thuộc key này, không clear toàn origin.
        try { storage.removeItem(key); } catch {}
      }

      return result;
    } catch {
      return { kind: 'unavailable' };
    }
  }

  write(entityId: string, draft: DraftPayload): boolean {
    if (
      draft.title.length > 200
      || !Number.isSafeInteger(draft.baseRevision)
      || draft.baseRevision < 0
    ) {
      return false;
    }

    const storage = this.getStorage();
    if (storage === null) {
      return false;
    }

    const now = Date.now();

    const envelope: DraftEnvelope = {
      schemaVersion: 2,
      entityId,
      savedAt: now,
      expiresAt: now + DRAFT_TTL_MS,
      draft,
    };

    try {
      storage.setItem(
        draftStorageKey(entityId),
        JSON.stringify(envelope),
      );
      return true;
    } catch {
      // SecurityError, QuotaExceededError và lỗi khác:
      // UI vẫn cho phép sửa trong RAM, nhưng không báo "đã lưu nháp".
      return false;
    }
  }

  remove(entityId: string): boolean {
    const storage = this.getStorage();
    if (storage === null) {
      return false;
    }

    try {
      storage.removeItem(draftStorageKey(entityId));
      return true;
    } catch {
      return false;
    }
  }
}
```

**Những đặc điểm đáng chú ý:**

- `isPlatformBrowser` ngăn truy cập `window` khi SSR.
- Getter `sessionStorage` và các thao tác đọc/ghi/xóa được bọc `try/catch`.
- Storage **chỉ lưu allowlist** từ `DraftPayload`.
- `write()` trả `boolean`: caller không được tuyên bố bản nháp đã được lưu bền nếu thao tác thất bại.
- `read()` phân biệt không có dữ liệu, hỏng, hết hạn và storage không khả dụng.
- `remove()` chỉ xóa đúng key entity; không dùng `sessionStorage.clear()` vì có thể xóa dữ liệu không thuộc feature.

`Date.now()` nằm trong adapter side effect, **không nằm trong reducer thuần**. Unit test của `decodeDraft` truyền `now` cố định nên kiểm tra TTL không cần mock đồng hồ.

Trong production, có thể thêm logging có kiểm soát về **loại lỗi storage**, tránh ghi nội dung draft ra telemetry.

## 11. Tại sao không persist state bằng mọi lần `effect()` chạy?

Angular cho phép dùng `effect()` để đồng bộ Signals với API ngoài như local/session storage. Tuy nhiên, một effect chạy mỗi khi bất kỳ Signal được đọc trong effect thay đổi có thể ghi **nhiều trạng thái không nên lưu**:

```ts
// PHẢN VÍ DỤ: quá rộng và khó kiểm soát thứ tự rehydration.
effect(() => {
  sessionStorage.setItem('editor', JSON.stringify(this.state()));
});
```

Các vấn đề:

- Chạy ít nhất một lần, có thể ghi **state mặc định** trước khi restore và xóa nhầm draft cũ.
- Persist cả `loading`, `error`, entity/cache, thay vì chỉ bản nháp.
- Không xử lý SSR và quota.
- Không có TTL, schema version, entity key.
- Có thể ghi sau một reset/discard mà chưa rõ muốn **xóa** hay **ghi state mới**.
- `effect` được lên lịch theo cơ chế change detection; không phải biện pháp đảm bảo ghi đồng bộ trước navigation/refresh.
- Nếu đọc/ghi qua Signal khác trong effect, dễ tạo phụ thuộc hoặc vòng đồng bộ không cần thiết.

**Không phải `effect` luôn sai.** Với preference đơn giản có owner rõ, nó rất phù hợp. Nhưng phải có cơ chế **gating sau hydration**, allowlist, guard nền tảng và cleanup. Trong ví dụ bản nháp có route, server revision và chính sách discard/save, ta chọn **persist từ event edit đã phân loại**, không persist mọi snapshot state.

### Mẫu có thể dùng cho preference đơn giản

```ts
// Ý tưởng bên trong component/service Angular (chỉ dành cho browser):
readonly layout = signal<'grid' | 'list'>('grid');

constructor() {
  // Sau khi đã restore preference hợp lệ từ adapter.
  effect(() => {
    const next = this.layout();
    this.preferenceStore.writeLayout(next);
  });
}
```

Mẫu này giả định `preferenceStore` đã xử lý SSR và lỗi storage. Nó **không** phù hợp nếu cần xác nhận backend hoặc ghi nháp có conflict theo từng entity mà thiếu policy bổ sung.

## 12. Lưu nháp theo event với `debounceTime` và flush đúng thời điểm

Ghi storage ở mỗi phím gõ có thể tốn chi phí không cần thiết. Một pipeline phổ biến:

```ts
editEvents$.pipe(
  debounceTime(300),
).subscribe(draft => repository.write(...));
```

Nhưng khi người dùng nhập ở A rồi đổi sang B **trước 300 ms**, event A đang chờ sẽ bị thay bởi event B, hoặc component bị hủy khiến ghi A chưa xảy ra. Điều này gây mất bản nháp dù đã bật “lưu tự động”.

Cần kết hợp hai cơ chế:

1. **Debounce** các event edit trong lúc vẫn ở cùng entity.
2. **Flush** bản nháp hiện hành ngay trước khi đổi entity hoặc destroy, theo chính sách.

```text
t=0ms:  mở A, title='Angular'
t=50:   gõ 'Angular nâng cao' → lên lịch ghi sau 300 ms
t=100:  đi B → flush nháp A ngay, rồi reset state thành B
t=350:  event debounce A nếu còn đến → guard scope/generation chặn
```

### Payload ghi phải chứa owner

```ts
interface PendingDraftWrite {
  readonly entityId: string;
  readonly generation: number;
  readonly title: string;
  readonly baseRevision: number;
}
```

Trước khi ghi một event sau debounce, kiểm tra rằng:

- Entity hiện hành vẫn là entity của event.
- Generation vẫn khớp.
- Draft title hiện tại còn bằng title trong event.
- Server revision vẫn bằng base revision.
- State còn `ready` và thực sự `dirty`.

Nếu không, event đã cũ và **không được viết đè storage**.

### Khi user sửa title trở lại bằng title server

`dirty` trở lại `false`. Chính sách demo: **xóa bản nháp đã lưu** của entity đó thay vì ghi một bản nháp vô nghĩa giống server. Nếu event write cũ còn nằm trong debounce, guard `dirty` chặn nó khi chạy muộn.

### Flush không phải bảo đảm tuyệt đối

`sessionStorage` đồng bộ trong browser nên flush có thể thực hiện ngay tại event đổi route/destroy. Nhưng nếu storage không khả dụng hoặc trình duyệt/crash trước thời điểm flush, dữ liệu vẫn có thể mất. Với yêu cầu bảo đảm cao hơn, nên persist thường xuyên hoặc dùng server draft với xác nhận. **Không hứa “không thể mất dữ liệu”** chỉ vì có debounce và flush.

## 13. Component Angular hoàn chỉnh: load → restore → edit → persist → save

Ví dụ kết hợp `ActivatedRoute.paramMap`, Signals, RxJS, `HttpClient` và repository ở phần 8–10. Component sở hữu state editor local; repository sở hữu side effect storage. Dùng một Route config `courses/:courseId`.

### 13.1. Component

```ts
// course-draft.component.ts
import { isPlatformBrowser } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import {
  Component, DestroyRef, PLATFORM_ID, computed, inject, signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute } from '@angular/router';
import {
  Subject, catchError, concat, debounceTime, distinctUntilChanged,
  filter, map, of, switchMap,
} from 'rxjs';

import {
  type Course,
  type EditorAction,
  type EditorState,
  initialEditorState,
  reduceEditor,
} from './course-draft-state';
import { SessionDraftRepository } from './session-draft.repository';

interface PendingDraftWrite {
  readonly entityId: string;
  readonly generation: number;
  readonly title: string;
  readonly baseRevision: number;
}

@Component({
  selector: 'app-course-draft',
  standalone: true,
  template: `
    @if (state(); as vm) {
      @switch (vm.kind) {
        @case ('unbound') {
          <p>Chưa chọn khóa học.</p>
        }
        @case ('loading') {
          <p>Đang tải khóa học {{ vm.entityId }}...</p>
        }
        @case ('loadError') {
          <p role="alert">{{ vm.message }}</p>
        }
        @case ('ready') {
          <h1>{{ vm.server.title }}</h1>
          <p>Đang chỉnh khóa học {{ vm.entityId }}</p>

          <label for="draft-title">Tiêu đề bản nháp</label>
          <input
            id="draft-title"
            maxlength="200"
            [value]="vm.draftTitle"
            [disabled]="vm.saveStatus === 'saving'"
            (input)="onTitleInput($event)"
          />

          <button
            type="button"
            [disabled]="!canSave()"
            (click)="saveTitle()"
          >{{ vm.saveStatus === 'saving' ? 'Đang lưu...' : 'Lưu' }}</button>

          <button
            type="button"
            [disabled]="vm.saveStatus === 'saving'"
            (click)="discardDraft()"
          >Hủy bản nháp</button>

          @if (vm.recovery === 'restored') {
            <p role="status">Đã khôi phục bản nháp của khóa học này.</p>
          }
          @if (vm.recovery === 'conflict') {
            <p role="alert">
              Bản nháp lưu trên thiết bị thuộc phiên bản cũ.
              Chưa tự áp bản nháp lên dữ liệu mới từ máy chủ.
            </p>
          }
          @if (vm.saveMessage) {
            <p [attr.role]="vm.saveStatus === 'error' ? 'alert' : null">
              {{ vm.saveMessage }}
            </p>
          }
        }
      }
    }

    @if (storageWarning()) {
      <p role="alert">{{ storageWarning() }}</p>
    }
  `,
})
export class CourseDraftComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly http = inject(HttpClient);
  private readonly drafts = inject(SessionDraftRepository);
  private readonly destroyRef = inject(DestroyRef);
  private readonly isBrowser = isPlatformBrowser(inject(PLATFORM_ID));

  private readonly stateWritable = signal<EditorState>(
    initialEditorState,
  );
  private readonly pendingWrites = new Subject<PendingDraftWrite>();
  private nextGeneration = 0;

  readonly state = this.stateWritable.asReadonly();
  readonly storageWarning = signal<string | null>(null);

  readonly isDirty = computed(() => {
    const s = this.state();
    return s.kind === 'ready' && s.draftTitle !== s.server.title;
  });

  readonly canSave = computed(() => {
    const s = this.state();
    return s.kind === 'ready'
      && s.saveStatus !== 'saving'
      && this.isDirty()
      && s.draftTitle.trim().length > 0
      && s.draftTitle.length <= 200;
  });

  constructor() {
    // Debounce chỉ ghi bản nháp vẫn còn thuộc owner hiện hành.
    this.pendingWrites.pipe(
      debounceTime(300),
      filter(write => {
        const s = this.state();

        return s.kind === 'ready'
          && s.entityId === write.entityId
          && s.generation === write.generation
          && s.server.revision === write.baseRevision
          && s.draftTitle === write.title
          && this.isDirty();
      }),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(write => {
      if (!this.drafts.write(write.entityId, {
        title: write.title,
        baseRevision: write.baseRevision,
      })) {
        this.storageWarning.set(
          'Không lưu được bản nháp trên thiết bị; chỉ còn trong trang đang mở.',
        );
      }
    });

    // Mỗi identity mới: flush nháp cũ, reset, GET, rồi restore.
    this.route.paramMap.pipe(
      map(params => params.get('courseId')),
      distinctUntilChanged(),
      switchMap(entityId => {
        this.flushIfDirty(this.state());
        this.storageWarning.set(null);

        const generation = ++this.nextGeneration;
        const changed: EditorAction = {
          type: 'scopeChanged',
          entityId,
          generation,
        };

        if (entityId === null) {
          return of<EditorAction>(changed);
        }

        return concat(
          of<EditorAction>(changed),
          this.http.get<Course>(
            '/api/courses/' + encodeURIComponent(entityId),
          ).pipe(
            map((course): EditorAction => ({
              type: 'loadSucceeded',
              entityId,
              generation,
              course,
            })),
            catchError(() => of<EditorAction>({
              type: 'loadFailed',
              entityId,
              generation,
              message: 'Không tải được khóa học.',
            })),
          ),
        );
      }),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(action => {
      this.dispatch(action);

      if (action.type === 'loadSucceeded') {
        this.tryRestore(action.entityId, action.generation);
      }
    });

    // Hạn chế mất event cuối khi component thật sự bị destroy.
    this.destroyRef.onDestroy(() => this.flushIfDirty(this.state()));
  }

  private dispatch(action: EditorAction): void {
    this.stateWritable.update(previous =>
      reduceEditor(previous, action),
    );
  }

  private flushIfDirty(s: EditorState): void {
    if (
      !this.isBrowser
      || s.kind !== 'ready'
      || s.draftTitle === s.server.title
    ) {
      return;
    }

    const ok = this.drafts.write(s.entityId, {
      title: s.draftTitle,
      baseRevision: s.server.revision,
    });

    if (!ok) {
      this.storageWarning.set(
        'Không thể lưu bản nháp khi rời thực thể hiện tại.',
      );
    }
  }

  private tryRestore(
    entityId: string,
    generation: number,
  ): void {
    const s = this.state();

    if (
      s.kind !== 'ready'
      || s.entityId !== entityId
      || s.generation !== generation
    ) {
      return; // Load cũ; không đọc và áp bản nháp cho owner mới.
    }

    const result = this.drafts.read(entityId);

    if (result.kind === 'found') {
      this.dispatch({
        type: 'restoreDraft',
        entityId,
        generation,
        title: result.envelope.draft.title,
        baseRevision: result.envelope.draft.baseRevision,
      });
    } else if (result.kind === 'unavailable' && this.isBrowser) {
      this.storageWarning.set(
        'Không thể truy cập kho bản nháp trong phiên này.',
      );
    }
  }

  editTitle(value: string): void {
    this.dispatch({ type: 'editTitle', title: value });
    const s = this.state();

    if (s.kind !== 'ready' || s.saveStatus === 'saving') {
      return;
    }

    if (s.draftTitle === s.server.title) {
      this.drafts.remove(s.entityId);
      return;
    }

    this.pendingWrites.next({
      entityId: s.entityId,
      generation: s.generation,
      title: s.draftTitle,
      baseRevision: s.server.revision,
    });
  }

  onTitleInput(event: Event): void {
    this.editTitle((event.target as HTMLInputElement).value);
  }

  discardDraft(): void {
    const s = this.state();
    if (s.kind !== 'ready' || s.saveStatus === 'saving') {
      return;
    }

    this.dispatch({ type: 'discardDraft' });
    this.drafts.remove(s.entityId);
    this.storageWarning.set(null);
  }

  saveTitle(): void {
    const s = this.state();

    if (
      s.kind !== 'ready'
      || !this.canSave()
    ) {
      return;
    }

    const entityId = s.entityId;
    const generation = s.generation;
    const title = s.draftTitle;

    this.dispatch({
      type: 'saveStarted',
      entityId,
      generation,
    });

    this.http.patch<Course>(
      '/api/courses/' + encodeURIComponent(entityId),
      { title, baseRevision: s.server.revision },
    ).pipe(
      takeUntilDestroyed(this.destroyRef),
    ).subscribe({
      next: updated => {
        const current = this.state();

        // Không cho response lưu A sửa editor B, hoặc A lượt cũ.
        if (
          current.kind !== 'ready'
          || current.entityId !== entityId
          || current.generation !== generation
          || current.saveStatus !== 'saving'
        ) {
          return;
        }

        if (updated.id !== entityId) {
          this.dispatch({
            type: 'saveFailed',
            entityId,
            generation,
            message: 'Máy chủ trả dữ liệu không khớp thực thể.',
          });
          return;
        }

        this.dispatch({
          type: 'saveSucceeded',
          entityId,
          generation,
          course: updated,
        });

        // Chỉ xóa nháp khi server xác nhận và owner vẫn là entity đó.
        this.drafts.remove(entityId);
      },
      error: () => {
        this.dispatch({
          type: 'saveFailed',
          entityId,
          generation,
          message: 'Lưu thất bại. Bản nháp vẫn được giữ.',
        });
      },
    });
  }
}
```

### 13.2. Tại sao mỗi thao tác được đặt ở vị trí này?

| Sự kiện | Hàm chuyển trạng thái | Side effect ngoài reducer |
| --- | --- | --- |
| Route đổi A → B | `scopeChanged(B, gen)` reset editor | Flush draft A rồi hủy GET A, gửi GET B |
| GET B thành công | `loadSucceeded(B, gen, course)` | Thử đọc draft B và phát `restoreDraft` |
| Người dùng gõ title | `editTitle(title)` | Debounce ghi một `DraftPayload` có owner |
| Hủy bản nháp | `discardDraft` | `repository.remove(B)` |
| Bấm Lưu | `saveStarted` | `HttpClient.patch(...)` |
| PATCH thành công | `saveSucceeded` | Xóa draft storage của owner hiện hành |
| PATCH lỗi | `saveFailed` | Giữ draft, không xóa storage |
| Component destroy | Không cần action mới | Flush draft còn dirty, teardown subscription |

**Trong ví dụ, `GET` trả `Course` có cả `id`, `title`, `revision`; `PATCH` thành công trả một `Course` canonical đầy đủ.** Nếu backend chỉ trả status hoặc một phần object, phải đọc lại course hoặc xử lý response theo hợp đồng API thật — không tự giả định revision mới.

### 13.3. Cần chính sách riêng khi rời trang lúc đang lưu

`takeUntilDestroyed` dọn PATCH khi component bị destroy, nhưng abort phía client **không chắc server đã rollback**. Nếu người dùng điều hướng A → B mà component được tái sử dụng, PATCH A trong ví dụ **có thể tiếp tục chạy**. Guard ID/generation bảo vệ UI B; nó không biến mutation thành exactly-once.

Nếu thao tác lưu phải hoàn thành dù rời editor, đưa mutation sang một service/job manager có owner dài hơn component; dùng `mutationId` và state theo entity để cập nhật đúng kết quả. Với thao tác quan trọng, cần backend hỗ trợ idempotency, revision/ETag và xử lý trường hợp phản hồi bị mất.

Demo chọn chính sách an toàn **không cho response cũ chỉnh state mới**, nhưng không thay thế một thiết kế mutation bền vững toàn ứng dụng.

## 14. Những ranh giới giữa reset RAM và xóa bản nháp lưu bền

Có nhiều sự kiện cùng mang tên “reset” nhưng kết quả phải khác nhau:

| Sự kiện | State RAM | Session draft của entity | Server |
| --- | --- | --- | --- |
| A → B | Reset editor sang B | Giữ A theo khóa A; có thể restore sau | Không thay đổi |
| Refresh A | Tạo editor mới | Đọc lại draft A sau GET/kiểm version | Đọc dữ liệu canonical |
| Người dùng bấm **Hủy bản nháp** | Draft = server title | **Xóa bản nháp A** | Không đổi |
| User gõ title rồi quay về title server | `dirty=false` | Xóa draft không còn ý nghĩa | Không đổi |
| PATCH thành công | Server/draft cập nhật canonical | Xóa draft cũ | Đã thay đổi |
| PATCH lỗi | Giữ draft, hiển thị lỗi | Giữ draft để khôi phục | Chưa rõ đã ghi nếu network timeout |
| Server revision không còn khớp | Giữ title server, `recovery=conflict` | Chưa tự áp; quyết định xử lý | Server là nguồn chân lý |
| Logout | Không giữ editor của tài khoản cũ | Xóa/khóa draft theo tài khoản | Kết thúc phiên theo auth flow |
| Hết TTL | Fresh state | Loại bản lưu hết hạn | Không đổi |

Với trường hợp conflict, ví dụ chỉ hiện cảnh báo và không tự restore. Trong sản phẩm thật, nên có một **màn hình so sánh** “bản nháp trên thiết bị” với “bản từ server”, cho phép copy thủ công hoặc giải quyết xung đột. **Không tự ghi đè dữ liệu mới của server bằng bản nháp thuộc revision cũ.**

### Xử lý UX trước khi bỏ thay đổi

Nếu sản phẩm quy định **không được tự mất draft**, guard/dialog xác nhận nên diễn ra **trước khi route được chấp nhận**, thay vì reset rồi hỏi sau. Đặc biệt, param-only navigation trên cùng route config không nhất thiết có cùng hành vi `CanDeactivate` như điều hướng sang route khác; cần kiểm thử chính xác. Chính sách ví dụ này giữ A trong session storage để giảm nguy cơ mất dữ liệu khi chuyển B.

## 15. Hạn chế quan trọng: khôi phục theo revision không phải merge

Giả sử:

```text
t0: Server Course A revision 8, title="Angular"
t1: User nhập "Angular nâng cao", draft lưu baseRevision=8
t2: Người khác chỉnh A lên revision 9
t3: User reload trang, GET A nhận revision 9
```

Nếu tự áp draft có `baseRevision=8` lên form của revision 9, người dùng có thể hiểu nhầm đó là nội dung server hiện tại và vô tình ghi đè cập nhật mới.

Chính sách demo:

```ts
if (draft.baseRevision === server.revision) {
  // Có thể restore mà không tự biết có conflict từ revision.
} else {
  // Không tự áp; đưa vào trạng thái cần xem xét/đối chiếu.
}
```

Điều này **không bảo đảm không bao giờ conflict**: server revision có thể thay đổi **sau** khi GET và trước lúc PATCH. Vì vậy PATCH cần optimistic concurrency ở phía backend:

```ts
this.http.patch<Course>(
  `/api/courses/${encodeURIComponent(entityId)}`,
  {
    title: draftTitle,
    baseRevision: serverRevision,
  },
);
```

Server phải **thực sự kiểm tra** `baseRevision` và trả lỗi như `409 Conflict` hoặc `412 Precondition Failed` khi dữ liệu đã thay đổi. Nếu backend không hỗ trợ kiểm tra version, gửi số revision trong payload **không tự tạo ra bảo đảm** chống lost update.

Với API dùng ETag, có thể dùng `If-Match` thay cho field `baseRevision`, nhưng chỉ khi server hỗ trợ hợp đồng đó.

### Khi `save` timeout, đừng retry mù

Mất response không chứng minh server chưa lưu. Retry PATCH/POST thiếu idempotency có thể tạo mutation lặp. Với kết quả không chắc chắn:

1. Giữ draft để người dùng không mất nhập liệu.
2. Tải lại trạng thái canonical nếu cần đối chiếu.
3. Dựa vào revision/mutation ID/idempotency key theo hợp đồng backend.
4. Chỉ gửi lại lệnh ghi khi policy cho phép.

Storage và Signals giúp giữ UX, không giải quyết hoàn toàn tính nhất quán phân tán.

## 16. SSR, hydration và các nguồn trạng thái bất đồng bộ

Trong ứng dụng Angular có SSR, phần server **không thể truy cập browser storage**. Nếu render HTML server với giá trị mặc định, rồi client khôi phục layout/draft khác, có thể tạo **thay đổi giao diện khi hydrate**.

### Tránh truy cập browser API ngay ở field initializer

Không nên:

```ts
// SAI trên server, có thể throw khi dùng SSR:
readonly layout = signal(localStorage.getItem('layout') ?? 'grid');
```

Nên đưa qua adapter có `isPlatformBrowser`, như `SessionDraftRepository`, và đọc storage ở một giai đoạn kiểm soát.

### Hai chiến lược hiển thị

**Chiến lược A — ổn định trước, khôi phục sau:** SSR render skeleton/state `loading`, client kiểm tra storage rồi hiển thị editor. Dễ tránh mismatch, đổi lại người dùng có thể thấy loading ngắn.

**Chiến lược B — đồng bộ giá trị ban đầu từ server:** nếu cần SSR hiển thị preference, server có thể đọc một nguồn hợp lệ như user profile/cookie theo policy rồi gửi state ban đầu cho client qua cơ chế hydration phù hợp. Sau đó client chỉ áp storage nếu không xung đột.

Không bắt buộc app phải có SSR mới dùng adapter: thiết kế này còn giúp unit test không phụ thuộc global `window`.

### IndexedDB hoặc server draft có restore bất đồng bộ

Khi restore không còn đồng bộ, phải quản lý cancellation:

```ts
interface RestoreAttempt {
  readonly entityId: string;
  readonly generation: number;
}
```

Nếu restore A đang chạy rồi route đổi sang B, **không áp restore A** sau khi B đã được chọn. Có thể dùng `switchMap` nếu nguồn hỗ trợ hủy hoặc **guard theo entity/generation** trước khi dispatch action. Nếu restore đến sau khi người dùng đã sửa B, nhánh reducer `restoreDraft` còn kiểm tra `draftTitle === server.title` để tránh đè nội dung mới.

**Không lưu một cờ `hydrated=true` duy nhất cho toàn app** nếu các entity có thể được restore độc lập; cần trạng thái readiness theo scope.

## 17. Đăng xuất, nhiều tài khoản, nhiều tab và bảo mật

Persist state mở ra nhiều đường truy cập mà state RAM không có.

### 17.1. Đăng xuất và chuyển tài khoản

Nếu máy được dùng chung, bản nháp A của tài khoản cũ không được tự xuất hiện ở tài khoản mới có course ID trùng.

Chính sách cần có:

- Namespace key theo một **định danh scope an toàn** (tài khoản/workspace), không chỉ entity ID.
- Clear key của phiên/tài khoản cũ khi logout hoặc hết quyền; không dùng `storage.clear()` bừa bãi vì cùng origin có dữ liệu feature khác.
- Trước khi restore, xác nhận user có quyền đọc entity từ server.
- Nếu logout diễn ra khi request pending, hủy các stream theo owner và reset session/auth-scoped state.
- Không ghi token, password, bí mật API, số giấy tờ hoặc nội dung nhạy cảm vào payload draft nếu chính sách không cho phép.

**Lưu ý về bảo mật:** `localStorage`/`sessionStorage` có thể truy cập bởi JavaScript cùng origin. Chúng không phải kho bí mật chống XSS. Nếu yêu cầu lưu bản nháp nhạy cảm/offline, cần đánh giá rủi ro, chính sách bảo mật và giải pháp mã hóa/quyền truy cập phù hợp; không tự tin rằng base64 hoặc TTL là đủ.

### 17.2. Nhiều tab và `storage` event

`localStorage` thường chia sẻ cùng origin giữa các tab. Khi một tab khác sửa/xóa key, tab hiện tại có thể nhận `storage` event. Nhưng event **không phát trong chính tab thực hiện ghi**.

`sessionStorage` có phạm vi tab khác, nên không thể mặc định đồng bộ draft giữa các tab bằng `storage` event. Một số trình duyệt có thể sao chép session ban đầu khi mở tab con; càng không nên coi đó là danh tính phiên đáng tin cậy.

Nếu sản phẩm cần nhiều tab chỉnh cùng entity:

- Chọn một cơ chế phối hợp rõ: `BroadcastChannel`, `storage` event, Shared Worker hoặc server revision.
- Gắn `savedAt`, phiên bản và owner để phát hiện xung đột.
- Không tự áp bản nháp từ tab khác lên form đang có thay đổi chưa lưu.
- Cho phép **thông báo “Có phiên bản mới ở tab khác”** và người dùng quyết định.
- Server vẫn cần optimistic concurrency nếu hai tab gửi PATCH gần nhau.

### 17.3. Dung lượng và lỗi thiết bị

Browser storage có giới hạn, có thể bị user xóa hoặc trình duyệt tự thu hồi trong một số điều kiện. Ứng dụng không được xem nó như cơ sở dữ liệu bền tuyệt đối.

Khi ghi thất bại, vẫn cho phép chỉnh sửa RAM và hiển thị đúng trạng thái **“chưa thể lưu bản nháp trên thiết bị”**; đừng hiển thị “Đã tự lưu” nếu repository trả `false`.

## 18. Kết hợp với NgRx: chọn đúng ranh giới restore và reducer

NgRx không thay đổi bản chất chính sách. Cách chia hợp lý:

```mermaid
flowchart LR
  R["Router: entity ID"] --> F["Facade/Effect"]
  H["HttpClient: Course từ server"] --> F
  P["Draft Repository"] --> F
  F --> A["Entity / Restore / Save action"]
  A --> D["Pure reducer"]
  D --> S["Store hoặc Signal state"]
  S --> V["Selector / computed / UI"]
  F --> P
```

- Reducer NgRx và hàm transition cục bộ đều phải **thuần**.
- Effect hoặc facade có thể đọc/ghi storage khi có action phù hợp.
- Action `restoreDraft` phải mang `entityId`, `generation` và version/revision; reducer kiểm tra owner.
- `saveSucceeded` có thể xóa draft, invalidate cache và cập nhật Store theo policy.
- State lựa chọn/layout toàn feature có thể persist ở mức feature; draft editor theo entity có thể để ở component-scoped Signal hoặc Store được key theo ID.
- Không cần NgRx chỉ vì có persistence; một component/facade nhỏ với Signals và một repository có thể đủ.

### Một luồng action điển hình

```text
enterEditor({ entityId: 'A' })
    ↓
GET Course A
    ↓
courseLoaded({ entityId:'A', revision:8, title:'Angular' })
    ↓
repository.read('A') nếu hợp lệ
    ↓
restoreDraft({ entityId:'A', baseRevision:8, title:'...' })
    ↓
Reducer áp khi owner/revision khớp
```

Nếu dùng `@ngrx/effects`, không tạo `subscribe()` bên trong Effect chỉ để dispatch lại cùng action: Effect trả một Observable actions cho NgRx quản lý. Việc ghi local storage có thể nằm ở service được gọi từ Effect, trong các callback effect phù hợp; vẫn cần đảm bảo một owner cho mỗi side effect.

### Bẫy “hydration meta-reducer” toàn cục

Một meta-reducer có thể rehydrate Store ở startup, nhưng đừng cho nó deserialize **mọi feature** tùy ý:

- Schema cần version/migration.
- Payload chỉ gồm allowlist.
- Các state `loading`, `error`, pending mutation và subscription không được khôi phục như phiên đang chạy.
- Feature chứa dữ liệu server có thể cần invalidate/refetch sau restore.
- Auth/logout phải clear namespace và chặn cross-account leak.
- Nếu URL là nguồn chân lý của filter, URL phải có ưu tiên rõ hơn persisted filter cũ.

Cơ chế meta-reducer là **cách triển khai**, không thay thế chính sách vòng đời của dữ liệu.

## 19. Unit test reducer: reset và restore đúng phạm vi

Hàm thuần có thể kiểm thử không cần Angular `TestBed`.

```ts
import {
  type Course,
  type EditorState,
  initialEditorState,
  reduceEditor,
} from './course-draft-state';

describe('reduceEditor reset/restore', () => {
  const A: Course = {
    id: 'A',
    title: 'Angular',
    revision: 8,
  };
  const B: Course = {
    id: 'B',
    title: 'RxJS',
    revision: 4,
  };

  function readyA(): EditorState {
    return reduceEditor(
      reduceEditor(initialEditorState, {
        type: 'scopeChanged',
        entityId: 'A',
        generation: 1,
      }),
      {
        type: 'loadSucceeded',
        entityId: 'A',
        generation: 1,
        course: A,
      },
    );
  }

  it('reset A→B, không để nháp A sang B', () => {
    const edited = reduceEditor(readyA(), {
      type: 'editTitle',
      title: 'Nháp A',
    });

    const switched = reduceEditor(edited, {
      type: 'scopeChanged',
      entityId: 'B',
      generation: 2,
    });

    expect(switched.kind).toBe('loading');
    expect(switched.entityId).toBe('B');
    expect('draftTitle' in switched).toBeFalse();

    const loadedB = reduceEditor(switched, {
      type: 'loadSucceeded',
      entityId: 'B',
      generation: 2,
      course: B,
    });

    expect(loadedB.kind).toBe('ready');
    if (loadedB.kind === 'ready') {
      expect(loadedB.draftTitle).toBe('RxJS');
      expect(loadedB.recovery).toBe('none');
    }
  });

  it('restore hợp lệ cho đúng revision của A', () => {
    const restored = reduceEditor(readyA(), {
      type: 'restoreDraft',
      entityId: 'A',
      generation: 1,
      title: 'Angular nâng cao',
      baseRevision: 8,
    });

    expect(restored.kind).toBe('ready');
    if (restored.kind === 'ready') {
      expect(restored.draftTitle).toBe('Angular nâng cao');
      expect(restored.recovery).toBe('restored');
    }
  });

  it('draft revision cũ không được áp vào server mới', () => {
    const conflict = reduceEditor(readyA(), {
      type: 'restoreDraft',
      entityId: 'A',
      generation: 1,
      title: 'Nháp revision 7',
      baseRevision: 7,
    });

    expect(conflict.kind).toBe('ready');
    if (conflict.kind === 'ready') {
      expect(conflict.draftTitle).toBe('Angular');
      expect(conflict.recovery).toBe('conflict');
    }
  });

  it('restore không ghi đè nội dung user vừa nhập', () => {
    const current = reduceEditor(readyA(), {
      type: 'editTitle',
      title: 'Mới nhập tại thời điểm hiện tại',
    });

    const lateRestore = reduceEditor(current, {
      type: 'restoreDraft',
      entityId: 'A',
      generation: 1,
      title: 'Bản nháp cũ trên thiết bị',
      baseRevision: 8,
    });

    expect(lateRestore).toBe(current);
  });

  it('stale A1 sau B2 rồi A3 là no-op', () => {
    const b2 = reduceEditor(readyA(), {
      type: 'scopeChanged',
      entityId: 'B',
      generation: 2,
    });
    const a3 = reduceEditor(b2, {
      type: 'scopeChanged',
      entityId: 'A',
      generation: 3,
    });

    const stale = reduceEditor(a3, {
      type: 'loadSucceeded',
      entityId: 'A',
      generation: 1,
      course: A,
    });

    expect(stale).toBe(a3);
  });

  it('discard chỉ reset về title canonical', () => {
    const edited = reduceEditor(readyA(), {
      type: 'editTitle',
      title: 'Nháp chưa lưu',
    });

    const discarded = reduceEditor(edited, {
      type: 'discardDraft',
    });

    expect(discarded.kind).toBe('ready');
    if (discarded.kind === 'ready') {
      expect(discarded.draftTitle).toBe(A.title);
      expect(discarded.recovery).toBe('none');
    }
    expect(edited.kind).toBe('ready');
    if (edited.kind === 'ready') {
      expect(edited.draftTitle).toBe('Nháp chưa lưu');
    }
  });
});
```

Điểm quan trọng: các test kiểm tra **bất biến** và **no-op** bằng identity (`toBe(previous)`), không chỉ nhìn một text cuối cùng. Reducer không gọi storage nên unit test không cần mô phỏng browser hay fake clock.

## 20. Unit test decode, TTL và storage bị hỏng

Việc khôi phục phải chịu được JSON sai và schema cũ, không chỉ happy path.

```ts
import { decodeDraft } from './session-draft.repository';

describe('decodeDraft', () => {
  const NOW = 10_000;

  const valid = JSON.stringify({
    schemaVersion: 2,
    entityId: 'A',
    savedAt: 9_000,
    expiresAt: 11_000,
    draft: {
      title: 'Angular nâng cao',
      baseRevision: 8,
    },
  });

  it('đọc envelope đúng schema và chưa hết hạn', () => {
    const result = decodeDraft(valid, 'A', NOW);

    expect(result.kind).toBe('found');
    if (result.kind === 'found') {
      expect(result.envelope.draft.title).toBe('Angular nâng cao');
      expect(result.envelope.draft.baseRevision).toBe(8);
    }
  });

  it('không nhận nháp A vào entity B', () => {
    expect(decodeDraft(valid, 'B', NOW).kind).toBe('invalid');
  });

  it('từ chối JSON không hợp lệ', () => {
    expect(decodeDraft('{bad json', 'A', NOW).kind).toBe('invalid');
  });

  it('từ chối schema version không hỗ trợ', () => {
    const v1 = JSON.stringify({
      schemaVersion: 1,
      entityId: 'A',
      savedAt: 9_000,
      expiresAt: 11_000,
      draft: { title: 'Cũ', baseRevision: 8 },
    });

    expect(decodeDraft(v1, 'A', NOW).kind).toBe('invalid');
  });

  it('không khôi phục bản nháp đã quá hạn', () => {
    expect(decodeDraft(valid, 'A', 11_000).kind).toBe('expired');
  });

  it('không khôi phục dữ liệu sai kiểu', () => {
    const invalid = JSON.stringify({
      schemaVersion: 2,
      entityId: 'A',
      savedAt: 9_000,
      expiresAt: 11_000,
      draft: { title: null, baseRevision: '8' },
    });

    expect(decodeDraft(invalid, 'A', NOW).kind).toBe('invalid');
  });

  it('không có bản lưu thì trả none', () => {
    expect(decodeDraft(null, 'A', NOW).kind).toBe('none');
  });
});
```

**Phân biệt hai loại version:** `schemaVersion` là cấu trúc storage; `baseRevision` là phiên bản dữ liệu trên server. Test đúng schema không chứng minh draft tương thích với revision hiện hành; logic đó thuộc reducer/restore policy.

### Test adapter trong môi trường không có storage

Với `SessionDraftRepository`, nên có test cấu hình `PLATFORM_ID='server'` để xác minh `read()` trả `unavailable`, `write()` trả `false`, `remove()` trả `false` mà không truy cập `window`. Trong browser test, mô phỏng `Storage` throw `QuotaExceededError` hoặc `SecurityError` để xác nhận UI không bị crash và không hiển thị thông báo “đã lưu” sai.

Đừng viết test bằng cách **xóa dữ liệu localStorage thật của toàn origin**. Dùng fake storage hoặc key namespace test riêng; dọn đúng key sau test.

## 21. Integration test: route reuse, khôi phục và hủy HTTP

`RouterTestingHarness` và `HttpTestingController` kiểm tra những điểm unit test thuần không bao phủ:

- Component thực sự **được Router tái sử dụng** khi A → B.
- GET A bị hủy bởi `switchMap` khi B được chọn.
- Draft A được flush **trước** khi state trở thành B.
- Draft B chỉ restore nếu revision khớp B.
- Lưu thành công mới xóa draft; lỗi PATCH giữ bản nháp.

### 21.1. Fake repository trong test

Thay adapter trình duyệt bằng một fake có cùng API, không cần thao tác `sessionStorage` thật.

```ts
import {
  type DraftEnvelope,
  type DraftPayload,
  type ReadDraftResult,
} from './session-draft.repository';

class FakeDraftRepository {
  readonly entries = new Map<string, DraftEnvelope>();
  readonly writes: string[] = [];
  readonly removals: string[] = [];

  read(entityId: string): ReadDraftResult {
    const envelope = this.entries.get(entityId);
    return envelope
      ? { kind: 'found', envelope }
      : { kind: 'none' };
  }

  write(entityId: string, draft: DraftPayload): boolean {
    this.writes.push(entityId);

    this.entries.set(entityId, {
      schemaVersion: 2,
      entityId,
      savedAt: 1_000,
      expiresAt: 99_000,
      draft,
    });

    return true;
  }

  remove(entityId: string): boolean {
    this.removals.push(entityId);
    this.entries.delete(entityId);
    return true;
  }
}
```

Fake bỏ qua TTL để tập trung kiểm tra **điều phối của component**; unit test `decodeDraft` ở phần 20 đã kiểm tra TTL/shape độc lập. Đây là sự phân tách mục tiêu test có chủ đích.

### 21.2. Test A → B flush bản nháp A

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';

import { CourseDraftComponent } from './course-draft.component';
import { SessionDraftRepository } from './session-draft.repository';

describe('CourseDraftComponent persistence policy', () => {
  let repo: FakeDraftRepository;

  beforeEach(() => {
    repo = new FakeDraftRepository();

    TestBed.configureTestingModule({
      imports: [CourseDraftComponent],
      providers: [
        provideRouter([
          {
            path: 'courses/:courseId',
            component: CourseDraftComponent,
          },
        ]),
        provideHttpClient(),
        provideHttpClientTesting(),
        {
          provide: SessionDraftRepository,
          useValue: repo,
        },
      ],
    });
  });

  it('A→B: flush A, reset RAM, restore đúng B', async () => {
    repo.entries.set('B', {
      schemaVersion: 2,
      entityId: 'B',
      savedAt: 1_000,
      expiresAt: 99_000,
      draft: {
        title: 'Nháp của B',
        baseRevision: 4,
      },
    });

    const harness = await RouterTestingHarness.create();
    const mock = TestBed.inject(HttpTestingController);

    const first = await harness.navigateByUrl(
      '/courses/A', CourseDraftComponent,
    );

    mock.expectOne('/api/courses/A').flush({
      id: 'A',
      title: 'Angular',
      revision: 8,
    });

    first.editTitle('Nháp của A');

    const second = await harness.navigateByUrl(
      '/courses/B', CourseDraftComponent,
    );

    expect(second).toBe(first); // Router reuse cùng config.
    expect(repo.writes).toContain('A');
    expect(repo.entries.get('A')?.draft.title).toBe('Nháp của A');
    expect(second.state().kind).toBe('loading');

    mock.expectOne('/api/courses/B').flush({
      id: 'B',
      title: 'RxJS',
      revision: 4,
    });

    const current = second.state();
    expect(current.kind).toBe('ready');

    if (current.kind === 'ready') {
      expect(current.entityId).toBe('B');
      expect(current.draftTitle).toBe('Nháp của B');
      expect(current.recovery).toBe('restored');
    }

    harness.fixture.destroy();
    mock.verify();
  });
});
```

Nếu không flush khi A → B, một edit A còn đang đợi `debounceTime(300)` có thể mất; nếu không guard owner, sự kiện ghi A đến muộn có thể ghi nhầm nội dung cho entity hiện tại.

### 21.3. Test hủy GET A khi đổi ID

Đây là một `it` thêm vào cùng `describe` của test 21.2:

```ts
it('hủy request A khi entity đổi sang B', async () => {
  const harness = await RouterTestingHarness.create();
  const mock = TestBed.inject(HttpTestingController);

  await harness.navigateByUrl('/courses/A', CourseDraftComponent);

  const oldRequest = mock.expectOne('/api/courses/A');
  expect(oldRequest.cancelled).toBeFalse();

  await harness.navigateByUrl('/courses/B', CourseDraftComponent);

  expect(oldRequest.cancelled).toBeTrue();
  mock.expectOne('/api/courses/B').flush({
    id: 'B',
    title: 'RxJS',
    revision: 4,
  });

  harness.fixture.destroy();
  mock.verify();
});
```

Khác với guard reducer, `TestRequest.cancelled` chứng minh **subscription HTTP A thực sự bị hủy**, không chỉ dữ liệu A bị bỏ qua khi render B.

### 21.4. Test lưu thành công mới xóa draft

Thêm một `it` trong bộ test:

```ts
it('PATCH thành công thì xóa draft của owner hiện hành', async () => {
  const harness = await RouterTestingHarness.create();
  const mock = TestBed.inject(HttpTestingController);

  const editor = await harness.navigateByUrl(
    '/courses/A', CourseDraftComponent,
  );

  mock.expectOne('/api/courses/A').flush({
    id: 'A',
    title: 'Angular',
    revision: 8,
  });

  editor.editTitle('Angular nâng cao');
  editor.saveTitle();

  const patch = mock.expectOne(req =>
    req.method === 'PATCH'
    && req.url === '/api/courses/A',
  );

  expect(patch.request.body).toEqual({
    title: 'Angular nâng cao',
    baseRevision: 8,
  });

  expect(repo.removals).not.toContain('A');

  patch.flush({
    id: 'A',
    title: 'Angular nâng cao',
    revision: 9,
  });

  expect(repo.removals).toContain('A');
  expect(editor.isDirty()).toBeFalse();

  harness.fixture.destroy();
  mock.verify();
});
```

Với đường lỗi, trả `409` hoặc `500`, kiểm tra `saveStatus='error'`, draft còn nguyên và repository **không được xóa bản lưu vì đường thành công**. Với timeout HTTP, phải giữ tình huống “chưa xác định server đã ghi hay chưa” như phần 15.

### Trường hợp không được bỏ qua

- Draft A còn pending khi B mở: flush A; state B không bị nhiễm.
- Draft lưu cho A có `baseRevision=7`, server A trả revision 8: không áp, `recovery='conflict'`.
- `decodeDraft` trả invalid/expired: fresh state; repository dọn key sai/hết hạn.
- `sessionStorage` không khả dụng: giao diện tiếp tục cho chỉnh trong RAM, có cảnh báo.
- `PATCH A` trả sau khi editor đang B: không cập nhật UI B.
- Component destroy khi GET đang chạy: `takeUntilDestroyed` hủy request.
- Logout sau khi mở nhiều entity: chính sách clear toàn namespace đúng tài khoản.
- Cùng ID nhưng generation khác: response cũ không được nhận.
- Đổi query parameter không đổi entity ID: không reset nháp editor.
- Nhiều tab chỉnh A: không tự áp draft từ tab khác nếu user đang sửa.

## 22. Những sai lầm phổ biến và checklist review

| Sai lầm | Hậu quả | Sửa theo chính sách |
| --- | --- | --- |
| Persist toàn bộ root state | Rò dữ liệu, restore pending/lỗi/cache cũ | Allowlist rõ từng field |
| Gọi `localStorage` ngay trong SSR render | Crash server/hydration khác | `isPlatformBrowser`, adapter |
| Reset mọi lần URL đổi | Mất draft khi chỉ đổi query/tab | Reset theo entity identity |
| Đặt `draftTitle` không kèm entity key | Draft A chảy sang B | Key và generation |
| Tạo `effect` vừa rehydrate vừa persist vô điều kiện | Có thể ghi state default đè draft cũ | Gating hoặc event-based persistence |
| Ghi sau mỗi state transition | Persist `loading/error`, nhiều I/O | Ghi theo event edit có nghĩa |
| Chỉ debounce, không flush khi rời | Mất thay đổi cuối | Flush theo policy; cảnh báo giới hạn |
| Không guard write sau debounce | Event cũ ghi trễ | So entity/gen/revision/title/dirty |
| `JSON.parse(raw) as SavedState` | Schema sai làm hỏng state | Runtime validation và version |
| Không TTL/version | Draft quá cũ được restore | Expiration, migration/reject |
| Chỉ so course ID | A1 có thể được nhận khi quay lại A3 | Guard ID + generation |
| Restore trước server GET | Ghi đè dữ liệu canonical hoặc nháy UI | Fetch → check revision → restore |
| Restore khi user đã nhập | Mất input mới | Reducer guard dirty/pending |
| Tự áp draft revision cũ | Có thể ghi đè cập nhật server | Conflict state và đối chiếu |
| Save lỗi mà xóa draft | Mất nội dung chưa lưu | Chỉ xóa sau xác nhận thành công |
| Retry POST/PATCH tự động vô hạn | Ghi lặp | Idempotency/version, chính sách retry |
| Xem `write()===false` là đã lưu | UX báo sai | Hiển thị warning RAM-only |
| Lưu secret/token trong app storage | Rủi ro khi JS cùng origin bị khai thác | Tuân thủ kiến trúc auth/security |
| Logout không xóa namespace draft | Lộ dữ liệu qua tài khoản khác | Clear đúng scope khi đổi auth |
| Hai tab cùng ghi vào một key | Lost update của draft local | Coordination + conflict UI |
| Persist filter cả URL lẫn storage không có ưu tiên | Hai nguồn chân lý | Router là owner hoặc policy precedence |
| Kiểm thử chỉ thấy title sau reload | Không biết có stale/teardown/quota | Unit decode + reducer + HTTP integration |

### Checklist trước khi merge

- [ ] Mỗi state có owner, thời gian sống, nơi lưu và sự kiện reset cụ thể.
- [ ] Có bảng thứ tự ưu tiên **URL → server → draft** hoặc một policy tương đương rõ ràng.
- [ ] Payload persisted dùng allowlist, không serialize toàn Store.
- [ ] Có namespace key theo entity/tài khoản/workspace tương ứng.
- [ ] Có schemaVersion, validation, TTL và policy migration.
- [ ] Code storage chịu được SSR, quota, security exception và JSON hỏng.
- [ ] UI không tuyên bố đã lưu bền khi ghi storage thất bại.
- [ ] Draft chỉ restore khi đúng entity/revision và chưa có sửa đổi mới.
- [ ] `discardDraft` và `saveSucceeded` xóa đúng key, không xóa tất cả.
- [ ] Debounce write có guard owner, flush khi cần và kế hoạch nếu crash/offline.
- [ ] Đổi entity hủy GET cũ; callback A không thể sửa B.
- [ ] Mutation có policy concurrency, version và owner phù hợp.
- [ ] Logout/chuyển tài khoản dọn đúng namespace và không restore trái quyền.
- [ ] Có test unit reset/restore/TTL và test route reuse/hủy HTTP.
- [ ] State derived được tính bằng `computed`, không persist `dirty`/loading như dữ liệu thật.

## 23. Bài tập thực hành: draft editor qua refresh và chuyển route

Ứng dụng có route `/courses/:courseId`, server cung cấp:

```ts
const courseA = {
  id: 'A',
  title: 'Angular',
  revision: 8,
};

const courseB = {
  id: 'B',
  title: 'RxJS',
  revision: 4,
};
```

Mỗi ca sau là **độc lập**, trừ khi có mô tả chuỗi rõ ràng. Không cộng dồn state của các ca không liên quan.

| Ca | Dữ kiện | Kết quả mong đợi |
| --- | --- | --- |
| A | Mở A, GET revision 8, không có draft | Editor có title `'Angular'`, `recovery='none'` |
| B | Mở A, GET revision 8; storage có draft A `'Angular nâng cao'` baseRevision 8 | Restore thành `'Angular nâng cao'` |
| C | Mở A, GET revision 9; storage có draft A baseRevision 8 | Không áp draft, hiển thị conflict |
| D | Đang sửa A, gõ `'Angular mới'`, đổi sang B trước 300 ms | Flush draft A; reset editor thành loading B |
| E | Ở B, callback restore/load A generation cũ đến | Không thay state B |
| F | A1 → B2 → A3, callback A1 tới sau A3 | Guard generation từ chối A1 |
| G | User bấm **Hủy bản nháp** trên A | RAM trở về server title, storage A bị xóa |
| H | PATCH A trả 200 với revision 9 | Cập nhật canonical và xóa draft A |
| I | PATCH A lỗi 409 | Giữ draft, báo lỗi, không xóa draft vì thành công giả |
| J | `sessionStorage.setItem` throw | Editor vẫn sửa trong RAM, có cảnh báo không persist |
| K | JSON thiếu `schemaVersion` hoặc `expiresAt` đã qua | Không restore, xử lý invalid/expired |
| L | Query `?tab=` đổi trong lúc vẫn ở A | Không reset draft nếu identity là path ID |
| M | Logout tài khoản thứ nhất, tài khoản hai mở A | Không tự restore draft của tài khoản trước |
| N | Hai tab cùng chỉnh A | Có chính sách phát hiện/giải quyết xung đột |
| O | GET A còn pending khi chuyển B | Hủy GET A ngay và bắt đầu GET B |

### Yêu cầu

1. Lập bảng policy cho `draftTitle`, `loading`, URL tab, layout preference và dữ liệu server.
2. Viết `EditorState` theo union và `reduceEditor` với các action `scopeChanged`, `loadSucceeded`, `restoreDraft`, `discardDraft`, `saveSucceeded`, `saveFailed`.
3. Tạo `draftStorageKey(entityId)` không cho A/B dùng chung key.
4. Viết `decodeDraft(raw, expectedEntityId, now)` kiểm schemaVersion, shape, TTL và base revision.
5. Giải thích tại sao `decodeDraft` là **hàm thuần**, còn `SessionDraftRepository.read()` là **side effect**.
6. Viết test B và C; state sau C phải giữ title canonical của server.
7. Dùng `debounceTime(300)` cho `editTitle`, đồng thời flush A khi scope đổi như D.
8. Giải thích tại sao một pending write A không được ghi nhầm vào storage B.
9. Viết test A1 → B2 → A3 dùng generation guard.
10. Viết test PATCH lỗi không xóa draft; test PATCH thành công xóa đúng key A.
11. Dùng `RouterTestingHarness` và `HttpTestingController` để kiểm tra O, bao gồm `requestA.cancelled`.
12. Nêu cách làm an toàn khi storage không khả dụng trong SSR/browser.
13. Đề xuất chính sách logout cho tài khoản dùng chung thiết bị.
14. Nếu muốn lưu bản nháp cả khi đóng tab, `sessionStorage` có còn đáp ứng không? Bạn sẽ chọn `localStorage`, IndexedDB hay server draft dựa trên tiêu chí gì?
15. Nếu dùng NgRx Store thay Signal local, những bất biến nào vẫn phải nằm trong reducer?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Draft thuộc entity, loading thuộc request, tab có thể thuộc URL, layout là preference, dữ liệu Course canonical thuộc backend.
2. Transition thuần nhận state/action; reset phải xóa draft và trạng thái tải cũ khỏi RAM.
3. Key có prefix schema và entity; production thêm namespace theo account/workspace.
4. Không `as` JSON trực tiếp; xác nhận từng trường, thời hạn, entity và version.
5. `decodeDraft` chỉ dựa trên đối số; repository truy cập storage, đồng hồ và có thể throw.
6. Base revision khớp mới restore; lệch thì conflict, không áp.
7. Flush đồng bộ trước reset, nhưng cần xử lý storage write fail và crash.
8. Guard entity/generation/title/baseRevision trước khi thực hiện side effect ghi.
9. `id==='A'` chưa đủ; `generation=1` khác `generation=3`.
10. Xóa draft chỉ sau server xác nhận đúng owner; lỗi vẫn giữ để khôi phục.
11. Khởi động GET A, điều hướng B, assert `requestA.cancelled===true`, rồi GET B.
12. Kiểm `PLATFORM_ID/isPlatformBrowser` và bọc storage trong `try/catch`.
13. Xóa namespace draft phiên trước, kiểm quyền truy cập và reset session-scoped state.
14. Xem yêu cầu qua đóng tab, offline, nhiều thiết bị, bảo mật, dung lượng và đồng bộ.
15. Identity/revision/generation guard, no mutation, reset theo policy và các trạng thái hợp lệ vẫn phải được bảo đảm.

</details>

## Ghi nhớ

**Quản lý reset, khôi phục và lưu bền state là thiết kế chính sách vòng đời, không phải chọn một API lưu trữ.** Hãy xác định scope, nguồn chân lý, thời điểm reset/restore/persist và giới hạn bảo mật cho **từng loại state**. Với Angular, dùng **Signals hoặc NgRx** làm owner state hiện hành, một **reducer thuần** để áp quy tắc reset và restore, và **repository/effect/facade** cho side effect storage/HTTP. Chỉ persist **dữ liệu allowlist có ý nghĩa**, kèm schema version, TTL, identity và server revision; không persist loading/error hay toàn Store. Khôi phục **sau khi xác minh server và owner**, không đè input mới, và xóa draft đúng lúc discard/save thành công. Khi route đổi, flush draft có kiểm soát rồi reset state và hủy request cũ; khi server/storage lỗi, giữ hành vi nhất quán và trung thực với người dùng. Kiểm thử cả **giá trị, ranh giới sở hữu, expiry, conflict và teardown**.

## Tham khảo chính thức

- [Angular — Signals](https://angular.dev/guide/signals): `signal`, `.update`, `computed` và chủ sở hữu dữ liệu phản ứng.
- [Angular — Side effects with effects](https://angular.dev/guide/signals/effect): đồng bộ API ngoài, vòng đời effect và tránh propagation giữa các Signals.
- [Angular — Read route state](https://angular.dev/guide/routing/read-route-state): `ActivatedRoute.paramMap`, query parameters và route snapshot.
- [Angular — Testing routing](https://angular.dev/guide/routing/testing): `RouterTestingHarness` và kiểm thử navigation.
- [Angular — HTTP requests](https://angular.dev/guide/http/making-requests): HTTP Observable, lifecycle và lỗi.
- [Angular — HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController` và kiểm tra request bị hủy.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `takeUntilDestroyed`, `toSignal` và ownership của subscription.
- [RxJS — debounceTime](https://rxjs.dev/api/operators/debounceTime): giới hạn tần suất ghi khi input thay đổi.
- [Web Storage API — MDN](https://developer.mozilla.org/en-US/docs/Web/API/Web_Storage_API): `sessionStorage`, `localStorage`, origin scope và giới hạn.
