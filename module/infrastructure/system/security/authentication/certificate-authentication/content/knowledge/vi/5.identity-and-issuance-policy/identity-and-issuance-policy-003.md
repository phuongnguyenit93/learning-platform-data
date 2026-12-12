# Quy tắc đặt Subject, SAN và xác minh quyền sở hữu định danh

## Mục tiêu

Chứng chỉ số liên kết một khóa công khai với một hoặc nhiều định danh. Với chứng chỉ máy chủ, định danh có thể là tên DNS hoặc địa chỉ IP. Với chứng chỉ người dùng, định danh có thể là tên tài khoản hoặc địa chỉ thư điện tử. Với thiết bị và dịch vụ, định danh có thể là URI hoặc một giá trị thuộc không gian tên do tổ chức quản lý.

Việc ghi một tên vào yêu cầu cấp chứng chỉ không chứng minh người yêu cầu có quyền sử dụng tên đó. Nếu CA cấp chứng chỉ chỉ dựa trên nội dung mà bên yêu cầu tự khai báo, một người có thể xin chứng chỉ cho tên miền, tổ chức hoặc thiết bị của người khác. Vì vậy, chính sách cấp chứng chỉ phải xác định rõ định danh nào được phép xuất hiện trong Subject và Subject Alternative Name (SAN), bằng chứng nào được dùng để xác minh quyền kiểm soát định danh, và ai có quyền yêu cầu cấp hoặc gia hạn chứng chỉ.

Bài học thuộc phạm vi SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION: hiểu xác thực bằng chứng chỉ số và các yếu tố liên quan. Nội dung trình bày nguyên tắc bảo mật chung, không phụ thuộc vào ngôn ngữ lập trình hoặc nền tảng triển khai. Sau bài học, bạn có thể:

- Phân biệt Subject Distinguished Name và Subject Alternative Name.
- Chọn loại định danh SAN phù hợp với máy chủ, IP, email, URI, người dùng hoặc thiết bị.
- Hiểu vì sao Common Name không nên được dùng làm cơ chế thay thế SAN cho xác minh tên máy chủ hiện đại.
- Phân biệt việc chứng minh quyền kiểm soát định danh với việc chứng minh quyền sở hữu khóa riêng.
- Xác định bằng chứng cần thu thập trước khi CA cấp chứng chỉ.
- Đánh giá CSR, quy trình xác minh, quy tắc chuẩn hóa tên và rủi ro cấp sai chứng chỉ.
- Thiết kế chính sách gia hạn, thay đổi định danh và thu hồi phù hợp.

## 1. Subject và SAN biểu diễn điều gì?

Trong chứng chỉ X.509, Subject mô tả chủ thể mà chứng chỉ được cấp cho. Subject thường được biểu diễn dưới dạng Distinguished Name (DN), gồm một hoặc nhiều thuộc tính như Common Name (CN), Organization (O), Organizational Unit (OU), Country (C) và các thuộc tính tên khác.

SAN là phần mở rộng Subject Alternative Name. Nó chứa các định danh thay thế hoặc định danh chính mà bên sử dụng chứng chỉ cần xác minh, chẳng hạn:

- Tên DNS của máy chủ.
- Địa chỉ IP.
- Địa chỉ email.
- URI xác định một dịch vụ hoặc chủ thể.
- Một số dạng định danh khác được biểu diễn bằng otherName theo hồ sơ áp dụng.

Subject và SAN không phải là bằng chứng tự xác minh. Chúng là các thông tin định danh được đưa vào nội dung chứng chỉ và được CA ký. Bên nhận cần xác minh chữ ký, chuỗi tin cậy, mục đích sử dụng và đối chiếu định danh theo giao thức hoặc chính sách tương ứng.

### Subject Distinguished Name

Một DN có thể chứa nhiều thuộc tính, ví dụ:

~~~text
C = VN
O = Example Organization
OU = Platform Operations
CN = api.example.test
~~~

Các thuộc tính DN giúp mô tả chủ thể trong một ngữ cảnh quản trị. Tuy nhiên, chúng không tự bảo đảm tính duy nhất trên toàn cầu. Hai tổ chức có thể có tên giống nhau; một chuỗi CN có thể không đủ để xác định duy nhất một máy chủ; OU thường chỉ có ý nghĩa trong hệ thống đặt tên nội bộ.

Khi CA đưa tên tổ chức hoặc đơn vị vào Subject, CA cần xác minh thông tin đó theo chính sách cấp chứng chỉ. Việc người yêu cầu tự ghi tên tổ chức vào CSR không phải bằng chứng rằng người đó đại diện cho tổ chức.

### Subject Alternative Name

SAN được dùng để biểu diễn các định danh mà ứng dụng hoặc giao thức cần kiểm tra. Một chứng chỉ máy chủ có thể chứa nhiều DNS name nếu máy chủ phục vụ nhiều tên hợp lệ. Một chứng chỉ thiết bị có thể dùng URI hoặc otherName theo một hồ sơ định danh đã thống nhất.

Ví dụ minh họa:

~~~text
Subject:
  O = Example Organization
  CN = api.example.test

Subject Alternative Name:
  DNS: api.example.test
  DNS: api.internal.example.test
  IP Address: 192.0.2.20
  URI: spiffe://example.test/ns/payments/sa/api
~~~

Đây là ví dụ về hình thức biểu diễn. Việc đưa một tên vào SAN chỉ hợp lệ khi CA đã xác minh người yêu cầu có quyền yêu cầu chứng chỉ cho định danh đó và định danh phù hợp với mục đích sử dụng.

### Subject có thể rỗng không?

Trong hồ sơ PKIX của X.509, Subject có thể rỗng nếu chứng chỉ sử dụng SAN để chứa định danh chủ thể và SAN được đánh dấu critical theo quy tắc tương ứng. Nếu Subject không rỗng, các thuộc tính DN và SAN có thể cùng xuất hiện. Cách thể hiện cần tuân thủ hồ sơ chứng chỉ và chính sách của CA.

Không nên tự suy luận rằng Subject rỗng là chứng chỉ không có danh tính. Một số loại chứng chỉ xác định danh tính chủ yếu qua SAN hoặc một extension chuyên biệt.

## 2. Chọn loại SAN phù hợp với định danh

Mỗi loại SAN có quy tắc biểu diễn và xác minh riêng. Không nên lấy một chuỗi tên rồi đặt vào bất kỳ loại SAN nào chỉ vì nó có vẻ dễ dùng.

| Loại SAN | Dùng để biểu diễn | Ví dụ | Cách đối chiếu điển hình |
|---|---|---|---|
| dNSName | Tên DNS | api.example.test | So khớp với tên DNS mà client định truy cập |
| iPAddress | Địa chỉ IP | 192.0.2.20 | So khớp địa chỉ IP theo dạng địa chỉ, không phải chuỗi DNS |
| rfc822Name | Địa chỉ email | operator@example.test | Đối chiếu địa chỉ email theo chính sách xác minh |
| uniformResourceIdentifier | URI | spiffe://example.test/ns/payments/sa/api | Đối chiếu scheme, authority và các thành phần theo hồ sơ URI |
| otherName | Định danh theo kiểu mở rộng | Định danh thiết bị theo một OID được thống nhất | Dùng quy tắc riêng của hồ sơ định danh |

### DNS name

SAN kiểu dNSName thường được sử dụng cho chứng chỉ máy chủ. Nếu client truy cập api.example.test, nó cần xác minh chứng chỉ có định danh DNS phù hợp với tên đó theo quy tắc của giao thức.

Một chứng chỉ có CN là api.example.test nhưng không có SAN DNS phù hợp có thể không được chấp nhận bởi các client tuân theo quy tắc xác minh tên máy chủ hiện đại. Do đó, chính sách cấp chứng chỉ máy chủ nên đặt tên DNS cần xác minh vào SAN.

### Địa chỉ IP

Nếu client kết nối bằng địa chỉ IP, chứng chỉ cần có SAN kiểu iPAddress tương ứng. Một giá trị IP được viết dưới dạng văn bản trong dNSName hoặc CN không tương đương với SAN kiểu địa chỉ IP.

Ví dụ, client kết nối trực tiếp đến 192.0.2.20 cần đối chiếu SAN iPAddress. Nếu client truy cập qua api.example.test, nó đối chiếu DNS name. Cùng một máy chủ có thể cần cả hai loại SAN nếu cả hai cách truy cập đều được hỗ trợ.

### Địa chỉ email

SAN kiểu rfc822Name có thể dùng để biểu diễn địa chỉ email. CA cần xác minh người yêu cầu kiểm soát hộp thư hoặc có thẩm quyền yêu cầu chứng chỉ cho địa chỉ đó theo chính sách. Việc kiểm soát một hộp thư không tự chứng minh danh tính pháp lý của cá nhân hoặc quyền đại diện cho tổ chức.

### URI và định danh dịch vụ

URI SAN có thể biểu diễn định danh workload, dịch vụ hoặc thực thể trong một hệ thống có quy tắc đặt tên rõ ràng. Bên cấp chứng chỉ và bên xác minh phải thống nhất:

- Scheme nào được phép.
- Namespace hoặc authority nào được quản lý.
- Ai có quyền cấp định danh trong namespace đó.
- Cách chuẩn hóa và so khớp URI.
- Các thành phần nào có ý nghĩa bảo mật và thành phần nào chỉ mang tính mô tả.

Không nên xem hai URI là tương đương chỉ vì chúng có cùng một phần chuỗi. Quy tắc so khớp phải theo hồ sơ định danh cụ thể; so sánh chuỗi tùy tiện có thể tạo ra nhầm lẫn về namespace hoặc quyền sở hữu.

## 3. Common Name không thay thế SAN trong xác minh tên máy chủ

Common Name là một thuộc tính trong Subject DN. Trong các hệ thống cũ, một số client từng dùng CN để tìm tên máy chủ khi SAN không có. Quy tắc xác minh dịch vụ TLS hiện đại dựa trên các định danh phù hợp trong SAN; không nên thiết kế hệ thống mới dựa vào việc fallback sang CN.

Các lý do quan trọng:

- Subject DN có thể chứa nhiều thuộc tính phục vụ quản trị, không phải tất cả đều là định danh máy chủ.
- CN không có cấu trúc loại định danh rõ ràng như dNSName hoặc iPAddress.
- Một chứng chỉ có thể đại diện cho nhiều tên DNS, IP hoặc URI.
- Các client và thư viện cũ có thể xử lý CN khác nhau, dẫn đến kết quả xác minh không nhất quán.
- Việc dùng CN thay SAN làm mờ ranh giới giữa mô tả chủ thể và định danh dịch vụ cần đối chiếu.

Chính sách cấp chứng chỉ máy chủ nên yêu cầu SAN phù hợp và không dựa vào CN để bù cho SAN thiếu hoặc sai.

### Wildcard DNS name

Wildcard có thể được sử dụng trong một số hồ sơ chứng chỉ máy chủ, ví dụ *.example.test. Tuy nhiên, wildcard không có nghĩa là mọi tên thuộc mọi cấp bên dưới đều được khớp. Quy tắc xác minh tên máy chủ thường giới hạn wildcard ở nhãn bên trái và áp dụng điều kiện cụ thể của giao thức.

Ví dụ, *.example.test có thể khớp api.example.test theo quy tắc phù hợp, nhưng không nên giả định nó khớp v1.api.example.test. Cũng không nên cho phép wildcard quá rộng như *.test hoặc các mẫu có thể bao phủ nhiều ranh giới quản trị khác nhau.

Wildcard làm tăng phạm vi tên mà một khóa có thể đại diện. Nếu khóa riêng bị lộ, tác động có thể lan tới nhiều hostname. Vì vậy, chỉ cấp wildcard khi nhu cầu rõ ràng, phạm vi được quản lý chặt và quy trình bảo vệ khóa đủ mạnh.

## 4. Xác minh quyền kiểm soát định danh

Khi một bên yêu cầu chứng chỉ, CA phải xác minh họ có quyền yêu cầu chứng chỉ cho các định danh trong Subject và SAN. Cách xác minh phụ thuộc loại định danh và mức độ bảo đảm cần thiết.

Điểm quan trọng: **quyền kiểm soát định danh không giống quyền sở hữu khóa riêng**. Hai việc này cần được chứng minh riêng.

- Xác minh quyền kiểm soát định danh trả lời: người yêu cầu có quyền sử dụng tên DNS, địa chỉ email, danh tính tổ chức hoặc định danh thiết bị này không?
- Proof of Possession (PoP) trả lời: người yêu cầu có kiểm soát khóa riêng tương ứng với khóa công khai được đưa vào yêu cầu không?

Một người có thể tạo cặp khóa và ký CSR thành công nhưng không có quyền yêu cầu chứng chỉ cho api.example.test. Ngược lại, quản trị viên có thể kiểm soát tên miền nhưng cần bảo đảm khóa riêng được tạo và lưu giữ bởi đúng hệ thống hoặc thiết bị sẽ sử dụng chứng chỉ.

### Xác minh quyền kiểm soát tên DNS

Các phương pháp phổ biến gồm:

**Thử thách DNS:** CA yêu cầu người đăng ký tạo một bản ghi TXT hoặc một giá trị xác minh theo tên miền. CA truy vấn DNS để kiểm tra giá trị thử thách đã được công bố đúng. Phương pháp này phù hợp khi người đăng ký có quyền quản lý vùng DNS.

**Thử thách HTTP:** CA yêu cầu người đăng ký đặt một nội dung thử thách tại một đường dẫn được quy định trên máy chủ của tên miền. CA truy cập URL tương ứng và xác minh nội dung. Phương pháp này chứng minh quyền kiểm soát endpoint phục vụ tên miền theo điều kiện thử thách; nó cần được bảo vệ khỏi việc chuyển hướng hoặc cấu hình sai.

**Xác minh qua kênh quản trị:** tổ chức có thể dùng hệ thống quản lý tên miền hoặc quy trình phê duyệt nội bộ để xác nhận người yêu cầu được phép cấp chứng chỉ cho tên đó.

Các phương pháp này chứng minh khả năng kiểm soát tên miền hoặc hạ tầng tương ứng tại thời điểm xác minh. Chúng không nhất thiết chứng minh quyền sở hữu pháp lý của tên miền, danh tính cá nhân đứng sau yêu cầu hoặc quyền kiểm soát vĩnh viễn.

### Xác minh địa chỉ email

Để cấp chứng chỉ cho địa chỉ email, CA có thể gửi mã xác minh hoặc yêu cầu phản hồi tới hộp thư đó. Người yêu cầu phải hoàn thành thử thách trong thời hạn quy định.

Việc xác minh hộp thư chứng minh quyền truy cập hộp thư tại thời điểm thử thách. Nếu chứng chỉ cần khẳng định danh tính cá nhân hoặc vai trò trong tổ chức, CA cần thêm quy trình xác minh danh tính hoặc xác minh thẩm quyền đại diện phù hợp. Không nên suy ra danh tính pháp lý chỉ từ khả năng nhận email.

### Xác minh tổ chức và cá nhân

Với chứng chỉ có Subject chứa tên tổ chức hoặc định danh cá nhân, CA có thể cần xác minh:

- Sự tồn tại của tổ chức qua nguồn dữ liệu đáng tin cậy.
- Tên pháp lý, địa chỉ hoặc mã định danh tổ chức.
- Người yêu cầu có quyền đại diện hoặc được ủy quyền hay không.
- Quan hệ giữa người yêu cầu, tổ chức và tên miền hoặc dịch vụ được ghi trong chứng chỉ.
- Các tài liệu hoặc phê duyệt có còn hiệu lực tại thời điểm cấp hay không.

Mức độ kiểm tra phụ thuộc hồ sơ chứng chỉ và mức bảo đảm mà hệ thống yêu cầu. Không nên coi mọi chứng chỉ có trường Organization là chứng chỉ đã được xác minh danh tính tổ chức ở cùng một mức độ.

### Xác minh thiết bị và workload

Với thiết bị hoặc workload, định danh có thể được tạo bởi hệ thống quản lý tài sản, nền tảng cấp phát thiết bị, hệ thống định danh workload hoặc một cơ quan quản lý nội bộ.

Quy trình nên xác minh:

- Thiết bị hoặc workload đã được đăng ký trong hệ thống quản lý.
- Người hoặc dịch vụ yêu cầu cấp chứng chỉ được phép đại diện cho thiết bị đó.
- Định danh được yêu cầu thuộc namespace do tổ chức kiểm soát.
- Khóa công khai được gắn với đúng thiết bị hoặc workload.
- Việc thu hồi và thay thế thiết bị sẽ cập nhật trạng thái chứng chỉ tương ứng.

Nếu thiết bị được cấp phát tự động, không được chỉ dựa vào một giá trị serial do thiết bị tự khai báo. Cần có gốc tin cậy cho thông tin đó, chẳng hạn quy trình đăng ký an toàn, chứng thực phần cứng hoặc thông tin cấp phát được ký bởi hệ thống quản lý.

## 5. CSR là yêu cầu, không phải bằng chứng về quyền đối với mọi tên

Certificate Signing Request (CSR) là yêu cầu ký chứng chỉ do bên yêu cầu tạo. CSR thường chứa khóa công khai, Subject được yêu cầu và có thể có các extension được đề nghị như SAN. CSR được ký bằng khóa riêng tương ứng để chứng minh người tạo kiểm soát khóa đó tại thời điểm tạo yêu cầu.

Một quy trình điển hình:

~~~mermaid
sequenceDiagram
    participant R as Người yêu cầu
    participant CA as CA / hệ thống đăng ký
    participant V as Bộ xác minh định danh

    R->>R: Tạo cặp khóa
    R->>CA: Gửi CSR đã ký
    CA->>CA: Kiểm tra cấu trúc và chữ ký CSR
    CA->>V: Yêu cầu xác minh Subject và SAN
    V-->>CA: Trả kết quả và phạm vi được xác minh
    CA->>CA: Áp dụng chính sách cấp phát
    CA-->>R: Phát hành hoặc từ chối chứng chỉ
~~~

CA cần phân biệt ba câu hỏi:

1. CSR có hợp lệ về cấu trúc và chữ ký không?
2. Người yêu cầu có quyền yêu cầu chứng chỉ cho từng định danh không?
3. Định danh, mục đích và thuộc tính yêu cầu có được chính sách CA cho phép không?

Chữ ký CSR chỉ hỗ trợ câu hỏi đầu tiên về quyền kiểm soát khóa riêng. Nó không chứng minh người yêu cầu kiểm soát tên miền hoặc đại diện cho tổ chức được ghi trong Subject.

### Không sao chép mù quáng Subject và SAN từ CSR

CSR là dữ liệu do người yêu cầu cung cấp. CA không nên tự động ký tất cả Subject, SAN, Key Usage hoặc EKU được đề nghị mà không kiểm tra chính sách.

Một quy trình cấp chứng chỉ an toàn nên:

- Xác thực danh tính tài khoản hoặc thực thể gửi yêu cầu.
- Xác minh từng định danh được yêu cầu.
- Kiểm tra người yêu cầu có quyền yêu cầu loại chứng chỉ và mục đích đó.
- Chỉ đưa vào chứng chỉ các tên đã được xác minh và được chính sách cho phép.
- Áp dụng Key Usage, EKU, Basic Constraints và thời hạn theo hồ sơ của CA.
- Ghi lại quyết định cấp phát và bằng chứng xác minh cần thiết.

CA có thể bỏ qua hoặc thay thế các extension do CSR đề nghị bằng giá trị được xác định bởi profile. Việc người yêu cầu có thể ký CSR không cho phép họ tự cấp quyền CA, tự chọn EKU tùy ý hoặc thêm tên của bên thứ ba.

## 6. Chuẩn hóa và so khớp định danh

Tên định danh có thể được biểu diễn theo nhiều dạng. Nếu hệ thống cấp chứng chỉ và hệ thống xác minh chuẩn hóa khác nhau, chúng có thể hiểu một chuỗi theo hai cách khác nhau. Điều này tạo ra rủi ro xác thực sai hoặc cho phép một tên gần giống được xem như tên hợp lệ.

### DNS và tên quốc tế hóa

Tên DNS có thể có dạng Unicode hoặc dạng ASCII tương thích với DNS thông qua quy tắc IDNA. Hệ thống cần thống nhất cách chuyển đổi, kiểm tra và lưu tên trước khi cấp chứng chỉ.

Các vấn đề cần xem xét:

- Chuyển đổi tên quốc tế hóa sang dạng A-label theo quy tắc phù hợp.
- Chuẩn hóa chữ hoa/chữ thường của tên DNS.
- Xử lý dấu chấm cuối biểu thị tên miền tuyệt đối.
- Không bỏ qua hoặc tự ý biến đổi nhãn DNS.
- Phát hiện ký tự tương đồng về hình thức (homoglyph) có thể gây nhầm lẫn.
- Áp dụng quy tắc wildcard nhất quán ở cả phía cấp và phía xác minh.

Không nên tự viết thuật toán so khớp tên dựa trên việc xóa ký tự hoặc so sánh chuỗi tùy tiện. Hãy dùng quy tắc chuẩn hóa và xác minh được xác định bởi hồ sơ giao thức hoặc thư viện tin cậy.

### IP address

Địa chỉ IPv4 và IPv6 có nhiều cách biểu diễn văn bản. SAN iPAddress chứa giá trị địa chỉ ở dạng dữ liệu địa chỉ, không phải một chuỗi DNS. Bên xác minh nên so sánh giá trị địa chỉ theo quy tắc của giao thức, tránh so sánh hai chuỗi văn bản có thể biểu diễn cùng một địa chỉ theo cách khác nhau.

### URI

URI có các thành phần như scheme, authority, path, query và fragment. Hồ sơ định danh phải xác định thành phần nào có ý nghĩa và cách so khớp. Không nên tùy tiện chuyển chữ hoa/thường, giải mã phần trăm hoặc chuẩn hóa path vì các thao tác đó có thể thay đổi ý nghĩa của định danh trong một namespace cụ thể.

### Distinguished Name

DN có thể có nhiều Relative Distinguished Name và thuộc tính. Cách biểu diễn văn bản của cùng một DN có thể khác nhau tùy quy tắc hiển thị và chuẩn hóa. Khi so sánh DN, không nên chỉ so chuỗi hiển thị bằng mắt; cần dùng quy tắc so sánh X.509/LDAP phù hợp với ngữ cảnh.

## 7. Ràng buộc tên và giới hạn phạm vi CA

Ngoài việc xác minh từng tên được yêu cầu, PKI có thể áp dụng Name Constraints để giới hạn không gian tên mà một CA trung gian được phép cấp chứng chỉ.

Ví dụ, một CA nội bộ có thể bị giới hạn chỉ cấp chứng chỉ cho các tên thuộc example.test hoặc một namespace URI đã xác định. Khi một đường dẫn chứa Name Constraints, bên xác thực phải kiểm tra các định danh trong chứng chỉ thực thể cuối có nằm trong phạm vi được phép hay không.

Name Constraints và xác minh quyền kiểm soát định danh giải quyết hai lớp khác nhau:

- CA kiểm tra người yêu cầu có quyền yêu cầu định danh cụ thể hay không.
- Name Constraints giới hạn những định danh mà CA hoặc nhánh PKI đó được phép đại diện trong một đường dẫn tin cậy.

Name Constraints không thay thế bước xác minh quyền kiểm soát. Một tên nằm trong phạm vi được phép của CA không có nghĩa mọi người gửi CSR đều có quyền yêu cầu tên đó.

Tương tự, một chứng chỉ có SAN hợp lệ về cú pháp vẫn có thể bị từ chối nếu tên không nằm trong phạm vi Name Constraints, không phù hợp với EKU hoặc vi phạm chính sách của trust anchor.

## 8. Gia hạn, thay đổi định danh và thu hồi

Quyền kiểm soát định danh có thể thay đổi theo thời gian. Một tên miền có thể chuyển chủ thể quản lý, nhân viên có thể rời tổ chức, thiết bị có thể bị mất hoặc workload có thể bị xóa. Chứng chỉ đã cấp không nên được xem là bằng chứng vĩnh viễn rằng chủ thể hiện tại vẫn có quyền đối với định danh.

### Gia hạn

Khi gia hạn, CA cần xác định chính sách có yêu cầu xác minh lại định danh hay không. Không nên mặc định việc chứng chỉ cũ từng được cấp đồng nghĩa người yêu cầu hiện tại vẫn được quyền gia hạn.

Tùy loại định danh và thời hạn chứng chỉ, có thể yêu cầu:

- Thực hiện lại thử thách kiểm soát DNS hoặc email.
- Xác nhận tài khoản hoặc quan hệ tổ chức vẫn hoạt động.
- Kiểm tra thiết bị hoặc workload còn được đăng ký.
- Kiểm tra khóa cũ có được tiếp tục dùng hay đã được thay mới.
- Xác nhận người yêu cầu vẫn có quyền cấp phát trong namespace đó.

### Thay đổi SAN

Nếu cần thêm, xóa hoặc đổi SAN, đó là thay đổi phạm vi định danh mà chứng chỉ đại diện. CA phải xác minh các định danh mới và kiểm tra quyền yêu cầu cho từng tên. Không nên coi việc một SAN đã được xác minh là bằng chứng cho các SAN khác trong cùng chứng chỉ.

Ví dụ, quyền kiểm soát api.example.test không tự chứng minh quyền kiểm soát admin.example.test hoặc một tên thuộc miền khác. Mỗi tên cần được kiểm tra theo chính sách.

### Thu hồi

Chứng chỉ có thể cần thu hồi khi:

- Khóa riêng bị lộ hoặc nghi ngờ bị sử dụng trái phép.
- Tên miền hoặc tài khoản không còn thuộc quyền kiểm soát của chủ thể.
- Thiết bị bị mất, bị thay thế hoặc bị loại khỏi hệ thống.
- Người yêu cầu không còn được ủy quyền đại diện cho tổ chức.
- Chứng chỉ được cấp sai định danh hoặc sai mục đích.
- CA phát hiện bằng chứng xác minh không hợp lệ hoặc có hành vi gian lận.

Quy trình thu hồi cần xác định ai có quyền yêu cầu, cách xác minh yêu cầu, cách cập nhật trạng thái và cách thông báo cho các bên phụ thuộc.

## 9. Rủi ro khi xác minh định danh không đầy đủ

### Cấp sai tên miền

Nếu CA chỉ kiểm tra chữ ký CSR mà không xác minh quyền kiểm soát tên DNS, người yêu cầu có thể lấy chứng chỉ cho tên miền của người khác. Khi đó, nếu khóa riêng của kẻ tấn công được sử dụng trong một endpoint giả mạo và client tin CA đó, chứng chỉ có thể hỗ trợ một cuộc tấn công giả mạo máy chủ.

### Chiếm quyền DNS hoặc hạ tầng xác minh

Một bên kiểm soát DNS tạm thời có thể hoàn thành thử thách xác minh tên miền. Vì vậy, CA và tổ chức cần bảo vệ tài khoản DNS, phân quyền thay đổi bản ghi, ghi log và phát hiện thay đổi bất thường. Thử thách HTTP cũng cần bảo vệ máy chủ, đường dẫn và cơ chế triển khai nội dung thử thách.

### Nhầm tên gần giống

Tên Unicode hoặc tên miền có ký tự tương đồng có thể đánh lừa người quản trị hoặc người dùng. Quy trình đăng ký cần hiển thị định danh ở dạng chuẩn hóa và có thể bổ sung cảnh báo cho tên dễ nhầm.

### CSR yêu cầu quyền vượt mức

CSR có thể yêu cầu nhiều SAN, wildcard, EKU hoặc thuộc tính CA. Nếu CA ký nguyên trạng mà không kiểm tra, chứng chỉ có thể mang phạm vi quyền lớn hơn người yêu cầu được phép có. CA cần áp dụng profile và allowlist phù hợp.

### Tái sử dụng bằng chứng xác minh

Một challenge cũ bị phát lại có thể bị dùng sai để chứng minh quyền kiểm soát ở thời điểm mới. Thử thách nên có tính ngẫu nhiên, gắn với yêu cầu cụ thể, có thời hạn ngắn và chỉ được chấp nhận một lần theo quy trình. Hệ thống cần ngăn một phản hồi cũ được dùng cho một tên hoặc tài khoản khác.

### Nhầm lẫn giữa định danh và quyền truy cập

Chứng chỉ chứng minh một khóa gắn với một định danh theo chính sách cấp phát. Nó không tự cấp quyền truy cập mọi tài nguyên. Ứng dụng phải ánh xạ định danh đã xác thực vào vai trò, nhóm, tenant hoặc chính sách ủy quyền tương ứng.

## 10. Ví dụ thiết kế chính sách cấp chứng chỉ

Giả sử một tổ chức vận hành các dịch vụ sau:

- api.example.test là API công khai.
- billing.example.test là dịch vụ thanh toán nội bộ.
- Một workload có định danh URI trong namespace của tổ chức.
- Nhân viên có thể được cấp chứng chỉ xác thực client.

Một chính sách có thể được thiết kế như sau:

| Loại chứng chỉ | Subject / SAN được phép | Bằng chứng cần xác minh | Quy tắc bổ sung |
|---|---|---|---|
| Máy chủ công khai | SAN DNS cho hostname đã đăng ký | Quyền kiểm soát DNS hoặc phương thức xác minh tên miền được chấp nhận | EKU serverAuth; thời hạn theo profile |
| Máy chủ nội bộ | SAN DNS trong namespace nội bộ | Quyền quản trị tên và phê duyệt của chủ dịch vụ | Giới hạn CA và phạm vi tên |
| Workload | SAN URI trong namespace được quản lý | Workload được đăng ký và được cấp quyền yêu cầu định danh | Gắn khóa với workload; thu hồi khi workload bị xóa |
| Nhân viên | SAN email hoặc định danh người dùng theo profile | Xác minh danh tính và quan hệ với tổ chức | EKU clientAuth nếu phù hợp; thu hồi khi mất tư cách |

Đây chỉ là ví dụ thiết kế. Mức độ xác minh và loại SAN thực tế phải tuân theo tiêu chuẩn, quy định và chính sách của tổ chức. Không phải mọi chứng chỉ đều cần Subject chứa tên cá nhân hoặc tên tổ chức; một số hệ thống dựa chủ yếu vào SAN hoặc định danh nội bộ.

### Luồng quyết định cấp chứng chỉ

~~~mermaid
flowchart TD
    Start["Nhận yêu cầu / CSR"]
    Parse["Kiểm tra cấu trúc và chữ ký CSR"]
    Identity["Xác minh tài khoản và quyền yêu cầu"]
    Names["Xác minh từng Subject / SAN"]
    Policy["Kiểm tra profile, mục đích và phạm vi"]
    Issue["Phát hành chứng chỉ"]
    Reject["Từ chối hoặc yêu cầu bổ sung"]
    Start --> Parse
    Parse -->|"Không hợp lệ"| Reject
    Parse -->|"Hợp lệ"| Identity
    Identity -->|"Không đủ quyền"| Reject
    Identity -->|"Được phép"| Names
    Names -->|"Có tên chưa xác minh"| Reject
    Names -->|"Tên hợp lệ"| Policy
    Policy -->|"Vi phạm chính sách"| Reject
    Policy -->|"Đạt yêu cầu"| Issue
~~~

Quy trình cho thấy chữ ký CSR chỉ là một bước. CA cần kiểm tra quyền yêu cầu, từng định danh và profile trước khi phát hành.

## 11. Checklist review Subject, SAN và quyền kiểm soát định danh

Trước khi cấp hoặc chấp nhận chứng chỉ, hãy kiểm tra:

- [ ] Subject được dùng cho mục đích nào và có cần chứa DN hay không?
- [ ] Các định danh cần xác minh có nằm trong SAN đúng loại không?
- [ ] DNS name, IP address, email, URI hoặc otherName được biểu diễn đúng kiểu?
- [ ] Xác minh tên máy chủ dựa trên SAN phù hợp, không phụ thuộc fallback CN?
- [ ] Wildcard có giới hạn phạm vi và không bao phủ namespace ngoài dự kiến?
- [ ] Người yêu cầu có quyền yêu cầu từng SAN cụ thể không?
- [ ] Bằng chứng kiểm soát DNS, email, tổ chức, thiết bị hoặc workload có còn hiệu lực không?
- [ ] CSR có chữ ký hợp lệ và chứng minh quyền kiểm soát khóa riêng tương ứng không?
- [ ] CA có áp dụng profile riêng thay vì sao chép mù quáng extension từ CSR không?
- [ ] Tên đã được chuẩn hóa theo quy tắc phù hợp và tránh nhầm lẫn Unicode chưa?
- [ ] Name Constraints và chính sách CA có giới hạn đúng namespace không?
- [ ] Gia hạn hoặc thay đổi SAN có yêu cầu xác minh lại không?
- [ ] Có quy trình thu hồi khi mất quyền kiểm soát định danh hoặc khóa riêng không?
- [ ] Ứng dụng có tách xác thực danh tính khỏi quyết định ủy quyền không?

## 12. Bài tập phân tích

Một nhóm vận hành yêu cầu cấp chứng chỉ cho các định danh sau:

1. api.example.test
2. 192.0.2.40
3. operator@example.test
4. spiffe://example.test/ns/finance/sa/settlement
5. *.example.test

Hãy xác định:

- Mỗi định danh nên được đưa vào loại SAN nào?
- Bằng chứng nào chứng minh người yêu cầu có quyền yêu cầu từng định danh?
- Ai quản lý namespace hoặc tài nguyên mà định danh đại diện?
- Nếu CSR có chữ ký hợp lệ nhưng người gửi không kiểm soát tên miền, CA nên quyết định thế nào?
- Nếu người yêu cầu kiểm soát tên miền nhưng khóa riêng được tạo bởi một hệ thống khác, cần xác minh điều gì để gắn đúng khóa với đúng chủ thể?
- Wildcard có mở rộng phạm vi đại diện đến mức không cần thiết không?
- Khi tên miền hoặc workload được chuyển sang chủ thể khác, chứng chỉ hiện tại cần được xử lý ra sao?

**Gợi ý tự kiểm tra:**

- Tên DNS dùng dNSName; địa chỉ IP dùng iPAddress; địa chỉ email dùng rfc822Name; URI dùng uniformResourceIdentifier; wildcard là mẫu DNS theo quy tắc xác minh hostname.
- Chữ ký CSR chứng minh quyền kiểm soát khóa riêng, không chứng minh quyền kiểm soát tên DNS, hộp thư hoặc namespace URI.
- CA cần xác minh quyền yêu cầu từng định danh và chỉ phát hành các SAN đã được chấp thuận.
- Khi quyền kiểm soát định danh thay đổi, cần đánh giá việc thu hồi hoặc cấp chứng chỉ mới thay vì để chứng chỉ cũ tiếp tục đại diện cho chủ thể trước.

Subject và SAN xác định những định danh mà chứng chỉ tuyên bố đại diện. CA phải xác minh người yêu cầu có quyền sử dụng từng định danh và có quyền yêu cầu cấp chứng chỉ cho mục đích đó. Chữ ký CSR chỉ chứng minh quyền kiểm soát khóa riêng tương ứng; nó không thay thế xác minh DNS, email, tổ chức, thiết bị hoặc namespace. Khi các bước này được tách bạch, chứng chỉ mới liên kết đúng khóa với đúng định danh và phạm vi tin cậy mà hệ thống dự định.
