# Thu hồi, thay thế token và kiểm tra các pipeline chịu ảnh hưởng

Một user token của Maven Central thường được lưu trong secret store và được nhiều pipeline dùng để upload artifact. Khi token sắp hết hạn, bị lộ, người sở hữu rời nhóm hoặc quyền publish thay đổi, chỉ tạo token mới là chưa đủ: phải biết token cũ đang được dùng ở đâu, cập nhật từng nơi, xác minh luồng phát hành hoạt động rồi thu hồi thông tin xác thực cũ theo đúng mức độ khẩn cấp.

Bài học thuộc chương **Token xuất bản** của module `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL`. Nội dung hướng dẫn quản lý vòng đời token Central Publisher Portal, lập danh sách các pipeline phụ thuộc, thay thế credential an toàn và xác nhận không còn job nào sử dụng token đã thu hồi.

## 1. Hiểu token nào đang được quản lý

Central Publisher Portal yêu cầu **user token** để publish artifact. Token được tạo từ trang [User Tokens](https://central.sonatype.com/usertoken) và bao gồm một cặp credential: token username và token password. Khi tạo, Portal cho phép đặt tên hiển thị và thời hạn. Credential chỉ được hiển thị trong hộp thoại tạo token; sau khi đóng, người dùng không thể mở lại để đọc giá trị cũ. Vì vậy cần lưu ngay vào secret manager phù hợp.

Phân biệt các loại thông tin xác thực:

| Thành phần | Dùng cho | Có bị thay đổi khi xoay Central user token không? |
| --- | --- | --- |
| Central Portal user token username/password | Xác thực publisher khi upload, publish hoặc gọi Publisher API. | Có. Đây là đối tượng được thay thế/thu hồi trong bài này. |
| Mật khẩu đăng nhập Central Portal | Đăng nhập giao diện Portal. | Không. Xoay user token không đồng nghĩa đổi mật khẩu account. |
| GPG/PGP private key và passphrase | Ký artifact để xác minh nguồn gốc/toàn vẹn. | Không. Đây là cơ chế riêng; không đổi chỉ vì Central token bị xoay. |
| Maven server ID | Nối publishing plugin với credential trong `settings.xml`. | Thường giữ nguyên; phải bảo đảm ID khớp sau khi cập nhật credential. |
| Namespace permission | Quyền account được publish dưới namespace/groupId. | Không tự thay đổi khi tạo token mới. Cần quản lý riêng khi thay đổi thành viên/quyền. |

**Token không phải chữ ký artifact.** Nếu user token bị thu hồi, các artifact đã phát hành không bị xóa hoặc thay đổi; người tiêu thụ vẫn tải được release công khai. Điều bị ảnh hưởng là các thao tác publishing cần xác thực vào Central Portal.

Token cũng không phải credential đọc Maven Central thông thường. Maven Central cho phép người dùng tiêu thụ artifact công khai mà không cần Central publishing token. Không đưa publishing token vào ứng dụng runtime, file cấu hình thư viện hay package được phát hành.

## 2. Khi nào cần thu hồi hoặc thay thế token?

Các tình huống thường gặp:

- **Xoay định kỳ:** token gần hết hạn hoặc chính sách bảo mật yêu cầu thay theo chu kỳ.
- **Token bị lộ:** xuất hiện trong log, commit, issue, chat, file build hoặc biến môi trường bị dump.
- **Thay đổi nhân sự:** người sở hữu token rời nhóm, đổi vai trò hoặc không còn trách nhiệm release.
- **Thay đổi phạm vi sử dụng:** một token từng dùng chung cho nhiều dự án/pipeline cần được tách thành token riêng có tên và thời hạn rõ ràng.
- **Lỗi xác thực:** token hết hạn, bị thu hồi hoặc pipeline đang dùng credential cũ.
- **Sự cố account/quyền:** nghi ngờ account bị chiếm quyền, namespace permission thay đổi hoặc có deployment bất thường.

Chọn cách xử lý theo mức độ rủi ro:

| Tình huống | Trình tự phù hợp |
| --- | --- |
| Xoay theo kế hoạch, token cũ chưa có dấu hiệu lộ | Tạo token mới, cập nhật và kiểm thử các consumer, sau đó thu hồi token cũ. |
| Token sắp hết hạn | Tạo token thay thế trước ngày hết hạn; cập nhật và kiểm thử pipeline, không chờ job phát hành thất bại. |
| Token nghi bị lộ hoặc đã bị lộ | Thu hồi token bị ảnh hưởng ngay, sau đó tạo token mới và cập nhật consumer; không duy trì token cũ để dự phòng. |
| Người sở hữu token rời nhóm | Thu hồi token của họ, đồng thời rà soát membership và namespace permissions; cấp token cho account chịu trách nhiệm release mới. |
| Không biết token đang được dùng ở đâu | Kiểm kê secret references, log/audit và cấu hình trước khi xoay theo kế hoạch; nếu nghi lộ, ưu tiên thu hồi ngay rồi xử lý các pipeline bị gián đoạn. |

**Không giả định rằng tạo token mới sẽ tự động vô hiệu hóa token cũ.** Hãy quản lý từng token theo tên và trạng thái hiển thị trong Portal, đồng thời xác nhận token cũ đã được revoke hoặc hết hạn. Nếu giao diện không hiển thị hành động thu hồi cho token cần xử lý, liên hệ Central Support để được hướng dẫn; không dựa vào việc tạo token mới như bằng chứng token cũ đã mất hiệu lực.

## 3. Kiểm kê mọi nơi đang sử dụng token

Trước một đợt rotation có kế hoạch, xác định token đang được tham chiếu ở đâu. Không tìm bằng cách in toàn bộ giá trị secret ra log. Dùng tên secret, tên token, tên server ID và cấu hình tham chiếu để lập danh sách.

| Nơi lưu/tiêu thụ | Vị trí cần kiểm tra | Ví dụ thông tin cần ghi nhận |
| --- | --- | --- |
| GitHub Actions | Repository secrets, environment secrets, organization secrets, reusable workflow và action gọi release. | Secret name, repository/environment dùng nó, workflow và branch/tag trigger. |
| GitLab CI/CD | Project/group variables, protected/masked variables, runner variables và include template. | Variable key, project/group, protected status, environment scope. |
| Jenkins | Credentials Store, folder credentials, credential binding và shared library. | Credential ID, folder/job, credentials binding. |
| Azure DevOps | Pipeline variables, variable groups, secure files hoặc service configuration liên quan. | Variable group, pipeline, environment/approval. |
| Buildkite hoặc CI khác | Secret store, pipeline settings, agent environment và plugin configuration. | Secret key, pipeline, agent queue. |
| Máy phát hành của developer | `~/.m2/settings.xml`, `~/.gradle/gradle.properties`, JReleaser config hoặc secret manager cá nhân. | Đường dẫn cấu hình, server ID/property key, người sở hữu. |
| Publishing API client | Secret được dùng để tạo Authorization header. | Secret reference, API client, deployment job. |
| Script release dùng chung | Template, script, container image hoặc variable được inject lúc chạy. | Nơi định nghĩa và tất cả consumer của template. |

Một token có thể được chia sẻ bởi nhiều repository. Ví dụ, secret cấp organization của GitHub Actions có thể được nhiều workflow tham chiếu; đổi secret ở một nơi có thể ảnh hưởng nhiều dự án. Ngược lại, cùng một tên secret trong hai repository khác nhau có thể là hai giá trị độc lập. Phải ghi nhận phạm vi thật của secret trước khi cập nhật.

Nên lập inventory với các cột:

| Trường | Mục đích |
| --- | --- |
| Token display name | Đối chiếu token trong Central Portal. |
| Owner/account | Xác định tài khoản Portal phát hành token. |
| Expiration/status | Biết token còn hiệu lực trong bao lâu. |
| Secret reference | Tên key/credential ID trong từng hệ thống, không ghi giá trị. |
| Pipeline/project/environment | Xác định job nào cần cập nhật. |
| Last successful publish | Giúp ưu tiên pipeline đang hoạt động. |
| Responsible owner | Người xác nhận pipeline sau rotation. |
| Migration status | Chưa cập nhật, đã cập nhật, đã test, hoàn tất. |

Không lưu token username/password vào bảng inventory, ticket hoặc tài liệu runbook. Chỉ lưu tên token và đường dẫn tham chiếu đến secret được bảo vệ.

## 4. Rotation có kế hoạch: tạo token mới trước, thu hồi token cũ sau

Khi token cũ chưa bị lộ, có thể thực hiện rotation với khoảng thời gian chuyển tiếp ngắn để tránh gián đoạn:

1. **Chốt phạm vi:** xác định account Portal, token display name cũ, ngày hết hạn và toàn bộ pipeline sử dụng nó.
2. **Tạo token thay thế:** đăng nhập đúng Central Portal account, mở [User Tokens](https://central.sonatype.com/usertoken), chọn Generate User Token, đặt tên dễ nhận diện theo hệ thống/dự án/môi trường và chọn expiration phù hợp chính sách.
3. **Lưu credential một lần:** sao chép cả token username và token password ngay trong hộp thoại. Đưa chúng trực tiếp vào secret manager; không dán vào chat, ticket hoặc commit.
4. **Cập nhật consumer:** thay các secret reference hoặc credential value ở mọi pipeline và máy phát hành đã được kiểm kê.
5. **Kiểm tra cấu hình:** bảo đảm publishing client đọc đúng secret mới và server ID không bị thay đổi ngoài chủ đích.
6. **Xác minh từng pipeline:** chạy bước kiểm tra xác thực không làm thay đổi deployment hoặc chạy release test theo quy trình đã phê duyệt.
7. **Theo dõi release job:** xác nhận log không có lỗi authentication/authorization và deployment hợp lệ đi đến trạng thái mong muốn.
8. **Thu hồi token cũ:** trong trang User Tokens, xác định đúng token cũ theo display name và dùng hành động Revoke/Remove tương ứng nếu Portal hiển thị; xác nhận thao tác. Nếu không thấy điều khiển thu hồi, hỏi Central Support thay vì cho rằng token đã bị vô hiệu hóa.
9. **Kiểm tra sau thu hồi:** xác nhận token cũ không còn hoạt động và các pipeline đã chuyển sang token mới.
10. **Đóng rotation:** cập nhật inventory, ngày hết hạn mới, người chịu trách nhiệm và bằng chứng kiểm thử.

Portal chỉ cho xem credential khi tạo token; không thể lấy lại giá trị sau khi đóng hộp thoại. Vì vậy, nếu lưu sai hoặc mất token mới, tạo một token khác và xử lý token không còn cần dùng theo quy trình thu hồi.

Tài liệu Publisher API công khai mô tả xác thực và thao tác deployment, không cung cấp endpoint quản lý/thu hồi user token. Không dùng endpoint upload, status, publish hoặc drop deployment để thử thu hồi credential; quản lý token tại trang User Tokens hoặc nhờ Central Support hỗ trợ khi cần.

### Chọn tên token dễ quản lý

Tên nên giúp người quản trị nhận biết mục đích mà không tiết lộ thông tin bí mật. Ví dụ:

```text
acme-retry-client-github-actions-prod
acme-platform-release-jenkins
acme-sdk-release-local-maintainer
```

Không đặt tên chứa password, token, email cá nhân nhạy cảm hoặc nội dung secret. Nếu một token dùng chung cho nhiều pipeline, ghi rõ toàn bộ consumer trong inventory; tốt hơn là dùng token tách theo workload khi quy trình và giới hạn account cho phép.

## 5. Trường hợp khẩn cấp: token đã bị lộ hoặc nghi bị lộ

Khi token bị lộ, ưu tiên chặn khả năng sử dụng credential bị ảnh hưởng. Không chờ tất cả pipeline sẵn sàng hoặc chờ hoàn tất lịch rotation bình thường.

Trình tự ứng phó:

1. Xác định Central Portal account và token bị ảnh hưởng dựa trên display name/owner, không cần sao chép token vào ticket.
2. Revoke token bị lộ trong Central Portal; nếu không thể thao tác, liên hệ Central Support ngay và yêu cầu thu hồi credential.
3. Tạo token thay thế sau khi đã kiểm soát account, chọn tên/expiration phù hợp.
4. Cập nhật secret ở các pipeline release và máy phát hành có liên quan.
5. Kiểm tra deployment history trong Portal để tìm deployment không nhận diện được, trạng thái bất thường hoặc thời điểm không phù hợp.
6. Kiểm tra log CI, audit log tổ chức và lịch sử commit để xác định nguồn rò rỉ.
7. Xóa hoặc mask log/file chứa secret nếu hệ thống hỗ trợ; làm sạch commit theo chính sách repository, nhưng không coi việc xóa nội dung là đủ để thu hồi credential.
8. Kiểm tra các credential khác có cùng phạm vi lộ. Nếu password đăng nhập, GPG private key hoặc token dịch vụ khác cũng bị lộ, xử lý riêng từng loại.
9. Thông báo cho người chịu trách nhiệm bảo mật/release theo quy trình sự cố của tổ chức.

Nếu token bị lộ trong Git, secret vẫn có thể nằm trong lịch sử commit, fork, cache, log hoặc mirror. **Revoke token là hành động làm mất hiệu lực credential; xóa chuỗi khỏi file chỉ làm giảm khả năng nhìn thấy, không thể khôi phục tính bí mật của token đã công khai.**

Trong sự cố, không dùng token cũ làm phương án rollback. Nếu token bị lộ đã được revoke, pipeline phải dùng credential mới. Cũng cần kiểm tra deployment history: token publish bị lạm dụng có thể đã được dùng để gửi artifact ngoài dự kiến vào namespace mà account được quyền quản lý.

## 6. Cập nhật Maven, Publisher API và các hệ thống CI

### Maven settings.xml

Maven Central publishing plugin tham chiếu một server ID, ví dụ `central`, trong cấu hình `publishingServerId`. ID đó phải trùng với `<server><id>` trong Maven `settings.xml`.

```xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username><!-- Central token username từ secret store --></username>
            <password><!-- Central token password từ secret store --></password>
        </server>
    </servers>
</settings>
```

Ví dụ cấu hình plugin:

```xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
    </configuration>
</plugin>
```

Khi rotation, thường chỉ cần thay hai giá trị credential được inject vào server `central`; không cần đổi ID. Nếu đổi ID, phải cập nhật cả plugin và settings ở mọi pipeline. Không commit settings có credential thật vào source repository.

### Publisher API

Central Publisher API sử dụng user token để xác thực. Theo tài liệu Portal, cặp username/password được nối bằng dấu hai chấm rồi Base64-encode; giá trị được gửi trong header `Authorization: Bearer ...`. Base64 chỉ là encoding, không phải mã hóa bảo mật. Không lưu chuỗi Base64 trong source code hoặc log vì nó có thể dùng trực tiếp để xác thực.

Ví dụ luồng tạo header trong Bash, dùng biến môi trường được inject từ secret manager:

```bash
set +x
AUTH_B64="$(printf '%s:%s' "$CENTRAL_TOKEN_USERNAME" "$CENTRAL_TOKEN_PASSWORD" | base64 | tr -d '\r\n')"

curl --silent --show-error --fail \
  --request POST \
  --header "Authorization: Bearer $AUTH_B64" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$CENTRAL_DEPLOYMENT_ID"

unset AUTH_B64
```

Lệnh gọi status cần một deployment ID có thật và quyền truy cập tương ứng. Đây là phép kiểm tra trạng thái không upload bundle mới; không bật `--verbose` hoặc shell tracing khi làm việc với secret. Không dùng endpoint publish/drop để thử credential.

### GitHub Actions và CI khác

Cập nhật secret đúng phạm vi đã kiểm kê. Ví dụ với GitHub Actions:

- Nếu workflow đọc repository secret, thay giá trị tại repository Settings → Secrets and variables → Actions.
- Nếu dùng environment secret, cập nhật trong environment tương ứng và xác nhận release job thực sự chạy với environment đó.
- Nếu dùng organization secret, kiểm tra danh sách repository được phép truy cập secret.
- Nếu workflow dùng reusable workflow hoặc action chung, kiểm tra secret có được truyền qua `secrets: inherit` hoặc mapping tường minh hay không.

Với GitLab, Jenkins, Azure DevOps, Buildkite và công cụ khác, cập nhật đúng variable/credential ID trong hệ thống secret tương ứng. Tên biến là quy ước của dự án/plugin, không có một tên chung áp dụng cho mọi tích hợp Gradle hoặc JReleaser.

Không truyền token trực tiếp bằng tham số dòng lệnh như `-Dtoken=...`, không in environment ra log, không bật `set -x`/debug trong bước chứa secret và không tạo artifact debug có nội dung `settings.xml`. Hãy dùng secret injection và masking theo cơ chế của CI.

## 7. Xác minh token mới mà không tạo một release ngoài ý muốn

Một bước kiểm tra tốt nên chứng minh pipeline đọc đúng token mới mà không vô tình publish một bundle thử nghiệm.

Có thể dùng Publisher API để truy vấn trạng thái một deployment đã biết. Ví dụ Bash ở trên gọi endpoint status với deployment ID có thật. Trong log, chỉ giữ deployment state và mã kết quả cần thiết; không lưu Authorization header.

Các dấu hiệu xác minh:

- API trả thông tin deployment mà account có quyền xem, thay vì lỗi xác thực.
- Pipeline lấy đúng secret version mới từ secret manager.
- Không có log lộ token username/password hoặc Base64 Authorization value.
- Maven publishing plugin đọc được credential từ server ID đúng.
- Khi chạy release hợp lệ tiếp theo, deployment được tạo và đi qua các trạng thái Portal dự kiến.
- Sau khi revoke token cũ, pipeline không còn sử dụng credential cũ.

Nếu không có deployment ID phù hợp, không tự upload artifact dummy chỉ để kiểm tra. Có thể kiểm tra an toàn rằng secret references đã được cập nhật và chờ một release đã được phê duyệt để xác minh end-to-end. Nếu buộc phải thực hiện một lần publish kiểm thử, dùng artifact/version và namespace thử nghiệm đã được tổ chức chấp thuận, sau đó xử lý deployment theo đúng quy trình Portal.

### Diễn giải lỗi thường gặp

| Kết quả | Khả năng cần kiểm tra |
| --- | --- |
| `401 Unauthorized` | Token username/password sai, hết hạn, đã revoke hoặc API header được tạo sai. |
| `403 Forbidden` | Account đã xác thực nhưng không có quyền thực hiện thao tác/namespace tương ứng, hoặc policy từ chối. |
| Maven báo không tìm thấy server credentials | `publishingServerId` không khớp `settings.xml`, settings file không được nạp hoặc secret injection thiếu. |
| API status không tìm thấy deployment | Deployment ID sai, deployment không thuộc account hoặc trạng thái/endpoint không phù hợp; không vội kết luận token sai. |
| Pipeline local thành công nhưng CI thất bại | CI đang dùng secret scope khác, environment protection, runner cũ hoặc settings khác. |
| Pipeline thành công nhưng token cũ vẫn được dùng | Một workflow/runner/credential binding chưa được cập nhật; kiểm tra inventory và log tham chiếu, không in giá trị secret. |

HTTP status chỉ là tín hiệu đầu tiên. Đọc lỗi Portal, deployment ID và quyền namespace để phân biệt authentication với authorization. Không thử lặp lại upload nhiều lần khi chưa biết lần trước đã tạo deployment hay chưa.

## 8. Kiểm tra mọi pipeline sau khi thay thế

Sau khi secret được cập nhật, chạy kiểm tra theo ma trận consumer. Một pipeline chỉ được đánh dấu hoàn tất khi chứng minh nó đang dùng token mới và vẫn giữ đúng quyền release.

| Pipeline/consumer | Kiểm tra sau cập nhật | Bằng chứng hoàn tất |
| --- | --- | --- |
| Maven release trên GitHub Actions | Kiểm tra server ID, secret scope, workflow trigger và job publish. | Job đọc secret mới; release đã phê duyệt xác thực và upload thành công. |
| Maven release trên Jenkins | Kiểm tra credential ID, folder scope và `withCredentials`. | Job release không còn tham chiếu credential cũ. |
| GitLab CI | Kiểm tra protected/masked variables và environment scope. | Pipeline trên branch/tag release nhận đúng biến mới. |
| Azure DevOps/Buildkite | Kiểm tra variable group/secret store và quyền pipeline. | Agent/job sử dụng secret mới mà không lộ trong log. |
| Publisher API client | Kiểm tra cách Base64 pair và Authorization Bearer được tạo. | Status query cho deployment hợp lệ thành công. |
| Máy phát hành developer | Kiểm tra `~/.m2/settings.xml`, `~/.gradle/gradle.properties` và cấu hình JReleaser. | Không còn token cũ trong cấu hình đang sử dụng. |
| Shared release script/container | Kiểm tra template, image và secret injection. | Tất cả consumer đã chuyển sang secret reference mới. |

Nên kiểm tra cả pipeline đang tạm dừng hoặc chỉ chạy theo lịch. Một cron release hàng tháng có thể không chạy ngay trong ngày rotation; nếu chỉ kiểm tra các job vừa chạy, token cũ có thể còn nằm trong một workflow chưa được phát hiện.

Sau khi xác minh từng consumer, thu hồi token cũ và chạy một phép kiểm tra không dùng token cũ. Nếu một job tiếp tục lỗi, khoanh vùng theo secret scope/credential reference trước khi thay đổi cấu hình chung.

## 9. Hậu quả của việc thu hồi token

| Tác động | Kết quả |
| --- | --- |
| Job upload bundle mới bằng token cũ | Bị từ chối xác thực sau khi token mất hiệu lực. |
| Job truy vấn Publisher API bằng token cũ | Không thể xác thực bằng credential đó. |
| Artifact đã publish trên Maven Central | Không bị xóa hoặc thay đổi do token bị revoke. |
| Người dùng tải dependency công khai | Không cần Central publishing token và không bị ảnh hưởng trực tiếp. |
| GPG signature của artifact đã ký | Không bị thay đổi; GPG key là cơ chế riêng. |
| Pipeline dùng token mới | Tiếp tục hoạt động nếu account và namespace permissions còn hợp lệ. |
| Pipeline chưa được cập nhật | Có thể thất bại ở lần publish/API call tiếp theo. |

Thu hồi token không tự động sửa namespace permission, không thu hồi GPG key và không xóa credential khỏi file CI. Nếu người dùng rời tổ chức, xử lý đồng thời **Central user token**, **organization membership** và **namespace permission**. Mỗi lớp có vòng đời riêng.

Nếu pipeline bị gián đoạn do token cũ đã revoke, không bật lại token bị lộ chỉ để khôi phục phát hành. Cập nhật secret mới, kiểm tra quyền account và chạy lại job sau khi xác định rõ trạng thái deployment trước đó để tránh gửi trùng bundle.

## 10. Bài thực hành: thay token dùng chung cho ba pipeline

Nhóm `Acme` đang dùng một token Central Portal tên `acme-release-shared` cho ba consumer:

- GitHub Actions của repository `retry-client`, secret `CENTRAL_USERNAME` và `CENTRAL_PASSWORD`.
- Jenkins job `platform-release`, credential ID `central-publisher`.
- Máy release của maintainer, credential trong `~/.m2/settings.xml` với server ID `central`.

Token còn 10 ngày trước khi hết hạn. Nhóm muốn thay token bằng `acme-retry-client-github-actions` và `acme-platform-jenkins` để tách pipeline. Một deployment vừa được upload hôm qua đã ở trạng thái `PUBLISHED`.

**Câu hỏi:**

1. Trước khi tạo token mới, cần kiểm kê thông tin gì ngoài tên token?
2. Có nên revoke token cũ ngay sau khi tạo token GitHub mới không?
3. Những nơi nào phải cập nhật trước khi thu hồi token dùng chung?
4. Có thể dùng deployment ID hôm qua để xác minh token mới không? Vì sao?
5. Nếu phát hiện token cũ đã xuất hiện trong log công khai, trình tự có thay đổi thế nào?

**Hướng giải:**

1. Xác nhận account Portal, expiration, owner, quyền namespace và các secret/credential reference ở ba consumer. Ghi nhận ai chịu trách nhiệm kiểm tra từng pipeline.
2. Trong rotation có kế hoạch, chưa. Tạo đủ token mới, cập nhật từng consumer, xác minh rồi mới revoke token cũ. Không thu hồi sau khi mới cập nhật một pipeline vì Jenkins và máy maintainer vẫn phụ thuộc token cũ.
3. Cập nhật GitHub repository/environment secrets, Jenkins credential ID và secret tương ứng trên máy maintainer. Nếu token cũ dùng chung cho nhiều dự án khác, kiểm tra cả các consumer đó.
4. Có thể dùng deployment ID đã PUBLISHED để gọi endpoint status bằng token mới, nếu deployment thuộc phạm vi account có quyền truy cập. Đây là phép kiểm tra API không cần upload release mới.
5. Revoke token lộ ngay, không duy trì giai đoạn overlap. Tạo token thay thế, cập nhật cả ba consumer, kiểm tra deployment history và log, rotate các secret khác nếu có bằng chứng chúng cũng bị lộ.

## 11. Checklist đóng rotation

| Hạng mục | Điều kiện hoàn tất |
| --- | --- |
| Inventory | Đã liệt kê token display name, owner, expiry và mọi consumer. |
| Token mới | Đã tạo với tên và expiration phù hợp; credential được lưu an toàn. |
| Secret references | Đã cập nhật ở GitHub/GitLab/Jenkins/Azure/Buildkite/máy phát hành liên quan. |
| Maven config | Server ID vẫn khớp `publishingServerId`; settings không chứa token cũ. |
| API client | Authorization Bearer được tạo từ cặp credential mới; không log header. |
| Pipeline tests | Từng consumer đã được xác minh; các job theo lịch và shared script cũng được rà soát. |
| Token cũ | Đã revoke hoặc xác nhận hết hạn; không còn consumer sử dụng. |
| Security review | Nếu token lộ, đã rà soát log, lịch sử commit và deployment bất thường. |
| Access review | Account và namespace permission còn phù hợp; xử lý membership nếu người sở hữu rời nhóm. |
| Evidence | Lưu thời điểm rotation, token display name, secret references, người xác nhận và kết quả test; không lưu credential. |

## Tài liệu chính thức

- [Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/) — tạo token, đặt tên/expiration và lưu credential chỉ hiển thị một lần.
- [Publishing by Using the Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — xác thực Bearer token, kiểm tra trạng thái deployment và các thao tác Publisher API.
- [Maven Publishing](https://central.sonatype.org/publish/publish-portal-maven/) — cấu hình Maven `settings.xml`, server ID và publishing plugin.
- [Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/) — quản lý thành viên, quyền namespace và audit trail.
- [Support](https://central.sonatype.org/pages/support/) — liên hệ Central Support khi cần xử lý credential hoặc quyền truy cập; không gửi token hay private key cho bộ phận hỗ trợ.

Quy trình rotation hoàn tất khi token mới đã được lưu an toàn, tất cả pipeline liên quan đã dùng và xác minh credential mới, token cũ đã bị thu hồi hoặc hết hạn, và nhóm có bằng chứng cho từng consumer. Cách làm này giảm thời gian gián đoạn, tránh bỏ sót job theo lịch và giữ được khả năng truy vết trách nhiệm của mỗi lần phát hành.
