# Xác minh namespace gắn với tài khoản lưu mã theo phương thức được hỗ trợ

## 1. Namespace chứng minh điều gì?

Trước khi xuất bản thư viện JVM lên Maven Central, người phát hành phải có quyền publish dưới một **namespace** đã được xác minh. Trong tọa độ Maven, namespace thường là phần gốc của `groupId`, ví dụ `com.example` hoặc `io.github.myusername`. Những artifact dùng chung namespace tạo thành một nhóm thư viện có nguồn gốc nhận diện được.

Namespace giúp consumer phân biệt thư viện chính thức với artifact do một tài khoản khác tự nhận là của tổ chức hoặc dự án. Nếu bất kỳ ai cũng có thể publish dưới `org.apache` hay `com.google`, người dùng khó xác định artifact nào thực sự thuộc nhà phát hành mong muốn. Vì vậy, Central Portal yêu cầu publisher chứng minh quyền kiểm soát domain hoặc tài khoản lưu trữ mã tương ứng trước khi cấp quyền cho namespace.

Trong bài này, người học tập trung vào xác minh namespace liên quan đến tài khoản trên dịch vụ lưu trữ mã nguồn (code hosting). Quy trình hiện hành của Sonatype Central Portal hỗ trợ các namespace cá nhân gắn với GitHub, GitLab, Gitee và Bitbucket. Một số tài khoản GitHub còn có thể được cấp namespace cá nhân tự động khi đăng ký bằng GitHub.

Sau bài học, người học có thể:

1. Phân biệt tài khoản đăng nhập Central Portal, namespace, `groupId` và quyền publish.
2. Chọn đúng namespace cá nhân theo dịch vụ lưu trữ mã nguồn được hỗ trợ.
3. Tạo repository công khai tạm thời với tên trùng Verification Key để chứng minh quyền kiểm soát tài khoản.
4. Theo dõi trạng thái xác minh và xử lý những trường hợp không thể xác minh tự động.
5. Hiểu giới hạn của xác minh namespace và cách quản lý quyền publish sau khi xác minh.

## 2. Tách biệt tài khoản, namespace và quyền phát hành

Các khái niệm này liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Tài khoản Central Portal | Danh tính dùng để đăng nhập và quản lý hoạt động xuất bản trên Portal | Tài khoản tạo bằng email/mật khẩu hoặc đăng nhập xã hội |
| Tài khoản code hosting | Danh tính trên dịch vụ lưu trữ mã nguồn, dùng làm căn cứ chứng minh quyền kiểm soát namespace cá nhân | Tên người dùng GitHub, GitLab, Gitee hoặc Bitbucket |
| Namespace | Tiền tố nhận diện nhà phát hành trong Maven Central | `io.github.myusername` |
| `groupId` | Thành phần GAV bắt đầu bằng namespace đã được cấp quyền | `io.github.myusername.tools` |
| `artifactId` | Tên một artifact trong namespace | `report-core` |
| `version` | Phiên bản của artifact | `1.4.0` |
| Publisher permission | Quyền publish artifact dưới namespace tương ứng | Tài khoản được cấp quyền publisher trong tổ chức |

Tọa độ `io.github.myusername:report-core:1.4.0` có ba thành phần GAV. Namespace `io.github.myusername` xác định phạm vi nhà phát hành; `report-core` xác định artifact; `1.4.0` xác định phiên bản. Một namespace có thể chứa nhiều artifact và các `groupId` con, tùy phạm vi được Portal cấp.

**Đăng nhập được Central Portal không tự động có nghĩa là có quyền publish mọi `groupId`.** Ngược lại, tài khoản GitHub có thể là căn cứ xác minh namespace nhưng không thay thế tài khoản Central Portal, publishing token, khóa ký hay quyền truy cập CI/CD.

## 3. Chọn namespace theo tài khoản code hosting

Central Portal có hướng dẫn cho các namespace cá nhân dựa trên tên tài khoản ở những dịch vụ sau:

| Dịch vụ | Namespace cá nhân | Repository xác minh mẫu |
| --- | --- | --- |
| GitHub | `io.github.myusername` | `github.com/myusername/VERIFICATION_KEY` |
| GitLab | `io.gitlab.myusername` | `gitlab.com/myusername/VERIFICATION_KEY` |
| Gitee | `io.gitee.myusername` | `gitee.com/myusername/VERIFICATION_KEY` |
| Bitbucket | `io.bitbucket.myusername` | `bitbucket.org/myusername/VERIFICATION_KEY` |

Trong bảng, `myusername` là tên tài khoản thật trên dịch vụ tương ứng; `VERIFICATION_KEY` là giá trị chính xác Central Portal cấp cho yêu cầu namespace. Không tạo repository với chuỗi chữ `VERIFICATION_KEY` theo nghĩa đen.

### 3.1. Namespace cá nhân và namespace tổ chức

Quy trình xác minh bằng repository tạm thời nói trên phù hợp với **personal groupId** gắn với tên tài khoản cá nhân. Ví dụ, tài khoản GitHub `myusername` có thể sử dụng namespace `io.github.myusername`.

Đối với GitHub, Sonatype có thể tự động cấp namespace `io.github.<username>` khi người dùng đăng ký Central Portal bằng chính tài khoản GitHub đó. Việc tự động này chỉ áp dụng cho username đã dùng để đăng nhập; không nên suy luận rằng namespace `io.github.<organization>` cũng được tự động cấp. Nếu cần publish dưới namespace tổ chức hoặc tên miền riêng, hãy dùng phương thức xác minh mà Portal chỉ định, thường là xác minh domain qua DNS hoặc quy trình tổ chức/claim namespace phù hợp.

Nếu dự án thuộc một tổ chức, hãy thống nhất từ đầu ai sở hữu namespace và ai được cấp quyền publish. Không nên chọn namespace cá nhân của một maintainer khi dự án thực tế thuộc công ty hoặc cộng đồng cần duy trì quyền sở hữu lâu dài.

### 3.2. Khi nào nên dùng namespace theo domain?

Nếu tổ chức kiểm soát một domain, có thể dùng namespace reverse-domain thay vì namespace cá nhân. Ví dụ, quyền kiểm soát `example.com` có thể làm căn cứ cho namespace `com.example` và các namespace con như `com.example.platform`.

Khi xác minh DNS, Central Portal kiểm tra **đúng domain tương ứng với namespace**. Với `com.example`, hệ thống kiểm tra domain `example.com`; không phải `com.example.com`, `maven-central.example.com` hay một biến thể khác. Nếu domain là căn cứ sở hữu của tổ chức, nên ưu tiên để namespace phản ánh domain mà tổ chức thực sự kiểm soát.

Xác minh DNS là phương thức thay thế quan trọng khi dự án không phù hợp với personal namespace của code hosting, chẳng hạn cần namespace thương hiệu hoặc namespace công ty.

## 4. Xác minh namespace bằng repository công khai

### 4.1. Chuẩn bị trước khi tạo yêu cầu

Trước khi bắt đầu, người thực hiện cần:

- Có tài khoản Central Portal và truy cập được email đăng ký khi cần hỗ trợ tài khoản.
- Đăng nhập được vào tài khoản code hosting muốn dùng làm căn cứ xác minh.
- Kiểm soát quyền tạo repository công khai dưới đúng username đó.
- Chọn namespace đúng theo dịch vụ và username.
- Kiểm tra xem namespace có phải namespace của tổ chức, domain hoặc đã được đăng ký trước đó hay không.

Repository xác minh cần ở trạng thái **public** để hệ thống kiểm tra có thể truy cập. Một repository private hoặc repository thuộc tài khoản khác không chứng minh quyền kiểm soát username được yêu cầu.

### 4.2. Tạo namespace request trong Central Portal

Quy trình tổng quát:

1. Mở `https://central.sonatype.com` và đăng nhập bằng tài khoản Central Portal.
2. Mở menu tài khoản hoặc khu vực quản lý namespace theo giao diện hiện hành.
3. Chọn **Add Namespace**.
4. Nhập namespace cá nhân chính xác, ví dụ `io.gitlab.myusername`.
5. Submit yêu cầu và mở chi tiết namespace vừa tạo.
6. Kiểm tra phương thức xác minh Portal hiển thị và sao chép **Verification Key**.

Yêu cầu mới thường bắt đầu ở trạng thái **Unverified**. Tạo request chưa đồng nghĩa namespace đã được cấp quyền publish.

### 4.3. Tạo repository mang đúng Verification Key

Khi Portal cung cấp phương thức xác minh qua code hosting:

1. Đăng nhập đúng tài khoản code hosting tương ứng với namespace.
2. Tạo một repository **public** mới dưới tài khoản đó.
3. Đặt tên repository bằng chính xác Verification Key do Portal cấp, giữ nguyên ký tự, dấu gạch nối và chữ hoa/thường nếu có.
4. Repository có thể để trống; mục đích của nó là chứng minh người yêu cầu có quyền tạo nội dung công khai dưới tài khoản đó.
5. Mở URL public của repository trong cửa sổ trình duyệt không đăng nhập để kiểm tra rằng người ngoài có thể xem được.
6. Quay lại Central Portal và chọn hành động **Verify Namespace** theo hướng dẫn trên màn hình.

Ví dụ minh họa: Portal cấp key `central-verify-7f3a9c`. Người dùng GitHub `myusername` tạo repository public có địa chỉ:

`https://github.com/myusername/central-verify-7f3a9c`

Đây chỉ là key giả định để minh họa cách đặt tên. Khi làm thật, phải dùng giá trị được Portal cấp cho request đang xác minh; không tự tạo key hoặc tái sử dụng key của namespace khác.

Sau khi xác minh thành công và namespace đã được đăng ký, repository tạm thời có thể xóa nếu không còn mục đích sử dụng. Nếu muốn giữ lại làm bằng chứng vận hành, hãy đảm bảo nó không gây nhầm lẫn với repository mã nguồn chính.

### 4.4. Các trạng thái cần theo dõi

| Trạng thái | Ý nghĩa | Việc cần làm |
| --- | --- | --- |
| Unverified | Namespace request đã tạo nhưng chưa hoàn tất bước chứng minh quyền sở hữu | Kiểm tra phương thức Portal cung cấp, tạo repository public đúng key hoặc cấu hình DNS TXT |
| Verification Pending | Người dùng đã xác nhận bắt đầu kiểm tra | Chờ hệ thống xác minh, xem lại key, URL và khả năng truy cập công khai nếu có lỗi |
| Verified | Namespace đã được xác minh | Kiểm tra quyền publish và tiếp tục chuẩn bị artifact theo quy trình Central Portal |

Tên trạng thái có thể thay đổi theo phiên bản giao diện. Hãy dựa vào trạng thái và hướng dẫn hiện trên Central Portal tại thời điểm thực hiện.

## 5. Phân biệt xác minh code hosting với xác minh DNS

Hai phương thức cùng chứng minh quyền kiểm soát namespace, nhưng dùng bằng chứng khác nhau:

| Tiêu chí | Code hosting verification | DNS verification |
| --- | --- | --- |
| Bằng chứng | Repository public dưới tài khoản có username tương ứng, tên repository là Verification Key | Bản ghi DNS TXT chứa Verification Key |
| Phạm vi điển hình | Personal namespace của GitHub, GitLab, Gitee, Bitbucket | Namespace reverse-domain thuộc domain do cá nhân/tổ chức kiểm soát |
| Nơi thao tác | Dịch vụ lưu trữ mã nguồn | DNS registrar hoặc nhà cung cấp DNS/hosting |
| Kiểm tra quan trọng | Đúng account, đúng repository name, public, truy cập được | Đúng domain gốc được Portal kiểm tra, đúng giá trị TXT, DNS đã cập nhật |
| Sau xác minh | Repository tạm thời có thể xóa | TXT record có thể được giữ hoặc xóa theo hướng dẫn và chính sách tổ chức |

Với DNS, không nên nhấn xác nhận kiểm tra trước khi TXT record đã được thêm và có thể tra cứu. Sonatype cảnh báo rằng phản hồi NXDOMAIN có thể bị cache, làm quá trình xác minh chậm ngay cả khi người dùng vừa sửa DNS. Với code hosting, nguyên tắc tương tự là không yêu cầu Portal xác minh trước khi repository public đã tồn tại và truy cập được.

Không tự thay thế một phương thức bằng phương thức khác nếu Central Portal không đưa ra lựa chọn đó cho namespace request. Nếu giao diện hiển thị DNS key thì tạo repository mang key không đáp ứng yêu cầu DNS; nếu Portal chỉ định code hosting thì việc tạo TXT record ở domain không chứng minh đúng tài khoản lưu mã.

## 6. Từ namespace Verified đến quyền publish

Xác minh namespace giải quyết câu hỏi **ai có căn cứ kiểm soát namespace**, nhưng publisher còn cần hoàn thành những việc khác:

1. Đảm bảo tài khoản Central Portal có quyền publisher đối với namespace.
2. Nếu namespace thuộc organization, nhờ admin tổ chức quản lý thành viên và quyền truy cập namespace.
3. Tạo publishing token hoặc thông tin xác thực theo hướng dẫn Central Portal khi cấu hình CI/CD.
4. Chuẩn bị GAV, POM, source/Javadoc artifact, chữ ký và các metadata cần thiết.
5. Kiểm tra release candidate rồi mới gửi bản phát hành qua công cụ/plugin xuất bản tương thích.

Trong mô hình tổ chức, namespace có thể được gắn với một organization. Admin có thể mời thành viên và quản lý namespace permissions theo chức năng Portal hỗ trợ. Thành viên chỉ nên được cấp quyền cần thiết cho công việc phát hành; không chia sẻ chung mật khẩu cá nhân hoặc khóa riêng để thay thế cơ chế quản lý quyền.

**Namespace Verified không có nghĩa artifact đã được duyệt về chất lượng hoặc an toàn.** Nó cũng không tạo publishing token, không ký JAR, không xác minh dependency, và không đảm bảo POM đúng. Đây là một bước kiểm soát quyền đặt tên trong chuỗi phát hành.

### Không nhầm Verification Key với thông tin xác thực

Verification Key là giá trị dùng trong bước chứng minh quyền kiểm soát namespace. Nó không phải:

- Mật khẩu đăng nhập Central Portal.
- Publishing token dùng trong CI/CD.
- Khóa riêng PGP/OpenPGP để ký artifact.
- Mật khẩu của tài khoản GitHub/GitLab/Gitee/Bitbucket.

Không gửi password, publishing token hoặc private signing key vào repository công khai, kể cả repository xác minh tạm thời. Tài liệu hỗ trợ của Sonatype cũng nêu rõ support không yêu cầu người dùng gửi các bí mật này để chứng minh danh tính.

## 7. Những tình huống thường gặp và cách xử lý

| Tình huống | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Namespace request tạo được nhưng vẫn Unverified | Chưa tạo repository, repository private hoặc tên không trùng key | Đối chiếu key từng ký tự, kiểm tra URL public và đúng username |
| Portal không tìm thấy repository xác minh | Repository nằm dưới account khác hoặc sai dịch vụ | Tạo repository dưới đúng tài khoản gắn với namespace |
| Đã tạo repository nhưng xác minh thất bại | Chưa public, repository chưa truy cập được hoặc request dùng namespace khác | Mở URL ở trạng thái đăng xuất, kiểm tra lại namespace và Verification Key |
| Đăng nhập GitHub nhưng không thấy namespace tự động | Tài khoản Central Portal không được tạo/đăng nhập bằng GitHub tương ứng hoặc provisioning không diễn ra | Kiểm tra phương thức đăng nhập và username; liên hệ Central Support nếu vẫn thiếu |
| Muốn dùng `io.github.organization` | Cơ chế tự động chỉ hỗ trợ username GitHub dùng để đăng nhập | Dùng namespace/domain phù hợp hoặc hỏi Central Support về lựa chọn cho tổ chức |
| Domain namespace bị từ chối | TXT đặt sai domain, sai key hoặc chưa cập nhật DNS | Đối chiếu domain gốc mà Portal kiểm tra và đợi DNS cập nhật |
| Namespace đã tồn tại hoặc trùng namespace cũ | Namespace có thể thuộc publisher khác hoặc workflow OSSRH cũ | Xác minh đúng tài khoản; kiểm tra namespace hiện có và liên hệ Central Support |
| Namespace Verified nhưng CI không publish được | Thiếu publisher permission, token sai, cấu hình server sai hoặc artifact không đáp ứng yêu cầu | Kiểm tra organization access, publishing credentials và log của công cụ xuất bản |

Nếu đã làm theo hướng dẫn chính thức mà trạng thái không thay đổi hoặc request báo lỗi, hãy ghi lại namespace, trạng thái, URL repository public và các bước tái hiện để gửi Central Support. Không gửi mật khẩu, publishing token hoặc private key trong ticket hỗ trợ.

## 8. Ví dụ xuyên suốt: maintainer GitLab xác minh namespace cá nhân

Giả sử maintainer có tài khoản GitLab `minh-dev` và muốn phát hành thư viện `client-core`.

**Bước 1 — Chọn tọa độ:** maintainer chọn namespace cá nhân `io.gitlab.minh-dev`; GAV dự kiến có thể là `io.gitlab.minh-dev:client-core:1.0.0`.

**Bước 2 — Tạo request:** maintainer đăng nhập Central Portal, thêm namespace `io.gitlab.minh-dev` và nhận Verification Key `central-verify-ab12cd` (giá trị giả định).

**Bước 3 — Chứng minh tài khoản:** maintainer tạo repository public `https://gitlab.com/minh-dev/central-verify-ab12cd`. Repository có thể để trống.

**Bước 4 — Yêu cầu xác minh:** maintainer mở lại namespace request trong Portal, kiểm tra key và bấm Verify Namespace theo hướng dẫn.

**Bước 5 — Kiểm tra kết quả:** khi trạng thái chuyển thành Verified, maintainer xác nhận quyền publish của tài khoản và tiếp tục chuẩn bị POM, ký artifact, cấu hình công cụ xuất bản.

**Bước 6 — Dọn repository tạm:** sau khi namespace đã được xác minh và đăng ký, maintainer có thể xóa repository chỉ dùng cho mục đích chứng minh quyền sở hữu.

Trong ví dụ này, repository xác minh không phải nơi lưu source code của `client-core`, và namespace Verified không tự động phát hành GAV `io.gitlab.minh-dev:client-core:1.0.0`. Các bước build, kiểm thử, ký và publish vẫn cần thực hiện riêng.

## 9. Bài thực hành và câu hỏi tự đánh giá

### Bài 1 — chọn namespace phù hợp

Một maintainer có các lựa chọn sau:

- Dự án cá nhân trên GitHub với username `dev-lan`.
- Dự án cá nhân trên GitLab với username `lan-team`.
- Dự án thuộc công ty có domain `example.org`.
- Dự án thuộc một GitHub organization.

Hãy đề xuất namespace phù hợp cho từng trường hợp, chỉ rõ trường hợp nào có thể dùng personal groupId theo code hosting, trường hợp nào cần domain verification hoặc xác nhận quyền tổ chức. Giải thích vì sao không nên mặc định `io.github.<organization>` được tự động cấp.

### Bài 2 — mô phỏng xác minh

Giả sử Central Portal tạo namespace request `io.gitee.demo-user` và cấp Verification Key `central-verify-123xyz`.

1. Viết URL repository public cần tạo dưới tài khoản Gitee `demo-user`.
2. Nêu ba điều cần kiểm tra trước khi nhấn Verify Namespace.
3. Giải thích vì sao repository private hoặc repository đặt dưới tài khoản khác không đủ chứng minh.
4. Nêu khi nào có thể xóa repository tạm thời.

### Bài 3 — chẩn đoán namespace không xác minh được

Một nhóm đăng nhập Central Portal bằng email/mật khẩu, tạo namespace `io.github.acme-team`, rồi tạo repository `github.com/acme-team/verification-key`. Portal không xác minh được.

Hãy xác định những giả định sai có thể có: namespace đang dùng tên organization thay cho username cá nhân; repository name có thể không đúng Verification Key được cấp; tài khoản Central Portal và GitHub không được tự động liên kết như trường hợp đăng ký bằng GitHub. Đề xuất cách chuyển sang namespace phù hợp hoặc phương thức domain verification được Portal hỗ trợ.

### Câu hỏi tự đánh giá

1. Namespace khác `artifactId` và `version` ở điểm nào?
2. Xác minh namespace qua code hosting chứng minh quyền gì?
3. Bốn dịch vụ code hosting nào được Sonatype nêu cho personal namespace?
4. Verification Key phải được đặt ở đâu trong repository xác minh?
5. Vì sao namespace `io.github.<username>` có thể được cấp tự động nhưng namespace organization không được suy luận tương tự?
6. Namespace Verified có đồng nghĩa tài khoản đã có publishing token và khóa ký không?
7. Khi xác minh qua DNS, vì sao phải dùng đúng domain gốc tương ứng với namespace?

## 10. Tài liệu tham khảo chính thức

- [Sonatype Central Portal — Register a Namespace](https://central.sonatype.org/register/namespace/): quy tắc chọn namespace, personal namespace theo GitHub/GitLab/Gitee/Bitbucket, xác minh bằng repository public và DNS TXT.
- [Sonatype — Register to Publish via the Central Portal](https://central.sonatype.org/register/central-portal/): tạo tài khoản Portal và bắt đầu quy trình đăng ký namespace.
- [Sonatype — Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/): quản lý thành viên, vai trò admin/member và quyền truy cập namespace trong tổ chức.
- [Sonatype — Why are namespaces tied to DNS or repository hosts?](https://central.sonatype.org/faq/namespaces-and-dns/): lý do kiểm soát namespace gắn với domain hoặc tài khoản lưu trữ mã.
- [Sonatype — Support](https://central.sonatype.org/pages/support/): cách yêu cầu trợ giúp khi xác minh hoặc quản lý quyền publish gặp lỗi.

Giao diện và quy trình của Central Portal có thể được cập nhật. Khi thực hiện thật, hãy làm theo phương thức hiển thị cho namespace request cụ thể và tài liệu Sonatype hiện hành.
