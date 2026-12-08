# Lập kế hoạch nâng cấp query, ingester và collector theo yêu cầu tương thích

Jaeger v2 có thể chạy dưới nhiều vai trò từ cùng một binary hoặc container image: collector tiếp nhận trace, ingester đọc span từ Kafka rồi ghi vào storage, còn query phục vụ API và giao diện tìm kiếm. Khi triển khai các vai trò thành những workload riêng, đội vận hành có thể nâng cấp từng nhóm theo nhu cầu tương thích mà không phải thay toàn bộ hệ thống cùng lúc.

Kế hoạch nâng cấp cần bắt đầu từ hợp đồng tương thích giữa các thành phần và trạng thái của dữ liệu. Nếu release không có thay đổi phá vỡ tương thích, thứ tự nâng cấp các component Jaeger không quan trọng. Nếu release có thay đổi giao thức giữa các component, hướng dẫn Jaeger khuyến nghị nâng cấp từ cuối pipeline ingest: **query trước, ingester tiếp theo nếu dùng Kafka, collector sau cùng**. Cách này giúp component nhận dữ liệu đã chạy phiên bản mới trước khi component gửi dữ liệu được nâng cấp. Nếu release thay đổi schema storage, có thể phải thực hiện bước chuẩn bị hoặc migration riêng trước khi nâng cấp các component.

Bài viết trình bày cách lập version matrix, đánh giá release notes, xác định thứ tự nâng cấp, kiểm thử Kafka và storage, rollout trên Kubernetes, theo dõi sau nâng cấp và chuẩn bị rollback.

## 1. Hiểu vai trò của từng component trong Jaeger v2

Jaeger v2 được phát hành dưới dạng một binary hoặc container image chính. Cấu hình YAML quyết định tiến trình chạy vai trò all-in-one, collector, query hoặc ingester. Do đó, khi vận hành Jaeger v2, cần phân biệt **release của Jaeger binary/image** với **vai trò được bật trong cấu hình**.

| Vai trò | Nhiệm vụ | Đầu vào | Đầu ra hoặc dependency |
| --- | --- | --- | --- |
| Collector | Nhận trace từ ứng dụng, xử lý pipeline và chuyển span tiếp | OTLP/gRPC, OTLP/HTTP hoặc receiver được cấu hình | Storage exporter hoặc Kafka exporter |
| Ingester | Đọc span từ Kafka và ghi vào storage backend | Kafka topic và consumer group | Storage backend |
| Query | Phục vụ API và UI để tìm kiếm, tải và hiển thị trace | HTTP/gRPC query request | Storage backend |
| All-in-one | Kết hợp collector và query trong một tiến trình | OTLP và query request | Storage backend được cấu hình |

Collector và Query là các component stateless; trạng thái trace được lưu trong data store. Ingester trong mô hình Kafka cũng xử lý dữ liệu từ topic và ghi vào backend. Kafka có thể làm hàng đợi bền vững giữa collector và storage, giúp hấp thụ gián đoạn ngắn hoặc tách tốc độ ingest khỏi tốc độ ghi backend. Tuy vậy, Kafka không thay thế storage lâu dài và cũng không loại bỏ yêu cầu kiểm tra consumer lag, retention và khả năng replay.

Đường đi có Kafka:

~~~mermaid
flowchart LR
    APP[Ứng dụng OpenTelemetry] -->|OTLP| C[Collector]
    C -->|Kafka exporter| K[(Kafka topic)]
    K -->|Kafka receiver| I[Ingester]
    I -->|Storage exporter| S[(Trace storage)]
    S --> Q[Query]
    Q --> UI[Jaeger UI / API]
~~~

Đường đi không dùng Kafka:

~~~mermaid
flowchart LR
    APP[Ứng dụng OpenTelemetry] -->|OTLP| C[Collector]
    C -->|Storage exporter| S[(Trace storage)]
    S --> Q[Query]
    Q --> UI[Jaeger UI / API]
~~~

Khi lập kế hoạch, xác định chính xác mô hình nào đang chạy. Nếu không dùng Kafka, không có Ingester trong pipeline và không cần đưa Ingester vào lịch nâng cấp.

## 2. Quy tắc chọn thứ tự nâng cấp

Tài liệu Deployment của Jaeger nêu hai trường hợp:

- Khi release không có breaking change, thứ tự nâng cấp từng Jaeger component không quan trọng.
- Khi có breaking change, thứ tự an toàn nhất là bắt đầu từ cuối ingestion pipeline: Query trước, rồi Ingester nếu dùng Kafka, cuối cùng Collector.

Lý do là component nhận dữ liệu hoặc giao tiếp từ component khác cần chạy phiên bản mới trước, để có thể hiểu giao thức hoặc định dạng mới khi các component upstream được nâng cấp. Ví dụ, Query được nâng trước để sẵn sàng đọc dữ liệu theo hành vi mới; Ingester được nâng trước Collector trong kiến trúc Kafka để sẵn sàng xử lý dữ liệu mà Collector mới gửi vào topic.

Thứ tự khuyến nghị:

~~~mermaid
flowchart TD
    A{Release có breaking change?}
    A -->|Không| B[Chọn thứ tự theo kế hoạch vận hành]
    A -->|Có| C[Nâng Query]
    C --> D{Có Kafka / Ingester?}
    D -->|Có| E[Nâng Ingester]
    D -->|Không| F[Nâng Collector]
    E --> F
    B --> G[Kiểm tra từng vai trò và storage]
    F --> G
    G --> H[Smoke test end-to-end]
~~~

Không áp dụng thứ tự này một cách máy móc cho mọi thay đổi. Release notes có thể đưa ra chỉ dẫn cụ thể hơn, đặc biệt khi có storage migration, thay đổi message format, API, Kafka protocol hoặc yêu cầu tương thích ngược. Hướng dẫn cụ thể của release đích luôn có ưu tiên cao hơn quy trình chung.

### 2.1. Khi nào thứ tự không quan trọng?

Nếu release notes xác nhận không có thay đổi phá vỡ tương thích giữa các component và không có storage migration bắt buộc, có thể chọn cách rollout phù hợp với môi trường: nâng Query trước để giảm rủi ro cho người dùng, nâng Collector trước để xử lý thay đổi OTLP, hoặc triển khai theo nhóm canary. Dù chọn thứ tự nào, vẫn cần giữ cấu hình và storage tương thích.

### 2.2. Khi nào phải nâng theo Query → Ingester → Collector?

Dùng thứ tự này khi release notes xác định thay đổi giao thức hoặc hợp đồng giữa các component và hướng dẫn không đưa ra thứ tự riêng khác. Nếu dùng Kafka, Ingester là consumer ở giữa Collector và storage; cần nâng Ingester trước Collector để nó hiểu dữ liệu do Collector mới phát ra. Query được nâng trước để thành phần ở cuối đường truy vấn sẵn sàng với định dạng hoặc API mới.

Nếu không dùng Kafka, bỏ bước Ingester. Thứ tự khi có breaking change trở thành Query trước, Collector sau, trừ khi release notes yêu cầu khác.

## 3. Lập version matrix trước khi thay đổi

Không bắt đầu bằng việc sửa tag image trong Deployment. Trước tiên, ghi nhận phiên bản hiện tại, phiên bản đích, digest, vai trò, cấu hình, backend và các dependency. Version matrix giúp nhìn thấy những thành phần phải cùng tương thích.

### 3.1. Bảng kiểm kê hiện trạng

| Hạng mục | Thông tin cần ghi |
| --- | --- |
| Jaeger release hiện tại | Phiên bản chính xác của binary/image đang chạy |
| Jaeger release đích | Phiên bản muốn nâng và release notes tương ứng |
| Image digest | Digest thực tế của từng image hoặc custom build |
| Vai trò | Query, Ingester, Collector, all-in-one |
| Cấu hình | ConfigMap/Secret revision, config file checksum và flags |
| Storage | Loại backend, phiên bản, schema/index/keyspace và retention |
| Kafka | Broker version, topic, partition, replication, ACL, consumer group |
| Protocol | OTLP receiver, Kafka message contract và query API cần kiểm tra |
| Kubernetes | Cluster version, chart version, Deployment strategy và HPA |
| Customization | Custom components, OCB manifest, plugin và patch nội bộ |

Không chỉ dựa vào tag trong YAML. Kiểm tra image đang chạy trên từng Pod, bao gồm imageID/digest, để phát hiện rollout trước chưa hoàn tất hoặc replica còn chạy phiên bản cũ.

### 3.2. Ma trận tương thích theo component

Dùng một bảng riêng để ghi quan hệ hiện tại và mục tiêu:

| Component | Phiên bản hiện tại | Phiên bản đích | Hợp đồng cần kiểm tra | Thứ tự khi có breaking change |
| --- | --- | --- | --- | ---: |
| Query | Điền release đang chạy | Điền release đích | Query API, storage reader, schema/index | 1 |
| Ingester (nếu dùng Kafka) | Điền release đang chạy | Điền release đích | Kafka receiver, message format, consumer behavior, storage writer | 2 |
| Collector | Điền release đang chạy | Điền release đích | OTLP receiver, processor/exporter, Kafka exporter hoặc storage writer | 3 |
| Storage backend | Điền phiên bản hiện tại | Điền phiên bản mục tiêu nếu có thay đổi | Schema, index template, mapping, API, TLS/auth | Theo migration guide |
| Kafka | Điền broker version | Giữ nguyên hoặc nâng theo kế hoạch riêng | Protocol compatibility, topic/ACL/retention/partition | Theo Kafka upgrade plan |

Điền giá trị thực tế, không ghi latest, stable hoặc same as production. Nếu một thành phần không có trong kiến trúc, đánh dấu N/A và nêu lý do. Jaeger version và storage version là hai trục độc lập; không suy ra backend được hỗ trợ chỉ từ số version Jaeger.

### 3.3. Ghi nhận compatibility evidence

Mỗi kết luận tương thích nên có bằng chứng:

- Release notes của Jaeger phiên bản đích.
- Hướng dẫn Deployment/Upgrade cùng release.
- Tài liệu storage backend và hướng dẫn schema migration.
- Tài liệu Kafka cho broker/protocol/consumer behavior.
- Source tag hoặc builder manifest nếu dùng custom Jaeger distribution.
- Kết quả validate và smoke test trên image digest dự kiến.

Nếu chưa tìm được bằng chứng cho một cặp phiên bản, đánh dấu UNKNOWN và kiểm tra ở staging. Không tự chuyển UNKNOWN thành COMPATIBLE chỉ vì hai phiên bản khởi động được.

## 4. Đọc release notes và phân loại thay đổi

Trước mỗi lần nâng cấp, đọc release notes của tất cả phiên bản nằm giữa current và target, không chỉ phiên bản cuối. Một breaking change có thể được giới thiệu ở release trung gian và ảnh hưởng tới cách nâng lên phiên bản mới hơn.

Phân loại thay đổi:

| Loại thay đổi | Ví dụ | Hành động lập kế hoạch |
| --- | --- | --- |
| Không phá vỡ tương thích | Sửa lỗi, tối ưu hiệu năng, thêm metric tùy chọn | Kiểm tra cấu hình và smoke test; thứ tự component có thể linh hoạt |
| Giao thức giữa component | Thay đổi message hoặc API giữa Collector, Ingester, Query | Áp dụng thứ tự nâng cấp được release notes nêu; thường Query → Ingester → Collector |
| Storage schema | Thay mapping/index/template hoặc cấu trúc dữ liệu | Thực hiện bước chuẩn bị/migration theo hướng dẫn trước khi nâng component |
| Cấu hình | Đổi tên field, loại bỏ field cũ, thay default | Cập nhật ConfigMap và kiểm tra schema bằng binary đích |
| Component/distribution | Thêm, bỏ hoặc thay dependency trong custom build | Kiểm tra component inventory và builder manifest |
| Runtime/dependency | Yêu cầu Go, OS, architecture hoặc Kubernetes mới | Kiểm tra image platform và điều kiện môi trường |
| Security | Thay TLS/authentication hoặc quyền cần thiết | Cập nhật Secret, certificate, ACL và test kết nối |

Một release có thể chứa nhiều loại thay đổi. Ghi lại từng thay đổi và gắn với component hoặc dependency bị ảnh hưởng. Nếu storage schema thay đổi, không giả định thứ tự Query/Ingester/Collector tự giải quyết migration.

## 5. Kiểm tra tương thích của Query với storage

Query đọc trace từ storage backend và phục vụ API/UI. Khi nâng Query, kiểm tra:

- Storage backend version có nằm trong phạm vi được Jaeger release đích hỗ trợ không.
- Query storage extension có dùng đúng backend logic và endpoint.
- Schema/index mapping đã tương thích với Query mới chưa.
- Query API hoặc response fields có thay đổi ảnh hưởng dashboard, client hoặc automation không.
- Query có cần index template, alias, migration hoặc quyền backend mới không.
- Nếu có read replica, replication lag và consistency có ảnh hưởng tới trace mới ghi không.

Không dùng Query mới để đọc storage production trước khi hoàn thành các bước schema migration bắt buộc. Nếu release notes yêu cầu chuẩn bị index hoặc migration trước, thực hiện trong cửa sổ thay đổi đã duyệt, có backup và kế hoạch phục hồi.

Sau khi nâng Query canary:

1. Kiểm tra startup log và readiness.
2. Tìm trace cũ đã có trước nâng cấp.
3. Tìm trace mới vừa ingest.
4. Mở chi tiết span và kiểm tra attributes/events.
5. Thử các query theo service, operation, time range và Trace ID.
6. Theo dõi latency, lỗi API và storage read errors.

Nếu Query mới trả kết quả khác thường, xác định xem đó là thay đổi behavior có chủ đích, vấn đề index hay lỗi tương thích trước khi nâng component tiếp theo.

## 6. Kiểm tra tương thích của Ingester và Kafka

Ingester chỉ có trong mô hình Collector → Kafka → Ingester → storage. Nó đọc span từ Kafka topic và ghi vào backend. Nếu không dùng Kafka, bỏ toàn bộ bước nâng Ingester.

Trước khi nâng Ingester, ghi nhận:

- Kafka broker version và protocol compatibility.
- Tên topic, số partition, replication factor và retention.
- Consumer group ID và số consumer đang hoạt động.
- Authentication, TLS, ACL và quyền đọc topic.
- Message format hoặc encoding mà Collector exporter phát ra.
- Storage schema, quyền ghi và kết nối từ Ingester.
- Consumer lag, throughput và khả năng replay.

### 6.1. Nâng Ingester trước Collector khi có breaking change

Khi release notes yêu cầu thay đổi protocol hoặc message contract, nâng Ingester trước Collector. Trong thời gian chuyển tiếp, Collector cũ vẫn phát dữ liệu theo contract cũ; Ingester mới cần tiếp tục đọc được dữ liệu đó theo chính sách tương thích của release. Sau khi Ingester mới ổn định, nâng Collector để bắt đầu phát dữ liệu theo contract mới.

Đừng tự giả định mọi phiên bản Ingester mới đọc được mọi message cũ. Phải xác nhận compatibility window trong release notes hoặc thử nghiệm hỗn hợp phiên bản trong staging.

### 6.2. Theo dõi consumer lag và replay

Trong rollout, theo dõi:

- Consumer lag theo topic/partition.
- Số message được đọc và ghi thành công.
- Retry, deserialization error và storage write failure.
- Rebalance và thời gian consumer group ổn định.
- Số message còn trong retention và nguy cơ hết hạn trước khi xử lý.

Nếu Ingester dừng lâu, Kafka retention có thể hết hạn trước khi toàn bộ message được xử lý. Nếu topic có partition count thay đổi, đánh giá tác động tới consumer assignment và ordering. Không thay đổi đồng thời topic format, partitioning, broker version và Jaeger version nếu không có kế hoạch thử nghiệm riêng.

### 6.3. Xác minh quyền Kafka

Collector cần quyền produce vào topic span. Ingester cần quyền consume topic và consumer group tương ứng. Không cấp quyền produce rộng cho các principal không cần thiết; nếu một client bất kỳ có thể ghi vào topic, nó có thể đưa span tùy ý vào storage thông qua Ingester. Bảo vệ Kafka ACL, TLS và credential như một phần của ranh giới dữ liệu.

## 7. Kiểm tra tương thích của Collector

Collector nhận OTLP, chạy receiver/processors và gửi dữ liệu tới Kafka hoặc storage. Trước khi nâng Collector, kiểm tra:

- SDK/application exporter có tương thích với OTLP receiver và TLS/authentication mới không.
- Receiver protocol và port có thay đổi không.
- Processor hoặc exporter được dùng có còn trong Jaeger distribution đích không.
- Cấu hình YAML có field bị đổi tên hoặc loại bỏ không.
- Kafka exporter có phát đúng message contract mà Ingester mới hỗ trợ không.
- Batch, queue, retry và memory limiter có thay đổi default ảnh hưởng throughput không.
- Sampling và propagation có giữ hành vi mong muốn không.

Nếu dùng custom distribution, xác nhận component builder đã pin phiên bản dependency tương ứng. Một component có trong OpenTelemetry Collector contrib không có nghĩa nó tự động có trong Jaeger image. Kiểm tra component inventory của image đích và chạy validate nếu binary cung cấp lệnh đó.

Sau khi nâng Collector canary, gửi trace mẫu từ một ứng dụng staging và kiểm tra receiver accepted, processor output, exporter success, Kafka publish hoặc storage write. Theo dõi rejected spans, export failures, queue và ingest-to-query visibility delay.

## 8. Storage schema migration là một workstream riêng

Jaeger component stateless không có nghĩa storage không cần nâng cấp. Dữ liệu và schema nằm ở backend; một release có thể yêu cầu tạo index template, mapping, bảng hoặc cấu trúc mới trước khi component mới sử dụng.

Quy trình storage migration:

1. Xác định release notes có breaking change storage hay không.
2. Xác định backend, schema/index version hiện tại và target.
3. Đọc hướng dẫn migration riêng cho Elasticsearch, OpenSearch, Cassandra hoặc backend đang dùng.
4. Xác định migration có destructive, one-way hoặc cần downtime không.
5. Tạo backup/snapshot và thử restore vào môi trường cô lập.
6. Chạy migration/pre-upgrade job theo đúng thứ tự và phiên bản công cụ.
7. Xác minh schema/index mới tồn tại, quyền truy cập và dữ liệu cũ còn đọc được.
8. Nâng Query/Ingester/Collector theo thứ tự tương thích.
9. Theo dõi write/read errors và truy vấn trace cũ lẫn mới.

Không tự chạy lệnh migration chỉ vì tên lệnh xuất hiện trong một hướng dẫn của phiên bản khác. Xác minh tool image, flags và quyền backend trước khi thực hiện. Nếu migration không thể đảo ngược, rollback có thể cần restore snapshot hoặc forward-fix thay vì chỉ đổi image về tag cũ.

## 9. Kế hoạch rollout trên Kubernetes

### 9.1. Chuẩn bị tài nguyên và cấu hình

Với mỗi role Deployment, ghi nhận:

- Image tag và digest.
- ConfigMap revision/checksum.
- Secret references và certificate expiry.
- Replicas, resource requests/limits và HPA.
- Service selector, port, readiness/liveness và termination grace period.
- PodDisruptionBudget, topology spread và NetworkPolicy.
- Storage endpoint, Kafka topic/group và credential.

Dùng image digest đã xác minh thay vì chỉ dựa vào tag có thể thay đổi. Nếu collector, ingester và query cùng dùng một Jaeger v2 image, vẫn ghi lại digest cho từng Deployment để phát hiện rollout không đồng nhất.

### 9.2. Thứ tự rollout có breaking change

Khi release notes xác nhận cần nâng theo thứ tự an toàn và dùng Kafka:

~~~text
1. Hoàn tất storage prerequisite/migration nếu release yêu cầu.
2. Nâng Query Deployment.
3. Kiểm tra Query đọc được dữ liệu cũ và mới.
4. Nâng Ingester Deployment.
5. Kiểm tra Kafka consumer, lag và storage writes.
6. Nâng Collector Deployment.
7. Kiểm tra OTLP ingest, Kafka publish và end-to-end trace.
~~~

Khi không dùng Kafka:

~~~text
1. Hoàn tất storage prerequisite/migration nếu release yêu cầu.
2. Nâng Query Deployment.
3. Kiểm tra truy vấn.
4. Nâng Collector Deployment.
5. Kiểm tra OTLP ingest và end-to-end trace.
~~~

Nếu release notes xác nhận không có breaking changes, có thể điều chỉnh thứ tự cho phù hợp vận hành. Tuy nhiên, giữ từng bước có kiểm tra giúp xác định nhanh thành phần gây lỗi và giảm phạm vi rollback.

### 9.3. Ví dụ rollout từng Deployment

Ví dụ lệnh theo dõi rollout:

~~~bash
kubectl rollout status deployment/jaeger-query -n observability
kubectl rollout status deployment/jaeger-ingester -n observability
kubectl rollout status deployment/jaeger-collector -n observability
~~~

Sau khi cập nhật image/config của từng Deployment, kiểm tra Pod mới và imageID:

~~~bash
kubectl get pods -n observability \
  -o wide

kubectl get pods -n observability \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{range .status.containerStatuses[*]}{.imageID}{"\n"}{end}{end}'
~~~

Tên Deployment và namespace là ví dụ; thay bằng tên thực tế. Nếu quản lý bằng Helm hoặc GitOps, thực hiện thay đổi trong nguồn khai báo chính và dùng công cụ quản lý để sync. Tránh chỉnh trực tiếp live object rồi để controller ghi đè lại.

## 10. Canary và kiểm thử hỗn hợp phiên bản

Canary giúp phát hiện lỗi tương thích trước khi nâng toàn bộ replicas. Tuy nhiên, chỉ chạy mixed-version khi release notes hoặc thử nghiệm xác nhận các phiên bản có thể cùng hoạt động trong giai đoạn chuyển tiếp.

Một kế hoạch canary:

1. Nâng một Query replica hoặc một Query deployment canary và route một phần truy vấn tới đó.
2. Kiểm tra API/UI, truy vấn Trace ID và dữ liệu cũ.
3. Mở rộng Query khi kết quả ổn định.
4. Nếu dùng Kafka, nâng một Ingester canary hoặc nhóm consumer theo cách không gây hai consumer group ghi trùng dữ liệu ngoài dự kiến.
5. Theo dõi consumer lag, message decode, storage write và duplicate behavior.
6. Nâng Collector canary, route một phần OTLP traffic và xác nhận exporter contract.
7. Kiểm tra trace đầy đủ, span count, service dependency và thời gian hiển thị.
8. Mở rộng từng role sau khi canary đạt tiêu chí.

Không chạy hai phiên bản cùng ghi vào storage nếu schema hoặc index behavior chưa tương thích. Không tăng số consumer group chỉ để canary nếu điều đó khiến cùng topic được ghi lặp vào storage; hiểu rõ consumer group và partition assignment trước khi triển khai.

## 11. Tiêu chí chấp nhận sau mỗi bước nâng cấp

Mỗi role cần có tiêu chí riêng và tiêu chí end-to-end:

| Vai trò | Kiểm tra sau nâng cấp | Điều kiện đạt |
| --- | --- | --- |
| Query | Startup, health, API/UI, truy vấn trace cũ | Không có lỗi storage/schema; kết quả đúng |
| Ingester | Kafka connection, consumer group, decode, storage write | Consumer ổn định, lag giảm hoặc ở mức dự kiến, không có lỗi decode/write |
| Collector | OTLP receiver, processors, exporter | Span được nhận và gửi thành công; rejected/export failures trong ngưỡng |
| Storage | Schema, read/write, index visibility | Dữ liệu cũ đọc được, dữ liệu mới ghi và truy vấn được |
| End-to-end | Gửi request từ ứng dụng, tìm Trace ID | Trace và span xuất hiện đầy đủ trong thời gian kỳ vọng |

Một smoke test nên tạo một request có thể nhận diện, ghi lại Trace ID, gửi qua OTLP, xác nhận collector/ingester ghi dữ liệu và dùng Query tìm trace. Nếu dùng Kafka, xác nhận message đã được consume và storage write thành công trước khi kết luận đường ingest đạt.

## 12. Giám sát trong và sau rollout

Theo dõi theo từng role thay vì chỉ nhìn trạng thái Deployment:

| Nhóm | Chỉ số hoặc log | Dấu hiệu cần xử lý |
| --- | --- | --- |
| Query | API 5xx, latency, timeout, storage read errors | Truy vấn thất bại hoặc chậm sau nâng cấp |
| Ingester | Kafka consumer lag, rebalance, decode errors, write failures | Lag tăng liên tục hoặc message không được xử lý |
| Collector | OTLP accepted/rejected, exporter errors, queue, memory | Span bị từ chối hoặc export queue tăng |
| Storage | Read/write latency, index/partition errors, disk, connection | Schema/API mismatch hoặc backend bão hòa |
| Kubernetes | Restart, OOMKilled, readiness, CPU throttling | Pod không ổn định hoặc thiếu tài nguyên |
| End-to-end | Ingest-to-query delay, trace completeness | Trace xuất hiện trễ hoặc thiếu span |

Tên metric chính xác tùy Jaeger release và Collector component. Khám phá metrics endpoint của binary đang chạy và xác nhận metric/label trước khi viết alert. Không giả định một metric của Collector contrib chắc chắn tồn tại trong Jaeger distribution.

Đặt cửa sổ quan sát đủ dài để thấy tải giờ cao điểm và consumer backlog có thể tiêu thụ hết. Đừng kết thúc rollout ngay khi Pod chuyển Ready; cần xác nhận dữ liệu trace đi qua toàn pipeline.

## 13. Rollback và giới hạn của rollback

Rollback phải được thiết kế trước khi nâng cấp. Ghi lại image digest cũ, ConfigMap/Secret revision, chart version, storage schema version và các thao tác migration đã thực hiện.

Rollback component có thể thực hiện bằng cách đưa Deployment về image/config cũ nếu schema và protocol vẫn tương thích. Nhưng nếu đã áp dụng storage migration không tương thích ngược, chỉ đổi image không bảo đảm phiên bản cũ đọc được dữ liệu mới.

Các trường hợp cần phân biệt:

- **Chưa có storage migration**: có thể rollback binary/config theo kế hoạch nếu release notes xác nhận tương thích ngược.
- **Migration mở rộng nhưng tương thích ngược**: rollback có thể được phép, nhưng cần xác nhận bằng thử nghiệm.
- **Migration phá vỡ tương thích hoặc destructive**: có thể cần restore snapshot hoặc forward-fix; không tự rollback chỉ bằng cách đổi tag.
- **Kafka topic/message đã có dữ liệu format mới**: phiên bản Ingester cũ có thể không đọc được message mới; cần giữ compatibility window hoặc kế hoạch drain/replay theo release notes.

Điều kiện dừng rollout nên được xác định trước, ví dụ: Query 5xx vượt SLO, Ingester decode errors tăng, consumer lag không giảm, Collector export failures tăng kéo dài, hoặc trace mẫu không xuất hiện trong Query. Khi điều kiện dừng xảy ra, giữ nguyên hiện trạng, thu thập log/metrics và thực hiện rollback/forward-fix theo runbook đã duyệt.

## 14. Ví dụ version matrix và kế hoạch nâng cấp

Bảng dưới đây là mẫu để điền bằng phiên bản thực tế, không phải khẳng định mọi cặp version đều tương thích:

| Hạng mục | Hiện tại | Mục tiêu | Bằng chứng / hành động |
| --- | --- | --- | --- |
| Jaeger release | 2.x.a | 2.x.b | Release notes giữa hai bản; xác định breaking changes |
| Query image | Digest A | Digest B | Query API và storage reader compatibility |
| Ingester image | Digest A | Digest B | Chỉ áp dụng nếu dùng Kafka; kiểm tra message contract |
| Collector image | Digest A | Digest B | OTLP, processors, exporter và Kafka contract |
| Kafka broker | Version K | Giữ K hoặc target K2 | Kafka compatibility và broker upgrade plan |
| Storage backend | Version S | Giữ S hoặc target S2 | Supported versions, schema/index migration |
| Config revision | Hash C1 | Hash C2 | Validate bằng binary đích |
| Kubernetes chart | Chart H1 | Chart H2 | Chart release notes độc lập với Jaeger image |
| Rollout order | — | Query → Ingester → Collector | Khi breaking change yêu cầu; bỏ Ingester nếu không Kafka |
| Rollback | Digest/config cũ | Đã thử nghiệm | Kiểm tra storage migration và Kafka message compatibility |

Ví dụ kế hoạch cho một release có thay đổi giữa Collector và Ingester:

| Giai đoạn | Thành phần thay đổi | Điều kiện trước khi tiếp tục |
| --- | --- | --- |
| 0 | Storage prerequisite | Backup/restore được xác minh; schema migration đạt |
| 1 | Query | Truy vấn trace cũ thành công, API/UI ổn định |
| 2 | Ingester | Consumer đọc được message cũ, ghi storage thành công |
| 3 | Collector | OTLP nhận span, phát message tương thích với Ingester mới |
| 4 | End-to-end | Trace mới tìm được, không thiếu span ngoài dự kiến |
| 5 | Kết thúc | Lag ổn định, lỗi giảm, rollback window đóng theo quy trình |

Nếu release không có breaking changes, có thể điều chỉnh thứ tự cho phù hợp vận hành. Tuy nhiên, giữ từng bước có kiểm tra giúp xác định nhanh thành phần gây lỗi và giảm phạm vi rollback.

## 15. Checklist trước khi nâng cấp

### Trước thay đổi

- [ ] Đã xác định chính xác Jaeger release, image digest và vai trò đang chạy.
- [ ] Đã kiểm tra release notes của mọi phiên bản từ current tới target.
- [ ] Đã phân loại breaking changes theo Query, Ingester, Collector và storage.
- [ ] Đã xác nhận có hay không có Kafka/Ingester.
- [ ] Đã ghi Kafka topic, partition, consumer group, ACL và retention nếu dùng.
- [ ] Đã ghi storage backend version, schema/index và migration prerequisite.
- [ ] Đã kiểm tra component inventory và cấu hình theo Jaeger release đích.
- [ ] Đã tạo backup/snapshot và thử restore.
- [ ] Đã có version matrix, tiêu chí dừng và rollback plan.
- [ ] Đã thử cấu hình và nâng cấp trong staging.

### Trong rollout

- [ ] Nếu breaking change yêu cầu, nâng Query trước.
- [ ] Nếu dùng Kafka, nâng Ingester sau Query và trước Collector.
- [ ] Nâng Collector sau khi component nhận đã tương thích.
- [ ] Không thay đổi đồng thời Kafka, storage schema và Jaeger nếu chưa có test plan riêng.
- [ ] Theo dõi rollout status, Pod imageID, restart và readiness.
- [ ] Theo dõi Query errors, Kafka lag, Collector export failures và storage latency.
- [ ] Gửi trace mẫu và xác nhận end-to-end sau mỗi giai đoạn.

### Sau rollout

- [ ] Query đọc được trace cũ và trace mới.
- [ ] Ingester xử lý Kafka topic ổn định và lag ở mức bình thường.
- [ ] Collector nhận OTLP và export thành công.
- [ ] Không có lỗi schema, decode hoặc protocol kéo dài.
- [ ] Đã kiểm tra dashboard, service dependency và sampling behavior.
- [ ] Version matrix và release record đã được cập nhật.
- [ ] Credential, certificate và cấu hình đã được rà soát theo release.
- [ ] Rollback window được đóng sau khi đạt tiêu chí ổn định.

## 16. Tài liệu tham khảo theo phiên bản

- [Jaeger Deployment — 2.23](https://www.jaegertracing.io/docs/2.23/deployment/) — vai trò triển khai, scaling và thứ tự nâng cấp component khi có breaking changes.
- [Jaeger Architecture — 2.23](https://www.jaegertracing.io/docs/2.23/architecture/) — vai trò collector, query, ingester và đường đi Kafka.
- [Jaeger Configuration — 2.23](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — cấu hình YAML, pipeline và extensions.
- [Jaeger Storage — 2.23](https://www.jaegertracing.io/docs/2.23/storage/) — backend và các yêu cầu storage.
- [Jaeger Downloads](https://www.jaegertracing.io/download/) — release binaries và container images.
- Release notes và migration notes của Jaeger release đích, Kafka broker và storage backend đang triển khai — dùng để xác định breaking change và bước migration cụ thể.

Kế hoạch nâng cấp tốt phải chứng minh được từng cặp component và storage tương thích trong giai đoạn chuyển tiếp, chứ không chỉ chứng minh image mới khởi động thành công. Khi đã phân loại breaking change, chuẩn bị storage, xác định đúng thứ tự Query → Ingester → Collector khi cần, và kiểm thử trace từ OTLP tới Query, đội vận hành có thể nâng Jaeger v2 theo từng bước có thể quan sát và khôi phục.
