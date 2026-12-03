# Secret key khác với secret algorithm

## 1. Một câu hỏi quan trọng trước khi thiết kế bảo mật

Giả sử một nền tảng học tập nhận kết quả chấm bài từ đối tác qua webhook. Nhóm phát triển đề xuất cách bảo vệ:

> “Chúng ta sẽ tự viết thuật toán xáo trộn dữ liệu, thêm vài phép biến đổi và không công bố mã nguồn. Đối tác chỉ cần biết công thức. Người ngoài không biết thuật toán nên không thể giả mạo kết quả.”

Phương án này có vẻ bí mật, nhưng đặt niềm tin vào **việc đối phương không biết cách hệ thống hoạt động**. Nếu thuật toán bị lộ qua thư viện client, tài liệu tích hợp, log, nhân sự có quyền hoặc phân tích ứng dụng, nền tảng còn điều kiện nào để phân biệt thông điệp thật với thông điệp giả?

Một phương án khác dùng **HMAC với SHA-256**, thuật toán được mô tả công khai và nghiên cứu rộng rãi. Đối tác và server giữ một **khóa bí mật đủ mạnh**, không chia sẻ với người gọi không có quyền. Server kiểm tra mã xác thực của từng thông điệp. Kể cả khi đối phương biết chính xác thuật toán, họ vẫn không thể tạo mã xác thực hợp lệ cho thông điệp mới chỉ nhờ hiểu cách tính, với điều kiện khóa, thư viện và cách sử dụng được bảo vệ đúng.

Điểm khác nhau là nền tảng tin vào **secret key (khóa bí mật)**, không tin vào **secret algorithm (thuật toán phải giấu kín)**.

Đó là trọng tâm của nguyên tắc **open design**: **thiết kế bảo mật nên giữ được tính an toàn ngay cả khi cách hoạt động của cơ chế đã được biết, ngoại trừ những bí mật được xác định rõ như khóa mật mã**.

Trong chương **Open design** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, nguyên tắc này liên kết với **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ hệ thống**, xác định **ranh giới tin cậy** và đánh giá quyết định kiến trúc trước khi triển khai.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt thuật toán công khai, khóa bí mật, khóa công khai, nonce, salt và pepper.
2. Giải thích vì sao một hệ thống không nên phụ thuộc vào việc giấu thuật toán hoặc URL để bảo đảm an toàn.
3. Chọn cơ chế tiêu chuẩn phù hợp cho mã hóa, xác thực thông điệp, chữ ký số và lưu mật khẩu.
4. Thiết kế nơi cấp phát, sử dụng, lưu trữ, thu hồi và xoay vòng khóa mà không làm rò bí mật qua ranh giới tin cậy.
5. Đánh giá một thiết kế bằng giả định “đối phương biết toàn bộ cách cơ chế vận hành, nhưng không biết khóa”.
6. Xây ca kiểm thử chứng minh bảo vệ dựa trên khóa và quy tắc kiểm tra đúng, thay vì chỉ che giấu cách thực hiện.

## 2. Hai thứ rất khác nhau: thuật toán và khóa

### 2.1. Thuật toán là quy tắc xử lý

**Thuật toán mật mã (cryptographic algorithm)** quy định cách biến đổi hoặc xác minh dữ liệu. Ví dụ:

- **AES-GCM:** một chế độ mã hóa có xác thực, có thể bảo vệ tính bí mật và phát hiện thay đổi dữ liệu khi dùng đúng.
- **HMAC-SHA-256:** tạo và kiểm tra mã xác thực thông điệp bằng một khóa bí mật được chia sẻ.
- **Ed25519:** lược đồ chữ ký số: ký bằng khóa riêng và kiểm tra bằng khóa công khai.
- **Argon2id:** hàm băm mật khẩu có chi phí tính toán được cấu hình để lưu mật khẩu an toàn hơn so với băm nhanh thông thường.

Tên thuật toán, đặc tả, cấu trúc và cách sử dụng cơ bản không phải những bí mật có thể trông cậy để bảo vệ hệ thống. Những cơ chế chuẩn được nghiên cứu công khai giúp chuyên gia tìm lỗi, kiểm thử giả định và cải thiện triển khai.

### 2.2. Khóa là dữ liệu bí mật dùng trong cơ chế

**Secret key** là giá trị mà hệ thống phải bảo vệ và dùng làm đầu vào cho cơ chế mật mã phù hợp. Chẳng hạn, nhiều ứng dụng sử dụng khóa đối xứng để mã hóa hoặc tạo HMAC. Chỉ các bên cần thực hiện thao tác mới được sở hữu giá trị bí mật tương ứng.

Hai hệ thống có thể cùng dùng AES-GCM nhưng có khóa khác nhau. Biết AES-GCM hoạt động thế nào **không** đồng nghĩa biết khóa của một hệ thống cụ thể.

```text
Cùng một thuật toán công khai:
  Encrypt(plaintext, key_A, nonce_A) -> ciphertext_A, tag_A
  Encrypt(plaintext, key_B, nonce_B) -> ciphertext_B, tag_B

Khác khóa hoặc nonce có thể cho đầu ra khác.
Khả năng bảo vệ phụ thuộc vào thuật toán, khóa, nonce, cách quản lý và cách dùng.
```

Ví dụ trên chỉ mang tính khái niệm: với AES-GCM, nonce phải được quản lý đúng quy tắc; **không được tái sử dụng cùng nonce dưới cùng khóa**. Một khóa đủ mạnh vẫn không cứu được một cách dùng chế độ mã hóa sai.

### 2.3. Các giá trị có thể bị nhầm với secret key

| Thành phần | Có cần bí mật không? | Vai trò |
| --- | --- | --- |
| **Tên và đặc tả thuật toán** | Thông thường **không** | Cho biết quy tắc mã hóa, ký hoặc xác minh |
| **Khóa đối xứng của HMAC/AES** | **Có** | Giá trị bí mật để tạo mã xác thực hoặc mã hóa/giải mã |
| **Khóa riêng (private key)** | **Có** | Dùng để ký hoặc thực hiện tác vụ bất đối xứng được bảo vệ |
| **Khóa công khai (public key)** | **Không** | Dùng để xác minh chữ ký hoặc thực hiện tác vụ công khai tương ứng |
| **Nonce/IV** | Thường không cần bí mật | Tạo tính khác biệt cho một lần dùng mật mã; đòi hỏi quy tắc duy nhất/ngẫu nhiên tùy thuật toán |
| **Salt của mật khẩu** | **Không** | Giá trị riêng cho mỗi mật khẩu để chống dùng chung đầu ra và hỗ trợ chống bảng tra cứu |
| **Pepper của mật khẩu** | **Có** | Bí mật bổ sung, nếu hệ thống chọn dùng, phải được quản lý ngoài kho hash phù hợp |
| **Token truy cập dạng bearer** | **Có**, khi còn hiệu lực | Ai giữ token có thể sử dụng các quyền mà token đại diện, theo điều kiện kiểm tra |
| **Mã nguồn, tên endpoint** | Không nên coi là bí mật mật mã | Có thể là thông tin nội bộ cần quản lý, nhưng không thay thế khóa và phân quyền |

**Không phải mọi chuỗi trông ngẫu nhiên đều là khóa mật mã.** UUID, tên file khó đoán hoặc mã phiên có thể được dùng như mã định danh hay token trong một số thiết kế, nhưng giá trị bảo mật phụ thuộc vào mục đích, độ ngẫu nhiên, phạm vi quyền, thời gian hiệu lực và cách kiểm tra thực tế.

## 3. Open design và nguyên lý Kerckhoffs

Nguyên lý thường được diễn đạt theo tinh thần **Kerckhoffs**: một hệ mật phải tiếp tục an toàn ngay cả khi người tấn công biết cách nó hoạt động, miễn là họ không có khóa bí mật cần thiết.

Đây là **nguyên tắc thiết kế và mô hình đe dọa**, không phải cam kết rằng mọi thuật toán công khai đều an toàn. Một thuật toán công khai nhưng có điểm yếu vẫn không nên dùng. Một thư viện chuẩn dùng sai vẫn có thể làm lộ dữ liệu.

### Thiết kế chịu được việc đối phương biết cách hoạt động

Hãy giả định người tấn công có thể biết:

- Các route và phương thức API.
- Cách tính mã xác thực, loại thuật toán, định dạng thông điệp và quy tắc mã hóa.
- Cách hệ thống phân biệt `ALLOW`, `DENY` và `UNAVAILABLE`.
- Mô hình lưu trữ, luồng webhook và điều kiện nghiệp vụ tổng quát.
- Mã ứng dụng hoặc phần logic được phân phối tới trình duyệt/mobile.

Hệ thống vẫn phải giữ được các bất biến: không thể giả mạo thông điệp hợp lệ khi không có khóa, không thể truy cập dữ liệu ngoài quyền, không thể tự tăng quyền vì biết một URL, và không thể bỏ qua kiểm tra bằng cách sửa dữ liệu do client gửi.

**Open design không bắt buộc công khai mọi cấu hình, hạ tầng, khóa hoặc dữ liệu vận hành.** Tổ chức có thể giữ thông tin nội bộ vì bảo mật vận hành và quyền riêng tư. Điểm mấu chốt là **việc che giấu thông tin đó không được là điều kiện duy nhất để hệ thống an toàn**.

### “Security through obscurity” có tác dụng gì?

Việc không quảng bá công khai tên máy chủ quản trị, giảm thông tin banner hoặc che chi tiết nội bộ trong thông báo lỗi có thể khiến một số hành vi do thám khó hơn. Đây có thể là **biện pháp bổ trợ**.

Nhưng nếu một tài nguyên chỉ được bảo vệ bằng việc “không ai biết đường dẫn”, khi đường dẫn bị lộ sẽ không còn lớp kiểm soát thực sự. Cần **xác thực, phân quyền, giới hạn phạm vi và bảo vệ dữ liệu** tương ứng.

## 4. So sánh hai thiết kế bảo vệ webhook

Giả sử dịch vụ chấm bài bên ngoài gửi JSON chứa `submissionId`, `result` và `score` đến nền tảng.

### Phương án A — giữ bí mật công thức tự chế

```text
Đối tác tạo payload
   ↓
Áp công thức "đặc biệt" không công bố
   ↓
Gửi tới /api/grading/result-secret
   ↓
Server giải công thức rồi tin rằng payload là thật
```

Những giả định nguy hiểm:

1. Ai thấy cách tạo payload có thể mô phỏng quá trình tạo payload.
2. Tên endpoint khó đoán không xác minh được nguồn gửi.
3. Mã hóa base64, đảo chuỗi, XOR với hằng số trong code hoặc làm rối định dạng **không phải** cơ chế xác thực đáng tin.
4. Khi thuật toán bị lộ, muốn phục hồi có thể phải thay toàn bộ logic cả hai phía.
5. Khó chứng minh mức an toàn vì cơ chế chưa được đánh giá rộng rãi.

Nếu công thức thực sự có một khóa bí mật đúng nghĩa nhưng sử dụng một thuật toán tự chế, vẫn cần chứng minh thuật toán an toàn. **Có khóa không đủ để hợp thức hóa thuật toán yếu.**

### Phương án B — thuật toán công khai, khóa bí mật

```mermaid
sequenceDiagram
    participant P as Đối tác chấm bài
    participant A as API webhook
    participant K as Kho bí mật / KMS
    participant D as CSDL và nghiệp vụ
    P->>P: Tạo HMAC theo đặc tả công khai với khóa bí mật
    P->>A: Timestamp + raw body + chữ ký HMAC
    A->>K: Lấy hoặc sử dụng khóa xác minh được cấp quyền
    K-->>A: Khả năng xác minh theo chính sách
    A->>A: Xác minh chữ ký và giới hạn thời gian
    A->>A: Kiểm tra sự kiện trùng và quy tắc nghiệp vụ
    A->>D: Chỉ cập nhật job/submission hợp lệ
    A-->>P: Phản hồi kết quả xử lý
```

Ở mô hình này, các bên có thể công khai rằng thông điệp được ký bằng **HMAC-SHA-256**. Điều phải bảo vệ là **khóa chia sẻ**, danh tính bên được cấp khóa, chính sách cập nhật điểm và dữ liệu nhạy cảm liên quan.

**HMAC chứng minh gì?** Khi khóa chỉ được các bên được phép giữ, tag hợp lệ cung cấp bằng chứng rằng nội dung tương ứng được tạo bởi một bên có khóa và chưa bị sửa ngoài ý muốn. Nó **không** chỉ rõ cá nhân nào trong nhiều bên cùng giữ khóa đã tạo thông điệp; cũng **không** tự chứng minh rằng `submissionId` đúng, job còn hiệu lực hay điểm phù hợp nghiệp vụ.

Do đó ngoài kiểm tra mật mã, server vẫn cần xác minh đối tượng, tenant, trạng thái xử lý, chống phát lại và quyền cập nhật. **Biết khóa cũng không nên đồng nghĩa có quyền thực hiện mọi thao tác nghiệp vụ.**

## 5. Phân biệt các mục tiêu bảo mật và cơ chế tương ứng

Một lỗi thiết kế thường gặp là dùng “một thứ bí mật” để giải quyết mọi vấn đề. Thực tế cần xác định đúng mục tiêu:

| Mục tiêu | Cơ chế phù hợp về mặt khái niệm | Cần giữ bí mật | Cần kiểm chứng thêm |
| --- | --- | --- | --- |
| **Bí mật dữ liệu khi lưu/truyền trong phạm vi thiết kế** | Mã hóa có xác thực như AES-GCM; giao thức TLS khi truyền | Khóa đối xứng/khóa riêng tương ứng | Nonce, xử lý tag, quản lý khóa, phạm vi endpoint và xác thực kênh |
| **Toàn vẹn và xác thực thông điệp giữa hai bên có khóa chung** | HMAC-SHA-256 | Khóa HMAC | Chống phát lại, định dạng ký, xác minh nguồn tin cậy, nghiệp vụ |
| **Chứng minh thông điệp do bên có khóa riêng ký** | Chữ ký số như Ed25519 | Khóa riêng | Phân phối khóa công khai đúng nguồn, trạng thái khóa, kiểm tra thông điệp |
| **Lưu và kiểm tra mật khẩu người dùng** | KDF chuyên cho mật khẩu như Argon2id, có salt ngẫu nhiên riêng | **Mật khẩu của người dùng**; pepper nếu dùng | Cấu hình chi phí, chính sách xác thực, bảo vệ kho xác thực |
| **Xác định người gọi và quyền trên tài nguyên** | Xác thực + phân quyền theo actor/action/resource/context | Khóa hoặc thông tin xác thực liên quan | Tenant, quyền đối tượng, thời hạn, thu hồi, kiểm tra ở từng đường truy cập |

### 5.1. Mã hóa không tự đồng nghĩa với phân quyền

Tệp bảng điểm được mã hóa đúng vẫn có thể bị lộ nếu API trả bản rõ cho mọi người đăng nhập. Mã hóa bảo vệ dữ liệu trong một phạm vi, còn phân quyền trả lời **ai được phép yêu cầu server sử dụng khóa và trả dữ liệu**.

### 5.2. Chữ ký và HMAC không giống nhau

Với **HMAC**, cả hai phía cần cùng một bí mật; bất kỳ bên nào giữ khóa đều có thể tính tag. Với **chữ ký số bất đối xứng**, bên ký giữ khóa riêng, các bên kiểm tra dùng khóa công khai. Điều này hữu ích khi nhiều bên cần kiểm tra chữ ký mà không nên có khả năng tạo chữ ký.

Tuy nhiên, chỉ nhận một khóa công khai từ request rồi dùng nó để xác minh không tạo sự tin cậy. Server phải xác định khóa công khai đó thuộc **đúng đối tác/danh tính được phép** từ nguồn tin cậy.

### 5.3. Hash mật khẩu không phải mã hóa mật khẩu

Không nên lưu mật khẩu bằng một phép mã hóa có thể giải mã chỉ để so sánh sau này. Thông thường cần lưu **giá trị suy dẫn bằng hàm chuyên cho mật khẩu với salt riêng** và kiểm tra bằng cùng cơ chế. Mật khẩu con người thường có entropy thấp nên chỉ dùng SHA-256 nhanh, kể cả công khai thuật toán, không phải một thiết kế lưu mật khẩu tốt.

Salt được lưu cùng bản ghi hash **không cần bí mật**. Nếu có pepper, pepper là bí mật bổ sung, cần lưu và vận hành tách khỏi kho mật khẩu theo chính sách.

## 6. Những gì phải giấu và những gì không nên coi là bí mật

### Tập dữ liệu cần được bảo vệ

- Khóa mã hóa và khóa MAC/HMAC.
- Khóa riêng dùng ký.
- Secret của client hoặc workload nếu cơ chế xác thực phụ thuộc vào nó.
- Token bearer còn hiệu lực, cookie phiên, mã khôi phục và thông tin xác thực khác.
- Khóa phục hồi, khóa gốc và tài liệu khôi phục khi chứa bí mật truy cập.

### Thông tin không được dùng làm hàng rào bảo mật duy nhất

- Tên endpoint, đường dẫn quản trị hoặc tên bảng CSDL.
- Tên thuật toán, thứ tự các bước kiểm tra hoặc đoạn mã chạy trên client.
- Chuỗi base64, hash tự tạo từ dữ liệu dự đoán được, định dạng payload bị làm rối.
- UUID của tài nguyên hoặc mã job khi API còn có thể kiểm tra quyền theo người dùng.
- Một header tự đặt như `X-Internal: true` nếu client có thể gửi và server không xác minh nguồn.

**Điều quan trọng:** Không công khai khóa hay cấu hình nhạy cảm khi giải thích nguyên tắc open design. “Thiết kế không phụ thuộc vào giấu thuật toán” hoàn toàn khác với “khóa có thể được đưa vào tài liệu, frontend hoặc log”.

## 7. Mô hình đe dọa: giả định đối phương đã biết cách hệ thống chạy

Hãy review một thiết kế bảo mật qua bài kiểm tra tư duy:

> Nếu sơ đồ kiến trúc, mã client, định dạng dữ liệu, tên thuật toán và quy tắc kiểm tra đều bị đối phương biết, họ còn cần vượt qua điều kiện bảo vệ nào để thực hiện thao tác trái phép?

Đối với API cập nhật điểm qua webhook, phân tích:

1. **Asset:** điểm số, trạng thái bài nộp, dữ liệu cá nhân, danh tính đối tác.
2. **Trust boundary:** đối tác bên ngoài → API công khai → logic cập nhật → CSDL theo tenant.
3. **Attacker capability:** tự gửi HTTP, thay JSON, phát lại thông điệp cũ, quan sát mã client hoặc tài liệu công khai; nhưng chưa có khóa chia sẻ.
4. **Security invariant:** không cập nhật điểm nếu chưa xác minh nguồn, job, tenant và trạng thái xử lý.
5. **Control:** HMAC với khóa bí mật riêng; kiểm tra timestamp, sự kiện trùng, job/tenant; quyền DB của webhook handler hẹp.
6. **Failure behavior:** thiếu chữ ký, chữ ký sai, khóa không có, payload không hợp lệ hoặc policy lỗi đều không tự động cập nhật điểm.
7. **Residual risk:** đối tác bị chiếm quyền, khóa bị lộ, người giữ khóa hợp lệ gửi dữ liệu nghiệp vụ sai hoặc hệ thống bị lỗi parser.

Đây là cách kết hợp **open design** với **least privilege**, **secure defaults**, **fail secure** và **defense in depth**. Thuật toán công khai không thay thế những lớp còn lại.

## 8. Quy tắc quản lý secret key qua vòng đời

Thiết kế tốt phải bảo đảm cả quá trình **sinh → cấp phát → sử dụng → lưu trữ → giám sát → xoay vòng → thu hồi/hủy**. Khóa không tự an toàn chỉ vì thuật toán chuẩn.

| Giai đoạn | Quy tắc thiết kế | Cách xác minh |
| --- | --- | --- |
| **Sinh khóa** | Dùng nguồn ngẫu nhiên mật mã thích hợp; độ dài theo yêu cầu của thuật toán | Kiểm tra quy trình tạo khóa, không dùng giá trị đoán được |
| **Cấp phát** | Chỉ cấp cho danh tính thực sự cần; kênh phân phối bảo vệ phù hợp | Kiểm tra principal và phạm vi cấp quyền |
| **Lưu trữ** | Dùng secret manager/KMS/HSM theo nhu cầu; tránh hardcode và commit vào repo | Kiểm tra cấu hình, quyền đọc và bí mật bị lộ |
| **Sử dụng** | Giới hạn thao tác, tài nguyên, môi trường và mục đích của từng khóa | Thử workload không liên quan không dùng được khóa |
| **Quan sát** | Theo dõi truy cập khóa và thất bại xác minh mà không ghi giá trị khóa | Kiểm tra log đã lọc và quyền quan sát |
| **Xoay vòng** | Có phiên bản khóa, quy trình chuyển tiếp và thời hạn khóa cũ rõ ràng | Test ký mới/kiểm tra bản cũ trong giai đoạn cho phép |
| **Thu hồi** | Vô hiệu hóa khóa bị nghi lộ và đánh giá phạm vi thông điệp/dữ liệu liên quan | Diễn tập khóa bị lộ; xác minh khóa cũ bị từ chối |
| **Hủy khóa** | Hủy theo chính sách dữ liệu và khả năng khôi phục cần thiết | Kiểm tra vòng đời bản sao, backup và phụ thuộc |

### 8.1. Entropy quan trọng hơn tên gọi “secret”

Đặt `API_SECRET=company2026` không biến một chuỗi dễ đoán thành khóa mạnh. Với khóa mật mã đối xứng, hãy dùng thư viện hoặc dịch vụ sinh khóa dựa trên bộ tạo số ngẫu nhiên an toàn và chọn kích thước phù hợp thuật toán.

Đối với HMAC-SHA-256, một khóa ngẫu nhiên đủ mạnh là điều quan trọng; không dùng ngày sinh, tên công ty, số đếm hoặc hash của một mật khẩu yếu làm khóa chỉ vì giá trị sau hash nhìn có vẻ dài.

### 8.2. Không dùng lại một khóa cho mọi mục đích

Một khóa duy nhất được dùng cho ký webhook, mã hóa tệp, ký token và nhiều tenant tạo **blast radius** rất lớn khi bị lộ. Hãy phân tách khóa theo mục đích, ứng dụng, môi trường và miền tin cậy nếu phù hợp.

Ví dụ:

```text
KHÔNG NÊN:
  ONE_MASTER_SECRET -> webhook + session + encryption + mọi tenant

NÊN THIẾT KẾ:
  K_webhook_partner_A    -> xác minh webhook đối tác A
  K_webhook_partner_B    -> xác minh webhook đối tác B
  K_data_encryption      -> mã hóa dữ liệu qua cơ chế được quản lý
  K_session_signing      -> ký phiên/token theo hợp đồng riêng
```

Trong một số nền tảng, khóa gốc có thể dẫn xuất các khóa con bằng cơ chế KDF phù hợp thay vì lưu toàn bộ khóa rời rạc. Khi đó vẫn phải có **phân tách mục đích và quy tắc dẫn xuất được đánh giá**, không nối chuỗi tùy tiện để tạo khóa.

### 8.3. Không đưa khóa bí mật vào frontend

JavaScript chạy trong trình duyệt, gói ứng dụng mobile và mã phía client đều có thể bị đọc hoặc phân tích bởi người sử dụng thiết bị. Một khóa HMAC chia sẻ được nhúng vào frontend **không còn là bí mật đối với người dùng đó**.

Nếu client cần xác thực tới API, hãy thiết kế phiên hoặc token phù hợp, với scope và thời hạn; không nhúng khóa server trong mã client để “giấu” cách ký request. Nếu ứng dụng cần xác minh chữ ký, có thể phân phối **khóa công khai** đáng tin theo thiết kế.

### 8.4. Lưu khóa và quyền gọi chức năng khóa

Một KMS hoặc HSM có thể giới hạn khả năng trích xuất khóa, nhưng nếu danh tính bị chiếm có quyền gọi hàm ký/giải mã không giới hạn, kẻ tấn công vẫn có thể lạm dụng **khả năng sử dụng khóa**. Vì vậy cần thu hẹp IAM, mục đích, tài nguyên, tốc độ và giám sát các thao tác nhạy cảm.

**Giữ khóa bí mật không đủ; quyền sử dụng khóa cũng phải tuân thủ least privilege.**

## 9. Ví dụ thực hành: xác minh HMAC-SHA-256 cho webhook

Phần này minh họa việc dùng **thuật toán công khai** với **khóa bí mật**; nó không thay thế một đặc tả giao thức đầy đủ. Giả sử hai bên thống nhất ký:

```text
signed_bytes = UTF8(timestamp_seconds + ".") || raw_request_body
signature   = HMAC_SHA256(secret_key, signed_bytes)
```

Khi nhận yêu cầu, server không tự tin vào chữ ký được gửi. Nó tính lại HMAC từ **chính bytes nhận được**, bằng khóa bí mật đã cấu hình cho đúng đối tác, rồi so sánh an toàn.

```ts
import { createHmac, timingSafeEqual } from "node:crypto";

type SignedWebhook = {
  rawBody: Buffer;          // Byte gốc HTTP, không stringify lại JSON.
  timestampSeconds: string; // Một chuỗi số giây theo giao thức.
  signatureHex: string;     // HMAC-SHA-256 mã hóa hexadecimal.
};

const MAX_SKEW_SECONDS = 300; // Ví dụ chính sách, không phải giá trị phổ quát.

function verifyWebhook(
  msg: SignedWebhook,
  secretKey: Buffer,
  nowSeconds: number
): boolean {
  // Kiểm tra định dạng, độ mới. Timestamp tự nó không chống replay hoàn toàn.
  if (!/^[0-9]+$/.test(msg.timestampSeconds)) return false;
  const ts = Number(msg.timestampSeconds);
  if (!Number.isSafeInteger(ts) || ts <= 0) return false;
  if (Math.abs(nowSeconds - ts) > MAX_SKEW_SECONDS) return false;

  // SHA-256 cho digest 32 byte = 64 ký tự hex.
  if (!/^[0-9a-fA-F]{64}$/.test(msg.signatureHex)) return false;

  const signedBytes = Buffer.concat([
    Buffer.from(msg.timestampSeconds + ".", "utf8"),
    msg.rawBody
  ]);

  const expected = createHmac("sha256", secretKey)
    .update(signedBytes)
    .digest();
  const actual = Buffer.from(msg.signatureHex, "hex");

  return (
    actual.length === expected.length &&
    timingSafeEqual(actual, expected)
  );
}
```

**Điểm đúng của ví dụ:** thuật toán `sha256` được chỉ định từ chính sách phía server, không do client yêu cầu; khóa không hardcode trong hàm; thông điệp được kiểm tra trên raw bytes; dấu thời gian và định dạng được xác minh; `timingSafeEqual` giảm rủi ro rò rỉ qua thời gian so sánh.

**Những điều còn cần thiết trong triển khai thật:**

1. Khóa phải được nạp từ nguồn bảo vệ, ánh xạ tới **đúng danh tính đối tác**; không tin `partnerId` tự khai để chọn khóa không được kiểm soát.
2. Dùng HTTPS và giới hạn kích thước body trước khi xác minh, tránh tiêu tốn tài nguyên quá mức.
3. Dùng raw body theo cùng đặc tả hai phía; JSON parse rồi serialize lại có thể làm thay đổi thứ tự/trắng/encoding.
4. Kiểm tra sự kiện trùng bằng event ID hoặc cơ chế idempotency có thời hạn lưu phù hợp. Timestamp chỉ **giới hạn cửa sổ**, không ngăn phát lại trong cửa sổ ấy.
5. Kiểm tra trạng thái job, `submissionId`, tenant, kết quả và quyền nghiệp vụ trước khi cập nhật điểm.
6. Khi khóa thiếu, chữ ký sai hoặc dịch vụ quyền lỗi, không xử lý kết quả như hợp lệ.
7. Không ghi raw request chứa dữ liệu nhạy cảm, secret hoặc chữ ký vào log một cách không kiểm soát.

Nếu cần chống giả mạo giữa nhiều đối tác không nên cùng nắm một khóa, có thể chọn **khóa riêng cho từng đối tác** hoặc một thiết kế chữ ký bất đối xứng được xác minh theo khóa công khai đã tin cậy.

## 10. Kiểm thử: chứng minh không phụ thuộc vào giấu thuật toán

Một cách kiểm thử mang tinh thần open design là cung cấp cho người kiểm thử **đặc tả công khai** của cơ chế, sau đó xem liệu họ có vượt được điều kiện bảo vệ khi không có khóa hoặc không có quyền hay không.

| Ca thử | Thay đổi | Kết quả kỳ vọng |
| --- | --- | --- |
| **H-01** | Đối tác hợp lệ ký đúng body, timestamp trong giới hạn | HMAC hợp lệ; **chưa** tự động cập nhật nếu job không hợp lệ |
| **H-02** | Thay một byte điểm số sau khi ký | Chữ ký không hợp lệ; không cập nhật điểm |
| **H-03** | Dùng khóa khác để ký cùng body | Chữ ký không hợp lệ |
| **H-04** | Bỏ chữ ký, rút ngắn hoặc gửi hex sai | Từ chối an toàn, không gây lỗi mở quyền |
| **H-05** | Gửi timestamp ngoài cửa sổ cho phép | Từ chối theo chính sách |
| **H-06** | Gửi lại thông điệp hợp lệ trong cửa sổ thời gian | Cơ chế idempotency/replay phải xử lý đúng |
| **H-07** | Dùng chữ ký của đối tác A cho danh tính đối tác B | Không được xác nhận như thông điệp hợp lệ của B |
| **H-08** | HMAC hợp lệ nhưng `submissionId` thuộc tenant khác | Logic nghiệp vụ từ chối, điểm không thay đổi |
| **H-09** | Khóa xác minh thiếu hoặc bị vô hiệu hóa | Không tự chuyển sang cho phép thông điệp |
| **H-10** | Khóa được xoay vòng | Khóa mới hoạt động; khóa cũ chỉ còn hiệu lực trong giai đoạn chuyển tiếp được phê duyệt |

**Kiểm tra cả tác dụng phụ:** webhook bị từ chối không được ghi điểm, tạo tác vụ chấm, phát sự kiện chứa dữ liệu hoặc gửi thông báo sai. Một HTTP `401`/ `403` chưa đủ nếu hành động đã xảy ra trước khi trả lỗi.

### Kiểm tra thêm khi dùng mã hóa

Với dữ liệu mã hóa, nên thử thay đổi ciphertext/tag, nonce không hợp lệ, khóa sai, bản ghi không đúng ngữ cảnh và trạng thái thiếu khóa. Tính toàn vẹn phải được kiểm chứng bằng cơ chế mã hóa có xác thực được dùng đúng, không được “giải mã lỗi thì trả dữ liệu thô” hoặc bỏ qua kiểm tra tag.

Đối với AES-GCM, kiểm thử và thiết kế phải bảo đảm quy tắc **không tái sử dụng nonce với cùng khóa**, vì vi phạm có thể phá nghiêm trọng tính bảo mật. Đây là một ví dụ điển hình cho thấy **thuật toán được đánh giá tốt vẫn cần cách dùng đúng**.

## 11. Key rotation và tính sẵn sàng: không thay công thức để thay khóa

Một hệ thống bảo mật dựa trên thuật toán giấu kín thường phải thay cả công thức và code khi công thức bị lộ. Với cơ chế dựa trên khóa, có thể **xoay vòng khóa** theo quy trình được thiết kế mà vẫn giữ thuật toán và giao thức tương thích.

Ví dụ với webhook:

1. Phát hành khóa mới qua kênh bảo vệ cho đối tác.
2. Xác định thời điểm ký bằng khóa mới; gắn định danh phiên bản khóa (`keyId`) nếu giao thức cần.
3. Cho phép giai đoạn chuyển tiếp ngắn để xác minh khóa cũ và mới **theo chính sách**.
4. Giám sát tỷ lệ sử dụng, phát hiện phụ thuộc chưa chuyển đổi.
5. Thu hồi khóa cũ và ngừng xác minh sau mốc cho phép.
6. Kiểm thử token/job/thông điệp còn tồn tại và hành vi khi có sự cố lộ khóa.

`keyId` thường **không cần bí mật**, nhưng không được tin rằng người gọi chỉ cần khai một `keyId` là được xác thực. Nó chỉ gợi ý chọn một khóa trong danh sách **đã được server liên kết với danh tính và chính sách**.

**Nếu khóa có dấu hiệu bị lộ**, cần đánh giá tác động từ lúc có thể bị lộ, không chỉ thay khóa từ thời điểm hiện tại. Với khóa mã hóa dữ liệu, có thể cần đánh giá phương án mã hóa lại hoặc bảo vệ dữ liệu tồn tại; với khóa ký/HMAC cần đánh giá thông điệp và quyền đã bị giả mạo.

### Algorithm agility cũng cần kiểm soát

Hệ thống cần khả năng đổi thuật toán khi tiêu chuẩn, thư viện hoặc mô hình đe dọa thay đổi. Nhưng **không cho client tự chọn thuật toán bất kỳ qua header** rồi mong server xác minh tương ứng. Chỉ chấp nhận tập thuật toán an toàn được cấu hình trước và gắn với từng khóa/giao thức để tránh nhầm lẫn hoặc hạ cấp bảo mật.

Một giao thức cho phép `alg=none` hoặc trộn khóa đối xứng/bất đối xứng sai ngữ nghĩa là ví dụ về **lỗi tích hợp**, không phải bằng chứng rằng thuật toán công khai không an toàn.

## 12. Open design kết hợp với các nguyên tắc thiết kế an toàn

| Nguyên tắc | Cách bổ trợ cho secret key thay vì secret algorithm |
| --- | --- |
| **Least privilege** | Chỉ cấp quyền sử dụng khóa cho dịch vụ, hành động và môi trường thực sự cần |
| **Secure defaults** | Khóa/thuật toán thiếu hoặc không hợp lệ thì mặc định từ chối, không dùng khóa demo |
| **Fail securely** | KMS lỗi, xác minh chữ ký lỗi hoặc không tìm thấy khóa không được biến thành `ALLOW` |
| **Defense in depth** | Kiểm tra mật mã + quyền tài nguyên + giới hạn tenant + chống phát lại + giám sát |
| **Minimize attack surface** | Không đưa secret vào frontend, giảm API quản trị khóa và cổng debug công khai |
| **Economy of mechanism** | Ưu tiên giao thức và thư viện tiêu chuẩn với hợp đồng rõ, không tạo nhiều biến thể tự chế |
| **Complete mediation** | Mọi đường tới hành động nhạy cảm đều thực thi kiểm tra tương ứng, không chỉ đường webhook chính |

Ví dụ: nếu webhook HMAC hợp lệ nhưng có quyền cập nhật điểm của **mọi** tenant, lộ khóa một đối tác có thể ảnh hưởng toàn nền tảng. Một thiết kế tốt còn giới hạn khóa theo đối tác, job, tenant và nghiệp vụ; danh tính xử lý webhook cũng không nên có quyền quản trị CSDL.

## 13. Case study: từ thuật toán bí mật sang cơ chế được kiểm chứng

### 13.1. Thiết kế ban đầu

Một đội phát triển ứng dụng mobile cho giảng viên. App tính “mã xác thực” bằng một chuỗi phép biến đổi tự viết trên `courseId`, `timestamp` và hằng số hardcode. Server dùng cùng công thức để quyết định có cho xuất bảng điểm không. Nhóm tin rằng mã nguồn app đã được làm rối nên cách tính sẽ khó bị phát hiện.

**Rủi ro chính:**

- Thuật toán và hằng số nằm trong ứng dụng phân phối cho người dùng, có thể bị phân tích.
- Nếu biết công thức, tác nhân có thể tạo mã cho tài nguyên khác.
- Cơ chế không chứng minh người gọi có quyền trên lớp cụ thể.
- Muốn thay đổi phải cập nhật cả client và server, khó thu hồi phiên bản cũ.
- Tên thuật toán hoặc lớp obfuscation được coi như “khóa”, không có quản lý vòng đời bí mật.

### 13.2. Thiết kế đề xuất

```mermaid
flowchart LR
    APP["Ứng dụng client"] -->|"Phiên/token có phạm vi"| API["API xuất điểm"]
    API -->|"Xác thực danh tính"| AUTH["Cơ chế xác thực chuẩn"]
    API -->|"actor + action + course + tenant"| POL["Policy: quyền trên tài nguyên"]
    API -->|"Job hợp lệ"| Q[("Queue")]
    Q --> W["Worker quyền tối thiểu"]
    W --> DB[("Bảng điểm theo tenant")]
    W --> ST[("Kho báo cáo private")]
    API -->|"Tải sau khi kiểm tra quyền"| ST
    KEY["Quản lý khóa phía server"] -.->|"Chỉ dịch vụ cần sử dụng"| API
```

Trong thiết kế mới:

1. **Client không chứa khóa server**. Người dùng xác thực qua cơ chế phù hợp; token hoặc phiên được kiểm tra tại API.
2. **API quyết định theo người dùng–hành động–lớp–tenant**, không theo khả năng tạo mã từ `courseId`.
3. **Mật mã tiêu chuẩn** được dùng ở những nơi cần ký, xác thực hoặc mã hóa; khóa được bảo vệ ở phía server.
4. Worker dùng danh tính riêng, quyền hẹp; kho báo cáo private và tải qua đường có kiểm tra quyền.
5. Khi mất khả năng xác minh khóa hoặc quyền, API không tự cho phép xuất dữ liệu.

### 13.3. Bảng risk → principle → control → evidence

| Risk | Principle | Control thiết kế | Bằng chứng |
| --- | --- | --- | --- |
| Công thức trong app bị lộ, người dùng tự tạo mã | Open design | Không dùng thuật toán tự chế làm bằng chứng quyền; xác thực và phân quyền tại server | Đọc được mã client nhưng không gọi được API ngoài quyền |
| Hằng số hardcode bị trích xuất | Secret management, least privilege | Không nhúng khóa server vào client; dùng nguồn quản lý bí mật | Rà soát bundle/app và quyền sử dụng khóa |
| Giảng viên xuất lớp khác | Complete mediation | Kiểm tra quyền theo tài nguyên và tenant ở API | Test lớp khác cùng tenant và tenant khác bị từ chối |
| Worker bị chiếm có thể đọc/sửa mọi điểm | Least privilege, defense in depth | Workload identity riêng, quyền DB hạn chế | Thử quyền sửa điểm, đọc ngoài phạm vi bị từ chối |
| KMS hoặc policy service lỗi khiến API cho phép | Fail securely | Chỉ tiếp tục khi có bằng chứng xác thực/quyền phù hợp | Fault injection: không tạo job, không trả dữ liệu |
| Báo cáo lưu ở URL công khai | Secure defaults | Kho private, đường tải có quyền và thời hạn phù hợp | Kiểm tra bucket và tải trực tiếp không có quyền |

**Đánh đổi:** cần quản lý danh tính, khóa, quyền tài nguyên và quy trình xoay vòng. Tuy nhiên những trách nhiệm này được xác định, thử nghiệm và thay đổi độc lập thay vì ẩn trong một công thức riêng chỉ vài người hiểu.

## 14. Khi nào thông tin nội bộ vẫn cần được giữ kín?

Đừng nhầm open design với công khai mọi chi tiết kỹ thuật. Có những thông tin nên giới hạn phạm vi tiếp cận:

- Khóa, token và dữ liệu xác thực.
- Cấu hình kết nối, tài khoản quản trị, thông tin khôi phục.
- Dữ liệu cá nhân, log nhạy cảm và chi tiết hệ thống có thể làm tăng nguy cơ nếu bị lộ.
- Thông tin về một lỗ hổng chưa được khắc phục theo quy trình công bố có trách nhiệm.

Tuy nhiên, các biện pháp kiểm soát **phải còn hiệu lực nếu những điều không phải bí mật bắt buộc bị lộ**. Ví dụ API quản trị chỉ được phép hoạt động với danh tính và quyền hợp lệ; giấu tên URL là lớp bổ trợ chứ không phải lớp quyết định.

Một thông điệp lỗi công khai cũng không nên chứa secret, stack trace, biến môi trường hoặc khóa. Che chi tiết lỗi là thực hành giảm rò dữ liệu, **không mâu thuẫn với việc công khai nguyên tắc và thuật toán bảo mật**.

## 15. Quy trình review kiến trúc theo open design

### Bước 1 — Nêu rõ mục tiêu bảo vệ

Cần bảo đảm bí mật dữ liệu, toàn vẹn, xác thực nguồn, chống phát lại hay quyền trên tài nguyên? Không ghi chung “mã hóa cho an toàn”.

### Bước 2 — Liệt kê các giá trị hệ thống đang coi là bí mật

Phân biệt secret thực sự với thuật toán, đường dẫn, định dạng request, mã nguồn frontend và tham số dễ đoán. Mỗi secret phải có người sở hữu và quy trình bảo vệ.

### Bước 3 — Giả định mọi thành phần không bí mật đã được biết

Nếu đối phương biết định dạng chữ ký và code client, cơ chế còn chặn được giả mạo không? Nếu biết một `jobId` hợp lệ, họ còn cần quyền trên job không?

### Bước 4 — Chọn cơ chế tiêu chuẩn cho đúng nhiệm vụ

Ưu tiên thuật toán và thư viện được duy trì, được đánh giá phù hợp; xác định mode, tham số, quy tắc nonce, khóa và cách xử lý lỗi. Không tự xây hệ mật để tránh phụ thuộc.

### Bước 5 — Thiết kế vòng đời secret

Nguồn sinh khóa, vị trí lưu, principal được dùng, phân tách môi trường, xoay vòng, thu hồi, backup và phương án khôi phục phải rõ ràng.

### Bước 6 — Gắn thêm ràng buộc nghiệp vụ

Mã xác thực hợp lệ không tự thay thế quyền theo tenant, lớp và trạng thái job. Chỉ những thao tác được cấp quyền mới đi tới dữ liệu nhạy cảm.

### Bước 7 — Kiểm thử trong trạng thái bình thường và khi lỗi

Thử chữ ký sai, body bị thay đổi, khóa sai, replay, khóa hết hạn, quyền bị thu hồi, KMS lỗi và dữ liệu ngoài tenant. Kiểm tra **tác dụng phụ**, không chỉ status HTTP.

### Bước 8 — Ghi nhận residual risk và quyết định vận hành

Nếu khóa đối tác bị chiếm, hệ thống sẽ phát hiện và thu hồi ra sao? Nếu quyền token còn hạn, khi thu hồi có cửa sổ nào? Có phương án cô lập hoặc chuyển khóa không?

## 16. Bài tập thực hành: đâu là bí mật cần bảo vệ?

Một nền tảng có các giải pháp sau:

1. Endpoint quản trị đặt tại `/x73j9/admin`; người biết URL có thể gọi mà không xác thực.
2. Bản ghi điểm được mã hóa bằng AES-GCM với khóa đặt trong source code frontend.
3. Webhook được ký HMAC-SHA-256, khóa sinh ngẫu nhiên và lưu ở secret manager; nhưng không có cơ chế chống phát lại.
4. Mật khẩu người dùng được băm bằng SHA-256 với một salt chung cố định.
5. Đối tác dùng Ed25519, giữ khóa riêng; server kiểm tra chữ ký bằng khóa công khai đã được xác thực và gắn với đối tác.

**Yêu cầu:** Với mỗi giải pháp, hãy phân biệt thuật toán, bí mật, điểm yếu, hậu quả và kiểm soát cần bổ sung. Giải thích trường hợp nào phù hợp open design nhưng vẫn thiếu điều kiện bảo mật khác.

### Gợi ý đối chiếu

| Giải pháp | Nhận định | Điều cần sửa hoặc kiểm chứng |
| --- | --- | --- |
| URL quản trị bí mật | Dựa vào obscurity, thiếu kiểm soát quyền | Xác thực, phân quyền và giới hạn đường truy cập; không dùng URL làm bằng chứng quyền |
| AES-GCM + khóa trong frontend | Thuật toán phù hợp một số mục tiêu, nhưng **khóa không còn bí mật** | Giữ khóa ở phía có thẩm quyền; thiết kế quyền sử dụng khóa, nonce, xử lý tag và mục tiêu bảo vệ |
| HMAC + khóa quản lý tốt | Phù hợp open design, nhưng thiếu chống replay | Thêm event ID/idempotency, timestamp, xác minh job/tenant và trạng thái |
| SHA-256 + salt chung | Hash nhanh và salt dùng chung không đáp ứng tốt lưu mật khẩu | Dùng KDF chuyên cho mật khẩu như Argon2id với salt riêng và tham số phù hợp |
| Ed25519 + khóa công khai đáng tin | Phù hợp mô hình chữ ký bất đối xứng | Xác minh chính xác nội dung ký, khóa của đối tác, thời hạn và điều kiện nghiệp vụ |

### Câu hỏi mở rộng

Nếu dịch vụ ký webhook bị xâm nhập nhưng khóa không thể trích xuất khỏi KMS, hệ thống đã an toàn tuyệt đối chưa?

**Gợi ý:** Chưa. Tùy quyền của workload, kẻ tấn công có thể yêu cầu KMS **thực hiện thao tác ký**. Cần hạn chế quyền gọi, số lượng/thời gian sử dụng và phạm vi thao tác; theo dõi hoạt động bất thường và bảo vệ điều kiện nghiệp vụ. Khả năng không trích xuất khóa chỉ giảm một số đường rủi ro.

## 17. Checklist trước khi triển khai

- [ ] Có định nghĩa chính xác mục tiêu: bí mật, toàn vẹn, xác thực nguồn, chống phát lại hay phân quyền?
- [ ] Thiết kế có còn an toàn khi đối phương biết thuật toán, code client và định dạng thông điệp?
- [ ] Có cơ chế nào chỉ dựa vào tên URL, obfuscation hoặc công thức tự chế để cấp quyền?
- [ ] Thuật toán, mode và thư viện có phù hợp mục tiêu và được đánh giá/duy trì?
- [ ] Phân biệt khóa bí mật, khóa công khai, nonce, salt, pepper và bearer token đúng vai trò?
- [ ] Khóa được sinh từ nguồn ngẫu nhiên phù hợp và có kích thước/cấu hình hợp lệ?
- [ ] Secret không nằm trong mã nguồn, frontend, log hoặc tài liệu chia sẻ ngoài phạm vi?
- [ ] Có phân tách khóa theo mục đích, môi trường và đối tác/tenant khi cần?
- [ ] Quyền dùng khóa hoặc dịch vụ KMS được giới hạn theo least privilege?
- [ ] Có quy trình xoay vòng, thu hồi, giám sát và xử lý tình huống lộ khóa?
- [ ] Mã xác thực/chữ ký có gắn với đúng đối tượng, raw message, danh tính nguồn và bối cảnh?
- [ ] Có kiểm soát chống phát lại và idempotency cho thao tác nhạy cảm?
- [ ] Kết quả hợp lệ về mặt mật mã có tiếp tục được kiểm tra quyền nghiệp vụ/tenant?
- [ ] Thiếu khóa, chữ ký sai hoặc phụ thuộc lỗi có mặc định từ chối thay vì mở quyền?
- [ ] Có kiểm thử tamper, sai khóa, hết hạn, quyền bị thu hồi và tác dụng phụ khi từ chối?
- [ ] Rủi ro còn lại được ghi nhận và có người chịu trách nhiệm xử lý?

## 18. Điểm cần ghi nhớ

**Secret key khác với secret algorithm**: thuật toán là **cách xử lý có thể được công khai và kiểm chứng**; khóa là **bí mật cụ thể phải được sinh, bảo vệ, cấp quyền, xoay vòng và thu hồi đúng cách**. Thiết kế theo open design không dựa vào việc giấu công thức, đường dẫn hay mã nguồn để thay cho cơ chế bảo mật thật. Thay vào đó, dùng cơ chế được đánh giá phù hợp, bảo vệ khóa và quyền sử dụng khóa, kiểm tra dữ liệu cùng chính sách nghiệp vụ ở đúng ranh giới tin cậy, và giữ hành vi an toàn khi phụ thuộc lỗi. Nhờ vậy hệ thống có thể được xem xét, thử nghiệm và bảo trì mà không cần coi **sự thiếu hiểu biết của người tấn công** là lớp bảo vệ chính.
