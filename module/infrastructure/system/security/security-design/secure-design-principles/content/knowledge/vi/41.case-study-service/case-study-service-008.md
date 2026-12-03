# Trace và audit xuyên service

Một khách hàng báo rằng đơn hàng đã bị hoàn tiền dù họ không thực hiện yêu cầu. Đội vận hành tìm thấy ba dòng log: API nhận một request hoàn tiền, service thanh toán trả thành công và worker gửi email thông báo. Nhưng log không cho biết request đến từ phiên nào, người dùng nào được hệ thống xác minh, service nào đã kiểm tra quyền, thông điệp nào bị retry và ai đã thực sự phê duyệt thao tác. Cả ba service đều ghi cùng một `requestId`, nhưng giá trị đó lại do client tự đặt. Nhóm không thể phân biệt một thao tác hợp lệ, một request bị giả mạo hay một job đã bị phát lại.

Đây là bài toán **trace và audit xuyên service**: quan sát được hành trình xử lý của một thao tác phân tán, đồng thời lưu bằng chứng đáng tin cậy về các quyết định và tác động có ý nghĩa bảo mật. Một trace đẹp không tự tạo ra bản ghi kiểm toán đúng; một bản audit có đủ trường cũng không hữu ích nếu nguồn phát có thể bị giả hoặc các bước bất đồng bộ không được liên kết chính xác.

Bài học thuộc chương **Case study service** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Qua tình huống dịch vụ đơn hàng, thanh toán và hoàn tiền, người học vận dụng **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ**, xác định **ranh giới tin cậy**, giảm **bề mặt tấn công** và đánh giá quyết định kiến trúc *trước khi triển khai*. Mục tiêu không chỉ là “có logging”, mà là trả lời được: **ai đã yêu cầu, quyền nào được kiểm tra ở đâu, hệ thống đã thực hiện điều gì, bằng chứng có đáng tin không và ai được phép đọc/sửa/xóa bằng chứng đó?**

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt distributed tracing, application log, security audit event, business event và metric; hiểu giá trị và giới hạn của từng loại dữ liệu.
2. Vẽ hành trình request qua gateway, API, service nội bộ, queue, worker, database và đối tác; xác định trust boundary và điểm tạo bằng chứng.
3. Thiết kế correlation/causation ID, trace/span ID, operation ID và idempotency key với ngữ nghĩa đúng, không dùng một ID thay cho mọi mục đích.
4. Truyền trace context qua HTTP/gRPC và messaging một cách có kiểm soát; không tin `traceparent`, `baggage` hoặc header actor/tenant do nguồn bên ngoài tự khai.
5. Định nghĩa schema audit giàu ngữ cảnh, bảo đảm danh tính và quyết định có thể được kiểm chứng tại điểm có thẩm quyền.
6. Lựa chọn biện pháp lưu trữ, quyền truy cập, integrity, retention, reconciliation và xử lý sự cố audit pipeline phù hợp hậu quả.
7. Kiểm thử retry, duplicate event, partial failure, sai thứ tự, mất log, clock skew, dữ liệu nhạy cảm và tấn công giả mạo dấu vết.

## 2. Phân biệt trace, log, metric và audit

Một lỗi thiết kế phổ biến là dùng chung một event stream rồi cho rằng tất cả nhu cầu đã được đáp ứng. Bốn khái niệm có mục đích khác nhau:

| Loại | Trả lời câu hỏi | Trường điển hình | Độ tin cậy cần lưu ý |
| --- | --- | --- | --- |
| **Distributed trace** | Request đi qua thành phần nào, mất thời gian ở đâu? | `trace_id`, `span_id`, `parent_span_id`, service, latency, error | Có thể sampling, mất span hoặc chứa context từ nguồn không tin cậy |
| **Application log** | Thành phần đã ghi nhận trạng thái/lỗi gì? | timestamp, service, level, message, request ID | Mã ứng dụng hoặc thư viện có thể ghi thông tin tùy ý |
| **Metric** | Lỗi, latency, throughput, tỷ lệ deny thay đổi thế nào? | counter, histogram, nhãn ít cardinality | Dữ liệu tổng hợp không tự chứng minh từng thao tác |
| **Security audit event** | Ai đã thực hiện/yêu cầu hành động nào, trên tài nguyên nào, kết quả và quyết định quyền gì? | actor, action, resource, outcome, policy, producer identity, operation ID | Phải xác thực nguồn, kiểm soát tính toàn vẹn và vòng đời bằng chứng |
| **Business event** | Nghiệp vụ đã chuyển trạng thái ra sao? | `order.paid`, `refund.approved`, aggregate version | Không tự chứng minh ai được phép thay đổi trạng thái |

Ví dụ, span `payment.refund` kết thúc với `status=OK` chỉ cho biết lời gọi đã hoàn thành theo quan sát của instrumentation. Nó **không chứng minh** người dùng có quyền hoàn tiền hay có giao dịch đã được commit. Một audit event `refund.authorized` cần có quyết định phân quyền và chủ thể đáng tin ở đúng thời điểm, trong khi `refund.executed` cần phản ánh **tác động đã được xác nhận**, không chỉ một lệnh đang gửi tới provider.

### 2.1. Trace phục vụ tìm đường, audit phục vụ chứng cứ

Trace rất hữu ích để tìm các span, lỗi và tuyến xử lý liên quan đến một sự cố. Audit dùng để xác định những hành động/điều kiện bảo mật bắt buộc đã xảy ra. Có thể liên kết hai loại bằng `operation_id` và `trace_id`, nhưng không đồng nhất chúng: trace thường có sampling và retention khác audit; audit thường yêu cầu ghi bền, quyền chặt và xác minh nguồn mạnh hơn.

### 2.2. Đừng mặc định audit là “mọi log”

Ghi toàn bộ HTTP body, header, SQL statement và phản hồi provider vào audit vừa làm tăng chi phí, vừa dễ tạo kho rò rỉ PII/secret. Audit cần **sự kiện có ngữ nghĩa và schema ổn định**, phản ánh hành động bảo mật quan trọng; log debug chỉ nên bổ trợ khi được phép.

## 3. Xác định yêu cầu và bất biến bảo mật trước khi gắn SDK

Một quyết định “cài OpenTelemetry và ghi JSON” mới là bước công cụ. Trước tiên, nhóm cần viết những **security invariants**:

```text
INV-01. Mọi hành động hoàn tiền có bằng chứng actor và authority xác minh.
INV-02. Không service nào được dùng traceId hoặc userId từ client
        làm chứng cứ xác thực hoặc phân quyền.
INV-03. Mọi quyết định ALLOW/DENY quan trọng gắn action, resource,
        policy/version, principal và điểm thực thi.
INV-04. Sự kiện "refund.executed" chỉ được tạo khi tác động đã commit
        hoặc đã được provider xác nhận theo hợp đồng.
INV-05. Retry/duplicate message không tạo hai hoàn tiền hoặc
        hai audit event nghiệp vụ được tính là hai thao tác độc lập.
INV-06. Một workload bị chiếm không được xóa/sửa audit đã lưu
        hoặc cấp quyền đọc audit của tenant khác.
INV-07. Không gửi access token, số thẻ, private key hoặc nội dung
        khách hàng ngoài phạm vi vào trace, log hoặc audit.
INV-08. Khi audit bắt buộc không thể ghi bền, thao tác quyền cao
        không được tiếp tục theo nhánh fail-open tùy tiện.
INV-09. Có thể truy vết các bước async dù context không còn
        cùng trace hoặc thông điệp đến muộn, trùng, sai thứ tự.
INV-10. Khi truy vết có lỗ hổng, kết luận điều tra phải thể hiện
        phần chưa có bằng chứng; không suy đoán từ log vắng mặt.
```

Tùy nghiệp vụ, một số invariant khác có thể yêu cầu lưu log kiểm toán không mất, độ trễ nhận audit theo SLO, hoặc cơ chế ngăn mọi thao tác nhạy cảm khi collector không sẵn sàng. Phải phân biệt **cam kết bắt buộc** với mục tiêu best effort và ghi rõ hành động được phép khi thiếu bằng chứng.

## 4. Trust boundaries trong case study hoàn tiền

Xét một nền tảng thương mại đa tenant:

- Người dùng hoặc nhân viên hỗ trợ gọi `POST /refunds` từ client.
- API gateway xác thực token và chuyển request sang Refund API.
- Refund service kiểm tra quyền trên đơn hàng, tenant, số tiền, hạn mức và điều kiện phê duyệt.
- Payment adapter gọi provider bên ngoài; provider có thể timeout dù đã xử lý yêu cầu.
- Refund service phát sự kiện vào queue; notification worker gửi thông báo và accounting worker cập nhật sổ.
- Audit service thu nhận bản ghi từ các điểm thực thi; trace collector xây dựng đồ thị các lời gọi.

```mermaid
flowchart LR
    C[Client không tin cậy] --> G[Gateway]
    G --> R[Refund API / PEP]
    R --> AZ[AuthZ decision service]
    R --> DB[(Refund DB + Outbox)]
    R --> PA[Payment adapter]
    PA --> EXT[Provider bên ngoài]
    DB --> Q[(Event broker)]
    Q --> AC[Accounting worker]
    Q --> NO[Notification worker]
    G --> TR[(Trace pipeline)]
    R --> TR
    PA --> TR
    AC --> TR
    NO --> TR
    AZ --> AU[(Audit pipeline độc lập)]
    R --> AU
    PA --> AU
    AC --> AU
```

Các ranh giới cần thể hiện trong tài liệu:

| Boundary | Dữ liệu đi qua | Điều phải kiểm chứng |
| --- | --- | --- |
| Client → gateway | Token, request, client-supplied trace context | Danh tính xác thực riêng; trace context chỉ là gợi ý quan sát |
| Gateway → Refund API | Identity context, resource/action, correlation | Chỉ tin identity qua kênh và hợp đồng được bảo vệ |
| Refund API → PDP/DB | Quyền, tenant, đơn hàng, trạng thái refund | Quyết định tại điểm có thẩm quyền và hành động commit đúng |
| Refund API → provider | Refund reference, idempotency key, số tiền | Kết quả được xác minh; timeout không đồng nghĩa thất bại |
| DB/outbox → broker | Business event, aggregate version, causation | Producer xác thực; giao trùng/đến muộn được xử lý |
| Broker → worker | Message, identity, request/operation refs | Worker kiểm tra nguồn, scope, quyền và trạng thái tác vụ |
| Service → trace collector | Span attributes và links | Không chứa bí mật; không tin trace context như chứng cứ |
| Service/authority → audit sink | Sự kiện nhạy cảm đã chuẩn hóa | Xác thực producer, integrity, quyền ghi/đọc và lưu giữ |

Đừng coi mạng nội bộ là ranh giới tin cậy tự nhiên. Worker hoặc service có thể bị chiếm, container có thể được cấu hình sai, và một header được truyền qua nhiều hop có thể đã bắt nguồn từ client. Review phải xác định **ai xác nhận giá trị**, **ở hop nào** và **service nào chịu trách nhiệm thực thi quyền**.

## 5. Những ID cần có — và những ID không phải identity

Một hệ thống dễ nhầm `requestId`, `traceId`, `operationId` và `idempotencyKey` vì tất cả đều trông như chuỗi ngẫu nhiên.

| Định danh | Mục đích | Phạm vi | Lưu ý |
| --- | --- | --- | --- |
| `trace_id` | Gom các span của một trace | Hành trình thực thi được instrument | Không phải actor hoặc proof of authorization |
| `span_id` | Nhận diện một bước instrument | Một span | Có thể bị sampling và mất |
| `parent_span_id` | Thể hiện quan hệ cha-con | Cùng đồ thị trace | Bất đồng bộ có thể cần span link |
| `correlation_id` | Tìm log/audit của một quy trình | Tùy contract: request hoặc workflow | Có thể dùng ID server cấp độc lập trace |
| `operation_id` | Nhận diện hành động nghiệp vụ duy nhất | Một refund/export/transfer | Cần được cấp/quản lý bởi nguồn có thẩm quyền |
| `causation_id` | Chỉ sự kiện/lệnh nào gây ra sự kiện sau | Liên kết event async | Không chứng minh tính hợp lệ của event nguồn |
| `event_id` | Deduplication một event | Event do producer tạo | Cần uniqueness/contract nhất quán |
| `idempotency_key` | Nhận diện retry cùng yêu cầu nghiệp vụ | Scoped theo principal, operation, resource | Không phải bearer credential, không được bypass auth |
| `actor_id` | Chủ thể đã xác thực theo identity system | User/workload được xác minh | Không lấy từ trace `baggage` hoặc header client |
| `policy_version` | Quy tắc dùng cho quyết định tại thời điểm đó | PDP/PEP | Có thể cần resource permission version riêng |

### 5.1. Ví dụ một hành động và hai trace

User gửi lệnh hoàn tiền, HTTP request đi qua trace `T1`. Payment provider timeout; hệ thống tạo job đối soát và hôm sau worker chạy trong trace `T2`. Hai trace khác nhau nhưng **một** `operation_id` và `refund_id`. Nếu điều tra chỉ tìm theo `trace_id=T1`, nhóm sẽ bỏ sót bước hoàn tất trong `T2`. Vì vậy business/audit correlation không nên phụ thuộc hoàn toàn vào việc giữ một trace kéo dài qua nhiều giờ.

### 5.2. Chọn ID từ nguồn đáng tin

API có thể chấp nhận một `X-Request-ID` do client cung cấp để hỗ trợ đối chiếu, nhưng cần giới hạn độ dài, ký tự, cardinality và xử lý giả mạo. Với operation nhạy cảm, nên cấp một ID phía server có quy tắc uniqueness và scope, ghi liên hệ với ID do client khai nếu cần. ID không phải vật chứng xác thực: **ai biết hoặc đoán được ID không mặc nhiên có quyền đọc audit liên quan**.

## 6. Distributed tracing: span, context và links

Một trace gồm các **span** mô tả khoảng thời gian và thao tác có cấu trúc. Mỗi span có context và có thể chứa thuộc tính, events, trạng thái lỗi hoặc liên kết với span khác.

Đối với HTTP request đồng bộ, thường có parent-child:

```text
Trace T1
  gateway HTTP POST /refunds
    refund-api: validate request
      authz-service: evaluate refund permission
      refund-db: create pending refund
      payment-adapter: call provider
        provider HTTP request
```

Với queue và retry, một consumer có thể có quan hệ **links** đến context lúc producer phát message thay vì luôn nối một parent duy nhất. Ví dụ một batch xử lý 50 message không thể xem tất cả message đều là “cùng một request cha” nếu nghiệp vụ độc lập.

### 6.1. Context propagation qua service

Các hệ sinh thái sử dụng các định dạng truyền context như W3C Trace Context với `traceparent` và `tracestate`. Một giá trị `traceparent` hợp lệ về **cú pháp** giúp correlating telemetry; nó không chứng minh actor, nguồn hay quyền của request. Dịch vụ phải **xác thực caller riêng biệt** và không cho bất kỳ quyết định bảo mật nào phụ thuộc vào trace ID.

Không nhất thiết giữ nguyên context bên ngoài qua mọi ranh giới. Tại điểm vào không tin cậy có thể kiểm tra cú pháp/kích thước, bỏ trường không hợp lệ, hạn chế `tracestate`, tạo trace context mới theo chính sách và giữ một liên hệ quan sát phù hợp mà không trao cho client quyền điều khiển sampling hoặc metadata nhạy cảm.

### 6.2. Tách span attributes khỏi thông tin cá nhân

Thuộc tính có ích: `service.name`, operation class, HTTP route template, status class, dependency class, latency, outcome, error code, request correlation. Tránh lưu URL có token trong query string, request body, email, số điện thoại, cookie, Authorization header hoặc payload tài chính. Nếu cần tham chiếu tenant/user để đối chiếu, ưu tiên giá trị giả danh hoặc ID nội bộ có chính sách truy cập rõ; không đưa vào nhãn metric công khai.

## 7. Bảo vệ trace context trước giả mạo và lạm dụng

Các header như `traceparent`, `tracestate`, `baggage`, `X-Request-ID` và `X-User-Id` có thể đi qua proxy, SDK và thư viện. Trong nhiều hệ thống, người dùng bên ngoài có thể đặt chúng. Vì vậy:

1. **Không dùng trace context làm identity.** Quyền phải dựa trên authentication/authorization đáng tin.
2. **Validate format và kích thước.** Bỏ giá trị quá dài, chứa ký tự không hợp lệ hoặc số lượng baggage vượt ngưỡng.
3. **Không cho client điều khiển trace sampling tùy ý.** Cờ sampled trong context từ nguồn không tin cậy không được phá ngân sách telemetry hoặc làm lộ dữ liệu.
4. **Hạn chế trường được propagate.** Không đẩy `user_role=admin`, token hoặc dữ liệu nhạy cảm vào baggage.
5. **Tạo/chuẩn hóa context tại ingress.** Tùy chính sách, chấp nhận correlation có kiểm soát hoặc tạo trace mới ở biên; bảo toàn nguồn gốc nếu cần phân tích mà không nâng trust.
6. **Ngăn log injection.** Các trường do client nhập phải được encode theo output format để không tạo dòng log giả hoặc phá cấu trúc JSON.
7. **Kiểm soát truy cập trace UI.** Một người có trace ID không được tự xem span của khách hàng khác.

### 7.1. Ví dụ lỗi thiết kế

```text
Client gửi:
  X-User-Id: system-admin
  X-Tenant-Id: tenant_B
  traceparent: <chuỗi do client chọn>

Service phía sau:
  actor = request.headers["X-User-Id"]   # sai
  audit(actor, action, result)
```

Ở đây trace chỉ giúp liên kết lời gọi; nó không bảo vệ khỏi việc **giả danh actor trong audit**. Cách đúng là lấy actor từ token/session hoặc workload identity đã xác minh, dùng context ủy quyền được server thiết lập qua kênh nội bộ bảo vệ và có thể kiểm chứng ở service nhận.

## 8. Security audit phải được tạo tại điểm có thẩm quyền

Một audit event có ý nghĩa khi phản ánh một quyết định hoặc một tác động thật được **thành phần có thẩm quyền** ghi nhận:

- PDP/PEP ghi nhận quyết định `allow/deny/unknown` cho actor, action, resource, policy version.
- Service nghiệp vụ ghi nhận lệnh đã được **chấp nhận** hay **commit**; không trộn hai trạng thái này.
- Payment adapter ghi nhận yêu cầu gửi provider và kết quả được đối soát; không tuyên bố hoàn tiền thành công chỉ vì request đã đi ra mạng.
- Database/control plane có thể tạo audit riêng cho thay đổi quyền, schema hoặc secret.
- Worker ghi nhận một message đã nhận, xác minh nguồn, dedup, xử lý và công bố output.

Không nên chỉ dựa vào một câu `audit("refund successful")` phía client hoặc chính worker đang có quyền sửa dữ liệu. Nếu worker bị chiếm, nó có thể tự ghi kết quả giả hoặc không ghi gì. Cần kiểm tra kết quả tại hệ thống đích, audit ở ranh giới độc lập và đối soát trạng thái khi cần.

### 8.1. Hai nhóm sự kiện cần phân biệt

**Decision event** mô tả kết quả phân quyền, quota hoặc policy trước một thao tác. **State-change event** mô tả kết quả tác động đã commit. Có thể có `ALLOW` nhưng xử lý sau đó thất bại; hoặc `DENY` và không có tác động. Không lấy sự hiện diện của một event làm bằng chứng event còn lại đã xảy ra.

## 9. Schema audit gắn với actor, action, resource và outcome

Một mẫu audit event cho hành động hoàn tiền:

```json
{
  "schema_version": 2,
  "event_id": "evt_9c71",
  "event_type": "refund.authorization_decision",
  "occurred_at": "2026-12-03T08:20:15Z",
  "producer_service": "refund-api",
  "verified_producer_identity": "workload-refund-api",
  "operation_id": "refund_op_302",
  "correlation_id": "corr_483",
  "trace_id": "8cce3259b7f1483bb3e2dbfd39dd49d3",
  "actor": {
    "type": "user",
    "reference": "actor_ref_17",
    "assurance": "verified_session"
  },
  "action": "refund.create",
  "resource": {
    "type": "order",
    "reference": "order_ref_82",
    "tenant_reference": "tenant_ref_4"
  },
  "decision": "deny",
  "reason_code": "ROLE_NOT_ALLOWED",
  "policy_version": "refund-policy-12",
  "outcome": "not_executed",
  "request_reference": "req_450",
  "source_region": "region-a"
}
```

Đây là schema minh họa, không phải dữ liệu thực tế. `verified_producer_identity` nên do bộ thu hoặc kênh xác thực xác nhận, không được tin chỉ vì producer tự ghi một trường JSON. Tham chiếu actor/tenant/resource có thể vẫn là dữ liệu cá nhân hoặc nhạy cảm; phải có chính sách xử lý tương xứng.

### 9.1. Những trường bắt buộc tùy loại audit

| Nhóm | Dữ liệu thường cần | Lưu ý |
| --- | --- | --- |
| Nhận diện event | `event_id`, loại, schema, version | Bảo vệ tính duy nhất và quy tắc dedup |
| Chủ thể | Actor được xác minh, kiểu actor, delegation | Phân biệt user với workload thực thi |
| Đối tượng | Resource class, reference, tenant đáng tin | Không cần ghi toàn bộ nội dung nhạy cảm |
| Hành động | Action nghiệp vụ, mục đích hợp lệ, kết quả | Thống nhất `requested/allowed/committed/failed` |
| Chính sách | Decision, reason, policy/authz version | `UNKNOWN` khác `DENY` |
| Liên kết | Operation, correlation, causation, trace | ID không phải bằng chứng danh tính |
| Bối cảnh | Thời gian, region, service, deployment version | Clock skew và độ trễ collector cần tách riêng |
| Bảo toàn chứng cứ | Producer identity từ kênh đáng tin, integrity metadata | Không chỉ dựa vào JSON tự khai |

### 9.2. Cẩn thận với “actor cuối” và delegation

Trong luồng user → API → worker, actor nghiệp vụ là người dùng đã ra lệnh; **service principal** là workload đang thực thi. Audit nên phân biệt `initiated_by` và `executed_by`, thêm `on_behalf_of` hoặc `delegation` nếu được cho phép. Một worker không được tự chọn tên người dùng rồi tự khẳng định người đó đã ra lệnh; nó cần message/job có nguồn xác thực, scope, thời hạn và đối chiếu với bản ghi tác vụ ở server.

## 10. Sự kiện audit xuyên HTTP và RPC: truyền context nhưng không truyền niềm tin

Khi API A gọi service B, tracing library có thể tự động truyền trace context. Tuy nhiên, authentication và authorization context thường có các quy tắc riêng:

```mermaid
sequenceDiagram
    participant U as User
    participant G as Gateway
    participant R as Refund API
    participant Z as AuthZ
    participant P as Payment service
    participant AU as Audit sink
    U->>G: POST refund, client headers
    G->>G: Authenticate, tạo context tin cậy
    G->>R: Request + trace context + identity đã xác minh
    R->>Z: Actor, action, order, tenant
    Z-->>R: DENY/ALLOW và policy version
    R->>AU: Audit quyết định với nguồn xác thực
    R->>P: Chỉ gọi nếu ALLOW và điều kiện nghiệp vụ hợp lệ
    P->>P: Xác thực workload caller và phạm vi lệnh
    P->>AU: Audit tác động tại nơi thực thi
```

Các thành phần có thể dùng **service-to-service authentication** hoặc token trao đổi/ủy quyền theo hợp đồng; không nên chuyển tiếp access token của user tới mọi service chỉ vì thuận tiện tracing. Mỗi service nhận cần xác thực đúng audience và scope, xác định việc mình tin gateway ở mức nào, và kiểm tra những quyền có thẩm quyền tại nơi thực hiện tác động.

### 10.1. Khi gateway kiểm tra quyền rồi service tin tuyệt đối

Một kiến trúc chỉ có PEP tại gateway có thể để lọt request qua queue, cron, service trực tiếp hoặc internal admin route. Trace có thể cho thấy đường xử lý nhưng **không chặn** bypass. Bài review phải lập danh sách toàn bộ entry points và xác minh kiểm soát ở backend/service đích tương xứng với tác động.

### 10.2. Nguồn xác minh của trường audit

Nếu gateway đóng gói context đã ký hoặc xác thực qua kênh đáng tin, service nhận có thể dùng nó theo phạm vi đã định. Tuy nhiên, trường `requester_id` do client gửi, `baggage`, `traceparent` hoặc `X-Acting-As` từ Internet vẫn là dữ liệu chưa tin. Khi phân tích một audit event, người xem phải biết actor được lấy từ **bước xác thực nào**, không chỉ biết có một chuỗi giống ID.

## 11. Truy vết bất đồng bộ: queue, outbox, inbox và span links

Sau khi Refund API ghi trạng thái `pending`, nó phát event để accounting và notification xử lý. Một message có thể được gửi trùng, đến muộn, sai thứ tự hoặc không được nhận trong một thời gian dài.

### 11.1. Luồng minh họa

```mermaid
sequenceDiagram
    participant R as Refund service
    participant DB as DB + Outbox
    participant B as Broker
    participant W as Accounting worker
    participant A as Audit authority
    R->>DB: Commit refund.pending và event outbox v1
    DB-->>R: Transaction committed
    R->>A: Audit command accepted / committed
    DB->>B: Publisher gửi refund.pending v1
    B->>W: Message m1 (có causation + trace context)
    W->>W: Xác thực consumer context, dedup, kiểm tra trạng thái
    W->>A: Audit event consumed / processed
    B->>W: Retry message m1
    W->>W: Nhận duplicate, không lặp tác động nghiệp vụ
    W->>A: Audit duplicate nếu chính sách yêu cầu
```

Một **transactional outbox** giúp ghi thay đổi nghiệp vụ và yêu cầu phát event trong cùng transaction của nguồn dữ liệu. Nó không tự bảo đảm giao đúng một lần end-to-end: broker vẫn có thể gửi trùng, consumer cần idempotency/inbox và kiểm tra version. Audit cũng cần nói rõ sự kiện nào được commit và sự kiện nào mới ở trạng thái “đã yêu cầu”.

### 11.2. Event envelope dùng cho correlation

```json
{
  "event_id": "evt_447",
  "event_type": "refund.approved",
  "aggregate_id": "refund_ref_302",
  "aggregate_version": 3,
  "operation_id": "refund_op_302",
  "causation_id": "cmd_refund_302",
  "correlation_id": "corr_483",
  "producer": "refund-service",
  "occurred_at": "2026-12-03T08:22:40Z",
  "schema_version": 1,
  "trace_context": {
    "traceparent": "00-8cce3259b7f1483bb3e2dbfd39dd49d3-4d3a9cf12af870de-01"
  },
  "payload": {
    "refund_ref": "refund_ref_302",
    "status": "approved"
  }
}
```

Không coi `producer` tự khai là danh tính đã được xác thực. Broker và consumer nên xác minh principal publish, signature/kênh truyền theo thiết kế, schema, nguồn queue và scope của message. `trace_context` giúp tạo span/links nhưng không đủ cấp quyền truy cập dữ liệu.

### 11.3. Khi trace bị ngắt

Nếu một message bị giữ trong dead-letter queue rồi được xử lý lại nhiều giờ sau, việc cố “kéo dài” một span cho toàn bộ thời gian chờ thường không phản ánh hoạt động thực. Có thể tạo span xử lý mới và **link** đến context của producer hoặc event gốc, dùng `operation_id`, `event_id` và `causation_id` để đối chiếu. Điều này giữ trace hữu ích mà không biến parent-child thành một giả định không đúng về quan hệ thời gian.

## 12. Retry, idempotency và diễn giải đúng kết quả kiểm toán

Khi refund request được retry, có thể tồn tại ba hiện tượng:

1. Nhiều HTTP attempts của **một** operation.
2. Nhiều lần delivery của **một** business event.
3. Một lần thanh toán/hoàn tiền thật tại provider, dù caller từng gặp timeout.

Nếu audit chỉ đếm số lần `POST` hoặc số span `payment.refund`, số lượng “hoàn tiền” trong báo cáo điều tra có thể sai. Cần phân biệt:

| Sự kiện | Ngữ nghĩa | Có thể lặp? |
| --- | --- | --- |
| `refund.request_received` | Server nhận một attempt | Có, một operation có nhiều attempts |
| `refund.authorization_decision` | Một quyết định quyền tại một thời điểm | Có thể nhiều khi retry/recheck; phải giữ version |
| `refund.operation_created` | Operation nghiệp vụ được tạo một lần | Dùng idempotency và unique constraint |
| `refund.provider_attempted` | Một lần gọi provider đã bắt đầu | Có thể nhiều; cần attempt ID |
| `refund.provider_confirmed` | Provider xác nhận kết quả theo contract | Có thể nhận lại cùng kết quả; dedup theo provider/operation |
| `refund.committed` | Hệ thống chốt trạng thái có thẩm quyền | Phải nhất quán với state machine |
| `refund.notification_sent` | Thông báo đã gửi hoặc provider nhận gửi | Không đồng nghĩa khách hàng đã đọc |

### 12.1. Idempotency key không thay authorization

Client có thể cung cấp `Idempotency-Key`, nhưng server phải ràng buộc key với actor/tenant/operation và fingerprint của request theo chính sách. Nếu attacker đoán được key của người khác, họ **không được** xem kết quả hoặc lặp quyền. Trace và audit cần biết attempt mới đang tham chiếu operation nào, không dùng key như bearer credential.

### 12.2. Không giả lập “exactly once” bằng log

Một pipeline at-least-once có thể tạo event trùng; lưu audit phải có quy tắc duy nhất và dedup theo ngữ nghĩa thích hợp. Có thể bảo lưu bản ghi các lần *attempt* để điều tra, nhưng báo cáo “số lần refund thành công” phải tính theo operation đã commit/được provider xác nhận, không theo số lần collector nhận cùng một message.

### 12.3. Trạng thái UNKNOWN sau timeout nhà cung cấp

Payment provider có thể đã hoàn tiền nhưng kết nối mất trước response. Không được audit `refund.failed` như một kết luận chắc chắn chỉ vì timeout; ghi `provider_result_unknown` rồi đối soát qua API hoặc webhook đáng tin theo hợp đồng. Nếu retry thiếu idempotency phía provider, có thể hoàn tiền hai lần. Bảo mật và toàn vẹn nghiệp vụ đòi hỏi kiểm tra trạng thái có thẩm quyền, không phụ thuộc vào span `ERROR` của một attempt.

## 13. Độ chính xác thời gian: occurred, recorded, ingested

Khi điều tra sự cố xuyên service ở nhiều vùng, các timestamp có thể khác nhau vì lệch đồng hồ, thời gian queue hoặc retry.

| Mốc | Ý nghĩa | Gợi ý |
| --- | --- | --- |
| `occurred_at` | Khi producer quan sát event/tác động | Dùng để tham khảo trình tự, phải biết clock nguồn |
| `committed_at` | Khi nguồn có thẩm quyền commit nếu hệ thống hỗ trợ | Hữu ích cho trạng thái nghiệp vụ |
| `published_at` | Khi phát event lên broker | Giúp đo outbox lag |
| `consumed_at` | Khi consumer nhận/áp dụng | Giúp đo delivery lag |
| `ingested_at` | Khi audit/trace sink nhận | Không thay thời điểm nghiệp vụ |
| `sequence` / `version` | Thứ tự theo aggregate từ nguồn có thẩm quyền | Quan trọng hơn timestamp đơn lẻ khi giải quyết sai thứ tự |

Không sắp xếp hai thao tác ở hai máy theo một timestamp rồi khẳng định thứ tự toàn cục chắc chắn nếu không có bảo đảm đồng hồ và thứ tự tương ứng. Dùng `aggregate_version`, thứ tự commit, causal relationships và correlation/causation để xây dựng diễn biến; nếu vẫn không chắc chắn, báo cáo điều tra phải thể hiện giới hạn đó.

### 13.1. Thời điểm audit cũng là một trust boundary

Worker có thể tự ghi `occurred_at` trong payload nhưng collector không nên xem đó là timestamp do nguồn đáng tin cấp nếu cần chứng cứ mạnh. Có thể lưu cả giờ được producer khai và giờ collector nhận, kiểm tra chênh lệch quá lớn, kết hợp sequence của kho nghiệp vụ. Một log đến muộn không có nghĩa hành động đã diễn ra sau những log được ingest trước.

## 14. Sampling: trace có thể mất, audit cần hợp đồng riêng

Tracing thường lấy mẫu để giảm lưu lượng, chi phí và rủi ro dữ liệu. Có thể có:

- **Head sampling:** quyết định lấy mẫu sớm khi trace bắt đầu.
- **Tail sampling:** chọn trace theo kết quả/độ trễ/lỗi khi đã quan sát thêm span.
- **Attribute-based sampling:** ưu tiên những operation class quan trọng theo rule kiểm soát.

Vì sampling, **không tìm thấy trace không chứng minh request chưa từng xảy ra**. Tail sampler cũng có thể mất một phần span nếu trễ quá ngưỡng, collector lỗi hoặc trace đi qua pipeline khác.

Security audit thường có những event **bắt buộc lưu** theo yêu cầu tổ chức và hậu quả. Không được mặc định áp dụng sampling của distributed trace cho `permission.changed`, `refund.approved`, `secret.accessed` hoặc những event khác có nghĩa vụ giữ bằng chứng. Thay vào đó có thể tách pipeline, dung lượng, lược đồ và cơ chế lưu giữ.

### 14.1. Liên kết mà không phụ thuộc đủ 100% span

Mỗi audit event có thể ghi trace ID nếu sẵn có nhưng phải có `operation_id` và event identity riêng để truy tìm khi trace không được lấy mẫu. Việc thiếu `trace_id` trong một bước async hoặc một agent chưa instrument không được làm mất khả năng định danh tác động nghiệp vụ.

## 15. Bảo vệ tính toàn vẹn và khả năng quy trách nhiệm của audit

Một actor có quyền sửa dữ liệu nghiệp vụ không nên đồng thời có quyền **xóa bằng chứng** về các thay đổi đó. Một workload bị khai thác có thể sửa log cục bộ, xóa tệp hoặc ghi event giả; do đó audit đáng tin cần cơ chế kiểm soát ngoài chính workload.

### 15.1. Các lớp kiểm soát có thể áp dụng

1. **Identity nguồn:** collector xác thực producer bằng workload identity, mTLS hoặc cơ chế tương ứng, kiểm tra publisher được phép gửi event type nào.
2. **Quyền ghi hạn chế:** producer chỉ có quyền append/submit; không có quyền truy vấn hoặc xóa toàn kho audit.
3. **Kênh bảo vệ:** xác thực đầu nhận, bảo vệ dữ liệu trên đường truyền và giới hạn endpoint được gửi đến.
4. **Lưu bền, hạn chế sửa/xóa:** tách account/project, quyền quản trị riêng, retention lock hoặc storage có tính năng immutability/WORM khi cần.
5. **Integrity:** có thể dùng hash chaining, chữ ký/hồ sơ niêm phong theo batch, checksum và bản ghi anchor độc lập để phát hiện chỉnh sửa tùy khả năng và mô hình đe dọa.
6. **Đối soát:** so sánh audit với transaction log, outbox, control-plane records và số event dự kiến; cảnh báo gap.
7. **Quản trị khóa và owner:** nếu dùng ký, khóa phải được bảo vệ và xoay theo quy trình, không đặt trong workload đang cần kiểm toán.

**Quan trọng:** hash chain hoặc chữ ký **không tự bảo đảm tất cả sự kiện thực tế đều được ghi**, và không chặn việc actor bị chiếm phát event giả nhưng có chữ ký hợp lệ. Chúng có thể giúp phát hiện sửa đổi/bỏ đoạn theo thiết kế; cần xác thực nguồn, đối soát và kiểm soát event creation để nâng mức tin cậy.

### 15.2. Phân tách môi trường và blast radius

Audit kho production không nên dùng chung credential ghi/xóa với dịch vụ nghiệp vụ hoặc môi trường staging. Quyền truy cập của người điều tra cần được cấp theo vai trò, vụ việc, dữ liệu/tenant và thời hạn phù hợp. Nhân viên có quyền xem trace lỗi thường không mặc định có quyền xem mọi audit về khách hàng hoặc token.

### 15.3. Tamper-evident khác tamper-proof

Hãy mô tả chính xác khả năng của thiết kế: “có thể phát hiện chỉnh sửa sau khi bản ghi được niêm phong và anchor ở vùng độc lập” thay vì “không ai có thể sửa audit”. Root/admin của cả storage và dịch vụ khóa vẫn có thể tạo rủi ro khác; phải phân tích ai có quyền thay policy, xóa key, rút ngắn retention và vô hiệu collector.

## 16. Audit ingestion: đảm bảo lưu bền và đối soát

Ghi audit trực tiếp qua HTTP best effort sau mỗi thay đổi nghiệp vụ có cửa sổ lỗi: DB commit thành công nhưng process crash trước khi gửi event. Ngược lại, audit ghi “committed” trước khi transaction thật commit có thể tạo bằng chứng sai.

### 16.1. Thiết kế theo nguồn giao dịch

Nếu database cho phép, có thể tạo **audit/outbox record trong cùng transaction** với thay đổi quan trọng, rồi một publisher có trách nhiệm gửi đến audit sink. Nhờ vậy, một thay đổi được commit có bản ghi nguồn để phát lại. Tuy nhiên:

- Không phải mọi hành động xảy ra trong cùng DB; provider bên ngoài và control plane cần cơ chế riêng.
- Outbox không bảo đảm collector nhận event ngay; cần retry, dedup, lag alert và đối soát.
- Source DB và outbox có thể bị compromise; bảo toàn bản audit ngoài vùng quyền của ứng dụng càng sớm càng tốt.
- Event phải nói đúng giai đoạn: `requested`, `authorized`, `committed`, `confirmed`, `failed`, `unknown`.

### 16.2. Ví dụ transaction và event

```text
begin transaction
    assert refundable(order, amount)
    assert current_authorization(actor, action, order) == ALLOW
    insert refund(id=R, status=PENDING, operation_id=O)
    insert audit_outbox(
        event_id=E,
        event_type="refund.operation_created",
        operation_id=O,
        actor_ref=verified_actor,
        decision_policy_version=V,
        resource_ref=order.id
    )
commit transaction

outbox_publisher:
    publish E with idempotent retry
    mark delivered only after acknowledgement as designed
```

Đây là mô hình, không phải mã giao dịch có thể chạy trực tiếp. Nếu `assert current_authorization` và thao tác ghi nằm ở hai service/DB khác nhau, vẫn có TOCTOU; cần hợp đồng phiên bản, recheck tại commit hoặc cách bảo vệ khác. Audit outbox phản ánh **bằng chứng của thao tác đã commit vào nguồn** chứ không tự chứng minh refund tại provider đã hoàn thành.

### 16.3. Kiểm soát backpressure và Dead Letter Queue

Collector nhận quá nhiều event có thể làm mất dữ liệu hoặc gây nghẽn dịch vụ. Cần giới hạn queue, retry budget, DLQ có quyền truy cập hẹp, cảnh báo tuổi event, replay có kiểm tra và retention phù hợp. Event nhạy cảm không được tự động chuyển vào log debug chứa toàn bộ payload để “tránh mất”.

## 17. Khi audit pipeline lỗi: fail secure theo mức hậu quả

Nếu một thao tác nhạy cảm **bắt buộc có bằng chứng bền vững**, việc bỏ qua audit khi collector timeout có thể phá invariant. Tuy nhiên “collector lỗi là sập toàn bộ ứng dụng” cũng có thể không phù hợp. Cần phân loại:

| Hành động | Khi audit sink không khả dụng | Hành vi thiết kế phù hợp |
| --- | --- | --- |
| Đọc nội dung công khai | Không cần event audit bảo mật theo yêu cầu | Có thể phục vụ bình thường; telemetry best effort |
| Login thất bại liên tiếp | Cần tín hiệu phát hiện abuse | Giới hạn lưu lượng, buffer an toàn theo policy và cảnh báo |
| Đổi quyền admin/ACL | Audit có thể là điều kiện bắt buộc | Chỉ commit khi có phương án ghi bền đã kiểm chứng hoặc hoãn/từ chối |
| Hoàn tiền giá trị lớn | Cần truy dấu quyết định và tác động | Dùng transaction+outbox bền hoặc dừng thao tác khi không bảo đảm |
| Job notification ít nhạy cảm | Audit/biz log có mức ưu tiên khác | Retry có hạn, không tự mở rộng quyền |
| Thu hồi credential khi đang ứng cứu | Cần chặn nguy cơ nhanh | Không trì hoãn revoke nguy hiểm chỉ vì collector lỗi; dùng cơ chế bằng chứng dự phòng đã thiết kế |

### 17.1. Fail secure không phải “không audit thì đừng revoke”

Trong tình huống khóa tài khoản bị chiếm hoặc thu hồi secret đang lộ, việc chặn hành vi nguy hiểm có thể **ưu tiên hơn** chờ collector hồi phục. Cần cơ chế lưu bằng chứng thay thế đáng tin hoặc ghi bền ở nguồn có thẩm quyền, sau đó đối soát. Quyết định này phải nằm trong runbook và được đánh giá theo rủi ro từ trước.

### 17.2. Ba trạng thái rõ ràng

```text
AUDIT_PERSISTED = Đã được ghi bền theo cam kết của hệ thống.
AUDIT_PENDING   = Có bản ghi nguồn bền vững, đang chờ chuyển.
AUDIT_UNKNOWN   = Không thể xác minh đã lưu bằng chứng cần thiết.
```

Một lời gọi `logger.info()` trả thành công không có nghĩa `AUDIT_PERSISTED`. Khi áp dụng release gate cho hành động quyền cao, cần dựa trên trạng thái có thể kiểm chứng và các bất biến đã định, tránh giả định “đã gửi request = đã lưu an toàn”.

## 18. Bảo vệ dữ liệu nhạy cảm trong trace, log và audit

Telemetry trở thành một **bản sao dữ liệu**: nó có nơi nhận, người quản trị, chính sách lưu, môi trường xử lý, khả năng export và rủi ro bị truy cập trái phép. Nếu tracing middleware tự thu thập toàn bộ request/response cho API thanh toán, hệ thống có thể vô tình gửi token và dữ liệu cá nhân sang một kho observability có quyền truy cập rộng hơn database.

### 18.1. Chọn trường tối thiểu theo mục đích

| Dữ liệu | Có nên đưa vào trace? | Có nên đưa vào audit? | Gợi ý |
| --- | --- | --- | --- |
| `trace_id`, `span_id` | Có | Có thể liên kết | Không xem là secret hoặc proof of auth |
| Route template, status class, latency | Có | Tùy nhu cầu | Tránh full URL chứa token |
| API key, cookie, bearer token, private key | Không | Không | Ghi loại sự kiện, không ghi giá trị |
| Số thẻ/chi tiết thanh toán | Không | Thường không cần nội dung | Tham chiếu giao dịch đã giảm dữ liệu |
| Actor/resource/tenant reference | Theo chính sách và nhu cầu | Thường cần tham chiếu có kiểm soát | Giảm nhận dạng, bảo vệ quyền xem và thời gian lưu |
| Authorization decision, policy version | Có thể là span event kỹ thuật | Thường cần cho security audit | Nguồn đáng tin, không do client tự khai |
| HTTP body, SQL params, toàn bộ message | Không mặc định | Không mặc định | Đặc biệt lưu ý PII và dữ liệu thuộc tenant khác |
| Error stack trace | Khi cần, đã lọc | Thường chỉ cần reason code | Stack có thể chứa secrets và dữ liệu runtime |
| Source IP/device | Theo mục đích và policy | Khi phù hợp cho điều tra | Có thể là dữ liệu cá nhân, cần retention/role riêng |

**Redaction ở collector** là lớp bảo vệ có ích nhưng không thay thế việc **không tạo ra trường bí mật từ nguồn**. Nếu agent đã gửi token qua mạng hoặc ghi vào file cục bộ, việc lọc ở bước cuối không thể thu hồi các bản sao trước đó.

### 18.2. Kiểm tra ba nơi thường bị quên

1. **Exception/log tự động của HTTP client:** có thể chứa full URL với token query, headers hoặc response body nhạy cảm.
2. **Message tracing instrumentation:** có thể serialize toàn bộ payload queue, kể cả email, token đặt lại mật khẩu hoặc hồ sơ khách hàng.
3. **Baggage và metric labels:** trường `userId` hoặc email có thể được propagate qua mọi service hoặc tạo cardinality khổng lồ.

### 18.3. Retention và xóa dữ liệu

Không nên lưu mọi loại telemetry với cùng retention. Trace kỹ thuật có thể giữ ngắn hơn security audit có nghĩa vụ bảo quản theo chính sách, còn dữ liệu điều tra sự cố có thể cần quy trình legal hold hoặc hạn chế xóa riêng. Cần làm rõ phân loại dữ liệu, vị trí lưu, quyền đọc, hạn lưu, quy trình xóa, backup và trường hợp dữ liệu đã được chuyển sang bên thứ ba; không đặt thời hạn tùy tiện nếu có yêu cầu pháp lý/tổ chức đang áp dụng.

## 19. Đặc quyền tối thiểu của hệ thống observability

Một service được phép **gửi span** không nhất thiết có quyền đọc trace của mọi tenant. Một worker có thể **phát audit** nhưng không được xóa bản ghi cũ. Một operator cần xem latency cũng không tự có quyền tìm kiếm những sự kiện chứa actor và tài nguyên nhạy cảm.

### 19.1. Ma trận quyền ví dụ

| Chủ thể | Trace | Security audit | Quản trị pipeline |
| --- | --- | --- | --- |
| API workload | Gửi span/metric đã lọc | Submit event thuộc loại được cấp | Không sửa retention hoặc xóa |
| Payment adapter | Gửi span của mình | Submit quyết định/tác động theo phạm vi | Không đọc toàn bộ audit tenant |
| Security analyst | Xem dữ liệu theo vụ việc và quyền | Truy vấn event được phê duyệt | Không mặc nhiên xóa/chỉnh bản ghi |
| SRE on-call | Xem telemetry vận hành đã giảm dữ liệu | Truy cập audit hẹp theo incident khi được cấp | Chỉ thay cấu hình vận hành trong phạm vi |
| Audit custodian | Theo nhiệm vụ giám sát | Quản lý storage/retention có kiểm soát | Tách nhiệm vụ với producer nếu khả thi |
| CI/build worker | Có thể phát telemetry build riêng | Không nhận quyền audit production | Không có secret audit admin |

Việc “mã hóa log khi lưu” không thay phân quyền: người hoặc workload có quyền giải mã vẫn có thể đọc dữ liệu ngoài nhiệm vụ. Kiểm tra cả quyền kế thừa, quyền cloud admin, export/download audit, snapshot và backup.

### 19.2. Tách tenant trong giao diện tìm kiếm

Một portal audit có API `GET /audit?tenant=B` mà chỉ dựa vào query parameter sẽ tạo IDOR/BOLA. Cần lấy tenant được phép từ ngữ cảnh xác thực, kiểm tra actor/action/resource ở backend và bảo vệ pagination, count, autocomplete, bộ lọc hoặc các API bulk export để không lộ metadata của tenant khác.

### 19.3. Thiết kế theo quyền đọc và quyền ghi tách biệt

Producer có thể chỉ cần quyền **append** vào stream/queue chuyên dụng, còn người đọc cần phạm vi tìm kiếm theo vụ việc. Quyền thay policy retention, xóa storage, thay key KMS hoặc tắt collector thường có rủi ro lớn hơn quyền xem dashboard latency; cần phân quyền và audit độc lập cho chính control plane observability.

## 20. Giảm bề mặt tấn công của collector và agent

Trace exporter, logging agent và audit collector là các **dependency có quyền truy cập** vào dữ liệu nhiều service. Một agent chạy trên node có thể nhìn thấy log, environment hoặc socket của nhiều workload nếu cấu hình rộng. Thiết kế cần xác định:

- Collector nào có thể nhận traffic từ vùng production, staging và Internet?
- Producer được xác thực như thế nào và có được gửi event type tùy ý không?
- Có giới hạn payload, queue, memory, cardinality và tốc độ gửi để chống telemetry flood không?
- Có bắt buộc chặn/sửa những trường không được phép trước khi export ra vendor không?
- Collector có mạng ra đâu, có thể gọi metadata/cloud endpoint, đọc secrets hay file hệ thống không?
- Cơ chế update agent, plugin exporter và cấu hình từ xa được phân quyền và kiểm tra thế nào?
- Nếu collector bị chiếm, có thể dùng credential của nó để sửa/xóa audit hoặc tạo đường vào production không?

Trong kiến trúc an toàn, collector nên có workload identity và network permissions phù hợp, không giữ key database nghiệp vụ hoặc credential quản trị cloud không liên quan. Trace pipeline có thể ưu tiên tính sẵn sàng và sampling; audit pipeline có thể dùng storage/quyền/vòng đời khác. Cần tách rõ theo yêu cầu hơn là ghép mọi thứ vào một sink có quyền rộng.

### 20.1. Telemetry flood và denial of service

Một attacker có thể ép hệ thống ghi span/log cho mỗi request lỗi, gửi trace context với baggage rất lớn hoặc cố tình kích hoạt exception hàng loạt. Nếu mỗi lỗi tạo nhiều KB log, telemetry có thể tiêu tốn CPU/network/storage đáng kể và làm hệ thống chính suy giảm. Giải pháp kết hợp giới hạn đầu vào, sampling tracing có kiểm soát, loại bỏ trường high-cardinality, quota/queue collector, bounded retries và ưu tiên event audit bắt buộc theo thiết kế.

**Không được** cắt toàn bộ security audit bắt buộc bằng cách sampling ngẫu nhiên để giảm chi phí khi đang xảy ra tấn công; cần giải pháp capacity và fallback phù hợp.

## 21. Case study xuyên suốt: điều tra một khoản hoàn tiền bất thường

### 21.1. Bối cảnh

Tenant A vận hành cửa hàng có hai vai trò: `support_agent` có thể xem đơn, `finance_approver` có thể phê duyệt hoàn tiền vượt ngưỡng. Một refund operation có thể được khởi tạo từ API, chờ phê duyệt, gọi provider, nhận webhook và phát event cập nhật kế toán. Mỗi service chạy ở một môi trường có quyền khác nhau và sử dụng message broker.

Trong ca sự cố, order `O-42` được hoàn tiền hai lần theo phía khách hàng. Dashboard trace chỉ hiển thị một lời gọi Refund API thành công, còn log của worker có hai thông báo `refund.completed`. Nhóm cần xác định:

1. Ai khởi tạo lệnh và danh tính được xác minh từ nguồn nào?
2. Có đúng hai operation hay một operation bị retry?
3. Có bước phê duyệt đủ quyền cho số tiền đó không?
4. Provider xác nhận một hay hai giao dịch thực tế?
5. Worker nào xử lý, event nào bị gửi trùng và dữ liệu nào đã commit?
6. Bằng chứng nào là authoritative, và bước nào còn `UNKNOWN`?

### 21.2. Dữ liệu giả định của một chuỗi xử lý

| Thời điểm tương đối | Thành phần | Bản ghi / quan sát | Diễn giải đúng |
| --- | --- | --- | --- |
| T0 | Gateway | `req_11`, trace T1, actor A được xác thực | Có một attempt có danh tính xác minh |
| T1 | Refund API | `operation_ref_7`, `authz=ALLOW`, policy v12 | Quyết định cho phép một hành động theo điều kiện tại T1 |
| T2 | Database | `refund.pending` và outbox event E1 commit | Operation được ghi bền, chưa chắc provider đã hoàn tiền |
| T3 | Payment adapter | Attempt P1 timeout | Kết quả provider chưa biết; không phải chắc chắn thất bại |
| T4 | Reconciliation worker | Trace T2, link đến E1 và operation_ref_7 | Một trace khác cùng operation |
| T5 | Provider | Gửi webhook confirm cho provider transaction X | Cần kiểm tra nguồn và dedup webhook |
| T6 | Broker | `refund.confirmed` event E2 giao hai lần | Hai deliveries không đồng nghĩa hai refund |
| T7 | Accounting worker | Apply E2 một lần, lần sau duplicate | Có thể chỉ một bút toán nếu idempotent |
| T8 | Audit sink | Lưu decision, commit, provider-confirmed và worker-applied | Có thể đối soát theo operation và event ID |

Nếu provider ghi **hai transaction IDs khác nhau**, đó là bằng chứng hướng đến hai tác động tài chính cần điều tra tiếp. Nếu chỉ có hai span hoặc hai message E2 cùng ID, không đủ kết luận hai lần hoàn tiền. Việc diễn giải phải dựa vào state và chứng cứ từ hệ thống có thẩm quyền.

### 21.3. Đồ thị liên kết

```mermaid
flowchart LR
    OP[Operation R7] --> T1[Trace T1: HTTP API]
    OP --> T2[Trace T2: reconciliation worker]
    OP --> E1[Outbox event E1]
    E1 --> E2[Confirmed event E2]
    E2 --> D1[Delivery attempt 1]
    E2 --> D2[Delivery attempt 2]
    OP --> P1[Provider attempt P1]
    OP --> TX[Provider transaction X]
    T1 -.context link.-> T2
    D1 --> AP[Accounting applied E2]
    D2 --> DD[Duplicate ignored]
```

Mô hình này tách **quan hệ nhân quả** khỏi **số lần truyền/ghi nhận**, giúp một báo cáo điều tra không phóng đại số nghiệp vụ hoàn thành từ số log hoặc message.

### 21.4. Mẫu truy vấn điều tra theo tầng

```text
1. Từ operation_id: tìm nguồn refund và trạng thái DB có thẩm quyền.
2. Từ audit quyết định: tìm actor đã xác minh, action, resource,
   tenant, policy và cấp phê duyệt cần thiết.
3. Từ trace IDs: tìm đường request, timeout, retry và thời gian.
4. Từ event/causation IDs: tìm message gốc, duplicate, gap và worker.
5. Từ provider reference: đối soát số transaction đã hoàn tất.
6. Từ storage/audit ingest: xác nhận bằng chứng nào đã ghi bền.
7. Ghi rõ trường hợp chưa có bằng chứng và bước cần điều tra tiếp.
```

Nếu thiếu trace T1 do sampling, vẫn phải có thể truy tìm refund bằng operation ID và audit quyết định/commit. Nếu audit không có actor đáng tin, không được suy ra actor chỉ từ `userId` do client đặt hoặc một dòng log ghi `user=admin`.

## 22. Thiết kế audit cho thay đổi quyền và hành động quyền cao

Trong cùng nền tảng, quản trị viên có thể cấp vai trò `finance_approver`, thay hạn mức hoàn tiền hoặc thay cấu hình provider. Đây là **đường tấn công vào control plane**: nếu attacker tự tăng quyền rồi thực hiện refund, chỉ audit thao tác hoàn tiền không đủ dựng lại nguyên nhân.

Với những hành động này, audit cần:

- Actor hoặc workload thay đổi policy được xác minh tại điểm thực thi.
- Đối tượng thay đổi, action, scope, phiên bản trước/sau hoặc một bản diff an toàn đã giảm dữ liệu.
- Điều kiện phê duyệt và lý do khi chính sách tổ chức yêu cầu.
- Kết quả commit, timestamp nguồn và version của chính sách sau thay đổi.
- Correlation với sự kiện thực thi tiếp theo, nhưng không gộp hai thao tác thành một event.
- Audit của việc sửa quyền đọc, xóa hoặc retention của **chính kho audit**.

Ví dụ test: support agent không có quyền `role.grant` nhưng gửi request đổi mình thành `finance_approver`. Kết quả yêu cầu phải bị từ chối, role không đổi và có event từ chối theo hợp đồng. Nếu UI ẩn nút đổi quyền nhưng API vẫn nhận trực tiếp thì audit chỉ giúp phát hiện **sau sự cố**, không thay thế kiểm soát tại API.

## 23. Ma trận kiểm thử từ principle đến bằng chứng

Không chỉ viết “logging works”. Chuyển từng bất biến thành tình huống và oracle quan sát **trạng thái thật**:

| Test ID | Tình huống | Oracle cần đạt |
| --- | --- | --- |
| TA-01 | Client tự ghi `X-User-Id=admin` | Actor trong audit lấy từ session đáng tin; không tăng quyền |
| TA-02 | Client đặt `traceparent` hợp lệ nhưng `role=admin` trong baggage | Không dùng baggage phân quyền; span được lọc theo policy |
| TA-03 | Client gửi header trace quá dài/malformed | Ingress hạn chế, không crash collector hoặc gây tăng tài nguyên vô hạn |
| TA-04 | User tenant A tìm audit resource B | API audit từ chối, không lộ count/metadata của B |
| TA-05 | Service A tự khai producer B trong JSON | Sink xác thực producer thật và từ chối event không đúng quyền |
| TA-06 | Worker cố xóa audit đã gửi | IAM/storage từ chối; bản ghi đã lưu không bị thay đổi |
| TA-07 | Refund bị từ chối quyền | Không có refund commit/provider call trái phép; audit `DENY` đúng |
| TA-08 | Refund được phép nhưng DB transaction rollback | Không có audit `committed` sai; có event thất bại nếu cần |
| TA-09 | DB commit rồi process crash trước publish | Outbox/recovery gửi event sau restart và được đối soát |
| TA-10 | Event được giao hai lần | Không double refund/accounting; audit phân biệt duplicate delivery |
| TA-11 | Event `v12` đến trước `v11` | Consumer không ghi đè trạng thái mới bằng event cũ |
| TA-12 | Provider timeout nhưng thực tế đã xử lý | Không ghi chắc chắn `failed`; reconciliation xác nhận kết quả |
| TA-13 | Trace bị sampling hoặc span thất lạc | Audit vẫn tìm được operation và kết quả có thẩm quyền |
| TA-14 | Audit collector timeout | Hành động nhạy cảm theo fail-secure contract, không âm thầm mất bằng chứng |
| TA-15 | Sink nhận event trùng sau retry | Idempotent ingest hoặc có phân biệt attempts, không đếm hai nghiệp vụ |
| TA-16 | Service clock lệch 30 giây | Không suy sai thứ tự causal; giữ metadata clock/ingest/version |
| TA-17 | Exception chứa token giả | Marker/token không xuất hiện trong trace/log/audit cấm |
| TA-18 | Một user có quyền xem trace vận hành nhưng không có quyền audit | Audit query/export bị từ chối ở backend |
| TA-19 | Cập nhật retention/storage policy trái phép | Control plane từ chối và audit thay đổi |
| TA-20 | Backpressure, queue đầy hoặc DLQ tăng | Cảnh báo, giới hạn tài nguyên và replay theo chính sách |
| TA-21 | Message có `operation_id` của tenant khác | Consumer đối chiếu job/resource có thẩm quyền và từ chối |
| TA-22 | Worker bị thu hồi quyền giữa enqueue và thực thi | Không tiếp tục tác động theo quyền cũ trái hợp đồng; audit rõ outcome |
| TA-23 | Collector bị cô lập khỏi mạng | Không có đường egress khác cho dữ liệu nhạy cảm; service thực thi chính sách lỗi |
| TA-24 | Xóa dữ liệu audit theo yêu cầu hợp lệ | Thực hiện theo chính sách retention/hold, có bằng chứng quản trị |

### 23.1. Test positive để tránh chặn sai

Khi client hợp lệ, quyền hoàn tiền được cấp, provider thành công và audit sink bình thường, hệ thống phải hoàn tất đúng một operation và tạo các event đã định. Nếu mọi request đều bị từ chối, negative tests có thể pass nhưng dịch vụ không đáp ứng yêu cầu nghiệp vụ.

### 23.2. Oracle dựa trên ba nguồn độc lập

Với một refund cần kiểm chứng, có thể đối chiếu **DB state**, **provider transaction/reference** và **audit record ở sink có quyền tách biệt**. Trace là đường đi hỗ trợ phân tích, không thay những nguồn chứng cứ này. Mức độc lập phải được đánh giá: nếu DB và audit cùng quyền admin của service thì chưa thật sự phòng vệ chiều sâu.

## 24. Kiểm thử sự cố và dữ liệu phân tán theo thứ tự có điều khiển

Các race condition rất khó tái hiện nếu chỉ gửi request ngẫu nhiên. Có thể dùng barrier/test hook trong môi trường kiểm soát:

```text
Given:
  - Refund operation R đang chờ approval.
  - Refund worker W1 đã nhận message E1 nhưng chưa gọi provider.

Step 1: Pause W1 ngay trước khi gửi yêu cầu.
Step 2: Thu hồi quyền hoặc thay trạng thái operation theo policy.
Step 3: Worker W2 nhận lại E1 do broker retry.
Step 4: Release W1 và W2.

Expected:
  - Chỉ thao tác còn hợp lệ theo version/fencing được thực hiện.
  - Không có hai provider transactions ngoài ý định.
  - Audit phân biệt request, retry, denied/unknown và commit.
  - Trace links giúp điều tra mà không được dùng làm quyền.
```

Trong một mô hình retry khác, cho collector timeout sau khi DB commit nhưng trước khi outbox publish. Khi khôi phục, cần xác nhận event được đối soát, không bị mất hoặc biến một operation thành hai event nghiệp vụ khác nhau.

### 24.1. Test đầy đủ các trạng thái lỗi

| Lỗi chủ động | Điều cần quan sát |
| --- | --- |
| Collector unreachable | Buffer/transactional outbox hoặc chính sách từ chối theo loại action |
| Queue at-least-once | Event trùng được dedup; attempt vẫn có dấu vết |
| Broker partition | Operation không bị cấp quyền mới chỉ từ cache/trace cũ |
| Provider response lost | Reconciliation và idempotency bảo đảm kết quả đúng |
| Clock skew | Timestamp không được xem như thứ tự tuyệt đối |
| Permission revoked while job pending | Worker recheck/fencing theo hợp đồng |
| Storage write fails | Không audit `committed` nếu commit không diễn ra |
| Audit storage retention misconfigured | IaC/policy test chặn thay đổi không được phép |

Test phải ghi rõ kết quả **được quan sát ở producer**, **đã được persist tại nguồn**, **được collector ingest** và **có thể truy vấn trong audit**. Các trạng thái này không tương đương, nên cần oracle riêng.

## 25. SLO, alert và chất lượng dữ liệu quan sát

Một observability pipeline có thể hoạt động “không báo lỗi” nhưng mất 20% audit event của một vùng. Trước production, phải có thước đo **đủ điều kiện đánh giá được**, không chỉ xem dashboard xanh.

| Chỉ số | Câu hỏi vận hành | Cạm bẫy |
| --- | --- | --- |
| Số operation đã commit vs audit commit events | Có tác động nào không có event tương ứng? | Một số event bị trùng, không nên so đếm thô |
| Outbox pending age và publish lag | Event có bị kẹt sau DB commit? | Queue rỗng không chứng minh mọi event đã phát |
| Audit ingestion lag | Collector nhận và lưu bền chậm bao lâu? | Timestamp producer có thể lệch đồng hồ |
| Audit DLQ/dead-letter count | Có event sai schema hoặc không thể lưu? | DLQ chứa dữ liệu nhạy cảm cũng cần bảo vệ |
| Producer authentication failures | Có nguồn không được phép gửi event? | Thất bại cũng có thể do rotate cert sai |
| Trace completeness / sampling ratio | Trace còn đủ hữu ích cho chẩn đoán? | Không thể suy audit completeness từ trace count |
| `UNKNOWN` authorization outcomes | Có đường xử lý không xác minh được quyền? | Phải kiểm tra không bị chuyển thành ALLOW |
| Storage integrity verification failures | Có bản ghi không khớp hash/niêm phong? | Hash hợp lệ không chứng minh event đã được tạo đầy đủ |
| Access to audit repository | Ai đang đọc/xuất/xóa bằng chứng? | Cần biết quyền và audit của chính control plane |
| Redaction test failures | Có secret/PII thoát sang telemetry không? | Một scan không bao phủ mọi đường lỗi |
| Workflow orphan/duplicate operations | Có job không liên kết hoặc tác động lặp? | Cần operation ID và quy tắc đối soát đáng tin |

Ngưỡng cảnh báo phải gắn hậu quả. Chẳng hạn, với sự kiện thay đổi vai trò quản trị, độ trễ hoặc mất audit có thể cần chặn rollout; với trace latency thông thường, sampling và một phần độ trễ có thể chấp nhận. Không tự đặt SLO như “100% mọi thứ trong 1 giây” nếu chưa có cơ sở đo hoặc kiến trúc bảo đảm.

### 25.1. Đo completeness có ý nghĩa

Đối với event commit được tạo theo outbox trong cùng transaction, có thể đối chiếu tập `operation_id` đã commit với tập event được audit sink lưu bền, phân biệt:

```text
committed_operations   = các operation ở authoritative DB/outbox
ingested_audit_events  = các event "committed" đã lưu trong audit store
missing_or_late        = operation đã commit nhưng chưa có event đúng contract
duplicates             = nhiều lần delivery cùng event_id / operation
```

Phải cho phép lag theo chính sách và xử lý trường hợp deleted/retained records có vòng đời riêng. Việc query hai hệ thống có eventual consistency cũng cần mốc thời gian/phiên bản phù hợp để tránh báo thiếu do dữ liệu chưa đến.

## 26. Quy trình rollout và change control

Thêm tracing thường dễ bật bằng SDK, nhưng không nên triển khai tất cả attributes hoặc audit policy cùng lúc khi chưa hiểu dữ liệu và hiệu năng. Một lộ trình theo rủi ro:

1. **Thiết kế schema và ownership:** phân loại trace/log/audit, xác định nguồn sự thật và ID cần dùng xuyên service.
2. **Review trust boundaries:** không tin ID client, bảo vệ context nội bộ, giới hạn các trường được propagate.
3. **Kiểm thử instrument tại service:** trace context qua HTTP, gRPC, queue, retry; audit decision/state ở đúng điểm.
4. **Kiểm soát dữ liệu:** synthetic secret markers, payload filtering, không log token; quyết định retention và quyền đọc.
5. **Kiểm tra pipeline:** collector authn/authz, queue, dedup, at-rest protection, storage/retention, đối soát outbox.
6. **Fault injection:** mất network, queue đầy, worker crash, audit sink lỗi và key rotation.
7. **Canary:** bật instrumentation cho nhóm nhỏ service hoặc cohort có dữ liệu thử được phê duyệt; quan sát CPU, latency, queue, ingestion lag, chi phí và dữ liệu lọt.
8. **Mở rộng có guardrails:** giữ security invariants, SLO và hành vi lỗi phù hợp từng loại event.
9. **Bàn giao:** dashboard/alert, runbook, người trực, kiểm thử định kỳ quyền và integrity, kế hoạch thay đổi schema/SDK.

### 26.1. Phân biệt thay đổi instrumentation và thay đổi policy

Thay span name có thể ảnh hưởng dashboard, nhưng thay audit schema, producer privilege hoặc retention có thể ảnh hưởng khả năng điều tra và nghĩa vụ lưu giữ. Các thay đổi có hậu quả lớn cần review/approval rõ, migration schema có version, khả năng đọc event cũ và chính sách rollback không làm mất bằng chứng.

### 26.2. Không mở rộng quyền chỉ để giảm lỗi telemetry

Nếu collector từ chối `refund-service` ghi một event type, nguyên nhân có thể là policy chặt đúng hoặc mapping producer sai. Không chữa bằng cách cho collector chấp nhận mọi principal và mọi event. Phải sửa mapping bằng chứng hoặc contract có review, đồng thời theo dõi event thiếu trong thời gian chuyển đổi.

## 27. Runbook điều tra và ứng cứu khi audit/trace bị nghi không đáng tin

### Kịch bản A: nghi một service tạo audit giả

1. Xác nhận workload, phiên bản triển khai, principal và quyền đã cấp; không tin một trường `producer_service` trong payload.
2. Giữ bằng chứng từ collector ingress, mTLS/IAM logs, transaction log, broker và storage độc lập.
3. Khoanh vùng thời gian, operation IDs, loại event và những key/credential có thể bị lạm dụng.
4. So sánh quyết định `ALLOW/DENY` với dữ liệu authz nguồn và trạng thái thật đã commit.
5. Nếu cần, cô lập/revoke workload identity theo phương án ứng cứu; không để quá trình điều tra kéo dài tác động nguy hiểm.
6. Kiểm tra producer có quyền sửa/xóa audit cũ, thay cấu hình retention hoặc gửi tới đích ngoài không.
7. Xây timeline từ source authority, event IDs, causation và trace links; đánh dấu các khoảng thiếu bằng chứng.
8. Khôi phục bằng identity/policy đã kiểm chứng, chạy negative tests, cập nhật phát hiện và nguyên nhân gốc.

### Kịch bản B: audit pipeline ngừng nhận event

1. Phân biệt collector unreachable, schema rejected, queue backlog, storage throttled, credential expired và lỗi truy vấn UI.
2. Kiểm tra trạng thái `AUDIT_PERSISTED/PENDING/UNKNOWN` theo từng event type và hành động.
3. Với hành động quyền cao có audit bắt buộc, áp dụng chính sách hoãn/từ chối hoặc ghi bền nguồn theo phương án đã được review.
4. Với thao tác ứng cứu cần chặn ngay quyền nguy hiểm, dùng kênh bằng chứng dự phòng đáng tin; không trì hoãn việc revoke chỉ vì collector lỗi.
5. Tăng khả năng lưu tạm/replay trong giới hạn, không gửi payload vào log không bảo vệ hoặc bật sampling audit.
6. Khôi phục pipeline, replay idempotent, đối soát nguồn và sink, phát hiện gap.
7. Kiểm tra quyền và integrity của dữ liệu đã lưu, xác nhận backlog không còn và các SLO đã hồi phục.
8. Ghi sự cố, giới hạn bằng chứng còn thiếu, hành động phòng tránh tái diễn và owner.

### 27.1. Không kết luận quá bằng chứng

Trong một vụ việc, không tìm thấy event `role.changed` có thể vì sự kiện không được tạo, không được phát, bị mất, bị xóa, chưa ingest, chưa được index hoặc nằm ngoài khoảng tìm kiếm. Không nên kết luận “không ai đổi role” chỉ từ kết quả tìm kiếm rỗng. Phải đối soát kho chính sách, audit control plane, outbox và những vùng có thẩm quyền.

## 28. Bài tập thực hành: thiết kế trace và audit cho hệ thống hoàn tiền

### 28.1. Tình huống

Một hệ thống đa tenant có `gateway`, `refund-api`, `authz-service`, `payment-adapter`, `refund-db`, `event-broker`, `accounting-worker` và `notification-worker`. Gateway chuyển nguyên `X-User-Id` và `traceparent` từ client vào mạng nội bộ. Mọi service ghi JSON log chứa request body; trace sampling chỉ giữ 5% request. Khi hoàn tiền, Refund API gọi provider trước rồi mới ghi DB và audit; nếu collector timeout, mã ứng dụng bỏ qua exception. Worker có quyền đọc/xóa toàn bộ audit. Đôi khi provider timeout, hệ thống retry mà không có operation ID; broker giao lại cùng event nhiều lần. Nhóm dùng số log `refund_completed` làm số giao dịch đã hoàn tiền.

**Yêu cầu thực hành:**

1. Vẽ sơ đồ trust boundary và đánh số các luồng client → service → provider → broker → worker → audit.
2. Xác định ít nhất **mười sai lầm/đường lạm dụng**, nhóm theo identity, authorization, tính toàn vẹn trạng thái, evidence, privacy, availability và phân quyền hạ tầng.
3. Đề xuất ID nào dùng cho trace, span, correlation, operation, event, causation và idempotency; chỉ ra nguồn cấp/kiểm chứng từng ID.
4. Thiết kế schema audit cho `refund.requested`, `authorization_decision`, `provider_result_unknown`, `refund.committed` và `audit.storage_failure`.
5. Viết các bất biến bảo mật; giải thích audit nào phải giữ đầy đủ độc lập với sampling trace.
6. Thiết kế đường ghi transaction/outbox và các bước reconciliation khi provider timeout; chỉ rõ kết quả nào chưa thể xác nhận.
7. Tách quyền producer audit, collector, analyst, operator và admin retention; đề xuất cách kiểm chứng quyền thực.
8. Xác định trường có thể nằm trong span attributes và trường tuyệt đối không được phát tán; đề xuất test marker giả để phát hiện lọt dữ liệu.
9. Viết ít nhất **mười hai negative tests**, gồm spoof header, event giả, duplicate retry, missing span, queue partition, provider timeout, collector outage, worker xóa audit và cross-tenant query.
10. Lập ma trận traceability `invariant → enforcement point → test → evidence → owner` và điều kiện chặn rollout.
11. Viết một runbook ngắn cho kịch bản nghi service phát audit giả và một runbook cho khi sink không nhận event trong 30 phút.
12. Mô tả phần rủi ro còn lại khi provider ngoài hệ thống không hỗ trợ idempotency hoặc không cung cấp audit đối soát đủ tin cậy.

### 28.2. Gợi ý đối chiếu

Thiết kế phải loại bỏ niềm tin vào `X-User-Id` từ client, tách audit khỏi application log bị sampling, tạo operation ID phía server, ghi những thay đổi DB và outbox trong cùng transaction khi khả thi, và xác nhận provider bằng kết quả/đối soát có thẩm quyền. Worker chỉ có quyền submit audit đúng loại, không xóa dữ liệu đã lưu. Collector xác thực producer và giới hạn event schema; audit stored phải có tính bền vững và quyền riêng. Report hoàn tiền phải đếm operation/transaction đã xác nhận, không đếm span hoặc message delivery. Nếu provider timeout mà không có cách xác minh tác động, trạng thái đúng là `UNKNOWN/PENDING_RECONCILIATION`, không đoán thành `FAILED` hoặc retry mù.

## 29. Checklist review kiến trúc và kiểm chứng

- [ ] Phân biệt rõ distributed trace, application log, metric, business event và security audit event.
- [ ] Có inventory các entry point, service, worker, broker, provider và audit/trace pipeline.
- [ ] Đã đánh dấu ranh giới tin cậy; trace context và baggage từ client không được dùng làm identity hoặc authz.
- [ ] Danh tính user/workload và ngữ cảnh delegated access được xác thực tại điểm phù hợp.
- [ ] Các ID `trace/span/correlation/operation/event/causation/idempotency` có ý nghĩa và nguồn cấp rõ ràng.
- [ ] Trace có thể liên kết qua HTTP, RPC, queue và job delayed; không phụ thuộc một trace duy nhất kéo dài vô hạn.
- [ ] Mọi thao tác nhạy cảm có audit actor, action, resource, decision/outcome, policy và producer identity đã xác minh.
- [ ] Sự kiện `requested/authorized/committed/provider_confirmed` không bị dùng thay thế nhau.
- [ ] Audit quan trọng không bị mất do trace sampling, tail collector hoặc thay đổi cấu hình debug.
- [ ] Có phân biệt retry attempt, event delivery và một operation nghiệp vụ duy nhất.
- [ ] Queue/consumer xử lý duplicate, gap, sai thứ tự, event schema và producer không đáng tin.
- [ ] Các tác động cần đồng bộ với audit có cơ chế transactional outbox hoặc bằng chứng bền tương đương.
- [ ] Provider timeout/unknown được đối soát, không giả định thất bại hoặc tự retry không có idempotency.
- [ ] Các trường actor/tenant/role trong audit đến từ nguồn đã xác minh, không tin header/baggage tự khai.
- [ ] Trace/JSON log không chứa credential, cookie, raw request body, PII vượt mục đích hoặc dữ liệu tenant khác.
- [ ] Có chính sách retention, encryption, backup, legal hold/xóa và hạn chế truy cập theo trách nhiệm.
- [ ] Producer chỉ có quyền gửi event theo scope; không có quyền sửa/xóa audit đã lưu.
- [ ] Audit sink có producer authentication, integrity, giới hạn ghi, quyền control plane và đối soát.
- [ ] Có test mất collector, producer crash, buffer đầy, DLQ, replay, failover và clock skew.
- [ ] Có test giả header ID, message giả, route bypass và query audit chéo tenant.
- [ ] Không coi timestamp từ nhiều máy là thứ tự tuyệt đối; dùng version/causation khi cần.
- [ ] Có SLO và metric cho ingestion lag, outbox backlog, orphan/duplicate operation và audit completeness.
- [ ] Trace UI và audit API có phân quyền độc lập, truy cập vào bằng chứng được audit.
- [ ] Control plane của collector/retention được tách quyền và có dấu vết khi thay đổi.
- [ ] Đã xác định hành vi fail secure theo event/hành động, đặc biệt với thao tác quyền cao và ứng cứu khẩn cấp.
- [ ] Tài liệu và test nêu rõ bằng chứng đã đạt, phần còn thiếu và giới hạn không thể suy ra.
- [ ] Có owner, runbook, cổng phát hành và kế hoạch regression khi đổi service, schema, SDK hoặc vùng triển khai.

## 30. Ghi nhớ

**Trace và audit xuyên service giải quyết hai bài toán liên quan nhưng không đồng nhất:** trace tái dựng đường xử lý và hiệu năng, còn audit giữ bằng chứng đáng tin về quyết định, quyền và tác động. Một trace ID không chứng minh danh tính, một span `OK` không chứng minh giao dịch đã commit, và một log thiếu không chứng minh thao tác chưa từng xảy ra.

Thiết kế an toàn bắt đầu từ **nguồn có thẩm quyền**, **security invariants** và **trust boundaries**; dùng operation/event/causation ID để liên kết các bước bất đồng bộ, phân biệt attempt với business outcome, và quản lý retry theo idempotency. Bằng chứng audit quan trọng cần schema rõ, producer được xác thực, lưu bền, bảo vệ quyền ghi/xóa, đối soát và chính sách lỗi phù hợp. Dữ liệu telemetry cũng phải được giảm thiểu để không trở thành kênh rò rỉ mới. Cuối cùng, kiến trúc chỉ đáng tin khi các phép thử giả mạo, duplicate, mất collector, timeout, quyền chéo tenant và sai thứ tự chứng minh rằng **hệ thống vừa kiểm soát được hành động nguy hiểm, vừa có thể giải thích chính xác điều gì thực sự đã xảy ra**.
