# Mã hóa bất đối xứng, trao đổi khóa và chữ ký số

Khi hai máy tính giao tiếp qua một mạng không đáng tin cậy, chúng cần bảo vệ dữ liệu khỏi việc bị đọc, sửa đổi hoặc giả mạo. Mã hóa đối xứng rất nhanh, nhưng hai bên phải có chung một khóa bí mật trước khi trao đổi dữ liệu. Việc thiết lập và xác thực khóa đó qua mạng là một bài toán quan trọng.

**Mật mã khóa công khai (public-key cryptography)** giải quyết một phần bài toán này bằng cách dùng một cặp khóa có quan hệ toán học: khóa công khai có thể phân phối cho mọi người, còn khóa riêng phải được giữ bí mật. Từ nền tảng đó, hệ thống có thể thực hiện mã hóa bất đối xứng, trao đổi hoặc thỏa thuận khóa, và chữ ký số.

Ba mục tiêu cần phân biệt:

- **Mã hóa bất đối xứng:** giúp chỉ người giữ khóa riêng tương ứng giải mã được dữ liệu được mã hóa cho khóa công khai đó.
- **Trao đổi/thỏa thuận khóa:** giúp hai bên tạo ra một bí mật chung qua kênh có thể bị nghe lén; cần xác thực để chống kẻ tấn công đứng giữa.
- **Chữ ký số:** giúp kiểm tra dữ liệu có được ký bằng khóa riêng tương ứng hay không và phát hiện dữ liệu bị thay đổi.

Các cơ chế này thường phối hợp với mã hóa đối xứng và hàm dẫn xuất khóa để xây dựng kênh an toàn như TLS. Không nên dùng một thuật toán đơn lẻ để giải quyết mọi mục tiêu bảo mật.

## 1. Cặp khóa công khai và khóa riêng

Trong hệ mật mã khóa công khai, mỗi thực thể tạo một cặp khóa:

- **Public key (khóa công khai):** có thể chia sẻ với bên khác. Người gửi dùng khóa này để mã hóa dữ liệu cho chủ sở hữu khóa hoặc dùng nó để xác minh chữ ký.
- **Private key (khóa riêng):** chỉ chủ sở hữu được phép kiểm soát. Khóa này dùng để giải mã dữ liệu đã mã hóa tương ứng hoặc tạo chữ ký số.

Hai khóa có quan hệ toán học theo cách được thuật toán định nghĩa. Việc biết public key không được giúp tính private key trong thời gian và nguồn lực khả thi với tham số bảo mật được chọn.

```mermaid
flowchart TD
    A[Chủ sở hữu tạo cặp khóa] --> B[Public key]
    A --> C[Private key]
    B --> D[Phân phối công khai]
    C --> E[Giữ bí mật và bảo vệ]
    D --> F[Người khác mã hóa hoặc xác minh chữ ký]
    E --> G[Chủ sở hữu giải mã hoặc ký]
```

Ví dụ, An muốn nhận một thông điệp bí mật từ Bình. An công bố public key của mình. Bình mã hóa thông điệp bằng public key đó và gửi bản mã. An dùng private key tương ứng để giải mã.

Ở chiều ngược lại, nếu An ký một thông điệp bằng private key, người khác có thể dùng public key của An để xác minh chữ ký. Việc xác minh không tiết lộ private key.

**Lưu ý:** “mã hóa bằng private key để tạo chữ ký” là cách diễn đạt dễ gây hiểu nhầm. Chữ ký số là một phép toán riêng theo thuật toán chữ ký, thường ký trên thông điệp hoặc giá trị băm của nó; không phải cứ đảo ngược thao tác mã hóa RSA là có một chữ ký an toàn.

## 2. Mã hóa bất đối xứng hoạt động như thế nào?

Với một lược đồ mã hóa khóa công khai, người gửi dùng public key của người nhận để tạo bản mã. Người nhận dùng private key tương ứng để khôi phục bản rõ.

Ký hiệu khái quát:

\[
c = \operatorname{Enc}(pk, m)
\]

\[
m = \operatorname{Dec}(sk, c)
\]

Trong đó:

- `m` là thông điệp bản rõ.
- `pk` là public key.
- `sk` là private key tương ứng.
- `c` là bản mã.
- `Enc` và `Dec` là thuật toán mã hóa và giải mã của lược đồ.

Một lược đồ mã hóa an toàn cần dùng padding/encoding được thiết kế cho mục đích đó. Không nên áp dụng trực tiếp phép toán toán học thô của thuật toán lên dữ liệu tùy ý.

### RSA

RSA là một thuật toán khóa công khai dựa trên bài toán số học modulo và độ khó của việc phân tích một số nguyên lớn thành các thừa số nguyên tố trong điều kiện tham số phù hợp.

Quá trình tạo khóa RSA ở mức khái quát:

1. Chọn hai số nguyên tố lớn `p` và `q`.
2. Tính `n = p × q`.
3. Tính hàm Euler `φ(n) = (p - 1)(q - 1)`.
4. Chọn số mũ công khai `e` sao cho `gcd(e, φ(n)) = 1`.
5. Tính `d` là nghịch đảo modulo của `e` theo `φ(n)`, tức `e × d ≡ 1 (mod φ(n))`.
6. Public key chứa `(n, e)`; private key chứa thông tin bí mật cần thiết, thường gồm `d` và các tham số CRT.

Trong mô hình RSA cơ bản, phép toán có dạng:

\[
c = m^e \bmod n
\]

\[
m = c^d \bmod n
\]

Đây chỉ là mô tả toán học nền tảng. RSA thực tế phải dùng một lược đồ padding an toàn như **RSA-OAEP** cho mã hóa hoặc **RSA-PSS** cho chữ ký. RSA textbook không có padding an toàn và không nên dùng trong ứng dụng.

RSA thường dùng khóa có kích thước lớn hơn nhiều so với khóa đối xứng. Nó cũng chậm hơn đáng kể khi mã hóa dữ liệu lớn, vì vậy thường chỉ xử lý một lượng dữ liệu nhỏ, một bí mật phiên hoặc một thành phần của giao thức.

### Mật mã đường cong elliptic (ECC)

ECC (Elliptic Curve Cryptography) là họ kỹ thuật dựa trên các phép toán trên nhóm điểm của đường cong elliptic trên trường hữu hạn. Với một số hệ ECC, public key được tạo từ private key bằng phép nhân vô hướng điểm:

\[
Q = dG
\]

Trong đó `G` là điểm sinh được chuẩn hóa, `d` là private scalar và `Q` là public point. Bài toán ngược — tìm `d` từ `G` và `Q` — là bài toán logarithm rời rạc trên đường cong elliptic (ECDLP).

ECC hỗ trợ nhiều mục đích khác nhau:

- **ECDH:** thỏa thuận khóa giữa hai bên.
- **ECDSA:** chữ ký số.
- **EdDSA**, ví dụ Ed25519: chữ ký số dựa trên đường cong Edwards.
- **ECIES** hoặc các thiết kế KEM kết hợp ECC: mã hóa lai dựa trên cơ chế khóa công khai và mã hóa đối xứng.

Không nên nói ECC là một thuật toán mã hóa duy nhất. ECC là nền tảng toán học cho nhiều giao thức và thuật toán có mục đích khác nhau.

## 3. Trao đổi khóa và thỏa thuận khóa

Mã hóa bất đối xứng giải quyết việc gửi dữ liệu cho người có public key. Nhưng nhiều giao thức cần hai bên cùng tạo ra một khóa phiên đối xứng để mã hóa lượng dữ liệu lớn.

**Key agreement (thỏa thuận khóa)** cho phép hai bên kết hợp khóa riêng của mình với thông tin công khai của bên kia để tạo ra cùng một bí mật chung. **Key exchange (trao đổi khóa)** là thuật ngữ rộng hơn, có thể bao gồm cả cơ chế một bên tạo khóa rồi truyền an toàn cho bên kia.

### Diffie–Hellman (DH)

Diffie–Hellman cho phép hai bên tạo một bí mật chung qua kênh có thể bị nghe lén, dựa trên bài toán logarithm rời rạc trong một nhóm phù hợp.

Ở mức khái quát, hai bên thống nhất tham số công khai `p` và `g`:

1. An chọn bí mật `a`, tính `A = g^a mod p` và gửi `A` cho Bình.
2. Bình chọn bí mật `b`, tính `B = g^b mod p` và gửi `B` cho An.
3. An tính `K = B^a mod p`.
4. Bình tính `K = A^b mod p`.

Hai bên thu được cùng giá trị vì:

\[
K = B^a \bmod p = (g^b)^a \bmod p
= g^{ab} \bmod p
\]

\[
K = A^b \bmod p = (g^a)^b \bmod p
= g^{ab} \bmod p
\]

Giá trị `K` không được dùng trực tiếp làm khóa ứng dụng. Hai bên thường đưa nó qua một **KDF (Key Derivation Function)** cùng context/transcript để tạo ra các khóa có độ dài và mục đích cụ thể.

### Ví dụ số nhỏ để hiểu cách hai bên tính cùng bí mật

Chọn tham số minh họa `p = 23`, `g = 5` (các số này quá nhỏ và hoàn toàn không an toàn):

- An chọn `a = 6`, tính `A = 5^6 mod 23 = 8`.
- Bình chọn `b = 15`, tính `B = 5^15 mod 23 = 19`.
- An tính `K = 19^6 mod 23 = 2`.
- Bình tính `K = 8^15 mod 23 = 2`.

Hai bên nhận được cùng kết quả mà không gửi `a`, `b` hoặc `K` qua mạng. Ví dụ chỉ minh họa tính chất đại số, không phải cấu hình dùng trong hệ thống thật.

### ECDH và ECDHE

ECDH áp dụng ý tưởng Diffie–Hellman trên nhóm điểm của đường cong elliptic. Mỗi bên có một private scalar và public point; kết hợp private scalar của mình với public point của bên kia tạo ra cùng một điểm bí mật theo quy tắc giao thức.

**ECDHE** là ECDH dùng khóa tạm thời (ephemeral) cho một phiên. Nếu private key dài hạn của máy chủ bị lộ sau này, kẻ tấn công vẫn không thể chỉ dựa vào private key đó để khôi phục các bí mật phiên trước đã được tạo bằng khóa ephemeral và xóa đúng cách. Thuộc tính này được gọi là **forward secrecy** (bí mật chuyển tiếp).

DH/ECDH tạo bí mật chung nhưng tự nó không xác thực danh tính đối tác. Đây là giới hạn quan trọng cần giải quyết trong giao thức.

## 4. Tấn công man-in-the-middle khi trao đổi khóa

Giả sử An và Bình trao đổi khóa DH nhưng không xác thực public value. Kẻ tấn công Minh có thể đứng giữa hai bên:

1. An gửi public value `A`; Minh chặn lại và gửi public value của Minh cho Bình.
2. Bình gửi public value `B`; Minh chặn lại và gửi public value khác của Minh cho An.
3. Minh thiết lập một bí mật với An và một bí mật khác với Bình.
4. Khi An gửi dữ liệu mã hóa bằng khóa phiên thứ nhất, Minh giải mã, đọc hoặc sửa nội dung, rồi mã hóa lại bằng khóa phiên thứ hai để gửi tới Bình.

```mermaid
sequenceDiagram
    participant A as An
    participant M as Minh (MITM)
    participant B as Bình
    A->>M: Public value A
    M->>B: Public value M_B
    B->>M: Public value B
    M->>A: Public value M_A
    Note over A,M: An và Minh có bí mật K_AM
    Note over M,B: Minh và Bình có bí mật K_MB
    A->>M: Dữ liệu mã hóa bằng K_AM
    M->>B: Dữ liệu đã đọc/sửa, mã hóa bằng K_MB
```

Hai bên có thể vẫn tạo ra khóa bí mật mạnh về mặt toán học, nhưng không biết khóa đang được chia sẻ với ai. Vì vậy, **bí mật khóa không đồng nghĩa với xác thực danh tính**.

Để chống MITM, giao thức cần xác thực khóa hoặc xác thực transcript trao đổi khóa. Các cách thường dùng gồm:

- Chữ ký số của máy chủ trên thông tin trao đổi khóa.
- Chứng thư số được xác minh qua một chuỗi CA đáng tin cậy.
- Khóa công khai được ghim (public-key pinning) hoặc phân phối qua một kênh tin cậy khác trong một số hệ thống.
- PSK (pre-shared key) được thiết lập an toàn từ trước và dùng để xác thực handshake theo giao thức.

## 5. Chữ ký số là gì?

**Chữ ký số (digital signature)** là cơ chế mật mã giúp bên nhận kiểm tra rằng:

- Chữ ký được tạo bằng private key tương ứng với public key dùng để xác minh.
- Nội dung được xác minh khớp với nội dung mà người ký đã ký, theo giả định an toàn của thuật toán.

Chữ ký số hỗ trợ tính toàn vẹn và xác thực nguồn gốc ở mức khóa. Khi danh tính gắn với public key được xác minh đáng tin cậy, chữ ký có thể hỗ trợ xác thực danh tính người ký. Chữ ký số không tự mã hóa nội dung, nên không cung cấp tính bí mật. Một chữ ký hợp lệ cũng không tự chứng minh thời điểm ký hoặc ngăn phát lại; giao thức cần đưa nonce, transcript, ngữ cảnh hay thông tin phiên vào phần được ký khi cần bảo đảm tính mới.

Chữ ký số cũng không tự động tạo ra bảo đảm pháp lý tuyệt đối về không thể chối bỏ (non-repudiation). Điều đó còn phụ thuộc vào cách định danh chủ thể, bảo vệ private key, kiểm soát quyền sử dụng khóa, thời điểm ký và quy trình pháp lý/vận hành liên quan.

Quy trình tổng quát:

1. Người ký tạo thông điệp `m`.
2. Thuật toán chữ ký dùng private key và thông điệp (hoặc giá trị băm theo thiết kế) để tạo chữ ký `σ`.
3. Người nhận nhận `m`, `σ` và public key đã được xác thực.
4. Người nhận chạy thuật toán verify. Kết quả hợp lệ cho biết chữ ký khớp với thông điệp và public key đó.

Ký hiệu khái quát:

\[
\sigma = \operatorname{Sign}(sk, m)
\]

\[
\operatorname{Verify}(pk, m, \sigma) \rightarrow
\{\text{valid},\ \text{invalid}\}
\]

Trong thực tế, thuật toán có thể băm thông điệp bên trong hoặc yêu cầu một cách tiền xử lý cụ thể. Ví dụ EdDSA có quy trình riêng; không nên tự băm hoặc mã hóa dữ liệu trước khi gọi thư viện nếu API đã định nghĩa việc đó.

### Chữ ký số không phải mã hóa

| Mục đích | Cơ chế | Ai có thể thực hiện? |
| --- | --- | --- |
| Giữ bí mật cho người nhận | Mã hóa bằng public key của người nhận | Bất kỳ ai có public key hợp lệ của người nhận |
| Khôi phục bản rõ | Giải mã bằng private key của người nhận | Người giữ private key tương ứng |
| Tạo chữ ký | Ký bằng private key của người ký | Người kiểm soát private key |
| Kiểm tra chữ ký | Verify bằng public key của người ký | Bất kỳ ai có public key đã xác thực |

Nếu một thông điệp cần cả bí mật và chữ ký, hệ thống có thể mã hóa cho người nhận và ký bằng khóa ký của người gửi. Giao thức phải quy định rõ thứ tự và định dạng để tránh lỗi xác thực hoặc diễn giải.

## 6. Hàm băm mật mã và vai trò trong chữ ký

Hàm băm mật mã nhận đầu vào có độ dài bất kỳ và tạo đầu ra có độ dài cố định. Một hàm băm phù hợp cần có các tính chất như:

- **Preimage resistance:** khó tìm đầu vào tạo ra một giá trị băm đã biết.
- **Second-preimage resistance:** khó tìm đầu vào khác có cùng giá trị băm với một đầu vào cho trước.
- **Collision resistance:** khó tìm bất kỳ hai đầu vào khác nhau có cùng giá trị băm.

Ví dụ, SHA-256 tạo digest 256 bit. Chữ ký thường được áp dụng lên thông điệp theo một quy trình có băm hoặc hashing nội bộ nhằm xử lý thông điệp dài và có cấu trúc an toàn.

Không phải mọi hàm băm đều còn an toàn cho chữ ký. MD5 và SHA-1 có điểm yếu collision đã biết và không nên dùng để xây dựng hệ thống chữ ký mới. Các lựa chọn hiện đại thường gồm SHA-256 hoặc SHA-384, tùy thuật toán và chuẩn áp dụng.

Hash không phải mã hóa: không có khóa giải mã để khôi phục bản rõ từ digest. Hash đơn thuần cũng không xác thực nguồn gốc vì bất kỳ ai cũng có thể tính lại digest nếu biết nội dung.

## 7. Các thuật toán chữ ký phổ biến

### RSA-PSS

RSA-PSS là lược đồ chữ ký dựa trên RSA với cơ chế encoding/padding có tính ngẫu nhiên được thiết kế cho chữ ký. Khi dùng RSA cho chữ ký mới, cần chọn padding phù hợp và thư viện chuẩn; không dùng raw RSA hoặc tự thiết kế padding.

### ECDSA

ECDSA là thuật toán chữ ký dựa trên đường cong elliptic. Một yêu cầu rất quan trọng là giá trị nonce `k` dùng trong mỗi lần ký phải được tạo đúng cách và không được tái sử dụng hoặc để lộ. Nếu nonce bị lặp hoặc suy đoán được, private key có thể bị khôi phục.

### EdDSA

EdDSA là họ thuật toán chữ ký dựa trên đường cong Edwards; Ed25519 là một biến thể phổ biến. Nó được thiết kế để có cách sử dụng tương đối đơn giản và tránh một số lỗi quản lý nonce thường gặp ở ECDSA. Vẫn phải dùng thư viện chuẩn và bảo vệ private key.

Không nên tự cài đặt RSA, ECDSA hoặc EdDSA trong ứng dụng thông thường. Thư viện mật mã được duy trì giúp xử lý encoding, kiểm tra tham số, constant-time behavior và các chi tiết dễ gây lỗi.

## 8. Chứng thư số và PKI

Một public key chỉ là dữ liệu khóa. Khi nhận được một public key qua mạng, người dùng chưa biết khóa đó thuộc về máy chủ hoặc cá nhân nào. Kẻ tấn công có thể thay public key bằng khóa của chính họ nếu kênh phân phối không được xác thực.

**Chứng thư số (digital certificate)** gắn một public key với danh tính hoặc tên miền theo chính sách của hệ thống. Trong hệ sinh thái TLS phổ biến, chứng thư thường theo định dạng X.509 và được một tổ chức chứng thực (CA) ký.

Chứng thư X.509 thường chứa:

- Subject hoặc thông tin định danh chủ thể.
- Subject Public Key Info (public key và thuật toán liên quan).
- Issuer (CA phát hành).
- Thời hạn hiệu lực `Not Before` và `Not After`.
- Serial number.
- Subject Alternative Name (SAN), ví dụ các tên miền được chứng thư bao phủ.
- Key Usage và Extended Key Usage, quy định mục đích sử dụng khóa/chứng thư.
- Chữ ký số của issuer trên nội dung chứng thư.

### Public Key Infrastructure (PKI)

**PKI** là tập hợp chính sách, vai trò, quy trình và công nghệ dùng để phát hành, phân phối, xác minh, gia hạn và thu hồi chứng thư khóa công khai.

Các thành phần thường gặp:

- **Root CA:** CA gốc mà hệ điều hành hoặc ứng dụng tin cậy thông qua trust store được cấu hình.
- **Intermediate CA:** CA trung gian được root CA hoặc CA cấp cao hơn ký, dùng để phát hành chứng thư cuối.
- **End-entity certificate:** chứng thư của máy chủ, người dùng hoặc thiết bị.
- **Relying party:** bên nhận chứng thư và quyết định có tin cậy public key hay không.
- **Trust store:** tập hợp các CA gốc được tin cậy bởi hệ điều hành, trình duyệt hoặc ứng dụng.

Chuỗi chứng thư thường có dạng:

```text
Root CA (được tin cậy)
   |
   +-- ký Intermediate CA
           |
           +-- ký chứng thư máy chủ api.example.test
```

Máy khách kiểm tra chữ ký trên từng mắt xích, xây dựng đường dẫn tới một trust anchor đáng tin cậy và kiểm tra các điều kiện như thời hạn, tên máy chủ, mục đích sử dụng, chính sách CA và trạng thái thu hồi theo cơ chế được áp dụng.

Một chứng thư có chữ ký hợp lệ không tự động có nghĩa mọi kết nối đều an toàn. Máy khách phải xác minh đúng hostname/SAN, thời hạn và chuỗi tin cậy; ứng dụng cũng phải bảo vệ private key của máy chủ.

### Thu hồi chứng thư

Chứng thư có thể cần bị thu hồi trước ngày hết hạn, ví dụ private key bị lộ hoặc thông tin cấp phát không còn đáng tin cậy. Các cơ chế thường gặp gồm:

- **CRL (Certificate Revocation List):** danh sách chứng thư đã bị thu hồi do CA phát hành.
- **OCSP (Online Certificate Status Protocol):** giao thức hỏi trạng thái chứng thư từ dịch vụ phản hồi.
- **OCSP stapling:** máy chủ gửi kèm phản hồi OCSP đã được ký để giảm số lần máy khách phải truy vấn trực tiếp CA/OCSP responder.

Chính sách kiểm tra thu hồi phụ thuộc ứng dụng, giao thức và môi trường. Không phải mọi client đều xử lý CRL/OCSP giống nhau; cần biết hành vi của nền tảng đang sử dụng.

## 9. Mã hóa lai: kết hợp khóa công khai và khóa đối xứng

Mã hóa bất đối xứng thuận tiện cho việc thiết lập bí mật nhưng thường chậm và không phù hợp để mã hóa lượng dữ liệu lớn. Mã hóa đối xứng như AES-GCM hoặc ChaCha20-Poly1305 nhanh hơn và phù hợp cho dữ liệu phiên.

Một **KEM (Key Encapsulation Mechanism)** là cơ chế tạo và đóng gói một bí mật chung bằng khóa công khai. Người gửi dùng public key của người nhận để chạy encapsulation, nhận được ciphertext cùng shared secret; người nhận dùng private key để decapsulation và thu lại cùng shared secret. KEM thường được dùng để thiết lập khóa cho mã hóa đối xứng. Nó khác với DH/ECDH tương tác, nơi hai bên đóng góp khóa tạm thời của mình để thỏa thuận bí mật chung.

**Mã hóa lai (hybrid encryption)** kết hợp hai nhóm cơ chế:

1. Dùng public-key encryption, KEM hoặc key agreement để thiết lập bí mật phiên.
2. Dùng KDF dẫn xuất các khóa đối xứng từ bí mật đó và context của giao thức.
3. Dùng AEAD để mã hóa và xác thực dữ liệu ứng dụng.

```mermaid
flowchart TD
    A[Khóa công khai / KEM / Key agreement] --> B[Bí mật chung hoặc khóa được đóng gói]
    B --> C[KDF: dẫn xuất khóa phiên]
    C --> D[Khóa AEAD]
    D --> E[Mã hóa dữ liệu phiên]
    E --> F[Ciphertext + authentication tag]
```

AEAD (Authenticated Encryption with Associated Data) cung cấp cả tính bí mật và kiểm tra toàn vẹn/xác thực dữ liệu dưới khóa đối xứng. Các trường metadata không mã hóa nhưng cần được bảo vệ có thể được đưa vào Associated Data.

Mã hóa lai không tự giải quyết việc xác thực danh tính. Nếu public key hoặc KEM key không được xác thực, kẻ tấn công vẫn có thể thay khóa trong quá trình thiết lập. Giao thức cần chứng thư, chữ ký, PSK hoặc cơ chế xác thực phù hợp.

## 10. KDF và quản lý khóa phiên

Giá trị bí mật từ DH/ECDH hoặc KEM thường không nên dùng trực tiếp làm khóa AEAD. **KDF (Key Derivation Function)** biến bí mật đầu vào thành một hoặc nhiều khóa có độ dài phù hợp, gắn với context và mục đích cụ thể.

Một KDF tốt giúp:

- Tạo khóa riêng cho từng hướng truyền hoặc từng mục đích.
- Tách biệt khóa mã hóa, khóa xác thực hoặc khóa dẫn xuất tiếp theo.
- Gắn khóa với transcript, danh tính, thuật toán và thông tin phiên.
- Tránh dùng lại một khóa trong nhiều giao thức hoặc vai trò không tương thích.

HKDF là một KDF phổ biến dựa trên HMAC. Trong TLS 1.3, HKDF được dùng để dẫn xuất các traffic secret và traffic key theo các giai đoạn của handshake.

Khóa phiên cần có vòng đời rõ ràng: tạo bằng nguồn ngẫu nhiên an toàn hoặc key agreement phù hợp, giới hạn phạm vi sử dụng, thay mới khi cần và xóa khỏi bộ nhớ khi không còn cần thiết theo khả năng của nền tảng.

## 11. TLS kết hợp trao đổi khóa, chứng thư và chữ ký số

TLS là giao thức bảo vệ dữ liệu truyền giữa client và server. Trong TLS 1.3 với handshake chứng thư và (EC)DHE thông thường, các thành phần phối hợp như sau:

1. Client và server trao đổi thông điệp mở đầu để thống nhất phiên bản, cipher suite và tham số key share phù hợp.
2. Hai bên dùng ephemeral Diffie–Hellman (thường ECDHE) để cùng tính bí mật handshake.
3. Server gửi Certificate chứa public key và danh tính được CA ký.
4. Server gửi CertificateVerify, dùng private key tương ứng để ký transcript handshake; client xác minh bằng public key trong chứng thư.
5. Client kiểm tra chuỗi chứng thư, tên máy chủ, thời hạn và các điều kiện tin cậy.
6. Hai bên dùng HKDF và transcript để dẫn xuất handshake keys, sau đó application traffic keys.
7. Dữ liệu ứng dụng được bảo vệ bằng AEAD, ví dụ AES-GCM hoặc ChaCha20-Poly1305.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: ClientHello + ephemeral key share
    S->>C: ServerHello + ephemeral key share
    Note over C,S: Hai bên tính bí mật ECDHE và dẫn xuất handshake keys
    S->>C: EncryptedExtensions + Certificate
    S->>C: CertificateVerify (chữ ký transcript)
    S->>C: Finished
    Note over C: Kiểm tra chain, hostname và chữ ký
    C->>S: Finished
    Note over C,S: Dẫn xuất application traffic keys
    C->>S: Application data được bảo vệ bằng AEAD
    S->>C: Application data được bảo vệ bằng AEAD
```

Đây là luồng khái quát cho handshake TLS 1.3 dùng xác thực bằng chứng thư. TLS 1.3 còn hỗ trợ PSK/resumption và các biến thể khác; thông điệp cụ thể có thể thay đổi theo chế độ.

TLS 1.3 không dùng RSA key transport kiểu cũ để mã hóa pre-master secret như một số cấu hình TLS đời trước. RSA vẫn có thể được dùng cho chữ ký chứng thư/handshake trong những trường hợp được hỗ trợ, còn key agreement thường dùng (EC)DHE hoặc PSK.

## 12. Tính bí mật, toàn vẹn và xác thực là các mục tiêu khác nhau

Một kênh an toàn cần kết hợp nhiều thuộc tính:

| Thuộc tính | Câu hỏi | Cơ chế thường dùng |
| --- | --- | --- |
| Confidentiality (bí mật) | Người ngoài có đọc được dữ liệu không? | Mã hóa đối xứng hoặc bất đối xứng đúng cách. |
| Integrity (toàn vẹn) | Dữ liệu có bị sửa đổi mà không bị phát hiện không? | MAC, AEAD hoặc chữ ký số. |
| Authentication (xác thực) | Ta đang giao tiếp với ai hoặc dữ liệu do ai tạo? | Chứng thư, chữ ký, PSK hoặc cơ chế xác thực khác. |
| Forward secrecy | Khóa dài hạn bị lộ sau này có làm lộ phiên cũ không? | Ephemeral DH/ECDH và xóa khóa tạm thời đúng cách. |
| Replay protection | Bản tin cũ có thể bị gửi lại để gây tác động không? | Nonce, sequence number, timestamp hoặc trạng thái phiên theo giao thức. |

Chữ ký số có thể xác thực nguồn gốc ở mức khóa và bảo vệ toàn vẹn, nhưng không giữ bí mật. Mã hóa public-key có thể giữ bí mật cho người nhận, nhưng nếu public key bị thay thế thì người gửi có thể mã hóa cho kẻ tấn công. DH/ECDH tạo bí mật chung nhưng không xác thực ai đang cùng tạo khóa.

## 13. Quản lý private key và vòng đời chứng thư

An toàn của hệ thống phụ thuộc vào việc bảo vệ private key. Nếu private key của máy chủ bị sao chép, kẻ tấn công có thể giả mạo chữ ký hoặc thực hiện các thao tác mà khóa đó cho phép, tùy giao thức và loại khóa.

Các nguyên tắc quản lý khóa:

- Sinh khóa bằng bộ sinh số ngẫu nhiên mật mã (CSPRNG) của hệ điều hành hoặc thư viện tin cậy.
- Giới hạn quyền đọc private key và tránh đưa khóa vào source code, image container, log hoặc kho lưu trữ công khai.
- Dùng HSM, TPM hoặc dịch vụ quản lý khóa khi mức độ rủi ro và yêu cầu vận hành phù hợp.
- Phân biệt khóa ký, khóa mã hóa, khóa CA và khóa phiên; không tái sử dụng tùy tiện.
- Có quy trình backup, rotation, gia hạn và thu hồi được kiểm soát.
- Khi nghi ngờ lộ khóa, thu hồi chứng thư liên quan, tạo khóa mới và điều tra phạm vi ảnh hưởng.

Private key không nên được gửi cho bên khác. Nếu nhiều máy chủ cần dùng cùng một danh tính, cần thiết kế cơ chế cấp phát/ủy quyền phù hợp thay vì sao chép khóa bí mật một cách tùy tiện.

## 14. Các lỗi triển khai thường gặp

- **Dùng public key chưa xác thực:** kẻ tấn công có thể thay khóa và thực hiện MITM.
- **Nhầm chữ ký với mã hóa:** chữ ký không làm nội dung bí mật; mã hóa không tự chứng minh ai đã gửi nội dung.
- **Dùng RSA không padding hoặc padding cũ:** có thể tạo lỗ hổng nghiêm trọng. Dùng RSA-OAEP cho mã hóa và RSA-PSS cho chữ ký khi phù hợp.
- **Tái sử dụng nonce ECDSA:** có thể làm lộ private key.
- **Tự thiết kế giao thức:** dễ bỏ sót xác thực transcript, ràng buộc danh tính, domain separation hoặc replay protection.
- **Dùng thuật toán/hash lỗi thời:** MD5, SHA-1 và các cấu hình khóa yếu không phù hợp cho hệ thống mới.
- **Không kiểm tra hostname/SAN:** chứng thư hợp lệ về chữ ký nhưng không đại diện cho máy chủ mà client định kết nối.
- **Bỏ qua thời hạn hoặc trạng thái chứng thư:** có thể tiếp tục tin khóa đã hết hạn hoặc bị thu hồi theo chính sách của ứng dụng.
- **Lưu private key không an toàn:** khóa có thể bị lộ qua file permission, log, repository hoặc backup.
- **Dùng lại khóa phiên quá lâu:** tăng phạm vi ảnh hưởng nếu khóa bị lộ và có thể vi phạm giới hạn sử dụng của thuật toán.

Trong ứng dụng thực tế, hãy dùng thư viện TLS và thư viện mật mã được duy trì. Tránh tự viết thuật toán hoặc tự ghép primitive thành giao thức mới.

## 15. Ví dụ chọn cơ chế theo mục tiêu

| Nhu cầu | Cách tiếp cận phù hợp |
| --- | --- |
| Gửi một bí mật nhỏ cho người nhận có public key đã xác thực | Mã hóa public-key với lược đồ an toàn như RSA-OAEP hoặc KEM phù hợp. |
| Hai máy chủ cần tạo khóa phiên và có xác thực | (EC)DHE kết hợp chữ ký/chứng thư hoặc PSK theo giao thức. |
| Phát hành phần mềm để người dùng kiểm tra nguồn gốc | Ký artifact bằng private signing key; phân phối public key/chứng thư qua trust channel. |
| Xác minh một tệp không bị thay đổi và biết ai ký | Chữ ký số trên artifact hoặc digest theo định dạng chuẩn. |
| Mã hóa luồng dữ liệu lớn hai chiều | Dẫn xuất traffic key rồi dùng AEAD đối xứng. |
| Kết nối API qua mạng công cộng | TLS được cấu hình đúng, kiểm tra chứng thư và hostname. |

### Ví dụ: ký và xác minh một gói phần mềm

1. Nhà phát hành tạo digest của gói phần mềm theo quy trình định dạng đã chọn.
2. Công cụ ký dùng private signing key để tạo chữ ký.
3. Nhà phát hành phân phối gói, chữ ký và thông tin public key/chứng thư.
4. Máy khách xác minh chứng thư hoặc public key theo trust policy.
5. Máy khách xác minh chữ ký trên đúng artifact/digest.
6. Chỉ khi chữ ký hợp lệ và danh tính khóa được tin cậy theo chính sách, máy khách mới coi gói đến từ nhà phát hành dự kiến.

Nếu chỉ tải cả gói và public key từ cùng một máy chủ không xác thực, kẻ tấn công kiểm soát máy chủ có thể thay cả hai. Vì vậy, trust anchor phải được phân phối hoặc xác minh qua một kênh độc lập đáng tin cậy.

## 16. Tóm tắt cách ba cơ chế phối hợp

```mermaid
flowchart TD
    A[Public key đã xác thực] --> B[Key exchange / key agreement]
    B --> C[Bí mật chung]
    C --> D[KDF]
    D --> E[Khóa phiên đối xứng]
    E --> F[AEAD bảo vệ dữ liệu]
    G[Private signing key] --> H[Chữ ký trên transcript hoặc thông điệp]
    H --> I[Public key / certificate để xác minh]
    I --> J[Xác thực đối tác và toàn vẹn]
    J --> B
```

Mã hóa bất đối xứng, trao đổi khóa và chữ ký số giải quyết những phần khác nhau của bài toán. Mã hóa khóa công khai có thể bảo vệ bí mật gửi tới chủ sở hữu private key; DH/ECDH tạo bí mật chung; chữ ký và chứng thư gắn public key với danh tính và xác thực dữ liệu trao đổi. KDF và AEAD sau đó cung cấp các khóa phiên để bảo vệ dữ liệu thực tế.

## Ghi nhớ

- Public key có thể phân phối; private key phải được bảo vệ. Cặp khóa hỗ trợ các mục đích khác nhau tùy thuật toán.
- Mã hóa bất đối xứng bảo vệ bí mật cho người nhận nhưng cần xác thực public key để tránh MITM.
- RSA thực tế cần padding an toàn: RSA-OAEP cho mã hóa, RSA-PSS cho chữ ký; không dùng textbook RSA.
- DH/ECDH tạo bí mật chung qua kênh nghe lén được; KDF dẫn xuất khóa phiên từ bí mật đó.
- ECDHE dùng khóa tạm thời và có thể cung cấp forward secrecy khi khóa tạm thời được quản lý/xóa đúng cách.
- Trao đổi khóa không tự xác thực danh tính. Chữ ký, chứng thư hoặc PSK giúp xác thực handshake.
- Chữ ký số được tạo bằng private key và xác minh bằng public key; chữ ký hỗ trợ toàn vẹn và xác thực nguồn gốc ở mức khóa, không cung cấp bí mật.
- Chứng thư X.509 và PKI gắn public key với danh tính qua chuỗi CA; client cần kiểm tra chain, hostname, thời hạn và chính sách tin cậy.
- Mã hóa lai dùng cơ chế khóa công khai để thiết lập bí mật, KDF để dẫn xuất khóa và AEAD đối xứng để bảo vệ dữ liệu lớn.
- TLS kết hợp trao đổi khóa, chứng thư/chữ ký và AEAD; nên dùng thư viện chuẩn thay vì tự thiết kế giao thức mật mã.
