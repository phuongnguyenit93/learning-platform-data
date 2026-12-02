# Phân loại lỗi gói, cấu hình, phụ thuộc, hạ tầng và định tuyến

Một lần triển khai có thể thất bại ở nhiều lớp. Artifact có thể sai hoặc không khởi chạy được; cấu hình có thể thiếu hay trỏ nhầm môi trường; database hoặc dịch vụ phụ thuộc có thể không sẵn sàng; node có thể thiếu tài nguyên; ingress, load balancer hoặc DNS có thể đưa request tới sai đích. Những triệu chứng ban đầu thường giống nhau: ứng dụng không truy cập được, readiness không đạt, request timeout hoặc error rate tăng.

Để xử lý nhanh và tránh sửa sai lớp, nhóm vận hành cần phân loại sự cố dựa trên bằng chứng. Việc đầu tiên là xác định **điều gì đã thay đổi**, **phạm vi nào bị ảnh hưởng**, **request/workload dừng ở lớp nào** và **trạng thái thực tế của hệ thống đích**. Sau đó mới chọn hành động như sửa cấu hình, thay artifact, khôi phục dependency, điều chỉnh capacity, sửa routing hoặc kích hoạt phục hồi.

## 1. Nhìn triển khai như một chuỗi lớp

Một ứng dụng thường đi qua nhiều lớp từ lúc được đóng gói tới khi người dùng nhận được phản hồi:

1. **Artifact/package:** image, binary, package, chart hoặc bundle được tạo và phân phối.
2. **Configuration/secrets:** biến môi trường, config file, secret reference, feature flag và manifest.
3. **Runtime:** process, container, entrypoint, permission, filesystem và runtime library.
4. **Dependencies:** database, cache, queue, identity provider, API đối tác và storage.
5. **Infrastructure/platform:** node, cluster, CPU, memory, disk, network, scheduler và control plane.
6. **Routing/traffic:** DNS, ingress, service discovery, load balancer, gateway, firewall và policy định tuyến.
7. **Application behavior:** readiness, request handling, background job và kết quả nghiệp vụ.

Các lớp có quan hệ phụ thuộc. Ví dụ, Pod ở trạng thái `Pending` thường cần kiểm tra scheduler, capacity, quota hoặc volume; container đã chạy nhưng readiness fail có thể liên quan tới cấu hình, dependency hoặc lỗi ứng dụng. Một lỗi DNS có thể khiến dependency không kết nối được dù database vẫn healthy. Phân loại theo nơi triệu chứng xuất hiện giúp thu hẹp phạm vi, nhưng nguyên nhân gốc có thể nằm ở lớp trước đó.

## 2. Phân biệt triệu chứng, nguyên nhân trực tiếp và nguyên nhân gốc

Không nên coi thông báo đầu tiên là nguyên nhân cuối cùng.

- **Triệu chứng:** điều quan sát được, chẳng hạn HTTP 503, Pod restart, readiness fail hoặc rollout timeout.
- **Nguyên nhân trực tiếp:** thành phần gần nhất tạo ra triệu chứng, chẳng hạn ingress không có healthy backend.
- **Nguyên nhân gốc:** thay đổi hoặc điều kiện khiến thành phần đó hoạt động sai, chẳng hạn image mới không mở đúng port nên readiness probe thất bại.

Ví dụ: người dùng nhận 502; ingress báo upstream connection refused; Pod có IP nhưng process không listen trên port được khai báo; log container cho thấy ứng dụng đọc `PORT=8081` trong khi manifest/probe cấu hình `8080`. Sửa ingress có thể che triệu chứng trong một số trường hợp, nhưng nguyên nhân nằm ở hợp đồng cấu hình giữa ứng dụng và workload.

Trong incident record, ghi riêng triệu chứng, bằng chứng, giả thuyết và nguyên nhân đã xác nhận. Không biến giả thuyết đầu tiên thành kết luận chỉ vì nó phù hợp với một log.

## 3. Bắt đầu bằng phạm vi ảnh hưởng và mốc thay đổi

Trước khi đi sâu vào log, hãy xác định sự cố ảnh hưởng tới đâu:

- Toàn bộ service hay chỉ một endpoint, job hoặc loại giao dịch?
- Tất cả region/cluster hay chỉ một target?
- Tất cả phiên bản hay chỉ artifact mới?
- Tất cả người dùng hay một tenant/cohort/canary group?
- Chỉ request mới hay cả background worker, queue và batch?
- Bắt đầu trước hay sau thời điểm deploy, config update, migration hoặc traffic switch?

Đối chiếu thời điểm lỗi với deployment marker và change record. Lấy `release_id`, `deployment_id`, `execution_id`, artifact digest, source revision, config revision và rollout phase. Nếu sự cố bắt đầu trước deployment hoặc xuất hiện đồng thời ở phiên bản cũ và mới, cần mở rộng điều tra sang dependency hoặc hạ tầng dùng chung.

Không nên kết luận “do release mới” chỉ vì lỗi xảy ra sau release. Tương quan thời gian giúp ưu tiên giả thuyết; log, trace, metric theo version và kiểm tra trạng thái thực tế mới giúp xác nhận.

## 4. Phân loại lỗi theo lớp

Bảng dưới đây là điểm bắt đầu để định hướng điều tra:

| Lớp | Dấu hiệu thường gặp | Bằng chứng cần thu thập | Hướng xử lý ban đầu |
|---|---|---|---|
| Artifact/package | Pull thất bại, digest không khớp, process crash ngay khi start, thiếu file/library | Image digest, signature, provenance, build log, entrypoint và container log | Xác minh nguồn gói, dùng artifact đã kiểm thử hoặc build lại từ nguồn tin cậy |
| Configuration/secrets | Thiếu biến, sai endpoint/port, parse config lỗi, authentication thất bại | Config revision, schema validation, secret reference/version, startup log | Khôi phục config hợp lệ, sửa mapping hoặc secret reference theo quyền được cấp |
| Dependency | Connection refused/timeout, TLS/auth lỗi, pool cạn, queue lag | Dependency health, trace, connection metric, error code và network path | Xác định dependency nào lỗi, kiểm tra tương thích và khả năng phục hồi |
| Infrastructure/platform | Pod Pending, OOMKilled, disk pressure, node NotReady, quota hoặc volume lỗi | Scheduler events, node condition, resource metric, quota và storage events | Khôi phục capacity/platform hoặc điều chỉnh resource theo bằng chứng |
| Routing/traffic | 404/502/503, DNS sai, target unhealthy, traffic vào phiên bản cũ/sai vùng | DNS answer, route/config revision, target health, ingress/gateway log | Kiểm tra hostname, port, selector, target group, policy và propagation |
| Application/data | Request trả thành công nhưng kết quả sai, migration mismatch, duplicate hoặc missing data | Business metric, audit record, DB state, message và invariant | Dừng tác động có hại, khoanh vùng dữ liệu và chọn rollback/roll-forward/compensation |

Một sự cố có thể thuộc nhiều lớp. Ví dụ, secret hết hạn làm ứng dụng không kết nối database; dependency health nhìn từ ứng dụng là fail, nhưng nguyên nhân là cấu hình/credential. Hãy ghi lớp triệu chứng và lớp nguyên nhân riêng khi chúng khác nhau.

## 5. Lỗi artifact và package

Artifact lỗi thường biểu hiện ngay ở giai đoạn pull, unpack, load hoặc khởi chạy process.

### Dấu hiệu

- Image không pull được hoặc registry trả `manifest unknown`, `unauthorized` hay lỗi rate limit.
- Digest thực tế khác digest đã được phê duyệt.
- Container thoát ngay sau khi khởi động (`CrashLoopBackOff` có thể là trạng thái quan sát ở Kubernetes, không phải nguyên nhân).
- Binary báo sai kiến trúc CPU, thiếu shared library hoặc không tìm thấy executable.
- Entrypoint/CMD sai, file không có quyền thực thi hoặc đường dẫn làm việc không đúng.
- Artifact chạy được ở local nhưng không chạy trong runtime target do khác base image, ABI hoặc dependency.

### Kiểm tra

1. Đối chiếu image/package digest thực tế với release manifest.
2. Xác minh chữ ký, signer và provenance nếu pipeline yêu cầu.
3. Kiểm tra registry, repository, tag/digest và quyền pull của workload identity.
4. Đọc log khởi động, exit code, signal kết thúc và sự kiện runtime.
5. Kiểm tra kiến trúc image, entrypoint, user, file permission và thư viện runtime.
6. So sánh artifact đang chạy với artifact đã test trên staging.

Nếu digest không khớp hoặc nguồn gói không xác minh được, không tiếp tục triển khai gói đó. Có thể quay về digest đã được xác minh hoặc build lại từ source revision được duyệt, sau đó chạy lại các gate cần thiết. Không sửa bằng cách đổi tag trỏ tới nội dung không rõ nguồn gốc.

## 6. Lỗi cấu hình và secrets

Cấu hình là một phần của trạng thái triển khai. Cùng một artifact có thể hoạt động ở staging nhưng lỗi ở production do endpoint, port, feature flag, resource setting hoặc secret reference khác nhau.

### Dấu hiệu

- Process báo thiếu biến môi trường hoặc không parse được file cấu hình.
- Ứng dụng kết nối nhầm database, region, bucket hoặc API endpoint.
- `401`/`403` do credential, audience, scope hoặc role sai.
- TLS handshake fail do certificate, CA bundle hoặc hostname không khớp.
- Probe kiểm tra port/path khác với port/path mà ứng dụng thực sự mở.
- Feature flag bật ở nhóm không dự kiến hoặc config propagation chưa hoàn tất.

### Kiểm tra

- Xác định config revision và secret reference/version được áp dụng cho từng target.
- Kiểm tra schema, kiểu dữ liệu, required field và giá trị mặc định.
- So sánh khác biệt giữa môi trường bằng diff đã loại bỏ secret value.
- Xác minh service account/role có quyền đọc secret reference.
- Kiểm tra thời hạn certificate/token và audience/issuer nếu dùng identity token.
- Đối chiếu application port, container port, service port và probe port.

Không in secret value vào log để chẩn đoán. Nếu nghi ngờ secret đã lộ, xử lý theo quy trình credential incident: giới hạn truy cập, đánh giá phạm vi, rotate/revoke và cập nhật reference. Khi khôi phục cấu hình, dùng revision đã xác minh và ghi nhận thay đổi; tránh sửa trực tiếp không có audit.

## 7. Lỗi dependency và tích hợp

Ứng dụng có thể khởi động bình thường nhưng không phục vụ được request vì dependency không sẵn sàng hoặc hợp đồng giao tiếp thay đổi.

Các dependency thường gặp:

- Database: kết nối, authentication, schema, connection pool, lock hoặc replication lag.
- Cache: timeout, memory pressure, eviction, serialization không tương thích hoặc cluster unavailable.
- Message broker: authentication, topic/queue thiếu, consumer lag, partition hoặc ACK failure.
- Identity provider: token endpoint, JWKS, issuer, audience, scope hoặc certificate.
- API đối tác: rate limit, timeout, payload/schema thay đổi hoặc lỗi theo vùng.
- Object storage/search: quyền, bucket/index, endpoint, consistency và quota.

### Phương pháp cô lập

1. Dùng trace để xác định span dependency nào tạo latency hoặc error.
2. Kiểm tra log và metric của cả caller lẫn dependency nếu có quyền truy cập.
3. Xác minh DNS, route, TLS và identity trước khi kết luận dependency down.
4. So sánh phiên bản dependency và contract với phiên bản ứng dụng.
5. Kiểm tra connection pool, retry, circuit breaker và timeout.
6. Xác định lỗi có tác động tới phiên bản cũ/control hay chỉ phiên bản mới.

Nếu dependency dùng chung đang lỗi, rollback ứng dụng có thể không giải quyết được vấn đề. Tạm dừng rollout, bảo vệ capacity còn lại và phối hợp owner dependency. Nếu contract mới không tương thích, cần chọn adapter, roll-forward hoặc quay lại producer/consumer theo thứ tự an toàn.

## 8. Lỗi hạ tầng và nền tảng thực thi

Lỗi hạ tầng thường biểu hiện ở scheduler, node, storage, quota hoặc control plane. Ứng dụng có thể hoàn toàn đúng nhưng không có đủ điều kiện để chạy.

| Dấu hiệu | Nơi cần kiểm tra | Ví dụ nguyên nhân |
|---|---|---|
| Workload `Pending` | Scheduler events, node allocatable, taint, affinity, quota | Không đủ CPU/memory, node selector không khớp |
| `OOMKilled` | Memory limit, working set, restart history | Limit quá thấp hoặc memory leak |
| `DiskPressure`/ephemeral storage lỗi | Node disk, image cache, log và ephemeral request | Node hết dung lượng hoặc workload ghi quá nhiều |
| Volume attach/mount fail | PVC/PV events, storage class, topology, CSI driver | Zone mismatch, volume đang attach nơi khác, quyền hoặc driver lỗi |
| Node `NotReady` | Kubelet, runtime, network plugin, node condition | Node mất kết nối, runtime hoặc CNI lỗi |
| Control plane/API unavailable | API server, controller, admission, quota service | Nền tảng quản lý không xử lý được request |
| Autoscaler không mở rộng | Pending reason, quota cloud, node group limit | Hết quota hoặc cấu hình pool không phù hợp |

Chẩn đoán phải phân biệt lỗi scheduling với lỗi sau khi container đã chạy. Với Kubernetes, `kubectl describe pod` và Events thường cung cấp lý do Pending; `kubectl logs` và `kubectl logs --previous` giúp kiểm tra process đã chạy hoặc container trước đó đã crash. Cần dùng đúng namespace, context và quyền truy cập.

Không tăng CPU/memory hoặc replica một cách tùy tiện. Kiểm tra node capacity, quota, limit range, request/limit, autoscaler và tác động tới workload khác trước khi điều chỉnh.

## 9. Lỗi định tuyến và phân phối traffic

Routing là lớp đưa request từ client tới workload. Ứng dụng và Pod có thể healthy nhưng người dùng vẫn không truy cập được nếu DNS, ingress, gateway hoặc load balancer cấu hình sai.

Các lỗi phổ biến:

- DNS record trỏ nhầm IP/endpoint hoặc resolver còn cache giá trị cũ.
- Hostname/path/method không khớp route.
- Ingress/Gateway trỏ sai service, port hoặc namespace.
- Service selector không chọn được Pod hoặc chọn nhầm Pod phiên bản cũ.
- Target group/load balancer đánh dấu backend unhealthy.
- Firewall, security group, network policy hoặc service mesh chặn kết nối.
- TLS certificate không khớp hostname hoặc chain không được tin cậy.
- Weighted routing/traffic split chưa được áp dụng đồng đều.
- Sticky session, connection draining hoặc DNS TTL làm client tiếp tục đi tới target cũ.

### Trình tự kiểm tra

1. Xác minh hostname phân giải ra địa chỉ nào từ góc nhìn client và trong cluster.
2. Kiểm tra TLS/SNI, certificate và HTTP response.
3. Kiểm tra route match, gateway/ingress config revision và backend service.
4. Kiểm tra selector/endpoints/target health và port mapping.
5. Thử truy cập trực tiếp service hoặc Pod từ network path được phép để cô lập routing.
6. Kiểm tra policy mạng, firewall, mesh sidecar và propagation/cache.
7. Đối chiếu traffic weight thực tế với deployment marker.

Không nên khắc phục 502 bằng cách tăng timeout trước khi xác định upstream có nhận kết nối hay không. Timeout dài hơn có thể làm tăng số request treo và áp lực lên hệ thống khi backend không healthy.

## 10. Lỗi ứng dụng và dữ liệu sau khi workload đã sẵn sàng

Readiness đạt chỉ chứng minh probe đã thỏa điều kiện được cấu hình. Nó không đảm bảo mọi luồng nghiệp vụ đều đúng.

Dấu hiệu cần kiểm tra:

- Request trả 2xx nhưng ghi dữ liệu sai hoặc thiếu.
- Một endpoint hoặc tenant lỗi trong khi metric tổng thể bình thường.
- Message bị xử lý trùng, bỏ sót hoặc tăng dead-letter.
- Background job chạy đồng thời ở cả phiên bản cũ và mới.
- Migration hoàn tất nhưng code cũ không đọc được dữ liệu mới.
- Tỷ lệ thanh toán/đơn hàng thành công giảm dù service availability ổn định.

Khi có lỗi dữ liệu, dừng hoặc giới hạn writer gây tác động, bảo toàn audit/log và xác định phạm vi trước khi chạy migration ngược hay restore. Phân biệt rollback code, roll-forward và compensation. Không dùng rollback image như cách duy nhất để khôi phục dữ liệu đã bị thay đổi.

## 11. Quy trình triage ban đầu

Triage là quá trình thu thập đủ thông tin để xác định mức độ, phạm vi và hướng xử lý ưu tiên. Một trình tự thực tế:

1. **Xác nhận sự cố:** triệu chứng, thời điểm bắt đầu, người dùng/luồng bị ảnh hưởng và mức độ nghiêm trọng.
2. **Bảo vệ hệ thống:** dừng tăng traffic hoặc rollout nếu cần; không tạo thêm thay đổi làm khó điều tra.
3. **Ghi nhận release context:** deployment ID, artifact digest, config revision, target và phase.
4. **Phân loại lớp:** package, config, dependency, infrastructure, routing hay application/data.
5. **Kiểm tra phạm vi:** theo version, region, endpoint, tenant và control group.
6. **Thu thập bằng chứng:** Events, logs, metrics, traces, deployment marker và trạng thái hệ thống đích.
7. **Đặt giả thuyết có thể kiểm chứng:** nêu bằng chứng ủng hộ và dữ liệu cần để bác bỏ.
8. **Chọn containment:** pause, giảm traffic, tắt feature flag, cô lập target hoặc dừng writer theo kế hoạch.
9. **Chọn remediation/recovery:** sửa đúng lớp, rollback, roll-forward hoặc phục hồi dữ liệu.
10. **Xác minh và ghi nhận:** kiểm tra runtime, nghiệp vụ, dữ liệu và trạng thái cuối.

Nếu có nguy cơ mất dữ liệu, truy cập trái phép hoặc ảnh hưởng diện rộng, ưu tiên containment và gọi incident owner/on-call theo quy trình của tổ chức. Không chờ hoàn tất phân loại chi tiết mới thực hiện hành động bảo vệ đã được phê duyệt.

## 12. Thu thập bằng chứng mà không làm thay đổi trạng thái

Trong giai đoạn đầu, ưu tiên thao tác read-only để xác định hiện trạng. Những lệnh hoặc thao tác sửa đổi có thể làm mất dấu nguyên nhân hoặc tạo thêm lỗi.

Ví dụ trong Kubernetes (thay namespace/context theo môi trường đã được phê duyệt):

```bash
kubectl get pods -n production -o wide
kubectl describe pod <pod-name> -n production
kubectl get events -n production --sort-by=.lastTimestamp
kubectl logs <pod-name> -n production --all-containers=true --tail=200
kubectl logs <pod-name> -n production --previous --tail=200
kubectl get deploy,rs,svc,endpoints -n production
```

Các lệnh này là ví dụ đọc trạng thái; quyền và tài nguyên thực tế có thể khác. Tránh đưa output chứa secret hoặc dữ liệu cá nhân vào ticket/chat công khai. Lưu timestamp, context, namespace và command đã dùng để bằng chứng có thể được diễn giải đúng.

Đối với môi trường không dùng Kubernetes, lấy trạng thái tương đương từ orchestrator, service manager, load balancer, registry, cloud control plane hoặc hệ thống giám sát đang vận hành.

## 13. Xác định mức độ nghiêm trọng và ưu tiên phản ứng

Mức độ nghiêm trọng nên dựa trên tác động thực tế, không chỉ loại lỗi kỹ thuật.

| Mức độ | Tác động minh họa | Phản ứng |
|---|---|---|
| Critical | Mất dữ liệu, sai giao dịch diện rộng, rò rỉ quyền, toàn bộ dịch vụ trọng yếu ngừng | Kích hoạt incident process, containment ngay, điều phối owner và cập nhật liên tục |
| High | Một vùng/luồng quan trọng không phục vụ, SLO burn nhanh, rollout gây ảnh hưởng đáng kể | Pause rollout, điều tra ưu tiên cao, chuẩn bị recovery |
| Medium | Một phần chức năng/tenant bị ảnh hưởng, có workaround và phạm vi giới hạn | Giữ rollout, khoanh vùng, sửa có kiểm soát |
| Low | Lỗi không ảnh hưởng người dùng hoặc chỉ ở môi trường không production | Ghi nhận, xử lý theo quy trình, ngăn promote nếu gate bắt buộc fail |

Phân loại có thể thay đổi khi có bằng chứng mới. Một lỗi package ở staging có thể là mức thấp; cùng lỗi đó trong production có thể trở thành mức cao nếu làm toàn bộ service ngừng. Sự cố security/data integrity cần áp dụng tiêu chí riêng ngay cả khi số lượng request lỗi nhỏ.

## 14. Chọn containment trước khi sửa nguyên nhân

Containment giới hạn tác động trong khi nhóm điều tra. Hành động phù hợp phụ thuộc lớp lỗi:

- Artifact nghi ngờ: ngừng promote/deploy digest đó, giữ bằng chứng và xác minh nguồn gói.
- Config sai: pause rollout hoặc khôi phục config revision đã xác minh.
- Dependency lỗi: giảm tải, circuit break hoặc tạm dừng consumer theo runbook.
- Infrastructure thiếu capacity: giữ rollout, bảo vệ workload trọng yếu và điều chỉnh capacity theo policy.
- Routing sai: cô lập route/target bị lỗi hoặc khôi phục routing revision.
- Data corruption: dừng writer hoặc job gây lỗi, bảo toàn audit và dữ liệu liên quan.

Containment cũng cần được ghi thành change event. Nếu việc pause hoặc chuyển traffic tự tạo thay đổi mới, lưu actor, thời gian, target, trạng thái trước/sau và lý do. Tránh thực hiện nhiều thay đổi đồng thời khiến khó biết hành động nào đã cải thiện hoặc làm xấu tình hình.

## 15. Chọn remediation, rollback hay roll-forward

Sau khi xác định nguyên nhân, chọn hành động xử lý theo khả năng tương thích và phạm vi ảnh hưởng:

| Nguyên nhân đã xác nhận | Remediation có thể phù hợp | Điểm phải xác minh |
|---|---|---|
| Artifact sai hoặc bị hỏng | Quay về digest đã xác minh hoặc build lại từ source tin cậy | Signature/provenance, test evidence và digest thực tế |
| Config/secret reference sai | Khôi phục config revision hoặc cập nhật reference đúng | Secret không bị lộ, quyền và propagation |
| Dependency unavailable | Khôi phục dependency hoặc giảm tải caller | Shared impact, retry storm, backlog và data consistency |
| Capacity/quota thiếu | Điều chỉnh request/limit, node pool hoặc quota theo kế hoạch | Headroom, cost, quota và ảnh hưởng workload khác |
| Routing sai | Sửa route/selector/target hoặc khôi phục revision trước | DNS/cache propagation, connection draining và traffic split |
| Code mới có lỗi nhưng dữ liệu tương thích | Rollback code/traffic | Schema, writer, queue và side effect |
| Dữ liệu mới không tương thích code cũ | Roll-forward hoặc migration sửa chữa | Backup, reconciliation, compatibility và approval |

Không chọn rollback chỉ vì đó là hành động quen thuộc. Nếu dependency dùng chung lỗi, rollback có thể không có tác dụng. Nếu schema đã phá vỡ tương thích, rollback code có thể làm ứng dụng không khởi động. Nếu artifact không xác minh được nguồn gốc, cần ngăn phát hành và bảo toàn evidence thay vì chỉ đổi tag.

## 16. Xác minh sau khi xử lý

Một incident chỉ có thể được xem là phục hồi khi trạng thái hệ thống và kết quả người dùng đã được xác minh. Việc lệnh sửa chạy thành công hoặc Pod chuyển sang `Running` chưa đủ.

Kiểm tra sau remediation:

- Workload chạy đúng artifact digest và config revision dự kiến.
- Replica/target đạt readiness và không restart bất thường.
- DNS, routing, TLS và backend target hoạt động đúng.
- Dependency kết nối được; pool, queue lag và retry trở về ngưỡng chấp nhận.
- Error rate, latency, throughput và saturation ổn định qua cửa sổ quan sát.
- Smoke test và luồng nghiệp vụ trọng yếu đạt.
- Data invariant, duplicate/missing record và message backlog đã được đối soát.
- Không còn writer, job hoặc route cũ tạo tác động ngoài ý muốn.
- Alert đã được xử lý hoặc chuyển về trạng thái theo dõi bình thường.

Ghi thời điểm phục hồi, release/deployment ID, hành động đã làm, bằng chứng và việc còn mở. Nếu chỉ phục hồi một phần, biểu diễn trạng thái partial và giữ owner cho các phần chưa xử lý.

## 17. Ghi nhận incident timeline và change evidence

Timeline giúp tái dựng sự kiện theo thứ tự và liên kết quyết định với trạng thái thực tế.

Một incident record nên có:

- Thời điểm phát hiện, thời điểm bắt đầu ảnh hưởng ước tính và thời điểm phục hồi.
- Service, environment, region, tenant/cohort và luồng nghiệp vụ bị ảnh hưởng.
- Release ID, deployment ID, artifact digest, source revision và config revision.
- Các marker deploy, config change, migration, traffic switch, pause và rollback.
- Triệu chứng, mức độ nghiêm trọng và metric/SLO bị ảnh hưởng.
- Giả thuyết, bằng chứng xác nhận/bác bỏ và nguyên nhân gốc nếu đã xác định.
- Hành động containment/remediation, actor và trạng thái trước/sau.
- Quyết định approval hoặc ngoại lệ đã áp dụng.
- Kết quả verification và các việc cần theo dõi tiếp.

Giữ log/trace có liên quan theo thời gian và ID tương quan. Không sửa/xóa marker gốc để làm timeline trông đơn giản hơn; nếu phát hiện thông tin sai, thêm correction event có tham chiếu tới sự kiện ban đầu.

## 18. Ví dụ: rollout thất bại do cấu hình port không khớp

Giả sử `catalog-api` được deploy thành công về mặt orchestration, nhưng readiness probe liên tục fail và ingress trả 503.

Quá trình phân loại:

1. Marker cho biết artifact digest mới đã được áp dụng lúc 10:05 UTC.
2. Pod ở trạng thái `Running` nhưng `Ready=0`; Events cho thấy probe không kết nối được port `8080`.
3. Container log cho thấy ứng dụng đang listen trên port `8081` do config revision mới đặt `APP_PORT=8081`.
4. Service target/probe vẫn dùng port `8080`; ingress không có backend ready.
5. Nhóm xác nhận đây là lỗi hợp đồng cấu hình/port giữa app và manifest, không phải database hoặc node capacity.
6. Pause rollout, khôi phục config revision tương thích hoặc sửa service/probe theo thiết kế đã duyệt.
7. Xác minh readiness, truy cập qua ingress, error rate và smoke test.
8. Ghi config change marker, deployment result và nguyên nhân đã xác nhận.

Ví dụ cho thấy `Pod Running` không chứng minh service sẵn sàng. Cần theo dõi từ process tới service routing và đường truy cập của người dùng.

## 19. Ví dụ: lỗi routing trong khi ứng dụng và dependency vẫn healthy

Giả sử sau một lần deploy, một region trả 502 nhưng các Pod đều ready và database hoạt động bình thường.

Nhóm kiểm tra:

1. Metric cho thấy lỗi chỉ tập trung ở region `ap-southeast-1`.
2. Trace cho thấy request không tới application span.
3. Ingress log ghi upstream endpoint không còn tồn tại.
4. Service selector được cập nhật theo label mới của Deployment, nhưng label trên Pod không khớp.
5. Các region khác vẫn dùng selector cũ nên không bị ảnh hưởng.
6. Nhóm khôi phục selector/route revision đã xác minh, kiểm tra endpoint list và target health.
7. Xác minh request qua gateway, TLS, error rate và traffic phân bố đúng.

Trong tình huống này, rollback toàn bộ artifact có thể không cần thiết nếu code và dependency đúng. Remediation nên tập trung vào route/selector và giữ nguyên artifact đã xác minh.

## 20. Những sai lầm thường gặp

- **Sửa lớp đầu tiên có cảnh báo:** log ingress có thể báo upstream lỗi nhưng nguyên nhân nằm ở Pod, config hoặc dependency.
- **Coi trạng thái Running là healthy:** readiness, routing và nghiệp vụ có thể vẫn lỗi.
- **Đổ lỗi cho release chỉ vì lỗi xuất hiện sau deploy:** dependency hoặc hạ tầng dùng chung có thể đã thay đổi.
- **Chỉ xem metric tổng:** lỗi ở một region, version, endpoint hoặc tenant bị che khuất.
- **Đổi tag để lấy artifact khác mà không xác minh digest:** có thể triển khai nội dung không rõ nguồn gốc.
- **In secret để kiểm tra cấu hình:** tạo thêm sự cố lộ credential.
- **Tăng timeout để che lỗi upstream:** làm request treo lâu và tăng tải.
- **Tăng replica khi chưa kiểm tra quota/capacity:** tạo thêm Pending Pod hoặc ảnh hưởng workload khác.
- **Rollback code mà bỏ qua migration/message:** phiên bản cũ có thể không hiểu dữ liệu hiện tại.
- **Thực hiện nhiều thay đổi cùng lúc:** mất khả năng xác định hành động nào giải quyết nguyên nhân.
- **Không lưu trạng thái một phần:** bỏ sót target đã cập nhật hoặc side effect đã xảy ra.
- **Đóng incident khi chỉ probe đã xanh:** bỏ qua smoke test, business outcome và data reconciliation.

## 21. Checklist phân loại và xử lý sự cố triển khai

**Xác định phạm vi**

- [ ] Đã ghi thời điểm, triệu chứng, mức độ và luồng người dùng bị ảnh hưởng.
- [ ] Đã xác định service, version, region, cluster, endpoint và cohort liên quan.
- [ ] Đã lấy release/deployment/execution ID, artifact digest và config revision.
- [ ] Đã đối chiếu với deployment marker và các thay đổi cùng thời điểm.

**Phân loại theo lớp**

- [ ] Artifact/package đã được xác minh digest, chữ ký, nguồn và entrypoint.
- [ ] Config/secrets có revision, schema, endpoint, port và quyền đúng.
- [ ] Dependency được kiểm tra về health, contract, network, TLS và authentication.
- [ ] Infrastructure được kiểm tra về scheduling, capacity, quota, node và storage.
- [ ] Routing được kiểm tra từ DNS tới gateway, service, endpoint và target health.
- [ ] Application/data được kiểm tra bằng log, trace, business metric và invariant.

**Containment và phục hồi**

- [ ] Rollout đã pause hoặc giới hạn traffic nếu phạm vi lỗi còn chưa rõ.
- [ ] Bằng chứng read-only đã được thu thập trước thay đổi sửa chữa khi có thể.
- [ ] Hành động remediation/rollback/roll-forward phù hợp với nguyên nhân đã xác nhận.
- [ ] Data compatibility, side effect, queue và background job đã được đánh giá.
- [ ] Thay đổi có actor, approval, timestamp và trạng thái trước/sau.

**Xác minh và đóng sự cố**

- [ ] Workload, routing và dependency đạt trạng thái mong muốn.
- [ ] Metric/SLO ổn định qua cửa sổ quan sát phù hợp.
- [ ] Smoke test và business verification đạt.
- [ ] Dữ liệu, message và side effect đã được đối soát.
- [ ] Incident timeline, root cause/evidence và follow-up owner đã được ghi nhận.

Phân loại sự cố triển khai hiệu quả bắt đầu từ phạm vi ảnh hưởng và trạng thái thực tế, sau đó lần theo các lớp artifact, cấu hình, dependency, hạ tầng, routing và ứng dụng/dữ liệu. Hãy dùng bằng chứng để phân biệt triệu chứng với nguyên nhân, containment để giới hạn tác động và verification để xác nhận phục hồi. Khi mỗi thay đổi được liên kết với artifact digest, config revision và incident timeline, nhóm có thể xử lý đúng lớp, giảm thao tác thử-sai và cải thiện độ tin cậy của các lần phát hành sau.
