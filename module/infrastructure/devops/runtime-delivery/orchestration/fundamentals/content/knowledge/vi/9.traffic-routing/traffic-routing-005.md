# Quản lý điểm kết thúc TLS và chuỗi tin cậy

Khi đưa một ứng dụng Kubernetes ra mạng, TLS giúp bảo vệ dữ liệu truyền đi và xác minh danh tính đầu bên kia của kết nối. Để HTTPS hoạt động đúng, hệ thống phải xác định nơi kết thúc TLS, cung cấp chứng thư phù hợp với hostname, bảo vệ private key và thiết lập chuỗi tin cậy giữa các thành phần giao tiếp.

Trong cluster, TLS có thể kết thúc tại load balancer bên ngoài, Ingress controller, Gateway hoặc chính ứng dụng trong Pod. Nếu một kết nối được mã hóa ở nhiều chặng, mỗi chặng có thể cần chứng thư và chính sách xác minh riêng. Vì vậy, quản lý TLS là bài toán về ranh giới tin cậy và vòng đời chứng thư, không chỉ là tạo một Secret chứa certificate.

## Điểm kết thúc TLS là gì?

**Điểm kết thúc TLS** (*TLS termination point*) là thành phần thực hiện bắt tay TLS với client, xác minh hoặc trình bày chứng thư, giải mã dữ liệu nhận được và xử lý lưu lượng sau khi kết nối được thiết lập.

Một luồng truy cập ứng dụng phổ biến có thể gồm:

```text
Client -- HTTPS --> Load Balancer -- HTTPS --> Ingress/Gateway
                                      -- HTTP hoặc HTTPS --> Service/Pod
```

Các thành phần trong luồng có thể được cấu hình theo nhiều cách:

- Load balancer kết thúc TLS và chuyển HTTP vào cluster.
- Load balancer chuyển tiếp TCP/TLS đến Ingress hoặc Gateway để thành phần này kết thúc TLS.
- Ingress hoặc Gateway kết thúc TLS rồi chuyển HTTP đến backend.
- Ingress hoặc Gateway kết thúc TLS ở phía client, sau đó tạo một kết nối TLS mới đến backend (TLS re-encryption).
- TLS được chuyển tiếp nguyên vẹn đến ứng dụng trong Pod (TLS passthrough); ứng dụng tự thực hiện bắt tay và giải mã.

Không có lựa chọn nào tự động phù hợp với mọi hệ thống. Cần quyết định dựa trên yêu cầu bảo mật, khả năng định tuyến theo HTTP, quyền quản lý private key, khả năng quan sát và phạm vi tin cậy giữa các mạng.

## Phân biệt termination, passthrough và re-encryption

| Mô hình | TLS kết thúc ở đâu? | Khả năng định tuyến | Điều cần quản lý |
|---|---|---|---|
| TLS termination | Load balancer, Ingress hoặc Gateway | Thành phần kết thúc TLS có thể đọc HTTP và định tuyến theo hostname, path hoặc header. | Chứng thư và private key tại điểm kết thúc; bảo vệ chặng từ điểm đó đến backend. |
| TLS passthrough | Ứng dụng hoặc proxy phía sau | Thành phần trung gian không giải mã HTTP; thường chỉ có thể định tuyến theo thông tin TLS như SNI nếu hỗ trợ. | Chứng thư và private key tại backend; cơ chế chuyển tiếp TCP/TLS. |
| TLS re-encryption | TLS đầu tiên kết thúc ở proxy; proxy thiết lập TLS thứ hai đến backend | Proxy có thể định tuyến HTTP sau khi giải mã, rồi mã hóa lại khi gửi upstream. | Chứng thư phía client, CA tin cậy của backend, hostname xác minh và chính sách TLS cho cả hai chặng. |

### TLS termination tại Ingress hoặc Gateway

Với mô hình phổ biến, client kết nối HTTPS đến Ingress hoặc Gateway. Thành phần này trình bày chứng thư cho hostname được yêu cầu, hoàn tất bắt tay TLS rồi xử lý HTTP. Sau đó, nó chuyển request đến Service và Pod backend.

Ưu điểm là có thể quản lý chứng thư tập trung, áp dụng chính sách TLS ở một điểm và định tuyến HTTP theo host/path. Backend có thể dùng HTTP trong mạng nội bộ nếu mô hình đe dọa và ranh giới mạng cho phép. Tuy nhiên, lưu lượng sau điểm termination không còn được TLS bảo vệ; cần cân nhắc mã hóa nội bộ nếu mạng giữa gateway và workload không nằm trong cùng ranh giới tin cậy.

### TLS passthrough

Với passthrough, proxy chuyển tiếp phiên TLS đến backend mà không giải mã nội dung. Ứng dụng phía sau tự trình bày chứng thư và kết thúc TLS. Cách này hữu ích khi ứng dụng cần tự quản lý TLS, cần mTLS đầu cuối hoặc giao thức không thể xử lý ở lớp HTTP của proxy.

Đổi lại, proxy không thể đọc HTTP để định tuyến theo path hoặc header. Một số controller có thể dùng SNI trong ClientHello để chọn backend, nhưng khả năng này phụ thuộc sản phẩm và cấu hình. Ingress API tiêu chuẩn không định nghĩa một trường passthrough dùng chung cho mọi controller; các annotation hoặc cờ bật passthrough thường là tính năng riêng của implementation.

Gateway API có mô hình listener TLS với chế độ `Passthrough` và tài nguyên route TLS phù hợp trong các phiên bản/implementation hỗ trợ. Cần xác minh mức hỗ trợ của Gateway controller trước khi dùng trong production.

### TLS re-encryption đến backend

Re-encryption thường dùng khi gateway cần đọc HTTP để định tuyến nhưng tổ chức vẫn yêu cầu mã hóa trên đường truyền đến backend. Gateway kết thúc kết nối TLS từ client, xử lý request, rồi tạo một kết nối TLS mới đến Service hoặc Pod.

Kết nối thứ hai cần được xác minh đúng cách. Gateway phải tin cậy CA đã ký chứng thư backend và kiểm tra hostname/SAN của chứng thư. Chỉ bật mã hóa mà bỏ qua xác minh chứng thư sẽ không bảo đảm gateway đang kết nối đúng máy chủ. Việc gateway trình bày client certificate cho backend là một bước bổ sung; khi cả hai bên xác minh chứng thư của nhau, mô hình đó là mutual TLS (mTLS).

## Chứng thư TLS và chuỗi tin cậy

Chứng thư máy chủ (*server certificate*) liên kết danh tính máy chủ với public key. Client xác minh chứng thư dựa trên hostname, thời hạn, mục đích sử dụng và chuỗi chữ ký dẫn đến một CA mà client tin cậy.

Một chuỗi chứng thư thông thường gồm:

1. **Leaf/server certificate:** chứng thư dành cho hostname của ứng dụng, chứa public key của máy chủ và các Subject Alternative Name (SAN).
2. **Intermediate CA certificate:** một hoặc nhiều CA trung gian ký chứng thư leaf hoặc ký CA trung gian khác.
3. **Root CA certificate:** CA gốc được cài trong trust store của client hoặc hệ thống xác minh.

```mermaid
flowchart TD
    A[Client kết nối tới api.example.com] --> B[Nhận leaf certificate từ gateway]
    B --> C[Kiểm tra SAN và thời hạn]
    C --> D[Xây dựng chuỗi chữ ký qua intermediate CA]
    D --> E{Có nối tới CA được tin cậy?}
    E -->|Có| F[Hoàn tất xác minh chứng thư]
    E -->|Không| G[Handshake thất bại hoặc bị client từ chối]
```

Server thường gửi leaf certificate trước, tiếp theo là các intermediate certificate cần thiết để client xây dựng chuỗi. Root CA thường đã có trong trust store của client và thường không cần gửi trong chuỗi server. Việc gửi thiếu intermediate có thể khiến một số client không xác minh được chứng thư dù leaf certificate còn hạn.

Hostname phải khớp với một SAN phù hợp trong chứng thư. Ví dụ, chứng thư cho `api.example.com` không tự động hợp lệ cho `admin.example.com`. Wildcard như `*.example.com` thường chỉ khớp một nhãn con ở cấp đó, ví dụ `api.example.com`, và không khớp `v1.api.example.com`.

Common Name (CN) không nên được dùng làm căn cứ duy nhất để xác minh hostname; client hiện đại dựa vào SAN. Cần bảo đảm chứng thư có `serverAuth` phù hợp, chưa hết hạn, không bị thu hồi theo chính sách kiểm tra của client và không dùng thuật toán/chữ ký đã bị loại bỏ.

## Lưu chứng thư và private key trong Kubernetes Secret

Kubernetes thường lưu chứng thư và private key cho Ingress trong Secret có type `kubernetes.io/tls`. Secret này cần hai key dữ liệu chuẩn:

- `tls.crt`: chứng thư máy chủ và chuỗi intermediate cần gửi cho client, theo định dạng PEM.
- `tls.key`: private key tương ứng với public key trong chứng thư, theo định dạng PEM.

Tạo Secret từ file certificate chain và private key:

```bash
kubectl create secret tls api-example-tls \
  --namespace production \
  --cert=fullchain.pem \
  --key=privkey.pem
```

`fullchain.pem` thường chứa leaf certificate trước rồi đến intermediate certificate. Private key phải khớp với leaf certificate. Không đưa private key vào Git, image container, log CI/CD hoặc lệnh được lưu trong tài liệu công khai.

Secret được tham chiếu bởi Ingress phải ở cùng namespace với Ingress. Một Secret tên `api-example-tls` trong namespace `default` không thể được Ingress ở namespace `production` tham chiếu như thể chúng là cùng một object.

Ví dụ Ingress dùng Secret để kết thúc TLS:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: api
  namespace: production
spec:
  ingressClassName: public
  tls:
    - hosts:
        - api.example.com
      secretName: api-example-tls
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: api
                port:
                  number: 8080
```

Trong ví dụ, Ingress controller cần hỗ trợ Ingress class `public`. Trường `tls.hosts` khai báo hostname dùng chứng thư trong Secret; rule `host` xác định hostname dùng để định tuyến HTTP sau khi TLS được giải mã. Chứng thư trong Secret phải hợp lệ cho `api.example.com`.

Ingress API mô tả cấu hình mong muốn; hành vi TLS thực tế còn phụ thuộc Ingress controller. Cần đọc tài liệu controller về cách chọn chứng thư, chứng thư mặc định, giao thức TLS, cipher suite, reload Secret và xử lý kết nối đến backend.

## Dùng Gateway API để khai báo listener HTTPS

Gateway API mô hình hóa điểm vào mạng bằng Gateway và listener. Với listener HTTPS ở chế độ terminate, Gateway tham chiếu Secret chứa certificate và private key. Ví dụ minh họa:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: public-gateway
  namespace: production
spec:
  gatewayClassName: example-gateway
  listeners:
    - name: https
      hostname: api.example.com
      port: 443
      protocol: HTTPS
      tls:
        mode: Terminate
        certificateRefs:
          - kind: Secret
            name: api-example-tls
      allowedRoutes:
        namespaces:
          from: Same
```

`gatewayClassName` phải trỏ đến GatewayClass do controller của cluster cung cấp; tên trong ví dụ là placeholder. Secret certificate được tham chiếu phải đáp ứng yêu cầu namespace và quyền tham chiếu của Gateway API implementation. Route HTTP có thể được gắn vào listener theo hostname và chính sách `allowedRoutes`.

Gateway API tách API chuẩn khỏi implementation cụ thể, nhưng mức hỗ trợ tính năng có thể khác nhau giữa controller. Hãy kiểm tra trạng thái `Accepted`, `Programmed` và các condition liên quan trên Gateway/Route sau khi áp dụng manifest.

## SNI và lựa chọn chứng thư theo hostname

Một địa chỉ IP hoặc listener có thể phục vụ nhiều hostname. Trong TLS handshake, client thường gửi **Server Name Indication (SNI)** trong ClientHello để cho biết hostname muốn truy cập. Gateway hoặc Ingress controller có thể dùng SNI để chọn chứng thư phù hợp trước khi HTTP request được giải mã.

Sau khi TLS được thiết lập, HTTP request mang thông tin Host hoặc `:authority` để proxy chọn rule định tuyến. SNI và HTTP Host thường trùng nhau, nhưng chúng thuộc hai giai đoạn khác nhau. Nếu SNI không khớp chứng thư được trình bày, client có thể từ chối kết nối ngay cả khi rule HTTP phía sau có thể định tuyến hostname đó.

Khi một listener phục vụ nhiều host, cần bảo đảm mỗi host được gắn với certificate có SAN phù hợp. Nếu không có chứng thư phù hợp, controller có thể trả về chứng thư mặc định; client xác minh hostname sẽ báo lỗi. Không nên xem việc trình duyệt vẫn hiển thị trang là bằng chứng mọi hostname đã được cấu hình đúng nếu client đang bỏ qua cảnh báo chứng thư.

## Chuỗi tin cậy từ gateway đến backend

Khi gateway chuyển HTTP đến backend, TLS kết thúc tại gateway và chặng nội bộ không còn mã hóa. Khi gateway kết nối HTTPS đến backend, gateway trở thành TLS client của backend. Nó cần một trust store chứa CA đáng tin cậy và một hostname dùng để xác minh chứng thư backend.

Chuỗi cấu hình cần xác định rõ:

- Backend trình bày chứng thư có SAN khớp với tên mà gateway dùng để xác minh.
- Chứng thư backend được ký bởi CA nằm trong trust bundle mà gateway tin cậy.
- Backend gửi đủ intermediate certificate nếu client cần để xây dựng chuỗi.
- Gateway xác minh chứng thư, thời hạn và hostname; không tắt xác minh để làm cho kết nối “chạy được”.
- Nếu dùng mTLS, gateway có client certificate/key riêng và backend được cấu hình để xác minh client certificate đó.

CA dùng để xác minh backend là dữ liệu công khai, có thể được lưu trong ConfigMap hoặc Secret tùy cơ chế của controller. Private key của client certificate phải được lưu trong Secret và bảo vệ như một credential. Cách tham chiếu CA bundle hoặc client certificate không đồng nhất giữa các Ingress/Gateway controller; cần dùng API hoặc cấu hình được implementation hỗ trợ.

Không nhầm ba loại dữ liệu sau:

| Dữ liệu | Mục đích | Có phải bí mật? |
|---|---|---|
| Server certificate và intermediate chain | Chứng minh danh tính server với client | Không; được gửi công khai trong TLS handshake. |
| Server private key | Cho phép server chứng minh quyền sở hữu public key | Có; phải bảo vệ nghiêm ngặt. |
| CA trust bundle | Giúp client xác minh chứng thư được CA ký | Không; chứa chứng thư CA công khai. |
| Client private key dùng cho mTLS | Cho phép client chứng minh danh tính với server | Có; phải bảo vệ nghiêm ngặt. |

## Quản lý vòng đời và luân chuyển chứng thư

Chứng thư có thời hạn. Nếu hết hạn, sai SAN, thiếu intermediate hoặc private key không khớp, client có thể từ chối kết nối. Quản lý TLS production cần theo dõi vòng đời chứng thư từ lúc cấp đến khi thu hồi hoặc thay thế.

Một quy trình vận hành nên có các bước:

1. **Cấp phát:** tạo yêu cầu chứng thư với SAN, thời hạn và mục đích sử dụng phù hợp; bảo vệ private key ngay từ lúc sinh.
2. **Phân phối:** đưa certificate chain và private key vào Secret đúng namespace; giới hạn quyền đọc Secret bằng RBAC.
3. **Áp dụng:** tham chiếu Secret từ Ingress/Gateway hoặc cấu hình TLS của workload.
4. **Theo dõi:** giám sát ngày hết hạn, hostname, chuỗi CA và tình trạng handshake.
5. **Gia hạn/luân chuyển:** tạo chứng thư mới, cập nhật Secret và xác nhận controller đã nạp chứng thư mới.
6. **Thu hồi:** khi private key bị lộ hoặc chứng thư không còn đáng tin cậy, thực hiện quy trình thu hồi và phân phối chứng thư thay thế.

Cert-manager là một controller phổ biến để tự động hóa cấp và gia hạn chứng thư. Một tài nguyên `Certificate` có thể yêu cầu cert-manager tạo certificate rồi lưu kết quả vào Secret:

```yaml
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
  name: api-example
  namespace: production
spec:
  secretName: api-example-tls
  dnsNames:
    - api.example.com
  issuerRef:
    name: production-issuer
    kind: ClusterIssuer
    group: cert-manager.io
```

`production-issuer` là tên minh họa; cluster phải có Issuer hoặc ClusterIssuer phù hợp và được cấu hình đúng trước khi Certificate có thể Ready. Cert-manager cập nhật Secret khi cấp/gia hạn, nhưng Ingress/Gateway controller vẫn phải hỗ trợ nhận biết Secret thay đổi và nạp chứng thư mới. Cần kiểm tra hành vi reload của controller và xác minh chứng thư đang được phục vụ từ bên ngoài sau mỗi lần luân chuyển.

Không nên chờ đến sát thời điểm hết hạn mới kiểm tra. Cần đặt cảnh báo trước hạn đủ lâu để xử lý lỗi cấp phát, DNS challenge, quyền truy cập CA hoặc sự cố controller. Với chứng thư nội bộ, cũng cần quy trình phân phối CA root/intermediate đến mọi client và backend cần tin cậy.

## Bảo vệ Secret và private key

Kubernetes Secret là cơ chế lưu trữ dữ liệu nhạy cảm trong API, nhưng Base64 trong `.data` chỉ là mã hóa biểu diễn, không phải mã hóa bảo mật. Tổ chức cần bật encryption at rest cho dữ liệu Secret trong datastore theo cấu hình cluster, giới hạn quyền `get`, `list`, `watch` bằng RBAC và tránh cấp quyền đọc Secret cho service account không cần thiết.

Các nguyên tắc nên áp dụng:

- Chỉ cấp quyền đọc Secret TLS cho controller hoặc workload thực sự cần dùng.
- Không commit private key vào Git hoặc đóng gói vào container image.
- Hạn chế quyền truy cập etcd và backup chứa Secret; mã hóa và kiểm soát quyền truy cập bản sao lưu.
- Dùng quy trình cấp phát và luân chuyển có audit; ưu tiên tích hợp secret manager hoặc CA có kiểm soát khi phù hợp.
- Không in nội dung `.data` của Secret ra terminal, log CI hoặc ticket hỗ trợ.
- Khi nghi ngờ private key bị lộ, thay key/certificate và thực hiện quy trình thu hồi tương ứng; chỉ xóa Secret cũ không làm chứng thư bị lộ mất hiệu lực.

Có thể kiểm tra metadata của Secret mà không hiển thị key:

```bash
kubectl get secret api-example-tls -n production
kubectl describe secret api-example-tls -n production
```

Để xem loại và tên các trường dữ liệu mà không in giá trị:

```bash
kubectl get secret api-example-tls -n production \
  -o go-template='{{.type}}{{"\n"}}{{range $k, $v := .data}}{{$k}}{{"\n"}}{{end}}'
```

## Phiên bản TLS và chính sách mật mã

Điểm kết thúc TLS cần cho phép các phiên bản giao thức và bộ mã hóa phù hợp với yêu cầu bảo mật của tổ chức. TLS 1.2 và TLS 1.3 là các phiên bản thường được sử dụng hiện nay; nên vô hiệu hóa SSL, TLS 1.0 và TLS 1.1 nếu không có yêu cầu tương thích đặc biệt. Cấu hình cipher suite, nhóm trao đổi khóa và thuật toán chữ ký phụ thuộc vào TLS implementation và controller.

Ingress API không định nghĩa một bộ trường chuẩn chung để cấu hình mọi chi tiết mật mã. Một số controller dùng ConfigMap hoặc annotation riêng; Gateway API có các chính sách mở rộng tùy implementation. Hãy quản lý cấu hình này tập trung, kiểm tra tương thích client và đánh giá lại khi nền tảng hoặc tiêu chuẩn bảo mật thay đổi.

## Chẩn đoán lỗi TLS

Khi client báo lỗi chứng thư hoặc handshake, cần xác định kết nối đang kết thúc tại load balancer, Ingress/Gateway hay Pod. Nếu kiểm tra nhầm điểm, kết quả có thể không phản ánh chứng thư thực sự được client nhìn thấy.

Các lệnh hữu ích:

```bash
# Xem hostname, issuer, thời hạn và SAN của file certificate
openssl x509 -in fullchain.pem -noout -subject -issuer -dates -ext subjectAltName

# Kiểm tra chứng thư được server trình bày, gửi SNI rõ ràng
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -showcerts

# Kiểm tra leaf certificate với root CA và intermediate chain
openssl verify \
  -CAfile root-ca.pem \
  -untrusted intermediate-chain.pem \
  server-cert.pem

# Kiểm tra trạng thái tài nguyên Ingress và Secret
kubectl describe ingress api -n production
kubectl get secret api-example-tls -n production
kubectl get events -n production --sort-by=.metadata.creationTimestamp
```

Trong ví dụ, `server-cert.pem` là leaf certificate, `intermediate-chain.pem` chứa các CA trung gian và `root-ca.pem` là CA gốc đã được tin cậy. Hãy dùng đúng file chain do CA cấp; không đưa private key vào các lệnh kiểm tra chứng thư.

Một số dấu hiệu và hướng kiểm tra:

| Dấu hiệu | Nguyên nhân cần kiểm tra |
|---|---|
| Hostname mismatch | SAN không chứa hostname client truy cập hoặc gateway chọn nhầm certificate theo SNI. |
| Certificate expired / not yet valid | Chứng thư hết hạn, thời gian hệ thống sai hoặc chứng thư mới chưa được nạp. |
| Unknown CA / unable to get local issuer | Client thiếu CA gốc hoặc server không gửi đủ intermediate certificate. |
| Bad certificate / key mismatch | Private key không tương ứng với certificate hoặc định dạng file sai. |
| Handshake failure | Phiên bản TLS, cipher, thuật toán chữ ký hoặc chính sách client/server không tương thích. |
| Chứng thư cũ vẫn được trình bày | Controller chưa reload Secret, listener đang dùng Secret khác hoặc TLS kết thúc ở load balancer phía trước. |
| Client báo lỗi khi gọi backend | Gateway chưa tin cậy CA backend, hostname xác minh sai hoặc backend chưa gửi đủ chain. |

Nếu TLS kết thúc ở load balancer ngoài cluster, hãy kiểm tra chứng thư và cấu hình tại load balancer trước. Nếu load balancer chuyển tiếp TLS đến Ingress/Gateway, kiểm tra cả hai chặng và xác định thành phần nào đang trình bày certificate. Không nên giả định Secret của Ingress là chứng thư mà client nhìn thấy nếu TLS đã kết thúc ở một tầng phía trước.

## Các header proxy và nhận diện giao thức gốc

Khi TLS kết thúc tại load balancer rồi request được chuyển tiếp bằng HTTP, ứng dụng phía sau có thể cần biết client ban đầu dùng HTTPS. Một số proxy gửi header như `X-Forwarded-Proto` hoặc `Forwarded` để mô tả giao thức và thông tin kết nối gốc.

Ứng dụng chỉ nên tin các header này khi request đến từ proxy đáng tin cậy đã được cấu hình để xóa hoặc ghi đè giá trị do client gửi. Nếu backend tin header tùy ý từ Internet, client có thể giả mạo giao thức gốc và làm sai logic redirect, cookie bảo mật hoặc tạo URL. Cần giới hạn đường truy cập trực tiếp đến backend và cấu hình danh sách proxy tin cậy phù hợp.

Nếu yêu cầu bảo mật đòi hỏi mã hóa cả chặng nội bộ, hãy dùng TLS hoặc mTLS từ proxy đến backend thay vì chỉ dựa vào header mô tả giao thức.

## Ghi nhớ

TLS cần một điểm kết thúc được xác định rõ, certificate có SAN phù hợp, private key được bảo vệ và chuỗi CA mà bên xác minh tin cậy. Termination cho phép proxy xử lý HTTP; passthrough giữ phiên TLS đến backend; re-encryption tạo một phiên TLS mới đến upstream và cần xác minh CA cùng hostname backend.

Trong Kubernetes, Ingress thường tham chiếu Secret `kubernetes.io/tls` cùng namespace; Gateway API có thể khai báo certificate trên HTTPS listener theo khả năng của controller. Cần quản lý SNI, intermediate chain, quyền đọc Secret, gia hạn và reload chứng thư, đồng thời kiểm tra từng chặng mạng. Khi có lỗi, xác định đúng nơi kết thúc TLS rồi kiểm tra hostname, thời hạn, chuỗi tin cậy, key pair, giao thức và trạng thái controller.
