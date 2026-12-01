# Quay lui cấu hình có kiểm soát mà không khôi phục bí mật đã bị thu hồi

> **Chương: Cấu hình và bí mật.** Trong module DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này tập trung vào một ranh giới bảo mật quan trọng: **có thể quay lại revision cấu hình cũ, nhưng không được vô tình kích hoạt lại credential đã bị thu hồi hoặc nghi bị lộ**.

## 1. Vì sao rollback cấu hình có thể tạo ra sự cố bảo mật?

Một release thường thay đổi đồng thời artifact, runtime configuration và secret reference. Khi bản mới gặp lỗi, nhóm vận hành có thể muốn khôi phục cấu hình trước đó để đưa dịch vụ về trạng thái ổn định. Tuy nhiên, secret có vòng đời riêng: credential có thể đã được rotate, hết hạn, thu hồi hoặc vô hiệu hóa vì nghi ngờ bị lộ.

Ví dụ:

1. Revision cấu hình 41 tham chiếu database credential version 18.
2. Nhóm bảo mật phát hiện credential version 18 có thể đã lộ và thu hồi nó.
3. Nhóm triển khai tạo revision cấu hình 42, dùng credential version 19 và thay đổi timeout.
4. Release mới có lỗi về timeout, nên operator rollback cấu hình về revision 41.
5. Nếu rollback phục hồi nguyên trạng secret reference version 18, ứng dụng có thể cố dùng lại credential đã bị thu hồi.

Kết quả có thể là outage do authentication thất bại. Nguy hiểm hơn, nếu credential cũ chưa bị vô hiệu hóa ở mọi hệ thống đích, rollback có thể mở lại quyền truy cập mà đội bảo mật đã chủ động đóng.

Do đó phải quản lý riêng:

- **Configuration revision:** phiên bản các tham số vận hành.
- **Secret reference/version:** tham chiếu tới credential được secret manager quản lý.
- **Secret lifecycle state:** trạng thái active, rotation pending, revoked, expired hoặc compromised.
- **Release compatibility:** tổ hợp artifact/config/secret nào được phép chạy.

Rollback cấu hình chỉ được khôi phục những giá trị vẫn hợp lệ theo chính sách hiện tại. Một revision cũ là lịch sử để tham chiếu, không phải quyền tự động tái kích hoạt mọi credential từng được dùng.

## 2. Phân biệt config rollback và secret rollback

| Khái niệm | Phạm vi | Có thể quay lại revision trước? |
| --- | --- | --- |
| Config rollback | Timeout, log level, endpoint, concurrency, policy không nhạy cảm | Thường có, sau khi validate với artifact/schema hiện tại |
| Secret rotation | Thay credential/key/certificate bằng phiên bản mới | Theo quy trình rotation; phải xác minh credential cũ còn được phép |
| Secret revocation | Vô hiệu hóa credential hoặc key | Không được đảo ngược bằng config rollback |
| Secret recovery | Cấp credential mới sau sự cố hoặc thu hồi | Tạo credential mới và cập nhật consumer |
| Release rollback | Chuyển artifact/config/traffic về tổ hợp trước | Chỉ khi tổ hợp đó vẫn an toàn và tương thích |

Một số tổ chức gọi việc dùng lại credential trước là “secret rollback”. Cách gọi đó dễ gây nhầm. Nếu credential cũ vẫn còn hợp lệ và chưa bị thu hồi, có thể tạm chuyển lại theo quy trình có kiểm soát. Nếu credential đã revoked/compromised, không được khôi phục nó; phải cấp credential mới và cập nhật cấu hình tham chiếu.

## 3. Quy tắc bất biến: trạng thái thu hồi phải thắng lịch sử cấu hình

Secret lifecycle là nguồn quyết định credential có được phép sử dụng hay không. Một config revision cũ không được ghi đè quyết định thu hồi.

Quy tắc:

1. Config có thể tham chiếu một secret name hoặc version.
2. Secret manager là nơi xác nhận version còn active và workload có quyền đọc.
3. Revocation/compromise là trạng thái bảo mật có hiệu lực độc lập với release.
4. Khi khôi phục config, hệ thống phải kiểm tra secret reference với trạng thái hiện tại.
5. Nếu reference trỏ tới version revoked/expired/compromised, rollback phải fail closed hoặc thay reference bằng một credential mới đã được phê duyệt.
6. Không được tự động chuyển sang secret cũ chỉ vì secret mới không đọc được.

Có thể hình dung thứ tự ưu tiên:

~~~text
Current security policy / revocation state
                 |
                 v
       Secret manager validation
                 |
                 v
       Config revision validation
                 |
                 v
       Artifact + config + secret
       compatibility validation
                 |
                 v
          Deploy / rollback
~~~

Release controller phải từ chối một tổ hợp nếu bất kỳ secret reference nào đã bị thu hồi, ngay cả khi tổ hợp đó từng hoạt động tốt.

## 4. Lưu lịch sử cấu hình mà không lưu bí mật

Config revision cần đủ thông tin để tái dựng hành vi, nhưng không nên chứa secret value.

Nên lưu:

- Tên key cấu hình.
- Giá trị không nhạy cảm đã được duyệt.
- Secret logical name/reference.
- Secret version ID hoặc rotation generation.
- Config revision, checksum và thời điểm thay đổi.
- Người/tự động hóa tạo thay đổi và lý do.
- Environment, region, service và workload identity.

Không lưu:

- Password hoặc API token dạng rõ.
- Private key, refresh token hoặc signing secret.
- Nội dung file certificate có private key.
- Giá trị secret trong annotation, label, log hoặc metric.

Ví dụ revision:

~~~yaml
service: orders-api
environment: production
configRevision: "orders-prod-43"
settings:
  requestTimeoutMs: 3000
  logLevel: info
  workerConcurrency: 8
secretReferences:
  databaseCredential:
    name: orders-db
    version: "19"
  paymentApiCredential:
    name: payment-api
    version: "7"
~~~

Đây là metadata minh họa. File này chỉ chứa reference/version, không chứa password hoặc token. Quyền đọc secret value được cấp riêng cho workload identity.

### 4.1. Snapshot config không phải snapshot quyền truy cập

Khi tạo snapshot revision 41, hệ thống có thể lưu rằng revision đó đã tham chiếu credential version 18. Snapshot này phục vụ audit và phân tích lịch sử. Nó không có nghĩa version 18 còn được phép sử dụng ở hiện tại.

Khi rollback:

- Khôi phục các setting hợp lệ từ revision 41.
- Giữ nguyên trạng thái thu hồi mới nhất của secret manager.
- Thay secret reference cũ bằng reference mới nếu cần.
- Ghi một revision phục hồi mới, ví dụ revision 44, thay vì sửa lịch sử revision 41.

Như vậy lịch sử thể hiện đúng cả thay đổi ban đầu và hành động phục hồi.

## 5. Version ID, alias và cách tham chiếu secret

Secret manager thường hỗ trợ tham chiếu theo version cụ thể hoặc alias như current, active, AWSCURRENT hay label tương tự tùy nền tảng.

| Cách tham chiếu | Ưu điểm | Rủi ro/cần lưu ý |
| --- | --- | --- |
| Pin version ID | Tái lập chính xác secret version mà workload dùng | Config cũ có thể trỏ tới version đã revoked |
| Alias hiện hành | Dễ chuyển sang version active mới mà không sửa mọi config | Cần audit alias đã trỏ tới version nào tại thời điểm deploy |
| Logical secret name không pin | Giảm gắn chặt config với vòng đời version | Phải bảo đảm resolver có quy tắc chọn version rõ và không chọn nhầm |
| Inject trực tiếp value | Dễ hiểu với ứng dụng đơn giản | Khó audit, rủi ro lộ secret và quản lý rotation kém |

Không có một cách tham chiếu phù hợp cho mọi hệ thống. Nếu pin version để tái lập, cần một policy guard chặn version revoked. Nếu dùng alias, cần lưu version thực tế được resolve trong release record để điều tra.

### 5.1. Quy tắc resolve an toàn

Một resolver nên:

1. Xác thực workload identity.
2. Kiểm tra secret name và environment scope.
3. Resolve version theo policy hiện hành.
4. Kiểm tra trạng thái active, expiry và revocation.
5. Kiểm tra quyền truy cập và audit.
6. Trả secret value qua kênh được bảo vệ.
7. Không log giá trị hoặc đưa nó vào error message.

Nếu version bị revoked, resolver phải từ chối. Không tự fallback về version trước trừ khi security policy xác nhận version đó vẫn active và cho phép dùng.

## 6. Quy trình rotation có overlap

Rotation thường cần một khoảng overlap để workload chuyển từ credential cũ sang mới mà không gián đoạn.

Một quy trình thường gặp:

1. Tạo credential mới trong hệ thống đích.
2. Tạm thời cho phép credential cũ và mới cùng xác thực nếu chính sách bảo mật cho phép.
3. Tạo secret version mới trong secret manager.
4. Cập nhật workload/config reference sang version mới.
5. Reload/restart từng Pod theo chiến lược rollout.
6. Xác minh mọi instance đã xác thực thành công bằng credential mới.
7. Xác minh không còn request hoặc connection mới dùng credential cũ.
8. Thu hồi credential cũ.
9. Ghi nhận rotation complete và giữ audit metadata.

Overlap phải có thời hạn. Không để credential cũ hoạt động vô hạn chỉ vì một worker hiếm khi chạy hoặc một Pod cũ bị bỏ quên.

### 6.1. Khi nào không được overlap?

Nếu credential cũ bị nghi đã lộ hoặc có dấu hiệu bị khai thác, ưu tiên containment:

- Thu hồi/disable credential cũ theo incident policy.
- Tạo credential mới từ nguồn tin cậy.
- Cập nhật workload với credential mới.
- Chấp nhận gián đoạn có kiểm soát nếu cần để ngăn truy cập trái phép.
- Kiểm tra audit log để xác định hoạt động đáng ngờ.

Không giữ credential compromise active chỉ để rollout thuận tiện. Nếu hệ thống đích không hỗ trợ hai credential cùng lúc, cần kế hoạch chuyển đổi/maintenance có giới hạn và phối hợp owner của dependency.

## 7. Rollback config sau khi secret cũ đã bị thu hồi

Giả sử:

- Config revision 41: timeout 2 giây, concurrency 6, database secret version 18.
- Secret version 18 đã bị thu hồi.
- Config revision 42: timeout 3 giây, concurrency 8, database secret version 19.
- Release với revision 42 có lỗi timeout; các setting timeout/concurrency của revision 41 vẫn phù hợp.

Rollback an toàn không phải khôi phục toàn bộ revision 41 nguyên trạng. Cần tạo revision phục hồi mới:

~~~yaml
service: orders-api
environment: production
configRevision: "orders-prod-43"
recoveryOf: "orders-prod-42"
settings:
  requestTimeoutMs: 2000
  workerConcurrency: 6
secretReferences:
  databaseCredential:
    name: orders-db
    version: "19"
~~~

Revision 43 lấy lại setting không nhạy cảm từ revision 41 nhưng tiếp tục dùng credential version 19 đang active. Nếu version 19 cũng không hợp lệ, phải tạo một credential version mới khác và cập nhật reference sau khi xác minh.

### 7.1. Vì sao phải tạo revision mới?

- Lịch sử revision 41 vẫn phản ánh cấu hình và secret reference từng được dùng.
- Revocation event vẫn được giữ nguyên.
- Revision 43 thể hiện rõ quyết định phục hồi.
- Có thể audit ai đã thay setting nào và vì sao.
- Không làm sai lệch checksum hoặc lịch sử GitOps.

Không sửa nội dung revision cũ để che việc credential đã bị thu hồi.

## 8. Kubernetes: ConfigMap, Secret và rollout

Kubernetes ConfigMap và Secret là đối tượng phân phối cấu hình tới Pod. Khi thay đổi chúng, cần hiểu cách ứng dụng nhận giá trị:

- Environment variable chỉ được nạp khi container start; cập nhật Secret/ConfigMap không đổi environment của process đang chạy.
- Volume mount có thể được cập nhật theo cơ chế projected volume eventual; ứng dụng phải đọc lại file.
- subPath mount không nhận cập nhật projected volume theo cách thông thường.
- Ứng dụng có thể cache secret trong memory hoặc giữ connection pool đã xác thực bằng credential cũ.

Vì vậy, rotation cần có reload/restart plan, không chỉ cập nhật Secret object.

### 8.1. Ví dụ Secret reference theo version

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-db-credential-v19
  namespace: production
type: Opaque
stringData:
  username: orders_app
  password: INJECT_FROM_SECRET_MANAGER
~~~

Ví dụ chỉ minh họa tên/version. Không commit secret value thật trong Git. Trong production, dùng External Secrets Operator, CSI driver hoặc pipeline bảo mật để đồng bộ secret manager; áp dụng encryption at rest cho etcd, RBAC least privilege và bảo vệ backup.

Deployment có thể tham chiếu Secret đã được đồng bộ:

~~~yaml
env:
  - name: DB_USERNAME
    valueFrom:
      secretKeyRef:
        name: orders-db-credential-v19
        key: username
  - name: DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: orders-db-credential-v19
        key: password
~~~

Khi Secret object thay đổi, Pod dùng environment variables vẫn cần được tạo lại để nhận value mới. Nếu dùng volume, cần xác minh ứng dụng reload file và tạo connection mới.

### 8.2. Không dùng rollout undo như secret rollback

Lệnh rollout undo của Kubernetes khôi phục Pod template revision trước. Nếu Pod template cũ tham chiếu Secret version 18 đã revoked, Pod mới tạo có thể:

- Không khởi động vì không resolve được Secret.
- Khởi động nhưng authentication thất bại.
- Tiếp tục dùng credential không còn được phép nếu secret cũ vẫn tồn tại ở một nơi khác.

Trước khi rollback Pod template, phải kiểm tra Secret reference trong revision đích. Nếu cần, tạo Pod template revision mới với config cũ đã chọn lọc và secret reference active.

## 9. Policy guard để chặn credential đã thu hồi

Có thể thực thi guard ở pipeline, admission policy, deployment controller hoặc secret resolver.

Ví dụ logic:

~~~typescript
type SecretMetadata = {
  name: string;
  version: string;
  status: "active" | "expired" | "revoked" | "compromised";
};

function validateSecretReference(secret: SecretMetadata) {
  if (secret.status !== "active") {
    throw new Error(
      "Secret reference rejected: " + secret.name +
      " version " + secret.version + " is not active"
    );
  }
}

function validateRollback(targetConfig, secretCatalog) {
  for (const reference of targetConfig.secretReferences) {
    const metadata = secretCatalog.resolve(reference);
    validateSecretReference(metadata);
  }
  return true;
}
~~~

Đây là pseudocode, không phải API chuẩn. Trong production:

- Catalog phải lấy trạng thái từ nguồn có thẩm quyền.
- Có thể cần cache ngắn nhưng phải có cơ chế invalidation khẩn cấp.
- Không đưa secret value vào validator.
- Error message chỉ chứa identifier/version, không chứa credential.
- Fail closed khi không thể xác minh trạng thái với secret nhạy cảm.
- Mọi ngoại lệ phải có owner, thời hạn và audit; không cho phép bỏ qua revocation.

### 9.1. Revocation state phải đơn điệu theo chính sách

Một credential đã bị đánh dấu compromised không được trở lại active chỉ vì config revision cũ được deploy. Nếu tổ chức có quy trình re-enable credential bị disable nhầm, đó phải là một quyết định bảo mật độc lập, có xác minh và audit của security owner; rollback pipeline không được tự thực hiện.

## 10. Các trường hợp phục hồi thường gặp

| Tình huống | Xử lý config | Xử lý secret |
| --- | --- | --- |
| Config timeout sai, credential hiện tại hợp lệ | Khôi phục setting cũ trong revision mới | Giữ secret version active hiện tại |
| Config revision cũ tham chiếu secret revoked | Khôi phục các setting không nhạy cảm, thay reference | Dùng version active đã xác minh |
| Secret mới bị lỗi đồng bộ, secret cũ vẫn active và chưa compromised | Có thể tạm dùng credential cũ theo phê duyệt | Xác minh status, scope và thời hạn trước khi đổi lại |
| Secret cũ bị lộ/compromised | Không khôi phục reference cũ | Thu hồi, tạo credential mới và điều tra |
| Secret mới hết hạn | Giữ config phù hợp, cấp reference mới | Rotate/cấp mới; không dùng version hết hạn |
| Secret manager tạm thời không truy cập được | Pause rollout hoặc giữ workload hiện tại nếu an toàn | Không fallback mù sang credential cũ; dùng cache chỉ khi policy cho phép |
| Artifact cũ cần key/certificate format khác | Chọn config tương thích với artifact | Cấp credential/certificate mới phù hợp, không re-enable key bị thu hồi |

## 11. Config rollback khi có nhiều phiên bản đang chạy

Trong Rolling Update, Blue-Green và Canary, các Pod có thể dùng config revision khác nhau trong một khoảng thời gian. Cần theo dõi theo từng Pod:

- Image digest.
- Config revision/checksum.
- Secret reference/version hoặc rotation generation.
- Secret manager status tại thời điểm xác thực.
- Thời điểm process load/reload credential.
- Connection pool generation nếu ứng dụng có theo dõi.

Không ghi secret value. Có thể log metadata như credential_version=19 và config_revision=43.

### 11.1. Rolling Update

Khi rollout config/secret mới, Pod cũ có thể tiếp tục chạy bằng credential trước trong lúc Pod mới dùng credential mới. Chỉ thu hồi credential cũ sau khi mọi Pod, worker, cronjob và tác vụ dài đã chuyển hoặc đã được dừng.

Nếu credential cũ bị compromised, không thể chờ overlap thông thường; cần containment và chấp nhận tác động có kiểm soát.

### 11.2. Blue-Green

Blue có thể dùng secret version cũ và Green dùng version mới. Trước khi cutover, xác minh Green hoạt động bằng credential mới. Sau cutover, nếu rollback traffic về Blue, Blue vẫn phải dùng một credential active; không giữ secret revoked trong Blue chỉ vì pool cũ còn chạy.

Nếu Blue đang giữ connection pool được tạo trước revocation, việc thu hồi ở hệ thống đích có thể không đóng mọi connection ngay lập tức tùy cơ chế. Cần kiểm tra connection termination, session invalidation và audit.

### 11.3. Canary

Canary có thể thử config mới trên một cohort. Không dùng cohort Canary để thử một credential nghi đã lộ. Secret rotation là thay đổi bảo mật toàn workload/dependency; cần kiểm soát quyền và xác minh tất cả instance, không chỉ metric của nhóm Canary.

## 12. Quy trình xử lý khi phát hiện credential bị thu hồi

### Giai đoạn A — Containment

1. Xác nhận secret name/version và trạng thái revoked/compromised.
2. Dừng promotion hoặc config rollback có thể tham chiếu version đó.
3. Nếu credential còn active ở hệ thống đích, revoke/disable theo incident policy.
4. Xác định service, Pod, job, region và tenant có thể đang sử dụng.
5. Bảo toàn audit log và bằng chứng truy cập.

### Giai đoạn B — Cấp credential thay thế

1. Tạo credential mới từ hệ thống đích hoặc quy trình PKI được phê duyệt.
2. Gán quyền tối thiểu cần thiết.
3. Lưu vào secret manager dưới version mới.
4. Kiểm tra scope, expiry và policy.
5. Không sao chép credential bị thu hồi sang secret name khác.

### Giai đoạn C — Cập nhật workload

1. Tạo config/release revision mới chỉ chứa reference mới.
2. Validate artifact/config/secret compatibility.
3. Rollout theo từng Pod hoặc nhóm có kiểm soát.
4. Reload/restart process và recycle connection pool.
5. Xác minh authentication thành công bằng credential mới.
6. Xác minh không còn instance dùng credential cũ.

### Giai đoạn D — Khôi phục chức năng và đóng sự cố

1. Khôi phục các setting không nhạy cảm cần thiết từ config revision trước.
2. Tạo một config revision phục hồi mới, không sửa lịch sử.
3. Theo dõi request, dependency error và business outcome.
4. Kiểm tra audit log của credential cũ để tìm truy cập bất thường.
5. Ghi nhận rotation/revocation, owner, thời điểm và bằng chứng.
6. Xóa secret material cũ khỏi nơi phân phối theo retention và policy, không xóa audit evidence.

## 13. Kiểm thử trước khi cho phép rollback

Mỗi service nên có test cho các tình huống:

- Rollback config revision cũ nhưng secret reference đã revoked.
- Secret manager trả trạng thái expired/compromised.
- Secret manager không truy cập được.
- Alias current vừa chuyển version trong lúc Pod restart.
- Pod cũ còn giữ connection pool dùng credential trước.
- Một số Pod đã dùng secret mới, số khác chưa chuyển.
- Config mới yêu cầu key mà artifact cũ không hỗ trợ.
- Rollback được yêu cầu đồng thời với rotation.

Kết quả mong đợi:

- Credential revoked không bao giờ được resolve thành active qua rollback.
- Config validator báo rõ reference không hợp lệ nhưng không lộ secret.
- Deployment không tiếp tục promotion với tổ hợp không được phép.
- Có đường cấp credential mới và tạo config revision phục hồi.
- Audit record giữ được lịch sử và người thực hiện.

## 14. Ví dụ runbook: khôi phục timeout mà không dùng lại password cũ

### Bối cảnh

orders-api đang chạy image 3.2.0, config revision 43, database credential version 19. Release làm timeout tăng và một số request thất bại. Revision 41 có timeout tốt hơn nhưng tham chiếu credential version 18, đã bị thu hồi vì nghi ngờ lộ.

### Thứ tự xử lý

1. Pause promotion và xác định phạm vi request lỗi.
2. Kiểm tra revision 41: lấy lại timeout/concurrency cần thiết, bỏ qua secret reference version 18.
3. Xác minh version 19 đang active và workload identity được phép đọc.
4. Tạo config revision 44 với setting đã chọn từ revision 41 và reference version 19.
5. Validate image 3.2.0 có tương thích với config 44; nếu code cũng lỗi, chọn artifact rollback target tương thích.
6. Rollout revision 44 theo chiến lược phù hợp.
7. Xác minh Pod mới đã load config 44, tạo connection mới và xác thực thành công.
8. Theo dõi latency, database error, business completion và số instance theo secret version.
9. Xác minh không còn workload nào dùng version 18.
10. Giữ revision 41 như audit history; không deploy lại nguyên revision đó.

Nếu version 19 cũng bị lỗi, tạo version credential mới và cập nhật config revision tiếp theo. Không bật lại version 18 để giải quyết nhanh.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Rollback nguyên config snapshot | Khôi phục reference tới secret đã revoked | Validate secret lifecycle trước deploy |
| Lưu secret value trong Git/config history | Credential có thể tồn tại lâu trong nhiều bản sao | Chỉ lưu reference/version; secret manager quản lý value |
| Dùng alias mà không audit resolved version | Không biết Pod thực sự dùng credential nào | Ghi version ID đã resolve trong release metadata |
| Thu hồi secret trước khi workload chuyển | Authentication outage | Rotation overlap có thời hạn khi credential chưa compromised |
| Giữ credential compromise để rollout dễ | Kéo dài cửa sổ truy cập trái phép | Containment và cấp credential mới |
| Cập nhật Secret nhưng không restart/reload | Process tiếp tục dùng credential cũ | Xác minh runtime reload và connection pool |
| rollout undo mà không kiểm tra Pod template | Pod mới tham chiếu Secret cũ | Inspect revision target và policy guard |
| Tự fallback về version trước khi secret manager lỗi | Dùng credential hết hạn/revoked | Fail closed hoặc dùng cache theo policy đã phê duyệt |
| Sửa revision cũ để thay reference | Mất audit trail | Tạo recovery revision mới |
| Chỉ kiểm tra một Pod | Worker/cronjob khác vẫn dùng secret cũ | Inventory toàn bộ consumer và xác minh theo instance |

## 16. Checklist config rollback an toàn

### Trước rollback

- [ ] Xác định config revision đích và các setting cần khôi phục.
- [ ] Liệt kê tất cả secret reference trong revision đó.
- [ ] Kiểm tra trạng thái active/expired/revoked/compromised từ nguồn có thẩm quyền.
- [ ] Xác minh artifact đích tương thích với config và secret hiện tại.
- [ ] Xác định Pod, worker, cronjob và region đang dùng credential.
- [ ] Kiểm tra rotation/revocation event mới nhất.
- [ ] Không có secret value trong config snapshot hoặc release record.

### Khi rollback

- [ ] Tạo revision phục hồi mới thay vì sửa lịch sử.
- [ ] Khôi phục setting không nhạy cảm đã được xác minh.
- [ ] Thay reference revoked bằng credential active mới nếu cần.
- [ ] Policy guard chặn secret version không active.
- [ ] Rollout/reload connection pool theo từng workload.
- [ ] Có người chịu trách nhiệm và audit record.

### Sau rollback

- [ ] Mọi Pod/worker dùng config revision dự kiến.
- [ ] Secret version đang dùng được ghi nhận mà không log value.
- [ ] Authentication và nghiệp vụ hoạt động bình thường.
- [ ] Không còn instance dùng credential đã thu hồi.
- [ ] Credential cũ đã bị vô hiệu hóa ở hệ thống đích.
- [ ] Audit log và incident evidence được giữ theo policy.
- [ ] Có alert cho secret expiry, rotation lag và config drift.

## Ghi nhớ

Config revision lưu lại cách ứng dụng từng được cấu hình; nó không quyết định credential nào còn được phép sử dụng. Secret manager và security policy mới là nguồn có thẩm quyền về trạng thái active, expiry và revocation.

Khi rollback, hãy khôi phục các setting hợp lệ nhưng giữ nguyên trạng thái thu hồi mới nhất. Nếu config cũ tham chiếu secret đã revoked, tạo recovery revision mới trỏ tới credential active đã xác minh. Không sửa lịch sử, không fallback mù sang version cũ và không dùng rollout undo mà bỏ qua Secret reference. Rotation cần kiểm soát overlap, reload/restart và connection pool; sau phục hồi phải xác minh mọi Pod, worker và job không còn dùng credential bị thu hồi.
