# Ẩn dữ liệu nhạy cảm và kiểm soát quyền truy cập luồng sao chép

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, traffic mirroring (sao chép lưu lượng) gửi một bản sao của request production đến môi trường shadow để kiểm thử phiên bản mới mà không thay đổi response trả về người dùng. Cách này giúp quan sát hành vi của phiên bản mới trên mẫu traffic gần với thực tế. Tuy nhiên, bản sao request có thể chứa dữ liệu cá nhân, thông tin thanh toán, thông tin xác thực, token, cookie hoặc dữ liệu nghiệp vụ nội bộ.

Vì vậy, luồng mirror phải được bảo vệ như một luồng dữ liệu production. Trước khi sao chép, nhóm cần xác định dữ liệu nào thực sự cần thiết, loại bỏ hoặc biến đổi trường nhạy cảm, giới hạn ai và dịch vụ nào được nhận bản sao, mã hóa khi truyền và khi lưu, ghi nhận truy cập, đặt thời hạn lưu giữ và xóa dữ liệu đúng hạn. Môi trường shadow cũng phải được cách ly để request thử nghiệm không gửi thanh toán, email, thông báo hoặc side effect thật.

Trong bốn chiến lược của module, Recreate thay thế workload sau khi dừng phiên bản cũ; Rolling Update thay instance theo từng nhóm; Blue-Green chuyển traffic giữa hai môi trường; Canary tăng dần phần traffic đến phiên bản mới. Traffic mirroring bổ sung một cách kiểm thử phiên bản mới bằng bản sao request production, thường chạy song song với stable mà không đưa response của shadow về người dùng. Do đó, kiểm soát dữ liệu và quyền truy cập của bản sao là điều kiện để thử nghiệm các chiến lược phát hành này an toàn.

## 1. Traffic mirroring có thể sao chép những gì?

Một bản mirror có thể bao gồm toàn bộ request hoặc chỉ một phần thành phần tùy proxy và cấu hình:

- Method, URL, path, query string, header và metadata giao thức.
- Request body, JSON, form, multipart, tệp đính kèm hoặc payload nhị phân.
- Cookie, session identifier, authorization header, API key hoặc token.
- Metadata của trace, thông tin client, địa chỉ IP và thời điểm request.
- Với một số hệ thống, response hoặc metadata phản hồi cũng có thể được sao chép.

Không nên giả định rằng chỉ sao chép request thì không có dữ liệu nhạy cảm. Ví dụ, `GET /account?email=...` có thể để lộ thông tin cá nhân trong query string; header `Authorization` có thể chứa bearer token; cookie có thể cho phép chiếm phiên đăng nhập; JSON body có thể chứa số tài khoản hoặc địa chỉ. Log của proxy, trace và hàng đợi mirror cũng có thể vô tình lưu lại những giá trị này.

Trước khi bật mirror, hãy lập sơ đồ dữ liệu từ nguồn phát sinh đến tất cả điểm nhận: proxy, sanitizer, shadow service, queue, log, trace, dashboard, bản dump và hệ thống lưu trữ. Mỗi bản sao phát sinh đều là một vị trí cần kiểm soát.

## 2. Phân loại và giảm thiểu dữ liệu trước khi sao chép

### 2.1. Phân loại dữ liệu

Phân loại theo tác động nếu dữ liệu bị lộ hoặc bị sử dụng sai. Một ma trận khởi đầu có thể như sau:

| Nhóm dữ liệu | Ví dụ | Cách xử lý mặc định trước khi mirror |
|---|---|---|
| Công khai hoặc không nhạy cảm | Mã phiên bản API, loại thiết bị tổng quát, tên route | Có thể giữ nếu thực sự cần cho kiểm thử |
| Dữ liệu nghiệp vụ nội bộ | Mã đơn hàng, trạng thái xử lý, loại sản phẩm | Giảm thiểu; dùng mã giả hoặc dữ liệu tổng hợp khi có thể |
| Dữ liệu cá nhân | Họ tên, email, số điện thoại, địa chỉ, định danh người dùng | Loại bỏ, che một phần hoặc token hóa theo mục đích kiểm thử |
| Dữ liệu tài chính hoặc thanh toán | Số tài khoản, dữ liệu thẻ, thông tin giao dịch | Không mirror trường nhạy cảm; dùng fixture hoặc token thử nghiệm |
| Bí mật xác thực | Password, API key, bearer token, cookie, session secret, private key | Loại bỏ hoàn toàn; không chuyển sang shadow |
| Dữ liệu đặc biệt cần bảo vệ cao | Hồ sơ sức khỏe, dữ liệu sinh trắc học hoặc dữ liệu theo chính sách riêng | Không sao chép dữ liệu thật nếu chưa có cơ sở và biện pháp bảo vệ được phê duyệt |

Phân loại cần dựa trên schema và quy định của tổ chức. Tên trường không phải lúc nào cũng phản ánh nội dung: một trường `note`, `description`, `metadata` hoặc `custom_fields` có thể chứa dữ liệu nhạy cảm tự do.

### 2.2. Chỉ sao chép dữ liệu tối thiểu

Hãy xác định mục tiêu kiểm thử trước khi chọn payload. Nếu chỉ cần đánh giá độ trễ hoặc tính tương thích route, có thể chỉ mirror method, path đã chuẩn hóa, kích thước body, mã trạng thái và một số header không nhạy cảm. Nếu cần kiểm thử logic nghiệp vụ, hãy xác định chính xác các trường cần thiết và cách biến đổi an toàn.

Ưu tiên theo thứ tự:

1. Không mirror body nếu metadata đủ trả lời câu hỏi kiểm thử.
2. Loại bỏ toàn bộ trường không cần thiết thay vì sao chép rồi che sau.
3. Dùng dữ liệu tổng hợp hoặc fixture đã tạo sẵn nếu có thể tái tạo kịch bản.
4. Nếu cần giữ cấu trúc dữ liệu, biến đổi trường nhạy cảm trước khi bản sao rời khỏi vùng tin cậy.
5. Chỉ dùng payload nguyên bản khi có phê duyệt rõ ràng, kiểm soát truy cập tương ứng và thời hạn lưu trữ ngắn nhất cần thiết.

### 2.3. Redaction, masking và tokenization

Các kỹ thuật này có mục đích khác nhau:

| Kỹ thuật | Cách hoạt động | Khi phù hợp | Giới hạn |
|---|---|---|---|
| Redaction (loại bỏ) | Xóa trường hoặc thay bằng giá trị cố định như `[REDACTED]` | Credential, token, dữ liệu không cần cho test | Có thể làm mất quan hệ hoặc cấu trúc cần thiết cho một số test |
| Masking (che một phần) | Giữ một phần giá trị, ví dụ chỉ giữ vài ký tự cuối | Hiển thị để đối chiếu hoặc hỗ trợ debug có kiểm soát | Phần còn lại vẫn có thể nhận diện nếu kết hợp dữ liệu khác |
| Pseudonymization (giả danh) | Thay định danh thật bằng mã giả có thể liên kết giữa các request | Kiểm thử luồng nhiều bước hoặc quan hệ giữa bản ghi | Vẫn có thể là dữ liệu cá nhân nếu có khả năng liên kết lại |
| Tokenization | Thay giá trị bằng token ngẫu nhiên hoặc token theo dịch vụ, ánh xạ được giữ riêng | Giữ định dạng/quan hệ trong môi trường thử nghiệm | Hệ thống ánh xạ token phải được bảo vệ; token không tự động đồng nghĩa dữ liệu đã ẩn danh |
| Synthetic data | Tạo dữ liệu mới không lấy trực tiếp từ bản ghi người dùng thật | Kiểm thử chức năng, tải và trường hợp biên | Cần bảo đảm dữ liệu tổng hợp có đặc tính phù hợp với mục tiêu test |

Hash thông thường không phải lúc nào cũng đủ để ẩn danh. Email, số điện thoại hoặc mã có miền giá trị nhỏ có thể bị dò ngược bằng cách thử các giá trị phổ biến. Nếu cần định danh ổn định để nối các request, có thể dùng token ngẫu nhiên hoặc HMAC với khóa bí mật được bảo vệ; không đưa khóa hoặc bảng ánh xạ sang môi trường shadow. Dữ liệu giả danh vẫn cần được bảo vệ như dữ liệu nhạy cảm nếu có khả năng tái liên kết.

## 3. Thực hiện che dữ liệu đúng vị trí

Điểm quan trọng nhất là biến đổi dữ liệu trước khi bản sao đi vào vùng có quyền truy cập rộng hơn. Nếu proxy đã gửi payload nguyên bản đến shadow rồi ứng dụng mới xóa trường nhạy cảm, dữ liệu đã bị tiết lộ trong quá trình truyền và có thể đã xuất hiện trong log hoặc trace.

Một luồng an toàn có thể được thiết kế như sau:

```mermaid
flowchart LR
    C[Client] --> P[Production Proxy]
    P -->|Request gốc| S[Production Service]
    P -->|Bản sao trong vùng tin cậy| R[Mirror Filter / Sanitizer]
    R -->|Payload đã giảm thiểu| M[Mirror Gateway]
    M -->|mTLS + policy| H[Shadow Environment]
    H --> O[Metric / Test Result]
    R -.->|Loại trường nhạy cảm| X[Drop / Redact]
```

Sanitizer nên nằm tại proxy hoặc thành phần trung gian được kiểm soát trước khi dữ liệu được chuyển sang mạng, queue hoặc namespace shadow. Nếu công cụ mirroring không hỗ trợ lọc payload trước khi gửi, hãy cân nhắc chỉ mirror metadata, dùng một proxy sanitization chuyên dụng trong vùng tin cậy hoặc tạo bộ dữ liệu thử nghiệm riêng. Không nên bật mirror toàn bộ body với giả định rằng môi trường đích sẽ tự xử lý an toàn.

### 3.1. Xử lý header và query string

Tạo allowlist header cần thiết, thay vì chỉ chặn vài header đã biết. Ví dụ, có thể giữ `Content-Type`, `Accept`, `X-Request-Id` đã chuẩn hóa và một số header phục vụ định tuyến; loại bỏ mặc định:

- `Authorization`, `Proxy-Authorization`.
- `Cookie`, `Set-Cookie`.
- Header chứa API key, session token hoặc chữ ký.
- Header nội bộ chứa thông tin định danh hoặc bí mật.
- Query parameter chứa password, access token, email, số điện thoại hoặc dữ liệu định danh.

Nếu shadow cần xác thực để gọi dependency, cấp credential riêng cho shadow. Không chuyển credential production sang bản mirror.

### 3.2. Xử lý request body

Với JSON, dùng schema-aware transformation để xử lý cả trường lồng nhau, mảng, object động và tên trường khác nhau giữa phiên bản API. Ví dụ:

```json
{
  "customer": {
    "id": "user_7f3a",
    "email": "[REDACTED]",
    "phone": "[REDACTED]"
  },
  "order": {
    "id": "order_1024",
    "total": 125000,
    "currency": "VND"
  },
  "payment": {
    "card_number": "[REMOVED]",
    "access_token": "[REMOVED]"
  }
}
```

Ví dụ trên chỉ minh họa payload đã được biến đổi; mã người dùng cũng phải là mã giả không liên kết trực tiếp đến định danh thật trong môi trường shadow. Với multipart, file upload, protobuf, gRPC metadata, GraphQL variables hoặc payload nén, cần bộ lọc hiểu đúng định dạng. Nếu không giải mã hoặc kiểm tra được payload, lựa chọn an toàn là bỏ body khỏi bản sao.

### 3.3. Tránh rò rỉ qua log và trace

Redaction tại luồng mirror không tự động bảo vệ log của production proxy hoặc tracing agent. Cần cấu hình riêng để không ghi body, token, cookie và query nhạy cảm vào log. Với distributed tracing, chỉ đưa các attribute cần thiết vào span; không đặt payload hoặc credential trong baggage/header được truyền xuyên dịch vụ.

Kiểm tra cả error message, exception, dead-letter queue, debug dump, packet capture và dashboard. Một trường bị che trong request vẫn có thể xuất hiện trong exception hoặc log khi parser báo lỗi.

## 4. Kiểm soát quyền truy cập luồng mirror

### 4.1. Xác thực và phân quyền

Chỉ các workload và người dùng có nhiệm vụ rõ ràng mới được gửi, nhận hoặc xem dữ liệu mirror. Tách quyền theo hành động:

- **Publisher:** thành phần được phép tạo bản sao từ production proxy.
- **Mirror gateway:** xác thực publisher, áp dụng policy, giới hạn tốc độ và chuyển payload đã được lọc.
- **Shadow consumer:** chỉ nhận luồng mirror cần thiết cho service hoặc phiên bản được giao.
- **Observer:** xem metric và kết quả kiểm thử; không mặc định có quyền xem payload.
- **Operator:** quản lý cấu hình mirror theo quy trình phê duyệt; không mặc định có quyền đọc dữ liệu thô.
- **Security/Audit:** xem nhật ký truy cập và thay đổi chính sách.

Dùng service account riêng cho từng workload, quyền tối thiểu và credential ngắn hạn khi nền tảng hỗ trợ. Không chia sẻ một tài khoản quản trị giữa publisher, gateway và shadow consumer. Tách quyền đọc Secret khỏi quyền xem log hoặc metric; người chỉ cần quan sát kết quả không cần quyền truy cập payload.

### 4.2. Cách ly mạng và workload

Đặt shadow environment trong namespace, network segment hoặc project riêng. Mặc định từ chối traffic vào/ra, sau đó chỉ mở các luồng cần thiết:

- Cho phép publisher đã xác thực gửi đến mirror gateway.
- Cho phép mirror gateway chuyển dữ liệu đến đúng shadow service.
- Cho phép shadow gọi các dependency giả lập hoặc dependency đã được phê duyệt.
- Chặn shadow truy cập trực tiếp database production, hệ thống thanh toán, email, SMS hoặc dịch vụ bên ngoài có side effect.
- Chặn truy cập quản trị từ mạng công cộng; dùng bastion hoặc access gateway có kiểm soát nếu cần vận hành.

NetworkPolicy của Kubernetes có thể giới hạn kết nối ở mức Pod và namespace, nhưng không thay thế xác thực ở tầng ứng dụng hoặc chính sách L7. Hãy kết hợp NetworkPolicy với mTLS, authorization policy của service mesh hoặc cơ chế xác thực tương đương. Với cloud, áp dụng security group, firewall rule, private endpoint và IAM theo cùng nguyên tắc.

Ví dụ NetworkPolicy minh họa chỉ cho phép Pod có nhãn `role=mirror-gateway` gửi traffic vào workload shadow ở cổng 8080:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-mirror-gateway
  namespace: shadow
spec:
  podSelector:
    matchLabels:
      app: checkout-shadow
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              name: traffic-mirror
          podSelector:
            matchLabels:
              role: mirror-gateway
      ports:
        - protocol: TCP
          port: 8080
```

Để policy có tác dụng, cluster network plugin phải hỗ trợ NetworkPolicy và namespace/pod label phải được quản lý tin cậy. Cấu hình này chỉ là ví dụ về ingress; cần có chính sách egress riêng để giới hạn dependency mà shadow được phép gọi. NetworkPolicy không mã hóa dữ liệu và cũng không xác thực danh tính ứng dụng ở tầng HTTP.

### 4.3. Mã hóa và quản lý bí mật

- Dùng TLS cho đường truyền giữa proxy, mirror gateway và shadow; ưu tiên mTLS khi cần xác thực hai chiều giữa workload.
- Mã hóa queue, object storage, log và volume chứa dữ liệu mirror bằng cơ chế mã hóa at rest của nền tảng hoặc khóa được quản lý.
- Lưu certificate, token và khóa trong secret manager; giới hạn quyền đọc và xoay vòng định kỳ.
- Không ghi credential vào manifest, image, log hoặc biến môi trường có thể bị dump rộng rãi.
- Không mount Secret production vào shadow nếu không có yêu cầu đã được phê duyệt; ưu tiên credential riêng với quyền hạn hẹp.

## 5. Ngăn shadow tạo side effect production

Traffic mirroring thường gửi bản sao request đến môi trường thử nghiệm nhưng không chặn hoặc thay đổi request gốc. Điều này có nghĩa request shadow có thể kích hoạt logic ghi dữ liệu hoặc gọi dịch vụ ngoài nếu không được thiết kế an toàn.

Ví dụ, một request tạo đơn hàng được mirror có thể khiến shadow tạo thêm một đơn; request thanh toán có thể gọi cổng thanh toán thật; request đăng ký có thể gửi email hoặc SMS lần thứ hai. Vì vậy:

- Dùng database riêng hoặc bản dữ liệu đã ẩn danh; không cho shadow ghi vào database production.
- Mock hoặc sandbox các dependency có side effect như payment, email, SMS, webhook và hệ thống đối tác.
- Vô hiệu hóa worker, scheduler, cron job hoặc consumer có thể xử lý giao dịch thật trong shadow.
- Dùng chế độ read-only cho dependency khi mục tiêu chỉ là kiểm tra đọc hoặc hiệu năng.
- Nếu cần kiểm tra đường ghi, dùng môi trường sandbox và dữ liệu giả có thể xóa an toàn.
- Gắn nhãn request mirror để shadow không phát lại hoặc chuyển tiếp bản sao sang hệ thống production khác.

Không dựa vào một header như `X-Mirror: true` làm biện pháp bảo vệ duy nhất nếu client có thể tự đặt header đó. Cần xác thực nguồn mirror tại gateway và kiểm tra chính sách ở shadow service.

## 6. Giới hạn tốc độ, sampling và bảo vệ hệ thống

Mirror có thể gần như nhân đôi số request xử lý ở tầng hạ lưu. Nếu production đang nhận 10.000 request/giây và sao chép toàn bộ sang shadow, hệ thống phải có thêm năng lực xử lý, mạng, queue và dependency. Khi shadow quá tải, nó không được gây ảnh hưởng ngược đến production.

Các biện pháp kiểm soát:

- Sampling theo tỷ lệ hoặc theo route, tenant, loại request đã được phê duyệt.
- Rate limit và concurrency limit tại mirror gateway.
- Bỏ bản sao khi shadow chậm hoặc queue đầy; không chờ shadow rồi mới trả response production.
- Giới hạn kích thước body, thời gian xử lý và số lần retry.
- Ưu tiên route cần kiểm thử; bỏ qua health check, static asset hoặc request không có giá trị so sánh.
- Theo dõi queue lag, drop rate, timeout, CPU, memory và network bandwidth của shadow.
- Có công tắc tắt mirror độc lập với luồng request production.

Mirror là tác vụ phụ. Việc gửi bản sao phải bất đồng bộ hoặc theo cơ chế không chặn response gốc. Khi gateway mirror lỗi, production vẫn phải tiếp tục phục vụ theo thiết kế.

## 7. Audit, retention và xóa dữ liệu

Mọi truy cập vào luồng mirror cần có khả năng truy vết. Nhật ký nên ghi ai hoặc workload nào truy cập, thời điểm, service, môi trường, mục đích, loại dữ liệu, hành động và kết quả. Nhật ký không nên chứa payload nhạy cảm; nếu cần định danh bản ghi, dùng request ID hoặc token giả.

Quy định vòng đời dữ liệu trước khi bật mirror:

1. Xác định nơi bản sao được lưu: bộ nhớ, queue, disk, object storage, log hay trace.
2. Đặt thời hạn lưu tối đa theo mục tiêu kiểm thử; không giữ bản sao vô thời hạn.
3. Tự động xóa queue, object, snapshot, dump và log chứa dữ liệu mirror khi hết hạn.
4. Khi kết thúc đợt kiểm thử, thu hồi credential, certificate và quyền truy cập tạm thời.
5. Kiểm tra bản sao phụ, backup và dead-letter queue theo chính sách xóa đã áp dụng.
6. Lưu lại bằng chứng xóa hoặc trạng thái hoàn tất của job lifecycle.

Nếu dữ liệu mirror được dùng trong kiểm thử kéo dài hoặc phân tích offline, cần phê duyệt riêng mục đích, người truy cập, thời hạn và nơi lưu. Không coi môi trường non-production là vùng có thể lưu dữ liệu production tùy ý.

## 8. Ví dụ cấu hình và vận hành trên Kubernetes

Kiến trúc minh họa có ba thành phần: production proxy tạo bản sao, mirror gateway lọc dữ liệu và shadow service nhận payload đã xử lý. Namespace shadow có NetworkPolicy riêng, service account riêng và không có quyền đọc Secret production.

Ví dụ service account cho shadow workload:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: checkout-shadow
  namespace: shadow
automountServiceAccountToken: false
```

Nếu ứng dụng không cần gọi Kubernetes API, tắt tự động mount token giúp giảm credential không cần thiết. Nếu cần quyền API, tạo Role/RoleBinding chỉ cấp đúng verb và resource cần dùng; không gán `cluster-admin` cho workload shadow.

Một luồng kiểm tra trước khi bật mirror:

```bash
# Xác nhận namespace và workload shadow
kubectl get namespace shadow
kubectl get pods,services,networkpolicy -n shadow

# Kiểm tra service account được gắn cho Pod
kubectl get pod <shadow-pod> -n shadow \
  -o jsonpath='{.spec.serviceAccountName}'

# Xem NetworkPolicy đang áp dụng
kubectl describe networkpolicy allow-mirror-gateway -n shadow
```

Các lệnh chỉ đọc trạng thái; tên namespace, Pod và policy phải được thay bằng giá trị thực của môi trường. Cấu hình access control đầy đủ còn cần kiểm tra mTLS/authorization ở proxy hoặc service mesh, policy egress, secret riêng, audit và cơ chế xóa dữ liệu.

## 9. Quy trình triển khai traffic mirroring an toàn

1. **Xác định mục tiêu:** ghi rõ phiên bản cần so sánh, route cần mirror, metric cần thu thập và thời gian chạy.
2. **Lập bản đồ dữ liệu:** liệt kê header, query, body, metadata, log, trace và dependency có thể chứa thông tin nhạy cảm.
3. **Chọn cách giảm thiểu:** loại bỏ dữ liệu không cần; dùng masking, tokenization hoặc synthetic data cho trường hợp cần giữ cấu trúc.
4. **Đặt sanitizer trước vùng shadow:** xác minh bản sao đã được lọc trước khi gửi qua mạng hoặc lưu vào queue.
5. **Cấp quyền tối thiểu:** publisher, gateway, consumer, observer và operator có danh tính, quyền và credential riêng.
6. **Cách ly shadow:** giới hạn ingress/egress, không kết nối trực tiếp production database hoặc dịch vụ có side effect.
7. **Bật mã hóa và audit:** TLS/mTLS, encryption at rest, log truy cập không chứa payload nhạy cảm.
8. **Bắt đầu với sampling thấp:** đo tải shadow, queue lag, drop rate và xác nhận production latency không thay đổi.
9. **Tăng phạm vi có kiểm soát:** chỉ tăng sampling hoặc mở route sau khi kiểm tra dữ liệu và quyền truy cập.
10. **Kết thúc và dọn dẹp:** tắt mirror, xóa dữ liệu hết hạn, thu hồi credential và lưu bằng chứng audit.

## 10. Ví dụ thực hành: mirror request checkout mà không chuyển thông tin khách hàng

Giả sử nhóm muốn so sánh phiên bản `checkout:v2` với phiên bản production `v1`. Request thật có `customer.email`, `customer.phone`, `Authorization`, cookie và thông tin thanh toán. Mục tiêu là kiểm tra khả năng parse đơn hàng, tính tổng tiền và độ trễ của `v2`.

**Bước 1 — Chọn trường cần thiết.** Nhóm xác định `order.items`, `quantity`, `currency`, loại phương thức thanh toán giả lập và mã request là đủ cho phần lớn kiểm thử. Email, số điện thoại, token, cookie và số thẻ không cần thiết nên bị loại bỏ.

**Bước 2 — Biến đổi trước khi gửi bản sao.** Proxy hoặc sanitizer tạo payload shadow với mã khách hàng giả, giữ cấu trúc đơn hàng và giá trị cần so sánh. Nếu cần liên kết nhiều request của cùng một khách hàng thử nghiệm, dùng token ổn định không thể suy ra định danh gốc; bảng ánh xạ không được gửi sang shadow.

**Bước 3 — Kiểm soát đường truyền.** Publisher gửi payload đã lọc đến mirror gateway qua mTLS. Gateway chỉ chấp nhận workload publisher có danh tính hợp lệ và chỉ chuyển đến `checkout-shadow` trong namespace shadow.

**Bước 4 — Cô lập side effect.** `checkout-shadow` dùng database sandbox, payment simulator và email mock. Service account không có token Kubernetes nếu không cần API; NetworkPolicy chỉ cho phép mirror gateway và các dependency sandbox đã định.

**Bước 5 — Đo và quan sát.** Nhóm so sánh kết quả tính tổng tiền, error rate, latency và log theo request ID. Dashboard chỉ hiển thị metric đã tổng hợp; người quan sát không có quyền đọc payload thô.

**Bước 6 — Kết thúc.** Khi đủ mẫu, nhóm tắt mirror, xóa queue và dữ liệu thử nghiệm theo thời hạn, thu hồi chứng thư tạm và lưu audit record. Production tiếp tục phục vụ độc lập trong suốt quá trình.

## 11. Checklist bảo vệ luồng sao chép

### Dữ liệu

- [ ] Đã phân loại dữ liệu trong header, query, body, metadata, log và trace.
- [ ] Chỉ sao chép các trường cần thiết cho mục tiêu kiểm thử.
- [ ] Credential, cookie, token, API key và secret bị loại bỏ hoàn toàn.
- [ ] PII hoặc dữ liệu nghiệp vụ nhạy cảm được redaction, masking, tokenization hoặc thay bằng dữ liệu tổng hợp.
- [ ] Sanitizer chạy trước khi bản sao rời khỏi vùng tin cậy.
- [ ] Payload không hỗ trợ giải mã/kiểm tra được sẽ bị bỏ hoặc xử lý theo chính sách an toàn.

### Quyền truy cập và cách ly

- [ ] Publisher, mirror gateway, shadow consumer, observer và operator có danh tính riêng.
- [ ] Quyền theo nguyên tắc least privilege; người xem metric không mặc định xem được payload.
- [ ] Shadow được cách ly bằng namespace/network policy/security group và xác thực ở tầng ứng dụng.
- [ ] Dữ liệu truyền qua TLS/mTLS và lưu trữ được mã hóa.
- [ ] Shadow không truy cập production database hoặc dependency có side effect nếu không được phê duyệt.
- [ ] Audit log ghi nhận truy cập và thay đổi policy mà không lưu payload nhạy cảm.

### Vận hành và vòng đời

- [ ] Có sampling, rate limit, concurrency limit và giới hạn kích thước payload.
- [ ] Mirror không chặn response production và có công tắc tắt độc lập.
- [ ] Có dashboard theo dõi queue lag, drop rate, lỗi và tài nguyên shadow.
- [ ] Có thời hạn lưu, quy trình xóa dữ liệu, thu hồi credential và kiểm tra bản sao phụ.
- [ ] Đã thử nghiệm quy trình tắt mirror và xác nhận production vẫn hoạt động bình thường.

Traffic mirroring chỉ an toàn khi bản sao được giảm thiểu dữ liệu trước khi rời vùng tin cậy, quyền truy cập được giới hạn theo vai trò và môi trường shadow không thể tạo tác động ngoài ý muốn lên production. Hãy coi request mirror, log, trace và dữ liệu lưu tạm là cùng một phạm vi cần bảo vệ trong suốt vòng đời kiểm thử.
