# Mô hình danh tính cho người dùng, thiết bị và khối lượng công việc

Xác thực bằng chứng chỉ số cần một câu trả lời rõ ràng cho câu hỏi: chứng chỉ này đại diện cho ai hoặc cho thành phần nào? Trong một hệ thống, danh tính có thể thuộc về con người, thiết bị vật lý hoặc một khối lượng công việc (workload) như dịch vụ, tiến trình xử lý hay tác nhân tự động. Các loại danh tính này có vòng đời, cách chứng minh quyền đăng ký và phạm vi sử dụng khác nhau.

Một mô hình danh tính tốt xác định rõ chủ thể được đại diện, cách đặt tên, bằng chứng dùng để cấp chứng chỉ, cơ quan có quyền phát hành và cách thu hồi khi trạng thái thay đổi. Nếu các khái niệm đó không rõ, chứng chỉ có thể hợp lệ về mặt mật mã nhưng vẫn đại diện sai đối tượng hoặc được dùng ngoài phạm vi dự kiến.

Bài học thuộc module `SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION`, chương `Danh tính và chính sách cấp chứng chỉ`. Nội dung trình bày các nguyên tắc bảo mật và PKI chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

Sau bài học, người học có thể:

- Phân biệt danh tính người dùng, thiết bị và workload trong hệ thống xác thực.
- Xác định các thuộc tính danh tính phù hợp để đưa vào chứng chỉ.
- Giải thích cách tổ chức đăng ký, xác minh và liên kết danh tính với khóa công khai.
- Thiết kế phạm vi cấp chứng chỉ theo vai trò, mục đích và miền quản trị.
- Đánh giá vòng đời danh tính, rủi ro cấp nhầm và yêu cầu thu hồi.
- Phân biệt xác thực danh tính với quyết định phân quyền.

## 1. Danh tính trong hệ thống chứng chỉ số

Danh tính là tập hợp thuộc tính giúp phân biệt một chủ thể với các chủ thể khác trong một phạm vi xác định. Trong PKI, chứng chỉ liên kết một khóa công khai với thông tin định danh và các ràng buộc do tổ chức phát hành chứng chỉ (CA) xác nhận.

Một chứng chỉ không tự tạo ra danh tính và cũng không tự xác minh mọi thuộc tính của chủ thể. CA hoặc cơ quan đăng ký (Registration Authority – RA) phải có quy trình xác minh trước khi cấp chứng chỉ. Mức độ xác minh phụ thuộc loại chủ thể và mục đích sử dụng.

Có thể phân biệt các lớp thông tin sau:

| Lớp thông tin | Ví dụ | Vai trò |
|---|---|---|
| Chủ thể được đại diện | Người dùng, máy tính, thiết bị cảm biến, dịch vụ thanh toán | Trả lời chứng chỉ đang đại diện cho đối tượng nào. |
| Thuộc tính định danh | Mã nhân sự, tên thiết bị, tên dịch vụ, URI định danh | Giúp phân biệt chủ thể trong một miền quản trị. |
| Khóa công khai | Khóa RSA, EC hoặc thuật toán chữ ký được chấp nhận | Cho phép xác minh bằng chứng mật mã từ bên giữ khóa riêng. |
| Cơ quan phát hành | CA nội bộ, CA công cộng hoặc CA chuyên biệt | Xác nhận liên kết giữa thuộc tính và khóa theo chính sách cấp phát. |
| Mục đích sử dụng | Xác thực người dùng, thiết bị hoặc dịch vụ | Giới hạn bối cảnh mà chứng chỉ được phép dùng. |
| Trạng thái vòng đời | Đang hoạt động, tạm khóa, hết hạn, thu hồi | Cho biết liên kết danh tính-chứng chỉ còn được chấp nhận hay không. |

Điều quan trọng là danh tính phải được hiểu trong một namespace (không gian tên) cụ thể. Chuỗi `gateway-01` có thể là tên duy nhất trong một trung tâm dữ liệu nhưng không duy nhất trên toàn tổ chức. Tên dịch vụ `payments` có thể xuất hiện trong môi trường thử nghiệm và môi trường sản xuất. Nếu chứng chỉ chỉ chứa tên ngắn mà không có miền quản trị hoặc ngữ cảnh, bên xác thực có thể nhầm lẫn các chủ thể.

Vì vậy, danh tính thường cần một định danh ổn định và có phạm vi rõ ràng, chẳng hạn tên đầy đủ, URI, mã định danh tổ chức hoặc một định danh duy nhất do cơ quan quản lý cấp.

## 2. Ba nhóm danh tính chính

### 2.1. Danh tính người dùng

Danh tính người dùng đại diện cho một cá nhân hoặc một tài khoản gắn với cá nhân. Chứng chỉ có thể được dùng để xác thực người dùng khi đăng nhập, truy cập hệ thống nội bộ, ký tài liệu hoặc thực hiện một giao dịch cần xác nhận bằng mật mã.

Thuộc tính có thể liên quan:

- Mã định danh người dùng duy nhất trong tổ chức.
- Tên hiển thị hoặc tên pháp lý, nếu chính sách yêu cầu.
- Đơn vị hoặc tổ chức quản lý.
- Địa chỉ thư điện tử đã được xác minh, nếu được dùng làm định danh.
- Vai trò hoặc mục đích chứng chỉ được cấp.
- Thời hạn hiệu lực và thông tin liên hệ phục vụ vòng đời.

Tên hiển thị không phải lúc nào cũng là định danh tốt. Nhiều người có thể trùng tên; tên có thể thay đổi khi kết hôn hoặc chuyển đơn vị. Một mã người dùng duy nhất do hệ thống quản lý cấp thường phù hợp hơn để liên kết với tài khoản và nhật ký. Các thuộc tính cá nhân chỉ nên được đưa vào chứng chỉ khi cần thiết, vì chứng chỉ có thể được chia sẻ với nhiều bên và lưu giữ lâu dài.

Trước khi cấp chứng chỉ người dùng, tổ chức cần xác minh rằng người đăng ký thực sự kiểm soát tài khoản hoặc có quyền yêu cầu chứng chỉ cho danh tính đó. Quy trình có thể dựa trên xác minh trực tiếp, xác minh danh tính đã được tổ chức thực hiện, xác nhận từ người quản lý hoặc cơ chế đăng ký nhiều bước. Mức xác minh phải tương xứng với hậu quả nếu chứng chỉ bị cấp nhầm.

Chứng chỉ người dùng không tự chứng minh người đó đang trực tiếp thao tác tại thời điểm kết nối. Nó có thể chứng minh quyền sử dụng khóa riêng tương ứng. Nếu khóa được lưu trên thiết bị dùng chung, bị sao chép hoặc được một dịch vụ trung gian sử dụng, cần thêm cơ chế kiểm soát phù hợp để gắn hành động với cá nhân.

### 2.2. Danh tính thiết bị

Danh tính thiết bị đại diện cho một tài sản hoặc phần cứng được quản lý, chẳng hạn máy tính, máy chủ, điện thoại công việc, thiết bị mạng, cảm biến hoặc bộ điều khiển công nghiệp.

Thuộc tính định danh có thể gồm:

- Mã tài sản hoặc mã thiết bị do tổ chức quản lý.
- Loại thiết bị và nhóm quản trị.
- Tên thiết bị trong miền quản lý.
- Nhà sản xuất hoặc dòng sản phẩm, nếu cần.
- Mã định danh phần cứng hoặc thông tin đăng ký thiết bị.
- Trạng thái quản lý, vị trí logic hoặc môi trường được phép hoạt động.

Không phải mọi thuộc tính phần cứng đều phù hợp để làm định danh lâu dài. Địa chỉ IP, địa chỉ mạng hoặc tên máy có thể thay đổi. Số sê-ri có thể bị sao chép hoặc không được bảo vệ. Một định danh ổn định do hệ thống quản lý thiết bị cấp, được liên kết với hồ sơ tài sản và bằng chứng đăng ký đáng tin cậy, thường dễ quản trị hơn.

Quy trình cấp chứng chỉ thiết bị có thể yêu cầu thiết bị chứng minh quyền kiểm soát khóa riêng được tạo trong môi trường bảo vệ. Tổ chức có thể kết hợp thông tin đăng ký, xác minh trạng thái thiết bị, kiểm kê tài sản hoặc bằng chứng phần cứng theo chính sách. Tuy nhiên, việc một thiết bị có chứng chỉ hợp lệ không đồng nghĩa thiết bị đang ở trạng thái an toàn, đã cập nhật hoặc không bị chiếm quyền. Những trạng thái đó cần được đánh giá bằng các cơ chế quản lý và giám sát riêng.

Khi thiết bị bị mất, thanh lý, chuyển quyền sở hữu hoặc rời khỏi phạm vi quản lý, chứng chỉ cần được thu hồi hoặc ngừng chấp nhận theo quy trình. Việc chỉ đổi tên thiết bị hoặc xóa hồ sơ quản lý mà không xử lý chứng chỉ có thể để lại một thông tin xác thực vẫn được bên khác tin cậy.

### 2.3. Danh tính workload

Workload là một thành phần thực hiện công việc trong hệ thống, ví dụ dịch vụ xử lý thanh toán, bộ lập lịch, tiến trình đồng bộ, tác vụ tự động, dịch vụ nền hoặc một thành phần giao tiếp giữa các hệ thống. Danh tính workload đại diện cho chức năng hoặc phiên bản triển khai của thành phần đó, không nhất thiết đại diện cho máy chủ vật lý đang chạy nó.

Thuộc tính định danh thường phản ánh:

- Tổ chức hoặc miền quản trị sở hữu workload.
- Tên dịch vụ hoặc chức năng.
- Môi trường như phát triển, kiểm thử hoặc sản xuất.
- Namespace, nhóm dịch vụ hoặc miền triển khai.
- Vai trò giao tiếp, chẳng hạn dịch vụ gọi hoặc dịch vụ nhận.
- Phiên bản hoặc phạm vi triển khai khi cần phân biệt.

Một định danh như `service-payments` có thể chưa đủ. Hệ thống cần phân biệt dịch vụ thanh toán ở môi trường kiểm thử với dịch vụ sản xuất, hoặc phân biệt hai workload cùng tên nhưng thuộc hai nhóm quản trị khác nhau. Định danh dạng URI hoặc một namespace có cấu trúc có thể giúp thể hiện rõ phạm vi, ví dụ:

```text
urn:example:org:finance:prod:service:payments
urn:example:org:finance:test:service:payments
```

Đây là ví dụ minh họa cách tổ chức tên; tổ chức cần dùng quy tắc namespace của chính mình hoặc một chuẩn danh tính workload phù hợp.

Workload thường được tạo, mở rộng, thay thế hoặc kết thúc tự động. Vì vậy, vòng đời chứng chỉ cần hỗ trợ cấp phát tự động, thời hạn ngắn phù hợp, luân chuyển khóa và thu hồi nhanh. Chứng chỉ gắn với một máy chủ cố định có thể không phù hợp nếu workload liên tục di chuyển giữa các nút hoặc được triển khai theo cụm.

Cũng cần phân biệt danh tính workload với danh tính máy chủ chứa workload. Một máy chủ có thể chạy nhiều workload; mỗi workload có quyền và phạm vi truy cập khác nhau. Nếu mọi workload đều dùng chung chứng chỉ của máy chủ, bên xác thực không thể phân biệt thành phần nào thực hiện yêu cầu và việc thu hồi quyền của một workload có thể ảnh hưởng toàn bộ máy chủ.

## 3. So sánh ba mô hình danh tính

| Tiêu chí | Người dùng | Thiết bị | Workload |
|---|---|---|---|
| Đối tượng đại diện | Cá nhân hoặc tài khoản cá nhân | Tài sản/phần cứng được quản lý | Dịch vụ hoặc thành phần thực thi |
| Nguồn xác minh ban đầu | Hồ sơ nhân sự, tài khoản, quy trình xác minh người đăng ký | Kiểm kê tài sản, đăng ký thiết bị, bằng chứng phần cứng | Danh mục dịch vụ, hệ thống điều phối, chủ sở hữu workload |
| Tính ổn định | Có thể thay đổi khi người dùng chuyển vai trò hoặc rời tổ chức | Gắn với vòng đời tài sản, có thể thay phần cứng | Có thể thay đổi thường xuyên theo triển khai và mở rộng |
| Cách sử dụng điển hình | Đăng nhập, ký hoặc xác nhận giao dịch | Xác thực thiết bị, truy cập mạng hoặc dịch vụ | Xác thực giữa các dịch vụ và giao tiếp tự động |
| Rủi ro nổi bật | Cấp nhầm cho người khác, khóa bị sao chép, tài khoản bị chiếm quyền | Thiết bị mất, bị can thiệp, định danh phần cứng bị giả mạo | Dùng chung danh tính, cấp phát sai môi trường, khóa tồn tại sau khi workload kết thúc |
| Quản lý vòng đời | Theo thay đổi trạng thái người dùng | Theo đăng ký, kiểm kê và tình trạng tài sản | Theo triển khai, phiên bản, tác vụ và trạng thái dịch vụ |

Một hệ thống có thể cần cả ba loại danh tính trong cùng một luồng. Ví dụ, một người dùng truy cập từ một thiết bị đã đăng ký để gọi một workload nội bộ. Mỗi đối tượng có thể cần chứng chỉ riêng và được xác thực theo chính sách tương ứng. Việc chứng chỉ của người dùng hợp lệ không tự làm thiết bị trở thành thiết bị được quản lý; chứng chỉ của thiết bị cũng không tự cấp quyền cho mọi workload chạy trên đó.

## 4. Liên kết danh tính với khóa công khai

Để cấp chứng chỉ, CA phải có căn cứ để liên kết danh tính đã xác minh với khóa công khai. Quy trình tổng quát có thể gồm các bước:

1. **Đăng ký chủ thể.** Người dùng, thiết bị hoặc chủ sở hữu workload gửi yêu cầu cấp chứng chỉ theo một quy trình được phép.
2. **Xác minh danh tính.** RA hoặc cơ quan có thẩm quyền kiểm tra bằng chứng cho thấy chủ thể đúng là đối tượng được yêu cầu cấp.
3. **Tạo hoặc tiếp nhận khóa công khai.** Khóa được tạo bởi chủ thể hoặc môi trường quản lý khóa. Khóa riêng phải được bảo vệ và không được gửi cho CA.
4. **Chứng minh quyền sử dụng khóa.** Quy trình đăng ký có thể yêu cầu một bằng chứng mật mã để xác nhận bên yêu cầu có thể sử dụng khóa riêng tương ứng.
5. **Áp dụng chính sách cấp phát.** Hệ thống kiểm tra namespace, loại chủ thể, mục đích, thời hạn, thuật toán và các điều kiện khác.
6. **Phát hành chứng chỉ.** CA tạo chứng chỉ chứa khóa công khai, thuộc tính danh tính và các extension phù hợp, sau đó ký chứng chỉ.
7. **Ghi nhận và quản lý.** Hồ sơ phát hành được liên kết với chủ thể, khóa, chứng chỉ, thời hạn và trạng thái vòng đời.

Bằng chứng sở hữu khóa riêng trong quá trình đăng ký và bằng chứng sở hữu khóa trong một phiên xác thực có liên quan nhưng phục vụ những thời điểm khác nhau. Một bên có thể chứng minh quyền sử dụng khóa khi đăng ký, nhưng hệ thống vẫn cần xác thực bên đang kết nối trong mỗi phiên theo giao thức thích hợp.

CA không nên tự suy ra danh tính chỉ từ tên do người yêu cầu gửi. Nếu một người có thể tự khai `administrator` hoặc một workload tự khai tên dịch vụ nhạy cảm mà không có kiểm tra quyền đăng ký, CA có thể cấp chứng chỉ cho sai đối tượng. Việc cấp phát phải dựa trên quyền được xác minh trong namespace tương ứng.

## 5. Biểu diễn danh tính trong chứng chỉ X.509

X.509 cung cấp nhiều trường và extension để biểu diễn thông tin chủ thể. Việc chọn trường phụ thuộc loại danh tính, profile chứng chỉ và chính sách của bên xác thực.

### Subject Distinguished Name

Trường Subject chứa tên phân biệt (Distinguished Name – DN), có thể gồm các thuộc tính như Common Name (CN), Organization (O), Organizational Unit (OU), Country (C) và các thành phần khác. DN có thể hữu ích trong môi trường PKI nội bộ có quy tắc đặt tên rõ ràng.

Tuy nhiên, CN không nên được xem là nguồn định danh duy nhất cho mọi mục đích. Tên có thể trùng, thay đổi hoặc được diễn giải khác nhau giữa các hệ thống. Với xác thực tên máy chủ, quy tắc hiện đại dựa vào Subject Alternative Name (SAN) thay vì chỉ dựa vào CN.

### Subject Alternative Name

SAN có thể chứa nhiều loại GeneralName, ví dụ:

- `dNSName`: tên DNS.
- `iPAddress`: địa chỉ IP.
- `uniformResourceIdentifier`: URI.
- `rfc822Name`: địa chỉ thư điện tử.
- `directoryName`: tên phân biệt.
- `otherName`: định danh theo kiểu được định nghĩa riêng.

Với người dùng, SAN có thể mang địa chỉ thư điện tử hoặc định danh phù hợp với profile. Với thiết bị và workload, DNS name, URI hoặc otherName có thể phù hợp hơn, miễn là có quy tắc namespace và xác minh rõ ràng. Không nên dùng địa chỉ thư điện tử làm định danh duy nhất nếu địa chỉ có thể được tái cấp cho người khác hoặc thay đổi theo thời gian.

### Các extension giới hạn mục đích

Key Usage và Extended Key Usage giúp giới hạn cách sử dụng chứng chỉ. Basic Constraints xác định chứng chỉ có thể đại diện cho CA hay không. Certificate Policies có thể biểu diễn các chính sách cấp phát. Name Constraints giới hạn namespace mà CA cấp dưới được phép chứng nhận.

Các extension này không tự xác minh danh tính ban đầu. Chúng mô tả ràng buộc và mục đích mà bên xác thực cần áp dụng sau khi chứng chỉ được phát hành. CA phải thiết lập chúng theo profile phù hợp với loại chủ thể.

Ví dụ về ánh xạ định danh:

| Loại chủ thể | Thuộc tính có thể được biểu diễn | Điều cần xác minh |
|---|---|---|
| Người dùng | Mã định danh ổn định, email đã xác minh hoặc DN theo chính sách | Chủ thể đăng ký có quyền kiểm soát tài khoản và yêu cầu chứng chỉ không? |
| Thiết bị | Mã tài sản, tên DNS hoặc định danh thiết bị trong URI | Thiết bị có nằm trong danh mục quản lý và có bằng chứng đăng ký phù hợp không? |
| Workload | URI định danh dịch vụ, namespace và môi trường | Workload có được triển khai bởi miền quản trị có quyền cấp danh tính đó không? |

Chỉ đưa những thuộc tính cần thiết vào chứng chỉ. Chứng chỉ có thể được gửi tới nhiều bên và lưu trong log hoặc hệ thống kiểm toán. Việc chứa quá nhiều thông tin cá nhân, mã nội bộ hoặc dữ liệu có thể liên kết chủ thể trên nhiều hệ thống làm tăng rủi ro riêng tư.

## 6. Namespace, tính duy nhất và quyền đăng ký

Namespace xác định phạm vi mà trong đó một định danh có ý nghĩa và phải duy nhất. Tổ chức có thể phân chia namespace theo đơn vị, môi trường, loại chủ thể hoặc miền quản trị.

Một thiết kế namespace nên trả lời:

- Ai có quyền tạo định danh?
- Định danh nào phải duy nhất và trong phạm vi nào?
- Định danh có được tái sử dụng sau khi chủ thể bị xóa không?
- Tên có thay đổi khi chủ thể đổi đơn vị hoặc môi trường không?
- Làm thế nào phân biệt môi trường thử nghiệm và sản xuất?
- Một CA có được cấp chứng chỉ cho mọi namespace hay chỉ một phần?

Tính duy nhất cần được kiểm soát ở thời điểm cấp phát và trong suốt vòng đời. Nếu một mã định danh của nhân viên đã nghỉ việc được cấp lại cho người mới, chứng chỉ cũ còn hiệu lực có thể gây nhầm lẫn hoặc cho phép bên cũ tiếp tục được nhận diện như người mới. Với định danh workload, việc tái sử dụng tên dịch vụ mà không quản lý phiên bản và chủ sở hữu có thể tạo cơ hội cho workload cũ hoặc không được phép tiếp tục dùng danh tính.

Quyền đăng ký cũng quan trọng như tính duy nhất. Một người dùng không được tự yêu cầu chứng chỉ cho tài khoản quản trị khác; một thiết bị không được tự khai mình thuộc nhóm tài sản đặc quyền; một workload thử nghiệm không được đăng ký danh tính sản xuất. Quy trình cấp phát phải xác minh người hoặc thành phần yêu cầu có quyền tạo định danh trong namespace tương ứng.

## 7. Vòng đời danh tính và chứng chỉ

Danh tính không đứng yên. Người dùng có thể gia nhập, chuyển đơn vị hoặc rời tổ chức; thiết bị có thể được sửa chữa, chuyển giao hoặc thanh lý; workload có thể được triển khai, mở rộng, thay thế hoặc kết thúc. Chứng chỉ cần theo kịp những thay đổi đó.

```text
Đăng ký chủ thể
      |
      v
Xác minh danh tính và quyền đăng ký
      |
      v
Liên kết khóa công khai với danh tính
      |
      v
Phát hành chứng chỉ
      |
      v
Sử dụng và giám sát
      |
      +------> Gia hạn / luân chuyển khóa
      |
      +------> Tạm khóa khi cần điều tra
      |
      +------> Thu hồi khi không còn được tin cậy
      |
      v
Kết thúc vòng đời / lưu hồ sơ kiểm toán
```

### Cấp phát

Chỉ cấp chứng chỉ sau khi xác minh danh tính, quyền đăng ký và bằng chứng kiểm soát khóa theo chính sách. Hồ sơ cần ghi nhận chủ thể, CA, mục đích, thời hạn, khóa công khai hoặc fingerprint, người phê duyệt và thời điểm phát hành.

### Gia hạn và luân chuyển khóa

Gia hạn không nên chỉ kéo dài thời hạn của chứng chỉ cũ một cách tự động. Cần đánh giá lại trạng thái chủ thể, mục đích và chính sách. Luân chuyển khóa giúp giới hạn tác động khi khóa có nguy cơ bị lộ hoặc khi thuật toán cần được thay đổi. Với workload có vòng đời ngắn, tự động cấp chứng chỉ mới và thu hồi danh tính cũ có thể phù hợp hơn gia hạn thủ công.

### Tạm khóa và thu hồi

Khi người dùng rời tổ chức, thiết bị bị mất, workload kết thúc hoặc khóa riêng bị nghi ngờ lộ, tổ chức cần ngừng chấp nhận chứng chỉ liên quan. Tùy hệ thống, có thể tạm khóa quyền đăng ký, thu hồi chứng chỉ, cập nhật trạng thái trong hệ thống danh tính hoặc thực hiện nhiều biện pháp đồng thời.

Thu hồi chứng chỉ là việc thay đổi trạng thái tin cậy của chứng chỉ. Nó không xóa bản sao chứng chỉ đã được phân phối và cũng không tự xóa khóa riêng khỏi thiết bị. Nếu khóa bị lộ, cần xử lý khóa, cấp khóa mới và điều tra việc sử dụng trước đó.

### Lưu hồ sơ và kiểm toán

Hồ sơ cấp phát và thu hồi giúp truy vết ai đã yêu cầu, ai phê duyệt, chứng chỉ được cấp cho danh tính nào và vì sao trạng thái thay đổi. Log cần tránh chứa khóa riêng, bí mật xác thực hoặc dữ liệu cá nhân vượt quá mục đích kiểm toán. Thời hạn lưu trữ phải phù hợp chính sách và nghĩa vụ liên quan.

## 8. Từ danh tính đã xác thực đến phân quyền

Xác thực bằng chứng chỉ và phân quyền là hai quyết định riêng biệt.

- Xác thực xác minh chứng chỉ, chuỗi tin cậy, danh tính, mục đích sử dụng và bằng chứng sở hữu khóa theo giao thức.
- Phân quyền đánh giá chủ thể đã xác thực có được phép thực hiện hành động cụ thể trên tài nguyên cụ thể hay không.

Ví dụ, hai workload có thể đều có chứng chỉ hợp lệ do cùng một CA phát hành. Một workload chỉ được phép đọc dữ liệu; workload còn lại được phép gửi giao dịch. Việc cùng được CA xác thực không làm hai workload có quyền giống nhau.

Một chính sách truy cập có thể xét các thuộc tính như:

- Định danh chủ thể đã xác thực.
- Loại chủ thể: người dùng, thiết bị hay workload.
- Vai trò, nhóm hoặc quyền được cấp từ hệ thống quản trị.
- Môi trường và phạm vi tài nguyên.
- Trạng thái thiết bị hoặc workload.
- Mục đích và ngữ cảnh của yêu cầu.
- Thời điểm, mức rủi ro hoặc yêu cầu phê duyệt bổ sung.

Không nên nhúng mọi quyền truy cập vào chứng chỉ nếu quyền thay đổi thường xuyên hoặc phụ thuộc vào ngữ cảnh. Chứng chỉ thường phù hợp để mang định danh và ràng buộc tương đối ổn định; quyền có thể được quản lý trong hệ thống chính sách riêng và được đánh giá tại thời điểm truy cập.

## 9. Các tình huống cấp sai danh tính

### Người dùng nhận chứng chỉ của người khác

Một yêu cầu được gửi từ tài khoản đã bị chiếm quyền hoặc quy trình xác minh không kiểm tra người đăng ký. Chứng chỉ được cấp đúng về mặt cấu trúc nhưng liên kết khóa với sai cá nhân. Hậu quả là nhật ký và quyết định truy cập có thể gán hành động cho nhầm người.

Biện pháp: xác minh người yêu cầu qua nguồn danh tính đáng tin cậy, kiểm soát phê duyệt cho chứng chỉ nhạy cảm, ghi nhận người phê duyệt và thu hồi ngay khi phát hiện cấp sai.

### Thiết bị cũ tiếp tục được tin cậy

Thiết bị đã thanh lý nhưng chứng chỉ chưa hết hạn và chưa bị thu hồi. Bản sao khóa riêng hoặc thiết bị cũ vẫn có thể tạo bằng chứng xác thực.

Biện pháp: liên kết chứng chỉ với hồ sơ tài sản, tự động hóa sự kiện thu hồi khi thiết bị rời phạm vi quản lý, và kiểm tra trạng thái chứng chỉ trong các điểm xác thực.

### Workload dùng chung danh tính

Nhiều workload độc lập dùng chung một chứng chỉ hoặc khóa. Khi một workload bị xâm phạm, không thể thu hồi quyền riêng cho nó mà không ảnh hưởng các workload còn lại; nhật ký cũng khó xác định thành phần nào đã thực hiện yêu cầu.

Biện pháp: cấp danh tính riêng theo workload hoặc theo phạm vi triển khai cần thiết, giới hạn quyền đăng ký và sử dụng khóa, luân chuyển theo vòng đời triển khai.

### Tái sử dụng định danh

Một mã nhân viên hoặc tên dịch vụ cũ được cấp lại cho chủ thể mới trong khi chứng chỉ cũ vẫn còn hiệu lực. Hai chủ thể có thể cùng xuất hiện dưới một định danh trong thời gian chuyển tiếp.

Biện pháp: không tái sử dụng định danh nhạy cảm nếu không có quy trình chuyển giao rõ ràng; nếu bắt buộc tái sử dụng, cần đảm bảo chứng chỉ cũ đã hết hiệu lực hoặc bị thu hồi và mọi bên xác thực đã cập nhật trạng thái.

## 10. Kiểm thử mô hình danh tính và chính sách cấp phát

Kiểm thử nên bao phủ cả việc cấp chứng chỉ, xác thực và thay đổi vòng đời. Một chứng chỉ có chữ ký CA hợp lệ không đủ để chứng minh quy trình cấp phát đã xác minh đúng chủ thể.

| Ca kiểm thử | Tình huống | Kết quả mong đợi |
|---|---|---|
| Người dùng hợp lệ | Tài khoản được xác minh và người đăng ký có quyền yêu cầu | Cấp chứng chỉ đúng định danh và mục đích |
| Người dùng không có quyền | Người đăng ký yêu cầu chứng chỉ cho tài khoản khác | Từ chối |
| Định danh trùng | Hai yêu cầu dùng cùng định danh trong một namespace | Từ chối hoặc yêu cầu quy trình xử lý trùng có kiểm soát |
| Thiết bị đã đăng ký | Thiết bị có hồ sơ và bằng chứng đăng ký phù hợp | Cấp chứng chỉ theo profile thiết bị |
| Thiết bị ngoài quản lý | Thiết bị không có trong danh mục hoặc không đạt điều kiện | Từ chối |
| Workload đúng namespace | Workload được chủ sở hữu có quyền đăng ký | Cấp danh tính trong đúng môi trường |
| Workload sai môi trường | Workload thử nghiệm yêu cầu danh tính sản xuất | Từ chối |
| Sai khóa | Bằng chứng sở hữu khóa không khớp khóa công khai yêu cầu cấp | Từ chối |
| Sai mục đích | Chứng chỉ không có Key Usage/EKU phù hợp | Không chấp nhận cho vai trò đó |
| Tái sử dụng tên | Chủ thể mới yêu cầu định danh đã gắn với chứng chỉ còn hiệu lực | Từ chối hoặc xử lý theo quy trình chuyển giao được kiểm soát |
| Người dùng rời tổ chức | Tài khoản chuyển sang trạng thái không còn được phép | Thu hồi hoặc ngừng chấp nhận chứng chỉ theo chính sách |
| Thiết bị bị mất | Hồ sơ thiết bị chuyển sang trạng thái mất hoặc bị xâm phạm | Thu hồi chứng chỉ và xử lý khóa liên quan |
| Workload kết thúc | Triển khai hoặc tác vụ đã bị hủy | Thu hồi hoặc hết hiệu lực danh tính workload |
| Thu hồi không khả dụng | Điểm kiểm tra trạng thái chứng chỉ tạm thời không truy cập được | Áp dụng đúng chính sách dự phòng đã xác định |
| Xác thực thành công nhưng thiếu quyền | Danh tính hợp lệ yêu cầu hành động ngoài phạm vi | Từ chối hành động |

Ngoài các ca kiểm thử trên, cần đánh giá:

- Mỗi loại chủ thể có namespace và quy tắc đặt tên rõ ràng.
- Quyền đăng ký được giới hạn theo vai trò và miền quản trị.
- Thuộc tính trong chứng chỉ đủ để nhận diện nhưng không chứa dữ liệu cá nhân không cần thiết.
- Chứng chỉ được cấp đúng thời hạn và mục đích.
- Khóa riêng được bảo vệ, không bị ghi vào hồ sơ hoặc log.
- Sự kiện thay đổi danh tính được truyền tới hệ thống cấp phát và các điểm xác thực.
- Việc thu hồi và luân chuyển khóa được kiểm tra từ đầu đến cuối.
- Nhật ký có thể truy vết việc cấp, sử dụng và thu hồi mà không làm lộ bí mật.

## 11. Checklist thiết kế mô hình danh tính

Trước khi xây dựng chính sách cấp chứng chỉ, hãy trả lời:

1. Chứng chỉ đại diện cho người dùng, thiết bị hay workload?
2. Nguồn dữ liệu nào được xem là có thẩm quyền đối với danh tính đó?
3. Ai được phép đăng ký hoặc yêu cầu chứng chỉ?
4. Bằng chứng nào xác minh chủ thể và quyền sử dụng khóa?
5. Định danh có duy nhất trong namespace nào?
6. Thuộc tính nào cần có trong Subject hoặc SAN, và thuộc tính nào nên giữ trong hệ thống quản lý riêng?
7. Key Usage, EKU và Certificate Policies nào phù hợp với mục đích?
8. Thời hạn chứng chỉ nên gắn với vòng đời chủ thể như thế nào?
9. Sự kiện nào kích hoạt tạm khóa, thu hồi hoặc luân chuyển khóa?
10. Các bên xác thực cập nhật trạng thái thu hồi bằng cách nào?
11. Quyền truy cập được quyết định ở đâu sau khi danh tính được xác thực?
12. Có kiểm thử cấp sai, định danh trùng, tái sử dụng tên và chủ thể hết vòng đời không?

## Kết luận

Mô hình danh tính xác định chứng chỉ đại diện cho ai hoặc thành phần nào, thuộc namespace nào và được cấp theo bằng chứng nào. Người dùng, thiết bị và workload có đặc điểm, nguồn xác minh và vòng đời khác nhau; không nên gộp chúng thành một danh tính chung nếu cần phân biệt trách nhiệm và quyền truy cập.

CA chỉ nên liên kết khóa công khai với danh tính sau khi xác minh quyền đăng ký và áp dụng đúng profile chứng chỉ. Subject, SAN và các extension cần thể hiện định danh, mục đích và ràng buộc phù hợp. Khi chủ thể thay đổi trạng thái, chứng chỉ và khóa phải được gia hạn, luân chuyển hoặc thu hồi theo vòng đời. Cuối cùng, xác thực chứng minh danh tính theo chính sách tin cậy; phân quyền vẫn phải quyết định riêng những hành động mà chủ thể được phép thực hiện.
