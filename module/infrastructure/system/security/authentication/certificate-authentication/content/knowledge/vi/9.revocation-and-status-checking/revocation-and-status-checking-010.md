# Rủi ro khi tự động truy xuất URL AIA, CRL hoặc OCSP từ chứng chỉ chưa tin cậy

Chứng chỉ số có thể chứa các địa chỉ giúp bên xác minh tìm chứng chỉ CA trung gian hoặc kiểm tra trạng thái thu hồi. Những địa chỉ này thường xuất hiện trong Authority Information Access (AIA), CRL Distribution Points (CDP) hoặc thông tin OCSP. Tự động truy xuất chúng có thể giúp xây dựng đường dẫn chứng chỉ và cập nhật trạng thái, nhưng cũng tạo ra một ranh giới mạng quan trọng: **URL nằm trong chứng chỉ chưa tin cậy là dữ liệu đầu vào do bên ngoài kiểm soát**.

Nếu một hệ thống tự động gửi yêu cầu đến mọi URL mà chứng chỉ cung cấp, kẻ tấn công có thể lợi dụng hệ thống như một điểm truy cập mạng, làm lộ thông tin, tiêu tốn tài nguyên hoặc gây gián đoạn xác minh. Việc chứng chỉ chưa được tin cậy càng làm rủi ro đáng chú ý: hệ thống có thể phải đọc một số trường để xây dựng đường dẫn, nhưng không được coi URL hoặc nội dung tải về là đáng tin chỉ vì chúng xuất hiện trong chứng chỉ.

Bài học này phân tích các rủi ro và biện pháp giảm thiểu khi tự động truy xuất AIA, CRL và OCSP. Nội dung áp dụng chung cho mọi hệ thống xác thực bằng chứng chỉ, độc lập với ngôn ngữ lập trình, hệ điều hành và nền tảng triển khai.

Sau bài học, bạn có thể:

- Giải thích vì sao URL trong chứng chỉ chưa xác minh phải được xử lý như dữ liệu không đáng tin.
- Nhận diện SSRF, truy cập mạng nội bộ, DNS rebinding, lạm dụng chuyển hướng và cạn kiệt tài nguyên.
- Đánh giá rủi ro rò rỉ thông tin khi truy vấn OCSP hoặc tải CRL.
- Thiết kế chính sách egress, giới hạn truy xuất và kiểm tra phản hồi.
- Phân biệt việc tải dữ liệu với việc xác minh mật mã dữ liệu đó.
- Xác định cách xử lý khi dịch vụ trạng thái không khả dụng mà không âm thầm bỏ qua kiểm tra.

## 1. AIA, CDP và OCSP được dùng để làm gì?

Các phần mở rộng trong chứng chỉ có thể cung cấp thông tin về nơi lấy chứng chỉ issuer hoặc nơi kiểm tra trạng thái thu hồi.

| Cơ chế | Thông tin thường được tham chiếu | Mục đích |
|---|---|---|
| Authority Information Access (AIA) | URI của dịch vụ `caIssuers` hoặc OCSP responder | Tìm chứng chỉ CA cấp trên hoặc nơi hỏi trạng thái |
| CRL Distribution Points (CDP) | URI phân phối CRL | Tải danh sách chứng chỉ đã bị thu hồi |
| OCSP | URI responder, thường được công bố qua AIA | Hỏi trạng thái của một chứng chỉ cụ thể |

Ví dụ minh họa một chứng chỉ có thể chứa các địa chỉ dạng:

```text
Authority Information Access:
  caIssuers: http://pki.example.invalid/issuer.cer
  OCSP:      http://status.example.invalid/ocsp

CRL Distribution Points:
  URI:       http://pki.example.invalid/issuer.crl
```

Các URI chỉ cho biết nơi có thể thử lấy dữ liệu. Chúng không chứng minh máy chủ đích an toàn, dữ liệu nhận được hợp lệ hoặc CA được tham chiếu đáng tin cậy. Chứng chỉ có thể được tạo bởi bất kỳ bên nào trước khi bên xác minh biết nó có thuộc một chuỗi tin cậy hay không.

### Vì sao hệ thống truy xuất trước khi tin chứng chỉ?

Để xây dựng đường dẫn chứng chỉ, bên xác minh đôi khi cần tìm chứng chỉ CA trung gian mà nó chưa có sẵn. Để đánh giá trạng thái thu hồi, nó có thể cần tải CRL hoặc hỏi OCSP. Vì vậy, một số hoạt động mạng diễn ra trong giai đoạn chứng chỉ vẫn đang được kiểm tra.

Điều này không có nghĩa phải truy xuất mọi URI. Hệ thống cần chính sách riêng cho việc có truy xuất hay không, truy xuất đến đâu, trong điều kiện nào và bằng chứng nào phải được xác minh sau khi tải về.

## 2. URL trong chứng chỉ chưa tin cậy là đầu vào không đáng tin

Một chứng chỉ chưa được xác minh có thể do kẻ tấn công tự tạo. Kẻ tấn công có thể đưa vào AIA hoặc CDP một URI được thiết kế để khiến bên xác minh gửi yêu cầu đến địa chỉ mà kẻ tấn công chọn.

Ví dụ, một hệ thống nhận chứng chỉ do người dùng cung cấp và tự động tải CRL. Nếu không giới hạn đích mạng, hệ thống có thể gửi yêu cầu đến một địa chỉ nội bộ mà người dùng bên ngoài không thể truy cập trực tiếp. Khi đó, hệ thống vô tình trở thành một trung gian truy cập mạng.

Nguyên tắc cần nhớ:

- Có thể đọc và phân tích cú pháp URI để quyết định cách xử lý.
- Không được tin URI chỉ vì nó nằm trong một trường X.509 hợp lệ về cú pháp.
- Không được tin nội dung tải về chỉ vì máy chủ đã trả dữ liệu.
- Phải xác minh chữ ký, issuer, phạm vi, định danh, thời hạn và độ mới của CRL/OCSP hoặc chứng chỉ issuer trước khi sử dụng.
- Hoạt động truy xuất phải bị giới hạn bởi chính sách mạng độc lập với nội dung chứng chỉ.

## 3. SSRF và truy cập mạng nội bộ

Server-Side Request Forgery (SSRF) xảy ra khi một hệ thống bị lừa gửi yêu cầu mạng đến đích do đầu vào không đáng tin chỉ định. Tự động truy xuất URL trong chứng chỉ là một bề mặt SSRF nếu hệ thống không kiểm soát đích đến.

### Tài nguyên có thể bị nhắm đến

Một URL độc hại có thể hướng yêu cầu đến:

- Dịch vụ chỉ lắng nghe trên loopback của máy xác minh.
- Địa chỉ thuộc mạng riêng hoặc mạng quản trị.
- Dịch vụ metadata hoặc dịch vụ điều khiển hạ tầng chỉ nên truy cập từ một vùng đặc quyền.
- Cổng quản trị, dịch vụ giám sát hoặc giao diện nội bộ không được công bố ra Internet.
- Máy chủ khác trong cùng mạng có thể bị dò tìm thông qua khác biệt về thời gian, mã trạng thái hoặc kích thước phản hồi.

Ngay cả khi phản hồi không được trả trực tiếp cho người gửi chứng chỉ, kẻ tấn công vẫn có thể suy luận hệ thống đã truy cập được đích nào qua thời gian xử lý, lỗi xác minh hoặc hành vi khác. Do đó, SSRF vẫn có thể nguy hiểm trong các luồng xác minh chỉ trả về kết quả chấp nhận/từ chối.

### Kiểm soát đích truy xuất

- Dùng chính sách egress hoặc proxy truy xuất riêng, chỉ cho phép các đích và mạng cần thiết.
- Chặn loopback, link-local, multicast, địa chỉ dành riêng và mạng nội bộ không thuộc phạm vi được phép.
- Nếu PKI nội bộ cần truy xuất trong mạng riêng, chỉ cho phép các hostname hoặc vùng mạng đã được quản trị viên phê duyệt; không mở quyền truy cập tùy ý.
- Không cho phép URL tự chọn cổng tùy ý; giới hạn cổng theo chính sách của dịch vụ trạng thái.
- Không gửi thông tin xác thực, cookie, token hoặc header đặc quyền của tiến trình xác minh đến máy chủ được chỉ định trong chứng chỉ.
- Thực hiện truy xuất trong vùng mạng tách biệt, với quyền và khả năng truy cập tối thiểu.

Không nên chỉ dựa vào việc chặn một vài chuỗi hostname. Đích mạng cần được kiểm tra sau khi phân giải DNS và tại thời điểm thiết lập kết nối, vì tên có thể phân giải thành địa chỉ khác nhau ở những lần truy vấn khác nhau.

## 4. DNS rebinding, phân giải tên và chuyển hướng

Một hostname có thể phân giải thành địa chỉ công khai trong lần kiểm tra ban đầu nhưng trả về địa chỉ nội bộ ở lần kết nối sau. Đây là một dạng DNS rebinding. Nếu hệ thống chỉ kiểm tra chuỗi URL hoặc chỉ kiểm tra kết quả DNS một lần rồi phân giải lại khi kết nối, kiểm soát SSRF có thể bị vượt qua.

Biện pháp giảm thiểu:

- Phân giải tên bằng bộ phân giải được quản lý và kiểm tra tất cả địa chỉ trả về.
- Từ chối địa chỉ loopback, link-local, private, multicast, reserved hoặc vùng không được phép theo chính sách.
- Gắn kết quả phân giải đã được kiểm tra với kết nối thực tế; tránh phân giải lại không kiểm soát giữa bước kiểm tra và bước kết nối.
- Kiểm tra lại địa chỉ đích sau mọi thay đổi hoặc chuyển hướng.
- Ghi nhận hostname ban đầu và địa chỉ mạng thực tế đã kết nối để phục vụ kiểm toán.

### Chuyển hướng HTTP

Một URL công khai có thể trả về chuyển hướng đến một hostname hoặc địa chỉ khác. Nếu HTTP client tự động theo mọi chuyển hướng, kẻ tấn công có thể dùng máy chủ trung gian để dẫn yêu cầu đến mạng nội bộ.

Nên tắt chuyển hướng tự động hoặc đặt giới hạn rất chặt. Nếu chính sách cho phép chuyển hướng:

- Giới hạn số lần chuyển hướng.
- Kiểm tra lại scheme, hostname, cổng, DNS và địa chỉ đích ở mỗi bước.
- Không chuyển tiếp cookie, Authorization header hoặc thông tin xác thực từ yêu cầu trước.
- Từ chối chuyển từ giao thức an toàn sang giao thức hoặc đích không được phép.
- Không cho phép chuyển hướng đến URI scheme ngoài danh sách đã chấp nhận.

### Phân tích cú pháp URI an toàn

Trước khi truy xuất, cần kiểm tra cấu trúc URI theo một bộ phân tích cú pháp chuẩn và thống nhất. Chính sách nên xem xét:

- Chỉ cho phép scheme được phê duyệt, thường là HTTP/HTTPS và các cơ chế khác chỉ khi có nhu cầu PKI rõ ràng.
- Từ chối các scheme có thể truy cập tệp cục bộ hoặc giao thức không dự kiến.
- Từ chối thông tin user name/password nhúng trong URI.
- Giới hạn cổng, độ dài URI và thành phần hostname.
- Xử lý nhất quán tên quốc tế hóa, ký tự mã hóa, dấu chấm cuối và dạng địa chỉ IP.
- Không tự nối thêm đường dẫn hoặc tham số vào URI theo cách có thể thay đổi ý nghĩa đích.

## 5. Rò rỉ thông tin và quyền riêng tư

Truy vấn OCSP thường liên quan đến một chứng chỉ cụ thể. Tùy cách triển khai, responder có thể suy luận địa chỉ mạng của bên hỏi, thời điểm xác minh và chứng chỉ hoặc dịch vụ mà bên hỏi đang quan tâm. Điều này có thể tiết lộ hoạt động nội bộ hoặc mối quan hệ giữa các dịch vụ.

Việc tải CRL thường truy xuất một danh sách dùng chung hơn, nhưng vẫn có thể tiết lộ rằng một tổ chức hoặc hệ thống đang xác minh chứng chỉ thuộc một CA nhất định. AIA cũng có thể làm lộ CA hoặc cấu trúc PKI mà bên xác minh đang sử dụng.

### Cách giảm rò rỉ

- Dùng OCSP stapling hoặc cơ chế phân phối trạng thái phù hợp nếu giao thức và hệ thống hỗ trợ, để giảm việc mỗi bên xác minh phải trực tiếp hỏi responder.
- Dùng cache hoặc proxy trạng thái được quản lý khi phù hợp, tránh gửi truy vấn lặp lại từ nhiều hệ thống đầu cuối.
- Hạn chế dữ liệu định danh và thông tin nội bộ gửi trong truy vấn.
- Không đưa token, cookie hoặc thông tin xác thực của người dùng vào yêu cầu trạng thái.
- Đánh giá vị trí, chính sách lưu log và thời hạn lưu dữ liệu của bên vận hành responder.
- Với hệ thống nhạy cảm, đánh giá liệu bên ngoài có cần biết từng chứng chỉ cụ thể đang được kiểm tra hay không.

Cache và proxy giảm số truy vấn trực tiếp nhưng phải được bảo vệ và xác minh dữ liệu như mọi nguồn trạng thái khác. Không được tin kết quả chỉ vì nó đến từ proxy nội bộ.

## 6. Tấn công từ chối dịch vụ và tiêu tốn tài nguyên

Một chứng chỉ có thể chứa nhiều URI, URI rất dài hoặc các URI dẫn đến máy chủ phản hồi chậm. Nếu hệ thống truy xuất đồng bộ và không có giới hạn, một lượng nhỏ chứng chỉ độc hại có thể chiếm luồng xử lý, kết nối mạng, bộ nhớ hoặc dung lượng lưu trữ.

Các dạng lạm dụng gồm:

- Máy chủ đích không phản hồi, khiến mỗi lần xác minh chờ đến khi hết thời gian.
- Phản hồi rất lớn hoặc không có giới hạn, gây tiêu tốn bộ nhớ và dung lượng lưu trữ.
- Chuỗi chuyển hướng dài hoặc vòng lặp chuyển hướng.
- Nhiều URI khác nhau khiến hệ thống tạo số lượng kết nối lớn.
- Nội dung sai định dạng khiến bộ phân tích cú pháp tiêu tốn CPU hoặc gặp lỗi.
- Nhiều yêu cầu đồng thời tạo tải lên CA, responder hoặc hạ tầng mạng.
- Một URL được thiết kế để kích hoạt nhiều lần thử tải lại hoặc truy vấn lặp.

### Giới hạn tài nguyên

- Đặt timeout kết nối và timeout đọc riêng, có giá trị hữu hạn.
- Giới hạn kích thước phản hồi và tổng số byte tải về cho mỗi chứng chỉ hoặc phiên xác minh.
- Giới hạn số URI được xử lý và số lần truy xuất đồng thời.
- Giới hạn số lần chuyển hướng và số lần thử lại.
- Dùng hàng đợi có giới hạn, backoff và circuit breaker phù hợp để tránh khuếch đại sự cố.
- Giới hạn thời gian phân tích và kích thước cấu trúc dữ liệu sau khi giải mã.
- Dừng tải khi vượt giới hạn, không tiếp tục chỉ vì máy chủ vẫn gửi dữ liệu.

Các giới hạn phải áp dụng trước khi xử lý nội dung phức tạp. Việc chỉ giới hạn kích thước sau khi đã đọc toàn bộ phản hồi không ngăn được cạn kiệt bộ nhớ.

## 7. Xác minh nội dung tải về: tải được không có nghĩa là tin được

Sau khi truy xuất, dữ liệu AIA, CRL hoặc OCSP vẫn phải được xác minh độc lập. HTTP 200, kết nối TLS thành công hoặc nội dung có thể phân tích cú pháp không đủ để chứng minh dữ liệu đáng tin.

### Chứng chỉ issuer lấy qua AIA

Chứng chỉ CA trung gian được tải từ AIA cần được kiểm tra chữ ký bởi issuer phù hợp, giới hạn CA, thời hạn, Key Usage, Name Constraints và đường dẫn đến trust anchor. Không được thêm chứng chỉ vừa tải vào kho tin cậy chỉ vì nó được URL trong chứng chỉ chủ thể tham chiếu.

### CRL

CRL cần được kiểm tra:

- Chữ ký và thẩm quyền của issuer hoặc CRL signer được ủy quyền.
- Phạm vi CRL có bao phủ chứng chỉ đang xác minh không.
- `thisUpdate`, `nextUpdate`, số CRL và các thông tin liên quan có hợp lệ không.
- CRL cơ sở và delta CRL có được kết hợp đúng không, nếu sử dụng.
- Chứng chỉ cần kiểm tra có xuất hiện trong danh sách với số sê-ri và issuer phù hợp không.

### OCSP

Phản hồi OCSP cần được kiểm tra:

- Chữ ký phản hồi hợp lệ.
- Responder có thẩm quyền ký phản hồi cho CA/chứng chỉ liên quan.
- CertID trong phản hồi khớp chứng chỉ đang được hỏi.
- Trạng thái là `good`, `revoked` hay `unknown` và được diễn giải đúng.
- `thisUpdate`, `nextUpdate`, `producedAt` và thời điểm thu hồi phù hợp với chính sách.
- Nonce hoặc ràng buộc chống phát lại được kiểm tra nếu được dùng.

Không được chuyển trạng thái `unknown` thành `good`, hoặc coi phản hồi cũ là trạng thái hiện tại nếu chính sách yêu cầu dữ liệu mới.

## 8. Rủi ro xác minh đệ quy và phụ thuộc vòng

Một số điểm truy xuất AIA hoặc OCSP có thể sử dụng HTTPS và bản thân máy chủ cung cấp dữ liệu cũng trình chứng chỉ. Nếu trình xác minh cần kiểm tra chứng chỉ của responder bằng cách lại truy vấn OCSP, quá trình có thể tạo vòng phụ thuộc hoặc đệ quy không giới hạn.

Ví dụ về vòng phụ thuộc:

```text
Xác minh chứng chỉ dịch vụ
        |
        v
Truy vấn OCSP responder qua HTTPS
        |
        v
Xác minh chứng chỉ HTTPS của responder
        |
        v
Truy vấn OCSP cho chính chứng chỉ responder
        |
        +----> có thể lặp lại hoặc tạo vòng phụ thuộc
```

Biện pháp thiết kế:

- Dùng chính sách tin cậy và xác minh riêng cho điểm cuối trạng thái, không tái sử dụng vô hạn cùng một quy trình kiểm tra.
- Xác định rõ trust anchor và điều kiện xác minh chứng chỉ của responder.
- Có giới hạn độ sâu xây dựng đường dẫn và phát hiện vòng lặp.
- Không truy vấn lại trạng thái cho cùng một đối tượng vô hạn trong quá trình xác minh chính nó.
- Ưu tiên cấu hình endpoint trạng thái ổn định, được quản trị thay vì phụ thuộc vào chuỗi URL không kiểm soát.
- Ghi nhận lỗi vòng phụ thuộc và trả kết quả theo chính sách đã công bố.

Không nên bỏ qua xác minh chứng chỉ responder chỉ để tránh vòng lặp. Cần thiết kế ranh giới tin cậy và quy trình kiểm tra rõ ràng.

## 9. Cache trạng thái và nguy cơ dữ liệu sai

Cache CRL/OCSP có thể cải thiện hiệu năng và giảm rò rỉ truy vấn, nhưng cache sai hoặc bị đầu độc có thể khiến nhiều phiên xác minh sử dụng trạng thái không đúng.

### Quy tắc cache an toàn

- Chỉ cache dữ liệu sau khi chữ ký, issuer/responder, phạm vi và định danh đã được xác minh.
- Gắn cache với issuer, số sê-ri hoặc CertID chính xác; tránh dùng khóa cache mơ hồ chỉ dựa vào hostname.
- Tôn trọng `thisUpdate` và `nextUpdate`; không kéo dài hiệu lực cache quá chính sách.
- Xử lý CRL cơ sở, delta CRL và số CRL theo đúng quy tắc để tránh dùng phiên bản cũ.
- Không cho dữ liệu `unknown` hoặc lỗi truy vấn ghi đè trạng thái đã xác minh theo cách làm sai ý nghĩa.
- Có cơ chế làm mới và loại bỏ dữ liệu khi CA/responder thay đổi hoặc khi phát hiện sự cố.
- Bảo vệ tính toàn vẹn của cache và quyền ghi dữ liệu.

Một phản hồi hợp lệ tại thời điểm trước không đảm bảo vẫn đủ mới ở thời điểm hiện tại. Cache cần lưu cả thời gian dữ liệu được tạo và thời gian hết hạn sử dụng theo chính sách.

## 10. Chính sách mạng và kiến trúc truy xuất an toàn

Một thiết kế tốt tách bộ phận xác minh chứng chỉ khỏi khả năng truy cập mạng tùy ý. Có thể dùng một dịch vụ truy xuất trạng thái chuyên biệt hoặc một vùng egress được quản trị để thực hiện các yêu cầu đã được kiểm soát.

```text
Chứng chỉ chưa tin cậy
        |
        v
Phân tích URI và áp dụng allowlist
        |
        v
Kiểm tra DNS, IP, scheme và cổng
        |
        v
Trình truy xuất bị giới hạn egress
        |
        v
Giới hạn timeout, kích thước và chuyển hướng
        |
        v
Xác minh chữ ký, issuer, phạm vi và độ mới
        |
        v
Cache kết quả đã xác minh / trả trạng thái
```

Các thành phần nên có trách nhiệm rõ:

- **Bộ phân tích chứng chỉ:** trích URI và thuộc tính cần thiết nhưng không tự quyết định tin URI.
- **Bộ chính sách truy xuất:** xác định scheme, hostname, cổng và vùng mạng được phép.
- **Bộ truy xuất:** thực hiện yêu cầu với timeout, giới hạn byte, chuyển hướng và quyền mạng tối thiểu.
- **Bộ xác minh phản hồi:** kiểm tra chữ ký, thẩm quyền, phạm vi và độ mới của dữ liệu.
- **Cache:** chỉ lưu kết quả đã xác minh, theo khóa và thời hạn chính xác.
- **Bộ ghi nhận:** lưu đích đã truy cập, kết quả và lý do ở mức cần thiết, tránh ghi dữ liệu nhạy cảm không cần thiết.

## 11. Chính sách khi truy xuất thất bại

Truy xuất có thể thất bại do timeout, DNS lỗi, endpoint không khả dụng, phản hồi sai định dạng hoặc chính sách mạng từ chối. Hệ thống cần phân biệt lỗi truy xuất với kết quả trạng thái của chứng chỉ.

| Tình huống | Ý nghĩa | Cách xử lý cần có |
|---|---|---|
| OCSP trả `revoked` hợp lệ | Có thông tin chứng chỉ bị thu hồi | Từ chối theo chính sách và ghi nhận trạng thái |
| OCSP trả `good` hợp lệ, còn mới | Responder không báo thu hồi trong phạm vi phản hồi | Tiếp tục các kiểm tra chứng chỉ khác |
| OCSP trả `unknown` | Responder không xác định được trạng thái | Không diễn giải thành `good`; dùng chính sách dự phòng |
| CRL/OCSP hết hạn hoặc quá cũ | Không đủ dữ liệu mới để xác minh | Làm mới hoặc áp dụng chính sách khi không thể kiểm tra |
| Timeout hoặc lỗi DNS | Không lấy được dữ liệu trạng thái | Xử lý theo chính sách fail-closed/soft-fail đã duyệt |
| URL bị chính sách egress chặn | Đích truy xuất không được phép | Không tìm cách bỏ qua kiểm soát; ghi nhận lý do |
| Phản hồi sai chữ ký hoặc sai issuer | Dữ liệu không đáng tin | Từ chối phản hồi và điều tra nguồn |

### Fail closed và soft fail

Với tài nguyên nhạy cảm, fail closed thường giảm nguy cơ chấp nhận chứng chỉ đã bị thu hồi khi không thể kiểm tra trạng thái. Tuy nhiên, nó có thể làm gián đoạn dịch vụ khi responder hoặc mạng gặp sự cố. Soft fail có thể tăng tính sẵn sàng nhưng tạo cửa sổ rủi ro nếu chứng chỉ đã bị thu hồi.

Chính sách phải xác định trước trường hợp nào được phép soft fail, trong thời gian bao lâu, với loại chứng chỉ nào và có biện pháp bù đắp gì. Không được soft fail khi phản hồi có chữ ký sai, issuer không hợp lệ hoặc dữ liệu rõ ràng bị giả mạo. Lỗi an toàn không được biến thành trạng thái “không biết nhưng vẫn tin”.

## 12. Giám sát và kiểm toán hoạt động truy xuất

Để phát hiện việc lạm dụng URL, cần theo dõi hoạt động truy xuất AIA/CRL/OCSP mà không ghi quá nhiều dữ liệu nhạy cảm.

Các thông tin có thể ghi nhận:

- Loại truy xuất: AIA issuer, CRL hay OCSP.
- Hostname và địa chỉ mạng đích sau khi áp dụng chính sách, theo mức chi tiết phù hợp.
- Kết quả kiểm tra scheme, DNS, cổng, redirect và egress.
- Thời gian kết nối, thời gian phản hồi, kích thước dữ liệu và số lần thử.
- Kết quả xác minh chữ ký, issuer/responder, phạm vi và độ mới.
- Lý do từ chối, timeout, giới hạn bị vượt hoặc lỗi phân tích.
- Cache hit/miss và thời gian dữ liệu được sử dụng.

Không nên ghi URL có chứa token, thông tin xác thực hoặc tham số nhạy cảm nguyên vẹn nếu không cần thiết. Cần có quyền truy cập nhật ký, thời hạn lưu giữ và bảo vệ tính toàn vẹn phù hợp.

Các dấu hiệu cần cảnh báo:

- Nhiều yêu cầu hướng đến địa chỉ private, loopback hoặc vùng không được phép.
- Một chứng chỉ chứa quá nhiều URI hoặc URI có hostname/cổng bất thường.
- Tỷ lệ timeout, chuyển hướng hoặc phản hồi quá lớn tăng đột biến.
- Một tiến trình xác minh truy xuất tới nhiều mạng không liên quan.
- Nhiều lần truy vấn cùng một chứng chỉ hoặc responder trong thời gian ngắn.
- Phản hồi OCSP/CRL có chữ ký sai, issuer sai hoặc thời gian không hợp lý.

## 13. Checklist triển khai truy xuất AIA/CRL/OCSP an toàn

### Trước khi truy xuất

- [ ] Xem URL trong chứng chỉ chưa tin cậy là đầu vào không đáng tin.
- [ ] Chỉ cho phép URI scheme và loại endpoint đã được phê duyệt.
- [ ] Kiểm tra hostname, cổng và kết quả phân giải DNS.
- [ ] Chặn loopback, link-local, private/internal và vùng mạng không được phép.
- [ ] Có chính sách rõ cho PKI nội bộ nếu cần truy cập endpoint trong mạng riêng.
- [ ] Không gửi cookie, token hoặc thông tin xác thực đặc quyền.

### Trong khi truy xuất

- [ ] Có timeout kết nối và đọc hữu hạn.
- [ ] Giới hạn số URI, số redirect, số lần thử lại và số kết nối đồng thời.
- [ ] Giới hạn kích thước phản hồi trước khi tải toàn bộ dữ liệu.
- [ ] Kiểm tra lại đích mạng sau DNS và mọi redirect.
- [ ] Không cho phép truy xuất tệp cục bộ hoặc scheme không được phê duyệt.
- [ ] Chạy trong vùng egress riêng với quyền mạng tối thiểu.

### Sau khi truy xuất

- [ ] Xác minh chữ ký và thẩm quyền của chứng chỉ issuer, CRL hoặc OCSP response.
- [ ] Kiểm tra phạm vi, CertID, issuer và số sê-ri phù hợp.
- [ ] Kiểm tra `thisUpdate`, `nextUpdate`, `producedAt` và độ mới.
- [ ] Chỉ cache dữ liệu đã xác minh và theo đúng thời hạn.
- [ ] Phân biệt `good`, `revoked`, `unknown` và lỗi truy xuất.
- [ ] Có chính sách fail-closed/soft-fail rõ ràng.
- [ ] Ghi nhật ký đủ để điều tra mà không làm lộ bí mật.

## 14. Tình huống tự đánh giá

**Tình huống 1: Một chứng chỉ chưa tin cậy chứa CDP trỏ đến địa chỉ mạng quản trị nội bộ.** Có nên để bộ xác minh tự động tải CRL từ địa chỉ đó không?

Không. URL là đầu vào không đáng tin và có thể tạo SSRF. Bộ truy xuất phải áp dụng chính sách egress; chỉ cho phép endpoint nội bộ nếu đã được quản trị viên phê duyệt rõ ràng và bị giới hạn theo hostname/vùng mạng cần thiết.

**Tình huống 2: Hostname trong AIA ban đầu phân giải thành IP công khai nhưng khi kết nối lại phân giải thành địa chỉ private.** Chỉ kiểm tra DNS ở bước đầu có đủ không?

Không. Cần gắn kết quả phân giải đã kiểm tra với kết nối hoặc kiểm tra lại ngay tại thời điểm kết nối, đồng thời xử lý mọi redirect theo cùng chính sách để giảm nguy cơ DNS rebinding.

**Tình huống 3: Một URL OCSP trả về phản hồi `good` qua HTTPS.** Có thể tin trạng thái chỉ vì TLS kết nối thành công không?

Không. Phải xác minh chữ ký phản hồi, thẩm quyền responder, CertID, trạng thái và thời gian. TLS bảo vệ kênh đến endpoint nhưng không thay thế xác minh nội dung OCSP.

**Tình huống 4: Một OCSP responder không phản hồi và hệ thống đang xác minh chứng chỉ cho tài nguyên nhạy cảm.** Có nên tự động bỏ qua kiểm tra trạng thái?

Không. Phải áp dụng chính sách đã duyệt, thường là fail closed với tài nguyên nhạy cảm. Nếu có ngoại lệ soft fail, ngoại lệ phải giới hạn thời gian, phạm vi và có biện pháp bù đắp.

**Tình huống 5: Một chứng chỉ chứa hàng trăm URI AIA/CDP và một số endpoint phản hồi rất chậm.** Rủi ro chính là gì?

Đây có thể là hành vi tiêu tốn tài nguyên hoặc từ chối dịch vụ. Cần giới hạn số URI, số truy xuất đồng thời, timeout, số redirect, số lần thử và kích thước phản hồi.

## 15. Kết luận

Tự động truy xuất AIA, CRL hoặc OCSP từ chứng chỉ chưa tin cậy có thể hỗ trợ xây dựng đường dẫn và kiểm tra trạng thái, nhưng URL trong chứng chỉ phải luôn được coi là đầu vào không đáng tin. Nếu không giới hạn đích và tài nguyên, hoạt động này có thể tạo SSRF, truy cập mạng nội bộ, rò rỉ thông tin, DNS rebinding, lạm dụng chuyển hướng hoặc từ chối dịch vụ.

Thiết kế an toàn cần tách chính sách truy xuất khỏi nội dung chứng chỉ, kiểm soát egress, xác minh DNS và redirect, giới hạn timeout/kích thước/số lần thử, bảo vệ quyền riêng tư và xác minh mật mã mọi phản hồi trước khi sử dụng hoặc cache. Khi truy xuất thất bại, hệ thống phải áp dụng chính sách trạng thái đã công bố thay vì âm thầm bỏ qua kiểm tra. Tải được dữ liệu chỉ là bước thu thập; niềm tin chỉ được thiết lập sau khi nội dung và ngữ cảnh đã được xác minh.
