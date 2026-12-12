# Lựa chọn thuật toán, độ dài khóa và khả năng chuyển đổi thuật toán

Một hệ thống bảo mật có thể dùng nhiều thuật toán mật mã cho các mục tiêu khác nhau: mã hóa dữ liệu, xác thực thông điệp, tạo chữ ký số, thiết lập khóa phiên và dẫn xuất khóa. Chọn thuật toán đúng cần dựa trên mục tiêu bảo vệ, mức độ rủi ro, thời gian cần bảo vệ dữ liệu, yêu cầu tương thích và khả năng vận hành. Độ dài khóa là một yếu tố quan trọng, nhưng không thể dùng riêng con số này để đánh giá độ an toàn của mọi thuật toán.

Khả năng chuyển đổi thuật toán (cryptographic agility) là năng lực thay thế thuật toán, tham số và khóa khi tiêu chuẩn thay đổi hoặc khi phát hiện điểm yếu. Một hệ thống có khả năng chuyển đổi tốt có thể nâng cấp có kiểm soát, theo dõi những nơi còn dùng thuật toán cũ và loại bỏ chúng theo lộ trình. Đây là yêu cầu thiết kế và quản trị trong suốt vòng đời hệ thống, không phải một thao tác khẩn cấp chỉ thực hiện khi thuật toán đã bị phá vỡ.

Bài học trình bày các nguyên tắc bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Bắt đầu từ mục tiêu bảo mật

Trước khi chọn thuật toán, cần xác định hệ thống muốn đạt mục tiêu nào. Những mục tiêu khác nhau cần các loại cơ chế khác nhau:

| Mục tiêu | Cơ chế mật mã thường dùng | Điều cần bảo đảm |
| --- | --- | --- |
| Bí mật dữ liệu | Mã hóa đối xứng hoặc cơ chế mã hóa khóa công khai trong trường hợp phù hợp | Người không có quyền không thể đọc nội dung. |
| Toàn vẹn và xác thực thông điệp | MAC hoặc chữ ký số | Có thể phát hiện sửa đổi và xác minh nguồn gốc theo mô hình tin cậy. |
| Xác thực danh tính | Chữ ký số, chứng chỉ số và giao thức xác thực | Bên giao tiếp chứng minh kiểm soát khóa tương ứng với danh tính đã được xác minh. |
| Thiết lập khóa phiên | Cơ chế thỏa thuận hoặc đóng gói khóa | Các bên tạo được bí mật chung an toàn để bảo vệ phiên. |
| Dẫn xuất khóa | Hàm dẫn xuất khóa (KDF) | Tạo khóa có mục đích rõ ràng từ vật liệu đầu vào phù hợp. |
| Lưu trữ mật khẩu | KDF chuyên dụng cho mật khẩu | Làm cho việc đoán mật khẩu hàng loạt tốn kém về thời gian hoặc tài nguyên. |

Không nên dùng một thuật toán cho mọi mục tiêu. Hàm băm mật mã thông thường không thay thế mã hóa vì nó không được thiết kế để khôi phục dữ liệu. Chữ ký số không thay thế cơ chế mã hóa để giữ bí mật. Mã hóa không tự xác thực người gửi nếu không kết hợp với cơ chế xác thực phù hợp.

Một câu hỏi hữu ích là: nếu dữ liệu bị đọc, sửa đổi, giả mạo hoặc bị lộ khóa thì hậu quả là gì? Câu trả lời giúp xác định mức bảo vệ, thời gian cần bảo vệ và khả năng chấp nhận rủi ro.

## 2. Chọn đúng nhóm thuật toán

### 2.1. Mã hóa đối xứng

Mã hóa đối xứng dùng cùng một khóa bí mật để mã hóa và giải mã. Nhóm này phù hợp để bảo vệ lượng dữ liệu lớn vì thường có hiệu năng tốt. Các thuật toán phổ biến gồm AES và ChaCha20; trong thực tế, nên ưu tiên chế độ mã hóa có xác thực (Authenticated Encryption with Associated Data - AEAD), chẳng hạn AES-GCM hoặc ChaCha20-Poly1305, khi phù hợp với giao thức và chính sách.

AEAD vừa bảo vệ bí mật vừa kiểm tra tính toàn vẹn của dữ liệu mã hóa và có thể xác thực thêm dữ liệu liên kết không mã hóa. Người nhận phải kiểm tra kết quả xác thực trước khi sử dụng nội dung giải mã. Chỉ giải mã mà bỏ qua xác thực có thể khiến dữ liệu bị sửa đổi mà không được phát hiện.

Không phải mọi chế độ mã hóa đều có cùng đặc tính. Ví dụ, chế độ ECB làm lộ mẫu lặp trong dữ liệu và không phù hợp cho hầu hết mục đích mã hóa thông thường. Một số chế độ khác không tự cung cấp xác thực. Cần chọn đúng chế độ và tuân thủ yêu cầu về nonce hoặc IV của thuật toán; với AES-GCM và ChaCha20-Poly1305, việc tái sử dụng nonce với cùng khóa có thể làm suy giảm nghiêm trọng an toàn.

### 2.2. Mật mã khóa công khai

Mật mã khóa công khai dùng cặp khóa riêng và khóa công khai. Các thuật toán trong nhóm này có thể phục vụ những chức năng khác nhau:

- Chữ ký số dùng để xác minh nguồn gốc và tính toàn vẹn của dữ liệu đã ký.
- Cơ chế thỏa thuận khóa giúp các bên thiết lập bí mật chung mà không cần gửi trực tiếp bí mật đó qua kênh.
- Cơ chế mã hóa khóa công khai có thể bảo vệ một lượng dữ liệu nhỏ hoặc khóa phiên theo thiết kế cụ thể.

RSA, các cơ chế dựa trên đường cong elliptic và các thuật toán chữ ký hiện đại có đặc tính, tham số và phạm vi sử dụng khác nhau. Không nên chọn chỉ vì một thuật toán phổ biến hoặc có tên quen thuộc. Cần kiểm tra thuật toán có được chuẩn và chính sách hiện hành chấp nhận cho đúng mục đích hay không.

Trong các giao thức bảo mật hiện đại, dữ liệu lớn thường được bảo vệ bằng mã hóa đối xứng; mật mã khóa công khai hỗ trợ xác thực hoặc thiết lập khóa. Cách kết hợp này tận dụng ưu điểm của từng nhóm.

### 2.3. Hàm băm, MAC và KDF

Hàm băm mật mã biến dữ liệu có độ dài tùy ý thành giá trị có độ dài cố định. Hàm băm không dùng khóa thường được sử dụng để tạo dấu vân tay dữ liệu, làm thành phần trong chữ ký hoặc làm nền cho các cơ chế khác. SHA-256, SHA-384 và SHA-512 thuộc họ SHA-2; SHA-3 là một họ chuẩn khác.

Nếu cần xác thực thông điệp bằng một bí mật chung, có thể dùng MAC như HMAC hoặc cơ chế xác thực được tích hợp trong AEAD. Hàm băm không khóa đơn thuần không chứng minh ai tạo dữ liệu, vì bất kỳ ai cũng có thể tính lại giá trị băm sau khi sửa nội dung.

KDF tạo khóa dẫn xuất từ vật liệu đầu vào. KDF phục vụ giao thức và quản lý khóa khác với KDF chuyên dụng để lưu mật khẩu. Mật khẩu thường có entropy thấp và dễ bị đoán; vì vậy cần KDF chậm hoặc tiêu tốn tài nguyên như Argon2id, scrypt, bcrypt hoặc PBKDF2 theo chính sách và môi trường được chấp nhận. Không nên lưu mật khẩu bằng cách chỉ băm nhanh một lần bằng SHA-256.

## 3. Hiểu đúng độ dài khóa và mức an toàn

Độ dài khóa là số bit của khóa hoặc tham số khóa được biểu diễn. Với một thuật toán nhất định, độ dài khóa có thể ảnh hưởng đến chi phí tìm kiếm vét cạn. Tuy nhiên, mức an toàn thực tế còn phụ thuộc vào cấu trúc toán học của thuật toán, cách triển khai, tham số, chất lượng nguồn ngẫu nhiên, giao thức và cách quản lý khóa.

**Không thể so sánh trực tiếp số bit khóa giữa các họ thuật toán.** Khóa đối xứng 256 bit, khóa RSA 256 bit và khóa đường cong elliptic 256 bit không mang cùng mức an toàn. Các thuật toán có cấu trúc toán học và cách tấn công khác nhau.

Một số mốc cổ điển thường dùng để hình dung mức an toàn tương đương trong mô hình tính toán cổ điển:

| Cơ chế hoặc tham số | Mức an toàn cổ điển xấp xỉ | Ghi chú |
| --- | --- | --- |
| AES-128 | 128 bit | Khóa đối xứng 128 bit. |
| AES-256 | 256 bit | Khóa đối xứng 256 bit; cung cấp biên an toàn lớn hơn trước tìm kiếm vét cạn. |
| RSA-2048 | Khoảng 112 bit | Mức tương đương ước tính; phụ thuộc giả định và hướng dẫn hiện hành. |
| RSA-3072 | Khoảng 128 bit | Thường được dùng làm mốc tương đương 128 bit trong đánh giá cổ điển. |
| Đường cong elliptic cỡ 256 bit, ví dụ P-256 | Khoảng 128 bit | Kích thước biểu diễn khóa không bằng mức an toàn bit. |
| SHA-256 | Khoảng 128 bit chống va chạm; khoảng 256 bit chống tìm tiền ảnh lý tưởng | Mức an toàn phụ thuộc loại tấn công đang xét. |

Các con số trong bảng là mốc tham khảo để hiểu sự khác biệt, không phải danh sách cấu hình áp dụng cho mọi hệ thống. Quyết định triển khai phải theo tiêu chuẩn, khuyến nghị mật mã và yêu cầu quản lý rủi ro hiện hành tại thời điểm sử dụng. Không nên tự kéo dài khóa hoặc thay đổi tham số tùy tiện nếu thuật toán không hỗ trợ cách cấu hình đó.

### 3.1. Độ dài khóa không phải yếu tố duy nhất

Một khóa dài không thể cứu một thuật toán có cấu trúc yếu, một chế độ dùng sai hoặc một khóa bị lộ. Ví dụ:

- Khóa AES mạnh nhưng nonce bị tái sử dụng trong chế độ yêu cầu nonce duy nhất có thể làm hỏng bảo đảm an toàn.
- Khóa riêng được bảo vệ bằng mật khẩu yếu hoặc lưu ở nơi nhiều người có thể đọc vẫn có nguy cơ bị chiếm đoạt.
- Chữ ký số dùng thuật toán lỗi thời vẫn có thể không an toàn dù khóa có vẻ dài.
- Một giao thức có thể bị tấn công qua xác thực, quản lý phiên hoặc thương lượng thuật toán dù primitive mật mã riêng lẻ còn an toàn.

Do đó, đánh giá cần xem xét toàn bộ hệ thống: thuật toán, tham số, giao thức, nguồn ngẫu nhiên, triển khai, quản lý khóa và quy trình vận hành.

## 4. Tiêu chí lựa chọn thuật toán và tham số

Một quyết định lựa chọn nên xem xét đồng thời các tiêu chí sau:

1. **Mục tiêu và mô hình đe dọa:** cần bí mật, toàn vẹn, xác thực hay nhiều mục tiêu? Đối thủ có năng lực và quyền truy cập nào?
2. **Mức an toàn cần đạt:** dữ liệu có nhạy cảm đến đâu, và hậu quả khi bị giải mã hoặc giả mạo là gì?
3. **Thời gian bảo vệ:** dữ liệu cần được bảo vệ trong vài giờ, nhiều năm hay nhiều thập kỷ? Dữ liệu có thể bị thu thập hôm nay để giải mã trong tương lai không?
4. **Chuẩn và chính sách:** thuật toán, tham số và cách dùng có nằm trong tiêu chuẩn được tổ chức hoặc cơ quan quản lý chấp nhận không?
5. **Hiệu năng và tài nguyên:** chi phí tính toán, bộ nhớ, băng thông, năng lượng và độ trễ có phù hợp không?
6. **Khả năng tương thích:** các bên giao tiếp có hỗ trợ cùng thuật toán, định dạng chứng chỉ, tham số và quy trình chuyển đổi không?
7. **Độ trưởng thành và khả năng kiểm chứng:** thuật toán có được phân tích rộng rãi, triển khai đáng tin cậy và có hướng dẫn sử dụng rõ ràng không?
8. **Vòng đời khóa:** việc sinh, phân phối, lưu trữ, luân chuyển, sao lưu và thu hồi khóa có thể được quản lý an toàn không?

Trong thực tế, cần chọn bộ thuật toán và tham số theo chính sách được phê duyệt. Không tự thiết kế thuật toán mật mã, không tự kết hợp các primitive theo cách chưa được phân tích, và không chọn một thuật toán chỉ vì nó mới hoặc có hiệu năng cao.

## 5. Thời hạn bảo vệ dữ liệu và thời hạn sử dụng khóa

Hai khoảng thời gian cần được phân biệt:

- **Thời gian cần bảo vệ dữ liệu:** khoảng thời gian thông tin vẫn phải giữ bí mật hoặc toàn vẹn. Một hồ sơ nhạy cảm có thể cần bảo vệ lâu hơn vòng đời của một khóa cụ thể.
- **Thời hạn sử dụng khóa (cryptoperiod):** khoảng thời gian một khóa được phép dùng cho một mục đích. Khóa có thể cần luân chuyển sớm hơn thời gian dữ liệu cần bảo vệ.

Ví dụ, dữ liệu được mã hóa hôm nay có thể phải giữ bí mật trong mười năm. Nếu thuật toán hoặc khóa có nguy cơ không còn phù hợp trong thời gian đó, tổ chức cần lập kế hoạch bảo vệ dữ liệu dài hạn, bao gồm khả năng giải mã và mã hóa lại bằng cơ chế mới khi cần. Việc chỉ kiểm tra thuật toán tại thời điểm triển khai là chưa đủ.

Cryptoperiod cần dựa trên mức nhạy cảm, lượng dữ liệu được bảo vệ, mức độ sử dụng khóa, khả năng lộ khóa, yêu cầu tuân thủ và khả năng thu hồi. Luân chuyển quá thường xuyên có thể tạo gánh nặng vận hành và tăng nguy cơ lỗi; luân chuyển quá chậm làm tăng thời gian tác động nếu khóa bị lộ. Cần có chính sách được ghi nhận và giám sát.

## 6. Thuật toán suy yếu và tín hiệu cần chuyển đổi

Một thuật toán có thể phải được thay thế vì nhiều lý do:

- Có phương pháp tấn công mới làm giảm mức an toàn ước tính.
- Kích thước khóa không còn đáp ứng khuyến nghị hoặc thời gian bảo vệ dự kiến.
- Primitive hoặc chế độ có lỗi thiết kế, lỗi triển khai phổ biến hoặc rủi ro cấu hình khó kiểm soát.
- Tiêu chuẩn hoặc cơ quan quản lý loại bỏ thuật toán khỏi danh sách được chấp nhận.
- Một nền tảng hoặc đối tác không còn hỗ trợ thuật toán, khiến việc duy trì tương thích trở nên khó khăn.
- Mô hình đe dọa thay đổi, chẳng hạn xuất hiện yêu cầu chuẩn bị cho năng lực tính toán lượng tử trong tương lai.

Những tín hiệu này cần được theo dõi qua tiêu chuẩn công khai, khuyến nghị chuyên môn, đánh giá bảo mật, kiểm kê tài sản mật mã và thông báo từ các bên liên quan. Không nên đợi đến khi một thuật toán bị cấm hoàn toàn mới bắt đầu xác định hệ thống nào đang sử dụng nó.

## 7. Khả năng chuyển đổi thuật toán (cryptographic agility)

Cryptographic agility là khả năng thay thế thuật toán, tham số, định dạng hoặc khóa mà không phải thiết kế lại toàn bộ hệ thống. Mục tiêu là giảm chi phí và thời gian phản ứng khi một cơ chế không còn đáp ứng yêu cầu.

Một thiết kế có khả năng chuyển đổi cần:

- **Tách chính sách khỏi logic nghiệp vụ:** chính sách quy định bộ thuật toán và tham số được chấp nhận; các thành phần sử dụng cơ chế mật mã thông qua ranh giới được kiểm soát.
- **Định danh thuật toán rõ ràng:** dữ liệu, chứng chỉ hoặc giao thức phải cho biết thuật toán và tham số theo định dạng chuẩn, không suy đoán từ độ dài dữ liệu hoặc tên tùy ý.
- **Có danh sách cho phép:** chỉ chấp nhận thuật toán và phiên bản được phê duyệt. Tránh tự động hạ cấp sang thuật toán yếu khi thương lượng thất bại.
- **Quản lý phiên bản:** có thể phân biệt cấu hình cũ và mới, kiểm tra khả năng tương thích và lên lịch loại bỏ cấu hình đã lỗi thời.
- **Hỗ trợ thay khóa và chứng chỉ:** có quy trình cấp mới, phân phối, chồng lấp thời gian chuyển đổi, thu hồi và loại bỏ khóa cũ.
- **Có khả năng quan sát:** ghi nhận thuật toán đang được sử dụng, tỷ lệ sử dụng cấu hình cũ, lỗi tương thích và thành phần chưa chuyển đổi.
- **Kiểm thử chuyển đổi:** xác nhận dữ liệu cũ vẫn được xử lý theo chính sách, dữ liệu mới dùng cấu hình mới và không có đường lui yếu ngoài dự kiến.

Khả năng chuyển đổi không có nghĩa là cho phép mọi thuật toán hoặc để các bên tự thương lượng bất kỳ cấu hình nào. Một cơ chế thương lượng không được xác thực hoặc cho phép downgrade có thể bị đối thủ ép hai bên dùng cấu hình yếu. Việc thương lượng cần được ràng buộc vào giao thức tin cậy và chính sách được phê duyệt.

## 8. Lộ trình chuyển đổi an toàn

Khi cần thay thuật toán, nên thực hiện theo lộ trình có kiểm soát:

1. **Kiểm kê:** xác định dữ liệu, giao thức, chứng chỉ, khóa, thiết bị, đối tác và dịch vụ đang dùng thuật toán cần thay thế.
2. **Đánh giá tác động:** phân loại dữ liệu theo độ nhạy cảm và thời gian cần bảo vệ; xác định rủi ro, phụ thuộc và yêu cầu tương thích.
3. **Chọn đích đến:** lựa chọn thuật toán, tham số, định dạng và chính sách mới theo tiêu chuẩn được chấp nhận.
4. **Chuẩn bị hỗ trợ:** cập nhật các bên liên quan, quy trình cấp khóa/chứng chỉ, kiểm thử và kế hoạch khôi phục có kiểm soát.
5. **Chuyển đổi:** triển khai cấu hình mới theo từng phạm vi, phát hành hoặc thay khóa khi cần, xác minh hoạt động giữa các bên.
6. **Theo dõi:** quan sát lỗi, mức sử dụng cấu hình mới và thành phần còn dùng cấu hình cũ.
7. **Loại bỏ:** vô hiệu hóa thuật toán hoặc tham số cũ theo thời hạn đã công bố; thu hồi và xử lý khóa, chứng chỉ không còn được phép sử dụng.
8. **Xác nhận hoàn tất:** kiểm tra lại toàn bộ phạm vi và cập nhật tài liệu, chính sách, kiểm kê.

Trong giai đoạn chuyển tiếp, có thể cần hỗ trợ đồng thời cấu hình cũ và mới để duy trì tương thích. Phạm vi và thời hạn hỗ trợ cũ phải được giới hạn, giám sát và có ngày kết thúc. Không để chế độ tương thích tạm thời trở thành cấu hình vĩnh viễn.

## 9. Chuẩn bị trước điện toán lượng tử

Máy tính lượng tử đủ năng lực trong tương lai có thể ảnh hưởng đáng kể đến một số thuật toán khóa công khai hiện nay. Thuật toán Shor về mặt lý thuyết có thể phá vỡ các giả định toán học nền tảng của RSA và các cơ chế dựa trên logarit rời rạc, bao gồm nhiều hệ thống đường cong elliptic. Thuật toán Grover tạo lợi thế tìm kiếm bậc hai đối với tìm kiếm vét cạn, vì vậy các thuật toán đối xứng có thể cần biên an toàn lớn hơn để duy trì mức bảo vệ mong muốn.

Rủi ro cần xem xét ngay cả khi năng lực lượng tử có liên quan chưa sẵn sàng: đối thủ có thể thu thập dữ liệu mã hóa hiện nay và tìm cách giải mã trong tương lai, thường được gọi là nguy cơ “thu thập hôm nay, giải mã sau” (harvest now, decrypt later). Dữ liệu cần giữ bí mật trong thời gian dài cần được đánh giá sớm.

Mật mã hậu lượng tử (Post-Quantum Cryptography - PQC) nghiên cứu các thuật toán được thiết kế để chống lại những kiểu tấn công lượng tử đã biết. Các tiêu chuẩn mới bao gồm ML-KEM cho cơ chế đóng gói khóa, ML-DSA và SLH-DSA cho chữ ký số. Mỗi thuật toán có kích thước khóa, chữ ký, bản mã và yêu cầu vận hành riêng; không thể so sánh chỉ bằng số bit được công bố.

Trong giai đoạn chuyển đổi, một số kiến trúc có thể sử dụng cơ chế lai (hybrid), kết hợp thành phần cổ điển và hậu lượng tử theo giao thức đã được chuẩn hóa. Cần bảo đảm cách kết hợp, xác thực và xử lý lỗi được thiết kế đúng; tự ghép hai thuật toán không tự động tạo ra một cơ chế lai an toàn. Việc lựa chọn cần dựa trên tiêu chuẩn hiện hành, đánh giá tương thích và lộ trình của tổ chức.

## 10. Những lỗi lựa chọn và chuyển đổi thường gặp

| Lỗi | Hệ quả | Cách kiểm soát |
| --- | --- | --- |
| So sánh thuật toán chỉ bằng độ dài khóa | Đánh giá sai mức an toàn giữa các họ thuật toán. | Dùng mức an toàn tương đương và khuyến nghị chuẩn cho từng họ. |
| Chọn thuật toán chỉ vì nhanh | Có thể dùng cơ chế không phù hợp mục tiêu hoặc đã suy yếu. | Đánh giá bảo mật, hiệu năng, tương thích và chính sách cùng lúc. |
| Dùng một primitive cho mọi mục tiêu | Thiếu bí mật, xác thực hoặc toàn vẹn cần thiết. | Chọn cơ chế riêng cho mã hóa, chữ ký, MAC, KDF và thiết lập khóa. |
| Bỏ qua nonce, IV hoặc tham số | Có thể làm mất bảo đảm an toàn dù khóa đủ dài. | Tuân thủ chính xác yêu cầu của thuật toán và giao thức. |
| Cho phép fallback không giới hạn | Đối thủ có thể ép dùng cấu hình yếu hơn. | Dùng allowlist, ràng buộc thương lượng và chính sách chống downgrade. |
| Không kiểm kê nơi dùng thuật toán | Bỏ sót thành phần cũ khi chuyển đổi. | Duy trì inventory và chủ sở hữu cho từng tài sản mật mã. |
| Chỉ thay thuật toán nhưng giữ khóa cũ không phù hợp | Khóa có thể không đáp ứng tham số hoặc mục đích mới. | Đánh giá và tạo lại khóa/chứng chỉ theo chính sách đích. |
| Hỗ trợ cấu hình cũ vô thời hạn | Rủi ro tồn tại lâu sau khi đã có phương án thay thế. | Đặt thời hạn, giám sát và tiêu chí loại bỏ rõ ràng. |

## 11. Danh sách kiểm tra trước khi phê duyệt

Trước khi phê duyệt một lựa chọn mật mã hoặc kế hoạch chuyển đổi, hãy xác nhận:

1. Mục tiêu bảo mật và mô hình đe dọa đã được xác định.
2. Thuật toán được chọn đúng chức năng và được tiêu chuẩn/chính sách hiện hành chấp nhận.
3. Mức an toàn tương đương và độ dài khóa phù hợp với thời gian cần bảo vệ.
4. Chế độ, nonce/IV, tham số và nguồn ngẫu nhiên được sử dụng đúng.
5. Khóa có chủ sở hữu, phạm vi sử dụng, thời hạn và quy trình vòng đời rõ ràng.
6. Các bên giao tiếp có khả năng tương thích và xác thực cấu hình đã thương lượng.
7. Có kiểm kê để nhận diện nơi đang sử dụng thuật toán và tham số cũ.
8. Kế hoạch chuyển đổi có kiểm thử, giám sát, mốc loại bỏ và phương án xử lý sự cố.
9. Dữ liệu cần bảo vệ dài hạn đã được đánh giá trước rủi ro lượng tử và nhu cầu PQC.

Lựa chọn thuật toán và độ dài khóa là quyết định dựa trên mục tiêu, thời gian bảo vệ và tiêu chuẩn được chấp nhận. Cryptographic agility giúp hệ thống tiếp tục duy trì mức bảo vệ khi thuật toán, tham số hoặc yêu cầu thay đổi. Khi có kiểm kê, chính sách rõ ràng, quy trình thay khóa và kế hoạch loại bỏ cấu hình cũ, tổ chức có thể chuyển đổi có kiểm soát mà không tạo ra khoảng trống bảo mật trong quá trình vận hành.
