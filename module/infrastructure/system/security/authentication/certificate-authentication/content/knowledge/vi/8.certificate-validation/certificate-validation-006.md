# Đối chiếu định danh mong đợi với SAN theo quy tắc của giao thức

Khi xác minh chứng chỉ, việc kiểm tra chữ ký CA và thời hạn hiệu lực chưa đủ để kết luận chứng chỉ thuộc về đúng máy chủ, dịch vụ hoặc chủ thể mà bên kết nối muốn truy cập. Bên xác minh còn phải đối chiếu **định danh mong đợi** với các định danh được chứng chỉ công bố trong phần mở rộng Subject Alternative Name (SAN).

SAN có thể chứa nhiều loại định danh, chẳng hạn tên DNS, địa chỉ IP, địa chỉ email hoặc URI. Mỗi loại có cách biểu diễn và quy tắc so khớp riêng. Không thể lấy một chuỗi trong SAN rồi so sánh tùy ý với tên máy, địa chỉ kết nối hoặc tên do bên kia tự khai. Quy tắc cần áp dụng phụ thuộc vào giao thức và loại định danh mà giao thức đó sử dụng.

Bài học này giải thích cách xác định định danh mong đợi, cách đọc và so khớp các loại SAN, các trường hợp dễ nhầm lẫn và cách kiểm thử quyết định xác minh. Nội dung thuộc phạm vi security chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Hai phía của phép đối chiếu

Để xác minh danh tính qua chứng chỉ, cần phân biệt:

- **Định danh tham chiếu (reference identity):** danh tính mà bên xác minh mong đợi dựa trên mục tiêu kết nối hoặc ngữ cảnh nghiệp vụ đã xác định trước.
- **Định danh được chứng nhận (presented identity):** một hoặc nhiều định danh mà chứng chỉ công bố, thường nằm trong SAN.

Ví dụ, người dùng truy cập dịch vụ bằng tên `portal.example.org`. Định danh tham chiếu là tên dịch vụ mà người dùng định truy cập. Chứng chỉ máy chủ có thể chứa SAN loại DNS với giá trị `portal.example.org`. Bên xác minh so sánh hai giá trị theo quy tắc của giao thức.

```text
Mục tiêu được chọn trước khi xác minh
       |
       v
Định danh tham chiếu
       |
       | so khớp theo quy tắc giao thức
       v
SAN trong chứng chỉ
       |
       +-- DNS name
       +-- IP address
       +-- URI
       +-- email address
       +-- loại định danh khác được giao thức hỗ trợ
       |
       v
Khớp hợp lệ? ---- Có ----> Tiếp tục các kiểm tra khác
       |
       Không
       v
Từ chối chứng chỉ cho mục đích này
```

Định danh tham chiếu phải được xác định từ nguồn đáng tin cậy, chẳng hạn tên máy chủ trong cấu hình dịch vụ, URI đích do ứng dụng lựa chọn hoặc định danh được quản trị viên cấu hình. Không được lấy chính SAN do bên kết nối gửi đến làm giá trị mong đợi rồi kết luận nó khớp với chính nó.

Phép đối chiếu chỉ trả lời câu hỏi: “Chứng chỉ này có đại diện cho đúng định danh mà bên xác minh cần không?”. Nó không thay thế việc xác minh chuỗi chứng chỉ, trạng thái thu hồi, thời hạn, mục đích sử dụng hoặc quyền truy cập.

## 2. SAN là gì và vì sao được ưu tiên?

Subject Alternative Name là phần mở rộng trong chứng chỉ X.509 dùng để chứa các định danh bổ sung của chủ thể. SAN hỗ trợ một chứng chỉ đại diện cho một hoặc nhiều tên hoặc định danh theo các kiểu dữ liệu xác định.

Các loại SAN thường gặp:

| Kiểu SAN | Dạng định danh | Ví dụ |
|---|---|---|
| dNSName | Tên DNS | `api.example.org` |
| iPAddress | Địa chỉ IPv4 hoặc IPv6 | `192.0.2.25`, `2001:db8::25` |
| uniformResourceIdentifier | URI | `spiffe://example.org/workload/payments` |
| rfc822Name | Địa chỉ email | `operator@example.org` |
| otherName | Định danh theo định dạng được định nghĩa riêng | Một kiểu định danh do profile hoặc giao thức quy định |
| directoryName | Distinguished Name | Danh tính dạng X.500 theo profile áp dụng |

SAN được thiết kế để thể hiện các loại định danh rõ ràng thay vì dựa vào một trường tên chung. Với xác minh máy chủ TLS hiện đại, định danh DNS hoặc IP mong đợi cần được đối chiếu với kiểu SAN tương ứng. Không nên dựa vào Common Name (CN) trong Subject như một phương án thay thế khi SAN không có giá trị phù hợp. Các hướng dẫn xác minh dịch vụ TLS hiện hành, bao gồm RFC 9525, không còn khuyến nghị dùng CN-ID để xác minh danh tính máy chủ.

Một chứng chỉ có thể có nhiều SAN, nhưng điều đó không có nghĩa mọi giá trị đều được chấp nhận trong mọi giao thức. Bên xác minh phải chọn đúng loại định danh và áp dụng đúng quy tắc so khớp của giao thức đang sử dụng.

## 3. Xác định định danh mong đợi trước khi xem chứng chỉ

Bước quan trọng đầu tiên là xác định bên xác minh thực sự muốn kết nối với ai. Nguồn của định danh tham chiếu phụ thuộc giao thức và kiến trúc.

| Ngữ cảnh | Định danh tham chiếu thường dùng |
|---|---|
| Truy cập dịch vụ HTTPS bằng tên | Hostname trong URL đích |
| Truy cập dịch vụ bằng địa chỉ IP | Địa chỉ IP mà ứng dụng chọn làm định danh đích |
| Kết nối dịch vụ theo URI định danh | URI hoặc định danh dịch vụ theo profile của giao thức |
| Xác thực client hoặc workload | Định danh client/workload đã được cấu hình hoặc đăng ký |
| Xác minh địa chỉ email | Địa chỉ email cần xác minh theo chính sách ứng dụng |

Ví dụ, ứng dụng được cấu hình để truy cập `https://billing.example.org`. Định danh mong đợi cho xác minh máy chủ là `billing.example.org`. Nếu DNS phân giải tên này thành địa chỉ `192.0.2.80`, việc kết nối đến địa chỉ đó không tự làm thay đổi định danh mong đợi thành IP. DNS chỉ giúp tìm địa chỉ mạng; nó không tự thay thế danh tính dịch vụ mà ứng dụng yêu cầu.

Tương tự, nếu người dùng truy cập bằng địa chỉ IP trực tiếp, giao thức có thể yêu cầu đối chiếu IP đó với SAN kiểu iPAddress. Một SAN dNSName chứa tên máy có thể không đủ để xác minh kết nối được định danh bằng IP.

### Định danh không được lấy từ dữ liệu không đáng tin

Một số nguồn có thể bị thay đổi hoặc kiểm soát bởi bên không đáng tin:

- Tên máy do máy chủ tự gửi trong phản hồi.
- Header ứng dụng nhận được sau khi kết nối.
- Tên reverse DNS suy ra từ địa chỉ IP.
- CN hoặc SAN của chính chứng chỉ đang được xác minh.
- Tên hiển thị không có quy trình xác minh.

Nguồn tham chiếu cần được xác định trước hoặc được bảo vệ bằng quy trình cấu hình, phân giải và xác thực phù hợp. Nếu kẻ tấn công có thể tự quyết định giá trị tham chiếu, phép so khớp có thể trở nên vô nghĩa.

## 4. So khớp SAN kiểu DNS (dNSName)

Với giao thức xác minh máy chủ bằng hostname, bên xác minh thường đối chiếu hostname mong đợi với một SAN kiểu dNSName theo quy tắc của giao thức.

Ví dụ:

| Hostname mong đợi | dNSName trong SAN | Kết quả minh họa |
|---|---|---|
| `api.example.org` | `api.example.org` | Khớp |
| `API.EXAMPLE.ORG` | `api.example.org` | Khớp theo quy tắc DNS không phân biệt chữ hoa/thường |
| `api.example.org` | `web.example.org` | Không khớp |
| `example.org` | `api.example.org` | Không khớp |
| `api.dev.example.org` | `api.example.org` | Không khớp |
| `api.example.org` | `*.example.org` | Có thể khớp nếu giao thức cho phép wildcard và thỏa quy tắc wildcard |

Tên DNS không phân biệt chữ hoa và chữ thường. Tuy nhiên, chuẩn hóa hostname cần theo quy tắc của giao thức và xử lý tên miền quốc tế hóa (IDN) một cách nhất quán. Không nên tự viết quy tắc chuẩn hóa tùy ý rồi dùng kết quả đó làm căn cứ xác minh.

### Wildcard DNS

Wildcard có thể được cho phép trong một số quy tắc xác minh máy chủ, nhưng phạm vi phải được giới hạn rõ. Theo quy tắc phổ biến hiện hành, wildcard chỉ xuất hiện ở toàn bộ nhãn ngoài cùng bên trái và thay thế đúng một nhãn DNS.

Ví dụ với SAN `*.example.org`:

| Tên mong đợi | Kết quả |
|---|---|
| `api.example.org` | Khớp |
| `www.example.org` | Khớp |
| `example.org` | Không khớp |
| `a.b.example.org` | Không khớp vì có nhiều hơn một nhãn ở bên trái |
| `api.dev.example.org` | Không khớp |
| `api-example.org` | Không khớp |

Các dạng wildcard một phần như `api*.example.org` hoặc `*api.example.org` không nên được chấp nhận trong xác minh hostname TLS hiện đại. Không được tự mở rộng wildcard để khớp nhiều nhãn hoặc các chuỗi con tùy ý.

Wildcard mở rộng phạm vi tên mà một khóa có thể đại diện. Nếu khóa riêng bị lộ, tác động có thể ảnh hưởng đến nhiều hostname. Vì vậy, việc cấp wildcard cần có mục đích, chủ sở hữu và phê duyệt rõ ràng; không nên sử dụng chỉ để giảm số lượng chứng chỉ.

## 5. So khớp SAN kiểu IP (iPAddress)

SAN kiểu iPAddress biểu diễn địa chỉ IP dưới dạng giá trị nhị phân theo cấu trúc X.509. Khi định danh tham chiếu là IP, bên xác minh phải so sánh địa chỉ IP với SAN kiểu iPAddress tương ứng.

Ví dụ:

| Địa chỉ mong đợi | iPAddress trong SAN | Kết quả |
|---|---|---|
| `192.0.2.25` | `192.0.2.25` | Khớp |
| `192.0.2.25` | `192.0.2.26` | Không khớp |
| `2001:db8::25` | `2001:0db8:0:0:0:0:0:25` | Khớp sau khi phân tích thành cùng địa chỉ IPv6 |
| `192.0.2.25` | dNSName `192.0.2.25` | Không thay thế được iPAddress |

Một chuỗi trông giống địa chỉ IP nhưng được ghi trong SAN kiểu DNS vẫn là tên DNS, không tự trở thành SAN kiểu IP. Tương tự, không nên so sánh chuỗi IPv6 theo cách văn bản đơn giản vì một địa chỉ có thể có nhiều cách biểu diễn hợp lệ. Cần phân tích thành giá trị địa chỉ và so sánh theo quy tắc của giao thức.

Nếu client kết nối bằng hostname nhưng mạng phân giải hostname thành IP, định danh tham chiếu vẫn thường là hostname. Nếu client chọn IP làm định danh đích, phải áp dụng quy tắc xác minh IP. Không được tự chuyển đổi qua lại chỉ vì hai giá trị có quan hệ phân giải DNS.

## 6. So khớp SAN kiểu URI và các định danh chuyên biệt

Một số hệ thống dùng URI để định danh dịch vụ, workload hoặc chủ thể. SAN kiểu uniformResourceIdentifier có thể chứa URI theo profile hoặc chính sách đã quy định.

Ví dụ:

```text
spiffe://example.org/workload/invoice-api
```

URI có thể gồm scheme, authority, host, port, path, query hoặc fragment. Không có một quy tắc chung rằng mọi giao thức phải so sánh URI theo cùng một cách. Giao thức hoặc profile cần chỉ rõ thành phần nào có ý nghĩa nhận diện và cách chuẩn hóa, so khớp.

Ví dụ, trong một hệ thống định danh workload, toàn bộ URI có thể là định danh duy nhất. Trong một giao thức khác, chỉ một phần được quy định mới được so khớp. Không nên tự ý bỏ path, thay đổi scheme, chuẩn hóa port hoặc coi hai URI khác nhau là tương đương nếu profile không cho phép.

Các loại SAN chuyên biệt khác cũng cần quy tắc riêng:

- **rfc822Name:** dùng khi xác minh địa chỉ email theo chính sách liên quan. Không được dùng quy tắc so khớp hostname DNS cho toàn bộ địa chỉ email.
- **otherName:** phải hiểu định dạng và quy tắc so khớp được profile định nghĩa.
- **directoryName:** cần so sánh theo quy tắc tên X.500 phù hợp, không chỉ so chuỗi hiển thị.
- **SRV-ID hoặc định danh dịch vụ khác:** nếu giao thức hỗ trợ, cần đối chiếu loại định danh và quy tắc cụ thể của giao thức đó.

Bên xác minh không được chọn một SAN bất kỳ chỉ vì giá trị của nó “trông giống” định danh mong đợi.

## 7. DNS, CNAME, SNI và Host header không thay thế việc xác minh SAN

Một số khái niệm trong quá trình kết nối dễ bị nhầm với định danh cần xác minh.

### DNS resolution

DNS phân giải tên thành địa chỉ mạng. Nếu `api.example.org` trỏ đến một địa chỉ IP hoặc CNAME khác, điều đó không tự thay đổi tên dịch vụ mà client yêu cầu. Bên xác minh thông thường phải kiểm tra hostname tham chiếu ban đầu theo quy tắc của giao thức, không tự chuyển sang tên đích phân giải được trừ khi giao thức hoặc chính sách đã quy định rõ.

### SNI

Server Name Indication (SNI) là thông tin client gửi trong quá trình thiết lập TLS để server chọn chứng chỉ hoặc cấu hình phù hợp với tên dịch vụ. SNI hỗ trợ chọn chứng chỉ; nó không phải bằng chứng rằng chứng chỉ được chọn thuộc về tên đó.

Client vẫn phải tự xác minh định danh mong đợi với SAN của chứng chỉ nhận được. Server gửi đúng chứng chỉ theo SNI không loại bỏ bước kiểm tra này.

### HTTP Host hoặc :authority

Trong HTTP, trường Host hoặc `:authority` tham gia định tuyến yêu cầu ở tầng ứng dụng. Nó không thay thế kiểm tra danh tính TLS đã được thực hiện cho kết nối. Nếu các giá trị định tuyến và định danh TLS không nhất quán, ứng dụng cần áp dụng chính sách rõ ràng và tránh coi header do client gửi là bằng chứng thay cho xác minh chứng chỉ.

### Port và địa chỉ mạng

Port là thông tin định tuyến dịch vụ, thường không nằm trong SAN dNSName. Việc hostname khớp SAN không tự chứng minh dịch vụ ở mọi port là cùng một ứng dụng hoặc có cùng quyền. Chính sách ứng dụng có thể cần xác minh thêm endpoint, giao thức và quyền truy cập.

## 8. SAN khớp không có nghĩa toàn bộ chứng chỉ hợp lệ

So khớp SAN chỉ là một điều kiện trong quy trình xác minh. Một chứng chỉ có thể chứa đúng hostname nhưng vẫn phải bị từ chối vì các lý do khác.

| Điều kiện | Câu hỏi |
|---|---|
| Chuỗi tin cậy | Có xây dựng được đường dẫn đến trust anchor được chấp nhận không? |
| Chữ ký | Chữ ký chứng chỉ có hợp lệ theo khóa issuer không? |
| Thời hạn | Chứng chỉ có hiệu lực tại thời điểm xác minh không? |
| Thu hồi | Chứng chỉ hoặc CA liên quan có bị thu hồi không? |
| Basic Constraints / Key Usage | CA và khóa có được phép thực hiện vai trò tương ứng không? |
| EKU / mục đích | Chứng chỉ có phù hợp mục đích giao thức không? |
| Name Constraints | SAN có nằm trong phạm vi tên CA được phép chứng nhận không? |
| Định danh tham chiếu | SAN có khớp đúng tên hoặc định danh mong đợi không? |
| Chính sách ứng dụng | Chủ thể có được phép truy cập dịch vụ hoặc tài nguyên không? |

Ví dụ, chứng chỉ có SAN `login.example.org` nhưng được ký bởi CA không được tin cậy thì không được chấp nhận. Chứng chỉ có đường dẫn tin cậy và còn hạn nhưng SAN chỉ chứa `admin.example.org` cũng không được chấp nhận khi client truy cập `login.example.org`.

Name Constraints và SAN có quan hệ nhưng vai trò khác nhau. SAN mô tả định danh được chứng nhận; Name Constraints giới hạn loại tên hoặc không gian tên mà CA được phép chứng nhận trong đường dẫn. Cả hai đều cần được kiểm tra theo chính sách.

## 9. CN fallback và chứng chỉ thiếu SAN phù hợp

Trong các hệ thống cũ, một số phần mềm có thể dùng Common Name (CN) trong Subject khi không tìm thấy SAN phù hợp. Cách làm này tạo ra sự không nhất quán giữa các bên xác minh và có thể khiến ứng dụng chấp nhận chứng chỉ không đúng định danh.

Với xác minh danh tính máy chủ TLS hiện đại, nên yêu cầu SAN phù hợp với loại định danh và không dùng CN như phương án dự phòng. RFC 9525 cập nhật hướng dẫn xác minh dịch vụ TLS và quy định không dùng CN-ID để xác minh máy chủ.

Khi chứng chỉ thiếu SAN cần thiết:

- Không tự suy ra SAN từ CN.
- Không dùng tên máy trong cấu hình server để thay thế bằng chứng.
- Không bỏ qua lỗi so khớp để “cho chạy tạm”.
- Yêu cầu cấp lại chứng chỉ với SAN phù hợp và được CA xác minh theo chính sách.
- Nếu phải hỗ trợ hệ thống cũ, ghi rõ ngoại lệ, phạm vi, thời hạn và biện pháp giảm thiểu; không biến ngoại lệ thành mặc định.

Đối với các giao thức không phải TLS hoặc profile định danh khác, cần áp dụng đặc tả tương ứng. Không áp dụng máy móc quy tắc hostname TLS cho mọi loại chứng chỉ.

## 10. Nhiều SAN và lựa chọn đúng loại định danh

Một chứng chỉ có thể chứa nhiều SAN cùng loại hoặc khác loại. Bên xác minh chỉ cần tìm một định danh phù hợp theo quy tắc giao thức, nhưng không được coi mọi giá trị trong chứng chỉ là có thể hoán đổi.

Ví dụ:

```text
Subject Alternative Name:
  DNS: api.example.org
  DNS: files.example.org
  DNS: *.internal.example.org
  IP: 192.0.2.25
  URI: spiffe://example.org/workload/api
```

Một client truy cập `api.example.org` có thể so khớp DNS-ID tương ứng. Một client truy cập bằng IP `192.0.2.25` cần kiểm tra IP-ID. Một client xác minh workload theo URI cần dùng quy tắc của profile URI đó.

Không được lấy SAN URI để chứng minh hostname DNS, hoặc lấy địa chỉ IP ghi dưới dạng dNSName để xác minh IP. Loại SAN và loại định danh tham chiếu phải tương thích.

Việc đưa nhiều SAN vào một chứng chỉ làm tăng số định danh mà cùng một khóa đại diện. Cần đánh giá:

- Tất cả tên có cùng chủ sở hữu và mục đích không?
- Chủ thể có quyền sử dụng từng tên không?
- Các tên có thuộc cùng phạm vi tin cậy không?
- Khi một tên thay đổi chủ sở hữu, có cần cấp lại chứng chỉ không?
- Nếu khóa bị lộ, phạm vi tên bị ảnh hưởng rộng đến đâu?

Không nên gộp nhiều tên không liên quan chỉ để giảm số chứng chỉ. Tách chứng chỉ theo chủ thể, môi trường hoặc mục đích có thể giảm phạm vi ảnh hưởng khi xảy ra sự cố.

## 11. Chuẩn hóa định danh và xử lý các trường hợp biên

Trước khi so khớp, cần áp dụng quy tắc chuẩn hóa do giao thức quy định. Những khác biệt văn bản nhỏ có thể là cùng một định danh trong một loại dữ liệu nhưng lại có ý nghĩa trong loại khác.

### DNS và IDN

Tên DNS không phân biệt chữ hoa/thường. Tên miền quốc tế hóa cần được xử lý theo quy tắc IDNA phù hợp, thường thông qua dạng A-label khi so sánh trong ngữ cảnh DNS. Không nên dùng chuyển đổi ký tự tùy tiện hoặc so sánh chuỗi Unicode mà bỏ qua chuẩn hóa IDN.

Dấu chấm cuối biểu diễn tên DNS tuyệt đối trong một số ngữ cảnh. Cách xử lý dấu chấm cuối phải thống nhất theo quy tắc của giao thức và thư viện xác minh được tin cậy. Không được tự loại bỏ hoặc thêm ký tự nếu điều đó làm thay đổi định danh theo đặc tả.

### IPv4 và IPv6

Địa chỉ IP cần được phân tích thành giá trị địa chỉ trước khi so sánh. Các cách viết IPv6 rút gọn hoặc đầy đủ có thể đại diện cùng một địa chỉ. Không so khớp theo chuỗi thô và không chuyển IP thành dNSName để tạo ra kết quả khớp giả.

### URI

URI cần được xử lý theo profile sử dụng. Scheme có thể phân biệt hoặc không phân biệt chữ hoa/thường theo quy tắc URI; host, port, path và các thành phần khác có quy tắc riêng. Không được chuẩn hóa toàn bộ URI bằng một quy tắc chung nếu giao thức chưa định nghĩa.

### Khoảng trắng và ký tự không hợp lệ

Định danh trong SAN phải được phân tích đúng kiểu ASN.1 và quy tắc profile. Không tự cắt khoảng trắng, bỏ ký tự, sửa lỗi chính tả hoặc thay ký tự gần giống để tạo kết quả khớp. Nếu giá trị không hợp lệ, cần từ chối hoặc xử lý theo chính sách.

## 12. Ví dụ quyết định xác minh

### Trường hợp A: Truy cập bằng hostname

- Đích được cấu hình: `payments.example.org`.
- Chứng chỉ có SAN dNSName: `payments.example.org`.
- Chuỗi chứng chỉ, thời hạn, mục đích và trạng thái thu hồi đều hợp lệ.

Kết quả: định danh DNS khớp; tiếp tục các bước xác minh và quyết định quyền.

### Trường hợp B: Truy cập bằng IP trực tiếp

- Đích được cấu hình: `192.0.2.45`.
- Chứng chỉ chỉ có SAN dNSName: `payments.example.org`.
- Không có SAN iPAddress tương ứng.

Kết quả: không khớp định danh IP. Việc tên DNS có thể phân giải ra IP đó không tự đáp ứng phép xác minh IP.

### Trường hợp C: Wildcard nhiều tầng

- Đích: `api.dev.example.org`.
- Chứng chỉ: `*.example.org`.

Kết quả: không khớp theo quy tắc wildcard một nhãn. Không được mở rộng wildcard để bao phủ `dev` và `api`.

### Trường hợp D: SNI đúng nhưng chứng chỉ sai tên

- Client gửi SNI: `portal.example.org`.
- Server trả chứng chỉ có SAN dNSName: `gateway.example.org`.

Kết quả: từ chối vì SAN không khớp định danh mong đợi. SNI chỉ giúp server chọn chứng chỉ.

### Trường hợp E: CN đúng nhưng SAN sai

- Subject CN: `portal.example.org`.
- SAN dNSName: `legacy.example.org`.
- Client truy cập `portal.example.org`.

Kết quả: từ chối theo xác minh máy chủ hiện đại. Không dùng CN để thay SAN không phù hợp.

### Trường hợp F: SAN đúng nhưng CA không được tin cậy

- SAN dNSName khớp hostname.
- Đường dẫn không kết thúc ở trust anchor được chấp nhận.

Kết quả: từ chối. So khớp định danh không sửa được lỗi tin cậy.

## 13. Ma trận kiểm thử đối chiếu SAN

Kiểm thử cần xác nhận cả trường hợp khớp và không khớp, đồng thời bảo đảm loại SAN được dùng đúng.

| Ca kiểm thử | Định danh tham chiếu | SAN trong chứng chỉ | Kết quả mong đợi |
|---|---|---|---|
| DNS khớp chính xác | `api.example.org` | dNSName `api.example.org` | Chấp nhận bước so khớp |
| DNS khác tên | `api.example.org` | dNSName `web.example.org` | Từ chối |
| DNS khác chữ hoa/thường | `API.EXAMPLE.ORG` | dNSName `api.example.org` | Khớp theo quy tắc DNS |
| Wildcard một nhãn | `api.example.org` | dNSName `*.example.org` | Khớp nếu profile cho phép |
| Wildcard nhiều nhãn | `a.b.example.org` | dNSName `*.example.org` | Từ chối |
| Wildcard một phần | `api.example.org` | dNSName `api*.example.org` | Từ chối theo quy tắc TLS hiện đại |
| IP chính xác | `192.0.2.45` | iPAddress `192.0.2.45` | Khớp |
| IP nằm dưới DNS SAN | `192.0.2.45` | dNSName `192.0.2.45` | Từ chối |
| IPv6 khác cách viết | Cùng địa chỉ IPv6 | iPAddress cùng giá trị nhị phân | Khớp sau phân tích địa chỉ |
| URI theo profile | URI workload đã đăng ký | URI SAN cùng định danh theo profile | Khớp nếu quy tắc profile cho phép |
| URI khác path | URI workload A | URI SAN workload B | Từ chối nếu path là thành phần định danh |
| Chỉ có CN | Hostname cần xác minh | Không có SAN phù hợp, CN trùng | Từ chối theo xác minh TLS hiện đại |
| SAN đúng nhưng chain sai | Hostname đúng | SAN khớp, CA không tin cậy | Từ chối toàn bộ chứng chỉ |
| SAN đúng nhưng hết hạn | Hostname đúng | SAN khớp, chứng chỉ hết hạn | Từ chối toàn bộ chứng chỉ |
| SAN đúng nhưng sai EKU | Hostname đúng | SAN khớp, mục đích không phù hợp | Từ chối cho mục đích đó |
| Nhiều SAN | Hostname nằm trong một SAN hợp lệ | Nhiều DNS SAN khác nhau | Chấp nhận bước so khớp nếu một định danh phù hợp và chính sách cho phép |

Nên kiểm thử trên các loại bên xác minh khác nhau, vì thư viện hoặc cấu hình có thể xử lý wildcard, IDN, IP và CN fallback không giống nhau. Kết quả cần ghi rõ định danh tham chiếu, loại SAN được so sánh, quy tắc áp dụng và lý do chấp nhận hoặc từ chối.

## 14. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng SAN do server gửi làm định danh mong đợi | Tự xác minh một giá trị do đối tượng cần xác minh kiểm soát | Xác định reference identity từ mục tiêu kết nối đáng tin cậy |
| Dùng CN khi SAN không khớp | Có thể chấp nhận chứng chỉ sai tên và tạo hành vi không nhất quán | Yêu cầu SAN phù hợp theo giao thức hiện đại |
| So IP với dNSName | Nhầm loại định danh và chấp nhận giá trị không đúng kiểu | So IP với SAN iPAddress |
| Wildcard khớp nhiều nhãn | Mở rộng phạm vi danh tính quá mức | Giới hạn wildcard theo quy tắc giao thức |
| Cho rằng SNI đã xác minh server | Server có thể trả chứng chỉ cho tên khác | Luôn xác minh SAN ở phía client |
| Dùng kết quả DNS thay hostname gốc | Có thể xác minh sai danh tính dịch vụ | Giữ reference identity theo mục tiêu ban đầu, trừ khi profile quy định khác |
| Chuẩn hóa URI tùy ý | Hai định danh khác nhau có thể bị coi là một | Dùng quy tắc URI của profile |
| Chỉ kiểm tra SAN mà bỏ qua chain | Chấp nhận chứng chỉ từ CA không tin cậy | Thực hiện đầy đủ path validation và kiểm tra mục đích |
| Gộp nhiều tên không liên quan vào một chứng chỉ | Một khóa bị lộ ảnh hưởng nhiều miền | Tách chứng chỉ theo chủ thể và phạm vi sử dụng |
| Tự sửa SAN sai định dạng | Che giấu lỗi dữ liệu và làm sai kết quả xác minh | Từ chối giá trị không hợp lệ và yêu cầu cấp lại |

## 15. Checklist khi thiết kế xác minh định danh

Trước khi chấp nhận chứng chỉ cho một kết nối hoặc thao tác, hãy xác nhận:

1. Định danh tham chiếu được xác định từ nguồn đáng tin cậy trước khi kiểm tra chứng chỉ.
2. Loại định danh tham chiếu phù hợp với giao thức.
3. Loại SAN được chọn đúng, ví dụ DNS với dNSName và IP với iPAddress.
4. Quy tắc so khớp, wildcard và chuẩn hóa được lấy từ đặc tả giao thức hoặc profile.
5. Không dùng CN làm fallback cho xác minh hostname TLS hiện đại.
6. DNS resolution, SNI, Host header và địa chỉ mạng không bị nhầm với bằng chứng xác minh SAN.
7. Nếu chứng chỉ có nhiều SAN, chỉ chấp nhận định danh phù hợp với ngữ cảnh và chính sách.
8. Name Constraints và Certificate Policies được kiểm tra trong quá trình xác thực đường dẫn.
9. Chuỗi tin cậy, chữ ký, thời hạn, trạng thái thu hồi và mục đích sử dụng đều hợp lệ.
10. Lỗi so khớp dẫn đến từ chối an toàn và có lý do đủ để điều tra.
11. Nhật ký ghi nhận loại định danh và kết quả mà không tiết lộ dữ liệu nhạy cảm.
12. Kiểm thử bao gồm DNS, wildcard, IP, URI, CN-only, nhiều SAN và chứng chỉ sai mục đích.

## Kết luận

Đối chiếu SAN là bước xác minh rằng chứng chỉ đại diện cho đúng định danh mà bên xác minh mong đợi. Bên xác minh phải xác định reference identity từ mục tiêu kết nối đáng tin cậy, chọn đúng loại SAN và áp dụng quy tắc của giao thức. DNS, IP, URI, email và các định danh chuyên biệt không thể được so khớp bằng một quy tắc chuỗi chung.

SAN khớp chỉ là một điều kiện trong xác minh chứng chỉ. Hệ thống vẫn phải kiểm tra trust anchor, đường dẫn, chữ ký, thời hạn, thu hồi, mục đích và chính sách. Khi tách rõ những bước này, tổ chức tránh được lỗi chấp nhận chứng chỉ sai tên và duy trì được ranh giới tin cậy nhất quán giữa các môi trường.
