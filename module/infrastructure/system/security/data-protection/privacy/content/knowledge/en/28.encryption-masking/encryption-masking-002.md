# Mã hóa khi truyền và khi lưu

> **Chương:** Mã hóa và che giấu dữ liệu  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và thực hiện quyền của chủ thể dữ liệu đến Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **mã hóa khi truyền** (encryption in transit), **mã hóa khi lưu** (encryption at rest) và giai đoạn **dữ liệu đang được xử lý** (data in use).
2. Chọn lớp bảo vệ phù hợp cho API, liên lạc nội bộ, cơ sở dữ liệu, tệp, bản sao lưu và dữ liệu xuất ra ngoài.
3. Giải thích vai trò của TLS, mã hóa có xác thực (AEAD), KMS/HSM và mô hình mã hóa phong bì (envelope encryption).
4. Nhận diện các lỗ hổng còn tồn tại dù hệ thống đã bật mã hóa.
5. Gắn kiểm soát mã hóa với Privacy by Design, giới hạn mục đích, tối thiểu hóa dữ liệu, phân quyền, thời hạn lưu giữ và quyền xóa dữ liệu.

## 1. Vì sao cần bảo vệ dữ liệu ở cả hai trạng thái?

Dữ liệu cá nhân có thể đi qua trình duyệt hoặc ứng dụng di động, bộ cân bằng tải, các dịch vụ, hàng đợi, cơ sở dữ liệu, kho tệp và hệ thống sao lưu. Trong hành trình đó, cùng một bản ghi có nhiều trạng thái và nhiều bên có cơ hội tiếp cận.

| Trạng thái | Ví dụ | Nguy cơ điển hình | Cách bảo vệ chính |
| --- | --- | --- | --- |
| **Khi truyền** | Thiết bị gửi thông tin đăng ký tới API; ứng dụng truy vấn cơ sở dữ liệu | Nghe lén, sửa dữ liệu trên đường truyền, giả mạo đầu cuối | Kênh TLS với xác thực danh tính phù hợp; có thể dùng mTLS giữa các dịch vụ |
| **Khi lưu** | Bản ghi trong cơ sở dữ liệu; ảnh giấy tờ trong object storage; snapshot và backup | Đánh cắp thiết bị lưu trữ, lộ tệp backup, truy cập trực tiếp vào kho dữ liệu | Mã hóa đĩa, mã hóa lớp cơ sở dữ liệu, mã hóa trường, mã hóa bản sao lưu và quản lý khóa |
| **Khi sử dụng** | Dịch vụ giải mã địa chỉ để giao hàng; nhân viên hỗ trợ xem thông tin được cấp quyền | Tài khoản ứng dụng bị chiếm, lộ dữ liệu qua bộ nhớ, log, màn hình hay API hợp lệ | Phân quyền, xác thực, giảm dữ liệu cần xử lý, hạn chế hiển thị, kiểm toán; mã hóa khi truyền/lưu không tự giải quyết giai đoạn này |

Một mô hình luồng dữ liệu thường gặp:

~~~mermaid
flowchart LR
    U["Người dùng"] -->|"HTTPS / TLS"| G["API Gateway"]
    G -->|"TLS hoặc mTLS"| A["Dịch vụ ứng dụng"]
    A -->|"TLS + xác minh máy chủ"| D[("Cơ sở dữ liệu")]
    A -->|"TLS"| O[("Kho tệp / đối tượng")]
    D -->|"Snapshot / sao lưu mã hóa"| B[("Bản sao lưu")]
    K["KMS / HSM"] -.->|"Quản lý và cấp quyền dùng khóa"| A
    K -.->|"Bảo vệ khóa lưu trữ"| D
    K -.->|"Bảo vệ khóa lưu trữ"| O
~~~

**Cần xác định từng ranh giới tin cậy.** Nếu TLS kết thúc tại gateway nhưng gateway gửi bản rõ qua một mạng nội bộ không được bảo vệ, đường truyền sau gateway vẫn là điểm yếu. Nếu cơ sở dữ liệu được mã hóa nhưng ứng dụng ghi toàn bộ thông tin cá nhân vào log, dữ liệu vẫn có thể bị lộ.

Mã hóa tập trung bảo vệ **tính bí mật** và, khi dùng cơ chế phù hợp, **tính toàn vẹn**. Nó không tự chứng minh dữ liệu được thu thập hợp pháp, được dùng đúng mục đích hay được xóa đúng hạn. Vì vậy, mã hóa là một kiểm soát trong chương trình bảo vệ quyền riêng tư, không thay thế quản trị dữ liệu.

## 2. Mã hóa khi truyền: bảo vệ các kết nối

### 2.1. TLS giải quyết điều gì?

**Transport Layer Security (TLS)** thiết lập kênh truyền được mã hóa và bảo vệ tính toàn vẹn giữa hai đầu kết nối. Với HTTPS, trình duyệt hoặc ứng dụng cũng cần **xác minh chứng chỉ và tên máy chủ** để biết mình đang kết nối tới đúng dịch vụ. Nếu bỏ qua xác minh chứng chỉ, kẻ tấn công có thể giả mạo đầu cuối ngay cả khi lưu lượng trông như đã được mã hóa.

Với hệ thống mới, ưu tiên **TLS 1.3**; chỉ hỗ trợ **TLS 1.2** khi có yêu cầu tương thích và với cấu hình mật mã an toàn. Không chấp nhận SSL cũ, TLS 1.0/1.1 hay bộ mã yếu. Chứng chỉ phải hợp lệ, đúng tên miền, có chuỗi tin cậy phù hợp và được gia hạn trước khi hết hạn.

Trên website, việc chuyển HTTP sang HTTPS và cấu hình **HSTS** giúp trình duyệt sử dụng HTTPS cho các truy cập sau; chỉ bật chính sách HSTS dài hạn khi miền và các dịch vụ liên quan đã sẵn sàng hoạt động hoàn toàn bằng HTTPS. Với cookie phiên, thuộc tính **Secure** giúp tránh gửi cookie qua HTTP; **HttpOnly** và **SameSite** bổ sung các lớp bảo vệ khác.

**mTLS (mutual TLS)** yêu cầu cả hai phía xác thực bằng chứng chỉ. Nó hữu ích cho giao tiếp dịch vụ với dịch vụ hoặc kết nối giữa các hệ thống thuộc các miền quản trị khác nhau. mTLS không thay thế kiểm tra quyền truy cập ở mức người dùng, phương thức API và bản ghi.

### 2.2. Những chặng dễ bị bỏ sót

| Chặng dữ liệu | Kiểm soát cần xem xét | Lưu ý |
| --- | --- | --- |
| Trình duyệt/di động → API | HTTPS; kiểm tra chứng chỉ, hostname, chuyển hướng HTTP hợp lý | Không tắt kiểm tra chứng chỉ trong bản phát hành thực tế |
| Gateway/load balancer → backend | TLS hoặc mTLS trên chặng sau gateway | Chứng chỉ TLS ở phía ngoài không bảo vệ mặc nhiên chặng phía trong |
| Dịch vụ → cơ sở dữ liệu | Bật TLS **và xác minh danh tính máy chủ** | Chỉ bật cờ “encryption enabled” chưa đảm bảo máy khách kiểm tra đúng máy chủ |
| Dịch vụ → message broker/cache | Kết nối TLS; xác thực và phân quyền riêng cho từng client | Tránh kết nối nội bộ bằng bản rõ vì cho rằng mạng riêng luôn an toàn |
| Hệ thống → đối tác/nhà cung cấp | HTTPS/TLS; xác thực đối tác; quản lý bí mật API | Kiểm soát cả bản sao dữ liệu sau khi đối tác nhận |
| Sao lưu/đồng bộ sang vùng khác | Kênh TLS khi truyền; mã hóa bản sao ở nơi đến | Chuyển dữ liệu bằng TLS không làm cho tệp đích tự được mã hóa |

Ví dụ cấu hình kết nối PostgreSQL từ một client hỗ trợ libpq:

~~~text
host=db.privacy.internal
port=5432
dbname=privacy
sslmode=verify-full
sslrootcert=/path/to/trusted-ca.pem
~~~

Trong ví dụ này, **verify-full** yêu cầu TLS và kiểm tra chứng chỉ của máy chủ so với tên host. Đường dẫn CA và tên máy chủ phải được cấu hình phù hợp môi trường thật. Tránh hạ xuống chế độ bỏ qua xác minh khi gặp lỗi chứng chỉ; hãy xử lý nguyên nhân ở certificate, CA hoặc hostname.

Có thể kiểm tra sơ bộ endpoint HTTPS bằng lệnh sau (thay miền minh họa bằng miền kiểm thử của hệ thống):

~~~bash
openssl s_client -connect api.example.test:443 -servername api.example.test -verify_hostname api.example.test -verify_return_error
~~~

Kết quả kiểm tra TLS cần đi cùng kiểm thử end-to-end: xác minh từng chặng, kể cả traffic nội bộ, tải tệp, webhook, job nền và đường dẫn dự phòng. Không đưa khóa riêng, access token hay dữ liệu cá nhân thật vào lệnh minh họa hoặc log kiểm thử.

### 2.3. TLS bảo vệ tới đâu?

TLS bảo vệ dữ liệu **trên chặng kết nối đang được thiết lập**. Sau khi một đầu cuối giải mã, dữ liệu có thể bị truy cập bởi ứng dụng, nhân sự hoặc tiến trình có quyền. TLS cũng không ngăn lỗi phân quyền, lộ token, tấn công vào endpoint, dữ liệu nhạy cảm trong URL được ghi log, hay đối tác sử dụng dữ liệu sai mục đích.

Nếu bài toán yêu cầu chỉ người gửi và người nhận cuối cùng mới có thể đọc nội dung, cần đánh giá thêm **mã hóa đầu cuối (end-to-end encryption)**. Cơ chế đó có chi phí riêng: khó tìm kiếm, phân tích, hỗ trợ khách hàng và khôi phục dữ liệu khi mất khóa.

## 3. Mã hóa khi lưu: bảo vệ dữ liệu đã được ghi

Không có một cờ mã hóa duy nhất bảo vệ mọi bản sao. Cần lập bản đồ nơi dữ liệu được lưu: ổ đĩa, cơ sở dữ liệu, object storage, cache bền vững, file tạm, báo cáo xuất, log, snapshot, môi trường phân tích và bản sao lưu.

### 3.1. Các lớp mã hóa và giới hạn

| Lớp | Cách hoạt động | Hiệu quả chính | Giới hạn cần hiểu |
| --- | --- | --- | --- |
| **Mã hóa toàn bộ đĩa/volume** | Dữ liệu được mã hóa ở lớp thiết bị hoặc volume | Giảm rủi ro mất/đánh cắp ổ đĩa hay bản sao lưu thiết bị thô | Người có quyền vào hệ thống đang chạy vẫn có thể đọc dữ liệu qua ứng dụng hoặc filesystem |
| **Mã hóa lưu trữ do nhà cung cấp quản lý / TDE** | Dịch vụ cơ sở dữ liệu mã hóa dữ liệu, file và có thể cả log ở lớp lưu trữ | Bảo vệ tệp dữ liệu hoặc media bị sao chép ngoài luồng | Truy vấn hợp lệ của tài khoản có quyền thường trả về dữ liệu đã giải mã |
| **Mã hóa ở lớp ứng dụng/trường** | Ứng dụng mã hóa trường nhạy cảm trước khi gửi xuống kho | Tăng cách ly nếu file DB, bản sao hoặc một số vai trò quản trị kho bị lộ | Ứng dụng được phép giải mã vẫn là điểm tập trung rủi ro; tìm kiếm và lập chỉ mục khó hơn |
| **Mã hóa object, snapshot và backup** | Mỗi bản sao/tệp được mã hóa bằng chính sách và khóa phù hợp | Bảo vệ dữ liệu bị sao chép, xuất hoặc phục hồi ở nơi khác | Phải kiểm tra bản sao thực tế, quyền truy cập, vòng đời khóa và môi trường khôi phục |
| **Mã hóa phía client/đầu cuối** | Dữ liệu được mã hóa trước khi đến máy chủ | Hạn chế quyền đọc nội dung của bên lưu trữ | Phức tạp về khôi phục khóa, chia sẻ và xử lý các yêu cầu nghiệp vụ |

Ví dụ: bật mã hóa volume cho máy chủ chứa dữ liệu khách hàng là cần thiết, nhưng nếu một tài khoản dịch vụ có thể đọc toàn bộ bảng khách hàng thì kẻ tấn công chiếm tài khoản ấy vẫn có thể lấy bản rõ. Với các trường đặc biệt nhạy cảm, có thể bổ sung mã hóa tại ứng dụng và giới hạn quyền giải mã theo chức năng.

### 3.2. Thuật toán và dữ liệu đi kèm bản mã

Đối với dữ liệu ứng dụng, nên dùng thư viện mật mã đã được kiểm chứng và cơ chế **mã hóa có xác thực (AEAD)**, chẳng hạn **AES-GCM** hoặc **ChaCha20-Poly1305**, theo tiêu chuẩn được tổ chức chấp thuận. AEAD bảo vệ cả bí mật lẫn tính toàn vẹn: dữ liệu bị sửa trái phép sẽ không vượt qua kiểm tra xác thực.

Một bản ghi mã hóa thường cần các thành phần:

- **Ciphertext**: nội dung đã mã hóa; tùy thư viện, thẻ xác thực (authentication tag) nằm kèm hoặc được lưu riêng.
- **Nonce/IV**: giá trị dùng cho mỗi lần mã hóa; với AES-GCM, không được tái sử dụng nonce dưới cùng một khóa.
- **Key ID, phiên bản định dạng và thuật toán**: giúp dịch vụ biết cách giải mã, luân chuyển khóa và di trú dữ liệu.
- **AAD (additional authenticated data)** nếu phù hợp: có thể ràng buộc bản mã với tenant, loại dữ liệu hoặc mã bản ghi để ngăn tráo ngữ cảnh. **AAD được xác thực nhưng không được mã hóa**, nên không đặt bí mật vào đó.

Không tự thiết kế thuật toán mật mã, không dùng ECB, không dùng khóa/nonce cố định, không tái sử dụng nonce khi dùng AES-GCM và không để khóa ở cùng nơi, cùng quyền truy cập với toàn bộ bản mã mà nó bảo vệ. **Mật khẩu đăng nhập** là bài toán khác: nên lưu dạng dẫn xuất một chiều bằng cơ chế chuyên dụng như **Argon2id** với salt và tham số phù hợp, thay vì mã hóa đối xứng để có thể giải mã lại.

## 4. Quản lý khóa: điều kiện để mã hóa có ý nghĩa

Nếu kẻ tấn công lấy được cả bản mã và khóa giải mã, lợi ích của mã hóa giảm mạnh. Vì vậy, bảo vệ khóa phải được thiết kế như một phần của hệ thống.

**KMS (Key Management Service)** hoặc **HSM (Hardware Security Module)** giúp tập trung việc tạo, quản lý, sử dụng và kiểm toán khóa theo chính sách. Có thể tách:

- **DEK (Data Encryption Key):** khóa dùng trực tiếp để mã hóa bản ghi/tệp.
- **KEK (Key Encryption Key):** khóa bảo vệ hoặc bọc DEK; quyền sử dụng thường do KMS/HSM kiểm soát.

Mô hình **envelope encryption** minh họa quy trình ở cấp khái niệm:

~~~text
KHI GHI DỮ LIỆU
1. Ứng dụng được cấp một DEK mới và bản DEK đã bọc bởi KEK từ KMS.
2. Ứng dụng dùng DEK dạng rõ trong bộ nhớ để mã hóa dữ liệu bằng AEAD,
   với nonce duy nhất và AAD gắn với ngữ cảnh bản ghi.
3. Lưu ciphertext, nonce, tag, key ID, encrypted DEK và phiên bản định dạng.
4. Hạn chế thời gian tồn tại của DEK dạng rõ trong bộ nhớ.

KHI ĐỌC DỮ LIỆU
1. Xác thực người dùng và kiểm tra quyền truy cập bản ghi.
2. Chỉ danh tính dịch vụ đã được cấp quyền mới được yêu cầu KMS mở DEK.
3. Giải mã bằng AEAD; từ chối kết quả nếu xác thực bản mã/AAD thất bại.
4. Chỉ trả về các trường mà mục đích sử dụng và quyền cho phép.
~~~

Đây là sơ đồ khái niệm, không phải API hoặc mã nguồn có thể chạy trực tiếp. Cách lưu DEK, tần suất sinh DEK, phạm vi dùng khóa và cách xóa khóa khỏi bộ nhớ cần tuân thủ SDK KMS và chính sách bảo mật của hệ thống thực tế.

Các nguyên tắc quản lý khóa cần áp dụng:

1. **Phân quyền tối thiểu:** tài khoản triển khai, quản trị kho, ứng dụng vận hành và nhân sự hỗ trợ không mặc nhiên có cùng quyền sử dụng khóa; tách quyền quản trị khóa khỏi quyền giải mã khi khả thi.
2. **Không lưu khóa trong source code, image, log hoặc repository:** lấy secret/khóa qua cơ chế quản lý bí mật và danh tính workload; hạn chế truy cập, sao chép và cache.
3. **Tách môi trường và phạm vi rủi ro:** tránh dùng chung khóa giữa development và production; cân nhắc khóa riêng theo dữ liệu, tenant hoặc mục đích khi mô hình đe dọa yêu cầu.
4. **Luân chuyển và ứng phó sự cố:** định nghĩa quy trình khóa bị lộ, thay khóa, thu hồi quyền, kiểm toán thao tác giải mã và xử lý dữ liệu đã mã hóa trước đó. **Rewrap DEK bằng KEK mới** khác với **mã hóa lại dữ liệu bằng DEK mới**; chọn cách phù hợp mục tiêu luân chuyển.
5. **Khôi phục và sẵn sàng:** thử nghiệm phục hồi dữ liệu cùng khóa cần thiết từ backup; tránh tình huống xóa/khóa vô tình làm mất dữ liệu vẫn có nghĩa vụ lưu giữ.

**Xóa bằng hủy khóa (crypto-erasure)** chỉ đáng tin khi không còn bản sao khóa sử dụng được, khóa có phạm vi tách biệt tương ứng dữ liệu cần xóa, và không tồn tại bản rõ hoặc bản sao dữ liệu dưới khóa khác. Nếu một DEK dùng chung cho hàng triệu bản ghi, hủy nó để xóa một người dùng sẽ phá hủy dữ liệu của những người khác; khi đó phải có cơ chế xóa bản ghi và quản lý bản sao phù hợp.

## 5. Đặt mã hóa trong vòng đời dữ liệu cá nhân

Theo hướng tiếp cận **Privacy by Design**, quyết định mã hóa phải xuất phát từ dữ liệu thật sự cần dùng, mục đích được xác định và nguy cơ ở từng giai đoạn:

| Giai đoạn | Câu hỏi quyền riêng tư | Thực hành bảo vệ |
| --- | --- | --- |
| **Xác định mục đích và thu thập** | Có thực sự cần thông tin này không? Người dùng đã được thông báo minh bạch chưa? | Chỉ thu thập dữ liệu cần thiết; dùng HTTPS ngay từ điểm nhập; không xem mã hóa là lý do để thu thập thêm |
| **Xử lý và truy cập** | Ai được xem bản rõ, trường nào, cho việc gì? | Phân quyền theo vai trò/mục đích, kiểm tra quyền ở từng API, giải mã tối thiểu, che thông tin khi hiển thị |
| **Lưu giữ** | Dữ liệu nằm ở bao nhiêu kho/bản sao, trong bao lâu? | Mã hóa các kho, khóa và snapshot; kiểm kê backup, bản xuất, log; thiết lập thời hạn lưu và kiểm tra định kỳ |
| **Chia sẻ** | Đối tác được nhận những trường nào, có căn cứ và giới hạn sử dụng không? | Chỉ chia sẻ trường cần thiết qua kênh được xác thực; kiểm soát kho, khóa và thời hạn của phía nhận bằng biện pháp tổ chức/kỹ thuật |
| **Thực hiện quyền chủ thể dữ liệu** | Có tìm được các bản sao khi cần truy cập, sửa, chuyển giao hoặc xóa không? | Thiết kế chỉ mục và quy trình truy xuất có kiểm soát; giải mã theo quyền; cập nhật/xóa các bản sao đủ điều kiện |
| **Xóa hoặc hết hạn** | Đã xóa khỏi hệ thống chính, tệp xuất, cache và backup theo chính sách chưa? | Xóa bản ghi, áp dụng vòng đời backup và khóa; ngăn dữ liệu đã xóa tái xuất hiện sau khôi phục |
| **Đánh giá tác động quyền riêng tư** | Rủi ro còn lại nào có thể ảnh hưởng tới chủ thể dữ liệu? | Ghi nhận ranh giới tin cậy, khóa, bên nhận, thời hạn giữ, rủi ro dữ liệu đang xử lý và các biện pháp bù đắp |

**Dữ liệu được mã hóa vẫn có thể là dữ liệu cá nhân** nếu tổ chức có phương tiện liên kết, giải mã hoặc nhận diện cá nhân. Mã hóa không tự làm mất đi yêu cầu thông báo, giới hạn mục đích, phân quyền, lưu giữ, xóa hoặc đánh giá tác động.

### Mã hóa, che giấu, băm và token hóa khác nhau thế nào?

| Biện pháp | Đặc tính | Ví dụ dùng đúng |
| --- | --- | --- |
| **Mã hóa** | Có thể khôi phục bản rõ khi có khóa phù hợp | Mã hóa địa chỉ liên hệ hoặc tệp sao lưu |
| **Che giấu/ẩn bớt (masking)** | Giảm phần thông tin xuất hiện tại một giao diện hoặc bản dữ liệu | Hiển thị số điện thoại dạng 09******21 cho nhân viên hỗ trợ |
| **Băm mật khẩu** | Dẫn xuất một chiều với cơ chế chuyên dụng, không chủ đích giải mã | Lưu verifier Argon2id thay cho mật khẩu |
| **Token hóa** | Thay giá trị nhạy cảm bằng token, thông tin ánh xạ nằm ở hệ thống được kiểm soát | Hệ thống nghiệp vụ dùng token thay cho định danh thanh toán gốc |

Che giấu trên màn hình không đảm bảo dữ liệu gốc đã được mã hóa trong cơ sở dữ liệu. Băm thông thường không phù hợp để bảo vệ giá trị có ít khả năng đoán như email/số điện thoại trước tấn công dò từ điển. Từng biện pháp giải quyết một nguy cơ khác nhau và thường cần kết hợp.

## 6. Ví dụ xuyên suốt: địa chỉ giao hàng và thông tin liên hệ

Giả sử một nền tảng cần email, số điện thoại và địa chỉ để xử lý đơn hàng. Người dùng cần biết dữ liệu được dùng cho mục đích gì; hệ thống chỉ nên thu thập các trường thực sự cần cho quy trình đó.

**Thiết kế đề xuất:**

1. **Ở điểm nhập:** ứng dụng gửi biểu mẫu bằng HTTPS/TLS. Không đặt địa chỉ, số điện thoại hoặc token nhạy cảm trong tham số URL có thể bị ghi vào log, lịch sử truy cập và hệ thống giám sát.
2. **Trên đường nội bộ:** gateway chuyển dữ liệu qua kênh TLS/mTLS; kết nối cơ sở dữ liệu yêu cầu xác minh máy chủ. Mọi dịch vụ nhận bản rõ phải có lý do nghiệp vụ và quyền cụ thể.
3. **Tại kho lưu:** bật mã hóa volume/cơ sở dữ liệu; cân nhắc mã hóa trường địa chỉ và điện thoại ở lớp ứng dụng theo mức rủi ro. Tệp xuất và backup có mã hóa, quyền truy cập và vòng đời riêng.
4. **Khi hỗ trợ khách hàng:** giao diện che phần lớn số điện thoại; chỉ vai trò và phiên thao tác đủ điều kiện mới thấy thông tin đầy đủ. Ghi sự kiện truy cập nhưng không ghi nội dung bản rõ vào audit log.
5. **Khi trao đổi với đơn vị vận chuyển:** gửi đúng trường cần giao hàng qua kênh được xác thực; giới hạn quyền sử dụng, truy cập và lưu giữ của bên nhận theo thỏa thuận/quy trình.
6. **Sau khi hết thời hạn:** thực hiện chính sách xóa/ẩn danh phù hợp với nghĩa vụ lưu giữ, xử lý cả bản sao, log và cơ chế backup; kiểm tra dữ liệu đã xóa không được hồi sinh ngoài ý muốn khi restore.

Nếu nghiệp vụ cần tìm chính xác email trong tập bản mã, không nên tự giải quyết bằng cách lưu thêm một cột email bản rõ. Có thể đánh giá **chỉ mục tìm kiếm có khóa** (ví dụ HMAC với khóa độc lập) cùng các rủi ro lộ tính lặp lại, phân quyền và vận hành. Tìm kiếm gần đúng, sắp xếp và thống kê trên trường mã hóa có thể đòi hỏi thiết kế khác hoặc giảm chức năng.

### Một tình huống cần quyết định

Đội kỹ thuật nói: “Cơ sở dữ liệu đã bật encryption at rest, nên chỉ cần cấp quyền quản trị cho toàn bộ nhóm hỗ trợ để tra cứu nhanh”. Cách làm này **không đạt mục tiêu quyền riêng tư**: các quyền đọc hợp lệ vẫn có thể trả bản rõ. Giải pháp đúng là giữ mã hóa lưu trữ, đồng thời phân quyền theo công việc, giới hạn trường hiển thị, dùng masking, kiểm toán truy cập và quy trình cấp quyền đặc biệt khi cần.

## 7. Kiểm thử, vận hành và những lỗi thường gặp

Việc bật mã hóa trong giao diện quản trị mới là một bước cấu hình. Cần có bằng chứng kiểm thử tại các chặng truyền, bản sao lưu và thao tác giải mã.

### Checklist nghiệm thu

- [ ] Có sơ đồ luồng dữ liệu và danh sách những nơi dữ liệu cá nhân được lưu/truyền, kể cả job nền, message broker, cache bền vững, log, báo cáo và backup.
- [ ] Các kết nối bên ngoài dùng TLS an toàn; máy khách xác minh chứng chỉ, hostname và chuỗi tin cậy; không có ngoại lệ tắt xác minh trong môi trường thật.
- [ ] Mọi chặng sau gateway, kết nối cơ sở dữ liệu và kênh chia sẻ với đối tác được bảo vệ tương ứng với mô hình đe dọa.
- [ ] Kho chính, snapshot, object storage, tệp xuất và backup có chính sách mã hóa được kiểm chứng; bản phục hồi được thử nghiệm.
- [ ] Khóa do KMS/HSM hoặc cơ chế quản lý đã phê duyệt kiểm soát; quyền giải mã và quản trị khóa được giới hạn, kiểm toán được.
- [ ] Thuật toán/SDK mã hóa được kiểm chứng; nonce không bị tái sử dụng; việc sửa ciphertext hoặc AAD khiến giải mã thất bại.
- [ ] API, giao diện, log và hệ thống giám sát không tiết lộ bản rõ ngoài mục đích được phép.
- [ ] Có cơ chế luân chuyển khóa, xử lý khóa nghi lộ và quản lý khóa khi sao lưu/khôi phục.
- [ ] Có thời hạn lưu, xóa bản sao và cách xử lý dữ liệu sau khi restore; các yêu cầu của chủ thể dữ liệu được thực thi theo quy trình.
- [ ] Các rủi ro còn lại đã được ghi nhận khi thiết kế và đánh giá tác động quyền riêng tư.

### Dấu hiệu cấu hình sai

| Nhận định sai hoặc lỗi | Vì sao nguy hiểm | Hướng khắc phục |
| --- | --- | --- |
| “HTTPS ở gateway là đủ” | Chặng gateway → dịch vụ hoặc dịch vụ → cơ sở dữ liệu có thể truyền bản rõ | Kiểm tra và bảo vệ từng chặng |
| “TLS được bật nên có thể bỏ qua certificate verification” | Có thể chấp nhận máy chủ giả mạo | Xác thực CA và hostname; sửa đúng lỗi chứng chỉ |
| “Database encryption bảo vệ trước mọi tài khoản bị lộ” | Tài khoản được cấp quyền đọc vẫn lấy được bản rõ | Giảm quyền, kiểm soát truy cập ứng dụng và mã hóa trường khi phù hợp |
| “Backup nằm trong mạng riêng nên không cần mã hóa” | Bản sao có thể bị di chuyển, sao chép hoặc cấp nhầm quyền | Mã hóa backup, kiểm soát khóa và kiểm thử restore |
| “Dữ liệu đã được che trên giao diện nên an toàn” | API, DB hoặc log vẫn có thể chứa dữ liệu đầy đủ | Masking đi kèm quyền truy cập, mã hóa và giới hạn log |
| “Đổi KEK đồng nghĩa dữ liệu đã dùng DEK mới” | Rewrap có thể chỉ thay cách bảo vệ DEK | Xác định mục tiêu rotation; mã hóa lại dữ liệu khi cần đổi DEK |
| “Xóa khóa dùng chung là đủ để xóa một người” | Có thể xóa nhầm dữ liệu khác, trong khi bản rõ/bản sao còn tồn tại | Thiết kế phạm vi khóa và quy trình xóa từng bản ghi/bản sao |

Khi vận hành, nên theo dõi độ bao phủ TLS, chứng chỉ sắp hết hạn, tỷ lệ kho/bản sao đã được mã hóa, truy cập KMS bất thường, lỗi xác thực AEAD, ngoại lệ phân quyền và kết quả kiểm thử khôi phục. Những tín hiệu này giúp phát hiện sai lệch cấu hình hoặc rò rỉ dữ liệu trước khi biến thành sự cố lớn.

## 8. Ghi nhớ và áp dụng

**Mã hóa khi truyền** bảo vệ từng chặng kết nối bằng TLS và xác minh đầu cuối; **mã hóa khi lưu** bảo vệ các bản sao dữ liệu bằng lớp lưu trữ, mã hóa trường và khóa được quản lý chặt chẽ. Cả hai đều cần thiết nhưng chưa đủ khi dữ liệu đã được giải mã để sử dụng.

Khi rà soát một luồng dữ liệu cá nhân, hãy lần lượt hỏi: **Thu thập để làm gì? Dữ liệu đi qua đâu? Nằm ở đâu và trong bao lâu? Ai có thể giải mã? Bên nào được nhận? Xóa thế nào kể cả sau khi phục hồi?** Câu trả lời quyết định phạm vi và mức mã hóa phù hợp, đồng thời bảo đảm các biện pháp kỹ thuật phục vụ trực tiếp mục tiêu bảo vệ quyền riêng tư.
