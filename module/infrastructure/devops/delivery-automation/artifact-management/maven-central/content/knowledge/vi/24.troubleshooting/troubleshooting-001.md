# Xử lý 401 hoặc 403 do token, quyền hay namespace không phù hợp

Khi publish thư viện lên Maven Central, lỗi HTTP `401 Unauthorized` và `403 Forbidden` thường xuất hiện ở bước xác thực hoặc kiểm tra quyền. Tuy nhiên, hai mã này không chỉ có một nguyên nhân. Một request có thể dùng sai loại token, gửi token sai định dạng, chạy dưới tài khoản không có quyền namespace, publish vào groupId ngoài namespace được cấp hoặc cố ghi đè một release đã công khai. Cùng mã `403` cũng có thể xuất hiện ở endpoint tải artifact do chính sách chống lạm dụng, hoàn toàn khác với quyền publish.

Để xử lý nhanh, trước tiên phải xác định **request đang gọi endpoint nào, dùng dịch vụ nào và response body nói gì**. Không nên thay token liên tục hoặc cấp thêm quyền ngay khi chưa xác định được lớp lỗi. Bài học này hướng dẫn chẩn đoán theo từng lớp từ HTTP request, Portal user token, cấu hình Maven/Gradle, organization membership đến namespace và trạng thái artifact.

Bài học thuộc chương **Chẩn đoán lỗi** của module quản lý artifact Maven Central. Module hướng dẫn quy trình sử dụng và xuất bản thư viện JVM, từ định danh GAV, xác minh namespace, chuẩn bị POM, ký artifact đến kiểm chứng bản phát hành và tích hợp Maven, Gradle cùng CI/CD.

Sau bài học, bạn có thể:

- Phân biệt `401` do xác thực với `403` do quyền, chính sách hoặc trạng thái artifact.
- Kiểm tra Central Portal user token và định dạng `Authorization: Bearer`.
- Sửa cấu hình credential trong Maven `settings.xml` và Gradle.
- Kiểm tra organization role, namespace grant và trạng thái namespace.
- Xác định groupId có nằm trong namespace được cấp hay không.
- Phân biệt Central Portal với dịch vụ OSSRH cũ và endpoint tải Maven Central.
- Thu thập bằng chứng để yêu cầu Central Support mà không làm lộ credential.

## 1. Đọc mã lỗi trong đúng ngữ cảnh

Không thể kết luận nguyên nhân chỉ từ ba chữ số HTTP. Hãy ghi lại host, path, HTTP method và response body đã loại bỏ dữ liệu bí mật.

| Mã | Ý nghĩa thường gặp | Hướng kiểm tra đầu tiên |
|---|---|---|
`401 Unauthorized` | Server không chấp nhận thông tin xác thực hoặc request không gửi đúng credential | Token, định dạng header, token hết hạn/đã revoke, loại dịch vụ |
`403 Forbidden` | Request đã tới dịch vụ nhưng bị từ chối theo quyền hoặc chính sách; đôi khi response cũng dùng mã này cho trạng thái khác | Namespace, organization role, immutable GAV, policy và response body |
`404 Not Found` | Endpoint, deployment ID hoặc tài nguyên không tồn tại/không được expose | URL, API path, ID và dịch vụ đang gọi |
`409 Conflict` | Có xung đột trạng thái hoặc tài nguyên theo API cụ thể | Trạng thái deployment, thao tác lặp và dữ liệu hiện tại |
`429 Too Many Requests` | Request bị giới hạn tốc độ tạm thời | Tần suất request, backoff và retry policy |
`5xx` | Lỗi phía dịch vụ hoặc gateway | Correlation/request ID, trạng thái dịch vụ và retry có kiểm soát |

### Ba đích thường bị nhầm

| Host/đích | Mục đích | Cách hiểu khi gặp lỗi |
|---|---|---|
`central.sonatype.com/api/v1/publisher/...` | Central Publisher Portal API để upload, xem trạng thái, publish hoặc drop deployment | Kiểm tra Portal token, quyền organization/namespace và trạng thái deployment |
`s01.oss.sonatype.org`, `oss.sonatype.org` hoặc endpoint OSSRH cũ | Dịch vụ publishing/staging cũ hoặc compatibility flow tùy cấu hình | Xác định namespace và loại token mà dịch vụ đó yêu cầu |
`repo.maven.apache.org/maven2` hoặc `repo1.maven.org/maven2` | Tải artifact công khai cho consumer | Không mặc định là lỗi Portal token; kiểm tra repository policy, request volume và IP egress |

Một `401` trên Portal API và một `403` khi consumer tải file từ Maven Central là hai tình huống khác nhau. Không sửa publishing credential để xử lý lỗi download nếu endpoint không dùng credential đó.

## 2. Cây quyết định chẩn đoán nhanh

```text
Nhận HTTP 401 hoặc 403
          |
          v
Ghi lại host + path + method + response body
          |
          v
Đây có phải Portal Publisher API?
      /                 \
    Có                   Không
    |                     |
    v                     v
401?                 OSSRH endpoint?
 |                    /       \
 v                  Có         Repo download?
Kiểm tra Portal      |             |
token/header         v             v
                     Kiểm tra      Kiểm tra 403
                     loại token    policy/IP/volume
                     và service    không phải Portal token

Portal API trả 403?
          |
          v
Kiểm tra organization + namespace grant + groupId
          |
          v
Kiểm tra GAV đã tồn tại / release immutable?
          |
          v
Đối chiếu response body và escalation khi chưa rõ
```

Trước khi thay đổi cấu hình, lưu:

- URL đầy đủ nhưng loại bỏ query chứa secret hoặc thông tin nhạy cảm.
- HTTP method, status code, response body đã redacted.
- Thời điểm UTC, request/correlation ID nếu có.
- Công cụ và phiên bản (Maven, Gradle, plugin, curl, CI runner).
- GAV và namespace đang publish.
- Dịch vụ đích: Central Portal, OSSRH hay repository download.

Không gửi nguyên dòng `Authorization`, token, password hoặc private key vào issue, chat hay ticket.

## 3. Xử lý 401: kiểm tra Central Portal user token

Central Publisher Portal API yêu cầu **user token** được tạo trong Central Portal. Đây không phải mật khẩu đăng nhập Portal và không phải token của một dịch vụ publishing khác.

### Tạo hoặc thay token

1. Đăng nhập đúng tài khoản tại Central Portal.
2. Mở trang User Tokens: `https://central.sonatype.com/usertoken`.
3. Tạo token mới, đặt tên mô tả workload và expiration phù hợp.
4. Lưu token username và token password ngay khi Portal hiển thị.
5. Cập nhật secret store/CI hoặc Maven/Gradle settings.
6. Thu hồi token cũ nếu token bị lộ, hết nhu cầu hoặc không còn được dùng.

Portal chỉ hiển thị credential lúc tạo; nếu đóng hộp thoại mà chưa lưu, không thể xem lại giá trị cũ. Tạo token thay thế theo chính sách quản lý credential.

### Các lỗi token phổ biến

| Triệu chứng | Nguyên nhân | Cách sửa |
|---|---|---|
`401` ngay ở upload/status API | Dùng mật khẩu tài khoản thay vì user token | Tạo Central Portal user token |
`401` sau khi migrate từ OSSRH | Đang dùng OSSRH token cho Central Publisher API | Tạo Portal token và thay credential trong build |
`401` dù token vừa tạo | Copy nhầm username/password hoặc có ký tự thừa | Copy lại cả hai trường từ token mới, kiểm tra khoảng trắng/newline |
`401` chỉ xuất hiện trên CI | Secret chưa được inject vào job, sai environment hoặc secret scope | Kiểm tra protected environment, variable name và quyền job |
`401` sau một thời gian | Token hết hạn, đã bị revoke hoặc account có thay đổi bảo mật | Tạo token mới, cập nhật tất cả nơi sử dụng |
`401` trên API nhưng Maven plugin chạy được | Header tự tạo sai định dạng hoặc token bị encode hai lần | Kiểm tra cách tạo Bearer header; plugin thường nhận raw username/password |

### Định dạng Authorization của Publisher API

Với Portal user token gồm:

- `token_username`
- `token_password`

API yêu cầu ghép hai giá trị bằng dấu `:` rồi Base64 toàn bộ chuỗi. Header có dạng:

```text
Authorization: Bearer BASE64(token_username:token_password)
```

Không Base64 riêng từng trường. Không dùng `Basic` thay cho `Bearer`. Không gửi nguyên token username/password trong header dưới dạng plain text.

Ví dụ Bash, với hai biến môi trường đã được cấp từ secret store:

```sh
AUTH_B64="$(printf '%s' "$CENTRAL_TOKEN_USERNAME:$CENTRAL_TOKEN_PASSWORD" | base64 | tr -d '\r\n')"

curl --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $AUTH_B64" \
  --write-out "\nHTTP %{http_code}\n" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$OWN_DEPLOYMENT_ID"

unset AUTH_B64
```

`OWN_DEPLOYMENT_ID` phải là deployment thuộc tài khoản/organization đang kiểm tra. Endpoint status giúp kiểm tra credential với một deployment đã tồn tại mà không tạo upload thử. Không bật verbose/debug có thể in header xác thực vào log.

Ví dụ PowerShell:

```powershell
$pair = '{0}:{1}' -f $env:CENTRAL_TOKEN_USERNAME, $env:CENTRAL_TOKEN_PASSWORD
$authB64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($pair))
curl.exe --silent --show-error --request POST --header "Authorization: Bearer $authB64" --write-out "HTTP %{http_code}" "https://central.sonatype.com/api/v1/publisher/status?id=$env:OWN_DEPLOYMENT_ID"
Remove-Variable pair, authB64
```

Chỉ dùng biến môi trường đã được cấp an toàn; không thay chúng bằng giá trị token literal trong script. Nếu status endpoint trả về `401`, kiểm tra token và header trước. Nếu xác thực có vẻ hợp lệ nhưng deployment không thuộc phạm vi tài khoản, kiểm tra quyền và response body thay vì tạo deployment mới để thử.

## 4. Kiểm tra cấu hình Maven

Central Publishing Maven Plugin đọc credential từ Maven `settings.xml`. ID của server phải khớp chính xác với `publishingServerId` trong plugin.

Ví dụ trong `pom.xml`:

```xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>0.12.0</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
    </configuration>
</plugin>
```

Ví dụ trong `settings.xml`:

```xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username>TOKEN_USERNAME</username>
            <password>TOKEN_PASSWORD</password>
        </server>
    </servers>
</settings>
```

`TOKEN_USERNAME` và `TOKEN_PASSWORD` là placeholder; thay bằng giá trị lấy từ Central Portal token. Plugin nhận username/password riêng biệt, không yêu cầu publisher tự Base64 thành một chuỗi trong `settings.xml`.

Kiểm tra lần lượt:

1. Maven có đang đọc đúng file `settings.xml` không? CI có thể dùng `-s /path/to/settings.xml`.
2. `publishingServerId` có đúng bằng `<server><id>` không?
3. Job có truyền đúng token username/password vào settings được sinh trong workspace không?
4. Secret có bị thiếu do job chạy từ fork, branch không được bảo vệ hoặc environment chưa được cấp quyền không?
5. Có profile/settings khác ghi đè server hoặc mirror không?
6. POM có đang gọi đúng plugin/endpoint cho Central Portal thay vì cấu hình OSSRH cũ không?

Không dùng `mvn -X` trên CI công khai khi chưa kiểm tra khả năng log lộ header hoặc credential. Nếu cần debug, dùng log đã redacted và giữ quyền truy cập hạn chế.

### Maven trả 401 nhưng token đúng

Thử chạy bằng settings file được chỉ định tường minh:

```sh
mvn --settings ./ci/settings.xml --batch-mode help:effective-settings
```

Chỉ chạy trong môi trường bảo vệ log và kiểm tra output trước khi lưu/chia sẻ; không gửi file effective settings nếu có dữ liệu credential. Có thể kiểm tra ID server trong file đã sinh mà không in password.

## 5. Kiểm tra cấu hình Gradle và CI/CD

Với Gradle, tên property phụ thuộc plugin publish đang dùng. Nguyên tắc chung:

- Username/password phải lấy từ user token Portal.
- Property được tham chiếu trong đúng publishing repository.
- Secret phải có mặt trong job publish nhưng không được in ra log.
- Plugin/endpoint phải tương thích với Central Portal hoặc compatibility service đang dùng.

Ví dụ repository Maven có credentials từ Gradle properties:

```kotlin
publishing {
    repositories {
        maven {
            name = "central"
            url = uri(providers.gradleProperty("centralPublishingUrl").get())
            credentials {
                username = providers.gradleProperty("centralTokenUsername").orNull
                password = providers.gradleProperty("centralTokenPassword").orNull
            }
        }
    }
}
```

Đây là khung credential của một Maven repository do plugin hỗ trợ. `maven-publish` không tự triển khai toàn bộ Central Publisher API. Khi publish qua Central Portal, dùng Gradle plugin/compatibility flow được Sonatype hỗ trợ và làm theo cấu hình endpoint của công cụ đó; property `centralPublishingUrl` chỉ minh họa cách tách URL ra khỏi build script.

Trong `gradle.properties` hoặc CI secret mapping, tránh commit credential:

```properties
centralTokenUsername=TOKEN_USERNAME
centralTokenPassword=TOKEN_PASSWORD
```

Các giá trị là placeholder. Trong CI có thể map secret vào Gradle project properties theo cơ chế môi trường của Gradle; xác nhận tên property mà build script đang đọc.

### Những lỗi CI hay gặp

| Tình huống | Kiểm tra |
|---|---|
Local publish thành công, CI trả 401 | Secret scope, protected branch/tag, environment approval, variable name |
Chỉ một job/module trả 401 | Job đó không nhận secret hoặc dùng repository/server ID khác |
Sau khi rotate token, CI vẫn 401 | Một số environment/runner còn giữ token cũ; update tất cả secret scope và restart runner nếu cần |
Fork pull request không có token | Hành vi bảo vệ bình thường; không mở secret cho code không tin cậy |
Token bị lộ qua log | Revoke token tại Portal, không chỉ xóa log hoặc secret variable |

Không thêm lệnh `echo $TOKEN`, `set`, `env`, `printenv` hoặc debug HTTP headers vào pipeline để xác minh credential.

## 6. Xử lý 403: kiểm tra organization và namespace permission

Khi token được chấp nhận nhưng tài khoản không có quyền publish vào groupId, Portal có thể từ chối request. Namespace trên Maven Central là phạm vi quản lý quyền; nó phải được xác minh và tài khoản phải được cấp quyền phù hợp.

### Namespace là prefix của groupId

Ví dụ:

| Namespace được cấp | GroupId | Quyền publish theo prefix |
|---|---|---|
`com.example` | `com.example` | Có |
`com.example` | `com.example.tools` | Có |
`com.example.tools` | `com.example.tools.client` | Có |
`com.example.tools` | `com.example` | Không |
`com.example.tools` | `com.example.platform` | Không |
`com.example` | `org.example` | Không |

Namespace `com.example.tools` không cho phép publish lên namespace cha `com.example` hoặc sibling `com.example.platform`. Quyền ở namespace cha có thể bao phủ các namespace con theo cấu trúc prefix.

Kiểm tra groupId trong POM thực tế:

```xml
<groupId>com.example.tools</groupId>
<artifactId>date-utils</artifactId>
<version>1.2.0</version>
```

Đối chiếu `groupId` đã resolve trong effective POM với namespace được hiển thị trong Portal. Không chỉ kiểm tra tên artifact hoặc tên repository.

### Kiểm tra namespace đã verified chưa

Trước khi publish:

1. Mở Central Portal → Namespaces.
2. Tìm namespace tương ứng với prefix của groupId.
3. Xác nhận trạng thái namespace đã verified/được claim.
4. Xác nhận namespace thuộc đúng organization.
5. Nếu namespace chưa verified, hoàn thành quy trình chứng minh quyền sở hữu DNS hoặc source repository theo loại namespace.
6. Nếu namespace đã thuộc tài khoản/organization khác hoặc xuất hiện ở OSSRH, kiểm tra đúng publisher account và dịch vụ; liên hệ Central Support khi cần.

Namespace không phải một chuỗi tùy chọn trong POM. Nó là ranh giới quyền publish và bằng chứng về mối liên hệ giữa publisher với domain hoặc source repository.

### Kiểm tra organization role

Central Portal Organization Management có hai vai trò chính:

| Vai trò | Quyền liên quan tới publish |
|---|---|
Admin | Quản lý organization, thành viên và namespace; có quyền truy cập các namespace của organization |
Member | Có thể publish vào namespace mà Admin đã cấp quyền |

Member có trong organization nhưng chưa được cấp namespace cụ thể vẫn không thể publish vào namespace đó. Admin cần mở Organization → Namespaces → Edit Members hoặc Members → Edit Namespace Permissions để cấp quyền.

Kiểm tra thêm:

- Invitation đã được chấp nhận chưa? Invitation đang chờ không đồng nghĩa đã là active member.
- Invitation đã hết hạn chưa? Invitation Portal có thời hạn chấp nhận; cần Admin gửi lại nếu hết hạn.
- Member có đang bị suspend không? Member bị suspend không thể truy cập organization hoặc publish namespace.
- Người đăng nhập có đúng identity provider/account không? Hai tài khoản Google/GitHub có thể dùng cùng email nhưng vẫn là hai identity khác nhau.
- Namespace có nằm trong organization mà token/account đang truy cập không?

Nếu người dùng không thấy organization hoặc tab Organizations, có thể tài khoản chưa được cấp Organization Management access; liên hệ Central Support thay vì tự tạo organization khác.

## 7. Phân biệt Portal token với OSSRH token và namespace cũ

Một số dự án đã publish qua OSSRH trước khi chuyển sang Central Publisher Portal. Việc dùng chung tài khoản đăng nhập không có nghĩa token của hai dịch vụ có thể dùng thay nhau.

| Dịch vụ | Token cần dùng |
|---|---|
Central Publisher Portal API | Central Portal user token |
Central Portal OSSRH Staging API compatibility service | Central Portal user token |
OSSRH server cũ chưa migrate | Credential/token theo dịch vụ OSSRH cũ và cấu hình namespace tương ứng |

Với namespace đã migrate sang Portal, dùng OSSRH token trên Portal API/compatibility service sẽ gây `401`. Hãy tạo Portal user token và cập nhật publishing plugin theo hướng dẫn mới.

Nếu namespace vẫn thuộc OSSRH workflow:

1. Kiểm tra namespace xuất hiện dưới Central Portal Namespaces hay OSSRH Namespaces.
2. Xác định URL mà plugin đang gọi.
3. Không đổi endpoint hoặc token một cách riêng lẻ khi namespace chưa được migrate.
4. Đối chiếu tài liệu của đúng dịch vụ và yêu cầu Central Support nếu muốn chuyển workflow.

Sonatype không cho cùng namespace hoạt động đồng thời theo hai luồng Portal và OSSRH cũ. Nếu đăng ký namespace mới thất bại vì namespace đã được quản lý ở OSSRH, cần xử lý migration/ownership thay vì cố tạo namespace trùng.

## 8. Những trường hợp 403 không phải lỗi token

### GAV release đã tồn tại

Maven Central không cho sửa, xóa hoặc upload đè component đã công khai. Nếu pipeline cố publish cùng GAV/version với nội dung mới, repository có thể trả lỗi 403 hoặc thông báo repository write policy/immutable component.

Kiểm tra:

- GAV đã tồn tại trên Central chưa?
- Tag release có trỏ nhầm version cũ không?
- Pipeline có retry cùng version sau khi lần đầu đã publish không?
- JAR/POM/sources/Javadoc có cùng bộ version và classifier không?

Nếu release đã public, tạo version mới theo chính sách versioning. Không cố thay token hoặc xin quyền cao hơn để ghi đè.

### 403 khi tải artifact từ Maven Central

Nếu lỗi đến từ `repo.maven.apache.org` hoặc `repo1.maven.org`, đây có thể là chặn lưu lượng do excessive/automated consumption, scraping, catalog enumeration, systematic mirroring hoặc hành vi bị coi là né abuse detection.

Phân biệt:

- `429 Too Many Requests`: tín hiệu rate limit tạm thời; giảm tần suất và dùng exponential backoff.
- `403 Forbidden`: có thể là enforcement/policy block, không nên tiếp tục retry dồn dập hoặc xoay IP/proxy để né chặn.

Nếu gặp download `403`, xác định egress IP/range mà Maven Central nhìn thấy (NAT gateway, corporate proxy, VPN, CI runner hoặc repository manager). Khi liên hệ Central Support, cung cấp IP/range, response đầy đủ, endpoint, loại traffic, repository manager và thay đổi hạ tầng gần đây.

Lỗi download 403 không được giải quyết bằng cách tạo Portal user token mới.

## 9. Quy trình xử lý theo từng trường hợp

| Triệu chứng | Nguyên nhân ưu tiên | Các bước xử lý |
|---|---|---|
Publisher API trả 401 | Portal token sai/thiếu/expired/revoked | Tạo token mới, kiểm tra Bearer header và secret injection |
Portal API trả 401 sau migration | Dùng OSSRH token | Thay bằng Central Portal user token |
Maven plugin trả 401 | Server ID hoặc token trong settings sai | So khớp `publishingServerId` với `<server><id>` và kiểm tra settings file CI |
Gradle trả 401 | Property không được inject hoặc credentials block đọc sai tên | Kiểm tra property mapping mà không in secret |
Portal API trả 403 | Account không có quyền namespace | Kiểm tra organization membership, namespace grant và trạng thái member |
GroupId không khớp namespace | Publish sai prefix hoặc namespace chưa verified | Sửa GAV theo namespace hợp lệ hoặc hoàn tất namespace claim |
403 khi republish cùng version | GAV đã public, repository bất biến | Phát hành version mới |
403 trên Maven download host | Abuse/policy block hoặc IP egress bị chặn | Thu thập egress IP, giảm request, liên hệ Support |
403 chỉ ở một organization | User chưa active, bị suspend hoặc dùng nhầm identity | Kiểm tra Member status, invitation và tài khoản đăng nhập |

## 10. Checklist trước khi mở ticket hỗ trợ

Chuẩn bị đủ dữ liệu để Support có thể xác định lớp lỗi:

- [ ] Host và API path đầy đủ.
- [ ] HTTP method và status code.
- [ ] Response body đã redacted.
- [ ] Thời điểm UTC và request/correlation ID.
- [ ] GAV đầy đủ (`groupId:artifactId:version`).
- [ ] Namespace và trạng thái verified/claimed.
- [ ] Organization và role của publisher (Admin/Member).
- [ ] Tên dịch vụ đang dùng: Portal, Portal compatibility API hay OSSRH cũ.
- [ ] Loại credential đang dùng: Portal user token hay OSSRH credential (không gửi giá trị).
- [ ] Công cụ/plugin version và cách lấy settings/secret.
- [ ] Nếu là download 403: egress IP/range và loại traffic.
- [ ] Nếu là immutable release: deployment/GAV đã tồn tại và log publish trước đó.

Liên hệ `central-support@sonatype.com` khi namespace/organization ownership không rõ, không thể khôi phục quyền hoặc response không giải thích được sau khi đã kiểm tra. Central Support không yêu cầu username/password, publishing token, PGP private key hoặc thông tin bí mật. Không gửi chúng trong ticket.

## 11. Bài tập tự kiểm tra

**Bài 1.** Portal Publisher API trả `401`, trong khi cùng tài khoản đăng nhập web bình thường. Nên kiểm tra điều gì?

**Đáp án:** API cần Central Portal user token, không dùng mật khẩu đăng nhập. Kiểm tra token username/password, header `Bearer` với Base64 của chuỗi `username:password`, expiration/revocation và secret injection.

**Bài 2.** Member là thành viên của organization nhưng publish `com.acme.platform:lib:1.0.0` trả `403`. Admin có thể cần làm gì?

**Đáp án:** Kiểm tra Member đã active và được grant quyền vào namespace `com.acme.platform` chưa. Membership trong organization không tự động cấp quyền cho mọi namespace đối với Member.

**Bài 3.** Tài khoản chỉ được cấp namespace `com.acme.platform.tools`, nhưng POM dùng groupId `com.acme.platform`. Vì sao publish bị từ chối?

**Đáp án:** Namespace được cấp là namespace con; nó không cho phép publish ngược lên namespace cha. Cần dùng groupId nằm dưới prefix được cấp hoặc yêu cầu Admin cấp đúng namespace.

**Bài 4.** Dự án đã migrate sang Portal nhưng CI vẫn dùng OSSRH token. Mã lỗi thường gặp là gì?

**Đáp án:** Portal compatibility API yêu cầu Portal user token; dùng OSSRH token sẽ dẫn tới `401`. Tạo Portal token và cập nhật credential trong CI.

**Bài 5.** Consumer tải dependency từ `repo.maven.apache.org` nhận `403`. Có nên thay Portal token không?

**Đáp án:** Không. Đây là endpoint download. Kiểm tra response body, egress IP, request volume và policy; `403` có thể là abuse block chứ không phải lỗi publisher token.

**Bài 6.** Publish lại cùng GAV đã có trên Central trả `403`. Có nên xin quyền Admin để ghi đè?

**Đáp án:** Không. Release đã public là bất biến. Kiểm tra version và phát hành version mới; quyền Admin không cho phép sửa component đã công khai.

## 12. Quy trình vận hành đề xuất

1. **Xác định endpoint.** Phân biệt Publisher API, OSSRH và Maven download repository.
2. **Ghi nhận response.** Lưu status, body, method, timestamp và request ID; redacted credential.
3. **Nếu 401, xác thực token.** Dùng đúng Central Portal user token, kiểm tra Bearer/Base64 và expiration.
4. **Kiểm tra build configuration.** So khớp Maven server ID hoặc Gradle property/secret với plugin.
5. **Nếu 403, kiểm tra quyền.** Xác nhận account, organization role, member status và namespace grant.
6. **Đối chiếu groupId.** Đảm bảo GAV nằm dưới namespace đã verified và thuộc đúng service.
7. **Kiểm tra trạng thái artifact.** Nếu GAV đã public, phát hành version mới; không upload đè.
8. **Phân loại download 403.** Kiểm tra egress IP và policy, không xoay IP hoặc retry dồn dập.
9. **Escalate có bằng chứng.** Gửi thông tin đã redacted cho Central Support, tuyệt đối không gửi credential.
10. **Xác minh sau sửa.** Dùng deployment đã tồn tại để kiểm tra API khi phù hợp; chỉ publish release thật sau khi token, quyền và GAV đều được xác nhận.

## Tài liệu tham khảo

- [Sonatype — Publisher API: Authentication and Authorization](https://central.sonatype.org/publish/publish-portal-api/)
- [Sonatype — Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/)
- [Sonatype — Organization Management and Namespace Permissions](https://central.sonatype.org/publish/publish-portal-organizations/)
- [Sonatype — Register a Namespace](https://central.sonatype.org/register/namespace/)
- [Sonatype — Namespace and GroupId Relationship](https://central.sonatype.org/faq/namespaces-vs-groupids/)
- [Sonatype — OSSRH Staging API Compatibility Service](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/)
- [Sonatype — 403 when Publishing an Artifact](https://central.sonatype.org/faq/403-error/)
- [Sonatype — 403 when Downloading from Central Repository](https://central.sonatype.org/faq/403-error-central/)
- [Sonatype — Support and Credential Security](https://central.sonatype.org/pages/support/)

Chẩn đoán chính xác bắt đầu từ endpoint và response body. `401` thường yêu cầu kiểm tra Portal token/header; `403` cần kiểm tra quyền namespace, organization, trạng thái GAV hoặc policy của repository. Sửa đúng lớp lỗi giúp tránh thay credential không cần thiết và không vô tình mở rộng quyền publish.
