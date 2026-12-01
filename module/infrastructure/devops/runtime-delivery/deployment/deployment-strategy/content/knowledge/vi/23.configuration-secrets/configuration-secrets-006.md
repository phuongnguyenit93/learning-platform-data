# Phối hợp cập nhật chứng chỉ, khóa ký và thông tin kết nối

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, một bản phát hành có thể cần cập nhật đồng thời chứng chỉ TLS, khóa ký token hoặc message, và thông tin kết nối đến database, broker hay dịch vụ bên ngoài. Các thành phần này có quan hệ phụ thuộc: client phải tin cậy chứng chỉ mới trước khi server chuyển sang dùng nó; verifier phải biết public key mới trước khi signer phát hành token bằng private key mới; ứng dụng phải nhận credential mới và tạo connection thành công trước khi credential cũ bị thu hồi.

Nếu cập nhật không đúng thứ tự, hệ thống có thể rơi vào trạng thái một nửa đã chuyển đổi: service mới dùng certificate mà client cũ không tin cậy, token mới không xác minh được ở một số Pod, hoặc connection pool vẫn giữ credential cũ sau khi secret đã thay đổi. Triển khai đa vùng và Rolling Update làm tình huống phức tạp hơn vì nhiều phiên bản có thể cùng hoạt động trong thời gian chuyển tiếp.

Bài học này trình bày cách lập kế hoạch rotation theo quan hệ phụ thuộc, triển khai giai đoạn overlap, chuyển signer/server/client có kiểm soát, làm mới connection pool, xác minh trên từng region và giữ phương án rollback. Nguyên tắc xuyên suốt là **mở rộng khả năng chấp nhận thông tin mới trước, chuyển bên phát hành/sử dụng sau, chỉ thu hồi thông tin cũ khi không còn consumer hợp lệ cần nó**. Ngoại lệ là tình huống khóa hoặc chứng chỉ bị xâm phạm; khi đó quy trình thu hồi khẩn cấp có thể phải ưu tiên chặn rủi ro ngay cả khi gây gián đoạn.

## 1. Vì sao phải phối hợp cập nhật?

Một ứng dụng production thường có nhiều loại thông tin cấu hình và bí mật:

| Thành phần | Bên phát hành/cung cấp | Bên tiêu thụ | Rủi ro nếu đổi không đồng bộ |
|---|---|---|---|
| TLS server certificate | CA hoặc hệ thống cấp chứng chỉ | Browser, API client, gateway, service khác | Client từ chối handshake vì chain, SAN hoặc CA không được tin cậy |
| mTLS client certificate | CA nội bộ hoặc PKI | API gateway, service mesh, server đích | Kết nối service-to-service bị từ chối |
| Signing key | Token issuer, webhook signer, event producer | API, gateway, worker, đối tác xác minh | Token/message mới bị verifier cũ từ chối |
| Encryption key | KMS hoặc secret manager | Service giải mã cookie, payload, dữ liệu lưu trữ | Dữ liệu cũ không thể giải mã hoặc dữ liệu mới bị đọc lỗi |
| Database credential | Secret manager hoặc IAM | Ứng dụng và connection pool | Connection mới thất bại sau khi credential cũ bị thu hồi |
| Broker credential | Identity provider/secret manager | Producer, consumer, connector | Một phần worker không thể publish/consume |
| Connection endpoint/config | Platform hoặc service discovery | Ứng dụng, proxy, worker | Kết nối đến sai host, port, database, tenant hoặc region |
| Trust bundle/JWKS | CA hoặc key publisher | TLS client, token verifier | Một số instance có cache/trust store cũ và xử lý không nhất quán |

Một rotation thành công cần đồng thời bảo đảm tính đúng của giá trị, thời điểm áp dụng, phiên bản cấu hình và khả năng reload của từng consumer. Chỉ cập nhật Secret object hoặc file trên disk chưa chứng minh ứng dụng đã sử dụng giá trị mới.

## 2. Lập bản đồ dependency trước khi thay đổi

Trước khi cập nhật, xác định ai tạo, ai phân phối, ai đọc và ai xác minh từng thông tin. Ví dụ với TLS:

1. CA phát hành chứng chỉ và chain.
2. Secret manager lưu private key cùng certificate.
3. Deployment mount secret vào Pod.
4. TLS server đọc file và nạp certificate vào listener.
5. Load balancer hoặc client xác minh chain, hostname và thời hạn.

Nếu TLS kết thúc ở CDN, cloud load balancer, ingress và service mesh, mỗi tầng có thể giữ certificate riêng. Cần liệt kê toàn bộ điểm termination; đổi certificate ở ingress không tự đổi certificate ở load balancer hoặc upstream mTLS.

Với signing key:

1. KMS/HSM hoặc secret manager giữ private key.
2. Issuer dùng private key để ký token/event.
3. Public key được phân phối qua JWKS hoặc trust store.
4. Verifier cache public key và kiểm tra `kid`, chữ ký, issuer, audience và thời hạn.

Với database credential:

1. Database/IAM tạo principal hoặc credential mới.
2. Secret manager lưu phiên bản mới.
3. Ứng dụng nhận config mới.
4. Connection pool mở connection mới bằng credential mới.
5. Health check và query xác minh hoạt động.
6. Credential cũ được thu hồi sau khi không còn connection hoặc consumer cần dùng.

Nên lưu dependency map cùng owner, môi trường, region, secret/config version, consumer và cách xác minh. Không đưa giá trị bí mật vào sơ đồ hoặc ticket; chỉ tham chiếu ID/version của secret.

## 3. Quy trình rotation tổng quát: Expand – Switch – Contract

Một quy trình phổ biến gồm ba giai đoạn:

### 3.1. Expand: mở rộng khả năng chấp nhận

- Phân phối CA certificate, public signing key hoặc credential mới đến các consumer cần nó.
- Cập nhật verifier để chấp nhận cả key/certificate cũ và mới trong thời gian overlap.
- Chuẩn bị cấu hình mới theo version bất biến; xác minh quyền truy cập và format.
- Kiểm thử trên staging hoặc một nhóm instance đại diện.
- Chưa thu hồi thông tin cũ và chưa chuyển tất cả producer/server sang giá trị mới.

### 3.2. Switch: chuyển bên phát hành hoặc kết nối

- Chuyển TLS server sang certificate mới sau khi client đã tin cậy CA/chain mới.
- Chuyển signer sang private key mới sau khi verifier đã nhận public key tương ứng.
- Chuyển ứng dụng sang credential/endpoint mới và xác nhận connection pool đã tạo kết nối thành công.
- Rollout theo batch/region/cohort; theo dõi handshake, token validation và connection error.
- Giữ đường tương thích cũ trong cửa sổ rollback đã xác định.

### 3.3. Contract: thu hồi và dọn giá trị cũ

- Chỉ xóa trust anchor/key/credential cũ khi hết thời hạn sử dụng hợp lệ và mọi consumer đã chuyển.
- Xác minh không còn token, certificate, connection hoặc worker cần thông tin cũ.
- Thu hồi quyền, xóa bản secret cũ theo policy và ghi nhận audit.
- Đóng rotation sau khi dashboard và kiểm tra thực tế xác nhận ổn định.

Không nên thực hiện Contract ngay sau khi một Pod mới báo Ready. Các client, region, worker chạy nền và đối tác bên ngoài có thể cập nhật chậm hơn.

```mermaid
flowchart TD
    A[Inventory dependency và owner] --> B[Phát hành secret/config version mới]
    B --> C[Distribute trust/key/credential mới đến consumer]
    C --> D[Verify consumer chấp nhận cũ và mới]
    D --> E[Canary chuyển server/signer/client sang giá trị mới]
    E --> F{Handshake, verify và connection ổn định?}
    F -->|Không| G[Hold / rollback switch nếu còn an toàn]
    F -->|Có| H[Rollout các region và consumer còn lại]
    H --> I[Theo dõi hết overlap window]
    I --> J{Còn consumer dùng giá trị cũ?}
    J -->|Có| K[Điều tra, chưa revoke]
    J -->|Không| L[Revoke và contract giá trị cũ]
```

## 4. Cập nhật chứng chỉ TLS

### 4.1. Các thành phần cần kiểm tra

Một chứng chỉ TLS không chỉ là file certificate. Cần kiểm tra:

- Certificate leaf, intermediate chain và root CA mà client tin cậy.
- SAN (Subject Alternative Name) có chứa hostname/service name thực tế.
- `NotBefore` và `NotAfter`, bao gồm clock skew giữa các máy.
- Extended Key Usage và Key Usage phù hợp vai trò server/client.
- Private key khớp với public key trong certificate.
- SNI, hostname verification và thuật toán được client/server hỗ trợ.
- Với mTLS, cả certificate phía client và trust store phía server.
- TLS termination ở CDN, load balancer, ingress, service mesh và ứng dụng.

Certificate có thể hợp lệ về chữ ký nhưng vẫn bị từ chối nếu SAN sai, chain thiếu intermediate, thời gian chưa có hiệu lực hoặc client không tin root CA.

### 4.2. Thứ tự thay CA/trust bundle và leaf certificate

Nếu chuyển sang CA mới, thông thường cần phân phối trust bundle có cả CA cũ và CA mới đến verifier trước. Sau khi mọi verifier đã tin cậy CA mới, mới cấp và triển khai leaf certificate được ký bởi CA đó.

Trình tự tham khảo:

1. Xác minh CA mới, chain và fingerprint qua kênh tin cậy.
2. Cập nhật trust bundle của client, gateway, service mesh và worker để tin cả CA cũ/mới.
3. Xác nhận từng consumer đã nạp trust bundle mới; không chỉ kiểm tra file đã mount.
4. Cấp leaf certificate mới cho một endpoint/region thử nghiệm.
5. Kiểm tra handshake, hostname, chain và mTLS từ các nhóm client đại diện.
6. Triển khai certificate mới đến các endpoint còn lại theo batch.
7. Sau overlap window và khi không còn certificate cũ đang được dùng, loại CA/certificate cũ theo policy.

Nếu chỉ thay leaf certificate nhưng giữ nguyên CA, có thể không cần thay trust bundle; vẫn cần xác minh chain, SAN, private key và hành vi reload của server/client.

### 4.3. Reload certificate không gián đoạn

Ứng dụng có thể đọc certificate lúc khởi động và giữ trong bộ nhớ. Khi file secret thay đổi, process không tự động nạp certificate mới trừ khi có cơ chế reload.

Các cách thường gặp:

- Reload cấu hình TLS qua signal hoặc admin endpoint được bảo vệ.
- Dùng thư viện theo dõi file và thay certificate context an toàn.
- Restart/rollout Pod theo batch với graceful connection draining.
- Để proxy/ingress quản lý certificate và reload theo cơ chế của nền tảng.

Khi reload, tránh đóng đột ngột các TLS connection hiện tại. Certificate mới thường áp dụng cho handshake mới; connection đã thiết lập có thể tiếp tục dùng session/TLS context cũ tùy implementation. Cần theo dõi handshake mới và connection cũ đến khi drain.

### 4.4. Kiểm tra trước và sau khi switch

Trước switch:

- Certificate còn thời hạn đủ dài cho rollout và rollback.
- SAN/hostname, chain, EKU và private key khớp.
- Consumer đã tin cậy issuer mới.
- Endpoint thử nghiệm có thể handshake từ các client/region đại diện.

Sau switch:

- Theo dõi TLS handshake failure, unknown CA, hostname mismatch, expired/not-yet-valid và mTLS rejection.
- Kiểm tra certificate fingerprint/serial/issuer đang được endpoint thực sự phục vụ.
- Xác minh mọi load balancer, ingress và service mesh đã chuyển.
- Đảm bảo không còn endpoint cũ nhận traffic ngoài dự kiến.

## 5. Cập nhật signing key và verification key

Signing key thường dùng để ký JWT, webhook, artifact metadata hoặc event. Với mô hình bất đối xứng, private key chỉ ở signer; public key được phân phối cho verifier. Điều này cho phép triển khai public key mới trước khi issuer bắt đầu ký bằng private key mới.

### 5.1. Thứ tự rotation signing key

1. Tạo key pair mới trong KMS/HSM hoặc hệ thống quản lý khóa.
2. Công bố public key mới với `kid` mới qua JWKS/trust store.
3. Chờ các verifier và cache nhận public key mới; xác minh từ mọi region.
4. Kiểm thử verifier chấp nhận token ký bằng key cũ và token thử ký bằng key mới.
5. Chuyển issuer sang ký bằng private key mới, đặt `kid` tương ứng.
6. Tiếp tục giữ public key cũ để xác minh token cũ còn hiệu lực.
7. Chờ hết TTL token, refresh/rotation window, clock skew và cache propagation theo policy.
8. Loại public key cũ khỏi JWKS/trust store và thu hồi/xóa private key cũ theo quy trình.

Không xóa public key cũ ngay sau khi signer chuyển sang key mới. Token đã phát hành bằng key cũ có thể vẫn hợp lệ trong thời gian TTL; verifier cần public key cũ để xác minh chúng.

### 5.2. `kid`, JWKS cache và nhiều phiên bản verifier

Verifier thường cache JWKS. Một số instance có thể chưa refresh khi key mới được thêm. Cần xác minh:

- JWKS chứa cả key cũ và mới trong thời gian overlap.
- `kid` duy nhất, ổn định và ánh xạ đúng public key.
- Cache refresh/TTL đủ ngắn cho rotation nhưng không tạo request dồn dập.
- Khi gặp `kid` chưa biết, verifier có thể refresh JWKS theo giới hạn hợp lý rồi mới từ chối.
- Các region, gateway, worker và service đều dùng cùng issuer/audience policy.
- Không chấp nhận thuật toán yếu hoặc thuật toán lấy tùy tiện từ header token.

Không bỏ qua chữ ký, issuer, audience, expiry hoặc `nbf` để xử lý lỗi rotation. Nếu verifier chưa biết key mới, dừng mở rộng signer hoặc khôi phục phân phối public key.

### 5.3. Encryption key khác signing key

Encryption key cần khả năng giải mã dữ liệu đã mã hóa bằng key cũ. Mô hình thường là:

- Giai đoạn overlap: decrypt bằng key cũ và mới; encrypt bằng key cũ hoặc chuyển dần sang key mới theo kế hoạch.
- Giai đoạn switch: encrypt dữ liệu mới bằng key mới; vẫn giữ key cũ để decrypt dữ liệu cũ.
- Giai đoạn re-encrypt: đọc dữ liệu cũ, giải mã bằng key cũ rồi mã hóa lại bằng key mới, có checkpoint và verify.
- Giai đoạn contract: chỉ loại key cũ khi không còn ciphertext cần nó và backup/retention cũng đã được xử lý.

Nếu key cũ bị xóa trước khi dữ liệu được re-encrypt hoặc hết thời hạn lưu trữ, dữ liệu có thể mất khả năng giải mã. Với key bị nghi xâm phạm, cần cân bằng nguy cơ tiếp tục dùng key và nguy cơ mất khả năng giải mã; quyết định phải theo incident/security runbook.

## 6. Cập nhật thông tin kết nối và credential

Thông tin kết nối thường gồm endpoint, port, database/schema, username, password/token, TLS mode, CA bundle, pool size và timeout. Các giá trị này có thể được phát hành như một cấu hình có version để tránh ứng dụng nhận một phần giá trị cũ và một phần giá trị mới.

### 6.1. Rotation credential cho database

Nếu database hỗ trợ nhiều principal, tạo credential mới trong khi credential cũ vẫn còn hiệu lực:

1. Tạo user/role mới với quyền tối thiểu tương đương nhu cầu ứng dụng.
2. Lưu credential mới trong secret manager và kiểm tra quyền đọc secret.
3. Cập nhật một nhóm Pod thử nghiệm để mở connection mới bằng credential mới.
4. Kiểm tra query read/write được phép, TLS, transaction và pool health.
5. Rollout credential mới đến tất cả consumer/region.
6. Drain/recycle connection pool cũ; connection đã mở có thể vẫn xác thực bằng credential cũ cho đến khi đóng.
7. Kiểm tra không còn connection/session dùng principal cũ.
8. Thu hồi credential cũ và theo dõi authentication failure.

Nếu nền tảng chỉ cho phép một credential tại một thời điểm, cần dùng cơ chế rotation do database/IAM hỗ trợ hoặc một cửa sổ chuyển đổi có kiểm soát. Không đổi password rồi kỳ vọng connection pool hiện tại tự cập nhật; connection đã mở và connection mới có hành vi khác nhau.

### 6.2. Connection pool và kết nối dài hạn

Ứng dụng có thể giữ connection đến database hoặc broker trong nhiều giờ. Thay secret trên filesystem không làm connection hiện tại tự xác thực lại.

Cần kiểm tra:

- Pool có thể reload credential và tạo connection mới không?
- Có `maxLifetime`/connection age để loại dần connection cũ không?
- Có thể drain pool theo batch mà không làm cạn capacity không?
- Transaction đang chạy được phép hoàn tất trước khi connection đóng không?
- Retry khi auth failure có backoff và giới hạn không?
- Health check có xác minh được connection mới bằng credential mới không?

Không đóng toàn bộ pool cùng lúc trên mọi Pod nếu database không đủ capacity cho reconnect storm. Có thể rollout theo batch, giới hạn connection creation và theo dõi connection count.

### 6.3. Thay endpoint hoặc CA của database/broker

Nếu đổi hostname, port, cluster hoặc CA, cần cập nhật trust/config của client trước khi chuyển endpoint. Với broker, producer và consumer có thể giữ connection lâu dài; cần reconnect có kiểm soát, xác minh consumer group/offset/lease và tránh xử lý message trùng.

Nếu thay cả endpoint lẫn credential, đóng gói chúng trong một config revision nhất quán. Không để một Pod dùng host mới nhưng credential hoặc CA cũ nếu tổ hợp đó không hợp lệ.

## 7. Quản lý secret/config theo version và cập nhật nguyên tử

Một rủi ro thường gặp là ứng dụng quan sát file secret được cập nhật nhưng đọc các file ở những thời điểm khác nhau. Ví dụ certificate mới đã mount nhưng private key vẫn là phiên bản cũ, hoặc username mới đi cùng password cũ.

Nên quản lý một nhóm cấu hình liên quan như một revision/bundle:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-connection-config-v7
data:
  DB_HOST: db-primary.internal
  DB_PORT: "5432"
  DB_NAME: checkout
  DB_TLS_MODE: verify-full
---
apiVersion: v1
kind: Secret
metadata:
  name: checkout-db-credential-v7
type: Opaque
stringData:
  username: app_checkout_v7
  password: REPLACE_WITH_SECRET_MANAGER_REFERENCE
```

Ví dụ chỉ minh họa cấu trúc; trong production, credential nên được cấp và đồng bộ từ secret manager hoặc cơ chế identity phù hợp. Không commit password thật vào Git, ConfigMap, image hoặc log.

Deployment có thể tham chiếu revision cụ thể để rollout có thể truy vết. Khi chuyển revision, Pod mới đọc đồng bộ config/secret cùng version. Sau khi xác minh, revision cũ được giữ trong thời gian rollback theo policy; không xóa ngay.

### 7.1. Kubernetes Secret và hành vi reload

- Secret được mount dạng volume có thể được cập nhật sau một khoảng trễ; ứng dụng vẫn phải đọc lại file hoặc reload context.
- Secret dùng qua environment variable không tự thay đổi trong process đang chạy; thường cần restart/rollout Pod để nhận giá trị mới.
- Mount qua `subPath` không nhận cập nhật Secret theo cơ chế projected volume thông thường; cần hiểu rõ cách mount của workload.
- Một file thay đổi không đảm bảo ứng dụng đã dùng giá trị mới; hãy kiểm tra fingerprint/version không nhạy cảm hoặc thực hiện kết nối thử.
- Không in nội dung secret ra log để xác minh. Dùng secret version ID, certificate serial/fingerprint hoặc principal name đã chuẩn hóa.

### 7.2. Atomicity ở cấp ứng dụng

Nếu certificate và private key là một cặp, ứng dụng nên nạp cả hai vào một TLS context mới rồi thay context hiện tại một cách nguyên tử. Nếu validation thất bại, giữ context cũ và báo lỗi; không thay một nửa cấu hình đang phục vụ.

Tương tự, connection bundle cần validate host, database, TLS mode và credential trước khi tạo pool mới. Chỉ chuyển traffic sang pool mới khi kết nối thử thành công; sau đó drain pool cũ.

## 8. Phối hợp thứ tự giữa các loại thay đổi

Khi một release thay certificate, signing key và database credential cùng lúc, cần sắp xếp theo dependency thay vì đổi tất cả đồng thời.

| Thay đổi | Chuẩn bị trước | Chuyển đổi | Chỉ thu hồi giá trị cũ khi |
|---|---|---|---|
| CA/trust bundle | Phân phối CA mới đến verifier | Chuyển endpoint sang leaf certificate mới | Không còn endpoint/client hợp lệ cần CA cũ |
| TLS server certificate | Client đã trust chain mới; private key/cert pair được kiểm tra | Reload listener hoặc rollout endpoint | Handshake mới ổn định và connection cũ đã drain |
| Signing key | Public key mới đã có ở mọi verifier | Issuer ký token/event bằng key mới | Token cũ hết hạn/được thu hồi và cache verifier đã cập nhật |
| Encryption key | Consumer có thể decrypt cả key cũ/mới | Encrypt dữ liệu mới bằng key mới; re-encrypt dữ liệu cũ | Không còn ciphertext/backup cần key cũ |
| DB credential | User mới có quyền và secret đã phân phối | Pod tạo connection mới; pool chuyển dần | Không còn connection hoặc workload dùng principal cũ |
| Broker credential | Producer/consumer đã được cấp quyền mới | Reconnect và xác minh publish/consume | Không còn session/connection dùng credential cũ |
| Endpoint/CA bundle | DNS, route, firewall và trust đã sẵn sàng | Chuyển config theo revision | Không còn client cần endpoint cũ và rollback window kết thúc |

Nếu các thay đổi phụ thuộc lẫn nhau, viết thứ tự cụ thể trong runbook. Ví dụ: cập nhật trust bundle trước certificate; cập nhật public key trước signer; tạo DB principal mới trước khi đổi pool; chỉ thu hồi credential cũ sau khi connection cũ đã được drain.

## 9. Rollout nhiều phiên bản và nhiều region

Trong Rolling Update, một số Pod có thể vẫn dùng secret revision cũ trong khi Pod mới đã nhận revision mới. Điều này chỉ an toàn nếu cả hai phía tương thích trong thời gian overlap.

Trong multi-region deployment, các region có thể cập nhật secret cache, JWKS, trust bundle hoặc connection pool ở thời điểm khác nhau. Không nên switch signer/server toàn cầu chỉ vì một region đã cập nhật thành công.

Trình tự gợi ý:

1. Chọn region pilot có telemetry và rollback tốt.
2. Phân phối trust/public key/credential mới đến consumer trong region đó.
3. Xác minh mọi verifier/client của pilot đã nhận giá trị mới.
4. Switch một endpoint hoặc signer nhỏ, theo dõi handshake/auth/connection.
5. Mở rộng sang region tiếp theo theo checkpoint.
6. Chỉ switch issuer hoặc credential toàn cầu sau khi consumer cần thiết đã sẵn sàng.
7. Theo dõi các worker, batch job, disaster recovery region và đối tác ít hoạt động.
8. Thu hồi giá trị cũ sau khi toàn bộ footprint đã qua overlap window.

Đặc biệt lưu ý hệ thống DR/standby. Một region ít traffic có thể không tạo connection thường xuyên nên lỗi credential chỉ xuất hiện khi failover. Cần chủ động kiểm thử kết nối và xác minh key/certificate tại region dự phòng trước khi thu hồi thông tin cũ.

### 9.1. Phối hợp rotation với chiến lược triển khai

| Chiến lược | Cách phối hợp cập nhật | Rủi ro cần kiểm soát |
|---|---|---|
| Recreate | Chuẩn bị trust/key/credential mới và kiểm thử trước; dừng workload cũ theo cửa sổ, khởi động workload mới với một config revision hoàn chỉnh | Nếu thông tin mới sai, toàn bộ capacity có thể không kết nối được; cần xác minh trước và có đường khôi phục |
| Rolling Update | Cập nhật theo batch; Pod mới dùng revision mới trong khi Pod cũ vẫn hoạt động với revision cũ | Hai nhóm phải tương thích trong overlap; không revoke giá trị cũ khi còn Pod/worker cũ |
| Blue-Green | Cập nhật và kiểm tra config ở Green, xác minh trust/key/connection end-to-end rồi mới chuyển traffic | Blue có thể không đọc token hoặc dữ liệu do Green tạo; giữ Blue không đồng nghĩa có thể switch back an toàn |
| Canary | Thử certificate/key/credential mới trên một cohort hoặc region nhỏ, xác minh handshake/auth/pool trước khi tăng phạm vi | Metric phải tách theo version/region; không mở rộng nếu chỉ một nhóm consumer đã nhận revision mới |

Trong cả bốn chiến lược, secret/config revision và trạng thái thực tế của consumer mới là căn cứ quyết định chuyển bước. Trạng thái Pod Ready hoặc deployment rollout complete không chứng minh mọi client bên ngoài, worker chạy nền hay DR region đã nhận trust/key/credential mới.

## 10. Rollback khi rotation gặp lỗi

Rollback cấu hình/secret không phải lúc nào cũng đơn giản. Trước khi thu hồi giá trị cũ, giữ một cửa sổ overlap để có thể chuyển lại nếu lỗi xuất hiện.

| Lỗi | Hành động có thể xem xét |
|---|---|
| Client chưa trust CA mới | Giữ certificate cũ, bổ sung trust bundle và xác minh lại trước khi switch |
| Leaf certificate mới sai SAN/chain | Chuyển endpoint về certificate hợp lệ cũ nếu còn an toàn; cấp lại certificate mới |
| Một verifier chưa nhận public key mới | Dừng signer switch hoặc khôi phục phân phối JWKS; không bỏ qua signature verification |
| Token mới đã phát hành bằng key mới | Giữ public key mới để xác minh; không xóa key chỉ vì rollback issuer |
| DB pool mới không kết nối được | Giữ credential cũ nếu chưa revoke; kiểm tra quyền, host, TLS và pool trước khi retry |
| Credential cũ đã bị revoke | Cấp lại credential an toàn hoặc sửa kết nối tiến về phía trước; không giả định khôi phục secret cũ sẽ khôi phục quyền |
| Endpoint mới chỉ hoạt động ở một region | Giữ traffic ở region đã xác minh, không chuyển global route cho đến khi các vùng đạt |

Nếu key hoặc credential bị xâm phạm, không giữ giá trị cũ chỉ để rollback thuận tiện. Đây là rotation khẩn cấp: ưu tiên revoke/contain compromise, sau đó phục hồi bằng key/credential mới và chấp nhận có thể cần re-authenticate hoặc reconnect.

### 10.1. Phân biệt rollback thông thường và emergency rotation

- **Rotation theo lịch:** có thể chạy overlap; verifier/client chấp nhận cũ và mới; chuyển đổi theo batch; thu hồi sau khi xác minh.
- **Emergency rotation do compromise:** cần giới hạn ngay khả năng kẻ tấn công tiếp tục dùng secret; thời gian overlap có thể phải rút ngắn hoặc không có; cần incident commander và security owner quyết định ảnh hưởng, reissue và recovery.

Không dùng runbook rotation theo lịch cho private key đã bị lộ nếu điều đó kéo dài thời gian kẻ tấn công có thể sử dụng key. Ngược lại, không thực hiện emergency revoke chỉ vì một Pod chưa reload secret trong rotation bình thường mà chưa đánh giá phạm vi; xử lý lỗi phân phối trước khi thu hồi.

## 11. Kiểm thử và xác minh sau mỗi bước

Không chỉ kiểm tra secret manager báo version mới đã được tạo. Cần kiểm chứng end-to-end từ consumer thực tế:

### 11.1. Certificate

- Handshake thành công từ client/region đại diện.
- Hostname/SAN, chain, issuer, expiry và mTLS identity đúng.
- Endpoint thực sự phục vụ certificate serial/fingerprint mới.
- Không còn handshake failure tăng bất thường.
- TLS termination ở mọi tầng đã được cập nhật.

### 11.2. Signing/encryption key

- Token/message ký bằng key mới được mọi verifier chấp nhận.
- Token cũ vẫn xác minh trong overlap window.
- `kid`, issuer, audience, algorithm và expiry được kiểm tra đúng.
- Dữ liệu mã hóa bằng key cũ vẫn giải mã được.
- Key mới có audit log và quyền truy cập đúng; private key không bị phân phối cho verifier.

### 11.3. Connection config/credential

- Pod mới mở connection bằng credential mới.
- Query/transaction/produce/consume thử nghiệm thành công theo quyền cần thiết.
- Pool mới healthy; connection cũ được drain theo batch.
- Không có reconnect storm, auth failure hoặc connection exhaustion.
- Endpoint/CA/hostname đúng ở từng region và DR site.

## 12. Quan sát rotation

Dashboard nên theo dõi cả tiến độ phân phối và kết quả sử dụng. Không đưa secret value vào metric label hoặc log.

| Tín hiệu | Cần quan sát |
|---|---|
| Certificate expiry horizon | Số ngày còn lại đến khi certificate hết hạn theo endpoint/region |
| TLS handshake failures | Phân loại unknown CA, expired, hostname mismatch, bad certificate, protocol error |
| Certificate serial/fingerprint | Endpoint nào còn phục vụ certificate cũ hoặc mới |
| JWKS refresh status | Verifier đã nhận key mới chưa, cache age và refresh error |
| Token validation failures by `kid` | Tỷ lệ lỗi xác minh theo key ID và service/region |
| Encryption/decryption failures | Có consumer nào không đọc được ciphertext cũ/mới không |
| DB authentication failures | Connection mới có dùng credential mới thành công không |
| Connection pool age | Còn connection lâu năm sử dụng credential cũ không |
| Broker reconnect/auth failures | Producer/consumer đã chuyển credential và endpoint chưa |
| Config revision adoption | Tỷ lệ Pod/worker đang chạy đúng config/secret revision |
| Old credential usage | Có còn principal/key/certificate cũ được sử dụng không |

Theo dõi riêng theo service, version, region, environment và consumer class. Một metric toàn cầu có thể che giấu một worker chạy nền chỉ khởi động mỗi ngày hoặc một region DR chưa từng reconnect kể từ lúc rotation.

## 13. Ví dụ thực hành: cập nhật TLS certificate và database credential cho checkout API

Giả sử `checkout-api` chạy ở ba region, có bốn Pod mỗi region. Nhóm cần thay TLS certificate cho internal gateway và xoay credential database. Certificate cũ còn hiệu lực 20 ngày; credential cũ dự kiến thu hồi sau khi mọi pool chuyển đổi.

**Bước 1 — Inventory và chuẩn bị.** Xác định gateway, ingress, service mesh, API client, database endpoint, pool và worker nào sử dụng giá trị cũ. Tạo certificate mới và database principal mới; lưu vào secret manager dưới version riêng.

**Bước 2 — Mở rộng trust.** Phân phối CA mới vào trust bundle của client/gateway nếu CA thay đổi. Xác minh fingerprint/chain và handshake thử. Nếu chỉ thay leaf cert cùng CA, vẫn kiểm tra SAN, chain và private key.

**Bước 3 — Canary certificate.** Cập nhật một gateway/region pilot, reload certificate, xác minh handshake từ các client đại diện. Theo dõi unknown CA, hostname mismatch, TLS alert và connection reset.

**Bước 4 — Chuẩn bị database credential.** Cấp quyền tối thiểu cho principal mới, cập nhật secret revision và triển khai một Pod thử nghiệm. Pod phải tạo connection mới, chạy query read/write thử nghiệm và xác minh pool health.

**Bước 5 — Rollout theo batch.** Chuyển từng batch Pod trong region pilot sang config revision mới. Mỗi batch chỉ tiếp tục khi certificate fingerprint và database principal đang dùng đúng version, auth failure không tăng và latency ổn định. Sau đó lặp lại ở các region còn lại.

**Bước 6 — Drain kết nối cũ.** Chờ transaction đang chạy hoàn tất, recycle pool theo max lifetime hoặc cơ chế graceful reload. Kiểm tra connection catalog/telemetry để xác nhận không còn session dùng principal cũ.

**Bước 7 — Contract.** Khi tất cả region, worker và DR site đã chuyển, hết overlap window và không còn connection cũ, thu hồi credential cũ. Nếu CA cũ hoặc certificate cũ không còn được dùng, loại theo policy và cập nhật inventory.

**Bước 8 — Đóng rotation.** Lưu change ID, secret version ID, certificate serial/fingerprint, thời điểm switch/revoke, kết quả kiểm tra và owner. Thiết lập cảnh báo expiry cho certificate mới.

Nếu một region không mở được connection mới, giữ credential cũ ở region đó nếu chưa bị revoke, dừng mở rộng và điều tra quyền, DNS, firewall, TLS và config revision. Không thu hồi credential cũ toàn cầu chỉ vì phần lớn Pod đã chuyển thành công.

## 14. Checklist phối hợp cập nhật chứng chỉ, khóa ký và thông tin kết nối

### Trước rotation

- [ ] Có inventory các certificate, signing/encryption key, credential, endpoint và consumer.
- [ ] Xác định owner, region, environment, secret/config version và expiry.
- [ ] Phân biệt rotation theo lịch với emergency rotation do compromise.
- [ ] Có kế hoạch overlap, switch, contract và rollback.
- [ ] Có backup/restore hoặc recovery path phù hợp; không sao chép secret ra tài liệu/log.

### Trust và key

- [ ] CA/trust bundle mới được phân phối trước khi endpoint chuyển certificate.
- [ ] Certificate có SAN, chain, EKU, validity và private key khớp.
- [ ] TLS termination ở CDN/LB/ingress/mesh/app đều được inventory.
- [ ] Public signing key/JWKS được verifier nhận trước khi signer chuyển key.
- [ ] `kid` duy nhất; cache refresh và token TTL/clock skew đã tính vào overlap.
- [ ] Encryption key cũ được giữ cho đến khi ciphertext/backup cần nó đã được xử lý.

### Connection và rollout

- [ ] Credential mới có quyền tối thiểu và được thử bằng connection thật.
- [ ] Config/secret liên quan được version hóa và áp dụng như một bundle nhất quán.
- [ ] Đã xác minh hành vi reload; env var và mounted file có lifecycle khác nhau.
- [ ] Connection pool được recycle/drain theo batch; tránh reconnect storm.
- [ ] Từng region, worker, gateway và DR site đã được kiểm tra.
- [ ] Chỉ revoke credential/key/certificate cũ khi không còn consumer hợp lệ cần nó.

### Sau rotation

- [ ] Theo dõi TLS handshake, token validation, decryption và database/broker auth failures.
- [ ] Xác minh fingerprint/serial, `kid`, principal và config revision đang thực sự được sử dụng.
- [ ] Không còn connection hoặc consumer dùng thông tin cũ ngoài dự kiến.
- [ ] Audit log ghi thời điểm tạo, phân phối, switch, revoke và người chịu trách nhiệm.
- [ ] Cảnh báo expiry/rotation tiếp theo đã được cập nhật.

Phối hợp cập nhật chứng chỉ, khóa ký và thông tin kết nối là bài toán về thứ tự và thời gian, không chỉ là thay giá trị secret. Hãy phân phối khả năng tin cậy/đọc mới trước, chuyển endpoint/signer/client theo batch, xác minh consumer thực sự sử dụng revision mới và chỉ thu hồi giá trị cũ sau khi overlap window kết thúc. Khi có dấu hiệu compromise, chuyển sang quy trình emergency rotation có ưu tiên containment và đánh giá ảnh hưởng riêng.
