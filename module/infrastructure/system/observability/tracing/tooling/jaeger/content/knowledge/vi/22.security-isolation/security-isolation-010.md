# Quyền đọc trace, quyền ghi trace và quyền quản trị kho dữ liệu

Trong một hệ thống Jaeger v2, nhiều nhóm cần truy cập cùng dữ liệu truy vết nhưng không nên có cùng quyền. Ứng dụng và Collector cần gửi span; kỹ sư vận hành cần tìm và đọc trace; quản trị viên storage cần tạo index, quản lý mapping, retention, snapshot và khôi phục dữ liệu. Nếu dùng chung một tài khoản có toàn quyền, một lỗi cấu hình hoặc credential bị lộ có thể cho phép ứng dụng đọc trace của dịch vụ khác, xóa dữ liệu hoặc thay đổi chính sách lưu trữ.

Thiết kế an toàn cần tách ít nhất ba miền quyền: **ghi trace**, **đọc trace** và **quản trị kho dữ liệu**. Jaeger tiếp nhận và truy vấn trace; OpenSearch/Elasticsearch hoặc backend khác lưu dữ liệu; Kubernetes và gateway bảo vệ đường mạng, danh tính workload và secret. Mỗi lớp cần thực thi phần quyền thuộc trách nhiệm của nó. Không nên giả định việc bật authentication ở storage tự động bảo vệ mọi API của Jaeger, hoặc Jaeger UI tự cung cấp RBAC chi tiết nếu bản triển khai chưa có lớp authorization tương ứng.

Bài viết trình bày mô hình phân quyền, luồng xác thực OTLP, quyền của Query, quyền quản trị storage, cách áp dụng least privilege trên Kubernetes, kiểm soát tenant và audit, cùng quy trình kiểm chứng để đảm bảo người dùng chỉ thực hiện được thao tác được giao.

## 1. Tách ba miền quyền

Ba nhóm quyền chính có mục tiêu khác nhau:

- **Trace writer:** ứng dụng, agent hoặc Collector gửi span qua OTLP; cần quyền gửi dữ liệu tới receiver và ghi vào storage thông qua pipeline.
- **Trace reader:** kỹ sư, SRE hoặc hệ thống điều tra sự cố tìm kiếm trace, xem span và service dependency; cần quyền gọi Query API/UI và đọc dữ liệu tương ứng.
- **Storage administrator:** quản trị index, shard, mapping, template, lifecycle policy, snapshot, restore, cluster setting và role; cần quyền quản trị backend theo phạm vi được giao.

```mermaid
flowchart TB
    APP["Ứng dụng / SDK"] -->|OTLP với danh tính writer| GW["Gateway / Collector"]
    GW -->|Storage credential ghi| STORE["OpenSearch / Elasticsearch"]
    USER["Kỹ sư / SRE"] -->|Danh tính reader| AUTH["Proxy / Query API"]
    AUTH --> QUERY["Jaeger Query"]
    QUERY -->|Credential chỉ đọc| STORE
    ADMIN["Storage administrator"] -->|Tài khoản quản trị tách biệt| STORE
```

Tách quyền giúp giới hạn ảnh hưởng khi credential bị lộ. Nếu ứng dụng chỉ có thể gửi OTLP tới Collector, nó không cần biết password storage. Nếu kỹ sư chỉ cần đọc trace, họ không cần quyền ghi document hoặc xóa index. Nếu quản trị viên storage cần thay đổi mapping, họ không nên dùng cùng credential mà Query đang sử dụng.

Trong một số kiến trúc, Collector ghi storage trực tiếp. Trong kiến trúc có Kafka, Collector ghi message vào Kafka và Ingester mới ghi vào storage. Khi đó phải tách thêm quyền producer Kafka, consumer Kafka và storage writer. Mỗi credential chỉ được dùng cho đúng hop của pipeline.

## 2. Xác thực và phân quyền là hai việc khác nhau

**Authentication (xác thực)** trả lời danh tính của caller: ai đang gửi request? Ví dụ, OTLP request đến từ workload checkout, kỹ sư đăng nhập bằng OIDC hoặc process quản trị dùng client certificate.

**Authorization (phân quyền)** quyết định danh tính đó được làm gì và trên tài nguyên nào. Ví dụ, workload checkout được gửi telemetry tới Collector nhưng không được truy cập Query; nhóm SRE được tìm trace trong tenant commerce nhưng không được xóa index; storage administrator được quản lý index Jaeger nhưng không có quyền quản trị cluster ngoài phạm vi.

TLS mã hóa đường truyền và xác thực server; mTLS còn có thể xác thực client bằng certificate. Tuy nhiên, TLS không tự quyết định người dùng có được đọc hay ghi trace. Cần kết hợp danh tính với policy ở gateway, Query/API và storage.

Một luồng an toàn cần trả lời rõ:

1. Caller là workload hay con người?
2. Danh tính được xác minh bằng token, certificate, OIDC session hay cơ chế nào?
3. Policy nào ánh xạ danh tính sang role?
4. Role được phép gọi endpoint nào?
5. Storage backend có kiểm tra lại quyền hay chỉ tin credential của Query/Collector?
6. Log nào ghi nhận thao tác và người thực hiện?

Không dùng một shared secret cho tất cả ứng dụng nếu có thể cấp danh tính riêng theo workload. Credential dùng chung làm mất khả năng thu hồi từng service và khó xác định nguồn request trong audit.

## 3. Quyền ghi trace qua OTLP

Ứng dụng thường gửi trace qua OTLP/gRPC hoặc OTLP/HTTP tới Jaeger v2 Collector hoặc OpenTelemetry Collector gateway. Endpoint receiver nên nằm trong mạng nội bộ và chỉ nhận traffic từ các workload được phép.

Quyền writer thường bao gồm:

- Kết nối tới đúng OTLP endpoint và port.
- Xác thực bằng token, mTLS hoặc cơ chế gateway hỗ trợ.
- Gửi trace signal theo protocol được bật.
- Sử dụng quota/rate limit phù hợp với workload.
- Không được gọi Query API nếu không có nhu cầu đọc.
- Không được truy cập trực tiếp OpenSearch/Elasticsearch bằng credential ứng dụng.

Ví dụ biến môi trường minh họa cho ứng dụng:

```text
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.observability.svc:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_SERVICE_NAME=checkout
```

Ví dụ chỉ minh họa endpoint và protocol. Cách truyền token, client certificate hoặc header xác thực phụ thuộc SDK, exporter và gateway. Không đưa token thật vào image, source code, ConfigMap hoặc log. Dùng Secret hoặc workload identity phù hợp với nền tảng.

Nếu Collector receiver không tự hỗ trợ cơ chế xác thực mong muốn, đặt một gateway hoặc proxy có authentication trước receiver. Chỉ mở OTLP endpoint trong phạm vi mạng cần thiết. NetworkPolicy có thể giới hạn namespace/pod nguồn, nhưng policy mạng không thay thế xác thực danh tính ở tầng ứng dụng.

## 4. Writer không nên có quyền truy vấn hoặc quản trị storage

Ứng dụng chỉ cần gửi telemetry. Cấp quyền storage trực tiếp cho ứng dụng làm tăng đáng kể bề mặt tấn công và có thể phá vỡ schema mà Jaeger storage plugin quản lý.

Không nên cấp cho writer:

- Quyền gọi Jaeger Query hoặc đọc trace của service khác.
- Credential OpenSearch/Elasticsearch.
- Quyền tạo/xóa index hoặc sửa mapping.
- Quyền quản trị cluster, snapshot repository hoặc lifecycle policy.
- Quyền đọc dữ liệu trace thô từ backend.
- Quyền thay đổi cấu hình Collector hoặc Secret của workload khác.

Trong mô hình Collector ghi trực tiếp vào storage, credential storage writer chỉ tồn tại trong Collector. Trong mô hình Kafka, Collector chỉ cần quyền produce vào topic; Ingester giữ credential ghi storage. Cách này giảm số workload biết credential backend.

Nếu Collector chạy pipeline cho nhiều tenant, cần xác định cách tenant identity được xác thực và giữ nguyên qua các processor. Không tin một header tenant do client tự đặt nếu gateway không xác minh caller có quyền gửi vào tenant đó. Nếu backend hoặc Jaeger deployment không hỗ trợ isolation theo tenant, không được quảng bá việc thêm tenant header là ranh giới bảo mật hoàn chỉnh.

## 5. Quyền đọc trace qua Jaeger Query và UI

Trace reader cần tìm trace theo service, operation, thời gian, tag hoặc trace ID; sau đó xem span, attributes, events và quan hệ giữa các service. Họ không cần quyền ghi document hoặc thay đổi index.

Một mô hình reader có thể bao gồm:

- Đăng nhập qua OIDC hoặc identity provider của tổ chức.
- Gateway/proxy xác thực session hoặc access token.
- Authorization policy cho phép nhóm hoặc tenant được truy vấn.
- Query service dùng credential backend chỉ đọc.
- Audit ghi nhận danh tính, endpoint, thời điểm và phạm vi truy vấn theo chính sách.

Cần kiểm tra khả năng authorization thực tế của phiên bản Jaeger v2 và cách triển khai UI/API. Jaeger Query cung cấp chức năng truy vấn, nhưng không nên mặc định mọi bản triển khai có RBAC chi tiết theo service, tenant hoặc trace. Nếu core Query không thực thi policy mong muốn, dùng reverse proxy/API gateway hoặc lớp authorization phù hợp trước Query.

Bảo vệ cả UI lẫn API. Chỉ yêu cầu đăng nhập ở trang UI là chưa đủ nếu endpoint API vẫn truy cập trực tiếp được từ mạng người dùng. Kiểm tra các đường truy cập thay thế, port nội bộ, ingress khác và service mesh route. Không expose Query port công khai khi dự định chỉ cho phép truy cập qua gateway đã xác thực.

## 6. Quyền đọc trong OpenSearch và Elasticsearch

Query cần đọc các index mà Jaeger storage plugin sử dụng. Tài khoản backend của Query nên có quyền đọc cần thiết, chẳng hạn search và lấy document trên index prefix Jaeger, cùng các thao tác metadata mà plugin yêu cầu. Không cấp quyền quản trị index nếu Query chỉ phục vụ tìm kiếm.

Quyền đọc thường cần được giới hạn theo:

- Index pattern hoặc alias thuộc Jaeger.
- Tenant hoặc data partition nếu backend thực sự hỗ trợ.
- Các API search/get và metadata cần thiết.
- Không cho phép index, update, delete hoặc quản trị cluster nếu không cần.

Tên quyền cụ thể khác nhau giữa OpenSearch Security và Elasticsearch security theo phiên bản. Hãy tham chiếu đúng tài liệu của backend đang chạy và kiểm thử bằng tài khoản reader. Không sao chép tên role hoặc action từ sản phẩm kia chỉ vì API tương tự.

Lưu ý rằng một Query service dùng chung một backend credential có thể đọc toàn bộ dữ liệu mà credential đó được phép đọc. Nếu người dùng cuối cần phân quyền theo tenant hoặc service, policy phải được thực thi ở Query/gateway hoặc bằng credential/backend role riêng tương ứng. Chỉ ẩn service trong UI hoặc thêm filter phía trình duyệt không phải authorization.

## 7. Quyền ghi của Collector hoặc Ingester vào storage

Storage writer là workload tin cậy hơn ứng dụng. Nó nhận span đã qua pipeline và ghi document theo schema Jaeger. Tài khoản này cần quyền tạo/ghi vào index Jaeger và các thao tác metadata/template mà storage plugin yêu cầu trong quá trình khởi tạo hoặc vận hành.

Nguyên tắc cấp quyền:

- Giới hạn index pattern theo prefix do Jaeger sử dụng.
- Chỉ cấp create/index/bulk hoặc action tương ứng mà plugin thực sự cần.
- Tránh quyền delete index nếu tiến trình ghi không cần quản lý retention.
- Tách quyền tạo template/mapping khỏi quyền ghi runtime nếu có thể.
- Không cấp cluster-admin cho tài khoản ứng dụng hoặc Collector.
- Kiểm tra quyền khi khởi động và khi index rollover.

Một số storage plugin tự tạo index template hoặc mapping. Nếu tắt quyền quản trị khởi tạo, cần provision template/index bằng quy trình quản trị riêng trước khi Collector chạy. Đây là cách giảm quyền runtime, nhưng phải kiểm thử khi index mới được tạo và khi nâng cấp schema.

Trong kiến trúc Kafka, chỉ Ingester cần storage writer credential. Collector chỉ cần quyền produce topic. Nếu Collector và Ingester cùng chạy một process hoặc cùng dùng Secret, việc tách quyền sẽ yếu đi; hãy tách workload và secret khi yêu cầu bảo mật đòi hỏi.

## 8. Quyền quản trị kho dữ liệu

Storage administrator quản lý vòng đời dữ liệu và độ sẵn sàng của backend. Các quyền có thể bao gồm tạo index template, thay đổi shard/replica, mapping, lifecycle policy, rollover, snapshot, restore, user/role và cluster settings.

Đây là quyền có tác động lớn. Một thao tác xóa index hoặc thay đổi mapping có thể làm mất trace hoặc khiến Jaeger Query không đọc được dữ liệu. Vì vậy:

- Dùng tài khoản quản trị riêng, không dùng credential runtime.
- Bật MFA/SSO nếu nền tảng hỗ trợ.
- Giới hạn nhóm được phép thực hiện thao tác destructive.
- Dùng approval/change management cho xóa index, restore và cluster setting quan trọng.
- Ghi audit log và lưu lịch sử thay đổi.
- Kiểm thử policy, template và restore ở staging.
- Dùng snapshot trước thay đổi có rủi ro.
- Thu hồi quyền tạm thời sau khi hoàn tất công việc.

Quản trị viên Jaeger và quản trị viên storage có thể là hai vai trò khác nhau. Người quản trị Jaeger có thể sửa Collector pipeline hoặc Query deployment; người quản trị storage quản lý cluster, index và snapshot. Không nhất thiết trao quyền Kubernetes cluster-admin cho người cần chỉ cập nhật Jaeger ConfigMap hoặc xem log pod.

## 9. Ma trận quyền tham khảo

| Vai trò | OTLP ingest | Jaeger Query/UI | Storage read | Storage write | Index/cluster admin |
|---|---:|---:|---:|---:|---:|
| Ứng dụng instrument | Có, tới endpoint được cấp | Không mặc định | Không | Không | Không |
| Collector | Nhận từ workload được phép | Không mặc định | Không mặc định | Có, nếu ghi trực tiếp | Không hoặc chỉ quyền khởi tạo tối thiểu |
| Ingester | Không cần nhận từ ứng dụng | Không | Không mặc định | Có, nếu ghi từ Kafka | Không |
| Kỹ sư/SRE reader | Không | Có theo policy | Query credential chỉ đọc | Không | Không |
| Storage operator | Không | Không mặc định | Có | Có khi cần | Có trong phạm vi quản trị |
| Jaeger platform operator | Quản lý endpoint/config | Quản lý deployment/gateway | Theo nhiệm vụ | Theo nhiệm vụ | Không mặc định |

Đây là ma trận khái niệm. Quyền thật phụ thuộc kiến trúc, storage plugin, backend security model và lớp authorization đặt trước Query. Không cấp quyền chỉ vì một role có tên tương ứng; kiểm tra action cụ thể mà tiến trình gọi.

## 10. Phân quyền theo tenant và môi trường

Nếu nhiều team hoặc môi trường dùng chung Jaeger, cần xác định ranh giới dữ liệu. Có thể tách bằng cluster riêng, backend riêng, index prefix, tenant-aware gateway hoặc cơ chế multi-tenancy được storage/plugin hỗ trợ.

Các lựa chọn có mức cô lập khác nhau:

- **Cluster riêng:** ranh giới mạnh hơn, dễ tách quyền và retention nhưng tốn chi phí.
- **Backend tenant/index riêng:** giảm chi phí hơn, nhưng phụ thuộc backend security và cách Jaeger Query chọn tenant.
- **Gateway inject tenant:** có thể phù hợp nếu danh tính được xác thực và tenant mapping do server quyết định.
- **Filter theo service/environment:** hữu ích cho tìm kiếm, nhưng chỉ là bảo mật nếu server thực thi và không cho caller bỏ qua filter.

Không tin giá trị tenant hoặc environment do client gửi mà không kiểm tra. Một ứng dụng không được tự đổi tenant header để ghi vào vùng dữ liệu khác. Tương tự, reader không được tự sửa query parameter để đọc tenant ngoài phạm vi.

Nếu Query chỉ dùng một credential có quyền đọc mọi tenant, lớp gateway phải kiểm tra quyền từng request trước khi chuyển tiếp. Cần xác minh tất cả endpoint API, bao gồm trace lookup, search, service list, operation list và dependency query. Một endpoint phụ không được bảo vệ có thể làm lộ metadata dù trace detail đã được lọc.

## 11. Bảo vệ danh tính workload trên Kubernetes

Kubernetes cung cấp các cơ chế nhận dạng và giới hạn quyền cho workload:

- **ServiceAccount:** danh tính của pod khi gọi Kubernetes API hoặc hệ thống tích hợp.
- **RBAC:** giới hạn quyền ServiceAccount trên Kubernetes resource.
- **NetworkPolicy:** giới hạn pod nào được kết nối tới OTLP, Query và storage.
- **Secret:** phân phối credential, token và certificate.
- **Pod security context:** giới hạn quyền Linux trong container.
- **Workload identity:** có thể cấp danh tính ngắn hạn tới cloud secret manager hoặc hệ thống xác thực nếu cluster hỗ trợ.

Không nhầm Kubernetes RBAC với quyền đọc/ghi trace. ServiceAccount có quyền đọc pod metadata không tự động được quyền truy vấn Jaeger. Ngược lại, storage role không thay thế NetworkPolicy. Cần phối hợp danh tính, authorization và network boundary.

Mỗi workload nên có ServiceAccount riêng nếu cần truy cập API hoặc dùng workload identity. Không dùng default ServiceAccount có quyền rộng cho mọi pod. Tắt automount token nếu workload không cần Kubernetes API và nền tảng cho phép. Nếu Kubernetes attributes processor cần đọc pod metadata, cấp quyền get/list/watch tối thiểu trên resource cần thiết và giới hạn namespace nếu có thể.

## 12. Secret, TLS và credential rotation

Credential storage không nên nằm trong ConfigMap hoặc file được commit vào repository. Dùng Secret được mã hóa at rest, external secret manager hoặc workload identity theo khả năng nền tảng.

Các thực hành cần có:

1. Tách credential writer, reader và administrator.
2. Cấp credential riêng theo môi trường và workload.
3. Dùng TLS tới Collector, gateway, Query và storage khi đường truyền vượt qua ranh giới tin cậy.
4. Dùng mTLS khi cần xác thực workload ở tầng transport.
5. Xác minh CA, hostname và thời hạn certificate.
6. Xoay vòng credential có overlap ngắn để tránh downtime.
7. Thu hồi credential cũ sau khi xác nhận pod đã dùng credential mới.
8. Không log token, password, authorization header hoặc private key.

Khi rotation, cập nhật Secret có thể không làm process reload ngay. Nếu credential được inject qua environment variable, cần rollout pod để nhận giá trị mới. Nếu mount file, kiểm tra component có tự reload hay không; nếu không, cũng cần restart có kiểm soát. Theo dõi authentication failures trong suốt quá trình chuyển đổi.

## 13. Bảo vệ đường Query và API

Jaeger UI thường gọi các API của Query. Bảo vệ cần áp dụng cho toàn bộ request path, không chỉ trang web. Một reverse proxy có thể xác thực OIDC, kiểm tra group claim và chuyển tiếp tới Query nội bộ. Nếu authorization phụ thuộc tenant hoặc service, proxy phải thực thi policy phía server.

Một cấu hình mạng tham khảo:

```mermaid
flowchart TB
    DEV["Kỹ sư / SRE"] --> IDP["Identity provider"]
    IDP --> PROXY["Authenticated gateway"]
    PROXY --> UI["Jaeger UI / Query API"]
    UI --> Q["Jaeger Query"]
    Q -->|Read-only credential| OS["Storage backend"]
    APP["Ứng dụng"] -->|mTLS / token| COL["OTLP Collector"]
    COL -->|Write credential| OS
    ADMIN["Storage admin"] -->|Privileged path + audit| OS
```

Query service nên ở mạng nội bộ; gateway là đường truy cập người dùng được phép. Không expose storage endpoint trực tiếp cho browser hoặc ứng dụng. Nếu cần truy cập nội bộ từ CLI, dùng đường đã xác thực và audit tương đương.

Cần kiểm tra WebSocket, API path phụ, health endpoint và cổng debug. Health endpoint có thể không chứa trace nhưng vẫn tiết lộ trạng thái nội bộ; giới hạn truy cập theo chính sách. CORS không phải authorization và không ngăn client ngoài trình duyệt gọi API.

## 14. Audit và giám sát hành vi truy cập

Audit giúp trả lời ai đã đọc, ghi hoặc thay đổi dữ liệu. Tùy hệ thống, log có thể đến từ identity provider, gateway, Jaeger, Collector, OpenSearch/Elasticsearch và Kubernetes audit.

Nên ghi nhận:

- Danh tính hoặc workload principal.
- Role/group được áp dụng.
- Thời điểm và endpoint được gọi.
- Tenant/index scope nếu có.
- Kết quả cho phép/từ chối.
- Thao tác quản trị và đối tượng bị thay đổi.
- Request/correlation ID để liên kết log giữa các lớp.

Không ghi toàn bộ trace payload vào audit log; trace có thể chứa thông tin nhạy cảm và làm log tăng nhanh. Ghi metadata truy cập vừa đủ, áp dụng retention và quyền đọc audit riêng.

Cảnh báo nên bao gồm authentication failure tăng đột biến, request từ workload không được phép, truy vấn vượt tenant scope, thao tác delete/restore, thay đổi role, truy cập storage trực tiếp và credential dùng từ namespace bất thường. Kết hợp audit backend với Kubernetes audit để xác định ai đã thay Secret, Deployment, NetworkPolicy hoặc Service.

## 15. Kiểm thử quyền bằng positive và negative tests

Không chỉ kiểm tra user hợp lệ có thể truy cập. Cần kiểm tra cả thao tác bị cấm.

| Danh tính thử nghiệm | Thao tác | Kết quả mong đợi |
|---|---|---|
| Writer hợp lệ | Gửi OTLP tới Collector | Thành công |
| Writer hợp lệ | Gọi Query API | Bị từ chối nếu không có quyền đọc |
| Writer hợp lệ | Kết nối trực tiếp storage | Bị chặn hoặc không có credential |
| Reader hợp lệ | Tìm trace trong phạm vi được cấp | Thành công |
| Reader hợp lệ | Ghi document hoặc xóa index | Bị từ chối |
| Reader không thuộc tenant | Truy vấn trace tenant khác | Bị từ chối ở server |
| Query service | Đọc index Jaeger | Thành công |
| Query service | Tạo/xóa index hoặc sửa mapping | Bị từ chối |
| Storage administrator | Quản trị trong phạm vi được giao | Thành công và có audit |
| Workload không được cấp | Gửi OTLP hoặc truy cập Query | Bị chặn |

Dùng tài khoản test riêng, không thử bằng superuser rồi suy ra policy runtime. Kiểm tra cả truy cập qua Service nội bộ, ingress, port-forward và endpoint trực tiếp. Negative test phải xác minh dữ liệu không bị trả về, không chỉ kiểm tra UI ẩn nút.

Sau khi thay đổi role, lặp lại test cho cả API lẫn UI. Nếu policy chỉ được kiểm tra tại gateway, thử truy cập Query từ một pod không đi qua gateway để xác nhận NetworkPolicy thực sự ngăn đường vòng.

## 16. Troubleshooting lỗi phân quyền

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| OTLP trả 401 | Token/certificate thiếu hoặc sai | Kiểm tra issuer, audience, CA và credential của writer |
| OTLP trả 403 | Danh tính hợp lệ nhưng policy không cho phép | Kiểm tra role, namespace, endpoint và quota |
| Collector nhận nhưng storage trả 403 | Storage writer thiếu quyền index/bulk | Kiểm tra backend role và index pattern |
| Query trả 401/403 | Gateway session/token hoặc Query credential sai | Phân biệt lỗi gateway với lỗi backend |
| Reader thấy service nhưng không thấy trace | Policy lọc trace detail hoặc Query/backend scope khác | Kiểm tra endpoint authorization và tenant mapping |
| Reader có thể gọi API trực tiếp | Query port bị expose hoặc thiếu network boundary | Kiểm tra Service type, ingress và NetworkPolicy |
| Collector ghi được mọi index | Writer role quá rộng | Giới hạn index pattern và loại bỏ cluster admin |
| Secret rotation gây gián đoạn | Pod chưa nhận credential mới hoặc backend đã thu hồi credential cũ | Kiểm tra rollout, mounted secret và authentication logs |
| Kubernetes attributes processor lỗi | ServiceAccount thiếu quyền đọc metadata | Kiểm tra RBAC get/list/watch đúng resource |
| Audit không xác định được caller | Dùng shared credential hoặc proxy không chuyển principal | Cấp danh tính riêng và log principal đã xác minh |

Khi xử lý lỗi 403, không cấp quyền administrator để “thử cho chạy”. Xác định chính xác action bị từ chối, index/endpoint liên quan và role cần bổ sung. Sau khi sửa, chạy lại negative test để chắc chắn quyền mới không mở rộng ngoài dự kiến.

## 17. Checklist phân quyền trước production

- Tách writer, reader và storage administrator.
- Ứng dụng chỉ gửi OTLP tới endpoint được cấp; không giữ credential storage.
- Collector/Ingester có storage write role tối thiểu.
- Query dùng storage read-only role.
- Reader authentication và authorization được thực thi phía server cho cả UI lẫn API.
- Không giả định Jaeger core tự cung cấp RBAC chi tiết nếu chưa xác minh release.
- Tenant mapping do server xác minh, không tin header do client tự đặt.
- Storage index pattern và quyền cluster được giới hạn.
- Storage administrator dùng tài khoản riêng, MFA và audit nếu có.
- Kubernetes ServiceAccount, RBAC và NetworkPolicy theo least privilege.
- Secret được mã hóa, tách theo môi trường và có rotation.
- TLS/mTLS được xác minh CA và hostname.
- Không expose storage trực tiếp ra Internet hoặc cho workload không cần thiết.
- Có positive và negative tests cho từng role.
- Audit ghi principal, endpoint, kết quả và thao tác quản trị.
- Có quy trình thu hồi credential và xử lý sự cố lộ secret.

Phân tách quyền đọc trace, quyền ghi trace và quyền quản trị kho dữ liệu giúp giới hạn tác động của credential bị lộ và thao tác sai. Ứng dụng chỉ cần gửi OTLP; Collector hoặc Ingester giữ quyền ghi storage; Query dùng credential đọc; người vận hành backend dùng tài khoản quản trị riêng. Jaeger, gateway, Kubernetes và OpenSearch/Elasticsearch phải phối hợp thực thi authentication, authorization và network boundary. Kiểm tra cả thao tác được phép lẫn thao tác bị cấm, bảo vệ UI cùng API và lưu audit đầy đủ là bước cần thiết trước khi đưa hệ thống truy vết vào production.
