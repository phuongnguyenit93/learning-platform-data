# Đăng ký Central Publisher Portal và xác định danh tính người phát hành

## 1. Vì sao cần xác định danh tính trước khi publish?

Maven Central là kho phân phối artifact công khai. Khi một thư viện được phát hành dưới tọa độ như:

~~~text
com.example.libs:slugify-core:1.2.0
~~~

người dùng cần tin rằng thành phần đó thực sự đến từ dự án hoặc tổ chức sở hữu namespace `com.example`. Nếu bất kỳ ai cũng có thể publish dưới một groupId mang tên tổ chức khác, người dùng có thể tải nhầm thư viện giả mạo hoặc không rõ nguồn gốc.

**Central Publisher Portal** của Sonatype giải quyết bài toán này bằng cách kết hợp tài khoản publisher, xác minh namespace và quyền publish. Trước khi gửi artifact, người phát hành cần làm rõ năm lớp danh tính/quyền hạn:

1. **User account:** tài khoản cá nhân dùng để đăng nhập Central Portal.
2. **Namespace:** không gian tên đã xác minh, xác định phạm vi groupId mà publisher được phép phát hành.
3. **Organization:** nhóm/công ty sở hữu một hoặc nhiều namespace, quản lý thành viên và quyền truy cập.
4. **User token:** thông tin xác thực cho máy build/CI gọi dịch vụ publish.
5. **GPG/PGP signing key:** khóa ký artifact, giúp consumer kiểm tra chữ ký của tệp.

Các lớp này có liên hệ với nhau nhưng không thay thế cho nhau. Đăng nhập Portal không tự động cấp quyền publish mọi groupId; có user token không chứng minh quyền sở hữu domain; chữ ký GPG cũng không thay thế xác minh namespace.

~~~mermaid
flowchart TD
    PERSON["Người phát hành"] --> ACCOUNT["Central Portal account"]
    ACCOUNT --> ORG["Organization"]
    ORG --> NAMESPACE["Namespace đã xác minh"]
    NAMESPACE --> GROUP["groupId được phép publish"]
    ACCOUNT --> TOKEN["User token"]
    TOKEN --> CI["Maven / Gradle / CI"]
    CI --> UPLOAD["Upload bundle"]
    KEY["GPG private key"] --> SIGN["Ký artifact"]
    SIGN --> UPLOAD
    GROUP --> UPLOAD
    UPLOAD --> CENTRAL["Maven Central"]
~~~

## 2. Phân biệt account, organization, namespace, groupId và token

| Thành phần | Trả lời câu hỏi | Vai trò |
| --- | --- | --- |
| Portal account | Ai đăng nhập? | Danh tính người dùng và địa chỉ liên hệ |
| Organization | Nhóm nào quản lý publisher? | Quản trị thành viên, quyền namespace và audit trail |
| Namespace | Phạm vi định danh nào đã được xác minh? | Ranh giới quyền publish và tín hiệu tin cậy cho người tiêu thụ |
| groupId | Artifact được định danh trong Maven ra sao? | Thành phần G của GAV |
| User token | Build tool xác thực upload bằng gì? | Credential dùng cho API/plugin publish |
| GPG/PGP key | Ai ký nội dung artifact? | Tạo và xác minh chữ ký của tệp |

Ví dụ:

~~~text
Namespace được xác minh: com.example
Artifact:
  groupId:    com.example.libs
  artifactId: slugify-core
  version:    1.2.0
GAV:
  com.example.libs:slugify-core:1.2.0
~~~

Namespace là ranh giới quyền publisher. `groupId` là một phần tọa độ của artifact. Một namespace cha như `com.example` có thể bao phủ các namespace con như `com.example.libs`; Sonatype mô tả namespace family theo quan hệ cha/con, trong đó quyền với namespace cha bao gồm các namespace con.

Vì vậy, không nên coi mọi chuỗi Java package là namespace đã được cấp quyền. Tên package trong mã nguồn có thể khác groupId; điều quyết định là namespace đã được xác minh và quyền publish tương ứng trên Portal.

## 3. Tạo tài khoản Central Publisher Portal

### 3.1. Đăng ký account

Mở [Central Publisher Portal](https://central.sonatype.com/) và chọn **Sign In**. Portal hiện hỗ trợ:

- Đăng nhập bằng Google.
- Đăng nhập bằng GitHub.
- Tạo tài khoản với username và password.

Khi đăng ký, cung cấp email hợp lệ mà bạn có thể truy cập. Sonatype cần địa chỉ này để hoàn tất xác minh và liên hệ khi có yêu cầu hỗ trợ về tài khoản/publishing.

Một số lưu ý khi chọn account:

- Với dự án cá nhân, có thể dùng account cá nhân gắn với GitHub hoặc email do bạn quản lý.
- Với thư viện của công ty, nên thống nhất ai là người quản trị namespace và sử dụng organization để phân quyền publisher.
- Nên dùng tài khoản cá nhân có danh tính rõ ràng cho từng thành viên thay vì chia sẻ một password đăng nhập giữa cả nhóm. Organization hỗ trợ thành viên và audit log để theo dõi hành động.
- Dùng email có thể duy trì lâu dài; mất quyền truy cập email hoặc account có thể khiến quá trình khôi phục publisher access khó hơn.

Theo tài liệu Portal, username không thể đổi sau khi tạo. Nếu cần đổi tên đăng nhập, phải tạo account khác và xử lý lại quyền truy cập. Thay đổi full name/email có thể cần liên hệ Central Support theo phương thức đăng ký ban đầu.

### 3.2. Xác minh email và giữ quyền truy cập

Hoàn tất bước xác minh được Portal yêu cầu. Đảm bảo email có thể nhận thư trong thời gian dài, không chỉ dùng một địa chỉ tạm thời của nhân viên sắp rời dự án.

Email account còn là kênh để gửi yêu cầu hỗ trợ. Nếu tổ chức thay đổi nhân sự hoặc domain email, hãy lập kế hoạch chuyển quyền trong organization và namespace trước khi account cũ mất khả năng đăng nhập.

### 3.3. Tài khoản đăng nhập khác với tài khoản GitHub của dự án

Đăng nhập Portal bằng GitHub có thể giúp tạo namespace cá nhân `io.github.<username>`. Cơ chế này dựa trên danh tính GitHub username dùng để đăng nhập; nó **không tự động tạo namespace `io.github.<organization>`** cho mọi tổ chức GitHub.

Nếu dự án thuộc tổ chức, hãy xác định domain công ty hoặc namespace tổ chức đã được xác minh và được quản trị đúng. Không suy luận quyền publish từ việc bạn chỉ là collaborator trong một repository GitHub.

## 4. Chọn namespace phù hợp với dự án

### 4.1. Namespace theo domain DNS

Cách phổ biến cho tổ chức là đảo ngược domain mà tổ chức kiểm soát.

| Domain được kiểm soát | Namespace thường dùng |
| --- | --- |
| `example.com` | `com.example` |
| `acme.dev` | `dev.acme` |
| `springframework.org` | `org.springframework` |
| `my-domain.com` | `com.my-domain` |

Nếu công ty kiểm soát `example.com`, có thể chọn namespace `com.example` và tổ chức các thư viện dưới những groupId con như `com.example.platform` hoặc `com.example.security`.

Một số quy tắc:

- Domain phải do cá nhân/tổ chức có thẩm quyền kiểm soát.
- Namespace đảo ngược domain theo đúng thứ tự; không tự thêm subdomain không liên quan.
- Dấu gạch nối trong groupId được chấp nhận, kể cả khi nó không phù hợp với tên Java package.
- Namespace nên phản ánh chủ sở hữu lâu dài của thư viện, không nên phụ thuộc vào tên sản phẩm ngắn hạn.
- Trước khi chọn, kiểm tra namespace đã được đăng ký hoặc thuộc một publisher khác hay chưa.

Không chọn namespace của một thương hiệu/tổ chức khác chỉ vì tên đó đang trống hoặc có vẻ phù hợp. Namespace vừa định danh vừa tạo niềm tin về nguồn phát hành.

### 4.2. Namespace theo tài khoản code hosting cá nhân

Sonatype hỗ trợ một số namespace gắn với username trên dịch vụ lưu trữ mã nguồn:

| Dịch vụ | Namespace dạng cá nhân |
| --- | --- |
| GitHub | `io.github.myusername` |
| GitLab | `io.gitlab.myusername` |
| Gitee | `io.gitee.myusername` |
| Bitbucket | `io.bitbucket.myusername` |

Nếu đăng ký Portal bằng GitHub, trong nhiều trường hợp Portal tự xác minh và cấp namespace `io.github.<github username>`. Với GitHub, cơ chế tự động hiện áp dụng username cá nhân; không mặc định áp dụng cho tên GitHub organization.

Với namespace cá nhân trên các code hosting service được hỗ trợ, Portal có thể yêu cầu chứng minh quyền kiểm soát account bằng một repository công khai tạm thời có tên là verification key được cấp. Làm theo đúng hướng dẫn hiển thị cho namespace đang đăng ký; sau khi xác minh thành công, repository tạm có thể được xóa nếu không còn cần thiết.

### 4.3. Namespace cha và namespace con

Ví dụ một tổ chức có namespace cha `com.example`, có thể phân chia:

~~~text
com.example
├── com.example.platform
├── com.example.logging
├── com.example.security
└── com.example.testing
~~~

Quyền publish trên namespace cha bao gồm các namespace con trong namespace family theo mô hình của Sonatype. Điều này giúp tổ chức không phải xác minh lại domain cho từng nhóm thư viện con.

Cần cân nhắc trước khi chọn namespace cha quá rộng. Cấp quyền cho namespace cha có thể cho phép publisher phát hành dưới toàn bộ cây namespace con; chỉ người và nhóm thật sự cần quyền này mới nên được cấp.

## 5. Đăng ký và xác minh namespace bằng DNS TXT

### 5.1. Tạo yêu cầu namespace trên Portal

Sau khi đăng nhập:

1. Mở menu account ở góc trên bên phải.
2. Chọn **View Namespaces**.
3. Chọn **Add Namespace**.
4. Nhập namespace đã chọn, ví dụ `com.example`.
5. Submit yêu cầu.
6. Portal tạo request ở trạng thái **Unverified** và cung cấp **Verification Key**.
7. Mở hướng dẫn xác minh, sao chép key do Portal tạo.

Không tự tạo verification key. Giá trị cần dùng là key gắn với request cụ thể của bạn.

### 5.2. Thêm DNS TXT record

Với namespace `com.example`, Sonatype kiểm tra domain `example.com`. Hệ thống không kiểm tra `com.example.com` hoặc `maven-central.example.com`.

Thêm một bản ghi TXT tại DNS registrar hoặc DNS provider đang quản lý domain:

~~~text
Record type: TXT
Name/Host:   giá trị tương ứng với domain gốc theo DNS provider
Value:       Verification Key do Central Portal cấp
TTL:         theo cấu hình DNS của tổ chức
~~~

Trường Name/Host khác nhau giữa các nhà cung cấp DNS. Một số giao diện yêu cầu `@` cho root domain; một số giao diện nhận trực tiếp tên domain. Hãy làm theo tài liệu của DNS provider và xác nhận bản ghi được publish ở đúng domain gốc.

Có thể kiểm tra DNS sau khi lưu:

~~~powershell
Resolve-DnsName -Type TXT example.com
~~~

Hoặc trên Linux/macOS:

~~~bash
dig TXT example.com
~~~

Đầu ra phải có TXT value tương ứng với Verification Key. Không đưa key thật của namespace vào tài liệu công khai, issue hoặc chat không cần thiết; key chỉ dùng để chứng minh quyền kiểm soát domain cho request đang xác minh.

### 5.3. Chỉ yêu cầu Verify sau khi TXT đã nhìn thấy

Sau khi DNS record được công bố và kiểm tra thấy từ resolver phù hợp:

1. Quay lại trang namespace trên Central Portal.
2. Chọn **Verify Namespace**.
3. Xác nhận request.
4. Theo dõi trạng thái **Verification Pending** rồi **Verified**.
5. Khi trạng thái thành Verified, namespace mới sẵn sàng làm căn cứ cấp quyền publish.

Không bấm xác nhận trước khi DNS TXT tồn tại. Nếu xác minh trước, kết quả NXDOMAIN có thể được cache; phải chờ cache hết hạn rồi mới thử lại. Sonatype cho biết xác minh thường hoàn thành sau vài phút nếu record chính xác; nếu kéo dài nhiều giờ hoặc báo lỗi, xem lịch sử xác minh và liên hệ Central Support kèm bằng chứng.

~~~mermaid
flowchart TD
    A["Đăng nhập Portal"] --> B["Add Namespace"]
    B --> C["Portal tạo Verification Key"]
    C --> D["Thêm TXT vào DNS root domain"]
    D --> E["Kiểm tra TXT đã public"]
    E --> F{"TXT đúng domain và value?"}
    F -->|Chưa| D
    F -->|Rồi| G["Confirm Verify Namespace"]
    G --> H["Verification Pending"]
    H --> I{"Portal xác nhận?"}
    I -->|Có| J["Verified"]
    I -->|Không| K["Xem history / sửa DNS / liên hệ support"]
~~~

### 5.4. Những lỗi DNS thường gặp

| Triệu chứng | Nguyên nhân | Cách kiểm tra |
| --- | --- | --- |
| Portal không tìm thấy TXT | TXT đặt sai domain hoặc host | Với `com.example` phải kiểm tra `example.com` |
| TXT đã thêm nhưng verify vẫn fail | DNS chưa propagate hoặc resolver đang cache | Dùng `dig TXT`/`Resolve-DnsName` ở nhiều resolver |
| Có TXT nhưng value không khớp | Copy thiếu ký tự, thừa dấu ngoặc kép hoặc dán nhầm key cũ | So sánh nguyên văn với Verification Key hiện tại |
| NXDOMAIN sau khi bấm Verify sớm | DNS chưa tồn tại tại thời điểm Portal kiểm tra và NXDOMAIN bị cache | Chờ cache hết hạn rồi thử lại |
| Domain do nhà cung cấp khác quản lý | Sửa bản ghi ở sai DNS zone | Kiểm tra nameserver authoritative của domain |
| Namespace đã thuộc publisher khác | Có request hoặc namespace cũ đang sở hữu domain | Kiểm tra account và liên hệ Central Support |

## 6. Xác minh bằng code hosting service

Nếu namespace dùng personal groupId theo GitHub, GitLab, Gitee hoặc Bitbucket, hãy làm theo hướng dẫn Portal cho đúng dịch vụ.

Quy trình điển hình cho code hosting verification:

1. Tạo request namespace trong Central Portal.
2. Sao chép Verification Key do Portal cấp.
3. Tạo một repository **public** trên đúng account code hosting.
4. Đặt tên repository chính xác bằng Verification Key.
5. Chờ Portal xác minh quyền kiểm soát account/repository.
6. Sau khi namespace chuyển sang Verified, có thể xóa repository tạm.

Ví dụ minh họa cho GitLab:

~~~text
Namespace: io.gitlab.myusername
Repository tạm:
https://gitlab.com/myusername/<verification-key>
~~~

Với GitHub account login, Portal thường tự cấp namespace cá nhân `io.github.<username>`. Nếu không xuất hiện, kiểm tra account đăng nhập và hướng dẫn namespace hiện hành; liên hệ Central Support khi cần.

Không dùng một repository của cá nhân để xác minh namespace công ty nếu tổ chức không kiểm soát account đó. Namespace cần phản ánh đúng quyền sở hữu và trách nhiệm phát hành lâu dài.

## 7. Organization và phân quyền publisher

### 7.1. Organization là lớp quản trị nhóm

Một organization đại diện cho công ty, nhóm dự án hoặc cộng đồng mã nguồn mở sở hữu một hay nhiều namespace. Organization giúp:

- Quản lý thành viên và vai trò.
- Gán quyền publish theo namespace.
- Theo dõi hành động qua audit log.
- Thu hồi quyền khi thành viên rời dự án.
- Quản lý nhiều namespace dưới cùng một chủ thể.

Khi bạn tạo namespace mới, Portal tự liên kết namespace với organization cùng tên nếu đã tồn tại. Nếu chưa có organization phù hợp, Portal tạo organization mới và đặt bạn làm administrator.

Nếu bạn chưa thuộc namespace nào, bạn không thể tự gia nhập organization. Admin của organization cần mời bạn.

### 7.2. Hai vai trò thành viên

Tài liệu Organization Management hiện mô tả hai vai trò:

| Vai trò | Quyền chính |
| --- | --- |
| **Admin** | Quản lý thành viên, mời/xóa thành viên, quản lý namespace và quyền, xem audit log, suspend/reinstate member |
| **Member** | Publish vào namespace đã được cấp quyền; không quản lý thành viên hoặc xem audit log |

Admin có quyền truy cập các namespace trong organization. Member chỉ publish được vào namespace được cấp. Vì vậy, không nên cấp Admin cho mọi người chỉ để họ có thể phát hành một thư viện.

Một số thao tác quản trị có quy tắc bảo vệ: admin mới được bổ nhiệm có giai đoạn probation 30 ngày, trong đó một số thao tác như xóa thành viên, thăng cấp admin hoặc suspend/reinstate bị giới hạn. Admin không thể xóa/suspend admin khác; admin cuối cùng không thể tự rời organization. Portal cũng yêu cầu lý do cho các thao tác quản trị được quy định.

### 7.3. Mời thành viên và cấp namespace permission

Admin có thể mời publisher:

1. Mở **Publish → Organizations**.
2. Chọn organization.
3. Mở tab **Members**.
4. Chọn **Invite Members**.
5. Nhập email account Central Portal của người được mời.
6. Gửi lời mời.

Lưu ý: thao tác mời không nhất thiết gửi email thông báo. Người được mời cần đăng nhập Portal và chấp nhận invitation trong tab Organizations. Invitation chưa được chấp nhận sẽ hết hạn sau 7 ngày; admin phải mời lại nếu cần.

Sau khi thành viên tham gia organization:

- Mở tab **Namespaces** để chọn namespace và **Edit Members**.
- Cấp hoặc thu hồi quyền cho từng member.
- Hoặc từ tab **Members**, mở quyền namespace của một member để gán nhiều namespace cùng lúc.
- Kiểm tra lại danh sách thành viên và namespace trước khi release.

Khi thành viên nghỉ việc hoặc không còn tham gia dự án, admin cần thu hồi quyền publish tương ứng. Organization có audit log ghi nhận thời gian, người thực hiện, hành động, namespace và đối tượng bị tác động.

## 8. User token: danh tính cho build tool và CI

### 8.1. Token dùng để làm gì?

Central Publisher Portal yêu cầu **user token** để publish artifact. Token cho phép Maven plugin, Gradle integration hoặc Publisher API xác thực upload mà không dùng password đăng nhập Portal.

User token khác với:

- Password đăng nhập account.
- Verification Key dùng trong DNS/repository để chứng minh namespace.
- GPG private key dùng ký artifact.

Một user token chỉ có thể publish trong phạm vi namespace mà publisher account được cấp quyền. Token không tự cấp quyền cho namespace chưa Verified hoặc chưa được organization grant.

### 8.2. Tạo token

1. Đăng nhập Central Portal bằng account có quyền publish.
2. Mở trang [User Tokens](https://central.sonatype.com/usertoken).
3. Chọn **Generate User Token**.
4. Đặt display name để nhận biết token, ví dụ `ci-release-project-a`.
5. Chọn expiration phù hợp với chính sách.
6. Tạo token và lưu credential an toàn ngay khi Portal hiển thị.

Portal không cho xem lại giá trị token sau khi đóng cửa sổ tạo. Nếu mất token, tạo token thay thế và cập nhật cấu hình publish. Chọn thời hạn ngắn phù hợp khả năng rotate; không tạo token vô thời hạn nếu tổ chức có thể quản lý vòng đời credential.

### 8.3. Lưu token trong CI/CD

Lưu token vào secret manager hoặc CI protected variables. Không:

- Commit token vào `pom.xml`, `build.gradle.kts`, `settings.xml` hoặc file cấu hình trong Git.
- Ghi token vào log hoặc output debug.
- Dán token vào ticket, chat hoặc email.
- Dùng chung một token trong nhiều project không liên quan nếu có thể tách credential.
- Dùng password account thay user token trong pipeline.

Ví dụ cách tham chiếu biến môi trường trong cấu hình Maven `settings.xml` (tên biến là minh họa):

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

Các biến môi trường được cấp bởi secret store của CI ở thời điểm chạy. Không ghi giá trị thật vào file hoặc tài liệu. Tên server ID phải khớp cấu hình publishing plugin của dự án.

Nếu token hết hạn hoặc bị lộ, thu hồi/thay thế token và cập nhật pipeline. Sau khi rotate, chạy một lần xác thực trên môi trường thử nghiệm trước khi dùng cho release.

## 9. GPG/PGP key là một danh tính kỹ thuật riêng

Central Portal user token xác thực **quyền upload**. GPG/PGP key ký artifact để consumer có thể xác minh chữ ký. Hai loại credential này phục vụ hai việc khác nhau.

| Credential | Dùng ở đâu | Chứng minh điều gì |
| --- | --- | --- |
| Portal login | Trình duyệt Central Portal | Người dùng đăng nhập account |
| Portal user token | Maven/Gradle/API publishing | Request upload được xác thực theo publisher account |
| DNS TXT verification key | DNS domain | Người đăng ký có khả năng kiểm soát domain |
| Code-hosting verification repository | GitHub/GitLab/Gitee/Bitbucket | Người đăng ký kiểm soát account/repository tương ứng |
| GPG/PGP private key | Bước ký artifact | Tạo chữ ký tương ứng với public key |

Không gửi private key, passphrase hoặc Portal token cho đồng nghiệp hay Central Support. Central Support nêu rõ họ không yêu cầu password, publishing token hoặc PGP private key. Nếu ai yêu cầu gửi các bí mật này để “xác minh account”, hãy dừng và xác nhận qua kênh hỗ trợ chính thức.

Public key và fingerprint có thể được công bố để consumer xác minh chữ ký; private key luôn cần được bảo vệ. Khi thay đổi người quản trị hoặc key, cần có kế hoạch chuyển tiếp trust và cập nhật tài liệu xác minh.

## 10. Quy trình onboarding publisher cho một công ty

Giả sử công ty sở hữu domain `example.com` và muốn publish thư viện dưới `com.example`.

| Bước | Người phụ trách | Việc cần làm | Bằng chứng hoàn tất |
| --- | --- | --- | --- |
| 1. Chọn namespace | Owner dự án / domain admin | Chốt `com.example` và phạm vi groupId con | Quyết định namespace được duyệt |
| 2. Tạo Portal account | Publisher cá nhân | Đăng ký account, xác minh email | Có thể đăng nhập Portal |
| 3. Tạo namespace | Publisher / domain admin | Add Namespace và lấy verification key | Namespace request ở trạng thái Unverified |
| 4. Xác minh domain | DNS admin | Thêm TXT ở `example.com` và xác minh | Portal báo Verified |
| 5. Quản lý organization | Organization admin | Xác nhận organization và namespace liên kết | Namespace hiển thị đúng organization |
| 6. Cấp quyền | Admin | Mời member, grant namespace permission | Member có quyền publish cần thiết |
| 7. Tạo token | Publisher được cấp quyền | Generate user token có tên và expiration | Credential lưu trong secret store |
| 8. Cấu hình CI | Maintainer build | Tham chiếu token từ secret, thiết lập GPG signing | Pipeline có thể xác thực ở bước publish |
| 9. Kiểm thử release | Release owner | Publish candidate, xem validation và kiểm tra artifact | Có bằng chứng release thành công |

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant CP as Central Portal
    participant DNS as DNS Admin
    participant OA as Organization Admin
    participant CI as Build / CI
    P->>CP: Create account and namespace request
    CP-->>P: Verification key
    P->>DNS: Request TXT record
    DNS-->>CP: DNS TXT published
    P->>CP: Verify namespace
    CP-->>P: Namespace Verified
    CP->>OA: Map namespace to organization
    OA->>CP: Invite member and grant namespace
    P->>CP: Generate user token
    P->>CI: Store token in secret manager
    CI->>CP: Authenticate publish request
    CP-->>CI: Accept authorized upload
~~~

Một tổ chức nên ghi rõ ai sở hữu domain, ai quản trị organization, ai được publish, ai giữ khóa ký và ai phê duyệt release. Điều này giúp dự án tiếp tục phát hành khi một cá nhân nghỉ việc hoặc thay đổi vai trò.

## 11. Trường hợp publisher cá nhân và publisher tổ chức

| Tiêu chí | Publisher cá nhân | Publisher tổ chức |
| --- | --- | --- |
| Account | Account cá nhân có email duy trì được | Account cá nhân của từng thành viên |
| Namespace | Thường dùng `io.github.username` hoặc domain cá nhân | Domain tổ chức, ví dụ `com.example` |
| Quyền sở hữu | Cá nhân chịu trách nhiệm | Organization và namespace được quản lý chung |
| Onboarding | Tự đăng ký và xác minh | Admin phối hợp DNS/domain owner và publisher |
| Token | Token của account cá nhân có quyền publish | Token của account thành viên được cấp quyền |
| Thay đổi nhân sự | Chủ account cần giữ quyền truy cập lâu dài | Admin có thể mời, thu hồi và điều chỉnh quyền |
| Audit | Lịch sử account/publish | Organization audit log hỗ trợ theo dõi thành viên và namespace |

Với dự án mã nguồn mở do một cộng đồng duy trì, cần quyết định namespace đại diện cho cá nhân, tổ chức phi lợi nhuận hay dự án có domain riêng. Đừng dùng namespace cá nhân của một contributor nếu dự án cần chuyển quyền duy trì lâu dài sang tổ chức.

## 12. Xử lý account và namespace đã tồn tại hoặc chuyển từ OSSRH

Một số hướng dẫn cũ trên Internet vẫn mô tả OSSRH, Nexus Staging và quy trình mở ticket để đăng ký namespace. **OSSRH đã kết thúc vòng đời từ ngày 30-06-2025**; luồng publish mới sử dụng Central Publisher Portal.

Nếu đã từng publish qua OSSRH:

- Đăng nhập Central Portal bằng account cũ mà bạn dùng cho OSSRH và kiểm tra namespace đã được chuyển/mapping chưa.
- Nếu không thấy namespace, xác nhận bạn đang dùng đúng account có quyền publisher; một account mới hoặc social login khác không tự nhận quyền cũ.
- Nếu namespace bị báo đã tồn tại hoặc không thể đăng ký lại, kiểm tra namespace/organization và liên hệ Central Support để xác định chủ sở hữu và quyền.
- Cập nhật build process sang Portal token và cơ chế publish được hỗ trợ hiện tại; không áp dụng máy móc các endpoint, credential hoặc plugin cũ.
- Không tạo một namespace khác chỉ để né xung đột nếu groupId đã gắn với release hiện có.

Namespace đã gắn với artifact công khai có liên hệ đến tính bất biến và lịch sử publisher. Việc chuyển quyền cần được xử lý có kiểm soát, không nên thử chiếm namespace bằng account khác.

## 13. Những tình huống thường gặp

| Tình huống | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Đăng nhập được nhưng không thấy namespace | Đăng nhập nhầm account/provider; namespace thuộc account khác hoặc legacy | Kiểm tra account, namespace list, hỏi admin và Central Support |
| Không thể đăng ký `com.example` | Namespace đã được publisher khác đăng ký hoặc vướng legacy OSSRH | Xác minh quyền domain, kiểm tra tổ chức sở hữu, liên hệ support |
| TXT record không được phát hiện | Sai domain, sai verification key hoặc DNS chưa propagate | Với `com.example` kiểm tra `example.com`, xác nhận TXT value |
| GitHub account không có namespace tự động | Account/username khác hoặc namespace tự động không được provision | Kiểm tra username đăng nhập và liên hệ support nếu cần |
| GitHub organization muốn dùng `io.github.org` | Cơ chế tự động chỉ áp dụng GitHub username cá nhân | Chọn namespace domain tổ chức và xác minh quyền phù hợp |
| Member vào organization nhưng không publish được | Chưa được grant namespace permission hoặc đang dùng account khác | Admin kiểm tra namespace access và account provider |
| Invitation không thấy trong email | Portal hiển thị pending invite trong account người nhận | Người nhận đăng nhập Portal và accept trong Organizations |
| Invitation đã hết hạn | Pending invite quá 7 ngày | Admin gửi lại lời mời |
| CI báo unauthorized | Token sai, hết hạn, bị rotate hoặc account chưa có namespace permission | Kiểm tra secret, token status và quyền publisher |
| GPG signing pass nhưng upload bị từ chối | Chữ ký không thay thế Portal token/namespace authorization | Kiểm tra user token và namespace permission |
| Upload token đúng nhưng chữ ký sai | Portal token và GPG key là hai cơ chế độc lập | Kiểm tra signing key, public key và file signature |
| Central Support yêu cầu password/private key | Không phù hợp chính sách credential support | Không gửi bí mật; chỉ làm theo quy trình chính thức |

## 14. Kiểm tra cuối trước khi cấp quyền publish

Trước khi cho phép một publisher chạy release, admin hoặc release owner nên xác nhận:

### Danh tính

- [ ] Account Central Portal đã đăng ký và email còn truy cập được.
- [ ] Đã xác nhận đúng phương thức đăng nhập và username/provider.
- [ ] Account thuộc organization mong muốn.
- [ ] Người dùng hiểu user token và GPG key là hai credential khác nhau.

### Namespace

- [ ] Namespace phù hợp với domain hoặc code-hosting account được kiểm soát.
- [ ] GroupId dự kiến nằm trong namespace đã xác minh.
- [ ] DNS TXT hoặc code-hosting verification hoàn tất.
- [ ] Portal hiển thị namespace ở trạng thái Verified.
- [ ] Không có xung đột namespace hoặc quyền legacy chưa giải quyết.

### Organization và quyền

- [ ] Organization có admin chịu trách nhiệm.
- [ ] Member chỉ được cấp quyền vào namespace cần thiết.
- [ ] Invitation đã được chấp nhận trong Portal.
- [ ] Thành viên rời dự án được thu hồi quyền.
- [ ] Audit log được dùng để kiểm tra các thay đổi quản trị.

### Credential và CI

- [ ] User token được tạo cho publisher có quyền phù hợp.
- [ ] Token có tên, expiration và được lưu trong secret manager.
- [ ] Token không xuất hiện trong Git, log hoặc tài liệu.
- [ ] GPG private key được quản lý riêng, có kế hoạch backup/rotation.
- [ ] Pipeline publish chỉ chạy trong ngữ cảnh release được bảo vệ.

## 15. Câu hỏi tự đánh giá

1. Vì sao đăng nhập thành công vào Central Portal chưa đủ để publish artifact dưới `com.example`?
2. Namespace khác `groupId` ở điểm nào? Namespace cha có ảnh hưởng gì tới quyền publish của namespace con?
3. Với namespace `com.example`, Sonatype kiểm tra TXT record ở domain nào? Vì sao thêm TXT ở `com.example.com` có thể thất bại?
4. GitHub login có thể tự tạo namespace nào? Điều đó có tự động cấp `io.github.<organization>` không?
5. Organization Admin và Member có quyền khác nhau ra sao? Vì sao không nên cấp Admin cho tất cả publisher?
6. User token, DNS verification key và GPG private key được dùng ở những bước nào?
7. Nếu một member không thể publish dù đã vào organization, cần kiểm tra những quyền nào?
8. Nếu namespace đã thuộc một account cũ hoặc OSSRH, tại sao không nên tự tạo groupId khác để né vấn đề?
9. Khi nhân viên rời công ty, tổ chức cần xử lý account, namespace permission, token và signing key như thế nào?

## Tài liệu tham khảo

- Sonatype — [Register to Publish Via the Central Portal](https://central.sonatype.org/register/central-portal/): tạo account, email, namespace và organization.
- Sonatype — [Register a Namespace](https://central.sonatype.org/register/namespace/): chọn namespace, thêm request và xác minh DNS/code hosting.
- Sonatype — [What is the difference between a groupId and a namespace?](https://central.sonatype.org/faq/namespaces-vs-groupids/): phân biệt tọa độ Maven và quyền namespace.
- Sonatype — [How to set the TXT record](https://central.sonatype.org/faq/how-to-set-txt-record/): domain chính xác cần kiểm tra và cách cấu hình TXT.
- Sonatype — [Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/): Admin/Member, namespace permissions, invitations và audit logs.
- Sonatype — [Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/): tạo user token và quản lý expiration.
- Sonatype — [Support and Credential Security](https://central.sonatype.org/pages/support/): kênh hỗ trợ và quy tắc không gửi credential.
- Sonatype — [OSSRH Sunset](https://central.sonatype.org/news/20250326_ossrh_sunset/): thời điểm OSSRH kết thúc và hướng chuyển sang Central Portal.

