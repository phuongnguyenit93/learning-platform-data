# Chỉ thử lại thao tác phù hợp và kiểm soát tác dụng phụ

Khi một lệnh triển khai IaC hoặc một API call thất bại, phản xạ thường gặp là chạy lại. Cách này có thể khôi phục nhanh một lỗi mạng tạm thời, nhưng cũng có thể tạo tài nguyên trùng, gửi thông báo nhiều lần, cấp credential mới ngoài dự kiến hoặc thực hiện lại một thay đổi đã thành công ở phía dịch vụ. Một thông báo timeout không luôn có nghĩa thao tác chưa xảy ra.

Trong hệ thống phân tán, client có thể gửi request, server thực hiện thay đổi, nhưng response bị mất trên đường về. Client chỉ nhìn thấy timeout và không biết kết quả. Nếu gửi lại một lệnh tạo tài nguyên mà API không hỗ trợ idempotency, lần thử thứ hai có thể tạo thêm đối tượng hoặc tạo xung đột. Vì vậy, trước khi retry cần phân loại lỗi, xác định tác dụng phụ, kiểm tra khả năng lặp an toàn và giới hạn số lần thử.

Nguyên tắc quan trọng là **chỉ retry khi có cơ sở cho rằng lỗi có thể phục hồi và lần thực hiện tiếp theo không gây tác dụng phụ ngoài ý muốn**. Khi kết quả chưa rõ, hãy truy vấn hoặc đối chiếu trạng thái trước khi gửi lại thao tác ghi.

## Retry là gì và vì sao có rủi ro?

Retry là việc thực hiện lại một thao tác sau khi lần trước không trả về kết quả mong muốn. Retry có thể giúp vượt qua lỗi tạm thời như throttling, kết nối bị ngắt hoặc dịch vụ quá tải trong thời gian ngắn.

Nhưng retry cũng làm tăng số request và có thể lặp lại side effect. Ví dụ:

- Gửi lại yêu cầu tạo VM có thể tạo VM thứ hai nếu lần đầu đã thành công nhưng response bị mất.
- Gửi lại yêu cầu thanh toán có thể trừ tiền hai lần nếu API không có idempotency key.
- Gửi lại email có thể gửi nhiều bản giống nhau.
- Chạy lại script thêm user có thể tạo tài khoản trùng hoặc cấp quyền nhiều lần.
- Chạy lại Terraform apply trong lúc lần apply trước vẫn đang hoạt động có thể xung đột state lock hoặc cạnh tranh với provider operation.
- Retry một thao tác xóa có thể trả lỗi “not found” ở lần sau dù lần đầu đã xóa thành công.

Retry không tự làm một thao tác trở nên an toàn. Độ an toàn phụ thuộc vào ngữ nghĩa thao tác, cách API xử lý request trùng và khả năng xác định trạng thái sau lỗi.

## Phân biệt loại thao tác trước khi retry

### Đọc dữ liệu và ghi dữ liệu

Thao tác đọc thường có thể retry an toàn hơn vì không tạo thay đổi ở hệ thống đích. Ví dụ truy vấn trạng thái VM, đọc tag hoặc lấy thông tin một resource có thể được thử lại khi gặp lỗi mạng tạm thời.

Thao tác ghi có thể tạo side effect: tạo, cập nhật, xóa resource, gửi email, cấp quyền hoặc tạo giao dịch. Không nên mặc định thao tác ghi có thể retry. Cần biết API có hỗ trợ idempotency key, conditional request, unique constraint hoặc cơ chế tra cứu trạng thái hay không.

| Loại thao tác | Ví dụ | Cách xử lý khi gặp timeout |
| --- | --- | --- |
| Read-only | GET resource, đọc inventory, lấy trạng thái job | Thường retry có giới hạn với backoff nếu lỗi tạm thời |
| Ghi có tính idempotent | PUT đặt cấu hình về một giá trị xác định | Có thể retry nếu cùng target và cùng payload, đồng thời hiểu semantics của API |
| Ghi có idempotency key | Tạo operation với key duy nhất được API hỗ trợ | Retry cùng key và cùng nội dung theo hợp đồng API |
| Ghi không có cơ chế chống trùng | POST tạo resource hoặc gửi thông báo | Kiểm tra trạng thái trước; không gửi lại mù quáng |
| Thao tác phá hủy | Delete database, destroy stack, thu hồi credential | Cần xác minh kết quả và phê duyệt theo quy trình; không tự động retry tùy tiện |

HTTP method có thể gợi ý semantics nhưng không đủ để kết luận an toàn. Một endpoint dùng POST vẫn có thể hỗ trợ idempotency key; một endpoint dùng PUT có thể có side effect phụ. Phải xem hợp đồng API và tài liệu dịch vụ.

### Thao tác có thể lặp lại và thao tác chỉ nên thực hiện một lần

Một thao tác idempotent đạt cùng trạng thái cuối sau một hoặc nhiều lần thực hiện với cùng yêu cầu. Ví dụ “đặt số replica thành 4” thường có thể idempotent nếu API chỉ đặt giá trị mong muốn. “Tăng số replica thêm 1” không idempotent vì mỗi lần chạy sẽ tăng thêm.

Tương tự:

- `ensure bucket versioning = enabled` có thể được thiết kế idempotent.
- `create another bucket` thường không idempotent nếu mỗi lần sinh tên mới.
- `set IAM policy to this document` có thể idempotent nếu nội dung xác định.
- `append a new statement to policy` có thể tạo statement trùng nếu không kiểm tra.
- `set desired capacity = 5` khác với `increment capacity by 1`.

Nên ưu tiên thao tác mô tả trạng thái đích thay vì thao tác tương đối dựa trên trạng thái không rõ.

## Phân loại lỗi: lỗi nào có thể retry?

Không phải mọi lỗi đều là lỗi tạm thời. Retry một lỗi cấu hình sai, thiếu quyền hoặc resource không tồn tại thường chỉ lặp lại cùng thất bại và làm tăng tải.

| Nhóm lỗi | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Lỗi mạng tạm thời | Connection reset, DNS timeout, transient network failure | Có thể retry với backoff; nếu là thao tác ghi, xác minh kết quả trước |
| Throttling/rate limit | HTTP 429, API throttling | Tôn trọng `Retry-After` nếu có; backoff và jitter |
| Dịch vụ tạm không sẵn sàng | HTTP 503, một số lỗi 5xx | Retry có giới hạn nếu hợp đồng dịch vụ cho phép |
| Lỗi xác thực | Credential hết hạn, token không hợp lệ | Làm mới danh tính/credential theo cơ chế chuẩn rồi thử lại có kiểm soát |
| Lỗi phân quyền | AccessDenied, Forbidden | Không retry liên tục; sửa policy hoặc identity sau khi xác minh |
| Lỗi đầu vào | Validation error, sai định dạng, thiếu field | Sửa request; retry cùng input sẽ không giúp ích |
| Xung đột trạng thái | 409 Conflict, state lock, version mismatch | Đọc trạng thái mới, reconcile hoặc chờ owner; không retry mù |
| Không tìm thấy | 404 hoặc resource absent | Xác minh ID, account, region và trạng thái; có thể là kết quả của lần delete trước |
| Kết quả không xác định | Timeout sau khi gửi lệnh ghi | Tra cứu operation/resource và đối chiếu trước khi gửi lại |

Mã lỗi cụ thể phụ thuộc API. Ví dụ 5xx thường có thể tạm thời nhưng không phải mọi 5xx đều bảo đảm request chưa được xử lý. Một số dịch vụ trả lỗi sau khi thao tác đã bắt đầu hoặc sau khi một phần công việc hoàn tất.

### Tách lỗi tạm thời khỏi lỗi vĩnh viễn

Lỗi tạm thời có khả năng tự hết sau một khoảng chờ: throttling, service unavailable hoặc lỗi mạng ngắn hạn. Lỗi vĩnh viễn cần thay đổi đầu vào hoặc quyền: sai resource ID, policy từ chối, cấu hình không hợp lệ hoặc API không hỗ trợ thao tác.

Nếu không chắc một lỗi có retry được hay không, hãy kiểm tra tài liệu API và ghi nhận mã lỗi, request ID, operation ID. Tránh viết logic “retry mọi lỗi” vì nó che giấu lỗi cấu hình và có thể tạo retry storm.

## Timeout không có nghĩa thao tác chưa xảy ra

Đây là tình huống cần chú ý nhất với thao tác ghi.

```text
Client gửi request tạo resource
          |
          v
Server nhận và xử lý request
          |
          v
Resource được tạo thành công
          |
          v
Response bị mất trên mạng
          |
          v
Client thấy timeout và không biết kết quả
          |
          +--> Retry mù quáng có thể tạo resource thứ hai
          |
          +--> Query/reconcile để xác định kết quả trước
```

Client chỉ biết rằng nó không nhận được response trong thời hạn. Nó không biết server đã nhận request hay chưa, đã xử lý đến đâu hoặc đã commit thay đổi chưa.

Khi gặp timeout ở thao tác ghi:

1. Ghi lại operation ID, request ID, idempotency key hoặc correlation ID nếu có.
2. Truy vấn API trạng thái hoặc inventory bằng định danh đã biết.
3. Kiểm tra cloud audit log hoặc operation status nếu dịch vụ cung cấp.
4. So sánh trạng thái thực tế với trạng thái mong muốn.
5. Nếu thao tác đã thành công, ghi nhận kết quả và không tạo lại.
6. Nếu chắc chắn chưa được thực hiện, có thể retry theo chính sách.
7. Nếu trạng thái chưa xác định, giữ thao tác ở trạng thái pending/unknown và điều tra thay vì gửi lặp vô hạn.

Một hệ thống tốt cần biểu diễn trạng thái `unknown` hoặc `pending` thay vì ép mọi kết quả thành `success` hoặc `failed`. Điều này ngăn một client coi timeout là bằng chứng chắc chắn rằng server không thay đổi gì.

## Idempotency: nền tảng để retry an toàn

### Idempotency trong API

Một API có thể hỗ trợ idempotency key: client tạo một key duy nhất cho một ý định nghiệp vụ và gửi lại cùng key khi retry. Server lưu kết quả hoặc trạng thái gắn với key đó. Nếu nhận request trùng cùng key, server trả lại kết quả trước hoặc tiếp tục cùng operation theo hợp đồng API, thay vì tạo side effect mới.

Ví dụ khái niệm:

```http
POST /v1/instances
Idempotency-Key: deploy-20261202-00421
Content-Type: application/json

{
  "name": "catalog-worker-01",
  "size": "small",
  "region": "ap-southeast-1"
}
```

Nếu response bị timeout, client có thể gửi lại cùng idempotency key và cùng payload nếu API quy định hỗ trợ. Không tạo key mới cho mỗi lần retry, vì key mới có thể bị xem là một yêu cầu tạo resource mới.

Idempotency key cần có phạm vi và thời hạn lưu rõ ràng. API có thể từ chối khi cùng key được dùng với payload khác. Client cần giữ key ổn định qua các lần retry của cùng một operation và không tái sử dụng key cho ý định khác.

### Idempotency trong script

Script có thể tự xây dựng tính idempotent bằng cách:

- Xác định tên/ID ổn định cho đối tượng.
- Kiểm tra đối tượng hiện có trước khi tạo.
- So sánh cấu hình hiện tại với cấu hình mong muốn.
- Chỉ sửa phần khác biệt.
- Dùng unique constraint hoặc idempotency token nếu API hỗ trợ.
- Lưu operation record/checkpoint để nhận biết bước đã hoàn tất.
- Kiểm tra trạng thái sau thao tác thay vì chỉ tin exit code.

Kiểm tra “resource tồn tại hay không” cần đủ thông tin để xác minh đúng account, region, owner và loại resource. Nếu chỉ kiểm tra tên, script có thể nhầm một resource thuộc nhóm khác với resource cần quản lý.

### Idempotency trong cơ sở dữ liệu

Với thao tác tạo bản ghi, có thể dùng unique key hoặc transaction để ngăn tạo trùng. Ví dụ, một bảng operation lưu `operation_id` duy nhất; transaction kiểm tra operation đã xử lý chưa, ghi kết quả nghiệp vụ và đánh dấu hoàn tất trong cùng transaction.

Không nên chỉ dùng cache hoặc biến trong bộ nhớ làm deduplication nếu process có thể restart hoặc nhiều worker cùng xử lý. Dấu vết chống trùng cần nằm ở nơi chia sẻ và có tính nhất quán phù hợp.

### At-least-once, at-most-once và exactly-once

Trong hệ thống phân tán, retry thường tạo ngữ nghĩa at-least-once: request có thể được gửi nhiều lần cho tới khi nhận xác nhận. Nếu không retry, hệ thống có thể gần với at-most-once nhưng có nguy cơ thao tác không bao giờ được thực hiện.

“Exactly-once” end-to-end rất khó bảo đảm khi có nhiều hệ thống và ranh giới mạng. Thực tế thường đạt hiệu quả tương đương bằng cách kết hợp delivery có thể lặp, idempotency, deduplication, transaction và reconciliation. Cần xác định chính xác guarantee của từng API hoặc message broker thay vì tuyên bố chung rằng pipeline chạy exactly once.

## Kiểm soát retry bằng backoff, jitter và giới hạn

### Exponential backoff

Exponential backoff tăng thời gian chờ sau mỗi lần thất bại. Ví dụ thời gian cơ sở có thể tăng theo cấp số nhân:

\[
delay_n = \min(cap, base \times 2^n)
\]

Trong đó `base` là thời gian chờ ban đầu, `cap` là giới hạn tối đa và `n` là số lần retry đã thực hiện. Công thức thực tế cần xử lý overflow và giới hạn thời gian.

### Jitter

Nếu nhiều client cùng retry theo một lịch cố định, chúng có thể tiếp tục gửi request đồng thời sau mỗi khoảng chờ và tạo tải đột biến. Jitter thêm độ ngẫu nhiên vào thời gian chờ để phân tán request.

Một cách thường dùng là full jitter:

\[
delay_n = random(0, \min(cap, base \times 2^n))
\]

Khi server trả `Retry-After`, client nên tuân thủ hướng dẫn đó theo hợp đồng dịch vụ, đồng thời áp dụng giới hạn tổng thời gian và chính sách phù hợp.

### Giới hạn số lần và deadline

Mỗi retry policy cần có:

- Số lần thử tối đa.
- Thời gian chờ tối đa giữa các lần.
- Tổng thời gian deadline của operation.
- Danh sách lỗi được phép retry.
- Điều kiện dừng khi caller hủy hoặc deadline đã hết.
- Cách xử lý kết quả chưa xác định sau lần cuối.

Không để retry vô hạn. Một request quan trọng có thể cần timeout ngắn và chuyển sang queue xử lý lại sau, thay vì giữ worker chờ mãi.

### Retry budget

Retry budget giới hạn lượng request bổ sung mà hệ thống chấp nhận tạo ra do lỗi. Ví dụ, nếu tỷ lệ request lỗi tăng mạnh, hệ thống có thể giảm retry để bảo vệ dịch vụ khỏi bị quá tải bởi chính các lần thử lại.

Retry budget giúp tránh tình trạng lỗi nhỏ biến thành sự cố lớn. Cần theo dõi tỷ lệ request gốc, request retry, số lần thử trung bình và phần tải do retry tạo ra.

## Tránh retry storm và nhiều lớp retry chồng nhau

Một request có thể đi qua nhiều tầng: ứng dụng, SDK, proxy, service mesh, API gateway và provider. Nếu mỗi tầng tự retry nhiều lần, số request cuối cùng có thể tăng theo tích số.

Ví dụ, nếu ba tầng mỗi tầng cho phép 3 lần thử, một thao tác logic có thể tạo ra tới 27 request tới dịch vụ cuối, tùy cách retry lồng nhau. Điều này làm tăng tải và khó xác định request nào tạo side effect.

Để kiểm soát:

- Xác định tầng nào chịu trách nhiệm retry chính.
- Đọc mặc định retry của SDK/provider trước khi tự thêm vòng lặp.
- Đặt deadline end-to-end và truyền thời hạn còn lại xuống tầng dưới.
- Không retry đồng thời ở mọi tầng nếu không có lý do.
- Dùng circuit breaker hoặc giảm tải khi dịch vụ lỗi kéo dài.
- Theo dõi retry count và request correlation ID.

### Circuit breaker

Circuit breaker tạm ngừng gửi request tới một dịch vụ khi tỷ lệ lỗi vượt ngưỡng. Sau một khoảng thời gian, nó cho phép một số request thử lại ở trạng thái half-open để kiểm tra dịch vụ đã phục hồi chưa.

Circuit breaker khác retry: retry thử lại một operation; circuit breaker quyết định có nên gửi request mới tới dependency đang lỗi hay không. Hai cơ chế có thể phối hợp để tránh làm dịch vụ quá tải.

### Bulkhead và concurrency limit

Bulkhead giới hạn tài nguyên dành cho từng dependency hoặc nhóm công việc. Khi một API chậm, số worker bị giữ chờ được giới hạn để không làm cạn pool của toàn ứng dụng. Concurrency limit cũng giúp giảm số request đồng thời trong lúc dịch vụ đang throttling.

## Kiểm soát tác dụng phụ trong quy trình IaC

### Tác dụng phụ của lệnh triển khai

Một lệnh IaC có thể:

- Tạo, cập nhật, thay thế hoặc xóa resource.
- Thay đổi IAM policy và quyền truy cập.
- Tạo hoặc rotate credential.
- Thay đổi network route, DNS hoặc firewall.
- Thay đổi database parameter, storage hoặc backup policy.
- Gọi API bên ngoài qua provider hoặc provisioner.
- Kích hoạt hệ thống khác thông qua event, webhook hoặc controller.

Do đó, retry một lệnh triển khai không tương đương retry một lệnh đọc. Cần hiểu provider và resource có hành vi gì khi request bị gửi lại hoặc khi apply thất bại giữa chừng.

### Terraform plan và apply

`terraform plan` tạo kế hoạch dựa trên cấu hình, state và thông tin provider đọc được. Chạy plan lại thường an toàn hơn apply vì nó chủ yếu đọc và tính toán, nhưng data source/provider có thể gọi API và plan vẫn có thể làm lộ thông tin nhạy cảm trong output hoặc artifact.

`terraform apply` thực hiện thay đổi thật. Khi apply gặp lỗi hoặc timeout, không nên lập tức chạy lại cùng một lệnh trong khi chưa biết lần trước đã thực hiện đến đâu.

Quy trình xử lý phù hợp:

1. Xác định process/pipeline trước còn chạy hay không.
2. Kiểm tra state lock và operation status; không force-unlock khi apply cũ vẫn hoạt động.
3. Đọc log provider, request ID và lỗi cuối cùng.
4. Kiểm tra state hiện tại và trạng thái resource thực tế qua provider/API.
5. Chạy plan mới để Terraform refresh thông tin và xác định phần còn cần thay đổi.
6. Review các hành động create/update/replace/destroy trước khi apply tiếp.
7. Nếu plan mới phản ánh trạng thái mong muốn và đã được phê duyệt, thực hiện theo quy trình apply chuẩn.

Không giả định lần apply thất bại đã hoàn tác mọi thao tác. Một số resource có thể đã được tạo hoặc cập nhật trước khi lỗi xảy ra. Provider và Terraform có thể đã ghi một phần state; cần kiểm tra thay vì tự sửa state theo phỏng đoán.

### Không dùng force-unlock như nút retry

State lock bảo vệ khỏi nhiều writer cùng sửa một state. Nếu pipeline timeout ở giao diện nhưng process apply vẫn đang chạy, force-unlock có thể cho phép một writer khác bắt đầu và tạo xung đột.

Chỉ cân nhắc `terraform force-unlock` khi xác minh lock thuộc một operation đã dừng, không còn writer hoạt động và đã xác định đúng lock ID. Theo dõi hướng dẫn backend và runbook của tổ chức. Không force-unlock chỉ vì lệnh chờ lock lâu hoặc vì muốn retry nhanh.

### Lock timeout khác với retry apply

`-lock-timeout` cho phép Terraform chờ lấy state lock trong khoảng thời gian xác định. Nó không làm cho thao tác apply có side effect trở nên idempotent và không phải cơ chế tự động chạy lại một apply thất bại.

Ví dụ:

```bash
terraform plan -lock-timeout=5m
```

Lệnh này chờ lock tối đa theo cấu hình trước khi báo lỗi. Nếu lock không được giải phóng, cần tìm writer đang giữ lock và xử lý theo quy trình, không lặp lệnh vô hạn.

### Saved plan có thể trở nên stale

Saved plan được tính dựa trên state và dữ liệu tại thời điểm tạo. Nếu state hoặc hạ tầng thay đổi trước khi apply, Terraform có thể từ chối apply plan cũ vì nó không còn phù hợp. Không nên tìm cách bỏ qua cảnh báo stale hoặc áp dụng lại artifact cũ bằng mọi giá.

Tạo plan mới, kiểm tra thay đổi mới và xin approval lại nếu nội dung hoặc target khác với plan đã duyệt. Approval cần gắn với đúng plan artifact và môi trường.

## Retry cho provider và API cloud

### Phân biệt lỗi provider với lỗi resource

Một provider có thể retry một số lỗi transient nội bộ. Tuy nhiên, không phải mọi resource operation đều có semantics giống nhau. Ví dụ, API tạo resource có thể trả operation ID và xử lý bất đồng bộ; client cần poll operation thay vì gửi lại yêu cầu tạo mới.

Khi đọc log, xác định:

- API request đã được gửi hay chưa.
- Dịch vụ trả request ID hoặc operation ID nào.
- Lỗi xảy ra trước khi server nhận request hay sau khi server bắt đầu xử lý.
- Resource có xuất hiện trong inventory hay chưa.
- Provider có cơ chế retry/polling tích hợp không.
- Có thể query theo client token hoặc tên/ID ổn định không.

Không thêm vòng retry ở shell quanh Terraform nếu provider đã có retry phù hợp mà không hiểu tác động. Một vòng lặp ngoài có thể tạo nhiều lần apply logic, tăng thời gian lock và làm lỗi khó điều tra.

### Eventual consistency

Một số cloud API cập nhật không xuất hiện ngay trong mọi endpoint đọc. Sau khi tạo resource, API list hoặc describe có thể tạm thời chưa thấy resource, hoặc một thuộc tính chưa được cập nhật trên mọi replica.

Trong trường hợp đó, cần dùng operation status, resource ID hoặc API được tài liệu dịch vụ chỉ định để xác nhận. Retry đọc với backoff có thể phù hợp; nhưng không tạo lại resource chỉ vì một truy vấn list tạm thời chưa thấy nó.

### Retry một thao tác xóa

Delete thường có thể thiết kế theo hướng “đảm bảo resource không còn tồn tại”, nhưng API có thể trả `NotFound` sau khi lần xóa trước đã thành công. Script cần xem `NotFound` là trạng thái hoàn tất hay lỗi tùy mục tiêu và API.

Trước khi retry delete, xác minh đúng resource ID, account và region. Không dùng lệnh xóa theo tên rộng hoặc wildcard trong quy trình tự động nếu không có guardrail.

## Side effect trong workflow nhiều bước

### Một bước thành công, bước tiếp theo thất bại

Một quy trình triển khai có thể gồm tạo network, tạo database, cấp IAM, deploy application và cập nhật DNS. Nếu bước thứ tư thất bại, ba bước đầu có thể đã hoàn tất. Chạy lại toàn bộ workflow mà không kiểm tra có thể tạo trùng hoặc sửa lại những phần đã đúng.

Nên thiết kế workflow có trạng thái từng bước, operation ID, checkpoint và khả năng resume. Khi retry, chỉ chạy lại bước có thể retry an toàn; bước đã thành công cần được xác minh và bỏ qua.

### Saga và compensating action

Với workflow phân tán không có transaction toàn cục, có thể dùng Saga: mỗi bước có một hành động bù trừ (compensating action) để xử lý khi bước sau thất bại.

Ví dụ, nếu tạo reservation thành công nhưng thanh toán thất bại, hệ thống có thể hủy reservation. Tuy nhiên, bù trừ không phải lúc nào cũng đảo ngược hoàn toàn tác dụng ban đầu. Một email đã gửi không thể “thu hồi” như chưa từng gửi; một database migration có thể không thể đảo ngược nếu dữ liệu mới đã được ghi.

Trước khi tự động chạy compensating action, cần xác định:

- Bước nào đã hoàn tất và bằng chứng của nó.
- Hành động bù có an toàn và idempotent không.
- Có dữ liệu hoặc tác dụng phụ không thể đảo ngược không.
- Có cần approval hoặc runbook thủ công không.
- Cách tiếp tục workflow nếu bù trừ cũng thất bại.

### Transactional outbox và deduplication

Nếu một thay đổi database cần phát event, transactional outbox có thể ghi thay đổi nghiệp vụ và event vào cùng transaction. Worker đọc outbox có thể gửi event nhiều lần; consumer cần deduplicate theo event ID hoặc operation ID.

Mô hình này giúp giảm khoảng trống giữa commit dữ liệu và publish event, nhưng consumer vẫn cần xử lý delivery lặp. Không nên giả định message broker hoặc network tự bảo đảm toàn bộ chuỗi chỉ xử lý một lần.

## Thiết kế retry policy

Một retry policy nên được khai báo rõ thay vì để mỗi script tự chọn số lần và khoảng chờ.

| Thuộc tính | Câu hỏi cần trả lời | Ví dụ cấu hình minh họa |
| --- | --- | --- |
| Retryable errors | Mã lỗi nào có thể phục hồi? | 429, một số 5xx, connection reset |
| Max attempts | Tối đa bao nhiêu lần? | 4 lần tổng cộng |
| Initial delay | Lần chờ đầu tiên bao lâu? | 500 ms |
| Backoff | Tăng thời gian chờ thế nào? | Exponential |
| Jitter | Có phân tán client không? | Full jitter |
| Maximum delay | Chờ tối đa bao lâu? | 8 giây |
| Deadline | Toàn operation được chạy tối đa bao lâu? | 30 giây |
| Idempotency | Có key hoặc cơ chế chống trùng không? | Operation ID ổn định |
| Reconciliation | Xác minh kết quả bằng cách nào? | Query resource/operation status |
| Exhausted behavior | Hết retry thì làm gì? | Đánh dấu unknown/failed, phát cảnh báo và chuyển điều tra |

Các con số chỉ là ví dụ. Chọn giá trị theo SLA, timeout của dependency, giới hạn API và mức độ side effect. Không dùng cùng retry policy cho thao tác đọc, thao tác tạo resource và thao tác xóa dữ liệu.

### Ví dụ pseudocode retry có giới hạn

```text
function execute(operation):
    key = stable_id_for(operation)

    for attempt in 1..MAX_ATTEMPTS:
        result = call_api(operation, idempotency_key=key)

        if result.success:
            return result

        if result.is_ambiguous:
            state = query_operation_or_resource(key)
            if state.completed:
                return state.result
            if state.pending:
                wait_and_poll(state.operation_id)
                continue
            if state.unknown:
                return NEEDS_RECONCILIATION

        if not result.is_retryable:
            return FAILED

        if deadline_exceeded():
            return TIMED_OUT

        sleep(exponential_backoff_with_jitter(attempt))

    return RETRIES_EXHAUSTED
```

Đây là pseudocode. API thực tế có thể không hỗ trợ idempotency key hoặc truy vấn operation. Trong trường hợp đó, phải xây dựng cơ chế deduplication hoặc reconciliation phù hợp, hoặc yêu cầu người vận hành quyết định trước khi gửi lại thao tác ghi.

## Ví dụ Bash: retry thao tác đọc, không retry thao tác ghi mù quáng

Ví dụ dưới đây minh họa polling trạng thái một operation đã được tạo trước đó. Nó chỉ retry lệnh đọc trạng thái và dừng nếu operation thất bại hoặc vượt số lần chờ.

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${OPERATION_ID:?OPERATION_ID is required}"

max_attempts=6
attempt=1
delay=2

while (( attempt <= max_attempts )); do
  status="$(cloudctl operation get \
    --id "$OPERATION_ID" \
    --query status \
    --output text)"

  case "$status" in
    SUCCEEDED)
      echo "Operation completed: $OPERATION_ID"
      exit 0
      ;;
    FAILED)
      echo "Operation failed: $OPERATION_ID" >&2
      exit 1
      ;;
    PENDING|RUNNING)
      ;;
    *)
      echo "Unknown operation status: $status" >&2
      exit 2
      ;;
  esac

  if (( attempt == max_attempts )); then
    break
  fi

  sleep "$delay"
  delay=$(( delay * 2 ))
  if (( delay > 16 )); then delay=16; fi
  attempt=$(( attempt + 1 ))
done

echo "Operation status polling timed out: $OPERATION_ID" >&2
exit 3
```

`cloudctl` là lệnh giả định để minh họa, không phải CLI của nhà cung cấp cụ thể. Script trên không gửi lại lệnh tạo resource; nó chỉ poll một operation ID đã có. Trong môi trường thật, cần thêm jitter, xử lý 429/5xx, deadline tổng, xác minh account/project và cách phân biệt lỗi query với trạng thái operation.

## Quan sát và cảnh báo retry

Retry cần được đo lường. Nếu chỉ log lỗi cuối cùng, nhóm không biết hệ thống đã tạo bao nhiêu request phụ hoặc dependency đang suy giảm.

Nên ghi nhận:

- Operation ID, request/correlation ID và resource ID.
- Tên thao tác và dependency đích.
- Số lần thử, thời gian chờ và tổng thời gian.
- Mã lỗi, phân loại retryable/non-retryable.
- Kết quả cuối: success, failed, pending hoặc unknown.
- Idempotency key ở dạng định danh không nhạy cảm nếu được phép.
- Pipeline run, deployment ID và môi trường.

Không ghi secret hoặc payload nhạy cảm vào log retry. Theo dõi metric như retry rate, attempts per operation, retry exhaustion, timeout, throttling và tỷ lệ kết quả unknown. Một đợt retry tăng mạnh có thể là dấu hiệu dependency đang quá tải hoặc có lỗi cấu hình.

## Runbook khi một thao tác IaC thất bại

Khi pipeline triển khai thất bại hoặc timeout, thực hiện theo thứ tự:

1. **Dừng retry tự động nếu kết quả ghi chưa rõ.** Tránh để nhiều job tiếp tục gửi cùng thao tác.
2. **Xác định operation đang chạy.** Kiểm tra pipeline process, provider operation, cloud request ID và state lock.
3. **Xác minh target.** Kiểm tra account/project, region, backend, state key, workspace và resource ID.
4. **Đọc lỗi và phân loại.** Tách lỗi mạng/throttling/service tạm thời khỏi lỗi permission/input/conflict.
5. **Đối chiếu trạng thái thật.** Query resource, operation status, cloud audit log và Terraform state.
6. **Đánh giá side effect đã xảy ra.** Xác định resource nào đã tạo/cập nhật/xóa và tác động tới workload/dữ liệu.
7. **Chọn hành động.** Retry thao tác phù hợp; reconcile; tiếp tục workflow; thực hiện compensating action; hoặc chuyển người vận hành.
8. **Tạo plan mới nếu cần.** Với Terraform, refresh và review plan mới trước khi apply tiếp; không dùng plan stale.
9. **Xác minh sau phục hồi.** Kiểm tra trạng thái resource, health check, logging, backup và drift.
10. **Ghi lại nguyên nhân.** Lưu operation ID, request ID, số lần retry, side effect và quyết định xử lý.

### Khi nào cần dừng và escalate?

Chuyển người vận hành hoặc incident commander khi:

- Không xác định được lần ghi trước đã thành công hay chưa.
- Có nguy cơ xóa dữ liệu hoặc thay thế resource stateful.
- State lock thuộc một operation chưa rõ trạng thái.
- Có nhiều writer cùng thay đổi resource.
- Retry đã vượt budget hoặc tạo tải lớn cho dependency.
- Credential, IAM policy hoặc network bị thay đổi ngoài dự kiến.
- Compensating action có thể gây tác dụng phụ lớn hơn.

Không dùng retry để che một tình huống cần quyết định nghiệp vụ hoặc điều tra sự cố.

## Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Retry mọi lỗi | Lặp lỗi vĩnh viễn và tăng tải | Phân loại lỗi và allowlist retryable errors |
| Retry ngay không chờ | Tạo retry storm và throttling nặng hơn | Exponential backoff, jitter và retry budget |
| Tạo idempotency key mới mỗi lần | Server coi mỗi lần là operation mới | Giữ key ổn định cho cùng ý định |
| Coi timeout là thất bại chắc chắn | Tạo resource hoặc side effect trùng | Query/reconcile trước khi gửi lại |
| Retry ở nhiều tầng | Số request tăng theo tích số | Chọn một tầng retry chính, truyền deadline |
| Chạy lại Terraform apply ngay | Xung đột lock hoặc thực hiện hành động chưa được review | Xác minh operation/state rồi tạo plan mới |
| Force-unlock khi apply còn chạy | Hai writer có thể cùng cập nhật state | Xác minh owner và process trước khi unlock |
| Bỏ qua lỗi 403/validation | Tốn request nhưng không khắc phục nguyên nhân | Sửa quyền hoặc input trước |
| Không lưu operation ID | Không thể kiểm tra kết quả sau timeout | Ghi correlation và operation metadata |
| Tin checkpoint mà không kiểm tra thực tế | Bỏ qua bước đã bị thay đổi sau checkpoint | Đối chiếu checkpoint với resource state |

## Checklist thiết kế thao tác có thể retry

- Thao tác là read, set-state, create, update hay delete?
- API có tài liệu về retry semantics và idempotency không?
- Có idempotency key hoặc unique operation ID ổn định không?
- Cùng key có được dùng lại với cùng payload qua các lần retry không?
- Nếu timeout, có cách query operation/resource để xác định kết quả không?
- Có phân biệt lỗi tạm thời, lỗi vĩnh viễn và conflict không?
- Backoff có exponential, jitter, cap và tôn trọng `Retry-After` không?
- Có max attempts, total deadline và retry budget không?
- Các tầng ứng dụng, SDK, proxy và provider có retry chồng nhau không?
- Có concurrency limit, lock hoặc deduplication khi nhiều worker chạy đồng thời không?
- Side effect có thể đảo ngược không; compensating action đã được kiểm thử chưa?
- Log có operation ID, request ID, attempts và kết quả mà không lộ secret không?

## Checklist xử lý lỗi triển khai IaC

- Pipeline/apply cũ còn chạy hay đã dừng?
- State lock thuộc operation nào và có writer còn hoạt động không?
- Backend, workspace, account và region có đúng không?
- Provider/API đã tạo hoặc cập nhật một phần resource chưa?
- State có phản ánh các resource đã hoàn tất không?
- Có cần query operation status hoặc cloud audit log trước khi retry không?
- Lần retry có dùng cùng idempotency key/operation ID nếu API yêu cầu không?
- Có cần plan mới vì state hoặc infrastructure đã thay đổi không?
- Plan mới có destroy/replace hoặc side effect ngoài dự kiến không?
- Dữ liệu, backup, IAM và network có được xác minh sau phục hồi không?
- Số lần retry và nguyên nhân lỗi đã được ghi nhận chưa?

Retry là một công cụ phục hồi, không phải cách xử lý mặc định cho mọi lỗi. Khi phân loại đúng lỗi, thiết kế idempotency, kiểm tra trạng thái sau timeout, giới hạn backoff và kiểm soát side effect, nhóm có thể thử lại những thao tác thực sự an toàn mà không nhân đôi thay đổi hoặc làm sự cố lan rộng. Với IaC, điều đó có nghĩa xác minh state và resource thực tế trước khi apply lại, chỉ dùng plan còn hợp lệ và luôn review tác động của lần thực thi tiếp theo.
