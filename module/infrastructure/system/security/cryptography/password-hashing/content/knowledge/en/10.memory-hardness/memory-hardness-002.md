# Memory cost: chi phí bộ nhớ trong password hashing

## 1. Memory cost là gì?

**Memory cost** là lượng bộ nhớ một thuật toán cần để xử lý một phép tính, đặc biệt trong quá trình tạo và xác minh password hash. Với hàm dẫn xuất khóa từ mật khẩu (*password KDF*) có tính **memory-hard**, việc tăng yêu cầu bộ nhớ có thể làm đối thủ tốn thêm tài nguyên khi muốn thử hàng loạt mật khẩu song song.

Bài **Memory cost** nằm trong chương **Memory hardness**, thuộc module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Mục tiêu của module là lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2, đồng thời thực hành dùng salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ đăng nhập.

Sau bài này, bạn có thể:

- Phân biệt **memory cost**, **time cost**, băng thông bộ nhớ, độ trễ và mức song song.
- Giải thích vì sao memory-hard KDF có thể làm tăng chi phí của tấn công đoán mật khẩu ngoại tuyến trên CPU, GPU và phần cứng chuyên dụng.
- Đọc và hiệu chỉnh tham số bộ nhớ của **Argon2id** và **scrypt**, phân biệt với tham số chi phí của **bcrypt** và **PBKDF2**.
- Ước lượng ngân sách RAM khi nhiều yêu cầu đăng nhập chạy đồng thời và xác định rủi ro từ chối dịch vụ.
- Thiết kế quy trình benchmark, giới hạn tài nguyên và nâng cấp hash an toàn.

## 2. Vì sao cần memory hardness?

Giả sử hệ thống lưu `SHA256(password)`. SHA-256 được thiết kế để xử lý dữ liệu nhanh, với dung lượng trạng thái nhỏ. Nếu bảng hash bị lộ, đối thủ có thể chạy rất nhiều phép băm mật khẩu ứng viên trên phần cứng của mình. Thêm salt ngẫu nhiên khiến kết quả cho các tài khoản khác nhau, nhưng **không làm riêng từng phép SHA-256 đủ chậm**.

Password KDF tăng chi phí của từng phép thử. Trong đó:

- **Time cost** tăng lượng công việc hoặc số lượt tính toán.
- **Memory cost** yêu cầu một vùng bộ nhớ làm việc đáng kể cho mỗi phép tính.
- **Memory hardness** là đặc tính thiết kế khiến việc giảm lượng bộ nhớ sử dụng có thể buộc thuật toán phải làm thêm công việc đáng kể hoặc chịu các đánh đổi khác.

Vì vậy, thuật toán memory-hard có thể khiến việc mở rộng lên hàng nghìn phép thử đồng thời đòi hỏi nhiều RAM/VRAM, băng thông bộ nhớ và năng lượng hơn. Đây là một cách gây áp lực lên **chi phí triển khai tấn công**, ngoài việc tăng số vòng tính toán.

### Minh họa ràng buộc khi thử song song

Giả sử một cấu hình KDF cần khoảng **64 MiB bộ nhớ làm việc** cho mỗi phép thử. Nếu muốn chạy đồng thời:

| Số phép thử đang chạy | Bộ nhớ làm việc theo phép nhân đơn giản |
| ---: | ---: |
| 1 | 64 MiB |
| 10 | 640 MiB |
| 100 | 6.400 MiB (tương đương 6,25 GiB) |
| 1.000 | 62,5 GiB |

Các con số chỉ là **ước lượng vùng nhớ KDF**, chưa tính bộ nhớ của hệ điều hành, runtime, thư viện, hàng đợi hoặc buffer. Chúng cũng không có nghĩa mọi cuộc tấn công đều bắt buộc giữ đúng mức đó: đối thủ có thể phân lượt xử lý, dùng nhiều thiết bị hoặc chấp nhận các **đánh đổi thời gian–bộ nhớ**. Bộ nhớ càng lớn không đồng nghĩa một cách cơ học với an toàn tuyệt đối.

## 3. CPU, GPU và đánh đổi thời gian–bộ nhớ

GPU và các bộ tăng tốc có thể thực hiện nhiều phép tính song song. Với hàm băm nhanh, việc nhân số lõi xử lý thường giúp tăng tốc thử đoán đáng kể. Một KDF memory-hard buộc mỗi phép thử cần thêm vùng nhớ làm việc và các lần truy cập dữ liệu, khiến **dung lượng/băng thông bộ nhớ** trở thành ràng buộc bên cạnh số lõi tính toán.

```mermaid
flowchart TD
    A["Đối thủ có bảng password hash và salt"] --> B["Tạo danh sách mật khẩu ứng viên"]
    B --> C["Muốn kiểm tra nhiều ứng viên đồng thời"]
    C --> D{"KDF yêu cầu bộ nhớ lớn?"}
    D -- "Không" --> E["Chủ yếu bị giới hạn bởi phép tính và phần cứng"]
    D -- "Có" --> F["Cần thêm bộ nhớ, băng thông và tài nguyên cho mỗi phép thử"]
    F --> G["Chạy ít phép song song hơn hoặc dùng thêm tài nguyên"]
    G --> H["Có thể chọn đánh đổi giảm bộ nhớ, tăng tính toán"]
    E --> I["Kiểm tra ứng viên với hash mục tiêu"]
    H --> I
```

**Time–memory trade-off** (đánh đổi thời gian–bộ nhớ) nghĩa là một cách triển khai hoặc tấn công có thể tiết kiệm bộ nhớ bằng việc tính lại một phần dữ liệu, nhưng phải trả thêm thời gian, phép tính hoặc chi phí khác. Các thuật toán memory-hard cố gắng làm cho những đánh đổi như vậy **đủ tốn kém**.

Điều này cần được hiểu chính xác:

1. Memory hardness **không khiến GPU bất lực**. GPU vẫn có VRAM và băng thông lớn; đối thủ có thể trang bị nhiều GPU hoặc phần cứng khác.
2. Không thể suy ra tốc độ của đối thủ chỉ từ số MiB cấu hình trên máy chủ. Cần xét thuật toán, phiên bản, tham số, hiệu quả triển khai, ngân sách và khả năng tối ưu phần cứng.
3. Mục tiêu là **tăng chi phí kinh tế và tài nguyên** của việc thử mật khẩu; không có cấu hình nào bảo đảm mật khẩu phổ biến sẽ không bị tìm ra ở phép thử đầu.
4. Việc chia bộ nhớ thành các khối và tạo phụ thuộc giữa các lần truy cập là một phần thiết kế của KDF. Chỉ tự cấp phát một mảng lớn cạnh lời gọi SHA-256 **không tạo ra** password KDF memory-hard.

## 4. Memory cost trong Argon2id

**Argon2id** là biến thể Argon2 được sử dụng phổ biến cho password hashing. Nó kết hợp các đặc điểm truy cập bộ nhớ nhằm cân bằng khả năng chống các kiểu tấn công liên quan đến bộ nhớ và hạn chế một số kênh rò rỉ qua mẫu truy cập. Khi chọn cho hệ thống mới, cần dùng thư viện được bảo trì thay vì tự triển khai thuật toán.

Ba tham số thường gặp:

| Tham số | Ý nghĩa | Đơn vị/diễn giải |
| --- | --- | --- |
| `m` hoặc `memory_cost` | Ngân sách bộ nhớ của một phép Argon2 | Thường biểu diễn bằng **KiB** trong định dạng PHC và các API phổ biến. |
| `t` hoặc `time_cost` | Số lượt xử lý bộ nhớ | Không phải số mili giây; cùng `t` có thể chạy nhanh/chậm khác nhau trên các máy. |
| `p` hoặc `parallelism` | Số làn xử lý song song | Ảnh hưởng cách chia công việc và hiệu năng; **không phải hệ số trực tiếp nhân tổng bộ nhớ `m`**. |

Ví dụ một chuỗi hash dạng PHC:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt_encoded>$<hash_encoded>
```

Ở đây:

- `m=65536` KiB = **64 MiB** bộ nhớ được cấu hình cho **toàn phép Argon2id**.
- `t=3` là số lượt xử lý.
- `p=1` là một làn song song.
- Các đoạn `<...>` là chỗ giữ chỗ, không phải salt hoặc hash thực.

Khi tăng `p` từ 1 lên 2 mà giữ nguyên `m`, **không được tự suy luận** bộ nhớ tổng từ 64 MiB thành 128 MiB. Argon2 phân bố bộ nhớ làm việc theo các làn; ngoài vùng nhớ thuật toán, triển khai thực tế còn có overhead và cách cấp phát riêng. Các tham số cũng có ràng buộc hợp lệ theo chuẩn/thư viện.

### Điều gì xảy ra khi tăng `m`?

Tăng `m` có thể làm một phép tính khó tổ chức hơn trên phần cứng có bộ nhớ hạn chế, song cũng khiến máy chủ xác minh hợp lệ cần cấp nhiều RAM hơn. Độ trễ tăng thế nào còn phụ thuộc `t`, `p`, băng thông bộ nhớ, số lõi và mức tranh chấp tài nguyên. Vì vậy **không có quy tắc “tăng gấp đôi `m` là bảo mật tăng gấp đôi”**.

Một cách so sánh khi benchmark là giữ hai tham số còn lại cố định và đo các mức, chẳng hạn `m=32768`, `65536`, `131072` KiB. Đây chỉ là **các điểm đo minh họa** (32, 64, 128 MiB), không phải mức bắt buộc hoặc khuyến nghị dùng cho mọi ứng dụng.

Ngoài ra, `m` là **mức bộ nhớ của một phép tính**, không phải dung lượng dùng để lưu một password hash trong cơ sở dữ liệu. Chuỗi hash đã lưu vẫn nhỏ; bộ nhớ lớn chỉ cần trong quá trình chạy hàm tạo/verify.

## 5. Memory cost trong scrypt

**scrypt** cũng là password KDF được thiết kế để yêu cầu đáng kể bộ nhớ khi tính toán. Các tham số thường dùng là:

| Tham số | Vai trò |
| --- | --- |
| `N` | Hệ số chi phí chính; trong giao diện scrypt thông dụng, `N` là lũy thừa của 2 và lớn hơn 1. |
| `r` | Kích thước khối tương đối, ảnh hưởng đáng kể đến vùng nhớ làm việc. |
| `p` | Tham số song song hóa công việc, làm thay đổi lượng phép tính; không mặc nhiên làm vùng nhớ chính nhân `p` trong mọi triển khai. |

Với cấu hình scrypt thông dụng, có thể ước lượng **vùng nhớ lớn chủ đạo** theo công thức:

\[
M_{\mathrm{core}}\approx128\times N\times r\ \text{byte}.
\]

Ví dụ, `N = 2^{15} = 32768`, `r = 8`:

\[
128\times32768\times8
=33\,554\,432\ \text{byte}
=32\ \text{MiB}.
\]

Đây **không phải tổng mức RAM thực tế chính xác** của mọi API: còn buffer, overhead, cách xử lý song song và bộ nhớ ứng dụng. `p` ảnh hưởng lượng công việc và cách triển khai; việc nhiều lời gọi scrypt đồng thời sẽ làm nhu cầu RAM tổng tăng theo số tác vụ thực sự đang chạy.

Không tự chấp nhận tham số `N, r, p` từ chuỗi dữ liệu chưa được kiểm soát mà không giới hạn, vì cấu hình vượt ngân sách RAM/CPU có thể làm treo quy trình xác minh. Hãy dùng thư viện đã được kiểm chứng và giới hạn những cấu hình được phép.

## 6. Đặt memory cost trong tương quan với các KDF khác

| Thuật toán | Đặc điểm về bộ nhớ | Cách hiệu chỉnh chi phí | Vị trí trong lựa chọn |
| --- | --- | --- | --- |
| **Argon2id** | Memory-hard, cho phép đặt ngân sách bộ nhớ và số lượt. | Chỉnh `m,t,p` đồng thời với benchmark latency, RAM và throughput. | Thường là lựa chọn ưu tiên cho hệ thống mới khi thư viện/hạ tầng hỗ trợ. |
| **scrypt** | Memory-hard với yêu cầu vùng nhớ lớn phụ thuộc `N,r`. | Chỉnh `N,r,p` và giới hạn tài nguyên. | Lựa chọn phù hợp khi không sử dụng được Argon2id hoặc có ràng buộc tương thích. |
| **bcrypt** | Chi phí chính gắn với tính toán và work factor, vùng nhớ tương đối nhỏ. | Chỉnh cost; tăng một bậc thường làm công việc xấp xỉ gấp đôi. | Phổ biến ở hệ thống cũ; cần chú ý giới hạn đầu vào 72 byte ở nhiều triển khai. |
| **PBKDF2-HMAC** | Không có tham số memory cost lớn tương đương Argon2id/scrypt. | Chỉnh số vòng lặp và lựa chọn PRF/HMAC. | Hữu ích khi có yêu cầu chuẩn hóa hoặc tương thích cụ thể. |
| **SHA-256 đơn lẻ** | Dùng vùng nhớ nhỏ, chạy nhanh. | Không có work factor chuẩn dành cho mật khẩu. | **Không dùng trực tiếp** để lưu mật khẩu, dù có ghép salt. |

Các thuật toán được thiết kế với mục đích và cấu trúc khác nhau. Không thể so sánh mức bảo vệ chỉ bằng các số như `m=65536`, `N=32768`, `cost=12` hay `iterations=600000`. Cần xem chuẩn, tình huống tấn công và phép đo tương ứng.

**Salt** là dữ liệu ngẫu nhiên, riêng cho từng password hash, được lưu kèm hash và không cần bí mật. Nó ngăn việc dùng chung kết quả băm sẵn giữa nhiều tài khoản, còn memory cost làm tăng chi phí của từng phép thử KDF. **Pepper** nếu có là bí mật bổ sung được quản lý tách khỏi cơ sở dữ liệu, có vai trò khác salt và không thể thay thế memory hardness.

## 7. Memory cost và ngân sách tài nguyên khi đăng nhập

Chi phí bộ nhớ không chỉ áp dụng cho đối thủ: máy chủ xác minh mật khẩu cũng phải thực hiện cùng KDF. Khi nhiều người đăng nhập đồng thời, số tác vụ KDF đang chạy có thể trở thành yếu tố quyết định sức chứa dịch vụ.

Giả sử một instance chạy Argon2id với `m=65536` KiB (64 MiB). Chỉ tính phần bộ nhớ thuật toán:

\[
M_{\mathrm{KDF,total}}\approx C\times64\ \text{MiB}
\]

trong đó `C` là số lời gọi KDF **đang sử dụng bộ nhớ cùng lúc**, không phải tổng số HTTP request trong hàng đợi.

| `C`: lời gọi đồng thời | RAM cho vùng KDF (ước lượng) |
| ---: | ---: |
| 8 | 512 MiB |
| 16 | 1 GiB |
| 32 | 2 GiB |
| 50 | 3,125 GiB |
| 100 | 6,25 GiB |

Một máy có 4 GiB RAM không nên tự giả định có thể chạy 50 phép verify 64 MiB đồng thời: hệ điều hành, runtime, truy vấn DB, hàng đợi và các request khác đều dùng bộ nhớ. Việc cấp phát hoặc giải phóng bộ nhớ của thư viện cũng có overhead. **Cần đo bộ nhớ cực đại của tiến trình**, thay vì chỉ nhân đúng `m` rồi coi đó là giới hạn tuyệt đối.

### Độ trễ và thông lượng là hai đại lượng khác nhau

Một phép verify mất 150 ms không có nghĩa máy chủ có thể phục vụ chính xác `1/0,15` yêu cầu mỗi giây. Khi có nhiều worker, throughput chịu ảnh hưởng của CPU, băng thông bộ nhớ, số lời gọi đồng thời, hàng đợi và tranh chấp tài nguyên.

Ví dụ, nếu đang có 40 lời gọi KDF hoạt động ở mức 64 MiB/lời gọi, vùng nhớ làm việc ước tính là 2,5 GiB. Nếu giới hạn KDF đang chạy chỉ là 8, những yêu cầu còn lại phải chờ trong hàng đợi có giới hạn hoặc bị điều tiết theo chính sách; không nên khởi chạy tất cả ngay lập tức.

### Bảo vệ khỏi quá tải do đăng nhập thất bại

Kẻ tấn công có thể liên tục gửi mật khẩu sai để buộc máy chủ chạy KDF tốn bộ nhớ, ngay cả khi chưa biết tài khoản thật. Vì vậy, khi tăng memory cost cần triển khai đồng thời:

1. **Rate limit đa tín hiệu** theo tài khoản, IP và dấu hiệu rủi ro để hạn chế đăng nhập tự động, tránh phụ thuộc duy nhất vào IP.
2. **Giới hạn số KDF thực sự chạy đồng thời**, kích thước hàng đợi, thời gian chờ và tổng ngân sách RAM.
3. **Giới hạn kích thước dữ liệu đầu vào và tham số KDF được phép**, đặc biệt khi phải hỗ trợ định dạng hash cũ.
4. **Giám sát độ trễ, lỗi cấp phát bộ nhớ, CPU/RAM, lỗi 429/503 và tỷ lệ đăng nhập thất bại** theo cách không ghi mật khẩu.
5. **Thông báo lỗi đăng nhập phù hợp**, tránh lộ tài khoản tồn tại và không tạo cơ chế khóa có thể bị lạm dụng để ngăn người dùng hợp lệ.

Khi xử lý tài khoản không tồn tại bằng dummy hash để giảm chênh lệch thời gian, thao tác giả lập KDF cũng tiêu tốn CPU/RAM. Thiết kế này phải nằm trong cùng ngân sách tài nguyên và giới hạn tốc độ của đường đăng nhập.

## 8. Đo và chọn memory cost trên môi trường thật

Một cấu hình “an toàn” còn phụ thuộc phần cứng, tình huống tải và mức bảo vệ cần đạt. Do đó không lấy duy nhất thông số từ laptop của lập trình viên làm quyết định production. Có thể dùng quy trình:

1. **Chọn điểm khởi đầu** dựa trên tài liệu bảo mật và phiên bản thư viện hiện hành, ví dụ OWASP Password Storage Cheat Sheet và RFC 9106 với Argon2id.
2. **Thử một số bộ tham số** trên nhóm máy giống production; thay `m` và đánh giá cùng `t,p` rõ ràng.
3. **Đo riêng lẻ** thời gian tạo hash và verify với dữ liệu thử, có warm-up và nhiều lần lặp để giảm nhiễu.
4. **Đo dưới tải thực tế**, ghi latency p50/p95/p99, throughput, RAM cực đại, CPU, mức chờ hàng đợi và lỗi khi quá tải.
5. **Kiểm tra kịch bản xấu**: nhiều yêu cầu sai cùng lúc, nhiều account, thao tác tạo/đổi mật khẩu, các phiên chạy trên máy cấu hình thấp.
6. **Chọn cấu hình phù hợp ngân sách** và ghi lại quyết định; xem lại theo chu kỳ khi phần cứng, thư viện, nguy cơ hoặc tải thay đổi.

### Ví dụ đo thời gian Argon2id bằng Python

Ví dụ sử dụng `argon2-cffi`. Các mức memory cost chỉ là **dữ liệu thử nghiệm minh họa**, cần cân nhắc khả năng RAM của máy thử. Mỗi lần hash tạo salt ngẫu nhiên riêng và dữ liệu mật khẩu thử do CSPRNG sinh, không dùng mật khẩu thật:

```python
from statistics import median
from time import perf_counter
import secrets

from argon2 import PasswordHasher
from argon2.low_level import Type


def measure_verify(memory_cost_kib: int, repeats: int = 8) -> float:
    hasher = PasswordHasher(
        type=Type.ID,
        memory_cost=memory_cost_kib,
        time_cost=3,
        parallelism=1,
        hash_len=32,
        salt_len=16,
    )
    demo_password = secrets.token_urlsafe(24)
    stored_hash = hasher.hash(demo_password)
    hasher.verify(stored_hash, demo_password)  # Warm-up

    durations_ms = []
    for _ in range(repeats):
        started = perf_counter()
        assert hasher.verify(stored_hash, demo_password)
        durations_ms.append((perf_counter() - started) * 1000)

    return median(durations_ms)


for mem_kib in [32 * 1024, 64 * 1024]:
    print(mem_kib // 1024, "MiB:", measure_verify(mem_kib), "ms median")
```

Đoạn code chỉ đo **thời gian verify đơn lẻ**, không đo RAM thực tế hoặc tính p95/p99 dưới tải. Để đánh giá memory cost, cần bổ sung số liệu **peak resident memory / working set** từ hệ điều hành hoặc hệ thống quan sát phù hợp. Công cụ đo bộ nhớ Python chỉ theo dõi cấp phát đối tượng Python có thể bỏ sót vùng nhớ native của thư viện Argon2. Không chạy benchmark tạo tải cao trên hệ thống production phục vụ người dùng.

### Bảng ghi nhận kết quả thử nghiệm

| Trường cần ghi | Ví dụ loại dữ liệu, không phải kết quả đo |
| --- | --- |
| KDF và phiên bản thư viện | Argon2id, phiên bản ứng dụng/thư viện |
| Tham số | `m`, `t`, `p` |
| Hạ tầng | Số core, giới hạn RAM, số instance/worker |
| Latency | Median, p95, p99 khi verify |
| Bộ nhớ | Peak RSS/working set của tiến trình, bộ nhớ KDF mỗi tác vụ |
| Tải | Số request/giây, số tác vụ KDF chạy đồng thời, độ sâu hàng đợi |
| Hành vi khi quá tải | Timeout, lỗi từ chối, số lần hạn chế tốc độ |
| Quyết định | Cấu hình được chấp nhận, lý do, ngày cần rà soát |

## 9. Memory cost trong vòng đời lưu và xác minh mật khẩu

Tham số bộ nhớ phải được lưu kèm hash hoặc trong metadata tương đương. Khi đăng nhập, verifier **đọc tham số của bản hash cũ**, không tự đổi `m` thành tham số mới rồi hy vọng kết quả khớp.

```mermaid
flowchart TD
    A["Người dùng nhập mật khẩu"] --> B["Lấy hash có algorithm, salt, m/t/p"]
    B --> C["Xác minh bằng tham số của hash đã lưu"]
    C --> D{"Mật khẩu đúng?"}
    D -- "Không" --> E["Trả lỗi đăng nhập chung và ghi nhận sự kiện"]
    D -- "Có" --> F{"Cấu hình hash đã cũ?"}
    F -- "Không" --> I["Tiếp tục kiểm tra tài khoản và MFA"]
    F -- "Có" --> G["Tạo hash mới với memory cost hiện hành, salt mới"]
    G --> H["Cập nhật có điều kiện dựa trên hash cũ"]
    H --> I
    I --> J["Chỉ cấp phiên khi mọi điều kiện đều đạt"]
```

Ví dụ API `argon2-cffi` hỗ trợ phát hiện hash cần nâng cấp:

```python
from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

current_hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=64 * 1024,
    time_cost=3,
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


def verify_and_prepare_upgrade(password: str, old_hash: str):
    try:
        current_hasher.verify(old_hash, password)
    except (exceptions.VerificationError, exceptions.InvalidHashError):
        return False, None

    if current_hasher.check_needs_rehash(old_hash):
        return True, current_hasher.hash(password)
    return True, None
```

Hàm trả `(True, new_hash)` khi mật khẩu đúng và hash cần nâng cấp, còn `(True, None)` nếu đã đáp ứng cấu hình. Khi lưu `new_hash`, ứng dụng nên cập nhật có điều kiện trên `old_hash` để không ghi đè mật khẩu vừa được đổi bởi một phiên khác. Việc rehash tạo **salt mới** cùng tham số mới.

Nếu bản ghi cũ dùng bcrypt, scrypt hoặc PBKDF2, phải xác minh bằng **đúng thuật toán/định dạng cũ**, sau đó mới tạo Argon2id hash từ mật khẩu vừa nhập. Không thể chuyển trực tiếp bản hash cũ thành hash Argon2id mà không biết mật khẩu. Với tài khoản lâu không đăng nhập, có thể cần quy trình đặt lại mật khẩu.

Việc tăng memory cost không phải giải pháp đủ khi mật khẩu yếu hoặc đã bị lộ. Phải kết hợp mật khẩu khó đoán, kiểm tra mật khẩu phổ biến/đã rò rỉ, salt ngẫu nhiên, MFA và quản lý phiên phù hợp.

## 10. Sai lầm thường gặp và cách xử lý

| Sai lầm | Hậu quả hoặc hiểu lầm | Cách làm phù hợp |
| --- | --- | --- |
| “Memory-hard nghĩa là GPU không thể dò mật khẩu.” | GPU vẫn có VRAM và đối thủ có thể đầu tư nhiều phần cứng. | Đánh giá theo chi phí tấn công thực tế; tránh hứa hẹn an toàn tuyệt đối. |
| “Tăng `p` Argon2id từ 1 lên 2 làm tổng RAM `m` tăng gấp đôi.” | Nhầm mức song song với tham số tổng bộ nhớ. | Đọc đúng đơn vị `m`, cách chia làn và đo overhead thực tế. |
| “Memory cost là kích thước bản hash lưu trong DB.” | Hash được lưu nhỏ hơn nhiều so với vùng RAM lúc tính toán. | Phân biệt dữ liệu lưu trữ với tài nguyên tính KDF. |
| “Đã có 16 byte salt nên không cần memory cost.” | Salt không ngăn thử mật khẩu phổ biến của một bản ghi. | Kết hợp salt riêng với password KDF và mật khẩu khó đoán. |
| “Càng tăng RAM càng tốt.” | Có thể gây OOM/DoS khi nhiều người cùng đăng nhập. | Benchmark và giới hạn số phép tính đồng thời. |
| “Chỉ nhân `N*r*p` là có RAM chính xác của scrypt.” | Công thức vùng nhớ chủ đạo phụ thuộc chủ yếu vào `N,r`; còn overhead và cách xử lý `p`. | Dùng công thức ước lượng đúng rồi đo peak memory. |
| “Dùng tham số của cấu hình hiện tại để verify tất cả hash cũ.” | Có thể xác minh sai hoặc làm tài khoản cũ không đăng nhập được. | Lấy thuật toán, salt và tham số từ từng hash; rehash sau khi mật khẩu đúng. |
| “Bảo vệ khỏi dò đoán ngoại tuyến bằng rate limit đăng nhập.” | Rate limit không hạn chế phép thử trên bản hash bị đánh cắp. | Dùng KDF phù hợp; bảo vệ riêng đường đăng nhập và dữ liệu xác thực. |
| “Một lần verify mất 200 ms, nên tốc độ đoán của đối thủ chỉ là 5 lần/giây.” | Bỏ qua nhiều lõi, GPU, phần cứng phân tán và tối ưu tấn công. | Xem 200 ms là số liệu phía máy chủ, không phải giới hạn toàn cục của đối thủ. |

## 11. Bài tập tình huống

**Tình huống A — Server thiếu RAM sau khi đổi cấu hình.** Một dịch vụ tăng `m` của Argon2id từ 64 lên 128 MiB và cho phép 60 phép verify chạy đồng thời.

*Phân tích:* Chỉ vùng nhớ KDF đã có thể cần khoảng **7,5 GiB**, chưa kể runtime, DB và các dịch vụ khác. Cần kiểm tra số lời gọi đang hoạt động, ngân sách RAM mỗi instance, giới hạn đồng thời và thời gian chờ. Việc giảm đồng thời hoặc điều chỉnh tham số theo benchmark có thể cần thiết.

**Tình huống B — Người dùng có mật khẩu `123456`.** Hash được lưu bằng Argon2id với `m` lớn và salt riêng.

*Phân tích:* Memory cost làm phép thử đắt hơn, nhưng nếu đối thủ kiểm tra đúng mật khẩu ở ứng viên đầu tiên, họ vẫn tìm được mật khẩu rất sớm. Cần chặn mật khẩu phổ biến/đã bị lộ, khuyến khích mật khẩu dài, duy nhất và bổ sung MFA.

**Tình huống C — So sánh hai phương án trên laptop.** PBKDF2 và Argon2id đều mất 120 ms cho một phép verify; đội dự án kết luận hai phương án có sức chống GPU giống nhau.

*Phân tích:* Cùng latency trên CPU không chứng minh cùng chi phí tấn công. Argon2id có ràng buộc bộ nhớ, còn PBKDF2 chủ yếu dùng vòng lặp tính toán; phải đánh giá thêm đặc tính thuật toán, phần cứng và khả năng mở rộng tấn công.

**Tình huống D — Tài khoản cũ không đăng nhập sau khi cập nhật memory cost.** Ứng dụng tạo một hash Argon2id mới bằng salt mới và so chuỗi với bản hash cũ.

*Phân tích:* Dùng API `verify` để đọc tham số và salt từ bản hash đã lưu. Chỉ sau khi xác minh đúng mới tạo hash với memory cost mới và salt mới, rồi cập nhật có điều kiện.

### Checklist triển khai memory cost

- [ ] Hiểu memory hardness như một cách tăng chi phí tấn công, không phải cam kết GPU không thể xử lý.
- [ ] Chọn password KDF phù hợp, ưu tiên Argon2id khi thư viện và hạ tầng hỗ trợ; dùng salt ngẫu nhiên riêng cho mỗi hash.
- [ ] Phân biệt `m,t,p` của Argon2id và `N,r,p` của scrypt; dùng đúng đơn vị bộ nhớ.
- [ ] Ước lượng bộ nhớ làm việc và đo peak RAM, latency, throughput khi có nhiều verify đồng thời.
- [ ] Giới hạn tốc độ, độ dài đầu vào, số tác vụ KDF đang chạy và kích thước hàng đợi.
- [ ] Kiểm tra giới hạn hợp lệ của tham số KDF đọc từ dữ liệu lưu trữ.
- [ ] Lưu thuật toán/phiên bản/chi phí/salt trong hash hoặc metadata có phiên bản để xác minh lâu dài.
- [ ] Nâng cấp hash khi mật khẩu được xác minh đúng, tạo salt mới và cập nhật có điều kiện.
- [ ] Kết hợp phòng thủ ngoại tuyến với mật khẩu mạnh, bảo vệ backup, MFA và giám sát đăng nhập.
- [ ] Đánh giá lại cấu hình khi lượng người dùng, phần cứng hoặc hướng dẫn bảo mật thay đổi.

## 12. Ghi nhớ

**Memory cost là ngân sách bộ nhớ của phép tạo hoặc xác minh password hash.** Với Argon2id và scrypt, mức tiêu thụ bộ nhớ được dùng như một nguồn lực khiến việc kiểm tra nhiều mật khẩu song song trở nên đắt đỏ hơn. Nó bổ sung cho time cost và salt trong mô hình chống dò đoán ngoại tuyến, nhưng không thay thế độ khó đoán của mật khẩu.

Máy chủ hợp lệ cũng trả cùng chi phí bộ nhớ, nên mỗi quyết định tăng `m` hoặc `N,r` phải đi kèm phép đo dưới tải, ngân sách RAM, giới hạn KDF đồng thời và biện pháp chống DoS. Hệ thống phải xác minh từng bản hash bằng tham số đã lưu, sau đó nâng cấp lên cấu hình mới khi có mật khẩu đúng.

### Tài liệu tham khảo

- RFC 9106, [Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106) — thiết kế, tham số bộ nhớ, thời gian và mức song song của Argon2.
- RFC 7914, [The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — cơ chế và tham số `N,r,p` của scrypt.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — lựa chọn KDF, hiệu chỉnh work factor và di chuyển hash.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — bảo vệ và xác minh mật khẩu.
