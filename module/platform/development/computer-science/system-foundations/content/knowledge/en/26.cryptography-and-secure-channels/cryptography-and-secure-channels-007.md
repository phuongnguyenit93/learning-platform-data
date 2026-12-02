# Nguồn ngẫu nhiên mật mã và hậu quả của việc tái sử dụng nonce

## 1. Vì sao hệ thống mật mã cần ngẫu nhiên tốt?

Mật mã hiện đại dựa vào những giá trị mà kẻ tấn công không thể đoán trước hoặc kiểm soát. Khóa bí mật cần đủ khó đoán; nonce và IV phải đáp ứng yêu cầu riêng của từng chế độ mã hóa; token phiên, challenge xác thực và salt cũng cần được tạo theo mục đích cụ thể.

Một chương trình có thể chạy đúng về mặt cú pháp nhưng vẫn mất an toàn nếu tạo khóa từ timestamp, dùng bộ sinh số giả ngẫu nhiên thông thường hoặc tái sử dụng nonce dưới cùng một khóa. Những lỗi này thường không làm ứng dụng dừng ngay. Chúng có thể khiến dữ liệu bị lộ hoặc cho phép kẻ tấn công giả mạo thông điệp mà hệ thống vẫn chấp nhận.

Hai khái niệm cần phân biệt:

- **Nguồn ngẫu nhiên mật mã** cung cấp đầu vào khó dự đoán cho bộ sinh số ngẫu nhiên an toàn.
- **Nonce (number used once)** là giá trị được dùng trong một lần mã hóa hoặc một giao thức. Với nhiều chế độ AEAD, nonce không cần bí mật nhưng phải duy nhất dưới cùng một khóa.

Chủ đề thuộc chương Mật mã và kênh an toàn của Computer Science System Foundations. Nó kết nối entropy, CSPRNG, quản lý khóa, mã hóa có xác thực và thiết kế giao thức để giải thích vì sao chất lượng ngẫu nhiên và tính duy nhất của nonce là điều kiện an toàn ở cấp hệ thống.

## 2. Ngẫu nhiên thật, entropy và khả năng dự đoán

Một nguồn vật lý có thể tạo ra biến thiên khó dự đoán từ các hiện tượng như nhiễu điện tử, jitter thời gian, sự kiện phần cứng hoặc hoạt động của thiết bị. Hệ điều hành thu thập nhiều nguồn như vậy, đánh giá và trộn chúng vào trạng thái ngẫu nhiên nội bộ.

**Entropy** trong ngữ cảnh này mô tả mức độ bất định của một giá trị đối với người quan sát. Không thể kết luận một chuỗi có entropy cao chỉ vì nó trông lộn xộn hoặc có nhiều ký tự khác nhau. Nếu kẻ tấn công biết thuật toán và trạng thái khởi tạo, chuỗi có vẻ ngẫu nhiên vẫn có thể dự đoán được.

### 2.1. Entropy không giống độ dài

Một chuỗi 256 bit không tự động chứa 256 bit entropy. Ví dụ:

- Timestamp được biểu diễn bằng 256 bit vẫn chỉ có số khả năng nhỏ nếu thời điểm tạo nằm trong một khoảng hẹp.
- PID, số thứ tự request hoặc địa chỉ MAC có thể có độ dài lớn nhưng phần lớn giá trị có thể đoán được.
- Một giá trị lấy từ CSPRNG đã được khởi tạo tốt có thể khó dự đoán dù người dùng không quan sát thấy nguồn vật lý trực tiếp.

Độ dài biểu diễn, số lượng giá trị có thể có và entropy thực tế là các khái niệm khác nhau.

### 2.2. Nguồn entropy ở cấp hệ điều hành

Hệ điều hành có thể thu thập biến thiên từ nhiều nguồn phần cứng và sự kiện hệ thống, sau đó trộn chúng để tạo trạng thái nội bộ. Cách triển khai, nguồn đầu vào và chính sách khởi tạo khác nhau giữa hệ điều hành và phiên bản.

Ứng dụng thông thường không nên tự đo jitter, đọc cảm biến hoặc tự xây dựng entropy pool. Việc đánh giá entropy nguồn thô và bảo vệ trạng thái sinh số là trách nhiệm phức tạp của hệ điều hành hoặc thư viện mật mã đã được kiểm chứng.

### 2.3. Salt không phải nonce

Salt thường được dùng với password hashing hoặc password-based key derivation. Salt giúp cùng một mật khẩu tạo ra kết quả khác nhau giữa các bản ghi và làm giảm hiệu quả của bảng tra cứu dựng sẵn. Salt thường công khai, được lưu cùng hash và nên được tạo ngẫu nhiên với độ dài phù hợp.

Salt không phải khóa, không phải nonce của AES-GCM và không thay thế CSPRNG. Yêu cầu của salt phụ thuộc thuật toán dẫn xuất khóa; không áp dụng máy móc quy tắc nonce duy nhất của AEAD cho salt.

## 3. PRNG, CSPRNG và DRBG

### 3.1. PRNG thông thường

Pseudo-Random Number Generator (PRNG) tạo chuỗi số bằng thuật toán xác định từ trạng thái ban đầu (seed). Cùng thuật toán và cùng seed sẽ tạo cùng chuỗi.

PRNG thông thường hữu ích cho mô phỏng, trò chơi, kiểm thử và thuật toán cần khả năng tái lập. Nhưng nếu seed có thể đoán hoặc trạng thái bị lộ, kẻ tấn công có thể dự đoán các giá trị tiếp theo.

Các hàm như `rand()` trong C hoặc `Math.random()` trong JavaScript không được thiết kế để tạo khóa, token xác thực hoặc nonce cần bảo vệ trước đối thủ. Không dùng chúng cho mục đích mật mã.

### 3.2. CSPRNG

Cryptographically Secure Pseudo-Random Number Generator (CSPRNG) là bộ sinh giả ngẫu nhiên được thiết kế để chống dự đoán và chống khôi phục trạng thái trong các mô hình tấn công phù hợp.

Một CSPRNG tốt thường có các đặc tính:

- Khó dự đoán đầu ra tiếp theo dù kẻ tấn công biết các đầu ra trước đó.
- Khó khôi phục trạng thái nội bộ từ một lượng đầu ra quan sát được.
- Có cơ chế khởi tạo và bổ sung entropy.
- Có thể làm mới trạng thái sau các sự kiện như fork hoặc khôi phục snapshot theo thiết kế nền tảng.

CSPRNG vẫn là bộ sinh xác định sau khi được khởi tạo. Tính an toàn đến từ thuật toán, bí mật trạng thái, chất lượng seed và cách hệ điều hành quản lý vòng đời trạng thái.

### 3.3. DRBG

Deterministic Random Bit Generator (DRBG) là thuật ngữ thường dùng trong tiêu chuẩn mật mã cho bộ sinh bit xác định có trạng thái. DRBG được khởi tạo từ entropy và nonce/seed material theo đặc tả, sau đó sinh bit bằng thuật toán mật mã.

Một số họ DRBG tiêu chuẩn dùng hash hoặc block cipher. CSPRNG là cách gọi rộng về khả năng an toàn trước dự đoán; DRBG mô tả cấu trúc bộ sinh xác định theo các tiêu chuẩn cụ thể. Trong thực tế, ứng dụng nên dùng API của hệ điều hành hoặc thư viện mật mã tin cậy thay vì tự hiện thực DRBG.

### 3.4. Vì sao không tự viết bộ sinh số?

Tự viết PRNG/CSPRNG dễ mắc lỗi:

- Seed có ít entropy hoặc có thể đoán.
- Trạng thái nội bộ bị chia sẻ giữa tiến trình hoặc luồng không đúng cách.
- Trạng thái lặp lại sau fork, snapshot hoặc clone máy ảo.
- Không có cơ chế reseed phù hợp.
- Thuật toán không có phân tích mật mã độc lập.

Một bộ sinh chạy nhanh và tạo chuỗi có vẻ phân bố đều chưa đủ để trở thành CSPRNG.

## 4. Dùng API ngẫu nhiên an toàn của hệ điều hành

Ứng dụng nên gọi API CSPRNG đã được hệ điều hành cung cấp. Những API này che giấu chi tiết thu thập entropy và quản lý trạng thái.

### 4.1. Linux: getrandom và /dev/urandom

Trên Linux, `getrandom()` là API lấy byte từ random subsystem của kernel. Ứng dụng cần xử lý khả năng lời gọi bị gián đoạn hoặc trả về ít byte hơn yêu cầu.

Ví dụ C tối giản:

~~~c
#define _GNU_SOURCE
#include <errno.h>
#include <sys/random.h>
#include <sys/types.h>
#include <stddef.h>
#include <stdio.h>

int fill_random(void *buffer, size_t length) {
    unsigned char *p = buffer;
    size_t done = 0;

    while (done < length) {
        ssize_t n = getrandom(p + done, length - done, 0);
        if (n > 0) {
            done += (size_t)n;
            continue;
        }
        if (n < 0 && errno == EINTR) {
            continue;
        }
        return -1;
    }
    return 0;
}

int main(void) {
    unsigned char key_material[32];
    if (fill_random(key_material, sizeof key_material) != 0) {
        perror("getrandom");
        return 1;
    }
    /* Chuyển key_material trực tiếp cho thư viện mật mã phù hợp. */
    return 0;
}
~~~

Ví dụ minh họa cách lấy đủ byte và xử lý EINTR; chương trình thật cần dùng kiểu khóa đúng với thuật toán, xử lý lỗi theo chính sách và tránh ghi bí mật ra log.

`/dev/urandom` cũng là giao diện phổ biến trên Linux. Trên hệ thống hiện đại sau khi random subsystem được khởi tạo, nó là nguồn phù hợp cho phần lớn ứng dụng. Không nên tự thay thế bằng cách đọc trực tiếp các sự kiện thiết bị hoặc ghép timestamp.

### 4.2. Windows

Trên Windows, ứng dụng có thể dùng `BCryptGenRandom()` với cờ `BCRYPT_USE_SYSTEM_PREFERRED_RNG` để lấy dữ liệu từ bộ sinh ngẫu nhiên của hệ thống.

### 4.3. API ở ngôn ngữ và runtime

Một số API cấp cao:

| Môi trường | API phù hợp |
|---|---|
| Python | `secrets.token_bytes()` |
| Java | `SecureRandom` |
| Node.js | `crypto.randomBytes()` |
| Trình duyệt | `crypto.getRandomValues()` |
| C trên BSD/macOS | `arc4random_buf()` |
| Windows native | `BCryptGenRandom()` |

Tên API và bảo đảm cụ thể tùy phiên bản runtime. Hãy dùng API được tài liệu nền tảng khuyến nghị cho dữ liệu mật mã.

### 4.4. /dev/random và /dev/urandom

Tên gọi lịch sử có thể gây hiểu nhầm. Trên Linux hiện đại, cách hai thiết bị này xử lý khi pool chưa khởi tạo và khi đã khởi tạo khác với các hệ thống Unix khác; hành vi cũng thay đổi theo kernel. Với ứng dụng mới, ưu tiên API chính thức như `getrandom()` hoặc thư viện hệ điều hành thay vì tự chọn thiết bị dựa trên suy đoán về tên.

## 5. Nonce, IV và khóa: ba vai trò khác nhau

**Khóa (key)** là bí mật quyết định phép biến đổi mật mã. Khóa cần được sinh, lưu trữ, phân phối, luân chuyển và thu hồi an toàn.

**Nonce** là giá trị dùng một lần trong một phạm vi được thuật toán xác định. Nonce thường được gửi cùng ciphertext và không cần bí mật. Yêu cầu quan trọng là không tái sử dụng cùng nonce dưới cùng khóa nếu chế độ mã hóa yêu cầu duy nhất.

**Initialization Vector (IV)** là đầu vào khởi tạo cho một chế độ mã hóa. Một số tài liệu dùng IV và nonce gần như đồng nghĩa; một số chế độ có yêu cầu riêng về tính ngẫu nhiên hoặc khó dự đoán.

Không nên suy rộng rằng mọi IV đều có cùng quy tắc:

- AES-GCM yêu cầu nonce không lặp dưới cùng một khóa.
- AES-CTR cần counter block không lặp dưới cùng khóa để không lặp keystream.
- CBC yêu cầu IV khó dự đoán đối với một số cách dùng bảo mật, đồng thời phải kết hợp xác thực riêng.
- Các chế độ SIV được thiết kế để giảm rủi ro khi nonce bị lặp hoặc bị bỏ qua theo cách sử dụng được đặc tả, nhưng vẫn cần tuân thủ API.

### 5.1. Nonce không nhất thiết phải ngẫu nhiên

Nonce có thể được tạo từ bộ đếm duy nhất, sequence number hoặc cấu trúc kết hợp định danh nút và bộ đếm. Với yêu cầu duy nhất, một bộ đếm được quản lý đúng cách có thể dễ kiểm chứng hơn việc lấy số ngẫu nhiên rồi hy vọng không va chạm.

Nonce ngẫu nhiên từ CSPRNG cũng được dùng rộng rãi. Khi đó, thiết kế phải tính xác suất va chạm và giới hạn số lần mã hóa dưới một khóa.

### 5.2. Unique khác unpredictable

Hai thuộc tính cần tách biệt:

- **Unique**: không có hai lần mã hóa nào dùng cùng nonce dưới cùng khóa trong phạm vi cần bảo vệ.
- **Unpredictable**: đối thủ không thể đoán nonce trước khi nó được sử dụng.

AES-GCM và ChaCha20-Poly1305 yêu cầu nonce duy nhất theo khóa; nonce không nhất thiết phải bí mật hoặc khó đoán. CBC có yêu cầu IV khó dự đoán trong mô hình sử dụng thông thường. Luôn đọc yêu cầu của đúng thuật toán và chế độ.

## 6. Nonce trong các chế độ mã hóa phổ biến

| Chế độ | Đầu vào thường dùng | Yêu cầu cốt lõi cần nhớ |
|---|---|---|
| AES-GCM | Nonce thường 96 bit | Không tái sử dụng nonce dưới cùng khóa |
| ChaCha20-Poly1305 | Nonce 96 bit theo RFC 8439 | Không tái sử dụng nonce dưới cùng khóa |
| AES-CTR | Counter/nonce block | Không lặp counter block dưới cùng khóa |
| AES-CBC | IV có độ dài block | IV cần khó dự đoán; phải có xác thực riêng |
| AES-SIV | Nonce tùy chọn theo biến thể/API | Misuse-resistant theo đặc tả; không bỏ qua quy tắc API |
| AES-GCM-SIV | Nonce 96 bit | Misuse-resistant hơn GCM thường khi nonce lặp; vẫn theo giới hạn của RFC/API |
| XChaCha20-Poly1305 | Nonce 192 bit | Thiết kế nonce dài giúp dùng nonce ngẫu nhiên thuận tiện; vẫn tuân thủ giới hạn và API |

Độ dài nonce và cách tạo phụ thuộc biến thể cụ thể. Không lấy độ dài của một chế độ áp dụng cho chế độ khác.

## 7. Vì sao tái sử dụng nonce nguy hiểm?

Nhiều chế độ mã hóa tạo keystream hoặc trạng thái xác thực phụ thuộc vào khóa và nonce. Nếu nhiều lần mã hóa dùng lại cùng cặp khóa-nonce, một số giá trị nội bộ sẽ lặp lại. Điều này có thể làm lộ quan hệ giữa plaintext hoặc phá vỡ khả năng xác thực.

Tái sử dụng nonce thường không giống việc đoán được khóa trực tiếp. Kẻ tấn công có thể khai thác cấu trúc lặp để khôi phục thông tin hoặc tạo thông điệp giả dù khóa vẫn chưa bị lộ.

### 7.1. Quy tắc cốt lõi

Với một thuật toán yêu cầu nonce duy nhất:

~~~text
Không được có:
    Encrypt(key, nonce, plaintext_A)
    Encrypt(key, nonce, plaintext_B)

với cùng key và nonce trong hai lần mã hóa mới. Quy tắc này vẫn áp dụng nếu hai plaintext tình cờ giống nhau; chỉ retransmit nguyên ciphertext đã tạo trước đó mới giữ nguyên lần mã hóa cũ.
~~~

Nếu cần gửi lại một packet đã mã hóa, giao thức có thể truyền lại đúng ciphertext đã tạo trước đó. Không được lấy cùng nonce rồi mã hóa một plaintext mới.

## 8. Hậu quả với CTR và keystream reuse

AES-CTR tạo keystream bằng cách mã hóa các counter block dưới khóa, rồi XOR keystream với plaintext. Nếu hai thông điệp dùng cùng khóa và cùng nonce/counter sequence, chúng có thể dùng lại cùng keystream.

Gọi hai plaintext là P1, P2; ciphertext tương ứng là C1, C2; keystream chung là S:

\[
C_1 = P_1 \oplus S
\]
\[
C_2 = P_2 \oplus S
\]

XOR hai ciphertext:

\[
C_1 \oplus C_2 = P_1 \oplus P_2
\]

Keystream bị triệt tiêu. Kẻ tấn công thu được XOR của hai plaintext. Nếu biết một plaintext hoặc đoán được một phần, có thể suy ra phần tương ứng của plaintext còn lại.

### 8.1. Ví dụ trực giác

Giả sử một giao thức mã hóa hai thông điệp văn bản có cấu trúc quen thuộc bằng cùng keystream. Kẻ tấn công biết một thông điệp bắt đầu bằng header cố định hoặc đoán được một cụm từ. XOR của ciphertext giúp kiểm tra giả thuyết và suy ra byte của thông điệp kia.

Điều này được gọi là two-time pad khi keystream được dùng hai lần. CTR không phải one-time pad, nhưng việc tái sử dụng counter/nonce tạo ra cùng kiểu lộ XOR nghiêm trọng.

### 8.2. Xác thực không tự xuất hiện trong CTR

CTR chỉ mã hóa, không tự cung cấp integrity hoặc authenticity. Ứng dụng phải dùng một cơ chế xác thực được thiết kế đúng, chẳng hạn AEAD hoặc Encrypt-then-MAC với khóa và quy tắc riêng. Thêm MAC không sửa được việc lặp keystream đối với tính bí mật.

## 9. Hậu quả với AES-GCM

AES-GCM là chế độ AEAD: vừa mã hóa vừa tạo authentication tag để kiểm tra ciphertext và associated data. Với nonce 96 bit phổ biến, GCM tạo counter mode cho mã hóa và dùng GHASH để tính xác thực.

Tái sử dụng nonce với cùng khóa làm lặp lại trạng thái khởi tạo quan trọng:

- Keystream cho phần plaintext có thể lặp, khiến XOR hai ciphertext tiết lộ XOR hai plaintext như CTR.
- Các phương trình GHASH dùng cùng khóa hash và nonce tạo quan hệ có thể khai thác để suy ra thông tin xác thực.
- Kẻ tấn công có thể xây dựng tag giả cho thông điệp mới trong các điều kiện khai thác phù hợp.

Do đó, nonce reuse trong GCM phá hoại cả confidentiality lẫn authenticity. Đây là lỗi nghiêm trọng, ngay cả khi nonce chỉ bị lặp một vài lần.

### 9.1. Vì sao tag giả mạo có thể xảy ra?

Tag GCM kết hợp giá trị mã hóa từ khóa với kết quả GHASH trên ciphertext và associated data. Khi nonce lặp, thành phần mask của tag liên quan đến nonce cũng lặp. Các quan hệ giữa tag của nhiều thông điệp có thể làm lộ phương trình về khóa hash GHASH.

Khi có đủ dữ liệu và điều kiện phù hợp, kẻ tấn công có thể khai thác quan hệ này để tạo tag hợp lệ cho dữ liệu bị sửa đổi. Chi tiết khai thác phụ thuộc độ dài thông điệp, tag, dữ liệu quan sát và cấu hình; không nên xem nonce reuse là một lỗi chỉ làm lộ một phần plaintext.

### 9.2. Không được tiếp tục dùng khóa sau khi phát hiện nonce reuse

Nếu phát hiện một cặp khóa-nonce đã được dùng trong nhiều lần mã hóa:

1. Dừng mã hóa mới bằng khóa đó trong phạm vi bị ảnh hưởng.
2. Đánh giá dữ liệu và thông điệp có thể đã bị lộ hoặc giả mạo.
3. Xoay khóa theo quy trình quản lý khóa.
4. Kiểm tra nguyên nhân làm bộ đếm hoặc trạng thái nonce bị lặp.
5. Sửa cơ chế cấp nonce và bổ sung giám sát để tránh tái diễn.

Xoay khóa không thể thu hồi ciphertext đã bị lộ trước đó, nhưng ngăn tiếp tục sử dụng trạng thái không an toàn.

## 10. Hậu quả với ChaCha20-Poly1305

ChaCha20-Poly1305 là một AEAD phổ biến. ChaCha20 tạo keystream để mã hóa; Poly1305 tạo authentication tag. Trong biến thể được mô tả ở RFC 8439, nonce có độ dài 96 bit và phải duy nhất dưới cùng một khóa.

Nếu nonce bị lặp dưới cùng khóa:

- ChaCha20 tạo lại keystream tương ứng.
- XOR hai ciphertext có thể tiết lộ XOR hai plaintext.
- Poly1305 one-time key được tạo từ ChaCha20 cũng bị lặp.
- Tái sử dụng one-time key phá vỡ giả định xác thực của Poly1305 và có thể cho phép giả mạo tag.

Vì vậy, nonce reuse ảnh hưởng cả bí mật và tính xác thực, tương tự bài học quan trọng của GCM. Không nên cho rằng đổi từ AES-GCM sang ChaCha20-Poly1305 sẽ loại bỏ lỗi quản lý nonce.

### 10.1. Nonce dài hơn không sửa được trạng thái lặp

XChaCha20-Poly1305 dùng nonce 192 bit, thuận tiện cho việc tạo nonce ngẫu nhiên từ CSPRNG với xác suất va chạm rất thấp trong phạm vi sử dụng phù hợp. Tuy vậy, một chương trình cố định nonce hoặc khôi phục lại cùng trạng thái ngẫu nhiên vẫn có thể lặp giá trị. Độ dài lớn giảm xác suất va chạm ngẫu nhiên; nó không thay thế quy tắc sử dụng đúng.

## 11. Nonce ngẫu nhiên và xác suất va chạm

Nếu tạo nonce ngẫu nhiên độc lập, đồng đều từ không gian có \(n\) bit, xác suất có ít nhất một cặp trùng sau \(q\) lần tạo gần đúng theo birthday bound:

\[
P(\text{collision}) \approx \frac{q(q-1)}{2^{n+1}}
\]

Công thức là xấp xỉ khi xác suất còn nhỏ. Với nonce 96 bit:

| Số lần tạo nonce dưới cùng khóa | Xác suất va chạm xấp xỉ |
|---:|---:|
| \(2^{16}\) | \(2^{-65}\) |
| \(2^{24}\) | \(2^{-49}\) |
| \(2^{32}\) | \(2^{-33}\) |

Xác suất tăng theo bình phương số lần tạo. Khi số lượng thông điệp tăng gấp đôi, xác suất va chạm xấp xỉ tăng gấp bốn lần.

### 11.1. Xác suất nhỏ không phải bảo đảm duy nhất

Nonce ngẫu nhiên từ CSPRNG cung cấp tính duy nhất theo xác suất, không phải bảo đảm tuyệt đối. Với một hệ thống có số lượng thông điệp lớn hoặc nhiều máy cùng dùng một khóa, cần:

- Tính số lần mã hóa tối đa theo từng khóa.
- Tuân thủ giới hạn của chuẩn, giao thức và thư viện đang dùng.
- Tính xác suất va chạm trên tổng tất cả máy, tiến trình và vùng triển khai dùng chung khóa.
- Xem xét nonce dạng counter hoặc cấu trúc có thể chứng minh duy nhất.

Không tự chọn giới hạn số lần mã hóa chỉ từ công thức birthday bound. Một chế độ như GCM còn có các giới hạn an toàn liên quan đến tổng dữ liệu, số block và xác suất giả mạo tag.

### 11.2. Cùng khóa nghĩa là cùng phạm vi duy nhất

Nếu nhiều máy hoặc dịch vụ cùng dùng một khóa, việc mỗi máy tự tạo nonce duy nhất cục bộ chưa đủ. Hai máy có thể vô tình sinh cùng nonce. Quy tắc duy nhất phải được áp dụng trên toàn bộ phạm vi chia sẻ khóa.

Một cách thiết kế là cấp khóa riêng cho từng node hoặc từng phiên, có domain separation rõ ràng. Khi mỗi node có khóa độc lập, bộ đếm nonce có thể bắt đầu lại cho khóa mới theo quy tắc của thuật toán.

## 12. Thiết kế nonce bằng counter

Với giao thức có khả năng duy trì trạng thái, counter tăng đơn điệu là một cách tạo nonce có thể kiểm chứng:

~~~text
nonce = fixed_prefix || counter

Mỗi lần mã hóa dưới cùng khóa:
    lấy counter kế tiếp một cách atomic
    bảo đảm giá trị đã được dành riêng bền vững
    mã hóa bằng nonce mới
~~~

Ví dụ cấu trúc 96 bit:

~~~text
32 bit định danh node || 64 bit counter
~~~

Ví dụ chỉ hợp lệ khi:

- Node ID duy nhất trên toàn bộ các node chia sẻ cùng khóa.
- Counter không lặp, không tràn và không bị rollback khi khởi động lại.
- Cấp phát counter an toàn khi nhiều thread mã hóa đồng thời.
- Khóa mới được quản lý như một phạm vi nonce mới; không tái sử dụng cùng khóa với counter đã quay về giá trị cũ.

Không bắt buộc mọi ứng dụng dùng cấu trúc 32/64 bit này. Độ dài từng phần phải phù hợp số node, tốc độ thông điệp, vòng đời khóa và định dạng nonce của thuật toán.

### 12.1. Counter phải bền vững qua restart

Nếu tiến trình lưu counter trong RAM rồi bị crash, sau khi khởi động lại nó có thể bắt đầu lại từ 0 và lặp nonce. Để tránh:

1. Lưu high-water mark hoặc cấp phát một dải counter vào storage bền vững.
2. Đảm bảo cập nhật được commit trước khi dùng giá trị đã cấp phát để mã hóa và phát ciphertext.
3. Khi restart, bỏ qua mọi giá trị chưa chắc chắn và tiếp tục từ vùng đã được dành riêng an toàn.
4. Không khôi phục snapshot cũ cùng khóa và counter cũ nếu có khả năng nonce đã được dùng sau snapshot.

Một cách thực tế là cấp phát theo block: dịch vụ xin trước một dải counter và ghi nhận ranh giới trên storage bền vững. Nếu crash, phần counter chưa dùng có thể bị bỏ qua; bỏ qua nonce không gây hại, còn tái sử dụng mới là lỗi.

### 12.2. Atomicity khi có nhiều thread

Hai thread không được đọc cùng một giá trị counter rồi cùng dùng nó. Cần thao tác tăng nguyên tử hoặc dịch vụ cấp phát tập trung. Tuy nhiên, atomic increment trong RAM chỉ bảo đảm không trùng giữa các thread đang sống; nó không giải quyết crash, restart hoặc rollback.

## 13. Nonce trong hệ phân tán

Khi nhiều instance cùng mã hóa dưới một khóa, nonce phải duy nhất trên toàn bộ hệ thống. Một bộ đếm cục bộ trên từng instance sẽ trùng nếu tất cả bắt đầu từ cùng giá trị.

Một số chiến lược:

### 13.1. Node prefix kết hợp counter

Mỗi node được cấp một định danh không trùng; nonce gồm node prefix và counter cục bộ. Cần bảo đảm node ID không bị cấp trùng, kể cả khi autoscaling, restore hoặc tái tạo instance.

### 13.2. Cấp phát dải counter tập trung

Một dịch vụ điều phối cấp các dải không chồng lấn cho từng instance. Instance ghi nhận dải được cấp trước khi sử dụng. Khi instance khởi động lại, nó xin dải mới hoặc tiếp tục từ trạng thái bền vững đã được xác minh.

### 13.3. Khóa riêng theo node hoặc phiên

Mỗi node hoặc phiên có khóa con riêng được dẫn xuất từ khóa gốc bằng KDF có domain separation và context định danh. Khi khóa con độc lập, nonce có thể duy nhất trong phạm vi khóa con thay vì phải điều phối một counter toàn cục.

Thiết kế này cần quản lý vòng đời khóa, context dẫn xuất và việc không tái sử dụng cùng khóa con. Không đưa trực tiếp định danh công khai vào một phép XOR tự chế để tạo khóa.

### 13.4. Random nonce trên nhiều node

Nếu tất cả node dùng cùng khóa và cùng không gian nonce ngẫu nhiên, xác suất va chạm phải tính trên tổng số nonce của tất cả node. Nếu mỗi node dùng khóa độc lập, phạm vi tính collision được tách theo từng khóa.

## 14. Các tình huống dễ làm nonce bị lặp

### 14.1. Fork tiến trình

Sau `fork()`, tiến trình con nhận bản sao bộ nhớ của tiến trình cha. Nếu ứng dụng dùng một DRBG ở user space và trạng thái bị sao chép nguyên vẹn, cha và con có thể sinh cùng chuỗi đầu ra.

Thư viện mật mã tốt thường có cơ chế xử lý fork hoặc yêu cầu khởi tạo lại trạng thái. Ứng dụng không nên tự sao chép trạng thái PRNG để dùng cho nhiều tiến trình. Ưu tiên API CSPRNG của hệ điều hành hoặc thư viện đã xử lý fork đúng cách.

### 14.2. Snapshot và clone máy ảo

Snapshot có thể lưu cả trạng thái bộ nhớ và trạng thái runtime. Nếu clone nhiều máy từ cùng snapshot, các instance có thể bắt đầu với trạng thái sinh số hoặc counter giống nhau.

Hệ thống triển khai VM cần bảo đảm nguồn ngẫu nhiên được làm mới sau restore/clone và nonce prefix hoặc khóa không bị sao chép theo cách gây trùng. Việc chỉ dùng timestamp khởi động hoặc MAC address làm prefix không phải giải pháp tổng quát.

### 14.3. Rollback cơ sở dữ liệu

Một giao dịch rollback hoặc restore bản sao lưu có thể đưa counter về giá trị cũ trong khi ciphertext đã phát ra trước đó vẫn tồn tại ở nơi khác. Khi đó, cùng khóa có thể dùng lại nonce.

Counter cần được quản lý bằng trạng thái có tính đơn điệu hoặc cấp phát dải mà rollback ứng dụng không thể làm lùi. Có thể dùng key epoch mới sau restore nếu không thể chứng minh trạng thái nonce cũ được bảo toàn.

### 14.4. Counter tràn

Khi counter đạt giá trị tối đa, không được quay vòng về 0 dưới cùng khóa. Phải dừng mã hóa bằng khóa hiện tại và chuyển sang khóa mới theo quy trình an toàn.

### 14.5. Retry và gửi lại

Nếu request bị timeout, ứng dụng có thể thử lại. Không được tái mã hóa plaintext mới với nonce cũ. Nếu cần retransmit đúng thông điệp đã tạo, lưu và gửi lại nguyên ciphertext cùng nonce tương ứng; nếu tạo một lần mã hóa mới, cấp nonce mới.

## 15. Ví dụ dùng AEAD an toàn

Một API AEAD thường nhận khóa, nonce, plaintext và associated data (AAD), sau đó trả ciphertext kèm authentication tag. Nonce thường được lưu hoặc truyền cùng ciphertext để phía nhận có thể giải mã.

Ví dụ Python với thư viện cryptography:

~~~python
import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

# Khóa cần được tạo và quản lý bằng cơ chế an toàn.
key = AESGCM.generate_key(bit_length=256)
aead = AESGCM(key)

# Nonce 96 bit lấy từ nguồn ngẫu nhiên của hệ điều hành.
nonce = os.urandom(12)
plaintext = b"secret record"
associated_data = b"record-type:v1"

ciphertext_and_tag = aead.encrypt(
    nonce,
    plaintext,
    associated_data,
)

# Lưu nonce cùng ciphertext; nonce không cần giữ bí mật.
stored_record = nonce + ciphertext_and_tag
~~~

Ví dụ minh họa cách gọi API, không phải bộ quản lý khóa hoặc quota hoàn chỉnh cho hệ thống production. Khi dùng nonce ngẫu nhiên 96 bit, ứng dụng vẫn phải giới hạn số lần mã hóa theo từng khóa và tính xác suất va chạm trên mọi instance dùng chung khóa.

Phía giải mã tách nonce khỏi record và gọi API xác thực:

~~~python
nonce = stored_record[:12]
ciphertext_and_tag = stored_record[12:]

plaintext = aead.decrypt(
    nonce,
    ciphertext_and_tag,
    associated_data,
)
~~~

Nếu ciphertext, tag, nonce hoặc AAD không khớp, API phải báo lỗi xác thực. Ứng dụng không được sử dụng plaintext một phần hoặc bỏ qua lỗi tag.

### 15.1. Lưu nonce cạnh ciphertext

Nonce không phải bí mật nên có thể lưu cạnh ciphertext. Record có thể có cấu trúc:

~~~text
version || key_id || nonce || ciphertext || tag
~~~

`key_id` giúp chọn đúng khóa trong kho khóa. `version` giúp diễn giải định dạng. Metadata quan trọng như version, key ID hoặc loại record có thể được đưa vào AAD để phát hiện sửa đổi. Không nên tin metadata trước khi xác thực nếu nó ảnh hưởng đến cách diễn giải dữ liệu.

## 16. Nonce không tự chống replay

Tính duy nhất của nonce phía gửi và chống phát lại (replay protection) là hai yêu cầu khác nhau.

- Nonce uniqueness ngăn một khóa mã hóa nhiều plaintext khác nhau bằng cùng nonce.
- Replay protection ngăn kẻ tấn công gửi lại một ciphertext hợp lệ đã được ghi nhận trước đó để lặp lại tác động.

Một ciphertext AEAD cũ vẫn có thể xác thực thành công nếu được gửi lại nguyên vẹn. Receiver cần thêm trạng thái giao thức, chẳng hạn sequence number, counter nhận, cửa sổ replay hoặc cache các message ID đã xử lý.

### 16.1. Sequence number và replay window

Trong giao thức truyền thông, sender có thể gắn sequence number vào AAD hoặc plaintext đã được bảo vệ. Receiver xác thực message trước khi cập nhật trạng thái replay, rồi từ chối sequence number đã xử lý hoặc nằm ngoài cửa sổ cho phép.

Không cập nhật bộ đếm nhận chỉ dựa trên header chưa xác thực; nếu không, kẻ tấn công có thể gửi số thứ tự giả để làm receiver bỏ qua message hợp lệ.

### 16.2. Không dùng nonce làm bí mật xác thực

Nonce thường công khai. Một nonce duy nhất không chứng minh ai đã gửi message và không thay thế tag AEAD, MAC, chữ ký số hoặc xác thực peer.

## 17. Quản lý khóa và vòng đời nonce

Nonce luôn gắn với một khóa cụ thể. Khi khóa thay đổi, phạm vi duy nhất của nonce được tính lại theo khóa mới; tuy nhiên, không được để key rotation tạo ra sự mơ hồ giữa các thế hệ khóa.

Một record nên có định danh khóa hoặc key epoch để phía nhận chọn đúng khóa. Hệ thống cần xác định:

- Khóa nào đang được dùng để mã hóa mới.
- Khóa cũ còn được giữ để giải mã dữ liệu lịch sử trong bao lâu.
- Nonce counter nào thuộc về từng key epoch.
- Khi nào dừng mã hóa bằng khóa sắp hết quota.
- Cách thu hồi hoặc vô hiệu hóa khóa bị nghi lộ.

### 17.1. Không reset counter khi vẫn dùng lại khóa

Nếu khóa cũ được khôi phục từ backup nhưng counter đã reset, hệ thống có thể tái sử dụng nonce. Vì vậy, counter và key epoch cần được sao lưu/khôi phục nhất quán hoặc dùng khóa mới sau một lần restore không thể chứng minh trạng thái nonce.

### 17.2. Tách khóa theo hướng và mục đích

Giao thức hai chiều nên dùng khóa dẫn xuất riêng cho chiều gửi và chiều nhận, hoặc context riêng cho mỗi hướng. Cách này giảm nguy cơ hai phía dùng cùng cặp khóa-nonce khi cả hai đều bắt đầu sequence number từ cùng giá trị.

Khi dẫn xuất khóa con, dùng KDF được chuẩn hóa với label/context riêng. Không tự chế phép nối, XOR hoặc hash tùy tiện để tạo khóa con.

### 17.3. TLS 1.3 làm gì?

TLS 1.3 dẫn xuất traffic key và IV riêng cho từng chiều truyền. Với các bộ mã hóa AEAD, nonce của record được hình thành bằng cách XOR IV tĩnh với sequence number được đệm về độ dài IV theo quy tắc của giao thức.

Sequence number tăng theo từng record trong phạm vi traffic key. Khi đổi traffic secret/key, trạng thái sequence number được quản lý theo epoch mới. Thiết kế này minh họa cách giao thức dùng nonce có cấu trúc thay vì chọn nonce ngẫu nhiên độc lập cho mỗi record.

Ứng dụng dùng TLS không tự quản lý nonce của TLS record; thư viện TLS chịu trách nhiệm. Nhưng nếu ứng dụng mã hóa payload riêng bên trong TLS, ứng dụng vẫn phải quản lý nonce của lớp mã hóa riêng đó.

## 18. Chế độ misuse-resistant và giới hạn của chúng

Một số chế độ AEAD được thiết kế để giảm hậu quả khi nonce bị lặp hoặc bị sử dụng sai:

- **AES-SIV** theo RFC 5297.
- **AES-GCM-SIV** theo RFC 8452.

Các chế độ này được gọi là nonce-misuse-resistant trong mô hình và giới hạn của đặc tả. Chúng có thể giảm thiệt hại so với GCM thông thường khi nonce bị lặp.

Tuy nhiên:

- Misuse-resistant không có nghĩa nonce có thể bỏ qua trong mọi API.
- Lặp nonce có thể làm lộ việc hai lần mã hóa dùng cùng plaintext và AAD trong các chế độ xác định hoặc có tính chất tương tự.
- Hiệu năng, độ dài nonce, giới hạn thông điệp và hỗ trợ thư viện khác nhau.
- Chúng không thay thế quản lý khóa, xác thực peer hoặc replay protection.

Nếu hệ thống có nguy cơ rollback trạng thái nonce, hãy cân nhắc chế độ misuse-resistant đã được thư viện tin cậy hỗ trợ như một lớp giảm thiểu, đồng thời vẫn sửa nguyên nhân tạo ra nonce lặp.

## 19. Kiểm thử và giám sát việc cấp nonce

Kiểm thử không thể chứng minh tuyệt đối rằng nonce sẽ không bao giờ trùng trong mọi lần chạy, nhưng có thể phát hiện nhiều lỗi triển khai.

### 19.1. Kiểm thử theo tình huống

- Sinh nhiều nonce đồng thời từ nhiều thread và kiểm tra trùng trong tập mẫu.
- Khởi động lại tiến trình rồi xác minh counter không lùi.
- Thử hai instance cùng khóa để xác minh prefix/counter không chồng lấn.
- Kiểm tra fork và clone VM có làm lặp trạng thái không.
- Mô phỏng rollback database hoặc restore backup.
- Kiểm tra counter gần tràn và bảo đảm hệ thống dừng hoặc đổi khóa trước khi quay vòng.
- Kiểm tra retry không mã hóa plaintext mới bằng nonce đã dùng.
- Xác minh record giải mã từ chối tag sai và AAD sai.

### 19.2. Ghi log mà không làm lộ bí mật

Có thể ghi nhận:

- Key ID hoặc key epoch.
- Node ID đã được cấp.
- Counter range hoặc high-water mark.
- Số lần mã hóa theo khóa.
- Sự kiện cấp phát dải nonce thất bại hoặc counter sắp hết.

Không ghi khóa bí mật, seed CSPRNG hoặc trạng thái nội bộ của DRBG. Log nonce công khai có thể hữu ích cho điều tra, nhưng cần cân nhắc dữ liệu nhạy cảm và chính sách log của hệ thống.

### 19.3. Phát hiện nonce reuse

Nếu hệ thống dùng counter, có thể kiểm tra tính đơn điệu và phát hiện dải cấp phát bị chồng lấn. Nếu dùng nonce ngẫu nhiên, có thể ghi nhận hoặc kiểm tra collision trong phạm vi quan sát được, nhưng không nên lưu toàn bộ nonce vô hạn trong một bảng không giới hạn.

Một chỉ báo nonce trùng là sự kiện bảo mật nghiêm trọng. Không chỉ cảnh báo rồi tiếp tục mã hóa; cần khóa phạm vi bị ảnh hưởng và kích hoạt quy trình ứng phó.

## 20. Quy trình ứng phó khi phát hiện nonce reuse

Khi phát hiện cùng một cặp khóa-nonce đã được dùng cho nhiều plaintext khác nhau:

1. **Ngăn phát sinh thêm**: tạm dừng mã hóa mới bằng khóa và phạm vi nonce bị ảnh hưởng.
2. **Khoanh vùng**: xác định key ID, thời gian, instance, số lượng record và dữ liệu đã phát ra.
3. **Bảo toàn bằng chứng**: lưu log cấp phát, ciphertext và metadata cần điều tra; không ghi thêm bí mật vào log.
4. **Đánh giá ảnh hưởng**: với GCM hoặc ChaCha20-Poly1305, xem xét cả nguy cơ lộ plaintext và giả mạo tag; với CTR, xem xét lộ XOR plaintext và khả năng suy ra dữ liệu.
5. **Xoay khóa**: tạo khóa mới bằng cơ chế an toàn, cập nhật key epoch và ngừng dùng khóa cũ cho mã hóa mới.
6. **Khôi phục tính duy nhất**: sửa counter, prefix, trạng thái bền vững hoặc quy trình clone/restore.
7. **Kiểm tra dữ liệu**: xác định có cần tái mã hóa, thu hồi record hoặc thông báo cho bên nhận hay không.
8. **Xác minh**: chạy kiểm thử restart, concurrency và nhiều node trước khi bật lại luồng mã hóa.

Không có cách “đổi nonce” để làm ciphertext đã phát ra trước đó trở nên bí mật trở lại. Nếu dữ liệu đã bị lộ qua keystream reuse, xoay khóa chỉ bảo vệ các lần mã hóa tương lai.

## 21. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng PRNG thông thường cho khóa | Giá trị có thể dự đoán | Dùng API CSPRNG hoặc key generation của thư viện |
| Dùng timestamp/PID làm seed | Không gian đoán nhỏ và trạng thái dễ suy ra | Không tự tạo seed; dùng nguồn hệ điều hành |
| Dùng nonce cố định với AES-GCM | Lặp keystream và phá xác thực | Cấp nonce duy nhất dưới mỗi khóa |
| Dùng counter chỉ lưu trong RAM | Restart có thể lặp nonce | Lưu high-water mark hoặc cấp dải bền vững |
| Mỗi node tự đếm từ 0 nhưng dùng chung khóa | Hai node có thể dùng cùng nonce | Node prefix duy nhất, cấp dải tập trung hoặc khóa riêng |
| Khôi phục snapshot cùng khóa và counter cũ | Có thể tái sử dụng nonce đã phát | Làm mới khóa/epoch hoặc bảo đảm trạng thái đơn điệu |
| Tái mã hóa plaintext mới khi retry bằng nonce cũ | Tái sử dụng cặp khóa-nonce | Dùng nonce mới hoặc gửi lại ciphertext cũ nguyên vẹn |
| Nghĩ nonce là bí mật | Thiết kế giao thức sai và không thêm được xác thực | Xem nonce là metadata công khai; dùng tag/MAC để xác thực |
| Nghĩ AEAD tự chống replay | Message hợp lệ cũ có thể bị phát lại | Dùng sequence number và replay window |
| Nghĩ nonce dài tự bảo đảm uniqueness | Trạng thái bị reset vẫn có thể lặp | Quản lý trạng thái và giới hạn theo khóa |

## 22. Quy trình thiết kế an toàn

Khi thêm mã hóa vào một ứng dụng hoặc giao thức, hãy trả lời:

1. Thuật toán và chế độ AEAD cụ thể là gì?
2. Nonce dài bao nhiêu và yêu cầu là unique hay unpredictable?
3. Nonce được tạo bằng CSPRNG hay counter?
4. Phạm vi khóa gồm một process, một node hay toàn bộ cluster?
5. Trạng thái nonce có bền vững qua restart, fork, snapshot và restore không?
6. Nhiều thread có thể lấy nonce đồng thời không?
7. Counter có thể tràn hoặc bị rollback không?
8. Số lần mã hóa và tổng dữ liệu mỗi khóa có nằm trong giới hạn tiêu chuẩn không?
9. Retry gửi lại ciphertext cũ hay tạo lần mã hóa mới?
10. Receiver có replay protection riêng không?
11. Key ID và key epoch được lưu cùng record thế nào?
12. Có cơ chế phát hiện và ứng phó nonce reuse không?

Nếu không thể chứng minh cách cấp nonce là duy nhất trong phạm vi khóa, hãy thay đổi thiết kế trước khi đưa hệ thống vào production. Với hệ thống có thể rollback trạng thái hoặc chạy nhiều node, đây là yêu cầu kiến trúc chứ không chỉ là chi tiết của một hàm mã hóa.

## 23. Tự kiểm tra

1. Vì sao chuỗi dài 256 bit không nhất thiết có 256 bit entropy?
2. PRNG thông thường khác CSPRNG như thế nào?
3. DRBG được khởi tạo và sinh bit theo mô hình nào?
4. Vì sao nên dùng API ngẫu nhiên của hệ điều hành?
5. Nonce và IV có luôn cùng một yêu cầu không?
6. Unique khác unpredictable ở điểm nào?
7. Vì sao tái sử dụng nonce trong CTR làm lộ XOR hai plaintext?
8. Vì sao nonce reuse trong AES-GCM ảnh hưởng cả bí mật và xác thực?
9. ChaCha20-Poly1305 bị ảnh hưởng như thế nào khi nonce lặp?
10. Xác suất collision của nonce ngẫu nhiên tăng ra sao theo số lần tạo?
11. Vì sao counter cần được lưu bền vững trước khi phát ciphertext?
12. Vì sao nhiều node dùng chung khóa cần phối hợp nonce?
13. Fork và VM snapshot có thể làm lặp trạng thái sinh số ra sao?
14. Nonce uniqueness khác replay protection như thế nào?
15. TLS 1.3 tạo nonce record theo nguyên tắc nào?
16. Chế độ misuse-resistant giảm rủi ro nào và không giải quyết vấn đề nào?
17. Cần làm gì khi phát hiện nonce reuse dưới khóa đang hoạt động?

**Gợi ý trả lời:** Độ dài biểu diễn không phải entropy; PRNG thông thường có thể dự đoán từ seed còn CSPRNG chống dự đoán theo mô hình thiết kế; DRBG sinh bit xác định từ trạng thái được khởi tạo bằng entropy; API hệ điều hành quản lý pool và trạng thái phức tạp; IV và nonce phụ thuộc chế độ; unique là không lặp còn unpredictable là khó đoán; CTR lặp keystream làm XOR ciphertext bằng XOR plaintext; GCM lặp keystream và tạo quan hệ GHASH có thể phá tag; ChaCha20 lặp keystream và Poly1305 one-time key; birthday bound tăng xấp xỉ theo bình phương q; counter phải bền vững để restart không lùi; cluster cần phạm vi duy nhất toàn cục hoặc khóa tách biệt; fork/snapshot sao chép trạng thái; replay protection từ chối message hợp lệ đã nhận trước đó; TLS 1.3 kết hợp static IV với sequence number theo traffic key; misuse-resistant giảm hậu quả nonce lặp nhưng không thay thế quản lý khóa và replay protection; dừng mã hóa bằng khóa bị ảnh hưởng, điều tra, xoay khóa và sửa cấp phát nonce.

## 24. Kết luận

Nguồn ngẫu nhiên mật mã cung cấp đầu vào khó dự đoán cho khóa, token và các giá trị giao thức; ứng dụng nên dùng CSPRNG của hệ điều hành hoặc thư viện tin cậy thay vì PRNG thông thường hay seed tự chế. Nonce không nhất thiết bí mật hoặc ngẫu nhiên, nhưng với AES-GCM, ChaCha20-Poly1305 và CTR, nó phải không lặp dưới cùng khóa. Tái sử dụng nonce có thể làm lộ XOR plaintext và phá xác thực, đặc biệt nghiêm trọng với AEAD. Hệ thống nhiều thread, nhiều node, fork, snapshot và rollback cần quản lý nonce như trạng thái bền vững thuộc về một key epoch. Thiết kế tốt kết hợp API ngẫu nhiên an toàn, counter hoặc chiến lược nonce có thể kiểm chứng, giới hạn sử dụng khóa, replay protection và quy trình ứng phó khi phát hiện trùng nonce.
