# Kiểm tra namespace và quyền đã chuyển sang Portal

## 1. Mục tiêu và trạng thái migration hiện tại

Khi chuyển từ OSSRH (Nexus Repository Manager 2 Staging) sang Central Publisher Portal, cần xác nhận hai việc riêng biệt:

1. **Namespace đã xuất hiện trong Central Publisher Portal:** groupId cũ vẫn được gắn với tài khoản/tổ chức đúng.
2. **Người phát hành còn quyền publish:** các publisher cần thiết vẫn có thể truy cập namespace đó trong Portal và dùng thông tin xác thực mới để phát hành.

Theo thông báo OSSRH Sunset của Sonatype, OSSRH đã kết thúc vòng đời và ngừng hoạt động từ **30/06/2025**; toàn bộ OSSRH namespaces đã được chuyển sang Central Publisher Portal. Người phát hành cần đăng nhập bằng **chính tài khoản username/password đã dùng với OSSRH**. Nếu không thấy đủ namespace, Sonatype yêu cầu liên hệ Central Support để bảo đảm quyền publish được giữ lại.

Điểm thời gian này rất quan trọng khi đọc tài liệu cũ: thông báo tháng 10/2024 từng nói namespace OSSRH có thể hiển thị trong Portal nhưng chưa được migrate nếu publisher chưa yêu cầu. Đó là mô tả của giai đoạn chuyển tiếp năm 2024. Sau mốc OSSRH sunset năm 2025, hãy dùng hướng dẫn sunset hiện hành để kiểm tra trạng thái.

~~~mermaid
flowchart TD
    A["Tài khoản từng publish qua OSSRH"] --> B["Đăng nhập Central Portal<br/>bằng username/password cũ"]
    B --> C["Kiểm tra danh sách namespace"]
    C --> D{"Đủ namespace mong đợi?"}
    D -->|Không| E["Xác minh đúng account / identity"]
    E --> F["Nếu vẫn thiếu: Central Support"]
    D -->|Có| G["Kiểm tra publisher users"]
    G --> H["Kiểm tra Organization membership"]
    H --> I["Kiểm tra quyền trên từng namespace"]
    I --> J{"Đúng người, đúng namespace?"}
    J -->|Không| K["Admin cấp quyền hoặc Support xử lý"]
    J -->|Có| L["Tạo Portal user token"]
    L --> M["Cập nhật CI credentials / endpoint"]
    M --> N["Thực hiện release verification"]
~~~

Trong bài này, ví dụ namespace com.acme.platform và các tài khoản đều là dữ liệu minh họa. Khi thực hiện, thay bằng groupId, username và tổ chức thực tế của dự án.

## 2. Phân biệt namespace, tài khoản, quyền và token

Bốn khái niệm này liên quan nhưng không thay thế nhau:

| Thành phần | Ý nghĩa | Bằng chứng cần kiểm tra |
| --- | --- | --- |
| Namespace | Phạm vi groupId mà publisher được phép phát hành, ví dụ com.acme.platform | Namespace xuất hiện trong Portal và có trạng thái Verified |
| User account | Danh tính đăng nhập Portal của một publisher | Đăng nhập đúng tài khoản OSSRH cũ hoặc account được Sonatype xác nhận |
| Publisher permission | Quyền của user đối với namespace cụ thể | Danh sách publisher hoặc Organization namespace permissions |
| Portal user token | Credential để build tool/CI xác thực với Portal | Token mới được tạo từ Central Portal và được lưu trong secret store |

Có thể đăng nhập thành công nhưng không có quyền với namespace cần phát hành. Tương tự, một user token hợp lệ không tự cấp quyền publish cho groupId. Token chỉ xác thực request; quyền namespace vẫn phải được gán cho tài khoản đó.

Một release chỉ sẵn sàng khi cả ba điều kiện đều đúng: namespace đúng, user có quyền trên namespace, và pipeline dùng Portal credentials/endpoint phù hợp.

## 3. Đăng nhập bằng đúng tài khoản OSSRH cũ

### 3.1. Dùng username/password đã đăng ký với OSSRH

Mở [Central Publisher Portal](https://central.sonatype.com/) và đăng nhập bằng tài khoản username/password mà dự án từng sử dụng trên OSSRH.

Trong giai đoạn account migration, OSSRH chỉ hỗ trợ tài khoản username/password. Đăng nhập bằng Google/GitHub Social Login hoặc một tài khoản Portal mới có cùng email không nhất thiết là cùng publisher identity. Nếu có nhiều account dùng chung email, Portal có thể hiển thị chúng được nhóm lại, nhưng các thao tác vẫn áp dụng cho từng account riêng.

Không tạo thêm tài khoản mới chỉ vì namespace chưa xuất hiện. Trước hết hãy thử đúng username và phương thức đăng nhập cũ. Nếu tổ chức đã thay đổi email hoặc username, cần xác minh account nào từng được cấp quyền publish.

### 3.2. Xử lý trường hợp có nhiều identity

Một người có thể có:
- Tài khoản OSSRH cũ dùng username/password.
- Tài khoản Central Portal mới tạo bằng Google.
- Tài khoản Central Portal mới tạo bằng GitHub.
- Nhiều account có cùng email nhưng khác authentication provider.

Đối chiếu chính xác account identity trong Portal. Không suy luận quyền từ email hiển thị giống nhau. Trong Organization Management, danh sách thành viên có thể hiển thị authentication provider; nếu có nhiều account cùng email, các account vẫn là các identity riêng.

### 3.3. Không dùng địa chỉ OSSRH cũ để kiểm tra Portal

Các địa chỉ legacy như:

~~~text
https://oss.sonatype.org
https://s01.oss.sonatype.org
~~~

thuộc dịch vụ OSSRH/Nexus 2 cũ. OSSRH đã sunset; việc đăng nhập vào URL cũ không còn là cách kiểm tra quyền Portal. Các publisher cần chuyển publishing process sang Central Publisher Portal.

## 4. Kiểm tra namespace trong Central Publisher Portal

### 4.1. Mở danh sách namespace

Sau khi đăng nhập:

1. Mở [Central Publisher Portal](https://central.sonatype.com/).
2. Mở menu tài khoản ở góc trên bên phải.
3. Chọn **View Namespaces**.
4. Đối chiếu danh sách với namespace mà dự án đã dùng trên OSSRH.
5. Kiểm tra tên namespace/groupId và trạng thái hiển thị.

Ví dụ danh sách mong đợi:

| Namespace/groupId | GAV từng phát hành | Kỳ vọng |
| --- | --- | --- |
| com.acme.platform | com.acme.platform:platform-core:4.2.0 | Có trong Portal |
| com.acme.platform.tools | com.acme.platform.tools:build-helper:2.1.0 | Có nếu đây là namespace đã được cấp |
| io.github.acme-team | io.github.acme-team:client:1.5.0 | Có nếu thuộc account/tổ chức đó |

Một namespace là tiền tố groupId cấp cao. Các groupId con có thể nằm trong phạm vi namespace đã được xác minh; đừng coi mỗi artifactId là một namespace riêng.

### 4.2. Đối chiếu với lịch sử phát hành

Lập bảng đối chiếu từ release record, POM cũ hoặc log CI:

| Dữ liệu cũ | Dữ liệu cần xác nhận trong Portal |
| --- | --- |
| OSSRH username | Portal username/account identity |
| OSSRH server (oss hoặc s01) | Namespace hiển thị trong Portal |
| GroupId/namespace | Namespace hiện tại và trạng thái |
| Danh sách publisher cũ | Publisher users hoặc Organization members |
| Artifact đã phát hành | GAV/PURL và lịch sử publish |
| Repository URL/plugin cũ | Portal publishing endpoint hoặc OSSRH Staging API compatibility endpoint |

Không cần đăng lại artifact cũ để kiểm tra namespace. Hãy đối chiếu tọa độ GAV và danh sách namespace trong Portal trước khi thay đổi build pipeline.

### 4.3. Nếu namespace không xuất hiện

Thực hiện theo thứ tự:

1. Đăng xuất và đăng nhập lại bằng đúng username/password OSSRH cũ.
2. Kiểm tra xem có đang dùng account Google/GitHub khác cùng email hay không.
3. Đối chiếu namespace với GAV từng phát hành và tài khoản cũ.
4. Kiểm tra account khác trong nhóm có nhìn thấy namespace không.
5. Nếu namespace vẫn thiếu, liên hệ Central Support tại central-support@sonatype.com và yêu cầu xác nhận/khôi phục publisher access.

Sonatype lưu lịch sử quyền publish OSSRH để hỗ trợ xác minh và gán lại quyền phù hợp. Không tự tạo một namespace mới có cùng mục đích hoặc yêu cầu xác minh lại domain trước khi support xác định tình trạng namespace cũ. Namespace đã tồn tại không thể được đăng ký hoạt động song song giữa OSSRH và Portal theo cách tạo ra hai chủ sở hữu độc lập.

## 5. Kiểm tra publisher users của namespace

### 5.1. Xem danh sách người được cấp quyền

Trang namespace có thể cung cấp thao tác **View Users** để xem các publisher users gắn với namespace. Dùng danh sách này để đối chiếu:
- Người đang chịu trách nhiệm phát hành.
- Tài khoản CI/release owner.
- Người quản trị dự án.
- Tài khoản của thành viên đã rời nhóm và không còn cần quyền.

Tài liệu namespace của Sonatype mô tả danh sách publisher users ở cấp namespace. Trong Organization Management hiện tại, Portal còn có vai trò Admin/Member và quyền cấp ở từng namespace. Vì vậy, hãy kiểm tra cả danh sách publisher của namespace lẫn Organization membership khi tổ chức đang dùng Organization Management.

### 5.2. So sánh quyền với danh sách nhân sự hiện tại

Ví dụ bảng kiểm soát:

| User identity | Có trong danh sách publisher? | Có trong Organization? | Quyền namespace cần có? |
| --- | --- | --- | --- |
| release-owner | Có | Admin | Có |
| maintainer-a | Có | Member | Có |
| maintainer-b | Có | Member | Có |
| former-maintainer | Có/không cần | Không còn hoạt động | Không |

Đây là ví dụ. Không cấp quyền dựa trên tên hiển thị hoặc email gần giống nhau; xác nhận account identity và authentication provider.

Nếu một publisher cũ không còn tham gia phát hành, đưa trường hợp đó vào quy trình rà soát quyền. Chỉ admin hoặc Central Support mới có thể thực hiện thao tác quản lý quyền phù hợp với mô hình account hiện tại.

## 6. Kiểm tra Organization membership và quyền theo namespace

Central Publisher Portal có Organization Management để nhóm cộng tác trên các namespace dùng chung. Mô hình này có hai vai trò thành viên:

| Role | Khả năng |
| --- | --- |
| **Admin** | Quản lý thành viên, mời/xóa thành viên, cấp/revoke namespace permission, quản lý namespaces, xem audit logs, suspend/reinstate member |
| **Member** | Có thể publish tới namespace đã được cấp quyền; không quản lý thành viên hoặc xem audit logs |

Admin tự động có quyền trên tất cả namespace thuộc Organization; quyền này không thể thu hồi riêng trên từng namespace. Member chỉ publish được các namespace mà admin đã cấp.

### 6.1. Kiểm tra Organization

1. Trong Portal, mở mục **Publish → Organizations**.
2. Chọn Organization tương ứng với dự án/công ty.
3. Mở tab **Members**.
4. Kiểm tra danh sách **Active**.
5. Đối chiếu tên, email, authentication provider và role.
6. Kiểm tra tab **Invites** nếu thành viên đang chờ tham gia.

Nếu không thấy tab Organizations hoặc không thấy Organization cần quản lý, liên hệ Central Support để yêu cầu quyền Organization Management hoặc kiểm tra việc gắn namespace/tài khoản.

### 6.2. Kiểm tra quyền trên namespace

Trong trang chi tiết Organization:

1. Mở tab **Namespaces**.
2. Kiểm tra namespace name, package count, member count và last publish date.
3. Chọn **Edit Members** trên namespace cần kiểm tra.
4. Đối chiếu danh sách người có quyền publish.
5. Xác nhận từng Member cần phát hành đã được cấp quyền.

Admin cũng có thể mở tab **Members**, chọn menu thao tác của một thành viên, rồi chọn **Edit Namespace Permissions** để cấp hoặc thu hồi quyền trên một hay nhiều namespace.

~~~mermaid
flowchart TD
    A["Publish → Organizations"] --> B["Chọn Organization"]
    B --> C["Members → Active"]
    C --> D["Kiểm tra Admin / Member"]
    B --> E["Namespaces"]
    E --> F["Chọn namespace → Edit Members"]
    F --> G["Cấp hoặc thu hồi quyền Member"]
    D --> H["Đối chiếu publisher roster"]
    G --> H
    H --> I["Lưu thay đổi và kiểm tra Audit Logs"]
~~~

### 6.3. Mời publisher mới

Admin có thể mời một người vào Organization:

1. Mở **Publish → Organizations**.
2. Chọn Organization.
3. Mở **Members → Invite Members**.
4. Nhập email của người cần mời.
5. Chọn **Invite Members**.
6. Sau khi người đó chấp nhận lời mời, cấp namespace permission nếu họ là Member.

Lưu ý:
- Thao tác mời không gửi email thông báo tự động theo tài liệu hiện hành.
- Người được mời nhìn thấy và chấp nhận lời mời trong tab Organizations của chính họ.
- Lời mời chờ hết hạn sau 7 ngày; cần mời lại nếu hết hạn.
- Tham gia Organization không tự động cấp quyền trên mọi namespace cho Member. Admin cần cấp namespace permission phù hợp.

### 6.4. Admin probation và các ràng buộc quản trị

Admin mới được bổ nhiệm có thời gian probation 30 ngày. Trong thời gian đó, Admin chưa thể xóa thành viên, nâng Member khác thành Admin hoặc suspend/reinstate thành viên. Tuy vậy, họ vẫn có thể mời thành viên, quản lý namespace, cấp quyền namespace và xem audit logs.

Các safeguard khác:
- Admin không thể xóa, suspend hoặc sửa quyền của Admin khác.
- Admin cuối cùng không thể rời hoặc bị loại khỏi Organization.
- Một số thao tác quản trị yêu cầu nhập lý do từ 5 đến 500 ký tự.

Nếu quyền quản trị cần thay đổi nhưng bị giới hạn bởi safeguard/probation, làm theo hướng dẫn Organization Management hoặc liên hệ Central Support.

## 7. Phân biệt quyền publisher cũ và vai trò Organization hiện tại

Tài liệu OSSRH lịch sử thường nói publisher có quyền publisher trên namespace. Organization Management hiện tại bổ sung role Admin và Member, đồng thời quản lý quyền publish ở cấp namespace.

Không nên suy ra:
- Có mặt trong Organization đồng nghĩa Member có quyền trên mọi namespace.
- Có role Member đồng nghĩa có quyền quản trị user.
- Có user token đồng nghĩa được cấp quyền publish.
- Một account cùng email với OSSRH identity chắc chắn là cùng account.
- Namespace xuất hiện trong danh sách là mọi thành viên cũ đều đã có quyền.

Để kết luận migration hoàn tất, cần xác nhận cả namespace và danh sách người có quyền. Nếu Organization chưa được bật cho tài khoản, dùng danh sách publisher users cấp namespace và yêu cầu Central Support hỗ trợ cập nhật.

## 8. Tạo Portal user token và cập nhật thông tin xác thực

### 8.1. OSSRH token không dùng thay Portal token

OSSRH user token và Central Portal user token là hai loại credential khác nhau. Khi publish qua Portal OSSRH Staging API compatibility service, dùng OSSRH token cũ sẽ nhận phản hồi HTTP 401. Cần tạo Portal user token mới.

### 8.2. Tạo Portal user token

1. Đăng nhập Central Publisher Portal.
2. Mở [User Tokens](https://central.sonatype.com/usertoken).
3. Chọn **Generate User Token**.
4. Nhập display name để nhận diện mục đích, ví dụ ci-release-platform.
5. Chọn expiration theo chính sách của tổ chức.
6. Lưu credential được hiển thị ngay khi tạo.

Portal không cho xem lại token sau khi đóng hộp thoại. Nếu mất token, tạo token thay thế và cập nhật secret store. Không gửi token qua email/chat, không commit vào pom.xml, build.gradle hoặc repository.

### 8.3. Token và namespace permission là hai lớp khác nhau

Nếu token mới vẫn không publish được, đừng chỉ tạo thêm token. Kiểm tra:
- Account tạo token có đúng identity được cấp publisher access không.
- Account đó có quyền trên namespace trong Organization hay không.
- CI có đang lấy đúng secret và dùng đúng Portal endpoint không.
- Token có còn hiệu lực không.

Một token mới của user không có quyền namespace vẫn không thể publish GAV đó.

### 8.4. Cập nhật CI secrets

Ví dụ Maven settings.xml:

~~~xml
<settings>
  <servers>
    <server>
      <id>central</id>
      <username>${env.CENTRAL_TOKEN_USERNAME}</username>
      <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
    </server>
  </servers>
</settings>
~~~

Tên biến và server ID phải khớp với cấu hình Central Publishing Maven Plugin của dự án. Giá trị token cần được lưu trong GitHub Actions Secrets, GitLab CI variables hoặc secret manager tương ứng.

Sau khi thay secret:
- Xóa hoặc thu hồi credential cũ nếu không còn sử dụng.
- Không in biến môi trường ra log.
- Kiểm tra quyền truy cập secret của workflow.
- Chạy thử một deployment được kiểm soát sau khi namespace/user access đã được xác nhận.

## 9. Cập nhật publishing endpoint sau OSSRH

Sau khi xác nhận namespace và publisher permissions, cập nhật publishing process. Có hai hướng chính.

### 9.1. Chuyển trực tiếp sang Central Publisher Portal

Sonatype hỗ trợ:
- Central Publishing Maven Plugin.
- Upload deployment bundle qua Portal UI.
- Publisher API trực tiếp.
- Các plugin Gradle tương thích với Portal.

Đây là hướng sử dụng dịch vụ Portal trực tiếp. Thực hiện theo tài liệu publishing tương ứng với Maven/Gradle/API đang dùng.

### 9.2. Dùng Portal OSSRH Staging API compatibility service

Nếu plugin hiện tại vẫn gọi Nexus Repository Manager 2 Staging API, Portal có compatibility service để giảm thay đổi trong giai đoạn migration.

Endpoint cũ thường là:

~~~text
https://oss.sonatype.org
https://s01.oss.sonatype.org
~~~

Compatibility endpoint mới:

~~~text
https://ossrh-staging-api.central.sonatype.com
~~~

Ví dụ cấu hình URL Maven-like API cho Gradle:

~~~kotlin
publishing {
    repositories {
        maven {
            name = "ossrhStagingApi"
            url = uri(
                "https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/"
            )
            credentials {
                username = providers.gradleProperty("centralTokenUsername").orNull
                password = providers.gradleProperty("centralTokenPassword").orNull
            }
        }
    }
}
~~~

Ví dụ trên chỉ minh họa endpoint và nơi lấy credentials; cách inject secrets vào Gradle phải theo CI secret store của dự án.

Compatibility service chỉ là partial reimplementation của một phần Nexus 2 Staging APIs. Sonatype đã kiểm thử một số plugin như gradle-nexus/publish-plugin, nexus-staging-maven-plugin, Maven maven-deploy và Gradle maven-publish với các điều kiện riêng. Với Maven-like plugin như Gradle maven-publish, cần thêm manual endpoint để chuyển repository staging sang Central Publisher Portal; chỉ upload các file bằng PUT chưa đủ để deployment xuất hiện trong Portal.

Sau khi upload bằng compatibility service:
- Dùng Portal user token.
- Dùng endpoint compatibility mới.
- Với Maven-like plugin, gọi manual upload endpoint theo hướng dẫn Sonatype từ cùng IP đã upload.
- Nếu build lỗi và staging repository ở trạng thái không tốt, xử lý repository staging theo tài liệu trước khi tiếp tục.
- Không nhầm staging repository của compatibility service với deployment trong Portal; drop trên một dịch vụ không tự drop dữ liệu ở dịch vụ kia.

Nếu plugin không được liệt kê là đã kiểm thử hoặc có hành vi không tương thích, cân nhắc chuyển sang Portal API/plugin chính thức và gửi thông tin cấu hình/log cho Central Support.

## 10. Troubleshooting khi namespace hoặc quyền không khớp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/xử lý |
| --- | --- | --- |
| Đăng nhập được nhưng không thấy namespace | Đăng nhập nhầm identity, dùng social login thay account username/password OSSRH cũ | Đăng xuất, dùng đúng username/password cũ; đối chiếu authentication provider |
| Namespace không xuất hiện dù đúng account | Namespace chưa được gán đúng account hoặc migration record cần hỗ trợ | Gửi Central Support namespace, username cũ, server OSSRH và GAV đã publish |
| Namespace xuất hiện nhưng user không publish được | User không có quyền trên namespace cụ thể | Kiểm tra publisher users hoặc Organization → Namespaces → Edit Members |
| Có trong Organization nhưng không publish được | Member chưa được cấp namespace permission | Admin cấp quyền cho namespace cần dùng |
| Không thấy Organizations tab | Organization Management chưa được bật cho account hoặc không có quyền | Liên hệ Central Support |
| Invite đã gửi nhưng người dùng không thấy email | Portal không gửi email mời tự động theo hướng dẫn hiện tại | Người được mời đăng nhập Portal và kiểm tra Organizations → Invites |
| Invite hết hạn | Lời mời chưa được chấp nhận trong 7 ngày | Admin gửi lời mời mới |
| Dùng OSSRH token nhận HTTP 401 | Token cũ không dùng cho Portal compatibility service | Tạo Portal user token và cập nhật CI secrets |
| Token Portal hợp lệ nhưng upload bị từ chối | User chưa được cấp namespace permission hoặc GAV ngoài namespace | Kiểm tra quyền user và groupId của POM |
| Build vẫn gọi oss.sonatype.org/s01.oss.sonatype.org | Plugin/configuration còn endpoint OSSRH cũ | Cập nhật plugin, endpoint và credentials |
| Upload qua compatibility API nhưng không thấy deployment trong Portal | Thiếu manual endpoint hoặc sai IP/request flow đối với Maven-like plugin | Làm theo mục Ensuring Deployment Visibility trong tài liệu OSSRH Staging API |
| Không thể đăng ký lại namespace cũ | Namespace đã tồn tại/đã được chuyển | Không tạo namespace trùng; nhờ Central Support xác minh |
| issues.sonatype.org không mở được | Hệ thống ticket cũ đã bị decommission | Gửi email central-support@sonatype.com |

## 11. Quy trình yêu cầu Central Support khôi phục quyền

Nếu namespace hoặc publisher access không được hiển thị đúng sau khi đã đăng nhập đúng account:

1. Xác nhận username/password OSSRH cũ đã dùng.
2. Ghi lại namespace/groupId bị thiếu.
3. Ghi lại OSSRH server cũ (oss.sonatype.org hoặc s01.oss.sonatype.org).
4. Ghi các GAV đã publish thành công trước đây.
5. Liệt kê username/account cần giữ hoặc khôi phục quyền publish.
6. Gửi yêu cầu tới central-support@sonatype.com.
7. Chờ xác nhận từ Sonatype trước khi tạo namespace mới hoặc thay đổi quyền trên diện rộng.

Nếu yêu cầu thêm publisher mới cho namespace đã tồn tại, account gửi email cần là publisher đã đăng ký trên namespace đó; username cần thêm phải được đăng ký Portal trước. Nếu Organization Management đã khả dụng và người gửi là Admin, có thể mời thành viên qua Portal theo quy trình ở mục 6.

Mẫu nội dung support request:

~~~text
Subject: OSSRH namespace / publisher access verification after Portal migration

Hello Central Support,

We are verifying our OSSRH-to-Central Publisher Portal migration.

Legacy OSSRH account username:
Portal account username:
Legacy OSSRH server:
Expected namespace/groupId:
Previously published GAV examples:
Portal namespace currently visible: Yes/No
Publisher account(s) missing:
Organization name (if visible):
Observed issue:
Relevant screenshots or non-secret error logs:

Please verify that the namespace and the required publisher permissions
are associated with the correct Central Portal account.

Thank you.
~~~

Không gửi password, Portal token, OSSRH token, private key hoặc passphrase trong support request.

## 12. Checklist xác nhận migration namespace và quyền

### Account identity

- [ ] Đăng nhập Portal bằng đúng username/password đã dùng trên OSSRH.
- [ ] Đã kiểm tra không nhầm Google/GitHub account cùng email.
- [ ] Đã xác nhận account identity với nhóm release.

### Namespace

- [ ] Tất cả namespace/groupId mong đợi xuất hiện trong Portal.
- [ ] Tên namespace khớp với GAV đã phát hành trước đây.
- [ ] Trạng thái namespace cho phép publishing.
- [ ] Không tạo namespace mới trùng namespace OSSRH cũ.
- [ ] Nếu namespace thiếu, đã gửi Central Support để xác minh migration record.

### Publisher permissions

- [ ] Danh sách publisher users được đối chiếu với roster hiện tại.
- [ ] Organization đúng đã xuất hiện trong Portal.
- [ ] Admin/Member role được kiểm tra.
- [ ] Mỗi Member cần release được cấp quyền trên namespace tương ứng.
- [ ] Invitation đã được chấp nhận và chưa hết hạn.
- [ ] Người đã rời dự án không còn quyền không cần thiết.
- [ ] Audit Logs được kiểm tra nếu cần bằng chứng thay đổi quyền.

### Credentials và publishing process

- [ ] Đã tạo Portal user token mới.
- [ ] CI secret được cập nhật và bảo vệ.
- [ ] OSSRH token cũ không còn được dùng cho Portal.
- [ ] Endpoint OSSRH cũ đã được thay bằng Portal hoặc compatibility endpoint phù hợp.
- [ ] Plugin được kiểm tra tương thích và có manual endpoint nếu yêu cầu.
- [ ] Đã thực hiện release verification có kiểm soát.

## 13. Bài tập thực hành

1. Lập danh sách namespace và GAV của một dự án giả định đã publish qua OSSRH. Đối chiếu chúng với danh sách namespace trong Central Portal.
2. Đăng nhập bằng account OSSRH username/password cũ trong môi trường được cấp quyền. Ghi lại namespace nào hiển thị và account identity nào đang sử dụng.
3. So sánh trường hợp đăng nhập bằng account username/password cũ với account social login có cùng email. Giải thích vì sao hai identity có thể có quyền khác nhau.
4. Mở namespace publisher list và lập bảng publisher users. Đánh dấu user còn hoạt động và user cần được rà soát.
5. Trong Organization Management, kiểm tra Admin/Member role và namespace permission của một Member.
6. Mời một thành viên thử nghiệm vào Organization, chấp nhận invitation và cấp quyền namespace cần thiết. Ghi lại thời điểm invitation hết hạn nếu không được chấp nhận.
7. Tạo Portal user token trong tài khoản thử nghiệm và cập nhật secret của pipeline sandbox. Không đưa token vào source control.
8. Đổi endpoint của một plugin thử nghiệm từ OSSRH cũ sang Portal OSSRH Staging API compatibility service. Xác định manual endpoint cần thiết cho plugin Maven-like.
9. Mô phỏng lỗi HTTP 401 do dùng OSSRH token cũ. Viết runbook thay Portal token và xác minh lại.
10. Viết migration verification record gồm namespace, account identity, publisher permissions, Portal token rotation, endpoint và release smoke test.

## 14. Câu hỏi tự đánh giá

1. OSSRH đã kết thúc hoạt động vào ngày nào và trạng thái migration namespace hiện tại là gì?
2. Vì sao phải đăng nhập bằng đúng username/password đã dùng trên OSSRH?
3. Namespace xuất hiện trong Portal có đủ để kết luận mọi publisher cũ đã có quyền không?
4. Namespace khác user account và Portal user token như thế nào?
5. Làm thế nào kiểm tra publisher users của namespace?
6. Organization Admin và Member khác nhau ở quyền nào?
7. Vì sao Member trong Organization vẫn cần được cấp quyền trên từng namespace?
8. Invitation Organization hết hạn sau bao lâu và người được mời chấp nhận ở đâu?
9. Vì sao Portal user token không thể thay thế việc cấp namespace permission?
10. Vì sao OSSRH token cũ có thể gây HTTP 401 khi dùng Portal OSSRH Staging API?
11. Portal OSSRH Staging API là gì và nó khác Portal Publisher API như thế nào?
12. Vì sao Gradle maven-publish có thể cần manual endpoint để deployment xuất hiện trong Portal?
13. Khi namespace bị thiếu sau migration, vì sao nên liên hệ Central Support thay vì tạo namespace trùng?
14. Thông tin nào cần chuẩn bị trước khi yêu cầu Sonatype khôi phục publisher access?
15. Những bằng chứng nào đủ để nhóm xác nhận namespace, quyền và publishing credentials đã sẵn sàng?

## Tài liệu tham khảo

- Sonatype — [OSSRH Sunset](https://central.sonatype.org/pages/ossrh-eol/): ngày OSSRH kết thúc hoạt động, tất cả namespace được chuyển và cách đăng nhập bằng account cũ.
- Sonatype — [OSSRH Namespaces Are Now Visible in the Central Publisher Portal](https://central.sonatype.org/news/20241007_ossrh_accounts_visible_in_portal/): bối cảnh lịch sử về namespace visibility và giai đoạn migration năm 2024.
- Sonatype — [Register a Namespace](https://central.sonatype.org/register/namespace/): danh sách namespace, verification và publisher users.
- Sonatype — [Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/): Admin/Member roles, invitation, namespace permissions và audit logs.
- Sonatype — [Register to Publish Via the Central Portal](https://central.sonatype.org/register/central-portal/): tài khoản Portal và điều kiện publish.
- Sonatype — [Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/): tạo user token và quản lý token.
- Sonatype — [Publish OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/): compatibility service, Portal token, endpoint mới và manual endpoints.
- Sonatype — [What Happened to issues.sonatype.org?](https://central.sonatype.org/faq/what-happened-to-issues-sonatype-org/): Central Support, quy trình thêm publisher và thay thế hệ thống ticket cũ.

