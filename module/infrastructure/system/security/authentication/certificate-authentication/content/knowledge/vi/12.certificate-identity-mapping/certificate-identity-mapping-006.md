# Chuẩn hóa, so sánh và tránh va chạm khi ánh xạ định danh

Chứng chỉ số có thể chứa nhiều dạng định danh: tên DNS, địa chỉ IP, địa chỉ email, URI, tên phân biệt X.500 (Distinguished Name) hoặc định danh riêng theo một hồ sơ. Một hệ thống xác thực thường cần chuyển một trong các giá trị đó thành principal nội bộ để áp dụng quyền truy cập. Nếu hai thành phần diễn giải cùng một định danh theo cách khác nhau, hoặc nếu nhiều định danh khác nhau bị chuẩn hóa thành cùng một giá trị, hệ thống có thể gán nhầm danh tính.

**Chuẩn hóa định danh** là chuyển một giá trị sang dạng biểu diễn thống nhất theo quy tắc đã xác định. **So sánh định danh** là quyết định hai giá trị có đại diện cho cùng một danh tính trong một ngữ cảnh cụ thể hay không. **Va chạm định danh** xảy ra khi hai chủ thể khác nhau bị coi là một, hoặc khi một giá trị chuẩn hóa trùng với giá trị của một chủ thể khác.

Trong xác thực bằng chứng chỉ, không có một phép chuẩn hóa chuỗi duy nhất áp dụng an toàn cho mọi loại tên. Quy tắc so sánh DNS khác email; địa chỉ IP khác URI; Distinguished Name cần quy tắc theo thuộc tính X.500. Vì vậy, hệ thống phải nhận diện đúng loại SAN hoặc trường tên, áp dụng hồ sơ chuẩn hóa riêng, giữ lại nguồn gốc dữ liệu và phát hiện va chạm trước khi ánh xạ sang tài khoản hoặc workload.

Bài học này tập trung vào cách chuẩn hóa, so sánh và tránh va chạm khi ánh xạ danh tính từ chứng chỉ X.509 sang principal nội bộ. Nội dung thuộc phạm vi security tổng quát, độc lập với ngôn ngữ lập trình và nền tảng.

## 1. Vì sao chuẩn hóa định danh quan trọng?

Một chứng chỉ có thể được xác minh mật mã thành công nhưng vẫn không đại diện cho principal mà ứng dụng mong đợi. Sau khi xác minh đường dẫn và chữ ký, ứng dụng cần hiểu các định danh trong chứng chỉ và đối chiếu chúng với danh mục danh tính được quản lý.

Ví dụ, một dịch vụ có thể nhận các giá trị sau:

- `API.Example.COM`
- `api.example.com`
- `api.example.com.`

Với tên DNS, chữ hoa và chữ thường không phân biệt trong việc so sánh tên miền; dấu chấm cuối có thể biểu diễn tên DNS tuyệt đối. Nếu một hệ thống coi ba chuỗi trên là ba tài khoản khác nhau trong khi hệ thống khác coi chúng là một, kết quả ánh xạ có thể không nhất quán.

Ngược lại, nếu hệ thống chuyển mọi chuỗi thành chữ thường và xóa mọi dấu câu, nó có thể gộp các định danh vốn khác nhau. Ví dụ, việc chuyển toàn bộ địa chỉ email thành chữ thường có thể làm thay đổi ý nghĩa phần local-part trong những hệ thống phân biệt chữ hoa/chữ thường.

Chuẩn hóa đúng giúp:

- So sánh nhất quán giữa chứng chỉ, danh mục danh tính và chính sách truy cập.
- Tránh tạo nhiều tài khoản cho cùng một định danh chỉ vì khác cách viết.
- Ngăn hai chủ thể khác nhau bị gộp vào cùng principal.
- Giảm lỗi khi thay chứng chỉ, đổi tên hoặc chuyển CA.
- Tạo quy tắc kiểm toán rõ ràng để giải thích vì sao một chứng chỉ được ánh xạ tới một danh tính.

## 2. Tách xác minh chứng chỉ khỏi ánh xạ danh tính

Ánh xạ định danh chỉ nên diễn ra sau khi chứng chỉ đã vượt qua các kiểm tra bắt buộc. Một chuỗi SAN có cú pháp hợp lệ không tự chứng minh người hoặc dịch vụ sở hữu định danh đó.

Quy trình tổng quát:

~~~text
Nhận chứng chỉ
      |
      v
Phân tích X.509
      |
      v
Xác minh chữ ký, đường dẫn,
thời hạn, trạng thái và mục đích
      |
      v
Chọn loại định danh theo hồ sơ
      |
      v
Chuẩn hóa theo quy tắc của loại tên
      |
      v
Kiểm tra phạm vi và va chạm
      |
      v
Ánh xạ sang principal nội bộ
      |
      v
Áp dụng quyền truy cập
~~~

Các giai đoạn cần được tách riêng:

| Giai đoạn | Điều được xác nhận |
|---|---|
| Xác minh chứng chỉ | Chứng chỉ có đường dẫn và chữ ký đáp ứng chính sách tin cậy |
| Xác minh mục đích | Chứng chỉ được phép dùng cho vai trò xác thực đang xét |
| Chuẩn hóa định danh | Giá trị được chuyển sang dạng chuẩn theo loại tên |
| Ánh xạ principal | Giá trị chuẩn thuộc về danh tính nội bộ nào trong namespace được quản lý |
| Phân quyền | Principal được phép thực hiện hành động nào |

Không nên dùng việc chuẩn hóa để bù cho một chứng chỉ chưa được xác minh. Cũng không nên coi việc một SAN khớp với tên dự kiến là bằng chứng duy nhất rằng CA đã cấp chứng chỉ đúng quy trình.

## 3. Xác định đúng loại định danh trước khi chuẩn hóa

Subject Alternative Name (SAN) có thể chứa nhiều loại tên. Mỗi loại có cú pháp và quy tắc so sánh riêng.

| Loại định danh | Dạng dữ liệu thường gặp | Nguyên tắc so sánh |
|---|---|---|
| `dNSName` | Tên DNS | So sánh theo quy tắc tên DNS và hồ sơ IDNA áp dụng |
| `iPAddress` | Địa chỉ IP dạng octet | So sánh giá trị địa chỉ nhị phân, không chỉ so chuỗi |
| `rfc822Name` | Địa chỉ email | Xử lý domain và local-part theo quy tắc tương ứng |
| `uniformResourceIdentifier` | URI | Phân tích thành phần và áp dụng quy tắc theo scheme, không chuẩn hóa toàn chuỗi tùy tiện |
| `directoryName` | Distinguished Name | So sánh theo quy tắc X.500 và matching rule của từng thuộc tính |
| `otherName` | Định danh có kiểu riêng | Diễn giải theo OID và hồ sơ được hỗ trợ |

Không được lấy giá trị của mọi SAN rồi chuyển thành chuỗi chữ thường để so sánh. Cùng một chuỗi ký tự có thể mang ý nghĩa khác nhau tùy loại SAN; ngược lại, hai chuỗi khác nhau có thể biểu diễn cùng một giá trị trong một loại định danh.

Hồ sơ xác thực cần xác định:

- Loại SAN nào được chấp nhận.
- Loại nào là nguồn định danh chính.
- Có cho phép nhiều giá trị cùng loại không.
- Nếu có nhiều giá trị phù hợp, cách chọn hoặc từ chối.
- Quy tắc chuẩn hóa và so sánh được dùng.
- Namespace nào được dùng để tìm principal.

## 4. Chuẩn hóa tên DNS

Tên DNS không phân biệt chữ hoa và chữ thường. Vì vậy, khi so sánh DNS, `API.Example.COM` và `api.example.com` có thể được xem là cùng tên. Tên có dấu chấm cuối như `api.example.com.` cũng cần được xử lý theo một quy tắc thống nhất về tên tuyệt đối.

Các điểm cần kiểm soát:

- Chuyển tên DNS sang dạng chữ thường theo quy tắc ASCII sau khi đã xử lý IDNA phù hợp.
- Xác định rõ cách xử lý dấu chấm cuối; không xóa dấu chấm tùy tiện khỏi các loại định danh khác.
- Phân biệt nhãn DNS và toàn bộ tên; không so khớp bằng phép tìm chuỗi con.
- Kiểm tra độ dài và cú pháp nhãn theo quy tắc DNS.
- Xử lý tên quốc tế hóa bằng một hồ sơ IDNA thống nhất.
- Không dùng cách hiển thị Unicode làm khóa định danh duy nhất nếu hệ thống so sánh trên dạng A-label.

### Tên quốc tế hóa và IDNA

Tên DNS có thể chứa ký tự ngoài ASCII. IDNA định nghĩa cách biểu diễn và xử lý các nhãn quốc tế hóa. Một tên hiển thị bằng Unicode có thể có dạng A-label tương ứng bắt đầu bằng `xn--`.

Hai thành phần phải thống nhất phiên bản và hồ sơ IDNA được áp dụng. Không nên để một hệ thống chuẩn hóa theo một phiên bản, còn hệ thống khác chuẩn hóa theo phiên bản khác mà không kiểm tra tương thích.

Unicode cũng có các ký tự nhìn gần giống nhau. Ví dụ, ký tự Latin và ký tự thuộc bảng chữ cái khác có thể trông giống nhau nhưng có mã điểm khác nhau. Chuẩn hóa DNS không tự giải quyết mọi nguy cơ giả mạo bằng ký tự đồng hình (homograph). Cần có chính sách đăng ký tên, kiểm tra nhãn đáng ngờ và hiển thị rõ dạng tên đã chuẩn hóa.

### Wildcard trong tên DNS

Wildcard trong chứng chỉ máy chủ phải được xử lý theo quy tắc xác minh tên của giao thức và hồ sơ áp dụng. Không dùng phép so khớp chuỗi rộng như `*.example.com` khớp mọi chuỗi kết thúc bằng `example.com`.

Nếu hồ sơ cho phép wildcard, cần giới hạn vị trí và phạm vi nhãn. Ví dụ, wildcard ở nhãn ngoài cùng bên trái thường chỉ đại diện cho một nhãn con theo quy tắc xác minh tên máy chủ; không mặc định mở rộng qua nhiều cấp tên.

Wildcard là quy tắc khớp tên máy chủ, không phải cách tạo principal chung cho mọi workload trong một miền. Ánh xạ principal cần có chính sách riêng để tránh nhiều dịch vụ bị gộp thành cùng một tài khoản.

## 5. Chuẩn hóa địa chỉ IP

SAN `iPAddress` chứa địa chỉ IP dưới dạng byte, không phải một chuỗi tùy ý. Khi so sánh, nên phân tích thành giá trị địa chỉ IPv4 hoặc IPv6 rồi so sánh các byte theo đúng họ địa chỉ.

Ví dụ, địa chỉ IPv6 có thể được viết với chữ hoa hoặc chữ thường trong phần chữ số hexa, và có thể dùng dạng rút gọn cho các nhóm số 0. Các biểu diễn văn bản khác nhau có thể đại diện cho cùng một địa chỉ.

Nguyên tắc:

- Phân tích đúng số byte và họ địa chỉ.
- So sánh giá trị nhị phân sau khi phân tích.
- Không dùng phép so sánh chuỗi văn bản thô.
- Không tự chuyển đổi IPv4-mapped IPv6 sang IPv4 nếu hồ sơ không quy định rõ.
- Không coi hostname phân giải thành một địa chỉ IP là tương đương với SAN IP.

Tên DNS và địa chỉ IP là hai loại định danh khác nhau. Nếu ứng dụng kết nối bằng IP, cần có quy tắc xác minh SAN IP phù hợp; không nên suy ra danh tính chỉ vì DNS của một tên trả về cùng địa chỉ.

## 6. Chuẩn hóa địa chỉ email

SAN `rfc822Name` biểu diễn địa chỉ email. Một địa chỉ email gồm phần local-part trước ký tự `@` và phần domain sau ký tự đó.

Hai phần này không có cùng quy tắc:

- Domain không phân biệt chữ hoa/chữ thường theo quy tắc tên miền.
- Local-part có thể phân biệt chữ hoa/chữ thường tùy hệ thống nhận thư.

Vì vậy, chuyển toàn bộ địa chỉ email thành chữ thường có thể làm gộp hai mailbox mà một hệ thống coi là khác nhau. Nếu tổ chức quy định local-part không phân biệt hoa thường, quy tắc đó phải được áp dụng thống nhất và được ghi trong hồ sơ định danh.

Khi chuẩn hóa email:

1. Phân tích địa chỉ theo cú pháp được chấp nhận.
2. Tách local-part và domain bằng quy tắc cú pháp, không chỉ cắt tại ký tự `@` đầu tiên nếu dạng địa chỉ cho phép cấu trúc phức tạp.
3. Chuẩn hóa domain theo quy tắc DNS/IDNA.
4. Giữ nguyên local-part hoặc áp dụng quy tắc riêng được tổ chức xác nhận.
5. Kiểm tra va chạm trước khi ánh xạ vào tài khoản.

Không tự loại bỏ dấu chấm, dấu cộng hoặc phần mở rộng trong local-part chỉ vì một nhà cung cấp email có quy ước riêng. Những quy tắc đó không áp dụng chung cho mọi hệ thống.

## 7. Chuẩn hóa URI

URI có nhiều thành phần: scheme, authority, host, port, path, query và fragment. Một số thành phần có thể được chuẩn hóa theo quy tắc chung; một số thành phần phụ thuộc scheme hoặc ứng dụng.

Ví dụ:

~~~text
spiffe://trust.example/ns/payments/sa/processor
https://api.example.com/v1/clients/42
~~~

Không nên chuyển toàn bộ URI thành chữ thường. Scheme và hostname không phân biệt chữ hoa/chữ thường theo quy tắc URI/DNS, nhưng path và query có thể phân biệt chữ hoa/chữ thường theo ứng dụng. Thay đổi path có thể khiến URI trỏ đến một tài nguyên khác.

Khi so sánh URI:

- Phân tích URI thành các thành phần theo chuẩn.
- Chuẩn hóa scheme và hostname theo quy tắc tương ứng.
- Xử lý port mặc định chỉ khi quy tắc scheme xác định rõ.
- Không tự giải mã hoặc mã hóa percent-encoding nếu việc đó làm thay đổi ý nghĩa của ký tự reserved.
- Giữ nguyên phân biệt chữ hoa/chữ thường trong path/query trừ khi hồ sơ ứng dụng quy định khác.
- Quy định rõ có xét fragment hay không; nhiều ngữ cảnh định danh không dùng fragment.
- Kiểm tra scheme được phép và namespace của URI.

Với URI dùng làm danh tính workload, cần có hồ sơ xác định authority, path và các thành phần có ý nghĩa. Không được coi hai URI tương đương chỉ vì chúng có cùng hostname.

## 8. So sánh Distinguished Name (DN)

Subject và Issuer trong X.509 thường được biểu diễn bằng Distinguished Name (DN), gồm các Relative Distinguished Name (RDN). Mỗi RDN có thể chứa một hoặc nhiều thuộc tính, chẳng hạn commonName, organizationName, organizationalUnitName hoặc countryName.

Không nên so sánh DN bằng chuỗi hiển thị thuần túy. Cùng một DN có thể được biểu diễn với thứ tự thuộc tính hoặc cách escape khác nhau; các thuộc tính cũng có matching rule riêng.

Các nguyên tắc:

- Phân tích DN thành cấu trúc Name/RDN/AttributeTypeAndValue.
- Giữ đúng thứ tự các RDN theo cấu trúc DN.
- Với RDN nhiều thuộc tính, áp dụng quy tắc so sánh của từng thuộc tính và tập thuộc tính theo chuẩn.
- Chuẩn hóa khoảng trắng, chữ hoa/chữ thường và Unicode theo matching rule tương ứng, không áp dụng một quy tắc chung cho mọi thuộc tính.
- Không loại bỏ thuộc tính vì cho rằng nó không quan trọng nếu chính sách nhận diện có sử dụng thuộc tính đó.
- Không dùng DN một mình làm principal nếu nhiều CA hoặc nhiều tenant có thể cấp cùng tên.

DN chủ yếu mô tả tên trong không gian X.500. Nó không nhất thiết là định danh duy nhất toàn cục. Hai CA khác nhau có thể cấp chứng chỉ cho cùng một DN; một tổ chức cũng có thể tái sử dụng tên sau khi một chủ thể ngừng hoạt động.

## 9. Xử lý otherName và định danh riêng

SAN `otherName` cho phép mang định danh có kiểu riêng được nhận diện bằng OID. Một số hồ sơ có thể dùng otherName để biểu diễn UPN, định danh workload hoặc một namespace đặc thù.

Với mỗi OID được hỗ trợ, hệ thống cần biết:

- Kiểu ASN.1 của giá trị.
- Quy tắc giải mã và xác thực cú pháp.
- Quy tắc chuẩn hóa và so sánh.
- Namespace và chủ thể có thẩm quyền cấp giá trị.
- Cách xử lý giá trị không hỗ trợ hoặc có cấu trúc không hợp lệ.

Không được diễn giải một otherName chưa biết OID thành chuỗi tùy ý rồi dùng làm principal. Nếu không hỗ trợ kiểu định danh, hãy từ chối ánh xạ theo hồ sơ đó hoặc bỏ qua đúng theo chính sách đã định nghĩa; không tự suy đoán ý nghĩa.

## 10. Unicode, chuẩn hóa và ký tự đồng hình

Unicode cho phép nhiều chuỗi có thể hiển thị giống nhau nhưng có biểu diễn mã khác nhau. Một ký tự có thể được biểu diễn bằng một code point dựng sẵn hoặc bằng một ký tự cơ sở kết hợp với dấu. Các dạng chuẩn hóa như NFC/NFD xử lý một số khác biệt biểu diễn này.

NFKC/NFKD còn thực hiện chuẩn hóa tương thích, có thể gộp các ký tự có hình thức hoặc ý nghĩa tương thích. Điều đó hữu ích trong một số tìm kiếm nhưng có thể làm mất phân biệt mà hệ thống định danh cần giữ.

Do đó:

- Chọn một dạng chuẩn hóa Unicode phù hợp với loại định danh và hồ sơ.
- Không áp dụng NFKC cho mọi trường tên chỉ vì nó tạo ra ít dạng chuỗi hơn.
- Không giả định case folding an toàn cho mọi ngôn ngữ hoặc mọi thuộc tính.
- Giữ giá trị gốc để kiểm toán và hỗ trợ hiển thị.
- Phát hiện ký tự điều khiển, ký tự vô hình và ký tự đồng hình có rủi ro.
- Không nhầm kiểm tra ký tự đồng hình với phép chuẩn hóa; đây là hai kiểm soát khác nhau.

### Chuẩn hóa không loại bỏ mọi nguy cơ giả mạo

Hai tên có thể khác nhau về mã điểm nhưng nhìn gần giống nhau. Ngược lại, hai cách biểu diễn Unicode có thể chuẩn hóa thành cùng một chuỗi. Một hệ thống cần cả quy tắc chuẩn hóa lẫn quy trình đăng ký tên và cảnh báo tên dễ gây nhầm.

Khi hiển thị danh tính nhạy cảm, có thể cung cấp dạng Unicode dễ đọc cùng dạng ASCII/A-label hoặc mã định danh nội bộ để người vận hành đối chiếu. Không nên chỉ dựa vào hình thức hiển thị để quyết định quyền truy cập.

## 11. Xác định namespace để tránh gộp nhầm chủ thể

Một giá trị định danh chỉ có ý nghĩa trong một phạm vi. Ví dụ, `worker-17` có thể là định danh hợp lệ trong hai tenant khác nhau. Nếu hệ thống dùng riêng chuỗi đó làm khóa principal, hai workload có thể bị gộp nhầm.

Namespace có thể bao gồm:

- Tổ chức hoặc tenant.
- Môi trường, chẳng hạn production hoặc test.
- Loại danh tính, chẳng hạn workload, thiết bị hoặc người dùng.
- Miền tin cậy hoặc định danh CA đã được xác minh.
- Hồ sơ phát hành và mục đích chứng chỉ.

Một khóa ánh xạ khái niệm có thể gồm:

~~~text
Identity Mapping Key
  = Trust Domain
  + Identity Type
  + Canonical Identifier
~~~

`Trust Domain` phải là định danh ổn định do hệ thống quản lý, gắn với CA hoặc miền tin cậy đã được xác minh. Không nên chỉ dùng chuỗi Issuer DN vì các CA khác nhau có thể có tên giống nhau. Cũng không nên dùng riêng fingerprint của chứng chỉ leaf làm principal lâu dài, vì fingerprint thay đổi khi chứng chỉ được cấp lại.

Serial number và fingerprint hữu ích để nhận diện một bản chứng chỉ cụ thể trong kiểm toán hoặc thu hồi. Chúng không nhất thiết là định danh ổn định của người dùng hoặc workload qua nhiều lần cấp chứng chỉ.

## 12. Phát hiện và ngăn chặn va chạm định danh

Va chạm có thể xảy ra ở nhiều lớp:

1. Hai chuỗi gốc khác nhau bị chuẩn hóa thành cùng giá trị.
2. Hai loại định danh khác nhau bị đưa vào cùng một trường so sánh.
3. Hai CA khác nhau cấp cùng một tên.
4. Hai tenant dùng cùng tên workload.
5. Một tên cũ được tái sử dụng cho chủ thể mới.
6. Nhiều SAN trong cùng chứng chỉ cùng khớp một quy tắc nhưng trỏ tới các principal khác nhau.

Biện pháp phòng ngừa:

- Dùng namespace rõ ràng, không so sánh tên trần trên toàn hệ thống.
- Duy trì ràng buộc duy nhất trên khóa ánh xạ đã chuẩn hóa trong từng namespace.
- Kiểm tra va chạm khi đăng ký hoặc cấp mới định danh, không chờ đến lúc xác thực.
- Không âm thầm chọn giá trị SAN đầu tiên nếu có nhiều ứng viên.
- Từ chối trường hợp một chứng chỉ ánh xạ mơ hồ sang nhiều principal.
- Lưu giá trị gốc, giá trị chuẩn hóa, loại tên và phiên bản quy tắc.
- Có quy trình xử lý tên cũ, alias, đổi tên và tái sử dụng định danh.
- Rà soát định kỳ các principal trùng hoặc có nhiều nguồn cấp không tương thích.

### Kiểm tra va chạm trước khi cấp chứng chỉ

Một CA hoặc hệ thống đăng ký nên kiểm tra định danh được yêu cầu có đang thuộc về principal khác trong cùng namespace không. Nếu đã có, cần xác minh đây là cấp lại cho cùng chủ thể, alias hợp lệ hay một yêu cầu chiếm đoạt tên.

Không nên tự động chuyển quyền sở hữu chỉ vì một bên mới chứng minh được quyền kiểm soát một tài nguyên có tên giống nhau. Cần quy trình xác minh, phê duyệt và ghi nhận thay đổi chủ sở hữu.

## 13. Nhiều SAN và quy tắc chọn định danh

Một chứng chỉ có thể chứa nhiều SAN cùng loại hoặc khác loại. Điều đó hữu ích khi một dịch vụ có nhiều tên hợp lệ, nhưng làm cho ánh xạ principal phức tạp hơn.

Ví dụ, một chứng chỉ máy chủ có thể chứa:

- `api.example.com`
- `api.internal.example`
- `service.example.net`

Các tên có thể đều hợp lệ cho việc xác minh kết nối, nhưng không nhất thiết đại diện cho ba principal khác nhau. Tùy hồ sơ, chúng có thể là alias của cùng một workload. Hệ thống phải có quy tắc xác định:

- SAN nào là định danh chính để ánh xạ principal.
- SAN nào chỉ là alias phục vụ kết nối.
- Alias có được đăng ký trước và gắn với cùng chủ sở hữu không.
- Có cho phép nhiều namespace trong một chứng chỉ không.
- Điều gì xảy ra nếu một SAN trỏ tới principal khác hoặc không được đăng ký.

Không nên tự động tạo một tài khoản mới cho từng SAN. Cũng không nên chọn ngẫu nhiên một SAN hoặc phụ thuộc vào thứ tự xuất hiện trong chứng chỉ.

Nếu hồ sơ yêu cầu một định danh duy nhất, chứng chỉ có nhiều giá trị phù hợp phải bị từ chối hoặc chuyển sang quy trình xử lý rõ ràng. Nếu hồ sơ cho phép alias, mọi alias cần được xác minh và đăng ký trước.

## 14. Ánh xạ principal ổn định qua cấp lại và đổi tên

Chứng chỉ thường được cấp lại khi hết hạn, xoay vòng khóa, thay CA hoặc thay đổi thuộc tính. Nếu principal nội bộ được tạo từ fingerprint chứng chỉ, mỗi lần cấp lại có thể tạo ra một danh tính mới dù workload không đổi.

Một mô hình tốt tách:

- **Principal ID:** định danh nội bộ ổn định của người dùng, thiết bị hoặc workload.
- **Canonical identifier:** giá trị định danh đã chuẩn hóa theo hồ sơ.
- **Certificate instance:** bản chứng chỉ cụ thể, nhận diện bằng fingerprint/serial và issuer.
- **Alias:** các tên bổ sung được liên kết có kiểm soát với principal.

Khi cấp lại:

1. Xác minh chứng chỉ mới và đường dẫn.
2. Chuẩn hóa định danh theo cùng hồ sơ và phiên bản quy tắc.
3. Kiểm tra namespace và va chạm.
4. Xác định principal hiện có thông qua registry được quản lý.
5. Liên kết chứng chỉ mới với principal đó sau khi điều kiện được đáp ứng.
6. Gỡ liên kết hoặc thu hồi chứng chỉ cũ theo chính sách.

Khi đổi tên hoặc chuyển chủ sở hữu, cần quy trình thay đổi rõ ràng. Không nên suy ra rằng tên mới và tên cũ cùng một principal chỉ vì chúng xuất hiện trong cùng một yêu cầu hoặc chứng chỉ.

## 15. Phiên bản hóa quy tắc chuẩn hóa

Quy tắc chuẩn hóa có thể thay đổi theo chuẩn, hồ sơ IDNA, chính sách Unicode hoặc yêu cầu nghiệp vụ. Nếu hệ thống thay quy tắc mà không quản lý phiên bản, cùng một chứng chỉ có thể ánh xạ khác nhau ở các thành phần hoặc tại các thời điểm khác nhau.

Nên ghi nhận:

- Loại định danh và OID/kiểu SAN.
- Phiên bản hồ sơ chuẩn hóa.
- Quy tắc Unicode/IDNA hoặc matching rule được sử dụng.
- Namespace và trust domain.
- Giá trị gốc và giá trị chuẩn hóa.
- Thời điểm và thành phần thực hiện ánh xạ.
- Kết quả kiểm tra va chạm và principal được chọn.

Khi nâng cấp quy tắc:

1. Tạo bộ quy tắc mới có phiên bản rõ ràng.
2. Chạy thử trên dữ liệu hiện có để tìm trường hợp giá trị chuẩn hóa thay đổi.
3. Phát hiện va chạm mới trước khi áp dụng.
4. Lập kế hoạch di chuyển alias và principal.
5. Triển khai nhất quán trên các thành phần xác thực.
6. Theo dõi lỗi ánh xạ và có khả năng quay lại quy tắc trước nếu chính sách cho phép.

Không nên âm thầm thay đổi khóa định danh đã dùng để phân quyền. Mọi thay đổi ảnh hưởng đến principal cần được phê duyệt và kiểm toán.

## 16. Ghi log và bảo vệ dữ liệu định danh

Log ánh xạ cần đủ thông tin để giải thích quyết định, nhưng không nên lưu dữ liệu cá nhân hoặc chứng chỉ thô nhiều hơn mức cần thiết.

Thông tin hữu ích:

| Trường log | Mục đích |
|---|---|
| Certificate fingerprint hoặc serial + issuer reference | Nhận diện bản chứng chỉ đã kiểm tra |
| Loại SAN/định danh | Biết quy tắc nào đã được áp dụng |
| Giá trị chuẩn hóa hoặc mã tham chiếu | Tái hiện phép ánh xạ trong phạm vi được phép |
| Phiên bản quy tắc | Giải thích kết quả theo thời điểm |
| Trust domain/namespace | Xác định phạm vi so sánh |
| Principal ID | Biết danh tính nội bộ được chọn |
| Kết quả va chạm | Ghi nhận trường hợp bị từ chối hoặc cần xử lý |
| Quyết định và lý do | Hỗ trợ kiểm toán và điều tra |

Nếu định danh chứa email, tên cá nhân hoặc thông tin thiết bị nhạy cảm, hãy giới hạn quyền xem và thời gian lưu giữ. Có thể dùng mã tham chiếu hoặc giá trị băm có kiểm soát trong log vận hành, nhưng không dùng hash đơn giản thay cho định danh có namespace nếu điều đó tạo ra va chạm hoặc cho phép dò đoán.

Không ghi khóa riêng hoặc bí mật xác thực vào log. Dữ liệu chứng chỉ là công khai về mặt mật mã nhưng metadata nhận diện vẫn cần được bảo vệ theo chính sách riêng tư.

## 17. Các lỗi thường gặp khi chuẩn hóa và ánh xạ

| Anti-pattern | Rủi ro | Cách khắc phục |
|---|---|---|
| Chuyển mọi SAN thành chữ thường | Gộp các loại định danh có quy tắc khác nhau | Phân loại SAN trước, áp dụng quy tắc riêng |
| So sánh DN bằng chuỗi hiển thị | Khác cách biểu diễn gây sai lệch | So sánh cấu trúc theo matching rule X.500 |
| Chỉ dùng Subject CN làm principal | Tên có thể trùng hoặc không phải nguồn định danh phù hợp | Ưu tiên SAN theo hồ sơ và namespace rõ |
| Dùng fingerprint chứng chỉ làm principal lâu dài | Cấp lại chứng chỉ tạo principal mới | Tách principal ổn định khỏi certificate instance |
| Bỏ qua namespace/tenant | Hai chủ thể cùng tên bị gộp | Đưa trust domain và phạm vi vào khóa ánh xạ |
| Xóa mọi dấu chấm hoặc ký tự đặc biệt | Làm biến đổi ý nghĩa của định danh | Chỉ chuẩn hóa theo quy tắc của loại tên |
| Lowercase toàn bộ email | Có thể gộp local-part vốn phân biệt hoa thường | Xử lý local-part và domain riêng |
| Lowercase toàn bộ URI | Làm thay đổi path hoặc query có phân biệt hoa thường | Phân tích URI thành thành phần và chuẩn hóa có chọn lọc |
| Chuẩn hóa Unicode bằng NFKC cho mọi trường | Gộp các giá trị vốn cần phân biệt | Chọn normalization form theo hồ sơ |
| Bỏ qua ký tự đồng hình | Tên nhìn giống nhau có thể thuộc chủ thể khác | Kết hợp phát hiện homograph và kiểm soát đăng ký |
| Chọn SAN đầu tiên | Kết quả phụ thuộc thứ tự, có thể ánh xạ nhầm | Quy định định danh chính và xử lý đa giá trị |
| Tự động gộp alias | Có thể cấp quyền chéo giữa các workload | Đăng ký alias có phê duyệt và kiểm tra va chạm |
| Thay quy tắc chuẩn hóa không phiên bản | Các thành phần ánh xạ khác nhau | Phiên bản hóa và triển khai đồng bộ |

## 18. Tình huống minh họa: hai workload trùng tên sau chuẩn hóa

Một nền tảng có hai tenant, `team-a` và `team-b`. Cả hai đều có workload mang tên `processor`. Chứng chỉ của mỗi workload chứa một SAN URI có cấu trúc riêng:

~~~text
spiffe://trust.example/tenant/team-a/processor
spiffe://trust.example/tenant/team-b/processor
~~~

Nếu hệ thống chỉ lấy phần cuối `processor` làm principal, hai workload sẽ bị gộp. Nếu hệ thống lấy toàn bộ URI nhưng chuyển thành chữ thường và bỏ các thành phần namespace, nó vẫn tạo ra va chạm.

Quy trình đúng:

1. Xác minh đường dẫn chứng chỉ và quyền phát hành của trust domain.
2. Phân tích SAN URI theo hồ sơ URI được hỗ trợ.
3. Chuẩn hóa scheme, authority và các thành phần theo quy tắc đã định nghĩa.
4. Giữ thành phần tenant trong namespace.
5. Tạo khóa ánh xạ gồm trust domain, loại định danh và URI chuẩn hóa.
6. Kiểm tra khóa đó thuộc principal đã đăng ký nào.
7. Từ chối nếu cùng khóa ánh xạ đang được gán cho hai principal khác nhau.

Kết quả là hai workload có tên ngắn giống nhau vẫn được nhận diện độc lập vì chúng thuộc hai namespace khác nhau.

## 19. Checklist chuẩn hóa và so sánh định danh

- [ ] Chứng chỉ đã vượt qua xác minh đường dẫn, chữ ký, thời hạn, trạng thái và mục đích.
- [ ] Xác định rõ loại định danh được dùng từ SAN hoặc trường được hồ sơ cho phép.
- [ ] Có quy tắc chuẩn hóa riêng cho DNS, IP, email, URI, DN và otherName.
- [ ] Quy tắc IDNA và Unicode được xác định, phiên bản hóa và áp dụng thống nhất.
- [ ] Không dùng phép so sánh chuỗi thô cho DN hoặc địa chỉ IP.
- [ ] Không chuyển toàn bộ email hoặc URI thành chữ thường.
- [ ] Wildcard được xử lý theo đúng hồ sơ xác minh tên, không dùng khớp chuỗi rộng.
- [ ] Namespace bao gồm trust domain, loại định danh và phạm vi tenant/môi trường khi cần.
- [ ] Principal ID ổn định được tách khỏi fingerprint hoặc serial của từng chứng chỉ.
- [ ] Nhiều SAN được xử lý theo quy tắc rõ ràng, không chọn tùy tiện.
- [ ] Kiểm tra va chạm trước khi đăng ký, cấp chứng chỉ và ánh xạ.
- [ ] Alias, đổi tên và tái sử dụng định danh có quy trình phê duyệt.
- [ ] Log lưu phiên bản quy tắc, nguồn, namespace và lý do quyết định.
- [ ] Dữ liệu định danh được bảo vệ theo yêu cầu riêng tư và thời hạn lưu giữ.

## 20. Nguyên tắc cần nhớ

Chuẩn hóa định danh phải phụ thuộc vào loại tên và hồ sơ xác thực. DNS, IP, email, URI, DN và otherName có quy tắc biểu diễn và so sánh khác nhau. Một phép chuyển đổi chung như lowercase, bỏ dấu câu hoặc xóa khoảng trắng có thể tạo va chạm và làm thay đổi ý nghĩa định danh.

Để ánh xạ an toàn, hãy xác minh chứng chỉ trước, chọn đúng loại định danh, chuẩn hóa theo quy tắc có phiên bản, so sánh trong namespace được quản lý và từ chối trường hợp mơ hồ hoặc va chạm. Giữ principal ổn định qua các lần cấp lại, đồng thời quản lý alias và thay đổi tên có kiểm soát. Nhờ đó, chứng chỉ được liên kết với đúng người dùng, thiết bị hoặc workload mà không vô tình gộp các chủ thể khác nhau.
