# Subject Alternative Name và giới hạn của Common Name

Trong chứng chỉ số X.509, thông tin nhận diện chủ thể có thể xuất hiện trong tên phân biệt (Subject Distinguished Name) và trong phần mở rộng Subject Alternative Name (SAN). Với xác thực danh tính dịch vụ, chẳng hạn xác minh máy chủ đang cung cấp một tên miền, SAN là nơi chứa các định danh được kiểm tra theo quy tắc của giao thức. Common Name (CN) là một thuộc tính trong Subject DN từng được dùng rộng rãi để ghi tên máy chủ, nhưng không còn là nguồn dự phòng phù hợp cho việc xác minh tên dịch vụ hiện đại.

Điểm quan trọng là bên xác thực phải so sánh danh tính mong đợi với đúng loại định danh trong SAN. Chỉ thấy một chứng chỉ có chữ ký hợp lệ hoặc có một CN trùng tên là chưa đủ. Bên xác thực còn phải kiểm tra chuỗi tin cậy, thời hạn, mục đích sử dụng, trạng thái thu hồi và bằng chứng chủ thể đang kiểm soát khóa riêng tương ứng.

## 1. Subject DN và Common Name là gì?

Subject DN là tên phân biệt mô tả chủ thể của chứng chỉ. Đây là một cấu trúc tên gồm các thuộc tính như tổ chức, đơn vị, quốc gia và Common Name. CN có mã định danh thuộc tính là `2.5.4.3`; giá trị của nó có thể được dùng để ghi tên người, tên tổ chức, tên thiết bị hoặc một nhãn do chính sách phát hành quy định.

Trong các chứng chỉ máy chủ cũ, CN thường được điền bằng tên miền, ví dụ `portal.example.org`. Một số phần mềm trước đây đọc CN để quyết định chứng chỉ có khớp với máy chủ đang kết nối hay không. Cách dùng này tạo ra nhiều giả định không an toàn:

- CN vốn là một thuộc tính của tên phân biệt, không phải trường chuyên biệt để liệt kê tất cả tên dịch vụ mà chứng chỉ đại diện.
- Một Subject DN có thể chứa nhiều thuộc tính và cách biểu diễn tên phụ thuộc chính sách cấp chứng chỉ; CN không phải định danh duy nhất toàn cục.
- CN không thể biểu diễn linh hoạt và có kiểu rõ ràng cho nhiều loại định danh như DNS, địa chỉ IP, địa chỉ thư điện tử hoặc URI.
- Việc diễn giải CN như tên máy chủ từng khác nhau giữa các sản phẩm, dẫn đến hành vi không nhất quán.

Do đó, cần phân biệt hai câu hỏi: Subject DN mô tả chủ thể theo cấu trúc tên X.509 như thế nào, còn SAN liệt kê những định danh thay thế nào có thể được dùng cho các mục đích xác thực cụ thể.

## 2. Subject Alternative Name là gì?

Subject Alternative Name là phần mở rộng của chứng chỉ X.509 phiên bản 3, có mã định danh đối tượng (OID) `2.5.29.17`. SAN cho phép gắn một hoặc nhiều định danh có kiểu với cùng một khóa công khai và chủ thể. Vì là phần mở rộng được CA ký cùng nội dung chứng chỉ, các giá trị SAN được bảo vệ bởi chữ ký của chứng chỉ: nếu sửa một giá trị SAN sau khi phát hành, việc xác minh chữ ký chứng chỉ sẽ thất bại.

SAN sử dụng cấu trúc `GeneralName`, có thể chứa nhiều loại định danh. Các loại thường gặp gồm:

| Loại định danh | Ý nghĩa | Ví dụ minh họa |
|---|---|---|
| `dNSName` | Tên DNS, thường dùng để xác thực tên máy chủ hoặc dịch vụ theo tên miền | `portal.example.org` |
| `iPAddress` | Địa chỉ IPv4 hoặc IPv6 | `192.0.2.10`, `2001:db8::10` |
| `rfc822Name` | Địa chỉ thư điện tử | `ops@example.org` |
| `uniformResourceIdentifier` | Định danh URI theo chính sách ứng dụng | `spiffe://example.org/service/catalog` |
| `otherName` | Định danh có kiểu được định nghĩa bởi một hồ sơ hoặc ứng dụng cụ thể | Một định danh dịch vụ theo định dạng riêng |
| `directoryName` | Một tên phân biệt X.509 khác | Một Subject DN đầy đủ |
| `registeredID` | Một định danh đối tượng OID | Một định danh được đăng ký theo quy ước liên quan |

SAN có thể chứa nhiều `dNSName`, nhiều địa chỉ IP hoặc kết hợp nhiều loại định danh. Điều này cho phép một chứng chỉ đại diện cho nhiều tên dịch vụ có cùng quyền kiểm soát khóa, nếu CA đã xác minh và chính sách phát hành cho phép. Mỗi giá trị phải được xem theo đúng kiểu của nó; một chuỗi trông giống địa chỉ IP trong `dNSName` không tự trở thành `iPAddress`.

## 3. Vì sao SAN được dùng để xác minh danh tính dịch vụ?

SAN phân biệt rõ loại định danh mà chứng chỉ công bố. Bên xác thực có thể biết mình đang kiểm tra tên DNS, địa chỉ IP hay một loại định danh khác, sau đó áp dụng quy tắc so khớp phù hợp. Cách biểu diễn này cũng cho phép chứng chỉ liệt kê nhiều tên mà không phải nhồi chúng vào một thuộc tính CN duy nhất.

Ví dụ, một chứng chỉ có thể chứa:

```text
Subject:
  CN = portal.example.org

Subject Alternative Name:
  DNS: portal.example.org
  DNS: portal.example.net
  IP: 192.0.2.10
```

Trong ví dụ, SAN công bố hai tên DNS và một địa chỉ IP. Bên xác thực phải đối chiếu loại định danh với cách kết nối thực tế:

- Khi truy cập `portal.example.org` theo tên DNS, so sánh với một giá trị `dNSName` tương ứng.
- Khi truy cập bằng địa chỉ IP `192.0.2.10`, so sánh với một giá trị `iPAddress` tương ứng.
- Không suy ra rằng chứng chỉ hợp lệ cho mọi tên miền con của `example.org` chỉ vì có một tên trong SAN thuộc miền đó.

Tên dịch vụ mong đợi phải được lấy từ ngữ cảnh đáng tin cậy của kết nối, chẳng hạn tên đích do người dùng yêu cầu hoặc cấu hình dịch vụ đã được quản trị. Không được lấy tên từ chính chứng chỉ rồi coi đó là tên cần xác minh; làm như vậy sẽ biến phép kiểm tra thành so sánh một giá trị với chính nó.

## 4. Giới hạn của Common Name trong xác thực tên máy chủ

Trong các hướng dẫn xác minh danh tính dịch vụ hiện đại, Common Name không còn được dùng làm định danh thay thế cho tên máy chủ. RFC 9525 quy định không sử dụng CN-ID để xác định danh tính dịch vụ; việc xác minh tên máy chủ dựa trên định danh phù hợp trong SAN. Điều này có nghĩa là:

- Nếu SAN không có tên DNS phù hợp, một CN trùng tên không làm cho chứng chỉ hợp lệ cho tên máy chủ đó.
- Nếu SAN có tên DNS nhưng không khớp, không được bỏ qua kết quả đó để quay lại tìm CN trùng khớp.
- Nếu SAN có các định danh khác, chỉ dùng chúng cho đúng mục đích và đúng quy tắc của loại định danh tương ứng.
- CN vẫn có thể xuất hiện trong Subject DN để mô tả chủ thể hoặc phục vụ hệ thống kế thừa, nhưng không nên được dùng làm phương án dự phòng cho xác minh tên máy chủ hiện đại.

Ví dụ:

| Subject CN | SAN DNS | Tên dịch vụ cần xác minh | Kết quả xác minh tên |
|---|---|---|---|
| `portal.example.org` | Không có | `portal.example.org` | Không đạt theo quy tắc SAN hiện đại; CN không thay thế SAN |
| `portal.example.org` | `api.example.org` | `portal.example.org` | Không đạt; SAN không khớp dù CN trùng |
| `legacy.example.org` | `portal.example.org` | `portal.example.org` | Đạt bước so khớp DNS nếu các kiểm tra chứng chỉ và phiên khác cũng đạt |
| `portal.example.org` | `portal.example.org` | `portal.example.org` | Đạt bước so khớp DNS; vẫn phải kiểm tra chuỗi tin cậy, hiệu lực, mục đích và quyền kiểm soát khóa |

Việc không dựa vào CN giúp giảm sự mơ hồ giữa tên mô tả chủ thể và định danh dịch vụ cần xác minh. Nó cũng tránh tình huống các bên xác thực khác nhau chấp nhận cùng một chứng chỉ theo các quy tắc CN fallback không giống nhau.

## 5. Quy trình so khớp tên DNS trong SAN

Khi xác thực một dịch vụ theo tên DNS, bên tin cậy cần có một tên tham chiếu (reference identity) trước khi kiểm tra chứng chỉ. Quy trình khái quát như sau:

1. Xác định tên DNS mà người dùng hoặc cấu hình tin cậy yêu cầu kết nối.
2. Xây dựng và xác minh đường dẫn chứng chỉ tới một trust anchor được chấp nhận.
3. Kiểm tra thời hạn, mục đích sử dụng, ràng buộc CA, trạng thái thu hồi và chính sách mật mã.
4. Đọc các giá trị `dNSName` trong SAN của chứng chỉ chủ thể.
5. Chuẩn hóa và so khớp tên tham chiếu theo quy tắc tên miền và hồ sơ giao thức áp dụng.
6. Chỉ chấp nhận bước xác minh tên nếu có một giá trị SAN phù hợp; không dùng CN để bù cho SAN thiếu hoặc không khớp.
7. Hoàn tất xác thực giao thức, bao gồm bằng chứng chủ thể đang kiểm soát khóa riêng tương ứng với chứng chỉ.

So khớp tên DNS không phải phép so sánh chuỗi tùy ý. Tên DNS không phân biệt chữ hoa và chữ thường, nhưng các hệ thống cần xử lý đúng quy tắc IDNA đối với tên miền quốc tế hóa, dấu phân cách, biểu diễn chuẩn và quy tắc của giao thức. Không nên tự viết một phép chuẩn hóa đơn giản bằng cách xóa ký tự hoặc so khớp một phần; hãy dùng cơ chế xác minh tuân thủ hồ sơ giao thức.

Không được chấp nhận tên chỉ vì nó là hậu tố hoặc chuỗi con của một SAN. Ví dụ, SAN `portal.example.org` không xác thực `evilportal.example.org`, `portal.example.org.attacker.invalid` hoặc `example.org`.

## 6. Wildcard trong dNSName và phạm vi khớp

Một số chứng chỉ dùng wildcard để đại diện cho một nhóm tên DNS. Ví dụ `*.example.org` có thể khớp với `portal.example.org` nếu chính sách và quy tắc xác minh cho phép. Wildcard làm giảm số chứng chỉ cần quản lý, nhưng mở rộng phạm vi danh tính mà một khóa riêng có thể đại diện.

Các nguyên tắc cần áp dụng khi đánh giá wildcard:

- Wildcard chỉ được đặt ở nhãn ngoài cùng bên trái theo quy tắc xác minh hiện đại; không coi ký tự `*` ở vị trí bất kỳ là hợp lệ.
- Wildcard đại diện cho một nhãn DNS, không mặc nhiên bao phủ nhiều cấp tên miền.
- `*.example.org` không bao phủ tên gốc `example.org` và không bao phủ `api.portal.example.org` theo quy tắc một nhãn.
- Các dạng wildcard một phần như `api*.example.org` không nên được chấp nhận trong xác minh danh tính dịch vụ hiện đại.
- Chính sách tổ chức có thể cấm wildcard hoàn toàn ở những miền nhạy cảm hoặc yêu cầu phạm vi phát hành hẹp hơn.

| SAN wildcard | Tên tham chiếu | Kết quả theo quy tắc wildcard một nhãn |
|---|---|---|
| `*.example.org` | `portal.example.org` | Khớp |
| `*.example.org` | `example.org` | Không khớp |
| `*.example.org` | `api.portal.example.org` | Không khớp |
| `*.example.org` | `portal.example.net` | Không khớp |
| `api*.example.org` | `api1.example.org` | Không chấp nhận theo quy tắc wildcard hiện đại |

Wildcard không thay thế trách nhiệm xác minh quyền kiểm soát tên miền khi cấp chứng chỉ. Nếu khóa riêng của chứng chỉ wildcard bị lộ, kẻ tấn công có thể mạo danh nhiều dịch vụ trong phạm vi wildcard. Vì vậy, cần cân nhắc phạm vi tên, thời hạn, cách lưu khóa và khả năng thu hồi.

## 7. Xác minh địa chỉ IP và các loại SAN khác

Địa chỉ IP cần được xác minh bằng mục SAN có kiểu `iPAddress`. Với IPv4, giá trị được biểu diễn bằng 4 octet; với IPv6, bằng 16 octet. Bên xác thực nên chuyển địa chỉ đích thành biểu diễn nhị phân chuẩn rồi so sánh với giá trị trong SAN, thay vì so sánh các chuỗi văn bản có thể có nhiều cách viết.

Ví dụ, nếu một dịch vụ được truy cập trực tiếp bằng địa chỉ IP, chứng chỉ cần có SAN loại IP tương ứng. Một mục `dNSName` chứa chuỗi `192.0.2.10` không thay thế cho mục `iPAddress`. Tên DNS có thể phân giải tới một địa chỉ IP, nhưng xác minh theo tên DNS và xác minh theo địa chỉ IP là hai phép kiểm tra danh tính khác nhau.

Với `rfc822Name`, `uniformResourceIdentifier` và `otherName`, bên tin cậy phải hiểu hồ sơ ứng dụng quy định cách tạo và so khớp định danh. Không thể áp dụng quy tắc so khớp tên DNS cho URI, địa chỉ thư điện tử hoặc định danh có kiểu riêng. Nếu ứng dụng không có quy tắc xác minh rõ ràng cho một loại SAN, không nên tự suy đoán ý nghĩa của nó.

## 8. SAN nhiều giá trị và ranh giới tin cậy

Một chứng chỉ có thể chứa nhiều SAN vì một chủ thể cần được nhận diện qua nhiều tên hoặc nhiều loại định danh. Điều này hữu ích khi một dịch vụ có nhiều tên miền, nhưng cũng tạo ra ranh giới tin cậy cần quản lý:

- Mỗi tên được thêm vào SAN phải được CA xác minh theo quy trình phù hợp với loại định danh đó.
- Một tên mới trong SAN mở rộng phạm vi mà chứng chỉ có thể đại diện; không thêm tên chỉ để tiện triển khai nếu không có nhu cầu và quyền kiểm soát rõ ràng.
- Tên miền thuộc các tổ chức hoặc môi trường khác nhau không nên được gom vào cùng một chứng chỉ nếu điều đó tạo ra quan hệ tin cậy ngoài dự kiến.
- Khi một tên không còn thuộc quyền kiểm soát của chủ thể, cần thay thế hoặc thu hồi chứng chỉ thích hợp thay vì tiếp tục dựa vào SAN cũ.
- Bên xác thực chỉ so khớp với tên tham chiếu hiện tại; sự hiện diện của nhiều tên khác trong SAN không làm một tên không khớp trở thành hợp lệ.

SAN cũng có thể tiết lộ tên nội bộ, tên dịch vụ chưa công bố hoặc cấu trúc hệ thống. Chứng chỉ thường được phân phối rộng tới các bên kết nối và có thể được lưu trong các kho công khai hoặc nhật ký minh bạch chứng chỉ. Vì vậy, chỉ đưa vào SAN những định danh cần thiết và được phép công khai theo mô hình triển khai.

## 9. Quy tắc cấu trúc và phát hành liên quan đến SAN

SAN là phần mở rộng X.509 v3. CA cần tạo giá trị đúng kiểu, mã hóa đúng định dạng và ký chứng chỉ sau khi xác minh các định danh được yêu cầu. Một số quy tắc cấu trúc quan trọng:

- SAN có thể chứa một hoặc nhiều `GeneralName`; mỗi giá trị có kiểu và cách mã hóa riêng.
- Khi Subject DN rỗng, hồ sơ X.509 yêu cầu phần mở rộng Subject Alternative Name phải được đánh dấu critical. Quy tắc này giúp bên xử lý chứng chỉ không thể bỏ qua phần mở rộng chứa danh tính thay thế.
- CA cần kiểm tra quyền kiểm soát đối với từng tên hoặc định danh được ghi vào SAN, không chỉ xác minh một tên rồi tự động cho phép thêm các tên khác.
- Bên tin cậy cần xử lý phần mở rộng critical theo quy tắc X.509; nếu gặp phần mở rộng critical mà không hiểu, không được âm thầm bỏ qua.
- Nội dung SAN được bảo vệ bởi chữ ký chứng chỉ, nhưng chữ ký hợp lệ không thay thế việc xác minh danh tính, mục đích, thời hạn hoặc trạng thái thu hồi.

Subject DN và SAN có thể cùng xuất hiện. Nếu CN trong Subject DN khác với SAN, bên xác thực tên dịch vụ hiện đại phải dựa trên SAN theo loại định danh tương ứng. Việc khác nhau giữa hai trường không phải lý do để quay lại dùng CN làm dự phòng.

## 10. Kiểm thử và rà soát chính sách xác minh

Một bộ kiểm thử tốt cần bao gồm cả trường hợp hợp lệ và trường hợp phải từ chối. Có thể dùng bảng tình huống sau để rà soát logic xác minh mà không phụ thuộc vào một ngôn ngữ hoặc nền tảng cụ thể:

| Tình huống | Kết quả mong đợi |
|---|---|
| SAN có `dNSName` khớp chính xác với tên tham chiếu | Đạt bước so khớp tên DNS, nếu các kiểm tra khác cũng đạt |
| CN khớp nhưng SAN không có tên DNS | Từ chối xác minh tên dịch vụ |
| CN khớp nhưng SAN DNS chứa tên khác | Từ chối; không fallback sang CN |
| SAN có IP đúng loại và địa chỉ trùng | Đạt bước so khớp IP, nếu các kiểm tra khác cũng đạt |
| SAN chỉ có DNS dạng số nhưng kết nối bằng IP literal | Từ chối so khớp IP |
| SAN có wildcard đúng phạm vi một nhãn | Chấp nhận nếu chính sách và quy tắc giao thức cho phép |
| Wildcard phải khớp nhiều cấp tên | Từ chối |
| Tên chỉ là chuỗi con hoặc hậu tố của SAN | Từ chối |
| SAN có nhiều tên và một tên khớp tên tham chiếu | Đạt bước so khớp tên đó; các kiểm tra chuỗi, hiệu lực và quyền kiểm soát khóa vẫn bắt buộc |
| SAN chứa URI nhưng ứng dụng không có quy tắc xác minh URI | Không suy diễn rằng URI đó xác thực một danh tính khác |
| Chứng chỉ có SAN hợp lệ nhưng hết hạn hoặc bị thu hồi | Từ chối chứng chỉ theo chính sách xác minh |
| Chứng chỉ có SAN hợp lệ nhưng không nối tới trust anchor | Từ chối chứng chỉ |

Khi rà soát hệ thống hiện hữu, hãy kiểm tra cả quy trình phát hành và quy trình xác minh:

1. CA hoặc đơn vị đăng ký lấy danh sách SAN từ nguồn nào và xác minh quyền kiểm soát ra sao?
2. Có giới hạn số lượng, loại và phạm vi tên được phép ghi vào SAN không?
3. Bên xác thực lấy tên tham chiếu từ đâu? Giá trị đó có độc lập với nội dung chứng chỉ không?
4. Việc xác minh tên DNS và địa chỉ IP có dùng đúng loại SAN không?
5. Hệ thống có còn dùng CN fallback hoặc so khớp một phần tên không?
6. Quy tắc wildcard có bị mở rộng quá mức hoặc không nhất quán giữa các bên không?
7. Có kiểm tra đầy đủ chuỗi tin cậy, thời hạn, mục đích sử dụng, thu hồi và bằng chứng sở hữu khóa riêng không?
8. Khi tên dịch vụ thay đổi hoặc không còn thuộc quyền kiểm soát của chủ thể, chứng chỉ được thay thế và thu hồi như thế nào?

## 11. Những hiểu lầm cần tránh

- **“CN trùng tên là đủ”:** CN không thay thế SAN trong xác minh danh tính dịch vụ hiện đại.
- **“Có SAN là chứng chỉ tự động đáng tin”:** SAN chỉ cung cấp định danh; vẫn cần xác minh chữ ký, chuỗi tin cậy, thời hạn, mục đích, thu hồi và quyền kiểm soát khóa.
- **“Mọi SAN đều là tên miền”:** SAN chứa nhiều loại `GeneralName`; phải dùng quy tắc tương ứng với từng loại.
- **“Một địa chỉ IP có thể đặt trong DNS SAN”:** IP literal cần được kiểm tra qua mục `iPAddress`.
- **“Wildcard bao phủ mọi tên con”:** wildcard có phạm vi khớp giới hạn, thường chỉ một nhãn theo quy tắc xác minh hiện đại.
- **“Tên nằm trong SAN có nghĩa CA đã xác minh mọi thứ về dịch vụ”:** CA xác minh quyền kiểm soát hoặc thông tin theo chính sách phát hành; điều đó không chứng minh dịch vụ không bị xâm nhập hoặc luôn an toàn.
- **“Có thể thêm nhiều tên vào SAN để tránh lỗi kết nối”:** mỗi tên mở rộng phạm vi danh tính của chứng chỉ và cần được xác minh, phê duyệt, quản lý vòng đời.

## 12. Tóm tắt nguyên tắc thiết kế

Subject DN mô tả chủ thể theo cấu trúc tên X.509; CN là một thuộc tính trong cấu trúc đó và có thể vẫn xuất hiện vì lý do mô tả hoặc tương thích. SAN là phần mở rộng được thiết kế để mang các định danh thay thế có kiểu, như DNS, IP, thư điện tử, URI hoặc định danh ứng dụng. Trong xác minh danh tính dịch vụ hiện đại, bên tin cậy phải so sánh tên tham chiếu với SAN phù hợp và không dùng CN làm phương án dự phòng.

Một quyết định xác thực hoàn chỉnh cần kết hợp việc so khớp SAN với xác minh đường dẫn chứng chỉ tới trust anchor, thời hạn, mục đích sử dụng, trạng thái thu hồi, chính sách mật mã và bằng chứng sở hữu khóa riêng. Khi quy tắc phát hành và xác minh được mô tả rõ, SAN giúp danh tính dịch vụ được biểu diễn nhất quán và giảm sự mơ hồ do các cách diễn giải CN khác nhau.

## Tài liệu chuẩn tham khảo

- RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile.
- RFC 9525 — Service Identity in TLS.
