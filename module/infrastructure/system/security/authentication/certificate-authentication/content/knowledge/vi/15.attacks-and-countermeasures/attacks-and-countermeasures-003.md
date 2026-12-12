# Giả mạo chuỗi và khai thác lỗi xác minh chứng chỉ

Xác thực bằng chứng chỉ số dựa trên một chuỗi bằng chứng: chứng chỉ chủ thể được CA cấp, các CA trung gian liên kết đến một trust anchor mà bên xác minh đã chấp nhận, và chủ thể chứng minh được quyền sử dụng khóa riêng tương ứng. Kẻ tấn công có thể tìm cách làm cho hệ thống xây dựng sai chuỗi, tin nhầm CA, bỏ qua giới hạn chứng chỉ hoặc kiểm tra thiếu định danh và trạng thái. Trong nhiều trường hợp, vấn đề không phải là phá vỡ thuật toán chữ ký mà là **lợi dụng cấu hình hoặc logic xác minh không đầy đủ**.

Bài học này phân tích các kiểu giả mạo chuỗi và lỗi xác minh thường gặp, cùng biện pháp phòng vệ ở cấp chính sách, vận hành và kiểm thử. Nội dung thuộc phạm vi an toàn thông tin chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

Sau bài học, bạn có thể:

- Giải thích cách xây dựng và xác minh đường dẫn chứng chỉ.
- Phân biệt trust anchor, CA trung gian và chứng chỉ đầu cuối.
- Nhận diện các lỗi liên quan đến Basic Constraints, Key Usage, Name Constraints và đường dẫn thay thế.
- Phân tích các trường hợp bỏ qua xác minh tên, mục đích, thuật toán hoặc trạng thái thu hồi.
- Thiết kế chính sách tin cậy và kiểm thử nhằm phát hiện việc giả mạo chuỗi.
- Xử lý lỗi xác minh theo hướng an toàn và có thể kiểm toán.

## 1. Chuỗi chứng chỉ và ranh giới tin cậy

Một chứng chỉ đầu cuối thường được ký bởi CA trung gian. CA trung gian có thể được ký bởi một CA cấp cao hơn, cho đến khi đường dẫn kết thúc ở trust anchor mà bên relying party đã cấu hình hoặc chấp nhận qua quy trình quản trị đáng tin cậy.

```text
        Trust anchor được cấu hình
                    |
               CA trung gian
                    |
             Chứng chỉ chủ thể
                    |
           Bên relying party
       xác minh toàn bộ đường dẫn
```

Một đường dẫn hợp lệ không chỉ là tập hợp chứng chỉ có tên issuer và subject trùng nhau. Bên xác minh phải kiểm tra chữ ký từng bước, vai trò CA, giới hạn đường dẫn, mục đích, thuật toán, thời hạn và các ràng buộc liên quan.

### Trust anchor không tự đáng tin vì tự ký

Chứng chỉ CA gốc thường tự ký, nhưng chữ ký tự ký không tự tạo ra niềm tin. Trust anchor được chấp nhận vì bên relying party đã nhận và cấu hình khóa hoặc chứng chỉ gốc qua một quy trình đáng tin cậy. Nếu kẻ tấn công có thể thêm CA của mình vào trust store, đường dẫn do CA đó phát hành có thể được chấp nhận dù không liên quan đến tổ chức dự kiến.

### CA trung gian không mặc nhiên là trust anchor

Một chứng chỉ trung gian có thể có chữ ký hợp lệ từ CA cấp trên. Điều đó không có nghĩa bên relying party được phép coi nó như một trust anchor độc lập. Nếu hệ thống cho phép kết thúc đường dẫn tại một chứng chỉ trung gian không được phê duyệt, một giới hạn từ CA cấp cao hơn có thể bị bỏ qua.

## 2. Giả mạo chuỗi là gì?

“Giả mạo chuỗi” thường mô tả việc khiến bộ xác minh chấp nhận một đường dẫn không được chính sách cho phép. Kẻ tấn công có thể khai thác cách hệ thống tìm issuer, cách chọn trust anchor, cách xử lý CA trung gian hoặc cách áp dụng giới hạn chứng chỉ.

Cần phân biệt hai tình huống:

- **Giả mạo chữ ký mật mã:** kẻ tấn công tạo chữ ký trông hợp lệ mà không có khóa riêng hợp pháp. Đây là dạng tấn công vào thuật toán hoặc khóa và thường khó hơn nhiều.
- **Lạm dụng logic xác minh:** chữ ký có thể hợp lệ trong một đường dẫn nào đó, nhưng hệ thống xây dựng hoặc chấp nhận đường dẫn sai, tin nhầm CA hoặc bỏ qua một điều kiện bắt buộc.

Nhiều sự cố thực tế thuộc nhóm thứ hai. Chữ ký CA vẫn đúng về mặt toán học, nhưng chứng chỉ được chấp nhận sai ngữ cảnh hoặc vượt quá phạm vi mà CA được phép cấp.

## 3. Các bước xác minh đường dẫn cần được thực hiện

Quy trình xác minh đường dẫn thường phải xem xét:

1. Chứng chỉ đầu cuối và khóa công khai mà nó chứa.
2. Chữ ký của issuer trên chứng chỉ đầu cuối.
3. Chứng chỉ CA trung gian và quyền phát hành của từng CA.
4. Basic Constraints và Key Usage của CA.
5. Path length và Name Constraints nếu có.
6. Thời hạn hiệu lực của mọi chứng chỉ trong đường dẫn.
7. Thuật toán chữ ký và tham số khóa theo chính sách.
8. Chính sách chứng chỉ và phần mở rộng critical.
9. Trust anchor được chấp nhận cho mục đích đang xác minh.
10. Trạng thái thu hồi theo chính sách.

Sau khi xây dựng đường dẫn, bên relying party vẫn phải kiểm tra định danh và mục đích của chứng chỉ đầu cuối. Một chuỗi CA hợp lệ không chứng minh chứng chỉ đại diện đúng máy chủ, người dùng hoặc dịch vụ mà ứng dụng mong đợi.

## 4. Lạm dụng việc tìm issuer và đường dẫn thay thế

### Chỉ so khớp tên issuer và subject

Tên issuer trong chứng chỉ con thường được dùng để tìm chứng chỉ CA có Subject tương ứng. Tuy nhiên, hai chứng chỉ có thể có Subject giống nhau nhưng khóa công khai khác nhau. Tên giống nhau chỉ là tín hiệu tìm kiếm, không phải bằng chứng chữ ký hợp lệ.

Biện pháp phòng vệ:

- Xác minh chữ ký bằng khóa công khai của issuer thực tế.
- Dùng Authority Key Identifier (AKI) và Subject Key Identifier (SKI) như thông tin hỗ trợ tìm đường dẫn, không thay cho kiểm tra chữ ký.
- Kiểm tra issuer, trust anchor và chính sách phát hành trong toàn bộ đường dẫn.
- Không chọn chứng chỉ issuer chỉ vì tên hiển thị giống nhau.

### Đường dẫn thay thế và chứng chỉ cross-signed

Một CA có thể có nhiều chứng chỉ, ví dụ một chứng chỉ tự ký và một chứng chỉ được CA khác ký (cross-sign). Bộ xác minh có thể tìm thấy nhiều đường dẫn hợp lệ về mặt chữ ký. Các đường dẫn này không nhất thiết có cùng trust anchor, giới hạn hoặc chính sách.

Hệ thống cần xác định rõ trust anchor nào được phép cho mục đích hiện tại. Không nên chấp nhận đường dẫn đầu tiên tìm được nếu đường dẫn đó kết thúc ở miền tin cậy ngoài dự kiến hoặc bỏ qua ràng buộc cần thiết. Cũng cần kiểm tra các chứng chỉ đã hết hạn, bị thu hồi hoặc không còn được phép sử dụng trong đường dẫn thay thế.

### Tải issuer qua AIA

Chứng chỉ có thể chứa URI AIA để tải CA trung gian. Chứng chỉ tải về là dữ liệu không đáng tin cho đến khi chữ ký, vai trò CA và đường dẫn của nó được xác minh. Không được tự động thêm chứng chỉ AIA vào trust store hoặc coi nó là trust anchor chỉ vì URL được chứng chỉ tham chiếu.

Việc truy xuất AIA cũng cần giới hạn mạng và tài nguyên để tránh SSRF, chuyển hướng độc hại, DNS rebinding hoặc từ chối dịch vụ. Tham khảo chính sách truy xuất an toàn của hệ thống khi cho phép tải chứng chỉ issuer.

## 5. Lỗi Basic Constraints và Key Usage của CA

Basic Constraints cho biết chứng chỉ có đại diện cho CA hay không. Key Usage có thể giới hạn việc khóa được dùng để ký chứng chỉ hoặc CRL. Nếu bên xác minh bỏ qua các giới hạn này, một chứng chỉ đầu cuối hoặc một CA không được phép có thể bị dùng sai vai trò.

Các kiểm tra cần có:

- CA trung gian phải được đánh dấu là CA theo quy tắc áp dụng.
- Nếu chứng chỉ được dùng để ký chứng chỉ khác, Key Usage phải cho phép `keyCertSign`.
- Nếu CA ký CRL, cần kiểm tra quyền `cRLSign` theo chính sách.
- Path length constraint phải được tuân thủ.
- Chứng chỉ đầu cuối không được tự nhận vai trò CA chỉ vì CSR đề nghị `CA=TRUE` hoặc `keyCertSign`.
- Chứng chỉ CA không được sử dụng ngoài phạm vi và mục đích được cấp.

Không được suy ra quyền CA chỉ từ việc chữ ký của chứng chỉ hợp lệ hoặc khóa hỗ trợ chữ ký số. Vai trò CA cần được xác nhận bằng các thuộc tính và chính sách thích hợp trong toàn bộ đường dẫn.

## 6. Bỏ qua Name Constraints và giới hạn namespace

Name Constraints có thể giới hạn namespace mà một CA trung gian được phép cấp chứng chỉ. Ví dụ, một CA được phép cấp chứng chỉ cho các tên trong một miền nhất định nhưng không được cấp cho namespace khác.

Nếu bộ xác minh bỏ qua Name Constraints hoặc xử lý không nhất quán các loại tên, chứng chỉ do CA trung gian phát hành có thể được chấp nhận ngoài phạm vi được ủy quyền.

Biện pháp phòng vệ:

- Xác minh Name Constraints trên từng đường dẫn có áp dụng.
- Kiểm tra các loại tên được hỗ trợ và xử lý phần mở rộng critical theo chuẩn.
- Không bỏ qua giới hạn chỉ vì ứng dụng không sử dụng một trường tên cụ thể.
- Kiểm thử DNS SAN, IP SAN, URI SAN và các loại tên khác mà profile cho phép.
- Giới hạn CA trung gian theo namespace và mục đích cần thiết.

Name Constraints không thay thế việc xác minh quyền kiểm soát tên khi cấp chứng chỉ. Nó là một lớp giới hạn bổ sung ở phía CA và relying party.

## 7. Lỗi xác minh tên máy chủ và định danh

Một chuỗi chứng chỉ có thể hoàn toàn hợp lệ nhưng chứng chỉ đầu cuối không đại diện cho máy chủ mà máy khách đang kết nối. Nếu ứng dụng bỏ qua xác minh tên, kẻ tấn công có thể trình một chứng chỉ hợp lệ cho tên khác.

Các lỗi thường gặp:

- Không so sánh hostname đích với DNS SAN.
- Chỉ kiểm tra rằng chứng chỉ có một SAN bất kỳ.
- Dùng Common Name (CN) làm phương án thay thế không phù hợp khi chính sách yêu cầu SAN.
- So khớp một phần chuỗi, chẳng hạn chỉ kiểm tra tiền tố hoặc hậu tố.
- Diễn giải wildcard quá rộng.
- So sánh địa chỉ IP với DNS SAN thay vì IP SAN tương ứng.
- Chuẩn hóa tên miền, IDN hoặc dấu chấm cuối không nhất quán.
- Nhầm lẫn giữa SNI gửi trong phiên và việc xác minh danh tính chứng chỉ.

### Biện pháp phòng vệ

- Xác minh đúng định danh mà ứng dụng dự định kết nối.
- Dùng DNS SAN cho tên DNS và IP SAN cho địa chỉ IP theo quy tắc áp dụng.
- So khớp chính xác sau chuẩn hóa phù hợp với chuẩn tên.
- Giới hạn wildcard theo quy tắc chứng chỉ và chính sách; không tự mở rộng phạm vi.
- Không dùng CN fallback để bỏ qua SAN sai hoặc thiếu khi profile yêu cầu SAN.
- Không coi SNI hoặc tên do peer tự khai là bằng chứng thay thế kiểm tra chứng chỉ.

## 8. Lạm dụng EKU, Key Usage và Certificate Policies

Một chứng chỉ có thể được cấp cho mục đích ký mã, xác thực máy khách, xác thực máy chủ hoặc vai trò khác. Nếu relying party chỉ kiểm tra chuỗi CA mà không kiểm tra mục đích, chứng chỉ hợp lệ trong một ngữ cảnh có thể bị sử dụng trong ngữ cảnh khác.

Ví dụ:

- Chứng chỉ chỉ có `clientAuth` bị dùng để xác thực máy chủ.
- Chứng chỉ ký mã bị chấp nhận trong một kết nối yêu cầu xác thực máy chủ.
- Chứng chỉ CA thiếu quyền ký chứng chỉ nhưng được sử dụng như CA.
- EKU quá rộng được cấp để tiện tương thích, khiến chứng chỉ được chấp nhận ở nhiều nơi hơn dự kiến.
- Certificate Policies bị hiểu sai hoặc được coi là bằng chứng bảo đảm cao hơn nội dung chính sách thực tế.

Biện pháp phòng vệ:

- Xác định mục đích trước khi xác minh chứng chỉ.
- Kiểm tra EKU và Key Usage theo giao thức, loại khóa và profile.
- Xác minh Basic Constraints, Name Constraints và Certificate Policies khi áp dụng.
- Không tự suy diễn mục đích từ tên Subject hoặc tên CA.
- Từ chối nếu phần mở rộng critical không được hiểu hoặc xử lý đúng.

## 9. Thuật toán yếu và lỗi kiểm tra chữ ký

Một hệ thống có thể xây dựng đúng đường dẫn nhưng vẫn chấp nhận chứng chỉ dùng thuật toán hoặc tham số không còn an toàn. Ngoài ra, lỗi triển khai trong việc xác minh chữ ký có thể làm cho chứng chỉ sai được chấp nhận.

Các nhóm rủi ro:

- Thuật toán chữ ký hoặc hàm băm đã bị loại khỏi chính sách.
- Khóa công khai có kích thước hoặc tham số yếu.
- Thuật toán chữ ký không khớp với cấu trúc hoặc tham số thực tế.
- Hệ thống kiểm tra một trường thuật toán nhưng bỏ qua trường liên quan khác.
- Bộ phân tích chứng chỉ diễn giải cùng dữ liệu theo cách khác nhau ở các thành phần.
- Ngoại lệ tương thích cũ không có ngày hết hạn hoặc phạm vi giới hạn.

Biện pháp phòng vệ:

- Kiểm tra cả thuật toán chữ ký của từng chứng chỉ và thuật toán khóa công khai của chủ thể.
- Áp dụng danh sách thuật toán và tham số được phép có phiên bản, chủ sở hữu và ngày hiệu lực.
- Dùng thư viện xác minh được duy trì và tuân thủ chuẩn.
- Không tự viết lại phép xác minh chữ ký hoặc bỏ qua lỗi do thư viện trả về.
- Có kế hoạch thay thế chứng chỉ cũ và đóng ngoại lệ thuật toán.

## 10. Bỏ qua kiểm tra thời hạn và trạng thái thu hồi

Một chuỗi tin cậy không đủ nếu chứng chỉ đã hết hạn, chưa đến thời điểm hiệu lực hoặc đã bị thu hồi. Một số hệ thống mắc lỗi khi chỉ kiểm tra trạng thái CA hoặc chứng chỉ đầu cuối mà bỏ qua một thành phần khác trong đường dẫn.

Các kiểm tra cần thực hiện:

- Kiểm tra `notBefore` và `notAfter` cho các chứng chỉ trong đường dẫn theo thời điểm xác minh.
- Kiểm tra trạng thái thu hồi của chứng chỉ đầu cuối và CA trung gian theo chính sách.
- Xác minh chữ ký, issuer, phạm vi và độ mới của CRL/OCSP.
- Không diễn giải OCSP `unknown` hoặc dữ liệu trạng thái cũ thành `good`.
- Xác định rõ hành vi khi không thể kiểm tra trạng thái; không để ứng dụng tự ý bỏ qua lỗi.
- Xem xét cache, thời điểm công bố và độ trễ cập nhật trạng thái.

Fail open không kiểm soát có thể làm chứng chỉ đã bị thu hồi tiếp tục được chấp nhận. Nếu có soft fail vì yêu cầu sẵn sàng, ngoại lệ phải có phạm vi, thời gian, chủ sở hữu rủi ro và biện pháp bù đắp.

## 11. Phần mở rộng critical, cú pháp và sự khác biệt giữa các bộ phân tích

Chứng chỉ X.509 có thể chứa các phần mở rộng critical. Nếu relying party không hiểu một phần mở rộng critical, nó không được giả định rằng có thể bỏ qua mà vẫn xác minh đúng. Bỏ qua phần mở rộng có thể làm mất một giới hạn bảo mật mà CA dựa vào khi phát hành.

Rủi ro khác xuất hiện khi các thành phần trong cùng hệ thống phân tích chứng chỉ khác nhau. Một bộ phận có thể chấp nhận một cách biểu diễn, trong khi bộ phận khác diễn giải khác về tên, trường trùng lặp, thứ tự hoặc cấu trúc bất thường. Sự không nhất quán có thể tạo ra khoảng trống giữa kiểm tra và sử dụng.

Biện pháp phòng vệ:

- Dùng bộ phân tích tuân thủ chuẩn và được cập nhật.
- Từ chối chứng chỉ sai cấu trúc, trường bắt buộc bị thiếu hoặc dữ liệu mơ hồ.
- Không tự bỏ qua phần mở rộng critical không được hỗ trợ.
- Tránh để nhiều thành phần tự phân tích cùng chứng chỉ bằng các quy tắc khác nhau.
- Kiểm thử chứng chỉ lỗi định dạng, trường trùng lặp, độ dài bất thường và các trường hợp biên theo bộ kiểm thử chuẩn.
- Cập nhật thư viện và theo dõi cảnh báo bảo mật của thành phần xác minh.

## 12. Lạm dụng trust store và cấu hình tin cậy

Ngay cả một bộ xác minh đúng chuẩn cũng có thể chấp nhận sai nếu trust store bị cấu hình quá rộng hoặc bị thay đổi trái phép.

Rủi ro thường gặp:

- Cài CA thử nghiệm hoặc CA cá nhân vào trust store dùng cho sản xuất.
- Coi mọi chứng chỉ trung gian đã tải về là trust anchor.
- Cho phép người dùng hoặc ứng dụng tùy ý thêm CA gốc.
- Dùng chung một trust store cho các mục đích có mức tin cậy khác nhau.
- Không loại bỏ CA đã bị xâm nhập hoặc không còn được phép.
- Không kiểm toán thay đổi trust store và quyền quản trị.

Biện pháp phòng vệ:

- Quản lý trust anchor qua quy trình phê duyệt và phân phối đáng tin cậy.
- Dùng trust store riêng hoặc chính sách riêng cho các miền tin cậy và mục đích nhạy cảm khi cần.
- Hạn chế quyền thêm, sửa hoặc xóa trust anchor.
- Rà soát định kỳ CA được tin cậy, phạm vi và thời hạn sử dụng.
- Ghi nhận mọi thay đổi trust store và có quy trình ứng cứu khi CA bị xâm nhập.
- Không cho phép chứng chỉ tự ký đầu cuối được tin cậy tự động chỉ vì nó tự ký hợp lệ.

## 13. Kịch bản tấn công và cách phòng vệ

| Kịch bản | Lỗi bị khai thác | Biện pháp phòng vệ chính |
|---|---|---|
| Chứng chỉ do CA không mong muốn được chấp nhận | Trust store quá rộng hoặc trust anchor bị thêm trái phép | Quản lý trust anchor và miền tin cậy chặt chẽ |
| Chứng chỉ trung gian được coi như gốc tin cậy | Cho phép kết thúc đường dẫn tại intermediate không được phê duyệt | Chỉ chấp nhận trust anchor được cấu hình rõ ràng |
| Chọn issuer có Subject giống nhưng khóa khác | Dựa vào tên thay vì xác minh chữ ký | Kiểm tra chữ ký và liên kết khóa thực tế |
| Đường dẫn thay thế bỏ qua giới hạn | Path building không áp dụng constraints nhất quán | Kiểm tra mọi đường dẫn theo cùng chính sách |
| Chứng chỉ hợp lệ cho tên khác được chấp nhận | Bỏ qua hostname/SAN validation | Xác minh đúng định danh đích |
| Chứng chỉ sai vai trò được chấp nhận | Không kiểm tra EKU/KU | Kiểm tra mục đích theo ngữ cảnh |
| CA trung gian cấp tên ngoài phạm vi | Bỏ qua Name Constraints | Thực thi giới hạn namespace |
| Chứng chỉ bị thu hồi vẫn được chấp nhận | Soft fail hoặc dùng dữ liệu trạng thái cũ không kiểm soát | Kiểm tra CRL/OCSP, freshness và chính sách lỗi |
| Chứng chỉ dùng thuật toán yếu được chấp nhận | Không áp dụng algorithm constraints | Danh sách thuật toán và tham số được phép |
| Chứng chỉ bất thường được diễn giải khác nhau | Parser không nhất quán hoặc bỏ qua critical extension | Parser chuẩn, từ chối dữ liệu mơ hồ và kiểm thử biên |

## 14. Quy trình xác minh phòng thủ

Một quy trình phòng thủ có thể được tổ chức theo các lớp sau:

1. **Tiếp nhận có kiểm soát:** coi chứng chỉ và mọi URI trong đó là đầu vào không đáng tin.
2. **Phân tích cú pháp:** kiểm tra cấu trúc, trường bắt buộc và phần mở rộng critical.
3. **Xây dựng đường dẫn:** tìm issuer nhưng không tin chỉ dựa vào tên; giới hạn trust anchor theo chính sách.
4. **Xác minh CA:** kiểm tra chữ ký, Basic Constraints, Key Usage, path length và Name Constraints.
5. **Xác minh chủ thể:** kiểm tra thời hạn, định danh, EKU, Key Usage và thuật toán.
6. **Xác minh trạng thái:** kiểm tra CRL/OCSP hoặc cơ chế được chấp nhận, bao gồm chữ ký, thẩm quyền và độ mới.
7. **Xác minh phiên:** yêu cầu bằng chứng kiểm soát khóa riêng gắn với phiên khi giao thức cần.
8. **Ra quyết định:** chấp nhận chỉ khi mọi điều kiện bắt buộc đạt; ghi nhận lý do từ chối hoặc ngoại lệ.
9. **Giám sát:** theo dõi thay đổi trust store, lỗi xác minh, CA bất thường và chứng chỉ có thuộc tính ngoài chính sách.

```text
Chứng chỉ đầu vào
       |
       v
Phân tích cấu trúc và critical extensions
       |
       v
Xây dựng đường dẫn tới trust anchor được duyệt
       |
       v
Kiểm tra chữ ký, CA constraints, path và thuật toán
       |
       v
Kiểm tra định danh, EKU/KU, thời hạn và trạng thái
       |
       v
Proof of Possession gắn với phiên
       |
       v
Chấp nhận hoặc từ chối có lý do
```

Không nên cho phép một lớp kiểm tra tự động ghi đè lỗi của lớp khác. Ví dụ, đường dẫn CA hợp lệ không được ghi đè lỗi hostname; OCSP `good` không được ghi đè lỗi EKU; chữ ký hợp lệ không được ghi đè việc principal không còn hoạt động.

## 15. Kiểm thử và giám sát lỗi xác minh

Kiểm thử nên có cả chứng chỉ hợp lệ và chứng chỉ được thiết kế để kích hoạt các nhánh lỗi. Các trường hợp tối thiểu:

- Chứng chỉ được cấp bởi trust anchor không được chấp nhận.
- Chứng chỉ trung gian không có `CA=TRUE` hoặc thiếu `keyCertSign`.
- Path length bị vượt hoặc Name Constraints bị vi phạm.
- Nhiều issuer có Subject giống nhau nhưng khóa khác nhau.
- Đường dẫn cross-signed có nhiều trust anchor tiềm năng.
- Chứng chỉ đầu cuối có SAN không khớp hostname hoặc IP đích.
- EKU/KU sai mục đích hoặc thiếu phần mở rộng bắt buộc.
- Thuật toán chữ ký hoặc tham số khóa bị chính sách cấm.
- Chứng chỉ hết hạn, chưa có hiệu lực hoặc bị thu hồi.
- CRL/OCSP sai chữ ký, sai issuer, `unknown` hoặc quá cũ.
- Phần mở rộng critical không được hỗ trợ.
- Chứng chỉ lỗi cấu trúc, trường mơ hồ hoặc dữ liệu biên.
- AIA/CDP chứa URI ngoài chính sách truy xuất.
- Trust store thay đổi ngoài quy trình phê duyệt.

Giám sát vận hành nên ghi mã lý do từ chối, đường dẫn/trust anchor được chọn, issuer, serial number, chính sách áp dụng và thời điểm ở mức cần thiết. Không ghi khóa riêng, bí mật phiên hoặc dữ liệu nhạy cảm không cần thiết. Nhật ký cần được bảo vệ tính toàn vẹn và giới hạn quyền truy cập.

## 16. Checklist phòng vệ

### Trust và path building

- [ ] Trust anchor được phân phối và quản lý qua quy trình đáng tin cậy.
- [ ] Không tự động tin intermediate hoặc chứng chỉ tải qua AIA.
- [ ] Chữ ký được xác minh ở mọi bước; tên issuer chỉ hỗ trợ tìm kiếm.
- [ ] Đường dẫn thay thế được đánh giá theo cùng chính sách.
- [ ] Basic Constraints, Key Usage, path length và Name Constraints được thực thi.

### Danh tính và mục đích

- [ ] SAN được so khớp với đúng định danh đích.
- [ ] Không dùng CN fallback hoặc so khớp một phần để bỏ qua SAN.
- [ ] EKU và Key Usage phù hợp với mục đích.
- [ ] Certificate Policies và critical extensions được xử lý đúng.
- [ ] Principal và trạng thái tài khoản được kiểm tra riêng khi cần.

### Mật mã và trạng thái

- [ ] Thuật toán chữ ký CA và khóa công khai chủ thể đáp ứng chính sách.
- [ ] Thời hạn được kiểm tra trên toàn bộ đường dẫn.
- [ ] CRL/OCSP được xác minh chữ ký, thẩm quyền, phạm vi và độ mới.
- [ ] Không biến `unknown`, dữ liệu cũ hoặc lỗi truy xuất thành trạng thái tốt.
- [ ] Ngoại lệ tương thích có phạm vi, thời hạn và người chịu trách nhiệm.

### Triển khai và vận hành

- [ ] Dùng bộ xác minh chứng chỉ được duy trì và kiểm thử.
- [ ] Không tắt xác minh chứng chỉ trong môi trường sản xuất.
- [ ] Trust store được kiểm toán và quyền quản trị bị giới hạn.
- [ ] Có kiểm thử âm tính cho các trường hợp chuỗi và định danh sai.
- [ ] Có giám sát, nhật ký và quy trình ứng cứu khi CA hoặc khóa bị xâm nhập.

## 17. Tình huống tự đánh giá

**Tình huống 1: Một chứng chỉ trung gian có chữ ký hợp lệ nhưng ứng dụng tự thêm nó vào trust store khi tải qua AIA.** Có thể coi đây là cách xây dựng chuỗi hợp lệ không?

Không. AIA chỉ chỉ ra nơi tải chứng chỉ issuer. Chứng chỉ tải về phải được xác minh trong đường dẫn đến trust anchor đã được chấp nhận; không được tự nâng nó thành trust anchor.

**Tình huống 2: Hai chứng chỉ issuer có cùng Subject nhưng khóa công khai khác nhau.** Chỉ so sánh Subject có đủ để chọn issuer không?

Không. Phải xác minh chữ ký của chứng chỉ con bằng khóa công khai issuer thực tế và kiểm tra đường dẫn, AKI/SKI cùng chính sách liên quan.

**Tình huống 3: Chuỗi CA hợp lệ nhưng DNS SAN không khớp hostname đích.** Có nên chấp nhận vì CA được tin cậy không?

Không. Niềm tin CA không thay thế xác minh định danh. Chứng chỉ phải đại diện đúng máy chủ mà ứng dụng dự định kết nối.

**Tình huống 4: Chứng chỉ đầu cuối có `keyCertSign` và `CA=TRUE` dù được cấp cho dịch vụ thông thường.** Có thể dùng nó như chứng chỉ dịch vụ không?

Không theo profile đầu cuối thông thường. Các thuộc tính CA mở rộng quyền của chứng chỉ và cần bị từ chối hoặc xử lý theo quy trình CA được phê duyệt.

**Tình huống 5: CRL đã quá `nextUpdate`, chứng chỉ không xuất hiện trong danh sách.** Có thể coi chứng chỉ chưa bị thu hồi không?

Không. Dữ liệu trạng thái đã cũ không chứng minh trạng thái hiện tại. Cần lấy dữ liệu mới hoặc áp dụng chính sách khi không thể kiểm tra.

**Tình huống 6: Một hệ thống có lỗi xác minh hostname sau khi nâng cấp thành phần TLS.** Có nên tắt kiểm tra hostname để khôi phục kết nối không?

Không. Cần xác định nguyên nhân cấu hình hoặc tương thích, sửa SAN/profile hoặc trust policy và giữ kiểm tra định danh. Tắt hostname validation sẽ biến chứng chỉ của tên khác thành một danh tính có thể được chấp nhận.

## 18. Kết luận

Giả mạo chuỗi và khai thác lỗi xác minh thường thành công khi hệ thống tin nhầm trust anchor, xây dựng đường dẫn sai, bỏ qua giới hạn CA hoặc không kiểm tra đầy đủ định danh, mục đích, thuật toán và trạng thái thu hồi. Chữ ký CA hợp lệ chỉ là một phần của bằng chứng; nó không tự bảo đảm chứng chỉ phù hợp với kết nối hoặc principal đang được xác thực.

Phòng vệ cần kết hợp trust store được quản lý chặt, xác minh chữ ký và mọi giới hạn trong đường dẫn, kiểm tra SAN/EKU/KU, chính sách thuật toán, thời hạn, CRL/OCSP và bằng chứng kiểm soát khóa riêng. Dùng bộ xác minh được duy trì, từ chối dữ liệu mơ hồ và kiểm thử các trường hợp âm tính giúp hệ thống phát hiện lỗi logic trước khi bị khai thác. Khi một điều kiện bắt buộc không đạt hoặc không thể xác định, quyết định phải theo chính sách an toàn đã công bố và có thể kiểm toán.
