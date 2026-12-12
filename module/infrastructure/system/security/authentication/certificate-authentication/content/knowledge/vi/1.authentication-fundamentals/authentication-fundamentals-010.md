# Mối liên hệ giữa chứng chỉ, khóa công khai, khóa riêng, CA và bên tin cậy

Xác thực bằng chứng chỉ số dựa trên một mối liên hệ có thể kiểm chứng giữa danh tính, cặp khóa mật mã và một cơ quan phát hành chứng chỉ được bên xác thực tin cậy. Chứng chỉ số mang khóa công khai cùng thông tin nhận diện và được CA ký để xác nhận rằng khóa công khai đó được gắn với danh tính theo một chính sách nhất định. Khóa riêng tương ứng được chủ thể bảo vệ và dùng để chứng minh quyền kiểm soát khóa. Bên tin cậy kiểm tra chứng chỉ, chuỗi tin cậy và bằng chứng sở hữu khóa trước khi quyết định danh tính đối tác có được chấp nhận hay không.

Các thành phần này có vai trò riêng. Chứng chỉ không chứa khóa riêng; chữ ký của CA không tự chứng minh rằng bên đang kết nối nắm giữ khóa riêng; và việc chứng chỉ hợp lệ cũng chưa tự động cấp quyền truy cập tài nguyên. Hiểu rõ mối liên hệ giữa các thành phần giúp thiết kế quy trình xác thực có thể kiểm tra, vận hành và thu hồi khi có sự cố.

## 1. Năm thành phần và vai trò của từng thành phần

| Thành phần | Vai trò | Điều thành phần đó chứng minh hoặc cung cấp |
|---|---|---|
| Cặp khóa công khai và khóa riêng | Tạo nền tảng mật mã cho việc ký và xác minh chữ ký, hoặc cho những cơ chế mật mã khác phù hợp | Chữ ký hợp lệ cho thấy thông điệp được tạo bởi bên kiểm soát khóa riêng tương ứng, với điều kiện thuật toán và quy trình được dùng đúng cách |
| Chứng chỉ số | Gắn một khóa công khai với danh tính hoặc thuộc tính của một chủ thể | Một CA đã ký xác nhận nội dung chứng chỉ theo chính sách phát hành của CA |
| CA (Certificate Authority) | Xác minh thông tin theo chính sách và ký phát hành chứng chỉ; có thể tổ chức thành nhiều cấp | Chữ ký CA bảo vệ tính toàn vẹn của chứng chỉ và cho phép bên kiểm tra xác minh chứng chỉ được phát hành bởi khóa CA tương ứng |
| Bên tin cậy (relying party) | Nhận chứng chỉ, xây dựng và kiểm tra chuỗi tin cậy, xác minh danh tính và quyết định có chấp nhận hay không | Quyết định tin cậy dựa trên cấu hình trust anchor, chính sách, mục đích sử dụng và kết quả kiểm tra |
| Chủ thể được cấp chứng chỉ (subject) | Cá nhân, máy chủ, thiết bị, dịch vụ hoặc tổ chức có danh tính được ghi trong chứng chỉ | Cung cấp bằng chứng sở hữu hoặc kiểm soát khóa riêng tương ứng trong phiên xác thực |

Trong một phiên xác thực, một thực thể có thể đóng nhiều vai trò ở các thời điểm khác nhau. Ví dụ, một máy chủ là chủ thể của chứng chỉ khi khách hàng xác thực máy chủ; máy chủ lại có thể là bên tin cậy khi xác thực chứng chỉ của khách hàng trong xác thực hai chiều.

## 2. Khóa công khai và khóa riêng tạo nên quan hệ mật mã

Cặp khóa bất đối xứng gồm hai khóa có quan hệ toán học với nhau:

- **Khóa riêng (private key)** phải được giữ bí mật và chỉ được sử dụng bởi chủ thể hoặc hệ thống được ủy quyền kiểm soát khóa đó. Khóa riêng thường được dùng để tạo chữ ký số hoặc thực hiện thao tác mật mã mà thiết kế giao thức yêu cầu.
- **Khóa công khai (public key)** có thể được phân phối cho các bên cần xác minh chữ ký hoặc thực hiện thao tác mật mã phù hợp. Khóa này không cần giữ bí mật.

Khi chủ thể ký một thông điệp bằng khóa riêng, bên nhận dùng khóa công khai tương ứng để xác minh chữ ký. Nếu chữ ký hợp lệ, bên nhận có bằng chứng mật mã rằng thông điệp được tạo bởi người hoặc hệ thống kiểm soát khóa riêng tương ứng và nội dung được xác minh chưa bị thay đổi kể từ khi ký. Kết luận này phụ thuộc vào độ an toàn của thuật toán, cách tạo và bảo vệ khóa, cũng như việc xác minh được thực hiện đúng.

Không nên nhầm chữ ký số với mã hóa. Chữ ký số hỗ trợ kiểm tra tính toàn vẹn và nguồn gốc của dữ liệu. Mã hóa nhằm bảo vệ tính bí mật; trong một số cơ chế, dữ liệu được mã hóa bằng khóa công khai của người nhận và chỉ khóa riêng tương ứng mới giải mã được. Xác thực chứng chỉ có thể dùng chữ ký để chứng minh quyền kiểm soát khóa mà không cần mã hóa dữ liệu bằng chính khóa trong chứng chỉ. Nhiều giao thức hiện đại còn dùng khóa tạm thời cho trao đổi khóa, trong khi khóa riêng gắn với chứng chỉ chỉ ký bằng chứng của phiên.

**Khóa riêng không được gửi kèm chứng chỉ.** Nếu bên khác nhận được khóa riêng của chủ thể, họ có thể tạo chữ ký giả mạo dưới danh tính gắn với chứng chỉ cho đến khi khóa bị thu hồi hoặc không còn được chấp nhận. Vì vậy, việc tạo, lưu trữ, sao lưu, phân quyền sử dụng và thay thế khóa riêng là một phần cốt lõi của quy trình xác thực.

## 3. Chứng chỉ số gắn khóa công khai với danh tính

Chứng chỉ số là một cấu trúc dữ liệu được ký số. Trong hệ sinh thái chứng chỉ phổ biến, chứng chỉ theo định dạng X.509 thường chứa các thông tin như:

- Chủ thể (Subject): tên hoặc định danh của cá nhân, máy chủ, thiết bị hay tổ chức.
- Khóa công khai của chủ thể (Subject Public Key Info): thuật toán và giá trị khóa công khai.
- Bên phát hành (Issuer): CA đã phát hành chứng chỉ.
- Số sê-ri (Serial Number): giá trị nhận diện chứng chỉ trong phạm vi CA phát hành.
- Thời hạn hiệu lực (Validity): thời điểm bắt đầu và kết thúc hiệu lực.
- Các phần mở rộng (Extensions): mục đích sử dụng khóa, mục đích sử dụng mở rộng, tên thay thế của chủ thể, ràng buộc CA, giới hạn đường dẫn và các thông tin chính sách khác.
- Chữ ký của bên phát hành: chữ ký số của CA trên phần nội dung chứng chỉ.

Chứng chỉ là một lời khẳng định có chữ ký: theo chính sách phát hành của CA, khóa công khai được ghi trong chứng chỉ được gắn với danh tính hoặc thuộc tính của chủ thể. Chứng chỉ không chứng minh chủ thể đó luôn an toàn, đáng tin trong mọi tình huống, hoặc có quyền thực hiện mọi hành động. Phạm vi khẳng định phụ thuộc vào loại chứng chỉ, quy trình xác minh danh tính, chính sách CA và các trường được cấp.

Ví dụ, chứng chỉ máy chủ có thể gắn tên miền `portal.example.org` với khóa công khai. Bên truy cập kiểm tra rằng chứng chỉ được phát hành hợp lệ cho tên miền đang kết nối. Chỉ việc tìm thấy một chứng chỉ có chữ ký CA hợp lệ là chưa đủ nếu chứng chỉ đó được cấp cho một tên miền khác.

## 4. CA xác nhận chứng chỉ như thế nào?

CA là một thực thể có thẩm quyền phát hành chứng chỉ theo chính sách và quy trình xác minh đã công bố. Một quy trình phát hành điển hình gồm các bước:

1. Chủ thể tạo cặp khóa. Khóa riêng được giữ trong phạm vi kiểm soát của chủ thể; khóa công khai được chuẩn bị để gửi trong yêu cầu cấp chứng chỉ.
2. Chủ thể gửi yêu cầu cấp chứng chỉ (CSR) hoặc một hồ sơ tương đương, trong đó có khóa công khai và thông tin nhận diện cần được CA xem xét.
3. CA có thể xác minh chữ ký trên CSR để kiểm tra người gửi chứng minh quyền kiểm soát khóa riêng tương ứng với khóa công khai trong yêu cầu. Bằng chứng này không thay thế việc xác minh danh tính.
4. CA kiểm tra danh tính hoặc quyền kiểm soát định danh theo loại chứng chỉ. Ví dụ, với chứng chỉ tên miền, CA có thể yêu cầu chứng minh quyền kiểm soát tên miền; với chứng chỉ tổ chức, quy trình có thể yêu cầu xác minh pháp nhân và người đại diện.
5. CA kiểm tra yêu cầu có phù hợp với chính sách phát hành, mục đích sử dụng và các ràng buộc của CA hay không.
6. Nếu đạt yêu cầu, CA tạo chứng chỉ chứa khóa công khai và thông tin đã được chấp nhận, sau đó ký phần nội dung chứng chỉ bằng khóa riêng phát hành của CA.
7. Chứng chỉ được chuyển cho chủ thể và có thể được phân phối tới các bên cần xác thực chủ thể đó.

CA ký chứng chỉ bằng khóa riêng của CA; bên tin cậy xác minh chữ ký này bằng khóa công khai tương ứng của CA. Khóa riêng của CA và khóa riêng của chủ thể là hai khóa khác nhau, phục vụ hai vai trò khác nhau. CA không cần biết hoặc giữ khóa riêng của chủ thể trong mô hình mà chủ thể tự tạo và quản lý cặp khóa.

Chữ ký CA bảo vệ tính toàn vẹn của nội dung chứng chỉ. Nếu ai đó sửa tên chủ thể, khóa công khai, thời hạn hoặc phần mở rộng sau khi phát hành, chữ ký sẽ không còn hợp lệ khi được xác minh. Tuy nhiên, chữ ký hợp lệ chỉ cho thấy chứng chỉ được ký bởi khóa phát hành tương ứng; bên tin cậy vẫn phải xác định khóa CA đó có thuộc một chuỗi tin cậy được chấp nhận hay không.

## 5. CA gốc, CA trung gian và chuỗi tin cậy

Trong một hạ tầng khóa công khai (PKI), CA có thể được tổ chức theo thứ bậc:

- **CA gốc (root CA):** nằm ở đầu chuỗi tin cậy. Chứng chỉ CA gốc thường tự ký, nhưng việc tự ký không tự tạo ra sự tin cậy. Bên tin cậy chấp nhận CA gốc vì khóa công khai của nó đã được đưa vào kho tin cậy hoặc cấu hình làm trust anchor qua một kênh được kiểm soát.
- **CA trung gian (intermediate CA):** được CA cấp trên ký và có thể phát hành chứng chỉ cho chủ thể hoặc CA cấp dưới. Cấp trung gian giúp phân tách quyền phát hành, giới hạn phạm vi và giảm nhu cầu sử dụng khóa gốc.
- **CA phát hành (issuing CA):** CA trực tiếp ký chứng chỉ của chủ thể. Vai trò này có thể thuộc một CA trung gian trong cấu trúc triển khai.

Chuỗi chứng chỉ thường đi từ chứng chỉ chủ thể (leaf/end-entity certificate), qua một hoặc nhiều chứng chỉ CA trung gian, đến một trust anchor mà bên tin cậy đã cấu hình. Mỗi chứng chỉ trong chuỗi được ký bởi khóa riêng của CA ở cấp trên; bên kiểm tra dùng khóa công khai trong chứng chỉ CA cấp trên để xác minh chữ ký.

```text
Chủ thể (máy chủ / người dùng / thiết bị)
  ├─ giữ khóa riêng của chủ thể
  └─ trình chứng chỉ chứa khóa công khai
             │ được ký bởi
             ▼
       CA phát hành
             │ chứng chỉ CA được ký bởi
             ▼
       CA trung gian (nếu có)
             │ chứng chỉ CA được ký bởi
             ▼
       CA gốc / Trust Anchor
             ▲
             │ được cấu hình tin cậy từ trước
             │
       Bên tin cậy xây dựng và kiểm tra đường dẫn
```

Đường dẫn tin cậy không chỉ là việc nối các tên CA. Bên tin cậy phải kiểm tra chữ ký của từng chứng chỉ, thời hạn hiệu lực, ràng buộc CA, mục đích sử dụng và các chính sách liên quan. Một chứng chỉ trung gian có thể có giới hạn về số cấp CA được phép phát hành hoặc chỉ được phép phát hành cho một phạm vi tên nhất định. Nếu vi phạm ràng buộc, đường dẫn không hợp lệ dù chữ ký toán học vẫn xác minh được.

Trust anchor là điểm bắt đầu của quyết định tin cậy. Nó có thể được phân phối qua hệ điều hành, thiết bị, ứng dụng, tổ chức quản trị hoặc một cơ chế cấu hình được bảo vệ. Nếu kẻ tấn công có thể thêm CA gốc tùy ý vào kho tin cậy, họ có thể tạo chứng chỉ giả mạo được thiết bị chấp nhận. Vì vậy, quản lý kho trust anchor quan trọng ngang với việc xác minh chữ ký chứng chỉ.

## 6. Bên tin cậy kiểm tra những gì?

Bên tin cậy (relying party) là bên dựa vào chứng chỉ để đưa ra quyết định xác thực. Bên này có thể là trình duyệt, máy chủ, ứng dụng, thiết bị, cổng truy cập hoặc một dịch vụ. Bên tin cậy không chỉ kiểm tra xem chứng chỉ có chữ ký hợp lệ hay không; nó cần đánh giá toàn bộ điều kiện sử dụng chứng chỉ trong ngữ cảnh cụ thể.

Quy trình kiểm tra thường bao gồm:

1. **Xây dựng đường dẫn chứng chỉ:** tìm đường từ chứng chỉ chủ thể qua các CA trung gian đến một trust anchor được chấp nhận.
2. **Xác minh chữ ký:** xác minh chữ ký trên chứng chỉ chủ thể bằng khóa công khai của CA phát hành; tiếp tục xác minh các chứng chỉ CA trung gian theo chuỗi.
3. **Kiểm tra thời hạn:** thời điểm hiện tại phải nằm trong khoảng hiệu lực của chứng chỉ và các chứng chỉ liên quan. Đồng hồ hệ thống sai có thể dẫn đến từ chối chứng chỉ hợp lệ hoặc chấp nhận chứng chỉ đã hết hạn.
4. **Kiểm tra danh tính mong đợi:** danh tính trong chứng chỉ phải khớp với đối tượng mà bên tin cậy định xác thực. Với máy chủ, cần kiểm tra tên máy chủ đang kết nối, thường dựa trên Subject Alternative Name (SAN) theo quy tắc của giao thức và chính sách hiện hành.
5. **Kiểm tra mục đích sử dụng:** Key Usage và Extended Key Usage (EKU) phải cho phép vai trò đang thực hiện, chẳng hạn xác thực máy chủ, xác thực máy khách hoặc ký số. Chứng chỉ hợp lệ cho một mục đích không mặc nhiên hợp lệ cho mục đích khác.
6. **Kiểm tra ràng buộc CA và chính sách:** xác minh Basic Constraints, path length, name constraints, chính sách chứng chỉ và các giới hạn áp dụng cho đường dẫn.
7. **Kiểm tra trạng thái thu hồi:** xác định chứng chỉ có bị CA thu hồi hay không, bằng CRL, OCSP hoặc cơ chế trạng thái được hệ thống hỗ trợ; đồng thời đánh giá độ mới và khả năng truy cập của thông tin trạng thái.
8. **Áp dụng chính sách mật mã:** từ chối thuật toán, độ dài khóa hoặc tham số đã bị xem là yếu hay không còn được cho phép trong môi trường đó.

Kết quả cần gắn với mục đích cụ thể. Một chứng chỉ có thể hợp lệ về mặt cấu trúc và chữ ký nhưng vẫn bị từ chối vì sai tên máy chủ, sai mục đích sử dụng, hết hạn, bị thu hồi hoặc không nối được tới trust anchor được chấp nhận.

## 7. Chứng minh đang nắm giữ khóa riêng

Chứng chỉ chứa khóa công khai, nên bất kỳ ai nhận được chứng chỉ đều có thể đọc khóa công khai. Việc một đối tác gửi chứng chỉ hợp lệ không chứng minh rằng đối tác đó đang kiểm soát khóa riêng tương ứng. Kẻ tấn công có thể sao chép một chứng chỉ công khai từ một máy chủ hợp pháp rồi gửi lại cho bên khác.

Để xác thực chủ thể đang tham gia phiên, giao thức thường yêu cầu bằng chứng sở hữu khóa (proof of possession). Một quy trình khái quát có thể diễn ra như sau:

1. Chủ thể gửi chứng chỉ hoặc chuỗi chứng chỉ cho bên tin cậy.
2. Bên tin cậy kiểm tra đường dẫn chứng chỉ, danh tính, thời hạn, mục đích sử dụng và trạng thái thu hồi theo chính sách.
3. Giao thức tạo một dữ liệu thách thức mới, nonce hoặc nội dung phiên cần được ký để tránh dùng lại một chữ ký cũ.
4. Chủ thể tạo chữ ký bằng khóa riêng tương ứng với khóa công khai trong chứng chỉ.
5. Bên tin cậy xác minh chữ ký bằng khóa công khai trong chứng chỉ. Nếu chữ ký hợp lệ và được ràng buộc với đúng phiên, bên tin cậy có bằng chứng rằng đối tác kiểm soát khóa riêng tại thời điểm xác thực.

Trong TLS hiện đại, ví dụ, chứng chỉ được dùng để cung cấp danh tính và khóa công khai; thông điệp `CertificateVerify` chứng minh quyền kiểm soát khóa riêng bằng cách ký dữ liệu bắt tay. Bên nhận xác minh chữ ký này bằng khóa công khai trong chứng chỉ. Cơ chế cụ thể phụ thuộc phiên bản giao thức, loại khóa và bộ thuật toán được thương lượng; nguyên tắc chung vẫn là phải xác minh bằng chứng sở hữu khóa trong ngữ cảnh phiên, không chỉ nhận một tệp chứng chỉ.

Thử thách cần gắn với phiên hiện tại và có tính mới. Nếu chỉ ký một giá trị cố định hoặc một thông điệp có thể phát lại, kẻ tấn công có thể thu thập chữ ký hợp lệ rồi dùng lại trong một phiên khác. Giao thức tốt thường ràng buộc chữ ký với nonce, transcript bắt tay hoặc dữ liệu phiên để giảm nguy cơ phát lại và thay thế thông điệp.

## 8. Phân biệt xác thực với cấp quyền

Xác thực trả lời câu hỏi “đối tác là ai?” hoặc “đối tác có kiểm soát khóa gắn với danh tính nào?”. Cấp quyền (authorization) trả lời câu hỏi “đối tác đó được phép làm gì?”. Chứng chỉ có thể cung cấp danh tính, vai trò hoặc thuộc tính theo chính sách, nhưng ứng dụng vẫn phải áp dụng quy tắc cấp quyền riêng.

Ví dụ, một chứng chỉ máy khách hợp lệ có thể xác nhận danh tính `service-billing`. Điều đó không tự động cho phép dịch vụ này đọc dữ liệu của mọi khách hàng hoặc thay đổi cấu hình hệ thống. Bên tin cậy cần ánh xạ danh tính đã xác thực sang quyền, phạm vi tài nguyên, vai trò và điều kiện nghiệp vụ phù hợp.

Không nên dùng sự hiện diện của một chứng chỉ do CA công cộng cấp như bằng chứng rằng chủ thể được phép truy cập một hệ thống nội bộ. Trust anchor, loại chứng chỉ và chính sách được chấp nhận phải được lựa chọn cho đúng miền tin cậy. Xác thực thành công chỉ là một đầu vào của quyết định cấp quyền.

## 9. Quản lý vòng đời chứng chỉ và khóa

Mối liên hệ giữa chứng chỉ, khóa và CA cần được duy trì trong toàn bộ vòng đời, không chỉ tại thời điểm cấp phát:

| Giai đoạn | Trách nhiệm của chủ thể | Trách nhiệm của CA và bên tin cậy |
|---|---|---|
| Tạo khóa | Sinh khóa bằng nguồn ngẫu nhiên an toàn, chọn tham số phù hợp, bảo vệ khóa riêng | CA công bố yêu cầu về thuật toán, độ dài khóa và quy trình đăng ký |
| Yêu cầu cấp | Gửi khóa công khai và thông tin nhận diện; chứng minh quyền kiểm soát khóa hoặc định danh theo yêu cầu | CA xác minh danh tính/quyền kiểm soát và quyết định cấp theo chính sách |
| Phát hành | Nhận và kiểm tra nội dung chứng chỉ được cấp | CA ký chứng chỉ, lưu hồ sơ phát hành và công bố thông tin trạng thái theo chính sách |
| Sử dụng | Bảo vệ khóa riêng và chỉ dùng đúng mục đích | Bên tin cậy xác minh chuỗi, danh tính, mục đích, thời hạn và trạng thái thu hồi |
| Gia hạn hoặc thay khóa | Gửi yêu cầu mới trước khi hết hạn; thay khóa nếu có nguy cơ hoặc theo chính sách | CA xác minh và phát hành chứng chỉ mới; bên tin cậy cập nhật trạng thái tin cậy |
| Thu hồi | Báo cáo khi khóa bị lộ, thiết bị mất hoặc danh tính không còn phù hợp | CA xử lý thu hồi và công bố trạng thái; bên tin cậy kiểm tra trạng thái theo chính sách |
| Hủy bỏ | Xóa hoặc vô hiệu hóa khóa riêng theo quy trình an toàn khi hết nhu cầu | CA ngừng phát hành hoặc sử dụng khóa liên quan; hệ thống cập nhật kho tin cậy nếu cần |

Chứng chỉ có thời hạn ngắn giúp giới hạn khoảng thời gian một chứng chỉ bị lộ có thể được sử dụng, nhưng không thay thế việc thu hồi và phản ứng sự cố. Nếu khóa riêng bị xâm phạm, cần đánh giá phạm vi ảnh hưởng, thu hồi chứng chỉ liên quan, tạo cặp khóa mới và cấp chứng chỉ mới. Chỉ gia hạn chứng chỉ cũ mà vẫn dùng khóa đã lộ sẽ không giải quyết được vấn đề.

Khóa CA có mức độ nhạy cảm cao vì có thể được dùng để ký nhiều chứng chỉ. Khóa CA gốc thường được bảo vệ chặt, có thể lưu ngoại tuyến; khóa CA phát hành có thể được bảo vệ bằng mô-đun bảo mật phần cứng (HSM), phân quyền nhiều người và quy trình phê duyệt. Việc mất kiểm soát khóa CA có thể ảnh hưởng đến toàn bộ chứng chỉ được ký bởi khóa đó.

## 10. Các lỗi thường gặp khi hiểu sai mối liên hệ giữa các thành phần

- **Tin chứng chỉ chỉ vì chữ ký hợp lệ:** chữ ký phải được xác minh tới một trust anchor được chấp nhận. Một chứng chỉ tự ký hoặc do CA lạ ký không tự trở thành đáng tin.
- **Nhầm khóa riêng của chủ thể với khóa riêng của CA:** hai khóa phục vụ hai vai trò khác nhau. Khóa CA ký chứng chỉ; khóa chủ thể chứng minh quyền kiểm soát danh tính được chứng chỉ gắn vào.
- **Cho rằng chứng chỉ chứng minh người gửi đang giữ khóa riêng:** chứng chỉ có thể bị sao chép. Giao thức phải yêu cầu chữ ký hoặc một bằng chứng sở hữu khóa gắn với phiên hiện tại.
- **Cho rằng CA xác minh mọi hành vi của chủ thể:** CA xác minh thông tin theo chính sách cấp chứng chỉ; CA không bảo đảm chủ thể không bị xâm nhập hoặc luôn hành xử an toàn.
- **Bỏ qua kiểm tra danh tính mong đợi:** một chứng chỉ hợp lệ cho tên miền hoặc thiết bị khác không xác thực được đối tượng đang được truy cập.
- **Chỉ kiểm tra ngày hết hạn:** chứng chỉ có thể đã bị thu hồi trước ngày hết hạn hoặc không còn phù hợp với mục đích sử dụng.
- **Bỏ qua Key Usage, EKU và ràng buộc CA:** chứng chỉ có thể được dùng sai vai trò hoặc đường dẫn có thể vượt quá quyền phát hành của CA.
- **Đặt tin cậy vào mọi CA có trong chuỗi do đối tác gửi:** đối tác có thể gửi chứng chỉ trung gian, nhưng quyền quyết định trust anchor thuộc bên tin cậy và cấu hình của bên đó.
- **Không bảo vệ khóa riêng:** mã độc, bản sao lưu không mã hóa, quyền truy cập quá rộng hoặc quy trình xuất khóa thiếu kiểm soát có thể làm mất giá trị của xác thực bằng chứng chỉ.
- **Coi xác thực là cấp quyền:** danh tính hợp lệ không đồng nghĩa được phép thực hiện mọi thao tác; cần chính sách authorization riêng.

## 11. Quy trình rà soát một thiết kế xác thực bằng chứng chỉ

Khi đánh giá một hệ thống sử dụng chứng chỉ, hãy lần theo các câu hỏi theo đúng luồng tin cậy:

1. Chủ thể nào được xác thực và danh tính nào cần được chứng minh?
2. Ai tạo cặp khóa? Khóa riêng được lưu ở đâu, ai có thể sử dụng và cách phát hiện lộ khóa là gì?
3. CA xác minh danh tính hoặc quyền kiểm soát nào trước khi phát hành? Chính sách chứng chỉ và phạm vi của chứng chỉ có rõ ràng không?
4. Bên tin cậy lấy trust anchor từ đâu? Việc cài đặt, cập nhật và gỡ bỏ CA tin cậy có được kiểm soát không?
5. Bên tin cậy có xây dựng và xác minh đầy đủ chuỗi chứng chỉ, thời hạn, danh tính mong đợi, mục đích sử dụng và các ràng buộc không?
6. Giao thức chứng minh quyền kiểm soát khóa riêng như thế nào? Bằng chứng có gắn với phiên hiện tại và chống phát lại không?
7. Trạng thái thu hồi được kiểm tra bằng cơ chế nào? Hệ thống xử lý thế nào khi không lấy được thông tin CRL/OCSP hoặc trạng thái không xác định?
8. Danh tính sau xác thực được ánh xạ sang quyền truy cập ra sao? Có giới hạn phạm vi và ghi nhận sự kiện cần thiết không?
9. Khi khóa hoặc chứng chỉ bị lộ, hết hạn hay phát hành nhầm, ai có trách nhiệm thu hồi, thay thế và cập nhật trust store?

Một thiết kế xác thực bằng chứng chỉ đáng tin cậy cần nối được bốn bằng chứng: danh tính được CA xác nhận theo chính sách; khóa công khai được gắn với danh tính trong chứng chỉ; chủ thể chứng minh đang kiểm soát khóa riêng tương ứng; và bên tin cậy tự xác minh chuỗi chứng chỉ cùng các điều kiện sử dụng trước khi chấp nhận. Khi các bước này được phân định rõ, chứng chỉ trở thành một phần của quy trình xác thực có thể kiểm chứng, thay vì một tệp được chấp nhận chỉ vì nó tồn tại hoặc có chữ ký.
