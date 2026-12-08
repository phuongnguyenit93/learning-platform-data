# Đưa cấu hình vào ConfigMap và thông tin bí mật vào Secret

Khi triển khai Jaeger v2 trên Kubernetes, nên quản lý cấu hình vận hành bằng ConfigMap và tách thông tin xác thực hoặc khóa riêng vào Secret. Cách phân tách này giúp thay đổi endpoint, pipeline, sampling và tùy chọn storage mà không phải đóng gói lại container image, đồng thời giới hạn quyền truy cập đối với mật khẩu, token và chứng chỉ.

Jaeger v2 dùng cấu hình YAML theo mô hình OpenTelemetry Collector. Pod cần nhận đúng file cấu hình, đúng biến môi trường và đúng tệp TLS trước khi tiến trình Jaeger khởi động. ConfigMap và Secret là hai cơ chế cung cấp dữ liệu cho Pod; chúng không tự xác thực schema Jaeger, không tự tạo kết nối storage và cũng không bảo đảm ứng dụng tự nạp lại cấu hình khi dữ liệu được cập nhật. Vì vậy, cần thiết kế cách mount, tham chiếu và rollout một cách rõ ràng.

## 1. Phân biệt ConfigMap và Secret

ConfigMap lưu cấu hình không nhạy cảm. Secret lưu dữ liệu cần kiểm soát truy cập, chẳng hạn mật khẩu storage, token, khóa riêng hoặc chứng chỉ client. Cả hai đều là tài nguyên Kubernetes theo namespace và có thể được Pod tham chiếu qua environment variable hoặc volume.

| Tiêu chí | ConfigMap | Secret |
| --- | --- | --- |
| Mục đích | Cấu hình không bí mật | Thông tin xác thực và dữ liệu nhạy cảm |
| Ví dụ | Receiver OTLP, pipeline, endpoint service, batch processor | Mật khẩu Elasticsearch/OpenSearch, token, TLS private key |
| Cách cung cấp cho Pod | Environment variable, volume, file | Environment variable, volume, file |
| Mã hóa mặc định | Không tự mã hóa dữ liệu trong etcd | Giá trị trong manifest thường được base64; base64 không phải mã hóa |
| Quyền truy cập | RBAC theo namespace/resource | Cần RBAC chặt hơn, hạn chế người và workload được đọc |
| Cập nhật | Volume có thể được kubelet cập nhật theo chu kỳ; env cần tạo Pod mới | Volume được cập nhật theo cơ chế projected volume; env cần tạo Pod mới |
| Dữ liệu nên đặt | Tham số vận hành có thể công khai nội bộ | Password, token, certificate/private key và credential |

Không đưa password, token, private key hoặc chuỗi kết nối chứa credential vào ConfigMap. Không coi Secret là nơi lưu dữ liệu tự động an toàn: cần cấu hình encryption at rest cho etcd, giới hạn RBAC, bảo vệ backup và kiểm soát quyền đọc trên node.

## 2. Xác định cấu hình Jaeger v2 cần cung cấp

Trước khi tạo tài nguyên Kubernetes, xác định tiến trình Jaeger sẽ chạy vai trò nào và cần những giá trị nào. Jaeger v2 có thể chạy với các cấu hình ingest/query hoặc một cấu hình kết hợp tùy cách triển khai. Mỗi Deployment chỉ nên nhận các giá trị mà vai trò đó cần.

Ví dụ một Jaeger v2 nhận OTLP và ghi trace vào backend Elasticsearch có thể cần:

**Cấu hình không bí mật trong ConfigMap**

- Địa chỉ OTLP receiver và protocol được bật.
- Tên backend logic và endpoint storage.
- Cấu hình traces pipeline, processor và exporter.
- Cấu hình query extension đọc backend logic tương ứng.
- Đường dẫn tới CA certificate hoặc client certificate nếu cần TLS.
- Tùy chọn batch, memory limiter và các giới hạn vận hành.

**Thông tin nhạy cảm trong Secret**

- Mật khẩu tài khoản ghi vào storage.
- Token hoặc credential mà backend yêu cầu.
- TLS client private key và certificate nếu dùng mutual TLS.
- Các thông tin xác thực khác theo chính sách của tổ chức.

Tên service, namespace, endpoint nội bộ và tên backend thường có thể nằm trong ConfigMap, nhưng cần tuân theo chính sách phân loại dữ liệu của tổ chức. Một URL có chứa username/password hoặc token phải được xem là dữ liệu nhạy cảm.

## 3. Tạo ConfigMap chứa file cấu hình Jaeger

ConfigMap có thể chứa toàn bộ file YAML Jaeger v2 dưới một key, ví dụ `config.yaml`. Kubernetes sẽ mount key đó thành file trong container.

Ví dụ manifest:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: jaeger-config
  namespace: observability
data:
  config.yaml: |
    extensions:
      jaeger_storage:
        backends:
          primary:
            elasticsearch:
              server_urls:
                - https://elasticsearch.observability.svc:9200
              username: jaeger_writer
              password: "${env:ES_PASSWORD}"
              tls:
                ca_file: /etc/jaeger/tls/ca.crt

      jaeger_query:
        storage:
          traces: primary

    receivers:
      otlp:
        protocols:
          grpc:
            endpoint: 0.0.0.0:4317
          http:
            endpoint: 0.0.0.0:4318

    processors:
      memory_limiter:
        check_interval: 1s
        limit_percentage: 75
      batch:
        timeout: 1s

    exporters:
      jaeger_storage_exporter:
        trace_storage: primary

    service:
      extensions: [jaeger_storage, jaeger_query]
      pipelines:
        traces:
          receivers: [otlp]
          processors: [memory_limiter, batch]
          exporters: [jaeger_storage_exporter]
~~~

Đây là cấu hình minh họa cho một Jaeger v2 distribution có các component và trường tương ứng. Cần đối chiếu schema storage backend, TLS và component với đúng release Jaeger đang triển khai. Nếu storage plugin của release dùng tên trường hoặc cấu trúc khác, điều chỉnh file theo tài liệu cùng phiên bản.

Giá trị tham chiếu environment trong ví dụ sẽ được thay bằng biến môi trường mà Collector configuration resolver đọc khi nạp YAML. ConfigMap chỉ lưu tên biến tham chiếu, không lưu password. Pod sẽ nhận biến đó từ Secret ở bước tiếp theo. Không thay tham chiếu này bằng password thật trong ConfigMap.

Tạo ConfigMap:

~~~bash
kubectl apply -f jaeger-configmap.yaml
kubectl get configmap jaeger-config -n observability
~~~

Nếu muốn tạo ConfigMap trực tiếp từ một file cấu hình đã chuẩn bị:

~~~bash
kubectl create configmap jaeger-config \
  --namespace observability \
  --from-file=config.yaml=./config.yaml \
  --dry-run=client -o yaml
~~~

Có thể chuyển output đã kiểm tra vào quy trình quản lý manifest của tổ chức. Không lưu credential trong file đầu vào. ConfigMap có giới hạn kích thước; cấu hình Jaeger thông thường nhỏ hơn giới hạn này, nhưng không nên dùng ConfigMap làm kho lưu artifact lớn hoặc dữ liệu nhị phân.

## 4. Tạo Secret cho thông tin xác thực

### 4.1. Tạo Secret từ nguồn dữ liệu được bảo vệ

Không commit password trực tiếp vào Git hoặc manifest Kubernetes thông thường. Một cách tạo Secret từ file được cấp qua kênh bảo mật:

~~~bash
kubectl create secret generic jaeger-storage-auth \
  --namespace observability \
  --from-file=password=./secure-input/storage-password.txt
~~~

File đầu vào phải được cấp bởi secret manager hoặc quy trình bảo mật của tổ chức, có quyền đọc giới hạn và không nằm trong repository. Lệnh trên tạo key tên `password` trong Secret `jaeger-storage-auth`.

Nếu tổ chức dùng External Secrets Operator, Secrets Store CSI Driver hoặc một secret manager, ưu tiên tích hợp nguồn bí mật đó để đồng bộ Secret hoặc mount dữ liệu trực tiếp theo chính sách nền tảng. Khi dùng manifest có trường `stringData`, chỉ render giá trị thật ở bước deploy bảo mật; không commit file đã render vào repository.

### 4.2. Base64 không phải mã hóa

Kubernetes Secret biểu diễn trường `data` bằng base64 trong YAML/JSON. Base64 chỉ là encoding, bất kỳ ai có nội dung đều có thể giải mã. Việc một giá trị xuất hiện dưới dạng chuỗi base64 không có nghĩa nó đã được bảo vệ.

Cần áp dụng các kiểm soát sau:

- Bật encryption at rest cho Secret trong etcd theo chính sách cluster.
- Giới hạn quyền `get`, `list`, `watch` Secret bằng RBAC; tránh cấp quyền đọc tất cả Secret trong namespace.
- Không cấp quyền đọc Secret cho ServiceAccount không cần thiết.
- Bảo vệ bản backup etcd và bản export Secret.
- Không in nội dung Secret vào log, CI output, terminal recording hoặc ticket.
- Xoay vòng credential và thu hồi credential cũ theo quy trình.

### 4.3. Kiểm tra metadata mà không hiển thị giá trị bí mật

Có thể xác nhận Secret tồn tại bằng:

~~~bash
kubectl describe secret jaeger-storage-auth -n observability
~~~

Lệnh này hiển thị metadata và tên key cùng kích thước, không cần in nội dung password. Tránh dùng `kubectl get secret -o yaml` hoặc `kubectl get secret -o json` trong phiên terminal được ghi lại, vì output có thể chứa giá trị base64.

## 5. Đưa Secret vào Pod bằng environment variable

Khi Jaeger cần password dưới dạng chuỗi cấu hình, dùng `secretKeyRef` để nạp đúng key vào biến môi trường:

~~~yaml
env:
  - name: ES_PASSWORD
    valueFrom:
      secretKeyRef:
        name: jaeger-storage-auth
        key: password
        optional: false
~~~

Khi container khởi động, biến môi trường `ES_PASSWORD` nhận giá trị từ Secret. File YAML trong ConfigMap tham chiếu biến đó bằng cú pháp environment interpolation mà Jaeger v2/Collector hỗ trợ.

Ưu điểm của cách này là file cấu hình vẫn không chứa password. Tuy nhiên, environment variable tồn tại trong môi trường của tiến trình và có thể bị lộ qua công cụ debug, dump process hoặc quyền truy cập Pod. Chỉ dùng khi ứng dụng hỗ trợ biến môi trường và chính sách bảo mật chấp nhận cách truyền này.

Một số lưu ý:

- Tên key `password` phải tồn tại trong Secret.
- Secret và Pod phải ở cùng namespace.
- Nếu key không tồn tại và `optional` là `false`, Pod/container không thể khởi chạy đúng như mong muốn.
- Không đặt password trong trường `value` trực tiếp của Deployment.
- Không dùng `envFrom` nếu chỉ cần một vài key; tham chiếu tường minh giúp tránh nạp nhầm hoặc xung đột tên biến.
- Thay đổi Secret không cập nhật environment variable của container đang chạy. Cần tạo Pod mới để nhận giá trị mới.

## 6. Mount Secret thành file cho TLS

Một số backend yêu cầu CA certificate, client certificate hoặc private key dưới dạng file. Khi đó, mount Secret thành volume chỉ đọc và tham chiếu đường dẫn trong cấu hình Jaeger.

Ví dụ tạo Secret TLS từ các file được cấp an toàn:

~~~bash
kubectl create secret generic jaeger-storage-tls \
  --namespace observability \
  --from-file=ca.crt=./secure-input/ca.crt \
  --from-file=tls.crt=./secure-input/client.crt \
  --from-file=tls.key=./secure-input/client.key
~~~

Trong Pod:

~~~yaml
volumes:
  - name: storage-tls
    secret:
      secretName: jaeger-storage-tls
      defaultMode: 0440

containers:
  - name: jaeger
    volumeMounts:
      - name: storage-tls
        mountPath: /etc/jaeger/tls
        readOnly: true
~~~

Các file sẽ xuất hiện dưới thư mục `/etc/jaeger/tls`. Cấu hình storage hoặc TLS của receiver/exporter có thể tham chiếu CA, certificate và key theo schema component thực tế. Ví dụ `ca_file`, `cert_file`, `key_file` là các tên thường gặp trong cấu hình TLS của Collector component; cần xác minh đúng trường được storage plugin hoặc component đang dùng hỗ trợ.

Nếu chỉ cần CA certificate công khai, có thể dùng ConfigMap cho CA certificate theo chính sách tổ chức. Private key và client credential vẫn phải nằm trong Secret. Không đưa private key vào ConfigMap chỉ vì muốn mount cùng thư mục.

Quyền file cần tương thích với UID/GID chạy Jaeger. Nếu container chạy non-root, kiểm tra quyền đọc volume; có thể cần `fsGroup` hoặc cấu hình quyền phù hợp. Không tăng quyền file rộng hơn cần thiết chỉ để khắc phục lỗi permission.

## 7. Mount ConfigMap và Secret trong Deployment

Ví dụ Deployment dưới đây kết hợp file cấu hình từ ConfigMap, password từ Secret qua environment variable và chứng chỉ TLS từ Secret volume:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger
  namespace: observability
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
          image: cr.jaegertracing.io/jaegertracing/jaeger:<pinned-version-or-digest>
          args:
            - --config=/etc/jaeger-config/config.yaml
          env:
            - name: ES_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: jaeger-storage-auth
                  key: password
                  optional: false
          ports:
            - name: otlp-grpc
              containerPort: 4317
            - name: otlp-http
              containerPort: 4318
          volumeMounts:
            - name: jaeger-config
              mountPath: /etc/jaeger-config
              readOnly: true
            - name: storage-tls
              mountPath: /etc/jaeger/tls
              readOnly: true
      volumes:
        - name: jaeger-config
          configMap:
            name: jaeger-config
            items:
              - key: config.yaml
                path: config.yaml
        - name: storage-tls
          secret:
            secretName: jaeger-storage-tls
            defaultMode: 0440
~~~

Thay image placeholder bằng release đã pin theo tag hoặc digest thực tế. Cờ `--config` và đường dẫn phải phù hợp với cách Jaeger v2 image được khởi chạy trong release đang dùng. Nếu image đã có command/args mặc định hoặc entrypoint wrapper riêng, kiểm tra tài liệu của image để tránh ghi đè command ngoài ý muốn.

Manifest giả định ConfigMap và hai Secret đã được tạo trong namespace `observability`. Nếu môi trường không dùng TLS client certificate, bỏ volume TLS và các tham chiếu file tương ứng. Nếu cấu hình Jaeger không dùng password storage, bỏ Secret environment variable. Chỉ mount những dữ liệu mà tiến trình cần.

Nếu Jaeger được tách thành nhiều Deployment theo vai trò ingest và query, mỗi Deployment có thể dùng ConfigMap riêng và chỉ mount Secret cần thiết. Ví dụ, query chỉ cần quyền đọc storage; ingest cần quyền ghi. Việc tách credential theo vai trò giúp giới hạn tác động khi một workload bị xâm nhập.

## 8. Tham chiếu cấu hình từ ConfigMap và Secret

Luồng nạp cấu hình có thể tóm tắt như sau:

~~~mermaid
flowchart TB
    CM[ConfigMap: config.yaml] -->|Volume mount| POD[Jaeger Pod]
    SEC[Secret: storage password] -->|secretKeyRef| ENV[Environment ES_PASSWORD]
    TLS[Secret: TLS files] -->|Read-only volume| FILES[Certificate và private key]
    POD --> CFG[Jaeger v2 đọc YAML]
    ENV --> CFG
    FILES --> CFG
    CFG --> R[OTLP receiver]
    CFG --> P[Processors]
    CFG --> E[Storage exporter]
    E --> S[(Storage backend)]
    S --> Q[Jaeger Query]
~~~

Có ba cơ chế khác nhau:

1. **Volume mount ConfigMap** cung cấp file YAML. Nội dung file không tự động trở thành environment variable.
2. **secretKeyRef** cung cấp giá trị Secret cho một environment variable. File YAML phải tham chiếu biến đó nếu configuration resolver hỗ trợ.
3. **Secret volume** cung cấp file certificate/key tại đường dẫn trong container. Cấu hình TLS phải tham chiếu đúng đường dẫn và component phải có quyền đọc.

Không nhầm tên key trong ConfigMap/Secret với tên biến môi trường. Ví dụ key `password` trong Secret được ánh xạ thành `ES_PASSWORD` trong Pod; YAML Jaeger tham chiếu `ES_PASSWORD`, không phải tên key Kubernetes.

## 9. Cập nhật ConfigMap và Secret an toàn

### 9.1. ConfigMap thay đổi

Khi nội dung ConfigMap được cập nhật, Kubernetes cập nhật dữ liệu của projected volume theo chu kỳ đồng bộ. Nhưng tiến trình Jaeger không nhất thiết tự đọc lại file. Nếu file được mount bằng `subPath`, thay đổi ConfigMap không được phản ánh vào mount đó. Cách đơn giản và dễ kiểm soát là tạo rollout mới sau khi thay đổi cấu hình.

~~~bash
kubectl apply -f jaeger-configmap.yaml
kubectl rollout restart deployment/jaeger -n observability
kubectl rollout status deployment/jaeger -n observability
~~~

Với Helm, có thể dùng checksum của nội dung ConfigMap trong Pod template annotation. Khi file cấu hình thay đổi, checksum thay đổi và Deployment tạo ReplicaSet mới. Nếu dùng ConfigMap có tên versioned, ví dụ `jaeger-config-v4`, Deployment tham chiếu tên mới rồi rollout; cách này giúp biết chính xác Pod đang dùng phiên bản cấu hình nào.

### 9.2. Secret thay đổi

Nếu Secret được nạp qua environment variable, Pod đang chạy giữ giá trị cũ cho tới khi được tạo lại. Sau khi xoay vòng Secret, cần rollout Pod để tiến trình nhận credential mới.

Nếu Secret được mount thành volume, kubelet có thể cập nhật nội dung projected volume sau một khoảng trễ. Tuy nhiên, Jaeger hoặc thư viện TLS có thể không tự reload certificate. Hãy kiểm tra khả năng reload của component và thực hiện rollout có kiểm soát khi cần.

### 9.3. Trình tự xoay vòng credential

Một quy trình xoay vòng an toàn:

1. Tạo credential mới ở backend và giữ credential cũ hoạt động trong giai đoạn chuyển tiếp nếu backend cho phép.
2. Cập nhật Secret qua secret manager hoặc kênh quản trị bảo mật.
3. Khởi động lại một replica/canary để nạp credential mới.
4. Kiểm tra log kết nối storage, export success và truy vấn trace.
5. Mở rộng rollout tới các replica còn lại.
6. Thu hồi credential cũ sau khi xác nhận mọi workload đã chuyển.
7. Ghi lại thời điểm, phiên bản Secret và kết quả kiểm thử mà không ghi giá trị bí mật.

Không xoay vòng đồng thời nhiều credential phụ thuộc mà không có cách xác định thành phần nào đang dùng giá trị nào.

## 10. RBAC và bảo vệ dữ liệu cấu hình

ConfigMap và Secret được giới hạn theo namespace, nhưng người có quyền quản trị namespace có thể đọc hoặc thay đổi chúng. Hãy áp dụng quyền tối thiểu:

- Deployment chỉ tham chiếu Secret cần cho vai trò của nó.
- ServiceAccount của ứng dụng không cần quyền đọc Secret qua Kubernetes API nếu dữ liệu đã được inject bằng volume hoặc environment.
- Người vận hành chỉ có quyền đọc Secret trong namespace và phạm vi công việc cần thiết.
- CI/CD chỉ được cập nhật tài nguyên cần thiết; hạn chế quyền list/get Secret toàn cluster.
- Tắt hoặc hạn chế khả năng exec vào Pod production nếu không cần.
- Không bật debug endpoint hoặc shell truy cập rộng chỉ để kiểm tra environment.
- Bảo vệ audit log và backup vì chúng có thể chứa thao tác hoặc dữ liệu liên quan tới Secret.

Nếu cần kiểm tra Pod nhận đúng cấu hình, xem trạng thái rollout, log khởi động đã được rà soát để không in secret, và endpoint health. Không dùng lệnh dump toàn bộ environment hoặc in file cấu hình có nội suy credential ra terminal.

## 11. Chẩn đoán lỗi ConfigMap và Secret

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Pod báo ConfigMap không tồn tại | Sai tên hoặc khác namespace | Kiểm tra metadata và namespace của ConfigMap |
| Jaeger không đọc được config file | Sai mountPath, key hoặc args | Kiểm tra volume, items, đường dẫn và cờ config của image |
| YAML parse lỗi sau khi mount | Nội dung ConfigMap sai indent hoặc sai schema | Đọc file cấu hình không chứa secret trong môi trường kiểm thử và validate bằng đúng Jaeger release |
| Biến password rỗng | Secret/key sai, thiếu tham chiếu hoặc tên env không khớp | Kiểm tra metadata Secret, key name và Pod spec; không in giá trị |
| Storage trả lỗi xác thực | Credential hết hạn hoặc Secret chưa được nạp vào Pod mới | Kiểm tra trạng thái xoay vòng, rollout và lỗi backend |
| TLS handshake thất bại | CA/cert/key sai đường dẫn, quyền đọc hoặc chuỗi chứng chỉ | Kiểm tra file mount, permission, hostname/SAN và CA chain |
| ConfigMap đã đổi nhưng Jaeger vẫn dùng cấu hình cũ | Tiến trình không reload hoặc dùng subPath | Tạo rollout mới; kiểm tra checksum và Pod template |
| Secret đã đổi nhưng kết nối vẫn dùng password cũ | Secret được nạp qua environment variable của Pod cũ | Restart/rollout Pod theo trình tự an toàn |
| Pod không khởi động vì Secret key thiếu | Secret không có key được tham chiếu | Kiểm tra key metadata và tạo lại Secret qua nguồn bảo mật |
| Pod không đọc được TLS file | UID/GID hoặc mode file không phù hợp | Điều chỉnh fsGroup/permission theo nguyên tắc tối thiểu |

Để kiểm tra trạng thái mà không lộ Secret:

~~~bash
kubectl get configmap jaeger-config -n observability
kubectl describe secret jaeger-storage-auth -n observability
kubectl describe pod -l app=jaeger -n observability
kubectl logs deployment/jaeger -n observability --tail=100
kubectl rollout status deployment/jaeger -n observability
~~~

Không thêm `-o yaml` hoặc `-o json` khi đọc Secret trong terminal được ghi lại. Nếu cần xác minh giá trị, thực hiện kiểm tra so khớp trong một quy trình bảo mật không in giá trị ra output.

## 12. Checklist trước khi triển khai

| Kiểm tra | Tiêu chí đạt |
| --- | --- |
| Namespace | ConfigMap, Secret và Pod cùng namespace |
| ConfigMap | Chỉ chứa cấu hình không nhạy cảm; key file khớp volume items |
| Secret | Password/token/private key nằm trong Secret hoặc secret manager |
| Environment | Tên env trong Pod khớp tham chiếu trong Jaeger YAML |
| TLS volume | Secret volume read-only; đường dẫn và quyền file đúng |
| Jaeger config | Component và schema khớp đúng release Jaeger v2 |
| Storage/query | Exporter ghi và query đọc cùng backend logic |
| Image | Image tag/digest được pin và đã kiểm thử |
| Rollout | Có cơ chế restart khi ConfigMap hoặc Secret thay đổi |
| RBAC | Chỉ workload và người vận hành cần thiết được đọc Secret |
| Encryption | Secret at rest và backup được bảo vệ |
| Observability | Log, metric, health và kết quả truy vấn trace được kiểm tra |
| Rotation | Có quy trình thay credential và thu hồi giá trị cũ |
| Rollback | Có phiên bản ConfigMap/Secret reference trước đó và phương án khôi phục |

## 13. Thực hành end-to-end

Trong namespace thử nghiệm, thực hiện lần lượt:

1. Tạo ConfigMap chứa cấu hình Jaeger v2 với endpoint storage, OTLP receiver, pipeline và tham chiếu biến môi trường cho credential.
2. Tạo Secret chứa password từ một file được cấp qua kênh bảo mật.
3. Nếu backend yêu cầu TLS client authentication, tạo Secret riêng chứa certificate và private key.
4. Cập nhật Deployment để mount ConfigMap, inject password qua secretKeyRef và mount TLS files read-only.
5. Khởi động Pod và kiểm tra log startup, trạng thái readiness cùng kết nối storage.
6. Gửi một trace thử qua OTLP.
7. Tìm trace bằng Jaeger Query/UI để xác nhận storage exporter và query extension dùng cùng backend.
8. Thay đổi một tham số không nhạy cảm trong ConfigMap, rollout lại và xác nhận cấu hình mới có hiệu lực.
9. Xoay vòng password trong Secret theo quy trình có giai đoạn chuyển tiếp, rollout Pod và xác nhận export tiếp tục thành công.
10. Kiểm tra quyền RBAC và bảo đảm không có password/private key xuất hiện trong log, Git hoặc output CI.

Kết quả mong đợi là Jaeger v2 đọc được cấu hình không bí mật từ ConfigMap, nhận credential từ Secret, truy cập storage qua kết nối được bảo vệ và tiếp tục nhận/truy vấn trace sau một lần cập nhật có kiểm soát.

Tách ConfigMap và Secret đúng cách giúp cấu hình Jaeger v2 dễ quản lý, dễ thay đổi và giảm nguy cơ lộ thông tin xác thực. Hiệu quả chỉ đạt được khi đi kèm RBAC tối thiểu, encryption at rest, pin phiên bản, kiểm thử rollout và quy trình xoay vòng credential rõ ràng.
