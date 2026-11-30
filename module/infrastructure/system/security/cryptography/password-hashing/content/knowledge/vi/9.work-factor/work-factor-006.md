# Chi phí cho đăng nhập: chọn work factor an toàn và khả thi

## 1. Vì sao đăng nhập cần trả một khoản chi phí tính toán?

Khi người dùng đăng nhập bằng mật khẩu, máy chủ phải kiểm tra xem mật khẩu vừa nhập có tương ứng với **password hash** đang lưu hay không. Một hệ thống an toàn **không lưu mật khẩu gốc**; thay vào đó, nó dùng thuật toán chuyên dụng như **Argon2id, scrypt, bcrypt hoặc PBKDF2**, cùng salt ngẫu nhiên và tham số chi phí.

**Work factor** là cách gọi chung cho mức tài nguyên mà thuật toán password hashing yêu cầu để xử lý **một lần tạo hoặc xác minh hash**. Tăng work factor khiến mỗi lần thử đoán mật khẩu đắt hơn đối với kẻ tấn công đã đánh cắp dữ liệu hash; đồng thời, **mỗi lần đăng nhập hợp lệ hoặc sai mật khẩu cũng tốn thêm tài nguyên máy chủ**.

Đây là sự đánh đổi cốt lõi:

- **Work factor quá thấp:** attacker có thể thử rất nhiều mật khẩu ứng viên ngoại tuyến sau khi lấy được bản sao cơ sở dữ liệu.
- **Work factor quá cao:** độ trễ đăng nhập tăng; CPU/RAM bị chiếm lâu, nguy cơ ùn hàng đợi và quá tải khi có lượng lớn yêu cầu.
- **Work factor được hiệu chỉnh:** chi phí của mỗi phép thử đủ lớn trong giới hạn chấp nhận được của hệ thống xác thực và ngân sách tài nguyên.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, lựa chọn work factor cần xem đồng thời ba mục tiêu: bảo vệ trước dò đoán ngoại tuyến, xác minh mật khẩu đúng cách và duy trì luồng đăng nhập hoạt động ổn định. Salt, nâng cấp hash, MFA và kiểm soát đăng nhập phối hợp với work factor, nhưng giải quyết các phần khác nhau của bài toán.

> **Nguyên tắc:** Chi phí tính toán là một phần của chính sách bảo mật **và** một phần của thiết kế hiệu năng. Không chọn tham số chỉ vì một ví dụ trên mạng chạy được hoặc chỉ vì thời gian đăng nhập trên máy phát triển có vẻ nhanh.

## 2. Work factor làm thay đổi điều gì trong một lần đăng nhập?

Một lần đăng nhập có nhiều công đoạn hơn việc so mật khẩu:

1. Nhận kết nối qua TLS, phân tích yêu cầu, kiểm tra kích thước và giới hạn đầu vào.
2. Áp dụng kiểm soát chống lạm dụng, tra cứu người dùng và trạng thái credential.
3. Đọc bản ghi hash gồm thuật toán, salt, tham số và kết quả đã lưu.
4. Chạy **hàm xác minh password hash**, thường là công đoạn có chủ đích tốn CPU hoặc bộ nhớ nhất.
5. Nếu khớp, tiếp tục kiểm tra trạng thái tài khoản, MFA và chính sách rủi ro; nếu hợp lệ mới cấp phiên.
6. Có thể tạo **hash mới** khi cần nâng cấp tham số trong lúc người dùng đăng nhập thành công.

~~~mermaid
flowchart TD
    A["Nhận yêu cầu đăng nhập qua TLS"] --> B["Giới hạn tốc độ và kiểm tra đầu vào"]
    B --> C["Tra cứu trạng thái + password hash"]
    C --> D["KDF.verify: dùng salt và cost đã lưu"]
    D --> E{"Mật khẩu khớp?"}
    E -->|"Không"| F["Ghi nhận thất bại, phản hồi chung"]
    E -->|"Có"| G["Kiểm tra MFA và điều kiện cấp phiên"]
    G --> H{"Hash cần nâng cấp?"}
    H -->|"Có"| I["Tạo hash mới với salt và cost mới"]
    H -->|"Không"| J["Cấp phiên an toàn"]
    I --> J
~~~

Việc xác minh bằng hàm password KDF là **chi phí có chủ đích**, không phải độ trễ do code viết kém. Không tối ưu bằng cách bỏ KDF, thay bằng SHA-256 trực tiếp hoặc cache **mật khẩu gốc**. Ngược lại, các phần như truy vấn thừa, chờ kết nối DB, tạo nhiều session không cần thiết vẫn nên được tối ưu thông thường.

Điểm cần nhớ: lúc xác minh, thư viện phải dùng **salt và tham số nằm trong hash đã lưu**. Không được tự sinh salt mới hoặc dùng cost hiện hành để tính ra một chuỗi hash khác rồi so trực tiếp với chuỗi cũ. Khi thư viện hỗ trợ, hãy gọi API `verify()` của nó.

## 3. Các thuật toán biểu diễn work factor khác nhau

**Work factor** không nhất thiết là một số đơn lẻ. Tùy thuật toán, chi phí có thể đến từ số phép tính, lượng bộ nhớ và khả năng sử dụng nhiều luồng.

| Thuật toán | Tham số quan trọng | Tác động lên phép xác minh | Điểm cần chú ý khi vận hành |
| --- | --- | --- | --- |
| **Argon2id** | `m` (bộ nhớ, thường KiB), `t` (số lượt), `p` (độ song song) | Có thể tốn đáng kể RAM và thời gian; điều chỉnh được các trục chi phí | Tính tổng bộ nhớ khi nhiều đăng nhập đồng thời; tăng `p` thay đổi sử dụng luồng và độ trễ |
| **scrypt** | `N` (chi phí), `r` (kích thước khối), `p` (song song) | Cần CPU và bộ nhớ; với cách triển khai điển hình, bộ nhớ lõi xấp xỉ `128 × N × r` byte, chưa tính overhead | Đặt giới hạn bộ nhớ và kiểm tra tham số đầu vào; `N` thường là lũy thừa của 2 |
| **bcrypt** | `cost`/log-rounds | Lượng công việc tăng theo cấp số mũ, xấp xỉ gấp đôi khi `cost` tăng một đơn vị | Chủ yếu điều chỉnh thời gian tính; nhiều thư viện có giới hạn khoảng **72 byte** đầu vào |
| **PBKDF2** | Số vòng lặp, PRF như HMAC-SHA-256 | Tăng vòng lặp thường làm tăng chi phí CPU gần tuyến tính | Không có đặc tính tốn bộ nhớ như Argon2id/scrypt; cần cập nhật cấu hình theo hướng dẫn hiện hành |

Khi so sánh, **không** thể đặt `bcrypt cost = 12` ngang `Argon2id t = 3` vì chúng là các đại lượng khác nhau. Ngay cả hai máy chạy cùng tham số cũng có thể có thời gian, thông lượng và chi phí RAM khác nhau.

### Salt và pepper có phải work factor không?

**Salt** là giá trị ngẫu nhiên riêng cho mỗi hash, giúp các tài khoản có cùng mật khẩu vẫn có dữ liệu xác minh khác nhau và ngăn tái sử dụng bảng tính trước. Salt **không làm phép tính chậm hơn đáng kể** theo cách tăng tham số KDF.

**Pepper** là một bí mật tùy chọn của hệ thống, được lưu tách khỏi DB. Khi sử dụng đúng, nó có thể khiến attacker chỉ có DB không đủ dữ liệu để kiểm tra ứng viên. Một phép HMAC thêm vào thường không thay thế được chi phí bộ nhớ/thời gian của KDF. **Không giảm work factor vì đã có salt hoặc pepper.**

## 4. Đo “chi phí đăng nhập” bằng những thước đo nào?

Độ trễ của người dùng không chỉ bằng thời gian chạy Argon2id. Cần đo riêng **chi phí thuật toán** và **chi phí của toàn bộ tuyến đăng nhập**.

| Thước đo | Ý nghĩa | Vì sao cần? |
| --- | --- | --- |
| **KDF duration** | Thời gian tính một lần `hash()` hoặc `verify()` trên nút cụ thể | Kiểm tra trực tiếp tác động khi thay work factor |
| **Login p50 / p95 / p99** | Các phân vị độ trễ toàn yêu cầu đăng nhập | Phát hiện đuôi chậm, nhất là khi tăng tải hoặc tranh chấp CPU/RAM |
| **Login throughput** | Số xác minh thành công/thất bại xử lý mỗi giây ở tải ổn định | Quyết định sức chứa cụm máy chủ |
| **CPU utilization** | Mức dùng CPU ở tải mục tiêu và lúc burst | Kiểm tra biên an toàn cho những tác vụ khác |
| **RAM peak và RSS** | Dung lượng bộ nhớ đỉnh của tiến trình/cụm khi nhiều KDF hoạt động | Quan trọng với Argon2id và scrypt |
| **Concurrent verifications** | Số phép xác minh đang chạy đồng thời | Ước lượng RAM, số worker và hàng đợi |
| **Queue wait / timeout** | Thời gian chờ quyền chạy KDF hoặc số yêu cầu hết hạn | Phát hiện quá tải dù KDF đơn lẻ vẫn nhanh |
| **Error / rejection rate** | Tỷ lệ lỗi, quá tải và yêu cầu bị giới hạn | Đo hiệu quả chống lạm dụng và trải nghiệm người dùng |
| **Rehash fraction** | Tỷ lệ đăng nhập thành công phải tính thêm hash mới | Dự báo chi phí chuyển đổi work factor |

Nên đo **p50, p95, p99**, thay vì chỉ xem thời gian trung bình. Một hệ thống có thời gian KDF 100–200 ms trong phòng thí nghiệm vẫn có thể có p99 đăng nhập rất cao do hàng đợi, CPU bị tranh chấp, GC hoặc RAM áp lực.

Nên phân biệt:

- **Wall-clock latency:** thời gian trôi qua từ lúc yêu cầu bắt đầu đến khi kết thúc.
- **CPU time:** tổng thời gian CPU thực sự chạy cho thao tác.
- **Peak memory:** dung lượng RAM cần tại một thời điểm.

Với KDF dùng nhiều bộ nhớ, tăng đồng thời có thể gây nghẽn băng thông bộ nhớ và làm wall-clock time lớn hơn nhiều so với phép đo một request cô lập.

## 5. Công thức ước lượng khi nhiều người đăng nhập cùng lúc

Một phép tính ví dụ: mỗi lượt xác minh Argon2id được cấu hình dùng **64 MiB** bộ nhớ. Nếu **40** lượt thực sự chạy đồng thời, bộ nhớ phần KDF riêng đã có thể cần xấp xỉ:

\[
40 \times 64 \ \text{MiB} = 2560\ \text{MiB} \approx 2{,}5\ \text{GiB}.
\]

Con số đó **chưa tính** runtime, worker, kết nối mạng, DB driver, cache, hệ điều hành và bộ nhớ phát sinh khác. Nó chỉ là phép ước lượng theo tham số, không phải giới hạn RAM chính xác của mọi implementation.

Một quy tắc hàng đợi hữu ích là **định luật Little** trong trạng thái ổn định:

\[
L \approx \lambda \times W,
\]

trong đó:

- \(L\): số công việc trung bình đang trong hệ thống/hàng đợi được xét.
- \(\lambda\): thông lượng hoàn tất trung bình (yêu cầu/giây).
- \(W\): thời gian trung bình trong phạm vi hệ thống tương ứng (giây).

Nếu riêng một tầng KDF ổn định xử lý **50 lượt/giây**, và thời gian trung bình ở tầng này là **0,2 giây** (không tính chờ bên ngoài tầng đó), nó có khoảng **10 lượt trung bình đang xử lý**. Nếu mỗi lượt yêu cầu 64 MiB, bộ nhớ KDF trung bình trong hình dung đơn giản là khoảng **640 MiB**, trước các khoản overhead.

**Không lấy các phép tính này làm capacity thực tế:** lượng request thường đến theo đợt, có mức đồng thời đỉnh cao hơn trung bình, nhiều worker chia sẻ bộ nhớ và chi phí chạy song song có thể làm \(W\) tăng. Cần thử tải đủ dài và có burst để kiểm tra giới hạn thật.

### Ví dụ một quyết định vận hành

Giả sử các kết quả sau là **số đo giả định** trên cùng một máy, chỉ để minh họa cách ra quyết định:

| Cấu hình giả định | Xác minh đơn lẻ p50 | RAM danh nghĩa mỗi KDF | Nhận định cần kiểm chứng |
| --- | ---: | ---: | --- |
| Argon2id A | 70 ms | 32 MiB | Độ trễ thấp hơn nhưng có thể chưa đạt mục tiêu chống dò |
| Argon2id B | 150 ms | 64 MiB | Ứng viên cân bằng, cần kiểm tra p95/p99 ở tải thật |
| Argon2id C | 350 ms | 128 MiB | Tăng chi phí cho attacker nhưng làm giảm khả năng chạy đồng thời |

**Các giá trị không phải benchmark hay mức khuyến nghị.** Trên máy khác, với số luồng khác, hay với tình trạng tranh chấp RAM khác, kết quả có thể thay đổi mạnh. Không kết luận B “tốt nhất” nếu chưa biết ngân sách tài nguyên, mục tiêu độ trễ, số phiên đăng nhập đồng thời và mức rủi ro.

## 6. Benchmark work factor đúng cách

Một quy trình thực tế nên thực hiện theo vòng lặp có kiểm soát:

1. **Xác định mục tiêu:** độ trễ đăng nhập ở tải thường và tải cao, p95/p99, thông lượng, số lượt xác minh đồng thời và ngân sách RAM/CPU mỗi node.
2. **Chọn thuật toán và tập ứng viên:** với hệ thống mới thường cân nhắc Argon2id trước; lập vài cấu hình thử tăng dần bộ nhớ, số lượt và mức song song. Nếu bị ràng buộc, thử scrypt/bcrypt/PBKDF2 riêng.
3. **Đo riêng KDF:** tạo hash một lần, chạy nhiều lượt `verify()` với đúng hash đã lưu; bao gồm trường hợp sai mật khẩu và trường hợp cần tạo hash mới.
4. **Đo toàn tuyến:** từ API gateway qua kiểm soát rate limit, DB, xác minh, MFA đến cấp phiên. Chạy theo cả tải thường, tải burst và tải gần ngưỡng.
5. **Đo trên máy sản xuất tương đương:** cùng loại CPU, cấu hình container, giới hạn CPU/RAM, số worker và mức tranh chấp tài nguyên như lúc vận hành.
6. **Giữ biên an toàn:** xem xét tấn công làm tăng yêu cầu đăng nhập, máy bị mất khỏi cụm, triển khai rolling update và những dịch vụ khác dùng chung tài nguyên.
7. **Ghi lại phiên bản cấu hình:** tên thuật toán, tham số, phiên bản thư viện, thời điểm benchmark và tiêu chí chấp nhận; theo dõi để nâng cấp theo thời gian.

### Ví dụ Python đo thời gian xác minh Argon2id

Đoạn mã sau dùng `argon2-cffi`. Nó benchmark **một cấu hình minh họa** và không chứa mật khẩu thật. Các tham số dưới đây **không phải khuyến nghị chung**, cần đo lại trên môi trường ứng dụng.

~~~python
# Cài thư viện: pip install argon2-cffi
import math
import statistics
import time
from argon2 import PasswordHasher
from argon2.low_level import Type

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

sample_password = "mat-khau-mau-chi-dung-cho-benchmark"
stored_hash = hasher.hash(sample_password)

# Warm-up để tránh tính khởi tạo vào lượt đo.
for _ in range(3):
    assert hasher.verify(stored_hash, sample_password)

measurements_ms = []
for _ in range(30):
    start = time.perf_counter()
    assert hasher.verify(stored_hash, sample_password)
    measurements_ms.append((time.perf_counter() - start) * 1000)

ordered = sorted(measurements_ms)
p95_index = math.ceil(0.95 * len(ordered)) - 1
print("median_ms:", round(statistics.median(ordered), 1))
print("p95_ms:", round(ordered[p95_index], 1))
~~~

Với mẫu nhỏ 30 lượt, p95 chỉ là **ước lượng thô** trên một tiến trình; cần nhiều lượt và kiểm soát điều kiện đo để kết luận. Đừng in mật khẩu, salt hay hash trong hệ thống giám sát. Hãy chạy thêm benchmark trong **nhiều tiến trình đồng thời** dưới tải đại diện; kết quả của một phép thử tuần tự không cho biết chi phí bộ nhớ và hàng đợi ở tải thật.

Nếu thử cấu hình mới, tạo hash với cấu hình đó rồi đo `verify()` trên chính bản ghi đó. Không dùng một hash cũ để đánh giá thời gian verify cho cost mới: thư viện chuẩn sử dụng **cost được nhúng trong hash đã lưu**.

## 7. Chi phí xác minh sai mật khẩu và nguy cơ làm cạn tài nguyên

Máy chủ phải xử lý mật khẩu nhập sai. Một kẻ tấn công có thể cố tình tạo nhiều yêu cầu đăng nhập để ép hệ thống trả chi phí KDF hàng loạt. Với thuật toán tốn bộ nhớ, đây có thể thành **tấn công gây quá tải tài nguyên**.

Các biện pháp cần phối hợp:

| Lớp bảo vệ | Tác dụng đối với chi phí đăng nhập |
| --- | --- |
| **Giới hạn tốc độ trước KDF** | Chặn phần lớn yêu cầu vượt hạn mức trước khi chi CPU/RAM lớn |
| **Giới hạn kích thước đầu vào** | Tránh mật khẩu khổng lồ gây tốn bộ nhớ hoặc thời gian xử lý; từ chối rõ ràng, không cắt thầm lặng |
| **Giới hạn số phép KDF đang chạy** | Ràng buộc mức RAM và CPU trên mỗi instance bằng semaphore hoặc hàng đợi có sức chứa hữu hạn |
| **Timeout và backpressure** | Tránh để vô hạn request chờ trong bộ nhớ; trả phản hồi phù hợp khi quá tải |
| **Giám sát và cảnh báo** | Theo dõi queue length, p95/p99, CPU, RAM và tỉ lệ yêu cầu bị giới hạn |
| **MFA, chống credential stuffing** | Giảm khả năng chiếm tài khoản bằng mật khẩu bị lộ; không thay thế KDF hoặc rate limit |

Mọi giới hạn phải được thiết kế tránh **khóa tài khoản người dùng hợp pháp** quá dễ dàng chỉ vì một kẻ tấn công cố tình thử nhiều mật khẩu. Ví dụ, nếu chỉ khóa cứng tài khoản theo username sau một ít lần sai, attacker có thể làm người dùng không đăng nhập được. Nên phối hợp nhiều tín hiệu, ngưỡng và cơ chế xác minh bổ sung.

### Tài khoản không tồn tại có cần chạy KDF không?

Nếu ứng dụng trả về quá nhanh khi username không tồn tại nhưng tốn nhiều thời gian cho username hợp lệ, thời gian phản hồi có thể làm lộ **sự tồn tại của tài khoản**. Nhiều hệ thống dùng **dummy hash** cấu hình hợp lý để đường đăng nhập thất bại của tài khoản không tồn tại cũng thực hiện công việc tương tự.

Nhưng dummy hash cũng **tiêu tốn CPU/RAM** và có thể bị attacker khai thác bằng nhiều username ngẫu nhiên. Vì vậy thiết kế này phải phối hợp với giới hạn tốc độ **trước KDF**, kiểm soát đồng thời, phản hồi lỗi chung và thử nghiệm timing ở tải thực. Không thể bảo đảm hoàn toàn chống account enumeration chỉ bằng một dummy hash nếu các nhánh khác vẫn lộ thời gian, mã lỗi hoặc hành vi khác.

~~~text
Yêu cầu đăng nhập
    |
    v
Giới hạn tốc độ + kiểm tra kích thước đầu vào
    |
    v
Tra cứu user và trạng thái credential
    |
    +-- user hợp lệ --> verify bằng hash của user
    |
    +-- user không có --> verify bằng dummy hash (nếu thiết kế yêu cầu)
    |
    v
Chỉ cấp phiên khi user hợp lệ, trạng thái cho phép và mọi bước xác thực đạt
~~~

**Không cache kết quả “mật khẩu đúng” để bỏ qua xác minh trong lần đăng nhập mới** nếu điều đó khiến một mật khẩu đã bị đổi hoặc vô hiệu hóa vẫn được chấp nhận. Phiên đăng nhập hiện hành có thể được quản lý bằng session/token riêng, theo chính sách thu hồi.

## 8. Work factor ảnh hưởng thế nào đến đăng ký, đổi mật khẩu và rehash?

Mỗi lần **tạo password hash** đều tốn chi phí KDF, không chỉ lúc đăng nhập:

| Luồng | Số lần tính KDF điển hình | Điều kiện bổ sung |
| --- | --- | --- |
| **Đăng ký** | Một lần tạo hash mới | Kiểm tra chính sách mật khẩu; không lưu plaintext |
| **Đăng nhập sai mật khẩu** | Thường một lần verify | Trả lỗi chung và ghi nhận chống lạm dụng |
| **Đăng nhập đúng, không cần nâng cấp** | Một lần verify | Kiểm tra MFA/trạng thái rồi cấp phiên |
| **Đăng nhập đúng, cần nâng cấp hash** | Một lần verify **và** một lần tạo hash mới | Có thể gần gấp đôi công việc KDF cho lượt đó, tùy cấu hình cũ/mới |
| **Đổi mật khẩu** | Verify mật khẩu cũ (nếu chính sách yêu cầu) + hash mật khẩu mới | Kiểm tra quyền, cập nhật nguyên tử, thu hồi phiên theo chính sách |
| **Quên/đặt lại mật khẩu** | Hash mật khẩu mới sau khi xác minh token reset | Token reset phải ngẫu nhiên, dùng một lần, có thời hạn |

Khi nâng cost, hash cũ thường **không tự tăng chi phí**: mỗi bản ghi có tham số lịch sử của nó. Ví dụ, nếu bản ghi Argon2id cũ dùng `m=32768` và cấu hình mới dùng `m=65536`, lần verify đầu tiên vẫn theo tham số của bản ghi cũ. Sau khi mật khẩu được xác minh đúng, hệ thống có thể tạo **hash mới với salt mới và cost mới** rồi cập nhật record.

Đây là chiến lược **rehash khi đăng nhập thành công**. Cần lưu ý:

- Dùng API `check_needs_rehash()` hoặc cơ chế tương ứng của thư viện.
- Quản lý cấu hình chủ đích: thư viện thay mặc định không có nghĩa cấu hình mới luôn mạnh hơn.
- Cập nhật theo phiên bản/điều kiện để không ghi đè một lần đổi mật khẩu đang diễn ra đồng thời.
- Theo dõi tổng chi phí tăng đột biến trong thời gian nhiều tài khoản chuyển đổi; có thể giới hạn tốc độ nâng cấp và phân bổ năng lực.
- Không lưu mật khẩu plaintext để “rehash hàng loạt sau này”. Với người dùng lâu không đăng nhập, có thể cần luồng đặt lại mật khẩu hoặc kế hoạch chuyển đổi riêng.
- Nếu mật khẩu đã bị lộ, **rehash cùng mật khẩu không làm mật khẩu cũ mất hiệu lực**. Phải đổi hoặc thu hồi bí mật đó và xử lý các phiên có nguy cơ.

Một số hệ thống quản lý việc nâng hash trong đường đăng nhập đồng bộ để không giữ plaintext sau khi request kết thúc. Không chuyển plaintext sang hàng đợi nền hoặc lưu log chỉ để thực hiện rehash bất đồng bộ.

## 9. Chọn work factor theo một ngân sách thực tế

Để đưa ra quyết định, đội vận hành có thể xây bảng ngân sách cho tuyến xác thực:

| Hạng mục | Câu hỏi cần trả lời |
| --- | --- |
| **Yêu cầu bảo mật** | Mật khẩu thường bị nhắm tới kiểu tấn công nào? Có dữ liệu hash cũ hoặc yêu cầu tiêu chuẩn/tuân thủ không? |
| **Mục tiêu trải nghiệm** | p95 và p99 đăng nhập tối đa là bao nhiêu, tính cả mạng và MFA? |
| **Hạ tầng** | Node có bao nhiêu CPU, RAM, memory bandwidth? Có giới hạn cgroup/container không? |
| **Tải** | Trung bình/đỉnh bao nhiêu login mỗi giây? Có sự kiện đăng nhập đồng loạt, burst hoặc bot không? |
| **Khả năng chống lạm dụng** | Tỷ lệ request sai tối đa có thể được xử lý trước khi chặn? Có backpressure khi bộ xác minh bão hòa? |
| **Vòng đời hash** | Tỉ lệ hash cũ cần rehash, thời gian chuyển đổi và cách xử lý tài khoản không hoạt động? |
| **Vận hành** | Có SLO, dashboard, cảnh báo và khả năng rollback cấu hình khi xảy ra sự cố không? |

Một cách tiến hành:

1. Bắt đầu từ **thuật toán được khuyến nghị và tham số tối thiểu phù hợp với chính sách bảo mật hiện hành** của tổ chức.
2. Đo nhiều cấu hình khả thi trong môi trường tương đương sản xuất.
3. Chọn cấu hình mạnh nhất trong tập đã thử **vẫn đáp ứng** mục tiêu p95/p99, RAM/CPU và khả năng chịu tải ở kịch bản bất lợi.
4. Có giới hạn đồng thời, rate limit và kế hoạch tăng năng lực để tránh việc KDF được yêu cầu nhiều hơn khả năng máy chủ.
5. Ghi phiên bản cấu hình cùng hash, lập lịch rà soát để nâng dần khi phần cứng và rủi ro thay đổi.

Đừng lấy một ngưỡng độ trễ ví dụ như “100 ms” hay “500 ms” làm chuẩn bắt buộc cho mọi hệ thống. Các con số vận hành chỉ có ý nghĩa khi gắn với điều kiện đo và SLO.

## 10. Những sai lầm thường gặp

**“Hash càng chậm càng tốt, bất kể tải.”** Sai. Chi phí cao khiến attacker trả nhiều hơn nhưng cũng có thể làm máy chủ mất khả năng phục vụ, đặc biệt nếu nhiều yêu cầu sai mật khẩu đến cùng lúc.

**“Salt hoặc pepper giúp tăng work factor đủ nhiều.”** Sai. Salt chống tính trước dùng chung; pepper bổ sung bí mật tách khỏi DB. Chúng không thay thế chi phí tính toán và bộ nhớ của password KDF.

**“Argon2id time_cost = 3 tương đương bcrypt cost = 3.”** Sai. Hai giá trị thuộc các thang đo khác nhau; phải benchmark từng thuật toán.

**“Chỉ cần đo một lần verify trên laptop.”** Sai. Cần đo trên hạ tầng đại diện, dưới nhiều mức tải và theo dõi cả p95/p99, RAM, queue, timeout.

**“Login sai mật khẩu là rẻ vì không cần tạo phiên.”** Sai. Thường vẫn phải chạy KDF để biết mật khẩu sai; đây là bề mặt có thể bị dùng để gây cạn tài nguyên.

**“Tăng cost cấu hình có hiệu lực ngay với toàn bộ hash đã lưu.”** Sai. Nhiều định dạng chứa cost cũ trong từng bản ghi; phải có chiến lược rehash an toàn.

**“Để tăng tốc đăng nhập, thay Argon2id bằng SHA-256.”** Sai. SHA-256 trực tiếp quá nhanh đối với dò đoán ngoại tuyến và không còn là cơ chế lưu mật khẩu thích hợp.

**“Một hash đã được rehash nghĩa là mật khẩu cũ bị vô hiệu hóa.”** Sai. Nếu vẫn dùng cùng bí mật đầu vào, mật khẩu đó còn hợp lệ.

## 11. Checklist triển khai

- [ ] Dùng password KDF phù hợp; ưu tiên Argon2id trong hệ thống mới khi điều kiện cho phép.
- [ ] Sinh salt ngẫu nhiên riêng cho mỗi bản ghi, không để thiếu salt vì muốn tăng tốc.
- [ ] Chọn work factor dựa trên mục tiêu bảo mật và benchmark dưới tải đại diện.
- [ ] Đo thời gian KDF, toàn tuyến đăng nhập p50/p95/p99, RAM, CPU, concurrency và queue wait.
- [ ] Kiểm tra đầu vào và giới hạn tốc độ **trước** công việc KDF tốn tài nguyên.
- [ ] Giới hạn số phép xác minh đồng thời, có backpressure và timeout để bảo vệ tài nguyên.
- [ ] Dùng API xác minh của thư viện với cost được nhúng trong hash, không tự sinh salt mới khi verify.
- [ ] Có lộ trình rehash khi đăng nhập thành công, xử lý cập nhật đồng thời và tài khoản không hoạt động.
- [ ] Không lưu password gốc hay bỏ qua KDF qua cache vì lý do hiệu năng.
- [ ] Bảo vệ luồng trực tuyến bằng TLS, MFA, thông báo lỗi chung và giám sát bất thường.
- [ ] Đảm bảo ứng dụng tuân thủ chính sách mật khẩu/passphrase, blocklist và xử lý bcrypt giới hạn 72 byte nếu có.
- [ ] Tài liệu hóa cấu hình, đo lại sau đổi máy chủ/thư viện hoặc khi rủi ro tăng, theo dõi tác động triển khai.

## 12. Câu hỏi tự kiểm tra

1. **Work factor cao bảo vệ khỏi dạng tấn công nào chủ yếu?** Nó làm mỗi phép đoán mật khẩu tốn thêm tài nguyên, đặc biệt quan trọng với việc dò ngoại tuyến sau rò rỉ password hash.
2. **Vì sao chọn cost không thể dựa riêng vào thời gian một verify?** Vì số request đồng thời, mức dùng RAM/CPU, đuôi độ trễ và hàng đợi cũng quyết định khả năng phục vụ.
3. **Argon2id có ba tham số chi phí chính nào?** Bộ nhớ, số lượt tính và độ song song.
4. **Nếu mỗi phép KDF dùng 64 MiB, 40 phép chạy đồng thời cần khoảng bao nhiêu RAM cho phần KDF?** Khoảng 2,5 GiB, chưa kể overhead.
5. **Tăng cấu hình Argon2id có tự làm hash của mọi tài khoản mạnh hơn không?** Không; mỗi hash có tham số đã lưu, và cần rehash sau khi xác minh hợp lệ.
6. **Tại sao giới hạn tốc độ nên xảy ra trước bước verify?** Để không phải trả công CPU/RAM lớn cho những yêu cầu vượt hạn mức.
7. **Salt có thể thay thế việc chọn work factor không?** Không; salt ngăn dùng lại bảng tính trước, còn work factor tăng chi phí mỗi lần thử.
8. **Nếu mật khẩu bị lộ, chỉ tăng cost rồi rehash cùng mật khẩu đã đủ chưa?** Chưa; phải vô hiệu hóa hoặc thay bí mật cũ và xử lý các phiên có nguy cơ.

**Ghi nhớ:** Chi phí đăng nhập là cái giá mà hệ thống chủ động trả để làm **mỗi lần thử đoán mật khẩu đắt hơn**. Work factor phải được đo và quản lý như một nguồn tiêu thụ CPU, RAM, độ trễ và sức chứa, kết hợp salt riêng, password KDF thích hợp, giới hạn tải và quy trình nâng cấp hash an toàn.
