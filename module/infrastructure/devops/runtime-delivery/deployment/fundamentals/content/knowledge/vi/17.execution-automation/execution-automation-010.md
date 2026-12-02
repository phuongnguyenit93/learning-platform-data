# Nhật ký có cấu trúc và bằng chứng cho từng lần thực thi

Pipeline CI/CD và các công cụ triển khai tự động tạo ra nhiều lần thực thi: build artifact, chạy test, thay đổi cấu hình, áp dụng migration, rollout workload, kiểm tra sức khỏe hoặc rollback. Khi một bước thất bại, nhóm cần biết chính xác lần chạy nào đã thực hiện, ai hoặc hệ thống nào khởi tạo, đầu vào nào được sử dụng, hành động nào đã xảy ra và kết quả được xác minh ra sao.

Nếu chỉ lưu một đoạn log văn bản hoặc trạng thái cuối cùng như `success`/`failed`, việc điều tra có thể thiếu thông tin. Hai lần chạy cùng một pipeline có thể dùng commit, artifact, config revision, môi trường hoặc quyền khác nhau. Nhật ký có cấu trúc và bằng chứng gắn với từng lần thực thi giúp truy vết những khác biệt đó, hỗ trợ vận hành, kiểm toán và cải tiến quy trình.

**Nhật ký có cấu trúc (structured log)** là sự kiện được ghi theo các trường dữ liệu nhất quán, có thể truy vấn và liên kết thay vì chỉ là một dòng văn bản tự do. **Bằng chứng thực thi (execution evidence)** là dữ liệu và tài liệu có thể kiểm tra lại để chứng minh một bước đã được thực hiện với đầu vào nào và đạt kết quả gì. Bằng chứng có thể gồm log, test report, artifact digest, deployment record, approval, metric snapshot hoặc kết quả kiểm tra sau phát hành.

## 1. Vì sao mỗi lần thực thi cần một định danh riêng?

Một pipeline có thể chạy nhiều lần trên cùng commit. Một lần chạy có thể tạo nhiều job và mỗi job có nhiều step. Nếu log chỉ ghi tên pipeline, nhóm khó phân biệt lần chạy nào đã deploy lên staging, lần nào bị hủy và lần nào đã cập nhật production.

Mỗi lần thực thi nên có một `execution_id` duy nhất, không tái sử dụng. Các job và step con cần giữ liên kết với execution đó. Với một lần phát hành, nên liên kết thêm `release_id` hoặc `deployment_id` để nối các lần chạy build, test, deploy và rollback liên quan.

Các định danh thường dùng:

| Định danh | Phạm vi | Mục đích |
|---|---|---|
| `execution_id` | Một lần chạy workflow/pipeline | Truy xuất toàn bộ hoạt động trong lần chạy |
| `run_attempt` | Một lần thử của cùng run hoặc job | Phân biệt retry với lần chạy đầu |
| `job_id` | Một job trong execution | Gom log và kết quả của một nhóm công việc |
| `step_id` | Một bước trong job | Xác định chính xác hành động thành công hoặc thất bại |
| `release_id` | Một lần phát hành logic | Liên kết build, phê duyệt, rollout và xác minh |
| `deployment_id` | Một lần áp dụng lên môi trường đích | Xác định môi trường, phạm vi và trạng thái triển khai |
| `artifact_digest` | Nội dung artifact bất biến | Chứng minh artifact nào thực sự được triển khai |
| `trace_id` / `span_id` | Một luồng xử lý phân tán | Liên kết log với trace qua nhiều dịch vụ |

Không nên dùng một định danh duy nhất cho mọi mục đích. `execution_id` trả lời “lần chạy nào”, `deployment_id` trả lời “lần áp dụng nào”, còn `trace_id` trả lời “các hoạt động nào thuộc cùng một luồng xử lý”. Có thể liên kết chúng bằng metadata.

## 2. Các trường cơ bản của structured log

Một bản ghi log nên có cấu trúc ổn định, kiểu dữ liệu rõ và tên trường nhất quán giữa các workflow. JSON là định dạng phổ biến vì nhiều hệ thống thu thập log có thể parse trực tiếp.

Các trường thường cần có:

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| `timestamp` | Thời điểm sự kiện, ưu tiên UTC và định dạng chuẩn | `2026-12-02T09:15:30.125Z` |
| `level` | Mức độ sự kiện | `INFO`, `WARN`, `ERROR` |
| `event_name` | Tên sự kiện ổn định | `deployment.health_check.completed` |
| `message` | Mô tả ngắn cho người đọc | `Production readiness checks passed` |
| `execution_id` | ID của lần thực thi | `run-8421` |
| `job_id` / `step_id` | Job và step phát sinh sự kiện | `deploy-prod` / `switch-traffic` |
| `service` | Dịch vụ liên quan | `orders-api` |
| `environment` | Môi trường đích hoặc nguồn | `production` |
| `status` | Kết quả theo enum ổn định | `started`, `succeeded`, `failed` |
| `duration_ms` | Thời lượng thực hiện | `1840` |
| `actor` | Người hoặc service account khởi tạo | `release-bot` |
| `source_revision` | Commit/tag đã chọn | `a1b2c3d` |
| `artifact_digest` | Digest artifact | `sha256:...` |
| `config_revision` | Phiên bản cấu hình | `orders-prod-r18` |
| `trace_id` | Liên kết tới trace nếu có | `4bf92f...` |

Ví dụ một sự kiện JSON:

```json
{
  "timestamp": "2026-12-02T09:15:30.125Z",
  "level": "INFO",
  "event_name": "deployment.health_check.completed",
  "message": "Production readiness checks passed",
  "execution_id": "run-8421",
  "job_id": "deploy-prod",
  "step_id": "verify-readiness",
  "service": "orders-api",
  "environment": "production",
  "status": "succeeded",
  "duration_ms": 1840,
  "actor": "release-bot",
  "source_revision": "a1b2c3d",
  "artifact_digest": "sha256:example-digest",
  "config_revision": "orders-prod-r18"
}
```

Giá trị digest trong ví dụ chỉ minh họa định dạng. Trong hệ thống thật, phải ghi digest đầy đủ do registry hoặc hệ thống build trả về. Không tự tạo digest hoặc dùng tag có thể thay đổi làm bằng chứng duy nhất về nội dung artifact.

## 3. Thiết kế tên sự kiện và schema log ổn định

Structured log chỉ hữu ích khi các hệ thống dùng cùng một ý nghĩa cho cùng một trường. Nếu pipeline A dùng `runId`, pipeline B dùng `execution`, còn pipeline C ghi ID vào message tự do, truy vấn tổng hợp sẽ khó và dễ bỏ sót.

Nên thống nhất:

- Tên trường dùng một quy ước nhất quán, chẳng hạn `snake_case`.
- Thời gian dùng định dạng ISO 8601 UTC; không trộn timestamp local không có timezone.
- ID là chuỗi có định dạng ổn định; không nhúng thông tin bí mật hoặc dữ liệu cá nhân vào ID.
- `status` và `level` dùng tập giá trị có kiểm soát, không phát sinh hàng chục cách viết cho cùng một trạng thái.
- `event_name` mô tả hành động đã xảy ra, không chỉ lặp lại message tự do.
- Trường số dùng kiểu số; thời lượng ghi rõ đơn vị, ví dụ `duration_ms`.
- Trường tùy chọn có thể vắng mặt; không đổi kiểu giữa các lần phát hành.
- Thay đổi schema log cần tương thích với parser, dashboard và alert đang dùng.

Ví dụ tên sự kiện có thể theo cấu trúc `domain.action.result`, như `artifact.publish.succeeded`, `deployment.rollout.started`, `deployment.rollback.completed` hoặc `approval.granted`. Nên giữ danh mục sự kiện ngắn và có owner để tránh mỗi script tự đặt tên.

Không đưa toàn bộ dữ liệu đầu vào vào log chỉ để tăng khả năng điều tra. Hãy ghi những trường cần thiết để xác định hành động và tham chiếu tới nơi lưu artifact/evidence có kiểm soát.

## 4. Gắn log với execution, release và deployment

Một lần thực thi CI/CD có thể tạo artifact rồi kết thúc; một lần deploy có thể được khởi tạo từ artifact đã build trước đó. Do đó, liên kết chỉ bằng run ID của pipeline deploy sẽ không đủ để truy vết nguồn gốc artifact.

Một chuỗi liên kết điển hình:

1. **Source revision:** commit hoặc tag được chọn.
2. **Build execution:** lần chạy tạo artifact.
3. **Artifact identity:** package/image và digest bất biến.
4. **Test execution:** kết quả unit, integration, security và policy check trên đúng digest.
5. **Release record:** quyết định phát hành và phê duyệt liên quan.
6. **Deployment execution:** lần áp dụng artifact vào một môi trường cụ thể.
7. **Post-deployment verification:** health check, smoke test, metric và kết quả nghiệp vụ.
8. **Rollback hoặc follow-up:** execution mới liên kết với release/deployment đã gây ra hành động.

```mermaid
flowchart TD
    A[Source revision] --> B[Build execution]
    B --> C[Artifact digest]
    C --> D[Test evidence]
    D --> E[Release approval]
    E --> F[Deployment execution]
    F --> G[Runtime verification]
    G --> H[Release record]
    F --> I[Rollback execution neu can]
    I --> H
```

Khi một artifact được promote qua staging rồi production, các deployment record cần tham chiếu cùng digest. Nếu production được build lại từ source thay vì promote artifact đã kiểm thử, phải ghi rõ đây là artifact khác và chạy lại các kiểm tra cần thiết.

## 5. Ghi nhận trạng thái và kết quả của từng bước

Mỗi step quan trọng nên phát ra sự kiện bắt đầu và kết thúc, cùng trạng thái có thể truy vấn. Các trạng thái cần có định nghĩa rõ ràng:

- `started`: step đã bắt đầu.
- `succeeded`: step hoàn tất và điều kiện đầu ra đạt.
- `failed`: step không hoàn tất hoặc điều kiện bắt buộc không đạt.
- `skipped`: step không chạy theo điều kiện workflow; cần ghi lý do.
- `cancelled`: bị hủy bởi người hoặc hệ thống.
- `timed_out`: vượt quá deadline.
- `waiting_approval`: đang chờ phê duyệt hoặc điều kiện bên ngoài.
- `retried`: có lần thử mới; cần giữ liên kết với attempt trước.

Không nên ghi `succeeded` chỉ vì lệnh trả exit code 0 nếu step còn có điều kiện hậu kiểm. Ví dụ, lệnh deploy có thể hoàn tất nhưng chỉ một phần replica sẵn sàng. Trạng thái cần phản ánh kết quả thực tế, chẳng hạn `partially_succeeded` hoặc `failed_verification` theo enum đã định nghĩa.

Với thao tác có tác động, nên ghi cả trạng thái trước và sau ở mức cần thiết: số replica mong muốn/thực tế, traffic weight trước/sau, migration version trước/sau hoặc số bản ghi đã xử lý. Không ghi toàn bộ payload dữ liệu nếu chỉ cần count, digest hoặc ID tham chiếu.

## 6. Ghi đầu vào, đầu ra và phiên bản công cụ

Để tái dựng một lần thực thi, cần biết không chỉ code mà còn các đầu vào ảnh hưởng tới kết quả:

- Source revision, branch/tag và trạng thái working tree nếu build từ checkout.
- Artifact name, version và digest.
- Config revision, manifest revision và feature flag có liên quan.
- Môi trường, region, cluster, namespace hoặc resource scope.
- Phiên bản runner, deploy tool, compiler, container builder và action/plugin quan trọng.
- Tham số chạy không nhạy cảm, lựa chọn chiến lược rollout và ngưỡng kiểm tra.
- Danh tính service account/role đã thực hiện thao tác.
- Policy bundle hoặc phiên bản rule được áp dụng.

Với đầu vào nhạy cảm, chỉ ghi tên secret reference, version hoặc secret manager path đã được phép lộ; không ghi secret value. Nếu giá trị cấu hình có thể chứa thông tin nhạy cảm, hãy ghi config revision hoặc hash đã được thiết kế an toàn thay vì serialize toàn bộ cấu hình vào log.

Phiên bản công cụ rất quan trọng khi hành vi pipeline thay đổi theo runner hoặc plugin. Nếu cùng một commit chạy với hai phiên bản deploy tool khác nhau, kết quả có thể khác. Bằng chứng nên cho phép xác định toolchain đã sử dụng mà không cần lưu mọi biến môi trường của process.

## 7. Bằng chứng cho từng loại bước triển khai

Không phải mọi step đều cần cùng loại bằng chứng. Hãy chọn bằng chứng trực tiếp chứng minh điều kiện mà step phải đạt.

| Bước | Bằng chứng phù hợp | Điều cần chứng minh |
|---|---|---|
| Build | Build log, source revision, artifact digest, build metadata | Artifact được tạo từ nguồn và toolchain nào |
| Test | Test report, test case summary, coverage hoặc kết quả kiểm thử liên quan | Bộ kiểm thử nào đã chạy trên artifact/source nào và kết quả ra sao |
| Security scan | Scan report, policy version, finding summary | Artifact đã được quét theo rule nào và còn finding nào |
| Approval | Người/role phê duyệt, thời điểm, release/change reference | Quyết định phát hành được đưa ra bởi ai và cho phạm vi nào |
| Deploy | Deployment ID, target environment, artifact digest, config revision | Artifact nào được áp dụng vào đâu |
| Migration | Migration version, execution ID, checkpoint, validation result | Thay đổi dữ liệu nào đã chạy và trạng thái sau migration |
| Traffic switch | Routing revision, weight trước/sau, target health | Traffic đã được chuyển theo kế hoạch nào |
| Health verification | Probe result, readiness count, thời điểm và endpoint/check name | Workload có đáp ứng tiêu chí sức khỏe đã định không |
| Smoke/business test | Test run, case result, dữ liệu thử nghiệm tham chiếu | Luồng nghiệp vụ trọng yếu có hoạt động đúng không |
| Rollback | Rollback execution, artifact/config trước, lý do và kết quả | Hành động phục hồi nào đã diễn ra và trạng thái sau đó |

Bằng chứng cần được liên kết với đúng execution và artifact. Một ảnh dashboard không có timestamp hoặc môi trường có thể không chứng minh được trạng thái của lần deploy đang xem xét.

## 8. Phân biệt log, metric, trace và audit record

Các loại telemetry bổ sung cho nhau nhưng không thay thế nhau:

- **Log:** ghi sự kiện cụ thể, thông tin ngữ cảnh và lỗi tại một thời điểm.
- **Metric:** đo lường số lượng hoặc phân phối theo thời gian, ví dụ error rate, latency, restart count và số replica ready.
- **Trace:** liên kết các span qua nhiều thành phần để theo dõi một request hoặc luồng xử lý phân tán.
- **Audit record:** ghi nhận hành động có ý nghĩa về trách nhiệm và kiểm soát, chẳng hạn ai phê duyệt, ai thay đổi policy hoặc ai kích hoạt production deployment.
- **Artifact/evidence file:** chứa kết quả chi tiết như test report, scan report, manifest đã áp dụng hoặc bản tổng hợp kiểm tra.

Log có thể chỉ ra một lần rollout bắt đầu, metric cho thấy error rate tăng, trace giúp tìm service gây latency và audit record cho biết ai đã phê duyệt. Nếu chỉ dùng log, nhóm có thể khó phát hiện xu hướng; nếu chỉ dùng metric, nhóm có thể không biết hành động cụ thể nào gây ra thay đổi.

## 9. Correlation ID, trace context và thời gian

Để nối các sự kiện giữa nhiều công cụ, cần truyền correlation context xuyên suốt pipeline và hệ thống runtime khi phù hợp.

Các nguyên tắc:

- Gắn `execution_id` vào log của runner, job và step.
- Gắn `release_id`/`deployment_id` vào sự kiện liên quan tới phát hành.
- Với request runtime, truyền trace context theo chuẩn đang sử dụng để các service tạo span cùng trace.
- Ghi `trace_id` và `span_id` vào log khi có, nhưng không dùng chúng thay cho execution ID.
- Đồng bộ đồng hồ của runner, node và dịch vụ thu thập log; ghi timestamp UTC.
- Giữ cả thời điểm sự kiện xảy ra và thời điểm hệ thống thu thập nếu cần phân tích độ trễ ingest.
- Không nhúng thông tin cá nhân, token hoặc dữ liệu bí mật vào correlation ID.

Khi một job gọi API triển khai, API tạo request tới orchestrator và orchestrator phát sự kiện tới control plane, correlation ID giúp liên kết các phần. Nếu hệ thống ngoài không hỗ trợ truyền context, có thể ghi reference ID của request/operation do hệ thống đó trả về.

## 10. Bảo vệ secret và dữ liệu nhạy cảm trong log

Log và evidence thường được lưu lâu hơn process tạo ra chúng, được chia sẻ cho nhiều nhóm và được index để tìm kiếm. Vì vậy, log có thể trở thành nguồn rò rỉ nếu ghi toàn bộ environment, command line, HTTP header hoặc request body.

Không ghi các giá trị sau vào log thông thường:

- Password, API key, access token, refresh token, private key hoặc certificate private material.
- Cookie, authorization header, session ID có thể dùng để truy cập.
- Connection string chứa credential.
- Dữ liệu cá nhân, dữ liệu thanh toán hoặc payload nghiệp vụ nhạy cảm không cần cho điều tra.
- Nội dung file secret hoặc output của lệnh đọc secret manager.

Các biện pháp bảo vệ:

- Redact theo tên trường và pattern trước khi gửi log ra hệ thống tập trung.
- Dùng allowlist trường được phép ghi thay vì chỉ dựa vào denylist.
- Truyền secret qua secret manager hoặc cơ chế injection an toàn; tránh echo biến môi trường.
- Giới hạn quyền đọc log và evidence theo vai trò, môi trường và mục đích.
- Có retention và quy trình xóa phù hợp với phân loại dữ liệu.
- Nếu phát hiện secret đã lọt vào log, coi đó là một sự cố credential: hạn chế truy cập, đánh giá phạm vi, rotate/revoke và xử lý bản sao theo quy trình.

Masking bằng cách thay một phần token vẫn có thể để lộ đủ thông tin để lạm dụng trong một số trường hợp. Tốt nhất là không ghi secret value ngay từ đầu.

## 11. Lưu giữ và bảo vệ tính toàn vẹn của evidence

Bằng chứng chỉ có giá trị khi có thể truy xuất trong thời gian cần thiết và có cơ sở tin cậy rằng nội dung không bị thay đổi âm thầm.

Một chính sách lưu giữ nên xác định:

- Loại evidence nào cần lưu cho build, test, deploy, approval và rollback.
- Retention theo môi trường, mức độ rủi ro và yêu cầu vận hành/kiểm toán.
- Vị trí lưu chính thức và cách liên kết từ release record.
- Quyền đọc, ghi, xóa và thời hạn của quyền truy cập.
- Cách xử lý artifact/evidence lớn, log index và file đính kèm.
- Cách bảo toàn evidence khi có incident hoặc yêu cầu điều tra.

Với evidence quan trọng, có thể dùng object storage có versioning, retention lock hoặc write-once policy nếu nền tảng và chính sách tổ chức hỗ trợ. Có thể ghi checksum/digest của file trong release record để phát hiện thay đổi nội dung. Hash chứng minh nội dung khớp với digest đã ghi; nó không tự chứng minh ai tạo file hoặc dữ liệu ban đầu có đúng hay không. Cần kết hợp danh tính, quyền ghi và audit log.

Không nên lưu mọi debug log vô thời hạn. Dữ liệu quá lớn làm tăng chi phí, khiến truy vấn khó hơn và tăng phạm vi ảnh hưởng nếu kho log bị truy cập trái phép. Hãy chọn retention theo giá trị bằng chứng và nghĩa vụ lưu trữ.

## 12. Tạo execution evidence bundle cho một lần phát hành

Một evidence bundle là tập hợp các tham chiếu và kết quả liên quan đến một release/deployment, được gom theo một định danh để người vận hành hoặc reviewer có thể kiểm tra.

Một bundle có thể chứa:

1. Release ID, deployment ID và execution ID.
2. Source revision và artifact digest.
3. Build metadata và toolchain version.
4. Test summary và liên kết tới report chi tiết.
5. Security/policy scan summary và trạng thái finding.
6. Approval record và change reference.
7. Environment, region, cluster, namespace và config revision.
8. Deployment plan hoặc manifest đã áp dụng.
9. Migration record và trạng thái dữ liệu nếu có.
10. Rollout events, traffic switch và health verification.
11. Metric/log/trace references trong cửa sổ sau triển khai.
12. Rollback plan, trạng thái cuối và việc còn mở.

Bundle không nhất thiết phải sao chép tất cả file vào một thư mục. Nó có thể là một manifest chứa URI/reference, digest, timestamp và owner của từng evidence. Cách này tránh nhân bản dữ liệu lớn và vẫn giúp truy xuất từ một điểm duy nhất.

Ví dụ manifest rút gọn:

```json
{
  "release_id": "rel-orders-2026-12-02-04",
  "deployment_id": "prod-orders-042",
  "execution_id": "run-8421",
  "service": "orders-api",
  "environment": "production",
  "source_revision": "a1b2c3d",
  "artifact": {
    "name": "orders-api",
    "digest": "sha256:example-digest"
  },
  "config_revision": "orders-prod-r18",
  "result": "succeeded",
  "evidence": [
    {"type": "test-report", "ref": "evidence://run-8421/tests", "digest": "sha256:..."},
    {"type": "approval", "ref": "evidence://rel-orders-2026-12-02-04/approval"},
    {"type": "health-check", "ref": "evidence://prod-orders-042/health"}
  ]
}
```

Manifest thực tế cần tuân theo schema đã định nghĩa, kiểm tra reference có thể truy cập và không chứa credential. `evidence://` ở đây là URI giả định để minh họa, không phải giao thức chuẩn.

## 13. Bằng chứng cho approval và thao tác có tác động

Với production deployment, thay đổi dữ liệu hoặc thao tác khó đảo ngược, cần ghi nhận phê duyệt như một sự kiện có thể truy vết.

Approval record nên cho biết:

- Ai hoặc role nào phê duyệt.
- Phê duyệt vào thời điểm nào và theo change/release nào.
- Phạm vi được phê duyệt: service, môi trường, artifact digest và loại thao tác.
- Điều kiện hoặc ngoại lệ đi kèm.
- Hệ thống nào ghi nhận quyết định và reference tới audit record.
- Phê duyệt còn hiệu lực hay đã bị thu hồi/hết hạn.

Không nên chỉ ghi `approved=true` trong log mà thiếu actor, thời điểm và phạm vi. Một approval cho staging không tự áp dụng cho production; approval cho artifact digest cũ cũng không nên được hiểu là phê duyệt cho artifact mới.

Với thao tác có tác động như migration phá hủy, xóa resource, chuyển traffic hoặc gửi giao dịch, cần ghi cả bước preview/plan, người review, điều kiện trước khi chạy và kết quả sau thao tác. Bằng chứng cần cho thấy hành động nào đã thực sự được thực hiện, không chỉ hành động dự kiến trong plan.

## 14. Truy vấn log để điều tra một lần triển khai

Structured log cho phép lọc theo định danh thay vì tìm từ khóa trong một khối văn bản lớn. Ví dụ truy vấn giả định:

```text
execution_id = "run-8421"
```

Hoặc lọc các lỗi của một deployment:

```text
deployment_id = "prod-orders-042"
AND level IN ["ERROR", "FATAL"]
```

Một số câu hỏi điều tra thường gặp:

- Lần chạy nào đã tạo artifact đang chạy production?
- Test report nào được tạo trên đúng artifact digest đó?
- Ai phê duyệt release và phê duyệt cho môi trường nào?
- Step nào bắt đầu trước khi rollout thất bại?
- Có bao nhiêu replica đã cập nhật và bao nhiêu replica còn phiên bản cũ?
- Config revision nào được áp dụng tại thời điểm lỗi?
- Health check nào thất bại, từ endpoint nào và trong khoảng thời gian nào?
- Rollback đã chạy chưa, dùng artifact nào và trạng thái cuối ra sao?

Nên tạo dashboard hoặc saved query cho các câu hỏi lặp lại, nhưng tránh tạo nhãn có cardinality quá cao trong metric. ID duy nhất phù hợp để tìm trong log hoặc trace; metric thường nên dùng nhãn có tập giá trị giới hạn như service, environment, result và release phase.

## 15. Tích hợp log và evidence vào pipeline

Việc ghi log và gom evidence nên là một phần của workflow, không phải thao tác thủ công sau khi phát hành.

Một pipeline có thể thực hiện:

1. Tạo execution ID và ghi metadata về source revision, actor, trigger và môi trường dự kiến.
2. Ghi sự kiện bắt đầu/kết thúc cho mỗi job và step quan trọng.
3. Sau build, ghi artifact digest và lưu build metadata.
4. Sau test/scan, lưu report, kết quả và phiên bản bộ rule.
5. Trước production, ghi approval record gắn với release và artifact digest.
6. Trong deploy, ghi target, config revision, rollout phase và trạng thái thực tế.
7. Sau deploy, lưu health check, smoke test, metric reference và kết quả nghiệp vụ.
8. Tạo hoặc cập nhật evidence manifest với trạng thái cuối.
9. Nếu rollback, tạo execution record riêng và liên kết với deployment gây ra hành động.

Ví dụ pseudocode:

```text
execution = create_execution_record(
    service = "orders-api",
    source_revision = commit,
    actor = triggering_identity
)

emit_event("pipeline.started", execution_id = execution.id)

artifact = build_and_publish()
record_evidence("artifact", digest = artifact.digest)

test_result = run_tests(artifact.digest)
record_evidence("test-report", ref = test_result.report_ref)
require(test_result.passed)

approval = require_production_approval(artifact.digest)
record_evidence("approval", ref = approval.audit_ref)

deployment = deploy(artifact.digest, environment = "production")
record_evidence("deployment", ref = deployment.record_ref)

verification = verify_runtime(deployment.id)
record_evidence("verification", ref = verification.report_ref)

finalize_execution(status = verification.status)
```

Đây là pseudocode mô tả thứ tự, không phải API cụ thể. Pipeline thực tế cần xử lý retry, timeout, cancellation và trường hợp một step đã tạo tác động nhưng runner mất kết nối trước khi ghi kết quả. Với thao tác không idempotent, cần operation ID hoặc truy vấn trạng thái hệ thống đích trước khi thử lại.

## 16. Những sai lầm thường gặp

- **Chỉ ghi log văn bản tự do:** khó lọc theo execution, release, artifact hoặc môi trường.
- **Không có execution ID duy nhất:** log của nhiều lần chạy bị trộn và không thể tái dựng trình tự.
- **Chỉ lưu tag artifact:** tag có thể được di chuyển; thiếu digest khiến không xác định chính xác nội dung đã deploy.
- **Ghi trạng thái thành công quá sớm:** lệnh deploy hoàn tất nhưng health check hoặc nghiệp vụ chưa đạt.
- **Không liên kết build với deployment:** không biết artifact production được tạo từ commit và lần build nào.
- **Ghi toàn bộ environment hoặc command output:** có thể làm lộ token, password và dữ liệu cá nhân.
- **Dùng ID duy nhất làm metric label:** cardinality tăng cao và làm hệ thống metric tốn tài nguyên.
- **Chỉ lưu ảnh dashboard:** thiếu truy vấn, timestamp, môi trường và nguồn dữ liệu có thể kiểm chứng.
- **Evidence nằm ở nhiều nơi không có manifest:** reviewer phải tìm thủ công và dễ bỏ sót bằng chứng.
- **Cho phép sửa hoặc xóa evidence không có audit:** giảm độ tin cậy của hồ sơ thực thi.
- **Không ghi retry/attempt:** khó phân biệt lần thử đầu thất bại với lần chạy lại thành công.
- **Không ghi trạng thái một phần:** che giấu việc một số replica, migration batch hoặc traffic phase đã hoàn tất.

## 17. Checklist cho nhật ký và bằng chứng thực thi

**Định danh và ngữ cảnh**

- [ ] Mỗi execution có ID duy nhất và có liên kết tới job/step.
- [ ] Release/deployment ID liên kết build, test, approval, deploy và rollback.
- [ ] Có source revision, artifact digest, config revision và môi trường thực tế.
- [ ] Actor, trigger và phiên bản toolchain được ghi nhận phù hợp.

**Chất lượng log**

- [ ] Log theo schema ổn định, timestamp UTC và tên sự kiện nhất quán.
- [ ] Status, level, duration và kết quả có kiểu dữ liệu rõ.
- [ ] Retry, timeout, cancellation và partial success được phân biệt.
- [ ] Correlation/trace context được truyền khi phù hợp.
- [ ] Không ghi secret hoặc dữ liệu nhạy cảm không cần thiết.

**Evidence và tính toàn vẹn**

- [ ] Mỗi loại step có bằng chứng phù hợp với điều kiện cần chứng minh.
- [ ] Test/scan report gắn với đúng artifact digest và policy version.
- [ ] Approval gắn với actor, thời điểm, phạm vi và artifact cụ thể.
- [ ] Deployment record phản ánh target và trạng thái thực tế.
- [ ] Evidence được lưu ở vị trí chính thức, có quyền và retention phù hợp.
- [ ] Có digest/checksum hoặc cơ chế bảo vệ tính toàn vẹn cho file quan trọng.
- [ ] Có evidence manifest giúp truy xuất toàn bộ release từ một điểm.

**Vận hành và điều tra**

- [ ] Có truy vấn tìm toàn bộ log theo execution/deployment ID.
- [ ] Có thể xác định step thất bại và các bước đã tạo tác động.
- [ ] Có log/metric/trace liên kết cho cửa sổ trước và sau deploy.
- [ ] Rollback có execution record riêng và liên kết với lần deploy ban đầu.
- [ ] Có quy trình xử lý khi log/evidence bị thiếu, sai hoặc lộ secret.

Một quy trình tự động hóa đáng tin cậy phải để lại dấu vết có thể truy vấn và kiểm chứng cho từng lần thực thi. Khi định danh, schema log, artifact digest, approval và kết quả xác minh được liên kết xuyên suốt, nhóm có thể biết chính xác điều gì đã xảy ra, tái dựng trạng thái phát hành và đưa ra quyết định vận hành dựa trên bằng chứng thay vì suy đoán.
