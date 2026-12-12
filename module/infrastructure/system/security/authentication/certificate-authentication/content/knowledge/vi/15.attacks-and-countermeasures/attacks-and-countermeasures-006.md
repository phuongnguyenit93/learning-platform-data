# Làm cạn tài nguyên khi bắt tay và xử lý chuỗi chứng chỉ

Quá trình xác thực bằng chứng chỉ đòi hỏi nhiều thao tác trước khi một kết nối được phép trao đổi dữ liệu ứng dụng. Hai bên phải thương lượng tham số mật mã, thực hiện các phép toán khóa công khai, phân tích chứng chỉ, xây dựng và xác minh đường dẫn tin cậy, kiểm tra mục đích sử dụng và có thể truy vấn trạng thái thu hồi. Những công việc này tiêu thụ CPU, bộ nhớ, kết nối mạng, bộ mô tả tệp, luồng xử lý và tài nguyên của các dịch vụ phụ thuộc.

Kẻ tấn công có thể lợi dụng sự chênh lệch giữa chi phí xử lý mà bên gửi phải bỏ ra và chi phí mà máy chủ phải chịu. Một lượng lớn kết nối chưa xác thực, thông điệp bắt tay chậm hoặc chứng chỉ phức tạp có thể làm cạn tài nguyên, khiến người dùng hợp lệ không thể kết nối. Nguy cơ tăng khi mỗi lần xác minh đều kích hoạt tra cứu CA, CRL, OCSP hoặc dịch vụ danh tính bên ngoài.

Phòng vệ cần kết hợp giới hạn tài nguyên, kiểm soát số kết nối, xác minh chứng chỉ có ngân sách rõ ràng, cache an toàn, bảo vệ dịch vụ phụ thuộc và giám sát theo từng giai đoạn. Các biện pháp phải giữ nguyên yêu cầu xác thực: khi hệ thống quá tải hoặc không thể xác minh một chứng chỉ, không được coi chứng chỉ đó là hợp lệ chỉ để duy trì khả dụng.

Bài học này trình bày các nguyên tắc bảo mật tổng quát, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Mục tiêu và bề mặt tài nguyên cần bảo vệ

Một kết nối TLS có thể tiêu thụ tài nguyên ở nhiều lớp. Tấn công làm cạn tài nguyên (resource exhaustion) không nhất thiết phải phá mật mã hoặc chiếm quyền hệ thống. Chỉ cần khiến hệ thống phải thực hiện nhiều công việc hơn khả năng phục vụ, dịch vụ đã có thể suy giảm hoặc ngừng hoạt động.

| Tài nguyên | Công việc có thể tiêu thụ tài nguyên | Tác động khi cạn kiệt |
| --- | --- | --- |
| Băng thông mạng | Nhận kết nối, thông điệp bắt tay hoặc dữ liệu lặp lại với lưu lượng lớn. | Nghẽn đường truyền, mất gói và tăng độ trễ. |
| CPU | Trao đổi khóa, ký/xác minh chữ ký, tính hàm băm và xử lý chứng chỉ. | Tăng tải xử lý, kéo dài thời gian bắt tay. |
| Bộ nhớ | Giữ trạng thái kết nối, transcript, chứng chỉ và cấu trúc đường dẫn. | Tăng sử dụng bộ nhớ, có thể gây lỗi cấp phát hoặc dừng tiến trình. |
| Kết nối và bộ mô tả tệp | Duy trì nhiều socket hoặc phiên chưa hoàn tất. | Không thể tiếp nhận kết nối hợp lệ mới. |
| Luồng và hàng đợi | Mỗi kết nối chiếm luồng, tác vụ hoặc vị trí chờ. | Tắc nghẽn xử lý, tăng thời gian chờ và timeout dây chuyền. |
| Dịch vụ CA/OCSP/CRL | Truy vấn trạng thái, tải chứng chỉ trung gian hoặc lấy thông tin tin cậy. | Dịch vụ phụ thuộc quá tải hoặc không khả dụng. |
| Kho dữ liệu và cache | Tạo quá nhiều mục cache, truy vấn registry hoặc ghi log. | Tăng độ trễ, tiêu thụ dung lượng và giảm hiệu quả cache. |

Mục tiêu phòng vệ là giữ chi phí của mỗi yêu cầu trong một ngân sách có giới hạn, bảo đảm một nhóm kết nối không thể chiếm toàn bộ tài nguyên và duy trì đủ năng lực cho các kết nối hợp lệ.

## 2. Vì sao bắt tay TLS có thể trở thành điểm tiêu thụ tài nguyên?

Trước khi xác thực hoàn tất, máy chủ chưa biết chắc bên kết nối là ai. Tuy vậy, máy chủ vẫn phải nhận và phân tích dữ liệu, duy trì trạng thái, thương lượng tham số và thực hiện một số phép toán mật mã. Một client chưa xác thực có thể buộc server làm nhiều việc trước khi bị từ chối.

Các công việc tốn tài nguyên có thể gồm:

- Phân tích ClientHello, extension, nhóm khóa và danh sách thuật toán.
- Tạo tham số bắt tay và dẫn xuất bí mật phiên.
- Thực hiện phép toán trao đổi khóa và xác minh chữ ký.
- Tạo, mã hóa và gửi chuỗi chứng chỉ của máy chủ.
- Xử lý chứng chỉ máy khách nếu xác thực hai chiều được yêu cầu.
- Xây dựng đường dẫn chứng chỉ và kiểm tra các ràng buộc CA.
- Kiểm tra Key Usage, Extended Key Usage, tên, chính sách và thời hạn.
- Truy vấn CRL/OCSP hoặc nguồn dữ liệu quản trị.

Chi phí không phân bố đều giữa các giai đoạn. Một số kiểm tra có thể diễn ra trước khi danh tính được xác thực; những kiểm tra khác chỉ diễn ra sau khi nhận chứng chỉ. Kẻ tấn công có thể tập trung vào giai đoạn mà server đã phải tiêu thụ đáng kể tài nguyên nhưng chưa có đủ thông tin để áp dụng giới hạn theo principal.

### 2.1. Chênh lệch chi phí giữa bên gửi và bên nhận

Một thông điệp nhỏ có thể kích hoạt nhiều bước xử lý ở phía server. Ví dụ, một yêu cầu kết nối có thể khiến server phân tích tham số, tạo trạng thái phiên, thực hiện phép toán mật mã và gửi chuỗi chứng chỉ. Nếu bên gửi không cần hoàn tất bắt tay, chi phí mà nó chịu có thể thấp hơn nhiều so với chi phí server đã bỏ ra.

Đây là dạng bất cân xứng tài nguyên. Phòng vệ cần hạn chế số lượng yêu cầu chưa xác thực, giảm trạng thái được giữ trước khi chứng minh khả năng phản hồi và đặt giới hạn cho các bước xử lý tốn kém.

### 2.2. Tấn công kết nối chậm và bắt tay không hoàn tất

Một client có thể mở kết nối rồi gửi dữ liệu rất chậm hoặc dừng giữa quá trình bắt tay. Mỗi kết nối có thể giữ socket, bộ nhớ, trạng thái timeout và vị trí trong hàng đợi. Nếu server chờ quá lâu hoặc giữ quá nhiều kết nối đồng thời, tài nguyên dành cho client hợp lệ sẽ giảm.

Giới hạn thời gian đọc, thời gian hoàn tất bắt tay, số kết nối đang chờ và tổng thời gian sống của kết nối chưa xác thực giúp giảm rủi ro. Timeout phải đủ để hỗ trợ độ trễ mạng hợp lệ nhưng không được kéo dài vô hạn.

## 3. Tấn công vào xử lý chứng chỉ và xây dựng đường dẫn

Xác minh chứng chỉ không chỉ là kiểm tra một chữ ký. Bên xác minh có thể phải phân tích nhiều chứng chỉ, thử các đường dẫn CA thay thế, kiểm tra extension và đánh giá chính sách. Chuỗi dài, nhiều nhánh hoặc cấu trúc bất thường có thể làm tăng chi phí xử lý.

Các tình huống rủi ro gồm:

- Chuỗi chứa nhiều chứng chỉ trung gian hơn mức cần thiết.
- Có nhiều chứng chỉ ứng viên cùng có thể nối với một issuer.
- Nhiều đường dẫn chéo (cross-signed) khiến bộ xác minh phải thử nhiều nhánh.
- Chứng chỉ có kích thước lớn hoặc nhiều extension cần phân tích.
- Chuỗi không hoàn chỉnh khiến hệ thống tìm kiếm thêm chứng chỉ trung gian.
- Dữ liệu ASN.1 hoặc cấu trúc chứng chỉ bất thường kích hoạt đường xử lý lỗi tốn tài nguyên.
- Nhiều yêu cầu lặp lại cùng buộc hệ thống xây dựng lại một đường dẫn giống nhau.

Một đường dẫn chứng chỉ hợp lệ về mặt cấu trúc vẫn có thể quá tốn kém để xử lý nếu không có giới hạn. Bộ xác minh cần đặt ngân sách cho độ sâu đường dẫn, số chứng chỉ ứng viên, tổng kích thước dữ liệu, số nhánh cần thử và thời gian xử lý.

### 3.1. Giới hạn độ sâu và số lượng chứng chỉ

Hệ thống nên xác định giới hạn hợp lý cho:

- Số chứng chỉ được chấp nhận trong một chuỗi do peer gửi.
- Độ sâu tối đa của đường dẫn cần xây dựng.
- Tổng số byte của chuỗi và từng chứng chỉ.
- Số đường dẫn ứng viên hoặc nhánh được thử.
- Thời gian CPU và thời gian tường dành cho một lần xác minh.

Giới hạn cần phù hợp với cấu trúc PKI thực tế. Đặt giới hạn quá thấp có thể làm hỏng kết nối hợp lệ với chuỗi CA nhiều tầng; đặt quá cao có thể mở rộng bề mặt tiêu thụ tài nguyên. Khi vượt giới hạn, hệ thống nên từ chối với lỗi xác minh có thể quan sát và ghi nhận, không âm thầm bỏ qua một phần chuỗi.

### 3.2. Xử lý chứng chỉ và extension bất thường

Parser chứng chỉ phải xử lý dữ liệu không tin cậy. Cần dùng thành phần đã được kiểm chứng, cập nhật bản vá và có giới hạn về kích thước, số lượng extension cùng độ phức tạp cấu trúc. Dữ liệu lỗi phải được từ chối sớm, không khiến tiến trình lặp vô hạn, cấp phát bộ nhớ không giới hạn hoặc ghi log khối lượng lớn.

Không nên tự viết parser mật mã hoặc xử lý ASN.1 tùy tiện trong đường kết nối quan trọng. Nếu thành phần xác minh có lỗi xử lý dữ liệu bất thường, nó có thể trở thành điểm DoS ngay cả khi thuật toán mật mã nền tảng vẫn an toàn.

## 4. Tra cứu AIA, CRL và OCSP có thể tạo thành điểm nghẽn

Quá trình xác minh có thể cần dữ liệu từ bên ngoài:

- AIA có thể cung cấp vị trí lấy chứng chỉ CA phát hành hoặc thông tin dịch vụ trạng thái.
- CRL cung cấp danh sách chứng chỉ đã bị thu hồi.
- OCSP trả lời trạng thái của một chứng chỉ cụ thể.

Nếu mỗi lần bắt tay đều tạo truy vấn mạng mới, một lượng lớn yêu cầu có thể làm quá tải responder, dịch vụ CA, DNS hoặc hệ thống mạng. Độ trễ của dịch vụ phụ thuộc cũng kéo dài thời gian xác minh và giữ tài nguyên của kết nối ban đầu.

### 4.1. Kiểm soát việc tải chứng chỉ trung gian qua AIA

Không nên để dữ liệu AIA trong một chứng chỉ chưa tin cậy tùy ý điều khiển việc tải dữ liệu từ mọi địa chỉ. Việc tự động truy cập URL bên ngoài có thể gây ra truy vấn không mong muốn, tiêu thụ tài nguyên hoặc truy cập vào vùng mạng không được phép.

Các biện pháp kiểm soát:

- Chỉ cho phép nguồn tải chứng chỉ trung gian nằm trong danh sách hoặc miền được quản lý.
- Đặt timeout, giới hạn kích thước phản hồi và giới hạn số lần chuyển hướng.
- Giới hạn số yêu cầu đồng thời và số lần thử lại.
- Cache chứng chỉ trung gian đã xác minh theo khóa nhận diện phù hợp.
- Không coi chứng chỉ tải được là đáng tin trước khi xác minh chữ ký và đường dẫn.
- Có thể phân phối trước intermediate cần thiết qua kênh quản trị thay vì tải trong mỗi lần bắt tay.

### 4.2. Kiểm tra CRL

CRL lớn có thể tiêu tốn băng thông, bộ nhớ và thời gian phân tích. Nếu hệ thống tải CRL thường xuyên hoặc tải lại khi cache hết hạn, nhiều kết nối đồng thời có thể tạo ra đợt tải tăng đột biến.

Nên tải và cập nhật CRL theo lịch phù hợp, xác minh chữ ký, kiểm tra thời hạn, cache dữ liệu hợp lệ và giới hạn kích thước. Việc cập nhật cần có cơ chế thay thế an toàn để hệ thống không dùng dữ liệu một phần hoặc dữ liệu đã hỏng.

### 4.3. Truy vấn OCSP

Nếu mỗi kết nối kích hoạt một truy vấn OCSP riêng, responder có thể trở thành điểm nghẽn. Các truy vấn đồng thời cũng có thể kéo dài thời gian bắt tay khi responder chậm hoặc không khả dụng.

Biện pháp gồm:

- Dùng cache trạng thái với khóa cache gắn đúng issuer và serial của chứng chỉ.
- Kiểm tra chữ ký, responder được ủy quyền và độ mới trước khi cache hoặc sử dụng phản hồi.
- Đặt timeout và giới hạn số truy vấn đồng thời.
- Gộp các truy vấn tương đương khi nhiều kết nối cùng kiểm tra một chứng chỉ.
- Dùng OCSP stapling khi phù hợp để giảm số truy vấn trực tiếp từ client đến responder.
- Theo dõi độ mới của cache và chủ động cập nhật trước khi hết hạn.

Không được coi timeout OCSP là trạng thái `good`. Chính sách hard-fail hoặc soft-fail phải được xác định rõ theo mức rủi ro; lỗi xác minh chữ ký hoặc phản hồi sai CertID không được bỏ qua như một lỗi mạng thông thường.

## 5. Tấn công từ lượng lớn kết nối chưa xác thực

Một dịch vụ công khai có thể nhận nhiều kết nối TLS từ cùng một nguồn, nhiều nguồn phân tán hoặc các địa chỉ nguồn bị giả mạo ở những môi trường cho phép. Nếu mọi kết nối đều được cấp trạng thái và xử lý như nhau, một nhóm yêu cầu chưa xác thực có thể chiếm hết socket, luồng hoặc hàng đợi.

Các kiểm soát thường dùng:

- Giới hạn kết nối đồng thời toàn cục và theo nguồn mạng.
- Giới hạn tốc độ tạo kết nối mới và tốc độ bắt đầu bắt tay.
- Đặt quota riêng cho các vùng mạng, tenant hoặc loại client đã được nhận diện.
- Dùng hàng đợi có giới hạn và chính sách từ chối sớm khi quá tải.
- Dành một phần năng lực cho hoạt động quản trị và health check được xác thực.
- Phân phối tải qua nhiều điểm kết thúc có giới hạn và giám sát chung.
- Dùng dịch vụ giảm thiểu DDoS ở lớp mạng khi lưu lượng vượt khả năng của hạ tầng ứng dụng.

Giới hạn theo địa chỉ IP có thể giúp giảm tải nhưng không đủ làm ranh giới duy nhất. Nhiều người dùng hợp lệ có thể dùng chung NAT; đối thủ có thể phân tán nguồn; địa chỉ IP không phải danh tính đã xác thực. Cần kết hợp nhiều tín hiệu và tránh khóa nhầm một mạng dùng chung chỉ vì một client có hành vi bất thường.

## 6. Giảm trạng thái trước khi xác thực hoàn tất

Một chiến lược quan trọng là không cấp phát trạng thái đắt tiền cho mọi yêu cầu ban đầu. Với giao thức và kiến trúc hỗ trợ, cơ chế cookie hoặc retry có thể yêu cầu bên kết nối chứng minh khả năng nhận phản hồi trước khi server giữ nhiều trạng thái cho phiên.

Trong TLS 1.3, cơ chế HelloRetryRequest có thể dùng extension cookie để ràng buộc lần thử tiếp theo với một yêu cầu trước đó. Với DTLS, cookie exchange được thiết kế để giảm nguy cơ server phải giữ trạng thái cho các địa chỉ nguồn chưa chứng minh khả năng nhận gói phản hồi. Việc sử dụng cụ thể phụ thuộc giao thức và thành phần triển khai.

Các cơ chế này giúp giảm một số dạng giả mạo nguồn và chiếm trạng thái, nhưng không loại bỏ mọi tấn công DoS. Kẻ tấn công vẫn có thể hoàn thành bước thử thách hoặc tạo tải sau khi được chấp nhận. Vì vậy, vẫn cần rate limit, quota, timeout và giới hạn xử lý chứng chỉ.

### 6.1. Admission control và hàng đợi có giới hạn

Admission control quyết định có tiếp nhận thêm công việc hay không dựa trên mức sử dụng tài nguyên hiện tại. Khi CPU, bộ nhớ hoặc số phiên đang xử lý vượt ngưỡng, hệ thống có thể từ chối sớm, trì hoãn hoặc phân phối sang năng lực khác.

Hàng đợi không giới hạn chỉ chuyển tình trạng quá tải thành độ trễ ngày càng lớn và tiêu thụ bộ nhớ. Hàng đợi cần có giới hạn kích thước, thời gian chờ tối đa, ưu tiên hợp lý và cách từ chối rõ ràng.

### 6.2. Timeout theo từng giai đoạn

Một timeout chung quá dài có thể giữ tài nguyên khi client ngừng phản hồi; timeout quá ngắn có thể từ chối nhầm client hợp lệ ở mạng chậm. Nên xác định giới hạn riêng cho:

- Thời gian nhận thông điệp bắt tay.
- Thời gian chờ từng phần dữ liệu hoặc phân mảnh.
- Thời gian hoàn tất toàn bộ bắt tay.
- Thời gian xác minh chuỗi chứng chỉ.
- Thời gian chờ CRL/OCSP hoặc registry.
- Thời gian chờ trong hàng đợi xử lý.

Các timeout cần có ngân sách tổng thể để một yêu cầu không thể kéo dài qua nhiều bước phụ thuộc mà vẫn giữ tài nguyên vô hạn.

## 7. Giới hạn chi phí mật mã và đường dẫn xác minh

Không phải mọi phép toán mật mã có chi phí như nhau. Việc tạo khóa, ký, xác minh chữ ký và xây dựng đường dẫn có thể có chi phí đáng kể, tùy thuật toán, độ dài khóa, phần cứng và thư viện.

Các nguyên tắc kiểm soát:

- Chỉ cho phép phiên bản TLS, nhóm khóa, thuật toán chữ ký và độ dài khóa đáp ứng chính sách.
- Loại bỏ thuật toán yếu hoặc không còn được hỗ trợ để tránh nhiều nhánh xử lý tương thích không cần thiết.
- Giới hạn số lần thử thuật toán và số đường dẫn chứng chỉ ứng viên.
- Dùng thư viện mật mã được duy trì và có cơ chế xử lý lỗi an toàn.
- Đo thời gian xác minh thực tế theo từng loại chuỗi và thuật toán.
- Tránh thực hiện cùng một phép xác minh lặp lại khi kết quả vẫn còn mới và có thể cache an toàn.

Không nên hạ thấp mức an toàn mật mã chỉ để giảm CPU. Cần tối ưu cấu hình, giới hạn tải và phân bổ năng lực thay vì chấp nhận thuật toán không còn an toàn.

## 8. Cache an toàn để giảm xử lý lặp lại

Cache có thể giảm chi phí phân tích chuỗi, tải intermediate và truy vấn trạng thái. Tuy nhiên, cache sai khóa hoặc không kiểm tra độ mới có thể dẫn đến chấp nhận nhầm chứng chỉ hoặc dùng kết quả đã hết hạn.

Các loại dữ liệu có thể cache gồm:

- Chứng chỉ trung gian đã được xác minh.
- Đường dẫn tin cậy đã xây dựng, nếu mọi điều kiện và thời hạn liên quan vẫn còn hiệu lực.
- Phản hồi OCSP đã xác minh và còn mới.
- CRL đã xác minh chữ ký và thời hạn.
- Kết quả tra cứu registry có thời hạn và phiên bản rõ ràng.

Cache key cần bao gồm đủ ngữ cảnh. Ví dụ, trạng thái chứng chỉ phải được gắn với issuer và serial, không chỉ serial. Kết quả ánh xạ principal cần tính đến trust domain, loại định danh, tổ chức, môi trường và namespace. Nếu chính sách hoặc trust store thay đổi, cache liên quan cần được vô hiệu hóa hoặc đánh giá lại.

### 8.1. Chống cache poisoning

Không cache kết quả chỉ vì một phản hồi có cấu trúc hợp lệ. Trước khi lưu, cần xác minh chữ ký, nguồn, CertID, responder authorization và freshness. Chứng chỉ trung gian tải từ nguồn ngoài cũng cần được xác minh trước khi trở thành đầu vào cache tin cậy.

Cache cần có giới hạn dung lượng, thời hạn, chính sách loại bỏ và kiểm soát chống tạo hàng loạt khóa cache khác nhau. Nếu đối thủ có thể gửi vô số định danh duy nhất và làm cache tăng không giới hạn, chính cache có thể trở thành điểm làm cạn bộ nhớ.

### 8.2. Session resumption

TLS session resumption hoặc PSK resumption có thể giảm chi phí bắt tay đầy đủ, bao gồm việc không phải gửi và xử lý lại toàn bộ chuỗi chứng chỉ trong một số lần kết nối tiếp theo. Đây là biện pháp tối ưu hiệu năng hữu ích, nhưng cần quản lý ticket key, thời hạn, phạm vi và chính sách thu hồi.

Không nên dùng resumption để vượt qua yêu cầu xác minh danh tính hoặc giữ quyền truy cập sau khi chứng chỉ, principal hay chính sách đã bị vô hiệu hóa. Thời hạn session ticket cần phù hợp với thời gian thay đổi trạng thái; khi có sự cố, hệ thống cần khả năng vô hiệu hóa hoặc xoay khóa ticket theo thiết kế.

## 9. Giới hạn tài nguyên trong dịch vụ phụ thuộc

Một lần xác minh chứng chỉ có thể gọi nhiều hệ thống khác. Nếu các phụ thuộc không có giới hạn riêng, quá tải ở một thành phần có thể lan sang toàn bộ dịch vụ.

Nên áp dụng:

- Timeout và quota riêng cho DNS, AIA, OCSP, CRL, registry và dịch vụ chính sách.
- Giới hạn số truy vấn đồng thời đến mỗi phụ thuộc.
- Cache có thời hạn và kiểm tra freshness.
- Circuit breaker để ngăn gửi liên tục yêu cầu đến dịch vụ đang lỗi.
- Retry có giới hạn, backoff và tránh retry đồng loạt.
- Bulkhead hoặc phân vùng tài nguyên để lỗi một phụ thuộc không chiếm hết năng lực của các luồng khác.
- Theo dõi độ trễ, tỷ lệ lỗi và số yêu cầu của từng phụ thuộc.

Circuit breaker chỉ kiểm soát cách gọi phụ thuộc; nó không quyết định chứng chỉ có hợp lệ hay không. Khi nguồn trạng thái bắt buộc không khả dụng, hành vi cuối cùng phải tuân theo chính sách hard-fail/soft-fail đã được đánh giá. Không được coi lỗi dịch vụ phụ thuộc là bằng chứng chứng chỉ tốt.

## 10. Phòng vệ ở nhiều lớp

Không có một giới hạn đơn lẻ nào chống được mọi dạng làm cạn tài nguyên. Phòng vệ nên được phân lớp:

| Lớp | Biện pháp | Mục tiêu |
| --- | --- | --- |
| Mạng biên | DDoS mitigation, lọc lưu lượng, giới hạn băng thông và kết nối. | Giảm tải trước khi lưu lượng đến điểm kết thúc TLS. |
| Cổng kết nối | Rate limit, quota theo nguồn, giới hạn kết nối đồng thời và timeout. | Kiểm soát số yêu cầu chưa xác thực. |
| TLS | Phiên bản/thuật toán được phép, cookie/retry khi phù hợp, giới hạn trạng thái và bắt tay. | Giảm chi phí và trạng thái của handshake. |
| Xác minh chứng chỉ | Giới hạn độ sâu, kích thước, số nhánh và thời gian path building. | Ngăn chuỗi phức tạp chiếm CPU/bộ nhớ. |
| Dịch vụ trạng thái | Cache CRL/OCSP, timeout, quota và bảo vệ responder. | Ngăn phụ thuộc bên ngoài trở thành điểm nghẽn. |
| Tài nguyên ứng dụng | Hàng đợi hữu hạn, worker pool giới hạn, admission control. | Ngăn backlog và xử lý đồng thời tăng không kiểm soát. |
| Vận hành | Giám sát, cảnh báo, diễn tập và kế hoạch mở rộng. | Phát hiện sớm và phục hồi có kiểm soát. |

Các lớp phải phối hợp. Nếu chỉ rate limit theo IP nhưng không giới hạn độ sâu chuỗi, một số ít kết nối vẫn có thể gây tải lớn. Nếu chỉ giới hạn path building nhưng để hàng nghìn kết nối chậm chiếm socket, dịch vụ vẫn có thể cạn tài nguyên.

## 11. Chính sách khi quá tải hoặc không thể xác minh

Khi hệ thống đạt giới hạn, cần có hành vi dự đoán được:

- Từ chối kết nối mới trước khi cạn toàn bộ tài nguyên.
- Giữ năng lực tối thiểu cho hoạt động quản trị và giám sát được xác thực.
- Không bỏ qua xác minh chứng chỉ để giảm tải.
- Không chuyển sang giao thức hoặc đường truyền không mã hóa như phương án dự phòng tự động.
- Phân biệt quá tải tài nguyên với chứng chỉ không hợp lệ.
- Trả lỗi chung phù hợp cho bên ngoài, không tiết lộ chi tiết nội bộ nhạy cảm.
- Ghi lại reason code và giai đoạn xử lý để điều tra.

Soft-fail cho trạng thái thu hồi là một quyết định rủi ro riêng, không phải biện pháp chung để xử lý mọi tình huống quá tải. Một hệ thống có thể cho phép tạm thời tiếp tục khi OCSP không truy cập được theo chính sách cụ thể, nhưng không được bỏ qua chữ ký sai, CertID sai, chuỗi không tin cậy hoặc lỗi xác minh danh tính.

## 12. Giám sát dấu hiệu làm cạn tài nguyên

Giám sát cần đo cả lượng yêu cầu và chi phí xử lý. Chỉ theo dõi CPU tổng thể có thể không cho biết giai đoạn nào đang gây nghẽn.

Các chỉ số hữu ích:

| Nhóm | Chỉ số |
| --- | --- |
| Kết nối | Kết nối mới/giây, kết nối đồng thời, số phiên chưa hoàn tất, tỷ lệ timeout. |
| TLS | Thời gian bắt tay, tỷ lệ thành công/thất bại, phiên bản và bộ mật mã được thương lượng. |
| Chứng chỉ | Kích thước chuỗi, số chứng chỉ, độ sâu đường dẫn, thời gian path building, số nhánh ứng viên. |
| Mật mã | CPU theo giai đoạn, số phép xác minh chữ ký, thời gian xử lý trung bình và phân vị cao. |
| Trạng thái | Số truy vấn OCSP/CRL, cache hit/miss, độ tuổi phản hồi, timeout và lỗi responder. |
| Tài nguyên | CPU, bộ nhớ, socket, file descriptor, worker pool và độ dài hàng đợi. |
| Từ chối | Số lần rate limit, quota, admission control và giới hạn chuỗi được kích hoạt. |

Nên so sánh với đường cơ sở bình thường theo giờ, vùng mạng và loại client. Một đợt tăng kết nối hợp lệ trong giờ cao điểm khác với tăng đột biến các handshake không hoàn tất hoặc chuỗi chứng chỉ bất thường.

### 12.1. Phân biệt lỗi cấu hình và tấn công

Các hiện tượng giống nhau có thể xuất phát từ nguyên nhân khác nhau:

- Chứng chỉ trung gian mới được triển khai nhưng thiếu trong kho tin cậy có thể làm tăng lỗi path building.
- OCSP responder chậm có thể làm thời gian bắt tay tăng đồng loạt.
- Một đợt thiết bị khởi động lại có thể tạo nhiều kết nối hợp lệ trong thời gian ngắn.
- Lưu lượng phân tán, kết nối không hoàn tất và nhiều chứng chỉ không liên quan có thể là dấu hiệu tấn công.

Điều tra cần kết hợp thời điểm thay đổi cấu hình, nguồn lưu lượng, tỷ lệ xác thực thành công, đặc điểm chuỗi và trạng thái phụ thuộc. Không nên tự động chặn cả một tổ chức hoặc vùng mạng chỉ dựa trên một chỉ số đơn lẻ.

## 13. Ứng phó khi xảy ra quá tải

Một quy trình ứng phó nên ưu tiên khôi phục khả năng phục vụ mà vẫn giữ nguyên ranh giới tin cậy:

1. Xác định lớp tài nguyên đang bị cạn: mạng, CPU, bộ nhớ, socket, hàng đợi hay dịch vụ phụ thuộc.
2. Xác định giai đoạn gây tải: nhận kết nối, TLS handshake, path building, CRL/OCSP hay ánh xạ danh tính.
3. Áp dụng giới hạn kết nối và rate limit phù hợp, tránh ảnh hưởng quá rộng đến client hợp lệ.
4. Dừng hoặc hạn chế các truy vấn phụ thuộc lặp lại; sử dụng cache còn mới và đã xác minh.
5. Bảo vệ năng lực cho các dịch vụ quan trọng và quản trị.
6. Mở rộng năng lực hoặc phân phối tải nếu kiến trúc cho phép và cấu hình tin cậy đồng nhất.
7. Không tắt xác minh chứng chỉ, không bỏ kiểm tra hostname và không chấp nhận phản hồi trạng thái không hợp lệ.
8. Ghi lại thay đổi ứng phó, thời điểm và tác động.
9. Sau sự cố, phân tích nguyên nhân, cập nhật ngân sách và kiểm thử lại giới hạn.

Nếu nghi ngờ một CA, responder hoặc dịch vụ phụ thuộc bị lạm dụng, cần phối hợp với chủ sở hữu của dịch vụ đó. Không nên thay trust anchor hoặc thêm CA mới tùy tiện trong lúc ứng phó vì có thể mở rộng miền tin cậy.

## 14. Ví dụ: chuỗi chứng chỉ phức tạp và OCSP chậm

Một cổng xác thực nhận nhiều kết nối mTLS. Một số client gửi chuỗi gồm nhiều chứng chỉ trung gian và các đường dẫn có thể xây dựng theo nhiều nhánh. Mỗi lần xác minh lại truy vấn OCSP trực tuyến. Khi lượng kết nối tăng, CPU dành cho path building tăng, responder OCSP chậm và các kết nối giữ trạng thái lâu hơn.

Một thiết kế phòng vệ có thể:

1. Giới hạn số kết nối chưa xác thực và thời gian hoàn tất bắt tay.
2. Đặt giới hạn tổng kích thước chuỗi, số chứng chỉ và độ sâu đường dẫn.
3. Giới hạn số đường dẫn ứng viên và thời gian xác minh cho mỗi kết nối.
4. Phân phối trước intermediate tin cậy qua kênh quản trị, tránh tải lặp từ AIA.
5. Cache phản hồi OCSP đã xác minh theo issuer và serial, với kiểm tra `thisUpdate`/`nextUpdate`.
6. Giới hạn truy vấn đồng thời và dùng timeout/circuit breaker cho responder.
7. Theo dõi handshake latency, CPU path building, OCSP cache hit và số kết nối chưa hoàn tất.
8. Từ chối chuỗi vượt giới hạn hoặc phản hồi trạng thái không hợp lệ theo chính sách.

Kết quả mong muốn là một client không thể buộc hệ thống thử vô hạn đường dẫn hoặc chờ vô hạn responder. Các giới hạn vẫn phải đủ rộng cho chuỗi hợp lệ đã được thiết kế và kiểm thử.

## 15. Các lỗi phòng vệ thường gặp

| Lỗi | Rủi ro | Cách kiểm soát |
| --- | --- | --- |
| Không giới hạn kết nối chưa xác thực | Socket và trạng thái bị chiếm giữ. | Quota, timeout, admission control và rate limit. |
| Giữ kết nối bắt tay quá lâu | Client chậm có thể giữ tài nguyên trong thời gian dài. | Timeout theo giai đoạn và giới hạn phiên chưa hoàn tất. |
| Cho phép chuỗi chứng chỉ không giới hạn | Tăng chi phí phân tích và xây dựng đường dẫn. | Giới hạn số lượng, kích thước, độ sâu và nhánh. |
| Tự động tải AIA từ mọi địa chỉ | Tạo truy vấn tùy ý và làm quá tải dịch vụ phụ thuộc. | Allowlist, timeout, giới hạn kích thước và cache. |
| Truy vấn OCSP cho mọi kết nối | Responder trở thành điểm nghẽn. | Cache đã xác minh, gộp truy vấn và giới hạn đồng thời. |
| Dùng cache không kiểm tra độ mới | Chấp nhận trạng thái đã cũ. | Kiểm tra chữ ký, CertID, `thisUpdate` và `nextUpdate`. |
| Cache không giới hạn dung lượng | Kẻ tấn công có thể tạo nhiều khóa cache duy nhất. | Quota, TTL và chính sách loại bỏ. |
| Retry không giới hạn khi dịch vụ phụ thuộc lỗi | Tăng tải trong lúc hệ thống đang suy giảm. | Backoff, circuit breaker và giới hạn retry. |
| Bỏ xác minh khi quá tải | Chấp nhận chứng chỉ hoặc peer không đáng tin. | Fail closed cho các kiểm tra bảo mật bắt buộc. |
| Chỉ giám sát CPU tổng thể | Không xác định được giai đoạn gây nghẽn. | Đo thời gian và số lượng theo từng giai đoạn. |
| Rate limit chỉ theo IP | Có thể chặn nhầm NAT hoặc bỏ sót lưu lượng phân tán. | Kết hợp nhiều tín hiệu và quota theo phạm vi phù hợp. |

## 16. Danh sách kiểm tra phòng chống resource exhaustion

Trước khi đưa dịch vụ xác thực chứng chỉ vào vận hành, hãy xác nhận:

1. Có ngân sách CPU, bộ nhớ, socket, worker và thời gian cho từng giai đoạn bắt tay.
2. Số kết nối mới, kết nối đồng thời và phiên chưa xác thực đều có giới hạn.
3. Có timeout nhận dữ liệu, timeout bắt tay và timeout cho từng dịch vụ phụ thuộc.
4. Hàng đợi có giới hạn và admission control có thể từ chối sớm khi quá tải.
5. Có giới hạn kích thước chuỗi, số chứng chỉ, độ sâu và số nhánh path building.
6. Parser chứng chỉ và thư viện mật mã được duy trì, vá lỗi và kiểm thử với dữ liệu không tin cậy.
7. AIA không thể kích hoạt truy cập tùy ý; tải intermediate có giới hạn và được xác minh trước khi cache.
8. CRL/OCSP có timeout, quota, cache và kiểm tra chữ ký/độ mới.
9. Cache có khóa nhận diện đủ ngữ cảnh, giới hạn dung lượng và chính sách vô hiệu hóa.
10. Session resumption có thời hạn, phạm vi và cơ chế xoay/vô hiệu hóa phù hợp.
11. Các cơ chế cookie/retry hoặc giảm trạng thái được dùng khi giao thức và kiến trúc hỗ trợ.
12. Dịch vụ phụ thuộc có circuit breaker, retry giới hạn và phân vùng tài nguyên.
13. Quá tải không dẫn đến bỏ qua xác minh chứng chỉ hoặc chuyển sang kết nối không mã hóa.
14. Có giám sát handshake latency, path building, trạng thái thu hồi, hàng đợi và kết nối chưa hoàn tất.
15. Có quy trình ứng phó và kiểm thử tải, kiểm thử lỗi phụ thuộc cùng các trường hợp chuỗi chứng chỉ phức tạp.

Làm cạn tài nguyên trong bắt tay và xử lý chuỗi chứng chỉ khai thác việc xác thực mật mã tiêu thụ tài nguyên trước khi bên kết nối được tin cậy. Phòng vệ hiệu quả cần giới hạn chi phí và trạng thái ở từng giai đoạn, kiểm soát đường dẫn chứng chỉ, giảm truy vấn phụ thuộc lặp lại và quan sát được nguyên nhân gây tải. Cache, session resumption và cơ chế giảm trạng thái chỉ hỗ trợ khả năng mở rộng khi vẫn xác minh đúng nguồn, chữ ký, danh tính và độ mới. Khi quá tải, hệ thống cần từ chối có kiểm soát thay vì hạ thấp yêu cầu bảo mật.
