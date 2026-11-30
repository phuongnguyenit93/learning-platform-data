# Xác minh namespace bằng quyền kiểm soát tên miền

Trước khi xuất bản thư viện lên Maven Central, nhà phát hành cần chứng minh mình có quyền sử dụng namespace (phạm vi định danh) dự kiến. Với namespace dựa trên tên miền, Sonatype Central Portal yêu cầu tạo một bản ghi DNS **TXT** chứa verification key được cấp cho yêu cầu đăng ký. Bước này liên kết quyền xuất bản với khả năng kiểm soát tên miền, giúp giảm nguy cơ người khác mạo danh một tổ chức hoặc dự án để phát hành artifact.

Trong chương **Tài khoản và namespace** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, bài học này trình bày cách chọn namespace, đăng ký trong Central Portal, tạo và kiểm tra DNS TXT, xác nhận trạng thái, xử lý các lỗi thường gặp và quản lý quyền của nhóm. Đây là bước nền tảng trong quy trình xuất bản thư viện JVM có GAV, POM, chữ ký và nguồn gốc phát hành rõ ràng.

## 1. Phân biệt namespace và groupId

Trong Maven, tọa độ của một artifact có dạng:

~~~text
groupId:artifactId:version
~~~

Ví dụ:

~~~text
com.example.platform:vector-core:1.2.0
~~~

- **groupId** định danh nhóm hoặc tổ chức phát hành artifact và là một phần của tọa độ GAV mà Maven/Gradle dùng để phân giải dependency.
- **Namespace** trong Maven Central Portal quản lý quyền của publisher. Namespace là tiền tố mà các groupId được phép sử dụng.
- **artifactId** xác định module/thư viện trong group.
- **version** xác định bản phát hành.

Hai khái niệm namespace và groupId liên quan chặt chẽ nhưng không đồng nghĩa hoàn toàn. Nếu tài khoản được cấp quyền với namespace `com.example`, tài khoản có thể xuất bản các groupId bắt đầu bằng `com.example`, ví dụ `com.example`, `com.example.platform` hoặc `com.example.platform.testing`. Nếu chỉ có quyền trên `com.example.platform`, quyền đó không tự mở rộng ngược lên `com.example`.

| Khái niệm | Dùng để làm gì? | Ví dụ |
| --- | --- | --- |
| Namespace | Phạm vi quyền xuất bản được quản lý trong Central Portal | `com.example` |
| groupId | Thành phần GAV định danh nhóm artifact | `com.example.platform` |
| artifactId | Tên module | `vector-core` |
| version | Phiên bản | `1.2.0` |

Namespace thường được gắn với một tên miền hoặc tài khoản trên dịch vụ lưu trữ mã nguồn. Điều đó giúp người dùng có thêm cơ sở nhận diện rằng các artifact dưới cùng một namespace thuộc dự án/tổ chức liên quan. Cơ chế này bổ sung cho chữ ký PGP và kiểm chứng nguồn gốc; nó không thay thế chúng.

## 2. Chọn namespace từ tên miền do tổ chức kiểm soát

Với tên miền `example.com`, namespace thường dùng dạng đảo ngược:

~~~text
Tên miền:  example.com
Namespace: com.example
Group con: com.example.platform
           com.example.sdk
           com.example.testing
~~~

Một số ví dụ khác:

| Tên miền | Namespace tương ứng |
| --- | --- |
| `springframework.org` | `org.springframework` |
| `my-domain.com` | `com.my-domain` |
| `apache.org` | `org.apache` |

Hãy đảo thứ tự các nhãn tên miền theo quy tắc reverse-DNS. Dấu gạch nối trong tên miền có thể được giữ trong groupId; không cần đổi tên miền thành một tên package Java khác chỉ vì có dấu gạch nối.

**Điểm quan trọng khi chọn domain cần xác minh:** Sonatype kiểm tra TXT trên tên miền tương ứng với namespace theo quy tắc của Portal. Ví dụ, với namespace `com.example`, hệ thống kiểm tra `example.com`; hệ thống không kiểm tra `com.example.com`, `maven-central.example.com` hoặc một biến thể tự đặt khác. Không suy ra tên host TXT từ chuỗi groupId bằng cách ghép thêm tiền tố. Nếu dự định dùng một subdomain hoặc cấu trúc tên miền đặc biệt, hãy xác nhận chính xác domain mà Portal yêu cầu trước khi tạo request.

Chọn namespace đủ rộng để tổ chức có thể quản lý các module liên quan, nhưng không nên đăng ký một phạm vi rộng hơn quyền sở hữu/ủy quyền thực tế. Nếu nhóm chỉ chịu trách nhiệm cho một sản phẩm, một namespace con có thể phù hợp hơn namespace của toàn công ty. Ngược lại, nếu tổ chức có nhiều thư viện và muốn quản lý tập trung, namespace cha có thể giảm số lần đăng ký.

Trước khi đăng ký, cần xác nhận:

- Tổ chức sở hữu hoặc được ủy quyền quản lý tên miền.
- Nhóm có quyền thay đổi DNS tại authoritative DNS provider của tên miền.
- Namespace chưa được cấp cho tài khoản/đơn vị khác hoặc chưa thuộc quy trình phát hành cũ.
- Tên namespace khớp với GAV dự kiến và kế hoạch phân chia group con.
- Người thực hiện có quyền đại diện tổ chức thực hiện xác minh và chịu trách nhiệm quản lý publisher account.

## 3. Vì sao Sonatype yêu cầu chứng minh quyền kiểm soát tên miền?

Namespace thể hiện thương hiệu và phạm vi dự án trong Central Repository. Nếu bất kỳ ai cũng có thể đăng ký `com.example` mà không chứng minh liên hệ với `example.com`, một bên thứ ba có thể phát hành thư viện mạo danh tổ chức sở hữu tên miền.

Bản ghi DNS TXT là một bằng chứng kiểm soát ở mức hạ tầng: người tạo được bản ghi tại vùng DNS tương ứng có khả năng thực hiện thay đổi được yêu cầu. Quy trình này giúp Sonatype giảm rủi ro chiếm dụng namespace và nhầm lẫn publisher.

Tuy nhiên, cần hiểu giới hạn của bằng chứng:

- DNS TXT chứng minh khả năng kiểm soát vùng DNS tại thời điểm xác minh; nó không tự xác nhận quyền sở hữu nhãn hiệu hoặc mọi quyền pháp lý đối với dự án.
- Người có quyền DNS có thể không phải là người duy trì source code hoặc người được tổ chức giao quyền phát hành. Tổ chức cần có phê duyệt nội bộ.
- Namespace đã xác minh không chứng minh từng JAR không có lỗ hổng hoặc được build từ đúng commit. Vẫn cần PGP signature, provenance, kiểm thử và kiểm soát CI/CD.
- Quyền xuất bản là quyền nhạy cảm: phải quản lý người dùng, credential và quy trình thu hồi khi thành viên rời nhóm.

## 4. Chuẩn bị trước khi tạo yêu cầu

### 4.1. Tài khoản Central Portal

Người thực hiện cần có tài khoản trên Maven Central Publisher Portal tại:

~~~text
https://central.sonatype.com/
~~~

Đăng nhập bằng phương thức được tổ chức chấp thuận. Sau khi đăng nhập, kiểm tra trang namespace để xem tài khoản đã có namespace được xác minh hay chưa. Tài khoản đăng nhập bằng GitHub trong một số trường hợp được Sonatype tự động cấp namespace cá nhân `io.github.<github-username>`; nếu thấy namespace đã được xác minh, hãy kiểm tra đúng tài khoản và phạm vi trước khi tạo yêu cầu mới.

Không dùng chung một tài khoản publisher cá nhân cho cả nhóm nếu Portal có thể quản lý tổ chức và thành viên. Nên xác định tài khoản admin của tổ chức, người được phép publish và kênh liên hệ duy trì.

### 4.2. Quyền DNS và người quản trị domain

Xác định nơi đang quản lý DNS authoritative của domain. Nhà đăng ký tên miền (registrar), nhà cung cấp hosting website và DNS provider có thể là ba dịch vụ khác nhau. Thay đổi TXT phải được tạo ở DNS zone đang thực sự phục vụ tên miền, không chỉ ở trang quản lý website.

Nếu nhóm phát triển không có quyền DNS, cần gửi yêu cầu cho nhóm IT/DNS có thẩm quyền, gồm:

- Domain chính xác cần xác minh, ví dụ `example.com`.
- Loại record: `TXT`.
- Verification key lấy trực tiếp từ Central Portal.
- Tên/host record theo giao diện của DNS provider (thường là root/apex, có thể biểu diễn bằng `@` hoặc để trống tùy nhà cung cấp).
- Yêu cầu giữ nguyên giá trị key, không thêm dấu cách hoặc tự đổi định dạng.

Không gửi token publish, mật khẩu Portal, khóa riêng PGP hay credential SCM cho người quản lý DNS. Họ chỉ cần thông tin để tạo TXT record.

## 5. Đăng ký namespace trong Central Portal

Giao diện Portal có thể thay đổi theo thời gian, nhưng quy trình tổng quát theo tài liệu hiện hành gồm:

1. Đăng nhập `central.sonatype.com`.
2. Mở menu tài khoản ở góc trên bên phải.
3. Chọn **View Namespaces** để mở trang quản lý namespace.
4. Chọn **Add Namespace**.
5. Nhập namespace dựa trên tên miền đã chọn, ví dụ `com.example`, rồi gửi yêu cầu (**Submit**).
6. Portal tạo yêu cầu và hiển thị namespace ở trạng thái **Unverified**.
7. Mở chi tiết yêu cầu, sao chép **Verification Key** được cấp.
8. Tạo DNS TXT record hoặc dùng phương thức xác minh tài khoản code-hosting được hỗ trợ.
9. Chỉ sau khi bằng chứng đã hiển thị trên DNS/repository công khai, mới bấm **Verify Namespace** và xác nhận sẵn sàng kiểm tra.

Verification key là giá trị riêng cho yêu cầu namespace. Hãy dùng nút sao chép trong Portal hoặc xem lại key ở phần chi tiết (menu của namespace có mục **View ID**). Không tự tạo key dựa trên tên miền, email, GAV hay ticket cũ.

**Không bấm xác nhận Verify trước khi TXT record đã được tạo và kiểm tra thành công.** Nếu hệ thống tra cứu DNS nhận phản hồi NXDOMAIN (không tìm thấy record), kết quả có thể được cache; sau khi sửa DNS, bạn vẫn phải chờ cache hết hạn trước khi xác minh lại.

## 6. Tạo bản ghi DNS TXT

### 6.1. Các trường cần điền

Trong giao diện DNS provider, tạo một record mới:

| Trường | Giá trị cần dùng |
| --- | --- |
| Type / Record type | `TXT` |
| Name / Host | Root/apex của domain được Portal kiểm tra; thường là `@` hoặc để trống tùy provider |
| Value / Content / Text | Verification Key sao chép từ Central Portal |
| TTL | Dùng giá trị mặc định hoặc giá trị theo chính sách DNS của tổ chức |

Ví dụ giả định:

~~~text
Namespace: com.example
Domain cần kiểm tra: example.com
Type: TXT
Name: @
Value: <verification-key-do-portal-cap>
~~~

Chuỗi trong dấu ngoặc nhọn chỉ là placeholder. Không dùng nguyên văn chuỗi đó. Hãy dán đúng key được Portal cấp, không thêm dấu nháy như một phần nội dung, dấu cách đầu/cuối hoặc ký tự xuống dòng. Một số giao diện DNS tự hiển thị dấu ngoặc kép quanh TXT value khi đọc lại; đó có thể chỉ là cách trình bày, không phải ký tự trong giá trị.

Có thể tồn tại nhiều TXT record trên cùng một tên miền (ví dụ SPF, xác minh dịch vụ khác và Sonatype). Hãy thêm record riêng cho verification key, không ghi đè hoặc xóa TXT record đang phục vụ email, bảo mật hay dịch vụ khác.

### 6.2. Kiểm tra đúng domain

Với namespace `com.example`, truy vấn tên miền `example.com`:

**Windows PowerShell**

~~~powershell
Resolve-DnsName example.com -Type TXT
~~~

**Windows CMD**

~~~cmd
nslookup -type=TXT example.com
~~~

**Linux/macOS**

~~~bash
dig TXT example.com +short
~~~

hoặc:

~~~bash
host -t txt example.com
~~~

Kết quả cần có TXT value chứa chính xác verification key của yêu cầu. Nếu chưa thấy:

1. Kiểm tra record được tạo đúng DNS zone và đúng domain.
2. So sánh từng ký tự của key với Portal; chú ý dấu cách và ký tự bị thiếu.
3. Kiểm tra giao diện DNS provider đã lưu/publish thay đổi chưa.
4. Truy vấn qua một resolver công khai khác và, nếu cần, truy vấn authoritative nameserver để xác định record đã được công bố ở đâu.
5. Chờ DNS propagation/cache theo TTL và thử lại.

Đừng chuyển sang bước xác nhận Portal chỉ vì giao diện quản trị DNS đã hiển thị record ở trạng thái đã lưu. Điều quan trọng là truy vấn DNS công khai thấy đúng giá trị ở đúng tên miền.

## 7. Xác nhận và theo dõi trạng thái

Khi TXT record đã hiển thị đúng:

1. Quay lại trang **View Namespaces** trong Central Portal.
2. Mở namespace request.
3. Chọn **Verify Namespace**.
4. Xác nhận khi Portal hỏi bạn đã sẵn sàng cho việc xác minh.
5. Yêu cầu chuyển sang trạng thái **Verification Pending**.
6. Làm mới trang namespace để xem kết quả; khi thành công, trạng thái chuyển thành **Verified**.

Theo tài liệu Sonatype, xác minh DNS thường hoàn thành trong vài phút nếu TXT record đã đúng. Nếu quá vài giờ vẫn pending hoặc có lỗi, xem **View History** trong menu namespace để đọc trạng thái và thông tin validation. Khi cần hỗ trợ, cung cấp namespace, domain đã kiểm tra, thời điểm tạo record, kết quả lệnh DNS và ảnh/log liên quan cho Central Support.

Các trạng thái thường gặp:

| Trạng thái | Ý nghĩa | Việc cần làm |
| --- | --- | --- |
| `Unverified` | Namespace request đã tạo nhưng chưa hoàn tất yêu cầu xác minh | Tạo bằng chứng DNS hoặc code-hosting |
| `Verification Pending` | Người dùng đã xác nhận yêu cầu kiểm tra | Chờ Portal kiểm tra và xem View History nếu kéo dài |
| `Verified` | Namespace được xác minh và cấp quyền theo phạm vi tương ứng | Kiểm tra namespace trong tài khoản/tổ chức trước khi cấu hình publish |

Nếu xác minh thất bại, đừng tạo liên tục nhiều namespace request cho cùng một domain. Trước hết đọc lịch sử, xác định sai domain, sai key, cache DNS hay vấn đề quyền sở hữu/đăng ký cũ.

## 8. Phương thức xác minh qua dịch vụ lưu trữ mã nguồn

Nếu không sở hữu tên miền riêng, Central Portal hỗ trợ một số namespace gắn với tài khoản cá nhân trên các dịch vụ code-hosting. Ví dụ theo tài liệu Sonatype:

| Dịch vụ | Namespace cá nhân mẫu |
| --- | --- |
| GitHub | `io.github.myusername` |
| GitLab | `io.gitlab.myusername` |
| Gitee | `io.gitee.myusername` |
| Bitbucket | `io.bitbucket.myusername` |

Với phương thức này, Portal yêu cầu chứng minh quyền kiểm soát tài khoản bằng cách tạo một repository **công khai và tạm thời** có tên đúng bằng Verification Key được cấp.

Ví dụ minh họa với tài khoản `myusername`:

~~~text
Namespace: io.gitlab.myusername
Verification Key: <key-do-central-portal-cap>

Repository công khai cần tạo:
https://gitlab.com/myusername/<key-do-central-portal-cap>
~~~

Các bước:

1. Tạo namespace tương ứng với username trên dịch vụ được hỗ trợ.
2. Sao chép Verification Key từ Portal.
3. Đăng nhập đúng tài khoản code-hosting.
4. Tạo repository public có tên bằng chính xác key đó; repository có thể để trống.
5. Kiểm tra repository có thể truy cập công khai mà không cần đăng nhập.
6. Quay lại Portal, bấm **Verify Namespace** và xác nhận.
7. Chờ trạng thái **Verified**; sau khi hoàn tất có thể xóa repository trống dùng riêng cho xác minh.

Không tạo repository private hoặc dùng tên gần giống key. Không đưa secret vào tên repository, README hoặc nội dung public. Repository này chỉ chứng minh khả năng kiểm soát tài khoản theo quy trình, không phải nơi lưu trữ mã nguồn release.

## 9. Lưu ý riêng với namespace GitHub

Nếu người dùng đăng ký Central Portal bằng tài khoản GitHub, Sonatype có thể tự động cấp quyền cho namespace cá nhân:

~~~text
io.github.<github-username>
~~~

Trong trường hợp tự động cấp thành công, tài khoản có thể đã có namespace Verified và không cần lặp lại quy trình DNS cho namespace cá nhân đó. Hãy kiểm tra trang namespace để xác nhận.

Có một giới hạn quan trọng: theo tài liệu hiện hành, namespace tự động được cấp dựa trên **GitHub username đã dùng để đăng nhập**, không tự động cấp theo tên GitHub organization. Vì vậy, không mặc định `io.github.my-company` sẽ được xác minh chỉ vì bạn là thành viên hoặc admin của GitHub organization `my-company`.

Nếu dự án thuộc tổ chức GitHub:

- Ưu tiên namespace dựa trên domain của tổ chức nếu tổ chức kiểm soát domain và DNS.
- Nếu muốn dùng namespace gắn với tổ chức code-hosting, kiểm tra phương thức được Central Portal hỗ trợ cho trường hợp cụ thể trước khi chọn groupId.
- Không dùng namespace cá nhân của một nhân viên làm namespace công ty dài hạn nếu tổ chức cần quyền sở hữu độc lập với tài khoản cá nhân.
- Khi cần chuyển quyền hoặc thêm người dùng vào namespace đã xác minh, dùng cơ chế tổ chức/hỗ trợ chính thức thay vì cố đăng ký lại cùng namespace.

## 10. Quản lý tổ chức và quyền publisher

Một **Organization** trong Central Portal đại diện cho một công ty, nhóm dự án hoặc cộng đồng sở hữu một hay nhiều namespace. Khi tạo namespace mới, Portal có thể tự ánh xạ vào organization đã tồn tại với cùng namespace; nếu chưa có organization phù hợp, hệ thống có thể tạo organization mới và gán người tạo làm admin.

Tài liệu Organization Management hiện hành mô tả hai vai trò thành viên:

| Vai trò | Khả năng chính |
| --- | --- |
| `Admin` | Quản lý thành viên, namespace và quyền; xem audit log; quản lý organization |
| `Member` | Có thể publish vào những namespace được cấp quyền; không quản lý thành viên hoặc xem audit log |

Quyền cụ thể hiển thị trong Portal phụ thuộc organization và namespace được cấp. Nên phân công theo nguyên tắc tối thiểu:

- Giữ số lượng admin ở mức phù hợp; bảo đảm luôn có người chịu trách nhiệm quản trị.
- Cấp quyền publish cho đúng thành viên/nhóm cần phát hành.
- Dùng tài khoản cá nhân có định danh rõ ràng, không chia sẻ mật khẩu.
- Thu hồi quyền khi thành viên rời dự án hoặc thay đổi vai trò.
- Theo dõi audit log nếu tổ chức được bật Organization Management.
- Tách quyền quản trị namespace khỏi quyền chạy CI nếu hệ thống cho phép; token CI chỉ cần quyền publish cần thiết.

Nếu không thấy tab Organizations hoặc không thấy organization dự kiến, kiểm tra tài khoản/namespace đang dùng và hướng dẫn hỗ trợ của Sonatype. Không tự tạo organization mới với tên gần giống để né vấn đề quyền.

## 11. Các tình huống namespace đã tồn tại hoặc dùng OSSRH cũ

### 11.1. Namespace đã được người khác xác minh

Nếu namespace đã Verified bởi tài khoản hoặc tổ chức khác, việc thêm TXT vào domain không mặc nhiên chuyển quyền quản lý namespace sang tài khoản của bạn. Có thể namespace thuộc organization của chính công ty nhưng do một publisher khác quản lý.

Hướng xử lý:

1. Xác định namespace thuộc tổ chức nào và publisher account nào đang quản lý.
2. Liên hệ organization admin để được mời hoặc cấp quyền phù hợp.
3. Nếu cần claim/chuyển quyền và bạn có thẩm quyền, dùng chức năng claim hoặc quy trình hỗ trợ của Central Portal.
4. Nếu có tranh chấp hoặc không xác định được chủ sở hữu, liên hệ Central Support với bằng chứng domain và thẩm quyền tổ chức.

Không cố tạo groupId khác chỉ để bắt chước namespace đã xác minh. Điều đó có thể làm người dùng nhầm lẫn về nguồn gốc và thương hiệu của artifact.

### 11.2. Namespace đã đăng ký qua OSSRH

Một số dự án cũ dùng quy trình OSSRH. Central Portal có thể hiển thị namespace trong khu vực riêng dành cho OSSRH. Theo hướng dẫn Sonatype, cùng một namespace không thể đồng thời hoạt động trong cả quy trình OSSRH cũ và Central Portal mới, nhằm duy trì tính bất biến của artifact đã phát hành.

Nếu yêu cầu namespace mới thất bại dù domain đúng:

- Kiểm tra trang namespace có mục **OSSRH Namespaces** hay không.
- Xác minh namespace có thể đang gắn với tài khoản cũ hoặc tài khoản khác trong tổ chức.
- Kiểm tra tài liệu chuyển đổi publishing workflow từ OSSRH sang Central Portal.
- Liên hệ Central Support nếu namespace thuộc tài khoản cũ mà nhóm hiện tại không truy cập được.

Không giả định một namespace cũ có thể được đăng ký mới chỉ bằng cách thêm TXT record. Cần xử lý quyền và quy trình chuyển đổi tương ứng.

## 12. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Portal báo không tìm thấy TXT | Record chưa được publish hoặc sai DNS zone | Truy vấn authoritative DNS và resolver công khai |
| `com.example` xác minh thất bại dù TXT có trên `com.example.com` | Đặt TXT sai tên miền cần kiểm tra | Đặt record trên `example.com` theo hướng dẫn cho namespace này |
| TXT hiển thị nhưng key không khớp | Copy nhầm key, thêm dấu cách hoặc dùng key của request khác | Sao chép lại key từ đúng namespace request |
| Bấm Verify quá sớm, kết quả vẫn lỗi sau khi sửa DNS | NXDOMAIN trước đó bị cache | Chờ cache hết hạn, kiểm tra DNS lại rồi mới thử lại |
| Record được lưu ở dashboard nhưng không truy vấn được | Thay đổi chưa được publish hoặc cập nhật sai provider | Kiểm tra nameserver authoritative đang được domain sử dụng |
| Tài khoản có namespace GitHub nhưng không có namespace organization | Cơ chế tự động chỉ cấp theo username cá nhân | Dùng domain tổ chức hoặc xác minh phương thức phù hợp với Sonatype |
| Không thể đăng ký namespace mới dù domain thuộc công ty | Namespace đã được xác minh ở tài khoản/organization khác hoặc gắn với OSSRH | Kiểm tra namespace list, organization và tài khoản cũ |
| `Verification Pending` kéo dài nhiều giờ | DNS chưa truyền, sai domain, lỗi cache hoặc validation | Mở View History; thu thập lệnh DNS và liên hệ Central Support |
| Đã Verified nhưng CI publish bị từ chối | Sai groupId prefix, token, tài khoản hoặc publication config | Đối chiếu namespace prefix, quyền publisher và token CI |

Để chẩn đoán nhanh, ghi lại các thông tin không nhạy cảm: namespace, domain đã kiểm tra, thời điểm thêm record, loại record, output DNS và trạng thái Portal. Không gửi verification key, Portal token, mật khẩu hay private key công khai trong ticket, log hoặc kênh chat không được bảo vệ.

## 13. Từ namespace Verified đến lần phát hành đầu tiên

Sau khi namespace chuyển sang **Verified**, hãy kiểm tra lại groupId mà dự án dự định dùng có nằm trong prefix được cấp hay không.

Ví dụ:

| Namespace đã xác minh | groupId được phép theo prefix |
| --- | --- |
| `com.example` | `com.example` |
| `com.example` | `com.example.platform` |
| `com.example` | `com.example.platform.sdk` |
| `com.example.platform` | `com.example.platform` |
| `com.example.platform` | `com.example.platform.sdk` |

Namespace `com.example.platform` không cấp quyền xuất bản lên `com.example` hoặc `com.example.other`. Đây là quan hệ tiền tố một chiều.

Tiếp theo, quy trình phát hành vẫn cần các bước riêng:

1. Chuẩn bị POM có GAV, metadata dự án, license và dependencies phù hợp.
2. Tạo sources/Javadoc và các artifact phụ cần thiết.
3. Ký artifact bằng khóa PGP được quản lý an toàn.
4. Tạo publishing token của Central Portal và cấu hình plugin/tool phát hành.
5. Gửi deployment, theo dõi validation và publish theo quy trình Portal.
6. Tải artifact đã công bố, kiểm tra POM, chữ ký và khả năng phân giải bằng dự án Maven/Gradle độc lập.

**Namespace Verified chỉ xác nhận quyền publisher đối với một phạm vi groupId.** Nó không tự động tạo POM, ký JAR, cấp token CI, kiểm thử artifact hoặc phát hành thư viện. Không đưa verification key DNS vào cấu hình Maven/Gradle như password publish; hai loại credential có mục đích khác nhau.

## 14. Checklist trước và sau khi xác minh

**Trước khi gửi yêu cầu**

- [ ] Đã chọn groupId/namespace phù hợp cấu trúc dự án và quyền domain.
- [ ] Đã xác nhận tổ chức sở hữu hoặc được ủy quyền quản lý domain.
- [ ] Đã kiểm tra tài khoản Central Portal và namespace đã tồn tại.
- [ ] Đã xác định DNS authoritative provider và người có quyền tạo TXT.
- [ ] Đã xem xét namespace cũ/OSSRH hoặc organization hiện có.

**Trước khi bấm Verify**

- [ ] Đã tạo request đúng namespace trong Central Portal.
- [ ] Đã sao chép verification key từ đúng request.
- [ ] Đã tạo TXT tại đúng domain Portal yêu cầu.
- [ ] Đã giữ nguyên giá trị key, không ghi đè TXT record khác.
- [ ] Đã truy vấn DNS công khai và nhìn thấy key chính xác.
- [ ] Chỉ sau đó mới xác nhận **Verify Namespace**.

**Sau khi Verified**

- [ ] Trạng thái Portal hiển thị `Verified`.
- [ ] GroupId của dự án nằm trong prefix namespace đã cấp.
- [ ] Organization/member có quyền publish phù hợp.
- [ ] Quyền tài khoản và token CI được quản lý an toàn.
- [ ] Quy trình POM, chữ ký, validation và consumer verification đã sẵn sàng.

## 15. Bài tập thực hành và câu hỏi tự kiểm tra

**Bài tập.** Một nhóm sở hữu domain `acme.example` và muốn xuất bản các thư viện dưới `example.acme` (namespace giả định theo reverse-DNS). Hãy lập kế hoạch xác minh và kiểm tra:

1. Xác định domain mà Portal cần kiểm tra cho namespace đã chọn; không tự suy đoán từ chuỗi groupId.
2. Tạo yêu cầu namespace trên Central Portal và sao chép verification key.
3. Mô tả record TXT gồm type, host/name, value và TTL; ghi rõ DNS provider sẽ tạo record.
4. Dùng `dig` hoặc `Resolve-DnsName` xác minh key có trên domain chính xác.
5. Chỉ sau khi truy vấn thành công mới xác nhận Verify Namespace.
6. Khi trạng thái Verified, lập bảng các groupId hợp lệ và groupId nằm ngoài prefix.
7. Đề xuất cách quản lý admin, publisher member và token CI cho tổ chức.

Bài tập dùng domain ví dụ, không tạo record hoặc đăng ký namespace thật nếu chưa có quyền quản trị domain.

**Câu 1.** Namespace và groupId có phải luôn giống hệt nhau không?

**Đáp án:** Không. Namespace là phạm vi quyền publisher; groupId là tọa độ của artifact. Một namespace là prefix của những groupId được phép xuất bản.

**Câu 2.** Với namespace `com.example`, nên đặt TXT ở `com.example.com` hay `example.com`?

**Đáp án:** Theo hướng dẫn Central Portal, hệ thống kiểm tra `example.com`. Không đặt TXT ở `com.example.com` hoặc một subdomain tự chọn khác.

**Câu 3.** Có thể bấm Verify ngay sau khi thêm record vào dashboard DNS không?

**Đáp án:** Không nên. Hãy truy vấn DNS để xác nhận đúng key đã được công bố ở đúng domain. Xác minh quá sớm có thể khiến NXDOMAIN bị cache và làm chậm quá trình.

**Câu 4.** Đã xác minh namespace `com.example.platform`, có thể publish `com.example` không?

**Đáp án:** Không. Quyền namespace mở rộng xuống các group con bắt đầu bằng prefix đã xác minh, không mở rộng ngược lên namespace cha hoặc sang nhánh ngang hàng.

**Câu 5.** Đăng nhập Central Portal bằng GitHub username có tự động cấp `io.github.<organization>` không?

**Đáp án:** Không. Tự động cấp trong trường hợp được hỗ trợ dựa trên GitHub username dùng để đăng nhập; namespace của GitHub organization không tự động được cấp theo cách đó.

**Câu 6.** Namespace đã Verified có thay thế chữ ký PGP của artifact không?

**Đáp án:** Không. Namespace quản lý quyền publisher và tạo thêm tín hiệu về nguồn phát hành; chữ ký PGP xác minh tệp với khóa ký. Cần phối hợp cả hai cùng kiểm tra provenance và nội dung artifact.

---

## Tài liệu tham khảo chính thức

- [Sonatype Central Portal — Register a Namespace](https://central.sonatype.org/register/namespace/)
- [Sonatype FAQ — How to set the DNS TXT record](https://central.sonatype.org/faq/how-to-set-txt-record/)
- [Sonatype FAQ — Difference between groupId and namespace](https://central.sonatype.org/faq/namespaces-vs-groupids/)
- [Sonatype — Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/)
- [Sonatype FAQ — Why namespaces are tied to DNS](https://central.sonatype.org/faq/namespaces-and-dns/)

Quy trình và tên mục giao diện có thể được Sonatype cập nhật. Khi thực hiện một lần đăng ký thật, hãy đối chiếu hướng dẫn trực tiếp trong Central Portal và tài liệu chính thức tại thời điểm thao tác.

**Nguyên tắc áp dụng:** Chọn namespace theo domain/tài khoản mà tổ chức thực sự kiểm soát, dùng đúng verification key của Portal, kiểm tra TXT ở đúng domain trước khi xác nhận, rồi quản lý quyền publisher theo tổ chức. Bước xác minh này tạo nền tảng cho việc xuất bản artifact có định danh và nguồn phát hành rõ ràng; nó là một phần của chuỗi tin cậy cùng POM, chữ ký và kiểm chứng bản phát hành.

