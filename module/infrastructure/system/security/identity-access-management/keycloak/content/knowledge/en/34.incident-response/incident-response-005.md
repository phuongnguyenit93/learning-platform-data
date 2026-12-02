# Identity provider hoặc LDAP bị xâm phạm

## 1. Vì sao sự cố ở nguồn danh tính ảnh hưởng Keycloak?

Keycloak có thể dựa vào một Identity Provider (IdP) bên ngoài để xác thực người dùng qua OIDC hoặc SAML, hoặc dùng LDAP làm nguồn người dùng và thuộc tính. Khi nguồn đó bị xâm phạm, những dữ liệu vốn được tin cậy có thể trở thành đầu vào do người tấn công kiểm soát.

Kẻ tấn công có thể không cần phá Keycloak. Họ có thể sửa membership ở thư mục, thay thuộc tính dùng để ánh xạ quyền, chiếm tài khoản IdP hoặc giả mạo bằng chứng nếu khóa ký của IdP bị lộ.

Tình huống cần xử lý không chỉ là “nguồn đăng nhập đang gặp sự cố”. Cần đánh giá toàn bộ chuỗi:

```text
Nguồn danh tính bị xâm phạm
        ↓
Xác thực / đồng bộ / liên kết tài khoản
        ↓
Tài khoản, thuộc tính, group hoặc role tại Keycloak
        ↓
Phiên và token đã cấp
        ↓
Quyền tại ứng dụng, API và dữ liệu nghiệp vụ
```

Bài học hướng dẫn khoanh vùng, kiểm tra các quyền đã dẫn xuất và tái lập quan hệ tin cậy. Nội dung áp dụng cho quản trị IAM chung, không phụ thuộc ngôn ngữ lập trình hoặc framework.

## 2. Phân biệt broker IdP và LDAP federation

| Khía cạnh | Identity brokering qua OIDC/SAML | User federation qua LDAP |
|---|---|---|
| Bằng chứng xác thực chính | Token/assertion hoặc kết quả luồng giao thức từ IdP | Xác thực và dữ liệu từ thư mục theo cấu hình provider |
| Dữ liệu có thể được tiếp nhận | Subject, thuộc tính, mức xác thực và các claim được ánh xạ | Tài khoản, thuộc tính, group và thông tin thư mục được ánh xạ |
| Trust quan trọng | Issuer/entity ID, khóa, metadata, endpoint và quy tắc account linking | Server thư mục, TLS, bind credential, phạm vi tìm kiếm và mapper |
| Rủi ro đặc trưng | Mạo danh qua IdP, liên kết nhầm tài khoản, claim độc hại | Sửa membership/thuộc tính, tạo tài khoản, đồng bộ dữ liệu sai |
| Dấu vết cần kiểm tra | Giao dịch broker, liên kết tài khoản và cấu hình IdP | Đồng bộ, thay đổi thư mục, mapper và tài khoản federation |

Trong cả hai mô hình, tài khoản hoặc phiên cục bộ có thể đã được tạo tại Keycloak. Cắt kết nối nguồn chưa chắc xóa những trạng thái đó.

Một tổ chức có thể sử dụng đồng thời cả hai. Ví dụ LDAP cung cấp group còn IdP ngoài thực hiện đăng nhập. Khi đó cần kiểm kê cả hai đường tin cậy và cách chúng hợp nhất danh tính.

## 3. Xác định điều gì đã bị xâm phạm

Không coi mọi sự cố nguồn danh tính có cùng phạm vi. Cần phân biệt ít nhất:

- Một tài khoản người dùng tại nguồn bị chiếm.
- Tài khoản quản trị IdP hoặc thư mục bị chiếm.
- Khóa ký của IdP bị lộ.
- Bind credential mà Keycloak dùng để truy vấn LDAP bị lộ.
- Máy chủ IdP/LDAP hoặc hạ tầng quản trị bị xâm phạm.
- Dữ liệu thư mục, metadata hoặc cấu hình ánh xạ bị sửa.
- Kênh triển khai hoặc máy chủ Keycloak cũng có thể đã bị ảnh hưởng.

Các trường hợp này dẫn đến hành động khác nhau. Một bind account chỉ được đọc giới hạn không tự cho phép ghi toàn bộ thư mục, nhưng dữ liệu mà nó có thể đọc vẫn cần được đánh giá. Một tài khoản quản trị thư mục có thể cho phép thay đổi cả dữ liệu dùng để cấp quyền.

Nếu khóa ký IdP bị lộ, người tấn công có thể tạo bằng chứng bên ngoài quy trình đăng nhập hợp lệ. Log đăng nhập của IdP có thể không phản ánh đầy đủ các bằng chứng giả đã được Keycloak hoặc bên khác chấp nhận.

Ghi rõ bằng chứng, giả định và khoảng trống. Không mở rộng kết luận từ “một người dùng bị chiếm” thành “mọi khóa đều bị lộ” nếu chưa có căn cứ, nhưng cũng không giới hạn sự cố vào một tài khoản khi quyền quản trị nguồn đã bị chiếm.

## 4. Tổ chức xử lý và giữ khả năng quản trị độc lập

Cần phối hợp các nhóm phụ trách Keycloak, nguồn danh tính, ứng dụng/API, hạ tầng và điều tra. Chọn kênh làm việc mà người đang kiểm soát nguồn bị xâm phạm không thể sử dụng để xem bí mật mới hoặc thay đổi quyết định phục hồi.

Kiểm tra đường quản trị khẩn cấp được tổ chức phê duyệt. Tài khoản này cần có nguồn xác thực và điều kiện bảo vệ độc lập với nguồn đang bị nghi ngờ, được giới hạn người sử dụng và có audit.

Không xử lý bằng cách tắt MFA hoặc mở đăng nhập cục bộ không kiểm soát cho mọi tài khoản. Khả năng tiếp tục vận hành phải được thiết kế theo phạm vi, không tạo một đường vượt qua chính sách xác thực.

Giữ bằng chứng tối thiểu trước hoặc trong khi khoanh vùng: thời điểm, cấu hình, phiên bản, các thay đổi đáng ngờ và trạng thái liên quan. Không sao chép mật khẩu, token, cookie hoặc nội dung thư mục nhạy cảm vào ticket/chat thông thường.

## 5. Khoanh vùng nguồn bị xâm phạm

Mục tiêu đầu tiên là ngăn nguồn không còn đáng tin tiếp tục tạo quyền mới.

### 5.1. Với IdP ngoài

Tùy khả năng và phạm vi, có thể tạm dừng đường đăng nhập qua provider bị ảnh hưởng, hạn chế client/realm sử dụng hoặc chặn luồng liên quan theo kế hoạch vận hành.

Cần kiểm tra mọi cách bắt đầu luồng, không chỉ nút đăng nhập trên giao diện. Một provider có thể được gọi từ lựa chọn mặc định, tham số định tuyến, luồng tự động hoặc một cấu hình client.

Không coi việc ẩn nút đăng nhập là biện pháp vô hiệu hóa trust đầy đủ. Phải kiểm tra các đường giao thức được hỗ trợ và hành vi server thực tế.

Nếu IdP đã bị xâm phạm ở mức quản trị hoặc khóa ký, chỉ logout một người dùng rồi giữ nguyên trust có thể cho phép tạo phiên mới ngay sau đó.

### 5.2. Với LDAP

Có thể cần dừng đồng bộ định kỳ, hạn chế việc tiếp nhận thay đổi và tạm ngừng đường xác thực/dữ liệu chịu ảnh hưởng. Lựa chọn cụ thể phụ thuộc cách federation hoạt động trong phiên bản và cấu hình đang dùng.

Không xóa provider hoặc dữ liệu người dùng hàng loạt để “ngắt liên kết” khi chưa hiểu hậu quả. Điều đó có thể làm mất liên kết, dữ liệu điều tra hoặc quyền quản trị cần thiết cho phục hồi.

Chế độ chỉ đọc của provider không làm nguồn trở nên đáng tin. Nó có thể hạn chế Keycloak ghi ngược vào thư mục, nhưng Keycloak vẫn có thể đọc dữ liệu đã bị người tấn công sửa.

TLS bảo vệ kết nối đến máy chủ, không chứng minh máy chủ hoặc dữ liệu bên trong không bị xâm phạm.

### 5.3. Ngăn đường thay thế làm yếu chính sách

Khi một nguồn bị tạm dừng, kiểm tra fallback: người dùng có được chuyển sang một luồng yếu hơn, reset mật khẩu hoặc account linking thiếu xác minh không?

Chỉ duy trì những đường truy cập đã được xác định an toàn. Với nhóm chưa có cách xác thực tin cậy, từ chối tạm thời có thể phù hợp hơn việc tự cấp một đường đăng nhập mới không kiểm soát.

## 6. Xác định phạm vi đã lan vào Keycloak

Lập bảng các quan hệ tin cậy và dữ liệu dẫn xuất:

| Đối tượng | Câu hỏi cần trả lời |
|---|---|
| Realm và client | Những bên nào sử dụng nguồn bị xâm phạm? |
| Tài khoản | Ai đã đăng nhập, được import hoặc được tạo trong thời gian nghi ngờ? |
| Liên kết broker | Tài khoản ngoài đã được nối với tài khoản cục bộ nào? |
| Group và role | Quyền nào đến từ claim, mapper hoặc group LDAP? |
| Phiên | Phiên nào được tạo hoặc tiếp tục sử dụng dựa trên nguồn đó? |
| Refresh/offline token | Có khả năng duy trì quyền ngoài phiên tương tác không? |
| Cấu hình quản trị | Provider, mapper, flow, client hoặc quyền quản trị có bị sửa không? |
| Ứng dụng/API | Dữ liệu và thao tác nào có thể đã được truy cập? |

Dùng mốc thời gian sớm nhất có thể bị xâm phạm, thay vì chỉ thời điểm cảnh báo được phát hiện. Nếu chưa xác định được mốc, ghi rõ cách chọn phạm vi bảo thủ.

Một tài khoản đã tồn tại từ trước vẫn có thể bị ảnh hưởng nếu membership hoặc thuộc tính của nó bị sửa trong thời gian xâm phạm. Chỉ tìm tài khoản mới tạo sẽ bỏ sót dạng leo thang quyền này.

## 7. Claim, mapper và quyền dẫn xuất

Nguồn bên ngoài có thể cung cấp thông tin để Keycloak gán role/group hoặc để ứng dụng tự đánh giá quyền. Cần xem lại toàn bộ phép ánh xạ, đặc biệt những phép ánh xạ có thể tạo quyền cao.

Ví dụ:

```text
LDAP group "Operations"
        ↓ mapper hoặc quy trình đồng bộ
Keycloak group /operations
        ↓ role kế thừa
Quyền vận hành tại ứng dụng
```

Nếu người tấn công thêm tài khoản vào group LDAP, quyền có thể đã được dẫn xuất dù bản thân cấu hình Keycloak không bị đổi.

Kiểm tra:

- Quyền gán trực tiếp và quyền kế thừa từ group/composite role.
- Mapper cập nhật khi đăng nhập, khi đồng bộ hay theo cơ chế nào.
- Dữ liệu đã được import có giữ lại sau khi ngắt nguồn không.
- Ứng dụng có lưu bản sao quyền riêng hoặc tạo role cục bộ không.
- Quyền tạm thời có bị chuyển thành quyền lâu dài không.

Không xóa mọi role của mọi người dùng nếu chưa phân biệt nguồn quyền. Một người có thể đồng thời nhận quyền hợp lệ từ hệ thống khác. Cần sửa các quyền sai có căn cứ và lưu được provenance hoặc phương pháp đối chiếu.

Nếu chưa thể xác định an toàn các quyền bị ảnh hưởng, áp dụng khoanh vùng tương ứng trong thời gian điều tra thay vì coi dữ liệu hiện tại là đúng mặc định.

## 8. Account linking và nguy cơ chiếm tài khoản

Một IdP bị xâm phạm có thể khai báo email, tên hoặc claim tùy ý. Nếu account linking tự gộp tài khoản dựa trên những thuộc tính đó mà thiếu xác minh độc lập, tài khoản của người tấn công có thể được nối vào tài khoản cục bộ có quyền cao.

Kiểm tra các liên kết được tạo hoặc thay đổi trong khoảng nghi ngờ:

- Issuer/provider context và subject ngoài có đúng không?
- Tài khoản cục bộ đích có phù hợp không?
- Có bằng chứng người dùng thực sự được quyền liên kết không?
- Quy tắc first login hoặc linking có bị sửa không?
- Email hoặc trạng thái “đã xác minh” từ nguồn bị xâm phạm đã được dùng để quyết định gì?

Một claim `email_verified` do nguồn đã bị kiểm soát cung cấp không phải bằng chứng độc lập về tính hợp lệ của liên kết.

Khi phục hồi, không tự nối lại tài khoản chỉ bằng tên đăng nhập hoặc email. Dùng định danh ổn định trong đúng namespace và quy trình đối chiếu được xác nhận. Với LDAP, cách xác định external ID phụ thuộc schema/provider; cần kiểm tra đúng liên kết đang được sử dụng, tránh tạo bản sao hoặc nối sai người.

## 9. Phiên và token đã cấp vẫn cần được xử lý

Tạm dừng IdP hoặc LDAP không tự viết lại access token, xóa phiên ứng dụng hoặc thu hồi mọi quyền đã cấp.

Cần xác định những lớp trạng thái liên quan:

```mermaid
flowchart LR
    U[Phiên ở IdP hoặc tài khoản thư mục] --> K[Phiên Keycloak]
    K --> R[Refresh và offline session nếu có]
    K --> T[Access token đã cấp]
    T --> A[Phiên hoặc quyền tại ứng dụng/API]
    R --> T
```

Theo phạm vi sự cố và khả năng triển khai, có thể cần chấm dứt phiên Keycloak, thu hồi khả năng làm mới/offline, xử lý phiên ứng dụng và yêu cầu xác thực lại từ nguồn đã được khôi phục.

Một API kiểm tra JWT cục bộ có thể tiếp tục chấp nhận token đã cấp đến khi điều kiện token không còn đạt hoặc có biện pháp bổ sung. Logout không bảo đảm từ chối tức thì ở mọi API.

Tương tự, ngừng trust IdP ngoài không đồng nghĩa token do Keycloak đã phát hành trước đó tự mất chữ ký hợp lệ. Phải xử lý quyền đã dẫn xuất trên đường downstream.

Không yêu cầu người dùng đăng nhập lại qua chính nguồn chưa an toàn rồi coi đó là phục hồi. Xác thực lại chỉ có ý nghĩa khi đường xác thực đã được tái lập tin cậy.

## 10. Trường hợp khóa ký của IdP bị lộ

Đây là tình huống phải xử lý trust mật mã, không chỉ dữ liệu tài khoản.

Cần xác nhận:

- Khóa nào bị lộ và được dùng cho OIDC, SAML hay mục đích khác.
- Keycloak hoặc các bên nhận đang tin khóa đó bằng JWKS, metadata hay cấu hình tĩnh.
- Những bản cache nào có thể tiếp tục giữ khóa.
- Quy trình cung cấp khóa mới có độc lập với hạ tầng bị xâm phạm không.

Chỉ đổi active key ở IdP chưa đủ nếu khóa cũ vẫn được tin. Cần loại trust bị xâm phạm theo cơ chế được hỗ trợ và kiểm chứng tại bên nhận.

Không lấy khóa mới từ một metadata endpoint vẫn do người tấn công kiểm soát rồi tin ngay. Nguồn và kênh xác nhận khóa mới phải được khôi phục hoặc kiểm chứng độc lập.

Đánh giá các phiên Keycloak đã được tạo từ bằng chứng nghi ngờ. Log của IdP có thể không ghi các token/assertion giả được tạo ngoài dịch vụ, nên cần đối chiếu log broker, ứng dụng và API.

## 11. Trường hợp LDAP bị sửa dữ liệu hoặc lộ credential

### 11.1. Dữ liệu thư mục bị sửa

Đối chiếu tài khoản, group, membership, thuộc tính và chính sách liên quan với nguồn chuẩn đã được xác nhận. Snapshot cũ chỉ hữu ích khi biết nó thuộc thời điểm và trạng thái đáng tin cậy.

Một lần full sync sau khi nguồn bị xâm phạm có thể lan dữ liệu sai rộng hơn. Chỉ khởi động đồng bộ lại sau khi xác minh nguồn và hiểu cách mapper cập nhật/xóa dữ liệu đích.

Nếu thư mục có replication, cần bảo đảm các nút và đường quản trị liên quan đã được xử lý. Kết nối lại một nút còn bị kiểm soát có thể đưa thay đổi độc hại trở lại.

### 11.2. Bind credential bị lộ

Kiểm tra quyền thật sự của bind account: phạm vi đọc, khả năng ghi, khả năng truy cập dữ liệu nhạy cảm và việc credential có được dùng lại nơi khác không.

Tạo credential mới trên môi trường được tin cậy, cập nhật các consumer hợp lệ và vô hiệu hóa credential cũ. Xác minh mọi instance Keycloak/job liên quan đã được cập nhật.

Nếu bind account có quyền ghi rộng hơn nhu cầu, thu hẹp quyền trong phương án phục hồi. Không thay mật khẩu rồi giữ nguyên một phạm vi quá rộng mà chưa đánh giá.

### 11.3. Mật khẩu người dùng hoặc máy chủ xác thực bị ảnh hưởng

Đánh giá khả năng người tấn công đã đọc, sửa hoặc sử dụng thông tin xác thực. Quy trình đặt lại credential và yêu cầu đăng nhập lại phải dựa trên phạm vi đó cùng chính sách tổ chức.

Không giả định đổi bind password tự thay đổi mật khẩu người dùng. Cũng không giả định LDAP provider luôn giữ bản sao mật khẩu tại Keycloak; hành vi xác thực và lưu trữ phụ thuộc cấu hình.

## 12. Khôi phục nguồn trước khi mở lại trust

Điều kiện phục hồi cần bao phủ hạ tầng, credential và dữ liệu:

1. Đường truy cập đã bị khai thác được xử lý.
2. Quản trị viên và kênh quản trị được xác nhận an toàn.
3. Credential/khóa bị xâm phạm không còn hiệu lực.
4. Máy chủ, replication hoặc dịch vụ liên quan được khôi phục từ trạng thái tin cậy.
5. Dữ liệu danh tính và quyền được đối chiếu, sửa sai.
6. Metadata, endpoint, issuer/entity ID và liên kết được kiểm tra lại.
7. Cơ chế thu thập log không tiếp tục làm lộ bí mật mới.

Nếu chính môi trường quản trị Keycloak cũng bị xâm phạm, khôi phục nguồn ngoài chưa đủ. Cần xử lý tài khoản quản trị, cấu hình, extension và hạ tầng Keycloak trong phạm vi điều tra.

Không dùng tiêu chí “đăng nhập thử thành công” làm điều kiện duy nhất. Một hệ thống bị kiểm soát vẫn có thể cho tài khoản hợp lệ đăng nhập bình thường.

## 13. Mở lại theo phạm vi và kiểm chứng phủ định

Bắt đầu bằng môi trường hoặc nhóm thử nghiệm phù hợp, khi kiến trúc cho phép giới hạn. Xác nhận cả luồng được phép lẫn luồng phải bị từ chối.

| Kiểm tra | Kết quả cần đạt |
|---|---|
| Người dùng hợp lệ từ nguồn đã phục hồi | Đăng nhập và nhận đúng quyền |
| Tài khoản hoặc liên kết độc hại đã loại | Không tạo được quyền ngoài ý muốn |
| Membership đã bị sửa trái phép | Không còn dẫn xuất quyền tại Keycloak/ứng dụng |
| Khóa hoặc bind credential cũ | Bị từ chối trong phạm vi cần loại bỏ |
| Token/phiên nghi ngờ đã xử lý | Kết quả khớp cơ chế thu hồi và cửa sổ còn lại đã ghi nhận |
| Tenant A và B | Không nhận quyền lẫn nhau sau đồng bộ/phục hồi |
| Nhiều nút Keycloak và nguồn ngoài | Cấu hình, dữ liệu và trust nhất quán |
| Luồng fallback/account linking | Không bỏ qua chính sách xác thực hoặc nối sai tài khoản |
| Tác vụ nền và offline access | Chỉ tiếp tục theo quyền và credential đã xác nhận |

Nếu khóa cũ bị loại ở nguồn nhưng một bên nhận vẫn chấp nhận, chưa thể kết luận trust đã được phục hồi đầy đủ. Nếu mapper đã sửa nhưng role cũ còn tồn tại, chưa thể kết luận quyền đã được làm sạch.

## 14. Cô lập tenant và phạm vi ảnh hưởng

Một provider có thể được dùng bởi nhiều realm, client hoặc tenant. Ngược lại, một tenant có thể sử dụng nhiều nguồn danh tính.

Lập sơ đồ phụ thuộc để tránh hai sai lầm:

- Khoanh vùng quá hẹp, bỏ sót nơi cùng tin nguồn bị xâm phạm.
- Phục hồi quá rộng, làm thay đổi những tenant không có cùng cấu hình hoặc yêu cầu.

Trong một realm dùng chung, kiểm tra claim/group tenant và quyền dẫn xuất. Trong nhiều realm, kiểm tra từng quan hệ cấu hình và các API dùng chung. Sự phân tách realm không tự làm các bản sao dữ liệu ở ứng dụng an toàn.

Tài khoản có quan hệ với nhiều nguồn cần được xem xét cẩn thận. Tắt một provider không bảo đảm mọi đường đăng nhập khác của tài khoản đó đều an toàn, cũng không có nghĩa phải xóa mọi quyền hợp lệ từ nguồn độc lập.

## 15. Quan sát trong và sau phục hồi

Theo dõi những tín hiệu liên quan đến giả thuyết và phạm vi:

- Đăng nhập hoặc yêu cầu broker tới provider đang bị hạn chế.
- Tài khoản, liên kết hoặc membership mới bất thường.
- Thay đổi mapper, client, luồng xác thực hoặc quyền quản trị.
- Lỗi đồng bộ, xung đột định danh và tạo người dùng trùng.
- Sử dụng credential cũ hoặc bằng chứng ký bằng khóa đã loại.
- Token và truy cập API có quyền ngoài hồ sơ đã xác nhận.
- Tác vụ nền tiếp tục dùng nguồn hoặc credential chưa cập nhật.

Log cần có cấu trúc, mã tương quan và dữ liệu tối thiểu. Không ghi mật khẩu LDAP, bind secret, token/assertion hoặc toàn bộ hồ sơ người dùng vào log sự cố.

Không chỉ quan sát các lần thất bại. Một chuỗi đăng nhập thành công hoặc quyền quản trị được gán thành công trong giai đoạn bị xâm phạm có thể là bằng chứng quan trọng hơn một lỗi kết nối.

## 16. Hồ sơ quyết định và điều kiện kết thúc

Mỗi biện pháp cần ghi phạm vi, thời điểm hiệu lực và bằng chứng:

```text
Nguồn bị ảnh hưởng:
Khả năng người tấn công đã có:
Realm/client/tenant liên quan:
Dữ liệu và quyền đã dẫn xuất:
Biện pháp khoanh vùng:
Credential/trust đã thay hoặc loại:
Phiên/token đã xử lý:
Các bên đã kiểm chứng:
Rủi ro còn lại và chủ sở hữu:
```

Một sự cố có thể được kết thúc khi nguồn và đường quản trị đã được tái lập tin cậy, các đường tạo quyền trái phép bị chặn, dữ liệu/quyền bị ảnh hưởng được xử lý, và các bên liên quan đã được kiểm chứng theo phạm vi.

Nếu một API còn chấp nhận token cũ trong cửa sổ được đánh giá, ghi rõ điều kiện và biện pháp hạn chế. Nếu còn nguồn hoặc đối tác chưa được kiểm chứng, không mô tả toàn hệ thống là đã phục hồi hoàn toàn.

## 17. Tình huống áp dụng

Một thư mục LDAP dùng chung cho hai tenant bị chiếm quyền quản trị. Người tấn công thêm một tài khoản vào group có thể dẫn xuất quyền vận hành. Keycloak đã đồng bộ group trước khi phát hiện. Sau đó nhóm vận hành đổi bind password và dừng lịch đồng bộ, nhưng tài khoản vẫn có phiên tại Keycloak và token được API chấp nhận.

Hãy trả lời:

1. Vì sao đổi bind password chưa loại bỏ quyền đã được dẫn xuất?
2. Cần đối chiếu những group, role và bản sao quyền nào?
3. Phiên và token phải được xử lý trên những lớp nào?
4. Cần điều kiện gì trước khi bật lại full sync?
5. Vì sao chế độ LDAP chỉ đọc không ngăn trường hợp này?
6. Làm sao xác nhận tenant còn lại không bị ảnh hưởng tương tự?
7. Cần kiểm thử phủ định nào trước khi mở lại truy cập?

Một phương án phù hợp là tiếp tục khoanh vùng nguồn, xác minh và sửa dữ liệu thư mục, gỡ quyền dẫn xuất trái phép theo bằng chứng, xử lý phiên/khả năng làm mới và kiểm chứng API. Đồng bộ chỉ được mở lại từ nguồn đã được xác nhận an toàn, với các mapper và liên kết đã kiểm tra.

## 18. Nguyên tắc ghi nhớ

Khi IdP hoặc LDAP bị xâm phạm, ranh giới tin cậy với nguồn đã thay đổi. Cắt kết nối nguồn là một phần của khoanh vùng, không tự làm sạch tài khoản, liên kết, quyền và token đã được tạo.

Hãy xử lý cả đầu vào danh tính lẫn trạng thái downstream, khôi phục nguồn và kênh quản trị trước khi mở lại trust, rồi kiểm chứng từ phía ứng dụng/API. Bằng chứng đăng nhập thành công phải đi cùng bằng chứng những danh tính và quyền không hợp lệ đã bị từ chối.