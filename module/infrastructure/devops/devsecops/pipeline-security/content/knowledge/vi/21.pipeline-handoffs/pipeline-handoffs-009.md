# Xử lý gửi lại, chạy trùng và điều kiện đầu vào đã thay đổi

Pipeline thường được kích hoạt bởi webhook, push, pull request, lịch chạy, thao tác thủ công hoặc một pipeline khác. Những sự kiện này có thể được gửi lại khi mạng timeout, service không nhận được phản hồi hoặc nền tảng không chắc lần gọi trước đã hoàn tất. Một job cũng có thể được retry sau lỗi tạm thời, được chạy lại thủ công hoặc bị khởi động đồng thời bởi hai trigger. Trong lúc đó, source branch, dependency, cấu hình, approval hoặc artifact đầu vào có thể đã thay đổi. Nếu pipeline chỉ dựa vào tên job hoặc trạng thái lần chạy trước, nó có thể xử lý cùng một yêu cầu hai lần, ghi đè kết quả mới bằng kết quả cũ hoặc triển khai artifact không còn khớp với điều kiện đã được phê duyệt.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, bàn giao giữa các pipeline phải chịu được retry, duplicate event và thay đổi đầu vào. Cần định danh rõ từng yêu cầu, lưu trạng thái chuyển giao bền vững, thiết kế thao tác idempotent, khóa hoặc kiểm soát cạnh tranh ở tài nguyên dùng chung, đồng thời đóng băng và xác minh đầu vào theo digest. Khi điều kiện thay đổi, pipeline phải quyết định rõ tiếp tục, hủy, tạo lần chạy mới hay yêu cầu approval lại. Không giả định nền tảng đảm bảo một sự kiện chỉ được giao đúng một lần.

## 1. Vì sao retry và duplicate là tình huống bình thường?

Trong hệ thống phân tán, bên gửi có thể không biết bên nhận đã xử lý thành công hay chưa. Ví dụ, pipeline A gọi API kích hoạt pipeline B. B đã tạo run thành công nhưng phản hồi bị timeout. A gửi lại yêu cầu. Nếu B không có cơ chế nhận diện trùng, hai run có thể cùng build, publish hoặc deploy.

Các nguồn gây lặp thường gặp:

- Webhook được gửi lại vì endpoint trả timeout hoặc lỗi mạng.
- Message broker giao lại message khi consumer không ack đúng hạn.
- Người vận hành bấm retry hoặc rerun sau khi không thấy kết quả.
- Scheduler tạo hai lần chạy do lịch trùng, clock drift hoặc worker chậm.
- Hai trigger khác nhau cùng yêu cầu một release: push event và release event.
- Job được retry sau khi đã hoàn thành side effect nhưng trước khi ghi nhận trạng thái.
- Pipeline upstream gửi cùng artifact nhiều lần cho downstream.
- Runner mất kết nối và control plane khởi động lại job dù tiến trình cũ chưa dừng hoàn toàn.

Retry có thể cần thiết để phục hồi lỗi tạm thời. Vấn đề phát sinh khi một lần retry không phân biệt được thao tác chưa chạy, đang chạy, đã hoàn thành hay đã hoàn thành một phần.

## 2. Phân biệt event, request, run và attempt

Không nên dùng một ID duy nhất cho mọi lớp. Các định danh có mục đích khác nhau:

| Định danh | Ý nghĩa | Ví dụ |
|---|---|---|
| Event ID | Một sự kiện được source system phát ra | Webhook delivery ID |
| Request/handoff ID | Một yêu cầu nghiệp vụ cần downstream xử lý | Release request ID |
| Run ID | Một lần thực thi pipeline được control plane tạo | CI workflow run |
| Attempt ID | Một lần thử trong cùng run hoặc execution | Retry attempt 2 |
| Artifact digest | Nội dung bất biến được tạo hoặc bàn giao | SHA-256 hoặc OCI digest |
| Idempotency key | Khóa nhận diện cùng một thao tác logic | Key của promote request |
| Correlation ID | Liên kết log và trace giữa nhiều hệ thống | Trace/request correlation |

Một event có thể tạo một request; một request có thể có nhiều run hoặc attempt; một run có thể tạo nhiều artifact. Idempotency key nên đại diện cho thao tác logic cần tránh thực hiện lặp, không nhất thiết trùng event ID hoặc run ID.

Ví dụ, webhook được gửi lại có thể có cùng event ID nhưng hai lần nhận khác nhau. Một người vận hành có thể chủ động tạo run mới cho cùng source commit nhưng mục đích khác. Ngược lại, hai event ID khác nhau có thể cùng đại diện một yêu cầu promote cùng digest vào cùng environment. Cần xác định khóa theo semantics của hành động.

## 3. Idempotency: chạy lại không tạo thêm tác động ngoài ý muốn

Một thao tác idempotent có thể được thực hiện nhiều lần với cùng đầu vào mà trạng thái cuối cùng vẫn tương đương với việc thực hiện một lần. Điều này không có nghĩa mọi bước pipeline đều phải chạy lại toàn bộ; có nghĩa side effect cần có cơ chế nhận diện hoặc kiểm tra trạng thái trước khi thực hiện.

Ví dụ:

- Tạo một deployment record theo request ID bằng thao tác insert-if-absent.
- Promote artifact theo digest; nếu digest đã ở vùng đích thì trả kết quả đã hoàn tất.
- Tạo tag release bất biến; nếu tag tồn tại với cùng digest thì xác nhận, nếu khác digest thì từ chối.
- Cập nhật trạng thái deployment bằng compare-and-swap từ trạng thái mong đợi.
- Tạo một resource cloud với tên/identity ổn định và kiểm tra cấu hình trước khi cập nhật.

Không phải thao tác nào cũng tự nhiên idempotent. Gửi thông báo, tạo charge, tăng version, rotate credential hoặc chạy migration có thể tạo side effect mới mỗi lần gọi. Với các bước này, cần idempotency key ở dịch vụ đích, transaction hoặc cơ chế kiểm tra trạng thái và xử lý kết quả không chắc chắn.

## 4. Chọn idempotency key đúng ngữ nghĩa

Idempotency key cần ổn định cho các lần giao lại cùng một thao tác, nhưng phải thay đổi khi yêu cầu nghiệp vụ thực sự khác.

Một key cho yêu cầu deploy có thể được tạo từ các thành phần:

- Service hoặc application ID.
- Environment đích.
- Artifact digest.
- Release/change request ID.
- Operation type, chẳng hạn deploy hoặc rollback.
- Phiên bản schema của handoff.

Ví dụ biểu diễn:

~~~text
deploy/<service-id>/<environment>/<artifact-digest>/<change-id>/v1
~~~

Không đưa secret, access token hoặc dữ liệu nhạy cảm vào key. Nếu cần hash các thành phần, chuẩn hóa thứ tự và encoding trước khi tạo hash để hai producer không tạo key khác nhau cho cùng một yêu cầu.

Không dùng riêng run ID làm idempotency key nếu retry tạo run mới cho cùng một thao tác. Cũng không dùng riêng commit SHA nếu cùng commit có thể được deploy nhiều lần vào nhiều environment hoặc theo nhiều change request khác nhau.

## 5. Lưu trạng thái handoff bền vững

Consumer cần ghi nhận request trước hoặc cùng lúc với side effect để có thể xử lý khi bị restart. Một bản ghi handoff có thể gồm:

- Idempotency key và request ID.
- Producer identity, repository/project và workflow revision.
- Event ID, run ID, attempt và thời điểm nhận.
- Source commit, artifact digest và provenance reference.
- Environment hoặc resource đích.
- Trạng thái xử lý và thời điểm cập nhật.
- Lease/lock owner nếu đang xử lý.
- Kết quả side effect hoặc reference tới deployment/promotion.
- Error classification, retry count và thời điểm retry tiếp theo.

Trạng thái thường gặp:

| Trạng thái | Ý nghĩa | Hành động khi nhận lại cùng key |
|---|---|---|
| RECEIVED | Đã nhận request, chưa xử lý | Tiếp tục claim theo transaction |
| PROCESSING | Một worker đang xử lý | Không chạy song song; kiểm tra lease/heartbeat |
| SUCCEEDED | Side effect hoàn tất và được ghi nhận | Trả kết quả trước đó |
| RETRYABLE_FAILED | Lỗi tạm thời, có thể thử lại | Retry theo backoff và giới hạn |
| PERMANENT_FAILED | Đầu vào hoặc policy không hợp lệ | Không retry tự động; yêu cầu thay đổi request |
| UNKNOWN | Không xác định side effect đã xảy ra chưa | Đối soát trạng thái hệ thống đích trước khi thử lại |
| CANCELLED/SUPERSEDED | Yêu cầu bị hủy hoặc bị request mới thay thế | Từ chối xử lý tiếp |

Không đánh dấu SUCCEEDED trước khi xác minh side effect đã hoàn tất. Nếu side effect hoàn thành nhưng ghi trạng thái thất bại, retry có thể tạo hành động trùng; đây là lý do cần đối soát với hệ thống đích.

## 6. Tránh hai consumer xử lý cùng một request

Hai worker có thể đọc cùng một message trước khi một worker ghi trạng thái. Dùng cơ chế atomic claim hoặc lock có thời hạn:

- Unique constraint trên idempotency key.
- Transaction để tạo/claim record.
- Compare-and-swap trạng thái từ RECEIVED sang PROCESSING.
- Lease có expiration và heartbeat để worker khác tiếp quản khi worker cũ chết.
- Lock theo resource/environment khi thao tác không thể chạy đồng thời.

Lock không nên tồn tại vô thời hạn. Nếu worker bị treo, lease phải hết hạn để hệ thống phục hồi. Nhưng lease hết hạn không chứng minh worker cũ đã dừng; side effect ở hệ thống đích vẫn có thể đang chạy. Dùng fencing token hoặc version tăng dần để hệ thống đích từ chối thao tác từ worker cũ sau khi lease mới được cấp.

Không dựa vào file lock trong workspace ephemeral để điều phối giữa runner khác nhau. Trạng thái và khóa cần nằm trong hệ thống chia sẻ có tính nguyên tử, quyền truy cập và audit phù hợp.

## 7. Retry có kiểm soát theo loại lỗi

Không retry mọi lỗi với cùng cách. Phân loại lỗi trước:

| Loại lỗi | Ví dụ | Hành động |
|---|---|---|
| Transient | Timeout, 429, service tạm unavailable | Retry có backoff, jitter và giới hạn |
| Throttling | API rate limit, registry giới hạn upload | Tôn trọng Retry-After hoặc quota |
| Permanent input | Digest sai định dạng, repository không được phép | Dừng; sửa request hoặc policy |
| Policy rejection | Signature không hợp lệ, approval thiếu | Không retry tự động; cần xử lý nguyên nhân |
| Conflict | Resource đã được cập nhật bởi request khác | Đọc trạng thái mới và giải quyết conflict |
| Unknown outcome | Timeout sau khi gửi side effect | Đối soát hệ thống đích trước khi retry |
| Partial failure | Một số bước đã hoàn thành, bước sau thất bại | Resume từ checkpoint hoặc chạy compensation |

Dùng exponential backoff có jitter để tránh nhiều worker retry đồng thời. Đặt giới hạn số lần thử, tổng thời gian và ngân sách retry. Sau khi vượt giới hạn, chuyển request sang trạng thái cần can thiệp, giữ evidence và thông báo owner.

Retry chỉ nên lặp lại bước có thể an toàn hoặc đã có idempotency guard. Nếu lệnh deploy có thể tạo revision mới mỗi lần, cần kiểm tra trạng thái hiện tại trước khi gửi lại.

## 8. Không giả định exactly-once delivery

Message broker hoặc CI provider có thể quảng bá delivery semantics như at-least-once. Ngay cả khi một nền tảng có bảo đảm mạnh hơn trong một phạm vi cụ thể, side effect qua nhiều hệ thống vẫn có thể không nằm trong cùng transaction.

Ví dụ, consumer nhận event, gọi cloud API tạo deployment và sau đó ghi database. Nếu cloud API thành công nhưng consumer mất kết nối trước khi ghi database, hệ thống không thể biết chắc side effect đã xảy ra chỉ từ record nội bộ.

Thiết kế thực tế nên giả định:

- Event có thể đến nhiều lần.
- Event có thể đến sai thứ tự.
- Consumer có thể dừng giữa chừng.
- Response có thể mất sau khi side effect thành công.
- Một request có thể bị xử lý bởi nhiều worker nếu không có atomic claim.
- Hệ thống đích có thể có trạng thái riêng và eventual consistency.

Đạt hành vi gần “một lần về mặt nghiệp vụ” bằng deduplication, idempotency, state reconciliation và audit; không dựa vào lời hứa exactly-once chung cho toàn pipeline.

## 9. Đóng băng đầu vào để tránh chạy trên dữ liệu đã thay đổi

Một handoff không nên chỉ truyền branch hoặc tag rồi để downstream resolve ở thời điểm chạy. Branch, tag, dependency range, base image hoặc cấu hình có thể thay đổi giữa lúc producer tạo request và consumer xử lý.

Gói đầu vào cần cố định:

- Source commit SHA.
- Workflow definition revision.
- Artifact digest và package coordinate.
- Dependency lockfile digest hoặc materials quan trọng.
- Container base image digest.
- Configuration snapshot/version được phê duyệt.
- Environment và deployment target.
- Approval/change request reference.
- Schema/version của handoff contract.

Consumer xác minh các giá trị này trước khi xử lý. Nếu producer gửi branch main, consumer cần lấy commit SHA từ run đã xác minh và ghi lại; không tự resolve main lần nữa rồi giả định nội dung không đổi.

Đầu vào bất biến giúp retry xử lý cùng một đối tượng. Nếu muốn dùng source hoặc config mới, phải tạo request mới hoặc đánh dấu request cũ SUPERSEDED.

## 10. Xử lý khi đầu vào thay đổi giữa các lần chạy

Có thể xảy ra trường hợp request được nhận lúc commit A còn là head của branch, nhưng đến khi retry branch đã trỏ tới commit B. Không được âm thầm thay A bằng B trong cùng một request.

Quy tắc quyết định:

- **Artifact digest không đổi, evidence còn hiệu lực:** có thể retry cùng request nếu các điều kiện khác vẫn đạt.
- **Source commit đổi nhưng artifact đã được cố định:** xử lý theo digest và provenance của artifact đã phê duyệt; không lấy source mới để rebuild ngầm.
- **Artifact digest đổi:** tạo request mới, chạy lại security gate và yêu cầu approval mới nếu policy yêu cầu.
- **Workflow revision đổi:** xác minh revision mới; không dùng approval/provenance của workflow cũ cho artifact mới.
- **Dependency hoặc base image đổi:** tạo build mới và evidence mới.
- **Environment/configuration đổi:** đánh giá lại policy và approval gắn với target mới.
- **Approval hết hạn hoặc bị thu hồi:** dừng handoff cho đến khi có approval hợp lệ.

Ghi lại cả input ban đầu và input hiện tại để điều tra. Không ghi đè request cũ bằng giá trị mới vì sẽ làm mất lịch sử quyết định.

## 11. Kiểm tra freshness của approval và security evidence

Approval, scan result và provenance có thể hết hiệu lực khi context thay đổi. Trước khi thực hiện side effect, kiểm tra:

- Approval còn hiệu lực, chưa bị revoke và gắn đúng digest/environment.
- Finding hoặc risk exception chưa hết hạn.
- Scan result đủ mới theo policy và tham chiếu đúng digest.
- Certificate/signer identity vẫn được chấp nhận.
- Artifact chưa bị quarantine hoặc thu hồi.
- Deployment window và change record còn hợp lệ.
- Policy version hiện tại có yêu cầu mới kể từ lần approval trước không.

Không coi timestamp gần đây là bằng chứng đủ. Một scan mới trên digest cũ không xác minh digest mới; một approval mới cho version string không bảo đảm package không bị overwrite.

Nếu evidence hết hạn, có thể chạy lại bước xác minh không tạo side effect. Nếu artifact hoặc đầu vào đã thay đổi, cần build/scan/approve lại theo policy thay vì chỉ cập nhật timestamp.

## 12. Handoff giữa pipeline cần có contract rõ ràng

Producer và consumer phải thống nhất schema và semantics của message. Một handoff contract nên định nghĩa:

- Schema version và field bắt buộc.
- Producer identity và loại trigger được chấp nhận.
- Request ID, idempotency key và correlation ID.
- Source commit, workflow revision, run/attempt.
- Artifact digest, provenance/signature reference và evidence.
- Environment/target và action được yêu cầu.
- Approval/change reference và thời hạn.
- Cách biểu diễn retry, cancellation, supersede và permanent failure.
- Consumer response, trạng thái cuối và error code.

Không để consumer đoán field thiếu hoặc dùng default có thể thay đổi hành vi bảo mật. Nếu schema version không hỗ trợ, từ chối rõ ràng và lưu message phục vụ điều tra. Khi thay đổi contract, dùng version mới và kế hoạch tương thích có thời hạn.

### 12.1. Ví dụ payload handoff

~~~json
{
  "schemaVersion": "1",
  "requestId": "release-request-7842",
  "idempotencyKey": "deploy/service-a/prod/sha256-DIGEST/change-7842/v1",
  "correlationId": "trace-91a2",
  "producer": {
    "repositoryId": "repo-123",
    "workflowRevision": "WORKFLOW_COMMIT_SHA",
    "runId": "run-456",
    "attempt": 2
  },
  "source": {
    "commit": "SOURCE_COMMIT_SHA"
  },
  "artifact": {
    "reference": "registry.example.invalid/service-a@sha256:DIGEST",
    "digest": "sha256:DIGEST",
    "provenanceReference": "evidence/provenance/attestation-456"
  },
  "target": {
    "environment": "production"
  },
  "approval": {
    "changeId": "change-7842",
    "expiresAt": "2026-12-14T18:00:00Z"
  }
}
~~~

Đây là payload minh họa, không phải schema chuẩn. Consumer vẫn phải xác thực producer, run và approval qua nguồn tin cậy; không tin các giá trị JSON chỉ vì message có cấu trúc. Không đặt secret hoặc bearer token trong payload. Dùng reference có quyền truy cập giới hạn để lấy evidence.

## 13. Xử lý message đến sai thứ tự

Event có thể đến trễ hoặc đảo thứ tự. Ví dụ, release-approved đến sau release-cancelled do retry hoặc queue partition. Consumer cần dùng version/sequence hoặc state transition có điều kiện:

- Chỉ cho phép transition hợp lệ, chẳng hạn RECEIVED sang PROCESSING.
- Từ chối event cũ nếu sequence thấp hơn trạng thái đã ghi.
- Kiểm tra approval hiện tại thay vì tin event approval cũ.
- Không để SUCCEEDED bị ghi đè bởi trạng thái PROCESSING của message đến muộn.
- Ghi nhận event ID đã xử lý để deduplicate.
- Khi không thể xác định thứ tự, đọc trạng thái chuẩn từ hệ thống sở hữu resource.

Không sắp xếp chỉ bằng timestamp từ producer nếu clock có thể lệch. Ưu tiên sequence number hoặc version được cấp bởi control plane/database có tính nhất quán.

## 14. Hạn chế cạnh tranh khi nhiều pipeline cùng tác động một resource

Hai release request có thể cùng muốn deploy một service vào production. Nếu cả hai được kiểm tra trên trạng thái cũ rồi cùng triển khai, request cũ có thể ghi đè request mới.

Các biện pháp:

- Serialize theo service/environment hoặc resource key.
- Dùng deployment controller có queue và policy.
- Kiểm tra expected current digest/version trước khi update.
- Dùng compare-and-swap hoặc optimistic concurrency.
- Dùng fencing token để worker cũ không thể ghi sau worker mới.
- Định nghĩa chính sách ưu tiên: release mới supersede, hay phải chờ release hiện tại hoàn tất.
- Ghi trạng thái desired và actual để reconcile khi job thất bại.

Lock chỉ ngăn cạnh tranh nếu hệ thống đích cũng tôn trọng lock/version. Nếu một job cũ vẫn giữ credential và có thể gọi API sau khi lock hết hạn, cần token/session ngắn hạn hoặc fencing tại resource đích.

## 15. Xử lý side effect một phần và compensation

Một pipeline handoff có thể hoàn thành một số bước rồi thất bại:

1. Artifact đã được copy sang registry đích.
2. Metadata promotion đã ghi.
3. Approval hết hạn trước khi deployment.
4. Deployment controller đã cập nhật một phần workload.
5. Job mất kết nối trước khi ghi trạng thái cuối.

Không chạy lại toàn bộ mà không kiểm tra bước nào đã hoàn thành. Dùng checkpoint và trạng thái từng bước:

| Bước | Trạng thái cần ghi | Khi retry |
|---|---|---|
| Fetch artifact | Digest đã tải và xác minh | Dùng lại đúng digest hoặc fetch lại theo digest |
| Verify evidence | Policy version và decision | Xác minh freshness trước khi dùng lại |
| Promote | Digest nguồn/đích và promotion ID | Nếu đã promote cùng digest, trả kết quả hiện có |
| Approve | Approval ID, scope và expiry | Kiểm tra approval vẫn còn hiệu lực |
| Deploy | Target, desired digest, operation ID | Reconcile actual state trước khi gửi lại |
| Record result | Deployment ID và final status | Ghi idempotent theo request ID |

Compensation là hành động khắc phục khi không thể rollback transaction. Ví dụ, nếu promote artifact thành công nhưng deployment bị từ chối, có thể giữ artifact trong release candidate hoặc quarantine thay vì xóa tùy tiện. Nếu deployment cập nhật một phần, controller cần reconcile hoặc rollback theo digest đã xác minh. Compensation cũng có thể tạo side effect và cần idempotency riêng.

## 16. Ví dụ xử lý idempotent ở consumer

Pseudocode dưới đây minh họa logic. Storage và API thực tế phải cung cấp transaction/unique constraint hoặc primitive tương đương.

~~~text
on_handoff(message):
  validate_schema(message)
  verify_producer_and_request(message)
  verify_artifact_digest_and_provenance(message)

  key = message.idempotencyKey
  record = atomic_get_or_create(key)

  if record.state == SUCCEEDED:
      return record.previous_result

  if record.state == PROCESSING and record.lease_is_valid:
      return ACCEPTED_ALREADY_PROCESSING

  claim = atomic_claim_with_new_fencing_token(key)
  if claim.failed:
      return RETRY_LATER

  revalidate_input_and_approval(message)
  reconcile_target_state(message)

  if target_already_matches(message.artifact.digest):
      save_success_once(key, target_reference)
      return target_reference

  perform_side_effect_with_operation_id(key, claim.fencing_token)
  verify_actual_target_digest(message.artifact.digest)
  save_success_once(key, target_reference)
  return target_reference
~~~

Điểm quan trọng là xác minh đầu vào và approval ngay trước side effect, claim atomic, đối soát trạng thái đích và lưu kết quả idempotent. Không coi đoạn pseudocode là transaction phân tán hoàn chỉnh; nếu hệ thống đích không hỗ trợ operation ID hoặc fencing, cần thiết kế reconciliation phù hợp và chấp nhận trạng thái UNKNOWN khi không chắc side effect đã xảy ra.

## 17. Không retry vô hạn và không để message độc hại tạo tải

Một message lỗi có thể gây retry storm, chiếm worker hoặc làm cạn quota registry/cloud API. Cần:

- Giới hạn retry count và thời gian tối đa.
- Exponential backoff kèm jitter.
- Tôn trọng rate limit và Retry-After.
- Dùng dead-letter queue hoặc trạng thái cần xử lý thủ công sau ngưỡng.
- Giới hạn kích thước payload, schema depth và số reference.
- Xác thực producer trước khi tải artifact hoặc gọi dịch vụ tốn kém.
- Giới hạn concurrency theo repository/service/environment.
- Chặn vòng lặp pipeline A kích hoạt B rồi B lại kích hoạt A không có điều kiện kết thúc.
- Alert khi cùng key retry nhiều lần hoặc một producer phát sinh lượng request bất thường.

Không ghi secret hoặc toàn bộ payload nhạy cảm vào log khi retry. Ghi request ID, event ID, digest, error code và reference có kiểm soát để điều tra.

## 18. Quan sát và kiểm toán vòng đời handoff

Log/trace cần liên kết các bước bằng correlation ID nhưng vẫn giữ định danh riêng:

- Producer repository, workflow revision, run ID và attempt.
- Event ID, request ID, idempotency key và schema version.
- Consumer identity, worker ID, lease/fencing token reference.
- Source commit, artifact digest và provenance reference.
- Target environment/resource và expected current version.
- Retry count, delay, error class và trạng thái cuối.
- Approval/change ID và expiry.
- Side effect operation ID, actual digest/version và kết quả reconcile.
- Người hoặc service hủy, supersede hoặc can thiệp thủ công.

Audit log nên được gửi tới hệ thống độc lập với runner và consumer. Không lưu token, secret hoặc private key. Với thao tác production, phải truy được từ deployment record về handoff request, run tạo artifact và evidence đã được xác minh.

## 19. Kiểm thử retry, duplicate và input drift

Không chỉ kiểm tra happy path. Cần mô phỏng:

- Gửi cùng event hai hoặc nhiều lần.
- Gửi hai event ID khác nhau nhưng cùng idempotency key.
- Timeout sau khi side effect thành công nhưng trước khi response.
- Worker chết sau claim, trước side effect và sau side effect.
- Hai worker cùng claim một request.
- Lease hết hạn trong khi worker cũ vẫn đang chạy.
- Message đến sai thứ tự.
- Approval bị revoke giữa lúc verify và lúc deploy.
- Branch/tag di chuyển sau khi request được tạo.
- Artifact digest đổi trong lúc downstream đang retry.
- Registry hoặc cloud API trả 429/5xx rồi phục hồi.
- Pipeline bị cancel trong lúc promotion/deployment một phần.

Kết quả mong đợi:

- Một request logic không tạo side effect trùng.
- Worker cũ không thể ghi đè kết quả của worker mới.
- Input thay đổi không bị thay thế âm thầm trong cùng request.
- Approval/evidence hết hiệu lực khiến thao tác bị dừng.
- Retry chỉ lặp bước an toàn hoặc đối soát trước khi chạy lại.
- Mọi trạng thái UNKNOWN, conflict và permanent failure đều có owner và audit record.

## 20. Checklist xử lý gửi lại, chạy trùng và input thay đổi

- [ ] Event ID, request ID, run ID, attempt và idempotency key có semantics riêng.
- [ ] Idempotency key ổn định cho cùng thao tác và thay đổi khi request nghiệp vụ khác.
- [ ] Consumer lưu trạng thái handoff bền vững với unique constraint hoặc atomic claim.
- [ ] Side effect có operation ID/idempotency guard hoặc cơ chế reconcile.
- [ ] Hai worker không thể cùng xử lý một request mà không có coordination.
- [ ] Lease/lock có expiry, heartbeat và fencing phù hợp.
- [ ] Retry phân biệt lỗi transient, permanent, conflict, partial và unknown outcome.
- [ ] Backoff, jitter, retry budget, rate limit và dead-letter handling được cấu hình.
- [ ] Source commit, workflow revision, dependency/materials và artifact digest được cố định.
- [ ] Input drift tạo request mới hoặc supersede request cũ; không âm thầm thay giá trị.
- [ ] Approval, scan, signature và provenance được kiểm tra freshness trước side effect.
- [ ] Message đến sai thứ tự không làm trạng thái lùi hoặc triển khai artifact cũ.
- [ ] Nhiều pipeline tác động cùng resource được serialize hoặc dùng optimistic concurrency.
- [ ] Side effect một phần có checkpoint, reconciliation và compensation.
- [ ] Log/audit liên kết producer, consumer, request, digest, retry và deployment.
- [ ] Đã kiểm thử duplicate, timeout, worker crash, race, approval revoke và input drift.

## Kết luận

Retry và duplicate event là đặc tính bình thường của pipeline phân tán. Handoff an toàn cần định danh request theo đúng ngữ nghĩa, lưu trạng thái bền vững, dùng atomic claim và idempotency cho side effect, đồng thời đối soát trạng thái hệ thống đích khi kết quả không chắc chắn. Đầu vào phải được cố định bằng commit, workflow revision, dependency và artifact digest; nếu chúng thay đổi, tạo request mới hoặc đánh dấu request cũ bị thay thế. Approval và security evidence cần được kiểm tra lại ngay trước thao tác đặc quyền. Với retry có giới hạn, coordination, reconciliation và audit đầy đủ, pipeline có thể phục hồi lỗi tạm thời mà không tạo deployment trùng hoặc sử dụng đầu vào đã lỗi thời.
