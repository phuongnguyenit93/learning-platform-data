# Chuỗi tự chế: vì sao không nên tự ghép thuật toán để lưu mật khẩu?

## 1. Vấn đề: một chuỗi xử lý dài không đồng nghĩa với mật khẩu được bảo vệ tốt

Trong một dự án cũ, nhóm phát triển phát hiện đoạn mã dùng để lưu mật khẩu:

```text
digest = SHA256(MD5(password) || salt)
digest = SHA256(digest)
digest = SHA256(digest)
...
Lưu digest vào database.
```

Người viết mã giải thích: «Chúng ta đã kết hợp nhiều thuật toán và băm rất nhiều lần. Như vậy chắc chắn an toàn hơn chỉ dùng một hash». Đây là một **chuỗi tự chế** (*home-grown hashing scheme*): lập trình viên tự ghép các phép băm, nối chuỗi, biến đổi encoding hoặc thêm vòng lặp mà không sử dụng một thiết kế password hashing đã được đánh giá rộng rãi.

Vấn đề không phải là mọi phép tính trong chuỗi đều sai về toán học. Vấn đề là **không có cơ sở đáng tin cậy để kết luận chuỗi đó bảo vệ tốt trước việc dò đoán mật khẩu ngoại tuyến**, nhất là khi cách tạo salt, chi phí CPU/RAM, định dạng đầu vào và lộ trình nâng cấp không được thiết kế, kiểm thử và duy trì đúng.

Trong chương **Thuật toán lỗi thời** của mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, bài học “Chuỗi tự chế” tập trung vào:

1. Nhận diện các mô hình tự ghép hash/KDF thường gặp trong hệ thống cũ.
2. Phân biệt **hash nhanh**, **mã hóa có thể giải mã** và **password hashing có work factor**.
3. Phân tích vì sao thêm nhiều lớp hash, salt cố định hoặc pepper hardcode không đủ.
4. Chọn thuật toán thay thế như **Argon2id, scrypt, bcrypt hoặc PBKDF2** với salt và cost phù hợp.
5. Xây kế hoạch **xác minh hash cũ, nâng cấp sau đăng nhập hợp lệ**, bảo vệ người dùng trong quá trình chuyển đổi.

**Thông điệp chính:** không tự chế công thức mật khẩu chỉ vì nó có nhiều bước hoặc trông khó hiểu. Hãy dùng API password hashing đã được kiểm chứng, lưu metadata đầy đủ và đo chi phí trên hạ tầng thực tế.

## 2. “Chuỗi tự chế” gồm những dạng nào?

Một chuỗi tự chế không nhất thiết chỉ có một phép `SHA256`. Nó có thể là tổ hợp của nhiều bước hợp lệ riêng lẻ nhưng không có phân tích bảo mật tổng thể.

| Ví dụ khái niệm | Điều người viết kỳ vọng | Vấn đề cần kiểm tra |
| --- | --- | --- |
| `MD5(password)` hoặc `SHA1(password)` | Có hash là đã an toàn | Hash nhanh, không work factor chuyên cho mật khẩu; MD5/SHA-1 còn lỗi thời cho nhiều mục đích mật mã |
| `SHA256(SHA256(password))` | Băm hai lần chắc chắn mạnh hơn | Hai phép SHA-256 vẫn tính rất nhanh, không có salt riêng |
| `SHA256^1000(password)` | Nhiều vòng lặp chống brute force | Chi phí có tăng nhưng công thức tự chế, dễ thiếu salt/metadata và không memory-hard |
| `SHA256(MD5(password) || salt)` | Ghép hai thuật toán tốt hơn dùng một | Lớp hash nhanh bên trong không tạo ra password hashing được chuẩn hóa |
| `SHA256(global_salt || password)` | Có salt bí mật chung là đủ | Salt cố định không độc lập từng hash; không có work factor |
| `Base64(SHA256(password))` | Mã hóa đầu ra thêm một lớp | Base64 chỉ là biểu diễn dữ liệu, không thêm công việc mật mã đáng kể |
| `Encrypt(password, shared_key)` để đối chiếu khi login | Có thể giải mã để gửi lại mật khẩu | Khóa giải mã bị lộ có thể làm lộ mật khẩu gốc; không đúng mục tiêu password hashing |
| `SHA256(email || password || "secret")` | Gắn danh tính và chuỗi bí mật chống dò đoán | Email dễ đoán, literal secret thường bị lộ cùng code; xử lý input có thể nhập nhằng |
| `SHA256(salt || bcrypt(password))` | Chồng thêm thuật toán để chắc chắn hơn | Dễ phá tương thích, tăng độ phức tạp, có thể lưu nhầm intermediate và bỏ qua bảo vệ dự kiến |

Ký hiệu `SHA256^1000(password)` trong bảng có nghĩa áp dụng SHA-256 lặp lại 1.000 lần. Đây là **ví dụ phản diện để phân tích**, không phải công thức được khuyến nghị. Kết quả bảo mật còn phụ thuộc nhiều chi tiết bị ẩn trong mô tả một dòng, chẳng hạn salt xuất hiện ở đâu, định dạng byte, số vòng và cách kiểm tra.

### Một câu hỏi hữu ích khi đọc mã legacy

Thay vì hỏi «đã băm mấy lớp?», hãy hỏi:

> Nếu database gồm salt, tham số và hash bị sao chép, một kẻ tấn công có thể kiểm tra được bao nhiêu mật khẩu ứng viên mỗi giây với phần cứng của họ?

Không phải mọi hệ thống đều có thể biết chính xác năng lực phần cứng của kẻ tấn công. Nhưng câu hỏi này đưa việc đánh giá về **chi phí dò đoán ngoại tuyến**, thay vì nhầm tính bí mật của công thức với độ an toàn.

## 3. Vì sao thêm một hoặc nhiều lớp hash nhanh chưa đủ?

### 3.1. Hàm hash mật mã thông thường được thiết kế để chạy nhanh

SHA-256 phù hợp cho nhiều mục đích như tính toàn vẹn, thành phần của HMAC và các giao thức mật mã, nhưng **SHA-256 đơn lẻ không được thiết kế để làm chậm việc thử mật khẩu do con người chọn**. Kẻ tấn công có bản sao hash có thể tính SHA-256 hàng loạt trên thiết bị của họ.

Nếu tính `SHA256` một nghìn lần, chi phí lý thuyết tăng so với một lần, nhưng:

- Thiết kế vẫn không có yêu cầu bộ nhớ lớn như **Argon2id/scrypt**.
- Một số phần của mã tự viết có thể được tối ưu hóa hoặc song song hóa mạnh trên phần cứng chuyên dụng.
- Lập trình viên phải tự quyết định số vòng, cách đặt salt, cách mã hóa dữ liệu và cách nâng cấp định dạng; các lỗi này rất thường không lộ ra trong unit test đăng nhập thông thường.
- Có thể tồn tại một đường xử lý cũ hoặc biến thể hỗ trợ «tương thích» với cost thấp hơn, trở thành mục tiêu tấn công dễ hơn.

Điều này **không có nghĩa một nghìn lần SHA-256 tốn chi phí y hệt một lần**. Chi phí có thể tăng; vấn đề là đó không phải cách được khuyến nghị để thiết kế một password KDF mạnh, dễ bảo trì và dễ đánh giá.

### 3.2. Ghép MD5, SHA-1, SHA-256 không tự chữa điểm yếu

Nếu đầu vào là mật khẩu yếu `123456`, kẻ tấn công biết công thức vẫn có thể đưa `123456` qua đúng chuỗi tính toán rồi đối chiếu với hash mục tiêu. Họ không cần phát hiện collision của SHA-256 hay giải mật mã để đoán ra một mật khẩu phổ biến.

MD5 và SHA-1 có những vấn đề đã biết về **collision resistance** trong các mục đích sử dụng nhất định. Nhưng lý do chính để **không dùng chúng làm password hashing trực tiếp** còn là: chúng là các hash nhanh, không cung cấp work factor và salt chuẩn theo thiết kế password hashing.

Một hệ thống dùng `SHA256(MD5(password))` có thể khiến người bảo trì khó xác định chính xác điều gì đang được bảo vệ, nhưng **không biến mật khẩu do người dùng chọn thành đầu vào ngẫu nhiên có entropy cao**.

### 3.3. Collision và password guessing là hai bài toán khác nhau

- **Collision:** tìm *bất kỳ hai đầu vào khác nhau* cho cùng hash.
- **Preimage mục tiêu:** với một hash đã biết, tìm *một đầu vào* cho ra hash đó.
- **Password guessing:** thử danh sách mật khẩu ứng viên theo xác suất chúng được người dùng chọn, đối chiếu với hash tài khoản mục tiêu.

Kẻ tấn công chiếm database không cần tìm một collision ngẫu nhiên giữa hai chuỗi bất kỳ. Họ cần một mật khẩu được hệ thống chấp nhận cho tài khoản cụ thể. Vì vậy ngay cả một hàm có tính chống collision tốt cũng có thể **không thích hợp để lưu mật khẩu** nếu nó cho phép thử ứng viên quá nhanh.

## 4. Salt trong chuỗi tự chế: có còn tác dụng không?

**Salt** là dữ liệu ngẫu nhiên riêng cho mỗi lần tạo password hash, thường được sinh bằng CSPRNG và được lưu cùng hash. Nó giúp hai tài khoản có cùng mật khẩu **thường** có hash khác nhau, đồng thời giảm khả năng dùng lại bảng hash tính sẵn giữa các bản ghi.

Một số lỗi salt thường gặp:

| Mẫu triển khai | Vấn đề |
| --- | --- |
| Không dùng salt | Dễ thấy các mật khẩu trùng; cùng một ứng viên cho cùng digest trên nhiều tài khoản |
| Một salt cố định cho toàn bộ dịch vụ | Vẫn lộ dấu hiệu trùng mật khẩu, dễ dùng lại công việc tính toán giữa các bản ghi |
| Lấy username/email làm salt | Dễ đoán, có thể đổi và không phải chuỗi ngẫu nhiên độc lập |
| Sinh salt bằng hàm random không phù hợp mật mã | Có thể bị dự đoán hoặc va chạm nhiều hơn mong muốn |
| Có salt nhưng dùng `SHA256(salt || password)` | Chống một số hình thức tính sẵn, nhưng **mỗi phép thử vẫn nhanh** |
| Tự nối salt vào chuỗi không có format/length rõ | Có nguy cơ nhập nhằng dữ liệu, lỗi encoding, không kiểm thử đủ trường hợp |

**Salt không phải secret.** Nếu database bị lộ, hãy giả định kẻ tấn công cũng có salt. Độ an toàn vẫn phải phụ thuộc vào mật khẩu khó đoán và một password KDF có **work factor** phù hợp.

### Pepper không cứu một chuỗi tự chế bằng cách “giấu công thức”

**Pepper** là khóa bí mật tùy chọn được giữ **ngoài database** và tham gia tạo/kiểm tra verifier. Nó có thể làm giảm thiệt hại khi *chỉ* bản sao database bị lộ mà secret chưa bị lộ. Tuy nhiên:

- Pepper cần được quản lý qua secret manager/KMS/HSM và có phương án xoay vòng/mất khóa.
- Hardcode pepper trong source hoặc đưa nó vào backup chung với database làm mất lợi ích phân tách.
- Nếu pepper bị lộ, hệ thống vẫn cần thuật toán password hashing mạnh, salt riêng và mật khẩu khó đoán.
- Không nên tự ghép `SHA256(password || pepper)` hoặc `SHA256(pepper || password)` rồi coi đó là cơ chế keyed MAC đã được kiểm chứng. Khi cần biến đổi có khóa, sử dụng thiết kế HMAC và password KDF phù hợp, được đánh giá rõ ràng.

Một quy tắc thiết kế tốt là **không thêm pepper cho mục đích che giấu rằng đang dùng KDF yếu**.

## 5. Work factor, memory hardness và lý do dùng thuật toán chuẩn

Password hashing chuyên dụng có mục tiêu làm **mỗi lần kiểm tra một mật khẩu ứng viên** tốn tài nguyên. Khác biệt chính giữa các lựa chọn:

| Thuật toán | Salt riêng | Điều chỉnh chi phí | Bản chất |
| --- | --- | --- | --- |
| **Argon2id** | Có | `m` (RAM), `t` (passes), `p` (lanes) | *Memory-hard*, thường ưu tiên cho hệ thống mới |
| **scrypt** | Có | `N`, `r`, `p` | *Memory-hard*, tăng nhu cầu CPU/RAM |
| **bcrypt** | Có | `cost`, công việc tăng theo lũy thừa của 2 | Phổ biến ở hệ thống hiện có; lưu ý giới hạn đầu vào thường là 72 byte |
| **PBKDF2-HMAC** | Có | `iterations` | Password-based KDF chuẩn, tăng CPU; không memory-hard |
| **SHA-256 lặp tự viết** | Tùy lập trình viên | Số vòng tự chọn | Không phải giải pháp được khuyến nghị cho hệ thống mới |
| **MD5/SHA-1 hoặc SHA-256 đơn lẻ** | Thường không, hoặc tự nối salt | Không có work factor password hashing chuẩn | Không dùng trực tiếp để lưu mật khẩu |

Ưu điểm của thư viện password hashing được duy trì không chỉ là thuật toán:

1. Tạo **salt ngẫu nhiên** đúng cách.
2. Lưu **tên thuật toán, phiên bản, tham số và salt** trong định dạng dễ xác minh.
3. Hỗ trợ **verify** không đòi hỏi phải giải mã mật khẩu.
4. Hỗ trợ **xác định cần rehash** khi tham số đã cũ.
5. Có thiết kế được phân tích và tài liệu giới hạn rõ ràng hơn các chuỗi tự chế.

Không có nghĩa mọi cấu hình Argon2id/scrypt/bcrypt/PBKDF2 đều tự an toàn. Chi phí quá thấp vẫn tạo rủi ro; chi phí quá cao không kiểm soát có thể gây DoS cho chính máy chủ đăng nhập.

### Vì sao không tự “chế PBKDF2”?

PBKDF2 không chỉ là gọi `HMAC_SHA256(password, salt)` rồi lặp một vòng `for` tùy ý. Nó có **cấu trúc khối, PRF, đếm vòng và XOR các giá trị trung gian** được chuẩn hóa trong RFC 8018. Việc tự tái hiện gần giống nhưng không đúng chuẩn làm hệ thống khó phân tích và không tương thích các thư viện bảo mật khác.

Hãy gọi `hashlib.pbkdf2_hmac()` hoặc API PBKDF2 của thư viện phù hợp thay vì tự viết vòng HMAC. Nếu không có ràng buộc cụ thể phải dùng PBKDF2, hãy cân nhắc lựa chọn memory-hard như Argon2id.

## 6. Khi chuỗi tự chế gây ra lỗi tương thích và bảo mật

### 6.1. Thứ tự phép toán và biểu diễn dữ liệu không rõ ràng

Hai công thức này **không tương đương**:

```text
SHA256(salt || password)
SHA256(password || salt)
```

Tương tự, nối chuỗi ký tự trước khi chuyển UTF-8 khác với nối các byte đã được chuẩn hóa. Một ứng dụng cũ có thể tự động `trim()`, chuyển chữ hoa sang chữ thường, bỏ dấu tiếng Việt hoặc áp dụng Unicode normalization ở bước tạo hash nhưng không áp dụng ở bước verify.

Ví dụ chuỗi mật khẩu chứa dấu cách đầu/cuối:

```text
Password A = " mot-passphrase"
Password B = "mot-passphrase"
```

Nếu một code path gọi `trim()` còn code path khác không gọi, người dùng có thể đăng nhập bằng hai chuỗi khác nhau hoặc không đăng nhập được sau khi cập nhật ứng dụng.

**Không tự ý “sửa” quy tắc input của hash lịch sử** trước khi có kế hoạch tương thích. Tại thời điểm nâng cấp, phải verify đúng cách lịch sử đã tạo hash; sau khi mật khẩu được xác minh hợp lệ, mới có thể tạo hash mới theo chính sách hiện tại.

### 6.2. Truncation, byte NUL và password pre-hashing

Đặc biệt với **bcrypt truyền thống**, nhiều triển khai chỉ xử lý tối đa **72 byte** mật khẩu. Những hệ thống tự chế có thể gặp rủi ro khi:

- Cắt chuỗi người dùng trước hash mà không báo lỗi.
- Đưa kết quả nhị phân của một hash khác vào API bcrypt có quy tắc xử lý byte NUL không tương thích giữa các phiên bản/thư viện cũ.
- Dùng `bcrypt(SHA256(password))` với đầu ra đã chuẩn hóa dưới dạng hex hoặc Base64 mà không đánh giá cách tiền xử lý và tính riêng biệt của mục đích sử dụng.
- Chuyển từ thư viện âm thầm cắt 72 byte sang thư viện từ chối đầu vào dài, khiến mật khẩu cũ từng hợp lệ không còn được chấp nhận.

Một vấn đề đáng chú ý ở cách **pre-hash mật khẩu bằng hash nhanh rồi mới bcrypt** là: nếu kết quả hash trung gian có thể được biết từ nơi khác, kẻ tấn công có thể thử **trực tiếp đầu vào trung gian đó** trên verifier bcrypt mà không cần biết mật khẩu gốc. Rủi ro này thường được thảo luận dưới tên *password shucking* trong các thiết kế pre-hashing không có khóa.

Không phải mọi dạng pre-hashing đều bị cấm trong mọi kiến trúc, nhưng đây **không nên là công thức tự phát**. Nếu cần giải quyết giới hạn input của bcrypt, hãy ưu tiên chuyển sang password hashing có hỗ trợ đầu vào phù hợp, hoặc sử dụng một thiết kế tiền xử lý có khóa được đánh giá và quản lý secret rõ ràng.

### 6.3. So sánh verifier bằng thao tác tự viết

Đừng viết một vòng lặp dừng tại byte khác đầu tiên để so sánh hash. Khi sử dụng API KDF tạo ra byte, thư viện thường cung cấp cách **so sánh có tính đến timing** như `hmac.compare_digest()` của Python. Tuy nhiên, so sánh an toàn không đủ nếu API đăng nhập còn lộ tài khoản tồn tại hay không qua thông báo, trạng thái hoặc độ trễ lớn khác biệt.

Điều quan trọng là **dùng API verify của thư viện password hashing khi có thể**, hạn chế tự xử lý kết quả thô và bảo vệ toàn bộ luồng xác thực.

## 7. Phân tích rủi ro khi phát hiện công thức tự chế trong hệ thống thật

Trước khi thay mã legacy, cần xác định chính xác những gì đã được triển khai. Không chỉ đọc một hàm và kết luận mọi tài khoản dùng cùng một công thức: hệ thống lâu năm có thể tồn tại nhiều phiên bản, nền tảng, encoding và tình huống di trú.

### Những thông tin tối thiểu cần thu thập

| Câu hỏi | Vì sao cần biết? |
| --- | --- |
| Tất cả phiên bản thuật toán/chuỗi băm đã được dùng? | Xác minh đúng hash lịch sử, tránh vô tình khóa người dùng |
| Salt được tạo như thế nào, dài bao nhiêu và lưu ở đâu? | Xác định khả năng reuse, dự đoán và thiếu salt |
| Có pepper/secret nào nằm ngoài DB hay bị lưu cùng backup? | Đánh giá ranh giới lộ dữ liệu và khả năng khôi phục |
| Số vòng/hash format có thay đổi qua các đời ứng dụng? | Chọn bộ xác minh tương thích và trần chi phí |
| Mật khẩu xử lý Unicode/encoding/truncation ra sao? | Tránh sự cố đăng nhập sau khi đổi thư viện |
| Có dữ liệu hash bị lộ trong quá khứ? | Quyết định có cần reset mật khẩu hay ứng phó sự cố rộng hơn |
| Tài khoản không đăng nhập dài hạn sẽ được xử lý thế nào? | Không thể chờ rehash qua login mãi mãi |

### Ma trận ưu tiên

| Dấu hiệu | Mức rủi ro thường gặp | Phản ứng phù hợp |
| --- | --- | --- |
| Lưu mật khẩu rõ hoặc mã hóa đảo ngược được để xác minh | Rất cao | Cô lập, đánh giá lộ dữ liệu, chuyển sang hash chuyên dụng; reset khi cần |
| `MD5(password)` / `SHA1(password)` không salt | Rất cao | Ưu tiên chuyển đổi, điều tra sự cố và kế hoạch reset |
| `SHA256(salt || password)` có salt ngẫu nhiên | Vẫn đáng lo ngại | Có cải thiện chống tính sẵn, nhưng offline guessing vẫn nhanh; chuyển password KDF |
| Hash nhanh lặp nhiều lần với tham số tự chế | Không thể dựa vào số vòng để bảo đảm | Đánh giá chi phí, giữ verify legacy có kiểm soát, di trú sang KDF chuẩn |
| KDF chuẩn nhưng cost cũ hoặc salt không độc lập | Phụ thuộc cấu hình và phạm vi | Tăng cost, tạo salt mới qua rehash; cân nhắc chính sách reset |
| Argon2id/scrypt với salt riêng và cost được đo | Tốt hơn trong mô hình lộ DB | Duy trì benchmark, cập nhật cấu hình và phòng vệ đăng nhập |

Không đồng nhất “thuật toán lỗi thời” với “hash đã chắc chắn bị phá”. Đánh giá thực tế phải tính đến **độ khó đoán của mật khẩu, cách lưu salt, khả năng xử lý song song, work factor và các thông tin kẻ tấn công có được**.

## 8. Kế hoạch migration: không làm mất khả năng đăng nhập của người dùng

Nếu ứng dụng đang lưu chuỗi tự chế, **không thể chuyển mọi verifier cũ thành verifier Argon2id của cùng mật khẩu mà không biết mật khẩu người dùng**. Hash được thiết kế một chiều; việc chỉ có hash cũ không cung cấp đầu vào cần thiết để tính hash mới đúng chuẩn.

Một kế hoạch phổ biến là **nâng cấp sau khi verify hợp lệ**:

```mermaid
flowchart TD
    A["Người dùng nhập mật khẩu"] --> B["Đọc thuật toán / format đã lưu"]
    B --> C{"Định dạng nào?"}
    C -->|Legacy| D["Verify bằng công thức lịch sử đã được kiểm tra"]
    C -->|Argon2id hiện tại| E["Verify bằng thư viện Argon2id"]
    D --> F{"Mật khẩu hợp lệ?"}
    E --> F
    F -->|Không| G["Phản hồi chung + rate limit"]
    F -->|Có| H{"Hash cần nâng cấp?"}
    H -->|Có| I["Tạo Argon2id hash từ mật khẩu vừa xác minh"]
    I --> J["Salt mới + tham số hiện tại"]
    J --> K["Cập nhật atomically khi hash cũ chưa đổi"]
    H -->|Không| L["Giữ hash hiện tại"]
    K --> M["Tiếp tục MFA và kiểm soát session"]
    L --> M
```

### Trình tự triển khai

1. **Kiểm kê định dạng legacy** đã được phát hành; định nghĩa rõ identifier và tài liệu công thức. Không đoán thuật toán chỉ từ chiều dài digest nếu nhiều biến thể có thể trùng chiều dài.
2. **Viết bộ xác minh legacy tương thích**, giới hạn chặt input, số vòng và encoding lịch sử. Bộ mã này chỉ để **verify**, không dùng tạo hash cho tài khoản mới.
3. **Chọn thuật toán hiện tại**: ưu tiên Argon2id nếu khả dụng; scrypt là phương án memory-hard khác; bcrypt/PBKDF2 phù hợp khi có yêu cầu tương thích và được cấu hình đúng.
4. **Benchmark** chi phí CPU/RAM và số lần verify đồng thời. Lưu thuật toán, phiên bản, salt và tham số trong hash.
5. **Đăng ký/đổi/reset mới chỉ dùng thuật toán hiện tại**. Sau một lần đăng nhập legacy thành công, tạo hash mới với salt mới và cập nhật có điều kiện để tránh ghi đè thay đổi đồng thời.
6. **Theo dõi số tài khoản legacy còn lại**, theo từng phiên bản. Lên kế hoạch xử lý tài khoản không đăng nhập lâu dài, gồm reset mật khẩu qua kênh đã xác minh khi cần.
7. **Ứng phó nếu hash đã lộ**: chỉ rehash sau đó không làm mất giá trị một mật khẩu đã bị kẻ tấn công biết. Cần đánh giá reset, phiên, MFA, mức độ tái sử dụng mật khẩu và thông báo sự cố.

### Không nên “bọc” hash cũ rồi coi đã migration hoàn tất

Ví dụ:

```text
new_hash = Argon2id(old_sha256_hash, new_salt, new_cost)
```

Cách này có thể làm việc kiểm tra **old_sha256_hash** tốn chi phí hơn trong một số mô hình, nhưng **không tương đương Argon2id(password)**. Nếu giá trị hash cũ từng bị lộ, kẻ tấn công có thể coi **hash cũ là đầu vào có giá trị để kiểm tra**; thuật toán bên ngoài không phục hồi tính bí mật của mật khẩu ban đầu. Đây có thể là biện pháp chuyển tiếp chỉ dưới phân tích đe dọa chặt chẽ, **không phải cách thay thế migration chuẩn**.

## 9. Ví dụ Python: verify legacy có kiểm soát, rồi nâng cấp sang Argon2id

Ví dụ này cố ý mô phỏng một công thức legacy **không nên dùng cho mật khẩu mới**:

```text
legacy_digest = SHA256 lặp 1000 lần, bắt đầu từ salt || UTF8(password)
```

Mục tiêu của ví dụ **không phải hướng dẫn xây chuỗi tự chế**, mà là minh họa việc **đọc một định dạng cũ đã tồn tại**, xác minh đúng một lần, rồi thay bằng Argon2id.

```python
import hashlib
import hmac

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

# Chỉ nhận diện một phiên bản legacy đã kiểm kê chính xác.
LEGACY_ALGORITHM = "legacy_sha256_1000"
LEGACY_ROUNDS = 1000
MAX_PASSWORD_BYTES = 4096

argon2 = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB: 64 MiB, chỉ là ví dụ cần benchmark
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def verify_legacy(stored: dict[str, str], password: str) -> bool:
    """Chỉ dùng để kiểm tra hash lịch sử, không tạo hash mới."""
    if stored.get("algorithm") != LEGACY_ALGORITHM:
        return False

    try:
        password_bytes = password.encode("utf-8")
        if len(password_bytes) > MAX_PASSWORD_BYTES:
            return False

        salt = bytes.fromhex(stored["salt_hex"])
        expected = bytes.fromhex(stored["hash_hex"])
        if len(salt) != 16 or len(expected) != 32:
            return False

        current = salt + password_bytes
        for _ in range(LEGACY_ROUNDS):
            current = hashlib.sha256(current).digest()

        return hmac.compare_digest(current, expected)
    except (KeyError, ValueError, TypeError, UnicodeError):
        return False


def verify_and_propose_upgrade(
    stored: dict[str, str], candidate: str
) -> tuple[bool, dict[str, str] | None]:
    """Trả hash nâng cấp, để tầng database cập nhật an toàn."""
    algorithm = stored.get("algorithm")

    if algorithm == LEGACY_ALGORITHM:
        if not verify_legacy(stored, candidate):
            return False, None
        # Chỉ sau khi mật khẩu legacy được xác minh thành công.
        return True, {
            "algorithm": "argon2id",
            "password_hash": argon2.hash(candidate),
        }

    if algorithm == "argon2id":
        try:
            argon2.verify(stored["password_hash"], candidate)
            if argon2.check_needs_rehash(stored["password_hash"]):
                return True, {
                    "algorithm": "argon2id",
                    "password_hash": argon2.hash(candidate),
                }
            return True, None
        except (KeyError, InvalidHashError, VerificationError):
            return False, None

    # Không âm thầm thử nhiều thuật toán khi metadata không rõ.
    return False, None
```

**Giới hạn của ví dụ:**

- Hàm `verify_legacy` phải **khớp tuyệt đối** với quy tắc mà hệ thống cũ đã phát hành. Nếu thực tế salt ở cuối, dữ liệu bị trim, mật khẩu được chuyển UTF-16, hash dùng chuỗi hex thay vì bytes, hoặc số vòng khác, ví dụ trên sẽ không xác minh được. Không phỏng đoán mà cần xác minh từ đặc tả/hành vi lịch sử đáng tin cậy.
- Dữ liệu lưu cần được parse và giới hạn theo schema đáng tin cậy; không lấy `algorithm`, `salt` hay số vòng tùy ý từ request người dùng.
- Luồng đăng nhập phải triển khai **rate limit**, kiểm soát concurrency, MFA, logging an toàn và thông báo lỗi chung chống liệt kê tài khoản; mã minh họa chỉ giải quyết phép verify và rehash.
- Sau `(True, upgraded_record)`, tầng database phải cập nhật **có điều kiện theo phiên bản/hash cũ** hoặc dùng transaction để không ghi đè một lần đổi mật khẩu đồng thời. Không tạo session trước khi hoàn thành các kiểm tra bảo mật cần thiết.
- Với hệ thống có nhiều định dạng lịch sử, mỗi định dạng cần một bộ xác minh được kiểm thử và hạn sử dụng rõ ràng. Không duy trì logic legacy yếu mãi mãi mà thiếu lộ trình gỡ bỏ.
- Mặc dù có `compare_digest`, an toàn của cả API vẫn cần xem xét khác biệt thời gian, thông báo tài khoản tồn tại và kiểm soát độ trễ của các nhánh.

### Tại sao ví dụ không “sửa” SHA-256 1.000 vòng thành 10.000 vòng?

Nếu đổi số vòng trong code verify mà không đổi hash đã lưu, người dùng hợp lệ sẽ không thể đăng nhập. Nếu chỉ bọc verifier cũ hoặc đổi metadata, bạn không tạo ra một password hash mới đúng từ mật khẩu. Việc chuyển thuật toán nên dựa trên **mật khẩu người dùng vừa cung cấp và đã được xác minh**, hoặc quy trình đặt lại được bảo vệ.

## 10. Đánh giá toàn bộ luồng đăng nhập sau migration

Kể cả khi toàn bộ tài khoản đã dùng Argon2id, hệ thống vẫn cần các lớp bảo vệ khác:

| Giai đoạn | Cần làm | Lỗi dễ gặp |
| --- | --- | --- |
| Đăng ký | Chặn mật khẩu phổ biến/bị lộ, khuyến khích mật khẩu duy nhất, dùng Argon2id/salt/cost hiện tại | Tiếp tục tạo hash legacy vì «tương thích» |
| Đăng nhập | Verify theo định dạng đã lưu, rate limit, lỗi chung, MFA và giám sát | Cho client chọn thuật toán/cost, lộ tài khoản qua mã lỗi |
| Nâng cấp | Chỉ rehash khi verify đúng, tạo salt mới, cập nhật atomically | Ghi đè hash của lần đổi mật khẩu đồng thời |
| Đổi mật khẩu | Xác thực lại khi phù hợp, dùng thuật toán hiện tại | Giữ lại mật khẩu cũ ở log hoặc message queue |
| Quên mật khẩu | Reset token ngẫu nhiên, thời hạn ngắn, một lần, kênh đã xác minh | Cố giải mã mật khẩu hoặc gửi mật khẩu mặc định |
| Sự cố lộ database | Xác định phạm vi hash yếu/lộ, đánh giá reset, phiên và mật khẩu tái sử dụng | Chỉ nâng hash rồi kết luận mật khẩu cũ không còn nguy hiểm |
| Vận hành | Benchmark CPU/RAM, giới hạn số tác vụ KDF đồng thời, theo dõi hash legacy | Cost quá cao gây DoS hoặc tự hạ cost khi quá tải |

### Tình huống: chuỗi ba lớp trong hệ thống học tập

Một nền tảng học tập từ năm trước lưu:

```text
stored = SHA256( SHA1(password) || salt_static )
```

Đội vận hành muốn «tăng an toàn ngay lập tức» bằng cách đổi công thức thành:

```text
stored_new = SHA256( SHA256(stored) )
```

Trước khi đồng ý, hãy kiểm tra:

1. Salt có ngẫu nhiên riêng từng tài khoản không, hay một giá trị cố định?
2. Bước hash cũ có thể bị dò đoán nhanh trên dump không? Tăng thêm hai lớp SHA-256 có thay đổi đáng kể chi phí thử trên phần cứng chuyên dụng không?
3. Nếu kẻ tấn công đã có `stored` cũ, bọc thêm hash có làm họ «mất» giá trị đã thu được không?
4. Vì sao cần xây luồng verify legacy, rehash sang Argon2id sau đăng nhập đúng và reset cho tài khoản không đăng nhập?
5. Nếu đã có dấu hiệu database bị lộ, việc xử lý phiên/MFA và yêu cầu đổi mật khẩu cần được đánh giá ra sao?

**Gợi ý:** chuỗi trên thiếu salt riêng và work factor KDF phù hợp. Việc bọc thêm hash không khắc phục trọn vẹn rủi ro mật khẩu yếu đã bị lộ, cũng không tương đương di chuyển sang password hashing chuẩn. Cần kiểm kê, chuyển tạo hash mới sang Argon2id, verify lịch sử có kiểm soát, tăng khả năng xác thực bổ sung và ứng phó sự cố theo phạm vi thực tế.

## 11. Checklist và câu hỏi tự kiểm tra

### Checklist khi rà soát mã xác thực

- [ ] Không tự ghép MD5/SHA-1/SHA-256 hoặc Base64 thành «thuật toán hash mật khẩu mới».
- [ ] Không coi che giấu công thức hoặc hardcode pepper là rào cản duy nhất.
- [ ] Có salt CSPRNG **riêng từng hash**, không dùng một salt chung hoặc username làm salt.
- [ ] Dùng Argon2id/scrypt/bcrypt/PBKDF2 qua thư viện đáng tin, lưu thuật toán và cost cùng hash.
- [ ] Benchmark CPU/RAM và tải đăng nhập đồng thời; không đặt cost tùy hứng.
- [ ] Không cắt mật khẩu, thay đổi Unicode/encoding hoặc xử lý byte NUL âm thầm.
- [ ] Dữ liệu lịch sử có identifier rõ; bộ verify legacy được giới hạn và có lộ trình bỏ.
- [ ] Rehash sau xác minh hợp lệ; dùng salt mới và cập nhật có điều kiện.
- [ ] Không log mật khẩu, secret pepper, token reset hoặc intermediate nhạy cảm.
- [ ] Có rate limit, MFA, bảo vệ session và reset token an toàn.

### Câu hỏi tự kiểm tra

1. Vì sao `SHA256(SHA256(password))` không phải password hashing thích hợp cho hệ thống mới?
2. Nếu tự lặp SHA-256 10.000 lần, rủi ro thiết kế và vận hành nào vẫn tồn tại?
3. Salt khác pepper như thế nào, và vì sao salt cố định chung không đạt mục tiêu salt riêng?
4. Tại sao kết hợp MD5 và SHA-256 không làm mật khẩu `123456` trở thành bí mật khó đoán?
5. Điều gì có thể xảy ra nếu hệ thống legacy `trim()` mật khẩu còn thư viện mới không trim?
6. Khi nào tiền xử lý bằng hash nhanh trước bcrypt có thể tạo rủi ro *password shucking*?
7. Vì sao không thể chuyển toàn bộ hash legacy thành Argon2id chuẩn chỉ bằng các digest đã lưu?
8. Khi lộ database, tại sao hash mới mạnh hơn không đảo ngược được hậu quả mật khẩu cũ đã bị đoán?
9. Vai trò của salt, work factor, memory hardness, rate limit và MFA khác nhau thế nào?
10. Một chương trình migration cần xử lý tài khoản không đăng nhập trong thời gian dài như thế nào?

**Điểm cần nhớ:** độ dài của chuỗi xử lý và số lượng tên thuật toán không chứng minh hệ thống lưu mật khẩu an toàn. **Chuỗi tự chế** thường bỏ qua một hoặc nhiều yêu cầu quan trọng: salt ngẫu nhiên riêng, chi phí CPU/RAM phù hợp, định dạng versioned, kiểm soát đầu vào và nâng cấp có thể kiểm chứng. Hãy thay bằng **password hashing chuyên dụng**, ưu tiên Argon2id khi phù hợp, giữ xác minh legacy trong thời gian chuyển tiếp có kiểm soát và bảo vệ đầy đủ luồng đăng nhập/khôi phục.

### Tài liệu tham khảo

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — thuật toán lưu mật khẩu, work factor, salt, pepper và chuyển đổi hệ thống cũ.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — bảo vệ luồng xác thực, chống brute force và quản lý phiên.
- MITRE, [CWE-916: Use of Password Hash With Insufficient Computational Effort](https://cwe.mitre.org/data/definitions/916.html) — mô hình điểm yếu do password hash có chi phí thấp.
- IETF, [RFC 9106 — Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106.html) — thiết kế Argon2 và memory hardness.
- IETF, [RFC 8018 — PKCS #5: Password-Based Cryptography Specification Version 2.1](https://www.rfc-editor.org/rfc/rfc8018.html) — PBKDF2 và các tham số dẫn xuất khóa từ mật khẩu.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — hướng dẫn bảo vệ mật khẩu và xác thực.
