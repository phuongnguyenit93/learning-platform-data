# Quản lý chứng thư, khóa, mật khẩu và vòng đời thông tin bí mật

Jaeger v2 tiếp nhận trace qua OpenTelemetry/OTLP, ghi dữ liệu vào backend và cung cấp API/UI để truy vấn. Các thành phần này trao đổi qua mạng và cần thông tin xác thực để kết nối đến storage, vì vậy cấu hình Jaeger cũng chứa những dữ liệu nhạy cảm như chứng thư TLS, khóa riêng, mật khẩu, token và tệp xác thực người dùng.

Khi triển khai Jaeger v2 trên Kubernetes bằng OpenTelemetry Operator, hãy quản lý các dữ liệu đó như tài sản có vòng đời: tạo và cấp phát, lưu trữ, đưa vào Pod, sử dụng, luân chuyển, thu hồi và kiểm toán. Bài viết trình bày cách dùng Kubernetes Secret, tham chiếu Secret trong OpenTelemetryCollector, bật TLS/mTLS cho các kết nối quan trọng và thay thông tin bí mật mà không làm gián đoạn pipeline truy vết ngoài dự kiến.

## Mục tiêu

Sau khi hoàn thành, bạn có thể:

- Xác định những chứng thư, khóa và thông tin xác thực mà Jaeger v2 cần.
- Chọn cách đưa dữ liệu bí mật vào Pod do OpenTelemetry Operator quản lý.
- Cấu hình TLS/mTLS cho OTLP receiver, Jaeger Query và kết nối storage.
- Bảo vệ Jaeger UI, Query API và quyền truy cập vào Kubernetes Secret.
- Lập quy trình xoay vòng, kiểm tra và thu hồi mật khẩu, token, chứng thư và khóa.
- Chẩn đoán các lỗi hết hạn chứng thư, sai CA, sai thông tin xác thực và Secret chưa được nạp lại.

## 1. Xác định ranh giới bảo mật và dữ liệu bí mật

Một triển khai Jaeger v2 có nhiều kết nối độc lập. Bảo vệ một kết nối không tự động bảo vệ các kết nối còn lại.

| Ranh giới | Dữ liệu cần bảo vệ | Cơ chế nên dùng |
|---|---|---|
| Ứng dụng → OTLP receiver | Chứng thư máy chủ, CA tin cậy; chứng thư client nếu dùng mTLS | TLS hoặc mTLS trên OTLP/gRPC và OTLP/HTTP |
| Collector/Jaeger → storage | Tên người dùng, mật khẩu, token, API key, CA và client key | Xác thực theo backend cùng TLS/mTLS |
| Trình duyệt → Jaeger UI | Chứng thư máy chủ và danh tính người dùng | HTTPS, xác thực tại Query hoặc reverse proxy có OIDC |
| Consumer → Query API | Chứng thư client, CA, thông tin xác thực | TLS/mTLS và cơ chế xác thực phù hợp |
| Jaeger Collector ↔ Kafka (nếu có) | Chứng thư, Kerberos hoặc thông tin đăng nhập broker | TLS, xác thực broker và ACL theo topic |
| Kubernetes → Pod Jaeger | Secret, khóa riêng và quyền đọc Secret | Secret volume/env, RBAC tối thiểu và mã hóa dữ liệu lưu trữ |

Các loại dữ liệu thường gặp:

| Dữ liệu | Ví dụ trong hệ thống | Mục đích |
|---|---|---|
| Chứng thư máy chủ | tls.crt, server.crt | Chứng minh danh tính Jaeger Query hoặc OTLP receiver |
| Khóa riêng | tls.key, server.key | Hoàn tất bắt tay TLS; phải được bảo vệ nghiêm ngặt |
| CA certificate | ca.crt | Xác minh chứng thư của client hoặc storage server |
| Client certificate/key | client.crt, client.key | Xác thực workload khi dùng mTLS |
| Mật khẩu storage | Elasticsearch/OpenSearch/Cassandra | Cho phép Jaeger ghi và đọc trace |
| Token/API key | Token của dịch vụ hoặc exporter | Xác thực request đến backend từ xa |
| Tệp htpasswd | Tên người dùng và mật khẩu đã băm | Bảo vệ Jaeger Query bằng Basic Authentication |

Jaeger v2 không tự quản lý vòng đời các chứng thư và mật khẩu này. OpenTelemetry Operator quản lý workload Collector trên Kubernetes; hệ thống PKI, secret manager, Kubernetes và đội vận hành vẫn chịu trách nhiệm cấp phát, bảo vệ và thu hồi thông tin xác thực.

## 2. Thiết kế vòng đời thông tin bí mật

Mỗi secret nên có chủ sở hữu, mục đích, phạm vi sử dụng và thời hạn rõ ràng. Tránh dùng chung một mật khẩu hoặc một khóa cho nhiều môi trường, nhiều namespace hay nhiều thành phần.

Một vòng đời thực tế gồm sáu giai đoạn:

1. **Cấp phát:** tạo chứng thư từ CA đáng tin cậy, tạo tài khoản storage riêng hoặc cấp token với quyền tối thiểu. Đặt thời hạn và ghi nhận người chịu trách nhiệm.
2. **Lưu trữ:** giữ dữ liệu trong secret manager hoặc Kubernetes Secret đã bật mã hóa at rest. Không đưa giá trị bí mật vào Git, ConfigMap, log hay manifest dùng chung.
3. **Phân phối:** chỉ đưa đúng secret cần thiết vào Pod Jaeger thông qua Secret volume hoặc biến môi trường tham chiếu Secret. Giới hạn namespace và RBAC.
4. **Sử dụng:** cấu hình TLS và xác thực ở đúng receiver, exporter, storage hoặc Query server. Không ghi giá trị bí mật vào log hay span attribute.
5. **Luân chuyển:** cấp giá trị mới, cập nhật tham chiếu, triển khai lại hoặc nạp lại cấu hình, sau đó xác minh kết nối trước khi vô hiệu hóa giá trị cũ.
6. **Thu hồi và kiểm toán:** thu hồi chứng thư/token cũ, xóa secret không còn dùng, rà soát quyền truy cập và lưu lại lịch sử thay đổi.

Nên duy trì một sổ đăng ký tối thiểu cho mỗi secret: tên Secret, namespace, thành phần sử dụng, loại dữ liệu, nguồn cấp phát, ngày tạo, ngày hết hạn, chu kỳ xoay vòng, chủ sở hữu và cách thu hồi. Cảnh báo trước ngày hết hạn giúp tránh tình huống receiver hoặc storage đột ngột ngừng hoạt động.

## 3. Lưu dữ liệu bí mật trong Kubernetes

Kubernetes Secret là cơ chế chuẩn để cung cấp mật khẩu, token và chứng thư cho Pod. Secret có thể được gắn thành file hoặc đưa vào biến môi trường. Với dữ liệu dạng file như chứng thư và khóa riêng, Secret volume thường thuận tiện vì ứng dụng đọc được theo đường dẫn. Với username, password hoặc token mà component yêu cầu giá trị chuỗi, có thể dùng env với secretKeyRef.

Cần hiểu rõ ba điểm:

- Giá trị trong trường data của Secret được mã hóa Base64 để biểu diễn. Base64 không phải mã hóa bảo mật.
- Kubernetes mặc định không bảo đảm Secret được mã hóa khi lưu trong etcd. Quản trị viên cluster cần cấu hình encryption at rest và bảo vệ cả bản sao lưu etcd.
- Quyền list hoặc watch Secret có thể cho phép đọc dữ liệu của nhiều Secret trong namespace. Cấp RBAC theo nguyên tắc tối thiểu và giới hạn người có quyền tạo Pod trong namespace chứa secret.

Không dùng ConfigMap cho mật khẩu, token, chứng thư hoặc khóa riêng. Nếu triển khai GitOps, dùng secret manager, External Secrets, Secrets Store CSI Driver hoặc giải pháp mã hóa secret trước khi lưu Git. Không commit file chứa secret dạng rõ hoặc YAML Secret chỉ được Base64 hóa.

### 3.1. Tạo các Secret cần dùng

Ví dụ sau giả định namespace observability đã tồn tại và các file đầu vào được tạo bởi hệ thống cấp phát an toàn, nằm ngoài Git repository.

Tạo Secret chứa thông tin đăng nhập Elasticsearch:

    kubectl create secret generic jaeger-storage-auth \
      --from-file=username=./private/es-username.txt \
      --from-file=password=./private/es-password.txt \
      -n observability

Tạo Secret TLS cho Query server. Secret kiểu kubernetes.io/tls sử dụng hai khóa dữ liệu mặc định là tls.crt và tls.key:

    kubectl create secret tls jaeger-query-tls \
      --cert=./private/query-server.crt \
      --key=./private/query-server.key \
      -n observability

Tạo Secret cho OTLP receiver dùng mTLS. CA trong file ca.crt sẽ được receiver dùng để xác minh chứng thư client:

    kubectl create secret generic jaeger-otlp-tls \
      --from-file=tls.crt=./private/otlp-server.crt \
      --from-file=tls.key=./private/otlp-server.key \
      --from-file=ca.crt=./private/clients-ca.crt \
      -n observability

Tạo Secret chứa CA dùng để xác minh Elasticsearch:

    kubectl create secret generic jaeger-storage-ca \
      --from-file=ca.crt=./private/elasticsearch-ca.crt \
      -n observability

Tạo tệp htpasswd để xác thực người truy cập Query. Tùy chọn -B yêu cầu băm mật khẩu bằng bcrypt; lệnh sẽ hỏi mật khẩu tương tác:

    htpasswd -cB ./private/query.htpasswd jaeger-reader

Đưa tệp đó vào Kubernetes Secret:

    kubectl create secret generic jaeger-query-auth \
      --from-file=htpasswd=./private/query.htpasswd \
      -n observability

Không đưa nội dung các file private vào lệnh, terminal transcript hoặc tài liệu. Nếu dùng quy trình tự động, hãy lấy giá trị trực tiếp từ secret manager và hạn chế quyền đọc file tạm.

## 4. Đưa Secret vào Jaeger v2 bằng OpenTelemetry Operator

OpenTelemetryCollector custom resource hỗ trợ các trường env, volumes và volumeMounts. Operator chuyển các khai báo này vào Pod Collector mà nó quản lý. Secret phải tồn tại trong cùng namespace với OpenTelemetryCollector trước khi Pod sử dụng nó.

Ví dụ phần spec sau đưa username/password storage vào môi trường tiến trình và gắn chứng thư, CA cùng tệp htpasswd thành các file chỉ đọc:

    apiVersion: opentelemetry.io/v1beta1
    kind: OpenTelemetryCollector
    metadata:
      name: jaeger-v2
      namespace: observability
    spec:
      mode: deployment
      image: jaegertracing/jaeger:<jaeger-v2-version>
      replicas: 1
      env:
        - name: ES_USERNAME
          valueFrom:
            secretKeyRef:
              name: jaeger-storage-auth
              key: username
        - name: ES_PASSWORD
          valueFrom:
            secretKeyRef:
              name: jaeger-storage-auth
              key: password
      volumes:
        - name: query-tls
          secret:
            secretName: jaeger-query-tls
        - name: otlp-tls
          secret:
            secretName: jaeger-otlp-tls
        - name: storage-ca
          secret:
            secretName: jaeger-storage-ca
        - name: query-auth
          secret:
            secretName: jaeger-query-auth
      volumeMounts:
        - name: query-tls
          mountPath: /etc/jaeger/query-tls
          readOnly: true
        - name: otlp-tls
          mountPath: /etc/jaeger/otlp-tls
          readOnly: true
        - name: storage-ca
          mountPath: /etc/jaeger/storage-ca
          readOnly: true
        - name: query-auth
          mountPath: /etc/jaeger/query-auth
          readOnly: true

Trong cấu hình Jaeger v2, tham chiếu giá trị môi trường bằng cú pháp ${env:ES_USERNAME}. Ví dụ username và password của storage:

    extensions:
      jaeger_storage:
        backends:
          primary:
            elasticsearch:
              server_urls:
                - https://elasticsearch.observability.svc:9200
              auth:
                basic:
                  username: ${env:ES_USERNAME}
                  password: ${env:ES_PASSWORD}
              tls:
                ca_file: /etc/jaeger/storage-ca/ca.crt

Tên trường xác thực phụ thuộc backend. Với Elasticsearch, username/password nằm trong auth.basic; không đặt trực tiếp dưới elasticsearch. Kiểm tra schema của backend và phiên bản Jaeger đang dùng trước khi triển khai.

Jaeger v2 đọc file cấu hình theo định dạng OpenTelemetry Collector. Cú pháp ${env:...} trong file cấu hình lấy giá trị từ môi trường của tiến trình. Không nhầm cơ chế này với cách Jaeger v1 tự đọc các biến môi trường cấu hình cũ.

Biến môi trường giúp giữ giá trị bí mật ra khỏi file cấu hình, nhưng giá trị vẫn tồn tại trong môi trường tiến trình. Nếu cần giảm khả năng lộ qua process inspection hoặc crash dump, cân nhắc dùng trường *_file mà backend hỗ trợ hoặc gắn Secret thành file. Dù chọn cách nào, vẫn phải kiểm soát quyền đọc Pod và container.

## 5. Bật TLS/mTLS cho OTLP receiver

OTLP receiver là điểm nhận span từ ứng dụng. Nếu kết nối đi qua node, namespace hoặc mạng không hoàn toàn tin cậy, bật TLS để mã hóa dữ liệu trên đường truyền. mTLS bổ sung xác minh chứng thư client để chỉ workload có danh tính được CA tin cậy cấp mới kết nối được.

Cấu hình dưới đây dùng chứng thư server và CA client đã được gắn tại /etc/jaeger/otlp-tls:

    receivers:
      otlp:
        protocols:
          grpc:
            endpoint: 0.0.0.0:4317
            tls:
              cert_file: /etc/jaeger/otlp-tls/tls.crt
              key_file: /etc/jaeger/otlp-tls/tls.key
              client_ca_file: /etc/jaeger/otlp-tls/ca.crt
          http:
            endpoint: 0.0.0.0:4318
            tls:
              cert_file: /etc/jaeger/otlp-tls/tls.crt
              key_file: /etc/jaeger/otlp-tls/tls.key
              client_ca_file: /etc/jaeger/otlp-tls/ca.crt

Khi có client_ca_file, Collector yêu cầu client trình chứng thư và xác minh chứng thư đó bằng CA được chỉ định. Nếu chỉ cần TLS một chiều, giữ cert_file và key_file rồi bỏ client_ca_file.

Phía ứng dụng phải tin cậy CA cấp chứng thư server. Nếu dùng mTLS, mỗi workload client cần chứng thư và khóa riêng được cấp đúng danh tính. Không chia sẻ một client private key cho tất cả ứng dụng vì khi một workload bị xâm nhập, phạm vi ảnh hưởng sẽ lan rộng.

Đảm bảo SAN trong chứng thư server khớp hostname mà ứng dụng dùng để gọi Service. Lỗi hostname không khớp thường biểu hiện thành lỗi xác minh chứng thư dù CA đã được cài đúng. Tránh đặt insecure hoặc insecure_skip_verify để xử lý tạm lỗi chứng thư trong production.

## 6. Bảo vệ Jaeger UI và Query API

Jaeger Query phục vụ UI qua HTTP và cung cấp API truy vấn trace. Quyền đọc trace cũng nhạy cảm vì span có thể chứa tên người dùng, định danh, thông tin request và lỗi nội bộ.

Jaeger v2 có thể dùng extension basicauth để xác thực người truy cập. Tệp htpasswd chứa thông tin xác thực đã băm, được mount từ Secret. Kết hợp xác thực với TLS để bảo vệ thông tin đăng nhập trên đường truyền.

Ví dụ cấu hình Query HTTP và gRPC:

    extensions:
      basicauth/query:
        htpasswd:
          file: /etc/jaeger/query-auth/htpasswd
      jaeger_query:
        storage:
          traces: primary
        http:
          endpoint: 0.0.0.0:16686
          auth:
            authenticator: basicauth/query
          tls:
            cert_file: /etc/jaeger/query-tls/tls.crt
            key_file: /etc/jaeger/query-tls/tls.key
            min_version: "1.2"
        grpc:
          endpoint: 0.0.0.0:16685
          auth:
            authenticator: basicauth/query
          tls:
            cert_file: /etc/jaeger/query-tls/tls.crt
            key_file: /etc/jaeger/query-tls/tls.key
            min_version: "1.2"

    service:
      extensions: [basicauth/query, jaeger_storage, jaeger_query]

Trong ví dụ, jaeger_query đọc backend tên primary đã đăng ký trong jaeger_storage. Phần cấu hình đầy đủ cần giữ các receiver, processor và exporter của pipeline trace hiện có.

Basic Authentication phù hợp cho môi trường nhỏ hoặc kiểm soát truy cập đơn giản. Nếu cần SSO, nhóm người dùng, MFA hoặc chính sách phân quyền theo tổ chức, có thể đặt reverse proxy hoặc ingress hỗ trợ OIDC phía trước Jaeger. Khi dùng proxy, giới hạn truy cập trực tiếp đến cổng Query để người dùng không thể bỏ qua lớp xác thực. Bảo vệ cả HTTP UI, REST API và gRPC Query; bảo vệ UI nhưng để API truy cập tự do vẫn có thể làm lộ trace.

TLS và phương thức xác thực cho storage tùy backend. Jaeger v2 có hỗ trợ khác nhau giữa Cassandra, Elasticsearch, OpenSearch, Kafka và Prometheus; kiểm tra ma trận hỗ trợ trong tài liệu bảo mật của đúng phiên bản. Với Kafka, giới hạn quyền produce cho Collector và quyền consume cho Ingester theo topic cùng consumer group cần thiết. Một client có quyền ghi vào topic span có thể đưa dữ liệu trace tùy ý vào hệ thống.

## 7. Hoàn chỉnh pipeline và cấu hình storage có xác thực

Để các ví dụ thành một cấu hình Jaeger v2, khai báo extension lưu trữ, extension truy vấn, receiver OTLP, exporter ghi trace và pipeline traces. Phần dưới đây minh họa các mối liên kết chính:

    extensions:
      basicauth/query:
        htpasswd:
          file: /etc/jaeger/query-auth/htpasswd
      jaeger_storage:
        backends:
          primary:
            elasticsearch:
              server_urls:
                - https://elasticsearch.observability.svc:9200
              auth:
                basic:
                  username: ${env:ES_USERNAME}
                  password: ${env:ES_PASSWORD}
              tls:
                ca_file: /etc/jaeger/storage-ca/ca.crt
      jaeger_query:
        storage:
          traces: primary
        http:
          endpoint: 0.0.0.0:16686
          auth:
            authenticator: basicauth/query
          tls:
            cert_file: /etc/jaeger/query-tls/tls.crt
            key_file: /etc/jaeger/query-tls/tls.key
            min_version: "1.2"
        grpc:
          endpoint: 0.0.0.0:16685
          auth:
            authenticator: basicauth/query
          tls:
            cert_file: /etc/jaeger/query-tls/tls.crt
            key_file: /etc/jaeger/query-tls/tls.key
            min_version: "1.2"

    receivers:
      otlp:
        protocols:
          grpc:
            endpoint: 0.0.0.0:4317
            tls:
              cert_file: /etc/jaeger/otlp-tls/tls.crt
              key_file: /etc/jaeger/otlp-tls/tls.key
              client_ca_file: /etc/jaeger/otlp-tls/ca.crt
          http:
            endpoint: 0.0.0.0:4318
            tls:
              cert_file: /etc/jaeger/otlp-tls/tls.crt
              key_file: /etc/jaeger/otlp-tls/tls.key
              client_ca_file: /etc/jaeger/otlp-tls/ca.crt

    processors:
      batch: {}

    exporters:
      jaeger_storage_exporter:
        trace_storage: primary

    service:
      extensions: [basicauth/query, jaeger_storage, jaeger_query]
      pipelines:
        traces:
          receivers: [otlp]
          processors: [batch]
          exporters: [jaeger_storage_exporter]

Đây là cấu hình minh họa cho Elasticsearch. Thay server URL, tên Secret, tên biến môi trường, đường dẫn chứng thư và image theo cluster thực tế. Nếu chọn backend khác, thay phần schema của jaeger_storage theo tài liệu backend đó. Không sao chép các trường Elasticsearch sang backend khác vì cách khai báo auth và TLS không nhất thiết giống nhau.

Khi triển khai, xác minh ba điểm: receiver chỉ nhận kết nối đúng chính sách TLS, exporter kết nối được storage với thông tin xác thực hiện hành, và jaeger_query đọc được cùng backend mà exporter ghi vào. Một lỗi xác thực ở storage có thể khiến trace không được lưu dù ứng dụng vẫn gửi OTLP thành công.

## 8. Xoay vòng mật khẩu, token và chứng thư

Luân chuyển cần có thời điểm, người phụ trách, kế hoạch kiểm thử và phương án quay lui. Không thay đồng thời tất cả thông tin xác thực trong một lần nếu chưa kiểm chứng phụ thuộc giữa các thành phần.

### 8.1. Xoay vòng mật khẩu storage

1. Tạo tài khoản hoặc mật khẩu mới ở storage với quyền tối thiểu cần thiết.
2. Tạo phiên bản Secret mới hoặc cập nhật Secret theo quy trình quản lý đã chọn.
3. Cập nhật tham chiếu env trong OpenTelemetryCollector nếu đổi tên Secret hoặc key.
4. Rollout Pod Jaeger để tiến trình nhận giá trị môi trường mới.
5. Kiểm tra log kết nối storage, gửi một trace thử nghiệm và truy vấn lại trace đó.
6. Thu hồi credential cũ sau khi xác minh ghi và đọc đều hoạt động.

Nếu storage chỉ cho phép một credential tại một thời điểm, cần phối hợp thời gian thay đổi và rollout để tránh khoảng gián đoạn. Không xóa tài khoản cũ trước khi Pod Jaeger đã dùng thành công credential mới.

### 8.2. Xoay vòng chứng thư TLS

1. Kiểm tra ngày hết hạn, SAN, mục đích sử dụng và CA của chứng thư đang chạy.
2. Xin chứng thư mới từ CA tin cậy; tạo cặp khóa riêng mới, không tái sử dụng private key cũ nếu không có lý do rõ ràng.
3. Nếu đổi CA, triển khai giai đoạn tin cậy chồng lấp: thêm CA mới vào trust bundle trong khi vẫn chấp nhận CA cũ.
4. Cập nhật Secret và để Jaeger nạp chứng thư mới bằng cơ chế reload đã cấu hình hoặc rollout Pod có kiểm soát.
5. Kiểm tra TLS handshake, mTLS client authentication, OTLP export và Query API.
6. Sau khi mọi client dùng chứng thư mới, gỡ CA cũ khỏi trust bundle và thu hồi chứng thư cũ theo quy trình PKI.

Với TLS client, cần cập nhật CA tin cậy và client certificate/key ở đúng phía kết nối. Nếu chỉ thay chứng thư server mà ứng dụng chưa tin cậy CA mới, ứng dụng sẽ từ chối kết nối.

### 8.3. Xoay vòng token và thông tin xác thực Query

Cấp token mới với thời hạn ngắn và phạm vi quyền phù hợp, cập nhật Secret, kiểm tra request Query hoặc exporter, rồi thu hồi token cũ. Với tệp htpasswd, tạo hash mới và cập nhật Secret. Nếu tiến trình không nạp lại file xác thực ngay, thực hiện rollout có kiểm soát sau khi Secret đã được cập nhật.

### 8.4. Khác biệt giữa Secret volume và biến môi trường

| Cách đưa Secret vào Pod | Khi Secret thay đổi | Việc cần làm |
|---|---|---|
| env với secretKeyRef | Giá trị trong môi trường của Pod đang chạy không tự đổi | Rollout Pod để tiến trình nhận giá trị mới |
| Secret volume | File được kubelet cập nhật theo cơ chế eventual consistency | Ứng dụng phải đọc lại file; nếu không hỗ trợ reload, rollout Pod |
| Secret volume gắn qua subPath | Không nhận cập nhật Secret tự động | Tránh subPath cho chứng thư cần xoay vòng; rollout Pod khi thay đổi |

OpenTelemetry Collector có cấu hình reload_interval cho một số cấu hình TLS. Khi dùng tính năng này, kiểm tra component và phiên bản Jaeger cụ thể có hỗ trợ trường đó hay không. Không giả định file đã cập nhật trên filesystem nghĩa là tiến trình đã sử dụng chứng thư mới.

## 9. Bảo vệ nội dung trace và thông tin nhạy cảm

Quản lý mật khẩu trong Kubernetes là chưa đủ nếu ứng dụng đưa bí mật vào span. Trace có thể chứa header HTTP, query parameter, tên người dùng, mã khách hàng, thông tin định danh hoặc nội dung lỗi. Jaeger lưu và trả lại các thuộc tính span; không nên coi storage hay giao diện truy vấn là nơi tự động loại bỏ dữ liệu nhạy cảm.

Thực hiện các biện pháp sau:

- Không ghi Authorization, Cookie, access token, refresh token, mật khẩu, private key hoặc nội dung bí mật vào span attribute, event hay exception message.
- Rà soát instrumentation và middleware để loại bỏ hoặc che giá trị nhạy cảm trước khi tạo span.
- Dùng processor phù hợp trong pipeline Collector để xóa hoặc biến đổi các thuộc tính nhạy cảm còn sót lại; kiểm tra tên attribute thực tế từ dữ liệu nhận được.
- Hạn chế quyền truy cập Query UI/API, áp dụng retention và chính sách xóa trace ở storage.
- Xem sampling là biện pháp kiểm soát lượng dữ liệu, không phải biện pháp bảo mật. Một trace được lấy mẫu vẫn có thể chứa đầy đủ thông tin nhạy cảm.

Nếu phát hiện token hoặc mật khẩu đã xuất hiện trong trace, xử lý như một sự cố lộ bí mật: thu hồi hoặc xoay vòng credential, đánh giá phạm vi truy cập, xóa dữ liệu theo chính sách retention và ghi nhận sự cố. Chỉ xóa span khỏi UI mà không thu hồi credential bị lộ là chưa đủ.

## 10. Kiểm tra và chẩn đoán

Có thể kiểm tra metadata của Secret mà không in nội dung:

    kubectl get secrets -n observability
    kubectl describe secret jaeger-storage-auth -n observability

Kiểm tra custom resource, Pod và sự kiện:

    kubectl get opentelemetrycollector jaeger-v2 -n observability
    kubectl get pods -n observability
    kubectl get events -n observability --sort-by=.lastTimestamp

Dùng log của Pod để xem lỗi khởi tạo component hoặc kết nối. Tránh bật chế độ log cấu hình chưa redacted hoặc chạy lệnh in giá trị bí mật trong môi trường dùng chung.

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Pod không khởi động, báo Secret not found | Secret chưa được tạo hoặc sai namespace/tên/key | Kiểm tra tên Secret, namespace và danh sách key; không in giá trị |
| Jaeger khởi động nhưng storage trả 401/403 | Sai username/password, token hết hạn hoặc thiếu quyền backend | Xác minh Secret reference, quyền tài khoản và log xác thực của storage |
| Lỗi x509 unknown authority | Jaeger không có CA đúng để xác minh server certificate | Kiểm tra CA bundle, đường dẫn mount và chain của chứng thư |
| Lỗi hostname mismatch | SAN của chứng thư không khớp DNS Service/endpoint | Kiểm tra hostname ứng dụng dùng và SAN của chứng thư |
| OTLP trả lỗi handshake | Sai cặp cert/key, client thiếu CA hoặc mTLS client không được tin cậy | Kiểm tra hai phía TLS, CA client và thời hạn chứng thư |
| UI/API trả 401 | Thiếu hoặc sai Basic Auth/token | Kiểm tra cấu hình authenticator và tệp htpasswd/credential |
| UI truy cập được nhưng gRPC Query không được bảo vệ | Chỉ cấu hình xác thực cho HTTP listener | Kiểm tra cả Query HTTP và gRPC, NetworkPolicy và Service |
| Thay Secret nhưng Pod vẫn dùng mật khẩu cũ | Env của Pod chưa đổi hoặc tiến trình chưa đọc file mới | Rollout Pod hoặc dùng cơ chế reload được hỗ trợ |
| Chứng thư mới đã mount nhưng TLS vẫn dùng chứng thư cũ | Tiến trình chưa reload hoặc Secret volume chưa cập nhật | Kiểm tra file trong Pod, reload_interval và rollout |
| Trace không được lưu dù OTLP nhận thành công | Exporter không ghi được storage do lỗi auth/TLS | Kiểm tra log exporter, storage health và quyền ghi |

Khi debug, chỉ hiển thị tên Secret, key, ngày hết hạn, fingerprint chứng thư hoặc mã lỗi. Không đưa nội dung private key, password hay token vào ticket, log hoặc ảnh chụp màn hình.

## 11. Checklist quản lý vòng đời

- [ ] Mỗi Secret có chủ sở hữu, mục đích, namespace và thời hạn rõ ràng.
- [ ] Secret được lưu trong secret manager hoặc Kubernetes Secret đã bật encryption at rest.
- [ ] Không có password, token, private key hoặc file htpasswd dạng rõ trong Git/ConfigMap.
- [ ] RBAC giới hạn quyền get/list/watch Secret; quyền tạo Pod trong namespace cũng được kiểm soát.
- [ ] OpenTelemetryCollector chỉ mount những Secret cần thiết, ở chế độ read-only.
- [ ] OTLP receiver, Query server và storage client dùng TLS theo ranh giới tin cậy.
- [ ] mTLS được cấu hình khi cần xác thực danh tính workload client.
- [ ] Jaeger UI, Query HTTP và gRPC được bảo vệ bằng xác thực và network policy.
- [ ] Secret rotation có bước rollout/reload, kiểm tra ghi và đọc trace, cùng bước thu hồi credential cũ.
- [ ] Có cảnh báo hết hạn chứng thư và lịch xoay vòng token/mật khẩu.
- [ ] Instrumentation và pipeline không để credential hoặc dữ liệu nhạy cảm lọt vào span.
- [ ] Có kiểm toán truy cập, quy trình xử lý sự cố và kế hoạch thu hồi.

## Tài liệu tham khảo

- [Jaeger v2.23 - Securing Jaeger Installation](https://www.jaegertracing.io/docs/2.23/deployment/security/) — ma trận TLS/mTLS, xác thực storage, Query UI/API và cấu hình basicauth.
- [Jaeger v2 - Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — cấu hình YAML, biến môi trường, jaeger_storage và jaeger_query.
- [OpenTelemetry Operator - Creating an OpenTelemetry Collector](https://github.com/open-telemetry/opentelemetry-operator/blob/main/docs/getting-started/collector.md) — cấu hình OpenTelemetryCollector và cách Operator chuyển cấu hình vào Pod.
- [OpenTelemetry Collector - Configuration](https://opentelemetry.io/docs/collector/configuration/) — tham chiếu biến môi trường trong cấu hình Collector.
- [OpenTelemetry Collector - Security Best Practices](https://opentelemetry.io/docs/security/config-best-practices/) — bảo vệ cấu hình, chứng thư, xác thực và pipeline.
- [OpenTelemetry Collector - TLS Configuration](https://github.com/open-telemetry/opentelemetry-collector/blob/main/config/configtls/README.md) — cấu hình TLS/mTLS, CA, cert, key và reload.
- [Kubernetes - Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — Secret volume, env, cập nhật dữ liệu và giới hạn truy cập.
- [Kubernetes - Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) — encryption at rest, RBAC tối thiểu và bảo vệ dữ liệu bí mật.
- [Kubernetes - Encrypting Confidential Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/) — cấu hình mã hóa dữ liệu API như Secret trong etcd.
