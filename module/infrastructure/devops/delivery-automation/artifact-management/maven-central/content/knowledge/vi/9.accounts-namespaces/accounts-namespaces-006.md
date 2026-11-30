# Kiểm tra trạng thái xác minh và quyền trước khi gửi artifact

Một bản phát hành Maven Central có thể có JAR, POM, chữ ký và checksum hoàn chỉnh nhưng vẫn không được gửi đi nếu tài khoản chưa có quyền publish dưới namespace tương ứng. Ngược lại, một tài khoản đăng nhập được Central Portal cũng chưa chắc được phép phát hành mọi `groupId` của tổ chức. Trước khi chạy `mvn deploy`, upload bundle hoặc gọi Publisher API, cần xác nhận **đúng tài khoản, namespace đã Verified, quyền publish của người thực hiện và thông tin xác thực dành cho CI**.

Bài học thuộc chương **Tài khoản và namespace** của module `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL`. Nội dung tập trung vào Central Publisher Portal hiện hành, quy trình chứng minh quyền sở hữu namespace, quản lý thành viên và kiểm tra quyền trước khi gửi artifact. Tài liệu Portal có thể thay đổi giao diện; khi thực hành, hãy đối chiếu hướng dẫn chính thức được liên kết ở cuối bài.

## 1. Phân biệt tài khoản, organization, namespace và GAV

Bốn khái niệm liên quan với nhau nhưng thể hiện bốn lớp khác nhau:

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Tài khoản Central Portal** | Danh tính người đăng nhập, được tạo bằng email/password hoặc nhà cung cấp đăng nhập được hỗ trợ. | Một tài khoản GitHub hoặc Google của thành viên nhóm. |
| **Organization** | Đại diện công ty, nhóm dự án hoặc cộng đồng quản lý các thành viên và một hay nhiều namespace. | `acme-platform`. |
| **Namespace** | Phạm vi định danh cấp cao nhất được xác minh và dùng để quản lý quyền publish trên Maven Central. | `com.acme`. |
| **GAV** | Tọa độ của một component cụ thể: groupId, artifactId, version. | `com.acme:retry-client:1.6.0`. |

Trong Maven, namespace thường tương ứng với một tiền tố của `groupId`. Nếu tổ chức kiểm soát domain `acme.com` và xác minh namespace `com.acme`, nhóm có thể dùng các groupId bắt đầu bằng tiền tố đó, ví dụ:

```text
com.acme
com.acme.platform
com.acme.platform.testing
```

`artifactId` và `version` tiếp tục nhận diện thư viện và phiên bản bên dưới namespace. Việc xác minh namespace không tự xác minh từng artifact hay version; nó xác nhận phạm vi publisher có quyền sử dụng.

**Không nhầm namespace với package Java.** GroupId thường theo domain đảo ngược để thể hiện quyền sở hữu; package Java bên trong JAR có thể có cấu trúc khác. GroupId có thể chứa dấu gạch nối nếu domain gốc có dấu gạch nối, và không bắt buộc package trong mã nguồn phải trùng với nó.

Namespace tạo ra tín hiệu về nguồn gốc dự án và giúp Central kiểm soát quyền publish. Nó không thay thế chữ ký GPG hoặc các kiểm tra tính toàn vẹn của artifact.

## 2. Chọn đúng namespace trước khi đăng ký

Trước khi tạo namespace, xác định ai là chủ thể hợp pháp của domain hoặc tài khoản code hosting sẽ dùng để chứng minh quyền sở hữu.

### Namespace theo domain DNS

Với domain `example.com`, namespace thường dùng dạng đảo ngược:

```text
Domain:     example.com
Namespace:  com.example
GroupId:    com.example.library
```

Nếu domain là `sub.example.com`, namespace có thể bắt đầu bằng `com.example` theo quy tắc domain đảo ngược được Portal hướng dẫn. Khi xác minh `com.example`, hệ thống kiểm tra bản ghi TXT tại **example.com**; không tự ý đặt bản ghi tại `com.example.com` hoặc một subdomain khác.

Nên thống nhất namespace với người quản trị domain và nhóm phát hành trước khi đăng ký. Namespace là phạm vi quản lý lâu dài cho nhiều artifact; chọn một tiền tố không thuộc quyền kiểm soát của nhóm có thể gây tranh chấp hoặc chặn quy trình publish.

### Namespace theo dịch vụ lưu trữ mã nguồn

Central Portal hỗ trợ namespace cá nhân dựa trên một số dịch vụ hosting. Ví dụ theo username:

| Dịch vụ | Namespace cá nhân minh họa |
| --- | --- |
| GitHub | `io.github.myusername` |
| GitLab | `io.gitlab.myusername` |
| Gitee | `io.gitee.myusername` |
| Bitbucket | `io.bitbucket.myusername` |

Đây là dạng namespace cá nhân. Đừng tự suy ra rằng có thể dùng `io.github.<organization>` theo cùng cơ chế tự động của username cá nhân. Với tổ chức hoặc một namespace khác, hãy theo quy trình xác minh mà Portal hiển thị.

Nếu đăng ký Central Portal bằng GitHub, hệ thống có thể tự động cấp namespace `io.github.<github-username>` và quyền publish tương ứng. Cơ chế này dựa trên username GitHub của tài khoản đăng nhập; namespace tổ chức GitHub không được tự động cấp theo cách đó.

## 3. Tạo tài khoản và xác nhận đúng danh tính đăng nhập

Central Portal hỗ trợ đăng nhập bằng các nhà cung cấp như Google/GitHub hoặc bằng tài khoản username/password riêng. Khi tạo tài khoản, cần xác nhận:

1. Người dùng đang đăng nhập đúng tài khoản sẽ chịu trách nhiệm publish.
2. Phương thức xác thực (Google, GitHub hoặc tài khoản riêng) đúng với tài khoản đã được mời vào organization.
3. Email và danh tính hiển thị khớp với thông tin mà quản trị viên tổ chức dự kiến cấp quyền.
4. Tài khoản có thể truy cập trang Namespaces và Organization tương ứng.

Một người có thể có nhiều tài khoản Portal, kể cả các tài khoản dùng cùng email nhưng đăng nhập qua các nhà cung cấp khác nhau. Khi kiểm tra quyền thành viên, cần nhìn cả authentication provider và danh tính tài khoản; cùng một email không tự động chứng minh hai account là một.

Nếu dùng GitHub để có namespace cá nhân `io.github.<username>`, hãy đăng nhập đúng tài khoản GitHub có username đó. Việc tạo thêm một account bằng email/password hoặc bằng một tài khoản GitHub khác có thể không mang theo namespace/quyền đã cấp trước đó.

## 4. Đăng ký và xác minh namespace bằng DNS TXT

Với namespace dựa trên domain, quy trình phổ biến như sau:

1. Đăng nhập tại [Central Publisher Portal](https://central.sonatype.com/).
2. Mở menu tài khoản ở góc trên bên phải và vào **View Namespaces**.
3. Chọn **Add Namespace**, nhập namespace theo domain đảo ngược, rồi gửi yêu cầu.
4. Namespace mới thường xuất hiện ở trạng thái **Unverified**.
5. Mở yêu cầu và sao chép **Verification Key** do Portal cấp.
6. Tạo bản ghi DNS loại `TXT` tại domain chính xác mà namespace đại diện; giá trị TXT là Verification Key.
7. Kiểm tra bản ghi đã được DNS công khai trả về đúng giá trị.
8. Chỉ sau khi DNS record hiện diện, quay lại Portal và bấm **Verify Namespace/Confirm** để gửi yêu cầu xác minh.
9. Làm mới trang namespace và đợi trạng thái chuyển thành **Verified**.

Ví dụ minh họa cho namespace `com.example`:

```text
Namespace:       com.example
Domain to prove: example.com
Record type:     TXT
Record name:     @ (hoặc tên root tương ứng theo nhà cung cấp DNS)
Record value:    <Verification Key do Portal cấp>
```

Tên record `@` chỉ là cách biểu diễn root domain phổ biến; giao diện của từng nhà cung cấp DNS có thể yêu cầu để trống hoặc nhập tên khác. Hãy làm theo hướng dẫn của nhà cung cấp domain và bảo đảm record nằm ở đúng zone.

Có thể dùng công cụ DNS để kiểm tra trước khi bấm Verify:

```bash
dig TXT example.com
```

Trên Windows PowerShell:

```powershell
Resolve-DnsName -Name example.com -Type TXT
```

Thay `example.com` bằng domain thực tế ứng với namespace. So sánh chính xác giá trị trả về với Verification Key trong Portal. Nếu dùng nhiều TXT record, cần xác nhận record chứa key vẫn tồn tại và không bị nhầm với giá trị SPF/DKIM hoặc một TXT record khác.

**Không bấm Verify trước khi thêm TXT record.** Nếu truy vấn domain khi chưa có record, phản hồi NXDOMAIN có thể bị cache; điều này làm chậm lần xác minh tiếp theo ngay cả khi record đã được thêm sau đó.

Với namespace `com.example`, hệ thống kiểm tra TXT tại `example.com`, không phải `com.example.com` hoặc `maven-central.example.com`. Sai domain là nguyên nhân phổ biến khiến xác minh không thành công.

## 5. Xác minh namespace bằng code hosting

Nếu dùng namespace cá nhân gắn với GitLab, Gitee hoặc dịch vụ hosting được Portal hỗ trợ, quy trình xác minh yêu cầu chứng minh quyền kiểm soát tài khoản hosting:

1. Thêm namespace phù hợp với username của dịch vụ.
2. Gửi yêu cầu để Portal tạo Verification Key.
3. Sao chép key chính xác từ yêu cầu namespace.
4. Tạo một repository **public, tạm thời** dưới tài khoản hosting tương ứng, với tên repository bằng giá trị Verification Key mà Portal yêu cầu.
5. Để repository ở trạng thái công khai trong lúc hệ thống xác minh.
6. Theo dõi trạng thái namespace trong Portal.
7. Sau khi namespace được xác minh, repository tạm có thể được xóa nếu không còn cần thiết.

Ví dụ về cấu trúc đường dẫn repository xác minh:

```text
gitlab.com/myusername/<Verification Key>
gitee.com/myusername/<Verification Key>
```

Tên `<Verification Key>` ở đây là giá trị thực do Portal cấp, không phải chuỗi literal để copy nguyên xi. Không dùng repository riêng tư, repository của một tài khoản khác hoặc key cũ từ lần yêu cầu trước.

Với GitHub, nếu đăng ký Portal bằng GitHub, namespace `io.github.<github-username>` có thể được cấp tự động. Nếu không thấy namespace tự động, kiểm tra đúng tài khoản GitHub đã đăng nhập và hướng dẫn Portal; không tự tạo namespace tổ chức dựa trên giả định rằng quy trình cá nhân áp dụng cho organization.

## 6. Hiểu trạng thái xác minh và biết khi nào được gửi artifact

Trạng thái namespace phản ánh tiến trình chứng minh quyền sở hữu:

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
| --- | --- | --- |
| **Unverified** | Yêu cầu namespace đã được tạo nhưng chưa xác minh. | Kiểm tra Verification Key và hoàn tất DNS TXT hoặc repository public. |
| **Verification Pending** | Đã xác nhận gửi yêu cầu xác minh; Portal đang kiểm tra bằng chứng. | Theo dõi trang namespace và View History. |
| **Verified** | Quyền sở hữu namespace đã được xác minh. | Tiếp tục kiểm tra quyền publisher của tài khoản và chuẩn bị upload. |

Chỉ trạng thái **Verified** mới cho phép đi tiếp tới quy trình publish dưới namespace đó. Tuy nhiên, trạng thái Verified chỉ xác nhận namespace; nó không chứng minh mọi tài khoản trong công ty đều có quyền publish.

Nếu đã thêm DNS TXT đúng mà trạng thái không đổi sau vài phút, refresh trang và kiểm tra View History để xem lỗi xác minh. Tài liệu Portal cho biết xác minh DNS thường hoàn tất trong vài phút; nếu kéo dài nhiều giờ hoặc trả lỗi, thu thập domain, key, ảnh chụp trạng thái và kết quả truy vấn DNS để liên hệ Central Support.

Menu của yêu cầu namespace có thể cung cấp các hành động như xem Verification Key, hủy yêu cầu xác minh, xem lịch sử hoặc gỡ namespace request. Hãy dùng View History để điều tra trước khi tạo nhiều yêu cầu trùng lặp.

## 7. Organization và quyền của thành viên

Một Organization đại diện cho công ty, nhóm dự án hoặc cộng đồng sở hữu một hay nhiều namespace. Khi tạo namespace mới, Portal có thể tự liên kết namespace với organization đã tồn tại có cùng tên; nếu chưa có, hệ thống có thể tạo organization mới và đặt người tạo làm administrator.

Organization giúp quản lý hai lớp quyền:

- **Quyền cấp organization:** vai trò Admin hoặc Member, quyết định ai quản lý thành viên, namespace và audit log.
- **Quyền cấp namespace:** quyết định thành viên nào được publish vào namespace cụ thể.

| Vai trò organization | Khả năng chính |
| --- | --- |
| **Admin** | Quản lý thành viên, lời mời, namespace, cấp/thu hồi quyền namespace và xem audit log. Admin tự động có quyền trên mọi namespace trong organization. |
| **Member** | Có thể publish vào namespace được cấp quyền; không quản lý thành viên hoặc xem audit log. |

Một Member trong organization không mặc nhiên có quyền publish mọi namespace. Admin cần cấp namespace permission phù hợp. Ngược lại, quyền publish một namespace không đồng nghĩa với quyền quản trị toàn organization.

Admin mới được bổ nhiệm có thể ở giai đoạn probation 30 ngày. Trong thời gian này, Admin vẫn có thể mời thành viên, quản lý namespace và cấp quyền nhưng bị giới hạn một số thao tác như xóa thành viên, nâng Member lên Admin hoặc suspend/reinstate. Các hành động quản trị được ghi vào audit log và có thể yêu cầu lý do.

Nếu không thấy tab Organizations hoặc organization cần quản lý, tài khoản có thể chưa được cấp quyền truy cập Organization Management. Theo hướng dẫn Portal, trường hợp này cần liên hệ Central Support để yêu cầu quyền phù hợp.

## 8. Mời thành viên và cấp quyền đúng namespace

Admin có thể mời một thành viên vào organization và sau đó cấp quyền publish cho namespace cần thiết.

Quy trình mời:

1. Mở **Publish → Organizations**.
2. Chọn organization cần quản lý.
3. Vào tab **Members** và chọn **Invite Members**.
4. Nhập email tài khoản người được mời; thêm lời nhắn nếu cần.
5. Gửi lời mời.
6. Người được mời đăng nhập Portal bằng đúng account và chấp nhận lời mời trong tab Organizations của họ.

Lưu ý: lời mời đang chờ không nhất thiết gửi email thông báo tự động. Người được mời cần kiểm tra mục pending invitation trong Portal. Lời mời có thể hết hạn sau **7 ngày** nếu chưa được chấp nhận; Admin phải mời lại nếu đã hết hạn.

Sau khi thành viên gia nhập:

- Tại tab **Namespaces**, Admin chọn namespace và **Edit Members** để cấp hoặc thu hồi quyền cho một hay nhiều người.
- Tại tab **Members**, Admin có thể mở thao tác của một thành viên, chọn **Edit Namespace Permissions** và gán nhiều namespace cho người đó.
- Kiểm tra danh sách thành viên của namespace để xác nhận người thực hiện publish xuất hiện với quyền phù hợp.

Khi một người có nhiều account cùng email, hãy xác nhận authentication provider của account được cấp quyền. Quyền thay đổi trên một account không tự động áp dụng cho account khác chỉ vì chúng dùng chung email.

Đối với namespace cũ hoặc tài khoản publisher legacy, trang namespace cũng có thể có danh sách publisher users. Nếu tài khoản không thấy namespace dự kiến, trước tiên xác minh đang dùng đúng Central Portal account, organization và namespace; nếu vẫn thiếu, liên hệ Central Support thay vì tạo namespace thay thế có thể gây xung đột.

## 9. Tạo user token cho Maven và CI/CD

Sau khi tài khoản có quyền publish, bước xác thực máy/CI sử dụng **user token** của Central Portal. User token khác mật khẩu đăng nhập tài khoản và phải được quản lý như secret.

Quy trình tạo token:

1. Đăng nhập Central Portal.
2. Mở trang [User Tokens](https://central.sonatype.com/usertoken).
3. Chọn **Generate User Token**.
4. Đặt tên nhận diện và thời hạn hết hạn phù hợp chính sách nhóm.
5. Lưu lại thông tin token ngay khi Portal hiển thị.
6. Đưa token vào secret store của CI hoặc cấu hình Maven settings trên máy phát hành.

Portal chỉ hiển thị credential vừa tạo trong hộp thoại sinh token; sau khi đóng, bạn không thể xem lại cùng giá trị. Nếu thất lạc, cần tạo token thay thế theo quy trình Portal.

User token thường có hai phần username/password dành cho publishing client. Với Maven, khai báo chúng trong `settings.xml` dưới server ID mà plugin publish tham chiếu:

```xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username>${env.CENTRAL_TOKEN_USERNAME}</username>
            <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
        </server>
    </servers>
</settings>
```

Đây là ví dụ dùng biến môi trường để minh họa. Cách nội suy environment variable trong Maven settings phụ thuộc cấu hình Maven và môi trường chạy; trong CI, có thể tạo settings file từ secret store trước khi chạy build. Không commit token vào repository, không đặt token trực tiếp trong POM, không in credential ra log và không truyền secret như tham số dòng lệnh có thể bị lưu lại.

Ví dụ plugin Maven có thể tham chiếu server ID:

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

`publishingServerId` phải khớp với `<id>central</id>` trong settings. Nếu hai giá trị không khớp, Maven không tìm thấy credential tương ứng. Phiên bản plugin và cấu hình đầy đủ cần theo tài liệu Central Portal hiện hành của dự án.

**Token hợp lệ không tự cấp quyền namespace.** Một request có thể xác thực được tài khoản nhưng vẫn bị từ chối nếu tài khoản không có quyền publisher đối với groupId trong bundle. Kiểm tra cả token lẫn namespace permission khi chẩn đoán lỗi xác thực/ủy quyền.

## 10. Preflight quyền trước khi gửi artifact

Trước khi chạy `mvn deploy`, gọi Publisher API hoặc upload bundle thủ công, người phát hành nên hoàn tất bảng kiểm sau:

| Kiểm tra | Bằng chứng cần có | Nếu chưa đạt |
| --- | --- | --- |
| Đúng tài khoản Portal | Account/profile và authentication provider đúng người được cấp quyền. | Đăng nhập lại bằng đúng provider/account hoặc yêu cầu Admin mời đúng account. |
| Organization đúng | Organization hiển thị trong Publish → Organizations. | Xác minh lời mời, account và quyền Organization Management. |
| Namespace đúng | Namespace hiển thị trong tài khoản/organization. | Kiểm tra owner, legacy account hoặc liên hệ Central Support. |
| Trạng thái namespace | Namespace ở trạng thái **Verified**. | Hoàn tất TXT/repository proof và chờ xác minh. |
| GAV nằm dưới namespace | `groupId` bắt đầu bằng namespace đã xác minh. | Sửa tọa độ hoặc đăng ký/xác minh namespace phù hợp. |
| Quyền publisher | Thành viên có quyền trên đúng namespace; Admin hoặc Member theo vai trò. | Nhờ Admin cấp quyền namespace, sau đó kiểm tra lại. |
| User token | Token còn hiệu lực và được lưu trong secret store. | Tạo token mới, cập nhật secret và thu hồi token cũ nếu bị lộ. |
| Maven server ID | ID trong `publishingServerId` khớp với `settings.xml`. | Đồng bộ hai ID và kiểm tra settings file mà CI thực sự sử dụng. |
| Bundle release | POM, JAR, sources/Javadoc, chữ ký và checksum theo yêu cầu. | Sửa bundle trước khi upload. |
| Quyền phê duyệt publish | Đã xác định chế độ manual/automatic và người có trách nhiệm xác nhận. | Chốt người duyệt và chính sách release trước khi gửi. |

Có thể hình dung thứ tự kiểm tra:

```mermaid
flowchart TD
    A[Chọn GAV và người phát hành] --> B{Đúng tài khoản Portal?}
    B -- Không --> C[Đăng nhập đúng account/provider]
    B -- Có --> D{Namespace đã Verified?}
    D -- Không --> E[Hoàn tất bằng chứng sở hữu]
    D -- Có --> F{groupId nằm dưới namespace?}
    F -- Không --> G[Sửa GAV hoặc xác minh namespace phù hợp]
    F -- Có --> H{Tài khoản có publisher permission?}
    H -- Không --> I[Admin cấp quyền namespace]
    H -- Có --> J{User token và settings hợp lệ?}
    J -- Không --> K[Tạo/cấu hình token trong secret store]
    J -- Có --> L[Kiểm tra bundle và gửi deployment]
```

Chỉ chuyển sang bước upload khi các điều kiện cần thiết đều đạt. Nếu một người chỉ có quyền đọc thông tin organization hoặc xem audit log nhưng không có namespace permission, họ không nên là tài khoản chạy release job.

## 11. Theo dõi deployment sau khi upload

Upload được chấp nhận không đồng nghĩa artifact đã xuất hiện công khai trên Maven Central. Central Publisher Portal xử lý deployment qua các trạng thái:

| Trạng thái deployment | Ý nghĩa |
| --- | --- |
| `PENDING` | Bundle đã được upload và đang chờ xử lý. |
| `VALIDATING` | Hệ thống đang kiểm tra bundle. |
| `VALIDATED` | Bundle vượt qua validation; nếu dùng chế độ user-managed thì chờ người dùng publish thủ công. |
| `PUBLISHING` | Deployment đã được publish và đang được phân phối lên Maven Central. |
| `PUBLISHED` | Deployment đã được đưa lên Maven Central thành công. |
| `FAILED` | Có lỗi; xem chi tiết lỗi validation hoặc deployment để sửa. |

Với chế độ `USER_MANAGED`, người dùng có quyền phù hợp phải thực hiện publish sau khi deployment ở trạng thái `VALIDATED`. Với `AUTOMATIC`, hệ thống tự chuyển tiếp sau khi validation thành công. Hãy chọn chế độ theo chính sách phê duyệt của nhóm, không bật auto-publish chỉ để tránh một bước kiểm tra thủ công chưa được phân công.

Khi gặp `FAILED`, phân loại lỗi:

- **Namespace/authorization:** groupId chưa thuộc namespace đã xác minh hoặc tài khoản không có publisher permission.
- **Authentication:** user token sai, hết hạn hoặc server ID không khớp.
- **Bundle validation:** thiếu POM metadata, chữ ký, checksum hoặc artifact bắt buộc.
- **Deployment state:** bundle chưa tới trạng thái có thể publish hoặc người dùng chưa xác nhận manual publish.
- **Distribution:** đã chuyển sang PUBLISHING nhưng chưa đạt PUBLISHED; cần tiếp tục theo dõi thay vì gửi lại release trùng version.

Lưu deployment ID, trạng thái, thời điểm, log và lỗi validation trong hồ sơ release. Sau khi đạt PUBLISHED, kiểm tra URL POM/JAR và thử consumer độc lập để xác nhận artifact tải được.

## 12. Những tình huống thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Không thấy namespace sau khi đăng nhập | Đang dùng account/provider khác hoặc namespace thuộc account/organization khác. | Kiểm tra đúng identity, danh sách namespace và organization; hỏi Admin hoặc Central Support. |
| Namespace ở trạng thái Unverified | Chưa có TXT/repository proof hoặc chưa gửi yêu cầu verify. | Kiểm tra Verification Key và bằng chứng công khai. |
| Namespace vẫn Pending | DNS chưa propagate, sai domain hoặc cache NXDOMAIN. | Dùng `dig TXT`/Resolve-DnsName trên đúng domain, xem View History và chờ cache hết hạn nếu cần. |
| Namespace Verified nhưng upload bị từ chối | Tài khoản hiện tại chưa có quyền publisher trên namespace hoặc GAV nằm ngoài namespace. | Kiểm tra groupId prefix và namespace permissions trong organization. |
| Đăng nhập bằng cùng email nhưng thiếu quyền | Có nhiều account dùng chung email với provider khác nhau. | Xác nhận authentication provider của thành viên được cấp quyền. |
| Maven báo không có credentials | Server ID khác `publishingServerId`, settings file không được nạp hoặc token sai. | Kiểm tra settings path, ID, secret injection và trạng thái token. |
| Token lộ trong log hoặc repository | Secret bị commit/in ra output. | Thu hồi/thay token, cập nhật secret store và rà soát lịch sử/log. |
| Namespace OSSRH cũ không thấy trong Portal | Đang đăng nhập nhầm account hoặc migration chưa phản ánh đúng. | Kiểm tra account OSSRH cũ; liên hệ Central Support nếu namespace thiếu. |
| Validation thành công nhưng artifact chưa tải được | Deployment chưa tới PUBLISHED hoặc phân phối chưa hoàn tất. | Theo dõi deployment state, kiểm tra lại sau khi PUBLISHED. |

## 13. Lưu ý khi chuyển từ OSSRH sang Central Portal

OSSRH (Sonatype OSS Repository Hosting) đã kết thúc hoạt động vào **30-06-2025**. Các namespace OSSRH được chuyển sang Central Publisher Portal. Người dùng cũ đăng nhập Portal bằng tài khoản đã sử dụng với OSSRH; nếu không thấy namespace dự kiến, cần xác minh đúng tài khoản trước rồi liên hệ Central Support để khôi phục quyền nếu cần.

Quy trình publish cũ có thể dùng Nexus Staging Plugin, staging repository và OSSRH credentials. Quy trình Portal mới sử dụng Central Portal, user token và cơ chế publishing tương ứng. Nhóm cần cập nhật plugin/endpoint hoặc sử dụng OSSRH Staging API compatibility service nếu phù hợp với use case được tài liệu Portal hỗ trợ.

Không đồng thời đăng ký một namespace hoạt động trên cả workflow OSSRH cũ và Portal mới. Nếu đăng ký namespace thất bại vì namespace đã được gắn với OSSRH, hãy điều tra trạng thái migration thay vì đổi groupId tùy tiện.

Khi chuyển đổi, thực hiện theo thứ tự:

1. Xác định account OSSRH cũ đã sở hữu namespace.
2. Đăng nhập Portal bằng đúng account đó.
3. Kiểm tra namespace trong mục Central Portal Namespaces và OSSRH Namespaces.
4. Nếu namespace thiếu, liên hệ Central Support kèm thông tin tài khoản và namespace; không tạo một namespace thay thế khi chưa rõ quyền sở hữu.
5. Tạo user token Portal mới và cập nhật secret của CI.
6. Cập nhật publishing plugin/endpoint theo tài liệu Portal.
7. Thử một deployment kiểm chứng và theo dõi tới trạng thái phù hợp trước khi thay đổi pipeline production.

## 14. Bài thực hành: kiểm tra quyền trước lần phát hành đầu tiên

Một nhóm `Acme` muốn publish thư viện:

```text
groupId:    com.acme.platform
artifactId: retry-client
version:    1.6.0
```

Nhóm kiểm soát domain `acme.com`. Người phát hành đăng nhập Central Portal bằng GitHub cá nhân `alice-dev`. Organization `acme-platform` có namespace `com.acme`, trạng thái Verified. Alice có vai trò Member trong organization nhưng chưa được cấp quyền namespace `com.acme`. CI có một user token cũ tạo từ account khác dùng cùng email. Plugin Maven khai báo `publishingServerId=central-release`, còn `settings.xml` có server ID `central`.

**Câu hỏi:**

1. GAV có nằm dưới namespace `com.acme` không?
2. Namespace đã Verified có đủ để Alice publish không?
3. Vì sao token CI hiện tại có thể không giúp upload thành công dù email giống nhau?
4. Cấu hình Maven có điểm nào không khớp?
5. Ai cần thực hiện những thay đổi nào trước khi gửi deployment?

**Hướng giải:**

1. Có. `com.acme.platform` bắt đầu bằng namespace `com.acme`.
2. Không. Alice là Member nhưng chưa được cấp quyền publish cho namespace đó. Admin cần vào namespace permissions và cấp quyền.
3. Token thuộc account khác; cùng email không chứng minh cùng Portal identity. CI phải dùng token của đúng account được cấp publisher permission.
4. `publishingServerId=central-release` không khớp `<id>central</id>` trong settings. Hai ID cần thống nhất.
5. Admin cấp namespace permission cho Alice hoặc tài khoản release chuyên dụng; chủ sở hữu CI tạo user token từ account có quyền; nhóm cập nhật secret và server ID, sau đó chạy preflight trên bundle trước khi upload.

Bài tập cho thấy quyền sở hữu namespace, quyền thành viên, danh tính token và cấu hình Maven là các điều kiện riêng. Chỉ khi chúng cùng khớp thì publishing client mới có thể gửi artifact dưới đúng namespace.

## 15. Checklist nghiệm thu trước khi publish

| Hạng mục | Trạng thái cần xác nhận |
| --- | --- |
| Account | Đúng Central Portal identity và authentication provider. |
| Organization | Đúng organization, thành viên đã active. |
| Namespace | Đã Verified, không còn yêu cầu xác minh pending. |
| GroupId | Bắt đầu bằng namespace được cấp quyền. |
| Namespace permission | Tài khoản release có quyền publisher trên namespace. |
| User token | Token Portal đúng account, còn hiệu lực, lưu an toàn. |
| Maven settings | Server ID khớp publishing plugin; không lộ credential. |
| Release bundle | GAV, POM, JAR, chữ ký và checksum đạt yêu cầu. |
| Approval | Manual/automatic publishing đã được lựa chọn và giao trách nhiệm. |
| Deployment | Có deployment ID và người theo dõi trạng thái đến PUBLISHED. |
| Consumer verification | Tải và dùng được artifact từ Maven Central sau publish. |
| Audit evidence | Lưu log quyền, deployment, version, checksum và thời điểm phát hành. |

Việc kiểm tra tài khoản và namespace là bước kiểm soát nguồn gốc trước khi phát hành. Namespace Verified xác nhận phạm vi sở hữu; organization và namespace permissions xác định người được phép publish; user token xác thực publishing client. Khi cả ba lớp được kiểm tra độc lập và đối chiếu với GAV của bundle, nhóm có thể gửi artifact lên Central Portal với đúng quyền và theo dõi được trách nhiệm của từng lần phát hành.

## Tài liệu chính thức cần đối chiếu

- [Register a Namespace](https://central.sonatype.org/register/namespace/) — chọn namespace, xác minh DNS/code hosting, trạng thái và namespace cũ.
- [Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/) — vai trò Admin/Member, lời mời, namespace permissions và audit logs.
- [Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/) — tạo user token và lưu credential.
- [Publishing by Using the Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — authentication, upload và trạng thái deployment.
- [Register to Publish Via the Central Portal](https://central.sonatype.org/register/central-portal/) — tạo tài khoản và điều kiện bắt đầu publish.
- [OSSRH Sunset](https://central.sonatype.org/publish/publish-maven/) — thông tin chuyển đổi từ workflow OSSRH sang Portal.
