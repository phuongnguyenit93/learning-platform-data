# Phân biệt đổi tham số với gọi reload để làm mới cùng một bản ghi

Bạn đang xem chi tiết khóa học **C-101**. Khi chọn **C-202**, ứng dụng cần tải **một bản ghi khác**, không được hiển thị nhầm dữ liệu cũ như thể nó thuộc C-202. Nhưng khi người dùng vẫn xem **C-101** và bấm **Làm mới**, trải nghiệm mong muốn thường là giữ chi tiết C-101 đang có, báo “đang cập nhật” và thay bằng dữ liệu mới sau khi request hoàn tất. Đó là hai yêu cầu khác nhau:

- **Đổi tham số (`params`)**: danh tính của dữ liệu cần tải đã đổi.
- **Gọi `reload()`**: danh tính dữ liệu không đổi; ta muốn tải lại cùng bản ghi để có phiên bản mới nhất.

Angular `resource`, `rxResource` và `httpResource` cung cấp API cho cả hai trường hợp. Nếu đánh đồng chúng, giao diện có thể nhấp nháy, mất dữ liệu đang xem, giữ stale data sai bản ghi hoặc gửi HTTP trùng. Bài thuộc chương **Tải dữ liệu với Signals** trong mô-đun **ANGULAR_REACTIVE_PROGRAMMING**, mô-đun tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy yêu cầu cũ và kiểm thử chuyển trạng thái.

**Phạm vi phiên bản:** các ví dụ chính dùng API `resource`/`httpResource`/`rxResource` theo tài liệu Angular **22**. Các API resource từng ở trạng thái thử nghiệm ở những phiên bản trước; một số chi tiết như trạng thái, overload và cách lập lịch có thể thay đổi. Hãy kiểm tra phiên bản `@angular/core`, `@angular/common/http` và `@angular/core/rxjs-interop` thật của ứng dụng trước khi sao chép ví dụ. Bài không giả định dự án đang chạy phiên bản nào.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích vai trò của `params`, `loader`, `value`, `status`, `error`, `hasValue`, `isLoading` và `reload()`.
2. Phân biệt việc cập nhật Signal tạo **tham số mới** với việc gọi **reload cùng tham số**, kể cả khi người dùng chọn lại cùng ID.
3. Dự đoán trạng thái `idle/loading/reloading/resolved/error/local` và quyết định có được dùng giá trị cũ để render hay không.
4. Dùng `AbortSignal` hoặc unsubscribe HTTP để hủy request cũ khi tham số đổi, tránh kết quả đến trễ đè lên dữ liệu mới.
5. Thiết kế component Angular có nút chọn bản ghi và nút làm mới riêng, hiển thị lỗi và loading mà không đọc `value()` sai lúc error.
6. So sánh cùng ý tưởng trên `resource`, `httpResource`, `rxResource`, pipeline RxJS và NgRx Effects.
7. Kiểm thử HTTP thực sự chạy bao nhiêu lần bằng `HttpTestingController`, kiểm tra hủy request, giữ giá trị trong `reloading` và không gửi GET khi chỉ set lại cùng ID.

## 2. Tư duy cốt lõi: “Bản ghi nào?” khác “Dữ liệu đó mới chưa?”

Hãy tách hai trục của bài toán:

| Trục | Câu hỏi | Ví dụ | Kích hoạt |
| --- | --- | --- | --- |
| **Identity / request params** | Ta đang muốn dữ liệu của bản ghi **nào**? | `courseId = 'C-101'` → `'C-202'` | Thay đổi Signal mà `params` đọc |
| **Freshness / explicit refresh** | Bản ghi **đang chọn** có cần lấy lại từ nguồn không? | Vẫn `'C-101'`, người dùng bấm Làm mới | Gọi `courseResource.reload()` |

Một sơ đồ thời gian:

```text
1. Chọn C-101          -> params=C-101 -> loading   -> resolved(C-101 v1)
2. Bấm Làm mới        -> params=C-101 -> reloading -> resolved(C-101 v2)
3. Chọn C-202         -> params=C-202 -> loading   -> resolved(C-202 v1)
4. Gán C-202 thêm lần -> params vẫn C-202, thông thường không tải lại
5. Bấm Làm mới        -> params=C-202 -> reloading -> resolved(C-202 v2)
```

**Điểm cần nhớ:** khi request params thay đổi, Angular coi đó là **một dependency bất đồng bộ mới**. Giá trị từ dependency trước không mặc nhiên hợp lệ cho dependency mới. Ngược lại, `reload()` là yêu cầu làm mới **cùng dependency hiện tại**, nên Angular có thể giữ kết quả cũ khi quá trình reload diễn ra.

Không nên dùng một Signal tên `refreshVersion` tăng dần rồi đưa nó vào `params` chỉ để tạo request mới nếu muốn giao diện có semantics `reloading`. Cách đó khiến Angular hiểu **tham số đã thay đổi**, có thể đưa resource sang `loading` và làm mất giá trị cũ trong thời gian chờ. Muốn reload thì dùng đúng `reload()`.

## 3. `resource` quản lý dependency bất đồng bộ như thế nào?

`resource` là API Angular tạo một resource từ tính toán tham số phản ứng và một hàm tải bất đồng bộ. Ví dụ đơn giản dưới đây dùng `fetch`:

```ts
import { Component, resource, signal } from '@angular/core';

interface Course {
  id: string;
  title: string;
  updatedAt: string;
}

@Component({
  selector: 'app-course-basics',
  standalone: true,
  template: `
    <button (click)="select('C-101')">C-101</button>
    <button (click)="select('C-202')">C-202</button>
    <button (click)="refresh()">Làm mới bản ghi hiện tại</button>

    @if (course.hasValue()) {
      <h2>{{ course.value().title }}</h2>
    } @else if (course.error()) {
      <p role="alert">Không tải được khóa học.</p>
    } @else if (course.isLoading()) {
      <p>Đang tải...</p>
    } @else {
      <p>Chưa chọn khóa học.</p>
    }
  `
})
export class CourseBasicsComponent {
  readonly selectedId = signal<string | undefined>('C-101');

  readonly course = resource<Course, string>({
    params: () => this.selectedId(),
    loader: async ({ params: id, abortSignal }) => {
      const response = await fetch(
        '/api/courses/' + encodeURIComponent(id),
        { signal: abortSignal }
      );

      if (!response.ok) {
        throw new Error('HTTP ' + response.status);
      }
      return (await response.json()) as Course;
    }
  });

  select(id: string): void {
    this.selectedId.set(id);
  }

  refresh(): void {
    this.course.reload();
  }
}
```

### Những thành phần chịu trách nhiệm gì?

- `selectedId` là Signal biểu diễn **danh tính bản ghi** đang chọn. Không dùng nó làm biến đếm “đã làm mới bao nhiêu lần”.
- `params: () => this.selectedId()` là phép tính reactive. Khi `selectedId` tạo giá trị params mới, Angular lên lịch chạy loader cho dependency mới.
- `params` trả `undefined` nghĩa là **không có request hợp lệ**. Resource chuyển `idle` và không gọi loader cho giá trị undefined.
- `loader` nhận `params` hiện tại và `abortSignal`. `fetch(..., { signal: abortSignal })` có đường hủy thực sự ở phía client.
- `course.value()` là Signal giữ giá trị kết quả; **không được đọc vô điều kiện**, vì khi resource error, việc đọc có thể ném lỗi.
- `course.hasValue()` là guard khuyến nghị trước khi đọc `course.value()`. Khi reload cùng ID, giá trị cũ có thể còn sẵn và `hasValue()` vẫn true.
- `course.reload()` yêu cầu Angular tải lại **cùng params**, không cần `selectedId` thay đổi.

**Chú ý về kiểm chứng dữ liệu:** cast `as Course` chỉ nói với TypeScript rằng JSON có kiểu `Course`; nó không xác thực cấu trúc server trả về. Trong ứng dụng thật, kiểm tra dữ liệu tại biên API nếu schema không được bảo đảm.

### Resource có tự chạy loader khi chỉ đọc `value()` không?

`resource` không phải một hàm trả HTTP Observable cold mà template phải subscribe mới khởi chạy. Khi được tạo trong Angular injection context, resource quản lý việc tải theo dependency và lifecycle của nó. Đọc `value()` lấy **trạng thái hiện tại** chứ không phải “gọi lại HTTP”.

Vì vậy, cách viết sau **không làm loader chạy thêm chỉ do template đọc hai chỗ**:

```html
@if (course.hasValue()) {
  <h2>{{ course.value().title }}</h2>
  <small>{{ course.value().updatedAt }}</small>
}
```

Không đưa lời gọi tạo `resource(...)` vào một getter/template được đánh giá lặp. Hãy tạo resource **một lần** ở field hoặc owner/service có vòng đời xác định.

## 4. So sánh `loading` và `reloading` qua trạng thái và giá trị

Theo API `ResourceStatus` của Angular 22, các trạng thái gồm:

| `status()` | Kích hoạt điển hình | `value()` | Ý nghĩa cho UI |
| --- | --- | --- | --- |
| `'idle'` | `params` trả `undefined` hoặc resource không có request hợp lệ | `undefined` (hoặc giá trị mặc định nếu cấu hình) | Chưa chọn/không có yêu cầu |
| `'loading'` | Reactive `params` thay đổi | `undefined` hoặc `defaultValue` | Dependency **khác** đang tải; không coi giá trị cũ thuộc bản ghi mới |
| `'reloading'` | `reload()` được chấp nhận cho cùng params | Giữ **giá trị trước đó** khi có | Có thể hiển thị dữ liệu cũ + indicator đang cập nhật |
| `'resolved'` | Loader hoàn tất thành công | Giá trị mới tải xong | Hiển thị dữ liệu hiện tại |
| `'error'` | Loader thất bại | **Đọc có thể ném lỗi** | Hiển thị `error()` hoặc nút thử lại |
| `'local'` | `value.set(...)` / `value.update(...)` | Giá trị cập nhật tại client | Đánh dấu thay đổi local; không đồng nghĩa đã lưu lên server |

`isLoading()` phản ánh việc resource đang **loading hoặc reloading**, không phân biệt nguyên nhân. Nếu UI cần phân biệt “thay bản ghi” và “tải lại bản ghi cũ”, hãy đọc `status()`, không dùng duy nhất `isLoading()`.

### Hai giao diện khác nhau cho hai hành động

```text
Trước đổi ID:
  selectedId=C-101
  status=resolved
  value={id:C-101, title:"Angular", updatedAt:"v1"}

Đổi selectedId sang C-202:
  status=loading
  value=undefined (nếu không có defaultValue)
  UI: "Đang tải C-202", KHÔNG ghép dữ liệu C-101 với tiêu đề C-202.

Giữ selectedId=C-101, gọi reload():
  status=reloading (khi lượt tải mới bắt đầu)
  value vẫn có thể là {id:C-101, title:"Angular", updatedAt:"v1"}
  UI: hiển thị dữ liệu v1 kèm "Đang làm mới..."

Reload hoàn tất:
  status=resolved
  value={id:C-101, title:"Angular", updatedAt:"v2"}
```

**Phân biệt hai loại hiển thị:** “giữ giá trị cũ khi reload cùng ID” là một lựa chọn hợp lý vì giá trị cũ vẫn thuộc cùng đối tượng. “Giữ giá trị C-101 nhưng hiển thị như C-202 khi ID đổi” là lỗi về identity. Nếu UX muốn hiển thị dữ liệu của bản ghi trước lúc chuyển bản ghi, cần gắn nhãn rõ ràng “dữ liệu của C-101 đang được thay”, không gán nhầm nó cho C-202.

### `hasValue()` là guard, không phải đồng nghĩa `status === 'resolved'`

`hasValue()` có thể true trong `reloading` vì resource đang giữ giá trị cũ. Nó cũng có thể true với một giá trị được gán local. Nếu giao diện chỉ kiểm `hasValue()` rồi bỏ qua `isLoading()`, người dùng không biết dữ liệu đang được refresh.

Một template phù hợp:

```html
@if (course.hasValue()) {
  <article>
    <h2>{{ course.value().title }}</h2>
    @if (course.status() === 'reloading') {
      <small>Đang cập nhật thông tin mới nhất...</small>
    }
  </article>
} @else if (course.error()) {
  <p role="alert">Tải dữ liệu thất bại.</p>
} @else if (course.isLoading()) {
  <p>Đang tải bản ghi đã chọn...</p>
} @else {
  <p>Chọn một bản ghi để xem.</p>
}
```

`status()` nên được dùng để hiển thị nguyên nhân loading. `error()` cho biết lỗi gần nhất khi resource ở trạng thái lỗi; nếu error, tránh gọi `value()` nếu không có guard.

## 5. Đổi `params`: khi nào Angular coi là dependency mới?

Một nguồn Signal nguyên thủy:

```ts
import { signal } from '@angular/core';

const selectedId = signal('C-101');

selectedId.set('C-202'); // ID khác -> params khác, resource cần tải bản ghi C-202.
selectedId.set('C-202'); // Mặc định Object.is coi là cùng giá trị.
```

Nếu `params` chỉ đọc `selectedId()` và trả primitive ID, lần `set` thứ hai **thông thường không kích hoạt** tính toán mới. Do đó, “bấm chọn lại cùng nút C-202” **không phải cách đáng tin cậy để yêu cầu refresh**.

### Không dùng “mẹo” reset ID để cưỡng ép tải lại

```ts
// KHÔNG NÊN:
selectAgain(id: string): void {
  this.selectedId.set(undefined);
  this.selectedId.set(id);
}
```

Mẫu trên biến một ý định “refresh C-202” thành nhiều thay đổi identity giả, có thể đi qua `idle/loading`, làm mất dữ liệu đang xem và phụ thuộc scheduling/batching của Angular. Nó không nói rõ nghĩa nghiệp vụ. Nếu vẫn cùng ID, hãy gọi `course.reload()`.

### Khi `params` là object: danh tính object cũng quan trọng

```ts
const selectedId = signal('C-101');
const locale = signal('vi');

const courseResource = resource({
  params: () => ({
    id: selectedId(),
    locale: locale()
  }),
  loader: async ({ params, abortSignal }) =>
    fetch(
      '/api/courses/' + encodeURIComponent(params.id)
      + '?lang=' + encodeURIComponent(params.locale),
      { signal: abortSignal }
    ).then(response => response.json())
});
```

Ở đây **ngôn ngữ là một phần thực sự của request**, nên đổi locale làm dữ liệu cần tải khác đi. Nhưng nếu đưa những Signal không liên quan (ví dụ nút mở panel help) vào phép tính `params`, một dependency thừa có thể tạo ra một object mới và kích hoạt tải lại không cần thiết.

**Quy tắc về equality:** Resource dựa trên **giá trị params reactive**; object mới thường không bằng object trước theo tham chiếu nếu không có cơ chế so sánh thích hợp. Đừng tạo object bất ổn hoặc đưa một counter refresh giả vào `params` khi muốn giữ semantics “reload cùng record”. Với tham số một ID, ưu tiên `params: () => selectedId()`. Với nhiều tham số thực sự ảnh hưởng dữ liệu, hãy cố định đúng các field nghiệp vụ và kiểm chứng các trường hợp cần/không cần tải lại.

### `params === undefined` nghĩa là không có request

```ts
const selectedId = signal<string | undefined>(undefined);

const selectedCourse = resource({
  params: () => selectedId(),
  loader: async ({ params: id }) =>
    loadCourse(id)
});
```

Với `selectedId() === undefined`, resource là `idle`, không chạy loader. Khi người dùng xóa lựa chọn trong lúc request còn pending, Angular có thể hủy request cũ và trở về trạng thái không có dependency.

**Lưu ý:** nếu `params` trả object `{id: undefined}` thì **bản thân object vẫn được định nghĩa**, loader có thể nhận `id` undefined và chạy. Nếu muốn idle, phải trả **chính `undefined`**, không bọc nó trong object.

## 6. `reload()`: yêu cầu tải lại cùng dependency hiện tại

`ResourceRef.reload()` là phương thức của resource đã được tạo. Nó **không đổi** Signal `selectedId` hay object params của nghiệp vụ; nó yêu cầu resource tải lại dependency đang có.

```ts
// Trong CourseBasicsComponent của mục 3:
refresh(): void {
  const accepted = this.course.reload();
  console.log('Có bắt đầu yêu cầu reload?', accepted);
}
```

Giá trị trả về `boolean` **không phải là kết quả HTTP** và không bảo đảm một response đã đến. Nó cho biết một yêu cầu reload có được chấp nhận/khởi tạo hay không. Theo API Angular hiện hành, `reload()` có thể trả `false` khi không có dependency hợp lệ (ví dụ `params === undefined`) hoặc khi resource đang loading, hoặc khi reload không cần thiết/không được hỗ trợ tại thời điểm đó.

### 6.1. Bấm Làm mới ở từng trạng thái

| Trạng thái hiện tại | `reload()` nên được hiểu thế nào? | Khuyến nghị UI |
| --- | --- | --- |
| `idle` vì chưa chọn ID | Không có bản ghi để refresh; thường trả `false` | Disable nút hoặc yêu cầu chọn ID |
| `loading` do đổi ID | Resource đang tải dependency mới; reload có thể không được chấp nhận | Đợi lượt load hiện tại; tránh bấm nhiều lần |
| `resolved` | Có thể yêu cầu tải lại cùng ID | Cho phép Làm mới; giữ dữ liệu cũ nếu có |
| `reloading` | Đã có lượt refresh đang chạy; không mặc định mỗi click tạo GET mới | Disable nút trong lúc reload hoặc xử lý click trùng |
| `error` | Có thể dùng reload để thử lại cùng ID khi không còn loading | Hiển thị nút Thử lại; không đọc `value()` trong error |
| `local` | Có giá trị chỉnh sửa local, reload có thể tải lại từ nguồn | Cảnh báo nếu reload có thể ghi đè bản chỉnh sửa chưa lưu |

**Thời điểm status:** tài liệu API nhấn mạnh resource **chưa nhất thiết chuyển sang `reloading` ngay trong lời gọi `reload()`**, mà khi backend request mới thực sự bắt đầu. Vì vậy:

```ts
const accepted = this.course.reload();

// KHÔNG nên khẳng định luôn:
// if (accepted) console.assert(this.course.status() === 'reloading');

// ĐÚNG: cập nhật UI theo resource.status() trong chu kỳ Angular kế tiếp;
// kiểm thử việc HTTP mới xuất hiện sau khi Angular đồng bộ hóa.
```

Đừng thiết kế API trả về kiểu “`reload()` là Promise nhận course mới”. Nếu cần biết kết quả sau khi reload, hãy **quan sát `status()`, `value()` hoặc `error()`** và viết UI/state machine rõ ràng.

### 6.2. Giữ dữ liệu cũ trong khi reload: lợi ích và trách nhiệm

Trong `reloading`, Angular cho phép `value()` vẫn chứa giá trị được tải trước. Điều này tạo UX kiểu *stale while revalidate* cho **cùng dependency**:

```text
resolved(C-101 v1) -> reloading(C-101 v1 hiển thị)
                   -> resolved(C-101 v2)
```

Tuy nhiên, “giữ dữ liệu cũ” không đồng nghĩa kết quả mới chắc chắn thành công. Nếu lượt reload thất bại, `status()` có thể chuyển `error` và đọc `value()` ở trạng thái error sẽ ném lỗi. Nếu nghiệp vụ muốn **giữ cả bản cũ khi refresh lỗi**, cần có một policy cache/last-success riêng, được kiểm thử, thay vì mặc định coi resource `value()` luôn đọc được trong error.

Một Signal bổ sung có thể giữ **last known good** nếu yêu cầu UX:

```ts
// Ý tưởng kiến trúc, không đặt effect để lan truyền state một cách mù quáng.
// Ví dụ: service cache giữ Map<id, Course>; chỉ cập nhật khi resource
// đã resolved và ID của kết quả khớp ID đang được chọn.
// Khi resource error, UI đọc cache theo ID hiện tại và hiển thị cảnh báo.
```

**Không dùng cached Course của ID khác.** Đặt khóa cache theo `course.id` và ngữ cảnh phiên/tài khoản nếu dữ liệu có phân quyền. Với dữ liệu nhạy cảm, xóa cache đúng lúc logout/chuyển tenant.

### 6.3. Set lại đúng ID không tương đương reload

```ts
const current = this.selectedId();
this.selectedId.set(current); // Không phải một yêu cầu refresh đáng tin cậy.

this.course.reload();         // Yêu cầu refresh rõ nghĩa.
```

Mặc định Signal dùng so sánh giá trị để xác định thay đổi. Với string ID không đổi, set lại chính string ấy không tạo dependency mới. `reload()` giải quyết yêu cầu “vẫn cùng bản ghi nhưng dữ liệu cần cập nhật” mà không cần làm giả một lần đổi tham số.

## 7. Hủy request cũ: `AbortSignal` và không để dữ liệu đến trễ đè ID mới

Giả sử người dùng chọn C-101; request A mất 2 giây. Sau 100 ms họ chọn C-202; request B hoàn tất trong 200 ms. Nếu tự gọi `fetch` hoặc `Promise.then` mà không có cơ chế kiểm soát, A có thể trả sau B và làm UI hiển thị C-101 dù selectedId đã là C-202.

Resource Angular quản lý request theo dependency. Khi `params` thay đổi trong lúc loader cũ chưa hoàn tất, resource **hủy lượt load trước** và bắt đầu lượt tương ứng với dependency mới. Loader nhận một `abortSignal` để truyền vào API hỗ trợ abort.

Đoạn sau rút gọn để tập trung vào cancellation; khi dùng trong ứng dụng, khai báo `selectedId` và `course` làm field của component/service được tạo trong **Angular injection context**, giống ví dụ hoàn chỉnh ở mục 3.

```ts
import { resource, signal } from '@angular/core';

interface Course {
  id: string;
  title: string;
}

const selectedId = signal<string | undefined>('C-101');

const course = resource<Course, string>({
  params: () => selectedId(),
  loader: async ({ params: id, abortSignal }) => {
    const response = await fetch(
      '/api/courses/' + encodeURIComponent(id),
      { signal: abortSignal }
    );

    if (!response.ok) {
      throw new Error('HTTP ' + response.status);
    }
    return (await response.json()) as Course;
  }
});
```

Trong ví dụ, khi C-202 thay thế C-101, `AbortSignal` cũ được kích hoạt; `fetch` nhận signal để hủy network operation phía client. Resource không nên áp kết quả lượt đã bị thay thế lên value của dependency mới.

**Hạn chế của cancellation:**

- `AbortSignal` là **tín hiệu**. Tác vụ gốc chỉ dừng thực sự nếu API được gọi hợp tác với nó.
- Một Promise tùy ý không hỗ trợ hủy vẫn có thể tiếp tục tính toán sau khi resource đã bỏ kết quả cũ.
- Abort của client không bảo đảm máy chủ chưa nhận hoặc chưa xử lý request. Với lệnh ghi, cần hợp đồng server/idempotency riêng.
- `reload()` khi dependency đang loading không phải “đổi ID để hủy request và tạo request thứ hai bằng mọi giá”; API có thể từ chối reload trùng.

### Đừng tạo request ngoài loader rồi kỳ vọng resource hủy được

```ts
// KHÔNG NÊN:
const requestAlreadyRunning = fetch('/api/courses/C-101');

const course = resource({
  loader: () => requestAlreadyRunning.then(r => r.json())
});
```

`fetch` ở đây bắt đầu **trước** resource loader và không nhận `abortSignal` do resource tạo. Thay đổi params/hủy resource không khiến promise gốc tự abort. Nếu muốn resource sở hữu vòng đời, khởi động I/O **trong loader**, truyền abortSignal xuống lớp gọi API.

## 8. `httpResource`: lựa chọn trực tiếp cho HTTP GET trong Angular

Khi nguồn là HTTP của Angular, `httpResource` đưa request, trạng thái và response về Signal mà vẫn dùng ngăn xếp `HttpClient` (interceptors, HTTP testing…). Nó khác với `http.get(...)` Observable cold: `httpResource` **chủ động quản lý request khi được tạo** và khi dependency đổi, không chờ một `AsyncPipe` mới subscribe thì HTTP mới bắt đầu.

### 8.1. Component đầy đủ có hai hành động độc lập

Tệp `course-detail.component.ts` sau dùng `httpResource` và một Signal chứa ID. API `GET /api/courses/:id` trả `Course`; app đã cấu hình HTTP phù hợp.

```ts
import { Component, signal } from '@angular/core';
import { httpResource } from '@angular/common/http';

export interface Course {
  id: string;
  title: string;
  description: string;
  revision: number;
}

@Component({
  selector: 'app-course-detail',
  standalone: true,
  template: `
    <section>
      <h1>Chi tiết khóa học</h1>

      <p>Đang chọn: {{ selectedId() ?? 'Chưa chọn' }}</p>

      <button type="button" (click)="select('C-101')">
        Xem C-101
      </button>
      <button type="button" (click)="select('C-202')">
        Xem C-202
      </button>
      <button type="button" (click)="clearSelection()">
        Bỏ chọn
      </button>

      <button
        type="button"
        (click)="refresh()"
        [disabled]="!selectedId() || course.isLoading()">
        Làm mới bản ghi hiện tại
      </button>

      @if (course.hasValue()) {
        <article>
          <h2>{{ course.value().title }}</h2>
          <p>{{ course.value().description }}</p>
          <p>Phiên bản dữ liệu: {{ course.value().revision }}</p>
        </article>

        @if (course.status() === 'reloading') {
          <p role="status">Đang cập nhật bản ghi này...</p>
        }
      } @else if (course.error(); as issue) {
        <p role="alert">Không tải được dữ liệu: {{ issue.message }}</p>
      } @else if (course.status() === 'loading') {
        <p>Đang tải bản ghi {{ selectedId() }}...</p>
      } @else {
        <p>Hãy chọn một khóa học.</p>
      }

      @if (course.status() === 'error') {
        <button
          type="button"
          (click)="refresh()"
          [disabled]="!selectedId()">
          Thử lại cùng ID
        </button>
      }
    </section>
  `
})
export class CourseDetailComponent {
  readonly selectedId = signal<string | undefined>('C-101');

  readonly course = httpResource<Course>(() => {
    const id = this.selectedId();
    return id
      ? '/api/courses/' + encodeURIComponent(id)
      : undefined;
  });

  select(id: string): void {
    this.selectedId.set(id); // Đổi dependency; không gọi reload.
  }

  clearSelection(): void {
    this.selectedId.set(undefined); // Không có request -> idle.
  }

  refresh(): void {
    this.course.reload(); // Same ID; không sửa selectedId.
  }
}
```

**Đường đi qua UI:**

1. Component khởi tạo với ID C-101. `httpResource` chuẩn bị GET `/api/courses/C-101`.
2. Click **Xem C-202** gọi `selectedId.set('C-202')`. Resource thấy request URL mới, hủy GET C-101 nếu pending và tải C-202. `status()` chuyển theo hướng `loading`.
3. Khi GET C-202 resolved, `hasValue()` true và template hiển thị chi tiết C-202.
4. Click **Làm mới bản ghi hiện tại** không sửa ID. `reload()` yêu cầu GET mới tới **chính C-202**, hiển thị trạng thái `reloading` và có thể giữ C-202 trước đó cho đến khi nhận bản mới.
5. Click **Bỏ chọn** đưa request factory về `undefined`; resource về `idle`, không gửi HTTP cho một ID không tồn tại.
6. Nếu HTTP trả lỗi, template hiển thị `error()` thay vì đọc `value()` một cách vô điều kiện; người dùng có thể bấm **Thử lại cùng ID**.

**Lưu ý về UI:** ví dụ hiển thị nguyên văn `issue.message` để phục vụ học tập. Trong sản phẩm, nên dùng thông báo thân thiện không làm lộ URL/token/thông tin nội bộ; lỗi chi tiết ghi vào hệ thống log phù hợp.

### 8.2. `httpResource` sử dụng cùng một logic “tham số khác” và “reload”

```ts
// Thay bản ghi: URL trong request factory đổi vì selectedId đổi.
component.selectedId.set('C-202');

// Cùng bản ghi, lấy phiên bản mới: request factory vẫn URL C-202.
component.course.reload();
```

Một `httpResource` có thể được tạo bằng request object thay vì string URL:

```ts
import { httpResource } from '@angular/common/http';

readonly course = httpResource<Course>(() => {
  const id = this.selectedId();
  if (!id) return undefined;

  return {
    url: '/api/courses/' + encodeURIComponent(id),
    method: 'GET',
    params: { includeLessons: 'true' }
  };
});
```

Khi ID hoặc các field **thực sự ảnh hưởng request** đổi, Angular có thể khởi động request mới. Không đưa một counter “refresh” vô nghĩa vào URL/params chỉ vì muốn cùng bản ghi được tải lại. Sử dụng `reload()` để giữ ý nghĩa giữa **identity** và **freshness**.

### 8.3. Cảnh báo về mutation

`httpResource` phù hợp cho **đọc dữ liệu**, đặc biệt GET. Không dùng nó như mặc định cho POST/PUT tạo đơn, thanh toán hay những hành động bắt buộc thực hiện một lần. Vì dependency có thể đổi và resource có thể hủy request đang chạy, việc dùng resource để điều khiển mutation có thể làm hành vi ghi khó dự đoán.

Với mutation, ưu tiên phương thức `HttpClient` rõ ràng được gọi từ command/event handler hoặc NgRx Effect, dùng `concatMap`/`exhaustMap`/idempotency tùy nghiệp vụ.

## 9. `rxResource`: giữ cùng semantics khi nguồn là Observable

Khi dự án đã có `HttpClient` hoặc service cung cấp dữ liệu dưới dạng RxJS Observable, `rxResource` là cầu nối. API này nhận `params` reactive nhưng thay `loader` Promise bằng `stream` trả Observable.

### 9.1. Ví dụ một resource dùng `HttpClient` Observable

```ts
import { Component, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { rxResource } from '@angular/core/rxjs-interop';

interface Course {
  id: string;
  title: string;
}

@Component({
  selector: 'app-course-rx-resource',
  standalone: true,
  template: `
    <button (click)="select('C-101')">C-101</button>
    <button (click)="select('C-202')">C-202</button>
    <button (click)="refresh()">Làm mới</button>

    @if (course.hasValue()) {
      <p>{{ course.value().title }}</p>
      @if (course.status() === 'reloading') {
        <small>Đang làm mới...</small>
      }
    } @else if (course.error()) {
      <p role="alert">Không tải được dữ liệu.</p>
    } @else if (course.isLoading()) {
      <p>Đang tải...</p>
    }
  `
})
export class CourseRxResourceComponent {
  private readonly http = inject(HttpClient);
  readonly selectedId = signal<string | undefined>('C-101');

  readonly course = rxResource<Course, string>({
    params: () => this.selectedId(),
    stream: ({ params: id }) =>
      this.http.get<Course>(
        '/api/courses/' + encodeURIComponent(id)
      )
  });

  select(id: string): void {
    this.selectedId.set(id);
  }

  refresh(): void {
    this.course.reload();
  }
}
```

`HttpClient.get` là cold Observable. `rxResource` sở hữu subscription vào Observable trả về từ `stream`; khi params thay đổi, nó hủy subscription hiện tại và đăng ký nguồn mới. Với Angular `HttpClient`, unsubscribe một request pending yêu cầu abort request client. Với reload cùng ID, `rxResource` đăng ký một lượt mới cho **cùng nguồn logic**, không cần thay `selectedId`.

### 9.2. `stream` phải cung cấp một giá trị hoặc error

Đối với nguồn RxJS, cần phân biệt:

```ts
import { EMPTY, of, catchError } from 'rxjs';

// KHÔNG NÊN đối với rxResource:
const incorrectlySilent$ = http.get<Course>('/api/course').pipe(
  catchError(() => EMPTY)
);

// Có thể dùng khi app chấp nhận một giá trị dự phòng rõ nghĩa:
const withFallback$ = http.get<Course | null>('/api/course').pipe(
  catchError(() => of(null))
);
```

Một Observable **complete trước khi phát bất kỳ giá trị nào** là trường hợp không hợp lệ với hợp đồng `rxResource` hiện hành; Angular có thể báo lỗi `NG0991 / RESOURCE_COMPLETED_BEFORE_PRODUCING_VALUE`. Vì vậy `catchError(() => EMPTY)` dễ biến lỗi HTTP thành một nguồn không có kết quả, không làm UI nhận được dữ liệu như bạn mong muốn.

Trong nhiều trường hợp, **đừng catch lỗi chỉ để nuốt nó**. Để error đi tới resource, rồi hiển thị `course.error()` và cung cấp nút `reload()`. Chỉ trả `of(null)` hoặc một giá trị fallback khi **nghiệp vụ định nghĩa rõ đó là dữ liệu hợp lệ**, và kiểu `T` phải bao gồm giá trị fallback.

### 9.3. So sánh ba API

| Cơ chế | Input tác vụ | Đơn vị hủy | Khi chọn |
| --- | --- | --- | --- |
| `resource({params, loader})` | Loader bất đồng bộ thường trả Promise | `AbortSignal` chuyển xuống API tải | API async/fetch tùy biến; cần quản lý dependency qua Signal |
| `rxResource({params, stream})` | Factory trả Observable | Unsubscribe stream; hủy HTTP nếu nguồn hỗ trợ | Đã có service/`HttpClient` RxJS và cần ResourceRef |
| `httpResource(() => request)` | Reactive HTTP request URL/object | Hủy request thông qua HTTP stack Angular | GET dữ liệu thường dùng; muốn trạng thái dưới dạng Signal |
| `http.get(...).pipe(switchMap/...)` | Observable cold + tự quản pipeline | Subscription/operator do bạn tạo | Cần điều phối event phức tạp, retry/polling, nhiều bước |

`resource`, `rxResource` và `httpResource` có **ngôn ngữ trạng thái Resource** tương tự; khác nhau ở nguồn bất đồng bộ và API tạo request. Nếu nhu cầu là đọc bản ghi chi tiết theo Signal ID, `httpResource` thường ngắn gọn. Nếu cần nhiều request nối tiếp, hợp nhất sự kiện, debounce phức tạp hoặc kiểm soát nhiều command, RxJS/NgRx có thể rõ hơn.

## 10. So sánh với RxJS: `switchMap` theo ID và lệnh refresh

Người học RxJS thường thử dùng `selectedId$` để tải dữ liệu:

```ts
const selectedCourse$ = selectedId$.pipe(
  distinctUntilChanged(),
  switchMap(id =>
    http.get<Course>('/api/courses/' + encodeURIComponent(id))
  )
);
```

Pipeline này phản ứng với **ID đổi**. Nếu người dùng muốn tải lại **cùng ID**, `distinctUntilChanged` sẽ ngăn một emission lặp cùng ID đi tiếp. Đó không phải bug; đó là hợp đồng “chỉ tải khi ID thay đổi”.

Muốn có **hai loại command**, cần truyền một sự kiện refresh riêng hoặc trộn các nguồn có chủ đích:

```ts
import {
  BehaviorSubject, Subject, distinctUntilChanged,
  filter, map, merge, of, switchMap
} from 'rxjs';

interface Course {
  id: string;
  title: string;
}

type LoadRequest = {
  id: string;
  cause: 'selection' | 'refresh';
};

class CourseLoadController {
  private readonly selectedId$ =
    new BehaviorSubject<string | undefined>('C-101');
  private readonly refresh$ = new Subject<void>();

  readonly requests$ = merge(
    this.selectedId$.pipe(
      distinctUntilChanged(),
      filter((id): id is string => id !== undefined),
      map((id): LoadRequest => ({ id, cause: 'selection' }))
    ),
    this.refresh$.pipe(
      // Với refresh$, cần một snapshot ID hiện tại
      // thay vì thay thế danh tính record bằng counter.
      switchMap(() =>
        of(this.selectedId$.value).pipe(
          filter((id): id is string => id !== undefined),
          map((id): LoadRequest => ({ id, cause: 'refresh' }))
        )
      )
    )
  );

  select(id: string | undefined): void {
    this.selectedId$.next(id);
  }

  refresh(): void {
    this.refresh$.next();
  }
}
```

Ví dụ controller trên minh họa **cách phân biệt nguyên nhân**. Với ứng dụng thực, cần xử lý cả trường hợp selectedId chuyển về `undefined` để **hủy request cũ**, không chỉ lọc đi sự kiện đó. Một pipeline sản xuất cần phát một state `idle`/lệnh cancel khi ID bị xóa, và có thể dùng `withLatestFrom` với snapshot ID thay cho ví dụ `BehaviorSubject.value`.

### Một pipeline hoàn chỉnh hơn: hủy khi xóa ID, reload theo ID hiện hành

```ts
import {
  BehaviorSubject, Subject, catchError, distinctUntilChanged,
  filter, map, merge, of, switchMap,
  withLatestFrom, startWith
} from 'rxjs';

interface Course {
  id: string;
  title: string;
}

type RequestIntent =
  | { kind: 'selection'; id: string | undefined }
  | { kind: 'refresh'; id: string };

type CourseViewState =
  | { status: 'idle'; id: undefined; course: undefined }
  | { status: 'loading' | 'reloading'; id: string; course?: Course }
  | { status: 'success'; id: string; course: Course }
  | { status: 'error'; id: string; message: string };

const selectedId$ = new BehaviorSubject<string | undefined>('C-101');
const refresh$ = new Subject<void>();

const intents$ = merge(
  selectedId$.pipe(
    distinctUntilChanged(),
    map((id): RequestIntent => ({ kind: 'selection', id }))
  ),
  refresh$.pipe(
    withLatestFrom(selectedId$),
    // Không refresh nếu chưa chọn ID.
    // selectedId === undefined không được dùng làm request.
    filter((pair): pair is [void, string] => pair[1] !== undefined),
    map(([_, id]): RequestIntent => ({ kind: 'refresh', id }))
  )
);

const state$ = intents$.pipe(
  switchMap(intent => {
    if (intent.kind === 'selection' && intent.id === undefined) {
      return of<CourseViewState>({
        status: 'idle',
        id: undefined,
        course: undefined
      });
    }

    const id = intent.id!;
    return http.get<Course>(
      '/api/courses/' + encodeURIComponent(id)
    ).pipe(
      map((course): CourseViewState => ({
        status: 'success', id, course
      })),
      catchError(() => of<CourseViewState>({
        status: 'error',
        id,
        message: 'Không tải được khóa học.'
      })),
      startWith({
        status: intent.kind === 'refresh' ? 'reloading' : 'loading',
        id
      } as CourseViewState)
    );
  })
);
```

Pipeline này phân biệt được **loại request**, **hủy request cũ** và **error**; nó chưa giữ giá trị cũ tự động khi refresh. Muốn có đầy đủ stale-while-revalidate, cần một state reducer/cache giữ **giá trị đã thành công cho cùng ID**, chẳng hạn `scan` với khóa ID, hoặc sử dụng `ResourceRef` — nơi Angular đã cung cấp semantics `reloading`.

**Điểm minh họa:** `switchMap` là cơ chế hủy request cũ với một nguồn event; `reload()` là API mức Resource thể hiện cùng ý định “tải lại dependency hiện tại”. Khi cần concurrency/queue cho nghiệp vụ phức tạp, tự viết pipeline có thể phù hợp. Nhưng đừng tạo hai pipeline tải **cùng một ID** mà không có owner rõ: dễ gửi HTTP hai lần.

## 11. NgRx: đổi entity và yêu cầu refresh là hai action có ngữ nghĩa khác

Khi nhiều màn hình dùng chung một Course Store, NgRx có thể giữ selected ID và dữ liệu entity. Cùng nguyên tắc áp dụng: **chọn entity** khác **refresh entity hiện hành**. Nếu bạn đã dùng Store và Effects để điều phối HTTP, không cần tạo thêm một `httpResource` riêng tại mỗi component cho cùng dữ liệu.

### 11.1. Mô tả nguyên nhân trong action

```ts
import { createAction, props } from '@ngrx/store';

export interface Course {
  id: string;
  title: string;
}

export type LoadCause = 'selection' | 'refresh';

export const courseLoadRequested = createAction(
  '[Course Detail] Load Requested',
  props<{ id: string; cause: LoadCause }>()
);

export const courseLoadSucceeded = createAction(
  '[Course API] Load Succeeded',
  props<{ id: string; course: Course }>()
);

export const courseLoadFailed = createAction(
  '[Course API] Load Failed',
  props<{ id: string; message: string }>()
);
```

Component dispatch:

```ts
// Chọn C-202: kết quả cũ C-101 không còn đại diện cho selection mới.
store.dispatch(courseLoadRequested({
  id: 'C-202',
  cause: 'selection'
}));

// Vẫn C-202, yêu cầu dữ liệu mới nhất.
store.dispatch(courseLoadRequested({
  id: 'C-202',
  cause: 'refresh'
}));
```

Không bắt reducer gọi HTTP hoặc gọi `resource.reload()`. Reducer là phép biến đổi state đồng bộ, thuần; Effect sở hữu request theo action.

### 11.2. Reducer giữ dữ liệu cùng ID khi refresh

```ts
import { createReducer, on } from '@ngrx/store';
import {
  Course, courseLoadRequested,
  courseLoadSucceeded, courseLoadFailed
} from './course.actions';

export interface CourseDetailState {
  selectedId: string | null;
  status: 'idle' | 'loading' | 'reloading' | 'success' | 'error';
  course: Course | null;
  error: string | null;
}

export const initialState: CourseDetailState = {
  selectedId: null,
  status: 'idle',
  course: null,
  error: null
};

export const courseDetailReducer = createReducer(
  initialState,
  on(courseLoadRequested, (state, { id, cause }) => {
    const canKeepOld =
      cause === 'refresh' &&
      state.selectedId === id &&
      state.course?.id === id;

    return {
      ...state,
      selectedId: id,
      status: canKeepOld ? 'reloading' as const : 'loading' as const,
      course: canKeepOld ? state.course : null,
      error: null
    };
  }),
  on(courseLoadSucceeded, (state, { id, course }) =>
    state.selectedId === id
      ? { ...state, status: 'success' as const, course, error: null }
      : state
  ),
  on(courseLoadFailed, (state, { id, message }) =>
    state.selectedId === id
      ? { ...state, status: 'error' as const, error: message }
      : state
  )
);
```

Reducer thể hiện cùng nguyên tắc với Resource:

- Action **selection** đưa dữ liệu của ID trước ra khỏi state hiển thị của ID mới.
- Action **refresh** cho **đúng ID đang lưu** có thể giữ Course hiện tại và đánh dấu `reloading`.
- Thành công cập nhật Course mới; lỗi giữ `error` rõ ràng. Nếu muốn hiển thị “last good data” khi refresh lỗi, UI phải chọn cách trình bày `course` kèm cảnh báo — không suy rằng status error đồng nghĩa course chắc chắn null.
- Khi response chứa ID không còn được chọn, reducer không áp nó lên selection hiện hành. Đó là một lớp bảo vệ bổ sung, nhưng không thay thế cancellation của Effect.

### 11.3. Effect hủy request cũ khi có action mới

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, map, of, switchMap } from 'rxjs';
import {
  Course, courseLoadRequested,
  courseLoadSucceeded, courseLoadFailed
} from './course.actions';

@Injectable()
export class CourseDetailEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly load$ = createEffect(() => this.actions$.pipe(
    ofType(courseLoadRequested),
    switchMap(({ id }) =>
      this.http.get<Course>(
        '/api/courses/' + encodeURIComponent(id)
      ).pipe(
        map(course => courseLoadSucceeded({ id, course })),
        catchError(() => of(courseLoadFailed({
          id,
          message: 'Không tải được khóa học.'
        })))
      )
    )
  ));
}
```

`switchMap` hủy HTTP cũ khi có action load mới; **cả selection mới lẫn refresh cùng ID** đều là command thực sự nên effect có thể gửi request mới. Khác với `resource.reload()`, đoạn NgRx này **không tự từ chối refresh khi đang loading**: mỗi action mới thay request trước. Nếu cần bỏ bấm refresh liên tiếp khi request pending, phải bổ sung chính sách như kiểm state, tách stream, hoặc dùng operator phù hợp.

**Không nhầm lẫn:** Angular `resource` tự cung cấp `loading/reloading` theo API; NgRx chỉ có những trạng thái mà bạn tự định nghĩa trong reducer. Chúng tương tự về kiến trúc, không phải một đối tượng chung.

## 12. Vòng đời, cache và SSR: reload không phải cơ chế vô hiệu hóa toàn hệ thống

### 12.1. Resource có owner

Một resource được tạo trong component thường gắn với vòng đời component/injector; khi owner bị destroy, Angular dọn resource và hủy lượt load đang chờ. Nếu tạo resource trong service `providedIn: 'root'`, owner là root injector; nó **không tự bị hủy khi component từng đọc nó rời màn hình**.

Đặt resource ở phạm vi nhỏ nhất đủ chia sẻ:

| Bài toán | Owner phù hợp | Chính sách làm mới |
| --- | --- | --- |
| Chi tiết một khóa học trong panel độc lập | Component hoặc service provide tại panel | `params` theo ID của panel, `reload()` từ nút Làm mới |
| Nhiều child cùng xem một bản ghi | Service ở host parent | Chia sẻ **một** resource instance |
| Dữ liệu chung qua nhiều route | Feature/root service hoặc NgRx Store | Cache theo ID, action invalidation/refresh rõ ràng |
| Dữ liệu phụ thuộc tài khoản | Owner theo session và khóa phù hợp | Reset khi logout/chuyển tài khoản; không replay qua phiên |

Nếu mỗi child tự tạo một `httpResource` với cùng URL, chúng có thể gửi nhiều HTTP request. **Cùng URL không tự có nghĩa cùng cache resource**. Để chia sẻ, cung cấp cùng instance Resource hoặc quản lý state trong service/store ở owner chung.

### 12.2. Reload không tự xây cache nhiều ID

`course.reload()` chỉ làm mới **dependency hiện tại của resource này**. Nó không tự xóa mọi cache của entity trong các service khác, không phát broadcast tới mọi tab và không bảo đảm dữ liệu trên backend vừa được thay đổi.

Nếu bạn chuyển A → B → A, một resource đơn giản không nên được giả định tự chứa cache vĩnh viễn theo ID A và B. Muốn cache nhiều key, cần thiết kế Map, Query Cache hoặc NgRx entity state có TTL/invalidation thích hợp. Khi reload một ID, hãy quyết định các nơi tiêu thụ ID ấy có cần được thông báo không.

### 12.3. SSR và hydration

Trong SSR, loader có thể chạy trên server và trình duyệt có thể tải lại trong lúc hydration nếu không có cơ chế chuyển dữ liệu. Tài liệu Resource mới có tùy chọn `id` để tái sử dụng kết quả phía server qua `TransferState`; đây là một cơ chế **truyền snapshot từ server sang client**, không phải một cách dùng `reload()`.

**Cảnh báo dữ liệu riêng tư:** snapshot Resource được serialize vào HTML nếu dùng cơ chế caching SSR phù hợp. Không áp dụng `id`/transfer cache một cách vô điều kiện cho thông tin cá nhân, tenant hoặc token, nhất là khi HTML có thể được cache hoặc chia sẻ giữa người dùng. Kiểm tra chính sách ứng dụng, phiên bản và hợp đồng SSR trước khi dùng.

### 12.4. Lỗi và thử lại cùng ID

Sau lỗi, `course.error()` có thông tin để UI hiển thị. `course.value()` ở trạng thái error có thể ném lỗi; vì vậy:

```ts
if (course.hasValue()) {
  console.log(course.value().title);
} else if (course.error()) {
  console.error('Không thể tải:', course.error());
}
```

Khi người dùng bấm “Thử lại” mà vẫn giữ `selectedId`, gọi `reload()` là thao tác đúng nghĩa. Đừng thay ID bằng chuỗi rỗng rồi set lại hoặc dispatch sự kiện “selection changed” giả. Nếu mạng liên tục thất bại, nên có quy tắc retry/backoff và thông báo rõ cho người dùng; không tự retry vô hạn.

## 13. Kiểm thử với `HttpTestingController`: chứng minh số request và trạng thái

Tài liệu Angular về `httpResource` cho phép dùng chung công cụ HTTP testing với `HttpClient`. Trong Angular mới, `TestBed.tick()` thực thi công việc cần thiết để đồng bộ model với view, bao gồm kích hoạt nguồn request resource được lập lịch; sau `flush`, chờ `ApplicationRef.whenStable()` trước khi assert kết quả bất đồng bộ.

**Điểm quan trọng:** không gọi `await fixture.whenStable()` khi vẫn còn một HTTP resource pending mà bạn **chưa flush** và đang cần `expectOne` bắt lấy request. Đó là một nguyên nhân test có thể chờ mãi. Trật tự khuyến nghị:

```text
Tạo component/Signal -> TestBed.tick() -> expectOne(request)
                       -> request.flush(mockData)
                       -> await ApplicationRef.whenStable()
                       -> assert status/value
```

Các test bên dưới dựa trên `CourseDetailComponent` ở mục 8; chúng dùng cấu hình API Angular 22. Với dự án cũ hơn, cần kiểm tra lại `TestBed.tick` và overload `httpResource` tương ứng.

### 13.1. Chuẩn bị TestBed và mock Course

```ts
import { ApplicationRef } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { CourseDetailComponent, Course } from './course-detail.component';

function courseResponse(
  id: string,
  revision: number,
  title = 'Khóa học Angular'
): Course {
  return {
    id,
    title,
    description: 'Nội dung giới thiệu',
    revision
  };
}

function configureCourseTest() {
  TestBed.configureTestingModule({
    imports: [CourseDetailComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });
  const fixture = TestBed.createComponent(CourseDetailComponent);
  const http = TestBed.inject(HttpTestingController);
  TestBed.tick(); // Kích hoạt request từ httpResource.
  return { fixture, http, component: fixture.componentInstance };
}

async function settleResource(): Promise<void> {
  await TestBed.inject(ApplicationRef).whenStable();
}
```

Đây là helper dành cho những test tiếp theo. Nếu tách vào nhiều tệp, import lại helper hoặc đặt chung trong `describe`. Trật tự provider quan trọng: `provideHttpClient()` trước `provideHttpClientTesting()` để backend kiểm thử thay thế backend HTTP thật.

### 13.2. Chọn lại cùng ID không tạo GET, nhưng `reload()` thì có

```ts
it('same ID không tải lại; reload cùng ID tạo GET mới', async () => {
  const { fixture, http, component } = configureCourseTest();

  const first = http.expectOne('/api/courses/C-101');
  expect(first.request.method).toBe('GET');
  first.flush(courseResponse('C-101', 1));
  await settleResource();

  expect(component.course.status()).toBe('resolved');
  expect(component.course.hasValue()).toBeTrue();
  expect(component.course.value()?.revision).toBe(1);

  // Gán cùng primitive ID: không có dependency mới.
  component.selectedId.set('C-101');
  TestBed.tick();
  http.expectNone('/api/courses/C-101');

  // Refresh có chủ đích:
  const accepted = component.course.reload();
  expect(accepted).toBeTrue();

  TestBed.tick(); // Request mới bắt đầu trước khi assert reloading.
  const refresh = http.expectOne('/api/courses/C-101');
  expect(component.course.status()).toBe('reloading');
  expect(component.course.hasValue()).toBeTrue();
  expect(component.course.value()?.revision).toBe(1);

  refresh.flush(courseResponse('C-101', 2));
  await settleResource();

  expect(component.course.status()).toBe('resolved');
  expect(component.course.value()?.revision).toBe(2);

  fixture.destroy();
  http.verify();
});
```

Test này không chỉ nhìn UI: nó chứng minh **một request đầu**, **không có request khi set lại ID**, và **một request mới khi gọi reload**. Nó còn kiểm tra dữ liệu phiên bản 1 có thể hiển thị khi đang tải phiên bản 2, tức UX refresh cùng bản ghi.

### 13.3. Đổi ID trong lúc HTTP đang chạy phải hủy request cũ

```ts
it('đổi ID hủy request pending và không dùng dữ liệu ID cũ', async () => {
  const { fixture, http, component } = configureCourseTest();

  const requestA = http.expectOne('/api/courses/C-101');
  expect(requestA.cancelled).toBeFalse();

  component.select('C-202');
  TestBed.tick();

  expect(requestA.cancelled).toBeTrue();
  expect(component.course.status()).toBe('loading');
  expect(component.course.hasValue()).toBeFalse();

  const requestB = http.expectOne('/api/courses/C-202');
  requestB.flush(courseResponse('C-202', 1, 'NgRx nhập môn'));
  await settleResource();

  expect(component.course.status()).toBe('resolved');
  expect(component.course.value()?.id).toBe('C-202');
  expect(component.course.value()?.title).toBe('NgRx nhập môn');

  fixture.destroy();
  http.verify({ ignoreCancelled: true });
});
```

**Điều được chứng minh:** `requestA.cancelled` là tín hiệu request đã bị hủy ở Angular HTTP testing, không chỉ là kết quả cũ bị ẩn ở template. Sau đó chỉ dữ liệu của C-202 đi vào resource đã resolved. Hủy phía client không đồng nghĩa máy chủ chắc chắn chưa xử lý request A.

### 13.4. Bỏ chọn chuyển `idle` và không thể reload một dependency rỗng

```ts
it('bỏ chọn ID đưa resource về idle, không tạo GET', async () => {
  const { fixture, http, component } = configureCourseTest();

  const initial = http.expectOne('/api/courses/C-101');
  initial.flush(courseResponse('C-101', 1));
  await settleResource();

  component.clearSelection();
  TestBed.tick();

  expect(component.course.status()).toBe('idle');
  expect(component.course.hasValue()).toBeFalse();
  expect(component.course.reload()).toBeFalse();
  http.expectNone(req => req.method === 'GET');

  fixture.destroy();
  http.verify();
});
```

Test làm rõ `params === undefined` khác `params === { id: undefined }`. Resource không nên gửi GET cho một ID không còn được chọn, kể cả khi người dùng nhấn Làm mới trong trạng thái idle.

### 13.5. Lỗi HTTP không phải danh sách rỗng; reload thử lại cùng ID

```ts
it('lỗi rồi retry cùng ID bằng reload', async () => {
  const { fixture, http, component } = configureCourseTest();

  const first = http.expectOne('/api/courses/C-101');
  first.flush({ message: 'Unavailable' }, {
    status: 503,
    statusText: 'Service Unavailable'
  });
  await settleResource();

  expect(component.course.status()).toBe('error');
  expect(component.course.hasValue()).toBeFalse();
  expect(component.course.error()).toBeDefined();
  // Không đọc component.course.value() vô điều kiện khi error.

  expect(component.course.reload()).toBeTrue();
  TestBed.tick();
  const retry = http.expectOne('/api/courses/C-101');
  retry.flush(courseResponse('C-101', 2));
  await settleResource();

  expect(component.course.status()).toBe('resolved');
  expect(component.course.value()?.id).toBe('C-101');
  expect(component.course.value()?.revision).toBe(2);

  fixture.destroy();
  http.verify();
});
```

Với request lỗi, trạng thái `error` mang ý nghĩa khác với một response hợp lệ có data rỗng. Gọi `reload()` là cách thể hiện **thử lại cùng record**, không cần gây một thay đổi ID giả.

### 13.6. Không phải mọi lần bấm reload đều được nhận

```ts
it('reload khi lần load đầu đang pending không phải GET thứ hai', async () => {
  const { fixture, http, component } = configureCourseTest();
  const pending = http.expectOne('/api/courses/C-101');

  const accepted = component.course.reload();
  // Theo contract hiện hành, reload khi đang loading có thể bị từ chối.
  expect(accepted).toBeFalse();

  TestBed.tick();
  http.expectNone('/api/courses/C-101');

  pending.flush(courseResponse('C-101', 1));
  await settleResource();
  fixture.destroy();
  http.verify();
});
```

**Điểm cần kiểm tra theo version:** giá trị boolean và việc gộp/từ chối reload có thể phụ thuộc API/resource state của bản Angular đang dùng. Bài dùng hợp đồng tài liệu Angular 22; không viết test yêu cầu “mỗi click reload phải tạo một GET” khi request vẫn đang loading. Nếu người dùng bắt buộc muốn cập nhật **sau** khi lần hiện tại kết thúc, hãy thiết kế queue hoặc biến trạng thái pending-refresh riêng.

## 14. Kiểm thử luồng ý định bằng marble test: cùng ID vẫn có thể refresh

`TestScheduler` của RxJS không trực tiếp thay `TestBed` khi test `ResourceRef`. Tuy nhiên, nó rất hữu ích để kiểm tra **luồng intent** khi ứng dụng dùng RxJS/NgRx thay Resource hoặc cần chuyển event thành action có `cause` rõ ràng.

Giả sử các sự kiện:

- Frame 1: chọn C-101.
- Frame 3: yêu cầu refresh **C-101**.
- Frame 6: chọn C-202.
- Frame 10: yêu cầu refresh **C-202**.

```ts
import { map, merge, startWith, withLatestFrom } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('phân biệt lựa chọn mới và refresh cùng ID', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, expectObservable }) => {
    const selected$ = hot('-a----b-----|', {
      a: 'C-101',
      b: 'C-202'
    });
    const refresh$ = hot('---r------r-|', { r: true });

    const intents$ = merge(
      selected$.pipe(
        map(id => 'select:' + id)
      ),
      refresh$.pipe(
        withLatestFrom(selected$.pipe(startWith('C-000'))),
        map(([_, id]) => 'refresh:' + id)
      )
    );

    expectObservable(intents$).toBe('-a-b--c---d-|', {
      a: 'select:C-101',
      b: 'refresh:C-101',
      c: 'select:C-202',
      d: 'refresh:C-202'
    });
  });
});
```

Test xác minh **hai sự kiện refresh xuất hiện dù ID không thay đổi tại hai frame đó**. Trong Resource API, điều này tương ứng với việc **gọi `reload()`** thay vì cố tạo một emission “selected ID mới” để refresh.

Khi test pipeline HTTP thật, dùng `HttpTestingController` như mục 13 để xác nhận request có được gửi, request cũ có bị hủy và kết quả có được áp đúng ID. Một marble test chỉ kiểm giá trị event **không chứng minh đã xảy ra hủy network**.

## 15. Checklist chẩn đoán các hành vi sai

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/sửa |
| --- | --- | --- |
| Bấm chọn lại C-101 nhưng không thấy GET mới | `selectedId.set('C-101')` không tạo giá trị khác | Dùng `resource.reload()` để refresh cùng ID |
| Bấm Làm mới mà UI mất toàn bộ chi tiết cũ | Tăng counter trong `params`, tạo dependency khác | Gọi `reload()`, xử lý `reloading` và giữ giá trị trước |
| Đổi từ C-101 sang C-202 vẫn hiện thông tin C-101 như dữ liệu C-202 | Dùng stale value không gắn identity hoặc cache sai key | Không render dữ liệu cũ như bản ghi mới; kiểm `value.id` |
| `reload()` trả false | Resource idle, đang loading hoặc reload không được hỗ trợ/cần thiết | Kiểm `status()`, `params` và version; disable nút đúng lúc |
| Assert `status === 'reloading'` ngay tại dòng gọi `reload()` thất bại | Backend load chưa thực sự được khởi động | Đồng bộ Angular/đợi request bắt đầu trước khi assert |
| `course.value()` ném lỗi sau HTTP 503 | Đọc value vô điều kiện trong `error` | Dùng `hasValue()` hoặc `error()` guard |
| `params: () => ({ id: undefined })` vẫn gọi loader | Params là **object đã định nghĩa** | Trả chính `undefined` nếu muốn resource `idle` |
| Đổi một Signal giao diện không liên quan vẫn gọi API | Signal đó bị đọc trong `params` hoặc tạo object không cần thiết | Chỉ đọc dependency nghiệp vụ, ổn định params |
| GET cũ đến sau ghi đè kết quả mới | Tự quản Promise/subscribe không hủy/khóa ID | Dùng Resource với `AbortSignal`, `rxResource` hoặc `switchMap` |
| Abort đã phát nhưng request vẫn tốn CPU/mạng | API async gốc không hợp tác `AbortSignal` | Truyền signal xuống API có hỗ trợ hủy |
| Một lỗi HTTP khiến UI chỉ hiện spinner | Lỗi bị nuốt thành `EMPTY` hoặc thiếu error state | Hiển thị `error()`; `rxResource` không được stream complete rỗng |
| Nhiều component tạo GET cho cùng một ID | Mỗi component tạo resource instance riêng | Chia sẻ resource/service/store ở owner chung nếu cần |
| Reload C-101 ở một component, component khác vẫn dùng bản cũ | Hai instance/cache độc lập | Có chính sách invalidation/broadcast hoặc một owner dữ liệu chung |
| Root resource còn hoạt động sau khi rời màn hình | Owner của resource là root service | Đưa state xuống scope phù hợp hoặc thiết kế start/stop |
| Sau logout vẫn hiện dữ liệu người dùng trước | Cache không gắn session, không reset | Xóa cache/state và hủy tác vụ theo phiên |
| Nhầm `reload()` với mutation POST | Resource dành cho tác vụ đọc; reload có thể lặp/hủy | Dùng command `HttpClient`/NgRx Effects với idempotency phía server |
| Test `whenStable` bị treo trước `expectOne` | HTTP còn pending chưa được flush | `TestBed.tick()` → `expectOne` → `flush` → `whenStable` |
| Test chỉ đếm event mà không đo request | Không kiểm chứng subscription/abort thật | Dùng `HttpTestingController` và assert `cancelled` |

### Trước khi báo lỗi resource, kiểm tra năm điều

1. **Tham số thực hiện request là gì?** ID, locale, tenant và các filter có thật sự thuộc identity không?
2. **Sự kiện người dùng là chọn bản ghi hay làm mới bản ghi?** Đổi Signal ID hay gọi `reload()`?
3. **Resource đang có trạng thái nào?** `idle`, `loading`, `reloading`, `resolved`, `error` hay `local`?
4. **Ai sở hữu resource và subscription?** Component, parent service, root hay store?
5. **Kiểm thử chứng minh điều gì?** Có GET mới, có abort request cũ, có giữ giá trị đúng ID hay chỉ thấy một dòng log?

## 16. Bài tập thực hành

### Bài 1 — Chọn thao tác đúng cho từng tình huống

Ban đầu `selectedId = 'C-101'` và resource đã resolved. Với mỗi tình huống, hãy chọn giữa `selectedId.set(...)`, `course.reload()` hoặc không làm gì:

1. Người dùng chọn C-202.
2. Người dùng vẫn ở C-101 và bấm “Làm mới”.
3. Người dùng click lại C-101 nhưng sản phẩm yêu cầu refresh dữ liệu.
4. Người dùng bỏ chọn mọi khóa học.
5. Một widget chỉ thay màu nền từ sáng sang tối, không ảnh hưởng dữ liệu khóa học.

Giải thích vì sao không nên tăng `reloadCounter` bên trong object `params` nếu muốn giữ `reloading`.

### Bài 2 — Dự đoán trạng thái

Resource đã resolved cho C-101 revision 4. Sau đó:

1. Gọi `reload()`, HTTP mới chưa xong.
2. HTTP reload thành công với revision 5.
3. Đổi ID sang C-202, HTTP mới chưa xong.
4. HTTP C-202 lỗi 503.
5. Người dùng bấm “Thử lại”, vẫn chọn C-202.

Hãy viết chuỗi `status()` dự kiến và nêu khi nào `value()` được phép đọc.

### Bài 3 — Sửa tham số sai

```ts
const selectedId = signal<string | undefined>(undefined);

const course = resource({
  params: () => ({ id: selectedId() }),
  loader: ({ params }) => fetchCourse(params.id)
});
```

Vì sao loader có thể nhận `undefined` khi người dùng chưa chọn? Sửa `params` để resource thực sự `idle` khi không có ID, và giải thích lựa chọn type an toàn.

### Bài 4 — Chọn cách hủy HTTP

Người dùng chọn C-101, request A pending. Họ chọn C-202 trước khi A về. Cho hai implementation:

- Resource dùng `fetch` với `{ signal: abortSignal }`.
- Resource loader trả về một Promise đã được khởi động từ trước và không hỗ trợ hủy.

Trong trường hợp nào request gốc được yêu cầu abort? Trường hợp nào chỉ bỏ kết quả lỗi thời nhưng công việc gốc có thể tiếp tục? Thiết kế một test `HttpTestingController` để chứng minh hành vi hủy của `httpResource`.

### Bài 5 — UI phân biệt `loading` và `reloading`

Cho màn hình chi tiết:

```html
@if (course.isLoading()) {
  <p>Đang tải...</p>
} @else if (course.hasValue()) {
  <h2>{{ course.value().title }}</h2>
}
```

Vì sao template này che mất giá trị cũ khi resource đang `reloading`? Viết lại để vừa giữ chi tiết cũ vừa hiển thị một thông báo đang làm mới, nhưng không đọc `value()` trong error.

### Bài 6 — Tìm lỗi cache và identity

Trang danh sách có hai panel chi tiết, A đang xem C-101 và B cũng đang xem C-101. Mỗi panel tạo `httpResource` riêng. B bấm “Làm mới”; A có tự cập nhật không? Có thể có bao nhiêu GET tới cùng endpoint? Đề xuất scope/service hoặc NgRx Store để dùng một nguồn trạng thái chung khi thật sự cần chia sẻ.

### Bài 7 — Resource với RxJS

Một `rxResource` dùng:

```ts
stream: ({ params }) =>
  http.get<Course>('/api/courses/' + params).pipe(
    catchError(() => EMPTY)
  )
```

Nếu HTTP thất bại, chuyện gì xảy ra với hợp đồng stream? Sửa để UI nhận trạng thái lỗi qua Resource, hoặc trả một fallback hợp lệ có type rõ ràng.

### Bài 8 — NgRx và cause

Viết action `courseLoadRequested` có `id` và `cause: 'selection' | 'refresh'`. Reducer làm gì với `course` cũ trong hai trường hợp? Effect nên dùng toán tử nào nếu chỉ muốn request của action mới nhất có thể cập nhật detail? Nếu cần xử lý **mọi** lệnh ghi theo thứ tự, có nên tái sử dụng chính operator đó không?

### Bài 9 — Thiết kế test chuẩn

Viết test Angular 22 cho luồng:

```text
selectedId=C-101 -> HTTP A resolved revision=1
selectedId.set('C-101') -> không có HTTP mới
resource.reload() -> HTTP B cùng URL C-101
trong khi HTTP B pending -> status=reloading, value revision=1
HTTP B resolved revision=2 -> status=resolved, value revision=2
```

Nêu thứ tự `TestBed.tick()`, `expectOne`, `flush`, `whenStable` để tránh test bị treo.

### Bài 10 — Giá trị mới nhất và dữ liệu phiên

Một root service cache resource cho `/api/account` theo người dùng đăng nhập. Sau khi user A logout và user B login, nếu service vẫn giữ snapshot A và gọi `reload()`, có rủi ro gì? Hãy đưa ra cơ chế reset/đổi khóa theo session và cân nhắc SSR TransferState.

## 17. Đáp án gợi ý và giải thích

1. **Bài 1:** Chọn C-202 → `selectedId.set('C-202')`; làm mới C-101 → `reload()`; bấm lại C-101 mà muốn refresh → `reload()`; bỏ chọn → `selectedId.set(undefined)`; đổi màu nền không liên quan → không thay params/resource. Counter trong `params` giả lập dependency mới nên có thể khiến `loading` thay vì `reloading`.
2. **Bài 2:** `resolved(C-101 rev4) → reloading(C-101 rev4 vẫn hiển thị) → resolved(rev5) → loading(C-202, không dùng giá trị C-101) → error → reloading` khi yêu cầu retry cùng ID được chấp nhận và request thực sự bắt đầu. Trong lần retry sau error, **không mặc định còn giá trị cũ hợp lệ**; đọc `value()` chỉ khi `hasValue()` cho phép, và trong `error` thì dùng `error()`. Khi request retry thành công, status trở về `resolved`.
3. **Bài 3:** `{id: undefined}` là object đã được định nghĩa. Trả `params: () => selectedId()` rồi dùng `loader: ({params: id}) => fetchCourse(id)` với kiểu params `string`, hoặc trả `selectedId() ? {id: selectedId()!} : undefined` khi cần object, tránh non-null assertion bằng cách lưu ID vào biến.
4. **Bài 4:** `fetch` nhận `abortSignal` có thể bị abort client khi params đổi; Promise không hợp tác vẫn chạy dù kết quả cũ bị loại. Với `httpResource`, dùng `TestBed.tick()` để bắt request A, đổi ID, `TestBed.tick()` rồi assert `requestA.cancelled === true`.
5. **Bài 5:** `isLoading()` true cho cả load và reload, nên nhánh đầu che nội dung cũ. Kiểm `hasValue()` **trước**, render `value()` có guard, rồi hiện nhãn nếu `status() === 'reloading'`; sau đó mới hiển thị `error()`, `loading`, `idle`.
6. **Bài 6:** Hai resource instance thường độc lập; reload B không tự làm A refresh, có thể có hai GET nếu cả hai khởi tạo hoặc refresh riêng. Nếu cần cùng state, đặt resource tại parent/facade được chia sẻ hoặc dùng Store với invalidation thống nhất.
7. **Bài 7:** `catchError(() => EMPTY)` làm stream complete không có giá trị; `rxResource` có thể báo `NG0991`. Bỏ catch để lỗi trở thành `resource.error()`, hoặc `catchError(() => of<Course | null>(null))` với type Resource gồm `null` và UI biết đó là fallback.
8. **Bài 8:** Selection thay identity, không dùng course cũ cho ID mới; refresh cùng ID có thể giữ course cũ và đánh dấu reloading. `switchMap` phù hợp cho GET newest-wins; lệnh ghi phải xử lý đủ có thể cần `concatMap` hoặc chiến lược khác và bảo đảm idempotency.
9. **Bài 9:** `TestBed.tick()` để kích hoạt request resource, `expectOne` để bắt request, `flush` để trả dữ liệu, `await ApplicationRef.whenStable()` để assert sau propagation. Đối với reload, assert giá trị cũ trong lúc pending, rồi flush revision mới.
10. **Bài 10:** Rủi ro lộ dữ liệu A cho B khi cache không phân biệt session. Thay params theo khóa session/user, hủy task A, reset state/cache khi logout và không serialize dữ liệu nhạy cảm vào HTML chia sẻ; `reload()` một mình không giải quyết phân vùng identity.

## 18. Ghi nhớ

**Chọn bản ghi khác thì đổi `params`; làm mới bản ghi đang chọn thì gọi `reload()`.** Hai thao tác có thể cùng gửi một HTTP GET, nhưng mang nghĩa khác nhau đối với trạng thái UI và dữ liệu cũ:

- `params` thay đổi → dependency khác → `loading`, không gán kết quả ID cũ cho ID mới, hủy request cũ nếu còn chạy.
- `reload()` → cùng dependency → `reloading` khi lượt tải được bắt đầu, có thể giữ dữ liệu đã tải, rồi cập nhật phiên bản mới.
- Set lại cùng primitive ID → mặc định **không phải** một lệnh refresh.
- `hasValue()`/`error()` bảo vệ việc đọc `value()`; `isLoading()` tự nó không phân biệt hai nguyên nhân tải.
- `reload()` trả boolean về **khả năng chấp nhận yêu cầu**, không phải Promise kết quả, và có thể không khởi động GET thứ hai khi đang loading.

Trong Angular, chọn `resource` cho loader Promise có `AbortSignal`, `rxResource` khi nguồn là Observable, `httpResource` khi muốn một HTTP GET gắn trực tiếp với Signal request. Nếu đã dùng NgRx, biểu diễn hai nguyên nhân bằng action và reducer/effect thay vì để nhiều cơ chế cùng tải một nguồn.

**Kiểm thử cuối cùng phải chứng minh cả identity lẫn freshness:** khi ID đổi, request cũ bị hủy và giá trị mới đúng ID; khi reload cùng ID, có request mới và dữ liệu trước vẫn hiển thị theo chính sách; khi ID không đổi mà chỉ set lại, không có request không cần thiết.

## Tài liệu tham khảo

- [Angular — Async reactivity with resources](https://angular.dev/guide/signals/resource): `params`, `loader`, `abortSignal`, `reload`, trạng thái và SSR.
- [Angular — ResourceRef](https://angular.dev/api/core/ResourceRef): `reload(): boolean`, `destroy()`, `value` và `hasValue`.
- [Angular — ResourceStatus](https://angular.dev/api/core/ResourceStatus): `idle`, `loading`, `reloading`, `resolved`, `error`, `local`.
- [Angular — resource](https://angular.dev/api/core/resource): overload và hợp đồng read/cancellation của resource.
- [Angular — Reactive data fetching with httpResource](https://angular.dev/guide/http/http-resource): HTTP reactive, reload và ví dụ testing.
- [Angular — httpResource API](https://angular.dev/api/common/http/httpResource): API HTTP dùng Resource.
- [Angular — RxJS interop / rxResource](https://angular.dev/ecosystem/rxjs-interop): `rxResource` và Observable loader.
- [Angular — RxResourceOptions](https://angular.dev/api/core/rxjs-interop/RxResourceOptions): điều kiện stream phải phát giá trị hoặc error trước khi complete.
- [Angular — HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController`, `expectOne`, `flush` và `cancelled`.
- [Angular — TestBed](https://angular.dev/api/core/testing/TestBed): `TestBed.tick()` và synchronization.
- [Angular 20 — Resources](https://v20.angular.dev/guide/signals/resource): tham khảo khác biệt phiên bản, nơi `resource` vẫn được mô tả là experimental.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): hủy request cũ khi input mới đến.
- [RxJS — Marble testing](https://rxjs.dev/guide/testing/marble-testing): kiểm thử luồng action/intent theo thời gian ảo.
- [NgRx — Effects](https://ngrx.io/guide/effects): xử lý các command chọn bản ghi/làm mới trong Store.





