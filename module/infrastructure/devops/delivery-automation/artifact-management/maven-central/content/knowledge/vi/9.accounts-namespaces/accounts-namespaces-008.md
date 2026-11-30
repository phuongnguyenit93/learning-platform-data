# Duy trì thông tin liên hệ và bằng chứng sở hữu của dự án

Để phát hành thư viện JVM lên Maven Central, dự án cần có **namespace được xác minh**, tài khoản phát hành do đúng người hoặc tổ chức kiểm soát và thông tin liên hệ đủ tin cậy để xử lý thông báo trong suốt vòng đời thư viện. Việc xác minh namespace ở lần phát hành đầu tiên chưa kết thúc trách nhiệm này: người quản lý cần duy trì bằng chứng sở hữu, giữ liên lạc với đơn vị vận hành repository và bàn giao quyền quản trị khi thành viên hoặc tổ chức thay đổi.

Namespace liên quan trực tiếp tới các tọa độ `groupId:artifactId:version` của artifact. Nếu mất quyền kiểm soát domain, tài khoản tổ chức hoặc repository chứa bằng chứng, nhóm có thể gặp khó khăn khi xác minh namespace mới, khôi phục quyền phát hành hoặc xử lý sự cố trên các bản phát hành sau.

Bài học thuộc phần **Tài khoản và namespace** trong quy trình phân phối thư viện JVM. Nội dung tập trung vào cách quản lý contact và bằng chứng sở hữu một cách có thể kiểm tra, bàn giao và truy xuất.

Sau bài học, bạn có thể:

- Phân biệt tài khoản phát hành, namespace đã xác minh, thông tin liên hệ và chữ ký artifact.
- Xác định owner, administrator, maintainer và đầu mối liên hệ dự phòng của dự án.
- Duy trì bằng chứng sở hữu domain hoặc tổ chức/repository theo phương thức mà cổng phát hành yêu cầu.
- Đồng bộ metadata công khai trong POM với thông tin dự án và kênh hỗ trợ.
- Lập hồ sơ thay đổi quyền sở hữu, quy trình bàn giao và checklist trước mỗi đợt phát hành.

## 1. Bốn thành phần cần quản lý riêng

Khi một dự án phát hành artifact, có bốn thành phần thường bị nhầm lẫn:

| Thành phần | Nó chứng minh hoặc cung cấp điều gì? | Ví dụ |
|---|---|---|
Tài khoản phát hành | Ai có quyền đăng nhập và thực hiện thao tác publish trên cổng phát hành | Tài khoản của maintainer hoặc tổ chức |
Namespace | Phạm vi định danh mà dự án được phép phát hành artifact | Một namespace tương ứng với domain hoặc tổ chức/repository đã xác minh |
Thông tin liên hệ | Cách đơn vị vận hành và người dùng liên lạc với nhóm chịu trách nhiệm | Email nhóm, trang dự án, issue tracker |
Bằng chứng sở hữu | Căn cứ để xác minh người/tổ chức yêu cầu namespace có quyền kiểm soát định danh đó | Bản ghi DNS, tệp xác minh trong repository hoặc phương thức được portal chỉ định |

Các thành phần liên quan nhưng **không thay thế cho nhau**:

- Có tài khoản đăng nhập không đồng nghĩa tài khoản đó đã có quyền phát hành mọi `groupId`.
- Có quyền quản trị repository mã nguồn không tự động chứng minh quyền sở hữu mọi domain được dùng trong `groupId`.
- Chữ ký GPG/PGP trên artifact xác nhận artifact được ký bởi khóa tương ứng; nó không tự chứng minh tổ chức sở hữu namespace.
- Email trong POM là metadata công khai của dự án; nó không thay thế thông tin tài khoản hoặc bằng chứng xác minh namespace trong cổng phát hành.

Một nhóm phát hành bền vững phải biết ai kiểm soát từng thành phần, bằng chứng nằm ở đâu và ai có thể tiếp quản khi người phụ trách chính vắng mặt.

## 2. Namespace gắn với định danh phát hành như thế nào?

Trong Maven, một artifact thường được định danh bằng:

```text
groupId:artifactId:version
```

Ví dụ:

```text
org.example.platform:date-utils:1.2.0
```

`groupId` xác định nhóm/namespace; `artifactId` xác định thư viện; `version` xác định bản phát hành. Nhiều dự án dùng domain mà tổ chức kiểm soát để tạo `groupId` theo thứ tự đảo ngược, ví dụ `com.company.platform`. Một số hệ sinh thái hoặc tài khoản có thể được cấp namespace theo quy tắc riêng của dịch vụ phát hành. Do đó, không nên tự suy ra rằng mọi `groupId` đều phải là domain có thể tra cứu DNS trực tiếp.

### Namespace cần được xác minh trước khi publish

Khi tạo namespace trên cổng phát hành Maven Central, người yêu cầu cần chứng minh họ có quyền kiểm soát định danh tương ứng. Cổng phát hành sẽ hướng dẫn phương thức xác minh áp dụng cho namespace cụ thể. Các phương thức thường gặp trong hệ thống quản lý namespace gồm:

- **DNS/domain proof:** thêm bản ghi TXT hoặc thông tin xác minh do portal cung cấp vào DNS của domain.
- **Repository/account proof:** đặt tệp hoặc thông tin challenge ở vị trí thuộc quyền quản trị của tài khoản/repository được portal chỉ định.
- **Phương thức khác do portal hỗ trợ:** làm theo đúng hướng dẫn hiện hành hiển thị cho namespace cần xác minh.

Tên bản ghi, giá trị challenge, đường dẫn tệp và thời gian xử lý có thể thay đổi theo quy trình của nhà cung cấp. **Không tự tạo một giá trị xác minh theo phỏng đoán.** Hãy sao chép chính xác nội dung và vị trí mà portal yêu cầu, rồi chỉ kết luận namespace đã xác minh khi portal ghi nhận trạng thái thành công.

### Bằng chứng cần gắn với đúng namespace

Giả sử nhóm dự định phát hành:

```text
com.acme.platform:date-utils:1.2.0
com.acme.platform:json-utils:1.0.0
```

Hai artifact dùng chung `groupId`. Hồ sơ cần chỉ rõ:

- Namespace chính xác đã được xác minh.
- Tổ chức/domain/repository nào chứng minh quyền kiểm soát.
- Tài khoản hoặc tổ chức trên portal đang giữ quyền quản trị namespace.
- Các artifact nào được phép phát hành dưới namespace đó.
- Bằng chứng xác minh và người chịu trách nhiệm duy trì bằng chứng.

Không nên coi việc phát hành thành công một artifact dưới namespace là căn cứ để tự mở rộng quyền sang namespace khác. Khi thêm `groupId` mới, kiểm tra yêu cầu xác minh riêng trong portal.

## 3. Duy trì owner, administrator và đầu mối liên hệ

Một tài khoản cá nhân có thể khởi tạo dự án, nhưng namespace dùng lâu dài nên được quản lý theo trách nhiệm của nhóm hoặc tổ chức. Cần tách vai trò rõ ràng:

| Vai trò | Trách nhiệm |
|---|---|
Owner | Chịu trách nhiệm cuối cùng về namespace, quyền sở hữu và quyết định bàn giao |
Administrator | Quản lý thành viên, quyền truy cập, thông tin tổ chức và cấu hình tài khoản |
Release maintainer | Chuẩn bị và thực hiện các bản phát hành theo quy trình được phê duyệt |
Contact dự phòng | Nhận thông báo khi contact chính không thể phản hồi hoặc tài khoản gặp sự cố |
Người phụ trách domain/repository | Duy trì DNS, domain, tổ chức SCM và bằng chứng xác minh tương ứng |

Một người có thể giữ nhiều vai trò trong nhóm nhỏ, nhưng nên ghi rõ trách nhiệm và có ít nhất một phương án dự phòng. Khi có thể, dùng địa chỉ email nhóm do tổ chức kiểm soát thay cho email cá nhân của một nhân viên. Ví dụ tên hộp thư có thể là `oss@example.org` hoặc `release@example.org`; đây chỉ là địa chỉ minh họa, cần thay bằng địa chỉ thật của tổ chức.

### Nguyên tắc phân quyền

- Cấp quyền theo nhiệm vụ: người chỉ cần xem trạng thái không cần quyền quản trị namespace.
- Hạn chế số tài khoản có quyền owner/admin; định kỳ rà soát thành viên không còn tham gia dự án.
- Bật xác thực đa yếu tố nếu dịch vụ hỗ trợ và lưu phương thức khôi phục theo chính sách tổ chức.
- Không chia sẻ mật khẩu, token publish hoặc mã khôi phục qua chat, issue công khai hay POM.
- Dùng token riêng cho CI nếu cổng phát hành hỗ trợ; giới hạn phạm vi và có quy trình thu hồi/đổi token.
- Ghi nhận người phê duyệt và người thực hiện khi thêm/xóa thành viên hoặc thay đổi quyền.

**Không dùng một tài khoản chung được nhiều người biết mật khẩu** làm cách quản lý nhóm. Tài khoản cá nhân có thể truy vết hoạt động tốt hơn; quyền của tổ chức và namespace cần được bàn giao bằng cơ chế thành viên/quản trị mà dịch vụ cung cấp.

## 4. Thông tin liên hệ ở portal và metadata POM

Thông tin liên hệ tồn tại ở nhiều nơi, phục vụ các đối tượng khác nhau:

| Nơi lưu | Ai sử dụng? | Thông tin nên được duy trì |
|---|---|---|
Tài khoản/cổng phát hành | Đơn vị vận hành repository liên hệ khi có vấn đề về namespace, tài khoản hoặc publication | Email đăng ký, email thông báo, contact tổ chức theo các trường portal hỗ trợ |
POM phát hành | Consumer và công cụ quản lý dependency | Tên tổ chức, website, developer/contact phù hợp, SCM, issue tracker, license |
Repository mã nguồn | Maintainer và contributor | README, trang liên hệ, issue/discussion, quy tắc đóng góp và bảo mật |
CI/CD | Người vận hành pipeline | Owner của pipeline, kênh cảnh báo, quy trình xử lý token và lỗi release |

Không nên giả định cập nhật email trong POM sẽ tự cập nhật email tài khoản portal hoặc ngược lại. Hãy cập nhật từng nơi theo đúng mục đích và quyền quản trị.

### Ví dụ metadata trong POM

Đoạn dưới minh họa các trường công khai có thể đặt trong `pom.xml`:

```xml
<name>Acme Date Utilities</name>
<description>Utilities for date and time processing on the JVM.</description>
<url>https://example.org/projects/date-utils</url>

<organization>
    <name>Acme Engineering</name>
    <url>https://example.org</url>
</organization>

<licenses>
    <license>
        <name>Apache License, Version 2.0</name>
        <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
        <distribution>repo</distribution>
    </license>
</licenses>

<developers>
    <developer>
        <id>acme-maintainers</id>
        <name>Acme Platform Maintainers</name>
        <email>oss@example.org</email>
        <organization>Acme Engineering</organization>
        <organizationUrl>https://example.org</organizationUrl>
        <roles>
            <role>maintainer</role>
        </roles>
    </developer>
</developers>

<scm>
    <connection>scm:git:https://github.com/acme/date-utils.git</connection>
    <developerConnection>scm:git:ssh://git@github.com/acme/date-utils.git</developerConnection>
    <url>https://github.com/acme/date-utils</url>
    <tag>v1.2.0</tag>
</scm>

<issueManagement>
    <system>GitHub Issues</system>
    <url>https://github.com/acme/date-utils/issues</url>
</issueManagement>
```

Các domain và repository trong ví dụ là **giả định**, không phải bằng chứng sở hữu thật. Khi phát hành, thay bằng website, SCM và contact do dự án kiểm soát. Không đưa email cá nhân, số điện thoại riêng hoặc thông tin nội bộ không dành cho công chúng vào metadata công khai nếu không cần thiết.

### Contact phải có khả năng phản hồi

Một địa chỉ email có trong POM nhưng không còn được theo dõi không phải contact hữu ích. Nên:

- Dùng mailbox/alias có người trực hoặc cơ chế chuyển tiếp tới nhóm maintainer.
- Chỉ định người chịu trách nhiệm đọc thông báo từ cổng phát hành.
- Kiểm tra email khôi phục và email nhận cảnh báo của tài khoản theo chu kỳ.
- Cập nhật website, SCM URL và issue tracker khi dự án chuyển tổ chức hoặc đổi địa chỉ.
- Duy trì ít nhất một kênh liên hệ công khai phù hợp với chính sách hỗ trợ của dự án.

## 5. Lưu và duy trì bằng chứng sở hữu

Bằng chứng sở hữu cần được lưu sao cho người phụ trách khác có thể xác định được **đã xác minh namespace nào, bằng phương thức gì, ai kiểm soát và phải làm gì khi bằng chứng thay đổi**.

### Nếu portal yêu cầu DNS proof

Quy trình khái quát:

1. Đăng nhập portal bằng tài khoản có quyền yêu cầu xác minh namespace.
2. Chọn đúng namespace cần xác minh và đọc challenge do portal cung cấp.
3. Xác định người có quyền quản trị DNS của domain tương ứng.
4. Thêm bản ghi TXT hoặc bản ghi khác theo đúng tên/giá trị portal yêu cầu; không tự đổi dấu chấm, dấu gạch hoặc nội dung token.
5. Chờ DNS được cập nhật, sau đó yêu cầu portal kiểm tra hoặc dùng thao tác xác minh do portal hướng dẫn.
6. Chỉ ghi nhận hoàn tất khi portal hiển thị namespace đã xác minh.
7. Lưu thông tin tham chiếu: domain, namespace, phương thức, ngày xác minh, người thực hiện và nơi lưu bằng chứng nội bộ.

Không đưa token xác minh đang còn hiệu lực vào tài liệu công khai, ticket công khai hoặc kho mã nguồn. Nếu cần lưu ảnh chụp màn hình, hãy lưu ở nơi nội bộ có kiểm soát truy cập và che thông tin không liên quan.

**Không tự xóa bản ghi DNS proof ngay sau khi xác minh.** Giữ nguyên bằng chứng theo hướng dẫn của dịch vụ và chính sách domain của tổ chức. Nếu muốn dọn bản ghi, trước hết xác nhận với portal rằng proof không còn cần duy trì và đã có phương án xác minh lại khi ownership thay đổi.

### Nếu portal yêu cầu repository hoặc account proof

Một số luồng xác minh có thể yêu cầu đặt tệp challenge hoặc thông tin xác minh tại repository/tài khoản được chỉ định. Khi đó:

- Dùng đúng tổ chức và repository mà portal nêu.
- Đặt tệp đúng đường dẫn, đúng tên và giữ nguyên nội dung challenge.
- Kiểm tra repository có thể truy cập theo yêu cầu của portal; không đặt proof ở fork hoặc repository cá nhân khác.
- Không xóa, đổi tên hoặc chuyển repository proof trong khi nó còn được dùng để chứng minh quyền sở hữu.
- Sau khi portal xác nhận, ghi nhận commit, URL hoặc mã tham chiếu nội bộ để maintainer khác tìm lại.

Nếu portal đưa ra phương thức khác, làm theo hướng dẫn tại thời điểm xác minh. Các bước trên mô tả nguyên tắc bảo toàn bằng chứng, không thay thế challenge thực tế.

### Sổ đăng ký bằng chứng

Nhóm có thể duy trì một mục kiểm kê nội bộ cho mỗi namespace:

| Trường | Ví dụ minh họa |
|---|---|
Namespace | `com.acme.platform` |
Tổ chức chịu trách nhiệm | Acme Engineering |
Tài khoản owner | Tài khoản tổ chức/owner được chỉ định trong portal |
Contact chính | `oss@example.org` |
Contact dự phòng | `release@example.org` |
Phương thức xác minh | DNS TXT theo challenge của portal |
Domain/repository kiểm soát proof | Domain hoặc repository đã được portal xác nhận |
Ngày xác minh | Ngày portal ghi nhận thành công |
Người thực hiện | Maintainer được phân công |
Nơi lưu bằng chứng | Kho tài liệu nội bộ có phân quyền |
Trạng thái | Đã xác minh / cần rà soát / đang chuyển giao |

Các giá trị email và namespace trong bảng chỉ là ví dụ. Sổ này **không chứa mật khẩu, publishing token, private key hoặc giá trị challenge bí mật**. Nó là chỉ mục để tìm bằng chứng và người chịu trách nhiệm, không phải nơi lưu credential.

## 6. Chữ ký artifact khác với bằng chứng namespace

Quy trình xuất bản thư viện JVM thường có cả xác minh namespace và ký artifact, nhưng hai việc chứng minh hai điều khác nhau:

| Kiểm soát | Mục đích | Câu hỏi được trả lời |
|---|---|---|
Namespace verification | Xác nhận quyền kiểm soát namespace/groupId theo quy trình portal | Ai có quyền phát hành dưới định danh này? |
Tài khoản/publishing token | Cho phép tài khoản hoặc CI thực hiện thao tác publish | Ai/tiến trình nào đang gửi publication? |
Chữ ký GPG/PGP | Xác minh artifact được ký bằng khóa tương ứng | Artifact có chữ ký khớp với public key đã công bố/được tin cậy không? |
Checksum | Phát hiện nội dung tải về bị thay đổi so với giá trị checksum | Các byte tải về có khớp giá trị kiểm tra không? |

Chữ ký số không thay thế namespace verification; namespace verification cũng không chứng minh từng JAR đã được ký đúng. Cần quản lý riêng:

- Khóa ký và quy trình bảo vệ private key.
- Publishing token và quy trình thu hồi/đổi token.
- Tài khoản owner/admin và phương thức khôi phục.
- DNS/domain/repository proof cho namespace.

Không đặt private key hoặc publishing token trong POM, README, repository công khai hay log CI. CI nên lấy credential từ secret store được kiểm soát và chỉ cấp cho job release có thẩm quyền.

## 7. Thay đổi contact, domain hoặc quyền sở hữu

Thông tin liên hệ và bằng chứng sở hữu có thể thay đổi theo thời gian: maintainer nghỉ việc, tổ chức đổi tên, domain được chuyển nhà đăng ký, repository được chuyển sang organization mới hoặc dự án được bàn giao.

Mỗi thay đổi cần có quy trình riêng:

### Thay đổi contact

1. Xác định contact mới có người theo dõi và có thẩm quyền nhận thông báo.
2. Cập nhật email/tổ chức trong portal theo chức năng được cung cấp.
3. Cập nhật metadata POM và kênh liên hệ công khai nếu phù hợp.
4. Kiểm tra email khôi phục, thông báo và liên kết issue/SCM.
5. Ghi nhận ngày thay đổi, người thực hiện và người phê duyệt.

### Thay đổi domain hoặc repository proof

1. Kiểm kê tất cả namespace đang dựa vào domain/repository sắp thay đổi.
2. Xác định domain/repository mới và người có quyền quản trị.
3. Đọc quy trình transfer/re-verification hiện hành trong portal.
4. Hoàn tất xác minh hoặc chuyển giao theo quy trình đó trước khi gỡ bằng chứng cũ.
5. Kiểm tra namespace vẫn ở trạng thái hợp lệ và tài khoản phát hành vẫn có quyền cần thiết.

Không giả định đổi DNS, redirect website, đổi URL SCM hoặc chuyển repository là tự động chuyển quyền namespace. **Quyền sở hữu namespace phải được xử lý bằng cơ chế mà dịch vụ phát hành công nhận.**

### Maintainer rời dự án

- Xác định namespace, tài khoản, token CI và bằng chứng mà người đó đang quản lý.
- Thêm maintainer kế nhiệm với quyền tối thiểu cần thiết trước khi thu hồi quyền cũ.
- Chuyển quyền quản trị domain, repository và mailbox theo chính sách tổ chức.
- Thu hồi session/token không còn dùng; không yêu cầu người rời nhóm gửi private key hoặc mật khẩu qua chat.
- Thực hiện một lần kiểm tra quyền đăng nhập và khả năng truy cập hồ sơ bằng maintainer kế nhiệm.

### Chuyển giao dự án hoặc đổi tổ chức

Nếu dự án chuyển chủ sở hữu, không nên chỉ đổi `<organization>` trong POM rồi coi việc chuyển giao đã hoàn tất. Cần:

- Có quyết định chuyển giao và người đại diện của bên nhận.
- Kiểm kê namespace và artifact đang phát hành.
- Thực hiện quy trình chuyển quyền hoặc xác minh lại theo hướng dẫn portal.
- Chuyển giao website, SCM, domain/DNS, issue tracker và contact.
- Kiểm tra quyền phát hành của tổ chức mới bằng một quy trình thử phù hợp trước khi tiếp tục release.

## 8. Kiểm tra định kỳ và quản lý rủi ro

Nên có lịch rà soát phù hợp với mức độ hoạt động của dự án, ví dụ trước mỗi đợt release lớn và định kỳ theo quý hoặc nửa năm:

| Hạng mục | Câu hỏi rà soát | Bằng chứng hoàn tất |
|---|---|---|
Owner/admin | Người giữ quyền còn thuộc nhóm và có thể đăng nhập? | Danh sách thành viên và lần rà soát gần nhất |
Contact | Email chính/phụ có người nhận và phản hồi? | Kiểm tra mailbox/alias, người trực |
Namespace | Namespace vẫn hiển thị trạng thái xác minh hợp lệ? | Trạng thái trong portal |
Domain | Tổ chức vẫn kiểm soát domain và DNS? | Thông tin đăng ký/domain và quyền quản trị |
Repository proof | Repository/tệp proof còn đúng vị trí và quyền truy cập? | URL/commit tham chiếu |
POM metadata | Website, SCM, license, developer/contact còn chính xác? | POM được review trong release |
CI credential | Token còn cần thiết, có bị lộ hoặc quá quyền? | Rà soát secret/permission và lịch rotate |
Signing key | Khóa ký còn được bảo vệ và có người quản lý? | Quy trình quản lý khóa và thông tin public key |

Khi một contact không phản hồi, hãy dùng đầu mối dự phòng. Khi domain hoặc repository mất quyền kiểm soát, tạm dừng thay đổi liên quan đến namespace và xử lý qua quy trình hỗ trợ/chuyển giao chính thức; không tự ý phát hành dưới một `groupId` thay thế rồi coi đó là cùng namespace.

## 9. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
Portal báo namespace chưa xác minh | Proof sai nội dung/vị trí, DNS chưa cập nhật hoặc challenge được đặt ở sai domain | Đối chiếu challenge trong portal, kiểm tra DNS/repository và yêu cầu xác minh lại |
Không còn truy cập được mailbox đăng ký | Contact gắn với nhân viên đã rời tổ chức hoặc alias bị ngừng | Dùng quy trình khôi phục của dịch vụ, cập nhật contact nhóm và bổ sung đầu mối dự phòng |
CI publish bị từ chối | Token hết hiệu lực, sai quyền hoặc namespace chưa gắn với tài khoản phát hành | Kiểm tra quyền tài khoản/token và trạng thái namespace; không in token ra log |
POM có email/SCM cũ | Metadata không được cập nhật sau khi đổi tổ chức | Cập nhật POM, website, SCM và issue tracker rồi review artifact POM sẽ phát hành |
Domain sắp hết hạn hoặc chuyển nhà cung cấp | Không còn người chịu trách nhiệm domain/DNS | Gia hạn hoặc hoàn tất chuyển giao trước khi thay proof; xác nhận quyền DNS vẫn thuộc tổ chức |
Maintainer mới không thể phát hành | Quyền owner/admin, namespace hoặc secret CI chưa được bàn giao | Thực hiện chuyển quyền theo portal, rà soát token và kiểm tra quy trình release |
Chữ ký artifact hợp lệ nhưng namespace bị từ chối | Nhầm chữ ký GPG với xác minh namespace | Xử lý namespace verification riêng; chữ ký chỉ xác minh nguồn ký của artifact |
Đã chuyển repository nhưng portal không công nhận | Proof nằm ở repository cũ hoặc luồng xác minh không theo dõi redirect | Kiểm tra phương thức proof hiện hành và xác minh lại repository mới theo hướng dẫn |

## 10. Quy trình duy trì hồ sơ namespace trước mỗi lần phát hành

1. **Xác định namespace/GAV.** Kiểm tra tất cả artifact chuẩn bị phát hành dùng đúng `groupId` đã được tổ chức xác minh.
2. **Kiểm tra owner và quyền.** Xác nhận owner/admin còn hoạt động, release maintainer có quyền publish và có contact dự phòng.
3. **Kiểm tra contact.** Đảm bảo email portal, mailbox nhóm, website, SCM và issue tracker còn chính xác.
4. **Kiểm tra bằng chứng.** Xác nhận DNS/repository proof vẫn được duy trì theo yêu cầu và không có thay đổi domain hoặc tổ chức chưa xử lý.
5. **Review POM.** Kiểm tra `name`, `description`, `url`, `organization`, `developers`, `licenses`, `scm` và `issueManagement`.
6. **Kiểm tra credential riêng biệt.** Xác nhận token publish và khóa ký được quản lý an toàn, đúng người/job có quyền sử dụng.
7. **Ghi nhận kết quả.** Cập nhật hồ sơ kiểm kê nội bộ với người rà soát, thời điểm và các thay đổi cần xử lý.
8. **Tiếp tục release.** Khi namespace, contact và quyền truy cập hợp lệ, thực hiện ký, upload và xác minh publication theo quy trình phát hành.

## 11. Bài tập tự kiểm tra

**Bài 1.** Một maintainer đã xác minh namespace bằng DNS TXT. Người này nghỉ việc và tổ chức đổi email liên hệ. Nhóm cần làm gì?

**Đáp án:** Bàn giao quyền owner/admin theo cơ chế portal, cập nhật email liên hệ sang mailbox do tổ chức kiểm soát, xác nhận người quản trị DNS mới có quyền duy trì proof và kiểm tra namespace vẫn được portal ghi nhận. Không chỉ đổi email trong POM.

**Bài 2.** Một artifact được ký bằng GPG key hợp lệ nhưng portal báo tài khoản không có quyền phát hành dưới namespace. Chữ ký có giải quyết được lỗi này không?

**Đáp án:** Không. Chữ ký chứng minh artifact được ký bằng khóa tương ứng; quyền phát hành namespace được kiểm tra qua tài khoản và quy trình xác minh namespace riêng.

**Bài 3.** POM chứa `<email>old-maintainer@example.org</email>` nhưng mailbox đã ngừng hoạt động. Việc phát hành có nhất thiết thất bại không?

**Đáp án:** Không thể kết luận chỉ từ trường email. Tuy nhiên, metadata liên hệ đã lỗi thời và cần cập nhật trước release để consumer và đơn vị vận hành có thể liên lạc với nhóm chịu trách nhiệm. Contact POM cũng không tự cập nhật contact tài khoản portal.

**Bài 4.** Nhóm chuyển repository mã nguồn sang organization mới. Có thể xóa proof ở repository cũ ngay sau khi chuyển không?

**Đáp án:** Không nên. Trước hết phải kiểm tra portal đang xác minh namespace theo repository nào, hoàn tất luồng thay đổi hoặc xác minh lại, rồi mới dọn bằng chứng cũ theo hướng dẫn chính thức.

## 12. Nguyên tắc duy trì lâu dài

Namespace là tài sản định danh của dự án và cần có người chịu trách nhiệm xuyên suốt thời gian thư viện tồn tại. Hãy duy trì **owner và contact nhóm**, lưu chỉ mục bằng chứng sở hữu ở nơi có phân quyền, giữ quyền kiểm soát domain/repository, cập nhật POM và xử lý bàn giao theo cơ chế portal công nhận. Khi tách biệt được tài khoản, namespace, contact, proof, publishing token và chữ ký artifact, nhóm có thể truy xuất trách nhiệm rõ ràng và giảm rủi ro gián đoạn các bản phát hành sau.
