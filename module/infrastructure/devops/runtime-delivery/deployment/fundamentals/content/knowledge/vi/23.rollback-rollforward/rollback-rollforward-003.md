# Giữ gói, cấu hình và tài nguyên cần cho phiên bản có thể quay lại

Rollback chỉ thực hiện được khi nhóm còn giữ đủ những thành phần cần để chạy lại phiên bản trước. Có image cũ trong container registry chưa chắc đã đủ: manifest triển khai có thể đã thay đổi, cấu hình cũ đã bị ghi đè, secret hoặc certificate đã hết hạn, IAM role đã bị thu hồi, network route đã bị xóa, database schema đã tiến lên hoặc dependency bên ngoài không còn tương thích.

Vì vậy, khả năng quay lại cần được chuẩn bị trong suốt vòng đời phát hành. Nhóm phải giữ artifact bất biến, cấu hình theo revision, tham chiếu tới secret và certificate phù hợp, manifest triển khai, dependency cần thiết và những tài nguyên phải tồn tại trong rollback window. Các thành phần này cần được liên kết thành một bản ghi release có thể truy xuất và kiểm chứng.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, rollback readiness là một thuộc tính của quy trình triển khai. Một release chỉ thật sự có thể quay lại khi nhóm có thể xác định chính xác phiên bản trước, khôi phục đúng cấu hình và tài nguyên, xác minh tương thích dữ liệu, rồi chuyển traffic về phiên bản đó trong giới hạn RTO và rủi ro đã chấp nhận.

## 1. Rollback cần nhiều hơn một image cũ

Giả sử ứng dụng orders-api phiên bản 5.2 gặp lỗi sau khi rollout. Nhóm muốn quay lại 5.1. Container image 5.1 vẫn tồn tại, nhưng trong lúc phát hành 5.2, các thay đổi khác đã diễn ra:

- Helm values đã bị sửa trực tiếp và không còn bản revision trước.
- Secret dùng để kết nối database đã được rotate.
- ServiceAccount cũ đã bị xóa.
- NetworkPolicy chỉ còn cho phép phiên bản mới gọi dependency.
- Database đã thêm cột và một migration khác đã đổi ý nghĩa dữ liệu.
- Load balancer đã bỏ backend cũ.
- Registry đã áp dụng lifecycle policy xóa image không được tag gần đây.

Nếu chỉ đổi image tag về 5.1, phiên bản cũ có thể không khởi động hoặc không phục vụ được request.

Một rollback hoàn chỉnh có thể cần giữ:

- Artifact đã build và đã được xác minh.
- Digest, source commit, build metadata và chữ ký.
- Manifest, chart, package dependency và deployment revision.
- Cấu hình runtime theo từng môi trường.
- Tham chiếu tới secret, certificate và identity cần thiết.
- Network policy, routing, service account và quyền tương thích.
- Tài nguyên hạ tầng mà phiên bản cũ phụ thuộc.
- Khả năng tương thích của database, event và API.
- Bản ghi release và bằng chứng kiểm thử rollback.

Không phải mọi thành phần đều cần được giữ nguyên mãi mãi. Chúng cần được giữ đủ lâu, có quyền truy cập phù hợp và có thể khôi phục trong thời gian rollback đã cam kết.

## 2. Phân biệt rollback, rollforward và restore

Ba thao tác này có liên quan nhưng mục đích khác nhau:

- **Rollback:** đưa dịch vụ về một release trước đó đã biết là ổn định.
- **Rollforward:** triển khai một release mới hoặc hotfix để sửa lỗi trong trạng thái hiện tại.
- **Restore:** khôi phục dữ liệu hoặc tài nguyên từ backup/snapshot về một trạng thái đã lưu.

Rollback thường đổi artifact, cấu hình hoặc traffic về phiên bản trước. Nó không tự động đảo ngược mọi thay đổi dữ liệu đã commit. Restore có thể đưa dữ liệu về thời điểm cũ nhưng có nguy cơ làm mất giao dịch phát sinh sau thời điểm backup. Rollforward thường phù hợp khi schema hoặc dữ liệu đã tiến tới trạng thái mà phiên bản cũ không còn hỗ trợ.

Nhóm cần xác định trước điều kiện chọn từng phương án. Nếu code mới có lỗi nhưng schema vẫn tương thích, rollback artifact có thể nhanh và an toàn. Nếu migration đã phá vỡ khả năng chạy code cũ, rollforward có thể là lựa chọn ít rủi ro hơn.

## 3. Xác định rollback window

Rollback window là khoảng thời gian mà tổ chức cam kết có thể quay lại một release trước đó theo quy trình đã kiểm thử.

Thời gian này cần dựa trên:

- Thời gian phát hiện lỗi sau deploy.
- Thời gian cần để đánh giá và phê duyệt rollback.
- Thời gian khôi phục artifact, config và tài nguyên.
- Thời gian xử lý job, queue hoặc transaction đang chạy.
- Thời gian tương thích của database schema và message format.
- Thời hạn sống của token, certificate và credential.
- Thời gian cần giữ backend, capacity và routing cũ.
- RTO, RPO và mức độ ảnh hưởng nghiệp vụ.

Một dịch vụ có thể đặt rollback window 24 giờ, trong khi một hệ thống có batch job chạy theo tuần cần thời gian dài hơn để kiểm tra các luồng ít xảy ra. Không nên chọn thời hạn chỉ theo dung lượng registry hoặc mặc định của công cụ.

Rollback window cũng cần có thời điểm kết thúc rõ ràng. Sau thời điểm đó, nhóm có thể chuyển sang contract migration, thu hồi identity cũ và dọn tài nguyên không còn cần. Nếu cần rollback ngoài cửa sổ, quy trình có thể chuyển sang rollforward hoặc phục hồi dữ liệu có kiểm soát.

## 4. Tạo release record bất biến

Mỗi release nên có một bản ghi mô tả đầy đủ những thành phần cần để tái tạo hoặc quay lại phiên bản đó. Bản ghi nên bất biến sau khi phát hành, hoặc mọi sửa đổi phải tạo revision mới có audit.

Thông tin thường gồm:

| Nhóm | Thông tin cần lưu |
|---|---|
| Mã nguồn | Commit SHA, repository và source revision |
| Artifact | Image/package digest, registry path, architecture |
| Build | Build ID, toolchain, dependency lockfile |
| Integrity | Chữ ký, provenance và kết quả xác minh |
| Deployment | Manifest, chart version, rendered config revision |
| Runtime config | Config bundle ID và environment revision |
| Secrets | Secret reference và version ID, không phải plaintext |
| Identity | ServiceAccount, workload identity và role revision |
| Network | NetworkPolicy, route, gateway và policy revision |
| Data | Schema version, migration ID và compatibility notes |
| Dependencies | API contract, message schema và dependency versions |
| Operations | Release time, rollout plan, health checks và rollback procedure |

Release record nên liên kết được với dashboard, incident, approval và deployment ID. Khi sự cố xảy ra, người trực cần tra được chính xác release trước đã dùng những thành phần nào.

## 5. Giữ artifact bất biến và định danh bằng digest

Artifact đã phát hành cần được giữ nguyên nội dung. Không nên ghi đè image hoặc package cũ bằng nội dung build mới dù dùng lại cùng một tag.

Tag như **stable**, **latest** hoặc **production** có thể được di chuyển. Vì vậy, tag hữu ích cho con người nhưng không đủ để xác định chính xác artifact. Hãy lưu digest bất biến, ví dụ SHA-256 của OCI image hoặc package.

Một release record có thể ghi:

~~~yaml
release:
  service: orders-api
  version: "5.1.0"
  image: registry.example.com/commerce/orders-api
  digest: "sha256:0123456789abcdef..."
  source_commit: "7b31c9a"
  chart_version: "3.8.2"
~~~

Đây là ví dụ minh họa; digest phải lấy từ registry thực tế. Khi rollback, pipeline nên pull artifact bằng digest đã ghi trong release record, xác minh chữ ký và provenance rồi mới triển khai.

Không build lại source commit cũ để thay thế artifact đã phát hành nếu mục tiêu là khôi phục đúng bản đã chạy. Toolchain, base image, dependency repository hoặc build environment có thể đã thay đổi, khiến artifact mới không giống artifact trước.

## 6. Lưu trữ đầy đủ các thành phần OCI và package dependency

Một image có thể tham chiếu tới nhiều layer và manifest. Với một số định dạng, chart, signature, SBOM và provenance cũng được lưu như OCI artifact liên quan.

Khi đặt retention policy, cần xác minh registry giữ đủ các đối tượng cần thiết:

- Image manifest và mọi layer được tham chiếu.
- Manifest đa kiến trúc nếu workload chạy trên nhiều loại node.
- Helm chart hoặc OCI chart artifact.
- Signature và attestation.
- SBOM và provenance.
- Package dependency hoặc build bundle nếu cần tái tạo.
- Metadata liên kết release với digest.

Không nên chỉ giữ tag mà xóa layer hoặc artifact liên quan. Garbage collection của registry có thể xóa dữ liệu không còn được tham chiếu nếu retention policy không bảo vệ release cần giữ.

Nếu có nhiều registry hoặc region, cần biết artifact đã được replicate đầy đủ chưa. Một digest có thể có ở registry chính nhưng chưa có ở region dự phòng khi cần rollback khẩn cấp.

## 7. Thiết kế retention policy cho artifact

Retention policy phải bảo vệ release đang chạy và các release còn nằm trong rollback window. Một chính sách tham khảo:

- Giữ release production hiện tại.
- Giữ ít nhất một hoặc nhiều release ổn định trước đó theo yêu cầu rollback.
- Giữ các release đang được canary hoặc đang trong giai đoạn xác minh.
- Giữ release được gắn nhãn incident investigation hoặc legal hold theo policy.
- Chỉ dọn release hết thời hạn và không còn deployment, rollback plan hoặc dependency tham chiếu.
- Kiểm tra signature, SBOM và provenance vẫn truy xuất được.

Ví dụ ma trận retention:

| Loại artifact | Chính sách tham khảo |
|---|---|
| Production current | Giữ trong toàn bộ thời gian vận hành |
| Release trong rollback window | Không được garbage collect |
| Release ổn định gần nhất | Giữ theo số lượng/thời hạn đã phê duyệt |
| Canary chưa kết thúc | Giữ tới khi quyết định release hoàn tất |
| Build thử nghiệm | Retention ngắn theo policy |
| Artifact bị thu hồi vì bảo mật | Quarantine, chặn deploy và lưu metadata điều tra |
| Artifact hết vòng đời | Xóa sau khi xác minh không còn tham chiếu |

Các thời hạn cụ thể phải dựa trên RTO/RPO, chi phí, quy định lưu trữ và mức độ quan trọng của dịch vụ.

## 8. Bảo vệ artifact khỏi bị xóa hoặc thay thế ngoài ý muốn

Artifact rollback có thể bị mất do lifecycle rule, thao tác thủ công, quyền registry quá rộng hoặc garbage collection.

Các biện pháp bảo vệ:

- Dùng repository hoặc namespace riêng cho release production.
- Bật immutability nếu registry hỗ trợ.
- Giới hạn quyền delete và overwrite.
- Dùng retention lock hoặc protected release tag khi phù hợp.
- Có audit log cho pull, push, delete và policy change.
- Cảnh báo khi artifact trong rollback set sắp hết hạn.
- Kiểm tra registry replication và khả năng pull từ môi trường đích.
- Thử pull bằng đúng identity mà pipeline rollback sẽ sử dụng.

Không nên cấp quyền xóa artifact production cho mọi pipeline build. Build job thường chỉ cần push artifact mới; cleanup job nên có quyền riêng, policy rõ và không được xóa release còn được bảo vệ.

## 9. Giữ manifest và deployment package theo revision

Artifact ứng dụng không đủ nếu không có manifest mô tả cách chạy nó. Cần giữ các thành phần như:

- Kubernetes Deployment, Service, Ingress/Gateway và HPA.
- Helm chart và values theo môi trường.
- Kustomize base và overlay.
- Terraform hoặc IaC module/version nếu rollback phụ thuộc hạ tầng.
- Container command, port, probes và security context.
- Resource requests/limits.
- ConfigMap hoặc cấu hình runtime không nhạy cảm.
- Network policy và policy reference.
- Deployment strategy, surge/unavailable settings.
- Feature flag defaults hoặc release configuration.

Manifest nên được lưu theo commit/release revision. Tránh chỉ lưu file hiện tại trong branch chính vì nội dung có thể đã thay đổi sau nhiều lần phát hành.

Với template, cần giữ cả nguồn và cách render: tool version, values, variable mapping và output đã áp dụng. Nếu chỉ giữ template nhưng thiếu giá trị môi trường, có thể không tái tạo được cấu hình release cũ.

## 10. Giữ cấu hình runtime theo từng môi trường

Cùng một artifact có thể chạy ở staging và production với cấu hình khác nhau. Khi rollback, cần khôi phục đúng cấu hình của môi trường đang xử lý.

Cấu hình cần xem xét:

- Endpoint và hostname của dependency.
- Timeout, retry và connection pool.
- Feature flag và rollout percentage.
- Queue/topic name.
- Cache namespace và TTL.
- Database schema/connection settings.
- Resource limits và autoscaling thresholds.
- Logging, tracing và sampling.
- Routing, host/path rules và traffic weights.
- Các tham số bảo mật và trust configuration.

Nên lưu config revision hoặc bundle ID thay vì dựa vào giá trị đang tồn tại trong UI của một công cụ. Mỗi lần thay đổi cấu hình cần tạo revision có thể truy vết và có thể khôi phục.

Không nên sao chép nguyên cấu hình production sang môi trường khác nếu nó chứa endpoint, secret reference hoặc quyền không phù hợp. Rollback phải chọn revision đúng environment.

## 11. Secret và credential: giữ khả năng dùng, không giữ plaintext tùy tiện

Ứng dụng cũ có thể phụ thuộc secret hoặc credential khác với phiên bản mới. Nếu secret bị xóa ngay sau rotation, rollback có thể thất bại dù image và manifest vẫn còn.

Cần lưu:

- Secret manager path hoặc secret identifier.
- Version ID được release sử dụng.
- Thời điểm tạo và hết hạn.
- Workload identity được phép đọc secret.
- Quy trình rotation và revoke.
- Chính sách overlap trong rollback window.

Không nên lưu plaintext secret trong Git, release bundle, image hoặc log. Giữ metadata và tham chiếu tới secret manager; việc giữ version cũ phải tuân theo policy bảo mật và thời hạn.

Nếu credential cũ bị nghi ngờ bị lộ, phải revoke theo incident response. Không duy trì một credential bị xâm phạm chỉ để rollback thuận tiện. Khi đó, cần chuẩn bị release cũ có thể dùng identity/credential mới hoặc chuyển sang rollforward.

## 12. Certificate, trust bundle và thời hạn hiệu lực

Một phiên bản cũ có thể cần certificate hoặc trust chain cụ thể để gọi dependency. Certificate có thể hết hạn trong rollback window hoặc bị thu hồi khi phát hành phiên bản mới.

Cần kiểm tra:

- Certificate còn hiệu lực trong toàn bộ rollback window không?
- Server còn tin cậy CA hoặc client certificate của phiên bản cũ không?
- SAN, hostname, issuer và chain có còn phù hợp không?
- mTLS identity có được ánh xạ tới đúng principal không?
- Trust bundle mới và cũ có giai đoạn overlap không?
- Quy trình thu hồi có thể làm phiên bản cũ mất kết nối không?

Không nên giữ private key cũ lâu hơn chính sách cho phép. Có thể giữ certificate reference và trust metadata, nhưng credential bị thu hồi hoặc hết hạn không thể được xem là tài nguyên rollback khả dụng.

## 13. Giữ identity và quyền mạng trong rollback window

Phiên bản trước có thể dùng ServiceAccount, IAM role hoặc network path khác phiên bản mới. Nếu nhóm thu hồi quyền cũ ngay khi rollout mới thành công, rollback code có thể đưa ứng dụng về phiên bản không còn quyền truy cập.

Trong rollback window, cần duy trì:

- Identity hoặc cơ chế federation cần cho phiên bản trước.
- Role assignment và policy ở dịch vụ đích.
- NetworkPolicy, firewall rule hoặc security group cần thiết.
- DNS/service discovery và endpoint tương thích.
- Certificate trust và mTLS mapping.
- Quyền đọc cấu hình hoặc secret version phù hợp.

Việc giữ quyền cũ phải có giới hạn thời gian và giám sát. Nếu quyền cũ có rủi ro bảo mật, cần cân nhắc thay đổi phiên bản cũ để dùng identity mới hoặc chấp nhận rollforward thay vì giữ một quyền nguy hiểm.

## 14. Giữ tài nguyên hạ tầng cần cho phiên bản trước

Một release có thể phụ thuộc tài nguyên không nằm trong artifact:

- Load balancer backend hoặc target group.
- Route, DNS record và gateway listener.
- Service, endpoint hoặc service discovery registration.
- Queue, topic, subscription và dead-letter queue.
- Cache cluster hoặc namespace.
- Database user, schema, view và stored procedure.
- Persistent volume, snapshot và storage class.
- Secret, certificate và identity binding.
- Autoscaler, node pool và resource quota.
- External service account hoặc vendor integration.

Không phải tất cả tài nguyên cần nhân đôi. Nhưng nếu một tài nguyên bị xóa hoặc thay đổi không tương thích, phiên bản cũ có thể không khởi động được.

Nên phân loại tài nguyên thành:

- **Shared:** nhiều phiên bản cùng dùng, cần giữ ổn định và tương thích.
- **Versioned:** tồn tại riêng theo release hoặc workload version.
- **Ephemeral:** có thể tạo lại nhanh từ manifest.
- **Stateful:** chứa dữ liệu hoặc trạng thái cần bảo vệ.
- **External:** do hệ thống hoặc nhà cung cấp khác quản lý.

Mỗi nhóm có chính sách retention và cleanup khác nhau.

## 15. Database schema và dữ liệu quyết định rollback có khả thi không

Một image cũ có thể không chạy với schema mới. Đây là một trong những nguyên nhân phổ biến khiến rollback code thất bại.

Ví dụ:

- Phiên bản mới đổi tên cột mà code cũ vẫn truy vấn tên cũ.
- Migration xóa cột hoặc constraint cũ.
- Giá trị enum mới được ghi nhưng code cũ không xử lý được.
- Dữ liệu được mã hóa theo format mới.
- Một transaction mới tạo record mà phiên bản cũ không hiểu.
- Stored procedure hoặc view đã thay đổi contract.

Chiến lược expand-and-contract giúp giữ khả năng tương thích trong một khoảng thời gian:

1. Expand: thêm cột/bảng mới nhưng vẫn giữ cấu trúc cũ.
2. Deploy code tương thích với cả trạng thái cũ và mới.
3. Backfill và chuyển đọc/ghi có kiểm soát.
4. Giữ tương thích trong rollback window.
5. Chỉ contract hoặc xóa cấu trúc cũ sau khi không còn cần rollback.

Nếu đã thực hiện migration phá vỡ tương thích, rollback code có thể không an toàn. Nhóm cần cân nhắc rollforward, migration bù hoặc khôi phục dữ liệu theo kế hoạch riêng.

Không nên tự động chạy down migration chỉ vì deployment rollback. DDL và dữ liệu đã commit có thể không thể đảo ngược an toàn.

## 16. Giữ tương thích API, event và message

Phiên bản trước có thể phụ thuộc vào contract của service khác hoặc message schema cũ.

Cần giữ khả năng tương thích cho:

- API endpoint, method và response shape.
- Event schema và field semantics.
- Queue/topic và consumer group.
- Retry, dead-letter và ordering behavior.
- Authentication mechanism và authorization scope.
- Protocol version và TLS requirements.

Trong rollback window, consumer cũ có thể cần xử lý message được producer mới tạo. Producer mới nên duy trì compatibility hoặc có chiến lược versioning rõ. Nếu phiên bản mới phát event không tương thích, quay lại consumer cũ có thể làm message bị từ chối hoặc xử lý sai.

Cần kiểm tra queue backlog và message đang bay trước khi chuyển phiên bản. Rollback consumer không nên làm mất offset hoặc phát lại side effect ngoài ý muốn.

## 17. Giữ capacity và đường traffic để có thể quay lại

Rollback không chỉ là khả năng tải image. Phiên bản trước phải có đủ tài nguyên và đường traffic để phục vụ sau khi chuyển lại.

Cần xem xét:

- Node capacity và resource quota.
- Replica count và autoscaling configuration.
- Load balancer target hoặc backend.
- Ingress/Gateway route và TLS listener.
- DNS record và TTL.
- Service mesh destination/subset.
- Connection draining và readiness.
- Rate limit, concurrency limit và circuit breaker policy.
- Cache warm-up hoặc connection pool initialization.

Nếu phiên bản cũ đã bị scale về 0 hoặc backend đã bị xóa, thời gian khởi động lại có thể dài hơn RTO. Nếu capacity được dùng cho workload khác, rollback có thể không đủ tài nguyên.

Không nhất thiết giữ toàn bộ capacity cũ ở trạng thái chạy. Nhưng cần biết tài nguyên nào có thể tạo lại trong RTO và tài nguyên nào cần được giữ sẵn.

## 18. Lưu routing và traffic policy theo revision

Một số release thay đổi routing theo từng bước: 100/0, 90/10, 50/50 rồi 0/100. Nếu routing config chỉ lưu trạng thái hiện tại, nhóm có thể không biết giá trị cần khôi phục khi rollback.

Nên ghi lại:

- Backend/version mapping.
- Traffic weight theo giai đoạn.
- Host/path routing rules.
- Header/cookie-based routing.
- Health check và readiness policy.
- Session affinity.
- Connection draining settings.
- DNS record và TTL.
- Service mesh subset và destination rule.
- Feature flag liên quan traffic.

Rollback cần có một trạng thái routing đã biết, không phải phỏng đoán. Nếu DNS được dùng, cần tính propagation và cache resolver; đổi record không làm mọi client chuyển ngay lập tức.

## 19. Giữ feature flag và cấu hình rollout

Một phiên bản cũ có thể không hiểu feature flag mới hoặc giả định một flag luôn có giá trị nhất định.

Release record nên lưu:

- Flag key và revision.
- Giá trị theo environment.
- Targeting rule và cohort.
- Default value khi provider lỗi.
- Trạng thái kill switch.
- Flag nào được bật sau khi code deploy.
- Thời điểm và người phê duyệt thay đổi.

Khi rollback code, cần xác định flag nào phải tắt, flag nào phải giữ để bảo vệ dữ liệu và flag nào được phiên bản cũ hỗ trợ. Không nên tự động đặt tất cả flag về false; một số cờ có thể điều khiển lớp bảo vệ hoặc tính đúng đắn.

Tắt flag không hoàn tác dữ liệu hoặc side effect đã phát sinh. Nếu flag đã kích hoạt migration hoặc ghi dữ liệu mới, cần đánh giá compatibility trước khi quay lại code cũ.

## 20. Dependency và toolchain cũng cần được giữ có kiểm soát

Một artifact có thể phụ thuộc package, base image, runtime hoặc plugin cụ thể. Nếu build lại hoặc khởi chạy trong môi trường mới mà dependency không còn, rollback có thể không tái tạo được hành vi trước đó.

Cần lưu hoặc pin:

- Lockfile và dependency version.
- Base image digest.
- Runtime version.
- Helm chart và chart dependency.
- IaC provider/module version.
- Migration tool version.
- Build toolchain và compiler.
- Sidecar/proxy version khi nó ảnh hưởng contract.
- Runtime configuration schema.

Không phải mọi dependency đều cần được mirror vĩnh viễn. Hãy xác định dependency nào cần để chạy artifact đã có, dependency nào chỉ cần để build lại và dependency nào có thể bị nhà cung cấp thu hồi.

Nếu artifact đã hoàn chỉnh và tự chứa dependency runtime, có thể không cần giữ toàn bộ build environment. Nhưng cần giữ provenance và metadata để điều tra, xác minh và tái tạo khi cần.

## 21. Bảo đảm artifact và config có thể truy xuất khi hệ thống chính gặp sự cố

Rollback thường xảy ra khi production đang có incident. Nếu registry, Git server, secret manager hoặc control plane cũng đang lỗi, quy trình có thể bị chặn.

Cần đánh giá các dependency quản trị:

- Registry có sẵn ở region đang triển khai không?
- Release manifest có thể truy cập từ bản sao dự phòng không?
- Git revision có mirror hoặc archive không?
- Secret manager có đáp ứng trong sự cố region không?
- Identity dùng để pull artifact có còn hiệu lực không?
- Pipeline rollback có cần một control plane đang lỗi không?
- Có runbook hoặc release bundle tối thiểu ở vị trí dự phòng không?

Có thể giữ bản sao release metadata và artifact ở registry dự phòng hoặc vùng lưu trữ độc lập theo yêu cầu khôi phục. Bản sao phải được xác minh digest và chữ ký, đồng thời kiểm soát quyền truy cập tương đương.

## 22. Quy trình rollback sử dụng release đã lưu

Một quy trình rollback có thể gồm:

1. Xác định release hiện tại và release ổn định cần quay lại.
2. Đọc release record bất biến của phiên bản đích.
3. Kiểm tra artifact digest, signature và provenance.
4. Xác minh config revision theo đúng environment.
5. Kiểm tra secret, certificate, identity và network policy còn hợp lệ.
6. Kiểm tra database schema, dữ liệu và message compatibility.
7. Xác minh tài nguyên hạ tầng, capacity và routing sẵn sàng.
8. Chọn rollback scope: code, config, traffic hoặc các thành phần liên quan.
9. Triển khai theo chiến lược an toàn và theo dõi health.
10. Chuyển traffic khi readiness và smoke test đạt.
11. Theo dõi SLI/SLO và business outcome.
12. Ghi lại side effect còn tồn tại, thao tác cần đối soát và quyết định cuối.

Nếu preflight thất bại, không nên tiếp tục chỉ vì image cũ còn tồn tại. Hãy xác định có thể khôi phục dependency hay nên rollforward.

~~~mermaid
flowchart TD
    A["Incident: cần quay lại release trước"] --> B["Đọc release record và rollback target"]
    B --> C["Xác minh artifact digest, signature"]
    C --> D["Khôi phục config và dependency references"]
    D --> E["Kiểm tra identity, network, data compatibility"]
    E --> F{"Preflight đạt?"}
    F -->|Không| G["Đánh giá rollforward hoặc phục hồi riêng"]
    F -->|Có| H["Triển khai phiên bản trước"]
    H --> I["Readiness và smoke test"]
    I --> J{"Health và business guardrail đạt?"}
    J -->|Không| G
    J -->|Có| K["Chuyển traffic và giám sát"]
    K --> L["Ghi nhận kết quả, side effects và incident"]
~~~

## 23. Preflight trước khi bắt đầu rollback

Một checklist preflight giúp tránh việc đưa traffic về phiên bản cũ nhưng phiên bản đó không thể phục vụ.

Cần xác minh:

- Artifact tồn tại ở registry đích và có thể pull.
- Digest khớp release record.
- Signature và provenance hợp lệ.
- Chart, manifest và values có đủ.
- Config revision đúng environment.
- Secret reference tồn tại và workload có quyền đọc.
- Certificate còn hiệu lực và trust chain hợp lệ.
- Identity và role assignment còn hiệu lực.
- Network policy và routing cho phép phiên bản cũ.
- Database schema và dữ liệu tương thích.
- API/event contract vẫn hỗ trợ consumer cũ.
- Capacity, quota và backend sẵn sàng.
- Feature flag có giá trị phù hợp.
- Có kế hoạch xử lý job, queue và connection đang chạy.
- Có người quyết định và người theo dõi sau rollback.

Preflight nên tự động hóa được càng nhiều càng tốt. Các điều kiện không thể kiểm tra tự động cần có bước xác minh thủ công rõ ràng.

## 24. Kiểm thử rollback định kỳ

Một release bundle có thể trông đầy đủ nhưng vẫn không thể sử dụng khi cần. Chỉ diễn tập mới xác nhận quy trình có hoạt động trong điều kiện thực tế.

Các dạng kiểm thử:

- **Artifact retrieval test:** pull release cũ bằng digest và identity rollback.
- **Configuration restore test:** render lại manifest và config từ revision cũ.
- **Dependency test:** xác minh secret, certificate, IAM và network flow.
- **Compatibility test:** chạy code cũ với schema và message hiện tại.
- **Traffic test:** khôi phục backend và route trong môi trường thử nghiệm.
- **Rollback drill:** triển khai lại release trước và chạy smoke test.
- **Registry recovery test:** xác minh artifact có thể lấy từ region dự phòng.
- **Retention test:** kiểm tra release nằm trong rollback window không bị cleanup.
- **Timing test:** đo thời gian thực tế so với RTO.

Nên diễn tập ở staging hoặc môi trường phục hồi tương đương production. Nếu cần thử trên production, phải có phạm vi, phê duyệt và phương án dừng phù hợp.

## 25. Bảo vệ quy trình retention và cleanup

Retention quá ngắn làm mất khả năng rollback; retention vô hạn làm tăng chi phí và giữ lại artifact hoặc credential có rủi ro.

Một cleanup process nên:

1. Xác định release hết rollback window.
2. Kiểm tra release có còn được production hoặc môi trường phục hồi tham chiếu không.
3. Kiểm tra có incident, legal hold hoặc investigation đang mở không.
4. Xác minh release thay thế đã được xác nhận ổn định.
5. Xóa artifact và metadata theo policy.
6. Không xóa secret hoặc certificate theo kiểu tự động nếu còn consumer hợp lệ.
7. Ghi audit record và báo cáo kết quả.

Cleanup cần idempotent và có dry-run hoặc preview nếu công cụ hỗ trợ. Không nên dựa vào tag latest hoặc thời gian push gần nhất để quyết định release nào được giữ.

## 26. Quản lý artifact có lỗ hổng bảo mật

Có thể một release cũ là phương án ổn định về chức năng nhưng chứa lỗ hổng bảo mật đã được công bố. Giữ artifact trong registry không có nghĩa cho phép triển khai lại không điều kiện.

Cần có trạng thái bảo mật cho artifact:

- Approved for rollback.
- Restricted — cần phê duyệt.
- Quarantined — không được deploy.
- Revoked — chữ ký hoặc nguồn gốc không còn được tin cậy.
- Retired — hết vòng đời.

Nếu release cũ bị quarantine, rollback pipeline phải chặn deploy hoặc yêu cầu quy trình exception có kiểm soát. Thường nên rollforward tới bản vá mới thay vì quay lại một artifact có rủi ro đã biết.

Không nên xóa mọi bằng chứng về artifact bị thu hồi nếu cần phục vụ audit hoặc điều tra. Có thể giữ metadata và digest trong kho audit, đồng thời chặn pull/deploy ở registry production.

## 27. Ví dụ: rollback orders-api từ 5.2 về 5.1

Giả sử phiên bản 5.2 làm tỷ lệ lỗi checkout tăng. Nhóm quyết định quay lại 5.1.

Release record của 5.1 lưu:

- Image digest đã ký.
- Helm chart và values production.
- Config revision 184.
- Secret reference cùng version được phép dùng.
- Workload identity và IAM role cũ.
- NetworkPolicy cho inventory-service.
- Database schema compatibility note.
- Feature flag defaults.
- Traffic routing revision và health checks.

Nhóm kiểm tra:

1. Image 5.1 còn trong registry và digest khớp.
2. Chart và config revision 184 còn truy cập được.
3. Secret version còn hiệu lực, hoặc có credential thay thế tương thích.
4. Identity cũ chưa bị thu hồi và network flow cũ còn tồn tại.
5. Schema hiện tại vẫn hỗ trợ code 5.1.
6. Queue và event mới không chứa format mà consumer 5.1 không hiểu.
7. Backend cũ có đủ capacity để nhận traffic.

Sau đó nhóm triển khai 5.1 theo rolling strategy, xác minh readiness và smoke test, rồi chuyển traffic. Nếu schema đã bị contract và code 5.1 không còn chạy được, nhóm dừng rollback và chuyển sang rollforward hoặc migration phục hồi đã được đánh giá.

## 28. Ví dụ: rollback không khả thi vì credential đã bị thu hồi

Một release mới chuyển workload sang identity mới và thu hồi credential cũ ngay sau rollout. Sau đó phát hiện lỗi code cần quay về phiên bản trước. Artifact và manifest cũ vẫn còn, nhưng code cũ chỉ biết dùng credential đã bị thu hồi.

Có ba hướng xử lý:

- Nếu credential cũ bị thu hồi vì lý do vận hành và vẫn an toàn, có thể cấp lại theo quy trình phê duyệt và thời hạn rõ.
- Nếu credential cũ bị thu hồi vì bị lộ, không khôi phục credential đó. Cần cập nhật phiên bản cũ để dùng identity mới hoặc rollforward.
- Nếu có thể duy trì hai identity an toàn trong rollback window, hãy thiết kế overlap cho các release sau và thu hồi sau khi hết thời hạn.

Ví dụ cho thấy giữ artifact cũ mà không giữ khả năng xác thực và quyền tương thích thì chưa đủ để rollback.

## 29. Rollback và rollforward: ma trận lựa chọn

| Điều kiện | Hướng xử lý thường phù hợp |
|---|---|
| Code mới lỗi, schema và dependency vẫn tương thích với release cũ | Rollback code/config theo release record |
| Cấu hình mới sai nhưng artifact không lỗi | Khôi phục config revision đã biết |
| Database schema đã phá vỡ tương thích với code cũ | Rollforward hoặc migration phục hồi có kiểm soát |
| Artifact cũ có lỗ hổng nghiêm trọng | Rollforward tới bản vá; không deploy lại artifact bị chặn |
| Credential cũ bị compromise | Revoke, chuyển sang identity an toàn và rollforward nếu cần |
| Một phần traffic đã chuyển, resource cũ vẫn còn | Dừng rollout, xác minh trạng thái rồi rollback routing/code |
| Side effect đã commit hoặc dữ liệu đã thay đổi | Đối soát và compensation riêng; không giả định rollback code sẽ đảo ngược |
| Registry chính không truy cập được nhưng bản sao đã xác minh tồn tại | Khôi phục từ registry dự phòng theo runbook |
| Không xác định được release record hoặc config revision | Dừng thao tác tự động, điều tra và xây dựng trạng thái mục tiêu rõ ràng |

Quyết định cần dựa trên khả năng tương thích và rủi ro thực tế, không chỉ dựa trên việc artifact cũ còn tồn tại.

## 30. Những lỗi thường gặp

**Chỉ giữ image tag.** Tag có thể bị di chuyển hoặc image bị garbage collect. Cần giữ digest và bảo vệ artifact.

**Build lại source cũ để rollback.** Artifact mới có thể khác do toolchain hoặc dependency thay đổi. Ưu tiên artifact đã phát hành và đã xác minh.

**Giữ image nhưng không giữ manifest.** Không biết đúng command, resource limits, probe, chart hoặc policy cần cho phiên bản cũ.

**Ghi đè config cũ.** Không thể khôi phục runtime behavior chính xác. Cần config revision theo environment.

**Xóa secret và identity cũ ngay sau deploy.** Phiên bản trước không còn xác thực được. Cần overlap có giới hạn nếu an toàn.

**Thu hồi network rule cũ quá sớm.** Code rollback có thể không gọi được dependency.

**Xóa backend hoặc capacity cũ.** Rollback không đạt RTO vì phải tạo lại tài nguyên hoặc chờ scale.

**Giả định rollback code đảo ngược database.** Migration và dữ liệu đã commit cần kế hoạch riêng.

**Giữ credential bị lộ để phục vụ rollback.** Đây là rủi ro bảo mật; cần identity thay thế hoặc rollforward.

**Không kiểm thử restore release record.** Khi incident xảy ra mới phát hiện registry, Git hoặc secret manager không truy cập được.

**Retention quá ngắn hoặc quá dài.** Chính sách cần dựa trên rollback window, compliance, chi phí và rủi ro bảo mật.

## 31. Checklist duy trì rollback readiness

Trước và sau mỗi release, nhóm nên xác nhận:

- Release record có commit, digest, build ID và deployment ID không?
- Artifact production có immutable và được bảo vệ khỏi xóa không?
- Image layer, chart, signature, SBOM và provenance còn truy xuất được không?
- Manifest và rendered config theo environment có revision không?
- Secret reference và version có còn hợp lệ trong rollback window không?
- Certificate, trust bundle và identity có tương thích không?
- IAM/RBAC và NetworkPolicy của phiên bản trước còn được duy trì khi cần không?
- Database schema và dữ liệu có tương thích với code cũ không?
- API, event và message contract có hỗ trợ consumer cũ không?
- Routing, backend, DNS và capacity cần cho rollback có sẵn hoặc tạo lại trong RTO không?
- Feature flag và rollout configuration có revision và default rõ ràng không?
- Registry mirror hoặc bản sao phục hồi đã được xác minh chưa?
- Retention policy có bảo vệ release đang chạy và release trong rollback window không?
- Cleanup có kiểm tra tham chiếu, incident hold và trạng thái bảo mật không?
- Artifact bị quarantine hoặc revoked có bị chặn deploy không?
- Rollback preflight có tự động kiểm tra các dependency quan trọng không?
- Rollback drill gần nhất đạt RTO và health guardrail không?
- Sau rollback hoặc rollforward, side effect và dữ liệu đã được đối soát chưa?

## 32. Kết nối retention với vòng đời phát hành

Khả năng quay lại được hình thành từ lúc build và tiếp tục trong suốt thời gian release còn được hỗ trợ. Artifact cần bất biến và truy xuất bằng digest; manifest và cấu hình cần có revision; secret, certificate, identity và network policy phải còn tương thích; database và message contract phải hỗ trợ phiên bản trước trong rollback window; tài nguyên hạ tầng và đường traffic phải có thể phục hồi trong RTO.

Retention không có nghĩa giữ mọi thứ vô thời hạn. Nhóm cần bảo vệ những release còn có thể quay lại, đặt thời hạn rõ ràng, kiểm soát quyền xóa và kiểm tra trạng thái bảo mật. Khi hết rollback window, cleanup chỉ được thực hiện sau khi xác minh không còn deployment, job, incident hoặc dependency tham chiếu.

Một quy trình rollback đáng tin cậy bắt đầu bằng release record đầy đủ, chạy preflight trước khi thay đổi production, triển khai phiên bản đích, xác minh health và business outcome, rồi ghi nhận side effect còn tồn tại. Nếu dữ liệu, credential hoặc dependency không còn tương thích, rollforward có thể là lựa chọn an toàn hơn. Khi artifact, cấu hình và tài nguyên được quản lý cùng nhau, nhóm có thể đưa ra quyết định phục hồi nhanh mà vẫn kiểm soát được tính toàn vẹn và bảo mật của hệ thống.

