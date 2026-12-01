# Xác minh artifact, cấu hình và dữ liệu sau quay lui

Quay lui (rollback) chỉ hoàn tất khi dịch vụ đã trở lại một trạng thái có thể vận hành an toàn. Việc pipeline triển khai phiên bản cũ thành công hoặc lệnh chuyển traffic kết thúc chưa chứng minh điều đó. Nhóm cần xác minh đúng artifact đang chạy, cấu hình hiệu lực phù hợp với phiên bản đó, dữ liệu vẫn nhất quán và các hành trình nghiệp vụ quan trọng hoạt động bình thường.

Rollback có thể đưa binary hoặc traffic về phiên bản trước, nhưng không tự động đảo ngược migration, giao dịch đã commit, message đã phát, cache đã ghi hay side effect ở hệ thống bên ngoài. Nếu phiên bản mới đã thay đổi dữ liệu theo format mà phiên bản cũ không hiểu, đưa ứng dụng cũ trở lại có thể làm tình hình nghiêm trọng hơn. Vì vậy, xác minh sau quay lui phải bao gồm cả trạng thái ứng dụng và trạng thái dữ liệu, với bằng chứng từ runtime và nghiệp vụ.

Trong Operational Readiness, quy trình này giúp người trực biết rollback đã đạt mục tiêu nào, còn giới hạn nào và khi nào được phép mở lại traffic hoặc đóng incident. Bài thuộc module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, liên kết phát hành và quay lui với artifact integrity, configuration management, data consistency, SLI/SLO, runbook và bàn giao vận hành.

## Rollback thực sự có nghĩa gì?

Rollback là đưa một hoặc nhiều phần của hệ thống về trạng thái phát hành trước đó hoặc một trạng thái đã được xác nhận an toàn. Tùy kiến trúc, rollback có thể chỉ chuyển traffic, thay artifact, khôi phục cấu hình, đảo một thay đổi dữ liệu hoặc phục hồi từ backup. Các hành động này có phạm vi và rủi ro khác nhau.

| Loại hành động | Thay đổi gì? | Điều cần xác minh |
|---|---|---|
| Traffic rollback | Định tuyến request từ phiên bản mới về phiên bản ổn định | Router, load balancer, ingress, DNS hoặc service selector thực sự trỏ đến backend mong muốn |
| Application rollback | Triển khai lại artifact của phiên bản trước | Mọi replica, worker, scheduler và job chạy đúng artifact đã phê duyệt |
| Configuration rollback | Khôi phục cấu hình hoặc feature flag trước thay đổi | Giá trị hiệu lực, secret reference, policy và cấu hình từ nguồn ngoài đã trở về trạng thái tương thích |
| Data rollback | Đưa dữ liệu về điểm trước đó hoặc chuyển đổi ngược | Mất dữ liệu, transaction đã commit, consistency giữa các hệ thống và phê duyệt nghiệp vụ |
| Infrastructure rollback | Khôi phục manifest, topology, network hoặc tài nguyên nền tảng | Hạ tầng, quyền, route, storage và dependency đáp ứng trạng thái mong muốn |
| Forward recovery | Giữ dữ liệu hiện tại và triển khai bản sửa để đưa hệ thống về trạng thái hợp lệ | Bản sửa tương thích, dữ liệu được đối soát và hành trình nghiệp vụ phục hồi |

Một lần rollback có thể kết hợp nhiều loại hành động, nhưng không nên gộp chúng thành một trạng thái “success” duy nhất. Ví dụ, traffic đã chuyển về phiên bản cũ trong khi database vẫn ở schema mới. Đây có thể là kết quả đúng nếu schema mới tương thích ngược; cũng có thể là trạng thái lỗi nếu phiên bản cũ không đọc được dữ liệu mới.

### Xác định trạng thái mục tiêu trước khi kiểm tra

Trước khi xác minh, cần biết rollback được thực hiện để đạt trạng thái nào:

- Release/version nào được coi là phiên bản ổn định cuối cùng?
- Artifact digest nào, không chỉ tag hoặc số phiên bản, phải đang chạy?
- Cấu hình, feature flag và secret reference nào tương ứng với release đó?
- Schema và dữ liệu được phép giữ ở phiên bản nào?
- Những worker, consumer, scheduler và client nào phải cùng tương thích?
- Traffic được mở lại toàn bộ hay chỉ một phần?
- SLI/SLO, business invariant và thời gian quan sát nào phải đạt trước khi đóng incident?

Không dùng “quay về bản trước” như mô tả trạng thái mục tiêu. Hãy ghi release ID, artifact digest, config revision, schema/migration state và phạm vi traffic cụ thể. Nếu không có trạng thái mục tiêu đã xác định, nhóm không thể chứng minh rollback đã hoàn tất.

## Xác minh artifact sau rollback

Artifact là đơn vị triển khai thực tế, chẳng hạn container image, package, binary, chart hoặc bundle. Một số version string giống nhau không bảo đảm nội dung giống nhau nếu registry cho phép ghi đè tag hoặc pipeline build lại artifact.

### Xác minh định danh artifact

Thu thập định danh từ release đã được phê duyệt và so sánh với từng instance đang chạy. Ưu tiên digest bất biến (ví dụ SHA-256 của image manifest) và metadata build có thể truy vết. Ghi nhận:

- Release ID, commit hoặc source revision.
- Artifact name và immutable digest.
- Build/run ID và thời điểm tạo artifact.
- Phiên bản runtime, base image và dependency quan trọng.
- Chữ ký artifact và kết quả xác minh chữ ký nếu tổ chức áp dụng.
- Provenance/attestation và SBOM tương ứng nếu pipeline cung cấp.
- Nguồn registry/repository và môi trường triển khai.

Không xác minh chỉ bằng tag như `stable`, `latest` hoặc `previous`. Tag có thể được di chuyển sang nội dung khác. Nếu quy trình dùng tag, cần đối chiếu digest mà runtime thực sự pull với digest đã lưu trong release record.

### Xác minh mọi workload, không chỉ Deployment chính

Một dịch vụ có thể gồm API, worker, scheduler, migration job, sidecar và consumer. Sau rollback, API có thể đã về phiên bản cũ trong khi worker vẫn chạy bản mới hoặc một job một lần vẫn tiếp tục thực thi. Hãy lập danh sách workload thuộc phạm vi và kiểm tra từng loại:

- Deployment/ReplicaSet hoặc workload tương đương.
- StatefulSet, DaemonSet và các instance đặc thù.
- Worker, consumer group và scheduler.
- CronJob/job đang chạy hoặc job đã được tạo bởi release mới.
- Sidecar, init container, agent và image của proxy nếu thay đổi có liên quan.
- Function, task hoặc service chạy ngoài cluster nhưng cùng tham gia hành trình.

Kiểm tra desired state lẫn actual state. Manifest mong muốn có thể đã về phiên bản cũ nhưng một Pod chưa được thay thế; ngược lại, Pod có thể chạy đúng image nhưng Deployment controller vẫn đang ở trạng thái rollout chưa hoàn tất.

### Xác minh chữ ký, nguồn gốc và tính toàn vẹn

Nếu tổ chức yêu cầu image signing hoặc artifact attestation, xác minh chữ ký và provenance của đúng digest đang chạy. Kiểm tra artifact đến từ pipeline/repository tin cậy, được build theo quy trình được phê duyệt và không bị thay thế ngoài luồng. Nếu artifact cũ đã bị thu hồi do lỗ hổng bảo mật, không đưa nó trở lại chỉ vì nó từng là phiên bản ổn định; cần đánh giá bảo mật và chọn phương án forward fix hoặc một bản phát hành an toàn khác.

SBOM và thông tin dependency giúp biết artifact cũ chứa thành phần nào. Tuy nhiên, SBOM không tự chứng minh artifact không có lỗ hổng hoặc đã được phê duyệt; nó là một phần bằng chứng cần kết hợp với policy và kết quả scanning.

### Kiểm tra trạng thái rollout và instance cũ còn sót

Với Kubernetes, các lệnh chỉ đọc có thể hỗ trợ kiểm tra trạng thái rollout và image khai báo:

```bash
kubectl rollout status deployment/orders-api -n production
kubectl get deployment orders-api -n production -o wide
kubectl get pods -n production -l app=orders-api -o wide
kubectl get pods -n production -l app=orders-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.containers[*].image}{"\n"}{end}'
```

Các lệnh trên minh họa cách kiểm tra trạng thái và image được khai báo. Để xác minh nội dung thực sự đã chạy, cần xem `imageID` của container và đối chiếu digest; tên image/tag trong Pod spec chưa đủ. Cú pháp và quyền truy cập phụ thuộc cluster, namespace và phiên bản kubectl.

Với nền tảng khác, dùng công cụ quản lý tương ứng để lấy runtime image digest, package version hoặc deployment revision. Tránh đưa token, credential hoặc output chứa secret vào incident report.

## Xác minh cấu hình sau rollback

Artifact đúng vẫn có thể hoạt động sai nếu cấu hình không tương thích. Rollback thường cần khôi phục một tập cấu hình nhất quán với artifact, nhưng không phải mọi cấu hình đều nên quay về giá trị cũ. Ví dụ, một secret đã được rotate vì lý do bảo mật có thể phải tiếp tục dùng phiên bản mới; khôi phục secret cũ có thể làm lộ credential hoặc khiến xác thực thất bại.

### Phân biệt cấu hình khai báo và cấu hình hiệu lực

Một giá trị cấu hình có thể đến từ nhiều nơi: manifest, Helm values, environment variables, ConfigMap, Secret, external config service, feature flag platform, cloud parameter store hoặc default trong code. Cần xác định nguồn có thẩm quyền và thứ tự ưu tiên.

Sau rollback, kiểm tra:

- Config revision hoặc version của release mục tiêu.
- Giá trị hiệu lực của các tham số quan trọng, không chỉ file cấu hình trong repository.
- Reference đến Secret/Key Vault/parameter version và quyền đọc.
- Feature flags, rollout rules, targeting và trạng thái kill switch.
- Timeout, retry, connection pool, concurrency, rate limit và endpoint dependency.
- Database URL/schema expectation, broker topic, cache namespace và API endpoint.
- Network policy, ingress, service mesh, TLS policy và certificate reference nếu có thay đổi.
- Cấu hình theo region/tenant hoặc môi trường có thể bị cập nhật độc lập.

Nếu ứng dụng có endpoint hoặc công cụ hiển thị effective configuration, dùng nó theo quyền được phê duyệt. Không xuất toàn bộ cấu hình ra log vì có thể chứa secret. So sánh bằng hash, version, tên key và giá trị đã làm sạch; với secret, xác minh reference/version và khả năng xác thực thay vì đọc hoặc sao chép giá trị bí mật.

### Feature flag và trạng thái rollout

Feature flag có thể tồn tại độc lập với artifact. Rollback binary không tự tắt flag đã bật trong hệ thống quản lý từ xa. Một phiên bản cũ có thể không hiểu flag mới hoặc xử lý giá trị mặc định khác.

Xác minh:

- Flag nào được bật/tắt cho từng cohort hoặc tenant.
- Có rule targeting hoặc percentage rollout còn hiệu lực không.
- Flag có được đọc từ cache và có độ trễ đồng bộ không.
- Kill switch có hoạt động và có người sở hữu không.
- Flag mới có cần được đặt về trạng thái tương thích với artifact cũ không.

Không tắt tất cả feature flag theo phản xạ. Chỉ thay đổi flag liên quan đến nguyên nhân sự cố hoặc hợp đồng phiên bản, và ghi lại ai quyết định cùng thời điểm thay đổi.

### Secret, key và certificate

Secret rotation có thể diễn ra độc lập với release. Trước khi rollback secret reference, kiểm tra key/certificate cũ còn hiệu lực và chưa bị thu hồi. Nếu secret mới được phát hành để ứng phó lộ lọt, tiếp tục dùng secret mới và xác minh phiên bản ứng dụng cũ có hỗ trợ nó.

Không lưu giá trị secret vào diff, screenshot hoặc báo cáo. Bằng chứng phù hợp có thể là secret version ID, trạng thái mount, kết quả handshake hoặc một phép kiểm tra xác thực không tiết lộ credential. Với certificate, xác minh chain, hostname, thời hạn, trust store và khả năng reload của process.

### Config drift và nguồn cập nhật bên ngoài

Một controller hoặc external config service có thể tự đồng bộ giá trị mới trở lại sau khi rollback. Ví dụ, GitOps controller tiếp tục áp dụng commit mới, autoscaler hoặc policy controller cập nhật tài nguyên, feature flag service giữ rule mới. Cần xác định nguồn điều khiển và cập nhật desired state đúng cách; chỉnh trực tiếp runtime có thể chỉ có tác dụng tạm thời.

Sau khi rollback, so sánh desired state với actual state và kiểm tra drift. Đảm bảo pipeline hoặc controller không tự triển khai lại release vừa bị rollback. Nếu cần pause reconciliation, phải thực hiện theo quy trình của nền tảng, ghi owner và điều kiện bật lại.

## Xác minh dữ liệu sau rollback

Đây thường là phần rủi ro cao nhất. Binary cũ có thể được triển khai lại trong vài phút, trong khi dữ liệu do phiên bản mới ghi đã tồn tại và có thể không tương thích. Rollback ứng dụng không tự động đảo transaction, schema migration, message, file hoặc side effect đã phát sinh.

### Xác định data state trước khi thay đổi

Trước khi chọn phương án xử lý, thu thập:

- Migration/schema version hiện tại và lịch sử migration đã áp dụng.
- Các cột, bảng, index, constraint, enum và kiểu dữ liệu được phiên bản mới sử dụng.
- Những dữ liệu mới đã được tạo hoặc cập nhật kể từ khi rollout bắt đầu.
- Số transaction đã commit, transaction đang chạy và request có kết quả chưa rõ.
- Event đã publish, message đã ack, consumer offset và backlog.
- Cache, search index, materialized view, object storage và dữ liệu dẫn xuất.
- Các thay đổi bên ngoài như thanh toán, email, webhook hoặc thao tác đối tác.
- Backup, snapshot, transaction log và recovery point còn khả dụng.

Nếu có nguy cơ dữ liệu tiếp tục bị ghi sai, tạm dừng writer, consumer hoặc luồng có side effect theo runbook. Không xóa dữ liệu hoặc chạy down migration trước khi biết chính xác trạng thái và có kế hoạch bảo toàn bằng chứng.

### Phân biệt schema rollback và application rollback

Schema thường cần tiến hóa theo chiến lược expand-contract. Migration additive như thêm cột nullable hoặc bảng mới thường có thể giữ lại khi rollback binary, miễn phiên bản cũ không bị ảnh hưởng. Migration destructive như drop cột, đổi kiểu không tương thích hoặc đổi semantics có thể làm phiên bản cũ không thể hoạt động.

| Trạng thái schema | Hướng xử lý thường cân nhắc | Điều phải xác minh |
|---|---|---|
| Schema chỉ được expand theo hướng additive | Giữ schema mới và rollback application nếu phiên bản cũ tương thích | Cột/field mới không làm hỏng insert, query, ORM, trigger hoặc constraint của app cũ |
| Backfill đã chạy một phần | Có thể giữ dữ liệu mới, tiếp tục hoặc dừng backfill theo trạng thái | Backfill idempotent, dữ liệu cũ/mới không lệch và app cũ đọc được dữ liệu hiện tại |
| Phiên bản mới dual-write | Xác định nguồn chuẩn và trạng thái hai bản ghi | Partial failure, mismatch, retry và reconciliation |
| Migration destructive đã áp dụng | Không mặc định chạy down migration; đánh giá forward fix hoặc restore có kiểm soát | Dữ liệu đã mất, chuyển đổi ngược, backup, transaction phát sinh sau migration |
| Dữ liệu mới dùng enum/format app cũ không hiểu | Có thể cần chuyển đổi dữ liệu hoặc triển khai adapter/forward fix | Phạm vi bản ghi, semantics, message và consumer còn tồn tại |
| Database được restore về điểm cũ | Xác minh mất dữ liệu và đồng bộ các hệ thống liên quan | RPO, transaction đã xác nhận với người dùng, event/object/queue và reconciliation |

Không chạy migration down chỉ vì tên migration có hàm `down`. Một down migration có thể xóa cột hoặc dữ liệu mới, không thể khôi phục những giá trị đã bị chuyển đổi mất mát và có thể gây lỗi cho các instance còn chạy phiên bản mới. Nếu schema additive và tương thích, giữ schema thường an toàn hơn việc đảo ngược vội vàng.

### Xác minh tính toàn vẹn dữ liệu

Sau rollback, chọn các kiểm tra phù hợp với nghiệp vụ và loại dữ liệu:

- Số lượng bản ghi trước/sau theo bảng, tenant, partition hoặc khoảng thời gian.
- Null count, duplicate key, orphan record và vi phạm constraint.
- Tổng số lượng/tổng giá trị nghiệp vụ, ví dụ tổng đơn hàng hoặc tổng giao dịch theo kỳ.
- Quan hệ giữa bản ghi cha-con và trạng thái vòng đời.
- Sequence, ID generator, version number và optimistic lock.
- Timestamp, timezone, ordering và trạng thái migration.
- Các bản ghi mới do release vừa rollback tạo ra có thể được phiên bản cũ đọc đúng không.
- Các invariant như “một yêu cầu chỉ tạo một giao dịch” hoặc “mỗi event có một kết quả cuối cùng”.

Không chỉ so sánh row count. Một tập dữ liệu có thể giữ nguyên số lượng nhưng giá trị hoặc quan hệ đã sai. Dùng truy vấn kiểm tra có chủ sở hữu nghiệp vụ xác nhận và đối chiếu với baseline đáng tin cậy.

### Xác minh event, queue và consumer

Rollback worker hoặc producer cần kiểm tra message schema, event đã phát và consumer offset. Một message mới có thể còn nằm trong queue, retry topic hoặc DLQ sau khi producer/consumer được quay về phiên bản cũ. Nếu consumer cũ không hiểu message mới, backlog có thể tiếp tục thất bại dù API đã ổn định.

Kiểm tra:

- Producer version và schema version đã phát trong cửa sổ release.
- Consumer group, offset, lag và message age.
- Message đã ack trước khi kết quả được commit hay chưa.
- DLQ và retry queue có chứa payload mới không tương thích không.
- Có thể replay bằng consumer cũ, cần adapter hay phải chuyển đổi message.
- Event có thể bị phát lại hoặc xử lý trùng không; idempotency/deduplication còn hiệu lực không.

Không purge queue để làm sạch lỗi nếu chưa xác định message nào có thể mất. Nếu cần quarantine message không tương thích, giữ bằng chứng và quy trình replay/transform có kiểm soát.

### Xác minh cache, search index và object storage

Cache có thể giữ object được ghi bởi phiên bản mới; phiên bản cũ có thể không giải mã được hoặc diễn giải sai. Có thể cần invalidate namespace/version mới hoặc dùng reader tương thích, nhưng xóa cache hàng loạt có thể gây cache stampede. Lập kế hoạch warm-up và giới hạn tải.

Search index và materialized view có thể chứa schema mới. Xác định có thể rebuild từ database chuẩn hay cần chuyển đổi mapping. Với object storage, kiểm tra format, metadata, versioning và file mới được ghi. Không xóa object chỉ vì chúng được tạo trong release mới; chúng có thể là dữ liệu hợp lệ mà phiên bản cũ vẫn cần.

### Side effect bên ngoài và giao dịch chưa rõ kết quả

Rollback không thể thu hồi một khoản thanh toán đã thực hiện, email đã gửi hoặc webhook đã được đối tác nhận. Nếu request timeout ở caller, cần xác minh kết quả ở hệ thống có thẩm quyền trước khi thử lại. Dùng idempotency key, transaction reference, outbox/inbox và quy trình compensation theo nghiệp vụ.

Khi có giao dịch không rõ trạng thái, đưa vào reconciliation queue hoặc quy trình điều tra; không tự động tạo lại lệnh chỉ vì phiên bản cũ không thấy bản ghi. Việc bù trừ (compensation) cần được phê duyệt và có audit, vì nó có thể tạo giao dịch mới thay vì xóa lịch sử cũ.

## Chọn giữa giữ dữ liệu, chuyển đổi và phục hồi từ backup

Sau khi xác định trạng thái, có ba hướng xử lý thường gặp. Lựa chọn phụ thuộc khả năng tương thích và tác động nghiệp vụ.

### Giữ dữ liệu và rollback binary

Phù hợp khi schema/data mới vẫn tương thích với phiên bản cũ. Ví dụ, schema chỉ được expand, cột cũ vẫn tồn tại và dữ liệu mới không vi phạm giả định của app cũ. Đây thường là cách ít mất dữ liệu nhất.

Trước khi chọn, chứng minh app cũ có thể đọc và ghi dữ liệu hiện tại, worker cũ xử lý được message đang tồn tại, và không có feature flag hoặc config mới khiến hành vi sai. Nếu cần, giữ schema mới nhưng tắt tính năng mới.

### Chuyển đổi ngược hoặc forward recovery

Chuyển đổi ngược phù hợp khi có phép biến đổi dữ liệu xác định, không mất thông tin và đã được kiểm thử. Nếu dữ liệu mới không thể biểu diễn bằng schema cũ, có thể cần forward fix: triển khai phiên bản sửa để hiểu cả hai dạng, chuyển đổi dữ liệu sang trạng thái chuẩn và tiếp tục vận hành.

Forward recovery thường an toàn hơn khi dữ liệu mới đã được người dùng hoặc hệ thống bên ngoài sử dụng. Tuy nhiên, nó cần artifact mới, kiểm thử tương thích và quyết định release riêng. Không gọi một bản sửa tiến lên là rollback; ghi đúng hành động để incident timeline và audit không bị nhầm.

### Restore dữ liệu từ backup hoặc point-in-time recovery

Chỉ chọn khi có lý do rõ ràng rằng dữ liệu hiện tại bị hỏng hoặc không thể sử dụng an toàn. Restore có thể làm mất giao dịch đã commit sau recovery point, tạo lệch với message, object, payment provider và các hệ thống downstream. Trước khi thực hiện, xác định RPO thực tế, phạm vi mất dữ liệu, người phê duyệt nghiệp vụ và kế hoạch replay/reconciliation.

Restore production database là hành động có tác động lớn. Cần theo runbook, change/incident authority, bảo toàn bằng chứng và xác minh bản backup có thể khôi phục. Không restore chỉ để đưa schema về phiên bản cũ nếu có thể giữ schema tương thích hoặc thực hiện forward fix an toàn hơn.

## Trình tự xác minh sau rollback

Quy trình sau đây giả định rollback đã được quyết định và thực hiện. Các bước có thể được điều chỉnh theo nền tảng, nhưng cần giữ nguyên logic: xác minh runtime và cấu hình, bảo vệ dữ liệu, rồi mở lại traffic có kiểm soát.

```mermaid
flowchart TD
    A[Rollback action hoàn tất] --> B[Đối chiếu release ID và artifact digest]
    B --> C[Kiểm tra mọi API, worker, job và instance]
    C --> D[Đối chiếu config revision, secret reference và feature flags]
    D --> E[Đánh giá schema, migration và dữ liệu phát sinh]
    E --> F[Kiểm tra queue, cache, index và side effect]
    F --> G[Chạy integrity check và smoke test nghiệp vụ]
    G --> H{Guardrail và invariant đạt?}
    H -- Có --> I[Mở traffic theo từng bước]
    H -- Không --> J[Giữ giới hạn traffic, điều tra hoặc forward recovery]
    I --> K[Theo dõi SLI/SLO và đối soát sau rollback]
    J --> K
    K --> L[Ghi bằng chứng, finding và quyết định đóng incident]
```

### Bước 1: Bảo đảm trạng thái được kiểm soát

Nếu incident còn diễn biến, giữ traffic ở mức an toàn, dừng rollout và ngăn pipeline tự triển khai lại phiên bản lỗi. Tạm dừng các writer, consumer hoặc job có nguy cơ tạo thêm dữ liệu không tương thích theo runbook. Không tắt mọi thành phần một cách tùy tiện; xác định đúng luồng có thể gây tác động.

Ghi incident ID, thời điểm, release trước/sau, người ra quyết định, lệnh hoặc hành động đã thực hiện và phạm vi traffic. Bảo toàn log, trace, deployment event và trạng thái dữ liệu cần điều tra.

### Bước 2: Xác minh artifact và toàn bộ workload

Đối chiếu digest runtime với release record. Kiểm tra API, worker, scheduler, migration job, sidecar và các workload liên quan. Xác nhận không còn instance mới hoặc job cũ chạy ngoài dự kiến. Kiểm tra readiness, restart count và rollout controller đã ổn định.

Nếu có workload không thể rollback cùng lúc, ghi rõ phiên bản còn chạy, lý do, tương thích và owner. Không đánh dấu hoàn tất nếu chỉ API chính đã về phiên bản cũ nhưng worker đang ghi dữ liệu theo format mới.

### Bước 3: Xác minh cấu hình hiệu lực

Đối chiếu config revision với release mục tiêu. Kiểm tra endpoint dependency, database schema expectation, feature flags, timeout/retry, connection pool, TLS và secret reference. Xác nhận external controller không tự áp lại cấu hình hoặc artifact vừa bị rollback.

Với thay đổi secret/certificate do security incident, ưu tiên trạng thái bảo mật hiện hành đã được phê duyệt. Không khôi phục một credential đã bị thu hồi chỉ để giống cấu hình release cũ.

### Bước 4: Đánh giá và xác minh dữ liệu

Kiểm tra migration history, dữ liệu do phiên bản mới ghi, transaction chưa rõ kết quả, backfill, dual-write và các invariant. Quyết định giữ schema, chuyển đổi, forward fix hoặc restore backup theo evidence và thẩm quyền. Nếu dữ liệu chưa được xác minh, giữ giới hạn traffic hoặc chức năng có side effect.

Kiểm tra queue, cache, index, object storage và downstream. Đảm bảo consumer cũ hiểu message tồn tại và không phát lại side effect ngoài ý muốn. Nếu cần reconciliation, ghi số lượng và trạng thái bản ghi chờ xử lý.

### Bước 5: Chạy kiểm tra kỹ thuật và nghiệp vụ

Thực hiện smoke test từ đúng đường truy cập production, nhưng bắt đầu bằng phạm vi an toàn. Kiểm tra:

- Startup/readiness và kết nối dependency thiết yếu.
- Đọc/ghi dữ liệu theo schema hiện tại.
- Hành trình nghiệp vụ quan trọng và business invariant.
- Authentication, authorization và TLS.
- Worker, queue, scheduled job và consumer lag.
- Cache/index và kết quả đọc sau ghi.
- Idempotency, retry và xử lý request có kết quả chưa rõ.

Smoke test cần tránh tạo giao dịch thật không được phép. Dùng test tenant, synthetic transaction có thể đối soát hoặc cơ chế sandbox phù hợp. Nếu phải tạo giao dịch production, xác định người phê duyệt, cách đánh dấu và cách xử lý sau test.

### Bước 6: Mở traffic có kiểm soát

Chỉ tăng traffic khi artifact, config và data check đạt tiêu chí đã định. Có thể mở theo cohort, region hoặc tỷ lệ nhỏ rồi tăng dần. Theo dõi error rate, latency, availability, business success, retry, queue age, saturation và SLO. Nếu chỉ số xấu đi hoặc có mismatch dữ liệu, dừng mở rộng và quay lại trạng thái an toàn.

Không coi một vài request thành công là bằng chứng đầy đủ. Chọn thời gian quan sát dựa trên traffic, chu kỳ job và mức độ hiếm của lỗi. Một lỗi chỉ xuất hiện trong batch hàng ngày cần có kiểm thử riêng hoặc quan sát qua chu kỳ phù hợp.

### Bước 7: Đối soát và đóng incident

Đối chiếu giao dịch trong cửa sổ sự cố, message, payment reference, event và các bản ghi được chuyển đổi. Ghi các chênh lệch, bản ghi cần xử lý thủ công và owner. Cập nhật trạng thái release, migration, config revision, dashboard, runbook và action register.

Chỉ đóng incident khi tiêu chí dịch vụ phục hồi đạt, dữ liệu quan trọng được xác minh hoặc có kế hoạch xử lý tồn đọng được chấp nhận bởi người có thẩm quyền. Trạng thái “rollback complete” cần nêu phạm vi, ví dụ application rollback complete, data reconciliation pending; tránh báo cáo một trạng thái tổng quát che giấu việc còn mở.

## Guardrail và tiêu chí xác nhận sau rollback

Tiêu chí cần được xác định trước khi diễn tập hoặc release, không tùy chỉnh sau khi thấy kết quả. Có thể tổ chức thành bốn nhóm:

| Nhóm | Ví dụ tiêu chí | Bằng chứng |
|---|---|---|
| Artifact/runtime | Digest đúng; mọi workload trong phạm vi chạy version mục tiêu; rollout ổn định | Release manifest, runtime image ID, deployment status |
| Configuration | Config revision đúng; secret reference hợp lệ; flag và endpoint tương thích | Config version, effective config đã làm sạch, auth/TLS check |
| Data | Schema được phiên bản mục tiêu hỗ trợ; invariant đạt; không có mismatch ngoài ngưỡng | Migration ledger, integrity query, reconciliation report |
| Service behavior | Readiness, smoke test, SLI/SLO và business KPI đạt trong cửa sổ quan sát | Dashboard, synthetic test, trace và xác nhận nghiệp vụ |

Ngưỡng số cần được xác định theo SLO và baseline của dịch vụ. Không đặt một tỷ lệ lỗi hoặc thời gian quan sát chung cho mọi hệ thống. Nếu telemetry bị thiếu hoặc dữ liệu không thể kiểm tra, trạng thái phải là chưa đủ bằng chứng thay vì mặc định đạt.

### Ví dụ tiêu chí cho một API giao dịch

- Mọi API replica chạy đúng artifact digest đã chọn.
- Worker consumer đã về phiên bản tương thích; không còn job migration chưa được phê duyệt.
- Cấu hình database endpoint, connection pool và feature flag đúng revision.
- Schema hiện tại được phiên bản ứng dụng hỗ trợ; cột legacy còn tồn tại nếu app cũ cần.
- Không có transaction trùng theo idempotency key trong cửa sổ kiểm tra.
- Tổng giao dịch thành công, thất bại và pending đối soát với hệ thống nguồn.
- Queue age và DLQ không tăng bất thường; message mới được consumer xử lý.
- SLI availability/latency và business success trở về phạm vi đã phê duyệt.
- Không có side effect ngoài dự kiến từ smoke test hoặc worker còn sót.

Đây là ví dụ về loại tiêu chí, không phải giá trị ngưỡng mặc định. Owner nghiệp vụ và kỹ thuật cần xác định baseline, cửa sổ đo và phạm vi dữ liệu cho hệ thống thực tế.

## Runbook xác minh sau rollback

Runbook phải giúp người trực làm theo được khi áp lực cao, không phụ thuộc vào người đã viết release. Nội dung tối thiểu:

1. Điều kiện kích hoạt rollback và người có thẩm quyền quyết định.
2. Release ID, artifact digest và config revision mục tiêu.
3. Danh sách workload phải kiểm tra, bao gồm API, worker, job và dependency.
4. Nguồn dữ liệu để xác minh image digest và trạng thái rollout.
5. Nguồn cấu hình hiệu lực, feature flags và secret reference cần kiểm tra.
6. Migration/schema state và câu truy vấn integrity đã được review.
7. Queue, cache, index, object và downstream cần đối soát.
8. Smoke test an toàn và business validator.
9. Guardrail, cửa sổ quan sát, điều kiện mở traffic và điều kiện dừng.
10. Phương án xử lý data mismatch, transaction chưa rõ kết quả và restore nếu cần.
11. Người liên hệ database, security, platform, product và vendor.
12. Mẫu timeline, bằng chứng, trạng thái từng bước và cách đóng incident.

Runbook cần chỉ rõ lệnh nào chỉ đọc và lệnh nào làm thay đổi trạng thái. Lệnh destructive như drop/restore database, purge queue, xóa cache diện rộng hoặc chạy down migration phải có cảnh báo phạm vi, approval và bước xác minh trước khi thực hiện. Không để secret xuất hiện trong command history hoặc incident log.

## Quan sát sau rollback

Theo dõi ít nhất các tín hiệu sau, phân đoạn theo release version, workload và dependency khi phù hợp:

- Số instance theo artifact digest và config revision.
- Restart, readiness failure, rollout status và lỗi khởi động.
- Request rate, error rate, latency percentile và availability.
- Business success rate, duplicate transaction, pending/reconciliation count.
- Database error, query latency, connection pool, lock và replication lag.
- Migration/backfill status và dual-write mismatch.
- Queue depth, oldest message age, consumer lag, retry và DLQ.
- Cache hit/miss, deserialization error, invalidation và rebuild load.
- Authentication/TLS failure, token validation và secret access error.
- Dependency quota, circuit breaker, retry amplification và saturation.
- Log/trace completeness và alert delivery.

So sánh với baseline trước sự cố và release ổn định trước đó. Một chỉ số tổng thể có thể che lỗi chỉ xảy ra trên một tenant, region hoặc endpoint. Giữ dashboard có khả năng lọc theo version và cohort.

### Thời gian quan sát

Thời gian quan sát cần bao phủ loại hành vi bị ảnh hưởng. Với API có lưu lượng lớn, có thể dùng số lượng request và cửa sổ ngắn để đánh giá ban đầu. Với job định kỳ, reconciliation hoặc message có retention dài, cần kiểm tra chu kỳ tương ứng. Với lỗi hiếm, cần dùng kiểm thử bổ sung, đối soát dữ liệu hoặc synthetic scenario thay vì chờ vô hạn.

Định nghĩa rõ hai mốc: thời điểm được phép mở rộng traffic và thời điểm được phép đóng incident. Chúng có thể khác nhau nếu ứng dụng đã phục hồi nhưng vẫn còn data reconciliation hoặc action cần theo dõi.

## Báo cáo kết quả xác minh

Báo cáo cần giúp reviewer trả lời: đã quay lui thành phần nào, trạng thái thực tế là gì, dữ liệu có an toàn không và điều gì còn mở.

| Trường | Nội dung |
|---|---|
| Incident/rollback ID | Định danh sự cố và lần rollback |
| Service/release | Dịch vụ, release bị lỗi và release mục tiêu |
| Artifact | Digest, build ID và runtime workload đã xác minh |
| Configuration | Revision, feature flag và secret reference đã kiểm tra |
| Data state | Schema/migration version, transaction window, integrity và reconciliation |
| Other workloads | Worker, scheduler, consumer, job và sidecar |
| Traffic | Phạm vi traffic, cohort/region và thời điểm mở lại |
| Validation | Smoke test, business test, SLI/SLO và cửa sổ quan sát |
| Decision | Pass, pass with gaps, fail hoặc inconclusive |
| Open actions | Finding, owner, deadline và điều kiện đóng |
| Approvals | Người quyết định rollback, data action và mở traffic |

Không ghi `PASS` nếu chỉ artifact đã đúng nhưng data check chưa chạy. Có thể dùng kết quả theo từng miền, ví dụ `ARTIFACT=PASS`, `CONFIG=PASS`, `DATA=PENDING`, `SERVICE=LIMITED`; trạng thái tổng phải phản ánh giới hạn đó.

### Phân loại kết quả

| Kết quả | Ý nghĩa | Hành động |
|---|---|---|
| Pass | Artifact, config, data và service behavior trong phạm vi đã xác minh đạt tiêu chí | Mở traffic theo kế hoạch và hoàn tất ghi nhận |
| Pass with gaps | Dịch vụ hoạt động nhưng còn finding được chấp nhận có điều kiện | Giới hạn chức năng/traffic nếu cần, chỉ định owner và hạn xử lý |
| Fail | Artifact/config sai, dữ liệu không nhất quán hoặc hành trình trọng yếu không đạt | Giữ traffic ở trạng thái an toàn, escalation và thực hiện recovery/forward fix |
| Inconclusive | Thiếu telemetry, quyền hoặc dữ liệu để kết luận | Không mở rộng traffic; bổ sung bằng chứng và kiểm tra lại |

## Ví dụ: rollback sau migration additive và feature mới

Một release của Orders API thêm cột `display_name`, backfill dữ liệu và bật feature flag cho một phần tenant. Sau khi canary, nhóm phát hiện tỷ lệ lỗi tăng khi worker mới xử lý event. Release manager quyết định rollback application về phiên bản trước.

Trước khi rollback, nhóm xác nhận migration chỉ thêm cột nullable, cột legacy vẫn tồn tại và phiên bản cũ có thể bỏ qua cột mới. Họ tạm dừng producer phát event mới và giữ worker ở trạng thái drain. Traffic được đưa về API cũ.

Sau rollback, nhóm:

1. Đối chiếu digest của mọi API replica với release ổn định.
2. Kiểm tra worker, consumer và job; không để worker cũ nhận event schema mới cho đến khi xác minh khả năng đọc.
3. Đưa feature flag về trạng thái tương thích với phiên bản cũ, nhưng giữ secret đã rotate vì credential cũ đã bị thu hồi.
4. Kiểm tra migration ledger và xác nhận schema expand vẫn còn; không chạy down migration.
5. Đối soát số bản ghi có `display_name`, giá trị legacy và các bản ghi được cập nhật trong lúc backfill.
6. Kiểm tra queue, DLQ và event đã phát; chuyển message không tương thích vào luồng xử lý có kiểm soát.
7. Chạy smoke test tạo/tra cứu đơn hàng bằng test tenant, xác minh idempotency và tổng giao dịch.
8. Mở traffic theo cohort, theo dõi business success, error rate, queue age và database latency.

Kết quả có thể là application rollback hoàn tất trong khi data reconciliation còn mở. Nhóm chỉ đóng incident khi message được xử lý hoặc quarantine đúng, các giao dịch được đối soát và tiêu chí dịch vụ đạt. Cột mới có thể được giữ lại cho đến khi một release sau hoàn tất contract.

Ví dụ này cho thấy rollback không cần đưa mọi thành phần về trạng thái vật lý cũ. Điều cần đạt là một trạng thái tương thích, nhất quán và được kiểm soát, có bằng chứng cùng người chịu trách nhiệm.

## Mẫu checklist và hồ sơ xác minh

YAML sau minh họa cách ghi nhận kết quả sau rollback. Đây không phải schema bắt buộc của một công cụ cụ thể.

```yaml
rollback_verification:
  incident_id: "INC-0000"
  service: "orders-api"
  target_release: "2026.11.4"
  artifact:
    expected_digest: "sha256:approved-digest"
    verified_workloads:
      - "orders-api"
      - "orders-worker"
    runtime_digest_match: true
    signature_verified: true
  configuration:
    revision: "config-revision-reference"
    feature_flags_checked: true
    secret_references_valid: true
    effective_config_review: "passed"
  data:
    schema_version: "schema-expand-v13"
    migration_state_reviewed: true
    integrity_checks: "passed"
    reconciliation: "pending"
    destructive_restore_performed: false
  service_validation:
    smoke_test: "passed"
    business_validation: "passed"
    slo_observation: "in-progress"
  decision:
    status: "pass-with-gaps"
    traffic_scope: "limited-cohort"
    open_actions:
      - id: "ACT-001"
        owner: "data-platform-owner"
        due: "YYYY-MM-DD"
        exit_criteria: "Queue and transaction reconciliation complete"
```

Các ID, digest, version và kết quả trong ví dụ là chỗ thay thế. Hồ sơ thực tế phải dùng giá trị từ release record và bằng chứng đã xác minh. Không đưa secret value hoặc dữ liệu cá nhân vào file xác minh.

## Tích hợp vào Operational Readiness Review

ORR cần kiểm tra trước rằng tổ chức có thể xác minh rollback, không chỉ thực hiện lệnh rollback. Người đánh giá nên xem:

1. Có release record chứa artifact digest, build provenance và config revision của phiên bản ổn định không?
2. Có inventory đầy đủ API, worker, scheduler, consumer và job cần rollback không?
3. Cấu hình hiệu lực, feature flag, secret và certificate có thể được kiểm tra mà không lộ giá trị nhạy cảm không?
4. Có compatibility matrix cho app cũ với schema/data mới không?
5. Migration destructive và rollback boundary đã được xác định chưa?
6. Có truy vấn hoặc test kiểm tra data invariant, duplicate, orphan và transaction chưa rõ kết quả không?
7. Queue, cache, index, object và external side effect có phương án xác minh không?
8. Có runbook phân biệt traffic rollback, application rollback, data restore và forward recovery không?
9. Điều kiện mở lại traffic, cửa sổ quan sát và người phê duyệt có rõ không?
10. Có thể lưu bằng chứng theo từng miền artifact/config/data/service và quản lý finding còn mở không?

Bằng chứng có thể gồm release manifest, image digest, signature/provenance result, config revision, deployment status, migration ledger, integrity report, reconciliation result, queue/DLQ report, smoke test, dashboard SLI/SLO và incident timeline. Bằng chứng phải gắn với đúng release, môi trường, thời điểm và phạm vi.

Nếu nhóm chỉ có thể rollback binary nhưng không biết phiên bản cũ có đọc được dữ liệu hiện tại hay không, đây là khoảng trống readiness. Cần bổ sung compatibility test, restore exercise hoặc phương án forward recovery trước khi xem quy trình rollback là hoàn chỉnh.

## Checklist xác minh sau quay lui

- [ ] Đã ghi release mục tiêu, artifact digest, config revision và trạng thái dữ liệu mong muốn.
- [ ] Runtime digest của mọi workload khớp artifact đã phê duyệt.
- [ ] API, worker, scheduler, consumer, migration job và sidecar trong phạm vi đã được kiểm tra.
- [ ] Không còn rollout hoặc controller tự đưa phiên bản lỗi trở lại.
- [ ] Chữ ký/provenance đã được xác minh khi policy yêu cầu; artifact chưa bị thu hồi vì lý do bảo mật.
- [ ] Cấu hình hiệu lực và feature flags tương thích với artifact mục tiêu.
- [ ] Secret, key và certificate reference hợp lệ; không khôi phục credential đã bị thu hồi.
- [ ] Migration/schema state được kiểm tra; không chạy down migration destructive theo phản xạ.
- [ ] Dữ liệu mới, backfill, dual-write và transaction chưa rõ kết quả đã được đánh giá.
- [ ] Integrity check bao gồm invariant nghiệp vụ, duplicate, orphan và quan hệ dữ liệu.
- [ ] Queue, retry topic, DLQ, consumer offset, cache, search index và object storage đã được xử lý.
- [ ] Side effect bên ngoài được đối soát bằng reference có thẩm quyền và idempotency.
- [ ] Smoke test và business validation đạt trong phạm vi an toàn.
- [ ] SLI/SLO, retry, saturation và queue age được theo dõi theo release/workload.
- [ ] Traffic chỉ được mở rộng khi guardrail đạt và có người phê duyệt.
- [ ] Báo cáo nêu rõ phần đạt, phần pending, owner, deadline và điều kiện đóng incident.

Mục không áp dụng cần ghi lý do. Mục đạt cần có bằng chứng; `PENDING` không được chuyển thành `PASS` chỉ vì không có cảnh báo. Nếu còn data reconciliation hoặc consumer chưa tương thích, phải nêu rõ giới hạn traffic/chức năng và người chịu trách nhiệm.

## Những sai lầm thường gặp

- **Chỉ kiểm tra version string:** tag có thể trỏ đến artifact khác. Đối chiếu immutable digest và runtime image ID.
- **Chỉ rollback API:** worker, scheduler hoặc job mới vẫn có thể ghi dữ liệu. Kiểm tra toàn bộ workload thuộc hành trình.
- **Tin desired state là actual state:** Pod cũ hoặc controller có thể còn chạy. Kiểm tra runtime instance và trạng thái rollout.
- **Khôi phục toàn bộ cấu hình cũ:** secret có thể đã bị rotate hoặc policy bảo mật đã thay đổi. Xác minh theo từng nhóm cấu hình và giữ credential an toàn hiện hành.
- **Bỏ qua feature flag:** flag service độc lập với binary và có thể tiếp tục bật logic mới. Kiểm tra targeting và trạng thái hiệu lực.
- **Chạy down migration ngay sau application rollback:** có thể xóa dữ liệu mới hoặc làm hỏng instance còn chạy. Đánh giá schema compatibility và rollback boundary trước.
- **Cho rằng binary cũ đồng nghĩa dữ liệu cũ:** dữ liệu đã được ghi trong thời gian release mới vẫn còn. Kiểm tra invariant, message và side effect.
- **Chỉ kiểm tra row count:** bỏ sót giá trị sai, duplicate và quan hệ hỏng. Kiểm tra business invariant và reconciliation.
- **Purge queue/DLQ để hết lỗi:** có thể làm mất công việc hợp lệ. Quarantine, transform hoặc replay có kiểm soát.
- **Restore backup mà không tính giao dịch mới:** gây mất dữ liệu đã commit và lệch với hệ thống ngoài. Đánh giá RPO, replay và phê duyệt nghiệp vụ.
- **Mở 100% traffic ngay sau smoke test:** lỗi có thể chỉ xuất hiện ở tải hoặc chu kỳ job thực. Mở theo bước và theo dõi đủ phạm vi.
- **Báo rollback hoàn tất dù còn bước pending:** làm người nhận bàn giao hiểu sai trạng thái. Báo cáo riêng artifact, config, data và service behavior.
- **Không giữ bằng chứng:** khó xác định điều gì đã được xác minh và vì sao quyết định mở traffic. Lưu digest, revision, query result, timeline và approval.

Rollback đáng tin cậy kết thúc bằng một trạng thái có thể chứng minh: đúng artifact đang chạy, cấu hình hiệu lực tương thích, dữ liệu và các luồng phụ thuộc nhất quán, hành trình nghiệp vụ hoạt động và SLI/SLO trở về giới hạn chấp nhận. Khi mỗi miền có tiêu chí, bằng chứng và owner rõ ràng, nhóm có thể mở lại traffic có kiểm soát và bàn giao dịch vụ với hiểu biết chính xác về những gì đã phục hồi cũng như những việc còn phải hoàn tất.
# Xác minh artifact, cấu hình và dữ liệu sau quay lui

Quay lui một bản phát hành chỉ đưa dịch vụ trở lại trạng thái an toàn khi phiên bản đang chạy, cấu hình hiệu lực và dữ liệu mà phiên bản đó đọc/ghi vẫn tương thích với nhau. Việc deployment controller báo rollout thành công hoặc image tag đã đổi về phiên bản trước chưa đủ để kết luận rollback hoàn tất. Một pod có thể chạy sai image digest, một replica vẫn giữ cấu hình mới, một migration đã thay đổi schema không thể đảo ngược, hoặc queue còn chứa event do phiên bản lỗi phát ra. Nếu không kiểm tra các lớp này, lỗi có thể xuất hiện lại sau khi traffic được mở hoàn toàn.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, quy trình phát hành và quay lui cần gắn với bằng chứng về artifact, cấu hình, dữ liệu, sức khỏe runtime và kết quả nghiệp vụ. Bài học này hướng dẫn cách xác định rollback target đáng tin cậy, xác minh artifact thực sự được triển khai, đối chiếu cấu hình và secret, đánh giá trạng thái schema/dữ liệu, kiểm tra queue và side effect, rồi xác nhận dịch vụ đã phục hồi theo SLI/SLO. Mục tiêu là để người trực có thể chứng minh hệ thống sau rollback đang chạy đúng phiên bản, dùng đúng cấu hình, giữ được tính toàn vẹn dữ liệu và đáp ứng hành trình người dùng.

## 1. Rollback hoàn tất khi nào?

Rollback là quá trình đưa một hoặc nhiều thành phần về phiên bản hoặc trạng thái đã biết là an toàn sau khi phát hiện release mới gây lỗi hoặc rủi ro không chấp nhận được. Phạm vi rollback có thể gồm application artifact, configuration, infrastructure, schema/data, feature flag, worker, consumer và tích hợp bên ngoài.

Không nên đồng nhất các trạng thái sau:

1. **Rollback requested:** quyết định quay lui đã được đưa ra.
2. **Deployment reverted:** controller đã triển khai lại cấu hình deployment hoặc phiên bản mong muốn.
3. **Runtime converged:** mọi replica/worker liên quan đang chạy đúng artifact và cấu hình dự kiến.
4. **Compatibility verified:** phiên bản cũ tương thích với schema, dữ liệu, event, dependency và cấu hình hiện tại.
5. **Service recovered:** health check, traffic và hành trình nghiệp vụ quan trọng hoạt động trong ngưỡng chấp nhận.
6. **Operationally closed:** backlog, job, alert, incident record và quyền tạm thời đã được xử lý; bằng chứng và bàn giao đã hoàn tất.

Một rollback chỉ được xem là hoàn tất về mặt vận hành khi các điều kiện liên quan đã được kiểm tra và người có thẩm quyền chấp nhận kết quả. Có thể phải giữ một số chức năng ở chế độ degraded hoặc giới hạn traffic trong lúc xử lý dữ liệu và queue.

```mermaid
flowchart TD
    A[Quyết định rollback] --> B[Xác định target đã phê duyệt]
    B --> C[Deploy artifact và cấu hình tương thích]
    C --> D[Xác minh digest và runtime trên mọi replica]
    D --> E[Kiểm tra schema, dữ liệu, queue và side effect]
    E --> F[Smoke test / synthetic journey]
    F --> G[Theo dõi SLI/SLO và dependency]
    G --> H{Các điều kiện phục hồi đạt?}
    H -->|Không| I[Giữ giới hạn traffic, điều tra và recovery]
    I --> E
    H -->|Có| J[Mở rộng traffic có kiểm soát]
    J --> K[Đối soát, lưu evidence và bàn giao]
```

## 2. Chuẩn bị rollback target đáng tin cậy

Trước khi xác minh trạng thái sau rollback, phải biết chính xác target cần quay về. “Phiên bản trước” có thể không đủ rõ nếu có nhiều build, hotfix, image được tag lại hoặc cấu hình thay đổi độc lập với code.

### 2.1. Xác định danh tính artifact

Rollback target nên được định danh bằng metadata bất biến hoặc có thể xác minh, chẳng hạn:

- Repository/package/image name.
- Version hoặc release ID.
- Immutable digest/checksum, ví dụ SHA-256 hoặc OCI image digest.
- Source commit và build/run ID.
- Registry/repository location và platform/architecture nếu có.
- Build provenance, signer identity và chữ ký nếu pipeline hỗ trợ.
- SBOM hoặc liên kết đến SBOM của artifact.
- Kết quả test, security scan và approval gắn với đúng digest.

Tag như `stable`, `previous` hoặc `1.4.2` có thể hữu ích để tra cứu nhưng có thể bị thay đổi hoặc trỏ đến artifact khác nếu registry không khóa tag. Trước khi triển khai rollback, đối chiếu digest với release record hoặc manifest đã được phê duyệt. Không lấy image từ máy local hoặc registry không rõ nguồn chỉ vì tên tag giống target.

### 2.2. Kiểm tra provenance và tính toàn vẹn

Nếu tổ chức sử dụng chữ ký artifact hoặc provenance attestation, xác minh signer, subject digest, build workflow và policy. Chữ ký hợp lệ chứng minh artifact khớp với danh tính ký theo trust policy; nó không tự chứng minh ứng dụng tương thích với dữ liệu hiện tại.

Kiểm tra:

- Digest của artifact trong release record trùng digest được pull/deploy.
- Chữ ký/attestation hợp lệ theo policy và signer được tin cậy.
- Artifact được lấy từ registry/repository được phép.
- SBOM, vulnerability/license evidence và approval tương ứng đúng digest.
- Artifact không bị thay thế hoặc retag ngoài quy trình.
- Runtime đang chạy cùng digest với target, không chỉ cùng tag/version.

### 2.3. Kiểm tra tính khả dụng của target

Một target có thể đúng nhưng không còn deploy được nếu image đã bị garbage collect, package đã bị xóa, registry không truy cập được hoặc runtime base dependency đã thay đổi. Trước khi release production, cần giữ artifact đủ lâu theo rollback window và xác minh quyền truy cập của deployment identity.

### 2.4. Rollback manifest

Release record nên liên kết artifact với config revision, schema compatibility, feature flag state và dependency constraints. Ví dụ:

```yaml
rollback_target:
  release_id: checkout-2026.12.01.3
  artifact:
    image: registry.example.internal/checkout
    digest: sha256:approved-immutable-digest
    source_commit: 4f82a1c
    build_id: build-18421
    signature_reference: attestations/checkout-18421
  configuration:
    revision: checkout-prod-config-72
  compatibility:
    database_schema_min: 41
    database_schema_max: 44
    event_schema_versions:
      - 3
      - 4
  feature_flags:
    new_checkout_flow: false
  approved_by: release-owner
```

Đây là cấu trúc minh họa. Digest, revision, schema range và flag state phải lấy từ release manifest thực tế. Không suy ra target chỉ từ tên tag.

## 3. Xác minh artifact sau khi quay lui

Sau khi deployment controller báo hoàn tất, cần kiểm tra trạng thái mong muốn và trạng thái thực tế trên từng workload có phục vụ traffic hoặc xử lý dữ liệu.

### 3.1. Kiểm tra desired state và actual state

Đối chiếu:

- Deployment/StatefulSet/Job hoặc service definition đang tham chiếu target nào.
- Image digest thực tế trên từng container/pod.
- Replica count mong muốn, ready, available và terminating.
- Worker, scheduler, consumer và cron job có chạy artifact tương thích không.
- Init container, sidecar, plugin hoặc agent có phiên bản phụ thuộc cần đồng bộ không.
- Node/platform/architecture và runtime requirement có tương thích không.
- Không còn replica cũ hoặc mới ngoài dự kiến nhận traffic.

Không chỉ xem một pod mẫu nếu service có nhiều zone, region hoặc pool. Có thể dùng inventory/runtime API để đối chiếu toàn bộ replica; nếu lấy mẫu, cần có lý do và giới hạn rõ.

### 3.2. Ví dụ kiểm tra Kubernetes

Các lệnh sau minh họa cách quan sát. Thay namespace, deployment và tên container bằng giá trị của môi trường được phép:

```bash
kubectl -n production get deployment checkout -o wide
kubectl -n production get pods -l app=checkout -o wide
kubectl -n production get pods -l app=checkout \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'
```

`imageID` thường phản ánh image đã được runtime pull, có thể chứa digest. Đối chiếu digest này với manifest đã duyệt. Trường `image` trong pod spec có thể vẫn là tag; chỉ nhìn tag chưa chứng minh nội dung image thực tế.

Kiểm tra rollout và event:

```bash
kubectl -n production rollout status deployment/checkout
kubectl -n production describe deployment checkout
kubectl -n production get events --sort-by=.lastTimestamp
```

Các lệnh chỉ đọc trạng thái; output có thể chứa metadata nhạy cảm, nên lưu bằng chứng theo quyền truy cập và che thông tin không cần thiết.

### 3.3. Kiểm tra mixed version

Trong rolling deployment, một khoảng thời gian có thể tồn tại nhiều phiên bản. Điều đó chỉ an toàn nếu các phiên bản tương thích theo thiết kế. Sau rollback, cần xác định:

- Có replica nào còn chạy version bị lỗi không?
- Có worker nền hoặc consumer chưa được rollback không?
- Load balancer/service discovery còn gửi traffic đến endpoint cũ không?
- Pod cũ đang terminating có còn xử lý request hoặc message không?
- Có session hoặc sticky routing giữ người dùng trên phiên bản cũ không?

Nếu chưa thể loại bỏ toàn bộ phiên bản lỗi, phải biết chính xác phạm vi traffic và quyết định giới hạn hoặc drain. Không đánh dấu converged chỉ vì số replica ready đã đạt.

## 4. Xác minh cấu hình và secret sau rollback

Code cũ không nhất thiết hoạt động với cấu hình mới. Cấu hình có thể được thay đổi độc lập, refresh tại runtime hoặc lưu ở nguồn có thứ tự ưu tiên khác. Rollback artifact mà không kiểm tra config có thể khiến ứng dụng khởi động thất bại hoặc chạy với hành vi không mong muốn.

### 4.1. Đối chiếu config revision

Với từng tham số quan trọng, xác định:

- Giá trị/revision trước release và revision đang có hiệu lực.
- Nguồn cấu hình có thẩm quyền: manifest, ConfigMap, secret manager, config service, environment hoặc command-line argument.
- Thứ tự precedence giữa các nguồn.
- Tham số nào thay đổi theo release và tham số nào là cấu hình vận hành độc lập.
- Apply mode: runtime-dynamic, reload-required hay startup-only.
- Replica nào đã nhận revision và thời điểm áp dụng.
- Cấu hình hiện tại có nằm trong compatibility range của artifact rollback không.

Không tự động khôi phục toàn bộ cấu hình cũ nếu có thay đổi vận hành hợp lệ sau release, chẳng hạn credential đã rotate hoặc endpoint dependency đã chuyển. Chỉ đưa về revision đã biết là tương thích sau khi đánh giá từng key và phụ thuộc.

### 4.2. Kiểm tra environment và secret

Environment variable thường được process nhận lúc khởi chạy. Nếu đổi config source mà không tạo process mới, runtime có thể vẫn dùng giá trị cũ. Với file mount, ứng dụng có thể không đọc lại file; với secret manager, process hoặc connection pool có thể giữ credential cũ trong memory.

Kiểm tra:

- ConfigMap/Secret hoặc config service đang tham chiếu đúng revision.
- Pod/container mới đã nhận giá trị startup-only cần thiết.
- Secret version đang dùng hợp lệ và còn quyền truy cập.
- Certificate/trust bundle vẫn hợp lệ với endpoint và client cũ.
- Không ghi secret value vào log hoặc evidence.
- Connection pool/client đã reload hoặc recreate nếu credential/endpoint thay đổi.

### 4.3. Feature flag và runtime switch

Feature flag có thể tồn tại ngoài artifact. Khi rollback code, flag mới hoặc trạng thái flag hiện tại có thể không tương thích. Kiểm tra flag state theo môi trường/tenant, SDK refresh status, cache và hành vi fallback. Không bật flag chỉ để che lỗi nếu chưa hiểu tác động nghiệp vụ.

### 4.4. Ví dụ kiểm tra cấu hình

```yaml
post_rollback_config_check:
  artifact_release: checkout-2026.12.01.3
  config_revision: checkout-prod-config-72
  required_keys:
    payment.timeout:
      effective_revision: 72
      compatible: true
    database.endpoint:
      effective_revision: 74
      compatible: true
    checkout.new_flow:
      effective_value: false
      compatible: true
  secret_references:
    payment_api_credential:
      version: secret-version-18
      status: valid
  verified_replicas: 12
  pending_replicas: 0
```

Ví dụ cho thấy cấu hình có thể đến từ nhiều revision nếu từng key được quản lý độc lập. Trong thực tế cần dùng nguồn metadata và runtime signal có thể xác minh; không ghi giá trị secret.

## 5. Xác minh schema và dữ liệu sau quay lui

Đây thường là phần khó nhất của rollback. Ứng dụng có thể quay về code cũ trong vài phút, nhưng schema hoặc dữ liệu đã bị thay đổi bởi release mới có thể không còn tương thích.

### 5.1. Phân biệt rollback application và rollback data

Rollback application chỉ đổi artifact/runtime. Nó không tự động đảo ngược:

- Schema migration đã commit.
- Data backfill hoặc bulk update.
- Event đã phát ra và được consumer xử lý.
- Message đã gửi đến đối tác.
- Transaction hoặc side effect đã xảy ra.
- Feature state hoặc config được lưu ở hệ thống độc lập.

Không chạy down migration hoặc restore database chỉ vì application rollback. Trước hết xác định thay đổi dữ liệu đã xảy ra, khả năng tương thích của code cũ và tác động nếu đảo ngược.

### 5.2. Expand-and-contract và backward compatibility

Một chiến lược migration an toàn thường mở rộng schema trước để cả code cũ và mới có thể hoạt động, rồi mới chuyển đổi và loại bỏ schema cũ ở một release sau.

| Giai đoạn | Schema/data | Phiên bản ứng dụng | Khả năng rollback |
|---|---|---|---|
| Expand | Thêm field/table/index tương thích, chưa xóa cấu trúc cũ. | Code cũ tiếp tục chạy; code mới có thể dùng cấu trúc mới. | Thường dễ rollback application nếu compatibility đã kiểm tra. |
| Dual compatibility | Có thể dual-write/read hoặc backfill theo batch. | Cả cũ và mới cùng tồn tại trong giai đoạn rollout. | Cần kiểm tra drift, event và idempotency trước khi quay lui. |
| Switch | Chuyển read path hoặc source of truth. | Code mới dùng cấu trúc mới. | Rollback cần giữ khả năng đọc/ghi cấu trúc cũ hoặc có forward-fix. |
| Contract | Xóa field/table cũ hoặc ngừng hỗ trợ schema cũ. | Chỉ code mới tương thích với schema đã contract. | Rollback về code cũ có thể không an toàn; cần forward-fix hoặc restore/rebuild có kế hoạch. |

Nếu release mới đã thực hiện contract migration, code cũ có thể không khởi động hoặc ghi dữ liệu sai. Release plan cần xác định rollback boundary trước khi chạy contract step.

### 5.3. Kiểm tra schema compatibility

Đối chiếu:

- Schema version hiện tại với min/max schema version mà artifact cũ hỗ trợ.
- Column/table/index/constraint cần thiết còn tồn tại không.
- Kiểu dữ liệu, nullability, default và enum có thay đổi không.
- Stored procedure, trigger, view và permission có tương thích không.
- Database extension hoặc engine version có thay đổi không.
- Migration đã commit một phần hay hoàn tất; migration lock/history phản ánh trạng thái nào.
- Read/write path của phiên bản cũ có thể làm mất field mới hoặc ghi đè dữ liệu mới không.

Không chỉ kiểm tra bảng migration history. Cần kiểm tra schema thực tế và một số invariant có ý nghĩa. History có thể ghi migration đã hoàn tất trong khi một phần dữ liệu backfill hoặc thao tác ngoài transaction chưa hoàn tất.

### 5.4. Xác minh dữ liệu sau rollback

Chọn kiểm tra phù hợp với miền dữ liệu:

- Row count theo bảng/partition/trạng thái.
- Unique key, foreign key và constraint violations.
- Null count, orphan reference và duplicate detection.
- Tổng số lượng hoặc tổng tiền theo currency và khoảng thời gian.
- State transition hợp lệ và version/sequence không bị lùi.
- Checksum/hash theo partition hoặc key range nếu phù hợp.
- Reconciliation với system of record hoặc ledger.
- Mẫu record đã masking và hành trình đọc/ghi thực tế.

So sánh với baseline trước release hoặc checkpoint đã ghi. Nếu dữ liệu đã thay đổi hợp lệ sau đó, không yêu cầu mọi count phải giống hệt baseline; cần giải thích delta bằng giao dịch và sự kiện phát sinh hợp lệ.

### 5.5. Restore, PITR hay forward-fix?

| Phương án | Khi phù hợp | Rủi ro cần đánh giá |
|---|---|---|
| Không đảo schema/data | Schema mở rộng tương thích với code cũ. | Code cũ có thể bỏ qua field mới; kiểm tra write path và consumer. |
| Forward-fix | Schema đã contract hoặc dữ liệu mới cần được giữ. | Cần phát hành bản sửa tương thích; có thể phải giới hạn traffic. |
| Down migration | Migration có thao tác đảo ngược được thiết kế và thử. | Có thể mất dữ liệu mới hoặc không khôi phục được semantics. |
| PITR/restore | Cần quay dữ liệu về điểm trước release hoặc corruption. | Có thể mất giao dịch hợp lệ sau recovery point; cần capture/replay và reconciliation. |
| Rebuild/replay | Read model/cache/projection có thể tái tạo từ nguồn chuẩn. | Cần event retention, idempotency, throughput và schema compatibility. |

Quyết định data recovery cần có data owner và service owner tham gia. Người vận hành không nên tự ý restore toàn bộ database nếu chưa xác định giao dịch hợp lệ sẽ bị mất hoặc cách replay.

## 6. Xác minh queue, event và background job

Release mới có thể đã phát event, enqueue job hoặc ghi dữ liệu ở định dạng mà consumer cũ không hiểu. Quay lui producer/consumer mà không kiểm tra backlog có thể gây lỗi kéo dài sau khi API đã khỏe.

### 6.1. Queue và event compatibility

Kiểm tra:

- Message schema/version được tạo bởi release lỗi.
- Consumer cũ có thể parse và xử lý message mới không.
- Queue depth, oldest message age, retry count và DLQ.
- Event ordering, partition key, sequence và duplicate handling.
- Offset/consumer group có bị reset hoặc tiến/lùi không.
- Có event nào đã commit side effect trước rollback không.
- Replay có thể gây duplicate hoặc gửi lại notification/payment không.

Không xóa backlog hoặc reset offset để làm queue trống nếu chưa xác định ý nghĩa nghiệp vụ. Nếu message không tương thích, có thể cần giữ queue, pause consumer, chuyển message vào quarantine/DLQ hoặc chạy consumer tương thích trong thời gian chuyển đổi.

### 6.2. Background job và scheduler

Kiểm tra cron, worker, scheduled task và workflow:

- Job nào đã chạy dưới phiên bản mới?
- Có job đang chạy dở hoặc lock/lease còn tồn tại không?
- Job có thể chạy lại an toàn không?
- Có checkpoint và idempotency key không?
- Lịch có bị thay đổi hoặc trigger trùng khi rollback không?
- Worker cũ có thể xử lý record đã được phiên bản mới cập nhật không?

Tạm dừng scheduler hoặc worker có thể cần thiết trong lúc xác định trạng thái, nhưng phải giữ khả năng xử lý các tác vụ critical và tránh mất trigger. Khi resume, kiểm tra misfire/catch-up policy.

### 6.3. Side effect bên ngoài

Email, SMS, webhook, payment, fulfillment hoặc API đối tác không tự quay lui khi application được redeploy. Ghi nhận side effect đã xảy ra và dùng idempotency/reconciliation/compensation theo hợp đồng nghiệp vụ. Không gửi lại mọi request chỉ vì rollback đã hoàn tất.

## 7. Xác minh runtime và hành vi dịch vụ

Sau khi artifact/config/data compatibility đã được kiểm tra ở mức cần thiết, xác minh ứng dụng có thể phục vụ traffic và đáp ứng hành trình người dùng.

### 7.1. Health check

Kiểm tra startup, liveness và readiness theo semantics của nền tảng. Readiness cần phản ánh khả năng nhận traffic; liveness không nên phụ thuộc quá mức vào một dependency tạm thời nếu điều đó khiến toàn bộ pod restart liên tục. Kiểm tra health endpoint không chỉ trả HTTP 200 mà còn xác minh các dependency thiết yếu theo đúng policy.

### 7.2. Smoke test và synthetic journey

Chạy các phép thử đại diện sau rollback:

- Service nhận request và trả response hợp lệ.
- Đăng nhập/xác thực và kiểm tra quyền cơ bản.
- Đọc dữ liệu quan trọng và xác nhận đúng trạng thái.
- Thực hiện một giao dịch test/sandbox hoặc luồng nghiệp vụ an toàn.
- Gọi dependency quan trọng và xác minh TLS/auth.
- Kiểm tra event được phát/tiêu thụ đúng nếu thuộc hành trình.
- Kiểm tra cache/read model không trả dữ liệu sai hoặc stale vượt mục tiêu.

Smoke test cần có expected result và phạm vi rõ. Không dùng thao tác tạo giao dịch thật hoặc side effect không thể thu hồi nếu không có phê duyệt và cơ chế test phù hợp.

### 7.3. SLI/SLO và guardrail

Theo dõi các chỉ số trước, trong và sau rollback:

- Availability/success rate của hành trình trọng yếu.
- Latency p50/p95/p99 và timeout.
- Error rate theo route, status code và dependency.
- Traffic và throughput so với baseline.
- CPU, memory, thread/connection pool và saturation.
- Queue depth, oldest age, consumer lag và DLQ.
- Database lock, query latency, replication lag và connection health.
- Retry rate, circuit breaker state và dependency quota.
- Business invariant: đơn hàng, thanh toán, tồn kho hoặc trạng thái quyền.

Không kết luận chỉ từ một metric. Ví dụ error rate có thể giảm vì traffic đã bị chặn; cần xem success rate trên traffic hợp lệ và hành trình người dùng. So sánh với baseline và SLO đã định nghĩa, đồng thời quan sát đủ khoảng thời gian để loại trừ dao động ngắn.

### 7.4. Mở traffic có kiểm soát

Nếu kiến trúc hỗ trợ, mở traffic theo từng bước sau khi target đã xác minh:

1. Canary hoặc một nhóm replica nhận traffic nhỏ.
2. Kiểm tra health, error, latency, dependency và business result.
3. Tăng traffic theo tỷ lệ đã định trước.
4. Theo dõi SLI/SLO và stop criteria ở từng bước.
5. Chỉ mở toàn bộ khi guardrail ổn định và owner đồng ý.

Nếu rollback nhằm tránh lỗi nghiêm trọng, có thể giữ traffic ở mức thấp hoặc maintenance mode trong khi kiểm tra dữ liệu. Không để áp lực khôi phục nhanh làm bỏ qua điều kiện an toàn.

## 8. Quy trình xác minh sau rollback

### Bước 1: Ghi nhận quyết định và phạm vi

Ghi incident/change ID, lý do rollback, thành phần bị ảnh hưởng, thời điểm bắt đầu, người quyết định và điều kiện thành công. Xác định rollback application, config, infrastructure, data hay kết hợp.

### Bước 2: Chọn target và manifest

Tra release record đã được phê duyệt. Xác nhận artifact digest, source/build provenance, signature, config revision, schema compatibility và feature flag state.

### Bước 3: Triển khai target

Thực hiện theo runbook release. Dùng deployment identity và registry hợp lệ. Giữ traffic/capacity phù hợp với mức độ sự cố; không mở rộng trước khi runtime converge.

### Bước 4: Xác minh artifact runtime

Đối chiếu desired state, image/package digest, version, replica/worker/job và trạng thái rollout. Xác định mixed version, stale endpoint hoặc process cũ còn hoạt động.

### Bước 5: Xác minh config và secret

Đối chiếu effective config revision, precedence, startup/reload behavior, secret version, certificate/trust và feature flag. Kiểm tra trên từng replica hoặc phạm vi đủ cơ sở.

### Bước 6: Xác minh schema và dữ liệu

Kiểm tra schema compatibility, migration state, data invariants, baseline delta, replication và reconciliation. Chọn forward-fix, down migration hoặc PITR chỉ sau khi đánh giá mất dữ liệu và tính tương thích.

### Bước 7: Xác minh queue và side effect

Kiểm tra event schema, backlog, consumer offset, job đang chạy, DLQ và external side effect. Pause/replay/compensate theo runbook và owner nghiệp vụ.

### Bước 8: Chạy smoke test và synthetic journey

Xác minh chức năng, quyền, dependency và kết quả nghiệp vụ. Dùng dữ liệu test/sandbox hoặc giao dịch có thể kiểm soát.

### Bước 9: Theo dõi guardrail và mở traffic

So sánh SLI/SLO với baseline; kiểm tra error, latency, saturation và business outcome. Mở traffic từng bước nếu mọi điều kiện đạt; giữ degraded mode nếu chưa đạt.

### Bước 10: Đối soát, lưu bằng chứng và bàn giao

Ghi trạng thái cuối, digest, config revision, schema/data checkpoint, queue state, test result, ngoại lệ và owner. Đóng incident/change khi điều kiện được thỏa mãn và người có thẩm quyền xác nhận.

## 9. Điều kiện dừng sau rollback

Nếu một điều kiện sau xuất hiện, giữ giới hạn traffic hoặc dừng bước mở rộng để điều tra:

| Nhóm | Stop signal | Hành động |
|---|---|---|
| Artifact | Digest runtime không khớp target hoặc còn replica chạy artifact lỗi. | Dừng rollout/mở traffic; kiểm tra registry, scheduler và workload inventory. |
| Configuration | Config revision/secret không tương thích hoặc replica có effective config khác nhau ngoài kế hoạch. | Giữ traffic giới hạn; xác minh source/precedence và reload/restart. |
| Schema | Code cũ không hỗ trợ schema hiện tại hoặc migration ở trạng thái không rõ. | Không tiếp tục ghi; tham vấn data owner và chọn forward-fix/recovery. |
| Data integrity | Checksum/invariant/reconciliation lệch ngoài tolerance. | Cô lập luồng bị ảnh hưởng; giữ evidence và điều tra nguồn chuẩn. |
| Queue/event | Consumer parse lỗi, lag tăng hoặc replay gây side effect trùng. | Pause consumer/replay theo policy; giữ message và checkpoint. |
| Security | Signature không hợp lệ, secret lộ hoặc quyền truy cập bất thường. | Cô lập principal, kích hoạt security incident process. |
| Health | Readiness fail, crash loop hoặc dependency thiết yếu không khả dụng. | Không đưa replica vào traffic; điều tra startup/config/dependency. |
| SLI/SLO | Error/latency/availability vượt guardrail sau rollback. | Dừng mở rộng, giữ degraded mode và tiếp tục incident response. |
| Business | Đơn, payment, inventory hoặc access state không đúng. | Tạm dừng thao tác liên quan; đối soát với system of record. |
| Observability | Không xác định được digest, config revision hoặc trạng thái dữ liệu. | Không tuyên bố rollback hoàn tất; khôi phục telemetry/diagnostic trước. |

Stop criteria phải có metric/nguồn bằng chứng, scope, thời gian duy trì, owner và điều kiện resume. Ngưỡng cụ thể phụ thuộc SLO và policy dịch vụ, không dùng ví dụ chung làm mặc định.

## 10. Evidence register sau rollback

| Nhóm | Bằng chứng | Điều reviewer cần xác minh |
|---|---|---|
| Rollback decision | Incident/change ID, timeline, approver và phạm vi. | Có quyết định và owner chịu trách nhiệm. |
| Artifact identity | Release manifest, digest, source/build ID, signature/provenance. | Target được xác định và runtime dùng đúng artifact. |
| Runtime convergence | Replica/pod/worker inventory và actual imageID/digest. | Không còn workload lỗi hoặc mixed version ngoài kế hoạch. |
| Configuration | Config revision, effective value metadata, secret version và flag state. | Cấu hình tương thích với artifact và đồng nhất theo yêu cầu. |
| Schema compatibility | Schema version, migration history và compatibility matrix. | Code rollback có thể đọc/ghi schema hiện tại an toàn. |
| Data integrity | Baseline delta, invariant, checksum, reconciliation report. | Dữ liệu và trạng thái nghiệp vụ không bị sai lệch ngoài tolerance. |
| Queue/job | Queue depth/age, offsets, DLQ, running job và replay record. | Không có backlog hoặc side effect không được kiểm soát. |
| Functional checks | Smoke test, synthetic journey, dependency test. | Hành trình người dùng quan trọng hoạt động. |
| SLI/SLO | Dashboard và metric trước/sau rollback. | Dịch vụ phục hồi theo mục tiêu và guardrail. |
| Operational closure | Runbook action, alert, owner, residual risk và handover. | Người trực tiếp theo có đủ thông tin và finding được theo dõi. |

Mỗi evidence record nên có nguồn, timestamp/timezone, môi trường, release/incident ID, phạm vi, người thu thập, reviewer và giới hạn. Không đưa secret value, dữ liệu cá nhân hoặc nội dung backup vào gói evidence nếu không cần thiết; dùng metadata, aggregate và sample đã masking.

### 10.1. Mẫu post-rollback verification record

```yaml
post_rollback:
  incident_id: INC-2026-1201-01
  service: checkout
  environment: production
  target_release: checkout-2026.12.01.3
  artifact:
    image_digest: sha256:approved-immutable-digest
    runtime_replicas_verified: 12
    unexpected_replicas: 0
  configuration:
    revision: checkout-prod-config-72
    compatible: true
    secret_versions_verified: true
  data:
    schema_version: 43
    compatible_with_target: true
    integrity_checks: passed
    reconciliation: passed
  async_processing:
    queue_age_within_target: true
    dlq_reviewed: true
    replay_performed: false
  functional_checks:
    smoke_test: passed
    synthetic_checkout: passed
  service_health:
    error_rate_within_slo: true
    latency_within_slo: true
  verified_by: release-on-call
  reviewed_by: service-owner
  status: verified
```

Đây là ví dụ cấu trúc. Giá trị phải được lấy từ telemetry và công cụ thực tế; không đánh dấu `passed` nếu chưa chạy phép kiểm tra tương ứng.

## 11. Ví dụ xuyên suốt: quay lui Checkout Service

Giả sử release mới của Checkout Service gây tăng lỗi khi tạo đơn. Release mới đã thêm một cột schema, bật feature flag cho luồng checkout mới và phát event `OrderSubmitted` version 4. Sau khi phát hiện, nhóm quyết định quay lại artifact trước đó.

### 11.1. Chọn target

Nhóm tra release manifest và xác nhận digest của artifact cũ, build provenance, chữ ký, config revision tương thích và schema version mà artifact cũ hỗ trợ. Artifact được pull từ registry chính thức; runtime digest được đối chiếu sau rollout.

### 11.2. Kiểm tra schema

Nếu migration chỉ thêm cột nullable và giữ field cũ, schema mở rộng có thể tương thích với code cũ. Nếu release mới đã đổi tên/xóa field hoặc chuyển dữ liệu sang format mới, code cũ có thể không còn hoạt động. Nhóm kiểm tra schema thực tế, migration history và write path trước khi mở traffic.

### 11.3. Kiểm tra cấu hình và flag

Nhóm xác nhận flag `checkout.new_flow` được tắt theo policy, nhưng giữ credential Payment Provider đã rotate hợp lệ. Config revision được kiểm tra theo từng key để tránh khôi phục một secret cũ đã bị thu hồi. Các pod mới được tạo lại để nhận startup-only config.

### 11.4. Kiểm tra event và dữ liệu

Queue có thể còn `OrderSubmitted` version 4. Consumer cũ chỉ hiểu version 3 nên nhóm pause consumer liên quan, giữ backlog, xác định compatibility và dùng consumer tương thích hoặc transformation đã được review. Nhóm kiểm tra event ID, duplicate, offset và side effect trước khi resume. Không reset offset hoặc xóa message để làm queue trống.

### 11.5. Xác minh phục hồi

Sau khi digest/config/schema/queue được xác minh, nhóm chạy smoke test tạo đơn trong môi trường test phù hợp, kiểm tra payment sandbox, order state, inventory reservation và notification. Traffic được mở dần trong khi theo dõi error rate, latency, retry, database load và business reconciliation. Khi guardrail ổn định, service owner xác nhận phục hồi và nhóm hoàn tất evidence.

## 12. Bàn giao và duy trì khả năng rollback

Sau khi rollback, cần cập nhật thông tin để lần sau có thể hành động nhanh và chính xác:

- Ghi release lỗi, target rollback, digest, config revision và thời điểm.
- Lưu nguyên nhân kích hoạt rollback và phạm vi người dùng bị ảnh hưởng.
- Ghi schema/data state và các migration không được đảo ngược.
- Ghi queue/job/side effect đã pause, replay, compensate hoặc còn pending.
- Cập nhật dashboard/alert, runbook và compatibility matrix.
- Giữ artifact và manifest cần thiết trong rollback retention window.
- Xác nhận owner cho finding, residual risk và thời hạn xử lý.
- Thu hồi quyền tạm thời và kiểm tra secret/credential nếu có dấu hiệu lộ.
- Tổ chức post-incident review và cập nhật release gate khi cần.

Rollback target cần được kiểm tra định kỳ. Artifact có thể tồn tại nhưng không còn tương thích với database, config, secret, certificate hoặc dependency hiện tại. Một rehearsal có thể phát hiện sớm các khoảng trống này trước khi sự cố thật xảy ra.

## 13. Điều kiện nghiệm thu cho xác minh sau rollback

| ID | Điều kiện nghiệm thu | Bằng chứng |
|---|---|---|
| RBV-ART-01 | Rollback target được định danh bằng release ID và immutable digest đã phê duyệt. | Release manifest, registry digest và approval. |
| RBV-PROV-02 | Provenance/signature và nguồn artifact hợp lệ theo policy. | Attestation/signature verification và signer identity. |
| RBV-RUN-03 | Mọi replica/worker phục vụ workload liên quan chạy đúng target; mixed version được giải thích. | Runtime inventory, imageID/digest và rollout record. |
| RBV-CFG-04 | Effective configuration, secret version và feature flag tương thích với artifact. | Config revision/effective metadata và secret reference status. |
| RBV-SCH-05 | Schema hiện tại nằm trong compatibility range hoặc có recovery/forward-fix được duyệt. | Schema inspection, migration record và compatibility matrix. |
| RBV-DATA-06 | Data invariants và reconciliation đạt ngưỡng đã duyệt. | Checksum/aggregate, integrity test và business reconciliation. |
| RBV-ASYNC-07 | Queue, event, consumer, job và side effect có trạng thái rõ, không replay gây duplicate ngoài kiểm soát. | Queue/offset/DLQ record, job inventory và replay/compensation evidence. |
| RBV-FUNC-08 | Smoke test và synthetic journey trọng yếu thành công. | Test result có timestamp, environment và expected result. |
| RBV-SLO-09 | SLI/SLO và guardrail ổn định trong khoảng quan sát đã định. | Dashboard/metric so với baseline và SLO. |
| RBV-OPS-10 | Incident/change record, residual risk, owner và runbook đã được cập nhật. | Handover record, finding list và service owner approval. |

Ngưỡng cụ thể phụ thuộc SLO, loại dữ liệu, hợp đồng nghiệp vụ và kiến trúc dịch vụ. Không đánh dấu đạt chỉ vì deployment command thành công hoặc health endpoint trả 200. Bằng chứng cần áp dụng đúng production environment, release digest, config revision và phạm vi dữ liệu bị ảnh hưởng.

## 14. Những lỗi thường gặp

**Quay về cùng image tag và cho rằng artifact đúng.** Tag có thể bị thay đổi. Đối chiếu immutable digest và release manifest.

**Chỉ kiểm tra deployment status.** Worker, cron, consumer hoặc replica ở zone khác có thể vẫn chạy phiên bản lỗi. Kiểm tra toàn bộ workload liên quan.

**Rollback code nhưng giữ nguyên cấu hình không tương thích.** Config/flag/secret có vòng đời độc lập. Xác minh effective revision theo từng key.

**Khôi phục secret cũ đã bị rotate hoặc thu hồi.** Không khôi phục mù quáng toàn bộ config; giữ credential hợp lệ và tương thích.

**Giả định application rollback sẽ đảo migration.** Schema và data đã commit không tự quay lui. Kiểm tra compatibility và chọn forward-fix/restore có kế hoạch.

**Chạy down migration ngay khi rollback.** Có thể làm mất dữ liệu mới hoặc khiến code đang chạy không tương thích. Xác định rollback boundary trước.

**Bỏ qua queue và event.** Consumer cũ có thể không đọc được message mới hoặc tạo side effect trùng. Kiểm tra schema, offset, backlog và idempotency.

**Reset queue/offset để xóa lỗi.** Có thể làm mất công việc hoặc phát lại giao dịch. Giữ checkpoint và điều tra trước khi replay.

**Chỉ chạy smoke test kỹ thuật.** Health check xanh không chứng minh đơn hàng, payment hoặc quyền truy cập đúng. Kiểm tra hành trình và invariant nghiệp vụ.

**Mở toàn bộ traffic ngay sau rollout.** Có thể kích hoạt lỗi tiềm ẩn hoặc làm dependency quá tải. Mở theo bước và theo dõi guardrail.

**Đóng incident khi metric đã giảm.** Cần xác nhận backlog, data reconciliation, side effect và residual risk đã có owner.

## 15. Checklist thực hành trước khi đóng rollback

- [ ] Có incident/change record, lý do rollback, phạm vi và decision owner.
- [ ] Rollback target được tra từ release manifest và xác minh immutable digest.
- [ ] Provenance/signature và registry source đạt policy.
- [ ] Replica, worker, scheduler, consumer và sidecar liên quan chạy đúng target.
- [ ] Không còn traffic đến workload lỗi hoặc mixed version ngoài kế hoạch.
- [ ] Effective config revision, environment, secret version và feature flag đã được kiểm tra.
- [ ] Startup-only/reload-required config đã thực sự được process mới nạp.
- [ ] Schema hiện tại tương thích với artifact rollback hoặc có forward-fix/recovery plan được duyệt.
- [ ] Migration state, data invariant, baseline delta và reconciliation đã được xác minh.
- [ ] Queue, event schema, consumer offset, DLQ, background job và side effect đã được rà soát.
- [ ] Replay/compensation chỉ được thực hiện theo quy trình idempotent và có checkpoint.
- [ ] Health check, smoke test và synthetic journey trọng yếu đạt.
- [ ] SLI/SLO, latency, error, saturation và dependency ổn định theo guardrail.
- [ ] Traffic được mở lại theo từng bước khi phù hợp.
- [ ] Stop criteria và người có quyền dừng/resume được xác định.
- [ ] Evidence có nguồn, timestamp, digest, config revision, schema/data state và reviewer.
- [ ] Residual risk, finding, runbook và owner được ghi nhận.
- [ ] Quyền tạm thời được thu hồi và post-incident review được lên lịch.

Rollback chỉ thực sự khôi phục dịch vụ khi artifact đúng đã chạy trên toàn bộ workload liên quan, cấu hình hiệu lực tương thích, schema và dữ liệu giữ được invariant, queue/side effect được xử lý có kiểm soát và hành trình người dùng đáp ứng SLO. Việc xác minh phải dựa trên runtime evidence và kết quả nghiệp vụ, sau đó được ghi vào incident/change record để người trực tiếp theo có thể hiểu trạng thái hệ thống và các rủi ro còn lại.
