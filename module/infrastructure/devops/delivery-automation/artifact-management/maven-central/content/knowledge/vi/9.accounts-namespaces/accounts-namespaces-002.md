# Chọn namespace dựa trên quyền sở hữu thay vì tên mong muốn

Khi chuẩn bị phát hành thư viện JVM lên Maven Central, nhóm thường muốn chọn một `groupId` ngắn, đẹp và thể hiện thương hiệu hoặc tên dự án. Tuy nhiên, `groupId` không chỉ là nhãn để người dùng nhìn thấy trong dependency. Nó là phần namespace định danh nhà phát hành trong tọa độ Maven và gắn với quyền xuất bản artifact.

Một tên miền, thương hiệu hoặc tên nhóm nghe có vẻ phù hợp **không tự tạo ra quyền sử dụng namespace tương ứng**. Nhóm cần chọn namespace mà mình có thể chứng minh quyền kiểm soát hoặc được chủ thể có thẩm quyền cho phép, xác minh theo quy trình Maven Central đang áp dụng và duy trì quyền đó trong suốt vòng đời thư viện.

## 1. Namespace trong Maven là gì?

Một dependency Maven được xác định bằng tọa độ GAV:

~~~text
groupId:artifactId:version

Ví dụ:
com.acme.platform:date-kit:1.2.0
~~~

Trong đó:

- `groupId` là namespace của nhà phát hành hoặc nhóm sản phẩm.
- `artifactId` xác định module cụ thể trong namespace đó.
- `version` xác định bản phát hành của module.

Với quy ước tên miền đảo ngược, tên miền `acme.com` thường dẫn đến namespace `com.acme`; nhóm có thể tổ chức module dưới các nhánh như `com.acme.platform` hoặc `com.acme.security` nếu phạm vi đó được phép theo quy tắc namespace của hệ thống xuất bản.

Namespace không phải:

- Tên hiển thị của công ty trong giao diện quản trị.
- Package Java/Kotlin bắt buộc phải trùng với `groupId`.
- Tên artifact hoặc tên repository Git.
- Một chuỗi có thể tự chọn chỉ vì chưa thấy người khác sử dụng.

Package `com.acme.date` có thể được đặt trong module có GAV `com.acme.platform:date-kit:1.2.0`. Package và `groupId` có thể cùng quy ước đặt tên, nhưng chúng phục vụ những mục đích khác nhau.

## 2. Vì sao phải dựa trên quyền sở hữu?

Maven Central cần xác minh nhà phát hành có thẩm quyền sử dụng namespace trước khi cho phép xuất bản. Việc này giúp người dùng phân biệt artifact chính thức với artifact do một bên không liên quan phát hành dưới tên dễ gây nhầm lẫn.

Hãy phân biệt ba câu hỏi:

| Câu hỏi | Ý nghĩa | Bằng chứng cần có |
| --- | --- | --- |
| Nhóm muốn dùng tên nào? | Mong muốn về thương hiệu và cấu trúc kỹ thuật | Đề xuất naming convention |
| Ai có quyền với namespace? | Chủ thể kiểm soát tên miền, tài khoản hoặc tổ chức được chấp nhận để xác minh | Quyền quản trị thực tế và bằng chứng xác minh theo quy trình Central |
| Ai được phép phát hành? | Tài khoản hoặc thành viên được cấp quyền thực hiện publish | Quyền truy cập trong hệ thống xuất bản và thông tin xác thực hợp lệ |

Ba khái niệm có liên quan nhưng không đồng nhất. Một lập trình viên có thể được cấp quyền publish cho namespace của công ty mà không phải là chủ sở hữu tên miền. Ngược lại, người quản lý tên miền chưa chắc đã được cấp tài khoản hoặc quyền thao tác xuất bản.

**Quy tắc quyết định:** Chọn namespace trước hết theo chủ thể có thể chứng minh quyền kiểm soát và chịu trách nhiệm duy trì nó. Sau đó mới chọn phần hậu tố thể hiện sản phẩm hoặc nhóm kỹ thuật.

## 3. Những căn cứ thường dùng để chọn namespace

### 3.1. Tổ chức sở hữu tên miền

Đây thường là lựa chọn phù hợp với thư viện do doanh nghiệp, trường học hoặc tổ chức phát triển:

| Tên miền thuộc quyền kiểm soát | Namespace theo quy ước đảo ngược | Ví dụ module |
| --- | --- | --- |
| `acme.com` | `com.acme` | `com.acme.platform:date-kit:1.2.0` |
| `example.org` | `org.example` | `org.example.tools:json-kit:2.0.0` |
| `dev.acme.vn` | `vn.acme.dev` | `vn.acme.dev.shared:logging:1.0.0` |

Các tên miền và tọa độ trên là ví dụ. Chỉ sử dụng namespace tương ứng nếu tổ chức thật sự kiểm soát tên miền và quy trình xác minh của Maven Central chấp nhận bằng chứng đó.

Ưu điểm của cách đặt này:

- Namespace phản ánh tổ chức chịu trách nhiệm về thư viện.
- Có thể tổ chức nhiều module theo sản phẩm hoặc bộ phận.
- Khi nhân sự thay đổi, tổ chức vẫn có thể duy trì tên miền và quyền quản trị namespace.
- Người tiêu thụ có thêm tín hiệu để nhận biết nguồn phát hành.

Không suy luận rằng có quyền sử dụng thương hiệu đồng nghĩa có quyền kiểm soát tên miền. Một công ty có tên Acme nhưng không quản lý `acme.com` không nên tự chọn `com.acme` chỉ vì tên đó phù hợp về mặt thương hiệu.

### 3.2. Nhà phát triển cá nhân hoặc dự án cộng đồng

Với cá nhân không sở hữu tên miền riêng, Maven Central có thể hỗ trợ một namespace gắn với danh tính nhà phát triển, chẳng hạn dạng `io.github.<username>` trong những trường hợp được chính sách và quy trình xác minh hiện hành chấp nhận.

Ví dụ minh họa:

~~~text
io.github.devname:date-utils:1.0.0
~~~

Trước khi dùng, cần:

1. Kiểm tra chính xác định danh tài khoản hoặc tổ chức được phép xác minh.
2. Đọc hướng dẫn hiện hành của Central Portal cho loại namespace đó.
3. Thực hiện challenge hoặc bước xác minh được Portal yêu cầu.
4. Bảo đảm tài khoản có thể được duy trì lâu dài; tránh phụ thuộc vào tài khoản cá nhân sắp bị xóa hoặc chuyển giao.

Không tự suy ra rằng mọi chuỗi có tiền tố `io.github` đều được chấp nhận hoặc có thể phát hành cho bất kỳ tài khoản nào. Phạm vi hợp lệ phải dựa trên namespace mà Portal xác minh và cấp quyền.

### 3.3. Dự án thuộc một tổ chức khác

Một nhóm có thể phát triển thư viện cho khách hàng, đối tác hoặc một dự án mã nguồn mở do tổ chức khác sở hữu. Trong trường hợp đó, cần xác định ai có quyền cấp namespace:

- Nếu tổ chức sở hữu tên miền và namespace, phải có sự cho phép rõ ràng của người quản trị có thẩm quyền.
- Nếu dự án thuộc một foundation hoặc tổ chức cộng đồng, cần theo quy định quản trị và quy trình phát hành của tổ chức đó.
- Nếu chỉ là nhà thầu hoặc người đóng góp, không được tự lấy tên miền của khách hàng hoặc tên tổ chức làm namespace.

Quyền đóng góp mã nguồn, quyền quản trị repository Git và quyền xuất bản dưới namespace là ba loại quyền khác nhau. Có quyền merge pull request không mặc nhiên có quyền phát hành artifact chính thức.

## 4. Chọn phạm vi namespace ổn định

Sau khi xác định chủ thể có quyền, nhóm cần chọn một cấu trúc đủ rộng để hỗ trợ các module hiện tại và tương lai.

Ví dụ một tổ chức kiểm soát `acme.com` có thể đề xuất:

~~~text
com.acme
├── com.acme.platform
├── com.acme.security
└── com.acme.data
~~~

Các module tương ứng:

~~~text
com.acme.platform:runtime-api:1.0.0
com.acme.security:token-client:2.1.0
com.acme.data:query-core:3.0.0
~~~

Đây là cấu trúc định hướng, không phải khẳng định mọi namespace con tự động được xác minh khi namespace gốc được xác minh. Trước khi phát hành, kiểm tra phạm vi namespace được Portal ghi nhận và các quy tắc áp dụng cho namespace con.

Một số nguyên tắc đặt tên:

1. Chọn một namespace gốc gắn với tổ chức hoặc danh tính có thể duy trì.
2. Chỉ thêm hậu tố theo sản phẩm, nền tảng hoặc nhóm module khi có lý do quản trị rõ ràng.
3. Giữ tên ổn định qua các lần đổi tên nội bộ; không dùng tên sprint, tên dự án tạm hoặc tên nhân sự.
4. Tránh tạo quá nhiều namespace gần giống nhau cho cùng một tổ chức.
5. Thống nhất cách viết hoa/thường và quy tắc phân cấp trước khi phát hành artifact đầu tiên.

Namespace là một phần của tọa độ công khai. Khi người dùng đã khai báo dependency theo GAV, việc đổi namespace sẽ làm thay đổi tọa độ và cần kế hoạch di chuyển.

## 5. Những lựa chọn dễ sai

| Lựa chọn | Vì sao không đủ căn cứ | Hướng xử lý |
| --- | --- | --- |
| Dùng tên miền của một công ty nổi tiếng vì thư viện tương thích với sản phẩm của họ | Quan hệ tích hợp không chứng minh quyền kiểm soát tên miền hoặc quyền xuất bản | Dùng namespace thuộc tổ chức của mình hoặc xin ủy quyền hợp lệ |
| Dùng tên thương hiệu nhưng không sở hữu tên miền | Quyền sử dụng nhãn hiệu và quyền kiểm soát DNS là các vấn đề khác nhau | Xác minh chủ thể sở hữu namespace và làm rõ quyền sử dụng |
| Chọn tên miền đang rao bán nhưng chưa sở hữu | Ý định mua hoặc thỏa thuận chưa hoàn tất không chứng minh quyền kiểm soát hiện tại | Chỉ tiến hành sau khi quyền quản trị được chuyển giao và xác minh |
| Dùng namespace của công ty cho thư viện cá nhân mà không có phê duyệt | Có thể tạo ấn tượng artifact là sản phẩm chính thức của công ty | Xin phê duyệt hoặc dùng namespace cá nhân hợp lệ |
| Dùng tài khoản GitHub cá nhân của nhân viên làm namespace chính thức cho tổ chức | Nhân viên có thể rời nhóm hoặc mất quyền kiểm soát tài khoản | Ưu tiên namespace do tổ chức duy trì hoặc cơ chế quản trị được ủy quyền |
| Dùng một namespace gần giống dự án nổi tiếng | Có thể gây nhầm lẫn nguồn gốc hoặc vi phạm chính sách sử dụng | Chọn định danh phân biệt, minh bạch và có quyền xác minh |
| Tạo namespace mới cho mỗi module | Làm phân mảnh danh tính nhà phát hành và tăng chi phí quản trị | Dùng một namespace gốc, phân nhóm module bằng hậu tố phù hợp |

Đặc biệt, **tên chưa được người khác sử dụng không đồng nghĩa với tên mình có quyền sử dụng**. Việc kiểm tra trùng lặp chỉ giúp tránh xung đột; nó không thay thế xác minh quyền sở hữu.

## 6. Xác minh namespace trong Maven Central Portal

Maven Central quản lý việc xác minh namespace qua hệ thống xuất bản Central Portal. Tên giao diện và các phương thức chứng minh có thể thay đổi theo chính sách hiện hành, vì vậy hãy thực hiện theo hướng dẫn đang hiển thị trong tài khoản tại thời điểm đăng ký.

Luồng công việc tổng quát:

1. **Đăng nhập Central Portal** bằng tài khoản do cá nhân hoặc tổ chức chịu trách nhiệm quản lý.
2. **Xác định namespace chính xác** muốn đăng ký, chẳng hạn `com.acme.platform`. Không bắt đầu bằng một tên hiển thị chung chung.
3. **Kiểm tra yêu cầu và trạng thái namespace** trong Portal, bao gồm phạm vi được phép và liệu namespace đã được xác minh hoặc thuộc một chủ thể khác hay chưa.
4. **Chọn phương thức xác minh được hỗ trợ** cho namespace đó. Portal sẽ hướng dẫn cách chứng minh quyền kiểm soát, ví dụ qua cấu hình DNS hoặc định danh tài khoản/tổ chức được chấp nhận.
5. **Thực hiện challenge đúng nguyên văn** theo giá trị, vị trí và thời hạn Portal yêu cầu. Không tự thay đổi nội dung bản ghi hoặc dùng một bằng chứng của namespace khác.
6. **Chờ hệ thống xác minh** và kiểm tra trạng thái. Nếu thất bại, đối chiếu tên miền, bản ghi, quyền DNS và phạm vi namespace trước khi thử lại.
7. **Ghi nhận chủ sở hữu và người được phép publish** trong quy trình quản trị nội bộ.

Không nên sao chép một hướng dẫn xác minh cũ rồi áp dụng cho mọi tài khoản. Central Portal là nguồn quyết định phương thức và bằng chứng hợp lệ cho namespace cụ thể.

### Nếu xác minh qua DNS

Khi Portal yêu cầu chứng minh quyền kiểm soát DNS:

- Người quản trị DNS của tên miền phải có khả năng tạo hoặc cập nhật bản ghi theo đúng hướng dẫn.
- Dùng chính xác tên record, loại record và giá trị challenge Portal cung cấp.
- Kiểm tra bản ghi đã được công bố và có thể truy vấn từ bên ngoài trước khi yêu cầu xác minh lại.
- Không xóa bản ghi xác minh khi chưa hiểu yêu cầu duy trì của Portal hoặc quy trình tổ chức.

Ví dụ minh họa, không phải giá trị challenge có thể dùng thật:

~~~text
Tên miền: acme.com
Namespace dự kiến: com.acme
Bằng chứng: bản ghi DNS theo hướng dẫn riêng của Central Portal
~~~

Việc thêm một TXT record tùy ý không tạo ra quyền xuất bản. Giá trị cần dùng phải là challenge gắn với namespace và tài khoản đang xác minh.

### Nếu xác minh qua danh tính tài khoản

Một số loại namespace có thể gắn với tài khoản hoặc tổ chức trên nền tảng mã nguồn. Khi đó, cần kiểm tra:

- Định danh tài khoản chính xác mà Portal yêu cầu.
- Quyền sở hữu hoặc quyền quản trị tổ chức.
- Phạm vi namespace mà bằng chứng đó cho phép.
- Khả năng duy trì tài khoản và chuyển giao quyền quản trị về sau.

Không giả định xác minh tài khoản cá nhân tự động cho phép xuất bản dưới namespace của một tổ chức khác.

## 7. Phân biệt namespace, tài khoản và quyền publish

Trong quy trình phát hành, ba lớp quản trị thường cần được xem xét riêng:

| Lớp | Quản lý điều gì? | Câu hỏi cần kiểm tra |
| --- | --- | --- |
| Namespace | Danh tính và phạm vi groupId được phép phát hành | Tổ chức/cá nhân nào chứng minh quyền sử dụng namespace? |
| Tài khoản Portal | Người hoặc tổ chức đăng nhập và quản lý thông tin xuất bản | Tài khoản do ai sở hữu, ai có quyền quản trị? |
| Credentials/quyền publish | Khả năng xác thực và gửi artifact vào hệ thống | CI hoặc người phát hành được cấp quyền nào, token được bảo vệ ra sao? |

Ví dụ: tổ chức Acme sở hữu namespace `com.acme`. Một maintainer được cấp quyền vận hành release có thể tạo token phục vụ CI theo quy trình nội bộ. Người đó không cần sở hữu tên miền, nhưng quyền publish phải đến từ chủ thể có thẩm quyền.

### Nguyên tắc quản trị cho nhóm

- Duy trì ít nhất một chủ thể tổ chức có thể tiếp quản quyền quản trị namespace khi nhân sự thay đổi.
- Cấp quyền publish theo vai trò và nhu cầu, không chia sẻ mật khẩu cá nhân hoặc token giữa nhiều người.
- Dùng credentials riêng cho CI, lưu trong secret store và giới hạn phạm vi sử dụng.
- Có quy trình thu hồi token khi nhân sự, nhà thầu hoặc hệ thống CI ngừng được phép phát hành.
- Ghi lại ai phê duyệt namespace, ai quản lý DNS/tài khoản và ai chịu trách nhiệm release.

Quản trị namespace là một phần của chuỗi cung ứng phần mềm. Nếu quyền sở hữu chỉ phụ thuộc vào một tài khoản cá nhân không thể bàn giao, tổ chức có thể mất khả năng duy trì các bản phát hành trong tương lai.

## 8. Tác động của việc chọn sai hoặc đổi namespace

Giả sử thư viện ban đầu phát hành dưới:

~~~text
com.acme.platform:date-kit:1.2.0
~~~

Sau đó nhóm phát hiện không có quyền sử dụng namespace này và muốn chuyển sang:

~~~text
io.github.acme-team:date-kit:1.2.1
~~~

Đây là **tọa độ khác**. Người dùng khai báo GAV cũ sẽ không tự động nhận bản mới chỉ vì mã nguồn giống nhau. Hệ quả có thể gồm:

- Ứng dụng phải thay dependency coordinates.
- BOM và dependency management cần cập nhật.
- Tài liệu, ví dụ, pipeline và SBOM cần phản ánh namespace mới.
- Các ứng dụng đã phát hành vẫn có thể tham chiếu tọa độ cũ.
- Cần thông báo migration và kế hoạch hỗ trợ phù hợp.

Maven có cơ chế POM relocation trong một số trường hợp để thông báo tọa độ mới. Cơ chế này cần được cấu hình và kiểm tra cẩn thận; nó không làm hai GAV trở thành một định danh duy nhất và không thay thế việc thông báo cho người tiêu thụ.

Vì vậy, nên xác minh quyền namespace **trước khi phát hành release đầu tiên**. Sửa sai sau khi tọa độ đã được sử dụng sẽ tốn chi phí cho cả nhà phát hành và người tiêu thụ.

## 9. Ví dụ ra quyết định theo từng bối cảnh

### Tình huống A: Công ty có tên miền riêng

Acme sở hữu và quản trị `acme.com`, có nhóm Platform phát hành thư viện dùng chung.

Đề xuất:

~~~text
Namespace gốc: com.acme
Module:         com.acme.platform:runtime-api:1.0.0
Chủ thể quản lý: Acme
~~~

Trước khi dùng, người có quyền quản trị tên miền phối hợp thực hiện xác minh trên Central Portal. Nhóm Platform chỉ publish sau khi namespace được xác minh và tài khoản được cấp quyền.

### Tình huống B: Cá nhân duy trì thư viện mã nguồn mở

Một maintainer không có tên miền riêng muốn phát hành thư viện tiện ích.

Đề xuất:

~~~text
Namespace dự kiến: io.github.devname
Module:            io.github.devname:date-utils:1.0.0
Chủ thể quản lý:   tài khoản/định danh được Central Portal chấp nhận
~~~

Maintainer phải kiểm tra phương thức xác minh hiện hành và khả năng duy trì tài khoản. Nếu dự án sau này chuyển sang một tổ chức, cần đánh giá quyền namespace và kế hoạch di chuyển trước khi thay tọa độ.

### Tình huống C: Nhà thầu phát triển thư viện cho khách hàng

Nhà thầu có quyền commit mã vào repository của khách hàng nhưng không sở hữu tên miền khách hàng.

Đề xuất:

- Không tự đăng ký namespace theo tên miền khách hàng.
- Đề nghị khách hàng xác minh namespace và cấp quyền publish cho người hoặc CI được ủy quyền.
- Nếu khách hàng không muốn quản lý phát hành, thống nhất một chủ thể khác có quyền sở hữu namespace và chịu trách nhiệm lâu dài.

### Tình huống D: Dự án cộng đồng có nhiều maintainer

Nhóm có nhiều người đóng góp, không muốn namespace gắn với một cá nhân.

Đề xuất:

- Xác định tổ chức hoặc pháp nhân/cộng đồng chịu trách nhiệm.
- Dùng namespace thuộc quyền kiểm soát của tổ chức hoặc cơ chế danh tính tổ chức được Central hỗ trợ.
- Có ít nhất hai maintainer đủ thẩm quyền vận hành quy trình quản trị nếu chính sách của tổ chức cho phép.
- Dùng tài khoản/credentials phục vụ phát hành theo quy trình kiểm soát, không phụ thuộc vào một máy cá nhân.

## 10. Quy trình lựa chọn namespace trước release

Nhóm có thể dùng quy trình sau trong giai đoạn chuẩn bị thư viện:

1. **Xác định chủ thể phát hành:** công ty, tổ chức cộng đồng hay cá nhân chịu trách nhiệm về artifact.
2. **Liệt kê căn cứ sở hữu:** tên miền, quyền quản trị DNS, tài khoản/tổ chức hoặc văn bản ủy quyền phù hợp.
3. **Đề xuất namespace theo quy ước:** đảo ngược tên miền hoặc dùng dạng danh tính được Central chấp nhận; không bắt đầu từ tên thương hiệu mong muốn.
4. **Thiết kế phân cấp:** chọn namespace gốc và hậu tố cho module; kiểm tra phạm vi namespace thực sự được cấp.
5. **Xác minh trên Central Portal:** làm theo challenge và hướng dẫn hiện hành, lưu trạng thái xác minh.
6. **Phân quyền publish:** xác định tài khoản quản trị, maintainer và CI; cấp credentials theo nguyên tắc tối thiểu.
7. **Đưa tọa độ vào build:** đặt groupId/group tương ứng trong POM hoặc Gradle publication; kiểm tra POM tạo ra.
8. **Kiểm tra trước release:** xác minh mọi module sử dụng đúng namespace và repository path dự kiến.
9. **Lưu hồ sơ:** ghi chủ sở hữu namespace, bằng chứng xác minh, người quản lý, ngày rà soát và quy trình chuyển giao.

Một hồ sơ nội bộ đơn giản có thể gồm:

| Trường | Giá trị cần ghi |
| --- | --- |
| Chủ thể phát hành | Tên tổ chức hoặc maintainer chịu trách nhiệm |
| Namespace đã xác minh | Chuỗi groupId và phạm vi được Central Portal ghi nhận |
| Căn cứ xác minh | Loại bằng chứng và nơi quản lý, không lưu bí mật/token vào tài liệu |
| Chủ sở hữu DNS/tài khoản | Nhóm hoặc vai trò quản trị |
| Người được phép release | Maintainer/CI được cấp quyền |
| Ngày rà soát | Ngày kiểm tra quyền và thông tin liên hệ |
| Kế hoạch chuyển giao | Cách duy trì namespace khi thay đổi nhân sự hoặc tổ chức |

## 11. Bài tập thực hành

### Bài tập 1: Tên mong muốn hay tên miền được kiểm soát?

Một nhóm muốn phát hành dưới `com.acme` vì tên công ty là Acme. Tuy nhiên, công ty không quản trị tên miền `acme.com`; tên miền này thuộc một đơn vị khác.

**Câu hỏi:** Nhóm có nên chọn namespace đó không?

**Đáp án:** Không nên chỉ dựa trên tên công ty. Nhóm cần xác định namespace mà mình có thể chứng minh quyền kiểm soát hoặc được chủ thể có thẩm quyền cho phép, rồi xác minh theo quy trình Central Portal. Tên thương hiệu không tự tạo quyền với namespace.

### Bài tập 2: Phân biệt namespace và package

Mã nguồn dùng package `com.acme.date`, nhưng nhóm đã xác minh namespace `org.example.tools`.

**Câu hỏi:** Có bắt buộc phải đổi package để trùng với namespace không?

**Đáp án:** Không. Package và groupId là hai khái niệm khác nhau. Tuy nhiên, nhóm nên chọn quy ước nhất quán, dễ hiểu và tránh gây nhầm lẫn về nguồn gốc thư viện.

### Bài tập 3: Quyền của nhà thầu

Một nhà thầu có quyền push mã nguồn vào repository của khách hàng nhưng không quản trị DNS hoặc tài khoản Central Portal của khách hàng.

**Câu hỏi:** Nhà thầu có thể tự phát hành dưới namespace theo tên miền khách hàng không?

**Đáp án:** Không chỉ dựa trên quyền push mã. Khách hàng hoặc chủ thể có thẩm quyền phải xác minh namespace và cấp quyền publish phù hợp. Quyền đóng góp mã nguồn không đồng nghĩa quyền sở hữu namespace.

### Bài tập 4: Tài khoản cá nhân rời tổ chức

Một thư viện chính thức của công ty đang dùng namespace gắn với tài khoản GitHub cá nhân của một nhân viên. Nhân viên đó chuẩn bị rời công ty.

**Câu hỏi:** Rủi ro chính là gì và nên xử lý ra sao?

**Đáp án:** Tổ chức có thể mất khả năng duy trì quyền quản trị hoặc xác minh namespace khi tài khoản thay đổi quyền kiểm soát. Cần rà soát cơ chế chuyển giao được Central hỗ trợ, thiết lập chủ thể tổ chức chịu trách nhiệm và đánh giá tác động nếu phải chuyển GAV. Không tự giả định namespace cá nhân có thể đổi chủ mà không cần quy trình.

### Bài tập 5: Đổi namespace sau khi đã phát hành

Một module đã được người dùng khai báo dưới `com.acme.platform:date-kit:1.2.0`. Nhóm muốn chuyển sang `io.github.acme-team:date-kit:1.3.0`.

**Câu hỏi:** Hai tọa độ có được xem là cùng một artifact không? Người dùng cần làm gì?

**Đáp án:** Đây là hai tọa độ khác nhau vì groupId thay đổi. Người dùng cần cập nhật dependency hoặc nhận hướng dẫn di chuyển; nhà phát hành có thể xem xét POM relocation nếu phù hợp, nhưng vẫn phải công bố thay đổi và kiểm tra khả năng tương thích.

Một namespace phù hợp là namespace mà nhà phát hành có thể **chứng minh quyền sử dụng, duy trì quyền quản trị và chịu trách nhiệm lâu dài**. Chọn theo căn cứ đó trước khi phát hành giúp GAV ổn định, tránh nhầm lẫn nguồn gốc và giảm chi phí di chuyển dependency khi thư viện đã được sử dụng rộng rãi.
