# Chính sách phiên bản TLS, thuật toán và cấu hình xác thực

TLS bảo vệ kênh liên lạc bằng cách kết hợp thỏa thuận khóa, xác thực và mã hóa có kiểm tra toàn vẹn. Một cấu hình TLS an toàn cần xác định rõ phiên bản giao thức được phép, nhóm thuật toán được chấp nhận, cách xác minh chứng chỉ và yêu cầu xác thực của từng bên. Chỉ bật TLS hoặc cài một chứng chỉ hợp lệ chưa đủ bảo đảm kết nối an toàn nếu hệ thống vẫn cho phép phiên bản cũ, thuật toán yếu, xác minh danh tính không đầy đủ hoặc cấu hình xác thực không phù hợp.

Chính sách cần cân bằng ba mục tiêu: bảo vệ dữ liệu và danh tính, duy trì khả năng tương thích với các bên được hỗ trợ, và có thể vận hành, kiểm tra, cập nhật theo vòng đời. Một cấu hình mạnh nhưng không tương thích với bất kỳ client hợp lệ nào có thể gây gián đoạn; một cấu hình quá rộng để hỗ trợ mọi client cũ lại làm giảm mức bảo vệ chung.

Bài học này trình bày chính sách TLS ở mức bảo mật hệ thống nói chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## Mục tiêu

Sau bài học, người học có thể:

- Phân biệt vai trò của phiên bản TLS, cipher suite, nhóm trao đổi khóa và thuật toán chữ ký.
- Xây dựng chính sách ưu tiên TLS 1.3 và giới hạn TLS 1.2 trong phạm vi cần tương thích.
- Nhận diện các phiên bản, thuật toán và cấu hình cần loại bỏ.
- Cấu hình xác thực máy chủ và xác thực hai chiều bằng chứng chỉ theo nhu cầu.
- Giải thích vai trò của SAN, EKU, Key Usage, chuỗi tin cậy, thời hạn và trạng thái thu hồi.
- Đánh giá tác động của session resumption, 0-RTT, cấu hình client và quá trình kiểm thử sau thay đổi.

## 1. TLS bảo vệ kết nối bằng những thành phần nào?

TLS (Transport Layer Security) là giao thức bảo vệ dữ liệu khi truyền giữa hai đầu kết nối. Trong một phiên TLS, các bên thương lượng tham số, thiết lập khóa phiên, xác thực danh tính theo cấu hình và sau đó bảo vệ dữ liệu ứng dụng.

Các thành phần chính gồm:

- **Phiên bản giao thức:** xác định bộ quy tắc và khả năng TLS mà hai bên sử dụng.
- **Thỏa thuận khóa:** giúp hai bên thiết lập bí mật chung hoặc khóa phiên.
- **Cipher suite:** xác định thuật toán bảo vệ dữ liệu và hàm băm liên quan theo phiên bản TLS.
- **Thuật toán chữ ký:** dùng để xác minh chữ ký trong quá trình bắt tay hoặc trên chứng chỉ.
- **Chứng chỉ và chuỗi tin cậy:** liên kết khóa công khai với danh tính của máy chủ hoặc client.
- **Chính sách xác thực:** quy định bên nào phải chứng minh danh tính và điều kiện để chấp nhận bằng chứng.
- **Quản lý phiên:** quy định thời hạn phiên, tiếp tục phiên và cách xử lý khi chính sách hoặc thông tin xác thực thay đổi.

Những thành phần này liên quan nhưng không thể thay thế cho nhau. Ví dụ, chọn cipher suite mạnh không sửa được lỗi xác minh tên máy chủ. Chứng chỉ có chữ ký hợp lệ cũng không làm cho một phiên bản TLS yếu trở nên an toàn.

## 2. Chính sách phiên bản TLS

### Ưu tiên TLS 1.3

TLS 1.3 là phiên bản hiện đại với quy trình bắt tay được đơn giản hóa và loại bỏ nhiều cơ chế mật mã cũ. Khi các bên liên lạc hỗ trợ, nên ưu tiên TLS 1.3 cho kết nối mới.

TLS 1.3 chỉ hỗ trợ các bộ mã hóa có xác thực (AEAD), sử dụng cơ chế thỏa thuận khóa hiện đại và không hỗ trợ nhiều lựa chọn cũ từng tồn tại trong TLS 1.2. Việc giảm số lựa chọn giúp thu hẹp bề mặt cấu hình và hạn chế nguy cơ vô tình bật thuật toán yếu.

### Giữ TLS 1.2 khi có nhu cầu tương thích

TLS 1.2 vẫn có thể được cấu hình an toàn nếu giới hạn cipher suite, nhóm trao đổi khóa, chữ ký và các tùy chọn phù hợp. Một số thiết bị hoặc đối tác chưa hỗ trợ TLS 1.3 có thể cần TLS 1.2 trong giai đoạn chuyển tiếp.

Nếu phải hỗ trợ TLS 1.2, nên:

- Chỉ cho phép cipher suite AEAD phù hợp.
- Ưu tiên thỏa thuận khóa tạm thời như ECDHE hoặc DHE với tham số đủ mạnh.
- Loại bỏ trao đổi khóa RSA tĩnh và các bộ mã hóa không có xác thực.
- Giới hạn thuật toán chữ ký và chứng chỉ theo chính sách hiện hành.
- Tắt các tùy chọn cũ không cần thiết và kiểm thử hành vi downgrade.
- Theo dõi client còn phụ thuộc TLS 1.2 để có kế hoạch nâng cấp.

### Loại bỏ SSL và TLS 1.0/1.1

SSL là họ giao thức tiền nhiệm của TLS và không nên được bật cho kết nối mới. TLS 1.0 và TLS 1.1 đã lỗi thời, có giới hạn mật mã và không còn phù hợp làm cấu hình mặc định. Chính sách hiện đại nên từ chối các phiên bản này.

Không nên duy trì phiên bản cũ chỉ vì chưa có danh sách đầy đủ client phụ thuộc. Trước khi loại bỏ, hãy đo lường client thực tế, xác định chủ sở hữu hệ thống cũ và lập thời hạn chuyển đổi. Nếu có ngoại lệ tạm thời, cần giới hạn phạm vi, thời gian, tài nguyên và biện pháp giám sát; không mở rộng ngoại lệ thành chính sách chung.

### Hồ sơ chính sách phiên bản tham khảo

| Phiên bản | Chính sách khuyến nghị | Ghi chú |
|---|---|---|
| TLS 1.3 | Ưu tiên bật | Lựa chọn mặc định cho client và dịch vụ hiện đại |
| TLS 1.2 | Chỉ giữ khi cần tương thích | Giới hạn cipher suite và tham số an toàn |
| TLS 1.1 | Tắt | Phiên bản lỗi thời |
| TLS 1.0 | Tắt | Phiên bản lỗi thời |
| SSL 3.0 và cũ hơn | Tắt | Không dùng cho kết nối bảo mật hiện đại |

Đây là hồ sơ định hướng. Tổ chức cần xác định phiên bản tối thiểu theo yêu cầu bảo mật, tiêu chuẩn ngành và khả năng tương thích thực tế của hệ thống.

## 3. Phân biệt cipher suite, trao đổi khóa và thuật toán chữ ký

Các thuật ngữ thường bị gộp chung thành "thuật toán TLS", nhưng chúng phục vụ các phần khác nhau của kết nối.

### Cipher suite

Cipher suite mô tả bộ thuật toán dùng để bảo vệ dữ liệu trong phiên TLS và, tùy phiên bản, có thể chứa thêm thông tin về xác thực hoặc trao đổi khóa.

Với TLS 1.2, tên cipher suite thường thể hiện cả phương thức trao đổi khóa, phương thức xác thực, thuật toán mã hóa và hàm băm. Ví dụ, một bộ mã hóa ECDHE kết hợp RSA với AES-GCM cho biết các thành phần chính được dùng trong quá trình thiết lập và bảo vệ phiên.

Với TLS 1.3, tên cipher suite chỉ xác định thuật toán AEAD và hàm băm dùng trong quá trình dẫn xuất khóa. Phương thức trao đổi khóa và thuật toán chữ ký xác thực được thương lượng riêng. Vì vậy, không thể đọc tên cipher suite TLS 1.3 rồi kết luận rằng kết nối dùng chứng chỉ RSA hay ECDSA.

### Thỏa thuận khóa

Thỏa thuận khóa tạo bí mật chung để dẫn xuất khóa phiên. Các cơ chế trao đổi khóa tạm thời như ECDHE và DHE hỗ trợ tính bí mật chuyển tiếp khi được dùng đúng cách: việc lộ khóa dài hạn về sau không tự động làm lộ khóa phiên cũ đã được thiết lập bằng bí mật tạm thời.

Không nên dùng trao đổi khóa RSA tĩnh trong cấu hình mới. Cơ chế này không cung cấp tính bí mật chuyển tiếp theo cách thỏa thuận khóa tạm thời hiện đại cung cấp.

### Thuật toán chữ ký

Thuật toán chữ ký được dùng để xác minh bằng chứng xác thực trong quá trình bắt tay và để kiểm tra chữ ký chứng chỉ. Các lựa chọn có thể gồm RSA-PSS, ECDSA và EdDSA khi giao thức, chứng chỉ và hai bên hỗ trợ phù hợp.

Thuật toán chữ ký trong bắt tay TLS và thuật toán đã dùng để CA ký chứng chỉ là hai vấn đề liên quan nhưng riêng biệt. Một chứng chỉ có thể được CA ký bằng một thuật toán, trong khi máy chủ dùng khóa riêng của chủ thể để ký dữ liệu bắt tay bằng thuật toán được thương lượng.

### Bảng phân biệt

| Thành phần | Nhiệm vụ | Ví dụ |
|---|---|---|
| Phiên bản TLS | Quy định bộ quy tắc giao thức | TLS 1.2, TLS 1.3 |
| Thỏa thuận khóa | Thiết lập bí mật chung | ECDHE, DHE |
| Cipher suite | Bảo vệ dữ liệu phiên và hàm băm liên quan | AES-GCM, ChaCha20-Poly1305 cùng hàm băm phù hợp |
| Thuật toán chữ ký | Xác minh chữ ký trong bắt tay hoặc chứng chỉ | RSA-PSS, ECDSA, EdDSA |
| Thuật toán băm | Tạo giá trị băm phục vụ chữ ký hoặc dẫn xuất khóa | SHA-256, SHA-384 |

## 4. Chính sách thuật toán mã hóa

### Ưu tiên AEAD

AEAD (Authenticated Encryption with Associated Data) kết hợp tính bí mật và kiểm tra tính toàn vẹn/xác thực của dữ liệu được bảo vệ. TLS 1.3 chỉ sử dụng các cipher suite AEAD. Với TLS 1.2, nên giới hạn vào các bộ mã hóa AEAD được hỗ trợ và đánh giá phù hợp.

Các lựa chọn thường gặp gồm:

- AES-GCM với khóa có kích thước phù hợp.
- ChaCha20-Poly1305, hữu ích trên các môi trường mà hỗ trợ phần cứng cho AES không thuận lợi.

Không nên chọn thuật toán chỉ dựa trên tốc độ đo được ở một thiết bị. Cần xem xét khả năng hỗ trợ của các bên, triển khai mật mã, cấu hình khóa, quản lý nonce và kết quả đánh giá bảo mật.

### Loại bỏ thuật toán và chế độ lỗi thời

Chính sách hiện đại nên loại bỏ các lựa chọn yếu hoặc không còn phù hợp, chẳng hạn:

- RC4.
- DES và 3DES.
- Các bộ mã hóa export hoặc có kích thước khóa yếu.
- Bộ mã hóa NULL không mã hóa dữ liệu.
- Bộ mã hóa anonymous không xác thực đối tác.
- Các chế độ CBC cũ khi không có lý do tương thích được đánh giá rõ.
- Hàm băm MD5 và SHA-1 cho mục đích chữ ký mới.

Không phải mọi thuật toán có tên cũ đều bị loại khỏi mọi ngữ cảnh giống nhau; cần áp dụng khuyến nghị theo đúng mục đích và hồ sơ giao thức. Tuy nhiên, các lựa chọn trên không nên xuất hiện trong danh sách mặc định cho kết nối hiện đại.

### Nhóm trao đổi khóa và tham số

Với TLS 1.2, nếu giữ lại phiên bản này, nên ưu tiên ECDHE hoặc DHE với nhóm và tham số được đánh giá an toàn. Trong TLS 1.3, các nhóm trao đổi khóa được thương lượng riêng. Hệ thống cần giới hạn vào các nhóm được hỗ trợ rộng rãi và đáp ứng chính sách mật mã của tổ chức.

Không nên tự chọn tham số yếu hoặc tái sử dụng bí mật tạm thời ngoài thiết kế giao thức. Việc tạo khóa ngẫu nhiên, bảo vệ bí mật riêng và sử dụng thư viện mật mã được đánh giá là điều kiện quan trọng.

## 5. Chính sách khóa và chữ ký của chứng chỉ

Chứng chỉ máy chủ hoặc client cần có khóa công khai phù hợp với mục đích sử dụng. Khi lựa chọn loại khóa, phải cân nhắc mức an toàn, hiệu năng, khả năng tương thích và yêu cầu của các bên xác minh.

### RSA

RSA được hỗ trợ rộng rãi trong nhiều hệ thống. Khi dùng RSA, cần chọn kích thước khóa và thuật toán chữ ký phù hợp với tiêu chuẩn hiện hành. Trong TLS 1.3, chữ ký bắt tay dùng RSA-PSS cho khóa RSA; không nên nhầm điều này với việc CA đã ký chứng chỉ bằng RSA-PSS hay RSA PKCS#1.

### ECDSA và EdDSA

ECDSA có thể cung cấp chữ ký với kích thước khóa và chữ ký gọn hơn so với RSA ở các mức an toàn tương đương theo tham số phù hợp. EdDSA là một họ chữ ký hiện đại, nhưng khả năng hỗ trợ phụ thuộc phiên bản giao thức, thư viện và môi trường của các bên.

Không nên chọn loại khóa chỉ vì nó mới hơn. Cần xác minh client mục tiêu có thể kiểm tra chứng chỉ, xử lý thuật toán chữ ký và hoàn tất bắt tay với loại khóa đó.

### Chữ ký của CA và chữ ký của chủ thể

Phải phân biệt:

- Chữ ký của CA trên chứng chỉ: bảo vệ tính toàn vẹn của nội dung chứng chỉ và liên kết chứng chỉ với CA phát hành.
- Chữ ký của chủ thể trong TLS handshake: chứng minh bên đang kết nối kiểm soát khóa riêng tương ứng với chứng chỉ, theo giao thức và thuật toán được thương lượng.

Một chứng chỉ có thể được ký bởi CA đáng tin nhưng bên trình chứng chỉ không kiểm soát khóa riêng. Vì vậy, xác minh chữ ký chứng chỉ không thay thế việc xác thực trong bắt tay.

## 6. Cấu hình xác thực máy chủ

Trong mô hình TLS phổ biến, client xác minh máy chủ để chắc chắn đang kết nối tới đúng dịch vụ.

### Chứng chỉ phải đại diện đúng danh tính dịch vụ

Client cần xác minh tên máy chủ hoặc danh tính dịch vụ dựa trên Subject Alternative Name (SAN) theo quy tắc xác minh tên áp dụng. Không nên chỉ dựa vào Common Name như một cách thay thế tổng quát cho SAN.

Các điều kiện quan trọng gồm:

- Tên dịch vụ client yêu cầu phải khớp SAN phù hợp.
- Chứng chỉ nằm trong khoảng Not Before và Not After.
- Chuỗi chứng nhận dẫn tới điểm tin cậy được chấp nhận.
- Mục đích sử dụng phù hợp, thường bao gồm EKU serverAuth khi EKU được chỉ định.
- Key Usage và loại khóa cho phép hoạt động ký cần thiết.
- Trạng thái thu hồi được kiểm tra theo chính sách.
- Các ràng buộc CA, Name Constraints và critical extensions được thực thi.

### SNI không thay thế xác minh tên

Server Name Indication (SNI) cho phép client cho máy chủ biết tên dịch vụ mà client muốn truy cập trong quá trình bắt tay. Điều này giúp máy chủ chọn chứng chỉ phù hợp khi lưu trữ nhiều tên trên cùng địa chỉ.

SNI chỉ là thông tin định tuyến/chọn cấu hình ở phía máy chủ. Client vẫn phải tự xác minh chứng chỉ được nhận có đại diện đúng tên mà nó yêu cầu hay không. Không được xem việc máy chủ trả chứng chỉ theo SNI là bằng chứng danh tính đã hợp lệ.

### Không bỏ qua lỗi chứng chỉ

Nếu chứng chỉ sai tên, hết hạn, chuỗi không tin cậy hoặc chữ ký không hợp lệ, client không nên tiếp tục kết nối như thể xác thực đã thành công. Cơ chế bỏ qua lỗi để "cho chạy" làm mất ý nghĩa xác thực máy chủ và có thể mở đường cho tấn công xen giữa.

## 7. Cấu hình xác thực client và TLS hai chiều

Trong một số hệ thống, máy chủ cũng cần xác minh danh tính client. Cơ chế này thường được gọi là xác thực TLS hai chiều (mutual TLS hoặc mTLS).

### Khi nào cần mTLS?

mTLS phù hợp khi hai đầu kết nối là các dịch vụ, thiết bị hoặc tổ chức cần nhận diện lẫn nhau bằng chứng chỉ. Ví dụ:

- Dịch vụ nội bộ gọi API của một dịch vụ khác.
- Thiết bị được quản lý kết nối tới cổng dịch vụ.
- Đối tác doanh nghiệp kết nối qua một kênh được kiểm soát.
- Tác vụ tự động cần xác thực mà không dựa vào mật khẩu tương tác.

Không phải mọi kết nối người dùng cuối đều cần mTLS. Cần xác định danh tính nào phải được chứng minh và cách cấp, bảo vệ, thu hồi chứng chỉ client.

### Điều kiện xác minh chứng chỉ client

Máy chủ xác minh client cần:

1. Yêu cầu chứng chỉ khi chính sách đòi hỏi xác thực bằng chứng chỉ.
2. Xây dựng và xác minh chuỗi tới CA hoặc tập tin cậy dành cho client.
3. Kiểm tra thời hạn, trạng thái thu hồi và chữ ký.
4. Kiểm tra EKU clientAuth khi EKU được chỉ định.
5. Kiểm tra Key Usage và loại khóa theo mục đích xác thực.
6. Ánh xạ danh tính chứng chỉ sang một danh tính hoặc hồ sơ được quản lý.
7. Áp dụng phân quyền riêng cho hành động và tài nguyên mà client yêu cầu.

Không nên dùng chung một tập CA tin cậy quá rộng cho mọi loại client nếu hệ thống có thể giới hạn theo đối tác, môi trường hoặc mục đích.

### Yêu cầu bắt buộc và tùy chọn

Máy chủ có thể được cấu hình để yêu cầu chứng chỉ client bắt buộc hoặc cho phép client không trình chứng chỉ trong một số trường hợp. Hai chế độ có ý nghĩa khác nhau:

- **Bắt buộc:** kết nối không được xác thực nếu client không cung cấp chứng chỉ hợp lệ theo yêu cầu.
- **Tùy chọn:** máy chủ có thể tiếp tục bắt tay khi client không gửi chứng chỉ; ứng dụng phải phân biệt kết nối đã xác thực bằng chứng chỉ với kết nối không có danh tính client được xác minh.

Nếu ứng dụng coi một kết nối không có chứng chỉ như đã xác thực, cấu hình tùy chọn có thể tạo lỗ hổng phân quyền. Phải ràng buộc rõ trạng thái xác thực TLS với quyết định truy cập ở tầng ứng dụng.

## 8. Xác thực TLS và phân quyền ứng dụng

TLS xác thực một hoặc hai đầu kết nối theo cấu hình, nhưng không tự quyết định người dùng hoặc dịch vụ được phép làm gì trong ứng dụng.

Ví dụ, một client có chứng chỉ hợp lệ được phép thiết lập mTLS tới cổng API. Điều đó không có nghĩa client được quyền đọc mọi hồ sơ hoặc gọi mọi chức năng quản trị. Ứng dụng vẫn cần ánh xạ danh tính đã xác thực tới quyền cụ thể.

Chính sách phân quyền có thể dựa trên:

- Danh tính hoặc nhóm của client.
- Vai trò và phạm vi trách nhiệm.
- Tài nguyên và hành động được yêu cầu.
- Môi trường, trạng thái thiết bị và mức rủi ro.
- Thời hạn hoặc mục đích của phiên.

Không nên dùng riêng tên Subject hoặc một chuỗi tùy ý trong chứng chỉ làm quyền truy cập. Danh tính cần được xác minh, ánh xạ theo quy tắc rõ ràng và quản lý vòng đời.

## 9. Session resumption và 0-RTT

TLS hỗ trợ tiếp tục phiên để giảm chi phí bắt tay khi hai bên đã thiết lập kết nối trước đó. Session resumption có thể dùng session ticket hoặc pre-shared key (PSK) được thiết lập từ phiên trước.

### Ảnh hưởng tới xác thực

Khi tiếp tục phiên, một số bước của bắt tay đầy đủ có thể được bỏ qua, bao gồm việc gửi lại chứng chỉ và thực hiện lại toàn bộ xác thực chứng chỉ. Vì vậy, hệ thống cần hiểu phiên tiếp tục được ràng buộc với danh tính và chính sách nào, thời hạn ticket là bao lâu và khi nào phải yêu cầu xác thực đầy đủ trở lại.

Khi chứng chỉ bị thu hồi, tài khoản bị vô hiệu hóa hoặc quyền thay đổi, chỉ thu hồi chứng chỉ chưa chắc đã kết thúc mọi phiên đã được thiết lập trước đó. Cần có cơ chế giới hạn thời hạn session ticket, thu hồi hoặc xoay khóa ticket theo khả năng triển khai, và chặn phiên ở tầng ứng dụng khi cần.

### 0-RTT trong TLS 1.3

TLS 1.3 có thể cho phép dữ liệu sớm (0-RTT) được gửi trong quá trình tiếp tục phiên trước khi hoàn tất bắt tay mới. Dữ liệu 0-RTT có rủi ro phát lại (replay): kẻ tấn công có thể khiến một yêu cầu sớm được gửi lại trong một số điều kiện.

Không nên cho phép thao tác có tác dụng phụ hoặc giao dịch nhạy cảm qua 0-RTT nếu ứng dụng không có cơ chế chống phát lại phù hợp. Tổ chức có thể tắt 0-RTT hoặc chỉ cho phép các yêu cầu an toàn, có tính lặp lại được kiểm soát. Cần đánh giá riêng khả năng hỗ trợ và chính sách của cả hai bên.

## 10. Cấu hình TLS an toàn theo lớp

Một chính sách có thể được tổ chức theo các lớp sau:

| Lớp | Cấu hình cần xác định | Mục tiêu |
|---|---|---|
| Phiên bản | Ưu tiên TLS 1.3, chỉ giữ TLS 1.2 khi cần | Loại bỏ giao thức lỗi thời |
| Cipher suite | Chỉ cho phép AEAD và bộ mã hóa được phê duyệt | Bảo vệ bí mật và toàn vẹn dữ liệu |
| Trao đổi khóa | Ưu tiên cơ chế tạm thời và nhóm an toàn | Hỗ trợ tính bí mật chuyển tiếp |
| Chữ ký | Giới hạn thuật toán và tham số theo tiêu chuẩn hiện hành | Xác thực bắt tay và chứng chỉ |
| Chứng chỉ | SAN, EKU, Key Usage, thời hạn và chuỗi phù hợp | Liên kết khóa với đúng danh tính và mục đích |
| Tin cậy | Quản lý trust store và CA theo phạm vi | Tránh chấp nhận CA không cần thiết |
| Thu hồi | Xác định OCSP, stapling, CRL hoặc chính sách khác | Phát hiện chứng chỉ không còn được tin cậy |
| Client authentication | Xác định có cần mTLS và CA client riêng không | Xác thực đúng chủ thể kết nối |
| Phiên | Giới hạn resumption, ticket và 0-RTT | Kiểm soát vòng đời xác thực |
| Vận hành | Giám sát, kiểm thử và lịch rà soát | Duy trì cấu hình theo thời gian |

### Ví dụ hồ sơ chính sách tham khảo

Một hồ sơ chính sách cho dịch vụ hiện đại có thể đặt các yêu cầu sau:

- Cho phép TLS 1.3; giữ TLS 1.2 nếu có client được hỗ trợ chưa thể nâng cấp.
- Không cho phép SSL, TLS 1.0 hoặc TLS 1.1.
- Với TLS 1.2, chỉ bật các cipher suite AEAD đã được phê duyệt và trao đổi khóa tạm thời.
- Với TLS 1.3, giới hạn vào các cipher suite AEAD và nhóm trao đổi khóa được tổ chức chấp thuận.
- Chỉ chấp nhận chữ ký và khóa chứng chỉ đáp ứng tiêu chuẩn hiện hành.
- Luôn xác minh SAN, chuỗi chứng nhận, thời hạn, mục đích sử dụng và trạng thái thu hồi theo chính sách.
- Bật mTLS cho các kết nối dịch vụ hoặc thiết bị cần danh tính client rõ ràng.
- Không bỏ qua lỗi xác minh chứng chỉ.
- Giới hạn thời hạn phiên tiếp tục và đánh giá rủi ro 0-RTT.

Đây là hồ sơ khái niệm, không phải danh sách cấu hình sao chép nguyên trạng cho mọi môi trường. Tổ chức cần tham chiếu tiêu chuẩn mật mã và hướng dẫn cấu hình đang áp dụng, sau đó kiểm tra với client và hạ tầng thực tế.

## 11. Kiểm thử trước và sau khi thay đổi chính sách

Thay đổi phiên bản TLS, thuật toán hoặc yêu cầu xác thực có thể ảnh hưởng đến client, đối tác và dịch vụ phụ thuộc. Trước khi triển khai rộng, cần kiểm thử cả điều kiện thành công và thất bại.

### Kiểm thử phiên bản và thuật toán

- Xác nhận kết nối mới thương lượng TLS 1.3 khi cả hai bên hỗ trợ.
- Xác nhận TLS 1.2 chỉ được dùng khi chính sách cho phép và cipher suite thuộc danh sách phê duyệt.
- Xác nhận SSL, TLS 1.0 và TLS 1.1 bị từ chối.
- Xác nhận cipher suite, nhóm trao đổi khóa và chữ ký yếu không được thương lượng.
- Kiểm tra hành vi khi client chỉ hỗ trợ lựa chọn không còn được phép.
- Kiểm tra không có cấu hình fallback vô tình hạ mức bảo vệ.

### Kiểm thử xác thực chứng chỉ

- Chứng chỉ đúng tên và chuỗi tin cậy được chấp nhận.
- Chứng chỉ sai SAN bị từ chối.
- Chứng chỉ hết hạn hoặc chưa đến Not Before bị từ chối.
- Chứng chỉ không đúng mục đích sử dụng bị từ chối.
- Chứng chỉ bị thu hồi được xử lý theo chính sách.
- Chứng chỉ thiếu bằng chứng kiểm soát khóa riêng không được xem là đã xác thực.
- Client không có chứng chỉ bị từ chối khi mTLS bắt buộc.
- Client có chứng chỉ từ CA không được phép bị từ chối.

### Kiểm thử vận hành

- Kiểm tra gia hạn chứng chỉ và thay khóa không làm gián đoạn ngoài kế hoạch.
- Kiểm tra các nút kết thúc TLS có cùng chính sách.
- Kiểm tra session resumption sau khi thay đổi chứng chỉ hoặc quyền.
- Kiểm tra hành vi khi ticket hết hạn hoặc bị vô hiệu hóa.
- Kiểm tra 0-RTT không cho phép phát lại thao tác nhạy cảm.
- Ghi nhận lỗi theo nguyên nhân để hỗ trợ khắc phục.

## 12. Giám sát và quản lý ngoại lệ

Chính sách TLS cần được giám sát liên tục. Các chỉ số hữu ích gồm:

- Tỷ lệ kết nối theo phiên bản TLS.
- Cipher suite và nhóm trao đổi khóa được thương lượng.
- Lỗi xác minh chứng chỉ theo nguyên nhân: sai tên, hết hạn, chuỗi không tin cậy, thu hồi hoặc sai mục đích.
- Số kết nối mTLS thành công và thất bại theo nhóm client.
- Số client còn phụ thuộc TLS 1.2 hoặc cấu hình cũ.
- Tình trạng gia hạn chứng chỉ, cập nhật CA và thay khóa.
- Tỷ lệ phiên tiếp tục và mức sử dụng 0-RTT nếu được bật.

Ngoại lệ tương thích cần có chủ sở hữu, lý do, phạm vi, biện pháp giảm thiểu và ngày hết hạn. Không nên có ngoại lệ vô thời hạn hoặc bật lại thuật toán yếu trên toàn bộ dịch vụ để hỗ trợ một client chưa được nâng cấp.

Khi ngoại lệ kết thúc, cần xác nhận client đã được nâng cấp hoặc loại khỏi phạm vi truy cập, sau đó gỡ cấu hình ngoại lệ và kiểm tra lại chính sách hiệu lực.

## 13. Những lỗi thường gặp

- **Chỉ bật TLS mà không giới hạn phiên bản:** hệ thống có thể vẫn chấp nhận giao thức lỗi thời.
- **Nhầm cipher suite với thuật toán chữ ký:** TLS 1.3 thương lượng các thành phần này riêng biệt.
- **Giữ bộ mã hóa yếu để tương thích vô thời hạn:** ngoại lệ trở thành cấu hình mặc định và làm giảm an toàn chung.
- **Chọn thuật toán hiện đại nhưng bỏ qua client:** client không hỗ trợ có thể không kết nối được; cần quản lý chuyển đổi có thời hạn.
- **Xác minh chữ ký chứng chỉ nhưng không kiểm tra SAN:** kết nối có thể tới sai danh tính.
- **Coi SNI là bằng chứng xác thực:** SNI giúp chọn chứng chỉ, client vẫn phải kiểm tra tên.
- **Bật mTLS tùy chọn nhưng coi mọi kết nối là đã xác thực:** kết nối không có chứng chỉ có thể đi vào ứng dụng nếu không kiểm tra trạng thái.
- **Dùng một CA tin cậy quá rộng cho mọi client:** tăng phạm vi chứng chỉ có thể được chấp nhận.
- **Quên thu hồi phiên sau sự cố:** session ticket hoặc token có thể tiếp tục đại diện cho danh tính cũ.
- **Cho phép 0-RTT với thao tác nhạy cảm:** có thể tạo rủi ro phát lại.
- **Bỏ qua lỗi chứng chỉ trong môi trường thật:** làm mất khả năng xác thực đối tác và tạo nguy cơ tấn công xen giữa.

## 14. Bài tập tự kiểm tra

1. Một hệ thống hỗ trợ TLS 1.3 nhưng vẫn bật TLS 1.0 để tương thích với một thiết bị cũ. Hãy đề xuất cách đánh giá, giới hạn ngoại lệ và kế hoạch loại bỏ.
2. Giải thích vì sao tên cipher suite TLS 1.3 không cho biết chứng chỉ dùng RSA hay ECDSA.
3. Một dịch vụ dùng TLS 1.2. Hãy nêu các điều kiện cần có để giữ phiên bản này trong chính sách hiện đại.
4. Một client nhận chứng chỉ có chữ ký CA hợp lệ nhưng SAN không khớp tên dịch vụ. Kết nối có được chấp nhận không? Vì sao?
5. Một API yêu cầu mTLS nhưng cấu hình client certificate là tùy chọn. Phân tích rủi ro nếu tầng ứng dụng không phân biệt client có chứng chỉ và không có chứng chỉ.
6. Một chứng chỉ client bị thu hồi nhưng session ticket vẫn còn hiệu lực. Hãy nêu những cơ chế cần xem xét để ngăn phiên cũ tiếp tục được dùng.
7. Một dịch vụ muốn bật 0-RTT để giảm độ trễ. Xác định loại thao tác có thể an toàn hơn và loại thao tác cần chống phát lại hoặc không nên cho phép qua 0-RTT.
8. Xây dựng bảng kiểm thử sau khi thay đổi chính sách TLS, gồm phiên bản, cipher suite, xác thực máy chủ, mTLS, thu hồi, session resumption và giám sát.

## Kết luận

Chính sách TLS an toàn cần phối hợp phiên bản giao thức, cipher suite, trao đổi khóa, thuật toán chữ ký, chứng chỉ và yêu cầu xác thực. Nên ưu tiên TLS 1.3, chỉ duy trì TLS 1.2 khi cần tương thích và loại bỏ các phiên bản cùng thuật toán lỗi thời. Xác thực máy chủ phải kiểm tra danh tính, chuỗi tin cậy, thời hạn, mục đích và trạng thái chứng chỉ; mTLS cần được bật khi hệ thống yêu cầu xác minh client. Session resumption và 0-RTT cũng phải được đưa vào mô hình quản lý xác thực. Kiểm thử, giám sát và thời hạn cho ngoại lệ giúp chính sách tiếp tục hiệu lực khi hệ thống thay đổi.
