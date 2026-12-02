# LDAP injection surface

LDAP (Lightweight Directory Access Protocol) được dùng để tra cứu và quản lý thông tin danh tính trong directory service như user, group, service account và membership. Ứng dụng thường kết nối tới directory để đăng nhập, tìm người dùng, kiểm tra nhóm, phân giải vai trò hoặc đồng bộ danh tính. Khi ứng dụng tạo LDAP filter hoặc Distinguished Name (DN) bằng cách ghép trực tiếp dữ liệu đầu vào, người dùng có thể làm thay đổi cấu trúc truy vấn và khiến directory thực hiện một điều kiện khác với ý định ban đầu.

LDAP injection là lỗi xử lý đầu vào trong đó dữ liệu không tin cậy được diễn giải như một phần cú pháp LDAP. Tùy vị trí dữ liệu được chèn, lỗi có thể làm rộng phạm vi tìm kiếm, thay đổi logic AND/OR, bỏ qua điều kiện xác minh, truy cập thông tin directory hoặc tác động tới thao tác bind và cập nhật đối tượng. Đây là một phần của injection surface vì ứng dụng đưa dữ liệu từ ranh giới tin cậy bên ngoài vào một ngôn ngữ truy vấn có cấu trúc.

Bài học này hướng dẫn cách nhận diện LDAP injection surface, phân biệt filter injection với DN injection, xây dựng truy vấn an toàn, xử lý luồng đăng nhập và kiểm tra membership, giới hạn quyền directory, kiểm thử bằng dữ liệu thử nghiệm và giám sát hoạt động bất thường. Trọng tâm là giữ cố định cấu trúc truy vấn và xử lý dữ liệu đầu vào theo đúng ngữ cảnh LDAP.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích LDAP injection và các vị trí ứng dụng có thể tạo ra lỗi.
- Phân biệt cú pháp LDAP filter theo RFC 4515 với DN string theo RFC 4514.
- Nhận diện nguy cơ khi ghép dữ liệu người dùng vào filter, DN, attribute hoặc search base.
- Thiết kế filter bằng API hoặc builder an toàn và escape assertion value đúng ngữ cảnh.
- Xây dựng luồng xác thực LDAP mà không đặt mật khẩu vào search filter.
- Giới hạn search base, scope, attribute, referral và quyền của bind account.
- Kiểm thử các ký tự đặc biệt và trường hợp injection trong môi trường được duyệt.
- Ghi log, giám sát và quản lý phát hiện LDAP injection trong attack surface inventory.

## 1. LDAP trong kiến trúc ứng dụng

LDAP là giao thức truy cập directory theo mô hình client-server. Directory lưu entry có thuộc tính và định danh. Ứng dụng có thể sử dụng LDAP để tra cứu user, group, thiết bị, tổ chức hoặc cấu hình danh tính.

Một entry thường có Distinguished Name (DN) duy nhất trong cây directory. DN gồm một hoặc nhiều Relative Distinguished Name (RDN), ví dụ:

~~~text
uid=an.nguyen,ou=people,dc=example,dc=com
~~~

Entry có thể chứa các thuộc tính như uid, cn, mail, memberOf hoặc objectClass. Ứng dụng gửi search request với base DN, scope và filter để xác định entry cần tìm.

Một luồng tìm người dùng có thể gồm:

1. Người dùng gửi username tới ứng dụng.
2. Ứng dụng chuẩn hóa định danh theo chính sách.
3. Ứng dụng xây dựng LDAP search filter.
4. Directory trả về entry phù hợp trong search base và scope.
5. Ứng dụng kiểm tra số lượng kết quả và trạng thái tài khoản.
6. Ứng dụng xác minh mật khẩu bằng thao tác bind phù hợp hoặc cơ chế xác thực được cấu hình.
7. Ứng dụng ánh xạ nhóm và quyền theo chính sách.
8. Ứng dụng tạo session hoặc token sau khi xác thực thành công.

Các điểm có thể tạo injection không chỉ nằm ở username. Dữ liệu từ form đăng nhập, tìm kiếm người dùng, bộ lọc nhóm, trang quản trị, API đồng bộ và cấu hình tenant đều có thể tham gia xây dựng filter hoặc DN.

### 1.1. Thành phần và ranh giới tin cậy

| Thành phần | Vai trò | Câu hỏi bảo mật |
|---|---|---|
| Browser/mobile/API client | Gửi username, search term hoặc định danh | Dữ liệu nào do client kiểm soát? |
| Application service | Xây dựng filter và điều phối truy vấn | Có ghép chuỗi trực tiếp vào cú pháp LDAP không? |
| LDAP client library | Mã hóa và gửi request | Có API builder hoặc encoder đúng ngữ cảnh không? |
| Directory server | Lưu entry và thực hiện search/bind | Search base, scope và ACL có bị giới hạn không? |
| Bind account | Danh tính ứng dụng dùng kết nối directory | Quyền có vượt quá nhu cầu đọc hoặc xác thực không? |
| Group/role mapper | Ánh xạ membership thành quyền ứng dụng | Có kiểm tra nguồn và phạm vi group không? |
| Audit/SIEM | Ghi nhận truy vấn và kết quả | Log có làm lộ mật khẩu hoặc dữ liệu danh tính không? |

Dữ liệu từ client phải được xem là không tin cậy ngay cả khi đã được kiểm tra định dạng. Dữ liệu từ directory cũng cần được xử lý an toàn trước khi đưa vào HTML, log, truy vấn khác hoặc hệ thống downstream.

## 2. LDAP filter và cấu trúc truy vấn

LDAP search filter có cú pháp riêng. Các biểu thức được lồng trong dấu ngoặc và có thể kết hợp điều kiện logic.

Ví dụ filter tìm một entry có objectClass là person và uid bằng an.nguyen:

~~~text
(&(objectClass=person)(uid=an.nguyen))
~~~

Các toán tử thường gặp:

| Cú pháp | Ý nghĩa | Ví dụ |
|---|---|---|
| & | AND, tất cả điều kiện con phải đúng | (&(objectClass=person)(active=TRUE)) |
| \| | OR, ít nhất một điều kiện con đúng | Filter OR tìm uid hoặc mail |
| ! | NOT, phủ định điều kiện con | (!(disabled=TRUE)) |
| = | So sánh bằng hoặc presence/substrings tùy giá trị | (uid=an) |
| ~= | So sánh gần đúng theo matching rule | (cn~=Nguyen) |
| >= | So sánh lớn hơn hoặc bằng | (employeeNumber>=100) |
| <= | So sánh nhỏ hơn hoặc bằng | (employeeNumber<=500) |
| * | Wildcard trong assertion value; attr=* kiểm tra thuộc tính tồn tại | (mail=*) |
| := | Extensible match | Phụ thuộc matching rule và schema |

Cấu trúc filter có thể chứa nhiều nhánh lồng nhau. Nếu ứng dụng ghép dữ liệu không tin cậy vào vị trí assertion value mà không escape, ký tự đặc biệt có thể kết thúc giá trị hiện tại hoặc tạo nhánh logic mới.

### 2.1. Filter injection

Giả sử ứng dụng tạo filter bằng cách ghép username:

~~~text
(&(objectClass=person)(uid=INPUT))
~~~

Nếu INPUT được thay bằng một chuỗi có ký tự cú pháp LDAP, filter sau khi ghép có thể mang cấu trúc khác. Ví dụ minh họa trong môi trường thử nghiệm:

~~~text
*)(|(uid=*))
~~~

Dữ liệu đầu vào này có thể đóng assertion hiện tại và thêm điều kiện OR, làm filter trả về nhiều entry hơn dự kiến nếu ứng dụng không escape đúng ngữ cảnh.

Hậu quả phụ thuộc filter ban đầu, search base, ACL directory và cách ứng dụng xử lý kết quả. Một filter bị thay đổi không tự động đồng nghĩa có thể đăng nhập trái phép; cần xem toàn bộ luồng xác thực, số kết quả và bước kiểm tra mật khẩu.

### 2.2. Presence và wildcard

Trong LDAP filter, giá trị * có ý nghĩa wildcard. Filter (uid=*) thường dùng để tìm entry có thuộc tính uid. Nếu input không được escape, một dấu * do người dùng cung cấp có thể biến tìm kiếm bằng chính xác thành tìm kiếm rộng.

Ứng dụng tìm kiếm tên người dùng có thể vô tình chuyển từ “tìm đúng một username” sang “tìm mọi entry có uid”. Điều này có thể gây lộ danh sách người dùng hoặc làm tăng tải directory.

## 3. Các dạng LDAP injection surface

LDAP injection xuất hiện ở bất kỳ vị trí nào dữ liệu không tin cậy được đưa vào cấu trúc truy vấn hoặc định danh directory.

| Vị trí | Ví dụ dữ liệu đầu vào | Rủi ro |
|---|---|---|
| Login search filter | Username hoặc email | Thay đổi điều kiện tìm tài khoản |
| User/group search | Từ khóa tìm kiếm | Mở rộng kết quả hoặc truy cập dữ liệu ngoài dự kiến |
| Group membership filter | Group name hoặc user DN | Thay đổi điều kiện kiểm tra membership |
| DN construction | Username, OU hoặc tenant name | Thay đổi RDN hoặc vị trí entry |
| Bind identity | DN do client gửi | Ứng dụng bind tới danh tính khác với dự kiến |
| Attribute selection | Tên thuộc tính từ request | Truy vấn trường ngoài danh sách cho phép |
| Search base/scope | OU, DN hoặc phạm vi do client chọn | Mở rộng vùng directory được truy cập |
| Admin directory tools | Bộ lọc động trong giao diện quản trị | Truy cập hoặc thay đổi entry ngoài phạm vi |
| Sync/import job | Dữ liệu từ file hoặc hệ thống ngoài | Tạo filter hoặc DN từ dữ liệu không tin cậy |

Không phải mọi vị trí đều xử lý theo cùng một quy tắc. Assertion value trong filter, thành phần giá trị RDN trong DN, tên attribute và search base có cú pháp cũng như chính sách riêng.

## 4. Phân biệt LDAP filter escaping và DN escaping

Đây là điểm quan trọng nhất khi xây dựng biện pháp phòng ngừa. LDAP filter và DN là hai ngữ cảnh cú pháp khác nhau. Một chuỗi được escape đúng cho filter không mặc nhiên an toàn khi dùng làm DN, và ngược lại.

### 4.1. Escape assertion value trong LDAP filter

RFC 4515 quy định cách biểu diễn các octet đặc biệt trong assertion value. Các ký tự cần escape tối thiểu gồm:

| Ký tự đầu vào | Biểu diễn escape trong filter |
|---|---|
| Dấu sao * | \2a |
| Dấu ngoặc mở ( | \28 |
| Dấu ngoặc đóng ) | \29 |
| Dấu gạch chéo ngược \ | \5c |
| Byte NUL | \00 |

Ví dụ, nếu người dùng thực sự muốn tìm username có ký tự *, ứng dụng phải biểu diễn dấu đó như dữ liệu literal, không để nó trở thành wildcard. Việc escape phải được thực hiện bằng thư viện LDAP đáng tin cậy hoặc encoder tuân thủ RFC 4515.

Không tự viết hàm escape đơn giản chỉ thay một vài ký tự nếu chưa xử lý encoding, byte NUL và dữ liệu Unicode đúng cách. Cũng không escape hai lần: double-escaping có thể làm giá trị được tìm khác với dữ liệu người dùng nhập.

### 4.2. Escape thành phần DN

DN theo RFC 4514 có quy tắc riêng. Khi một giá trị được đưa vào RDN, các ký tự như dấu phẩy, dấu cộng, dấu ngoặc kép, dấu gạch chéo ngược, dấu nhỏ hơn, dấu lớn hơn, dấu chấm phẩy và dấu bằng có thể cần escape. Dấu # ở đầu và khoảng trắng ở đầu hoặc cuối cũng cần xử lý theo quy tắc DN; NUL được biểu diễn bằng escape dạng hex.

Ví dụ DN có RDN chứa dấu phẩy trong giá trị:

~~~text
cn=Nguyen\, An,ou=people,dc=example,dc=com
~~~

Dùng API tạo DN/RDN từ các thành phần thay vì ghép chuỗi DN bằng input. Không dùng filter encoder để escape DN.

### 4.3. Không dùng một encoder cho mọi ngữ cảnh

| Dữ liệu sẽ được đưa vào | Cách xử lý |
|---|---|
| Assertion value của LDAP filter | RFC 4515 filter escaping hoặc filter builder |
| Giá trị thành phần RDN trong DN | RFC 4514 DN/RDN escaping hoặc DN builder |
| Attribute description | Allowlist schema; không xem là value để escape |
| Filter operator | Chọn từ hằng số hoặc enum được kiểm soát |
| Search base | Cấu hình tin cậy hoặc danh sách DN được phê duyệt |
| URL, HTML hoặc SQL downstream | Dùng encoder riêng theo ngữ cảnh đích |

Escaping chỉ bảo vệ vị trí dữ liệu cụ thể. Nó không làm cho attribute name, operator, search base hay toàn bộ filter trở nên an toàn nếu các thành phần cấu trúc khác vẫn do người dùng kiểm soát.

## 5. Xây dựng LDAP filter an toàn

Nguyên tắc chính là giữ cố định cấu trúc filter và đưa dữ liệu không tin cậy vào đúng vị trí assertion value bằng API có hiểu cú pháp LDAP.

### 5.1. Tránh ghép chuỗi trực tiếp

Ví dụ thiết kế không an toàn:

~~~text
filter = "(&(objectClass=person)(uid=" + userInput + "))"
~~~

Cách này cho phép dữ liệu người dùng ảnh hưởng tới cú pháp filter. Chỉ kiểm tra rằng input không rỗng hoặc có định dạng username không đủ để ngăn mọi ký tự đặc biệt.

Thiết kế an toàn hơn:

~~~text
filter = ldapFilterBuilder.and(
    ldapFilterBuilder.equal("objectClass", "person"),
    ldapFilterBuilder.equal("uid", userInput)
)
~~~

Tên API ở ví dụ mang tính minh họa. Hãy dùng filter builder hoặc encoder được thư viện LDAP của nền tảng hỗ trợ và xác minh cách nó xử lý assertion value.

### 5.2. Giữ cố định cấu trúc và toán tử

Các thành phần sau nên được kiểm soát bởi mã nguồn hoặc cấu hình tin cậy:

- Attribute được phép tìm kiếm.
- Toán tử so sánh.
- Các nhánh AND/OR/NOT.
- Object class bắt buộc.
- Search base và search scope.
- Điều kiện tenant hoặc OU.
- Giới hạn số kết quả.

Nếu ứng dụng hỗ trợ tìm kiếm theo nhiều trường, ánh xạ lựa chọn của người dùng sang danh sách attribute được cho phép. Không nối trực tiếp tên field từ query parameter vào filter.

### 5.3. Validate và normalize theo nghiệp vụ

Validation giúp từ chối input không phù hợp với định dạng username, email hoặc mã nhân viên. Tuy nhiên, validation không thay thế escaping. Có thể có tên hợp lệ chứa ký tự cần escape trong filter hoặc DN.

Chỉ normalize theo quy tắc nghiệp vụ rõ ràng, ví dụ chuẩn hóa email domain hoặc quy tắc chữ hoa/thường nếu directory áp dụng. Không tự ý xóa ký tự đặc biệt để “chống injection”, vì việc đó có thể thay đổi danh tính, tạo va chạm hoặc làm ứng dụng tìm nhầm entry.

## 6. Bảo vệ luồng xác thực LDAP

Một lỗi thường gặp là đưa cả username và password vào LDAP search filter. Thiết kế này không cần thiết và làm tăng nguy cơ injection cũng như xử lý sai thông tin xác thực.

### 6.1. Luồng xác thực khuyến nghị

Một mô hình thường dùng:

1. Nhận username qua HTTPS.
2. Chuẩn hóa username theo chính sách định danh.
3. Tạo filter tìm người dùng với assertion value được escape đúng ngữ cảnh.
4. Giới hạn search base và scope trong vùng user được phép.
5. Thực hiện search bằng bind account chỉ đọc.
6. Kiểm tra kết quả có đúng một entry phù hợp; xử lý trường hợp không có hoặc nhiều kết quả theo chính sách.
7. Lấy DN từ entry đã được directory trả về và xác minh thuộc search base dự kiến.
8. Thực hiện bind xác thực bằng DN đã xác minh và mật khẩu do người dùng cung cấp.
9. Nếu bind thành công, kiểm tra trạng thái tài khoản, group và policy.
10. Tạo session hoặc token theo quy trình xác thực của ứng dụng.

Không đưa password vào LDAP filter, query string, log hoặc metadata. Không dùng giá trị DN do client gửi để bind trực tiếp nếu ứng dụng có thể tìm DN từ directory theo một định danh đã xác minh.

### 6.2. Vì sao cần kiểm tra đúng một entry?

Nếu filter bị mở rộng hoặc dữ liệu directory không duy nhất, search có thể trả về nhiều entry. Ứng dụng cần xử lý rõ ràng thay vì chọn tùy tiện kết quả đầu tiên. Với luồng đăng nhập, một định danh ánh xạ tới nhiều tài khoản có thể dẫn tới xác thực nhầm người dùng.

Đặt giới hạn kết quả nhỏ, thường chỉ cần phát hiện 0, 1 hoặc nhiều hơn 1 entry. Không để kết quả nhiều entry trở thành lý do chọn một tài khoản bất kỳ.

### 6.3. Không dùng mật khẩu làm điều kiện tìm kiếm

Filter kiểu tìm entry theo uid và password attribute thường là thiết kế không phù hợp. Mật khẩu trong directory có thể được lưu dưới dạng hash hoặc cơ chế đặc thù; ứng dụng không nên tự đọc hoặc so sánh password attribute. Dùng thao tác bind hoặc cơ chế xác thực được directory hỗ trợ để xác minh mật khẩu.

## 7. Bảo vệ DN và bind identity

DN xác định entry trong cây directory. Nếu ứng dụng tạo DN từ input, ký tự phân cách có thể thay đổi cấu trúc RDN hoặc trỏ tới nhánh khác.

Ví dụ rủi ro là ghép username vào một DN template:

~~~text
userDn = "uid=" + userInput + ",ou=people,dc=example,dc=com"
~~~

Nếu userInput chứa ký tự DN có ý nghĩa cú pháp và không được escape, DN kết quả có thể khác dự kiến.

Biện pháp:

- Dùng DN/RDN builder của thư viện LDAP.
- Escape giá trị theo RFC 4514 khi thực sự cần tạo RDN từ input.
- Giữ OU, DC và các thành phần cấu trúc từ cấu hình tin cậy.
- Không nhận nguyên DN từ client nếu không có yêu cầu nghiệp vụ và kiểm soát chặt.
- Nếu nhận DN, parse và kiểm tra DN nằm trong subtree được phép.
- Lấy DN từ directory search đã xác minh khi có thể.
- Không dùng filter escaping cho DN.

Bind account của ứng dụng cũng cần được tách biệt. Tài khoản dùng tìm user nên có quyền đọc tối thiểu; thao tác quản trị hoặc cập nhật directory nên dùng danh tính và luồng phê duyệt riêng.

## 8. Attribute, search base và search scope

Một số injection không đến từ assertion value mà từ cấu trúc truy vấn do ứng dụng cho phép client điều khiển.

### 8.1. Attribute allowlist

Attribute description là một phần cú pháp filter. Không nên cho người dùng truyền tùy ý tên thuộc tính, ví dụ uid, mail, memberOf hoặc attribute đặc quyền. Hãy ánh xạ lựa chọn giao diện sang enum hoặc allowlist phía server.

Nếu cần hỗ trợ tìm nhiều thuộc tính, xây dựng các nhánh filter cố định từ danh sách đã được phê duyệt. Không nối chuỗi tên thuộc tính từ request.

### 8.2. Search base

Search base xác định điểm gốc của cây directory để bắt đầu tìm kiếm. Nếu client có thể thay đổi base DN, họ có thể khiến ứng dụng tìm trong OU hoặc subtree ngoài phạm vi dự kiến.

Dùng base DN từ cấu hình tin cậy theo tenant hoặc ứng dụng. Nếu nghiệp vụ cần chọn OU, ánh xạ mã OU sang DN đã đăng ký; không chấp nhận DN tự do.

### 8.3. Search scope

LDAP search thường hỗ trợ các scope như:

- Base: chỉ tìm entry được chỉ định làm base.
- One-level: tìm các entry con trực tiếp.
- Subtree: tìm trong toàn bộ subtree bên dưới base.

Chọn scope hẹp nhất đáp ứng nghiệp vụ. Subtree search có thể trả nhiều dữ liệu và tạo tải cao hơn. Không cho client tự chọn scope nếu không có yêu cầu được đánh giá.

### 8.4. Attribute projection và giới hạn kết quả

Chỉ yêu cầu các attribute cần thiết. Tránh lấy password-related attribute, secret hoặc dữ liệu cá nhân không phục vụ mục đích. Đặt size limit, time limit và paging controls phù hợp; kiểm tra kết quả partial hoặc referral thay vì giả định truy vấn đã hoàn tất đầy đủ.

## 9. Quyền của LDAP bind account

Ngay cả khi filter được xây dựng an toàn, bind account quá quyền có thể làm tăng hậu quả của lỗi ứng dụng.

Nguyên tắc:

- Dùng service account riêng cho từng ứng dụng hoặc workload khi phù hợp.
- Cấp quyền đọc đúng subtree và attribute cần thiết.
- Tách danh tính đọc directory khỏi danh tính thay đổi dữ liệu.
- Không dùng domain administrator hoặc directory superuser cho truy vấn ứng dụng thông thường.
- Bảo vệ mật khẩu bind account trong secret manager.
- Dùng TLS để bảo vệ kết nối LDAP; xác minh chứng thư server.
- Xoay vòng credential và audit thay đổi quyền.
- Giới hạn truy cập mạng tới directory từ các workload được phép.

Nếu ứng dụng cần tạo, sửa hoặc xóa entry, dùng luồng ghi riêng với validation, authorization, audit và phê duyệt phù hợp. Không cấp quyền ghi chỉ vì ứng dụng đã có quyền tìm kiếm.

## 10. Referral, alias và nhiều directory

LDAP referral có thể chuyển client tới server khác. Nếu ứng dụng tự động theo referral, truy vấn có thể rời khỏi directory hoặc máy chủ ban đầu. Điều này ảnh hưởng đến ranh giới tin cậy, thông tin xác thực được gửi và phạm vi dữ liệu.

Cần:

- Xác định referral có được phép theo kiến trúc không.
- Chỉ cho phép referral tới server/namespace đã tin cậy.
- Không chuyển credential tới host ngoài allowlist.
- Xác minh TLS và chứng thư của directory đích.
- Ghi nhận referral được theo dõi hoặc bị từ chối.
- Kiểm tra hành vi thư viện khi gặp referral, alias và partial result.

Với nhiều tenant hoặc nhiều LDAP forest, xác định rõ issuer/directory tương ứng với tenant. Không cho người dùng tự chọn host LDAP hoặc referral target qua request.

## 11. LDAP injection và các thao tác cập nhật directory

LDAP injection thường được thảo luận trong bối cảnh search filter, nhưng ứng dụng cũng có thể tạo DN hoặc điều kiện cập nhật từ dữ liệu không tin cậy. Những thao tác ghi cần được kiểm soát chặt hơn vì có thể thay đổi danh tính và membership.

Ví dụ rủi ro:

- Thay đổi DN mục tiêu khi ứng dụng ghép chuỗi từ input.
- Cập nhật membership dựa trên filter động không giới hạn.
- Chọn attribute cần sửa từ request mà không có allowlist.
- Dùng DN do client gửi để xóa hoặc sửa entry.
- Dùng quyền bind account đọc để thực hiện thao tác ghi thông qua một đường code khác có quyền rộng.

Biện pháp:

- Tách API đọc và ghi theo mục đích.
- Xác định entry mục tiêu bằng ID nội bộ hoặc DN đã được xác minh.
- Allowlist attribute có thể cập nhật và kiểm tra kiểu dữ liệu.
- Kiểm tra authorization trên đối tượng và tenant trước thao tác.
- Dùng quyền directory tối thiểu cho từng hành động.
- Ghi audit trước/sau thay đổi theo chính sách.
- Có quy trình rollback hoặc khôi phục cho thao tác nhạy cảm.

## 12. Tác động của LDAP injection

Mức độ tác động phụ thuộc cấu trúc filter, quyền bind account, directory ACL và cách ứng dụng sử dụng kết quả.

| Tác động | Điều kiện thường gặp | Hậu quả |
|---|---|---|
| Authentication bypass | Filter xác thực bị thay đổi và logic ứng dụng tin kết quả search | Đăng nhập sai danh tính hoặc bỏ qua điều kiện |
| Account enumeration | Search filter bị mở rộng hoặc lỗi tiết lộ kết quả | Lộ danh sách người dùng |
| Directory data exposure | Search base rộng, filter bị sửa và bind account có quyền đọc | Lộ thuộc tính hoặc thông tin nhóm |
| Authorization bypass | Membership filter bị thay đổi hoặc kiểm tra group sai | Cấp quyền không phù hợp |
| Privilege escalation | Kết quả group/role bị thao túng và ứng dụng tin cậy | Tăng quyền trong ứng dụng |
| Denial of service | Filter quá rộng hoặc truy vấn tốn tài nguyên | Directory hoặc ứng dụng bị quá tải |
| Directory modification | DN hoặc mục tiêu ghi bị kiểm soát và bind account có quyền ghi | Thay đổi hoặc xóa entry |

Không kết luận rằng mọi LDAP injection đều dẫn tới authentication bypass. Cần kiểm tra cách ứng dụng xử lý 0/1/nhiều kết quả, bind, group mapping và session creation. Phạm vi dữ liệu directory cũng phụ thuộc ACL ở server.

## 13. Phòng ngừa theo lớp

Một thiết kế tốt kết hợp kiểm soát tại ứng dụng, thư viện, directory và vận hành.

### 13.1. Tại ứng dụng

- Dùng filter builder hoặc encoder tuân thủ RFC 4515.
- Dùng DN/RDN builder tuân thủ RFC 4514.
- Không ghép trực tiếp input vào filter hoặc DN.
- Giữ attribute, operator, base DN và scope trong cấu hình/allowlist.
- Không đưa password vào filter.
- Kiểm tra số lượng kết quả và trạng thái entry.
- Kiểm tra authorization trước khi dùng dữ liệu directory để cấp quyền.
- Không trả lỗi LDAP thô cho client.

### 13.2. Tại thư viện và runtime

- Dùng LDAP client library được duy trì và cập nhật.
- Chọn API phân biệt assertion value, filter, DN và attribute.
- Kiểm tra encoder có đúng ngữ cảnh và encoding không.
- Bật xác minh TLS certificate.
- Cấu hình timeout, size limit và referral policy.
- Không tự viết parser hoặc encoder LDAP nếu thư viện đã có chức năng phù hợp.

### 13.3. Tại directory

- Áp dụng ACL theo subtree và attribute.
- Tách service account đọc và ghi.
- Giới hạn quyền bind account.
- Bật audit truy cập và thay đổi nhạy cảm.
- Giới hạn kết nối mạng tới LDAP server.
- Theo dõi truy vấn rộng hoặc bất thường.
- Dùng TLS và chính sách xác thực phù hợp.

### 13.4. Tại quy trình phát triển

- Có code review cho mọi vị trí xây dựng filter/DN.
- Thêm test với ký tự đặc biệt và input có cấu trúc.
- Dùng dữ liệu directory thử nghiệm có thể kiểm soát.
- Quét dependency và cập nhật LDAP client library.
- Đưa LDAP endpoint và directory dependency vào attack surface inventory.
- Rà soát lại khi thay schema, OU, tenant mapping hoặc Identity Provider.

## 14. Xử lý lỗi và tránh rò rỉ thông tin

LDAP server có thể trả về lỗi cú pháp, lỗi bind, referral, timeout, size limit hoặc insufficient access. Không nên chuyển nguyên thông báo lỗi cho client vì có thể tiết lộ server, DN, schema, base DN hoặc chi tiết cấu hình.

Thiết kế phản hồi:

- Với đăng nhập thất bại, dùng thông báo chung không phân biệt tài khoản tồn tại hoặc không tồn tại.
- Với tìm kiếm, trả kết quả theo hợp đồng API và không lộ filter nội bộ.
- Với lỗi hệ thống, dùng mã tương quan để hỗ trợ điều tra.
- Ghi nguyên nhân kỹ thuật trong log nội bộ có kiểm soát quyền.
- Không ghi password, bind credential hoặc dữ liệu nhạy cảm.
- Không đưa raw filter chứa thông tin cá nhân vào log mặc định.

Không bắt lỗi LDAP rồi trả về danh sách rỗng nếu điều đó khiến ứng dụng hiểu nhầm lỗi directory là “không tìm thấy user” hoặc làm bỏ qua bước kiểm soát. Phân biệt rõ lỗi xác thực, lỗi truy vấn, timeout và lỗi hạ tầng.

## 15. Kiểm thử LDAP injection trong phạm vi được duyệt

Kiểm thử cần dùng ứng dụng, directory, tài khoản và entry tổng hợp được phê duyệt. Không thử payload trên directory production hoặc dữ liệu người dùng thật khi chưa có phạm vi riêng. Mục tiêu là xác minh input luôn được coi là dữ liệu và không thay đổi cấu trúc filter hoặc DN.

### 15.1. Bộ ký tự cần kiểm tra

Với filter assertion value, kiểm tra các ký tự đặc biệt như:

- Dấu sao *.
- Ngoặc mở ( và ngoặc đóng ).
- Dấu gạch chéo ngược.
- Byte NUL.
- Chuỗi Unicode và ký tự ngoài ASCII.
- Chuỗi chứa nhiều ký tự đặc biệt liên tiếp.

Với DN/RDN, kiểm tra dấu phẩy, dấu cộng, dấu ngoặc kép, dấu gạch chéo ngược, dấu nhỏ hơn, dấu lớn hơn, dấu chấm phẩy, dấu bằng, dấu # ở đầu và khoảng trắng ở đầu/cuối.

### 15.2. Kịch bản kiểm thử

- Tìm username chứa dấu sao literal và xác minh chỉ entry khớp chính xác được trả về.
- Gửi chuỗi chứa ngoặc và OR syntax trong trường username thử nghiệm; xác minh filter structure không đổi.
- Kiểm tra input có dấu gạch chéo ngược không tạo escape sequence ngoài dự kiến.
- Tạo entry thử nghiệm có ký tự đặc biệt trong RDN và xác minh DN builder lưu/tra cứu đúng.
- Thử tên attribute ngoài allowlist và xác minh request bị từ chối.
- Thử search base hoặc scope không được phép và xác minh server bỏ qua hoặc từ chối lựa chọn từ client.
- Kiểm tra login search trả về 0, 1 và nhiều entry theo đúng chính sách.
- Xác minh password không xuất hiện trong filter log hoặc application log.
- Kiểm tra tài khoản bind chỉ đọc không thể sửa hoặc xóa entry.
- Xác minh timeout và size limit ngăn truy vấn quá rộng.

### 15.3. Tiêu chí đạt

- Filter được tạo từ cấu trúc cố định và assertion value được escape đúng.
- Input không thể thêm nhánh AND/OR/NOT hoặc thay operator.
- DN được tạo bằng builder hoặc escape theo RFC 4514.
- Attribute, base DN và scope chỉ nhận giá trị được phép.
- Kết quả nhiều entry không dẫn tới chọn tài khoản tùy tiện.
- Directory ACL và bind account giới hạn được dữ liệu trả về.
- Log không chứa mật khẩu hoặc credential.
- Các trường hợp lỗi được xử lý an toàn và có thể truy vết.

Dừng kiểm thử nếu truy vấn đi ra directory ngoài scope, tác động tới entry thật, tải directory tăng bất thường hoặc xuất hiện thay đổi dữ liệu không dự kiến. Lưu request ID, môi trường, kết quả và thông báo đầu mối theo Rules of Engagement.

## 16. Ví dụ: tìm người dùng trong directory

Một cổng nhân sự cho phép nhân viên đăng nhập bằng username. Ứng dụng dùng LDAP để tìm entry trong OU people và xác thực bằng bind.

Thiết kế tham chiếu:

| Bước | Xử lý | Kiểm soát |
|---|---|---|
| Nhận username | Đọc từ request HTTPS | Không ghi password hoặc credential vào log |
| Chuẩn hóa | Áp dụng quy tắc định danh đã công bố | Không xóa ký tự tùy tiện |
| Tạo filter | objectClass cố định và uid là assertion value | Dùng RFC 4515 encoder hoặc filter builder |
| Search | Base DN lấy từ cấu hình, scope one-level/subtree đã duyệt | Size/time limit, bind account chỉ đọc |
| Kiểm tra kết quả | Yêu cầu đúng một entry | Không chọn tùy tiện khi nhiều kết quả |
| Xác minh DN | Lấy DN từ entry directory và kiểm tra subtree | Không dùng DN tự do từ client |
| Bind | Dùng DN đã xác minh và password người dùng | TLS, không đưa password vào filter |
| Cấp phiên | Tạo session mới sau khi xác thực và policy pass | Session rotation, audit và MFA nếu yêu cầu |

Filter logic mong muốn:

~~~text
(&(objectClass=person)(uid=<escaped-username>))
~~~

Phần escaped-username là giá trị đã được mã hóa theo RFC 4515 bởi thư viện phù hợp. Dấu ngoặc và các điều kiện bên ngoài do ứng dụng kiểm soát; không đưa toàn bộ filter do client gửi vào directory.

Nếu username thử nghiệm chứa chuỗi có wildcard hoặc dấu ngoặc, server phải tìm giá trị literal theo chính sách hoặc từ chối input do validation nghiệp vụ. Nó không được thay đổi cấu trúc filter.

## 17. Mẫu hồ sơ kiểm soát LDAP

YAML sau minh họa cách ghi nhận một luồng tìm user và xác thực LDAP. Các giá trị cần thay bằng cấu hình đã được xác minh trong hệ thống thực tế.

~~~yaml
ldap_integration:
  id: employee-directory-login
  application:
    owner: identity_application_team
    environment: production
  directory:
    endpoint: ldaps://directory.example.internal
    tls_certificate_validation: required
    search_base: ou=people,dc=example,dc=com
    search_scope: one_level
    referrals: disabled
  query:
    filter_builder: approved_ldap_library
    filter_rfc: "4515"
    dn_builder: approved_ldap_library
    dn_rfc: "4514"
    user_attribute: uid
    attribute_allowlist:
      - uid
      - mail
      - cn
    client_controls:
      filter_structure: forbidden
      attribute_name: allowlist_only
      search_base: server_configured
      search_scope: server_configured
  authentication:
    lookup_by_username: true
    password_in_filter: false
    bind_using_verified_entry_dn: true
    require_single_search_result: true
  service_identity:
    account: app_directory_reader
    read_only: true
    allowed_subtree: ou=people,dc=example,dc=com
  limits:
    size_limit: policy_defined
    time_limit_seconds: policy_defined
    connection_timeout_seconds: policy_defined
  logging:
    log_password: false
    log_bind_secret: false
    log_raw_filter: false
    record_result_count: true
    record_correlation_id: true
  review:
    last_verified: "2026-11-28"
    test_suite: ldap-injection-regression
~~~

Tên endpoint, base DN, scope, attribute và giới hạn trong ví dụ chỉ mang tính minh họa. Cần xác minh schema directory, quy tắc phân quyền, thư viện LDAP và yêu cầu vận hành trước khi áp dụng.

## 18. Giám sát và chỉ số

Giám sát LDAP injection cần kết hợp log ứng dụng, audit directory và dữ liệu từ gateway. Không nên chỉ tìm chuỗi ký tự đáng ngờ vì người dùng hợp lệ cũng có thể có ký tự đặc biệt trong tên hoặc dữ liệu.

| Chỉ số | Điều cần quan sát |
|---|---|
| LDAP search volume | Số truy vấn theo ứng dụng, bind account và thời gian |
| Search result count | Số entry trả về và thay đổi bất thường |
| Broad search rate | Tỷ lệ truy vấn trả số lượng entry lớn hơn baseline |
| Invalid filter errors | Số lỗi cú pháp filter hoặc request bất thường |
| Search latency | Thời gian truy vấn và thay đổi tải directory |
| Out-of-scope base attempts | Yêu cầu tìm ngoài search base được phép |
| Attribute access anomalies | Truy vấn attribute nhạy cảm hoặc ngoài allowlist |
| Bind failure rate | Lỗi xác thực và xu hướng bất thường |
| Directory write events | Thay đổi entry, group hoặc membership từ service account |
| Bind account privilege drift | Thay đổi quyền của tài khoản ứng dụng |
| LDAP TLS compliance | Tỷ lệ kết nối dùng TLS và xác minh chứng thư |
| Audit completeness | Tỷ lệ truy vấn quan trọng có correlation ID và kết quả |

Cần xây dựng baseline theo ứng dụng, nhóm người dùng và lịch vận hành. Một tác vụ đồng bộ theo lịch có thể tạo nhiều truy vấn hợp lệ; cần đối chiếu lịch job và service identity trước khi cảnh báo.

## 19. Sai lầm thường gặp

**Ghép username trực tiếp vào LDAP filter.** Ký tự đặc biệt có thể thay đổi cấu trúc truy vấn. Dùng filter builder hoặc RFC 4515 escaping.

**Dùng filter escaping cho DN.** Filter và DN có quy tắc khác nhau. Dùng DN/RDN builder theo RFC 4514.

**Escape toàn bộ filter do client gửi.** Escaping một chuỗi filter tùy ý không tạo ra cấu trúc truy vấn an toàn. Ứng dụng phải kiểm soát cấu trúc và chỉ nhận value ở vị trí được định nghĩa.

**Chỉ validation mà không escaping.** Validation định dạng không thay thế xử lý cú pháp theo ngữ cảnh.

**Cho client chọn attribute, operator hoặc search base.** Các thành phần cấu trúc này có thể làm mở rộng phạm vi. Dùng allowlist và cấu hình phía server.

**Đưa password vào filter.** Mật khẩu không nên được tìm bằng search filter. Dùng bind hoặc cơ chế xác thực được directory hỗ trợ.

**Chọn entry đầu tiên khi có nhiều kết quả.** Có thể xác thực nhầm tài khoản. Kiểm tra uniqueness và xử lý kết quả nhiều entry theo hướng từ chối an toàn.

**Dùng bind account có quyền quản trị.** Một lỗi injection có thể làm lộ hoặc thay đổi nhiều dữ liệu. Dùng quyền tối thiểu và tách đọc/ghi.

**Theo referral mà không kiểm tra.** Credential hoặc truy vấn có thể được chuyển tới directory ngoài ranh giới tin cậy. Kiểm soát referral target và TLS.

**Trả lỗi LDAP thô cho client.** Thông báo có thể tiết lộ DN, schema, server và cấu hình. Dùng phản hồi chung, log nội bộ có kiểm soát.

**Chỉ kiểm thử dấu sao.** Ngoặc, backslash, NUL, Unicode và DN separator cũng cần được kiểm tra trong đúng ngữ cảnh.

**Không kiểm tra tác động sau khi sửa.** Một filter an toàn vẫn có thể trả nhiều dữ liệu do search base hoặc ACL rộng. Kiểm tra kết quả, quyền và giới hạn directory.

## 20. Quy trình rà soát LDAP injection surface

Một vòng rà soát có thể thực hiện theo trình tự:

1. Liệt kê mọi ứng dụng, API, job và công cụ quản trị kết nối tới LDAP.
2. Tìm các vị trí xây dựng filter, DN, bind identity, attribute, base DN và scope.
3. Vẽ luồng dữ liệu từ client hoặc nguồn import tới LDAP client library và directory server.
4. Phân loại từng giá trị theo ngữ cảnh: filter assertion, DN/RDN, attribute hoặc cấu trúc truy vấn.
5. Xác minh filter builder và DN builder tuân thủ đúng chuẩn; loại bỏ ghép chuỗi trực tiếp.
6. Kiểm tra login flow không đưa password vào filter và yêu cầu kết quả tìm đúng một entry.
7. Rà soát search base, scope, referral, attribute projection và query limits.
8. Kiểm tra quyền bind account, TLS, secret storage và directory ACL.
9. Thực hiện test với ký tự đặc biệt, Unicode, nhiều kết quả và lỗi directory trong môi trường được duyệt.
10. Kiểm tra log, cảnh báo, search volume và thay đổi quyền service account.
11. Ghi phát hiện, bằng chứng, Owner, mức ưu tiên và thời hạn khắc phục.
12. Kiểm tra lại sau khi sửa và cập nhật attack surface inventory.

Mỗi tích hợp LDAP cần có chủ sở hữu, directory endpoint, base DN, scope, filter builder, DN builder, attribute allowlist, bind account, quyền ACL, timeout, referral policy và bằng chứng kiểm thử. Khi các thông tin này được duy trì cùng inventory, tổ chức có thể nhận diện nơi dữ liệu không tin cậy đi vào cú pháp LDAP và ưu tiên gia cố đúng ranh giới.

## Kết luận

LDAP injection xảy ra khi dữ liệu không tin cậy làm thay đổi cú pháp filter hoặc DN mà ứng dụng gửi tới directory. Phòng ngừa cần phân biệt đúng ngữ cảnh RFC 4515 và RFC 4514, dùng filter/DN builder đáng tin cậy, giữ cố định attribute, operator, search base và scope, không đưa mật khẩu vào filter, kiểm tra số lượng kết quả và giới hạn quyền bind account. Kiểm thử phải bao gồm ký tự đặc biệt trong cả filter lẫn DN, đồng thời xác minh log và directory ACL. Khi mọi điểm xây dựng truy vấn LDAP được kiểm kê và kiểm soát, tổ chức có thể giảm nguy cơ lộ directory data, bỏ qua xác thực và cấp quyền sai.
