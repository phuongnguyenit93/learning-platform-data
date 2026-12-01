# Hiển thị trạng thái suy giảm thay vì khẳng định kết quả chưa được xác minh

Internal Developer Platform (IDP) thường thực hiện các thao tác bất đồng bộ: tạo project, cấp database, provision workspace, triển khai service, đồng bộ quyền hoặc chạy migration. Một request được API tiếp nhận chưa có nghĩa tài nguyên đã sẵn sàng. Một pipeline báo đã gửi lệnh deploy chưa có nghĩa workload đang chạy khỏe. Một dashboard không nhận được lỗi cũng chưa chứng minh dịch vụ hoạt động bình thường nếu telemetry đã ngừng cập nhật.

Giao diện và API của nền tảng cần phản ánh đúng điều đã biết. Khi có bằng chứng xác nhận thành công, có thể hiển thị trạng thái thành công. Khi chỉ một phần hoàn tất, dữ liệu cũ, dependency mất kết nối hoặc kết quả chưa được kiểm chứng, trạng thái cần thể hiện rõ sự suy giảm hoặc chưa xác định. Việc hiển thị `Healthy` hay `Completed` khi chưa có bằng chứng tạo ra niềm tin sai, khiến developer bỏ qua kiểm tra cần thiết hoặc tiếp tục thao tác trên một tài nguyên chưa sẵn sàng.

Bài viết trình bày cách phân biệt trạng thái operation, resource và health; mô hình `HEALTHY`, `DEGRADED`, `UNKNOWN`, `STALE` và `FAILED`; yêu cầu về evidence và freshness; cách tổng hợp trạng thái từ nhiều nguồn; xử lý partial failure; thiết kế API và trải nghiệm người dùng; cùng ví dụ provisioning và deployment trong IDP. Nguyên tắc xuyên suốt là chỉ khẳng định điều đã được xác minh, đồng thời cho người dùng biết điều gì chưa rõ và bước tiếp theo nên làm.

## Vì sao không được suy ra thành công từ việc request đã được nhận?

Một thao tác nền tảng thường đi qua nhiều bước và nhiều hệ thống. Ví dụ tạo database có thể gồm xác thực quyền, kiểm tra quota, tạo resource trên provider, cấu hình network, tạo identity, cấp secret reference, đăng ký service catalog và chạy connectivity check. API trả `202 Accepted` chỉ chứng minh request đã được nhận để xử lý. Nó không chứng minh tất cả bước sau đã hoàn tất.

Những cách khẳng định quá mức thường gặp:

- hiển thị `Created` ngay sau khi ghi request vào queue;
- hiển thị `Deployment successful` khi CI chỉ gửi lệnh tới cluster;
- hiển thị `Healthy` khi không nhận được alert, dù monitoring pipeline đang mất dữ liệu;
- hiển thị `Synced` khi connector mới cập nhật một trong nhiều hệ thống đích;
- hiển thị `Certificate valid` dựa trên ngày hết hạn trong cache cũ mà không kiểm tra chain hoặc trust;
- hiển thị `Backup complete` khi job đã kết thúc nhưng chưa xác minh backup object có thể đọc hoặc restore;
- hiển thị `Access revoked` khi IdP đã disable login nhưng refresh token và quyền ở ứng dụng đích vẫn còn.

Những trạng thái này gây ra rủi ro vận hành vì người dùng dựa vào chúng để quyết định bước tiếp theo. Nếu hệ thống không chắc chắn, cần thể hiện mức độ không chắc chắn thay vì biến việc thiếu lỗi thành bằng chứng thành công.

### Ba câu hỏi phải tách riêng

Khi hiển thị một trạng thái, hãy xác định rõ:

1. **Operation:** yêu cầu đã được tiếp nhận, thực thi hay xác minh hoàn tất?
2. **Resource:** tài nguyên có tồn tại và có cấu hình đúng như yêu cầu không?
3. **Health:** tài nguyên có đang hoạt động theo tiêu chí vận hành đã định nghĩa không?

Một database có thể được provision thành công nhưng ứng dụng chưa kết nối được. Một deployment operation có thể hoàn tất nhưng workload đang degraded. Một service có thể healthy dù một operation bảo trì không thành công. Không nên gộp các khía cạnh này vào một `status` chung không có ngữ nghĩa.

## Phân biệt operation state, resource state và health state

Mỗi loại trạng thái trả lời một câu hỏi khác nhau và có nguồn bằng chứng khác nhau.

| Loại trạng thái | Câu hỏi | Ví dụ trạng thái | Nguồn bằng chứng |
| --- | --- | --- | --- |
| Operation state | Yêu cầu cụ thể đang ở bước nào? | `ACCEPTED`, `RUNNING`, `WAITING`, `SUCCEEDED`, `FAILED` | Operation record, workflow/controller |
| Resource state | Tài nguyên hiện tồn tại và được cấu hình thế nào? | `PROVISIONING`, `READY`, `UPDATING`, `DELETING`, `ABSENT` | Cloud API, Kubernetes API, resource provider |
| Health state | Tài nguyên có đáp ứng điều kiện hoạt động không? | `HEALTHY`, `DEGRADED`, `UNKNOWN`, `STALE` | Health check, metrics, logs, traces, SLO evaluator |
| Policy state | Tài nguyên có tuân thủ policy hiện hành không? | `COMPLIANT`, `NON_COMPLIANT`, `EXEMPT`, `UNKNOWN` | Policy engine và evidence |
| Sync state | Bản sao/target có khớp desired state không? | `IN_SYNC`, `DRIFTED`, `PARTIAL`, `STALE` | Reconciliation controller |

Ví dụ: operation `op-123` có thể là `SUCCEEDED`; resource `db-payments-prod` là `READY`; health của database là `HEALTHY`; nhưng policy state có thể là `NON_COMPLIANT` do retention chưa đúng. Nếu UI chỉ hiển thị một dấu tick xanh, người dùng sẽ không nhìn thấy điều kiện chưa đạt.

### Không đồng nhất `SUCCEEDED` với `HEALTHY`

`SUCCEEDED` thường là kết quả của một operation đã đạt postcondition được định nghĩa. `HEALTHY` là đánh giá tình trạng vận hành trong một khoảng thời gian và theo một bộ tín hiệu. Một operation có thể thành công ở thời điểm T nhưng resource degraded ở T+5 phút. Ngược lại, health có thể tốt trong khi một operation scale-up thất bại nhưng hệ thống vẫn đủ capacity.

API nên trả các trường riêng như `operationStatus`, `resourceStatus`, `healthStatus` và `policyStatus`, hoặc cung cấp các resource riêng có liên kết. Không nên đổi `operationStatus=SUCCEEDED` thành `FAILED` chỉ vì health sau đó suy giảm; cần ghi nhận một health event mới.

## Mô hình trạng thái trung thực

Một bộ trạng thái đơn giản nhưng rõ nghĩa giúp các hệ thống tích hợp cùng hiểu một kết quả. Tên cụ thể có thể khác, nhưng semantics cần được công bố và áp dụng nhất quán.

| Trạng thái | Ý nghĩa | Khi nào dùng |
| --- | --- | --- |
| `HEALTHY` | Có bằng chứng đủ mới xác nhận các điều kiện bắt buộc đang đạt | Health checks pass, telemetry mới và dependency thiết yếu đáp ứng tiêu chí |
| `DEGRADED` | Có bằng chứng một phần chức năng hoặc một chỉ số quan trọng suy giảm | Một replica lỗi, latency vượt ngưỡng, dependency dự phòng mất hoặc SLO burn tăng |
| `UNKNOWN` | Chưa có đủ bằng chứng để kết luận tốt hay xấu | Chưa có health check, nguồn dữ liệu không phản hồi hoặc chưa có sample hợp lệ |
| `STALE` | Bằng chứng từng có nhưng đã quá hạn freshness | Health sample hoặc trạng thái target không được cập nhật trong thời gian cho phép |
| `FAILED` | Operation hoặc điều kiện được đánh giá đã thất bại theo tiêu chí xác định | Provisioning operation thất bại hoặc health gate không đạt sau timeout |
| `MAINTENANCE` | Có hoạt động bảo trì đã được khai báo và phê duyệt | Maintenance window đang hiệu lực; cần giữ riêng trạng thái health quan sát được |
| `NOT_APPLICABLE` | Tiêu chí không áp dụng cho resource/signal này | Ví dụ resource không có replica hoặc không có public endpoint |

`UNKNOWN` và `STALE` không phải trạng thái thành công. Nếu chưa biết, hãy nói chưa biết. Nếu bằng chứng cũ, hãy nói dữ liệu đã cũ. Không biến thiếu telemetry thành màu xanh.

### `UNKNOWN` khác `FAILED`

Không nhận được phản hồi không nhất thiết có nghĩa resource đã hỏng. Có thể monitoring backend bị lỗi, quyền truy cập API bị từ chối hoặc collector bị ngắt. Trong trường hợp này, health là `UNKNOWN` hoặc `STALE`; operation kiểm tra có thể là `FAILED` nếu chính thao tác kiểm tra đã thất bại.

Ngược lại, nếu health check có phản hồi rõ ràng rằng endpoint trả lỗi liên tục hoặc workload không sẵn sàng theo tiêu chí, có thể đánh giá `DEGRADED` hoặc `FAILED` tùy severity và thời gian. Phân biệt này giúp không đánh đồng lỗi của hệ thống quan sát với lỗi của tài nguyên được quan sát.

### `DEGRADED` không đồng nghĩa `FAILED`

Một service có thể vẫn phục vụ một phần traffic dù dependency phụ trợ mất, một zone bị lỗi hoặc latency tăng. `DEGRADED` giúp biểu đạt khả năng còn hoạt động nhưng chất lượng/khả năng dự phòng đã giảm. Nếu toàn bộ chức năng quan trọng không còn đáp ứng tiêu chí, health có thể chuyển sang `FAILED` hoặc `UNAVAILABLE` theo contract.

Trạng thái cần đi cùng severity và mô tả tác động. Ví dụ `DEGRADED` vì mất một replica có ý nghĩa khác `DEGRADED` vì database đang failover.

## Bằng chứng trước khi khẳng định kết quả

Một status đáng tin phải dựa trên evidence cụ thể. Không nên chỉ dựa vào một event “start”, HTTP response tiếp nhận hoặc một giá trị cache không có timestamp.

### Evidence cần có

Tùy loại operation/resource, bằng chứng có thể gồm:

- operation ID và trạng thái từng bước;
- resource ID và provider reference;
- desired configuration revision;
- observed configuration/version từ control plane;
- postcondition hoặc health check result;
- timestamp quan sát và nguồn phát;
- freshness deadline hoặc age;
- correlation ID để truy vết log/trace;
- policy decision và approval reference;
- lỗi, retry count và bước đang chờ;
- phạm vi đã kiểm tra: region, cluster, replica, tenant hoặc environment.

Ví dụ, để khẳng định deployment đã hoàn tất, có thể cần xác minh rollout controller đã đạt desired replica count, pod readiness đạt tiêu chí, image digest đúng với release và smoke test sau deploy pass. Việc API nhận manifest hoặc pipeline step trả exit code 0 có thể chỉ là một phần evidence.

### Evidence record

Một evidence record khái niệm:

```json
{
  "subject": "service:ledger-api/environment:production",
  "claim": "deployment-ready",
  "result": "VERIFIED",
  "source": "kubernetes-rollout-controller",
  "observedAt": "2026-12-01T10:42:15Z",
  "freshUntil": "2026-12-01T10:43:15Z",
  "correlationId": "deploy-01JXYZ",
  "details": {
    "desiredReplicas": 6,
    "readyReplicas": 6,
    "artifactDigest": "sha256:8a4d...f210",
    "configRevision": "prod-config-82"
  }
}
```

Đây là ví dụ minh họa. `result=VERIFIED` chỉ có ý nghĩa theo claim và điều kiện đã định nghĩa. Nó không khẳng định toàn bộ ứng dụng luôn healthy sau thời điểm quan sát. Evidence cần có source identity đáng tin, timestamp, scope và correlation để kiểm chứng.

### Phân biệt claim với evidence

Một component có thể phát biểu “database ready”, nhưng hệ thống tổng hợp cần biết claim dựa trên điều gì. Claim từ một controller có thể đáng tin cho trạng thái resource; health evaluator cần thêm tín hiệu kết nối, error rate hoặc replication lag. Nên lưu cả nguồn và phương pháp đánh giá, không chỉ lưu kết quả cuối.

Nếu hai nguồn đưa ra kết quả mâu thuẫn, không nên tùy tiện chọn kết quả xanh hơn. Hãy kiểm tra authority, freshness, scope và semantics. Ví dụ cloud API báo instance `RUNNING` trong khi application probe timeout: resource state có thể `READY`, health state phải `DEGRADED` hoặc `UNKNOWN` tùy evidence.

## Freshness: dữ liệu đúng nhưng đã cũ vẫn có thể gây hiểu nhầm

Health và resource state luôn gắn với một thời điểm quan sát. Một lần check thành công lúc 10:00 không chứng minh hệ thống còn khỏe lúc 10:30 nếu freshness SLA là một phút.

### Các mốc thời gian nên lưu

- `occurredAt`: thời điểm sự kiện xảy ra;
- `observedAt`: thời điểm source thực sự kiểm tra hoặc đọc trạng thái;
- `receivedAt`: thời điểm IDP nhận evidence;
- `processedAt`: thời điểm evaluator xử lý xong;
- `freshUntil`: thời điểm evidence hết hạn;
- `lastSuccessfulCheckAt`: lần kiểm tra thành công gần nhất.

Không dùng thời điểm ingest thay cho thời điểm quan sát. Một event cũ được replay hôm nay không trở thành evidence mới chỉ vì nó vừa được nhận.

### Freshness theo loại tín hiệu

| Tín hiệu | Ví dụ freshness cần thiết | Lưu ý |
| --- | --- | --- |
| Liveness/readiness | Vài chục giây tới vài phút tùy hệ thống | Phù hợp với trạng thái tức thời |
| Deployment rollout | Theo chu kỳ controller/reconciliation | Cần quan sát đến khi rollout ổn định |
| Certificate expiry/trust | Theo chu kỳ kiểm tra và thời gian thay đổi | Cần kiểm tra chain/trust, không chỉ expiry date |
| Backup completion | Theo operation và verify job | Backup cũ không chứng minh backup mới thành công |
| Access synchronization | Theo security SLA và target response | Leaver/revoke có yêu cầu freshness nghiêm ngặt |
| Cost/billing | Theo chu kỳ provider | Có thể trễ hàng giờ/ngày, cần ghi rõ data lag |
| SLO/latency | Theo window tính toán | Không kết luận từ một sample đơn lẻ |

Freshness threshold phải dựa trên cách tín hiệu được tạo và rủi ro nếu dữ liệu cũ. Không nên đặt một TTL chung cho mọi loại evidence.

### Stale evidence và chuyển trạng thái

Khi `now > freshUntil`, evidence không còn đủ để khẳng định trạng thái hiện tại. Hệ thống có thể:

- giữ lại kết quả gần nhất nhưng gắn `STALE`;
- hiển thị `last known status` kèm thời điểm;
- kích hoạt health check hoặc reconciliation mới;
- cảnh báo nếu dữ liệu stale vượt ngưỡng;
- chặn hành động rủi ro cao nếu cần xác minh trạng thái trước khi tiếp tục.

Không nên giữ màu xanh vô thời hạn khi collector hoặc controller ngừng cập nhật. Một stale green thường nguy hiểm hơn một trạng thái unknown rõ ràng vì nó tạo cảm giác an toàn giả.

## Tổng hợp trạng thái từ nhiều tín hiệu

Một service có thể gồm nhiều replica, dependency, region và platform capability. Tổng hợp trạng thái cần có logic rõ để không che mất thành phần quan trọng hoặc biến một tín hiệu không liên quan thành incident toàn hệ thống.

### Phân loại tín hiệu theo vai trò

- **Critical signal:** nếu không đạt, chức năng chính không thể hoạt động hoặc dữ liệu có nguy cơ mất.
- **Degradation signal:** service còn hoạt động nhưng chất lượng, capacity hoặc redundancy suy giảm.
- **Informational signal:** hữu ích cho chẩn đoán nhưng không quyết định health tổng thể.
- **Unknown/missing signal:** nguồn không cung cấp dữ liệu đủ mới hoặc không xác định được.

Ví dụ, mất một replica trong deployment có sáu replica có thể là `DEGRADED` nếu service vẫn đạt capacity tối thiểu. Mất toàn bộ replica có thể là `FAILED`. Một dashboard phụ không cập nhật có thể làm observability view `STALE`, nhưng không nhất thiết làm application health `FAILED`.

### Không dùng trung bình đơn giản cho mọi health signal

Trung bình latency hoặc tỷ lệ replica có thể che khuất một lỗi nghiêm trọng. Nếu 99% request thành công nhưng 1% là giao dịch quan trọng bị mất dữ liệu, trung bình có thể không phản ánh tác động. Nên dùng rule theo criticality, threshold, error budget và user journey.

Một logic tổng hợp đơn giản có thể là:

1. Nếu critical dependency có evidence mới xác nhận failure vượt ngưỡng, tổng thể là `FAILED` hoặc `DEGRADED` tùy khả năng còn lại.
2. Nếu có degradation quan trọng nhưng chức năng chính vẫn đáp ứng tiêu chí tối thiểu, tổng thể là `DEGRADED`.
3. Nếu evidence bắt buộc thiếu hoặc stale, không được kết luận `HEALTHY`; trả `UNKNOWN` hoặc `STALE`.
4. Chỉ trả `HEALTHY` khi tất cả critical checks có evidence đủ mới và đạt điều kiện.
5. Tín hiệu informational không tự làm thay đổi health tổng thể, nhưng vẫn có thể hiển thị riêng.

Thứ tự ưu tiên và rule phải được công bố. `UNKNOWN` không nhất thiết luôn tệ hơn `DEGRADED`; một service đã biết đang degraded nhưng vẫn phục vụ có thể hữu ích hơn một service không có telemetry. Vì vậy, UI nên hiển thị trạng thái cùng confidence/evidence thay vì chỉ ép mọi thứ vào một thứ tự duy nhất.

### Dependency health và blast radius

Nếu service phụ thuộc vào database, queue và identity provider, health tổng thể cần tính đến dependency quan trọng. Nhưng không nên truyền trạng thái lỗi qua mọi dependency vô hạn. Cần phân biệt:

- dependency critical cho request path;
- dependency optional hoặc chỉ dùng cho background job;
- dependency dự phòng/failover;
- dependency chỉ phục vụ observability;
- tác động thực tế tới user journey.

Ví dụ queue bị backlog có thể làm background notification degraded trong khi API đọc/ghi vẫn healthy. Portal nên hiển thị health riêng cho API và async processing, sau đó tổng hợp theo service contract.

## Trạng thái operation bất đồng bộ và partial failure

Self-service workflow thường kéo dài hơn một HTTP request. API cần trả operation ID và cho phép client theo dõi từng bước. Không nên trả success chỉ vì workflow đã được xếp hàng.

### Operation lifecycle

Một state machine minh họa:

```mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> VALIDATING
    VALIDATING --> REJECTED: validation/policy failed
    VALIDATING --> QUEUED: checks passed
    QUEUED --> RUNNING
    RUNNING --> WAITING: external dependency/approval
    WAITING --> RUNNING
    RUNNING --> VERIFYING: actions finished
    VERIFYING --> SUCCEEDED: postconditions verified
    VERIFYING --> DEGRADED: partial postconditions
    VERIFYING --> FAILED: required postcondition failed
    RUNNING --> COMPENSATING: unrecoverable partial failure
    COMPENSATING --> FAILED
    COMPENSATING --> DEGRADED: cleanup incomplete
    SUCCEEDED --> [*]
    FAILED --> [*]
    DEGRADED --> [*]
    REJECTED --> [*]
```

Các trạng thái có thể được tinh chỉnh theo operation type. `ACCEPTED` nghĩa là request hợp lệ về cấu trúc và đã được ghi nhận; `QUEUED` nghĩa là chờ worker; `RUNNING` là đang thực thi; `VERIFYING` là đang kiểm tra postcondition; `SUCCEEDED` chỉ được dùng sau khi điều kiện hoàn tất đã được xác minh.

### Partial failure cần được biểu diễn

Ví dụ tạo project có thể đã tạo repository và pipeline nhưng không tạo được cloud namespace. Nếu API chỉ trả `FAILED`, người dùng không biết những tài nguyên nào đã tồn tại. Nếu API trả `SUCCEEDED`, người dùng có thể tưởng toàn bộ project sẵn sàng.

Một kết quả partial nên có:

- operation status `DEGRADED` hoặc `PARTIAL`;
- danh sách step/resource đã thành công;
- step đang chờ hoặc thất bại;
- lỗi có thể hành động và retryability;
- resource ID đã tạo;
- cleanup/compensation status;
- owner hoặc support path nếu cần can thiệp.

Không được che giấu resource đã tạo một phần. Tài nguyên đó có thể tính phí, có thể truy cập hoặc cần cleanup.

### Retry và idempotency

Khi client timeout, nó có thể gửi lại request dù operation vẫn đang chạy. Dùng idempotency key và operation ID để tránh tạo duplicate resource. Retry phải phân biệt lỗi tạm thời với lỗi vĩnh viễn; không retry vô hạn policy denial hoặc schema validation failure.

Nếu một step thất bại sau khi resource đã được tạo, workflow có thể:

- retry step nếu an toàn;
- tiếp tục từ checkpoint;
- chạy compensating action;
- giữ resource ở trạng thái degraded để owner xử lý;
- yêu cầu approval hoặc support khi không thể tự phục hồi.

Compensation không phải lúc nào cũng đảo ngược hoàn toàn. Xóa database vừa tạo có thể làm mất dữ liệu; thu hồi credential có thể ảnh hưởng consumer; rollback deployment có thể không đảo ngược schema migration. Cần định nghĩa hành động an toàn theo từng operation.

## Thiết kế API và response trung thực

API contract nên phân biệt request acceptance, operation result, resource state và health evidence. Client không nên phải suy ra thành công từ HTTP status code đơn lẻ.

### Response khi request được tiếp nhận

Ví dụ tạo shared database:

```http
POST /v1/shared-services
Idempotency-Key: req-7f31
Content-Type: application/json
```

```json
{
  "serviceType": "relational-database",
  "project": "payments",
  "environment": "staging",
  "profile": "standard-small"
}
```

Response:

```http
HTTP/1.1 202 Accepted
```

```json
{
  "operationId": "op-01JXYZ",
  "operationStatus": "ACCEPTED",
  "resourceId": "db-payments-staging-01",
  "statusUrl": "/v1/operations/op-01JXYZ",
  "message": "Yêu cầu đã được tiếp nhận; tài nguyên chưa được xác minh sẵn sàng."
}
```

Thông điệp cần làm rõ tài nguyên chưa sẵn sàng. `202 Accepted` không có nghĩa provisioning thành công.

### Response khi chỉ hoàn tất một phần

```json
{
  "operationId": "op-01JXYZ",
  "operationStatus": "DEGRADED",
  "resourceStatus": "PROVISIONING",
  "healthStatus": "UNKNOWN",
  "steps": [
    {"name": "provider-resource", "status": "SUCCEEDED"},
    {"name": "network-binding", "status": "FAILED", "retryable": true},
    {"name": "credential-delivery", "status": "WAITING"}
  ],
  "lastUpdatedAt": "2026-12-01T10:42:15Z",
  "nextAction": "RETRY_NETWORK_BINDING"
}
```

Response nói rõ resource provider đã tạo, network binding lỗi và credential chưa được cấp. Người dùng biết tài nguyên có thể đã tồn tại nhưng chưa thể sử dụng.

### Response khi hoàn tất đã xác minh

```json
{
  "operationId": "op-01JXYZ",
  "operationStatus": "SUCCEEDED",
  "resourceStatus": "READY",
  "healthStatus": "HEALTHY",
  "verifiedAt": "2026-12-01T10:44:02Z",
  "evidence": {
    "providerResource": "verified",
    "networkConnectivity": "passed",
    "credentialReference": "available",
    "healthCheck": "passed"
  }
}
```

Đây là ví dụ về postcondition của database. Health có thể thay đổi sau `verifiedAt`; vì vậy resource detail cần tiếp tục cập nhật health state và freshness.

### HTTP status và domain status

- `200 OK`: truy vấn trạng thái thành công; không có nghĩa resource healthy.
- `201 Created`: resource record đã được tạo đồng bộ theo contract; cần nêu rõ đó là record hay provider resource.
- `202 Accepted`: operation được tiếp nhận để xử lý bất đồng bộ.
- `400/422`: request không hợp lệ hoặc không đáp ứng validation.
- `401/403`: authentication/authorization thất bại.
- `409`: conflict hoặc operation idempotency/resource state conflict.
- `429`: rate limit.
- `5xx`: lỗi API/service; không suy ra resource không được tạo nếu operation có thể đã thực hiện một phần.

Với timeout hoặc `5xx`, client nên truy vấn operation bằng idempotency key/operation ID trước khi gửi lại. Một response lỗi không bảo đảm không có side effect.

## Trải nghiệm người dùng khi trạng thái suy giảm

Status cần giúp developer quyết định bước tiếp theo. Chỉ hiển thị chữ `DEGRADED` hoặc màu vàng mà không có lý do và hành động sẽ khiến người dùng phải hỏi platform team.

### Nội dung tối thiểu cần hiển thị

Một status panel hữu ích nên có:

- trạng thái và mức độ ảnh hưởng;
- điều gì đang hoạt động và điều gì suy giảm;
- thời điểm cập nhật gần nhất;
- nguồn evidence hoặc kiểm tra đã thực hiện;
- bước nào chưa hoàn tất;
- lỗi hoặc reason code có thể hành động;
- hành động tiếp theo được phép;
- operation ID, resource ID và correlation link;
- owner/support path nếu cần can thiệp.

Ví dụ nội dung tốt:

> Database đã được tạo trên provider. Network binding chưa hoàn tất do policy service timeout. Kết nối ứng dụng chưa được xác minh. Lần kiểm tra gần nhất: 10:42 UTC. Hệ thống sẽ retry trong giới hạn; bạn có thể theo dõi operation `op-01JXYZ` hoặc liên hệ Platform Data nếu quá thời hạn.

Thông điệp này phân biệt phần đã hoàn tất với phần chưa được xác minh, nêu nguyên nhân và bước tiếp theo. Tránh thông điệp chung như “Something went wrong” hoặc “All done” khi operation còn một phần chưa hoàn tất.

### Hiển thị thời điểm và nguồn dữ liệu

Nếu health lấy từ monitoring pipeline, cần hiển thị `Last checked` hoặc `Last updated`. Nếu resource state lấy từ cloud API, có thể nêu source và observed time. Nếu dữ liệu stale, status nên hiển thị `STALE` hoặc `Last known: HEALTHY, observed 18 minutes ago`.

Không dùng màu sắc làm tín hiệu duy nhất; trạng thái cần có text, icon/label và giải thích. Người dùng có thể không phân biệt màu hoặc có thể đọc qua API/CLI.

### Tránh tạo false reassurance

Các mẫu thông điệp nên tránh:

| Không nên hiển thị | Vì sao gây hiểu nhầm | Nên hiển thị |
| --- | --- | --- |
| `Deployment successful` sau khi gửi manifest | Chưa xác minh rollout | `Deployment accepted; rollout pending verification` |
| `Healthy` khi monitoring mất kết nối | Không có evidence mới | `Health unknown; telemetry stale` |
| `Access revoked` khi chỉ disable IdP login | Target token/role có thể còn hiệu lực | `IdP disabled; 2 target revocations pending` |
| `Backup complete` khi job kết thúc | Chưa xác minh backup object/restore | `Backup job finished; integrity verification pending` |
| `Resource created` khi chỉ ghi database record | Provider resource có thể chưa tồn tại | `Request accepted; provisioning in progress` |
| `Synced` khi chỉ một target cập nhật | Các target khác có thể drift | `Partially synchronized; 2 of 4 targets verified` |

## Degraded mode và khả năng tiếp tục sử dụng nền tảng

Một platform capability có thể suy giảm mà không cần dừng toàn bộ IDP. Degraded mode giúp nền tảng cung cấp phần chức năng còn đáng tin, đồng thời hạn chế thao tác có nguy cơ làm tình trạng tệ hơn.

### Ví dụ degraded mode

| Thành phần lỗi | Có thể tiếp tục | Nên hạn chế hoặc dừng |
| --- | --- | --- |
| Catalog search backend | Xem service detail từ cache có timestamp | Tạo resource mới nếu policy/owner metadata quá cũ |
| HR/identity sync | Đọc trạng thái gần nhất với stale marker | Cấp quyền production mới dựa trên membership chưa xác minh |
| Artifact registry | Xem release metadata đã lưu | Deploy artifact không thể verify digest/signature |
| Observability backend | Xem last-known dashboard và incident link | Khẳng định service healthy khi telemetry stale |
| Secret manager | Dùng credential ngắn hạn còn hiệu lực nếu policy cho phép | Cấp secret mới hoặc kéo dài credential khi authority không xác minh được |
| Cloud provisioning API | Theo dõi operation đã tiếp nhận và retry theo policy | Tạo duplicate resource do gửi lại request không idempotent |
| Policy engine | Dùng cache policy chỉ trong giới hạn được phê duyệt | Bỏ qua authorization hoặc cấp quyền nhạy cảm khi policy unknown |

Degraded mode cần được thiết kế trước. Fallback không được làm suy yếu security hoặc biến dữ liệu cũ thành sự thật hiện tại. Ví dụ cache có thể giúp hiển thị catalog read-only, nhưng không nên dùng cache stale để quyết định cấp quyền production.

### Graceful degradation và fail-safe

Graceful degradation cho phép tiếp tục phần chức năng ít rủi ro khi dependency lỗi. Fail-safe ưu tiên từ chối hoặc dừng thao tác nếu không thể xác minh điều kiện an toàn. Hai cách có thể cùng tồn tại:

- catalog read-only có thể dùng last-known data kèm stale label;
- cấp quyền, secret hoặc deploy production nên fail closed nếu policy/identity không xác minh được;
- operation đã chạy có thể tiếp tục bước cleanup an toàn dù một dependency phụ trợ lỗi;
- status page vẫn cần cập nhật degraded state dù dashboard chính bị lỗi, thông qua kênh độc lập.

Quyết định phải dựa trên blast radius và risk. Không nên áp dụng fail-open chỉ để duy trì tỷ lệ availability của portal.

## Reliability của chính hệ thống quan sát trạng thái

Status system cũng là một dịch vụ và có thể bị lỗi. Nếu status aggregator phụ thuộc vào chính observability backend đang suy giảm, nó có thể mất khả năng báo rằng telemetry đã stale. Cần theo dõi cả pipeline tạo và phân phối status.

### Các thành phần cần giám sát

- collector/agent có gửi sample không;
- event bus có backlog hoặc dead-letter không;
- ingestion có lag không;
- query backend có phản hồi không;
- health evaluator có chạy đúng lịch không;
- cache có freshness và invalidation đúng không;
- status aggregator có nhận đủ dependency evidence không;
- portal/API có phân phối trạng thái mới nhất không;
- notification/alert có hoạt động độc lập không.

Nên có heartbeat hoặc synthetic check cho telemetry pipeline. Nếu heartbeat biến mất, status evaluator phải chuyển dữ liệu liên quan sang `STALE` hoặc `UNKNOWN` thay vì giữ nguyên `HEALTHY`.

### Tách status channel khỏi dependency chính

Với capability critical, có thể dùng status channel độc lập hoặc đường cảnh báo ngoài băng để thông báo sự cố của chính status system. Không nên để một dashboard duy nhất là nơi duy nhất có thể thông báo dashboard đó đang hỏng.

### Confidence và evidence coverage

Có thể cung cấp confidence/evidence coverage như metadata bổ sung:

- `evidenceCoverage`: tỷ lệ critical checks có sample hợp lệ;
- `evidenceAge`: tuổi của sample quan trọng nhất hoặc lớn nhất theo rule;
- `sourceCount`: số nguồn độc lập đã phản hồi;
- `confidence`: mức độ tin cậy theo policy evaluator.

Không nên dùng một điểm confidence số học để che đi một critical check bị thiếu. Nếu một điều kiện bắt buộc không có evidence, status không thể là `HEALTHY` dù các tín hiệu khác đều xanh.

## Thiết kế state aggregation và API cho status

Status API cần cung cấp semantics ổn định cho portal, CLI, automation và integration. Consumer cần biết trạng thái là operation, resource hay health, cùng thời điểm và nguồn evidence.

### Status response mẫu

```json
{
  "resourceId": "service-ledger-api-prod",
  "resourceStatus": "READY",
  "health": {
    "status": "DEGRADED",
    "severity": "WARNING",
    "summary": "Một availability zone chưa có đủ replica sẵn sàng",
    "observedAt": "2026-12-01T10:42:15Z",
    "freshUntil": "2026-12-01T10:43:15Z",
    "evidenceCoverage": "5/5 critical checks",
    "signals": [
      {"name": "ready-replicas", "status": "DEGRADED", "value": "4/6"},
      {"name": "request-error-rate", "status": "HEALTHY", "value": "0.2%"},
      {"name": "telemetry-pipeline", "status": "HEALTHY", "value": "current"}
    ]
  },
  "lastOperation": {
    "operationId": "deploy-01JXYZ",
    "status": "SUCCEEDED",
    "verifiedAt": "2026-12-01T10:38:00Z"
  }
}
```

Ví dụ cho thấy resource đã sẵn sàng và deployment operation thành công, nhưng health hiện degraded vì chỉ có 4/6 replica ready. Các trạng thái này không mâu thuẫn vì chúng mô tả các khía cạnh khác nhau.

### State aggregation contract

API nên công bố:

- enum và semantics của từng status;
- scope của status: service, environment, region, resource hay operation;
- source authority và evidence type;
- freshness policy và cách xử lý stale;
- criticality/weight của signal;
- aggregation rule và severity mapping;
- thời gian quan sát, cập nhật và expiry;
- cách phân biệt `accepted`, `applied`, `verified`;
- cách truy vấn chi tiết và correlation ID.

Không nên để mỗi UI tự tổng hợp trạng thái theo logic riêng. Portal, CLI và API automation phải nhận cùng semantics để không có nơi hiển thị xanh trong khi nơi khác báo degraded.

## Ví dụ end-to-end: provision và deploy một service

Developer tạo `ledger-api` từ golden path. IDP tạo repository, pipeline, namespace, database và deployment.

1. **Request accepted:** API xác thực request, kiểm tra schema và ghi operation ID. UI hiển thị `Accepted / Provisioning`, không báo service đã sẵn sàng.
2. **Repository created:** source control xác nhận repository tồn tại; step này là `SUCCEEDED`.
3. **Namespace provisioned:** cloud/Kubernetes API xác nhận namespace đã tạo; resource state là `READY`.
4. **Database created:** provider trả resource ID, nhưng network binding chưa hoàn tất; operation chuyển `DEGRADED`, database resource tồn tại nhưng chưa thể kết nối.
5. **Retry network binding:** controller retry theo backoff; sau khi binding hoàn tất, connectivity check xác minh kết nối từ workload identity.
6. **Pipeline configured:** pipeline record tồn tại và có thể chạy; chưa có artifact nên deployment state vẫn `NOT_DEPLOYED`.
7. **First deployment:** CI gửi digest tới CD controller; operation `ACCEPTED`, sau đó `RUNNING`.
8. **Rollout verification:** cluster báo 6 desired replicas nhưng chỉ 4 ready; deployment operation chưa `SUCCEEDED`, health là `DEGRADED`.
9. **Health stabilizes:** hai replica còn lại ready, smoke test pass, telemetry sample mới; deployment operation chuyển `SUCCEEDED`, resource `READY`, health `HEALTHY`.
10. **Telemetry interruption:** collector mất kết nối. Sau freshness threshold, health chuyển `STALE` hoặc `UNKNOWN`; portal không giữ màu xanh cũ.

Trong suốt quá trình, UI hiển thị phần đã hoàn tất, phần còn chờ và bằng chứng. Developer không phải đoán liệu resource đã được tạo hay chưa, và platform team có thể tìm operation theo ID để xử lý partial failure.

## Chỉ số đánh giá chất lượng trạng thái

| Nhóm | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| Truthfulness | False-healthy rate | Tỷ lệ trạng thái healthy nhưng kiểm tra độc lập phát hiện điều kiện không đạt |
| Freshness | Stale evidence rate và evidence age | Dữ liệu trạng thái có đủ mới không |
| Coverage | Critical evidence coverage | Tỷ lệ điều kiện quan trọng có evidence hợp lệ |
| Operation | Accepted-to-verified duration | Thời gian từ tiếp nhận tới xác minh postcondition |
| Partial failure | Partial/degraded operation rate | Tần suất workflow hoàn tất một phần |
| Recovery | Time to detect stale/unknown và time to recover | Tốc độ phát hiện mất quan sát và phục hồi |
| Consistency | Portal/API/CLI status mismatch | Các giao diện có cùng semantics không |
| Actionability | Time to identify next action | Người dùng có biết bước xử lý tiếp theo không |
| Reliability | Status pipeline availability và heartbeat gaps | Hệ thống tạo status có đáng tin không |
| Developer experience | Support tickets do status ambiguity | Mức độ status gây nhầm lẫn |

False-healthy rate đặc biệt quan trọng: một status system có nhiều màu xanh nhưng không phản ánh thực tế sẽ tạo rủi ro lớn. Cần đối chiếu status với synthetic test, runtime observation hoặc incident review. Không nên tối ưu bằng cách biến `UNKNOWN` thành `HEALTHY` để giảm số cảnh báo.

## Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Hiển thị success khi API mới nhận request | Developer tưởng tài nguyên đã sẵn sàng | Dùng `ACCEPTED` và operation tracking |
| Gộp operation/resource/health thành một status | Không biết bước nào thành công hoặc lỗi | Tách state theo domain |
| Không có `UNKNOWN` | Thiếu dữ liệu bị diễn giải thành healthy | Biểu diễn rõ trạng thái chưa xác minh |
| Giữ green khi telemetry stale | Tạo false reassurance | Freshness deadline và stale transition |
| Coi mọi timeout là resource failure | Phân loại sai lỗi quan sát với lỗi tài nguyên | Tách check operation failure và resource health |
| Chỉ dùng một health check | Bỏ sót dependency hoặc user journey | Critical signals và evidence coverage |
| Dùng trung bình để tổng hợp | Che khuất failure nghiêm trọng | Rule theo criticality và blast radius |
| Không hiển thị partial resources | Người dùng không biết resource nào đã tồn tại | Step/resource-level operation result |
| Retry không idempotent | Tạo duplicate resource hoặc side effect | Idempotency key, checkpoint và reconciliation |
| Không có source/timestamp | Không đánh giá được freshness và độ tin cậy | Evidence provenance và observed time |
| UI tự tổng hợp status khác API | Portal, CLI và automation mâu thuẫn | Shared status contract/evaluator |
| Không theo dõi status pipeline | Mất khả năng quan sát mà không biết | Heartbeat và status channel độc lập |

## Checklist trước khi phát hành trạng thái trong IDP

Platform team nên xác nhận:

- operation state, resource state, health state, policy state và sync state được tách;
- enum có semantics rõ cho `HEALTHY`, `DEGRADED`, `UNKNOWN`, `STALE` và `FAILED`;
- `ACCEPTED` không bị diễn giải thành `SUCCEEDED`;
- mỗi claim quan trọng có evidence source, scope và timestamp;
- freshness threshold phù hợp từng loại tín hiệu;
- stale evidence không thể duy trì trạng thái healthy vô thời hạn;
- critical checks và aggregation rules được công bố;
- dependency health được đánh giá theo user journey và blast radius;
- partial failure liệt kê step/resource đã thành công, đang chờ và thất bại;
- retry, idempotency, checkpoint và compensation được định nghĩa;
- API/portal/CLI dùng cùng status contract;
- UI hiển thị last updated, reason, evidence và next action;
- degraded mode không làm suy yếu authorization hoặc policy;
- status pipeline có heartbeat và cơ chế cảnh báo độc lập;
- false-healthy, stale rate và accepted-to-verified time được đo lường.

Hiển thị trạng thái suy giảm thay vì khẳng định kết quả chưa được xác minh giúp developer hiểu chính xác nền tảng đã làm được gì và điều gì còn chưa chắc chắn. Khi IDP tách operation, resource và health state; gắn trạng thái với evidence có nguồn và freshness; xử lý partial failure minh bạch; và dùng chung semantics trên portal, API và CLI, nền tảng có thể duy trì niềm tin ngay cả khi một phần hệ thống đang suy giảm.
