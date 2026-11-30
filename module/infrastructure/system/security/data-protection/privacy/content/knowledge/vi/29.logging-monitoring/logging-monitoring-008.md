# Correlation mà không làm lộ dữ liệu

> **Chương:** Nhật ký và giám sát  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và thực hiện quyền của chủ thể dữ liệu đến Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **correlation** trong logging và monitoring: liên kết các sự kiện thuộc cùng yêu cầu, giao dịch hoặc luồng nghiệp vụ để điều tra lỗi và sự cố bảo mật.
2. Phân biệt **request ID, trace ID, span ID, event ID và định danh chủ thể được giả danh**, biết lúc nào cần dùng từng loại.
3. Thiết kế log có cấu trúc, có thể truy vết giữa các dịch vụ nhưng không ghi trực tiếp dữ liệu cá nhân, bí mật xác thực hoặc nội dung nghiệp vụ không cần thiết.
4. Nhận diện nơi dữ liệu nhạy cảm lọt vào log, trace, metric, thông báo cảnh báo, hệ thống tìm kiếm và nền tảng giám sát bên thứ ba.
5. Vận dụng **Privacy by Design** để kiểm soát thu thập, chia sẻ, truy cập, thời hạn lưu giữ, xóa dữ liệu giám sát và đánh giá tác động quyền riêng tư.
6. Thực hiện kiểm thử bảo đảm khả năng correlation vẫn hoạt động khi đã giảm thiểu dữ liệu ghi nhận.

## 2. Correlation là gì, và vì sao dễ gây lộ dữ liệu?

Trong hệ thống nhiều dịch vụ, một thao tác có thể đi qua gateway, dịch vụ định danh, dịch vụ nghiệp vụ, hàng đợi, cơ sở dữ liệu và công cụ gửi thông báo. Khi lỗi xảy ra, người vận hành cần nối các dòng log của **cùng một luồng xử lý**.

**Correlation** là việc liên kết các sự kiện, phép đo hoặc span liên quan với nhau nhờ định danh tương quan và ngữ cảnh kỹ thuật phù hợp. Ví dụ:

~~~text
[10:00:01] gateway    trace=ab12... status=202
[10:00:01] identity   trace=ab12... event=auth.request_accepted
[10:00:02] queue      trace=ab12... event=notification.enqueued
[10:00:03] worker     trace=ab12... event=notification.delivery_failed
~~~

Từ cùng một trace ID, nhóm vận hành biết thông báo thất bại ở worker mà không cần đưa email, số điện thoại, nội dung thông báo hay token xác thực vào log.

**Vấn đề riêng tư xuất hiện** khi đội ngũ tìm cách correlation bằng dữ liệu có sẵn như email, số điện thoại, số giấy tờ, IP, URL chứa token hoặc toàn bộ request body. Cách đó có thể tiện trong thời gian đầu nhưng tạo ra một kho dữ liệu thứ cấp, được nhiều nhân viên và hệ thống giám sát truy cập, có thể tồn tại lâu hơn dữ liệu nghiệp vụ.

Ví dụ một dòng log không phù hợp:

~~~text
ERROR password_reset email=lan@example.org
token=eyJ...  url=/reset?token=eyJ...  reason=provider_timeout
~~~

Nó đưa thông tin nhận diện và có thể cả **bí mật dùng để đặt lại mật khẩu** vào hệ thống log. Dù bảng nghiệp vụ được bảo vệ tốt, nhật ký trở thành đường rò rỉ mới.

Mục tiêu của bài học: **quan sát được luồng hệ thống bằng định danh kỹ thuật và dữ liệu tối thiểu**, đồng thời kiểm soát quyền, thời gian lưu và mục đích truy cập những gì vẫn cần ghi.

## 3. Chọn đúng loại định danh correlation

| Định danh | Phạm vi và công dụng | Thực hành phù hợp | Rủi ro nếu lạm dụng |
|---|---|---|---|
| **Trace ID** | Nối toàn bộ hành trình của một thao tác qua nhiều service/span. | Sinh ngẫu nhiên với đủ độ dài, truyền qua các service được phép. | Nếu tái sử dụng lâu dài hoặc đưa vào kênh công khai, có thể nối các hành động ngoài dự kiến. |
| **Span ID** | Nhận diện một bước xử lý trong trace, liên kết quan hệ cha–con. | Phát sinh riêng cho span; gắn với trace ID. | Ghi kèm thuộc tính nhạy cảm có thể tiết lộ dữ liệu trong span. |
| **Request ID** | Truy vết một yêu cầu tại một ranh giới API hoặc service. | Dùng định danh ngẫu nhiên, kiểm soát việc kế thừa từ client. | Nếu lấy email, session ID hoặc chuỗi người dùng gửi làm request ID thì lộ bí mật hoặc dễ gây giả mạo. |
| **Event ID / Message ID** | Liên kết một bản tin bất đồng bộ, retry hoặc sự kiện nghiệp vụ. | Sinh ID chuyên dụng, ghi các quan hệ cần thiết khi xử lý hàng đợi. | Nếu ID chứa mã đơn hàng thật hoặc số tài khoản thì vẫn là dữ liệu có thể nhận diện. |
| **Actor alias** | Nối các hành động của cùng chủ thể trong phạm vi giám sát được phép. | Ưu tiên alias giả danh, giới hạn phạm vi, quản lý khóa và thời hạn. | Một định danh ổn định trên mọi hệ thống làm tăng khả năng theo dõi cá nhân. |
| **Business entity ID** | Tra cứu đơn hàng, hợp đồng, hồ sơ hoặc tài nguyên cụ thể. | Chỉ ghi khi có nhu cầu điều tra rõ ràng và phân quyền tương ứng. | Mã nghiệp vụ có thể là dữ liệu cá nhân hoặc khóa ghép với hệ thống khác. |

**Không có một ID dùng tốt cho mọi mục đích.** Trace ID thường chỉ cần tồn tại trong thời gian một yêu cầu; actor alias có thể phục vụ điều tra nhiều hành động theo thời gian, do đó mang rủi ro liên kết cao hơn và phải có cơ sở sử dụng rõ ràng.

### 3.1. ID ngẫu nhiên khác với thông tin định danh cá nhân

Một trace ID được sinh ngẫu nhiên, không suy ra từ thông tin người dùng, giúp tránh lộ dữ liệu ngay trong giá trị định danh. Nhưng nó **không tự động làm log vô danh**: nếu trace gắn với một tài khoản, địa chỉ IP, URL và thời điểm cụ thể, vẫn có thể liên kết với cá nhân.

### 3.2. Correlation ID không phải bí mật xác thực

Không dùng correlation ID như session cookie, access token, OTP hoặc bằng chứng ủy quyền. Người biết trace ID không nên có thêm quyền xem dữ liệu nghiệp vụ. Công cụ hỗ trợ có thể cho tra cứu một trace, nhưng phải **kiểm tra quyền trên bản ghi giám sát** thay vì coi ai có ID là được đọc mọi span.

## 4. Kiến trúc tham chiếu: correlation theo luồng, không dựa trên PII

~~~mermaid
flowchart TD
    A["Client gửi yêu cầu"] --> B["API Gateway: xác thực, kiểm tra quyền"]
    B --> C["Tạo/kiểm tra trace context theo ranh giới tin cậy"]
    C --> D["Service A: log có cấu trúc theo danh sách field cho phép"]
    D --> E["Service B: tiếp tục trace, span riêng"]
    E --> F["Queue: chuyển ngữ cảnh trace được cho phép"]
    F --> G["Worker: log kết quả và mã lỗi an toàn"]
    D --> H["Thu gom telemetry: lọc thông tin nhạy cảm"]
    E --> H
    G --> H
    H --> I["Kho log/trace: giới hạn quyền và thời hạn lưu"]
    I --> J["Dashboard và cảnh báo đã giảm chi tiết"]
~~~

Luồng này có hai lớp bảo vệ:

- **Tại nguồn:** Ứng dụng chỉ phát ra các trường được phép; tránh đưa dữ liệu gốc vào message, HTTP attribute, exception, baggage và bản tin hàng đợi phục vụ telemetry.
- **Trên đường và nơi nhận:** Collector hoặc pipeline bổ sung lọc/kiểm tra, phân quyền, mã hóa đường truyền, thời hạn lưu và chính sách chia sẻ. Bộ lọc tập trung là **lưới bảo vệ thứ hai**, không thay thế việc giảm dữ liệu ngay khi tạo log.

Một đường truyền trace thành công phải cho biết **ở đâu, khi nào, điều gì xảy ra**. Thông thường không cần ghi **người đó tên gì, mật khẩu hay nội dung riêng tư của họ**.

## 5. Thiết kế log có cấu trúc: những trường nên và không nên có

### 5.1. Mẫu sự kiện vận hành tối thiểu

Ví dụ một log JSON, sử dụng dữ liệu giả định:

~~~json
{
  "timestamp": "2026-11-30T03:00:02Z",
  "level": "WARN",
  "service": "notification-worker",
  "environment": "production",
  "event_name": "notification.delivery_failed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message_id": "c9fd3fb9-5180-452a-91c0-01b70dcab93b",
  "delivery_channel": "email",
  "error_code": "PROVIDER_TIMEOUT",
  "retry_attempt": 2,
  "duration_ms": 1830,
  "outcome": "retry_scheduled"
}
~~~

Ví dụ cho biết hệ thống nào gặp lỗi, lỗi thuộc loại gì, lần thử nào và sự kiện nối với trace nào. Nó không chứa địa chỉ email nhận thông báo hoặc nội dung thông báo.

Nhóm trường thường có ích:

| Nhóm thông tin | Ví dụ | Giới hạn |
|---|---|---|
| **Thời điểm** | Timestamp UTC, độ trễ | Chỉ giữ độ chính xác thời gian cần thiết. |
| **Nguồn kỹ thuật** | Service, environment, phiên bản ứng dụng | Tránh gắn metadata nội bộ không cần thiết vào đầu ra công khai. |
| **Quan hệ luồng** | Trace ID, span ID, request ID, message ID | Không tái sử dụng ID từ token/cookie hoặc định danh người dùng. |
| **Loại sự kiện** | Tên sự kiện, mã kết quả, mã lỗi đã chuẩn hóa | Dùng mã định nghĩa trước, không nhét body/URL vào message. |
| **Hiệu năng** | Duration, retry count, status class | Tránh gắn nhãn người dùng hoặc email vào metric. |
| **An ninh** | Kết quả xác thực, loại hành động, chính sách từ chối | Chỉ ghi mức chi tiết được phê duyệt; bảo vệ kho audit. |

### 5.2. Dữ liệu cần chặn hoặc chỉ ghi trong trường hợp được phê duyệt

- Mật khẩu, OTP, access token, refresh token, API key, cookie phiên, khóa riêng, mã khôi phục và liên kết đặt lại mật khẩu.
- Body yêu cầu hoặc phản hồi chứa thông tin cá nhân, dữ liệu sức khỏe, tài chính, hồ sơ nhân sự, nội dung tin nhắn.
- Số định danh, email, số điện thoại, địa chỉ hoặc họ tên đầy đủ nếu không có mục đích giám sát rõ ràng.
- Query string, header Authorization/Cookie, URL hoàn chỉnh có dữ liệu nhập tự do.
- Thông báo lỗi hoặc stack trace chứa tham số SQL, thông tin kết nối, đường dẫn có PII hoặc giá trị gốc của đối tượng.
- Địa chỉ IP, user-agent, định danh thiết bị hoặc tọa độ chi tiết nếu không cần cho mục đích cụ thể.

Địa chỉ IP và user-agent đôi khi cần cho phòng chống lạm dụng hoặc điều tra sự cố. Nếu vậy, hãy xử lý như **dữ liệu có thể liên quan đến cá nhân**, tách mục đích nhật ký bảo mật khỏi mục đích theo dõi hiệu năng, hạn chế người xem và rút ngắn thời hạn phù hợp. Đừng tuyên bố rằng mọi IP đều phải xóa trong mọi tình huống, hoặc rằng việc giữ IP là vô hại.

## 6. Giả danh hóa actor để liên kết khi thật sự cần

Có những tình huống như điều tra nhiều lần đăng nhập thất bại hoặc phát hiện hành vi lạm dụng kéo dài qua nhiều yêu cầu. Trace ID riêng lẻ không nối được các hành động của cùng tài khoản. Khi đã có cơ sở và mục đích phù hợp, hệ thống có thể thêm một **actor alias**.

### 6.1. Không băm trực tiếp email hoặc số điện thoại

Cách không nên dùng:

~~~text
actor = SHA256(email)
~~~

Email có thể đoán được từ danh sách hoặc dữ liệu công khai. Người khác có thể thử băm các giá trị ứng viên để tìm kết quả trùng; đồng thời cùng một giá trị băm trở thành khóa nối các tập dữ liệu được phát hành.

### 6.2. Dùng HMAC với khóa được bảo vệ và phạm vi rõ ràng

Một cách triển khai có thể là HMAC trên **định danh nội bộ ổn định đã được chuẩn hóa**, với khóa bí mật lưu trong hệ thống quản lý khóa. Không dùng dữ liệu thô của người dùng làm khóa.

~~~ts
import { createHmac } from "node:crypto";

function buildActorAlias(
  internalActorId: string,
  purposeScope: string,
  secretKey: Buffer
): string {
  if (!internalActorId || !purposeScope || secretKey.length < 32) {
    throw new Error("Invalid actor alias configuration");
  }

  const digest = createHmac("sha256", secretKey)
    .update("log-actor-alias:v1", "utf8")
    .update("\u0000")
    .update(purposeScope, "utf8")
    .update("\u0000")
    .update(internalActorId, "utf8")
    .digest("hex");

  return "v1:" + digest;
}

// Chỉ thực hiện trong thành phần đã được phân quyền.
// Không ghi secretKey hay internalActorId vào log.
~~~

Ở đây:

- **purposeScope** tách phạm vi liên kết, chẳng hạn bộ phận phòng chống lạm dụng và phần quan sát hiệu năng. Dùng scope khác sẽ tạo alias khác cho cùng actor, giúp hạn chế liên kết ngoài mục đích.
- **Khóa bí mật** phải được bảo vệ, phân quyền, luân chuyển có kế hoạch và không nằm trong mã nguồn, cấu hình công khai hay log. Các yêu cầu quản lý khóa cần phù hợp mô hình triển khai.
- **Version** hỗ trợ di chuyển chính sách. Luân chuyển khóa có thể khiến alias thay đổi; nếu cần điều tra xuyên giai đoạn, phải thiết kế quy trình chuyển tiếp có kiểm soát.
- **Đầu vào** là ID nội bộ đã chuẩn hóa để tránh sai khác do email đổi, cách viết hoa, dấu cách hoặc cách định dạng số điện thoại.
- **Độ ổn định** chỉ nên kéo dài khi mục đích yêu cầu. Không dùng cùng một alias toàn cục cho analytics, marketing, hỗ trợ và điều tra an ninh nếu không có căn cứ.

HMAC làm giảm khả năng đoán ngược khi khóa được bảo vệ, nhưng **không biến log thành dữ liệu ẩn danh**. Người giữ khóa, bảng liên kết hoặc quyền đối chiếu với hệ thống nghiệp vụ vẫn có thể liên hệ alias với một cá nhân. Chính việc giữ alias lâu dài cũng cho phép theo dõi một chủ thể trong phạm vi đó.

### 6.3. Khi nào không nên có actor alias?

Nếu chỉ cần điều tra độ trễ hoặc lỗi của một yêu cầu, trace ID và mã lỗi đã đủ. Khi không cần nối hành vi của cùng tài khoản qua nhiều yêu cầu, bỏ hẳn actor alias để giảm dữ liệu thu thập.

## 7. Truyền trace context an toàn qua dịch vụ

Trong hệ sinh thái tracing, W3C Trace Context mô tả cơ chế truyền trace qua các hệ thống, thường sử dụng các HTTP header như **traceparent** và **tracestate**. Trace ID và span ID là khóa liên kết kỹ thuật; những giá trị này không nên được tạo từ email, số điện thoại hay thông tin tài khoản.

### 7.1. Cần phân biệt trace context với baggage

**Baggage** trong hệ thống quan sát có thể mang cặp khóa–giá trị xuyên service để bổ sung ngữ cảnh. Vì dữ liệu đó thường được truyền qua nhiều hop và có thể đi tới đối tác hoặc các thành phần không dự kiến, không nên đưa email, access token, địa chỉ khách hàng hoặc dữ liệu cá nhân nhạy cảm vào baggage.

Ví dụ:

~~~text
Tốt hơn:
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

Không phù hợp:
baggage: user_email=lan@example.org,session_token=eyJ...
~~~

**Tracestate** cũng không phải vị trí an toàn để cất PII hoặc bí mật. Cần kiểm soát cả thuộc tính span và tài nguyên telemetry, không chỉ nội dung header.

### 7.2. Ranh giới tin cậy

Không mù quáng tin mọi trace context từ Internet:

1. Phân biệt yêu cầu đến từ hệ thống tin cậy và từ client bên ngoài.
2. Kiểm tra cú pháp, độ dài và định dạng của header theo chuẩn và thư viện đã chọn.
3. Áp dụng chính sách tạo mới hoặc tiếp tục trace tại ranh giới ngoài tổ chức; quyết định này cần cân bằng khả năng theo dõi xuyên biên giới tin cậy với nguy cơ theo dấu, giả mạo và trùng liên kết.
4. Hạn chế metadata được truyền đến đối tác; chỉ chuyển những thuộc tính thực sự cần thiết.
5. Không dùng trace ID được client cấp làm chứng cứ phân quyền hoặc làm khóa truy cập dữ liệu.

Trường hợp có một đối tác xử lý theo hợp đồng, phải xác định bên nào sở hữu trace, thuộc tính nào được phép trao đổi, thời hạn lưu và khả năng đối tác truy cập phần nào của trace.

### 7.3. Luồng bất đồng bộ và retry

Trên hàng đợi, message ID, trace context và thuộc tính nghiệp vụ có vai trò khác nhau. Message ID phục vụ nhận diện một bản tin; trace ID giúp quan sát luồng, còn **retry_attempt** giúp hiểu việc thử lại. Nếu một tác vụ chạy lâu sau khi yêu cầu gốc kết thúc, hệ thống có thể dùng span link hoặc quan hệ tương đương để giữ dấu vết thích hợp, tùy công cụ quan sát.

Không chèn toàn bộ payload nghiệp vụ vào thuộc tính trace chỉ để điều tra retry. Với dead-letter queue, payload có thể cần giữ để phục hồi; khi đó phải kiểm soát quyền, thời hạn và nơi lưu như dữ liệu nghiệp vụ, không mặc nhiên xuất sang log.

## 8. Triển khai logger có danh sách trường cho phép

**Nguyên tắc:** Ứng dụng phát ra **tên sự kiện và thuộc tính đã duyệt**, thay vì ghép chuỗi tự do hoặc dump đối tượng đầy đủ.

### 8.1. Ví dụ TypeScript: sự kiện được định kiểu

~~~ts
type Outcome = "success" | "failure" | "retry";

type SafeOperationalEvent = {
  event_name:
    | "auth.attempt_checked"
    | "order.processed"
    | "notification.delivery_failed";
  trace_id: string;
  span_id?: string;
  outcome: Outcome;
  error_code?: "INVALID_INPUT" | "PROVIDER_TIMEOUT" | "ACCESS_DENIED";
  duration_ms?: number;
  retry_attempt?: number;
};

function recordOperationalEvent(
  event: SafeOperationalEvent,
  emitJson: (value: string) => void
): void {
  // Kiểm tra runtime vẫn cần có ở ranh giới nhận dữ liệu.
  // TypeScript chỉ giúp giảm lỗi trong quá trình phát triển.
  const safe = {
    timestamp: new Date().toISOString(),
    event_name: event.event_name,
    trace_id: event.trace_id,
    span_id: event.span_id,
    outcome: event.outcome,
    error_code: event.error_code,
    duration_ms: event.duration_ms,
    retry_attempt: event.retry_attempt
  };

  emitJson(JSON.stringify(safe));
}

// Ví dụ: chỉ gửi thuộc tính cần để điều tra lỗi.
recordOperationalEvent(
  {
    event_name: "notification.delivery_failed",
    trace_id: "4bf92f3577b34da6a3ce929d0e0e4736",
    outcome: "retry",
    error_code: "PROVIDER_TIMEOUT",
    retry_attempt: 2
  },
  (json) => process.stdout.write(json + "\n")
);
~~~

Đoạn mã là **mô hình minh họa**, không phải thư viện production hoàn chỉnh. Khi triển khai thật, cần bổ sung kiểm tra runtime cho dữ liệu không tin cậy, xác minh format trace ID, kiểm soát kích thước trường, đường truyền an toàn, sampling và xử lý lỗi của logger.

Tránh mẫu ghi log sau:

~~~ts
// Không nên: vô tình ghi cả email, token, nội dung và field mới.
logger.info("notification failed", { ...requestBody, error });

// Không nên: ghi URL gốc có query chứa mã khôi phục.
logger.error("request failed: " + request.url);

// Tốt hơn: sử dụng route template và mã lỗi đã được duyệt.
logger.warn({
  event_name: "notification.delivery_failed",
  route: "/v1/notifications/:id",
  error_code: "PROVIDER_TIMEOUT",
  trace_id: traceId
});
~~~

Ngay cả với allowlist, cần kiểm tra các trường như **error message**, **route**, **tenant**, **resource ID** và **user label**. Nếu giá trị có nguồn gốc từ đầu vào tự do hoặc có thể xác định người dùng, chính sách allowlist tên field vẫn chưa đủ.

### 8.2. Không dùng cách “xóa thông tin bằng regex” làm lớp bảo vệ duy nhất

Regex che email, điện thoại hay token có thể bỏ sót nhiều định dạng, dữ liệu đã mã hóa, ký tự Unicode, JSON lồng nhau hoặc token nằm trong câu lỗi. Chiến lược tin cậy hơn là **không gửi giá trị nhạy cảm vào logger từ đầu**, rồi dùng bộ lọc phát hiện và che bổ sung như cơ chế phòng vệ thứ hai.

## 9. Nơi correlation thường làm rò dữ liệu

| Bề mặt | Ví dụ rủi ro | Kiểm soát cần áp dụng |
|---|---|---|
| **Access log** | Ghi URL đầy đủ chứa số định danh, token hoặc tham số tìm kiếm. | Ghi route template, phương thức, nhóm trạng thái và ID kỹ thuật; không dump query. |
| **Application log** | Ghi nguyên request/response, đối tượng khách hàng, dữ liệu form. | Log theo sự kiện và allowlist thuộc tính; tách điều tra nghiệp vụ có quyền. |
| **Trace span** | Attribute chứa email, SQL parameter, nội dung truy vấn người dùng. | Cấu hình instrumentation, giới hạn thuộc tính, kiểm tra tự động và collector. |
| **Exception monitoring** | Stack trace kèm payload lỗi, cookie hoặc dữ liệu trong local variables. | Tắt/chặn capture field nhạy cảm; kiểm tra chính sách SDK. |
| **Metrics** | Gắn nhãn email, số điện thoại hoặc actor ID cho từng time series. | Chỉ dùng label ít biến thể, đã duyệt như service, status class, error code. |
| **Alert/webhook** | Gửi bản ghi log gốc tới email, chat hoặc nhà cung cấp cảnh báo. | Alert chỉ gồm số lượng, mức độ, mã lỗi và đường dẫn tra cứu có kiểm soát. |
| **Dashboard/search** | Người dùng nhóm rộng tra cứu theo email hoặc xem mọi tenant. | RBAC/ABAC, phân vùng tenant, che field, audit truy cập. |
| **Export/screenshot** | Xuất CSV log chi tiết hoặc chia sẻ ảnh trace ra ngoài. | Quy trình xuất riêng, phân quyền, xem xét mục đích và thời hạn. |
| **Bên cung cấp telemetry** | Chuyển log chứa PII sang hệ thống giám sát SaaS. | Xác định vai trò xử lý, điều kiện chia sẻ, vùng lưu, quản lý truy cập và lưu giữ. |
| **Môi trường thử nghiệm** | Dữ liệu khách thật được chép sang debug environment. | Dùng dữ liệu tổng hợp có kiểm soát hoặc dữ liệu giả; không sao chép dữ liệu thật tùy tiện. |

### 9.1. High cardinality trong metric là vấn đề kỹ thuật và riêng tư

Metric dạng:

~~~text
payment_errors_total{service="checkout",email="lan@example.org"} 1
~~~

vừa tạo quá nhiều chuỗi thời gian (cardinality cao), vừa đưa danh tính vào hệ thống có phạm vi truy cập khác log bảo mật. Thay bằng:

~~~text
payment_errors_total{service="checkout",error_code="BANK_TIMEOUT"} 1
~~~

Nếu cần phân tích theo một actor cụ thể, phải sử dụng workflow điều tra có quyền riêng, không gắn actor vào metric phổ quát.

### 9.2. Correlation có thể làm tăng khả năng theo dõi cá nhân

Một mã giả danh ổn định có thể nối các hành vi theo thời gian, tạo hồ sơ sử dụng dịch vụ. Vì vậy giới hạn việc correlation theo người **chỉ trong phạm vi và khoảng thời gian cần thiết**, không chia sẻ cùng alias giữa nhiều mục đích không liên quan.

## 10. Kịch bản hoàn chỉnh: điều tra lỗi đặt lại mật khẩu

Giả sử người dùng yêu cầu đặt lại mật khẩu nhưng không nhận được thư. Nhóm vận hành cần biết thất bại ở bước nào, trong khi người hỗ trợ không cần xem email, liên kết đặt lại mật khẩu hay token.

### 10.1. Cách ghi dễ gây rủi ro

~~~text
[identity] POST /reset?email=lan@example.org
[identity] token=reset-token-xyz, user=lan@example.org
[mailer] send to=lan@example.org, link=https://app.example/reset?token=...
[mailer] provider timeout, request_body={...}
~~~

Với mẫu này, người xem nhật ký có thể biết tài khoản nào yêu cầu đặt lại và có thể tiếp cận liên kết nhạy cảm. Việc liên kết sự kiện bằng email đã tạo ra rủi ro vượt xa nhu cầu chẩn đoán.

### 10.2. Cách correlation theo trace

~~~json
{"timestamp":"2026-11-30T03:00:00Z","service":"gateway","event_name":"password_reset.accepted","trace_id":"4bf92f3577b34da6a3ce929d0e0e4736","outcome":"success"}
{"timestamp":"2026-11-30T03:00:01Z","service":"identity","event_name":"password_reset.job_enqueued","trace_id":"4bf92f3577b34da6a3ce929d0e0e4736","outcome":"success"}
{"timestamp":"2026-11-30T03:00:03Z","service":"mailer","event_name":"notification.delivery_failed","trace_id":"4bf92f3577b34da6a3ce929d0e0e4736","error_code":"PROVIDER_TIMEOUT","outcome":"retry"}
~~~

**Kết quả điều tra:** Có thể kết luận gateway và identity xử lý thành công, mailer gặp timeout. Nhân viên có quyền xem trace vẫn không nhận được email nhận thư hoặc token. Nếu nghiệp vụ hỗ trợ bắt buộc đối chiếu chủ tài khoản, cần một luồng tra cứu đã xác thực và phân quyền riêng; không mở rộng nội dung log toàn hệ thống.

**Lưu ý về chống lộ tài khoản:** Ở luồng đặt lại mật khẩu, thông điệp trả cho người dùng có thể cần không xác nhận một email có tồn tại hay không. Telemetry cũng không nên làm lộ trạng thái tài khoản qua mã lỗi, dashboard công khai hoặc thông báo gửi sai đối tượng.

## 11. Giám sát sự cố và cảnh báo mà không đính kèm dữ liệu gốc

Trong monitoring, mục đích thường là biết **hệ thống có đang vượt ngưỡng hay không**, khác với mục đích đọc một bản ghi chi tiết.

Ví dụ cảnh báo:

~~~text
[WARN] notification-worker
5-minute provider timeout rate: 12.4%
Region: ap-southeast
Error code: PROVIDER_TIMEOUT
Investigate: dashboard link requiring access control
~~~

Không cần dán email, số điện thoại, nội dung thông báo, danh sách khách hàng hoặc phần body của request vào kênh thông báo.

Một quy trình phù hợp:

1. Thu thập metric tổng hợp theo service, vùng, lỗi và thời gian.
2. Kích hoạt cảnh báo theo ngưỡng phù hợp, ưu tiên đường dẫn tới dashboard có xác thực.
3. Chỉ người được phân quyền mới mở log/trace chi tiết, với truy cập được ghi nhận.
4. Khi chia sẻ ticket hoặc cập nhật sự cố, đưa mã lỗi, biểu đồ và trace ID theo chính sách; cân nhắc trace ID có thể bị dùng để truy vấn nội bộ hay không.
5. Loại dữ liệu cá nhân khỏi postmortem và ảnh chụp trước khi công bố đến người không cần biết.

**Sampling** cũng là lựa chọn về riêng tư và vận hành: không cần lưu mọi trace chi tiết vô thời hạn. Tuy nhiên, nếu giảm lấy mẫu đến mức không điều tra được lỗi nghiêm trọng, có thể thiết kế lấy mẫu theo mã lỗi hoặc kết quả, thay vì dựa trên thông tin định danh người dùng.

## 12. Quyền truy cập và vòng đời dữ liệu giám sát

Log và trace thường đi qua nhiều dịch vụ và bản sao. Một chính sách quyền riêng tư toàn vòng đời cần bao phủ:

| Giai đoạn | Kiểm soát gợi ý |
|---|---|
| **Xác định mục đích** | Tách mục đích vận hành, phát hiện gian lận, điều tra an ninh và phân tích sản phẩm; nêu rõ dữ liệu cần giữ cho mỗi mục đích. |
| **Thu thập** | Mặc định tối thiểu; phân loại field; dùng ID kỹ thuật và alias có mục đích khi thật sự cần. |
| **Truyền và tiếp nhận** | Bảo vệ kết nối, kiểm tra metadata tại ranh giới tin cậy, không lan truyền baggage có PII. |
| **Lưu trữ** | Mã hóa, giới hạn tài khoản truy cập, phân tách tenant và hệ thống audit với hệ thống quan sát thông thường khi phù hợp. |
| **Sử dụng** | RBAC/ABAC, giới hạn truy vấn hàng loạt, kiểm soát dashboard và bản xuất, ghi dấu truy cập nhạy cảm. |
| **Chia sẻ** | Kiểm tra bên nhận, điều khoản xử lý, dữ liệu chuyển ra ngoài và quyền truy cập của nhân viên nhà cung cấp. |
| **Lưu giữ** | Đặt thời hạn theo mục đích và quy định áp dụng; cân nhắc thời hạn khác nhau cho metrics, trace chi tiết, log vận hành và audit an ninh. |
| **Xóa** | Thiết kế xóa theo lịch và xử lý bản sao, index tìm kiếm, tệp xuất, backup theo cơ chế phù hợp; ghi nhận ngoại lệ lưu giữ hợp lệ. |
| **Quyền chủ thể dữ liệu** | Hiểu cách xác định dữ liệu liên quan, kể cả alias có thể liên kết được; thiết kế quy trình xử lý yêu cầu phù hợp pháp luật. |
| **Đánh giá tác động** | Đánh giá nguy cơ theo dõi hành vi, quy mô dữ liệu, thời hạn, quyền truy cập, nhà cung cấp và rủi ro từ việc kết hợp log. |

### 12.1. Không có một thời hạn lưu giữ áp dụng cho mọi loại log

Trace chi tiết phục vụ chẩn đoán lỗi có thể cần thời hạn ngắn hơn nhật ký kiểm toán an ninh. Thời hạn phải dựa vào mục đích, nghĩa vụ pháp lý, yêu cầu điều tra sự cố và rủi ro còn lại; cần được cấu hình, tài liệu hóa và kiểm tra xóa thực tế. Không đặt thời hạn vô hạn chỉ vì dung lượng lưu trữ còn rẻ.

### 12.2. Ràng buộc giữa giả danh hóa và quyền chủ thể dữ liệu

Nếu alias có thể liên hệ với người bằng khóa hoặc dữ liệu bổ sung, các log tương ứng có thể vẫn là dữ liệu cá nhân theo bối cảnh. Đừng tuyên bố đã ẩn danh chỉ vì đã dùng HMAC. Khi nhận yêu cầu truy cập/xóa/chỉnh sửa hợp lệ, tổ chức cần xét nghĩa vụ, ngoại lệ pháp lý và khả năng tra cứu bản ghi theo đúng phạm vi được phép. Nếu thiết kế xóa không thể truy vết, cần giải quyết từ lúc thiết kế hệ thống, không phó mặc đến khi phát sinh yêu cầu.

## 13. Kiểm thử correlation và kiểm thử không lộ dữ liệu

Kiểm thử tốt phải chứng minh **cả hai điều kiện**: đủ thông tin để liên kết sự kiện; không tạo kênh rò rỉ ngoài phạm vi.

### 13.1. Ma trận chấp nhận

| Tình huống | Kết quả mong đợi |
|---|---|
| Một request đi qua gateway, service, queue và worker | Có thể nối các sự kiện bằng trace/request context được phép, kể cả lỗi và retry. |
| Request chứa email, số điện thoại và token giả để kiểm thử | Log, trace attribute, alert và export không chứa các giá trị gốc hoặc bản URL đầy đủ nhạy cảm. |
| Request thất bại và framework tự động ghi exception | Không dump body, header Authorization, Cookie, tham số SQL hoặc local variable nhạy cảm. |
| Client tự đặt trace ID bất thường | Middleware kiểm tra và xử lý theo ranh giới tin cậy; không dùng ID để cấp quyền. |
| Actor alias dùng ở hai mục đích tách biệt | Không mặc nhiên tạo cùng alias nếu thiết kế yêu cầu tách phạm vi. |
| Không có nhu cầu nối theo người dùng | Telemetry không có actor alias. |
| Một người không có quyền mở trace của tenant khác | Dashboard/API từ chối dù họ biết trace ID. |
| Cảnh báo gửi sang email/chat | Chỉ có metric, mã lỗi, thông tin vận hành tối thiểu và đường dẫn có kiểm soát. |
| Xuất CSV hoặc gửi postmortem | Áp dụng chính sách lọc, phân quyền và kiểm tra rò rỉ giống giao diện. |
| Hết hạn lưu giữ hoặc thực hiện xóa theo chính sách | Bản ghi, index và bản sao được xử lý đúng quy trình được tài liệu hóa. |

### 13.2. Kiểm tra bằng dữ liệu đánh dấu giả

Trong môi trường kiểm thử, tạo **chuỗi giả hoàn toàn**, có nhãn dễ nhận biết để phát hiện rò rỉ; không dùng dữ liệu thật:

~~~text
TEST_PII_EMAIL_NEVER_LOG@example.invalid
TEST_SECRET_TOKEN_NEVER_LOG_123
TEST_PHONE_NEVER_LOG_0000000000
~~~

Gửi yêu cầu thử nghiệm qua cùng middleware/logging instrumentation, rồi tìm những chuỗi giả này trong log, trace, metric, alert payload và bản xuất. Nếu thấy chúng, xác định nguồn phát và sửa tại nơi tạo telemetry. Kiểm tra thêm nhiều kiểu lỗi, bản ghi lồng nhau, dữ liệu Unicode, retry, background job và log từ thư viện bên thứ ba.

Công cụ phát hiện tự động (pattern matching hoặc DLP) giúp bắt lỗi nhưng có thể bỏ sót biến thể; cần kết hợp **schema/allowlist**, code review cho điểm phát log và kiểm thử tích hợp theo các tình huống thực tế.

### 13.3. Quan sát khả năng điều tra sau khi đã giảm dữ liệu

Một hệ thống có log rất sạch nhưng không thể kết nối lỗi xuyên service cũng chưa đáp ứng mục tiêu. Hãy kiểm tra người vận hành có thể trả lời:

- Service nào gặp lỗi trước?
- Retry xảy ra bao nhiêu lần và ở bước nào?
- Sự kiện bất đồng bộ nào thuộc cùng luồng?
- Có thể phân loại nguyên nhân bằng mã lỗi, độ trễ và tình trạng phụ thuộc mà không mở dữ liệu cá nhân?
- Khi thật sự cần đối chiếu một tài khoản, có workflow riêng được phê duyệt hay không?

Đó là tiêu chí đánh giá chất lượng correlation mang tính thực tiễn.

## 14. Những hiểu nhầm thường gặp

- **“Có trace ID thì mọi log đều an toàn.”** Sai. Thuộc tính span, error message và log payload vẫn có thể chứa PII hoặc token.
- **“Ghi email sẽ dễ điều tra hơn, nên cứ ghi rồi hạn chế quyền sau.”** Sai. Phải đánh giá mục đích và tối thiểu hóa tại nguồn; phân quyền là một lớp bổ sung.
- **“SHA-256(email) là ẩn danh.”** Sai. Giá trị dễ đoán có thể bị dò; định danh băm ổn định vẫn cho phép liên kết.
- **“HMAC biến dữ liệu thành vô danh.”** Sai. Đây là kỹ thuật giảm lộ định danh khi khóa được bảo vệ, không bảo đảm loại bỏ mọi khả năng liên kết với cá nhân.
- **“Baggage giống trace ID nên truyền gì cũng được.”** Sai. Baggage có thể truyền rộng; cặp khóa–giá trị chứa PII có thể tới hệ thống ngoài mong đợi.
- **“Chỉ log lỗi mới cần kiểm tra.”** Sai. Access log, trace tự động, metric label, debug log, log thành công và alert đều có thể chứa dữ liệu nhạy cảm.
- **“Che bằng regex ở collector là đủ.”** Sai. Dữ liệu gốc có thể đã đi qua mạng hoặc nằm trong buffer, agent, hệ thống trung gian trước khi bị che.
- **“Log là dữ liệu kỹ thuật nên không cần chính sách lưu giữ và quyền chủ thể.”** Sai. Nhiều log có thể vẫn chứa dữ liệu cá nhân hoặc dữ liệu liên kết được.
- **“Ai có trace ID cũng được mở trace.”** Sai. Trace ID không phải bằng chứng ủy quyền; vẫn phải thực thi quyền trên dữ liệu quan sát.

## 15. Bài tập thực hành

### Bài tập A — Thiết kế tương quan cho ba dịch vụ

Một yêu cầu tạo đơn hàng đi qua API gateway, order service và payment worker. Hệ thống cần xác định nơi xảy ra timeout và số lần retry. Hãy thiết kế một log event cho mỗi bước, xác định trường nào cần có, rồi nêu lý do **không cần ghi tên khách hàng, số thẻ hay địa chỉ giao hàng**.

**Gợi ý:** Trace ID chung; span ID từng bước; event_name, service, error_code, retry_attempt, duration_ms; áp dụng quyền và sampling phù hợp. Mã đơn hàng chỉ nên thêm nếu mục đích điều tra và rủi ro đã được đánh giá.

### Bài tập B — Tìm đường lộ dữ liệu

Một ứng dụng đã chuyển sang structured logging nhưng vẫn có:

~~~text
GET /search?phone=0912345678
baggage: user_email=lan@example.org
error.message: "Payment failed for card 4111111111111111"
metrics: request_count{user_id="123456"}
~~~

Hãy tìm ít nhất bốn nguồn rủi ro và đề xuất thay thế.

**Đáp án tham khảo:** Ghi route template thay URL query; bỏ email khỏi baggage; chuẩn hóa error_code thay message chứa số thẻ; bỏ user_id khỏi metric label. Sau đó kiểm tra dữ liệu đã chuyển vào collector, nền tảng giám sát, cảnh báo và bản xuất.

### Bài tập C — Phân biệt trace ID và actor alias

Một nhóm sản phẩm muốn “dễ truy vết” nên dùng cùng một mã khách hàng cố định trong log của ứng dụng di động, cổng thanh toán và hệ thống quảng cáo.

Hãy giải thích vì sao mã ổn định xuyên hệ thống làm tăng khả năng theo dõi người dùng. Đề xuất dùng trace ID theo yêu cầu cho vấn đề kỹ thuật, và chỉ cân nhắc actor alias có phạm vi riêng khi thực sự phải điều tra chuỗi hành động. Nêu các yêu cầu về khóa, quyền, thời hạn lưu và thông báo xử lý dữ liệu.

## 16. Checklist triển khai

- [ ] Mỗi loại telemetry có mục đích và thời hạn lưu rõ ràng.
- [ ] Trace/request/message ID được sinh hoặc kiểm tra phù hợp; không lấy từ email, token hoặc cookie.
- [ ] Log dùng schema/allowlist field và mã lỗi chuẩn hóa; không dump toàn bộ đối tượng.
- [ ] Header, query, body, exception, baggage, span attribute và metric label được kiểm soát.
- [ ] Không ghi mật khẩu, OTP, token, khóa hoặc dữ liệu thanh toán nhạy cảm.
- [ ] Chỉ dùng actor alias khi cần; có scope, quản lý khóa và đánh giá khả năng liên kết.
- [ ] Truyền trace qua các service và queue đúng ranh giới tin cậy, không cấp quyền dựa trên trace ID.
- [ ] Collector có cơ chế phát hiện và hạn chế rò rỉ bổ sung, không thay thế kiểm soát tại nguồn.
- [ ] Dashboard, cảnh báo, exporter và nhà cung cấp telemetry tuân theo kiểm soát truy cập và chia sẻ.
- [ ] Có kiểm thử với dữ liệu đánh dấu giả và tình huống log tự động khi lỗi.
- [ ] Có khả năng liên kết lỗi xuyên dịch vụ mà không phải tìm theo dữ liệu cá nhân.
- [ ] Đã xác định quy trình lưu giữ, xóa, xử lý yêu cầu chủ thể dữ liệu và đánh giá lại khi thêm field mới.

## 17. Ghi nhớ

**Correlation có chất lượng là liên kết được sự kiện cần điều tra mà chỉ tiết lộ ngữ cảnh tối thiểu.** Trace ID và span ID giúp nối hành trình yêu cầu; message ID phục vụ luồng bất đồng bộ; actor alias chỉ nên bổ sung khi có nhu cầu liên kết theo chủ thể trong phạm vi được kiểm soát. An toàn riêng tư đòi hỏi giảm thu thập ngay tại nguồn, kiểm tra cả log/trace/metric/alert, phân quyền truy cập, quản lý chia sẻ và thời hạn lưu, đồng thời duy trì khả năng xử lý sự cố.

### Tài liệu tham khảo định hướng

- **OWASP Cheat Sheet Series — Logging Cheat Sheet:** nguyên tắc nội dung log, loại dữ liệu cần tránh, bảo vệ log và kiểm chứng cơ chế ghi nhật ký. https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
- **W3C Trace Context:** cấu trúc và lan truyền ngữ cảnh trace qua các thành phần phân tán. https://www.w3.org/TR/trace-context/
- **OpenTelemetry — Baggage:** mô hình lan truyền ngữ cảnh baggage và lưu ý khi mang theo dữ liệu nhạy cảm. https://opentelemetry.io/docs/concepts/signals/baggage/
- **NIST SP 800-92 — Guide to Computer Security Log Management:** nguyên tắc quản lý nhật ký an ninh máy tính. https://doi.org/10.6028/NIST.SP.800-92
- **Quy định (EU) 2016/679 (GDPR)**, Điều 5, 25 và 32: nguyên tắc xử lý, bảo vệ dữ liệu theo thiết kế và biện pháp an toàn phù hợp. https://eur-lex.europa.eu/eli/reg/2016/679/oj

Tài liệu này hướng dẫn kỹ thuật và thực hành; nghĩa vụ pháp lý, yêu cầu lưu giữ nhật ký và điều kiện chia sẻ cụ thể phải được đối chiếu với quy định áp dụng cho tổ chức, ngành và nơi dữ liệu được xử lý.
