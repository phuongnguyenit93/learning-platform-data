# Chọn thuộc tính SAN được quản trị làm định danh ổn định

## Mục tiêu

Subject Alternative Name (SAN) trong chứng chỉ X.509 có thể chứa nhiều loại tên và định danh. Một chứng chỉ có thể mang tên DNS, địa chỉ IP, địa chỉ email, URI hoặc một định danh có kiểu riêng. Những giá trị này không có cùng ý nghĩa và cũng không có cùng vòng đời. Tên DNS có thể đổi khi dịch vụ chuyển máy chủ; địa chỉ IP có thể được cấp lại; hộp thư có thể đổi chủ; trong khi một định danh workload được cấp trong namespace do tổ chức quản lý có thể được duy trì ổn định qua nhiều lần thay khóa.

Khi hệ thống dùng chứng chỉ để ánh xạ sang một tài khoản, thiết bị, workload hoặc dịch vụ, cần chọn thuộc tính SAN có nguồn quản trị rõ ràng và quy tắc sử dụng nhất quán. Nếu chọn một thuộc tính dễ thay đổi hoặc so khớp không đúng kiểu, cùng một chứng chỉ có thể bị ánh xạ sang nhiều chủ thể khác nhau, hoặc hai chủ thể khác nhau có thể bị xem là một.

Bài học thuộc phạm vi SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION: hiểu xác thực bằng chứng chỉ số và các yếu tố liên quan. Nội dung trình bày nguyên tắc PKI và bảo mật chung, không phụ thuộc ngôn ngữ lập trình hoặc nền tảng triển khai. Sau bài học, bạn có thể:

- Phân biệt các loại GeneralName thường gặp trong SAN và mục đích sử dụng của chúng.
- Chọn định danh chính dựa trên namespace được quản trị, tính duy nhất và vòng đời.
- Phân biệt tên dùng để định tuyến hoặc hiển thị với định danh dùng để nhận diện chủ thể.
- Xây dựng quy tắc chuẩn hóa và so khớp riêng cho từng loại SAN.
- Ngăn va chạm, nhầm namespace, tái sử dụng định danh và ánh xạ chéo tenant.
- Thiết kế quy trình ánh xạ chứng chỉ đã xác minh sang principal nội bộ.
- Kiểm thử thay khóa, gia hạn, đổi tên, thu hồi và thay đổi cơ quan cấp chứng chỉ.

## 1. SAN biểu diễn nhiều loại tên khác nhau

SAN là extension trong chứng chỉ X.509 dùng để mang các định danh của chủ thể. Mỗi giá trị SAN có một kiểu dữ liệu (GeneralName). Kiểu này quan trọng: cùng một chuỗi ký tự nhưng được mã hóa dưới hai kiểu SAN khác nhau không mặc nhiên mang cùng ý nghĩa.

Các loại thường gặp:

| Loại SAN | Ý nghĩa điển hình | Ví dụ minh họa | Đặc điểm vòng đời |
|---|---|---|---|
| dNSName | Tên DNS của máy chủ hoặc dịch vụ | **api.example.test** | Có thể đổi, chuyển chủ thể quản lý hoặc trỏ sang hạ tầng khác |
| iPAddress | Địa chỉ IP của endpoint | **192.0.2.25** | Có thể được cấp lại, thay đổi theo mạng hoặc môi trường |
| rfc822Name | Địa chỉ email | **operator@example.test** | Alias, hộp thư và quyền sở hữu có thể thay đổi |
| uniformResourceIdentifier | Định danh dạng URI trong namespace đã quy định | **urn:example:workload:payments:prod:api-042** | Có thể ổn định nếu namespace và quy tắc cấp phát được quản trị |
| otherName | Định danh có kiểu riêng, được xác định bằng OID | Mã định danh thiết bị theo profile tổ chức | Có thể ổn định nếu OID, cấu trúc và cơ quan cấp phát được quản trị |
| directoryName | Distinguished Name | **CN=Device 042,O=Example** | Có thể đổi theo cơ cấu tổ chức và quy tắc đặt tên |
| registeredID | Định danh dạng OID | OID của một loại hoặc namespace | Thường xác định loại/không gian tên; không tự động là ID duy nhất của một chủ thể |

Ví dụ chỉ nhằm minh họa hình thức. Một giá trị chỉ trở thành định danh có ý nghĩa bảo mật khi profile chứng chỉ xác định ai được cấp giá trị đó, cách xác minh quyền yêu cầu và cách bên nhận diễn giải nó.

### Không phải SAN nào cũng là định danh ổn định

Một thuộc tính SAN có thể rất hữu ích cho một mục đích nhưng không phù hợp làm khóa nhận diện lâu dài.

- DNS name thường phù hợp để xác minh tên máy chủ mà client định kết nối. Nó có thể không đại diện cho một workload duy nhất nếu hostname được chuyển giữa các máy.
- IP address mô tả vị trí mạng tại một thời điểm. Nó thường thay đổi khi tài nguyên được cấp phát lại.
- Email có thể đại diện cho hộp thư, nhưng hộp thư có thể được chuyển giao hoặc alias có thể trỏ sang người khác.
- URI hoặc otherName có thể mang định danh ổn định nếu namespace được kiểm soát và không tái sử dụng tùy tiện.
- DN có thể mô tả tổ chức hoặc chủ thể, nhưng tên hiển thị và cấu trúc đơn vị có thể thay đổi theo thời gian.

Cần xác định trước hệ thống muốn nhận diện điều gì: một cá nhân, một tài khoản, một thiết bị vật lý, một workload, một dịch vụ logic hay một endpoint cụ thể. Không có loại SAN nào tự động là lựa chọn tốt nhất cho mọi loại chủ thể.

## 2. Phân biệt định danh với tên định tuyến và tên hiển thị

Một hệ thống có thể dùng nhiều tên cho cùng một thực thể:

- Tên DNS để tìm endpoint.
- Địa chỉ IP để định tuyến gói tin.
- Tên hiển thị để người vận hành dễ nhận biết.
- URI hoặc mã định danh để tham chiếu ổn định tới chủ thể.
- Email để liên hệ hoặc xác định hộp thư.

Các tên này có thể cùng xuất hiện trong SAN, nhưng không nên được thay thế lẫn nhau trong mọi quyết định bảo mật.

Ví dụ, một chứng chỉ máy chủ có:

~~~text
Subject Alternative Name:
  DNS: api.payments.example.test
  IP Address: 192.0.2.25
  URI: urn:example:service:payments:production:api
~~~

Trong ví dụ này:

- DNS name được dùng để đối chiếu tên máy chủ mà client truy cập.
- IP address mô tả một endpoint mạng có thể thay đổi.
- URI được chọn làm định danh của dịch vụ logic trong namespace do tổ chức quản lý.

Nếu ứng dụng cần ánh xạ chứng chỉ sang principal **payments-api-production**, nó nên lấy định danh từ thuộc tính đã được profile quy định. Không nên lấy SAN đầu tiên, chọn giá trị dài nhất hoặc fallback sang IP khi URI bị thiếu.

### Xác minh tên máy chủ và ánh xạ principal là hai quyết định riêng

Khi kết nối TLS tới **api.payments.example.test**, client xác minh DNS SAN phù hợp với hostname mong đợi. Việc này xác minh chứng chỉ đại diện cho endpoint theo quy tắc tên máy chủ.

Một hệ thống nhận chứng chỉ máy khách có thể cần ánh xạ URI SAN hoặc otherName sang danh tính workload. Việc hostname của một workload hợp lệ không tự chứng minh workload đó có principal hoặc quyền ứng dụng nào.

Hãy viết rõ trong profile:

- SAN nào dùng để xác minh tên endpoint.
- SAN nào dùng làm định danh chính của chủ thể.
- SAN nào chỉ là alias hoặc thông tin bổ sung.
- Thuộc tính nào không được dùng cho ánh xạ quyền truy cập.

## 3. Tiêu chí chọn một định danh SAN ổn định

Một thuộc tính SAN phù hợp làm định danh chính nên đáp ứng các tiêu chí sau.

### Có cơ quan quản trị rõ ràng

Phải xác định ai có quyền tạo, cấp, sửa và thu hồi định danh. Cơ quan quản trị có thể là tổ chức, bộ phận quản lý thiết bị, đơn vị quản lý danh tính hoặc hệ thống đăng ký workload.

Không nên để người yêu cầu tự chọn một chuỗi bất kỳ rồi xem chuỗi đó là định danh đã được xác thực. CA hoặc Registration Authority (RA) phải xác minh yêu cầu theo chính sách trước khi ký chứng chỉ.

### Duy nhất trong một phạm vi được xác định

Một định danh phải duy nhất trong namespace và trust domain đã công bố. Cần trả lời:

- Duy nhất trong toàn tổ chức, trong một tenant hay chỉ trong một môi trường?
- Hai tổ chức độc lập có thể cấp cùng một giá trị không?
- Có phân biệt production và test không?
- Có phân biệt cá nhân với workload không?
- Khi đổi tên hoặc xóa chủ thể, giá trị cũ có được cấp lại không?

Một chuỗi chỉ duy nhất trong một cơ sở dữ liệu cục bộ chưa chắc duy nhất khi được so sánh giữa nhiều CA hoặc nhiều tenant.

### Ổn định trong vòng đời của chủ thể

Định danh chính nên tồn tại qua các thay đổi không làm thay đổi danh tính logic, chẳng hạn:

- Gia hạn chứng chỉ.
- Thay khóa riêng và khóa công khai.
- Di chuyển workload sang máy chủ khác.
- Thay địa chỉ IP.
- Đổi hostname vận hành nhưng vẫn giữ nguyên dịch vụ logic.
- Luân chuyển CA trong cùng trust domain theo kế hoạch.

Nếu mỗi lần thay máy hoặc thay khóa lại tạo ra một principal mới ngoài ý muốn, định danh đang phản ánh hạ tầng tạm thời thay vì chủ thể cần nhận diện.

### Không tái sử dụng gây nhầm danh tính

Khi một principal bị xóa hoặc ngừng hoạt động, định danh cũ nên được giữ trạng thái đã nghỉ hưu (retired) hoặc bị chặn tái sử dụng. Nếu tổ chức cần cấp định danh mới cho một chủ thể khác, hãy tạo giá trị mới.

Tái sử dụng **device-042** cho thiết bị khác có thể khiến chứng chỉ cũ, log cũ hoặc mapping cache bị hiểu thành danh tính mới. Nếu có yêu cầu tái sử dụng, cần thêm thế hệ (generation), thời điểm hiệu lực hoặc một cơ chế phân biệt được quy định rõ; không nên tái sử dụng âm thầm.

### Có thể xác minh và chuẩn hóa an toàn

Giá trị phải có cú pháp rõ, có quy tắc chuẩn hóa và có cách so khớp không mơ hồ. Hệ thống cần giữ nguyên kiểu SAN và diễn giải theo profile của kiểu đó. Không chuyển mọi GeneralName thành chuỗi văn bản rồi so sánh tùy tiện.

### Phù hợp với mức độ riêng tư

Email, tên cá nhân và DN có thể chứa thông tin cá nhân hoặc thông tin tổ chức. Nếu một mã định danh chuyên dụng đáp ứng nhu cầu, tránh đưa dữ liệu cá nhân vào SAN chỉ để tiện tra cứu. Định danh nên tiết lộ lượng thông tin tối thiểu cần thiết cho bên xác minh.

## 4. Chọn loại SAN theo loại chủ thể

Bảng sau đưa ra hướng dẫn lựa chọn. Quyết định cuối cùng phải phù hợp với profile chứng chỉ và hệ thống quản trị định danh.

| Chủ thể cần nhận diện | SAN thường phù hợp | Điều kiện để dùng làm định danh chính | Cần thận trọng |
|---|---|---|---|
| Máy chủ theo hostname công khai | dNSName | DNS được quản lý, quyền cấp chứng chỉ cho tên được xác minh, mapping có quy tắc chuyển quyền | Hostname có thể chuyển chủ thể hoặc trỏ sang endpoint khác |
| Endpoint truy cập bằng IP | iPAddress | Địa chỉ được quản lý và gắn với tài nguyên có vòng đời rõ | IP thường là locator, không phải danh tính bền vững |
| Hộp thư hoặc danh tính email | rfc822Name | Quyền kiểm soát hộp thư và quy tắc tái cấp địa chỉ được quản lý | Alias, mailbox reassignment và quyền riêng tư |
| Dịch vụ hoặc workload logic | URI | Scheme, authority và namespace được tổ chức quản trị; định danh không tái sử dụng | Phải có quy tắc so khớp riêng cho scheme |
| Thiết bị hoặc chủ thể theo hồ sơ riêng | otherName | OID, cấu trúc dữ liệu, cơ quan cấp và quy tắc xác minh được chuẩn hóa | Bộ xác minh phải hiểu đúng OID và kiểu ASN.1 |
| Chủ thể trong thư mục tổ chức | directoryName | Quy tắc DN, namespace và vòng đời được quản lý | Tên tổ chức/đơn vị có thể thay đổi |
| Loại định danh hoặc tổ chức theo OID | registeredID | Profile quy định rõ cách liên kết OID với principal cụ thể | OID thường nhận diện loại hoặc namespace, không nhất thiết nhận diện một cá nhân |

### Gợi ý cho workload và dịch vụ

Đối với workload, một URI SAN có namespace được quản trị thường là lựa chọn hữu ích để biểu diễn danh tính logic. URI có thể mang các thành phần như trust domain, môi trường, nhóm dịch vụ và mã chủ thể.

Ví dụ minh họa:

~~~text
urn:example:identity:workload:payments:production:api-042
~~~

Profile cần định nghĩa:

- **example** là namespace minh họa thuộc quyền quản trị nào.
- **payments** là tenant, miền nghiệp vụ hay nhóm dịch vụ.
- **production** là môi trường và được phân biệt với test ra sao.
- **api-042** là ID của dịch vụ logic hay một instance cụ thể.
- Ai được cấp URI này và bằng chứng nào xác nhận quyền yêu cầu.
- Khi workload bị xóa, URI được nghỉ hưu hay được phép cấp lại.

Nếu muốn định danh từng instance riêng biệt, phải dùng ID instance có vòng đời riêng. Không nên dùng cùng một URI cho một dịch vụ logic và mọi instance nếu chính sách cần phân biệt chúng.

## 5. Quản trị namespace và quyền cấp định danh

Một định danh ổn định chỉ có ý nghĩa khi namespace được quản lý. Namespace xác định phạm vi mà một cơ quan có quyền cấp và diễn giải các giá trị.

### Xác định chủ sở hữu namespace

Mỗi namespace cần có:

- Chủ sở hữu chịu trách nhiệm về chính sách cấp phát.
- Phạm vi tổ chức, tenant, môi trường hoặc loại chủ thể.
- Cơ chế xác minh người hoặc hệ thống gửi yêu cầu.
- Quy tắc định dạng và chuẩn hóa.
- Quy tắc duy nhất và chống tái sử dụng.
- Quy trình đổi tên, thu hồi, nghỉ hưu và phục hồi.
- Danh sách CA/profile được phép phát hành định danh thuộc namespace.

Không nên để nhiều nhóm cùng cấp ID trong một namespace mà không có quy tắc phân vùng. Nếu cần phân quyền theo nhóm, hãy dành vùng tên hoặc tiền tố riêng và xác định ai có quyền tạo giá trị trong vùng đó.

### Phân tách quyền đăng ký và quyền phát hành

Người yêu cầu có thể gửi CSR chứa SAN được đề nghị, nhưng CA không nên ký nguyên trạng chỉ vì CSR có chữ ký hợp lệ. Quy trình cần xác minh:

1. Tài khoản hoặc workload gửi yêu cầu đã được xác thực.
2. Chủ thể có quyền yêu cầu định danh trong namespace tương ứng.
3. Định danh chưa được cấp cho principal khác.
4. Profile chứng chỉ cho phép loại SAN và mục đích yêu cầu.
5. Khóa công khai và bằng chứng sở hữu khóa đáp ứng yêu cầu.
6. Kết quả phê duyệt được ghi nhận và liên kết với giao dịch cấp chứng chỉ.

Chữ ký CSR chứng minh khả năng sử dụng khóa riêng tương ứng; nó không chứng minh quyền cấp hoặc sử dụng một URI, DNS name, email hay mã thiết bị.

### Không để CA tự tạo ý nghĩa cho SAN

CA chịu trách nhiệm thực thi profile và ký chứng chỉ. Ý nghĩa nghiệp vụ của định danh phải được thống nhất giữa cơ quan đăng ký, CA, hệ thống xác minh và ứng dụng tiêu thụ chứng chỉ.

Nếu một CA cấp URI SAN **urn:example:identity:workload:payments:production:api-042**, mọi bên liên quan phải hiểu cùng một namespace, cùng một cách phân tích và cùng một quy tắc ánh xạ. Một bên không được diễn giải giá trị đó thành người dùng, trong khi bên khác diễn giải thành dịch vụ.

## 6. Phạm vi trust domain phải nằm trong quy tắc ánh xạ

Không nên ánh xạ chỉ dựa trên chuỗi SAN. Hai CA độc lập có thể cấp cùng một giá trị URI hoặc DNS name cho các chủ thể khác nhau. Ngay cả khi chuỗi giống hệt nhau, danh tính và mức bảo đảm có thể khác.

Một khóa ánh xạ nên xét ít nhất:

- Trust domain hoặc namespace authority đã được cấu hình.
- Profile chứng chỉ và mục đích sử dụng.
- Kiểu SAN.
- Giá trị SAN sau khi chuẩn hóa theo quy tắc của kiểu đó.
- Tenant hoặc môi trường nếu chúng là ranh giới bảo mật.

Có thể biểu diễn khóa tra cứu khái quát:

~~~text
(trust-domain, certificate-profile, SAN-type, canonical-SAN-value)
    -> internal-principal
~~~

Trust domain nên đại diện cho một phạm vi tin cậy được quản trị, không nhất thiết là dấu vân tay của một chứng chỉ CA đơn lẻ. Nếu CA được xoay vòng trong cùng PKI, danh tính logic có thể tiếp tục ổn định theo trust domain và profile đã được phê duyệt.

### Vì sao không dùng riêng SAN value?

Giả sử hai tổ chức độc lập cùng cấp URI **urn:example:service:billing**. Nếu hệ thống chỉ tra cứu chuỗi URI, chứng chỉ từ tổ chức không được phép có thể bị ánh xạ sang principal của tổ chức còn lại.

Ràng buộc trust domain giúp ngăn việc một tên hợp lệ trong namespace này được sử dụng để nhận danh tính trong namespace khác.

### Phân biệt môi trường và tenant

Một chứng chỉ test không được ánh xạ sang principal production chỉ vì SAN có cùng chuỗi. Tương tự, một tenant không được dùng định danh của tenant khác.

Có thể tách namespace ngay trong URI, nhưng ứng dụng vẫn phải kiểm tra trust domain và profile. Không nên dựa vào một thành phần chuỗi đơn lẻ nếu nó không được CA xác minh và bảo vệ bởi chính sách cấp phát.

## 7. Chuẩn hóa và so khớp theo kiểu SAN

Chuẩn hóa giúp tránh các biểu diễn khác nhau của cùng một định danh bị hiểu thành nhiều principal. Tuy nhiên, chuẩn hóa quá mức có thể làm hai giá trị khác nhau trở thành một. Vì vậy, mỗi loại SAN phải có quy tắc riêng.

### dNSName

DNS name không phân biệt chữ hoa và chữ thường theo quy tắc DNS. Tên quốc tế hóa cần được xử lý theo profile IDNA thích hợp. Hệ thống cần xác định rõ cách xử lý dấu chấm cuối và wildcard.

- Chuyển tên sang dạng chuẩn theo quy tắc IDNA được chọn.
- So khớp DNS name theo quy tắc hostname, không dùng so sánh chuỗi tùy tiện.
- Không xóa nhãn hoặc ký tự để cố làm hai tên trở nên giống nhau.
- Chỉ chấp nhận wildcard nếu profile cho phép và giới hạn đúng phạm vi.
- Không xem wildcard như định danh duy nhất của một instance.

Ví dụ **API.EXAMPLE.TEST** và **api.example.test** có thể biểu diễn cùng một DNS name sau chuẩn hóa phù hợp. Nhưng **api.example.test** và **api.other.test** không được gộp chỉ vì có chung một phần chuỗi.

### iPAddress

SAN kiểu iPAddress chứa dữ liệu địa chỉ IP, không phải tên DNS dạng văn bản. Hệ thống nên so sánh giá trị địa chỉ theo dạng dữ liệu chuẩn, không so sánh hai chuỗi hiển thị có thể biểu diễn cùng một địa chỉ theo cách khác nhau.

Không chuyển một chuỗi **192.0.2.25** trong dNSName thành iPAddress bằng suy đoán. Kiểu SAN phải được kiểm tra đúng theo chứng chỉ.

### rfc822Name

Email có phần local-part và domain với quy tắc so sánh khác nhau. Không nên tự động chuyển toàn bộ địa chỉ thành chữ thường vì có hệ thống xử lý local-part theo cách phân biệt chữ hoa/chữ thường.

Profile cần xác định cách chuẩn hóa domain, cách xử lý địa chỉ quốc tế hóa nếu được hỗ trợ và cách xử lý alias. Nếu email có thể được cấp lại cho người khác, không nên dùng địa chỉ đó làm định danh bền vững của một cá nhân mà không có cơ chế quản trị vòng đời.

### uniformResourceIdentifier

URI có scheme, authority, path và có thể có query hoặc fragment. Không có một phép chuẩn hóa chuỗi chung an toàn cho mọi scheme và mọi namespace.

Profile cần định nghĩa:

- Scheme được phép.
- Authority hoặc trust domain được quản lý.
- Cấu trúc path và thành phần nào mang định danh.
- Có cho phép query hoặc fragment không.
- Quy tắc chữ hoa/chữ thường cho từng thành phần.
- Quy tắc mã hóa phần trăm và ký tự Unicode.
- So khớp toàn bộ URI hay một định danh đã phân tích theo schema.

Không tùy tiện chuyển toàn bộ URI thành chữ thường, giải mã mọi ký tự hoặc loại bỏ dấu phân cách. Những thao tác đó có thể thay đổi ý nghĩa hoặc tạo va chạm.

### otherName

otherName là định danh có kiểu được xác định qua OID và giá trị đi kèm. Profile cần định nghĩa OID, kiểu ASN.1, cấu trúc dữ liệu, encoding, quy tắc so sánh và cơ quan có quyền cấp giá trị.

Bên xác minh phải kiểm tra đúng OID và đúng kiểu dữ liệu. Không được coi hai otherName có OID khác nhau là cùng một loại chỉ vì phần văn bản hiển thị giống nhau.

### directoryName và registeredID

Nếu dùng directoryName, cần áp dụng quy tắc so sánh Distinguished Name phù hợp thay vì so sánh chuỗi hiển thị. Cần kiểm soát việc đổi tên tổ chức, OU hoặc thuộc tính DN.

registeredID là OID. OID thường chỉ ra một loại hoặc namespace. Nếu muốn dùng nó để nhận diện một chủ thể cụ thể, profile phải quy định rõ cách kết hợp OID với giá trị định danh khác; không nên xem riêng OID của một loại chứng chỉ là ID cá nhân.

## 8. Chọn định danh chính khi chứng chỉ có nhiều SAN

Một chứng chỉ có thể chứa nhiều SAN để hỗ trợ các mục đích khác nhau. Hệ thống cần có quy tắc xác định thuộc tính nào được dùng làm định danh chính trong từng ngữ cảnh.

Ví dụ:

~~~text
Subject Alternative Name:
  DNS: api.payments.example.test
  IP Address: 192.0.2.25
  URI: urn:example:identity:workload:payments:production:api-042
~~~

Một profile có thể quy định:

- DNS SAN dùng cho xác minh hostname của dịch vụ.
- IP SAN dùng cho kết nối trực tiếp bằng IP khi được hỗ trợ.
- URI SAN là định danh workload dùng để ánh xạ principal.
- Không fallback sang DNS hoặc IP nếu URI SAN chính bị thiếu hoặc không hợp lệ.

Quy tắc này giúp tránh trường hợp cùng một chứng chỉ được ánh xạ thành principal khác nhau tùy theo thứ tự SAN hoặc cách ứng dụng chọn trường.

### Tránh chọn SAN theo thứ tự xuất hiện

Không nên:

- Lấy SAN đầu tiên trong extension.
- Chọn bất kỳ SAN nào có thể phân tích thành chuỗi.
- Dùng DNS nếu URI không tồn tại mà không có chính sách fallback.
- Gộp mọi SAN thành một chuỗi chung.
- Tự chọn một SAN có vẻ gần với tên tài khoản.

Thứ tự GeneralName trong SAN không nên mang ý nghĩa ưu tiên principal nếu profile không quy định rõ. Quy tắc chọn phải được cấu hình và kiểm thử độc lập với thứ tự mã hóa.

### Xử lý nhiều định danh chính

Nếu profile cho phép nhiều SAN cùng loại, cần xác định một trong các mô hình:

- Tất cả giá trị đều là alias được ánh xạ về cùng một principal.
- Mỗi giá trị đại diện cho một principal riêng và chứng chỉ chỉ được dùng trong ngữ cảnh tương ứng.
- Một giá trị được xác định là định danh chính, các giá trị còn lại chỉ phục vụ xác minh endpoint.
- Nhiều giá trị không được phép và chứng chỉ phải bị từ chối nếu xuất hiện.

Nếu có nhiều kết quả ánh xạ khác nhau, hệ thống phải coi là mơ hồ và từ chối hoặc chuyển sang quy trình xử lý được phê duyệt. Không chọn tùy tiện một kết quả để tiếp tục.

## 9. Quy trình ánh xạ chứng chỉ sang principal

Ánh xạ chỉ nên diễn ra sau khi chứng chỉ đã qua xác minh PKI. Một luồng tham khảo:

~~~mermaid
flowchart TD
    Cert["Nhận chứng chỉ"]
    Path["Xác minh chuỗi và trust anchor"]
    Policy["Kiểm tra thời hạn, thu hồi, KU, EKU và profile"]
    Select["Chọn loại SAN chính theo profile"]
    Canon["Phân tích và chuẩn hóa đúng kiểu SAN"]
    Scope["Ràng buộc trust domain, tenant và môi trường"]
    Lookup["Tra cứu namespace registry"]
    Unique{"Một principal đang hoạt động?"}
    Principal["Xác định principal"]
    Authz["Áp dụng chính sách ủy quyền"]
    Reject["Từ chối hoặc xử lý theo quy trình lỗi"]

    Cert --> Path --> Policy --> Select --> Canon --> Scope --> Lookup --> Unique
    Unique -->|"Có, duy nhất"| Principal --> Authz
    Unique -->|"Không có hoặc mơ hồ"| Reject
    Path -->|"Không hợp lệ"| Reject
    Policy -->|"Không đạt"| Reject
~~~

### Các bước cần thực hiện

1. Xác minh chữ ký chứng chỉ và đường dẫn tới trust anchor được phép.
2. Kiểm tra thời hạn, trạng thái thu hồi, Basic Constraints, Key Usage, EKU và các extension bắt buộc.
3. Xác định profile chứng chỉ và vai trò dự kiến: máy chủ, client, thiết bị hay workload.
4. Chọn đúng loại SAN đã được profile chỉ định làm định danh chính.
5. Phân tích và chuẩn hóa giá trị theo quy tắc của kiểu SAN.
6. Kết hợp với trust domain, namespace authority, tenant và môi trường.
7. Tra cứu registry để tìm principal đang hoạt động.
8. Từ chối nếu không tìm thấy, có nhiều kết quả hoặc mapping đã bị thu hồi.
9. Chỉ sau khi principal được xác định mới áp dụng chính sách ủy quyền.

### Không biến mapping thành bước thay thế xác minh PKI

Một bản ghi trong registry không làm chứng chỉ sai chữ ký trở nên hợp lệ. Tương tự, SAN khớp với một principal không khắc phục được chứng chỉ đã hết hạn, bị thu hồi, sai EKU hoặc không có đường dẫn tin cậy.

Mapping trả lời câu hỏi: “Chứng chỉ hợp lệ này đại diện cho principal nào trong hệ thống?”. Xác minh PKI trả lời câu hỏi: “Chứng chỉ này có được phép tin cậy theo chuỗi và chính sách không?”. Hai bước cần tách biệt.

## 10. Vòng đời định danh và chứng chỉ

Định danh ổn định cần được quản lý xuyên suốt vòng đời của chủ thể.

### Gia hạn và thay khóa

Khi chứng chỉ được gia hạn hoặc khóa được thay mới, định danh logic có thể giữ nguyên nếu chủ thể không thay đổi và quyền yêu cầu vẫn hợp lệ.

Ví dụ:

- Chứng chỉ cũ có URI SAN xác định workload **api-042**.
- Workload tạo cặp khóa mới.
- CA xác minh quyền yêu cầu lại URI đó và phát hành chứng chỉ mới.
- Hệ thống tiếp tục ánh xạ URI về cùng principal, nhưng kiểm tra khóa và chứng chỉ mới độc lập.

Không dùng serial number của chứng chỉ làm định danh lâu dài của workload vì serial thay đổi theo lần phát hành. Serial phù hợp để nhận diện một chứng chỉ cụ thể trong kiểm toán và thu hồi.

### Đổi tên và di chuyển hạ tầng

Nếu DNS name hoặc IP thay đổi nhưng dịch vụ logic vẫn là cùng một principal, mapping chính có thể giữ nguyên trong khi alias endpoint được cập nhật theo quy trình.

Nếu URI hoặc otherName chính thay đổi, cần quyết định đó là đổi thuộc tính của cùng principal hay tạo một principal mới. Quyết định cần được ghi nhận trong registry và có thời điểm hiệu lực rõ.

### Xóa chủ thể và nghỉ hưu định danh

Khi người dùng, thiết bị hoặc workload không còn tồn tại:

- Vô hiệu hóa principal.
- Thu hồi chứng chỉ còn hiệu lực nếu cần.
- Gỡ quyền truy cập và alias liên quan.
- Đánh dấu định danh đã nghỉ hưu.
- Xóa hoặc hết hạn cache mapping.
- Giữ hồ sơ kiểm toán theo chính sách.

Không cấp lại ngay định danh cũ cho chủ thể mới. Một chứng chỉ cũ hoặc bản sao lưu cũ có thể vẫn mang giá trị đó; tái sử dụng có thể làm chứng chỉ cũ bị hiểu nhầm thành danh tính mới.

### Xoay vòng CA

Khi CA được thay thế, principal không nhất thiết phải thay đổi. Mapping nên dựa trên trust domain và profile được phê duyệt, trong khi danh sách CA tin cậy được cập nhật theo quy trình chuyển đổi.

Không nên dùng fingerprint của chứng chỉ CA làm định danh duy nhất của namespace nếu điều đó khiến mọi principal đổi danh tính chỉ vì CA được cấp chứng chỉ mới. Tuy nhiên, hệ thống vẫn phải xác minh issuer hiện tại thuộc trust domain được phép.

## 11. Các rủi ro khi chọn hoặc ánh xạ SAN sai

### Va chạm định danh

Hai chủ thể khác nhau có thể dùng cùng chuỗi SAN nếu namespace không có quy tắc duy nhất hoặc hệ thống không ràng buộc trust domain. Một tra cứu chỉ dựa trên chuỗi có thể ánh xạ nhầm principal.

**Giảm thiểu:** kết hợp trust domain, profile, loại SAN và giá trị chuẩn hóa; duy trì registry duy nhất; từ chối kết quả mơ hồ.

### Tái sử dụng định danh

Một email, DNS name hoặc mã thiết bị có thể được cấp cho chủ thể khác sau khi chủ thể cũ rời hệ thống. Chứng chỉ cũ vẫn chứa giá trị đó.

**Giảm thiểu:** quản lý trạng thái nghỉ hưu, không tái sử dụng giá trị nhạy cảm, kiểm tra quyền tại thời điểm cấp và thu hồi chứng chỉ khi quyền thay đổi.

### Nhầm lẫn kiểu SAN

Cùng chuỗi hiển thị có thể xuất hiện dưới dNSName, URI hoặc otherName. Nếu hệ thống bỏ kiểu rồi so sánh chuỗi, các namespace khác nhau có thể bị gộp.

**Giảm thiểu:** giữ GeneralName type trong dữ liệu mapping; kiểm tra OID và encoding; chỉ so sánh theo profile của đúng kiểu.

### Canonicalization collision

Hai giá trị khác nhau có thể bị biến thành cùng một giá trị sau khi hệ thống xóa ký tự, chuyển chữ hoa/thường hoặc giải mã không đúng.

**Giảm thiểu:** dùng quy tắc chuẩn hóa chuẩn và cụ thể; không tự viết phép biến đổi chung; kiểm thử các trường hợp Unicode, dấu phân cách và encoding.

### Wildcard được dùng làm danh tính duy nhất

Wildcard DNS có thể đại diện cho nhiều hostname trong phạm vi quy tắc xác minh. Nó không tự xác định một instance cụ thể.

**Giảm thiểu:** chỉ dùng wildcard cho mục đích hostname nếu profile cho phép; không ánh xạ wildcard thành principal duy nhất của một máy hoặc workload.

### Ánh xạ chéo tenant hoặc môi trường

Một chứng chỉ test có thể chứa chuỗi giống định danh production. Nếu hệ thống không ràng buộc môi trường và trust domain, chứng chỉ test có thể được nhận thành principal production.

**Giảm thiểu:** tách trust domain, CA hoặc profile; đưa tenant/môi trường vào namespace; kiểm tra nguồn cấp chứng chỉ trước khi mapping.

### Namespace bị chiếm quyền

Nếu kẻ tấn công có thể đăng ký SAN trong namespace hợp lệ hoặc CA cấp sai, mapping có thể nhận diện chứng chỉ của kẻ tấn công thành principal thật.

**Giảm thiểu:** kiểm soát quyền đăng ký, phê duyệt thay đổi, bảo vệ tài khoản quản trị namespace, kiểm tra bằng chứng cấp phát và giám sát các yêu cầu bất thường.

### Mapping cache lỗi thời

Một principal đã bị xóa hoặc đổi quyền nhưng cache vẫn ánh xạ SAN cũ sang principal đó.

**Giảm thiểu:** có thời hạn cache phù hợp, cơ chế vô hiệu hóa, phiên bản mapping và kiểm tra trạng thái principal trước thao tác nhạy cảm.

## 12. Thiết kế registry định danh

Một registry hỗ trợ ánh xạ SAN nên lưu các thuộc tính cần thiết để giải thích và kiểm toán quyết định.

| Trường dữ liệu | Mục đích |
|---|---|
| Trust domain | Xác định phạm vi PKI được chấp nhận |
| Certificate profile | Xác định loại chứng chỉ và vai trò |
| SAN type | Phân biệt dNSName, URI, otherName và các kiểu khác |
| Canonical value | Giá trị sau chuẩn hóa theo profile |
| Principal ID | ID nội bộ ổn định của chủ thể |
| Namespace owner | Đơn vị chịu trách nhiệm cấp và quản lý giá trị |
| Tenant/environment | Ranh giới phân tách nếu áp dụng |
| Status | Active, suspended, retired hoặc trạng thái tương đương |
| Valid from / until | Thời điểm mapping có hiệu lực |
| Created / changed by | Nguồn tạo và thay đổi bản ghi |
| Approval reference | Bằng chứng phê duyệt hoặc giao dịch đăng ký |
| Version | Hỗ trợ cache invalidation và kiểm toán thay đổi |

Registry không nên lưu khóa riêng. Có thể lưu serial chứng chỉ, fingerprint hoặc tham chiếu để phục vụ kiểm toán, nhưng các giá trị đó nhận diện chứng chỉ cụ thể chứ không thay thế định danh principal.

### Kiểm soát thay đổi

Mọi thay đổi mapping có thể làm thay đổi danh tính hoặc quyền truy cập. Do đó:

- Chỉ vai trò được ủy quyền mới được thêm hoặc sửa mapping.
- Thay đổi định danh chính cần phê duyệt theo mức rủi ro.
- Không ghi đè lịch sử thay đổi mà không để lại dấu vết.
- Có khả năng thu hồi mapping khẩn cấp.
- Kiểm tra các chứng chỉ đang hoạt động trước khi nghỉ hưu một định danh.
- Đồng bộ thay đổi đến các hệ thống tiêu thụ và cache.

## 13. Ví dụ thiết kế chính sách ánh xạ

Một tổ chức có ba nhóm chủ thể: máy chủ dịch vụ, workload nội bộ và thiết bị quản lý. Tổ chức quyết định:

- DNS SAN dùng cho xác minh hostname của máy chủ.
- URI SAN dùng làm định danh chính của workload.
- otherName theo OID nội bộ dùng làm định danh chính của thiết bị.
- Email SAN chỉ dùng khi profile xác thực hộp thư yêu cầu, không dùng làm ID nhân viên bền vững.
- IP SAN chỉ dùng để xác minh endpoint khi client truy cập bằng IP.

Bảng mapping:

| Profile | SAN chính | Trust domain | Principal được ánh xạ |
|---|---|---|---|
| Server TLS | dNSName cho xác minh endpoint | PKI máy chủ công khai | Dịch vụ theo hostname đã đăng ký |
| Workload client | URI | PKI workload production | Workload ID trong registry |
| Device client | otherName với OID được quản trị | PKI thiết bị | Device ID trong hệ thống quản lý tài sản |
| Email identity | rfc822Name | PKI email | Hộp thư đang hoạt động theo chính sách |

Khi workload **api-042** thay khóa, URI chính vẫn giữ nguyên nếu workload logic không thay đổi. Khi workload bị xóa, URI được đánh dấu retired và chứng chỉ liên quan được thu hồi theo chính sách. Khi một workload mới được tạo, nó nhận URI mới; không lấy lại URI cũ chỉ vì tên dịch vụ giống nhau.

### Ví dụ quyết định ánh xạ

Chứng chỉ có chuỗi hợp lệ và URI SAN nằm trong namespace workload production. Registry trả về đúng một principal đang hoạt động. Hệ thống có thể xác định principal đó sau khi kiểm tra profile, mục đích và trạng thái.

Nếu cùng URI xuất hiện trong chứng chỉ từ trust domain test, hệ thống phải từ chối ánh xạ sang principal production. Nếu registry trả về hai principal do dữ liệu trùng lặp, hệ thống phải xử lý lỗi mapping thay vì chọn một bản ghi.

## 14. Kiểm thử quy tắc SAN và identity mapping

Kiểm thử cần bao gồm cả giá trị hợp lệ và các trường hợp dễ gây nhầm lẫn.

### Kiểm thử kiểu và cú pháp

- SAN có đúng kiểu mà profile yêu cầu không?
- IP được mã hóa dưới iPAddress hay chỉ là chuỗi trong dNSName?
- URI có scheme, authority và cấu trúc đúng không?
- otherName có đúng OID và kiểu ASN.1 không?
- DN có được so sánh theo quy tắc phù hợp không?
- Giá trị lỗi định dạng có bị từ chối không?

### Kiểm thử namespace và uniqueness

- Cùng SAN value trong hai trust domain khác nhau.
- Cùng giá trị trong hai tenant.
- Cùng giá trị giữa production và test.
- Định danh đã retired được yêu cầu lại.
- Hai principal cùng được ánh xạ bởi một giá trị.
- Một principal có nhiều alias được phê duyệt.

### Kiểm thử canonicalization

- DNS viết hoa và viết thường.
- Tên DNS quốc tế hóa và dạng A-label.
- DNS có hoặc không có dấu chấm cuối theo profile.
- IPv6 có nhiều cách biểu diễn văn bản.
- Email có local-part và domain cần xử lý khác nhau.
- URI có percent-encoding, chữ hoa/thường và thành phần path.
- otherName có encoding không chuẩn hoặc OID khác.

### Kiểm thử vòng đời

- Gia hạn chứng chỉ với cùng định danh và khóa mới.
- Di chuyển endpoint nhưng giữ nguyên principal logic.
- Đổi định danh chính theo quy trình phê duyệt.
- Thu hồi chứng chỉ nhưng mapping vẫn còn.
- Xóa principal và vô hiệu hóa cache.
- Xoay vòng CA trong cùng trust domain.
- Khôi phục dữ liệu registry từ bản sao lưu.

Kết quả kiểm thử cần chứng minh hệ thống chỉ ánh xạ một chứng chỉ đã xác minh vào đúng principal, trong đúng trust domain và theo đúng profile. Các trường hợp thiếu, trùng hoặc mơ hồ phải có kết quả từ chối rõ ràng.

## 15. Checklist review lựa chọn SAN

Trước khi dùng SAN làm định danh principal, hãy kiểm tra:

- [ ] Đã xác định rõ hệ thống cần nhận diện cá nhân, thiết bị, workload, dịch vụ logic hay endpoint?
- [ ] SAN chính có cơ quan quản trị namespace rõ ràng?
- [ ] Quyền yêu cầu SAN được xác minh trước khi CA phát hành?
- [ ] Định danh duy nhất trong trust domain, tenant và môi trường tương ứng?
- [ ] Định danh ổn định qua thay khóa, gia hạn và thay đổi hạ tầng không ảnh hưởng danh tính logic?
- [ ] Có chính sách nghỉ hưu và chống tái sử dụng định danh?
- [ ] Đã phân biệt SAN dùng xác minh hostname với SAN dùng ánh xạ principal?
- [ ] Profile quy định rõ kiểu GeneralName được dùng làm định danh chính?
- [ ] Quy tắc canonicalization được định nghĩa riêng cho từng kiểu SAN?
- [ ] URI có scheme, authority và cấu trúc namespace được quản trị?
- [ ] otherName có OID, encoding và quy tắc so sánh được công bố?
- [ ] Mapping được ràng buộc với trust domain và certificate profile?
- [ ] Nhiều SAN hoặc nhiều kết quả mapping mơ hồ có bị từ chối?
- [ ] Mapping cache có cơ chế hết hạn và vô hiệu hóa?
- [ ] Việc đổi SAN, đổi CA, thu hồi và xóa principal có được kiểm soát?
- [ ] Xác thực chứng chỉ và ánh xạ principal được tách khỏi ủy quyền ứng dụng?
- [ ] Quyết định mapping có thể được kiểm toán mà không ghi lộ bí mật?

## 16. Bài tập phân tích

Một dịch vụ nhận chứng chỉ máy khách từ hai PKI: PKI production và PKI kiểm thử. Cả hai có thể phát hành URI SAN với cùng cấu trúc văn bản. Một chứng chỉ workload chứa:

~~~text
Subject Alternative Name:
  DNS: api.example.test
  IP Address: 192.0.2.25
  URI: urn:example:identity:workload:payments:production:api-042
~~~

Registry có một bản ghi ánh xạ URI này tới principal **payments-api-042**. Một chứng chỉ khác từ PKI kiểm thử cũng chứa đúng URI đó. Ngoài ra, hostname của workload được thay đổi trong lần triển khai mới, nhưng dịch vụ logic vẫn là cùng một chủ thể.

Hãy phân tích:

1. Vì sao không thể chỉ tra cứu theo chuỗi URI mà bỏ qua trust domain?
2. DNS SAN nên được dùng cho quyết định nào trong ví dụ?
3. IP SAN có phải định danh ổn định của workload không? Vì sao?
4. Khi hostname đổi nhưng URI chính vẫn được quản trị và giữ nguyên, principal có nên đổi không?
5. Chứng chỉ từ PKI kiểm thử có được ánh xạ sang principal production không?
6. Nếu registry trả về hai principal cho cùng khóa mapping, hệ thống nên xử lý thế nào?
7. Nếu workload bị xóa, cần làm gì với URI, chứng chỉ cũ và cache?
8. Nếu workload thay khóa nhưng vẫn là cùng dịch vụ logic, quy trình nào giữ mapping ổn định?
9. Khi CA production được xoay vòng trong cùng trust domain, điều gì cần thay đổi và điều gì có thể giữ nguyên?
10. Nếu SAN chứa wildcard DNS, có thể dùng nó làm ID duy nhất của một instance không?

**Gợi ý tự kiểm tra:**

- Trust domain và profile là một phần của phạm vi ánh xạ; cùng chuỗi không đồng nghĩa cùng chủ thể.
- DNS SAN hỗ trợ xác minh hostname; URI được profile chọn làm định danh workload trong ví dụ.
- IP là địa chỉ mạng và có thể được cấp lại.
- Đổi hostname không nhất thiết đổi principal logic nếu định danh chính vẫn hợp lệ.
- Chứng chỉ từ PKI kiểm thử không được nhận thành principal production.
- Mapping mơ hồ phải bị từ chối hoặc xử lý qua quy trình sửa registry được kiểm soát.
- Khi xóa workload, retire URI, thu hồi chứng chỉ liên quan và vô hiệu hóa cache.
- Thay khóa yêu cầu CSR và chứng chỉ mới, nhưng có thể giữ URI nếu danh tính logic không đổi và quyền yêu cầu được xác minh lại.
- Xoay vòng CA cần cập nhật trust configuration; principal có thể giữ nguyên nếu trust domain và profile vẫn được phê duyệt.
- Wildcard DNS đại diện cho một phạm vi tên, không xác định duy nhất một instance.

SAN chỉ trở thành định danh ổn định khi kiểu dữ liệu, namespace, quyền cấp phát, quy tắc chuẩn hóa và vòng đời được quản trị. Hãy chọn thuộc tính phản ánh đúng chủ thể cần nhận diện, ràng buộc mapping với trust domain và profile, đồng thời tách tên định tuyến khỏi định danh principal. Sau khi chứng chỉ qua xác minh PKI, hệ thống mới ánh xạ SAN đã chọn sang principal và áp dụng ủy quyền riêng. Cách làm này giúp thay khóa, gia hạn hoặc di chuyển hạ tầng mà không làm nhầm danh tính, đồng thời ngăn định danh cũ hoặc namespace khác được dùng để nhận quyền của chủ thể hiện tại.
