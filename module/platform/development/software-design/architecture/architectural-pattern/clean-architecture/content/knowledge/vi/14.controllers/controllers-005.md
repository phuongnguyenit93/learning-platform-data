# Chuyển kết quả và lỗi ứng dụng sang mã trạng thái hoặc phản hồi giao thức

Một use case trong Clean Architecture nên trả về **kết quả có ý nghĩa nghiệp vụ** như “đã tiếp nhận yêu cầu đăng ký”, “lớp đã đủ chỗ” hoặc “chưa thể xác minh yêu cầu đã được ghi hay chưa”. Trong khi đó, một ứng dụng HTTP phải trả **status code, header và response body**; một ứng dụng gRPC trả status và message; một GraphQL resolver trả data hoặc errors. Việc nối hai thế giới là **trách nhiệm của Controller/Input Adapter và bộ chuyển đổi phản hồi (Presenter hoặc Response Mapper)**, không phải trách nhiệm của entity hay database.

Ví dụ, use case `RequestEnrollment` trả `{ kind: "OFFERING_FULL" }`. HTTP adapter có thể chuyển thành `409 Conflict` cùng mã lỗi `OFFERING_FULL` để client xử lý. Nếu application trả `{ kind: "CREATED", enrollmentId, status: "PENDING" }`, HTTP adapter có thể trả `201 Created`. Nhưng `PENDING` vẫn có nghĩa **đang chờ xác nhận**, tuyệt đối không được hiển thị như “đã được nhận vào lớp chính thức” chỉ vì HTTP báo 201.

Bài thuộc chương **Controller** của module Clean Architecture. Mục tiêu là thiết kế một phép ánh xạ **rõ nghĩa, nhất quán, kiểm thử được** từ application result/error sang phản hồi giao thức, trong khi tuân thủ **Dependency Rule**: entity, use case, input/output boundary độc lập với HTTP, ORM, framework và dịch vụ ngoài. Người học sẽ xây controller gọn, presenter thuần, bảng ánh xạ lỗi, xử lý các trường hợp timeout/commit-unknown và bộ kiểm thử cho các ranh giới.

## 1. Vì sao không nên trả HTTP status ngay từ use case?

Giả sử application code:

```typescript
// Cách thiết kế không phù hợp với mục tiêu độc lập giao thức
async function requestEnrollment(): Promise<{ statusCode: number }> {
  // ...
  return { statusCode: 409 };
}
```

Đoạn mã đã đưa thuật ngữ **HTTP 409** vào lớp chính sách ứng dụng. Khi use case được gọi từ CLI hoặc message consumer, `409` không còn là ngôn ngữ tự nhiên của tác nhân đó. Hơn nữa, nó không cho biết **xung đột vì hết chỗ, lớp đã đóng, đã đăng ký hay idempotency key bị dùng sai**.

Một thiết kế dễ thay đổi hơn:

```typescript
type EnrollmentResult =
  | { kind: "CREATED"; enrollmentId: string }
  | { kind: "ALREADY_ENROLLED"; enrollmentId: string }
  | { kind: "OFFERING_FULL" }
  | { kind: "OFFERING_CLOSED" };
```

Use case chỉ quan tâm **điều gì đã xảy ra theo nghiệp vụ**. HTTP presenter quyết định dùng 201, 200 hoặc 409, còn CLI presenter có thể in thông báo và trả exit code theo quy ước của công cụ dòng lệnh.

### Phân vai đúng trong luồng một request

```mermaid
flowchart LR
    Client["HTTP client"] --> Http["HTTP framework/router"]
    Http --> Controller["Controller / Input Adapter"]
    Controller --> Input["RequestEnrollment input port"]
    Input --> UseCase["RequestEnrollment use case"]
    UseCase --> Domain["Enrollment / Domain Policy"]
    UseCase --> Output["EnrollmentWritePort"]
    SQL["SQL adapter"] --> Output
    SQL --> Storage["Database"]
    UseCase --> Result["ApplicationResult"]
    Result --> Presenter["HTTP Presenter"]
    Presenter --> Http
    Root["Composition root"] --> Controller
    Root --> UseCase
    Root --> SQL
    Root --> Presenter
```

Sơ đồ trên kết hợp **luồng dữ liệu/lời gọi** để giải thích trách nhiệm; không nên đọc tất cả mũi tên thành hướng import.

**Hướng phụ thuộc mã nguồn bắt buộc phải lưu ý:**

- `domain` không import HTTP, database, presenter hay output adapter.
- `application` định nghĩa input/output contract và chỉ phụ thuộc domain cùng các interface phía trong.
- `controller` và `presenter` ở phía ngoài import **hợp đồng của application**.
- `SQL adapter` ở phía ngoài implement output port; application không import SQL adapter.
- **Composition root** có quyền tham chiếu cả phía trong lẫn ngoài để cấu hình, ghép implementation.

Khi chạy, use case có thể gọi SQL adapter qua output port; điều đó **không** đồng nghĩa use case phụ thuộc mã nguồn vào SQL adapter.

### Controller và presenter có bắt buộc tách class?

Không. Với API nhỏ, controller có thể gọi một **hàm presenter thuần** ngay sau use case. Với giao diện phức tạp hoặc nhiều kênh, presenter class riêng giúp kiểm thử và thay đổi định dạng phản hồi. Điều cần bảo vệ là **ranh giới trách nhiệm**, không phải số lượng class.

## 2. Đầu tiên phải phân biệt các loại kết quả và lỗi

Nếu ứng dụng chỉ có hai nhánh `success` và `error`, adapter rất dễ gán sai ngữ nghĩa. Một cách phân loại hữu ích:

| Loại | Ví dụ từ application | Ý nghĩa | Trách nhiệm phản hồi |
| --- | --- | --- | --- |
| **Thành công hoàn tất mục tiêu** | `CREATED` | Yêu cầu mới đã được ghi theo hợp đồng | Trả thành công, mô tả trạng thái thật |
| **Mục tiêu đã đạt từ trước** | `ALREADY_ENROLLED` | Học viên đã có đăng ký còn hiệu lực | Trả ID hiện có hoặc conflict tùy hợp đồng |
| **Từ chối nghiệp vụ có dự kiến** | `OFFERING_FULL`, `OFFERING_CLOSED` | Hệ thống đã ra quyết định từ chối | Mã lỗi 4xx phù hợp và mã nghiệp vụ ổn định |
| **Không có quyền** | `ACCESS_DENIED` | Người gọi đã xác thực nhưng không được phép | 403 hoặc chính sách che tồn tại bằng 404 |
| **Đầu vào sai giao thức** | Thiếu header, JSON sai | Chưa tạo được command hợp lệ | Controller/input middleware trả 400 |
| **Sự cố phụ thuộc** | `SERVICE_UNAVAILABLE` | Không hoàn tất yêu cầu theo bảo đảm port | Thường 503, không giả làm lỗi nghiệp vụ |
| **Không biết kết quả commit** | `OUTCOME_UNKNOWN` | Có thể đã ghi thành công, có thể chưa | Phản hồi nói rõ chưa xác minh, hỗ trợ đối soát/retry an toàn |
| **Exception không dự kiến** | Bug, lỗi dữ liệu không kiểm soát | Không phải một nhánh nghiệp vụ bình thường | Error boundary log an toàn, phản hồi 500 chung |

**Từ chối nghiệp vụ** khác **sự cố hạ tầng**. “Lớp đã đủ chỗ” là một quyết định xác định; “mất kết nối sau khi gửi COMMIT” chưa chứng minh được thao tác đã thất bại. Không được bắt mọi exception rồi trả `OFFERING_FULL`, `400` hoặc `500` như thể chưa có thay đổi nào xảy ra.

### Lỗi được trả bằng giá trị hay exception?

Có hai chiến lược thường gặp:

1. **Result/union có phân biệt:** các tình huống dự kiến (hết chỗ, chưa đủ điều kiện, idempotency conflict) là biến thể có tên. Dễ kiểm tra hết nhánh trong presenter.
2. **Exception có kiểu rõ ràng:** một số hệ thống ném application exception có mã ổn định cho lỗi dự kiến rồi xử lý ở error boundary. Cần phân biệt với exception ngẫu nhiên của driver.

Ví dụ bên dưới ưu tiên **discriminated union** cho kết quả dự kiến và giữ exception không dự kiến cho ranh giới lỗi chung. Điều quan trọng là hợp đồng phải thống nhất; không trộn hai cách để cùng một lỗi đôi khi trả kết quả, đôi khi ném `SQLException` tới controller.

## 3. Bảng ánh xạ HTTP: từ nghĩa nghiệp vụ đến status code

HTTP status có ngữ nghĩa tiêu chuẩn, nhưng **không có phép ánh xạ duy nhất cho mọi nghiệp vụ**. Quyết định cuối cần căn cứ **mục tiêu, tài nguyên, phương thức và hậu điều kiện** của API.

| HTTP status | Khi nào phù hợp | Không nên hiểu sai thành |
| --- | --- | --- |
| **200 OK** | Trả kết quả đọc, cập nhật thành công có body, hoặc tài nguyên đã tồn tại mà yêu cầu coi là hoàn thành | Mọi lời gọi use case đều trả 200 cho đơn giản |
| **201 Created** | Đã tạo tài nguyên theo hợp đồng, thường kèm ID và `Location` nếu có URI | “Chỉ gửi message để tạo sau” |
| **202 Accepted** | Đã chấp nhận để xử lý, chưa có kết quả cuối; cần cơ chế theo dõi | Công việc chắc chắn đã hoàn thành |
| **204 No Content** | Thành công và **không gửi body**, như một số thao tác xóa/cập nhật | Trả JSON body nhưng vẫn dùng 204 |
| **400 Bad Request** | Sai cú pháp/shape request, header bắt buộc hoặc định dạng input | Lớp hết chỗ hoặc đối tác tạm ngừng |
| **401 Unauthorized** | Chưa xác thực hoặc credential không hợp lệ; thường kèm challenge theo cơ chế auth | Người đã xác thực nhưng thiếu quyền (đó thường là 403) |
| **403 Forbidden** | Đã hiểu request nhưng không cho phép hành động | Mọi tài nguyên không tồn tại |
| **404 Not Found** | Không tìm thấy tài nguyên; có thể được dùng để che sự tồn tại theo chính sách bảo mật | Thao tác bị từ chối do sức chứa nhưng offering vẫn tồn tại |
| **409 Conflict** | Trạng thái hiện tại xung đột với yêu cầu: đã đóng, đã đủ chỗ, key dùng sai | Lỗi cú pháp JSON |
| **412 Precondition Failed** | Điều kiện HTTP như `If-Match` không được thỏa | Mọi xung đột nghiệp vụ không liên quan conditional request |
| **422 Unprocessable Content** | Nội dung có cấu trúc hợp lệ nhưng không xử lý được theo điều kiện ngữ nghĩa đã định nghĩa | Lỗi xác thực hoặc lỗi mạng |
| **429 Too Many Requests** | Hệ thống áp rate limit/quota lên tần suất yêu cầu | Lớp không còn chỗ theo chỉ tiêu nghiệp vụ |
| **500 Internal Server Error** | Lỗi phía server không có kết quả xử lý đã dự kiến; phản hồi an toàn | Bằng chứng chắc chắn rằng transaction đã rollback |
| **503 Service Unavailable** | Dịch vụ tạm không phục vụ được, hoặc chưa thể cung cấp kết quả theo contract | Kết quả nghiệp vụ xác định như “hết chỗ” |
| **504 Gateway Timeout** | Một gateway/proxy không nhận được phản hồi upstream đúng hạn | Bằng chứng upstream không thực hiện tác dụng phụ |

### 3.1. 201, 202 và trạng thái miền là ba khái niệm khác nhau

- `201` nghĩa tài nguyên theo hợp đồng HTTP **đã được tạo**, không nhất thiết học viên **đã được xác nhận vào lớp**.
- `202` nghĩa yêu cầu **đã được chấp nhận để xử lý**, và kết quả cuối chưa xong; nếu thậm chí chưa biết lệnh có được chấp nhận hay không, không nên gọi đó là `202`.
- `PENDING`, `CONFIRMED`, `CANCELLED` là **trạng thái miền**, không được suy luận trực tiếp từ status code HTTP.

Một API tạo `Enrollment` ở `PENDING` có thể trả `201` với `status: "PENDING"`. Nếu hệ thống mới chỉ đưa command vào queue, `202` cùng URI theo dõi có thể đúng hơn. Hai lựa chọn **đổi hậu điều kiện** của application, không chỉ đổi presenter cho tiện.

### 3.2. 400, 409 và 422

Ví dụ:

- `offeringId` thiếu hoặc có định dạng sai → 400 vì chưa tạo được command hợp lệ theo hợp đồng transport.
- `offeringId` hợp lệ nhưng đợt lớp hiện đã đóng → 409 vì trạng thái tài nguyên không cho thao tác.
- Học viên thiếu một điều kiện tiên quyết của chính sách (ví dụ chưa hoàn thành môn đầu vào) → có thể chọn 422 nếu hợp đồng quy định **nội dung yêu cầu có nghĩa nhưng chưa xử lý được**. 403 hoặc 409 cũng có thể phù hợp hơn trong ngữ cảnh khác.

Bảng mã HTTP **không thay thế được error code miền**: nhiều lỗi cùng 409 nhưng client cần phân biệt `OFFERING_CLOSED` với `OFFERING_FULL`.

### 3.3. 401, 403 và 404 trong bảo mật

Nếu không có credential hợp lệ, HTTP adapter thường trả **401**, kèm `WWW-Authenticate` khi thích hợp với cơ chế xác thực (ví dụ Bearer). Khi đã xác thực nhưng không có quyền, **403** thường thể hiện đúng hơn.

Với tài nguyên riêng tư, API có thể chủ ý trả **404** thay vì 403 để tránh xác nhận tài nguyên tồn tại. Chính sách che thông tin phải nhất quán, có kiểm thử và tránh rò rỉ qua body, latency, error code khác biệt. Controller không được lấy `learnerId` tùy ý từ JSON body rồi tự cho đó là danh tính đáng tin.

## 4. Không dùng thông tin giao thức để quyết định policy

Một controller có thể:

- Parse route, header, query, body;
- Xác minh kết quả authentication middleware và lấy principal;
- Kiểm tra kích thước, định dạng và trường bắt buộc của request;
- Tạo command tương ứng với **input port**;
- Gọi use case và chuyển application result sang presenter;
- Ghi correlation ID và phản hồi lỗi hạ tầng qua cơ chế chung.

Controller **không nên**:

- Tự query database để quyết định đợt lớp còn chỗ;
- Tự sửa `Enrollment.status` hoặc tự gọi payment SDK;
- Phát domain event “đã xác nhận đăng ký” vì trả HTTP 201;
- Đổi kết quả domain `PENDING` thành `CONFIRMED` để UI hiển thị đẹp hơn;
- Import SQL adapter cụ thể thay cho port application;
- Trả raw ORM exception, stack trace, chuỗi kết nối hoặc access token.

### Bảng ba tầng kiểm tra

| Kiểm tra | Ví dụ | Nơi thích hợp |
| --- | --- | --- |
| **Transport/shape validation** | Header `Idempotency-Key` thiếu, route ID vượt độ dài, JSON sai cú pháp | Controller / middleware |
| **Application validation và authorization** | Actor có quyền gửi yêu cầu thay học viên khác? Key phải có phạm vi nào? | Input boundary/use case và security policy phù hợp |
| **Domain invariant** | Lớp đang nhận đăng ký, không vượt chỗ, không đăng ký hoạt động hai lần | Domain entity/policy và ranh giới ghi nguyên tử |

Có thể lặp lại kiểm tra cơ bản ở boundary để phòng trường hợp use case được gọi từ kênh khác, nhưng **không copy-paste luật nghiệp vụ vào controller**.

## 5. Xây hợp đồng kết quả ứng dụng trước khi viết presenter

Ví dụ xuyên suốt của bài: **học viên yêu cầu đăng ký một đợt mở lớp**. Các giả định để dạy thiết kế:

- Chỉ người dùng đã xác thực được gửi yêu cầu đăng ký cho chính mình.
- Đợt lớp phải tồn tại và đang nhận đơn; chỉ tiêu được bảo vệ khi có nhiều yêu cầu đồng thời.
- Mỗi học viên có tối đa một đăng ký hoạt động tại đợt lớp.
- Thành công tạo `Enrollment` mới ở `PENDING`, **chưa xác nhận chính thức**.
- `requestId` dùng cho idempotency. Gọi lại **cùng key và cùng input** phải replay quyết định ban đầu; dùng lại key cho input khác phải từ chối.
- Nếu upstream mất kết nối sau khi gửi yêu cầu ghi, có thể **không biết đã commit hay chưa**. Application phải bảo toàn trạng thái chưa rõ đó.

Đây là giả định minh họa; điều kiện học phí, danh sách chờ, hủy đăng ký và thời hạn giữ chỗ phải được xác nhận riêng ở sản phẩm thực.

```typescript
// application/enrollments/RequestEnrollmentContract.ts
export type RequestEnrollmentInput = Readonly<{
  offeringId: string;
  learnerId: string;
  requestId: string;
}>;

export type RequestEnrollmentResult =
  | { kind: "CREATED"; enrollmentId: string; status: "PENDING" }
  | {
      kind: "ALREADY_ENROLLED";
      enrollmentId: string;
      status: "PENDING" | "CONFIRMED";
    }
  | { kind: "OFFERING_NOT_FOUND" }
  | { kind: "OFFERING_CLOSED" }
  | { kind: "OFFERING_FULL" }
  | { kind: "LEARNER_NOT_ELIGIBLE" }
  | { kind: "ACCESS_DENIED" }
  | { kind: "IDEMPOTENCY_CONFLICT" }
  | { kind: "SERVICE_UNAVAILABLE" }
  | { kind: "OUTCOME_UNKNOWN"; requestId: string };

export interface RequestEnrollmentInputPort {
  execute(input: RequestEnrollmentInput): Promise<RequestEnrollmentResult>;
}
```

Hợp đồng này **không chứa HTTP status**, `Express.Request`, `HttpServletResponse`, SQLSTATE hay ORM entity. Application có thể nhận `CREATED` khi transaction đã commit theo hợp đồng output port, `ALREADY_ENROLLED` khi một học viên đã có đăng ký hoạt động, hoặc `OUTCOME_UNKNOWN` khi kết quả của một lệnh ghi chưa xác định.

**Chú ý replay:** nếu lệnh với cùng `requestId` đã tạo đăng ký và được gọi lại, output port có thể trả **chính kết quả `CREATED` với cùng ID** theo hợp đồng replay. `ALREADY_ENROLLED` dùng cho một **yêu cầu khác** phát hiện đăng ký đã tồn tại. Đây là một lựa chọn ngữ nghĩa rõ ràng của ví dụ để HTTP phản hồi ổn định.

## 6. Thiết kế HTTP response model và thông điệp lỗi có cấu trúc

Một API có thể dùng JSON riêng hoặc **Problem Details** theo RFC 9457 (media type `application/problem+json`). Nội dung phản hồi phải cho client biết **mã lỗi ổn định**, nghĩa của lỗi và thông tin đối soát mà không lộ hạ tầng.

Ví dụ Problem Details:

```json
{
  "type": "about:blank",
  "title": "Conflict",
  "status": 409,
  "code": "OFFERING_FULL",
  "detail": "Đợt lớp đã đủ chỗ.",
  "correlationId": "TRACE-123"
}
```

Trong ví dụ, `code` và `correlationId` là **trường mở rộng của ứng dụng**; với `type: "about:blank"`, `title` nên tương ứng với ý nghĩa tiêu chuẩn của HTTP status. Có thể thay `about:blank` bằng URI mô tả loại vấn đề do API quản lý nếu đã có tài liệu ổn định.

### Nguyên tắc thiết kế body lỗi

1. **Có mã ổn định cho client:** `OFFERING_FULL`, `IDEMPOTENCY_CONFLICT`, `OUTCOME_UNKNOWN`.
2. **Giữ detail an toàn:** mô tả đủ để người dùng hiểu nhưng không tiết lộ SQL statement, stack trace, secret, internal host hay dữ liệu cá nhân của người khác.
3. **Có correlation ID:** để đối chiếu log với người vận hành, không để client điều khiển log vô hạn bằng giá trị header không kiểm soát.
4. **Nêu rõ kết quả chưa biết:** timeout ở bước COMMIT không đồng nghĩa lỗi chắc chắn chưa ghi.
5. **Không đưa mã framework vào contract miền:** use case trả kind có nghĩa nghiệp vụ, presenter chọn status/body/header.
6. **Phân biệt lỗi từng field khi cần:** có thể thêm `invalidParams` theo hợp đồng API, nhưng phải chặn thông tin nhạy cảm.
7. **Giữ định dạng có phiên bản/chính sách tương thích:** frontend không nên phải parse nội dung tiếng Việt `detail` để phân nhánh logic.

Không cần trả stack trace hoặc exception message của driver trong HTTP body để hỗ trợ debug; các chi tiết này thuộc **observability nội bộ có kiểm soát**.

## 7. Viết presenter thuần ánh xạ toàn bộ application result sang HTTP

Các khối mã từ đây biểu thị **nhiều file riêng biệt**. Chúng minh họa phép ánh xạ; không tạo thêm file ngoài bài Markdown. Sử dụng TypeScript và không lệ thuộc Express/NestJS để dễ đổi framework.

### 7.1. Kiểu response và helper thống nhất

```typescript
// adapters/http/HttpResponse.ts
export type HttpResponse = Readonly<{
  status: number;
  headers: Readonly<Record<string, string>>;
  body?: unknown;
}>;

export type ProblemStatus =
  | 400 | 401 | 403 | 404 | 409 | 412
  | 422 | 429 | 500 | 503 | 504;

const titles: Record<ProblemStatus, string> = {
  400: "Bad Request",
  401: "Unauthorized",
  403: "Forbidden",
  404: "Not Found",
  409: "Conflict",
  412: "Precondition Failed",
  422: "Unprocessable Content",
  429: "Too Many Requests",
  500: "Internal Server Error",
  503: "Service Unavailable",
  504: "Gateway Timeout"
};

export function jsonResponse(
  status: number,
  body: unknown,
  extraHeaders: Record<string, string> = {}
): HttpResponse {
  return {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store",
      ...extraHeaders
    },
    body
  };
}

export function problemResponse(
  status: ProblemStatus,
  code: string,
  detail: string,
  correlationId: string,
  extensions: Record<string, string> = {},
  extraHeaders: Record<string, string> = {}
): HttpResponse {
  return {
    status,
    headers: {
      "content-type": "application/problem+json",
      "cache-control": "no-store",
      ...extraHeaders
    },
    body: {
      type: "about:blank",
      title: titles[status],
      status,
      code,
      detail,
      correlationId,
      ...extensions
    }
  };
}
```

`HttpResponse` là model **thuộc HTTP adapter**, không thuộc domain. `cache-control: no-store` là lựa chọn minh họa an toàn cho phản hồi có thể chứa trạng thái đăng ký cá nhân; với public read endpoint, chính sách cache có thể khác. Header `content-type` chỉ dùng khi có body; riêng `204` phải trả response không body.

### 7.2. Presenter ánh xạ result bằng switch có kiểm tra hết nhánh

```typescript
// adapters/http/EnrollmentHttpPresenter.ts
import type { RequestEnrollmentResult }
  from "../../application/enrollments/RequestEnrollmentContract";
import {
  type HttpResponse,
  jsonResponse,
  problemResponse
} from "./HttpResponse";

function assertNever(value: never): never {
  throw new Error("UNHANDLED_APPLICATION_RESULT");
}

export class EnrollmentHttpPresenter {
  present(
    result: RequestEnrollmentResult,
    correlationId: string
  ): HttpResponse {
    switch (result.kind) {
      case "CREATED":
        return jsonResponse(
          201,
          {
            data: {
              enrollmentId: result.enrollmentId,
              status: result.status
            }
          },
          {
            location:
              "/enrollments/" + encodeURIComponent(result.enrollmentId)
          }
        );

      case "ALREADY_ENROLLED":
        return jsonResponse(200, {
          data: {
            enrollmentId: result.enrollmentId,
            status: result.status,
            alreadyEnrolled: true
          }
        });

      case "OFFERING_NOT_FOUND":
        return problemResponse(
          404, "OFFERING_NOT_FOUND",
          "Không tìm thấy đợt mở lớp.", correlationId
        );

      case "OFFERING_CLOSED":
        return problemResponse(
          409, "OFFERING_CLOSED",
          "Đợt lớp không nhận đăng ký mới.", correlationId
        );

      case "OFFERING_FULL":
        return problemResponse(
          409, "OFFERING_FULL",
          "Đợt lớp đã đủ chỗ.", correlationId
        );

      case "LEARNER_NOT_ELIGIBLE":
        return problemResponse(
          422, "LEARNER_NOT_ELIGIBLE",
          "Học viên chưa đủ điều kiện đăng ký.", correlationId
        );

      case "ACCESS_DENIED":
        return problemResponse(
          403, "ACCESS_DENIED",
          "Bạn không có quyền thực hiện thao tác.", correlationId
        );

      case "IDEMPOTENCY_CONFLICT":
        return problemResponse(
          409, "IDEMPOTENCY_CONFLICT",
          "Khóa yêu cầu đã được dùng với nội dung khác.",
          correlationId
        );

      case "SERVICE_UNAVAILABLE":
        return problemResponse(
          503, "SERVICE_UNAVAILABLE",
          "Dịch vụ chưa thể xử lý yêu cầu lúc này.",
          correlationId
        );

      case "OUTCOME_UNKNOWN":
        return problemResponse(
          503, "OUTCOME_UNKNOWN",
          "Chưa xác minh được kết quả. Tra cứu hoặc thử lại bằng cùng khóa yêu cầu.",
          correlationId,
          { requestId: result.requestId }
        );

      default:
        return assertNever(result);
    }
  }
}
```

**Vì sao cần `assertNever`?** Khi union `RequestEnrollmentResult` có thêm một biến thể mới, TypeScript có thể báo thiếu nhánh tại vị trí `assertNever(result)`. Đây là biện pháp giúp thay đổi application contract **buộc presenter được rà soát**. Ở runtime, một payload không hợp lệ vẫn cần được xử lý bằng error boundary chung; compile-time exhaustiveness không thay thế validation khi dữ liệu đến từ network hoặc JavaScript không kiểm kiểu.

**`Location` chỉ hợp lệ khi URI tài nguyên thực sự được hỗ trợ** bởi API. Nếu không có route xem đăng ký, không nên tạo Location giả. Những đường dẫn ở đây là giả định của ví dụ.

### 7.3. Tách “mã HTTP” khỏi “mã lỗi ứng dụng”

Với hai kết quả `OFFERING_FULL` và `OFFERING_CLOSED`, presenter cùng trả `409`. Nhưng body giữ hai mã nghiệp vụ khác nhau. Frontend có thể dùng:

```typescript
type ErrorEnvelope = {
  status: number;
  code: string;
  detail: string;
  correlationId: string;
};

function recoveryAction(error: ErrorEnvelope): string {
  switch (error.code) {
    case "OFFERING_FULL":
      return "Đề xuất đợt lớp khác hoặc danh sách chờ.";
    case "OFFERING_CLOSED":
      return "Thông báo đã hết hạn đăng ký.";
    case "IDEMPOTENCY_CONFLICT":
      return "Kiểm tra khóa yêu cầu, không gửi lại payload khác với cùng key.";
    case "OUTCOME_UNKNOWN":
      return "Tra cứu trạng thái trước khi tạo yêu cầu mới.";
    default:
      return "Hiển thị thông báo chung có correlation ID.";
  }
}
```

Không viết điều kiện frontend kiểu “nếu status là 409 thì chắc chắn hết chỗ”. **HTTP status là nhóm lỗi**, còn `code` mới phân biệt kết quả nghiệp vụ.

## 8. Controller: xác thực ở biên, tạo command rồi dùng presenter

Ví dụ HTTP adapter sở hữu request model tối giản, không import một framework cụ thể:

```typescript
// adapters/http/EnrollmentHttpRequest.ts
export type EnrollmentHttpRequest = Readonly<{
  params: {
    offeringId?: string;
  };
  // HTTP framework adapter đã chuẩn hóa header name thành chữ thường.
  headers: {
    "idempotency-key"?: string;
  };
  // Principal do middleware xác thực đáng tin cậy cấp.
  principal: { learnerId: string } | null;
  // Correlation ID do middleware tin cậy tạo/chuẩn hóa.
  correlationId: string;
}>;
```

### 8.1. Controller không nhận learnerId tự khai từ client

```typescript
// adapters/http/RequestEnrollmentController.ts
import type {
  RequestEnrollmentInputPort
} from "../../application/enrollments/RequestEnrollmentContract";
import {
  type HttpResponse,
  problemResponse
} from "./HttpResponse";
import type { EnrollmentHttpRequest }
  from "./EnrollmentHttpRequest";
import { EnrollmentHttpPresenter }
  from "./EnrollmentHttpPresenter";

export interface UnexpectedErrorLogger {
  unexpected(
    error: unknown,
    context: { correlationId: string }
  ): void;
}

const OFFERING_ID = /^[A-Za-z0-9_-]{1,64}$/;
const REQUEST_KEY = /^[A-Za-z0-9_-]{8,128}$/;

export class RequestEnrollmentController {
  constructor(
    private readonly useCase: RequestEnrollmentInputPort,
    private readonly presenter: EnrollmentHttpPresenter,
    private readonly logger: UnexpectedErrorLogger
  ) {}

  async handle(
    request: EnrollmentHttpRequest
  ): Promise<HttpResponse> {
    const correlationId = request.correlationId;

    if (!request.principal) {
      return problemResponse(
        401, "UNAUTHENTICATED",
        "Cần đăng nhập để đăng ký lớp.", correlationId,
        {}, { "www-authenticate": "Bearer" }
      );
    }

    const offeringId = request.params.offeringId?.trim() ?? "";
    const requestId =
      request.headers["idempotency-key"]?.trim() ?? "";

    if (!OFFERING_ID.test(offeringId)) {
      return problemResponse(
        400, "INVALID_OFFERING_ID",
        "Mã đợt mở lớp không đúng định dạng.", correlationId
      );
    }

    if (!REQUEST_KEY.test(requestId)) {
      return problemResponse(
        400, "INVALID_IDEMPOTENCY_KEY",
        "Thiếu hoặc sai định dạng khóa yêu cầu.", correlationId
      );
    }

    try {
      const result = await this.useCase.execute({
        offeringId,
        requestId,
        learnerId: request.principal.learnerId
      });
      return this.presenter.present(result, correlationId);
    } catch (error: unknown) {
      this.logger.unexpected(error, { correlationId });
      return problemResponse(
        500, "INTERNAL_ERROR",
        "Không thể hoàn tất yêu cầu. Vui lòng dùng mã theo dõi khi liên hệ hỗ trợ.",
        correlationId
      );
    }
  }
}
```

Controller chỉ xử lý **trường giao thức, xác thực và cấu trúc input**; use case chịu trách nhiệm ủy quyền/chính sách chi tiết và điều phối domain/output port. Nếu application còn có caller khác như CLI, input contract vẫn phải tự bảo vệ các điều kiện cần thiết chứ không hoàn toàn tin HTTP.

Các regex `OFFERING_ID` và `REQUEST_KEY` là **quy ước ví dụ**, không phải giới hạn chuẩn cho mọi API. Nếu dùng UUID, ULID hoặc idempotency key có ký tự khác, cần thống nhất với client và documentation trước khi áp dụng.

### 8.2. Vì sao không map mọi exception thành 400 hoặc 409?

`try/catch` trên chỉ là **lớp bảo vệ chung** cho lỗi không mong đợi. Những nhánh nghiệp vụ dự kiến đã có kiểu kết quả; exception không rõ nguồn không được hiểu là “lớp đã đầy”. Logger ghi thông tin nội bộ theo chính sách kiểm soát dữ liệu; HTTP body chỉ chứa `INTERNAL_ERROR` và correlation ID.

**Quan trọng:** 500 không chứng minh thao tác chưa commit. Nếu một output port có thể bị mất phản hồi sau khi gửi COMMIT, implementation phải phân loại thành `OUTCOME_UNKNOWN` khi có thể, để use case trả đúng result. Một exception bất ngờ vẫn cần điều tra/đối soát theo request ID, không cho client tự động tạo request ID mới khi thấy 500.

### 8.3. Framework chuyển response model thành response thật

Ví dụ diễn giải ở mức pseudo-code:

```text
HTTP framework route:
  1. Gọi middleware xác thực và cấp correlationId.
  2. Đọc route param, header đã chuẩn hóa.
  3. Gọi RequestEnrollmentController.handle(incomingRequest).
  4. Set từng response header từ HttpResponse.
  5. Set status code.
  6. Nếu body không có: kết thúc response.
     Nếu body có: serialize theo content-type đã chỉ định.
```

Adapter framework là nơi dùng `res.status(...)`, `ResponseEntity` hoặc các API tương đương. Không chuyển nguyên `res`/`req` vào use case và không bắt entity import serializer.

## 9. Ví dụ trao đổi HTTP: thành công, xung đột và lỗi chưa biết

### 9.1. Tạo yêu cầu thành công: 201, nhưng trạng thái vẫn PENDING

```http
POST /offerings/O-17/enrollments HTTP/1.1
Authorization: Bearer <redacted>
Idempotency-Key: REQ-2026-001

HTTP/1.1 201 Created
Content-Type: application/json; charset=utf-8
Location: /enrollments/E-101
Cache-Control: no-store

{
  "data": {
    "enrollmentId": "E-101",
    "status": "PENDING"
  }
}
```

Ở đây URI và mã giả là ví dụ, không phải hệ thống thật. 201 xác nhận **đã tạo một yêu cầu đăng ký**; phần `status: PENDING` thể hiện tình trạng nghiệp vụ thực tế. Nếu client gửi lại cùng idempotency key và payload, trong contract minh họa use case replay cùng kết quả/ID, không tạo E-102.

### 9.2. Đợt lớp đầy: 409 và mã nghiệp vụ riêng

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Conflict",
  "status": 409,
  "code": "OFFERING_FULL",
  "detail": "Đợt lớp đã đủ chỗ.",
  "correlationId": "TRACE-123"
}
```

Nếu lớp **đã đóng**, presenter vẫn có thể trả 409 nhưng `code` là `OFFERING_CLOSED`. Client dựa vào `code` để hiện lời giải thích phù hợp, không suy đoán chỉ từ 409.

### 9.3. Chưa xác minh kết quả ghi: 503 nhưng không được coi là rollback

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "code": "OUTCOME_UNKNOWN",
  "detail": "Chưa xác minh được kết quả. Tra cứu hoặc thử lại bằng cùng khóa yêu cầu.",
  "correlationId": "TRACE-123",
  "requestId": "REQ-2026-001"
}
```

Nếu database **đã commit nhưng phản hồi bị mất**, retry cùng `requestId`/payload phải đọc lại quyết định đã ghi. Retry với **requestId mới** có thể sinh yêu cầu thứ hai hoặc gây xung đột khó đối soát. Vì vậy transport error và business outcome phải được phân biệt cả trong API documentation lẫn frontend.

## 10. Mapping HTTP là quyết định của adapter, không làm mất contract nghiệp vụ

Một số trường hợp cần thỏa thuận từ đầu:

### 10.1. Yêu cầu đã tồn tại: 200 hay 409?

Nếu `ALREADY_ENROLLED` nghĩa “mục tiêu đã đạt và hệ thống trả lại đăng ký hiện có” thì **200 OK** có thể hợp lý. Nếu nghiệp vụ yêu cầu “không được đăng ký lần nữa” như một hành động bị từ chối, **409 Conflict** có thể đúng hơn. Hãy chốt ngữ nghĩa cùng chuyên gia nghiệp vụ và giữ ổn định trong API.

Trong code minh họa, `ALREADY_ENROLLED` trả 200 kèm ID và `alreadyEnrolled: true`. **Replay với cùng requestId** lại giữ kết quả ban đầu `CREATED`/201 nếu yêu cầu gốc đã tạo tài nguyên; không được đổi sang 200 chỉ vì lúc retry nó đã tồn tại, nếu contract idempotency hứa replay nguyên kết quả.

### 10.2. Hết chỗ không đồng nghĩa bị rate-limit

`OFFERING_FULL` là trạng thái của tài nguyên nghiệp vụ, do đó **409** là một lựa chọn phù hợp. **429** dành cho việc client gửi quá nhiều request theo chính sách giới hạn tần suất/quota. Cùng là “giới hạn”, nhưng **nguyên nhân và cách khôi phục khác nhau**.

### 10.3. 412 khi dùng optimistic concurrency qua HTTP

Một API cập nhật đăng ký có thể yêu cầu header `If-Match` chứa ETag. Nếu ETag không còn khớp phiên bản tài nguyên, adapter có thể trả **412 Precondition Failed**, phân biệt với `409` cho xung đột quy tắc nghiệp vụ không do điều kiện HTTP.

Ví dụ:

```http
PATCH /enrollments/E-101 HTTP/1.1
If-Match: "version-3"

HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
```

Không nên dùng 412 cho mọi lost update nếu API **không sử dụng conditional request** hoặc version contract tương ứng; các ngữ nghĩa khác có thể yêu cầu 409.

### 10.4. 204 phải thực sự không có response body

Nếu một thao tác `CancelEnrollment` thành công và không cần trả dữ liệu, presenter có thể trả:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store
```

Không gửi JSON `{}` hoặc error envelope sau status 204. Nếu muốn trả trạng thái mới cùng ID thì **200** với body là lựa chọn rõ hơn.

### 10.5. Lỗi 500 và lỗi 503 không thay nhau một cách cơ học

- `500`: không có nhánh lỗi được mô hình hóa đủ để hoàn tất phản hồi; có thể là bug hoặc lỗi không xác định.
- `503`: dịch vụ tạm không thể xử lý theo contract; có thể thích hợp cho phụ thuộc không sẵn sàng hoặc yêu cầu chưa thể xác minh theo thiết kế. Việc trả `Retry-After` chỉ nên làm nếu biết được thông tin retry phù hợp, không đoán bừa.
- `504`: phù hợp ở vai trò gateway/proxy khi upstream không đáp ứng đúng hạn, nhưng **không chứng minh side effect không xảy ra**.

Dù mapping ở HTTP khác nhau, application cần giữ đúng thông tin mức chắc chắn của kết quả để client/nhân viên hỗ trợ ra quyết định an toàn.

## 11. Mở rộng sang GraphQL, gRPC và message consumer

Cùng một use case có thể phục vụ nhiều giao thức. **Không nên nhúng HTTP status vào `RequestEnrollmentResult`** chỉ vì HTTP là kênh triển khai đầu tiên.

| Kết quả ứng dụng | HTTP adapter | GraphQL adapter (một phương án) | gRPC adapter (một phương án) |
| --- | --- | --- | --- |
| `CREATED` | 201 + ID/status | Mutation trả data tạo mới | Trả response thành công với ID/status |
| `OFFERING_FULL` | 409 + `OFFERING_FULL` | Error hoặc typed union có `extensions.code` | `FAILED_PRECONDITION` + domain code ở details |
| `OFFERING_NOT_FOUND` | 404 | Error `NOT_FOUND` | `NOT_FOUND` |
| `ACCESS_DENIED` | 403 hoặc 404 theo policy | Error `FORBIDDEN` hoặc phương án che thông tin | `PERMISSION_DENIED` |
| `IDEMPOTENCY_CONFLICT` | 409 | Error `IDEMPOTENCY_CONFLICT` | `ALREADY_EXISTS` hoặc `FAILED_PRECONDITION` theo contract |
| `SERVICE_UNAVAILABLE` | 503 | Error `SERVICE_UNAVAILABLE` | `UNAVAILABLE` |
| `OUTCOME_UNKNOWN` | 503 với mã riêng | Error có `OUTCOME_UNKNOWN` + request ID | Trạng thái phù hợp + details ghi rõ outcome chưa biết |

Đây là **các mapping tham khảo**, không phải quy định duy nhất của mọi schema/protocol. GraphQL thường có thể trả HTTP 200 cho một operation chứa lỗi trong `errors`; vì thế client GraphQL phải đọc **lỗi có cấu trúc** của schema, không suy từ HTTP status. gRPC cần giữ canonical status code và dữ liệu lỗi chi tiết phù hợp.

### 11.1. Message consumer không có “HTTP response”

Với input adapter đọc message broker, “ack” nghĩa broker đã nhận xác nhận xử lý theo một quy tắc delivery cụ thể; nó không đương nhiên đồng nghĩa một mục tiêu nghiệp vụ đã hoàn thành. Khi có exception hoặc retry:

- Phải xác định khi nào ack, nack, retry hoặc dead-letter.
- Side effect phải có cơ chế idempotency theo event/request ID nếu có thể nhận lại message.
- Nếu commit nghiệp vụ thành công nhưng ack mất, message có thể được giao lại.
- Không phát event `EnrollmentConfirmed` khi use case mới chỉ tạo `PENDING`.

Phần **trạng thái nghiệp vụ** vẫn do application/domain định nghĩa, còn cách ack/broker error là việc của message adapter.

## 12. Trình bày lỗi an toàn: không rò rỉ dữ liệu và không đánh tráo kết quả

Mã lỗi và body cũng là ranh giới bảo mật:

1. **Authentication:** không dùng `learnerId` từ body làm principal; lấy từ middleware đã kiểm chứng chữ ký/token/session.
2. **Authorization:** kiểm tra người có quyền với tài nguyên; cân nhắc trả 404 khi việc lộ sự tồn tại gây rủi ro.
3. **Log:** correlation ID, kind lỗi, adapter và thời điểm có thể được ghi; tránh log token, mật khẩu, PII, số thẻ hoặc request payload nhạy cảm.
4. **Thông báo:** detail dành cho client nên ngắn, không tiết lộ query SQL hay đường dẫn nội bộ; stack trace chỉ ở kênh nội bộ có phân quyền.
5. **Validation:** thông báo field nào sai nếu an toàn, nhưng không phản chiếu input vô điều kiện, tránh output injection và thông tin lộ.
6. **Content negotiation và serialization:** response phải có `Content-Type` phù hợp; dữ liệu lỗi định dạng nhất quán để client parse an toàn.
7. **Cache:** status/đơn đăng ký riêng tư nên có chính sách cache phù hợp; ví dụ dùng `no-store`.
8. **Không nói dối bằng HTTP:** 5xx hoặc timeout không được mô tả là “chắc chắn chưa tạo yêu cầu” nếu thiếu bằng chứng.

**Correlation ID không phải idempotency key.** Correlation ID dùng theo dõi chuỗi xử lý; idempotency key định danh một tác dụng phụ cần chống thực hiện lại. Không nên sử dụng thay thế nhau một cách tùy tiện.

## 13. Kiểm thử presenter thuần bằng Vitest

Phép ánh xạ là một hàm có đầu vào rõ, phù hợp unit test **không cần server hay database**.

```typescript
// tests/EnrollmentHttpPresenter.test.ts
import { describe, expect, it } from "vitest";
import { EnrollmentHttpPresenter }
  from "../adapters/http/EnrollmentHttpPresenter";

describe("EnrollmentHttpPresenter", () => {
  const presenter = new EnrollmentHttpPresenter();
  const traceId = "TRACE-123";

  it("trả 201 và PENDING khi application đã tạo yêu cầu", () => {
    const response = presenter.present({
      kind: "CREATED",
      enrollmentId: "E-101",
      status: "PENDING"
    }, traceId);

    expect(response.status).toBe(201);
    expect(response.headers.location)
      .toBe("/enrollments/E-101");
    expect(response.body).toEqual({
      data: { enrollmentId: "E-101", status: "PENDING" }
    });
  });

  it("hết chỗ và đóng lớp đều là 409 nhưng có mã khác", () => {
    const full = presenter.present({ kind: "OFFERING_FULL" }, traceId);
    const closed = presenter.present(
      { kind: "OFFERING_CLOSED" }, traceId
    );

    expect(full.status).toBe(409);
    expect(closed.status).toBe(409);
    expect(full.body).toMatchObject({
      code: "OFFERING_FULL",
      status: 409
    });
    expect(closed.body).toMatchObject({
      code: "OFFERING_CLOSED",
      status: 409
    });
  });

  it("không biến thiếu điều kiện thành lỗi 500", () => {
    const response = presenter.present(
      { kind: "LEARNER_NOT_ELIGIBLE" }, traceId
    );

    expect(response.status).toBe(422);
    expect(response.body).toMatchObject({
      code: "LEARNER_NOT_ELIGIBLE"
    });
  });

  it("không khẳng định rollback khi kết quả commit chưa biết", () => {
    const response = presenter.present({
      kind: "OUTCOME_UNKNOWN",
      requestId: "REQ-2026-001"
    }, traceId);

    expect(response.status).toBe(503);
    expect(response.headers["content-type"])
      .toBe("application/problem+json");
    expect(response.body).toMatchObject({
      code: "OUTCOME_UNKNOWN",
      requestId: "REQ-2026-001"
    });
  });

  it("không coi yêu cầu đã tồn tại là tạo mới", () => {
    const response = presenter.present({
      kind: "ALREADY_ENROLLED",
      enrollmentId: "E-101",
      status: "CONFIRMED"
    }, traceId);

    expect(response.status).toBe(200);
    expect(response.body).toMatchObject({
      data: { alreadyEnrolled: true, status: "CONFIRMED" }
    });
  });
});
```

Các test này kiểm tra **cách presenter thể hiện kết quả**, không chứng minh output port đã bảo đảm transaction nguyên tử hay idempotency. Cần test khác cho tầng lưu trữ.

## 14. Kiểm thử Controller: không gọi use case khi request sai

Ta tạo fake input port để kiểm tra controller chỉ thực hiện bước chuyển giao thức, không yêu cầu PostgreSQL hoặc HTTP server thật.

```typescript
// tests/RequestEnrollmentController.test.ts
import { expect, it } from "vitest";
import { RequestEnrollmentController }
  from "../adapters/http/RequestEnrollmentController";
import { EnrollmentHttpPresenter }
  from "../adapters/http/EnrollmentHttpPresenter";
import type {
  RequestEnrollmentInput,
  RequestEnrollmentInputPort
} from "../application/enrollments/RequestEnrollmentContract";

function buildController(port: RequestEnrollmentInputPort) {
  const logged: unknown[] = [];
  const logger = {
    unexpected(error: unknown) {
      logged.push(error);
    }
  };
  return {
    controller: new RequestEnrollmentController(
      port, new EnrollmentHttpPresenter(), logger
    ),
    logged
  };
}

const valid = {
  params: { offeringId: "O-17" },
  headers: { "idempotency-key": "REQ-2026-001" },
  principal: { learnerId: "L-9" },
  correlationId: "TRACE-123"
};

it("truyền principal đã xác thực thay vì learnerId do client tự khai",
  async () => {
    let seen: RequestEnrollmentInput | undefined;
    const port: RequestEnrollmentInputPort = {
      async execute(input) {
        seen = input;
        return {
          kind: "CREATED",
          enrollmentId: "E-101",
          status: "PENDING"
        };
      }
    };
    const { controller } = buildController(port);

    const response = await controller.handle(valid);

    expect(seen).toEqual({
      offeringId: "O-17",
      learnerId: "L-9",
      requestId: "REQ-2026-001"
    });
    expect(response.status).toBe(201);
  }
);

it("401 khi chưa xác thực và không gọi application", async () => {
  let called = false;
  const port: RequestEnrollmentInputPort = {
    async execute() {
      called = true;
      return { kind: "OFFERING_FULL" };
    }
  };
  const { controller } = buildController(port);

  const response = await controller.handle({
    ...valid, principal: null
  });

  expect(response.status).toBe(401);
  expect(called).toBe(false);
});

it("400 khi thiếu khóa idempotency và không gọi application",
  async () => {
    let called = false;
    const port: RequestEnrollmentInputPort = {
      async execute() {
        called = true;
        return { kind: "OFFERING_FULL" };
      }
    };
    const { controller } = buildController(port);

    const response = await controller.handle({
      ...valid, headers: {}
    });

    expect(response.status).toBe(400);
    expect(response.body).toMatchObject({
      code: "INVALID_IDEMPOTENCY_KEY"
    });
    expect(called).toBe(false);
  }
);

it("lỗi ngoài hợp đồng trả 500 an toàn và có log nội bộ",
  async () => {
    const port: RequestEnrollmentInputPort = {
      async execute() {
        throw new Error("DB_PRIVATE_CONNECTION_STRING");
      }
    };
    const { controller, logged } = buildController(port);

    const response = await controller.handle(valid);

    expect(response.status).toBe(500);
    expect(response.body).toMatchObject({
      code: "INTERNAL_ERROR",
      correlationId: "TRACE-123"
    });
    expect(JSON.stringify(response.body))
      .not.toContain("DB_PRIVATE_CONNECTION_STRING");
    expect(logged).toHaveLength(1);
  }
);
```

Fake giúp xác minh **nguồn danh tính, validation giao thức, status, body và error boundary**. Test riêng của middleware xác thực phải bảo đảm `principal` được tạo từ credential hợp lệ; controller test không thể chứng minh chữ ký JWT hay permission policy hoạt động đúng.

### Các tình huống nên kiểm tra thêm

- `OFFERING_NOT_FOUND` trả 404, `ACCESS_DENIED` trả 403 hoặc 404 theo chính sách bảo mật.
- `IDEMPOTENCY_CONFLICT` trả 409 với mã/giải thích đúng.
- `OUTCOME_UNKNOWN` không bị biến thành “tạo mới thất bại chắc chắn”; body cho phép đối soát bằng key.
- Header `content-type` và `cache-control` được giữ khi dùng framework thực.
- Khi trả 204, framework không serialize JSON hay xuất body.
- Header/mã giao thức được chuẩn hóa đúng khi gọi từ reverse proxy hoặc nhiều framework.
- Lỗi bất ngờ không lộ stack trace, SQLSTATE hoặc dữ liệu người dùng khác trong response.
- Client không dựa vào chuỗi `detail` bản địa hóa để xử lý; chỉ dùng `code`.

## 15. Kiểm thử tích hợp và hợp đồng: điều unit test không chứng minh được

Một controller/presenter test có thể pass trong khi **SQL adapter nói sai về hậu điều kiện**. Nếu `RequestEnrollment` nhận “đã tạo” sau khi chỉ ghi message vào queue, presenter trả đúng `201` theo kiểu dữ liệu nhưng toàn hệ thống đã **vi phạm contract**.

Cần kiểm thử nhiều lớp:

| Cấp | Cần chứng minh | Ví dụ |
| --- | --- | --- |
| **Unit presenter** | Result kind → HTTP status/header/body đúng | `CREATED` → 201; `FULL` → 409 |
| **Unit controller** | Parse input, principal, validation, gọi input port một lần | Thiếu key → 400 không gọi use case |
| **Use-case test** | Domain/application chọn đúng result và policy | Lớp đầy → `OFFERING_FULL`, không tạo đăng ký |
| **Output adapter contract test** | Transaction/idempotency, xử lý lỗi vận hành đúng | Cùng key gọi lại chỉ có một enrollment |
| **HTTP integration test** | Router, middleware, serialization, content-type đúng | `application/problem+json` không bị ghi đè |
| **Security test** | Không giả mạo principal, không rò dữ liệu tài nguyên | Client không thể đăng ký hộ người khác |
| **E2E test** | Mục tiêu người dùng thực sự đúng từ đầu đến cuối | Tạo `PENDING`, chưa có event `CONFIRMED` |
| **Architecture test** | Không có import ngược tầng | `application/**` không import HTTP/ORM |

### Kiểm thử sự cố commit-unknown

Một bài test quan trọng với hệ thống có tác dụng phụ:

1. Client gửi `requestId = REQ-2026-001`.
2. Database hoàn tất transaction tạo enrollment, nhưng mất kết nối trước khi adapter nhận ACK.
3. Output adapter/application trả `OUTCOME_UNKNOWN` thay vì `OFFERING_FULL` hoặc rollback giả.
4. HTTP presenter trả mã lỗi riêng và yêu cầu dùng lại key, không nói “chưa có đăng ký”.
5. Client tra cứu hoặc gửi lại **cùng key/cùng payload**.
6. Hạ tầng replay kết quả đã ghi, trả lại **cùng enrollmentId**, không tạo thêm row hay chiếm thêm suất.

Không thể chứng minh điều này chỉ bằng fake trong một process; cần integration/fault-injection test với hạ tầng gần thực tế, theo chiến lược transaction/idempotency được chọn.

### Một lỗi thường bị bỏ qua: mapping đúng nhưng contract sai

**201 Created** chỉ phản ánh đúng khi application thật sự có khả năng xác nhận tài nguyên đã được tạo theo hợp đồng. Nếu output adapter mới chỉ trả `202 Accepted` của dịch vụ đối tác, use case không được ánh xạ thành `CREATED` trừ khi có bước xác minh quyết định cuối. Việc chuyển từ sync sang async có thể cần **đổi result contract/use case**, không chỉ sửa status code HTTP.

## 16. Khi nào cần cập nhật bảng ánh xạ?

Có ít nhất bốn tình huống:

1. **Thêm kết quả nghiệp vụ:** application có `ENROLLMENT_PERIOD_EXPIRED`; cập nhật result union, presenter, API documentation và test.
2. **Thay quy trình:** trước đây `RequestEnrollment` tạo `PENDING` ngay, nay chỉ đưa vào queue; xem lại input/output contract và 201 vs 202.
3. **Đổi giao thức:** HTTP sang gRPC hoặc GraphQL; dùng adapter mới nhưng **không ép application return HTTP code**.
4. **Thay công nghệ lưu trữ:** PostgreSQL sang API ngoài; xác minh error semantics, atomicity, idempotency. Nếu không giữ được contract, phải làm rõ thay đổi chính sách/hành vi trước khi triển khai.

### Quản trị tương thích API

Khi thay mapping, cần xác định:

- Frontend có đang phụ thuộc vào `status` hay `code` nào?
- Có cần hỗ trợ hai dạng response trong giai đoạn migration?
- Error code nào là **hợp đồng công khai**, không được đổi tùy tiện?
- Kết quả bất đồng bộ có cần trạng thái/trang tra cứu riêng?
- Có dashboard theo dõi thay đổi tỷ lệ 2xx/4xx/5xx để tránh “giảm lỗi” giả chỉ vì đổi status?
- Có contract test đảm bảo lỗi bảo mật không trả quá nhiều thông tin sau khi nâng framework?

Một thay đổi `OFFERING_FULL` từ 409 sang 200 với body `success:false` có thể phá client và metrics; không nên làm chỉ để dashboard “trông xanh hơn”.

## 17. Những lỗi thiết kế thường gặp

| Dấu hiệu | Vì sao có vấn đề | Cách điều chỉnh |
| --- | --- | --- |
| Use case trả `ResponseEntity` hoặc `res.status(409)` | Lõi phụ thuộc HTTP/framework | Trả application result có `kind` nghiệp vụ |
| Controller gọi SQL để xét còn chỗ | Policy và concurrency phân tán ở adapter | Dùng use case/domain và output port có bảo đảm |
| Mọi lỗi đều trả 200 + `success:false` | Trái kỳ vọng protocol client, khó quan sát | Chọn 4xx/5xx phù hợp, body có code rõ |
| Mọi exception đều trả 400 | Bug hoặc mất kết nối bị nói thành lỗi khách | Phân biệt validation, business, vận hành |
| Mọi lỗi domain đều trả 500 | Client không biết cách phục hồi, monitoring sai | Bảng ánh xạ từ result kind sang mã phù hợp |
| `OFFERING_FULL` bị đổi thành 429 | Nhầm chỉ tiêu nghiệp vụ với rate limit | 409 và code cụ thể trong ví dụ |
| Trả 201 khi chỉ enqueue message | Hứa tạo tài nguyên đã hoàn tất | Dùng 202 hoặc đổi contract có theo dõi |
| Trả 204 cùng JSON body | Vi phạm ngữ nghĩa No Content | 204 không body, hoặc 200 có body |
| Trả lỗi 503 và bảo khách dùng request ID mới | Có thể ghi trùng nếu COMMIT đã xảy ra | Bảo toàn idempotency key/đối soát |
| Presenter đổi `PENDING` thành `CONFIRMED` | Giao diện làm sai kết quả miền | Giữ trạng thái thật từ result |
| Trả raw SQL exception/stack trace | Rò hạ tầng, thông tin nhạy cảm | Error boundary, code ổn định, log có kiểm soát |
| Không kiểm thử nhánh mới của result union | Presenter bỏ sót kết quả, trả undefined | Exhaustive switch + unit test |
| Controller lấy `learnerId` từ JSON body | Có nguy cơ giả mạo danh tính | Dùng principal đã xác thực và policy quyền |
| API client parse `detail` để ra quyết định | Chuỗi có thể đổi/ngôn ngữ hóa | Dùng `code`/type ổn định |
| Dùng correlation ID làm khóa idempotency | Theo dõi request bị trộn với chống side effect lặp | Thiết kế hai ID có mục đích riêng |

## 18. Checklist trước khi hoàn thành một controller

1. **Result contract rõ:** mỗi nhánh ứng dụng có ý nghĩa và hậu điều kiện riêng?
2. **Bảng mapping đầy đủ:** mọi `kind` có HTTP status, body và header rõ ràng?
3. **Đúng ngữ nghĩa thành công:** 201/202/204 khác nhau; trạng thái domain không bị đổi?
4. **Business vs operational:** lỗi dự kiến và hạ tầng không bị gộp; timeout không bị coi là rollback?
5. **Input hợp lệ:** route/header/body được parse và validate ở boundary; không biến logic domain thành logic controller?
6. **Auth đúng:** principal tin cậy; 401/403/404 theo policy; không lộ tài nguyên nhạy cảm?
7. **Body lỗi an toàn:** mã ổn định, detail không lộ internals, correlation ID có kiểm soát?
8. **Header đúng:** `Content-Type` cho JSON/Problem Details, `Location` khi tài nguyên có URI, `Retry-After` chỉ khi có cơ sở?
9. **Client retry an toàn:** idempotency key và hướng dẫn xử lý `OUTCOME_UNKNOWN` được giữ nguyên?
10. **Không import ngược:** domain/application không import HTTP response type, framework hoặc SQL adapter?
11. **Kiểm thử ranh giới:** unit controller/presenter, API integration, security và contract test adapter thật?
12. **API documentation đồng bộ:** các mã response, error code, examples và versioning phù hợp với implementation?

Một phép thử hữu ích: hãy thay HTTP controller bằng CLI adapter. Nếu muốn giữ nguyên use case, **các kết quả trong application phải vẫn có nghĩa mà không cần biết HTTP status**.

## 19. Bài tập thực hành

**Bài tập A — Phân loại status:** Với các kết quả `CREATED`, `OFFERING_FULL`, `OFFERING_CLOSED`, `LEARNER_NOT_ELIGIBLE`, `ACCESS_DENIED` và `OUTCOME_UNKNOWN`, chọn status HTTP và body có mã ổn định. Giải thích các lựa chọn 409/422/403/503 theo giả định nghiệp vụ.

**Bài tập B — Phân biệt 201 và 202:** Hệ thống ban đầu tạo ngay `Enrollment(PENDING)` trong database rồi trả 201. Sau khi tái cấu trúc, controller chỉ gửi message vào queue và trả trước khi worker xử lý. Hãy đề xuất thay đổi cần thiết cho application contract, presenter, response body và API documentation.

**Bài tập C — Error boundary:** Một controller bắt mọi exception và trả `400 Bad Request`. Hãy viết lại thành các nhánh: validation giao thức, từ chối nghiệp vụ, lỗi phụ thuộc có thể retry, kết quả ghi chưa biết, exception ngoài hợp đồng. Vì sao 500 không tự chứng minh rollback?

**Bài tập D — Bảo mật:** Request body có `learnerId="L-2"` nhưng principal xác thực là `L-1`. Đâu là ID đưa vào use case? Nếu có tính năng đăng ký hộ, hệ thống cần kiểm tra quyền ở đâu? Khi nào chọn 403 hoặc 404?

**Bài tập E — Đổi giao thức:** Dùng cùng `RequestEnrollmentResult`, thiết kế GraphQL mutation và gRPC method. Giải thích vì sao GraphQL HTTP 200 vẫn có thể mang lỗi ở `errors`, và vì sao gRPC cần status/details riêng.

**Bài tập F — Lỗi sau commit:** Mất mạng sau khi database commit, client nhận `OUTCOME_UNKNOWN`. Vẽ sequence diagram cho retry cùng key/payload, xác định một integration test cần chạy với database thật và những thông báo client tuyệt đối không nên hiển thị.

**Bài tập G — Test presenter:** Viết thêm Vitest test cho `IDEMPOTENCY_CONFLICT`, `ACCESS_DENIED` và `OFFERING_NOT_FOUND`; kiểm tra cả status, `content-type`, body `code` và không lộ chi tiết SQL.

**Bài tập H — Phân biệt 409/412:** Một endpoint cập nhật yêu cầu đăng ký sử dụng ETag/`If-Match`. Tạo kịch bản ETag sai dẫn đến 412, và kịch bản ETag đúng nhưng trạng thái `CANCELLED` không cho xác nhận dẫn đến 409. Chỉ rõ hai lỗi khác nhau thế nào.

### Câu hỏi tự kiểm tra

1. Use case nên biết HTTP 409 không? Vì sao?
2. Tại sao `CREATED` kèm `PENDING` có thể trả 201 mà không có nghĩa đã xác nhận vào lớp?
3. Khi nào 202 khác 201, và có thể trả 202 cho một kết quả **không biết đã nhận hay chưa** không?
4. Vì sao 401 khác 403, và lúc nào 404 có thể được chọn để che thông tin?
5. Tại sao 429 không đại diện cho đợt lớp đã đủ chỉ tiêu?
6. Lợi ích của `assertNever` trong presenter là gì?
7. Những trường hợp nào cần `OUTCOME_UNKNOWN`, và client nên retry như thế nào?
8. Vì sao controller test có fake không thể chứng minh tính nguyên tử của SQL adapter?
9. Correlation ID khác idempotency key về mục đích và phạm vi như thế nào?
10. Khi thay HTTP bằng gRPC, tầng nào nên thay, tầng nào cần giữ nguyên?

## 20. Kết luận

**Controller và presenter là các bộ chuyển ngữ**, không phải nơi phát minh kết quả nghiệp vụ. Use case định nghĩa điều gì đã xảy ra qua result/exception có ý nghĩa; HTTP adapter quyết định cách truyền đạt bằng **status code, header, JSON hoặc Problem Details**; các adapter gRPC, GraphQL hay message broker có thể dùng cách biểu diễn khác mà không ép ứng dụng đổi ngôn ngữ miền.

Một phép ánh xạ đúng phải bảo toàn **hậu điều kiện, quyền truy cập và độ chắc chắn của kết quả**. Không biến `PENDING` thành `CONFIRMED`, không biến `OUTCOME_UNKNOWN` thành “đã rollback” và không dùng chung một lỗi cho mọi thất bại. Khi result contract, error taxonomy, idempotency, Dependency Rule và kiểm thử ranh giới được thiết kế rõ ràng, hệ thống có thể thay controller/framework/giao thức mà **giữ nguyên chính sách nghiệp vụ cốt lõi**.
