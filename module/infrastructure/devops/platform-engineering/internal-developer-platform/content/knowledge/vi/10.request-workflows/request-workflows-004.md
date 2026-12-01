# Tính lũy đẳng và chống tạo tài nguyên trùng khi người dùng gửi lại yêu cầu

Trong Internal Developer Platform (IDP), lập trình viên có thể gửi yêu cầu tạo database, namespace, bucket, queue hoặc môi trường triển khai qua portal, CLI hay API. Những thao tác này thường mất nhiều giây hoặc vài phút vì workflow phải kiểm tra chính sách, gọi cloud provider, cấu hình quyền và cập nhật service catalog. Trong lúc chờ, trình duyệt có thể timeout, kết nối mạng bị ngắt hoặc người dùng bấm nút gửi nhiều lần. Client có thể không biết yêu cầu đầu tiên đã được xử lý hay chưa và gửi lại.

Nếu mỗi lần gửi đều tạo một thao tác mới, hệ thống có thể cấp phát nhiều database, tạo nhiều namespace hoặc khởi chạy nhiều workflow giống nhau. Hậu quả gồm chi phí tăng, tài nguyên mồ côi, cấu hình không nhất quán và khó xác định tài nguyên nào là kết quả chính thức. Ngược lại, nếu hệ thống chặn mọi yêu cầu giống nhau một cách cứng nhắc, người dùng có thể không tạo được một tài nguyên hợp lệ mới khi họ thực sự muốn bắt đầu một lần cấp phát khác.

Tính lũy đẳng (idempotency) và chống trùng (deduplication) giải quyết hai khía cạnh liên quan nhưng khác nhau. Idempotency bảo đảm việc gửi lại cùng một ý định thao tác không tạo thêm hiệu ứng ngoài ý muốn. Deduplication nhận diện và xử lý những yêu cầu hoặc tài nguyên trùng theo một quy tắc nghiệp vụ. IDP cần kết hợp chúng với lưu trạng thái bền vững, kiểm soát đồng thời, retry an toàn và đối soát với hệ thống cấp phát bên ngoài.

## 1. Tình huống gây tạo tài nguyên trùng

Một yêu cầu self-service có thể bị gửi lại vì nhiều lý do:

- Người dùng nhấn nút Submit hai lần vì giao diện không phản hồi ngay.
- Browser hoặc CLI timeout dù server vẫn đang xử lý.
- Client mất kết nối sau khi server đã nhận request nhưng trước khi nhận response.
- API gateway hoặc proxy retry request theo chính sách mạng.
- Người dùng refresh trang rồi gửi lại form.
- Worker xử lý workflow bị restart và queue giao lại message.
- Event bị phát lại sau khi consumer chưa xác nhận đã xử lý.
- Một bước cấp phát đã thành công ở provider nhưng workflow chưa ghi được kết quả vào database nội bộ.

Ví dụ, lập trình viên yêu cầu tạo một database PostgreSQL cho dịch vụ order-service ở môi trường staging. IDP nhận request, gọi provider tạo database và chờ kết quả. Database đã được tạo, nhưng response từ provider hoặc response từ IDP bị mất trên đường truyền. Người dùng chỉ thấy timeout. Nếu họ gửi lại như một yêu cầu mới, IDP có thể tạo thêm database thứ hai.

Điểm khó là timeout không cho biết thao tác đã thất bại. Nó chỉ cho biết client không nhận được kết quả trong thời gian chờ. Hệ thống cần có cách để client hỏi lại cùng một thao tác và nhận được cùng kết quả, kể cả khi xử lý ban đầu đã hoàn tất hoặc vẫn đang chạy.

## 2. Idempotency là gì?

Một thao tác có tính lũy đẳng khi thực hiện một lần hay lặp lại nhiều lần với cùng một ý định đều dẫn đến cùng trạng thái cuối cùng, không tạo thêm hiệu ứng nghiệp vụ ngoài dự kiến.

Ví dụ:

- Đặt trạng thái một resource thành Ready nhiều lần vẫn giữ trạng thái Ready.
- Gửi lại yêu cầu tạo resource với cùng idempotency key trả về cùng operation và cùng resource.
- Yêu cầu gán một team làm owner của service đã thuộc team đó không tạo thêm bản ghi owner trùng.

Một thao tác không lũy đẳng có thể tạo thêm hiệu ứng mỗi lần chạy:

- Mỗi lần gọi API tạo database lại tạo một instance mới.
- Mỗi lần xử lý event gửi thêm một email thông báo.
- Mỗi lần chạy bước cấp quyền lại tạo thêm một policy binding trùng.

Idempotency không có nghĩa mọi request giống nhau đều phải trả cùng response trong mọi hoàn cảnh. Nó có nghĩa cùng một định danh thao tác, cùng phạm vi và cùng nội dung yêu cầu phải được xử lý theo một hợp đồng nhất quán.

### 2.1. Idempotency và deduplication khác nhau thế nào?

| Khái niệm | Câu hỏi chính | Cơ chế điển hình | Ví dụ |
|---|---|---|---|
| Idempotency | Nếu cùng một thao tác bị gửi lại thì điều gì xảy ra? | Idempotency key, lưu kết quả và operation state | Retry request tạo database trả lại operation cũ |
| Request deduplication | Hai request khác ID có phải cùng một yêu cầu nghiệp vụ không? | Business key, request fingerprint, quy tắc unique | Hai form cùng yêu cầu một database cho cùng service/environment |
| Resource uniqueness | Có được phép tồn tại nhiều tài nguyên loại này trong phạm vi này không? | Unique constraint, natural key, policy | Mỗi service chỉ có một database primary ở staging |
| Event deduplication | Message được giao lại có bị xử lý lặp không? | Event ID, inbox table, processed marker | Consumer chỉ áp dụng event ResourceProvisioned một lần |

Idempotency key xử lý việc retry cùng một ý định. Nó không tự ngăn hai client tạo cùng một tài nguyên bằng hai key khác nhau. Để tránh trùng theo nghiệp vụ, cần thêm business key hoặc ràng buộc duy nhất phù hợp.

## 3. Phân biệt request ID, idempotency key, operation ID và resource ID

Các định danh này thường xuất hiện cùng nhau nhưng có mục đích khác nhau:

| Định danh | Ai tạo | Phạm vi | Mục đích |
|---|---|---|---|
| Request ID | Gateway hoặc server | Một lần truyền request | Truy vết một lần gọi HTTP |
| Idempotency key | Client hoặc server theo hợp đồng | Một ý định nghiệp vụ được retry | Nhận diện các lần gửi lại cùng thao tác |
| Operation ID | IDP | Một workflow xử lý yêu cầu | Theo dõi tiến trình dài hạn |
| Resource ID | IDP hoặc resource manager | Một tài nguyên logic | Tham chiếu tài nguyên được tạo |
| Provider resource ID | Cloud/provider | Một đối tượng vật lý | Ánh xạ tới tài nguyên thực tế |
| Correlation ID | Hệ thống gọi hoặc workflow | Một chuỗi xử lý liên hệ | Ghép log, event và bước thực hiện |

Một lần retry có request ID mới nhưng giữ nguyên idempotency key. Các lần gửi lại đó cùng trỏ tới một operation ID và cuối cùng cùng một resource ID. Nếu thao tác tạo một resource mới có chủ đích, client tạo idempotency key mới.

Không nên dùng request ID làm idempotency key vì mỗi lần retry thường có request ID khác nhau. Cũng không nên dùng resource ID làm operation ID: một resource có thể trải qua nhiều operation như provision, resize, rotate credentials và delete.

## 4. Thiết kế idempotency key

Idempotency key là token đại diện cho một ý định thao tác. Client tạo key một lần khi người dùng xác nhận hành động và giữ nguyên key cho mọi lần retry của ý định đó.

Một key tốt cần:

- Duy nhất trong phạm vi đã định.
- Có đủ độ ngẫu nhiên để tránh va chạm và khó đoán.
- Không chứa mật khẩu, token, dữ liệu cá nhân hoặc thông tin nghiệp vụ nhạy cảm.
- Được gửi lại nguyên vẹn trong các lần retry.
- Có thời hạn lưu giữ được công bố.
- Được ràng buộc với người gọi, tenant, operation type và nội dung request.

Có thể dùng UUID hoặc chuỗi ngẫu nhiên đủ entropy. Không nên tạo key chỉ từ tên dịch vụ hoặc timestamp vì nhiều yêu cầu hợp lệ có thể trùng nhau hoặc người ngoài có thể đoán được.

### 4.1. Phạm vi của key

Key cần được phân vùng để một tenant không thể vô tình hoặc cố ý chiếm key của tenant khác. Một phạm vi lưu trữ có thể là:

**tenant ID + principal ID + operation type + idempotency key**

Tùy mô hình bảo mật, có thể dùng tenant và client application thay cho principal cá nhân. Điều quan trọng là scope phải ổn định trong suốt retry và ngăn request của người dùng này nhận kết quả thao tác của người dùng khác.

Ví dụ, hai team có thể cùng dùng chuỗi key create-db-001, nhưng nếu key được scope theo tenant và principal thì chúng không xung đột. IDP vẫn cần kiểm tra quyền truy cập vào operation khi trả lại kết quả.

### 4.2. Gửi key trong API

Một API tạo database có thể dùng header:

~~~http
POST /platform/v1/resources/databases
Idempotency-Key: 7b4e1b7e-2f5b-4e6d-9f6c-8a7a3c5e9d10
Content-Type: application/json
~~~

~~~json
{
  "serviceId": "svc-order",
  "environmentId": "env-staging",
  "engine": "postgresql",
  "size": "small",
  "backupPolicy": "standard"
}
~~~

Client phải dùng lại đúng key này khi retry vì không biết request đầu tiên đã được xử lý đến đâu. Nếu người dùng thay đổi size từ small sang medium, đó là một ý định khác; client cần tạo key mới hoặc yêu cầu người dùng xác nhận việc tạo operation mới.

### 4.3. Key không phải bằng chứng xác thực

Idempotency key chỉ giúp nhận diện thao tác. Nó không thay thế access token, session, chữ ký request hay authorization. Khi client gửi lại key, server vẫn phải xác thực danh tính và kiểm tra quyền xem operation hoặc resource tương ứng.

Không nên cho phép bất kỳ ai biết key cũng có thể lấy response chứa endpoint hoặc thông tin tài nguyên. Response replay phải được bảo vệ bằng cùng quy tắc phân quyền như truy vấn operation thông thường.

## 5. Request fingerprint và phát hiện key bị dùng sai

Server cần kiểm tra request gửi lại có thực sự giống nội dung ban đầu hay không. Có thể tạo request fingerprint bằng cách chuẩn hóa payload rồi băm nội dung đã chuẩn hóa.

Fingerprint thường bao gồm:

- HTTP method hoặc operation type.
- API version.
- Tenant và phạm vi nghiệp vụ.
- Resource type và các thuộc tính quyết định kết quả.
- Body đã canonicalize.
- Các header có ảnh hưởng đến semantics.

Không nên đưa dữ liệu biến động không ảnh hưởng nghiệp vụ như request timestamp hoặc trace ID vào fingerprint. Nếu không, cùng một ý định retry có thể tạo fingerprint khác nhau.

Ví dụ, hai JSON sau có thứ tự trường khác nhau nhưng cùng nội dung:

~~~json
{"serviceId":"svc-order","size":"small","engine":"postgresql"}
~~~

~~~json
{"engine":"postgresql","serviceId":"svc-order","size":"small"}
~~~

Nếu chỉ băm chuỗi raw JSON, hai payload sẽ có hash khác nhau. Canonicalization cần chuẩn hóa thứ tự key, cách biểu diễn số, giá trị mặc định và những khác biệt cú pháp không làm thay đổi ý nghĩa.

Quy tắc quan trọng:

- Cùng scope, cùng key, cùng fingerprint: trả lại operation hoặc kết quả đã có.
- Cùng scope, cùng key, khác fingerprint: từ chối với lỗi conflict.
- Khác key nhưng cùng business identity: áp dụng quy tắc deduplication hoặc uniqueness.

Ví dụ response khi key bị dùng lại với nội dung khác:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
~~~

~~~json
{
  "code": "IDEMPOTENCY_KEY_REUSED",
  "message": "Idempotency key đã được dùng cho một payload khác.",
  "operationId": "op-01J9A2B3"
}
~~~

Server không nên âm thầm coi request mới là thao tác cũ nếu nội dung khác, vì có thể khiến người dùng tưởng đã tạo resource với cấu hình mới trong khi hệ thống đang trả kết quả của cấu hình cũ.

## 6. Lưu idempotency record bền vững

Không thể chỉ lưu key trong bộ nhớ của một API instance. Khi server restart, request được chuyển sang instance khác hoặc worker chạy ở node khác, bộ nhớ cục bộ không còn là nguồn sự thật chung.

IDP cần lưu idempotency record trong kho dữ liệu bền vững, thường cùng hệ thống lưu operation. Một record có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| scope | Tenant, principal/client và loại thao tác |
| key | Idempotency key |
| request_hash | Fingerprint của payload đã chuẩn hóa |
| operation_id | Operation được tạo cho ý định này |
| resource_id | Resource logic nếu đã được xác định |
| state | Trạng thái xử lý |
| response_status | HTTP status hoặc mã kết quả cần replay |
| response_body/reference | Kết quả đã lưu hoặc tham chiếu an toàn |
| created_at | Thời điểm tiếp nhận |
| expires_at | Thời điểm hết hạn theo policy |
| last_updated_at | Thời điểm cập nhật gần nhất |

Ràng buộc duy nhất trên cặp scope và key là phần quan trọng để hai request đồng thời không cùng tạo record riêng. Việc kiểm tra rồi mới insert bằng hai thao tác tách biệt có thể tạo race condition.

Ví dụ schema minh họa:

~~~sql
CREATE TABLE idempotency_record (
    scope_key       VARCHAR(256) NOT NULL,
    idempotency_key VARCHAR(128) NOT NULL,
    request_hash    VARCHAR(128) NOT NULL,
    operation_id    VARCHAR(64) NOT NULL,
    resource_id     VARCHAR(64),
    state           VARCHAR(32) NOT NULL,
    response_status INTEGER,
    response_body   JSON,
    created_at      TIMESTAMP NOT NULL,
    updated_at      TIMESTAMP NOT NULL,
    expires_at      TIMESTAMP NOT NULL,
    PRIMARY KEY (scope_key, idempotency_key),
    UNIQUE (operation_id)
);
~~~

Schema chỉ minh họa. Hệ thống thực tế cần xác định cách mã hóa response, phân quyền đọc, index cho dọn record hết hạn, kích thước payload và quy tắc lưu dữ liệu nhạy cảm. Có thể lưu response reference thay vì toàn bộ body nếu kết quả chứa thông tin thay đổi theo quyền hoặc không nên lưu lâu.

### 6.1. Ghi nhận key trước khi tạo hiệu ứng bên ngoài

Một trình tự an toàn thường là:

1. Xác thực request và kiểm tra schema.
2. Chuẩn hóa payload và tính fingerprint.
3. Trong transaction, thử tạo idempotency record cùng operation ở trạng thái Accepted.
4. Nếu key đã tồn tại, đọc record hiện có và so fingerprint.
5. Nếu key mới, commit record trước khi worker thực hiện side effect.
6. Worker tiếp nhận operation và chạy workflow.

Việc lưu record trước khi gọi provider tạo ra điểm tham chiếu bền vững. Nếu API instance dừng sau khi commit, worker khác vẫn có thể tìm operation và tiếp tục.

Không nên giữ transaction database mở trong suốt thời gian gọi cloud provider. Provider có thể mất nhiều giây hoặc timeout; transaction dài sẽ giữ lock và làm giảm khả năng mở rộng. Dùng operation state và worker để tách tiếp nhận khỏi xử lý dài hạn.

## 7. Xử lý hai request đồng thời

Một lỗi phổ biến là kiểm tra key trước rồi mới tạo tài nguyên:

1. Request A truy vấn và không thấy key.
2. Request B cũng truy vấn và không thấy key.
3. Cả A và B đều gọi provider.
4. Hai tài nguyên được tạo trước khi hệ thống phát hiện trùng.

Đây là race condition. Khóa trong bộ nhớ của một server không đủ nếu API chạy nhiều replica. Cần dùng cơ chế đồng bộ ở tầng dữ liệu hoặc một coordinator phân tán có độ tin cậy phù hợp.

Các biện pháp thường dùng:

- Unique constraint hoặc atomic insert cho idempotency record.
- Transaction để tạo record và operation nhất quán.
- Row lock hoặc compare-and-swap khi chuyển trạng thái.
- Lease/lock có thời hạn cho worker thực hiện operation.
- Fencing token hoặc version để worker cũ không ghi đè kết quả của worker mới.
- Unique constraint cho business key nếu nghiệp vụ chỉ cho phép một resource trong phạm vi nhất định.

Ví dụ, request A thắng thao tác insert. Request B gặp unique conflict, đọc record của A, so fingerprint rồi trả về cùng operation ID. Chỉ worker gắn với operation đó được phép tiến hành cấp phát.

### 7.1. Khóa không thay thế trạng thái bền vững

Distributed lock có thể giúp giảm việc nhiều worker cùng xử lý một operation, nhưng lock có thể hết hạn trong lúc worker cũ vẫn chạy hoặc mất kết nối với hệ thống lock. Nếu chỉ dựa vào lock, hai worker vẫn có thể cùng thực hiện side effect.

Operation cần có version hoặc fencing token. Khi worker nhận lease mới, token tăng lên; các cập nhật trạng thái phải kiểm tra token hiện hành. Hệ thống đích cũng nên nhận idempotency token nếu hỗ trợ. Với provider không hỗ trợ fencing, cần kết hợp external ID, tag và reconciliation để tránh tạo trùng.

## 8. State machine cho một yêu cầu idempotent

Một operation cấp phát thường kéo dài và có thể bị retry ở nhiều lớp. State machine giúp định nghĩa rõ khi nào request đã được nhận, khi nào resource đang được tạo và khi nào kết quả đã xác minh.

| Trạng thái | Ý nghĩa | Xử lý khi nhận cùng key |
|---|---|---|
| Accepted | Request hợp lệ và đã được ghi nhận | Trả cùng operation đang chờ |
| Validating | Đang kiểm tra policy, quota và dependency | Trả cùng operation |
| Provisioning | Đang gọi provider hoặc cấu hình resource | Trả cùng operation, không tạo workflow mới |
| Reconciling | Kết quả bên ngoài chưa rõ, đang đối soát | Trả cùng operation và trạng thái đang xác minh |
| Succeeded | Resource đã sẵn sàng và được ghi nhận | Replay kết quả thành công |
| Failed | Operation kết thúc với lỗi đã xác định | Replay lỗi hoặc hướng dẫn tạo operation mới theo policy |
| Cancelled | Đã hủy theo quy tắc | Replay trạng thái hủy |
| NeedsAttention | Không thể tự xác minh hoặc cần người can thiệp | Trả cùng operation và hướng dẫn hỗ trợ |

~~~mermaid
stateDiagram-v2
    [*] --> Accepted
    Accepted --> Validating
    Validating --> Provisioning: Policy đạt
    Validating --> Failed: Policy hoặc quota không đạt
    Provisioning --> Succeeded: Provider xác nhận và inventory cập nhật
    Provisioning --> Reconciling: Timeout hoặc kết quả không rõ
    Reconciling --> Succeeded: Tìm thấy đúng resource
    Reconciling --> Provisioning: Xác nhận chưa tạo, retry an toàn
    Reconciling --> NeedsAttention: Không thể xác định kết quả
    Provisioning --> Failed: Lỗi cuối cùng đã xác nhận
    Accepted --> Cancelled: Hủy trước side effect
    Validating --> Cancelled: Hủy trước side effect
    Succeeded --> [*]
    Failed --> [*]
    Cancelled --> [*]
    NeedsAttention --> [*]
~~~

Không phải mọi trạng thái đều cần được công khai với cùng mức chi tiết. Nhưng server cần lưu đủ trạng thái nội bộ để xử lý retry, điều tra và tiếp tục workflow sau restart.

### 8.1. Request đang xử lý

Nếu cùng key được gửi khi operation còn Accepted, Validating hoặc Provisioning, server không tạo operation mới. Server có thể trả 202 Accepted cùng operation ID và URL truy vấn trạng thái:

~~~http
HTTP/1.1 202 Accepted
Location: /platform/v1/operations/op-01J9A2B3
Retry-After: 3
Content-Type: application/json
~~~

~~~json
{
  "operationId": "op-01J9A2B3",
  "state": "Provisioning",
  "resourceId": null
}
~~~

Client có thể truy vấn GET /operations/op-01J9A2B3 hoặc tiếp tục gửi lại request cùng key theo hợp đồng. Cả hai cách đều tham chiếu cùng operation.

### 8.2. Request đã hoàn tất

Nếu operation đã Succeeded, server trả lại kết quả đã lưu hoặc kết quả hiện tại của cùng resource. Response có thể thêm header Idempotency-Replayed: true để client biết đây là kết quả replay.

Không nên gọi provider lần nữa chỉ để tạo lại response. Nếu resource đã bị xóa sau khi operation thành công, việc retry key cũ vẫn không nên tạo resource mới. Người dùng cần gửi một ý định mới với key mới để tạo resource mới.

### 8.3. Request đã thất bại

Hợp đồng cần phân biệt lỗi trước side effect và lỗi không rõ kết quả:

- Lỗi validation hoặc policy trước khi gọi provider có thể được lưu như kết quả cuối cùng cho key đó. Người dùng sửa payload thì tạo key mới.
- Lỗi tạm thời trước side effect có thể cho phép workflow tiếp tục retry trong cùng operation.
- Timeout sau khi gửi lệnh tới provider phải chuyển sang Reconciling, không vội kết luận thất bại.
- Lỗi cuối cùng đã xác minh có thể trả lại cùng kết quả lỗi khi retry key cũ; thao tác mới cần key mới.

Quy tắc phải được công bố để client không tự tạo key mới mỗi khi gặp lỗi mạng, gây ra nhiều operation song song.

## 9. Chống trùng theo khóa nghiệp vụ

Idempotency key chỉ nhận diện cùng một ý định được gửi lại. Người dùng có thể vô tình gửi hai request khác key nhưng cùng muốn tạo một tài nguyên logic.

Ví dụ:

- Hai tab cùng mở form tạo database cho order-service ở staging.
- Một pipeline và một lập trình viên cùng khởi tạo namespace cho cùng ứng dụng.
- Một automation gửi request lại nhưng tạo key mới sau khi timeout.

Nếu nghiệp vụ quy định chỉ có một database primary cho mỗi cặp service/environment, IDP cần business key như:

**tenant + resource type + service ID + environment ID + role**

Ràng buộc duy nhất này ngăn hai request có idempotency key khác nhau cùng tạo một logical resource không được phép tồn tại nhiều bản.

### 9.1. Chọn business key đúng

Business key phải phản ánh quy tắc nghiệp vụ chứ không chỉ là chuỗi tên:

| Trường hợp | Business key có thể dùng | Lưu ý |
|---|---|---|
| Một database primary cho service/environment | tenant, service ID, environment ID, role | Replica hoặc shard cần role khác |
| Một namespace cho application/environment | tenant, cluster ID, application ID, environment ID | Tên namespace có thể đổi |
| Một bucket theo mục đích lưu trữ | tenant, service ID, data purpose | Có thể có nhiều bucket theo phân loại |
| Một preview environment cho mỗi pull request | repository ID, pull request number, lifecycle scope | Pull request khác nhau là resource khác nhau |
| Một request cấp quyền cho principal | tenant, principal ID, target ID, permission set | Cần xem xét thời hạn và approval |

Không nên áp dụng unique key quá rộng. Nếu một service hợp lệ cần nhiều database theo vai trò primary, analytics và archive, key chỉ gồm service ID và environment ID sẽ chặn các resource hợp lệ.

### 9.2. Unique constraint tại nơi lưu dữ liệu

Kiểm tra business key bằng truy vấn trước khi insert vẫn có race condition. Nếu hai request đồng thời cùng thấy chưa có resource, cả hai có thể tạo một bản ghi.

Nên thực thi quy tắc bằng unique constraint hoặc thao tác atomic tại nguồn dữ liệu có thẩm quyền. Khi xung đột xảy ra, API cần trả về resource hiện có nếu caller được phép truy cập, hoặc lỗi conflict kèm hướng dẫn nếu request không thể được gộp.

~~~sql
CREATE UNIQUE INDEX one_primary_database_per_service_env
ON platform_resource (
    tenant_id,
    service_id,
    environment_id,
    resource_role
)
WHERE resource_type = 'database'
  AND lifecycle_state IN ('Requested', 'Provisioning', 'Ready');
~~~

Đây là ví dụ minh họa. Điều kiện index cần phù hợp với database engine và quy tắc lifecycle. Khi resource bị xóa hoặc archived, tổ chức cần quyết định business key có được dùng lại không, có thời gian chờ hay phải có approval.

## 10. Provider reconciliation khi kết quả không rõ

Một thách thức quan trọng là IDP và cloud provider thường không nằm trong cùng một transaction. IDP có thể ghi operation vào database, gọi provider tạo resource, rồi bị crash trước khi lưu provider ID. Khi khởi động lại, IDP không biết lệnh đã thành công hay chưa.

Đây là tình huống không thể giải quyết chỉ bằng cách retry HTTP request. Hệ thống phải đối soát trạng thái thực tế ở provider.

### 10.1. Dùng provider idempotency token

Nếu provider hỗ trợ client token hoặc idempotency token, IDP nên gửi một token ổn định được tạo từ operation. Mọi lần retry cùng operation dùng lại token đó để provider nhận diện cùng lệnh.

Token ở provider nên được lưu cùng operation để worker mới có thể tiếp tục. Không tạo token mới mỗi lần worker retry.

### 10.2. Gắn metadata để tìm resource đã tạo

Nếu provider không có idempotency token, IDP có thể gắn tag hoặc label vào resource khi tạo:

- Platform operation ID.
- Platform resource ID.
- Tenant hoặc project ID phù hợp.
- Resource fingerprint hoặc correlation ID.

Sau timeout, controller tìm resource có metadata tương ứng. Nếu tìm thấy đúng một resource và xác minh được cấu hình, nó liên kết provider ID vào record hiện tại thay vì tạo mới.

Nếu tìm thấy nhiều resource cùng gắn một operation ID, workflow cần chuyển sang NeedsAttention hoặc quy trình cleanup có kiểm soát. Không tự xóa một resource chỉ dựa vào tên vì có thể là tài nguyên hợp lệ của một thao tác khác.

### 10.3. Trường hợp không tìm thấy resource

Không tìm thấy resource ngay sau timeout chưa chắc có nghĩa provider chưa tạo. Có thể API provider có eventual consistency hoặc truy vấn inventory bị trễ. Cần có retry/backoff và giới hạn thời gian đối soát. Chỉ khi xác nhận trạng thái chưa tạo theo tiêu chí đã định, worker mới tiếp tục gọi lệnh cấp phát.

~~~mermaid
flowchart TD
    A["IDP gửi lệnh tạo resource"] --> B{"Nhận được kết quả provider?"}
    B -- "Có" --> C["Lưu external ID và xác minh"]
    B -- "Không rõ / timeout" --> D["Chuyển operation sang Reconciling"]
    D --> E["Tìm theo provider token hoặc platform tags"]
    E --> F{"Tìm thấy resource?"}
    F -- "Có, đúng một" --> G["Liên kết resource hiện có"]
    F -- "Có nhiều" --> H["NeedsAttention và xử lý ngoại lệ"]
    F -- "Chưa thấy" --> I["Retry truy vấn với backoff"]
    I --> J{"Đã đủ bằng chứng chưa tạo?"}
    J -- "Chưa" --> I
    J -- "Rồi" --> K["Retry lệnh bằng cùng provider token"]
    K --> B
    C --> L["Operation Succeeded"]
    G --> L
~~~

## 11. Idempotency trong workflow nhiều bước

Một request cấp phát có thể gồm nhiều bước: kiểm tra quota, tạo network rule, tạo database, cấu hình secret, đăng ký catalog và gửi thông báo. Toàn bộ workflow không thể luôn được đặt trong một transaction duy nhất.

Mỗi bước cần có trạng thái, input/output và cơ chế retry riêng. Có thể gắn step key theo:

**operation ID + step name + step version**

Ví dụ:

| Bước | Side effect | Cách làm retry an toàn |
|---|---|---|
| Validate quota | Đọc dữ liệu | Có thể chạy lại với cùng snapshot hoặc kiểm tra lại theo policy |
| Reserve quota | Cập nhật quota | Ghi reservation có operation ID duy nhất |
| Create database | Gọi provider | Dùng provider token hoặc reconcile theo tag |
| Configure access | Tạo role/binding | Dùng tên/ID ổn định và kiểm tra trạng thái trước khi tạo |
| Register catalog | Ghi catalog entry | Upsert theo platform resource ID |
| Publish event | Gửi message | Transactional outbox với event ID ổn định |
| Notify owner | Gửi thông báo | Dùng notification key hoặc chấp nhận at-least-once có kiểm soát |

Không nên giả định retry toàn bộ workflow là an toàn. Nếu database đã tạo nhưng bước đăng ký catalog thất bại, workflow nên tiếp tục từ bước catalog hoặc đối soát, không chạy lại bước tạo database mà không kiểm tra.

### 11.1. Saga và compensation

Với workflow có nhiều side effect, Saga có thể điều phối các bước và hành động bù (compensation) khi thất bại. Ví dụ, nếu đã reserve quota và tạo database nhưng không thể cấu hình mạng, hệ thống có thể giữ resource để sửa lỗi hoặc thực hiện xóa theo chính sách.

Compensation không phải rollback nguyên tử. Một database đã được tạo và có thể đã chứa dữ liệu không thể đơn giản xem như chưa từng tồn tại. Hành động bù phải được thiết kế theo nghiệp vụ, có audit và có thể cần approval.

## 12. Event deduplication và transactional outbox/inbox

Workflow thường phát event để inventory, audit, notification và hệ thống khác cập nhật trạng thái. Message broker có thể giao lại một event nếu consumer không xác nhận kịp. Consumer cần xử lý duplicate.

### 12.1. Transactional outbox

Nếu IDP cập nhật resource thành Ready rồi phát event, có thể xảy ra:

- Database commit thành công nhưng publish event thất bại.
- Publish event thành công nhưng database transaction rollback.

Transactional outbox giải quyết bằng cách ghi thay đổi resource và event cần phát trong cùng một transaction database. Một publisher riêng đọc outbox và gửi message. Nếu publisher gửi lặp, consumer vẫn cần deduplicate theo event ID.

### 12.2. Inbox hoặc processed-event table

Consumer có thể lưu event ID đã xử lý trong cùng transaction với thay đổi nghiệp vụ:

~~~sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(128) NOT NULL,
    event_id      VARCHAR(128) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Khi nhận event, consumer thử insert cặp consumer_name và event_id. Nếu đã tồn tại, message là duplicate và không áp dụng side effect lần nữa. Việc ghi marker và cập nhật dữ liệu nghiệp vụ cần nằm trong cùng transaction để tránh đánh dấu đã xử lý nhưng thay đổi thực tế chưa commit.

Outbox/inbox giúp xử lý giao nhận at-least-once một cách an toàn hơn. Chúng không tạo ra exactly-once tuyệt đối trên toàn bộ hệ thống phân tán; mỗi side effect vẫn cần hợp đồng idempotent hoặc cơ chế đối soát riêng.

## 13. Semantics của HTTP và hợp đồng API

API cần mô tả rõ cách xử lý key và response ở từng tình huống:

| Tình huống | Hành vi gợi ý |
|---|---|
| Key mới, payload hợp lệ | Tạo operation, trả 202 hoặc 201 tùy hợp đồng |
| Cùng key, cùng payload, operation đang chạy | Trả cùng operation, thường là 202 |
| Cùng key, cùng payload, operation hoàn tất | Replay kết quả đã lưu |
| Cùng key, payload khác | 409 Conflict |
| Không có key với endpoint yêu cầu idempotency | 400 Bad Request |
| Key hết hạn | Theo policy; không âm thầm tạo lại nếu có nguy cơ duplicate |
| Key thuộc scope khác | Không tiết lộ record; xử lý như key mới trong scope hoặc từ chối theo policy |
| Business key đã tồn tại | Trả resource hiện có hoặc conflict theo quy tắc nghiệp vụ |

### 13.1. Mã trạng thái và response

Với thao tác dài hạn, 202 Accepted phù hợp khi server đã nhận operation nhưng chưa hoàn thành. Response nên có:

- Operation ID.
- State hiện tại.
- Link truy vấn trạng thái.
- Retry-After nếu client cần polling.
- Resource ID khi đã được xác định.

Khi request lặp lại sau khi hoàn tất, server có thể replay status code và body ban đầu hoặc trả response quy chiếu operation hiện tại. Điều quan trọng là hợp đồng phải nhất quán và không khởi tạo side effect mới.

### 13.2. Header và TTL

API có thể công bố thời hạn idempotency record bằng tài liệu hoặc response metadata. TTL phải dài hơn khoảng thời gian client có thể retry hợp lý và phù hợp với thời gian operation chạy. Với cấp phát tài nguyên có giá trị cao, nên giữ operation history hoặc tombstone lâu hơn thời gian giữ key nóng.

Không nên xóa record đang chạy chỉ vì hết TTL. Operation chưa kết thúc phải tiếp tục được theo dõi cho tới khi có trạng thái terminal hoặc được chuyển xử lý thủ công.

## 14. Quản lý key hết hạn và thao tác tạo lại

TTL quá ngắn làm retry muộn có thể tạo resource thứ hai. TTL quá dài làm storage tăng và có thể ngăn một client tái sử dụng key hợp lệ. Cần tách thời hạn:

- **Hot idempotency window:** thời gian giữ response và key để xử lý retry thông thường.
- **Operation history:** thời gian giữ lịch sử operation và resource link để truy vết.
- **Business uniqueness lifetime:** thời gian quy tắc nghiệp vụ ngăn tạo tài nguyên trùng còn hiệu lực.
- **Tombstone period:** thời gian giữ dấu vết key hoặc resource đã xóa để ngăn retry cũ tái tạo đối tượng ngoài ý muốn.

Khi key hết hạn, server cần có quy tắc rõ. Với operation đã hoàn tất, có thể giữ tombstone chứa key hash, fingerprint, operation ID và resource ID để phát hiện retry muộn. Nếu chỉ xóa hoàn toàn record, request cũ có thể được hiểu là request mới.

Khi người dùng thật sự muốn tạo resource mới sau khi resource cũ bị xóa, họ phải bắt đầu một ý định mới với key mới và đáp ứng business uniqueness policy. Nếu quy tắc cho phép một resource duy nhất trong mỗi service/environment, việc tạo lại có thể yêu cầu xác nhận rằng resource cũ đã kết thúc vòng đời.

## 15. Trải nghiệm người dùng khi gửi lại yêu cầu

Idempotency cần được hỗ trợ từ giao diện người dùng, không chỉ ở backend.

Portal hoặc CLI nên:

- Tạo key khi người dùng xác nhận một hành động mới.
- Giữ key trong suốt các lần retry của cùng hành động.
- Hiển thị trạng thái Đã nhận, Đang xử lý, Đang xác minh, Hoàn tất hoặc Cần hỗ trợ.
- Khi timeout, hướng dẫn người dùng kiểm tra operation hiện có thay vì nhấn tạo mới.
- Nếu payload thay đổi, giải thích đây là yêu cầu mới và cần key mới.
- Cho phép mở trang operation để xem lịch sử, resource ID và bước lỗi.
- Tránh gửi cùng request đồng thời từ nhiều nút hoặc nhiều event UI.

Nút Submit có thể bị disable sau lần nhấn đầu tiên để giảm double-click, nhưng đây chỉ là cải thiện trải nghiệm. Backend vẫn phải bảo đảm idempotency vì request có thể được gửi lại từ proxy, worker hoặc client khác.

### 15.1. Hành vi khi mất kết nối

Nếu client mất kết nối sau khi gửi request:

1. Giữ nguyên idempotency key và payload.
2. Khi kết nối lại, gửi lại request với cùng key hoặc truy vấn operation nếu đã biết operation ID.
3. Nếu server trả operation đang chạy, tiếp tục theo dõi.
4. Nếu server trả kết quả thành công đã lưu, hiển thị cùng resource.
5. Nếu server trả conflict do fingerprint khác, hiển thị rõ rằng key đang gắn với một request khác và yêu cầu người dùng kiểm tra.

Không nên tự động sinh key mới mỗi lần retry nền. Điều đó vô hiệu hóa cơ chế deduplication ở backend.

## 16. Bảo mật và quyền riêng tư

Idempotency record có thể chứa tenant, principal, payload hash, resource ID và response reference. Cần bảo vệ dữ liệu này như dữ liệu vận hành nội bộ.

Các nguyên tắc cần áp dụng:

- Scope key theo tenant và principal/client phù hợp.
- Kiểm tra authorization mỗi lần đọc hoặc replay operation.
- Không lưu raw secret hoặc token trong request body snapshot.
- Hash hoặc loại bỏ dữ liệu nhạy cảm trước khi tạo fingerprint nếu chúng không ảnh hưởng semantics.
- Không đưa key vào URL, log công khai hoặc analytics không cần thiết.
- Giới hạn độ dài và định dạng key để tránh lạm dụng storage.
- Rate limit việc tạo key mới và truy vấn operation.
- Áp dụng retention và quyền truy cập cho idempotency record.
- Audit các xung đột key, retry bất thường và hành vi cố truy cập scope khác.

Nếu payload có secret ảnh hưởng tới cấu hình resource, fingerprint cần phân biệt được giá trị nhưng không được lưu secret dạng rõ. Có thể dùng HMAC với secret quản lý an toàn để tạo fingerprint ổn định thay vì lưu raw value hoặc hash dễ bị dò từ điển.

## 17. Đo lường hiệu quả idempotency và deduplication

Một hệ thống có thể triển khai idempotency nhưng vẫn có lỗi nếu provider reconciliation chậm hoặc business key chưa đúng. Các chỉ số cần theo dõi gồm:

| Chỉ số | Ý nghĩa |
|---|---|
| Idempotency replay rate | Tỷ lệ request được nhận diện là retry của operation hiện có |
| Key/payload conflict rate | Tỷ lệ cùng key nhưng fingerprint khác |
| Concurrent duplicate attempts | Số lần nhiều request cùng tranh chấp một key hoặc business key |
| Duplicate resource incidents | Số tài nguyên trùng thực tế được phát hiện |
| Provider reconciliation rate | Tỷ lệ timeout cần đối soát với provider |
| Reconciliation success rate | Tỷ lệ tìm được hoặc xác minh được kết quả sau timeout |
| Stuck operation count | Số operation ở trạng thái trung gian quá thời hạn |
| Idempotency storage growth | Dung lượng record và tombstone đang lưu |
| Retry success rate | Tỷ lệ retry hoàn tất mà không tạo side effect trùng |
| Business uniqueness conflict rate | Tỷ lệ yêu cầu bị chặn vì resource logic đã tồn tại |

Nên phân tích theo loại resource, provider, client và môi trường. Tỷ lệ replay cao có thể cho thấy mạng không ổn định hoặc UI timeout quá ngắn; tỷ lệ conflict cao có thể phản ánh client tái sử dụng key sai hoặc form thay đổi payload trong lúc retry.

## 18. Kiểm thử idempotency

Kiểm thử cần bao gồm cả request API, workflow, database và provider adapter. Các tình huống quan trọng:

1. Gửi một request với key mới và xác nhận chỉ một operation được tạo.
2. Gửi lại cùng key, cùng payload sau khi hoàn tất; xác nhận cùng operation và resource ID.
3. Gửi lại cùng key khi operation đang chạy; xác nhận không tạo worker hoặc resource mới.
4. Dùng cùng key với payload khác; xác nhận trả conflict và không có side effect thứ hai.
5. Gửi hai request đồng thời cùng key; xác nhận unique constraint chỉ cho một record thắng.
6. Gửi hai key khác nhau nhưng cùng business key; xác nhận uniqueness policy được thực thi.
7. Giả lập timeout sau khi provider đã tạo resource nhưng trước khi IDP lưu external ID; xác nhận reconciliation tìm thấy resource cũ.
8. Restart worker giữa các bước; xác nhận operation tiếp tục từ trạng thái bền vững.
9. Phát lại cùng event nhiều lần; xác nhận consumer chỉ áp dụng side effect một lần.
10. Kiểm tra key hết hạn, tombstone và retry muộn.
11. Kiểm tra key ở tenant khác không thể đọc kết quả operation.
12. Kiểm tra resource đã bị xóa rồi gửi lại key cũ; xác nhận không tự tạo lại resource.

### 18.1. Kiểm thử lỗi ở các điểm quan trọng

Một test hữu ích mô phỏng crash ở các cửa sổ:

- Trước khi idempotency record được commit.
- Sau khi record commit nhưng trước khi worker nhận operation.
- Sau khi provider tạo resource nhưng trước khi lưu external ID.
- Sau khi resource được ghi nhận nhưng trước khi publish event.
- Sau khi consumer cập nhật dữ liệu nhưng trước khi acknowledge message.

Mỗi lần khởi động lại, hệ thống cần hội tụ về một trạng thái hợp lệ: một resource logic, số lượng tài nguyên vật lý đúng theo business rule và một operation có kết quả truy vết được.

## 19. Ví dụ end-to-end: tạo database có retry an toàn

Giả sử team Commerce yêu cầu một database PostgreSQL cho order-service ở staging. Quy tắc nghiệp vụ cho phép một database primary cho mỗi service và environment.

**Bước 1: Client tạo ý định.** Portal tạo idempotency key K1, gửi request với service ID, environment ID, engine và size.

**Bước 2: IDP tiếp nhận.** API xác thực người dùng, kiểm tra schema và quyền, tính fingerprint H1, rồi tạo idempotency record cùng operation OP1 trong một transaction. Unique constraint bảo đảm chỉ có một record cho scope và key K1.

**Bước 3: Kiểm tra business uniqueness.** IDP kiểm tra đã có database primary cho cặp service/environment hay chưa. Nếu chưa, nó reserve business key để request khác không tạo trùng.

**Bước 4: Cấp phát.** Worker gửi lệnh tới provider với token gắn với OP1, đồng thời gắn platform resource ID và operation ID vào metadata của tài nguyên.

**Bước 5: Client timeout.** Database đã được tạo nhưng response không tới browser. Portal giữ key K1 và gửi lại cùng request.

**Bước 6: Replay.** API tìm thấy record K1, xác nhận fingerprint vẫn là H1 và trả operation OP1 đang Provisioning hoặc đã Succeeded. Không tạo operation mới.

**Bước 7: Đối soát.** Nếu worker trước bị crash trước khi lưu provider ID, worker mới tìm tài nguyên theo provider token hoặc tag, xác minh đúng cấu hình và gắn external ID vào resource logic hiện có.

**Bước 8: Hoàn tất.** IDP cập nhật resource thành Ready, ghi event qua outbox và trả resource ID cho portal. Các lần retry sau với K1 đều trả cùng kết quả.

Nếu một người dùng khác gửi key K2 nhưng cùng yêu cầu database primary cho cùng service/environment, business uniqueness constraint phát hiện xung đột. IDP có thể trả resource hiện có nếu người gọi có quyền và request tương đương, hoặc trả 409 RESOURCE_ALREADY_EXISTS kèm hướng dẫn xem resource hiện tại.

## 20. Những sai lầm thường gặp

- **Tạo key mới cho mỗi lần retry:** server coi mỗi lần gửi là một ý định mới và có thể tạo nhiều resource.
- **Chỉ disable nút Submit ở frontend:** proxy, CLI hoặc worker vẫn có thể gửi lặp.
- **Lưu key trong memory của một API instance:** restart hoặc load balancing làm mất khả năng nhận diện.
- **Kiểm tra key rồi mới insert không atomic:** hai request đồng thời có thể cùng vượt qua bước kiểm tra.
- **Dùng idempotency key để thay business uniqueness:** hai key khác nhau vẫn có thể tạo cùng resource logic.
- **Cùng key nhưng payload khác vẫn trả kết quả cũ:** người dùng hiểu nhầm cấu hình đã được cập nhật.
- **Retry provider mù quáng sau timeout:** resource đã tạo nhưng response bị mất sẽ bị tạo lần nữa.
- **Đánh dấu Failed khi chưa biết provider đã làm gì:** retry tiếp theo có thể tạo side effect trùng.
- **Xóa idempotency record quá sớm:** retry muộn không còn được nhận diện.
- **Giữ operation ở trạng thái Provisioning vô hạn:** không có reconciliation hoặc timeout policy.
- **Coi distributed lock là bảo đảm duy nhất:** lease hết hạn có thể để worker cũ tiếp tục side effect.
- **Bỏ qua event deduplication:** consumer có thể tạo nhiều notification hoặc cập nhật lặp.
- **Không kiểm tra quyền khi replay response:** người dùng có key nhưng không có quyền vẫn đọc được thông tin resource.
- **Coi exactly-once là mặc định:** hệ thống phân tán cần thiết kế at-least-once delivery cùng idempotent side effects và reconciliation.

## 21. Quy trình triển khai trong IDP

Đội nền tảng có thể xây dựng năng lực này theo các bước:

1. **Phân loại thao tác:** xác định API nào tạo side effect, thao tác nào cần idempotency và business uniqueness.
2. **Định nghĩa contract:** quy định key format, scope, TTL, fingerprint, response replay và lỗi conflict.
3. **Thiết kế persistence:** tạo idempotency record, operation record, unique constraints và retention.
4. **Xây dựng state machine:** xác định trạng thái, transition, retry policy và reconciliation.
5. **Tích hợp provider:** dùng client token, tag hoặc external lookup để xác định kết quả cấp phát.
6. **Bảo vệ workflow nhiều bước:** step key, outbox/inbox, saga và compensation khi cần.
7. **Cập nhật client:** giữ key qua retry, hiển thị operation state và không tự sinh key mới khi timeout.
8. **Kiểm thử concurrency và failure window:** mô phỏng double submit, timeout, crash và event replay.
9. **Triển khai theo nhóm resource:** bắt đầu với thao tác có chi phí hoặc rủi ro tạo trùng cao.
10. **Theo dõi và điều chỉnh:** đo replay, conflict, duplicate resource, stuck operation và reconciliation.

Nên ưu tiên những thao tác tạo tài nguyên có chi phí cao hoặc khó thu hồi như database, storage, network và môi trường production. Sau khi hợp đồng ổn định, có thể áp dụng cùng mô hình cho cấp quyền, tạo pipeline, đăng ký catalog và các workflow khác.

## 22. Kết luận

Idempotency giúp cùng một ý định thao tác được gửi lại nhiều lần mà không tạo thêm hiệu ứng nghiệp vụ. Deduplication và business uniqueness ngăn những yêu cầu khác key nhưng cùng đại diện cho một tài nguyên logic bị tạo trùng. Hai cơ chế cần được hỗ trợ bởi key có scope rõ ràng, request fingerprint, record bền vững, unique constraint và state machine có thể tiếp tục sau restart.

Trong IDP, provider call và workflow nhiều bước không thể luôn nằm trong một transaction duy nhất. Vì vậy, hệ thống cần dùng provider token hoặc metadata để reconciliation, áp dụng outbox/inbox cho event, thiết kế retry theo từng bước và xử lý trạng thái không rõ một cách thận trọng. Khi portal, API, worker và provider adapter cùng tuân thủ hợp đồng này, người dùng có thể gửi lại yêu cầu an toàn sau timeout hoặc mất kết nối mà không vô tình tạo thêm tài nguyên.
