# Xoay vòng bí mật và xác minh ứng dụng đã nhận giá trị mới

Trong module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Các dịch vụ được tạo ra thường cần mật khẩu database, API token, private key, certificate, signing key hoặc credential để truy cập hệ thống phụ trợ. Những giá trị này phải được thay đổi định kỳ hoặc khi có sự cố, nhưng việc tạo secret mới trong kho lưu trữ chưa có nghĩa các ứng dụng đã sử dụng giá trị mới.

Xoay vòng bí mật (secret rotation) là quy trình thay thế một credential hoặc key bằng giá trị mới, phân phối giá trị đó tới consumer, xác minh consumer đã chuyển sang sử dụng và thu hồi giá trị cũ khi an toàn. Với certificate, quy trình còn cần xét trust chain, thời hạn, SAN, mTLS và khả năng reload của gateway hoặc workload. Một lần rotation chỉ hoàn tất khi hệ thống xác nhận các consumer quan trọng đã hoạt động bằng credential mới và giá trị cũ không còn được sử dụng theo phạm vi đã định.

IDP cần biến rotation thành một workflow có thể lập kế hoạch, thực thi, quan sát và kiểm toán. Nền tảng quản lý nguồn secret, phiên bản, quyền phân phối và lịch rotation; ứng dụng cần hỗ trợ reload hoặc rollout; owner xác nhận hành vi sau thay đổi; hệ thống vận hành theo dõi consumer và thu hồi giá trị cũ theo điều kiện an toàn.

## 1. Phân biệt tạo secret mới và hoàn tất rotation

Tạo một giá trị mới trong secret manager chỉ là một bước của rotation. Nếu ứng dụng vẫn giữ giá trị cũ trong biến môi trường, file mount, cache hoặc connection pool, request vẫn có thể sử dụng credential cũ.

Một quy trình rotation hoàn chỉnh thường gồm:

1. Xác định secret, owner, consumer và phạm vi ảnh hưởng.
2. Tạo hoặc yêu cầu credential mới từ hệ thống phát hành có thẩm quyền.
3. Lưu giá trị mới vào secret manager với version hoặc generation riêng.
4. Phân phối phiên bản mới tới consumer được phép.
5. Kích hoạt reload, reconnect hoặc rollout theo khả năng ứng dụng.
6. Xác minh ứng dụng thực sự xác thực bằng credential mới.
7. Theo dõi lỗi và mức sử dụng credential cũ trong giai đoạn chuyển tiếp.
8. Thu hồi hoặc vô hiệu hóa credential cũ khi mọi consumer bắt buộc đã chuyển.
9. Xác minh giá trị cũ không còn được chấp nhận và cập nhật audit/catalog.

Có thể xảy ra tình huống secret manager báo version mới là current trong khi một pod vẫn dùng version cũ. Vì vậy, trạng thái secret ở kho và trạng thái secret tại consumer phải được theo dõi riêng.

## 2. Phân loại secret và xác định nguồn có thẩm quyền

Trước khi thiết kế rotation, cần biết giá trị nào đang được quản lý, hệ thống nào có quyền phát hành và ai chịu trách nhiệm.

Các loại thường gặp:

| Loại | Ví dụ | Nguồn phát hành có thẩm quyền |
|---|---|---|
| Application credential | Mật khẩu hoặc token gọi API | Hệ thống đích hoặc secret manager tích hợp |
| Database credential | Username/password hoặc database token | Database/IAM provider |
| Workload identity | Credential ngắn hạn cho service account | Identity provider hoặc cloud STS |
| API key | Key truy cập dịch vụ bên ngoài | Nhà cung cấp API |
| TLS certificate | Server/client certificate | CA hoặc certificate manager |
| Private key | Key ký hoặc mã hóa | KMS/HSM hoặc quy trình key generation được kiểm soát |
| Signing key | Key ký artifact, token hoặc package | KMS/HSM hoặc signing service |
| Encryption key | Key mã hóa dữ liệu | KMS hoặc hệ thống quản lý key |

Không phải mọi secret đều nên được tạo thủ công trong IDP. Nếu database hoặc nhà cung cấp API có thể phát hành và thu hồi credential, nên dùng API hoặc cơ chế tích hợp để rotation được đồng bộ với hệ thống đích. Nếu secret được tạo ở một nơi nhưng consumer lại dùng một bản sao khác, việc cập nhật có thể không nhất quán.

Mỗi secret cần metadata không nhạy cảm:

- Secret ID và mục đích sử dụng.
- Owner kỹ thuật và owner nghiệp vụ nếu có.
- Hệ thống phát hành và nguồn có thẩm quyền.
- Consumer, service, environment và scope.
- Loại credential và phương thức phân phối.
- Version/generation hiện tại.
- Thời điểm tạo, rotation gần nhất và hạn tiếp theo.
- Chính sách rotation, overlap và revocation.
- Liên kết tới runbook và audit record.

Không lưu giá trị secret, private key hoặc token trong catalog. Catalog chỉ chứa metadata và tham chiếu tới secret manager theo quyền truy cập.

## 3. Inventory consumer trước khi xoay vòng

Một secret có thể được nhiều workload sử dụng. Nếu chỉ cập nhật một service mà bỏ sót worker, cron job hoặc pipeline, việc thu hồi credential cũ có thể làm một phần hệ thống ngừng hoạt động.

Inventory cần xác định:

- Service và environment đang tham chiếu secret.
- Deployment, pod, VM, job và scheduled task sử dụng secret.
- Pipeline, automation hoặc integration có credential liên quan.
- Phiên bản ứng dụng và cơ chế reload.
- Secret reference hoặc version pin đang được cấu hình.
- Owner của từng consumer.
- Consumer còn hoạt động, đã retire hay không rõ trạng thái.
- Tần suất và thời điểm sử dụng credential gần nhất nếu có thể quan sát.

Có thể lấy dữ liệu từ service catalog, IaC/GitOps, secret manager access log, Kubernetes workload configuration, cloud IAM, CI/CD và observability. Không có một nguồn duy nhất luôn đầy đủ. Nếu inventory chưa xác định được consumer quan trọng, workflow cần giữ giá trị cũ trong giai đoạn đánh giá hoặc yêu cầu owner xác nhận trước khi revoke.

### Phân biệt reference với usage thực tế

Một manifest có thể tham chiếu secret nhưng workload chưa từng đọc giá trị; ngược lại, ứng dụng có thể cache credential trong bộ nhớ hoặc cấu hình ở một hệ thống ngoài catalog. Reference cho biết nơi có khả năng sử dụng; access log hoặc telemetry cho biết nơi đã truy cập trong một khoảng thời gian.

Nên kết hợp cả hai. Không thấy truy cập trong một cửa sổ ngắn không chứng minh credential không còn được dùng, vì batch job hoặc disaster recovery path có thể chạy theo lịch thưa. Trước khi revoke, cần xem xét chu kỳ nghiệp vụ và các kịch bản dự phòng.

## 4. Lập kế hoạch rotation và xác định chiến lược chuyển đổi

Không phải secret nào cũng có thể thay đổi theo cùng một cách. Cần biết hệ thống đích có cho phép hai credential hoạt động đồng thời hay không, có thể tạo key mới trước khi thu hồi key cũ không và consumer có hỗ trợ reload hay phải restart.

Các chiến lược phổ biến:

- **Overlap rotation:** credential cũ và mới cùng hợp lệ trong một khoảng chuyển tiếp. Consumer được cập nhật dần; credential cũ chỉ bị thu hồi sau khi xác minh hoàn tất.
- **Create-and-switch:** tạo credential mới, cập nhật consumer, chuyển traffic hoặc connection sang credential mới rồi vô hiệu hóa credential cũ.
- **Rolling rotation:** cập nhật từng nhóm instance để duy trì capacity và tránh restart đồng loạt.
- **Coordinated cutover:** nhiều consumer được cập nhật trong một change window có kiểm soát.
- **Immediate revocation:** thu hồi ngay khi credential bị lộ hoặc có nguy cơ bị lạm dụng; chấp nhận xử lý gián đoạn theo incident plan.
- **Short-lived credential renewal:** thay credential tĩnh bằng token ngắn hạn được cấp lại tự động.

Với hệ thống hỗ trợ nhiều credential, overlap thường giảm downtime. Nếu hệ thống chỉ cho phép một mật khẩu hoạt động, có thể cần tạo principal thứ hai hoặc dùng cơ chế đổi mật khẩu có bước chuyển tiếp. Không nên giả định mọi provider hỗ trợ overlap; cần kiểm tra hành vi cụ thể trước khi thiết kế workflow.

## 5. Quản lý version và generation của secret

Mỗi lần thay đổi giá trị nên có version hoặc generation riêng. Consumer cần biết nó đang nhận version nào, còn đội vận hành cần phân biệt version trong secret manager với version đã được nạp vào ứng dụng.

Ví dụ metadata:

~~~yaml
secret:
  id: payments-db-credential
  owner: team-payments
  currentVersion: "v18"
  previousVersion: "v17"
  rotation:
    state: distributing
    startedAt: "2026-12-01T09:00:00Z"
    overlapEndsAt: "2026-12-01T10:00:00Z"
  consumers:
    - service: checkout-api
      environment: production
      expectedVersion: "v18"
      observedVersion: "v18"
      status: acknowledged
    - service: reconciliation-worker
      environment: production
      expectedVersion: "v18"
      observedVersion: "v17"
      status: pending
~~~

Đây là metadata minh họa, không chứa giá trị bí mật. Schema thực tế cần xác định version ID do secret manager phát hành, thời điểm quan sát và cách consumer xác nhận. Không nên dùng một trường `currentVersion` duy nhất để suy ra tất cả consumer đã chuyển đổi.

### Pin version và alias latest

Pin version giúp deployment có tính tái lập: workload nhận đúng phiên bản đã khai báo. Alias như `current` hoặc `latest` giúp cập nhật linh hoạt nhưng có thể làm giá trị thay đổi mà không có release mới của ứng dụng.

Hai cách đều có chỗ dùng:

- Dùng version pin khi cần rollout có kiểm soát, audit và rollback rõ ràng.
- Dùng alias có cơ chế reload và acknowledgment đáng tin cậy khi muốn tự động cập nhật.
- Tránh alias không xác định trong những tác vụ cần tái lập chính xác nếu không ghi lại version thực tế đã được nạp.
- Lưu observed version tại consumer để truy vết.

## 6. Phân phối secret tới ứng dụng

Cách phân phối ảnh hưởng trực tiếp tới khả năng cập nhật. IDP cần hỗ trợ những pattern an toàn và công bố hành vi refresh rõ ràng.

### Inject qua environment variable

Runtime có thể đưa secret vào environment variable khi process khởi động. Cách này đơn giản và được nhiều ứng dụng hỗ trợ, nhưng giá trị đã nạp thường không tự thay đổi khi secret manager cập nhật. Process cần được restart hoặc rollout để nhận giá trị mới.

Không nên kỳ vọng sửa secret trong Kubernetes Secret hoặc secret manager sẽ tự cập nhật environment variable của process đang chạy.

### Mount secret thành file

Secret có thể được mount thành file trong container hoặc VM. Một số cơ chế volume cập nhật nội dung khi secret version thay đổi; tuy nhiên, ứng dụng phải đọc lại file. Nếu ứng dụng chỉ đọc file một lần lúc khởi động, nó vẫn tiếp tục dùng giá trị cũ.

Cần kiểm tra cơ chế cập nhật của driver và runtime. Với Kubernetes, volume projection có thể cập nhật bất đồng bộ; mount qua `subPath` không nhận cập nhật theo cách thông thường. Ứng dụng cần theo dõi thay đổi hoặc có endpoint reload an toàn, và không nên giả định file thay đổi đồng nghĩa connection đã được tạo lại.

### Fetch trực tiếp từ secret manager

Ứng dụng hoặc agent có thể truy vấn secret manager khi khởi động hoặc định kỳ. Cách này giúp quản lý quyền và version tập trung, nhưng cần cache, retry, timeout và xử lý khi secret manager tạm thời không sẵn sàng.

Không nên gọi secret manager cho mọi request nghiệp vụ nếu có thể cache an toàn. Cần xác định thời gian cache tối đa, cách làm mới và hành vi khi không lấy được version mới.

### Sidecar hoặc CSI driver

Sidecar hoặc CSI driver có thể lấy secret và cung cấp qua file mount. Điều này giảm mã tích hợp trong ứng dụng, nhưng thêm thành phần vận hành cần được giám sát. Cần xác minh driver có refresh, rotation, file permission và báo lỗi ra sao.

| Cách phân phối | Tự cập nhật giá trị? | Ứng dụng cần làm gì? |
|---|---|---|
| Environment variable | Thường không trong process đang chạy | Restart/rollout để nạp lại |
| Mounted file | Tùy cơ chế mount; có thể cập nhật bất đồng bộ | Reload file và tạo lại connection/client |
| Direct API fetch | Theo logic ứng dụng | Refresh cache, xử lý lỗi và version |
| Sidecar/CSI | Tùy driver và cấu hình | Theo dõi file hoặc tín hiệu reload |
| Workload identity | Token được cấp/renew theo cơ chế | Dùng thư viện hỗ trợ renewal và xử lý expiry |

## 7. Xác minh ứng dụng đã thực sự nhận secret mới

Đây là bước cốt lõi. Secret manager báo version mới đã được publish không chứng minh ứng dụng đã dùng nó. Cần có acknowledgment hoặc bằng chứng quan sát được từ từng consumer quan trọng.

Có thể xác minh qua nhiều lớp:

1. Secret manager xác nhận version mới tồn tại và được phân phối tới đúng identity.
2. Runtime xác nhận pod, VM hoặc task đã nạp version mới.
3. Ứng dụng báo observed version/generation đã load.
4. Connection pool hoặc client được tạo lại bằng credential mới.
5. Kiểm tra xác thực tới hệ thống đích thành công.
6. Metric/log cho thấy consumer đang hoạt động ổn định.
7. Access log phía hệ thống đích xác nhận credential mới được sử dụng nếu provider hỗ trợ phân biệt.

Không được log giá trị secret để chứng minh ứng dụng đã nhận nó. Có thể log version ID, generation, secret reference hoặc fingerprint không thể đảo ngược theo thiết kế phù hợp. Nếu dùng fingerprint, cần tránh tạo giá trị có thể giúp suy đoán secret yếu; tốt nhất dùng version ID do secret manager quản lý.

### Consumer acknowledgment

Ứng dụng có thể phát một tín hiệu an toàn sau khi reload:

~~~json
{
  "service": "checkout-api",
  "environment": "production",
  "secretRef": "payments-db-credential",
  "observedVersion": "v18",
  "loadedAt": "2026-12-01T09:18:42Z",
  "reloadStatus": "success"
}
~~~

Thông tin này không chứa credential. Acknowledgment cần gắn với instance identity và deployment revision để hệ thống biết chính xác instance nào đã chuyển đổi. Một service có 20 replica chỉ báo một acknowledgment chưa đủ; cần xác định coverage theo toàn bộ instance hoặc theo chính sách rollout.

### Kiểm tra xác thực end-to-end

Một ứng dụng có thể báo đã đọc version mới nhưng connection pool vẫn giữ connection được xác thực bằng credential cũ. Cần xác minh client tạo kết nối mới và thực hiện một thao tác kiểm tra an toàn tới hệ thống đích.

Ví dụ, database health check có thể mở connection mới bằng credential hiện hành và thực hiện truy vấn read-only đơn giản. Không nên dùng thao tác ghi dữ liệu nghiệp vụ chỉ để kiểm tra secret. Với API key, có thể gọi endpoint kiểm tra quyền tối thiểu do provider cung cấp.

## 8. Cập nhật connection pool và client đang giữ trạng thái

Nhiều thư viện tạo client hoặc connection pool một lần rồi tái sử dụng. Khi secret thay đổi, cập nhật file hoặc biến trong ứng dụng chưa chắc thay đổi credential của các connection đã mở.

Các thành phần cần xem xét:

- Database connection pool.
- HTTP client có credential cache.
- SDK giữ API token trong bộ nhớ.
- Message broker connection.
- LDAP hoặc identity client.
- TLS context và trust store.
- Worker đang xử lý tác vụ dài.
- Background job không khởi tạo lại dependency.

Một quy trình reload nên xác định cách đóng connection cũ, tạo client mới và xử lý request đang chạy. Với database, có thể tạo pool mới bằng credential mới, xác minh pool mới hoạt động rồi drain pool cũ. Nếu đóng mọi connection cùng lúc, có thể gây lỗi diện rộng.

Ứng dụng nên hỗ trợ reload có kiểm soát hoặc graceful restart. Nếu không thể reload an toàn, platform có thể thực hiện rolling restart theo batch, bảo đảm đủ replica ready và có giới hạn disruption.

## 9. Rotation credential database theo mô hình overlap

Với database hỗ trợ nhiều user hoặc credential song song, một chiến lược an toàn là tạo principal mới thay vì đổi mật khẩu của principal đang được mọi consumer sử dụng.

Ví dụ:

1. Tạo user `orders_app_v2` với quyền tương đương và tối thiểu cần thiết.
2. Lưu credential mới trong secret manager thành version mới.
3. Cập nhật một nhóm instance dùng credential mới.
4. Kiểm tra kết nối, query và metric lỗi xác thực.
5. Mở rộng rollout tới tất cả consumer.
6. Xác nhận không còn connection hoặc authentication event dùng principal cũ.
7. Thu hồi user cũ sau thời gian overlap và theo policy.
8. Xóa hoặc archive metadata cũ theo retention.

Cách này giúp hai credential cùng hợp lệ trong giai đoạn chuyển đổi. Cần chú ý quyền của user mới phải tương đương đúng phạm vi, không cấp rộng hơn vì tiện lợi. Sau rotation, quyền cũ và principal cũ cần được thu hồi để tránh tồn tại credential dư thừa.

Nếu database không hỗ trợ nhiều user hoặc provider chỉ cho đổi password tại chỗ, cần có kế hoạch riêng. Có thể cần maintenance window, cập nhật nhanh consumer và xác minh trước khi đóng kết nối cũ. Không nên thực hiện đổi mật khẩu trước rồi mới bắt đầu tìm consumer.

## 10. Xoay vòng API key và token của hệ thống bên ngoài

API key thường do provider bên ngoài phát hành. IDP cần tích hợp quy trình tạo key mới, kiểm tra scope, phân phối tới consumer và thu hồi key cũ.

Các bước:

- Xác định account/project và quyền của key cũ.
- Tạo key mới với scope tối thiểu tương đương.
- Lưu key vào secret manager.
- Cập nhật consumer theo version.
- Gửi request kiểm tra tới API provider.
- Theo dõi tỷ lệ 401/403, quota và lỗi nghiệp vụ.
- Xác minh key cũ không còn được sử dụng.
- Revoke key cũ tại provider.
- Cập nhật inventory và audit.

Một số provider chỉ cho tồn tại một key hoạt động hoặc không cung cấp access log phân biệt key. Trong trường hợp đó, cần phối hợp maintenance window hoặc tạo identity/account thứ hai nếu được hỗ trợ. Nếu không có cách xác minh consumer đã chuyển, không nên coi rotation hoàn tất chỉ vì key mới gọi API thành công từ một máy kiểm thử.

Token ngắn hạn có thể được thay bằng cơ chế cấp tự động dựa trên workload identity. Khi đó, ứng dụng cần hỗ trợ token renewal và xử lý token expiry, thay vì lưu token dài hạn trong template hoặc environment.

## 11. Xoay vòng certificate và trust bundle

Certificate có thời hạn và chứa thông tin identity như Subject Alternative Name (SAN), issuer, validity period và public key. Rotation cần bảo đảm client tin certificate mới và server có thể sử dụng private key tương ứng.

Với certificate server:

1. Tạo key pair mới theo policy.
2. Yêu cầu CA cấp certificate mới với SAN đúng.
3. Kiểm tra chain, expiry, algorithm và key usage.
4. Phân phối certificate/private key tới gateway hoặc workload.
5. Reload TLS context hoặc rollout thành phần.
6. Kiểm tra handshake từ client đại diện.
7. Theo dõi lỗi TLS và xác minh certificate mới đang được trình bày.
8. Gỡ certificate cũ sau overlap và khi không còn kết nối cần nó.

Private key cần được bảo vệ trong secret manager, KMS hoặc HSM theo loại key. Không ghi private key vào log hoặc artifact công khai. Nếu key được tạo trong HSM, nên dùng quy trình ký hoặc export được kiểm soát thay vì sao chép key material không cần thiết.

### CA và trust bundle rotation

Khi thay CA, chỉ cập nhật certificate leaf là chưa đủ. Client phải tin CA mới trước khi server bắt đầu dùng certificate do CA đó cấp.

Một trình tự chuyển đổi thường là:

1. Thêm CA mới vào trust bundle trong khi vẫn giữ CA cũ.
2. Phân phối trust bundle mới tới client và xác nhận đã nạp.
3. Cấp và triển khai leaf certificate do CA mới ký.
4. Xác minh handshake giữa các bên.
5. Chuyển toàn bộ consumer sang chain mới.
6. Gỡ CA cũ khỏi trust bundle sau khi xác minh không còn certificate phụ thuộc.

Nếu loại bỏ CA cũ quá sớm, client chưa cập nhật trust bundle sẽ từ chối certificate mới. Với mTLS, phải xét cả client certificate và server certificate ở hai phía.

## 12. Thời gian overlap và thời điểm revoke

Overlap là khoảng thời gian credential cũ và mới cùng được chấp nhận. Khoảng này cần đủ để cập nhật consumer, nhưng không nên kéo dài không cần thiết vì credential cũ vẫn là bề mặt tấn công.

Độ dài overlap nên dựa trên:

- Số lượng consumer và tốc độ rollout.
- Thời gian cache và refresh của ứng dụng.
- Chu kỳ chạy của batch job hoặc scheduled task.
- Thời gian kết nối tồn tại tối đa.
- Khả năng quan sát usage theo credential.
- Mức độ nhạy cảm và lý do rotation.
- RPO/RTO hoặc maintenance window nếu liên quan.

Với credential bị lộ, không nên duy trì overlap dài chỉ để thuận tiện. Incident response có thể yêu cầu revoke ngay và xử lý consumer bị gián đoạn. Với rotation định kỳ, có thể dùng overlap ngắn có kiểm soát và thu hồi khi đủ acknowledgment.

Không nên revoke credential cũ chỉ vì mọi deployment đã rollout. Cần xác minh worker, job theo lịch, DR path và các consumer ít hoạt động. Ngược lại, cũng không nên giữ credential cũ vô thời hạn vì một consumer không rõ owner; cần escalates tới owner và đặt thời hạn xử lý.

## 13. Rollback khi credential mới không hoạt động

Rotation có thể thất bại do sai quyền, sai format, certificate chain không được tin cậy, client không reload hoặc provider chưa đồng bộ. Cần chuẩn bị phương án rollback trước khi phân phối.

Rollback không phải lúc nào cũng là bật lại credential cũ. Nếu credential cũ bị lộ, tuyệt đối không tái kích hoạt chỉ để khôi phục nhanh. Cần phân biệt lỗi rotation thông thường với rotation khẩn cấp do compromise.

Một kế hoạch rollback có thể gồm:

- Dừng rollout tiếp theo.
- Giữ credential cũ hợp lệ nếu chưa có sự cố bảo mật và overlap cho phép.
- Chuyển consumer về version đã biết hoạt động nếu policy cho phép.
- Tạo credential thay thế mới nếu cả hai giá trị có vấn đề.
- Khôi phục certificate/trust bundle tương thích.
- Kiểm tra connection pool và client cache.
- Ghi nhận consumer đã đổi và consumer cần can thiệp.
- Thu hồi các giá trị thử nghiệm hoặc version không còn sử dụng.

Nếu credential mới đã bị nghi ngờ compromise hoặc private key bị lộ, không được rollback về giá trị đó. Incident plan cần ưu tiên containment, revoke và cấp lại credential sạch.

## 14. Điều phối rotation như workflow bất đồng bộ

Rotation có thể kéo dài do số lượng consumer, rolling restart, chờ approval hoặc phụ thuộc provider. Nên quản lý bằng workflow có trạng thái rõ ràng thay vì một script chạy một lần.

Một state machine tham khảo:

| Trạng thái | Ý nghĩa |
|---|---|
| Requested | Đã có yêu cầu rotation |
| Inventorying | Đang xác định consumer và scope |
| Planned | Kế hoạch và overlap đã được tạo |
| Approved | Đã được phê duyệt nếu cần |
| NewVersionCreated | Credential mới đã được phát hành |
| Distributing | Đang cập nhật consumer |
| Verifying | Đang kiểm tra observed version và xác thực |
| ReadyToRevoke | Consumer bắt buộc đã xác nhận |
| RevokingOld | Đang thu hồi credential cũ |
| Completed | Giá trị mới được sử dụng và giá trị cũ đã được xử lý |
| Blocked | Thiếu điều kiện hoặc consumer chưa chuyển |
| Failed | Rotation thất bại và cần xử lý |
| EmergencyRevoked | Credential cũ đã bị thu hồi khẩn cấp |

Workflow cần lưu request ID, secret ID, version nguồn/đích, consumer list, owner, approval, deadline và kết quả từng consumer. Không đưa secret value vào payload của queue hoặc audit.

### Revalidation trước khi revoke

Trước khi thu hồi giá trị cũ, workflow cần kiểm tra lại:

- Consumer inventory có thay đổi không?
- Có instance hoặc job mới chưa nhận version mới không?
- Có consumer vừa truy cập credential cũ không?
- Approval và rotation plan còn hiệu lực không?
- Hệ thống đích xác nhận credential mới hoạt động không?
- Có incident hoặc lỗi xác thực đang diễn ra không?

Nếu có consumer mới xuất hiện hoặc inventory stale, cần dừng revoke và đánh giá lại. Việc revoke là thao tác có tác động; cần thực hiện theo đúng plan đã được phê duyệt.

## 15. Bảo mật quá trình rotation

Rotation tự nó là một quy trình nhạy cảm. Người hoặc workload có quyền tạo secret mới, đọc secret, phân phối và revoke có thể tạo tác động lớn.

Cần áp dụng:

- Least privilege cho từng bước và từng secret scope.
- Separation of duties cho yêu cầu, phê duyệt và revoke nhạy cảm.
- Workload identity và credential ngắn hạn cho automation.
- Mã hóa khi truyền và lưu trữ.
- Không đưa secret vào log, message, command line hoặc ticket.
- Không hiển thị giá trị trong portal sau khi tạo.
- Hạn chế ai có quyền đọc version cũ.
- Ghi audit cho create, read, distribute, acknowledge và revoke.
- Kiểm soát export, clipboard và download nếu phù hợp.
- Giới hạn truy cập secret theo service, environment và purpose.

Một worker có thể có quyền gọi API tạo secret version nhưng không nhất thiết cần quyền đọc giá trị plaintext. Nếu provider hỗ trợ thao tác rotate hoặc reference trực tiếp, nên tránh đưa secret qua workflow engine. Nếu cần phân phối plaintext, cần dùng kênh bảo vệ và không lưu nội dung trong log hoặc durable job record.

## 16. Xác minh rotation ở nhiều tầng

Không có một tín hiệu đơn lẻ đủ để chứng minh rotation hoàn tất trong mọi trường hợp. Có thể dùng các tầng xác minh:

| Tầng | Bằng chứng | Điều chưa chứng minh |
|---|---|---|
| Secret manager | Version mới tồn tại và được publish | Consumer đã nhận |
| Delivery | Agent/CSI báo đã cập nhật file hoặc env | Process đã reload |
| Application | App báo observed version mới | Kết nối thực tế đã dùng credential |
| Authentication | Kết nối mới tới provider thành công | Tất cả consumer đã chuyển |
| Usage telemetry | Provider không còn thấy credential cũ trong cửa sổ phù hợp | Consumer ngủ đông hoặc chạy theo lịch đã chuyển |
| Revocation | Credential cũ bị vô hiệu hóa | Mọi hệ thống phụ thuộc vẫn khỏe sau revoke |

Nên chọn tập bằng chứng theo loại secret và criticality. Ví dụ, certificate rotation có thể cần xác minh certificate fingerprint/serial đang được server trình bày và handshake từ nhiều trust domain. Database credential cần kiểm tra connection pool mới và authentication log phía database.

### Xác định coverage

Nếu một service có nhiều replica, acknowledgment cần được tính theo instance hoặc theo rollout cohort. Nếu một pipeline chạy hàng tuần, cần có cách xác nhận credential được cập nhật trước lần chạy tiếp theo hoặc chấp nhận một thời hạn chờ được phê duyệt. Không nên coi service-level acknowledgment từ một pod là bằng chứng mọi consumer đã chuyển.

## 17. Quản lý rotation khẩn cấp khi secret bị lộ

Khi phát hiện secret bị lộ hoặc có dấu hiệu bị lạm dụng, ưu tiên là giảm thời gian credential còn có thể bị sử dụng. Quy trình có thể khác rotation định kỳ.

Các bước ứng phó:

1. Xác định secret, scope, hệ thống đích và mức độ lộ.
2. Bảo toàn audit và bằng chứng cần thiết mà không tiếp tục lan truyền giá trị.
3. Đánh giá consumer và tác động khi revoke ngay.
4. Tạo credential sạch hoặc chuẩn bị phương án thay thế.
5. Thu hồi credential bị lộ theo incident decision.
6. Cập nhật consumer và xác minh xác thực bằng giá trị mới.
7. Tìm kiếm dấu hiệu sử dụng trái phép và rà soát quyền.
8. Thu hồi session/token liên quan nếu cần.
9. Kiểm tra log, pipeline, image, repository hoặc artifact có thể chứa secret.
10. Ghi incident, phạm vi ảnh hưởng và biện pháp phòng ngừa.

Không nên đăng giá trị secret bị lộ vào ticket hoặc chat để mọi người cùng nhận diện. Dùng secret ID, version, fingerprint hoặc reference an toàn. Nếu nghi ngờ token bị dùng trái phép, cần kiểm tra audit phía provider và các hoạt động được thực hiện bằng credential đó.

## 18. Certificate và secret expiration monitoring

Rotation định kỳ cần bắt đầu trước khi credential hết hạn. IDP có thể theo dõi thời hạn và phát cảnh báo theo owner.

Các trường cần theo dõi:

- Secret/certificate ID.
- Expiration time hoặc rotation due date.
- Version hiện tại và version kế tiếp.
- Owner và consumer.
- Trạng thái rotation.
- Thời gian overlap còn lại.
- Trạng thái certificate chain hoặc key usage.
- Lần xác minh gần nhất.
- Lần truy cập cuối theo nguồn dữ liệu có thẩm quyền.

Với certificate, có thể cảnh báo theo nhiều mốc trước hạn để đủ thời gian phát hành, phân phối và kiểm tra. Với secret không có expiration tự nhiên, policy có thể định nghĩa maximum age hoặc rotation interval dựa trên mức độ nhạy cảm và threat model.

Không nên chỉ gửi cảnh báo khi còn vài giờ. Consumer có thể cần thay đổi mã, phê duyệt hoặc maintenance window. Cần đo lead time thực tế để đặt lịch phù hợp.

## 19. Tích hợp rotation vào IDP và golden path

IDP có thể cung cấp rotation như một capability dùng chung:

- Template tạo secret reference và workload identity thay vì hard-code giá trị.
- Runtime inject secret qua cơ chế được hỗ trợ.
- Secret manager quản lý version, access policy và rotation metadata.
- Controller/agent phát hiện version mới và phân phối.
- Ứng dụng hỗ trợ reload hoặc graceful restart.
- Worker điều phối rollout và acknowledgment.
- Portal hiển thị consumer coverage, version observed và deadline.
- Audit lưu quyết định và kết quả không chứa plaintext.

Một service template nên có hướng dẫn rõ cách khai báo secret reference, quyền workload và reload behavior. Pipeline có thể kiểm tra không có secret tĩnh trong repository, image hoặc manifest. Runtime policy có thể ngăn workload dùng secret ngoài scope được cấp.

Service catalog nên hiển thị metadata và trạng thái phù hợp với quyền người xem: owner, secret reference, rotation due date, consumer coverage, trạng thái certificate và runbook. Portal không nên hiển thị secret value hoặc cho phép tải xuống chỉ để người dùng xác minh.

## 20. Ví dụ: xoay vòng database credential cho orders-api

Giả sử `orders-api` và `reconciliation-worker` cùng dùng credential `orders-db`. Database hỗ trợ nhiều user hoạt động song song.

1. IDP inventory xác định hai service, các deployment, cron job và owner.
2. Workflow tạo rotation plan với overlap và deadline.
3. Database platform tạo principal mới `orders_app_v19` với quyền tối thiểu.
4. Credential được lưu trong secret manager thành version `v19`.
5. Runtime cập nhật secret reference cho staging trước.
6. Staging app reload, tạo connection pool mới và xác minh truy vấn read-only.
7. Production được rollout từng nhóm instance; mỗi instance báo observed version `v19`.
8. Reconciliation worker được cập nhật và chạy một tác vụ kiểm tra trong điều kiện an toàn.
9. Database audit xác nhận các kết nối mới dùng principal mới; metric lỗi xác thực không tăng.
10. Sau khi consumer coverage đạt ngưỡng và cửa sổ quan sát hoàn tất, workflow revoke principal cũ.
11. Một truy vấn xác minh xác nhận credential cũ không còn được chấp nhận.
12. Catalog cập nhật version, thời điểm rotation và bằng chứng hoàn tất.

Nếu một cron job chưa chạy trong cửa sổ quan sát, workflow không nên mặc định nó đã chuyển. Owner cần xác nhận job đã nhận secret mới hoặc chạy một lần kiểm tra có kiểm soát trước khi revoke credential cũ.

## 21. Những sai lầm cần tránh

- **Coi publish version mới là hoàn tất rotation:** ứng dụng có thể vẫn dùng giá trị cũ.
- **Chỉ cập nhật secret manager:** process, cache hoặc connection pool có thể chưa reload.
- **Giả định environment variable tự thay đổi:** process đang chạy thường giữ giá trị đã nhận lúc khởi động.
- **Không inventory consumer:** bỏ sót worker, cron job hoặc DR path.
- **Revoke quá sớm:** consumer chưa chuyển sẽ mất kết nối.
- **Giữ credential cũ quá lâu:** mở rộng thời gian credential có thể bị lạm dụng.
- **Log plaintext hoặc token:** tạo thêm nơi rò rỉ secret.
- **Dùng một acknowledgment cho toàn service:** không chứng minh mọi replica hoặc job đã cập nhật.
- **Chỉ kiểm tra đọc file:** không chứng minh client hoặc connection pool đã dùng giá trị mới.
- **Không phân biệt rotation định kỳ và emergency revoke:** có thể duy trì overlap không an toàn khi credential đã bị lộ.
- **Xoay CA mà chưa cập nhật trust bundle:** client có thể từ chối certificate mới.
- **Không kiểm tra certificate SAN/chain/expiry:** endpoint có thể lỗi TLS sau rotation.
- **Không chuẩn bị rollback:** khó phục hồi khi credential mới sai quyền hoặc không tương thích.
- **Không theo dõi usage credential cũ:** không biết khi nào revoke an toàn.
- **Coi secret reference trong catalog là bằng chứng consumer đang hoạt động:** reference không chứng minh runtime đã nạp version.

## 22. Tiêu chí của một quy trình rotation đáng tin cậy

Một quy trình rotation tốt thường đáp ứng các tiêu chí sau:

- Secret có owner, nguồn phát hành, scope và inventory consumer rõ ràng.
- Mỗi lần thay đổi có version/generation riêng và metadata không chứa plaintext.
- Chiến lược overlap hoặc cutover phù hợp với khả năng provider.
- Cách phân phối và refresh được định nghĩa cho từng runtime.
- Ứng dụng có cơ chế reload hoặc rolling restart được kiểm thử.
- Consumer acknowledgment gắn với instance, environment và observed version.
- Xác minh end-to-end chứng minh kết nối mới dùng credential mới.
- Connection pool, client cache, worker và scheduled job được tính đến.
- Credential cũ chỉ bị revoke sau khi điều kiện an toàn đạt, trừ incident khẩn cấp.
- Certificate rotation bao gồm trust bundle, SAN, chain và mTLS khi áp dụng.
- Rollback và emergency rotation có quy trình riêng.
- Quyền create/read/distribute/revoke được phân tách và giới hạn.
- Secret không xuất hiện trong log, queue payload, ticket hoặc catalog.
- Audit ghi actor, version, consumer coverage, quyết định và kết quả.
- Dashboard theo dõi expiration, rotation age, acknowledgment, lỗi và consumer còn dùng version cũ.

Khi rotation được quản lý như một workflow end-to-end, đội nền tảng biết secret nào cần thay đổi và consumer nào phải cập nhật; ứng dụng có cách nhận và reload giá trị mới; owner có bằng chứng xác minh trước khi thu hồi credential cũ. Điều này giúp giảm thời gian credential tồn tại, tránh gián đoạn không cần thiết và bảo đảm IDP có thể vận hành bí mật, key và certificate theo vòng đời có kiểm soát.

