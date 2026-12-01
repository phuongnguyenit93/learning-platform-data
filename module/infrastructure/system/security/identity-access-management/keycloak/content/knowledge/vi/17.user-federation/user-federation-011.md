# Xử lý trùng danh tính hoặc thay đổi định danh thư mục

Trong user federation, lỗi trùng danh tính không chỉ là việc hai hàng dữ liệu có cùng email. Nó có thể khiến người dùng không đăng nhập được, mất liên kết với dữ liệu ứng dụng hoặc được gán vào tài khoản của người khác. Rủi ro cao hơn khi tổ chức di chuyển LDAP, hợp nhất Active Directory hoặc thay cách xác định người dùng.

Muốn xử lý đúng, cần phân biệt con người ngoài đời, đối tượng trong thư mục, tài khoản Keycloak và định danh mà ứng dụng nhận được. Các lớp này có liên quan nhưng không đồng nhất. Trùng một thuộc tính không đủ chứng minh hai tài khoản thuộc cùng một người; đổi một tên đăng nhập cũng không nhất thiết tạo ra một người dùng mới.

Bài học trình bày cách điều tra xung đột, lựa chọn định danh ổn định và di chuyển liên kết có kiểm soát trong hệ thống Keycloak. Các nguyên tắc áp dụng cho nền tảng quản lý danh tính nói chung, không phụ thuộc ngôn ngữ hay framework của ứng dụng.

## 1. Bốn câu hỏi phải tách riêng

Khi xuất hiện hai tài khoản có vẻ giống nhau, cần trả lời bốn câu hỏi:

1. **Có phải cùng một người không?** Đây là câu hỏi nghiệp vụ và quản trị danh tính.
2. **Có phải cùng một đối tượng thư mục không?** Cần xem định danh ổn định do nguồn thư mục cấp.
3. **Có phải cùng một tài khoản Keycloak không?** Cần xem ID của bản ghi trong realm và liên kết federation.
4. **Ứng dụng có nhận ra cùng một chủ thể không?** Cần xem định danh giao thức và cách ứng dụng lưu quan hệ với dữ liệu.

Ví dụ, nhân viên Lan đổi họ sau khi kết hôn. Email và tên đăng nhập đều thay đổi, nhưng đối tượng LDAP và tài khoản Keycloak có thể vẫn là một. Ngược lại, email `sales@example.org` có thể được giao lần lượt cho nhiều người; email giống nhau không chứng minh đó là cùng danh tính.

Cách xử lý cần dựa trên bốn câu trả lời này. Nếu chỉ sửa tên để hết báo lỗi, vấn đề liên kết với ứng dụng có thể vẫn còn.

## 2. Các loại định danh trong một hệ thống federation

| Lớp | Ví dụ | Ý nghĩa | Điều cần lưu ý |
|---|---|---|---|
| Hồ sơ nghiệp vụ | Mã nhân sự hoặc mã cộng tác viên | Liên hệ tài khoản với thực thể nghiệp vụ | Chỉ đáng tin nếu có quy tắc cấp, tính duy nhất và vòng đời rõ ràng |
| Đối tượng LDAP | `entryUUID`, `objectGUID` | Nhận diện một đối tượng trong nguồn thư mục | Có thể khác khi đối tượng bị xóa tạo lại hoặc di chuyển sang hệ thống mới |
| Vị trí trong LDAP | Distinguished Name, thường gọi là DN | Địa chỉ đối tượng trong cây thư mục | Có thể thay đổi khi đổi tên hoặc chuyển OU |
| Tên đăng nhập | `uid`, `sAMAccountName`, UPN hoặc giá trị được ánh xạ | Giá trị người dùng nhập và provider dùng để tìm kiếm | Có thể thay đổi, được tái cấp hoặc có quy tắc chuẩn hóa riêng |
| Email | `mail` hoặc thuộc tính tương ứng | Địa chỉ liên lạc hoặc tùy chọn đăng nhập | Có thể dùng chung, thay đổi hoặc được chuyển cho người khác |
| Tài khoản Keycloak | ID người dùng trong realm | Gắn dữ liệu cục bộ với tài khoản | Không nên suy ra chỉ từ username hoặc email |
| Liên kết federation | Provider và định danh người dùng ở nguồn | Cho biết tài khoản được nối tới nguồn nào | Cùng tên provider không đảm bảo cùng ID cấu hình provider |
| Chủ thể OIDC | Cặp `iss` và `sub` | Danh tính mà bên nhận token sử dụng | Phải xét cấu hình subject thực tế, không mặc định `sub` luôn bằng ID hiển thị trong quản trị |
| Chủ thể SAML | IdP, NameID và ngữ cảnh liên quan | Nhận diện chủ thể trong liên kết SAML | Cần biết NameID là persistent, transient hay kiểu khác |

Một mã nhân sự chỉ nên dùng để đối soát nếu chính sách tổ chức bảo đảm tính duy nhất và xử lý rõ việc tái tuyển dụng, nhà thầu chuyển thành nhân viên hoặc tái sử dụng mã. Không thể biến một thuộc tính thành bằng chứng mạnh chỉ bằng cách đặt tên nó là “ID”.

### 2.1. Vì sao DN không nên bị xem là định danh bất biến?

Ví dụ:

```text
Trước:
uid=lan,ou=engineering,dc=example,dc=org

Sau khi đổi bộ phận:
uid=lan,ou=platform,dc=example,dc=org
```

DN đã đổi nhưng người dùng có thể vẫn là cùng một đối tượng thư mục. Tùy công nghệ và thao tác di chuyển, định danh ổn định của đối tượng có thể được giữ nguyên.

Nếu liên kết dựa trên một thuộc tính ổn định phù hợp, hệ thống có cơ sở nhận diện tài khoản cũ. Nếu việc đối soát chỉ dựa trên DN, hệ thống có thể hiểu nhầm đây là một người dùng mới.

Tuy vậy, không được suy rộng rằng định danh thư mục luôn được giữ qua mọi loại di chuyển. Chuyển sang một thư mục mới, đổi forest hoặc xóa tạo lại tài khoản là những tình huống phải xác minh riêng.

### 2.2. Chuẩn hóa biểu diễn không được làm đổi danh tính

Một thuộc tính như `objectGUID` có biểu diễn nhị phân ở LDAP và có thể được công cụ hiển thị thành chuỗi hoặc dữ liệu mã hóa. Cần dùng cách chuyển đổi nhất quán theo công nghệ đang dùng.

Hai chuỗi trông khác nhau chưa chắc là hai đối tượng khác nhau; ngược lại, tự chuyển chữ hoa, bỏ dấu hoặc cắt tiền tố trên một định danh không được định nghĩa để làm vậy có thể tạo va chạm.

Quy tắc chuẩn hóa phải được xác định trước khi đối chiếu và kiểm thử trên mẫu đã biết, không chỉnh tùy ý đến khi các giá trị nhìn có vẻ khớp.

## 3. Những dạng trùng thường gặp

### 3.1. Tài khoản cục bộ và tài khoản LDAP cùng username

Quản trị viên đã tạo `lan` trực tiếp trong realm. Sau đó LDAP cũng có `lan` và được bật federation.

Hai bản ghi không tự động trở thành một chỉ vì cùng tên. Tài khoản cục bộ có thể có role, MFA hoặc dữ liệu ứng dụng khác với tài khoản LDAP.

Cần xác định tài khoản cục bộ được tạo vì lý do gì, ai thực sự sở hữu nó và liệu nó có phải danh tính cần giữ hay không.

### 3.2. Hai provider cùng nhìn thấy một người dùng

Hai cấu hình LDAP có thể trỏ đến phạm vi chồng lấn, hoặc cùng một nhân viên tồn tại ở thư mục cũ và thư mục mới trong thời gian di chuyển.

Thứ tự provider có thể ảnh hưởng đường tra cứu khi chưa có bản ghi liên kết, nhưng không phải cơ chế hợp nhất danh tính. Một người dùng đã được import thường còn mang liên kết với nguồn đã nhập nó. Đổi thứ tự provider không chứng minh đã chuyển liên kết sang nguồn khác.

### 3.3. Hai người khác nhau dùng cùng email

Tình huống có thể đến từ hộp thư dùng chung, dữ liệu chất lượng thấp hoặc email đã được tái cấp. Nếu hệ thống cho đăng nhập bằng email, sự mơ hồ còn ảnh hưởng đến quá trình xác định tài khoản.

Cần kiểm tra chính sách về email trùng và email làm tên đăng nhập của realm. Không dùng việc hệ thống chấp nhận email trùng làm bằng chứng rằng ứng dụng cũng xử lý được tình huống đó.

### 3.4. Cùng một người nhưng có hai vòng đời tài khoản

Một nhà thầu trở thành nhân viên hoặc một người nghỉ việc rồi quay lại có thể được cấp đối tượng LDAP mới. Đó có thể là cùng một con người, nhưng có phải tiếp tục tài khoản cũ hay phải bắt đầu quyền truy cập mới là quyết định nghiệp vụ.

Tự động nối tài khoản mới vào toàn bộ quyền cũ có thể khôi phục những đặc quyền không còn hợp lệ.

### 3.5. Đổi cấu hình định danh sau khi đã import

Nếu provider ban đầu dùng một thuộc tính làm định danh rồi sau đó được đổi sang thuộc tính khác, các liên kết đã lưu có thể không còn được diễn giải theo cùng cách.

Đây là thay đổi mô hình liên kết danh tính, không chỉ là chỉnh một nhãn trong cấu hình. Cần có kiểm kê, ánh xạ và phương án di chuyển trước khi áp dụng vào dữ liệu đang sử dụng.

## 4. Phân biệt thay đổi thuộc tính và thay đổi đối tượng

| Tình huống | Có thể vẫn là cùng đối tượng thư mục? | Cách tiếp cận |
|---|---|---|
| Đổi tên hiển thị hoặc email | Có | Cập nhật thuộc tính theo mapper và chính sách nguồn |
| Đổi username | Có | Kiểm tra định danh ổn định, xung đột tên và ảnh hưởng ứng dụng |
| Đổi DN do chuyển OU trong phạm vi được hỗ trợ | Có | Xác minh ID nguồn được giữ và provider tìm được DN mới |
| Chuyển sang thư mục khác | Không thể mặc định | Lập ánh xạ nguồn cũ sang nguồn mới |
| Xóa tài khoản rồi tạo lại cùng username | Thường là đối tượng mới | Không nối lại chỉ dựa vào tên |
| Đổi thuộc tính UUID của provider | Cấu hình liên kết đã thay đổi | Xem là một dự án di chuyển có rủi ro |
| Xóa rồi tạo lại provider cùng tên | Không bảo đảm giữ cùng cấu hình định danh provider | Kiểm tra liên kết cũ, không dựa vào nhãn hiển thị |

Trong Keycloak, trường cấu hình thường được gọi là `UUID LDAP attribute` xác định thuộc tính nguồn dùng để nhận diện đối tượng LDAP. Việc chọn giá trị phù hợp nên được thực hiện trước khi import diện rộng.

Tên đăng nhập, RDN và thuộc tính UUID giải quyết những vai trò khác nhau. Không thay tất cả bằng một thuộc tính duy nhất chỉ vì trường đó dễ đọc.

## 5. Quy trình điều tra trước khi sửa

### Bước 1: Giới hạn hoạt động có thể làm tình trạng thay đổi thêm

Khi chưa biết quan hệ đúng giữa các tài khoản, cân nhắc tạm dừng những tác vụ tự động có thể tiếp tục nhập hoặc ghi đè tập người dùng đang bị ảnh hưởng theo kế hoạch vận hành đã duyệt.

Không nhất thiết dừng toàn bộ hệ thống. Mục tiêu là tránh vừa điều tra vừa có nhiều tiến trình thay đổi cùng dữ liệu mà không kiểm soát được.

Nếu nghi ngờ tài khoản đã được gán nhầm cho người khác, xử lý phiên và quyền truy cập của phạm vi bị ảnh hưởng theo quy trình sự cố. Việc sửa dữ liệu liên kết không tự thu hồi những quyền đã được dùng trước đó.

### Bước 2: Thu thập bằng chứng ở cả hai phía

Với mỗi trường hợp, ghi nhận tối thiểu:

- Realm và ID tài khoản Keycloak.
- Username, email và trạng thái tài khoản hiện tại.
- Provider liên kết và ID của cấu hình provider.
- Định danh nguồn đã được lưu hoặc được hệ thống biểu diễn qua công cụ quản trị hỗ trợ.
- Đối tượng LDAP hiện tại: DN, định danh ổn định, trạng thái và nguồn sở hữu.
- Thời điểm tạo, đổi tên, di chuyển hoặc xóa tạo lại nếu có nhật ký.
- Role cục bộ, group, MFA và các liên kết danh tính khác cần được bảo toàn hoặc thu hồi.
- Ứng dụng đang dùng định danh nào để gắn với dữ liệu.

Thông tin cá nhân và dữ liệu xác thực cần được bảo vệ. Không đưa bí mật MFA, mật khẩu hoặc token vào bảng điều tra.

### Bước 3: Xác minh từ nguồn có thẩm quyền

Bằng chứng có thể đến từ hệ thống nhân sự, chủ sở hữu tài khoản, nhật ký quản trị thư mục và người phụ trách danh tính.

Email trùng, tên gần giống hoặc người dùng tự khẳng định là cùng một tài khoản chỉ là dấu hiệu để điều tra. Mức bằng chứng phải tương xứng với quyền truy cập có thể được nhận lại.

### Bước 4: Phân loại trước khi chọn biện pháp

Có thể chia thành bốn kết luận:

1. Cùng người, cùng đối tượng nguồn; chỉ thay thuộc tính.
2. Cùng người, khác đối tượng nguồn; cần quyết định tiếp tục hay tách vòng đời.
3. Khác người nhưng thuộc tính trùng; phải giữ tách biệt và sửa chính sách định danh.
4. Chưa đủ bằng chứng; chưa được tự động nối tài khoản.

Kết luận này quyết định hướng xử lý và người có quyền phê duyệt.

## 6. Xây dựng bảng ánh xạ có thể kiểm tra

Khi đổi nguồn hoặc đổi định danh, cần một bảng ánh xạ rõ ràng thay vì chỉ một quy tắc “khớp email”. Ví dụ dưới đây là dữ liệu giả định:

| Hồ sơ | ID nguồn cũ | ID nguồn mới | ID Keycloak cần giữ | Quyết định |
|---|---|---|---|---|
| NV-1042 | `old-a31` | `new-7f2` | `kc-user-1042` | Cùng người, được phép tiếp tục tài khoản |
| NV-1180 | `old-b29` | `new-8e4` | `kc-user-1180` | Cùng người, cần rà soát lại quyền đặc biệt |
| Chưa xác minh | `old-c18` | Hai ứng viên | Chưa chọn | Chặn tự động xử lý |

Bảng này là tài liệu đối soát, không phải payload API hoặc cấu trúc dữ liệu nội bộ của Keycloak.

Mỗi hàng nên có:

- Căn cứ xác minh và người chịu trách nhiệm.
- Trạng thái kiểm tra tính duy nhất.
- Các ngoại lệ về tài khoản dịch vụ, đặc quyền hoặc tái tuyển dụng.
- Kết quả chạy thử và kiểm tra sau chuyển đổi.
- Thời điểm quyết định và lịch sử thay đổi.

Các điều kiện quan trọng gồm:

- Một ID nguồn cũ không được ánh xạ đến nhiều tài khoản mới nếu chưa có quyết định tách rõ ràng.
- Một ID nguồn mới không được nhận nhiều tài khoản cũ trong một quy trình tự động giả định quan hệ một-một.
- Một ID Keycloak không được gán cho hai con người khác nhau.
- Mỗi trường hợp không chắc chắn phải được đưa ra khỏi nhóm tự động xử lý.

Hai hồ sơ nghiệp vụ có thể cần được hợp nhất vì lý do hợp lệ, nhưng đó là một quy trình riêng. Không cho phép phép ghép nhiều-một âm thầm xuất hiện chỉ vì tập dữ liệu có giá trị trùng.

## 7. Chọn tài khoản chuẩn cần giữ

“Tài khoản nào tạo trước” hoặc “tài khoản nào có nhiều quyền hơn” không phải tiêu chí đủ để chọn tài khoản chuẩn.

Cần đánh giá:

| Tiêu chí | Câu hỏi cần trả lời |
|---|---|
| Danh tính đúng | Tài khoản thực sự thuộc về ai? |
| Liên kết ứng dụng | Ứng dụng gắn đơn hàng, hồ sơ, tài liệu hoặc lịch sử với ID nào? |
| Quyền hiện tại | Những role và group nào vẫn còn hợp lệ? |
| Yếu tố xác thực | MFA hoặc khóa xác thực nào vẫn được tin cậy và thuộc người đó? |
| Liên kết ngoài | Có tài khoản OIDC/SAML hoặc nhà cung cấp danh tính khác đang nối vào không? |
| Kiểm toán | Có thể duy trì hoặc đối chiếu lịch sử qua quá trình chuyển đổi không? |
| Khả năng hỗ trợ | Phiên bản và công cụ quản trị có hỗ trợ phương án đã chọn không? |

Giữ một ID có nhiều dữ liệu ứng dụng có thể giảm gián đoạn, nhưng không được đánh đổi việc gắn dữ liệu đó cho sai người. Danh tính đúng là điều kiện trước tiên.

Keycloak không nên được xem là có một thao tác hợp nhất phổ quát bảo đảm gộp đúng mọi role, group, credential, phiên và dữ liệu ứng dụng. Mỗi loại dữ liệu cần có quyết định bảo toàn, chuyển đổi hoặc loại bỏ cụ thể.

## 8. Xử lý theo từng nhóm tình huống

### 8.1. Username trùng nhưng là hai người khác nhau

Giữ hai danh tính tách biệt. Cần sửa quy tắc đặt tên hoặc phạm vi federation để tránh xung đột trong realm.

Có thể xem xét username có không gian tên theo nguồn hoặc tổ chức, nếu phù hợp trải nghiệm đăng nhập và được mọi thành phần sử dụng nhất quán. Việc thêm tiền tố không tự giải quyết email trùng, ánh xạ role hay định danh đã được ứng dụng lưu.

Realm riêng có thể là lựa chọn khi cần ranh giới quản trị hoặc tenant riêng, nhưng việc chuyển realm làm thay đổi ngữ cảnh danh tính và có thể thay đổi issuer mà ứng dụng tin cậy. Cần đánh giá như một thay đổi kiến trúc.

### 8.2. Local user và LDAP user là cùng một người

Xác nhận quyền sở hữu, dữ liệu ứng dụng và yêu cầu giữ ID trước. Sau đó chọn phương án chuyển đổi được phiên bản và công cụ quản trị hỗ trợ.

Không sửa trực tiếp bảng cơ sở dữ liệu hoặc tự gán một thuộc tính liên kết để “ép” tài khoản trở thành federated. Liên kết có thể liên quan nhiều bất biến và dữ liệu phụ thuộc mà một thay đổi thủ công không cập nhật đầy đủ.

Nếu không có đường chuyển đổi hỗ trợ phù hợp, có thể cần kế hoạch di chuyển ở cả Keycloak và ứng dụng, cùng bước người dùng xác minh lại tài khoản. Không nên che rủi ro đó bằng việc xóa một tài khoản rồi mong hệ thống tự nối đúng.

### 8.3. Đổi username trên cùng đối tượng LDAP

Xác minh định danh ổn định không đổi và thuộc tính mới được mapper xử lý như mong muốn. Kiểm tra xung đột với người dùng cục bộ hoặc provider khác.

Sau đó kiểm tra lại đăng nhập, hồ sơ và định danh mà client nhận. Một số ứng dụng dùng username làm khóa dữ liệu nên vẫn có thể gặp lỗi dù Keycloak giữ đúng cùng tài khoản. Cần sửa hoặc di chuyển liên kết ở ứng dụng đó.

### 8.4. Chuyển OU hoặc đổi DN

Xác nhận đối tượng vẫn thuộc phạm vi tìm kiếm mới và tài khoản kết nối có quyền truy cập ở vị trí mới. Nếu chuyển ra ngoài Users DN hoặc không còn khớp bộ lọc, provider có thể không tìm thấy dù UUID vẫn giữ nguyên.

Kiểm tra cả cơ chế xác minh người dùng đã import và dữ liệu DN mà provider sử dụng. Đổi vị trí không chỉ là sửa một trường hiển thị.

### 8.5. Xóa tạo lại cùng username

Đây thường là một đối tượng nguồn mới với định danh ổn định mới. Cần quyết định liệu đây là phục hồi của cùng người hay một danh tính mới được tái sử dụng tên.

Nếu là người mới, không chuyển role, MFA, liên kết ngoài hoặc dữ liệu cá nhân của chủ cũ. Nếu là phục hồi có bằng chứng, vẫn cần rà soát các quyền hiện hành và bảo đảm không còn khả năng truy cập từ credential cũ.

### 8.6. Chuyển sang LDAP hoặc Active Directory khác

Thiết lập quan hệ cũ-mới bằng bảng ánh xạ đã xác minh. Không giả định UUID của hai hệ thống có thể so sánh trực tiếp, hoặc một provider mới có cùng tên sẽ tự thay thế provider cũ.

Giữ định danh nguồn chỉ là một phần của bài toán. Liên kết đến cấu hình provider và ID tài khoản Keycloak cũng cần được xem xét. Phải chứng minh được đường chuyển đổi được hỗ trợ cho môi trường thực tế.

## 9. Kế hoạch di chuyển theo giai đoạn

### Giai đoạn A: Kiểm kê và chốt quy tắc

Ghi nhận cấu hình provider, phạm vi LDAP, các thuộc tính định danh và cách ứng dụng nhận diện người dùng. Xác định nguồn có thẩm quyền cho từng thuộc tính và từng quyền.

Chọn rõ mục tiêu: giữ tài khoản Keycloak hiện tại hay tạo tài khoản mới và di chuyển liên kết ứng dụng. Không để mục tiêu này được quyết định tình cờ bởi thứ tự import.

### Giai đoạn B: Chuẩn bị khả năng phục hồi

Chuẩn bị bản sao lưu và kế hoạch khôi phục đã được kiểm chứng theo nền tảng. Bản sao cấu hình đơn thuần không bảo toàn toàn bộ dữ liệu người dùng và dữ liệu ứng dụng.

Nếu dữ liệu ứng dụng cũng thay đổi, phương án phục hồi phải xét tính nhất quán giữa các hệ thống. Khôi phục riêng Keycloak về thời điểm cũ có thể làm lệch quan hệ với ứng dụng đã được cập nhật.

### Giai đoạn C: Kiểm tra ánh xạ mà chưa sửa dữ liệu

Chạy đối chiếu chỉ đọc để tìm:

- ID nguồn cũ không có đích.
- Một nguồn có nhiều ứng viên.
- Đích bị dùng nhiều lần.
- Xung đột username hoặc email theo chính sách realm.
- Tài khoản đặc quyền và tài khoản dịch vụ cần xử lý riêng.

Kết quả phải có thể được người phụ trách kiểm tra trước khi thực hiện thay đổi.

### Giai đoạn D: Thử trên nhóm nhỏ

Chọn nhóm thử có đủ trường hợp đổi tên, nhóm, quyền ứng dụng và MFA. Thực hiện bằng phương thức quản trị hoặc công cụ di chuyển được hỗ trợ, theo đúng phiên bản sử dụng.

Đánh giá cả đăng nhập mới và dữ liệu ứng dụng, không chỉ việc tài khoản xuất hiện trong giao diện quản trị.

### Giai đoạn E: Chuyển đổi có kiểm soát

Giới hạn những thay đổi vòng đời đồng thời trong cửa sổ chuyển đổi. Phối hợp nguồn cũ, nguồn mới, Keycloak và ứng dụng để tránh một người bị nhập lại từ hai phía.

Nếu phải duy trì hai provider trong một thời gian, quy định rõ đối tượng nào thuộc nguồn nào. Phạm vi chồng lấn và provider priority phải được kiểm thử; không dùng thứ tự như cơ chế khử trùng tự động.

### Giai đoạn F: Đối soát và kết thúc

Sau chuyển đổi, kiểm tra ID, quyền, MFA, liên kết ứng dụng, đăng nhập và các ngoại lệ. Chỉ thu hồi nguồn hoặc tài khoản dịch vụ cũ khi đã đáp ứng tiêu chí chấp nhận.

Lưu ánh xạ kiểm toán trong thời gian phù hợp chính sách dữ liệu. Nguồn cũ không nên tiếp tục có khả năng cấp quyền ngoài chủ đích sau khi đã tuyên bố chuyển đổi hoàn tất.

## 10. Kiểm tra ánh xạ trước khi thực thi

Có thể diễn đạt quy tắc đối chiếu bằng mã giả độc lập với ngôn ngữ:

```text
với mỗi hồ sơ nguồn cũ:
    lấy các ứng viên nguồn mới từ bằng chứng đã được duyệt

    nếu số ứng viên khác 1:
        đưa vào hàng chờ xác minh
        không tự động nối
        tiếp tục

    nếu ID nguồn mới đã được dùng bởi hàng ánh xạ khác:
        báo xung đột nhiều-một
        không tự động nối
        tiếp tục

    nếu chủ thể nghiệp vụ không khớp bằng chứng có thẩm quyền:
        báo nguy cơ gán sai người
        không tự động nối
        tiếp tục

    nếu có xung đột với tài khoản đang tồn tại trong realm:
        đưa vào quy trình giải quyết xung đột
        tiếp tục

    ghi nhận ánh xạ một-một đủ điều kiện để được kiểm tra và thực thi
```

Mã giả này không mô tả API nội bộ của Keycloak và không tự thực hiện di chuyển. Mục tiêu là làm rõ rằng trường hợp mơ hồ phải trở thành ngoại lệ có thể quan sát, thay vì được chọn ngẫu nhiên hoặc ghép theo bản ghi đầu tiên.

Với tài khoản đặc quyền, cần kiểm tra quyền sau chuyển đổi độc lập với việc ánh xạ danh tính thành công. Cùng một người không có nghĩa mọi quyền cũ đều còn đúng.

## 11. Bảo toàn liên kết với ứng dụng OIDC và SAML

### 11.1. OIDC: xét cặp issuer và subject

Ứng dụng nên nhận diện chủ thể theo cặp `iss` và `sub` thích hợp với token đã được xác thực. Username và email thường là thuộc tính có thể thay đổi, không phù hợp để mặc định làm khóa bền vững.

Khi di chuyển, phải ghi nhận giá trị thực tế mà từng client nhận. Cấu hình mapper hoặc cơ chế subject có thể làm định danh phía client khác với ID tài khoản trong Keycloak.

Ngay cả khi giữ ID người dùng, thay realm, hostname hoặc cấu hình issuer vẫn có thể làm danh tính phía ứng dụng thay đổi. Vì vậy, yêu cầu “giữ nguyên user ID” chưa đủ để bảo đảm ứng dụng tiếp tục nhận ra cùng người.

Nếu buộc phải thay `iss` hoặc `sub`, ứng dụng cần một kế hoạch di chuyển khóa liên kết có kiểm soát. Không tự chuyển dữ liệu tài khoản chỉ vì token mới có email giống email cũ.

### 11.2. SAML: kiểm tra loại NameID và ngữ cảnh liên kết

Ứng dụng SAML có thể dùng persistent NameID, email hoặc một thuộc tính khác để liên kết tài khoản. Transient NameID không phải một mã bền vững để lưu như định danh lâu dài.

Cần kiểm tra cấu hình của từng service provider: giá trị nào được dùng, có thay khi IdP hoặc client đổi không và dữ liệu ứng dụng được di chuyển thế nào nếu giá trị đó thay đổi.

Không suy ra rằng vì luồng SAML vẫn đăng nhập thành công nên tài khoản cũ đã được nối đúng. Một ứng dụng có cơ chế tự tạo tài khoản có thể âm thầm tạo hồ sơ thứ hai.

### 11.3. Token và phiên đang tồn tại

Thay liên kết federation không sửa nội dung những token đã phát hành. Phiên ứng dụng cũng có thể tiếp tục giữ thông tin cũ.

Trong chuyển đổi có rủi ro gán nhầm người hoặc thay đổi quyền lớn, cần quyết định cách xử lý phiên và token theo khả năng thực tế của hệ thống. Kiểm thử bằng một lần đăng nhập mới là cần thiết để xác minh đường xác thực mới, nhưng còn phải xử lý những phiên cũ theo chính sách.

## 12. Ma trận kiểm thử sau xử lý

| Kiểm thử | Kết quả cần chứng minh |
|---|---|
| Đổi email trên cùng đối tượng nguồn | Cập nhật thuộc tính, không gán sang người khác |
| Đổi username | Vẫn đúng tài khoản dự kiến; không tạo bản ghi ngoài kế hoạch |
| Đổi DN trong phạm vi hỗ trợ | Provider nhận diện đúng nguồn và truy cập được vị trí mới |
| Xóa tạo lại cùng tên cho người khác | Không nhận quyền hoặc dữ liệu của chủ cũ |
| Hai provider có username giống nhau | Hành vi được kiểm soát, không chọn sai danh tính |
| Hai người có email giống nhau | Không tự hợp nhất hoặc mở đường chiếm tài khoản |
| MFA và liên kết ngoài | Chỉ credential và liên kết hợp lệ của đúng người được sử dụng |
| Role và group | Quyền đáp ứng chính sách hiện tại, không cộng dồn mù quáng |
| OIDC | `iss` và `sub` khớp kế hoạch; dữ liệu ứng dụng vẫn thuộc đúng người |
| SAML | NameID hoặc khóa liên kết phía SP được giữ hoặc chuyển đúng kế hoạch |
| Phiên cũ và token cũ | Được xử lý theo yêu cầu chuyển đổi và thu hồi quyền |
| Phương án phục hồi | Có thể quay về trạng thái nhất quán trong phạm vi đã cam kết |

Các phép kiểm tra âm tính đặc biệt có giá trị: đăng nhập bằng nguồn mới không được nhìn thấy dữ liệu của tài khoản khác; email trùng không được giúp nhận lại credential hoặc quyền không thuộc về mình.

Không dùng riêng số lượng người dùng trước và sau làm tiêu chí thành công. Hai tài khoản bị gán nhầm cho nhau có thể khiến tổng số hoàn toàn không đổi.

## 13. Những thao tác nên tránh

### Tự động nối theo email

Email đã xác minh ở một nguồn là một tín hiệu có ích trong đúng mô hình tin cậy, nhưng không tự giải quyết việc tái cấp hộp thư, hộp thư chung hoặc hai nguồn có mức bảo đảm khác nhau. Quy tắc nối tự động cần một thiết kế tin cậy và vòng đời riêng; không dùng như biện pháp chữa trùng mặc định.

### Đổi UUID attribute trực tiếp rồi chạy full sync

Full sync không phải công cụ tự suy luận liên kết cũ-mới. Đổi cách đọc định danh có thể làm các bản ghi cũ không còn khớp, phát sinh lỗi hoặc dữ liệu ngoài kế hoạch.

### Xóa tài khoản ít dùng hơn để hết báo lỗi

Tài khoản đó có thể vẫn là khóa mà ứng dụng dùng để gắn dữ liệu. Cần xác định tác động và phương án di chuyển trước khi xóa.

### Sao chép toàn bộ quyền từ hai tài khoản vào một

Phép hợp quyền có thể tạo ra đặc quyền chưa từng được phê duyệt cho bất kỳ tài khoản nào. Quyền phải được đánh giá lại theo vai trò hiện tại và chính sách phân tách trách nhiệm.

### Sửa cơ sở dữ liệu trực tiếp để đổi liên kết

Một trường liên kết không đại diện cho toàn bộ trạng thái của tài khoản. Thay đổi không được hỗ trợ có thể làm mất tính nhất quán, khó nâng cấp và khó phục hồi. Sử dụng phương thức được hỗ trợ và kiểm chứng theo môi trường thực tế.

### Tin rằng đổi thứ tự provider đã hoàn thành di chuyển

Tra cứu và liên kết đã import là hai vấn đề khác nhau. Phải kiểm tra người dùng hiện hữu, đăng nhập mới, mapper và dữ liệu ứng dụng sau thay đổi.

## 14. Bài tập tình huống

Một doanh nghiệp có hai Active Directory trong quá trình hợp nhất. Cả hai đều có username `minh.nguyen`, nhưng một bản ghi là nhân viên hiện tại, bản còn lại là nhà thầu đã kết thúc hợp đồng. Hai tài khoản đang có cùng email do dữ liệu cũ chưa được làm sạch. Trong Keycloak đã tồn tại một tài khoản import từ nguồn nhà thầu, gắn với lịch sử truy cập ứng dụng.

Hãy đề xuất cách xử lý với các nội dung:

1. Những bằng chứng cần thu thập để xác định hai tài khoản có thuộc cùng người không.
2. Lý do không được tự nối theo username hoặc email.
3. Tiêu chí chọn tài khoản Keycloak cần giữ, nếu đủ bằng chứng là cùng người.
4. Cách xác minh ID nguồn cũ, ID nguồn mới và liên kết federation.
5. Những role, group, MFA và phiên cần rà soát thay vì sao chép nguyên trạng.
6. Cách kiểm tra `iss` và `sub` hoặc khóa liên kết SAML tại các ứng dụng.
7. Phương án xử lý nếu đó là hai người khác nhau.
8. Tiêu chí chấp nhận và khả năng phục hồi trước khi loại bỏ nguồn cũ.

Một phương án tốt phải bảo đảm liên kết đúng người trước khi tối ưu trải nghiệm đăng nhập. Việc hết báo trùng chỉ là một biểu hiện kỹ thuật; kết quả cần đạt là danh tính, dữ liệu và quyền truy cập cùng thuộc về đúng chủ thể sau thay đổi.