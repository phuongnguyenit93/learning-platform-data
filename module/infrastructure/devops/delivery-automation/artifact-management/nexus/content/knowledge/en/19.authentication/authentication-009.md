# Luân chuyển, thu hồi và kiểm chứng thông tin xác thực trong Nexus Repository

## 1. Vì sao credential rotation là một phần của vận hành Nexus?

Sonatype Nexus Repository đứng giữa pipeline build, developer, hệ thống triển khai và các upstream registry. Nhiều công cụ dùng credential để đọc hoặc publish artifact: Maven/Gradle, npm, Docker, NuGet, Ansible, Python, Terraform và HTTP client. Một credential bị lộ có thể cho phép tải package private, publish artifact giả, thay đổi dữ liệu hoặc truy cập hệ thống vượt phạm vi dự kiến.

Một nhóm vận hành có thể dùng chung một user/password lâu năm trong nhiều pipeline. Khi nhân sự chuyển nhóm, token bị commit vào Git hoặc vendor account bị thu hồi, nhóm cần biết chính xác:

- Credential nào đang được dùng?
- Nó thuộc user, service account hay token riêng của một format?
- Credential có quyền gì và còn được dùng ở đâu?
- Có thể tạo credential thay thế trước khi thu hồi credential cũ không?
- Cách xác nhận credential cũ đã mất hiệu lực và credential mới hoạt động đúng?
- Log nào chứng minh việc rotate/revoke mà không làm lộ bí mật?

Bài thuộc chương **Xác thực** trong module vận hành Sonatype Nexus Repository để quản lý và kiểm soát artifact trong chuỗi build/phát hành. Đề bài trực tiếp là **luân chuyển, thu hồi và kiểm chứng thông tin xác thực**.

Sau bài này, bạn có thể:

1. Phân biệt password, user token, format-specific token và service account token.
2. Chọn cơ chế credential phù hợp cho người dùng và workload automation.
3. Lập inventory để biết credential được sử dụng bởi pipeline/client nào.
4. Luân chuyển token/password theo từng consumer và cập nhật secret an toàn.
5. Thu hồi credential theo đúng scope, bao gồm token riêng của user và service account.
6. Phân biệt hành vi thu hồi theo Nexus version và repository format.
7. Kiểm chứng credential mới/cũ bằng request read/write có kiểm soát.
8. Xử lý incident credential lộ mà vẫn bảo toàn audit evidence và giảm downtime.

> Ví dụ hostname, username, role và token trong bài chỉ để minh họa. Nexus Repository có nhiều thế hệ tính năng token và hành vi reset khác nhau theo version, edition, format và authentication realm. Luôn kiểm tra version đang vận hành và API Reference tương ứng trước khi chạy thao tác thu hồi diện rộng. Không ghi token/password thực vào lệnh, log, manifest hoặc tài liệu học tập.

## 2. Các loại thông tin xác thực trong Nexus

### 2.1. Password của user

Password xác thực user local hoặc được xử lý thông qua identity provider/realm bên ngoài, tùy kiến trúc. User có thể có role và privilege để thao tác repository, Browse, quản trị hoặc dùng REST API.

Password thường có phạm vi rộng theo tất cả quyền được gán cho user. Dùng password cá nhân trong CI làm tăng rủi ro: pipeline có thể tiếp tục dùng credential sau khi người sở hữu đổi vai trò; secret có thể tồn tại trong nhiều project; khó phân biệt hành động của automation với hành động của người dùng.

Ưu tiên identity riêng cho từng workload và quyền tối thiểu. Nếu password user bị lộ, xử lý theo nguồn xác thực: đổi password trong Nexus local hoặc identity provider, vô hiệu hóa user/session theo khả năng hệ thống, rà soát token liên quan và kiểm tra log.

### 2.2. User token

Nexus hỗ trợ user token để client/tool có thể xác thực mà không phải lưu password tài khoản chính. User token gắn với một user và chịu ảnh hưởng từ quyền của user đó. Tính năng, cách tạo/hiển thị và reset token phụ thuộc realm, phiên bản và edition.

User token giảm việc phân phối password cá nhân cho công cụ, nhưng không biến user token thành danh tính workload độc lập. Nếu nhiều pipeline dùng cùng user token, việc rotate hoặc revoke có thể làm gián đoạn tất cả consumer dùng token đó.

Một số repository format có credential/token riêng được phát hành hoặc lưu theo cơ chế format. Khi reset user token, phạm vi tác động tới các token theo format đã thay đổi ở Nexus 3.99.0. Hãy phân biệt user token với format-specific token trước khi thao tác.

### 2.3. Format-specific token

Một số client có cơ chế credential riêng, ví dụ token/API key cho Docker, npm, NuGet, Conan, Hugging Face, OCI hoặc Terraform. Token có thể được tạo theo user và format, hoặc client dùng cơ chế khác như credential dạng Base64/username-password.

Không phải credential của mọi format đều được Nexus lưu theo cùng một cách. Tài liệu Sonatype nêu một số format dùng giá trị credential Base64, chẳng hạn Ansible Galaxy và Pub, không lưu như token phía Nexus theo cơ chế format-token reset. Với trường hợp đó, đổi password của user có thể là bước cần thiết để thu hồi credential được dẫn xuất từ password.

### 2.4. Service account token

Nexus Repository **3.97.0** giới thiệu Service Account Tokens trong các sản phẩm/edition được tài liệu hỗ trợ. Service account token là Bearer token có tên, gắn với role và có thể đặt ngày hết hạn. Đây là lựa chọn dành cho ứng dụng, automation và CI/CD, giúp tách danh tính của workload khỏi tài khoản cá nhân.

Để dùng service account token trên self-hosted, administrator cần bật Service Account Realm trong Security > Realms. Trên Nexus Repository Cloud, Sonatype quản lý realm. Khi token được tạo, giá trị chỉ hiển thị một lần; phải lưu vào secret manager ngay lúc cấp.

Token có thể xác thực bằng:
- Basic authentication: username là tên service account, password là token có tiền tố sat.
- Bearer authentication: Authorization header mang giá trị token, nếu format/client hỗ trợ.

Role gắn với service account quyết định quyền hiệu lực. Service account token không làm tăng quyền vượt role được gán. Tài liệu chính thức: https://help.sonatype.com/en/service-account-tokens.html

### 2.5. So sánh nhanh

| Loại credential | Danh tính | Phạm vi quyền | Cách rotate/revoke |
| --- | --- | --- | --- |
| User password | User | Theo role/user realm | Đổi tại Nexus hoặc identity provider; xem session và token liên quan |
| User token | User | Theo quyền user và cơ chế token | Reset/delete user token theo API/UI và phiên bản |
| Format-specific token | User + format | Theo cơ chế format/token | Reset riêng theo format từ bản hỗ trợ; hành vi tùy version |
| Service account token | Service account + role | Theo role gán cho service account | Tạo token thay thế, cập nhật consumer, revoke token cũ |
| Upstream credential | Identity trên hệ thống remote | Theo quyền upstream | Rotate ở upstream rồi cập nhật proxy secret trong Nexus |

## 3. Xác định Nexus version và capability trước khi rotate

### 3.1. Các mốc quan trọng

| Mốc | Thay đổi cần biết |
| --- | --- |
| Nexus Repository 3.97.0 | Service Account Tokens được giới thiệu trong các edition/deployment Sonatype liệt kê |
| Nexus Repository 3.99.0 | Reset user token cũng thu hồi format-specific tokens theo tài liệu hiện hành |
| Nexus Repository Pro 3.99.0 | Bulk reset user tokens cũng thu hồi format-specific tokens được hỗ trợ |
| Self-hosted trước 3.98.0 | Một số endpoint reset cũ chỉ xóa user token như hành vi delete, theo ghi chú API |
| Nexus Cloud | Một số realm được Sonatype quản lý; UI/API capability theo Cloud release |

Đừng suy diễn rằng một endpoint trong tài liệu mới sẽ có cùng tác động trên bản Nexus cũ. Tài liệu User Tokens và User Tokens API có ghi chú version cụ thể. Trước khi thực hiện, đối chiếu phiên bản:

- Phiên bản Nexus và edition.
- Self-hosted hay Cloud.
- Authentication realm của user: Nexus local, LDAP, SAML hoặc realm khác.
- Format token cần thu hồi.
- Token thuộc user hay service account.
- API endpoint và privilege cần thiết.
 
Tham khảo:
- https://help.sonatype.com/en/user-tokens.html
- https://help.sonatype.com/en/user-tokens-api.html
- https://help.sonatype.com/en/service-account-tokens.html
- https://help.sonatype.com/en/realms.html

### 3.2. Realm quyết định nguồn xác thực

Realm xác định Nexus lấy danh tính từ đâu. Một user có thể là local user hoặc được xác thực qua LDAP/SAML/external identity provider. Realm được quản lý trong phần Settings/Security theo phiên bản; Nexus Cloud có thể quản lý realm thay người vận hành.

Khi rotate password, thực hiện ở nơi authoritative:
- Local user: quản lý qua Nexus.
- LDAP/IdP: đổi hoặc disable identity tại hệ thống nguồn.
- Service account token: quản lý trong trang Service Account Tokens/API của Nexus.
- Upstream proxy credential: đổi ở remote registry/vendor rồi cập nhật Nexus proxy configuration.

Không đổi password trong Nexus nếu password được quản lý ở LDAP/IdP và không có quy trình đồng bộ phù hợp.

### 3.3. Không tắt toàn bộ active realms

Nexus cần realm để nhận diện user. Tài liệu Sonatype cảnh báo không xóa toàn bộ realm khỏi danh sách Active vì có thể khiến tất cả người dùng, kể cả administrator, mất quyền truy cập. Khi bật/tắt realm, kiểm tra tác động tới các luồng Maven/npm/Docker và UI/API. Không dùng thao tác realm như một cách thu hồi một token riêng lẻ.

## 4. Lập inventory credential trước khi thay đổi

### 4.1. Vì sao inventory quan trọng?

Nếu cùng một token được dùng ở mười pipeline, thu hồi token sẽ làm cả mười pipeline thất bại. Nếu không biết token nào nằm trong runner, Docker credential store, Maven settings hoặc secret manager, nhóm có thể tưởng đã rotate xong trong khi client cũ vẫn tiếp tục request.

Inventory nên mô tả credential mà không lưu giá trị bí mật.

| Trường | Ví dụ |
| --- | --- |
| Credential ID/name | ci-billing-read-2026 |
| Credential type | Service account token |
| Principal | ci-billing-reader |
| Nexus version | 3.97.x |
| Role | billing-artifact-read |
| Repository/format | Maven group và Raw downloads |
| Consumer | pipeline billing-release |
| Secret location | CI secret store / project variable |
| Created/expiry | ngày cấp và ngày hết hạn |
| Owner | team Platform |
| Last verified | ngày và kết quả test |
| Rotation window | thời gian dự kiến |
| Revocation status | active/revoked |

Không điền token thực hoặc password vào inventory. Secret ID/reference đủ để tìm credential trong hệ thống quản lý bí mật.

### 4.2. Tìm consumer

Kiểm tra cấu hình của:

- Maven/Gradle: settings.xml, Gradle properties và secret variables.
- npm: .npmrc và CI secret variables.
- Docker: credential helper/store, image build pipeline và Kubernetes imagePullSecrets.
- NuGet: NuGet.Config, credential provider và pipeline variables.
- Ansible/Python: ansible.cfg, pip config và keyring/secret store.
- Raw HTTP: script curl/wget, environment variables và deployment agent.
- Nexus REST API: automation script và integration account.
- Proxy remote: remote username/token được lưu trong cấu hình repository.

Tập trung tìm nơi tham chiếu secret, không in giá trị credential. Rà soát cả fork/pull request, template CI, runner dùng chung, cache, artifact pipeline và log cũ.

### 4.3. Gắn owner cho mỗi credential

Credential không có owner hoặc không có consumer rõ ràng là ứng viên cần điều tra. Không revoke ngay một token chỉ vì Last Used cũ: pipeline theo lịch tháng/quý hoặc tình huống DR có thể không chạy hàng tuần. Hãy đối chiếu lịch, run history, dependency và owner trước khi ngừng credential, trừ khi đây là incident cần thu hồi tức thời.

## 5. Quy trình luân chuyển an toàn

### 5.1. Rotation không gián đoạn

Với credential có thể tạo mới song song (ví dụ service account token hoặc user token replacement), quy trình nên theo thứ tự:

~~~mermaid
flowchart TD
  A["Inventory credential và consumer"] --> B["Tạo credential mới với quyền tối thiểu"]
  B --> C["Lưu vào secret manager"]
  C --> D["Cập nhật một consumer canary"]
  D --> E{"Read/write test đạt?"}
  E -->|"Không"| F["Giữ credential cũ; điều tra và sửa"]
  F --> D
  E -->|"Có"| G["Cập nhật các consumer còn lại"]
  G --> H["Theo dõi request và pipeline"]
  H --> I["Revoke credential cũ"]
  I --> J["Test credential cũ bị từ chối"]
  J --> K["Đóng inventory và lưu audit record"]
~~~

Các bước:

1. Xác nhận owner, consumer, scope và thời hạn thay đổi.
2. Tạo credential mới; giữ role/privilege đúng mức cần thiết.
3. Ghi secret mới vào secret manager, không gửi qua chat hoặc commit vào Git.
4. Cập nhật một consumer canary.
5. Chạy test đọc hoặc ghi tương ứng.
6. Cập nhật toàn bộ consumer còn lại và theo dõi log.
7. Chỉ revoke credential cũ sau khi xác nhận không còn consumer hợp lệ đang dùng.
8. Test credential cũ bị từ chối và credential mới vẫn hoạt động.
9. Ghi lại thời điểm, người thực hiện, token ID/name, consumer và kết quả.

### 5.2. Nếu credential đã lộ

Trong incident, ưu tiên containment:

1. Xác định loại credential và quyền tối đa của nó.
2. Revoke/disable nhanh nhất theo cơ chế hỗ trợ.
3. Tạo credential thay thế cho workload hợp lệ.
4. Cập nhật secret và xác nhận các pipeline cần thiết.
5. Rà soát request logs, audit events, artifact publish và quyền bị thay đổi.
6. Kiểm tra package/artifact đã publish trong thời gian bị lộ.
7. Thu hồi credential liên quan khác nếu có bằng chứng tái sử dụng hoặc cùng secret.
8. Bảo toàn log đã lọc secret và đóng incident theo quy trình.

Trong incident, không trì hoãn thu hồi chỉ để bảo đảm không có downtime. Nếu nghi credential có thể publish artifact giả, khóa đường ghi hoặc identity tương ứng ngay theo chính sách incident response.

### 5.3. Rotation và rollback

Rollback không có nghĩa khôi phục credential đã bị lộ. Nếu credential mới lỗi, có thể khôi phục config consumer tạm thời khi credential cũ vẫn còn an toàn và chưa bị revoke. Khi credential cũ bị lộ, không tái kích hoạt nó chỉ để pipeline xanh; sửa consumer và tạo credential mới khác.

## 6. Service account tokens từ Nexus 3.97.0

### 6.1. Điều kiện và realm

Service Account Tokens được giới thiệu trong Nexus Repository 3.97.0 ở các sản phẩm/edition Sonatype liệt kê. Với self-hosted, administrator bật **Service Account Realm** trong Security > Realms. Thao tác yêu cầu quyền quản lý realm. Trên Cloud, realm do Sonatype quản lý.

Không nhầm Service Account Realm với Docker Bearer Token Realm hoặc LDAP realm. Nó hỗ trợ cơ chế xác thực service account token.

### 6.2. Quyền quản lý token

Tài liệu hiện hành nêu các privilege:
- nx-sa-viewer: xem service account và token.
- nx-sa-admin: tạo, xem và revoke service account token.
- Người dùng tạo/quản lý token qua UI còn cần nx-roles-read để liệt kê role khi tạo.

Tạo token cần chọn tên, role và expiration. Các lựa chọn expiry được tài liệu nêu gồm 30 ngày, 60 ngày, 90 ngày, 1 năm hoặc Never. Hạn chế dùng Never expire; chọn thời hạn phù hợp với vòng đời workload và lịch rotation.

### 6.3. Tạo và lưu token

Trong UI, Settings > Security > Service Account Tokens:

1. Chọn Create Token.
2. Đặt tên mô tả workload, ví dụ ci-billing-publisher.
3. Chọn role đã được review.
4. Chọn thời hạn.
5. Ghi description không chứa secret.
6. Tạo token.
7. Sao chép giá trị hiển thị một lần và lưu ngay trong secret manager.

Giá trị token không thể xem lại sau khi đóng dialog. Nếu thất lạc, tạo token mới rồi revoke token cũ khi đã xác định consumer.

### 6.4. Dùng token với client

Basic auth:

~~~text
Username: ci-billing-publisher
Password: sat.<token-value>
~~~

Bearer auth, nếu format/client hỗ trợ:

~~~http
Authorization: Bearer sat.<token-value>
~~~

Không phải mọi client/format hỗ trợ Bearer. Phần lớn format dùng Basic với tên service account làm username và token làm password; kiểm tra tài liệu format-specific. Không đặt service account token vào NuGet API key field, --api-key hoặc X-NuGet-ApiKey. Dùng token làm password khi client NuGet xác thực Basic theo hướng dẫn Sonatype.

### 6.5. Theo dõi và revoke

Trang quản lý token có thể hiển thị tên, role, người tạo, ngày hết hạn và Last Used. Khi token hết hạn hoặc không còn cần thiết, revoke qua action menu. Tài liệu Sonatype nêu token revoked không còn xác thực được; audit events được tạo cho create/revoke và expiration cleanup. Cleanup task token hết hạn chạy hằng ngày theo mặc định; token Never expire không thuộc cleanup.

Token value không được hiển thị lại. Sau khi revoke, audit log là record lâu dài về token theo hướng dẫn hiện hành. Lưu metadata cần thiết (ID, tên, owner, thời điểm) trong change record nhưng không lưu token value.

## 7. User token và format-specific token: reset đúng phạm vi

### 7.1. Reset token cho một user

Tài liệu User Tokens hiện hành nêu từ Nexus Repository **3.99.0**, reset user token cũng thu hồi các format-specific tokens được hỗ trợ. Những token bị reset trở nên không hợp lệ. User token cần được tạo lại thủ công; format token replacement có thể được tạo lại khi user/client yêu cầu.

Reset user token không ảnh hưởng password hoặc service account tokens. Vì vậy, nếu credential bị lộ là service account token, thao tác reset user token không thu hồi được nó.

### 7.2. Reset token của một format cụ thể

Từ Nexus Repository **3.99.0**, API hỗ trợ reset token của user cho một format, giúp thu hồi token Docker/npm/NuGet/Hugging Face/OCI/Terraform/Conan mà không ảnh hưởng user token hoặc token của format khác.

Endpoint được tài liệu API công bố:

~~~http
DELETE /service/rest/v1/security/users/{userId}/{realm}/format-tokens/{format}
~~~

Path parameters gồm userId, realm và format. Với local user, realm có thể là NexusAuthenticatingRealm; với LDAP user, có thể là LdapRealm theo tài liệu. Giá trị realm ID và format hợp lệ cần lấy từ API Reference của phiên bản Nexus đang chạy.

Đây là thao tác thu hồi có ảnh hưởng. Trước khi gọi:
- Kiểm tra userId và realm chính xác.
- Xác nhận format cần reset.
- Xác định client nào phụ thuộc token đó.
- Có phương án lấy token replacement.
- Ghi change/incident ID và response status.
- Sau reset, xác minh token cũ không còn hoạt động.

### 7.3. Reset token cho tất cả user

API hiện hành có endpoint:

~~~http
DELETE /service/rest/v1/security/user-tokens
~~~

Từ Nexus Repository Pro **3.99.0**, operation này cũng revoke format-specific tokens được hỗ trợ của tất cả user. Trước bản này ở self-hosted, operation chỉ revoke user tokens. Nó không ảnh hưởng password hoặc service account tokens.

Đây là thao tác diện rộng có thể làm đứt pipeline, CLI build và automation. Chỉ dùng khi incident/policy yêu cầu và đã xác định rõ version/edition. Không đưa lệnh bulk reset vào routine rotation hàng ngày.

### 7.4. Các format dùng credential Base64 không bị reset như token

Tài liệu Sonatype ghi Ansible Galaxy và Pub dùng credential Base64 theo cơ chế không lưu token phía Nexus như các format-specific tokens. Reset user token/format token không tự thu hồi credential đó. Để vô hiệu hóa, cần đổi password user hoặc thực hiện biện pháp phù hợp với nguồn xác thực.

Đây là khác biệt quan trọng: cùng một user có thể có:
- Password.
- User token.
- Docker/npm/NuGet format token.
- Credential Base64 được tạo từ username/password.
- Service account token độc lập.

Một thao tác reset không nhất thiết thu hồi tất cả các credential trên.

Tham khảo chi tiết: https://help.sonatype.com/en/user-tokens.html và https://help.sonatype.com/en/user-tokens-api.html

## 8. Kiểm chứng credential sau rotation

### 8.1. Kiểm chứng theo hai chiều

Một test tốt cần chứng minh:
1. Credential mới xác thực được.
2. Credential mới chỉ có quyền được phép.
3. Credential cũ đã bị thu hồi.
4. Credential không bị rò trong output/log.
5. Các consumer hợp lệ đã chuyển sang credential mới.

Kiểm tra chỉ bằng login là chưa đủ. Một credential có thể xác thực thành công nhưng thiếu read/write privilege hoặc có quyền thừa.

### 8.2. Kiểm tra read

Dùng account read-only trên repository thử:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  "https://nexus.example.internal/repository/maven-public/"
~~~

URL ở đây là ví dụ. Endpoint có thể trả nội dung khác tùy đường dẫn. Dùng một asset cụ thể đã biết để test; không in credential. Kết quả mong muốn là consumer mới đọc được artifact trong phạm vi role.

### 8.3. Kiểm tra write

Với publisher, dùng artifact thử nghiệm và repository hosted lab. Ví dụ Raw upload:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --upload-file smoke-test.txt \
  "https://nexus.example.internal/repository/raw-staging/credential-rotation/smoke-test.txt"
~~~

Xác minh file được upload, sau đó xóa bằng operator/test cleanup identity riêng nếu policy cho phép. Publisher không cần delete privilege chỉ để chứng minh write.

### 8.4. Negative test

| Test | Identity/credential | Hành động | Kết quả mong muốn |
| --- | --- | --- | --- |
| A | Token mới read-only | GET artifact được phép | 200/response hợp lệ |
| B | Token mới read-only | Upload vào hosted | 403 hoặc bị từ chối |
| C | Token mới publisher | Upload vào hosted được giao | Thành công |
| D | Token cũ đã revoke | GET resource private | 401 |
| E | Token cũ đã revoke | Publish asset | 401 |
| F | Anonymous | GET artifact private | Bị từ chối |
| G | Publisher | Delete asset không được giao | Bị từ chối |

HTTP code cụ thể có thể khác do reverse proxy hoặc security policy. Hãy kiểm tra response và Nexus audit/access logs thay vì chỉ dựa một mã số.

### 8.5. Kiểm chứng từ client thật

Ngoài curl, chạy lệnh của hệ sinh thái đang dùng:
- Maven/Gradle: resolve dependency từ hosted/group đúng.
- npm: install từ group và publish vào hosted nếu role cho phép.
- Docker: login/pull/push trên endpoint tương ứng.
- NuGet: restore/push bằng credential provider.
- Ansible: cài collection từ Galaxy endpoint.
- Python: pip install từ Simple API endpoint.
- Raw: download/upload asset qua HTTP.

Client có thể cache credential hoặc dùng credential helper. Để xác minh token cũ, dùng profile/container/credential store sạch trong lab. Không xóa Docker credential hoặc secret đang được dùng bởi máy khác để tạo test.

## 9. Cập nhật secret trong CI/CD

### 9.1. Tách secret theo workload

Không nên có một biến NEXUS_TOKEN toàn cục cho mọi project nếu các project có quyền khác nhau. Dùng tên phản ánh workload và quyền:

~~~text
NEXUS_BILLING_READ_TOKEN
NEXUS_BILLING_PUBLISH_TOKEN
NEXUS_PLATFORM_IMAGE_PULL_TOKEN
NEXUS_RELEASE_OPERATOR_TOKEN
~~~

Tên biến chỉ là ví dụ. Mỗi secret cần owner, scope, expiry, môi trường và pipeline consumer rõ ràng.

### 9.2. Thứ tự rollout

1. Tạo credential mới.
2. Ghi vào secret store/environment mới.
3. Deploy canary job dùng credential mới.
4. Chạy restore/pull/download test.
5. Chạy publish smoke test trong repository staging.
6. Chuyển các pipeline còn lại.
7. Tìm log request từ credential cũ.
8. Revoke credential cũ.
9. Chạy negative test và theo dõi lỗi 401/403.
10. Đóng change và cập nhật inventory.

### 9.3. Không để secret xuất hiện trong pipeline output

Tránh:
- echo token hoặc in toàn bộ environment.
- shell trace quanh lệnh có biến secret.
- ghi token vào file trong workspace rồi đưa vào artifact.
- commit settings.xml, .npmrc, NuGet.Config hoặc .pypirc có password/token.
- lưu token trong Docker image layer.
- truyền secret qua command line nếu runner hiển thị process arguments.

Ưu tiên secret masking, credential helper và file tạm với permission giới hạn; xóa file tạm sau job. Cần nhớ masking không phải bảo đảm tuyệt đối: log encoded/transformed value có thể không được che đúng.

### 9.4. Cập nhật Kubernetes và runner

Credential pull image có thể nằm trong Kubernetes imagePullSecrets, secret manager hoặc service account integration. Khi rotate:
- Cập nhật Secret mới theo cơ chế GitOps/secret controller.
- Xác nhận namespace/workload sử dụng secret đúng.
- Restart/recreate pod khi cần để workload dùng cấu hình mới, theo chiến lược deployment.
- Không lưu token dạng rõ trong YAML Git.
- Kiểm tra node cache image: pod có thể chạy được do image cache dù credential mới sai. Test pull từ node/runner chưa có image hoặc image chưa cache trong lab.

## 10. Thu hồi theo tình huống

### 10.1. Nhân sự rời công ty

- Disable user ở nguồn identity phù hợp.
- Xem user token và format token đã cấp.
- Reset/revoke token nếu quy trình và Nexus version hỗ trợ.
- Kiểm tra service account token do user tạo hoặc quản lý.
- Thay các shared credentials mà user có thể biết.
- Rà soát role membership và audit event.

Disable LDAP/SAML identity không nhất thiết xóa mọi token đã cấp trong Nexus. Tài liệu Sonatype cảnh báo token có thể vẫn còn; cần revoke riêng theo cơ chế hỗ trợ.

### 10.2. Token bị commit vào Git

1. Revoke token ngay theo scope và loại token.
2. Không chỉ xóa dòng secret trong commit mới: lịch sử Git và fork/cache có thể còn.
3. Tìm các consumer đã dùng token và cấp token mới.
4. Kiểm tra access logs từ thời điểm token bắt đầu bị lộ.
5. Rà soát artifact publish, user/role changes và repository settings.
6. Dùng quy trình secret scanning và history cleanup theo policy.
7. Không ghi token đã lộ vào incident report; ghi token ID/name hoặc fingerprint không đủ để xác thực.

### 10.3. Credential của proxy upstream hết hạn

Nếu client đọc được cache nhưng cache miss thất bại, credential có thể nằm trong cấu hình remote proxy. Cần rotate tại upstream trước, cập nhật remote authentication trong Nexus, sau đó thử fetch một artifact chưa cache. Không rotate client consumer token nếu lỗi nằm ở Nexus-to-upstream.

### 10.4. Service account không còn owner

Nếu owner team giải thể hoặc job đã ngừng:
- Tìm Last Used, pipeline schedule, repository logs và owner thay thế.
- Xác minh token không được workload DR/rollback sử dụng.
- Tạo ticket decommission.
- Revoke token không còn cần thiết.
- Xóa hoặc disable service account theo lifecycle được hỗ trợ.
- Kiểm tra audit event và đóng inventory.

## 11. Audit trail và quan sát sau rotation

### 11.1. Những sự kiện cần lưu

| Sự kiện | Bằng chứng |
| --- | --- |
| Tạo token mới | Token name/ID, role, creator, expiry, change ID |
| Cập nhật secret | Secret reference/version, consumer, thời điểm |
| Test credential mới | Test identity, endpoint, action, status |
| Revoke token cũ | Token ID/name, người revoke, thời điểm |
| Kiểm tra token cũ | Request bị từ chối, status/log |
| Thay đổi role | Role diff và approval |
| Incident review | Request đáng ngờ, artifact bị ảnh hưởng, remediation |

Không log giá trị token/password. Chỉ lưu metadata định danh credential.

### 11.2. Quan sát dấu hiệu sau rotation

Theo dõi:
- Tăng lỗi 401 sau thời điểm thay đổi: consumer còn dùng secret cũ hoặc secret mới sai.
- Tăng 403: credential xác thực được nhưng role/privilege thiếu.
- Publish thất bại nhưng read thành công: role mới chỉ có read hoặc pipeline dùng nhầm endpoint.
- Cache hit hoạt động, cache miss lỗi: upstream credential/network.
- Một số runner thành công, số khác thất bại: secret chưa rollout đồng bộ hoặc credential helper cũ.
- Nhiều request từ token bị revoke: có client chưa cập nhật hoặc retry loop.

### 11.3. Phân biệt 401 và 403

401 thường biểu thị request chưa có credential hợp lệ hoặc token không hợp lệ/hết hạn/đã revoke. 403 thường biểu thị danh tính đã nhận diện nhưng không được phép thực hiện hành động. Tuy nhiên, reverse proxy, anonymous policy và security configuration có thể làm response khác nhau. Luôn đối chiếu logs cùng endpoint.

## 12. API và automation cho quản lý token

### 12.1. REST API cho service account token

Tài liệu Sonatype công bố các API service account token dưới path:

~~~text
/v1/security/service-account-tokens
~~~

Các phương thức được tài liệu hiện hành liệt kê gồm GET để đọc, POST để tạo và DELETE theo token ID để revoke. Permission tương ứng gồm service-accounts read/create/delete trong API reference. Payload và API path chi tiết cần lấy từ Nexus API Reference của đúng version.

Không hardcode token hoặc gọi API từ script không có guardrail. Automation cần:
- Kiểm tra token ID/account trước khi revoke.
- Kiểm tra role/expiry trước khi tạo.
- Dùng admin automation identity riêng với permission quản lý token.
- Có approval hoặc allowlist cho bulk operations.
- Lưu response/audit reference, không lưu secret.
- Thực hiện canary và negative verification.

### 12.2. User token API

Tài liệu API hiện hành có endpoint quản lý user token, gồm get/create/delete/reset. Có endpoint reset format-specific token từ Nexus 3.99.0 và delete toàn bộ user tokens với khác biệt hành vi theo edition/version.

Các API có thể yêu cầu realm ID cụ thể. Không copy một realm identifier từ môi trường khác. Dùng Available Realms/API Reference của instance và xác nhận userId chính xác trước thao tác.

### 12.3. Bulk operation nguy hiểm

Bulk revoke có thể tác động nhiều pipeline cùng lúc. Trước khi chạy:
1. Export inventory metadata (không export token value).
2. Phân loại user token, format token và service account token.
3. Xác định Nexus version/edition.
4. Lập danh sách consumer và owner.
5. Thông báo maintenance/incident theo quy trình tổ chức.
6. Tạo replacement credential nếu tình huống cho phép.
7. Revoke và đo số request bị từ chối.
8. Chạy test read/write và khôi phục dịch vụ.
9. Theo dõi audit logs và hoàn tất incident/change record.

## 13. Troubleshooting rotation và revoke

| Triệu chứng | Nguyên nhân cần kiểm tra | Bằng chứng |
| --- | --- | --- |
| Token mới trả 401 | Token copy sai, hết hạn, realm chưa active hoặc client auth scheme sai | Token metadata, realm, request format |
| Token mới trả 403 | Role thiếu privilege | Role assignment và endpoint permission |
| Token cũ vẫn dùng được | Chưa revoke đúng token/realm/format hoặc request đang dùng credential khác | Token inventory, client config và audit log |
| Pipeline cũ lỗi hàng loạt | Credential dùng chung đã bị revoke trước khi rollout | Consumer mapping, 401 logs |
| Password đổi nhưng pipeline vẫn chạy | Client dùng user/format token riêng | Inventory token và client config |
| Reset user token không ảnh hưởng service account | Hành vi đúng theo thiết kế | Token type và version docs |
| Format token không bị revoke | Nexus version/operation không hỗ trợ hoặc format dùng credential khác | Version, realm, format và API result |
| Ansible/Pub vẫn xác thực sau token reset | Credential dạng Base64 không phải Nexus stored format token | User password và client credential config |
| Token service account không hiển thị role | Manager thiếu nx-roles-read | UI/API permission |
| Không xem lại token value sau create | Token chỉ hiển thị một lần | Tạo token mới và revoke token cũ |
| Token revoked nhưng request vẫn đến | Client retry/cached secret hoặc dùng credential khác | Access logs, token ID, runner config |
| Docker image pull vẫn thành công sau revoke | Image đã có trong node cache hoặc anonymous access | Test trên node sạch, anonymous role |
| Upstream proxy cache hit được nhưng miss lỗi | Remote credential hết hạn | Proxy logs, upstream auth |
| 401 và 403 xen kẽ | Một số consumer đã đổi secret, một số chưa | Request identity, time, endpoint |

### 13.1. Runbook kiểm tra nhanh

1. Xác định request thất bại là client-to-Nexus hay Nexus-to-upstream.
2. Ghi Nexus version/edition và format.
3. Xác định loại credential, owner, realm, role và expiry.
4. Kiểm tra secret reference mà client thực sự đang dùng.
5. Xác nhận client gửi Basic hay Bearer theo format.
6. Kiểm tra trạng thái token: active, expired, revoked.
7. Kiểm tra permission trên repository/action.
8. Test credential mới trên canary.
9. Test credential cũ từ client sạch.
10. Đối chiếu audit/access log và hoàn tất inventory.

Không yêu cầu người dùng gửi token/password vào chat để debug. Chỉ cần token ID/name, timestamp, endpoint đã bỏ userinfo, loại authentication và HTTP status.

## 14. Bài thực hành: rotate service account token không gián đoạn

### 14.1. Bối cảnh lab

Một Nexus lab hỗ trợ Service Account Tokens. Có service account:

~~~text
ci-billing-reader
Role: billing-artifact-read
Consumer: billing-release pipeline
~~~

Pipeline có thể đọc Maven group và Raw download repository. Token cũ sắp hết hạn. Mục tiêu là tạo token mới, cập nhật secret, xác minh read-only, revoke token cũ và chứng minh token cũ không còn hoạt động.

### 14.2. Phần A — Inventory

Ghi:
- Nexus version/edition.
- Service Account Realm active hay không.
- Service account name, role và expiry.
- Token name/ID (không ghi token value).
- CI secret reference và consumer.
- Repository endpoint được phép đọc.
- Endpoint/operation mà identity không được phép ghi.

### 14.3. Phần B — Tạo token mới

Trong UI Service Account Tokens:
1. Create Token.
2. Tên mới thể hiện rotation, ví dụ billing-reader-2026q4.
3. Chọn đúng role billing-artifact-read.
4. Chọn expiry phù hợp.
5. Tạo token và lưu ngay vào secret manager.
6. Không copy token vào terminal history, ticket hoặc chat.

### 14.4. Phần C — Kiểm thử canary

Cập nhật một bản canary của pipeline dùng token mới. Thử GET một asset đã biết:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_SERVICE_ACCOUNT:$NEXUS_NEW_TOKEN" \
  "https://nexus.example.internal/repository/raw-downloads/releases/demo/1.0.0/manifest.json"
~~~

Sau đó thử upload vào repository staging nếu identity chỉ có read. Kết quả phải bị từ chối. Nếu upload thành công, role rộng hơn dự kiến; dừng rollout và sửa permission.

### 14.5. Phần D — Rollout và revoke

1. Cập nhật các consumer còn lại qua secret manager.
2. Chạy build/install/download test từ runner sạch.
3. Quan sát log để xác nhận token mới được dùng.
4. Revoke token cũ trong Service Account Tokens.
5. Kiểm tra metadata token cũ đã revoked.
6. Từ credential store/profile sạch, thử request bằng token cũ và xác nhận 401.
7. Lặp lại GET bằng token mới và xác nhận thành công.
8. Ghi audit reference, người thực hiện và thời gian.

Không xóa token cũ trước khi canary/consumer cần thiết đã chuyển, trừ khi đây là incident yêu cầu containment tức thời.

### 14.6. Phần E — Mô phỏng lỗi

Trong lab, lần lượt:
- Dùng token sai hoặc revoked để kiểm tra 401.
- Dùng identity read-only để upload và xác nhận từ chối.
- Gán role thiếu quyền read để phân biệt lỗi authentication và authorization.
- Đổi secret ở một pipeline nhưng không đổi pipeline khác, quan sát lỗi consumer cũ.
- Kiểm tra một máy có credential helper cũ và một runner sạch.
- Ghi nhận sự khác nhau giữa cache hit và request thực tới Nexus.

### 14.7. Phiếu bằng chứng

~~~text
Nexus version/edition:
Authentication realm:
Credential type:
Service account/user:
Token name/ID:
Role:
Expiry:
Secret manager reference:
Consumer pipelines:
Read test endpoint/result:
Write negative test/result:
Old token revoke timestamp:
Old token negative test:
New token positive test:
Audit event/reference:
401/403 observations:
Credential stores updated:
Owner/reviewer:
~~~

### 14.8. Checklist nghiệm thu

| Hạng mục | Bằng chứng đạt |
| --- | --- |
| Credential được phân loại | Password/user token/format token/service token |
| Version được xác minh | Đúng hành vi API và UI |
| Consumer inventory hoàn chỉnh | Owner, secret reference, expiry và usage |
| Credential mới có role phù hợp | Quyền tối thiểu |
| Secret được lưu an toàn | Không có value trong Git/log/chat |
| Canary thành công | Client thật truy cập được |
| Read/write được phân biệt | Read thành công, hành động ngoài quyền bị từ chối |
| Consumer đã rollout | Không còn pipeline dùng secret cũ hợp lệ |
| Token cũ đã revoke | Trạng thái/audit event |
| Negative verification | Token cũ trả lỗi xác thực từ client sạch |
| Secret rotation có owner | Lịch expiry/rotation và người chịu trách nhiệm |
| Logs an toàn | Không lưu Authorization/token/password |
| Rollback/incident plan | Có quy trình xử lý nếu consumer lỗi |

## 15. Câu hỏi tự đánh giá

1. User token khác service account token ở danh tính và mục đích như thế nào?
2. Vì sao không nên dùng password cá nhân trong CI/CD?
3. Service Account Tokens được giới thiệu từ mốc Nexus Repository nào?
4. Service Account Realm cần được cấu hình ra sao trên self-hosted?
5. Vì sao token service account chỉ hiển thị một lần và phải lưu ngay?
6. Basic và Bearer authentication dùng service account token như thế nào?
7. Reset user token từ Nexus 3.99.0 ảnh hưởng những format token nào?
8. Reset user token có thu hồi password hoặc service account token không?
9. Vì sao Ansible Galaxy/Pub credentials có thể cần đổi password thay vì chỉ reset format token?
10. Khi nào dùng reset format-specific token thay vì bulk reset tất cả token?
11. Vì sao credential cũ nên được revoke sau khi consumer đã chuyển sang token mới trong rotation thường lệ?
12. Trong incident token bị lộ, vì sao có thể phải revoke ngay dù pipeline đang chạy?
13. Làm thế nào phân biệt 401 do token bị revoke với 403 do thiếu permission?
14. Vì sao Docker pull thành công có thể không chứng minh token mới đúng nếu image đã cache?
15. Những dữ liệu nào nên đưa vào audit record và dữ liệu nào tuyệt đối không ghi?

**Tiêu chí hoàn thành:** người học lập inventory và phân loại được credential Nexus, chọn đúng phương thức rotate/revoke theo version, realm và format, cập nhật secret cho consumer theo quy trình canary, kiểm chứng cả quyền được phép lẫn hành động bị từ chối, xác nhận credential cũ không còn hiệu lực và lưu audit evidence mà không làm lộ bí mật.
