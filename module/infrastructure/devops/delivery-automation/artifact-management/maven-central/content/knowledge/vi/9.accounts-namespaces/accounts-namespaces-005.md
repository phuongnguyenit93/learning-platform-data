# Phân biệt quyền quản lý tổ chức với quyền xuất bản vào namespace

Trong Central Publisher Portal, một người có thể là thành viên của tổ chức nhưng chưa chắc được phép phát hành mọi thư viện của tổ chức đó. Ngược lại, một người được cấp quyền xuất bản vào một namespace có thể phát hành artifact trong phạm vi được giao mà không cần quyền quản trị thành viên hay xem audit log.

Để vận hành nhóm phát hành Maven Central an toàn, cần phân biệt ba lớp: **tài khoản đăng nhập (user account)** xác định ai đang thao tác; **tổ chức (organization)** quản lý thành viên và vai trò quản trị; **namespace** xác định phạm vi groupId mà người dùng được phép publish. Portal dùng các lớp này cùng với user token để xác thực yêu cầu upload và kiểm tra quyền phát hành.

Bài học thuộc chương **Tài khoản và namespace** của dịch vụ quản lý vòng đời thư viện JVM. Trọng tâm là phân biệt quyền quản lý tổ chức với quyền xuất bản vào namespace, từ lúc đăng ký tài khoản và xác minh namespace đến lúc cấp quyền cho thành viên, cấu hình CI/CD và xử lý lỗi truy cập.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt tài khoản Central Portal, organization, namespace, groupId và GAV.
2. Giải thích vì sao tạo tài khoản hoặc được mời vào organization chưa tự động cho phép publish mọi groupId.
3. So sánh quyền Admin và Member trong Organization Management.
4. Xác định phạm vi publish từ quyền được cấp trên namespace và quan hệ namespace cha/con.
5. Mô tả quy trình xác minh namespace qua DNS TXT hoặc dịch vụ lưu trữ mã nguồn.
6. Cấp quyền namespace cho đúng thành viên và kiểm soát lời mời, thay đổi vai trò, đình chỉ và audit log.
7. Tạo Portal user token cho CI/CD và phân biệt token xác thực với quyền publish, khóa ký artifact.
8. Chẩn đoán lỗi do sai tài khoản, thiếu quyền organization, thiếu namespace permission hoặc token không hợp lệ.

## 2. Bốn khái niệm cần tách biệt

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **User account** | Ai đăng nhập Central Publisher Portal? | Một người dùng đăng nhập bằng GitHub, Google hoặc username/password |
| **Organization** | Nhóm/công ty nào quản lý thành viên và namespace? | `acme-platform` |
| **Namespace** | Người dùng được publish dưới tiền tố groupId nào? | `com.acme.platform` |
| **GAV** | Artifact cụ thể nào được khai báo và tải? | `com.acme.platform:telemetry-core:1.4.0` |

Một organization có thể sở hữu nhiều namespace. Một namespace là phạm vi định danh và phân quyền cho các artifact trên Maven Central. GAV gồm `groupId`, `artifactId`, `version` để xác định thành phần cụ thể. `groupId` thường bắt đầu bằng namespace mà publisher được cấp quyền.

```mermaid
flowchart TD
    U["User account<br/>Danh tính đăng nhập"]
    O["Organization<br/>Nhóm quản lý thành viên"]
    N1["Namespace A<br/>com.acme.platform"]
    N2["Namespace B<br/>com.acme.payments"]
    G["groupId: com.acme.platform.telemetry"]
    GAV["GAV:<br/>com.acme.platform.telemetry:core:1.4.0"]
    U -->|"Admin / Member"| O
    O -->|"sở hữu, quản lý quyền"| N1
    O -->|"sở hữu, quản lý quyền"| N2
    N1 -->|"prefix của"| G
    G --> GAV
```

**Điểm mấu chốt:** Organization Admin là vai trò quản lý organization; quyền publish thực tế được xác định theo namespace. Thành viên Member chỉ publish namespace mà họ được cấp quyền. Một tài khoản có thể đăng nhập thành công nhưng vẫn bị từ chối publish nếu namespace của groupId chưa được xác minh hoặc chưa cấp quyền cho tài khoản đó. [Sonatype — Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/)

Trong một số màn hình/tài liệu namespace, quyền ở cấp namespace được gọi là **publisher permission**. Đây là quyền phát hành trong phạm vi namespace. Nó không đồng nghĩa với vai trò **Admin** hoặc **Member** của organization: Admin/Member điều khiển quản trị organization, còn publisher permission xác định phạm vi groupId được phép publish.

## 3. Tài khoản đăng nhập không phải namespace

### 3.1. Tạo tài khoản Central Publisher Portal

Người phát hành bắt đầu tại [Central Publisher Portal](https://central.sonatype.com/). Portal hỗ trợ đăng nhập qua Google, GitHub hoặc username/password. Hãy sử dụng email hợp lệ mà người dùng có thể truy cập để hoàn tất đăng ký và nhận hỗ trợ khi cần.

Tài khoản đăng nhập đại diện cho **một danh tính người dùng**. Nó không tự chứng minh rằng người đó đại diện cho mọi công ty, dự án hay domain mà họ muốn phát hành artifact. Việc đăng nhập bằng GitHub cũng không đồng nghĩa có quyền phát hành dưới mọi namespace của GitHub hoặc tổ chức GitHub mà người dùng tham gia.

Một người có thể có nhiều tài khoản qua các nhà cung cấp đăng nhập khác nhau, ví dụ một tài khoản Google và một tài khoản GitHub dùng cùng email. Khi kiểm tra quyền, cần xác nhận đúng tài khoản/nhà cung cấp xác thực đã được mời và được cấp namespace access. Email trùng nhau không nên được xem là bằng chứng rằng mọi danh tính đã được gộp quyền.

### 3.2. Tạo organization và liên kết namespace

Organization đại diện cho một công ty, nhóm dự án hoặc cộng đồng phát hành. Nó chứa:

- Tên hiển thị của organization.
- Danh sách thành viên và vai trò Admin/Member.
- Các namespace đã xác minh gắn với organization.
- Audit trail ghi nhận hoạt động quản trị và namespace.

Khi người dùng tạo namespace mới, Central Portal sẽ ánh xạ namespace vào organization hiện có cùng tên nếu có. Nếu chưa có organization phù hợp, Portal tạo organization mới và đặt người tạo làm Admin. Nếu một người chưa thuộc namespace nào, họ không thể tự tham gia organization; Admin của organization phải mời họ. [Sonatype — Register to Publish via Central Portal](https://central.sonatype.org/register/central-portal/)

### 3.3. Namespace là phạm vi publish

Namespace là định danh cấp cao nhất của các artifact trên Central, thường dựa trên domain hoặc tài khoản dịch vụ lưu trữ mã nguồn đã xác minh. Namespace quản lý **ai được phép phát hành** trong phạm vi đó.

Ví dụ, organization Acme sở hữu namespace `com.acme.platform`. Một artifact có thể có GAV:

```text
com.acme.platform:telemetry-core:1.4.0
```

Nếu một thành viên chỉ được cấp quyền trên `com.acme.platform`, họ không tự động có quyền phát hành vào `com.acme.payments` nếu namespace đó không thuộc phạm vi được cấp. Có organization membership không có nghĩa là được publish mọi namespace của tổ chức.

## 4. Namespace và groupId có quan hệ tiền tố

Trong tài liệu Central, namespace và groupId có liên quan nhưng không phải hai từ đồng nghĩa trong mọi ngữ cảnh:

- `groupId` là một trường trong GAV mà Maven dùng để định vị artifact.
- Namespace là phạm vi quyền publisher được xác minh và cấp trên Central.
- Namespace thường là **tiền tố** của groupId.

Nếu publisher được cấp quyền cho namespace `com.acme`, họ có thể publish groupId `com.acme` và các groupId con như `com.acme.platform`, `com.acme.payments.telemetry`. Nếu publisher chỉ được cấp quyền `com.acme.platform`, họ không thể publish vào `com.acme` hoặc `com.acme.payments`.

```mermaid
flowchart TD
    P["com.acme<br/>Namespace cha"]
    C1["com.acme.platform<br/>Namespace con"]
    C2["com.acme.payments<br/>Namespace con"]
    G1["com.acme.platform.telemetry"]
    G2["com.acme.payments.billing"]
    P --> C1
    P --> C2
    C1 --> G1
    C2 --> G2
```

Quy tắc phạm vi:

| Quyền được cấp | Có thể publish | Không thể publish |
| --- | --- | --- |
| `com.acme` | `com.acme` và mọi groupId bắt đầu bằng `com.acme.` | Namespace không có prefix này, ví dụ `org.acme` |
| `com.acme.platform` | `com.acme.platform`, `com.acme.platform.telemetry` | `com.acme`, `com.acme.payments` |
| `com.acme.payments` | `com.acme.payments` và các namespace con | `com.acme.platform` |

Các namespace cha/con có thể được tổ chức thành **namespace family** để triển khai mô hình phân quyền phức tạp. Người được cấp quyền ở namespace cha có quyền ngầm định với namespace con. Người chỉ có quyền ở namespace con không được nâng ngược lên namespace cha. Phần lớn nhóm nhỏ có thể dùng một namespace; family hữu ích khi các nhóm con cần ranh giới phát hành độc lập. [Sonatype — groupId và namespace](https://central.sonatype.org/faq/namespaces-vs-groupids/)


## 5. Xác minh quyền sở hữu namespace

Trước khi cấp quyền publish, Central yêu cầu publisher chứng minh họ kiểm soát domain hoặc tài khoản dịch vụ lưu trữ mã nguồn tương ứng. Điều này hạn chế việc người khác giả danh tổ chức để phát hành artifact dưới tên của tổ chức đó.

### 5.1. Chọn namespace theo domain

Nếu tổ chức kiểm soát domain `example.com`, có thể dùng namespace bắt đầu bằng `com.example`, ví dụ `com.example.platform` hoặc `com.example.analytics`.

Một số ví dụ:

| Domain kiểm soát | Namespace gợi ý |
| --- | --- |
| `example.com` | `com.example` |
| `platform.example.com` | `com.example.platform` |
| `springframework.org` | `org.springframework` |
| `my-domain.com` | `com.my-domain` |

Hãy đảo chính xác domain thành groupId. Dấu gạch nối trong tên miền có thể xuất hiện trong groupId; groupId không bắt buộc phải trùng tên package Java. Không tự tạo namespace theo một tên thương hiệu mà tổ chức không kiểm soát domain hoặc tài khoản nguồn tương ứng.

### 5.2. Xác minh bằng DNS TXT

Quy trình cơ bản:

1. Đăng nhập Portal và mở phần namespace trong menu tài khoản.
2. Chọn **Add Namespace**, nhập namespace dự định sử dụng.
3. Portal tạo yêu cầu ở trạng thái **Unverified** và cấp một Verification Key.
4. Sao chép key, thêm bản ghi DNS TXT vào domain chính xác được Portal yêu cầu.
5. Chờ DNS cập nhật và kiểm tra bản ghi đã có thể tra cứu.
6. Chỉ sau khi bản ghi sẵn sàng, xác nhận **Verify Namespace** trong Portal.
7. Theo dõi trạng thái chuyển sang **Verification Pending**, sau đó **Verified**.

Ví dụ namespace `com.example` được xác minh trên domain `example.com`. Hệ thống kiểm tra TXT record ở đúng domain `example.com`, không phải `com.example.com` hay một subdomain tùy chọn. Đặt record sai domain hoặc bấm Verify trước khi record tồn tại có thể làm chậm quá trình do kết quả NXDOMAIN bị cache. [Sonatype — Register a Namespace](https://central.sonatype.org/register/namespace/)

### 5.3. Xác minh qua dịch vụ lưu trữ mã nguồn

Với namespace cá nhân dựa trên dịch vụ lưu trữ mã nguồn, Portal hỗ trợ các dạng như:

| Dịch vụ | Namespace cá nhân |
| --- | --- |
| GitHub | `io.github.myusername` |
| GitLab | `io.gitlab.myusername` |
| Gitee | `io.gitee.myusername` |
| Bitbucket | `io.bitbucket.myusername` |

Portal cấp Verification Key. Người dùng tạo một repository **công khai, tạm thời** có tên đúng bằng key theo hướng dẫn, ví dụ `gitlab.com/myusername/verification-key`. Sau khi xác minh hoàn tất, repository rỗng này có thể được xóa.

Với GitHub, nếu đăng ký Portal bằng chính tài khoản GitHub, Sonatype trong nhiều trường hợp tự xác minh và cấp quyền cho namespace `io.github.<username>`. Cơ chế tự động này dựa trên username GitHub cá nhân dùng để đăng nhập; không suy rộng sang namespace của GitHub organization. [Sonatype — Register a Namespace](https://central.sonatype.org/register/namespace/)

### 5.4. Trạng thái namespace và cách xử lý

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| `Unverified` | Yêu cầu đã tạo nhưng chưa chứng minh quyền sở hữu | Thêm TXT record hoặc repository verification key |
| `Verification Pending` | Đã gửi yêu cầu xác minh | Chờ Portal kiểm tra, xem lịch sử nếu bị chậm |
| `Verified` | Namespace đã được xác minh | Kiểm tra organization và quyền thành viên trước khi publish |
| Yêu cầu lỗi hoặc namespace đã tồn tại | Có thể sai domain, sai tài khoản hoặc namespace đã được quản lý bởi publisher khác/luồng cũ | Đối chiếu account, kiểm tra View History và liên hệ Central Support khi cần |

Nếu DNS record đúng mà trạng thái không thay đổi sau vài giờ, lưu lại namespace, Verification Key, domain đã cấu hình, ảnh chụp hoặc log tra cứu DNS và liên hệ Central Support. Không tạo nhiều namespace gần giống để né lỗi xác minh.

## 6. Organization Admin và Member: quyền quản trị khác quyền publish

Organization Management hiện có hai vai trò thành viên chính: **Admin** và **Member**. Vai trò này điều khiển việc quản lý organization; quyền publish của Member vẫn được giới hạn theo namespace được cấp.

| Khả năng | Organization Admin | Organization Member |
| --- | --- | --- |
| Xem organization mình tham gia | Có | Có |
| Mời thành viên | Có | Không |
| Thăng Member thành Admin | Có, theo điều kiện bảo vệ | Không |
| Xóa, đình chỉ hoặc khôi phục thành viên | Có, theo điều kiện bảo vệ | Không |
| Quản lý namespace và phân quyền namespace | Có | Không |
| Xem audit log của organization | Có | Không |
| Publish artifact | Có quyền với tất cả namespace trong organization | Chỉ namespace được cấp quyền |

Admin tự động có quyền truy cập tất cả namespace thuộc organization và quyền đó không thể bị thu hồi riêng lẻ. Member chỉ được publish vào namespace đã được Admin cấp quyền. Đây là khác biệt trọng tâm giữa quyền quản lý organization và quyền xuất bản. [Sonatype — Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/)

### 6.1. Quyền Admin

Admin có thể:

- Mời, xóa, đình chỉ và khôi phục thành viên.
- Thay đổi vai trò thành viên theo quy định.
- Claim namespace đã xác minh cho organization.
- Cấp hoặc thu hồi quyền namespace của từng Member.
- Xem audit log của các hoạt động trong organization.

Một Admin mới được bổ nhiệm có **30 ngày probation**. Trong thời gian này, Admin chưa thể xóa thành viên, thăng thành viên khác lên Admin hoặc đình chỉ/khôi phục thành viên. Họ vẫn có thể mời thành viên, quản lý namespace, cấp quyền, xem audit log và bắt đầu claim namespace.

Các thao tác quản trị nhạy cảm yêu cầu nhập lý do. Admin không thể xóa, đình chỉ hoặc sửa quyền của Admin khác; Admin cuối cùng cũng không thể rời khỏi hoặc bị xóa khỏi organization. Những cơ chế này giảm rủi ro một người vô tình khóa toàn bộ nhóm. [Sonatype — Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/)

### 6.2. Quyền Member

Member tham gia organization để thực hiện công việc phát hành được giao. Member có thể publish vào các namespace đã được cấp nhưng không có quyền quản lý thành viên hoặc xem audit log.

Một Member có thể được cấp:

- `com.acme.platform` để phát hành module nền tảng.
- `com.acme.platform.telemetry` nếu tổ chức tách namespace con cho nhóm telemetry.
- Không có quyền với `com.acme.payments` nếu nhóm thanh toán chưa cấp.

Member không thể tự nâng quyền bằng cách thay `groupId` trong POM. Portal đối chiếu groupId của artifact với namespace access của tài khoản đang xác thực.

### 6.3. Đừng nhầm Admin organization với người tạo artifact

Người tạo ra artifact trong Git hoặc người duy trì mã nguồn không tự động là Organization Admin. Ngược lại, Admin organization không nhất thiết là người viết code. Vai trò tổ chức phân định trách nhiệm quản trị; quyền namespace cho phép publish; quy trình review mã và quyền merge repository là lớp kiểm soát khác do tổ chức quản lý.


## 7. Cấp quyền publish cho thành viên theo namespace

Giả sử organization `acme-platform` có hai namespace đã xác minh:

- `com.acme.platform`: thư viện core, telemetry và build tools.
- `com.acme.payments`: thư viện tích hợp thanh toán.

Có ba thành viên:

| Thành viên | Vai trò | Namespace cần publish |
| --- | --- | --- |
| Alice | Admin | Tất cả namespace trong organization |
| Bình | Member | `com.acme.platform` |
| Chi | Member | `com.acme.payments` |

Alice có quyền quản lý organization. Bình không thể phát hành vào `com.acme.payments`; Chi không thể phát hành vào `com.acme.platform`. Nếu cần publish sang namespace còn lại, Admin cấp thêm quyền cụ thể.

### 7.1. Mời người dùng vào organization

Trong Portal, Admin thao tác theo luồng:

1. Mở **Publish → Organizations**.
2. Chọn organization.
3. Vào tab **Members** và chọn **Invite Members**.
4. Nhập email của người được mời.
5. Gửi lời mời và chờ người đó chấp nhận trong tài khoản Portal của họ.

Lưu ý: thao tác mời trong Organization Management **không gửi email thông báo**. Người được mời cần mở tab Organizations trong chính tài khoản Portal để xem và chấp nhận lời mời. Invitation đang chờ sẽ hết hạn sau **7 ngày** nếu chưa được chấp nhận; Admin cần mời lại nếu đã hết hạn. [Sonatype — Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/)

### 7.2. Cấp quyền namespace cho Member

Admin có hai cách:

- Mở tab **Namespaces**, chọn namespace và **Edit Members** để thêm hoặc xóa nhiều người.
- Mở tab **Members**, chọn thao tác trên một thành viên rồi **Edit Namespace Permissions** để cấp hoặc thu hồi một hay nhiều namespace.

Sau khi thay đổi, kiểm tra lại danh sách thành viên của namespace. Admin có quyền tất cả namespace trong organization nên không cần cấp từng namespace cho Admin. Member phải được gán namespace cụ thể mới có quyền publish. [Sonatype — Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/)

### 7.3. Đình chỉ và xóa thành viên

Khi một thành viên nghỉ việc hoặc không còn trách nhiệm phát hành:

- **Suspend**: tạm đình chỉ. Người dùng không thể truy cập organization hoặc publish vào namespace của organization trong thời gian đình chỉ; có thể được reinstated.
- **Remove**: loại vĩnh viễn khỏi organization. Nếu cần quay lại, Admin phải mời lại.
- **Revoke namespace permission**: thu hồi quyền publish ở một namespace cụ thể khi người dùng vẫn cần ở lại organization cho công việc khác.

Chọn thao tác theo đúng phạm vi cần thu hồi. Nếu chỉ cần chặn phát hành vào namespace thanh toán, thu hồi namespace permission sẽ hẹp hơn việc đình chỉ toàn bộ thành viên. Các thao tác Admin được ghi vào audit log kèm lý do. [Sonatype — Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/)

## 8. Tạo Portal user token: xác thực không thay thế phân quyền

Khi đã có namespace permission, người phát hành cần xác thực với Central Publisher Portal để upload artifact. Central Portal yêu cầu **user token** cho quy trình publish.

Tạo token:

1. Đăng nhập Central Publisher Portal bằng đúng tài khoản có quyền publish.
2. Mở [User Tokens](https://central.sonatype.com/usertoken).
3. Chọn **Generate User Token**.
4. Đặt tên nhận diện và thời hạn hết hạn.
5. Lưu username/password do Portal hiển thị ở thời điểm tạo token.
6. Đưa token vào secret manager của CI/CD hoặc cấu hình Maven phù hợp.

Token không thể xem lại sau khi đóng hộp thoại tạo. Nếu mất, hết hạn hoặc nghi bị lộ, tạo token thay thế theo quy trình quản lý credential của nhóm. [Sonatype — Generating a Portal Token](https://central.sonatype.org/publish/generate-portal-token/)

### 8.1. Ba yếu tố không được nhầm lẫn

| Yếu tố | Chứng minh/cho phép điều gì? | Không thay thế |
| --- | --- | --- |
| User account | Danh tính đăng nhập vào Portal | Không chứng minh quyền với mọi namespace |
| Namespace permission | Tài khoản được publish groupId thuộc phạm vi namespace nào | Không cung cấp credential để API đăng nhập |
| Portal user token | Xác thực yêu cầu publish của user | Không tự cấp quyền namespace |
| Khóa riêng OpenPGP | Ký artifact để người nhận kiểm tra chữ ký | Không xác thực tài khoản Portal và không cấp quyền publish |

Một token hợp lệ nhưng thuộc tài khoản không có quyền trên groupId vẫn có thể bị từ chối. Một tài khoản có namespace permission nhưng pipeline dùng token sai hoặc hết hạn cũng không thể upload. Chữ ký OpenPGP là một lớp bằng chứng nguồn gốc khác, không thay thế token.

### 8.2. Cấu hình token cho CI/CD

Với Maven Central Publishing Maven Plugin, credential được tham chiếu bằng server ID trong `settings.xml`. Ví dụ minh họa:

```xml
<settings>
  <servers>
    <server>
      <id>central</id>
      <username>PORTAL_TOKEN_USERNAME</username>
      <password>PORTAL_TOKEN_PASSWORD</password>
    </server>
  </servers>
</settings>
```

POM plugin phải tham chiếu đúng server ID, ví dụ `publishingServerId=central`. Trong CI, các giá trị được nạp từ secret variables và không commit vào repository. Không đặt token trong POM, workflow log, command line có thể bị ghi lại hoặc tài liệu công khai.

Nguyên tắc cấp quyền tối thiểu:

- Tạo tài khoản/định danh phát hành theo chính sách của tổ chức.
- Chỉ cấp namespace mà pipeline cần phát hành.
- Dùng token riêng cho pipeline hoặc môi trường nếu quy trình hỗ trợ.
- Đặt expiration và có lịch luân chuyển token.
- Thu hồi quyền namespace khi pipeline không còn chịu trách nhiệm phát hành.
- Không chia sẻ token cá nhân giữa nhiều thành viên.

## 9. Luồng quyền từ tài khoản đến bản phát hành

```mermaid
flowchart TD
    A["Đăng nhập Portal<br/>User account"] --> B["Tạo/chọn namespace"]
    B --> C["Xác minh quyền sở hữu<br/>DNS TXT hoặc hosting account"]
    C --> D["Namespace Verified"]
    D --> E["Namespace gắn với Organization"]
    E --> F{"Vai trò và quyền?"}
    F -->|"Admin"| G["Quản lý organization<br/>và có quyền mọi namespace"]
    F -->|"Member"| H["Được Admin cấp namespace cụ thể"]
    G --> I["Tạo Portal user token"]
    H --> I
    I --> J["CI/CD xác thực và upload bundle"]
    J --> K["Portal kiểm tra quyền groupId"]
    K --> L["Validation"]
    L --> M["Publish"]
```

Đây là luồng khái niệm; một namespace GitHub cá nhân có thể được tự động xác minh khi đăng ký bằng GitHub, và một số namespace cũ có thể đã được migrate. Dù đường xác minh nào được dùng, pipeline vẫn cần token hợp lệ và quyền publish phù hợp với namespace.

## 10. Các tình huống lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Đăng nhập được nhưng không publish được | Namespace chưa Verified hoặc tài khoản chưa có quyền namespace | Xem trạng thái namespace và Edit Members |
| Token hợp lệ nhưng Portal từ chối groupId | User không được cấp namespace tương ứng hoặc groupId nằm ngoài prefix | Đối chiếu groupId với namespace access |
| Member tham gia organization nhưng vẫn bị 403 | Membership không tự cấp quyền cho mọi namespace | Admin cấp namespace permission cần thiết |
| Có quyền `com.acme.platform` nhưng publish `com.acme.payments` thất bại | Hai namespace là hai nhánh khác nhau | Cấp thêm quyền payments nếu đúng trách nhiệm |
| Member không thấy Organizations tab | Chưa được mời, chưa chấp nhận hoặc chưa được cấp Organization Management access | Kiểm tra invitation và liên hệ Central Support nếu tab không có |
| Admin mới không xóa được thành viên | Đang trong 30 ngày probation hoặc thao tác bị safeguard giới hạn | Kiểm tra trạng thái Admin và chính sách bảo vệ |
| Lời mời không được nhận | Portal không gửi email tự động theo luồng này hoặc invitation hết hạn | Người được mời kiểm tra tab Organizations; mời lại sau khi hết hạn |
| Namespace DNS không được xác minh | TXT record ở sai domain hoặc chưa lan truyền | Kiểm tra chính xác domain Portal yêu cầu và DNS lookup |
| Namespace GitHub organization không tự được cấp | Tự động cấp chỉ hỗ trợ username GitHub cá nhân đã dùng đăng nhập | Dùng namespace/domain có quy trình xác minh phù hợp hoặc liên hệ support |
| Không thấy namespace OSSRH cũ | Đăng nhập nhầm tài khoản hoặc namespace chưa hiển thị sau migration | Thử đúng tài khoản publisher lịch sử, kiểm tra namespace và liên hệ Central Support |
| Upload báo 401 | Credential/token sai, hết hạn hoặc bị thu hồi | Tạo/kiểm tra token và secret mapping |
| Upload báo 403 | Tài khoản xác thực không được phép publish groupId đó hoặc deployment bị từ chối theo policy | Kiểm tra namespace prefix, member permission, trạng thái account và thông báo Portal |

Không chẩn đoán lỗi chỉ dựa trên mã HTTP. Đọc chi tiết lỗi của Portal và xác định lỗi xảy ra ở xác thực, authorization, namespace validation hay component validation.

### 10.1. Tổ chức không xuất hiện trong Portal

Nếu không thấy tab Organizations hoặc organization dự kiến:

1. Kiểm tra tài khoản và authentication provider đang dùng.
2. Xác nhận đã được Admin mời và đã chấp nhận invitation.
3. Xác nhận tổ chức có Organization Management access.
4. Nếu organization hoặc tab không hiển thị dù tài khoản đúng, liên hệ Central Support để được hỗ trợ quyền Organization Management.

Tài liệu Sonatype nêu rõ không phải tài khoản nào cũng có sẵn Organization Management; nếu không thấy organization/tab, cần yêu cầu Central Support hỗ trợ. [Sonatype — Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/)

### 10.2. Namespace OSSRH cũ

OSSRH đã kết thúc hoạt động ngày 30/06/2025; các namespace OSSRH được migrate sang Central Publisher Portal. Nếu không thấy namespace cũ, trước tiên xác nhận đang đăng nhập bằng đúng tài khoản publisher đã dùng trước đây. Không tự đăng ký namespace khác trùng domain để thay thế. Nếu namespace vẫn thiếu, liên hệ Central Support để kiểm tra lịch sử quyền publish. [Sonatype — OSSRH Sunset](https://central.sonatype.org/publish/publish-manual/)


## 11. Bài thực hành: phân quyền cho một tổ chức phát hành nhiều thư viện

**Bối cảnh:** Công ty Acme có organization `acme-platform` và ba namespace đã xác minh:

- `com.acme.platform`: SDK nền tảng.
- `com.acme.payments`: thư viện thanh toán.
- `com.acme.analytics`: thư viện phân tích.

Nhóm có bốn người:

| Người dùng | Công việc | Quyền dự kiến |
| --- | --- | --- |
| Alice | Quản trị publisher, mời thành viên, quản lý namespace | Organization Admin |
| Bình | Phát hành SDK nền tảng | Member + `com.acme.platform` |
| Chi | Phát hành SDK thanh toán | Member + `com.acme.payments` |
| Dũng | Phát hành module analytics | Member + `com.acme.analytics` |

**Yêu cầu:**

1. Giải thích vì sao Bình có thể đăng nhập Portal nhưng không được publish `com.acme.payments:payment-client:1.0.0`.
2. Bình được cấp quyền `com.acme.platform`. Có thể publish `com.acme.platform.telemetry:core:1.0.0` không? Vì sao?
3. Nếu Bình cần phát hành một module thanh toán trong một đợt hỗ trợ, Alice nên cấp quyền thế nào và sau đó thu hồi ra sao?
4. Nếu Alice bổ nhiệm một Admin mới, những thao tác nào bị hạn chế trong 30 ngày probation?
5. Bình tạo Portal user token và lưu vào GitHub Actions secret. Token này có tự cấp quyền cho `com.acme.payments` không?
6. Nếu `com.acme.analytics` có namespace con `com.acme.analytics.export`, người được cấp quyền namespace cha có thể publish groupId con không?
7. Nếu namespace `com.acme.payments` chưa Verified, Alice có thể cấp quyền Member để publish ngay không?
8. Nếu CI trả 403, cần kiểm tra những lớp thông tin nào trước khi đổi credential?

**Gợi ý đáp án:**

| Câu | Phân tích |
| --- | --- |
| 1 | Bình chỉ được cấp quyền platform; groupId payments không thuộc prefix platform. |
| 2 | Có. Namespace cha `com.acme.platform` cho phép các groupId con bắt đầu bằng prefix đó. |
| 3 | Alice cấp namespace permission payments tạm thời cho Bình, sau đợt phát hành thì thu hồi; nếu cần quản trị lâu dài có thể xem xét phân công vai trò phù hợp. |
| 4 | Admin mới chưa được xóa thành viên, thăng Member thành Admin hoặc suspend/reinstate thành viên trong 30 ngày; vẫn có thể mời người, quản lý namespace và cấp quyền. |
| 5 | Không. Token chỉ xác thực Bình; namespace permission vẫn quyết định groupId nào Bình được publish. |
| 6 | Có. Quyền ở namespace cha bao phủ namespace con. |
| 7 | Không. Cần xác minh namespace trước; membership không thay thế ownership verification. |
| 8 | Kiểm tra đúng tài khoản/token, namespace Verified, quyền namespace của user, prefix groupId, trạng thái Member và thông báo từ Portal. |

**Bài thực hành mở rộng:** Tạo một bảng phân quyền cho organization của dự án thực tế (không đưa token hay thông tin bí mật vào bài tập). Chọn một Admin và ít nhất hai Member. Gán namespace theo trách nhiệm, dự đoán GAV nào mỗi người có thể publish, sau đó kiểm tra trên Portal hoặc mô phỏng bằng ma trận. Viết một quy trình thu hồi quyền khi người dùng rời nhóm.

## 12. Checklist trước khi cho phép CI/CD publish

- [ ] Tài khoản Portal thuộc đúng người/định danh chịu trách nhiệm phát hành.
- [ ] Namespace đã Verified và gắn với organization đúng.
- [ ] Vai trò organization của user được xác nhận.
- [ ] Member đã được cấp đúng namespace permission; không dùng quyền rộng hơn cần thiết.
- [ ] groupId của POM nằm trong namespace prefix được phép.
- [ ] Token được tạo bởi đúng user có quyền publish và chưa hết hạn.
- [ ] Token lưu trong secret manager, không commit hoặc in ra log.
- [ ] Khóa OpenPGP riêng được quản lý riêng với Portal token.
- [ ] Pipeline chỉ publish từ nhánh/tag được kiểm soát và có audit trail.
- [ ] Quy trình thu hồi quyền, đình chỉ user và luân chuyển token đã được xác định.
- [ ] Một lần upload thử đã qua validation trước khi publish công khai.

## 13. Tài liệu tham khảo chính thức

- [Sonatype — Register a Namespace](https://central.sonatype.org/register/namespace/): chọn namespace, xác minh DNS TXT, dịch vụ lưu trữ mã nguồn và GitHub personal namespace.
- [Sonatype — Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/): vai trò Admin/Member, mời thành viên, cấp quyền namespace, audit log và admin safeguards.
- [Sonatype — Register to Publish via Central Portal](https://central.sonatype.org/register/central-portal/): tạo tài khoản, tạo namespace và liên kết organization.
- [Sonatype — What is the difference between a groupId and a namespace?](https://central.sonatype.org/faq/namespaces-vs-groupids/): quan hệ tiền tố groupId/namespace và namespace family cha/con.
- [Sonatype — Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/): tạo user token, đặt tên và expiration.
- [Sonatype — OSSRH Sunset](https://central.sonatype.org/publish/publish-manual/): chuyển tiếp tài khoản/namespace OSSRH sang Central Publisher Portal.

Các giao diện và quyền có thể thay đổi theo phiên bản Central Publisher Portal và trạng thái Organization Management của tài khoản. Khi vận hành thật, đối chiếu màn hình Portal hiện tại và tài liệu Sonatype trước khi cấp quyền hoặc thay đổi người quản trị.
