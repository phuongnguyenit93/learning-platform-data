# Quản lý state theo phạm vi route và reset khi đổi thực thể

Một trang Angular cho phép xem và chỉnh sửa khóa học theo URL:

```text
/courses/A  → khóa học A
/courses/B  → khóa học B
```

Người dùng mở A, nhập tiêu đề chưa lưu, chọn tab **Hoạt động**, rồi điều hướng sang B. Nếu component được Angular Router **tái sử dụng** vì hai URL khớp cùng một cấu hình route, `constructor` và `ngOnInit` không chạy lại. Bản nháp, tab, lỗi, kết quả HTTP hoặc trạng thái đang lưu của **A** có thể tiếp tục xuất hiện trên **B** nếu ta không chủ động ràng buộc chúng với định danh thực thể hiện hành.

Bài này giải quyết trực tiếp chủ đề **“Quản lý state theo phạm vi route và reset khi đổi thực thể”**, thuộc chương **Router và sự kiện** trong module **ANGULAR_REACTIVE_PROGRAMMING**. Phạm vi module là tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Mục tiêu không phải “reset mỗi khi URL thay đổi”, mà là **xác định đúng phạm vi sở hữu của từng state**: state nào thuộc thực thể A, state nào thuộc màn hình danh sách, state nào do query parameter quyết định và state nào cần tồn tại xuyên route. Sau đó, reset đúng khi **identity của thực thể** đổi, không reset nhầm khi người dùng chỉ đổi bộ lọc, fragment hoặc điều hướng bị hủy.

Sau bài học, bạn có thể:

1. Giải thích vì sao Angular thường **giữ component** khi chỉ route param thay đổi.
2. Dùng `ActivatedRoute.paramMap` thay vì chỉ đọc `snapshot.paramMap` một lần.
3. Chia state theo **component**, **entity**, **URL**, **feature** và **global**.
4. Mô hình hóa một hàm chuyển trạng thái thuần để reset draft, lựa chọn cục bộ và lỗi khi ID đổi.
5. Kết hợp `distinctUntilChanged`, `switchMap` và `takeUntilDestroyed` để bỏ request của entity trước.
6. Dùng **generation/request ID** ngăn response quá hạn, kể cả trường hợp A → B → A.
7. Phân biệt `Router.events` với Observable tham số của route và không reset sớm tại `NavigationStart`.
8. Kiểm thử route reuse, state reset, hủy HTTP và trường hợp chỉ query parameter thay đổi.

## 1. Vì sao chuyển route chưa chắc tạo component mới?

Xét cấu hình:

```ts
import { Routes } from '@angular/router';
import { CourseEditorComponent } from './course-editor.component';

export const routes: Routes = [
  {
    path: 'courses/:courseId',
    component: CourseEditorComponent,
  },
];
```

Cả `/courses/A` lẫn `/courses/B` đều khớp **cùng route config**: `courses/:courseId`.

Với chiến lược tái sử dụng mặc định (`BaseRouteReuseStrategy`), Angular **có thể tái sử dụng cùng instance component** khi route config hiện tại và tương lai giống nhau. Tài liệu Angular mô tả rõ rằng việc đổi route parameters, query parameters hoặc fragment **không tự buộc** component bị destroy rồi tạo lại.

```text
Đang ở /courses/A:
  CourseEditorComponent instance #1
  draftTitle = 'Angular — bản nháp'
  tab       = 'activity'

Đi tới /courses/B với cùng route config:
  CourseEditorComponent instance #1  ← vẫn cùng instance
  constructor() không nhất thiết chạy lại
  ngOnInit()   không nhất thiết chạy lại
  ngOnDestroy() không chạy chỉ vì param đổi

Nếu không reset:
  draftTitle = 'Angular — bản nháp'   ← dữ liệu A lọt sang B
  tab       = 'activity'             ← có thể sai chính sách
```

Điều này là **hành vi có chủ đích**: Angular tiết kiệm việc hủy/tạo lại component không cần thiết.

### Phân biệt ba tình huống

| Điều hướng | Cùng route config? | Reset gì? |
| --- | --- | --- |
| `/courses/A` → `/courses/B` | Thường có | **State gắn với courseId** phải reset theo B |
| `/courses/A?tab=overview` → `/courses/A?tab=activity` | Có | Chỉ state tab/query phụ thuộc URL; **không xóa draft A** |
| `/courses/A` → `/catalog` | Khác route config | Component A có thể bị destroy; cleanup theo vòng đời |
| `/courses/A#notes` → `/courses/A#files` | Có | Fragment/navigation state tùy nghiệp vụ, **không reset entity** |
| Điều hướng tới B nhưng guard chặn | Navigation không thành công | **Không** reset draft A chỉ vì đã có yêu cầu điều hướng |

**Quy tắc:** vòng đời **component instance** và vòng đời **thực thể được biểu diễn bởi route param** là hai vòng đời khác nhau.

## 2. Chọn phạm vi state trước khi viết code

Ví dụ màn hình chỉnh sửa khóa học có:

| Dữ liệu | Phạm vi sở hữu | Khi A → B | Khi A đổi `?tab=` | Khi rời màn hình |
| --- | --- | --- | --- | --- |
| `courseId` | URL path / Router | **Đổi thành B** | Giữ A | Không còn áp dụng |
| `course` đã tải | Entity A hoặc B | **Tải B, không giữ dữ liệu A như của B** | Giữ A | Theo owner cache |
| `draftTitle` chưa lưu | Entity hiện hành | **Reset hoặc áp chính sách lưu bản nháp riêng theo ID** | Giữ A | Hỏi bỏ thay đổi, lưu nháp hoặc xóa |
| Tab local không gắn URL | Entity UI local | Thường **reset** về mặc định | Không bị query điều khiển | Hủy cùng component |
| Tab mã hóa trong `?tab=` | URL query | Theo URL mới | **Cập nhật theo URL** | Có thể lưu trong history |
| Lỗi tải dữ liệu | Lượt request/Entity | **Xóa lỗi A**, tải B | Giữ nếu không đổi nguồn | Hết scope |
| Cờ đang lưu | Lượt mutation + entity | Không chuyển trạng thái lưu A sang B | Giữ A | Theo owner mutation |
| Quyền đăng nhập | Global/session | Giữ | Giữ | Giữ cho đến khi logout |
| Danh sách course được cache | Feature/query cache | Không nhất thiết xóa toàn bộ cache | Không nhất thiết | Theo chính sách cache |
| Filter danh sách | URL query hoặc feature | Tùy sản phẩm | Theo query | Theo owner đã định nghĩa |

Đừng đặt tất cả dữ liệu vào một service `providedIn:'root'` chỉ vì muốn component dễ inject. Nếu service giữ `draftTitle` và `selectedCourse`, nó sẽ tiếp tục sống giữa các route trừ khi bạn thiết kế reset theo identity.

Ngược lại, không nhất thiết xóa cache toàn feature khi chuyển từ A sang B: thông tin A có thể được tái sử dụng khi người dùng quay lại. **Reset state chỉnh sửa cục bộ không đồng nghĩa invalidate mọi dữ liệu cache**.

### Chọn chính sách cho bản nháp

Có hai chính sách thường gặp:

1. **Bản nháp chỉ thuộc thực thể đang mở:** chuyển A → B thì xóa bản nháp A (sau khi có UX xác nhận nếu cần). Đây là chính sách của ví dụ chính.
2. **Bản nháp lưu theo ID:** giữ `draftById['A']`, tạo/khôi phục `draftById['B']` khi chuyển sang B; cần định nghĩa khi nào xóa, lưu và đồng bộ lại từ server.

Cả hai hợp lệ. Điều nguy hiểm là **một trường `draftTitle` không có owner/ID** cứ thế theo component sang mọi entity.

## 3. `snapshot.paramMap` và `paramMap`: một lần đọc khác một luồng

Angular `ActivatedRoute` cung cấp cả dữ liệu snapshot và Observable về route hiện tại.

```ts
import { ActivatedRoute } from '@angular/router';
import { inject } from '@angular/core';

const route = inject(ActivatedRoute);

const initialId = route.snapshot.paramMap.get('courseId');
// Snapshot chỉ phản ánh thời điểm đọc; không tự theo dõi đổi A → B.

const courseId$ = route.paramMap;
// Observable thay đổi theo tham số của ActivatedRoute.
```

Nếu viết:

```ts
export class CourseEditorComponent {
  private readonly route = inject(ActivatedRoute);

  readonly courseId = this.route.snapshot.paramMap.get('courseId');
}
```

thì `courseId` chỉ nhận giá trị khi field initializer chạy. Khi Router tái sử dụng component cho B, **field initializer không chạy lại**, nên vẫn có thể là A.

### Mẫu quan sát đúng

```ts
import { ActivatedRoute } from '@angular/router';
import { inject, DestroyRef } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { distinctUntilChanged, map } from 'rxjs';

// Bên trong component/facade có ActivatedRoute phù hợp:
private readonly route = inject(ActivatedRoute);
private readonly destroyRef = inject(DestroyRef);

constructor() {
  this.route.paramMap.pipe(
    map(params => params.get('courseId')),
    distinctUntilChanged(),
    takeUntilDestroyed(this.destroyRef),
  ).subscribe(id => {
    this.onEntityChanged(id);
  });
}
```

Trong snippet, `onEntityChanged` là command do component tự định nghĩa; ví dụ hoàn chỉnh ở phần 7 không cần phương thức này.

`paramMap` thường cung cấp ngay tham số hiện hành khi subscriber mới đăng ký vì `ActivatedRoute` có trạng thái params hiện tại. Vì vậy **không nên tự chèn `startWith(route.snapshot.paramMap)` theo thói quen**: có thể tạo emission đầu trùng lặp và reset/load hai lần. Nếu muốn chuyển sang Signal, `toSignal` có thể dùng `initialValue` để bảo vệ kiểu, nhưng cũng cần xét liệu nguồn đã phát đồng bộ hay chưa.

### `paramMap` hay `queryParamMap`?

```text
/courses/A?tab=activity&page=2
        └─────┘ └──────────────┘
        path ID       query state
```

- `route.paramMap.get('courseId')` là định danh thực thể từ path.
- `route.queryParamMap.get('tab')` là tham số query, thường phục vụ tab/filter/page.
- `route.snapshot` là dữ liệu tĩnh ở thời điểm lấy snapshot.
- `Router.events` là chuỗi **sự kiện điều hướng toàn Router**, không thay thế trực tiếp `route.paramMap`.

Đọc đúng ActivatedRoute đang chứa tham số. Với cây route lồng nhau, `courseId` có thể thuộc `route.parent` thay vì route inject tại component con; phần 10 bàn về việc này.

## 4. Bất biến: state nào không được mang qua identity khác?

Ta thiết kế state cho một màn hình duy nhất, nhưng đảm bảo dữ liệu luôn gắn đúng **entity ID**.

```ts
export interface Course {
  readonly id: string;
  readonly title: string;
  readonly description: string;
}

export type EditorTab = 'overview' | 'activity';

export type LoadState =
  | { readonly kind: 'missing' }
  | { readonly kind: 'loading' }
  | { readonly kind: 'ready'; readonly course: Course }
  | { readonly kind: 'error'; readonly message: string };

export interface EditorState {
  readonly entityId: string | null;
  readonly generation: number;
  readonly load: LoadState;
  readonly draftTitle: string;
  readonly tab: EditorTab;
}

export const initialEditorState: EditorState = {
  entityId: null,
  generation: 0,
  load: { kind: 'missing' },
  draftTitle: '',
  tab: 'overview',
};
```

`generation` là **mã lượt mở/tải entity**, được lớp điều phối cấp khi ID thay đổi. Nó mạnh hơn việc chỉ so ID, bởi chuỗi **A → B → A** có thể tạo hai lần tải A khác nhau.

### Các bất biến của ví dụ

1. `entityId === null` ⇒ `load.kind === 'missing'`, `draftTitle === ''`, tab mặc định.
2. `load.kind === 'ready'` ⇒ `load.course.id === entityId`.
3. Khi `entityId` đổi ⇒ **draft, tab và trạng thái lỗi cũ phải reset** trong cùng một chuyển đổi.
4. Response thành công/thất bại chỉ được chấp nhận nếu **cả ID lẫn generation** trùng state hiện tại.
5. Sửa `draftTitle` chỉ có ý nghĩa khi dữ liệu thực thể hiện tại đã sẵn sàng.
6. Query parameter hoặc fragment thay đổi **không mặc nhiên** đồng nghĩa entity đổi.

Công thức:

\[
S_{n+1}=T(S_n,A_n)
\]

với \(A_n\) có thể là `routeChanged`, `loadSucceeded`, `loadFailed`, `draftEdited`, `tabSelected`, `draftReset`. Hàm \(T\) thuần, không gọi Router/HTTP.

## 5. Định nghĩa action và hàm chuyển trạng thái thuần

Để toàn bộ reset diễn ra một cách nhất quán, tách logic ra file TypeScript thuần, ví dụ `course-editor-state.ts`.

```ts
export type EditorAction =
  | {
      readonly type: 'routeChanged';
      readonly id: string | null;
      readonly generation: number;
    }
  | {
      readonly type: 'loadSucceeded';
      readonly id: string;
      readonly generation: number;
      readonly course: Course;
    }
  | {
      readonly type: 'loadFailed';
      readonly id: string;
      readonly generation: number;
      readonly message: string;
    }
  | { readonly type: 'draftEdited'; readonly value: string }
  | { readonly type: 'draftReset' }
  | { readonly type: 'tabSelected'; readonly tab: EditorTab };

export function reduceEditor(
  previous: EditorState,
  action: EditorAction,
): EditorState {
  switch (action.type) {
    case 'routeChanged': {
      if (
        previous.entityId === action.id
        && previous.generation === action.generation
      ) {
        return previous;
      }

      return {
        entityId: action.id,
        generation: action.generation,
        // Một reset nguyên tử theo owner mới:
        load: action.id === null
          ? { kind: 'missing' }
          : { kind: 'loading' },
        draftTitle: '',
        tab: 'overview',
      };
    }

    case 'loadSucceeded': {
      // Chặn cả A→B lẫn A→B→A nếu response thuộc lượt cũ.
      if (
        previous.entityId !== action.id
        || previous.generation !== action.generation
        || action.course.id !== action.id
      ) {
        return previous;
      }

      return {
        ...previous,
        load: { kind: 'ready', course: action.course },
        draftTitle: action.course.title,
      };
    }

    case 'loadFailed': {
      if (
        previous.entityId !== action.id
        || previous.generation !== action.generation
      ) {
        return previous;
      }

      return {
        ...previous,
        load: { kind: 'error', message: action.message },
        draftTitle: '',
      };
    }

    case 'draftEdited': {
      if (previous.load.kind !== 'ready') {
        return previous;
      }

      return previous.draftTitle === action.value
        ? previous
        : { ...previous, draftTitle: action.value };
    }

    case 'draftReset': {
      if (previous.load.kind !== 'ready') {
        return previous;
      }

      return {
        ...previous,
        draftTitle: previous.load.course.title,
      };
    }

    case 'tabSelected': {
      if (previous.entityId === null || previous.tab === action.tab) {
        return previous;
      }

      return { ...previous, tab: action.tab };
    }

    default: {
      const exhaustive: never = action;
      return exhaustive;
    }
  }
}
```

### Vì sao viết thành reducer thuần?

- Không truy cập `Router`, `ActivatedRoute`, `HttpClient` hay Signal.
- Không dùng `Date.now()`/`Math.random()` để tạo generation.
- Không sửa trực tiếp `previous`.
- Mọi hành động đổi identity **đều chạy qua cùng một nhánh reset**.
- Response đến muộn không thể thay đổi state có owner khác.
- Các nhánh no-op trả nguyên object `previous`, tránh kích hoạt tính toán không cần thiết.
- Unit test có thể gọi `reduceEditor(...)` trực tiếp mà không khởi tạo Angular.

**Lưu ý:** một state `ready` đã được người dùng sửa nháp không nên nhận thêm một `loadSucceeded` khác cho cùng generation khi API tải lại ngoài dự kiến, vì nhánh trên sẽ thay `draftTitle` bằng giá trị server. Ví dụ chính chỉ có **một GET cho mỗi generation**. Nếu thêm Refresh/Resolver hoặc autosave, cần action `refreshSucceeded` với chính sách **giữ hoặc bỏ nháp có xác nhận**; không tái sử dụng tùy tiện action `loadSucceeded`.

## 6. Timeline: reset ngay khi route đổi, dữ liệu tải về sau

Giả sử:

```text
URL           /courses/A              /courses/B
Entity ID     A                       B
Generation    1                       2
```

Chuỗi chuyển đổi:

| Thời điểm | Action | `entityId` | `load.kind` | `draftTitle` | `tab` |
| --- | --- | --- | --- | --- | --- |
| t0 | Khởi tạo | `null` | `missing` | `''` | `overview` |
| t1 | `routeChanged(A,1)` | A | `loading` | `''` | `overview` |
| t2 | `loadSucceeded(A,1)` | A | `ready` | `'Angular'` | `overview` |
| t3 | `draftEdited('Angular mới')` | A | `ready` | `'Angular mới'` | `overview` |
| t4 | `tabSelected('activity')` | A | `ready` | `'Angular mới'` | `activity` |
| t5 | `routeChanged(B,2)` | B | `loading` | **`''`** | **`overview`** |
| t6 | Response A đến muộn, `loadSucceeded(A,1)` | B | `loading` | `''` | `overview` |
| t7 | `loadSucceeded(B,2)` | B | `ready` | `'RxJS'` | `overview` |

Ở t5, **state local của A được xóa trước khi render B**. Ở t6, nếu response A bằng cách nào đó vẫn tới tầng state, guard ID/generation trả nguyên state B. Ở t7, chỉ dữ liệu thuộc B mới được hiển thị.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant R as ActivatedRoute.paramMap
    participant X as RxJS switchMap
    participant S as Signal state / reducer
    participant A as GET A
    participant B as GET B

    R->>X: ID A
    X->>S: routeChanged(A, generation 1)
    X->>A: subscribe GET A
    A-->>X: Course A
    X->>S: loadSucceeded(A,1)
    U->>S: draftEdited + tabSelected
    R->>X: ID B
    X->>A: unsubscribe GET A nếu còn chạy
    X->>S: routeChanged(B, generation 2)
    Note over S: draft='', tab='overview', load=loading
    X->>B: subscribe GET B
    B-->>X: Course B
    X->>S: loadSucceeded(B,2)
```

Điểm quan trọng: **ngay khi ID mới được chấp nhận**, state của ID cũ không được tiếp tục đóng vai trò dữ liệu hiện tại, kể cả khi request mới chưa hoàn thành.

## 7. Component Angular hoàn chỉnh: Signals + RxJS + Router

Ví dụ đầy đủ này nối `ActivatedRoute.paramMap` vào một pipeline duy nhất. `switchMap` làm hai việc theo từng ID: phát action `routeChanged` **đồng bộ** để reset, rồi subscribe HTTP tương ứng. `takeUntilDestroyed` dọn toàn bộ pipeline khi component bị destroy.

Giả định backend hỗ trợ:

```http
GET /api/courses/A
GET /api/courses/B
```

và trả JSON `Course` có `id` đúng với path. App phải cấu hình `provideRouter(routes)` và `provideHttpClient()`.

### 7.1. TypeScript

```ts
import { HttpClient } from '@angular/common/http';
import {
  Component, DestroyRef, computed, inject, signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute } from '@angular/router';
import {
  catchError, concat, distinctUntilChanged,
  map, of, switchMap,
} from 'rxjs';

import {
  type Course,
  type EditorAction,
  type EditorState,
  type EditorTab,
  initialEditorState,
  reduceEditor,
} from './course-editor-state';

@Component({
  selector: 'app-course-editor',
  standalone: true,
  template: `
    @if (state(); as vm) {
      @switch (vm.load.kind) {
        @case ('missing') {
          <p>URL chưa có ID khóa học.</p>
        }
        @case ('loading') {
          <p>Đang tải khóa học {{ vm.entityId }}...</p>
        }
        @case ('error') {
          <p role="alert">
            Không tải được khóa học {{ vm.entityId }}:
            {{ vm.load.message }}
          </p>
        }
        @case ('ready') {
          <h1>{{ vm.load.course.title }}</h1>
          <p>ID: {{ vm.entityId }}</p>

          <label for="course-title">Tiêu đề bản nháp</label>
          <input
            id="course-title"
            [value]="vm.draftTitle"
            (input)="onTitleInput($event)"
          />

          <button
            type="button"
            (click)="resetDraft()"
            [disabled]="!hasUnsavedChanges()"
          >
            Hủy chỉnh sửa
          </button>

          @if (hasUnsavedChanges()) {
            <p role="status">Có thay đổi chưa lưu cho {{ vm.entityId }}</p>
          }

          <nav aria-label="Nội dung khóa học">
            <button
              type="button"
              [attr.aria-pressed]="vm.tab === 'overview'"
              (click)="selectTab('overview')"
            >Tổng quan</button>
            <button
              type="button"
              [attr.aria-pressed]="vm.tab === 'activity'"
              (click)="selectTab('activity')"
            >Hoạt động</button>
          </nav>

          @if (vm.tab === 'overview') {
            <p>{{ vm.load.course.description }}</p>
          } @else {
            <p>Hoạt động của khóa học {{ vm.entityId }}</p>
          }
        }
      }
    }
  `,
})
export class CourseEditorComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  private readonly stateWritable = signal<EditorState>(
    initialEditorState,
  );

  // Chỉ tăng tại lớp điều phối. Reducer không tự tạo ID.
  private nextGeneration = 0;

  readonly state = this.stateWritable.asReadonly();

  readonly hasUnsavedChanges = computed(() => {
    const vm = this.state();
    return vm.load.kind === 'ready'
      && vm.draftTitle !== vm.load.course.title;
  });

  constructor() {
    this.route.paramMap.pipe(
      map(params => params.get('courseId')),
      distinctUntilChanged(),
      switchMap(id => {
        const generation = ++this.nextGeneration;

        const changed: EditorAction = {
          type: 'routeChanged', id, generation,
        };

        if (id === null) {
          // Không có ID → chỉ reset về trạng thái missing.
          return of<EditorAction>(changed);
        }

        const url = '/api/courses/' + encodeURIComponent(id);

        return concat(
          // Action này phát ngay khi Router xác nhận ID khác.
          of<EditorAction>(changed),
          this.http.get<Course>(url).pipe(
            map((course): EditorAction => ({
              type: 'loadSucceeded',
              id,
              generation,
              course,
            })),
            // Bắt lỗi bên trong để paramMap vẫn sống.
            catchError(() => of<EditorAction>({
              type: 'loadFailed',
              id,
              generation,
              message: 'Vui lòng thử lại hoặc kiểm tra quyền truy cập.',
            })),
          ),
        );
      }),
      // Sau switchMap để hủy cả outer route và inner HTTP.
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(action => this.dispatch(action));
  }

  private dispatch(action: EditorAction): void {
    this.stateWritable.update(previous =>
      reduceEditor(previous, action),
    );
  }

  updateDraft(value: string): void {
    this.dispatch({ type: 'draftEdited', value });
  }

  onTitleInput(event: Event): void {
    this.updateDraft((event.target as HTMLInputElement).value);
  }

  resetDraft(): void {
    this.dispatch({ type: 'draftReset' });
  }

  selectTab(tab: EditorTab): void {
    this.dispatch({ type: 'tabSelected', tab });
  }
}
```

`Course`, `EditorAction`, `EditorState`, `EditorTab`, `initialEditorState` và `reduceEditor` được định nghĩa trong phần 4–5; có thể đặt chúng cùng `course-editor-state.ts`.

### 7.2. Ngữ nghĩa từng lớp

```text
URL /courses/:courseId
  │
  ▼
ActivatedRoute.paramMap
  │  map → courseId / distinctUntilChanged
  ▼
switchMap (ID đổi ⇒ unsubscribe HTTP cũ)
  │
  ├── routeChanged(id,generation) → reduceEditor → reset local state
  │
  └── HttpClient GET
         ├── success → loadSucceeded(id,generation,course)
         └── error   → loadFailed(id,generation,message)
  │
  ▼
takeUntilDestroyed(DestroyRef)
  │
  ▼
signal.update(reduceEditor)
  │
  ├── state() cho template
  └── computed(hasUnsavedChanges)
```

- **Router** quyết định identity hiện hành.
- **RxJS** quản lý subscribe, hủy request cũ và chuẩn hóa lỗi.
- **Hàm thuần** giữ bất biến và reset theo identity.
- **Signal** giữ snapshot trạng thái cục bộ.
- **`computed`** chỉ tính giá trị dẫn xuất, không tự ghi state.

**Không cần một `effect` để chép ID từ route sang Signal, rồi một `effect` khác xóa draft, rồi một `effect` thứ ba tải HTTP.** Chuỗi action đồng bộ trước GET làm thứ tự chuyển đổi rõ ràng hơn và dễ test.

### 7.3. URL đổi nhưng không có ID

Nếu route config cho phép trường hợp thiếu `courseId` (hoặc dữ liệu route chưa hợp lệ), `id === null` đưa state về `missing`, không cố gọi API `/api/courses/null`. Với cấu hình `courses/:courseId`, URL thiếu segment thường **không match** route này; nhánh `null` vẫn hữu ích cho code được dùng lại hoặc các route có tham số tùy chọn.

Đối với ID không đúng định dạng hoặc quyền, backend phải kiểm tra. Logic UI không thay thế kiểm tra quyền trên server.

## 8. Vì sao chỉ dùng `takeUntilDestroyed` chưa đủ?

`takeUntilDestroyed(this.destroyRef)` hủy subscription khi **DestroyRef của owner bị destroy**. Nếu `/courses/A` → `/courses/B` vẫn dùng **cùng instance**, `DestroyRef` của component **chưa bị hủy**.

```ts
// Chỉ có cleanup theo destroy sẽ không tự hủy HTTP A khi param đổi.
this.route.paramMap.pipe(
  map(p => p.get('courseId')),
  mergeMap(id => this.http.get(`/api/courses/${id}`)),
  takeUntilDestroyed(this.destroyRef),
).subscribe(...);
```

`mergeMap` giữ các request chạy đồng thời. Nếu A trả chậm sau B, nó có thể ghi dữ liệu A vào state hiện hành.

So sánh:

| Mục tiêu | Cơ chế |
| --- | --- |
| Hủy GET A **khi entity đổi sang B** | `switchMap` trên luồng identity |
| Hủy pipeline khi **component bị destroy** | `takeUntilDestroyed` hoặc `toSignal` mặc định |
| Chặn action stale từ **nguồn ngoài pipeline** | Kiểm tra ID + generation trong reducer |
| Đảm bảo mọi mutation đã gửi được hoàn tác trên server | **Không được bảo đảm** bằng unsubscribe |

Một request GET của `HttpClient` có thể được abort ở client khi unsubscribe, nhưng máy chủ có thể đã nhận yêu cầu. Với truy vấn đọc, điều này thường không ảnh hưởng tính đúng; với lệnh ghi, cần chính sách khác (phần 13).

### `finalize` không chứng minh thành công

```ts
this.http.get<Course>(url).pipe(
  finalize(() => console.log('HTTP kết thúc hoặc bị hủy')),
);
```

`finalize` chạy cả khi complete, error và unsubscribe; **không** đặt `state.status='success'` trong `finalize`. Chuyển sang trạng thái thành công ở nhánh `next`/action `loadSucceeded`, lỗi ở `catchError`.

## 9. Mốc reset: không đặt `NavigationStart` làm nguồn chân lý

Angular Router phát nhiều loại sự kiện trong quá trình điều hướng:

```text
NavigationStart
  → RoutesRecognized
  → GuardsCheckStart / GuardsCheckEnd
  → ResolveStart / ResolveEnd (nếu có)
  → Activation...
  → NavigationEnd (nếu thành công)

Hoặc:
  → NavigationCancel
  → NavigationError
  → NavigationSkipped
```

Một lỗi thường gặp:

```ts
this.router.events.pipe(
  filter(event => event instanceof NavigationStart),
).subscribe(() => {
  this.draftTitle.set('');
});
```

**Vì sao sai?**

1. Một navigation có thể **bị guard từ chối**. Người dùng vẫn ở A nhưng draft A đã mất.
2. Navigation có thể redirect sang route khác, không phải B dự kiến.
3. Navigation có thể chỉ đổi query param, fragment hoặc same URL, trong khi entity vẫn là A.
4. `Router.events` ở cấp global còn phản ánh điều hướng liên quan những route khác — không phải tất cả đều đòi reset state trong component này.

Nếu muốn biết **một navigation đã thành công**, dùng `NavigationEnd` cho telemetry hoặc đồng bộ toàn cục. Nếu muốn biết **entity của component đang hoạt động đã đổi**, `ActivatedRoute.paramMap` thường là tín hiệu trực tiếp, phù hợp hơn.

### `NavigationEnd` cũng không thay thế `paramMap`

```ts
import { Router, NavigationEnd } from '@angular/router';
import { filter } from 'rxjs';

const router = inject(Router);

const successfulNavigations$ = router.events.pipe(
  filter((event): event is NavigationEnd =>
    event instanceof NavigationEnd,
  ),
);
```

`NavigationEnd` hữu ích để cập nhật analytics, breadcrumb toàn cục hoặc logic sau navigation thành công. Nhưng:

- Nó là sự kiện **toàn Router**, không mang trực tiếp `courseId` của ActivatedRoute đang theo dõi.
- Một component có thể được tạo **trong quá trình navigation**, nên subscription chỉ nghe `NavigationEnd` có thể không giải quyết tốt việc seed state hiện tại trong mọi kiến trúc.
- Có thể có nhiều navigation thành công không đổi entity ID.

Vì thế phần lớn logic reset của bài lấy **ID từ route param hiện hành**, không so toàn bộ URL string.

## 10. Query parameters, fragment và nested routes: xác định chính xác identity

### Query parameter không nhất thiết là thực thể khác

Ví dụ:

```text
/courses/A?tab=overview
/courses/A?tab=activity
```

Nếu tab là **state do URL sở hữu**, hãy tạo một nguồn từ `queryParamMap`:

Đoạn minh họa sau được đặt **trong field initializer hoặc constructor của component/service Angular có injection context hợp lệ**; không gọi `inject()` hoặc `toSignal()` tùy tiện ở top-level module hay trong callback không có context.

```ts
import { ActivatedRoute } from '@angular/router';
import { inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { distinctUntilChanged, map } from 'rxjs';

type Tab = 'overview' | 'activity';

const route = inject(ActivatedRoute);

const tabFromUrl = toSignal(
  route.queryParamMap.pipe(
    map(params =>
      params.get('tab') === 'activity' ? 'activity' : 'overview',
    ),
    distinctUntilChanged(),
  ),
  { initialValue: 'overview' as Tab },
);
```

Đây là **phương án thay thế** cho `tab` writable local trong reducer chính. Nếu tab thuộc URL, **đừng giữ thêm `state.tab` writable rồi sao chép qua lại bằng `effect`** mà không có quy tắc ưu tiên.

Nếu tab local chỉ phục vụ trải nghiệm trong màn hình, như code phần 7, nó reset về `overview` khi đổi courseId và không tự thay đổi khi query param đổi. Cả hai hợp lệ; phải chọn **một nguồn chân lý**.

### Khi thực thể nằm trong query param

Với `/viewer?courseId=A` → `/viewer?courseId=B`, identity nằm trong `queryParamMap` chứ không nằm trong `paramMap`. Hãy dùng `route.queryParamMap.pipe(map(params => params.get('courseId')), distinctUntilChanged(),...)` làm nguồn reset.

**Không** mặc định mọi thay đổi query đều reset; chỉ những tham số thật sự xác định entity.

### Route lồng nhau

Ví dụ:

```ts
import { Routes } from '@angular/router';

export const routes: Routes = [
  {
    path: 'organizations/:orgId',
    component: OrganizationLayoutComponent,
    children: [
      {
        path: 'courses/:courseId',
        component: CourseEditorComponent,
      },
    ],
  },
];
```

Ở một cấu hình Router nhất định, `orgId` có thể thuộc **ActivatedRoute của parent**, còn `courseId` thuộc child. Đừng giả định `route.paramMap.get('orgId')` ở child luôn có dữ liệu trong mọi phiên bản/cấu hình `paramsInheritanceStrategy`.

```ts
const route = inject(ActivatedRoute);

const organizationId =
  route.parent?.snapshot.paramMap.get('orgId') ?? null;

const courseId =
  route.snapshot.paramMap.get('courseId');
```

Đoạn trên chỉ minh họa **cách đọc snapshot hiện hành**; khi điều hướng làm `orgId` hoặc `courseId` đổi, cần quan sát đúng các Observable ở các route tương ứng.

Nếu identity thực sự là **cặp `(orgId, courseId)`**, policy reset phải so **cả cặp**, không chỉ `courseId`: `/organizations/A/courses/1` khác `/organizations/B/courses/1`.

### Cẩn thận khi `combineLatest` nhiều param của router

```ts
combineLatest([
  route.parent!.paramMap,
  route.paramMap,
]).pipe(
  map(([org, course]) => ({
    orgId: org.get('orgId'),
    courseId: course.get('courseId'),
  })),
);
```

Mẫu này nhận được các thay đổi của cả hai nguồn, nhưng nếu Router cập nhật chúng **không đồng thời**, `combineLatest` có thể tạm tạo bộ `(orgId mới, courseId cũ)` trong quá trình navigation. Với truy vấn đắt tiền hoặc yêu cầu identity nguyên tử, hãy xây một **route identity snapshot sau navigation thành công**, hoặc cung cấp **composite key nguyên tử** từ facade/router owner, rồi kiểm thử việc chuyển đồng thời nhiều param. Đừng chỉ thêm `distinctUntilChanged` trên một trường và giả định toàn bộ key không thay đổi.

## 11. Service scope: component, route, feature hay root?

Angular DI cho phép khai báo provider ở nhiều cấp.

### Component-scoped service

```ts
import { Component, Injectable, inject, signal } from '@angular/core';

@Injectable()
export class CourseEditorLocalStore {
  private readonly draftWritable = signal('');
  readonly draft = this.draftWritable.asReadonly();

  reset(): void {
    this.draftWritable.set('');
  }

  setDraft(value: string): void {
    this.draftWritable.set(value);
  }
}

@Component({
  selector: 'app-course-editor-shell',
  standalone: true,
  providers: [CourseEditorLocalStore],
  template: `<p>Nháp: {{ local.draft() }}</p>`,
})
export class CourseEditorShellComponent {
  readonly local = inject(CourseEditorLocalStore);
}
```

Service trên **thuộc instance component**. Khi component thực sự bị destroy, service cũng đi theo scope injector tương ứng. Nhưng khi Router **tái sử dụng component**, đó vẫn là **cùng service instance**; bạn **vẫn phải gọi reset theo entity ID**.

### Route-level provider

```ts
import { Routes } from '@angular/router';

export const routes: Routes = [
  {
    path: 'courses/:courseId',
    providers: [CourseEditorLocalStore],
    component: CourseEditorComponent,
  },
];
```

Route-level providers tạo phạm vi DI liên quan cấu hình route. **Đừng hiểu sai** chúng là “một instance mới cho mỗi giá trị `:courseId`”. Nếu route config được tái sử dụng, việc chuyển A → B không bảo đảm service được tạo mới chỉ vì ID đổi.

### Root service và NgRx Store

```ts
@Injectable({ providedIn: 'root' })
export class CatalogCacheService {
  // State dùng chung nhiều route; cần cache key theo entity/query.
}
```

Global/feature state có thể giữ cache A và B, nhưng **`draftTitle` cục bộ của một editor** không nên bị chuyển sang B chỉ vì cùng dùng một Store singleton.

| Scope | Có thể sống qua A → B? | Cách quản lý |
| --- | --- | --- |
| Component fields/signals | Có, nếu component được reuse | Reset theo ID trong nguồn param |
| Component `providers` | Có, nếu component được reuse | Service nhận action `routeChanged` |
| Route `providers` | Có, phụ thuộc route config/reuse strategy | Không dựa vào DI scope như cơ chế reset per-ID |
| Feature Store/NgRx | Có | State được key theo ID; action chọn entity |
| Root singleton | Có | Rõ cache key, owner và invalidation |

Nếu ứng dụng dùng **custom `RouteReuseStrategy`** lưu detached component để tái gắn lại, instance và state local có thể tồn tại lâu hơn dự kiến. Khi quay lại route, phải xác định muốn **khôi phục nháp** hay **reset theo URL/identity**. Đừng chỉ dựa vào `ngOnDestroy` vì detached component có thể chưa bị destroy.

## 12. Bẫy async: GET A trả sau khi đã mở B

Phần 7 dùng **hai lớp bảo vệ**:

1. `switchMap` unsubscribe HTTP A khi `paramMap` phát B.
2. Reducer kiểm tra `entityId` và `generation` trước khi chấp nhận action kết quả.

Tại sao cần generation nếu đã có ID?

```text
t0   /courses/A       generation 1, GET A1
t1   /courses/B       generation 2, GET B
t2   /courses/A       generation 3, GET A3
t3   Callback cũ A1  → cùng ID 'A', NHƯNG generation 1 ≠ 3
```

Một guard chỉ kiểm tra `action.id === state.entityId` có thể **nhận sai A1** ở t3. Guard generation từ chối nó.

Trong pipeline thuần `HttpClient` được `switchMap` sở hữu đúng, việc unsubscribe ngăn `A1` phát tiếp vào subscriber đó. Nhưng generation guard đặc biệt hữu ích khi:

- Có callback/Promise bên ngoài không hỗ trợ cancellation.
- Nhiều service cùng dispatch action tới một state.
- Có request được queue trong cache hoặc message bus.
- Có thao tác refresh/retry cho cùng entity tạo nhiều lượt.

**Không cấp generation ở reducer** bằng `Date.now()`/random/mutable global. Lớp điều phối cấp mã lượt, reducer chỉ so sánh.

### `catchError` phải ở trong inner HTTP

Sai:

```ts
const course$ = route.paramMap.pipe(
  switchMap(params => http.get<Course>(
    '/api/courses/' + params.get('courseId'),
  )),
  catchError(() => of(null)),
);
```

Nếu inner HTTP lỗi, `catchError` ở **ngoài** có thể thay toàn bộ pipeline bằng `of(null)` rồi complete; các lần chuyển route tiếp theo sẽ không còn được xử lý.

Đúng:

```ts
route.paramMap.pipe(
  map(params => params.get('courseId')),
  distinctUntilChanged(),
  switchMap(id =>
    id === null
      ? of<LoadState>({ kind: 'missing' })
      : http.get<Course>(
          '/api/courses/' + encodeURIComponent(id),
        ).pipe(
          map((course): LoadState => ({ kind: 'ready', course })),
          catchError(() => of<LoadState>({
            kind: 'error',
            message: 'Không thể tải khóa học',
          })),
        ),
  ),
);
```

Với component hoàn chỉnh, nhánh `routeChanged` còn reset draft và tab **trước** mỗi GET. Một `LoadState` trong snippet này chỉ đủ mô tả phần dữ liệu tải, không thay thế toàn bộ EditorState ở phần 5.

## 13. Thao tác lưu: không để PATCH của A sửa editor B

Đọc dữ liệu có thể áp dụng `switchMap` một cách tự nhiên. **Ghi dữ liệu thì khác**: hủy subscription `PATCH` phía client **không bảo đảm backend hoàn tác mutation**.

Giả sử:

```text
t0  mở A, sửa tiêu đề
t1  gửi PATCH A
t2  chuyển sang B
t3  backend xác nhận PATCH A đã thành công
```

Một callback không kiểm tra entity có thể đặt thông báo **“Đã lưu B”** hoặc thay draft B bằng giá trị trả về từ A.

### Guard theo entity và generation của lần bấm Lưu

```ts
import { HttpClient } from '@angular/common/http';
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

// Snippet bên trong component có state() và Course đã định nghĩa:
private readonly http = inject(HttpClient);
private readonly destroyRef = inject(DestroyRef);

saveTitle(): void {
  const before = this.state();
  if (
    before.entityId === null
    || before.load.kind !== 'ready'
    || !this.hasUnsavedChanges()
  ) {
    return;
  }

  const entityId = before.entityId;
  const generation = before.generation;
  const title = before.draftTitle;

  this.http.patch<Course>(
    '/api/courses/' + encodeURIComponent(entityId),
    { title },
  ).pipe(
    takeUntilDestroyed(this.destroyRef),
  ).subscribe({
    next: saved => {
      // Nếu đã chuyển sang B hoặc quay lại A ở generation khác,
      // KHÔNG được viết kết quả A cũ vào editor hiện hành.
      const current = this.state();

      if (
        current.entityId !== entityId
        || current.generation !== generation
      ) {
        return;
      }

      // Chỉ xử lý thành công cho đúng owner hiện hành.
      // Trong ứng dụng thực: dispatch saveSucceeded với ID/generation.
      this.notifySaved(saved.id);
    },
    error: () => {
      const current = this.state();
      if (
        current.entityId === entityId
        && current.generation === generation
      ) {
        this.notifySaveFailure();
      }
    },
  });
}
```

`notifySaved`/`notifySaveFailure` là các command giao diện minh họa; không thuộc component hoàn chỉnh ở phần 7. Nếu triển khai lưu thật, định nghĩa chúng cùng **state lưu có owner** hoặc một facade mutation cụ thể.

**Điểm cần phân biệt:** guard đảm bảo callback không chỉnh UI của entity khác, nhưng PATCH A **vẫn có thể đã được server thực thi**. Nếu lệnh ghi phải hoàn thành dù người dùng rời màn hình, hãy dùng một owner mutation dài hơn component và trạng thái theo dõi riêng.

### Tránh một cờ `saving` chung cho hai entity

```ts
// Dễ sai: PATCH A cũ kết thúc và đặt saving=false khi B đang được lưu.
this.saving.set(false);
```

Nếu cần nhiều mutation, lưu trạng thái theo `entityId` hoặc `mutationId`, và chỉ reset đúng lượt:

```ts
interface SaveProgress {
  readonly entityId: string;
  readonly mutationId: number;
  readonly status: 'saving' | 'saved' | 'error';
}
```

Một `finalize(() => saving.set(false))` không kiểm tra owner có thể đánh dấu B ngừng lưu trong khi B vẫn đang gửi request. `finalize` chạy cả complete, error và unsubscribe nên không phải tín hiệu “lưu thành công”.

## 14. URL, Signals và NgRx: tránh nhiều nguồn chân lý

Một kiến trúc lớn có thể dùng NgRx cho cache thực thể và local Signals cho bản nháp.

```text
Router URL /courses/:courseId
       │
       ├── identity hiện hành
       ▼
Route/Component Facade
       │
       ├── loadCourse(id) / Store selector theo id
       ├── action entityChanged(id,generation)
       ▼
Local EditorState (draft, local tab, local validation)
       │
       ├── reducer thuần
       └── Signal chỉ đọc cho template
```

**Chọn rõ nơi giữ từng loại dữ liệu:**

- URL/Router quyết định entity ID.
- Store hoặc API cache cung cấp **dữ liệu server theo ID**.
- Component/facade cung cấp **bản nháp và state UI cục bộ** cho entity đang mở.
- Lệnh `save` phát action/HTTP ở nơi có chính sách concurrency và owner rõ ràng.

### Ví dụ NgRx selector theo ID

```ts
import { Store } from '@ngrx/store';
import { ActivatedRoute } from '@angular/router';
import { inject } from '@angular/core';
import {
  distinctUntilChanged, map, of, switchMap,
} from 'rxjs';

// Bên trong facade/component:
const store = inject(Store);
const route = inject(ActivatedRoute);

const course$ = route.paramMap.pipe(
  map(params => params.get('courseId')),
  distinctUntilChanged(),
  switchMap(id =>
    id === null
      ? of<Course | null>(null)
      : store.select(selectCourseById(id)).pipe(
          map(course => course ?? null),
        ),
  ),
);
```

`selectCourseById(id)` là **selector factory** do feature NgRx định nghĩa; trong một file độc lập cần import selector đó cùng `of` từ `rxjs`.
Đoạn trên mô tả khai báo bên trong **component/facade có injection context**, không phải một đoạn chạy độc lập ở top-level. Các selector có thể trả dữ liệu cache đã có ngay hoặc `undefined` trong lúc tải; hãy điều chỉnh kiểu `Course | null` và trạng thái loading theo hợp đồng Store thực tế, không tự xem mọi selector là HTTP request.

Đây là lựa chọn đọc dữ liệu server từ Store, không phải từ HTTP trực tiếp. Khi ID đổi, `switchMap` bỏ subscription selector A và theo dõi selector B. **Nó không tự xóa bản nháp local**: vẫn cần action `entityChanged`/hàm reset đã mô tả.

Đừng cùng lúc có một WritableSignal `currentCourse` và một NgRx state `currentCourse` cùng được cập nhật độc lập sau HTTP mà không có quy ước rõ ai là nguồn chân lý.

### Khi component dùng `toSignal(route.paramMap)`

```ts
import { toSignal } from '@angular/core/rxjs-interop';

readonly courseId = toSignal(
  this.route.paramMap.pipe(
    map(params => params.get('courseId')),
    distinctUntilChanged(),
  ),
  { initialValue: this.route.snapshot.paramMap.get('courseId') },
);
```

Cách này tốt để **đọc identity hiện tại** trong template hoặc `computed`. Tuy nhiên, nếu yêu cầu reset **nhiều trường và hủy HTTP trong một chuỗi xác định**, mô hình **action stream + reducer** ở phần 7 thường rõ hơn dùng nhiều `effect` đồng bộ state lẫn nhau.

`toSignal` tự subscribe khi tạo, nên không tạo thêm bridge cùng nguồn ở từng getter/template method.

## 15. Unit test hàm thuần: reset đúng, guard stale và A → B → A

Unit test không cần Router hay HTTP để kiểm tra invariant. Giả sử các type/hàm phần 4–5 đã được import từ `course-editor-state.ts`.

### 15.1. Reset draft và tab khi identity đổi

```ts
import {
  type Course,
  initialEditorState,
  reduceEditor,
} from './course-editor-state';

describe('reduceEditor', () => {
  const A: Course = {
    id: 'A',
    title: 'Angular',
    description: 'Giới thiệu Angular',
  };

  const B: Course = {
    id: 'B',
    title: 'RxJS',
    description: 'Luồng sự kiện',
  };

  function readyA() {
    const loading = reduceEditor(initialEditorState, {
      type: 'routeChanged',
      id: 'A',
      generation: 1,
    });

    return reduceEditor(loading, {
      type: 'loadSucceeded',
      id: 'A',
      generation: 1,
      course: A,
    });
  }

  it('đổi A→B xóa bản nháp, tab và dữ liệu chi tiết A', () => {
    let state = readyA();

    state = reduceEditor(state, {
      type: 'draftEdited',
      value: 'Nháp chưa lưu của A',
    });
    state = reduceEditor(state, {
      type: 'tabSelected',
      tab: 'activity',
    });

    expect(state.draftTitle).toBe('Nháp chưa lưu của A');
    expect(state.tab).toBe('activity');

    state = reduceEditor(state, {
      type: 'routeChanged',
      id: 'B',
      generation: 2,
    });

    expect(state.entityId).toBe('B');
    expect(state.generation).toBe(2);
    expect(state.load.kind).toBe('loading');
    expect(state.draftTitle).toBe('');
    expect(state.tab).toBe('overview');

    state = reduceEditor(state, {
      type: 'loadSucceeded',
      id: 'B',
      generation: 2,
      course: B,
    });

    expect(state.load.kind).toBe('ready');
    expect(state.draftTitle).toBe('RxJS');
  });

  it('lỗi A sau khi đã mở B là no-op', () => {
    const stateB = reduceEditor(readyA(), {
      type: 'routeChanged',
      id: 'B',
      generation: 2,
    });

    const late = reduceEditor(stateB, {
      type: 'loadFailed',
      id: 'A',
      generation: 1,
      message: 'Lỗi cũ',
    });

    expect(late).toBe(stateB);
  });

  it('không nhận A1 sau khi đã quay lại A3', () => {
    const stateB = reduceEditor(readyA(), {
      type: 'routeChanged',
      id: 'B',
      generation: 2,
    });

    const stateA3 = reduceEditor(stateB, {
      type: 'routeChanged',
      id: 'A',
      generation: 3,
    });

    const staleA1 = reduceEditor(stateA3, {
      type: 'loadSucceeded',
      id: 'A',
      generation: 1,
      course: A,
    });

    expect(staleA1).toBe(stateA3);

    const currentA3 = reduceEditor(staleA1, {
      type: 'loadSucceeded',
      id: 'A',
      generation: 3,
      course: A,
    });

    expect(currentA3.load.kind).toBe('ready');
    expect(currentA3.draftTitle).toBe('Angular');
  });
});
```

Ca **A → B → A** là test rất đáng giá: nếu chỉ kiểm tra ID, response A1 có thể sai lệch nhưng vẫn được coi hợp lệ khi ứng dụng đã quay về A.

### 15.2. Không sửa state đầu vào

```ts
it('transition không mutate object trước đó', () => {
  const initial = Object.freeze({
    ...initialEditorState,
    load: Object.freeze({ kind: 'missing' } as const),
  });

  const next = reduceEditor(initial, {
    type: 'routeChanged',
    id: 'A',
    generation: 1,
  });

  expect(next).not.toBe(initial);
  expect(initial.entityId).toBeNull();
  expect(initial.draftTitle).toBe('');
  expect(next.entityId).toBe('A');
  expect(next.load.kind).toBe('loading');
});
```

Đừng gọi `.set()` hoặc `http.get()` từ reducer chỉ để đáp ứng test. Hàm thuần nên kiểm tra được với dữ liệu đầu vào thuần và trả snapshot mới.

## 16. Integration test bằng `RouterTestingHarness` và `HttpTestingController`

Angular cung cấp `RouterTestingHarness` để điều hướng qua Router thực trong test, và `HttpTestingController` để quan sát request. Đây là cách xác nhận **route param thực sự thay đổi dù component được reuse**.

Ví dụ dùng Jasmine; `provideRouter` thiết lập route test, `provideHttpClient()` đặt trước `provideHttpClientTesting()`.

### 16.1. Test A → B: giữ instance nhưng reset local state

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { CourseEditorComponent } from './course-editor.component';

describe('CourseEditorComponent route scope', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [CourseEditorComponent],
      providers: [
        provideRouter([
          {
            path: 'courses/:courseId',
            component: CourseEditorComponent,
          },
        ]),
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('A→B: giữ component nhưng xóa nháp và tab A', async () => {
    const harness = await RouterTestingHarness.create();
    const mock = TestBed.inject(HttpTestingController);

    const first = await harness.navigateByUrl(
      '/courses/A', CourseEditorComponent,
    );

    mock.expectOne('/api/courses/A').flush({
      id: 'A', title: 'Angular', description: 'Ngôn ngữ Angular',
    });

    first.updateDraft('Nháp A');
    first.selectTab('activity');

    expect(first.state().draftTitle).toBe('Nháp A');
    expect(first.state().tab).toBe('activity');

    const second = await harness.navigateByUrl(
      '/courses/B', CourseEditorComponent,
    );

    // Với reuse mặc định và cùng route config:
    expect(second).toBe(first);

    expect(second.state().entityId).toBe('B');
    expect(second.state().load.kind).toBe('loading');
    expect(second.state().draftTitle).toBe('');
    expect(second.state().tab).toBe('overview');

    mock.expectOne('/api/courses/B').flush({
      id: 'B', title: 'RxJS', description: 'Observable',
    });

    expect(second.state().load.kind).toBe('ready');
    expect(second.state().draftTitle).toBe('RxJS');

    harness.fixture.destroy();
    mock.verify();
  });
});
```

Test này chứng minh **reset theo ID**, không phải nhờ component bị tạo lại. Nếu test chỉ điều hướng sang một route config **khác**, component có thể bị destroy và tạo mới, làm lộ ít lỗi hơn so với tình huống thật A → B.

### 16.2. Test HTTP A đang pending bị hủy khi B xuất hiện

Đây là `it` có thể thêm vào cùng `describe` ở trên:

```ts
it('ID đổi sang B thì GET A bị hủy', async () => {
  const harness = await RouterTestingHarness.create();
  const mock = TestBed.inject(HttpTestingController);

  const component = await harness.navigateByUrl(
    '/courses/A', CourseEditorComponent,
  );

  const requestA = mock.expectOne('/api/courses/A');
  expect(requestA.cancelled).toBeFalse();

  await harness.navigateByUrl('/courses/B', CourseEditorComponent);

  expect(requestA.cancelled).toBeTrue();
  expect(component.state().entityId).toBe('B');

  const requestB = mock.expectOne('/api/courses/B');
  requestB.flush({
    id: 'B', title: 'RxJS', description: 'Reactive stream',
  });

  expect(component.state().load.kind).toBe('ready');
  expect(component.state().draftTitle).toBe('RxJS');

  harness.fixture.destroy();
  mock.verify();
});
```

Assertion `requestA.cancelled === true` kiểm tra **vòng đời subscription**, khác với assertion `state.entityId === 'B'` kiểm tra **dữ liệu hiện hành**.

**Không cố `flush` request A sau khi nó đã bị hủy.** Test phải xác nhận A bị unsubscribe, không phải mô phỏng một response trái hợp đồng của subscription đã đóng.

### 16.3. Test query param đổi nhưng entity vẫn A

```ts
it('chỉ đổi query param không reset nháp A', async () => {
  const harness = await RouterTestingHarness.create();
  const mock = TestBed.inject(HttpTestingController);

  const component = await harness.navigateByUrl(
    '/courses/A?tab=overview', CourseEditorComponent,
  );

  mock.expectOne('/api/courses/A').flush({
    id: 'A', title: 'Angular', description: 'Framework',
  });

  component.updateDraft('Nháp A chưa lưu');

  const again = await harness.navigateByUrl(
    '/courses/A?tab=activity', CourseEditorComponent,
  );

  expect(again).toBe(component);
  expect(again.state().entityId).toBe('A');
  expect(again.state().draftTitle).toBe('Nháp A chưa lưu');

  // Luồng chỉ quan tâm courseId: không gửi lại HTTP A.
  mock.expectNone('/api/courses/A');

  harness.fixture.destroy();
  mock.verify();
});
```

Trong ví dụ này, tab **không** được đọc từ query param nên việc thay `?tab=` không đổi `state.tab`. Đó là chính sách UI **local tab** đã chọn ở phần 7. Nếu tab thực sự thuộc URL, thay bằng thiết kế `queryParamMap` ở phần 10 và test trạng thái tab riêng.

## 17. Test RxJS `switchMap` với `TestScheduler`: hủy theo identity

Tách phép chuyển ID thành một pipeline RxJS thuần để test thời điểm subscribe/unsubscribe mà không cần Router.

```ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('khi route ID B tới, inner GET A unsubscribe ngay', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    // A ở frame 0; B ở frame 4; outer complete ở frame 13.
    const ids$ = hot('a---b--------|', {
      a: 'A',
      b: 'B',
    });

    const getA$ = cold('------x|', { x: 'Course A' });
    const getB$ = cold('--y|', { y: 'Course B' });

    const result$ = ids$.pipe(
      switchMap(id => id === 'A' ? getA$ : getB$),
    );

    expectObservable(result$).toBe('------y------|', {
      y: 'Course B',
    });

    expectSubscriptions(getA$.subscriptions).toBe('^---!');
    expectSubscriptions(getB$.subscriptions).toBe('----^--!');
  });
});
```

`expectObservable` chứng minh **không nhận Course A cũ**. `expectSubscriptions(getA$.subscriptions)` chứng minh **inner GET A bị unsubscribe ở đúng frame B đến**.

Kết quả hiển thị đúng nhưng GET A vẫn chạy là một hành vi khác: có thể xảy ra nếu chỉ kiểm tra ID ở callback mà không hủy request. Vì vậy cần test cả **output** và **teardown**.

### Test component destroy

Tại màn hình A, giữ request pending:

1. `harness.navigateByUrl('/courses/A', CourseEditorComponent)`.
2. `const request = httpMock.expectOne('/api/courses/A')`.
3. `harness.fixture.destroy()`.
4. `expect(request.cancelled).toBeTrue()`.

`takeUntilDestroyed` giúp cleanup khi owner bị destroy; `switchMap` giúp hủy ngay khi **entity khác** tới trong khi owner vẫn sống. Hai phép kiểm thử khác nhau, đều cần nếu code tự subscribe.

## 18. Những trường hợp biên cần một chính sách rõ ràng

### 18.1. Đổi ID khi form đang có sửa đổi chưa lưu

Bản demo chủ động reset draft ngay khi Router đã chuyển sang entity mới. Ứng dụng thật có thể cần **hỏi xác nhận trước khi rời A**, tự động lưu theo ID, hoặc lưu nháp riêng cho từng ID. Hãy định nghĩa trải nghiệm này **trước khi triển khai**, vì reset đúng về kỹ thuật vẫn có thể làm mất công người dùng nếu không cảnh báo.

Đừng mặc định `CanDeactivate` sẽ bao phủ mọi lần **đổi tham số trên component được tái sử dụng**. CanDeactivate thường liên quan route đang bị deactivated; với cùng route config được reuse, một param-only navigation không nhất thiết đi qua cùng hành vi deactivation. Nếu yêu cầu bảo vệ nháp trong mọi tình huống, phải kiểm thử **trực tiếp A → B trên cùng route**, không chỉ A → trang khác.

### 18.2. Resolvers và guards

Một `resolve` có thể tải dữ liệu cho route trước khi component được kích hoạt. Nhưng route resolver có quy tắc chạy lại phụ thuộc `runGuardsAndResolvers` và cấu hình Router. Việc custom reuse component không tự quyết định resolver có chạy lại hay không.

Nếu dùng `route.data` từ resolver làm nguồn chi tiết, vẫn cần **quy tắc reset draft khi ID đổi** và kiểm tra giá trị resolved thuộc entity nào. Đừng gọi GET thủ công thêm lần nữa nếu resolver/Store đã là nguồn dữ liệu chính mà không có chủ ý.

### 18.3. Lỗi GET của A sau khi đã bắt đầu B

Lỗi A cũng là **stale response**, không chỉ thành công A. Mọi `loadFailed` phải kiểm tra owner và generation giống `loadSucceeded`. Nếu không, UI B có thể hiển thị banner “Không tải được A”.

### 18.4. ID thay đổi nhưng giá trị đã tải vẫn có cùng object reference

Không dùng so sánh object `===` để quyết định hai entity giống nhau. Identity nên là **ID có ý nghĩa nghiệp vụ**, không phải object nhận qua HTTP. Hai lần GET có thể tạo object khác tham chiếu cho cùng ID; ngược lại cache có thể giữ cùng object cho nhiều observer.

### 18.5. Fragment và `NavigationSkipped`

Khi fragment đổi, có thể cần scroll đến một phần tử nhưng không reset draft. Với navigation cùng URL bị skip, không tạo reset mới chỉ vì có hành động `router.navigate` được gọi; hãy dựa vào **identity hiện hành**.

### 18.6. Một màn hình chứa hai entity cùng lúc

Nếu một route hiển thị bảng so sánh A và B, một `EditorState` chỉ có `entityId` không đủ. Hãy lưu state **theo khóa entity**:

```ts
type DraftById = Readonly<Record<string, string>>;
```

Chỉ xóa nháp của ID phù hợp khi nghiệp vụ yêu cầu; không reset mọi nháp khi một panel chuyển focus.

### 18.7. Mismatch giữa path ID và response payload

Nếu gọi `/api/courses/A` mà API trả `{id:'B', ...}`, reducer ở phần 5 không nhận response đó. Đây là một **invariant bảo vệ UI**. Hãy log lỗi ở tầng API/telemetry có kiểm soát thay vì âm thầm coi B là dữ liệu hợp lệ của A.

### 18.8. Loại bỏ route khỏi cây nhưng vẫn giữ detached component

Với `RouteReuseStrategy` tùy chỉnh, một component có thể được lưu để dùng lại; trạng thái không tự biến mất. Chính sách reattach phải nêu rõ muốn **giữ draft theo entity** hay **đọc lại URL và reset**. Nếu lưu handle vô hạn, còn có nguy cơ giữ subscription/service quá lâu; cần cơ chế eviction và teardown rõ.

## 19. Lỗi thường gặp và checklist kiểm tra

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ đọc `route.snapshot.paramMap` ở field initializer | Giữ ID A khi component reused cho B | Quan sát `route.paramMap` |
| Đợi `ngOnDestroy` để reset mỗi lần đổi `:courseId` | Không chạy khi component reused | Reset theo **entity identity** |
| Reset draft tại mọi `NavigationStart` | Navigation có thể cancel, hoặc chỉ query đổi | Reset khi identity thực sự đổi |
| Dùng `mergeMap` để GET theo route param | Response A có thể ghi đè B | Dùng `switchMap` cho **read latest-wins** |
| Chỉ dùng `takeUntilDestroyed` | Không hủy GET khi ID đổi trong cùng instance | Kết hợp `switchMap` |
| `catchError` ngoài cùng | Một lỗi GET có thể kết thúc luồng param | Bắt lỗi ở mỗi inner |
| Giữ `draftTitle` trong root service không key | Nháp A chảy sang B | Component/route ownership hoặc draft map theo ID |
| Nghĩ route `providers` tạo service mới cho mọi ID | Service có thể giữ qua param-only nav | Reset tường minh theo ID |
| Chỉ guard theo ID | A1 có thể lọt qua khi A → B → A | Thêm `generation` |
| Tạo generation trong reducer bằng `Date.now()` | Transition không còn thuần | Tạo ở lớp điều phối, truyền trong action |
| Dùng cả local tab và query tab làm writable owner | State tab lệch URL | Chọn một nguồn chân lý |
| Reset mọi lần `queryParamMap` phát | Mất draft khi chỉ đổi filter/tab | So **identity params** |
| Chỉ test kết quả cuối B | Không chứng minh GET A bị hủy | Assert `requestA.cancelled` |
| Chỉ test đi sang route config khác | Bỏ sót lỗi reuse cùng config | Test `/courses/A` → `/courses/B` |
| Dùng `switchMap` cho PATCH quan trọng | Client unsubscribe không bảo đảm server rollback | Thiết kế mutation riêng, guard owner và concurrency |
| Coi `finalize` là thành công | Chạy cả lúc lỗi và unsubscribe | Thành công qua `next`/action riêng |
| Lưu state danh sách/cách chọn ở nhiều nơi cùng writable | Hai nguồn chân lý | Store/query owner và local editor rõ ràng |
| Reset khi resolver chưa rerun | Editor có thể nhận dữ liệu sai hoặc chưa cập nhật | Kiểm tra `runGuardsAndResolvers`, version và ownership |

### Checklist trước khi merge

- [ ] Xác định rõ entity key từ path, query hoặc cặp key route lồng nhau.
- [ ] Mô tả state nào thuộc entity và state nào thuộc URL/feature/global.
- [ ] Khi ID đổi, draft, lỗi và tab local được reset **trong một transition nhất quán**.
- [ ] `ActivatedRoute.paramMap` hoặc nguồn ID phản ứng được theo dõi; không chỉ dùng snapshot một lần.
- [ ] `distinctUntilChanged` chỉ xét key ảnh hưởng identity, không gộp nhầm hai entity.
- [ ] `switchMap` hủy HTTP cũ khi identity đổi; cleanup theo destroy vẫn có.
- [ ] Thành công **và** thất bại phải có guard ID + generation nếu nhiều nguồn có thể dispatch.
- [ ] Có chính sách với bản nháp chưa lưu trước khi điều hướng.
- [ ] `Router.events` dùng đúng mục đích, không reset chỉ vì navigation bắt đầu.
- [ ] Trường hợp đổi query/fragment mà giữ ID không làm mất bản nháp.
- [ ] Có test component **được tái sử dụng** qua A → B.
- [ ] Có test `TestRequest.cancelled` và `expectSubscriptions` nếu logic phức tạp.
- [ ] Component-scoped/route-scoped providers không được dùng thay reset per-ID.
- [ ] NgRx/Signal/Router có một owner rõ cho mỗi phần state.

## 20. Bài tập thực hành: editor khóa học theo route

Giả định route:

```ts
const routes: Routes = [
  { path: 'courses/:courseId', component: CourseEditorComponent },
];
```

Dữ liệu server:

```ts
const courseA = {
  id: 'A',
  title: 'Angular',
  description: 'Framework',
};

const courseB = {
  id: 'B',
  title: 'RxJS',
  description: 'Streams',
};
```

Mỗi tình huống sau là **độc lập**, trừ khi nêu rõ là một chuỗi. Không cộng dồn state giữa các tình huống không liên quan.

| Ca | Trạng thái/điều hướng | Kết quả kỳ vọng |
| --- | --- | --- |
| A | Mở `/courses/A`; GET A thành công | `entityId=A`, `load=ready`, draft=`'Angular'` |
| B | Đang ở A, sửa draft thành `'Angular mới'`, tab=`activity`; đi `/courses/B` | Ngay khi ID đổi: draft=`''`, tab=`overview`, `load=loading` |
| C | GET A đang pending; đi `/courses/B` | `GET A` bị unsubscribe, `GET B` được tạo |
| D | Đã ở B, callback của A generation cũ đến | Reducer từ chối action; state B không đổi |
| E | A generation 1 → B generation 2 → A generation 3; result của A1 đến | Từ chối A1 dù ID lại là A |
| F | `/courses/A?tab=overview` → `/courses/A?tab=activity` | Không reset nháp A nếu identity theo path ID |
| G | Điều hướng tới B bị guard chặn | Giữ state A; không reset chỉ vì có `NavigationStart` |
| H | GET A lỗi 500, sau đó chuyển B | Lỗi A không chấm dứt luồng Router; B vẫn tải |
| I | Component destroy khi GET pending | HTTP subscription được dọn |
| J | Bấm lưu PATCH A rồi chuyển B trước response | Callback PATCH A không cập nhật UI của B |
| K | Route lồng `/org/1/courses/A` → `/org/2/courses/A` | Reset nếu identity nghiệp vụ là `(orgId,courseId)` |
| L | Custom `RouteReuseStrategy` lưu component A | Chính sách khôi phục/reset phải được định nghĩa và test |

**Yêu cầu:**

1. Giải thích vì sao A → B có thể không gọi lại `ngOnInit`.
2. Thiết kế `EditorState` với `entityId`, `generation`, `load`, `draftTitle`, `tab`.
3. Viết `EditorAction` bằng discriminated union và `reduceEditor(previous,action)`.
4. Bảo đảm nhánh `routeChanged` reset đúng state theo entity mới.
5. Cấp generation ngoài reducer; kiểm tra ID + generation trong success và failure.
6. Viết Observable từ `ActivatedRoute.paramMap`, dùng `distinctUntilChanged` và `switchMap`.
7. Dùng `concat(of(routeChanged), http.get(...).pipe(map(...), catchError(...)))`.
8. Đặt `takeUntilDestroyed` ở sau `switchMap`.
9. Viết `computed` kiểm tra draft khác tiêu đề đã tải, không lưu duplicate `dirty` writable.
10. Viết `RouterTestingHarness` test A → B và assert cùng component instance.
11. Viết HTTP testing assert request A **bị hủy ngay** khi chuyển sang B.
12. Viết unit test chuỗi A1 → B2 → A3 từ chối `loadSucceeded(A,1)`.
13. Phân biệt query tab thuộc URL với tab local; khi nào reset, khi nào chỉ cập nhật URL?
14. Nếu dùng NgRx, phân tách server cache theo ID với bản nháp editor local.
15. Nêu ít nhất ba lý do không nên reset draft ở `NavigationStart`.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Router thường tái sử dụng component nếu hai URL khớp cùng route config; `ngOnInit` của instance cũ không chạy lại.
2. Có owner ID/generation và state có tag `missing/loading/ready/error`.
3. Transition thuần, không gọi Router/HTTP hoặc sửa input.
4. Khi B đến: `load=loading`, `draftTitle=''`, `tab='overview'`, `entityId='B'`.
5. Guard cả `id` lẫn `generation`; chỉ trùng ID là chưa đủ khi A→B→A.
6. `route.paramMap.pipe(map(p=>p.get('courseId')),distinctUntilChanged(),switchMap(...))`.
7. Action reset phát trước request mới; xử lý lỗi trong từng inner.
8. Vị trí sau `switchMap` dọn cả route stream và HTTP đang hoạt động.
9. `computed(() => state().load.kind==='ready' && state().draftTitle!==state().load.course.title)`; ở TypeScript nên đọc một snapshot trong callback để narrowing an toàn.
10. Test route A→B cùng config, `expect(second).toBe(first)` với reuse mặc định.
11. `expect(requestA.cancelled).toBeTrue()` sau navigation B và trước khi `flush` B.
12. State generation 3 không chấp nhận result generation 1 dù cùng ID A.
13. Nếu tab trong URL, dùng `queryParamMap` làm nguồn chân lý; nếu local, reset theo entity và không đọc query.
14. Store/cache giữ dữ liệu server key theo ID; local editor giữ draft cho entity hiện hành.
15. Guard có thể cancel, URL có thể chỉ đổi query/fragment, navigation có thể redirect/skipped.

</details>

## Ghi nhớ

**Phạm vi state của một thực thể không nhất thiết trùng vòng đời component Angular.** Chuyển `/courses/A` sang `/courses/B` thường tái sử dụng component nếu route config giống nhau, nên phải theo dõi **identity qua `ActivatedRoute.paramMap`** và reset state gắn với A khi ID đổi. Đặt quy tắc reset trong một **hàm chuyển trạng thái thuần**, dùng `switchMap` hủy request đọc A và `takeUntilDestroyed` dọn subscription khi owner thật sự bị hủy. Kiểm tra **ID + generation** để từ chối kết quả cũ trong những kiến trúc có nhiều nguồn hoặc chuỗi A → B → A. Không reset bừa tại `NavigationStart`; phân biệt query/fragment với identity, và chọn rõ owner giữa Router, local Signals, cache và NgRx. Kiểm thử cả **giá trị sau reset**, **component reuse** và **teardown HTTP**.

## Tham khảo chính thức

- [Angular — BaseRouteReuseStrategy](https://angular.dev/api/router/BaseRouteReuseStrategy): tái sử dụng khi route config giống nhau, kể cả khi params/query/fragment đổi.
- [Angular — Read route state](https://angular.dev/guide/routing/read-route-state): `ActivatedRoute`, `paramMap`, `queryParamMap` và snapshot.
- [Angular — Router lifecycle and events](https://angular.dev/guide/routing/lifecycle-and-events): `NavigationStart`, `NavigationEnd`, `NavigationCancel`, `NavigationError`, `NavigationSkipped`.
- [Angular — Testing routing and navigation](https://angular.dev/guide/routing/testing): `RouterTestingHarness`, điều hướng và kiểm thử tham số.
- [Angular — Define routes](https://angular.dev/guide/routing/define-routes): route params, nested routes và providers.
- [Angular — Customizing route behavior](https://angular.dev/guide/routing/customizing-route-behavior): route reuse và hành vi navigation.
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests): Observable HTTP và hủy subscription.
- [Angular — RxJS interop with Signals](https://angular.dev/ecosystem/rxjs-interop): `toSignal` và `takeUntilDestroyed`.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): thay inner subscription khi nguồn phát identity mới.
