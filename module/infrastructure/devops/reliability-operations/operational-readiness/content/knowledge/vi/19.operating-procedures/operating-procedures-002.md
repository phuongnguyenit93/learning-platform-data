# Viết điều kiện đầu vào, quyền cần có và phạm vi tác động

Một quy trình thao tác production chỉ an toàn khi người thực hiện biết chính xác lúc nào được bắt đầu, cần có quyền gì và thao tác có thể ảnh hưởng đến đâu. Một runbook ghi các lệnh cần chạy nhưng không nêu điều kiện đầu vào có thể khiến kỹ sư thực hiện trên sai môi trường, sai cụm hoặc sai phiên bản. Một bước yêu cầu quyền quản trị quá rộng có thể biến lỗi thao tác nhỏ thành sự cố toàn hệ thống. Một thay đổi không giới hạn phạm vi có thể tác động sang tenant, vùng hoặc dịch vụ không nằm trong yêu cầu.

Trong phạm vi **DevOps Reliability Operations – Operational Readiness**, nhóm cần viết các điều kiện đầu vào, quyền cần có và phạm vi tác động thành phần rõ ràng của mỗi quy trình vận hành. Người trực phải xác định được yêu cầu đã đủ điều kiện hay chưa, danh tính nào được phép thực hiện, tài nguyên nào sẽ thay đổi, ai cần phê duyệt và khi nào phải dừng. Các thông tin này giúp quy trình có thể được review, diễn tập, audit và bàn giao giữa các ca trực.

## Ba câu hỏi phải trả lời trước khi thao tác

Mỗi quy trình cần làm rõ ba nhóm thông tin:

1. **Điều kiện đầu vào (preconditions):** trạng thái, dữ liệu, dependency, thời điểm và bằng chứng nào phải có trước khi bắt đầu?
2. **Quyền cần có (required access):** người hoặc workload nào được thực hiện hành động nào, trên tài nguyên nào, trong thời hạn và theo phê duyệt nào?
3. **Phạm vi tác động (impact scope):** thao tác sẽ thay đổi hoặc có thể ảnh hưởng đến dịch vụ, môi trường, vùng, tenant, dữ liệu và người dùng nào?

Ba nhóm này liên kết với nhau. Điều kiện đầu vào xác định liệu hành động có an toàn trong hoàn cảnh hiện tại; quyền xác định ai được phép thực hiện; phạm vi tác động cho biết mức độ rủi ro và mức phê duyệt cần thiết.

| Nhóm thông tin | Nội dung tối thiểu | Ví dụ |
|---|---|---|
| Preconditions | Trigger, trạng thái hiện tại, dependency, backup, health, change window | Release đã được duyệt, staging đạt, backup gần nhất kiểm tra được |
| Required access | Principal, role, action, resource, environment, approval, expiry | Pipeline identity được phép cập nhật deployment trong namespace orders |
| Impact scope | Service, region, cluster, tenant, dữ liệu, người dùng, dependency | Một canary pool chiếm 5% traffic tại một region |
| Guardrails | Giới hạn số lượng, tốc độ, thời gian, ngưỡng dừng | Không thay quá một availability zone mỗi lần |
| Evidence | Snapshot trước/sau, log, approval, command output, validation | Change ID, artifact digest, rollout status và SLI |

Nếu một quy trình không thể xác định phạm vi hoặc không có điều kiện dừng, cần bổ sung trước khi đưa vào danh mục thao tác production.

## Viết điều kiện đầu vào có thể kiểm chứng

Điều kiện đầu vào phải mô tả trạng thái có thể xác minh, không chỉ là lời nhắc chung như “đảm bảo hệ thống ổn định” hoặc “kiểm tra mọi thứ”. Mỗi điều kiện nên nêu dữ liệu cần xem, nguồn kiểm tra, tiêu chí đạt và người chịu trách nhiệm.

### Trigger và mục tiêu thao tác

Mô tả sự kiện khiến quy trình được gọi:

- Một release đã qua các gate và cần triển khai.
- Một node có dấu hiệu lỗi và cần thay thế.
- Replication lag vượt freshness objective.
- Một credential bị nghi ngờ lộ và cần thu hồi.
- Một database cần migration trong change window.
- Một incident cần chuyển traffic sang vùng dự phòng.

Nêu rõ mục tiêu và trạng thái cuối mong muốn. Ví dụ, “thay node lỗi trong pool orders-worker để khôi phục capacity” cụ thể hơn “xử lý node lỗi”. Nếu có nhiều mục tiêu khác nhau, tách thành quy trình riêng hoặc xác định rõ nhánh thực hiện.

### Xác định target và môi trường

Trước khi chạy lệnh, người thực hiện phải xác nhận:

- Environment: development, staging, production hoặc disaster recovery.
- Organization/account/project/subscription.
- Cluster, namespace, region, zone hoặc data center.
- Service, workload, database, queue hoặc resource ID.
- Tenant hoặc nhóm người dùng bị tác động nếu có.
- Phiên bản hiện tại và phiên bản đích.
- Context/endpoint đang được CLI hoặc công cụ sử dụng.

Không dựa vào tên terminal, tab trình duyệt hoặc prompt để kết luận target. Cần dùng lệnh hoặc giao diện xác minh context và so sánh với change record. Với thao tác có rủi ro cao, hiển thị target trong bước xác nhận trước khi thực hiện.

Ví dụ với Kubernetes:

~~~bash
# Xác minh context và namespace hiện tại
kubectl config current-context
kubectl config view --minify -o jsonpath='{..namespace}'

# Kiểm tra workload mục tiêu trước khi thay đổi
kubectl get deployment orders-api -n orders -o wide
kubectl get pods -n orders -l app=orders-api
~~~

Các lệnh trên chỉ đọc trạng thái. Runbook cần nêu context và namespace kỳ vọng; nếu kết quả không khớp, dừng và xác minh trước khi chạy lệnh thay đổi.

### Kiểm tra trạng thái dịch vụ và dependency

Điều kiện đầu vào có thể gồm:

- Availability, error rate, latency và SLO hiện tại.
- Error budget còn lại và incident đang mở.
- Capacity headroom, saturation và queue backlog.
- Database health, replication state và connection pool.
- Network, DNS, TLS và dependency health.
- Backup/restore status và điểm khôi phục phù hợp.
- Replica, quorum hoặc failover readiness.
- Các maintenance hoặc change khác đang diễn ra.

Không nên bắt đầu một thay đổi lớn khi dịch vụ đang có incident chưa được đánh giá, trừ khi chính thay đổi đó là biện pháp giảm thiểu được incident commander phê duyệt. Runbook phải chỉ rõ ngoại lệ này và người có quyền quyết định.

### Kiểm tra artifact, cấu hình và dữ liệu đầu vào

Với thao tác release hoặc migration, xác minh:

- Artifact digest và release ID đã được phê duyệt.
- Source commit, provenance và scan evidence khi policy yêu cầu.
- Config revision và secret reference đúng môi trường.
- Schema version, migration state và compatibility.
- Backup hoặc snapshot trước thay đổi nếu cần.
- Dữ liệu đầu vào có format, schema, encoding và giới hạn kích thước hợp lệ.
- File hoặc manifest được lưu ở nguồn tin cậy, không lấy từ thư mục tạm không xác minh.

Nếu thao tác dựa trên danh sách resource, hãy xác nhận số lượng và phạm vi của danh sách. Một file chứa nhầm wildcard hoặc selector quá rộng có thể thay đổi nhiều đối tượng hơn dự kiến.

### Điều kiện về thời gian và phối hợp

Nêu rõ:

- Change window và timezone.
- Người điều phối hoặc incident commander.
- Owner của service và dependency.
- Người phê duyệt trước khi bắt đầu.
- Kênh liên lạc vận hành và cách gọi hỗ trợ.
- Thời lượng tối đa và deadline của thao tác.
- Thời điểm tránh release, batch, backup hoặc maintenance khác.

Không dùng “ngoài giờ cao điểm” nếu không xác định giờ theo traffic thực tế và timezone. Nếu thao tác có thể kéo dài vượt change window, cần định nghĩa điểm dừng an toàn và quy trình gia hạn.

## Phân loại điều kiện bắt buộc và điều kiện khuyến nghị

Không phải mọi kiểm tra đều có cùng mức độ. Runbook nên đánh dấu rõ:

- **MUST/PRECONDITION:** phải đạt trước khi bắt đầu; nếu không đạt thì không thực hiện.
- **SHOULD/RECOMMENDED:** nên đạt; nếu không đạt cần đánh giá và ghi nhận ngoại lệ.
- **INFORMATIONAL:** dữ liệu tham khảo để người thực hiện hiểu bối cảnh.
- **STOP CONDITION:** điều kiện buộc phải dừng ngay trong quá trình thao tác.

Ví dụ:

| Điều kiện | Mức | Hành động nếu không đạt |
|---|---|---|
| Change được phê duyệt và còn hiệu lực | MUST | Không bắt đầu |
| Target environment/cluster đúng | MUST | Dừng, xác minh context |
| Artifact digest nằm trong release record | MUST | Từ chối deploy |
| SLI ổn định trong cửa sổ quan sát | MUST hoặc SHOULD theo loại change | Dừng hoặc xin đánh giá ngoại lệ |
| Có dashboard và runbook dependency | MUST cho thao tác có impact dependency | Bổ sung bằng chứng trước khi làm |
| Có người theo dõi trong change window | MUST cho thao tác rủi ro cao | Hoãn thao tác |
| Có baseline performance | SHOULD; MUST nếu thay đổi capacity/performance | Ghi nhận giới hạn hoặc bổ sung đo |

Mức MUST/SHOULD phải được xác định theo rủi ro và chính sách của tổ chức. Không đánh dấu mọi thứ là MUST một cách máy móc, vì điều đó tạo quy trình cứng nhắc và dễ bị bỏ qua. Ngược lại, điều kiện liên quan đến target, quyền, backup, integrity hoặc an toàn dữ liệu thường cần được xác định rõ là bắt buộc.

## Xác định quyền cần có theo nguyên tắc least privilege

Mô tả quyền theo từng hành động và tài nguyên, không chỉ nêu tên một vai trò chung như “admin” hoặc “quyền vận hành”. Một quy trình cần quyền đọc log có thể không cần quyền sửa workload. Một migration job có thể cần DDL trong thời gian ngắn nhưng ứng dụng runtime không cần quyền đó.

Với mỗi danh tính, ghi:

- Principal: user, group, service account, workload identity hoặc pipeline identity.
- Purpose: nhiệm vụ cần thực hiện.
- Actions: get/list/read/create/update/delete/execute/approve hoặc quyền cụ thể của nền tảng.
- Resources: service, namespace, database, bucket, secret, cluster hoặc project.
- Environment: nơi quyền có hiệu lực.
- Conditions: MFA, network, ticket, branch, artifact approval hoặc session policy.
- Duration: thời hạn, token TTL hoặc thời điểm hết hạn.
- Approver/owner: người cấp và người chịu trách nhiệm.
- Audit: nơi lưu bằng chứng và cách tra cứu.

### Tách quyền đọc, thay đổi và phê duyệt

Các quyền thường nên được tách:

| Loại quyền | Ví dụ | Kiểm soát |
|---|---|---|
| Read/observe | Xem health, log, metric, resource state | Có thể cấp thường trực theo phạm vi |
| Execute | Chạy job, restart workload, scale service | Giới hạn command/resource và audit |
| Modify | Thay config, deploy, migration, network policy | Gắn change record và approval |
| Delete/destructive | Xóa dữ liệu, volume, queue, account | Phê duyệt riêng, xác nhận target và guardrail |
| Approve | Duyệt release, quyền hoặc change | Tách khỏi người thực hiện khi yêu cầu separation of duties |
| Admin/control plane | Thay đổi IAM, cluster policy, key hoặc audit | Chỉ cấp cho owner chuyên trách, JIT hoặc break-glass |

Không cấp quyền rộng hơn chỉ vì công cụ yêu cầu cấu hình dễ dàng. Hãy xác định action tối thiểu, thử nghiệm policy và giới hạn theo namespace/project/resource. Nếu nền tảng không hỗ trợ scope đủ nhỏ, ghi rõ ngoại lệ và biện pháp bù trừ.

### Quyền của người thực hiện và quyền của automation

Một thao tác có thể được thực hiện trực tiếp bởi kỹ sư hoặc thông qua pipeline/automation. Hai đường này có principal và quyền khác nhau:

- Kỹ sư có quyền yêu cầu hoặc phê duyệt một job.
- Pipeline identity có quyền thực thi thay đổi trên target.
- Deployment controller có quyền cập nhật workload.
- Runtime service account có quyền gọi dependency khi ứng dụng chạy.

Không nhầm quyền của người bấm nút với quyền thực tế mà automation sử dụng. Runbook phải nêu danh tính nào thực thi thay đổi và nơi kiểm tra audit log. Pipeline chỉ nên nhận quyền production khi job được khởi tạo từ nguồn tin cậy và đáp ứng policy.

### JIT và break-glass

Với quyền nhạy cảm, ưu tiên cấp Just-in-Time (JIT) theo nhiệm vụ:

1. Người thực hiện yêu cầu quyền, nêu target, action, lý do và thời lượng.
2. Hệ thống xác minh danh tính, MFA và điều kiện truy cập.
3. Owner hoặc approver phê duyệt.
4. Role/credential có thời hạn được cấp.
5. Hành động gắn với change hoặc incident ID và được audit.
6. Quyền hết hạn hoặc bị thu hồi sau khi hoàn tất.

Break-glass chỉ dùng khi luồng thông thường không thể đáp ứng incident nghiêm trọng. Runbook cần chỉ rõ ai được sử dụng, cách lấy credential, cách cảnh báo, cách giới hạn thao tác và hậu kiểm. Không dùng break-glass như phương thức thường xuyên để bỏ qua approval.

## Xác định phạm vi tác động trước khi thực hiện

Impact scope mô tả những gì có thể thay đổi hoặc bị ảnh hưởng, kể cả tác động gián tiếp qua dependency. Phạm vi phải cụ thể và có thể đối chiếu với target thực tế.

### Các chiều phạm vi

| Chiều | Cần ghi rõ |
|---|---|
| Dịch vụ | Service, component, API, worker hoặc job |
| Môi trường | Dev, staging, production, DR |
| Hạ tầng | Account/project, cluster, namespace, node pool |
| Địa lý | Region, zone, data center hoặc site |
| Dữ liệu | Database, schema, table, partition, bucket, queue |
| Người dùng | Tenant, nhóm khách hàng, kênh hoặc phần trăm traffic |
| Dependency | Database, cache, identity, payment provider, DNS, broker |
| Thời gian | Bắt đầu, thời lượng dự kiến, thời gian degraded |
| Hành động | Read, write, restart, scale, deploy, migrate, delete |

Nêu cả phạm vi trực tiếp và gián tiếp. Ví dụ, restart một worker pool có thể không thay đổi database nhưng làm tăng queue backlog và trễ xử lý đơn. Thay đổi DNS có thể ảnh hưởng nhiều service dùng chung record. Rotate một secret có thể làm gián đoạn tất cả workload chưa được cập nhật.

### Blast radius

Blast radius là phạm vi tối đa có thể bị ảnh hưởng nếu thao tác hoặc thay đổi thất bại. Có thể giới hạn bằng:

- Canary hoặc một nhóm instance nhỏ.
- Một namespace, cluster, zone hoặc region trước khi mở rộng.
- Một tenant hoặc nhóm người dùng được chọn.
- Batch size và concurrency limit.
- Rate limit hoặc quota cho automation.
- Thời hạn credential và phạm vi token.
- Feature flag hoặc traffic percentage.
- Tách biệt tài nguyên và quyền theo môi trường.

Runbook cần nêu giới hạn ban đầu và điều kiện mở rộng. Ví dụ, chỉ chuyển 5% traffic sang phiên bản mới trong giai đoạn canary; chỉ mở rộng khi error rate, latency và business completion vẫn trong ngưỡng. Nếu không đạt, dừng rollout và thực hiện rollback theo quy trình.

### Phân loại mức tác động

Một cách phân loại đơn giản:

| Mức | Phạm vi minh họa | Kiểm soát gợi ý |
|---|---|---|
| Low | Một instance không nhận traffic hoặc môi trường thử nghiệm | Owner thao tác, xác minh sau thay đổi |
| Medium | Một service/namespace hoặc nhóm người dùng nhỏ | Change record, peer review và monitoring |
| High | Một vùng, database production hoặc luồng nghiệp vụ critical | Approval rõ ràng, người theo dõi, rollback plan và stop criteria |
| Critical | Nhiều vùng, dữ liệu không thể phục hồi, IAM/control plane hoặc hành động có thể gây outage diện rộng | Incident/change command, phân tách nhiệm vụ, xác nhận độc lập và kế hoạch phục hồi |

Phân loại thực tế cần dựa trên business impact, khả năng phục hồi, mức độ nhạy cảm dữ liệu và dependency. Một thao tác chỉ tác động một database có thể vẫn là Critical nếu đó là nguồn dữ liệu duy nhất của toàn bộ dịch vụ.

## Guardrails, giới hạn và điều kiện dừng

Điều kiện đầu vào chỉ xác nhận thời điểm bắt đầu. Trong khi thực hiện, trạng thái có thể thay đổi. Vì vậy, mỗi quy trình cần có guardrails và stop conditions.

Guardrails có thể bao gồm:

- Số lượng instance hoặc resource tối đa mỗi batch.
- Phần trăm traffic tối đa ở từng giai đoạn.
- Concurrency hoặc request rate tối đa.
- Timeout và deadline cho từng bước.
- Ngưỡng latency, error rate, queue age hoặc SLO burn rate.
- Ngưỡng replication lag và RPO.
- Dung lượng trống tối thiểu.
- Số lần retry tối đa.
- Thời lượng credential và change window.
- Điều kiện không được đồng thời chạy một change khác.

Stop condition cần viết dưới dạng có thể quan sát:

- Error rate tăng vượt ngưỡng trong cửa sổ quy định.
- p95/p99 latency vượt SLO hoặc baseline đã phê duyệt.
- Business completion giảm vượt giới hạn.
- Database replication lag vượt RPO/freshness objective.
- Queue oldest message age tăng liên tục hoặc tiến gần retention limit.
- Health check/readiness không đạt sau thời gian chờ.
- Target hoặc artifact digest không khớp change record.
- Có incident mới hoặc mất liên lạc với người chịu trách nhiệm.
- Thao tác vượt change window hoặc không thể xác minh kết quả.

Khi stop condition xảy ra, runbook phải nêu hành động: dừng batch, ngừng rollout, khóa dispatch, chuyển traffic về phiên bản ổn định, giữ nguyên dữ liệu để điều tra hay gọi incident commander. Không để người trực tự đoán có nên tiếp tục.

## Xác định thứ tự, phụ thuộc và điểm không thể quay lại

Một thao tác có thể gồm nhiều bước phụ thuộc nhau. Runbook cần ghi thứ tự và điều kiện chuyển bước:

~~~mermaid
flowchart TD
    A[Kiểm tra preconditions] --> B{Đạt tất cả điều kiện bắt buộc?}
    B -- Không --> X[Dừng và báo owner]
    B -- Có --> C[Xác minh quyền và target]
    C --> D{Đúng principal và phạm vi?}
    D -- Không --> X
    D -- Có --> E[Thực hiện batch đầu tiên]
    E --> F[Quan sát SLI và health]
    F --> G{Guardrails đạt?}
    G -- Không --> H[Dừng / rollback / incident]
    G -- Có --> I[Đánh giá mở rộng]
    I --> J[Hoàn tất và lưu evidence]
~~~

Với mỗi bước, nêu:

- Input cần có và output tạo ra.
- Thành phần phải hoàn tất trước đó.
- Thời gian chờ và timeout.
- Cách xác minh kết quả.
- Có thể retry hay không.
- Tác động nếu bước thất bại giữa chừng.
- Cách tiếp tục, rollback hoặc phục hồi.

### Điểm không thể quay lại

Một số thao tác có thể không thể rollback đơn giản:

- Xóa dữ liệu hoặc ghi đè snapshot.
- Database migration xóa cột hoặc thay đổi semantics.
- Gửi payment, email, webhook hoặc event ra hệ thống ngoài.
- Rotate key làm credential cũ mất hiệu lực.
- Chuyển ownership hoặc xóa resource dùng chung.
- Thay đổi định dạng dữ liệu mà phiên bản ứng dụng cũ không đọc được.

Đánh dấu rõ irreversible step, yêu cầu xác nhận độc lập, backup/restore hoặc compensation plan trước khi thực hiện. Không ghi “rollback nếu lỗi” nếu chưa chứng minh được dữ liệu và dependency có thể quay về trạng thái trước.

## Mẫu mô tả thao tác có thể tái sử dụng

Một SOP/runbook nên có phần đầu chuẩn hóa để người trực biết ngay có được bắt đầu hay không.

~~~yaml
procedure:
  id: PROC-ORDERS-DEPLOY-01
  name: Deploy orders-api canary
  owner: orders-service
  purpose: Deploy approved image to a limited production pool

trigger:
  - Release approved for production

preconditions:
  required:
    - change_record: approved
    - artifact_digest: matches_release_record
    - staging_smoke_test: passed
    - production_sli: within_guardrails
    - active_incident: none_or_explicitly_approved
  recommended:
    - dependency_dashboard: available
    - rollback_artifact: verified

access:
  executor: orders-deploy-pipeline
  actions:
    - update_deployment
    - read_rollout_status
  resources:
    - cluster: prod-ap-southeast-1
      namespace: orders
      workload: orders-api
  approval: release-approval
  credential_ttl: 30m

impact:
  environment: production
  region: ap-southeast-1
  initial_traffic_percent: 5
  max_unavailable: 1
  dependencies:
    - orders-database
    - payment-provider

guardrails:
  error_rate_max: 0.01
  p95_latency_max_ms: 800
  observation_window: 10m

stop_conditions:
  - error_rate_above_guardrail
  - p95_latency_above_guardrail
  - artifact_or_target_mismatch

evidence:
  - change_id
  - deployed_digest
  - rollout_status
  - sli_before_and_after
  - executor_and_approver
~~~

Đây là cấu trúc minh họa, không phải schema dùng trực tiếp cho mọi công cụ. Các trường số liệu cần có đơn vị rõ ràng; tên action và resource phải khớp với nền tảng thực tế. Trường initial_traffic_percent có đơn vị phần trăm; không nên dùng số không đơn vị trong schema production nếu dễ gây nhầm lẫn.

## Ví dụ: viết điều kiện và quyền cho một database migration

Giả sử dịch vụ đơn hàng cần thêm cột và index để hỗ trợ truy vấn mới. Migration được thiết kế theo hướng expand-and-contract để phiên bản ứng dụng cũ và mới có thể cùng hoạt động trong giai đoạn rollout.

### Điều kiện đầu vào

- Change record có migration plan và owner phê duyệt.
- Migration artifact/version đã được review và checksum xác minh.
- Backup gần nhất có thể đọc; restore test còn hiệu lực theo policy.
- Database replication và storage health đạt yêu cầu.
- Không có migration khác đang chạy trên cùng database/schema.
- Có baseline query latency, lock wait, replication lag và connection count.
- Phiên bản ứng dụng đang chạy tương thích với schema sau bước expand.
- Change window đủ dài và có DBA/platform owner theo dõi.

### Quyền cần có

- Migration identity riêng, chỉ có quyền DDL cần thiết trên schema orders.
- Quyền đọc metadata và trạng thái migration.
- Không dùng credential runtime của orders-api.
- Quyền thực thi được cấp trong change window và thu hồi sau khi hoàn tất.
- Người phê duyệt migration tách khỏi người thực hiện khi chính sách yêu cầu.

### Phạm vi và guardrails

- Chỉ database production của service orders tại region được chỉ định.
- Không thay đổi schema của payments hoặc service khác.
- Tạo index theo chiến lược online/concurrently nếu engine hỗ trợ và đã kiểm thử.
- Dừng nếu lock wait, replication lag hoặc query latency vượt ngưỡng.
- Không chạy bước contract xóa cột trong cùng một lần triển khai nếu chưa xác nhận toàn bộ consumer đã ngừng dùng cột cũ.

### Xác minh sau thao tác

- Migration version được ghi nhận chính xác.
- Schema, index và constraint ở trạng thái mong đợi.
- Query plan và latency không suy giảm ngoài giới hạn.
- Replication lag trở lại mục tiêu.
- Ứng dụng cũ và mới đều đọc/ghi được trong giai đoạn tương thích.
- Không có transaction hoặc job bị kẹt do migration.
- Audit log ghi principal, thời gian, schema và change ID.

Nếu migration thất bại sau khi đã thay đổi schema, không chạy lại một cách mù quáng. Xác định migration có idempotent không, trạng thái transaction, lock và dữ liệu đã thay đổi đến đâu. Với thay đổi không thể đảo ngược, có thể cần roll-forward fix hoặc restore theo kế hoạch đã phê duyệt.

## Ví dụ: giới hạn phạm vi khi xử lý một node lỗi

Một node trong worker pool có dấu hiệu disk I/O cao và liên tục fail health check. Mục tiêu là thay node đó mà không làm gián đoạn xử lý đơn.

Preconditions:

- Xác định node ID, pool, zone và workload đang chạy.
- Xác nhận worker pool còn đủ capacity khi loại node khỏi service.
- Queue backlog và oldest message age nằm trong giới hạn.
- Các worker còn lại healthy và có thể nhận tải.
- Không có deployment hoặc maintenance khác trên cùng pool.
- Có thể drain workload mà không mất message chưa xác nhận.

Required access:

- SRE có quyền đọc node, pod, event và queue metrics.
- Automation identity được phép cordon/drain đúng node pool.
- Quyền xóa/recreate node chỉ cấp cho automation đã duyệt hoặc người có JIT.
- Không cần quyền quản trị toàn cluster nếu thao tác chỉ trên node pool được chỉ định.

Impact scope:

- Một node trong pool orders-worker, một zone.
- Các pod trên node sẽ được reschedule.
- Queue có thể tăng trong thời gian drain.
- Không tác động trực tiếp đến database hoặc payment provider.

Guardrails và stop:

- Không drain nếu capacity headroom sau drain thấp hơn ngưỡng.
- Không force-delete pod đang xử lý message chưa checkpoint.
- Dừng nếu queue age tăng nhanh hoặc số worker healthy giảm dưới mức tối thiểu.
- Chỉ thay node tiếp theo sau khi node trước đã healthy và backlog ổn định.

Sau khi thay node, xác minh worker registration, queue consumption, retry rate, duplicate handling và business completion. Không chỉ kiểm tra node mới ở trạng thái Ready.

## Quản lý ngoại lệ và thay đổi ngoài kế hoạch

Thực tế có thể có điều kiện không đạt nhưng thao tác vẫn cần thiết để khôi phục dịch vụ. Ngoại lệ phải có:

- Điều kiện không đạt và bằng chứng.
- Tác động nếu tiếp tục hoặc trì hoãn.
- Phạm vi ngoại lệ và thời hạn.
- Biện pháp bù trừ, guardrail bổ sung và phương án dừng.
- Người có thẩm quyền chấp nhận rủi ro.
- Incident/change reference.
- Người theo dõi và tiêu chí kết thúc ngoại lệ.

Không cho phép người thực hiện tự bỏ qua precondition bắt buộc mà không có quyết định của owner/incident commander. Nếu trạng thái hệ thống thay đổi trong lúc chờ phê duyệt, đánh giá lại điều kiện trước khi tiếp tục.

Với emergency change, có thể rút ngắn một số bước phê duyệt theo chính sách incident nhưng vẫn phải giữ danh tính, phạm vi, lý do, audit và hậu kiểm. Ghi rõ bước nào được thực hiện trước và bước nào cần hoàn tất sau khi dịch vụ ổn định.

## Lưu bằng chứng thực thi

Mỗi lần chạy quy trình nên tạo một record có thể truy vết:

- Procedure ID và version.
- Change/incident ID.
- Người yêu cầu, người phê duyệt và principal thực thi.
- Target context trước khi thay đổi.
- Preconditions và kết quả xác minh.
- Quyền được cấp, thời điểm bắt đầu/kết thúc và cách thu hồi.
- Phạm vi dự kiến và phạm vi thực tế.
- Artifact/config/data version liên quan.
- Thời điểm từng bước và command/tool output quan trọng.
- Guardrail, stop condition hoặc ngoại lệ đã xảy ra.
- Kết quả validation trước/sau.
- Quyết định hoàn tất, rollback hoặc chuyển incident.

Không lưu password, token, private key hoặc dữ liệu nhạy cảm trong evidence. Log cần đủ để audit nhưng phải tuân thủ chính sách bảo vệ dữ liệu và retention.

## Kiểm thử quy trình trước khi đưa vào production

Một SOP cần được thử nghiệm cả đường đi thành công và các nhánh thất bại:

| Tình huống | Điều cần xác minh |
|---|---|
| Target context sai | Quy trình dừng trước lệnh thay đổi |
| Thiếu approval | Không thể thực thi bước được bảo vệ |
| Principal có quyền rộng hơn dự kiến | Policy review phát hiện hoặc giới hạn hành động |
| Credential hết hạn giữa chừng | Quy trình dừng an toàn và không để trạng thái dở dang không rõ |
| Artifact digest không khớp | Deployment bị từ chối |
| SLI vượt stop threshold | Rollout/batch dừng theo hướng dẫn |
| Dependency đang có incident | Có nhánh hoãn hoặc quyết định ngoại lệ rõ ràng |
| Một bước thất bại sau khi đã ghi dữ liệu | Xác định retry, compensation hoặc recovery |
| Phạm vi thực tế rộng hơn dự kiến | Guardrail ngăn mở rộng và phát cảnh báo |
| Người phê duyệt không sẵn sàng | Quy trình có escalation hoặc hoãn an toàn |
| Change window kết thúc | Dừng ở checkpoint an toàn hoặc chuyển người phụ trách |
| Automation retry | Không tạo duplicate side effect |

Diễn tập nên dùng target và dữ liệu thử tương đương, kiểm tra quyền bằng principal thực tế và xác nhận lệnh có tác động chỉ chạy trên phạm vi dự kiến. Với thao tác phá hủy hoặc thay đổi không thể đảo ngược, dùng dry-run, sandbox hoặc bản sao cô lập trước.

## Bằng chứng cần có trong Operational Readiness Review

Người rà soát nên xác minh:

- SOP/runbook có mục đích, trigger và trạng thái cuối mong muốn.
- Preconditions phân biệt MUST, SHOULD, informational và stop conditions.
- Cách xác minh environment, target, artifact, config và dependency được ghi rõ.
- Required access chỉ ra principal, action, resource, environment, approval và expiry.
- Quyền của người thao tác và automation được phân biệt.
- JIT/break-glass có điều kiện sử dụng, audit và hậu kiểm.
- Impact scope bao gồm service, region, tenant, dữ liệu, dependency và người dùng.
- Blast radius, batch size, concurrency, traffic percentage và thời gian được giới hạn.
- Guardrails và stop criteria có metric, threshold, cửa sổ và hành động tiếp theo.
- Dependency và thứ tự thực hiện được mô tả; có checkpoint và điểm không thể quay lại.
- Rollback, compensation hoặc recovery path phù hợp với loại thay đổi.
- Ngoại lệ có approver, thời hạn, biện pháp bù trừ và evidence.
- Kết quả diễn tập bao gồm target sai, thiếu quyền, lỗi giữa chừng và stop condition.
- Execution evidence có thể truy vết mà không lộ secret.
- Owner, reviewer và lịch rà soát quy trình được xác định.

Nếu người trực không thể xác nhận mình đang thao tác trên target nào, không biết automation dùng principal gì, hoặc không xác định được blast radius khi có lỗi, quy trình chưa đủ an toàn để bàn giao. ORR cần ghi rõ khoảng trống, tác động và điều kiện phải hoàn tất trước khi production readiness được chấp nhận.

## Những sai lầm thường gặp

- **Precondition mơ hồ:** “kiểm tra hệ thống khỏe” nhưng không có metric, nguồn và ngưỡng.
- **Không xác minh target:** thao tác chạy trên context hoặc namespace khác.
- **Ghi quyền bằng chức danh:** không biết principal có action nào trên resource nào.
- **Dùng tài khoản admin dùng chung:** audit không rõ người thực hiện và blast radius quá lớn.
- **Bỏ qua quyền automation:** người bấm nút có quyền thấp nhưng pipeline có quyền toàn hệ thống.
- **Không nêu dependency:** thay đổi một thành phần gây ảnh hưởng dây chuyền.
- **Phạm vi chỉ mô tả tài nguyên trực tiếp:** bỏ qua tenant, traffic, dữ liệu và downstream impact.
- **Không có stop condition:** người trực tiếp tục dù SLI hoặc capacity đã vượt giới hạn.
- **Rollback không thực tế:** ghi “revert” dù dữ liệu hoặc schema đã thay đổi không thể đảo ngược.
- **Ngoại lệ không có thời hạn:** quyền hoặc điều kiện tạm thời trở thành vĩnh viễn.
- **Không lưu evidence:** không thể biết ai đã làm gì, trên target nào và kết quả ra sao.
- **Không kiểm thử negative path:** chỉ diễn tập trường hợp thành công, bỏ qua thiếu quyền hoặc sai target.

## Duy trì và cải tiến quy trình sau khi go-live

Service owner chịu trách nhiệm về mục tiêu và impact của thao tác; procedure owner duy trì preconditions, quyền, phạm vi và runbook; IAM/security team xác nhận policy, JIT và audit; platform/database/network owner xác nhận dependency và guardrails; SRE/operations điều phối diễn tập, theo dõi thực thi và phản hồi từ người trực.

Rà soát quy trình khi đổi kiến trúc, thêm region hoặc tenant, thay principal, đổi pipeline, thay SLO, thay database schema, đổi dependency hoặc điều chỉnh blast radius. Sau mỗi lần thực thi và incident, so sánh phạm vi dự kiến với thực tế, xem precondition nào không phát hiện rủi ro, quyền nào quá rộng và stop condition có kích hoạt đúng lúc không.

Định kỳ thử lại các nhánh bị từ chối: sai target, thiếu approval, credential hết hạn, vượt guardrail và mất dependency. Cập nhật version của SOP, ghi owner/reviewer và giữ lịch sử thay đổi. Quy trình chỉ nên được coi là sẵn sàng khi một người trực đủ năng lực có thể đọc, xác minh điều kiện, hiểu quyền và phạm vi, thực hiện trong guardrails và biết cách dừng hoặc phục hồi.

Viết điều kiện đầu vào, quyền cần có và phạm vi tác động giúp biến một danh sách lệnh thành quy trình có thể kiểm soát. Khi preconditions kiểm chứng được, quyền gắn với principal và tài nguyên cụ thể, blast radius được giới hạn, stop conditions rõ ràng và evidence được lưu, tổ chức có cơ sở để đánh giá mức sẵn sàng vận hành trong Operational Readiness Review.
