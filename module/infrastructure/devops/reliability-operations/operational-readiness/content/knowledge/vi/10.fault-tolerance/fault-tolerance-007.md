# Đảm bảo xử lý lặp không gây tác dụng phụ ngoài dự kiến (idempotency)

Trong hệ thống phân tán, một yêu cầu có thể được gửi nhiều lần dù người dùng chỉ thực hiện một thao tác. Client có thể timeout sau khi server đã ghi dữ liệu; gateway có thể retry khi không nhận được phản hồi; message broker có thể giao lại thông điệp sau khi consumer xử lý xong nhưng chưa kịp xác nhận; worker có thể khởi động lại giữa một quy trình. Nếu mỗi lần nhận lại đều tạo tác dụng phụ mới, người dùng có thể bị tính tiền nhiều lần, đơn hàng bị tạo trùng hoặc cùng một thông báo được gửi lặp.

Idempotency (tính lặp an toàn) là thuộc tính giúp một thao tác có thể được thực hiện lại mà không làm thay đổi kết quả nghiệp vụ ngoài dự kiến sau lần thực hiện hợp lệ đầu tiên. Đây là một phần quan trọng của khả năng chịu lỗi: hệ thống có thể retry, phát lại hoặc xử lý lại công việc khi có lỗi mạng và tiến trình mà vẫn bảo vệ tính toàn vẹn dữ liệu.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, đội ngũ đánh giá mức sẵn sàng vận hành từ quyền sở hữu, SLI/SLO và năng lực hệ thống đến cảnh báo, runbook và ứng phó sự cố. Bài học này giải thích cách thiết kế idempotency cho API, giao dịch và message consumer; cách lưu khóa và trạng thái xử lý; cách phối hợp với transaction, outbox/inbox và dịch vụ bên ngoài; đồng thời kiểm chứng hành vi lặp bằng thử nghiệm và bằng chứng cho Operational Readiness Review (ORR).

## 1. Idempotency giải quyết vấn đề gì?

Hãy xét một thao tác đặt hàng. Người dùng nhấn nút “Đặt hàng”, client gửi request tới API. Database đã commit đơn hàng nhưng phản hồi bị mất trên đường truyền. Client không biết thao tác đã thành công hay chưa và gửi lại request. Nếu server tạo một đơn mới cho mỗi request, một ý định mua hàng sẽ tạo ra hai đơn.

Một tình huống tương tự xảy ra với thanh toán: payment provider đã nhận yêu cầu và trừ tiền, nhưng kết nối bị timeout trước khi hệ thống nhận kết quả. Nếu worker gửi lại yêu cầu như một giao dịch mới, khách hàng có thể bị tính tiền lần thứ hai.

Idempotency giúp xử lý các tình huống không chắc chắn như:

- Client retry sau timeout hoặc mất kết nối.
- API gateway, service mesh hoặc SDK tự động retry.
- Người dùng nhấn nút nhiều lần hoặc mở nhiều tab.
- Message broker giao lại message sau khi consumer chưa ack.
- Worker bị restart sau khi thực hiện side effect nhưng trước khi ghi nhận hoàn tất.
- Job định kỳ chạy lại do scheduler không biết lần trước đã kết thúc hay chưa.
- Một quy trình phục hồi hoặc replay sự kiện được thực hiện lại.

Mục tiêu là bảo đảm các lần thử lại cùng đại diện cho một ý định nghiệp vụ không tạo ra nhiều kết quả hoặc tác dụng phụ không mong muốn.

### Định nghĩa theo góc nhìn nghiệp vụ

Một thao tác idempotent có thể được gọi nhiều lần với cùng định danh thao tác mà kết quả nghiệp vụ quan sát được vẫn tương đương với một lần thực hiện hợp lệ.

Ví dụ:

- Gửi lại yêu cầu “đặt đơn với idempotency key K” chỉ tạo một đơn hàng.
- Consumer nhận lại cùng event ID chỉ cập nhật trạng thái nghiệp vụ một lần.
- Gửi lại yêu cầu thanh toán với cùng khóa idempotency tới provider không tạo giao dịch thu tiền mới.
- Lệnh đặt trạng thái tài nguyên thành SUSPENDED nhiều lần không tạo thêm các lần chuyển trạng thái có tác dụng phụ.

Idempotency không có nghĩa mọi câu lệnh được thực thi đúng một lần. Request, message hoặc code path có thể được xử lý nhiều lần; hệ thống bảo vệ để tác dụng phụ nghiệp vụ chỉ được áp dụng một lần cho cùng một ý định.

## 2. Phân biệt idempotency với retry và exactly-once

Ba khái niệm thường xuất hiện cùng nhau nhưng giải quyết các vấn đề khác nhau:

- **Retry:** gửi lại một thao tác khi kết quả chưa rõ hoặc lỗi có thể tạm thời.
- **Idempotency:** bảo đảm việc thực hiện lại cùng một thao tác không tạo thêm tác dụng phụ nghiệp vụ.
- **Exactly-once effect:** mục tiêu một tác dụng phụ nghiệp vụ chỉ được ghi nhận một lần trong phạm vi đã xác định. Trong hệ thống phân tán, điều này thường được xây dựng bằng deduplication, transaction và giao thức phối hợp; không thể mặc định rằng mạng hoặc message broker tự bảo đảm toàn bộ quy trình chạy đúng một lần.

Nhiều hệ thống message cung cấp giao nhận **at-least-once**: message có thể được giao lại nếu broker không nhận được acknowledgement. Đây là lựa chọn giúp giảm nguy cơ mất message nhưng yêu cầu consumer xử lý trùng an toàn.

Một số hệ thống chọn **at-most-once delivery**, trong đó message có thể bị mất nhưng không được giao lại sau một số thời điểm. Điều này không tự động bảo đảm nghiệp vụ chính xác; nó chỉ thay đổi đánh đổi giữa mất message và giao trùng.

Vì vậy, không nên tuyên bố “exactly once” cho toàn bộ quy trình chỉ vì broker có tính năng exactly-once trong một phạm vi cụ thể. Cần xác định ranh giới bảo đảm: trong một database transaction, trong một topic/partition, giữa producer và broker, hay xuyên qua một dịch vụ thanh toán bên ngoài.

### Thao tác vốn đã idempotent và thao tác cần bảo vệ thêm

| Thao tác | Hành vi thường thấy | Điểm cần xem xét |
|---|---|---|
| Đặt một tài nguyên về trạng thái đã xác định | Có thể idempotent nếu chỉ ghi trạng thái đích | Audit event, notification hoặc timestamp có thể vẫn lặp |
| Đọc dữ liệu | Thường không tạo side effect nghiệp vụ | Có thể phát sinh billing, audit hoặc rate limit |
| Tạo đơn hàng | Thường không idempotent nếu mỗi request tạo ID mới | Cần khóa theo ý định đặt hàng |
| Thu tiền | Không an toàn nếu retry tạo giao dịch mới | Cần provider idempotency key hoặc đối soát |
| Gửi email/SMS | Có thể gửi trùng khi retry | Cần deduplication hoặc chấp nhận semantics gửi ít nhất một lần |
| Cộng điểm/tăng số dư | Không idempotent nếu áp dụng phép cộng nhiều lần | Cần transaction ledger hoặc operation ID duy nhất |
| Consumer xử lý event | Có thể chạy lại sau redelivery | Cần inbox/deduplication cùng cập nhật nghiệp vụ nguyên tử |

Một HTTP method được định nghĩa là idempotent ở mức semantics không có nghĩa mọi implementation đều không tạo side effect phụ. Ví dụ, gọi PUT nhiều lần có thể giữ cùng trạng thái tài nguyên nhưng vẫn phát nhiều email nếu ứng dụng gửi thông báo mỗi lần mà không kiểm soát.

## 3. Xác định một ý định nghiệp vụ và tạo idempotency key

Idempotency key là định danh duy nhất cho một ý định nghiệp vụ. Client tạo khóa khi bắt đầu thao tác và giữ nguyên khóa đó cho mọi lần retry của cùng thao tác.

### Quy tắc tạo khóa

- Khóa cần đủ ngẫu nhiên hoặc duy nhất để tránh trùng giữa các ý định độc lập.
- Một ý định mới phải dùng khóa mới, kể cả khi payload giống ý định trước.
- Retry của cùng ý định phải dùng lại đúng khóa ban đầu.
- Khóa cần được giới hạn theo tenant, người dùng hoặc phạm vi nghiệp vụ phù hợp.
- Không dùng giá trị dễ đoán như số thứ tự đơn hàng đơn giản nếu khóa có thể bị đoán hoặc va chạm.
- Không đưa thông tin nhạy cảm trực tiếp vào khóa.

Client thường tạo UUID hoặc một giá trị ngẫu nhiên đủ mạnh. Server không nên dựa vào việc payload giống nhau để kết luận hai request là cùng một ý định: người dùng có thể hợp lệ đặt hai đơn hàng giống hệt nhau.

### Scope của khóa

Khóa cần có phạm vi xác định. Một định danh phù hợp thường kết hợp:

- Tenant hoặc chủ thể đã xác thực.
- Tên thao tác hoặc endpoint nghiệp vụ.
- Idempotency key do client cung cấp.

Ví dụ, cùng chuỗi key K1 được dùng bởi hai tenant khác nhau không nên làm hai tenant chia sẻ kết quả hoặc trạng thái xử lý. Tương tự, một key dùng cho thao tác tạo đơn không nên vô tình trùng với key của thao tác hoàn tiền.

### Gắn khóa với fingerprint của request

Server nên lưu fingerprint của nội dung request đã chuẩn hóa cùng khóa idempotency. Khi cùng khóa được gửi lại:

- Nếu payload tương đương payload ban đầu, trả lại kết quả đã lưu hoặc trạng thái đang xử lý.
- Nếu payload khác, từ chối vì client đang dùng lại khóa cho một ý định khác.

Fingerprint có thể được tạo từ các trường nghiệp vụ có ý nghĩa sau khi chuẩn hóa. Không nhất thiết hash toàn bộ raw JSON vì thứ tự field, format hoặc metadata không liên quan có thể khác nhau. Cần xác định rõ trường nào làm thay đổi ý nghĩa giao dịch.

Không lưu raw payload chứa dữ liệu nhạy cảm nếu không cần thiết. Nếu dùng hash, cần chọn cách chuẩn hóa và thuật toán phù hợp; hash không thay thế kiểm soát truy cập và bảo vệ dữ liệu gốc.

## 4. Lưu trạng thái idempotency một cách nguyên tử

Khóa chỉ có tác dụng khi server có thể ghi nhận việc sử dụng nó và ngăn hai request đồng thời cùng thực hiện side effect. Kiểm tra “đã tồn tại chưa?” rồi mới insert mà không có ràng buộc duy nhất là không an toàn: hai request có thể cùng đọc thấy chưa có bản ghi và cả hai cùng thực hiện.

### Bản ghi idempotency

Một bản ghi có thể gồm:

| Trường | Mục đích |
|---|---|
| scope/tenant | Phạm vi sở hữu khóa |
| operation | Loại thao tác nghiệp vụ |
| key | Idempotency key |
| request fingerprint | Xác nhận cùng ý định, phát hiện tái sử dụng sai |
| status | IN_PROGRESS, SUCCEEDED, FAILED_FINAL hoặc trạng thái đã định nghĩa |
| resource/result reference | Tài nguyên hoặc kết quả đã tạo |
| response metadata | Thông tin cần để trả lại phản hồi tương đương |
| created_at/updated_at | Theo dõi thời gian và phục hồi |
| expires_at | Thời điểm có thể dọn bản ghi theo retention policy |
| owner/version | Hỗ trợ điều tra và quản lý schema khi cần |

Tổ hợp (scope, operation, key) cần được bảo vệ bằng unique constraint hoặc cơ chế tương đương trong kho lưu trữ có tính nhất quán phù hợp.

### Quy trình xử lý cơ bản

1. Xác thực caller và kiểm tra quyền.
2. Kiểm tra định dạng và giới hạn của idempotency key.
3. Tạo fingerprint từ các trường nghiệp vụ đã chuẩn hóa.
4. Thử tạo bản ghi IN_PROGRESS bằng thao tác có tính duy nhất.
5. Nếu tạo thành công, request hiện tại trở thành owner xử lý.
6. Nếu khóa đã tồn tại, đọc trạng thái và fingerprint.
7. Nếu fingerprint khác, trả lỗi tái sử dụng key sai.
8. Nếu đã thành công, trả kết quả đã lưu.
9. Nếu đang xử lý, trả trạng thái phù hợp hoặc chờ theo chính sách.
10. Ghi kết quả và side effect trong ranh giới transaction thích hợp.

### Minh họa bảng lưu khóa

Ví dụ SQL minh họa cho cấu trúc dữ liệu; kiểu dữ liệu, index và transaction cần điều chỉnh theo database:

~~~sql
CREATE TABLE idempotency_records (
    scope_id          VARCHAR(128) NOT NULL,
    operation_name    VARCHAR(128) NOT NULL,
    idempotency_key   VARCHAR(200) NOT NULL,
    request_hash      VARCHAR(128) NOT NULL,
    status            VARCHAR(32) NOT NULL,
    resource_id       VARCHAR(128),
    response_code     INTEGER,
    response_body     TEXT,
    created_at        TIMESTAMP NOT NULL,
    updated_at        TIMESTAMP NOT NULL,
    expires_at        TIMESTAMP,
    PRIMARY KEY (scope_id, operation_name, idempotency_key)
);
~~~

Không nhất thiết lưu toàn bộ response body. Có thể chỉ lưu resource ID và tạo lại response tương đương từ trạng thái nghiệp vụ. Nếu lưu response, cần xem xét dữ liệu nhạy cảm, kích thước, retention và quyền truy cập.

### Trạng thái IN_PROGRESS

Khi request đầu tiên vẫn đang xử lý, request trùng có thể đến. Hệ thống cần một hành vi rõ:

- Trả 202 Accepted cùng operation reference để client truy vấn sau.
- Trả 409 Conflict hoặc lỗi domain “operation đang xử lý” kèm hướng dẫn retry sau.
- Chờ trong thời gian giới hạn rồi trả kết quả nếu thao tác hoàn tất.

Không nên để request trùng tự thực hiện side effect song song. Cũng không nên chờ vô hạn hoặc trả một lỗi chung khiến client retry dồn dập.

## 5. Xử lý request đồng thời và crash giữa chừng

Idempotency phải đúng khi nhiều request cùng key đến gần như đồng thời và khi process dừng ở bất kỳ điểm nào.

### Tránh race condition

Một cách an toàn là dùng unique constraint để chỉ một request có thể tạo bản ghi cho key. Request còn lại xử lý theo kết quả conflict và đọc bản ghi hiện có.

Không dùng lock trong bộ nhớ của một instance làm cơ chế duy nhất vì request retry có thể tới instance khác hoặc một replica khác trong region khác. Lock phân tán cũng cần lease, timeout và fencing phù hợp; unique constraint trong kho lưu trữ bền vững thường là nền tảng dễ kiểm chứng hơn cho việc chiếm key.

### Phục hồi bản ghi IN_PROGRESS bị bỏ dở

Process có thể chết sau khi tạo bản ghi IN_PROGRESS nhưng trước khi hoàn tất. Nếu bản ghi không có cơ chế phục hồi, các retry sau có thể bị chặn mãi.

Cần xác định:

- Thời gian tối đa một thao tác được phép ở trạng thái đang xử lý.
- Cách phát hiện bản ghi stale.
- Có heartbeat hoặc lease không.
- Ai có quyền tiếp quản thao tác.
- Làm sao biết side effect đã xảy ra hay chưa.
- Cách đối soát trước khi chạy lại.

Không nên chỉ xóa bản ghi IN_PROGRESS quá hạn rồi cho request thực hiện lại. Side effect có thể đã thành công nhưng process chết trước khi cập nhật trạng thái; chạy lại có thể tạo tác dụng phụ lần hai.

Một quy trình recovery an toàn cần truy vấn trạng thái nghiệp vụ hoặc hệ thống đích trước khi quyết định tiếp tục. Nếu không thể xác định kết quả, chuyển sang trạng thái cần đối soát hoặc xử lý thủ công theo runbook.

## 6. Kết hợp idempotency với transaction

Đối với side effect nằm trong cùng một database, có thể ghi bản ghi idempotency, cập nhật dữ liệu nghiệp vụ và lưu kết quả trong một transaction. Nếu transaction rollback, cả trạng thái nghiệp vụ và bản ghi hoàn tất cùng rollback; nếu commit, cả hai cùng được ghi.

~~~mermaid
flowchart TD
    A[Nhận request và key] --> B[Begin transaction]
    B --> C[Insert idempotency record với unique key]
    C --> D{Chiếm được key?}
    D -- Không --> E[Đọc trạng thái đã có]
    E --> F[Trả kết quả hoặc trạng thái đang xử lý]
    D -- Có --> G[Thực hiện cập nhật nghiệp vụ]
    G --> H[Lưu resource/result và status SUCCEEDED]
    H --> I[Commit transaction]
    I --> J[Trả kết quả]
~~~

Nếu side effect và idempotency record nằm trong cùng transaction, database có thể bảo đảm tính nguyên tử trong phạm vi transaction đó. Tuy nhiên, không thể mở transaction database rồi coi một lời gọi HTTP tới nhà cung cấp bên ngoài cũng nằm trong cùng transaction một cách tự động.

### Khi side effect ở hệ thống bên ngoài

Ví dụ thanh toán, gửi email hoặc gọi đối tác. Có thể xảy ra:

1. Server gọi provider.
2. Provider thực hiện giao dịch thành công.
3. Kết nối bị timeout trước khi server nhận response.
4. Server không biết giao dịch đã xảy ra hay chưa.

Giao dịch bên ngoài không thể được rollback chỉ bằng cách rollback transaction nội bộ. Các phương án gồm:

- Truyền idempotency key ổn định tới provider nếu provider hỗ trợ.
- Lưu provider operation ID và truy vấn trạng thái trước khi retry.
- Dùng reconciliation job để đối soát giao dịch chưa rõ.
- Dùng saga/compensating action khi quy trình gồm nhiều hệ thống và không thể atomic.
- Đưa side effect vào outbox để xử lý bền vững sau commit.

Không tuyên bố end-to-end exactly-once nếu chỉ có transaction nội bộ. Hãy nêu rõ phạm vi idempotency được bảo đảm và điểm cần đối soát.

## 7. Transactional outbox và inbox/deduplication

### Transactional outbox

Khi một thay đổi nghiệp vụ cần phát event, có thể ghi dữ liệu nghiệp vụ và một bản ghi outbox trong cùng transaction. Một publisher riêng đọc outbox và gửi message tới broker. Nếu publisher gửi thành công nhưng chết trước khi đánh dấu đã gửi, message có thể được gửi lại; consumer vẫn cần idempotency.

~~~mermaid
flowchart TD
    A[API nhận lệnh] --> B[Database transaction]
    B --> C[Update nghiệp vụ]
    B --> D[Insert outbox event]
    C --> E[Commit cùng transaction]
    D --> E
    E --> F[Outbox publisher]
    F --> G[Message broker]
    G --> H[Consumer]
~~~

Outbox giải quyết khoảng trống giữa commit dữ liệu và publish event. Nó không tự loại bỏ message trùng khi publisher retry hoặc broker redeliver.

### Inbox hoặc bảng deduplication của consumer

Consumer có thể dùng event ID hoặc message ID để nhận diện message đã xử lý. Ghi nhận ID và cập nhật trạng thái nghiệp vụ trong cùng transaction giúp tránh tình huống đã cập nhật nghiệp vụ nhưng chưa ghi nhận deduplication, hoặc ngược lại.

Trình tự tham khảo:

1. Nhận message có event ID ổn định.
2. Bắt đầu transaction.
3. Insert event ID vào inbox với unique constraint.
4. Nếu ID đã tồn tại, không áp dụng lại side effect; commit/no-op rồi ack.
5. Nếu ID mới, cập nhật dữ liệu nghiệp vụ.
6. Lưu kết quả xử lý trong cùng transaction.
7. Commit rồi mới ack message.

Nếu consumer ack trước khi commit, message có thể bị mất khỏi hàng đợi trong khi dữ liệu chưa được ghi. Nếu commit trước nhưng chết trước ack, broker có thể giao lại; inbox sẽ nhận diện và bỏ qua side effect trùng.

### Ví dụ bảng inbox

~~~sql
CREATE TABLE processed_events (
    consumer_name  VARCHAR(128) NOT NULL,
    event_id       VARCHAR(200) NOT NULL,
    processed_at   TIMESTAMP NOT NULL,
    result_ref     VARCHAR(128),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Scope có thể cần bao gồm consumer hoặc loại handler vì một event hợp lệ có thể được nhiều consumer độc lập xử lý một lần. Không dùng một bảng deduplication toàn cục khiến consumer này vô tình chặn consumer khác.

## 8. Thiết kế idempotency cho API

Với API tạo hoặc thay đổi tài nguyên, client gửi idempotency key trong header hoặc trường được định nghĩa trong contract. API cần mô tả rõ thời hạn key, phạm vi, hành vi khi payload khác và response khi request đang xử lý.

### API contract cần quy định

- Tên header/trường và định dạng key.
- Ai tạo key và khi nào phải tạo key mới.
- Scope theo tenant, principal, endpoint hoặc operation.
- Cách server xử lý key đã tồn tại.
- Hành vi khi payload khác fingerprint ban đầu.
- Response cho trạng thái IN_PROGRESS, SUCCEEDED và lỗi.
- Thời gian lưu key và giới hạn retry.
- Cách client truy vấn operation status nếu xử lý bất đồng bộ.
- Mã lỗi và hướng dẫn retry/backoff.

### Ví dụ request

~~~http
POST /v1/orders
Authorization: Bearer <access-token>
Idempotency-Key: 8c6f...random-value
Content-Type: application/json

{
  "cart_id": "cart-4821",
  "shipping_address_id": "addr-91"
}
~~~

Client cần giữ nguyên Idempotency-Key khi retry cùng ý định đặt hàng. Nếu người dùng thay đổi giỏ hàng hoặc bắt đầu một lần đặt hàng mới, client phải tạo key mới.

### Response lặp

Khi request đầu tiên đã hoàn tất, server có thể trả lại cùng resource ID và kết quả nghiệp vụ. Có thể dùng response code ban đầu hoặc response biểu thị kết quả đã có, tùy contract; điều quan trọng là client nhận được kết quả nhất quán và không tạo thêm tài nguyên.

Khi request đang xử lý, API nên trả operation reference hoặc trạng thái rõ ràng. Khi cùng key nhưng payload khác, trả lỗi cụ thể thay vì âm thầm dùng kết quả của payload trước.

### Bảo vệ key và kết quả

Idempotency key không phải credential và không thay thế authentication/authorization. Mỗi lần retry vẫn phải xác thực caller và kiểm tra quyền truy cập resource. Không cho phép người dùng khác đoán key rồi đọc response chứa dữ liệu của người khác.

Response cache cần tuân thủ quyền truy cập hiện tại. Nếu quyền đã bị thu hồi, server không được trả dữ liệu nhạy cảm chỉ vì caller biết key cũ.

## 9. Thiết kế idempotency cho thanh toán và side effect tài chính

Thanh toán cần đặc biệt cẩn trọng vì timeout không xác định kết quả. Có thể provider đã thu tiền trong khi hệ thống nội bộ chưa nhận được phản hồi.

### Quy trình an toàn tham khảo

1. Tạo payment operation ID ổn định gắn với ý định thanh toán.
2. Lưu operation trong database với trạng thái PENDING.
3. Gửi yêu cầu tới provider với idempotency key tương ứng nếu provider hỗ trợ.
4. Nếu nhận kết quả thành công, cập nhật trạng thái và lưu provider transaction ID.
5. Nếu timeout hoặc kết quả không rõ, giữ trạng thái UNKNOWN/RECONCILIATION_REQUIRED.
6. Truy vấn provider theo operation/reference ID trước khi quyết định retry.
7. Chỉ phát hành yêu cầu mới khi xác minh lần trước chưa tạo giao dịch và quy trình cho phép.
8. Đối soát định kỳ các giao dịch ở trạng thái chưa rõ.

Không chuyển UNKNOWN thành FAILED chỉ vì hết timeout. Timeout mô tả việc không nhận được kết quả trong thời gian cho phép, không chứng minh provider chưa thực hiện thao tác.

### Compensation không đồng nghĩa với rollback

Trong saga, một bước đã hoàn tất có thể được bù bằng một hành động nghiệp vụ khác, ví dụ hoàn tiền sau khi đơn hàng không thể hoàn tất. Hành động bù cũng cần idempotency riêng. Không nên coi compensation là xóa bỏ lịch sử giao dịch; cần giữ ledger và audit trail.

## 10. Retention, TTL và dọn dẹp idempotency record

Idempotency record cần tồn tại đủ lâu để bao phủ cửa sổ retry và redelivery. Nếu xóa key quá sớm, một request retry muộn có thể bị coi là ý định mới và tạo side effect lần hai.

Khi xác định TTL, xem xét:

- Retry window của client và SDK.
- Timeout/retry của gateway, proxy và service mesh.
- Message retention và redelivery window của broker.
- Thời gian replay hoặc phục hồi sau sự cố.
- Lịch chạy job định kỳ và khoảng trễ phát hiện.
- Quy trình đối soát giao dịch bên ngoài.
- Yêu cầu audit, tài chính và retention dữ liệu.

TTL không nên ngắn hơn cửa sổ mà cùng một ý định có thể được gửi lại hợp lệ. Với thao tác tài chính hoặc thao tác không thể đảo ngược, có thể cần lưu operation ID lâu hơn hoặc dựa vào ledger nghiệp vụ bền vững thay vì chỉ dùng cache idempotency ngắn hạn.

### Dọn dẹp an toàn

- Chỉ xóa record khi đã qua retention và trạng thái cuối đã rõ.
- Không xóa record IN_PROGRESS chỉ vì quá TTL mà chưa đối soát.
- Có thể lưu tombstone/key fingerprint tối giản lâu hơn response đầy đủ để ngăn tái sử dụng.
- Xem xét index, partition và chi phí lưu trữ khi volume lớn.
- Theo dõi tỷ lệ record hết hạn, duplicate hit và conflict.
- Đảm bảo clock và timezone được xử lý nhất quán.

## 11. Quan sát và cảnh báo idempotency

Idempotency có thể âm thầm thất bại nếu key không được truyền xuyên suốt, record bị xóa sớm hoặc consumer không ghi inbox đúng cách. Cần quan sát cả hành vi trùng và kết quả nghiệp vụ.

### Metric hữu ích

- Số request có idempotency key và tỷ lệ thiếu key trên operation bắt buộc.
- Duplicate request count và duplicate suppression rate.
- Key reuse với payload fingerprint khác.
- Số record IN_PROGRESS và tuổi lớn nhất.
- Tỷ lệ operation hoàn tất, thất bại cuối và cần đối soát.
- Consumer duplicate event count.
- Outbox backlog, publish retry và event age.
- Inbox insert conflict và processing failure.
- Payment operation ở trạng thái UNKNOWN/RECONCILIATION_REQUIRED.
- Side effect nghiệp vụ trùng được phát hiện qua đối soát.

### Log và trace

Log nên chứa operation ID, idempotency key reference hoặc giá trị đã được bảo vệ, event ID, consumer name, trạng thái và correlation ID. Tránh log raw secret, payment data hoặc payload nhạy cảm.

Trace nên nối request ban đầu, retry, outbox event, consumer và lời gọi provider bằng cùng operation/correlation reference. Nhờ vậy người trực có thể phân biệt request trùng hợp lệ với thao tác nghiệp vụ mới.

### Alert có thể hành động

- Bản ghi IN_PROGRESS vượt thời gian xử lý bình thường.
- Duplicate request tăng bất thường.
- Tỷ lệ key/payload mismatch tăng.
- Inbox conflict hoặc outbox backlog tăng kéo dài.
- Payment operation chưa rõ trạng thái vượt thời hạn đối soát.
- Phát hiện side effect trùng hoặc số dư/đơn hàng không nhất quán.
- Record bị dọn trước cửa sổ retry được thiết kế.

Mỗi alert cần owner, mức độ nghiêm trọng, ngưỡng, runbook và điều kiện đóng.

## 12. Kiểm thử idempotency và failure window

Không chỉ kiểm thử gửi cùng request hai lần tuần tự. Cần thử các thời điểm lỗi có thể xảy ra giữa side effect và việc ghi nhận kết quả.

### Kịch bản cần kiểm thử

- Gửi cùng key và cùng payload tuần tự nhiều lần.
- Gửi cùng key đồng thời từ nhiều client/instance.
- Gửi cùng key nhưng payload khác.
- Client timeout sau khi server commit nhưng trước response.
- Server crash sau khi tạo IN_PROGRESS.
- Server crash sau side effect nhưng trước khi cập nhật trạng thái hoàn tất.
- Database transaction rollback.
- Consumer crash sau khi cập nhật nghiệp vụ nhưng trước ack.
- Consumer crash trước commit.
- Outbox publisher gửi message thành công nhưng chết trước khi đánh dấu published.
- Provider timeout sau khi đã thực hiện side effect.
- Replay event sau thời gian dài hoặc sau khi record gần hết TTL.
- Rotation hoặc migration làm thay đổi schema/bảng idempotency.

### Tiêu chí chấp nhận

- Một ý định nghiệp vụ chỉ tạo một resource hoặc ledger entry theo định nghĩa.
- Request trùng trả kết quả tương đương hoặc trạng thái xử lý rõ ràng.
- Key dùng lại với payload khác bị từ chối.
- Request đồng thời không tạo side effect trùng.
- Failure/restart không để operation bị treo vô hạn.
- Recovery không chạy lại side effect khi kết quả trước chưa rõ.
- Consumer redelivery không áp dụng lại thay đổi nghiệp vụ.
- TTL và cleanup không cho phép duplicate sau cửa sổ retry hợp lệ.
- Log/trace đủ để điều tra mà không lộ dữ liệu nhạy cảm.

### Ví dụ test matrix

| Tình huống | Kết quả mong đợi |
|---|---|
| Cùng key, cùng payload, lần đầu thành công | Tạo một đơn hàng |
| Cùng key, cùng payload, gửi lại | Trả cùng order reference, không tạo đơn mới |
| Cùng key, payload khác | Trả lỗi key reuse |
| Nhiều request đồng thời cùng key | Chỉ một request chiếm quyền xử lý |
| Timeout sau commit | Retry trả lại kết quả đã commit |
| Consumer nhận lại cùng event ID | Không áp dụng lại side effect |
| Provider timeout, kết quả chưa rõ | Chuyển sang đối soát, không gửi giao dịch mới mù quáng |
| Bản ghi đang xử lý quá hạn | Recovery kiểm tra side effect trước khi tiếp tục |

Thử nghiệm với payment provider hoặc dịch vụ bên ngoài cần dùng sandbox/test tenant hoặc được phối hợp và phê duyệt. Không tạo giao dịch thật hoặc gây tải ngoài dự kiến để kiểm thử.

## 13. Runbook khi phát hiện xử lý trùng

Runbook cần giúp người trực bảo vệ dữ liệu và tránh làm tình huống tệ hơn.

1. Xác định chức năng, tenant, operation ID, idempotency key reference và khoảng thời gian.
2. Kiểm tra số resource/ledger entry/event được tạo cho cùng ý định.
3. Đọc trạng thái idempotency record, fingerprint, event inbox và outbox.
4. Xác định side effect đã xảy ra ở database hay provider bên ngoài.
5. Với payment, truy vấn provider theo reference trước khi retry hoặc hoàn tiền.
6. Tạm dừng consumer hoặc retry path nếu đang tạo thêm side effect, theo quyền và quy trình đã duyệt.
7. Đối soát trạng thái nghiệp vụ và xác định bản ghi nào là kết quả hợp lệ.
8. Thực hiện hành động bù có idempotency riêng nếu cần và được phê duyệt.
9. Khôi phục consumer/API theo từng bước và theo dõi SLI/SLO.
10. Ghi nguyên nhân, failure window, record liên quan và hành động phòng ngừa.

Không xóa record deduplication hoặc phát lại toàn bộ queue một cách mù quáng. Trước khi replay, xác định event ID, trạng thái nghiệp vụ và khả năng xử lý lặp của consumer.

## 14. Ví dụ: đặt hàng và thanh toán an toàn khi retry

Giả sử một khách hàng gửi yêu cầu đặt hàng với key K-ORDER-01. API tạo order ở trạng thái PENDING, ghi outbox event và commit. Phản hồi bị mất nên client retry cùng key.

API tìm thấy bản ghi idempotency đã hoàn tất phần tạo đơn và trả lại cùng order ID. Outbox publisher có thể gửi event nhiều lần nếu gặp lỗi sau publish; payment worker nhận event, ghi event ID vào inbox và tạo payment operation có key ổn định. Nếu worker bị restart sau khi provider đã thu tiền nhưng trước khi ghi nhận kết quả, lần xử lý tiếp theo truy vấn provider bằng cùng operation key hoặc transaction reference trước khi gửi yêu cầu mới.

Luồng tổng thể:

~~~mermaid
sequenceDiagram
    actor User as Người dùng
    participant API as Order API
    participant DB as Database
    participant Outbox as Outbox Publisher
    participant Broker as Message Broker
    participant Worker as Payment Worker
    participant Provider as Payment Provider

    User->>API: POST order + key K
    API->>DB: Insert idempotency + order + outbox
    DB-->>API: Commit
    API-->>User: Order PENDING
    Note over User,API: Response bị mất; client retry cùng key
    User->>API: POST order + key K
    API->>DB: Lookup idempotency K
    DB-->>API: Order đã tạo
    API-->>User: Trả cùng Order ID
    Outbox->>Broker: Publish event
    Broker->>Worker: Deliver event E
    Worker->>DB: Insert inbox E
    Worker->>Provider: Charge với payment key P
    Provider-->>Worker: Kết quả hoặc timeout
    Note over Worker,Provider: Nếu timeout, đối soát theo key P trước retry
    Worker->>DB: Lưu kết quả và trạng thái
    Worker-->>Broker: Ack sau commit
~~~

Ví dụ này có nhiều ranh giới idempotency: API bảo vệ việc tạo đơn, outbox bảo đảm event được phát đi sau commit, inbox bảo vệ consumer khỏi redelivery và provider key bảo vệ side effect thanh toán. Mỗi ranh giới có trạng thái, retention và cách phục hồi riêng.

## 15. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác nhận rằng retry và redelivery là một phần được thiết kế, không phải hành vi ngẫu nhiên mà đội vận hành phải tự xử lý khi có sự cố.

| Bằng chứng | Điều cần xác nhận |
|---|---|
| API contract | Quy tắc tạo key, scope, payload mismatch, response và retry |
| Idempotency storage | Unique constraint, trạng thái, transaction và retention |
| Consumer design | Event ID, inbox/deduplication và thứ tự commit/ack |
| Outbox design | Ghi nghiệp vụ và event trong cùng transaction; publisher retry an toàn |
| Provider integration | Provider idempotency support, operation reference và reconciliation |
| Failure test | Concurrent duplicate, timeout, crash, redelivery và replay |
| Monitoring/alert | Duplicate rate, stale IN_PROGRESS, backlog và unknown outcome |
| Runbook | Điều tra, dừng retry, đối soát, compensation và phục hồi |
| Ownership | Owner API, data, consumer, provider và người phê duyệt hành động bù |
| Retention policy | TTL đủ dài cho retry/replay và cleanup an toàn |

### Câu hỏi ORR

- Các thao tác có side effect đã xác định ý định nghiệp vụ và khóa idempotency chưa?
- Key có scope đúng theo tenant/operation và được gắn với fingerprint không?
- Unique constraint hoặc cơ chế atomic claim có ngăn race condition không?
- Trạng thái IN_PROGRESS có timeout, lease hoặc quy trình recovery không?
- Side effect nội bộ có cùng transaction với record idempotency không?
- Side effect bên ngoài có provider key, operation reference hoặc reconciliation không?
- Outbox/inbox có bảo vệ publish và redelivery không?
- Message chỉ được ack sau khi kết quả xử lý được commit theo thiết kế không?
- TTL bao phủ retry, redelivery, replay và recovery window không?
- Các failure window quan trọng đã được kiểm thử trên phiên bản gần production chưa?
- Metric, alert và runbook giúp người trực nhận diện operation chưa rõ hoặc side effect trùng không?

Nếu chưa có bằng chứng cho failure window sau side effect nhưng trước acknowledgement, không nên coi luồng đó đã được bảo vệ đầy đủ khỏi xử lý trùng.

## 16. Checklist trước khi bàn giao

Trước khi xác nhận idempotency sẵn sàng vận hành:

- [ ] Các thao tác có side effect và rủi ro xử lý trùng đã được liệt kê.
- [ ] Client giữ nguyên key khi retry cùng ý định và tạo key mới cho ý định mới.
- [ ] Key có scope theo tenant/operation và không chứa dữ liệu nhạy cảm.
- [ ] Fingerprint phát hiện cùng key nhưng payload khác.
- [ ] Unique constraint/atomic claim ngăn request đồng thời cùng xử lý.
- [ ] Trạng thái IN_PROGRESS có timeout và recovery được kiểm chứng.
- [ ] Side effect nội bộ và trạng thái idempotency được commit nguyên tử khi phù hợp.
- [ ] Provider ngoài hỗ trợ key/reference hoặc có quy trình reconciliation.
- [ ] Outbox/inbox xử lý an toàn khi publish/redelivery lặp.
- [ ] Consumer commit trước ack theo thiết kế và có deduplication bền vững.
- [ ] TTL đủ dài cho retry, redelivery, replay và recovery.
- [ ] Test bao phủ timeout, crash, concurrency, replay và unknown outcome.
- [ ] Metric/alert phát hiện duplicate, stale operation và backlog.
- [ ] Runbook có bước đối soát trước retry, replay hoặc compensation.
- [ ] Owner và bằng chứng ORR được cập nhật.

## Kết luận

Idempotency giúp hệ thống chịu được retry và redelivery mà không tạo tác dụng phụ nghiệp vụ ngoài dự kiến. Để đạt được điều đó, cần xác định một ý định nghiệp vụ, tạo key có scope, gắn key với fingerprint, lưu trạng thái nguyên tử và xử lý request đồng thời cũng như failure window.

Trong cùng database, transaction có thể bảo vệ bản ghi idempotency và thay đổi nghiệp vụ. Khi đi qua broker hoặc provider bên ngoài, cần kết hợp outbox, inbox, provider key, đối soát và hành động bù phù hợp. Khi các ranh giới bảo đảm, retention, metric, runbook và kết quả kiểm thử được ghi rõ, đội ngũ có thể chứng minh khả năng xử lý lặp an toàn trong Operational Readiness Review và vận hành dịch vụ tin cậy hơn.
