# Chẩn đoán thuật toán không tương thích và chứng chỉ không được chọn

Trong một kết nối TLS, hai bên phải tìm được bộ tham số mật mã mà cả hai cùng hỗ trợ và chính sách bảo mật đều cho phép. Khi xác thực bằng chứng chỉ, việc có một chứng chỉ trong kho lưu trữ chưa bảo đảm chứng chỉ đó sẽ được chọn cho kết nối. Chứng chỉ còn phải phù hợp với vai trò, danh tính đích, thuật toán chữ ký, loại khóa, mục đích sử dụng, chuỗi phát hành và yêu cầu mà peer gửi trong quá trình bắt tay.

Vì vậy, lỗi “không có chứng chỉ được chọn” có thể bắt nguồn từ nhiều lớp khác nhau: không có ứng viên phù hợp, ứng viên bị loại do EKU/KU hoặc CA, thuật toán không giao nhau, khóa không truy cập được, hoặc cấu hình chọn chứng chỉ không khớp với SNI và danh tính đích. Cần xác định chính xác bước thất bại trước khi thay đổi cấu hình. Nội dung áp dụng cho PKI và xác thực TLS nói chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Phân biệt thương lượng TLS với lựa chọn chứng chỉ

TLS handshake bao gồm nhiều quyết định có liên quan nhưng không đồng nhất:

- **Thương lượng phiên bản giao thức:** hai bên chọn phiên bản TLS được hỗ trợ và được chính sách cho phép.
- **Thương lượng bộ mật mã và tham số khóa:** hai bên chọn cipher suite, nhóm/đường cong, thuật toán chữ ký và các tham số phù hợp theo phiên bản TLS.
- **Lựa chọn chứng chỉ:** bên phải xác thực chọn chứng chỉ và khóa tương ứng đáp ứng yêu cầu của peer cùng chính sách cục bộ.
- **Xác minh chứng chỉ:** peer nhận chứng chỉ kiểm tra chuỗi tin cậy, danh tính, thời hạn, trạng thái thu hồi, KU/EKU và các ràng buộc khác.
- **Chứng minh kiểm soát khóa riêng:** bên trình bày chứng chỉ chứng minh có thể sử dụng khóa riêng tương ứng, thường qua chữ ký trong quá trình bắt tay.

Một cipher suite được chọn thành công không có nghĩa chứng chỉ đã phù hợp. Tương tự, chứng chỉ có thể được tìm thấy trong kho nhưng handshake vẫn thất bại vì không có thuật toán chữ ký chung hoặc khóa riêng không thể sử dụng.

Trong TLS 1.3, cipher suite chủ yếu xác định thuật toán mã hóa đối xứng và hàm băm cho HKDF; loại khóa chứng chỉ và chữ ký xác thực được thương lượng qua các cơ chế riêng. Do đó, không nên chẩn đoán TLS 1.3 chỉ bằng cách nhìn tên cipher suite. Với TLS 1.2, một số cipher suite còn thể hiện phương thức xác thực và trao đổi khóa, nên cần xét khác biệt giữa hai phiên bản.

## 2. Các nhóm thuật toán cần tương thích

Một phiên có thể thất bại nếu hai bên không có lựa chọn chung trong một hoặc nhiều nhóm sau:

| Nhóm | Nội dung cần tương thích | Ví dụ vấn đề |
| --- | --- | --- |
| Phiên bản TLS | Phiên bản được bật và cho phép | Một bên chỉ cho TLS 1.3, bên kia chỉ hỗ trợ TLS 1.2 |
| Cipher suite | Bộ thuật toán mã hóa và hàm băm được hỗ trợ | Không có cipher suite chung sau khi áp dụng chính sách |
| Signature schemes | Thuật toán chữ ký dùng trong handshake và chứng minh khóa | Peer chỉ chấp nhận ECDSA nhưng chứng chỉ được chọn dùng khóa RSA, hoặc ngược lại |
| Thuật toán ký chứng chỉ | Thuật toán dùng để ký chứng chỉ trong chuỗi | Chứng chỉ trung gian hoặc chứng chỉ đầu cuối được ký bằng thuật toán bị chính sách cấm |
| Supported groups | Nhóm trao đổi khóa hoặc đường cong được hỗ trợ | Không có nhóm chung cho ECDHE hoặc khóa EC không thuộc nhóm được phép |
| Loại và kích thước khóa | Kiểu khóa, độ dài, tham số và mức an toàn | Khóa RSA quá ngắn, đường cong không được hỗ trợ hoặc tham số không hợp lệ |
| Thuật toán CA | Thuật toán và ràng buộc của CA trong đường dẫn | Chuỗi có chữ ký dùng thuật toán đã bị vô hiệu hóa |
| Chính sách cục bộ | Mức an toàn tối thiểu, provider và cấu hình mật mã | Một thuật toán được thư viện hỗ trợ nhưng bị chính sách tổ chức cấm |

Không phải tất cả các nhóm đều được thương lượng trong cùng một thông điệp hoặc theo cùng cách ở mọi phiên bản TLS. Hãy xác định phiên bản giao thức và bước handshake trước khi kết luận một tham số cụ thể là nguyên nhân.

## 3. Signature schemes và chứng chỉ

Signature scheme mô tả cách tạo và xác minh chữ ký trong TLS, bao gồm thuật toán chữ ký và các tham số liên quan. Ví dụ thường gặp là RSA-PSS, ECDSA với một đường cong phù hợp hoặc EdDSA khi phiên bản TLS và triển khai hỗ trợ.

Trong TLS 1.3, client gửi danh sách `signature_algorithms` để cho biết các thuật toán chữ ký được hỗ trợ cho những chữ ký handshake liên quan. Extension `signature_algorithms_cert`, nếu được gửi, chỉ rõ các thuật toán chữ ký được chấp nhận cho chữ ký trên chứng chỉ trong chuỗi; nếu không có, quy tắc của giao thức xác định cách dùng danh sách `signature_algorithms` tương ứng. Cần đọc đúng extension và vai trò của nó thay vì gộp mọi lỗi chữ ký thành một lỗi chung.

Các tình huống thường gặp:

- Chứng chỉ có khóa RSA nhưng chính sách hoặc peer chỉ cho phép một nhóm chữ ký mà khóa đó không thể sử dụng.
- Chứng chỉ có khóa EC nhưng đường cong hoặc signature scheme tương ứng không được hỗ trợ.
- Chứng chỉ được ký bởi CA bằng thuật toán mà peer không chấp nhận.
- Chứng chỉ đầu cuối phù hợp, nhưng một chứng chỉ trung gian trong chuỗi dùng thuật toán bị cấm.
- Khóa riêng nằm trong thiết bị bảo vệ khóa chỉ hỗ trợ một số thao tác ký, không hỗ trợ scheme mà handshake yêu cầu.

Lưu ý rằng thuật toán ký chứng chỉ và thuật toán dùng để chứng minh quyền kiểm soát khóa riêng là hai vị trí sử dụng khác nhau. Một chứng chỉ có thể được CA ký bằng RSA nhưng chứa khóa công khai EC của chủ thể; việc xác minh chữ ký CA và việc chủ thể ký CertificateVerify cần các thuật toán tương ứng riêng.

## 4. Supported groups và loại khóa

Trong các cấu hình dùng trao đổi khóa ECDHE, hai bên cần có nhóm chung được hỗ trợ. Danh sách `supported_groups` thể hiện các nhóm mà một bên có thể sử dụng trong ngữ cảnh giao thức. Nếu không có nhóm chung, handshake có thể thất bại dù chứng chỉ vẫn hợp lệ.

Không nên nhầm nhóm trao đổi khóa với loại khóa của chứng chỉ. Một phiên có thể dùng ECDHE để thỏa thuận khóa phiên trong khi chứng chỉ máy chủ dùng RSA để ký dữ liệu xác thực. Việc hai bên hỗ trợ cùng nhóm trao đổi khóa không tự chứng minh chữ ký chứng chỉ hoặc chữ ký handshake tương thích.

Kiểm tra các yếu tố:

- Khóa công khai trong chứng chỉ thuộc loại nào: RSA, EC, EdDSA hoặc loại khác được triển khai hỗ trợ?
- Độ dài khóa và tham số có đáp ứng chính sách an toàn không?
- Nếu là EC, đường cong có được peer và provider hỗ trợ không?
- Khóa riêng có thực hiện được thao tác ký theo scheme cần thiết không?
- Nhóm trao đổi khóa của phiên có giao nhau không?
- Có sự khác biệt giữa cấu hình thử nghiệm và cấu hình sản xuất về nhóm hoặc provider không?

## 5. Điều kiện để chứng chỉ được chọn

Chứng chỉ được chọn không chỉ dựa vào việc tệp chứng chỉ tồn tại. Thành phần chọn chứng chỉ thường áp dụng một tập tiêu chí để tìm ứng viên phù hợp.

### Vai trò và mục đích

- Chứng chỉ máy chủ phải phù hợp với vai trò xác thực máy chủ theo hồ sơ và chính sách.
- Chứng chỉ máy khách phải phù hợp với vai trò xác thực máy khách, thường liên quan tới EKU `clientAuth` nếu hồ sơ yêu cầu.
- Key Usage phải cho phép thao tác thực tế; ví dụ cơ chế ký xác thực cần bit `digitalSignature` khi KU hiện diện và chính sách áp dụng.
- Chứng chỉ CA phải đáp ứng Basic Constraints và KU thích hợp khi được dùng để xác minh hoặc phát hành chứng chỉ cấp dưới.

### Danh tính và tên đích

Với chứng chỉ máy chủ, SAN phải khớp tên DNS hoặc địa chỉ IP mà client định kết nối theo quy tắc xác minh. Nếu một máy chủ có nhiều chứng chỉ, lựa chọn có thể phụ thuộc SNI (Server Name Indication), loại tên, tenant hoặc cấu hình virtual host.

Với chứng chỉ máy khách, server có thể đưa ra danh sách CA được chấp nhận hoặc các gợi ý về thuật toán. Client có thể loại ứng viên không thuộc phạm vi CA được yêu cầu. Danh sách CA là đầu vào cho lựa chọn chứng chỉ; không nên coi nó là danh sách duy nhất của mọi CA được tin cậy trong tất cả triển khai.

### Chuỗi, thời hạn và trạng thái

Ứng viên có thể bị loại nếu chứng chỉ chưa có hiệu lực, đã hết hạn, bị thu hồi, thiếu chứng chỉ trung gian cần thiết hoặc không xây dựng được đường dẫn theo chính sách. Một số thành phần chọn chứng chỉ lọc các điều kiện này trước khi gửi; thành phần khác chọn trước rồi để peer xác minh và từ chối. Vì vậy, cần kiểm tra cả log chọn chứng chỉ ở phía gửi lẫn log xác minh ở phía nhận.

### Khả năng sử dụng khóa riêng

Chứng chỉ công khai có thể hiện diện nhưng khóa riêng tương ứng không khả dụng. Ví dụ, tệp khóa bị thiếu, quyền truy cập không đủ, thiết bị bảo vệ khóa bị khóa, PIN không hợp lệ, provider không hỗ trợ thao tác hoặc khóa đã bị vô hiệu hóa. Trường hợp này khác với không tìm thấy chứng chỉ.

## 6. Vì sao client không chọn chứng chỉ máy khách?

Khi server yêu cầu chứng chỉ máy khách, client thường tìm trong kho chứng chỉ hoặc nguồn danh tính được cấu hình. Một ứng viên có thể bị loại vì:

- Không có chứng chỉ được cài hoặc gắn với danh tính đang kết nối.
- Chứng chỉ không thuộc CA được yêu cầu hoặc không khớp danh sách CA mà server gửi.
- EKU không phù hợp với `clientAuth` theo hồ sơ.
- KU không cho phép thao tác chữ ký cần thiết.
- Thuật toán khóa hoặc signature scheme không tương thích với danh sách server chấp nhận.
- Chứng chỉ hết hạn, chưa có hiệu lực hoặc bị thu hồi theo chính sách.
- Khóa riêng tương ứng không tồn tại, không truy cập được hoặc không hỗ trợ thao tác ký.
- Cấu hình client chọn sai kho, sai alias, sai danh tính hoặc sai môi trường.
- Chứng chỉ có thể được chọn nhưng chuỗi trung gian không được gửi đầy đủ.

Trong một số ngữ cảnh TLS, client có thể gửi thông điệp Certificate rỗng khi không tìm thấy ứng viên phù hợp. Nếu server yêu cầu chứng chỉ bắt buộc, server có thể từ chối bắt tay. Nếu server cho phép xác thực tùy chọn, bắt tay có thể tiếp tục nhưng kết nối không có danh tính máy khách được xác thực bằng chứng chỉ. Hệ thống ứng dụng không được coi trường hợp thứ hai là đã xác thực mTLS.

## 7. Vì sao server không chọn chứng chỉ máy chủ?

Server có thể có nhiều chứng chỉ cho các tên miền, loại khóa hoặc nhóm client khác nhau. Khi nhận ClientHello, server cần chọn chứng chỉ phù hợp với yêu cầu kết nối.

Nguyên nhân không chọn được chứng chỉ gồm:

- Không có chứng chỉ nào khớp SNI hoặc tên dịch vụ được yêu cầu.
- Chứng chỉ có SAN không chứa tên đích hoặc wildcard không phù hợp.
- Không có chứng chỉ với loại khóa hoặc signature scheme mà client hỗ trợ.
- Chứng chỉ hoặc chuỗi CA dùng thuật toán không còn được chính sách chấp nhận.
- Chứng chỉ không còn hiệu lực hoặc bị thu hồi theo chính sách triển khai.
- Khóa riêng không khả dụng trong kho khóa, HSM hoặc provider.
- Cấu hình virtual host, listener hoặc tenant tham chiếu sai chứng chỉ.
- Chứng chỉ mới đã được cài nhưng tiến trình chưa nạp lại cấu hình hoặc vẫn dùng cache cũ.

Nếu server có nhiều chứng chỉ, log nên ghi tiêu chí đã dùng và lý do từng ứng viên bị loại ở mức đủ chẩn đoán. Không nên chỉ ghi “handshake failure” vì thông tin đó không cho biết lỗi do SNI, thuật toán, chuỗi hay quyền truy cập khóa.

## 8. Phân biệt lỗi chọn chứng chỉ và lỗi xác minh chứng chỉ

Hai phía có thể ghi nhận các lỗi khác nhau trong cùng một lần kết nối:

| Hiện tượng | Lớp có thể phát sinh | Câu hỏi cần kiểm tra |
| --- | --- | --- |
| Client không gửi chứng chỉ | Lựa chọn chứng chỉ phía client | Có ứng viên không? Vì sao từng ứng viên bị loại? |
| Client gửi chứng chỉ nhưng server báo không tin cậy | Xác minh phía server | Trust anchor, chuỗi trung gian, issuer và chính sách có đúng không? |
| Server không trình bày chứng chỉ phù hợp | Lựa chọn chứng chỉ phía server | SNI, SAN, loại khóa và signature scheme có giao nhau không? |
| Chứng chỉ được gửi nhưng chữ ký handshake thất bại | Chứng minh kiểm soát khóa riêng | Khóa riêng có khớp và provider có ký đúng scheme không? |
| Chứng chỉ hợp lệ nhưng sai tên đích | Xác minh danh tính phía nhận | SAN có khớp tên DNS/IP thực tế không? |
| Chứng chỉ có EKU/KU không phù hợp | Kiểm tra mục đích | Hồ sơ yêu cầu mục đích nào và chứng chỉ cho phép gì? |
| Không có cipher suite hoặc nhóm chung | Thương lượng tham số phiên | Phiên bản TLS, cipher suites và supported groups có giao nhau không? |

Một lỗi ở phía nhận không nhất thiết chứng minh phía gửi đã chọn sai. Ví dụ, client có thể gửi chứng chỉ đúng nhưng server không tin CA phát hành. Ngược lại, server có thể gửi một chứng chỉ hợp lệ theo CA nhưng client từ chối vì tên đích không khớp.

## 9. Quy trình chẩn đoán theo thứ tự

Để tránh thay đổi nhiều cấu hình cùng lúc, hãy điều tra theo thứ tự từ lớp giao thức tới chứng chỉ và khóa.

1. **Thu thập ngữ cảnh:** thời điểm, client/server, hostname hoặc SNI, địa chỉ đích, phiên bản TLS dự kiến và bước handshake thất bại.
2. **Xác định phía không chọn chứng chỉ:** client không gửi chứng chỉ máy khách hay server không trình bày chứng chỉ máy chủ? Kiểm tra thông điệp handshake và log ở cả hai phía nếu có.
3. **Xác định phiên bản TLS:** tránh áp dụng giả định của TLS 1.2 cho TLS 1.3 hoặc ngược lại.
4. **Kiểm tra tham số thương lượng:** phiên bản, cipher suite, signature schemes, supported groups và các giới hạn chính sách.
5. **Kiểm tra ứng viên chứng chỉ:** đúng vai trò, SAN, EKU, KU, thời hạn, trạng thái thu hồi và chuỗi.
6. **Kiểm tra khóa riêng:** khóa có tồn tại, khớp với chứng chỉ, được phép truy cập và hỗ trợ thao tác ký cần thiết không?
7. **Kiểm tra lựa chọn theo ngữ cảnh:** SNI, danh sách CA được yêu cầu, alias, tenant, listener và kho chứng chỉ đang được dùng.
8. **So sánh cấu hình hai phía:** danh sách thuật toán, trust store, chứng chỉ và provider giữa môi trường hoạt động tốt và môi trường lỗi.
9. **Thay đổi từng yếu tố:** chỉ điều chỉnh thuật toán hoặc chứng chỉ sau khi đã xác định nguyên nhân; tránh bật lại thuật toán yếu chỉ để handshake thành công.
10. **Xác minh lại:** kiểm thử kết nối thành công, kết nối với chứng chỉ sai, thuật toán không hỗ trợ và trường hợp không có ứng viên.

## 10. Dữ liệu chẩn đoán nên thu thập

Thông tin hữu ích gồm:

- Phiên bản TLS được thương lượng hoặc bước bắt tay cuối cùng thành công.
- Cipher suite và nhóm trao đổi khóa được chọn, nếu đã có.
- Danh sách signature schemes mà mỗi bên quảng bá hoặc chấp nhận, trong phạm vi log cho phép.
- SNI và loại danh tính đích đã được chuẩn hóa.
- Vai trò chứng chỉ cần chọn: server hoặc client.
- Issuer, serial, fingerprint, loại khóa, kích thước khóa và thời hạn của từng ứng viên được đánh giá.
- EKU, KU, SAN và kết quả kiểm tra chuỗi ở dạng metadata.
- Danh sách CA hoặc gợi ý mà peer yêu cầu, nếu có.
- Trạng thái truy cập khóa riêng và kết quả thao tác ký, không ghi nội dung khóa.
- Reason code cho từng ứng viên bị loại và kết quả cuối cùng.
- Phiên bản cấu hình, trust store, chính sách mật mã và provider đang hoạt động.

Không ghi khóa riêng, passphrase, PIN, PSK, TLS traffic secret hoặc dữ liệu cho phép giải mã phiên. Nếu cần chẩn đoán sâu, dùng log có cấu trúc và quy trình điều tra được phê duyệt; không bật chế độ dump bí mật trong môi trường sản xuất.

## 11. Ví dụ chẩn đoán

### Ví dụ A: client có chứng chỉ RSA nhưng server chỉ chấp nhận ECDSA

Server gửi yêu cầu chứng chỉ máy khách với chính sách signature schemes chỉ cho phép một nhóm ECDSA. Client có chứng chỉ hợp lệ với khóa RSA và không có ứng viên khác. Client không tìm thấy chứng chỉ phù hợp nên gửi Certificate rỗng hoặc không thể hoàn tất xác thực theo giao thức.

Hướng xử lý: xác minh danh sách signature schemes thực tế và chính sách. Cấp hoặc cấu hình chứng chỉ máy khách có khóa và thuật toán phù hợp nếu đó là yêu cầu hợp lệ. Không hạ cấp chính sách sang thuật toán yếu chỉ để chấp nhận ứng viên hiện có.

### Ví dụ B: chứng chỉ máy khách đúng khóa nhưng EKU sai

Client có chứng chỉ được CA tin cậy phát hành, còn hạn và khóa riêng truy cập được. Tuy nhiên, EKU chỉ có `serverAuth`, trong khi hồ sơ yêu cầu `clientAuth`.

Hướng xử lý: yêu cầu cấp chứng chỉ đúng mục đích. Không bỏ qua EKU ở server, vì điều đó làm chứng chỉ được phát hành cho vai trò khác sử dụng ngoài dự kiến.

### Ví dụ C: server có chứng chỉ đúng nhưng SNI không khớp

Server lưu chứng chỉ cho `api-a.example` và `api-b.example`. Client gửi SNI `api-c.example`. Cấu hình virtual host không có chứng chỉ cho tên này nên server không tìm được ứng viên phù hợp hoặc trả về chứng chỉ mặc định không khớp.

Hướng xử lý: kiểm tra SNI client gửi, ánh xạ listener/virtual host và SAN của chứng chỉ. Nếu `api-c.example` là tên hợp lệ cần phục vụ, cấp và triển khai chứng chỉ đúng, rồi xác minh từ client.

### Ví dụ D: chứng chỉ được chọn nhưng khóa riêng không thể ký

Client tìm thấy chứng chỉ máy khách phù hợp trong kho. Khi handshake yêu cầu CertificateVerify, thiết bị bảo vệ khóa bị khóa hoặc provider không hỗ trợ signature scheme đã thương lượng. Chứng chỉ được chọn nhưng bằng chứng kiểm soát khóa không tạo được.

Hướng xử lý: kiểm tra trạng thái thiết bị, quyền truy cập, provider, thuật toán được hỗ trợ và khả năng ký bằng khóa. Không xuất khóa riêng ra tệp để né lỗi của thiết bị bảo vệ khóa.

### Ví dụ E: chuỗi chứng chỉ dùng thuật toán bị chính sách cấm

Chứng chỉ đầu cuối có khóa và mục đích phù hợp, nhưng một chứng chỉ trung gian trong chuỗi được ký bằng thuật toán đã bị chính sách cấm. Peer từ chối đường dẫn dù chứng chỉ đầu cuối trông hợp lệ.

Hướng xử lý: xác định chính xác chứng chỉ trong chuỗi có thuật toán không phù hợp và lập kế hoạch cấp lại hoặc thay CA trung gian. Không nới lỏng chính sách toàn hệ thống nếu chỉ một nhánh chuỗi có vấn đề.

## 12. Các lỗi cấu hình thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ kiểm tra cipher suite | Bỏ sót signature scheme, loại khóa hoặc thuật toán chữ ký chứng chỉ | Kiểm tra từng nhóm tham số theo phiên bản TLS |
| Cho rằng chứng chỉ trong kho chắc chắn được chọn | Không tìm ra lý do ứng viên bị loại | Ghi tiêu chí chọn và reason code cho từng ứng viên |
| Chỉ có chứng chỉ RSA trong khi chính sách yêu cầu scheme khác | Client không có chứng chỉ phù hợp | Cấp chứng chỉ/khóa theo chính sách và khả năng peer |
| EKU hoặc KU sai nhưng vẫn bỏ qua kiểm tra | Chứng chỉ được dùng sai vai trò | Cấp chứng chỉ đúng hồ sơ và giữ kiểm tra mục đích |
| SNI không khớp với SAN hoặc virtual host | Server chọn chứng chỉ mặc định sai tên hoặc không chọn được | Đồng bộ SNI, SAN và cấu hình listener |
| Thiếu CA trung gian | Peer không xây dựng được chuỗi | Cấu hình phân phối chuỗi đúng và xác minh đường dẫn |
| Khóa riêng không truy cập được | Chứng chỉ được tìm thấy nhưng không tạo được chữ ký | Kiểm tra quyền, thiết bị bảo vệ khóa và provider |
| Nới lỏng thuật toán yếu để làm kết nối thành công | Hạ thấp mức an toàn của toàn hệ thống | Xác định thành phần không tương thích và nâng cấp/cấp lại chứng chỉ |
| Áp dụng cấu hình TLS 1.2 cho TLS 1.3 mà không xét khác biệt | Chẩn đoán sai nhóm tham số | Đọc đúng phiên bản và extension của handshake |
| Chỉ xem log một phía | Nhầm lỗi lựa chọn với lỗi xác minh | Thu thập log và dấu vết handshake từ cả client lẫn server |

## 13. Trường hợp kiểm thử nên có

| Trường hợp | Kết quả cần xác nhận |
| --- | --- |
| Hai bên có phiên bản TLS và tham số chung | Thương lượng thành công theo chính sách |
| Không có cipher suite chung | Handshake bị từ chối với lý do thương lượng phù hợp |
| Không có signature scheme chung | Không chọn hoặc không sử dụng chứng chỉ không tương thích; ghi đúng nguyên nhân |
| Không có supported group chung khi cần ECDHE | Handshake thất bại ở bước trao đổi khóa, không nhầm với lỗi chứng chỉ |
| Client có nhiều chứng chỉ, chỉ một chứng chỉ phù hợp | Chọn đúng ứng viên theo CA, EKU/KU và thuật toán |
| Không có chứng chỉ máy khách phù hợp | Client không gửi chứng chỉ phù hợp; server xử lý theo chính sách bắt buộc/tùy chọn |
| Chứng chỉ máy khách có EKU sai | Ứng viên bị loại hoặc server từ chối xác minh |
| KU thiếu bit cần cho chữ ký xác thực | Từ chối theo hồ sơ và ghi reason code |
| Server có nhiều chứng chỉ và SNI khớp một chứng chỉ | Server chọn chứng chỉ có SAN phù hợp |
| SNI không khớp chứng chỉ nào | Không chấp nhận chứng chỉ mặc định sai tên ngoài chính sách |
| Chứng chỉ được chọn nhưng khóa riêng không truy cập được | Phát hiện lỗi khóa/provider, không phân loại nhầm là thiếu chứng chỉ |
| Chuỗi thiếu intermediate hoặc dùng thuật toán bị cấm | Xác định đúng phần tử chuỗi gây lỗi |
| Chứng chỉ hết hạn hoặc bị thu hồi | Không sử dụng ứng viên đó |
| Cấu hình sản xuất khác cấu hình thử nghiệm | Log và đối chiếu phát hiện được khác biệt trust store/chính sách/provider |
| Thay chứng chỉ RSA bằng chứng chỉ ECDSA theo kế hoạch | Xác minh tương thích với tập client được hỗ trợ và có phương án chuyển đổi |

Kiểm thử nên chạy trên các nhóm client/server thực tế, không chỉ một cặp triển khai. Ghi nhận phiên bản TLS, signature schemes, nhóm, chứng chỉ được chọn và lý do từ chối. Không chỉ kiểm tra rằng handshake thành công; cần xác nhận chứng chỉ được chọn đúng danh tính và mục đích.

## 14. Danh sách kiểm tra xử lý sự cố

- [ ] Đã xác định phía nào không chọn hoặc từ chối chứng chỉ.
- [ ] Đã ghi nhận phiên bản TLS và bước handshake xảy ra lỗi.
- [ ] Đã kiểm tra cipher suites, signature schemes và supported groups riêng biệt.
- [ ] Đã xác định loại khóa, kích thước khóa và thuật toán chữ ký của chứng chỉ ứng viên.
- [ ] Đã kiểm tra EKU, KU, SAN, thời hạn và trạng thái thu hồi.
- [ ] Đã kiểm tra danh sách CA/gợi ý mà peer gửi và cách ứng viên được lọc.
- [ ] Đã kiểm tra SNI, virtual host, listener, alias và kho chứng chỉ thực tế.
- [ ] Đã xác nhận khóa riêng tồn tại, truy cập được và hỗ trợ thao tác ký cần thiết.
- [ ] Đã kiểm tra toàn bộ chuỗi và thuật toán ký của từng chứng chỉ trong chuỗi.
- [ ] Đã so sánh cấu hình hai phía và các môi trường có hành vi khác nhau.
- [ ] Đã ghi reason code rõ ràng mà không ghi khóa riêng hoặc bí mật phiên.
- [ ] Đã thay đổi từng yếu tố và kiểm thử lại cả trường hợp thành công lẫn từ chối.
- [ ] Không bật thuật toán yếu hoặc bỏ qua xác minh chỉ để khắc phục tạm thời.

## Ghi nhớ

- Lựa chọn chứng chỉ, thương lượng tham số TLS, xác minh chứng chỉ và chứng minh kiểm soát khóa riêng là các bước riêng biệt.
- Trong TLS 1.3, cipher suite không xác định loại khóa chứng chỉ; cần kiểm tra signature schemes và supported groups riêng.
- Chứng chỉ chỉ được chọn khi phù hợp vai trò, danh tính, EKU/KU, chuỗi, thuật toán và khả năng truy cập khóa riêng.
- Client có thể không gửi chứng chỉ vì không có ứng viên phù hợp với yêu cầu CA hoặc thuật toán của server.
- Server có thể chọn sai hoặc không chọn được chứng chỉ do SNI, SAN, loại khóa, signature scheme hoặc cấu hình listener.
- Một chứng chỉ được chọn vẫn có thể thất bại khi khóa riêng không truy cập được hoặc không thực hiện được chữ ký cần thiết.
- Chẩn đoán bằng log hai phía và reason code cụ thể; không nới lỏng thuật toán yếu hoặc tắt xác minh để che giấu nguyên nhân.
