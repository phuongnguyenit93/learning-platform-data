# Triển khai có TLS, xác thực và phạm vi truy cập phù hợp

Jaeger v2 tiếp nhận trace từ ứng dụng, xử lý qua pipeline OpenTelemetry Collector, ghi dữ liệu vào storage và cung cấp giao diện cùng Query API. Mỗi kết nối đều có ranh giới tin cậy riêng: ứng dụng gửi OTLP, người vận hành truy vấn Jaeger, tiến trình Jaeger kết nối storage và Kubernetes cấp phát cấu hình cho Pod. Chỉ bật HTTPS cho giao diện chưa đủ bảo vệ toàn bộ luồng dữ liệu.

Bài thực hành này xây dựng một triển khai Jaeger v2 trên Kubernetes với TLS/mTLS cho OTLP, xác thực người dùng ở cổng truy cập Query, TLS và credential cho storage, cùng NetworkPolicy và RBAC giới hạn phạm vi truy cập. Sau khi triển khai, bạn sẽ kiểm tra cả kết nối hợp lệ lẫn các trường hợp phải bị từ chối.

## Mục tiêu

Sau khi hoàn thành, bạn có thể:

- Xác định các ranh giới tin cậy và luồng dữ liệu cần bảo vệ trong Jaeger v2.
- Tạo Kubernetes Secret cho chứng thư, CA, khóa và thông tin xác thực.
- Cấu hình OTLP receiver yêu cầu TLS hoặc mTLS.
- Bảo vệ Jaeger UI/Query API bằng TLS và xác thực tại gateway hoặc reverse proxy.
- Bảo vệ kết nối từ Jaeger đến storage bằng TLS và credential có quyền tối thiểu.
- Giới hạn truy cập bằng Service nội bộ, NetworkPolicy và RBAC.
- Kiểm chứng kết nối thành công, từ chối client không hợp lệ và truy vấn đúng phạm vi.

## 1. Kiến trúc bảo mật của bài thực hành

Mô hình gồm ba luồng chính:

    Ứng dụng đã instrument
        |
        | OTLP/gRPC + mTLS
        v
    Kubernetes Service (ClusterIP)
        |
        v
    Jaeger v2 OTLP receiver
        |
        v
    Processor và storage exporter
        |
        | TLS + credential
        v
    Storage backend

    Người vận hành
        |
        | HTTPS + OIDC/Basic Auth
        v
    Ingress / API Gateway
        |
        | TLS tới Query nếu bật TLS ở backend
        v
    Jaeger Query / UI
        |
        v
    Storage backend

    Kubernetes Operator
        |
        | RBAC có phạm vi
        v
    OpenTelemetryCollector và Pod Jaeger

Các lớp bảo vệ có mục đích khác nhau:

| Luồng | Bảo vệ cần có | Phạm vi quyền |
|---|---|---|
| Ứng dụng → OTLP | TLS hoặc mTLS; xác minh CA và hostname | Chỉ workload được cấp danh tính mới gửi trace |
| Người vận hành → Query | HTTPS, OIDC hoặc cơ chế xác thực tương đương | Chỉ nhóm được phép mới xem trace |
| Jaeger → Storage | TLS, xác thực backend và quyền tối thiểu | Tài khoản Jaeger chỉ có quyền cần thiết để ghi/đọc |
| Operator → Kubernetes API | TLS của API server và RBAC | Operator chỉ quản lý tài nguyên cần thiết |
| Pod → Secret | Secret volume/env, mã hóa at rest và quyền Kubernetes tối thiểu | Chỉ workload được chỉ định nhận secret |
| Mạng nội bộ | Service ClusterIP và NetworkPolicy | Chỉ namespace/workload cần thiết được kết nối |

TLS cung cấp mã hóa và xác minh danh tính đầu bên kia khi được cấu hình đúng. TLS không tự quyết định người dùng có được xem trace hay ứng dụng có được gửi dữ liệu hay không. Xác thực xác định danh tính; authorization và NetworkPolicy giới hạn hành động hoặc đường mạng mà danh tính đó được phép sử dụng.

## 2. Chuẩn bị namespace, Operator và chứng thư

Bài thực hành giả định:

- Kubernetes cluster có CNI hỗ trợ NetworkPolicy.
- OpenTelemetry Operator đã được cài và CRD OpenTelemetryCollector sẵn sàng.
- Có CA nội bộ hoặc hệ thống PKI để cấp chứng thư.
- Có storage backend hỗ trợ TLS và xác thực, ví dụ Elasticsearch.
- Có ingress controller hoặc API gateway hỗ trợ TLS và xác thực người dùng.
- Các file khóa/chứng thư được tạo và lưu trong thư mục bảo mật bên ngoài Git.

Tạo namespace:

    kubectl create namespace observability

Nếu namespace đã tồn tại, bỏ qua lệnh tạo. Kiểm tra Operator và CRD:

    kubectl get pods -n opentelemetry-operator-system
    kubectl get crd opentelemetrycollectors.opentelemetry.io

Cấp các cặp chứng thư phù hợp với từng danh tính. Không dùng một private key chung cho tất cả ứng dụng. Ít nhất cần chuẩn bị:

| Chứng thư | Chủ thể sử dụng | Dữ liệu cần có |
|---|---|---|
| OTLP server certificate | Jaeger receiver | Certificate, private key, SAN chứa DNS Service |
| Client CA | Jaeger receiver | CA dùng xác minh client certificate |
| Client certificate | Ứng dụng gửi trace | Certificate và private key riêng cho workload |
| Query server certificate | Jaeger Query hoặc gateway | Certificate, private key, SAN chứa hostname truy cập |
| Query client CA (nếu dùng mTLS nội bộ) | Query gRPC listener | CA xác minh client certificate |
| Storage CA | Jaeger storage client | CA xác minh chứng thư của storage server |

SAN của OTLP server certificate cần khớp hostname mà ứng dụng gọi, ví dụ tên Service đầy đủ trong cluster. Nếu ứng dụng kết nối qua một hostname khác, chứng thư phải có SAN tương ứng. Không xử lý lỗi hostname bằng cách tắt xác minh chứng thư trong production.

## 3. Lưu chứng thư và credential bằng Kubernetes Secret

Secret phải nằm trong cùng namespace với OpenTelemetryCollector. Ví dụ tạo Secret cho OTLP server:

    kubectl create secret tls jaeger-otlp-server \
      --cert=./private/otlp-server.crt \
      --key=./private/otlp-server.key \
      -n observability

Tạo Secret chứa CA được dùng để xác minh chứng thư client:

    kubectl create secret generic jaeger-otlp-client-ca \
      --from-file=ca.crt=./private/clients-ca.crt \
      -n observability

Tạo Secret cho Query server:

    kubectl create secret tls jaeger-query-server \
      --cert=./private/query-server.crt \
      --key=./private/query-server.key \
      -n observability

Tạo Secret chứa CA để Query gRPC xác minh client nội bộ, nếu bật mTLS cho listener này:

    kubectl create secret generic jaeger-query-client-ca \
      --from-file=ca.crt=./private/query-clients-ca.crt \
      -n observability

Tạo Secret cho CA của storage:

    kubectl create secret generic jaeger-storage-ca \
      --from-file=ca.crt=./private/storage-ca.crt \
      -n observability

Tạo Secret chứa credential storage từ các file được bảo vệ:

    kubectl create secret generic jaeger-storage-auth \
      --from-file=username=./private/storage-username.txt \
      --from-file=password=./private/storage-password.txt \
      -n observability

Nếu gateway dùng Basic Authentication, tạo file htpasswd bằng bcrypt. Lệnh sau hỏi mật khẩu tương tác:

    htpasswd -cB ./private/jaeger-query.htpasswd jaeger-reader

Đưa file vào Secret để gateway hoặc ingress controller có thể mount theo cách triển khai của nền tảng:

    kubectl create secret generic jaeger-query-auth \
      --from-file=htpasswd=./private/jaeger-query.htpasswd \
      -n observability

Các lệnh trên minh họa cách tạo Secret từ file; trong production nên lấy dữ liệu trực tiếp từ secret manager hoặc quy trình PKI. Không truyền mật khẩu trực tiếp bằng tham số dòng lệnh, không commit file private và không đưa nội dung Secret vào log.

Kiểm tra metadata mà không in giá trị:

    kubectl get secrets -n observability
    kubectl describe secret jaeger-otlp-server -n observability
    kubectl describe secret jaeger-storage-auth -n observability

Base64 trong trường data của Kubernetes Secret chỉ là cách biểu diễn dữ liệu, không phải mã hóa. Bật encryption at rest cho etcd, bảo vệ bản sao lưu, giới hạn RBAC và kiểm soát quyền tạo Pod trong namespace chứa Secret.

## 4. Khai báo Secret trong OpenTelemetryCollector

OpenTelemetry Operator quản lý Pod dựa trên tài nguyên OpenTelemetryCollector. Các trường env, volumes và volumeMounts đưa credential cùng chứng thư vào tiến trình Jaeger. Secret volume nên được mount read-only.

Ví dụ phần spec khai báo:

    apiVersion: opentelemetry.io/v1beta1
    kind: OpenTelemetryCollector
    metadata:
      name: jaeger-secure
      namespace: observability
      labels:
        app.kubernetes.io/name: jaeger
        app.kubernetes.io/instance: secure
    spec:
      mode: deployment
      replicas: 2
      image: jaegertracing/jaeger:<jaeger-v2-version>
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
        - name: otlp-server-tls
          secret:
            secretName: jaeger-otlp-server
        - name: otlp-client-ca
          secret:
            secretName: jaeger-otlp-client-ca
        - name: query-server-tls
          secret:
            secretName: jaeger-query-server
        - name: query-client-ca
          secret:
            secretName: jaeger-query-client-ca
        - name: storage-ca
          secret:
            secretName: jaeger-storage-ca
      volumeMounts:
        - name: otlp-server-tls
          mountPath: /etc/jaeger/otlp-server
          readOnly: true
        - name: otlp-client-ca
          mountPath: /etc/jaeger/otlp-client-ca
          readOnly: true
        - name: query-server-tls
          mountPath: /etc/jaeger/query-server
          readOnly: true
        - name: query-client-ca
          mountPath: /etc/jaeger/query-client-ca
          readOnly: true
        - name: storage-ca
          mountPath: /etc/jaeger/storage-ca
          readOnly: true

Phần trên là phần khai báo Secret của custom resource; ghép nó với trường config đầy đủ ở phần tiếp theo. Thay image placeholder bằng tag Jaeger v2 đã kiểm thử và cố định phiên bản. Kiểm tra schema CRD của OpenTelemetry Operator đang cài trước khi áp dụng, vì các trường và API version phụ thuộc release.

Biến môi trường lấy giá trị từ Secret tại thời điểm Pod được tạo. Khi credential thay đổi, Pod đang chạy không tự nhận giá trị env mới; cần rollout workload theo quy trình. Secret volume được kubelet cập nhật theo cơ chế eventual consistency, nhưng tiến trình phải hỗ trợ reload hoặc được restart có kiểm soát để dùng chứng thư mới.

## 5. Bật TLS/mTLS cho OTLP receiver

OTLP receiver là điểm tiếp nhận trace từ ứng dụng. TLS mã hóa dữ liệu trên đường truyền và xác minh chứng thư server. mTLS yêu cầu client trình chứng thư để Jaeger xác minh danh tính ứng dụng.

Cấu hình receiver trong Jaeger v2:

    receivers:
      otlp:
        protocols:
          grpc:
            endpoint: 0.0.0.0:4317
            tls:
              cert_file: /etc/jaeger/otlp-server/tls.crt
              key_file: /etc/jaeger/otlp-server/tls.key
              client_ca_file: /etc/jaeger/otlp-client-ca/ca.crt
              client_auth_type: require_and_verify_client_cert
          http:
            endpoint: 0.0.0.0:4318
            tls:
              cert_file: /etc/jaeger/otlp-server/tls.crt
              key_file: /etc/jaeger/otlp-server/tls.key
              client_ca_file: /etc/jaeger/otlp-client-ca/ca.crt
              client_auth_type: require_and_verify_client_cert

Với mTLS, receiver chỉ chấp nhận client có chứng thư hợp lệ được CA tin cậy cấp. Nếu chỉ bật TLS một chiều, bỏ client_ca_file và client_auth_type; khi đó ứng dụng vẫn phải xác minh chứng thư server.

Cấu hình ứng dụng gửi OTLP/gRPC có thể dùng các biến môi trường OpenTelemetry SDK sau, nếu SDK/ngôn ngữ hỗ trợ:

    OTEL_EXPORTER_OTLP_ENDPOINT=https://jaeger-secure-collector.observability.svc.cluster.local:4317
    OTEL_EXPORTER_OTLP_PROTOCOL=grpc
    OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/ca.crt
    OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE=/var/run/otel-certs/tls.crt
    OTEL_EXPORTER_OTLP_CLIENT_KEY=/var/run/otel-certs/tls.key

Trong ví dụ, CA xác minh server được cấu hình qua OTEL_EXPORTER_OTLP_CERTIFICATE; client certificate và key xác thực ứng dụng với receiver. Mount chứng thư client vào Pod ứng dụng từ Secret riêng trong namespace ứng dụng. Không mount private key của ứng dụng vào Pod Jaeger.

Nếu dùng OTLP/HTTP, cấu hình endpoint và protocol tương ứng, đồng thời kiểm tra đường dẫn HTTP theo SDK. Không nhầm cổng gRPC 4317 với HTTP 4318. Không dùng cấu hình insecure hoặc bỏ xác minh CA trong production.

## 6. Bảo vệ storage bằng TLS và xác thực

Jaeger v2 cần kết nối storage để ghi và truy vấn trace. Nếu dùng Elasticsearch, khai báo backend trong extension jaeger_storage, tham chiếu credential từ môi trường và CA từ Secret volume.

Ví dụ cấu hình:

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
      jaeger_query:
        storage:
          traces: primary
        http:
          endpoint: 0.0.0.0:16686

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

Phần cấu hình trên minh họa các liên kết quan trọng; cần ghép với receiver mTLS, processor memory_limiter/batch và các listener Query đã chọn. Schema xác thực và TLS phụ thuộc backend. Không sao chép cấu hình Elasticsearch sang Cassandra, OpenSearch hoặc backend khác mà không kiểm tra tài liệu đúng phiên bản.

Tài khoản storage của Jaeger chỉ nên có quyền cần thiết. Nếu topology tách ingest và Query, cân nhắc credential ghi cho Collector và credential đọc cho Query nếu backend cùng mô hình triển khai hỗ trợ. Tránh dùng tài khoản quản trị cluster hoặc tài khoản dùng chung với ứng dụng nghiệp vụ.

Khi Jaeger kết nối storage qua HTTPS, hostname trong server certificate phải khớp server URL. CA phải xác minh được chain. Không tắt TLS verification để bỏ qua lỗi chứng thư; hãy sửa CA, SAN hoặc hostname.

## 7. Bảo vệ Jaeger Query và UI

Jaeger Query có thể trả về span attributes, exception và dữ liệu nghiệp vụ. Vì vậy, không công khai trực tiếp cổng Query ra Internet. Đặt Service ở chế độ ClusterIP và cho phép truy cập qua Ingress hoặc API Gateway có TLS và xác thực.

Mô hình khuyến nghị:

    Trình duyệt
       |
       | HTTPS
       v
    Ingress / API Gateway
       |
       | OIDC hoặc Basic Authentication
       | Authorization theo nhóm
       v
    Jaeger Query Service (ClusterIP)
       |
       v
    jaeger_query extension

Gateway có thể dùng OIDC/SSO của tổ chức để xác thực người dùng và giới hạn nhóm được xem trace. Với môi trường nhỏ, có thể dùng Basic Authentication qua htpasswd do gateway hỗ trợ. Không mặc định rằng Ingress controller nào cũng hỗ trợ cùng một annotation hoặc cơ chế auth; cấu hình theo tài liệu của controller đang dùng.

Có hai cách bảo vệ kết nối từ gateway đến Query:

- **TLS termination tại gateway:** gateway nhận HTTPS và chuyển tiếp HTTP đến Query trong mạng cluster được giới hạn chặt. Chỉ dùng khi chính sách mạng và threat model cho phép.
- **TLS re-encryption hoặc passthrough:** gateway kết nối HTTPS đến Query hoặc chuyển tiếp TLS. Cấu hình backend protocol theo controller; nếu Query yêu cầu TLS thì gateway không được gửi HTTP thuần đến cổng đó.

Nếu bật TLS trực tiếp trên Query HTTP, mount Secret jaeger-query-server và khai báo:

    extensions:
      jaeger_query:
        storage:
          traces: primary
        http:
          endpoint: 0.0.0.0:16686
          tls:
            cert_file: /etc/jaeger/query-server/tls.crt
            key_file: /etc/jaeger/query-server/tls.key

Nếu có client dùng Query gRPC, chỉ mở cổng 16685 trong mạng nội bộ cần thiết. Có thể bật TLS/mTLS cho gRPC listener bằng chứng thư server và CA client riêng; không đưa gRPC Query ra ngoài nếu không có yêu cầu. Xác thực tại gateway HTTP không tự bảo vệ một listener gRPC được mở riêng.

Ví dụ Ingress dưới đây minh họa TLS ở biên. Thay hostname, ingressClassName và tên Service bằng giá trị thực tế; cơ chế xác thực OIDC/Basic và TLS đến backend phải được cấu hình theo controller:

    apiVersion: networking.k8s.io/v1
    kind: Ingress
    metadata:
      name: jaeger-query
      namespace: observability
    spec:
      ingressClassName: <ingress-class>
      tls:
        - hosts:
            - jaeger.example.internal
          secretName: jaeger-query-edge-tls
      rules:
        - host: jaeger.example.internal
          http:
            paths:
              - path: /
                pathType: Prefix
                backend:
                  service:
                    name: <jaeger-query-service>
                    port:
                      number: 16686

Ingress resource này chỉ khai báo route và TLS termination. Nó không tự cấu hình OIDC, Basic Auth, authorization hoặc TLS re-encryption đến backend. Hãy bổ sung policy của ingress controller và bảo đảm Query Service không có đường truy cập vòng ngoài gateway.

## 8. Giới hạn phạm vi mạng bằng Service và NetworkPolicy

Dùng Service ClusterIP cho OTLP receiver và Query trong mạng nội bộ. Chỉ tạo LoadBalancer hoặc NodePort khi có yêu cầu kiến trúc được phê duyệt.

NetworkPolicy cần giới hạn:

- OTLP receiver chỉ nhận từ namespace hoặc workload ứng dụng được phép.
- Query chỉ nhận từ ingress/gateway và nhóm vận hành nội bộ cần thiết.
- Jaeger chỉ kết nối đến storage và dịch vụ hạ tầng cần thiết.
- Pod ứng dụng không được truy cập trực tiếp Query hoặc storage.
- Các namespace khác không được truy cập receiver chỉ vì Service có DNS nội bộ.

Ví dụ policy giới hạn ingress OTLP từ namespace ứng dụng có label phù hợp. Các label namespace và Pod phải được xác minh trong cluster trước khi áp dụng:

    apiVersion: networking.k8s.io/v1
    kind: NetworkPolicy
    metadata:
      name: jaeger-allow-otlp-from-apps
      namespace: observability
    spec:
      podSelector:
        matchLabels:
          app.kubernetes.io/instance: secure
      policyTypes:
        - Ingress
      ingress:
        - from:
            - namespaceSelector:
                matchLabels:
                  observability-access: otlp
          ports:
            - protocol: TCP
              port: 4317
            - protocol: TCP
              port: 4318

Label trong podSelector phải khớp label Pod thực tế do OpenTelemetry Operator tạo. Không giả định label trên custom resource tự động được truyền nguyên vẹn xuống Pod. Kiểm tra bằng kubectl get pods --show-labels trước khi áp dụng.

Tạo policy riêng cho Query chỉ cho phép ingress controller hoặc gateway namespace truy cập cổng 16686. Nếu dùng gRPC Query, cho phép cổng 16685 từ đúng client nội bộ. Nếu áp dụng default-deny egress, phải cho phép DNS và storage endpoint; nếu không, Pod có thể không phân giải Service hoặc không ghi được trace.

NetworkPolicy chỉ có hiệu lực khi CNI hỗ trợ thực thi. Một policy có vẻ đúng trong YAML nhưng CNI không hỗ trợ enforcement sẽ không tạo ra ranh giới mạng như mong muốn. Sau khi áp dụng, kiểm tra cả kết nối được phép lẫn kết nối phải bị từ chối.

## 9. Giới hạn quyền Kubernetes bằng RBAC

OpenTelemetry Operator cần quyền để theo dõi custom resource và quản lý workload. Quyền đó phải được cấp cho ServiceAccount của Operator theo manifest chính thức của release, không sao chép sang ServiceAccount chạy Jaeger.

Tiến trình Jaeger thường không cần quyền đọc toàn bộ Secret qua Kubernetes API nếu Secret đã được mount thành volume hoặc được tham chiếu bằng secretKeyRef. Không cấp cluster-admin hoặc quyền list/watch tất cả Secret cho Pod Jaeger chỉ để sử dụng credential.

Nguyên tắc RBAC:

- Tách ServiceAccount của Operator và ServiceAccount của Jaeger workload.
- Chỉ cấp quyền đọc tài nguyên Kubernetes mà tiến trình thực sự cần.
- Không cấp quyền tạo Pod, Deployment hoặc Secret cho ứng dụng gửi trace.
- Giới hạn quyền get/list/watch Secret theo namespace và nhu cầu của controller.
- Kiểm soát quyền tạo Pod trong namespace observability vì người có thể tạo Pod thường có khả năng mount Secret của namespace đó.
- Dùng Role/RoleBinding khi quyền chỉ cần trong một namespace; dùng ClusterRole/ClusterRoleBinding khi chức năng operator thực sự cần phạm vi cluster.

Kiểm tra quyền hiệu lực bằng lệnh impersonation phù hợp với tài khoản kiểm thử:

    kubectl auth can-i get secrets -n observability --as=system:serviceaccount:observability:jaeger-runtime
    kubectl auth can-i list secrets -n observability --as=system:serviceaccount:observability:jaeger-runtime
    kubectl auth can-i create deployments -n observability --as=system:serviceaccount:observability:jaeger-runtime

Thay tên ServiceAccount theo workload thực tế. Kết quả kỳ vọng là chỉ các quyền đã được phê duyệt mới trả về yes. Người chạy lệnh cần quyền impersonate; nếu không có, dùng quy trình kiểm tra RBAC của quản trị cluster.

## 10. Triển khai cấu hình tích hợp

Khi đã tạo Secret và xác định policy, ghép các phần sau vào một OpenTelemetryCollector:

- image Jaeger v2 đã cố định.
- env lấy username/password storage từ Secret.
- volumes và volumeMounts cho OTLP server certificate, client CA, Query certificate và storage CA.
- OTLP receiver bật TLS/mTLS.
- jaeger_storage và jaeger_storage_exporter dùng TLS/auth.
- jaeger_query đọc đúng backend và chỉ mở các listener cần thiết.
- processor memory_limiter và batch.
- Service công bố cổng OTLP và Query phù hợp.
- NetworkPolicy chỉ cho phép nguồn kết nối cần thiết.

Ví dụ pipeline rút gọn:

    receivers:
      otlp:
        protocols:
          grpc:
            endpoint: 0.0.0.0:4317
            tls:
              cert_file: /etc/jaeger/otlp-server/tls.crt
              key_file: /etc/jaeger/otlp-server/tls.key
              client_ca_file: /etc/jaeger/otlp-client-ca/ca.crt
              client_auth_type: require_and_verify_client_cert
          http:
            endpoint: 0.0.0.0:4318
            tls:
              cert_file: /etc/jaeger/otlp-server/tls.crt
              key_file: /etc/jaeger/otlp-server/tls.key
              client_ca_file: /etc/jaeger/otlp-client-ca/ca.crt
              client_auth_type: require_and_verify_client_cert

    processors:
      memory_limiter:
        check_interval: 1s
        limit_percentage: 75
        spike_limit_percentage: 15
      batch:
        timeout: 5s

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

Đây là đoạn pipeline để ghép với extensions và storage backend ở phần trước. Đảm bảo mọi component được khai báo đều có trong Jaeger v2 image. Cấu hình hoàn chỉnh phải được kiểm tra theo schema của phiên bản Jaeger và OpenTelemetry Operator đã cố định.

Áp dụng manifest sau khi đã lưu trong hệ thống quản lý cấu hình:

    kubectl apply -f jaeger-secure.yaml

Kiểm tra custom resource, Pod, Service và sự kiện:

    kubectl get opentelemetrycollector jaeger-secure -n observability
    kubectl get pods,services -n observability
    kubectl get endpointslices -n observability
    kubectl describe opentelemetrycollector jaeger-secure -n observability

Tên Deployment và Service do Operator tạo có thể khác theo phiên bản. Dùng tên thực tế từ cluster khi cấu hình Ingress, port-forward và NetworkPolicy.

## 11. Kiểm thử kết nối hợp lệ và không hợp lệ

Một triển khai bảo mật cần chứng minh cả kết nối được phép lẫn kết nối bị từ chối. Chỉ kiểm tra một request thành công không chứng minh policy đang giới hạn đúng.

### 11.1. Kiểm thử OTLP mTLS hợp lệ

Từ Pod ứng dụng có client certificate được cấp và CA tin cậy:

- Gửi một trace thử nghiệm với service name dễ nhận diện.
- Xác nhận DNS Service và cổng OTLP hoạt động.
- Kiểm tra không có lỗi TLS handshake hoặc xác thực client.
- Tìm trace trong Jaeger Query bằng service name hoặc trace ID.
- Xác nhận span gốc, span con và các thuộc tính bắt buộc.

Nếu dùng telemetrygen hoặc SDK, cấu hình CA, client certificate và private key theo cách công cụ đó hỗ trợ. Không đưa private key vào command line hoặc output.

### 11.2. Kiểm thử client không có chứng thư

Từ một Pod không mount client certificate, thử gửi OTLP đến receiver mTLS. Kết nối phải thất bại ở bước TLS handshake hoặc xác thực client. Kiểm tra log receiver và xác nhận trace không xuất hiện trong Query.

Nếu request vẫn thành công, kiểm tra receiver có thật sự bật client_ca_file và client_auth_type, Service có đang trỏ đến Pod đúng cấu hình và có endpoint khác chưa được bảo vệ hay không.

### 11.3. Kiểm thử Query authentication

Truy cập Jaeger UI qua hostname Ingress:

- Không có credential hoặc phiên đăng nhập: request phải bị từ chối hoặc chuyển đến luồng đăng nhập.
- Người dùng hợp lệ nhưng không thuộc nhóm được phép: gateway phải từ chối theo authorization policy.
- Người dùng thuộc nhóm được phép: UI và Query API trả dữ liệu theo quyền đã cấp.

Kiểm tra cả API trực tiếp và đường truy cập qua gateway. Không để một Service LoadBalancer hoặc NodePort khác mở Query ngoài ý muốn.

### 11.4. Kiểm thử storage authentication và TLS

Từ Pod Jaeger:

- Xác nhận storage hostname khớp SAN của server certificate.
- Xác nhận CA bundle xác minh được certificate chain.
- Xác nhận credential có thể ghi và Query có thể đọc trace.
- Thử trong môi trường kiểm thử với credential sai hoặc thiếu để xác nhận backend từ chối.
- Kiểm tra log exporter không chứa password hoặc token.

Không thử credential sai bằng cách thay Secret production đang hoạt động. Dùng namespace và storage thử nghiệm hoặc một credential test riêng.

## 12. Kiểm tra phạm vi truy cập bằng NetworkPolicy

Tạo ma trận truy cập trước khi áp dụng policy:

| Nguồn | OTLP receiver | Query/UI | Storage |
|---|---|---|---|
| Ứng dụng được phép gửi trace | Cho phép | Từ chối | Từ chối |
| Ingress/Gateway | Từ chối nếu không có nhiệm vụ gửi trace | Cho phép | Từ chối |
| Nhóm vận hành qua gateway | Không cần truy cập trực tiếp | Cho phép theo xác thực | Từ chối trực tiếp |
| Jaeger workload | Listener nội bộ theo cấu hình | Nội bộ nếu cần | Cho phép |
| Namespace không liên quan | Từ chối | Từ chối | Từ chối |

Sau khi áp dụng policy, thử kết nối từ ít nhất hai Pod: một Pod trong namespace được phép và một Pod ở namespace không được phép. Kết quả phải phù hợp ma trận.

Nếu cần egress policy, cho phép Jaeger kết nối đến storage theo namespace/Pod selector và cổng thực tế. Đồng thời cho phép DNS đến kube-dns/CoreDNS. Thiếu rule DNS có thể làm lỗi phân giải tên storage, trong khi log biểu hiện như lỗi kết nối backend.

## 13. Xoay vòng chứng thư và credential

Thông tin bí mật phải có vòng đời rõ ràng: cấp phát, phân phối, sử dụng, luân chuyển và thu hồi.

### 13.1. Xoay vòng mật khẩu storage

1. Tạo credential mới ở backend với quyền tối thiểu.
2. Cập nhật Secret hoặc tạo Secret version mới.
3. Nếu dùng env secretKeyRef, rollout Pod Jaeger để nhận giá trị mới.
4. Xác nhận exporter ghi được và Query đọc được trace.
5. Thu hồi credential cũ sau khi xác minh.
6. Ghi lại thời điểm và owner của thay đổi.

Nếu backend chỉ cho phép một credential tại một thời điểm, lập kế hoạch cửa sổ thay đổi để tránh gián đoạn. Không thu hồi credential cũ trước khi Pod mới đã kết nối thành công.

### 13.2. Xoay vòng chứng thư

1. Kiểm tra ngày hết hạn, SAN, key usage và CA chain.
2. Cấp chứng thư mới và private key mới.
3. Nếu đổi CA, triển khai trust bundle có cả CA cũ và CA mới trong giai đoạn chuyển tiếp.
4. Cập nhật Secret.
5. Nạp lại chứng thư bằng reload được hỗ trợ hoặc rollout Pod có kiểm soát.
6. Kiểm tra TLS/mTLS handshake và gửi trace thử.
7. Sau khi client đã chuyển, loại CA cũ và thu hồi certificate cũ theo quy trình PKI.

Secret volume có thể được cập nhật trên filesystem, nhưng tiến trình không nhất thiết tự reload. Biến môi trường của Pod đang chạy không tự thay đổi khi Secret đổi. Xác nhận hành vi reload của component hoặc thực hiện rollout có kiểm soát.

### 13.3. Xử lý khi credential bị lộ

Nếu password, token hoặc private key xuất hiện trong log, trace, ticket hay Git:

- Thu hồi hoặc xoay vòng credential ngay theo quy trình sự cố.
- Xác định phạm vi truy cập và thời gian có thể đã bị lộ.
- Rà soát log/audit để tìm truy cập bất thường.
- Xóa bản sao không cần thiết theo chính sách lưu trữ.
- Cập nhật instrumentation hoặc pipeline để không ghi lại secret.
- Không chỉ xóa trace mà bỏ qua việc thu hồi credential.

## 14. Chẩn đoán sự cố TLS, authentication và access scope

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| OTLP báo unknown authority | Ứng dụng thiếu CA hoặc CA bundle sai | Kiểm tra CA chain và biến OTEL_EXPORTER_OTLP_CERTIFICATE |
| OTLP báo hostname mismatch | SAN không khớp DNS Service | Kiểm tra hostname endpoint và SAN certificate |
| mTLS handshake thất bại | Client cert không được CA tin cậy, hết hạn hoặc thiếu private key | Kiểm tra cert chain, thời hạn và cặp cert/key |
| Client không có cert vẫn gửi được | Receiver chỉ bật TLS một chiều hoặc client auth chưa bắt buộc | Kiểm tra client_ca_file, client_auth_type và Service backend |
| Storage trả 401/403 | Sai credential hoặc tài khoản thiếu quyền | Kiểm tra Secret reference và role của tài khoản backend |
| Storage báo x509 error | Jaeger không tin cậy CA của storage | Kiểm tra CA volume, server URL và certificate chain |
| Query trả 401 | Credential hoặc phiên đăng nhập không hợp lệ | Kiểm tra gateway authentication và policy |
| Query truy cập được từ namespace lạ | NetworkPolicy chưa áp dụng, selector sai hoặc CNI không enforce | Kiểm tra labels, policy, CNI và thử kết nối từ Pod khác |
| Ingress báo 502/503 | Backend Service sai, endpoint không Ready hoặc HTTP/HTTPS không khớp | Kiểm tra Service, EndpointSlice và backend protocol |
| Thay Secret nhưng kết nối vẫn dùng credential cũ | Env chưa được rollout hoặc tiến trình chưa reload file | Kiểm tra Pod revision, file mount và reload behavior |
| UI mở được nhưng API bị lộ | Chỉ bảo vệ trang UI hoặc còn Service bypass gateway | Kiểm tra Query API, gRPC listener, NodePort và LoadBalancer |

Khi debug, chỉ ghi tên Secret, key, fingerprint certificate, ngày hết hạn và mã lỗi. Không in private key, password, token hoặc toàn bộ Secret YAML.

## 15. Checklist nghiệm thu triển khai tích hợp

- [ ] OpenTelemetry Operator và CRD đúng phiên bản đã kiểm thử.
- [ ] Jaeger v2 image được cố định theo tag hoặc digest.
- [ ] OTLP receiver bật TLS; mTLS được bật khi cần xác minh danh tính client.
- [ ] SAN certificate khớp DNS Service mà ứng dụng sử dụng.
- [ ] Ứng dụng chỉ gửi trace bằng CA và client certificate được cấp.
- [ ] Storage dùng TLS và credential riêng có quyền tối thiểu.
- [ ] jaeger_storage_exporter và jaeger_query cùng tham chiếu đúng backend.
- [ ] Query Service là nội bộ và chỉ gateway được phép truy cập.
- [ ] Gateway xác thực người dùng và giới hạn nhóm được phép xem trace.
- [ ] Query gRPC không bị mở rộng ngoài phạm vi; nếu dùng thì có TLS/mTLS và policy riêng.
- [ ] NetworkPolicy cho phép đúng ứng dụng, gateway và storage; từ chối namespace không liên quan.
- [ ] RBAC của Operator và workload được tách biệt, không cấp quyền rộng cho Jaeger.
- [ ] Secret được bảo vệ at rest, mount read-only và có lịch xoay vòng.
- [ ] Kiểm thử client hợp lệ thành công và client không có certificate bị từ chối.
- [ ] Kiểm thử Query không có credential bị từ chối.
- [ ] Trace thử nghiệm được ghi và truy vấn thành công.
- [ ] Không có password, token hoặc private key trong log, trace hay repository.

## Tài liệu tham khảo

- [Jaeger v2 - Securing Jaeger Installation](https://www.jaegertracing.io/docs/2.23/deployment/security/) — TLS/mTLS, xác thực Query và bảo vệ kết nối storage.
- [Jaeger v2 - Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — receiver, processor, exporter, extension và pipeline.
- [OpenTelemetry Operator - Kubernetes](https://opentelemetry.io/docs/platforms/kubernetes/operator/) — cài đặt và vận hành OpenTelemetry Operator.
- [OpenTelemetry Collector - TLS Configuration](https://github.com/open-telemetry/opentelemetry-collector/blob/main/config/configtls/README.md) — cấu hình server/client TLS và mTLS.
- [OpenTelemetry Collector - Security Best Practices](https://opentelemetry.io/docs/security/config-best-practices/) — bảo vệ dữ liệu và cấu hình Collector.
- [Kubernetes - Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — Secret volume, env và quản lý dữ liệu bí mật.
- [Kubernetes - Good Practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) — RBAC, encryption at rest và bảo vệ Secret.
- [Kubernetes - Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — giới hạn ingress/egress giữa Pod.
- [Kubernetes - RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Role, ClusterRole và binding quyền.
- [Kubernetes - Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/) — định tuyến HTTP/HTTPS vào Service.
