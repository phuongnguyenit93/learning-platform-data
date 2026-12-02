# Hàm băm mật mã, MAC, chữ ký số và các mục tiêu khác nhau

Một hệ thống học tập cần xác minh rằng tệp bài giảng tải về không bị sửa, một webhook thật sự đến từ dịch vụ đã đăng ký và một chứng chỉ hoàn thành khóa học được ký bởi tổ chức phát hành. Cả ba tình huống đều liên quan đến mật mã học, nhưng **không nên dùng cùng một công cụ cho mọi mục tiêu**.

**Hàm băm mật mã** tạo giá trị tóm tắt cố định hoặc có độ dài xác định từ dữ liệu, hỗ trợ phát hiện thay đổi khi giá trị băm kỳ vọng được lấy từ **nguồn đáng tin cậy**. **MAC (Message Authentication Code)** kiểm tra thông điệp bằng một **khóa bí mật chung**, giúp phát hiện sửa đổi và chứng minh thông điệp được tạo bởi một bên biết khóa. **Chữ ký số** sử dụng cơ chế khóa bất đối xứng: bên ký sở hữu **khóa riêng**, còn bên kiểm tra dùng **khóa công khai đáng tin cậy**. Chữ ký số tạo khả năng xác minh rộng rãi hơn MAC, nhưng cũng cần quản lý danh tính, khóa và phạm vi thông điệp được ký.

Vấn đề cốt lõi không phải công cụ nào tạo chuỗi ký tự “trông ngẫu nhiên” nhất. Vấn đề là phải xác định **mối đe dọa, mục tiêu bảo mật, ai giữ khóa, bên nào được phép kiểm chứng, và điều gì được coi là bằng chứng hợp lệ**.

Bài thuộc chương **An toàn thông tin** của **COMPUTER_SCIENCE_FUNDAMENTALS**. Nội dung xây dựng nền tảng khoa học máy tính thông qua biểu diễn thông tin dưới dạng byte, logic và thuật toán, xác suất/độ phức tạp, cấu trúc dữ liệu, hệ điều hành, mạng, cơ sở dữ liệu và những ứng dụng thực tế. Các ví dụ sử dụng Python và giao thức minh họa; mọi khóa xuất hiện trong ví dụ là **dữ liệu giả**, không dùng làm khóa thực.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **tính toàn vẹn (integrity), xác thực nguồn gốc (authenticity), tính bí mật (confidentiality)** và khả năng quy trách nhiệm.
2. Giải thích định nghĩa và tính chất của **cryptographic hash function**.
3. Phân biệt **preimage resistance**, **second-preimage resistance** và **collision resistance**.
4. Hiểu ước lượng độ khó \(2^n\) và hiệu ứng **birthday bound \(2^{n/2}\)** trong mô hình lý tưởng.
5. Biết khi nào dùng **SHA-256, SHA-3, SHA-512, BLAKE2**, và vì sao **MD5/SHA-1** không còn thích hợp cho các mục đích yêu cầu chống va chạm.
6. Phân biệt **checksum thông thường**, cryptographic hash và **keyed hash**.
7. Giải thích tại sao hash của tệp từ cùng trang bị xâm nhập **không xác thực được nhà phát hành**.
8. Hiểu **HMAC** và sự khác biệt giữa HMAC với việc ghép khóa rồi băm tùy tiện.
9. Biết cách tạo và xác minh HMAC bằng **hashlib, hmac và compare_digest** của Python.
10. Giải thích **shared-secret authentication**, giới hạn của MAC và vấn đề nhiều bên giữ cùng khóa.
11. Thiết kế biện pháp chống **replay attacks** bằng nonce, timestamp, counter, sequence number hoặc operation ID.
12. Biết cần xác thực **những byte nào**, thứ tự/cách chuẩn hóa header, body và request target.
13. Giải thích chữ ký số với **private key, public key, signing và verification**.
14. Phân biệt các họ chữ ký **Ed25519/EdDSA, ECDSA, RSA-PSS** và tác hại của dùng sai thuật toán hoặc randomness.
15. Hiểu vai trò của **certificate, PKI, trust anchor và key rotation**.
16. Phân biệt **chữ ký số, mã hóa bất đối xứng, mã hóa đối xứng và AEAD**.
17. Hiểu việc băm mật khẩu cần **password hashing/KDF chuyên dụng** như Argon2id thay vì SHA-256 đơn giản.
18. Phân tích các thiết kế có **manifest, Merkle tree, content address, artifact signing và authenticated updates**.
19. Nhận diện các lỗi **key substitution, downgrade, canonicalization mismatch, algorithm confusion, timing leak và key reuse**.
20. Áp dụng các cơ chế vào webhook, API, chứng nhận học tập, dữ liệu bền vững và phân phối phần mềm.

## 2. Bốn mục tiêu bảo mật thường bị nhầm

| Mục tiêu | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Toàn vẹn** | Dữ liệu có bị thay đổi ngoài ý muốn không? | Tệp bài giảng bị sửa một byte |
| **Xác thực nguồn gốc** | Dữ liệu có đến từ một bên được ủy quyền/biết khóa không? | Webhook từ đối tác hợp lệ |
| **Bí mật** | Bên không được phép có đọc được nội dung không? | Điểm thi riêng tư |
| **Chống chối bỏ/quy trách nhiệm** | Có đủ bằng chứng để gắn một hành động với chủ thể trong một mô hình pháp lý/vận hành không? | Tài liệu được ký bằng khóa thuộc tổ chức |

### 2.1. Integrity không tự là authentication

Nếu client có dữ liệu \(m\) và giá trị băm \(H(m)\), client có thể so sánh để phát hiện thay đổi **so với giá trị băm đã biết**. Nhưng nếu kẻ tấn công được sửa cả tệp lẫn hash mà client tin, phép so sánh vẫn qua.

### 2.2. Authentication không tự là confidentiality

Một HMAC hợp lệ có thể bảo vệ tính toàn vẹn/xác thực nguồn gốc nhưng **không giấu nội dung**. Một request ký số vẫn có thể được mọi người đọc nếu không được mã hóa.

### 2.3. Chữ ký số không tự bảo đảm tính hợp pháp

Chữ ký đúng về toán học chỉ chứng minh thông điệp đã được ký bởi khóa riêng tương ứng với khóa công khai kiểm tra. Muốn kết luận **tổ chức nào chịu trách nhiệm**, còn cần ràng buộc danh tính, chính sách tin cậy, kiểm soát khóa và bằng chứng bối cảnh.

### 2.4. Threat model quyết định giải pháp

Một tệp bị lỗi do truyền tải không cần cùng giải pháp như một thông điệp bị đối thủ chủ động giả mạo. Trước khi chọn thuật toán, cần xác định **đối thủ có thể đọc, sửa, thay thế, phát lại, trì hoãn hoặc kiểm soát khóa nào**.

## 3. Từ thông tin tới chuỗi byte

Mật mã thao tác trên **byte sequences** theo định nghĩa thuật toán/giao thức. Chuỗi văn bản trong ứng dụng phải được mã hóa thành byte trước khi băm, MAC hoặc ký.

Ví dụ Python:

~~~python
message = "An toàn thông tin"
raw = message.encode("utf-8")

print(type(raw))       # <class 'bytes'>
print(len(message))    # Số ký tự Unicode trong Python
print(len(raw))        # Số byte UTF-8; có thể lớn hơn
~~~

### 3.1. Cùng chữ hiển thị chưa chắc cùng byte

Unicode có thể biểu diễn một số ký tự theo nhiều dạng mã hóa tương đương về hiển thị. Ngoài ra, newline LF và CRLF, khoảng trắng, chữ hoa/thường và thứ tự field JSON có thể khác nhau.

### 3.2. Hàm băm không “hiểu ý nghĩa” thông điệp

Nếu hai văn bản mang cùng ý nghĩa nhưng byte khác nhau, kết quả hash thường khác. **Bảo vệ bytes** khác **bảo vệ ý nghĩa nghiệp vụ**.

### 3.3. Quy tắc biểu diễn là một phần hợp đồng

Nếu bên gửi ký JSON và bên nhận parse/serialize lại trước khi kiểm tra, hai bên có thể đang tính chữ ký trên chuỗi byte khác nhau. Cần xác định rõ **ký bytes thô hay representation chuẩn hóa**.

### 3.4. Không băm một object Python trực tiếp theo hình thức tùy ý

Hàm **hash()** built-in của Python được dùng cho hash table và không phải cryptographic hash ổn định cho giao thức bảo mật. Sử dụng **hashlib** và byte encoding đã quy định khi cần digest mật mã.

## 4. Hàm băm mật mã là gì?

Một hàm băm mật mã thường ánh xạ dữ liệu đầu vào có độ dài tùy ý sang một **digest** độ dài cố định (hoặc theo biến thể có tham số độ dài).

Ký hiệu:

\[
H:\{0,1\}^{*}\rightarrow\{0,1\}^{n}.
\]

Trong đó:

- \(\{0,1\}^{*}\): mọi chuỗi bit hữu hạn.
- \(n\): số bit của digest theo thuật toán/biến thể.
- \(H(m)\): giá trị băm của thông điệp \(m\).

Ví dụ SHA-256 cho đầu ra **256 bit = 32 byte = 64 ký tự thập lục phân** khi biểu diễn hex.

### 4.1. Deterministic

Với cùng thuật toán và **cùng byte đầu vào**, digest giống nhau.

### 4.2. Avalanche effect

Một thay đổi nhỏ ở đầu vào thường dẫn tới nhiều bit đầu ra đổi theo cách khó dự đoán. Đây là đặc tính thiết kế quan trọng, nhưng **không thay định nghĩa về chống preimage/collision**.

### 4.3. Digest không phải bản nén có thể giải mã

Hash thông thường là phép ánh xạ nhiều-đến-một. Không có thuật toán “giải mã SHA-256” để khôi phục tùy ý toàn bộ message từ 256 bit.

### 4.4. Va chạm bắt buộc tồn tại

Vì số đầu vào vô hạn nhưng chỉ có \(2^n\) đầu ra, theo nguyên lý chuồng bồ câu chắc chắn có \(m_1 \ne m_2\) mà \(H(m_1)=H(m_2)\). Điều quan trọng là **khó tìm va chạm có ích về mặt tính toán** với một thuật toán an toàn.

## 5. Ví dụ SHA-256 bằng Python tiêu chuẩn

~~~python
import hashlib

data = b"Hello, computer science!"
digest = hashlib.sha256(data).digest()
hex_digest = hashlib.sha256(data).hexdigest()

print("Digest bytes:", len(digest))       # 32
print("Hex characters:", len(hex_digest)) # 64
print("Digest:", hex_digest)
~~~

### 5.1. digest và hexdigest

- **digest():** trả bytes thực, phù hợp truyền vào các thuật toán khác.
- **hexdigest():** trả biểu diễn văn bản hex của cùng digest, tiện lưu/log/hiển thị.

Hex **không tăng độ dài bảo mật**; mỗi byte được biểu diễn bằng hai ký tự.

### 5.2. Input phải là bytes

~~~python
import hashlib

name = "Bài giảng số 1"
result = hashlib.sha256(name.encode("utf-8")).hexdigest()
print(result)
~~~

### 5.3. Không nên hardcode một digest tự đoán

Ví dụ chỉ hướng dẫn cách tính; người học chạy chương trình để nhận digest thực tế. Không tự viết chuỗi hex giả rồi tuyên bố là kết quả SHA-256 đúng.

### 5.4. SHA-256 không tự che nội dung

Nếu message có entropy thấp, đối thủ có thể thử các message dự đoán được rồi so hash. Vì vậy **băm không thay mã hóa** khi dữ liệu cần giữ bí mật.

## 6. Preimage resistance: khó đảo ngược

**Preimage resistance** đặt bài toán: biết một digest \(y\), khó tìm được một đầu vào \(m\) sao cho:

\[
H(m)=y.
\]

Với hàm băm lý tưởng n bit và mục tiêu ngẫu nhiên phù hợp, chi phí brute-force điển hình cỡ \(2^n\) lần thử.

### 6.1. Tại sao gọi là chống tìm tiền ảnh?

Kẻ tấn công nhìn thấy hash nhưng muốn tìm một thông điệp tạo ra hash đó. Với SHA-256 và đầu vào có entropy cao, bài toán này khó ở mức tính toán thực tế hiện biết.

### 6.2. Không đồng nghĩa mọi bí mật sau hash đều an toàn

Mật khẩu **123456** có không gian đoán rất nhỏ. Kẻ tấn công không cần “đảo ngược hàm SHA-256”; họ chỉ băm các mật khẩu phổ biến rồi so sánh.

### 6.3. Phụ thuộc phân phối đầu vào

Bảo mật của một giá trị hash gắn với **độ khó tìm đầu vào có thể chấp nhận**, không chỉ n-bit digest. Đó là lý do mật khẩu cần password hashing chuyên dụng và chính sách chống đoán.

## 7. Second-preimage resistance: khó tìm thông điệp khác cho một thông điệp đã chọn

Biết trước một thông điệp cụ thể \(m_1\), đối thủ tìm:

\[
m_2\ne m_1 \quad\text{sao cho}\quad H(m_2)=H(m_1).
\]

Đây là **second-preimage attack**.

### 7.1. Khác collision attack

Với second preimage, \(m_1\) đã được ấn định. Đối thủ không tự chọn cả hai thông điệp như trong bài toán tìm va chạm tổng quát.

### 7.2. Mô hình n-bit lý tưởng

Đối với một mục tiêu cố định và điều kiện thông thường, chi phí cỡ \(2^n\) trong mô hình lý tưởng. Các cấu trúc hash thực và thông điệp đặc biệt dài có thể có phân tích tinh tế hơn; không xem ước lượng này là định lý áp cho mọi thiết kế.

### 7.3. Ứng dụng

Nếu một bản phát hành phần mềm đã có digest được xác thực, kẻ tấn công muốn tạo tệp khác có cùng digest ấy. Khả năng chống second preimage giúp bảo vệ tình huống này, **miễn digest gốc thật sự đáng tin**.

## 8. Collision resistance: khó tìm hai thông điệp cùng digest

Bài toán tìm va chạm cho phép đối thủ tự chọn cả hai thông điệp:

\[
m_1\ne m_2,\qquad H(m_1)=H(m_2).
\]

### 8.1. Birthday bound

Với đầu ra n bit giống phân phối ngẫu nhiên lý tưởng, tìm collision có độ phức tạp khoảng:

\[
O(2^{n/2}).
\]

Điều này thấp hơn nhiều so với \(2^n\) của preimage brute-force.

### 8.2. Ví dụ với n=256

Một hash lý tưởng 256 bit có mức công sức collision khoảng \(2^{128}\) phép thử, không phải \(2^{256}\). Đây là **ước lượng độ mạnh collision**, không phải số lần chạy bảo đảm thành công ở mọi thuật toán/đối thủ.

### 8.3. Vì sao quan trọng khi ký hash?

Nhiều cơ chế chữ ký ký digest hoặc dùng hash nội bộ. Nếu đối thủ tạo được **hai tài liệu khác nghĩa nhưng cùng digest**, họ có thể tìm cách làm bên ký ký một tài liệu vô hại rồi tái sử dụng chữ ký cho tài liệu độc hại trong một số thiết kế.

### 8.4. Hash có va chạm không đồng nghĩa mọi use case vỡ ngay

Mức rủi ro còn phụ thuộc cách dùng hash, khả năng tạo collision được kiểm soát và mô hình đe dọa. Tuy vậy **MD5 và SHA-1 không nên dùng khi cần collision resistance hiện đại**.

## 9. Tổng hợp ba tính chất bảo mật

| Tính chất | Đối thủ biết/chọn gì? | Mục tiêu | Chi phí lý tưởng n-bit |
| --- | --- | --- | --- |
| **Preimage** | Digest mục tiêu | Tìm message cho digest | Cỡ \(2^n\) |
| **Second preimage** | Message cố định \(m_1\) | Tìm message khác cùng digest | Cỡ \(2^n\) trong mô hình cơ bản |
| **Collision** | Tự chọn cả hai message | Tìm cặp cùng digest | Cỡ \(2^{n/2}\) |

### 9.1. Không lấy số ký tự hex làm bit bảo mật

SHA-256 tạo 64 hex chars nhưng digest vẫn là **256 bit**, với collision bound khoảng 128 bit trong mô hình lý tưởng.

### 9.2. Không so độ dài mà bỏ thuật toán

Một digest dài không bù được thiết kế hash có điểm yếu nghiêm trọng hoặc bị triển khai sai.

### 9.3. Hash output không chứng minh tính ngẫu nhiên tuyệt đối

Avalanche và phân phối output tốt không tự chứng minh tính chống collision dưới mọi mô hình tấn công. Lựa chọn cần dựa trên **thuật toán đã được phân tích và tiêu chuẩn hóa**.

## 10. Hash thường gặp và cách chọn

| Thuật toán/họ | Độ dài kết quả phổ biến | Điểm cần nhớ |
| --- | --- | --- |
| **SHA-256** | 256 bit | Lựa chọn chuẩn, phổ biến cho digest dữ liệu |
| **SHA-512** | 512 bit | Thuộc họ SHA-2, khác cấu trúc từ SHA-256 |
| **SHA-384** | 384 bit | Biến thể thuộc SHA-2 |
| **SHA3-256** | 256 bit | Thuộc họ SHA-3/Keccak, cấu trúc khác SHA-2 |
| **SHAKE128/SHAKE256** | Đầu ra biến độ dài | XOF, cần xác định output length và mục tiêu |
| **BLAKE2b/BLAKE2s** | Nhiều độ dài cấu hình | Hash hiện đại, có keyed mode phù hợp |
| **MD5** | 128 bit | Không còn thích hợp cho yêu cầu chống va chạm |
| **SHA-1** | 160 bit | Có tấn công collision thực tế; tránh cho chữ ký/digest bảo mật mới |

### 10.1. Vì sao không dùng MD5 để chứng thực phần mềm?

Có các kỹ thuật tạo collision có chủ đích cho MD5. Khi adversary được chuẩn bị các đầu vào, MD5 không cung cấp collision resistance phù hợp cho việc ký/chứng thực hiện đại.

### 10.2. SHA-1 và hệ thống cũ

Một số hệ thống còn dùng SHA-1 cho mục tiêu không liên quan bảo mật hoặc tương thích cũ. Điều đó **không phải khuyến nghị dùng SHA-1 trong thiết kế mới có adversary**.

### 10.3. SHA-256 và SHA3-256 không cùng digest

Cùng message nhưng hai thuật toán khác nhau tạo kết quả khác nhau. Giao thức phải chỉ rõ **algorithm identifier**, không chỉ ghi “hash 256 bit”.

### 10.4. Không tự chế biến thể bằng cách cắt digest tùy tiện

Truncation có thể được dùng trong giao thức đã phân tích, nhưng nó làm giảm collision/preimage margin. Chọn độ dài/tag theo tiêu chuẩn và threat model, không tùy tiện cắt đến vài byte cho tiện.

## 11. Checksum, CRC và cryptographic hash khác nhau

Các checksum như **CRC32** hữu ích trong phát hiện lỗi dữ liệu tình cờ ở nhiều tầng truyền/lưu trữ.

| Công cụ | Mục tiêu chính | Chống đối thủ chủ động? |
| --- | --- | --- |
| **Checksum đơn giản** | Phát hiện lỗi không cố ý | Không được thiết kế cho adversary |
| **CRC** | Phát hiện nhiều dạng lỗi truyền dẫn theo đa thức | Không dùng thay MAC |
| **Cryptographic hash** | Digest chống tiền ảnh/va chạm theo giả định | Có đặc tính mật mã, nhưng không xác thực nguồn một mình |
| **MAC** | Toàn vẹn + xác thực khi chia sẻ khóa | Có, trong phạm vi khóa và mô hình |
| **Chữ ký số** | Toàn vẹn + xác thực qua khóa công khai được tin cậy | Có, trong phạm vi khóa/trust model |

### 11.1. CRC vẫn rất hữu ích

Ổ lưu trữ, định dạng file và giao thức có thể dùng CRC để phát hiện lỗi bit nhanh. Vấn đề chỉ xuất hiện khi **dùng CRC như chữ ký chống sửa đổi ác ý**.

### 11.2. Hash không biến thành MAC vì dài hơn

SHA-512 không cần khóa; một đối thủ sửa được dữ liệu thường cũng tính được SHA-512 của dữ liệu mới.

### 11.3. Kết hợp đúng lớp

Một file download có thể dùng checksum để kiểm tra lỗi tải; một **manifest được ký** có thể xác thực rằng digest kỳ vọng được nhà phát hành có thẩm quyền công bố.

## 12. Vì sao hash của tệp phải đến từ nguồn đáng tin?

Giả sử người dùng tải:

~~~text
lesson.zip
lesson.zip.sha256
~~~

từ cùng một máy chủ đã bị chiếm quyền. Đối thủ có thể thay **cả ZIP lẫn tệp SHA-256**, khiến phép so sánh khớp mà nội dung vẫn độc hại.

~~~mermaid
flowchart TD
    D["Tải dữ liệu"] --> H["Tính SHA-256 dữ liệu"]
    T["Giá trị hash kỳ vọng"] --> TRUST{"Nguồn giá trị hash có xác thực?"}
    H --> CMP["So sánh digest"]
    TRUST --> CMP
    CMP --> EQ{"Digest bằng nhau?"}
    EQ -->|Không| FAIL["Phát hiện sai khác"]
    EQ -->|Có + digest đáng tin| PASS["Toàn vẹn so với bản kỳ vọng"]
    EQ -->|Có + digest không tin| UNCERTAIN["Chưa xác thực nguồn phát hành"]
~~~

### 12.1. Hash làm tốt việc gì?

Nếu digest được cung cấp qua **kênh xác thực độc lập** hoặc qua manifest được ký đúng cách, hash có thể phát hiện tệp bị sửa.

### 12.2. HTTPS giải quyết điều gì?

HTTPS giúp xác thực kết nối tới hostname theo chính sách TLS và bảo vệ byte trên đoạn đó. Nhưng nếu tài khoản phát hành hoặc server gốc bị xâm nhập, HTTPS **không tự chứng minh nội dung vẫn là bản được tổ chức phê duyệt**.

### 12.3. Chữ ký manifest

Một tổ chức có thể ký metadata chứa tên file, digest, phiên bản, thời hạn và phạm vi sản phẩm. Client kiểm tra chữ ký bằng **khóa công khai đáng tin** rồi mới tin digest tệp.

## 13. Băm tệp lớn theo streaming

Không cần đọc toàn bộ một tệp lớn vào RAM chỉ để tính SHA-256.

~~~python
from pathlib import Path
import hashlib

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while True:
            chunk = file.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()

# Ví dụ dùng đường dẫn do người học cung cấp:
# print(sha256_file(Path("lesson.zip")))
~~~

### 13.1. Tại sao chunking không đổi digest?

Các thuật toán hash streaming được thiết kế để xử lý **chuỗi byte nối tiếp**. Với cùng tổng byte, nhiều lần **update** tạo kết quả như băm toàn bộ byte một lần theo API.

### 13.2. Độ phức tạp

Với n byte đầu vào, việc tính hash thường phải đọc/xử lý O(n) byte. Streaming giúp giảm **bộ nhớ làm việc bổ sung** về O(kích thước chunk + state của hash), không xóa chi phí đọc dữ liệu.

### 13.3. Check sau khi ghi ra nơi dùng

Nếu file có thể thay đổi sau khi băm nhưng trước khi mở để chạy, có rủi ro **time-of-check to time-of-use**. Cần bảo vệ đường dẫn, quyền sửa và cơ chế atomic rename/immutable storage tùy hệ thống.

### 13.4. Không thực thi file chỉ vì hash tự tính trùng với hash đi kèm

Luôn xét **nguồn tin cậy của digest** trước khi dùng checksum để ra quyết định bảo mật.

## 14. Băm mật khẩu không phải SHA-256 thông thường

Mật khẩu của người dùng thường có **entropy thấp hơn nhiều** so với khóa ngẫu nhiên 256 bit. Nếu hệ thống lưu:

~~~text
SHA256(password)
~~~

thì người đánh cắp database có thể thử rất nhiều mật khẩu phổ biến và so sánh digest với tốc độ cao.

### 14.1. Password hashing/KDF chuyên dụng

Đối với lưu xác thực mật khẩu, nên dùng một cơ chế **password hashing** được thiết kế để làm đoán mật khẩu tốn tài nguyên, chẳng hạn **Argon2id** với tham số phù hợp. Các lựa chọn tương thích như scrypt/bcrypt/PBKDF2 cần được cân nhắc theo hoàn cảnh và tiêu chuẩn hệ thống.

### 14.2. Salt

Salt là giá trị **ngẫu nhiên riêng cho từng mật khẩu** được đưa vào password hashing:

- Ngăn hai mật khẩu giống nhau nhất thiết có cùng bản ghi hash.
- Làm các bảng đoán sẵn khó tái sử dụng hàng loạt.
- Không nhất thiết phải bí mật.

### 14.3. Pepper

Pepper là một bí mật bổ sung được quản lý **ngoài database mật khẩu** khi kiến trúc chọn dùng nó, ví dụ trong hệ thống quản lý khóa. Pepper không thay salt hoặc password hashing có chi phí phù hợp.

### 14.4. Vì sao không dùng HMAC thay toàn bộ password KDF?

HMAC là MAC nhanh được thiết kế xác thực thông điệp bằng khóa bí mật, **không có mục tiêu làm chậm việc thử hàng triệu mật khẩu yếu**. Nó không tự thay thế Argon2id.

### 14.5. Thông điệp thực tế

**Hash bảo mật dữ liệu và password hashing là hai bài toán khác nhau**: cùng dùng các thành phần mật mã nhưng có threat model và tham số bảo vệ riêng.

## 15. Hash không có khóa và hiểm họa giả mạo thông điệp

Một thiết kế API sai:

~~~text
Request:
  body = {"courseId":42}
  digest = SHA256(body)
~~~

Server tính lại SHA-256(body) rồi so sánh. Nếu attacker thay body thành courseId=99, họ chỉ việc tính **SHA256(body mới)** và gửi digest mới.

### 15.1. Điều gì thiếu?

Không có **bí mật hoặc trust anchor** để phân biệt dữ liệu thật từ bên được ủy quyền với dữ liệu đối thủ tự tạo.

### 15.2. Công cụ phù hợp

- Nếu hai hệ thống có thể giữ một **khóa bí mật chung**: dùng MAC, thường HMAC.
- Nếu nhiều bên phải kiểm chứng mà không được biết khóa ký: dùng chữ ký số với public key đã xác thực.
- Nếu nội dung cần giữ bí mật khi truyền: dùng TLS/AEAD hoặc cơ chế mã hóa phù hợp.

### 15.3. Chống sửa dữ liệu không chỉ là “hai digest giống nhau”

Nếu cả digest kỳ vọng và thông điệp đều do một nguồn không đáng tin cung cấp, equality check không cung cấp xác thực nguồn.

## 16. MAC: Message Authentication Code

**MAC** là thuật toán có khóa tạo ra một tag từ thông điệp:

\[
t = \operatorname{MAC}_K(m).
\]

Bên nhận biết khóa bí mật K kiểm tra:

\[
\operatorname{Verify}_K(m,t)\in\{\text{accept},\text{reject}\}.
\]

### 16.1. Mục tiêu bảo vệ

Nếu kẻ tấn công **không biết khóa**, họ không nên có khả năng tạo tag hợp lệ cho một thông điệp mới trong mô hình bảo mật tương ứng.

### 16.2. Chia sẻ khóa tạo giới hạn về tác giả

Nếu A và B đều biết cùng K, về mặt mật mã **cả A lẫn B có thể tạo MAC hợp lệ**. Người thứ ba nhìn thấy MAC không thể chứng minh chỉ A mới có thể tạo nó.

### 16.3. MAC không mã hóa dữ liệu

~~~text
message:  "userId=42&role=student"
tag:      MAC_K(message)
~~~

Người chặn đường có thể đọc message nếu giao thức không mã hóa, dù không sửa được nó thành message mới có tag hợp lệ mà không biết khóa.

### 16.4. MAC phải xác thực chính xác phạm vi message

Nếu body được MAC nhưng **method, path hoặc timestamp không được bao phủ**, đối thủ có thể tái sử dụng body/tag trong một ngữ cảnh khác nếu server không kiểm soát.

## 17. HMAC: MAC xây từ hàm băm

**HMAC (Hash-based Message Authentication Code)** là một cấu trúc MAC chuẩn được thiết kế từ hash function và khóa bí mật, thay vì ghép chuỗi khóa với thông điệp một cách tùy tiện.

Với một hash H thích hợp:

\[
\operatorname{HMAC}_K(m)
=H\big((K'\oplus opad)\,\|\,H((K'\oplus ipad)\,\|\,m)\big).
\]

Trong đó:

- \(K'\) là khóa đã chuẩn hóa về độ dài block theo cấu trúc HMAC.
- \(ipad\), \(opad\) là những hằng pad đã định nghĩa.
- \(\|\) là phép nối chuỗi byte.
- \(\oplus\) là XOR trên bytes.

### 17.1. Vì sao có inner và outer hash?

Cấu trúc này được thiết kế và phân tích để tạo MAC an toàn trong các giả định mật mã phù hợp, xử lý những vấn đề có thể xuất hiện khi **tự ghép key và message**.

### 17.2. HMAC-SHA256

Đây là cách dùng HMAC với SHA-256 làm hash primitive. Tag đầy đủ dài **32 byte**, dù giao thức có thể định nghĩa truncation với độ dài đủ an toàn.

### 17.3. Không triển khai HMAC bằng tay

Công thức để hiểu cấu trúc, **không phải chỉ dẫn viết lại bằng các phép XOR tự cài**. Sử dụng thư viện chuẩn, tránh bug ở padding, độ dài key và so sánh tag.

### 17.4. Hash mạnh không thay việc bảo vệ khóa

Nếu K bị lộ, attacker có thể tạo HMAC hợp lệ cho thông điệp giả. Độ mạnh của SHA-256 không cứu được một khóa HMAC bị đánh cắp.

## 18. HMAC bằng Python: tạo và xác minh

~~~python
import hashlib
import hmac
import secrets

# Chỉ dùng khóa ngẫu nhiên được tạo tại runtime.
secret_key = secrets.token_bytes(32)
message = b"POST\n/api/enrollments\ncourseId=42"

tag = hmac.new(
    secret_key,
    message,
    hashlib.sha256,
).digest()

# Giả lập bên nhận có cùng khóa:
received_message = message
received_tag = tag

expected = hmac.new(
    secret_key,
    received_message,
    hashlib.sha256,
).digest()

valid = hmac.compare_digest(expected, received_tag)
print("HMAC valid:", valid)  # True

# Khi dữ liệu bị sửa:
tampered = b"POST\n/api/enrollments\ncourseId=99"
tampered_expected = hmac.new(
    secret_key,
    tampered,
    hashlib.sha256,
).digest()
print(hmac.compare_digest(tampered_expected, tag))  # False
~~~

### 18.1. Vì sao dùng secrets?

Hàm **secrets.token_bytes** được thiết kế tạo bytes ngẫu nhiên thích hợp cho bí mật bảo mật trong môi trường Python phù hợp. Không dùng **random.Random** hoặc timestamp làm khóa MAC.

### 18.2. Vì sao dùng compare_digest?

So sánh chuỗi bí mật theo cách thông thường có thể có sai khác thời gian phụ thuộc vị trí byte không khớp trong một số triển khai. **hmac.compare_digest** là API được thiết kế giảm rủi ro timing leak trong so sánh digest.

### 18.3. Không hứa compare_digest sửa mọi side-channel

Độ dài/kiểu của đầu vào và những công việc trước hoặc sau phép so sánh vẫn có thể làm rò thông tin. Thiết kế phải kiểm tra độ dài tag, loại dữ liệu, quy trình parse và giới hạn đầu vào.

### 18.4. Demo chưa chống replay

Một message và tag hợp lệ có thể bị attacker ghi lại rồi gửi lần hai. **MAC tự nó chỉ xác thực bytes được ký**, không tự đảm bảo message chỉ được sử dụng một lần.

## 19. MAC không có nghĩa “chỉ người gửi mới tạo được”

Giả sử service A gửi message cho service B qua một khóa chung K:

~~~text
A có K -> có thể tạo HMAC_K(message)
B có K -> có thể tạo HMAC_K(message)
Attacker không có K -> khó tạo tag hợp lệ cho message mới
~~~

### 19.1. Xác thực một nhóm người biết khóa

MAC hợp lệ cho thấy tag được tạo bởi **một thực thể có quyền dùng K** hoặc đã được tạo trước đó và phát lại, theo mô hình giả định khóa còn bí mật.

### 19.2. Vì sao không có tính công khai kiểm chứng?

Người thứ ba muốn xác minh HMAC phải biết K; nhưng khi biết K, chính họ **cũng có khả năng tạo tag**. Vì vậy không thể chứng minh cho bên thứ ba rằng chắc chắn chỉ A đã ký.

### 19.3. Số bên biết khóa nên được giới hạn

Nếu 100 microservices dùng một khóa HMAC duy nhất, một service bị xâm nhập có thể giả message từ nhiều service khác. Tách khóa theo cặp service hoặc theo mục đích giúp giảm phạm vi ảnh hưởng.

### 19.4. MAC không tự chứng minh danh tính con người

Một service biết K và hoạt động đúng có thể tạo tag. Nhưng **tag không tự chứng minh người dùng nào đã bấm nút**; cần session, authorization và audit nghiệp vụ phù hợp.

## 20. Không tự xây MAC bằng phép nối khóa và message

Một ví dụ thiết kế rủi ro:

~~~text
tag = SHA256(secret_key || message)
~~~

Với một số cấu trúc hash dạng Merkle–Damgård như SHA-256, lược đồ prefix-MAC đơn giản này có thể bị **length-extension attack** trong những điều kiện thích hợp.

### 20.1. Length-extension trực giác

Biết **H(key || message)** và độ dài thích hợp, attacker có thể tận dụng cơ chế trạng thái nội bộ của hash để tạo một digest hợp lệ cho:

~~~text
key || message || padding || attacker_controlled_suffix
~~~

mà **không biết key**, khi giao thức chấp nhận định dạng message mở rộng ấy.

### 20.2. Điều kiện thực tế

Không phải mọi cách ghép khóa/hash hoặc mọi giao thức đều dễ bị khai thác giống nhau. Cấu trúc SHA-3, HMAC và các keyed hash được thiết kế khác nhau. Tuy nhiên **không có lý do để tự chế prefix-MAC** thay vì dùng cấu trúc đã chuẩn hóa.

### 20.3. SHA256(message || key) có phải HMAC?

Không. Việc đổi vị trí key không biến cấu trúc thành HMAC được phân tích. Dùng **HMAC-SHA256** hoặc MAC được tiêu chuẩn hóa.

### 20.4. Công dụng của hash không khóa vẫn hợp lệ

Nếu chỉ cần digest nội dung cho dedup hoặc integrity check với digest đã được xác thực, SHA-256 không khóa vẫn đúng công dụng. Không vì length-extension của prefix-MAC mà kết luận SHA-256 không dùng được làm hash.

## 21. Ký/MAC một HTTP request: chọn phạm vi byte đúng

Một webhook handler có thể cần xác minh cả **HTTP method, request target, timestamp và body**, chứ không chỉ dữ liệu JSON sau parse.

Một định dạng minh họa:

~~~text
METHOD
PATH_AND_QUERY
TIMESTAMP
BODY_SHA256_HEX
~~~

Ví dụ:

~~~text
POST
/api/webhooks/payment?mode=live
2026-11-29T10:00:00Z
c18a...digest...
~~~

### 21.1. Vì sao không chỉ MAC body?

Một payload có nội dung **{"state":"paid"}** có thể có ý nghĩa khác giữa endpoint **/payments/confirm** và **/orders/preview**. Nếu tag chỉ gắn với body và hai endpoint dùng chung khóa, có rủi ro **cross-context reuse**.

### 21.2. Phải chốt kiểu canonical request

Cần xác định:

- Method viết hoa hay giữ nguyên?
- Path dùng percent-encoding nào?
- Query params được sắp xếp ra sao, có cho phép key trùng không?
- Host/authority có nằm trong dữ liệu được xác thực không?
- Timestamp theo đơn vị/format nào?
- Header nào được đưa vào MAC và theo thứ tự nào?
- Body được tính từ raw bytes hay sau giải nén?
- Dấu xuống dòng, UTF-8 và ký hiệu kết thúc có chính xác không?

### 21.3. Tránh ghép chuỗi mơ hồ

Nếu sử dụng:

~~~text
a || bc
ab || c
~~~

hai bộ trường khác nhau có thể tạo chuỗi giống nhau nếu không có dấu phân cách/độ dài được quy ước. Dùng **length-prefix encoding, cấu trúc canonical rõ ràng hoặc format chuẩn**.

### 21.4. Dùng đúng bytes tại bên nhận

Không parse JSON rồi serialize tùy thư viện và giả định tag vẫn khớp. Nhiều webhook providers yêu cầu xác minh **raw request body bytes** trước khi parse, theo đúng tài liệu provider.

## 22. Ví dụ HMAC webhook với timestamp

Ví dụ dưới đây tạo tag cho message gồm **timestamp** và **raw body** theo một format minh họa do hai bên thống nhất:

~~~python
import hashlib
import hmac
import secrets
import time

SECRET = secrets.token_bytes(32)

def payload_to_sign(timestamp: str, body: bytes) -> bytes:
    # Chuỗi timestamp phải dùng ASCII dạng số nguyên giây.
    return timestamp.encode("ascii") + b"." + body

def sign_webhook(timestamp: str, body: bytes) -> str:
    return hmac.new(
        SECRET,
        payload_to_sign(timestamp, body),
        hashlib.sha256,
    ).hexdigest()

def verify_webhook(
    timestamp: str,
    body: bytes,
    provided_hex: str,
    now_seconds: int,
    max_skew_seconds: int = 300,
) -> bool:
    try:
        sent_at = int(timestamp)
    except (ValueError, TypeError):
        return False

    if abs(now_seconds - sent_at) > max_skew_seconds:
        return False

    if len(provided_hex) != 64:
        return False

    try:
        provided = bytes.fromhex(provided_hex)
    except ValueError:
        return False

    expected = hmac.new(
        SECRET,
        payload_to_sign(timestamp, body),
        hashlib.sha256,
    ).digest()
    return hmac.compare_digest(expected, provided)

body = b'{"eventId":"evt-1","status":"paid"}'
timestamp = str(int(time.time()))
tag = sign_webhook(timestamp, body)

assert verify_webhook(timestamp, body, tag, int(time.time()))
assert not verify_webhook(
    timestamp,
    b'{"eventId":"evt-1","status":"failed"}',
    tag,
    int(time.time()),
)
~~~

### 22.1. Thời gian chỉ thu hẹp replay window

Trong cửa sổ 300 giây, attacker ghi lại request hợp lệ vẫn có thể **phát lại nguyên message và tag**. Timestamp/HMAC một mình chưa bảo đảm mỗi event được xử lý một lần.

### 22.2. Thêm event ID và trạng thái bền vững

Nếu webhook chứa **eventId**, consumer nên áp dụng dedup theo event ID và cập nhật nghiệp vụ trong transaction phù hợp để tránh side effects lặp lại.

### 22.3. Chú ý đồng hồ

Nhiều máy có thể lệch thời gian. Tính skew cho phù hợp và giám sát đồng bộ giờ; không tăng cửa sổ quá rộng chỉ để mọi request đều được nhận.

### 22.4. Đây không phải giao thức webhook sản xuất

Mỗi provider có header, canonicalization, timestamp, secret rotation và encoding riêng. **Không áp dụng ví dụ trên để kiểm tra chữ ký webhook của một provider nếu không đúng tài liệu provider**.

## 23. Replay attack và cơ chế chống phát lại

**Replay attack** xảy ra khi một request/message hợp lệ bị ghi lại rồi gửi lại để tạo tác dụng không được phép.

~~~mermaid
sequenceDiagram
    participant C as Client hợp lệ
    participant A as Attacker quan sát
    participant S as Server
    C->>S: Message + MAC hợp lệ
    C-->>A: Attacker thu được bản sao trên đường có thể quan sát
    A->>S: Phát lại Message + MAC cũ
    Note over S: Tag vẫn đúng nếu không kiểm tra freshness/dedup
~~~

### 23.1. Timestamp

Giới hạn message được chấp nhận trong một khoảng thời gian nhỏ. Hữu ích nhưng **không ngăn replay trong cửa sổ**.

### 23.2. Nonce

Một giá trị **dùng một lần** do protocol yêu cầu. Server phải ghi nhớ các nonce đã nhận trong cửa sổ và từ chối nonce trùng.

### 23.3. Sequence number

Đối với một phiên có trạng thái, server có thể kiểm tra số thứ tự tăng dần hoặc một cửa sổ chống replay, tùy yêu cầu giao thức.

### 23.4. Operation ID

Với hành động có side effect như payment, server có thể dùng **business operation ID/idempotency key**, unique constraint và transaction để chỉ thực thi effect một lần trong scope.

### 23.5. Nonce ngẫu nhiên không đủ nếu không lưu dấu đã dùng

Gửi thêm một nonce mới vào message có MAC nhưng server **không lưu hay kiểm tra nonce đã dùng** vẫn cho phép phát lại nguyên request.

## 24. Khóa MAC: sinh, phân phối và bảo vệ

Một MAC an toàn cần **khóa bí mật có entropy đủ cao**, được sinh bởi nguồn randomness thích hợp.

### 24.1. Không tạo khóa bằng mật khẩu tự chọn

~~~text
"mysecret"
"123456"
"companyname2026"
~~~

là những ví dụ dễ đoán, không phù hợp làm khóa HMAC sản xuất.

### 24.2. Nơi lưu khóa

Có thể dùng secret manager, KMS, HSM hoặc cơ chế bảo vệ cấu hình được quản trị. Tránh đưa khóa vào source control, container image hoặc log.

### 24.3. Phân phối khóa

Cả bên tạo và bên kiểm tra MAC cần sở hữu khóa. Việc phân phối phải qua kênh có xác thực và kiểm soát quyền.

### 24.4. Vòng đời

- Tạo bằng nguồn ngẫu nhiên tốt.
- Gán **key ID** và scope.
- Cấp quyền tối thiểu.
- Đổi khóa định kỳ hoặc khi có sự cố.
- Thu hồi khi nghi lộ.
- Giám sát sử dụng và điều tra khi có dấu hiệu bất thường.

### 24.5. HMAC key không phải password hash

Khóa HMAC cần **khó đoán/đủ ngẫu nhiên**. Đừng cho người dùng nhập mật khẩu rồi dùng trực tiếp làm key mà không có thiết kế KDF phù hợp.

## 25. Rotation và key ID

Khi thay khóa, hệ thống có thể cần tạm chấp nhận cả khóa mới và khóa cũ để xử lý message còn trong hành trình.

~~~text
Key ID k2026-10: retired / verify-only trong thời hạn chuyển tiếp
Key ID k2026-11: active / dùng để tạo tag mới
~~~

### 25.1. Không thử vô hạn tất cả khóa

Header **key_id** có thể giúp chọn khóa để kiểm tra. Key ID là metadata không bí mật nhưng vẫn phải được xử lý theo danh sách key đã tin cậy và policy.

### 25.2. Phạm vi chấp nhận khóa cũ

Một request dùng khóa cũ có thể chỉ được chấp nhận trong khoảng thời gian ngắn và đúng endpoint. Khi khóa bị xâm nhập, có thể phải **ngừng xác minh ngay**, không giữ vì “tương thích”.

### 25.3. Key rotation và message cũ

Những message lưu bền vững hoặc chữ ký trên tài liệu lâu dài có thể cần chiến lược lưu khóa public/verifier lịch sử để kiểm tra, trong khi secret MAC cũ cần chính sách bảo vệ và tiêu hủy phù hợp.

### 25.4. Không để attacker chọn thuật toán tùy ý

Trường **alg** do bên gửi cung cấp không được trở thành quyền yêu cầu server **bỏ kiểm tra** hoặc chọn cơ chế yếu. Verifier phải ràng buộc key, thuật toán và context theo policy.

## 26. Domain separation: không dùng cùng dữ liệu ký cho nhiều mục đích

Giả sử một hệ thống dùng cùng HMAC key và payload trong hai nghiệp vụ:

~~~text
Role assignment: user=42, value=admin
Coupon issuance: user=42, value=admin
~~~

Nếu cả hai ký đúng cùng chuỗi byte và không có context, tag có thể được tái sử dụng giữa hai nghiệp vụ.

### 26.1. Domain separation bằng dữ liệu xác thực

Ví dụ:

~~~text
"LEARNING_PLATFORM_ROLE_V1" || encoded_role_request
"LEARNING_PLATFORM_COUPON_V1" || encoded_coupon_request
~~~

Trong đó **prefix và payload encoding phải được chuẩn hóa không mơ hồ**.

### 26.2. Phân khóa theo mục đích

Có thể dùng các **khóa độc lập** hoặc cơ chế key derivation chuẩn có thông tin ngữ cảnh, như HKDF theo cấu hình phù hợp, thay vì dùng một key cho mọi mục tiêu.

### 26.3. Vì sao version protocol cũng nên được ràng buộc?

Nếu message V1 và V2 có ngữ nghĩa khác nhau, tag V1 không nên tự được chấp nhận như message V2.

### 26.4. Domain separation không thay authentication

Một prefix rõ ràng giúp ngăn nhầm ngữ cảnh, nhưng attacker biết khóa vẫn có thể MAC bất kỳ message nào. Cần bảo vệ khóa và kiểm soát quyền.

## 27. Các MAC khác: CMAC, GMAC, KMAC và Poly1305

HMAC không phải dạng MAC duy nhất.

| Cơ chế | Nguồn gốc | Lưu ý |
| --- | --- | --- |
| **HMAC** | Hash function + khóa | Phổ biến, chuẩn hóa |
| **CMAC** | Block cipher, thường AES-CMAC | Phải dùng API/implementation chuẩn |
| **GMAC** | Phần xác thực của GCM | Phụ thuộc quản lý nonce/IV cực kỳ cẩn thận |
| **KMAC** | Dựa trên cấu trúc Keccak/SHA-3 | Thiết kế keyed hashing chuẩn |
| **Poly1305** | Universal-hash-based authenticator | One-time key/nonce discipline trong cơ chế được hỗ trợ |

### 27.1. Không dùng cùng một khóa một lần cho nhiều message theo cách tùy tiện

Một số MAC có ràng buộc rất quan trọng về **nonce hoặc one-time key**. Vi phạm có thể làm mất tính xác thực.

### 27.2. Ưu tiên thư viện giao thức

Ví dụ **ChaCha20-Poly1305** và **AES-GCM** là các AEAD hoàn chỉnh cung cấp mã hóa và xác thực theo mô hình được xác định. Không tự ghép primitive bằng tay khi một thư viện AEAD uy tín có thể đáp ứng.

### 27.3. Thuật toán khác nhau không có cùng API key/nonce

Không chuyển tiếp key hoặc nonce giữa các thuật toán chỉ vì độ dài gần giống. Chọn theo tiêu chuẩn của giao thức cụ thể.

## 28. Hash, MAC và AEAD khác nhau

**AEAD (Authenticated Encryption with Associated Data)** là họ cơ chế cho phép **mã hóa nội dung + kiểm tra xác thực/toàn vẹn** đồng thời bảo vệ các dữ liệu liên quan được xác thực nhưng không mã hóa.

Mô hình:

\[
(c,t)=\operatorname{AEAD.Encrypt}_K(n,m,a),
\]

trong đó:

- \(m\): plaintext cần giữ bí mật.
- \(n\): nonce.
- \(a\): associated data được xác thực nhưng không mã hóa.
- \(c\): ciphertext.
- \(t\): authentication tag.

### 28.1. Gắn header/metadata vào associated data

Ví dụ một bản ghi có **record ID, version và tenant ID** có thể đưa metadata cần ràng buộc vào AAD để tránh chuyển ciphertext sang context khác.

### 28.2. AEAD không tự chống phát lại

Nếu attacker gửi lại nguyên nonce+ciphertext+tag hợp lệ, verifier có thể giải mã và xác thực lại thành công. Cần **sequence/nonce tracking và idempotency** theo ứng dụng.

### 28.3. Nonce reuse rất nguy hiểm

Với một số AEAD như AES-GCM hoặc ChaCha20-Poly1305, sử dụng lại cùng nonce dưới cùng key có thể gây hậu quả nghiêm trọng về bí mật và/hoặc xác thực. Phải dùng thư viện và chiến lược nonce đúng quy tắc; không chọn nonce bừa bãi.

### 28.4. Khi nào cần AEAD thay MAC?

Khi cần cả **bí mật lẫn xác thực nội dung**, AEAD thường là lựa chọn phù hợp. Nếu nội dung công khai nhưng cần nguồn gốc được xác minh, MAC hoặc chữ ký số có thể đáp ứng mà không cần mã hóa nội dung.

## 29. Chữ ký số (digital signature): mô hình khóa bất đối xứng

Một hệ chữ ký số có ba thao tác khái niệm:

1. **KeyGen:** tạo cặp khóa riêng/công khai.
2. **Sign:** dùng khóa riêng tạo chữ ký cho thông điệp.
3. **Verify:** dùng khóa công khai kiểm tra chữ ký và message.

Ký hiệu:

\[
(pk,sk)\leftarrow\operatorname{KeyGen}(),
\]

\[
\sigma\leftarrow\operatorname{Sign}_{sk}(m),
\]

\[
\operatorname{Verify}_{pk}(m,\sigma)\in\{\text{true},\text{false}\}.
\]

### 29.1. Ai có thể kiểm tra?

Bất kỳ bên nào được cung cấp **khóa công khai đúng và đáng tin** có thể kiểm tra chữ ký mà không cần biết khóa riêng.

### 29.2. Khóa công khai có bí mật không?

Không. Nó được thiết kế để phân phối; điều quan trọng là **khóa công khai ấy có thật thuộc danh tính/tổ chức cần tin hay không**.

### 29.3. Chữ ký không che nội dung

Một chữ ký đúng trên tài liệu không làm tài liệu thành ciphertext. Muốn bí mật, cần mã hóa riêng.

### 29.4. Xác thực của chữ ký có điều kiện

Chữ ký hợp lệ xác nhận một khóa riêng tương ứng đã được sử dụng theo mô hình thuật toán. Việc gắn khóa ấy với người/tổ chức cần bằng chứng và chính sách quản lý khóa.

## 30. Chữ ký số so với MAC

| Khía cạnh | MAC (ví dụ HMAC) | Chữ ký số |
| --- | --- | --- |
| Bí mật cần giữ | Khóa chung K | Khóa riêng sk |
| Khóa kiểm tra | Cũng cần K | Khóa công khai pk |
| Số bên có thể xác minh | Các bên được chia sẻ K | Có thể rất nhiều bên có pk đáng tin |
| Bên xác minh tự tạo tag/chữ ký? | Có thể tạo MAC vì biết K | Không thể ký nếu chỉ biết pk |
| Kiểm tra cho bên thứ ba | Hạn chế vì shared key | Có thể nếu trust binding hợp lệ |
| Chi phí phổ biến | Thường thấp | Thường cao hơn MAC, phụ thuộc thuật toán |
| Quản lý khóa | Chia sẻ secret an toàn | PKI/trust public key và bảo vệ private key |
| Bí mật nội dung | Không | Không |
| Chống replay | Không tự có | Không tự có |

### 30.1. MAC có ích trong service-to-service

Nếu hai service được quản trị cùng nhau, khóa đối xứng có thể dễ triển khai trong những trường hợp cụ thể, nhưng việc chia sẻ secret phải được bảo vệ.

### 30.2. Signature có ích cho phân phối rộng

Một tổ chức ký bản phát hành, nhiều người dùng tải xuống có thể dùng public key để kiểm tra mà **không được trao quyền ký bản phát hành mới**.

### 30.3. Không coi chi phí chữ ký luôn chậm hơn theo một hệ số cố định

Ed25519, ECDSA, RSA-PSS, kích thước message, việc hash trước và phần cứng tạo ra chi phí khác nhau; cần benchmark nếu hiệu năng là một ràng buộc.

## 31. Một quy trình ký và kiểm tra chữ ký

~~~mermaid
sequenceDiagram
    participant A as Nhà phát hành
    participant V as Người kiểm tra
    A->>A: Có private key sk và public key pk
    A->>A: signature = Sign(sk, document bytes)
    A-->>V: document + signature + key identifier
    V->>V: Lấy public key đáng tin từ trust store
    V->>V: Verify(pk, document bytes, signature)
    V-->>V: Chấp nhận nếu đúng key, message, policy
~~~

### 31.1. Đổi một byte

Nếu document bytes bị sửa sau khi ký, chữ ký phải không còn hợp lệ dưới các giả định thuật toán và không có lỗ hổng triển khai.

### 31.2. Đổi public key

Nếu attacker được thay cả document, signature lẫn **public key** mà verifier tin, kiểm tra toán học vẫn có thể qua với khóa do attacker tạo. Vì vậy **trust store/key binding là thành phần thiết yếu**.

### 31.3. Gắn ngữ cảnh nghiệp vụ

Ký **document bytes** chưa chắc xác định document ấy dùng cho **chứng nhận học tập** hay **hợp đồng khác**. Có thể cần ký metadata như issuer, document type, version, subject, timestamp, expiry và context.

### 31.4. Không bỏ qua thuật toán và parameter validation

Verifier phải biết thuật toán nào được phép với key đó. Không cho client tự chuyển từ Ed25519 sang một “none” algorithm hoặc thuật toán yếu không được cho phép.

## 32. Ed25519/EdDSA, ECDSA và RSA-PSS

Ba lựa chọn chữ ký thường gặp có mô hình khác nhau.

| Họ thuật toán | Đặc điểm | Điều cần lưu ý |
| --- | --- | --- |
| **Ed25519 (EdDSA)** | Chữ ký elliptic-curve theo thiết kế Edwards, được chuẩn hóa | Cần dùng đúng API, bytes và key serialization |
| **ECDSA** | Chữ ký elliptic-curve với các đường cong đã chọn | Rủi ro nếu nonce/signing randomness lỗi hoặc trùng |
| **RSA-PSS** | Chữ ký RSA với padding xác suất PSS được chuẩn hóa | Chọn modulus, hash, padding và policy phù hợp |
| **RSA PKCS#1 v1.5 signature** | Cơ chế chữ ký RSA cũ còn trong hệ thống | Cần chính sách tương thích và verify chuẩn, ưu tiên lựa chọn mới khi thiết kế mới |

### 32.1. Vì sao Ed25519 thường thuận tiện?

API phổ biến có thiết kế ít parameter rủi ro hơn nhiều cấu hình thủ công, kích thước khóa/chữ ký gọn. Nhưng vẫn phải **bảo vệ private key** và kiểm tra bằng thư viện đúng chuẩn.

### 32.2. ECDSA nonce là vấn đề bảo mật trọng yếu

Nếu ECDSA tái sử dụng hoặc làm lộ nonce trong những điều kiện nhất định, private key có thể bị suy ra. Không tự cài đặt sinh nonce hoặc các phép toán chữ ký.

### 32.3. RSA-PSS không phải RSA encryption

RSA có các scheme khác nhau cho mã hóa và chữ ký; **không dùng phép lũy thừa RSA “thô”** thay cho chuẩn RSA-PSS hoặc OAEP khi ứng dụng phù hợp.

### 32.4. Chọn theo giao thức

TLS, chứng chỉ, artifact signing, token signatures và hệ thống thiết bị nhúng có thể có danh sách thuật toán/curve được hỗ trợ khác nhau. **Interoperability và policy** là một phần quyết định.

## 33. Ví dụ Ed25519 với thư viện chuyên dụng

Python standard library không cung cấp một API chữ ký Ed25519 cấp cao tương đương **hashlib/hmac**. Ví dụ sau dùng thư viện bên thứ ba **cryptography**, cần được cài đặt từ nguồn và phiên bản đáng tin, rồi quản lý dependency theo ứng dụng.

~~~python
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
)

# Demo: sinh khóa mới trong bộ nhớ. Không hardcode secret.
private_key = Ed25519PrivateKey.generate()
public_key = private_key.public_key()

document = b"certificate-id=123;course-id=42"
signature = private_key.sign(document)

try:
    public_key.verify(signature, document)
    print("Valid signature")
except InvalidSignature:
    print("Invalid signature")

tampered = b"certificate-id=123;course-id=99"
try:
    public_key.verify(signature, tampered)
    print("Unexpected: valid")
except InvalidSignature:
    print("Tampered document rejected")
~~~

### 33.1. Ví dụ kiểm tra cái gì?

Thư viện kiểm tra chữ ký được tạo bởi **private_key** với **public_key tương ứng** và chính xác bytes document.

### 33.2. Chưa làm được điều gì?

- Chưa chứng minh public key thuộc tổ chức phát hành.
- Chưa lưu khóa bền vững hoặc bảo vệ private key ở HSM/KMS.
- Chưa quản lý chứng chỉ hết hạn/thu hồi.
- Chưa chống phát lại một document hợp lệ ở ngữ cảnh khác.
- Chưa chuẩn hóa representation của chứng chỉ.

### 33.3. Không xuất private key ra log

Trong ứng dụng thật, private key là tài sản cực kỳ nhạy cảm. Không ghi nó vào print/log và không lưu plain text trong source code.

### 33.4. Không dùng một key demo ngẫu nhiên mỗi lần chạy để xác minh tài liệu lâu dài

Nếu public key thay đổi sau restart, chữ ký cũ không còn được xác minh bằng key mới. Cần **vòng đời khóa, key ID và trust store bền vững**.

## 34. Chữ ký số không phải mã hóa bằng private key

Một lối giải thích đơn giản hóa thường nói “ký = mã hóa hash bằng private key”. Cách nói này có thể gây hiểu sai về **Ed25519, ECDSA và các scheme chữ ký được thiết kế hiện đại**.

### 34.1. Ký và mã hóa có mục tiêu riêng

- **Digital signature:** xác thực thông điệp bằng public key.
- **Public-key encryption:** mã hóa cho người có private key giải mã tương ứng.
- **Symmetric encryption/AEAD:** dùng key đối xứng để giữ bí mật/xác thực theo scheme.
- **Hash:** tạo digest không khóa.

### 34.2. Không dùng encryption primitive thay chữ ký

Việc có một cặp khóa RSA không có nghĩa mọi phép toán “private-key transform” đều trở thành chữ ký an toàn. Cần dùng **signature scheme chuẩn và verify theo scheme ấy**.

### 34.3. Ký không tự làm message mới

Bên nhận có thể kiểm tra chữ ký cũ ở nhiều thời điểm. Nếu quyền hết hạn hoặc hồ sơ bị thu hồi, policy phải xét **thời gian, trạng thái và context**, không chỉ kết quả Verify true.

## 35. Chứng chỉ số, PKI và trust anchor

**Public Key Infrastructure (PKI)** tổ chức cách ràng buộc khóa công khai với danh tính và phân phối sự tin cậy qua chứng chỉ/chính sách.

Ví dụ web TLS:

~~~text
Root CA được hệ thống tin cậy
    ↓ ký chứng chỉ CA trung gian
Intermediate CA
    ↓ ký chứng chỉ server
Certificate của learning.example
    ↓ chứa public key và danh tính phù hợp
Client kiểm tra chain, hostname, thời hạn, policy
~~~

### 35.1. Certificate là gì?

Chứng chỉ X.509 thường chứa public key, thông tin danh tính, thời hạn, extensions và chữ ký bởi issuer. Nó không chỉ là “một public key được đặt trong file”.

### 35.2. Trust anchor

Một CA root/trust anchor đã được chấp nhận trong trust store của hệ thống hoặc ứng dụng. Chuỗi chữ ký chỉ có ý nghĩa khi **kết thúc tại điểm tin cậy được cho phép**.

### 35.3. Kiểm tra hostname

Một chứng chỉ hợp lệ về chữ ký nhưng dành cho **other.example** không tự chứng minh server là **learning.example**. Client TLS phải kiểm tra tên theo chính sách hiện hành.

### 35.4. Thu hồi và thời hạn

Chứng chỉ có thể hết hạn hoặc bị thu hồi. Cách xử lý revocation/OCSP/CRL và chính sách fallback phụ thuộc giao thức/ứng dụng; **Verify chữ ký certificate không đồng nghĩa mọi trạng thái sử dụng đều hợp lệ**.

### 35.5. Chứng chỉ TLS khác chứng chỉ học tập

Một **chứng chỉ HTTPS** xác thực endpoint theo mô hình TLS. Một **chứng nhận hoàn thành khóa học** là tài liệu nghiệp vụ có thể được ký để xác thực nhà phát hành; hai loại không dùng chung ý nghĩa dù cùng dùng chữ ký số.

## 36. Binding public key với danh tính là bước bắt buộc

Giả sử client nhận:

~~~text
document = "User A completed Course X"
signature = ...
public_key = ...
~~~

Nếu attacker tự tạo cả document, signature và public_key, phép kiểm tra signature có thể thành công — **nhưng chỉ cho thấy attacker ký bằng khóa của chính họ**.

### 36.1. Cần một điểm tin cậy

- Public key được nhúng sẵn vào ứng dụng qua kênh phân phối đã xác thực.
- Certificate chain tới CA phù hợp.
- Public key fingerprint được kiểm tra bằng kênh đáng tin độc lập.
- Registry/metadata đã được ký bởi khóa gốc đáng tin.

### 36.2. TOFU: Trust On First Use

Một số hệ thống chấp nhận khóa trong lần kết nối đầu, sau đó cảnh báo nếu đổi. Đây là một **mô hình tin cậy riêng**, có rủi ro nếu lần đầu bị chặn, không tương đương kiểm tra CA hoặc pin từ nguồn độc lập.

### 36.3. Key pinning có thể gây khó vận hành

Pin key giảm một số loại thay thế khóa nhưng khiến rotation và phục hồi sau mất khóa khó hơn; cần kế hoạch backup keys/pins và thời hạn chuyển tiếp.

### 36.4. Đừng chấp nhận key từ cùng message cần xác thực mà không có trust binding

Đây là lỗi **key substitution** cơ bản: attacker có thể ký tài liệu mới rồi đưa kèm key của họ.

## 37. Canonicalization trong chữ ký JSON, URL và tài liệu

Chữ ký trên **bytes** và chữ ký trên **“nội dung JSON”** không tự là cùng một thứ.

Hai JSON có thể mang cùng các cặp trường nhưng byte khác:

~~~json
{"courseId":42,"studentId":7}
~~~

~~~json
{
  "studentId": 7,
  "courseId": 42
}
~~~

### 37.1. Những khác biệt dễ gây lỗi

- Thứ tự khóa JSON.
- Khoảng trắng và newline.
- Number representation như 1, 1.0, số lớn.
- Unicode normalization và escaping.
- URL percent-encoding, query order và duplicate parameter.
- Header casing/whitespace.
- Kiểu dữ liệu sau parse (number vs string).

### 37.2. Hai lựa chọn có thể dùng

**Lựa chọn A:** ký nguyên raw bytes, truyền nguyên raw bytes tới verifier; không parse/serialize lại trước khi verify.

**Lựa chọn B:** dùng một **canonical serialization specification** chuẩn hóa rõ và tương thích giữa các ngôn ngữ; hai bên tính chữ ký trên representation đã canonicalize.

### 37.3. Không tự nghĩ “JSON stringify là canonical”

Các ngôn ngữ/thư viện khác nhau có thể serialize number, Unicode và thứ tự field khác nhau. Nếu cần canonical JSON, dùng một chuẩn và implementation thích hợp.

### 37.4. Kiểm tra trước hay sau parse?

Với signed webhook thông thường, nên kiểm tra signature trên **raw bytes** theo tài liệu provider trước khi tin nội dung. Khi schema/security policy yêu cầu, vẫn phải parse và validate nghiêm ngặt sau bước verify.

## 38. JWT, JWS và lỗi chọn thuật toán

**JSON Web Signature (JWS)** là một họ cách biểu diễn chữ ký/MAC trên dữ liệu; **JWT** có thể được bảo vệ bằng JWS hoặc JWE tùy thiết kế.

### 38.1. JWT không đồng nghĩa được mã hóa

Một JWS compact token có phần header/payload được **base64url encode**, không phải mã hóa bí mật. Ai có token thường có thể đọc phần payload nếu định dạng không mã hóa.

### 38.2. Kiểm tra chữ ký không đủ

Verifier phải kiểm tra:

- Thuật toán nằm trong **allowlist** và phù hợp với key đã cấu hình.
- Key ID được dùng để chọn **key đáng tin**, không chấp nhận URL/key tùy ý từ attacker.
- Issuer, audience, subject, expiry, not-before và các claims khác theo policy.
- Token type/use-case phù hợp.
- Quyền truy cập của subject đối với tài nguyên.

### 38.3. Algorithm confusion

Một lỗi lịch sử là cho attacker ảnh hưởng tới cách verifier chọn algorithm, ví dụ nhầm một public key với HMAC secret trong cấu hình yếu. **Không để header alg của token tự quyết định trust model**.

### 38.4. Không tạo JWT tự chế bằng ba chuỗi base64

Sử dụng thư viện JOSE có bảo trì, cấu hình validation bắt buộc và kiểm thử token sai. Một JWT “trông đúng định dạng” chưa chắc đã được xác thực.

## 39. Non-repudiation cần nhiều hơn một phép Verify

Chữ ký số có thể giúp tạo bằng chứng kiểm chứng được mà không chia sẻ khóa riêng, nhưng **không nên tuyên bố mọi chữ ký hợp lệ tự động có giá trị chống chối bỏ pháp lý tuyệt đối**.

### 39.1. Những câu hỏi bổ sung

- Khóa riêng có được giữ độc quyền bởi người ký không?
- Có ai được quyền sử dụng HSM/ký thay mặt họ?
- Public key có được ràng buộc đúng danh tính không?
- Khóa có bị lộ trước/sau thời điểm ký không?
- Timestamp có nguồn đáng tin không?
- Tài liệu có đúng phiên bản và ngữ cảnh được phê duyệt không?
- Có log, quy trình xác thực và quy định pháp lý liên quan không?

### 39.2. MAC thường không tạo bằng chứng tác giả trước bên thứ ba

Bởi bên xác minh biết shared key cũng tạo được tag. Đây là một khác biệt chính giữa MAC và chữ ký số.

### 39.3. Signature không tự chứng minh “ý chí” của người ký

Một phần mềm độc hại có quyền gọi API ký của tổ chức có thể tạo chữ ký hợp lệ mà người phụ trách không chủ đích phê duyệt. Cần **approval workflow, least privilege và audit** cho signing operations.

### 39.4. Chống chối bỏ là một kết luận trong mô hình bằng chứng

Tính chất mật mã của signature là thành phần quan trọng, nhưng **quy trình và trust management** quyết định mức độ có thể quy trách nhiệm.

## 40. Key rotation, thu hồi và chữ ký lâu dài

Một tổ chức có thể phát hành hàng nghìn chứng nhận trong năm, rồi thay key ký.

### 40.1. Đừng xóa public keys cũ nếu còn cần verify

Nếu chứng chỉ cũ hợp lệ và cần được kiểm chứng lâu dài, verifier cần biết **public key và policy tương ứng với thời kỳ phát hành**. Private key cũ có thể được thu hồi/hủy theo kế hoạch; public key không bí mật.

### 40.2. Khi private key bị lộ

Đối thủ có thể ký tài liệu giả trong phạm vi key. Cần:

- Thu hồi key khỏi danh sách được phép ký mới.
- Công bố sự cố và trạng thái theo chính sách.
- Xác định khoảng thời gian ảnh hưởng.
- Chọn key mới qua kênh đáng tin.
- Hướng dẫn verifier xử lý tài liệu cũ/không rõ.

### 40.3. Timestamp không tự làm chữ ký đáng tin

Một chuỗi “signed_at=...” trong payload có thể bị chính người ký kiểm soát. Nếu chứng minh thời điểm là yêu cầu quan trọng, có thể cần **trusted timestamping** và bằng chứng lưu trữ dài hạn.

### 40.4. Algorithm agility

Thiết kế format cho phép thay thuật toán/khóa qua những phiên bản xác định, nhưng **verifier quyết định chính sách được chấp nhận**, không để attacker tự hạ chuẩn bảo mật.

## 41. Chữ ký phần mềm và tính toàn vẹn chuỗi cung ứng

Một tổ chức phân phối bản cập nhật có thể:

1. Tạo các file artifact.
2. Tính digest bằng hash bảo mật.
3. Ghi manifest gồm **tên, đường dẫn, phiên bản, kích thước, digest**.
4. Ký manifest bằng private key được quản lý.
5. Phân phối file, manifest và chữ ký.
6. Client kiểm tra signer, metadata, signature và digest từng file.

~~~mermaid
flowchart TD
    ART["Release artifacts"] --> HASH["Tính SHA-256 từng artifact"]
    HASH --> META["Manifest có version, path, digest, expiry"]
    META --> SIGN["Ký manifest bằng private key"]
    SIGN --> DELIVERY["Phân phối artifacts + manifest + signature"]
    TRUST["Trusted public key / policy"] --> VERIFY["Verify signature & manifest"]
    DELIVERY --> VERIFY
    VERIFY --> CHECK["So hash từng artifact và policy"]
    CHECK --> USE["Chỉ sử dụng khi tất cả hợp lệ"]
~~~

### 41.1. Vì sao ký manifest thay vì ký từng file riêng?

Một manifest có thể ràng buộc **bộ file cùng phiên bản và metadata**, giúp phát hiện file bị thay, thiếu hoặc ghép sai phiên bản. Ký từng file cũng có thể hợp lệ, tùy thiết kế.

### 41.2. Chống rollback/replay

Chữ ký hợp lệ trên một bản phát hành **cũ** vẫn có thể được phát lại. Client cần kiểm tra **version monotonic, expiry, release channel và policy cập nhật** nếu chống rollback là mục tiêu.

### 41.3. Không chỉ kiểm tra hash

Nếu attacker thay cả manifest và cung cấp public key giả, chữ ký vẫn có thể tự khớp. **Trust anchor** phải nằm ngoài dữ liệu attacker có thể thay thế.

### 41.4. Tài liệu đã ký cần đúng ngữ cảnh

Đường dẫn file, kiểu package, nền tảng, tenant và quyền sử dụng cần được ràng buộc để tránh lấy artifact hợp lệ của một môi trường dùng ở môi trường khác.

## 42. Merkle tree: xác thực tập dữ liệu bằng nhiều hash

**Merkle tree** là cây trong đó mỗi node thường chứa hash được tính từ dữ liệu hoặc từ các hash ở node con theo một quy tắc rõ ràng.

Ví dụ bốn khối dữ liệu:

~~~text
                     Root = H(N12 || N34)
                           /         \
                  N12 = H(L1||L2)   N34 = H(L3||L4)
                    /    \             /    \
              L1=H(B1) L2=H(B2)   L3=H(B3) L4=H(B4)
~~~

### 42.1. Lợi ích

Để chứng minh **B3 thuộc tập các block có root đã được xác thực**, người kiểm tra có thể chỉ cần B3 và những hash của node anh em cần thiết để tính lại root, thay vì tải toàn bộ tập dữ liệu.

### 42.2. Độ phức tạp proof

Trong một cây cân bằng với N lá, số hash cần để chứng minh một lá thường ở mức **O(log N)**. Điều này kết nối mật mã với cấu trúc dữ liệu cây và độ phức tạp thuật toán.

### 42.3. Root phải đáng tin

Nếu attacker được tự chọn cả **Merkle root và proof**, họ có thể tạo cả cây giả. Chứng minh chỉ có giá trị khi root được xác thực qua signature, MAC, kênh tin cậy hoặc trạng thái đã cam kết.

### 42.4. Domain separation ở node/lá

Một thiết kế tốt thường phân biệt bytes đại diện cho **leaf** và **internal node**, ví dụ dùng prefix hoặc cách mã hóa độ dài đã chuẩn hóa, tránh những diễn giải mơ hồ giữa các tầng.

### 42.5. Cây Merkle không tự chứng minh dữ liệu mới nhất

Một root cũ vẫn có thể hợp lệ về mặt mật mã. Muốn chống rollback, cần **version, timestamp đáng tin hoặc cơ chế đồng thuận/chính sách cập nhật**.

## 43. Content-addressed storage: tên được tạo từ digest

Một hệ lưu trữ có thể dùng hash nội dung làm định danh:

~~~text
object key = SHA256(content)
~~~

Khi đọc lại, hệ thống băm bytes nhận được và so với object key để phát hiện mismatch.

### 43.1. Hữu ích cho dedup và cache

Hai byte sequences giống nhau có cùng digest nên có thể dùng chung một object theo thiết kế. Đây là cơ chế **content addressing**.

### 43.2. Không tự chứng minh chủ sở hữu

Một attacker có thể tạo nội dung khác rồi tính object key của nội dung đó. Nếu client chỉ biết key do attacker cung cấp thì chưa có xác thực nguồn.

### 43.3. Lộ nội dung khi đầu vào dễ đoán

Nếu object key là hash của một đoạn văn ngắn hoặc dữ liệu riêng tư dễ đoán, attacker có thể thử những nội dung ứng viên rồi so key. **Content addressing không phải encryption hoặc cơ chế giấu danh tính**.

### 43.4. Không thay kiểm tra quyền truy cập

Biết một digest không nên tự là quyền đọc dữ liệu riêng tư. Hệ thống phải có authorization và policy tương ứng.

### 43.5. Độ dài digest và nguy cơ collision

Với một hệ lưu trữ lớn có adversary, cần chọn hash đủ mạnh và giải quyết cách đối phó với collision/mismatch theo mô hình; **đừng dùng CRC32 làm content ID bảo mật**.

## 44. Băm và kiểm tra toàn vẹn trong database

Một ứng dụng có thể lưu:

~~~text
document_id
document_bytes
document_sha256
~~~

Sau này tính lại SHA-256(document_bytes) và so với document_sha256 để phát hiện sai khác theo mô hình.

### 44.1. Giá trị băm và dữ liệu cùng bị sửa thì sao?

Nếu attacker có quyền UPDATE cả cột document_bytes và document_sha256, họ có thể thay cả hai thành cặp nhất quán. Hash **không tự bảo vệ trước người có quyền sửa cả dữ liệu lẫn hash**.

### 44.2. Thiết kế an toàn hơn khi có adversary chủ động

- Ký digest/manifest bởi một dịch vụ ký có private key được bảo vệ ngoài DB.
- Dùng MAC với secret nằm ngoài phạm vi xâm nhập DB.
- Lưu checkpoint/root hash tại nơi được bảo vệ độc lập.
- Tạo audit trail có kiểm soát và chính sách không cho sửa tùy ý.

### 44.3. Chống sửa đổi ở tầng lưu trữ không thay constraints

Hash không tự bảo đảm **student_id tham chiếu tới bản ghi hợp lệ** hoặc **courseId thuộc quyền của người dùng**. Foreign key, unique constraint, schema validation và transaction giải quyết những bất biến khác.

### 44.4. Backup cũng cần xác thực

Một bản backup có thể được lưu cùng digest để phát hiện lỗi truyền/lưu. Nhưng nếu backup và digest cùng bị attacker thay, cần **manifest/chữ ký/secret kiểm chứng độc lập** và quy trình phục hồi tin cậy.

## 45. TLS bảo vệ kết nối, chữ ký bảo vệ artifact

Một trình duyệt tải tài liệu qua HTTPS có thể nhận được bảo vệ TLS trên kết nối giữa browser và endpoint đã được xác thực. Khi dữ liệu được giải mã tại server, proxy hoặc lưu vào disk, trạng thái bảo mật phụ thuộc hệ thống phía trong.

### 45.1. Ranh giới end-to-end

~~~mermaid
flowchart LR
    C["Client"] -->|"TLS connection"| P["Reverse proxy"]
    P -->|"Internal connection"| S["Application service"]
    S --> DB["Database"]
    S --> STORE["Object storage"]
~~~

Nếu TLS kết thúc ở proxy, nội dung có thể được xử lý ở proxy. Việc TLS hợp lệ **không thay kiểm soát truy cập và chữ ký artifact lưu bền vững**.

### 45.2. Khi nào cần chữ ký nội dung ngoài TLS?

- Artifact được tải và chia sẻ qua nhiều CDN/mirror.
- Tài liệu cần xác thực nhà phát hành **sau khi lưu offline**.
- Một bên thứ ba phải xác minh mà không được biết secret.
- Phần mềm/firmware được cập nhật trên thiết bị trong tương lai.

### 45.3. MAC có thể phù hợp cho service nội bộ

Nếu chỉ hai bên tin cậy cần xác thực request, HMAC có thể phù hợp cùng TLS. Nhưng cả hai bên giữ secret nên không có tính công khai kiểm chứng như chữ ký.

### 45.4. Không có một primitive thay được mọi tầng

TLS, MAC, signature, transaction, authorization và audit là **các cơ chế bổ trợ**, không phải những tên khác nhau của cùng một chức năng.

## 46. Thiết kế chứng nhận hoàn thành khóa học có chữ ký

Giả sử nền tảng học tập phát hành chứng nhận:

~~~json
{
  "certificateId": "cert-2026-0042",
  "issuer": "Learning Platform",
  "subjectId": "student-42",
  "courseId": "cs-fundamentals",
  "completedAt": "2026-11-20T09:00:00Z",
  "schemaVersion": 1
}
~~~

### 46.1. Định nghĩa signed payload

Tổ chức cần xác định byte representation của những field quan trọng:

- Certificate ID.
- Issuer identity.
- Subject identifier.
- Course and completion date.
- Version của schema.
- Có thể thêm expiry/revocation pointer hoặc credential status.

### 46.2. Ký bằng private key tổ chức

Chữ ký được tạo bởi một **signing service** có quyền hạn riêng. Nó không nên nằm trực tiếp trong mọi API worker có thể bị ảnh hưởng bởi input người dùng.

### 46.3. Verifier kiểm tra những gì?

1. Schema/canonicalization đúng.
2. Chữ ký hợp lệ với public key phù hợp.
3. Public key gắn với issuer được tin cậy.
4. Algorithm/key ID được policy cho phép.
5. Certificate còn hiệu lực và chưa bị thu hồi nếu hệ thống yêu cầu.
6. Người đưa chứng nhận có quyền dùng nó trong ngữ cảnh kiểm tra.

### 46.4. Chứng nhận thật không phải bằng chứng mọi claim luôn đúng

Nếu hệ thống phát hành sai ngày hoàn thành hoặc account bị chiếm quyền, chữ ký vẫn có thể hợp lệ trên dữ liệu sai nghiệp vụ. **Chữ ký xác thực nguồn gốc và tính toàn vẹn**, không tự xác minh sự thật của mọi thông tin.

### 46.5. Không ký trực tiếp ảnh hiển thị nếu muốn kiểm chứng trường dữ liệu

Một ảnh PNG của certificate có thể chứa text hiển thị, nhưng verifier khó trích xuất metadata chính xác. Có thể ký **structured credential data** rồi tạo PDF/ảnh cho người dùng; hai representation phải được nối với nhau qua quy tắc rõ.

## 47. Khóa riêng, HSM/KMS và giới hạn quyền ký

Dữ liệu ký nhạy cảm nhất thường là **private key** hoặc **MAC secret**, chứ không phải hash/digest công khai.

### 47.1. Least privilege

Một worker chỉ cần **kiểm tra chữ ký** nên chỉ có public key, không được truy cập private key.

### 47.2. Signer tách biệt

Một signing service có thể quản lý private key qua HSM/KMS và chỉ cho phép ký **đúng loại artifact** sau khi trải qua quy trình phê duyệt.

### 47.3. Throttling

Dù key không rời HSM, attacker chiếm được quyền gọi **sign API** vẫn có thể tạo chữ ký hợp lệ. Cần quota, authentication, authorization, approval và audit.

### 47.4. Backup và khôi phục

Chìa khóa ký quan trọng cần quy trình backup/restore và phân quyền hai người hoặc cơ chế tương ứng, nhưng **không được tạo thêm bản private key thiếu bảo vệ** vì tiện vận hành.

### 47.5. Thu hồi và thông báo

Khi key bị nghi lộ, cần có quy trình thu hồi, khóa thay thế, thông báo cho verifier và chính sách kiểm tra artifact cũ. Chỉ đổi một biến môi trường không giải quyết toàn bộ hệ sinh thái.

## 48. Thuật toán và khả năng tương thích

Một hệ thống chạy lâu năm có thể phải hỗ trợ nhiều client, thiết bị và thư viện.

### 48.1. Chọn theo security level và chuẩn

Không tự chế thuật toán để “nhanh hơn”. Chọn theo **tiêu chuẩn đã phân tích, yêu cầu tổ chức, thư viện triển khai, tuổi thọ dữ liệu và đối tượng sử dụng**.

### 48.2. Algorithm agility cần policy

Có thể hỗ trợ nhiều thuật toán trong thời gian migration, nhưng verifier phải có danh sách thuật toán được phép cho từng key/issuer và từ chối format sai.

### 48.3. Không lén downgrade

Một message nói **alg=none** hoặc yêu cầu dùng MD5/SHA-1 không được làm hệ thống bỏ bước kiểm tra chỉ vì client đề xuất.

### 48.4. Crypto agility và post-quantum

Năng lực của đối thủ có thể thay đổi khi máy tính lượng tử thực dụng xuất hiện. Thuật toán hash đối xứng và chữ ký dựa trên RSA/ECC có những ảnh hưởng khác nhau trong các mô hình tính toán lượng tử; hệ thống cần **theo dõi tiêu chuẩn hậu lượng tử và kế hoạch migration** thay vì khẳng định mọi primitive sẽ an toàn mãi.

### 48.5. Không tự nâng kích thước key/digest rồi nghĩ đã đủ

Nếu thuật toán, implementation, RNG, quản lý khóa hoặc trust binding có lỗ hổng, tăng một tham số không nhất thiết giải quyết vấn đề.

## 49. Lỗi triển khai và side-channel

Một giao thức có thể dùng thuật toán tốt nhưng vẫn thất bại khi triển khai.

| Lỗi | Tác động | Hướng khắc phục |
| --- | --- | --- |
| So sánh tag thông thường không bảo vệ timing | Có thể lộ thông tin qua thời gian | compare_digest hoặc API kiểm tra chuẩn |
| Không kiểm tra tag length | Có thể chấp nhận tag rút ngắn bất thường | Cố định length/policy |
| Dùng random không an toàn | Khóa/nonce dễ đoán | CSPRNG và API chuẩn |
| Log private key/MAC secret | Lộ khả năng ký/xác thực | Secret management, lọc log |
| Xác minh JSON đã serialize lại | Sai bytes hoặc tạo lỗ hổng diễn giải | Raw bytes/canonicalization chuẩn |
| Không kiểm tra key binding | Chấp nhận public key attacker | Trust store/certificate verification |
| Bỏ kiểm tra issuer/audience | Token hợp lệ nhưng dùng sai service | Verify claims và context |
| Không chống replay | Side effect lặp | Nonce/sequence/idempotency |
| Dùng chung key cho nhiều chức năng | Cross-protocol reuse | Domain separation/independent keys |
| Không giới hạn đầu vào | CPU/RAM denial of service | Rate/body size/timeout limits |
| Chấp nhận fallback không ký | Downgrade attack | Fail closed |
| Sai xử lý exception | Bỏ qua lỗi Verify | Test negative cases |
| Tự viết RSA/ECDSA | Sai toán, padding, nonce | Thư viện chuẩn |

### 49.1. Fail closed có nghĩa gì?

Khi không xác minh được key, thuật toán, tag hoặc signature, hệ thống cần **từ chối thao tác cần bảo vệ** theo policy. Không chuyển sang “cho qua để người dùng không bị gián đoạn”.

### 49.2. Một lỗi parse cũng là lỗi an toàn

Nếu hai tầng hiểu cùng message khác nhau, dữ liệu có thể được kiểm tra một cách nhưng xử lý theo cách khác. Giữ **một representation có thẩm quyền**, validate input và hạn chế độ phức tạp parser.

### 49.3. Side-channel không chỉ là timing

Cache behavior, branch-dependent code, error messages và resource usage cũng có thể rò thông tin. Dùng thư viện mật mã được kiểm tra và thực hành giảm bề mặt quan sát.

## 50. Kiểm thử mật mã đúng cách

### 50.1. Known-answer tests

Với thuật toán hash, MAC hoặc chữ ký, sử dụng **test vectors công khai đã được tiêu chuẩn hóa** để xác minh implementation và encoding. Không chỉ kiểm tra “tạo tag rồi tự xác minh tag ấy” bởi cả signer và verifier tự cài sai có thể cùng sai.

### 50.2. Negative tests

Một verifier cần từ chối khi:

- Body bị sửa một byte.
- Method/path thuộc phạm vi ký bị sửa.
- Tag/signature bị đổi một byte.
- Key ID không thuộc trust store.
- Timestamp nằm ngoài cửa sổ.
- Nonce/event ID bị lặp.
- Thuật toán không có trong allowlist.
- Token hết hạn/sai audience.
- Signature có định dạng sai.
- Message quá lớn hoặc sai schema.

### 50.3. Kiểm thử canonicalization cross-language

Nếu signer Python và verifier Java/Go, phải bảo đảm cùng bytes. Thử Unicode, newline, số lớn, whitespace, nhiều định dạng query và field duplicate theo hợp đồng.

### 50.4. Kiểm thử rotation

Thử:

- Key active.
- Key verify-only trong giai đoạn chuyển.
- Key bị thu hồi.
- Key ID không tồn tại.
- Tài liệu được ký trước/sau thời điểm rotation.

### 50.5. Đừng dùng private key sản xuất trong bộ test

Dùng khóa riêng test độc lập; tránh commit bất kỳ secret nào đang được dùng để ký dữ liệu thực.

## 51. Hiệu năng: hash, MAC, chữ ký và dữ liệu lớn

### 51.1. Chi phí đọc dữ liệu

Để băm một tệp n byte, phải duyệt dữ liệu phù hợp; chi phí thời gian thường ít nhất O(n) với thuật toán streaming. Network/disk I/O có thể chi phối.

### 51.2. HMAC

HMAC xử lý message và tính thêm phần inner/outer hash theo cấu trúc. Nó thường phù hợp để xác thực nhiều message nhỏ bằng secret chung, nhưng throughput vẫn phụ thuộc CPU/hardware và kích thước payload.

### 51.3. Chữ ký số

Các thuật toán ký/verify có chi phí bất đối xứng đặc thù. Đối với file lớn, nhiều scheme dùng digest nội bộ hoặc quy trình prehash được định nghĩa; **không tự đưa một digest đã băm vào Sign nếu scheme mong đợi raw message mà không xem tài liệu**.

### 51.4. Chi phí kiểm tra nhiều chữ ký

Một hệ phân phối phần mềm có thể kiểm tra manifest một lần rồi hash từng file. Điều này không nhất thiết tương đương việc yêu cầu mỗi byte tải về phải qua một phép chữ ký public-key riêng.

### 51.5. Không đặt hiệu năng trên tính đúng

Một cắt ngắn HMAC tag từ 32 byte xuống 2 byte để tiết kiệm băng thông làm giảm đáng kể khả năng chống giả mạo. Chọn tag length phải dựa trên phân tích bảo mật, không chỉ số byte tiết kiệm.

## 52. Khi tag bị rút ngắn

Giả sử một MAC có tag đầy đủ n bit nhưng giao thức chỉ truyền t bit đầu.

### 52.1. Đoán tag

Trong một mô hình đơn giản với tag lý tưởng và một message mới, xác suất đoán đúng một tag t-bit trong một lần thử xấp xỉ:

\[
P_{\text{forge}}\approx 2^{-t}.
\]

Với q lần đoán độc lập khi q nhỏ so với \(2^t\), xác suất thành công xấp xỉ:

\[
P_{\text{forge in q trials}}\approx \frac{q}{2^t}.
\]

Các biểu thức là **minh họa đơn giản** và không thay bound bảo mật chính xác của từng MAC, khóa, số message hoặc chính sách chấp nhận.

### 52.2. Ví dụ 16-bit tag

\(2^{16}=65536\) khả năng. Một tag 16 bit quá ngắn cho nhiều dịch vụ đối mặt adversary vì kẻ tấn công có thể thực hiện nhiều phép thử.

### 52.3. Rate limiting giúp nhưng không thay bit bảo mật

Giới hạn thử giảm cơ hội brute force, nhưng vẫn cần chọn tag đủ dài và key/algorithm đúng.

### 52.4. Không áp công thức tag MAC cho mọi chữ ký

Chữ ký số có định dạng và mức bảo mật khác; không thể cắt bớt bytes chữ ký tùy ý rồi dùng công thức tag HMAC để tuyên bố an toàn.

## 53. Case study: bảo vệ một nền tảng học tập

Một hệ thống học tập có các thành phần:

~~~mermaid
flowchart TD
    UI["Ứng dụng người học"] --> API["Learning API"]
    API --> DB["Database"]
    API --> SIGNER["Certificate signing service"]
    API --> WEBHOOK["Webhook receiver"]
    SIGNER --> CERT["Signed credentials"]
    PUBLISH["Release pipeline"] --> MANIFEST["Signed content manifest"]
    MANIFEST --> CDN["CDN / object storage"]
    WEBHOOK --> PAY["Payment / partner events"]
~~~

Nhu cầu cụ thể:

1. Người học tải PDF bài giảng đúng bản phát hành.
2. Dịch vụ đối tác gửi webhook cập nhật trạng thái thanh toán.
3. Tổ chức phát chứng nhận hoàn thành khóa học.
4. Người học đăng nhập bằng mật khẩu.
5. Dữ liệu điểm thi được truyền và lưu an toàn.

### 53.1. PDF: hash + signed manifest

Pipeline tính SHA-256 cho PDF, gắn digest, size, path, version vào manifest được ký bằng private key của nhà phát hành. Client tin public key qua kênh đã xác thực, kiểm tra manifest rồi so hash tệp tải về.

**Hash giúp phát hiện thay đổi; signature giúp xác thực nhà phát hành manifest.**

### 53.2. Webhook: HMAC + chống replay

Đối tác và webhook receiver chia sẻ secret K qua secret manager. Receiver:

- Nhận raw bytes.
- Kiểm tra schema và kích thước tối đa theo chính sách.
- Tính HMAC đúng format provider.
- So tag bằng API thích hợp.
- Kiểm tra timestamp.
- Dùng event ID/transaction để dedup.
- Chỉ áp dụng business state transition được phép.

**HMAC không tự chống gửi lại cùng request hợp lệ.**

### 53.3. Chứng nhận học tập: Ed25519 signature

Signing service giữ private key; người học hoặc nhà tuyển dụng nhận certificate data, signature và key ID. Verifier có public key được gắn với tổ chức và kiểm tra chữ ký, issuer, hiệu lực/thu hồi và context.

**Không chia sẻ private key cho bên kiểm tra.**

### 53.4. Mật khẩu: Argon2id + salt

Cơ sở dữ liệu lưu password hash theo thuật toán và tham số chuyên dụng, có salt riêng. Không lưu plain password hoặc chỉ SHA-256(password).

### 53.5. Điểm thi: TLS/AEAD + authorization

Dữ liệu cần bí mật được bảo vệ khi truyền qua TLS và khi lưu bằng kiểm soát truy cập và/hoặc mã hóa phù hợp. MAC/chữ ký không đủ vì chúng không che nội dung.

### 53.6. Logging và audit

Gắn request ID, certificate ID và key ID để truy vết; không ghi HMAC secrets, private keys, mật khẩu, bearer tokens hay những thông tin nhạy cảm không cần thiết.

### 53.7. Vòng đời khóa

Có key rotation, certificate/credential revocation policy, key ID, key inventory và quy trình xử lý sự cố. Dữ liệu cũ vẫn cần xác minh theo những chính sách đã công bố.

### 53.8. Kết luận tình huống

Cùng một nền tảng cần **nhiều primitive khác nhau**, vì mỗi luồng dữ liệu có bên xác minh, độ nhạy cảm, trust anchor và yêu cầu về thời gian/hiệu ứng khác nhau.

## 54. Bảng quyết định chọn công cụ

| Câu hỏi thực tế | Công cụ chính nên cân nhắc | Công cụ không thay thế được |
| --- | --- | --- |
| Kiểm tra file có khớp digest đã xác thực | SHA-256 hoặc hash phù hợp | Hash không khóa không xác thực nhà phát hành |
| Kiểm tra lỗi bit vô tình không có adversary | Checksum/CRC | Không dùng CRC như chữ ký |
| Hai service cùng giữ secret, cần xác thực message | HMAC/MAC phù hợp | Không có public verification |
| Webhook có thể bị replay | HMAC + timestamp/event dedup | HMAC đơn lẻ không đủ |
| Nhiều người cần xác minh tài liệu mà không được ký | Digital signature | MAC shared key không phù hợp |
| Muốn chứng minh public key thuộc issuer | Certificate/trust store/pinning phù hợp | Signature hợp lệ với key tùy ý không đủ |
| Nội dung cần bí mật và toàn vẹn | TLS/AEAD + key management | Hash/signature đơn lẻ không che dữ liệu |
| Lưu password để xác thực | Password KDF (Argon2id hoặc lựa chọn phù hợp) | SHA-256 đơn giản hoặc HMAC không thay password KDF |
| Đảm bảo một webhook chỉ gây effect một lần | Unique event ID + transaction | Signature không chống replay |
| Kiểm tra bản cập nhật phần mềm | Signed manifest + hash + anti-rollback | HTTPS và hash chưa đủ mọi tình huống |
| Xác thực tập nhiều block mà không tải hết | Merkle proof với root tin cậy | Root tùy ý không bảo đảm tính xác thực |
| Chống dữ liệu bị ghi đè đồng thời | Version/If-Match/transaction | Chữ ký không thay concurrency control |
| Chứng minh thời điểm ký | Timestamping đáng tin + audit | Timestamp tự ghi trong payload không đủ |
| Bảo vệ dữ liệu DB trước attacker sửa cả hash và row | MAC/signature với key ngoài DB | Hash lưu cùng dữ liệu không đủ |
| Hỗ trợ thay khóa khi sự cố | Key IDs, allowlist, rotation/revocation | Cứ chấp nhận alg/key do client chọn là nguy hiểm |

## 55. Những hiểu nhầm phổ biến

| Hiểu nhầm | Vì sao sai hoặc thiếu | Cách hiểu đúng |
| --- | --- | --- |
| “SHA-256 là mã hóa” | Hash không có thao tác giải mã ngược tổng quát | Hash tạo digest |
| “Hash trùng nghĩa chắc chắn an toàn” | Digest kỳ vọng có thể cũng bị thay | Phải có nguồn hash đáng tin |
| “Hash đủ dài tự chứng minh người gửi” | Bất kỳ ai cũng tính hash | MAC/chữ ký cho authenticity |
| “CRC có thể ký file” | CRC không chống adversary chủ động | Dùng cryptographic primitives |
| “Preimage và collision cùng độ khó” | Birthday bound khác | Phân biệt \(2^n\) và \(2^{n/2}\) |
| “MD5 vẫn phù hợp nếu chỉ cần nhanh” | Collision attacks thực tế | Tránh cho mục đích bảo mật |
| “SHA-256(password) đã an toàn” | Password entropy thấp, hash quá nhanh | Argon2id + salt |
| “Salt phải giữ bí mật” | Salt thường công khai và riêng từng bản ghi | Pepper mới là secret bổ sung |
| “HMAC là SHA256(key||message)” | Cấu trúc khác và có thể length-extension | Dùng HMAC chuẩn |
| “HMAC giấu dữ liệu” | MAC không mã hóa plaintext | Dùng TLS/AEAD nếu cần bí mật |
| “HMAC chứng minh chỉ bên gửi tạo message” | Bên nhận giữ cùng secret cũng có thể MAC | Hạn chế về tác giả |
| “HMAC hợp lệ thì request chưa từng được gửi” | Replay giữ nguyên tag | Nonce/idempotency |
| “Timestamp tự chống replay” | Replay vẫn được trong cửa sổ | Dedup bền vững |
| “HMAC JSON parse lại rồi tính vẫn đúng” | Bytes có thể thay | Raw bytes/canonical spec |
| “Dùng một key cho mọi API là tiện” | Cross-context và blast radius | Tách key/domain separation |
| “Chữ ký số mã hóa message bằng private key” | Scheme hiện đại không tương đương | Dùng Sign/Verify chuẩn |
| “Có signature và public key kèm theo là đủ” | Attacker có thể đưa key của họ | Trust binding |
| “Signature có nghĩa tài liệu là sự thật” | Có thể ký dữ liệu nghiệp vụ sai | Kiểm tra quy trình/issuer |
| “Ed25519 không cần bảo vệ private key” | Ai chiếm key đều ký được | HSM/KMS, least privilege |
| “JWT là encrypted JSON” | JWS thường chỉ encoded + signed | Payload có thể đọc |
| “Chỉ cần verify signature là được chấp nhận token” | Có thể sai issuer/audience/expiry | Verify claims và policy |
| “CORS/TLS thay được chữ ký artifact” | Khác ranh giới/mục tiêu | Defense in depth |
| “Merkle root tự xác thực tất cả” | Root phải đáng tin | Signed/trusted root |
| “Ký file có nghĩa không thể phát lại bản cũ” | Chữ ký cũ vẫn hợp lệ | Version/anti-rollback |
| “Key rotation chỉ việc đổi secret” | Verifiers và artifact cũ bị ảnh hưởng | Key IDs/transition/revocation |
| “Constant-time compare sửa mọi timing bug” | Có thể rò ở parse/branch khác | Cả đường verify phải an toàn |
| “Hash 256 bit luôn có 256-bit collision security” | Collision bound lý tưởng khoảng 128 bit | Phân biệt mục tiêu |
| “Signature tự tạo chống chối bỏ pháp lý” | Cần danh tính, chính sách, audit | Xem trust/evidence model |

## 56. Bài tập vận dụng

### Bài 1 — Chọn mục tiêu bảo mật

Một nền tảng có ba nhu cầu: phát hiện tệp tải bị sửa, xác thực webhook đối tác và chứng minh chứng nhận do tổ chức phát hành. Mỗi nhu cầu nên dùng công cụ chính nào?

### Bài 2 — Độ dài digest

SHA-256 có bao nhiêu bit, bao nhiêu byte và bao nhiêu ký tự hex khi hiển thị đầy đủ?

### Bài 3 — Hash không phải mật mã hóa

Vì sao không thể dùng SHA-256(message) như một phương pháp giữ bí mật message?

### Bài 4 — Preimage, second preimage và collision

Phân biệt ba bài toán. Với hash lý tưởng 256 bit, ước lượng chi phí collision so với preimage brute-force là bao nhiêu?

### Bài 5 — SHA-1, MD5 và CRC

Nếu đang xây hệ thống ký bản phát hành phần mềm mới, vì sao không nên chọn MD5, SHA-1 hoặc CRC32 để làm cơ sở chống giả mạo?

### Bài 6 — Checksum từ cùng server bị chiếm quyền

Người dùng tải software.zip và software.zip.sha256 từ cùng server bị attacker kiểm soát, hash so khớp. Có thể kết luận file là bản phát hành thật không? Cần gì bổ sung?

### Bài 7 — Băm tệp lớn

Một file 5 GiB cần tính SHA-256. Tại sao nên đọc theo chunk? Có làm giảm số byte phải xử lý không?

### Bài 8 — Mật khẩu

Vì sao lưu SHA256(password) không phải lựa chọn phù hợp? Salt và Argon2id có vai trò gì?

### Bài 9 — MAC so với hash

Attacker sửa JSON rồi tự tính SHA-256 mới. Vì sao server chỉ so SHA-256(body) với digest attacker gửi không có xác thực nguồn?

### Bài 10 — HMAC

Hãy nêu các bước tạo/kiểm tra HMAC-SHA256 bằng thư viện Python. Vì sao phải dùng compare_digest?

### Bài 11 — Shared secret

A gửi HMAC cho B, cả hai biết khóa K. Một bên thứ ba có thể chứng minh chắc chắn chỉ A đã tạo HMAC ấy không? Vì sao?

### Bài 12 — Replay webhook

Một request có HMAC hợp lệ và timestamp nằm trong 5 phút được gửi lại hai lần. Cần kiểm tra gì ngoài HMAC để tránh xử lý cùng khoản thanh toán hai lần?

### Bài 13 — Canonicalization

Tại sao hai JSON có cùng trường/giá trị nhưng thứ tự field khác nhau có thể có signature khác? Đề xuất hai cách giải quyết.

### Bài 14 — Length extension

Vì sao không nên dùng SHA256(secret||message) như MAC tự chế? Nên dùng gì thay thế?

### Bài 15 — Chữ ký số

Trong cơ chế chữ ký số, ai giữ private key và ai cần public key? Có thể dùng chữ ký để che nội dung tài liệu không?

### Bài 16 — Public key giả

Client nhận tài liệu, signature và public key cùng từ một nguồn không đáng tin. Verify thành công. Điều đó chứng minh được gì và chưa chứng minh được gì?

### Bài 17 — AEAD và replay

AES-GCM bảo vệ bí mật và toàn vẹn theo mô hình đúng. Vậy phát lại nguyên nonce+ciphertext+tag có nhất thiết bị từ chối không? Cần cơ chế bổ sung gì?

### Bài 18 — Merkle tree

Một hệ thống có 1024 block dữ liệu được đưa vào Merkle tree cân bằng. Số hash siblings trong một inclusion proof điển hình ở bậc độ lớn nào? Vì sao root phải được xác thực?

### Bài 19 — JWT và khóa ký

Một JWT có chữ ký hợp lệ nhưng **audience sai** hoặc public key không thuộc issuer tin cậy. Có được chấp nhận token không? Vì sao?

### Bài 20 — Thiết kế đầy đủ

Một nền tảng học tập cần lưu mật khẩu, tiếp nhận webhook thanh toán, phát hành chứng nhận, phân phối file bài giảng qua CDN và kiểm tra kết quả học tập riêng tư. Hãy đề xuất cơ chế bảo vệ từng luồng, quản lý khóa, chống replay và cách thử nghiệm lỗi.

## 57. Gợi ý lời giải

**Bài 1.** Tệp tải: SHA-256 so với **digest từ nguồn đã xác thực**. Webhook: HMAC hoặc chữ ký theo provider cùng chống replay. Chứng nhận: chữ ký số bằng private key tổ chức, verifier dùng public key được tin cậy.

**Bài 2.** **256 bit**, **32 byte**, **64 ký tự hex**. Hex là cách biểu diễn, không tăng độ mạnh digest.

**Bài 3.** Hash không có giải mã và không nhằm che thông điệp; message dễ đoán có thể bị thử và so digest. Cần mã hóa/TLS/AEAD theo môi trường để giữ bí mật.

**Bài 4.** Preimage: tìm message cho digest; second preimage: tìm message khác cho một message đã định; collision: tìm bất kỳ hai message khác nhau cùng digest. Với 256 bit lý tưởng, preimage brute-force khoảng \(2^{256}\), collision khoảng \(2^{128}\).

**Bài 5.** CRC không chống đối thủ chủ động; MD5/SHA-1 có các điểm yếu collision đã được chứng minh. Chọn hash hiện đại và **ký manifest/artifact bằng scheme chuẩn** theo chính sách.

**Bài 6.** Không. Attacker có thể sửa cả ZIP và checksum. Cần manifest/chữ ký với public key đáng tin hoặc digest qua kênh tin cậy độc lập, cộng kiểm tra phiên bản/anti-rollback khi cần.

**Bài 7.** Đọc chunk giảm RAM phải dùng, không cần tải cả 5 GiB vào bộ nhớ. Nhưng vẫn phải đọc và băm toàn bộ bytes tương ứng, thời gian thường O(n).

**Bài 8.** SHA-256 quá nhanh và mật khẩu có entropy thấp, dễ bị đoán offline. Dùng password hashing chuyên dụng như **Argon2id** với tham số bảo vệ và salt ngẫu nhiên riêng cho mỗi bản ghi; salt giúp tránh tái sử dụng bảng đoán trước và hash trùng.

**Bài 9.** Cả body và digest đều do attacker chọn, nên họ luôn tính được cặp phù hợp. Cần **HMAC với secret không lộ**, chữ ký số hoặc một kênh xác thực theo mục tiêu.

**Bài 10.** Dùng **hmac.new(secret, raw_message, hashlib.sha256).digest()**; bên nhận tính tag kỳ vọng trên cùng bytes và kiểm tra bằng **hmac.compare_digest** để giảm rủi ro timing leak trong so sánh. Cần thêm kiểm tra độ dài, thuật toán và replay.

**Bài 11.** Không. B cũng có K và có thể tạo một tag hợp lệ, nên bên thứ ba không thể chứng minh chỉ A là tác giả bằng HMAC ấy. Chữ ký số phù hợp hơn nếu cần public verification và trust binding.

**Bài 12.** Dùng **event ID/operation ID** với unique constraint và transaction để dedup, hoặc nonce/sequence có lưu trạng thái. Timestamp chỉ giới hạn cửa sổ, không ngăn replay trong cửa sổ.

**Bài 13.** Hash/MAC/signature tính trên bytes; order/whitespace thay đổi bytes. Có thể **verify raw bytes** đúng như signer ký, hoặc dùng canonical serialization specification thống nhất giữa các bên.

**Bài 14.** Một số prefix-MAC đơn giản dựa trên hash Merkle–Damgård có thể bị length-extension trong điều kiện phù hợp. Dùng **HMAC-SHA256**, không tự ghép secret và message.

**Bài 15.** Signer bảo vệ **private key**; verifier dùng **public key đã được tin cậy**. Signature không che nội dung; muốn bí mật cần mã hóa phù hợp.

**Bài 16.** Verify thành công chỉ chứng minh chữ ký khớp với public key được đưa kèm; nếu attacker tự tạo key/signature, nó không chứng minh issuer thật. Cần certificate/trust store/pinning hoặc kênh xác thực khóa công khai.

**Bài 17.** Không nhất thiết bị từ chối; nguyên bộ dữ liệu xác thực vẫn có thể verify lại. Cần nonce/sequence tracking, idempotency event ID hoặc protocol state để chống replay.

**Bài 18.** Với 1024 = \(2^{10}\) lá trong cây nhị phân cân bằng, inclusion proof điển hình cần khoảng **10 hash siblings**, tức O(log N). Root cần được tin cậy; attacker tự chọn root và proof thì không chứng minh được nguồn gốc.

**Bài 19.** Không. Token phải thỏa **issuer, audience, expiry, key binding và chính sách quyền**. Verify một chữ ký bằng khóa không thuộc issuer tin cậy hoặc payload sai audience không đủ để chấp nhận.

**Bài 20.** Mật khẩu dùng Argon2id+salt. Webhook xác thực HMAC trên raw bytes, kiểm tra timestamp và dedup event ID trong transaction. Chứng nhận dùng Ed25519 hoặc scheme phù hợp, private key bảo vệ trong signer/KMS, verifier tin public key qua trust store. CDN phân phối file kèm SHA-256 và **signed manifest** có version/expiry. Kết quả riêng tư dùng HTTPS/TLS, authorization và mã hóa lưu trữ phù hợp. Quản lý key ID, rotation, revocation, phân quyền tối thiểu, không log secrets. Kiểm thử sửa một byte, key giả, chữ ký sai, replay, hết hạn, key rotation, canonicalization khác nhau và dữ liệu quá lớn.

## 58. Checklist tự đánh giá

### Mục tiêu và mô hình đe dọa

- [ ] Đã phân biệt toàn vẹn, xác thực, bí mật và quy trách nhiệm?
- [ ] Có biết ai được sửa dữ liệu, ai được kiểm tra và ai giữ khóa?
- [ ] Có xác định nguồn tin cậy của digest/public key?
- [ ] Có phân biệt lỗi vô tình với attacker chủ động?
- [ ] Có biết dữ liệu được tính bảo vệ ở tầng bytes nào?

### Hàm băm

- [ ] Nêu được preimage/second preimage/collision?
- [ ] Biết birthday bound của hash n-bit lý tưởng?
- [ ] Không dùng MD5/SHA-1 cho mục đích yêu cầu collision resistance?
- [ ] Không dùng hash không khóa để xác thực người gửi?
- [ ] Không dùng SHA-256 đơn thuần để lưu mật khẩu?
- [ ] Có tính hash tệp lớn theo streaming khi phù hợp?
- [ ] Có kiểm tra digest từ nguồn đáng tin cậy?

### MAC và HMAC

- [ ] Dùng HMAC/MAC được chuẩn hóa, không tự ghép key/message?
- [ ] Khóa đủ ngẫu nhiên, có scope và được bảo vệ?
- [ ] Verifier tính tag trên chính xác bytes đã được ký?
- [ ] Có quy định method/path/timestamp/body được bao phủ?
- [ ] Có so sánh tag bằng API thích hợp và validate length?
- [ ] Có ngăn replay bằng nonce/event ID/sequence?
- [ ] Có kế hoạch key rotation, key IDs và thu hồi?
- [ ] Có tách key hoặc domain cho các mục tiêu khác nhau?

### Chữ ký số và PKI

- [ ] Phân biệt private key và public key?
- [ ] Không gửi private key cho verifier?
- [ ] Có trust binding để xác thực public key/issuer?
- [ ] Có dùng scheme chuẩn như Ed25519/ECDSA/RSA-PSS?
- [ ] Không tự viết thuật toán ký/xác minh bằng tay?
- [ ] Có kiểm tra algorithm allowlist và context?
- [ ] Có kiểm tra expiry/revocation khi nghiệp vụ yêu cầu?
- [ ] Không mặc định signature tạo confidentiality hoặc tính đúng nghiệp vụ?
- [ ] Có kế hoạch kiểm chứng artifact cũ sau rotation?

### Hệ thống thực tế

- [ ] Dùng TLS/AEAD khi nội dung cần bí mật?
- [ ] Không coi TLS là chữ ký artifact offline?
- [ ] Dùng signed manifest/content hash khi phân phối qua CDN/mirror?
- [ ] Có anti-rollback/version nếu nội dung cũ không được chấp nhận?
- [ ] Không coi idempotency là tính chất của HMAC/signature?
- [ ] Có kiểm soát quyền API và giao dịch dữ liệu?
- [ ] Có test forged/replayed/expired/malformed messages?
- [ ] Có giám sát signing operations và key usage?
- [ ] Không ghi key, token, mật khẩu hoặc dữ liệu nhạy cảm vào log?

## 59. Tổng kết

**Hàm băm mật mã, MAC và chữ ký số bảo vệ những mục tiêu có liên quan nhưng không thể hoán đổi tùy ý.** Cryptographic hash như SHA-256 tạo digest giúp xác minh dữ liệu có trùng với giá trị kỳ vọng, nhưng **không xác thực nhà phát hành nếu digest cũng do bên không đáng tin cung cấp**. MAC như HMAC thêm một secret chung để xác thực bytes giữa các bên giữ khóa, nhưng **không che nội dung, không tự chống replay và không tạo bằng chứng tác giả công khai** vì các bên đều biết secret có thể tạo tag.

**Chữ ký số** cho phép người giữ private key tạo chữ ký và các bên có **public key được tin cậy** kiểm tra. Lợi ích này đặc biệt phù hợp để xác minh tài liệu, chứng nhận và bản phát hành phần mềm qua nhiều bên; tuy nhiên chữ ký không tự mã hóa dữ liệu và không tự chứng minh mọi claim nghiệp vụ là đúng. **PKI, key binding, certificate policy, canonicalization, rotation và revocation** là phần thiết yếu của việc dùng chữ ký an toàn.

Khi cần **bí mật**, dùng các cơ chế mã hóa/TLS/AEAD phù hợp. Khi lưu **mật khẩu**, dùng password hashing chuyên dụng và salt. Khi cần tránh xử lý một giao dịch hai lần, thêm **nonce, idempotency key, unique constraint và transaction**; việc một request có HMAC/chữ ký hợp lệ không chứng minh nó chưa được phát lại. Khi cần bảo vệ nhiều file hoặc các khối dữ liệu lớn, có thể kết hợp **signed manifest, hash và Merkle tree**, với root/digest kỳ vọng từ nguồn đáng tin cậy.

Trong thực hành, hãy luôn xác định **thông điệp được bảo vệ là những byte nào, ai giữ secret/private key, verifier tin public key từ đâu, dữ liệu còn hiệu lực hay không, và attacker có thể phát lại hoặc đổi ngữ cảnh như thế nào**. Trả lời rõ những câu hỏi đó là bước quan trọng để dùng mật mã đúng mục đích và xây dựng hệ thống thông tin có thể tin cậy.

