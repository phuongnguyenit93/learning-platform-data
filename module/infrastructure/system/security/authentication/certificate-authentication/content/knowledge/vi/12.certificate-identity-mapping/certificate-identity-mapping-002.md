# Chọn định danh ổn định và tránh ánh xạ nhầm chủ thể

Khi xác thực bằng chứng chỉ số, bên xác minh cần chuyển thông tin trong chứng chỉ thành một danh tính mà hệ thống có thể quản lý. Quá trình này gọi là ánh xạ danh tính (identity mapping). Nếu chọn một thuộc tính dễ thay đổi, không duy nhất hoặc không được kiểm soát đúng nguồn, chứng chỉ của một chủ thể có thể bị ánh xạ nhầm sang tài khoản của chủ thể khác.

Một tên hiển thị giống nhau không chứng minh hai chứng chỉ thuộc cùng một người hoặc dịch vụ. Ngược lại, cùng một chủ thể có thể có nhiều chứng chỉ trong các lần gia hạn, thay khóa hoặc chuyển CA. Vì vậy, cần phân biệt định danh của chứng chỉ, định danh của khóa và định danh của chủ thể; chọn một thuộc tính có ý nghĩa rõ ràng; xác minh nguồn phát hành; rồi mới liên kết nó với hồ sơ nội bộ.

Bài học này trình bày cách chọn và quản lý định danh trong hệ thống chứng chỉ ở mức bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## Mục tiêu

Sau bài học, người học có thể:

- Phân biệt định danh chứng chỉ, định danh khóa và định danh chủ thể.
- Giải thích vì sao Subject DN, Common Name, email hoặc fingerprint riêng lẻ có thể không phải định danh chủ thể ổn định.
- Chọn thuộc tính SAN hoặc định danh bất biến theo hồ sơ cấp phát và chính sách của tổ chức.
- Thiết kế khóa ánh xạ có xét đến CA phát hành, loại tên và phạm vi tin cậy.
- Tránh ánh xạ mơ hồ, chuẩn hóa sai hoặc dùng chứng chỉ của chủ thể khác để truy cập tài khoản.
- Xử lý gia hạn, thay khóa, thu hồi, chuyển CA và thay đổi danh tính mà không làm mất khả năng truy vết.

## 1. Ba loại định danh cần phân biệt

Một chứng chỉ X.509 chứa nhiều thuộc tính. Chúng không nhất thiết đại diện cho cùng một khái niệm.

### Định danh chứng chỉ

Định danh chứng chỉ xác định một lần phát hành chứng chỉ cụ thể. Các thuộc tính có thể dùng để nhận diện gồm:

- Issuer và serial number.
- Dấu vân tay (fingerprint) của toàn bộ chứng chỉ.

Issuer kết hợp serial number nhận diện một chứng chỉ trong phạm vi CA phát hành. Fingerprint nhận diện đúng nội dung chứng chỉ đã băm. Khi chứng chỉ được gia hạn hoặc phát hành lại, các giá trị này thường thay đổi dù chủ thể vẫn là một.

Do đó, chúng phù hợp để truy vết, thu hồi, kiểm toán hoặc tham chiếu một chứng chỉ cụ thể; chúng thường không phù hợp làm định danh ổn định của chủ thể qua nhiều lần cấp chứng chỉ.

### Định danh khóa

Định danh khóa mô tả khóa công khai, chẳng hạn Subject Public Key Info (SPKI) hoặc dấu vân tay của khóa công khai. Subject Key Identifier (SKI) cũng có thể hỗ trợ tham chiếu khóa trong hệ thống chứng chỉ.

Nếu chứng chỉ được gia hạn nhưng giữ nguyên cặp khóa, định danh khóa có thể giữ nguyên. Tuy nhiên, khi luân chuyển khóa, định danh khóa thay đổi dù chủ thể vẫn là cùng một người hoặc dịch vụ. Ngoài ra, một khóa có thể được dùng trong nhiều chứng chỉ nếu chính sách cho phép.

Định danh khóa hữu ích khi cần nhận biết khóa qua các chứng chỉ khác nhau, nhưng không tự chứng minh khóa đó thuộc về cùng một chủ thể nghiệp vụ trong mọi ngữ cảnh.

### Định danh chủ thể

Định danh chủ thể (subject identity) trả lời câu hỏi chứng chỉ đại diện cho người dùng, thiết bị, dịch vụ hoặc tổ chức nào. Đây thường là giá trị mà hệ thống cần ánh xạ sang hồ sơ nội bộ và dùng làm đầu vào cho phân quyền.

Một định danh chủ thể ổn định nên:

- Có ý nghĩa duy nhất trong một phạm vi được xác định.
- Được cấp hoặc xác nhận bởi một nguồn có thẩm quyền.
- Có vòng đời và quy tắc tái sử dụng rõ ràng.
- Không thay đổi chỉ vì tên hiển thị, địa chỉ liên lạc hoặc khóa mật mã thay đổi.
- Có thể được kiểm tra nhất quán qua các lần gia hạn chứng chỉ.

### So sánh

| Loại định danh | Ví dụ | Thay đổi khi gia hạn chứng chỉ? | Thay đổi khi thay khóa? | Mục đích phù hợp |
|---|---|---|---|---|
| Chứng chỉ | Issuer + serial, fingerprint chứng chỉ | Thường có | Có | Nhận diện, thu hồi và kiểm toán một chứng chỉ |
| Khóa | SPKI fingerprint, SKI | Có thể giữ nguyên nếu dùng lại khóa | Có | Nhận diện khóa công khai |
| Chủ thể | Mã chủ thể bất biến theo hồ sơ được quản lý | Nên giữ nguyên nếu vẫn là cùng chủ thể | Không nhất thiết | Ánh xạ sang danh tính và chính sách nội bộ |

Không có một trường đơn lẻ phù hợp cho mọi hệ thống. Cần xác định rõ hệ thống đang muốn nhận diện chứng chỉ, khóa hay chủ thể trước khi chọn thuộc tính ánh xạ.

## 2. Chọn định danh chủ thể ổn định

Định danh tốt thường đến từ một quy trình đăng ký có thẩm quyền và được đưa vào chứng chỉ theo một hồ sơ cấp phát thống nhất.

Ví dụ, một tổ chức có thể cấp một mã chủ thể bất biến cho mỗi nhân viên, thiết bị hoặc dịch vụ. Mã đó có thể được biểu diễn trong Subject Alternative Name (SAN) dưới dạng URI theo một namespace do tổ chức quản lý, trong một dạng tên được hồ sơ chứng chỉ quy định, hoặc trong một thuộc tính mở rộng được định nghĩa rõ.

Ví dụ minh họa:

~~~text
URI SAN: urn:example:identity:employee:8f31a2
URI SAN: urn:example:identity:device:dev-2048
URI SAN: urn:example:identity:service:billing-api
~~~

Các chuỗi trên chỉ minh họa cách biểu diễn một định danh có namespace. Trong hệ thống thật, namespace, quy tắc tạo mã, thẩm quyền cấp và cách thu hồi phải được tổ chức quản lý. Không nên sao chép ví dụ rồi coi chuỗi đó tự nhiên trở thành duy nhất.

### Đặc tính của định danh ổn định

- **Bất biến theo vòng đời chủ thể:** đổi tên hiển thị hoặc địa chỉ liên hệ không làm thay đổi mã chủ thể.
- **Không tái sử dụng tùy tiện:** khi một tài khoản đóng, mã cũ không được cấp ngay cho người mới.
- **Có phạm vi:** định danh phải gắn với namespace, tổ chức hoặc miền quản lý cụ thể.
- **Có thẩm quyền:** chỉ CA hoặc quy trình cấp phát được phép mới có thể đưa giá trị đó vào chứng chỉ.
- **Có thể đối chiếu:** tổ chức có hồ sơ nguồn để xác định mã thuộc về chủ thể nào và còn hoạt động hay không.
- **Không chứa bí mật:** định danh có thể xuất hiện trong chứng chỉ và thường không được xem là thông tin xác thực bí mật.

### Phân biệt tên và định danh

Tên người dùng, tên thiết bị hoặc tên dịch vụ thường được dùng để hiển thị và giao tiếp. Chúng có thể đổi theo tổ chức, bộ phận, chức năng hoặc quy hoạch tên. Định danh ổn định là khóa tham chiếu tới hồ sơ, không nhất thiết là tên dễ đọc.

Ví dụ, nhân viên có thể đổi họ tên hoặc địa chỉ email khi thay đổi thông tin cá nhân. Nếu hệ thống dùng email làm khóa tài khoản, việc đổi email hoặc tái sử dụng địa chỉ có thể khiến chứng chỉ cũ bị ánh xạ nhầm. Một mã chủ thể bất biến giúp giữ liên kết với cùng hồ sơ trong khi thuộc tính hiển thị được cập nhật riêng.

## 3. Đánh giá các thuộc tính thường gặp

### Subject Distinguished Name (Subject DN)

Subject DN chứa các thành phần tên theo cấu trúc X.500, chẳng hạn tổ chức, đơn vị, quốc gia hoặc Common Name. Nó có thể hữu ích để mô tả chủ thể và hỗ trợ tìm kiếm, nhưng không mặc nhiên là định danh duy nhất hoặc bất biến.

Những vấn đề thường gặp:

- Nhiều chủ thể có thể có cùng Common Name.
- Tên tổ chức hoặc đơn vị có thể thay đổi.
- Các CA khác nhau có thể phát hành chứng chỉ với Subject DN giống nhau.
- Cách biểu diễn và chuẩn hóa DN có thể khác nhau giữa các hệ thống.
- Một DN có thể được cấp lại cho chủ thể khác nếu chính sách CA không ngăn việc tái sử dụng.

Nếu dùng Subject DN, cần kết hợp với phạm vi CA tin cậy, quy tắc chuẩn hóa X.500 và kiểm soát tính duy nhất. Không nên so sánh chuỗi DN hiển thị một cách tùy tiện rồi coi đó là cùng một danh tính.

### Common Name (CN)

CN là một thành phần có thể xuất hiện trong Subject DN. Nó thường là tên hiển thị, tên người hoặc tên máy chủ theo hồ sơ cấp phát. CN không được bảo đảm duy nhất trong toàn bộ hệ thống và có thể được đặt giống nhau bởi các CA hoặc tổ chức khác nhau.

Không nên ánh xạ tài khoản chỉ bằng CN. Nếu hai chứng chỉ từ hai CA khác nhau cùng chứa CN là gateway, việc dùng CN làm khóa có thể khiến chứng chỉ của một gateway giả hoặc không liên quan được ánh xạ sang hồ sơ của gateway hợp lệ.

Đối với xác minh tên máy chủ, cần tuân theo quy tắc xác minh danh tính dịch vụ dựa trên SAN và hồ sơ TLS hiện hành; không dùng CN như một định danh chủ thể tổng quát.

### Subject Alternative Name (SAN)

SAN chứa các dạng tên thay thế của chủ thể, như DNS name, địa chỉ IP, địa chỉ email, URI hoặc directoryName. SAN thường là nơi phù hợp để biểu diễn danh tính dịch vụ hoặc thiết bị theo một hồ sơ cấp phát có quy tắc rõ.

Tuy nhiên, SAN chỉ là vùng chứa các giá trị tên. Nó không tự bảo đảm giá trị là duy nhất, bất biến hoặc có ý nghĩa giống nhau giữa các loại GeneralName. Cần xác định:

- Loại SAN nào là định danh chính thức cho loại chủ thể đó.
- Namespace hoặc miền tên nào được phép.
- Ai có thẩm quyền yêu cầu CA cấp giá trị.
- Có cho phép nhiều SAN cùng loại hay không.
- Nếu có nhiều giá trị, giá trị nào được dùng để ánh xạ.
- Quy tắc xử lý chứng chỉ có SAN thiếu, trùng hoặc mâu thuẫn.

Một chứng chỉ có thể chứa nhiều SAN cho nhiều tên dịch vụ. Không nên lấy phần tử đầu tiên hoặc chọn tùy tiện một SAN làm danh tính nếu hồ sơ cấp phát không xác định quy tắc ưu tiên.

### Email address

Email tiện lợi cho người dùng và thường được dùng để liên hệ, nhưng địa chỉ email có thể đổi, được chuyển giao hoặc tái sử dụng. Một địa chỉ có thể thuộc về người dùng mới sau khi người cũ rời tổ chức.

Vì vậy, email thường phù hợp làm thuộc tính liên hệ hoặc bí danh hơn là khóa chủ thể bất biến. Nếu bắt buộc dùng email để ánh xạ, cần xác minh quyền sở hữu tại thời điểm cấp chứng chỉ, giới hạn CA được phép cấp và có chính sách xử lý đổi hoặc tái sử dụng email.

Không nên giả định mọi phần của địa chỉ email đều có thể chuyển về chữ thường một cách an toàn rồi so sánh. Quy tắc so sánh cần phù hợp với hệ thống định danh và hồ sơ cấp phát.

### DNS name và địa chỉ IP

DNS name thường đại diện cho tên dịch vụ hoặc endpoint, không nhất thiết đại diện cho một chủ sở hữu lâu dài. Tên có thể chuyển từ nhóm vận hành này sang nhóm khác hoặc trỏ tới hạ tầng mới. Địa chỉ IP còn có thể được cấp lại hoặc thay đổi thường xuyên hơn.

Chúng phù hợp để xác minh dịch vụ đang được truy cập theo tên hoặc địa chỉ được yêu cầu. Nếu cần ánh xạ sang một chủ thể nghiệp vụ ổn định, nên có một định danh riêng do tổ chức quản lý và liên kết với DNS/IP theo hồ sơ.

### Issuer + serial number

Issuer kết hợp serial number nhận diện một chứng chỉ trong phạm vi CA phát hành. Đây là cặp giá trị hữu ích cho danh mục chứng chỉ, tra cứu thu hồi và kiểm toán.

Khi chứng chỉ được gia hạn hoặc phát hành lại, serial thường thay đổi. Nếu hệ thống dùng issuer + serial làm định danh chủ thể, cùng một người sẽ bị xem như nhiều chủ thể khác nhau sau mỗi lần gia hạn. Vì vậy, nên dùng cặp này để nhận diện chứng chỉ cụ thể, rồi liên kết chứng chỉ đó tới mã chủ thể ổn định.

### Fingerprint và Subject Key Identifier

Fingerprint toàn bộ chứng chỉ thay đổi khi nội dung chứng chỉ thay đổi. SPKI fingerprint nhận diện khóa công khai và có thể giữ nguyên qua lần gia hạn dùng lại khóa. SKI là giá trị định danh khóa được ghi trong chứng chỉ theo quy tắc tạo tương ứng.

Các giá trị này hữu ích để nhận diện chứng chỉ hoặc khóa, nhưng không tự xác nhận quyền sở hữu nghiệp vụ. Nếu hai chủ thể dùng chung một khóa, hoặc khóa được sao chép, chỉ dựa vào fingerprint khóa có thể làm hai danh tính bị nhập làm một. Chia sẻ khóa riêng giữa nhiều chủ thể thường cần tránh; nếu có ngoại lệ, phải có mô hình định danh và trách nhiệm riêng.

### Bảng đánh giá

| Thuộc tính | Điểm mạnh | Rủi ro khi dùng làm định danh chủ thể |
|---|---|---|
| Subject DN | Chứa thông tin tổ chức và tên có cấu trúc | Có thể thay đổi, trùng hoặc khác cách biểu diễn |
| CN | Dễ đọc và dễ tìm | Không đảm bảo duy nhất, thường là tên hiển thị |
| SAN URI hoặc định danh theo hồ sơ | Có thể mang mã chủ thể trong namespace rõ | Chỉ ổn định nếu CA và quy trình cấp phát bảo đảm tính duy nhất |
| Email SAN | Thuận tiện liên hệ và nhận diện người dùng | Có thể đổi hoặc tái sử dụng |
| DNS SAN | Phù hợp xác minh tên dịch vụ | Tên dịch vụ có thể chuyển chủ hoặc thay đổi |
| Issuer + serial | Nhận diện duy nhất một chứng chỉ trong phạm vi issuer | Thay đổi khi cấp chứng chỉ mới |
| Certificate fingerprint | Nhận diện chính xác một chứng chỉ | Thay đổi khi chứng chỉ được phát hành lại |
| SPKI fingerprint/SKI | Nhận diện khóa công khai | Thay đổi khi luân chuyển khóa; không tự chứng minh chủ thể |

## 4. Xây dựng khóa ánh xạ có phạm vi rõ ràng

Một giá trị tên chỉ có ý nghĩa trong phạm vi mà nó được quản lý. Ví dụ, service-01 có thể xuất hiện trong nhiều tổ chức hoặc nhiều CA. Nếu chỉ dùng giá trị đó, hệ thống có thể ánh xạ nhầm chứng chỉ từ miền tin cậy khác.

Một khóa ánh xạ nên kết hợp:

1. **Nguồn tin cậy:** CA, trust domain hoặc hồ sơ phát hành đã được phê duyệt.
2. **Loại định danh:** URI SAN, directoryName, mã định danh theo OID hoặc dạng tên được hồ sơ quy định.
3. **Giá trị định danh:** mã chủ thể có tính duy nhất trong namespace tương ứng.
4. **Trạng thái hồ sơ:** chủ thể còn hoạt động và được phép xác thực hay không.

Ví dụ khái niệm:

~~~text
Trust domain: ca.corp.example
Identifier type: URI SAN
Identifier value: urn:example:identity:service:billing-api
Mapped principal: principal-7842
~~~

Ở đây, principal-7842 là mã nội bộ của hồ sơ đã được quản lý. Hệ thống không nên tự tạo hồ sơ mới chỉ vì gặp một URI SAN chưa từng thấy, trừ khi có quy trình đăng ký và phê duyệt rõ ràng.

### Vì sao cần ràng buộc với issuer hoặc trust domain?

Hai CA độc lập có thể cấp cùng một URI, Subject DN hoặc CN. Nếu hệ thống tin cậy cả hai CA nhưng ánh xạ chỉ dựa vào giá trị tên, một chứng chỉ từ CA ít tin cậy hơn có thể chiếm cùng danh tính với chứng chỉ hợp lệ.

Kết hợp nguồn tin cậy với loại và giá trị định danh giúp tránh xung đột giữa các miền. Nếu tổ chức muốn hai CA khác nhau cùng cấp chứng chỉ cho một chủ thể, phải khai báo mối liên kết đó trong cấu hình tin cậy và hồ sơ ánh xạ được phê duyệt.

### Không mở rộng tin cậy chỉ vì tên khớp

Một chứng chỉ từ CA không được phép cấp danh tính cho dịch vụ nội bộ không thể trở nên hợp lệ chỉ vì SAN của nó trùng tên với dịch vụ. Trước khi ánh xạ, cần xác minh đường dẫn chứng nhận tới đúng tập CA, mục đích sử dụng và các ràng buộc cấp phát.

## 5. Quy trình ánh xạ danh tính an toàn

Ánh xạ nên diễn ra sau khi chứng chỉ đã vượt qua các kiểm tra xác thực cần thiết:

~~~text
Nhận chứng chỉ và bằng chứng trong phiên
                |
                v
Kiểm tra chữ ký, chuỗi tin cậy và thời hạn
                |
                v
Kiểm tra mục đích, trạng thái thu hồi và ràng buộc
                |
                v
Xác minh bên trình chứng chỉ kiểm soát khóa riêng
                |
                v
Trích xuất định danh theo hồ sơ đã phê duyệt
                |
                v
Kết hợp trust domain + loại tên + giá trị
                |
                v
Tra cứu đúng một chủ thể đang hoạt động?
          /                 \
        Có                   Không / mơ hồ
        |                         |
        v                         v
Ánh xạ sang principal       Từ chối hoặc yêu cầu
đã đăng ký                  xử lý đăng ký có kiểm soát
        |
        v
Áp dụng phân quyền riêng
~~~

### Các bước cụ thể

**Bước 1: xác minh chứng chỉ**

Kiểm tra chữ ký và đường dẫn tới điểm tin cậy được phép, thời hạn, trạng thái thu hồi, danh tính dịch vụ hoặc chủ thể, Key Usage, Extended Key Usage, Name Constraints và critical extensions. Không trích xuất một chuỗi tên rồi ánh xạ trước khi xác minh chứng chỉ.

**Bước 2: xác minh bằng chứng kiểm soát khóa**

Trong TLS hoặc giao thức xác thực tương ứng, xác minh chủ thể đang kiểm soát khóa riêng liên kết với khóa công khai. Chứng chỉ công khai có thể bị sao chép; chỉ chứng minh quyền kiểm soát khóa mới liên kết phiên hiện tại với khóa trong chứng chỉ.

**Bước 3: chọn đúng thuộc tính**

Áp dụng hồ sơ cấp phát để xác định trường định danh chính. Nếu hồ sơ quy định URI SAN là định danh chính, không tự chuyển sang CN hoặc email khi URI SAN thiếu. Fallback không được định nghĩa có thể tạo ra một con đường ánh xạ khác ngoài dự kiến.

**Bước 4: chuẩn hóa theo loại tên**

Chuẩn hóa cần được định nghĩa theo loại GeneralName và hồ sơ. Không áp dụng một phép chuyển đổi chung cho mọi giá trị. Ví dụ, tên DNS có quy tắc so sánh riêng; URI có thành phần scheme, authority, path và quy tắc mã hóa riêng; DN cần xử lý theo semantics X.500. Không được xóa ký tự, giải mã hoặc đổi chữ hoa/thường tùy tiện để ép hai giá trị khớp nhau.

**Bước 5: tra cứu duy nhất**

Kết hợp trust domain, loại định danh và giá trị đã chuẩn hóa để tra cứu. Kết quả phải là đúng một hồ sơ chủ thể đang hoạt động. Nếu không có kết quả, có thể từ chối hoặc chuyển sang quy trình đăng ký được phê duyệt. Nếu có nhiều kết quả, phải từ chối ánh xạ và xử lý xung đột.

**Bước 6: phân quyền**

Sau khi ánh xạ được principal, áp dụng chính sách quyền theo vai trò, tài nguyên, hành động và ngữ cảnh. Không suy ra quyền chỉ từ CN, OU hoặc tên CA nếu không có quy tắc phân quyền đã được phê duyệt.

**Bước 7: ghi nhận**

Ghi nhận chứng chỉ nào đã được ánh xạ tới principal nào, theo trust domain và hồ sơ nào, cùng kết quả xác minh. Không ghi khóa riêng hoặc bí mật phiên.

## 6. Tránh ánh xạ mơ hồ và trùng lặp

Ánh xạ mơ hồ xảy ra khi một chứng chỉ có nhiều giá trị có thể dùng làm định danh, một giá trị khớp nhiều hồ sơ hoặc nhiều nguồn tin cậy cùng cấp một tên mà không có quy tắc phân biệt.

### Một chứng chỉ có nhiều SAN

Một chứng chỉ máy chủ có thể chứa nhiều DNS SAN hoặc URI SAN. Các giá trị đó có thể đại diện cho nhiều tên dịch vụ hợp lệ, nhưng không nhất thiết là nhiều danh tính chủ thể. Hồ sơ cấp phát phải chỉ rõ:

- Có một SAN chính hay nhiều SAN cùng đại diện một chủ thể?
- Có loại SAN nào được phép dùng để ánh xạ?
- Nếu có nhiều URI SAN, chúng phải cùng ánh xạ tới một principal hay không?
- Nếu các SAN trỏ tới các principal khác nhau, chứng chỉ có bị từ chối không?

Không nên chọn SAN đầu tiên, SAN cuối cùng hoặc một SAN ngẫu nhiên theo thứ tự mã hóa. Thứ tự trong chứng chỉ không phải quy tắc phân quyền.

### Một giá trị ánh xạ tới nhiều hồ sơ

Nếu cùng một khóa ánh xạ đã tồn tại cho nhiều principal, đó là xung đột dữ liệu hoặc lỗi thiết kế. Không nên chọn hồ sơ đầu tiên trả về, chọn hồ sơ có quyền cao nhất hoặc tự động gộp tài khoản.

Hệ thống nên từ chối và tạo sự kiện để chủ sở hữu danh tính xử lý. Cần tìm nguyên nhân như CA cấp trùng, tái sử dụng mã, sai namespace hoặc dữ liệu đăng ký không đồng bộ.

### Nhiều chứng chỉ cho cùng một chủ thể

Một principal có thể có nhiều chứng chỉ hợp lệ: chứng chỉ mới và cũ trong giai đoạn chuyển tiếp, chứng chỉ cho các thiết bị khác nhau hoặc chứng chỉ dùng cho mục đích khác nhau. Việc này không nhất thiết là xung đột nếu hồ sơ cho phép nhiều chứng chỉ cùng ánh xạ tới một chủ thể.

Mỗi chứng chỉ vẫn phải được xác minh độc lập và có trạng thái vòng đời riêng. Thu hồi một chứng chỉ không nhất thiết có nghĩa principal phải bị vô hiệu hóa nếu chủ thể còn chứng chỉ khác hợp lệ. Ngược lại, vô hiệu hóa principal có thể cần chặn tất cả chứng chỉ đang ánh xạ tới principal đó.

### Không tự động gộp hai danh tính

Hai chứng chỉ có cùng email hoặc CN không đủ cơ sở để gộp hai tài khoản. Việc hợp nhất principal phải dựa trên quy trình xác minh danh tính và phê duyệt độc lập, có lưu vết.

## 7. Chuẩn hóa giá trị mà không làm thay đổi ý nghĩa

Chuẩn hóa giúp tránh việc cùng một định danh được biểu diễn khác nhau dẫn tới tra cứu sai. Nhưng chuẩn hóa quá mức có thể khiến hai giá trị khác nhau bị coi là giống nhau.

### Quy tắc theo từng loại tên

| Loại tên | Điều cần xác định | Rủi ro nếu chuẩn hóa tùy tiện |
|---|---|---|
| DNS name | Quy tắc chữ hoa/thường, IDNA, dấu chấm cuối và wildcard theo hồ sơ xác minh | Có thể coi nhầm tên khác hoặc mở rộng phạm vi wildcard |
| URI | Scheme, host, port, path, percent-encoding và namespace | Hai URI khác nhau có thể bị gộp hoặc một URI bị diễn giải sai |
| DirectoryName/DN | So sánh theo cấu trúc và quy tắc X.500 | Chuỗi hiển thị khác nhau có thể là cùng DN hoặc ngược lại |
| Email | Quy tắc miền và local-part theo hệ thống sử dụng | Chuyển toàn bộ về chữ thường có thể làm sai semantics |
| IP address | Dạng nhị phân và phạm vi địa chỉ | Chuỗi văn bản khác nhau có thể biểu diễn cùng địa chỉ hoặc sai địa chỉ |

Không nên viết quy tắc chuẩn hóa riêng theo cảm tính. Dùng quy tắc chuẩn của dạng tên và ghi rõ profile mà CA, bên phát hành và bên xác minh cùng áp dụng.

### Giữ nguyên giá trị gốc để kiểm toán

Khi ánh xạ, nên lưu tham chiếu tới chứng chỉ và giá trị định danh gốc được đọc từ chứng chỉ, cùng giá trị chuẩn hóa dùng tra cứu. Điều này giúp điều tra khi hai bên diễn giải khác nhau.

Không nên sửa nội dung chứng chỉ hoặc thay đổi giá trị gốc để phù hợp với hồ sơ nội bộ. Nếu chứng chỉ chứa giá trị sai, cần xử lý ở quy trình cấp phát hoặc thu hồi.

## 8. Vòng đời định danh qua gia hạn và thay khóa

Định danh chủ thể ổn định giúp nhiều chứng chỉ khác nhau có thể ánh xạ về cùng một principal trong vòng đời hợp lệ.

### Gia hạn chứng chỉ, giữ nguyên khóa

Chứng chỉ mới có serial và fingerprint khác, nhưng có thể giữ cùng SPKI và định danh chủ thể. Hệ thống nên xác minh chứng chỉ mới rồi ánh xạ về cùng principal theo định danh chủ thể đã phê duyệt. Không nên tạo principal mới chỉ vì serial thay đổi.

### Thay khóa

Khi thay khóa, SPKI fingerprint thay đổi. Nếu định danh chủ thể không đổi và quy trình cấp phát xác nhận chủ thể vẫn là một, chứng chỉ mới có thể ánh xạ về cùng principal. Cần kiểm tra việc luân chuyển khóa đã được phê duyệt và chứng chỉ mới được cấp đúng chủ thể.

Không nên dùng việc tên SAN khớp đơn thuần để tự động tin khóa mới nếu nguồn cấp phát hoặc CA không được phép cấp định danh đó.

### Thu hồi một chứng chỉ

Thu hồi chứng chỉ làm mất khả năng sử dụng chứng chỉ đó theo chính sách. Nó không nhất thiết xóa principal. Hệ thống cần phân biệt trạng thái của từng chứng chỉ với trạng thái của chủ thể:

- Chứng chỉ bị thu hồi: không được dùng để xác thực.
- Principal bị khóa: mọi chứng chỉ ánh xạ tới principal cần bị từ chối theo chính sách.
- Principal còn hoạt động nhưng một chứng chỉ hết hạn: chủ thể có thể tiếp tục bằng chứng chỉ khác hợp lệ.

### Đổi tên hoặc thay đổi thuộc tính

Nếu người dùng đổi tên hoặc email, mã chủ thể bất biến có thể giữ nguyên. Cần cấp chứng chỉ mới phản ánh thuộc tính cập nhật và duy trì liên kết với cùng principal. Không nên dùng giá trị cũ đã được tái cấp cho người khác để nhận diện người dùng hiện tại.

### Chuyển CA

Khi chuyển từ CA cũ sang CA mới, cùng một định danh SAN có thể xuất hiện dưới hai trust domain. Không nên tự động coi hai chứng chỉ tương đương chỉ vì tên giống nhau. Cần phê duyệt quan hệ giữa CA cũ và CA mới, xác minh quy trình cấp phát và cập nhật bảng ánh xạ có kiểm soát.

## 9. Ngăn giả mạo và chiếm dụng danh tính

Các lỗi ánh xạ có thể biến một chứng chỉ hợp lệ về mật mã thành quyền truy cập sai chủ thể. Một số tình huống cần phòng tránh:

### CA không được phép cấp một định danh nhạy cảm

Nếu hệ thống tin cậy nhiều CA nhưng chỉ một CA được phép cấp mã chủ thể nội bộ, phải giới hạn nguồn cấp. Một chứng chỉ từ CA khác có cùng SAN hoặc CN không được tự động nhận cùng quyền.

### Tái sử dụng định danh

Nếu mã chủ thể cũ được cấp cho người mới, chứng chỉ còn tồn tại của chủ cũ có thể bị ánh xạ sang hồ sơ mới. Cần cấm tái sử dụng mã hoặc có namespace/generation riêng và quy trình kết thúc danh tính rõ ràng.

### Chứng chỉ chứa tên của chủ thể khác

CA phải xác minh quyền yêu cầu các tên trong SAN trước khi phát hành. Bên xác minh cũng cần kiểm tra CA, chính sách và phạm vi tên. Không nên tin tên chỉ vì nó xuất hiện trong chứng chỉ đã được ký.

### Fallback không an toàn

Nếu URI SAN chính thiếu, hệ thống không nên tự động lấy CN hoặc email làm phương án thay thế nếu hồ sơ không cho phép. Kẻ tấn công có thể lợi dụng một trường phụ dễ kiểm soát hơn để đạt ánh xạ không mong muốn.

### Khóa dùng chung

Nếu nhiều thiết bị hoặc người dùng dùng chung một khóa riêng, hệ thống khó xác định ai thực sự tạo bằng chứng trong phiên. Cần cấp khóa riêng theo chủ thể hoặc thiết bị theo chính sách, giới hạn quyền truy cập và tránh sao chép khóa giữa các chủ thể.

## 10. Quy tắc quyết định khi không thể ánh xạ

Hệ thống cần có kết quả rõ ràng cho các trường hợp bất thường:

| Tình huống | Cách xử lý an toàn |
|---|---|
| Không có trường định danh theo hồ sơ | Từ chối ánh xạ; yêu cầu cấp lại chứng chỉ phù hợp |
| Định danh không tồn tại trong danh mục | Từ chối hoặc chuyển sang quy trình đăng ký có phê duyệt |
| Một định danh khớp nhiều principal | Từ chối và xử lý xung đột |
| Nhiều định danh chính trong một chứng chỉ nhưng hồ sơ không quy định | Từ chối vì mơ hồ |
| CA không nằm trong phạm vi được phép cấp định danh | Từ chối |
| Principal đã bị khóa hoặc kết thúc | Từ chối mọi chứng chỉ ánh xạ tới principal đó |
| Chứng chỉ bị thu hồi hoặc không hợp lệ | Từ chối trước khi ánh xạ |
| Không thể chuẩn hóa giá trị theo quy tắc đã định | Từ chối, không tự sửa giá trị |

Nguyên tắc là chỉ ánh xạ khi có đúng một kết quả hợp lệ và có căn cứ tin cậy. Không tìm thấy hoặc có nhiều kết quả không phải lý do để chọn một kết quả gần đúng.

## 11. Quản lý cấu hình và nhật ký ánh xạ

Bảng ánh xạ danh tính là dữ liệu bảo mật quan trọng. Nếu người không có thẩm quyền sửa được ánh xạ, họ có thể chuyển một chứng chỉ hợp lệ sang principal có quyền cao hơn.

### Bảo vệ cấu hình

- Chỉ người hoặc quy trình được ủy quyền mới được tạo, sửa hoặc xóa ánh xạ.
- Yêu cầu phê duyệt độc lập cho thay đổi nguồn CA, namespace hoặc principal đặc quyền.
- Kiểm tra xung đột trước khi kích hoạt ánh xạ mới.
- Có lịch sử phiên bản và khả năng truy vết thay đổi.
- Đồng bộ cấu hình tới các bên xác minh theo kênh bảo vệ tính toàn vẹn.
- Không cho phép client tự khai báo principal hoặc gửi header tùy ý để ghi đè kết quả ánh xạ.

### Thông tin nên ghi nhận

Nhật ký có thể lưu:

- Tham chiếu chứng chỉ, issuer, serial hoặc fingerprint.
- Trust domain và CA đã xác minh.
- Loại định danh được chọn và giá trị đã chuẩn hóa.
- Principal được ánh xạ hoặc lý do từ chối.
- Phiên bản quy tắc ánh xạ và thời điểm áp dụng.
- Kết quả kiểm tra chứng chỉ và bằng chứng kiểm soát khóa.
- Người hoặc quy trình phê duyệt thay đổi ánh xạ.

Không ghi khóa riêng, bí mật phiên hoặc dữ liệu nhạy cảm không cần thiết. Nhật ký cần được bảo vệ khỏi sửa đổi và có thời hạn lưu giữ phù hợp.

## 12. Ví dụ tổng hợp

### Ví dụ A: dùng CN gây ánh xạ nhầm

Hai CA được tin cậy cùng cấp chứng chỉ có CN là gateway. CA thứ nhất được phép cấp chứng chỉ cho hệ thống thanh toán nội bộ; CA thứ hai dùng cho môi trường thử nghiệm.

Nếu hệ thống ánh xạ chỉ bằng CN, chứng chỉ thử nghiệm có thể được gắn với principal của dịch vụ thanh toán thật.

**Cách xử lý:** giới hạn trust domain được phép, dùng định danh theo hồ sơ có namespace và ánh xạ tới principal cụ thể. Không dùng CN làm khóa duy nhất.

### Ví dụ B: gia hạn tạo chứng chỉ mới

Một dịch vụ được cấp chứng chỉ mới với serial và fingerprint khác nhưng giữ nguyên mã chủ thể trong URI SAN. CA phát hành thuộc cùng trust domain và quy trình gia hạn đã được xác minh.

**Cách xử lý:** xác minh chứng chỉ mới, sau đó ánh xạ cùng mã chủ thể về principal hiện có. Lưu cả tham chiếu chứng chỉ cũ và mới để kiểm toán; không tạo principal thứ hai chỉ vì serial thay đổi.

### Ví dụ C: luân chuyển khóa

Một thiết bị giữ nguyên danh tính nhưng thay cặp khóa sau một chu kỳ bảo mật. Chứng chỉ mới có SPKI fingerprint khác, còn định danh chủ thể trong SAN giữ nguyên.

**Cách xử lý:** xác minh việc thay khóa được phê duyệt, CA được phép cấp định danh và chứng chỉ mới hợp lệ. Ánh xạ về cùng principal nếu hồ sơ xác nhận chủ thể không đổi; thu hồi hoặc ngừng chứng chỉ cũ theo kế hoạch.

### Ví dụ D: chuyển CA

CA mới phát hành chứng chỉ chứa cùng URI SAN như CA cũ. Cả hai CA đều có mặt trong một số trust store, nhưng CA mới chưa được phê duyệt cấp định danh cho dịch vụ đó.

**Cách xử lý:** từ chối ánh xạ từ CA mới cho tới khi quan hệ tin cậy và thẩm quyền cấp được phê duyệt. Cùng giá trị URI không tự chứng minh hai chứng chỉ có cùng nguồn gốc tin cậy.

### Ví dụ E: định danh mơ hồ

Một chứng chỉ có hai URI SAN thuộc hai namespace khác nhau và mỗi URI đang ánh xạ tới một principal khác nhau. Hồ sơ cấp phát không quy định hai giá trị này là bí danh của cùng chủ thể.

**Cách xử lý:** từ chối ánh xạ và yêu cầu CA hoặc chủ sở hữu chứng chỉ sửa hồ sơ. Không chọn một URI theo thứ tự xuất hiện.

## 13. Những lỗi thường gặp

- **Dùng CN làm khóa tài khoản:** CN có thể trùng và thay đổi; cần định danh theo hồ sơ có phạm vi rõ.
- **Dùng email làm định danh bất biến:** email có thể đổi hoặc tái sử dụng; nên tách mã chủ thể khỏi thuộc tính liên hệ.
- **Dùng serial làm định danh chủ thể:** serial nhận diện chứng chỉ cụ thể và thường thay đổi khi gia hạn.
- **Dùng fingerprint khóa như danh tính người dùng:** thay khóa làm fingerprint đổi; khóa dùng chung có thể nhập nhiều chủ thể.
- **Bỏ qua CA phát hành:** cùng một tên từ hai trust domain không nhất thiết có cùng thẩm quyền.
- **Chọn SAN đầu tiên:** thứ tự SAN không phải quy tắc chọn principal.
- **Chuẩn hóa mọi tên theo cùng cách:** có thể gộp hai định danh khác nhau hoặc làm thay đổi ý nghĩa.
- **Tự fallback sang trường phụ:** tạo đường ánh xạ ngoài hồ sơ đã phê duyệt.
- **Tự tạo tài khoản khi không tìm thấy ánh xạ:** chứng chỉ lạ có thể được cấp quyền mà chưa qua đăng ký.
- **Không tách trạng thái chứng chỉ và principal:** thu hồi một chứng chỉ có thể không đồng nghĩa khóa toàn bộ chủ thể; khóa principal có thể cần chặn mọi chứng chỉ của chủ thể.
- **Tự động tin CA mới khi chuyển đổi:** cần phê duyệt nguồn cấp và cập nhật ánh xạ có kiểm soát.

## 14. Bài tập tự kiểm tra

1. Phân biệt issuer + serial, certificate fingerprint, SPKI fingerprint và mã chủ thể bất biến. Giá trị nào phù hợp để nhận diện một chứng chỉ, một khóa và một chủ thể?
2. Hai chứng chỉ từ hai CA khác nhau cùng có CN là gateway. Vì sao ánh xạ chỉ bằng CN nguy hiểm? Hãy đề xuất khóa ánh xạ có phạm vi rõ.
3. Một nhân viên đổi email nhưng vẫn là cùng một người. Thiết kế cách giữ nguyên principal trong khi cập nhật chứng chỉ và thuộc tính liên hệ.
4. Một dịch vụ gia hạn chứng chỉ với serial mới nhưng giữ nguyên URI SAN. Nêu các kiểm tra cần làm trước khi ánh xạ chứng chỉ mới về principal cũ.
5. Một thiết bị luân chuyển khóa nhưng giữ nguyên mã chủ thể. Vì sao SPKI fingerprint thay đổi không nhất thiết có nghĩa thiết bị là chủ thể mới?
6. Một chứng chỉ có nhiều URI SAN trỏ tới hai principal khác nhau. Hệ thống nên xử lý thế nào nếu hồ sơ cấp phát không quy định quan hệ giữa chúng?
7. CA mới được đưa vào trust store nhưng chưa được phê duyệt cấp mã chủ thể nội bộ. Chứng chỉ của CA mới có cùng SAN với chứng chỉ cũ. Có nên ánh xạ về cùng principal không? Giải thích.
8. Xây dựng quy trình ánh xạ từ lúc nhận chứng chỉ tới khi phân quyền, nêu rõ thời điểm kiểm tra chuỗi tin cậy, bằng chứng kiểm soát khóa, định danh, tính duy nhất và trạng thái principal.

## Kết luận

Ánh xạ danh tính an toàn cần phân biệt chứng chỉ, khóa và chủ thể. Issuer + serial hoặc fingerprint nhận diện chứng chỉ; SPKI fingerprint và SKI nhận diện khóa; còn principal cần một định danh ổn định được cấp theo hồ sơ có thẩm quyền. SAN có thể mang định danh chủ thể nếu namespace, loại tên, tính duy nhất và vòng đời được kiểm soát. Subject DN, CN, email, DNS name hoặc IP không tự động là khóa chủ thể bất biến. Trước khi ánh xạ, phải xác minh chứng chỉ, nguồn CA và quyền kiểm soát khóa; kết quả tra cứu phải duy nhất. Khi không có kết quả hoặc có mơ hồ, từ chối thay vì chọn gần đúng. Cách làm này giúp gia hạn, thay khóa và chuyển CA không làm nhập nhầm danh tính hoặc chuyển quyền truy cập sang sai chủ thể.
