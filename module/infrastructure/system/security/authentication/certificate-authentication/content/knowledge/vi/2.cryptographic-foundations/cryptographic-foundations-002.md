# Hàm băm, chữ ký số và cách phát hiện dữ liệu bị thay đổi

Khi nhận một tệp, thông điệp hoặc bản cập nhật từ hệ thống khác, người nhận cần trả lời hai câu hỏi: dữ liệu có còn nguyên vẹn như lúc được tạo hay không, và dữ liệu có thực sự đến từ nguồn mà mình tin cậy hay không. Hàm băm mật mã và chữ ký số là hai cơ chế nền tảng để trả lời các câu hỏi đó. Chứng chỉ số bổ sung thông tin để liên kết khóa công khai với một danh tính hoặc một mục đích sử dụng đã được xác nhận theo chính sách tin cậy.

Ba khái niệm này có liên quan nhưng đảm nhiệm những vai trò khác nhau. Hàm băm tạo dấu vân tay ngắn của dữ liệu. Chữ ký số cho phép kiểm tra dữ liệu có được ký bằng khóa riêng tương ứng hay không. Chứng chỉ số giúp người xác minh biết khóa công khai thuộc về danh tính nào và có được một tổ chức chứng thực đáng tin cậy xác nhận hay không. Hiểu đúng mối quan hệ này giúp phát hiện thay đổi dữ liệu, xác thực nguồn gửi và tránh nhầm lẫn giữa tính toàn vẹn, tính xác thực và tính bí mật.

Nội dung trình bày các nguyên lý bảo mật chung, không phụ thuộc vào một ngôn ngữ lập trình hay nền tảng cụ thể.

## 1. Phân biệt tính toàn vẹn, tính xác thực và tính bí mật

Một dữ liệu có thể cần một hoặc nhiều thuộc tính bảo mật. Không nên dùng một cơ chế rồi mặc định rằng mọi thuộc tính đều đã được bảo đảm.

| Thuộc tính | Câu hỏi cần trả lời | Cơ chế thường dùng |
|---|---|---|
| Tính toàn vẹn (integrity) | Dữ liệu có bị sửa đổi ngoài ý muốn hoặc trái phép không? | Hàm băm được đối chiếu với giá trị đáng tin cậy; MAC hoặc chữ ký số |
| Tính xác thực (authenticity) | Dữ liệu hoặc bên giao tiếp có đúng là nguồn đã khai báo không? | MAC, chữ ký số, chứng chỉ số và quy trình xác thực |
| Tính bí mật (confidentiality) | Người không được phép có đọc được nội dung không? | Mã hóa và quản lý khóa |
| Tính tươi mới (freshness) | Dữ liệu có phải bản mới nhất hoặc còn trong thời hạn hợp lệ không? | Nonce, số thứ tự, thời điểm, phiên bản và chính sách chống phát lại |

Ví dụ, một tệp tải về có thể có đúng nội dung theo giá trị băm đã công bố, nhưng điều đó chưa chứng minh ai đã tạo ra tệp. Nếu kẻ tấn công thay cả tệp lẫn giá trị băm được lưu cạnh nó, phép so sánh vẫn có thể thành công. Muốn xác thực nguồn, giá trị băm cần được bảo vệ bằng một cơ chế đáng tin cậy, chẳng hạn chữ ký số của nhà phát hành.

Tương tự, chữ ký số có thể xác nhận một thông điệp được ký bằng khóa riêng tương ứng, nhưng chữ ký không che giấu nội dung. Nếu cần giữ bí mật, hệ thống phải bổ sung mã hóa phù hợp. Một thông điệp đã ký cũng có thể là thông điệp cũ bị phát lại; để chống phát lại cần ràng buộc chữ ký với phiên, thời điểm, nonce hoặc số thứ tự theo yêu cầu nghiệp vụ.

## 2. Hàm băm mật mã tạo dấu vân tay dữ liệu

Hàm băm mật mã nhận đầu vào có độ dài tùy ý và tạo ra một giá trị đầu ra có độ dài cố định, thường gọi là hash, digest hoặc dấu băm.

Có thể hình dung:

`Dữ liệu đầu vào → Hàm băm mật mã → Giá trị băm`

Ví dụ, một tệp văn bản, một bản cập nhật phần mềm hoặc một thông điệp có thể được đưa qua cùng một hàm băm. Với cùng thuật toán và cùng chuỗi byte đầu vào, kết quả băm sẽ giống nhau. Chỉ cần thay đổi một byte, kết quả thường thay đổi rất lớn do hiệu ứng avalanche.

Một hàm băm mật mã được thiết kế tốt có các đặc điểm:

- **Tính xác định:** cùng đầu vào luôn cho cùng đầu ra khi dùng cùng thuật toán.
- **Đầu ra có độ dài cố định:** kích thước digest không tăng theo kích thước dữ liệu đầu vào.
- **Khó tìm tiền ảnh (preimage resistance):** khi biết digest, việc tìm một đầu vào tạo ra digest đó phải không khả thi về mặt tính toán.
- **Khó tìm tiền ảnh thứ hai (second-preimage resistance):** khi đã có một đầu vào cụ thể, việc tìm đầu vào khác có cùng digest phải không khả thi về mặt tính toán.
- **Khó tìm va chạm (collision resistance):** việc chủ động tìm hai đầu vào khác nhau có cùng digest phải không khả thi về mặt tính toán.
- **Hiệu ứng avalanche:** thay đổi nhỏ ở đầu vào làm đầu ra thay đổi mạnh, khó dự đoán.

Va chạm vẫn tồn tại về mặt toán học vì có vô hạn đầu vào nhưng chỉ có hữu hạn giá trị băm. Yêu cầu bảo mật không phải là “không bao giờ có va chạm”, mà là không thể tìm ra va chạm với chi phí khả thi trong điều kiện sử dụng dự kiến.

### Ba tính chất chống tìm kiếm cần phân biệt

| Tính chất | Kẻ tấn công được biết gì? | Mục tiêu khó đạt |
|---|---|---|
| Preimage resistance | Một giá trị băm | Tìm bất kỳ dữ liệu nào tạo ra giá trị băm đó |
| Second-preimage resistance | Dữ liệu gốc và giá trị băm của nó | Tìm dữ liệu khác có cùng giá trị băm |
| Collision resistance | Thuật toán băm | Tìm bất kỳ cặp dữ liệu khác nhau nào có cùng giá trị băm |

Với digest dài n bit, một cuộc tìm va chạm tổng quát có thể có độ phức tạp xấp xỉ (2^{n/2}) phép thử theo nghịch lý ngày sinh; việc tìm tiền ảnh tổng quát có mức độ khó khác. Đây là cách ước lượng lý thuyết, không thay thế đánh giá bảo mật của thuật toán và cách triển khai cụ thể.

### Chọn thuật toán băm

SHA-256 và SHA-384 thuộc họ SHA-2, được dùng rộng rãi để kiểm tra tính toàn vẹn và làm thành phần trong nhiều cơ chế chữ ký. SHA-3 là một họ thuật toán băm chuẩn hóa khác. Việc chọn thuật toán cần tuân theo yêu cầu bảo mật, tiêu chuẩn của tổ chức và khả năng tương thích của hệ thống.

MD5 và SHA-1 không còn phù hợp cho mục đích cần khả năng chống va chạm mạnh. Một hệ thống mới không nên chọn chúng chỉ vì chúng phổ biến trong các ví dụ cũ hoặc cho kết quả nhanh.

Hàm băm mật mã cũng khác checksum hoặc mã kiểm tra lỗi như CRC. Checksum có ích để phát hiện lỗi truyền tải ngẫu nhiên, nhưng không được thiết kế để chống kẻ tấn công chủ động tạo dữ liệu thay thế có cùng giá trị kiểm tra.

## 3. Vì sao một giá trị băm đơn lẻ chưa xác thực được nguồn

Giả sử nhà phát hành gửi một tệp cùng một dòng chứa giá trị SHA-256 của tệp. Người nhận tính lại digest và so sánh với giá trị được cung cấp. Nếu hai giá trị trùng nhau, có thể kết luận dữ liệu nhận được phù hợp với digest đã nhận.

Nhưng cần hỏi: digest đó đến từ đâu?

Nếu tệp và digest cùng được tải từ một nguồn không được xác thực, kẻ tấn công có thể thay cả hai. Người nhận sẽ tính ra digest của tệp giả và thấy nó trùng với digest giả mà kẻ tấn công cung cấp. Phép so sánh vẫn đúng về mặt số học nhưng không tạo được niềm tin về nguồn gốc.

Có ba cách phổ biến để bảo vệ giá trị băm:

1. Lấy digest qua một kênh đã được xác thực và bảo vệ toàn vẹn.
2. Dùng MAC (Message Authentication Code) với khóa bí mật được chia sẻ giữa các bên được phép.
3. Đưa digest hoặc chính dữ liệu vào một thông điệp được ký số bằng khóa riêng của nhà phát hành.

Cách thứ ba đặc biệt hữu ích khi nhiều người nhận cần xác minh độc lập mà không cần chia sẻ khóa bí mật với nhà phát hành. Người nhận có thể dùng khóa công khai để kiểm tra chữ ký.

## 4. Chữ ký số xác nhận thông điệp được ký bằng khóa riêng tương ứng

Chữ ký số là cơ chế mật mã bất đối xứng. Bên ký sử dụng khóa riêng để tạo chữ ký gắn với thông điệp. Bên nhận sử dụng khóa công khai tương ứng để xác minh chữ ký.

Quy trình khái quát:

1. **Chuẩn bị thông điệp:** bên ký xác định chính xác dữ liệu cần ký.
2. **Tạo chữ ký:** thuật toán chữ ký sử dụng khóa riêng và thông điệp để tạo ra chữ ký.
3. **Gửi dữ liệu:** bên ký gửi thông điệp cùng chữ ký, và có thể gửi kèm chứng chỉ số hoặc thông tin tham chiếu đến chứng chỉ.
4. **Xác minh chữ ký:** bên nhận dùng khóa công khai tương ứng, thông điệp nhận được và chữ ký để kiểm tra.
5. **Đánh giá danh tính và chính sách:** bên nhận xác minh khóa công khai có thuộc về danh tính mong đợi và được phép dùng cho mục đích này hay không.

Nếu dữ liệu thay đổi sau khi ký, việc xác minh chữ ký phải thất bại với xác suất áp đảo, giả định thuật toán và khóa vẫn an toàn. Nếu xác minh thành công, điều đó cho thấy chữ ký phù hợp với thông điệp và khóa công khai đã dùng để kiểm tra.

Nhiều cơ chế chữ ký xử lý thông điệp thông qua hàm băm nội bộ; một số thuật toán có cách xử lý riêng. Vì vậy, không nên tự thiết kế quy trình “băm rồi ký” bằng các phép toán tự ghép. Hãy dùng thuật toán chữ ký và thư viện mật mã đã được kiểm chứng, đúng cấu hình và tiêu chuẩn của môi trường triển khai.

### Chữ ký số không phải mã hóa

| Chữ ký số | Mã hóa |
|---|---|
| Hướng tới xác thực nguồn ký và kiểm tra toàn vẹn | Hướng tới bảo vệ tính bí mật |
| Bên ký dùng khóa riêng để ký; bên nhận dùng khóa công khai để xác minh | Khóa và quy trình mã hóa được chọn theo mô hình khóa của hệ thống |
| Nội dung thường vẫn có thể đọc được | Nội dung được biến đổi để người không có khóa phù hợp không đọc được |
| Không tự ngăn việc phát lại thông điệp cũ | Không tự động bảo đảm nguồn gửi hoặc tính mới của thông điệp |

Một hệ thống có thể cần cả hai: ký để xác thực và phát hiện thay đổi, mã hóa để bảo vệ nội dung. Việc có chữ ký không có nghĩa là dữ liệu đã được giữ bí mật.

### Một số họ thuật toán chữ ký

RSA-PSS, ECDSA và Ed25519 là những ví dụ về thuật toán hoặc cơ chế chữ ký được sử dụng trong các hệ thống hiện đại. Chúng có yêu cầu khác nhau về định dạng khóa, kích thước, tham số và khả năng tương thích. Việc lựa chọn cần dựa trên tiêu chuẩn áp dụng, nền tảng hỗ trợ và vòng đời bảo mật.

Không được tái sử dụng khóa tùy tiện giữa các mục đích không tương thích. Khóa dùng để ký, trao đổi khóa hoặc xác thực thiết bị cần được phân tách theo chính sách và giới hạn sử dụng. Cũng không nên tự triển khai thuật toán chữ ký, tự chọn tham số yếu hoặc bỏ qua kiểm tra lỗi từ thư viện.

## 5. Chứng chỉ số liên kết khóa công khai với danh tính

Khóa công khai có thể được phân phối cho nhiều người, nhưng người nhận cần biết khóa đó thuộc về ai. Chứng chỉ số (digital certificate) là một cấu trúc dữ liệu được ký bởi một tổ chức chứng thực (Certificate Authority, CA), nhằm liên kết một khóa công khai với danh tính hoặc thuộc tính được nêu trong chứng chỉ.

Trong hệ sinh thái PKI, chứng chỉ X.509 thường chứa các thông tin như:

- Chủ thể (subject) và tên định danh, thường có tên trong Subject Alternative Name (SAN).
- Khóa công khai của chủ thể.
- Tổ chức phát hành (issuer), số sê-ri và thời hạn hiệu lực.
- Mục đích sử dụng khóa (Key Usage) và mục đích mở rộng (Extended Key Usage).
- Các ràng buộc và phần mở rộng khác theo chính sách.
- Chữ ký số của tổ chức phát hành.

CA dùng khóa riêng của mình để ký chứng chỉ. Người xác minh kiểm tra chữ ký đó bằng khóa công khai của CA, đồng thời xây dựng đường dẫn chứng thực từ chứng chỉ đầu cuối qua các CA trung gian đến một gốc tin cậy (trust anchor) đã được cấu hình tin cậy.

Một chứng chỉ tự ký có thể có chữ ký mật mã hợp lệ của chính khóa trong chứng chỉ, nhưng điều đó không tự động khiến chứng chỉ được tin cậy. Niềm tin vào gốc chứng thực phải đến từ một quy trình phân phối và quản trị đáng tin cậy, chẳng hạn kho tin cậy được quản lý bởi hệ điều hành hoặc tổ chức.

### Chuỗi chứng thực

Có thể hình dung một chuỗi chứng thực điển hình như sau:

`Chứng chỉ máy chủ/thiết bị → CA trung gian → CA gốc tin cậy`

- Chứng chỉ đầu cuối chứa khóa công khai được dùng cho mục đích xác thực hoặc ký.
- CA trung gian ký chứng chỉ đầu cuối và có thể được một CA cấp cao hơn ký.
- CA gốc là điểm neo tin cậy mà bên xác minh đã có từ trước qua một kênh quản trị tin cậy.

Chữ ký trên chứng chỉ xác nhận nội dung chứng chỉ không bị thay đổi kể từ khi được ký và được ký bằng khóa riêng tương ứng với khóa công khai của bên phát hành. Nó không tự chứng minh rằng mọi thông tin trong chứng chỉ đều đúng trong thực tế; điều đó phụ thuộc quy trình xác minh danh tính, chính sách cấp phát và quản trị CA.

## 6. Xác minh chữ ký và chứng chỉ theo đúng thứ tự

Khi nhận một thông điệp đã ký, không nên chỉ kiểm tra phép xác minh chữ ký rồi kết luận toàn bộ giao dịch đáng tin cậy. Cần kiểm tra cả khóa, danh tính, mục đích sử dụng và trạng thái chứng chỉ.

Một quy trình tổng quát có thể gồm:

1. **Xác định dữ liệu được ký:** xác định chính xác byte hoặc cấu trúc dữ liệu mà chữ ký đại diện.
2. **Lấy chứng chỉ của bên ký:** lấy chứng chỉ từ thông điệp hoặc một nguồn phân phối phù hợp.
3. **Xây dựng chuỗi chứng thực:** xác minh các chữ ký trong chuỗi đến một gốc tin cậy được chấp nhận.
4. **Kiểm tra thời hạn:** xác minh thời điểm đánh giá nằm trong khoảng hiệu lực của chứng chỉ, có xét chính sách về thời gian ký nếu có.
5. **Kiểm tra danh tính:** đối chiếu danh tính trong chứng chỉ với bên mà ứng dụng mong đợi, ví dụ tên máy chủ trong kết nối máy chủ.
6. **Kiểm tra mục đích sử dụng:** bảo đảm Key Usage, Extended Key Usage, ràng buộc CA và chính sách chứng chỉ cho phép mục đích đang thực hiện.
7. **Kiểm tra thu hồi:** áp dụng chính sách kiểm tra trạng thái thu hồi bằng CRL, OCSP hoặc cơ chế được tổ chức quy định.
8. **Xác minh chữ ký trên dữ liệu:** dùng khóa công khai đã được xác thực, thuật toán và tham số đúng để xác minh chữ ký.
9. **Áp dụng chính sách nghiệp vụ:** kiểm tra phiên bản, nguồn phát hành, phạm vi dữ liệu và yêu cầu chống phát lại.

Thứ tự có thể khác nhau trong một giao thức cụ thể, nhưng các kiểm tra này đều phải được thực hiện theo hợp đồng bảo mật của hệ thống. Một chữ ký dữ liệu hợp lệ không thể thay thế kiểm tra chứng chỉ; một chuỗi chứng chỉ hợp lệ cũng không thể thay thế kiểm tra chữ ký trên dữ liệu.

### Các tình huống dễ bị bỏ sót

| Tình huống | Vì sao chưa thể tin cậy |
|---|---|
| Chứng chỉ hết hạn | Chứng chỉ không còn nằm trong thời hạn được cấp phép |
| Tên trong chứng chỉ không khớp | Khóa có thể thuộc một danh tính khác |
| Chứng chỉ bị thu hồi | Khóa hoặc chứng chỉ có thể đã bị lộ, cấp sai hoặc không còn được chấp nhận |
| Sai Key Usage hoặc EKU | Chứng chỉ không được cấp cho mục đích đang sử dụng |
| Chuỗi không đến gốc tin cậy | Không có cơ sở tin cậy được cấu hình để xác nhận danh tính |
| Chữ ký dữ liệu không hợp lệ | Dữ liệu có thể bị thay đổi hoặc chữ ký không tương ứng |
| Thuật toán hoặc tham số không được chấp nhận | Chữ ký có thể dùng cấu hình yếu hoặc ngoài chính sách |
| Dữ liệu hợp lệ nhưng quá cũ | Chữ ký không tự chứng minh tính mới của dữ liệu |

Kiểm tra thu hồi có thể phụ thuộc vào dịch vụ hoặc dữ liệu bên ngoài. Khi CRL hoặc OCSP không truy cập được, hệ thống cần có chính sách rõ ràng: từ chối, trì hoãn, hoặc chấp nhận có điều kiện theo mức rủi ro. Không nên âm thầm coi “không kiểm tra được” là “chứng chỉ chắc chắn chưa bị thu hồi”.

## 7. Ví dụ: kiểm tra một gói phần mềm được phát hành

Một nhà phát hành phân phối gói phần mềm cùng thông tin kiểm tra. Quy trình tốt có thể diễn ra như sau:

- Nhà phát hành tạo gói phát hành từ quy trình build đã kiểm soát.
- Hệ thống phát hành tính digest của gói và đưa digest vào một manifest.
- Nhà phát hành ký manifest bằng khóa riêng được bảo vệ.
- Người dùng tải gói, manifest và chữ ký.
- Người dùng xác minh chữ ký manifest bằng khóa công khai thuộc chứng chỉ ký phát hành.
- Người dùng kiểm tra chuỗi chứng chỉ, danh tính nhà phát hành, mục đích ký, thời hạn và trạng thái thu hồi theo chính sách.
- Người dùng tự tính digest của gói vừa tải và so sánh với digest trong manifest đã xác minh.
- Người dùng kiểm tra thêm phiên bản và nguồn phát hành để tránh cài đặt bản cũ hoặc bản ngoài chính sách.

Trong mô hình này, digest cho biết gói tải về có khớp với giá trị đã được nhà phát hành ký hay không. Chữ ký bảo vệ manifest và xác thực việc sử dụng khóa ký tương ứng. Chứng chỉ cung cấp liên kết giữa khóa công khai và danh tính nhà phát hành theo chuỗi tin cậy.

Nếu chỉ tải tệp và digest từ cùng một máy chủ không được xác thực, người dùng chưa có bảo đảm đáng tin cậy về nhà phát hành. Nếu chữ ký manifest hợp lệ nhưng gói bị thay đổi, phép so sánh digest sẽ phát hiện sai khác. Nếu chữ ký hợp lệ nhưng chứng chỉ thuộc một nhà phát hành không được phép, ứng dụng vẫn phải từ chối theo chính sách.

## 8. Ký đúng dữ liệu: byte, định dạng và chuẩn hóa

Chữ ký số gắn với dữ liệu cụ thể. Hai nội dung có vẻ giống nhau khi hiển thị vẫn có thể tạo ra chuỗi byte khác nhau.

Một số nguyên nhân thường gặp:

- Khác mã hóa ký tự, chẳng hạn UTF-8 và một bảng mã khác.
- Khác kiểu xuống dòng, chẳng hạn LF và CRLF.
- Có hoặc không có dấu cách, ký tự kết thúc dòng hoặc byte BOM.
- Khác thứ tự trường trong một định dạng tuần tự hóa.
- Khác biểu diễn số, thời gian, Unicode hoặc giá trị null.
- Một phía ký dữ liệu đã nén, phía kia xác minh dữ liệu sau giải nén.

Nếu ký một tài liệu có cấu trúc, các bên cần thống nhất biểu diễn dữ liệu trước khi ký và xác minh. Có thể dùng định dạng canonicalization được chuẩn hóa cho loại dữ liệu đó. Không tự xóa khoảng trắng, sắp xếp trường hoặc chuẩn hóa Unicode tùy ý sau khi nhận dữ liệu; thao tác đó có thể làm thay đổi ý nghĩa hoặc tạo ra dữ liệu khác với nội dung đã ký.

Với một gói phát hành, cách đơn giản thường là ký chính xác manifest hoặc tệp theo quy tắc byte đã quy định. Nếu muốn ký nội dung logic thay vì byte thô, quy tắc chuẩn hóa phải được xác định, công bố và áp dụng giống nhau ở cả hai phía.

## 9. Phân biệt hàm băm, MAC, chữ ký số và mã hóa

Các cơ chế này thường xuất hiện cùng nhau nhưng không thể thay thế lẫn nhau.

| Cơ chế | Khóa bí mật cần dùng? | Bên xác minh cần gì? | Mục đích chính |
|---|---|---|---|
| Hàm băm mật mã | Không | Thuật toán và digest đáng tin cậy | Tạo dấu vân tay, kiểm tra dữ liệu có khớp digest |
| MAC/HMAC | Có, khóa bí mật dùng chung | Cùng khóa bí mật | Xác thực và toàn vẹn giữa các bên cùng giữ khóa |
| Chữ ký số | Bên ký dùng khóa riêng | Khóa công khai tương ứng | Xác thực việc ký và kiểm tra toàn vẹn |
| Mã hóa | Có khóa theo mô hình mã hóa | Khóa giải mã phù hợp | Bảo vệ tính bí mật |

HMAC là một cơ chế MAC dựa trên hàm băm. Người tạo và người xác minh cùng giữ khóa bí mật. Bất kỳ bên nào giữ khóa đó đều có thể tạo MAC hợp lệ, vì vậy MAC không cung cấp khả năng xác minh công khai như chữ ký số.

Chữ ký số phù hợp khi nhà phát hành cần ký một lần nhưng nhiều người nhận độc lập có thể xác minh bằng khóa công khai. MAC phù hợp khi các bên đã có kênh an toàn để chia sẻ khóa bí mật và muốn xác thực thông điệp giữa các bên trong cùng miền tin cậy.

Hàm băm không dùng khóa nên không tự xác thực người tạo. Mã hóa không tự bảo đảm nguồn gốc dữ liệu trừ khi dùng một chế độ mã hóa có xác thực hoặc kết hợp với cơ chế xác thực phù hợp. Hãy chọn cơ chế theo thuộc tính cần bảo vệ và mô hình đe dọa.

## 10. Phát hiện thay đổi không đồng nghĩa phát hiện mọi kiểu tấn công

Hàm băm và chữ ký số giúp phát hiện một số kiểu sửa đổi, nhưng hệ thống vẫn cần xem xét các rủi ro khác.

**Thay đổi dữ liệu:** một byte bị sửa trong tệp thường làm digest khác đi; chữ ký trên dữ liệu cũng không còn xác minh được.

**Thay thế cả dữ liệu lẫn digest:** nếu digest không được bảo vệ, kẻ tấn công có thể thay cả hai. Cần dùng kênh tin cậy, MAC hoặc chữ ký.

**Thay thế khóa công khai:** nếu người nhận lấy khóa công khai từ nguồn không đáng tin cậy, kẻ tấn công có thể cung cấp cặp khóa của họ. Chứng chỉ và chuỗi tin cậy giúp xác thực liên kết giữa khóa với danh tính.

**Phát lại dữ liệu cũ:** một thông điệp cũ vẫn có thể có chữ ký hợp lệ. Cần kiểm tra nonce, số thứ tự, thời điểm, phiên bản hoặc trạng thái giao dịch để xác nhận tính mới.

**Hạ cấp thuật toán:** kẻ tấn công có thể tìm cách khiến hai bên sử dụng thuật toán yếu hoặc cấu hình không còn được chấp nhận. Chính sách cần quy định danh sách thuật toán, tham số và phiên bản tối thiểu.

**Lộ khóa riêng:** người có khóa riêng bị lộ có thể tạo chữ ký mới trông hợp lệ. Cần bảo vệ khóa, giới hạn quyền sử dụng, giám sát, thu hồi chứng chỉ và chuyển đổi sang khóa mới khi có sự cố.

**Nguồn phát hành độc hại:** chữ ký hợp lệ chỉ chứng minh dữ liệu được ký bằng khóa tương ứng. Nó không chứng minh phần mềm an toàn, nội dung đúng về mặt nghiệp vụ hoặc người ký không mắc sai sót.

Chữ ký số cũng không tự bảo đảm tính không thể chối bỏ trong mọi hoàn cảnh pháp lý. Khả năng quy kết phụ thuộc vào việc ai kiểm soát khóa, cách định danh và xác thực người ký, lưu trữ bằng chứng, thời điểm ký, chính sách vận hành và quy định pháp luật liên quan.

## 11. Quản lý khóa và vòng đời chứng chỉ

Độ an toàn của chữ ký phụ thuộc trực tiếp vào việc bảo vệ khóa riêng. Nếu khóa bị sao chép hoặc sử dụng trái phép, thuật toán mạnh cũng không cứu được hệ thống.

Một chính sách quản lý khóa nên xác định:

- **Tạo khóa:** dùng nguồn ngẫu nhiên an toàn và quy trình tạo khóa phù hợp với thuật toán.
- **Lưu trữ:** hạn chế xuất khóa riêng; cân nhắc thiết bị bảo mật phần cứng hoặc dịch vụ quản lý khóa được kiểm soát.
- **Phân quyền:** chỉ cho phép danh tính hoặc quy trình cần thiết thực hiện thao tác ký.
- **Sử dụng:** giới hạn mục đích, phạm vi dữ liệu, tần suất hoặc ngữ cảnh ký nếu hệ thống hỗ trợ.
- **Sao lưu và khôi phục:** xác định rõ khi nào cần sao lưu, ai được khôi phục và cách bảo vệ bản sao.
- **Luân chuyển:** thay khóa theo chu kỳ hoặc khi có thay đổi về rủi ro, thuật toán, chính sách.
- **Thu hồi và ứng phó:** có quy trình xử lý khi nghi ngờ khóa bị lộ, chứng chỉ cấp sai hoặc người sở hữu không còn được phép sử dụng.
- **Hết hạn:** lập kế hoạch thay chứng chỉ trước khi hết hạn để tránh gián đoạn dịch vụ.

Chứng chỉ có thời hạn và mục đích sử dụng cụ thể. Không nên kéo dài niềm tin chỉ vì một chữ ký cũ vẫn xác minh được về mặt toán học. Với tài liệu cần xác minh lâu dài, tổ chức có thể cần lưu dấu thời gian tin cậy, chuỗi chứng chỉ, thông tin trạng thái thu hồi tại thời điểm liên quan và bằng chứng về chính sách đã áp dụng.

## 12. Các lỗi thiết kế và vận hành thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ so sánh digest lấy cùng nguồn với tệp | Kẻ tấn công có thể thay cả hai | Bảo vệ digest bằng chữ ký, MAC hoặc kênh đã xác thực |
| Dùng MD5 hoặc SHA-1 cho mục đích chống va chạm | Không đáp ứng yêu cầu bảo mật hiện đại | Chọn hàm băm còn được khuyến nghị theo tiêu chuẩn |
| Coi chứng chỉ hợp lệ chữ ký là đủ | Có thể bỏ qua tên, mục đích, thời hạn hoặc thu hồi | Thực hiện đầy đủ kiểm tra đường dẫn và chính sách |
| Tin mọi chứng chỉ tự ký | Có thể chấp nhận khóa do kẻ tấn công tự tạo | Chỉ tin khi có quy trình phân phối và xác nhận gốc tin cậy |
| Dùng sai khóa hoặc sai mục đích | Có thể xác minh nhầm danh tính hoặc chấp nhận chữ ký ngoài phạm vi | Kiểm tra danh tính, Key Usage, EKU và chính sách |
| Chuẩn hóa dữ liệu không thống nhất | Chữ ký thất bại hoặc các bên hiểu khác nội dung | Quy định chính xác biểu diễn dữ liệu được ký |
| Không kiểm tra phiên bản hoặc thời điểm | Có thể chấp nhận dữ liệu cũ đã ký hợp lệ | Ràng buộc phiên bản, nonce, timestamp hoặc trạng thái |
| Để khóa riêng ở nơi nhiều người truy cập | Tăng nguy cơ ký giả mạo | Hạn chế quyền, bảo vệ thiết bị lưu khóa và giám sát |
| Bỏ qua trạng thái thu hồi | Tiếp tục tin chứng chỉ đã bị hủy | Áp dụng CRL, OCSP hoặc chính sách thu hồi thích hợp |

## 13. Checklist khi thiết kế quy trình kiểm tra dữ liệu

Trước khi đưa một quy trình xác minh vào vận hành, hãy kiểm tra các câu hỏi sau:

- Dữ liệu nào được bảo vệ: toàn bộ tệp, manifest, thông điệp hay một cấu trúc dữ liệu đã chuẩn hóa?
- Digest có được lấy từ một nguồn đáng tin cậy không?
- Hàm băm và thuật toán chữ ký có nằm trong danh sách được tổ chức chấp nhận không?
- Khóa công khai được liên kết với danh tính qua chứng chỉ hoặc cơ chế tin cậy nào?
- Chuỗi chứng chỉ có kết thúc tại gốc tin cậy đã được cấu hình không?
- Tên định danh, thời hạn, Key Usage, EKU và trạng thái thu hồi đã được kiểm tra chưa?
- Chữ ký được xác minh trên đúng byte hoặc biểu diễn dữ liệu đã ký chưa?
- Có kiểm tra phiên bản, thời điểm, nonce hoặc số thứ tự để ngăn phát lại không?
- Khi không thể kiểm tra trạng thái chứng chỉ, hệ thống sẽ xử lý theo chính sách nào?
- Khóa riêng được tạo, lưu, phân quyền, luân chuyển và thu hồi ra sao?
- Hệ thống ghi lại đủ bằng chứng xác minh để phục vụ kiểm toán và điều tra sự cố không?

Không phải mọi ứng dụng đều cần mọi bước với cùng mức độ nghiêm ngặt. Mức kiểm soát phải phù hợp với rủi ro, loại dữ liệu, giá trị giao dịch và yêu cầu tuân thủ. Tuy nhiên, các giả định về nguồn tin cậy, khóa, thuật toán và dữ liệu được ký cần được nêu rõ, kiểm thử và duy trì trong suốt vòng đời hệ thống.

## 14. Tình huống luyện tập

**Tình huống 1: Tệp tải về có digest không khớp**

Một người dùng tải một tệp và tính lại SHA-256. Kết quả khác digest được công bố. Có thể kết luận tệp đã bị thay đổi không?

Cần kết luận thận trọng: hai giá trị không khớp, vì vậy tệp không tương ứng với digest được công bố. Nguyên nhân có thể là lỗi tải, khác phiên bản, tệp bị hỏng hoặc bị thay thế. Cần xác minh nguồn của digest và tải lại từ nguồn tin cậy trước khi kết luận có hành vi tấn công.

**Tình huống 2: Digest khớp nhưng nguồn tải không đáng tin**

Một tệp và digest được tải từ cùng một địa chỉ không xác thực. Hai digest khớp nhau. Điều đó có đủ chứng minh tệp do nhà phát hành chính thức tạo không?

Không. Phép so sánh chỉ cho thấy tệp khớp digest nhận được. Nếu cả hai có thể bị thay thế, cần một chữ ký số hợp lệ hoặc một kênh xác thực độc lập để thiết lập niềm tin về nguồn.

**Tình huống 3: Chữ ký hợp lệ nhưng chứng chỉ sai tên**

Chữ ký trên thông điệp xác minh thành công bằng khóa công khai trong chứng chỉ. Tuy nhiên, tên danh tính trong chứng chỉ không phải bên mà ứng dụng mong đợi. Có nên chấp nhận không?

Không. Chữ ký hợp lệ cho thấy thông điệp phù hợp với khóa đã dùng để xác minh. Nếu danh tính không khớp, ứng dụng chưa xác thực được đúng bên cần giao tiếp. Phải từ chối hoặc xử lý theo chính sách xác thực đã công bố.

**Tình huống 4: Chữ ký của bản cập nhật cũ vẫn hợp lệ**

Một gói cập nhật có chữ ký đúng của nhà phát hành nhưng phiên bản thấp hơn phiên bản đang cài đặt. Có nên cài đặt không?

Không thể chỉ dựa vào chữ ký. Chữ ký xác nhận nguồn ký và tính toàn vẹn của gói, còn quyết định chấp nhận phiên bản cần chính sách chống hạ cấp. Hệ thống nên kiểm tra phiên bản, số thứ tự phát hành hoặc trạng thái cập nhật đã được tin cậy.

**Tình huống 5: Không truy cập được dịch vụ kiểm tra thu hồi**

Một chứng chỉ có chuỗi chứng thực hợp lệ nhưng hệ thống không thể lấy thông tin CRL hoặc OCSP. Có thể coi chứng chỉ chưa bị thu hồi không?

Không thể suy ra như vậy. Hệ thống cần áp dụng chính sách đã định trước cho tình trạng không xác định: từ chối, thử lại, hoặc chấp nhận có điều kiện theo mức rủi ro và loại giao dịch. Kết quả “không thể kiểm tra” phải được phân biệt với kết quả “đã xác nhận còn hiệu lực”.

## 15. Quy trình ra quyết định

Khi thiết kế cơ chế phát hiện dữ liệu bị thay đổi và xác thực nguồn, hãy đi theo trình tự:

1. **Xác định thuộc tính cần bảo vệ:** chỉ cần phát hiện lỗi ngẫu nhiên, cần toàn vẹn trước kẻ tấn công, cần xác thực nguồn, cần bí mật hay cần cả tính mới.
2. **Chọn cơ chế phù hợp:** checksum cho lỗi ngẫu nhiên; hàm băm với digest được bảo vệ, MAC hoặc chữ ký số cho toàn vẹn có xác thực; mã hóa khi cần bí mật.
3. **Xác định gốc tin cậy:** quy định khóa công khai, chứng chỉ, CA và cách phân phối trust anchor.
4. **Định nghĩa dữ liệu được xác thực:** xác định byte, định dạng, manifest và quy tắc chuẩn hóa.
5. **Xây dựng quy trình xác minh:** kiểm tra chuỗi chứng chỉ, danh tính, mục đích, thời hạn, thu hồi, chữ ký và chính sách nghiệp vụ.
6. **Xử lý tính mới:** ràng buộc phiên bản, nonce, thời điểm hoặc số thứ tự để chống phát lại và hạ cấp.
7. **Quản lý khóa:** bảo vệ, phân quyền, luân chuyển, thu hồi và lưu bằng chứng.
8. **Kiểm thử cả thành công lẫn thất bại:** dữ liệu bị sửa, digest giả, chứng chỉ hết hạn, sai danh tính, chữ ký không hợp lệ, khóa bị thu hồi và dịch vụ kiểm tra không khả dụng.

Hàm băm giúp nhận diện dữ liệu thông qua digest; chữ ký số bảo vệ mối liên hệ giữa dữ liệu và khóa riêng; chứng chỉ số giúp xác minh khóa công khai gắn với danh tính và mục đích nào theo một chuỗi tin cậy. Khi kết hợp đúng với kiểm tra thời hạn, thu hồi, phiên bản và quản lý khóa, các cơ chế này tạo nền tảng để phát hiện dữ liệu bị thay đổi và xác thực nguồn gửi trong hệ thống bảo mật.
