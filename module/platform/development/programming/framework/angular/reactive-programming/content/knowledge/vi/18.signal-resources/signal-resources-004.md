# Đọc status, isLoading và error trước khi hiển thị dữ liệu với hasValue

Một trang Angular mở chi tiết khóa học từ API. Người dùng nhấn vào khóa học A, chuyển sang B trong lúc request A đang chạy, rồi bấm **Tải lại**. Nếu template luôn truy cập `courseResource.value().title` mà không xét trạng thái, giao diện có thể hiển thị dữ liệu không tồn tại, nhận lỗi trong lúc render hoặc coi bản dữ liệu cũ đang được làm mới là một phản hồi hoàn toàn mới.

Bài này thuộc chương **Tải dữ liệu với Signals** của module **ANGULAR_REACTIVE_PROGRAMMING**. Mục tiêu của module là tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ và bất đồng bộ, quản lý đăng ký, hủy request cũ và kiểm thử những lần chuyển trạng thái. Ta tập trung vào hợp đồng đọc một Angular **Resource**: kiểm tra `status()`, `isLoading()`, `error()` và đặc biệt **`hasValue()` trước khi đọc `value()`**.

Ví dụ dùng cú pháp `resource({ params, loader })` và các trạng thái dạng chuỗi trong tài liệu Resource của Angular hiện hành. API Resource đã thay đổi giữa một số phiên bản Angular; dự án dùng bản cũ cần đối chiếu tài liệu tương ứng trước khi chép code. Bài phân tích hành vi của API, không mặc định một trạng thái mạng luôn có thể suy ra từ một boolean.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích `resource` kết nối một tác vụ bất đồng bộ với trạng thái đọc đồng bộ bằng Signals như thế nào.
2. Phân biệt các trạng thái `'idle'`, `'loading'`, `'reloading'`, `'resolved'`, `'error'` và `'local'`.
3. Hiểu chính xác `isLoading()`, `error()` và `hasValue()` trả lời những câu hỏi khác nhau.
4. Dùng `hasValue()` để bảo vệ `value()` khi chưa có dữ liệu và khi loader lỗi.
5. Thiết kế template `OnPush` an toàn, có nhánh loading, reload với dữ liệu cũ, lỗi và kết quả trống.
6. Xây Resource có `params` và `abortSignal`; phân biệt việc đổi tham số, `reload()` và ghi giá trị cục bộ.
7. Kết nối `resource`, `httpResource`, `rxResource` với cách tổ chức RxJS/NgRx; viết kiểm thử chuyển trạng thái và hủy công việc cũ.

## 1. Resource giải quyết vấn đề gì?

`signal` và `computed` là API đồng bộ: gọi `mySignal()` là đọc giá trị hiện tại. Nhưng dữ liệu từ HTTP, Promise hoặc một dịch vụ bên ngoài phải chờ. Một Resource đóng gói **mối quan hệ giữa tham số phản ứng, tác vụ tải và trạng thái kết quả**:

~~~mermaid
flowchart LR
    INPUT[("courseId Signal")]
    PARAMS["params()"]
    LOADER["loader(params, abortSignal)"]
    STATUS["status / isLoading / error"]
    VALUE["hasValue → value"]
    UI["Angular template OnPush"]
    INPUT --> PARAMS
    PARAMS --> LOADER
    LOADER --> STATUS
    LOADER --> VALUE
    STATUS --> UI
    VALUE --> UI
~~~

Resource **không biến HTTP thành đồng bộ**. Nó cung cấp các Signal mô tả công việc bất đồng bộ để template có thể đọc trạng thái và giá trị hiện có theo một hợp đồng nhất quán.

~~~typescript
import { resource, signal } from '@angular/core';

interface Course {
  readonly id: number;
  readonly title: string;
}

const selectedId = signal<number | undefined>(undefined);

// Đặt ở injection context hợp lệ, ví dụ field initializer
// của component hoặc service Angular.
const courseResource = resource({
  params: () => {
    const id = selectedId();
    return id === undefined ? undefined : { id };
  },
  loader: async ({ params, abortSignal }): Promise<Course> => {
    const response = await fetch(
      '/api/courses/' + encodeURIComponent(String(params.id)),
      { signal: abortSignal }
    );
    if (!response.ok) {
      throw new Error('HTTP ' + response.status);
    }
    return (await response.json()) as Course;
  }
});
~~~

`params` là một phép tính phản ứng: Angular theo dõi `selectedId()` được đọc trong đó. Khi ID thay đổi, Resource có thể bắt đầu lượt tải cho ID mới; `abortSignal` cho phép loader thông báo việc hủy tới `fetch`. Khi `selectedId()` là `undefined`, `params` trả `undefined` và Resource đi vào trạng thái `idle` mà **không** gọi loader.

**Lưu ý về API:** `Resource` dùng `loader` nhận Promise; `rxResource` dùng `stream` nhận Observable; `httpResource` dùng HTTP stack của Angular. Cả ba có giao diện đọc trạng thái tương tự, nhưng cách tạo và dọn công việc bên dưới khác nhau.

## 2. Sáu trạng thái cần phân biệt

Đọc `courseResource.status()` để biết chính xác Resource đang ở giai đoạn nào. Đây là **Signal chứa trạng thái**, không phải hàm HTTP đồng bộ.

| `status()` | Tình huống điển hình | Đọc `value()` | Ý nghĩa khi render |
| --- | --- | --- | --- |
| `'idle'` | Không có tham số hợp lệ; loader chưa chạy | Thường `undefined` | Gợi ý chọn khóa học; không kết luận có lỗi |
| `'loading'` | Tải do `params` đổi | Chưa có giá trị của yêu cầu mới; thường `undefined` | Hiển thị lần tải theo tham số mới |
| `'reloading'` | Tải lại bằng `reload()` | Có thể đọc giá trị trước đó nếu còn | Có thể tiếp tục hiển thị dữ liệu cũ với nhãn cập nhật |
| `'resolved'` | Loader hoàn tất thành công | Giá trị kết quả loader | Render nếu `hasValue()` xác nhận có giá trị |
| `'error'` | Loader kết thúc bằng lỗi | **Có thể ném lỗi khi đọc** | Đọc `error()`, không truy cập bừa `value()` |
| `'local'` | Giá trị Resource bị thay bằng `set/update` tại client | Giá trị vừa đặt tại client | Cho biết giá trị đã được sửa cục bộ, không chứng minh server đã lưu |

**Thứ tự chuyển trạng thái không nhất thiết là một chuỗi tuyến tính cố định.** Ví dụ Resource có thể từ `resolved` sang `reloading` rồi lại `resolved`; hoặc từ `resolved` sang `loading` khi chọn ID khác; hoặc từ `resolved` sang `local` khi code gọi `set`.

### Sơ đồ trạng thái

~~~mermaid
stateDiagram-v2
    [*] --> idle
    idle --> loading: params hợp lệ
    loading --> resolved: loader thành công
    loading --> error: loader lỗi
    resolved --> reloading: reload()
    reloading --> resolved: tải lại thành công
    reloading --> error: tải lại lỗi
    resolved --> loading: params đổi
    error --> reloading: reload() khi được chấp nhận
    error --> loading: params đổi
    resolved --> local: set/update
    local --> reloading: reload()
    loading --> idle: params thành undefined
~~~

Sơ đồ là mô hình **những chuyển đổi có thể xảy ra**, không phải cam kết rằng mọi lời gọi `reload()` đều khởi động một request: phương thức này trả boolean cho biết có bắt đầu lượt reload hay không. Thời điểm chính xác Resource bắt đầu loader và đổi trạng thái phụ thuộc lịch phản ứng của Angular.

## 3. Ba câu hỏi, ba API: isLoading, error và hasValue

Đừng xem chúng là ba tên gọi khác nhau của một điều kiện.

| API | Câu hỏi nó trả lời | Điều nó **không** bảo đảm |
| --- | --- | --- |
| `isLoading()` | Có đang tải hoặc tải lại không? | Không nói đã có dữ liệu an toàn để render hay chưa |
| `error()` | Lần tải có tạo lỗi được lưu ở Resource không? | Không tự phân biệt lần nào cần retry hoặc có thể dùng snapshot cũ |
| `hasValue()` | Có **giá trị Resource hợp lệ hiện có** không? | Không bảo đảm mảng khác rỗng, bản ghi đúng nghiệp vụ hoặc cache còn fresh |
| `status()` | Resource ở trạng thái chi tiết nào? | Không thay thế kiểm tra `hasValue()` trước `value()` |

Một Resource đang `reloading` có thể đồng thời:

- `isLoading() === true`;
- `hasValue() === true` vì vẫn giữ phản hồi đã hoàn tất trước đó;
- `status() === 'reloading'`.

Vì vậy, điều kiện `@if (resource.isLoading()) { spinner } @else { resource.value() }` có thể **ẩn dữ liệu cũ không cần thiết** trong lúc reload, hoặc nguy hiểm hơn là đọc `value()` ở trạng thái `error` khi `isLoading()` đã trở về `false`.

### Chỉ một phép kiểm tra boolean không đủ

~~~typescript
// SAI về mặt an toàn:
const title = courseResource.isLoading()
  ? 'Đang tải'
  : courseResource.value()?.title;

// Ở status='error', isLoading() có thể false
// nhưng value() lại ném lỗi.
~~~

Phiên bản an toàn:

~~~typescript
import { computed } from '@angular/core';

const title = computed(() => {
  if (courseResource.status() === 'error') {
    return 'Không tải được khóa học';
  }
  if (courseResource.hasValue()) {
    return courseResource.value().title;
  }
  return courseResource.isLoading()
    ? 'Đang tải'
    : 'Chưa chọn khóa học';
});
~~~

`hasValue()` là **type guard** trong TypeScript khi dùng với Resource phù hợp: trong nhánh true, kiểu giá trị được thu hẹp để không còn `undefined`. Nó cũng bảo vệ khỏi việc đọc `value()` khi Resource đang `error`. Đừng thay bằng `if (resource.value())` vì phép đó phải **đọc value trước khi kiểm tra**.

## 4. hasValue không có nghĩa dữ liệu khác rỗng

Một response thành công nhưng không có khóa học:

~~~typescript
const emptyCourses: readonly Course[] = [];

// Nếu loader resolve([]), kết quả đó là một mảng hợp lệ.
// Resource có thể có:
// status()   === 'resolved'
// hasValue() === true
// value()    === []
~~~

UI cần tách **không có dữ liệu do chưa tải** với **đã tải thành công, danh sách trống**:

~~~html
@if (coursesResource.hasValue()) {
  @if (coursesResource.value().length === 0) {
    <p>Không có khóa học nào phù hợp.</p>
  } @else {
    <ul>
      @for (course of coursesResource.value(); track course.id) {
        <li>{{ course.title }}</li>
      }
    </ul>
  }
}
~~~

Ở đây `coursesResource` là một Resource có kiểu `readonly Course[]` đã được khai báo trên component. Mảng `[]` là một **kết quả dữ liệu hợp lệ**; nó không đồng nghĩa `error` và không làm `hasValue()` trở về false.

**Trường hợp `null`:** nếu domain dùng `null` để biểu diễn “không tìm thấy”, hãy tự kiểm tra `value() !== null` sau `hasValue()`. `hasValue()` bảo đảm giá trị Resource có mặt theo hợp đồng của Angular, không tự hiểu `null` hoặc object không hợp lệ theo domain.

**Trường hợp `defaultValue`:** nếu chọn default như `[]`, Resource có thể có một giá trị mặc định trước khi HTTP hoàn tất. Khi đó `hasValue()` cho biết **có giá trị hiện có**, không chứng minh HTTP đã thành công. Muốn thể hiện “đã nhận server response”, kết hợp `status()` và chính sách domain thay vì dùng `hasValue()` như cờ “API đã trả về”.

## 5. Ví dụ Angular thực tế: xem chi tiết khóa học

Ta xây một component **standalone, OnPush** với các yêu cầu:

- Ban đầu chưa chọn ID: UI hiển thị lời nhắc, không gọi API.
- Chọn ID 1: request bắt đầu; UI báo đang tải.
- Chọn ID 2 trước khi 1 hoàn tất: hủy/cắt quyền giao kết quả request 1.
- Loader thành công: chỉ hiển thị dữ liệu khi `hasValue()` true.
- Loader lỗi: hiển thị `error()`, không đọc `value()`.
- Bấm Tải lại với cùng ID: cho phép hiển thị bản trước khi Resource ở trạng thái `reloading`.

### Kiểu dữ liệu và loader

~~~typescript
// course-details.component.ts
import {
  ChangeDetectionStrategy, Component, computed, resource, signal
} from '@angular/core';

export interface Course {
  readonly id: number;
  readonly title: string;
  readonly description: string;
  readonly lessonCount: number;
}

@Component({
  selector: 'app-course-details',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h2>Chi tiết khóa học</h2>
    <div class="toolbar">
      <button type="button" (click)="selectCourse(1)">Khóa số 1</button>
      <button type="button" (click)="selectCourse(2)">Khóa số 2</button>
      <button type="button" (click)="clearSelection()">Bỏ chọn</button>
      <button type="button"
              [disabled]="course.status() === 'idle' || course.isLoading()"
              (click)="reload()">
        Tải lại
      </button>
    </div>

    @if (course.status() === 'idle') {
      <p>Chọn khóa học để xem chi tiết.</p>
    } @else if (course.status() === 'error') {
      <p role="alert">
        Không tải được khóa học:
        {{ course.error()?.message ?? 'Lỗi chưa xác định' }}
      </p>
      <button type="button" (click)="reload()">Thử lại</button>
    } @else {
      @if (course.isLoading()) {
        <p role="status">
          {{ course.status() === 'reloading'
            ? 'Đang làm mới dữ liệu...'
            : 'Đang tải khóa học...' }}
        </p>
      }

      @if (course.hasValue()) {
        <article>
          <h3>{{ course.value().title }}</h3>
          <p>{{ course.value().description }}</p>
          <p>Số bài học: {{ course.value().lessonCount }}</p>
        </article>
      } @else if (course.isLoading()) {
        <p>Chưa có dữ liệu để hiển thị.</p>
      }
    }
  `
})
export class CourseDetailsComponent {
  readonly selectedId = signal<number | undefined>(undefined);

  readonly course = resource({
    params: () => {
      const id = this.selectedId();
      return id === undefined ? undefined : { id };
    },
    loader: async ({ params, abortSignal }): Promise<Course> => {
      const response = await fetch(
        '/api/courses/' + encodeURIComponent(String(params.id)),
        { signal: abortSignal }
      );

      if (!response.ok) {
        throw new Error('Không lấy được khóa học, HTTP ' + response.status);
      }
      return (await response.json()) as Course;
    }
  });

  readonly pageTitle = computed(() =>
    this.course.hasValue()
      ? this.course.value().title
      : 'Chi tiết khóa học'
  );

  selectCourse(id: number): void {
    this.selectedId.set(id);
  }

  clearSelection(): void {
    this.selectedId.set(undefined);
  }

  reload(): void {
    this.course.reload();
  }
}
~~~

**Tính đúng đắn của ví dụ:**

1. `selectedId` là writable Signal của **ý định lựa chọn**, không phải bản sao của kết quả HTTP.
2. `params` phụ thuộc `selectedId`. Khi giá trị là `undefined`, loader không chạy và status về `idle`.
3. `fetch` nhận `abortSignal`. Resource có thể yêu cầu hủy tác vụ đang chờ khi tham số đổi.
4. `response.ok` được kiểm tra trước `json()`. Một HTTP 404/500 qua `fetch` thông thường **không tự reject Promise** chỉ vì status lỗi; phải chủ động chuyển thành lỗi loader.
5. Nhánh `error` đứng trước mọi lần đọc giá trị; trong nhánh dữ liệu, `hasValue()` bảo vệ `value()`.
6. `isLoading()` hiển thị tiến trình cho cả `loading` lẫn `reloading`; dữ liệu cũ vẫn có thể render khi `hasValue()` true.
7. `pageTitle` là computed đọc an toàn. Khi status là `error`, nó không gọi `value()`.

Đây là **GET minh họa**, không phải nơi ghi/sửa dữ liệu. Nếu cần tạo hoặc cập nhật khóa học bằng POST/PUT, nên dùng lệnh ghi qua HttpClient/Effect với chính sách riêng, thay vì gán `course.set(...)` rồi mặc định server đã cập nhật.

### Điều gì xảy ra khi bấm Tải lại?

`course.reload()` yêu cầu chạy loader lại cho cùng tham số hiện hành và trả `boolean` cho biết lượt reload có được khởi tạo hay không. Khi đang `reloading`, Resource có thể **giữ dữ liệu đã nhận trước đó** để giao diện vừa hiển thị chi tiết cũ vừa hiển thị thông báo đang cập nhật.

Nếu không có tham số hợp lệ hoặc đang có tác vụ mà Resource không cho phép reload thêm, `reload()` có thể trả `false`. Không coi việc người dùng bấm nút là bằng chứng chắc chắn HTTP mới đã bắt đầu.

## 6. So sánh loading và reloading bằng timeline

~~~text
t0: selectedId = undefined
    status = idle, không gọi loader.

t1: selectedId = 1
    status = loading; chưa có dữ liệu cho ID mới.

t2: GET /api/courses/1 hoàn tất
    status = resolved; value() chứa khóa 1; hasValue() = true.

t3: gọi course.reload()
    status chuyển sang reloading khi lượt tải được khởi động.
    Có thể tiếp tục đọc giá trị trước đó trong lúc chờ.

t4: GET /api/courses/1 mới hoàn tất
    status = resolved; value() được cập nhật.

t5: selectedId = 2
    status = loading cho tham số mới.
    Không được trình bày khóa 1 như thể là dữ liệu của ID 2.

t6: GET /api/courses/2 lỗi
    status = error; error() chứa lỗi.
    Đọc value() mà không guard có thể ném lỗi.
~~~

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant P as selectedId Signal
    participant R as Course Resource
    participant API as fetch API
    participant UI as Template
    U->>P: Chọn ID 1
    P->>R: params={id:1}
    R->>UI: loading, chưa có value
    R->>API: GET 1
    API-->>R: Course 1
    R->>UI: resolved + hasValue
    U->>R: reload()
    R->>UI: reloading + dữ liệu trước nếu có
    R->>API: GET 1 lần nữa
    API-->>R: Course 1 mới
    R->>UI: resolved
    U->>P: Chọn ID 2
    P->>R: params={id:2}
    R->>UI: loading cho ID 2
    R->>API: GET 2
    API-->>R: lỗi HTTP
    R->>UI: error, không đọc value
~~~

**Lưu ý:** lịch chính xác để status chuyển sang `loading/reloading` có thể chịu tác động của scheduler của Angular. Timeline là thứ tự logic của những trạng thái quan sát được, không phải khẳng định trạng thái đổi **đồng bộ ngay trong cùng dòng `set` hay `reload`**.

## 7. Vì sao không dùng isLoading thay cho hasValue?

Một template dễ mắc lỗi:

~~~html
<!-- KHÔNG AN TOÀN -->
@if (course.isLoading()) {
  <p>Đang tải...</p>
} @else {
  <h3>{{ course.value().title }}</h3>
}
~~~

Khi loader lỗi, `isLoading()` về false, nên nhánh else được render và `value()` có thể ném lỗi trong quá trình change detection. Khi Resource `idle`, nhánh else cũng có thể đọc `undefined`.

**Mẫu guard an toàn:**

~~~html
@if (course.status() === 'error') {
  <p role="alert">{{ course.error()?.message ?? 'Tải dữ liệu thất bại' }}</p>
} @else {
  @if (course.isLoading()) {
    <p role="status">Đang tải hoặc tải lại...</p>
  }
  @if (course.hasValue()) {
    <h3>{{ course.value().title }}</h3>
  } @else if (course.status() === 'idle') {
    <p>Chưa có yêu cầu tải.</p>
  }
}
~~~

`hasValue()` không chỉ là kiểm tra nullish thông thường. Trong API Resource hiện hành, nó là phép kiểm tra có hỗ trợ thu hẹp kiểu cho `value()` và tránh đọc `value()` khi Resource ở trạng thái lỗi. Dùng `resource.value()?.title` không thay thế được: **toán tử `?.` chỉ chạy sau khi `value()` được gọi**, nên nó không ngăn `value()` tự ném lỗi.

### Khi nào kiểm tra isLoading trước?

Nếu giao diện muốn **chỉ** hiện skeleton khi tải mới, nhưng giữ bản cũ khi làm mới:

~~~html
@if (course.status() === 'loading') {
  <p>Đang tải khóa học vừa chọn...</p>
} @else if (course.status() === 'error') {
  <p role="alert">Không thể tải dữ liệu.</p>
} @else {
  @if (course.isLoading()) {
    <p>Đang làm mới bản hiện có...</p>
  }
  @if (course.hasValue()) {
    <p>{{ course.value().title }}</p>
  }
}
~~~

Với mẫu này, `status()` quyết định **loại tiến trình**, còn `hasValue()` quyết định **khả năng đọc dữ liệu**. Đừng bắt buộc một thứ tự nhánh duy nhất cho mọi thiết kế UI: tùy sản phẩm, lỗi có thể được trình bày riêng hoặc gộp vào một thành phần cảnh báo chung.

## 8. Kết quả rỗng, thiếu giá trị và lỗi là ba trường hợp khác nhau

Giả sử API trả danh sách khóa học:

~~~typescript
interface CourseSummary {
  readonly id: number;
  readonly title: string;
}

// GET /api/courses?category=reactive
// Response thành công: []
~~~

Các trường hợp:

| Trường hợp | Dữ liệu / status | Hành vi nên hiển thị |
| --- | --- | --- |
| Chưa chọn category | `idle` | “Chọn danh mục để bắt đầu” |
| Đã chọn nhưng chưa có response | `loading` | Loading hoặc skeleton |
| HTTP 200, mảng `[]` | `resolved`, `hasValue() = true` | “Danh sách hiện trống” |
| HTTP 200, mảng có phần tử | `resolved`, `hasValue() = true` | Danh sách |
| HTTP 404/500 được loader chuyển thành lỗi | `error`, `error()` chứa thông tin | Cảnh báo + nút thử lại |
| Reload cùng category | `reloading`, có thể giữ value trước | Dữ liệu trước + “Đang cập nhật” |

**Không bắt lỗi rồi biến lỗi mạng thành mảng rỗng mà không ghi nhận nguyên nhân.** Mảng `[]` có nghĩa “API đã thành công và không có phần tử”, không phải “API đang hỏng”. Khi muốn có fallback stale trên lỗi, hãy biểu diễn trạng thái data và request riêng trong facade thay vì làm sai nội dung kết quả.

~~~typescript
// Ví dụ lỗi thiết kế (trong luồng RxJS):
// catchError(() => of([]))
// Nếu UI chỉ đọc mảng, không phân biệt được lỗi và rỗng hợp lệ.
~~~

## 9. Resource có khả năng hủy, nhưng giới hạn ở phía client

Khi `params` thay đổi trong lúc loader còn chạy, Resource có thể **abort thao tác cũ** qua `abortSignal`. Với `fetch`, truyền thẳng signal là cách thông dụng để hủy request ở client:

~~~typescript
const course = resource({
  params: () => ({ id: selectedId() }),
  loader: async ({ params, abortSignal }): Promise<Course> => {
    const response = await fetch(
      '/api/courses/' + String(params.id),
      { signal: abortSignal }
    );
    if (!response.ok) throw new Error('HTTP ' + response.status);
    return (await response.json()) as Course;
  }
});
~~~

Ví dụ giả định `selectedId()` luôn là một ID hợp lệ. Nếu ID có thể rỗng, hãy trả `undefined` từ `params` như mẫu mục 5.

**Hai cấp độ cần phân biệt:**

1. **Cấp Resource/consumer:** request A bị thay thế, kết quả A không được phép hiện như dữ liệu của B.
2. **Cấp công việc bên ngoài:** fetch có thể abort phía client, nhưng server **không chắc dừng mọi tính toán hay transaction** đã bắt đầu.

Nếu loader dùng SDK Promise **không hỗ trợ abort** và còn tự ghi vào Signal/Store bên ngoài Resource, một lần `abortSignal` không đủ bảo vệ side effect. Đừng mutate state ngoài trong loader; nếu bắt buộc, cần thêm `requestId`/generation gate tại **điểm ghi**, không chỉ kiểm tra UI.

### Đừng swallow lỗi abort thành lỗi người dùng

Khi một request bị abort vì chọn ID mới, trình duyệt thường tạo một rejection dạng `AbortError`. Nếu tự viết cơ chế bắt lỗi, phải phân biệt **hủy do thay thế hợp lệ** với **lỗi mạng thật**; không phát thông báo “Mạng hỏng” cho một request mà người dùng đã bỏ. Resource quản lý hủy theo lifecycle; logic bao ngoài không nên vô tình biến abort thành một kết quả thành công giả.

## 10. Ghi cục bộ khiến status thành local

Resource có thể cho phép gọi `set` hoặc `update` để sửa **giá trị tại client**:

~~~typescript
// Giả định course.hasValue() đã true và dữ liệu được phép sửa local.
if (course.hasValue()) {
  course.update(current => ({
    ...current,
    title: current.title + ' (bản xem trước)'
  }));
}

console.log(course.status()); // 'local' sau thao tác sửa cục bộ.
~~~

`'local'` không có nghĩa POST/PUT đã thành công. Nó chỉ nói giá trị Resource được thay tại client. Nếu đây là dữ liệu hiển thị nháp hoặc optimistic UI, phải có chính sách:

- Ai gửi mutation tới server?
- Nếu server từ chối, rollback về đâu?
- Khi reload, có được phép ghi đè bản đang sửa dở không?
- Có cần so khớp version hoặc ETag trước khi commit?

**Không dùng `set/update` của Resource như giải pháp thay thế cho toàn bộ NgRx reducer, HTTP mutation hoặc quản lý xung đột**. Nó có vai trò hữu ích với local value, nhưng không tự thực hiện persistence.

## 11. Chọn resource, httpResource hay rxResource

| API | Đầu vào bất đồng bộ | Thế mạnh | Cần lưu ý |
| --- | --- | --- | --- |
| `resource` từ `@angular/core` | `loader` trả Promise | Tải dữ liệu bằng `fetch` hoặc SDK Promise, nhận `abortSignal` | Không tự dùng HttpClient interceptors |
| `httpResource` từ `@angular/common/http` | HTTP qua Angular HttpClient | Hỗ trợ interceptor, XSRF và HTTP testing, đọc status/value bằng Signal | Eager reactive request, không dùng như lệnh mutation mặc định |
| `rxResource` từ `@angular/core/rxjs-interop` | `stream` trả Observable | Dùng nguồn RxJS/HttpClient hiện có và Resource state | Observable cần phát giá trị hoặc lỗi; complete rỗng là vấn đề |

### httpResource: giữ cùng cách đọc trạng thái

~~~typescript
import { Component, signal } from '@angular/core';
import { httpResource } from '@angular/common/http';

interface Course {
  readonly id: number;
  readonly title: string;
}

@Component({
  selector: 'app-http-course',
  standalone: true,
  template: `
    @if (course.status() === 'idle') {
      <p>Chọn một khóa học.</p>
    } @else if (course.status() === 'error') {
      <p role="alert">{{ course.error()?.message ?? 'HTTP lỗi' }}</p>
    } @else {
      @if (course.isLoading()) {
        <p role="status">Đang tải...</p>
      }
      @if (course.hasValue()) {
        <h3>{{ course.value().title }}</h3>
      }
    }
  `
})
export class HttpCourseComponent {
  readonly courseId = signal<number | undefined>(undefined);

  readonly course = httpResource<Course>(() => {
    const id = this.courseId();
    return id === undefined
      ? undefined
      : '/api/courses/' + encodeURIComponent(String(id));
  });
}
~~~

`httpResource` xây trên HTTP stack của Angular, nên phù hợp khi ứng dụng đã có interceptor xác thực/quan sát request. Khác với `HttpClient.get(...).subscribe(...)`, request Resource được điều phối **theo dependency**, không chờ một subscription thủ công ở template để khởi chạy.

### rxResource: loader là Observable

~~~typescript
import { Component, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { rxResource } from '@angular/core/rxjs-interop';

interface Course {
  readonly id: number;
  readonly title: string;
}

@Component({
  selector: 'app-rx-course',
  standalone: true,
  template: `
    @if (course.hasValue()) {
      <p>{{ course.value().title }}</p>
    } @else if (course.status() === 'error') {
      <p>Đã có lỗi tải dữ liệu.</p>
    }
  `
})
export class RxCourseComponent {
  private readonly http = inject(HttpClient);
  readonly courseId = signal<number | undefined>(undefined);

  readonly course = rxResource({
    params: () => {
      const id = this.courseId();
      return id === undefined ? undefined : { id };
    },
    stream: ({ params }) =>
      this.http.get<Course>('/api/courses/' + String(params.id))
  });
}
~~~

`rxResource` vẫn cung cấp `status/isLoading/error/hasValue/value`, nhưng dùng Observable thay vì Promise để cấp dữ liệu. Nếu stream **complete mà chưa từng phát giá trị** (chẳng hạn `EMPTY` do `catchError(() => EMPTY)`), Resource không có giá trị để hiển thị và Angular có thể ném lỗi `NG0991: RESOURCE_COMPLETED_BEFORE_PRODUCING_VALUE`. Hãy phát một giá trị nghiệp vụ hợp lệ hoặc để error được xử lý qua kênh lỗi; không âm thầm nuốt mọi lỗi thành stream rỗng.

~~~typescript
import { EMPTY, of } from 'rxjs';

// Tránh trong rxResource.stream nếu chưa phát dữ liệu:
// catchError(() => EMPTY)

// Nếu nghiệp vụ thật sự coi "không có khóa học" là kết quả hợp lệ:
const validEmptyList$ = of([] as readonly Course[]);
// Mảng rỗng được phát là một VALUE, không phải complete rỗng.
~~~

## 12. Resource và RxJS/NgRx không thay thế nhau hoàn toàn

Trong module này:

- **Signal:** state đồng bộ, chẳng hạn selected ID, query, lọc, lựa chọn.
- **Resource:** một phép tải bất đồng bộ gắn với dependency và trạng thái có thể đọc bằng Signal.
- **RxJS:** notification theo thời gian, debounce, retry, timeout, ghép nhiều luồng, `switchMap` và kiểm soát subscription.
- **NgRx:** quản lý state chung của nhiều feature, actions, reducers và Effects để kiểm soát những chuyển đổi trạng thái lớn hơn.

Một Resource đơn giản phù hợp khi **view hoặc facade có đúng một nguồn dữ liệu bất đồng bộ phụ thuộc vài Signal**. Một luồng cần xử lý mọi lệnh ghi theo hàng đợi hoặc phối hợp nhiều sự kiện không nhất thiết nên ép vào một Resource; RxJS/NgRx Effects có thể diễn đạt đúng yêu cầu hơn.

~~~mermaid
flowchart LR
    FORM["Signal query / selectedId"] --> RESOURCE["Resource params + loader"]
    RESOURCE --> STATUS["status / isLoading / error"]
    RESOURCE --> DATA["hasValue → value"]
    STATUS --> UI["UI OnPush"]
    DATA --> UI
    EVENTS["Click save / WebSocket / Router"] --> EFFECTS["RxJS / NgRx Effects"]
    EFFECTS --> STORE["NgRx Store / Signal state"]
    STORE --> UI
~~~

Ví dụ: sau khi người dùng cập nhật khóa học thành công bằng POST, ứng dụng có thể dispatch action cập nhật Store rồi gọi `resource.reload()` nếu cần revalidate dữ liệu server. **Đừng coi một lần `reload()` là cơ chế cache invalidation hoàn chỉnh**: TTL, stale fallback, phân vùng người dùng, optimistic update và quyền ghi vẫn là các quyết định nghiệp vụ.

## 13. Giao diện an toàn khi reload thất bại

Một tình huống dễ gây nhầm:

1. Đã tải khóa A thành công.
2. Người dùng nhấn reload; Resource chuyển sang `reloading` và còn dữ liệu cũ trong lúc chờ.
3. Lượt reload thất bại; Resource chuyển sang `error`.

Ở trạng thái `error`, **đừng tiếp tục đọc `resource.value()` chỉ vì trước đó từng có dữ liệu**. Theo API Resource hiện hành, `value()` có thể ném lỗi. Nếu sản phẩm muốn hiển thị snapshot cũ **ngay cả sau lỗi**, hãy định nghĩa một kho `lastGoodValue` ở một facade/Store có quy tắc cập nhật rõ ràng, hoặc một cấu trúc data/request-state riêng.

Ví dụ mô hình yêu cầu SWR:

~~~typescript
interface ViewState<T> {
  readonly data: T | null;
  readonly freshness: 'none' | 'fresh' | 'stale';
  readonly request: 'idle' | 'loading' | 'error';
  readonly message?: string;
}
~~~

Một `ViewState` tách biệt cho phép `data` vẫn là bản cũ khi `request === 'error'`. Đó là chính sách UI **được bổ sung trên Resource**, không phải điều mà `isLoading()` hay `hasValue()` tự bảo đảm.

**Thông tin bảo mật:** nếu user/tenant thay đổi, đừng dùng “last good” của tài khoản trước để hiển thị cho tài khoản mới. Cache key và owner phải phù hợp với ngữ cảnh dữ liệu.

## 14. Kiểm thử các trạng thái không cần mạng thật

### Thiết kế một Promise có thể điều khiển

Để kiểm thử status của một `resource` không phải chờ server, có thể dùng một deferred Promise. Một helper đơn giản:

~~~typescript
interface Deferred<T> {
  readonly promise: Promise<T>;
  resolve(value: T): void;
  reject(reason: unknown): void;
}

function deferred<T>(): Deferred<T> {
  let resolve!: (value: T) => void;
  let reject!: (reason: unknown) => void;

  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });

  return { promise, resolve, reject };
}
~~~

Helper này cho phép test quyết định **khi nào Promise resolve/reject**, thay vì chờ ngẫu nhiên. Không cần đọc timer thật để kiểm tra `loading` và `resolved`.

### Test: idle → loading → resolved

~~~typescript
import { ApplicationRef, resource, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

interface Course {
  readonly id: number;
  readonly title: string;
}

it('đọc status và hasValue an toàn', async () => {
  const selectedId = signal<number | undefined>(undefined);
  const jobs = new Map<number, Deferred<Course>>();

  const result = TestBed.runInInjectionContext(() => resource({
    params: () => {
      const id = selectedId();
      return id === undefined ? undefined : { id };
    },
    loader: ({ params }): Promise<Course> => {
      const job = deferred<Course>();
      jobs.set(params.id, job);
      return job.promise;
    }
  }));

  expect(result.status()).toBe('idle');
  expect(result.hasValue()).toBeFalse();
  // Không gọi result.value().title ở trạng thái idle.

  selectedId.set(10);
  TestBed.tick(); // Cho Angular xử lý công việc reactive.
  expect(result.status()).toBe('loading');
  expect(result.isLoading()).toBeTrue();
  expect(result.hasValue()).toBeFalse();

  jobs.get(10)!.resolve({ id: 10, title: 'Angular Signals' });
  await TestBed.inject(ApplicationRef).whenStable();

  expect(result.status()).toBe('resolved');
  expect(result.isLoading()).toBeFalse();
  expect(result.hasValue()).toBeTrue();
  if (result.hasValue()) {
    expect(result.value().title).toBe('Angular Signals');
  }
});
~~~

Đoạn test dùng `TestBed.tick()` để kích hoạt lượt xử lý reactive trước khi kiểm tra loader. Phạm vi hỗ trợ API này và cách ổn định fixture có thể khác theo cấu hình Angular/runner; khi dùng bộ test cũ, thay bằng cơ chế scheduler/change detection tương ứng và **không dựa vào sleep thật**.

### Test: lỗi loader không được đọc value

~~~typescript
import { ApplicationRef, resource, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

it('hiển thị lỗi mà không đọc value()', async () => {
  const id = signal<number | undefined>(undefined);
  const job = deferred<{ title: string }>();

  const data = TestBed.runInInjectionContext(() => resource({
    params: () => {
      const chosen = id();
      return chosen === undefined ? undefined : { chosen };
    },
    loader: () => job.promise
  }));

  id.set(1);
  TestBed.tick();
  job.reject(new Error('Service unavailable'));
  await TestBed.inject(ApplicationRef).whenStable();

  expect(data.status()).toBe('error');
  expect(data.isLoading()).toBeFalse();
  expect(data.hasValue()).toBeFalse();
  expect(data.error()?.message).toContain('Service unavailable');
  expect(() => data.value()).toThrow();
});
~~~

Ở API Resource hiện hành, `expect(() => data.value()).toThrow()` là điểm kiểm tra quan trọng: `value()` không phải lựa chọn an toàn khi `status === 'error'`. Mã template phải dùng `hasValue`/nhánh lỗi để không rơi vào đường này.

### Test: thay params thì tín hiệu abort được phát

~~~typescript
import { resource, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

it('abort công việc cũ khi ID đổi', () => {
  const id = signal<number | undefined>(undefined);
  const jobs = new Map<number, Deferred<{ id: number }>>();
  const aborted: number[] = [];

  const result = TestBed.runInInjectionContext(() => resource({
    params: () => {
      const current = id();
      return current === undefined ? undefined : { current };
    },
    loader: ({ params, abortSignal }) => {
      const job = deferred<{ id: number }>();
      jobs.set(params.current, job);
      abortSignal.addEventListener('abort', () => {
        aborted.push(params.current);
      }, { once: true });
      return job.promise;
    }
  }));

  id.set(1);
  TestBed.tick();
  expect(jobs.has(1)).toBeTrue();

  id.set(2);
  TestBed.tick();
  expect(aborted).toContain(1);
  expect(jobs.has(2)).toBeTrue();

  // Dọn test bằng cách hủy Resource; không phụ thuộc Promise
  // cũ phải tự resolve để ghi được kết quả.
  result.destroy();
});
~~~

**Giới hạn của test:** nó xác nhận callback `abortSignal` cho request 1 được kích hoạt, không khẳng định server đã dừng xử lý. Nếu loader Promise không hỗ trợ hủy, Resource vẫn cần ngăn kết quả cũ trở thành kết quả hợp lệ của request mới; code bên ngoài loader không được tự ý ghi state không có guard.

## 15. Test httpResource với HttpTestingController

`httpResource` sử dụng Angular HttpClient ở bên dưới, nên có thể giả lập response bằng `HttpTestingController`. Chú ý Resource điều phối request **theo lịch reactive**, không nhất thiết tạo request đồng bộ tại lời gọi `set`.

~~~typescript
import { ApplicationRef, Component, signal } from '@angular/core';
import { httpResource, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

interface Course {
  readonly id: number;
  readonly title: string;
}

@Component({
  standalone: true,
  template: `
    @if (course.hasValue()) {
      <h3>{{ course.value().title }}</h3>
    } @else if (course.status() === 'error') {
      <p role="alert">Không tải được.</p>
    }
  `
})
class CourseHttpHost {
  readonly id = signal<number | undefined>(undefined);
  readonly course = httpResource<Course>(() => {
    const current = this.id();
    return current === undefined
      ? undefined
      : '/api/courses/' + current;
  });
}

describe('CourseHttpHost', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  it('phát dữ liệu mới và hủy HTTP cũ khi params đổi', async () => {
    const fixture = TestBed.createComponent(CourseHttpHost);
    const http = TestBed.inject(HttpTestingController);
    const component = fixture.componentInstance;

    fixture.detectChanges();
    expect(component.course.status()).toBe('idle');

    component.id.set(1);
    TestBed.tick();
    const first = http.expectOne('/api/courses/1');

    component.id.set(2);
    TestBed.tick();
    expect(first.cancelled).toBeTrue();

    const second = http.expectOne('/api/courses/2');
    second.flush({ id: 2, title: 'RxJS' });
    await TestBed.inject(ApplicationRef).whenStable();

    expect(component.course.status()).toBe('resolved');
    expect(component.course.hasValue()).toBeTrue();
    if (component.course.hasValue()) {
      expect(component.course.value().id).toBe(2);
    }

    fixture.destroy();
    http.verify({ ignoreCancelled: true });
  });

  it('reloading giữ giá trị cũ cho tới khi nhận response mới', async () => {
    const fixture = TestBed.createComponent(CourseHttpHost);
    const http = TestBed.inject(HttpTestingController);
    const component = fixture.componentInstance;

    component.id.set(2);
    TestBed.tick();
    http.expectOne('/api/courses/2').flush({
      id: 2, title: 'Bản đầu'
    });
    await TestBed.inject(ApplicationRef).whenStable();
    expect(component.course.status()).toBe('resolved');

    expect(component.course.reload()).toBeTrue();
    TestBed.tick();
    const refresh = http.expectOne('/api/courses/2');

    expect(component.course.status()).toBe('reloading');
    expect(component.course.isLoading()).toBeTrue();
    expect(component.course.hasValue()).toBeTrue();
    if (component.course.hasValue()) {
      expect(component.course.value().title).toBe('Bản đầu');
    }

    refresh.flush({ id: 2, title: 'Bản mới' });
    await TestBed.inject(ApplicationRef).whenStable();
    expect(component.course.status()).toBe('resolved');
    if (component.course.hasValue()) {
      expect(component.course.value().title).toBe('Bản mới');
    }

    fixture.destroy();
    http.verify();
  });

  it('lỗi HTTP được đọc qua error mà không mở value', async () => {
    const fixture = TestBed.createComponent(CourseHttpHost);
    const http = TestBed.inject(HttpTestingController);
    const component = fixture.componentInstance;

    component.id.set(2);
    TestBed.tick();
    http.expectOne('/api/courses/2').flush('Service unavailable', {
      status: 503,
      statusText: 'Service Unavailable'
    });
    await TestBed.inject(ApplicationRef).whenStable();

    expect(component.course.status()).toBe('error');
    expect(component.course.isLoading()).toBeFalse();
    expect(component.course.hasValue()).toBeFalse();
    expect(component.course.error()).toBeDefined();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Không tải được.');

    fixture.destroy();
    http.verify();
  });
});
~~~

Test thể hiện **hai loại kiểm tra**: `HttpTestingController` xác minh request và cancellation, còn `status/hasValue/value` xác minh quyền đọc dữ liệu. Sau khi chuyển ID sang 2, request 1 không còn được phép làm UI hiển thị khóa 1.

**Rà thêm các trường hợp** trong bộ test thực tế:

1. Chọn ID không hợp lệ khiến `params` trả `undefined`: Resource trở về `idle` và không có HTTP.
2. Response 200 là danh sách `[]`: `resolved` và `hasValue()` vẫn true nếu kiểu là array.
3. Response 404/500: `status='error'` và template không đọc `value()`.
4. Gọi `reload()` sau lần tải thành công: phân biệt `reloading` với `loading`, kiểm tra data cũ nếu có.
5. Hủy fixture khi HTTP còn chạy: subscription/request Resource được dọn theo owner.
6. Gọi `set/update` tại client: `status='local'`, nhưng chưa có bằng chứng mutation server thành công.

## 16. Những bẫy khi đánh giá trạng thái

| Cách làm dễ sai | Vì sao sai hoặc thiếu | Hướng sửa |
| --- | --- | --- |
| Đọc `resource.value().name` ngay trong template | Lúc idle/loading chưa có value; lúc error có thể ném lỗi | `hasValue()` trước mọi lần đọc |
| `@if (!isLoading()) { value() }` | Không loading vẫn có thể là idle/error | Xét status + hasValue |
| Chỉ so sánh `status === 'resolved'` mới render | Bỏ qua value hợp lệ trong `reloading/local` | Dùng hasValue, status để thêm nhãn trạng thái |
| Nghĩ `reloading` giống `loading` | Reload có thể giữ dữ liệu cũ, params mới thường không | Tách UI cho tải mới và làm mới |
| Nghĩ `error()` luôn là string | Thông thường Error hoặc undefined | Dùng `error()?.message` với fallback |
| Nghĩ `hasValue()` bảo đảm mảng không rỗng | `[]` là kết quả hợp lệ | Sau hasValue, kiểm tra `length` |
| Nghĩ `hasValue()` chứng minh fetch thành công | defaultValue hoặc local value có thể tồn tại | Dùng status và hợp đồng nghiệp vụ |
| Dùng `resource.value()?.name` để tránh ném lỗi | `value()` chạy trước optional chaining | Guard bằng hasValue |
| Swallow HTTP lỗi thành dữ liệu giả rỗng | Không phân biệt lỗi và empty result | Để Resource có error hoặc model request state riêng |
| Gọi `reload()` rồi mặc định HTTP mới bắt đầu | Reload có thể trả false, việc chạy theo lịch | Kiểm tra boolean và trạng thái sau đó |
| Lấy ID từ Signal nhưng không khai báo `params` đúng | Không tạo dependency như mong muốn | Đọc các Signal tham số trong params |
| Dùng `{id: undefined}` thay cho trả `undefined` | Object vẫn là tham số được xác định, loader có thể chạy | Trả trực tiếp undefined khi không nên tải |
| Không truyền abortSignal vào fetch | Tác vụ client có thể tiếp tục tiêu tốn tài nguyên | Truyền signal nếu API hỗ trợ |
| Tưởng abort bảo đảm hủy server mutation | Server có thể tiếp tục chạy | Guard khi ghi và chọn operator theo nghiệp vụ |
| Dùng `rxResource` với stream complete rỗng | Không phát value/error để Resource hiển thị | Đảm bảo emission hoặc error |
| Coi `status='local'` là server đã lưu | Giá trị chỉ được set ở client | Mutation/rollback riêng |
| Coi reload là cache TTL đầy đủ | Không có key/invalidation/freshness policy | Xây chính sách cache nếu cần |
| Viết test chỉ kiểm tra DOM cuối cùng | Bỏ sót request cũ, cancellation và trạng thái error | Test status, isLoading, error, hasValue và teardown |

## 17. Checklist khi triển khai Resource trong Angular

Trước khi đưa một Resource vào production:

1. **Định nghĩa tham số:** khi nào có giá trị hợp lệ, khi nào `params()` phải trả `undefined`?
2. **Kiểm tra loader:** GET hay mutation? Dùng `response.ok` khi tự gọi `fetch`; có truyền `abortSignal` không?
3. **Thiết kế trạng thái UI:** có nhánh `idle`, `loading`, `reloading`, `error` và dữ liệu hợp lệ chưa?
4. **Giữ quy tắc an toàn:** mọi chỗ truy cập `value()` đã được bảo vệ bằng `hasValue()` hoặc điều kiện tương đương chặt chẽ chưa?
5. **Tách loading khỏi value:** có muốn giữ dữ liệu cũ trong lúc reload không? Có đang vô tình ẩn nó vì `isLoading()` true không?
6. **Xử lý kết quả trống:** API trả `[]` khác lỗi HTTP như thế nào?
7. **Hiểu local state:** `set/update` chỉ sửa tại client; dữ liệu có cần lưu server hoặc rollback không?
8. **Chọn đúng adapter:** `resource` cho Promise, `httpResource` cho HTTP stack, `rxResource` cho Observable nguồn.
9. **Chọn owner/lifecycle:** Resource ở component, feature facade hay root service? Request có dừng khi view bị hủy không?
10. **Kiểm thử thực tế:** idle → loading → resolved/error, reloading, đổi tham số khi request cũ đang chạy và hủy khi destroy.

## 18. Bài tập thực hành: danh sách bài học theo khóa học

**Bối cảnh:** ứng dụng học tập Angular có một danh sách bài học của khóa hiện được chọn. Người dùng có thể chuyển giữa ID khóa 101 và 202. API `GET /api/courses/:id/lessons` trả:

~~~typescript
interface Lesson {
  readonly id: number;
  readonly title: string;
  readonly completed: boolean;
}

// Kết quả thành công có thể là:
const lessons: readonly Lesson[] = [];
// [] là danh sách hợp lệ, không phải lỗi HTTP.
~~~

**Yêu cầu nghiệp vụ:**

- Chưa chọn khóa: không gửi HTTP, hiển thị lời nhắc.
- Chọn 101: hiển thị loading; thành công thì hiển thị danh sách hoặc trạng thái trống.
- Nếu chọn 202 trước khi 101 hoàn tất, không được hiển thị kết quả 101 như bài học của 202.
- Nhấn Tải lại khi 202 đang hiển thị: cho thấy trạng thái reloading và có thể giữ danh sách trước đó.
- Nếu reload lỗi: không gọi `value()` trong nhánh error; có nút thử lại.
- Test phân biệt phản hồi `[]` và lỗi HTTP 503.
- Nếu cho phép đánh dấu bài học hoàn thành tại client, phải giải thích vì sao `status='local'` không chứng minh server đã lưu.

### Nhiệm vụ

1. Khai báo `courseId = signal<number | undefined>(undefined)` và Resource có `params()` trả undefined khi chưa chọn.
2. Viết loader sử dụng `fetch` với `abortSignal` và kiểm tra `response.ok`.
3. Viết template `OnPush` với đầy đủ nhánh `idle`, `error`, `isLoading` và `hasValue`.
4. Với `hasValue()` true, phân biệt `value().length === 0` và danh sách có phần tử.
5. Trình bày timeline `idle → loading → resolved → reloading → error` theo một kịch bản cụ thể.
6. Kiểm thử hai request 101/202, sau khi đổi ID thì request 101 bị abort; phản hồi 101 không được cập nhật view.
7. Kiểm thử một lần reload lỗi và chứng minh template vẫn render được cảnh báo mà không throw.
8. So sánh lựa chọn `resource` và `httpResource` nếu ứng dụng cần interceptor xác thực.

### Gợi ý tự đối chiếu

Đồ thị quyết định hiển thị:

~~~mermaid
flowchart TD
    A["Render view"] --> S{"status()"}
    S -->|"idle"| I["Chọn khóa học"]
    S -->|"error"| E["error()?.message + thử lại"]
    S -->|"khác"| L{"isLoading()?"}
    L -->|"true"| SP["Hiển thị tiến trình"]
    L -->|"false"| V{"hasValue()?"}
    SP --> V
    V -->|"false"| W["Chưa có dữ liệu hợp lệ"]
    V -->|"true"| EMPTY{"value().length === 0?"}
    EMPTY -->|"true"| Z["Danh sách rỗng hợp lệ"]
    EMPTY -->|"false"| LIST["Render bài học"]
~~~

Ví dụ điều kiện chính:

~~~html
@if (lessonsResource.status() === 'idle') {
  <p>Hãy chọn khóa học.</p>
} @else if (lessonsResource.status() === 'error') {
  <p role="alert">
    {{ lessonsResource.error()?.message ?? 'Không thể tải bài học' }}
  </p>
} @else {
  @if (lessonsResource.isLoading()) {
    <p role="status">Đang tải hoặc làm mới...</p>
  }
  @if (lessonsResource.hasValue()) {
    @if (lessonsResource.value().length === 0) {
      <p>Khóa học chưa có bài học.</p>
    } @else {
      <ul>
        @for (lesson of lessonsResource.value(); track lesson.id) {
          <li>{{ lesson.title }}</li>
        }
      </ul>
    }
  }
}
~~~

Đoạn template giả định `lessonsResource` đã được khai báo trong component dưới dạng Resource trả `readonly Lesson[]`. Đặt điều kiện `hasValue()` **bên ngoài** các lần đọc `value()`; không gọi hàm đọc giá trị khi Resource đang báo lỗi.

## Tài liệu đối chiếu API

- [Angular: Async reactivity with resources](https://angular.dev/guide/signals/resource) — mô hình `params/loader`, `abortSignal`, `reload` và trạng thái.
- [Angular: Resource API](https://angular.dev/api/core/Resource) — hợp đồng `status`, `isLoading`, `error`, `hasValue` và `value`.
- [Angular: Reactive data fetching with httpResource](https://angular.dev/guide/http/http-resource) — cách sử dụng HTTP Resource và kiểm thử HTTP.
- [Angular: Signals interop](https://angular.dev/guide/signals/rxjs-interop) — `rxResource` với stream Observable.

## Tổng kết

**Luôn đọc trạng thái trước khi dùng dữ liệu bất đồng bộ.** `status()` nói Resource đang `idle/loading/reloading/resolved/error/local`; `isLoading()` nói có tác vụ tải đang chạy; `error()` cung cấp lỗi; còn **`hasValue()` quyết định có thể đọc `value()` an toàn hay không**. Tải mới do thay tham số không giống làm mới bằng `reload()`: trong lúc reloading có thể giữ dữ liệu trước, nhưng khi lỗi vẫn không được truy cập `value()` vô điều kiện. Kết quả rỗng là dữ liệu hợp lệ; local value không đồng nghĩa đã lưu lên server. Kết hợp các guard này với `abortSignal`, RxJS/NgRx khi cần và kiểm thử chuyển trạng thái giúp giao diện Angular không hiển thị sai kết quả, không ném lỗi khi render và không để request cũ ghi đè dữ liệu mới.
