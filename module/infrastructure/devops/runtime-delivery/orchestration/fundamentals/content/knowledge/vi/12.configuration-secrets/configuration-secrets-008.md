# Phối hợp xoay vòng bí mật giữa ứng dụng và hệ thống bên ngoài

Trong module DEVOPS_ORCHESTRATION_FUNDAMENTALS, workload trên cluster thường cần credential để kết nối database, message broker, dịch vụ cloud, API đối tác hoặc endpoint TLS. Credential có thể là mật khẩu, API key, token, private key hay chứng thư. Các giá trị này cần được thay đổi định kỳ hoặc ngay khi có nguy cơ bị lộ. Việc xoay vòng bí mật (secret rotation) chỉ hoàn tất khi hệ thống bên ngoài chấp nhận credential mới, mọi replica ứng dụng đã chuyển sang dùng credential mới và credential cũ đã được thu hồi an toàn.

Kubernetes Secret giúp phân phối dữ liệu nhạy cảm tới Pod, nhưng bản thân Secret không tự xoay vòng credential ở hệ thống đích và cũng không tự bảo đảm ứng dụng đang dùng giá trị mới. Ứng dụng cần có cơ chế đọc lại cấu hình, tạo kết nối mới và đóng kết nối cũ. Hệ thống cấp credential cần hỗ trợ khoảng thời gian chuyển tiếp hoặc một quy trình đổi khóa có kiểm soát để tránh làm gián đoạn dịch vụ.

## 1. Secret rotation là một quy trình phối hợp

Một bí mật thường có ít nhất hai nơi cùng tham gia:

- **Hệ thống cấp hoặc xác minh credential:** database, broker, nhà cung cấp cloud, API đối tác hoặc hệ thống quản lý danh tính. Đây là nơi quyết định credential nào còn hợp lệ.
- **Ứng dụng sử dụng credential:** workload trong Kubernetes đọc credential và dùng nó để xác thực khi tạo kết nối hoặc gọi API.

Kubernetes Secret, external secret manager hoặc CSI driver là các lớp phân phối giá trị tới workload. Chúng không nhất thiết là nơi xác minh credential. Nếu chỉ thay giá trị trong Kubernetes Secret mà không cập nhật database hoặc API bên ngoài, ứng dụng sẽ dùng một credential mà hệ thống đích không chấp nhận. Nếu đổi mật khẩu ở hệ thống đích trước khi ứng dụng nhận giá trị mới, các replica còn dùng mật khẩu cũ có thể mất kết nối.

Một quy trình rotation cần trả lời bốn câu hỏi:

1. Credential mới được tạo ở đâu và khi nào hệ thống đích bắt đầu chấp nhận nó?
2. Giá trị mới được đưa tới từng replica bằng cách nào?
3. Ứng dụng nhận biết thay đổi và chuyển các kết nối đang hoạt động ra sao?
4. Khi nào có thể thu hồi credential cũ mà không làm gián đoạn replica hoặc job còn đang dùng nó?

## 2. Vòng đời credential và các trạng thái chuyển tiếp

Một chu kỳ rotation điển hình có các giai đoạn:

1. **Prepare:** tạo credential mới hoặc chứng thư mới ở hệ thống đích; nếu có thể, duy trì credential cũ trong thời gian chuyển tiếp.
2. **Distribute:** cập nhật secret manager hoặc Kubernetes Secret bằng giá trị mới.
3. **Reload:** ứng dụng đọc giá trị mới, kiểm tra định dạng và tạo kết nối mới.
4. **Verify:** xác nhận tất cả replica và worker đã xác thực thành công bằng credential mới.
5. **Drain:** chờ kết nối cũ, transaction, job hoặc session đang sử dụng credential cũ kết thúc.
6. **Revoke:** thu hồi credential cũ ở hệ thống đích.
7. **Audit:** ghi nhận phiên bản credential, thời điểm thay đổi, kết quả xác minh và người hoặc hệ thống thực hiện.

~~~~mermaid
flowchart TD
    A[Tạo credential mới ở hệ thống đích] --> B[Phân phối secret mới]
    B --> C[Ứng dụng nhận và reload]
    C --> D[Replica tạo kết nối bằng credential mới]
    D --> E{Tất cả replica đã xác minh?}
    E -->|Chưa| F[Giữ credential cũ và xử lý replica lỗi]
    F --> C
    E -->|Rồi| G[Drain kết nối và job dùng credential cũ]
    G --> H[Thu hồi credential cũ]
    H --> I[Audit và đóng rotation]
~~~~

Nếu hệ thống đích chỉ cho phép một mật khẩu tại một thời điểm, có thể cần đổi theo quy trình maintenance hoặc dùng hai principal riêng biệt để tạo khoảng chuyển tiếp. Với chứng thư, có thể cần giai đoạn trust cả CA cũ và CA mới trước khi chuyển certificate rồi mới loại CA cũ. Cách làm cụ thể phụ thuộc khả năng của hệ thống đích.

## 3. Kubernetes Secret lưu và phân phối dữ liệu nhạy cảm

Secret là tài nguyên namespaced dùng để chứa dữ liệu như password, token hoặc certificate. Pod có thể nhận Secret qua biến môi trường hoặc mount thành file. Ví dụ:

~~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-db-credential
  namespace: shop
type: Opaque
stringData:
  username: orders_app
  password: REPLACE_WITH_SECRET_FROM_APPROVED_SOURCE
~~~~

Ví dụ dùng chuỗi giữ chỗ để minh họa cấu trúc; không đưa mật khẩu thật vào manifest được commit lên Git. Trường stringData cho phép gửi chuỗi rõ tới API server, sau đó Kubernetes lưu trong trường data dưới dạng Base64. Base64 chỉ là mã hóa biểu diễn, không phải mã hóa bảo mật.

Pod có thể mount Secret thành file:

~~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: ghcr.io/example/orders-api:1.0.0
          volumeMounts:
            - name: database-credential
              mountPath: /var/run/secrets/orders-db
              readOnly: true
      volumes:
        - name: database-credential
          secret:
            secretName: orders-db-credential
            defaultMode: 0400
~~~~

Ứng dụng đọc username và password từ file được mount. Mount read-only hạn chế việc container sửa nội dung Secret qua volume. Quyền file cần phù hợp với user chạy tiến trình; cấu hình security context và group phải được kiểm tra trên image thực tế.

## 4. Cập nhật Secret không đồng nghĩa ứng dụng đã dùng giá trị mới

Hành vi cập nhật phụ thuộc cách Secret được đưa vào container:

| Cách đưa Secret vào Pod | Khi Secret thay đổi | Việc ứng dụng cần làm |
|---|---|---|
| Environment variable | Giá trị trong process hiện tại không tự đổi | Restart hoặc rollout Pod để process nhận giá trị mới |
| Secret volume thông thường | Kubelet cập nhật nội dung volume theo cơ chế đồng bộ eventual | Ứng dụng phải đọc lại file và reload cấu hình |
| Secret volume qua subPath | Không nhận cập nhật tự động như volume mount thông thường | Thay Pod hoặc đổi cách mount |
| External Secrets Operator đồng bộ thành Kubernetes Secret | Giá trị Secret được cập nhật theo chu kỳ hoặc cơ chế refresh đã cấu hình | Áp dụng hành vi cập nhật của env/volume tương ứng |
| Secrets Store CSI Driver | Việc refresh phụ thuộc driver, provider và cấu hình rotation | Ứng dụng phải đọc lại file; xác minh hỗ trợ và chu kỳ refresh |

Secret volume thông thường không bảo đảm thay đổi xuất hiện tức thời. Kubelet cần thời gian đồng bộ và cập nhật projection. Nếu ứng dụng chỉ đọc file lúc khởi động, file có thể đã đổi nhưng process vẫn tiếp tục dùng giá trị cũ trong bộ nhớ.

Với biến môi trường, giá trị được gắn vào môi trường process khi container được tạo. Cập nhật Secret object không thay đổi environment của process đang chạy. Cần tạo Pod mới, thường bằng rollout restart hoặc một cơ chế tự động hóa rollout đáng tin cậy.

Không nên dùng subPath cho Secret cần được cập nhật tại chỗ, vì file được mount qua subPath không nhận cập nhật Secret theo cơ chế projected volume thông thường. Nếu cần rotation qua file, mount cả thư mục Secret và thiết kế ứng dụng để đọc lại file.

## 5. Ứng dụng cần hỗ trợ reload an toàn

Ứng dụng cần biết khi credential thay đổi và chuyển sang sử dụng phiên bản mới mà không làm hỏng request đang chạy. Một cách phổ biến là:

1. Đọc đầy đủ bộ credential mới từ file hoặc secret provider.
2. Kiểm tra giá trị có đủ trường, đúng định dạng và còn thời hạn không.
3. Tạo một connection pool mới hoặc một client mới với credential mới.
4. Thực hiện health check hoặc một thao tác xác minh nhẹ tới hệ thống đích.
5. Chuyển request mới sang pool/client mới.
6. Ngừng cấp request mới cho pool cũ, chờ transaction và request đang chạy hoàn tất.
7. Đóng pool cũ và xóa credential cũ khỏi bộ nhớ nếu runtime cho phép.

Nếu xác minh credential mới thất bại, ứng dụng nên tiếp tục dùng pool cũ trong thời gian credential cũ còn hợp lệ, phát cảnh báo và thử lại theo backoff. Không ghi password, token hoặc private key vào log khi báo lỗi.

Với file Secret volume, ứng dụng nên mở lại file khi phát hiện thay đổi. Do projected volume có thể thay symlink tới thư mục nội bộ mới, watcher chỉ theo dõi một inode/file cụ thể có thể bỏ lỡ thay đổi. Cách triển khai cần theo dõi thư mục mount hoặc đọc lại theo chu kỳ, rồi mở lại file thay vì giữ file descriptor cũ mãi mãi. Cần kiểm thử hành vi trên runtime và filesystem thực tế.

## 6. Xoay vòng password database mà không gián đoạn dịch vụ

Giả sử ba replica API cùng kết nối PostgreSQL bằng một tài khoản ứng dụng. Nếu database chỉ có một mật khẩu và thao tác đổi mật khẩu làm mật khẩu cũ mất hiệu lực ngay, các pool connection hiện tại có thể tiếp tục hoạt động một thời gian, nhưng connection mới từ Pod cũ sẽ thất bại. Một quy trình an toàn cần tạo khoảng chuyển tiếp.

Một lựa chọn là dùng hai tài khoản có quyền tương đương trong thời gian chuyển đổi:

- Tạo principal mới với quyền tối thiểu cần cho ứng dụng.
- Cấp credential mới và xác minh có thể đăng nhập.
- Cập nhật Secret hoặc external secret provider.
- Yêu cầu các Pod reload hoặc rollout để tạo pool mới.
- Theo dõi connection theo username, xác nhận không còn replica dùng principal cũ.
- Drain connection cũ và thu hồi principal cũ.

Nếu database hoặc hệ thống đích hỗ trợ hai password đồng thời cho cùng principal, có thể dùng khả năng đó. Nếu không hỗ trợ overlap, cần một kế hoạch đổi credential theo thứ tự cụ thể, có thể yêu cầu chấp nhận khoảng downtime ngắn. Không nên giả định mọi database đều hỗ trợ hai mật khẩu còn hiệu lực cùng lúc.

## 7. Ví dụ thứ tự rotation với hai principal

Giả sử hệ thống có tài khoản cũ orders_app_v1 và tài khoản mới orders_app_v2. Quy trình triển khai có thể là:

~~~~text
Giai đoạn 1: Database
  - Tạo orders_app_v2 với quyền tối thiểu cần thiết.
  - Cấp password mới và kiểm tra kết nối.
  - Giữ orders_app_v1 hoạt động trong giai đoạn chuyển tiếp.

Giai đoạn 2: Secret provider
  - Ghi username/password của orders_app_v2 vào secret store.
  - Đồng bộ sang Kubernetes Secret hoặc mount qua CSI.

Giai đoạn 3: Ứng dụng
  - Trigger reload hoặc rollout Pod.
  - Mỗi replica tạo connection pool bằng orders_app_v2.
  - Kiểm tra lỗi xác thực, số connection và trạng thái readiness.

Giai đoạn 4: Xác minh
  - Xác nhận tất cả replica và worker đã dùng orders_app_v2.
  - Xác nhận không còn job hoặc connection mới dùng orders_app_v1.
  - Chờ các transaction đang chạy bằng principal cũ hoàn tất.

Giai đoạn 5: Thu hồi
  - Disable hoặc xóa orders_app_v1.
  - Xác minh không có client nào còn phụ thuộc credential cũ.
  - Ghi nhận kết quả rotation.
~~~~

Tài khoản mới nên có quyền tối thiểu và không dùng chung với tài khoản quản trị database. Nếu ứng dụng có nhiều thành phần hoặc worker chạy lâu, phải kiểm tra tất cả consumer, không chỉ các Pod API.

## 8. Xoay vòng API key hoặc token của dịch vụ bên ngoài

Với API bên ngoài, hệ thống cấp credential có thể hỗ trợ nhiều key cùng hoạt động trong một khoảng thời gian. Khi đó, quy trình tương tự database:

- Tạo key mới ở portal hoặc API quản trị của nhà cung cấp.
- Cập nhật secret manager và phân phối giá trị mới.
- Ứng dụng tạo client mới hoặc reload token.
- Xác minh request mới thành công và metric xác thực không tăng lỗi.
- Chờ request đang chạy và job dài dùng key cũ kết thúc.
- Thu hồi key cũ và kiểm tra audit log phía nhà cung cấp.

Token có thời hạn ngắn thường cần quy trình refresh tự động thay vì thay thủ công. Workload có thể dùng workload identity hoặc federation để lấy token tạm thời, giảm nhu cầu lưu secret dài hạn. Cơ chế này vẫn cần quản lý audience, scope, thời hạn, quyền service account và khả năng refresh khi provider tạm thời không sẵn sàng.

Không nên đặt một API key dùng chung cho mọi môi trường. Tách credential dev, staging và production giúp giới hạn phạm vi ảnh hưởng khi một môi trường bị lộ.

## 9. Xoay vòng chứng thư TLS và CA

Certificate rotation cần phối hợp cả certificate server/client và trust store. Nếu thay certificate mới do CA mới ký nhưng client chưa tin CA đó, TLS handshake sẽ thất bại. Nếu loại CA cũ quá sớm, client hoặc backend chưa được cập nhật sẽ không còn xác minh được certificate.

Một quy trình CA rotation thường có hai giai đoạn:

1. **Mở rộng trust:** cập nhật client và server để tin cả CA cũ và CA mới.
2. **Thay certificate:** phát hành và triển khai certificate mới; xác minh TLS handshake và hostname/SAN.
3. **Thu hẹp trust:** sau khi mọi certificate cũ hết hạn hoặc đã được thay, loại CA cũ khỏi trust bundle.

Private key cần được bảo vệ chặt chẽ. Không đưa private key vào image, source control hoặc log. Theo dõi thời hạn certificate, thời điểm refresh và lỗi handshake để phát hiện rotation thất bại trước khi chứng thư hết hạn.

Với Secret chứa TLS certificate, ứng dụng hoặc proxy cần reload certificate sau khi file được cập nhật. Một số server chỉ đọc certificate lúc khởi động; trường hợp đó cần rollout Pod có kiểm soát. Cần xác minh cả chiều inbound và outbound nếu ứng dụng vừa cung cấp vừa gọi dịch vụ TLS.

## 10. External secret manager và CSI

Thay vì lưu nguồn gốc bí mật trong manifest, tổ chức có thể dùng secret manager bên ngoài, ví dụ hệ thống quản lý khóa của cloud hoặc vault nội bộ. Kubernetes workload lấy credential theo một trong các mô hình:

- **External Secrets Operator:** controller đọc secret từ provider và đồng bộ thành Kubernetes Secret. Chu kỳ refresh, quyền truy cập provider và cách xử lý khi provider lỗi phụ thuộc cấu hình.
- **Secrets Store CSI Driver:** mount secret từ provider vào Pod dưới dạng volume. Khả năng tự động refresh phụ thuộc driver, provider và cấu hình rotation; không phải mọi provider đều hỗ trợ giống nhau.
- **Workload identity:** Pod dùng danh tính được liên kết với ServiceAccount hoặc workload identity để lấy token tạm thời từ provider, giảm nhu cầu lưu credential tĩnh.

Các mô hình này giải quyết việc lấy và phân phối bí mật, nhưng ứng dụng vẫn phải đọc giá trị mới và thay connection/client đang dùng. Nếu operator đồng bộ Secret theo chu kỳ 1 phút, thay đổi ở provider có thể chưa tới Pod ngay lập tức. Nếu app không reload, giá trị mới cũng chưa được sử dụng.

Khi chọn giải pháp, cần đánh giá quyền của controller/CSI provider, phạm vi namespace, audit log, cache khi provider mất kết nối, refresh interval, hành vi khi secret bị xóa và cách xử lý khi Pod khởi động trong lúc secret provider không sẵn sàng.

## 11. RBAC và bảo vệ Kubernetes Secret

Secret được lưu trong Kubernetes API. Người có quyền đọc Secret trong namespace có thể lấy được dữ liệu nhạy cảm. Vì vậy:

- Giới hạn quyền get/list/watch Secret theo namespace và ServiceAccount cần thiết.
- Không cấp quyền đọc toàn bộ Secret cho mọi developer hoặc workload.
- Tránh quyền list Secret nếu chỉ cần đọc một Secret cụ thể; list có thể làm lộ nhiều giá trị.
- Dùng encryption at rest cho dữ liệu Secret trong datastore theo cấu hình cluster.
- Bảo vệ đường truyền tới API server bằng TLS và kiểm soát quyền truy cập API.
- Không in Secret vào log, terminal capture, event, annotation hoặc output pipeline.
- Hạn chế quyền exec vào Pod và quyền debug node có thể đọc file mount.
- Dùng audit policy để theo dõi truy cập và thay đổi tài nguyên nhạy cảm.

Secret data hiển thị Base64 trong YAML không có nghĩa dữ liệu đã được mã hóa. Encryption at rest cần được cấu hình riêng cho datastore; cần quản lý encryption key và quy trình rotation key mã hóa theo chính sách nền tảng. Quyền đọc Secret qua API và quyền truy cập etcd cũng cần được kiểm soát.

## 12. Tránh lộ bí mật trong pipeline và manifest

Không commit credential thật vào Git, Dockerfile, image layer, Helm values công khai hoặc log CI. Không truyền password bằng đối số command line nếu có nguy cơ bị hiển thị trong process list hoặc log. Ưu tiên secret manager, cơ chế workload identity và đường phân phối được kiểm soát.

Một số nguyên tắc thực hành:

- Dùng placeholder trong ví dụ và manifest mẫu; inject giá trị ở runtime từ nguồn được phê duyệt.
- Tách quyền tạo Secret khỏi quyền deploy workload khi mô hình bảo mật yêu cầu.
- Giới hạn ai có thể sửa Deployment để mount Secret; quyền sửa PodSpec có thể gián tiếp cho phép đọc Secret mà Pod có thể mount.
- Không ghi giá trị secret vào annotation, label hoặc checksum dễ suy ngược khi secret có entropy thấp.
- Nếu buộc phải dùng file manifest cục bộ chứa secret, bảo vệ quyền file, không đưa vào Git và xóa theo quy trình an toàn sau khi sử dụng.
- Quét repository và artifact để phát hiện credential bị commit; nếu phát hiện, phải thu hồi credential chứ không chỉ xóa khỏi commit mới.

## 13. Phối hợp rollout khi Secret được đưa qua environment variable

Nếu ứng dụng nhận password bằng environment variable, Pod hiện tại không nhận giá trị mới khi Secret object được cập nhật. Cần tạo Pod mới. Một thao tác phổ biến là cập nhật Secret rồi chạy rollout restart Deployment:

~~~~bash
kubectl apply -f orders-db-secret.yaml
kubectl rollout restart deployment/orders-api -n shop
kubectl rollout status deployment/orders-api -n shop
~~~~

Lệnh trên chỉ minh họa quy trình. Trong môi trường production, cần bảo đảm credential mới đã được hệ thống đích chấp nhận trước khi restart; đồng thời cấu hình readiness, maxUnavailable và maxSurge phù hợp để duy trì capacity. Theo dõi log xác thực và trạng thái từng replica trong suốt rollout.

Có thể dùng checksum annotation hoặc controller chuyên dụng để kích hoạt rollout khi Secret thay đổi, nhưng phải tránh đưa giá trị bí mật trực tiếp vào annotation. Nếu dùng hash, cân nhắc rủi ro lộ thông tin khi secret có entropy thấp và chỉ lưu một dấu hiệu thay đổi không thể dùng để suy ra secret.

## 14. Xoay vòng Secret dạng file mà không restart Pod

Nếu ứng dụng đọc Secret qua volume và hỗ trợ reload, có thể không cần restart Pod. Quy trình:

1. Cập nhật Secret object hoặc nguồn external secret.
2. Chờ kubelet/CSI provider cập nhật file trong volume.
3. Ứng dụng phát hiện thay đổi hoặc đọc lại theo chu kỳ.
4. Ứng dụng xác minh credential mới và tạo client/connection pool mới.
5. Chuyển traffic sang client mới rồi drain client cũ.
6. Kiểm tra metric và log trước khi thu hồi credential cũ.

Không giả định file thay đổi ngay khi API update thành công. Cần đo thời gian đồng bộ thực tế và đặt thời gian overlap ở hệ thống đích đủ dài. Nếu provider hoặc node bị partition, Pod có thể tiếp tục thấy giá trị cũ; quy trình rotation cần có timeout, retry và cảnh báo khi replica không cập nhật.

## 15. Xử lý rotation lỗi và rollback

Rotation có thể thất bại ở nhiều bước: credential mới không được hệ thống đích chấp nhận, secret provider không đồng bộ, Pod không reload, pool mới không kết nối được hoặc một worker cũ còn chạy lâu. Không nên thu hồi credential cũ ngay khi chỉ một replica báo thành công.

Một kế hoạch rollback cần xác định:

- Credential cũ còn hiệu lực trong bao lâu?
- Có thể quay lại dùng credential cũ mà không mở rộng quyền hoặc tạo lỗ hổng không?
- Nếu credential cũ đã bị lộ, có thể rollback bằng cách nào mà không kích hoạt lại credential bị xâm phạm?
- Làm sao xác nhận từng replica, cron job, worker và tác vụ nền đã dùng credential mới?
- Ai có quyền quyết định dừng rotation hoặc thu hồi credential?

Nếu credential cũ bị lộ, không nên phục hồi nó chỉ để rollback dễ hơn. Cần xử lý sự cố theo quy trình security: thu hồi key bị lộ, cấp key mới sạch, cô lập phạm vi ảnh hưởng và chấp nhận phương án giảm chức năng hoặc maintenance nếu cần.

## 16. Quan sát rotation end-to-end

Theo dõi riêng trạng thái phân phối và trạng thái sử dụng credential:

| Tín hiệu | Cần xác minh |
|---|---|
| Secret version hiện tại | Provider và Kubernetes Secret đang ở phiên bản nào? |
| Refresh/sync timestamp | Secret được đồng bộ lần cuối khi nào? |
| Replica adoption | Bao nhiêu Pod đã reload hoặc rollout sang phiên bản mới? |
| Authentication success/failure | Hệ thống đích chấp nhận credential mới không? |
| Connection pool identity | Connection mới đang dùng principal hoặc certificate nào? |
| Old credential usage | Còn request, connection hoặc job nào dùng credential cũ không? |
| Certificate expiry/handshake error | Certificate mới được nạp và xác minh đúng không? |
| Rotation duration | Thời gian từ prepare tới revoke có nằm trong cửa sổ dự kiến không? |

Không ghi secret value hoặc token vào metric label, log hay trace. Có thể ghi version ID, key ID không nhạy cảm hoặc một định danh rotation để liên kết sự kiện. Alert nên báo khi một replica không cập nhật trong thời hạn, lỗi xác thực tăng, certificate gần hết hạn hoặc credential cũ vẫn được dùng sau deadline.

## 17. Quy trình thực hành kiểm tra một lần rotation

Các lệnh sau giúp kiểm tra trạng thái Kubernetes mà không in nội dung Secret:

~~~~bash
# Xem tên và thời điểm cập nhật Secret, không decode data
kubectl get secret orders-db-credential -n shop \
  -o custom-columns=NAME:.metadata.name,UPDATED:.metadata.resourceVersion

# Xem Pod đang chạy và thời điểm tạo
kubectl get pods -l app=orders-api -n shop -o wide

# Xem tiến trình rollout
kubectl rollout status deployment/orders-api -n shop

# Xem số lần restart và trạng thái container
kubectl get pods -l app=orders-api -n shop

# Xem sự kiện gần đây của workload
kubectl get events -n shop --sort-by=.lastTimestamp

# Kiểm tra quyền của một ServiceAccount đối với Secret
kubectl auth can-i get secret/orders-db-credential \
  --as=system:serviceaccount:shop:orders-api -n shop
~~~~

resourceVersion thay đổi khi object được cập nhật nhưng không phải một secret version ID do provider định nghĩa. Để xác minh credential mới thật sự được dùng, cần metric hoặc log an toàn từ ứng dụng và hệ thống đích; chỉ xem Secret object là chưa đủ.

Không dùng lệnh get Secret với output YAML/JSON trong terminal chia sẻ hoặc log CI nếu không cần thiết, vì output có thể chứa dữ liệu đã Base64. Không decode giá trị chỉ để xác nhận có Secret; dùng metadata và kiểm tra xác thực từ ứng dụng.

## 18. Tình huống: xoay vòng credential database cho ba replica

Một Deployment có ba Pod API và một nhóm worker dùng cùng credential để kết nối database. Nhóm vận hành cần đổi credential định kỳ mà không dừng toàn bộ dịch vụ.

Đầu tiên, DBA tạo principal mới với quyền tối thiểu và kiểm tra kết nối từ một môi trường thử nghiệm. Credential mới được ghi vào secret manager; controller đồng bộ tới Kubernetes Secret. Deployment được cấu hình mount Secret thành file và ứng dụng hỗ trợ reload. Mỗi Pod đọc file mới, tạo pool mới, thực hiện health check rồi chuyển request sang pool mới.

Trong lúc rollout/reload, credential cũ vẫn được database chấp nhận. Hệ thống theo dõi connection theo principal và xác nhận cả ba API Pod lẫn worker đã chuyển sang principal mới. Các connection cũ được drain; job dài được chờ hoặc kết thúc theo deadline. Khi không còn sử dụng principal cũ, DBA thu hồi nó và nhóm kiểm tra lỗi xác thực sau revoke.

Nếu một Pod không cập nhật do node mất kết nối với secret provider, rotation chưa hoàn tất. Credential cũ cần tiếp tục hợp lệ trong thời gian xử lý nếu nó chưa bị xâm phạm. Nhóm có thể đưa Pod lỗi về trạng thái healthy, xác nhận reload rồi mới tiếp tục revoke. Nếu lý do rotation là credential cũ bị lộ, cần ưu tiên thu hồi theo quy trình sự cố và chấp nhận phương án chuyển đổi khẩn cấp thay vì kéo dài overlap.

## 19. Checklist thiết kế secret rotation

- Nguồn cấp credential và hệ thống xác minh credential đã được xác định rõ chưa?
- Hệ thống đích có hỗ trợ overlap hai credential hoặc cần đổi principal theo trình tự nào?
- Credential được phân phối bằng Secret volume, environment variable, CSI hay workload identity?
- Cơ chế refresh có chu kỳ và thời gian hội tụ được đo chưa?
- Ứng dụng có reload và xác minh credential mới trước khi thay client/pool không?
- Kết nối cũ, transaction, stream và worker dài có được drain trước khi revoke không?
- Có thể xác định tất cả replica và consumer đã dùng credential mới không?
- Rollback có an toàn trong trường hợp credential cũ chưa bị xâm phạm không?
- RBAC, encryption at rest, audit log và quyền truy cập secret manager có được giới hạn không?
- Log, metric, trace và pipeline có tránh lộ giá trị bí mật không?
- Có cảnh báo cho replica không cập nhật, lỗi xác thực và certificate sắp hết hạn không?
- Quy trình revoke và xác minh sau rotation có chủ sở hữu rõ ràng không?

## 20. Những điểm cần nắm vững

- Secret rotation là quy trình end-to-end giữa hệ thống cấp credential, lớp phân phối, ứng dụng và hệ thống xác minh credential.
- Kubernetes Secret chỉ lưu và phân phối dữ liệu; nó không tự đổi mật khẩu ở database hoặc thu hồi API key ở nhà cung cấp.
- Secret dùng qua environment variable cần tạo Pod mới để process nhận giá trị mới; Secret volume cập nhật eventual và ứng dụng phải reload file.
- Mount qua subPath không nhận cập nhật Secret theo cơ chế projected volume thông thường.
- Ứng dụng cần tạo và xác minh connection/client mới, chuyển request, drain connection cũ rồi mới kết thúc rotation.
- Credential overlap giúp chuyển đổi không gián đoạn khi hệ thống đích hỗ trợ; nếu không, cần quy trình principal thay thế hoặc maintenance có kiểm soát.
- Xoay vòng certificate cần phối hợp trust bundle, certificate mới và thời điểm loại CA cũ.
- External secret manager, External Secrets Operator và CSI driver hỗ trợ phân phối; refresh phụ thuộc provider, driver và cấu hình.
- Base64 không phải encryption; cần RBAC least privilege, encryption at rest, audit và kiểm soát pipeline.
- Chỉ thu hồi credential cũ sau khi xác minh tất cả replica, worker, connection và job đã chuyển sang credential mới, trừ tình huống sự cố buộc phải revoke khẩn cấp.

Khi phối hợp đúng giữa ứng dụng và hệ thống bên ngoài, credential có thể được thay thế có kiểm soát, giảm thời gian tồn tại của bí mật cũ và hạn chế gián đoạn trong quá trình rollout, reconnect hoặc xử lý tác vụ đang chạy.
