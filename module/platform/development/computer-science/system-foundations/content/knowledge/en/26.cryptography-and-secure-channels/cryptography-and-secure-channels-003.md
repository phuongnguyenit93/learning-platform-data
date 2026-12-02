# Mã hóa đối xứng, nonce, IV và mã hóa có xác thực

Một ứng dụng gửi dữ liệu qua mạng hoặc lưu thông tin nhạy cảm trên đĩa cần ngăn người không có quyền đọc nội dung. Nhưng chỉ che nội dung thôi chưa đủ: kẻ tấn công có thể sửa ciphertext, tráo thứ tự bản tin, phát lại một yêu cầu cũ hoặc thay đổi metadata mà ứng dụng không nhận ra. Một thiết kế mật mã an toàn phải xác định rõ dữ liệu nào cần bí mật, dữ liệu nào cần được bảo vệ toàn vẹn, cách tạo và quản lý khóa, cũng như cách dùng đúng nonce hoặc IV cho từng thuật toán.

**Mã hóa đối xứng (symmetric encryption)** dùng cùng một khóa bí mật (hoặc khóa suy ra từ cùng bí mật) cho quá trình mã hóa và giải mã. Nó thường nhanh, phù hợp mã hóa lượng dữ liệu lớn và là thành phần cốt lõi trong lưu trữ an toàn, giao thức mạng và hệ thống sao lưu. Tuy nhiên, một thuật toán mã hóa khối như AES không tự quyết định cách xử lý thông điệp dài, cách tạo IV/nonce hay cách xác thực dữ liệu. Những điều đó phụ thuộc **mode of operation** và giao thức sử dụng.

Bài học tập trung vào mã hóa đối xứng, phân biệt IV và nonce, cách các mode như CBC, CTR, GCM hoạt động, và vì sao **AEAD (Authenticated Encryption with Associated Data)** thường là lựa chọn mặc định cho ứng dụng mới. Các ví dụ minh họa dùng AES-GCM trong Python với thư viện mật mã đã được kiểm thử; không tự xây dựng thuật toán hoặc giao thức mật mã từ các phép toán cơ bản.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích mã hóa đối xứng và phân biệt thuật toán, mode, khóa, bản rõ và bản mã.
2. Mô tả AES và lý do cần mode để mã hóa thông điệp dài hơn một block.
3. Phân biệt IV và nonce theo yêu cầu của CBC, CTR và GCM.
4. Giải thích hậu quả của việc tái sử dụng nonce/IV không đúng quy tắc.
5. Mô tả AEAD, AAD, authentication tag và quy trình xác minh trước khi sử dụng bản rõ.
6. So sánh AES-GCM, ChaCha20-Poly1305, CBC và CTR ở mức lựa chọn ứng dụng.
7. Nhận diện rủi ro padding oracle, nonce collision, replay và quản lý khóa.
8. Viết ví dụ mã hóa/giải mã có xác thực bằng thư viện chuẩn, đồng thời xử lý lỗi xác thực đúng cách.

## 1. Mã hóa đối xứng là gì?

### 1.1. Bản rõ, bản mã và khóa

Mã hóa biến dữ liệu có thể đọc được thành dữ liệu không thể hiểu nếu không có khóa phù hợp:

- **Plaintext (bản rõ):** dữ liệu gốc, ví dụ nội dung tệp hoặc thông điệp.
- **Ciphertext (bản mã):** kết quả sau khi mã hóa.
- **Key (khóa):** bí mật được thuật toán dùng để mã hóa/giải mã.
- **Encryption:** phép biến đổi bản rõ thành bản mã.
- **Decryption:** phép biến đổi bản mã trở lại bản rõ.

Với thuật toán đối xứng, có thể biểu diễn khái quát:

\[
C = E_K(P), \qquad P = D_K(C)
\]

Trong đó \(P\) là bản rõ, \(C\) là bản mã, \(K\) là khóa, \(E\) là thuật toán mã hóa và \(D\) là thuật toán giải mã.

~~~text
                 Khóa bí mật K
                 /          \
                ▼            ▼
Plaintext ──> Encrypt      Decrypt <── Ciphertext
                │            ▲
                └─ Ciphertext┘
~~~

Hai bên cần có cùng khóa bí mật hoặc cách lấy được khóa tương ứng. Việc trao đổi khóa an toàn là một vấn đề riêng: nếu kẻ tấn công lấy được khóa, mã hóa mạnh đến đâu cũng không bảo vệ được dữ liệu.

### 1.2. Vì sao dùng mã hóa đối xứng?

Ưu điểm:

- Hiệu năng cao, phù hợp dữ liệu lớn và luồng dữ liệu liên tục.
- Chi phí tính toán thường thấp hơn các phép toán khóa công khai cho cùng mục đích mã hóa dữ liệu.
- Có thể dùng trong mã hóa ổ đĩa, cơ sở dữ liệu, tệp, bản sao lưu và kênh mạng.

Thách thức:

- Hai bên phải chia sẻ khóa bí mật an toàn.
- Khóa cần được lưu trữ, phân quyền, luân chuyển và thu hồi.
- Nếu dùng sai mode hoặc nonce/IV, thuật toán mạnh vẫn có thể tạo ra hệ thống dễ bị tấn công.
- Mã hóa đơn thuần thường không phát hiện được việc ciphertext bị sửa.

### 1.3. Thuật toán không phải mode

Cần phân biệt ba lớp:

| Thành phần | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Cipher / thuật toán** | Phép biến đổi mật mã cốt lõi là gì? | AES, ChaCha20 |
| **Mode / cách vận hành** | Dùng cipher để xử lý thông điệp dài và nhiều block ra sao? | CBC, CTR, GCM |
| **Protocol / định dạng bản tin** | Khóa, nonce, tag, phiên bản và dữ liệu được đóng gói thế nào? | TLS record, định dạng tệp mã hóa do ứng dụng quy định |

AES là một block cipher; nó xử lý từng block có kích thước cố định. Để mã hóa một tệp dài, cần mode hoặc cấu trúc mã hóa thích hợp. Không nên dùng AES như thể một lời gọi mã hóa một block có thể tự xử lý mọi thông điệp dài.

## 2. AES và block cipher

### 2.1. AES là gì?

**AES (Advanced Encryption Standard)** là block cipher đối xứng được sử dụng rộng rãi. AES có kích thước block cố định 128 bit (16 byte), với các kích thước khóa chuẩn:

- AES-128: khóa 128 bit.
- AES-192: khóa 192 bit.
- AES-256: khóa 256 bit.

Kích thước khóa không làm thay đổi kích thước block. AES-256 vẫn xử lý block 128 bit; số vòng biến đổi bên trong khác AES-128 và AES-192.

AES là thuật toán được chuẩn hóa và phân tích rộng rãi. Trong ứng dụng, nên dùng thư viện mật mã được duy trì, có triển khai phù hợp nền tảng và cung cấp API cấp cao. Tránh tự viết AES, tự triển khai mode hoặc tự thiết kế cách padding.

### 2.2. Vì sao cần mode of operation?

Nếu một thông điệp dài hơn 16 byte, nó gồm nhiều block. Cách xử lý từng block ảnh hưởng đến việc:

- Hai block bản rõ giống nhau có tạo ra block bản mã giống nhau không.
- Một lỗi ở block này có ảnh hưởng đến block khác không.
- Có cần IV/nonce hay không.
- Có thể mã hóa/giải mã song song không.
- Có xác thực để phát hiện ciphertext bị sửa hay không.

Một mode không phù hợp có thể làm lộ cấu trúc dữ liệu hoặc cho phép sửa bản mã mà không bị phát hiện.

### 2.3. ECB không phù hợp để mã hóa dữ liệu thông thường

**ECB (Electronic Codebook)** mã hóa từng block độc lập bằng cùng khóa. Hai block bản rõ giống nhau sẽ cho hai block bản mã giống nhau. Vì vậy, các mẫu lặp trong dữ liệu có thể lộ ra qua cấu trúc ciphertext.

~~~text
Plaintext blocks:     [A] [B] [A] [C] [B]
                         │   │   │   │   │
ECB cùng khóa:        [X] [Y] [X] [Z] [Y]

Mẫu block lặp vẫn nhìn thấy trong ciphertext.
~~~

ECB có thể hữu ích trong một số tình huống rất chuyên biệt với dữ liệu được cấu trúc và phân tích riêng, nhưng **không dùng ECB để mã hóa tệp, ảnh hoặc thông điệp thông thường**. Các phần tiếp theo tập trung vào những mode có IV/nonce và/hoặc xác thực.

## 3. IV và nonce: giống nhau ở điểm nào, khác nhau ở đâu?

### 3.1. IV (Initialization Vector)

**IV** là giá trị khởi tạo được dùng cùng khóa trong một mode mã hóa. Nó thường không cần bí mật và có thể được gửi cùng ciphertext, nhưng phải đáp ứng yêu cầu cụ thể của mode.

IV giúp tránh việc cùng khóa và cùng bản rõ luôn tạo ra cùng kết quả, hoặc giúp khởi tạo chuỗi biến đổi của mode. Một IV không phải là khóa và không thay thế khóa bí mật.

### 3.2. Nonce (number used once)

**Nonce** là giá trị được dùng một lần theo quy tắc của một giao thức/thuật toán. Trong các mode như CTR và GCM, điều quan trọng là không lặp lại nonce dưới cùng một khóa. Nonce thường không cần bí mật; nó cần đáp ứng điều kiện duy nhất (unique) hoặc điều kiện cụ thể do mode quy định.

Tên gọi IV và nonce đôi khi được dùng thay thế trong tài liệu hoặc API. Điều cần nhớ là **yêu cầu an toàn phụ thuộc mode**, không phụ thuộc riêng vào nhãn “IV” hay “nonce”.

### 3.3. Bảng quy tắc quan trọng

| Mode | Giá trị khởi tạo | Yêu cầu cốt lõi |
| --- | --- | --- |
| **CBC** | IV dài đúng một block (AES: 16 byte) | IV cần không dự đoán được trước khi tạo bản rõ/ciphertext theo mô hình an toàn CBC; thường tạo ngẫu nhiên bằng CSPRNG và không tái sử dụng |
| **CTR** | Counter block/nonce và bộ đếm | Không được tái sử dụng cùng luồng counter block dưới cùng khóa; cần đảm bảo các counter block không trùng |
| **GCM** | Nonce | Phải duy nhất dưới cùng khóa; nonce 96 bit là lựa chọn thông dụng được khuyến nghị |
| **ChaCha20-Poly1305** | Nonce 96 bit | Không tái sử dụng nonce dưới cùng khóa |

IV/nonce thường được lưu hoặc truyền cùng ciphertext. Kẻ tấn công biết IV/nonce không có nghĩa họ biết khóa. Tuy nhiên, nếu giá trị này bị lặp hoặc tạo theo quy tắc sai, tính an toàn có thể suy giảm nghiêm trọng.

### 3.4. Dùng bộ sinh số ngẫu nhiên mật mã

Khi mode yêu cầu IV ngẫu nhiên hoặc ứng dụng chọn nonce ngẫu nhiên, phải dùng **cryptographically secure random number generator (CSPRNG)** do hệ điều hành/thư viện mật mã cung cấp.

Không dùng:

- Bộ sinh số giả ngẫu nhiên đơn giản dành cho mô phỏng.
- Timestamp làm nonce.
- PID hoặc số thứ tự dễ đoán mà không có thiết kế bảo đảm duy nhất.
- Các byte cố định hoặc chuỗi hằng cho mọi bản tin.

Trong Python, secrets.token_bytes() hoặc os.urandom() là các lựa chọn dựa trên nguồn ngẫu nhiên phù hợp của hệ thống. Với nonce cần duy nhất tuyệt đối theo khóa, một bộ đếm được quản lý bền vững có thể phù hợp hơn ngẫu nhiên; nhưng phải chống trùng sau restart, rollback, nhiều writer và khôi phục bản sao lưu.

## 4. CBC: IV ngẫu nhiên và tính toàn vẹn phải được bổ sung

### 4.1. CBC hoạt động khái quát

**CBC (Cipher Block Chaining)** kết hợp mỗi block bản rõ với block ciphertext trước đó trước khi mã hóa. Block đầu tiên dùng IV:

\[
C_0 = IV
\]

\[
C_i = E_K(P_i \oplus C_{i-1})
\]

Giải mã:

\[
P_i = D_K(C_i)\oplus C_{i-1}
\]

Trong đó \(\oplus\) là XOR, \(P_i\) là block bản rõ thứ i và \(C_i\) là block ciphertext tương ứng.

~~~text
                 IV
                  │
P1 ────────────── XOR ──> AES Encrypt ──> C1
                                      │
P2 ─────────────────────── XOR <──────┘
                            │
                         AES Encrypt ──> C2
                                      │
P3 ─────────────────────── XOR <──────┘
                            │
                         AES Encrypt ──> C3
~~~

CBC yêu cầu dữ liệu được chia thành block 16 byte với AES. Nếu độ dài bản rõ không chia hết cho kích thước block, hệ thống thường dùng padding như PKCS#7. Padding là một quy ước định dạng; nó không tự cung cấp xác thực.

### 4.2. Vì sao IV của CBC cần khó dự đoán?

Với CBC, IV cần không dự đoán được trước khi bản rõ được chọn trong mô hình tấn công tương ứng. Thực tế, thường tạo IV mới ngẫu nhiên bằng CSPRNG cho mỗi lần mã hóa dưới cùng khóa. IV không cần bí mật, nhưng cần được truyền/lưu cùng ciphertext để giải mã.

Nếu dùng IV cố định, hai thông điệp có cùng block đầu tiên dưới cùng khóa sẽ có block ciphertext đầu giống nhau, làm lộ thông tin về việc chúng có cùng tiền tố. Nếu IV có thể bị dự đoán trước trong một số mô hình tấn công, tính bảo mật mong muốn của CBC có thể bị phá vỡ.

### 4.3. CBC không xác thực ciphertext

CBC cung cấp tính bí mật theo mode, nhưng không tự xác minh ciphertext có bị sửa hay không. Kẻ tấn công có thể thay đổi bit trong ciphertext và làm thay đổi dữ liệu sau giải mã theo cách có cấu trúc.

Kết hợp CBC với padding còn có nguy cơ **padding oracle** nếu ứng dụng tiết lộ khác biệt giữa lỗi padding và lỗi xác thực hoặc xử lý bản rõ trước khi xác thực. Một oracle như vậy có thể giúp kẻ tấn công suy ra bản rõ.

Nếu phải duy trì hệ thống CBC cũ:

- Dùng IV ngẫu nhiên và đúng kích thước.
- Dùng MAC mạnh để xác thực ciphertext và metadata.
- Ưu tiên cấu trúc **Encrypt-then-MAC** với khóa mã hóa và khóa MAC tách biệt.
- Xác minh MAC trước khi giải mã và kiểm tra padding.
- Không tiết lộ lỗi padding khác biệt cho phía gửi.
- Không tự thiết kế giao thức khi có thư viện/protocol đã được kiểm chứng.

Với ứng dụng mới, thường nên chọn AEAD để mã hóa và xác thực trong một giao diện thống nhất.

## 5. CTR: biến block cipher thành luồng mã hóa

### 5.1. Cách hoạt động

**CTR (Counter mode)** mã hóa các giá trị counter để tạo keystream, sau đó XOR keystream với bản rõ:

\[
S_i = E_K(\text{Nonce}\,\|\,\text{Counter}_i)
\]

\[
C_i = P_i \oplus S_i
\]

Giải mã cũng XOR ciphertext với cùng keystream:

\[
P_i = C_i \oplus S_i
\]

~~~text
Nonce || Counter 0 ──> AES Encrypt ──> Keystream 0 ──┐
                                                     XOR <── P0
                                                      │
                                                      ▼
                                                     C0

Nonce || Counter 1 ──> AES Encrypt ──> Keystream 1 ──┐
                                                     XOR <── P1
                                                      │
                                                      ▼
                                                     C1
~~~

CTR có thể xử lý các block song song vì mỗi counter block được tạo độc lập. Nó không cần padding theo cách CBC cần, vì phần cuối có thể dùng một phần keystream.

### 5.2. Quy tắc nonce/counter của CTR

Điều quan trọng là **không được tạo lại cùng block đầu vào cho AES dưới cùng khóa**. Nếu nonce và counter lặp, keystream lặp.

Giả sử hai thông điệp dùng cùng keystream \(S\):

\[
C_1=P_1\oplus S,\qquad C_2=P_2\oplus S
\]

Khi XOR hai ciphertext:

\[
C_1\oplus C_2=P_1\oplus P_2
\]

Keystream bị triệt tiêu, để lộ quan hệ giữa hai bản rõ. Nếu một bản rõ được đoán hoặc biết một phần, thông tin về bản rõ còn lại có thể bị suy ra.

CTR cũng **không xác thực** ciphertext. Kẻ tấn công có thể lật một bit ciphertext để lật bit tương ứng trong plaintext sau giải mã. Vì vậy, CTR cần được kết hợp với MAC đúng cách nếu không dùng một mode AEAD.

## 6. GCM: mã hóa có xác thực

### 6.1. GCM là gì?

**GCM (Galois/Counter Mode)** là mode kết hợp mã hóa kiểu counter với cơ chế xác thực dựa trên phép toán trong trường hữu hạn. Khi dùng với AES, ta gọi là AES-GCM.

GCM cung cấp hai thuộc tính:

- **Confidentiality (tính bí mật):** người không có khóa không đọc được plaintext.
- **Authentication/integrity (xác thực/toàn vẹn):** người nhận phát hiện ciphertext hoặc dữ liệu liên quan bị sửa mà không có khóa.

GCM thuộc nhóm **AEAD**. Nó nhận bản rõ, khóa, nonce và có thể nhận thêm AAD; kết quả gồm ciphertext và authentication tag.

### 6.2. Nonce của GCM

Với AES-GCM, nonce 96 bit (12 byte) là lựa chọn phổ biến và được khuyến nghị trong hầu hết trường hợp. Quy tắc trọng yếu:

> **Không bao giờ tái sử dụng cùng nonce dưới cùng khóa AES-GCM.**

Nếu cùng khóa và nonce được dùng lại, phần mã hóa counter có thể tạo keystream lặp, đồng thời các quan hệ xác thực cũng bị ảnh hưởng. Hậu quả có thể nghiêm trọng: lộ quan hệ giữa plaintext và làm suy yếu khả năng giả mạo tag.

Nonce không cần bí mật. Một nonce có thể được lưu ngay cạnh ciphertext. Điều cần bảo đảm là tính duy nhất dưới mỗi khóa.

### 6.3. Tạo nonce ngẫu nhiên hay bộ đếm?

Có hai chiến lược thường gặp:

- **Nonce ngẫu nhiên 96 bit:** dễ triển khai cho lượng bản tin vừa phải nếu dùng CSPRNG. Vì giá trị là ngẫu nhiên, vẫn có xác suất va chạm; xác suất tăng theo số lần mã hóa dưới cùng khóa (birthday bound).
- **Nonce theo bộ đếm:** có thể bảo đảm không trùng nếu bộ đếm được quản lý đúng. Cần lưu trạng thái bền vững, xử lý nhiều tiến trình/máy, restart, restore backup và rotation khóa.

Với nonce ngẫu nhiên 96 bit độc lập, xác suất có ít nhất một va chạm sau \(q\) lần dùng xấp xỉ:

\[
P_{\text{collision}}\approx \frac{q(q-1)}{2^{97}}
\]

Đây là xấp xỉ birthday bound khi xác suất còn nhỏ. Không nên diễn giải nó thành giấy phép dùng nonce ngẫu nhiên vô hạn. Hệ thống có lưu lượng lớn cần tuân theo giới hạn sử dụng của chuẩn/thư viện, chính sách khóa và cách tạo nonce đã được thiết kế.

### 6.4. Authentication tag

**Authentication tag** là giá trị xác thực được tạo từ khóa, nonce, ciphertext và AAD. Người nhận tính/kiểm tra tag bằng khóa phù hợp. Nếu tag sai, dữ liệu bị sửa, nonce/AAD không khớp hoặc khóa sai, thao tác giải mã phải thất bại.

Tag không phải checksum thông thường. CRC có thể phát hiện lỗi truyền ngẫu nhiên nhưng không chống được kẻ tấn công chủ động; authentication tag được xây dựng để chống giả mạo khi dùng đúng thuật toán và khóa.

Độ dài tag phổ biến của AES-GCM là 128 bit (16 byte). Một số giao thức cho phép tag ngắn hơn, nhưng rút ngắn tag làm giảm biên an toàn và phải tuân thủ chính sách/chuẩn cụ thể. Ứng dụng mới thường nên dùng tag đầy đủ do thư viện cung cấp.

## 7. AEAD và AAD

### 7.1. AEAD giải quyết điều gì?

**AEAD (Authenticated Encryption with Associated Data)** là giao diện mã hóa vừa bảo vệ bí mật của plaintext, vừa xác thực ciphertext và một phần dữ liệu phụ.

Một thao tác AEAD khái quát:

\[
(C, Tag)=Encrypt(K, Nonce, P, AAD)
\]

\[
P=Decrypt(K, Nonce, C, AAD, Tag)
\]

Nếu xác thực thất bại, hàm giải mã trả lỗi thay vì plaintext hợp lệ.

~~~text
                     Khóa K + Nonce
                           │
Plaintext ───────────────> AEAD Encrypt ─────> Ciphertext
                              ▲                    │
                              │                    ├──> Authentication Tag
AAD (metadata) ───────────────┘                    │
                                                   ▼
Người nhận: AEAD Decrypt(K, Nonce, Ciphertext, AAD, Tag)
                         │
                  ┌──────┴──────┐
                  │             │
             Tag hợp lệ     Tag không hợp lệ
                  │             │
                  ▼             ▼
            Plaintext       Báo lỗi xác thực
            được chấp nhận  Không sử dụng dữ liệu
~~~

AEAD thường giúp giảm lỗi thiết kế so với việc tự ghép một mode mã hóa và một MAC, miễn là nonce, khóa, AAD và API được sử dụng đúng.

### 7.2. AAD là gì?

**AAD (Associated Authenticated Data)** là dữ liệu không được mã hóa nhưng được đưa vào phép xác thực. Người quan sát có thể đọc AAD, nhưng không thể thay đổi AAD mà không làm tag kiểm tra thất bại.

Ví dụ AAD có thể gồm:

- Phiên bản định dạng tệp.
- ID bản ghi hoặc ID đối tượng.
- Loại thông điệp.
- ID người gửi/đích hoặc ngữ cảnh giao thức.
- Header cần được bảo vệ toàn vẹn nhưng phải hiển thị để định tuyến.

AAD không bí mật. Không đưa mật khẩu, khóa hoặc nội dung cần che giấu vào AAD nếu mục tiêu là bảo mật thông tin đó.

### 7.3. Vì sao xác thực cả metadata?

Giả sử ứng dụng lưu ciphertext của một bản ghi cùng ID người dùng ở header. Nếu chỉ mã hóa nội dung mà không xác thực ID, kẻ tấn công có thể tráo ciphertext giữa hai bản ghi. Ứng dụng có thể giải mã nội dung hợp lệ nhưng gắn nó với sai người dùng hoặc sai đối tượng.

Đưa ID bản ghi vào AAD khiến tag phụ thuộc vào ID đó. Nếu ciphertext được chuyển sang bản ghi khác, giải mã với AAD mới sẽ thất bại.

AAD phải được tái tạo chính xác ở phía giải mã. Khác một byte, khác encoding hoặc khác thứ tự trường cũng khiến xác thực thất bại. Vì vậy nên dùng định dạng header chuẩn hóa, có phiên bản và quy tắc serialize rõ ràng.

### 7.4. Xác thực trước khi dùng plaintext

Với AEAD, plaintext chỉ được chấp nhận sau khi tag hợp lệ. Không được:

- Ghi một phần plaintext chưa xác thực ra tệp đích.
- Phân tích cú pháp hoặc thực thi dữ liệu trước khi kiểm tra tag.
- Trả nội dung chưa xác thực cho ứng dụng khác.
- Bỏ qua lỗi tag để “cứu” dữ liệu.

Một số API streaming có thể trả plaintext từng phần trước khi xác minh tag cuối. Ứng dụng phải giữ phần dữ liệu đó trong vùng tạm và không sử dụng cho đến khi thao tác finalize/verify thành công.

## 8. AES-GCM và ChaCha20-Poly1305

Hai lựa chọn AEAD phổ biến trong phần mềm hiện đại:

| Đặc điểm | AES-GCM | ChaCha20-Poly1305 |
| --- | --- | --- |
| Thành phần mã hóa | AES ở chế độ counter | ChaCha20 stream cipher |
| Xác thực | GHASH trong GCM | Poly1305 |
| Nonce thường dùng | 96 bit | 96 bit |
| Yêu cầu nonce | Duy nhất dưới cùng khóa | Duy nhất dưới cùng khóa |
| Hiệu năng | Rất tốt trên CPU có AES acceleration; còn phụ thuộc nền tảng | Thường tốt trên thiết bị không có tăng tốc AES chuyên dụng |
| Ứng dụng | TLS, lưu trữ và nhiều giao thức | TLS, ứng dụng di động và nhiều thư viện hiện đại |

Cả hai đều là lựa chọn tốt khi dùng đúng thư viện, nonce và quy trình quản lý khóa. Không nên tự chọn dựa trên một benchmark duy nhất; hiệu năng phụ thuộc CPU, thư viện, kích thước thông điệp và cách gọi API.

### 8.1. Chọn mode theo nhu cầu

| Nhu cầu | Hướng lựa chọn |
| --- | --- |
| Mã hóa dữ liệu mới trong ứng dụng | AEAD như AES-GCM hoặc ChaCha20-Poly1305 |
| CPU có AES acceleration và thư viện hỗ trợ tốt | AES-GCM thường là lựa chọn phù hợp |
| Thiết bị không có AES acceleration hoặc môi trường phù hợp ChaCha | ChaCha20-Poly1305 có thể phù hợp |
| Tương thích hệ thống cũ chỉ hỗ trợ CBC | Duy trì CBC với Encrypt-then-MAC, IV đúng quy tắc và xác minh trước giải mã |
| Chỉ cần mã hóa CTR/CBC nhưng chưa có xác thực | Bổ sung MAC theo giao thức đã được kiểm chứng hoặc chuyển sang AEAD |
| Mã hóa ổ đĩa theo sector/tệp | Dùng chế độ chuyên dụng theo thiết kế lưu trữ, không thay thế tùy tiện bằng API mã hóa thông điệp |

Một số chế độ chuyên dụng cho lưu trữ, ví dụ XTS-AES, được thiết kế cho mã hóa sector/khối truy cập ngẫu nhiên. XTS cung cấp tính bí mật cho dữ liệu lưu trữ nhưng **không cung cấp xác thực toàn vẹn**. Nếu cần phát hiện sửa đổi, hệ thống phải có cơ chế integrity riêng.

## 9. Ví dụ Python: AES-GCM với AAD

Ví dụ sau dùng gói Python cryptography. Khóa được tạo bằng API của thư viện; nonce 12 byte được sinh từ CSPRNG của hệ điều hành. AAD là ID bản ghi cần được xác thực nhưng vẫn để lộ.

Cài thư viện trong môi trường học tập:

~~~sh
python -m pip install cryptography
~~~

Lưu thành aes_gcm_example.py:

~~~python
import os
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


# Trong ứng dụng thật, khóa phải được lưu/quản lý an toàn,
# không tạo khóa mới mỗi lần chạy nếu cần giải mã dữ liệu cũ.
key = AESGCM.generate_key(bit_length=256)
aesgcm = AESGCM(key)

# Mỗi lần mã hóa dưới cùng một key phải dùng nonce chưa từng dùng.
nonce = os.urandom(12)

plaintext = b"Thong tin don hang: order-2048, total=1250000"
aad = b"record-id=order-2048;format-version=1"

# encrypt trả về ciphertext nối với authentication tag.
ciphertext_and_tag = aesgcm.encrypt(nonce, plaintext, aad)

# Lưu/truyền key riêng qua kênh quản lý khóa.
# Nonce và ciphertext/tag có thể lưu cùng bản ghi.
stored_record = {
    "nonce": nonce,
    "ciphertext_and_tag": ciphertext_and_tag,
    "aad": aad,
}

try:
    recovered = aesgcm.decrypt(
        stored_record["nonce"],
        stored_record["ciphertext_and_tag"],
        stored_record["aad"],
    )
    print("Decrypted:", recovered.decode("utf-8"))
except InvalidTag:
    print("Authentication failed; do not use plaintext.")
~~~

Kết quả mong đợi:

~~~text
Decrypted: Thong tin don hang: order-2048, total=1250000
~~~

Giải thích:

1. AESGCM.generate_key tạo khóa AES hợp lệ với độ dài được chọn.
2. os.urandom(12) tạo nonce 96 bit; ví dụ này minh họa một lần mã hóa. Nếu mã hóa nhiều bản tin dưới cùng khóa, phải bảo đảm nonce không trùng và tuân thủ giới hạn của GCM.
3. AAD không bị mã hóa, nhưng được xác thực cùng ciphertext.
4. cryptography nối tag vào kết quả ciphertext; API decrypt biết cách tách và kiểm tra.
5. Nếu ciphertext, tag, nonce, khóa hoặc AAD không đúng, thư viện ném InvalidTag. Ứng dụng phải từ chối bản tin.

Trong sản phẩm thật, không tạo khóa mới rồi bỏ mất khóa cũ như ví dụ ngắn này. Khóa cần được lấy từ KMS/HSM hoặc kho bí mật có kiểm soát; nonce và ciphertext cần được lưu theo một định dạng có phiên bản. AAD phải được tái tạo từ dữ liệu metadata đã được xác định, không lấy một giá trị tùy tiện khác khi giải mã.

### 9.1. Thử nghiệm sửa ciphertext

Có thể thay đổi một byte của ciphertext/tag để quan sát lỗi xác thực. Ví dụ dưới đây chỉ dành cho dữ liệu thử nghiệm:

~~~python
tampered = bytearray(ciphertext_and_tag)
tampered[0] ^= 0x01

try:
    aesgcm.decrypt(nonce, bytes(tampered), aad)
    raise RuntimeError("Unexpected: modified data was accepted")
except InvalidTag:
    print("Tampering detected")
~~~

Khi một bit bị thay đổi, xác thực thất bại với xác suất áp đảo. Không nên kiểm tra “một phần plaintext có vẻ đọc được” rồi tiếp tục sử dụng; dữ liệu không hợp lệ phải bị loại bỏ toàn bộ.

## 10. Tái sử dụng nonce: lỗi có thể phá vỡ bảo mật

### 10.1. Tại sao nonce phải duy nhất?

Với CTR và các mode dựa trên counter như GCM, nonce tham gia tạo đầu vào cho bộ sinh keystream. Nếu hai thông điệp dưới cùng khóa dùng lại nonce và counter bắt đầu giống nhau, chúng có thể dùng cùng keystream.

\[
C_1=P_1\oplus S,\qquad C_2=P_2\oplus S
\]

\[
C_1\oplus C_2=P_1\oplus P_2
\]

Khi biết hoặc đoán được một bản rõ, kẻ tấn công có thể suy ra phần tương ứng của bản rõ kia. Với GCM, nonce reuse còn làm suy yếu cấu trúc xác thực và có thể cho phép giả mạo tag trong một số điều kiện tấn công.

### 10.2. Những lỗi triển khai dễ gặp

- Dùng một nonce cố định cho mọi bản tin vì nghĩ nonce không cần bí mật.
- Dùng timestamp mili giây; nhiều bản tin có thể được tạo trong cùng mili giây hoặc đồng hồ có thể lùi.
- Dùng counter nhưng reset về 0 sau khi ứng dụng restart mà vẫn giữ nguyên khóa.
- Dùng cùng khóa/nonce namespace ở nhiều máy mà không phân vùng định danh.
- Restore bản sao lưu cũ làm bộ đếm nonce quay về giá trị đã dùng.
- Clone VM hoặc container cùng trạng thái bộ đếm và cùng khóa.
- Dùng cùng khóa cho nhiều giao thức mà không tách miền nonce.

### 10.3. Chiến lược quản lý nonce theo bộ đếm

Một thiết kế có thể chia nonce 96 bit thành trường định danh writer và bộ đếm:

~~~text
Nonce 96 bit (ví dụ cấu trúc do ứng dụng quy định)
┌────────────────────────────┬────────────────────────────┐
│ Writer / epoch identifier  │ Monotonic counter          │
│ 32 bit                     │ 64 bit                     │
└────────────────────────────┴────────────────────────────┘
~~~

Đây chỉ là ví dụ thiết kế, không phải cấu trúc nonce phổ quát. Muốn dùng được phải bảo đảm:

- Writer ID/epoch không trùng trong phạm vi cùng khóa.
- Counter tăng đơn điệu và không quay vòng.
- Trạng thái counter được ghi bền vững trước khi phát hành nonce.
- Nhiều tiến trình không cấp cùng giá trị.
- Sau restore/clone, instance nhận epoch hoặc khóa mới.
- Khi gần hết không gian counter, phải rotation khóa hoặc chuyển sang miền nonce mới.

Nếu không thể chứng minh tính duy nhất, không tự chế cơ chế nonce. Dùng API/protocol có hướng dẫn rõ ràng hoặc để thư viện/quản lý khóa đảm nhiệm theo thiết kế đã được đánh giá.

## 11. Mã hóa không tự ngăn phát lại (replay)

AEAD phát hiện dữ liệu bị sửa, nhưng một ciphertext hợp lệ có thể được gửi lại nguyên vẹn. Nếu server nhận lại cùng một yêu cầu chuyển tiền đã xác thực, tag vẫn đúng vì bản tin chưa bị thay đổi.

**Replay attack** là việc kẻ tấn công ghi lại một bản tin hợp lệ rồi phát lại để khiến hệ thống thực hiện hành động lần nữa hoặc tái sử dụng trạng thái cũ.

Cách phòng vệ phụ thuộc giao thức:

- Dùng sequence number tăng dần theo phiên và từ chối số đã xử lý.
- Dùng request ID/nonce nghiệp vụ duy nhất và lưu trạng thái đã dùng.
- Dùng timestamp kèm cửa sổ thời gian và đồng hồ được quản lý phù hợp, nhưng timestamp một mình không đủ nếu không có kiểm tra trùng.
- Ràng buộc bản tin với session, channel hoặc epoch cụ thể qua AAD.
- Thiết kế thao tác idempotent hoặc transaction để retry không gây tác dụng phụ lặp.

Nonce của AEAD bảo vệ an toàn mật mã cho mỗi lần mã hóa; nó không tự động thay thế sequence number hoặc chính sách chống replay của ứng dụng.

## 12. Quản lý khóa: phần không thể thiếu của mã hóa

### 12.1. Khóa mạnh nhưng lưu sai vẫn thất bại

Khóa là bí mật cốt lõi. Các lỗi phổ biến:

- Ghi khóa trực tiếp trong mã nguồn hoặc repository.
- Dùng cùng một khóa cho mọi môi trường dev, test và production.
- Gửi khóa trong log, URL hoặc thông báo lỗi.
- Lưu khóa cạnh ciphertext mà không có lớp bảo vệ riêng.
- Dùng mật khẩu người dùng trực tiếp làm khóa AES.
- Không có quy trình rotation, backup, thu hồi và khôi phục khóa.

Nên dùng KMS/HSM, secret manager hoặc kho khóa được kiểm soát phù hợp. Quyền đọc khóa phải tối thiểu; cần audit truy cập và có kế hoạch khi khóa bị lộ.

### 12.2. Mật khẩu không phải khóa AES

Mật khẩu người dùng thường có entropy thấp và dễ đoán hơn khóa ngẫu nhiên 128/256 bit. Không đưa chuỗi mật khẩu trực tiếp vào AES key.

Nếu cần mã hóa dựa trên mật khẩu, dùng **password-based key derivation function (KDF)** như Argon2id, scrypt hoặc PBKDF2 với salt ngẫu nhiên và tham số chi phí phù hợp. Salt không cần bí mật; nó giúp mỗi lần dẫn xuất có đầu ra khác nhau và làm khó việc dùng bảng tra trước. KDF không biến một mật khẩu yếu thành bí mật mạnh, nhưng làm việc thử đoán tốn kém hơn.

Ví dụ định dạng lưu trữ có thể chứa salt, tham số KDF, nonce, ciphertext và tag; không chứa mật khẩu gốc. Tham số phải được phiên bản hóa để có thể nâng cấp sau này.

### 12.3. Rotation và phân tách khóa

Khi rotation, hệ thống cần biết ciphertext được mã hóa bằng phiên bản khóa nào. Một định dạng bản tin có thể lưu key ID hoặc key version trong header; trường này nên được đưa vào AAD để tránh tráo đổi.

Nên phân tách khóa theo mục đích: khóa mã hóa dữ liệu, khóa xác thực riêng (nếu dùng cấu trúc Encrypt-then-MAC), khóa dẫn xuất và khóa cho giao thức khác. Dùng KDF có context/domain separation để dẫn xuất khóa con từ khóa gốc khi thiết kế phù hợp.

### 12.4. Mã hóa dữ liệu ở trạng thái lưu trữ và khi truyền

- **At rest:** mã hóa tệp, volume, database field hoặc backup. Cần quản lý nonce/IV theo đơn vị dữ liệu và xác thực metadata.
- **In transit:** giao thức như TLS dùng cơ chế bắt tay để thiết lập traffic key, sau đó mã hóa từng record bằng AEAD với nonce/sequence theo quy tắc của phiên.
- **In use:** dữ liệu đang được ứng dụng giải mã trong RAM có thể vẫn bị tiến trình có quyền hoặc mã độc đọc. Mã hóa lưu trữ không tự bảo vệ plaintext trong bộ nhớ sau khi giải mã.

TLS không đơn giản dùng một khóa AES duy nhất cho mọi kết nối. Nó thương lượng khóa phiên, phân tách hướng gửi/nhận và dùng sequence/nonce theo bộ mã hóa và phiên bản giao thức. Ứng dụng nên dùng TLS library đã được duy trì thay vì tự triển khai record protocol.

## 13. Các lỗi thiết kế và cách xử lý

| Lỗi | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Dùng ECB cho tệp/ảnh | Lộ mẫu block lặp | Dùng AEAD phù hợp |
| Dùng CBC mà không xác thực | Ciphertext có thể bị sửa mà không phát hiện | Dùng AEAD hoặc Encrypt-then-MAC đúng chuẩn |
| IV CBC cố định/dễ đoán | Lộ quan hệ giữa các block đầu | Tạo IV mới, khó dự đoán bằng CSPRNG |
| Tái sử dụng nonce CTR/GCM | Keystream lặp, suy giảm bí mật/xác thực | Bảo đảm nonce duy nhất dưới mỗi khóa |
| Bỏ qua lỗi tag | Chấp nhận dữ liệu không đáng tin | Từ chối toàn bộ bản tin khi xác thực thất bại |
| Đưa metadata cần bảo vệ ra ngoài AAD | Có thể bị tráo hoặc sửa mà không bị phát hiện | Đưa header thích hợp vào AAD |
| Dùng timestamp làm nonce | Có thể trùng, lùi hoặc bị dự đoán | CSPRNG hoặc counter có quản lý bền vững |
| Dùng password làm AES key | Khóa yếu, dễ dò | KDF chuyên dụng với salt và tham số phù hợp |
| Không chống replay | Bản tin hợp lệ có thể được phát lại | Sequence, request ID, session binding và trạng thái đã xử lý |
| Lưu khóa cạnh ciphertext | Kẻ lấy được tệp có thể lấy luôn khóa | KMS/HSM/secret store và phân quyền |
| Giải mã streaming trước khi verify tag | Ứng dụng có thể dùng dữ liệu giả mạo | Giữ dữ liệu tạm đến khi xác thực hoàn tất |

## 14. Quy trình thiết kế một định dạng dữ liệu mã hóa

Khi xây dựng định dạng tệp hoặc bản tin mã hóa, hãy xác định rõ các trường và quy tắc:

1. **Phiên bản định dạng:** để thay đổi thuật toán hoặc tham số mà vẫn tương thích dữ liệu cũ.
2. **Key ID/version:** để chọn đúng khóa khi giải mã; không lưu khóa bí mật trong header.
3. **Thuật toán và mode:** cố định theo chính sách hoặc có danh sách cho phép; tránh cho người gửi tùy ý chọn thuật toán yếu.
4. **Nonce:** lưu cùng ciphertext; xác định rõ cách tạo và phạm vi duy nhất dưới khóa.
5. **AAD:** quy định trường nào được xác thực nhưng không mã hóa, cách serialize và thứ tự byte.
6. **Ciphertext và tag:** định dạng chiều dài, tag length và cách xử lý bản tin bị cắt.
7. **Chống replay:** nếu bản tin là hành động có tác dụng, xác định sequence/request ID và chính sách từ chối trùng.
8. **Quản lý khóa:** nguồn cấp, rotation, thu hồi, backup và khôi phục.
9. **Xử lý lỗi:** không tiết lộ chi tiết nội bộ nhạy cảm và không dùng plaintext nếu tag sai.
10. **Kiểm thử:** kiểm thử vector chuẩn, dữ liệu rỗng, dữ liệu dài, nonce/AAD sai, ciphertext bị sửa, tag bị cắt và phiên bản khóa cũ.

Ví dụ cấu trúc khái niệm:

~~~text
EncryptedRecord
┌─────────────────────────────────────────┐
│ version                                 │
│ algorithm_id                            │
│ key_id                                  │
│ nonce                                   │
│ authenticated_header (AAD)              │
│ ciphertext                              │
│ authentication_tag                     │
└─────────────────────────────────────────┘
~~~

Header cần có encoding không mơ hồ. Nếu hai bên serialize cùng metadata theo cách khác nhau, AAD sẽ khác và xác thực thất bại. Đưa version và key ID vào AAD có thể ngăn sửa header mà không bị phát hiện.

## 15. Bài tập tự kiểm tra

### Bài 1: phân biệt cipher và mode

AES là thuật toán hay mode? GCM là thuật toán mã hóa khối hay mode?

**Gợi ý:** AES là block cipher; GCM là mode vận hành kết hợp mã hóa và xác thực, thường dùng cùng AES.

### Bài 2: nonce có cần bí mật không?

Một ứng dụng lưu nonce ngay cạnh ciphertext. Điều đó có làm lộ khóa không?

**Gợi ý:** Không. Nonce thường không cần bí mật. Điều quan trọng là đáp ứng quy tắc của mode, đặc biệt tính duy nhất dưới cùng khóa với GCM/CTR.

### Bài 3: tính dung lượng block

AES có block size 128 bit. Mỗi block chứa bao nhiêu byte?

**Gợi ý:**

\[
128/8=16\ \text{byte}
\]

Kích thước block không đổi khi dùng AES-128 hay AES-256.

### Bài 4: vì sao nonce GCM không được lặp?

Hai thông điệp AES-GCM dưới cùng khóa dùng lại cùng nonce. Những rủi ro chính là gì?

**Gợi ý:** Keystream counter có thể lặp, làm lộ XOR của hai plaintext; cơ chế xác thực GCM cũng bị suy yếu và có thể mở đường cho giả mạo tag.

### Bài 5: AAD có bí mật không?

Một bản tin có AAD là record-id=42. Người quan sát biết giá trị này. Có vi phạm tính bí mật không?

**Gợi ý:** Không. AAD được để lộ nhưng được xác thực. Nếu thay record ID, tag không còn hợp lệ khi giải mã với AAD mới.

### Bài 6: AEAD có chống replay không?

Kẻ tấn công phát lại nguyên vẹn một bản tin AES-GCM đã hợp lệ. Tag có thất bại không?

**Gợi ý:** Không nhất thiết. Bản tin vẫn hợp lệ về mật mã. Ứng dụng cần sequence number, request ID, session/epoch hoặc trạng thái đã xử lý để chống replay.

### Bài 7: CBC có đủ an toàn không?

Một hệ thống dùng AES-CBC với IV ngẫu nhiên nhưng không có MAC. Có thể phát hiện ciphertext bị sửa không?

**Gợi ý:** Không. CBC không tự cung cấp authentication. Cần AEAD hoặc Encrypt-then-MAC theo thiết kế được kiểm chứng.

### Bài 8: quản lý khóa sau restart

Ứng dụng dùng counter làm nonce GCM. Sau restart, counter được đặt lại về 0 nhưng khóa vẫn giữ nguyên. Lỗi gì có thể xảy ra?

**Gợi ý:** Nonce có thể bị dùng lại dưới cùng khóa, vi phạm yêu cầu của GCM. Cần lưu counter bền vững, cấp epoch/namespace mới hoặc rotation khóa theo quy trình bảo đảm duy nhất.

## 16. Thuật ngữ cốt lõi

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Symmetric encryption** | Mã hóa đối xứng, dùng cùng khóa bí mật hoặc khóa tương ứng cho mã hóa/giải mã |
| **Plaintext / ciphertext** | Bản rõ / bản mã |
| **Block cipher** | Thuật toán mã hóa dữ liệu theo block cố định |
| **AES** | Block cipher với block 128 bit và khóa 128/192/256 bit |
| **Mode of operation** | Cách dùng cipher để xử lý thông điệp dài |
| **IV** | Giá trị khởi tạo dùng theo yêu cầu của mode |
| **Nonce** | Giá trị dùng một lần theo quy tắc của thuật toán/giao thức |
| **CSPRNG** | Bộ sinh số ngẫu nhiên phù hợp cho mục đích mật mã |
| **CBC** | Mode chaining, cần IV khó dự đoán và padding khi dữ liệu không đủ block |
| **CTR** | Mode tạo keystream từ nonce/counter; không được lặp counter block dưới cùng khóa |
| **GCM** | Mode mã hóa có xác thực dựa trên counter và GHASH |
| **AEAD** | Mã hóa có xác thực và dữ liệu phụ liên kết |
| **AAD** | Dữ liệu không mã hóa nhưng được xác thực |
| **Authentication tag** | Giá trị xác thực để phát hiện sửa đổi/giả mạo |
| **Padding oracle** | Kênh tiết lộ thông tin qua phản hồi lỗi padding |
| **Replay attack** | Phát lại một bản tin hợp lệ đã ghi trước đó |
| **Key rotation** | Thay khóa theo quy trình và quản lý phiên bản |
| **KDF** | Hàm dẫn xuất khóa từ bí mật đầu vào, như mật khẩu hoặc khóa gốc |
| **KMS / HSM** | Dịch vụ/hardware quản lý và bảo vệ khóa |

Khi chọn giải pháp mã hóa, hãy kiểm tra bốn việc: **thuật toán có được chuẩn hóa và thư viện duy trì không, mode có xác thực không, nonce/IV có tuân thủ quy tắc của mode không, và khóa được quản lý ra sao**. AES mạnh không cứu được nonce bị lặp; nonce đúng không cứu được khóa bị lộ; AEAD cũng không tự ngăn replay. Dùng một thư viện đã được kiểm thử, xác thực trước khi sử dụng plaintext và thiết kế vòng đời khóa/nonce rõ ràng là nền tảng để bảo vệ dữ liệu trong hệ thống máy tính.
