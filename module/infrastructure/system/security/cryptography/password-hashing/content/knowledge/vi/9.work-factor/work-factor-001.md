# Work factor là gì trong password hashing?

## 1. Khái niệm và mục tiêu

**Work factor** là tham số hoặc tập tham số điều khiển lượng tài nguyên cần dùng để tính và xác minh một password hash. Tài nguyên đó có thể là **thời gian xử lý, số phép tính, bộ nhớ** hoặc sự kết hợp của các yếu tố này. Mục tiêu là làm cho mỗi lần thử đoán mật khẩu trở nên đắt đỏ hơn đối với người có bản hash bị đánh cắp, trong khi hệ thống vẫn có thể xác minh đăng nhập hợp lệ với chi phí chấp nhận được.

Bài **“Work factor là gì”** thuộc chương **Work factor** trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module tập trung vào việc lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành dùng salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. Work factor chính là một trong các cầu nối giữa **lựa chọn thuật toán mật mã** và **năng lực vận hành thực tế**.

Sau bài này, bạn có thể:

- Giải thích work factor tác động thế nào đến chi phí của một lần xác minh hợp lệ và một lần thử đoán ngoại tuyến.
- Phân biệt tham số chi phí của Argon2id, bcrypt, scrypt và PBKDF2 mà không nhầm các giá trị giữa những thuật toán.
- Xây dựng quy trình đo hiệu năng trên hệ thống thật, gồm độ trễ và tải đồng thời.
- Hiểu cách lưu tham số, nâng cấp work factor qua thời gian và tránh tự gây từ chối dịch vụ.

## 2. Vì sao mật khẩu cần phép băm có chi phí điều chỉnh được?

Một cryptographic hash function thông thường như SHA-256 được thiết kế để xử lý dữ liệu **nhanh**. Đây là ưu điểm khi kiểm tra toàn vẹn tệp, nhưng lại là bất lợi nếu dùng trực tiếp để lưu mật khẩu:

```text
Không nên lưu:
    SHA256(password)
    SHA256(salt || password)

Nên lưu:
    PasswordKDF(password, random_salt, work_factor_parameters)
```

Khi có bản sao bảng password hash, đối thủ có thể tự chạy phép kiểm tra với các mật khẩu ứng viên; họ không cần gửi yêu cầu đến endpoint đăng nhập. Một phép băm rất nhanh cho phép thử nhiều ứng viên hơn trong cùng khoảng thời gian và ngân sách.

Password KDF (hàm dẫn xuất khóa từ mật khẩu) cố ý làm mỗi phép thử tốn tài nguyên. Với Argon2id và scrypt, **bộ nhớ** là một phần lớn của chi phí; với bcrypt và PBKDF2, các tham số chủ yếu làm tăng công việc tính toán. Work factor điều khiển mức tốn kém đó.

Một bản ghi password hash thường cần chứa:

```text
algorithm | algorithm_version | cost_parameters | random_salt | derived_hash
```

Trong đó salt giúp các bản hash không dễ dùng chung kết quả tính toán; **work factor** khiến phép thử riêng lẻ tốn kém hơn. Salt được phép công khai và work factor cũng không phải bí mật. Việc **mã hóa có thể giải mã** mật khẩu không thay thế cho password hashing: ứng dụng không cần khôi phục mật khẩu gốc, chỉ cần kiểm tra mật khẩu vừa được nhập.

### Mô hình chi phí của đối thủ

Giả sử đối thủ dự định thử `G` ứng viên, và phần cứng của họ thực hiện được trung bình `R` phép kiểm tra mỗi giây đối với **thuật toán và bộ tham số đang xét**. Khi đó:

\[
T_{\text{quét}}\approx\frac{G}{R}
\]

Đây là **thời gian duyệt hết tập ứng viên**, không phải thời gian chắc chắn tìm ra một mật khẩu. Đối thủ có thể tìm được mật khẩu phổ biến ngay ở vài phép thử đầu; đồng thời `R` thay đổi theo GPU/CPU, bộ nhớ, mức song song, triển khai và ngân sách đối thủ.

Ví dụ minh họa với **một triệu ứng viên**:

| Tốc độ giả định của đối thủ | Thời gian để thử hết một triệu ứng viên |
| --- | --- |
| 10.000 ứng viên/giây | Khoảng 100 giây |
| 1.000 ứng viên/giây | Khoảng 16 phút 40 giây |
| 100 ứng viên/giây | Khoảng 2 giờ 47 phút |

Các tốc độ trên **không phải benchmark của một thuật toán hay GPU cụ thể**. Chúng chỉ minh họa nguyên tắc: giảm số phép thử mỗi giây sẽ làm tăng chi phí quét một tập ứng viên. Không suy ra rằng “thời gian xác minh trên máy chủ bằng 100 ms” thì đối thủ chỉ thử được 10 mật khẩu/giây; đối thủ có thể dùng nhiều bộ xử lý, tăng tốc bằng phần cứng và chạy đồng thời.

## 3. Work factor đo điều gì?

“Chi phí cao hơn” cần được cụ thể hóa thành các đại lượng khác nhau:

| Đại lượng | Ý nghĩa | Tác động khi tăng |
| --- | --- | --- |
| **CPU time / số lượt tính** | Công việc CPU phải thực hiện để tạo hoặc verify hash. | Thường làm mỗi phép thử lâu hơn; tăng sử dụng CPU ở máy chủ hợp lệ. |
| **Memory cost** | Dung lượng bộ nhớ cần trong lúc chạy KDF. | Làm cho việc chạy nhiều phép thử đồng thời đòi hỏi nhiều RAM/băng thông bộ nhớ hơn. |
| **Parallelism** | Cách thuật toán phân chia công việc thành làn hoặc tác vụ song song. | Có thể thay đổi hiệu năng và cách dùng tài nguyên; **không đồng nghĩa cứ tăng là bảo mật tăng tuyến tính**. |
| **Latency** | Thời gian từ khi bắt đầu đến khi hoàn thành một phép verify. | Tác động đến trải nghiệm đăng nhập và thời gian phản hồi. |
| **Throughput** | Số phép verify hoàn thành mỗi giây khi có nhiều yêu cầu. | Quyết định sức chứa hệ thống khi đăng nhập đồng thời. |

Hai hệ thống có cùng thời gian xác minh trên một CPU **không nhất thiết có cùng sức chống lại phần cứng tăng tốc của đối thủ**. Một KDF có yêu cầu bộ nhớ lớn có thể làm chi phí mở rộng sang nhiều tiến trình/thiết bị khác với một KDF chủ yếu lặp các phép toán nhỏ.

Work factor được đánh giá theo **cấu hình thuật toán cụ thể**, không theo độ dài chuỗi hash. Tăng kích thước digest từ 32 lên 64 byte cũng không đương nhiên tăng chi phí thử đoán tương ứng.

## 4. Work factor của các password KDF phổ biến

| KDF | Tham số thường gặp | Cách hiểu work factor | Điều cần chú ý |
| --- | --- | --- | --- |
| **Argon2id** | `m` (memory cost), `t` (time cost), `p` (parallelism) | Chi phí có cả bộ nhớ và nhiều lượt xử lý; cấu hình tùy nhu cầu hạ tầng. | `m` thường biểu diễn bằng KiB trong định dạng PHC và API thông dụng; cần giới hạn số phép tính đồng thời. |
| **bcrypt** | `cost` hoặc log rounds | Công việc tính toán tăng gần theo hàm mũ của cost; tăng 1 thường làm chi phí xấp xỉ gấp đôi. | Chủ yếu dựa trên tính toán; nhiều triển khai có giới hạn 72 byte mật khẩu đầu vào. |
| **scrypt** | `N` (CPU/memory cost), `r` (block size), `p` (parallelization) | Có yêu cầu bộ nhớ và công việc tính toán điều chỉnh được. | `N` thường là lũy thừa của 2; cần đo RAM, giới hạn giá trị và tránh các tham số tùy ý từ dữ liệu không tin cậy. |
| **PBKDF2-HMAC** | Số vòng `iterations`, hàm HMAC/PRF | Tăng vòng lặp làm chi phí tính toán tăng gần tuyến tính trong cùng triển khai. | Lưu rõ PRF, số vòng, salt và chiều dài đầu ra; thiếu đặc tính memory-hard của Argon2id/scrypt. |

Không thể quy đổi trực tiếp `bcrypt cost=12` thành `Argon2id t=12`, hoặc coi `600.000 iterations` của PBKDF2 lớn hơn `t=3` của Argon2id chỉ vì con số lớn hơn. **Đơn vị đo và cấu trúc công việc khác nhau**; phải so sánh bằng phép đo đúng thuật toán, tham số và môi trường, đồng thời xét năng lực của kẻ tấn công.

### 4.1. Argon2id: thời gian, bộ nhớ và mức song song

Argon2id thường được ưu tiên cho hệ thống mới khi môi trường và thư viện hỗ trợ. Ví dụ chuỗi hash dạng PHC:

```text
$argon2id$v=19$m=65536,t=3,p=1$<encoded_salt>$<encoded_hash>
```

Các đoạn `<...>` chỉ là chỗ giữ chỗ. Ở đây `m=65536` KiB tương đương **64 MiB**, `t=3` là số lượt qua bộ nhớ, còn `p=1` là mức song song. Đây là **cấu hình minh họa**, không phải tham số mặc định bắt buộc cho mọi sản phẩm.

- Tăng `m` làm nhu cầu bộ nhớ cao hơn; điều này có thể hạn chế lợi thế chạy nhiều phép thử song song khi đối thủ bị ràng buộc bởi RAM hoặc băng thông bộ nhớ.
- Tăng `t` thường tăng lượng công việc phải thực hiện, nhưng mức thay đổi thời gian thực tế còn phụ thuộc máy, thư viện và các tham số khác.
- `p` điều khiển số làn song song; nó ảnh hưởng đến cách sử dụng CPU và có thể thay đổi latency/throughput. **Không chọn `p` bằng cách chỉ tăng số lên tối đa**.

Khi chỉnh Argon2id, nên xét đồng thời `m`, `t`, `p`, thời gian phản hồi, bộ nhớ cần cho nhiều lần verify đồng thời và ngân sách tài nguyên của hệ thống.

### 4.2. bcrypt: cost dạng lũy thừa

Với bcrypt, work factor thường là số `cost` (còn gọi log rounds). Trong cùng phiên bản và triển khai, tăng từ `cost=11` lên `cost=12` thường làm lượng công việc **xấp xỉ gấp đôi**:

```text
cost 11 -> công việc tương đối ~ 2^11
cost 12 -> công việc tương đối ~ 2^12
cost 13 -> công việc tương đối ~ 2^13
```

Các giá trị chỉ minh họa tính chất nhân đôi tương đối, **không phải số mili giây cố định** trên mọi CPU. Tăng liên tiếp vài bậc có thể làm độ trễ tăng mạnh. Cần lưu ý giới hạn xử lý độ dài đầu vào của nhiều thư viện bcrypt, thường là **72 byte**, và kiểm tra cách phiên bản thư viện xử lý mật khẩu vượt giới hạn; tuyệt đối không âm thầm cắt mật khẩu theo cách gây mất thông tin.

### 4.3. scrypt: giới hạn bằng bộ nhớ

Trong cấu hình scrypt thông dụng, ước lượng phần bộ nhớ công việc chính có thể dùng:

\[
M_{\text{chính}}\approx128\cdot N\cdot r\text{ byte}.
\]

Ví dụ với `N=2^15`, `r=8`, phần bộ nhớ chính xấp xỉ **32 MiB**. Bộ nhớ thực tế còn có overhead, vùng đệm và chi tiết triển khai; tham số `p` cũng ảnh hưởng đến khối lượng tính toán. Đừng dùng công thức này làm mức RAM cấp phát chính xác tuyệt đối.

Không sao chép tham số scrypt bất kỳ từ một chuỗi hash không tin cậy vào hàm tính toán mà không kiểm tra giới hạn, vì tham số quá cao có thể làm dịch vụ hết RAM hoặc chờ quá lâu.

### 4.4. PBKDF2: số vòng lặp

PBKDF2-HMAC áp dụng PRF nhiều vòng theo `iterations`. Giữ nguyên PRF, đầu vào và môi trường, tăng số vòng từ `i` lên `2i` thường tăng chi phí tính toán gần **gấp đôi**. Tuy nhiên, việc tăng số vòng không biến PBKDF2 thành memory-hard KDF; ưu và nhược điểm trước phần cứng chuyên dụng khác Argon2id và scrypt.

Khi dùng PBKDF2, bản ghi cần lưu thuật toán HMAC (ví dụ HMAC-SHA-256), số vòng lặp, salt và kết quả. Các giá trị đề xuất trong hướng dẫn bảo mật thay đổi theo thời điểm và bối cảnh; cần xem khuyến nghị hiện hành và benchmark thay vì xem một con số vòng lặp là đủ dùng mãi mãi.

## 5. Work factor và mô hình đe dọa

Work factor có hiệu quả khi được đặt trong đúng mô hình tấn công:

```mermaid
flowchart TD
    A["Bảng password hash bị lộ"] --> B["Đối thủ đọc thuật toán, salt, tham số và hash"]
    B --> C["Chọn mật khẩu ứng viên"]
    C --> D["Chạy KDF với work factor của bản ghi"]
    D --> E{"Kết quả khớp?"}
    E -- "Không" --> C
    E -- "Có" --> F["Tìm được một mật khẩu ứng viên"]
    F --> G["Có thể thử đăng nhập hoặc tái sử dụng tại nơi khác"]
```

Vì phép thử diễn ra trên phần cứng của đối thủ, rate limit của ứng dụng **không giới hạn trực tiếp** số lần thử ngoại tuyến. Bảo vệ cần kết hợp:

1. **Salt ngẫu nhiên riêng** cho mỗi bản hash để tránh dùng chung kết quả tính sẵn giữa các bản ghi.
2. **Password KDF có chi phí phù hợp** nhằm khiến phép thử đơn lẻ đắt hơn.
3. **Mật khẩu dài, duy nhất, khó đoán**, bởi các mật khẩu rất phổ biến có thể nằm ngay trong nhóm ứng viên đầu tiên.
4. **Bảo vệ quyền truy cập cơ sở dữ liệu và backup** để giảm xác suất đối thủ có được bản hash.
5. **MFA, rate limit và quản lý phiên** để giảm hậu quả khi có mật khẩu bị lộ hoặc đối thủ thử mật khẩu qua endpoint.

Đối thủ cũng có thể chi nhiều tiền để tăng số lõi CPU/GPU, dùng hạ tầng phân tán hoặc ưu tiên các mật khẩu phổ biến. Việc **cùng một password hash** có thể được tính trên nhiều cấu hình phần cứng khiến không thể hứa hẹn một công thức duy nhất đổi “work factor” thành số ngày an toàn.

## 6. Điều chỉnh work factor trên hệ thống thực tế

Work factor quá thấp làm giảm chi phí dò đoán ngoại tuyến; work factor quá cao có thể tăng thời gian đăng nhập và gây cạn CPU/RAM khi nhiều yêu cầu đến đồng thời. Quy trình điều chỉnh cần xem cả **khả năng phòng vệ** và **khả năng phục vụ**.

### 6.1. Xác định yêu cầu trước khi đo

- Loại người dùng, thiết bị, hạ tầng xác minh mật khẩu và mức độ quan trọng của tài khoản.
- Số lần đăng nhập bình thường, thời điểm tăng đột biến và mức đồng thời dự kiến.
- Mục tiêu độ trễ p50, p95, p99 và giới hạn tài nguyên CPU, RAM, hàng đợi ở môi trường sản xuất.
- Mô hình đe dọa khi cơ sở dữ liệu bị lộ: có salt riêng, có pepper hay không, khả năng bảo vệ backup, việc dùng MFA.
- Những ràng buộc tương thích hoặc tuân thủ có thể ảnh hưởng đến lựa chọn Argon2id, bcrypt, scrypt, PBKDF2.

Nếu ứng dụng có nhiều máy chủ với cấu hình khác nhau, phải benchmark trên các nhóm máy tương ứng; kết quả chạy trên laptop của lập trình viên không đủ cho quyết định production.

### 6.2. Đo chi phí đơn lẻ và đo dưới tải

Trong phép đo tối thiểu, cần ghi nhận thời gian `hash` khi đăng ký/đổi mật khẩu và thời gian `verify` khi đăng nhập. Đo ở nhiều lần lặp để giảm ảnh hưởng của nhiễu hệ thống. Sau đó đo **nhiều phép verify đồng thời** để quan sát throughput, độ trễ đuôi và bộ nhớ cực đại.

Ví dụ Python với `argon2-cffi`, chạy trong môi trường thử nghiệm, **không dùng mật khẩu thật**:

```python
from statistics import median
from time import perf_counter

from argon2 import PasswordHasher
from argon2.low_level import Type

hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=64 * 1024,  # KiB = 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

demo_password = "benchmark-only-value"
samples_ms = []

for _ in range(10):
    stored_hash = hasher.hash(demo_password)  # Salt mới cho từng hash
    start = perf_counter()
    assert hasher.verify(stored_hash, demo_password)
    samples_ms.append((perf_counter() - start) * 1_000)

print("verify median (ms):", round(median(samples_ms), 1))
print("verify slowest sample (ms):", round(max(samples_ms), 1))
```

Ví dụ này chỉ đo **latency verify đơn lẻ** trong một tiến trình; 10 mẫu và giá trị chậm nhất không thể đại diện cho p99 production. Cần tải thử với lượng request, số worker/instance, giới hạn bộ nhớ và cách triển khai thật. Không ghi mật khẩu/chuỗi hash thực tế vào log benchmark.

### 6.3. Tính ngân sách bộ nhớ và số tác vụ đồng thời

Nếu mỗi tác vụ Argon2id cần **64 MiB** ở cấu hình đã chọn, chỉ riêng vùng nhớ KDF của 50 tác vụ thực sự chạy đồng thời có thể cần khoảng:

\[
50\times64\text{ MiB}=3200\text{ MiB}\approx3{,}125\text{ GiB}.
\]

Đây là ước lượng **chưa tính overhead**, vùng nhớ ứng dụng, request khác, bộ đệm hoặc tài nguyên của hệ điều hành. Nếu nâng lên 100 tác vụ đồng thời, riêng phần 64 MiB mỗi tác vụ đã khoảng 6,25 GiB. Vì vậy phải tính toán giới hạn số tác vụ KDF chạy đồng thời, ngân sách RAM/CPU, timeout và hành vi khi hàng đợi đầy.

Không chỉ tăng work factor đến khi một request chạy sát ngưỡng timeout; làm vậy có thể khiến các đợt đăng nhập cao điểm hoặc các yêu cầu không hợp lệ đẩy hệ thống vào quá tải.

### 6.4. Quy trình hiệu chỉnh thực hành

1. Chọn thư viện password KDF được bảo trì và một cấu hình khởi điểm dựa trên hướng dẫn bảo mật hiện hành, chẳng hạn OWASP Password Storage Cheat Sheet.
2. Thử nghiệm trên phần cứng triển khai, so sánh nhiều bộ tham số; ghi latency, throughput, CPU và bộ nhớ.
3. Kiểm tra tải cao và tình huống nhiều yêu cầu không thành công; áp dụng rate limit, giới hạn số verify đồng thời và chính sách backpressure phù hợp.
4. Chọn bộ tham số vừa tăng chi phí cho đối thủ, vừa đáp ứng ngân sách hạ tầng và các mục tiêu vận hành; ghi nhận lý do và ngày đánh giá.
5. Giám sát sau triển khai và đánh giá lại khi phần cứng, lượng người dùng, thư viện hoặc khuyến nghị bảo mật thay đổi.

Để tránh tự tạo DoS, cần kiểm soát cả đầu vào và tham số đọc từ hash lưu trữ. Một bản hash bị sửa với cost quá cao không được phép khiến ứng dụng vô hạn thời gian hay cấp phát RAM ngoài ngân sách. Đồng thời, không cắt mật khẩu tùy ý hoặc làm biến đổi đầu vào mà không nhất quán giữa lúc tạo và xác minh hash.

## 7. Work factor nằm trong vòng đời password hash

Tham số phải được **lưu cùng bản hash** hoặc có metadata tương đương để xác minh những tài khoản được tạo ở nhiều thời điểm. Ví dụ định dạng Argon2id đã chứa `m,t,p`, còn bcrypt lưu cost trong chuỗi hash. Mỗi lần đăng nhập phải kiểm tra bằng **tham số của hash cũ**, không dùng cấu hình mới để tính lại rồi so hai chuỗi khác salt.

Khi người dùng nhập mật khẩu đúng, hệ thống có thể tạo một bản hash mới bằng cost hiện hành:

```mermaid
flowchart TD
    A["Nhận mật khẩu qua kênh an toàn"] --> B["Tra cứu tài khoản và hash hiện tại"]
    B --> C["Verify bằng đúng thuật toán, salt, work factor cũ"]
    C --> D{"Mật khẩu đúng?"}
    D -- "Không" --> E["Ghi thất bại và trả lỗi chung"]
    D -- "Có" --> F{"Hash đã lỗi thời?"}
    F -- "Không" --> I["Tiếp tục chính sách tài khoản và MFA"]
    F -- "Có" --> G["Tạo hash mới với cost hiện hành và salt mới"]
    G --> H["Cập nhật có điều kiện trên hash cũ"]
    H --> I
    I --> J["Chỉ tạo phiên sau khi đạt mọi yêu cầu xác thực"]
```

**Ví dụ minh họa** thao tác xác minh và lên kế hoạch nâng cấp:

```python
from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

current_hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=64 * 1024,
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


def verify_and_plan_rehash(password: str, stored_hash: str):
    try:
        current_hasher.verify(stored_hash, password)
    except (exceptions.VerificationError, exceptions.InvalidHashError):
        return False, None

    if current_hasher.check_needs_rehash(stored_hash):
        return True, current_hasher.hash(password)
    return True, None
```

Hàm trả `(True, new_hash)` khi mật khẩu đúng và cần nâng cấp tham số, hoặc `(True, None)` nếu chưa cần nâng cấp. Ở tầng ứng dụng, hãy **cập nhật có điều kiện** theo giá trị hash cũ để không vô tình ghi đè mật khẩu vừa được thay ở một phiên khác:

```sql
UPDATE user_accounts
SET password_hash = :new_hash
WHERE user_id = :user_id
  AND password_hash = :old_hash;
```

Việc tạo hash mới dùng **salt ngẫu nhiên mới**; verifier phải tiếp tục hỗ trợ hash cũ trong giai đoạn chuyển tiếp. Nếu cần di chuyển từ bcrypt hoặc PBKDF2 sang Argon2id, trước hết phải verify bằng đúng thư viện/định dạng cũ, rồi tạo Argon2id hash sau khi người dùng nhập đúng mật khẩu. Không thể chuyển trực tiếp một hash cũ thành hash mới của mật khẩu gốc mà không có mật khẩu.

Nâng cấp hash không thay thế MFA hoặc các kiểm tra trạng thái tài khoản. Trong chính sách đăng nhập, **mật khẩu đúng chỉ là một điều kiện cần** để cấp phiên.

## 8. Sai lầm thường gặp khi chọn work factor

| Sai lầm | Vì sao có vấn đề? | Hướng xử lý |
| --- | --- | --- |
| “Càng nhiều vòng càng luôn tốt.” | Chi phí quá cao có thể khiến login chậm, máy chủ hết RAM/CPU và dễ bị DoS. | Chọn theo benchmark và ngân sách hạ tầng, có giới hạn đồng thời. |
| Dùng `SHA256(password)` và lặp SHA-256 thủ công hàng nghìn lần. | Thiết kế không chuẩn và thường không có thuộc tính memory-hard. | Dùng password KDF chuyên dụng, tham số được quản lý bằng thư viện tin cậy. |
| Chỉ nhìn thời gian một phép verify ở máy cá nhân. | Không phản ánh máy production, p95/p99, tải đồng thời hoặc phần cứng đối thủ. | Đo trên môi trường đại diện, bao gồm latency, throughput và RAM. |
| So sánh trực tiếp `t=3` của Argon2id với `cost=12` của bcrypt. | Các tham số có ý nghĩa và thang đo khác nhau. | Đánh giá theo đặc tính và phép đo của từng thuật toán. |
| Tăng cost trong cấu hình rồi không lưu tham số cũ. | Những hash đã tạo trước có thể không xác minh được nếu không biết tham số cũ. | Lưu algorithm/version/cost/salt trong record tự mô tả hoặc metadata rõ ràng. |
| Tạo hash với salt mới rồi so với hash cũ khi đăng nhập. | Mật khẩu đúng cũng có thể tạo chuỗi khác do salt khác nhau. | Gọi hàm `verify(stored_hash, password)` của thư viện. |
| Tin rằng work factor cao bù được mật khẩu `123456`. | Đối thủ có thể đoán đúng ở lần thử đầu. | Kết hợp kiểm tra mật khẩu yếu, mật khẩu ngẫu nhiên dài và MFA. |
| Chỉ tăng cost nhưng bỏ qua rate limit. | Đối thủ có thể gây cạn CPU/RAM qua endpoint đăng nhập. | Rate limit theo nhiều tín hiệu, kiểm soát KDF đồng thời, giám sát và điều tiết tải. |
| Nâng cấp cost nhưng không có chiến lược tài khoản không đăng nhập. | Hash cũ tồn tại lâu; không thể tự rehash khi không biết mật khẩu. | Duy trì verifier cũ có giới hạn hoặc dùng quy trình đặt lại mật khẩu khi cần. |

## 9. Bài tập tình huống

**Tình huống A — Công cụ benchmark cho kết quả 80 ms.** Đội phát triển chạy Argon2id trên laptop và kết luận “máy chủ chịu được 100 lượt đăng nhập mỗi giây”.

*Phân tích:* Một request chạy 80 ms không tự chứng minh throughput dưới tải. Phải xét số lõi, bộ nhớ mỗi tác vụ, băng thông bộ nhớ, số yêu cầu đồng thời và độ trễ cao ở production. Hãy thử tải đại diện trước khi chọn tham số.

**Tình huống B — Tăng bcrypt cost từ 10 lên 14.** Một triển khai thấy thời gian xác minh tăng mạnh dù chỉ tăng 4 đơn vị.

*Phân tích:* Với công việc tăng xấp xỉ theo `2^cost`, bốn bậc có thể tạo chi phí tính toán khoảng 16 lần trong cùng môi trường. Việc chỉnh cấu hình cần được đo và triển khai có kiểm soát.

**Tình huống C — Cơ sở dữ liệu bị lộ.** Một dịch vụ đã dùng Argon2id có salt và cost tốt, nhưng nhiều người dùng có mật khẩu phổ biến.

*Phân tích:* Work factor tăng giá mỗi lượt thử; nó không ngăn ứng viên phổ biến nằm đầu danh sách. Cần xử lý sự cố, cân nhắc buộc đặt lại mật khẩu, theo dõi đăng nhập bất thường, quản lý phiên và MFA tùy mức độ ảnh hưởng.

**Tình huống D — Nâng tham số khiến tài khoản cũ không thể đăng nhập.** Dịch vụ thay tất cả phép verify thành hàm tạo hash bằng cost mới rồi so chuỗi với hash cũ.

*Phân tích:* Verifier phải đọc cost **đã dùng khi tạo hash cũ**. Khi mật khẩu được xác minh đúng, hệ thống mới tạo hash với cost hiện hành và salt mới, sau đó cập nhật có điều kiện.

### Checklist triển khai

- [ ] Xác định mô hình tấn công ngoại tuyến và yêu cầu vận hành trước khi chỉnh chi phí.
- [ ] Chọn password KDF phù hợp, ưu tiên Argon2id khi được hỗ trợ; dùng salt ngẫu nhiên riêng từng hash.
- [ ] Hiểu ý nghĩa riêng của `m,t,p` (Argon2id), `cost` (bcrypt), `N,r,p` (scrypt) và `iterations` (PBKDF2).
- [ ] Đo latency, throughput, CPU, bộ nhớ và tải đồng thời trên hạ tầng đại diện.
- [ ] Giới hạn tài nguyên khi xử lý verify, đặc biệt với tham số có thể đọc từ dữ liệu hash.
- [ ] Lưu đầy đủ thuật toán, phiên bản, cost và salt; có khả năng verify bản ghi từ nhiều thời điểm.
- [ ] Có lộ trình rehash với salt mới sau khi nhập đúng mật khẩu, cập nhật dữ liệu có điều kiện.
- [ ] Tích hợp rate limit, phát hiện bất thường, mật khẩu khó đoán, MFA và bảo vệ phiên.
- [ ] Rà soát work factor định kỳ khi phần cứng, thư viện hoặc hướng dẫn bảo mật thay đổi.

## 10. Ghi nhớ

**Work factor là mức tài nguyên cần trả cho mỗi phép tính password hash**, nhằm làm chậm những lần thử mật khẩu ngoại tuyến sau khi bản hash bị lộ. Argon2id và scrypt cho phép tính đến chi phí bộ nhớ, còn bcrypt và PBKDF2 chủ yếu điều chỉnh công việc tính toán. Mức chi phí phải được hiệu chỉnh theo thuật toán, phần cứng, tải đồng thời và mô hình đe dọa; không có một con số đúng cho mọi dịch vụ.

Hãy lưu tham số cùng hash, xác minh bản ghi cũ bằng đúng cấu hình ban đầu và nâng cấp lên cost mới sau khi mật khẩu được nhập đúng. Salt, mật khẩu mạnh, rate limit, MFA và quy trình ứng phó sự cố là các lớp bảo vệ bổ sung quan trọng; work factor không thể tự giải quyết tất cả rủi ro xác thực.

### Tài liệu tham khảo

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — hướng dẫn lựa chọn password KDF, work factor, salt và rehash.
- RFC 9106, [Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106) — thiết kế và tham số của Argon2.
- RFC 7914, [The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — tham số chi phí tính toán và bộ nhớ của scrypt.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — thực hành bảo vệ bí mật xác thực.
