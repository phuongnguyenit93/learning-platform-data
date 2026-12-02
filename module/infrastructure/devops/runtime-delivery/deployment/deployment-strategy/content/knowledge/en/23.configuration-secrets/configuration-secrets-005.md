# Luân chuyển bí mật theo giai đoạn với khoảng chấp nhận giá trị cũ và mới

> **Chương:** Cấu hình và bí mật  
> **Mô-đun:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY  
> **Phạm vi:** lập kế hoạch rotation credential không làm gián đoạn dịch vụ; tạo và phân phối giá trị mới, duy trì khoảng overlap có giới hạn để cả giá trị cũ và mới được chấp nhận, chuyển client theo từng đợt, xác minh và thu hồi giá trị cũ trên Kubernetes hoặc cloud.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao secret rotation cần một giai đoạn chấp nhận đồng thời giá trị cũ và mới.
2. Phân biệt rotation chủ động theo lịch với ứng phó khi credential bị lộ.
3. Thiết kế trình tự prepare, add, distribute, switch, observe và revoke.
4. Xác định nơi xác thực cần chấp nhận hai giá trị và nơi phát hành chỉ nên dùng giá trị mới.
5. Quản lý database credential, API key, signing key, encryption key và TLS certificate theo đúng đặc tính.
6. Cập nhật secret trên Kubernetes/cloud mà không đưa giá trị bí mật vào image, Git hoặc log.
7. Xác minh mọi Pod, worker, cron, region và client đã chuyển sang credential mới.
8. Xử lý rollback, token/connection còn hiệu lực, cache, retry và tình huống rotation thất bại.
9. Đặt điều kiện kết thúc overlap và thu hồi credential cũ có thể kiểm toán.

## 2. Vì sao cần khoảng overlap khi luân chuyển bí mật?

Secret rotation là việc thay một giá trị xác thực hoặc mã hóa bằng giá trị mới. Ví dụ: database password, API key, private signing key, encryption key hoặc TLS certificate.

Trong hệ thống đang phục vụ, nhiều thành phần có thể cùng giữ credential cũ:

- Pod đang chạy phiên bản ứng dụng cũ.
- Pod mới chưa rollout xong.
- Background worker, CronJob và consumer queue.
- Connection pool còn kết nối được xác thực bằng password cũ.
- Client bên ngoài chưa nhận được API key mới.
- JWT đã được ký bằng key cũ nhưng chưa hết hạn.
- Certificate hoặc trust bundle còn được cache.
- Region dự phòng chưa đồng bộ secret mới.
- Batch job hoặc đối tác chỉ chạy theo lịch định kỳ.

Nếu đổi credential ở phía server trước khi tất cả client chuyển đổi, request đang hoạt động có thể bị từ chối. Nếu cập nhật client trước khi server chấp nhận giá trị mới, client mới lại không kết nối được.

**Overlap window** là khoảng thời gian có giới hạn mà hệ thống xác thực chấp nhận cả credential cũ và mới. Trong khoảng này, client được chuyển dần sang dùng giá trị mới. Sau khi xác minh không còn consumer cần giá trị cũ, đội vận hành thu hồi nó.

```text
Credential cũ đang hoạt động
          |
          v
1. Tạo credential mới
          |
          v
2. Server chấp nhận cũ + mới
          |
          v
3. Phân phối giá trị mới cho client
          |
          v
4. Rollout client và chuyển traffic
          |
          v
5. Quan sát, xác minh không còn dùng giá trị cũ
          |
          v
6. Thu hồi credential cũ
          |
          v
Chỉ credential mới còn hiệu lực
```

Overlap không phải trạng thái lâu dài. Chấp nhận hai credential làm tăng số đường xác thực có hiệu lực; phải giới hạn phạm vi, thời hạn và quyền của từng giá trị. Nếu credential cũ đã bị lộ, không mặc định giữ nó trong overlap thông thường: cần quy trình emergency rotation với mức ưu tiên thu hồi cao hơn.

## 3. Xác định đúng loại bí mật trước khi rotation

Không phải mọi secret đều có cùng cách chuyển đổi. Trước khi thực hiện, xác định credential được dùng để làm gì và thành phần nào kiểm tra nó.

| Loại bí mật | Ai phát hành/dùng? | Cách overlap thường dùng |
|---|---|---|
| Database password | Ứng dụng/worker kết nối database | Tạo user/password mới; database tạm cho phép cả principal cũ và mới |
| API key | Client gửi key, API gateway/service xác thực | Server chấp nhận hai key; client lần lượt chuyển sang key mới |
| JWT signing key | Issuer ký token, verifier xác thực chữ ký | Verifier tin public key cũ và mới; issuer bắt đầu ký bằng key mới |
| Encryption key | Ứng dụng mã hóa/giải mã dữ liệu | Đọc bằng key cũ và mới; ghi mới bằng key mới; re-encrypt dữ liệu cũ theo kế hoạch |
| TLS certificate | Server chứng minh danh tính; client kiểm tra trust | Cập nhật trust bundle/CA phù hợp trước khi thay leaf certificate |
| Webhook secret | Sender ký payload, receiver xác minh chữ ký | Receiver chấp nhận chữ ký từ secret cũ và mới trong overlap; sender chuyển sang secret mới |

Một key dùng để ký và một key dùng để mã hóa có rủi ro khác nhau. Không xoay encryption key bằng cách chỉ đổi secret trong Pod nếu dữ liệu đã mã hóa bằng key cũ; ứng dụng vẫn cần giải mã được dữ liệu đó.

## 4. Quy trình rotation chuẩn theo giai đoạn

Một rotation chủ động có thể chia thành sáu giai đoạn. Mỗi giai đoạn cần điều kiện vào/ra và bằng chứng.

### Giai đoạn 0 — Lập kế hoạch và xác định phạm vi

Ghi lại:

- Secret name/identifier và hệ thống phát hành.
- Service, Pod, worker, cron, region và external client đang sử dụng.
- Mục đích và quyền của credential.
- Thời điểm hết hạn/rotation deadline.
- Cách phát hành và phân phối credential mới.
- Khả năng chấp nhận đồng thời hai giá trị.
- Thời gian rollout, cache TTL, token TTL và connection lifetime.
- Người chịu trách nhiệm, lịch thực hiện và kênh rollback.
- Điều kiện kết thúc overlap và thu hồi credential cũ.

Tìm cả consumer ít chạy. Một CronJob chạy mỗi tháng có thể vẫn giữ secret cũ trong config dù service API đã chuyển xong. Không chỉ đếm số Pod đang Ready.

### Giai đoạn 1 — Tạo giá trị mới

Tạo credential mới từ hệ thống có thẩm quyền:

- Dùng secret manager hoặc API quản lý credential của nhà cung cấp.
- Tạo giá trị đủ mạnh và đúng policy.
- Cấp quyền tối thiểu cần thiết.
- Gắn ID/version riêng để phân biệt với giá trị cũ.
- Không ghi giá trị vào terminal output, issue, chat hoặc pipeline log.
- Lưu metadata như thời điểm tạo, owner, scope và expiration.

Nếu provider hỗ trợ hai key active, tạo key thứ hai. Nếu database chỉ cho một password trên một user, cân nhắc tạo principal mới có quyền tương đương thay vì đổi password tại chỗ. Điều này tạo overlap thật sự và cho phép thu hồi riêng từng principal.

### Giai đoạn 2 — Mở khả năng chấp nhận giá trị mới

Trước khi chuyển client, cập nhật nơi xác thực để chấp nhận credential mới trong khi credential cũ vẫn hoạt động.

Ví dụ:

- API gateway thêm API key mới vào allowlist.
- Webhook receiver xác minh chữ ký theo cả hai secret.
- JWT verifier nạp public key mới nhưng vẫn giữ public key cũ.
- Database tạo user mới với quyền cần thiết.
- TLS client trust bundle thêm CA mới trước khi server chuyển certificate.

Chỉ mở đúng credential và scope cần thiết. Không biến overlap thành việc cho phép mọi key cũ vô thời hạn.

### Giai đoạn 3 — Phân phối credential mới cho client

Cập nhật secret reference/config cho từng nhóm:

- Deployment API.
- Worker và consumer.
- CronJob/Job.
- Region/cluster dự phòng.
- Batch và integration.
- External client/partner theo lịch thông báo đã thống nhất.

Có thể rollout theo ring: staging, một region/cell, một nhóm worker, sau đó toàn bộ. Đảm bảo client mới thực sự đọc secret version mới; thay đổi Secret object không có nghĩa process đã nạp lại credential.

### Giai đoạn 4 — Chuyển toàn bộ hoạt động sang giá trị mới

Trong giai đoạn overlap, mục tiêu là **chỉ phát hành hoặc sử dụng credential mới ở phía client**. Server/verifier vẫn chấp nhận cả cũ và mới để không làm gián đoạn client chưa chuyển.

Theo dõi:

- Authentication success/failure theo key ID hoặc credential version.
- Request/connection còn dùng credential cũ.
- Pod/worker đã nạp secret version mới.
- Token được ký bằng key mới.
- Certificate chain và handshake từ các client.
- Retry, queue backlog và lỗi do secret không đồng bộ.

Nếu một client vẫn dùng credential cũ, xác định owner và chuyển đổi; không vội thu hồi chỉ vì phần lớn traffic đã dùng key mới.

### Giai đoạn 5 — Xác minh và thu hồi giá trị cũ

Chỉ thu hồi khi có bằng chứng:

- Mọi workload đã dùng secret version mới.
- Không còn request/connection mới xác thực bằng giá trị cũ trong khoảng quan sát đủ dài.
- Không còn batch, cron hoặc đối tác cần credential cũ.
- Token/certificate/cache có thể còn tham chiếu key cũ đã hết hạn hoặc đã được xử lý.
- Các region đã đồng bộ.
- Smoke test và nghiệp vụ quan trọng thành công.
- Có cách phục hồi nếu thu hồi gây lỗi bất ngờ.

Sau đó disable/revoke credential cũ, kiểm tra credential cũ thực sự bị từ chối và lưu audit. Không xóa metadata/audit record cần thiết để điều tra.

## 5. Xác định độ dài Overlap Window

Overlap cần đủ dài để hoàn thành rollout và xử lý client chậm, nhưng không dài hơn mức cần thiết.

### 5.1. Các yếu tố quyết định

- Thời gian rollout toàn bộ Pod và worker.
- Thời gian cập nhật secret tới từng region.
- Thời gian process reload/restart.
- Connection pool có thể giữ connection cũ bao lâu.
- Token TTL và clock skew.
- Cache TTL của API gateway/JWKS/client.
- Lịch chạy của CronJob/batch.
- Độ trễ của đối tác bên ngoài.
- Khả năng quan sát credential usage.
- Thời gian cần để xác minh sau chuyển đổi.

Có thể ước lượng:

```text
overlap_window >=
  max(client_rollout_time,
      secret_propagation_time,
      longest_scheduled_consumer_gap,
      credential_cache_or_token_lifetime)
  + verification_margin
```

Đây là cách lập kế hoạch, không phải công thức bảo đảm an toàn. Một batch chạy mỗi tuần có thể cần được chạy thử hoặc cập nhật chủ động thay vì chờ nguyên tuần để quan sát.

### 5.2. Dùng thời gian và tín hiệu, không chỉ thời gian

Không thu hồi chỉ vì đã hết 24 giờ nếu vẫn có request sử dụng credential cũ. Ngược lại, cũng không giữ key cũ vô thời hạn chỉ vì không có metric.

Đặt cả hai điều kiện:

- **Time bound:** overlap có thời điểm kết thúc dự kiến và owner.
- **Usage evidence:** credential cũ không còn được dùng trong khoảng quan sát đủ bao phủ consumer.

Nếu không có usage telemetry, phải có inventory, xác nhận của owner và kiểm thử từng consumer. Thiếu bằng chứng thì trạng thái rotation chưa hoàn tất.

## 6. Database credential: chuyển user/password không gián đoạn

Database password là trường hợp dễ gặp trong hệ thống có nhiều Pod và connection pool.

### 6.1. Ưu tiên hai principal trong giai đoạn overlap

Nếu database hỗ trợ nhiều user, cách thường dễ kiểm soát là:

1. Giữ principal v1 đang hoạt động.
2. Tạo principal v2 với quyền tối thiểu tương đương.
3. Kiểm tra principal v2 kết nối được từ đúng network/workload identity.
4. Phân phối secret v2 cho một nhóm Pod.
5. Rollout API và worker để mở connection mới bằng v2.
6. Theo dõi connection/session còn dùng v1.
7. Chờ connection v1 đóng hoặc chủ động drain.
8. Thu hồi principal v1 sau khi không còn consumer.

Không cấp quyền rộng hơn chỉ để rotation dễ dàng. So sánh grants/roles của principal mới với quyền thực tế cần thiết.

### 6.2. Connection pool và connection cũ

Đổi secret trong secret manager không tự thay credential cho connection đã mở. Connection hiện hữu thường tiếp tục sống cho tới khi đóng; connection pool có thể mở connection mới bằng credential cũ nếu process chưa reload.

Khi rollout:

- Tạo pool mới hoặc restart process theo kế hoạch.
- Đặt connection max lifetime phù hợp.
- Theo dõi session user/role ở database.
- Drain connection cũ sau khi traffic đã chuyển.
- Không đóng tất cả connection cùng lúc nếu có thể làm gián đoạn giao dịch đang chạy.

Nếu database cho phép đổi password duy nhất trên một user, có thể mất khả năng hai password đồng thời hợp lệ. Khi đó cần cơ chế hai user, credential broker, IAM database authentication hoặc một quy trình cutover có kiểm soát phù hợp engine. Không giả định mọi database hỗ trợ hai password trên cùng account.

### 6.3. Ví dụ luồng kết nối

```text
Database:
  app_user_v1  -> quyền hiện tại
  app_user_v2  -> quyền tương đương, mới tạo

Overlap:
  API v1 / Worker v1 -----> app_user_v1
  API v2 / Worker v2 -----> app_user_v2

Sau rollout:
  API / Worker mới -------> app_user_v2
  app_user_v1 ------------> không còn session mới

Revoke:
  disable app_user_v1
  verify authentication bằng v1 bị từ chối
```

Trong giai đoạn mixed-version, v1 có thể vẫn cần principal cũ. Vì vậy cần đồng bộ application rollout với thời điểm revoke.

## 7. API key và webhook secret

API key thường được gửi theo từng request; webhook secret dùng để ký hoặc xác minh payload. Cần xác định bên nào phát hành và bên nào xác thực.

### 7.1. API key rotation

Mô hình hai key:

- API server/gateway chấp nhận key cũ và key mới.
- Client mới nhận key mới qua secret manager hoặc kênh phân phối bảo mật.
- Client chuyển sang gửi key mới.
- Server đo usage theo key ID, không log giá trị key.
- Sau khi không còn request bằng key cũ, revoke key cũ.

Phía xác thực có thể trả metadata nội bộ về key ID hoặc version để telemetry phân biệt. Không ghi raw API key vào access log hoặc metric label.

### 7.2. Webhook signing secret

Trong overlap, receiver có thể thử xác minh chữ ký bằng secret mới và cũ. Nếu signature hợp lệ với một key, xử lý theo cùng quy tắc idempotency của webhook.

- Sender chuyển sang ký bằng secret mới.
- Receiver tạm thời chấp nhận chữ ký từ cả hai.
- Payload có timestamp/nonce và replay protection.
- Có thể dùng key ID trong header nếu protocol hỗ trợ.
- Sau khi sender đã chuyển và retry window cũ hết, receiver bỏ secret cũ.

Không chấp nhận cả hai secret mãi mãi; điều đó kéo dài thời gian kẻ tấn công có thể dùng credential cũ nếu nó bị lộ.

### 7.3. External partner

Với đối tác, overlap phụ thuộc lịch cập nhật của hai bên. Cần:

1. Tạo key mới và gửi qua kênh bảo mật đã thống nhất.
2. Thỏa thuận thời điểm bật chấp nhận key mới.
3. Xác nhận đối tác đã deploy client mới.
4. Theo dõi request theo partner/key version.
5. Định nghĩa deadline và escalation nếu đối tác chưa chuyển.
6. Revoke key cũ sau khi xác nhận retry/backlog đã hoàn tất.

Không gửi secret qua email/chat thông thường nếu tổ chức đã có secret exchange mechanism. Nếu phải trao đổi thủ công, dùng kênh được phê duyệt và không đưa giá trị vào ticket/log.

## 8. JWT signing key: verifier nhận hai key, issuer ký bằng key mới

JWT signing rotation có đặc điểm quan trọng: token đã phát hành vẫn có thể còn hiệu lực sau khi issuer chuyển sang key mới.

Với chữ ký bất đối xứng:

1. Tạo key pair mới trong KMS/HSM/secret manager.
2. Phân phối public key mới tới các verifier/JWKS endpoint.
3. Giữ public key cũ để xác minh token cũ.
4. Chuyển issuer ký token mới bằng private key mới.
5. Gắn kid mới vào JWT header.
6. Theo dõi verifier đã nạp JWKS mới và token mới được chấp nhận.
7. Chờ token ký bằng key cũ hết TTL cộng clock skew/cache margin.
8. Gỡ public key cũ khỏi trust set sau khi không còn token hợp lệ dùng nó.

Không phân phối private signing key tới verifier nếu kiến trúc chỉ cần public key. Private key nên được giữ trong KMS/HSM hoặc secret manager với quyền ký tối thiểu.

### 8.1. Ví dụ trust set trong overlap

```json
{
  "keys": [
    { "kid": "signing-v1", "use": "sig", "status": "verify-only" },
    { "kid": "signing-v2", "use": "sig", "status": "active" }
  ]
}
```

Đây là biểu diễn khái niệm, không phải JWKS chuẩn đầy đủ. Trong thực tế, JWKS chứa public key parameters; trạng thái active/verify-only thường được quản lý ở issuer/config nội bộ. Verifier dùng kid để chọn public key phù hợp.

### 8.2. Thời điểm bỏ key cũ

Thời gian giữ key cũ tối thiểu cần xét:

```text
old_key_retention >=
  max_token_TTL
  + allowed_clock_skew
  + JWKS_cache_TTL
  + propagation_margin
```

Nếu token có thể được refresh hoặc session kéo dài, tính theo chính sách token thực tế. Không xóa key cũ chỉ vì issuer đã bắt đầu ký bằng key mới.

## 9. Encryption key: dual-read, new-write và re-encryption

Encryption key khác signing key. Nếu dữ liệu đã được mã hóa bằng key cũ, đổi key trong cấu hình không làm ciphertext tự chuyển sang key mới.

Một mô hình an toàn:

- Ứng dụng có thể giải mã bằng key cũ và key mới.
- Mọi dữ liệu mới được mã hóa bằng key mới.
- Mỗi ciphertext lưu key ID/version hoặc envelope metadata.
- Dữ liệu cũ được re-encrypt theo batch có checkpoint.
- Đối soát dữ liệu sau re-encryption.
- Chỉ disable/destroy key cũ khi không còn ciphertext, backup hoặc archive cần giải mã bằng nó.

### 9.1. Envelope encryption

Với envelope encryption, dữ liệu được mã hóa bằng data encryption key (DEK), còn DEK được bảo vệ bởi key-encryption key (KEK) trong KMS. Rotation KEK có thể chỉ cần re-wrap DEK; rotation DEK có thể cần giải mã và mã hóa lại dữ liệu.

Phải xác định đang xoay lớp key nào. Không nhầm rotation master/KEK với re-encryption toàn bộ payload.

### 9.2. Không xóa key giải mã cũ quá sớm

Key cũ có thể còn cần cho:

- Bản backup.
- Archive theo thời hạn lưu trữ.
- Event hoặc file chưa được re-encrypt.
- Snapshot/replica.
- Legal hold hoặc audit record.

Có thể ngừng dùng key cũ để encrypt nhưng vẫn giữ quyền decrypt hạn chế cho tới khi toàn bộ dữ liệu lưu trữ hết vòng đời. Việc destroy key có thể làm mất dữ liệu vĩnh viễn; cần approval và bằng chứng không còn dữ liệu phụ thuộc.

## 10. TLS certificate và CA trust rotation

TLS rotation có thể gồm thay leaf certificate, thay intermediate CA hoặc thay root CA. Quy trình phụ thuộc certificate nào đang được thay.

### 10.1. Thay leaf certificate cùng CA

Nếu CA không đổi:

1. Phát hành leaf certificate mới cho đúng hostname/SAN.
2. Cập nhật secret/certificate store.
3. Reload/restart listener theo cơ chế hỗ trợ.
4. Xác minh chain, expiry, hostname và handshake.
5. Giữ certificate cũ tới khi mọi endpoint đã chuyển và không còn listener dùng nó.
6. Thu hồi certificate cũ nếu policy yêu cầu.

### 10.2. Thay CA hoặc trust anchor

Nếu CA thay đổi, client có thể không tin certificate mới nếu trust bundle chưa được cập nhật.

Trình tự thường là:

1. Thêm CA mới vào trust bundle của client, vẫn giữ CA cũ.
2. Phân phối trust bundle và xác minh client tin cả hai.
3. Thay leaf certificate/server chain sang CA mới.
4. Theo dõi handshake success từ các client/region.
5. Khi mọi endpoint đã dùng chain mới và không còn certificate cũ cần thiết, bỏ CA cũ khỏi trust bundle.

Nếu thay root CA, cần kiểm tra thiết bị/client cũ, agent, partner và runtime trust store. Không chỉ kiểm tra browser mới nhất.

## 11. Triển khai secret version trên Kubernetes

Kubernetes Secret là cơ chế lưu dữ liệu nhạy cảm trong API server; bản thân resource không thay thế secret manager, encryption at rest, RBAC hoặc quy trình rotation.

### 11.1. Dùng tên/version riêng cho secret

Một cách dễ truy vết là tạo Secret object mới theo version, sau đó cập nhật Pod template:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: checkout-db-credential-v42
  namespace: production
type: Opaque
stringData:
  username: APP_USER_V2
  password: INJECTED_BY_SECRET_SYNC
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: production
spec:
  template:
    spec:
      containers:
        - name: api
          env:
            - name: DB_USERNAME
              valueFrom:
                secretKeyRef:
                  name: checkout-db-credential-v42
                  key: username
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: checkout-db-credential-v42
                  key: password
```

Đây là manifest minh họa cấu trúc, không phải nơi để commit giá trị thật. Không lưu password trong Git. Dùng External Secrets Operator, Secrets Store CSI Driver hoặc cơ chế tích hợp secret manager phù hợp để đồng bộ giá trị runtime. Tên/version phải được tạo từ quy trình bảo mật, không hardcode secret value vào manifest.

### 11.2. Environment variable và mounted volume

- Secret đưa vào environment variable thường chỉ được process nhận lúc khởi động; cập nhật Secret không tự đổi environment của process đang chạy.
- Secret mount qua volume có thể được kubelet cập nhật theo cơ chế projection, nhưng ứng dụng phải đọc lại file hoặc reload đúng cách.
- Một số cách mount/subPath không nhận cập nhật như mong đợi.
- Secret sync controller có thể có độ trễ; cần theo dõi sync status/version.
- Rollout Pod template bằng secret version/name mới là cách rõ ràng để bảo đảm process nhận giá trị mới.

Không giả định Secret object đã cập nhật nghĩa là mọi Pod đã dùng secret mới.

### 11.3. Kích hoạt rollout có kiểm soát

Có thể dùng tên Secret version trong Pod spec hoặc checksum của secret reference/config bundle để tạo Pod template mới. Không đưa raw secret vào annotation hoặc checksum log nếu điều đó làm lộ giá trị qua metadata. Tốt hơn là dùng version ID do secret manager cấp.

Trong rollout:

1. Tạo secret version mới.
2. Xác minh secret sync tới namespace/region.
3. Cập nhật Deployment/Helm values tham chiếu version mới.
4. Rolling Update theo maxSurge/maxUnavailable phù hợp.
5. Xác minh từng Pod dùng đúng version.
6. Chờ worker/cron/batch rollout.
7. Chỉ revoke secret cũ khi usage telemetry và inventory đều xác nhận.

## 12. Tương thích trong Rolling Update, Blue-Green và Canary

### 12.1. Rolling Update

Pod cũ và mới chạy đồng thời. Phía server/validator phải chấp nhận cả hai credential trong thời gian mixed-version. Pod mới dùng credential mới; Pod cũ tiếp tục hoạt động bằng credential cũ cho tới khi được drain.

Điều kiện thu hồi: không còn Pod/worker cũ, không còn connection/session dùng cũ và không có batch/cron chưa chuyển.

### 12.2. Blue-Green

Blue và Green có thể tồn tại song song. Trước cutover:

- Secret mới được tạo và phân phối cho Green.
- Server chấp nhận cả credential cũ và mới.
- Green được smoke test với credential mới.
- Blue tiếp tục chạy với credential cũ.
- Sau cutover, quan sát request/connection và chuyển Blue sang trạng thái standby hoặc tắt.
- Chỉ revoke credential cũ sau rollback window hoặc sau khi Blue không còn cần nó.

Nếu rollback về Blue vẫn là khả năng được yêu cầu, credential cũ phải còn hợp lệ trong khoảng rollback window, trừ khi có sự cố compromise buộc revoke ngay.

### 12.3. Canary

Canary có thể dùng credential mới cho một nhóm Pod/tenant trước. Server chấp nhận cả hai trong overlap. Metric phải phân biệt credential version mà không ghi raw secret.

Không kết luận chuyển đổi hoàn tất chỉ từ việc Canary thành công; các worker, region hoặc client còn lại có thể vẫn dùng cũ. Nếu một key mới có quyền rộng hơn key cũ, Canary cần kiểm tra scope/authorization trước khi mở rộng.

### 12.4. Recreate

Recreate dừng phiên bản cũ trước khi phiên bản mới hoạt động. Nếu không có overlap ở phía server, có thể tạo downtime khi client mới chưa nhận credential hoặc secret propagation chưa hoàn tất.

Chuẩn bị credential mới, kiểm tra truy cập và config trước khi dừng phiên bản cũ. Nếu không thể giữ hai credential đồng thời, cần một cutover có cửa sổ bảo trì, thứ tự rõ và khả năng khôi phục được thử nghiệm.

## 13. Quan sát và xác minh rotation

Không log raw secret. Hãy quan sát ID/version hoặc fingerprint an toàn được tạo riêng cho mục đích theo dõi, không phải giá trị có thể dùng để xác thực.

### 13.1. Tín hiệu cần theo dõi

- Authentication success/failure theo credential ID/version.
- Request/connection còn sử dụng credential cũ.
- Pod/worker/cron đang tham chiếu secret version nào.
- Secret sync status và propagation lag.
- Database session theo user/role.
- API key usage theo key ID.
- JWT kid phát hành và xác minh.
- TLS handshake, certificate serial và chain.
- Connection pool reconnect/error.
- Queue retry/DLQ và batch job thất bại.
- Region/cluster chưa nhận secret mới.

### 13.2. Metric và log

Ví dụ metric khái niệm:

```text
credential_auth_total{
  service="checkout-api",
  credential_version="v42",
  result="success"
}

credential_auth_total{
  service="checkout-api",
  credential_version="v41",
  result="success"
}

secret_sync_status{
  secret_name="checkout-db",
  version="v42",
  region="region-a"
}
```

Không đưa secret value, token, password hoặc raw key vào label. Version label nên có cardinality thấp và chỉ dùng ID không nhạy cảm.

### 13.3. Xác minh sau revoke

Sau khi revoke credential cũ:

- Thử xác thực bằng credential cũ trong môi trường kiểm thử được kiểm soát và xác nhận bị từ chối.
- Xác nhận credential mới vẫn hoạt động.
- Theo dõi authentication failure để phát hiện consumer bị bỏ sót.
- Kiểm tra không có worker/region tự fallback về secret cũ.
- Ghi thời điểm revoke và người thực hiện.
- Có quy trình phục hồi nếu một consumer hợp lệ bị ảnh hưởng; không tái kích hoạt key đã compromise chỉ để khôi phục nhanh.

## 14. Rollback khi rotation gặp lỗi

Rollback rotation không giống rollback application release. Khi rotation lỗi, phải xác định credential nào đang được chấp nhận ở server, client nào đã chuyển và secret cũ còn an toàn hay không.

### 14.1. Lỗi trước khi client chuyển

Nếu credential mới chưa được dùng:

- Giữ credential cũ hoạt động.
- Sửa nguyên nhân tạo/phân phối credential mới.
- Thu hồi credential mới nếu bị tạo sai hoặc lộ.
- Thực hiện lại giai đoạn add/validate trước khi rollout.

### 14.2. Một phần client đã chuyển

Nếu một số client dùng mới và một số còn dùng cũ:

- Giữ server chấp nhận cả hai nếu không có compromise.
- Dừng rollout client lỗi.
- Xác định lỗi nằm ở secret sync, permission, config hay network.
- Không đổi lại toàn bộ client một cách vội vàng.
- Có thể rollback Pod về version trước nếu nó vẫn dùng credential cũ và credential đó còn an toàn.
- Tiếp tục overlap cho tới khi trạng thái rõ ràng.

### 14.3. Đã revoke credential cũ nhưng client hợp lệ vẫn cần nó

Nếu credential cũ chưa bị compromise, có thể cân nhắc cấp lại một credential thay thế có scope giới hạn theo quy trình được duyệt, hoặc roll-forward client còn thiếu. Không giả định có thể khôi phục cùng secret cũ nếu provider không cho phép.

Nếu credential cũ bị compromise, không kích hoạt lại. Sửa client bị bỏ sót bằng credential mới và xử lý sự cố bảo mật.

### 14.4. Rotation key mã hóa

Nếu ứng dụng không giải mã được dữ liệu sau khi đổi key:

- Dừng job re-encryption hoặc ghi mới nếu có nguy cơ làm hỏng thêm dữ liệu.
- Giữ key cũ trong trạng thái decrypt-only nếu còn an toàn.
- Xác định key ID/version của ciphertext lỗi.
- Khôi phục key reference/quyền KMS phù hợp.
- Đối soát dữ liệu đã re-encrypt.
- Chỉ tiếp tục khi kiểm thử decrypt/reencrypt đạt.

Không xóa key cũ khi chưa chứng minh toàn bộ dữ liệu cần thiết đã chuyển hoặc hết retention.

## 15. Emergency rotation khi credential bị lộ

Rotation chủ động cho phép overlap có kế hoạch. Khi credential bị lộ, ưu tiên giảm nguy cơ bị lạm dụng. Có thể phải thu hồi nhanh hơn, thậm chí bỏ qua overlap thông thường.

### 15.1. Phân loại sự cố

- Credential có dấu hiệu lộ nhưng chưa thấy sử dụng trái phép.
- Credential đã bị sử dụng trái phép.
- Credential có quyền quản trị hoặc truy cập dữ liệu nhạy cảm.
- Private key dùng để ký token hoặc chứng thư có thể bị giả mạo.
- Key mã hóa bị lộ, làm lộ khả năng giải mã dữ liệu lưu trữ.

Mức độ ảnh hưởng quyết định việc disable ngay, hạn chế scope, rotate trước hay cô lập service.

### 15.2. Trình tự xử lý khẩn cấp

1. Tuyên bố incident và xác định secret/identity bị ảnh hưởng.
2. Hạn chế quyền hoặc chặn nguồn lạm dụng nếu có thể.
3. Tạo credential mới qua kênh tin cậy.
4. Phân phối cho workload/region quan trọng nhất.
5. Thu hồi credential cũ theo quyết định incident commander/security owner.
6. Xác minh credential cũ bị từ chối và credential mới hoạt động.
7. Kiểm tra log truy cập, dữ liệu và side effect trong thời gian phơi nhiễm.
8. Xử lý token, session, certificate hoặc ciphertext bị ảnh hưởng theo loại key.
9. Rà soát nơi secret đã xuất hiện: CI log, repo, image, backup, ticket.
10. Ghi nhận timeline, phạm vi, bằng chứng và hành động phòng ngừa tái diễn.

Trong tình huống compromise, giữ credential cũ chỉ để rollback có thể kéo dài cửa sổ tấn công. Dùng một đường phục hồi khác đã được phê duyệt; không tái kích hoạt secret bị lộ.

## 16. Runbook: rotation database credential cho checkout-api

**Bối cảnh:** checkout-api chạy ba replica và có hai worker Deployment. Tất cả đang dùng principal checkout_v1. Đội cần chuyển sang checkout_v2 mà không gián đoạn request. Database hỗ trợ nhiều principal.

### Giai đoạn A — Chuẩn bị

1. Liệt kê API, worker, CronJob, batch và region dùng checkout_v1.
2. Xác định quyền thực tế của principal hiện tại.
3. Tạo principal checkout_v2 với quyền tối thiểu tương đương.
4. Tạo secret version mới trong secret manager.
5. Kiểm tra kết nối từ staging hoặc một Pod thử nghiệm.
6. Bật metric phân biệt database principal/session.

### Giai đoạn B — Phân phối và rollout

1. Đồng bộ secret version mới tới namespace/region.
2. Cập nhật Pod template API để dùng secret mới.
3. Rolling Update API với capacity đủ.
4. Xác minh Pod mới tạo connection bằng checkout_v2.
5. Rollout worker, CronJob và batch theo thứ tự.
6. Drain connection pool cũ theo chính sách.
7. Chạy smoke test đọc/ghi an toàn và kiểm tra business flow.

### Giai đoạn C — Quan sát overlap

1. Theo dõi số session của checkout_v1 và checkout_v2.
2. Xác minh không còn connection mới bằng checkout_v1.
3. Kiểm tra lịch batch/cron đã chạy qua ít nhất một chu kỳ đại diện hoặc đã được xác nhận chuyển thủ công.
4. Xác nhận mọi region và integration đã dùng secret mới.
5. Duy trì overlap theo thời hạn đã định, có owner theo dõi.

### Giai đoạn D — Revoke và xác minh

1. Disable/revoke checkout_v1 theo quy trình database.
2. Thử kết nối bằng principal cũ trong môi trường kiểm soát và xác nhận bị từ chối.
3. Xác nhận API/worker tiếp tục hoạt động bằng checkout_v2.
4. Theo dõi auth failure, reconnect và queue backlog.
5. Lưu audit record và đóng rotation.

### Giai đoạn E — Nếu rollback cần thiết

Nếu application v2 lỗi nhưng principal cũ chưa bị compromise và vẫn trong overlap, có thể rollback application về v1. Nếu principal cũ đã revoke, phải xác minh có thể cấp lại credential thay thế an toàn hay cần roll-forward client. Không tự bật lại credential cũ đã bị lộ.

## 17. Bài thực hành: luân chuyển API key trong rollout Blue-Green

**Bối cảnh:** Một API gateway xác thực request từ checkout-api bằng key K1. Release mới chạy ở Green và cần dùng key K2. Blue vẫn đang phục vụ traffic bằng K1. Gateway hỗ trợ nhiều key active cho cùng client identity. Có thêm worker xử lý queue và một CronJob đối soát chạy mỗi ngày.

### Nhiệm vụ

1. Lập inventory tất cả consumer sử dụng K1: Blue, Green, worker, CronJob và region dự phòng.
2. Tạo K2 với scope tối thiểu tương đương K1.
3. Cấu hình gateway chấp nhận K1 và K2 trong overlap.
4. Lưu K2 vào secret manager và đồng bộ tới Green.
5. Smoke test Green qua route nội bộ, xác minh gateway nhận đúng key ID mới.
6. Chuyển worker/cron sang K2 theo lịch và drain job đang chạy.
7. Cutover traffic sang Green nhưng giữ Blue và K1 trong rollback window đã định.
8. Theo dõi usage theo key ID, không log raw key.
9. Xác nhận không còn request bằng K1 trong thời gian quan sát bao phủ consumer.
10. Revoke K1 và xác minh request bằng K1 bị từ chối.
11. Mô phỏng một CronJob cũ vẫn dùng K1; xác định cách phát hiện và khôi phục.
12. Mô phỏng K2 bị lộ trước cutover; lập emergency rotation và thu hồi K2.
13. Viết quyết định rollback nếu Green lỗi trước và sau khi K1 bị revoke.

### Ma trận kiểm thử

| Tình huống | Kết quả mong đợi | Bằng chứng |
|---|---|---|
| Gateway chỉ có K1 | Blue tiếp tục hoạt động | Auth success K1 |
| Gateway chấp nhận K1 + K2 | Cả Blue và Green kết nối được | Auth success theo key ID |
| Green dùng K2 | Request thành công và đúng scope | Trace/release metadata |
| Worker còn dùng K1 | Phát hiện được consumer chưa chuyển | Usage metric và owner inventory |
| CronJob chưa cập nhật | Rotation chưa được phép đóng | Scheduled run log |
| K1 bị revoke | K1 bị từ chối, K2 vẫn hoạt động | Controlled negative test |
| K2 bị lộ | K2 bị thu hồi và thay bằng key mới | Incident audit |
| Rollback Blue sau revoke K1 | Có credential thay thế an toàn hoặc roll-forward | Runbook và smoke test |

### Câu hỏi tự kiểm tra

1. **Vì sao phải mở khả năng chấp nhận K2 trước khi chuyển client?**  
   *Để client mới có thể xác thực trong khi client cũ vẫn đang chạy bằng K1.*

2. **Có nên để client tiếp tục phát request bằng cả K1 và K2 trong overlap không?**  
   *Không cần thiết trong thiết kế thông thường. Client nên chuyển sang K2; server chỉ tạm chấp nhận cả hai để hỗ trợ rollout.*

3. **Khi nào được revoke K1?**  
   *Khi mọi consumer đã chuyển, usage cũ không còn trong khoảng quan sát phù hợp và token/cache/cron/partner cũ đã được xử lý.*

4. **Vì sao đổi Kubernetes Secret không bảo đảm process đã dùng key mới?**  
   *Environment variable thường chỉ được đọc lúc process khởi động; volume mount cũng cần ứng dụng reload đúng cách. Cần rollout hoặc xác minh reload.*

5. **JWT signing key rotation cần giữ public key cũ bao lâu?**  
   *Ít nhất tới khi token cũ hết TTL cộng clock skew và cache/propagation margin.*

6. **Có giữ credential cũ khi biết nó bị lộ để tiện rollback không?**  
   *Không. Credential bị compromise phải được thu hồi theo incident response; phục hồi bằng credential mới và chuyển client còn sót.*

## 18. Checklist hoàn tất secret rotation

**Trước rotation**

- [ ] Inventory đủ API, worker, cron, batch, region và external client.
- [ ] Xác định đúng loại secret và nơi xác thực.
- [ ] Có owner, deadline, overlap window và điều kiện revoke.
- [ ] Credential mới được tạo với scope tối thiểu.
- [ ] Có cách xác minh secret version mà không log raw value.
- [ ] Có phương án cho client chậm và consumer chạy định kỳ.

**Trong overlap**

- [ ] Server/verifier chấp nhận cả giá trị cũ và mới theo scope.
- [ ] Client mới chỉ phát hành/sử dụng credential mới.
- [ ] Secret đã đồng bộ tới tất cả namespace/region.
- [ ] Pod, worker, cron và batch đã reload/restart phù hợp.
- [ ] Connection pool, token, cache và certificate lifetime được tính.
- [ ] Usage được đo theo credential ID/version.
- [ ] Authentication failure và downstream health trong ngưỡng.
- [ ] Có thể pause/rollback khi credential mới lỗi.

**Trước revoke**

- [ ] Không còn consumer hợp lệ sử dụng credential cũ.
- [ ] Đã bao phủ lịch batch/cron/partner hoặc có xác nhận chuyển.
- [ ] Token/cache/connection cũ hết hạn hoặc đã được xử lý.
- [ ] Mọi region đã xác minh.
- [ ] Smoke test và business workflow đạt.
- [ ] Owner xác nhận điều kiện kết thúc overlap.
- [ ] Nếu rollback cần credential cũ, quyết định đã được xem xét theo security policy.

**Sau revoke**

- [ ] Credential cũ bị từ chối trong controlled test.
- [ ] Credential mới tiếp tục hoạt động.
- [ ] Không có consumer tự fallback về secret cũ.
- [ ] Theo dõi authentication failure và incident signal.
- [ ] Lưu audit: secret ID/version, thời điểm, actor và kết quả.
- [ ] Xóa secret cũ khỏi runtime reference theo retention policy, không xóa audit cần thiết.

**Kết luận:** rotation an toàn cần phối hợp nơi xác thực và nơi sử dụng credential. Hãy tạo giá trị mới, mở khả năng chấp nhận nó, phân phối và chuyển client theo từng đợt, quan sát usage theo version rồi mới thu hồi giá trị cũ. Độ dài overlap phải bao phủ rollout, cache, token, connection và consumer chạy định kỳ; nó cần giới hạn thời gian và điều kiện hoàn tất rõ ràng. Database password, API key, signing key, encryption key và TLS certificate có semantics khác nhau nên cần quy trình riêng. Nếu credential bị compromise, ưu tiên thu hồi và phục hồi bằng giá trị mới thay vì giữ lại secret cũ để thuận tiện rollback.
