# Hàm băm mật mã, MAC, HMAC và phạm vi bảo đảm

## 1. Vì sao hệ thống cần hàm băm và mã xác thực?

Khi tải một tệp, nhận một thông điệp qua mạng hoặc lưu một bản ghi, hệ thống cần biết dữ liệu có bị thay đổi hay không. Trong môi trường có đối thủ, chỉ so sánh kích thước hoặc dùng checksum thông thường là chưa đủ: kẻ tấn công có thể sửa dữ liệu và tính lại checksum.

Mật mã cung cấp các công cụ để kiểm tra dữ liệu:

- **Hàm băm mật mã (cryptographic hash):** ánh xạ dữ liệu có độ dài bất kỳ thành một giá trị băm có độ dài cố định. Hàm băm hỗ trợ nhận diện thay đổi và xây dựng nhiều giao thức mật mã.
- **Mã xác thực thông điệp (Message Authentication Code, MAC):** tạo một thẻ xác thực (tag) dựa trên thông điệp và khóa bí mật dùng chung. Bên nhận có khóa phù hợp có thể kiểm tra tính toàn vẹn và nguồn gốc theo mô hình khóa.
- **HMAC (Hash-based Message Authentication Code):** một cách xây dựng MAC chuẩn hóa dựa trên hàm băm mật mã như SHA-256.

Ba khái niệm này có liên hệ nhưng không thay thế nhau. Hash thông thường không chứng minh ai tạo dữ liệu; MAC cần khóa bí mật; HMAC là một cấu trúc MAC dùng hàm băm.

Trong môn **Computer Science System Foundations**, các primitive này kết nối biểu diễn dữ liệu, giao thức mạng, quản lý khóa, lưu trữ an toàn và thiết kế kênh truyền. Hiểu đúng phạm vi bảo đảm giúp tránh những lỗi như dùng hash thay MAC, dùng HMAC như mã hóa hoặc bỏ qua tấn công phát lại.

## 2. Hàm băm mật mã là gì?

Hàm băm mật mã nhận đầu vào có độ dài bất kỳ và tạo ra một digest (giá trị băm) có độ dài cố định.

\[
h = H(m)
\]

Trong đó:

- \(m\) là thông điệp hoặc dữ liệu đầu vào.
- \(H\) là thuật toán băm.
- \(h\) là digest.

Ví dụ, SHA-256 luôn tạo digest 256 bit (32 byte), bất kể đầu vào là một ký tự hay một tệp nhiều gigabyte.

~~~text
Thông điệp:  "hello"
        |
        v
     SHA-256
        |
        v
Digest: 2cf24dba... (256 bit)
~~~

Hàm băm mật mã được thiết kế để tính toán hiệu quả theo chiều xuôi nhưng khó thực hiện một số bài toán ngược. Với một thuật toán phù hợp, thay đổi rất nhỏ ở đầu vào thường làm digest thay đổi mạnh; hiện tượng này thường được gọi là avalanche effect.

Hàm băm là hàm xác định: cùng một đầu vào và cùng thuật toán luôn cho cùng digest. Điều này giúp hai bên tính và so sánh fingerprint của dữ liệu.

## 3. Ba thuộc tính an toàn cốt lõi của hàm băm

Một hàm băm mật mã thường được đánh giá qua ba thuộc tính.

### 3.1. Kháng tiền ảnh (preimage resistance)

Cho trước một digest \(h\), việc tìm một thông điệp \(m\) sao cho:

\[
H(m)=h
\]

phải khó về mặt tính toán.

Thuộc tính này ngăn đối thủ dễ dàng suy ngược dữ liệu đầu vào từ digest. Tuy nhiên, nếu dữ liệu đầu vào thuộc một tập nhỏ và dễ đoán, đối thủ vẫn có thể thử từng khả năng rồi băm để so sánh. Vì vậy, hash không che giấu nội dung như mã hóa.

### 3.2. Kháng tiền ảnh thứ hai (second-preimage resistance)

Cho trước một thông điệp \(m_1\), việc tìm một thông điệp khác \(m_2\) sao cho:

\[
m_2 \ne m_1,\quad H(m_2)=H(m_1)
\]

phải khó.

Thuộc tính này quan trọng khi digest được dùng làm dấu vân tay của một đối tượng cụ thể. Đối thủ không thể dễ dàng thay đối tượng ban đầu bằng một đối tượng khác có cùng digest.

### 3.3. Kháng va chạm (collision resistance)

Việc tìm bất kỳ hai thông điệp khác nhau \(m_1,m_2\) thỏa mãn:

\[
m_1 \ne m_2,\quad H(m_1)=H(m_2)
\]

phải khó.

Khác với second-preimage, đối thủ được tự chọn cả hai thông điệp. Với digest \(n\) bit, tìm va chạm tổng quát có chi phí xấp xỉ \(2^{n/2}\) lần thử do birthday bound; tìm tiền ảnh tổng quát có chi phí xấp xỉ \(2^n\).

Với SHA-256, các mức tham khảo lý thuyết này lần lượt là khoảng \(2^{128}\) và \(2^{256}\) phép thử. Đây là mô hình khái quát, không phải cam kết rằng mọi triển khai hoặc mọi giao thức đều đạt đúng các mức đó.

## 4. Hash, checksum, mã hóa và MAC khác nhau thế nào?

Các công cụ này phục vụ những mục tiêu khác nhau:

| Cơ chế | Cần khóa bí mật? | Có thể khôi phục dữ liệu gốc? | Bảo đảm chính |
|---|---:|---:|---|
| Checksum (ví dụ CRC) | Không | Không | Phát hiện lỗi truyền/lưu trữ ngẫu nhiên |
| Hash mật mã | Không | Không | Fingerprint; hỗ trợ kiểm tra thay đổi khi digest được tin cậy |
| Mã hóa | Có khóa | Có, nếu giải mã đúng | Tính bí mật |
| MAC/HMAC | Có khóa dùng chung | Không | Toàn vẹn và xác thực theo khóa |
| Chữ ký số | Khóa riêng để ký, khóa công khai để xác minh | Không | Toàn vẹn, xác thực người giữ khóa riêng và khả năng kiểm chứng công khai |

CRC rất hữu ích để phát hiện lỗi phần cứng hoặc lỗi truyền ngẫu nhiên, nhưng đối thủ có thể sửa dữ liệu rồi tính lại CRC. Hash mật mã mạnh hơn trước va chạm có chủ đích, nhưng nếu hash được gửi cùng dữ liệu qua một kênh không đáng tin cậy, đối thủ có thể thay cả hai.

Mã hóa không tự động bảo đảm tính toàn vẹn. Khi cần cả bí mật và xác thực, hệ thống thường dùng mã hóa xác thực (Authenticated Encryption with Associated Data, AEAD), chẳng hạn AES-GCM hoặc ChaCha20-Poly1305.

MAC/HMAC không mã hóa nội dung. Người quan sát vẫn đọc được thông điệp nếu không có lớp mã hóa riêng.

## 5. Hash không tự xác thực nguồn gốc dữ liệu

Giả sử máy chủ cung cấp một tệp và digest SHA-256 của tệp đó. Người tải tệp tính lại digest rồi so sánh:

- Nếu hai digest giống nhau, tệp nhận được khớp với digest được cung cấp.
- Nếu khác nhau, tệp có thể bị hỏng hoặc đã bị thay đổi.

Nhưng nếu đối thủ có thể thay cả tệp lẫn digest trên cùng kênh, phép kiểm tra không phát hiện được cuộc tấn công. Bên nhận cần lấy digest từ một nguồn đã được xác thực, chẳng hạn chữ ký số, kênh tin cậy hoặc metadata có MAC.

Vì vậy, phát biểu chính xác là: **hash giúp kiểm tra tính nhất quán với một digest đáng tin cậy**. Hash đơn lẻ không chứng minh tác giả, không chứng minh máy chủ gửi dữ liệu và không tạo ra bí mật.

Ví dụ với một bản phát hành phần mềm, nhà phát triển có thể ký manifest chứa digest của từng gói. Người dùng xác minh chữ ký của manifest bằng khóa công khai đáng tin cậy, rồi mới dùng digest trong manifest để kiểm tra các tệp đã tải.

## 6. Các thuật toán hash thường gặp

Một số họ thuật toán hiện đại:

| Thuật toán | Đầu ra | Ghi chú |
|---|---:|---|
| SHA-256 | 256 bit | Thuộc họ SHA-2, được dùng rộng rãi |
| SHA-384 | 384 bit | Biến thể SHA-2 |
| SHA-512 | 512 bit | Biến thể SHA-2 |
| SHA3-256 | 256 bit | Thuộc họ SHA-3, cấu trúc sponge |
| BLAKE2 | Tùy cấu hình | Họ hash hiệu năng cao, có chế độ keyed |

MD5 và SHA-1 có các điểm yếu va chạm đã được công bố; không dùng chúng cho mục đích cần kháng va chạm mật mã mới. Khi chọn thuật toán, cần tuân thủ chuẩn và chính sách của giao thức thay vì tự ý thay đổi tên thuật toán hoặc kích thước digest.

Không nên nhầm tốc độ nhanh là luôn tốt. Hash tổng quát như SHA-256 được thiết kế để xử lý dữ liệu hiệu quả. Hash mật khẩu cần chủ động làm chậm và tăng chi phí bộ nhớ để chống dò mật khẩu hàng loạt; đó là một bài toán khác.

## 7. MAC là gì?

MAC là một giá trị xác thực được tính từ thông điệp và khóa bí mật dùng chung:

\[
t = \operatorname{MAC}_K(m)
\]

Trong đó:

- \(K\) là khóa bí mật.
- \(m\) là thông điệp.
- \(t\) là tag.

Bên gửi truyền thông điệp cùng tag. Bên nhận có cùng khóa tính lại tag và so sánh với tag nhận được. Nếu kiểm tra thành công, bên nhận có bằng chứng mật mã rằng thông điệp khớp với tag được tạo bởi một bên biết khóa, với giả định thuật toán và khóa an toàn.

~~~mermaid
sequenceDiagram
    participant A as Bên gửi
    participant B as Bên nhận
    A->>A: Tính tag = MAC(K, message)
    A->>B: Gửi message và tag
    B->>B: Tính lại tag với K
    B->>B: So sánh tag theo cách an toàn
    B-->>A: Chấp nhận nếu tag hợp lệ
~~~

MAC được dùng trong giao thức mạng, API nội bộ, xác thực thông điệp giữa dịch vụ, kiểm tra bản ghi và nhiều hệ thống lưu trữ.

## 8. MAC bảo đảm điều gì và không bảo đảm điều gì?

Một MAC an toàn có thể cung cấp:

- **Toàn vẹn (integrity):** thay đổi thông điệp mà không có khóa khiến tag không còn hợp lệ, trừ xác suất giả mạo rất nhỏ.
- **Xác thực theo khóa (key-based data origin authentication):** thông điệp hợp lệ được tạo bởi một thực thể biết khóa dùng chung, theo mô hình tin cậy của hệ thống.
- **Phát hiện sửa đổi:** bên nhận từ chối thông điệp nếu tag không khớp.

MAC không tự cung cấp:

- **Bí mật:** nội dung vẫn có thể đọc được nếu không mã hóa.
- **Chống phát lại (replay protection):** một thông điệp hợp lệ cũ có thể được gửi lại nguyên vẹn.
- **Chống chối bỏ (non-repudiation):** mọi bên giữ cùng khóa đều có thể tạo tag hợp lệ, nên không thể chứng minh duy nhất bên nào đã tạo thông điệp.
- **Quản lý danh tính:** MAC chỉ chứng minh người tạo biết khóa; hệ thống phải quản lý việc cấp khóa và gắn khóa với danh tính.
- **Tính đúng đắn nghiệp vụ:** tag hợp lệ không có nghĩa yêu cầu chuyển tiền, cập nhật quyền hoặc thao tác ứng dụng là hợp lệ.

Nếu nhiều dịch vụ dùng chung một khóa MAC, bất kỳ dịch vụ nào trong nhóm đó cũng có thể tạo thông điệp mà các bên khác chấp nhận. Muốn phân biệt nguồn gửi, cần khóa riêng theo đối tác hoặc một cơ chế xác thực phù hợp hơn.

## 9. HMAC: MAC dựa trên hàm băm

HMAC là cấu trúc MAC được xây dựng từ hàm băm mật mã. Nó dùng khóa bí mật và hai lần băm có cấu trúc, thay vì chỉ nối khóa vào thông điệp rồi băm một lần.

Công thức tổng quát:

\[
\operatorname{HMAC}_K(m)
=
H\left((K' \oplus opad)\ \|\ 
H((K' \oplus ipad)\ \|\ m)\right)
\]

Trong đó:

- \(H\) là hàm băm được chọn.
- \(K'\) là khóa đã được chuẩn hóa theo kích thước block của hàm băm.
- \(ipad\) là byte 0x36 lặp lại theo độ dài block.
- \(opad\) là byte 0x5c lặp lại theo độ dài block.
- \(\oplus\) là XOR.
- \(\|\) là phép nối byte.

Quy trình chuẩn hóa khóa thường là:

1. Nếu khóa dài hơn kích thước block \(B\), băm khóa trước.
2. Nếu khóa ngắn hơn \(B\), đệm thêm byte 0 đến đủ \(B\).
3. XOR khóa đã chuẩn hóa với ipad và opad để tạo hai khóa con nội bộ.
4. Băm thông điệp bên trong, rồi băm kết quả cùng phần đệm bên ngoài.

HMAC được thiết kế để dùng an toàn với các hàm băm có cấu trúc block phù hợp. Không nên tự thay công thức hoặc bỏ một trong hai lớp băm.

## 10. Vì sao không dùng H(key || message)?

Một cách tưởng như đơn giản là:

\[
H(K \| m)
\]

Cách nối khóa rồi băm này không phải MAC an toàn tổng quát. Với các hash kiểu Merkle–Damgård như MD5, SHA-1 và SHA-256, cấu trúc có thể chịu tấn công length extension trong một số thiết kế: từ digest của K nối với m, đối thủ có thể tính digest của một chuỗi mở rộng mà không biết K.

HMAC dùng cấu trúc inner/outer với khóa được trộn theo hai cách riêng. Cấu trúc chuẩn này tránh lỗi length extension trực tiếp của cách băm khóa nối thông điệp.

Điều đó không có nghĩa HMAC miễn nhiễm với mọi lỗi. Hệ thống vẫn có thể bị tấn công nếu:

- Khóa yếu, bị lộ hoặc dùng lại sai phạm vi.
- Thông điệp không bao gồm trường quan trọng.
- Có lỗi canonicalization hoặc encoding.
- Tag bị cắt quá ngắn.
- So sánh tag làm lộ thông tin thời gian.
- Giao thức không kiểm tra freshness và replay.

Hãy dùng thư viện mật mã chuẩn thay vì tự xây MAC.

## 11. HMAC-SHA-256 trong Python

Ví dụ sau tạo và xác minh HMAC bằng thư viện chuẩn **hmac**, **hashlib** và **secrets**.

~~~python
import hashlib
import hmac
import secrets

# Trong ứng dụng thật, khóa được tạo một lần và lưu trong kho bí mật.
key = secrets.token_bytes(32)

message = b"POST\n/v1/payments\namount=250000"

# Bên gửi tạo tag.
tag = hmac.new(key, message, hashlib.sha256).digest()

# Bên nhận tính lại và so sánh với tag nhận được.
received_tag = tag  # Minh họa: trong thực tế lấy từ request.
expected_tag = hmac.new(key, message, hashlib.sha256).digest()

if hmac.compare_digest(expected_tag, received_tag):
    print("Thông điệp hợp lệ")
else:
    print("Từ chối thông điệp")
~~~

Một số điểm quan trọng:

- **secrets.token_bytes(32)** tạo 32 byte ngẫu nhiên phù hợp làm khóa cho ví dụ HMAC-SHA-256.
- **digest()** trả về tag dạng byte; **hexdigest()** trả về biểu diễn hex để hiển thị hoặc truyền trong định dạng văn bản.
- **hmac.compare_digest()** được thiết kế để so sánh theo cách giảm rò rỉ thời gian so với phép so sánh chuỗi thông thường.
- Bên gửi và bên nhận phải thống nhất chính xác byte thông điệp, thuật toán, encoding và định dạng tag.
- Khóa bí mật không được gửi kèm thông điệp hoặc ghi vào log.

## 12. Băm tệp theo luồng

Với tệp lớn, không cần đọc toàn bộ tệp vào RAM. Có thể cập nhật hash theo từng khối:

~~~python
import hashlib

def sha256_file(path):
    digest = hashlib.sha256()

    with open(path, "rb") as file:
        while True:
            chunk = file.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)

    return digest.hexdigest()

print(sha256_file("release.tar"))
~~~

Cách này dùng bộ nhớ gần như cố định theo kích thước chunk. Kết quả giống với việc băm toàn bộ byte của tệp trong một lần gọi.

Nếu digest kỳ vọng được lấy từ một manifest không đáng tin cậy, phép so sánh chỉ xác nhận sự nhất quán với manifest đó. Hãy xác thực chữ ký hoặc nguồn phát hành của manifest trước.

## 13. Xác thực thông điệp trong API và giao thức

Một API có thể dùng HMAC để xác thực request giữa client và server. Bên gửi tạo tag trên một biểu diễn byte thống nhất của các trường quan trọng.

Ví dụ, dữ liệu cần được ràng buộc có thể gồm:

- Phiên bản giao thức.
- Phương thức HTTP.
- Đường dẫn tài nguyên.
- Timestamp.
- Nonce hoặc sequence number.
- Digest của body hoặc chính body.
- Định danh client hoặc key identifier.

Nếu tag chỉ bao phủ body mà bỏ qua đường dẫn hoặc phương thức, kẻ tấn công có thể chuyển một request hợp lệ sang endpoint khác trong một số thiết kế. Nếu không ràng buộc timestamp hoặc nonce, thông điệp cũ có thể được phát lại.

### 13.1. Canonicalization và encoding

Hai bên phải tạo cùng một chuỗi byte từ cùng một request. Các khác biệt như thứ tự trường, khoảng trắng, encoding Unicode, cách viết số hoặc cách chuẩn hóa URL có thể khiến tag không khớp.

Không nên ghép các trường tùy ý bằng dấu phân cách có thể xuất hiện trong chính dữ liệu mà không có quy tắc escaping rõ ràng. Các cách an toàn hơn gồm:

- Dùng định dạng chuẩn hóa đã được đặc tả.
- Dùng length-prefix cho từng trường.
- Dùng encoding có cấu trúc với quy tắc canonicalization chặt chẽ.
- Phiên bản hóa định dạng để có thể thay đổi mà không nhập nhằng.

Ví dụ minh họa một thông điệp có trường độ dài cố định:

~~~python
def encode_field(value: bytes) -> bytes:
    if len(value) > 0xFFFFFFFF:
        raise ValueError("field quá dài")
    return len(value).to_bytes(4, "big") + value

def canonical_request(method, path, timestamp, nonce, body):
    fields = [
        b"api-mac-v1",
        method.encode("ascii"),
        path.encode("utf-8"),
        timestamp.encode("ascii"),
        nonce,
        body,
    ]
    return b"".join(encode_field(field) for field in fields)
~~~

Ví dụ này chỉ minh họa cách tránh nhập nhằng khi nối trường. Một giao thức thực tế còn phải quy định chuẩn hóa URL, giới hạn độ dài, cách mã hóa, xử lý Unicode, thuật toán, key identifier và quy tắc từ chối request.

## 14. Chống phát lại bằng nonce, timestamp và sequence number

MAC xác nhận thông điệp và tag khớp nhau, nhưng không biết thông điệp đã được xử lý trước đó hay chưa. Kẻ tấn công có thể ghi lại một request hợp lệ rồi gửi lại.

Các cách thường dùng:

- **Nonce:** giá trị duy nhất cho mỗi request. Bên nhận lưu nonce đã dùng trong khoảng thời gian liên quan và từ chối nonce lặp.
- **Timestamp:** ràng buộc request vào một cửa sổ thời gian. Server từ chối request quá cũ hoặc quá xa trong tương lai.
- **Sequence number:** bộ đếm tăng theo thứ tự. Bên nhận kiểm tra số thứ tự chưa được xử lý hoặc nằm trong cửa sổ cho phép.

Các trường này phải nằm trong dữ liệu được MAC xác thực. Nếu nonce được gửi bên ngoài tag, đối thủ có thể sửa nó.

Timestamp một mình không luôn đủ: trong cửa sổ chấp nhận, cùng một request có thể bị phát lại nhiều lần. Hệ thống thường kết hợp timestamp với nonce được lưu chống trùng hoặc sequence number được quản lý bền vững.

## 15. Quản lý khóa HMAC

Độ an toàn của HMAC phụ thuộc trực tiếp vào bí mật và chất lượng khóa.

Một quy trình quản lý khóa cần chú ý:

1. **Sinh khóa:** dùng bộ sinh số ngẫu nhiên mật mã (CSPRNG), không dùng tên người dùng, thời gian hoặc chuỗi dễ đoán.
2. **Độ dài:** chọn độ dài phù hợp với thuật toán và chính sách. Với HMAC-SHA-256, khóa ngẫu nhiên 32 byte là lựa chọn thực tế phổ biến.
3. **Lưu trữ:** dùng secret manager, KMS hoặc HSM khi phù hợp; giới hạn tiến trình và người vận hành được đọc khóa.
4. **Phân tách mục đích:** không dùng cùng một khóa cho nhiều giao thức hoặc nhiều vai trò không liên quan.
5. **Xoay vòng:** hỗ trợ key identifier và thời gian chuyển tiếp để thay khóa mà không làm gián đoạn hệ thống.
6. **Thu hồi:** khi nghi ngờ lộ khóa, vô hiệu hóa khóa cũ và phát hành khóa mới.
7. **Giám sát:** không ghi khóa hoặc tag nhạy cảm vào log theo cách có thể hỗ trợ giả mạo hay rò rỉ thông tin.

Nếu khóa gốc cần tạo nhiều khóa con, dùng KDF chuẩn như HKDF với context/info riêng cho từng mục đích. Không tự chia khóa bằng cách cắt chuỗi tùy ý.

### 15.1. Không dùng trực tiếp mật khẩu làm khóa MAC

Mật khẩu do con người chọn thường có entropy thấp và dễ bị dò ngoại tuyến. Không nên lấy mật khẩu thô làm khóa HMAC. Nếu cần xác thực dựa trên mật khẩu, hãy dùng giao thức hoặc cơ chế dẫn xuất khóa được thiết kế cho trường hợp đó, có salt và tham số phù hợp.

Hàm băm mật mã nhanh như SHA-256 cũng không phù hợp để lưu mật khẩu đơn lẻ. Dùng password hashing/KDF chuyên dụng như Argon2id, scrypt, bcrypt hoặc PBKDF2 theo chính sách và khả năng của hệ thống.

## 16. HMAC và chữ ký số

HMAC và chữ ký số đều có thể xác thực tính toàn vẹn, nhưng mô hình khóa khác nhau.

| Đặc điểm | HMAC | Chữ ký số |
|---|---|---|
| Khóa | Bí mật dùng chung | Khóa riêng ký, khóa công khai xác minh |
| Ai tạo được? | Bất kỳ ai có khóa bí mật | Bên giữ khóa riêng |
| Ai xác minh được? | Bên có khóa bí mật | Bất kỳ ai có khóa công khai phù hợp |
| Xác thực nguồn gốc | Theo nhóm giữ khóa | Có thể gắn với danh tính qua chứng thư/hạ tầng tin cậy |
| Chống chối bỏ | Không | Có thể hỗ trợ trong mô hình pháp lý và quản lý khóa phù hợp |
| Chi phí | Thường nhanh, phù hợp xác thực nội bộ | Thường nặng hơn, hữu ích khi cần xác minh công khai |

HMAC phù hợp khi hai dịch vụ đã chia sẻ khóa và cần xác thực thông điệp hiệu quả. Chữ ký số phù hợp khi bên xác minh không nên biết khóa tạo chữ ký, chẳng hạn xác minh gói phần mềm do nhà phát hành ký.

Chữ ký số không tự động chứng minh một con người cụ thể đã thao tác. Cần bảo vệ khóa riêng, xác thực chứng thư và có quy trình kiểm toán phù hợp.

## 17. HMAC trong kênh truyền an toàn

Một kênh an toàn thường cần nhiều thuộc tính:

- Xác thực đối tác.
- Thỏa thuận khóa.
- Bí mật dữ liệu.
- Toàn vẹn và xác thực dữ liệu.
- Chống phát lại và ràng buộc thứ tự.
- Xử lý lỗi và thay khóa an toàn.

HMAC đơn lẻ chỉ giải quyết phần xác thực/toàn vẹn theo khóa. Nó không tự thiết lập khóa qua mạng công cộng, không mã hóa dữ liệu và không xác thực danh tính ban đầu.

Trong TLS hiện đại:

- Chứng thư và chữ ký số có thể xác thực máy chủ trong handshake.
- Cơ chế trao đổi khóa tạo bí mật dùng chung.
- HKDF dùng HMAC làm thành phần dẫn xuất các khóa phiên.
- TLS 1.3 bảo vệ record bằng các thuật toán AEAD như AES-GCM hoặc ChaCha20-Poly1305, thay vì dùng HMAC độc lập làm tag record.

Trong một số giao thức hoặc phiên bản cũ hơn, MAC/HMAC được dùng trực tiếp trong cấu trúc bảo vệ record. Cần theo đúng phiên bản giao thức và bộ mật mã được thương lượng; không tự ghép HMAC với mã hóa theo thứ tự tùy ý.

## 18. Hash trong lưu trữ và hệ thống phân tán

Hash được dùng rộng rãi ngoài xác thực thông điệp:

- **Content-addressed storage:** dùng digest làm định danh nội dung, giúp phát hiện blob trùng và kiểm tra nội dung.
- **Merkle tree:** tổ chức hash theo cây để kiểm tra một phần dữ liệu mà không cần tải toàn bộ tập dữ liệu.
- **Artifact verification:** kiểm tra gói cài đặt hoặc bản build so với digest trong manifest đáng tin cậy.
- **Deduplication:** nhận diện các khối dữ liệu giống nhau.
- **Consistent hashing:** phân bố khóa lên node theo hash trong một số hệ thống phân tán.

Không phải mọi ứng dụng hash đều cần cùng mức bảo mật. Ví dụ, hash dùng để chọn bucket có thể ưu tiên tốc độ và phân bố đều; hash dùng để xác minh artifact chống đối thủ cần tính chất mật mã và nguồn digest đáng tin cậy.

Trong Merkle tree, mỗi node cha thường được tính từ hash của các node con. Nếu một lá thay đổi, digest của các node trên đường đi đến root cũng thay đổi. Root hash chỉ có giá trị xác thực nếu bản thân root được bảo vệ hoặc được tin cậy.

## 19. Lỗi triển khai thường gặp

- **Dùng SHA-256(message) làm xác thực:** ai cũng có thể tính lại digest sau khi sửa thông điệp; dùng MAC hoặc chữ ký số khi có đối thủ.
- **Dùng H(key || message) làm MAC:** đây không phải cấu trúc MAC an toàn tổng quát; dùng HMAC chuẩn.
- **Dùng HMAC để mã hóa:** HMAC không che giấu nội dung; dùng AEAD khi cần bí mật và toàn vẹn.
- **So sánh tag bằng phép so sánh thông thường:** có thể tạo rò rỉ thời gian; dùng hàm constant-time phù hợp như compare_digest.
- **Bỏ qua trường quan trọng:** method, path, phiên bản hoặc định danh không được xác thực có thể bị thay đổi.
- **Không chống replay:** tag hợp lệ cũ vẫn có thể được gửi lại.
- **Dùng khóa yếu hoặc cố định trong mã nguồn:** đối thủ có thể đoán, trích xuất hoặc tái sử dụng khóa.
- **Dùng chung một khóa cho nhiều mục đích:** tăng phạm vi ảnh hưởng khi khóa bị lộ và có thể tạo tương tác ngoài dự kiến.
- **Cắt tag tùy ý:** làm giảm xác suất phát hiện giả mạo; chỉ truncation theo chuẩn giao thức và độ dài được phân tích.
- **Tự viết thuật toán:** dễ mắc lỗi padding, encoding, so sánh, quản lý khóa hoặc xử lý trường hợp biên.

## 20. Quy trình thiết kế và xác minh một MAC

Khi thiết kế một giao thức dùng HMAC, có thể đi theo quy trình:

1. Xác định chính xác thông điệp nào cần được xác thực.
2. Quy định byte encoding và canonicalization không nhập nhằng.
3. Chọn thuật toán chuẩn, ví dụ HMAC-SHA-256 theo yêu cầu giao thức.
4. Sinh và phân phối khóa qua kênh tin cậy.
5. Tách khóa theo client, service, phiên bản hoặc mục đích khi cần.
6. Tạo tag trên tất cả trường ảnh hưởng đến ý nghĩa và quyền hạn của request.
7. Xác minh tag bằng phép so sánh an toàn.
8. Kiểm tra timestamp, nonce hoặc sequence number để chống replay.
9. Từ chối request khi thiếu trường, sai encoding, tag sai hoặc freshness không hợp lệ.
10. Kiểm thử vector chuẩn, trường hợp byte rỗng, thông điệp dài, khóa dài/ngắn và thay đổi từng byte.
11. Giám sát và lập kế hoạch xoay vòng khóa.

Cần kiểm tra cả mặt vận hành: khóa được lưu ở đâu, ai có thể đọc, khi lộ khóa thu hồi thế nào, hai bên chuyển phiên bản giao thức ra sao và log có vô tình chứa bí mật hay không.

## 21. Ghi nhớ

- Hash mật mã tạo digest có độ dài cố định từ dữ liệu; các thuộc tính cốt lõi là kháng tiền ảnh, tiền ảnh thứ hai và va chạm.
- Hash đơn lẻ không xác thực nguồn gốc nếu digest không được lấy từ nguồn đáng tin cậy.
- Checksum phát hiện lỗi ngẫu nhiên; hash mật mã chống sửa đổi có chủ đích tốt hơn nhưng không thay MAC.
- MAC dùng khóa bí mật để xác thực tính toàn vẹn và nguồn gốc theo mô hình các bên giữ khóa.
- HMAC là cấu trúc MAC chuẩn dựa trên hàm băm, dùng inner hash và outer hash cùng ipad/opad.
- Không dùng H(key || message) thay cho HMAC.
- HMAC không mã hóa, không tự chống replay và không cung cấp non-repudiation.
- So sánh tag bằng hàm an toàn về thời gian và xác thực tất cả trường quan trọng.
- Khóa cần được sinh ngẫu nhiên, lưu an toàn, phân tách mục đích và xoay vòng.
- Khi cần bí mật cùng toàn vẹn, dùng AEAD; khi cần xác minh công khai, cân nhắc chữ ký số.
- Một kênh an toàn hoàn chỉnh cần kết hợp xác thực đối tác, thỏa thuận khóa, bảo vệ dữ liệu, chống replay và quản lý vòng đời khóa.

