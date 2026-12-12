# Các dạng danh tính trong SAN: DNS, IP, URI và địa chỉ thư điện tử

Subject Alternative Name (SAN) là phần mở rộng của chứng chỉ X.509 dùng để ghi một hoặc nhiều định danh gắn với chủ thể. Trong thực tế, một chứng chỉ có thể đại diện cho dịch vụ được truy cập bằng tên DNS, thiết bị được nhận diện bằng địa chỉ IP, một thực thể được định danh bằng URI hoặc một hộp thư điện tử. SAN cung cấp cấu trúc chuẩn để biểu diễn các loại tên này mà không phải nhồi mọi thông tin vào trường Subject Distinguished Name.

Đọc SAN không chỉ là nhận diện chuỗi tên. Người xác minh cần biết loại định danh nào đang được dùng, giá trị đó được mã hóa ra sao, ứng dụng đang xác thực danh tính theo quy tắc nào và chứng chỉ có được tin cậy hay không. Một tên DNS không thể được coi như địa chỉ IP; một URI không tự động tương đương với tên máy chủ; một địa chỉ thư điện tử cũng cần được so khớp theo đúng ngữ cảnh.

Nội dung này trình bày SAN theo chuẩn X.509 và nguyên tắc xác minh danh tính chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. SAN giải quyết vấn đề gì?

Trường Subject trong chứng chỉ X.509 mô tả chủ thể bằng một Distinguished Name (DN). Tuy nhiên, một chủ thể có thể được truy cập hoặc nhận diện qua nhiều tên khác nhau. Ví dụ, một dịch vụ có thể có tên chính là `api.example.invalid`, đồng thời được gọi qua `api.internal.example.invalid` hoặc một địa chỉ IP. Một chứng chỉ dùng cho nhiều tên cần có cách biểu diễn các định danh đó một cách rõ ràng.

SAN là extension có Object Identifier (OID) `2.5.29.17`. Nó chứa một danh sách các giá trị GeneralName. Mỗi giá trị có một loại xác định, chẳng hạn tên DNS, địa chỉ IP hoặc địa chỉ thư điện tử. Nhờ đó, bên xác minh biết phải diễn giải và so khớp giá trị theo quy tắc nào.

SAN thường được dùng để mô tả:

- Tên DNS của máy chủ hoặc dịch vụ.
- Địa chỉ IPv4 hoặc IPv6.
- Địa chỉ thư điện tử.
- URI nhận diện một dịch vụ hoặc thực thể.
- Các loại định danh khác được X.509 hỗ trợ, như DN hoặc OID.

Một chứng chỉ có thể chứa nhiều mục SAN và nhiều loại GeneralName cùng lúc. Ví dụ, chứng chỉ của một dịch vụ có thể chứa hai DNS name và một IP address. Điều đó không có nghĩa là mọi ứng dụng đều được phép dùng tất cả các tên theo cùng một cách; ứng dụng phải chọn loại định danh phù hợp với mục đích xác thực.

## 2. Cấu trúc GeneralName trong SAN

Trong X.509, SAN có kiểu ASN.1 `GeneralNames`, là một danh sách gồm một hoặc nhiều giá trị `GeneralName`. Cấu trúc khái quát:

```
SubjectAltName ::= GeneralNames

GeneralNames ::= SEQUENCE SIZE (1..MAX) OF GeneralName

GeneralName ::= CHOICE {
    otherName                 [0] OtherName,
    rfc822Name                [1] IA5String,
    dNSName                   [2] IA5String,
    x400Address               [3] ORAddress,
    directoryName             [4] Name,
    ediPartyName              [5] EDIPartyName,
    uniformResourceIdentifier [6] IA5String,
    iPAddress                 [7] OCTET STRING,
    registeredID              [8] OBJECT IDENTIFIER
}
```

Đây là bản tóm tắt cấu trúc để đọc. Các lựa chọn GeneralName dùng thẻ ASN.1 riêng để xác định loại dữ liệu. Bốn loại thường gặp trong ứng dụng Internet là:

| Loại GeneralName | Thẻ | Dữ liệu được chứa | Ví dụ ý nghĩa |
|---|---:|---|---|
| `rfc822Name` | [1] | Chuỗi địa chỉ thư điện tử theo cú pháp phù hợp | `security@example.invalid` |
| `dNSName` | [2] | Tên miền DNS | `service.example.invalid` |
| `uniformResourceIdentifier` | [6] | URI tuyệt đối | `spiffe://example.invalid/service/api` |
| `iPAddress` | [7] | Địa chỉ IP dưới dạng byte | IPv4 hoặc IPv6 |

Các loại còn lại cũng có vai trò trong những hệ thống cụ thể:

- `directoryName` chứa một Name theo cấu trúc DN.
- `registeredID` chứa một Object Identifier dùng làm định danh.
- `otherName` cho phép biểu diễn loại định danh được định nghĩa bởi hồ sơ hoặc ứng dụng, ví dụ một số loại định danh dịch vụ.
- `x400Address` và `ediPartyName` hỗ trợ các mô hình địa chỉ chuyên biệt.

Không nên chỉ nhìn chuỗi hiển thị rồi đoán loại GeneralName. Một chuỗi trông giống tên miền có thể nằm trong URI, email hoặc một loại định danh khác. Loại thẻ mới quyết định cách diễn giải và quy tắc so khớp.

## 3. dNSName: danh tính theo tên DNS

`dNSName` biểu diễn tên miền hoặc tên máy chủ DNS. Đây là loại SAN quan trọng khi xác thực máy chủ bằng tên, chẳng hạn khi người dùng truy cập một dịch vụ qua tên miền.

Ví dụ minh họa:

```
Subject Alternative Name:
    DNS: api.example.invalid
    DNS: api.internal.example.invalid
    DNS: portal.example.invalid
```

Các giá trị trên là ba định danh DNS riêng. Khi một ứng dụng cần xác thực máy chủ có tên `api.example.invalid`, nó phải tìm một dNSName phù hợp với tên tham chiếu mà ứng dụng đang xác thực theo quy tắc của giao thức.

### Quy tắc diễn giải DNS

- Tên DNS không phân biệt chữ hoa và chữ thường theo quy tắc DNS.
- Tên miền quốc tế hóa thường được biểu diễn ở dạng ASCII tương thích (A-label) trong dNSName, sau khi chuyển đổi theo quy tắc IDNA phù hợp.
- Dấu chấm cuối biểu diễn tên DNS tuyệt đối trong một số ngữ cảnh; quá trình chuẩn hóa và so khớp cần nhất quán với quy tắc ứng dụng.
- Tên miền con là một định danh riêng. Chứng chỉ cho `api.example.invalid` không tự động bao phủ `admin.example.invalid`.
- Tên DNS không phải địa chỉ IP. Không được so sánh dNSName trực tiếp với một chuỗi địa chỉ IP chỉ vì tên DNS phân giải thành địa chỉ đó.

### Wildcard trong tên DNS

Một số hồ sơ xác thực máy chủ cho phép wildcard DNS trong SAN, ví dụ `*.example.invalid`. Wildcard thường được giới hạn ở nhãn ngoài cùng bên trái và thay thế một nhãn DNS. Theo quy tắc dịch vụ đang áp dụng, `*.example.invalid` có thể phù hợp với `api.example.invalid`, nhưng không nên suy rộng thành phù hợp với `example.invalid` hoặc `v2.api.example.invalid`.

Không phải mọi ứng dụng hoặc chính sách đều chấp nhận wildcard. Một số hệ thống giới hạn hoặc cấm wildcard theo mức rủi ro. Không nên dùng wildcard một phần như `api*.example.invalid`, nhiều wildcard hoặc wildcard quá rộng nếu hồ sơ xác thực không cho phép. Quy tắc so khớp phải đến từ hồ sơ giao thức và chính sách, không tự phát minh theo cách hiển thị của công cụ.

### SAN và Common Name

Trong các hồ sơ xác thực máy chủ hiện đại, tên DNS cần được kiểm tra qua SAN. Không nên dựa vào Common Name (CN) trong Subject làm phương án thay thế khi dNSName không có hoặc không khớp. RFC 9525 loại bỏ việc dùng CN-ID làm định danh dịch vụ hợp lệ cho xác thực dịch vụ TLS. Vì vậy, một chứng chỉ có CN trông đúng nhưng không có SAN phù hợp vẫn có thể phải bị từ chối.

## 4. iPAddress: danh tính theo địa chỉ IP

`iPAddress` biểu diễn một địa chỉ IP trực tiếp. Khác với dNSName là chuỗi IA5String, giá trị iPAddress được mã hóa dưới dạng OCTET STRING:

- IPv4 dùng 4 byte.
- IPv6 dùng 16 byte.

Ví dụ hiển thị:

```
Subject Alternative Name:
    IP Address: 192.0.2.10
    IP Address: 2001:db8::10
```

Các địa chỉ trong ví dụ thuộc dải dành cho tài liệu và minh họa. Trong chứng chỉ thực, dữ liệu được lưu dưới dạng byte nhị phân của địa chỉ, không phải chuỗi văn bản có dấu chấm hoặc dấu hai chấm.

### Cách so khớp địa chỉ IP

Khi người dùng hoặc ứng dụng kết nối trực tiếp tới một địa chỉ IP, định danh tham chiếu là địa chỉ IP đó. Bên xác minh cần so sánh nó với một iPAddress trong SAN theo biểu diễn địa chỉ phù hợp. Không thể thay thế bằng dNSName chỉ vì tên DNS đó phân giải ra cùng địa chỉ.

Ví dụ:

- Nếu người dùng truy cập `https://192.0.2.10/`, chứng chỉ cần có IP SAN phù hợp với địa chỉ đó theo hồ sơ xác thực.
- Nếu người dùng truy cập `https://api.example.invalid/`, ứng dụng xác thực tên DNS tham chiếu bằng dNSName. Việc tên đó phân giải thành `192.0.2.10` không biến phép kiểm tra thành xác thực IP SAN.

Một chứng chỉ có IP SAN cho IPv4 không tự động bao phủ IPv6 tương ứng, hoặc ngược lại. Cũng không được nhầm một địa chỉ IP hiển thị trong Subject hoặc trong URI với một giá trị iPAddress của SAN.

## 5. uniformResourceIdentifier: danh tính theo URI

`uniformResourceIdentifier` biểu diễn một URI. Theo định nghĩa trong hồ sơ X.509, giá trị URI SAN là một URI tuyệt đối, tức có scheme và cấu trúc URI hợp lệ theo cú pháp tương ứng.

Ví dụ:

```
Subject Alternative Name:
    URI: spiffe://example.invalid/ns/production/sa/payment-api
    URI: urn:example:device:device-2048
```

URI có thể dùng để nhận diện một dịch vụ, workload, tài nguyên hoặc thực thể trong một miền định danh cụ thể. Ý nghĩa của URI phụ thuộc scheme và hồ sơ ứng dụng. Chẳng hạn, một scheme có thể quy định cách diễn giải trust domain, namespace hoặc định danh tài nguyên.

### URI SAN không đồng nghĩa với DNS SAN

URI có thể chứa host, nhưng toàn bộ URI và tên DNS là hai loại định danh khác nhau. Ví dụ:

`https://api.example.invalid/v1/status`

là một URI; `api.example.invalid` là một tên DNS. Nếu ứng dụng xác thực máy chủ trong kết nối HTTPS, nó thường kiểm tra DNS-ID hoặc IP-ID phù hợp với host của URI theo quy tắc xác thực dịch vụ. Sự hiện diện của một URI SAN bất kỳ không tự động chứng minh máy chủ có tên DNS đó.

Với các ứng dụng dùng URI làm danh tính chính, cần có hồ sơ xác định chính xác cách tạo URI tham chiếu, cách chuẩn hóa và cách so khớp. Có ứng dụng so khớp toàn bộ URI; có hồ sơ định danh quy định một số thành phần có ý nghĩa. Không nên tự ý bỏ scheme, đổi chữ hoa/thường, giải mã phần trăm hoặc loại bỏ đường dẫn khi chưa có quy tắc được công bố.

### Những điều cần kiểm tra với URI

- URI phải có cú pháp hợp lệ theo chuẩn và hồ sơ ứng dụng.
- Scheme phải được chấp nhận trong ngữ cảnh sử dụng.
- Nếu URI chứa authority hoặc host, cần hiểu phần nào được dùng làm định danh.
- Quy tắc chuẩn hóa và so khớp phải thống nhất giữa bên cấp chứng chỉ và bên xác minh.
- Không suy ra quyền truy cập chỉ từ việc URI xuất hiện trong SAN; ứng dụng vẫn phải kiểm tra chính sách ủy quyền riêng.

## 6. rfc822Name: danh tính theo địa chỉ thư điện tử

`rfc822Name` dùng để biểu diễn địa chỉ thư điện tử theo cú pháp mailbox. Đây là một chuỗi IA5String trong SAN.

Ví dụ:

```
Subject Alternative Name:
    email: security@example.invalid
    email: certificate-owner@example.invalid
```

Loại này hữu ích khi chứng chỉ đại diện cho một địa chỉ email hoặc được dùng trong một quy trình xác thực, ký hoặc bảo vệ thông điệp điện tử có liên quan đến mailbox.

### So khớp địa chỉ thư điện tử

Một địa chỉ thư điện tử thường có phần local-part và phần domain, được phân tách bằng ký tự `@`. Hai phần này có quy tắc khác nhau:

- Phần domain tuân theo quy tắc tên miền và thường không phân biệt chữ hoa/chữ thường.
- Phần local-part có thể phân biệt chữ hoa/chữ thường theo quy tắc thư điện tử, dù nhiều hệ thống thực tế xử lý không phân biệt.
- Các dạng địa chỉ có dấu ngoặc, comment, quoted string hoặc chuẩn hóa riêng cần được xử lý theo cú pháp và chính sách của ứng dụng.

Vì vậy, không nên chuyển toàn bộ địa chỉ email thành chữ thường rồi mặc định hai địa chỉ là một. Hãy dùng quy tắc so khớp được xác định bởi hồ sơ xác thực hoặc hệ thống quản lý danh tính. Một chứng chỉ có email SAN cũng không tự chứng minh hộp thư vẫn tồn tại, đang do cùng một người kiểm soát hoặc được phép dùng cho mọi nghiệp vụ.

## 7. Một chứng chỉ có thể chứa nhiều loại SAN

Một chứng chỉ có thể chứa nhiều GeneralName, bao gồm nhiều giá trị thuộc cùng một loại và các giá trị thuộc các loại khác nhau.

Ví dụ minh họa:

```
X509v3 Subject Alternative Name:
    DNS: api.example.invalid
    DNS: api.internal.example.invalid
    IP Address: 192.0.2.10
    URI: spiffe://example.invalid/ns/prod/sa/api
    email: platform-security@example.invalid
```

Điều này cho thấy một chứng chỉ có thể mô tả nhiều cách nhận diện chủ thể. Tuy nhiên, bên xác minh không được chọn tùy ý một giá trị bất kỳ để chấp nhận. Ứng dụng phải xác định trước loại danh tính cần xác thực và giá trị tham chiếu đến từ đâu.

| Ngữ cảnh xác thực | Loại định danh thường cần kiểm tra | Ví dụ tham chiếu |
|---|---|---|
| Truy cập máy chủ qua tên miền | dNSName | `api.example.invalid` |
| Truy cập trực tiếp qua địa chỉ IP | iPAddress | `192.0.2.10` |
| Xác thực một workload bằng URI theo hồ sơ riêng | uniformResourceIdentifier | `spiffe://example.invalid/ns/prod/sa/api` |
| Xác thực danh tính gắn với mailbox | rfc822Name | `security@example.invalid` |

Một chứng chỉ có thể có nhiều SAN nhưng không có nghĩa tất cả đều đại diện cho cùng một quyền hoặc cùng một mục đích. Key Usage, Extended Key Usage, chính sách chứng chỉ và quy tắc ứng dụng vẫn phải được kiểm tra.

## 8. Mối quan hệ giữa SAN và Subject

Subject là DN mô tả chủ thể trong phần TBSCertificate. SAN là extension bổ sung các tên hoặc định danh thay thế. Hai phần này có thể cùng xuất hiện và bổ sung ý nghĩa cho nhau.

Ví dụ:

```
Subject:
    O  = Example Services
    CN = Example Service

Subject Alternative Name:
    DNS: api.example.invalid
    DNS: api.internal.example.invalid
```

Subject cung cấp thông tin tổ chức hoặc tên chủ thể theo DN. SAN liệt kê các định danh cụ thể mà hồ sơ xác thực có thể sử dụng. Đối với xác thực tên máy chủ hiện đại, SAN là nơi chứa định danh DNS hoặc IP cần so khớp.

Trong một số hồ sơ chứng chỉ Internet, Subject DN có thể rỗng nếu SAN cung cấp toàn bộ danh tính cần thiết. Khi Subject rỗng, RFC 5280 yêu cầu SAN phải hiện diện và được đánh dấu critical. Đây là quy tắc của hồ sơ áp dụng, không phải lý do để mặc định mọi chứng chỉ có SAN đều phải critical.

Không được kết luận rằng SAN hợp lệ chỉ vì Subject có tên đẹp hoặc ngược lại. Mỗi trường cần được phân tích và xác minh theo vai trò của nó.

## 9. SAN và Name Constraints trong chuỗi chứng thực

Name Constraints là extension có thể xuất hiện trong chứng chỉ CA trung gian để giới hạn không gian tên mà CA đó được phép cấp cho chứng chỉ con. Khi xây dựng đường dẫn chứng thực, bên xác minh cần kiểm tra các tên trong chứng chỉ con có nằm trong vùng được phép và không nằm trong vùng bị loại trừ hay không.

Name Constraints có thể áp dụng tới nhiều dạng GeneralName, bao gồm DNS name, địa chỉ thư điện tử, URI và địa chỉ IP, theo quy tắc riêng của từng loại.

Ví dụ về chính sách khái niệm:

- Một CA trung gian chỉ được cấp chứng chỉ cho tên DNS dưới `services.example.invalid`.
- Một CA khác bị cấm cấp chứng chỉ cho một miền DNS cụ thể.
- Một CA được giới hạn phạm vi địa chỉ IP hoặc miền URI theo hồ sơ chính sách.

Đây là ràng buộc trên đường dẫn chứng thực, không phải một bộ lọc mà ứng dụng cuối có thể bỏ qua. Nếu chứng chỉ con chứa tên nằm ngoài vùng cho phép, đường dẫn chứng thực có thể không hợp lệ ngay cả khi chữ ký mật mã trên chứng chỉ con xác minh thành công.

Với URI, quy tắc Name Constraints có cách diễn giải riêng, bao gồm việc xét phần host của URI theo cấu trúc quy định. Không được áp dụng quy tắc DNS trực tiếp lên toàn bộ chuỗi URI. Với IP, giá trị và vùng giới hạn được biểu diễn theo dạng nhị phân phù hợp với họ địa chỉ.

## 10. Quy trình xác minh danh tính từ SAN

Một quy trình xác minh nên bắt đầu từ danh tính mà ứng dụng mong đợi, không bắt đầu bằng việc đọc một SAN rồi tự suy ra bên cần xác thực.

1. **Xác định mục đích:** đang xác thực máy chủ, thiết bị, workload, người dùng hay mailbox?
2. **Lấy định danh tham chiếu:** lấy tên DNS, địa chỉ IP, URI hoặc email từ ngữ cảnh giao tiếp và chính sách tin cậy.
3. **Phân tích chứng chỉ:** giải mã chứng chỉ và đọc SAN cùng các trường liên quan.
4. **Chọn đúng loại GeneralName:** DNS so với dNSName, IP so với iPAddress, URI so với uniformResourceIdentifier, email so với rfc822Name.
5. **Chuẩn hóa theo quy tắc áp dụng:** xử lý tên DNS quốc tế hóa, biểu diễn IP hoặc URI theo đúng hồ sơ; không tự chuẩn hóa tùy tiện.
6. **So khớp định danh:** so sánh tham chiếu với SAN theo quy tắc của giao thức hoặc ứng dụng.
7. **Kiểm tra chuỗi chứng thực:** xác minh chữ ký chứng chỉ đến trust anchor được chấp nhận.
8. **Kiểm tra thời hạn và thu hồi:** đánh giá notBefore, notAfter và trạng thái thu hồi theo chính sách.
9. **Kiểm tra mục đích và ràng buộc:** xem Key Usage, EKU, Basic Constraints, Name Constraints và các extension critical.
10. **Đưa ra quyết định:** chỉ chấp nhận khi danh tính khớp và tất cả điều kiện tin cậy cần thiết đều đạt.

Với xác thực máy chủ, tên tham chiếu thường được lấy từ tên máy chủ mà người dùng hoặc ứng dụng định kết nối. Không nên thay nó bằng tên do chứng chỉ tự khai báo, tên reverse DNS hoặc địa chỉ IP thu được sau phân giải DNS nếu giao thức không quy định như vậy. Điều này tránh việc kẻ tấn công làm thay đổi cách xác định danh tính trước khi kiểm tra chứng chỉ.

## 11. Chuẩn hóa và so khớp: tránh tự tạo quy tắc

Cùng một danh tính có thể có nhiều cách hiển thị. Việc chuẩn hóa phải tuân theo chuẩn của từng loại dữ liệu và hồ sơ ứng dụng.

| Loại SAN | Điều cần chú ý khi so khớp |
|---|---|
| dNSName | So khớp tên DNS theo quy tắc DNS và hồ sơ xác thực; xử lý IDNA và wildcard theo chính sách |
| iPAddress | So sánh địa chỉ nhị phân 4 byte hoặc 16 byte, không so chuỗi hiển thị đơn thuần |
| URI | Kiểm tra cú pháp URI tuyệt đối và áp dụng quy tắc định danh do scheme/hồ sơ ứng dụng quy định |
| rfc822Name | Phân tích mailbox và xử lý local-part/domain theo quy tắc thư điện tử và chính sách |

Một số lỗi chuẩn hóa có thể tạo ra kết quả sai:

- Xóa mọi dấu chấm trong tên DNS hoặc URI.
- So sánh chuỗi IPv6 chưa chuẩn hóa bằng phép so sánh văn bản.
- Chuyển toàn bộ email thành chữ thường mà không xét local-part.
- Coi URI có cùng host là cùng một danh tính dù scheme hoặc path mang ý nghĩa bảo mật.
- Giải mã hoặc mã hóa phần trăm trong URI theo cách khác với bên cấp chứng chỉ.
- Dùng wildcard DNS để xác thực địa chỉ IP.

Hãy dùng thư viện và bộ xác minh tuân thủ chuẩn thay vì tự viết thuật toán so khớp cho các định dạng phức tạp. Chính sách phải nêu rõ loại định danh, nguồn của giá trị tham chiếu và cách xử lý trường hợp không khớp.

## 12. Những lỗi thường gặp khi đọc và sử dụng SAN

| Lỗi | Vì sao nguy hiểm | Cách xử lý |
|---|---|---|
| Chỉ đọc CN mà bỏ qua SAN | Có thể bỏ sót hoặc xác minh sai danh tính máy chủ | Dùng SAN theo hồ sơ xác thực hiện đại |
| Dùng dNSName để so với IP | Hai loại GeneralName có kiểu và ngữ nghĩa khác nhau | Dùng iPAddress khi tham chiếu là địa chỉ IP |
| Thấy URI SAN rồi coi host là DNS SAN | URI và DNS là hai loại định danh | Áp dụng đúng hồ sơ URI hoặc DNS |
| Coi email SAN là bằng chứng hộp thư đang hoạt động | Chứng chỉ chỉ ghi nhận định danh theo quy trình cấp phát | Xác minh quyền kiểm soát mailbox theo chính sách |
| Chấp nhận mọi wildcard | Wildcard rộng có thể bao phủ ngoài phạm vi mong muốn | Giới hạn theo hồ sơ xác thực và chính sách |
| Không kiểm tra mọi mục SAN | Có thể bỏ qua một định danh hoặc ràng buộc quan trọng | Phân tích toàn bộ GeneralNames |
| Chỉ kiểm tra SAN mà không xác minh CA | Kẻ tấn công có thể tự tạo chứng chỉ chứa tên mong muốn | Xác minh chữ ký và chuỗi đến trust anchor |
| Bỏ qua Name Constraints | Chấp nhận chứng chỉ con nằm ngoài phạm vi CA được phép cấp | Thực thi ràng buộc trong quá trình xây dựng đường dẫn |
| Bỏ qua extension critical | Có thể không thực thi một điều kiện bảo mật bắt buộc | Từ chối nếu không thể xử lý extension critical |

## 13. Tình huống luyện tập

**Tình huống 1: Tên DNS không có trong SAN**

Người dùng truy cập `api.example.invalid`. Chứng chỉ có CN là `api.example.invalid`, nhưng SAN chỉ chứa `portal.example.invalid`. Có thể chấp nhận chứng chỉ cho kết nối máy chủ hiện đại không?

Không. CN không thay thế định danh DNS trong SAN theo quy tắc xác thực dịch vụ TLS hiện đại. dNSName không khớp nên cần từ chối.

**Tình huống 2: DNS phân giải ra IP có trong SAN**

Người dùng truy cập bằng tên `api.example.invalid`. DNS phân giải tên này thành `192.0.2.10`. Chứng chỉ chỉ có IP SAN `192.0.2.10`, không có dNSName phù hợp. Có thể chấp nhận không?

Không thể chỉ dựa vào địa chỉ IP sau phân giải. Danh tính tham chiếu của kết nối là tên DNS người dùng đã dùng, vì vậy phải kiểm tra dNSName phù hợp theo hồ sơ xác thực.

**Tình huống 3: Truy cập bằng địa chỉ IP**

Người dùng nhập trực tiếp `192.0.2.10`. Chứng chỉ có dNSName `api.example.invalid`, và tên này phân giải ra địa chỉ IP nói trên. Có đủ điều kiện xác thực IP không?

Không. Khi tham chiếu là địa chỉ IP, cần iPAddress SAN tương ứng. dNSName không thay thế iPAddress.

**Tình huống 4: URI SAN có cùng host nhưng khác scheme**

Một ứng dụng mong đợi URI `spiffe://example.invalid/service/api`, nhưng chứng chỉ chứa `https://example.invalid/service/api`. Có thể coi hai giá trị là một vì host và path giống nhau không?

Không được tự kết luận như vậy. Scheme có thể mang ý nghĩa trong miền định danh. Cần áp dụng quy tắc so khớp của hồ sơ URI đang dùng; nếu hồ sơ yêu cầu URI chính xác thì hai giá trị không khớp.

**Tình huống 5: Email SAN khác local-part**

Một ứng dụng cần xác thực `Admin@example.invalid`, nhưng chứng chỉ chỉ chứa `support@example.invalid`. Có thể chấp nhận vì domain giống nhau không?

Không. Hai mailbox có local-part khác nhau. Cần so khớp danh tính email theo chính sách, không chỉ kiểm tra domain.

**Tình huống 6: SAN chứa nhiều tên**

Một chứng chỉ chứa ba dNSName. Ứng dụng kết nối tới tên thứ hai trong danh sách. Có cần tên đó phải đứng đầu không?

Không có quy tắc chung yêu cầu tên cần xác minh phải đứng đầu danh sách SAN. Bên xác minh cần tìm một giá trị phù hợp theo loại và quy tắc so khớp, đồng thời vẫn kiểm tra toàn bộ chứng chỉ và chính sách tin cậy.

## 14. Checklist khi thiết kế và kiểm tra SAN

Trước khi chấp nhận một chứng chỉ có SAN, hãy trả lời các câu hỏi sau:

- SAN có hiện diện và được giải mã đúng theo cấu trúc GeneralNames không?
- Mục đích xác thực yêu cầu DNS, IP, URI, email hay một loại GeneralName khác?
- Giá trị tham chiếu được lấy từ ngữ cảnh đáng tin cậy nào?
- Có so khớp đúng loại GeneralName tương ứng không?
- Quy tắc IDNA, wildcard, biểu diễn IP, cú pháp URI hoặc mailbox có được áp dụng nhất quán không?
- Có tránh dựa vào CN làm phương án thay thế cho SAN trong xác thực máy chủ hiện đại không?
- Nếu Subject DN rỗng, SAN có đáp ứng yêu cầu critical của hồ sơ chứng chỉ áp dụng không?
- Name Constraints trong chuỗi CA có được thực thi không?
- Chữ ký, chuỗi chứng thực, thời hạn, thu hồi, Key Usage và EKU đã được kiểm tra chưa?
- Các extension critical có được hỗ trợ và xử lý đầy đủ không?
- Khi không có SAN phù hợp, hệ thống có từ chối xác thực thay vì tự suy đoán danh tính không?

## 15. Quy trình ra quyết định

Khi đọc hoặc thiết kế một chứng chỉ có SAN, hãy thực hiện theo thứ tự:

1. **Xác định thực thể:** biết rõ cần xác thực máy chủ, IP, URI, email hay loại định danh khác.
2. **Xác định giá trị tham chiếu:** lấy từ yêu cầu kết nối, danh tính đã đăng ký hoặc ngữ cảnh giao dịch.
3. **Đọc GeneralName:** nhận diện đúng tag và dữ liệu của từng mục SAN.
4. **Áp dụng quy tắc so khớp:** sử dụng chuẩn và hồ sơ xác thực tương ứng, không tự chuẩn hóa.
5. **Kiểm tra đường dẫn và chính sách:** xác minh CA, thời hạn, thu hồi, mục đích, Name Constraints và extension critical.
6. **Từ chối khi không đủ bằng chứng:** không thay thế loại định danh hoặc hạ tiêu chuẩn xác minh chỉ để kết nối thành công.
7. **Lưu dấu vết cần thiết:** ghi nhận định danh tham chiếu, chứng chỉ được đánh giá và kết quả kiểm tra theo chính sách kiểm toán.

SAN giúp một chứng chỉ mô tả nhiều dạng danh tính có cấu trúc. dNSName dùng cho tên DNS, iPAddress dùng cho địa chỉ IP, uniformResourceIdentifier dùng cho URI và rfc822Name dùng cho địa chỉ thư điện tử. Việc xác thực chỉ đáng tin cậy khi bên nhận chọn đúng loại định danh, lấy giá trị tham chiếu từ ngữ cảnh phù hợp, so khớp theo quy tắc đã công bố và xác minh đầy đủ chuỗi chứng thực cùng các chính sách liên quan.
