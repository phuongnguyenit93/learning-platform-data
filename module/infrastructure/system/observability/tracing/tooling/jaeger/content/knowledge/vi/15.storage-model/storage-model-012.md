# Tách môi trường học tập, kiểm thử và sản xuất trong cấu hình lưu trữ

## Mục tiêu và bối cảnh

Một tổ chức thường chạy cùng ứng dụng ở nhiều môi trường: máy cá nhân hoặc môi trường học tập, kiểm thử tích hợp/staging và production. Cả ba môi trường đều có thể gửi trace OTLP đến Jaeger, nhưng yêu cầu lưu trữ khác nhau. Môi trường học tập cần dễ khởi động và có thể xóa dữ liệu; kiểm thử cần dữ liệu ổn định đủ để tái hiện lỗi; production cần độ bền, kiểm soát truy cập, dung lượng và retention được quản lý.

Nếu các môi trường ghi trace vào cùng một backend mà không có ranh giới rõ, người vận hành có thể tìm nhầm trace, dashboard bị trộn dữ liệu, dữ liệu thử nghiệm làm tăng chi phí production hoặc người dùng ở môi trường thấp truy cập được trace nhạy cảm. Chỉ thêm `deployment.environment.name` vào resource không tự tạo ranh giới bảo mật trong storage.

Jaeger v2 tách cấu hình nhận trace, storage exporter và query service. Vì vậy, cần bảo đảm exporter ghi vào đúng backend của môi trường và Jaeger Query đọc đúng backend tương ứng. Cách vận hành dễ kiểm soát nhất là triển khai Jaeger riêng theo môi trường, dùng cấu hình và thông tin truy cập storage riêng. Khi cần chia sẻ hạ tầng, phải tách index/keyspace/tenant và quyền truy cập ở backend, đồng thời cấu hình query đúng phạm vi.

Bài học này thuộc chương **Mô hình lưu trữ** của module `OBSERVABILITY_TRACING_TOOLING_JAEGER`. Mục tiêu là thiết kế ranh giới dữ liệu cho môi trường học tập, kiểm thử và sản xuất; cấu hình storage theo môi trường; quản lý endpoint, credentials, retention và quyền truy cập; sau đó kiểm chứng trace không bị ghi hoặc truy vấn nhầm môi trường.

## Nguyên tắc thiết kế ranh giới môi trường

Mỗi môi trường nên có một đường dữ liệu dễ nhận diện:

```mermaid
flowchart TB
    subgraph DEV[Học tập / local]
      DA[Ứng dụng dev] --> DJ[Jaeger dev]
      DJ --> DS[(Memory hoặc storage dev)]
    end
    subgraph TEST[Kiểm thử / staging]
      TA[Ứng dụng test] --> TJ[Jaeger test]
      TJ --> TS[(Storage test riêng)]
    end
    subgraph PROD[Sản xuất]
      PA[Ứng dụng production] --> PJ[Jaeger production]
      PJ --> PS[(Storage production bền vững)]
    end
```

Các nguyên tắc chính:

1. **Tách luồng ingest:** ứng dụng dev, test và production gửi OTLP đến endpoint của đúng môi trường.
2. **Tách storage:** mỗi môi trường ghi vào backend, database, index prefix hoặc tenant được quy định rõ.
3. **Tách query:** Jaeger Query/UI của môi trường chỉ đọc dữ liệu mà người dùng môi trường đó được phép xem.
4. **Tách credentials:** mỗi Jaeger deployment dùng tài khoản hoặc secret có quyền tối thiểu trên vùng storage tương ứng.
5. **Tách retention và capacity:** môi trường thấp có thể giữ dữ liệu ngắn hơn; production có ngân sách dung lượng và chính sách xóa rõ ràng.
6. **Tách quyền vận hành:** quyền thay đổi storage production, xem trace nhạy cảm và xóa dữ liệu phải được kiểm soát riêng.

`service.name` nên giữ ổn định giữa các môi trường, ví dụ `checkout-service`. Dùng resource attribute `deployment.environment.name` để nhận diện `dev`, `test` hoặc `production`. Hai trường này mô tả nguồn phát; ranh giới dữ liệu thực tế vẫn phải được thực thi ở endpoint, backend, tenant và quyền truy cập.

## Chọn mô hình triển khai storage

### Mô hình khuyến nghị: Jaeger và storage riêng cho từng môi trường

Mỗi môi trường có Jaeger deployment và backend storage riêng. Production có thể dùng cụm Elasticsearch/OpenSearch hoặc backend bền vững đã được tổ chức vận hành; test có backend độc lập với dữ liệu fixture; dev có thể dùng in-memory storage.

| Môi trường | Jaeger deployment | Storage | Retention và vận hành |
|---|---|---|---|
| Học tập/local | Instance local hoặc namespace dev | In-memory hoặc backend nhỏ riêng | Dữ liệu tạm; có thể mất khi restart hoặc xóa khi kết thúc bài thực hành. |
| Kiểm thử/staging | Deployment riêng | Backend/index/database riêng | Giữ đủ lâu cho test, regression và điều tra lỗi; có thể reset theo lịch. |
| Production | Deployment có HA theo yêu cầu | Backend bền vững, được giám sát và backup | Retention theo chính sách, capacity planning, bảo mật và quy trình khôi phục. |

Ưu điểm của mô hình này là ranh giới rõ: endpoint OTLP, storage exporter, query endpoint, credentials và vòng đời dữ liệu đều gắn với một môi trường. Một thao tác dọn dữ liệu test khó có thể tác động nhầm đến production nếu quyền và backend đã tách đúng.

### Mô hình dùng chung cụm storage nhưng tách vùng dữ liệu

Trong một số tổ chức, nhiều Jaeger deployment dùng chung một cụm Elasticsearch/OpenSearch để tiết kiệm hạ tầng. Khi đó, mỗi môi trường cần index prefix hoặc vùng dữ liệu riêng, tài khoản backend riêng và quyền truy cập chỉ giới hạn trong vùng đó.

Ví dụ:

| Môi trường | Index prefix ví dụ | Tài khoản storage |
|---|---|---|
| Dev | `jaeger-dev` | `jaeger_dev_writer` / `jaeger_dev_reader` |
| Test | `jaeger-test` | `jaeger_test_writer` / `jaeger_test_reader` |
| Production | `jaeger-prod` | `jaeger_prod_writer` / `jaeger_prod_reader` |

Index prefix giúp tách tên index và hỗ trợ quản lý retention theo nhóm. Tuy nhiên, prefix **không tự nó là ranh giới bảo mật**. Nếu cùng một credential có quyền đọc mọi index, Jaeger dev vẫn có thể truy vấn dữ liệu production. Cần index-level privileges, tenant isolation hoặc cơ chế phân quyền tương ứng của backend. Với dữ liệu nhạy cảm hoặc yêu cầu tuân thủ cao, cụm/cluster riêng thường dễ chứng minh ranh giới hơn.

Không nên để một Jaeger Query phục vụ tất cả môi trường rồi chỉ dựa vào service name hoặc UI filter để ngăn truy cập chéo. Phân quyền phải được áp dụng tại lớp query/API và storage, không chỉ ở cách người dùng chọn filter.

## Cấu hình Jaeger v2 theo môi trường

Jaeger v2 sử dụng cấu hình Collector-style. Storage được khai báo trong `jaeger_storage` extension; storage exporter tham chiếu backend để ghi trace; `jaeger_query` tham chiếu backend để đọc trace. Hai phía phải trỏ cùng backend trong một deployment.

Ví dụ cấu hình cho một deployment dùng Elasticsearch:

```yaml
extensions:
  jaeger_storage:
    backends:
      traces_backend:
        elasticsearch:
          server_urls:
            - ${env:ES_URL}
          auth:
            basic:
              username: ${env:ES_USERNAME}
              password: ${env:ES_PASSWORD}
          indices:
            index_prefix: ${env:ES_INDEX_PREFIX}

  jaeger_query:
    storage:
      traces: traces_backend

exporters:
  jaeger_storage_exporter:
    trace_storage: traces_backend

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Đây là template cho một môi trường. Các biến môi trường phải được cung cấp cho process Jaeger trước khi khởi động. Không commit username/password thật vào file cấu hình hoặc repository.

### Giá trị theo từng môi trường

Cùng template có thể được triển khai với các biến khác nhau:

| Biến | Dev | Test | Production |
|---|---|---|---|
| `ES_URL` | Endpoint storage dev | Endpoint storage test | Endpoint storage production |
| `ES_INDEX_PREFIX` | `jaeger-dev` | `jaeger-test` | `jaeger-prod` |
| `ES_USERNAME` | Tài khoản dev | Tài khoản test | Tài khoản production riêng |
| `ES_PASSWORD` | Secret dev | Secret test | Secret production riêng |

Trong Collector configuration, `${env:VAR}` lấy giá trị từ môi trường của tiến trình. Nếu biến bắt buộc chưa được đặt hoặc rỗng, cấu hình có thể không khởi động hoặc backend không kết nối được. Hãy kiểm tra cách xử lý biến môi trường của phiên bản Jaeger/Collector đang dùng và không giả định giá trị mặc định an toàn cho credentials.

### Storage exporter và Query phải khớp

Hai cấu hình sau phải tham chiếu cùng backend name:

```yaml
exporters:
  jaeger_storage_exporter:
    trace_storage: traces_backend

extensions:
  jaeger_query:
    storage:
      traces: traces_backend
```

Nếu exporter ghi vào `traces_backend` nhưng query đọc `test_backend`, ingest có thể thành công nhưng UI không thấy trace vừa gửi. Trong mô hình tách môi trường, lỗi này dễ xuất hiện khi copy config từ dev sang test hoặc production mà chỉ đổi một phía.

## Ví dụ cấu hình cho ba môi trường

### Học tập/local với in-memory storage

In-memory storage phù hợp cho bài thực hành hoặc demo nhỏ:

```yaml
extensions:
  jaeger_storage:
    backends:
      local_memory:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: local_memory

exporters:
  jaeger_storage_exporter:
    trace_storage: local_memory

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

In-memory storage không bền vững. Dữ liệu có thể mất khi Jaeger restart hoặc container bị thay thế; không dùng nó làm production backend hoặc nơi lưu bằng chứng cần giữ lâu dài.

### Kiểm thử với index prefix riêng

Ví dụ biến môi trường cho test:

```bash
ES_URL=https://es-test.internal:9200
ES_INDEX_PREFIX=jaeger-test
ES_USERNAME=jaeger_test_writer
ES_PASSWORD=<inject-from-secret-store>
```

Tài khoản test chỉ nên có quyền trên index test. Nếu test cần dữ liệu production đã ẩn danh, hãy tạo một bản dữ liệu đã xử lý theo quy trình được phê duyệt rồi nạp vào test storage; không cấp quyền đọc trực tiếp toàn bộ production chỉ để thuận tiện debug.

### Production với backend bền vững

Production cần cấu hình backend riêng và credentials riêng. Ví dụ biến:

```bash
ES_URL=https://es-prod.internal:9200
ES_INDEX_PREFIX=jaeger-prod
ES_USERNAME=jaeger_prod_writer
ES_PASSWORD=<inject-from-secret-store>
```

Backend production cần có capacity, replication, backup/restore, retention và alerting. Giá trị `index_prefix` giúp nhận diện dữ liệu của Jaeger deployment; chính sách rollover và xóa index cần được thiết kế phù hợp với cách Jaeger storage tạo index và phiên bản backend đang chạy.

Không dùng cùng một tài khoản admin cho Jaeger dev, test và production. Tài khoản ghi của Jaeger chỉ cần quyền tạo/ghi index cần thiết; tài khoản query chỉ cần quyền đọc. Nếu Jaeger dùng một credential cho cả write và query, giới hạn quyền của credential theo đúng index prefix của môi trường đó.

## Quản lý cấu hình bằng file và overlay

Có thể duy trì một template chung và các giá trị riêng theo môi trường:

```text
jaeger/
  config.yaml
  environments/
    dev.env
    test.env
    production.env
```

File template chứa cấu trúc pipeline và `${env:...}` placeholders. Các file môi trường chỉ chứa giá trị không bí mật hoặc được dùng trong quy trình triển khai có kiểm soát. Secrets nên đến từ secret manager hoặc Kubernetes Secret, không được commit vào file `.env`.

Một cách khác là dùng config file riêng cho mỗi môi trường:

```text
config-dev.yaml
config-test.yaml
config-production.yaml
```

Dùng file riêng giúp reviewer nhìn rõ backend được chọn, nhưng dễ bị drift nếu copy/paste. Dùng template chung giúp giảm drift, nhưng cần xác nhận mọi biến bắt buộc được cấp đúng. Dù chọn cách nào, pipeline, exporter và query storage phải được kiểm tra cùng nhau.

Không nên để một file cấu hình production chứa cả ba backend rồi trông chờ người vận hành nhớ đổi tên backend thủ công. Cấu hình triển khai phải xác định rõ backend active và endpoint tương ứng của môi trường.

## Tách môi trường trong Kubernetes

Kubernetes namespace có thể giúp tách resource và quyền vận hành. Ví dụ:

```text
observability-dev
  jaeger
  jaeger-config
  jaeger-storage-credentials

observability-test
  jaeger
  jaeger-config
  jaeger-storage-credentials

observability-prod
  jaeger
  jaeger-config
  jaeger-storage-credentials
```

Mỗi namespace có Jaeger Deployment/Service, ConfigMap và Secret riêng. Ứng dụng trong namespace tương ứng gửi OTLP đến Service của Jaeger cùng môi trường. Production có thể dùng một storage cluster riêng; nếu dùng chung cụm Elasticsearch/OpenSearch, credentials vẫn phải bị giới hạn vào index prefix production.

### ConfigMap cho cấu hình không bí mật

Ví dụ manifest rút gọn cho test:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: jaeger-config
  namespace: observability-test
data:
  config.yaml: |
    extensions:
      jaeger_storage:
        backends:
          traces_backend:
            elasticsearch:
              server_urls: ["${env:ES_URL}"]
              auth:
                basic:
                  username: "${env:ES_USERNAME}"
                  password: "${env:ES_PASSWORD}"
              indices:
                index_prefix: "${env:ES_INDEX_PREFIX}"
      jaeger_query:
        storage:
          traces: traces_backend
    receivers:
      otlp:
        protocols:
          grpc: {}
          http: {}
    processors:
      batch: {}
    exporters:
      jaeger_storage_exporter:
        trace_storage: traces_backend
    service:
      extensions: [jaeger_storage, jaeger_query]
      pipelines:
        traces:
          receivers: [otlp]
          processors: [batch]
          exporters: [jaeger_storage_exporter]
```

ConfigMap chỉ nên chứa cấu hình không bí mật và template. Không lưu password thực trong ConfigMap. Trong ví dụ, `jaeger_query` nằm dưới `extensions` cùng cấp với `jaeger_storage`; khi triển khai, hãy xác nhận indentation/schema đúng với file cấu hình hoàn chỉnh của Jaeger v2.

### Secret cho credentials

Tạo Secret bằng cơ chế quản lý secret của tổ chức. Ví dụ minh họa tham chiếu các key trong Secret:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger
  namespace: observability-test
spec:
  replicas: 1
  selector:
    matchLabels:
      app: jaeger
  template:
    metadata:
      labels:
        app: jaeger
    spec:
      containers:
        - name: jaeger
          image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
          args: ["--config", "/etc/jaeger/config.yaml"]
          env:
            - name: ES_URL
              value: "https://es-test.internal:9200"
            - name: ES_INDEX_PREFIX
              value: "jaeger-test"
            - name: ES_USERNAME
              valueFrom:
                secretKeyRef:
                  name: jaeger-storage-credentials
                  key: username
            - name: ES_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: jaeger-storage-credentials
                  key: password
          volumeMounts:
            - name: jaeger-config
              mountPath: /etc/jaeger
              readOnly: true
      volumes:
        - name: jaeger-config
          configMap:
            name: jaeger-config
```

Đây là ví dụ rút gọn để minh họa cách inject Secret và ConfigMap; cần bổ sung Service, probes, resource requests/limits, securityContext, TLS CA và chính sách rollout phù hợp với môi trường. Tên Secret trong namespace test không được tái sử dụng cho production.

### Network policy và RBAC

- Chỉ workload thuộc môi trường tương ứng được gửi OTLP đến Jaeger endpoint.
- Jaeger chỉ được kết nối đến storage backend được chỉ định.
- Query/UI của production chỉ mở cho nhóm người dùng được phép xem trace production.
- Namespace dev/test không có quyền đọc Secret hoặc index production.
- NetworkPolicy, service account và backend ACL cần được kiểm tra cùng nhau; namespace riêng không tự động cô lập traffic nếu cluster policy không bật hoặc không áp dụng.

## Đặt endpoint OTLP đúng môi trường

Ứng dụng phải gửi trace đến Jaeger hoặc Collector đúng môi trường. Ví dụ:

| Môi trường | OTLP/HTTP endpoint ví dụ | Resource attribute |
|---|---|---|
| Dev | `http://jaeger.observability-dev:4318/v1/traces` | `deployment.environment.name=dev` |
| Test | `http://jaeger.observability-test:4318/v1/traces` | `deployment.environment.name=test` |
| Production | `https://jaeger.observability-prod:4318/v1/traces` | `deployment.environment.name=production` |

Trong Kubernetes, tên DNS thực tế phụ thuộc namespace, Service name và cluster domain. Ví dụ trên minh họa cách phân biệt endpoint; hãy dùng FQDN và TLS policy thực tế của cluster.

Nếu ứng dụng production vô tình trỏ đến Jaeger test, dữ liệu production có thể bị ghi vào storage test, nơi có retention ngắn hoặc quyền truy cập rộng hơn. Nếu ứng dụng test trỏ đến production, trace nhiễu có thể làm sai dashboard, tăng chi phí và làm lộ dữ liệu test trong hệ thống production. Hãy kiểm tra endpoint hiệu lực sau khi render Helm/Kustomize manifest, không chỉ xem file values.

## Tách retention, capacity và lifecycle

Retention cần phù hợp với giá trị điều tra và chi phí của từng môi trường:

| Môi trường | Chính sách tham khảo | Lý do |
|---|---|---|
| Dev | Ngắn, có thể reset thường xuyên | Ưu tiên vòng lặp học tập và tiết kiệm tài nguyên. |
| Test | Đủ dài cho regression, test suite và điều tra lỗi | Cần tái hiện lỗi qua nhiều lần chạy. |
| Production | Theo SLO, yêu cầu điều tra, compliance và ngân sách | Trace có thể cần cho incident response và audit vận hành. |

Không có một giá trị retention đúng cho mọi hệ thống. Hãy tính theo ingest rate, kích thước span, tỷ lệ sampling, số ngày giữ và overhead của index/backend.

Ước lượng dung lượng thô:

\[
Storage \approx SpansPerSecond \times AvgBytesPerSpan \times 86400 \times RetentionDays
\]

Ví dụ, một môi trường ghi trung bình 2.000 span/giây, mỗi span chiếm trung bình 1,5 KiB ở dạng lưu trữ, giữ 7 ngày:

\[
2000 \times 1536 \times 86400 \times 7 \approx 1.86\;TB
\]

Đây là ước lượng dữ liệu span thô, chưa tính replication, index overhead, compression, metadata, compaction và storage engine. Dùng số liệu thực tế từ backend để lập capacity plan.

Production nên có alert cho ingest rate, storage utilization, write failures, query latency, retention job và backup status. Dev/test có thể dùng quota nhỏ hơn nhưng không nên để một môi trường test ghi vô hạn vào backend dùng chung.

## Tách metrics storage và dependency data

Nếu Jaeger Monitor hoặc dependency graph dùng metrics backend riêng, cần áp dụng cùng nguyên tắc tách môi trường. Không để Jaeger Query của test đọc metrics production trong khi trace storage lại là test. Điều đó tạo dashboard không nhất quán và có thể làm lộ dữ liệu vận hành.

Với SpanMetrics Connector và Prometheus:

- Dùng Prometheus riêng theo môi trường hoặc tenant/label isolation được bảo vệ bằng quyền truy cập.
- Cấu hình Jaeger Query của môi trường đọc đúng Prometheus endpoint.
- Không dùng label `environment` làm biện pháp bảo mật duy nhất nếu người dùng vẫn có quyền query mọi series.

Với Elasticsearch/OpenSearch direct metrics query, cấu hình Jaeger Query dùng đúng backend/index scope của môi trường. Nếu dependency aggregation job ghi dữ liệu riêng, cũng cần phân tách output và quyền đọc.

## Các lỗi thường gặp khi tách môi trường

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Trace test xuất hiện trong Jaeger production | OTLP endpoint hoặc DNS của ứng dụng test trỏ nhầm | Kiểm tra endpoint hiệu lực và network route từ workload. |
| Trace production xuất hiện trong Jaeger test | ConfigMap/Secret/Helm values bị dùng nhầm | Kiểm tra release namespace, env variables và storage exporter. |
| Ingest thành công nhưng UI không thấy trace | Exporter ghi backend A, Query đọc backend B | So sánh `trace_storage` và `jaeger_query.storage.traces`. |
| Dev đọc được trace production | Dùng chung credential hoặc query/API không giới hạn index | Tạo credentials riêng, index-level ACL hoặc storage cluster riêng. |
| Dev và test ghi đè/ghi trộn index | Dùng cùng index prefix hoặc cùng backend scope | Đặt prefix/keyspace riêng và kiểm tra quyền backend. |
| Production hết dung lượng nhanh | Retention/quota không phù hợp hoặc traffic test bị gửi nhầm | Đo ingest rate, kiểm tra endpoint và áp dụng lifecycle policy. |
| Trace cũ biến mất sớm | Retention/index lifecycle áp dụng nhầm prefix | Rà soát selector/index pattern và lịch xóa. |
| Jaeger không khởi động sau khi chuyển môi trường | Thiếu env variable, Secret key hoặc endpoint sai | Kiểm tra config expansion, process environment và log startup. |
| Monitor test hiển thị số liệu production | Metrics backend dùng chung hoặc query scope không tách | Tách metrics store hoặc giới hạn quyền/query theo môi trường. |
| Query chậm sau khi dùng chung storage | Nhiều môi trường cạnh tranh tài nguyên | Đánh giá workload isolation, shard/index sizing và capacity. |

## Quy trình kiểm chứng trước khi đưa môi trường vào sử dụng

1. **Xác nhận cấu hình render:** xem config cuối cùng mà Jaeger process thực sự nạp, gồm env substitution và Secret references.
2. **Kiểm tra backend name:** exporter và query phải tham chiếu cùng backend trong deployment.
3. **Kiểm tra index scope:** xác nhận `index_prefix`, keyspace hoặc tenant đúng môi trường.
4. **Kiểm tra credentials:** thử quyền ghi và đọc bằng tài khoản tương ứng; xác nhận dev/test không đọc được vùng production.
5. **Kiểm tra OTLP route:** gửi một trace có service name cố định và environment attribute từ từng môi trường.
6. **Kiểm tra nơi ghi:** xác nhận trace chỉ xuất hiện trong backend/index dự kiến.
7. **Kiểm tra nơi đọc:** query bằng trace ID từ Jaeger UI/API của đúng môi trường.
8. **Kiểm tra truy cập chéo:** thử truy vấn từ Jaeger dev đến dữ liệu production và xác nhận bị từ chối theo policy.
9. **Kiểm tra retention:** xác nhận lifecycle rule chỉ tác động index/database của môi trường tương ứng.
10. **Ghi nhận baseline:** lưu ingest rate, storage usage, query latency và retention để theo dõi.

Không chỉ dựa vào tên service để xác nhận môi trường. Dùng trace ID thử nghiệm duy nhất, resource environment attribute, storage index và query endpoint để chứng minh đường đi dữ liệu.

## Checklist vận hành

- [ ] Mỗi môi trường có OTLP endpoint được cấu hình rõ ràng.
- [ ] Resource có `service.name` ổn định và `deployment.environment.name` đúng.
- [ ] Jaeger deployment/config được tách theo môi trường hoặc có cơ chế routing được kiểm soát.
- [ ] Storage exporter ghi vào backend/index/keyspace đúng môi trường.
- [ ] Jaeger Query đọc đúng backend/index scope tương ứng.
- [ ] Credentials dev, test và production tách riêng, theo least privilege.
- [ ] Index prefix riêng không bị xem nhầm là ranh giới bảo mật nếu ACL chưa giới hạn.
- [ ] ConfigMap chứa cấu hình, Secret chứa credentials; không commit secret thật.
- [ ] Kubernetes namespace, RBAC, NetworkPolicy và Service DNS phù hợp.
- [ ] Retention, quota, backup và capacity được thiết kế riêng theo môi trường.
- [ ] Metrics storage và dependency aggregation cũng được phân tách.
- [ ] Đã thử truy cập chéo và xác nhận policy từ chối đúng.
- [ ] Đã xác minh trace ID thử nghiệm chỉ xuất hiện ở môi trường đích.

## Ghi nhớ

Tách môi trường học tập, kiểm thử và production cần bắt đầu từ đường ingest, tiếp tục qua storage exporter và kết thúc ở query service. Mỗi môi trường phải ghi và đọc đúng vùng dữ liệu của nó. `service.name` và `deployment.environment.name` giúp nhận diện nguồn phát, nhưng không thay thế backend isolation hoặc access control.

Mô hình dễ vận hành nhất là Jaeger deployment và storage riêng cho từng môi trường. Nếu dùng chung cụm storage, phải tách index/keyspace/tenant, credentials và quyền query; index prefix đơn thuần không bảo vệ dữ liệu. Dev có thể dùng in-memory storage, test cần dữ liệu có thể tái hiện và production cần backend bền vững, retention, backup cùng capacity plan. Cuối cùng, kiểm chứng bằng trace ID thử nghiệm và thử truy cập chéo để chứng minh ranh giới thực sự có hiệu lực.

## Tài liệu tham khảo

- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): cấu hình storage extension, storage exporter, query và pipeline.
- [Jaeger v2.23 – Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/): các backend lưu trace và cấu hình tương ứng.
- [Jaeger v2.23 – Deployment](https://www.jaegertracing.io/docs/2.23/deployment/): triển khai Jaeger, cấu hình và vận hành backend.
- [OpenTelemetry Collector – Configuration](https://opentelemetry.io/docs/collector/configuration/): cấu trúc receiver, processor, exporter, connector và extension.
- [OpenTelemetry – Resource semantic conventions](https://opentelemetry.io/docs/specs/semconv/resource/): resource attributes như `service.name` và deployment environment.
- [Kubernetes – ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/): quản lý cấu hình không bí mật.
- [Kubernetes – Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): phân phối credentials và dữ liệu nhạy cảm cho workload.
- [Kubernetes – Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): giới hạn giao tiếp mạng giữa các workload.
