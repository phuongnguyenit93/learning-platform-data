# Nhận diện định dạng yếu khi kiểm kê password hash

## 1. Vì sao phải nhận diện định dạng hash trước khi nâng cấp?

Trong chương **Thuật toán lỗi thời**, bài **“Nhận diện định dạng yếu”** giải quyết một công việc thường xuất hiện ở các hệ thống vận hành lâu năm: cơ sở dữ liệu có hàng nghìn hoặc hàng triệu bản ghi mật khẩu được tạo qua nhiều thế hệ phần mềm, nhưng không phải bản ghi nào cũng được lưu bằng thuật toán password hashing phù hợp.

Đôi khi một cột tên `password_hash` chứa chuỗi 32 ký tự hex; nơi khác chứa `$2b$...`; một dịch vụ LDAP lại có giá trị bắt đầu bằng `{SSHA}`. Nếu chỉ nhìn thấy chữ “hash”, người vận hành có thể tưởng tất cả đều được bảo vệ tương đương. Thực tế, định dạng lưu trữ phản ánh những lựa chọn rất khác nhau về **hàm băm nhanh, salt, work factor, thuật toán, phiên bản và khả năng chống dò đoán ngoại tuyến**.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu là lưu và xác minh mật khẩu an toàn, phân biệt password hashing với mã hóa thông thường, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, thực hành dùng salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. Việc nhận diện đúng các định dạng lỗi thời là bước chuẩn bị để **di trú mà không làm hỏng xác thực**.

**Kết quả học tập:**

- Phân biệt định dạng dữ liệu, tên thuật toán và mức an toàn thực tế của password hash.
- Nhận biết các dấu hiệu thường gặp của **MD5, SHA-1, fast SHA-256/SHA-512, NTLM, LDAP hash, Unix crypt, bcrypt và PHC Argon2**.
- Hiểu vì sao **một chuỗi 32/40/64/128 ký tự hex không đủ để kết luận chính xác thuật toán**.
- Xác định vai trò của **salt, tham số chi phí, phiên bản, pepper và chính sách quản lý hash** khi đánh giá.
- Lập báo cáo kiểm kê chỉ chứa metadata tổng hợp, không làm lộ mật khẩu hoặc hash nguyên vẹn.
- Xây dựng đường **verify legacy → rehash** hoặc đặt lại mật khẩu an toàn, tránh hạ cấp bảo mật.

## 2. Bắt đầu từ mô hình đe dọa, không phải từ tên thuật toán

Một bản ghi hash chỉ là một phần của cơ chế xác thực. Đánh giá an toàn phải trả lời: **Nếu kẻ tấn công lấy được bản sao kho credential, họ có thể thử những mật khẩu ứng viên với chi phí bao nhiêu?**

Các hàm băm nhanh như MD5, SHA-1, SHA-256 và SHA-512 có nhiều mục đích sử dụng hợp pháp ngoài lưu mật khẩu. Tuy nhiên, chúng được thiết kế để tính digest tương đối nhanh. Dùng chúng trực tiếp làm password hash khiến mỗi lần dò đoán ngoại tuyến rẻ, ngay cả khi thuật toán có các tính chất mật mã khác hữu ích cho bài toán kiểm tra toàn vẹn.

**Password KDF** như Argon2id, scrypt, bcrypt và PBKDF2 được dùng để tăng chi phí của mỗi phép thử mật khẩu. Trong đó Argon2id/scrypt có tính memory-hard; bcrypt/PBKDF2 chủ yếu làm tăng công việc tính toán.

```mermaid
flowchart TD
    A["Kho credential bị lộ"]
    B["Kiểm tra định dạng, salt, cost và nguồn gốc"]
    C{"Password KDF có cost phù hợp?"}
    D["Nguy cơ dò đoán ngoại tuyến cao: hash nhanh / thiết kế lỗi thời"]
    E["Vẫn đánh giá mật khẩu yếu, cost cũ, lỗi triển khai"]
    F["Ưu tiên kiểm kê và di trú có kiểm soát"]
    A --> B --> C
    C -- "Không hoặc chưa rõ" --> D --> F
    C -- "Có" --> E --> F
```

**Phân biệt:** rủi ro do **thuật toán hash nhanh** không giống với một lỗ hổng **collision** đã được biết của SHA-1/MD5. Việc tìm hai thông điệp va chạm và việc thử các mật khẩu phổ biến để khớp digest là hai vấn đề khác nhau. Khi lưu mật khẩu, khả năng thử nhanh trên tập mật khẩu dễ đoán thường là yếu tố trực tiếp hơn.

Nếu người dùng tái sử dụng mật khẩu đã bị lộ ở một dịch vụ khác, ngay cả password KDF mạnh vẫn không ngăn người biết đúng mật khẩu thử đăng nhập trực tuyến. Vì vậy việc nâng cấp hash phải đi cùng **MFA/passkey, kiểm tra mật khẩu phổ biến/bị lộ và giới hạn thử đăng nhập**.

## 3. “Định dạng yếu” nghĩa là gì?

Một **định dạng password hash yếu** có thể thuộc một hoặc nhiều nhóm sau:

1. **Hàm băm tổng quát, tính nhanh:** lưu `MD5(password)`, `SHA1(password)`, `SHA256(password)` hay `SHA512(password)` trực tiếp.
2. **Không có salt riêng:** cùng mật khẩu có thể tạo cùng digest trên nhiều tài khoản; thuận lợi cho bảng tra cứu tính sẵn và tái sử dụng kết quả phỏng đoán.
3. **Salt cố định, dự đoán được hoặc dùng chung:** có trường salt nhưng không mang lợi ích độc lập cần thiết giữa các bản ghi.
4. **Thuật toán password hash đời cũ:** ví dụ DES-crypt, MD5-crypt hoặc các định dạng hệ thống cũ không còn phù hợp để tạo hash mới.
5. **Cost quá thấp:** ngay cả bcrypt, PBKDF2, scrypt hoặc Argon2id cũng cần được đánh giá tham số; chỉ thấy tên thuật toán **chưa chứng minh mức bảo vệ đủ**.
6. **Format thiếu metadata:** không biết chính xác thuật toán, cách encode mật khẩu, salt hay số vòng lặp, gây rủi ro xác minh và di trú.
7. **Triển khai sai:** cắt mật khẩu mà không thông báo, dùng RNG không phù hợp, tự ghép thuật toán hoặc bỏ kiểm tra lỗi.
8. **Lưu bản rõ hay mã hóa có thể đảo ngược:** đây không phải password hashing đúng mục đích, dù cột dữ liệu có tên “password hash”.

Ngược lại, một chuỗi có prefix hiện đại **không tự động an toàn**. Ví dụ `$argon2id$...` vẫn phải kiểm tra chi phí bộ nhớ/thời gian và cách triển khai; bcrypt có thể được tạo bằng work factor thấp hoặc gặp giới hạn đầu vào 72 byte; PBKDF2 có thể có số vòng lặp không còn đáp ứng chính sách.

**Nguyên tắc nhận diện:** định dạng cho biết **nên điều tra theo hướng nào**; mức bảo vệ thực tế cần thêm metadata, lịch sử ứng dụng và kết quả kiểm tra triển khai.

## 4. Dấu hiệu nhận diện các định dạng legacy

Bảng sau đưa ra **dấu hiệu cấu trúc**, không phải một “bộ giải mã” hay kết luận tuyệt đối. Các chuỗi minh họa chỉ mô tả cấu trúc, **không phải credential thật**.

| Dấu hiệu thường gặp | Khả năng cần điều tra | Điểm yếu / lưu ý |
|---|---|---|
| **32 ký tự hex**, không có prefix | Có thể là MD5 dạng hex, NT hash/NTLM hoặc giá trị khác | **Mơ hồ**: không được kết luận “chắc chắn MD5”; cần nguồn sinh dữ liệu |
| **40 ký tự hex** | Có thể là SHA-1 dạng hex hoặc dữ liệu khác | Nếu thật sự dùng SHA-1 trực tiếp cho password thì quá nhanh |
| **64 ký tự hex** | Có thể là SHA-256 dạng hex, HMAC, token hoặc dữ liệu khác | Độ dài digest không nói lên entropy mật khẩu hay KDF |
| **128 ký tự hex** | Có thể là SHA-512 dạng hex hoặc dữ liệu khác | Không có bằng chứng về salt/cost chỉ từ độ dài |
| `{MD5}` hoặc `{SHA}` | Một số định dạng LDAP lưu digest nhanh dưới dạng Base64 | Không phải password KDF được thiết kế với work factor |
| `{SSHA}` | LDAP salted SHA-1 thông dụng | Có salt nhưng vẫn là hash nhanh, không có work factor như Argon2id |
| **13 ký tự trong bảng chữ cái crypt truyền thống** | Có thể là Unix DES-crypt | Thuật toán và đặc tính salt hạn chế, cần xem đây là legacy |
| `$1$...` | Unix **md5-crypt** | Có salt/lặp xử lý nhưng là scheme legacy, không đồng nghĩa MD5 hex thuần |
| `$apr1$...` | Apache MD5-crypt variant | Dạng lịch sử, không nên dùng cho credential mới |
| `$5$...` | Unix **sha256-crypt** | Không phải SHA-256 thuần; có quy tắc salt/vòng lặp riêng |
| `$6$...` | Unix **sha512-crypt** | Không phải SHA-512 thuần; phải xét rounds và chính sách legacy |
| `md5` + **32 ký tự hex** | Có thể là định dạng xác thực PostgreSQL MD5 cũ | Có chi tiết dẫn xuất phụ thuộc username; không được tự gán thành `MD5(password)` |
| `$2a$`, `$2b$`, `$2y$` | Các biến thể bcrypt phổ biến | Là password hash có work factor; phải xét cost, biến thể và độ dài đầu vào |
| `$2x$` | Dấu hiệu biến thể bcrypt có lịch sử tương thích/lỗi cần xử lý riêng | Không được tự động xác minh bằng adapter không hỗ trợ |
| `$argon2id$...` | Argon2id theo định dạng PHC thông dụng | Đọc version, memory/time/parallelism; không mặc nhiên đủ mạnh |
| `$argon2i$...`, `$argon2d$...` | Biến thể Argon2 khác Argon2id | Không tráo đổi tùy tiện; cần đánh giá mục đích, phiên bản và chính sách |
| Prefix chứa `pbkdf2` hoặc trường iterations/PRF | Một scheme PBKDF2 phụ thuộc framework | Phải biết định dạng cụ thể; số vòng và salt có thể khác nhau |
| Prefix chứa `scrypt` hoặc cột N/r/p | Có thể là KDF scrypt do framework/ứng dụng lưu | Không có một cách serialize duy nhất cho mọi thư viện |

### 4.1. Hash hex không phải “chữ ký thuật toán”

Chuỗi gồm đúng 32 ký tự `0-9a-f` **không đủ bằng chứng** cho MD5. Một NT hash dùng trong hệ sinh thái Windows cũng thường xuất hiện dưới dạng 32 ký tự hex, nhưng sử dụng cách tính khác, liên quan mật khẩu UTF-16LE và MD4. Token hoặc dữ liệu kiểm tra tính toàn vẹn khác cũng có thể có cùng kích thước biểu diễn.

Tương tự, 64 ký tự hex có thể xuất phát từ SHA-256, một HMAC-SHA-256, dữ liệu ngẫu nhiên 32 byte hoặc một scheme tự xây. **Không được chọn verifier theo độ dài chuỗi** rồi tự suy rằng đó là mật khẩu có thể xác minh bằng thuật toán tương ứng.

Đặc biệt, NTLM/NT hash, LM hash và các định dạng xác thực giao thức mạng có bối cảnh riêng. Không đánh đồng tất cả thành “MD5” hoặc giả định rằng cách dùng của chúng là password hash của một ứng dụng web thông thường.

### 4.2. LDAP: có salt chưa đủ

Một số hệ thống LDAP cũ dùng `{MD5}`, `{SHA}` hoặc `{SSHA}`. Trong `{SSHA}`, salt có thể được lưu cùng digest dưới dạng dữ liệu mã hóa. Tuy nhiên, **salt giúp tách các bản ghi; nó không tạo ra work factor cao**. Vì vậy, một biến thể salted SHA-1 vẫn cần được ưu tiên kiểm kê và nâng cấp nếu dùng cho mật khẩu cần chống dò đoán ngoại tuyến.

Các hệ thống LDAP còn có thể hỗ trợ `{CRYPT}` hoặc scheme riêng. Tên prefix **không phải bảng ánh xạ phổ quát**: phải xem phiên bản máy chủ, cấu hình password policy và cách plugin xử lý.

### 4.3. Unix crypt: phân biệt các họ có prefix giống nhau

Ở một số hệ thống Unix, tiền tố `$id$` được dùng cho nhiều scheme thuộc họ `crypt`. Vì vậy:

- `$1$` liên quan **md5-crypt**.
- `$5$` liên quan **sha256-crypt**.
- `$6$` liên quan **sha512-crypt**.
- bcrypt thông dụng có các dấu hiệu `$2...`.
- Trường hợp DES-crypt cổ điển có thể không có prefix `$...`.

Các scheme `sha256-crypt` và `sha512-crypt` có quy tắc xử lý salt và lặp riêng; **không phải** `SHA256(password)` hoặc `SHA512(password)` thuần. Tuy vậy, sự hiện diện của vòng lặp và salt không đủ để coi chúng tương đương với Argon2id hay scrypt hiện đại.

Khi cần xác minh dữ liệu legacy, chọn implementation `crypt` tương ứng đã được kiểm chứng và đánh giá ràng buộc nền tảng; tránh tự tái hiện thuật toán bằng phép nối chuỗi hoặc hash vài vòng tùy ý.

### 4.4. bcrypt cũng cần xét biến thể và chi phí

Một chuỗi bcrypt thường có cấu trúc kiểu:

```text
$2b$<cost-two-digits>$<encoded-salt-and-digest>
```

Một số phiên bản có prefix `$2a$`, `$2y$` hoặc biến thể lịch sử khác. Chi tiết tương thích, các hành vi lỗi và byte encoding **phụ thuộc thư viện**. Bcrypt có **giới hạn đầu vào 72 byte** ở nhiều triển khai; thư viện có thể cắt ngầm hoặc từ chối mật khẩu dài tùy phiên bản.

Phân loại “bcrypt” chỉ là bước đầu: còn phải xem cost, hạn chế input, salt, phiên bản library và chính sách nâng cấp. Không chấp nhận mọi prefix `$2...` bằng cùng một đường verify thiếu kiểm soát.

## 5. Dấu hiệu nhận diện định dạng password KDF hiện đại

### 5.1. Argon2id và định dạng PHC

Một chuỗi Argon2id có thể có dạng:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<digest-encoded>
```

Đây là **mẫu cú pháp**; các trường trong dấu `<...>` là placeholder, không phải hash hợp lệ. Trong dạng PHC thường gặp, `m` biểu diễn memory cost theo KiB, `t` là time cost và `p` là parallelism. Chúng cho phép verifier biết tham số đã dùng và hỗ trợ kiểm tra hash có cần nâng cấp hay không.

Một parser phải kiểm tra:

1. Biến thể có phải **argon2id** được chính sách cho phép không.
2. Version và các trường số có hợp lệ/được hỗ trợ không.
3. Chi phí bộ nhớ/thời gian có nằm trong **giới hạn tài nguyên có thể xác minh an toàn** không.
4. Salt/digest có đúng định dạng và kích thước chấp nhận được không.
5. Thư viện đang dùng có thể verify bản ghi đó và hỗ trợ quá trình nâng cấp hay không.

**Không kết luận “có prefix Argon2id nên mọi bản ghi đều mạnh”.** Một cấu hình chi phí quá thấp hoặc salt tái sử dụng vẫn cần xử lý.

### 5.2. scrypt và PBKDF2 không có một prefix chung cho mọi hệ thống

Không nên thiết kế bộ quét chỉ tìm `$scrypt$` hoặc `$pbkdf2$` rồi coi các bản ghi còn lại là yếu. Nhiều framework có tên scheme, trường N/r/p, iterations, PRF hoặc bộ mã hóa riêng; một số bản ghi lưu metadata ở **nhiều cột**, không gói hết trong một chuỗi.

Ví dụ ở mức **mô tả logic**, một bản ghi có thể là:

```text
scheme = "scrypt"
version = 1
n = 32768
r = 8
p = 1
salt = <encoded-random-salt>
digest = <encoded-derived-key>
```

Đây là **mô hình dữ liệu minh họa**, không phải định dạng chuẩn tương thích tất cả scrypt libraries. Tương tự, PBKDF2 cần lưu số vòng, PRF/HMAC, salt và digest. Khi kiểm kê, ưu tiên **metadata thực từ ứng dụng/framework** hơn là suy đoán bằng regex.

### 5.3. Một số dữ liệu không phải password hash đăng nhập

Trong kho dữ liệu cũng có thể xuất hiện API token hash, reset token digest, HMAC, chữ ký hoặc dữ liệu kiểm tra tính toàn vẹn. Không được đưa tất cả vào chung nhóm “password hash yếu” chỉ vì cùng có chiều dài hex hoặc prefix mật mã.

Đầu tiên phải xác nhận **cột đó thực sự được dùng để xác minh mật khẩu** và đường code nào tạo/verify nó. Nếu chỉ có chuỗi dữ liệu mà không có nguồn gốc, kết luận đúng có thể chỉ là **“chưa xác định”**.

## 6. Độ mạnh phụ thuộc cả salt và cost

Hai bản ghi dùng cùng tên thuật toán có thể có mức rủi ro rất khác nhau. Đánh giá ít nhất bốn chiều:

| Chiều kiểm tra | Dấu hiệu phù hợp | Dấu hiệu cần điều tra |
|---|---|---|
| **Thuật toán** | Password KDF chuyên dụng, phiên bản được hỗ trợ | Hash nhanh thuần; scheme legacy; thuật toán tự viết |
| **Salt** | Được sinh riêng bằng CSPRNG và lưu đủ metadata | Không salt, cùng salt hàng loạt, salt cố định/dễ dự đoán |
| **Work factor** | Tham số được benchmark và đáp ứng chính sách hiện hành | Cost quá thấp hoặc không biết cost; chi phí vượt khả năng verify an toàn |
| **Quy trình** | Verify bằng thư viện chính xác; chính sách nâng cấp; kiểm soát đăng nhập | Cắt ngầm, thiếu kiểm tra byte encoding, format bị đoán, lỗi không được giám sát |

Ví dụ:

- Một `SHA256(salt || password)` có salt riêng vẫn **không phải** password KDF chậm.
- Bcrypt có cost cũ quá thấp có thể cần nâng cấp dù salt và định dạng hợp lệ.
- PBKDF2 với số vòng lặp thấp vẫn có thể dễ bị dò đoán; không thể kết luận chỉ từ tên PBKDF2.
- Một bản ghi Argon2id có tham số memory/time hợp lệ nhưng ứng dụng không giới hạn số phép verify đồng thời có thể dẫn tới **DoS**.
- Salt trùng không chứng minh mật khẩu trùng, nhưng có thể làm giảm khả năng cô lập các phép thử trên nhiều tài khoản.

**Không có một số cost áp dụng cho mọi thuật toán hoặc phần cứng.** Argon2id/scrypt có giới hạn RAM khác bcrypt/PBKDF2; cấu hình an toàn phải được kiểm tra trên hạ tầng thật cùng quy tắc quản lý tài nguyên.

## 7. Quy trình kiểm kê an toàn trước khi di trú

Mục tiêu kiểm kê là tạo một **bản đồ định dạng và mức rủi ro**, không phải thu thập mật khẩu người dùng hoặc xuất toàn bộ password hash ra nơi khác.

```mermaid
flowchart TD
    A["Xác định nguồn dữ liệu và đường verify thực tế"]
    B["Đọc metadata trong phạm vi được cấp phép"]
    C["Nhận diện cấu trúc / schema có mức tin cậy"]
    D{"Có đủ bằng chứng về scheme?"}
    E["Gắn nhãn chưa xác định, điều tra nguồn gốc"]
    F["Phân nhóm thuật toán, cost, salt, tuổi bản ghi"]
    G["Xếp ưu tiên rủi ro và kiểm thử verifier legacy"]
    H["Kế hoạch reset hoặc rehash có kiểm soát"]
    A --> B --> C --> D
    D -- "Chưa" --> E --> G
    D -- "Có" --> F --> G
    G --> H
```

### Bước 1. Xác định nguồn và quyền truy cập

Tìm đúng **bảng credential đang hoạt động**, kho tài khoản bên ngoài, LDAP hoặc hệ thống identity provider được ứng dụng sử dụng. Phân biệt bản ghi hiện hành, lịch sử đổi mật khẩu, dữ liệu backup và tài khoản đã bị vô hiệu hóa.

Chỉ tiến hành trên dữ liệu/hệ thống được cấp quyền. Không sao chép kho hash sang máy cá nhân, chat, ticket công khai hoặc công cụ phân tích không được phép. Mặc dù hash không phải mật khẩu rõ, nó vẫn là **dữ liệu nhạy cảm** vì có thể dùng để thử đoán ngoại tuyến.

### Bước 2. Thu thập metadata tối thiểu

Các trường có ích (nếu tồn tại hoặc có thể trích bằng parser đáng tin cậy):

- ID nội bộ của bản ghi, **không đưa vào dashboard tổng hợp**.
- Scheme/algorithm và version.
- Tham số cost: rounds, iterations, m/t/p hoặc N/r/p.
- Có salt hay không, độ dài salt và số nhóm salt trùng.
- Thời gian tạo/cập nhật hash, version ứng dụng, đường phát sinh credential.
- Trạng thái có thể verify bằng thư viện hiện hành hay không.

Không cần đọc mật khẩu rõ hoặc lưu mẫu raw hash vào báo cáo. Nếu cần giữ bằng chứng để điều tra, dùng kho bảo mật riêng, quyền tối thiểu, thời hạn lưu và audit access.

### Bước 3. Gắn nhãn theo mức độ chắc chắn

Nên tách ba mức:

1. **Xác định:** ứng dụng/framework công bố scheme và parser thành công, hoặc metadata đã được xác minh từ đường tạo hash.
2. **Có khả năng:** cấu trúc/prefix phù hợp với một scheme, nhưng chưa có bằng chứng về nguồn tạo.
3. **Chưa xác định:** chỉ có chiều dài hex hoặc cấu trúc tùy biến; không đủ thông tin để chọn verifier.

Không tự chuyển nhãn “có khả năng” thành “xác định” khi báo cáo tỷ lệ thuật toán yếu. Điều này có thể gây kế hoạch di trú sai và làm khóa tài khoản.

### Bước 4. Đánh giá rủi ro và ưu tiên

Ưu tiên xử lý những nhóm **fast hash không salt, thuật toán lỗi thời, không xác định nhưng đang hoạt động và cost quá thấp**. Đồng thời xem lượng người dùng, tài khoản đặc quyền, khả năng dữ liệu bị lộ, tỷ lệ MFA, mức tái sử dụng mật khẩu và rủi ro ảnh hưởng hoạt động nếu buộc reset.

Định dạng hiện đại với cost phù hợp vẫn cần rà soát định kỳ, nhưng không nên chiếm nguồn lực khẩn cấp hơn một kho MD5/NTLM không salt đang được dùng cho xác thực.

## 8. Ví dụ Python: nhận diện cấu trúc, không đoán mật khẩu

Đoạn mã sau chỉ minh họa một **bộ phân loại sơ bộ** trên các chuỗi giả lập hoặc dữ liệu đã được phép kiểm kê. Nó **không thử mật khẩu, không tính hash và không xác nhận một chuỗi là credential hợp lệ**. Kết quả chỉ là nhãn cấu trúc, dùng để quyết định phần nào cần điều tra bằng parser và bằng chứng từ ứng dụng.

```python
import re
from collections import Counter

HEX = re.compile(r"^[0-9a-fA-F]+$")
BCRYPT = re.compile(r"^\$2([abxy])\$(\d{2})\$[./A-Za-z0-9]{53}$")
POSTGRES_MD5 = re.compile(r"^md5[0-9a-fA-F]{32}$")

def classify_structure(value: str) -> str:
    if not isinstance(value, str) or len(value) > 4096:
        return "invalid_or_oversized"

    # Chỉ nhận dạng dấu hiệu, không thực hiện password verification.
    if value.startswith("$argon2id$"):
        return "argon2id_phc_candidate"
    if value.startswith(("$argon2i$", "$argon2d$")):
        return "other_argon2_variant_candidate"

    bcrypt_match = BCRYPT.fullmatch(value)
    if bcrypt_match:
        variant, cost = bcrypt_match.groups()
        return "bcrypt_" + variant + "_cost_" + cost + "_candidate"

    if value.startswith("$apr1$"):
        return "apache_md5_crypt_candidate"
    if value.startswith("$1$"):
        return "md5_crypt_candidate"
    if value.startswith("$5$"):
        return "sha256_crypt_candidate"
    if value.startswith("$6$"):
        return "sha512_crypt_candidate"

    if value.startswith("{SSHA}"):
        return "ldap_salted_sha1_candidate"
    if value.startswith("{SHA}"):
        return "ldap_sha1_candidate"
    if value.startswith("{MD5}"):
        return "ldap_md5_candidate"

    if POSTGRES_MD5.fullmatch(value):
        return "postgres_md5_candidate"

    if value and HEX.fullmatch(value):
        by_size = {
            32: "hex32_ambiguous_md5_nt_hash_other",
            40: "hex40_ambiguous_sha1_other",
            64: "hex64_ambiguous_sha256_other",
            128: "hex128_ambiguous_sha512_other",
        }
        return by_size.get(len(value), "other_hex_unclassified")

    # Không nên đoán PBKDF2/scrypt custom chỉ từ vài ký tự.
    return "unknown_needs_schema"

# Dữ liệu tổng hợp: ký tự lặp chỉ tạo hình dạng, không là hash hợp lệ.
samples = [
    "0" * 32,
    "0" * 64,
    "md5" + "0" * 32,
    "$2b$12$" + "A" * 53,
    "$argon2id$v=19$m=65536,t=3,p=1$placeholder$placeholder",
    "not-a-hash",
]

# Chỉ xuất số đếm; không xuất raw hash và không gắn ID tài khoản.
counts = Counter(classify_structure(sample) for sample in samples)
for label, count in sorted(counts.items()):
    print(label, count)
```

### Giới hạn của ví dụ

- Regex bcrypt kiểm tra **hình dáng** chứ không xác minh salt/digest hợp lệ theo bcrypt.
- Bất kỳ chuỗi nào bắt đầu `$argon2id$` cũng chỉ được gắn nhãn **candidate**; parser PHC chính thức còn phải kiểm tra toàn bộ các trường.
- Một chuỗi 32 hex không thể tự phân biệt MD5 với NT hash hoặc dữ liệu khác.
- Một số dạng Unix DES-crypt, PBKDF2, scrypt hoặc LDAP custom **không được bao phủ**; nhãn unknown là kết quả đúng khi thiếu schema.
- Không dùng kết quả này làm quyền quyết định **chạy verifier nào trong đăng nhập**. Verifier phải được chọn qua metadata đáng tin và các scheme được hỗ trợ rõ ràng, không dựa vào regex phỏng đoán.
- Không đưa raw hash vào log, báo cáo hoặc công cụ có truy cập rộng. Nếu dùng trong môi trường thật, đặt giới hạn đọc và truy cập dữ liệu nghiêm ngặt.

## 9. Báo cáo kiểm kê có thể tổng hợp mà không lộ hash

Giả sử một pipeline nội bộ đã xác định metadata bằng parser được kiểm thử và lưu trong bảng tạm được cấp phép, với các trường logic:

```text
credential_audit (
    internal_id,
    scheme,
    confidence,
    cost_profile,
    salt_present,
    salt_length_bytes,
    is_current,
    created_at
)
```

Một báo cáo SQL (minh họa theo cú pháp PostgreSQL) có thể đếm theo nhóm thay vì xuất raw credential:

```sql
SELECT
    scheme,
    confidence,
    cost_profile,
    salt_present,
    COUNT(*) AS record_count
FROM credential_audit
WHERE is_current = TRUE
GROUP BY scheme, confidence, cost_profile, salt_present
ORDER BY record_count DESC;
```

**Lưu ý:** đây là bảng giả định phục vụ kiểm kê, **không phải một bảng đã tồn tại** trong hệ thống. Không tự tạo hoặc ghi ra DB production khi chưa được cho phép. Các trường `scheme` và `cost_profile` phải được xây từ bằng chứng parser/metadata, **không chỉ từ regex**.

Thống kê thêm tỷ lệ chưa xác định, bản ghi lỗi parse, salt thiếu và nhóm cost thấp theo **chính sách thuật toán cụ thể**. Không trộn mọi loại cost thành một thang số chung: `bcrypt cost=12` và `Argon2id t=3` không thể so như hai số cùng đơn vị.

Có thể phân nhóm theo thời gian tạo để xem tỷ lệ scheme cũ giảm sau khi rollout. Tránh xuất thống kê ở nhóm quá nhỏ nếu nó cho phép suy ngược tới một cá nhân hoặc tài khoản nhạy cảm.

## 10. Phân loại mức độ ưu tiên xử lý

| Nhóm kết quả | Nhận định an ninh | Phương án phù hợp |
|---|---|---|
| Xác nhận lưu **mật khẩu rõ hoặc mã hóa đảo ngược** | Bí mật có thể bị lộ trực tiếp khi dữ liệu/khóa bị đánh cắp | Ưu tiên xử lý sự cố và chuyển sang password hashing đúng loại |
| Xác nhận **MD5/SHA-1/SHA-2 thuần không salt** cho password | Dò đoán offline rất rẻ, dùng lại tính toán trên nhiều bản ghi | Ưu tiên nâng cấp/reset và giảm rủi ro truy cập DB |
| Fast hash có salt riêng, hoặc LDAP `{SSHA}` | Có salt nhưng vẫn thiếu work factor phù hợp | Chuyển sang password KDF được quản lý và kiểm tra cấu hình |
| DES-crypt, MD5-crypt, scheme lịch sử | Mức bảo vệ không đáp ứng mục tiêu thiết kế mới; có thể có rủi ro tương thích | Chỉ giữ verifier legacy có kiểm soát trong thời gian di trú |
| bcrypt/PBKDF2/scrypt/Argon2id **cost thấp** | Hợp lệ về mặt định dạng nhưng chưa đạt chính sách | Benchmark cost mới, rehash có kiểm soát |
| Định dạng **mơ hồ** hoặc không có metadata | Không thể chọn verifier an toàn hay xác nhận mức bảo vệ | Điều tra nguồn, schema và luồng tạo; có thể cần reset |
| KDF được hỗ trợ, salt riêng, cost phù hợp | Có cơ sở bảo vệ tốt hơn trước offline guessing | Tiếp tục quản lý cost, truy cập DB, MFA/passkey và rà soát |

Đây là **khung ưu tiên**, không phải thang điểm rủi ro tuyệt đối. Một hệ thống đã bị lấy cắp dữ liệu có thể cần đổi mật khẩu và thu hồi phiên ngay, dù các bản ghi mang prefix hiện đại.

### Khác biệt giữa mật khẩu yếu và định dạng yếu

- Mật khẩu có entropy thấp là vấn đề **lựa chọn của người dùng**.
- Định dạng hash yếu là vấn đề **chi phí và cách lưu/xác minh**.
- Cả hai có thể xuất hiện đồng thời; tăng cost làm chậm đoán ngoại tuyến, nhưng không tự tạo mật khẩu mới khó đoán.
- Khi nghi mật khẩu đã lộ, chỉ rehash **cùng mật khẩu cũ** không giải quyết rủi ro sử dụng lại mật khẩu đó ở luồng đăng nhập.

## 11. Di trú từ định dạng yếu sang password KDF mới

Một quy trình di trú an toàn phải tính đến việc **không thể suy ra mật khẩu gốc từ password hash đã lưu**, kể cả khi scheme cũ yếu. Không có một phép chuyển đổi tổng quát từ `MD5(password)` thành `Argon2id(password)` mà không biết mật khẩu đầu vào.

### 11.1. Từ verify legacy đến hash mới

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Auth service
    participant DB as Kho credential
    participant KDF as Bộ verify được cho phép

    U->>A: Đăng nhập với mật khẩu
    A->>A: Anti-abuse và kiểm tra đầu vào
    A->>DB: Đọc credential cùng scheme/version
    DB-->>A: Metadata + hash cũ
    A->>A: Chọn verifier theo metadata đã tin cậy
    A->>KDF: Verify bằng đúng thuật toán cũ
    KDF-->>A: Kết quả xác minh
    alt Khớp và đủ điều kiện tiếp tục
        A->>A: Kiểm tra MFA, rủi ro, trạng thái tài khoản
        opt Bản ghi cần nâng cấp
            A->>KDF: Hash mật khẩu vừa nhập bằng KDF mới + salt mới
            KDF-->>A: Chuỗi hash mới
            A->>DB: Cập nhật có điều kiện
        end
        A-->>U: Cấp phiên sau khi xác thực đầy đủ
    else Không khớp hoặc scheme không tin cậy
        A-->>U: Phản hồi an toàn / luồng reset phù hợp
    end
```

Các điều kiện quan trọng:

1. **Scheme phải được xác định đáng tin cậy**, không đoán chỉ bằng độ dài hash.
2. Chỉ giữ những verifier legacy **thực sự cần thiết** cho một giai đoạn chuyển tiếp, có thời hạn loại bỏ.
3. Khi xác minh thành công, tạo **hash mới từ mật khẩu người dùng vừa nhập**, với salt mới và cost hiện hành.
4. Dùng cập nhật có điều kiện (ví dụ so sánh version/hash cũ) để không ghi đè mật khẩu vừa được thay đổi ở phiên khác.
5. Nếu legacy verifier có hành vi bất thường (ví dụ cắt ngầm bcrypt >72 byte), **không coi những byte chưa được xác minh là đáng tin**; cần quy trình step-up/đặt mật khẩu mới phù hợp.
6. Với tài khoản không hoạt động lâu hoặc scheme không thể verify an toàn, yêu cầu **đặt lại mật khẩu** theo luồng xác minh danh tính.
7. Theo dõi tỷ lệ di trú và lỗi nhưng không log mật khẩu/hash đầy đủ.

**Không làm:** tính `Argon2id(old_hash)` rồi coi là hash từ mật khẩu ban đầu. Bọc digest cũ có thể là một biện pháp chuyển tiếp trong một số thiết kế được đánh giá riêng, nhưng **không tương đương với di trú đúng nghĩa** và không xóa rủi ro từ bản dump cũ.

### 11.2. Không tạo đường hạ cấp tự động

Một lỗi bảo mật là: “Thử Argon2id không khớp thì thử tiếp MD5/SHA-1/NTLM cho cùng tài khoản”. Nếu ứng dụng cho phép nhiều verifier dựa trên chuỗi người dùng đưa vào hoặc tự đoán format, nó có thể tạo đường hạ cấp ngoài ý muốn, gây mơ hồ thuật toán và khó kiểm soát.

Chỉ sử dụng **một scheme xác định theo metadata đáng tin** của bản ghi ở mỗi lần verify. Việc chuyển sang scheme khác phải là một **thay đổi dữ liệu có kiểm soát** sau khi xác thực thành công hoặc đặt lại mật khẩu hợp lệ.

Nếu một hash sai định dạng hoặc có cost quá lớn để verify an toàn, phản hồi là lỗi/đường phục hồi kiểm soát — **không tự bỏ cost check hoặc thử thuật toán yếu hơn**.

### 11.3. Rollout, canary và rollback

Trước khi rollout:

- Tất cả instance cần hỗ trợ **verify hash mới** được tạo trong quá trình canary.
- Tham số Argon2id/scrypt/bcrypt/PBKDF2 mới cần benchmark trên phần cứng thực.
- Có giới hạn số KDF đang chạy đồng thời, queue có hạn và chống lạm dụng trước hash.
- Đã có quy trình khôi phục tài khoản khi legacy hash không xác minh được.
- Đã xác định thời điểm **ngừng tạo** scheme cũ và tiêu chí ngừng hỗ trợ verifier cũ.

Rollback code không làm các hash đã nâng cấp quay về scheme trước đó. Nếu rollback về phiên bản không biết verify hash mới, người dùng có thể bị khóa đăng nhập.

### 11.4. Khi kho dữ liệu đã bị lộ

Nếu có bằng chứng password hash đã bị đánh cắp, xử lý như một sự cố thực tế, không chỉ là bài toán nâng cấp thuật toán: điều tra nguồn truy cập, bảo vệ DB và backup, đánh giá tài khoản bị ảnh hưởng, yêu cầu đổi mật khẩu khi cần, thu hồi phiên đáng ngờ và tăng cường MFA/passkey. **Nâng cấp hash hiện tại không làm bản sao hash cũ mà kẻ tấn công đang giữ trở nên khó đoán hơn.**

## 12. Bài thực hành: kiểm kê hỗn hợp sau nhiều đợt nâng cấp

Một ứng dụng nội bộ được chuyển qua nhiều nền tảng có kho credential như sau (số liệu **giả định**):

| Nhóm bản ghi | Số lượng | Thông tin sẵn có | Bước điều tra |
|---|---:|---|---|
| Nhóm A | 12.000 | 32 ký tự hex, không có trường scheme | **Chưa xác định**: có thể MD5, NT hash hoặc dữ liệu khác |
| Nhóm B | 18.000 | Prefix `{SSHA}`, đã xác nhận từ máy chủ LDAP cũ | Legacy salted SHA-1; lên kế hoạch chuyển verifier |
| Nhóm C | 24.000 | Prefix `$2b$`, cost khác nhau | Phân tích phân bố cost, thư viện và input policy |
| Nhóm D | 36.000 | Argon2id PHC, có m/t/p | Đánh giá cost, salt, thư viện và khả năng phục vụ |
| Nhóm E | 10.000 | Trường `scheme=scrypt`, N/r/p nằm ở cột riêng | Kiểm tra profile, source version và giới hạn RAM |

### Bài toán đặt ra

Đội vận hành muốn đưa tất cả sang một scheme được phê duyệt. **Không nên** chạy đồng loạt một chương trình “đoán loại hash bằng độ dài rồi chuyển hash bằng cách hash lại digest”.

Hướng triển khai hợp lý:

1. **Nhóm A:** truy nguyên dữ liệu từ ứng dụng tạo hash; nếu không khôi phục được metadata đáng tin, chuẩn bị reset mật khẩu an toàn thay vì thử hàng loạt verifier suy đoán.
2. **Nhóm B:** chỉ giữ verifier LDAP legacy trong thời gian chuyển đổi có giới hạn; sau xác minh hợp lệ, nâng cấp sang KDF mới.
3. **Nhóm C:** không xem bcrypt mặc nhiên đủ mạnh; xem cost, phiên bản và khả năng cắt đầu vào, sau đó nâng cấp theo chính sách.
4. **Nhóm D:** dùng thư viện Argon2id để đọc tham số, benchmark chi phí và rehash bản ghi cần nâng cấp; giữ khả năng verify hash cũ.
5. **Nhóm E:** lưu đúng N/r/p và giới hạn memory; kiểm tra nhiều tác vụ scrypt đồng thời để tránh OOM.

**Kết quả mong muốn:** báo cáo dạng số lượng theo scheme, confidence, cost profile, salt status và kế hoạch xử lý — **không chứa raw hash hoặc mật khẩu**. Sau mỗi giai đoạn, kiểm tra giảm số hash legacy, tỷ lệ reset, lỗi verify, thời gian đăng nhập và tải KDF.

## 13. Những nhận định sai thường gặp

| Nhận định sai | Điều cần hiểu đúng |
|---|---|
| “32 hex chắc chắn là MD5” | Cùng độ dài có thể là NT hash, token hoặc dữ liệu khác |
| “SHA-512 dài hơn nên là cách lưu mật khẩu an toàn hơn SHA-256” | Hai hàm đều tính nhanh; độ dài digest không thay thế password KDF |
| “Có salt tức đã chống được brute force” | Salt cản bảng tính sẵn/tái sử dụng giữa bản ghi, không làm mỗi lần thử đắt hơn |
| “`$6$` là SHA-512 thuần” | Thường là sha512-crypt với salt/vòng lặp và định dạng riêng |
| “`$2b$` nghĩa là không cần rà soát” | Bcrypt có cost, thư viện và giới hạn đầu vào cần kiểm tra |
| “`$argon2id$` luôn đủ mạnh” | Cần đánh giá m/t/p, salt, phiên bản và tài nguyên server |
| “PBKDF2 hoặc scrypt luôn có một prefix chuẩn duy nhất” | Cách serialize phụ thuộc framework/API và có thể nằm ở nhiều cột |
| “Regex nhận diện được prefix thì verifier có thể tin luôn” | Regex chỉ gợi ý cấu trúc, parser và metadata mới quyết định |
| “Hash thêm digest cũ tức đã di trú đầy đủ” | Muốn hash từ mật khẩu thật phải có đầu vào hợp lệ hoặc reset |
| “Cost càng cao càng tốt, không có tác dụng phụ” | KDF đắt có thể gây quá tải CPU/RAM nếu thiếu hạn mức và benchmark |
| “Đổi scheme hôm nay sửa được một DB dump đã lộ từ tháng trước” | Bản dump cũ vẫn có hash/cost cũ và cần xử lý sự cố riêng |

## 14. Checklist kiểm toán và câu hỏi tự kiểm tra

**Checklist:**

- [ ] Đã xác định nguồn dữ liệu và đường xác minh mật khẩu thực sự, không nhầm token hash với password hash.
- [ ] Chỉ truy cập dữ liệu credential trong phạm vi được cấp phép; không xuất raw hash vào log/dashboard/chat.
- [ ] Nhãn scheme có mức tin cậy: xác định, có khả năng hoặc chưa xác định.
- [ ] Không kết luận thuật toán chỉ bằng độ dài 32/40/64/128 hex.
- [ ] Đã nhận diện các dấu hiệu LDAP, Unix crypt, PostgreSQL MD5, bcrypt, Argon2id và định dạng framework riêng.
- [ ] Đã kiểm tra salt, work factor, phiên bản, giới hạn đầu vào và độ dài metadata.
- [ ] Có danh sách verifier legacy **được phép** và chính sách ngừng hỗ trợ, không thử fallback tùy ý.
- [ ] Có kế hoạch rehash từ mật khẩu hợp lệ, cập nhật có điều kiện và reset an toàn khi không thể verify.
- [ ] Các thuật toán mới được benchmark trên phần cứng thực, có giới hạn tài nguyên và anti-abuse.
- [ ] Có MFA/passkey, kiểm tra mật khẩu yếu/bị lộ và chính sách ứng phó khi kho hash bị xâm phạm.
- [ ] Canary/rollback bảo đảm mọi instance có thể verify hash đã tạo bằng scheme mới.
- [ ] Báo cáo theo số liệu tổng hợp, kiểm tra tiến độ giảm hash legacy qua từng giai đoạn.

**Câu hỏi tự kiểm tra:**

1. Vì sao 32 ký tự hex không đủ để xác định một bản ghi là MD5?
2. Salt trong LDAP `{SSHA}` giúp điều gì, và vì sao vẫn không thay thế password KDF có cost?
3. Khác biệt giữa `SHA512(password)` và một chuỗi Unix `$6$...` là gì?
4. Vì sao bcrypt `$2b$` với cost quá thấp vẫn cần được nâng cấp?
5. Phải xác minh những trường nào trong Argon2id PHC trước khi kết luận bản ghi được cấu hình phù hợp?
6. Tại sao không được dùng regex gợi ý scheme làm bộ chọn verifier trực tiếp cho request đăng nhập?
7. Nếu một ứng dụng chỉ còn 32 ký tự hex và không có metadata về nguồn tạo, có những cách xử lý an toàn nào?
8. Vì sao tăng cost không thay đổi một bản sao DB đã bị đánh cắp trước đó?
9. Khi chuyển sang Argon2id, vì sao cần giữ khả năng verify bcrypt/scrypt/PBKDF2 legacy đã được phê duyệt?
10. Vì sao cơ chế “thử verifier yếu hơn khi verifier mạnh thất bại” là nguy hiểm?
11. Salt cố định có cùng hiệu quả với salt ngẫu nhiên riêng cho từng bản ghi không?
12. Đâu là khác biệt giữa **định dạng yếu**, **mật khẩu dễ đoán** và **luồng đăng nhập thiếu bảo vệ**?

**Ghi nhớ:** nhận diện định dạng hash yếu là công việc kết hợp **bằng chứng về nguồn dữ liệu, parser đáng tin, salt, chi phí KDF, phiên bản và hành vi ứng dụng**. Prefix và độ dài chuỗi chỉ là tín hiệu ban đầu, không phải bằng chứng tuyệt đối. Khi có scheme lỗi thời, hãy xây dựng đường di trú rõ ràng: **verify legacy an toàn → hash mới từ mật khẩu hợp lệ với salt và cost phù hợp**, hoặc đặt lại mật khẩu nếu không thể xác minh; đồng thời bảo vệ dữ liệu credential và luồng đăng nhập bằng nhiều lớp.
