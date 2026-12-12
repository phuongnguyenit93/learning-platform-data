# Giữ correlation ID không chứa input nguy hiểm

Correlation ID giúp liên kết log, trace và sự kiện của cùng một request khi request đi qua nhiều service. Nó thường xuất hiện trong HTTP header, message metadata, log record và dashboard vận hành. Vì giá trị này có thể đến từ client hoặc hệ thống bên ngoài, correlation ID phải được xem là input không tin cậy cho tới khi được kiểm tra và gắn với request context do hệ thống quản lý.

Nếu ứng dụng ghi trực tiếp một ID tùy ý vào log dạng text, kẻ tấn công có thể chèn ký tự xuống dòng, delimiter hoặc dữ liệu gây hiểu nhầm để giả mạo log entry, làm hỏng parser hoặc tạo liên kết sai giữa các sự kiện. ID quá dài cũng có thể làm phình header/log, còn ID chứa thông tin cá nhân hoặc bí mật có thể gây rò rỉ dữ liệu. Một ID do client chọn còn có thể bị cố ý tái sử dụng để làm nhiễu điều tra.

**Giữ correlation ID không chứa input nguy hiểm** nghĩa là tạo hoặc xác minh ID tại một ranh giới tin cậy, giới hạn định dạng và kích thước, lưu nó trong request context có kiểu, truyền qua các service bằng cơ chế rõ ràng và ghi log bằng structured logger. Correlation ID chỉ dùng để liên kết hoạt động; nó không phải credential, không chứng minh danh tính và không thay thế authorization.

## 1. Phân biệt correlation ID, request ID và trace ID

Các hệ thống có thể dùng nhiều định danh với phạm vi khác nhau:

| Định danh | Phạm vi thường gặp | Mục đích |
|---|---|---|
| Request ID | Một request tại một ingress/service | Tra cứu log của một lần xử lý cụ thể |
| Correlation ID | Một nghiệp vụ hoặc chuỗi request liên quan | Liên kết nhiều request/service cùng một luồng công việc |
| Trace ID | Một distributed trace theo chuẩn tracing | Gom các span qua nhiều service và dependency |
| Span ID | Một đơn vị công việc trong trace | Xác định một span cụ thể và quan hệ cha/con |
| Session ID | Một phiên xác thực của người dùng | Duy trì trạng thái phiên; là dữ liệu nhạy cảm và có thể là bearer credential |

Tên gọi giữa các hệ thống đôi khi bị dùng lẫn nhau. Hãy định nghĩa rõ trường nào là request ID nội bộ, trường nào là business correlation ID và trường nào tuân theo W3C Trace Context. Không dùng session ID, access token, email, account number hoặc dữ liệu định danh cá nhân làm correlation ID.

### 1.1. Correlation ID không phải bằng chứng tin cậy

Một request có thể gửi `X-Request-ID`, `X-Correlation-ID` hoặc `traceparent`. Việc header tồn tại không chứng minh giá trị do proxy tin cậy tạo ra. Client có thể tự chọn giá trị, lặp lại ID từ request khác hoặc gửi chuỗi được thiết kế để gây lỗi log.

Correlation ID cũng không nên được dùng để:

- Xác thực người dùng hoặc dịch vụ.
- Xác định tenant, role, owner hoặc quyền truy cập.
- Làm CSRF token, session token hoặc API key.
- Chọn file path, SQL query, cache namespace hay tên queue mà không có mapping an toàn.
- Thay thế audit principal/action/resource.

Nếu cần ghi nhận ID do caller gửi để hỗ trợ đối chiếu với hệ thống đối tác, lưu nó thành một trường riêng có tên thể hiện nguồn, ví dụ `external_request_id`, sau khi validate và giới hạn. Tạo ID nội bộ riêng để vận hành và không cho giá trị ngoài kiểm soát ghi đè nó.

## 2. Tạo correlation ID tại ranh giới tin cậy

Một thiết kế đơn giản và vững chắc là ingress tạo request ID ngẫu nhiên cho mỗi request mới. ID được tạo bằng bộ sinh số ngẫu nhiên mật mã, có độ dài cố định và alphabet an toàn cho header/log. Khi request đi qua các service nội bộ, ID này được truyền trong request context hoặc header nội bộ do gateway kiểm soát.

Ví dụ Node.js dùng UUID ngẫu nhiên:

```ts
import { randomUUID } from 'node:crypto';

function createRequestId(): string {
  return randomUUID();
}
```

UUID dạng chuẩn dùng ký tự hex và dấu gạch ngang, có độ dài cố định. Có thể dùng định dạng ID khác nếu có entropy đủ, alphabet được giới hạn và quy tắc được tài liệu hóa. Không dùng timestamp đơn lẻ, bộ đếm dễ đoán hoặc giá trị do người dùng chọn làm ID nội bộ duy nhất.

### 2.1. Ghi đè header do client gửi tại public edge

Nếu hệ thống sở hữu request ID nội bộ, edge proxy nên xóa header cùng tên do client gửi và ghi một ID mới do proxy tạo. Điều này tránh client điều khiển trường ID chính trong log của hệ thống. Nếu cần tương thích với đối tác có request ID riêng, giữ giá trị đó trong một trường external riêng, sau validation, và không dùng nó thay ID nội bộ.

Không để các service tự chọn tùy tiện giữa nhiều header như `X-Request-ID`, `X-Correlation-ID` và `Request-Id`. Chọn một tên nội bộ, xác định service nào được phép tạo/ghi đè và quy định header nào được nhận từ upstream tin cậy.

### 2.2. Request nội bộ và job nền

Với request nội bộ từ một service đã xác thực, có thể tiếp tục truyền request ID hoặc correlation ID hiện có nếu nó vượt qua kiểm tra định dạng và đến từ hop tin cậy. Với message queue hoặc job nền, đưa ID vào metadata có schema, không nhúng nó vào nội dung tự do rồi parse lại. Nếu một message bắt đầu luồng công việc mới, tạo correlation ID mới; nếu là continuation, giữ ID nghiệp vụ theo hợp đồng.

Không tái sử dụng cùng một request ID cho nhiều request độc lập chỉ vì chúng đến từ cùng một người dùng. Có thể dùng correlation ID chung cho một workflow, nhưng mỗi HTTP request hoặc message delivery vẫn cần ID riêng để điều tra từng lần xử lý và retry.

## 3. Validate ID do hệ thống ngoài gửi

Nếu kiến trúc yêu cầu chấp nhận correlation ID từ một trusted gateway hoặc đối tác, hãy kiểm tra theo grammar cụ thể trước khi dùng. Một policy phổ biến cho custom request ID là chỉ chấp nhận ASCII alphanumeric cùng một số dấu phân cách an toàn, giới hạn độ dài và từ chối whitespace/control characters.

Ví dụ validator cho một custom ID dạng chữ/số, dấu gạch và dấu gạch dưới:

```ts
const REQUEST_ID_PATTERN = /^[A-Za-z0-9_-]{1,64}$/;

function acceptExternalRequestId(value: string | undefined): string | null {
  if (value === undefined) return null;
  if (value.length > 64) return null;
  if (!REQUEST_ID_PATTERN.test(value)) return null;
  return value;
}
```

Đây là policy ví dụ, không phải grammar chung cho mọi trace header. Nếu giá trị không hợp lệ, tạo ID nội bộ mới và ghi nhận việc từ chối bằng một metric hoặc mã lý do không chứa raw input. Không cắt chuỗi tùy tiện rồi tiếp tục dùng vì hai giá trị khác nhau có thể trở thành cùng một ID sau truncation.

### 3.1. Đo độ dài theo byte và giới hạn header

Header HTTP được truyền bằng byte. Nếu policy cho phép Unicode, cần xác định encoding và đo byte sau serialization. Đơn giản hơn cho request ID là chỉ chấp nhận ASCII và giới hạn số ký tự cố định. Cũng cần giới hạn tổng header size tại proxy/server; validator trong ứng dụng không ngăn được chi phí đã phát sinh khi request quá lớn đi qua network stack.

Từ chối header trùng lặp hoặc nhiều giá trị khi hợp đồng chỉ cho phép một ID. Nếu framework gộp duplicate header trước khi ứng dụng đọc, cấu hình ingress để phát hiện hoặc chuẩn hóa theo một quy tắc duy nhất. Không chọn giá trị đầu/cuối một cách ngầm định khi proxy và origin có thể chọn khác nhau.

### 3.2. Không sanitize bằng cách xóa ký tự rồi tin giá trị

Không dùng cách xóa `\r`, `\n`, dấu ngoặc hoặc ký tự lạ rồi xem kết quả là ID hợp lệ. Việc biến đổi có thể tạo collision hoặc làm log hiển thị một giá trị khác với giá trị mà hệ thống khác ghi nhận. Hãy validate toàn bộ chuỗi theo allowlist; nếu không hợp lệ, từ chối nó và tạo ID mới.

Nếu cần giữ giá trị raw để điều tra, không đưa nó vào log thông thường. Có thể lưu trong một kho cách ly có quyền truy cập hạn chế và retention ngắn, hoặc ghi fingerprint đã băm nếu mục đích chỉ là nhận biết các lần gửi lại cùng input. Không ghi raw control characters vào log.

## 4. Log injection và log forging

Log injection xảy ra khi dữ liệu không tin cậy làm thay đổi cấu trúc hoặc cách diễn giải log. Với log dạng text, CR/LF có thể khiến một input tạo ra dòng log mới; tab, delimiter hoặc chuỗi giả timestamp/level có thể làm người đọc tưởng đó là sự kiện khác. Với log JSON, serializer chuẩn giúp escape ký tự trong string field, nhưng vẫn cần giới hạn dữ liệu, tránh log raw payload và bảo vệ downstream parser.

Ví dụ nguy hiểm:

```ts
// Không an toàn: input được nối trực tiếp vào dòng log.
logger.info(`request_id=${externalId} action=update-account`);
```

Nếu `externalId` chứa newline và nội dung giống log record, log text có thể bị giả mạo hoặc khó phân tích. Không tự format log bằng string concatenation từ dữ liệu request.

### 4.1. Dùng structured logging

Structured logger nhận object và serialize theo định dạng như JSON:

```ts
logger.info({
  event: 'account.update.completed',
  request_id: requestContext.requestId,
  correlation_id: requestContext.correlationId,
  actor_id: principal.subjectId,
  resource_id: account.id
}, 'Account update completed');
```

Serializer JSON chuẩn sẽ escape các ký tự đặc biệt trong string field thay vì để input tạo một record mới. Tuy nhiên, structured logging không có nghĩa được phép đưa mọi dữ liệu vào log. Vẫn phải giới hạn kích thước, kiểm soát field, redact secret và cấu hình downstream để giữ nguyên ranh giới record.

### 4.2. Dùng tên field cố định và context tách biệt

Tên field, event name và log level nên do ứng dụng định nghĩa. Không để client cung cấp tên field hoặc event name tùy ý. Đặt ID vào một field riêng thay vì ghép vào message tự do; tránh tạo một chuỗi chứa nhiều key/value không có escaping.

Khi log được xuất ra terminal, HTML dashboard, CSV hoặc hệ thống truy vấn, mỗi nơi có quy tắc hiển thị riêng. Log viewer phải escape nội dung khi render HTML; export CSV cần bảo vệ khỏi formula injection; terminal viewer cần xử lý control characters. Structured JSON chỉ bảo vệ serialization JSON, không tự bảo vệ mọi sink downstream.

## 5. W3C Trace Context: `traceparent`, `tracestate` và `baggage`

Distributed tracing thường dùng W3C Trace Context để truyền trace ID và parent span ID qua nhiều service. Đây là một chuẩn riêng với grammar chặt chẽ; không áp dụng validator custom request ID ở trên cho `traceparent`.

`traceparent` phiên bản `00` có dạng:

```text
00-<32 lowercase hex trace-id>-<16 lowercase hex parent-id>-<2 lowercase hex trace-flags>
```

Trace ID có 16 byte (32 chữ số hex), parent ID có 8 byte (16 chữ số hex). Các giá trị toàn số 0 không hợp lệ. Parser cần tuân theo W3C Trace Context, xử lý version và extension đúng chuẩn, từ chối header sai grammar và không tự sửa chuỗi bằng cách cắt hoặc bỏ ký tự.

### 5.1. Không dùng regex custom thay cho parser trace chuẩn

Regex có thể hữu ích để kiểm tra format cơ bản, nhưng không thay thế parser tuân thủ chuẩn, đặc biệt khi hỗ trợ version khác hoặc extension. Dùng thư viện OpenTelemetry hoặc implementation W3C đã được duy trì. Cấu hình propagator rõ ràng ở ingress và service; kiểm thử các trường hợp malformed, duplicate, version không hỗ trợ và giá trị all-zero.

### 5.2. Trace context từ bên ngoài vẫn là input

Một trace ID hợp lệ về cú pháp không chứng minh caller đáng tin. Client có thể chọn ID để cố tình ghép request của họ vào trace khác, làm nhiễu phân tích hoặc tạo high-cardinality telemetry. Tùy mô hình triển khai, edge có thể tiếp tục trace context hợp lệ theo chuẩn để hỗ trợ distributed tracing, hoặc bắt đầu trace mới ở trust boundary. Quyết định phải được cấu hình rõ và không ảnh hưởng authentication/authorization.

Sampling flags từ caller nên được xem như gợi ý theo chính sách tracing, không phải quyền buộc hệ thống thu thập mọi trace. Sampling và quyền thu thập dữ liệu phải do hệ thống kiểm soát để tránh chi phí hoặc lộ dữ liệu do caller gây ra.

### 5.3. `tracestate` và `baggage`

`tracestate` mang vendor-specific tracing state; `baggage` có thể mang key/value được propagation qua nhiều service. Chúng có giới hạn về kích thước và số phần tử theo chuẩn hoặc SDK, nhưng vẫn cần policy ứng dụng:

- Không đưa password, token, email, account number hoặc dữ liệu cá nhân vào baggage.
- Chỉ cho phép key cần thiết; giới hạn tổng byte và số member.
- Không log toàn bộ baggage hoặc `tracestate` theo mặc định.
- Không dùng baggage để quyết định role, tenant hoặc authorization.
- Xóa hoặc giới hạn giá trị từ trust boundary nếu không cần truyền xuyên hệ thống.

Trace context giúp nối các span, không phải kênh chuyển bí mật hoặc metadata quyền hạn.

## 6. Propagation qua proxy, service và message queue

Correlation ID hữu ích khi mọi hop dùng cùng một hợp đồng. Cần xác định điểm tạo, điểm xác minh, điểm forward và điểm kết thúc vòng đời ID.

### 6.1. Ingress proxy

Ingress nên:

1. Parse request theo HTTP parser chuẩn và áp dụng giới hạn header.
2. Xóa hoặc cô lập request ID header do client tự gửi nếu hệ thống sở hữu ID nội bộ.
3. Tạo request ID ngẫu nhiên, gắn vào request context và forward một header nội bộ duy nhất.
4. Xử lý `traceparent` bằng W3C propagator; bắt đầu trace mới hoặc tiếp tục trace theo policy.
5. Không forward header trùng lặp hoặc nhiều giá trị mơ hồ.

Origin chỉ nên tin request ID nội bộ từ proxy/gateway được xác thực, ví dụ qua private network kết hợp mTLS hoặc cơ chế xác thực service phù hợp. Nếu origin có thể bị gọi trực tiếp từ internet, client có thể giả mạo header nội bộ.

### 6.2. Giữa các service

Service nhận request nên lấy ID từ request context đã được middleware thiết lập, không đọc header ở mọi nơi. Khi gọi downstream, HTTP client/interceptor truyền ID và trace context theo một policy chung. Không cho business code tự ghi đè ID giữa chừng.

Nếu một service tạo một workflow con độc lập, có thể tạo correlation ID mới và lưu quan hệ `parent_correlation_id` theo schema rõ ràng. Không nhồi nhiều ID vào một chuỗi phân tách bằng dấu phẩy.

### 6.3. Message queue và retry

Khi phát message, đưa `correlation_id`, `request_id` nguồn và trace context vào metadata/header của message theo schema. Consumer validate metadata trước khi log hoặc propagate. Mỗi lần delivery có thể có message ID/attempt ID riêng; correlation ID có thể giữ nguyên để liên kết workflow.

Không dùng correlation ID làm idempotency key trừ khi hợp đồng nghiệp vụ xác định nó duy nhất cho một operation và có cơ chế chống replay. Request ID thường thay đổi theo lần retry, còn idempotency key cần ổn định theo một ý định nghiệp vụ; hai khái niệm này không nên bị trộn lẫn.

## 7. Correlation ID và quyền riêng tư

ID nên là giá trị opaque, không chứa thông tin có thể nhận diện hoặc suy ra người dùng. Tránh mã hóa email, username, tenant name, IP address, order number hoặc timestamp chi tiết vào ID. Dù ID không trực tiếp là PII, một ID ổn định có thể trở thành pseudonymous identifier và liên kết hoạt động của một cá nhân qua nhiều hệ thống.

Các nguyên tắc nên áp dụng:

- Dùng ID ngẫu nhiên với phạm vi và vòng đời phù hợp; không tái sử dụng vô hạn.
- Không dùng một correlation ID dài hạn để theo dõi mọi hoạt động của một người dùng.
- Hạn chế quyền truy cập log và trace; áp dụng retention theo mục đích.
- Không đưa ID vào URL công khai hoặc nội dung hiển thị cho người dùng nếu không cần.
- Không dùng correlation ID làm metric label có cardinality cao; metric nên dùng label có tập giá trị giới hạn.
- Nếu cần tra cứu theo ID, bảo vệ endpoint tra cứu bằng authentication và authorization.

Correlation ID có thể giúp tìm một log record nhưng không nên trở thành một capability cho phép người biết ID truy cập dữ liệu. Biết ID không đồng nghĩa có quyền xem trace hoặc log liên quan.

## 8. Ví dụ middleware tạo request context an toàn

Ví dụ Express/TypeScript dưới đây minh họa một ingress/application boundary tạo request ID nội bộ, lưu trong AsyncLocalStorage và log theo object. Nó không chấp nhận header `X-Request-ID` từ client làm ID chính.

```ts
import { randomUUID } from 'node:crypto';
import { AsyncLocalStorage } from 'node:async_hooks';
import type { Request, Response, NextFunction } from 'express';

type RequestContext = {
  requestId: string;
  correlationId: string;
};

const requestContext = new AsyncLocalStorage<RequestContext>();

export function requestContextMiddleware(
  req: Request,
  res: Response,
  next: NextFunction
): void {
  const context: RequestContext = {
    requestId: randomUUID(),
    correlationId: randomUUID()
  };

  res.setHeader('X-Request-ID', context.requestId);
  requestContext.run(context, next);
}

export function currentRequestContext(): RequestContext {
  const context = requestContext.getStore();
  if (!context) throw new Error('request context is unavailable');
  return context;
}
```

Đây là ví dụ tạo hai ID riêng để minh họa phạm vi; một ứng dụng có thể dùng cùng một ID nếu hợp đồng xác định request ID và correlation ID là một. Trong hệ thống nhiều service, correlation ID nên được truyền từ gateway đã tin cậy thay vì mỗi service tự tạo lại. Middleware cần được đặt trước logger và route handler; nếu response streaming hoặc background task vượt khỏi request lifecycle, phải truyền context rõ ràng.

Logger sử dụng context:

```ts
function logAccountUpdate(accountId: string): void {
  const context = currentRequestContext();
  logger.info({
    event: 'account.update.started',
    request_id: context.requestId,
    correlation_id: context.correlationId,
    resource_id: accountId
  }, 'Account update started');
}
```

Không thêm raw header vào message string. Nếu cần external ID, validate bằng policy riêng và ghi vào field `external_request_id` đã giới hạn, đồng thời phân biệt nguồn.

## 9. Kiểm thử correlation ID và log safety

Kiểm thử phải chứng minh ID không thể phá cấu trúc log, không thể làm phình header vô hạn và không thể giả mạo request context nội bộ.

| Nhóm kiểm thử | Input/điều kiện | Kết quả mong đợi |
|---|---|---|
| Missing ID | Client không gửi ID | Ingress tạo ID mới hợp lệ |
| Valid external ID | ID theo đúng grammar và đến từ gateway tin cậy | Được lưu trong field external riêng hoặc tiếp tục theo policy |
| Invalid characters | CR, LF, NUL, tab, control chars, whitespace, delimiter ngoài allowlist | Bị từ chối; không ghi raw input; tạo ID nội bộ mới nếu cần |
| Excessive length | Header ID rất dài | Bị giới hạn/từ chối ở ingress; không làm phình log |
| Duplicate header | Nhiều `X-Request-ID` hoặc giá trị mâu thuẫn | Bị từ chối hoặc chuẩn hóa thống nhất; không chọn ngầm định |
| Spoofing | Client tự gửi ID trùng với request khác | ID nội bộ do edge tạo vẫn độc lập |
| Log forging | Giá trị có newline và nội dung giả log record | Structured logger giữ một record; không tạo dòng giả |
| Unicode/confusables | Ký tự Unicode ngoài policy hoặc dạng nhìn giống ASCII | Bị từ chối theo grammar ASCII; không canonicalize mơ hồ |
| Traceparent | Sai version/length, all-zero ID, duplicate hoặc malformed | W3C parser từ chối/khởi tạo trace mới theo policy |
| Baggage | Dữ liệu nhạy cảm, quá nhiều member hoặc quá dài | Bị loại bỏ/giới hạn; không log raw baggage |
| Propagation | Gateway → service A → service B → queue | ID và trace context giữ đúng quan hệ theo hợp đồng |
| Retry | Cùng workflow có nhiều lần delivery | Correlation giữ quan hệ; request/message attempt ID phân biệt |
| Privacy | ID chứa email/token/account number | Test phát hiện và ngăn đưa dữ liệu định danh vào ID |
| Downstream viewer | Log render trong HTML/CSV/terminal | Mỗi sink escape/neutralize theo context của nó |

### 9.1. Kiểm tra structured log

Trong test, parse log JSON bằng JSON parser và xác minh:

- Mỗi event là một JSON object độc lập.
- `request_id` và `correlation_id` nằm trong field riêng, đúng kiểu và độ dài.
- Input chứa CR/LF không tạo thêm record.
- Không có token, cookie, password hoặc raw request body.
- Message và field do ứng dụng định nghĩa, không lấy tên field từ client.

Không chỉ grep output text để kết luận an toàn. Hãy kiểm tra output thực sau formatter, transport và log collector vì một formatter downstream có thể chuyển JSON thành text hoặc parse lại.

### 9.2. Kiểm tra propagation end-to-end

Tạo một request qua toàn bộ proxy/service chain, sau đó tìm trace/log bằng ID. Xác minh service nhận cùng request ID/correlation ID theo hợp đồng, span ID khác nhau đúng phạm vi, và external input không thể ghi đè context đã được gateway thiết lập. Kiểm thử cả timeout, retry, async job và message redelivery.

## 10. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Ghi raw `X-Request-ID` vào log | Log injection, giả mạo record và log quá lớn | Tạo ID nội bộ hoặc validate nghiêm ngặt; dùng structured logging |
| Cho client ghi đè ID nội bộ | Nhiễu điều tra, collision và ghép nhầm log | Edge tạo ID riêng; lưu external ID tách biệt |
| Xóa CR/LF rồi chấp nhận | Biến đổi gây collision hoặc khác biệt giữa hệ thống | Validate toàn bộ theo allowlist; invalid thì từ chối |
| Dùng ID làm session/authorization token | Biết ID có thể dẫn tới truy cập trái phép | Tách định danh quan sát khỏi credential và policy |
| Đưa PII vào ID | Theo dõi người dùng và rò rỉ dữ liệu qua log | ID opaque, ngẫu nhiên, không chứa dữ liệu cá nhân |
| Dùng regex custom cho `traceparent` | Parse sai version/extension hoặc ID không hợp lệ | Dùng W3C Trace Context propagator được duy trì |
| Log toàn bộ baggage/tracestate | Lộ dữ liệu nhạy cảm và tăng kích thước | Allowlist, giới hạn và không log mặc định |
| Ghép ID vào message text | Log parser và dashboard khó xử lý | Field riêng trong structured log |
| Dùng correlation ID làm metric label | Cardinality tăng không giới hạn, chi phí telemetry cao | Không đưa ID duy nhất vào metric dimensions |
| Tin ID từ mọi hop | Client có thể giả mạo header nội bộ | Xác thực proxy/service và giới hạn trust boundary |

## 11. Checklist triển khai

- [ ] Định nghĩa riêng request ID, correlation ID, trace ID và span ID.
- [ ] ID nội bộ được tạo bằng CSPRNG hoặc cơ chế ngẫu nhiên phù hợp, có format/length cố định.
- [ ] Public edge xóa/ghi đè header request ID do client gửi nếu hệ thống sở hữu ID nội bộ.
- [ ] External ID được validate toàn bộ theo allowlist ASCII và giới hạn byte/độ dài.
- [ ] Header trùng lặp hoặc nhiều giá trị được xử lý rõ ràng; không chọn ngầm định.
- [ ] ID được lưu trong request context có kiểu, không đọc lại raw header ở mọi tầng.
- [ ] Structured logger ghi ID trong field riêng và serialize bằng thư viện chuẩn.
- [ ] Không ghi raw input, token, cookie, password, PII hoặc baggage không cần thiết.
- [ ] W3C `traceparent`/`tracestate` được parse bằng propagator chuẩn; baggage có allowlist và giới hạn.
- [ ] Proxy và service chỉ tin header nội bộ từ peer đã xác thực.
- [ ] Queue metadata, retry và async job giữ đúng correlation nhưng có attempt/message ID riêng.
- [ ] Correlation ID không được dùng làm credential, tenant selector, authorization hoặc metric label duy nhất.
- [ ] Log viewer/exporter escape theo HTML, CSV, terminal và query context tương ứng.
- [ ] Có test CR/LF, control chars, duplicate, oversized ID, spoofing, trace context và end-to-end propagation.

Correlation ID có giá trị khi nó liên kết đúng các sự kiện mà không cho input bên ngoài điều khiển cấu trúc log hoặc danh tính request nội bộ. Hãy tạo ID opaque tại trust boundary, validate nghiêm ngặt mọi giá trị ngoài, dùng parser chuẩn cho trace context, giữ ID trong request context và ghi bằng structured logger. Khi ID được tách khỏi credential, PII và quyền hạn, đội vận hành có thể theo dõi request qua nhiều service mà không biến cơ chế quan sát thành một kênh injection hoặc rò rỉ dữ liệu.
