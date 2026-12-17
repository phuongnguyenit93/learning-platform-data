# Gửi thao tác ghi bằng HttpClient và làm mới tài nguyên sau khi lưu thành công

Một trang quản trị khóa học dùng Angular Signals để hiển thị danh sách từ máy chủ. Người dùng sửa tên khóa học rồi bấm **Lưu**. Sau khi `PATCH` thành công, danh sách đang hiển thị phải lấy lại dữ liệu chính thức từ máy chủ — nhưng nếu ghi thất bại, trang không được tự nhận rằng thay đổi đã được lưu.

Đây là điểm giao nhau của hai cơ chế khác nhau:

- **`httpResource`/`resource`** quản lý việc **đọc** dữ liệu bất đồng bộ và cung cấp các Signal như `value`, `status`, `isLoading`, `error`.
- **`HttpClient`** thực hiện một **thao tác ghi có chủ đích** (`POST`, `PUT`, `PATCH`, `DELETE`); sau khi máy chủ xác nhận thành công, ứng dụng gọi **`resource.reload()`** để đồng bộ lại góc nhìn đọc.

Bài thuộc chương **Tải dữ liệu với Signals** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện với Signals, RxJS và NgRx; phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái.

**Phiên bản API:** ví dụ minh họa `httpResource` và `resource` theo tài liệu Angular hiện hành (API ổn định từ Angular v22). Nếu dự án đang dùng bản cũ hơn, hãy kiểm tra tài liệu đúng phiên bản trước khi áp dụng chữ ký API và bộ tiện ích kiểm thử.

Mục tiêu là thiết kế luồng **lệnh ghi → phản hồi thành công → làm mới dữ liệu đọc** rõ ràng, thay vì đưa thao tác ghi vào loader phản ứng hoặc tự sửa dữ liệu giao diện rồi hy vọng backend cũng thành công.

Sau bài học, bạn có thể:

1. Phân biệt tài nguyên đọc với lệnh ghi và giải thích vì sao không nên dùng `httpResource` cho mutation.
2. Hiểu `HttpClient` trả Observable **cold** và chỉ gửi request khi được subscribe.
3. Gọi `reload()` **sau thành công thực sự**, phân biệt yêu cầu reload được nhận với reload đã thành công.
4. Theo dõi trạng thái **đang lưu** và **đang đọc lại** riêng biệt.
5. Bảo vệ giao diện trước nhấn Lưu lặp, lỗi mạng, conflict và cập nhật chồng nhau.
6. Dùng `takeUntilDestroyed`, RxJS và Signals đúng vai trò khi component bị hủy.
7. Kiểm thử `PATCH` xảy ra trước `GET` làm mới, không reload khi lỗi và không để request cũ ghi đè dữ liệu mới.

## 1. Kiến trúc hai chiều: query để đọc, command để ghi

Xét danh sách các khóa học:

```ts
interface Course {
  readonly id: string;
  readonly title: string;
  readonly version: number;
}

interface UpdateCourseTitle {
  readonly title: string;
}
```

Một trang có thể đọc `/api/courses` và gửi cập nhật tên qua `PATCH /api/courses/:id`.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Angular Component
    participant R as httpResource (GET)
    participant A as HttpClient (PATCH)
    participant S as API / Database

    C->>R: Tạo resource đọc danh sách
    R->>S: GET /api/courses
    S-->>R: Danh sách hiện tại
    R-->>C: value() cập nhật

    U->>C: Sửa tiêu đề và bấm Lưu
    C->>A: subscribe PATCH
    A->>S: PATCH /api/courses/A
    S-->>A: 200 OK + bản ghi đã lưu
    A-->>C: next(savedCourse)
    C->>R: reload()
    R->>S: GET /api/courses (lượt mới)
    S-->>R: Danh sách chính thức sau lưu
    R-->>C: value() cập nhật
    C-->>U: Hiển thị dữ liệu mới
```

Các đối tượng có trách nhiệm khác nhau:

| Tầng | Trách nhiệm | Không nên làm |
| --- | --- | --- |
| API ghi | Gửi yêu cầu thay đổi và nhận xác nhận | Tự suy đoán đã lưu khi request còn đang chạy |
| Resource đọc | Tải/đọc lại danh sách, phát trạng thái và giá trị | Đưa lệnh ghi vào loader phụ thuộc Signal |
| State giao diện | Theo dõi `saving`, `saveError`, `saved` | Dùng `resource.isLoading()` thay cho trạng thái lưu |
| Chủ sở hữu subscription | Hủy request còn hoạt động khi scope không còn cần | `subscribe()` không giới hạn vòng đời ở nhiều vị trí |
| Máy chủ | Xác thực, kiểm tra quyền, phiên bản, lưu dữ liệu | Dựa vào trạng thái UI để bảo đảm nhất quán |

**Nguyên tắc chính:** resource đọc là **query model**, còn `HttpClient.post/put/patch/delete` là **command**. Đường quay về từ command thành công là **invalidation/refresh**, không phải đổi nguồn đọc thành một mutation.

## 2. Vì sao không dùng `resource`/`httpResource` để gửi POST, PUT?

Resource là một cơ chế **phản ứng** với các dependency của việc đọc dữ liệu. Chẳng hạn, một resource có thể tải lại khi `courseId()` thay đổi. Nếu đặt lệnh ghi trong loader, chỉ một thay đổi dependency, một lời gọi reload hoặc hủy scope có thể kích hoạt/hủy lệnh ghi ngoài chủ đích.

Phản ví dụ:

```ts
// SAI về kiến trúc: mutation trong reactive request.
// Không dùng cách này cho thao tác ghi quan trọng.
const unsafeSave = httpResource(() => ({
  url: '/api/courses/A',
  method: 'POST',
  body: { title: title() },
}));
```

Cơ chế đọc có thể chạy lại khi `title()` đổi hoặc khi gọi `reload()`. Kết quả: **người dùng gõ tên cũng có thể khởi phát một lệnh ghi**, và quá trình tự hủy/khởi tạo lại không có cùng ngữ nghĩa với một action “Lưu”.

Tương tự, việc dùng `resource({ loader: ... })` để thực thi một mutation tạo vấn đề khi loader được gọi lại hoặc bị abort.

Dùng API ghi có chủ đích:

```ts
// Bên trong lớp đã inject HttpClient:
saveTitle(courseId: string, title: string) {
  return this.http.patch<Course>(
    `/api/courses/${encodeURIComponent(courseId)}`,
    { title },
  );
}
```

Method chỉ **tạo Observable**. Lệnh PATCH thực sự được gửi khi caller đăng ký. Đây là quyền kiểm soát phù hợp với hành động người dùng, đồng thời cho phép `catchError`, `finalize`, `takeUntilDestroyed` và test HTTP.

**Không nhầm `reload()` với lệnh lưu:** `reload()` chỉ yêu cầu đọc lại dữ liệu do resource quản lý; nó không gửi PATCH thay người dùng.

## 3. Dùng `httpResource` để đọc danh sách và quan sát trạng thái

Với Angular có `httpResource`, một resource đọc có thể được tạo như sau:

```ts
import { httpResource } from '@angular/common/http';
import { Component, computed } from '@angular/core';

interface Course {
  readonly id: string;
  readonly title: string;
  readonly version: number;
}

@Component({
  selector: 'app-course-list',
  standalone: true,
  template: `
    @if (courses.isLoading()) {
      <p>Đang tải danh sách...</p>
    }

    @if (courses.error()) {
      <p role="alert">Không tải được danh sách.</p>
    }

    @if (courses.hasValue()) {
      <ul>
        @for (course of courses.value(); track course.id) {
          <li>{{ course.title }}</li>
        }
      </ul>
    }
  `,
})
export class CourseListComponent {
  readonly courses = httpResource<readonly Course[]>(
    () => '/api/courses',
  );

  readonly count = computed(() =>
    this.courses.hasValue() ? this.courses.value().length : 0,
  );
}
```

`httpResource` dùng cơ chế HTTP của Angular: interceptor, testing và các tùy chọn HTTP tương ứng vẫn áp dụng. Nó có các Signal và phương thức:

| API | Ý nghĩa |
| --- | --- |
| `courses.value()` | Giá trị đọc mới nhất; **có thể ném lỗi khi resource ở trạng thái error** |
| `courses.hasValue()` | Có giá trị hợp lệ; cũng là type guard trước khi đọc `value()` |
| `courses.isLoading()` | Resource đang xử lý một lần đọc/tải lại |
| `courses.error()` | Lỗi của việc **đọc dữ liệu** |
| `courses.status()` | Trạng thái resource, ví dụ `loading`, `reloading`, `resolved`, `error` |
| `courses.reload()` | Yêu cầu thực hiện lại việc đọc với tham số hiện tại |
| `courses.destroy()` | Hủy vòng đời resource khi cần quản lý trực tiếp |

Với `value()`, **không đọc vô điều kiện** trong nhánh lỗi. Hãy kiểm tra `hasValue()` trước, hoặc hiển thị thông báo từ `error()`. Điều này quan trọng vì đọc `value()` trong trạng thái lỗi có thể **throw**, không đơn giản trả mảng rỗng.

Một `GET` thành công trả `[]` khác với một `GET` bị lỗi; không dùng `courses.value() ?? []` như cách duy nhất để phân biệt hai tình huống.

### Cấu hình môi trường

Ứng dụng cần có HTTP provider tương ứng:

```ts
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
  ],
};
```

Endpoint `/api/courses` trong bài là API giả định. Trong dự án thật, cấu hình URL, interceptor, authentication và validation theo hợp đồng backend.

## 4. `HttpClient` cho thao tác ghi: request chỉ chạy khi subscribe

Các phương thức `HttpClient.post`, `put`, `patch`, `delete` trả **Observable lạnh**. Tạo Observable không đồng nghĩa gửi request ngay.

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';

interface Course {
  readonly id: string;
  readonly title: string;
  readonly version: number;
}

@Injectable({ providedIn: 'root' })
export class CourseApi {
  private readonly http = inject(HttpClient);

  updateTitle(courseId: string, title: string) {
    return this.http.patch<Course>(
      `/api/courses/${encodeURIComponent(courseId)}`,
      { title },
    );
  }
}
```

Caller cần đăng ký để request xảy ra:

```ts
// Trong component:
this.api.updateTitle('A', 'Angular nâng cao')
  .pipe(takeUntilDestroyed(this.destroyRef))
  .subscribe({
    next: saved => {
      console.log('Máy chủ xác nhận đã lưu:', saved);
    },
    error: err => {
      console.error('Không thể lưu:', err);
    },
  });
```

**Vì sao phải chú ý số lần subscribe?** Mỗi subscription vào cùng một Observable HTTP lạnh thông thường tạo request riêng. Hai subscription hoặc một `retry` sai chính sách có thể khiến một thao tác ghi được gửi **nhiều lần**.

Với việc tạo đơn hàng hoặc thêm mục mới (`POST`), gửi lặp có thể sinh bản ghi trùng. Đừng dùng `shareReplay` như một bảo đảm **exactly-once** cho mutation; muốn chống trùng ở mức hệ thống cần hợp đồng backend, ví dụ **idempotency key** hoặc kiểm tra phiên bản/khóa nghiệp vụ.

### `next` của HTTP không phải mọi lúc là một response cuối

Ví dụ trong bài dùng `http.patch<Course>(url, body)` mặc định chỉ phát **response body** thành công rồi hoàn thành. Nếu bạn dùng chế độ `observe: 'events'` để nhận upload progress, `next` có thể là nhiều loại `HttpEvent` trước khi lưu xong. Khi đó chỉ coi event **final response** là xác nhận hoàn tất, không reload ở lần phát tiến độ.

## 5. Quy tắc điều phối: chỉ `reload()` sau khi lưu thành công

Pipeline cơ bản:

```ts
saveTitle(): void {
  const id = this.selectedCourseId();
  const title = this.titleControl.value.trim();

  if (!id || !title) {
    return;
  }

  this.api.updateTitle(id, title).pipe(
    takeUntilDestroyed(this.destroyRef),
  ).subscribe({
    next: () => {
      // Chỉ chạy khi HttpClient phát response thành công.
      this.courses.reload();
    },
    error: () => {
      // Không reload chỉ để che việc PATCH thất bại.
      this.saveError.set('Không thể lưu thay đổi');
    },
  });
}
```

Cách tổ chức rõ thứ tự:

1. Snapshot ID và tiêu đề **tại lúc bấm Lưu**.
2. Khởi động PATCH đúng một lần.
3. Khi PATCH thành công, phát trạng thái lưu thành công và gọi `reload()`.
4. Resource phát trạng thái tải lại; khi `GET` mới xong, `value()` cập nhật.
5. Nếu PATCH lỗi, hiển thị lỗi; **không tuyên bố đã lưu và không tự gọi reload theo đường thành công**.

### Sơ đồ trạng thái hai tầng

```mermaid
flowchart TD
    A["UI: đã chọn khóa học và nhập tiêu đề"] --> B{"Bấm Lưu"}
    B --> C["saveStatus = saving"]
    C --> D["HttpClient PATCH"]
    D -->|"response thành công"| E["saveStatus = saved"]
    E --> F["resource.reload()"]
    F --> G["resource: reloading"]
    G --> H{"GET mới"}
    H -->|"thành công"| I["resource: resolved, value mới"]
    H -->|"lỗi"| J["resource: error, hiển thị lỗi tải lại"]
    D -->|"lỗi PATCH"| K["saveStatus = error; không reload"]
```

**Hai lỗi khác nhau:**

- **Lỗi PATCH**: chưa thể khẳng định thay đổi đã được lưu. UI cần thông báo lưu thất bại.
- **Lỗi GET sau PATCH thành công**: máy chủ đã xác nhận ghi, nhưng UI **chưa tải lại được**. Không đánh đồng điều này với “lưu thất bại”, và không tự gửi PATCH lần nữa chỉ vì GET lỗi.

Việc tách hai tầng trạng thái giúp xử lý đúng tình huống “đã lưu nhưng dữ liệu hiển thị chưa đồng bộ”.

## 6. Ví dụ Angular hoàn chỉnh: chỉnh tên, lưu, tải lại

Ví dụ dưới dùng Angular `httpResource` để đọc danh sách và `HttpClient.patch` để ghi. Có trạng thái lưu độc lập, chặn nhấn Lưu lặp và bảo vệ vòng đời subscription.

### Component độc lập

```ts
import {
  HttpClient, HttpErrorResponse, httpResource,
} from '@angular/common/http';
import {
  Component, DestroyRef, computed, inject, signal,
} from '@angular/core';
import { ReactiveFormsModule, FormControl } from '@angular/forms';
import { takeUntilDestroyed, toSignal } from '@angular/core/rxjs-interop';
import { startWith } from 'rxjs';

interface Course {
  readonly id: string;
  readonly title: string;
  readonly version: number;
}

type SaveState =
  | { readonly status: 'idle'; readonly message: null }
  | { readonly status: 'saving'; readonly message: null }
  | { readonly status: 'saved'; readonly message: string }
  | { readonly status: 'error'; readonly message: string };

@Component({
  selector: 'app-course-admin',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <h2>Quản lý khóa học</h2>

    @if (courses.isLoading()) {
      <p>Đang tải dữ liệu từ máy chủ...</p>
    }
    @if (courses.error()) {
      <p role="alert">
        Không tải được danh sách.
        <button type="button" (click)="reloadCourses()">
          Thử tải lại
        </button>
      </p>
    }

    @if (courses.hasValue()) {
      <ul>
        @for (course of courses.value(); track course.id) {
          <li>
            {{ course.title }}
            <button type="button" (click)="selectCourse(course.id)">
              Chọn sửa
            </button>
          </li>
        }
      </ul>
    }

    <label for="new-title">Tiêu đề mới</label>
    <input id="new-title" [formControl]="titleControl" />

    <button
      type="button"
      (click)="saveTitle()"
      [disabled]="!canSave()"
    >
      {{ saveState().status === 'saving' ? 'Đang lưu...' : 'Lưu' }}
    </button>

    @if (saveState().message; as message) {
      <p [attr.role]="saveState().status === 'error' ? 'alert' : null">
        {{ message }}
      </p>
    }
  `,
})
export class CourseAdminComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  // Nguồn đọc: resource GET. Không gửi mutation ở đây.
  readonly courses = httpResource<readonly Course[]>(
    () => '/api/courses',
  );

  readonly selectedCourseId = signal<string | null>(null);
  readonly titleControl = new FormControl('', { nonNullable: true });
  readonly titleValue = toSignal(
    this.titleControl.valueChanges.pipe(
      startWith(this.titleControl.value),
    ),
    { initialValue: this.titleControl.value },
  );
  readonly saveState = signal<SaveState>({
    status: 'idle',
    message: null,
  });

  readonly selectedCourse = computed(() => {
    if (!this.courses.hasValue()) {
      return null;
    }
    const id = this.selectedCourseId();
    return this.courses.value().find(course => course.id === id) ?? null;
  });

  readonly canSave = computed(() =>
    this.selectedCourse() !== null
    && this.titleValue().trim().length > 0
    && !this.courses.isLoading()
    && this.saveState().status !== 'saving',
  );

  selectCourse(id: string): void {
    if (!this.courses.hasValue()) {
      return;
    }
    const course = this.courses.value().find(item => item.id === id);
    if (!course) {
      return;
    }

    this.selectedCourseId.set(id);
    this.titleControl.setValue(course.title);
    this.saveState.set({ status: 'idle', message: null });
  }

  saveTitle(): void {
    if (!this.canSave()) {
      return;
    }

    // Snapshot input: không dùng lại giá trị form đang tiếp tục thay đổi.
    const id = this.selectedCourseId();
    const title = this.titleControl.value.trim();
    if (!id || !title) {
      this.saveState.set({
        status: 'error',
        message: 'Cần chọn khóa học và nhập tiêu đề hợp lệ',
      });
      return;
    }

    this.saveState.set({ status: 'saving', message: null });

    this.http.patch<Course>(
      `/api/courses/${encodeURIComponent(id)}`,
      { title },
    ).pipe(
      takeUntilDestroyed(this.destroyRef),
    ).subscribe({
      next: () => {
        this.saveState.set({
          status: 'saved',
          message: 'Máy chủ đã xác nhận lưu thành công',
        });

        // Chỉ tải lại sau khi HTTP PATCH trả thành công.
        const started = this.courses.reload();
        if (!started) {
          this.saveState.set({
            status: 'saved',
            message: 'Đã lưu, nhưng chưa khởi động được lần tải lại',
          });
        }
      },
      error: (err: unknown) => {
        const message = err instanceof HttpErrorResponse
          && (err.status === 409 || err.status === 412)
          ? 'Dữ liệu đã thay đổi trên máy chủ; cần kiểm tra bản mới'
          : 'Không thể lưu thay đổi. Hãy thử lại.';

        this.saveState.set({ status: 'error', message });
      },
    });
  }

  reloadCourses(): void {
    this.courses.reload();
  }
}
```

### Lưu ý khi dùng ví dụ

- `titleValue = toSignal(titleControl.valueChanges...)` biến nội dung form thành Signal. Nhờ vậy `canSave` thực sự được đánh dấu lại khi người dùng nhập/xóa, thay vì đọc trực tiếp thuộc tính `titleControl.valid` không phản ứng. `saveTitle()` vẫn kiểm tra dữ liệu đã `trim()` tại thời điểm gửi. Trong ứng dụng thật, bổ sung `Validators.required`, độ dài hợp lệ và thông báo lỗi form.
- `saveState` và `courses` **không phải cùng một trạng thái**. `saved` có thể đúng trong khi resource vẫn `reloading`.
- Nếu danh sách thay đổi và khóa học đã chọn biến mất, `selectedCourse()` trở thành `null`. Có thể áp dụng `linkedSignal` hoặc một chính sách chọn lại hợp lệ để xử lý.
- `courses.reload()` có thể trả `false` trong một số điều kiện; đừng hiển thị “đã cập nhật danh sách” chỉ vì gọi được method.

Ví dụ chỉ sử dụng một trường `title` nhưng nguyên tắc tương tự áp dụng cho tạo mới, chỉnh sửa và xóa có xác nhận.

### Vì sao trạng thái form cần đi vào đồ thị Signal?

`computed` chỉ tự theo dõi những **Signal thực sự được đọc bên trong**. `FormControl.value` và `.valid` là trạng thái của Reactive Forms, không tự biến thành Signal. Nếu tính khả năng lưu chỉ bằng `this.titleControl.valid`, nút bấm có thể không được cập nhật khi người dùng xóa nội dung. Trong ví dụ trên, `toSignal(valueChanges)` được tạo **một lần ở field initializer** để đồng bộ giá trị nhập với đồ thị Signals; `selectedCourse()` và `saveState()` cũng là dependency phản ứng. Đọc lại `canSave()` không tạo subscription HTTP mới.

Nếu cần kiểm tra đồng thời trạng thái validator thay đổi bất đồng bộ, hãy theo dõi thêm `statusChanges` và tổ chức một Signal/Observable dành riêng cho tính hợp lệ, thay vì coi `valueChanges` là nguồn duy nhất cho mọi thay đổi validator.

## 7. Đọc đúng ý nghĩa của `reload()`

`reload()` là **đề nghị bắt đầu một lần đọc lại** theo dependency/params hiện tại. Nó trả `boolean`, nhưng giá trị đó **không phải** kết quả GET.

```ts
const started = courses.reload();

if (started) {
  // Yêu cầu reload được chấp nhận.
  // KHÔNG đồng nghĩa server đã trả danh sách mới.
} else {
  // Reload không được khởi động trong trạng thái hiện tại.
}
```

Một số trường hợp `reload()` có thể trả `false`:

- Resource **đang tải** nên yêu cầu reload không được nhận.
- Tham số resource hiện tại là `undefined` (không có request hợp lệ).
- Việc tính tham số gặp lỗi hoặc loader không thể thực thi theo cấu hình.
- Resource đã bị destroy hoặc một trạng thái không hỗ trợ khởi động lại.

Khi reload được chấp nhận, trạng thái và giá trị có thể thay đổi **bất đồng bộ**, vì yêu cầu thực tế còn phải được lên lịch và HTTP chưa chắc hoàn thành. `HttpResourceRef.reload()` không đồng bộ với thời điểm response đến.

### Trạng thái resource

Các trạng thái thường gặp:

| `status()` | Ý nghĩa | UI thường làm gì? |
| --- | --- | --- |
| `'idle'` | Không có request hợp lệ, loader chưa chạy | Hướng dẫn chọn bộ lọc/ID |
| `'loading'` | Đang tải vì dependency/params thay đổi | Hiển thị đang tải |
| `'reloading'` | Đang đọc lại theo `reload()` | Hiển thị làm mới, có thể vẫn dùng dữ liệu trước |
| `'resolved'` | Đã nhận dữ liệu hợp lệ | Hiển thị dữ liệu |
| `'error'` | Lượt đọc thất bại | Hiển thị lỗi, tránh đọc `value()` trực tiếp |
| `'local'` | Giá trị đã được cập nhật cục bộ qua API writable của resource | Phân biệt giá trị local với dữ liệu xác nhận từ server |

**Không** gộp `isLoading()` của resource với cờ `saving`. Trong thao tác ghi, có thể xảy ra:

```text
saveStatus = saving   resource.status = resolved
saveStatus = saved    resource.status = reloading
saveStatus = saved    resource.status = resolved
saveStatus = saved    resource.status = error
```

Tình huống cuối là **lưu đã được xác nhận** nhưng **tải lại thất bại**. UI cần cho thử tải lại và giữ thông tin lưu thành công, không đánh đồng thành một lỗi chung.

### Điều gì xảy ra khi `reload()` trả `false` sau một lần lưu thành công?

Đừng âm thầm bỏ qua tình huống này nếu tính nhất quán là yêu cầu. Có thể thiết kế một hàng đợi invalidation, chờ resource hết tải rồi thực hiện reload có kiểm soát, hoặc chuyển trạng thái UI thành “cần đồng bộ”. Không nên viết một `effect` vô hạn cứ thấy `false` lại gọi `reload()` — dễ tạo vòng lặp/các request bất ngờ.

Trong các màn hình đơn giản, chặn lệnh Lưu khi resource đang tải làm giảm khả năng va chạm, nhưng **không loại bỏ mọi race** (ví dụ một component khác chủ động reload cùng resource). Cần một owner cho chính sách invalidation khi hệ thống phức tạp.

## 8. Lựa chọn khác: `resource({ params, loader })` cho nguồn đọc Promise

Nếu ứng dụng dùng `resource` thuần thay vì `httpResource`, nguyên tắc **ghi bằng `HttpClient`, đọc lại bằng `resource.reload()`** vẫn giữ nguyên.

```ts
import { Component, inject, resource, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { firstValueFrom } from 'rxjs';

interface Course {
  readonly id: string;
  readonly title: string;
}

@Component({
  selector: 'app-course-resource-alternative',
  standalone: true,
  template: `
    @if (courses.hasValue()) {
      <p>Có {{ courses.value().length }} khóa học.</p>
    }
  `,
})
export class CourseResourceAlternativeComponent {
  private readonly http = inject(HttpClient);

  readonly query = signal('');

  readonly courses = resource({
    params: () => ({ q: this.query().trim() }),
    loader: async ({ params, abortSignal }): Promise<readonly Course[]> => {
      // Ở đây dùng fetch để minh họa AbortSignal của resource.
      const url = '/api/courses?q=' + encodeURIComponent(params.q);
      const response = await fetch(url, { signal: abortSignal });

      if (!response.ok) {
        throw new Error('Không tải được khóa học');
      }

      return response.json() as Promise<readonly Course[]>;
    },
  });

  // Phần ghi vẫn dùng HttpClient, không đưa vào loader:
  save(courseId: string, title: string) {
    return this.http.patch<Course>(
      `/api/courses/${encodeURIComponent(courseId)}`,
      { title },
    );
  }
}
```

`resource` dùng **Promise loader** có `abortSignal`, còn `httpResource` kết nối trực tiếp với `HttpClient` và các interceptor/test HTTP của Angular. Trong ví dụ trên, `fetch` thuộc tầng đọc; `HttpClient.patch` thuộc tầng ghi.

Khi tham số `query` thay đổi trong lúc đang tải, resource có thể abort lượt tải cũ; khi cần đọc lại **cùng tham số** sau ghi, gọi `courses.reload()`.

**Không dùng `firstValueFrom(http.get(...))` trong loader rồi mặc định rằng abort của resource sẽ hủy chính HTTP Observable đó.** Nếu muốn gắn hủy, phải có cơ chế nối `abortSignal` với subscription tương ứng. Với dữ liệu HTTP thuần trong Angular, `httpResource` thường là lựa chọn tự nhiên hơn vì hỗ trợ hủy và HttpClient integration sẵn.

## 9. Tham số phản ứng: reload danh sách nào sau khi lưu?

Resource có thể phụ thuộc bộ lọc hoặc trang hiện tại:

```ts
import { httpResource } from '@angular/common/http';
import { signal } from '@angular/core';

readonly level = signal<'all' | 'beginner' | 'advanced'>('all');

readonly courses = httpResource<readonly Course[]>(() => ({
  url: '/api/courses',
  params: { level: this.level() },
}));
```

Cần phân biệt:

- `level.set('advanced')` làm **params thay đổi** → resource có thể tự tạo một GET mới cho bộ lọc mới.
- `courses.reload()` dùng **params hiện tại** để tải lại cùng góc nhìn, ví dụ sau khi một PATCH thành công.
- Một PATCH lưu khóa học A không nên luôn reload một tài nguyên **khác scope**, nếu người dùng đã chuyển sang màn hình khác và chủ sở hữu resource không còn liên quan.

### Race khi đổi bộ lọc trong lúc PATCH đang chạy

```text
t0: filter = beginner; người dùng sửa khóa học A và bấm Lưu
t1: PATCH(A) đang chạy
t2: filter = advanced; resource chuyển sang đọc danh sách advanced
t3: PATCH(A) thành công
t4: gọi resource.reload() → tải lại filter advanced hiện tại
```

Điều này **không nhất thiết sai**. Nếu màn hình giờ đang hiển thị advanced, làm mới màn hình hiện tại là hợp lý. Nhưng nếu nghiệp vụ đòi đồng bộ đúng danh sách beginner vừa sửa, một `reload()` không có tham số chưa đủ.

Các phương án thiết kế:

1. Resource theo màn hình hiện tại: reload params hiện tại và chấp nhận chính sách đó.
2. Cache theo khóa query/ID: invalidation mục A hoặc danh sách beginner đúng key trong cache/query layer.
3. NgRx Store: phát action `updateSucceeded({ id, ... })`, rồi reducer/effect cập nhật hoặc invalidates feature tương ứng.
4. Điều hướng: khi lưu thành công, chuyển về màn hình đúng phạm vi rồi kích hoạt đọc lại nếu cần.

**Không hardcode giả định** `reload()` tải lại URL/tập dữ liệu tại lúc PATCH bắt đầu; resource phản ứng theo **tham số hiện tại**.

## 10. Chặn submit lặp và chọn chính sách concurrency

Trong một nút Lưu, cách đơn giản là có Signal `saving` và chặn khi đang gửi:

```ts
if (this.saveState().status === 'saving') {
  return;
}
this.saveState.set({ status: 'saving', message: null });
```

Nhưng đối với nhiều nút, auto-save hoặc hàng đợi cập nhật, cần xác định **toán tử RxJS** theo hợp đồng nghiệp vụ.

| Toán tử/mẫu | Khi event lưu đến trong lúc đang lưu | Phù hợp với |
| --- | --- | --- |
| `exhaustMap` | Bỏ qua lệnh mới trong lúc lệnh cũ còn chạy | Ngăn double-click một nút submit |
| `concatMap` | Xếp hàng, chạy lần lượt | Ghi liên tiếp cần giữ thứ tự |
| `mergeMap` | Có thể chạy đồng thời | Các ghi độc lập, không cùng một thực thể |
| `switchMap` | Hủy subscription ghi cũ khi có lệnh mới | **Thường không an toàn** cho mutation |
| Cờ `saving` + `HttpClient.subscribe` | Từ chối lệnh mới trong lúc chờ | Component nhỏ, một nút Lưu |

**Cảnh báo về `switchMap` cho mutation:** hủy subscription phía client không bảo đảm máy chủ **đã hoàn tác** lệnh POST/PATCH trước đó. Nếu dùng `switchMap` để gửi lưu liên tục, request cũ có thể vẫn thực thi trên server, còn response bị bỏ qua. Kết quả cuối có thể khó dự đoán.

Ví dụ điều phối nhiều click bằng `exhaustMap`:

```ts
import { HttpClient, httpResource } from '@angular/common/http';
import { DestroyRef, Injectable, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject, catchError, exhaustMap, map, of } from 'rxjs';

interface Course {
  readonly id: string;
  readonly title: string;
  readonly version: number;
}

interface SaveCommand {
  readonly id: string;
  readonly title: string;
}

type SaveOutcome =
  | { readonly kind: 'saved'; readonly course: Course }
  | { readonly kind: 'failed'; readonly message: string };

@Injectable()
export class CourseSaveFacade {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);
  private readonly saveRequests = new Subject<SaveCommand>();

  readonly courses = httpResource<readonly Course[]>(() => '/api/courses');
  readonly saveOutcome = signal<SaveOutcome | null>(null);

  constructor() {
    // Một subscription duy nhất thuộc vòng đời facade.
    this.saveRequests.pipe(
      exhaustMap(command =>
        this.http.patch<Course>(
          `/api/courses/${encodeURIComponent(command.id)}`,
          { title: command.title },
        ).pipe(
          map((course): SaveOutcome => ({ kind: 'saved', course })),
          // Phục hồi trong từng inner, để lần click sau vẫn hoạt động.
          catchError(() => of<SaveOutcome>({
            kind: 'failed',
            message: 'Không thể lưu',
          })),
        ),
      ),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(outcome => {
      this.saveOutcome.set(outcome);
      if (outcome.kind === 'saved') {
        this.courses.reload();
      }
    });
  }

  requestSave(id: string, title: string): void {
    this.saveRequests.next({ id, title });
  }
}
```

Đoạn trên có **một subscription trong constructor của facade**, nên click mới được xử lý và tự dọn khi scope bị hủy. Component phải cung cấp `CourseSaveFacade` ở phạm vi phù hợp (chẳng hạn `providers: [CourseSaveFacade]` trên component) và gọi `requestSave(...)`; không đăng ký lại cùng luồng lệnh ghi ở các consumer khác. Chỉ outcome `saved` kích hoạt reload, còn `failed` giữ resource cũ. Nếu `reload()` trả `false`, facade thực tế cần thêm trạng thái “chưa đồng bộ” như phần 7.

Với nghiệp vụ lưu nhiều lần liên tiếp, `concatMap` có thể hợp lý hơn nhưng cần quyết định cách gộp command và xử lý lỗi; với autosave, có thể cần debounce event **trước** khi tạo lệnh ghi, không chỉ đổi sang `switchMap` mà bỏ qua hậu quả phía server.

## 11. Lỗi HTTP, conflict và retry đúng cách

HTTP mutation có thể lỗi vì mạng, xác thực, validation hoặc xung đột phiên bản. Lỗi tải lại **khác** lỗi ghi.

```ts
import { HttpErrorResponse } from '@angular/common/http';

function saveFailureMessage(err: unknown): string {
  if (!(err instanceof HttpErrorResponse)) {
    return 'Không thể lưu thay đổi.';
  }

  if (err.status === 0) {
    return 'Không kết nối được máy chủ.';
  }
  if (err.status === 400 || err.status === 422) {
    return 'Dữ liệu không hợp lệ. Hãy kiểm tra lại.';
  }
  if (err.status === 401 || err.status === 403) {
    return 'Bạn không có quyền thực hiện thao tác này.';
  }
  if (err.status === 409 || err.status === 412) {
    return 'Dữ liệu trên máy chủ đã thay đổi. Cần tải bản mới.';
  }
  return 'Máy chủ chưa thể lưu thay đổi.';
}
```

### Conflict với dữ liệu có phiên bản

Nếu máy chủ dùng optimistic concurrency, có thể gửi phiên bản/ETag:

```ts
this.http.patch<Course>(
  `/api/courses/${encodeURIComponent(id)}`,
  { title },
  {
    headers: { 'If-Match': etagFromServer },
  },
);
```

Đây là **ví dụ hợp đồng API**: `If-Match` chỉ có ý nghĩa khi server cung cấp ETag và kiểm tra điều kiện cập nhật; không tự phát sinh ETag rồi cho rằng backend đã hỗ trợ.

Nếu server trả `409 Conflict` hoặc `412 Precondition Failed`, UI có thể:

1. Cho biết bản dữ liệu đã thay đổi.
2. Giữ nội dung chỉnh sửa cục bộ của người dùng để tránh mất công nhập.
3. Cung cấp nút **Tải bản mới** (`resource.reload()`).
4. Cho người dùng giải quyết xung đột hoặc thử gửi lại sau khi xem bản mới.

Không tự động gửi lại PATCH bằng dữ liệu cũ mà bỏ qua xung đột, trừ khi nghiệp vụ cho phép chính sách ghi đè có kiểm soát.

### Retry mutation không giống retry GET

Một request ghi timeout hoặc mất kết nối có **kết quả chưa xác định**: có thể server đã thực hiện ghi nhưng response không đến client. `retry({count: 2})` có thể gửi lệnh ghi thêm lần nữa. Với POST tạo mới, điều đó có thể tạo dữ liệu trùng.

Ưu tiên:

- Backend có idempotency key cho những lệnh dễ gửi lặp.
- Với PUT/PATCH, kiểm tra tính idempotent theo API cụ thể.
- Cho người dùng xác minh trạng thái mới bằng GET/reload trước khi thử lại lệnh khi kết quả chưa rõ.
- Đặt giới hạn retry và thông báo trạng thái nhất quán.

**Không có cơ chế RxJS nào tự biến mutation bất đồng bộ thành bảo đảm exactly-once trên mạng.**

## 12. Optimistic update hay reload sau thành công?

Có hai chiến lược chính:

### Pessimistic: chờ PATCH thành công rồi GET lại

```text
Người dùng lưu
 → POST/PATCH đang chạy
 → thành công
 → resource.reload()
 → GET xong
 → UI dùng dữ liệu từ máy chủ
```

Ưu điểm: đơn giản, dễ kiểm thử, dữ liệu phản ánh kết quả được server chấp nhận. Nhược điểm: cần thêm một lượt GET, UI cập nhật chậm hơn.

### Optimistic: cập nhật UI trước phản hồi server

```text
Người dùng lưu
 → cập nhật danh sách local ngay
 → PATCH đang chạy
 → nếu thành công: có thể reload để đối soát
 → nếu lỗi: rollback hoặc chuyển sang trạng thái lỗi
```

Với một `WritableResource`, có thể gọi `resource.set(...)` hoặc `resource.update(...)` để thay giá trị local. Nhưng **đây không phải ghi vào server**:

```ts
// Minh họa: cần đảm bảo resource.hasValue() trước khi cập nhật.
if (this.courses.hasValue()) {
  this.courses.update(items =>
    items.map(course =>
      course.id === id ? { ...course, title } : course,
    ),
  );
}
```

Điều này có thể chuyển resource sang trạng thái local và hiển thị nội dung mới, nhưng **không chứng minh PATCH đã lưu**. Nếu sau đó PATCH lỗi, UI cần rollback từ snapshot phù hợp hoặc báo trạng thái pending/conflict.

Trong hệ thống có nhiều cập nhật đồng thời, snapshot rollback thô có thể **ghi đè một thay đổi mới hơn**. Cần thiết kế version, pending mutation ID hoặc cache layer quản lý optimistic updates thay vì chỉ `set(oldArray)` một cách vô điều kiện.

**Khuyến nghị học tập:** bắt đầu với **PATCH thành công → reload**; chỉ dùng optimistic update khi trải nghiệm sản phẩm thực sự cần và có chiến lược khôi phục rõ ràng.

## 13. Vòng đời: `takeUntilDestroyed` và giới hạn của việc hủy mutation

Subscription thủ công vào một Observable HTTP thường cần được dọn khi component không còn sống, ngay cả khi HTTP thông thường tự complete sau phản hồi.

```ts
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

private readonly destroyRef = inject(DestroyRef);

save(id: string, title: string): void {
  this.http.patch(`/api/courses/${id}`, { title }).pipe(
    takeUntilDestroyed(this.destroyRef),
  ).subscribe({
    next: () => this.courses.reload(),
  });
}
```

Trong component, `takeUntilDestroyed` ở cuối chuỗi tạo subscription có vòng đời theo `DestroyRef`. Nếu component bị hủy trước response, subscriber không nhận kết quả muộn và không gọi reload từ handler sau khi owner biến mất.

**Nhưng:** việc unsubscribe của `HttpClient` thường abort request phía client, **không bảo đảm backend hoàn tác một mutation đã bắt đầu**. Nếu operation phải tiếp tục ngay cả khi user điều hướng, bạn cần chủ sở hữu dài hơn component (facade/service theo feature, hoặc một cơ chế job phía server), không chỉ bỏ cơ chế cleanup để hy vọng request chắc chắn hoàn tất.

### Phân biệt owner của read và write

| Công việc | Owner thường phù hợp |
| --- | --- |
| Resource đọc của một màn hình | Component hoặc facade scoped theo route |
| Nút sửa tên chỉ liên quan màn hình | Component với `takeUntilDestroyed` |
| Mutation cần hoàn thành dù màn hình đóng | Service/job manager có owner lâu hơn, trạng thái theo dõi riêng |
| Cache chung giữa nhiều màn hình | Store/query layer hoặc service được thiết kế cache |
| Analytics theo thao tác lưu | Lớp telemetry riêng, không gắn vào `computed` |

Không `subscribe()` lồng trong `tap` để gửi mutation mà không quản lý lifecycle. Lệnh ghi nên có một điểm điều phối rõ ràng và một subscription owner.

## 14. NgRx và mô hình action: lưu thành công rồi invalidation

Với ứng dụng lớn, NgRx có thể đóng vai trò chủ sở hữu các hành động:

```mermaid
flowchart LR
    A["saveRequested action"] --> B["Effect gọi HttpClient PATCH"]
    B -->|"thành công"| C["saveSucceeded action"]
    B -->|"lỗi"| D["saveFailed action"]
    C --> E["Reducer cập nhật state"]
    C --> F["Invalidation / refresh read model"]
    F --> G["Resource reload hoặc GET action"]
    G --> H["Selector/Signal hiển thị"]
```

Nguyên tắc giống component:

- **Effect** gọi mutation khi có action rõ ràng.
- **Reducer** là hàm thuần, không gọi HTTP và không `resource.reload()` như side effect.
- Thành công có thể phát action `saveSucceeded`, từ đó feature owner quyết định reload resource hoặc cập nhật Store.
- Thất bại phát `saveFailed` và **không tự phát `loadSucceeded`**.
- Nếu resource và Store cùng nắm một bản sao danh sách, cần làm rõ **nguồn chân lý**. Tránh một hiệu ứng cập nhật resource, hiệu ứng khác cập nhật Store mà không có quy ước đồng bộ.

Ví dụ minh họa phần mutation trong Effect:

```ts
import { createEffect, ofType, Actions } from '@ngrx/effects';
import { catchError, concatMap, map, of } from 'rxjs';

readonly saveCourse$ = createEffect(() =>
  this.actions$.pipe(
    ofType(courseActions.saveRequested),
    concatMap(({ id, title }) =>
      this.api.updateTitle(id, title).pipe(
        map(course => courseActions.saveSucceeded({ course })),
        catchError(() =>
          of(courseActions.saveFailed({
            message: 'Không thể lưu khóa học',
          })),
        ),
      ),
    ),
  ),
);
```

Đoạn trên giả định `actions$`, `api`, `courseActions` được định nghĩa ở Effect/feature thực tế. `concatMap` giữ thứ tự lệnh ghi; một ứng dụng khác có thể dùng `exhaustMap` cho một nút submit hoặc mô hình queue keyed theo entity.

**Không** tự subscribe Effect nhiều lần chỉ để thêm một reload; chọn một owner cho mỗi side effect.

## 15. Kiểm thử Angular HTTP: PATCH trước, GET làm mới sau

Mục tiêu kiểm thử không chỉ là “tiêu đề cuối đúng”, mà còn xác nhận **thứ tự** và **phạm vi** các request.

Ví dụ dùng `CourseAdminComponent` ở phần 6, `HttpTestingController` và các helper trong Angular hiện hành.

**Cấu trúc file test:** ba khối code của mục 15.1–15.3 là **ba phần liên tiếp của cùng một file `.spec.ts`**. Khối đầu mở `describe` và cấu hình `beforeEach`, khối cuối đóng `describe`. Hãy ghép cả ba khối theo thứ tự để chạy cùng bộ test; các `it` tự tạo fixture và không dùng chung state.

### 15.1. Test đường thành công

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

describe('CourseAdminComponent save → reload', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [CourseAdminComponent],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
  });

  it('chỉ GET lại sau khi PATCH thành công', async () => {
    const fixture = TestBed.createComponent(CourseAdminComponent);
    const component = fixture.componentInstance;
    const httpMock = TestBed.inject(HttpTestingController);

    // httpResource lên lịch tải qua cơ chế phản ứng của Angular.
    TestBed.tick();

    const firstGet = httpMock.expectOne({
      method: 'GET',
      url: '/api/courses',
    });

    firstGet.flush([
      { id: 'A', title: 'Angular cũ', version: 1 },
    ]);
    await fixture.whenStable();

    component.selectCourse('A');
    component.titleControl.setValue('Angular nâng cao');
    component.saveTitle();

    const patch = httpMock.expectOne({
      method: 'PATCH',
      url: '/api/courses/A',
    });

    expect(patch.request.body).toEqual({
      title: 'Angular nâng cao',
    });

    // Đang PATCH: chưa được có GET làm mới.
    httpMock.expectNone({
      method: 'GET',
      url: '/api/courses',
    });

    patch.flush({
      id: 'A',
      title: 'Angular nâng cao',
      version: 2,
    });

    // PATCH thành công mới kích hoạt reload; resource lên lịch GET.
    TestBed.tick();

    const secondGet = httpMock.expectOne({
      method: 'GET',
      url: '/api/courses',
    });

    secondGet.flush([
      { id: 'A', title: 'Angular nâng cao', version: 2 },
    ]);
    await fixture.whenStable();

    expect(component.courses.hasValue()).toBeTrue();
    expect(component.courses.value()[0].title).toBe('Angular nâng cao');
    expect(component.saveState().status).toBe('saved');

    fixture.destroy();
    httpMock.verify();
  });
```

**Phần quan trọng:** trước khi `patch.flush(...)`, `expectNone(GET)` chứng minh chưa làm mới. Sau phản hồi thành công, `expectOne(GET)` chứng minh có tải lại. Kiểm thử nhận response thứ hai và kiểm tra Signal là bằng chứng dữ liệu hiển thị đã được đồng bộ.

### 15.2. Test đường PATCH lỗi: không reload

```ts
it('PATCH lỗi thì hiển thị lỗi và không gọi reload', async () => {
  const fixture = TestBed.createComponent(CourseAdminComponent);
  const component = fixture.componentInstance;
  const httpMock = TestBed.inject(HttpTestingController);

  TestBed.tick();

  httpMock.expectOne({
    method: 'GET',
    url: '/api/courses',
  }).flush([
    { id: 'A', title: 'Angular cũ', version: 1 },
  ]);
  await fixture.whenStable();

  component.selectCourse('A');
  component.titleControl.setValue('Angular mới');
  component.saveTitle();

  const patch = httpMock.expectOne({
    method: 'PATCH',
    url: '/api/courses/A',
  });

  patch.flush(
    { message: 'Conflict' },
    { status: 409, statusText: 'Conflict' },
  );

  expect(component.saveState().status).toBe('error');
  expect(component.courses.value()[0].title).toBe('Angular cũ');

  TestBed.tick();
  httpMock.expectNone({
    method: 'GET',
    url: '/api/courses',
  });

  fixture.destroy();
  httpMock.verify();
});
```

Từ đó, nếu dùng `spyOn(component.courses, 'reload')`, cũng có thể assert **không được gọi** trong đường lỗi. Nhưng assertion không có GET mới phản ánh hành vi end-to-end qua `HttpClient` rõ hơn.

### 15.3. Test nhấn lưu hai lần khi còn request

```ts
it('không gửi hai PATCH cho một lần lưu đang pending', async () => {
  const fixture = TestBed.createComponent(CourseAdminComponent);
  const component = fixture.componentInstance;
  const httpMock = TestBed.inject(HttpTestingController);

  TestBed.tick();
  httpMock.expectOne({ method: 'GET', url: '/api/courses' }).flush([
    { id: 'A', title: 'Angular cũ', version: 1 },
  ]);
  await fixture.whenStable();

  component.selectCourse('A');
  component.titleControl.setValue('Tên mới');
  component.saveTitle();
  component.saveTitle();

  const patches = httpMock.match(req =>
    req.method === 'PATCH'
    && req.url === '/api/courses/A',
  );

  expect(patches.length).toBe(1);
  patches[0].flush({
    id: 'A',
    title: 'Tên mới',
    version: 2,
  });

  TestBed.tick();
  httpMock.expectOne({ method: 'GET', url: '/api/courses' }).flush([
    { id: 'A', title: 'Tên mới', version: 2 },
  ]);
  await fixture.whenStable();

  expect(component.courses.value()[0].title).toBe('Tên mới');
  fixture.destroy();
  httpMock.verify();
});
});
```

Ba ca `it(...)` ở các mục 15.1–15.3 nằm trong cùng một `describe` có `beforeEach` cấu hình HTTP testing. Chúng **khởi tạo fixture và request độc lập**; không dùng chung state của bài test trước. Nên kiểm thử thêm nút bị disabled khi đang lưu, vì chặn click trong template thôi chưa bảo vệ method bị gọi trực tiếp từ nơi khác.

## 16. Test reload lỗi, hủy component và resource có params

Những kiểm thử này bổ sung các đường dễ bị bỏ quên.

### 16.1. PATCH thành công, GET làm mới lỗi

Kịch bản:

1. `GET` lần đầu trả danh sách A; UI hiển thị.
2. `PATCH(A)` thành công, `saveState.status` trở thành `saved`.
3. `GET` do `reload()` khởi động bị trả `500`.
4. UI phải hiển thị **lỗi tải lại**, không được đổi `saveState` thành `error` của PATCH.
5. Nút “Thử tải lại” gọi `courses.reload()` và có thể khôi phục dữ liệu nếu lần GET tiếp theo thành công.

Nếu resource ở trạng thái `error`, **không đọc `courses.value()` mà chưa kiểm tra `courses.hasValue()`**; method đọc có thể ném lỗi. Test UI nên xác nhận nhánh lỗi xuất hiện, không chỉ assert `status()`.

### 16.2. Destroy component trước khi PATCH trả lời

```ts
// Trong test đã tạo component, nhận GET ban đầu và chọn A:
component.saveTitle();
const patch = httpMock.expectOne({
  method: 'PATCH',
  url: '/api/courses/A',
});

fixture.destroy();

expect(patch.cancelled).toBeTrue();
// Không có callback PATCH thành công để gọi resource.reload().
```

`TestRequest.cancelled` xác nhận subscription phía client bị hủy. Nó **không chứng minh server đã hoàn tác mutation**. Không gọi `flush()` cho request đã hủy để giả lập response đến component.

### 16.3. Resource với params thay đổi khi GET đang chạy

Với:

```ts
readonly filter = signal('all');
readonly courses = httpResource<readonly Course[]>(() => ({
  url: '/api/courses',
  params: { filter: this.filter() },
}));
```

Test nên:

1. Khởi tạo `filter='all'`, xác nhận GET `?filter=all`.
2. Trước khi trả response, đổi `filter='advanced'` rồi thực hiện bước ổn định Angular.
3. Assert request cũ bị cancel và có GET mới `?filter=advanced`.
4. `flush` GET mới và xác nhận `courses.value()` chỉ chứa danh sách tương ứng.
5. Nếu PATCH lưu thành công sau đó, `reload()` phải dùng **params đang hiện hành**, không mặc định bộ lọc tại thời điểm PATCH bắt đầu.

Bằng chứng vòng đời là `oldRequest.cancelled === true`, không chỉ là nội dung hiển thị sau cùng.

### 16.4. Nếu `reload()` trả `false`

Tạo một trường hợp resource đang tải hoặc params bị vô hiệu; gọi `reload()` và xác nhận kết quả `false`. Kiểm tra UI không hiển thị “đã làm mới thành công”, và nếu đã PATCH thành công thì trạng thái **cần đồng bộ** được giữ để người dùng biết.

Đừng viết test giả định mọi lời gọi `reload()` đều sinh GET ngay lập tức; Angular có quyền từ chối theo hợp đồng API.

## 17. Những lỗi thường gặp và checklist kiểm tra

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng `httpResource` để POST/PATCH | Reactive reload/params có thể gửi mutation ngoài ý định | `HttpClient` cho lệnh ghi |
| Tạo `HttpClient.patch(...)` nhưng không subscribe | Request không được gửi | Subscribe qua owner/Effect phù hợp |
| Gọi `reload()` trước khi PATCH thành công | GET có thể nhận dữ liệu cũ | Gọi trong nhánh success |
| Gọi `reload()` trong `finalize` | `finalize` chạy cả lỗi và unsubscribe | Phân biệt success/error; chỉ reload khi có xác nhận |
| Hiểu `reload() === true` là GET đã thành công | UI báo sai thời điểm và dữ liệu | Theo dõi `resource.status/error/hasValue` |
| Dùng một cờ `loading` cho cả save và reload | Khó phân biệt lỗi/lượt thao tác | Tách `saveState` và resource read state |
| `courses.value()` không guard khi lỗi | Có thể throw ở runtime | `hasValue()` hoặc nhánh lỗi trước |
| Dùng `switchMap` cho nhiều lệnh ghi quan trọng | Có thể hủy response của lệnh server vẫn thực hiện | `exhaustMap`/`concatMap` theo hợp đồng |
| Nhấn Lưu hai lần gửi hai PATCH | Dữ liệu/analytics có thể lặp | Guard saving và idempotency backend |
| Retry POST vô hạn | Tạo lệnh trùng khi response mất | Idempotency key, retry giới hạn và chính sách cụ thể |
| Coi unsubscribe là server rollback | Sai giả định về kết quả mutation | Backend version/idempotency/transaction |
| Cập nhật local resource trước PATCH rồi không rollback | UI hiển thị thay đổi chưa lưu | Snapshot/rollback và conflict handling |
| Lỗi reload làm mất trạng thái lưu thành công | Người dùng tưởng chưa lưu, bấm gửi lại | Tách trạng thái thành công của PATCH và lỗi GET |
| Resource có filter đổi, reload sai scope | Hiển thị bộ lọc không khớp kỳ vọng | Chọn đúng owner/cache key/invalidation |
| Đặt `takeUntilDestroyed` trước higher-order operator | Inner có thể còn chạy sau destroy | Đặt lifecycle operator cuối pipeline thích hợp |
| Gửi dữ liệu form qua comparator Signal thay vì action | Event ghi cùng payload có thể bị bỏ | Lệnh ghi là sự kiện/action, không chỉ snapshot |
| Chỉ kiểm tra UI có tiêu đề mới | Không biết GET đến trước/sau PATCH | HTTP testing assert thứ tự và teardown |

### Checklist review trước khi merge

- [ ] Resource chỉ làm **read**, mutation dùng `HttpClient`.
- [ ] Chỉ có **một owner** khởi động lệnh ghi cho mỗi thao tác.
- [ ] `POST/PATCH/PUT/DELETE` chỉ thực hiện sau hành động người dùng hoặc action nghiệp vụ rõ ràng.
- [ ] Trạng thái **saving** tách khỏi trạng thái **loading/reloading** của resource.
- [ ] Chỉ gọi `reload()` khi có **xác nhận thành công** từ mutation.
- [ ] Kiểm tra `reload()` trả `false` và thiết kế trạng thái cần đồng bộ khi cần.
- [ ] Template đọc `value()` an toàn với `hasValue()` và `error()`.
- [ ] Có chính sách chống submit lặp, retry và conflict.
- [ ] Các request có scope/vòng đời chính xác, không rò rỉ subscription.
- [ ] Có kiểm thử **thành công, lỗi ghi, lỗi đọc lại và cancellation**.
- [ ] Nếu có NgRx/Store/cache, không giữ hai nguồn chân lý không kiểm soát.
- [ ] Nếu dùng optimistic update, có chiến lược rollback/version rõ ràng.

## 18. Bài tập thực hành: lưu rồi đọc lại khóa học

Một màn hình danh sách khóa học có:

```ts
const courses = [
  { id: 'A', title: 'Angular cơ bản', version: 1 },
  { id: 'B', title: 'RxJS', version: 3 },
];
```

Người dùng chọn A, nhập **“Angular nâng cao”** rồi bấm Lưu. Backend có hai endpoint:

- `GET /api/courses` trả danh sách hiện tại.
- `PATCH /api/courses/A` nhận `{ title: 'Angular nâng cao' }`, thành công trả `{ id:'A', title:'Angular nâng cao', version:2 }`.

Có bốn kịch bản **độc lập** (mỗi kịch bản bắt đầu từ dữ liệu ban đầu):

| Kịch bản | PATCH | GET được gọi sau đó | Kết quả UI mong muốn |
| --- | --- | --- | --- |
| 1 | Thành công 200 | Thành công | Thấy tiêu đề mới theo dữ liệu server |
| 2 | Lỗi 409 | Không tự reload theo nhánh success | Thấy thông báo conflict, giữ input người dùng |
| 3 | Thành công 200 | GET lỗi 500 | Thông báo đã lưu nhưng chưa đồng bộ được danh sách |
| 4 | Đang chờ, component bị destroy | Không có callback thành công đến component | Subscription PATCH bị hủy phía client |

### Yêu cầu

1. Viết `CourseApi.updateTitle(...)` trả `Observable<Course>` bằng `HttpClient.patch`.
2. Viết resource đọc bằng `httpResource<readonly Course[]>(() => '/api/courses')`.
3. Viết `saveTitle()` dùng `takeUntilDestroyed`, chuyển trạng thái `idle → saving → saved/error`.
4. Chỉ gọi `courses.reload()` khi PATCH trả response thành công. Vì sao **không** đặt `reload` trong `finalize`?
5. Cho biết `reload()` trả `true` có chứng minh danh sách đã chứa tiêu đề mới không.
6. Nêu đường UI xử lý khi PATCH thành công nhưng GET reload lỗi.
7. Viết test dùng `HttpTestingController` kiểm tra **không có GET thứ hai khi PATCH đang pending**, và **có GET thứ hai sau PATCH thành công**.
8. Viết test PATCH 409 và xác nhận **không gọi GET mới**, không có trạng thái saved giả.
9. Viết test `fixture.destroy()` khi PATCH còn pending, kiểm tra `TestRequest.cancelled`.
10. Khi user nhấn Lưu hai lần, dùng cơ chế nào để tránh hai PATCH? Nếu cần ghi lần lượt nhiều thay đổi, chọn `exhaustMap`, `concatMap` hay `switchMap` và vì sao?
11. Nếu filter đang `beginner` nhưng user chuyển sang `advanced` trước khi PATCH thành công, `resource.reload()` cập nhật tập dữ liệu nào?
12. Nếu sau này dùng NgRx, action `saveSucceeded` và việc reload read model nên được sở hữu ở tầng nào?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. `updateTitle(id,title) { return http.patch<Course>(url,{title}); }`; Observable lạnh chỉ chạy khi subscribe.
2. `readonly courses = httpResource<readonly Course[]>(() => '/api/courses');`.
3. Snapshot ID/title tại lần bấm; trước HTTP đặt `saving`, success thành `saved`, error thành `error`.
4. `finalize` chạy khi complete, error **và unsubscribe** nên không thể dùng để suy ra save thành công.
5. Không. Giá trị boolean chỉ cho biết reload được khởi động; chờ `status`/`hasValue` và kết quả GET.
6. Vẫn ghi nhận thao tác lưu đã thành công; hiển thị lỗi tải lại và cung cấp khả năng thử GET lại.
7. `expectNone(GET)` khi PATCH pending; `patch.flush(...)`; sau khi Angular tick, `expectOne(GET)`; `flush` rồi kiểm tra Signal.
8. `patch.flush({},{status:409,statusText:'Conflict'})`; `saveState='error'`; không có GET mới.
9. `fixture.destroy(); expect(patch.cancelled).toBeTrue()`; không gọi `flush` cho request đã hủy.
10. Guard saving/`exhaustMap` để bỏ submit lặp; `concatMap` nếu cần giữ thứ tự lệnh. Tránh `switchMap` cho mutation quan trọng.
11. `reload()` dùng **params của resource tại thời điểm gọi**: nếu resource đang hiển thị `advanced`, nó hướng tới bộ lọc mới; tùy trạng thái request có thể từ chối reload.
12. Effect/service/facade chịu trách nhiệm mutation và invalidation; reducer thuần cập nhật state theo action. Tránh hai nguồn chân lý giữa Store và resource.

</details>

## Ghi nhớ

**Thao tác ghi và tải dữ liệu đọc có hai vòng đời khác nhau.** Dùng `HttpClient` cho lệnh `POST/PUT/PATCH/DELETE` có chủ đích; sau khi backend **xác nhận thành công**, gọi `resource.reload()` hoặc `httpResource.reload()` để làm mới dữ liệu đang được đọc. Không đưa mutation vào loader phản ứng; không gọi reload trong `finalize`; không hiểu `reload() === true` là đã tải xong. Tách **saving/saved/error của lệnh ghi** khỏi **loading/reloading/resolved/error của nguồn đọc**, bảo vệ lỗi/conflict và double-submit, giữ cleanup theo owner và kiểm thử **thứ tự PATCH → GET**, lỗi và cancellation. Trong ứng dụng phối hợp Signals, RxJS và NgRx, ranh giới rõ ràng giữa **command** và **query** giúp UI nhất quán mà không tạo side effect ngoài ý muốn.

## Tham khảo chính thức

- [Angular: Reactive data fetching with httpResource](https://angular.dev/guide/http/http-resource) — API đọc phản ứng, `value`, `hasValue`, `error` và cảnh báo tránh mutation bằng `httpResource`.
- [Angular: Async reactivity with resources](https://angular.dev/guide/signals/resource) — `resource`, `params`, `loader`, `abortSignal`, `reload` và các trạng thái.
- [Angular: HttpResourceRef API](https://angular.dev/api/common/http/HttpResourceRef) — kiểu trả về `reload(): boolean`, `status`, `error`, `isLoading`.
- [Angular: Making HTTP requests](https://angular.dev/guide/http/making-requests) — `HttpClient` cold Observable, POST/PATCH, cancellation và lỗi HTTP.
