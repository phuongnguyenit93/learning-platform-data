# Hash nhanh và hash chậm: chọn đúng hàm cho đúng mục đích

## 1. Vấn đề: cùng gọi là “hash”, nhưng mục tiêu bảo mật khác nhau

Trong chủ đề **Hash function và KDF**, hai khái niệm thường bị nhầm lẫn là **hàm băm mật mã nhanh** (*fast cryptographic hash*) và **hàm băm mật khẩu có chủ đích tốn tài nguyên** (*password hashing function*). Sự khác biệt này quyết định liệu một bản sao cơ sở dữ liệu chứa hash bị đánh cắp có khiến mật khẩu của hàng loạt người dùng bị dò đoán dễ dàng hay không.

Một hàm băm mật mã như **SHA-256, SHA-3 hoặc BLAKE2/BLAKE3** được thiết kế để tính digest hiệu quả trên dữ liệu. Khả năng chạy nhanh là ưu điểm khi kiểm tra tính toàn vẹn, xây dựng giao thức hoặc xử lý lượng dữ liệu lớn. Nhưng mật khẩu do con người chọn thường có phân phối không đều: nhiều mật khẩu nằm trong danh sách phổ biến và dễ đoán. Nếu hệ thống lưu `SHA256(password)`, kẻ tấn công có bản sao hash có thể tính một số lượng lớn ứng viên mà không qua máy chủ đăng nhập.

Ngược lại, **Argon2id, scrypt, bcrypt và PBKDF2** được sử dụng để tăng chi phí của mỗi lần kiểm tra mật khẩu. Chi phí này làm việc dò đoán ngoại tuyến đắt hơn. Chúng không “làm mật khẩu ngẫu nhiên hơn”; chúng thay đổi **số phỏng đoán có thể kiểm tra với một ngân sách phần cứng, thời gian và điện năng nhất định**.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, việc phân biệt hai họ công cụ này là nền tảng để lưu và xác minh mật khẩu an toàn, dùng **salt**, hiệu chỉnh **chi phí tính toán**, nâng cấp hash cũ và bảo vệ luồng đăng nhập. Mật khẩu không nên được lưu ở dạng rõ hoặc dưới dạng mã hóa có thể giải mã để so sánh về sau.

Sau bài học, bạn sẽ có thể:

- Giải thích tại sao một hash mật mã mạnh và nhanh vẫn **không phù hợp** để lưu mật khẩu trực tiếp.
- Phân biệt mục tiêu của hash nhanh, password hashing, KDF chung, HMAC và mã hóa.
- So sánh Argon2id, scrypt, bcrypt và PBKDF2 theo chi phí CPU, bộ nhớ và tương thích.
- Thiết kế định dạng lưu hash có salt và tham số chi phí, xác minh đúng và nâng cấp hash khi cần.
- Phân tích đánh đổi bảo mật–hiệu năng trước dò đoán ngoại tuyến và nguy cơ quá tải luồng đăng nhập.

## 2. “Nhanh” và “chậm” được hiểu như thế nào?

### 2.1. Hash nhanh

**Hàm băm mật mã** chuyển thông điệp đầu vào có độ dài bất kỳ thành một digest có độ dài xác định. Với một đầu vào và một thuật toán, kết quả được xác định. Một hàm băm được thiết kế tốt có các tính chất như khó tìm đầu vào từ digest (*preimage resistance*) và khó tìm hai đầu vào khác nhau có cùng digest (*collision resistance*). Những tính chất này **không đồng nghĩa** với việc người dùng không thể đoán được một mật khẩu yếu.

Một số mục đích đúng của hash nhanh:

- Tạo dấu kiểm tra tính toàn vẹn hoặc định danh theo nội dung, trong hệ thống có biện pháp phù hợp để xác thực nguồn dữ liệu.
- Làm thành phần của các cấu trúc mật mã và giao thức đã được thiết kế cẩn thận.
- Kết hợp với khóa bí mật trong **HMAC** để xác thực tính toàn vẹn và nguồn gốc thông điệp.
- Xử lý lượng dữ liệu lớn, khi hiệu suất cao là yêu cầu chính.

**Không nên dùng** `SHA256(password)`, `SHA512(password)` hoặc `SHA256(salt || password)` trực tiếp làm bản ghi xác minh mật khẩu. Dù có salt riêng, SHA-256 vẫn được thiết kế để tính nhanh, nên mỗi phỏng đoán ngoại tuyến tương đối rẻ.

> **Hash nhanh không phải “hash yếu” về mặt mật mã.** Nó chỉ là **công cụ không phù hợp** cho bài toán mật khẩu có entropy thấp và nguy cơ dò đoán bằng nhiều phỏng đoán.

### 2.2. Hash chậm cho mật khẩu

**Password hashing** đưa mật khẩu qua một thuật toán có chi phí được cấu hình để mỗi lần tính hoặc xác minh tương đối tốn tài nguyên, trong giới hạn dịch vụ vẫn vận hành được. Kết quả thường được lưu cùng:

1. Tên và phiên bản thuật toán.
2. Tham số chi phí (số lượt, dung lượng bộ nhớ, mức song song...).
3. **Salt ngẫu nhiên và riêng cho mỗi lần tạo hash**.
4. Digest kết quả.

Khi người dùng đăng nhập, ứng dụng gọi **hàm verify của thư viện** với mật khẩu vừa nhận và chuỗi hash đã lưu. Thư viện lấy đúng salt/tham số từ bản ghi để kiểm tra. Ứng dụng không cần biết hoặc giải mã mật khẩu cũ.

### 2.3. “Chậm” còn có nghĩa là chiếm bộ nhớ

Không phải mọi cơ chế password hashing đều tốn tài nguyên theo cùng một cách.

- Một cơ chế **CPU-hard** tăng công việc tính toán, ví dụ nhiều vòng lặp. PBKDF2 tiêu biểu cho cách này; bcrypt dùng work factor để tăng chi phí tính.
- Một cơ chế **memory-hard** buộc phép tính sử dụng một lượng bộ nhớ đáng kể, khiến việc triển khai hàng loạt phép thử song song trên phần cứng chuyên dụng trở nên tốn kém hơn. **Argon2id và scrypt** thuộc nhóm này.

**Memory-hard** không có nghĩa là chống được mọi kiểu phần cứng hoặc không thể chạy song song; nó bổ sung chiều chi phí bộ nhớ bên cạnh thời gian tính. Tham số quá thấp, bất kể thuật toán nào, đều có thể khiến việc dò đoán vẫn rẻ.

## 3. Mô hình đe dọa: khi cơ sở dữ liệu hash bị lộ

Giả sử ứng dụng A lưu một bảng gồm `user_id` và `password_hash`. Kẻ tấn công khai thác lỗi quyền truy cập và tải được bản sao bảng đó. Họ không cần gửi request tới API đăng nhập để thử mật khẩu: họ có thể tính các phỏng đoán **ngoại tuyến**, so kết quả với hash đã lấy.

```mermaid
flowchart TD
    U["Người dùng đặt mật khẩu"]
    HF["Tạo hash có salt và cost"]
    DB[("Kho password_hash")]
    LEAK["Bản sao hash bị đánh cắp"]
    DICT["Các ứng viên mật khẩu dễ đoán"]
    VERIFY["Tính lại theo thuật toán, salt, cost"]
    MATCH{"Digest trùng?"}
    MISS["Chưa tìm thấy mật khẩu"]
    HIT["Tìm được mật khẩu ứng viên"]

    U --> HF --> DB
    DB --> LEAK
    LEAK --> VERIFY
    DICT --> VERIFY
    VERIFY --> MATCH
    MATCH -- "Không" --> MISS
    MATCH -- "Có" --> HIT
```

Nếu `password_hash = SHA256(password)`, mọi người có cùng mật khẩu sẽ có cùng digest. Kẻ tấn công có thể tận dụng các phép tính được chuẩn bị trước và thử rất nhanh trên nhiều bản ghi.

Nếu `password_hash = SHA256(salt || password)` với **salt ngẫu nhiên khác nhau**, hai mật khẩu giống nhau thường có digest khác nhau; điều đó chống bảng tra cứu hash được tạo sẵn hoặc dùng chung trên nhiều bản ghi. Nhưng **mỗi phép tính SHA-256 vẫn nhanh**, nên các mật khẩu yếu vẫn có nguy cơ bị đoán.

Nếu `password_hash` được tạo bằng **Argon2id hoặc password KDF phù hợp**, mỗi ứng viên yêu cầu thêm thời gian và, tùy thuật toán, bộ nhớ. Đây mới là lớp thiết kế để làm tăng chi phí thử mật khẩu ngoại tuyến.

### Phân biệt với tấn công trực tuyến

| Thuộc tính | Dò hash ngoại tuyến | Đoán mật khẩu trực tuyến |
|---|---|---|
| Kẻ tấn công tiếp cận | Bản sao hash, salt, tham số | API/trang đăng nhập |
| Ai thực hiện phép xác minh? | Máy của kẻ tấn công | Máy chủ của ứng dụng |
| Rate limiting và khóa tạm tài khoản | Không ngăn được các lần tính trên bản sao hash | Có thể giới hạn yêu cầu xác minh |
| Vai trò của password hashing chậm | Tăng chi phí của đối thủ theo mỗi phỏng đoán | Cần để bảo vệ DB, nhưng cũng tiêu tốn tài nguyên máy chủ |
| Rủi ro điển hình | Mật khẩu yếu bị dò ra mà ứng dụng khó nhìn thấy | Đăng nhập trái phép, thử hàng loạt, gây quá tải KDF |

Mật khẩu đã lộ từ dịch vụ khác vẫn có thể được sử dụng trong **credential stuffing**: kẻ tấn công thử đúng cặp đăng nhập tại ứng dụng A. Một KDF mạnh không tự phân biệt người chủ tài khoản với người biết đúng mật khẩu. Vì vậy cần **MFA/passkey, giới hạn tốc độ và phát hiện rủi ro** song song.

## 4. Khả năng chống va chạm không giải quyết bài toán mật khẩu yếu

Nhiều người lập luận: “SHA-256 có digest 256 bit nên không ai tìm được mật khẩu”. Lập luận này nhầm giữa **không gian digest** và **không gian mật khẩu mà người dùng thực sự chọn**.

Giả sử người dùng chỉ chọn trong một nhóm mật khẩu rất phổ biến. Kẻ tấn công không cần tìm một tiền ảnh ngẫu nhiên bất kỳ của digest 256 bit; họ chỉ cần lần lượt thử các **ứng viên mật khẩu có xác suất cao** và xem digest có trùng không.

Một vài khái niệm cần tách biệt:

| Khái niệm | Câu hỏi nó trả lời | Liên hệ với lưu mật khẩu |
|---|---|---|
| Preimage resistance | Từ digest, có thể tìm đầu vào bất kỳ tạo ra digest này dễ dàng không? | Không cứu được mật khẩu trong danh sách ứng viên nhỏ |
| Collision resistance | Có thể tìm hai thông điệp bất kỳ khác nhau cho cùng digest không? | Quan trọng trong nhiều giao thức, nhưng không phải thước đo chính cho việc đoán một mật khẩu |
| Entropy của nguồn mật khẩu | Người dùng có bao nhiêu lựa chọn thực sự khó dự đoán? | Mật khẩu có cấu trúc quen thuộc thường có entropy hiệu dụng thấp |
| Guessability | Ứng viên đúng có khả năng được thử ở vị trí thứ mấy? | Quyết định mức độ dễ bị đánh trúng trong ngân sách thử |
| Cost mỗi lần kiểm tra | Đối thủ cần bao nhiêu tài nguyên cho một ứng viên? | Password KDF làm tăng giá thành mỗi phỏng đoán |

Không thể gán trực tiếp **256 bit entropy** cho một mật khẩu chỉ vì digest SHA-256 dài 256 bit. Bảo mật phụ thuộc phân phối mật khẩu đầu vào và chi phí kiểm tra phỏng đoán.

## 5. KDF là gì, và vì sao không phải KDF nào cũng là password KDF?

**Key Derivation Function (KDF)** là hàm dùng để sinh vật liệu khóa từ đầu vào và ngữ cảnh phù hợp. Thuật ngữ KDF rộng hơn password hashing.

Ví dụ:

- **HKDF** thường được dùng để sinh các khóa con từ vật liệu khóa đã có entropy phù hợp, tách miền sử dụng khóa theo ngữ cảnh. HKDF được thiết kế hiệu quả; **không dùng HKDF đơn lẻ để thay password hashing**.
- **PBKDF2** được thiết kế để dẫn xuất khóa từ mật khẩu bằng nhiều vòng lặp; có thể dùng để lưu và xác minh mật khẩu khi cấu hình thích hợp.
- **scrypt** và **Argon2id** tạo đầu ra từ mật khẩu với bộ nhớ và thời gian tính có thể điều chỉnh; phù hợp cho lưu mật khẩu khi được triển khai đúng.
- **bcrypt** là password hashing function được dùng rộng rãi, với work factor và định dạng hash cụ thể; thường được xếp chung nhóm password KDF trong bài toán lưu mật khẩu.

Nếu mục đích là **xác minh mật khẩu**, thông thường chỉ cần lưu **chuỗi hash** do thư viện password hashing trả về. Nếu mục đích là **mã hóa dữ liệu từ một mật khẩu**, phải thiết kế thêm việc dẫn xuất khóa, sử dụng mã hóa có xác thực (AEAD), quản lý nonce và phục hồi khóa. Đó là bài toán khác; không thể dùng “hash chậm” bất kỳ rồi coi toàn bộ cơ chế mã hóa đã an toàn.

**Hashing không phải encryption:** không có khóa giải mã để tìm lại mật khẩu từ hash. Mã hóa có thể đảo ngược bằng khóa phù hợp, nên lưu mật khẩu dưới dạng `encrypt(password)` tạo rủi ro khi khóa giải mã bị lộ.

## 6. So sánh Argon2id, scrypt, bcrypt và PBKDF2

| Thuật toán | Thành phần chi phí chính | Đặc tính | Lựa chọn và hạn chế |
|---|---|---|---|
| **Argon2id** | `memory_cost`, `time_cost`, `parallelism` | Memory-hard, có khả năng điều chỉnh cả bộ nhớ lẫn thời gian | Thường ưu tiên cho hệ thống mới nếu thư viện và hạ tầng hỗ trợ; phải định mức RAM/CPU đồng thời |
| **scrypt** | Các tham số `N`, `r`, `p` theo API/định dạng | Memory-hard, chi phí bộ nhớ đáng kể | Phù hợp khi cần memory-hard và Argon2id chưa khả dụng; hiệu chỉnh bộ nhớ kỹ |
| **bcrypt** | `cost` / work factor | Chi phí tăng mạnh theo work factor; có hệ sinh thái triển khai lâu đời | Dùng tốt trong nhiều hệ thống hiện hữu, nhưng cần xử lý giới hạn chiều dài đầu vào và di trú |
| **PBKDF2** | Số vòng lặp, PRF/HMAC đã chọn | Tăng công việc CPU; khả năng tương thích/điều kiện kiểm định tốt trong một số hệ thống | Cần số vòng lặp phù hợp; không memory-hard theo cách của Argon2id/scrypt |

### 6.1. Argon2id

Argon2 có các biến thể; **Argon2id** được thiết kế kết hợp các đặc tính phù hợp cho nhiều ứng dụng password hashing. Một phép tính cần **bộ nhớ được cấu hình** và một số lượt xử lý. Tăng tham số không chỉ làm phép verify chậm hơn mà còn thay đổi tài nguyên máy chủ cần để xử lý nhiều người đăng nhập cùng lúc.

Cần phân biệt:

- `memory_cost`: dung lượng bộ nhớ dành cho phép tính, thường do thư viện diễn giải theo KiB.
- `time_cost`: số lượt xử lý theo thuật toán.
- `parallelism`: mức độ song song của thuật toán; không đơn giản là “số người dùng đồng thời” của server.

**Không lấy một bộ tham số từ bài ví dụ rồi áp dụng máy móc.** Phải benchmark trên hạ tầng thực tế, đối chiếu hướng dẫn hiện hành và đánh giá nguy cơ quá tải.

### 6.2. scrypt

scrypt tạo chi phí thời gian–bộ nhớ và có thể cản hiệu quả sử dụng phần cứng chuyên dụng khi thử nhiều mật khẩu. Tham số `N`, `r`, `p` phối hợp quyết định công việc và yêu cầu bộ nhớ; không nên chỉnh riêng một tham số mà bỏ qua tổng mức sử dụng tài nguyên. Một số thư viện dùng tên tham số khác hoặc giới hạn bộ nhớ riêng, nên phải đọc tài liệu API đang dùng.

### 6.3. bcrypt

bcrypt có work factor `cost`, thường được biểu diễn theo cơ chế tăng gần gấp đôi công việc khi tăng một đơn vị cost. Điểm cần chú ý là **nhiều triển khai chỉ xét tối đa 72 byte của mật khẩu**. Đây là byte, không phải ký tự Unicode. Hai chuỗi khác nhau sau giới hạn có thể bị xử lý như cùng đầu vào nếu thư viện cắt ngầm.

Khi dùng bcrypt, cần xác định cách thư viện xử lý mật khẩu dài, encoding Unicode và phiên bản định dạng; không tự thêm bước `SHA256(password)` trước bcrypt nếu chưa có thiết kế và đánh giá chặt chẽ. Có thể ưu tiên thuật toán khác nếu yêu cầu sản phẩm gồm passphrase rất dài mà thư viện bcrypt không đáp ứng tốt.

### 6.4. PBKDF2

PBKDF2 lặp lại một hàm giả ngẫu nhiên như **HMAC-SHA-256** nhiều lần với salt và tham số vòng lặp. Số vòng lặp càng lớn thì mỗi phép đoán càng tốn CPU. So với thuật toán memory-hard, khả năng chống phần cứng song song chuyên dụng của PBKDF2 có những giới hạn khác. Tuy nhiên PBKDF2 vẫn có vai trò trong môi trường có yêu cầu tương thích hoặc tiêu chuẩn/kiểm định cụ thể.

Nếu có yêu cầu tuân thủ, cần xác nhận **toàn bộ** tổ hợp thư viện, phiên bản, cách cấu hình và phạm vi kiểm định. Chỉ việc sử dụng tên “PBKDF2” không tự động bảo đảm tuân thủ.

## 7. Salt, pepper và các trường cần lưu

### 7.1. Salt: công khai nhưng phải ngẫu nhiên và riêng

**Salt** là chuỗi byte ngẫu nhiên được tạo bằng bộ sinh ngẫu nhiên mật mã (CSPRNG), thường do thư viện password hashing quản lý. Mỗi lần tạo hash mới — khi đăng ký, đổi mật khẩu hoặc nâng cấp hash — cần có **salt mới**, riêng cho bản ghi đó.

Salt giúp:

- Hai người có cùng mật khẩu thường lưu hai hash khác nhau.
- Hạn chế bảng tra cứu digest được tính sẵn áp dụng cho hàng loạt tài khoản.
- Buộc kẻ tấn công tính toán đối với salt cụ thể của các bản ghi bị lộ.

Salt **không**:

- Giấu mật khẩu yếu hoặc tăng entropy của mật khẩu do người dùng chọn.
- Tự làm SHA-256 thành password KDF chậm.
- Cần được cất ở nơi bí mật bên ngoài cơ sở dữ liệu.

Dùng salt với kích thước và định dạng được thư viện khuyến nghị; 16 byte ngẫu nhiên là ví dụ thường gặp nhưng không phải quy tắc áp dụng cho mọi thuật toán. Không dùng email, ngày tháng, tên người dùng hay một chuỗi cấu hình chung làm salt.

### 7.2. Pepper: lớp bí mật tùy chọn

**Pepper** là một bí mật phía máy chủ, thường lưu **ngoài DB chứa hash**, ví dụ trong kho bí mật/KMS/HSM theo thiết kế hệ thống. Pepper có thể giảm tác hại nếu kẻ tấn công chỉ có bản sao DB mà không có quyền truy cập bí mật này.

Pepper **không thay thế** salt hoặc KDF có cost phù hợp. Nếu pepper bị lộ cùng DB, lớp bảo vệ bổ sung có thể mất tác dụng. Việc xoay pepper cũng khó vì hệ thống không giữ mật khẩu rõ để hash lại mọi bản ghi; có thể cần giai đoạn chuyển đổi sau đăng nhập hợp lệ hoặc đặt lại mật khẩu.

Cách kết hợp pepper cần dựa trên cơ chế mật mã đã được đánh giá; không tự nối chuỗi bí mật vào mật khẩu rồi coi đó là thiết kế chuẩn.

### 7.3. Lưu định dạng đủ tự mô tả

Một mẫu **minh họa** của Argon2id theo định dạng PHC là:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<digest-encoded>
```

Trong mẫu này, `m=65536` tương đương 64 MiB nếu thư viện biểu diễn đơn vị KiB; `t=3` là tham số thời gian và `p=1` là tham số song song. Những giá trị đó **chỉ để minh họa cú pháp**, không phải ngưỡng cấu hình được khuyến nghị bất biến. Các phần `<...>` là chỗ trống biểu diễn chuỗi đã mã hóa, không phải dữ liệu hash hợp lệ.

Một thiết kế lưu trữ đơn giản:

```sql
CREATE TABLE user_credentials (
    user_id         BIGINT PRIMARY KEY,
    password_hash   TEXT NOT NULL,
    password_set_at TIMESTAMP NOT NULL
);
```

Trường `password_hash` cần giữ **nguyên vẹn chuỗi do thư viện trả về**, tránh cắt bớt vì giới hạn độ dài. Không thêm `plaintext_password` hoặc `encrypted_password` để dùng về sau. Có thể có metadata chính sách và phiên bản riêng, nhưng chúng không được làm thay đổi cấu trúc hash một cách tự chế.

## 8. Kinh tế học của một lần đoán: không có “con số thời gian phá” chung

Cho `K` là số ứng viên kẻ tấn công dự định thử và `R` là tốc độ xử lý hiệu dụng (ứng viên/giây) đối với **một bản ghi hash và một cấu hình cụ thể**. Trong mô hình đơn giản:

```text
T ≈ K / R
```

Đây không phải dự đoán thời gian thực tế: `R` thay đổi theo CPU/GPU hoặc phần cứng chuyên dụng, các tham số KDF, tài nguyên bộ nhớ, số tác vụ song song, mức tối ưu hóa và chiến lược thử. Nếu nhiều bản ghi có salt khác nhau, chi phí thử trên từng bản ghi cũng phải được tính.

**Ví dụ thuần giả định** để thấy ý nghĩa của chi phí, không phải benchmark phần cứng:

| Điều kiện giả định | K = 100.000 ứng viên | Ý nghĩa |
|---|---:|---|
| Mỗi giây kiểm tra 50.000 ứng viên | Khoảng 2 giây | Khi mỗi phép tính rẻ, một từ điển lớn có thể được thử nhanh |
| Mỗi giây kiểm tra 20 ứng viên | Khoảng 5.000 giây (~83 phút) | Chi phí mỗi phép tính cao làm giảm số ứng viên trong cùng ngân sách |

Số lượng trên chỉ minh họa `T = K/R`. **Không suy ra** một tốc độ cố định cho SHA-256, bcrypt, scrypt, Argon2id hoặc PBKDF2 từ bảng này. Kẻ tấn công có thể có nhiều thiết bị; mật khẩu nằm ở các vị trí rất khác nhau trong thứ tự đoán; và thành công có thể xảy ra trước khi thử hết `K` ứng viên.

### Trên máy chủ, chi phí cũng là nguồn rủi ro

Một cách bảo vệ hữu ích cho dữ liệu hash có thể tạo áp lực lên khả năng phục vụ trực tuyến. Giả sử mỗi phép verify Argon2id có `memory_cost = 64 MiB`. Nếu ứng dụng cho phép **64 phép verify thực sự chạy đồng thời**, riêng ngân sách bộ nhớ lý thuyết dành cho các phép tính đó có thể xấp xỉ:

```text
64 phép × 64 MiB/phép = 4.096 MiB = 4 GiB
```

Con số này chưa tính bộ nhớ ứng dụng, hệ điều hành, các buffer hoặc overhead khác. Trong tình huống tấn công tạo nhiều yêu cầu đăng nhập sai, nếu không có kiểm soát sớm và giới hạn đồng thời, dịch vụ có thể tự làm cạn RAM hoặc CPU.

**Mục tiêu thiết kế** là tăng chi phí thử ngoại tuyến của đối thủ nhưng giữ được trải nghiệm người dùng và khả năng chịu tải. Cần đo độ trễ, CPU, RAM, thông lượng verify và tỷ lệ lỗi trên hạ tầng thực, rồi chọn cấu hình có ngân sách tài nguyên phù hợp.

## 9. Quy trình lưu và xác minh mật khẩu đúng

```mermaid
sequenceDiagram
    participant User as Người dùng
    participant Auth as Dịch vụ xác thực
    participant PH as Thư viện password hashing
    participant DB as Kho credential

    Note over User,DB: Đăng ký hoặc đổi mật khẩu
    User->>Auth: Gửi mật khẩu qua kết nối an toàn
    Auth->>Auth: Kiểm tra chính sách mật khẩu
    Auth->>PH: hash(password) với cost hiện hành
    PH-->>Auth: Chuỗi hash (algorithm, cost, salt, digest)
    Auth->>DB: Lưu password_hash

    Note over User,DB: Đăng nhập
    User->>Auth: Gửi mật khẩu
    Auth->>Auth: Kiểm tra chống lạm dụng sớm
    Auth->>DB: Lấy chuỗi hash của tài khoản
    DB-->>Auth: password_hash
    Auth->>PH: verify(storedHash, candidatePassword)
    PH-->>Auth: Khớp hoặc không khớp
    alt Mật khẩu khớp
        Auth->>Auth: Kiểm tra MFA/rủi ro/trạng thái tài khoản
        Auth-->>User: Cấp phiên khi xác thực hoàn tất
    else Không khớp
        Auth-->>User: Thông báo lỗi chung
    end
```

Nguyên tắc cài đặt:

1. **Tạo hash:** sử dụng thư viện được bảo trì để sinh salt và đóng gói thuật toán/tham số. Mật khẩu thô tồn tại trong bộ nhớ chỉ trong phạm vi cần thiết, không chuyển vào log, analytics, queue hoặc bản sao lưu.
2. **Xác minh:** gọi `verify(candidatePassword, storedHash)`; thư viện xử lý đúng salt và tham số lưu trong bản ghi. Không sinh salt mới rồi so sánh hai chuỗi hash.
3. **Lỗi xác thực:** phản hồi công khai không nên tiết lộ tài khoản tồn tại hay không. Có thể dùng **dummy hash** ở một số đường xử lý để giảm khác biệt thời gian, kết hợp giới hạn tổng chi phí KDF.
4. **Chống lạm dụng:** áp dụng giới hạn theo tài khoản/nguồn/tổng hệ thống và giới hạn tác vụ verify đồng thời để giảm nguy cơ credential stuffing, brute force trực tuyến và DoS.
5. **Xác thực bổ sung:** việc hash đúng chỉ chứng minh mật khẩu khớp. Cấp phiên đầy đủ sau MFA/passkey/risk checks theo chính sách ứng dụng.
6. **Mật khẩu thay đổi:** tạo hash mới với salt mới, thu hồi hoặc đánh giá phiên cũ và bảo vệ luồng khôi phục tài khoản theo mô hình rủi ro.

### Mã minh họa với Python: hash nhanh cho dữ liệu, Argon2id cho mật khẩu

Đoạn mã này phân biệt hai **mục đích sử dụng**; không dùng `hashlib.sha256` để lưu mật khẩu. Package cho phần mật khẩu là `argon2-cffi`.

```python
import hashlib
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError, VerificationError

# SHA-256: minh họa digest nhanh của nội dung không bí mật.
data = b"content-to-check"
content_digest = hashlib.sha256(data).hexdigest()
assert len(content_digest) == 64  # 64 ký tự hex cho 256 bit

# Argon2id: ví dụ password hashing; tham số chỉ để minh họa.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=64 * 1024,  # đơn vị KiB: 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

def create_hash(password: str) -> str:
    # Salt mới do thư viện sinh và lưu trong chuỗi hash.
    return hasher.hash(password)

def verify_hash(password: str, stored_hash: str) -> bool:
    try:
        return hasher.verify(stored_hash, password)
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError):
        # Ứng dụng thật cần ghi nhận lỗi kỹ thuật bằng telemetry an toàn.
        return False

stored_hash = create_hash("cum-tu-minh-hoa")
assert verify_hash("cum-tu-minh-hoa", stored_hash)
assert not verify_hash("khong-dung", stored_hash)
```

Trong một hệ thống thực, không được để một giá trị minh họa trở thành mật khẩu production. **Tham số Argon2id trong ví dụ không phải khuyến nghị cấu hình phổ quát**; phải điều chỉnh bằng benchmark và tài liệu thư viện/tiêu chuẩn hiện hành. Khi tích hợp, còn cần giao dịch DB, xử lý lỗi hash hỏng hoặc định dạng không được hỗ trợ, đánh giá chi phí của dummy hash, giới hạn đồng thời, bảo vệ đầu vào và cơ chế MFA.

**Điểm khác biệt trong code:** `hashlib.sha256(data)` tạo digest để sử dụng trong bài toán dữ liệu; `hasher.hash(password)` tạo **bản ghi password hashing** với cost và salt; `hasher.verify(stored_hash, password)` xác minh theo đúng định dạng đã lưu.

## 10. Nâng cấp hash cũ và tham số theo thời gian

Giả sử một ứng dụng trước đây lưu bcrypt với work factor thấp và giờ chuyển sang Argon2id. Không có cách tổng quát để biến `bcrypt(password)` thành một hash Argon2id **tương đương với việc tính từ chính mật khẩu** chỉ bằng cách xử lý chuỗi digest cũ.

Phương pháp thông thường:

1. Ở bước đăng nhập, nhận mật khẩu và xác định thuật toán/phương thức lưu cũ thông qua metadata được quản lý đáng tin cậy.
2. Xác minh bằng đúng thuật toán và tham số đã dùng để tạo bản ghi cũ.
3. Nếu mật khẩu đúng, kiểm tra trạng thái tài khoản và chính sách xác thực liên quan.
4. Dùng **mật khẩu vừa được nhập** để tạo hash mới bằng thuật toán/tham số hiện hành với salt mới.
5. Cập nhật có điều kiện (ví dụ chỉ thay nếu `password_hash` chưa bị đổi), để tránh ghi đè một lần thay mật khẩu đồng thời.
6. Với tài khoản không đăng nhập lâu hoặc hash quá yếu cần dừng hỗ trợ, dùng luồng **đặt lại mật khẩu an toàn**.

Nếu người dùng đăng nhập bằng đúng mật khẩu đã bị lộ, **chỉ nâng tham số KDF chưa giải quyết nguy cơ chiếm tài khoản**. Cần buộc chọn mật khẩu mới, đánh giá phiên đã cấp và áp dụng MFA/passkey tùy trường hợp.

Một bản dump cũ vẫn có **hash cũ với cost cũ**. Nâng cấp cấu hình hệ thống hiện tại không làm bản dump cũ trở nên an toàn hơn. Vì vậy phải xử lý rò rỉ như sự cố an ninh độc lập với kế hoạch nâng cấp.

### Kiểm soát tương thích trong di trú

- Giữ khả năng đọc đúng hash của phiên bản cũ trong thời gian chuyển tiếp có kiểm soát.
- Tránh viết mã tự nhận dạng thuật toán dựa vào mẫu tùy tiện mà không kiểm tra tính hợp lệ; ưu tiên cơ chế thư viện/adapter đã được kiểm thử.
- Không biến mật khẩu Unicode theo cách khác giữa quá trình tạo và xác minh hash; không `trim` hoặc cắt ngầm.
- Khi đổi thuật toán, đo lại chi phí trên hạ tầng thật và dự toán số tác vụ xác minh đồng thời.
- Thiết kế phương án khôi phục khi hash không hợp lệ, không ghi hash/mật khẩu nhạy cảm vào log vận hành.

## 11. Những lỗi thiết kế hay gặp

| Sai lầm | Vì sao nguy hiểm? | Cách khắc phục |
|---|---|---|
| “SHA-256 là hash mật mã nên đủ để lưu password” | Hàm chạy nhanh; đoán mật khẩu có xác suất cao vẫn rẻ | Dùng Argon2id/scrypt/bcrypt/PBKDF2 với cost đủ mạnh |
| “Thêm salt vào SHA-256 là biến nó thành hash chậm” | Salt chống tính sẵn và dùng chung kết quả, **không tăng chi phí SHA-256** | Kết hợp salt riêng **với password KDF** |
| “Hash ra 256 bit tức mật khẩu có 256 bit entropy” | Độ dài digest khác với entropy và guessability của mật khẩu | Đánh giá nguồn chọn mật khẩu và chống mật khẩu yếu |
| “Hash chậm chỉ cần nhiều vòng SHA tự viết” | Khó kiểm chứng thiết kế và không có tính chất của KDF chuẩn, nhất là memory-hard | Dùng thư viện chuyên dụng đã được đánh giá |
| “Tăng cost tối đa sẽ luôn tốt hơn” | Có thể làm cạn CPU/RAM, gây DoS và ảnh hưởng đăng nhập hợp lệ | Benchmark, giới hạn verify đồng thời, chọn cost phù hợp |
| “Mọi KDF đều thích hợp cho password” | HKDF và password KDF có giả định đầu vào/mục tiêu khác nhau | Chọn KDF theo threat model và đặc tính entropy đầu vào |
| “Lưu hash là đủ, không cần MFA hay bảo vệ API” | Mật khẩu đúng có thể bị lộ hoặc đoán trực tuyến | Kết hợp MFA/passkey, anti-abuse và quản lý phiên |
| “Hash thêm digest cũ bằng Argon2id là xong di trú” | Không khôi phục entropy mật khẩu hoặc xóa nguy cơ từ dữ liệu cũ bị lộ | Rehash sau xác minh mật khẩu thật; reset khi cần |
| “Salt phải giấu kỹ bên ngoài DB” | Nhầm salt với pepper; có thể tạo hệ thống khó vận hành | Sinh salt ngẫu nhiên, lưu cùng hash; giữ pepper bí mật nếu dùng |

## 12. Tình huống thực hành: chọn cơ chế cho một hệ thống đăng nhập

Một nền tảng học trực tuyến có 200.000 tài khoản. Hệ thống cũ lưu `SHA256(salt || password)` với salt riêng của từng người dùng. Đội phát triển đề xuất ba phương án:

- **Phương án A:** tiếp tục SHA-256, tăng độ dài salt từ 16 byte lên 32 byte.
- **Phương án B:** chuyển bản ghi mới sang Argon2id, xác minh hash cũ khi người dùng đăng nhập, nâng cấp sau đăng nhập hợp lệ và mở luồng đổi mật khẩu khi cần.
- **Phương án C:** mã hóa cột `password_hash` hiện tại bằng khóa đối xứng do ứng dụng giữ, không đổi thuật toán hash.

**Đánh giá:**

Phương án **A** giữ ưu điểm salt riêng nhưng không xử lý vấn đề tốc độ phỏng đoán của SHA-256. Tăng salt vốn đã đủ ngẫu nhiên không khiến mỗi lần thử tốn nhiều CPU/RAM như password KDF.

Phương án **C** bổ sung một lớp bảo vệ dữ liệu trong một số tình huống truy cập DB không có khóa giải mã. Tuy nhiên, khi khóa bị lộ cùng ứng dụng hoặc khi bản sao hash cũ đã bị đánh cắp, mật khẩu vẫn có thể bị dò rất nhanh. Mã hóa DB không thay thế password hashing.

Phương án **B** là hướng nâng cấp phù hợp hơn về bảo vệ mật khẩu. Nó phải đi kèm benchmark Argon2id, quản lý tài nguyên KDF, giám sát số hash cũ, kế hoạch reset đối với tài khoản không hoạt động và xác minh rằng mọi đường đăng nhập đều sử dụng cùng chính sách chống lạm dụng.

**Bài tập vận hành:** giả sử benchmark trên hệ thống cho biết cost mới làm mỗi verify dùng 64 MiB. Nhóm vận hành muốn cho 128 phép verify chạy đồng thời trên một instance. Riêng phần bộ nhớ KDF cần khoảng **8 GiB** (128 × 64 MiB), chưa tính tiến trình và hệ điều hành. Hãy xác định ngân sách bộ nhớ có sẵn, độ trễ chấp nhận được, cơ chế giới hạn đồng thời và kế hoạch xử lý lưu lượng đăng nhập tăng đột biến. Không chọn 128 chỉ vì một phép verify đơn lẻ chạy thành công.

## 13. Checklist và câu hỏi tự kiểm tra

**Checklist cho lưu và xác minh mật khẩu:**

- [ ] Không dùng SHA-256, SHA-512, MD5 hoặc HMAC thuần làm bản ghi password hashing.
- [ ] Sử dụng thư viện password hashing đáng tin cậy; chọn Argon2id khi phù hợp hoặc scrypt/bcrypt/PBKDF2 theo ràng buộc hệ thống.
- [ ] Mỗi lần tạo hash có salt ngẫu nhiên mới; lưu đầy đủ algorithm, version, cost, salt và digest.
- [ ] Cost được benchmark trên hạ tầng thật, tính cả RAM/CPU và số verify đồng thời.
- [ ] Không ghi mật khẩu thô, token, OTP hoặc hash nguyên văn vào log/analytics.
- [ ] Đăng nhập dùng hàm `verify` của thư viện; kiểm tra MFA/rủi ro trước khi cấp phiên đầy đủ.
- [ ] Có rate limiting nhiều chiều và giới hạn tài nguyên cho KDF, bảo vệ cả endpoint cũ và khôi phục mật khẩu.
- [ ] Có lộ trình tăng cost/đổi thuật toán khi đăng nhập hợp lệ và phương án reset an toàn.
- [ ] Khi có nghi vấn lộ DB, đánh giá cả bản dump cũ và rủi ro người dùng tái sử dụng mật khẩu.

**Câu hỏi tự kiểm tra:**

1. Vì sao tính chống va chạm của SHA-256 không đủ làm mật khẩu “123456...” an toàn?
2. Khác biệt giữa `SHA256(salt || password)` và Argon2id có salt riêng nằm ở những chi phí nào?
3. Tại sao HKDF không thay thế Argon2id trong bài toán lưu mật khẩu?
4. Khi nào cần dùng PBKDF2 thay vì Argon2id, và phải xem xét ràng buộc gì?
5. Nếu tăng `memory_cost` của Argon2id, tác động lên tấn công ngoại tuyến và máy chủ đăng nhập khác nhau thế nào?
6. Vì sao không thể bảo vệ một bản dump cũ chỉ bằng cách tăng work factor hiện tại?
7. Salt khác gì pepper về vai trò, vị trí lưu và yêu cầu giữ bí mật?

**Kết luận:** hash nhanh là công cụ hữu ích cho nhiều bài toán mật mã, nhưng tốc độ cao của nó trở thành bất lợi khi đầu vào là mật khẩu dễ dự đoán. Để lưu mật khẩu, hãy dùng password KDF được thiết kế có chi phí điều chỉnh được, kèm salt riêng, định dạng tự mô tả và quy trình xác minh/nâng cấp đúng. Để bảo vệ tài khoản thực tế, kết hợp lớp lưu trữ đó với mật khẩu khó đoán, MFA/passkey, chống thử đăng nhập hàng loạt và kiểm soát tài nguyên.
