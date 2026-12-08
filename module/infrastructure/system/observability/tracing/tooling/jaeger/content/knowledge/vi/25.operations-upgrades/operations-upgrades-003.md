# Sao lưu cấu hình, thông tin phụ thuộc và dữ liệu lưu trữ

Một bản triển khai Jaeger v2 chỉ có thể khôi phục đầy đủ khi giữ được cả cấu hình chạy, phiên bản phần mềm, thông tin phụ thuộc và dữ liệu trace. Sao lưu riêng index Elasticsearch/OpenSearch không đủ nếu thiếu YAML cấu hình, chứng thư TLS, thông tin kết nối Kafka, index template hoặc phiên bản Jaeger đã tạo ra dữ liệu đó. Ngược lại, giữ được toàn bộ manifest Kubernetes cũng không khôi phục được trace nếu storage snapshot đã mất.

Jaeger v2 có các tiến trình collector, query và ingester phần lớn là stateless; trạng thái lâu dài nằm trong các datastore. Vì vậy, chiến lược backup cần tập trung vào storage và những cấu hình để tái tạo chính xác các tiến trình. Bài này trình bày cách lập danh mục, xác định RPO/RTO, sao lưu từng nhóm tài sản và kiểm tra khả năng phục hồi bằng một quy trình có thể lặp lại.

## 1. Xác định phạm vi cần sao lưu

Trước khi chọn công cụ, hãy vẽ đầy đủ các thành phần tạo nên hệ thống:

~~~text
Git / artifact registry / secret manager
       |            |             |
       |            |             +--> credentials, certificates, keys
       |            +----------------> Jaeger image / custom distribution
       +-----------------------------> YAML, Helm values, manifests, runbooks
                                      |
                                      v
Applications --> OTLP --> Collector --> Kafka (optional)
                                |              |
                                |              v
                                |           Ingester
                                |              |
                                +--------------+
                                               |
                                               v
                                  Elasticsearch / OpenSearch
                                               |
                                               v
                                         Query / UI

Optional dependencies:
Prometheus-compatible metrics storage, archive storage,
dependency aggregation job, DNS, ingress, IAM and TLS infrastructure
~~~

Chia tài sản thành bốn nhóm:

| Nhóm | Nội dung | Mục đích phục hồi |
| --- | --- | --- |
| Cấu hình và phần mềm | Jaeger YAML, UI config, Helm values, manifests, image digest, custom build | Tạo lại tiến trình đúng hành vi |
| Thông tin phụ thuộc | Secret, certificate, CA, IAM, DNS, Kafka, object storage, metrics backend | Cho các thành phần kết nối và xác thực |
| Dữ liệu lưu trữ | Trace indices, templates, aliases, lifecycle policies, snapshots, archive | Khôi phục trace và metadata |
| Bằng chứng vận hành | Backup manifest, snapshot ID, commit SHA, version matrix, restore runbook | Biết chính xác bản nào phải phục hồi và cách kiểm chứng |

Không coi Pod hoặc container filesystem là bản backup của Jaeger. Khi Pod bị xóa, dữ liệu bền vững phải còn trong storage backend hoặc repository backup độc lập.

## 2. Đặt RPO và RTO trước khi chọn lịch backup

Hai mục tiêu phục hồi quyết định lịch và độ phức tạp của backup:

- **RPO (Recovery Point Objective):** khoảng dữ liệu tối đa có thể chấp nhận mất, tính từ thời điểm sự cố tới mốc dữ liệu cuối cùng có thể phục hồi.
- **RTO (Recovery Time Objective):** thời gian tối đa chấp nhận để đưa dịch vụ về trạng thái hoạt động.

Ví dụ, nếu RPO là 1 giờ thì snapshot trace phải đủ thường xuyên để giới hạn phần dữ liệu mất trong khoảng đó, hoặc cần một cơ chế khác để giữ dữ liệu phát sinh giữa hai snapshot. Nếu RTO là 2 giờ, cần biết thời gian dựng storage cluster, restore snapshot, mount secrets, khởi động Jaeger và xác minh trace có nằm trong ngân sách hay không.

RPO/RTO nên được đặt riêng cho từng nhóm:

| Tài sản | Câu hỏi cần trả lời |
| --- | --- |
| Cấu hình Jaeger | Có thể lấy lại từ Git commit nào? Thay đổi cấu hình có cần backup riêng sau mỗi lần deploy không? |
| Secrets và chứng thư | Có thể khôi phục quyền truy cập vào secret manager/KMS sau sự cố vùng không? |
| Trace storage | Có thể mất tối đa bao nhiêu phút/giờ trace mới? |
| Kafka buffer | Có cần replay record còn trong retention sau khi storage phục hồi không? |
| Metrics/SPM | Có cần giữ lịch sử RED metrics để so sánh sau khôi phục không? |
| Archive | Trace lưu dài hạn có RPO/RTO riêng hay dùng chung với storage chính? |

Snapshot hằng ngày không đáp ứng RPO 1 giờ nếu không có một tầng buffer hoặc cơ chế backup khác. Tương tự, có snapshot tốt nhưng chưa từng restore thử thì chưa có bằng chứng RTO thực tế.

## 3. Lưu cấu hình dưới dạng có thể tái tạo

Jaeger v2 dùng YAML theo mô hình OpenTelemetry Collector và cần truyền file cấu hình tường minh qua `--config`. Cấu hình khai báo receiver, processor, exporter, connector, extension và service pipeline. Trong container, file phải được mount vào filesystem của container tại đúng đường dẫn được truyền cho tiến trình.

Một cấu trúc Git tham khảo:

~~~text
observability/jaeger/
  versions/
    release-lock.yaml
  config/
    collector.yaml
    query.yaml
    ingester.yaml
    ui-config.json
  deploy/
    helm-values.yaml
    kubernetes/
  storage/
    index-templates/
    lifecycle-policies/
  dependencies/
    kafka-topics.yaml
    dashboards/
  runbooks/
    backup.md
    restore.md
~~~

Đây là cách tổ chức repository, không phải tên file bắt buộc của Jaeger. Hãy giữ những file thực sự được triển khai, cùng lịch sử thay đổi và người phê duyệt.

Ví dụ một collector config dùng biến môi trường cho endpoint:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "${env:JAEGER_LISTEN_HOST:-0.0.0.0}:4317"
      http:
        endpoint: "${env:JAEGER_LISTEN_HOST:-0.0.0.0}:4318"

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
~~~

Giá trị mặc định trong `${env:NAME:-default}` giúp cấu hình có thể chạy trong nhiều môi trường mà không cần sửa nội dung YAML. Các giá trị khác biệt theo môi trường như storage endpoint, broker address hoặc listen address nên được cung cấp qua biến môi trường hoặc cơ chế cấu hình được kiểm soát.

Jaeger v2 không tự nhận các biến môi trường theo cách Jaeger v1 từng làm. Biến môi trường có thể được tham chiếu trong YAML, và một số biến `OTEL_*` điều khiển OpenTelemetry Go SDK được nhận tự động. Không dựa vào các biến `JAEGER_*` cũ nếu chúng không được cấu hình rõ trong file v2.

## 4. Ghi lại phiên bản và artifact chính xác

Một bản backup cấu hình cần đi kèm phiên bản phần mềm đã chạy. Ghi lại:

- Jaeger release, image tag và image digest.
- Vai trò của mỗi deployment: collector, query, ingester hoặc all-in-one.
- Phiên bản Helm chart hoặc Operator và phiên bản CRD nếu có.
- Phiên bản storage engine và plugin.
- Phiên bản Kafka broker/client và schema registry nếu sử dụng.
- Phiên bản custom Jaeger distribution cùng danh sách component đã build.
- Git commit SHA của cấu hình, manifest và UI config.

Ví dụ file lock nội bộ:

~~~yaml
jaeger:
  version: 2.23.0
  image: jaegertracing/jaeger:2.23.0
  image_digest: sha256:REPLACE_WITH_VERIFIED_DIGEST
  config_commit: 7d4e2c1

deployment:
  method: kubernetes
  helm_chart_version: REPLACE_WITH_CHART_VERSION
  operator_version: REPLACE_WITH_OPERATOR_VERSION

dependencies:
  storage_engine: opensearch
  storage_version: REPLACE_WITH_TESTED_VERSION
  kafka_version: REPLACE_WITH_TESTED_VERSION
~~~

Các giá trị `REPLACE_WITH_...` là chỗ điền phiên bản đã xác minh của môi trường, không phải phiên bản mặc định. Không dùng tag `latest` trong production vì cùng một manifest có thể kéo về binary khác nhau ở lần triển khai sau.

Nếu build Jaeger với component riêng bằng OpenTelemetry Collector Builder, lưu cả builder manifest, dependency versions, source commit và artifact đã build. Chỉ lưu Docker image tag mà không giữ nguồn tạo image sẽ làm quá trình tái tạo khó kiểm chứng.

## 5. Sao lưu secrets, certificate và quyền truy cập

Jaeger có thể cần credentials để kết nối storage, Kafka, object storage, metrics backend, OTLP clients và các dịch vụ xác thực. Các thông tin này thường không nằm trong YAML công khai.

Danh mục cần xem xét:

- Username/password hoặc API key cho Elasticsearch/OpenSearch.
- Kafka SASL credentials, truststore và client certificate.
- TLS certificate, private key, CA bundle và thời hạn hiệu lực.
- Credentials cho snapshot repository/object storage.
- Secret dùng bởi ingress, reverse proxy hoặc service mesh.
- IAM role, service account và policy cần để đọc/ghi repository.
- Khóa mã hóa hoặc quyền truy cập KMS nếu backup được mã hóa.

Không commit secret dạng plaintext vào Git, Helm values hoặc ConfigMap. Lưu tham chiếu tới secret manager, tên secret, phiên bản secret và quy trình cấp lại quyền. Backup dữ liệu secret phải được mã hóa, giới hạn quyền đọc và có khóa phục hồi được lưu tách biệt.

Ví dụ cấu hình tham chiếu:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        elasticsearch:
          server_urls:
            - "${env:ES_URL}"
          username: "${env:ES_USERNAME}"
          password: "${env:ES_PASSWORD}"
~~~

Khi phục hồi, hệ thống phải cấp lại `ES_URL`, `ES_USERNAME` và `ES_PASSWORD` cho tiến trình từ secret manager hoặc Kubernetes Secret. File YAML trong Git không tự mang theo giá trị bí mật.

Certificate cần được backup cùng chuỗi CA và thông tin hostname/SAN. Một certificate còn file nhưng thiếu private key, CA hoặc quyền truy cập KMS vẫn không đủ để khởi động kết nối TLS.

## 6. Backup Kubernetes và cấu hình triển khai

Nếu Jaeger chạy trên Kubernetes, lưu các đối tượng cần để tạo lại workload:

- Deployment/StatefulSet, Service, ServiceAccount và RBAC.
- ConfigMap chứa YAML, UI config và cấu hình phụ trợ không bí mật.
- Secret hoặc tham chiếu ExternalSecret/SecretStore, không xuất secret plaintext vào repo.
- Ingress/Gateway, NetworkPolicy và PodDisruptionBudget.
- PersistentVolumeClaim chỉ khi workload thực sự dùng volume cần phục hồi.
- Helm values, chart version, Operator version và Jaeger custom resource.
- Resource requests/limits, affinity, topology spread và termination grace period.

ConfigMap không phải backup của storage data. PersistentVolume snapshot cũng không tự thay thế snapshot native của Elasticsearch/OpenSearch. Hãy xác định mỗi volume chứa dữ liệu gì trước khi chọn phương pháp backup.

Một manifest được render từ Helm hoặc Operator nên được lưu dưới dạng artifact gắn với release/commit để điều tra sự khác nhau giữa giá trị đầu vào và cấu hình thực tế đã áp dụng. Nếu dùng GitOps, lưu commit SHA và trạng thái sync cuối cùng.

## 7. Sao lưu Elasticsearch hoặc OpenSearch

Với backend Elasticsearch/OpenSearch, dùng cơ chế snapshot/restore chính thức của engine và một snapshot repository nằm ngoài failure domain của cluster. Không sao chép trực tiếp thư mục data node đang chạy để làm backup; filesystem copy như vậy không bảo đảm tính nhất quán của shard và metadata.

Một snapshot cần bao gồm các index chứa trace và các dữ liệu Jaeger phụ trợ mà triển khai sử dụng, ví dụ service/operation, dependency, sampling hoặc index metadata. Tên index thay đổi theo phiên bản, backend và cấu hình prefix; hãy lấy danh sách từ cluster thật thay vì giả định một pattern cố định.

Ví dụ tạo snapshot trên một cluster dành riêng cho Jaeger:

~~~http
PUT /_snapshot/jaeger-repository/jaeger-full-2026-12-09?wait_for_completion=true
{
  "include_global_state": true,
  "metadata": {
    "purpose": "jaeger-disaster-recovery",
    "jaeger_version": "2.23.0",
    "config_commit": "7d4e2c1"
  }
}
~~~

Ví dụ này dùng snapshot API tương thích với Elasticsearch/OpenSearch và giả định repository đã được đăng ký, xác minh. Với cluster dùng chung, chỉ định chính xác các index và metadata cần thiết thay vì backup tất cả dữ liệu không liên quan.

Sau khi tạo snapshot, kiểm tra trạng thái và shard failures:

~~~http
GET /_snapshot/jaeger-repository/jaeger-full-2026-12-09/_status
~~~

Chỉ coi backup thành công khi snapshot ở trạng thái thành công và không có shard bị bỏ sót ngoài chính sách được chấp nhận. Lưu snapshot name, repository, thời điểm bắt đầu/kết thúc, cluster version, danh sách index và kết quả kiểm tra trong backup manifest.

Snapshot Elasticsearch mặc định có thể chứa cluster state và metadata như index templates, ingest pipelines và lifecycle policies; node configuration files, security configuration files và repository registration cần được quản lý riêng theo tài liệu của Elastic. Với OpenSearch, global state và các system index của plugin có quy tắc riêng; ví dụ ISM policies được lưu trong system index và cần có thứ tự restore phù hợp. Đọc đúng tài liệu engine/version trước khi chọn `include_global_state`.

## 8. Backup Kafka khi dùng buffer

Nếu Jaeger dùng Kafka giữa Collector và Ingester, cần lưu cả dữ liệu topic và cấu hình để consumer có thể tiếp tục xử lý:

- Topic names và partition count.
- Replication factor, min ISR và retention settings.
- ACL, SASL/TLS và broker endpoints.
- Record format/encoding và schema registry nếu có.
- Consumer group IDs và cách quản lý committed offsets.
- Retention budget và lag tối đa chấp nhận.
- Quy trình mirror/replicate hoặc lưu bản sao topic ở failure domain khác nếu RPO yêu cầu.

Replication trong Kafka tăng khả năng chịu lỗi broker nhưng không phải bản backup độc lập. Lỗi thao tác xóa topic, retention hết hạn hoặc hỏng logic dữ liệu có thể ảnh hưởng mọi replica. Nếu cần phục hồi dữ liệu sau sự cố toàn cụm, cần một chiến lược backup/replication sang miền lỗi khác.

Kafka `__consumer_offsets` lưu committed offsets của consumer groups. Khi phục hồi broker hoặc chuyển sang cluster khác, không được mặc định offsets và topic data sẽ đồng bộ theo cách mong muốn. Hãy quyết định rõ:

- Tiếp tục từ committed offsets đã được khôi phục, nếu chúng khớp với topic data.
- Hoặc reset consumer group về offset có chủ đích để replay một khoảng record.

Reset quá xa về phía trước có thể bỏ qua trace; reset về phía sau có thể tạo duplicate. Nếu storage write là idempotent, replay có thể an toàn hơn, nhưng vẫn phải theo dõi duplicate và retention.

## 9. Sao lưu các dependency ngoài trace storage

Một Jaeger deployment có thể phụ thuộc vào những dịch vụ không lưu trace chính:

| Dependency | Cần giữ |
| --- | --- |
| Prometheus-compatible metrics backend cho SPM | Endpoint, auth, retention và snapshot/backup dữ liệu metrics nếu cần lịch sử |
| Archive storage | Bucket/container, object metadata, lifecycle, encryption key và IAM |
| Dependency aggregation job | Image/version, Spark job config, lịch chạy, input/output storage và credentials |
| DNS/Ingress/Load balancer | Hostname, route, certificate, health check và external base path |
| Secret manager/KMS | Secret references, key IDs, policy, recovery role và quy trình mở khóa |
| Object storage snapshot repository | Bucket, prefix, versioning, lifecycle, encryption và access policy |
| Custom component registry | Image digest, builder config, plugin versions và provenance |

Service Performance Monitoring cần một metrics backend tương thích; phục hồi trace storage mà quên metrics backend có thể khiến tab Monitor không có lịch sử. Service dependency graph cũng có thể cần job bên ngoài để tổng hợp dữ liệu và ghi dependency links. Hãy backup cấu hình, lịch chạy và dữ liệu đầu ra của các thành phần đó nếu chúng thuộc yêu cầu phục hồi.

## 10. Đồng bộ mốc backup giữa các thành phần

Snapshot storage, Kafka và cấu hình không nhất thiết diễn ra cùng một thời điểm. Với hệ thống đang ingest liên tục, snapshot của storage có thể chứa dữ liệu đến mốc khác với record còn trong Kafka.

Một quy trình backup nhất quán nên:

1. Ghi nhận Jaeger version, config commit và thời điểm bắt đầu.
2. Ghi lại Kafka consumer lag và committed offsets.
3. Nếu cần mốc nhất quán chặt, tạm dừng hoặc giới hạn ingest theo quy trình đã kiểm thử.
4. Chờ exporter queue và ingester xử lý hết dữ liệu cần đưa vào snapshot, hoặc ghi rõ phần backlog sẽ được replay.
5. Tạo snapshot storage và xác nhận trạng thái thành công.
6. Ghi nhận Kafka topic/offset/retention và snapshot metadata.
7. Lưu backup manifest cùng checksum hoặc ID của các artifact.
8. Khôi phục ingest và xác nhận pipeline hoạt động bình thường.

Không nhất thiết phải dừng ingest cho mọi snapshot. Elasticsearch/OpenSearch snapshot được thiết kế để chụp dữ liệu đang hoạt động; tuy nhiên, snapshot không phải một giao dịch phân tán nguyên tử giữa storage, Kafka và cấu hình. Với RPO chặt, cần ghi rõ mốc dữ liệu và kế hoạch replay.

## 11. Backup manifest để liên kết các artifact

Mỗi lần backup nên có một manifest ghi lại những gì đã được lưu:

~~~yaml
backup:
  id: jaeger-prod-2026-12-09T020000Z
  created_at: "2026-12-09T02:00:00Z"
  environment: production

jaeger:
  version: 2.23.0
  image_digest: sha256:REPLACE_WITH_VERIFIED_DIGEST
  config_commit: 7d4e2c1
  roles:
    - collector
    - query
    - ingester

storage:
  engine: opensearch
  version: REPLACE_WITH_TESTED_VERSION
  repository: jaeger-repository
  snapshot: jaeger-full-2026-12-09
  status: SUCCESS

kafka:
  enabled: true
  topics:
    - name: jaeger-spans
      partitions: 12
      replication_factor: 3
  consumer_group: jaeger-ingesters
  offsets_recorded_at: "2026-12-09T02:00:00Z"

dependencies:
  secret_bundle_reference: vault://recovery/jaeger/prod/2026-12-09
  kubernetes_manifest_commit: 7d4e2c1
  ui_config_commit: 7d4e2c1
~~~

Manifest chỉ chứa tham chiếu và metadata phục hồi, không chứa password, token hoặc private key. Mỗi trường phải được điền bằng dữ liệu thực tế; các giá trị placeholder không phải bằng chứng backup đã hoàn tất.

## 12. Kiểm tra backup và lưu giữ bản sao

Một job backup thành công về mặt kỹ thuật chưa chứng minh có thể phục hồi. Cần kiểm tra:

- Snapshot repository vẫn truy cập được từ failure domain độc lập.
- Snapshot status là `SUCCESS`, shard failures bằng 0 hoặc đã được chấp thuận rõ.
- Object storage có versioning/retention và encryption phù hợp.
- Backup manifest khớp snapshot name, version, commit và thời điểm.
- Secret bundle có thể giải mã bằng recovery role được kiểm soát.
- Image digest còn tồn tại trong registry hoặc artifact mirror.
- Helm chart, CRD, plugin và custom binaries còn tải được.
- Có ít nhất một bản sao backup được bảo vệ khỏi quyền xóa của tài khoản vận hành thường ngày.

Áp dụng quy tắc lưu giữ phù hợp với RPO, RTO và chính sách dữ liệu. Ví dụ có thể giữ snapshot hằng giờ trong thời gian ngắn, snapshot hằng ngày trong vài tuần và bản dài hạn theo yêu cầu kiểm toán. Lịch cụ thể phải dựa trên dung lượng, chi phí và thời gian phục hồi.

## 13. Quy trình restore storage

Khi cần phục hồi trace storage:

1. Chọn snapshot có thời điểm phù hợp với RPO và xác minh repository.
2. Dựng cluster Elasticsearch/OpenSearch với phiên bản tương thích theo ma trận restore của engine.
3. Đăng ký snapshot repository bằng credentials và quyền cần thiết.
4. Khôi phục metadata, templates, aliases và policies theo chiến lược đã kiểm thử.
5. Khôi phục các index chứa trace và dữ liệu Jaeger phụ trợ.
6. Theo dõi shard recovery và cluster health.
7. Xác minh index, mapping, alias và lifecycle policy sau restore.
8. Chỉ mở lại ghi dữ liệu sau khi xác nhận cluster có thể nhận bulk requests.

Không restore snapshot vào cluster production đang có index trùng tên mà chưa kiểm tra xung đột. Tùy engine, cần đóng, đổi tên hoặc xóa index hiện hữu trước khi restore. Đừng bật khôi phục global state một cách máy móc vì metadata trong snapshot có thể ghi đè cấu hình của cluster đích.

Với OpenSearch, nếu khôi phục ISM, cần đọc hướng dẫn đúng phiên bản về thứ tự restore index được quản lý và system index `.opendistro-ism-config`. Với Elasticsearch, xác minh index templates, ILM policies, aliases và feature states theo hướng dẫn của phiên bản tương ứng.

## 14. Quy trình restore Jaeger và dependency

Sau khi storage sẵn sàng:

1. Checkout đúng Git commit của Jaeger config và Kubernetes manifests trong backup manifest.
2. Lấy đúng Jaeger image digest và chart/operator version.
3. Khôi phục Secret references, credentials, certificate, CA và IAM permissions.
4. Khôi phục Kafka topics và ACL nếu dùng buffer; xác minh retention và partition.
5. Quyết định consumer group tiếp tục từ offsets nào hoặc replay từ đâu.
6. Khôi phục metrics backend và archive access nếu chúng thuộc phạm vi RTO.
7. Triển khai Query, Collector và Ingester với config đã khóa phiên bản.
8. Kiểm tra health endpoint, metrics endpoint, OTLP receiver và kết nối storage.
9. Gửi trace thử nghiệm, lấy trace theo ID và tìm theo service/operation.
10. Kiểm tra consumer lag, exporter queue, lỗi storage và độ mới của dữ liệu.

Nếu phải nâng cấp đồng thời trong quá trình disaster recovery, đọc release notes và schema migration instructions trước. Jaeger components stateless, nhưng storage schema có thể cần bước chuyển đổi. Không giả định có thể chạy binary mới với snapshot cũ hoặc downgrade về binary cũ sau khi schema đã thay đổi.

## 15. Kiểm tra tính toàn vẹn sau restore

Một restore được coi là đạt khi dữ liệu và hành vi đều được xác minh:

- Số index và trạng thái shard đúng với phạm vi backup.
- Một tập trace ID mẫu từ trước backup có thể truy xuất.
- Trace có đủ span, parent-child relationship và timestamps hợp lý.
- Service/operation list xuất hiện như mong đợi.
- Search theo time range và attributes hoạt động.
- Query đọc đúng backend vừa phục hồi.
- Kafka consumer không bỏ qua record chưa xử lý; lag giảm theo kế hoạch.
- OTLP ingest mới ghi được trace vào storage.
- Metrics/SPM, dependency graph và archive hoạt động nếu thuộc phạm vi.
- Log không có lỗi auth, TLS, mapping hoặc schema.

Nên lưu một tập trace ID kiểm chứng trong backup manifest hoặc bộ kiểm thử phục hồi, nhưng tránh đưa trace ID chứa thông tin nhạy cảm vào tài liệu không được bảo vệ.

## 16. Kiểm thử restore định kỳ

Thực hiện restore drill trong môi trường cô lập thay vì chỉ kiểm tra backup job:

1. Chọn một snapshot gần đây.
2. Dựng storage cluster tạm thời ở phiên bản tương thích.
3. Restore index và metadata.
4. Triển khai Jaeger từ image digest và config commit đã ghi.
5. Cấp secrets qua recovery role.
6. Nếu có Kafka, dựng hoặc kết nối cluster test và kiểm tra offsets/replay plan.
7. Truy vấn trace ID đã chọn và tìm kiếm theo service.
8. Gửi trace mới qua OTLP.
9. Đo thời gian từ lúc bắt đầu đến khi query thành công.
10. Ghi lại dữ liệu thiếu, bước thủ công và thời gian thực tế.

So sánh thời gian thực tế với RTO, và mốc dữ liệu phục hồi với RPO. Nếu vượt mục tiêu, sửa lịch snapshot, dung lượng mạng, automation, quyền truy cập hoặc runbook rồi thử lại.

## 17. Những lỗi backup/restore thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Jaeger khởi động nhưng không kết nối storage | Thiếu secret, CA hoặc endpoint | Khôi phục secret reference, certificate chain và network policy |
| Query trả rỗng sau restore | Restore thiếu trace index hoặc Query trỏ sai backend | Kiểm tra index list, alias và `jaeger_query.storage.traces` |
| Search service/operation thiếu | Thiếu index phụ trợ hoặc metadata/template | Khôi phục đủ các index và template của Jaeger |
| Snapshot có trạng thái partial | Một hoặc nhiều shard không được backup | Xác định shard lỗi và tạo snapshot hoàn chỉnh |
| Restore bị từ chối do version | Snapshot/index không tương thích phiên bản đích | Dùng phiên bản tương thích hoặc lộ trình migration được hỗ trợ |
| Kafka consumer bỏ qua record | Offset được phục hồi ở vị trí quá mới | Dừng consumer và xác định offset replay có kiểm soát |
| Kafka tạo duplicate sau restore | Offset được reset về phía sau | Chấp nhận replay có chủ đích, dùng idempotent storage và theo dõi |
| SPM không có lịch sử | Metrics backend không được backup/restore | Phục hồi metrics storage hoặc chấp nhận mất lịch sử theo RPO |
| Archive không đọc được | Thiếu bucket, key, IAM hoặc object metadata | Khôi phục dependency và quyền truy cập archive |
| UI khác với trước sự cố | Thiếu UI config hoặc dùng commit khác | Checkout đúng UI config commit |
| Custom build không chạy | Thiếu builder manifest hoặc component version | Dựng lại từ source/artifact đã khóa phiên bản |
| Không đạt RTO | Restore chưa tự động hóa hoặc storage quá lớn | Diễn tập, song song hóa hợp lý và tối ưu đường truyền |

## 18. Bài thực hành

Tạo một môi trường lab Jaeger v2 có OTLP Collector, Query, Kafka (nếu cần) và Elasticsearch/OpenSearch. Mục tiêu là phục hồi một bản triển khai từ các artifact đã lưu:

1. Đưa YAML, UI config, Helm values và manifests vào Git.
2. Ghi Jaeger image digest, storage version, chart/operator version và commit SHA vào release lock.
3. Tạo secret trong secret manager và chỉ lưu reference trong cấu hình.
4. Đăng ký snapshot repository ngoài cluster storage.
5. Gửi một tập trace thử nghiệm và ghi một số trace ID để xác minh.
6. Tạo snapshot, kiểm tra status và ghi backup manifest.
7. Nếu có Kafka, lưu topic configuration, ACL, retention, group ID và offsets.
8. Tạo một cluster storage mới ở phiên bản tương thích.
9. Restore snapshot, triển khai Jaeger từ đúng image/config đã khóa.
10. Cấp lại secrets/certificates và khôi phục Kafka dependency.
11. Truy vấn trace ID mẫu, tìm theo service/operation và gửi trace mới qua OTLP.
12. Đo RPO/RTO thực tế, ghi lại các bước thủ công và cập nhật runbook.

Người học hoàn thành khi liệt kê được đầy đủ tài sản cần backup, tạo được snapshot có thể kiểm tra, khôi phục được cấu hình cùng dependency, truy vấn lại được trace mẫu và giải thích được vì sao replication hoặc Git config riêng lẻ không thay thế một kế hoạch backup/restore hoàn chỉnh.

## 19. Checklist vận hành

- [ ] RPO và RTO đã được xác định cho trace, Kafka, metrics và archive.
- [ ] YAML, UI config, Helm values và manifests được quản lý trong Git.
- [ ] Jaeger image digest, storage version và chart/operator version được khóa.
- [ ] Custom distribution có builder manifest và dependency versions.
- [ ] Secrets, certificates, CA và KMS recovery được backup mã hóa.
- [ ] Storage snapshot repository nằm ngoài failure domain của cluster.
- [ ] Snapshot bao gồm trace indices và metadata Jaeger cần thiết.
- [ ] Snapshot status và shard failures được kiểm tra.
- [ ] Kafka topic settings, ACL, retention và consumer offsets được ghi lại.
- [ ] Metrics/SPM, archive và dependency aggregation được đưa vào phạm vi nếu cần.
- [ ] Backup manifest liên kết snapshot, commit, image digest và secret reference.
- [ ] Có restore runbook và tập trace ID mẫu để xác minh.
- [ ] Restore drill được thực hiện định kỳ và đo RPO/RTO thực tế.

## 20. Tài liệu tham khảo

- [Jaeger v2.23 – Deployment](https://www.jaegertracing.io/docs/2.23/deployment/): vai trò các component, cấu hình deployment và nguyên tắc nâng cấp.
- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): YAML config, environment references, `--config`, `--set` và storage extensions.
- [Jaeger v2.23 – Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/): các backend lưu trữ và cấu hình liên quan.
- [Jaeger v2.23 – Kafka](https://www.jaegertracing.io/docs/2.23/storage/kafka/): Kafka buffer, collector/ingester và consumer configuration.
- [Elasticsearch – Snapshot and Restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore): snapshot repository, nội dung snapshot và compatibility khi restore.
- [OpenSearch – Snapshot and Restore](https://docs.opensearch.org/latest/opensearch/snapshot-restore/): tạo, kiểm tra và phục hồi snapshot cùng global state.
- [OpenSearch – Restoring ISM from a Snapshot](https://docs.opensearch.org/latest/im-plugin/ism/restore/): thứ tự phục hồi index được quản lý và system index ISM.
- [Kubernetes – ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/): quản lý cấu hình không bí mật cho workload.
- [Kubernetes – Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): quản lý thông tin nhạy cảm và quyền truy cập Secret.
