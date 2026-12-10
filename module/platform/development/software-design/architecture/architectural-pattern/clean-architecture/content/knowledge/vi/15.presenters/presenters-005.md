# Biểu diễn thành công, lỗi và kết quả rỗng nhất quán cho người sử dụng

## 1. Presenter giải quyết vấn đề gì?

Học viên mở trang **Tiến độ học tập** của một khóa học. Dữ liệu trả về từ use case có thể cho biết học viên đã hoàn thành 4 trong 8 bài, hoặc chưa hoàn thành bài nào. Đôi khi mã khóa không tồn tại; đôi khi học viên không có quyền xem; đôi khi dịch vụ tiến độ đang tạm thời mất kết nối.

Nếu controller hay UI tự quyết định cách diễn giải từng kết quả, hệ thống dễ xuất hiện những thông báo mâu thuẫn:

- Trang web hiển thị “Chưa có tiến độ” khi database timeout, trong khi ứng dụng di động hiển thị “Đã có lỗi”.
- Một API trả 404 cho khóa không tồn tại nhưng một kênh khác lại trả danh sách trống.
- Thành công với không phần tử bị biểu diễn là lỗi “Không tìm thấy dữ liệu”.
- Một tác vụ đang chờ phát hành chứng chỉ bị thông báo là “Chứng chỉ đã sẵn sàng”.
- Lỗi nội bộ bị đưa nguyên stack trace hoặc thông điệp SQL lên màn hình.

Trong Clean Architecture, **presenter** là một interface adapter có trách nhiệm chuyển **kết quả của use case** thành **view model/biểu diễn dễ hiểu cho một kênh người dùng**. Presenter thống nhất cấu trúc, từ ngữ, định dạng, trạng thái và hành động phù hợp; nó **không quyết định thay** domain hoặc use case xem một học viên có được ghi danh, đạt chứng chỉ hay không.

> **Nguyên tắc:** Use case nói *điều gì đã xảy ra theo nghiệp vụ*; presenter nói *người dùng cần nhìn thấy điều đó như thế nào*. Trạng thái rỗng hợp lệ không phải lỗi, còn lỗi truy xuất không được giả làm trạng thái rỗng.

### 1.1. Bài học này thuộc ranh giới nào?

Module Clean Architecture tách chính sách khỏi giao diện, database và framework theo **Dependency Rule**. Trong chương **Presenter**, điểm cần làm chủ là:

1. Xác định **output model** do use case cung cấp, không ràng buộc vào HTTP, HTML hoặc component framework.
2. Thiết kế **view model** đủ rõ cho thành công, kết quả rỗng, không tìm thấy, từ chối truy cập và lỗi kỹ thuật.
3. Tách **mapping/trình bày** khỏi **quy tắc nghiệp vụ và điều phối**.
4. Quy định cách dùng nhãn, bản địa hóa, trạng thái loading/pending, thông báo và hành động tiếp theo.
5. Kiểm thử presenter độc lập bằng input model cố định; kiểm thử riêng controller và renderer.

Presenter có thể là một class, một hàm thuần túy hoặc một implementation của output boundary. **Không phải mỗi trang đều cần một class Presenter**; điều quyết định là ranh giới trách nhiệm rõ ràng và phép trình bày có thể thay mà không sửa domain.

## 2. Phân biệt dữ liệu, kết quả nghiệp vụ và trạng thái hiển thị

Ba loại dữ liệu thường bị trộn:

| Mức | Ví dụ | Chủ sở hữu |
| --- | --- | --- |
| **Domain/application facts** | Khóa có 8 bài, học viên hoàn thành 4 bài, lượt ghi danh thuộc học viên nào | Domain/use case; truy xuất qua port |
| **Use-case output** | `FOUND` với danh sách bài đã xong; `NOT_FOUND`; `FORBIDDEN` | Application |
| **View model** | Tiêu đề “Tiến độ của bạn”, “Đã hoàn thành 4/8 bài”, danh sách dòng hiển thị hoặc empty state | Presenter ở interface adapters |
| **Transport/component** | HTTP 200/404, JSON field, HTML component, icon, CSS class, ARIA attributes | Controller/serializer/UI renderer |

Use case có thể trả một kết quả đủ để presenter phân biệt tình huống nhưng không nhất thiết kèm câu tiếng Việt hoặc status HTTP.

### 2.1. Đừng dùng một `null` cho mọi trường hợp

Hãy xét các kết quả tưởng giống nhau:

| Tình huống | Ý nghĩa đúng | Cách biểu diễn thường phù hợp |
| --- | --- | --- |
| Lượt học tồn tại, chưa hoàn thành bài nào | **Thành công, nhưng nội dung danh sách rỗng** | Empty state có ngữ cảnh và hướng bắt đầu học |
| Mã lượt học không tồn tại | **Không tìm thấy resource** | Thông báo không tìm thấy, có thể cho quay về danh sách |
| Resource tồn tại nhưng caller không có quyền xem | **Truy cập bị từ chối** | Thông báo quyền truy cập an toàn; có thể che sự tồn tại |
| Database hoặc API tiến độ timeout | **Chưa lấy được dữ liệu** | Error state, thử lại khi phù hợp; không tuyên bố rỗng |
| Yêu cầu đã ghi nhận nhưng tác vụ chưa xong | **Đang xử lý nghiệp vụ bất đồng bộ** | Pending state với mã theo dõi/trạng thái thật, không báo đã hoàn tất |
| UI chưa gọi xong API | **Đang tải giao diện** | Loading/skeleton/progress indicator; chưa phải kết quả ứng dụng |

Một danh sách rỗng là **giá trị hợp lệ** nếu use case xác nhận resource tồn tại và truy vấn hoàn tất. Nó không tương đương với lỗi `NOT_FOUND` hay `UNAVAILABLE`.

### 2.2. Các nhóm lỗi phải được phân biệt từ nguồn

- **Từ chối nghiệp vụ dự kiến:** đăng ký đóng, không đủ điều kiện, vượt giới hạn; use case nêu rõ lý do hoặc mã kết quả phù hợp.
- **Không tìm thấy/không có quyền:** phụ thuộc chính sách ẩn resource và ranh giới bảo mật; presenter không tự suy ra quyền.
- **Lỗi kỹ thuật tạm thời:** timeout, API lỗi, kho dữ liệu không khả dụng; báo chính xác là chưa thể tải/hoàn thành.
- **Lỗi dữ liệu hoặc lỗi lập trình:** schema hỏng, vi phạm invariant, exception bất ngờ; không hiển thị stack trace; phải có telemetry và xử lý tập trung.

Presenter chỉ được chuyển đổi **những loại kết quả được phía application/adapter xác định**. Nó không nên bắt một exception bất kỳ, suy đoán “học viên không có tiến độ” và trả empty state.

## 3. Hai cách bố trí presenter vẫn giữ Dependency Rule

### 3.1. Cách A — Use case trả result; presenter chuyển result sang view model

```mermaid
flowchart LR
    USER["Người dùng"] --> HTTP["HTTP controller"]
    HTTP --> INPUT["Input port<br/>ViewLearningProgress"]
    UC["Use-case interactor"] --> INPUT
    UC --> DOMAIN["Domain model / policy"]
    UC --> READER["Output port<br/>ProgressReader"]
    DB["SQL/API adapter"] --> READER
    HTTP --> PRES["ProgressPresenter"]
    PRES --> VM["ProgressViewModel"]
    VM --> UI["UI renderer / JSON"]
    ROOT["Composition root"] --> HTTP
    ROOT --> UC
    ROOT --> DB
    ROOT --> PRES
```

Sơ đồ biểu diễn **hướng phụ thuộc mã nguồn**. Controller gọi use case qua input port, nhận result, gọi presenter để xây view model, rồi HTTP/UI adapter biểu diễn nó. Presenter import kiểu kết quả của application; application **không import presenter, framework UI hoặc HTTP DTO**.

Đây là cách dùng thuận tiện khi use case trả `Promise<Result>`, có nhiều UI adapter hoặc khi presenter là một hàm mapping đơn giản.

### 3.2. Cách B — Use case gọi output boundary do application định nghĩa

Một biến thể trong Clean Architecture khai báo **output boundary** ở application để interactor chuyển result đến presenter:

```ts
// progress/application/ports/progress-output-boundary.ts
import { type ViewProgressResult } from "../view-progress";

export interface ProgressOutputBoundary {
  present(result: ViewProgressResult): Promise<void> | void;
}

// Presenter ở interface adapters IMPLEMENTS boundary này.
// Use case phụ thuộc vào interface phía application,
// không import class Presenter hay React component.
```

Ở cách B, interactor được inject một output boundary, gọi `present(result)` và presenter ngoài tạo view model. Nó phù hợp khi muốn interactor độc lập hoàn toàn khỏi cơ chế trả output, hoặc theo mô hình controller–interactor–presenter của dự án.

**Không cần dùng cả hai chỉ để đủ mẫu kiến trúc.** Nếu đồng thời return result và gọi presenter nhưng hai nguồn output có thể bất đồng, thiết kế khó theo dõi. Bài này dùng **cách A** cho ví dụ chạy xuyên suốt và chỉ ra cách chuyển sang B khi thật sự có nhu cầu.

### 3.3. Presenter và outbound gateway port không đồng nghĩa

Tài liệu Clean Architecture có thể dùng “output port/boundary” để chỉ presenter interface; trong Ports and Adapters, “output port” còn chỉ repository hoặc external API gateway. Hãy gọi rõ `ProgressOutputBoundary` (presenter) và `ProgressReader` (gateway). Một bên trình bày, một bên cung cấp dữ liệu.

## 4. Tình huống xuyên suốt: trình bày tiến độ khóa học

Giả định người học truy cập một URL của **lượt ghi danh thuộc chính mình**, ví dụ trang tiến độ khóa Clean Architecture. Chính sách được xác nhận cho bài học:

1. Chỉ người đã xác thực được yêu cầu xem tiến độ của bản thân.
2. Use case phân biệt lượt ghi danh có tồn tại, thuộc học viên khác hoặc truy xuất thành công.
3. Kết quả thành công gồm tiêu đề khóa, tổng số học phần bắt buộc và danh sách học phần đã hoàn thành.
4. Danh sách bài hoàn thành rỗng vẫn là **một kết quả thành công** nếu lượt ghi danh tồn tại.
5. Có thể chọn cách che sự tồn tại của lượt học khi không có quyền; presenter không tự thay quyết định bảo mật.
6. Nếu nguồn dữ liệu không khả dụng, ứng dụng không được trả thành công với danh sách giả.
7. Giờ hoàn thành lưu dưới dạng ISO timestamp; presenter định dạng theo locale và múi giờ của giao diện.

Không bàn tới điểm thi, xếp hạng hay việc cấp chứng chỉ. Nếu sản phẩm cần các chính sách đó, domain và output của use case phải được mở rộng dựa trên yêu cầu thật, không bịa vào presenter.

### 4.1. Input port và result kiểu ứng dụng

```ts
// progress/application/view-progress.ts
export type ViewProgressCommand = Readonly<{
  enrollmentId: string;
  authenticatedLearnerId: string;
}>;

export type CompletedLesson = Readonly<{
  lessonId: string;
  title: string;
  completedAtIso: string; // UTC ISO 8601 theo contract application
}>;

export type ProgressSnapshot = Readonly<{
  enrollmentId: string;
  courseId: string;
  courseTitle: string;
  requiredLessonCount: number;
  completedLessons: readonly CompletedLesson[];
}>;

export type ViewProgressResult =
  | Readonly<{ kind: "FOUND"; progress: ProgressSnapshot }>
  | Readonly<{ kind: "NOT_FOUND" }>
  | Readonly<{ kind: "FORBIDDEN" }>;

export interface ViewLearningProgress {
  execute(command: ViewProgressCommand): Promise<ViewProgressResult>;
}

export class ProgressReadUnavailableError extends Error {
  constructor() {
    super("Learning progress source temporarily unavailable");
  }
}
```

Use case không trả tiếng Việt cố định, màu của badge, tên CSS class hoặc HTTP status. Nó trả dữ liệu có nghĩa và một union kết quả. Thời điểm `completedAtIso` phải đã hợp lệ theo hợp đồng của application; repository adapter có nhiệm vụ phát hiện dữ liệu sai schema, thay vì để presenter đoán ngày.

**Lưu ý về quyền riêng tư:** `FORBIDDEN` chỉ là một kết quả nội bộ. Nếu hệ thống muốn không tiết lộ sự tồn tại của lượt ghi danh, adapter/application có thể quy định trả `NOT_FOUND` cho caller không sở hữu. Presenter cần theo chính sách đã được quyết định, không tự trả thêm tên khóa hoặc thông tin về chủ sở hữu cho một kết quả bị từ chối.

### 4.2. Ví dụ use case làm rõ nguồn của kết quả

```ts
// progress/application/view-progress-interactor.ts
import {
  type ViewLearningProgress,
  type ViewProgressCommand,
  type ViewProgressResult,
  type ProgressSnapshot
} from "./view-progress";

export interface ProgressReader {
  findByEnrollmentId(
    enrollmentId: string
  ): Promise<
    (ProgressSnapshot & Readonly<{ learnerId: string }>) | null
  >;
}

export class ViewProgressInteractor implements ViewLearningProgress {
  constructor(private readonly reader: ProgressReader) {}

  async execute(
    command: ViewProgressCommand
  ): Promise<ViewProgressResult> {
    const record = await this.reader.findByEnrollmentId(
      command.enrollmentId
    );
    if (record === null) return { kind: "NOT_FOUND" };
    if (record.learnerId !== command.authenticatedLearnerId) {
      return { kind: "FORBIDDEN" };
    }
    const { learnerId, ...progress } = record;
    return { kind: "FOUND", progress };
  }
}
```

Ví dụ làm rõ ranh giới: **use case** đọc dữ liệu, kiểm tra học viên sở hữu và phân loại kết quả; **presenter** không đọc database để “kiểm tra lại quyền”. Lỗi database timeout phải được outbound adapter chuyển thành `ProgressReadUnavailableError` hoặc một lỗi application phù hợp; không dùng `null` cho timeout.

Ở ứng dụng thật, quyền truy cập có thể liên quan tenant, vai trò, đại diện pháp lý hoặc quyền quản trị. Ví dụ đơn giản chỉ mô tả quyền xem của chủ sở hữu.

## 5. Thiết kế view model từ trạng thái người dùng cần thấy

Một view model tốt có cấu trúc rõ: UI không phải thử `if (data && data.length)` rồi đoán null/empty/error. Ta dùng các trạng thái tường minh:

```ts
// progress/adapters/presenter/progress-view-model.ts
export type ProgressViewModel =
  | Readonly<{
      kind: "content";
      heading: string;
      summary: string;
      rows: readonly Readonly<{
        lessonId: string;
        label: string;
        completedAtLabel: string;
      }>[];
      announcement: string;
    }>
  | Readonly<{
      kind: "empty";
      heading: string;
      description: string;
      action: Readonly<{ label: string; href: string }>;
      announcement: string;
    }>
  | Readonly<{
      kind: "not_found";
      heading: string;
      description: string;
      announcement: string;
    }>
  | Readonly<{
      kind: "forbidden";
      heading: string;
      description: string;
      announcement: string;
    }>
  | Readonly<{
      kind: "temporarily_unavailable";
      heading: string;
      description: string;
      retryable: boolean;
      announcement: string;
    }>;
```

### 5.1. Vì sao không chỉ trả một `message: string`?

Một chuỗi thông báo không nói được:

- Có phải hiển thị danh sách hay một empty state không.
- Có nên render nút mở nội dung khóa học không.
- Có nên cho người dùng thử lại không.
- Thông báo đó có cần phát qua live region hỗ trợ đọc màn hình không.
- Kết quả có được chọn HTTP 404/403/503 ở lớp giao thức hay không.

Trường `kind` giúp renderer xử lý theo trạng thái, còn `heading`, `description` và `summary` cung cấp **nội dung có thể hiển thị**. Presenter không nhất thiết phải quyết định màu sắc, kích thước hay layout CSS; renderer/design system làm việc đó.

### 5.2. Có nên đưa `errorCode` kỹ thuật vào view model?

Có thể đưa một **mã tham chiếu hỗ trợ an toàn** do tầng quan sát cung cấp, ví dụ `supportRef` đã được xác thực định dạng, để người dùng cung cấp khi liên hệ hỗ trợ. Không đưa stack trace, SQL query, access token, đường dẫn nội bộ hoặc chi tiết provider vào view model.

Nếu không có mã hỗ trợ đã được kiểm soát, tốt hơn nên bỏ trường đó, thay vì tự tạo một ID giả rồi khiến người dùng tưởng có thể tra cứu.

### 5.3. Không biến view model thành domain entity

`summary` như “Đã hoàn thành 4/8 bài” là **cách biểu diễn**. Nhưng quyết định một học phần có được tính là hoàn thành hay không phải đến từ domain/application. Presenter chỉ dựa vào dữ liệu đã xác nhận và thực hiện format/đếm theo hợp đồng; không tự xét điều kiện đạt điểm, hoàn tiền hoặc cấp chứng chỉ.

Nếu cần hiển thị phần trăm tiến độ, nên xác định rõ tổng số học phần và chính sách làm tròn. Presenter có thể định dạng một tỷ lệ đã được application cung cấp; nếu việc tính tỷ lệ là một chính sách có ngoại lệ (bài học có trọng số, học phần tùy chọn), hãy tính trong domain/application, không nhân `completed.length / requiredCount` một cách tùy tiện.

## 6. Quy tắc trình bày nhất quán cho từng trạng thái

| Tình huống | Tiêu đề gợi ý | Nội dung | Hành động phù hợp | Điều cần tránh |
| --- | --- | --- | --- | --- |
| **Có tiến độ** | “Tiến độ của bạn” | Đếm bài đã xong; danh sách và thời điểm | Đi tới khóa học nếu có nhu cầu | Hiển thị dữ liệu thô của database |
| **Chưa có bài hoàn thành** | “Chưa có bài nào hoàn thành” | Khóa tồn tại, có thể bắt đầu học | “Xem nội dung khóa học” nếu route hợp lệ | Gọi là lỗi 404 |
| **Không tìm thấy lượt học** | “Không tìm thấy lượt học” | Không có dữ liệu khớp | Quay lại danh sách của chính người dùng | Tiết lộ ID/đường dẫn DB |
| **Không có quyền xem** | “Bạn không thể xem tiến độ này” | Không lộ tên/chủ sở hữu của resource | Quay lại khu vực an toàn | Trả thông tin riêng tư của người khác |
| **Nguồn tiến độ tạm lỗi** | “Chưa tải được tiến độ” | Tính tạm thời, không đưa kết luận sai | Thử lại nếu đọc lại an toàn | Hiển thị “Chưa học bài nào” |
| **Đang tải** | “Đang tải tiến độ” | Trạng thái request phía UI | Cung cấp skeleton hoặc spinner | Kết luận rỗng trước khi response tới |
| **Đang xử lý yêu cầu khác** | “Đang xử lý yêu cầu” | Tác vụ nghiệp vụ chưa hoàn thành | Theo dõi trạng thái theo ID thật | Thông báo “đã xong” khi mới enqueue |

Loading thường do UI state quản lý, còn pending có thể là một **kết quả nghiệp vụ** của use case (như yêu cầu cấp chứng chỉ). Hai trạng thái có thể cùng dùng spinner nhưng khác ngữ nghĩa: loading là **chưa nhận phản hồi**, pending là **đã biết tác vụ chưa kết thúc**.

### 6.1. Thống nhất thuật ngữ và hành động

Nên dùng một bộ copy/translation thống nhất cho cùng loại kết quả giữa các kênh. Ví dụ “Chưa có bài nào hoàn thành” khác “Chưa có tiến độ” vì câu thứ hai có thể khiến người học hiểu dữ liệu bị mất.

CTA chỉ được đưa ra khi thực sự có khả năng thực hiện. Không nên hiển thị “Bắt đầu học” trong một view model mà học viên không có quyền truy cập, hoặc “Thử lại” cho một thao tác thanh toán không idempotent khi kết quả commit chưa rõ.

### 6.2. Thiết kế cho người dùng cần hỗ trợ tiếp cận

Presenter có thể trả `announcement` để renderer dùng trong `aria-live` hoặc vai trò status/alert. Renderer phải chọn cách thông báo phù hợp, tránh đọc lặp nhiều lần khi re-render, bảo đảm tiêu đề có cấu trúc và nút có tên có nghĩa.

Không mã hóa HTML thẳng vào view model. Trả text thuần và để framework escape trong text node; nếu cần rich text, dùng các thành phần được phép thay vì ghép chuỗi HTML từ dữ liệu bên ngoài.

## 7. Presenter TypeScript: mapping thành công, rỗng, lỗi có chủ đích

Ta triển khai một class presenter **thuần dữ liệu**, không import React, Vue, HTTP framework hay SDK. Nó chỉ nhận `ViewProgressResult` cùng context trình bày đã được xác lập.

### 7.1. Bản địa hóa và định dạng thời gian

Trong sản phẩm thật, copy thường được quản lý bằng hệ thống i18n. Ví dụ sau dùng một bảng nội bộ nhỏ để minh họa rằng **ngôn ngữ của giao diện không thuộc use case**.

```ts
// progress/adapters/presenter/progress-presenter.ts
import {
  type ViewProgressResult
} from "../../application/view-progress";
import {
  type ProgressViewModel
} from "./progress-view-model";

type SupportedLocale = "vi-VN" | "en-US";

export type PresentationContext = Readonly<{
  locale: SupportedLocale;
  timeZone: string;
}>;

type Copy = Readonly<{
  contentHeading: string;
  emptyHeading: string;
  emptyDescription: string;
  openCourse: string;
  notFoundHeading: string;
  notFoundDescription: string;
  forbiddenHeading: string;
  forbiddenDescription: string;
  unavailableHeading: string;
  unavailableDescription: string;
  progressSummary: (completed: number, total: number) => string;
  completedAt: (dateLabel: string) => string;
}>;

const copies: Readonly<Record<SupportedLocale, Copy>> = {
  "vi-VN": {
    contentHeading: "Tiến độ của bạn",
    emptyHeading: "Chưa có bài nào hoàn thành",
    emptyDescription: "Bạn có thể mở nội dung khóa học để bắt đầu.",
    openCourse: "Xem nội dung khóa học",
    notFoundHeading: "Không tìm thấy lượt học",
    notFoundDescription: "Lượt học có thể không còn khả dụng.",
    forbiddenHeading: "Bạn không thể xem tiến độ này",
    forbiddenDescription: "Vui lòng kiểm tra quyền truy cập của bạn.",
    unavailableHeading: "Chưa tải được tiến độ",
    unavailableDescription: "Dịch vụ đang gặp sự cố tạm thời. Hãy thử lại.",
    progressSummary: (done, total) =>
      "Đã hoàn thành " + done + "/" + total + " bài",
    completedAt: (date) => "Hoàn thành " + date
  },
  "en-US": {
    contentHeading: "Your learning progress",
    emptyHeading: "No lessons completed yet",
    emptyDescription: "Open the course content to get started.",
    openCourse: "View course content",
    notFoundHeading: "Enrollment not found",
    notFoundDescription: "This enrollment may no longer be available.",
    forbiddenHeading: "You cannot view this progress",
    forbiddenDescription: "Please check your access.",
    unavailableHeading: "Progress is unavailable",
    unavailableDescription: "This service is temporarily unavailable. Try again.",
    progressSummary: (done, total) =>
      "Completed " + done + " of " + total + " lessons",
    completedAt: (date) => "Completed " + date
  }
};

function formatCompletionDate(
  isoTimestamp: string,
  context: PresentationContext
): string {
  const instant = new Date(isoTimestamp);
  if (Number.isNaN(instant.getTime())) {
    throw new Error("Invalid completedAtIso in application result");
  }
  return new Intl.DateTimeFormat(context.locale, {
    year: "numeric",
    month: "short",
    day: "numeric",
    timeZone: context.timeZone
  }).format(instant);
}
```

Hợp đồng cần quy định **timestamp là thời điểm thực** (ISO 8601 có thông tin múi giờ hoặc UTC) và context có `timeZone` hợp lệ. Ở hệ thống thật, locale và timezone phải được chọn hoặc kiểm tra ở inbound/UI adapter; không để chuỗi timezone bất kỳ gây exception lúc render. Nếu dữ liệu timestamp từ storage bị hỏng, sửa ở adapter truy xuất hoặc báo lỗi dữ liệu, **không tự tạo ngày hiện tại giả**.

### 7.2. Mapping từ result sang view model

```ts
// progress/adapters/presenter/progress-presenter.ts (tiếp)
export class ProgressPresenter {
  present(
    result: ViewProgressResult,
    context: PresentationContext
  ): ProgressViewModel {
    const copy = copies[context.locale];

    switch (result.kind) {
      case "NOT_FOUND":
        return {
          kind: "not_found",
          heading: copy.notFoundHeading,
          description: copy.notFoundDescription,
          announcement: copy.notFoundHeading
        };

      case "FORBIDDEN":
        return {
          kind: "forbidden",
          heading: copy.forbiddenHeading,
          description: copy.forbiddenDescription,
          announcement: copy.forbiddenHeading
        };

      case "FOUND": {
        const progress = result.progress;
        if (progress.completedLessons.length === 0) {
          return {
            kind: "empty",
            heading: copy.emptyHeading,
            description: copy.emptyDescription,
            action: {
              label: copy.openCourse,
              href: "/courses/" + encodeURIComponent(progress.courseId)
            },
            announcement: copy.emptyHeading
          };
        }

        const rows = progress.completedLessons.map((lesson) => ({
          lessonId: lesson.lessonId,
          label: lesson.title,
          completedAtLabel: copy.completedAt(
            formatCompletionDate(lesson.completedAtIso, context)
          )
        }));
        const summary = copy.progressSummary(
          rows.length,
          progress.requiredLessonCount
        );
        return {
          kind: "content",
          heading: copy.contentHeading,
          summary,
          rows,
          announcement: summary
        };
      }

      default:
        return assertNever(result);
    }
  }

  unavailable(context: PresentationContext): ProgressViewModel {
    const copy = copies[context.locale];
    return {
      kind: "temporarily_unavailable",
      heading: copy.unavailableHeading,
      description: copy.unavailableDescription,
      retryable: true,
      announcement: copy.unavailableHeading
    };
  }
}

function assertNever(value: never): never {
  throw new Error("Unhandled progress result: " + JSON.stringify(value));
}
```

Ở đây `assertNever` giúp TypeScript kiểm tra tính đầy đủ của các nhánh: khi thêm một variant mới vào `ViewProgressResult`, code mapping cần cập nhật. Mỗi kiểu view model có trường bắt buộc tương ứng, giảm khả năng UI dùng sai `null` hoặc hiện nút hành động cho trạng thái không phù hợp.

**Điểm quan trọng:** `unavailable()` không được gọi khi `FOUND` có mảng rỗng. Controller/application phân loại **lỗi đọc dữ liệu** trước; presenter chỉ trình bày lỗi đã được nhận diện. Khi có lỗi không dự kiến, không nên bắt chung rồi biến nó thành “tạm thời không khả dụng” mà không phân loại, vì có thể che một bug nghiêm trọng.

### 7.3. Có phải presenter đã đưa business logic vào không?

Điều kiện `progress.completedLessons.length === 0` ở đây là quyết định **hình thức hiển thị**: hiện một empty state thay vì một bảng trống. Nó không kết luận học viên *không đạt điều kiện chứng chỉ* hay *chưa hoàn thành khóa học*.

Nếu sản phẩm có chính sách “khóa chỉ hoàn thành khi mọi bài bắt buộc đạt điểm tối thiểu” thì use case/domain phải cung cấp trạng thái nghiệp vụ đã xác nhận. Presenter không được dùng `rows.length === requiredLessonCount` để tự phát hành chứng chỉ. Cùng một con số có thể không đủ nếu khóa có bài tùy chọn, miễn học hoặc đánh giá theo trọng số.

## 8. HTTP controller và renderer tiêu thụ view model

### 8.1. Phân biệt HTTP status với trạng thái hiển thị

View model có `kind = "empty"` nhưng HTTP có thể vẫn trả **200 OK**: lời gọi thành công và resource tồn tại, chỉ chưa có mục nào trong danh sách. `not_found` có thể ánh xạ 404; `forbidden` có thể 403 hoặc 404 tùy chính sách chống lộ resource; `temporarily_unavailable` có thể trả 503.

```ts
// progress/adapters/http/progress-http-presenter.ts
import { type ProgressViewModel } from
  "../presenter/progress-view-model";

export type HttpProgressResponse = Readonly<{
  statusCode: number;
  body: ProgressViewModel;
}>;

export function asHttpResponse(
  viewModel: ProgressViewModel
): HttpProgressResponse {
  switch (viewModel.kind) {
    case "content":
    case "empty":
      return { statusCode: 200, body: viewModel };
    case "not_found":
      return { statusCode: 404, body: viewModel };
    case "forbidden":
      return { statusCode: 403, body: viewModel };
    case "temporarily_unavailable":
      return { statusCode: 503, body: viewModel };
    default:
      return assertNeverHttpView(viewModel);
  }
}

function assertNeverHttpView(value: never): never {
  throw new Error("Unsupported progress view model: " + JSON.stringify(value));
}
```

Đây chỉ là **một hợp đồng HTTP minh họa**. Một API chỉ trả JSON dữ liệu có thể chọn cấu trúc khác hoặc dùng 404 để tránh lộ resource. Nhưng mapping phải nhất quán: UI không được nhận 200 và đoán rỗng khi hệ thống thật sự mất kết nối.

### 8.2. Controller gọi input port rồi presenter

```ts
// progress/adapters/http/progress-controller.ts
import {
  type ViewLearningProgress,
  ProgressReadUnavailableError
} from "../../application/view-progress";
import {
  ProgressPresenter,
  type PresentationContext
} from "../presenter/progress-presenter";
import {
  asHttpResponse,
  type HttpProgressResponse
} from "./progress-http-presenter";

type ProgressHttpRequest = Readonly<{
  principal: Readonly<{ learnerId: string }> | null;
  enrollmentId: unknown;
  presentation: PresentationContext;
}>;

export class ProgressController {
  constructor(
    private readonly useCase: ViewLearningProgress,
    private readonly presenter: ProgressPresenter
  ) {}

  async get(request: ProgressHttpRequest): Promise<
    HttpProgressResponse |
    Readonly<{ statusCode: 401 | 400; body: { error: string } }>
  > {
    if (request.principal === null) {
      return { statusCode: 401, body: { error: "unauthenticated" } };
    }
    if (
      typeof request.enrollmentId !== "string" ||
      !request.enrollmentId.trim()
    ) {
      return { statusCode: 400, body: { error: "invalid_enrollment_id" } };
    }

    try {
      const result = await this.useCase.execute({
        enrollmentId: request.enrollmentId,
        authenticatedLearnerId: request.principal.learnerId
      });
      return asHttpResponse(
        this.presenter.present(result, request.presentation)
      );
    } catch (error) {
      if (error instanceof ProgressReadUnavailableError) {
        return asHttpResponse(
          this.presenter.unavailable(request.presentation)
        );
      }
      throw error;
    }
  }
}
```

**Chú ý:** Controller ở ví dụ có hai nhóm response: mã 400/401 dành cho lỗi biên giao thức trước khi chạy use case, còn các trạng thái nghiệp vụ/chưa đọc được dữ liệu được presenter biểu diễn. Một hệ thống lớn có thể có presenter riêng cho lỗi authentication/validation hoặc một error response builder dùng chung; không cần bắt mọi loại lỗi về cùng một interface nếu điều đó làm rối.

Việc chọn `presentation.locale`, `presentation.timeZone` cần thực hiện ở vùng ngoài, chẳng hạn từ user preferences đã kiểm tra cùng danh sách locale/timezone hỗ trợ. Không để người dùng gửi một giá trị tùy ý khiến presenter tự động ném exception không kiểm soát.

### 8.3. Renderer giữ logic UI, không làm lại domain policy

Một renderer của web có thể diễn giải view model:

```tsx
// progress/ui/progress-panel.tsx — minh họa API component
function ProgressPanel({ model }: { model: ProgressViewModel }) {
  switch (model.kind) {
    case "content":
      return (
        <section aria-label={model.heading}>
          <h2>{model.heading}</h2>
          <p role="status">{model.summary}</p>
          <ul>
            {model.rows.map((row) => (
              <li key={row.lessonId}>
                {row.label} — {row.completedAtLabel}
              </li>
            ))}
          </ul>
        </section>
      );
    case "empty":
      return (
        <section>
          <h2>{model.heading}</h2>
          <p role="status">{model.description}</p>
          <a href={model.action.href}>{model.action.label}</a>
        </section>
      );
    case "not_found":
    case "forbidden":
      return (
        <section>
          <h2>{model.heading}</h2>
          <p role="alert">{model.description}</p>
        </section>
      );
    case "temporarily_unavailable":
      return (
        <section>
          <h2>{model.heading}</h2>
          <p role="alert">{model.description}</p>
        </section>
      );
  }
}
```

Đây là mã minh họa renderer; dự án cần import React/JSX types và cấu hình framework. Thành phần không tính lại đủ điều kiện chứng chỉ hay đọc database. Dữ liệu bài học được render thành **text node** để framework escape; không dùng `dangerouslySetInnerHTML` với tiêu đề từ hệ thống ngoài.

Trong ví dụ, `retryable: true` là **gợi ý khả năng retry** nhưng nút Thử lại chỉ nên được nối với hành động tải lại thật sự có hỗ trợ, không tạo nút chết. UI cũng cần quản lý focus, thời điểm thông báo live region và trạng thái loading khi request đang thực hiện.

### 8.4. Hướng xử lý lỗi ở UI không phải lúc nào cũng giống HTTP

Mobile UI, CLI và email có thể cần biểu diễn riêng:

| Output của ứng dụng | Web view model | CLI | HTTP API |
| --- | --- | --- | --- |
| `FOUND` có bài hoàn thành | Danh sách và tóm tắt | In các bài đã xong | 200 + dữ liệu |
| `FOUND` nhưng danh sách rỗng | Empty state và hướng bắt đầu | “Chưa hoàn thành bài nào” | 200 + danh sách rỗng |
| `NOT_FOUND` | Trang không tìm thấy | Thông báo không có lượt học | 404 theo contract |
| `FORBIDDEN` | Thông báo không thể truy cập | Từ chối an toàn | 403/404 theo chính sách |
| Read unavailable | Thông báo tạm lỗi và retry phù hợp | Báo thử lại hoặc exit code phù hợp | 503 hoặc lỗi dịch vụ phù hợp |

Chính sách từ ngữ chung có thể tái sử dụng qua các presenter, nhưng **không cần ép mọi kênh dùng chung một view model dành riêng cho web**. Chia sẻ semantic results và translation keys hữu ích hơn việc cho CLI import React props.

## 9. Trạng thái loading, pending và kết quả bất đồng bộ

Một lỗi UX phổ biến là hiển thị cùng một spinner cho ba sự kiện khác nhau:

1. UI đang đợi response của request tải trang (**loading**).
2. Application đã nhận một yêu cầu và công việc tiếp tục trong worker (**pending**).
3. Nguồn dữ liệu lỗi nhưng UI cứ quay spinner mãi (**failed**).

Presenter nên giúp người dùng phân biệt **đã nhận yêu cầu** với **đã hoàn tất**, thay vì buộc tất cả vào nhãn “Thành công”.

### 9.1. Ví dụ yêu cầu phát hành chứng chỉ

Một input port khác có thể trả:

```ts
export type RequestCertificateResult =
  | Readonly<{
      kind: "ACCEPTED_FOR_PROCESSING";
      requestId: string;
    }>
  | Readonly<{
      kind: "ISSUED";
      certificateId: string;
      downloadUrl: string;
    }>
  | Readonly<{ kind: "NOT_ELIGIBLE" }>;
```

Presenter có thể ánh xạ:

| Result | Thông báo cần hiển thị | Điều **chưa** được hứa |
| --- | --- | --- |
| `ACCEPTED_FOR_PROCESSING` | “Đã ghi nhận yêu cầu. Chứng chỉ đang được xử lý.” kèm mã theo dõi | Chưa có PDF/chứng chỉ đã phát hành |
| `ISSUED` | “Chứng chỉ đã sẵn sàng” và link download hợp lệ | Không tự suy ra email đã gửi |
| `NOT_ELIGIBLE` | “Bạn chưa đáp ứng điều kiện cấp chứng chỉ” | Không biến thành lỗi kết nối |

Download URL cần được xác thực/kiểm soát ở adapter tin cậy trước khi đưa vào UI. Không đưa trực tiếp URL do một payload chưa kiểm tra cung cấp vào thuộc tính `href`; URL nguy hiểm hoặc không có quyền truy cập có thể gây vấn đề bảo mật.

### 9.2. Pending có thể kéo dài sau khi HTTP response đã trả

Nếu worker xử lý chứng chỉ bất đồng bộ, HTTP có thể trả 202 Accepted với `requestId`. Sau đó UI cần một hợp đồng kiểm tra trạng thái, event subscription hoặc thông báo cuối. Presenter ở mỗi giai đoạn chỉ hiển thị **trạng thái thật của nghiệp vụ**, không dùng thời gian đếm giả để tuyên bố đã hoàn thành.

Với các thao tác có side effect như thanh toán/hoàn tiền, nút “Thử lại” phải được kiểm soát bằng idempotency key và trạng thái cam kết. Presenter không nên mặc định cho phép gửi lại request chỉ vì có lỗi mạng; trong tình huống phản hồi bị mất sau commit, cần đối soát thay vì tạo giao dịch mới.

## 10. Localization, timezone và copywriting nhất quán

### 10.1. Dữ liệu nào cần bản địa hóa?

Một presenter thường chịu trách nhiệm:

- Chọn thông điệp theo translation key và locale hỗ trợ.
- Định dạng ngày giờ theo timezone của người dùng.
- Định dạng số, đơn vị và thứ tự khi nội dung được xác nhận.
- Chọn số ít/số nhiều theo ngôn ngữ, thay vì nối chuỗi tiếng Anh rồi dịch thủ công.
- Đảm bảo các thông điệp giống nhau dùng cùng thuật ngữ giữa web, mobile và thông báo.

Không nên lưu văn bản “Hoàn thành ngày 01/03/2027” trong domain entity, vì domain phải có thể dùng lại cho người học có locale khác. Domain nên giữ timestamp và trạng thái trung lập.

### 10.2. Bảng nội dung mẫu cho trạng thái hiển thị

| Khóa nội dung | Tiếng Việt | English |
| --- | --- | --- |
| `progress.ready` | Tiến độ của bạn | Your learning progress |
| `progress.empty.title` | Chưa có bài nào hoàn thành | No lessons completed yet |
| `progress.empty.action` | Xem nội dung khóa học | View course content |
| `progress.notFound` | Không tìm thấy lượt học | Enrollment not found |
| `progress.forbidden` | Bạn không thể xem tiến độ này | You cannot view this progress |
| `progress.unavailable` | Chưa tải được tiến độ | Progress is unavailable |
| `certificate.pending` | Chứng chỉ đang được xử lý | Certificate is being processed |

Bảng này chỉ minh họa chiến lược. Production i18n nên hỗ trợ plural rules, tham số số lượng, giới tính/ngữ pháp theo ngôn ngữ khi cần và fallback đã được quy định. Không hardcode các tên khóa học do người dùng tạo vào translation key.

### 10.3. Dữ liệu cá nhân và log

Một presenter nên tránh:

- Đưa `learnerId`, email, token hoặc chi tiết người sở hữu lượt học vào thông báo lỗi quyền truy cập.
- In exception message của SQL/HTTP provider trực tiếp trong body.
- Ghi toàn bộ output model chứa dữ liệu nhạy cảm vào analytics chỉ để đếm error state.
- Để thông điệp 404/403 khác nhau theo cách tiết lộ resource nhạy cảm nếu có chính sách chống enumeration.

Nếu cần mã tham chiếu để hỗ trợ, tạo và quản lý mã đó ở lớp observability/adapter có kiểm soát; presenter chỉ chuyển **mã an toàn đã được cung cấp**. Không dùng stack trace làm “mã hỗ trợ”.

## 11. Kiểm thử presenter độc lập bằng output model

Presenter được thiết kế như một mapper gần như thuần túy: đưa vào result và context trình bày, nhận lại một view model. Test không cần database, HTTP server, React component hay SDK LMS.

### 11.1. Dữ liệu đầu vào cố định cho test

```ts
// progress/adapters/presenter/progress-presenter.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  type ViewProgressResult
} from "../../application/view-progress";
import {
  ProgressPresenter
} from "./progress-presenter";

const vi = {
  locale: "vi-VN",
  timeZone: "UTC"
} as const;

function foundWith(
  completedLessons: readonly Readonly<{
    lessonId: string;
    title: string;
    completedAtIso: string;
  }>[]
): ViewProgressResult {
  return {
    kind: "FOUND",
    progress: {
      enrollmentId: "enr-1",
      courseId: "clean-architecture",
      courseTitle: "Clean Architecture",
      requiredLessonCount: 3,
      completedLessons
    }
  };
}
```

Các input test đều là output model của **application**. Không dùng SQL row hoặc HTTP DTO để thay thế; như vậy test chỉ xác minh ranh giới presenter.

### 11.2. Thành công có dữ liệu: phải tạo nội dung đúng

```ts
test("FOUND có bài hoàn thành tạo content view model", () => {
  const presenter = new ProgressPresenter();
  const result = presenter.present(
    foundWith([{
      lessonId: "lesson-1",
      title: "Dependency Rule",
      completedAtIso: "2027-03-01T00:00:00Z"
    }]),
    vi
  );

  assert.equal(result.kind, "content");
  if (result.kind !== "content") return;
  assert.equal(result.heading, "Tiến độ của bạn");
  assert.equal(result.summary, "Đã hoàn thành 1/3 bài");
  assert.equal(result.rows.length, 1);
  assert.deepEqual(
    { id: result.rows[0].lessonId, title: result.rows[0].label },
    { id: "lesson-1", title: "Dependency Rule" }
  );
  assert.ok(result.rows[0].completedAtLabel.length > 0);
  assert.equal(result.announcement, result.summary);
});
```

Test không nhất thiết khóa cứng chuỗi ngày theo cách mọi runtime của Intl đều render như nhau; có thể kiểm ngày riêng với locale, timezone và môi trường xác định nếu sản phẩm yêu cầu định dạng chính xác. Điều quan trọng của bài là **date format nằm ở presenter**, không nằm ở domain.

### 11.3. Thành công với danh sách rỗng không phải lỗi

```ts
test("FOUND với 0 bài hoàn thành tạo empty state, không tạo lỗi", () => {
  const presenter = new ProgressPresenter();
  const result = presenter.present(foundWith([]), vi);

  assert.deepEqual(result, {
    kind: "empty",
    heading: "Chưa có bài nào hoàn thành",
    description: "Bạn có thể mở nội dung khóa học để bắt đầu.",
    action: {
      label: "Xem nội dung khóa học",
      href: "/courses/clean-architecture"
    },
    announcement: "Chưa có bài nào hoàn thành"
  });
});
```

Ở trạng thái này, resource **có thật**, use case đã hoàn tất thành công, nhưng chưa có bài hoàn thành. Nó không phải là `NOT_FOUND`, lỗi quyền hay `ProgressReadUnavailableError`.

### 11.4. Không tìm thấy và không có quyền không làm lộ dữ liệu

```ts
test("NOT_FOUND tạo thông báo không tìm thấy, không có action học", () => {
  const result = new ProgressPresenter().present(
    { kind: "NOT_FOUND" },
    vi
  );
  assert.deepEqual(result, {
    kind: "not_found",
    heading: "Không tìm thấy lượt học",
    description: "Lượt học có thể không còn khả dụng.",
    announcement: "Không tìm thấy lượt học"
  });
});

test("FORBIDDEN không mang theo tên khóa hay learner ID", () => {
  const result = new ProgressPresenter().present(
    { kind: "FORBIDDEN" },
    vi
  );
  assert.equal(result.kind, "forbidden");
  assert.equal("action" in result, false);
  assert.equal("rows" in result, false);
  assert.equal(JSON.stringify(result).includes("learner-1"), false);
});
```

Không có quyền không có nghĩa presenter phải hiển thị mã 403 cho mọi hệ thống. Nếu cần chống enumeration, controller/API contract có thể ẩn sự tồn tại bằng 404. Test presenter và HTTP mapping phải cùng được cập nhật theo quyết định bảo mật được xác nhận.

### 11.5. Lỗi đọc dữ liệu phải tạo trạng thái tạm thời, không phải empty

```ts
test("nguồn tiến độ tạm lỗi được trình bày là unavailable", () => {
  const view = new ProgressPresenter().unavailable(vi);
  assert.deepEqual(view, {
    kind: "temporarily_unavailable",
    heading: "Chưa tải được tiến độ",
    description: "Dịch vụ đang gặp sự cố tạm thời. Hãy thử lại.",
    retryable: true,
    announcement: "Chưa tải được tiến độ"
  });
  assert.equal("rows" in view, false);
});

test("locale en-US nhận copy và summary tương ứng", () => {
  const result = new ProgressPresenter().present(
    foundWith([{
      lessonId: "lesson-1",
      title: "Dependency Rule",
      completedAtIso: "2027-03-01T00:00:00Z"
    }]),
    { locale: "en-US", timeZone: "UTC" }
  );
  assert.equal(result.kind, "content");
  if (result.kind === "content") {
    assert.equal(result.summary, "Completed 1 of 3 lessons");
  }
});
```

Những assertion này xác nhận người dùng nhận được trạng thái và nội dung có nghĩa, không phụ thuộc vào việc presenter dùng object lookup, `switch` hay helper private.

### 11.6. Test controller tại đúng ranh giới input port

Presenter unit test chứng minh mapping. Nhưng controller còn phải phân biệt use-case result với lỗi I/O. Một fake input port chứng minh điều đó:

```ts
// progress/adapters/http/progress-controller.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  type ViewLearningProgress,
  ProgressReadUnavailableError
} from "../../application/view-progress";
import { ProgressPresenter } from "../presenter/progress-presenter";
import { ProgressController } from "./progress-controller";

const context = { locale: "vi-VN", timeZone: "UTC" } as const;

test("controller đưa dữ kiện đã xác thực vào input port", async () => {
  const received: unknown[] = [];
  const useCase: ViewLearningProgress = {
    execute: async (command) => {
      received.push(command);
      return { kind: "NOT_FOUND" };
    }
  };
  const response = await new ProgressController(
    useCase,
    new ProgressPresenter()
  ).get({
    principal: { learnerId: "learner-1" },
    enrollmentId: "enr-1",
    presentation: context
  });

  assert.deepEqual(received, [{
    enrollmentId: "enr-1",
    authenticatedLearnerId: "learner-1"
  }]);
  assert.equal(response.statusCode, 404);
});

test("lỗi dependency đã biết không bị giả thành danh sách rỗng", async () => {
  const useCase: ViewLearningProgress = {
    execute: async () => {
      throw new ProgressReadUnavailableError();
    }
  };
  const response = await new ProgressController(
    useCase,
    new ProgressPresenter()
  ).get({
    principal: { learnerId: "learner-1" },
    enrollmentId: "enr-1",
    presentation: context
  });

  assert.equal(response.statusCode, 503);
  assert.equal(response.body.kind, "temporarily_unavailable");
});
```

Test controller không chứng minh repository thực sự bắt timeout đúng cách. Cần một integration/contract test của adapter đọc tiến độ để xác nhận timeout được chuẩn hóa, còn kết quả không có dòng được trả `null` theo ngữ nghĩa tương ứng.

### 11.7. Kiểm thử tình huống không dự kiến

Nếu application ném lỗi lập trình, presenter và controller không nên tự chuyển nó thành `NOT_FOUND`. Một test có thể xác nhận `assert.rejects(controller.get(...), /unexpected/)` khi fake use case throw một lỗi không thuộc nhóm đã chuẩn hóa. Error middleware sẽ chịu trách nhiệm phản hồi cuối cùng mà không lộ stack trace.

**Đặc điểm quan trọng của test presenter:** thay source dữ liệu, framework HTTP hoặc cách tổ chức entity không cần sửa những test ở đây, miễn output contract của use case và ý nghĩa trình bày giữ nguyên.

## 12. Đánh giá toàn bộ đường đi: unit, contract và UI integration

```mermaid
sequenceDiagram
    participant Browser as Browser/UI
    participant Controller as HTTP Controller
    participant UseCase as ViewLearningProgress
    participant Reader as ProgressReader
    participant Presenter as ProgressPresenter
    Browser->>Controller: GET progress (principal, enrollmentId)
    Controller->>UseCase: execute(command)
    UseCase->>Reader: findByEnrollmentId(id)
    alt Đọc hợp lệ
        Reader-->>UseCase: ProgressSnapshot hoặc null
        UseCase-->>Controller: FOUND / NOT_FOUND / FORBIDDEN
        Controller->>Presenter: present(result, context)
        Presenter-->>Controller: ProgressViewModel
        Controller-->>Browser: 200 / 404 / 403 + body
    else Nguồn tạm lỗi
        Reader--xUseCase: ProgressReadUnavailableError
        UseCase--xController: Propagate error
        Controller->>Presenter: unavailable(context)
        Presenter-->>Controller: temporarily_unavailable
        Controller-->>Browser: 503 + body
    end
```

| Cấp kiểm thử | Kiểm tra điều gì? | Không chứng minh điều gì? |
| --- | --- | --- |
| **Domain unit test** | Quy tắc tiến độ/đủ điều kiện học được áp dụng đúng | HTTP status hoặc copy |
| **Use-case unit test** | Đọc dữ liệu, kiểm tra quyền, trả `FOUND/NOT_FOUND/FORBIDDEN` | CSS/rendering hoặc SQL thật |
| **Presenter unit test** | Result + locale → view model đúng cho thành công/rỗng/lỗi | Token auth, HTML, event live region |
| **Controller unit test** | Command, status code, gọi presenter và lỗi đã biết | Route thực được đăng ký |
| **Adapter contract test** | SQL/API trả dữ kiện hợp lệ, phân loại lỗi đúng | UI có focus/ARIA đúng |
| **HTTP integration test** | Middleware, routing, serialization và status thực | Hiển thị tốt trên mọi thiết bị |
| **UI/component test** | Render đúng empty/error/content, focus và CTA dùng được | Tính nguyên tử của transaction |

### 12.1. Không khóa UI test vào văn bản dễ thay đổi nếu không cần

Một test về ngữ nghĩa có thể assert `kind === "empty"` và có một CTA hợp lệ. Một test về copywriting hoặc accessibility thì cần assert chính xác văn bản/label. Hãy chọn assertion theo **cam kết cần bảo vệ**: thay một chữ trong thông điệp đã được duyệt có thể đáng phát hiện, nhưng không nên khiến mọi test nghiệp vụ vỡ chỉ vì một dấu câu.

### 12.2. Kiểm tra cùng một trạng thái ở nhiều kênh

Nếu sản phẩm có web và mobile, nên có contract test bảo đảm một result của application (ví dụ `NOT_FOUND`) được hai presenter biểu diễn cùng ý nghĩa, dù UI riêng. Không cần buộc cả hai trả chung một component tree; cần thống nhất các thuật ngữ, mức độ lỗi và các hành động cho phép.

### 12.3. Kiểm tra sai schema và dữ liệu bất thường

Không dùng presenter để “cứu” mọi dữ liệu sai. Ví dụ:

- `completedAtIso` không parse được: báo lỗi dữ liệu/truy xuất, không lấy ngày hiện tại.
- `requiredLessonCount` âm: vi phạm hợp đồng application/domain, không in “-2 bài”.
- `completedLessons` có ID trùng bất hợp lý: cần quy tắc dedup và nguồn sự thật ở tầng data/domain.
- `courseId` chứa ký tự không chuẩn: đường dẫn CTA phải encode và điều hướng theo route đã được kiểm soát.

Những lỗi này cần test ở nơi sở hữu invariant và hợp đồng dữ liệu. Presenter vẫn nên tránh tạo HTML/URL nguy hiểm; nhưng bản thân nó không thay được việc bảo vệ schema tại nguồn.

## 13. Các tình huống rỗng tinh vi trong sản phẩm thật

### 13.1. Danh sách rỗng sau khi áp bộ lọc

Giả sử màn hình liệt kê khóa học có bộ lọc “Đang học”. Use case trả 20 khóa tất cả, nhưng sau khi lọc trạng thái chỉ còn 0. Nếu presenter hiển thị “Bạn chưa ghi danh khóa nào” thì sai; thông báo đúng là **“Không có khóa nào phù hợp bộ lọc”**.

Hai loại rỗng cần phân biệt:

- **Empty collection:** thực sự chưa có phần tử theo phạm vi người dùng được phép xem.
- **No filter matches:** có thể có dữ liệu, nhưng điều kiện tìm kiếm/lọc không khớp.

Use case/query result cần cung cấp ngữ nghĩa đủ để phân biệt; presenter không nên đoán từ `items.length === 0` nếu không biết filter có đang áp dụng hay không.

### 13.2. Trang tiếp theo rỗng không có nghĩa toàn bộ danh sách rỗng

Một request trang 4 có thể trả 0 mục vì dữ liệu vừa thay đổi, trong khi trang 1–3 vẫn có dữ liệu. Presenter nên dùng metadata phân trang (cursor, total khi đáng tin, có trang trước) để hiển thị “Không có thêm kết quả” hoặc điều hướng về trang hợp lệ, thay vì kết luận người dùng chưa có dữ liệu.

Không tự xác định điều kiện nghiệp vụ của pagination từ page size cố định nếu backend dùng cursor hoặc dữ liệu thay đổi đồng thời.

### 13.3. Stale-while-revalidate và dữ liệu cũ

UI có thể giữ dữ liệu đã tải trước đó khi yêu cầu làm mới thất bại. Đây không còn là “empty” hay “fully loaded”. Nếu sản phẩm cho phép hiển thị dữ liệu cũ, cần:

1. Gắn nhãn **“Đang hiển thị dữ liệu lần tải trước”** với thời điểm phù hợp.
2. Không trình bày như thông tin hiện thời đã được xác nhận.
3. Không dùng dữ liệu cũ làm cơ sở hành động tài chính/quyền hạn khi phải kiểm tra lại trên server.
4. Cung cấp cách thử tải lại an toàn.

Presenter có thể xây view model `stale_content` nếu application/UI contract cung cấp trạng thái đó. Không tự đọc cache bí mật hoặc thay use case chọn nguồn sự thật.

### 13.4. Một phần kết quả thành công, một phần lỗi

Một dashboard tải riêng tiến độ, chứng chỉ và lịch buổi học. Hai phần thành công, một phần lỗi. Nếu presenter toàn dashboard gộp thành “Hệ thống lỗi”, người dùng mất dữ liệu vẫn đang xem được; nếu gộp thành “Thành công” hoàn toàn thì lại che lỗi.

Một kiến trúc phù hợp có thể dùng **view model theo từng vùng**, mỗi vùng có trạng thái content/empty/error riêng. Application/query composition quyết định phần nào độc lập hoặc buộc phải nhất quán; presenter chỉ thể hiện kết quả đó. Không nên mô tả trạng thái partial success nếu nghiệp vụ yêu cầu tất cả dữ liệu phải có mới được đưa ra quyết định.

## 14. Những anti-pattern khi trình bày trạng thái

| Anti-pattern | Hậu quả thực tế | Hướng sửa |
| --- | --- | --- |
| Dùng `items.length === 0` cho cả mất kết nối và dữ liệu rỗng | Người dùng nghĩ chưa học bài nào khi dịch vụ lỗi | Result riêng cho empty, unavailable và not found |
| Presenter tự xác định học viên đủ điều kiện tốt nghiệp | Policy bị kéo ra vòng ngoài, có thể mâu thuẫn với use case | Domain quyết định; presenter chỉ định dạng |
| Use case trả câu tiếng Việt và CSS class | Thay locale/framework làm sửa chính sách ứng dụng | Trả result trung lập, presenter format |
| Trả `null` cho cả không có quyền và không tìm thấy | Không thể áp dụng chính sách bảo mật/thông báo rõ ràng | Result có nghĩa, che resource theo policy đã định |
| Hiển thị mọi exception như “Lỗi máy chủ” cùng stack trace | Rò rỉ dữ liệu, khó hỗ trợ và không thân thiện | Thông điệp an toàn, correlation ID được kiểm soát |
| Trả success khi mới enqueue tạo PDF | Người dùng tưởng chứng chỉ đã phát hành | Phân biệt pending và issued |
| Hiển thị nút Thử lại cho mọi lỗi | Có thể tạo giao dịch thanh toán/hoàn tiền trùng | Chỉ retry khi workflow có cam kết an toàn |
| UI tự suy ra 404 từ mảng rỗng | HTTP contract và UI có thể mâu thuẫn | Dùng status từ application và mapping rõ |
| Cố định locale/múi giờ ở domain entity | Dữ liệu hiển thị sai ở kênh và quốc gia khác | Giữ instant/trạng thái, format ở presenter |
| Presenter nhận `Express.Response` hoặc gọi SQL để lấy thêm trường | Coupling với HTTP/persistence, khó unit test | Đầu vào là output model đã đủ |
| Hiển thị raw HTML từ tiêu đề bài học | Có thể gây XSS, không cần cho copy cơ bản | Text thuần, renderer escape |
| Hiển thị lỗi 403 kèm tên/ID của chủ sở hữu khác | Làm lộ resource riêng tư | Generic copy, thực thi policy chống enumeration |
| Một view model gồm 30 field nullable, dùng tùy trạng thái | UI dễ render field sai, khó exhaustiveness | Dùng discriminated union với field theo variant |
| Bắt mọi lỗi trong presenter rồi trả empty | Che bug và mất quan sát hệ thống | Phân loại lỗi trước presenter, telemetry riêng |
| Test presenter bằng ảnh screenshot duy nhất | Khó định vị lỗi ánh xạ, test chậm/brittle | Unit test result → view model, UI test cho layout riêng |

### 14.1. Trường hợp “không có dữ liệu” có thể vẫn cần hành động

Một empty state hữu ích thường trả lời được ba câu hỏi:

1. **Hiện tại đang thiếu điều gì?** Ví dụ chưa có bài hoàn thành, chưa có chứng chỉ, không có kết quả phù hợp bộ lọc.
2. **Vì sao lại như vậy?** Chỉ nêu nguyên nhân đã xác minh, không bịa lý do.
3. **Người dùng nên làm gì tiếp?** Xem nội dung khóa, thay bộ lọc, quay về danh sách hoặc không cần hành động.

Không phải empty state nào cũng cần CTA; nếu không có hành động hợp lệ, một thông điệp rõ ràng tốt hơn nút giả. Presenter nên đưa action theo khả năng thực sự của sản phẩm, còn renderer thực hiện việc điều hướng bằng router đáng tin cậy.

### 14.2. Không nên gộp trạng thái để giảm số nhánh

Việc gom tất cả `NOT_FOUND`, `FORBIDDEN`, `UNAVAILABLE` thành `ERROR` có thể giúp UI có ít nhánh hơn, nhưng làm mất thông tin quan trọng. Nếu API/security policy quyết định 403 và 404 dùng cùng bản sao giao diện, có thể dùng một thông điệp chung cho hai trường hợp; song **hợp đồng bên trong vẫn cần đủ thông tin** để xử lý quyền, log, metrics và test theo yêu cầu.

## 15. Quy trình thiết kế presenter nhất quán từ use case

**Bước 1 — Liệt kê kết quả có nghĩa của use case.** Viết rõ `FOUND`, `NOT_FOUND`, `FORBIDDEN` và các lỗi đã chuẩn hóa. Đừng bắt đầu bằng một JSON body trống.

**Bước 2 — Lập bảng chuyển kết quả sang trạng thái hiển thị.** Với từng kết quả, xác định tiêu đề, nội dung, mức độ nghiêm trọng, CTA, thông báo tiếp cận và HTTP status nếu dùng web.

**Bước 3 — Phân biệt loading với kết quả nghiệp vụ.** Loading nằm ở lifecycle của request UI; pending/accepted là trạng thái thật của workflow nếu ứng dụng có.

**Bước 4 — Định nghĩa view model có kiểu rõ.** Dùng discriminated union để trạng thái nào có danh sách, trạng thái nào có action hoặc retry flag. Tránh 20 field tùy chọn dùng không có quy tắc.

**Bước 5 — Tạo presenter thuần mapping.** Nhận result/context có dữ liệu đủ và trả view model; không gọi database, không viết điều kiện học thuật.

**Bước 6 — Chuẩn hóa locale/timezone và copy.** Dùng translation resource có kiểm soát, các đơn vị đúng và thông điệp không tiết lộ dữ liệu kỹ thuật.

**Bước 7 — Dựng renderer/controller theo kênh.** HTTP status, JSON, CSS, component tree, focus và ARIA thuộc lớp giao diện. CLI và mobile có thể dùng presenter phù hợp riêng.

**Bước 8 — Viết unit test cho từng trạng thái.** Thành công có dữ liệu, rỗng hợp lệ, không tìm thấy, không có quyền, lỗi phụ thuộc, locale khác và input bất thường.

**Bước 9 — Bổ sung integration/contract tests.** Kiểm dữ liệu trả thật từ adapter, mapping HTTP, authentication, HTML text escaping, navigation và accessibility của UI.

**Bước 10 — Review khả năng đổi giao diện.** Nếu chuyển HTTP JSON sang mobile hoặc thay framework front-end mà domain/use case không phải đổi, boundary có giá trị. Nếu chính sách nghiệp vụ đổi, cập nhật result contract có chủ đích và giữ mapping exhaustive.

## 16. Bài tập thực hành: presenter cho yêu cầu cấp chứng chỉ

Một nền tảng học tập cho phép học viên yêu cầu chứng chỉ. Backend có ba kết quả nghiệp vụ:

- `ACCEPTED_FOR_PROCESSING`: yêu cầu được ghi bền vững và đang đợi worker phát hành PDF.
- `ALREADY_ISSUED`: chứng chỉ đã tồn tại và có thể mở thông tin chứng chỉ.
- `NOT_ELIGIBLE`: học viên chưa đáp ứng điều kiện.

Ngoài ra, `CertificateServiceUnavailableError` biểu diễn lỗi kết nối đã chuẩn hóa. Khi người học bấm gửi yêu cầu lần đầu, UI hiển thị trạng thái loading; sau khi nhận `ACCEPTED_FOR_PROCESSING`, nó phải hiển thị pending thật, không tiếp tục spinner vô hạn và cũng không báo “Đã cấp chứng chỉ”.

### 16.1. Yêu cầu bài tập

1. Thiết kế union `CertificateViewModel` có trạng thái `pending`, `issued`, `not_eligible` và `temporarily_unavailable`.
2. Quy định thông điệp tiếng Việt cho từng trạng thái và nội dung hỗ trợ đọc màn hình.
3. Trả `requestId` cho pending nhưng chỉ hiện download link khi kết quả khẳng định chứng chỉ đã phát hành.
4. Map HTTP status 202, 200, 409 (hoặc 422 theo contract) và 503, không cho use case import HTTP constants.
5. Viết unit test presenter xác minh `ACCEPTED_FOR_PROCESSING` **không** có download link và `ALREADY_ISSUED` **không** bị gắn nhãn pending.
6. Đề xuất xử lý khi người dùng đã gửi request nhưng connection mất trước khi nhận response, tránh lặp một thao tác chưa chắc đã commit.
7. Chỉ ra test nào kiểm chứng tính hợp lệ của download URL, test nào kiểm chứng webhook/worker có thể gửi kết quả trùng.

### 16.2. Hướng giải tham khảo

```ts
// certificates/adapters/presenter/certificate-presenter.ts
export type CertificateResult =
  | Readonly<{
      kind: "ACCEPTED_FOR_PROCESSING";
      requestId: string;
    }>
  | Readonly<{
      kind: "ALREADY_ISSUED";
      certificateId: string;
    }>
  | Readonly<{ kind: "NOT_ELIGIBLE" }>;

export type CertificateViewModel =
  | Readonly<{
      kind: "pending";
      heading: string;
      requestId: string;
    }>
  | Readonly<{
      kind: "issued";
      heading: string;
      certificateId: string;
      detailsHref: string;
    }>
  | Readonly<{ kind: "not_eligible"; heading: string }>
  | Readonly<{
      kind: "temporarily_unavailable";
      heading: string;
    }>;

export function presentCertificate(
  result: CertificateResult
): CertificateViewModel {
  switch (result.kind) {
    case "ACCEPTED_FOR_PROCESSING":
      return {
        kind: "pending",
        heading: "Yêu cầu đã được ghi nhận và đang xử lý",
        requestId: result.requestId
      };
    case "ALREADY_ISSUED":
      return {
        kind: "issued",
        heading: "Chứng chỉ đã được phát hành",
        certificateId: result.certificateId,
        detailsHref:
          "/certificates/" + encodeURIComponent(result.certificateId)
      };
    case "NOT_ELIGIBLE":
      return {
        kind: "not_eligible",
        heading: "Bạn chưa đáp ứng điều kiện cấp chứng chỉ"
      };
    default:
      return assertNeverCertificate(result);
  }
}

function assertNeverCertificate(value: never): never {
  throw new Error("Unknown certificate result: " + JSON.stringify(value));
}
```

Đoạn mã là ví dụ thiết kế presenter; loại `CertificateResult` thuộc application trong dự án thật và nên **import** vào file presenter thay vì định nghĩa lại trong adapter. Tại đây chúng được đặt chung để có thể đọc liên tục. Đường dẫn `detailsHref` là **route nội bộ do ứng dụng kiểm soát**, không phải URL tùy ý do nhà cung cấp gửi. Việc xác minh quyền khi mở chứng chỉ vẫn phải thực hiện trên server.

### 16.3. Test quan trọng cho bài tập

```ts
import { strict as assert } from "node:assert";
import { test } from "node:test";

test("pending không tạo link như đã phát hành", () => {
  const view = presentCertificate({
    kind: "ACCEPTED_FOR_PROCESSING",
    requestId: "req-42"
  });
  assert.deepEqual(view, {
    kind: "pending",
    heading: "Yêu cầu đã được ghi nhận và đang xử lý",
    requestId: "req-42"
  });
  assert.equal("detailsHref" in view, false);
});

test("đã phát hành chỉ mở route chi tiết chứng chỉ hợp lệ", () => {
  const view = presentCertificate({
    kind: "ALREADY_ISSUED",
    certificateId: "cert-123"
  });
  assert.equal(view.kind, "issued");
  if (view.kind === "issued") {
    assert.equal(view.detailsHref, "/certificates/cert-123");
  }
});
```

Nếu lỗi dịch vụ đã được nhận diện, controller hoặc error presenter tạo `temporarily_unavailable`; không gọi `presentCertificate({kind:"NOT_ELIGIBLE"})` để giấu lỗi. Khi worker phát hành PDF hoàn tất, hệ thống trạng thái có thể được tra lại bằng request ID thật. Nếu phản hồi ban đầu bị mất, client cần truy vấn trạng thái/receipt hoặc dùng idempotency key theo contract, không tự động gửi một yêu cầu cấp mới không kiểm soát.

## 17. Checklist trước khi chốt presenter

- **Ý nghĩa:** Có phân biệt thành công có dữ liệu, thành công rỗng, không tìm thấy, không có quyền và unavailable không?
- **Nguồn sự thật:** Presenter có chỉ diễn đạt kết quả use case, không tự sửa dữ kiện/ngưỡng nghiệp vụ?
- **Loading/Pending:** Có phân biệt trạng thái request đang tải với tác vụ nghiệp vụ đã ghi nhận nhưng chưa xong?
- **View model:** Có dùng trường `kind` và các field phù hợp từng variant thay vì một đối tượng nhiều `null`?
- **Thông điệp:** Từ ngữ có rõ nghĩa với người học và thống nhất giữa các kênh không?
- **Empty CTA:** Có hướng hành động tiếp theo nếu thực sự khả dụng, không gắn nút chết hoặc hành động nguy hiểm?
- **Bảo mật:** Không đưa token, stack trace, SQL query hoặc thông tin resource bị từ chối vào view?
- **Ngôn ngữ:** Locale, số, ngày và timezone có được xử lý ở biên trình bày, không hardcode trong domain?
- **Khả năng tiếp cận:** Heading, tên action, live announcement, error alert và focus có được renderer kiểm tra?
- **Hợp đồng HTTP:** Trạng thái empty hợp lệ có được trả thành công, lỗi dependency có được phân biệt với 404?
- **Chống trùng:** Retry của thao tác ghi có được quyết định bởi workflow/idempotency thay vì presenter tự bật?
- **Kiểm thử:** Unit test mỗi variant, contract test adapter, HTTP integration và UI accessibility test đã được phân định?
- **Dependency Rule:** Domain/application không import framework, Presenter class hay view component?
- **Mở rộng:** Thêm một result mới có tạo tín hiệu type-check/test để cập nhật presenter, không âm thầm rơi vào nhánh sai?

## 18. Kết luận

Trong Clean Architecture, **presenter** làm nhiệm vụ chuyển kết quả use case thành ngôn ngữ có thể quan sát và hành động được đối với người dùng. Một presenter tốt không chỉ “format JSON” hay “đổi màu thông báo”: nó xác lập sự nhất quán giữa **thành công, danh sách rỗng hợp lệ, không tìm thấy, không có quyền, lỗi tạm thời và trạng thái đang xử lý**.

Use case và domain quyết định sự thật nghiệp vụ; outbound adapter cung cấp dữ kiện đúng; presenter tạo view model có ngữ nghĩa; controller/renderer chuyển tiếp thành HTTP/HTML/CLI và quản lý tương tác của giao diện. Giữ các phụ thuộc theo hướng từ vòng ngoài vào hợp đồng phía trong giúp thay framework, thiết kế UI hoặc nhà cung cấp dữ liệu mà không sao chép hay làm lệch chính sách.

Khi kiểm thử, hãy đưa một result xác định vào presenter và quan sát view model: **FOUND với danh sách rỗng phải khác NOT_FOUND; timeout phải khác chưa có bài hoàn thành; PENDING phải khác ISSUED**. Khi các khác biệt ấy được bảo vệ bằng type, test và thông điệp rõ ràng, người dùng sẽ nhận được trạng thái đáng tin thay vì một trang “rỗng” có thể mang nhiều nghĩa.

Câu hỏi tự review cuối cùng: **“Nếu chỉ nhìn kết quả mà use case trả về, presenter có thể tạo một trạng thái hiển thị đúng, an toàn, dễ hiểu, có hành động phù hợp và không tự quyết định lại nghiệp vụ hay không?”**
