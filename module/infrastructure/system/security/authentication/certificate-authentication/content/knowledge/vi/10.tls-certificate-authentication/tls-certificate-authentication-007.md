# CertificateVerify và bằng chứng dùng khóa riêng trên transcript bắt tay

Trong TLS, việc gửi một chứng chỉ số chưa chứng minh bên gửi đang kiểm soát khóa riêng tương ứng. Chứng chỉ chứa khóa công khai và chữ ký của CA, nên bất kỳ ai cũng có thể sao chép chứng chỉ rồi gửi nó trong một kết nối. Để chứng minh quyền sử dụng khóa riêng, TLS dùng thông điệp **CertificateVerify** trong các luồng xác thực bằng chứng chỉ.

CertificateVerify mang một chữ ký được tạo bằng khóa riêng tương ứng với khóa công khai trong chứng chỉ. Điểm quan trọng là chữ ký được ràng buộc với **transcript bắt tay**: bản ghi mật mã của các thông điệp bắt tay đã trao đổi trong phiên hiện tại. Nhờ đó, chữ ký chứng minh không chỉ rằng bên gửi có thể sử dụng khóa riêng, mà còn gắn bằng chứng ấy với đúng vai trò và đúng phiên TLS đang được thiết lập.

Bài học tập trung vào mục đích, dữ liệu được ký, cách xác minh và giới hạn của CertificateVerify, chủ yếu theo TLS 1.3; đồng thời phân biệt cơ chế trong TLS 1.2. Nội dung trình bày ở mức giao thức và bảo mật tổng quát, độc lập với ngôn ngữ lập trình hoặc nền tảng triển khai.

## 1. Vì sao chứng chỉ chưa đủ để xác thực?

Chứng chỉ số thường chứa danh tính hoặc thuộc tính của chủ thể, khóa công khai, thông tin CA phát hành, thời hạn và các phần mở rộng như Subject Alternative Name, Key Usage hoặc Extended Key Usage. CA ký chứng chỉ để xác nhận mối liên hệ giữa khóa công khai và thông tin định danh theo chính sách cấp phát.

Chứng chỉ là dữ liệu công khai. Một bên trung gian có thể sao chép chứng chỉ của máy chủ hợp lệ và gửi bản sao đó cho một bên kết nối khác. Nếu bên nhận chỉ kiểm tra chữ ký CA rồi chấp nhận, họ mới xác minh được chứng chỉ có một chuỗi phát hành được tin cậy. Họ chưa chứng minh được bên đang kết nối có thể sử dụng khóa riêng tương ứng.

TLS cần một bằng chứng mới được tạo trong phiên hiện tại. Bên chứng minh danh tính sử dụng khóa riêng để ký dữ liệu bắt tay; bên còn lại dùng khóa công khai trong chứng chỉ để xác minh chữ ký. Nếu không có khóa riêng tương ứng, việc sao chép chứng chỉ không đủ để hoàn tất bước chứng minh này.

### Ba khái niệm cần tách biệt

| Khái niệm | Câu hỏi được trả lời | Cơ chế liên quan |
|---|---|---|
| Xác minh chứng chỉ | Chứng chỉ có được phát hành qua chuỗi CA được chấp nhận và đáp ứng chính sách không? | Xây dựng và xác minh đường dẫn chứng chỉ |
| Chứng minh quyền kiểm soát khóa | Bên đang kết nối có thể sử dụng khóa riêng tương ứng với khóa công khai trong chứng chỉ không? | CertificateVerify |
| Xác minh danh tính mục tiêu | Chứng chỉ có đại diện đúng tên máy chủ hoặc danh tính client mà bên xác thực mong đợi không? | So khớp SAN hoặc thuộc tính định danh với mục tiêu |

Các bước này bổ sung cho nhau. Một chữ ký CertificateVerify có thể hợp lệ về mặt toán học nhưng chứng chỉ vẫn có thể không đáng tin, sai tên hoặc không được phép dùng cho mục đích xác thực hiện tại.

## 2. Transcript bắt tay là gì?

Transcript bắt tay là chuỗi các thông điệp handshake được giao thức đưa vào phép băm để hai bên có thể ràng buộc các bước thương lượng và xác thực với cùng một phiên. Transcript không chỉ là nội dung ứng dụng hoặc một bản tóm tắt do bên gửi tự tạo. Nó được hình thành từ các thông điệp bắt tay theo thứ tự và cách mã hóa được TLS quy định.

Trong TLS 1.3, transcript hash được tính từ các thông điệp handshake đã diễn ra đến thời điểm cần xác minh, theo hàm băm được chọn cho bộ mật mã của phiên. Các thông điệp quan trọng có thể bao gồm:

- ClientHello, chứa các đề xuất phiên bản, bộ mật mã, nhóm trao đổi khóa, giá trị ngẫu nhiên và phần mở rộng.
- ServerHello, xác định lựa chọn của máy chủ và dữ liệu trao đổi khóa.
- EncryptedExtensions và các thông điệp bắt tay liên quan.
- CertificateRequest nếu máy chủ yêu cầu xác thực client bằng chứng chỉ.
- Certificate, chứa chuỗi chứng chỉ được trình ra.
- Các thông điệp bắt tay trước đó khác theo đúng luồng và vai trò của phiên.

Transcript giúp chữ ký gắn với ngữ cảnh thương lượng cụ thể. Nếu một đối thủ thay đổi thông điệp thương lượng, chứng chỉ, phần mở rộng hoặc dữ liệu bắt tay được đưa vào transcript, giá trị băm sẽ thay đổi; chữ ký tạo trên transcript ban đầu sẽ không xác minh được với transcript đã bị sửa.

### Transcript không phải bản ghi tùy ý

Hai bên phải sử dụng cùng quy tắc xác định thông điệp nào thuộc transcript, thứ tự của chúng và cách mã hóa. Không được tự nối các trường hiển thị, bỏ qua thông điệp hoặc thay bằng một chuỗi dữ liệu tương đương về mặt ý nghĩa. Phép băm hoạt động trên biểu diễn byte được giao thức quy định.

TLS 1.3 cũng có quy tắc xử lý riêng khi xảy ra HelloRetryRequest. Transcript sau bước này được hình thành theo cơ chế `message_hash` được tiêu chuẩn định nghĩa; không thể tự giả định rằng chỉ nối lại mọi thông điệp đã nhận theo một cách đơn giản là tương đương. Việc triển khai cần tuân thủ chính xác cách giao thức xây dựng transcript.

## 3. CertificateVerify thực hiện nhiệm vụ gì?

CertificateVerify là thông điệp handshake chứa chữ ký được tạo bằng khóa riêng tương ứng với khóa công khai trong chứng chỉ chủ thể. Chữ ký được tính trên dữ liệu gắn với transcript hiện tại và một ngữ cảnh xác định vai trò của bên ký.

Thông điệp này cung cấp bằng chứng mật mã rằng bên gửi có khả năng sử dụng khóa riêng. Vì dữ liệu ký phụ thuộc vào transcript, chữ ký cũng gắn với phiên bắt tay cụ thể. Một chữ ký từ phiên khác thường không thể được chuyển sang phiên hiện tại vì transcript khác nhau.

### Luồng xác thực máy chủ trong TLS 1.3

Khi máy chủ xác thực bằng chứng chỉ, luồng khái quát gồm:

```text
Máy khách                                      Máy chủ
---------                                      -------
ClientHello  ------------------------------------>
                         <------------------------ ServerHello
                         <------------------------ EncryptedExtensions
                         <------------------------ Certificate
                         <------------------------ CertificateVerify
                         <------------------------ Finished

Xác minh chuỗi và danh tính chứng chỉ
Xác minh chữ ký CertificateVerify
Xác minh Finished
Hoàn tất bắt tay và bắt đầu trao đổi dữ liệu
```

Máy chủ gửi chứng chỉ, sau đó dùng khóa riêng tương ứng để tạo CertificateVerify. Máy khách kiểm tra chứng chỉ theo trust store và chính sách, so khớp danh tính máy chủ với tên đích, rồi xác minh chữ ký CertificateVerify bằng khóa công khai trong chứng chỉ. Máy khách cũng kiểm tra Finished trước khi coi bắt tay đã hoàn tất.

### Luồng xác thực client bằng chứng chỉ

TLS 1.3 có thể cho phép máy chủ yêu cầu client xác thực bằng chứng chỉ. Khi đó, luồng handshake có thêm CertificateRequest. Client phản hồi bằng Certificate và, nếu có chứng chỉ phù hợp, CertificateVerify được tạo bằng khóa riêng của client.

Máy chủ kiểm tra chuỗi chứng chỉ client theo chính sách, ánh xạ danh tính client vào tài khoản hoặc workload nội bộ, xác minh CertificateVerify và kiểm tra Finished. Nếu client không có chứng chỉ phù hợp và gửi danh sách chứng chỉ rỗng, máy chủ xử lý theo chính sách xác thực client của ứng dụng; không được coi danh sách rỗng là bằng chứng đã xác thực bằng chứng chỉ.

## 4. Dữ liệu được ký trong TLS 1.3

Trong TLS 1.3, CertificateVerify không ký một thông điệp tùy ý do ứng dụng chọn. Bên ký tạo đầu vào chữ ký từ ba thành phần theo thứ tự được quy định:

1. 64 byte có giá trị `0x20` (ký tự dấu cách ASCII).
2. Chuỗi ngữ cảnh xác định vai trò, là `TLS 1.3, server CertificateVerify` hoặc `TLS 1.3, client CertificateVerify`.
3. Một byte `0x00`, tiếp theo là transcript hash của ngữ cảnh bắt tay hiện tại.

Có thể mô tả ở mức khái niệm như sau:

```text
SignatureInput =
    64 bytes 0x20
    || ContextString
    || 0x00
    || Transcript-Hash(Handshake Context)

Signature = Sign(PrivateKey, SignatureInput)
```

`ContextString` phân biệt chữ ký của máy chủ với chữ ký của client. Transcript hash gắn chữ ký với các thông điệp đã trao đổi trong phiên. Dấu phân cách và phần đệm cố định là thành phần của định dạng đầu vào được tiêu chuẩn quy định; không được bỏ hoặc thay đổi chúng.

### Vì sao phải có chuỗi ngữ cảnh?

Chuỗi ngữ cảnh giúp tách biệt mục đích chữ ký. Chữ ký được tạo cho vai trò máy chủ không nên được chấp nhận như chữ ký của client chỉ vì hai bên dùng cùng loại khóa hoặc cùng thuật toán. Việc phân biệt vai trò làm giảm nguy cơ chuyển chữ ký giữa các ngữ cảnh xác thực khác nhau.

Phần ngữ cảnh cố định cũng giúp phân biệt chữ ký CertificateVerify với chữ ký của các giao thức hoặc mục đích khác. Một chữ ký hợp lệ trong một miền không tự động trở thành bằng chứng hợp lệ trong miền khác.

### Vì sao ký transcript hash thay vì chỉ ký chứng chỉ?

Nếu bên gửi chỉ ký một giá trị cố định hoặc chỉ gửi lại chữ ký của chứng chỉ, bằng chứng có thể bị sao chép và sử dụng lại trong phiên khác. Ký transcript hash làm cho đầu vào thay đổi theo phiên và các lựa chọn bắt tay. Chữ ký do đó gắn với đúng phiên bản giao thức, tham số thương lượng, thông điệp chứng chỉ và vai trò tham gia.

## 5. Quy trình tạo và xác minh CertificateVerify

### Phía bên chứng minh danh tính

1. Nhận và kiểm tra trạng thái bắt tay theo đúng vai trò TLS.
2. Xác định chứng chỉ và khóa riêng tương ứng được phép sử dụng.
3. Xác định hàm băm và signature scheme phù hợp với thương lượng và loại khóa.
4. Xây dựng transcript hash theo quy tắc TLS của phiên hiện tại.
5. Tạo đầu vào chữ ký gồm phần đệm, chuỗi ngữ cảnh, byte phân cách và transcript hash.
6. Dùng khóa riêng tạo chữ ký.
7. Gửi thông điệp CertificateVerify theo đúng vị trí trong luồng handshake.

Khóa riêng có thể được giữ trong kho khóa hoặc thiết bị bảo vệ. Thành phần thực hiện TLS chỉ cần yêu cầu thao tác ký theo cơ chế được phép; nó không cần đọc khóa riêng thô. Tuy nhiên, quyền gọi thao tác ký và dữ liệu đưa vào vẫn phải được kiểm soát.

### Phía xác minh

1. Kiểm tra đã nhận Certificate và xác minh chứng chỉ theo chính sách.
2. Xác định khóa công khai trong chứng chỉ chủ thể phù hợp với mục đích.
3. Xác định vai trò của bên đang gửi CertificateVerify.
4. Tái tạo transcript hash từ các thông điệp handshake đã nhận theo đúng quy tắc TLS.
5. Tạo lại đầu vào chữ ký với đúng chuỗi ngữ cảnh và byte phân cách.
6. Xác minh chữ ký bằng khóa công khai trong chứng chỉ.
7. Từ chối nếu chữ ký sai, signature scheme không được phép hoặc thông điệp xuất hiện sai vị trí.
8. Tiếp tục kiểm tra Finished và các điều kiện hoàn tất handshake.

Hai bên không cần chia sẻ khóa riêng. Bên xác minh chỉ cần khóa công khai đã được liên kết đáng tin cậy với danh tính qua chứng chỉ và chính sách.

## 6. Signature scheme và tính tương thích của khóa

TLS 1.3 thương lượng các signature scheme mà hai bên hỗ trợ. CertificateVerify phải sử dụng một scheme được phép và tương thích với khóa công khai trong chứng chỉ. Việc chứng chỉ có chữ ký CA hợp lệ không có nghĩa mọi thuật toán ký đều được phép dùng cho CertificateVerify.

Các điểm cần kiểm tra:

- Signature scheme được chọn có nằm trong tập thuật toán được thương lượng và chính sách chấp nhận không?
- Loại khóa công khai trong chứng chỉ có tương thích với scheme không?
- Tham số và kích thước khóa có đáp ứng mức an toàn yêu cầu không?
- Thuật toán có bị cấm hoặc đã bị suy giảm mức tin cậy không?
- Bên ký có thực sự dùng khóa riêng tương ứng với khóa công khai trong chứng chỉ không?

Ví dụ, chứng chỉ chứa khóa ECDSA không thể được dùng như thể nó là khóa RSA chỉ vì hai bên đều hỗ trợ một thuật toán chữ ký nào đó. Tương tự, một khóa có thể hợp lệ về mặt cấu trúc nhưng không đạt chính sách về kích thước hoặc tham số.

### Chữ ký của chứng chỉ và chữ ký CertificateVerify khác nhau

Chữ ký CA trên chứng chỉ bảo vệ nội dung chứng chỉ và xác nhận CA phát hành theo chính sách. Chữ ký CertificateVerify được tạo bởi chủ thể để chứng minh quyền sử dụng khóa riêng trong phiên handshake. Hai chữ ký có thể dùng thuật toán khác nhau và được xác minh bằng các khóa khác nhau:

| Chữ ký | Ai tạo? | Dữ liệu được ký | Khóa dùng để xác minh |
|---|---|---|---|
| Chữ ký chứng chỉ | CA phát hành | Nội dung chứng chỉ | Khóa công khai của CA phát hành |
| CertificateVerify | Máy chủ hoặc client đang chứng minh danh tính | Đầu vào chứa transcript hash và chuỗi ngữ cảnh | Khóa công khai của chủ thể trong chứng chỉ |

Không được nhầm việc xác minh chữ ký CA với việc xác minh CertificateVerify. Thành công ở bước đầu không thay thế bước thứ hai.

## 7. CertificateVerify và Finished: hai bằng chứng khác nhau

Trong TLS 1.3, CertificateVerify và Finished xuất hiện gần nhau trong luồng handshake nhưng có mục đích khác nhau.

**CertificateVerify** là chữ ký số được tạo bằng khóa riêng tương ứng với chứng chỉ. Nó chứng minh bên gửi có khả năng sử dụng khóa riêng và ràng buộc bằng chứng đó với transcript handshake.

**Finished** là thông điệp xác thực bắt tay được tạo bằng khóa xác thực dẫn xuất từ bí mật handshake. Nó dùng khóa MAC (finished key) để tạo giá trị xác thực trên transcript. Finished xác nhận tính toàn vẹn của quá trình bắt tay và việc bên gửi có các bí mật phiên cần thiết theo key schedule.

| Thuộc tính | CertificateVerify | Finished |
|---|---|---|
| Loại bằng chứng | Chữ ký số | Mã xác thực thông điệp dựa trên khóa phiên |
| Khóa tạo | Khóa riêng của chủ thể trong chứng chỉ | Finished key dẫn xuất từ bí mật handshake |
| Khóa kiểm tra | Khóa công khai trong chứng chỉ | Finished key tương ứng của phiên |
| Điều được chứng minh | Quyền sử dụng khóa riêng và liên kết với transcript | Khả năng xác thực transcript bằng bí mật handshake và tính toàn vẹn bắt tay |
| Phụ thuộc chứng chỉ? | Có trong xác thực bằng chứng chỉ | Không trực tiếp; dùng khóa dẫn xuất của phiên |

Nếu CertificateVerify hợp lệ nhưng Finished sai, handshake vẫn không được coi là hoàn tất. Nếu Finished hợp lệ trong một phương thức xác thực khác, điều đó cũng không tự chứng minh danh tính bằng chứng chỉ. TLS cần kiểm tra cả các thông điệp mà luồng xác thực yêu cầu.

## 8. CertificateVerify chống việc chuyển chữ ký giữa các phiên như thế nào?

Transcript hash thay đổi theo thông điệp bắt tay. Hai phiên TLS thường có ClientHello, ServerHello, giá trị ngẫu nhiên, tham số trao đổi khóa, phần mở rộng hoặc chứng chỉ khác nhau. Vì CertificateVerify ký transcript hash, chữ ký tạo cho một phiên không thể được chuyển sang phiên khác có transcript khác mà vẫn xác minh thành công.

Chuỗi ngữ cảnh còn phân biệt vai trò máy chủ và client. Điều này ngăn việc dùng chữ ký của một vai trò làm bằng chứng cho vai trò còn lại trong cùng một cấu trúc giao thức.

### Ví dụ về nỗ lực phát lại

Giả sử đối thủ ghi lại một CertificateVerify hợp lệ từ phiên A. Sau đó, họ cố gắng gửi lại thông điệp đó trong phiên B. Phiên B có transcript hash khác vì có dữ liệu bắt tay mới. Bên nhận tái tạo đầu vào chữ ký từ transcript B, nên chữ ký cũ không khớp và bị từ chối.

```text
Phiên A: Transcript-Hash A -> Chữ ký A

Phiên B: Transcript-Hash B -> cần Chữ ký B

Gửi Chữ ký A vào phiên B
          |
          v
Xác minh Chữ ký A trên Transcript-Hash B
          |
          v
Không khớp -> từ chối
```

Khả năng chống phát lại dựa trên việc transcript được tạo đúng và chứa các giá trị mới theo giao thức. Nếu một triển khai tự bỏ thông điệp khỏi transcript, dùng lại trạng thái không đúng cách hoặc xác minh trên dữ liệu khác với dữ liệu đã thương lượng, bảo vệ này có thể bị suy yếu.

### Transcript binding không thay thế mọi cơ chế chống phát lại

CertificateVerify gắn chữ ký với handshake. Nó không thay thế nonce, số thứ tự hoặc kiểm tra chống phát lại ở tầng ứng dụng đối với các giao dịch có thể được gửi lại sau khi handshake hoàn tất. Nếu một thông điệp ứng dụng được ký riêng và có thể được sử dụng ngoài phiên TLS, thông điệp đó cần cơ chế ràng buộc ngữ cảnh phù hợp với giao thức ứng dụng.

## 9. CertificateVerify trong TLS 1.2 và TLS 1.3

Tên CertificateVerify xuất hiện ở cả TLS 1.2 và TLS 1.3, nhưng vai trò và cấu trúc transcript không hoàn toàn giống nhau. Không nên lấy cách xây dựng chữ ký của một phiên bản áp dụng cho phiên bản còn lại.

### TLS 1.3

Trong TLS 1.3, CertificateVerify được dùng để chứng minh quyền sử dụng khóa riêng của bên gửi chứng chỉ, bao gồm máy chủ và client khi client authentication được yêu cầu. Chữ ký bao phủ transcript hash theo cấu trúc đầu vào có phần đệm và chuỗi ngữ cảnh riêng cho vai trò. Sau đó, Finished xác thực tiếp transcript bằng khóa dẫn xuất của handshake.

### TLS 1.2

Trong TLS 1.2, thông điệp CertificateVerify chủ yếu xuất hiện trong xác thực client bằng chứng chỉ có khả năng ký. Client ký dữ liệu handshake trước đó theo cấu trúc và thuật toán được phiên bản TLS 1.2 quy định. Với xác thực máy chủ dùng các bộ mã trao đổi khóa tạm thời như DHE hoặc ECDHE, máy chủ thường chứng minh quyền kiểm soát khóa chứng chỉ bằng chữ ký trên tham số trao đổi khóa trong ServerKeyExchange. Với một số kiểu trao đổi khóa khác, cơ chế chứng minh khóa của máy chủ có thể khác.

Vì vậy, không nên diễn giải rằng TLS 1.2 và TLS 1.3 luôn dùng CertificateVerify theo cùng vị trí, cùng dữ liệu ký hoặc cùng vai trò. Khi phân tích một kết nối, cần xác định phiên bản TLS và bộ mã đã thương lượng trước khi kết luận thông điệp nào cung cấp bằng chứng khóa.

## 10. CertificateVerify không tự xác minh danh tính hoặc cấp quyền

Một chữ ký CertificateVerify hợp lệ cho biết bên gửi có thể sử dụng khóa riêng tương ứng với khóa công khai trong chứng chỉ và đã ký đúng dữ liệu bắt tay theo vai trò. Nó không tự chứng minh mọi thuộc tính khác đều đúng.

Bên xác thực vẫn cần:

- Xác minh đường dẫn chứng chỉ đến trust anchor được chấp nhận.
- Kiểm tra thời hạn, trạng thái thu hồi, thuật toán và các phần mở rộng.
- So khớp SAN hoặc thuộc tính định danh với mục tiêu xác thực.
- Kiểm tra chứng chỉ được phép dùng cho xác thực máy chủ hoặc client theo chính sách.
- Ánh xạ danh tính client vào tài khoản, thiết bị hoặc workload có thẩm quyền.
- Kiểm tra trạng thái tài khoản hoặc chủ thể nếu chính sách yêu cầu.
- Đánh giá quyền đối với tài nguyên và hành động sau khi xác thực.

Ví dụ, máy chủ có thể trình chứng chỉ do CA tin cậy phát hành và tạo CertificateVerify hợp lệ. Nếu SAN không chứa tên máy chủ mà client đang truy cập, client vẫn phải từ chối. Tương tự, client có thể chứng minh quyền sử dụng khóa riêng nhưng tài khoản tương ứng đã bị khóa; máy chủ không nên cấp quyền chỉ dựa trên chữ ký.

## 11. Lỗi xác minh thường gặp

| Lỗi | Nguyên nhân có thể | Kết quả hoặc hướng xử lý |
|---|---|---|
| Chữ ký CertificateVerify không hợp lệ | Dùng sai khóa, dữ liệu transcript sai hoặc chữ ký bị thay đổi | Từ chối handshake và điều tra cặp khóa, transcript, thông điệp |
| Không có chứng chỉ phù hợp | Client không gửi chứng chỉ hoặc không có chứng chỉ theo yêu cầu | Xử lý theo chính sách client authentication; không giả định đã xác thực bằng chứng chỉ |
| Signature scheme không được chấp nhận | Scheme không nằm trong tập đã thương lượng hoặc vi phạm chính sách | Từ chối, kiểm tra khả năng tương thích và cấu hình thuật toán |
| Khóa trong chứng chỉ không tương thích | Loại khóa không hỗ trợ scheme đã chọn | Chọn cấu hình hợp lệ theo tiêu chuẩn; không hạ cấp tùy tiện |
| Transcript không đồng nhất | Bỏ sót, đổi thứ tự hoặc xử lý sai thông điệp handshake | Từ chối và kiểm tra cách xây dựng transcript |
| Sai chuỗi ngữ cảnh | Nhầm vai trò client/server hoặc tạo đầu vào sai | Chữ ký không xác minh; kiểm tra vai trò và định dạng TLS 1.3 |
| Chứng chỉ hợp lệ nhưng sai tên | Chỉ kiểm tra CA mà không so khớp danh tính mục tiêu | Từ chối vì danh tính không khớp |
| CertificateVerify hợp lệ nhưng Finished sai | Lỗi hoặc tấn công ở xác thực transcript/khóa phiên | Không hoàn tất handshake |
| Dùng logic TLS 1.2 cho TLS 1.3 | Giả định vị trí và dữ liệu ký giống nhau | Triển khai theo đúng phiên bản đã thương lượng |
| Khóa riêng bị lạm dụng qua giao diện ký | Ứng dụng hoặc phiên có quyền gọi khóa bị chiếm quyền | Thu hồi quyền gọi, điều tra chữ ký và thay khóa nếu cần |

Không nên khắc phục lỗi CertificateVerify bằng cách bỏ qua xác minh chữ ký, chấp nhận mọi signature scheme hoặc tắt kiểm tra chứng chỉ. Các biện pháp đó loại bỏ chính bằng chứng mà TLS cần để xác thực.

## 12. Khóa riêng được giữ trong phần cứng hoặc kho khóa

Khóa riêng dùng để tạo CertificateVerify không nhất thiết phải được xuất vào bộ nhớ của thành phần TLS. Nó có thể được giữ trong thiết bị bảo mật hoặc kho khóa được kiểm soát; thành phần giao thức gửi yêu cầu ký transcript hash và nhận chữ ký.

Cách này giúp giảm nguy cơ lộ vật liệu khóa, nhưng vẫn cần kiểm soát quyền sử dụng. Nếu tiến trình TLS hoặc dịch vụ được phép gọi khóa bị chiếm quyền, đối thủ có thể cố gắng yêu cầu thiết bị ký dữ liệu. Chính sách cần giới hạn danh tính người gọi, mục đích, thuật toán và ngữ cảnh sử dụng; đồng thời giám sát các yêu cầu bất thường.

### Những điểm cần bảo vệ

- Khóa riêng được tạo và giữ trong miền bảo vệ phù hợp.
- Chỉ thành phần được phép mới có thể yêu cầu thao tác ký.
- Thành phần gọi phải xác minh đúng transcript và vai trò trước khi gửi yêu cầu.
- Giao diện ký không được biến thành công cụ ký dữ liệu tùy ý cho một tiến trình không đáng tin.
- Việc sử dụng khóa cần có nhật ký phù hợp nhưng không làm lộ khóa hoặc bí mật phiên.
- Khi phát hiện lạm dụng, có thể thu hồi quyền gọi và xử lý chứng chỉ/khóa theo quy trình sự cố.

Phần cứng bảo vệ khóa là một lớp phòng vệ. Nó không thay thế xác minh CertificateVerify ở bên nhận và không bảo đảm rằng mọi yêu cầu ký đều phản ánh ý định hợp lệ của chủ thể.

## 13. Ràng buộc CertificateVerify với các lớp xác thực khác

Một phiên TLS an toàn là kết quả của nhiều cơ chế phối hợp:

1. **Thương lượng giao thức:** hai bên thống nhất phiên bản, bộ mã, nhóm trao đổi khóa và các tham số được phép.
2. **Xác minh chứng chỉ:** bên nhận kiểm tra chuỗi CA, mục đích, thời hạn và trạng thái.
3. **Xác minh danh tính:** bên nhận kiểm tra tên máy chủ hoặc định danh client mong đợi.
4. **CertificateVerify:** bên gửi chứng minh quyền sử dụng khóa riêng và ràng buộc chữ ký với transcript.
5. **Finished:** hai bên xác thực transcript bằng bí mật handshake.
6. **Cấp quyền:** ứng dụng quyết định danh tính đã xác thực được phép thực hiện hành động nào.

Các bước có thể được thực hiện theo thứ tự cụ thể của giao thức và vai trò, nhưng không nên gộp chúng thành một kết luận duy nhất. Chữ ký CertificateVerify không thay thế kiểm tra trust chain; Finished không thay thế chữ ký chứng minh khóa riêng; và xác thực TLS không tự quyết định quyền nghiệp vụ.

## 14. Kiểm thử CertificateVerify

Kiểm thử cần chứng minh rằng chữ ký được tạo và xác minh trên đúng transcript, đúng vai trò và đúng khóa. Nên kiểm tra cả luồng hợp lệ lẫn các tình huống bị thay đổi hoặc không tương thích.

| Trường hợp kiểm thử | Kết quả mong đợi |
|---|---|
| Chứng chỉ hợp lệ, đúng tên, khóa riêng tương ứng và transcript đúng | CertificateVerify được xác minh thành công |
| Dùng chứng chỉ hợp lệ nhưng không có khóa riêng tương ứng | Không thể tạo chữ ký hợp lệ; handshake thất bại |
| Thay một thông điệp handshake trước CertificateVerify | Transcript hash thay đổi; chữ ký không xác minh |
| Phát lại CertificateVerify từ phiên khác | Transcript khác; chữ ký bị từ chối |
| Dùng context string của server cho client hoặc ngược lại | Đầu vào chữ ký sai; xác minh thất bại |
| Chọn signature scheme không được thương lượng | Từ chối handshake |
| Khóa công khai không tương thích với scheme | Từ chối; không tự động hạ cấp |
| Chuỗi CA không hợp lệ nhưng chữ ký CertificateVerify đúng | Từ chối vì chứng chỉ không được tin cậy |
| Chuỗi hợp lệ nhưng SAN sai tên đích | Từ chối vì danh tính không khớp |
| CertificateVerify hợp lệ nhưng Finished sai | Không hoàn tất handshake |
| Client không gửi chứng chỉ khi bị yêu cầu | Xử lý theo chính sách client authentication; không coi là xác thực chứng chỉ thành công |
| Tài khoản client đã bị vô hiệu hóa | Từ chối hoặc hạn chế theo chính sách trạng thái danh tính |
| Khóa được giữ trong phần cứng | Có thể ký qua giao diện được phép mà không xuất khóa thô |
| Tiến trình không được phép yêu cầu ký | Giao diện khóa từ chối thao tác |

### Kiểm thử transcript

Một bài kiểm thử có giá trị là tạo một handshake hợp lệ trong môi trường thử nghiệm, sau đó thay đổi một thông điệp đã thuộc transcript trước khi xác minh CertificateVerify. Bên nhận phải tái tạo transcript từ dữ liệu nhận được và từ chối chữ ký không còn khớp. Có thể kiểm tra riêng trường hợp thay đổi vai trò, thứ tự thông điệp hoặc dữ liệu thương lượng.

Các thử nghiệm cần dùng chứng chỉ, khóa và môi trường thử nghiệm. Không sửa hoặc phát lại thông điệp trong kết nối sản xuất để kiểm tra cơ chế xác thực.

## 15. Quy trình chẩn đoán khi CertificateVerify thất bại

Khi handshake thất bại tại CertificateVerify, cần xác định lớp nào không khớp trước khi thay đổi cấu hình:

1. Xác nhận phiên bản TLS đã thương lượng.
2. Kiểm tra đúng chứng chỉ chủ thể được dùng cho vai trò đang xác thực.
3. Xác minh chứng chỉ có khóa công khai tương thích với signature scheme đã chọn.
4. Kiểm tra tập signature scheme hai bên đã thương lượng và chính sách thuật toán.
5. Xác nhận thành phần ký đang sử dụng đúng khóa riêng tương ứng.
6. Kiểm tra transcript được tạo từ đúng thông điệp và đúng thứ tự theo phiên bản TLS.
7. Với TLS 1.3, kiểm tra đúng chuỗi ngữ cảnh client/server, phần đệm và byte phân cách.
8. Xác nhận chữ ký được xác minh trên transcript trước CertificateVerify theo quy tắc giao thức.
9. Kiểm tra riêng Finished và các bước xác minh chứng chỉ/danh tính.
10. Ghi nhận mã lỗi, phiên bản, scheme và dấu vết cần thiết mà không ghi khóa riêng hoặc bí mật handshake.

Không nên kết luận rằng khóa riêng bị hỏng chỉ từ một lỗi chữ ký. Nguyên nhân có thể là chứng chỉ và khóa bị ghép sai, scheme không tương thích, transcript không đồng nhất hoặc logic phiên bản sai. Chẩn đoán theo từng lớp giúp tránh nới lỏng bảo mật để che một lỗi triển khai.

## 16. Bảng kiểm triển khai

Trước khi dựa vào CertificateVerify cho xác thực bằng chứng chỉ, hãy xác nhận:

1. Phiên bản TLS và luồng xác thực được xác định rõ.
2. Chứng chỉ được xác minh về chuỗi, thời hạn, mục đích và trạng thái.
3. Danh tính trong chứng chỉ khớp với tên hoặc chủ thể mong đợi.
4. Khóa riêng tương ứng được bảo vệ và chỉ được dùng bởi thành phần có thẩm quyền.
5. Signature scheme tương thích với khóa và nằm trong chính sách được phép.
6. Transcript hash được tạo theo đúng quy tắc phiên bản TLS.
7. Với TLS 1.3, phần đệm, context string theo vai trò và byte phân cách được xử lý chính xác.
8. Bên xác minh tái tạo transcript từ các thông điệp đã nhận, không tin giá trị do bên gửi tự khai.
9. CertificateVerify được kiểm tra ở đúng vị trí trong handshake.
10. Finished được xác minh riêng trước khi hoàn tất handshake.
11. Client authentication được xử lý rõ nếu chứng chỉ client là tùy chọn hoặc không được gửi.
12. Trạng thái tài khoản và quyền nghiệp vụ được đánh giá sau xác thực khi cần.
13. Có kiểm thử phát lại, sửa transcript, sai vai trò, sai khóa và scheme không được phép.
14. Log chẩn đoán không tiết lộ khóa riêng, bí mật handshake hoặc dữ liệu nhạy cảm không cần thiết.

## 17. Những điều cần ghi nhớ

Chứng chỉ công khai không chứng minh người gửi đang kiểm soát khóa riêng. CertificateVerify cung cấp bằng chứng bằng chữ ký tạo từ khóa riêng tương ứng với chứng chỉ. Trong TLS 1.3, chữ ký được tạo trên đầu vào gồm phần đệm cố định, chuỗi ngữ cảnh phân biệt vai trò và transcript hash của handshake hiện tại.

Transcript binding làm cho chữ ký gắn với đúng phiên và các thông điệp đã thương lượng. Chuỗi ngữ cảnh phân biệt chữ ký máy chủ với chữ ký client. Bên xác minh phải tái tạo chính xác transcript, chọn đúng khóa công khai và signature scheme, rồi kiểm tra chữ ký. Chữ ký CA trên chứng chỉ và chữ ký CertificateVerify là hai bằng chứng khác nhau.

CertificateVerify cũng khác Finished: CertificateVerify chứng minh quyền sử dụng khóa riêng trong chứng chỉ; Finished xác thực transcript bằng bí mật handshake. Cả hai đều cần thiết theo luồng TLS 1.3 tương ứng. Cuối cùng, chữ ký hợp lệ không thay thế xác minh chuỗi CA, so khớp danh tính, kiểm tra trạng thái tài khoản hoặc cấp quyền. Khi tách rõ các lớp này, hệ thống có thể xác định đúng bên đang kết nối và giảm nguy cơ chứng chỉ bị sao chép hoặc chữ ký bị chuyển sang phiên khác.
