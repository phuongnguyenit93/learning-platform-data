# Đăng ký, xác thực và thay chứng chỉ cho thiết bị IoT

## Mục tiêu

Thiết bị Internet of Things (IoT) thường hoạt động trong thời gian dài, được triển khai ở nhiều địa điểm và có thể kết nối qua mạng không ổn định. Một thiết bị có thể được sản xuất bởi một đơn vị, đăng ký bởi một đơn vị khác, vận hành trong một tenant và được quản lý từ xa bởi nhiều hệ thống. Vì vậy, hệ thống cần một cách đáng tin cậy để xác định từng thiết bị, xác minh thiết bị khi kết nối và thay chứng chỉ khi khóa hoặc trạng thái tin cậy thay đổi.

Chứng chỉ số giúp thiết bị chứng minh danh tính bằng khóa mật mã. Tuy nhiên, chứng chỉ chỉ có giá trị khi quá trình đăng ký đã xác minh quyền nhận danh tính, khóa riêng được bảo vệ, bên xác thực kiểm tra đúng chuỗi tin cậy và trạng thái chứng chỉ, đồng thời vòng đời được quản lý đến khi thiết bị ngừng hoạt động.

Bài học thuộc phạm vi SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION: hiểu xác thực bằng chứng chỉ số và các yếu tố liên quan. Nội dung trình bày nguyên tắc PKI và bảo mật thiết bị nói chung, không phụ thuộc ngôn ngữ lập trình hoặc nền tảng triển khai. Sau bài học, bạn có thể:

- Phân biệt đăng ký thiết bị, xác thực thiết bị và cấp phát chứng chỉ.
- Thiết kế danh tính thiết bị duy nhất và gắn nó với hồ sơ quản lý có thẩm quyền.
- Giải thích vai trò của thông tin xác thực ban đầu, CSR và bằng chứng sở hữu khóa.
- Xây dựng quy trình đăng ký thiết bị có xác minh danh tính và quyền cấp phát.
- Mô tả cách thiết bị dùng chứng chỉ để xác thực với dịch vụ.
- Lập kế hoạch gia hạn, thay khóa, thay chứng chỉ và thu hồi.
- Xử lý thiết bị ngoại tuyến, bị mất, chuyển chủ sở hữu hoặc ngừng hoạt động.
- Kiểm soát rủi ro trong sản xuất, vận chuyển, triển khai và vận hành đội thiết bị.

## 1. Vì sao thiết bị IoT cần danh tính bằng chứng chỉ?

Một hệ thống IoT có thể gồm cảm biến, bộ điều khiển, thiết bị đo, gateway, thiết bị công nghiệp hoặc thiết bị gia dụng kết nối với dịch vụ quản lý. Nếu mọi thiết bị dùng chung một mật khẩu hoặc một khóa bí mật, việc lộ thông tin xác thực của một thiết bị có thể ảnh hưởng đến toàn bộ đội thiết bị.

Danh tính bằng chứng chỉ cho phép cấp một cặp khóa riêng biệt cho từng thiết bị. Thiết bị chứng minh khả năng sử dụng khóa riêng tương ứng với khóa công khai trong chứng chỉ. Bên xác thực kiểm tra chứng chỉ, chuỗi CA, mục đích sử dụng, thời hạn, trạng thái thu hồi và danh tính theo chính sách.

Các lợi ích chính:

- **Định danh riêng:** mỗi thiết bị có một danh tính được quản trị, không phải chia sẻ một tài khoản chung.
- **Xác thực hai chiều:** thiết bị có thể xác minh máy chủ, còn máy chủ có thể xác minh thiết bị khi dùng mutual TLS (mTLS).
- **Phân quyền theo thiết bị:** hệ thống có thể gắn quyền với từng thiết bị, nhóm thiết bị, tenant hoặc vai trò.
- **Thay khóa có kiểm soát:** chứng chỉ mới có thể được cấp mà không phải thay đổi danh tính logic của thiết bị.
- **Thu hồi có mục tiêu:** một chứng chỉ hoặc thiết bị bị xâm phạm có thể bị vô hiệu hóa theo chính sách mà không cần thay thông tin xác thực của toàn bộ đội.

Chứng chỉ không tự động bảo đảm thiết bị an toàn. Nó chứng minh một khóa được sử dụng trong một ngữ cảnh tin cậy và gắn với thông tin định danh do CA phát hành. Nó không chứng minh firmware không có lỗ hổng, cảm biến đang hoạt động đúng hoặc thiết bị không bị điều khiển sau khi xác thực.

## 2. Phân biệt đăng ký, xác thực và quản lý vòng đời

Ba hoạt động thường được gọi chung là quản lý chứng chỉ nhưng giải quyết các câu hỏi khác nhau.

| Hoạt động | Câu hỏi cần trả lời | Kết quả |
|---|---|---|
| Đăng ký (registration/enrollment) | Thiết bị này là gì, ai có quyền đăng ký và nó được phép nhận danh tính nào? | Hồ sơ thiết bị và yêu cầu cấp chứng chỉ đã được phê duyệt |
| Xác thực (authentication) | Bên đang kết nối có chứng minh được quyền sử dụng khóa của danh tính đã cấp không? | Danh tính thiết bị được xác minh trong phiên |
| Quản lý vòng đời (lifecycle management) | Chứng chỉ còn phù hợp không, khi nào phải gia hạn, thay khóa, thu hồi hoặc ngừng sử dụng? | Chứng chỉ và trạng thái thiết bị được duy trì hoặc kết thúc có kiểm soát |

### Đăng ký không đồng nghĩa với xác thực

Đăng ký diễn ra trước khi thiết bị được chấp nhận như một chủ thể có danh tính trong hệ thống. Quá trình này xác minh nguồn gốc hoặc quyền đăng ký thiết bị, tạo hoặc liên kết hồ sơ thiết bị, xác định profile chứng chỉ và cấp chứng chỉ.

Sau khi đăng ký, mỗi lần thiết bị kết nối vẫn cần xác thực. Một thiết bị đã từng được đăng ký không được mặc định là luôn đáng tin: chứng chỉ có thể hết hạn, bị thu hồi, khóa riêng có thể bị sao chép hoặc thiết bị có thể đã bị chuyển quyền sở hữu.

### Xác thực không đồng nghĩa với ủy quyền

Xác thực xác định thiết bị nào đang kết nối. Ủy quyền quyết định thiết bị đó được phép làm gì.

Ví dụ, một cảm biến nhiệt độ được xác thực thành công có thể chỉ được gửi dữ liệu đo của chính nó. Nó không nên tự động có quyền thay đổi cấu hình gateway, đọc dữ liệu của thiết bị khác hoặc đăng ký thiết bị mới.

### Quản lý vòng đời bắt đầu từ trước ngày hết hạn

Chờ đến khi chứng chỉ hết hạn mới bắt đầu gia hạn có thể làm thiết bị mất kết nối, đặc biệt khi thiết bị ngoại tuyến hoặc cần quy trình triển khai chậm. Lịch gia hạn cần xét thời hạn chứng chỉ, chu kỳ kết nối, độ trễ mạng, khả năng lưu trữ và thời gian xử lý sự cố.

## 3. Danh tính thiết bị và hồ sơ quản lý

Mỗi thiết bị cần một định danh duy nhất trong phạm vi quản trị được xác định. Định danh này thường được gọi là Device ID hoặc Device Identity. Nó cần được liên kết với hồ sơ tài sản hoặc hồ sơ đăng ký có thẩm quyền.

Hồ sơ có thể gồm:

- Định danh thiết bị ổn định.
- Nhà sản xuất và model.
- Số sê-ri hoặc mã tài sản đã được xác minh.
- Tenant, khách hàng hoặc tổ chức sở hữu.
- Loại thiết bị và vai trò vận hành.
- Trạng thái vòng đời: dự kiến, đã đăng ký, đang hoạt động, tạm ngưng, bị thu hồi hoặc đã ngừng.
- Trust domain và profile chứng chỉ được phép.
- Tham chiếu đến chứng chỉ đang hoạt động và lịch sử chứng chỉ.
- Vị trí hoặc nhóm triển khai nếu thông tin này cần thiết cho quản lý.

### Chọn định danh phù hợp

Một định danh thiết bị nên:

- Được cấp bởi cơ quan quản lý có thẩm quyền.
- Duy nhất trong namespace hoặc tenant được xác định.
- Không thay đổi khi thiết bị đổi địa chỉ IP, gateway hoặc mạng.
- Không phụ thuộc vào tên hiển thị có thể sửa tùy ý.
- Không được tái sử dụng cho thiết bị khác sau khi thiết bị cũ ngừng hoạt động.
- Có thể đối chiếu với hồ sơ sản xuất hoặc đăng ký.

Số sê-ri có thể hữu ích nhưng không phải lúc nào cũng đủ. Nó có thể bị sao chép, trùng giữa nhà sản xuất hoặc không có namespace toàn cục. Nếu dùng serial, cần kết hợp nhà sản xuất hoặc namespace đã được xác minh.

Một URI SAN có thể mang định danh thiết bị trong namespace được quản trị. Ví dụ minh họa:

~~~text
urn:example:iot:tenant-17:device:8f31a2
~~~

Chuỗi này chỉ có ý nghĩa nếu tổ chức quy định ai có quyền cấp namespace, cách xác minh thiết bị và cách ngăn một thiết bị khác nhận cùng giá trị.

### Không lấy địa chỉ mạng làm danh tính lâu dài

Địa chỉ IP và hostname thường phục vụ định tuyến hoặc khám phá dịch vụ. Chúng có thể thay đổi khi thiết bị chuyển mạng, đổi gateway hoặc được cấp phát lại. Danh tính thiết bị nên ổn định qua những thay đổi hạ tầng không làm thay đổi chủ thể.

Cũng không nên xem tên model hoặc mã dòng sản phẩm là định danh duy nhất. Hàng nghìn thiết bị có thể cùng model.

## 4. Tạo niềm tin ban đầu trước khi cấp chứng chỉ

Một thiết bị mới cần chứng minh rằng nó có quyền tham gia hệ thống trước khi nhận chứng chỉ vận hành. Đây là bài toán bootstrap trust (thiết lập niềm tin ban đầu).

Các phương án thường gặp gồm:

- Thông tin xác thực ban đầu được cài đặt riêng cho từng thiết bị trong quá trình sản xuất.
- Chứng chỉ bootstrap được cấp bởi nhà sản xuất hoặc tổ chức triển khai.
- Khóa hoặc chứng thư gốc được lưu trong phần cứng bảo mật của thiết bị.
- Quy trình đăng ký có phê duyệt của người quản trị hoặc đơn vị sở hữu.
- Cơ chế xác minh chuỗi cung ứng và quyền sở hữu thiết bị trước khi kích hoạt.

Không có một phương án phù hợp cho mọi thiết bị. Mức bảo đảm cần thiết phụ thuộc giá trị tài sản, khả năng bị truy cập vật lý, thời gian sử dụng và hậu quả nếu thiết bị giả mạo được đăng ký.

### Thông tin xác thực bootstrap phải riêng cho từng thiết bị

Một mật khẩu hoặc khóa bootstrap dùng chung cho cả lô hàng tạo ra rủi ro lớn. Nếu một thiết bị bị tháo lấy bí mật, kẻ tấn công có thể thử đăng ký các thiết bị giả khác.

Nên ưu tiên:

- Bí mật hoặc khóa riêng biệt theo từng thiết bị.
- Quyền sử dụng có phạm vi và thời hạn.
- Khả năng thu hồi một thông tin xác thực mà không ảnh hưởng toàn bộ lô.
- Giới hạn số lần đăng ký và phát hiện yêu cầu bất thường.
- Gắn thông tin xác thực bootstrap với Device ID đã được xác minh.
- Không dùng thông tin bootstrap làm thông tin xác thực vận hành lâu dài nếu có thể cấp danh tính riêng sau onboarding.

Nếu dùng một chứng chỉ bootstrap, cần phân biệt rõ CA hoặc trust anchor của bootstrap với CA phát hành chứng chỉ vận hành. Thiết bị không nên được quyền tự chọn trust domain hoặc profile chỉ bằng dữ liệu do chính nó gửi.

### Xác minh nguồn gốc và quyền sở hữu

Trong chuỗi cung ứng, thiết bị có thể được sản xuất, vận chuyển, bán, giao cho khách hàng và triển khai bởi nhiều đơn vị. Cần xác định bên nào được phép đăng ký thiết bị vào tenant nào.

Một hồ sơ xuất xưởng hoặc bằng chứng nhà sản xuất có thể giúp xác minh thiết bị chính hãng. Tuy nhiên, bằng chứng nguồn gốc không tự chứng minh khách hàng hiện tại có quyền sở hữu hoặc vận hành thiết bị. Quy trình cần liên kết danh tính sản xuất với đơn vị nhận thiết bị và tenant được phê duyệt.

## 5. Tạo khóa và bảo vệ khóa riêng trên thiết bị

Khóa riêng là yếu tố cốt lõi của danh tính bằng chứng chỉ. Nếu khóa riêng bị sao chép, một bên khác có thể giả mạo thiết bị trong những hệ thống tin cậy chứng chỉ đó.

### Ưu tiên tạo khóa tại thiết bị

Khi khả năng phần cứng và profile cho phép, thiết bị nên tự tạo cặp khóa trong môi trường được bảo vệ. Khóa riêng không cần rời khỏi thiết bị; thiết bị chỉ gửi khóa công khai trong CSR.

Lợi ích:

- Giảm số nơi khóa riêng tồn tại.
- Tránh truyền khóa riêng qua nhà máy, hệ thống cấp phát hoặc mạng.
- Hạn chế việc một bản sao firmware hoặc image chứa cùng khóa của nhiều thiết bị.
- Cho phép dùng phần cứng bảo mật để kiểm soát thao tác ký.

Nếu quy trình sản xuất bắt buộc tạo khóa trước, mỗi thiết bị phải nhận khóa riêng biệt qua kênh được kiểm soát, có kiểm kê và bằng chứng bàn giao. Không nhúng cùng một khóa riêng vào firmware hoặc cấu hình mặc định của cả dòng sản phẩm.

### Bảo vệ khóa trong thiết bị

Các cơ chế có thể gồm secure element, Trusted Platform Module (TPM), phần cứng bảo mật tích hợp hoặc kho khóa được bảo vệ bởi hệ điều hành. Cơ chế cụ thể phụ thuộc năng lực thiết bị.

Cần đánh giá:

- Khóa có thể xuất ra dạng thô không?
- Ai hoặc tiến trình nào được phép yêu cầu ký?
- Có thể khóa thao tác sử dụng theo trạng thái thiết bị không?
- Dữ liệu khóa có được bảo vệ khi thiết bị tắt nguồn không?
- Có cơ chế chống đọc hoặc sao chép vật lý phù hợp không?
- Firmware cập nhật có thể thay đổi quyền sử dụng khóa không?
- Quy trình khôi phục có tạo ra bản sao khóa ngoài kiểm soát không?

Phần cứng bảo mật làm giảm nguy cơ trích xuất khóa, nhưng không tự ngăn một firmware bị chiếm quyền yêu cầu thiết bị ký dữ liệu tùy ý. Cần kiểm soát cả quyền sử dụng khóa và trạng thái phần mềm được phép vận hành.

### Chọn thuật toán và kích thước khóa

Profile chứng chỉ cần quy định thuật toán phù hợp với khả năng thiết bị, mức bảo đảm và yêu cầu tương thích. Một thiết bị IoT hạn chế tài nguyên có thể không hỗ trợ mọi thuật toán hoặc kích thước khóa.

Không nên tự chọn thuật toán yếu chỉ vì thiết bị cũ. Nếu thiết bị không đáp ứng yêu cầu tối thiểu, cần đánh giá thay thế, gateway phù hợp hoặc giới hạn phạm vi sử dụng. Profile phải có kế hoạch chuyển đổi thuật toán trước khi thuật toán hiện tại bị loại bỏ.

## 6. CSR và bằng chứng sở hữu khóa

Sau khi tạo cặp khóa, thiết bị có thể tạo Certificate Signing Request (CSR) để yêu cầu CA cấp chứng chỉ. CSR thường chứa khóa công khai, thông tin yêu cầu và chữ ký tạo bằng khóa riêng tương ứng.

CSR giúp chứng minh người tạo có thể sử dụng khóa riêng tại thời điểm tạo yêu cầu. Chữ ký này thường được gọi là Proof of Possession (PoP).

CSR không tự chứng minh:

- Thiết bị là chính hãng.
- Người gửi có quyền đăng ký Device ID.
- Thiết bị thuộc tenant yêu cầu.
- Các SAN được đề nghị là chính xác.
- Thiết bị đã được phê duyệt triển khai.

Các điều kiện đó cần được xác minh riêng trong quy trình đăng ký.

### Không tin SAN chỉ vì nó nằm trong CSR

Một thiết bị có thể đề nghị bất kỳ SAN nào mà định dạng CSR cho phép. CA hoặc Registration Authority phải kiểm tra quyền yêu cầu từng định danh trước khi phát hành.

Ví dụ, một thiết bị có thể gửi CSR yêu cầu URI SAN của thiết bị khác. Chữ ký CSR hợp lệ chỉ cho thấy người gửi kiểm soát khóa trong CSR; nó không chứng minh quyền sở hữu URI đó.

Quy trình cấp phát cần lấy danh tính đã được phê duyệt từ registry hoặc hệ thống quản lý thiết bị, rồi tạo hoặc xác nhận nội dung chứng chỉ theo profile. Không nên sao chép toàn bộ SAN từ CSR sang chứng chỉ mà không có kiểm tra chính sách.

### Các kiểm tra CSR cơ bản

- CSR có thể được phân tích đúng cấu trúc không?
- Chữ ký CSR có hợp lệ không?
- Thuật toán và khóa công khai có được profile cho phép không?
- Khóa có đáp ứng kích thước và tham số tối thiểu không?
- Chủ thể có quyền yêu cầu Device ID và SAN tương ứng không?
- Yêu cầu có gắn với đúng giao dịch đăng ký và thông tin xác thực bootstrap không?
- Có dấu hiệu phát lại hoặc gửi lại một yêu cầu cũ không?

Nếu thiết bị không hỗ trợ ký CSR theo cơ chế thông thường, cần dùng một phương thức PoP khác đã được thiết kế và phê duyệt. Không được bỏ qua bằng chứng sở hữu khóa chỉ vì thiết bị hạn chế tài nguyên.

## 7. Quy trình đăng ký và cấp chứng chỉ ban đầu

Một quy trình onboarding tham khảo:

~~~mermaid
sequenceDiagram
    participant D as Thiết bị IoT
    participant R as Dịch vụ đăng ký
    participant A as RA/CA
    participant I as Registry thiết bị

    D->>R: Kết nối bằng thông tin bootstrap
    R->>I: Tra cứu Device ID và trạng thái
    I-->>R: Hồ sơ và quyền đăng ký
    R->>D: Yêu cầu tạo khóa và CSR
    D->>D: Tạo khóa riêng và khóa công khai
    D->>R: Gửi CSR và bằng chứng bootstrap
    R->>A: Gửi yêu cầu đã xác minh
    A->>A: Kiểm tra PoP, profile và quyền cấp
    A-->>R: Chứng chỉ thiết bị
    R->>I: Ghi nhận serial, fingerprint và trạng thái
    R-->>D: Chứng chỉ và chuỗi cần thiết
    D->>D: Lưu chứng chỉ, khóa và cấu hình tin cậy
    D->>R: Xác thực lại bằng chứng chỉ vận hành
~~~

### Bước 1: Thiết bị kết nối tới dịch vụ đăng ký

Thiết bị xác minh dịch vụ đăng ký theo trust anchor bootstrap được cấu hình. Nếu thiết bị không xác minh máy chủ, nó có thể gửi CSR hoặc thông tin bootstrap cho một bên giả mạo.

Dịch vụ đăng ký xác minh thông tin bootstrap của thiết bị, kiểm tra trạng thái và giới hạn yêu cầu theo hồ sơ thiết bị.

### Bước 2: Xác minh Device ID và quyền đăng ký

Dịch vụ tra cứu registry để xác định thiết bị có tồn tại, được phân bổ cho tenant đúng và đang ở trạng thái được phép đăng ký hay không.

Nếu thiết bị chưa được bàn giao hoặc đang bị khóa, yêu cầu phải bị từ chối hoặc chờ phê duyệt theo quy trình. Không nên chỉ dựa vào việc thiết bị biết một số sê-ri để cấp chứng chỉ.

### Bước 3: Tạo khóa và CSR

Thiết bị tạo khóa riêng và giữ khóa trong vùng lưu trữ được bảo vệ. Nó tạo CSR chứa khóa công khai và thông tin được phép đề nghị. Dịch vụ đăng ký liên kết CSR với phiên bootstrap đã xác thực.

### Bước 4: Xác minh và phê duyệt

RA hoặc CA kiểm tra chữ ký CSR, thuật toán, profile, quyền yêu cầu định danh và các điều kiện cấp phát. Hệ thống có thể cần xác minh thêm attestation hoặc phê duyệt của người quản trị tùy mức bảo đảm.

### Bước 5: Phát hành và ghi nhận

CA phát hành chứng chỉ với SAN, Key Usage, Extended Key Usage, thời hạn và policy phù hợp. Registry ghi nhận serial, fingerprint, issuer, thời điểm cấp, trạng thái và tham chiếu thiết bị.

### Bước 6: Cài đặt và xác minh vận hành

Thiết bị cài chứng chỉ, chuỗi cần thiết và cấu hình trust. Sau đó nó thực hiện một kết nối xác thực bằng chứng chỉ vận hành để xác nhận khóa và chứng chỉ hoạt động đúng.

Không nên xem thông báo “đã tải chứng chỉ thành công” là hoàn tất onboarding. Cần kiểm tra thiết bị thực sự sử dụng được khóa và dịch vụ xác minh chấp nhận đúng danh tính.

## 8. Profile chứng chỉ cho thiết bị IoT

Profile xác định chứng chỉ được phép đại diện cho loại thiết bị nào và dùng trong mục đích gì. Profile rõ ràng giúp ngăn chứng chỉ thiết bị bị dùng nhầm cho máy chủ, CA hoặc mục đích khác.

Một profile client-authentication có thể quy định:

| Thuộc tính | Mục đích kiểm soát |
|---|---|
| Subject/SAN | Biểu diễn Device ID hoặc định danh đã được phê duyệt |
| Key Usage | Cho phép thao tác chữ ký phù hợp với cơ chế xác thực |
| Extended Key Usage | Giới hạn mục đích, thường gồm client authentication khi dùng mTLS |
| Basic Constraints | Chứng chỉ thiết bị cuối không được trở thành CA |
| Algorithm and key size | Đảm bảo mức an toàn và tương thích |
| Validity | Giới hạn thời gian sử dụng |
| Certificate Policies | Liên kết với profile hoặc mức bảo đảm nếu được sử dụng |
| CRL Distribution Points / AIA | Hỗ trợ truy xuất trạng thái và thông tin issuer khi cần |
| Issuer | Xác định CA được phép cấp cho nhóm thiết bị |

Profile cần quy định rõ trường bắt buộc, trường tùy chọn, giới hạn SAN và cách xử lý extension không được phép. Không nên cho thiết bị tự quyết định Basic Constraints, EKU hoặc policy quan trọng.

### Tách CA theo vai trò và trust domain

Có thể dùng các CA hoặc profile khác nhau cho thiết bị, gateway, máy chủ và dịch vụ ký. Điều này giúp giới hạn phạm vi khi một CA hoặc một nhóm khóa bị xâm phạm.

Thiết bị không nên nhận chứng chỉ từ CA có quyền phát hành chứng chỉ CA khác nếu không có nhu cầu và kiểm soát đặc biệt. Chứng chỉ thiết bị cuối cần có Basic Constraints phù hợp để không thể được dùng làm CA.

## 9. Xác thực thiết bị khi kết nối dịch vụ

Sau onboarding, thiết bị dùng chứng chỉ vận hành để chứng minh danh tính khi kết nối. Trong mTLS, cả thiết bị và máy chủ đều xác minh chứng chỉ của bên kia.

Luồng khái quát:

1. Thiết bị kết nối tới endpoint dịch vụ.
2. Thiết bị xác minh chứng chỉ máy chủ, tên endpoint và chuỗi tin cậy.
3. Máy chủ yêu cầu chứng chỉ máy khách nếu chính sách yêu cầu.
4. Thiết bị gửi chứng chỉ thiết bị và chứng minh quyền sử dụng khóa riêng trong phiên.
5. Máy chủ xác minh chuỗi, thời hạn, trạng thái thu hồi, mục đích và định danh.
6. Máy chủ ánh xạ chứng chỉ sang hồ sơ thiết bị và áp dụng chính sách ủy quyền.
7. Thiết bị chỉ được truy cập tài nguyên nằm trong phạm vi quyền được cấp.

### Kiểm tra phía máy chủ

Máy chủ cần kiểm tra:

- Chuỗi chứng chỉ kết thúc tại trust anchor được phép.
- Chứng chỉ chưa đến thời điểm hiệu lực hoặc hết hạn theo chính sách.
- Chứng chỉ chưa bị thu hồi theo cơ chế trạng thái áp dụng.
- Key Usage và EKU phù hợp với xác thực máy khách.
- SAN hoặc thuộc tính định danh khớp hồ sơ thiết bị đã đăng ký.
- CertificateVerify hoặc bằng chứng tương đương hợp lệ trong phiên hiện tại.
- Thiết bị đang ở trạng thái hoạt động và được phép kết nối.
- Phiên bản firmware hoặc trạng thái attestation đáp ứng chính sách nếu hệ thống yêu cầu.

Chứng chỉ hợp lệ không có nghĩa thiết bị luôn được phép gửi mọi loại dữ liệu. Dịch vụ cần giới hạn quyền theo Device ID, loại thiết bị, tenant, vị trí triển khai và trạng thái vận hành.

### Xác minh phía thiết bị

Thiết bị cũng cần xác minh máy chủ. Nếu bỏ qua kiểm tra chứng chỉ máy chủ, kẻ tấn công có thể dựng endpoint giả, thu thập dữ liệu hoặc dụ thiết bị thực hiện thao tác đăng ký và thay chứng chỉ sai.

Thiết bị cần có trust anchor được quản lý, xác minh tên dịch vụ theo profile và xử lý lỗi chứng chỉ một cách an toàn. Không nên chấp nhận mọi chứng chỉ chỉ vì chúng được ký bởi một CA bất kỳ mà thiết bị biết.

## 10. Gia hạn và thay chứng chỉ

Chứng chỉ có thời hạn. Trước khi hết hạn, thiết bị cần nhận chứng chỉ mới và chuyển sang sử dụng theo quy trình được kiểm soát.

Có hai trường hợp chính:

- **Gia hạn (renewal):** cấp chứng chỉ mới cho cùng danh tính, có thể giữ nguyên cặp khóa nếu chính sách cho phép.
- **Thay khóa (rekey):** tạo cặp khóa mới và cấp chứng chỉ mới chứa khóa công khai mới. Đây thường là lựa chọn tốt hơn khi khóa cũ có nguy cơ bị lộ, thuật toán cần chuyển đổi hoặc chính sách yêu cầu luân chuyển khóa.

Không nên dùng từ gia hạn để che lấp một sự cố khóa bị xâm phạm. Khi nghi ngờ khóa riêng đã bị lộ, cần thay khóa và xử lý chứng chỉ cũ theo quy trình sự cố.

### Lập lịch gia hạn

Một thiết kế tốt bắt đầu gia hạn trước ngày hết hạn đủ lâu để xử lý thiết bị ngoại tuyến, mạng chập chờn hoặc CA tạm thời không khả dụng.

Cần xác định:

- Ngưỡng thời gian bắt đầu gia hạn.
- Số lần thử và khoảng chờ giữa các lần thử.
- Cách tránh nhiều thiết bị cùng gửi yêu cầu gây quá tải.
- Cách thiết bị xác minh dịch vụ cấp phát.
- Cách xử lý khi chứng chỉ mới được cấp nhưng không cài đặt thành công.
- Cách quay lại chứng chỉ cũ trong khoảng chuyển đổi được cho phép.
- Thời điểm chứng chỉ cũ bị thu hồi hoặc ngừng chấp nhận.

Gia hạn nên được tự động hóa nhưng phải có giới hạn tốc độ, kiểm soát quyền và giám sát kết quả. Một tác vụ tự động không được quyền yêu cầu chứng chỉ cho Device ID khác chỉ vì nó có thể đọc một hồ sơ thiết bị.

### Chuyển đổi an toàn sang chứng chỉ mới

Một trình tự tham khảo:

1. Thiết bị xác thực với dịch vụ đăng ký bằng chứng chỉ hiện tại.
2. Thiết bị tạo khóa mới nếu cần rekey.
3. Thiết bị gửi CSR và bằng chứng sở hữu khóa mới.
4. Dịch vụ xác minh thiết bị vẫn được phép yêu cầu cùng danh tính.
5. CA phát hành chứng chỉ mới.
6. Thiết bị lưu chứng chỉ mới và xác minh cấu trúc, issuer, SAN, thời hạn và khóa công khai tương ứng.
7. Thiết bị thực hiện kết nối thử hoặc xác thực mới.
8. Hệ thống ghi nhận chứng chỉ mới là chứng chỉ đang hoạt động.
9. Chứng chỉ cũ được giữ trong khoảng chuyển đổi ngắn đã phê duyệt hoặc bị thu hồi ngay theo chính sách.

Không nên xóa chứng chỉ cũ trước khi chứng chỉ mới được xác minh và thiết bị có thể sử dụng nó, trừ khi khóa cũ đã bị xâm phạm và cần vô hiệu hóa khẩn cấp.

### Tránh chấp nhận đồng thời vô thời hạn

Trong thời gian chuyển đổi, hệ thống có thể cần chấp nhận chứng chỉ cũ và mới để tránh gián đoạn. Khoảng chồng lấn cần có giới hạn rõ ràng và được giám sát. Nếu chấp nhận cả hai vô thời hạn, chứng chỉ cũ có thể tiếp tục được sử dụng dù đã có chứng chỉ mới.

## 11. Thu hồi chứng chỉ và xử lý thiết bị bị xâm phạm

Chứng chỉ cần được thu hồi hoặc ngừng chấp nhận khi:

- Khóa riêng bị mất, bị sao chép hoặc nghi bị truy cập trái phép.
- Thiết bị bị đánh cắp hoặc mất quyền kiểm soát vật lý.
- Thiết bị chuyển chủ sở hữu và chính sách yêu cầu cấp danh tính mới.
- Thiết bị bị ngừng hỗ trợ hoặc không còn đáp ứng yêu cầu bảo mật.
- Chứng chỉ được cấp sai Device ID, tenant, profile hoặc mục đích.
- CA hoặc quy trình cấp phát có sự cố ảnh hưởng đến độ tin cậy.
- Thiết bị bị xóa khỏi đội hoặc kết thúc vòng đời.

### Thu hồi và chặn thiết bị là hai lớp liên quan

Thu hồi chứng chỉ thông báo rằng chứng chỉ không còn được tin cậy theo cơ chế PKI. Nhưng hệ thống cũng cần cập nhật trạng thái thiết bị và quyền truy cập.

Một thiết bị có thể có nhiều chứng chỉ đang hoạt động, chẳng hạn chứng chỉ cho các dịch vụ hoặc mục đích khác nhau. Khi thiết bị bị xâm phạm, cần xác định tất cả chứng chỉ và khóa liên quan, thu hồi hoặc chặn theo phạm vi sự cố.

### CRL và OCSP trong môi trường IoT

CRL (Certificate Revocation List) cho phép bên xác thực tải danh sách chứng chỉ bị thu hồi. OCSP (Online Certificate Status Protocol) cho phép truy vấn trạng thái một chứng chỉ. Mỗi cách có ưu và nhược điểm trong môi trường thiết bị hạn chế.

- CRL có thể tải trước và dùng khi thiết bị hoặc dịch vụ tạm thời ngoại tuyến, nhưng danh sách lớn có thể tốn bộ nhớ và băng thông.
- OCSP có thể truy vấn trạng thái cụ thể, nhưng yêu cầu kết nối tới responder và xử lý độ mới của phản hồi.
- Một số hệ thống dùng registry trạng thái nội bộ hoặc danh sách chặn được đồng bộ tới gateway.

Cần xác định rõ hành vi khi không thể kiểm tra trạng thái thu hồi. Với thao tác nhạy cảm, không nên mặc định một chứng chỉ chưa kiểm tra được là còn đáng tin. Với thiết bị ngoại tuyến, có thể cần chính sách thời gian giới hạn, phạm vi quyền giảm và quy trình đồng bộ lại khi kết nối trở lại.

### Xử lý sự cố khóa bị lộ

Khi nghi ngờ khóa bị lộ:

1. Xác định Device ID, chứng chỉ, issuer và các dịch vụ chấp nhận khóa.
2. Chặn thiết bị hoặc giảm quyền truy cập theo mức khẩn cấp.
3. Thu hồi chứng chỉ liên quan theo quy trình CA.
4. Tạo khóa mới trong thiết bị hoặc thay thiết bị nếu không còn tin cậy được phần cứng.
5. Cấp chứng chỉ mới sau khi xác minh lại thiết bị và quyền sở hữu.
6. Tìm dấu hiệu sử dụng trái phép và đánh giá dữ liệu đã truy cập.
7. Cập nhật registry, danh sách chặn, cache và gateway.
8. Kiểm tra thiết bị đã phục hồi có đáp ứng yêu cầu firmware và bảo vệ khóa hay không.

Nếu thiết bị không còn khả năng bảo vệ khóa hoặc xác minh trạng thái phần mềm, chỉ cấp một chứng chỉ mới có thể không giải quyết được nguyên nhân gốc.

## 12. Thiết bị ngoại tuyến và mạng hạn chế

Nhiều thiết bị IoT không duy trì kết nối liên tục. Chúng có thể ngủ sâu, chỉ kết nối theo lịch, ở vùng phủ sóng yếu hoặc bị cô lập trong mạng công nghiệp.

Quy trình PKI cần tính đến:

- Chứng chỉ có thể hết hạn trong lúc thiết bị ngoại tuyến.
- Thiết bị có thể không tải được CRL hoặc truy vấn OCSP.
- Đồng hồ thiết bị có thể không chính xác sau khi mất nguồn.
- Kênh đăng ký có thể không sẵn sàng trong thời gian dài.
- Thiết bị có thể cần lưu chứng chỉ mới cho đến lần kết nối tiếp theo.
- Gateway có thể cần hỗ trợ chuyển tiếp yêu cầu nhưng không được giả mạo danh tính thiết bị.

### Lập kế hoạch thời hạn phù hợp

Thời hạn chứng chỉ cần cân bằng giữa rủi ro và khả năng vận hành. Chứng chỉ quá dài làm tăng thời gian một khóa bị lộ có thể bị lạm dụng. Chứng chỉ quá ngắn có thể gây mất kết nối nếu thiết bị không thể gia hạn đúng hạn.

Không có thời hạn chung phù hợp cho mọi IoT. Cần xét chu kỳ kết nối, độ nhạy dữ liệu, khả năng thu hồi, năng lực thiết bị và hậu quả của việc gián đoạn.

### Chính sách khi không thể kiểm tra thu hồi

Có thể áp dụng chính sách khác nhau theo mức rủi ro:

- Từ chối thao tác nhạy cảm khi không thể kiểm tra trạng thái.
- Cho phép chức năng hạn chế trong khoảng thời gian offline đã phê duyệt.
- Chỉ cho phép gửi dữ liệu không nhạy cảm vào hàng đợi cục bộ.
- Yêu cầu đồng bộ trạng thái trước khi thiết bị thực hiện lệnh điều khiển.
- Chặn thiết bị khi quá thời hạn tối đa không liên lạc được.

Quyết định phải được ghi trong chính sách. Không nên âm thầm bỏ qua lỗi thu hồi hoặc kéo dài thời gian chấp nhận chứng chỉ vô hạn.

### Đồng bộ trạng thái khi kết nối lại

Khi thiết bị trở lại mạng, nó cần cập nhật trạng thái chứng chỉ, firmware, cấu hình và quyền truy cập. Nếu thiết bị đã bị thu hồi trong thời gian ngoại tuyến, gateway hoặc dịch vụ phải chặn nó theo chính sách trước khi cho phép hoạt động bình thường.

## 13. Gateway và mô hình xác thực tập trung

Trong một số hệ thống, thiết bị IoT không kết nối trực tiếp tới dịch vụ trung tâm mà đi qua gateway. Gateway có thể kết thúc TLS, chuyển tiếp dữ liệu hoặc đại diện thiết bị trong một số giao thức.

Cần phân biệt hai mô hình:

### Thiết bị tự xác thực với dịch vụ

Thiết bị giữ khóa riêng và dùng chứng chỉ riêng trong kết nối tới dịch vụ. Gateway chỉ chuyển tiếp lưu lượng. Dịch vụ trung tâm xác minh trực tiếp danh tính thiết bị.

Mô hình này giữ bằng chứng xác thực ở thiết bị, nhưng có thể tốn tài nguyên mạng và mật mã trên thiết bị.

### Gateway kết thúc TLS thay thiết bị

Thiết bị xác thực với gateway, sau đó gateway thiết lập kết nối riêng tới dịch vụ trung tâm. Khi đó dịch vụ trung tâm xác minh gateway. Nếu gateway chuyển tiếp danh tính thiết bị, thông tin đó phải được bảo vệ và chỉ được tin khi đến từ gateway đã được xác thực và được cấp quyền.

Không được cho phép thiết bị tự gửi header hoặc trường dữ liệu để khai báo Device ID đã xác thực. Gateway phải loại bỏ dữ liệu danh tính do thiết bị tự khai báo, tạo thông tin danh tính sau khi xác minh và truyền qua kênh nội bộ được bảo vệ. Dịch vụ phía sau cần giới hạn nguồn nào được phép cung cấp danh tính này.

### Giới hạn phạm vi ảnh hưởng của gateway

Nếu gateway bị xâm phạm và có thể đại diện cho hàng nghìn thiết bị, rủi ro có thể lan rộng. Cần:

- Giới hạn nhóm thiết bị và tenant mà gateway quản lý.
- Tách quyền đăng ký khỏi quyền chuyển tiếp dữ liệu.
- Theo dõi danh tính thiết bị được gateway xác minh.
- Ghi nhận thao tác thay mặt thiết bị.
- Có khả năng thu hồi chứng chỉ gateway và chặn thiết bị riêng lẻ.
- Tránh dùng một khóa gateway làm danh tính thay thế cho toàn bộ thiết bị nếu ứng dụng cần kiểm toán từng thiết bị.

## 14. Chuyển chủ sở hữu, tái triển khai và ngừng thiết bị

Thiết bị có thể được bán lại, chuyển từ tenant này sang tenant khác, tái triển khai ở địa điểm mới hoặc ngừng sử dụng. Đây là các sự kiện vòng đời cần xử lý rõ.

### Chuyển chủ sở hữu hoặc tenant

Trước khi chuyển thiết bị:

- Xác minh yêu cầu chuyển quyền.
- Gỡ quyền truy cập và mapping của tenant cũ.
- Thu hồi chứng chỉ gắn với tenant cũ nếu chính sách yêu cầu.
- Xóa dữ liệu và thông tin xác thực cũ theo quy trình an toàn.
- Tạo khóa mới nếu có thể.
- Đăng ký thiết bị vào tenant mới bằng quy trình bootstrap được phê duyệt.
- Cấp chứng chỉ mới với namespace và profile phù hợp.
- Xác minh thiết bị chỉ còn truy cập được tài nguyên của tenant mới.

Không chỉ thay một trường tenant trong registry mà giữ nguyên mọi thông tin xác thực cũ nếu chứng chỉ vẫn có thể được dùng trong trust domain cũ.

### Tái triển khai thiết bị

Khi thiết bị được đưa tới địa điểm hoặc chức năng mới, cần quyết định danh tính logic có giữ nguyên hay không. Nếu thiết bị vật lý vẫn là cùng chủ thể và chính sách cho phép, có thể giữ Device ID nhưng cập nhật vị trí, nhóm và quyền. Nếu thiết bị được chuyển cho chủ thể khác hoặc được tái sử dụng sau khi xóa dữ liệu, cần quy trình tái đăng ký và thay thông tin xác thực.

### Ngừng hoạt động

Khi thiết bị hết vòng đời:

- Đặt trạng thái thiết bị thành retired hoặc decommissioned.
- Thu hồi hoặc chặn tất cả chứng chỉ đang hoạt động.
- Gỡ quyền truy cập, token và thông tin bootstrap.
- Xóa liên kết thiết bị khỏi tenant và gateway.
- Xử lý khóa riêng theo chính sách xóa an toàn hoặc tiêu hủy phần cứng.
- Giữ metadata kiểm toán cần thiết mà không giữ bí mật không cần thiết.
- Cập nhật inventory để ngăn thiết bị cũ tự đăng ký lại.

Một Device ID đã nghỉ hưu không nên được cấp cho thiết bị khác.

## 15. Rủi ro thường gặp trong PKI cho IoT

| Rủi ro | Hậu quả | Kiểm soát cần có |
|---|---|---|
| Dùng chung khóa cho cả lô thiết bị | Một khóa bị lộ có thể giả mạo nhiều thiết bị | Khóa riêng từng thiết bị và kiểm kê |
| Nhúng khóa riêng vào firmware | Khóa có thể bị trích xuất từ bản sao firmware | Tạo khóa tại thiết bị hoặc quy trình sản xuất bảo mật |
| Tin SAN do CSR tự khai báo | Thiết bị có thể yêu cầu danh tính của thiết bị khác | Registry và xác minh quyền cấp trước khi CA ký |
| Bootstrap credential dùng chung | Lộ một bí mật ảnh hưởng cả lô | Bí mật riêng từng thiết bị, giới hạn và thu hồi |
| Bỏ qua xác minh máy chủ | Thiết bị có thể kết nối endpoint giả | Trust anchor, hostname và chuỗi máy chủ được xác minh |
| Không có lịch gia hạn | Thiết bị hết hạn và mất kết nối | Tự động hóa gia hạn có giám sát và khoảng dự phòng |
| Chấp nhận chứng chỉ cũ vô thời hạn | Khóa cũ tiếp tục được sử dụng | Khoảng chồng lấn giới hạn và thu hồi |
| Không kiểm tra trạng thái thu hồi | Thiết bị bị xâm phạm tiếp tục được tin cậy | CRL, OCSP hoặc trạng thái nội bộ với freshness rõ |
| Gateway đại diện quá rộng | Một gateway bị chiếm quyền ảnh hưởng nhiều thiết bị | Phân vùng, quyền tối thiểu và audit |
| Tái sử dụng Device ID | Chứng chỉ cũ có thể bị hiểu thành thiết bị mới | Namespace duy nhất và trạng thái retired |
| Thiết bị ngoại tuyến không đồng bộ | Chứng chỉ hoặc trạng thái lỗi thời | Chính sách offline có giới hạn và đồng bộ khi kết nối lại |
| Không xử lý chuyển chủ sở hữu | Tenant cũ có thể tiếp tục truy cập thiết bị | Thu hồi, xóa thông tin cũ và tái đăng ký |

## 16. Kiểm thử và giám sát vòng đời chứng chỉ IoT

Kiểm thử không nên chỉ chứng minh một thiết bị hợp lệ có thể kết nối. Cần kiểm tra các trạng thái và chuyển đổi trong toàn bộ vòng đời.

### Kiểm thử đăng ký

- Thiết bị có bootstrap credential hợp lệ.
- Bootstrap credential đã hết hạn hoặc bị thu hồi.
- Device ID không tồn tại hoặc không thuộc tenant.
- CSR có chữ ký sai.
- CSR yêu cầu SAN ngoài quyền được cấp.
- Hai thiết bị cùng yêu cầu một Device ID.
- Thiết bị gửi lại một yêu cầu cũ.
- Thiết bị không thể tạo khóa trong vùng lưu trữ được bảo vệ.
- Phê duyệt của người quản trị bị thiếu hoặc hết hiệu lực.

### Kiểm thử xác thực

- Chứng chỉ thiết bị hợp lệ và còn hiệu lực.
- Chứng chỉ từ CA không được tin cậy.
- Chứng chỉ sai EKU hoặc Key Usage.
- SAN không khớp hồ sơ thiết bị.
- CertificateVerify không hợp lệ.
- Chứng chỉ đã bị thu hồi.
- Thiết bị bị tạm ngưng hoặc đã nghỉ hưu trong registry.
- Chứng chỉ máy chủ không hợp lệ hoặc sai hostname.
- Gateway gửi danh tính không được phép đại diện.

### Kiểm thử gia hạn và thay khóa

- Gia hạn trước thời hạn.
- Thiết bị ngoại tuyến qua thời điểm bắt đầu gia hạn.
- Chứng chỉ mới được cấp nhưng cài đặt thất bại.
- Khóa mới không khớp chứng chỉ mới.
- Chứng chỉ cũ và mới cùng tồn tại trong khoảng chuyển đổi.
- Chứng chỉ cũ bị thu hồi ngay sau khi thay khóa.
- Thiết bị khôi phục từ bản sao lưu chứa chứng chỉ cũ.
- Thuật toán cũ bị loại khỏi profile.

### Kiểm thử thu hồi và ngừng thiết bị

- Thiết bị bị mất và cần chặn khẩn cấp.
- Khóa riêng bị nghi lộ.
- Thiết bị chuyển tenant.
- Thiết bị bị xóa khỏi registry.
- Gateway mất kết nối với dịch vụ kiểm tra trạng thái.
- Thiết bị ngoại tuyến quay lại sau khi chứng chỉ bị thu hồi.
- Thiết bị đã retired cố đăng ký lại bằng bootstrap credential cũ.

### Chỉ số giám sát

Có thể theo dõi:

- Số thiết bị sắp hết hạn theo nhóm và tenant.
- Tỷ lệ gia hạn thành công và thất bại.
- Số lần đăng ký bị từ chối theo nguyên nhân.
- Chứng chỉ đang hoạt động theo issuer và profile.
- Thời gian từ khi thu hồi đến khi các điểm xác thực áp dụng trạng thái mới.
- Thiết bị không liên lạc trong khoảng thời gian bất thường.
- Số thiết bị dùng khóa hoặc thuật toán không còn được phê duyệt.
- Các yêu cầu cấp chứng chỉ có SAN hoặc Device ID bất thường.
- Các lần xác thực từ vị trí hoặc gateway ngoài dự kiến.

Log cần ghi Device ID, serial chứng chỉ, issuer, kết quả, thời điểm, lý do và tham chiếu giao dịch ở mức cần thiết. Không ghi khóa riêng, mật khẩu bootstrap hoặc nội dung bí mật vào log.

## 17. Checklist triển khai PKI cho thiết bị IoT

Trước khi triển khai một đội thiết bị, hãy kiểm tra:

- [ ] Mỗi thiết bị có Device ID duy nhất trong namespace được quản trị?
- [ ] Hồ sơ thiết bị gắn với đúng nhà sản xuất, tenant và quyền sở hữu?
- [ ] Quy trình bootstrap xác minh cả nguồn gốc thiết bị và quyền đăng ký?
- [ ] Thông tin xác thực ban đầu được cấp riêng cho từng thiết bị?
- [ ] Khóa riêng được tạo và lưu trong vùng bảo vệ phù hợp?
- [ ] Không dùng chung khóa riêng hoặc nhúng bí mật chung vào firmware?
- [ ] CSR có chữ ký PoP hợp lệ và được liên kết với phiên đăng ký?
- [ ] SAN trong CSR được kiểm tra quyền yêu cầu trước khi CA phát hành?
- [ ] Profile quy định rõ SAN, Key Usage, EKU, thuật toán và thời hạn?
- [ ] Chứng chỉ thiết bị không có quyền CA nếu không được phê duyệt?
- [ ] Thiết bị xác minh chứng chỉ máy chủ và tên endpoint?
- [ ] Máy chủ xác minh chuỗi, thời hạn, thu hồi, mục đích và danh tính thiết bị?
- [ ] Quyền ứng dụng được giới hạn theo Device ID, tenant và vai trò?
- [ ] Có lịch gia hạn trước hạn và cơ chế thay khóa khi cần?
- [ ] Khoảng chấp nhận đồng thời chứng chỉ cũ và mới có giới hạn?
- [ ] Có quy trình thu hồi khi mất thiết bị, lộ khóa hoặc chuyển quyền sở hữu?
- [ ] Chính sách CRL/OCSP hoặc trạng thái nội bộ phù hợp với thiết bị ngoại tuyến?
- [ ] Gateway không thể tự khai báo danh tính thiết bị thay cho việc xác minh?
- [ ] Chuyển tenant và decommission xử lý chứng chỉ, khóa và bootstrap credential?
- [ ] Có giám sát hết hạn, đăng ký bất thường, thu hồi và trạng thái thiết bị?

## 18. Bài tập phân tích

Một tổ chức triển khai 20.000 cảm biến tại nhiều địa điểm. Nhà sản xuất đề xuất cài cùng một chứng chỉ bootstrap vào toàn bộ lô thiết bị để giảm chi phí. Mỗi thiết bị sau đó sẽ gửi CSR chứa số sê-ri và địa chỉ IP của nó. Hệ thống cấp chứng chỉ vận hành nếu chữ ký CSR hợp lệ. Các cảm biến chỉ kết nối vài lần mỗi ngày và một số thiết bị có thể ngoại tuyến nhiều tuần.

Hãy phân tích:

1. Vì sao một bootstrap credential dùng chung tạo ra rủi ro cho toàn bộ lô?
2. Chữ ký CSR hợp lệ chứng minh điều gì và không chứng minh điều gì?
3. Làm thế nào xác minh số sê-ri thuộc thiết bị thật và thiết bị có quyền vào tenant tương ứng?
4. Có nên dùng địa chỉ IP làm định danh chính không? Vì sao?
5. Khóa riêng nên được tạo và lưu ở đâu để giảm nguy cơ sao chép?
6. Cần ghi nhận thông tin gì trong registry sau khi CA phát hành chứng chỉ?
7. Làm thế nào thiết kế lịch gia hạn cho thiết bị chỉ kết nối vài lần mỗi ngày?
8. Nếu một cảm biến bị mất trong thời gian ngoại tuyến, hệ thống xử lý chứng chỉ và trạng thái thiết bị ra sao?
9. Nếu thiết bị chuyển từ tenant này sang tenant khác, cần làm gì với khóa, chứng chỉ và quyền cũ?
10. Nếu một chứng chỉ mới đã được cấp nhưng thiết bị chưa cài đặt thành công, cách xử lý nào tránh mất kết nối mà vẫn giới hạn việc dùng chứng chỉ cũ?

**Gợi ý tự kiểm tra:**

- Một bí mật dùng chung tạo phạm vi ảnh hưởng lớn; ưu tiên bootstrap credential riêng cho từng thiết bị.
- CSR PoP chứng minh khả năng sử dụng khóa riêng, không chứng minh nguồn gốc hoặc quyền yêu cầu Device ID.
- Đối chiếu hồ sơ sản xuất, quyền bàn giao và registry trước khi cấp.
- IP là locator có thể thay đổi; dùng định danh được quản trị và ổn định.
- Tạo khóa riêng trên thiết bị trong vùng bảo vệ phù hợp nếu có thể.
- Registry cần lưu Device ID, tenant, issuer, serial, fingerprint, profile, thời hạn và trạng thái.
- Bắt đầu gia hạn đủ sớm, phân tán yêu cầu và có retry có giới hạn.
- Thiết bị mất cần được chặn và thu hồi theo chính sách ngay cả khi nó ngoại tuyến.
- Chuyển tenant cần gỡ quyền cũ, thu hồi chứng chỉ cũ và tái đăng ký với danh tính phù hợp.
- Chỉ duy trì chứng chỉ cũ trong khoảng chuyển đổi được phê duyệt; nếu khóa bị lộ thì phải chặn và thay khóa khẩn cấp.

PKI cho IoT cần kết hợp danh tính thiết bị được quản trị, bootstrap an toàn, khóa riêng được bảo vệ, cấp chứng chỉ có xác minh quyền và quy trình xác thực nhất quán. Gia hạn, thay khóa, thu hồi và ngừng thiết bị phải được thiết kế từ đầu, đặc biệt khi thiết bị có thể ngoại tuyến lâu hoặc hoạt động qua gateway. Chứng chỉ chỉ là một phần của niềm tin: hệ thống còn phải kiểm tra trạng thái thiết bị, firmware khi cần, quyền truy cập và lịch sử vòng đời trước khi cho phép thiết bị thực hiện chức năng.
