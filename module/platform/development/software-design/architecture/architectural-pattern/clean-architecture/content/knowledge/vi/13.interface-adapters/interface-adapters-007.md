# Phân biệt adapter thực thi hợp đồng với facade che giấu hệ thống con

## 1. Hai lớp đều “bọc” hệ thống bên ngoài, nhưng bọc để làm gì?

Một nền tảng đào tạo cần xác định học viên **đã đạt một khóa học hay chưa** để cho phép yêu cầu chứng chỉ. Kết quả học tập được quản lý bởi một hệ thống LMS của nhà cung cấp. Để lấy lịch sử học, client phải lấy access token, gửi nhiều yêu cầu phân trang và diễn giải các mã kết quả như `P`, `F` và `W`.

Nhóm phát triển đề xuất hai tên lớp:

- `LearningHubFacade`: cung cấp một phương thức lấy toàn bộ dòng kết quả học, che các bước lấy token và phân trang của bộ SDK.
- `LearningHubCourseAttemptAdapter`: hiện thực hợp đồng `CourseAttemptHistory` mà use case yêu cầu, chuyển dữ liệu và mã trạng thái của LMS sang mô hình ứng dụng.

Cả hai đều làm lớp trung gian. Tuy nhiên, chúng giải quyết **hai vấn đề thiết kế khác nhau**:

**Adapter** giúp **một thành phần thực thi hợp đồng mà phía sử dụng đang mong đợi**. Trong Clean Architecture, một outbound adapter thường hiện thực *port do ứng dụng sở hữu* và chuyển đổi lời gọi, dữ liệu, lỗi qua ranh giới. Inbound adapter chuyển HTTP, CLI hoặc event thành input port của use case.

**Facade** giúp **đơn giản hóa việc sử dụng một hệ thống con** bằng một giao diện thuận tiện, che các lớp/phương thức và trình tự sử dụng bên trong hệ thống con đó. Facade có thể vẫn nói ngôn ngữ của nhà cung cấp; bản thân nó không bảo đảm hợp đồng thuộc về ứng dụng hay phụ thuộc mã nguồn đã được đảo chiều.

> **Điểm cốt lõi:** Adapter nhấn mạnh **tương thích với hợp đồng cần thực thi**; facade nhấn mạnh **giảm độ phức tạp khi tiếp cận một subsystem**. Chúng có thể cùng xuất hiện, có thể do cùng một lớp đảm nhiệm nếu hợp lý, nhưng không phải hai tên gọi luôn thay thế được cho nhau.

Đối với Clean Architecture, câu hỏi quan trọng nhất không phải “đã có lớp wrapper chưa?”, mà là: **“Chính sách bên trong có thể giữ nguyên khi thay SDK, cơ sở dữ liệu hoặc framework bên ngoài không?”**

## 2. Định nghĩa dưới góc nhìn intent, trách nhiệm và quyền sở hữu

### 2.1. Adapter: khớp giao diện được phía sử dụng mong đợi

Trong mẫu thiết kế Adapter, phía gọi mong chờ một giao diện (*target*), trong khi hệ thống được tái sử dụng (*adaptee*) có giao diện khác. Adapter dịch các thao tác giữa hai bên.

Ví dụ, application định nghĩa:

```ts
interface CourseAttemptHistory {
  findAttempts(learnerId: string, courseId: string):
    Promise<readonly CourseAttempt[]>;
}
```

Nhưng SDK của LMS chỉ có `fetchResultsPage(token, learnerRef, courseRef, cursor)`. Một adapter có thể hiện thực `findAttempts` bằng cách dùng SDK, chuẩn hóa các trường và trả về kiểu `CourseAttempt` mà application hiểu.

Trong **Clean Architecture**, hướng phụ thuộc mã nguồn đặc biệt quan trọng: port nằm ở phía ứng dụng, còn adapter nằm ở vòng ngoài. Adapter import hợp đồng port; port không import class SDK hoặc adapter.

### 2.2. Facade: một lối vào thuận tiện cho cả hệ thống con

Facade là một giao diện bậc cao che nhiều đối tượng và thao tác của subsystem. Ví dụ, phía dưới có `VendorAuthClient`, `VendorAttemptClient` và cơ chế phân trang. Facade đưa ra:

```ts
interface VendorLearningFacade {
  getAllAttemptRows(
    learnerRef: string,
    courseRef: string
  ): Promise<readonly VendorAttemptRow[]>;
}
```

Người gọi không cần biết mỗi lần lấy dữ liệu phải lấy token, quản lý cursor và ghép trang. Nhưng nếu facade vẫn trả `VendorAttemptRow` với `result_code: "P"`, nó vẫn là một **giao diện thuận tiện theo ngôn ngữ nhà cung cấp**, chưa phải hợp đồng application.

### 2.3. Bảng đối chiếu

| Khía cạnh | Adapter | Facade |
| --- | --- | --- |
| **Mục đích chính** | Làm cho một nguồn/công nghệ thực thi interface mà consumer cần | Cung cấp lối vào đơn giản cho một subsystem có nhiều bước/thành phần |
| **Động lực thiết kế** | Hai giao diện không khớp về tên, kiểu, ngữ nghĩa hoặc chiều phụ thuộc | Người dùng subsystem phải biết quá nhiều lớp, lời gọi và thứ tự |
| **Hợp đồng phía trên** | Thường do phía sử dụng/ứng dụng sở hữu trong Ports & Adapters | Thường được thiết kế để thuận tiện khi sử dụng subsystem; không bắt buộc do core sở hữu |
| **Đối tượng phía dưới** | Có thể là một SDK, cơ sở dữ liệu, client hoặc facade | Thường nhiều API/client/lớp nội bộ; cũng có thể đơn giản hơn |
| **Chuyển đổi ngữ nghĩa** | Rất thường cần, đặc biệt ở anti-corruption boundary | Có thể làm nhưng không phải điều kiện định nghĩa |
| **Dependency Rule** | Có thể thực thi hướng phụ thuộc ngoài → port trong | Không tự tạo hướng phụ thuộc đúng nếu core vẫn import facade vendor |
| **Giảm phức tạp sử dụng** | Có thể có, không phải mục tiêu bắt buộc | Là mục tiêu chính |
| **Test chủ đạo** | Contract test: implementation thực thi đúng port? | Test điều phối: ẩn đúng các bước của subsystem? |
| **Đổi nhà cung cấp** | Core giữ được hợp đồng nếu ngữ nghĩa ứng dụng không đổi | Các client của facade có thể vẫn bị đổi theo vendor |

Từ “adapter” trong Clean Architecture rộng hơn GoF Adapter thuần túy: controller/presenter cũng là **interface adapters** vì chúng chuyển đổi qua boundary. Không phải mọi lớp adapter đều cần khai báo `implements SomeInterface`; điều quan trọng là trách nhiệm và hướng phụ thuộc.

## 3. “Wrapper” hoặc “gateway” không trả lời được đây là mẫu nào

Các tên `Wrapper`, `Gateway`, `Client`, `Service` chỉ gợi ý cách tổ chức. Chúng chưa chứng minh một lớp là adapter hay facade.

Ví dụ:

```ts
// Wrapper: chưa rõ hợp đồng thuộc về ai, không bảo vệ core.
class LearningClientWrapper {
  constructor(private sdk: VendorLearningSdk) {}

  async fetchResults(req: VendorFetchResultsRequest) {
    return this.sdk.fetchResults(req);
  }
}
```

Nếu use case phụ thuộc `VendorFetchResultsRequest` và nhận thẳng DTO của SDK, việc thêm một wrapper không làm giảm coupling với nhà cung cấp.

Ngược lại:

```ts
// Hợp đồng application không nhắc tới SDK.
interface CourseAttemptHistory {
  findAttempts(learnerId: string, courseId: string):
    Promise<readonly CourseAttempt[]>;
}
```

Khi adapter hiện thực hợp đồng này và hoàn toàn giữ kiểu vendor ở bên ngoài, ranh giới có ích hơn một wrapper chỉ đổi tên phương thức.

### 3.1. Có thể một lớp vừa là adapter vừa là facade không?

**Có.** Một lớp trực tiếp hiện thực `CourseAttemptHistory`, đồng thời tự lấy token, phân trang và chuyển mã kết quả, có thể vừa đáp ứng port vừa che subsystem.

Điều này **không nhất thiết sai** với một tích hợp nhỏ. Chỉ nên tách thành hai lớp khi có một lý do rõ:

- Quy trình làm việc với SDK đủ phức tạp để cần kiểm thử/bảo trì riêng.
- Nhiều adapter khác nhau cùng cần cơ chế phân trang, xác thực hoặc làm việc với provider.
- Quy tắc ánh xạ sang application thay đổi độc lập với cách giao tiếp SDK.
- Nhóm cần thay nhà cung cấp mà vẫn giữ port và domain ổn định.

Nếu facade chỉ gọi đúng một phương thức của client mà không giảm phức tạp, tách riêng nó có thể chỉ tạo thêm tầng gián tiếp không có giá trị.

### 3.2. Facade không phải nơi để giấu tất cả quyết định nghiệp vụ

Nếu `LearningHubFacade` bắt đầu quyết định “học viên đủ điều kiện cấp chứng chỉ” theo ngưỡng điểm và chính sách của nền tảng, thì facade đã làm thay entity/domain policy. Khi đổi nguồn dữ liệu LMS, nguy cơ quy tắc bị sao chép hoặc thay đổi không chủ đích tăng lên.

Facade nên che **thứ tự sử dụng subsystem**, ví dụ lấy token và lặp qua các trang. Domain nên quyết định **kết quả nào là đạt** theo yêu cầu nghiệp vụ. Adapter có nhiệm vụ **đổi biểu diễn của nhà cung cấp sang khái niệm mà domain hiểu**.

## 4. Ví dụ xuyên suốt: xác nhận điều kiện cấp chứng chỉ

Một use case cho phép học viên tra cứu mình đã đủ điều kiện yêu cầu chứng chỉ cho một khóa học hay chưa.

**Yêu cầu nghiệp vụ của ví dụ:**

1. Chỉ xét hồ sơ tiến độ của học viên đã được xác thực.
2. Một khóa học được xem là đã đạt nếu có **ít nhất một lần thi/đánh giá được xác nhận `PASSED`**.
3. Kết quả `FAILED` hoặc `IN_PROGRESS` không đủ điều kiện; không có lịch sử đánh giá cũng không đủ điều kiện.
4. Nếu không đọc được dữ liệu từ LMS, use case **không được giả vờ kết luận `NOT_ELIGIBLE`**.
5. Luồng này chỉ **kiểm tra điều kiện**, không phát hành PDF và không lưu một chứng chỉ mới.

**Giả định về provider** trong ví dụ: API trả các dòng có `learner_ref`, `course_ref`, `attempt_ref` và `result_code` với `P` = passed, `F` = failed, `W` = in progress. Những mã và ý nghĩa này là hợp đồng minh họa, không thể áp dụng cho một LMS khác nếu chưa xác minh tài liệu của nhà cung cấp.

### 4.1. Dữ liệu từ ba góc nhìn

| Góc nhìn | Kiểu dữ liệu | Trách nhiệm |
| --- | --- | --- |
| **Provider** | `VendorAttemptRow { learner_ref, course_ref, attempt_ref, result_code }` | Hợp đồng HTTP/SDK của LMS |
| **Application/domain** | `CourseAttempt { learnerId, courseId, attemptId, outcome }` | Ngôn ngữ độc lập công nghệ của ứng dụng |
| **Use case** | `CheckCertificateEligibility.execute({ learnerId, courseId })` | Yêu cầu ứng dụng đánh giá điều kiện |

Facade có thể trả dữ liệu provider dưới dạng `VendorAttemptRow[]`. Adapter hiện thực port và trả `CourseAttempt[]`. Domain policy áp dụng quy tắc “có ít nhất một kết quả đạt”.

### 4.2. Sơ đồ phân lớp và phụ thuộc

```mermaid
flowchart LR
    CLIENT["HTTP / CLI"] --> INBOUND["Inbound adapter"]
    INBOUND --> IP["Input port<br/>CheckCertificateEligibility"]
    UC["Application interactor"] --> IP
    UC --> OP["Output port<br/>CourseAttemptHistory"]
    UC --> DP["Domain policy<br/>hasPassingAttempt"]
    ADAPTER["LearningHubCourseAttemptAdapter"] --> OP
    ADAPTER --> FACADE["LearningHubFacade"]
    FACADE --> AUTH["VendorAuthClient"]
    FACADE --> ATTEMPTS["VendorAttemptClient"]
    ROOT["Composition root"] --> INBOUND
    ROOT --> UC
    ROOT --> ADAPTER
    ROOT --> FACADE
```

Các mũi tên liền cho thấy **phụ thuộc mã nguồn**; ở runtime, application sẽ gọi adapter cụ thể qua port. Facade và SDK đều ở vòng ngoài, bên dưới adapter. Domain/application **không** import `LearningHubFacade`.

Không cần có đúng sơ đồ thư mục này để đạt Clean Architecture. Quan trọng là **port định nghĩa từ nhu cầu phía trong**, còn các lớp chứa SDK phụ thuộc vào port hoặc được composition root nối vào.

## 5. Bước đầu: khai báo port bằng ngôn ngữ ứng dụng

Ta bắt đầu từ *điều use case cần*, không từ danh sách endpoint LMS cung cấp. Trước hết, định nghĩa dữ liệu và quy tắc ở domain để tránh tình trạng domain phải import type từ tầng application.

### 5.1. Domain sở hữu ngữ nghĩa và quy tắc

```ts
// certificates/domain/course-attempt.ts
export type AttemptOutcome =
  | "PASSED"
  | "FAILED"
  | "IN_PROGRESS";

export type CourseAttempt = Readonly<{
  learnerId: string;
  courseId: string;
  attemptId: string;
  outcome: AttemptOutcome;
}>;

export function hasPassingAttempt(
  attempts: readonly CourseAttempt[]
): boolean {
  return attempts.some((attempt) => attempt.outcome === "PASSED");
}
```

Quy tắc nghiệp vụ “chỉ cần có một lần đạt” nằm trong hàm domain thuần túy. Nó không yêu cầu SDK, token, HTTP hay phân trang.

### 5.2. Application port nhập kiểu domain và diễn đạt nhu cầu I/O

```ts
// certificates/application/ports/course-attempt-history.ts
import { type CourseAttempt } from
  "../../domain/course-attempt";

export interface CourseAttemptHistory {
  findAttempts(
    learnerId: string,
    courseId: string
  ): Promise<readonly CourseAttempt[]>;
}

export class CourseAttemptSourceUnavailableError extends Error {
  constructor() {
    super("Course attempt source is unavailable");
  }
}

export class CourseAttemptDataError extends Error {
  constructor() {
    super("Course attempt source returned invalid data");
  }
}
```

Hợp đồng này không nhận token, cursor hay số trang. Từng lần đánh giá được biểu diễn bằng một mã ID và trạng thái có ý nghĩa đối với nền tảng học tập. Nếu provider đổi `result_code` thành `evaluation_status` hoặc chuyển REST sang gRPC, core không cần đổi chỉ vì thay giao thức.

**Vì sao trả danh sách thay vì `hasPassed(): boolean`?** Ví dụ muốn đặt quy tắc “chỉ cần một lần đạt” trong **domain policy**, tránh để adapter quyết định cách diễn giải lịch sử học. Một ứng dụng khác có thể yêu cầu chỉ tính lần thi mới nhất hoặc một chứng chỉ đạt mức điểm tối thiểu; đó là yêu cầu nghiệp vụ mới. Nếu hợp đồng chỉ cần một kết quả boolean theo một ý nghĩa đã được xác nhận và provider chịu trách nhiệm xét chính sách đó, một port hẹp hơn cũng có thể phù hợp.

Hai file trên giữ **Dependency Rule**: domain không import application; application import model của domain; adapter ở vòng ngoài import interface application và kiểu domain khi ánh xạ dữ liệu.

## 6. Facade: che trình tự sử dụng subsystem của nhà cung cấp

Giả sử SDK LMS có hai thành phần:

- `VendorAuthClient.getAccessToken()` để lấy token cho lời gọi service-to-service.
- `VendorAttemptClient.listPage(...)` để lấy một trang lịch sử kết quả.

Hệ thống trả `nextCursor` khi còn trang. Người dùng subsystem không cần biết cách ghép trang và xử lý cursor. Đó là công việc thích hợp cho facade.

### 6.1. Kiểu dữ liệu của provider chỉ xuất hiện ở vòng ngoài

```ts
// certificates/adapters/learninghub/vendor-learning-facade.ts
export type VendorAttemptRow = Readonly<{
  learner_ref: string;
  course_ref: string;
  attempt_ref: string;
  result_code: string;
}>;

export type VendorAttemptPage = Readonly<{
  items: readonly VendorAttemptRow[];
  nextCursor: string | null;
}>;

export interface VendorAuthClient {
  getAccessToken(): Promise<string>;
}

export interface VendorAttemptClient {
  listPage(query: Readonly<{
    accessToken: string;
    learnerRef: string;
    courseRef: string;
    cursor: string | null;
  }>): Promise<VendorAttemptPage>;
}

export class VendorProtocolError extends Error {
  constructor() {
    super("Invalid learning provider paging response");
  }
}
```

Vì đây là **hợp đồng của tầng adapter/facade với vendor**, các tên có `Vendor`, `learner_ref` và `result_code` là hợp lý. Nhưng đừng đưa những kiểu này vào `CourseAttemptHistory` hoặc tham số của use case.

### 6.2. Facade điều phối auth và phân trang

```ts
// certificates/adapters/learninghub/vendor-learning-facade.ts (tiếp)
export class LearningHubFacade {
  constructor(
    private readonly auth: VendorAuthClient,
    private readonly attempts: VendorAttemptClient,
    private readonly maxPages = 50
  ) {
    if (!Number.isSafeInteger(maxPages) || maxPages < 1) {
      throw new Error("maxPages must be a positive integer");
    }
  }

  async getAllAttemptRows(
    learnerRef: string,
    courseRef: string
  ): Promise<readonly VendorAttemptRow[]> {
    const accessToken = await this.auth.getAccessToken();
    const records: VendorAttemptRow[] = [];
    const seenCursors = new Set<string>();
    let cursor: string | null = null;

    for (let pageIndex = 0; pageIndex < this.maxPages; pageIndex++) {
      const page = await this.attempts.listPage({
        accessToken,
        learnerRef,
        courseRef,
        cursor
      });

      // Kiểm tra tối thiểu để không tạo kết quả thiếu/trùng
      // khi hợp đồng phân trang của provider bị vi phạm.
      if (!Array.isArray(page.items)) {
        throw new VendorProtocolError();
      }
      records.push(...page.items);

      if (page.nextCursor === null) return records;
      if (
        typeof page.nextCursor !== "string" ||
        !page.nextCursor.trim() ||
        seenCursors.has(page.nextCursor)
      ) {
        throw new VendorProtocolError();
      }
      seenCursors.add(page.nextCursor);
      cursor = page.nextCursor;
    }

    // Không được trả kết quả không đầy đủ như thể đã lấy toàn bộ.
    throw new VendorProtocolError();
  }
}
```

Facade này **giảm độ phức tạp sử dụng subsystem**: người gọi không phải tự lấy token, quản lý cursor, nối trang hoặc phát hiện cursor lặp. Nó **chưa** chuyển kết quả `P/F/W` thành `PASSED/FAILED/IN_PROGRESS`.

Ở một tích hợp thật, transport client còn phải kiểm tra dữ liệu JSON `unknown` trước khi biến thành `VendorAttemptPage`, đồng thời xử lý 401, refresh token, timeout, rate limit và retry theo hợp đồng provider. Ví dụ trên chỉ hiện thực auth + pagination + giới hạn số trang; không khẳng định tự có refresh/retry hay xác thực mọi field runtime.

### 6.3. Vì sao facade không tự động là adapter của application?

Xem chữ ký:

```ts
getAllAttemptRows(
  learnerRef: string,
  courseRef: string
): Promise<readonly VendorAttemptRow[]>
```

Giao diện vẫn trả về kiểu `VendorAttemptRow`. Nó thuận tiện hơn SDK gốc, nhưng **không khớp** port application trả `CourseAttempt[]`. Nếu application import facade, nó phải hiểu `result_code`, `learner_ref` và `attempt_ref`. Khi nhà cung cấp thay đổi dữ liệu, use case bị ảnh hưởng dù facade đã che phần phân trang.

Chính sự khác nhau giữa **tiện lợi khi dùng subsystem** và **bảo vệ hợp đồng application** là lý do có thể cần adapter phía trên facade.

## 7. Adapter: thực thi port và chuyển ngữ nghĩa qua ranh giới

Adapter biết hai thế giới:

- **Bên trong:** `CourseAttemptHistory`, `CourseAttempt` và lỗi đã chuẩn hóa do application sở hữu.
- **Bên ngoài:** `LearningHubFacade`, `VendorAttemptRow`, các mã `P/F/W` và lỗi kết nối/protocol của vendor.

Nó thực thi hợp đồng nội bộ nhưng không tạo ra quy tắc “có ít nhất một kết quả đạt” thay domain policy.

### 7.1. Ánh xạ dữ liệu có kiểm tra

```ts
// certificates/adapters/learninghub/course-attempt-adapter.ts
import {
  type CourseAttempt
} from "../../domain/course-attempt";
import {
  type CourseAttemptHistory,
  CourseAttemptDataError,
  CourseAttemptSourceUnavailableError
} from "../../application/ports/course-attempt-history";
import {
  LearningHubFacade,
  VendorProtocolError,
  type VendorAttemptRow
} from "./vendor-learning-facade";

function toAttempt(
  row: VendorAttemptRow,
  learnerId: string,
  courseId: string
): CourseAttempt {
  if (
    !row ||
    typeof row.learner_ref !== "string" ||
    typeof row.course_ref !== "string" ||
    typeof row.attempt_ref !== "string" ||
    typeof row.result_code !== "string" ||
    row.learner_ref !== learnerId ||
    row.course_ref !== courseId ||
    !row.attempt_ref.trim()
  ) {
    throw new CourseAttemptDataError();
  }

  switch (row.result_code) {
    case "P":
      return {
        learnerId,
        courseId,
        attemptId: row.attempt_ref,
        outcome: "PASSED"
      };
    case "F":
      return {
        learnerId,
        courseId,
        attemptId: row.attempt_ref,
        outcome: "FAILED"
      };
    case "W":
      return {
        learnerId,
        courseId,
        attemptId: row.attempt_ref,
        outcome: "IN_PROGRESS"
      };
    default:
      // Provider đổi enum: không được âm thầm coi là FAILED.
      throw new CourseAttemptDataError();
  }
}

export class LearningHubCourseAttemptAdapter
  implements CourseAttemptHistory {
  constructor(private readonly facade: LearningHubFacade) {}

  async findAttempts(
    learnerId: string,
    courseId: string
  ): Promise<readonly CourseAttempt[]> {
    let rows: readonly VendorAttemptRow[];
    try {
      rows = await this.facade.getAllAttemptRows(
        learnerId,
        courseId
      );
    } catch (error) {
      if (error instanceof VendorProtocolError) {
        throw new CourseAttemptDataError();
      }
      // Lỗi network/auth/quota của provider được chuẩn hóa.
      // Adapter thực tế nên phân loại retryable/non-retryable chi tiết hơn.
      throw new CourseAttemptSourceUnavailableError();
    }

    return rows.map((row) => toAttempt(row, learnerId, courseId));
  }
}
```

**Nhiệm vụ thực sự của adapter này:**

1. **Hiện thực port** `CourseAttemptHistory` do application định nghĩa.
2. **Chuyển tên trường** `learner_ref` → `learnerId`, `attempt_ref` → `attemptId`.
3. **Chuyển mã có ngữ nghĩa được xác nhận** `P/F/W` → `PASSED/FAILED/IN_PROGRESS`.
4. **Xác minh dữ liệu được trả đúng học viên/khóa học yêu cầu**, thay vì vô tình trộn lịch sử của người khác.
5. **Phân biệt lỗi provider** với tình huống nghiệp vụ “học viên chưa có kết quả đạt”.
6. **Không trả vendor DTO** ra application.

Lớp không biết “một lần PASSED là đủ điều kiện cấp chứng chỉ”. Đó là **domain policy**, vì quy tắc có thể thay đổi theo nghiệp vụ mà không liên quan nhà cung cấp.

### 7.2. Không được âm thầm làm mất thông tin nghiệp vụ

Nếu provider bổ sung trạng thái `R` = revoked hoặc `X` = exempted, việc map chúng thành `FAILED` hoặc bỏ khỏi mảng chỉ để code tiếp tục chạy có thể làm sai quyết định.

Cần xác minh ngữ nghĩa:

- Nếu `R` có nghĩa kết quả đạt trước đây bị thu hồi, mô hình domain và chính sách đủ điều kiện có thể cần một trạng thái hoặc quy tắc mới.
- Nếu `X` là miễn học và được xét tương đương với hoàn thành, domain có thể cần thêm khái niệm `EXEMPTED`.
- Nếu trạng thái lạ là lỗi của hợp đồng provider, adapter nên báo lỗi dữ liệu thay vì trả một kết quả giả.

**Adapter không có quyền tự sáng tác chính sách để lấp khoảng trống của hợp đồng ngoài.** Khi thiếu thông tin, cần làm rõ yêu cầu và cập nhật test contract/provider.

### 7.3. Empty result, data error và network failure khác nhau

| Tình huống provider | Hành vi adapter | Hành vi use case |
| --- | --- | --- |
| Có danh sách rỗng được trả hợp lệ | Trả `[]` | Domain xác định chưa đủ điều kiện |
| Có một dòng `P` hợp lệ | Trả `CourseAttempt(outcome="PASSED")` | Domain quyết định đủ điều kiện |
| Có mã trạng thái chưa biết | Ném `CourseAttemptDataError` | Không tuyên bố “không đủ điều kiện” |
| Provider timeout hoặc 503 | Ném `CourseAttemptSourceUnavailableError` | Không đưa ra quyết định nghiệp vụ giả |
| Cursor lặp hoặc không lấy đủ trang | Ném `CourseAttemptDataError` | Không tính trên lịch sử thiếu |
| Trả dòng của học viên khác | Ném `CourseAttemptDataError` | Bảo vệ tính đúng và quyền riêng tư |

Đây là khác biệt giữa **dịch dữ liệu** và **đánh giá dữ liệu**. Domain không cần biết provider trả status 200 hay tên token; nó cần tin rằng port đã cung cấp dữ kiện có nghĩa.

## 8. Use case chỉ làm việc với port và domain

### 8.1. Input port của ứng dụng

```ts
// certificates/application/check-certificate-eligibility.ts
import {
  type CourseAttemptHistory
} from "./ports/course-attempt-history";
import {
  hasPassingAttempt
} from "../domain/course-attempt";

export type EligibilityCommand = Readonly<{
  learnerId: string;
  courseId: string;
}>;

export type EligibilityResult =
  | Readonly<{ kind: "ELIGIBLE" }>
  | Readonly<{ kind: "NOT_ELIGIBLE" }>;

export interface CheckCertificateEligibility {
  execute(input: EligibilityCommand): Promise<EligibilityResult>;
}

export class CheckCertificateEligibilityInteractor
  implements CheckCertificateEligibility {
  constructor(private readonly history: CourseAttemptHistory) {}

  async execute(input: EligibilityCommand): Promise<EligibilityResult> {
    if (!input.learnerId.trim() || !input.courseId.trim()) {
      throw new Error("Invalid eligibility command");
    }
    const attempts = await this.history.findAttempts(
      input.learnerId,
      input.courseId
    );
    return hasPassingAttempt(attempts)
      ? { kind: "ELIGIBLE" }
      : { kind: "NOT_ELIGIBLE" };
  }
}
```

Đây là một luồng **read-only**. Không phải mọi use case đều cần repository `save`. Việc cấp chứng chỉ thực tế sẽ cần một use case khác xử lý phiên bản điều kiện, idempotency, ghi yêu cầu phát hành, PDF và outbox; không nên dùng kết quả `ELIGIBLE` để ngầm khẳng định chứng chỉ đã phát hành.

Nếu hoàn cảnh nghiệp vụ yêu cầu kiểm tra cả quyền truy cập hoặc trạng thái khóa học, application có thể dùng thêm port tương ứng. Chính sách “đủ điều kiện” có thể chuyển thành một domain service khi kết hợp nhiều khái niệm độc lập.

### 8.2. Khi một facade bên ngoài bị thay thế

Giả sử LMS thay đổi từ một REST SDK sang một API gRPC với cách phân trang khác. Khi ấy:

- Facade hoặc client bên ngoài cần đổi cách gọi và gom trang.
- Adapter đổi mapping nếu mã trạng thái provider khác đi.
- Hợp đồng `CourseAttemptHistory` và domain `hasPassingAttempt` **có thể giữ nguyên** nếu ý nghĩa nghiệp vụ không đổi.
- Use case `CheckCertificateEligibilityInteractor` không cần import một kiểu gRPC.

Đó là kết quả cần tìm của Clean Architecture: **thay cơ chế ít ảnh hưởng đến chính sách**. Nếu chính sách học tập thay đổi, ví dụ chỉ chấp nhận kết quả đạt trong 12 tháng, domain và có thể port dữ liệu phải được sửa có chủ đích, chứ không cố giữ mã cũ bằng mọi giá.

## 9. Inbound adapter không nhất thiết cần facade

Trong Clean Architecture, khái niệm **interface adapters** gồm cả controller/presenter ở chiều vào. Một HTTP controller cũng là adapter vì nó chuyển từ ngôn ngữ HTTP sang input port.

```ts
// certificates/adapters/http/eligibility-controller.ts
import {
  type CheckCertificateEligibility,
  type EligibilityResult
} from "../../application/check-certificate-eligibility";
import {
  CourseAttemptDataError,
  CourseAttemptSourceUnavailableError
} from "../../application/ports/course-attempt-history";

type HttpRequest = Readonly<{
  authenticatedLearnerId: string | null;
  params: Readonly<{ courseId: unknown }>;
}>;

type HttpResponse = Readonly<{
  statusCode: number;
  body: unknown;
}>;

function toHttpResult(result: EligibilityResult): HttpResponse {
  return result.kind === "ELIGIBLE"
    ? { statusCode: 200, body: { eligible: true } }
    : { statusCode: 200, body: { eligible: false } };
}

export class EligibilityController {
  constructor(private readonly useCase: CheckCertificateEligibility) {}

  async get(request: HttpRequest): Promise<HttpResponse> {
    if (request.authenticatedLearnerId === null) {
      return {
        statusCode: 401,
        body: { error: "unauthenticated" }
      };
    }
    if (
      typeof request.params.courseId !== "string" ||
      !/^[A-Za-z0-9_-]{1,80}$/.test(request.params.courseId)
    ) {
      return {
        statusCode: 400,
        body: { error: "invalid_course_id" }
      };
    }

    try {
      const result = await this.useCase.execute({
        learnerId: request.authenticatedLearnerId,
        courseId: request.params.courseId
      });
      return toHttpResult(result);
    } catch (error) {
      if (error instanceof CourseAttemptSourceUnavailableError) {
        return {
          statusCode: 503,
          body: { error: "learning_source_unavailable" }
        };
      }
      if (error instanceof CourseAttemptDataError) {
        return {
          statusCode: 502,
          body: { error: "invalid_learning_source_response" }
        };
      }
      throw error; // Middleware lỗi chung xử lý, không lộ chi tiết SDK.
    }
  }
}
```

Controller không cần facade riêng vì việc lấy route parameter và tạo response ở đây đủ đơn giản. Nếu một giao diện UI phức tạp có nhiều bước tạo view model, có thể có presenter/facade trình bày, nhưng không bắt buộc.

### 9.1. Trust boundary: không tin learner ID từ client

Giả định `authenticatedLearnerId` được hệ thống xác thực cung cấp, **không phải giá trị user có thể gửi tùy ý trong query/header**. HTTP adapter thật phải lấy nó từ security context đã kiểm chứng và thiết lập quyền truy cập theo tenant/role.

Chỉ đổi HTTP request thành kiểu command không tự tạo bảo mật. Nếu người dùng có thể khai báo ID học viên khác, application cần chính sách authorization tương ứng. Không sử dụng facade hoặc adapter để giấu một lỗ hổng phân quyền.

## 10. Composition root: lắp adapter, facade và use case

Đường phụ thuộc thực tế:

```text
bootstrap
  ├── VendorAuthClient (SDK/client thật)
  ├── VendorAttemptClient (SDK/client thật)
  ├── LearningHubFacade(auth, attemptClient)
  ├── LearningHubCourseAttemptAdapter(facade)
  ├── CheckCertificateEligibilityInteractor(adapter)
  └── EligibilityController(interactor)
```

Code minh họa wiring:

```ts
// bootstrap/main.ts
const authClient = new VendorAuthHttpClient(authConfig);
const attemptClient = new VendorAttemptHttpClient(apiConfig);

const facade = new LearningHubFacade(authClient, attemptClient);
const history: CourseAttemptHistory =
  new LearningHubCourseAttemptAdapter(facade);
const eligibility: CheckCertificateEligibility =
  new CheckCertificateEligibilityInteractor(history);

const controller = new EligibilityController(eligibility);
```

Các concrete client, cấu hình và imports cần được cung cấp trong ứng dụng thật; đoạn trên minh họa **composition root**, không phải chương trình tự chạy. Có thể dùng DI container hoặc lắp ghép bằng `new`; Dependency Rule không yêu cầu một framework DI cụ thể.

Không nên để interactor tự gọi `new LearningHubFacade(new VendorAuthClient(...))`, vì như vậy ứng dụng import chi tiết nhà cung cấp. Với wiring như trên, facade có thể bị thay, nhưng hợp đồng application vẫn giữ được.

## 11. Kiểm thử: hai lớp có trọng tâm khác nhau

Một lợi ích của việc tách adapter khỏi facade là kiểm thử đúng từng loại cam kết.

### 11.1. Unit test facade: xác thực và phân trang được ẩn

```ts
// certificates/adapters/learninghub/vendor-learning-facade.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  LearningHubFacade,
  VendorProtocolError,
  type VendorAuthClient,
  type VendorAttemptClient
} from "./vendor-learning-facade";

test("facade lấy một token và ghép hai trang kết quả", async () => {
  let authCalls = 0;
  const cursors: (string | null)[] = [];

  const auth: VendorAuthClient = {
    getAccessToken: async () => {
      authCalls++;
      return "service-token";
    }
  };
  const attempts: VendorAttemptClient = {
    listPage: async (query) => {
      assert.equal(query.accessToken, "service-token");
      assert.equal(query.learnerRef, "learner-1");
      assert.equal(query.courseRef, "course-1");
      cursors.push(query.cursor);

      if (query.cursor === null) {
        return {
          items: [{
            learner_ref: "learner-1",
            course_ref: "course-1",
            attempt_ref: "a-1",
            result_code: "F"
          }],
          nextCursor: "cursor-2"
        };
      }
      return {
        items: [{
          learner_ref: "learner-1",
          course_ref: "course-1",
          attempt_ref: "a-2",
          result_code: "P"
        }],
        nextCursor: null
      };
    }
  };

  const result = await new LearningHubFacade(
    auth,
    attempts
  ).getAllAttemptRows("learner-1", "course-1");

  assert.equal(authCalls, 1);
  assert.deepEqual(cursors, [null, "cursor-2"]);
  assert.deepEqual(
    result.map((row) => row.attempt_ref),
    ["a-1", "a-2"]
  );
});

test("facade phát hiện cursor lặp thay vì trả lịch sử thiếu", async () => {
  const facade = new LearningHubFacade(
    { getAccessToken: async () => "token" },
    {
      listPage: async () => ({
        items: [],
        nextCursor: "same-cursor"
      })
    }
  );
  await assert.rejects(
    facade.getAllAttemptRows("learner-1", "course-1"),
    VendorProtocolError
  );
});
```

Các test này kiểm tra **lý do tồn tại của facade**: không để caller phải lặp token/cursor và không tạo lịch sử thiếu khi cursor gặp lỗi. Nó không kiểm tra học viên đủ điều kiện cấp chứng chỉ hay không.

### 11.2. Unit test adapter: thực thi đúng port

```ts
// certificates/adapters/learninghub/course-attempt-adapter.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  CourseAttemptDataError
} from "../../application/ports/course-attempt-history";
import { LearningHubCourseAttemptAdapter }
  from "./course-attempt-adapter";
import { LearningHubFacade }
  from "./vendor-learning-facade";

test("adapter đổi mã provider sang kết quả ứng dụng", async () => {
  const facade = new LearningHubFacade(
    { getAccessToken: async () => "token" },
    {
      listPage: async () => ({
        items: [{
          learner_ref: "learner-1",
          course_ref: "course-1",
          attempt_ref: "a-1",
          result_code: "P"
        }],
        nextCursor: null
      })
    }
  );
  const port = new LearningHubCourseAttemptAdapter(facade);

  assert.deepEqual(
    await port.findAttempts("learner-1", "course-1"),
    [{
      learnerId: "learner-1",
      courseId: "course-1",
      attemptId: "a-1",
      outcome: "PASSED"
    }]
  );
});

test("adapter không coi mã trạng thái lạ là FAILED", async () => {
  const facade = new LearningHubFacade(
    { getAccessToken: async () => "token" },
    {
      listPage: async () => ({
        items: [{
          learner_ref: "learner-1",
          course_ref: "course-1",
          attempt_ref: "a-2",
          result_code: "X"
        }],
        nextCursor: null
      })
    }
  );
  await assert.rejects(
    new LearningHubCourseAttemptAdapter(facade)
      .findAttempts("learner-1", "course-1"),
    CourseAttemptDataError
  );
});
```

Các test kiểm tra **hợp đồng output port và chuyển đổi ngữ nghĩa**. Một adapter trả thẳng `result_code: "P"` sẽ không đáp ứng port; một adapter tự diễn giải `X` thành `FAILED` sẽ có nguy cơ làm sai nghiệp vụ.

### 11.3. Unit test domain và use case: không cần vendor

```ts
// certificates/application/check-certificate-eligibility.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  CheckCertificateEligibilityInteractor
} from "./check-certificate-eligibility";
import {
  type CourseAttemptHistory
} from "./ports/course-attempt-history";

test("có ít nhất một lần PASSED thì đủ điều kiện", async () => {
  const history: CourseAttemptHistory = {
    findAttempts: async (learnerId, courseId) => [
      {
        learnerId,
        courseId,
        attemptId: "attempt-1",
        outcome: "FAILED"
      },
      {
        learnerId,
        courseId,
        attemptId: "attempt-2",
        outcome: "PASSED"
      }
    ]
  };
  const result = await new CheckCertificateEligibilityInteractor(
    history
  ).execute({
    learnerId: "learner-1",
    courseId: "course-1"
  });
  assert.deepEqual(result, { kind: "ELIGIBLE" });
});

test("danh sách rỗng là không đủ điều kiện", async () => {
  const history: CourseAttemptHistory = {
    findAttempts: async () => []
  };
  const result = await new CheckCertificateEligibilityInteractor(
    history
  ).execute({
    learnerId: "learner-1",
    courseId: "course-1"
  });
  assert.deepEqual(result, { kind: "NOT_ELIGIBLE" });
});
```

Unit test use case dùng fake **port ứng dụng**, không khởi tạo facade hoặc SDK. Như vậy lỗi ở phân trang không bị nhầm với lỗi của quy tắc “ít nhất một lần đạt”.

### 11.4. Integration/contract test cần triển khai riêng

| Thành phần | Cam kết cần kiểm bằng môi trường gần thực |
| --- | --- |
| **VendorAuthClient** | Xác thực, vòng đời token, mã lỗi credential và nguyên tắc lưu bí mật |
| **VendorAttemptClient** | HTTP status, schema thật, cursor, rate limit, response có field mới |
| **Facade** | Lấy đủ trang trên dữ liệu nhiều trang, xử lý lỗi/gián đoạn giữa các trang, giới hạn số trang |
| **Adapter** | Mapping mã provider được tài liệu xác nhận, dữ liệu đúng học viên/khóa, lỗi lạ không bị nuốt |
| **HTTP controller** | Session/principal được xác thực, không cho learner giả ID và không lộ chi tiết SDK |
| **End-to-end boundary** | Provider unavailable → phản hồi lỗi tạm thời; provider empty → kết quả nghiệp vụ không đủ điều kiện |

Không nên coi fake provider với response do ta tự chế là bằng chứng API ngoài thực sự có các mã `P/F/W`. Contract integration test phải bám tài liệu hoặc môi trường sandbox có thẩm quyền của nhà cung cấp.

## 12. Khi nào dùng một lớp, khi nào dùng hai lớp?

### 12.1. Chỉ cần adapter trực tiếp

Hãy tưởng tượng SDK chỉ có:

```ts
type Provider = {
  isEnrolled(user: string, course: string): Promise<boolean>;
};
```

Application cần:

```ts
interface EnrollmentStatusReader {
  isEnrolled(learnerId: string, courseId: string): Promise<boolean>;
}
```

Nếu SDK đã có một lời gọi đơn giản, đúng ngữ nghĩa và không có quy trình con phức tạp, **adapter trực tiếp** có thể đủ:

```ts
class VendorEnrollmentStatusAdapter
  implements EnrollmentStatusReader {
  constructor(private readonly provider: Provider) {}

  isEnrolled(learnerId: string, courseId: string): Promise<boolean> {
    return this.provider.isEnrolled(learnerId, courseId);
  }
}
```

Ở đây adapter giúp core phụ thuộc vào interface riêng. Nếu provider có thể throw lỗi chưa được chuẩn hóa, triển khai thật phải chuyển lỗi để không để application bị lệ thuộc vào kiểu lỗi SDK. Thêm một facade nữa chỉ để forward một lời gọi có thể không tạo giá trị.

### 12.2. Adapter + facade khi subsystem phức tạp

Khi một thao tác của application cần ba client, token, nhiều trang, refresh và xử lý rate limit, facade có thể tổ chức subsystem phía dưới thành giao diện dễ dùng. Adapter phía trên làm nhiệm vụ chuyển đổi **hợp đồng application**, ví dụ cấu trúc kết quả và mã trạng thái.

Sự tách lớp này có hai lý do thay đổi tương đối độc lập:

- **Facade thay đổi** khi SDK đổi cách xác thực hoặc phân trang.
- **Adapter thay đổi** khi mapping giữa dữ liệu provider và ngôn ngữ nghiệp vụ cần điều chỉnh.

Hai lớp không hoàn toàn độc lập: thay provider đổi dữ liệu có thể buộc cập nhật cả hai. Nhưng sự tách trách nhiệm giúp xác định **nơi phù hợp** để sửa và kiểm thử.

### 12.3. Facade mà không có adapter?

Trong mã tầng ngoài, một subsystem nội bộ có thể được dùng trực tiếp qua facade, chẳng hạn adapter HTTP sử dụng một facade chuyên render JSON. Điều đó hợp lý nếu core không hề phụ thuộc vào facade.

Nhưng khi **use case cần năng lực của hệ thống ngoài**, nếu facade do SDK sở hữu và lộ kiểu vendor, cho core import facade thường làm mất ý nghĩa inversion. Giải pháp có thể là adapter hiện thực port hoặc chính facade hiện thực interface port ứng dụng (khi phù hợp). Cái cần bảo vệ là **hợp đồng và hướng phụ thuộc**, không phải yêu cầu có đủ hai tên class.

### 12.4. Một lớp vừa là facade vừa là adapter?

Nếu nó **hiện thực port ứng dụng**, đồng thời đơn giản hóa một subsystem phức tạp, có thể mô tả nó đảm nhiệm cả hai vai trò. Điều đó hữu ích khi lớp vẫn nhỏ, cohesive và test được. Khi nó phát triển thành “god gateway” với hàng chục phương thức không liên quan, cần tách lại theo nhu cầu, không nhất thiết áp đặt đúng một mẫu thiết kế.

## 13. Facade, Adapter và Anti-Corruption Layer khác nhau

Trong các hệ thống lớn, còn có khái niệm **Anti-Corruption Layer (ACL)** của Domain-Driven Design. ACL bảo vệ mô hình miền của một bounded context khỏi ngôn ngữ và giả định của một hệ thống khác.

| Khái niệm | Trọng tâm | Ví dụ trong bài |
| --- | --- | --- |
| Adapter | Hiện thực hợp đồng phía cần dùng và chuyển giao diện/dữ liệu qua boundary | `LearningHubCourseAttemptAdapter` hiện thực `CourseAttemptHistory` |
| Facade | Đơn giản hóa việc sử dụng subsystem | `LearningHubFacade` lấy token, nối các trang |
| Anti-Corruption Layer | Bảo vệ mô hình miền khỏi ý nghĩa/khái niệm bên ngoài không tương thích | Chuyển `P/F/W` sang outcome trong domain và phân biệt lỗi, xử lý version/model không tương thích |

ACL thường **không chỉ là một class**. Nó có thể gồm adapter, facade, translator, mapper, value object trung gian, schema validation và policy về việc dữ liệu ngoài đáng tin tới đâu.

### 13.1. Khi một bản ghi không có đối ứng một-một

Ví dụ nhà cung cấp gọi `student_status = "active"`, nhưng trong domain của nền tảng học tập, “đang hoạt động” có thể nghĩa:

- Học viên vẫn có tài khoản truy cập.
- Học viên đã trả phí.
- Học viên chưa hoàn thành khóa học.

Ba nghĩa này **không tương đương**. Một mapper chỉ đổi `active` thành `ACTIVE` mà không xác minh ngữ nghĩa có thể gây lỗi chính sách nghiêm trọng. ACL đòi hỏi làm rõ các khái niệm theo **ngôn ngữ nghiệp vụ của cả hai bên**, sau đó thiết kế phép ánh xạ có hợp đồng và test.

Tương tự, một facade `getStudent()` trả tất cả trường của vendor chưa đủ bảo vệ domain nếu application vẫn biết và sử dụng `student_status` theo quy ước vendor.

### 13.2. Không biến ACL thành nơi tự ý điều chỉnh quy tắc

ACL có thể có logic ánh xạ tương đối phức tạp khi hai mô hình không khớp. Tuy nhiên, **quyết định nghiệp vụ của hệ thống mình** như “chỉ một lần PASSED là đủ” nên tiếp tục do domain sở hữu. ACL bảo đảm thông tin đi vào miền có nghĩa đúng; miền dùng thông tin ấy để áp dụng chính sách.

## 14. Những lỗi thiết kế và cách sửa

| Dấu hiệu sai | Hậu quả | Cách sửa |
| --- | --- | --- |
| Use case import `LearningHubFacade` chứa DTO của SDK | Domain/application bị thay đổi theo provider | Định nghĩa application port, adapter hiện thực; facade nằm ngoài |
| Facade chỉ forward từng hàm SDK nhưng tăng thêm một lớp | Không giảm complexity, test thêm vô ích | Bỏ facade nếu không che được quy trình thực |
| Adapter trả thẳng `VendorAttemptRow[]` | Hợp đồng phía trong bị nhiễm thuật ngữ bên ngoài | Map sang `CourseAttempt[]` và lỗi trung lập |
| Adapter tự đánh giá “học viên đủ điều kiện cấp chứng chỉ” | Chính sách bị chuyển ra vòng ngoài | Adapter cung cấp dữ kiện; domain policy quyết định |
| Facade trả dữ liệu sau 50 trang dù vẫn còn cursor | Kết luận nghiệp vụ trên lịch sử thiếu | Báo lỗi pagination, không trả kết quả chưa đầy đủ |
| Adapter bắt tất cả lỗi rồi trả mảng rỗng | Timeout thành “không đủ điều kiện” | Phân biệt data error, availability và empty |
| Mapping trạng thái lạ thành `FAILED` | Sai ngữ nghĩa; che lỗi version provider | Báo lỗi dữ liệu và cập nhật contract có kiểm soát |
| Facade không kiểm tra token/secret ở tầng ngoài | Lộ credential vào domain hoặc log | Giữ secret ở bootstrap/client; redaction khi logging |
| Gọi provider trực tiếp trong entity | Vi phạm Dependency Rule; test domain phụ thuộc mạng | Đưa I/O về adapter qua output port |
| Cùng một facade cho mọi chức năng LMS, thanh toán, email | Cohesion thấp, thay một vendor ảnh hưởng nhiều phần | Chia theo bounded context hoặc năng lực thật |
| Chỉ test use case bằng fake, không test pagination/schema | Race và lỗi provider không được phát hiện | Unit test facade/adapter; contract/integration test |
| Tạo interface cho từng phương thức SDK | Abstraction phản chiếu vendor, không theo nhu cầu | Đặt tên port theo khả năng ứng dụng |

### 14.1. Dấu hiệu bề ngoài dễ gây nhầm

Một class có hậu tố `Adapter` nhưng trả `HttpResponse` vẫn có thể sai boundary nếu application phải import nó. Một class có hậu tố `Facade` nhưng hiện thực interface do application sở hữu và chỉ trả kiểu domain vẫn có thể hoạt động như adapter.

**Tên gọi không thay thế được kiểm tra import, kiểu dữ liệu, ownership và trách nhiệm.** Hãy xem người dùng class là ai và thay đổi loại nào khiến class cần sửa.

## 15. Quy trình ra quyết định thiết kế

### Bước 1. Bắt đầu từ use case và dữ kiện cần

Viết: “Để quyết định điều kiện cấp chứng chỉ, application cần lịch sử kết quả của một học viên trong một khóa học.” Đừng bắt đầu từ danh sách API của nhà cung cấp.

### Bước 2. Định nghĩa port ở phía trong

Ví dụ `CourseAttemptHistory.findAttempts(learnerId, courseId)` với `CourseAttempt[]`. Chỉ đưa vào những trường phục vụ chính sách, không sao chép tất cả thuộc tính của `VendorStudentProfile`.

### Bước 3. Liệt kê khác biệt ngôn ngữ/giao diện

Ghi rõ tên field, mã trạng thái, ID namespace, đơn vị, timezone và lỗi ngoài. Dòng nào có thể mất nghĩa khi map? Có giá trị nào cần hỏi nhà cung cấp hoặc chuyên gia nghiệp vụ?

### Bước 4. Đánh giá độ phức tạp của subsystem

SDK có yêu cầu lấy token, nối nhiều API, pagination, cache hoặc refresh không? Nếu có, facade giúp cô lập quy trình đó; nếu không, adapter trực tiếp có thể đủ.

### Bước 5. Hiện thực adapter theo port

Adapter gọi facade/SDK và trả kiểu ứng dụng; phân biệt empty, not found, invalid data, unavailable và kết quả chưa chắc chắn theo hợp đồng.

### Bước 6. Giữ quyết định miền ở domain/use case

Ngưỡng điểm, điều kiện cấp chứng chỉ, quyền ghi danh và quy tắc trạng thái aggregate phải nằm trong nơi sở hữu tự nhiên, không được giấu trong facade chỉ vì facade đã có dữ liệu.

### Bước 7. Tách các cấp kiểm thử

Test facade bằng fake SDK để xác nhận chuỗi lời gọi; test adapter để xác nhận mapping/error semantics; test use case bằng fake application port; test integration với SDK/API thật.

### Bước 8. Rà soát hướng phụ thuộc và độ cần thiết

Domain/application có import class vendor hay facade ngoài không? Có wrapper chỉ forwarding một lời gọi vô nghĩa không? Có chỗ nào port phản chiếu toàn bộ SDK API thay vì nhu cầu ứng dụng không? Nếu có, chỉnh lại theo hướng thay đổi độc lập.

## 16. Bài tập: adapter và facade cho dịch vụ lưu chứng chỉ

Một nền tảng đào tạo mới đổi sang dịch vụ lưu trữ bên ngoài. Khi phát hành chứng chỉ PDF, hệ thống cần:

- Lưu một file PDF đã được tạo, với mã chứng chỉ do ứng dụng quản lý.
- Đảm bảo yêu cầu lặp với **cùng mã chứng chỉ và cùng nội dung** không tạo kết quả mâu thuẫn.
- Không báo `STORED` nếu bản ghi/file chưa được lưu bền vững theo hợp đồng.
- Chỉ sau khi lưu thành công, phát sự kiện để hệ thống thông báo xử lý.
- Nhà cung cấp object storage yêu cầu tạo upload session, gửi từng chunk, hoàn tất upload và gắn metadata.
- Nhà cung cấp trả các kiểu `ProviderUploadSession`, `VendorObjectKey` và mã lỗi riêng.

**Nhiệm vụ:**

1. Đề xuất một **application output port** có ý nghĩa như `CertificateArchive.storeIssuedPdf(...)`. Chọn input/output và cách phân biệt “đã có cùng nội dung” với “trùng ID nhưng khác nội dung”.
2. Đề xuất một **facade** phía ngoài để che trình tự create session → upload chunks → finalize → metadata.
3. Chỉ ra phần nào thuộc adapter triển khai port, phần nào thuộc facade quản lý SDK.
4. Đặt các lỗi provider: timeout khi finalize, object không tìm thấy, quota và trạng thái không chắc commit vào những loại kết quả phù hợp. Tránh kết luận `NOT_STORED` khi response bị mất sau khi đã lưu.
5. Vẽ hướng phụ thuộc từ `IssueCertificate` tới port và từ adapter tới facade/SDK.
6. Viết test cho cùng một mã/nội dung, mã trùng nhưng nội dung khác, lỗi ở chunk thứ hai, và mất phản hồi sau finalize.

### 16.1. Hướng giải tham khảo

Một port có thể được mô hình hóa:

```ts
// application/ports/certificate-archive.ts
export type StoreCertificatePdf = Readonly<{
  certificateId: string;
  pdfBytes: Uint8Array;
  sha256Hex: string;
}>;

export type ArchiveReceipt =
  | Readonly<{ kind: "STORED"; archiveId: string }>
  | Readonly<{ kind: "ALREADY_STORED"; archiveId: string }>
  | Readonly<{ kind: "CONFLICTING_CONTENT" }>;

export interface CertificateArchive {
  storeIssuedPdf(input: StoreCertificatePdf):
    Promise<ArchiveReceipt>;
}
```

Hợp đồng này vẫn cần **quy định chi tiết**: hash được kiểm tra như thế nào, ai có thẩm quyền xác định nội dung, storage có hỗ trợ conditional write/idempotency key không, `STORED` được báo sau bước nào, và lỗi timeout có thể yêu cầu tra cứu lại trước khi retry không.

**Facade** có thể cung cấp `uploadObjectWithMetadata(objectKey, bytes, metadata)`, che việc chia chunk và finalize. **Adapter** hiện thực `CertificateArchive`, ánh xạ `certificateId` thành object key an toàn, xác minh tính duy nhất/nội dung và chuyển lỗi provider sang kết quả/lỗi có nghĩa. Khi vendor thay hình thức multipart upload, facade đổi; khi ứng dụng thay quy tắc mã chứng chỉ hoặc idempotency, adapter/hợp đồng có thể cần đổi.

Nếu lưu sự kiện cùng trạng thái phát hành là cam kết bắt buộc, **chỉ gọi object storage rồi ghi SQL/outbox không tạo một transaction phân tán nguyên tử**. Use case cần trạng thái xử lý trung gian, cơ chế khôi phục hoặc outbox/saga phù hợp. Không để facade tự tuyên bố giải quyết tính nhất quán xuyên hệ thống chỉ vì nó che nhiều lời gọi SDK.

### 16.2. Câu hỏi tự kiểm

- Nếu chỉ đổi nhà cung cấp object storage, domain cần sửa không?
- Nếu thêm bước chunk upload mới, ai có lý do thay đổi: facade hay policy cấp chứng chỉ?
- Nếu nội dung PDF không khớp chứng chỉ đã lưu, đây là lỗi kỹ thuật hay xung đột nghiệp vụ?
- Nếu timeout sau finalize, có thể trả `STORED` hay `NOT_STORED` ngay mà không đối soát?
- Có thể bỏ facade nếu SDK đã có một lệnh upload nguyên tử phù hợp hay không?

## 17. Checklist phân biệt adapter và facade khi review

- **Mục đích:** Lớp này thực thi một hợp đồng mà caller mong đợi hay đơn giản hóa một subsystem?
- **Chủ sở hữu hợp đồng:** Interface do application định nghĩa hay là tiện ích theo SDK/provider?
- **Kiểu dữ liệu:** Có chuyển từ vendor DTO sang domain/application type hay vẫn trả mọi trường của SDK?
- **Hướng import:** Use case có phụ thuộc class facade/SDK bên ngoài không?
- **Chính sách:** Có quy tắc nghiệp vụ bị giấu trong facade hoặc mapper không?
- **Độ phức tạp:** Facade có giảm token/pagination/multiple client hay chỉ forwarding một method?
- **Lỗi:** Empty, missing, invalid data, timeout, quota và uncertain result có được phân biệt theo ngữ nghĩa không?
- **Dữ liệu:** Mapper có kiểm tra schema, ID, trạng thái lạ, bảo mật và tránh rò rỉ thông tin không?
- **Test:** Facade test quy trình subsystem; adapter test port semantics; domain test policy; integration test provider thật?
- **Tách lớp vừa đủ:** Có lý do thay đổi độc lập để giữ hai lớp, hay một adapter đơn giản là đủ?
- **Composition root:** Concrete SDK, facade, adapter và interactor có được gắn tại vòng ngoài không?
- **Khả năng đổi provider:** Đổi SDK mà không đổi nghiệp vụ có giữ được core và input/output ports không?

## 18. Kết luận

**Adapter và facade có thể cùng là wrapper, nhưng không có cùng mục đích.** Adapter bảo đảm hệ thống bên ngoài **thực thi hợp đồng mà phía sử dụng cần**; trong Clean Architecture, nó thường chuyển dữ liệu và lỗi qua một port do phía trong sở hữu, giúp giữ Dependency Rule. Facade **giảm độ phức tạp khi dùng subsystem** bằng cách che các client, bước xác thực, phân trang hoặc chuỗi lời gọi; facade không tự bảo đảm rằng ngôn ngữ vendor đã được tách khỏi core.

Với ví dụ LMS, `LearningHubFacade` che token và pagination; `LearningHubCourseAttemptAdapter` hiện thực `CourseAttemptHistory` và chuyển `P/F/W` sang mô hình `CourseAttempt`. Domain policy quyết định có kết quả `PASSED` hay không; use case điều phối hành động; composition root nối các thành phần ngoài vào port.

**Không cần hai lớp nếu một lớp đủ rõ và có trách nhiệm gắn kết.** Hãy chọn cấu trúc dựa trên mức độ phức tạp có thật, khả năng thay đổi của subsystem, ngôn ngữ domain và các cam kết cần kiểm thử; tránh cả wrapper vô nghĩa lẫn việc trộn SDK, mapping và chính sách vào một “god service”.

Câu hỏi cuối cùng để tự đánh giá là: **“Lớp này đang giúp một provider khớp hợp đồng của ứng dụng, hay giúp người gọi không cần biết subsystem vận hành ra sao?”** Khi trả lời được, bạn sẽ biết mình cần adapter, facade, cả hai hay chỉ một phép ánh xạ đơn giản.
