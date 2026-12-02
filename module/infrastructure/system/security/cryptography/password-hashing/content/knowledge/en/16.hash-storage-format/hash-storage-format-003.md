# Parameter encoding trong định dạng lưu password hash

## 1. Parameter encoding là gì và giải quyết vấn đề nào?

**Parameter encoding** là cách **biểu diễn, đặt tên, đóng gói và lưu các tham số** đã được sử dụng để tạo một bản password hash. Ngoài kết quả hash, hệ thống còn cần biết **thuật toán/biến thể, phiên bản, salt, chi phí tính toán** và đôi khi cả quy tắc mã hóa đầu vào để xác minh mật khẩu ở những lần đăng nhập tiếp theo.

Trong chương **Định dạng lưu trữ** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu tổng thể là lưu và xác minh mật khẩu an toàn trước nguy cơ **dò đoán ngoại tuyến**, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Parameter encoding là “lớp hợp đồng dữ liệu” giúp tất cả những cơ chế này hoạt động lâu dài, kể cả khi ứng dụng đổi thuật toán hoặc tăng cost.

Hãy tưởng tượng tài khoản được tạo năm trước với Argon2id ở cấu hình `m=32768,t=3,p=1`, còn ứng dụng hiện tạo hash mới với `m=65536,t=3,p=1`. Nếu cơ sở dữ liệu chỉ giữ 32 byte kết quả nhưng **không giữ salt và bộ tham số cũ**, server không biết phải tính lại thế nào để kiểm tra mật khẩu của tài khoản đó.

Ngược lại, nếu bản ghi tự mô tả các tham số, server có thể:

1. Đọc và xác minh **đúng cấu hình đã dùng khi hash được tạo**.
2. Nhận diện bản ghi cũ cần nâng cấp, không phải ép mọi tài khoản dùng cấu hình mới ngay lập tức.
3. Chuyển đổi từ bcrypt/PBKDF2/scrypt sang Argon2id **sau khi xác minh mật khẩu gốc hợp lệ**.
4. Tránh dùng sai đơn vị, sai biến thể hoặc thư viện không tương thích.
5. Hạn chế nguy cơ DoS từ chuỗi metadata sai, hỏng hoặc bị giả mạo.

> **Cốt lõi:** Parameter encoding **không phải mã hóa để giữ bí mật tham số**. Các tham số thường có thể đọc công khai từ password hash. Nó là cách lưu metadata **chính xác, có phiên bản và có thể diễn giải lại** trong quá trình xác minh.

### Kết quả học tập

Sau bài học, bạn có thể đọc cấu trúc PHC Argon2id, chuỗi bcrypt, mô tả những trường cần lưu cho PBKDF2/scrypt, nhận biết biểu diễn byte bằng Base64, phân biệt metadata thuật toán với dữ liệu bí mật và xây một luồng verify/rehash an toàn khi format thay đổi.

## 2. Những dữ liệu cần được biểu diễn trong một verifier

Một *password verifier* là dữ liệu lưu trên server để kiểm tra mật khẩu do người dùng cung cấp. Với KDF hiện đại, nó cần một số trường sau:

| Trường | Ví dụ minh họa | Vì sao cần lưu? | Có cần bí mật? |
| --- | --- | --- | --- |
| **Algorithm/variant** | `argon2id`, `bcrypt`, `pbkdf2_sha256` | Chọn đúng thuật toán/verifier | Không, nhưng phải kiểm tra allowlist |
| **Algorithm version** | `v=19` trong Argon2 | Tránh diễn giải hash bằng phiên bản không tương thích | Không |
| **Work parameters** | `m=65536,t=3,p=1`; bcrypt cost `12`; PBKDF2 iterations `600000` | Tính lại đúng công việc đã dùng | Không |
| **Salt** | 16 byte ngẫu nhiên, mã hóa để lưu trong text | Kết quả mỗi lần hash khác nhau; verify dùng salt đã lưu | Không |
| **Derived hash / verifier** | Byte kết quả KDF được biểu diễn phù hợp | So sánh mật khẩu nhập với bản ghi | Không phải bí mật độc lập, nhưng **là dữ liệu nhạy cảm cần bảo vệ** |
| **Encoding / format version** | Quy ước ứng dụng `fmt=2` khi cần | Phân biệt cách biểu diễn/chuẩn hóa khác nhau qua thời gian | Không |
| **Pepper key ID, nếu có** | `auth-pepper-v2` | Tra cứu phiên bản bí mật ngoài DB | ID không phải key; **pepper bytes phải bí mật** |

Chỉ lưu được **độ dài hash** hoặc tên thuật toán là chưa đủ. Ví dụ với PBKDF2-HMAC-SHA-256, kết quả 32 byte không cho biết salt hay số vòng. Với Argon2id, cùng mật khẩu và salt nhưng khác `m/t/p` sẽ cho kết quả khác; với bcrypt, cost nằm trong chuỗi hash và ảnh hưởng trực tiếp việc verify.

### 2.1. Encoding khác encryption và hashing

Ba từ rất dễ nhầm:

- **Encoding (mã hóa biểu diễn):** biến byte thành ký tự có thể lưu/truyền, ví dụ Base64 hoặc hex; ai có dữ liệu đều có thể giải mã biểu diễn trở lại byte.
- **Encryption (mã hóa có khóa):** biến dữ liệu thành ciphertext để chỉ bên có khóa mới giải mã được; không phải cách lưu mật khẩu đăng nhập để đối chiếu.
- **Password hashing / KDF:** tính một verifier khó đảo ngược về mật khẩu, được cố ý cấu hình tốn thời gian và/hoặc bộ nhớ để cản trở dò đoán ngoại tuyến.

Ví dụ chuỗi salt Base64 ở DB **không có nghĩa salt đã được mã hóa bí mật**. Salt được thiết kế có thể công khai; chính **mật khẩu** phải không được lưu dưới dạng rõ.

## 3. Argon2id: parameter encoding trong PHC string

Argon2id thường được lưu theo định dạng **PHC string**, một chuỗi ASCII chứa thuật toán, phiên bản, cost, salt và kết quả:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
```

**Đây là sơ đồ vị trí, không phải một hash hợp lệ**: các phần `<...>` chỉ là nhãn thay thế.

| Thành phần PHC | Diễn giải | Cảnh báo thường gặp |
| --- | --- | --- |
| `$argon2id$` | Biến thể Argon2id | Không tự thay thành `argon2i` hoặc `argon2d` |
| `v=19` | Phiên bản thuật toán Argon2 được mã hóa theo quy ước của PHC | Không phải version của API hay release ứng dụng |
| `m=65536` | **Memory cost**, đơn vị **KiB** | `65536 KiB = 64 MiB`, không phải 65536 MiB |
| `t=3` | Số lượt xử lý (*passes*) | Không cùng ý nghĩa với PBKDF2 iterations hoặc bcrypt cost |
| `p=1` | Số lane song song ở cấp thuật toán | Không phải số request login đồng thời |
| `<salt-encoded>` | Salt, thường 16 byte ngẫu nhiên | Dùng lại đúng salt này khi verify; hash mới thì salt mới |
| `<hash-encoded>` | Đầu ra Argon2id | Không giải mã Base64 rồi mong nhận lại mật khẩu |

### 3.1. Đơn vị và tính nhất quán của tham số

Ví dụ tham số cho bản hash mới:

```text
algorithm      = argon2id
argon2_version = 19
memory_cost    = 65536 KiB  (= 64 MiB)
time_cost      = 3
parallelism    = 1
salt_length    = 16 bytes
hash_length    = 32 bytes
```

Đây là **cấu hình minh họa** để giải thích việc lưu/đọc tham số, không phải tiêu chuẩn chung bất biến. Cấu hình thực tế cần benchmark trên hạ tầng đang triển khai, đối chiếu hướng dẫn phù hợp và kiểm soát số tác vụ KDF đồng thời.

Với 40 phép xác minh đồng thời và `m=65536 KiB`, riêng bộ nhớ công việc KDF có thể vào khoảng:

```text
40 × 64 MiB = 2560 MiB = 2.5 GiB
```

Chưa tính bộ nhớ của runtime, hệ điều hành hoặc các request khác. Nếu vô tình diễn giải `m` là MiB thay vì KiB, năng lực hệ thống và bảo vệ DoS sẽ được tính sai nghiêm trọng.

### 3.2. Một chuỗi PHC giúp kiểm chứng cả bản ghi cũ

Giả sử chính sách hiện tại yêu cầu `m=65536,t=3,p=1` nhưng có tài khoản cũ với `m=32768,t=2,p=1`. Thư viện phải **verify bằng tham số trong chuỗi đã lưu**, không áp đặt lại tham số tạo hash mới. Sau khi verify thành công, ứng dụng có thể gọi API xác định nhu cầu *rehash* rồi tạo chuỗi mới với salt mới.

Không sửa trực tiếp `m=32768` thành `m=65536` trong DB: kết quả hash cũ không được tính theo cấu hình mới. Tương tự, không sửa `$argon2i$` thành `$argon2id$` chỉ bằng thay ký tự.

### 3.3. Vì sao PHC string chứa salt lẫn hash?

Salt ngẫu nhiên phải đi cùng verifier để kiểm chứng được sau nhiều năm, đồng thời khiến hai mật khẩu giống nhau thường có hash khác nhau. Bởi salt công khai, việc đặt nó trong PHC string **không làm suy yếu thiết kế**. Nhưng toàn bộ chuỗi PHC vẫn là **dữ liệu nhạy cảm**: ai có nó có thể thử mật khẩu ứng viên ngoại tuyến.

Các đoạn salt/hash thường được biểu diễn theo Base64 **không có dấu đệm `=`**, tuân thủ cách mã hóa của định dạng/thư viện tương ứng. Không tự ghép những đoạn này từ Base64 tùy tiện nếu thư viện đã cung cấp API hash/verify.

## 4. bcrypt: cost nằm trong tiền tố modular crypt

bcrypt có một format khác PHC Argon2id. Dạng `$2b$` thường dài **60 ký tự ASCII**:

```text
$2b$12$<22 ký tự mã hóa salt><31 ký tự mã hóa digest>
```

Trong chuỗi thật, salt và digest **liền nhau**, không có dấu phân cách riêng. Thành phần có độ dài cố định:

| Vùng | Độ dài | Ý nghĩa |
| --- | ---: | --- |
| `$2b$` | 4 ký tự | Tiền tố phiên bản bcrypt |
| `12` | 2 ký tự | Cost dạng số mũ |
| `$` | 1 ký tự | Phân cách cost với phần dữ liệu |
| Salt encoded | 22 ký tự | Salt 16 byte |
| Digest encoded | 31 ký tự | Phần kết quả bcrypt được biểu diễn trong format chuẩn |
| **Tổng** | **60** | Chuỗi bcrypt thông dụng |

**Cost bcrypt được hiểu theo lũy thừa `2^cost`**, không phải số lần lặp PRF của PBKDF2 hay số pass `t` của Argon2id. Tăng từ 11 lên 12 thường làm phần công việc chủ đạo gần gấp đôi; phải benchmark để hiểu độ trễ thực.

### 4.1. Tiền tố bcrypt là dữ liệu có ngữ nghĩa

Một số nhãn lịch sử: `$2a$`, `$2b$`, `$2x$`, `$2y$`. Chúng liên quan đến quá trình phát triển và các khác biệt tương thích ở một số triển khai bcrypt, đặc biệt trong xử lý byte đầu vào. **Không** tự đổi nhãn để “nâng cấp”. Với hash legacy, phải xác định verifier thực tế hỗ trợ phiên bản nào và kiểm thử dữ liệu tương thích trước khi di trú.

### 4.2. Base64 của bcrypt không phải Base64 thường

Đoạn salt và digest trong bcrypt dùng **alphabet và quy tắc đóng gói Base64 riêng**, thường có bảng ký tự:

```text
./ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789
```

Không thể thay decoder bcrypt bằng một hàm Base64 tiêu chuẩn theo RFC 4648 rồi giả định kết quả tương đương. Đặc biệt, **không sửa salt bằng cách thay `+` thành `.`** hoặc chèn ký tự đệm `=` mà không hiểu format.

### 4.3. 72 byte đầu vào không phải 72 ký tự

Nhiều triển khai bcrypt lịch sử chỉ dùng **72 byte đầu vào**; một số phiên bản thư viện mới từ chối mật khẩu dài hơn thay vì cắt âm thầm. 72 byte khác với 72 ký tự Unicode. Ví dụ 30 emoji, mỗi emoji thường 4 byte UTF-8, đã là 120 byte.

Parameter encoding đầy đủ **không tự ghi lại chính sách chuẩn hóa Unicode hoặc hành vi cắt mật khẩu của thư viện**. Khi di trú bcrypt, phải kiểm tra cả định dạng hash, thư viện được sử dụng và chính sách xử lý byte lịch sử. Với hệ thống mới, Argon2id thường thuận lợi hơn trong việc hỗ trợ passphrase dài.

## 5. PBKDF2 và scrypt: không giả định có một string format toàn cầu

Khác với PHC Argon2id hay chuỗi bcrypt phổ biến, **PBKDF2 và scrypt có nhiều định dạng lưu trữ do framework/thư viện quy định**. Không suy rằng mọi giá trị bắt đầu bằng `$scrypt$` hoặc `pbkdf2_sha256$` đều cùng một chuẩn, parser hay cách mã hóa salt.

### 5.1. PBKDF2: PRF và iteration count là hai thông tin khác nhau

Một bản ghi cần biết ít nhất thuật toán PRF, số vòng `c`, salt và derived key; chiều dài derived key có thể suy từ kết quả hoặc là trường chính sách rõ ràng. Ví dụ **định dạng giả định do ứng dụng tự thiết kế**, không phải PHC phổ quát:

```text
pbkdf2_sha256$600000$<salt-base64>$<derived-key-base64>
```

Trong đó:

- `pbkdf2_sha256` xác định PBKDF2 với HMAC-SHA-256;
- `600000` là số vòng PRF trên mỗi khối đầu ra;
- salt và derived key là byte được mã hóa biểu diễn;
- khi tăng cost, bản ghi cũ vẫn phải verify theo số vòng cũ.

Sự khác biệt `PBKDF2-HMAC-SHA-256` so với `PBKDF2-HMAC-SHA-512` không thể chỉ suy từ số vòng. Hai PRF có hLen và hiệu năng khác nhau; đổi PRF là thay đổi thuật toán phải được hỗ trợ qua format/version.

### 5.2. scrypt: N, r và p có ngữ nghĩa riêng

scrypt được thiết kế có tính *memory-hard*, với các tham số thường được gọi `N`, `r`, `p`:

| Tham số | Ý nghĩa | Cảnh báo encoding |
| --- | --- | --- |
| `N` | *CPU/memory cost parameter*, thường yêu cầu là lũy thừa của 2 | Có format lưu **`N` trực tiếp**, có format dùng **`ln = log2(N)`** |
| `r` | Block-size parameter | Không đồng nghĩa với `r` của thuật toán khác |
| `p` | Parallelization parameter của scrypt | Không giống `p` = lane trong Argon2id |
| Salt và derived key | Ngẫu nhiên và đầu ra theo thư viện | Phải lưu đúng encoding, chiều dài và thứ tự |

Ví dụ hai **quy ước khác nhau về cách biểu diễn cùng một `N`**:

```text
N      = 32768
log2_N = 15
```

Một format có thể ghi `N=32768`; một format khác ghi `ln=15`. **Không được đọc `ln=15` thành N=15**; cũng không được tự chuyển đổi mà không có hợp đồng định dạng rõ ràng. Cụ thể cú pháp chính xác của scrypt cần lấy từ **thư viện/framework đang dùng**, không áp một template tự đoán cho mọi công cụ.

## 6. Encoding byte: Base64, hex và canonicalization

Salt và derived key là **dữ liệu byte**, nhưng DB text và API thường lưu chuỗi. Một số biểu diễn thường gặp:

| Cách biểu diễn | Đặc điểm | Ví dụ sử dụng | Rủi ro |
| --- | --- | --- | --- |
| **Base64 tiêu chuẩn** | Sử dụng `A-Z, a-z, 0-9, +, /`, thường có `=` để đệm | Format PBKDF2 ứng dụng tự định nghĩa | Dễ nhầm với Base64URL hoặc no-padding |
| **Base64URL** | Thay `+`/`/` bằng `-`/`_`, quy tắc đệm có thể khác | Một số payload hoặc format đặc thù | Không phải encoding PHC/bcrypt mặc định |
| **PHC/Base64 không đệm** | Đoạn salt/hash không có `=` theo quy tắc PHC | Argon2id PHC string | Decoder phổ thông có thể phải xử lý đệm theo quy ước riêng |
| **bcrypt Base64** | Bảng chữ cái/đóng gói riêng | 22 ký tự salt và 31 ký tự digest bcrypt | Không hoán đổi với RFC 4648 |
| **Hex** | Mỗi byte biểu diễn bằng hai ký tự hex | Một số hệ thống legacy | Dài hơn, cần quy ước chữ hoa/thường |

**Canonicalization** có nghĩa một giá trị byte phải có **một cách biểu diễn chuẩn** theo hợp đồng được chọn. Ví dụ nếu format yêu cầu Base64 không đệm, bản ghi có `=` ngoài quy ước hoặc chứa whitespace phải được xử lý theo chính sách parser — không âm thầm “sửa” dữ liệu nếu làm thay đổi chuỗi được ký/kiểm chứng hoặc gây nhập nhằng.

Điều quan trọng là **round-trip chính xác**: dữ liệu byte tạo ra khi hash phải khôi phục nguyên vẹn từ representation sau nhiều lần lưu, đọc, sao lưu và di trú. Dùng UTF-8 khi chuyển mật khẩu từ text sang byte nếu đó là quy tắc hệ thống, nhưng không tự `trim()`, đổi chữ hoa/thường, chuẩn hóa Unicode khác với lúc tạo hash hoặc **cắt byte âm thầm**.

### 6.1. Mã hóa tham số không làm tham số thành bí mật

```text
raw salt bytes -> Base64 text   (công khai, có thể đảo biểu diễn)
cost=600000    -> decimal text  (công khai, giúp chọn đúng verifier)
derived key    -> Base64 text   (nhạy cảm, nhưng không phải ciphertext)
```

**Không lưu ciphertext có thể giải mã của mật khẩu để đăng nhập** chỉ vì một loại encoding khiến chuỗi trông phức tạp. Nếu cần bảo mật DB at rest, đó là lớp mã hóa lưu trữ **bổ sung**, không thay thế password KDF.

## 7. Parser và verifier: ranh giới tin cậy quan trọng

Một chuỗi hash có metadata là **dữ liệu đầu vào của quá trình xác minh**. Dù lấy từ DB do ứng dụng quản lý, nó vẫn có thể bị lỗi, bị cắt, bị thay đổi bởi thao tác vận hành, hoặc bị kẻ tấn công sửa khi xảy ra xâm nhập. Vì vậy parser phải có giới hạn.

### 7.1. Những điều cần kiểm tra trước khi chạy KDF

1. **Độ dài và kiểu dữ liệu:** chuỗi ASCII/byte nằm trong giới hạn phù hợp; từ chối chuỗi quá dài hoặc cấu trúc không hợp lệ.
2. **Algorithm allowlist:** chỉ hỗ trợ đúng những KDF/biến thể theo chính sách. Không cho client tự yêu cầu `md5`, `sha1`, `argon2d` hoặc bật đường kiểm tra yếu qua tham số request.
3. **Phiên bản định dạng:** nhận diện những phiên bản được hỗ trợ, có đường legacy rõ ràng; không thử mọi thuật toán một cách mù quáng.
4. **Chi phí có giới hạn:** Argon2id `m/t/p`, PBKDF2 iterations, bcrypt cost hoặc scrypt N/r/p phải nằm trong dải an toàn để tránh chiếm CPU/RAM bất thường.
5. **Salt và digest:** độ dài, bảng ký tự và quy tắc encoding phù hợp với thuật toán, từ chối dữ liệu hỏng; không dùng giá trị salt do client quyết định khi hash mới.
6. **Không fallback thiếu bảo vệ:** nếu gặp format lỗi/không hỗ trợ, từ chối an toàn, không chuyển sang hash nhanh hay so sánh trực tiếp mật khẩu.
7. **Xử lý lỗi:** thông điệp hướng người dùng tránh tiết lộ tài khoản có tồn tại hay không; metric nội bộ có thể phân biệt lỗi parser/KDF mà **không ghi hash đầy đủ hoặc mật khẩu**.

**Bảo vệ DoS:** nếu metadata bị sửa từ `m=65536` thành `m=999999999`, không được để API cấp phát lượng RAM tương ứng trước khi kiểm tra. Tương tự với PBKDF2 `iterations=999999999` hoặc bcrypt cost vượt ngưỡng cho phép. Một số thư viện có giới hạn sẵn, nhưng ứng dụng vẫn cần kiểm thử khả năng từ chối format/cost bất thường.

### 7.2. Parser do thư viện quản lý vẫn là ưu tiên

Đừng tự viết thuật toán Argon2id, bcrypt hay một bộ parser PHC “đa năng” bằng vài biểu thức chính quy nếu thư viện chính thức đã có API. Nếu cần đọc vài trường metadata để thực thi **giới hạn tài nguyên trước khi verify**, bộ kiểm tra đó phải được thiết kế bảo thủ, test bằng dữ liệu hợp lệ/không hợp lệ, và **sau cùng vẫn gọi verifier của thư viện** để quyết định mật khẩu đúng hay sai.

Đối với các format có hàng chục biến thể legacy, lập một **registry verifier** theo format được duyệt, thay vì mặc định mọi chuỗi chứa dấu `$` đều là PHC.

## 8. Luồng hash, verify và rehash có phiên bản

```mermaid
flowchart TD
    A["Đăng ký / đổi mật khẩu"] --> B["Chọn algorithm + cost hiện hành từ cấu hình server"]
    B --> C["Thư viện tạo salt mới và hash"]
    C --> D["Lưu toàn bộ encoded verifier"]
    E["Đăng nhập"] --> F["Đọc verifier đang lưu"]
    D -. "Dữ liệu lưu" .-> F
    F --> G["Nhận diện format, validate giới hạn metadata"]
    G --> H{"Format được hỗ trợ?"}
    H -- "Không" --> I["Từ chối an toàn, cảnh báo dữ liệu hỏng"]
    H -- "Có" --> J["Thư viện verify theo params và salt đã lưu"]
    J --> K{"Mật khẩu khớp?"}
    K -- "Không" --> L["Từ chối, throttling"]
    K -- "Có" --> M{"Cần nâng cấp algo hoặc cost?"}
    M -- "Có" --> N["Tạo verifier mới với salt mới"]
    N --> O["Cập nhật có điều kiện; kiểm tra xung đột"]
    M -- "Không" --> P["Kiểm tra MFA, trạng thái tài khoản và cấp phiên"]
    O --> P
```

Quy trình bảo toàn tương thích:

- **Verify bằng tham số đã lưu**, không bằng tham số mặc định mới.
- **Tạo hash mới** với thuật toán/cost hiện hành chỉ sau khi mật khẩu cũ đã verify thành công.
- **Salt mới cho rehash**; salt cũ chỉ dùng để verify bản ghi cũ.
- Dùng cập nhật có điều kiện (*compare-and-swap*) để không ghi đè đổi mật khẩu đồng thời.
- Nếu người dùng không đăng nhập, không thể biến hash cũ thành hash của mật khẩu gốc với thuật toán mới; giữ verifier cũ theo chính sách hoặc dùng luồng reset an toàn.

### 8.1. Ví dụ cập nhật đồng thời

```sql
UPDATE users
SET password_hash = :new_encoded_verifier
WHERE id = :user_id
  AND password_hash = :old_encoded_verifier;
```

Nếu số hàng cập nhật là 0, có thể đã có đăng nhập khác rehash trước hoặc một lần đổi mật khẩu đồng thời. Không ghi đè mù quáng. Khi quyết định cấp phiên, cần kiểm tra **trạng thái thông tin xác thực hiện hành** để không chấp nhận một mật khẩu cũ đã bị vô hiệu hóa bởi thay đổi song song.

## 9. Thực hành Python: tạo hash, đọc giới hạn metadata và nâng cấp Argon2id

Ví dụ dưới sử dụng **`argon2-cffi`** và giữ **toàn bộ PHC string** trong cột `password_hash`. Đoạn kiểm tra header là **chính sách chấp nhận format có phạm vi hẹp cho minh họa**, không phải parser tổng quát cho mọi biến thể Argon2 và **không thay thế thư viện xác minh**.

```bash
pip install argon2-cffi
```

```python
import re
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type

# Chỉ là cấu hình học tập; cần benchmark và đối chiếu chính sách thực tế.
hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB = 64 MiB
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

# Ví dụ nhận PHC v=19, có thứ tự m/t/p như thư viện đang dùng.
# Không coi regex này là validator đầy đủ cho mọi PHC string.
HEADER = re.compile(
    r"^\$argon2id\$v=19\$m=([0-9]{1,7}),"
    r"t=([0-9]{1,3}),p=([0-9]{1,2})"
    r"\$[A-Za-z0-9+/]+\$[A-Za-z0-9+/]+$"
)


def is_supported_phc_format(encoded: str) -> bool:
    if not isinstance(encoded, str) or len(encoded) > 512:
        return False
    m = HEADER.fullmatch(encoded)
    if m is None:
        return False
    memory_kib, passes, lanes = (int(item) for item in m.groups())

    # Dải minh họa: kiểm kê legacy trước khi áp dụng vào một DB thật.
    return (
        8192 <= memory_kib <= 262144
        and 1 <= passes <= 10
        and 1 <= lanes <= 8
    )


def create_password_hash(password: str) -> str:
    # hash() tạo salt ngẫu nhiên mới, đóng gói params vào PHC string.
    return hasher.hash(password)


def verify_and_plan_upgrade(password: str, stored_phc: str):
    if not is_supported_phc_format(stored_phc):
        return False, None
    try:
        hasher.verify(stored_phc, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False, None

    if hasher.check_needs_rehash(stored_phc):
        return True, hasher.hash(password)
    return True, None
```

Điểm cần chú ý:

1. **Thư viện** tạo salt, lưu `m/t/p` và xử lý toàn bộ phép kiểm tra mật khẩu.
2. Kiểm tra `is_supported_phc_format` chỉ chặn chuỗi không khớp policy hoặc tham số quá lớn; bản thân nó **không xác minh mật khẩu, không giải mã hash**.
3. Ví dụ giả định các hash Argon2id v19 có đúng thứ tự header `m,t,p`. Nếu dữ liệu thật dùng phiên bản/format/tham số khác, cần điều chỉnh **registry có kiểm thử**; không lấy regex làm chuẩn PHC tổng quát.
4. Ngưỡng `8192..262144 KiB`, `1..10`, `1..8` chỉ là **đề xuất minh họa cho parser**. Chính sách thật phải phân loại những hash legacy hợp lệ để không vô tình khóa tài khoản.
5. Việc `verify` thành công không nhất thiết có nghĩa toàn bộ quy trình đăng nhập hoàn tất: còn kiểm tra trạng thái tài khoản, MFA, quản lý phiên, giới hạn thử và xung đột khi đổi mật khẩu.
6. Khi không lấy được pepper tùy chọn hoặc có lỗi kho bí mật, phải **fail closed**, không thử verifier không pepper nếu trước đó hash được thiết kế dùng pepper.

### 9.1. Kiểm thử round-trip

```python
sample = "mat-khau-chi-dung-kiem-thu-khong-dung-that"
phc_a = create_password_hash(sample)
phc_b = create_password_hash(sample)

assert phc_a != phc_b                  # Salt riêng; xác suất trùng rất nhỏ.
assert is_supported_phc_format(phc_a)
assert verify_and_plan_upgrade(sample, phc_a)[0]
assert verify_and_plan_upgrade(sample, phc_b)[0]
assert not verify_and_plan_upgrade("mat-khau-sai", phc_a)[0]
```

**Không** in ra hash thật hoặc mật khẩu người dùng để debug. Kiểm thử nên dùng dữ liệu giả và bao gồm cả chuỗi lỗi, thông số cost ngoài ngưỡng, Base64 hỏng, version không hỗ trợ, input UTF-8 và các bản ghi legacy.

### 9.2. Test dữ liệu hỏng và nâng cấp

```python
assert not is_supported_phc_format("")
assert not is_supported_phc_format("$argon2id$v=19$m=999999999,t=3,p=1$a$b")
assert not is_supported_phc_format("$argon2i$v=19$m=65536,t=3,p=1$a$b")
assert not is_supported_phc_format("$argon2id$v=19$m=65536,t=999,p=1$a$b")
```

Các case trên thử **policy lớp ngoài**, không kiểm chứng đầy đủ tính hợp lệ của PHC/Base64. Thử nghiệm production cần bao gồm verifier thư viện và thử nghiệm tải khi nhiều request login cùng xảy ra.

## 10. Lưu trữ và migration trong DB

### 10.1. Schema gợi ý

```sql
CREATE TABLE users (
    id BIGINT PRIMARY KEY,
    login_id VARCHAR(255) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);
```

Nên dùng loại cột có sức chứa đủ cho format hiện tại **và cả định dạng dài hơn trong tương lai**. `CHAR(60)` có thể đủ cho bcrypt chuẩn nhưng không phù hợp làm yêu cầu chung khi chuyển sang PHC Argon2id hoặc nhiều KDF. Tránh cắt âm thầm do giới hạn cột, ép encoding hoặc loại bỏ ký tự `$`.

Một chuỗi verifier tự mô tả có thể nằm trong một cột; **không bắt buộc tách salt thành cột riêng** nếu thư viện đã đóng gói vào đó. Nếu tổ chức chọn lưu các trường tách rời, phải bảo đảm mọi trường **được cập nhật nguyên tử**, version rõ ràng và có kiểm thử round-trip.

### 10.2. Registry thuật toán khi cùng tồn tại nhiều format

| Đầu chuỗi/format được quản lý | Verifier tương ứng | Hướng xử lý sau verify thành công |
| --- | --- | --- |
| `$argon2id$` | Argon2id từ thư viện đã duyệt | Kiểm tra cần tăng cost; có thể rehash |
| `$2b$`, các biến thể bcrypt hợp lệ đã được kiểm thử | bcrypt đúng phiên bản/hành vi legacy | Thường nâng sang Argon2id hoặc cost mới |
| `pbkdf2_sha256$` theo **format ứng dụng đã biết** | PBKDF2-HMAC-SHA-256 với metadata đã lưu | Nâng cost hoặc chuyển sang KDF phù hợp |
| Format scrypt **đã được định nghĩa trong hệ thống** | scrypt với N/r/p và encoding chính xác | Rà soát cost/thuật toán và chuyển đổi theo chính sách |
| Bất kỳ format nào khác | **Không tự đoán verifier** | Từ chối an toàn, xử lý legacy theo kế hoạch |

Không suy “đầu chuỗi giống nhau tức mọi phiên bản đều tương thích”. Parser định tuyến chỉ giúp **lựa chọn thuật toán**, còn thư viện chịu trách nhiệm kiểm chứng và báo lỗi dữ liệu hỏng. Nếu format cũ không lưu đầy đủ metadata, phải dựa vào **hợp đồng legacy được xác nhận** hoặc thực hiện reset; không tự bịa tham số bị thiếu.

### 10.3. Rủi ro khi cập nhật trong nhiều node

Trong rolling deployment, node cũ có thể chưa hiểu format mới. Vì vậy:

1. Deploy khả năng **đọc và verify format mới** lên **mọi node đang phục vụ** trước.
2. Chỉ sau đó chuyển cấu hình **tạo hash mới** sang algorithm/cost mới.
3. Xác minh hash cũ theo metadata cũ; nếu hợp lệ, rehash và cập nhật nguyên tử/có điều kiện.
4. Theo dõi tỷ lệ hash legacy còn tồn tại và thời gian cần duy trì verifier cũ.
5. Khi rollback, bảo đảm phiên bản rollback **vẫn đọc được format mới** đã xuất hiện trong DB.

Không thể đổi một bcrypt hash thành Argon2id của mật khẩu gốc chỉ bằng phép chuyển đổi chuỗi hoặc sửa tiền tố. Việc chuyển đổi phải dùng **mật khẩu vừa được người dùng cung cấp và xác minh đúng**, hoặc qua quy trình đặt lại mật khẩu.

## 11. Những nhầm lẫn hay gặp

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “Hash có thể lưu mỗi digest, còn cost/salt lấy mặc định.” | Cost và salt của từng bản ghi phải được bảo toàn để verify legacy. |
| “Parameter encoding là mã hóa bí mật.” | Đây là biểu diễn metadata; salt và cost có thể được đọc công khai. |
| “`m=65536` của Argon2id nghĩa là 65536 MiB.” | Trong PHC Argon2, đơn vị `m` là **KiB**. |
| “`p=1` của Argon2 và scrypt luôn cùng ngữ nghĩa.” | Tham số thuộc hai thuật toán khác nhau, không được đồng nhất. |
| “Cost `12` của bcrypt là 12 vòng PBKDF2.” | bcrypt cost là số mũ; PBKDF2 iterations là số lần PRF trên mỗi khối. |
| “Mọi Base64 đều có thể dùng chung decoder.” | bcrypt dùng encoding riêng; PHC và các format khác có quy tắc không đệm/đệm khác nhau. |
| “Tăng cost chỉ cần sửa số trong hash.” | Phải tính lại hash từ mật khẩu đúng và salt mới. |
| “Chuỗi PHC chứa salt nên salt đã lộ khóa.” | Salt không phải khóa bí mật; điều quan trọng là bảo vệ password hash và chọn KDF/cost đúng. |
| “Parser regex xác nhận cấu trúc nghĩa là mật khẩu hợp lệ.” | Chỉ verifier mật mã của thư viện mới xác minh được mật khẩu. |
| “Có thể tin mọi số cost ở DB.” | Bản ghi có thể lỗi/bị sửa; cần ngưỡng CPU/RAM trước khi verify. |
| “Chuyển bcrypt sang Argon2id bằng cách sửa prefix.” | Không; đó là thuật toán khác, cần xác minh rồi rehash từ mật khẩu đúng. |
| “Chuỗi hash dài hơn đồng nghĩa mật khẩu mạnh hơn.” | Độ dài output không làm tăng entropy mật khẩu người dùng. |

## 12. Bài tập thực hành có hướng dẫn

### Bài 1 — Đọc PHC Argon2id

**Đề:** Cho cấu trúc `$argon2id$v=19$m=65536,t=3,p=1$S$H` với `S` và `H` là hai chuỗi encoded hợp lệ. Hãy nêu thuật toán, version, đơn vị bộ nhớ, số pass và số lane.

**Gợi ý lời giải:** Argon2id, phiên bản thuật toán **19**, `m=65536 KiB = 64 MiB`, `t=3` pass, `p=1` lane; `S` là salt encoded, `H` là hash encoded.

### Bài 2 — Có thể dùng cost mới để verify hash cũ không?

**Đề:** Server mới dùng `m=65536` nhưng một bản ghi có `m=32768`. Người dùng nhập đúng mật khẩu. Server nên dùng thông số nào để verify?

**Gợi ý lời giải:** Dùng **metadata `m=32768` đã lưu**. Sau verify thành công mới tạo hash mới với cost/salt hiện hành rồi cập nhật có điều kiện; không tự thay số trong chuỗi.

### Bài 3 — Bcrypt 60 ký tự

**Đề:** Với dạng `$2b$12$` + 22 ký tự salt + 31 ký tự digest, tổng số ký tự và ý nghĩa trường `12` là gì?

**Gợi ý lời giải:** Tổng **60 ký tự ASCII**: 4 + 2 + 1 + 22 + 31. `12` là bcrypt cost dạng số mũ, tương ứng chi phí công việc theo `2^12` ở cấp thuật toán.

### Bài 4 — Đọc `ln=15` của scrypt

**Đề:** Một thư viện lưu `ln=15`, thư viện khác dùng `N=32768`. Có thể xem chúng tương ứng về tham số N không?

**Gợi ý lời giải:** Nếu tài liệu format xác nhận `ln=log2(N)`, thì **`2^15=32768`**. Nhưng không mặc định mọi thư viện đều dùng cùng cú pháp hoặc các tham số còn lại; phải xác minh đúng format gốc.

### Bài 5 — Vì sao không dùng parser Base64 tùy ý?

**Đề:** Một lập trình viên tách 22 ký tự salt của bcrypt rồi decode bằng Base64 chuẩn. Khi kết quả lỗi, người đó tự thêm dấu `=`. Có nên làm vậy?

**Gợi ý lời giải:** Không. bcrypt dùng alphabet và cách đóng gói khác Base64 tiêu chuẩn; thêm dấu đệm không biến nó thành encoding tương đương. Dùng verifier/decoder của thư viện bcrypt.

### Bài 6 — Metadata gây cạn tài nguyên

**Đề:** Chuỗi Argon2id bị sửa thành `m=999999999,t=100,p=99`. Nếu server gọi verify ngay mà không có giới hạn, điều gì có thể xảy ra?

**Gợi ý lời giải:** Có nguy cơ yêu cầu cấp phát RAM/CPU bất thường, gây từ chối dịch vụ. Cần kiểm tra ngưỡng `m/t/p` và định dạng trước; từ chối an toàn và ghi metric không chứa hash thật.

### Bài 7 — Di trú PBKDF2 sang Argon2id

**Đề:** Bản ghi cũ `pbkdf2_sha256$200000$...$...` được xác minh thành công, server hiện chọn Argon2id. Có thể đổi format trực tiếp mà không biết mật khẩu không?

**Gợi ý lời giải:** Không. Verifier PBKDF2 không phải mật khẩu gốc. Sau khi xác minh thành công mật khẩu người dùng vừa cung cấp, tạo PHC Argon2id với salt mới và lưu có điều kiện.

### Bài 8 — Thiết kế schema và rolling deployment

**Đề:** DB dùng `CHAR(60)` vì trước đây chỉ lưu bcrypt, hiện muốn ghi PHC Argon2id. Ngoài sửa schema còn cần làm gì?

**Gợi ý lời giải:** Mở rộng cột không cắt dữ liệu; deploy verifier đọc Argon2id trên **toàn bộ node đang phục vụ** trước khi tạo hash mới; có kiểm thử round-trip, parser/limit, fallback legacy có kiểm soát và kế hoạch rollback tương thích.

## 13. Checklist triển khai Parameter encoding

- [ ] Mỗi password verifier lưu hoặc tham chiếu đầy đủ **thuật toán, phiên bản, cost, salt và kết quả hash**.
- [ ] Phân biệt format Argon2id PHC, bcrypt modular crypt và định dạng PBKDF2/scrypt đặc thù thư viện.
- [ ] Không dùng Base64 tiêu chuẩn để tự giải mã bcrypt Base64; kiểm tra quy tắc đệm/alphabet của từng format.
- [ ] Diễn giải đúng đơn vị `m` của Argon2id (**KiB**), `t`, `p`, cost bcrypt và iterations PBKDF2.
- [ ] Thư viện chuyên dụng xử lý sinh salt, hash, verify; ứng dụng không tự ghép lại digest hoặc đổi nhãn.
- [ ] Có kiểm tra kiểu, chiều dài, algorithm allowlist, version và cost bounds trước các phép KDF có thể tốn tài nguyên.
- [ ] Metadata hash do **server quản lý**, không cho client áp đặt thuật toán hoặc iteration/memory tùy ý.
- [ ] Schema đủ dài cho format hiện tại/tương lai, không cắt chuỗi hoặc làm mất ký tự phân cách.
- [ ] Dùng đúng tham số và salt **đã lưu** khi verify; salt mới và cost hiện hành chỉ khi tạo hash mới.
- [ ] Có registry cho legacy, rehash sau verify thành công, cập nhật có điều kiện và rollback tương thích.
- [ ] Bảo vệ DB/backup, giới hạn truy cập, không ghi mật khẩu/hash đầy đủ/pepper vào log.
- [ ] Kiểm thử hash đúng, sai, hỏng, chi phí vượt ngưỡng, Unicode, thay đổi format và nhiều node song song.

**Tiêu chí hoàn thành:** Bạn giải thích được vì sao **parameter encoding** cần cho việc xác minh lâu dài, đọc đúng trường tham số của PHC Argon2id và bcrypt, không nhầm metadata với bí mật mã hóa, nhận biết đặc điểm encoding của PBKDF2/scrypt theo thư viện, đồng thời thiết kế được đường **parse → validate → verify → rehash** an toàn khi hệ thống thay đổi thuật toán/cost.

### Tài liệu tham khảo

- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): biến thể Argon2, tham số bộ nhớ/thời gian/song song và format liên quan.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): hướng dẫn về salt, cost, format hash và di trú.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/): API `PasswordHasher.hash`, `verify`, `check_needs_rehash`.
- [Python bcrypt — pyca/bcrypt](https://github.com/pyca/bcrypt): bcrypt hash string, salt, cost, phiên bản và cách xử lý đầu vào.
- [RFC 8018 — PKCS #5](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2, PRF, iteration count và derived key.
- [RFC 7914 — scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): ý nghĩa các tham số `N`, `r`, `p` và cấu trúc scrypt.
