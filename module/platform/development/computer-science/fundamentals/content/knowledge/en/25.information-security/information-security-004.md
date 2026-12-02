# Mã hóa đối xứng, bất đối xứng và trao đổi khóa

## 1. Vì sao có mật mã học trong một chương trình bình thường?

Giả sử một nền tảng học tập xử lý thông tin đăng nhập, điểm số, kết quả bài kiểm tra và hồ sơ cá nhân. Khi học viên truy cập từ điện thoại qua Wi-Fi, dữ liệu có thể đi qua nhiều thiết bị mạng và dịch vụ trung gian. Nếu ứng dụng gửi nội dung nhạy cảm ở dạng có thể đọc trực tiếp, người không có quyền tiếp cận luồng truyền hoặc nơi lưu trữ có thể nhìn thấy thông tin ấy.

**Mã hóa (encryption)** biến một thông điệp có thể hiểu được thành dữ liệu mà người không sở hữu bí mật cần thiết không dễ khôi phục được, trong phạm vi giả định an toàn của thuật toán và cách triển khai.

Nhưng mã hóa không tự giải quyết mọi vấn đề:

- Một thông điệp **được giữ bí mật** vẫn có thể bị thay đổi hoặc thay thế nếu chỉ dùng một cơ chế mã hóa không xác thực.
- Người nhận có thể giải mã thành công nhưng **chưa biết chắc người gửi là ai**.
- Khóa có thể bị đánh cắp khỏi máy chủ, làm mất hiệu quả của thuật toán mã hóa rất mạnh.
- Kết nối HTTPS bảo vệ luồng truyền trong những giới hạn xác định; nó không tự ngăn người có quyền truy cập DB đọc dữ liệu sau khi server đã giải mã.
- Một thiết kế trao đổi khóa có thể tạo ra bí mật chung, nhưng vẫn bị **man-in-the-middle** nếu không xác thực danh tính phía đối diện.

Bài thuộc chương **An toàn thông tin** của module **COMPUTER_SCIENCE_FUNDAMENTALS**. Ta dùng kiến thức về bit, thuật toán, xác suất, toán học rời rạc, hệ điều hành, mạng và cơ sở dữ liệu để hiểu **mã hóa đối xứng**, **mật mã khóa công khai/bất đối xứng** và **trao đổi hoặc thỏa thuận khóa**.

### 1.1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **plaintext**, **ciphertext**, **key**, **nonce/IV**, **authentication tag** và **associated data**.
2. Giải thích mô hình hai bên cùng giữ khóa đối xứng và vì sao phân phối khóa là vấn đề lớn.
3. Hiểu vai trò của **AES-GCM** và **ChaCha20-Poly1305** trong mã hóa có xác thực.
4. Phân biệt khóa công khai và khóa bí mật; không nhầm **mã hóa**, **chữ ký số** và **thỏa thuận khóa**.
5. Mô tả trực giác **Diffie–Hellman (DH)** và **ECDH**, bao gồm một ví dụ số học nhỏ không an toàn cho thực tế.
6. Giải thích tại sao DH không xác thực có thể bị chen giữa và cách khóa công khai được gắn với danh tính qua **chứng chỉ/chữ ký**.
7. Hiểu vai trò của **KDF/HKDF**, khóa phiên, mã hóa lai và forward secrecy.
8. Đọc một sơ đồ handshake TLS ở mức khái niệm mà không coi TLS là một thuật toán mã hóa đơn lẻ.
9. Nêu các quy tắc quan trọng về **nonce**, khóa bí mật, vòng đời khóa, quyền truy cập và lưu trữ khóa.
10. Phân biệt **hash mật khẩu**, mã hóa dữ liệu có thể giải mã và chữ ký số.
11. Phân tích các tình huống rò khóa, thay đổi ciphertext, replay, mất khóa hoặc đổi khóa.
12. Thiết kế một giải pháp bảo vệ thông tin học viên theo **hợp đồng an toàn** và kiểm thử phù hợp.

### 1.2. Giới hạn của bài và các ví dụ

Đây là tài liệu nhập môn để **hiểu và sử dụng cơ chế mật mã đã được kiểm chứng**, không nhằm tự phát minh thuật toán hoặc tự viết thư viện mật mã production. Ví dụ Python dùng thư viện `cryptography` ở mức API minh họa, không được coi là đã chạy thử trong môi trường hiện tại. Các cấu hình TLS, hệ điều hành, HSM/KMS và khả năng hậu lượng tử có thể khác theo phiên bản và hệ thống.

Một số phép toán nhỏ dùng trong phần DH **cố ý không an toàn** để giải thích nguyên lý; tuyệt đối không dùng các tham số đồ chơi ấy để bảo vệ dữ liệu thật.

## 2. Ba mục tiêu bảo vệ: bí mật, toàn vẹn và xác thực

Mật mã học thường giúp đạt những mục tiêu cụ thể, nhưng cần xác định **đối thủ có khả năng làm gì**.

| Mục tiêu | Câu hỏi | Cơ chế thường liên quan |
| --- | --- | --- |
| **Confidentiality — tính bí mật** | Người không có khóa có đọc được dữ liệu không? | Mã hóa |
| **Integrity — tính toàn vẹn** | Dữ liệu có bị sửa mà không được phát hiện không? | MAC, AEAD, chữ ký số |
| **Authenticity — tính xác thực nguồn** | Người nhận có cơ sở tin thông điệp đến từ chủ thể/khóa hợp lệ không? | MAC trong nhóm cùng khóa, chữ ký số, giao thức xác thực |
| **Freshness — tính mới** | Đây có phải một yêu cầu cũ bị phát lại không? | Nonce giao thức, sequence number, timestamp window, replay cache |
| **Availability — tính sẵn sàng** | Dịch vụ có phục vụ được khi bị lỗi/tấn công không? | Không giải quyết chỉ bằng mã hóa; cần kiến trúc vận hành |
| **Authorization — phân quyền** | Chủ thể đã xác thực có quyền làm hành động này không? | Quy tắc ứng dụng/OS/DB, không chỉ mã hóa |

### 2.1. Bí mật không đồng nghĩa toàn vẹn

Một hệ mã hóa chỉ giữ bí mật có thể cho phép kẻ tấn công làm thay đổi ciphertext để gây thay đổi có dự đoán hoặc tạo plaintext sai sau giải mã. Các chế độ mã hóa hiện đại thường cần **kiểm tra toàn vẹn/xác thực trước khi sử dụng plaintext**.

### 2.2. MAC và chữ ký số khác nhau về chủ thể kiểm chứng

Một **MAC (message authentication code)** dùng khóa bí mật chung. Người có khóa có thể tạo/kiểm tra MAC, nhưng một MAC hợp lệ **không chứng minh cho bên thứ ba** chính xác thành viên nào trong nhóm cùng giữ khóa đã tạo thông điệp.

**Chữ ký số** được tạo bằng khóa ký bí mật và kiểm tra bằng khóa xác minh công khai. Nó giúp quy trách nhiệm ở mức **quyền kiểm soát khóa và cơ chế xác minh**, nhưng kết luận pháp lý về “không thể chối bỏ” còn phụ thuộc quản lý khóa, danh tính, thời điểm, quy trình và pháp luật.

### 2.3. Bảo mật luôn có phạm vi

HTTPS có thể bảo vệ byte truyền giữa trình duyệt và một endpoint TLS đã xác thực, nhưng:

- Trình duyệt hoặc server bị nhiễm mã độc có thể để lộ plaintext ở endpoint.
- Một reverse proxy kết thúc TLS có thể thấy dữ liệu đã giải mã.
- Ghi log request body chứa thông tin nhạy cảm có thể làm lộ dữ liệu.
- Database lưu plaintext có thể bị đọc bởi tài khoản có quyền.

Phải xác định **ai có thể đọc dữ liệu ở từng chặng** trước khi chọn công cụ.

## 3. Mô hình đối thủ (threat model): điều gì cần được bảo vệ?

Hãy xem ba tình huống khác nhau:

1. **Nghe lén mạng:** đối thủ nhìn thấy packet đi qua đường truyền.
2. **Sửa hoặc phát lại thông điệp:** đối thủ có thể thay byte, chèn packet hoặc gửi lại yêu cầu cũ.
3. **Chiếm quyền endpoint:** đối thủ có mã chạy trên thiết bị đã được cấp khóa hoặc đã giải mã dữ liệu.

Mỗi tình huống đòi biện pháp khác nhau. Mã hóa vận chuyển giải quyết phần lớn tình huống 1 khi triển khai đúng, nhưng không tự chữa tình huống 3.

### 3.1. Bản đồ tài sản và ranh giới tin cậy

~~~text
[Browser học viên]
      |
      | TLS: bảo vệ đường truyền tới TLS endpoint
      v
[Gateway / TLS terminator]
      |
      | Đường nội bộ có thể được bảo vệ tiếp bằng TLS/mTLS
      v
[Progress API] -----> [Database]
      |
      +--------------> [Event queue] -----> [Worker]
~~~

Các câu hỏi nên hỏi:

- Khóa tồn tại ở đâu, ai được phép dùng?
- TLS kết thúc ở gateway hay tới service đích?
- Database lưu dữ liệu mã hóa hay plaintext?
- Worker có thực sự cần truy cập thông tin nhạy cảm không?
- Logs, cache, backup, queue và môi trường test có dữ liệu ấy không?
- Phải bảo vệ dữ liệu ở **transit**, **rest** hay cả khi đang xử lý?

### 3.2. Không có thuật toán nào thay cho thiết kế quyền

Một attacker có quyền hợp lệ gọi API “đọc điểm của người khác” do lỗi phân quyền vẫn có thể nhận điểm qua HTTPS. **Mã hóa đường truyền không chữa lỗi authorization**.

## 4. Những thành phần cơ bản trong một phép mã hóa

Xét một sơ đồ khái niệm:

~~~text
Plaintext P -----------+
                       |
Key K -----------------+--> Encrypt --> Ciphertext C
                       |
Nonce N (nếu cần) -----+

Ciphertext C ----------+
Key K -----------------+--> Decrypt/Verify --> Plaintext P hoặc ERROR
Nonce N ---------------+
Authentication tag ----+
~~~

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Plaintext** | Dữ liệu đầu vào có nghĩa, trước khi mã hóa |
| **Ciphertext** | Dữ liệu đầu ra được mã hóa, không nên lộ nội dung gốc nếu bảo đảm giữ bí mật |
| **Secret key** | Thông tin bí mật quyết định phép mã hóa/giải mã hoặc MAC |
| **Public key** | Thông tin có thể công bố theo hệ khóa bất đối xứng, dùng cho phép toán được thiết kế |
| **Private key** | Khóa bí mật tương ứng với public key, phải được bảo vệ |
| **Nonce** | Giá trị “dùng một lần” theo yêu cầu của thuật toán/protocol; thường cần **không trùng dưới cùng khóa** |
| **IV** | Initialization vector, giá trị khởi tạo của một chế độ mã hóa; yêu cầu tùy chế độ |
| **Authentication tag** | Giá trị để phát hiện sửa đổi hoặc khóa sai trong cơ chế AEAD/MAC |
| **AAD** | Additional Authenticated Data: dữ liệu xác thực nhưng không mã hóa trong AEAD |
| **KDF** | Key derivation function: dẫn xuất khóa từ một bí mật thích hợp và ngữ cảnh |
| **Key agreement** | Hai phía tạo ra bí mật chung từ thông tin riêng/công khai theo protocol |
| **Key transport/wrapping** | Một phía tạo khóa rồi bảo vệ/đưa khóa đó cho phía khác |

### 4.1. Thuật toán công khai, khóa bí mật

Một hệ mật mã tốt không dựa vào việc “không ai biết tên thuật toán”. Theo tinh thần **nguyên lý Kerckhoffs**, cần thiết kế sao cho thuật toán/cách hoạt động có thể công khai, còn tính an toàn dựa vào **khóa và các giả định rõ ràng**.

Tự đổi tên thuật toán hoặc dùng một phép XOR bí mật không biến nó thành hệ mã hóa đủ an toàn.

### 4.2. Randomness không phải key derivation tùy tiện

Một khóa ngẫu nhiên cần được tạo bởi **nguồn ngẫu nhiên mật mã** phù hợp. Không nên dùng giờ hệ thống, tên người dùng hoặc các API sinh số giả ngẫu nhiên không dành cho an toàn mật mã như `random.random()` trong Python để sinh khóa.

### 4.3. Mã hóa dữ liệu khác mã hóa cách biểu diễn

Base64, hex, UTF-8 và nén **không phải thuật toán mã hóa bảo mật**. Base64 chỉ biểu diễn byte dưới dạng ký tự có thể truyền/ghi được; ai cũng có thể giải mã Base64 mà không cần khóa.

## 5. Mã hóa đối xứng: cùng một bí mật để bảo vệ và đọc dữ liệu

Trong mô hình **symmetric encryption**, hai phía cùng sở hữu một khóa bí mật hoặc những khóa được dẫn xuất liên quan theo protocol để mã hóa và giải mã.

~~~text
                 K (bí mật chung)
                 /              \
         Người gửi              Người nhận
         Encrypt(K,P)          Decrypt(K,C)
             |                      ^
             +---- ciphertext C ----+
~~~

Ở mô hình đơn giản:

\[
C = Enc_K(P)
\]

và:

\[
Dec_K(C)=P
\]

khi mọi đầu vào, tham số và kiểm tra cần thiết đều hợp lệ.

Các hệ thực tế hiện đại còn dùng nonce/IV, authentication tag và có thể có AAD; ký hiệu trên chỉ là mô hình tối giản, không đủ để triển khai.

### 5.1. Lợi ích

- Hiệu quả cho lượng dữ liệu lớn.
- Có thể triển khai bằng phần cứng/phần mềm tối ưu.
- Hữu ích cho TLS traffic encryption, disk/object encryption, database fields và message payloads.
- Một khóa dữ liệu có thể được sinh mới cho từng tệp/object/session.

### 5.2. Khó khăn lớn: phân phối và quản lý khóa

Nếu hai bên **chưa có kênh bí mật**, làm sao cả hai cùng biết khóa mà người nghe lén không biết? Gửi trực tiếp khóa đối xứng qua một kênh không được bảo vệ làm lộ bí mật.

Đây là một động cơ quan trọng của **mật mã bất đối xứng** và **thỏa thuận khóa**.

### 5.3. Chia một khóa cho quá nhiều đối tượng

Nếu 100 service dùng chung một khóa AES, bất kỳ service nào bị chiếm có thể làm lộ dữ liệu của nhóm cùng khóa. Cũng khó quy trách nhiệm ai đã tạo một MAC hợp lệ.

Tách khóa theo **mục đích, tenant, đối tượng và phạm vi quyền** giúp giảm mức thiệt hại nếu lộ khóa, nhưng thêm chi phí quản lý/rotation.

## 6. AES và ChaCha20: hai họ mật mã đối xứng quan trọng

### 6.1. AES — Advanced Encryption Standard

**AES** là một **block cipher** xử lý các khối dữ liệu có kích thước 128 bit, hỗ trợ khóa 128, 192 hoặc 256 bit. Một block cipher thuần chỉ là primitive; cần **mode of operation** và cơ chế xác thực phù hợp để mã hóa dữ liệu nhiều khối an toàn.

Không nên đọc “AES-256” rồi mặc định hệ thống đã có toàn vẹn, xác thực, chống replay hoặc quản lý khóa đúng.

### 6.2. ChaCha20

**ChaCha20** là stream cipher tạo một luồng byte có tính chất giả ngẫu nhiên từ khóa, nonce và trạng thái theo thiết kế, để kết hợp với dữ liệu. Khi dùng cho bảo mật ứng dụng, thường gặp tổ hợp **ChaCha20-Poly1305**, trong đó Poly1305 cung cấp phần xác thực thông điệp.

### 6.3. AES-GCM và ChaCha20-Poly1305

Hai lựa chọn phổ biến cho **AEAD (Authenticated Encryption with Associated Data)**:

| Cơ chế | Mã hóa | Xác thực | Nhận xét |
| --- | --- | --- | --- |
| **AES-GCM** | AES ở cấu trúc chế độ GCM | Tag GCM | Rộng rãi trong giao thức hiện đại; yêu cầu nonce đúng |
| **ChaCha20-Poly1305** | ChaCha20 | Poly1305 tag | Hữu ích trên nhiều nền tảng, đặc biệt khi không có tăng tốc AES phù hợp |

Chúng có yêu cầu cụ thể về **kích thước khóa, nonce, tag và giới hạn lượng dữ liệu**. Khi dùng thực tế, hãy dùng API thư viện có xác thực thay vì tự kết hợp một stream cipher với MAC tùy tiện.

### 6.4. “Mạnh hơn” không thể chỉ nhìn độ dài tên

So sánh AES-GCM với ChaCha20-Poly1305 không thể chỉ đếm bit trong tên thuật toán. Phải xét giả định bảo mật, triển khai có chống side-channel hay không, phần cứng, lượng dữ liệu mỗi khóa, nonce policy, yêu cầu platform và cấu hình protocol đã kiểm chứng.

## 7. AEAD: giữ bí mật và phát hiện thay đổi dữ liệu

Một phép AEAD mã hóa nội dung và xác thực các trường liên quan.

Viết khái quát:

\[
(C,T) = AEAD.Encrypt(K,N,P,A)
\]

Trong đó:

- `K`: khóa bí mật.
- `N`: nonce phù hợp cơ chế.
- `P`: plaintext.
- `A`: associated data (AAD).
- `C`: ciphertext.
- `T`: authentication tag.

Giải mã:

\[
AEAD.Decrypt(K,N,C,A,T)=
\begin{cases}
P & \text{khi xác thực hợp lệ},\\
ERROR & \text{khi xác thực thất bại}.
\end{cases}
\]

### 7.1. Đừng dùng plaintext khi tag chưa hợp lệ

Khi tag không hợp lệ, ứng dụng phải **từ chối nội dung**. Không được “giải mã được vài byte rồi cứ dùng” hoặc thử bỏ qua lỗi kiểm tra tag để cho chương trình chạy tiếp.

Một API AEAD tốt thường chỉ trả plaintext khi kiểm tra xác thực thành công theo hợp đồng.

### 7.2. AAD là gì?

Giả sử gửi một thông điệp:

~~~text
header:
  tenant_id = "school-A"
  record_type = "grade"
  schema_version = 2

encrypted payload:
  {"student_id":101,"score":8.5}
~~~

Nếu header cần được ràng buộc với ciphertext mà không cần giấu giá trị header, có thể đưa header theo biểu diễn byte xác định vào **AAD**. Khi bên nhận dùng AAD khác, xác thực thất bại.

**AAD không được mã hóa**: người đọc trên đường truyền vẫn có thể thấy header. Nếu `tenant_id` là dữ liệu nhạy cảm cần giữ bí mật, không được chỉ để nó trong AAD rồi tưởng đã mã hóa.

### 7.3. Cần chuẩn hóa encoding

`A=b"tenant=A|v=2"` và `A=b"v=2|tenant=A"` là hai chuỗi byte khác nhau. Nếu hai bên không thống nhất serialization của AAD, giải mã có thể thất bại dù đều hiểu cùng “ý nghĩa” logic.

Đừng tự ghép chuỗi không có phân tách rõ khiến hai tập trường khác nhau tạo cùng AAD; hãy dùng cấu trúc có phiên bản, encoding và cách biểu diễn nhất quán.

### 7.4. AEAD không tự ngăn replay

Một attacker ghi lại nguyên bộ `(N,A,C,T)` rồi gửi lại sau có thể tạo ra **một ciphertext vẫn hợp lệ**. AEAD bảo vệ nội dung khỏi bị sửa, nhưng **không tự biết thông điệp có phải lần đầu được xử lý không**.

Chống replay cần bổ sung **sequence number, nonce theo protocol, timestamp window, request ID, replay cache, idempotency hoặc state machine** tùy bài toán.

## 8. Nonce/IV: giá trị có thể công khai nhưng không được tùy tiện

**Nonce** thường không cần bí mật, nhưng cần thỏa điều kiện cụ thể của thuật toán. Với AES-GCM và ChaCha20-Poly1305 chuẩn, việc **tái sử dụng cùng cặp khóa–nonce** cho những thông điệp khác nhau có thể gây hậu quả nghiêm trọng về bí mật và/hoặc toàn vẹn.

### 8.1. Tại sao không dùng nonce cố định?

Một cách viết nguy hiểm:

~~~python
# PHẢN VÍ DỤ -- KHÔNG DÙNG:
nonce = b"\x00" * 12
# Mọi lần mã hóa với cùng khóa dùng lại nonce này.
~~~

Đó là lỗi thiết kế, không phải một tham số “cho dễ debug”. Những chế độ khác nhau có quy tắc IV/nonce khác nhau; không suy quy tắc của CBC từ GCM hay ngược lại.

### 8.2. Hai cách quản lý nonce phổ biến

- **Counter/sequence:** bảo đảm không lặp theo một khóa và đúng ranh giới nhiều writer, restart, failover.
- **Random nonce:** sử dụng CSPRNG và tuân giới hạn số lượng message theo xác suất va chạm/thiết kế của thư viện hoặc protocol.

Ví dụ API AES-GCM thường dùng nonce **96 bit (12 byte)**; không nên lấy ví dụ này làm bảo đảm rằng tạo nonce ngẫu nhiên 96 bit **vô hạn lần** dưới cùng khóa là an toàn. Rủi ro va chạm tăng theo số message và những giới hạn GCM cụ thể.

### 8.3. Nonce không phải salt mật khẩu

- **Nonce** đáp ứng yêu cầu về tính duy nhất/không lặp theo thuật toán mã hóa hoặc protocol.
- **Salt** trong hash mật khẩu hoặc KDF giúp tách kết quả, chống các phương thức đoán hàng loạt và có quy tắc khác.
- **IV** là tên chung của tham số khởi tạo; có thuật toán yêu cầu tính ngẫu nhiên/khó dự đoán khác với nonce chỉ cần duy nhất.

Không dùng các từ đó như thể chúng hoàn toàn tương đương.

### 8.4. Nhiều instance cùng dùng một khóa

Nếu hai worker khác máy cùng dùng khóa AES-GCM, mỗi worker tự bắt đầu counter nonce từ 0 sẽ tạo **nonce trùng giữa các instance**. Cần phân vùng không gian nonce, giao một trình phân phối duy nhất, sinh khóa riêng hoặc dùng chiến lược đã được thiết kế và kiểm chứng.

### 8.5. Rotate key cũng cần giải quyết dữ liệu cũ

Đổi sang khóa mới không làm những ciphertext cũ tự đổi. Cần giữ hoặc tái mã hóa khóa dữ liệu cũ theo chính sách, đồng thời quản lý **key ID/version** để biết khóa nào giải mã từng bản ghi.

## 9. Các chế độ mã hóa và những lựa chọn dễ sai

AES chỉ là một block cipher. Để mã hóa thông điệp dài và bảo vệ toàn vẹn, phải chọn chế độ phù hợp.

| Chế độ | Tính chất đáng nhớ | Khuyến nghị nhập môn |
| --- | --- | --- |
| **ECB** | Các khối plaintext giống nhau dưới cùng khóa cho ciphertext khối giống nhau, làm lộ mẫu | **Tránh** cho dữ liệu thông thường |
| **CBC** | Có yêu cầu IV/padding riêng, không tự xác thực | Không tự thiết kế CBC + padding/MAC cho ứng dụng mới |
| **CTR** | Tạo luồng khóa từ counter; không tự kiểm tra sửa đổi | Chỉ dùng trong thiết kế có authentication đúng |
| **GCM** | AEAD trên nền AES, có tag và AAD | Một lựa chọn phổ biến khi quản lý nonce đúng |
| **ChaCha20-Poly1305** | AEAD dùng stream cipher + authenticator | Một lựa chọn phổ biến phù hợp nhiều nền tảng |

### 9.1. Vì sao ECB làm lộ mẫu?

Khi hai khối plaintext 128-bit giống hệt được mã hóa bằng AES-ECB dưới cùng khóa, hai khối ciphertext tương ứng giống hệt. Điều này có thể tiết lộ cấu trúc lặp của dữ liệu dù người quan sát chưa biết giá trị gốc.

### 9.2. CBC/CTR không tự cho toàn vẹn

Nếu một ứng dụng dùng AES-CBC hoặc AES-CTR chỉ để mã hóa rồi giải mã và chấp nhận nội dung mà **không có xác thực phù hợp**, attacker có thể gây sửa đổi hoặc thao túng dữ liệu dưới những điều kiện nhất định.

Với ứng dụng mới, ưu tiên **AEAD chuẩn** với API được hỗ trợ. Nếu buộc tích hợp hệ thống cũ, cần rà soát thiết kế integrity/MAC và cách báo lỗi trước khi sử dụng.

### 9.3. Padding không phải bảo mật bổ sung

Với block mode cần padding, padding chỉ giúp biểu diễn dữ liệu có độ dài không chia hết cho block. Nó không cung cấp bảo mật khỏi sửa đổi, xác thực người gửi hay chống replay.

### 9.4. Phải giữ nguyên cả tag khi lưu trữ/truyền

Nếu tách ciphertext và tag để lưu, ứng dụng phải lưu/trao đúng tag, nonce, AAD và key version. Mất một thành phần có thể khiến dữ liệu **không thể xác thực/giải mã**, dù vẫn còn ciphertext.

## 10. Kích thước khóa, không gian tìm kiếm và an toàn thực tế

Một khóa `n` bit được sinh đều ngẫu nhiên có:

\[
2^n
\]

khả năng khác nhau. Nếu chỉ xét **brute force thuần túy** trên không gian khóa lý tưởng, một khóa `128` bit có `2^{128}` khả năng; tăng một bit làm gấp đôi số khả năng.

### 10.1. Entropy quan trọng hơn độ dài chuỗi

Chuỗi khóa dài 32 ký tự nhưng toàn là `A` không có 256 bit entropy. Một mật khẩu do người dùng chọn, dù rất dài, có thể có entropy khác xa khóa ngẫu nhiên 256 bit.

- **Key length**: số bit biểu diễn khóa.
- **Entropy**: mức độ khó đoán/độ không chắc chắn của nguồn sinh.
- **Security level**: ước lượng sức chống những loại tấn công theo giả định, không nhất thiết bằng độ dài khóa.

### 10.2. Chỉ dài hơn không có nghĩa luôn an toàn hơn

Một khóa 256 bit bị hard-code vào Git hoặc bị log ra terminal có thể bị lấy ngay, không cần brute force. Một thuật toán tự chế với khóa dài cũng có thể có lỗi logic nghiêm trọng.

Cần đánh giá đồng thời thuật toán, API, độ ngẫu nhiên, quản lý khóa, nonce policy, bảo vệ endpoint, giao thức và threat model.

### 10.3. Độ dài khóa bất đối xứng không so bit trực tiếp với AES

Một public-key system có tham số dài hàng nghìn bit không có nghĩa nó mạnh gấp nhiều lần AES-256. RSA, đường cong elliptic và AES dựa trên **bài toán toán học/loại tấn công khác nhau**, nên các con số bit không phải đơn vị an toàn so sánh trực tiếp.

### 10.4. An toàn “128 bit” không phải xác suất thực tế mọi lỗi bằng 2^-128

Những ước lượng an toàn thường nói về nỗ lực tấn công mật mã dưới một mô hình, không bao hàm lỗi nonce, rò khóa, code injection, quyền truy cập hay thiết bị đầu cuối bị chiếm.

## 11. Mật mã bất đối xứng: cặp khóa công khai và bí mật

Trong **asymmetric/public-key cryptography**, một chủ thể có cặp khóa liên quan về mặt toán học:

- **Public key:** có thể công bố cho các bên cần sử dụng.
- **Private key:** phải được giữ bí mật bởi chủ sở hữu hoặc hệ quản lý khóa được ủy quyền.

Sơ đồ mã hóa khóa công khai ở mức trực giác:

~~~text
Bob tạo key pair: public_B, private_B

Alice:
  biết public_B
  Encrypt(public_B, plaintext) -> ciphertext
             |
             v
     gửi ciphertext qua mạng
             |
             v
Bob:
  Decrypt(private_B, ciphertext) -> plaintext
~~~

### 11.1. Điểm mới so với symmetric encryption

Alice không cần biết **private_B** để mã hóa một thông điệp cho Bob. Điều này làm đơn giản một số bài toán phân phối bí mật ban đầu, nhưng phát sinh câu hỏi quan trọng:

**Làm sao Alice biết public key nhận được thực sự thuộc Bob?**

Nếu kẻ tấn công thay public_B bằng public_M của mình, việc mã hóa theo public_M sẽ bảo vệ nội dung **cho kẻ tấn công** chứ không phải Bob. Vì thế phải xác thực mối liên kết **danh tính ↔ public key**.

### 11.2. Không phải mọi cặp khóa làm được mọi phép toán

Một số loại khóa/giao thức khác nhau:

| Mục đích | Ví dụ primitive/họ thuật toán | Vai trò |
| --- | --- | --- |
| Public-key encryption | RSA-OAEP, ECIES theo thiết kế cụ thể | Bảo vệ một thông điệp/khóa dưới public key |
| Digital signature | Ed25519, ECDSA, RSA-PSS | Private key ký, public key kiểm tra |
| Key agreement | X25519/ECDH, finite-field DH | Hai phía góp bí mật để tạo shared secret |
| Key encapsulation (KEM) | KEM cổ điển/hậu lượng tử theo chuẩn phù hợp | Encapsulate/decapsulate shared secret theo protocol |

**X25519 không phải API “mã hóa dữ liệu bằng public key”**, và **Ed25519 không phải cơ chế thỏa thuận khóa**. Nhầm vai trò giữa chúng dễ dẫn tới code/API sai hoặc giao thức thiếu xác thực.

### 11.3. Dùng public key để “xác thực” cũng cần biết nguồn

Việc một chữ ký kiểm tra hợp lệ dưới public key X chỉ cho thấy dữ liệu được ký bởi bên kiểm soát private key tương ứng trong giả định của thuật toán. Nếu không biết X thuộc chủ thể nào, **chưa thể kết luận danh tính người ký**.

## 12. RSA: từ toán học modulo đến mã hóa an toàn

**RSA** là một họ thuật toán dựa trên phép toán modulo và những giả định toán học liên quan đến các số lớn được chọn đúng cách.

### 12.1. Trực giác về cặp khóa

Một cách khái niệm, RSA dùng:

- Public key chứa tham số `(n,e)`.
- Private key chứa thông tin giúp thực hiện phép toán ngược phù hợp như số mũ riêng `d` và tham số hỗ trợ.

Phép toán lũy thừa modulo là một thành phần cơ sở:

\[
c = m^e\bmod n.
\]

Nhưng **đây không phải hướng dẫn dùng raw/textbook RSA để mã hóa dữ liệu thật**. Mã hóa RSA thực tế phải dùng một **encoding/padding scheme an toàn** như RSA-OAEP với tham số được thư viện hỗ trợ.

### 12.2. Vì sao không dùng raw RSA?

Mã hóa raw RSA có những đặc tính khiến nó không đáp ứng mức an toàn hiện đại, chẳng hạn tính xác định và cấu trúc đại số có thể khai thác trong những mô hình tấn công nhất định. Việc “tự thêm vài byte ngẫu nhiên” không thay thế thiết kế OAEP đã được phân tích.

### 12.3. RSA-OAEP và RSA-PSS không cùng mục đích

- **RSA-OAEP:** cơ chế cho **public-key encryption**.
- **RSA-PSS:** cơ chế cho **digital signatures**.

Không gọi chúng thay nhau hoặc nghĩ rằng “ký chính là mã hóa bằng private key” theo nghĩa giao thức an toàn hiện đại. Chữ ký có định nghĩa, encoding và mô hình tấn công riêng.

### 12.4. Vì sao RSA thường không mã hóa nguyên tệp lớn?

Public-key encryption thường:

- Tốn tài nguyên hơn symmetric encryption cho khối lượng dữ liệu lớn.
- Có giới hạn kích thước plaintext theo khóa/padding.
- Không tự cung cấp giao thức truyền file, chunking, integrity toàn bộ ứng dụng.

Trong thực hành, người ta thường chọn **hybrid encryption**: sinh khóa đối xứng ngẫu nhiên, dùng AEAD mã hóa dữ liệu lớn, rồi bảo vệ khóa đối xứng bằng một phương pháp khóa công khai thích hợp.

### 12.5. Không chọn tham số bằng trực giác

Kích thước khóa, hash của OAEP/PSS, padding, mục đích key usage và lifecycle phải theo chính sách bảo mật hiện hành của hệ thống và thư viện. **Không dùng ví dụ RSA số nhỏ** để bảo vệ dữ liệu thật; các tham số chỉ vài chữ số có thể bị phá dễ dàng.

## 13. Chữ ký số: xác minh nguồn và tính toàn vẹn, không giấu nội dung

Chữ ký số dùng một cặp khóa dành cho **ký/xác minh**.

~~~text
Người ký                            Người nhận
  private_signing_key                  public_verify_key
          |                                   |
  Sign(private, message) -> signature       |
          |                                   |
          +------ message + signature ------>|
                                              |
                                   Verify(public, message, signature)
                                              |
                                        VALID / INVALID
~~~

### 13.1. Chữ ký không làm message bí mật

Một thông điệp có chữ ký vẫn có thể là plaintext cho ai cũng đọc được. Chữ ký giúp phát hiện sửa đổi và liên hệ thông điệp với khóa ký; **nếu cần giữ bí mật, vẫn phải mã hóa**.

### 13.2. Chữ ký không tự ngăn replay

Một chữ ký hợp lệ của lệnh “chuyển trạng thái bài nộp thành completed” vẫn hợp lệ nếu người khác gửi lại **cùng message và chữ ký**. Cần ngữ cảnh chống replay: sequence number, request ID, hạn dùng, timestamp window, trạng thái một lần, v.v.

### 13.3. Xác thực khóa ký cần một nguồn tin cậy

Nếu ai cũng có thể tự xưng `public_key_owner="School"`, kẻ tấn công có thể tự tạo khóa và ký dữ liệu rồi dán nhãn đó. Hệ thống phải xác minh **danh tính/chủ quyền khóa** qua chứng chỉ, danh sách khóa đáng tin, identity registry hoặc kênh phân phối được xác thực.

### 13.4. Ví dụ vai trò

- Một nhà phát hành ký metadata của gói cập nhật phần mềm để máy nhận kiểm tra.
- Dịch vụ chứng chỉ ký chứng nhận học viên sau khi xác minh điều kiện.
- Một API ký một loại token theo giao thức đã định, nhưng còn phải kiểm tra issuer, audience, expiry và key rotation; chữ ký hợp lệ không tự làm token có quyền vô hạn.

## 14. Đường cong elliptic và các vai trò ECDH, ECDSA, Ed25519

Mật mã đường cong elliptic sử dụng các phép toán trên nhóm điểm của một đường cong được thiết kế. Điều quan trọng ở mức nhập môn là **đúng primitive cho đúng mục đích**.

### 14.1. ECDH và X25519

**Elliptic Curve Diffie–Hellman (ECDH)** giúp hai phía tạo một **shared secret** từ private key của mỗi phía và public key của phía còn lại. **X25519** là một cơ chế thỏa thuận khóa cụ thể, thường được lựa chọn trong các thiết kế hiện đại phù hợp.

### 14.2. ECDSA và Ed25519

**ECDSA** và **Ed25519** là các cơ chế **digital signature**, không phải thuật toán dùng trực tiếp để mã hóa điểm số hoặc tạo shared secret theo API ECDH.

### 14.3. Có thể dùng cùng loại khóa cho mọi mục đích không?

Không nên tự sử dụng một cặp khóa lẫn lộn cho ký và trao đổi khóa. Nhiều thư viện dùng các loại đối tượng khác nhau cho X25519 và Ed25519, và các protocol có quy định **key usage** riêng. Tách khóa theo mục đích giúp tránh tương tác không mong đợi và cải thiện quản lý quyền.

### 14.4. EC không có nghĩa tự xác thực

Một public key ECDH được nhận từ mạng **không tự được gắn với danh tính**. Nếu không có giao thức xác thực, người nhận có thể đang thỏa thuận khóa với kẻ chen giữa.

## 15. Diffie–Hellman: tạo một bí mật chung mà không gửi bí mật ấy

**Diffie–Hellman (DH)** giải quyết bài toán hai bên muốn tạo shared secret qua kênh có thể bị nghe lén, theo những giả định toán học của hệ thống.

### 15.1. Sơ đồ trao đổi

~~~text
Alice                                   Bob
Bí mật a                               Bí mật b
Thông số công khai p, g                p, g
    |                                     |
Tính A = g^a mod p                    Tính B = g^b mod p
    |                                     |
    +-------------- A ------------------>|
    |<------------- B -------------------+
    |                                     |
Tính S_A = B^a mod p                  Tính S_B = A^b mod p

                 S_A = S_B
~~~

Về mặt toán học:

\[
(g^b)^a \bmod p = (g^a)^b \bmod p = g^{ab}\bmod p.
\]

**Hai phía không gửi trực tiếp a, b hoặc shared secret S.** Đối thủ có thể thấy `p,g,A,B` nhưng không dễ tính `S` khi tham số và bài toán toán học được chọn đúng theo giả định.

### 15.2. Ví dụ số học nhỏ để hiểu cơ chế

**Ví dụ học tập cố ý không an toàn**:

\[
p=23,\quad g=5.
\]

Alice chọn `a=6` và tính:

\[
A=5^6\bmod23=8.
\]

Bob chọn `b=15` và tính:

\[
B=5^{15}\bmod23=19.
\]

Alice nhận `B=19` rồi tính:

\[
S_A=19^6\bmod23=2.
\]

Bob nhận `A=8` rồi tính:

\[
S_B=8^{15}\bmod23=2.
\]

Cả hai ra `S=2` dù không truyền `a=6` hay `b=15`.

### 15.3. Vì sao đây chỉ là đồ chơi?

Vì `p=23` quá nhỏ, người quan sát có thể thử hết những số mũ để tìm bí mật. Triển khai DH thật cần nhóm/tham số đủ an toàn, kiểm tra public key/peer input theo protocol và cách dẫn xuất khóa phù hợp. **Không dùng chung secret số 2 trực tiếp như khóa AES thực tế.**

### 15.4. Diffie–Hellman không phải “Alice mã hóa dữ liệu cho Bob”

DH là **key agreement**; sau khi có shared secret và dẫn xuất khóa phiên, hai phía dùng thuật toán khác như AEAD để mã hóa message. DH tự nó không cung cấp tag xác thực nội dung, anti-replay hay quyền truy cập.

## 16. Vì sao DH thuần có thể bị man-in-the-middle?

Đối thủ Mallory có thể thay public value trên kênh Alice–Bob:

~~~text
Alice                      Mallory                         Bob
  |--- A của Alice --------->|                              |
  |                          |--- M1 của Mallory ---------->|
  |                          |<-- B của Bob ---------------|
  |<-- M2 của Mallory -------|                              |

Alice tạo secret với Mallory.
Bob tạo secret khác với Mallory.
Mallory có thể giải mã/đọc/chuyển tiếp theo hai kết nối.
~~~

Alice và Bob đều có thể tính ra một shared secret thành công, nhưng **không phải shared secret chỉ giữa Alice và Bob**.

### 16.1. Bài toán xác thực public key

Nếu Alice không biết giá trị ECDH/DH nhận được thực sự gắn với Bob, Alice không có cơ sở kết luận peer là Bob chỉ từ việc tính ra shared secret.

Giải pháp thường dùng một **authenticated key exchange protocol**: gắn các public share vào transcript được ký/chứng minh bằng khóa hoặc danh tính đã xác thực, sau đó xác minh toàn bộ giao thức trước khi dùng session keys.

### 16.2. Chứng chỉ/chữ ký đóng vai trò gì?

Trong một thiết kế như TLS hiện đại, server có thể chứng minh quyền kiểm soát một khóa danh tính đã được xác minh qua chứng chỉ và ký dữ liệu handshake theo protocol. Điều này ngăn một kẻ chen giữa tự thay key share mà vẫn vượt qua kiểm tra xác thực đúng cách.

### 16.3. “Chỉ thấy khóa chung giống nhau” chưa đủ

Nếu dùng một giao thức xác nhận khóa không xác thực danh tính, Alice chỉ biết bên kia sở hữu bí mật tương ứng với public share tham gia, **không biết chắc bên kia là Bob**. Việc xác thực phải được thiết kế từ đầu, không được thêm một chuỗi `username` không bảo vệ vào sau handshake rồi coi là xong.

## 17. Key agreement, key transport và KEM: ba cách tiếp cận có liên quan

Những tên gọi này thường cùng xuất hiện trong thiết kế “đưa hai bên đến một session key”, nhưng không hoàn toàn đồng nghĩa.

### 17.1. Key agreement

Hai phía cùng góp thông tin bí mật để dẫn xuất shared secret. Ví dụ `X25519` hoặc finite-field DH. Trong giao thức cổ điển với ECDH, mỗi phía có private scalar và public share, rồi tính kết quả chung.

### 17.2. Key transport

Một bên tạo một khóa đối xứng ngẫu nhiên rồi **bảo vệ khóa ấy khi gửi** cho bên kia, ví dụ dùng một cơ chế public-key encryption hoặc key wrapping được quy định. Cách làm không nhất thiết cho forward secrecy tự động.

### 17.3. Key encapsulation mechanism (KEM)

Một KEM cung cấp các thao tác khái niệm:

- `Encapsulate(public_key) -> (encapsulation_ciphertext, shared_secret)`.
- `Decapsulate(private_key, encapsulation_ciphertext) -> shared_secret`.

KEM xuất hiện cả trong thiết kế cổ điển và hậu lượng tử. Một KEM riêng lẻ **không thay thế xác thực peer**, ràng buộc transcript và quản lý khóa của cả giao thức.

### 17.4. Kết quả chung vẫn cần KDF và phân tách mục đích

Không được giả định output của mọi `exchange/decapsulate` đã là khóa ứng dụng an toàn cho **mọi thuật toán, mọi hướng và mọi mục đích**. Các protocol hiện đại dùng **key schedule/KDF** để tạo đúng số byte, phân tách khóa và gắn vào transcript.

## 18. KDF/HKDF: từ một shared secret đến nhiều khóa sử dụng

Một **key derivation function (KDF)** lấy một bí mật có nguồn phù hợp, kết hợp ngữ cảnh và tạo ra các khóa con có mục đích rõ.

Ví dụ:

~~~text
X25519 shared secret
         |
         v
 HKDF with context/salt
         |
         +--> client_to_server_key
         |
         +--> server_to_client_key
         |
         +--> exporter/application_key (nếu protocol quy định)
~~~

### 18.1. Tại sao cần key separation?

Nếu cùng một giá trị khóa được dùng trực tiếp cho nhiều giao thức, thuật toán hoặc hướng truyền, các giả định nonce/cấu trúc message có thể tương tác theo cách khó phân tích.

Key separation cho phép:

- Khóa đọc/ghi theo hai hướng khác nhau.
- Khóa phục vụ loại dữ liệu khác nhau.
- Khóa riêng cho môi trường hoặc phiên bản giao thức.
- Dễ áp dụng rotation và tránh cross-protocol confusion.

### 18.2. HKDF ở mức khái niệm

**HKDF (HMAC-based Extract-and-Expand KDF)** thường có hai ý tưởng:

1. **Extract:** lấy input keying material và salt để tạo intermediate pseudorandom key.
2. **Expand:** dùng khóa trung gian và `info` ngữ cảnh để tạo ra khóa đầu ra với độ dài mong muốn.

Không cần tự viết HKDF; dùng implementation tiêu chuẩn. `salt` có thể công khai, `info` thường không bí mật nhưng phải nhất quán theo protocol.

### 18.3. HKDF không dành cho mật khẩu yếu

Mật khẩu do người dùng nhớ thường có entropy thấp và cần **password hashing/KDF chậm có chính sách chuyên biệt** như Argon2id hoặc scrypt theo khả năng môi trường, chứ không chỉ lấy mật khẩu đưa qua HKDF rồi dùng làm khóa dài 256 bit.

KDF không thể **tạo ra entropy bí mật mới** từ một đầu vào dễ đoán. Chuỗi output dài không chứng minh đầu vào mạnh.

### 18.4. Không dùng lại một shared secret vô hạn

Protocol thường có quy tắc **key update/rekey**, giới hạn số message/nonce và thời gian sống session. Nếu một session kéo dài quá lâu mà không quản lý nonce và key usage, các bảo đảm có thể không còn thỏa điều kiện thiết kế.

## 19. Mã hóa lai (hybrid encryption): khóa công khai bảo vệ khóa đối xứng

Với một tệp bài nộp dài hàng megabyte, dùng public-key encryption trực tiếp cho toàn bộ tệp thường không thích hợp. Thay vào đó:

1. Sinh **khóa dữ liệu đối xứng** (`DEK`) bằng nguồn ngẫu nhiên mật mã.
2. Dùng AEAD để mã hóa tệp bằng DEK và nonce hợp lệ.
3. Bảo vệ DEK bằng **public-key encryption/KEM + KDF/wrapping** theo thiết kế.
4. Gửi/lưu ciphertext, nonce, tag, wrapped DEK và metadata phiên bản cần thiết.
5. Người nhận dùng private key phù hợp để khôi phục DEK, rồi dùng AEAD kiểm tra và giải mã.

~~~text
                            Tệp plaintext
                                  |
                          Random DEK (AES key)
                                  |
                             AES-GCM AEAD
                                  |
                         C, nonce, tag, AAD
                                  |
Public key của người nhận --------+---> Wrap/encapsulate DEK
                                        |
                                        v
                               protected_DEK
                                        |
                         +--------------+--------------+
                         | C, N, tag, protected_DEK,   |
                         | key_id, algorithm_version   |
                         +--------------+--------------+
                                        |
                                Người nhận
                                        |
                    private key -> unwrap/recover DEK
                                        |
                               AEAD verify/decrypt
                                        |
                                  Plaintext
~~~

### 19.1. Vai trò riêng của hai loại mật mã

- **Asymmetric:** giúp bảo vệ/thiết lập khóa mà phía gửi không phải biết private key của phía nhận.
- **Symmetric:** hiệu quả cho dữ liệu lớn, hỗ trợ AEAD bảo vệ bí mật và toàn vẹn.
- **Metadata/protocol:** định nghĩa thuật toán, key ID, nonce, tag, AAD, encoding và cách xác minh khóa.

### 19.2. Cẩn thận khi nhiều người cùng có quyền đọc

Nếu năm người được phép mở một tệp, không nhất thiết phải mã hóa **nội dung tệp** năm lần. Có thể dùng một DEK cho nội dung và tạo năm bản **wrapped DEK** theo khóa/quyền của từng người, tùy threat model.

Nhưng việc thu hồi quyền một người **không tự làm người đó quên DEK hoặc plaintext đã lấy trước đó**. Muốn ngăn truy cập vào bản mã mới, có thể phải rotate/re-encrypt và thay chính sách cấp khóa, đồng thời thừa nhận không thể tự xóa những bản sao dữ liệu đã bị tải xuống.

### 19.3. Metadata cũng cần toàn vẹn

Một attacker thay `key_id`, `tenant_id` hoặc loại thuật toán có thể tạo lỗi hoặc gây nhầm ngữ cảnh nếu protocol không gắn chặt metadata vào ciphertext. Dùng encoding xác định, AAD, versioning và quy tắc xử lý thuật toán cố định/allowlist để tránh lỗi **key confusion/downgrade**.

## 20. TLS/HTTPS: giao thức kết hợp nhiều primitive để bảo vệ kênh

**TLS (Transport Layer Security)** không phải tên một thuật toán AES hay RSA đơn lẻ. Nó là một **giao thức** phối hợp:

- Thỏa thuận bộ khả năng/protocol version.
- Xác thực danh tính phía cần xác thực.
- Thỏa thuận/thiết lập shared secret.
- Dẫn xuất session traffic keys.
- Mã hóa và xác thực dữ liệu bằng cơ chế bảo vệ record.
- Quản lý transcript, sequence, nonce và key update theo chuẩn.

### 20.1. Trực giác handshake TLS 1.3

Sơ đồ khái niệm của một handshake thông dụng, **không phải bản mã chính xác của mọi chế độ TLS 1.3**:

~~~text
Trình duyệt                                  Server
    |                                         |
    |------ ClientHello, supported choices,  |
    |       key share ----------------------->|
    |                                         |
    |<----- ServerHello, selected choices, ---|
    |       server key share -----------------|
    |                                         |
    |        Hai phía tính shared secret      |
    |        và dẫn xuất handshake keys       |
    |                                         |
    |<----- Certificate, CertificateVerify, -|
    |       Finished (được bảo vệ theo TLS) --|
    |                                         |
    |--- Client Finished -------------------->|
    |                                         |
    |<====== Application data bảo vệ ========>|
~~~

Trong TLS 1.3 chuẩn, một nhóm handshake message sau `ServerHello` được bảo vệ bởi handshake traffic keys; các chi tiết kỹ thuật có thể khác nếu dùng resumption/PSK, client auth hoặc extension.

### 20.2. TLS dùng symmetric và asymmetric vì lý do khác nhau

- **Khóa công khai/xác thực:** giúp trình duyệt xác minh server đang nắm khóa danh tính phù hợp với hostname/chứng chỉ hoặc cơ chế xác thực được tin cậy.
- **(EC)DHE hoặc cơ chế trao đổi/thiết lập khóa phù hợp:** tạo bí mật cho session.
- **HKDF/key schedule:** dẫn xuất khóa cho từng giai đoạn/hướng.
- **AEAD:** bảo vệ application data với hiệu suất cao.

Không được suy rằng HTTPS hiện đại “dùng RSA để mã hóa từng byte của HTTP”; thực tế dữ liệu ứng dụng chủ yếu được bảo vệ bằng **symmetric AEAD** sau handshake.

### 20.3. TLS có xác thực cả hai bên không?

Trong các kết nối HTTPS phổ biến, browser **xác thực server** qua chứng chỉ/hostname. Client thường được xác thực ở tầng ứng dụng bằng session/token/password hoặc cơ chế khác.

**Mutual TLS (mTLS)** có thể xác thực thêm client bằng chứng chỉ nếu được cấu hình, nhưng mTLS vẫn không tự quyết định client có quyền xem điểm của học viên nào. Authentication và authorization là hai bước khác nhau.

### 20.4. TLS termination và mạng nội bộ

Một load balancer có thể **kết thúc TLS** rồi gửi request tới service nội bộ. Đường nội bộ có được mã hóa tiếp hay không phụ thuộc cấu hình. Vì vậy biểu tượng ổ khóa trên trình duyệt không chứng minh dữ liệu được mã hóa liên tục cho tới DB hoặc worker.

### 20.5. 0-RTT và replay

Một số chế độ TLS 1.3 cho phép **early data (0-RTT)** trong ngữ cảnh resumption, có những giới hạn chống replay và yêu cầu từ phía ứng dụng. Không nên gửi thao tác có side effect không idempotent qua 0-RTT chỉ vì muốn giảm latency; phải theo đúng policy của protocol/server.

## 21. Chứng chỉ, PKI và xác thực khóa công khai

Giả sử Alice tải một public key từ Internet. Nếu kẻ tấn công thay key ấy, Alice có thể thỏa thuận khóa an toàn về mặt toán học **với nhầm người**.

**PKI (Public Key Infrastructure)** giúp phân phối, xác minh và quản lý những mối liên kết giữa **danh tính và public key** theo một mô hình tin cậy.

### 21.1. Certificate nói gì?

Một chứng chỉ X.509 trong hệ TLS web thường chứa thông tin như:

- Public key của thực thể.
- Tên/định danh được chứng nhận (thường kiểm tra hostname qua SAN).
- Khoảng thời gian hiệu lực.
- Issuer và chữ ký của bên cấp.
- Các trường key usage, extended key usage và các extension liên quan.

### 21.2. Chuỗi tin cậy

~~~text
Trusted Root CA
     |
     v
Intermediate CA
     |
     v
Server certificate
     |
     v
Public key gắn với hostname theo quy tắc xác minh
~~~

Client cần xác minh chuỗi chữ ký và những điều kiện sử dụng, dựa vào **trust anchors** đã được cấu hình. Không thể coi “certificate có chữ ký nào đó” là đủ khi chưa kiểm tra **người ký có đáng tin và phù hợp mục đích hay không**.

### 21.3. Hostname validation

Nếu client kết nối tới `grades.example.edu`, chứng chỉ chỉ hợp lệ cho `other.example.edu` không tự đủ. Việc so khớp hostname theo quy tắc SAN/wildcard phù hợp là bước riêng rất quan trọng.

### 21.4. Thời hạn, thu hồi và các điều kiện khác

Một chứng chỉ có thể bị hết hạn, bị thu hồi hoặc dùng sai mục đích. Chi tiết kiểm tra revocation, stapling, policy và tình huống offline thay đổi theo client/platform; không nên coi mọi browser có cùng hành vi khi nguồn trạng thái thu hồi không truy cập được.

### 21.5. Không vô hiệu hóa xác minh để “chữa lỗi kết nối”

Một phản ví dụ nguy hiểm:

~~~python
# PHẢN VÍ DỤ -- KHÔNG DÙNG TRONG SẢN PHẨM:
# requests.get("https://grades.example.edu", verify=False)
~~~

Bỏ xác minh TLS certificate có thể cho phép kết nối tới endpoint giả mạo và vô hiệu hóa mục tiêu xác thực server, ngay cả khi kết nối vẫn được mã hóa.

Để khắc phục lỗi chứng chỉ, cần sửa chain, hostname, trust store, đồng hồ thiết bị hoặc cấu hình đúng, **không tắt verification**.

### 21.6. Pinning và private PKI có đánh đổi

Certificate/public-key pinning có thể giảm một số rủi ro tin cậy trong mô hình nhất định, nhưng dễ làm ứng dụng mất kết nối khi rotate key nếu không có kế hoạch backup pins và cập nhật. Private PKI cho dịch vụ nội bộ cũng cần issuance, distribution, renewal, revocation và audit.

## 22. Forward secrecy: lộ khóa dài hạn có giải mã được lưu lượng cũ không?

**Forward secrecy** (thường gọi perfect forward secrecy theo lịch sử) là thuộc tính giao thức giúp bảo vệ khóa phiên quá khứ trước nguy cơ lộ **khóa danh tính dài hạn** ở thời điểm sau, dưới những giả định cụ thể.

### 22.1. Mô hình cần phân biệt

Trường hợp một session key được **truyền hoặc khôi phục từ private key RSA dài hạn** theo một giao thức key transport cũ:

~~~text
Attacker ghi lại ciphertext bắt tay trong quá khứ.
Sau nhiều năm attacker có private key dài hạn.
Nếu protocol cho phép, attacker có thể khôi phục session key cũ.
~~~

Trường hợp dùng **ephemeral (EC)DHE** đã xác thực:

~~~text
Mỗi phiên tạo bí mật DH tạm thời.
Sau khi dùng, bí mật tạm thời được hủy theo policy.
Private key dài hạn chủ yếu xác thực handshake.
Rò private key dài hạn sau đó không tự lộ shared secret phiên cũ.
~~~

### 22.2. Điều kiện forward secrecy

Không được hứa forward secrecy nếu:

- Ephemeral private key bị log/lưu rồi bị lấy.
- Session traffic key được giữ lâu và bị lộ.
- Endpoint đã bị chiếm **trong lúc session chạy**.
- Random generator hoặc protocol bị lỗi.
- Có các chế độ phiên/PSK khác với hợp đồng security khác.

Forward secrecy là một **tính chất có điều kiện của toàn giao thức và cách quản lý bí mật**, không phải một thuộc tính magic của ký hiệu “ECDH”.

### 22.3. Ephemeral không có nghĩa “không cần xác thực”

Một phiên DHE tạo khóa tạm thời có thể giữ bí mật với người chỉ nghe lén, nhưng không chống kẻ chen giữa chủ động nếu không xác minh danh tính peer và handshake transcript.

## 23. Mã hóa đường truyền, mã hóa lưu trữ và mã hóa đầu cuối

### 23.1. Encryption in transit

Ví dụ TLS giữa browser và API giúp bảo vệ dữ liệu **trong kênh truyền giữa những TLS endpoints đã xác thực**. Nó không bảo vệ dữ liệu ở nơi server lưu plaintext sau giải mã.

### 23.2. Encryption at rest

Một DB, ổ đĩa hoặc object store có thể được cấu hình mã hóa dữ liệu lưu trữ. Cần phân biệt:

- **Full-disk/volume encryption:** bảo vệ khi thiết bị/lưu trữ bị truy cập không có khóa ở tầng phù hợp.
- **Database/storage-managed encryption:** bảo vệ dữ liệu theo tính năng hệ lưu trữ, với quyền quản lý khóa nhất định.
- **Application/field-level encryption:** ứng dụng tự mã hóa một số trường trước khi gửi DB, tạo phạm vi bảo vệ khác.

Mã hóa at rest không tự chặn một tài khoản DB có quyền truy vấn dữ liệu đã được giải mã bởi engine hoặc ứng dụng.

### 23.3. End-to-end encryption

Trong thiết kế **end-to-end encryption (E2EE)**, chỉ các endpoint được định nghĩa là bên tham gia mới được cấp khả năng giải mã nội dung theo protocol; server trung gian có thể chỉ giữ ciphertext.

Tuy nhiên E2EE cũng cần:

- Xác thực public keys của endpoint.
- Key rotation, multi-device, lost-device recovery.
- Quản lý metadata và thành viên nhóm.
- Chính sách xử lý backup và khóa thiết bị.
- Cách giải quyết khi một endpoint bị chiếm quyền.

Một hệ thống “mã hóa DB trước khi lưu” không tự là E2EE nếu server vốn có đủ khóa để giải mã mọi nội dung.

### 23.4. Sự thật quan trọng

Dữ liệu cần được xử lý bởi một chương trình tại một thời điểm, khi ấy **plaintext hoặc trạng thái tương đương có thể tồn tại trong bộ nhớ của endpoint có quyền**. An toàn dữ liệu phải bao gồm OS isolation, kiểm soát quyền, chống rò qua log, backup và quản trị khóa; không chỉ chọn AES-256.

## 24. Mật khẩu: không dùng mã hóa giải được khi không cần khôi phục plaintext

Mật khẩu người dùng thường được server dùng để **kiểm tra có khớp** khi đăng nhập, không cần lấy lại mật khẩu gốc.

### 24.1. Vì sao không lưu plaintext?

Nếu DB rò rỉ, plaintext passwords có thể bị dùng để truy cập tài khoản, và người dùng thường tái sử dụng mật khẩu ở nhiều dịch vụ.

### 24.2. Vì sao không chỉ mã hóa mật khẩu bằng AES?

Nếu server giữ khóa AES để giải mã mọi mật khẩu, khi kẻ tấn công lấy cả DB và khóa, họ có thể khôi phục toàn bộ mật khẩu. Nếu nghiệp vụ chỉ cần xác minh mật khẩu, giải pháp phù hợp hơn là **password hashing có salt riêng** bằng thuật toán được thiết kế chống đoán mật khẩu.

### 24.3. Salted password hashing

Một hệ thống thường dùng:

~~~text
password của người dùng
       |
       +-- salt riêng, ngẫu nhiên
       |
       v
Argon2id / scrypt / password hashing phù hợp
       |
       v
stored verifier + salt + parameters
~~~

Khi đăng nhập, hệ thống chạy quy trình xác minh theo API của thuật toán đã chọn và so sánh kết quả một cách phù hợp.

**Argon2id** thường là lựa chọn đáng cân nhắc trong nhiều thiết kế hiện đại nhờ cơ chế có thể cấu hình chi phí bộ nhớ và thời gian; tham số phải được chọn theo môi trường và cập nhật. **scrypt** và **PBKDF2** có thể có vị trí trong các hệ thống/chuẩn khác. Không tự viết một vòng SHA-256 đơn giản rồi mặc định đủ chống đoán offline.

### 24.4. Hash và mã hóa là hai bài toán khác nhau

| Yêu cầu | Cơ chế phù hợp |
| --- | --- |
| Kiểm tra người dùng nhập đúng password | Password hashing + salt/parameters |
| Cần khôi phục số điện thoại/email để xử lý | Encryption có quản lý khóa, nếu cần thêm bảo vệ ngoài access control |
| Xác minh tài liệu do ai ký | Digital signature |
| Trao đổi session key qua kênh không bí mật | Authenticated key exchange |
| Kiểm tra byte có bị đổi sau khi mã hóa | AEAD authentication tag |

### 24.5. Không dùng password hashing để “mã hóa tệp”

Password hashing không phải một thuật toán mã hóa dữ liệu có thể giải mã. Nếu người dùng cần mã hóa file bằng passphrase, phải dùng password-based key derivation với tham số phù hợp rồi AEAD và một thiết kế file format/key recovery cẩn thận.

## 25. Quản lý vòng đời khóa: sinh, lưu, dùng, xoay vòng và hủy

Một thuật toán mã hóa mạnh có thể thất bại nếu khóa bị lộ hoặc sử dụng sai.

### 25.1. Vòng đời

~~~text
Generate key
     |
     v
Store securely and assign identity/version
     |
     v
Authorize use
     |
     v
Encrypt / Decrypt / Sign / Agree
     |
     +---- Rotate / Rewrap / Rekey ----+
     |                                 |
     v                                 v
Retire old key                    New active key
     |
     v
Archive if needed / Destroy subject to retention
~~~

### 25.2. Sinh khóa

Dùng CSPRNG do OS/thư viện cung cấp. Không:

- Dùng thời gian hiện tại làm khóa.
- Dùng `random.randint` cho khóa bí mật.
- Tự mã hóa một chuỗi dễ đoán thành “khóa” không có entropy.
- Hard-code khóa trong source/repository.
- Chia một khóa production cho test/dev để tiện debug.

### 25.3. Lưu khóa

Những lựa chọn tùy threat model:

- KMS/HSM được quản lý với IAM và audit.
- Secret manager phù hợp nếu phải cấp khóa cho process.
- Keystore/secure enclave/hardware-backed storage trên thiết bị.
- Cơ chế key wrapping và phân tách quyền trên DB/storage.

Không có lựa chọn nào tự chống được một ứng dụng đã bị chiếm quyền **và đang được phép yêu cầu giải mã**. Cần hạn chế quyền, số thao tác và khả năng sử dụng khóa.

### 25.4. Key version và key ID

Một bản ciphertext có thể cần metadata:

~~~text
format_version = 1
algorithm = "AES-256-GCM"
key_id = "data-key-2026-11"
nonce = ...
ciphertext_and_tag = ...
aad_binding = ...
~~~

`key_id` không phải secret, nhưng cần bảo vệ chống thay đổi ngữ cảnh theo thiết kế. Không tin mù quáng `algorithm` hoặc `key_id` đến từ input không tin cậy để cho attacker yêu cầu thuật toán yếu/khóa sai mục đích.

### 25.5. Rotation khác re-encryption

- **Key rotation:** thay khóa dùng cho dữ liệu ghi mới hoặc quyền sử dụng hiện tại.
- **Rewrap:** giữ DEK mã hóa nội dung, nhưng bảo vệ lại DEK dưới KEK mới.
- **Re-encryption:** giải mã rồi mã hóa lại nội dung bằng DEK mới phù hợp.

Mỗi lựa chọn có chi phí và mốc rủi ro khác nhau. Nếu **DEK đã lộ**, chỉ rewrap DEK dưới KEK mới không làm dữ liệu từng mã hóa bằng DEK ấy trở lại bí mật.

### 25.6. Khi mất khóa

Nếu không còn bất kỳ bản sao khóa hợp lệ nào để giải mã một ciphertext, mã hóa mạnh thường có nghĩa **dữ liệu thực tế không thể khôi phục**. Vì vậy backup khóa, quyền phục hồi, retention và quy trình hủy cần được thiết kế cùng nhu cầu bảo mật.

### 25.7. Trách nhiệm và audit

Ai được gọi `decrypt`? Ai được tạo khóa? Ai được thay key policy? Có log sự kiện cấp quyền và sử dụng khóa không? Có separation of duties giữa vận hành DB và vận hành KMS không? **Quyền dùng khóa thường quan trọng ngang quyền đọc ciphertext**.

## 26. Envelope encryption: quản lý nhiều khóa dữ liệu bằng một khóa gốc

**Envelope encryption** là cách phổ biến để mã hóa nhiều object với các khóa dữ liệu riêng mà không phải cấp quyền trực tiếp sử dụng một master key cho mọi thao tác xử lý nội dung.

~~~text
                     KMS / HSM
                        |
                    KEK (Key Encryption Key)
                        |
                   Wrap / Unwrap
                        |
             wrapped DEK (per object)
                        |
                        v
Object plaintext -- AEAD with DEK --> ciphertext
                        |
               Store encrypted object,
               nonce, tag, wrapped DEK, metadata
~~~

### 26.1. Phân biệt DEK và KEK

- **DEK (Data Encryption Key):** mã hóa dữ liệu thực tế.
- **KEK (Key Encryption Key):** bảo vệ DEK, thường được quản lý tập trung hoặc trong HSM/KMS.

### 26.2. Một dòng xử lý ghi

1. Ứng dụng xin/tạo DEK theo hợp đồng.
2. Ứng dụng AEAD-encrypt dữ liệu bằng DEK.
3. DEK được wrap/encrypt dưới KEK được quản lý.
4. Lưu object ciphertext và wrapped DEK, version, nonce/tag, AAD cần thiết.
5. Xóa/giảm thời gian giữ plaintext và DEK trong bộ nhớ khi thực tế cho phép.

### 26.3. Một dòng xử lý đọc

1. Xác thực danh tính và **quyền đọc dữ liệu**.
2. Lấy ciphertext, wrapped DEK và metadata đúng.
3. Hệ có quyền gọi KMS unwrap DEK.
4. Dùng AEAD verify/decrypt theo nonce/AAD/tag.
5. Chỉ trả plaintext cho chủ thể được phép.

### 26.4. Envelope encryption không tự là E2EE

Nếu server ứng dụng có thể yêu cầu unwrap rồi giải mã nội dung cho mọi người dùng, server vẫn là một endpoint có quyền xem plaintext. E2EE yêu cầu mô hình phân phối khóa khác, để server trung gian không được cấp khả năng đọc nội dung.

### 26.5. Lộ KEK và lộ DEK khác phạm vi

Nếu một DEK của một object bị lộ, những object dùng DEK khác có thể vẫn an toàn theo giả định và ranh giới phù hợp. Nếu KEK có thể unwrap hàng triệu DEK bị lộ cùng ciphertext, phạm vi ảnh hưởng có thể rất lớn. Vì vậy phải có **least privilege, audit và khả năng rotation/revocation** ở KMS.

## 27. Không tin mỗi mã hóa: chống replay, thay đổi ngữ cảnh và nhầm khóa

### 27.1. Replay

Một encrypted request có tag hợp lệ có thể được gửi lại nguyên vẹn nếu attacker ghi được nó. Nếu server thực thi “cộng 1 lượt hoàn thành” mỗi lần nhận, hai lần giải mã thành công có thể gây **hai side effect**.

Giải pháp ứng dụng có thể gồm `request_id` duy nhất, transaction dedup, state machine và deadline.

### 27.2. Cross-tenant confusion

Một ciphertext điểm số của tenant A không được phép bị chuyển sang tenant B chỉ vì cả hai có thể dùng chung một khóa vật lý ở tầng storage. Thiết kế nên gắn `tenant_id`, `record_id`, `purpose` và `format_version` vào AAD/định danh và **kiểm tra quyền độc lập**.

### 27.3. Key/algorithm confusion

Một token hoặc blob tự khai `alg="none"` hoặc `key_id` tùy ý có thể tạo lỗ hổng nếu ứng dụng tin dữ liệu đó để chọn một chế độ xác minh yếu. Nên có allowlist thuật toán, key usage ràng buộc theo ngữ cảnh và parser có phiên bản.

### 27.4. Không báo lỗi giải mã theo cách lộ bí mật

Không log plaintext, raw keys hoặc toàn bộ dữ liệu nhạy cảm chỉ vì cần debug. Với giao thức do mình quản lý, cần nhất quán cách xử lý lỗi xác thực, tránh vô tình tạo “oracle” tiết lộ chi tiết bí mật qua mã lỗi, thời gian hoặc những khác biệt có thể bị khai thác.

### 27.5. Đúng khóa nhưng sai người nhận

Một file mã hóa bằng khóa phù hợp vẫn có thể được trao cho người **không có quyền xem** nếu API authorization sai. Hãy thực thi cả:

- **Authentication:** đây là ai?
- **Authorization:** người ấy được làm gì?
- **Cryptographic verification:** dữ liệu và khóa có phù hợp?
- **Audit/monitoring:** ai đã truy cập dữ liệu nào?

## 28. Mô hình an toàn nhiều lớp cho một bản ghi điểm số

Giả sử một record:

~~~json
{
  "student_id": 101,
  "lesson_id": 12,
  "score": 8.5,
  "graded_at": "2026-11-29T09:00:00Z"
}
~~~

Hãy phân tích:

| Chặng | Mục tiêu | Kiểm soát |
| --- | --- | --- |
| Browser → API | Chống nghe lén/sửa dữ liệu trên đường truyền | TLS + certificate validation |
| API request | Không cho người khác sửa điểm | Authentication + authorization + validation |
| API → DB | Bảo vệ kết nối và quyền DB | TLS nội bộ khi phù hợp, DB role, truy vấn có tham số |
| Dữ liệu trong DB | Giảm rủi ro lộ từ storage | Encryption at rest/field-level khi cần, access control |
| Queue event | Không phát tán điểm rộng hơn mức cần | Schema hạn chế payload, ACL, encryption, retention |
| Backup | Không lộ toàn bộ lịch sử điểm | Backup encryption + key management + restore test |
| Logs | Không leak plaintext/token/key | Redaction, access control và hạn lưu |
| Key management | Không cấp decrypt toàn bộ cho mọi service | KMS/HSM IAM, rotation, audit |

### 28.1. Không phải trường nào cũng nên được mã hóa cùng cách

`student_id` có thể được dùng để join/index; nếu mã hóa không có thiết kế truy vấn, DB có thể không tìm kiếm được theo ID thông thường. Một số trường cần mã hóa ở tầng ứng dụng với key scope khác, nhưng phải cân nhắc query, indexing, format, migration và nghiệp vụ.

**Không tự invent deterministic encryption** chỉ để giữ khả năng tìm kiếm: mã hóa xác định có thể lộ mẫu bằng nhau hoặc nhiều thuộc tính thống kê. Nếu yêu cầu search trên ciphertext, cần kỹ thuật được thiết kế và đánh giá riêng.

### 28.2. Mã hóa không đồng nghĩa ẩn metadata

Ngay cả khi body chứa score đã mã hóa, người quan sát có thể biết:

- Địa chỉ IP và thời điểm kết nối.
- Kích thước message.
- Số lượng request.
- Một số header/route theo điểm kết thúc TLS.
- Truy vấn DB liên quan hay định danh bản ghi nếu không được bảo vệ.

Threat model phải tính cả metadata nếu đó là thông tin nhạy cảm.

## 29. Cách chọn primitive theo yêu cầu

| Yêu cầu | Công cụ/mô hình thường phù hợp | Điều không tự được giải quyết |
| --- | --- | --- |
| Mã hóa file lớn | AEAD với khóa đối xứng ngẫu nhiên | Phân phối/lưu khóa, anti-replay |
| Bảo vệ message khi chưa chia sẻ secret | Hybrid public-key encryption/KEM theo giao thức | Xác thực public key, quyền truy cập |
| Hai phía tạo khóa phiên | Authenticated (EC)DHE + KDF | Xác thực và protocol phải đủ |
| Xác minh chữ ký một tài liệu | Digital signature + public-key trust | Không giữ bí mật nội dung |
| Bảo vệ kênh HTTP | HTTPS/TLS với validation | Không bảo vệ endpoint/authorization tự động |
| Lưu mật khẩu để kiểm tra đăng nhập | Argon2id/scrypt/PBKDF2 theo chính sách | MFA, rate limit, chống phishing |
| Bảo vệ dữ liệu ở DB/object storage | Encryption at rest hoặc field-level + KMS | DB query permission và lộ plaintext ở endpoint |
| Cho nhiều người đọc cùng object | DEK + nhiều bản wrapped DEK nếu phù hợp | Thu hồi dữ liệu họ đã lấy trước |
| Phát hiện sửa đổi ciphertext | AEAD tag/MAC | Replay nguyên thông điệp |
| Chứng minh message thuộc khóa ký | Digital signature + identity binding | Bên ký có được phép thao tác không |
| Ngăn cập nhật điểm trùng khi retry | Idempotency + transaction constraint | Không giải quyết chỉ bằng mã hóa |
| Chống rò key trên endpoint | Least privilege, HSM/KMS, isolation, audit | Không có biện pháp đơn lẻ tuyệt đối |

## 30. Ví dụ Python: AES-GCM mã hóa và phát hiện ciphertext bị sửa

Để tránh tự viết primitive, ví dụ sử dụng API `AESGCM` của thư viện **cryptography**. Cần cài thư viện phù hợp trong môi trường thực hành trước khi chạy; ví dụ chỉ mang tính giáo dục và chưa được thực thi tại đây.

~~~python
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

# DEMO: chỉ giữ key trong RAM của chương trình này.
# Không hard-code key vào source hoặc in ra log.
key = AESGCM.generate_key(bit_length=256)

aesgcm = AESGCM(key)

# Với AES-GCM thông dụng, nonce 12 byte được dùng trong ví dụ.
# Mỗi lần encrypt dưới cùng key phải dùng nonce khác.
nonce = os.urandom(12)

plaintext = "Điểm của học viên: 8.5".encode("utf-8")

# AAD được xác thực nhưng không bị mã hóa.
aad = b"tenant=school-A|record=grades|format=v1"

# API này trả ciphertext kèm authentication tag.
ciphertext_and_tag = aesgcm.encrypt(
    nonce,
    plaintext,
    aad,
)

recovered = aesgcm.decrypt(
    nonce,
    ciphertext_and_tag,
    aad,
)

assert recovered == plaintext

# Sửa một byte trong bản mã: authentication thất bại.
modified = bytearray(ciphertext_and_tag)
modified[0] ^= 1

try:
    aesgcm.decrypt(nonce, bytes(modified), aad)
except InvalidTag:
    print("Từ chối: ciphertext/tag/AAD không xác thực.")
else:
    raise AssertionError("Đã chấp nhận dữ liệu bị sửa")
~~~

### 30.1. Giải thích theo từng bước

1. `generate_key(bit_length=256)` sinh một khóa AES ngẫu nhiên bằng primitive phù hợp của thư viện.
2. `os.urandom(12)` tạo nonce 96 bit cho một lần mã hóa trong ví dụ.
3. `encode("utf-8")` chuyển văn bản Unicode thành byte; **encoding không phải mã hóa bảo mật**.
4. `aesgcm.encrypt` nhận nonce, plaintext và AAD.
5. `aesgcm.decrypt` nhận đúng nonce, ciphertext/tag và AAD.
6. Khi một byte ciphertext thay đổi, kiểm tra tag thất bại và API ném `InvalidTag`.
7. Ứng dụng từ chối kết quả, không cố sử dụng “plaintext chưa xác thực”.

### 30.2. Nếu thay đổi AAD thì sao?

~~~python
wrong_aad = b"tenant=school-B|record=grades|format=v1"

try:
    aesgcm.decrypt(nonce, ciphertext_and_tag, wrong_aad)
except InvalidTag:
    print("AAD không khớp ngữ cảnh")
~~~

Đây là cách chứng minh **AAD được xác thực**, mặc dù bản thân AAD vẫn có thể đọc được.

### 30.3. Nonce trong mã thử không tự phù hợp với mọi quy mô

`os.urandom(12)` hữu ích cho một ví dụ ngắn. Nếu hệ thống mã hóa **rất nhiều message dưới một khóa**, nhiều instance cùng mã hóa hoặc có yêu cầu nghiêm ngặt về tỷ lệ va chạm, cần chiến lược nonce được thư viện/protocol khuyến nghị, cơ chế phối hợp hoặc key rotation.

Không dùng `nonce = b"\x00"*12` cho mọi lần encrypt dưới cùng key. Không lấy nonce theo giá trị giờ hiện tại một cách tùy tiện. Không coi key, nonce và ciphertext là các biến có thể dùng lại ngẫu nhiên mà không có kế hoạch.

### 30.4. Muốn lưu ciphertext để đọc ngày mai cần gì?

Tệp/bản ghi phải có format được định nghĩa rõ, ví dụ:

~~~text
version
algorithm identifier từ allowlist của ứng dụng
key_id hoặc wrapped DEK
nonce
AAD có thể tái tạo đúng byte
ciphertext_and_tag
~~~

Cần bảo vệ sự gắn kết **key ID/tenant/record/version** và lưu khóa theo chính sách. Nếu mất key hoặc không thể khôi phục đúng AAD, dữ liệu có thể không giải mã được.

### 30.5. Bảo mật ứng dụng còn phải phân quyền

Ngay cả khi giải mã thành công và tag hợp lệ, không được tự trả điểm của học viên 101 cho học viên 102. Trước hoặc trong quy trình cấp quyền giải mã, phải có **authentication và authorization** phù hợp với request.

## 31. Ví dụ Python: X25519 + HKDF tạo shared key

Ví dụ mô phỏng **Alice và Bob trong cùng một process** chỉ để nhìn thấy hai phía tính được cùng kết quả, không thực sự trao đổi thông điệp qua mạng.

~~~python
import os

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import x25519
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


# Hai phía tạo cặp khóa X25519 riêng.
alice_private = x25519.X25519PrivateKey.generate()
alice_public = alice_private.public_key()

bob_private = x25519.X25519PrivateKey.generate()
bob_public = bob_private.public_key()

# Trên mạng thực, phải xác thực public key/key share của peer.
alice_shared = alice_private.exchange(bob_public)
bob_shared = bob_private.exchange(alice_public)

assert alice_shared == bob_shared

# Hai bên cần thống nhất salt và info trong một protocol.
salt = os.urandom(16)
info = b"learning-platform/x25519-demo/v1"


def derive_session_key(shared_secret: bytes) -> bytes:
    kdf = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        info=info,
    )
    return kdf.derive(shared_secret)


alice_key = derive_session_key(alice_shared)
bob_key = derive_session_key(bob_shared)

assert alice_key == bob_key
print("Hai phía dẫn xuất cùng một khóa 32 byte.")
~~~

### 31.1. Điều đoạn code thật sự chứng minh

- Hai cặp khóa X25519 độc lập tạo ra shared secret tương ứng.
- `alice_private.exchange(bob_public)` và `bob_private.exchange(alice_public)` cho cùng byte secret theo API.
- Cùng `salt` và `info` của HKDF tạo cùng output 32 byte.
- Khóa đầu ra có thể dùng làm vật liệu khóa của một lớp mã hóa khác, nếu giao thức hoàn chỉnh quy định đúng.

### 31.2. Điều code chưa chứng minh

- **Không có xác thực Alice/Bob.** Trong mạng thật, attacker có thể thay key share.
- **Không có chữ ký/certificate/identity binding** cho handshake.
- **Không có transcript binding hoàn chỉnh**, key confirmation hay downgrade protection.
- **Không có phân tách khóa client→server và server→client**.
- **Không có traffic nonce/rekey/sequence policy**.
- **Không có giao thức chống replay hoặc trạng thái session**.
- **Không có quản lý secrets khi process crash hay bị chiếm quyền**.

Vì vậy đây là **minh họa phép toán**, không phải hướng dẫn tự xây TLS mới. Với ứng dụng thực, ưu tiên **TLS được thư viện/platform duy trì** thay vì viết riêng một giao thức authenticated key exchange.

### 31.3. Không công bố private key, shared secret hay derived key

Trong ví dụ, câu `print` chỉ báo hai phía có cùng kết quả. Đừng in `alice_private`, `bob_private`, `alice_shared` hay `alice_key`, và không đưa chúng vào logs/traces hoặc analytics.

### 31.4. Public key không tự là chứng chỉ

Ngay cả nếu `bob_public` được truyền byte-for-byte nguyên vẹn trong một kết nối có thể bị thay đổi, Alice vẫn phải có cách biết **đó là public key của Bob**. Authentication là yêu cầu protocol, không thể chỉ nhìn `alice_key == bob_key` trong mô phỏng cùng process.

## 32. Ca tổng hợp: bảo vệ kết quả học tập qua web, DB và worker

Giả sử nền tảng học tập có ba chức năng:

1. Học viên nộp bài qua web.
2. Dịch vụ chấm bài lưu kết quả và trạng thái hoàn thành.
3. Người dùng có quyền xem báo cáo điểm qua API và dashboard.

### 32.1. Tài sản cần bảo vệ

- Thông tin đăng nhập và session tokens.
- Bài nộp và điểm số.
- Hồ sơ người học.
- Khóa mã hóa dữ liệu và khóa ký của dịch vụ.
- Nhật ký kiểm toán/biên bản thay đổi điểm.
- Bản sao lưu và tài liệu nhạy cảm.

### 32.2. Kiến trúc minh họa

~~~text
               [ Trình duyệt học viên ]
                         |
                        TLS
                         |
                   [ API Gateway ]
                         |
                 AuthN + AuthZ
                         |
                  [ Learning API ]
                    /          \
             TLS nội bộ      Event / job queue
                |                 |
             [ Database ]   [ Grading worker ]
                |                 |
           DB/storage         Key management
           encryption         & audit
                |
             [ Backup ]
                |
        Backup keys/restore policy
~~~

Sơ đồ không hứa mọi đường đều tự có TLS: **nhãn “TLS nội bộ” là quyết định cấu hình cần triển khai**, còn kết nối tới queue/worker/KMS cũng phải được đánh giá theo threat model.

### 32.3. Khi học viên nộp bài

1. Browser xác minh certificate/hostname của API HTTPS và hoàn tất TLS phù hợp.
2. Request được mã hóa trên chặng đến TLS endpoint.
3. API xác thực học viên, phân quyền đúng bài nộp và kiểm tra dữ liệu.
4. API lưu dữ liệu qua DB connection có quyền tối thiểu và transaction hợp lệ.
5. Nếu cần mã hóa field-level, ứng dụng tạo DEK/nonce theo policy, AEAD-encrypt trường nhạy cảm, bảo vệ DEK bằng KMS.
6. API ghi log **request ID, trạng thái, thời gian**, không ghi password, token, private key hoặc plaintext nhạy cảm không cần thiết.
7. Chỉ báo thành công tại mốc commit/accepted được hợp đồng định nghĩa.

### 32.4. Khi worker chấm bài

Worker cần quyền **đọc đúng bài nộp được giao và ghi đúng bản ghi điểm**, không cần private key của toàn tổ chức hoặc quyền giải mã mọi dữ liệu không liên quan.

- Kiểm tra identity của worker/service.
- Sử dụng IAM/DB role giới hạn.
- Chỉ unwrap DEK khi cần và trong phạm vi được phép.
- Đặt deadline để không giữ secret lâu không cần thiết.
- Ghi audit khi điểm bị đổi hoặc có yêu cầu giải mã nhạy cảm.

### 32.5. Khi giáo viên xem báo cáo

TLS giúp người ngoài khó đọc dữ liệu trên đường mạng, nhưng **authorization** quyết định giáo viên có được xem điểm của lớp nào. DB encryption có thể giảm rủi ro từ storage, nhưng không tự chặn API trả sai dữ liệu do lỗi kiểm tra quyền.

### 32.6. Khi phải thay khóa

Nếu khóa KEK cũ cần ngừng dùng:

- Xác định khóa nào đang bảo vệ những DEK nào.
- Tạo/phân quyền KEK mới theo quy trình.
- Rewrap DEK hoặc re-encrypt dữ liệu theo đánh giá rủi ro.
- Cập nhật metadata phiên bản và kiểm thử giải mã.
- Giữ khóa cũ trong phạm vi cần thiết cho các object chưa chuyển đổi, nếu chính sách cho phép.
- Loại bỏ quyền dùng khóa cũ ở mốc thích hợp, ghi nhận audit.

Đổi khóa phải tính tới **backup, replicas, lịch sử và các job đang chạy**, không chỉ bảng chính.

### 32.7. Khi dữ liệu hoặc khóa bị lộ

Hai tình huống khác nhau:

- **Chỉ lộ ciphertext/backup nhưng không lộ khóa:** rủi ro phụ thuộc thuật toán, nonce, key policy và metadata; cần điều tra, không mặc định “an toàn tuyệt đối”.
- **Lộ khóa và ciphertext liên quan:** phải coi bí mật của dữ liệu nằm trong phạm vi khóa bị ảnh hưởng có nguy cơ mất; chỉ rotate cho dữ liệu mới không xóa được bản sao plaintext đã bị đọc trước đó.

Một kế hoạch incident response phải có phạm vi ảnh hưởng, cô lập quyền, rotation/re-encryption phù hợp, điều tra audit và các nghĩa vụ thông báo theo chính sách/pháp lý áp dụng.

## 33. Thử nghiệm lỗi: điều gì phải bị từ chối?

Một ứng dụng dùng mật mã không chỉ cần test “mã hóa rồi giải mã trả đúng chuỗi”, mà cần cả các **negative tests**.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Đúng khóa, đúng nonce, đúng AAD, ciphertext/tag không sửa | Giải mã thành công |
| Sai khóa | Từ chối xác thực/giải mã |
| Sửa một byte ciphertext | Từ chối xác thực |
| Sửa hoặc cắt tag | Từ chối xác thực |
| Thay AAD từ tenant A sang B | Từ chối xác thực |
| Thiếu nonce hoặc metadata cần thiết | Không tự đoán giá trị để giải mã |
| Dùng key ID không nằm trong allowlist | Từ chối hoặc xử lý theo protocol chặt |
| Certificate sai hostname | Không chấp nhận peer đó làm hostname mong muốn |
| Certificate không có trust chain hợp lệ | Không chấp nhận theo policy |
| Tài liệu chữ ký hợp lệ nhưng bị thay message | Xác minh chữ ký thất bại |
| Chữ ký hợp lệ nhưng người ký không có quyền chấm điểm | Từ chối ở tầng authorization |
| Encrypted request hợp lệ bị gửi lại | Không lặp side effect nếu nghiệp vụ yêu cầu one-time |
| Mất khóa DEK | Báo lỗi không thể giải mã, dùng recovery policy nếu có |
| KMS không khả dụng | Không tự bỏ qua mã hóa và ghi plaintext không được phép |
| Đồng thời nhiều writer phát nonce | Không sinh trùng cặp key–nonce theo thiết kế |
| Ciphertext cũ định dạng v1 | Giải mã theo migration policy hoặc từ chối rõ, không silent downgrade |

### 33.1. Không kiểm thử bảo mật bằng việc tắt kiểm tra

Nếu test chứng chỉ lỗi, không sửa bằng `verify=False` rồi coi chương trình đạt yêu cầu. Nếu AEAD tag sai, không bỏ kiểm tra tag. Test phải bảo đảm **sai input bị từ chối**, không chỉ “happy path chạy nhanh”.

### 33.2. Unit tests và integration tests trả lời câu hỏi khác nhau

- **Unit test:** kiểm tra encrypt/decrypt, serialization, AAD, key versions và lỗi dữ liệu bị sửa.
- **Integration test:** kiểm tra KMS quyền truy cập, TLS configuration, certificate lifecycle, DB permissions và backup/restore.
- **Operational test:** thực hành key rotation, certificate expiry, KMS outage, incident procedures và audit.
- **Review:** dùng chuẩn/thư viện được duy trì, kiểm tra dependency versions, policy và code paths không lộ secret.

### 33.3. Thử nghiệm không bảo đảm thuật toán tự triển khai an toàn

Một bộ test vài trăm trường hợp không chứng minh một cipher tự viết chống được cryptanalysis, side-channel hay chosen-ciphertext attacks. Do đó **dùng primitive được thiết kế, chuẩn hóa và triển khai đã được đánh giá** thay vì phát minh một phép toán riêng.

## 34. Crypto agility và sự thay đổi của môi trường an toàn

**Crypto agility** là khả năng nâng cấp thuật toán, định dạng và khóa **có kiểm soát** khi chuẩn, thư viện, khả năng tấn công hoặc chính sách thay đổi.

### 34.1. Vì sao cần versioning?

Dữ liệu mã hóa có thể sống lâu hơn một bản phần mềm. Nếu ứng dụng không lưu đủ metadata để phân biệt format/key version, việc nâng cấp có thể làm hàng triệu bản ghi không đọc được.

Một định dạng nên cân nhắc:

~~~text
magic / format version
algorithm suite (theo allowlist)
key identifier
nonce / IV
AAD context
ciphertext + tag
wrapped DEK / KEM ciphertext khi dùng hybrid
~~~

Các trường/byte cần được serialize và xác thực theo protocol rõ ràng. Không để attacker tự lựa chọn suite yếu chỉ bằng việc sửa một header.

### 34.2. Migration cần bảo đảm tương thích

Một quy trình có thể:

1. Xác định algorithm/key policy cũ và mới.
2. Định nghĩa format có version.
3. Cho hệ thống đọc bản mã cũ trong phạm vi kiểm soát.
4. Ghi bản mã mới bằng cơ chế mới.
5. Chuyển đổi/re-encrypt hoặc rewrap theo kế hoạch.
6. Đo tiến độ, kiểm tra lỗi, test backup/restore.
7. Rút quyền/chặn định dạng cũ khi đã hết nhu cầu.

Không nên để cả hệ thống “thử mọi thuật toán đến khi giải mã được” vì dễ tạo downgrade/confusion và khó kiểm soát chi phí.

### 34.3. Mật mã hậu lượng tử ở mức nhập môn

Một số thuật toán bất đối xứng phổ biến dựa trên bài toán như phân tích số nguyên lớn hoặc logarit rời rạc có thể bị ảnh hưởng bởi **máy tính lượng tử đủ mạnh** nếu tương lai loại thiết bị đó khả dụng. Những họ **post-quantum KEM/signatures**, ví dụ dựa trên lattice, được thiết kế nhằm đáp ứng mô hình tấn công khác.

Điều này **không** có nghĩa lập tức thay AES-GCM hoặc tự kết hợp thuật toán cổ điển và hậu lượng tử bằng phép nối byte tùy tiện. Migration cần protocol/suite được phân tích, chuẩn và thư viện được hỗ trợ, đồng thời xét kích thước key/message, độ trễ, tương thích và khả năng triển khai.

### 34.4. Harvest now, decrypt later

Nếu đối thủ ghi lại ciphertext nhạy cảm hôm nay và có thể phá cơ chế thỏa thuận khóa cổ điển trong tương lai, bí mật cần giữ rất lâu có thể bị đe dọa dù hôm nay chưa giải mã được.

Vì thế thời hạn bí mật của dữ liệu (vài phút, vài năm hay nhiều thập kỷ) là đầu vào quan trọng khi lập **lộ trình thuật toán và giao thức**, bên cạnh tình trạng kỹ thuật/chuẩn hiện hành.

### 34.5. Không đánh đồng khả năng thay với khả năng an toàn

Crypto agility chỉ hữu ích khi có **quy trình chấp nhận thuật toán, kiểm chứng compatibility và rollback có kiểm soát**. Một API cho caller tự chọn bất kỳ thuật toán nào có thể tăng bề mặt tấn công thay vì tăng khả năng nâng cấp.

## 35. Phương pháp thiết kế hệ thống sử dụng mật mã

Có thể suy luận một yêu cầu theo bảy bước:

### Bước 1 — Nêu dữ liệu và thời hạn bảo vệ

Dữ liệu nào cần bí mật? Điểm học viên, số điện thoại, token hay password? Cần bảo vệ trong vài phút hay trong nhiều năm? Dữ liệu có phải được tìm kiếm, tổng hợp hoặc chia sẻ với nhiều bên không?

### Bước 2 — Nêu đối thủ và ranh giới

Đối thủ có thể nghe lén mạng, đọc backup, sửa ciphertext, giả endpoint hay chiếm quyền API? Những giả định này dẫn tới yêu cầu khác nhau.

### Bước 3 — Chọn mục tiêu cụ thể

Cần confidentiality, integrity, sender authentication, peer authentication, anti-replay, audit, availability hay quyền truy cập? Đừng dùng một từ “encrypt” để thay cho tất cả.

### Bước 4 — Chọn primitive/protocol được duy trì

Ví dụ:

- Kênh HTTPS: TLS cấu hình theo thư viện/platform.
- Dữ liệu ứng dụng: AEAD được hỗ trợ, nonce policy rõ.
- Hai bên chưa có shared secret: authenticated key exchange/hybrid theo chuẩn.
- Mật khẩu: password hashing có salt.
- Ký tài liệu: digital signature và identity binding.

### Bước 5 — Xác định ai giữ và sử dụng khóa

Một bên hay nhiều bên? Server, client, HSM hay KMS? Có tách key usage và key IDs không? Khi một worker bị chiếm, có thể giải mã toàn bộ DB hay chỉ một phạm vi nhỏ?

### Bước 6 — Thiết kế thất bại và khôi phục

Nếu tag sai, key mất, KMS không có sẵn, chứng chỉ hết hạn, nonce counter reset, replay hoặc key rotation giữa chừng: hệ thống phải từ chối, đợi, phục hồi hay thông báo gì? Không được fallback về plaintext trái hợp đồng.

### Bước 7 — Test, audit và quản lý tiến hóa

Kiểm tra cả happy path và negative path, giám sát use of keys/rotations, không log secrets, lập kế hoạch nâng cấp định dạng/protocol và tập huấn xử lý sự cố.

**Điểm kết luận:** chọn thuật toán chỉ là một phần; thiết kế an toàn đến từ **đúng mục tiêu, đúng primitive, đúng giao thức, đúng phân phối/khả dụng của khóa và đúng hành vi khi lỗi**.

## 36. Bài tập thực hành có đáp án và lời giải

Các bài dưới đây dùng giả định được cho trong đề. Khi tính toán với DH số nhỏ, hãy nhớ đây chỉ là **mô hình toán học để học**, không có mức an toàn đủ cho ứng dụng thực.

### Bài 1. Plaintext, ciphertext và encoding

**Đề:** Một chuỗi `"score=8.5"` được chuyển thành Base64. Nó đã được mã hóa bảo mật chưa?

**Lời giải:** **Chưa.** Base64 là encoding có thể đảo ngược công khai, không có secret key. Người nhận có thể decode mà không cần bí mật; phải dùng một cơ chế encryption phù hợp nếu cần confidentiality.

### Bài 2. Bí mật và toàn vẹn

**Đề:** Hai phía mã hóa nội dung nhưng không kiểm tra integrity. Có thể tuyên bố attacker không sửa nội dung được không?

**Lời giải:** Không. Nhiều chế độ mã hóa chỉ bảo vệ confidentiality có tính **malleability** hoặc cho phép attacker gây lỗi plaintext. Nên dùng AEAD hoặc một thiết kế encryption + authentication chuẩn.

### Bài 3. Authentication khác authorization

**Đề:** Server xác minh đúng tài khoản học viên A và kết nối HTTPS hợp lệ. Có tự cho phép A xem điểm của B không?

**Lời giải:** Không. Authentication xác định danh tính; **authorization** kiểm tra A có quyền xem dữ liệu B hay không. TLS không tự thực thi chính sách truy cập hồ sơ.

### Bài 4. Cùng một khóa đối xứng

**Đề:** Trong mô hình đối xứng cơ bản, ai cần biết khóa `K` để giải mã ciphertext?

**Lời giải:** Bên nhận phải sở hữu `K` hoặc khóa giải mã được dẫn xuất theo protocol. Nếu chỉ biết ciphertext mà không có bí mật phù hợp, không thể giải mã dễ dàng theo giả định an toàn.

### Bài 5. Phân phối khóa đối xứng

**Đề:** Alice và Bob chưa có kênh bảo mật, Alice gửi khóa AES bằng tin nhắn plaintext trước rồi mới mã hóa. Vấn đề là gì?

**Lời giải:** Người nghe lén được tin nhắn plaintext có thể lấy **khóa AES**, nên có thể giải mã các thông điệp sau. Cần kênh phân phối khóa an toàn hoặc authenticated key agreement/hybrid encryption phù hợp.

### Bài 6. Khóa ngắn và entropy

**Đề:** Hai khóa đều được biểu diễn thành chuỗi dài 32 byte. Khóa A gồm 32 byte ngẫu nhiên đều; khóa B gồm 32 byte `'A'`. Có sức chống đoán tương đương không?

**Lời giải:** Không. Khóa B rất dễ đoán; **độ dài biểu diễn không tự là entropy**. Khóa dùng cho mã hóa cần sinh bằng nguồn ngẫu nhiên mật mã.

### Bài 7. Số khả năng của khóa

**Đề:** Một khóa `n` bit được lấy đều có bao nhiêu khả năng? Thêm một bit làm thay đổi thế nào?

**Lời giải:**

\[
|\mathcal{K}|=2^n,\qquad 2^{n+1}=2\cdot2^n.
\]

Thêm một bit làm **gấp đôi không gian khóa** trong mô hình lý tưởng. Điều này chưa bao gồm lỗi triển khai, rò khóa hoặc tấn công lên thuật toán.

### Bài 8. AES là block cipher hay một mode?

**Đề:** AES nguyên thủy xử lý khối bao nhiêu bit? “Dùng AES-256” đã đủ nói ứng dụng có integrity chưa?

**Lời giải:** AES là **block cipher với block size 128 bit**, dù khóa có thể dài 128/192/256 bit. “AES-256” chỉ nêu kích thước khóa; cần chọn mode/authentication đúng, ví dụ AES-GCM, mới có integrity theo hợp đồng AEAD.

### Bài 9. ECB

**Đề:** Mã hóa hai plaintext block giống hệt bằng AES-ECB cùng khóa có cho hai ciphertext block giống nhau không? Vì sao nguy hiểm?

**Lời giải:** **Có.** ECB làm lộ mẫu lặp, có thể tiết lộ cấu trúc dữ liệu. Không chọn ECB cho dữ liệu ứng dụng thông thường.

### Bài 10. AEAD

**Đề:** AEAD thêm bảo đảm nào quan trọng so với một cơ chế mã hóa không xác thực?

**Lời giải:** AEAD kết hợp **confidentiality và integrity/authentication của ciphertext cùng AAD** theo primitive. Người nhận không nên sử dụng plaintext nếu xác thực thất bại.

### Bài 11. Authentication tag bị sửa

**Đề:** Attacker đổi một byte tag của AES-GCM. Ứng dụng nên làm gì?

**Lời giải:** **Từ chối giải mã/xác thực**, không bỏ qua tag và không dùng plaintext chưa được xác minh. Một API AEAD đúng thường báo lỗi như `InvalidTag`.

### Bài 12. AAD

**Đề:** Header `tenant_id=school-A` được đưa vào AAD. Nó có bị mã hóa để giữ bí mật không?

**Lời giải:** **Không.** AAD được **xác thực nhưng không mã hóa**. Nếu cần giấu `tenant_id`, phải đưa nó vào nội dung mã hóa hoặc có thiết kế bảo vệ metadata riêng.

### Bài 13. AAD thay đổi

**Đề:** Cùng ciphertext/key/nonce/tag, nhưng người nhận dùng `tenant_id=school-B` làm AAD thay vì school-A. Kết quả mong đợi?

**Lời giải:** AEAD xác thực **không khớp**, nên giải mã phải thất bại. Đây là lý do AAD có thể giúp ràng buộc ciphertext với đúng tenant/ngữ cảnh.

### Bài 14. Nonce cố định

**Đề:** Một dịch vụ dùng AES-GCM và luôn đặt nonce bằng 12 byte zero cho mọi thông điệp cùng khóa. Có an toàn không?

**Lời giải:** **Không.** Việc lặp cùng cặp key–nonce trong GCM có hậu quả nghiêm trọng. Cần quản lý nonce không lặp theo khóa; không dùng giá trị cố định cho mọi lần.

### Bài 15. Nonce đa instance

**Đề:** Hai worker dùng cùng khóa và mỗi worker đặt counter nonce bắt đầu từ 0. Rủi ro gì?

**Lời giải:** Hai worker có thể dùng cùng nonce với cùng key. Cần chia vùng nonce, điều phối counter, tách khóa hoặc chiến lược chống va chạm phù hợp với protocol.

### Bài 16. Random nonce dùng vô hạn?

**Đề:** Tạo nonce 96 bit ngẫu nhiên bằng CSPRNG có đồng nghĩa có thể mã hóa vô hạn message dưới cùng khóa AES-GCM không?

**Lời giải:** **Không.** Xác suất va chạm và các giới hạn bảo mật tăng theo số lượng message; cần theo giới hạn thư viện/giao thức và key rotation.

### Bài 17. Public key có được công bố?

**Đề:** Bob đưa public key của mình lên trang web. Có làm lộ private key theo định nghĩa một hệ bất đối xứng an toàn không?

**Lời giải:** Việc công bố **public key** là mục tiêu thiết kế. Private key không được suy ra dễ dàng dưới giả định thuật toán/tham số an toàn. Nhưng trang phân phối key phải **được xác thực** để người nhận không lấy nhầm key của attacker.

### Bài 18. Ký có giữ bí mật?

**Đề:** Alice ký tài liệu bằng Ed25519 rồi gửi plaintext kèm chữ ký. Người ngoài có đọc được tài liệu không?

**Lời giải:** **Có**, vì chữ ký không mã hóa nội dung. Muốn giữ bí mật cần mã hóa qua một cơ chế khác.

### Bài 19. Chữ ký hợp lệ có chứng minh quyền?

**Đề:** Server kiểm tra chữ ký của một request thành công, nhưng public key thuộc một giáo viên không có quyền đổi điểm của lớp ấy. Có nên cập nhật điểm không?

**Lời giải:** **Không.** Chữ ký chứng minh liên hệ với khóa và tính toàn vẹn trong mô hình; **authorization** quyết định quyền thay đổi đối tượng.

### Bài 20. RSA-OAEP và RSA-PSS

**Đề:** Hai cơ chế này dùng cho cùng một việc không?

**Lời giải:** Không. **RSA-OAEP** là cơ chế mã hóa khóa công khai; **RSA-PSS** là cơ chế chữ ký số. Không được nhầm “ký là mã hóa bằng private key” với API mã hóa thực tế.

### Bài 21. Vì sao mã hóa lai?

**Đề:** Một tệp có kích thước 1 GiB cần mã hóa cho Bob. Vì sao không chỉ dùng public-key encryption để mã hóa nguyên tệp?

**Lời giải:** Public-key encryption thường có giới hạn kích thước input và chi phí cao hơn. **Hybrid encryption** dùng khóa đối xứng ngẫu nhiên mã hóa tệp bằng AEAD, rồi bảo vệ/đưa khóa dữ liệu tới Bob bằng một cơ chế public-key phù hợp.

### Bài 22. DEK và KEK

**Đề:** Trong envelope encryption, khóa nào mã hóa payload và khóa nào bảo vệ khóa payload?

**Lời giải:** **DEK** mã hóa dữ liệu; **KEK** wrap/encrypt DEK. KMS/HSM có thể quản lý KEK và quyền unwrap.

### Bài 23. Rotation và rewrap

**Đề:** KEK bị thay mới nhưng DEK cũ không đổi, ứng dụng chỉ rewrap DEK. Dữ liệu có được mã hóa bằng DEK mới chưa?

**Lời giải:** **Chưa.** Rewrap chỉ thay lớp bảo vệ DEK; dữ liệu còn dùng DEK cũ. Nếu DEK đã lộ, rewrap không khắc phục việc dữ liệu mã hóa dưới DEK ấy đã bị đe dọa.

### Bài 24. Diffie–Hellman toy

**Đề:** Với `p=23`, `g=5`, Alice chọn `a=6` và Bob chọn `b=15`. Tính hai public value và shared secret theo ví dụ.

**Lời giải:**

\[
A=5^6\bmod23=8,\quad B=5^{15}\bmod23=19.
\]

\[
S_A=19^6\bmod23=2,\quad S_B=8^{15}\bmod23=2.
\]

Hai phía có cùng secret số **2**. Các tham số quá nhỏ, **không an toàn cho ứng dụng thật**.

### Bài 25. DH không xác thực

**Đề:** Alice và Bob tính được shared secret qua DH, nhưng public value đến qua kênh attacker sửa được. Có chắc họ đang chia sẻ secret với đúng nhau không?

**Lời giải:** **Không.** Man-in-the-middle có thể thay key share và tạo hai secret riêng với mỗi phía. Cần authenticated key exchange và kiểm tra identity/transcript.

### Bài 26. X25519 là mã hóa file?

**Đề:** Có nên gọi `X25519PrivateKey.exchange` để “giải mã AES ciphertext” trực tiếp không?

**Lời giải:** Không. X25519 làm **key agreement**, trả shared secret; thường dùng KDF để dẫn xuất AEAD key, rồi dùng AES-GCM/ChaCha20-Poly1305 theo protocol mã hóa dữ liệu.

### Bài 27. HKDF có tạo entropy từ password yếu không?

**Đề:** Người dùng đặt mật khẩu `"123456"`. Đưa qua HKDF lấy 32 byte có tự thành secret 256-bit khó đoán không?

**Lời giải:** **Không.** Output dài không nâng entropy đầu vào yếu. Với mật khẩu cần password hashing/KDF được thiết kế cho mật khẩu như Argon2id/scrypt theo policy, cùng salt.

### Bài 28. Key separation

**Đề:** Vì sao một phiên thường cần khóa client→server riêng với server→client?

**Lời giải:** Giúp phân tách mục đích/hướng, tránh trùng không gian nonce/cấu trúc message giữa hai chiều theo protocol và giảm tương tác không mong muốn. Key schedule tiêu chuẩn đảm nhiệm việc này.

### Bài 29. Chứng chỉ sai hostname

**Đề:** Client gọi `https://grades.example.edu` nhưng certificate chỉ hợp lệ cho `other.example.edu`. Có nên bỏ hostname validation để tiếp tục không?

**Lời giải:** **Không.** Phải từ chối identity không phù hợp và sửa cấu hình/chứng chỉ. Bỏ validation có thể cho attacker mạo danh endpoint.

### Bài 30. Root CA và chuỗi tin cậy

**Đề:** Chứng chỉ có chữ ký của một key bất kỳ đã đủ để client tin server không?

**Lời giải:** **Không.** Cần xác minh chuỗi tới trust anchor được tin, hostname, hiệu lực và các policy/extension liên quan. Một attacker có thể tự ký certificate dưới khóa của họ.

### Bài 31. TLS dùng AES ở đâu?

**Đề:** Sau handshake TLS hiện đại, dữ liệu HTTP thường được bảo vệ chủ yếu bằng asymmetric encryption hay symmetric AEAD?

**Lời giải:** **Symmetric AEAD** với traffic keys đã dẫn xuất. Mật mã bất đối xứng/key agreement và certificate hỗ trợ thiết lập/xác thực phiên, không mã hóa từng byte HTTP bằng RSA.

### Bài 32. TLS có xác thực người dùng mặc định?

**Đề:** Browser truy cập website bằng HTTPS hợp lệ. Server có tự biết đó là học viên ST001 không?

**Lời giải:** **Không.** HTTPS phổ biến xác thực server cho browser; user authentication/session và authorization cần tầng riêng. mTLS có thể xác thực client certificate nhưng vẫn cần ánh xạ quyền nghiệp vụ.

### Bài 33. Forward secrecy

**Đề:** Server sử dụng một giao thức authenticated ephemeral (EC)DHE với bí mật phiên cũ đã được xóa đúng cách. Private signing key dài hạn bị lộ sau nhiều năm có tự giải mã traffic phiên cũ đã ghi lại không?

**Lời giải:** Theo các giả định forward secrecy phù hợp, **không tự giải mã được** chỉ từ private signing key dài hạn. Nhưng nếu session key/ephemeral secret bị lộ hoặc endpoint bị chiếm ngay trong phiên thì thuộc tính này không còn bảo vệ tương ứng.

### Bài 34. Replay của ciphertext hợp lệ

**Đề:** Một request AES-GCM có tag hợp lệ bị gửi lại nguyên vẹn hai lần. AEAD có tự ngăn việc server ghi hai lần không?

**Lời giải:** **Không.** AEAD chỉ xác thực nội dung và AAD, không tự nhớ lần sử dụng. Cần replay protection hoặc idempotency/transaction theo ID.

### Bài 35. Password storage

**Đề:** Một API chỉ cần kiểm tra password khi đăng nhập. Nên lưu plaintext, AES-encrypted password hay password hash có salt và chi phí phù hợp?

**Lời giải:** Thường dùng **password hashing** chuyên dụng như Argon2id/scrypt theo policy; không cần giải mã lại mật khẩu. Cần thêm rate limit, MFA và biện pháp khác theo threat model.

### Bài 36. Encryption at rest

**Đề:** DB bật full-disk encryption nhưng một tài khoản SQL có `SELECT` lên bảng điểm. Tài khoản đó có thể thấy dữ liệu do DB giải mã khi phục vụ truy vấn không?

**Lời giải:** **Có thể**, tùy triển khai; disk encryption bảo vệ một lớp lưu trữ, không tự giới hạn tài khoản DB được cấp quyền đọc. Cần DB access controls/field-level protection nếu threat model yêu cầu.

### Bài 37. Mất khóa dữ liệu

**Đề:** Một object mã hóa an toàn bằng AEAD nhưng toàn bộ bản sao DEK bị mất. Có thể khôi phục plaintext chỉ bằng tag và nonce không?

**Lời giải:** Thông thường **không** theo giả định mật mã mạnh. Cần quy trình backup/recovery keys phù hợp; tag và nonce không thay secret key.

### Bài 38. KMS outage

**Đề:** KMS tạm không phục vụ unwrap. Ứng dụng có nên tự động lưu plaintext mới vào DB mà không báo gì để giữ availability không?

**Lời giải:** **Không**, nếu hợp đồng yêu cầu mã hóa. Nên từ chối/chờ/queue có kiểm soát, hoặc dùng policy fallback **đã được phân tích và phê duyệt**; không âm thầm bỏ qua bảo mật.

### Bài 39. Metadata và AAD

**Đề:** Một record mã hóa của school-A bị chuyển sang school-B; cùng khóa vật lý được dùng cho cả hai. Biện pháp nào có thể phát hiện đổi ngữ cảnh?

**Lời giải:** Bind `tenant_id` và thông tin đối tượng/purpose/version bằng **AAD** hoặc thiết kế key separation phù hợp, xác thực chúng khi giải mã; vẫn phải kiểm tra quyền ứng dụng độc lập.

### Bài 40. Mật mã hậu lượng tử

**Đề:** Một dữ liệu cần giữ bí mật 20 năm. Có nên bỏ qua hoàn toàn khả năng thay đổi thuật toán/key agreement trong thời gian ấy chỉ vì TLS hiện tại đang hoạt động không?

**Lời giải:** **Không.** Cần đánh giá threat model “harvest now, decrypt later”, thời hạn bảo mật, khả năng hỗ trợ những KEM/protocol thế hệ mới và kế hoạch **crypto agility** có kiểm thử. Không tự ghép primitive chưa được phân tích hoặc tuyên bố thuật toán mới tuyệt đối an toàn.

## 37. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Base64 là mã hóa bảo mật.” | Base64 chỉ là encoding không dùng khóa. |
| “Dữ liệu đã mã hóa thì không thể bị sửa.” | Encryption không xác thực có thể bị thao túng; dùng AEAD/tag phù hợp. |
| “AES-256 tự động cho cả chống replay.” | Mã hóa không tự lưu lịch sử request; replay cần cơ chế riêng. |
| “Khóa càng dài thì mọi lỗi bảo mật biến mất.” | Entropy, nonce, triển khai, quyền truy cập và rò khóa vẫn quan trọng. |
| “Một khóa có 32 byte toàn số 0 mạnh như khóa ngẫu nhiên 32 byte.” | Độ dài không đồng nghĩa entropy. |
| “AES là thuật toán mã hóa file hoàn chỉnh mà không cần mode.” | AES là block cipher; cần mode/AEAD và format. |
| “ECB chỉ là một mode khác tương đương GCM.” | ECB làm lộ mẫu và không xác thực. |
| “CTR/CBC có sẵn toàn vẹn dữ liệu.” | Chúng không tự cho integrity; cần thiết kế authentication đúng. |
| “Tag sai thì cứ dùng plaintext giải mã được.” | Phải từ chối toàn bộ kết quả chưa xác thực. |
| “AAD bị mã hóa nên có thể lưu tên học viên bí mật trong đó.” | AAD được xác thực **nhưng không mã hóa**. |
| “Nonce phải bí mật như key.” | Nonce thường công khai nhưng phải thỏa quy tắc không lặp/đặc tính của thuật toán. |
| “Dùng cùng key–nonce GCM nhiều lần cho dễ debug vẫn an toàn.” | Nonce reuse dưới một khóa GCM có thể gây phá vỡ nghiêm trọng. |
| “Nonce ngẫu nhiên có thể được sinh vô hạn dưới cùng key.” | Va chạm và giới hạn số message phải được quản lý. |
| “Mỗi worker có counter riêng từ 0 là duy nhất toàn cụm.” | Có thể trùng nonce khi dùng chung key; cần phối hợp. |
| “Public key phải giữ bí mật.” | Public key được thiết kế để công bố; điều quan trọng là **xác thực nó thuộc ai**. |
| “Private key có thể gửi kèm để bên kia kiểm chứng nhanh.” | Private key không được công bố; chỉ public key được chia sẻ theo protocol. |
| “Có public key của ai cũng đủ biết họ là ai.” | Cần identity binding/trust. |
| “Mã hóa bằng private key là chữ ký số hiện đại.” | Chữ ký có primitive và encoding riêng; không đồng nhất với raw RSA encryption. |
| “Chữ ký số tự giữ bí mật nội dung.” | Chữ ký bảo vệ tính toàn vẹn/liên hệ với khóa ký, không giấu message. |
| “Chữ ký hợp lệ chứng minh một người có quyền với mọi đối tượng.” | Phải xác minh danh tính và authorization. |
| “Ed25519 có thể dùng thay X25519 cho API exchange.” | Ed25519 là signature scheme; X25519 là key agreement. |
| “X25519 trả về ciphertext của file.” | X25519 trả shared secret; cần KDF và AEAD cho dữ liệu. |
| “DH công khai p,g,A,B nghĩa secret cũng phải công khai.” | Với tham số đúng, tính shared secret từ public values được giả định khó. |
| “DH thuần chống man-in-the-middle.” | Không; cần authenticated key exchange. |
| “Ví dụ DH p=23 có thể dùng trong production.” | Các số quá nhỏ, chỉ dùng minh họa toán học. |
| “KDF tạo ra entropy từ một mật khẩu dễ đoán.” | KDF không biến một đầu vào entropy yếu thành bí mật khó đoán theo phép màu. |
| “HKDF và Argon2id dùng thay nhau để lưu password.” | HKDF dẫn xuất từ keying material thích hợp; password hashing cần chi phí chống đoán. |
| “Mã hóa lai nghĩa dùng RSA mã hóa toàn bộ file.” | Dùng AEAD cho file, public-key scheme/KEM để bảo vệ hoặc thiết lập DEK. |
| “RSA-OAEP và RSA-PSS cùng là ký.” | OAEP mã hóa, PSS ký. |
| “HTTPS chỉ là AES nên không cần chứng chỉ.” | TLS phối hợp handshake, xác thực, key schedule và AEAD. |
| “Trang web có HTTPS nghĩa người dùng đã đăng nhập.” | TLS thông thường xác thực server; user auth riêng. |
| “Chứng chỉ có chữ ký bất kỳ là đủ tin cậy.” | Cần trust chain, hostname, thời hạn và policy. |
| “Tắt verify certificate vẫn mã hóa nên không sao.” | Không còn xác thực server đúng, có thể bị MITM. |
| “TLS đến gateway nghĩa mọi đường nội bộ cũng được mã hóa.” | Cần kiểm tra cấu hình TLS termination và kết nối nội bộ. |
| “Forward secrecy chống được endpoint compromise ngay trong phiên.” | Nó có giả định về bí mật phiên và thời điểm lộ khóa, không bảo vệ mọi trường hợp. |
| “Mã hóa ở ổ đĩa chặn cả tài khoản DB được phép SELECT.” | DB có thể giải mã dữ liệu để trả cho tài khoản có quyền. |
| “Mã hóa ở server là E2EE.” | Nếu server có khóa giải mã toàn bộ nội dung, server vẫn là endpoint có quyền. |
| “Lưu password bằng AES là cách chuẩn cho xác minh đăng nhập.” | Thường nên dùng password hashing có salt và chi phí phù hợp. |
| “Mất key vẫn khôi phục từ nonce và tag được.” | Không; cần backup/recovery keys theo policy. |
| “Key rotation làm mọi bản ghi cũ tự đổi.” | Phải rewrap/re-encrypt hoặc duy trì khả năng đọc khóa cũ. |
| “Rewrap KEK chữa được DEK đã bị lộ.” | DEK cũ vẫn có thể giải mã dữ liệu liên quan; cần đánh giá re-encryption. |
| “KMS không hoạt động thì lưu plaintext tạm thời là vô hại.” | Có thể vi phạm hợp đồng bảo mật; cần fail-closed hoặc policy được chấp nhận. |
| “AEAD hợp lệ nghĩa request chỉ được xử lý một lần.” | Replay nguyên ciphertext hợp lệ vẫn có thể lặp side effect. |
| “Dùng cùng một key cho mọi tenant chỉ cần tăng độ dài key.” | Blast radius và quyền giải mã vẫn lớn; cần key scope/AAD/authorization. |
| “Một đoạn code tự viết qua vài test đã đủ chứng minh cipher an toàn.” | Cần primitive/thư viện chuẩn có phân tích và kiểm thử chuyên biệt. |
| “Mật mã hậu lượng tử đồng nghĩa phải tự ghép mọi thuật toán mới vào TLS.” | Cần protocol/suite chuẩn được hỗ trợ và crypto agility có kiểm chứng. |
| “Mã hóa thông tin luôn che cả kích thước và thời điểm gửi.” | Metadata và traffic pattern có thể vẫn bị quan sát. |

## 38. Checklist thiết kế, triển khai và review

Trước khi phát hành một tính năng có sử dụng mật mã, hãy trả lời:

1. **Dữ liệu nào cần giữ bí mật?** Trong bao lâu?
2. **Đối thủ có thể nghe lén, sửa message hay chiếm endpoint không?**
3. **Mục tiêu có gồm confidentiality, integrity và authenticity không?**
4. **Người dùng, service và public keys được xác thực bằng gì?**
5. **Authorization cho từng dữ liệu/chức năng nằm ở đâu?**
6. **Sử dụng thuật toán/giao thức đã được duy trì, không tự chế chứ?**
7. **Chọn AEAD thay vì encryption không có integrity khi phù hợp chưa?**
8. **Thư viện hỗ trợ chính xác primitive/mode và kích thước tham số chưa?**
9. **Khóa có được sinh bằng CSPRNG không?**
10. **Entropy thật của khóa có đủ theo threat model không?**
11. **Khóa có bị hard-code, log hoặc đưa vào repository không?**
12. **Có tách khóa ký, trao đổi khóa và mã hóa dữ liệu không?**
13. **Public key có được gắn với danh tính bằng trust chain/registry tin cậy không?**
14. **Có bảo vệ chống man-in-the-middle trong key agreement không?**
15. **Có dùng KDF/key schedule với context và key separation đúng không?**
16. **Có quản lý nonce/IV đúng theo từng thuật toán không?**
17. **Nonce có thể trùng khi nhiều writer/restart/failover không?**
18. **Đã xét giới hạn message/byte trên mỗi khóa chưa?**
19. **Nếu tag không hợp lệ, code có từ chối hoàn toàn không?**
20. **AAD có gắn tenant/record/format phù hợp không?**
21. **AAD có encoding xác định và bảo đảm không nhầm chuỗi không?**
22. **Có đang tưởng AAD được mã hóa bí mật không?**
23. **Có chống replay/idempotency nếu message tạo side effect không?**
24. **Có cơ chế sequence/version/deadline nếu cần thứ tự và tính mới không?**
25. **Format ciphertext có lưu version, key ID, nonce, tag không?**
26. **Đã ngăn algorithm/key confusion và downgrade chưa?**
27. **Có kế hoạch key rotation, rewrap và re-encryption không?**
28. **Có biết phạm vi ảnh hưởng nếu một DEK/KEK bị lộ không?**
29. **Có cơ chế backup/khôi phục khóa tương xứng yêu cầu bền vững không?**
30. **Có HSM/KMS/secret manager và quyền tối thiểu khi cần không?**
31. **Ai được quyền decrypt/sign/unwrap? Có audit không?**
32. **Ứng dụng có giảm thời gian giữ plaintext/secret trong bộ nhớ không?**
33. **Logs, metrics và traces có tránh chứa private key, password và plaintext không?**
34. **TLS có xác minh certificate, chain và hostname đúng không?**
35. **TLS termination được xác định; các chặng nội bộ có được bảo vệ đúng không?**
36. **Có phân biệt xác thực server với đăng nhập/ủy quyền người dùng không?**
37. **Dữ liệu lưu có cần at-rest encryption hay application-level encryption không?**
38. **Có đang dùng password hashing thay mã hóa đảo ngược cho password không?**
39. **Nếu cần mã hóa bằng passphrase, có password-based KDF đúng không?**
40. **Một người mất quyền có còn giữ bản sao DEK/plaintext trước đó không?**
41. **Có kiểm tra key rotation/certificate expiry/KMS outage không?**
42. **Có negative tests cho tag sai, AAD sai, khóa sai và ciphertext bị sửa không?**
43. **Có test replay, concurrent writers và nonce policy không?**
44. **Có test migration để dữ liệu cũ vẫn giải mã được khi phù hợp không?**
45. **Có kế hoạch dừng chấp nhận thuật toán yếu/format lỗi thời không?**
46. **Có đánh giá bí mật dài hạn và lộ trình crypto agility/hậu lượng tử không?**
47. **Có đánh giá metadata leakage và traffic analysis không?**
48. **Có chính sách ứng phó khi lộ khóa, dữ liệu và sự cố audit không?**
49. **Có kiểm soát quyền truy cập DB/API ngay cả khi AES-GCM hoạt động hoàn hảo không?**
50. **Có tránh tuyên bố an toàn tuyệt đối ngoài phạm vi threat model không?**

## 39. Bảng thuật ngữ

| Thuật ngữ | Ý nghĩa ngắn |
| --- | --- |
| **Cryptography** | Kỹ thuật/toán học bảo vệ thông tin bằng các primitive và giao thức |
| **Cryptosystem** | Hệ thuật toán, khóa, quy tắc và trạng thái để thực hiện mục tiêu mật mã |
| **Plaintext** | Dữ liệu trước khi mã hóa bảo mật |
| **Ciphertext** | Dữ liệu đã mã hóa |
| **Encryption** | Phép bảo vệ bí mật nội dung qua cơ chế khóa |
| **Decryption** | Khôi phục plaintext nếu khóa/metadata/xác thực phù hợp |
| **Confidentiality** | Tính bí mật đối với chủ thể không được phép |
| **Integrity** | Phát hiện sửa đổi trái phép theo bảo đảm cơ chế |
| **Authentication** | Xác minh danh tính hoặc nguồn theo hợp đồng |
| **Authorization** | Xác định chủ thể đã xác thực được làm gì |
| **Freshness** | Khả năng nhận biết thông điệp mới/không bị phát lại theo protocol |
| **Threat model** | Giả định về đối thủ, tài sản, khả năng và ranh giới tin cậy |
| **Secret key** | Bí mật dùng cho phép toán mã hóa/xác thực hoặc dẫn xuất |
| **Public key** | Thành phần công khai của một hệ khóa bất đối xứng |
| **Private key** | Thành phần bí mật của một cặp khóa bất đối xứng |
| **Symmetric encryption** | Mã hóa dùng khóa bí mật chung theo mô hình |
| **Asymmetric cryptography** | Các phép toán sử dụng cặp khóa công khai/bí mật |
| **Block cipher** | Primitive biến đổi các khối dữ liệu kích thước cố định theo khóa |
| **Stream cipher** | Primitive tạo luồng khóa để bảo vệ dữ liệu theo thiết kế |
| **AES** | Advanced Encryption Standard, block cipher với block 128 bit |
| **AES-GCM** | Cơ chế AEAD dựa trên AES và Galois/Counter Mode |
| **ChaCha20-Poly1305** | Cơ chế AEAD từ ChaCha20 và Poly1305 |
| **AEAD** | Authenticated Encryption with Associated Data |
| **AAD** | Dữ liệu được xác thực mà không mã hóa trong AEAD |
| **Authentication tag** | Giá trị xác minh toàn vẹn/xác thực của ciphertext/AAD |
| **MAC** | Message Authentication Code dùng bí mật chung |
| **Nonce** | Giá trị theo protocol, thường cần không lặp dưới cùng khóa |
| **IV** | Initialization vector, tham số khởi tạo cho một mode mã hóa |
| **Salt** | Giá trị bổ sung ở KDF/password hashing với mục đích thiết kế |
| **CSPRNG** | Nguồn sinh số giả ngẫu nhiên phù hợp bảo mật mật mã |
| **Entropy** | Mức độ không chắc chắn/khó đoán của nguồn sinh bí mật |
| **ECB/CBC/CTR** | Những chế độ sử dụng block cipher, có quy tắc bảo mật khác |
| **Public-key encryption** | Mã hóa dùng public key và giải mã bằng private key tương ứng |
| **RSA-OAEP** | Cơ chế public-key encryption dựa trên RSA với OAEP |
| **RSA-PSS** | Cơ chế digital signature dựa trên RSA với PSS |
| **Digital signature** | Chữ ký bằng private key, kiểm tra bằng public key |
| **Ed25519** | Chữ ký số dựa trên thiết kế Edwards-curve phù hợp |
| **ECDSA** | Elliptic Curve Digital Signature Algorithm |
| **Diffie–Hellman** | Cơ chế thỏa thuận bí mật chung dựa trên bài toán DH |
| **ECDH** | Elliptic Curve Diffie–Hellman, key agreement trên EC |
| **X25519** | Cơ chế Diffie–Hellman trên Curve25519 |
| **Key agreement** | Hai phía tham gia tạo shared secret theo protocol |
| **Key transport** | Một phía bảo vệ/truyền khóa tới bên kia |
| **KEM** | Key Encapsulation Mechanism |
| **Shared secret** | Bí mật được hai phía tính/khôi phục trong một protocol |
| **KDF** | Key Derivation Function |
| **HKDF** | HMAC-based Extract-and-Expand Key Derivation Function |
| **Key separation** | Dẫn xuất/tách khóa theo hướng và mục đích |
| **Session key** | Khóa dùng cho một phiên hoặc phạm vi truyền cụ thể |
| **Ephemeral key** | Khóa tạm thời dùng theo session/handshake |
| **Forward secrecy** | Bảo vệ bí mật phiên quá khứ trước một số kiểu lộ khóa dài hạn về sau |
| **MITM** | Man-in-the-middle, kẻ chèn giữa hai phía giao tiếp |
| **Authenticated key exchange** | Thỏa thuận khóa có xác thực peer/transcript |
| **Hybrid encryption** | Kết hợp cơ chế public-key/KEM và symmetric encryption |
| **DEK** | Data Encryption Key, mã hóa dữ liệu |
| **KEK** | Key Encryption Key, bảo vệ/wrap DEK |
| **Key wrapping** | Bảo vệ một khóa bằng cơ chế khác |
| **Envelope encryption** | Quản lý dữ liệu qua DEK riêng và lớp bảo vệ bằng KEK |
| **TLS** | Transport Layer Security, giao thức bảo vệ kết nối |
| **HTTPS** | HTTP vận hành trên kết nối TLS |
| **Handshake** | Giai đoạn trao đổi, xác thực và thiết lập session keys theo protocol |
| **TLS termination** | Nơi endpoint TLS giải mã và xử lý dữ liệu kết nối |
| **mTLS** | Mutual TLS, xác thực hai phía bằng các cơ chế TLS phù hợp |
| **PKI** | Public Key Infrastructure |
| **X.509 certificate** | Chứng chỉ theo định dạng X.509 |
| **CA** | Certificate Authority, thực thể cấp chứng chỉ theo trust model |
| **Trust anchor** | Điểm tin cậy gốc được client/hệ thống chấp nhận |
| **Certificate chain** | Chuỗi chứng chỉ/chữ ký nối tới trust anchor |
| **Hostname validation** | Xác minh chứng chỉ phù hợp tên endpoint đích |
| **ECDHE** | Ephemeral Elliptic Curve Diffie–Hellman |
| **Encryption in transit** | Bảo vệ dữ liệu khi truyền giữa các endpoint |
| **Encryption at rest** | Bảo vệ dữ liệu lưu trên thiết bị/hệ thống lưu trữ |
| **E2EE** | End-to-End Encryption, chỉ các endpoint được xác định có khả năng giải mã theo giao thức |
| **Password hashing** | Tạo verifier mật khẩu có salt và chi phí chống đoán |
| **Argon2id** | Thuật toán password hashing có tham số thời gian/bộ nhớ |
| **scrypt/PBKDF2** | Những cơ chế dẫn xuất/xác minh từ password theo chính sách |
| **KMS** | Key Management Service |
| **HSM** | Hardware Security Module |
| **Key rotation** | Thay khóa hoạt động theo quy trình |
| **Rewrap** | Bảo vệ lại DEK dưới KEK mới mà không thay DEK |
| **Re-encryption** | Mã hóa lại nội dung bằng khóa dữ liệu khác |
| **Key ID** | Định danh/phiên bản dùng chọn khóa phù hợp |
| **Replay attack** | Gửi lại một thông điệp hợp lệ trước đó để tạo hiệu ứng mới |
| **Idempotency** | Lặp yêu cầu không lặp hiệu ứng nghiệp vụ theo hợp đồng |
| **Downgrade attack** | Ép hệ thống dùng cơ chế/yêu cầu an toàn yếu hơn |
| **Crypto agility** | Khả năng nâng cấp thuật toán/khóa/format có kiểm soát |
| **Post-quantum cryptography** | Họ mật mã thiết kế chống mô hình tấn công có khả năng lượng tử thích hợp |
| **Harvest now, decrypt later** | Thu ciphertext hôm nay để tìm cách giải mã sau khi năng lực tấn công thay đổi |
| **Key compromise** | Khóa bí mật bị truy cập/sử dụng bởi chủ thể không được phép |
| **Negative test** | Thử dữ liệu/điều kiện sai để xác minh ứng dụng từ chối đúng |
| **Fail closed** | Khi không thể bảo đảm an toàn, không âm thầm chuyển sang chế độ không bảo vệ |

## 40. Tổng kết: ba công cụ cho ba vai trò bổ sung nhau

**Mã hóa đối xứng** dùng bí mật chung để bảo vệ dữ liệu hiệu quả. Trong nhiều ứng dụng mới, **AEAD** như AES-GCM hoặc ChaCha20-Poly1305 giúp đạt cả bí mật lẫn phát hiện sửa đổi khi khóa, nonce, tag và AAD được quản lý đúng. Nhưng nếu hai phía chưa chia sẻ bí mật, phải giải quyết bài toán phân phối khóa.

**Mật mã bất đối xứng** dùng các cặp khóa công khai/bí mật với những vai trò khác nhau: public-key encryption giúp bảo vệ thông điệp/khóa cho người nhận, digital signatures giúp xác minh dữ liệu thuộc khóa ký, còn các cơ chế như **(EC)DH/X25519** giúp hai phía tạo shared secret. **Không được nhầm các phép toán này là một**, và phải xác thực public key đúng danh tính để chống man-in-the-middle.

**Trao đổi/thỏa thuận khóa** là một bước trong **giao thức** hoàn chỉnh. Từ shared secret, KDF tạo khóa phiên theo ngữ cảnh; giao thức như TLS phối hợp xác thực, transcript, key schedule, AEAD và quản lý dữ liệu. Forward secrecy có thể bảo vệ những phiên cũ trong phạm vi giả định, nhưng không thay quyền truy cập và bảo vệ endpoint.

Để áp dụng vào nền tảng học tập:

- Dùng HTTPS/TLS có **certificate validation** cho dữ liệu đi qua mạng.
- Dùng **authentication + authorization** cho mọi thao tác xem hoặc sửa điểm.
- Nếu cần mã hóa dữ liệu ở ứng dụng/lưu trữ, dùng **AEAD, KMS và key scope/rotation** phù hợp, không tự chế cipher.
- Hash mật khẩu bằng **password hashing chuyên dụng**, không lưu plaintext hoặc mã hóa đảo ngược nếu chỉ cần xác minh.
- Có chính sách **nonce, key ID, AAD, retry/idempotency, logging và backup/restore** rõ ràng.
- Kiểm thử cả trường hợp khóa sai, tag sai, chứng chỉ không hợp lệ, replay, mất khóa và hệ thống quản lý khóa gián đoạn.

Bốn câu hỏi nên giữ lại mỗi khi dùng mật mã:

1. **Ta đang bảo vệ điều gì trước ai?**
2. **Thuật toán/giao thức nào cung cấp đúng bảo đảm ấy, trong điều kiện nào?**
3. **Ai nắm khóa và làm sao biết public key thật sự thuộc người nhận?**
4. **Khi dữ liệu bị sửa, thông điệp bị phát lại, khóa bị lộ hoặc mất, ứng dụng hành xử thế nào?**

**Nguyên tắc kết thúc:** Mã hóa đối xứng bảo vệ dữ liệu, mật mã bất đối xứng hỗ trợ xác thực hoặc phân phối bí mật, còn trao đổi khóa tạo nguyên liệu cho khóa phiên. **An toàn thực tế chỉ đạt được khi cả ba được ghép trong một giao thức đúng, kèm quản lý khóa và quyền truy cập đúng với mô hình đe dọa.**
