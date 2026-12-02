# Rotate credential: xoay vòng thông tin xác thực trong ứng phó sự cố

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích credential rotation và vai trò của nó trong ngăn chặn, khoanh vùng và phục hồi sau sự cố.
- Nhận diện các loại thông tin xác thực có thể bị lộ hoặc bị lạm dụng trong ứng dụng, cloud, mạng và chuỗi cung ứng.
- Xác định phạm vi ảnh hưởng, chủ sở hữu, nơi sử dụng và quyền hiệu lực của credential bị nghi ngờ.
- Lập thứ tự thu hồi và thay thế credential để hạn chế khả năng kẻ tấn công tiếp tục truy cập.
- Thực hiện xoay vòng an toàn cho mật khẩu, API key, token, secret, SSH key, chứng thư và danh tính dịch vụ.
- Kiểm chứng credential cũ không còn được chấp nhận, credential mới hoạt động đúng và không còn bản sao rủi ro.
- Ghi nhận bằng chứng, phối hợp với các đội liên quan và đưa bài học vào quản lý vòng đời bí mật.

## 2. Credential rotation là gì?

**Credential rotation (xoay vòng thông tin xác thực)** là quá trình thay thế một thông tin xác thực bằng thông tin mới, cập nhật các hệ thống sử dụng nó, thu hồi hoặc vô hiệu hóa giá trị cũ và xác minh quyền truy cập sau thay đổi.

Credential có thể chứng minh danh tính hoặc cho phép một chủ thể truy cập hệ thống. Ví dụ:

- Mật khẩu người dùng hoặc tài khoản quản trị.
- API key, access token, refresh token và client secret.
- Mật khẩu database, tài khoản dịch vụ và workload identity credential.
- Khóa SSH, khóa riêng của chứng thư và chứng thư máy.
- Khóa ký JWT, SAML signing certificate hoặc khóa mã hóa.
- Credential của CI/CD runner, package registry, cloud service principal và tài khoản nhà cung cấp.
- Recovery code, bootstrap secret và credential khẩn cấp.

Trong ứng phó sự cố, credential rotation nhằm cắt quyền truy cập mà kẻ tấn công có thể đã thu thập. Thay đổi một giá trị bí mật chỉ có tác dụng nếu tất cả bản sao và đường sử dụng cũ được xử lý. Nếu một API key bị lộ trong repository nhưng vẫn được chấp nhận ở gateway, hoặc một refresh token vẫn còn hiệu lực, nguy cơ truy cập trái phép vẫn tồn tại.

Credential rotation vì vậy bao gồm cả việc tìm kiếm, đánh giá phạm vi, thay thế, thu hồi, xác minh và giám sát. Đây là một phần của containment và recovery, đồng thời cần được phối hợp với điều tra để không làm mất bằng chứng quan trọng.

### 2.1. Phân biệt rotation, revocation và expiration

| Hoạt động | Ý nghĩa | Ví dụ |
|---|---|---|
| Rotation | Cấp giá trị mới và chuyển hệ thống sang dùng giá trị mới | Tạo API key mới, cập nhật secret store, sau đó vô hiệu hóa key cũ |
| Revocation | Hủy hiệu lực credential hoặc quyền đã cấp | Thu hồi refresh token, chứng thư hoặc API key |
| Expiration | Credential tự hết hiệu lực theo thời hạn | Access token ngắn hạn hết hạn |
| Disable / suspend | Tạm dừng khả năng sử dụng danh tính hoặc credential | Khóa tài khoản bị nghi ngờ trong lúc điều tra |
| Re-issue | Cấp lại credential sau khi xác minh chủ thể và quy trình | Cấp lại chứng thư máy sau khi thay khóa riêng |

Các hoạt động này có thể kết hợp. Trong sự cố nghiêm trọng, tổ chức có thể phải vô hiệu hóa ngay credential cũ trước khi hoàn tất cấp giá trị mới. Với dịch vụ cần duy trì liên tục, có thể triển khai credential mới theo giai đoạn rồi thu hồi credential cũ sau khi xác minh.

### 2.2. Khi nào cần xoay vòng credential?

- Credential bị đưa vào repository, log, ticket, chat hoặc artifact công khai.
- Nhân sự có quyền đặc biệt rời tổ chức hoặc đổi vai trò.
- Thiết bị, endpoint, workload hoặc nhà cung cấp bị xâm nhập.
- Có dấu hiệu đăng nhập bất thường hoặc sử dụng token từ nguồn lạ.
- Nhà cung cấp thông báo lộ dữ liệu, compromise hoặc yêu cầu thay credential.
- Khóa hoặc chứng thư sắp hết hạn hay không còn đáp ứng chính sách.
- Một hệ thống cũ dùng chung secret với nhiều dịch vụ.
- Sau khi phát hiện persistence hoặc lateral movement có thể đã làm lộ credential.
- Theo chu kỳ định kỳ dựa trên chính sách và mức độ rủi ro.

Không phải mọi lần xoay vòng định kỳ đều là ứng phó sự cố. Tuy nhiên, khi có dấu hiệu compromise, cần coi credential liên quan và các credential có thể đã bị tiếp cận là một phần của phạm vi điều tra.

## 3. Vai trò của credential trong đường tấn công

Credential thường tạo ra quan hệ tin cậy giữa người dùng, ứng dụng, dịch vụ và hạ tầng. Một bí mật bị lộ có thể mở đường tới nhiều tài sản nếu nó được dùng chung hoặc có quyền quá rộng.

### 3.1. Các điểm credential có thể xuất hiện

- Source code, file cấu hình, biến môi trường và manifest.
- Container image, build artifact, package và cache.
- CI/CD variable, runner, deployment agent và package registry.
- Secret manager, vault, KMS và hệ thống cấp phát certificate.
- Log ứng dụng, tracing, crash dump và telemetry.
- Database, cache, message broker và backup job.
- Máy trạm quản trị, jump host, bastion và công cụ remote access.
- Browser storage, mobile application và client configuration.
- SaaS integration, webhook, OAuth application và tài khoản nhà cung cấp.
- Script vận hành, scheduled task, notebook và tài liệu hướng dẫn.

Một credential có thể được sao chép qua nhiều hệ thống. Ví dụ, secret được lưu trong vault, được pipeline đọc, đưa vào biến môi trường của container và xuất hiện trong log debug. Xoay vòng chỉ ở vault không xóa các bản sao đã bị lộ.

### 3.2. Đánh giá quyền hiệu lực

Đối với mỗi credential, cần xác định:

- Danh tính hoặc principal tương ứng.
- Tài nguyên, API, tenant và môi trường có thể truy cập.
- Quyền trực tiếp và quyền kế thừa.
- Khả năng giả lập vai trò, cấp credential mới hoặc sửa policy.
- Thời hạn, audience, scope và điều kiện xác thực.
- Các workload hoặc người dùng đang phụ thuộc.
- Credential có dùng chung hoặc được nhúng trong artifact không.

Đừng chỉ nhìn tên credential hoặc role gán trực tiếp. Một service principal có thể đọc secret khác, assume role hoặc điều khiển pipeline, từ đó mở thêm đường truy cập.

### 3.3. Credential và blast radius

**Blast radius** là phạm vi tài sản và dữ liệu có thể bị ảnh hưởng khi một credential bị lạm dụng. Ưu tiên xử lý credential theo:

- Mức đặc quyền và khả năng cấp quyền tiếp.
- Số lượng hệ thống hoặc tenant mà credential truy cập.
- Mức nhạy cảm của dữ liệu.
- Exposure của dịch vụ và khả năng sử dụng từ Internet.
- Bằng chứng credential đã bị sử dụng trái phép.
- Khả năng tồn tại bản sao hoặc phiên đã được cấp trước đó.

Một khóa ký hoặc credential quản trị identity provider có thể ảnh hưởng rộng hơn mật khẩu của một tài khoản ứng dụng thông thường. Cần đánh giá cả khả năng tạo credential thay thế để tránh kẻ tấn công giữ được quyền sau khi credential ban đầu bị thu hồi.

## 4. Kích hoạt quy trình rotation trong incident response

### 4.1. Xác định trigger và mức độ khẩn cấp

Khi nhận thông tin credential có thể bị lộ, ghi lại:

- Nguồn phát hiện và thời điểm.
- Credential type, identifier và hệ thống phát hành.
- Tài khoản, workload hoặc ứng dụng liên quan.
- Dấu hiệu sử dụng trái phép và khoảng thời gian nghi ngờ.
- Tài sản, dữ liệu và tenant có thể bị ảnh hưởng.
- Trạng thái hiện tại: active, disabled, expired hay unknown.
- Người chịu trách nhiệm xử lý và kênh liên lạc sự cố.

Không đưa giá trị bí mật vào ticket, email hoặc báo cáo. Chỉ ghi identifier, fingerprint, secret version hoặc vị trí lưu an toàn theo chính sách.

### 4.2. Phối hợp containment và bảo toàn bằng chứng

Trước khi thay đổi, cân nhắc nhu cầu điều tra và mức độ nguy hiểm. Trong một số trường hợp, cần giữ log và metadata để xác định cách credential bị lộ. Tuy nhiên, nếu credential đang bị sử dụng để truy cập trái phép hoặc gây thiệt hại tiếp diễn, containment cần được ưu tiên theo quyết định của incident commander.

Các hành động phối hợp:

- Bảo toàn audit log, sign-in log, API usage và network telemetry.
- Ghi lại credential identifier, thời điểm cấp và thời điểm phát hiện.
- Thu thập thông tin về phiên, token, source IP, device và principal.
- Xác định hệ thống có thể tiếp tục cấp token hoặc credential mới.
- Cô lập endpoint hoặc workload bị nghi ngờ nếu cần.
- Phân công owner cho từng nhóm credential và dịch vụ phụ thuộc.
- Ghi lại ai phê duyệt việc disable, rotate và revoke.

Không trì hoãn thu hồi một credential nguy hiểm chỉ để hoàn thiện hồ sơ. Có thể ghi nhận thông tin cần thiết trước hoặc song song với containment theo playbook.

### 4.3. Chọn phương án xử lý

| Tình huống | Hành động ưu tiên |
|---|---|
| Credential bị lộ công khai và có thể sử dụng ngay | Disable hoặc revoke nhanh; cấp mới qua kênh an toàn |
| Credential đang được sử dụng trái phép | Contain, revoke phiên và credential; điều tra các hành động đã thực hiện |
| Credential dùng chung bởi nhiều dịch vụ | Xác định phụ thuộc, tạo credential riêng và chuyển từng consumer |
| Khóa ký hoặc khóa mã hóa có dấu hiệu compromise | Kích hoạt quy trình key compromise, đánh giá dữ liệu và token phụ thuộc |
| Credential chỉ có nguy cơ nhưng chưa có bằng chứng sử dụng | Đánh giá exposure, ưu tiên theo quyền và thay thế có kiểm soát |
| Credential của nhà cung cấp | Phối hợp qua kênh xác minh, thu hồi quyền tích hợp và kiểm tra dữ liệu chia sẻ |

Nếu không thể xác định chính xác phạm vi credential, mở rộng điều tra tới các secret cùng nguồn, cùng principal hoặc cùng thời gian bị tiếp cận.

## 5. Lập kế hoạch rotation an toàn

### 5.1. Lập danh sách credential và consumer

Một credential có thể được nhiều consumer sử dụng. Lập bảng liên kết:

| Trường | Nội dung |
|---|---|
| Credential ID | Mã định danh hoặc secret version |
| Credential type | Password, API key, token, SSH key, certificate hoặc signing key |
| Principal | User, service account, workload hoặc application |
| Issuer / provider | Hệ thống phát hành hoặc quản lý |
| Consumers | Ứng dụng, job, pipeline và dịch vụ sử dụng |
| Scope / privileges | Quyền và phạm vi truy cập |
| Storage locations | Vault, secret store, config hoặc deployment reference |
| Last used | Lần sử dụng gần nhất nếu có telemetry |
| Rotation method | Cách tạo và triển khai giá trị mới |
| Revocation method | Cách vô hiệu hóa giá trị cũ |
| Owner | Nhóm chịu trách nhiệm |
| Validation | Cách xác minh credential mới và cũ |

Dữ liệu về lần sử dụng gần nhất chỉ là tín hiệu. Một job theo tháng hoặc tài khoản khẩn cấp có thể không xuất hiện trong log gần đây nhưng vẫn là phụ thuộc hợp lệ.

### 5.2. Xác định thứ tự xử lý

Ưu tiên theo rủi ro và quan hệ phụ thuộc. Một thứ tự thường dùng:

1. Credential có bằng chứng đang bị lạm dụng hoặc cho phép truy cập quản trị rộng.
2. Credential dùng để quản lý identity provider, cloud control plane, vault hoặc KMS.
3. Credential có thể cấp hoặc giả lập credential khác.
4. Credential của CI/CD, registry, backup và công cụ quản trị endpoint.
5. Credential ứng dụng, database, message broker và dịch vụ tích hợp.
6. Credential người dùng, thiết bị và các tài khoản còn lại theo phạm vi sự cố.

Thứ tự cụ thể có thể thay đổi theo attack path. Nếu một credential ứng dụng bị lộ đang cho phép đọc secret quản trị, cần xử lý quan hệ đó ngay trong containment plan.

### 5.3. Lựa chọn chiến lược thay thế

Có hai cách triển khai phổ biến:

**Cutover nhanh:** tạo hoặc cấp lại credential, cập nhật consumer, vô hiệu hóa giá trị cũ trong một khoảng thời gian ngắn. Phù hợp khi credential đang bị lạm dụng hoặc dịch vụ có thể chuyển đổi tức thời.

**Overlap có kiểm soát:** tạo credential mới, cho phép song song trong thời gian ngắn, chuyển từng consumer, xác minh rồi thu hồi credential cũ. Phù hợp với dịch vụ cần duy trì liên tục, nhưng chỉ khi giá trị cũ chưa cần bị vô hiệu hóa khẩn cấp và rủi ro overlap được chấp nhận.

Không dùng overlap nếu credential cũ đang bị khai thác và việc duy trì nó sẽ tiếp tục cho phép truy cập trái phép. Trong trường hợp đó, cần containment hoặc chuyển dịch vụ sang danh tính mới theo phương án khẩn cấp.

### 5.4. Chuẩn bị rollback và phương án dự phòng

Trước khi thay đổi, xác định:

- Consumer nào có thể ngừng hoạt động nếu credential mới lỗi?
- Có thể khôi phục dịch vụ bằng credential khác đã được bảo vệ không?
- Credential cũ có được phép kích hoạt lại không?
- Có cách cô lập dịch vụ trong khi sửa cấu hình không?
- Ai có quyền phê duyệt rollback?
- Điều kiện dừng và thời hạn overlap là gì?

Nếu credential cũ bị compromise, không đưa nó trở lại chỉ để rollback. Hãy rollback cấu hình ứng dụng hoặc chuyển sang credential dự phòng sạch đã được xác minh.

## 6. Quy trình rotation từ đầu tới cuối

### 6.1. Giai đoạn 1 — Mở change trong incident

- Gắn rotation vào incident ID và finding liên quan.
- Xác định credential, principal, consumer và phạm vi.
- Chỉ định người thực hiện và người phê duyệt.
- Ghi thời điểm bắt đầu, mức ưu tiên và tiêu chí thành công.
- Bảo toàn bằng chứng và audit log cần thiết.
- Thông báo các owner bị ảnh hưởng qua kênh ứng phó đã xác minh.

### 6.2. Giai đoạn 2 — Tạo credential mới an toàn

- Tạo giá trị mới bằng hệ thống phát hành đáng tin cậy.
- Ưu tiên secret ngẫu nhiên đủ mạnh, credential ngắn hạn hoặc workload identity khi phù hợp.
- Giới hạn scope, audience, quyền và thời hạn.
- Gắn credential với principal và môi trường cụ thể.
- Lưu trực tiếp vào secret manager hoặc vault được phê duyệt.
- Bảo vệ quyền đọc và ghi secret.
- Không hiển thị giá trị trong log, terminal history, ticket hoặc chat.

Nếu hệ thống hỗ trợ versioning, gắn giá trị mới với version riêng để có thể theo dõi consumer đang dùng phiên bản nào.

### 6.3. Giai đoạn 3 — Cập nhật consumer

- Cập nhật secret reference hoặc cấu hình để dùng version mới.
- Triển khai theo từng consumer hoặc nhóm workload.
- Khởi tạo lại connection pool hoặc process cache khi cần.
- Kiểm tra health check, authentication và chức năng nghiệp vụ.
- Theo dõi lỗi xác thực, timeout và retry.
- Xác nhận mọi consumer quan trọng đã chuyển sang credential mới.

Không giả định ứng dụng đọc lại secret ngay sau khi cập nhật vault. Một số runtime chỉ đọc secret lúc khởi động, giữ trong memory hoặc cache ở sidecar. Cần xác định cơ chế reload và thời gian hiệu lực thực tế.

### 6.4. Giai đoạn 4 — Thu hồi credential cũ

Sau khi consumer đã chuyển, hoặc ngay lập tức theo containment plan:

- Disable hoặc revoke credential cũ tại hệ thống phát hành.
- Thu hồi refresh token, session hoặc grant liên quan.
- Xóa key khỏi allowlist và policy.
- Xóa bản sao trong secret store, config, CI/CD variable và cache theo quy trình.
- Xác minh không còn consumer hợp lệ nào cần giá trị cũ.
- Ghi thời điểm revoke và kết quả từ provider.

Với credential đang bị lạm dụng, revoke có thể phải diễn ra trước khi hoàn tất chuyển đổi. Khi đó, chuẩn bị phương án vận hành để giảm tác động tới dịch vụ hợp lệ.

### 6.5. Giai đoạn 5 — Xác minh và giám sát

- Xác minh credential mới xác thực được từ đúng consumer.
- Xác minh credential cũ bị từ chối.
- Kiểm tra token hoặc session đã cấp trước đó có còn hiệu lực không.
- Theo dõi lỗi xác thực và hoạt động bất thường.
- Kiểm tra mọi môi trường, replica, region và disaster recovery site.
- Quét nơi lưu trữ được phép để tìm tham chiếu cũ.
- Cập nhật inventory, incident record và rotation evidence.

### 6.6. Giai đoạn 6 — Đóng rotation

Chỉ đánh dấu hoàn tất khi:

- Credential mới đã được cấp và lưu đúng nơi.
- Consumer thuộc phạm vi đã chuyển hoặc được xử lý theo quyết định.
- Credential cũ đã bị vô hiệu hóa hoặc có lý do ngoại lệ rõ.
- Session, token, grant và bản sao liên quan đã được xử lý.
- Chức năng nghiệp vụ và health check đạt yêu cầu.
- Audit log và bằng chứng đã được lưu.
- Owner và incident commander chấp nhận trạng thái còn lại.

## 7. Xoay vòng theo từng loại credential

### 7.1. Mật khẩu người dùng và tài khoản quản trị

- Reset mật khẩu qua quy trình xác minh danh tính.
- Thu hồi phiên đang hoạt động và refresh token theo khả năng của identity provider.
- Kiểm tra MFA factor, recovery code và phương thức khôi phục.
- Xem xét thiết bị hoặc ứng dụng có thể lưu mật khẩu.
- Kiểm tra đăng nhập gần đây, MFA fatigue và thay đổi bảo mật tài khoản.
- Đối với tài khoản đặc quyền, xác minh quyền được cấp và tài khoản break-glass liên quan.
- Bảo đảm người dùng đặt mật khẩu mới qua kênh an toàn.

Đổi mật khẩu không nhất thiết thu hồi mọi session. Một số hệ thống duy trì cookie hoặc token đến khi hết hạn. Cần dùng chức năng revoke session hoặc token riêng và xác minh chính sách của nền tảng.

### 7.2. API key và client secret

- Xác định key ID, owner, scope và mọi consumer.
- Tạo key mới với quyền tối thiểu.
- Cập nhật secret reference trong vault và ứng dụng.
- Kiểm thử request từ đúng client.
- Thu hồi key cũ ở API gateway hoặc provider.
- Kiểm tra log sử dụng key cũ sau thời điểm revoke.
- Xóa key khỏi source, artifact, CI/CD và tài liệu.
- Nếu key bị lộ, rà soát API call, dữ liệu truy cập và tài nguyên bị thay đổi.

Không gửi API key mới qua email hoặc chat thông thường. Dùng secret manager hoặc kênh cấp phát có xác thực và audit.

### 7.3. Access token và refresh token

Access token ngắn hạn có thể tự hết hạn, nhưng điều đó không có nghĩa mọi token đã phát hành đều bị thu hồi ngay. Cần xác định:

- Token là opaque hay self-contained JWT.
- Thời hạn, audience, scope và issuer.
- Có token introspection hoặc revocation endpoint không?
- Refresh token có rotation và reuse detection không?
- Có session hoặc grant trung tâm để revoke không?
- Resource server có cache khóa hoặc trạng thái token không?

Khi refresh token bị nghi ngờ, thu hồi token family hoặc grant liên quan theo khả năng của identity provider. Với JWT đã phát hành, cân nhắc thời hạn còn lại, denylist, key rotation hoặc policy versioning tùy kiến trúc. Thay signing key có thể ảnh hưởng diện rộng và cần phối hợp phát hành, phân phối JWKS và validation.

### 7.4. SSH key và credential truy cập máy chủ

- Xác định public key được cài trên user account, authorized_keys, bastion và automation.
- Tạo cặp khóa mới trên thiết bị hoặc hệ thống được quản lý.
- Cập nhật secret store và agent sử dụng khóa.
- Gỡ public key cũ khỏi mọi máy chủ, repository deploy key và hệ thống quản trị.
- Kiểm tra authorized principals, certificate authority và SSH certificate nếu dùng.
- Thu hồi hoặc thay SSH certificate theo quy trình CA.
- Rà soát log SSH, sudo và hoạt động sau đăng nhập.

Không chỉ xóa private key khỏi máy nguồn. Public key cũ vẫn có thể được tin cậy trên nhiều máy đích.

### 7.5. Chứng thư máy và khóa riêng

- Xác định certificate serial, thumbprint, SAN, issuer và hệ thống đang cài.
- Tạo private key mới trong thiết bị hoặc HSM được bảo vệ.
- Yêu cầu cấp chứng thư mới và cập nhật binding.
- Kiểm thử TLS, mTLS và trust chain.
- Thu hồi chứng thư cũ khi cần và cập nhật CRL/OCSP hoặc trust store theo kiến trúc.
- Xác minh không còn endpoint dùng private key cũ.
- Bảo toàn log cấp phát và sự kiện sử dụng.

Nếu private key CA hoặc intermediate CA bị compromise, không xử lý như một certificate máy thông thường. Kích hoạt quy trình key compromise của PKI, đánh giá chuỗi chứng thư phụ thuộc và phối hợp các bên tin cậy.

### 7.6. Cloud credential và workload identity

- Xác định IAM user, access key, service principal, managed identity và role trust.
- Tìm các key đang hoạt động và thời điểm sử dụng gần nhất.
- Tạo danh tính hoặc credential thay thế với scope tối thiểu.
- Cập nhật workload, deployment, function và automation.
- Thu hồi access key, session hoặc role trust cũ.
- Rà soát policy có thể cho phép principal tạo credential mới.
- Kiểm tra cloud audit về API call, role assumption và thay đổi tài nguyên.

Ưu tiên workload identity hoặc credential ngắn hạn thay cho access key dài hạn nếu nền tảng hỗ trợ. Không tạo một credential quản trị rộng mới chỉ để thay thế một credential cũ có quyền quá lớn.

### 7.7. Database, message broker và service account

- Xác định ứng dụng, job và replica dùng tài khoản.
- Tạo credential mới hoặc principal riêng theo dịch vụ.
- Cập nhật secret reference và connection pool.
- Kiểm tra read/write permission và schema access.
- Thu hồi password hoặc key cũ.
- Kiểm tra backup, migration, report và tác vụ định kỳ.
- Xác minh consumer không còn dùng credential cũ.

Nếu database hỗ trợ nhiều principal, có thể tạo tài khoản thay thế và chuyển từng consumer. Nếu chỉ có một tài khoản dùng chung, cần lập kế hoạch thay đổi để tránh gián đoạn và sau đó tách danh tính theo workload.

### 7.8. Khóa ký, khóa mã hóa và KMS

Khóa ký và khóa mã hóa có vai trò khác nhau:

- **Signing key:** xác thực nguồn gốc hoặc tính toàn vẹn của token, artifact hay thông điệp.
- **Encryption key:** bảo vệ tính bí mật của dữ liệu.
- **KEK / wrapping key:** bảo vệ khóa dữ liệu hoặc khóa khác.

Khi nghi ngờ compromise:

- Xác định mục đích, key version, thuật toán và dữ liệu phụ thuộc.
- Đánh giá khả năng giả mạo chữ ký, giải mã dữ liệu hoặc tạo credential mới.
- Tạo key version mới theo quy trình KMS/HSM.
- Cập nhật signer, verifier, encryption client và key reference.
- Xác định dữ liệu cần re-encrypt hoặc chữ ký cần xác minh lại.
- Thu hồi hoặc disable key cũ theo kế hoạch.
- Bảo toàn audit log và kiểm soát quyền quản trị KMS.

Không xóa key cũ trước khi xác định nhu cầu giải mã dữ liệu lịch sử hoặc xác minh chữ ký. Nếu key bị compromise, giữ khả năng phục hồi phải đi cùng biện pháp ngăn sử dụng trái phép và quyết định của người chịu trách nhiệm.

## 8. Thu hồi session, token và persistence liên quan

Xoay vòng credential không đảm bảo kẻ tấn công mất quyền nếu họ đã tạo session, token, khóa phụ hoặc cơ chế truy cập khác.

Cần rà soát:

- Web session và cookie đăng nhập.
- Refresh token, OAuth grant và device authorization.
- SSH session và certificate.
- API key phụ hoặc credential mới được tạo.
- Access key trong cloud account và role trust.
- Tài khoản mới, group membership và MFA factor lạ.
- Webhook, app password, personal access token và integration token.
- Scheduled task, service, runner hoặc workload mới.
- Recovery method và email/phone đã bị thay đổi.

Nếu credential có quyền tạo credential khác, kiểm tra mọi credential được cấp trong khoảng thời gian nghi ngờ. Thu hồi các phiên hoặc quyền được tạo bởi principal bị compromise theo phạm vi đã xác minh.

## 9. Bảo vệ secret trong quá trình rotation

### 9.1. Kênh tạo và phân phối

- Dùng secret manager, vault hoặc hệ thống cấp phát được phê duyệt.
- Hạn chế người và workload có quyền đọc giá trị mới.
- Không đặt secret trong command line, shell history hoặc log.
- Tránh lưu secret trong file tạm, clipboard hoặc ticket.
- Dùng kênh xác thực và audit khi cấp cho bên thứ ba.
- Giới hạn thời gian tồn tại và số lần đọc khi nền tảng hỗ trợ.

### 9.2. Tìm và loại bỏ bản sao

Sau khi thay credential, kiểm tra các vị trí được phép:

- Repository và lịch sử commit.
- Build artifact, container image và package.
- CI/CD variables, runner cache và deployment logs.
- File cấu hình, environment variable và secret mount.
- Log, tracing, crash dump và backup.
- Script, notebook, tài liệu và hệ thống ticket.
- Máy trạm, bastion và automation host.

Nếu credential từng được commit vào repository, xóa file ở commit mới không làm mất giá trị trong lịch sử. Cần thu hồi credential trước, sau đó xử lý lịch sử và bản sao theo quy trình quản lý mã nguồn.

### 9.3. Secret scanning và ngăn tái xuất hiện

- Bật secret scanning trong pull request và repository.
- Quét artifact và image trước khi phát hành.
- Cảnh báo khi credential xuất hiện trong log hoặc tài liệu.
- Dùng pre-commit hoặc policy kiểm tra theo khả năng của nền tảng.
- Giới hạn quyền đọc repository và artifact.
- Dùng credential ngắn hạn, cấp động và workload identity khi phù hợp.
- Ghi nhận nguồn lộ để sửa quy trình tạo, lưu và phân phối secret.

## 10. Kiểm chứng rotation

### 10.1. Kiểm tra credential mới

- Consumer hợp lệ có thể xác thực.
- Quyền mới đúng scope và không rộng hơn cần thiết.
- Mọi region, replica và môi trường đã cập nhật.
- Job định kỳ, failover và disaster recovery hoạt động.
- Log xác thực thể hiện principal và secret version mong đợi.
- Không có secret mới xuất hiện trong log hoặc output không bảo vệ.

### 10.2. Kiểm tra credential cũ

- Provider xác nhận credential cũ đã disabled hoặc revoked.
- Thử xác thực bằng giá trị cũ trong môi trường kiểm thử an toàn hoặc dùng trạng thái provider để xác minh.
- Kiểm tra token/session đã phát hành trước đó theo cơ chế revoke.
- Theo dõi request sử dụng key ID hoặc principal cũ.
- Xác nhận không còn consumer hợp lệ phụ thuộc credential cũ.
- Kiểm tra bản sao trong artifact và secret store đã được xử lý.

Không đưa credential thật vào command history hoặc tài liệu kiểm thử để xác nhận nó bị từ chối. Dùng công cụ quản lý, trạng thái provider hoặc test harness an toàn.

### 10.3. Kiểm tra hoạt động sau rotation

Theo dõi:

- Tỷ lệ lỗi authentication và authorization.
- Kết nối database, API và broker.
- Lỗi refresh token, session và certificate validation.
- Workload restart hoặc crash do không đọc được secret.
- API call từ principal cũ.
- Credential mới được sử dụng từ nguồn không dự kiến.
- Hoạt động quản trị hoặc tạo credential tiếp theo.

Giám sát cần kéo dài đủ để bao phủ job theo lịch và chu kỳ vận hành. Một lần health check thành công ngay sau thay đổi chưa chứng minh mọi consumer đã chuyển.

## 11. Điều phối, thông báo và xử lý gián đoạn

### 11.1. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Incident commander | Quyết định ưu tiên, containment và chấp nhận rủi ro |
| Security / SOC | Đánh giá dấu hiệu lạm dụng, thu thập bằng chứng và theo dõi |
| IAM / PKI / Cloud team | Thu hồi và cấp credential ở nền tảng quản lý |
| Application owner | Cập nhật consumer, kiểm thử và xác nhận nghiệp vụ |
| Platform / SRE | Điều phối rollout, health check và rollback |
| Vendor / partner owner | Phối hợp thay credential và xác nhận tích hợp bên ngoài |
| Evidence custodian | Lưu bằng chứng, audit trail và quyết định |

Một người có thể đảm nhiệm nhiều vai trò ở đội nhỏ, nhưng quyết định và người thực hiện cần được ghi nhận.

### 11.2. Thông báo an toàn

- Thông báo phạm vi và thời gian thay đổi cho owner cần thiết.
- Dùng kênh liên lạc sự cố đã xác minh.
- Không gửi secret mới hoặc giá trị cũ trong thông báo.
- Cung cấp secret reference, version và hướng dẫn lấy qua vault.
- Nêu rõ hành động cần thực hiện, deadline và người hỗ trợ.
- Thông báo nhà cung cấp qua contact đã xác minh, không dùng thông tin liên hệ có thể đã bị chiếm.

### 11.3. Xử lý khi rotation gây lỗi

Nếu credential mới không hoạt động:

1. Xác định lỗi nằm ở cấp phát, quyền, secret reference, network hay consumer.
2. Kiểm tra version và thời điểm secret được tải.
3. Kiểm tra scope, audience, certificate chain hoặc policy.
4. Kiểm tra connection pool, cache và process chưa reload.
5. Cô lập consumer lỗi nếu có nguy cơ tiếp tục dùng credential compromise.
6. Dùng credential dự phòng sạch hoặc sửa cấu hình theo phê duyệt.
7. Không kích hoạt lại credential cũ đã bị lộ.
8. Ghi nhận tác động, thời gian gián đoạn và phương án khôi phục.

## 12. Ví dụ thực tế: API key bị lộ trong pipeline

Một pipeline triển khai dùng API key có quyền quản trị một nhóm dịch vụ. Key xuất hiện trong log debug của một job và có khả năng đã được người không có thẩm quyền xem.

Đội ứng phó xác định:

- Key ID và principal liên quan.
- Các pipeline, repository và môi trường sử dụng key.
- Quyền API và tài nguyên mà key có thể truy cập.
- Thời gian log được tạo và ai có quyền xem artifact.
- Các API call trong khoảng thời gian nghi ngờ.

Kế hoạch xử lý:

1. Bảo toàn log, metadata job và audit API.
2. Disable key cũ theo containment plan nếu có nguy cơ sử dụng trái phép.
3. Tạo principal hoặc key mới với scope chỉ cho phép triển khai dịch vụ cần thiết.
4. Lưu key mới trong secret manager và cập nhật pipeline reference.
5. Chạy job kiểm thử với quyền giới hạn và xác nhận deployment thành công.
6. Thu hồi key cũ tại API provider và xác minh trạng thái revoked.
7. Thu hồi session hoặc token phát sinh từ principal cũ nếu có.
8. Xóa log/artifact chứa giá trị bí mật theo quy trình lưu bằng chứng; giới hạn quyền truy cập trước khi xử lý retention.
9. Kiểm tra các repository, runner và pipeline khác có dùng cùng key.
10. Bật secret scanning và sửa cấu hình log để không ghi credential.
11. Theo dõi API call từ key cũ và các hoạt động tạo credential mới.
12. Đóng rotation khi mọi consumer đã chuyển và có bằng chứng xác minh.

Kết quả mong đợi là pipeline hoạt động bằng principal giới hạn, key cũ không còn được chấp nhận, bản sao lộ được bảo vệ và các hành động trước đó đã được đánh giá.

## 13. Chỉ số và hồ sơ rotation

### 13.1. Chỉ số theo dõi

| Chỉ số | Ý nghĩa |
|---|---|
| Time to revoke | Thời gian từ khi xác nhận nguy cơ tới khi credential cũ bị vô hiệu hóa |
| Rotation completion time | Thời gian hoàn tất chuyển consumer sang credential mới |
| Consumer coverage | Tỷ lệ consumer trong phạm vi đã được xác định và cập nhật |
| Old credential rejection | Tỷ lệ hoặc trạng thái xác minh credential cũ không còn hiệu lực |
| Authentication error rate | Mức lỗi xác thực sau thay đổi |
| Shared credential count | Số credential dùng chung giữa nhiều workload |
| Secret exposure recurrence | Số lần secret xuất hiện lại trong source, log hoặc artifact |
| Exception age | Thời gian credential cũ còn ngoại lệ |
| Verification coverage | Tỷ lệ rotation có bằng chứng xác minh |

Theo dõi theo credential type và mức độ quan trọng. Một rotation nhanh nhưng không bao phủ mọi consumer có thể tạo cảm giác hoàn tất sai.

### 13.2. Hồ sơ rotation

Ghi lại:

- Incident ID và Finding ID.
- Credential ID hoặc secret version, không ghi giá trị bí mật.
- Principal, issuer và owner.
- Consumer và phạm vi tài sản.
- Lý do và thời điểm rotation.
- Thời điểm cấp mới, triển khai và revoke.
- Người thực hiện, người phê duyệt và kết quả.
- Kiểm tra session/token và credential cũ.
- Lỗi hoặc gián đoạn phát sinh.
- Ngoại lệ, biện pháp giảm thiểu và ngày hết hạn.
- Bằng chứng audit và xác minh.

## 14. Checklist rotate credential trong ứng phó sự cố

- [ ] Đã xác định nguồn, thời điểm và mức độ nghi ngờ compromise.
- [ ] Đã ghi credential identifier mà không lưu giá trị bí mật.
- [ ] Đã xác định principal, scope, quyền kế thừa và consumer.
- [ ] Đã liên kết credential với tài sản và attack path có thể bị ảnh hưởng.
- [ ] Đã bảo toàn audit log và bằng chứng cần thiết.
- [ ] Có quyết định containment và thứ tự xử lý.
- [ ] Credential mới được tạo qua hệ thống đáng tin cậy và có quyền tối thiểu.
- [ ] Consumer đã được cập nhật và kiểm thử.
- [ ] Credential cũ đã bị revoke hoặc có ngoại lệ được phê duyệt.
- [ ] Session, refresh token, grant và credential phụ đã được rà soát.
- [ ] Bản sao trong repository, artifact, log và cache đã được xử lý.
- [ ] Các region, replica, job định kỳ và DR environment đã được kiểm tra.
- [ ] Credential cũ bị từ chối và credential mới hoạt động đúng.
- [ ] Giám sát sau rotation không phát hiện sử dụng trái phép tiếp diễn.
- [ ] Incident record và bằng chứng được cập nhật.

## 15. Bài tập tự kiểm tra

**Bài tập 1 — Secret dùng chung**

Một API key được dùng bởi ba service và hai pipeline. Key bị lộ trong log của một pipeline. Hãy xác định thông tin cần thu thập và cách giảm gián đoạn khi xoay vòng.

**Gợi ý:** kiểm kê consumer, quyền hiệu lực, log sử dụng, owner và môi trường. Nếu chưa có dấu hiệu lạm dụng và được incident commander chấp thuận, có thể tạo key mới, chuyển từng consumer và thu hồi key cũ theo thời hạn ngắn. Nếu đang bị lạm dụng, ưu tiên revoke và containment.

**Bài tập 2 — Refresh token bị lộ**

Một refresh token của tài khoản quản trị bị nghi ngờ đã bị sao chép. Hãy xác định các hành động cần thực hiện ngoài việc đổi mật khẩu.

**Gợi ý:** thu hồi token family hoặc grant, revoke session, kiểm tra thiết bị và MFA factor, xem xét access token đã cấp, audit API call và kiểm tra thay đổi tài khoản hoặc credential phụ.

**Bài tập 3 — Khóa ký bị compromise**

Một khóa ký token có dấu hiệu bị truy cập trái phép. Hãy phân tích tác động và xây dựng kế hoạch chuyển khóa.

**Gợi ý:** xác định issuer, verifier, token lifetime, JWKS cache, audience và hệ thống phụ thuộc. Cấp key mới, cập nhật signer/verifier, thu hồi hoặc chặn key cũ, xử lý token đã phát hành và kiểm tra khả năng giả mạo trong thời gian nghi ngờ.

## 16. Kết luận

Rotate credential là biện pháp containment quan trọng khi thông tin xác thực có thể đã bị lộ hoặc bị lạm dụng. Quy trình cần xác định phạm vi và quyền hiệu lực, bảo toàn bằng chứng, chọn thứ tự xử lý, cấp credential mới an toàn, cập nhật mọi consumer, thu hồi giá trị cũ và xử lý session hoặc token còn hiệu lực. Kiểm chứng cả credential mới lẫn cũ, theo dõi hoạt động sau thay đổi và giảm việc dùng chung secret giúp cắt đường truy cập của kẻ tấn công mà vẫn duy trì hoạt động nghiệp vụ.
