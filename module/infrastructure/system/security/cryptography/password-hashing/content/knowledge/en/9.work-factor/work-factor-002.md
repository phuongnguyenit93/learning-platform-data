# Cost parameter

Khi lưu mật khẩu bằng một thuật toán chuyên dụng, hệ thống không chỉ chọn tên thuật toán mà còn phải **cấu hình chi phí của mỗi lần tạo và xác minh hash**. Chi phí quá thấp khiến kẻ tấn công có bản sao cơ sở dữ liệu thử rất nhiều mật khẩu ngoại tuyến; chi phí quá cao làm ứng dụng đăng nhập chậm, tốn CPU hoặc bộ nhớ, thậm chí dễ bị gây quá tải. Những giá trị như `m=65536,t=3,p=1`, `cost=12` hay `iterations=600000` là gì và nên lựa chọn chúng ra sao?

Bài **“Cost parameter”** thuộc chương **Work factor** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Phạm vi module gồm bảo vệ mật khẩu trước tấn công dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành sử dụng salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. Bài này tập trung vào cách đọc, chọn, đo lường và quản lý **tham số chi phí** để cân bằng bảo mật và năng lực vận hành.

## 1. Cost parameter là gì?

**Cost parameter** (tham số chi phí) là giá trị cấu hình quy định tài nguyên mà một thuật toán password hashing hoặc password-based KDF sử dụng cho một lần tính. Tùy thuật toán, tài nguyên đó có thể là:

- **Thời gian và phép tính CPU:** nhiều bước lặp hoặc nhiều lượt xử lý hơn.
- **Bộ nhớ (RAM):** giữ và truy cập một vùng nhớ đủ lớn trong lúc tính, gây khó khăn hơn cho một số cách tăng tốc đoán mật khẩu bằng phần cứng chuyên dụng.
- **Độ song song:** số làn xử lý/luồng hoặc cách chia công việc, ảnh hưởng cả thời gian chạy và nhu cầu tài nguyên.

Giá trị tổng quát thường được gọi là **work factor**. Một số thuật toán có một tham số chủ đạo, một số có nhiều tham số không thể gộp thành một con số duy nhất.

```mermaid
flowchart LR
    P[Mật khẩu người dùng] --> KDF[Password hashing: thuật toán + salt + cost]
    S[Salt riêng cho mỗi hash] --> KDF
    C[Cost parameters] --> KDF
    KDF --> V[Password verifier lưu ở DB]
    V --> A[Đối tượng có bản sao verifier]
    A --> G[Thử mật khẩu đoán ngoại tuyến]
    G -->|Mỗi ứng viên phải chạy KDF| KDF2[Tốn tài nguyên theo cost]
```

**Cost không làm mật khẩu có thêm entropy.** Một PIN sáu chữ số được chọn đều vẫn có một triệu khả năng bất kể dùng Argon2id hay PBKDF2. Cost chỉ thay đổi **chi phí mỗi phép thử**. Salt ngẫu nhiên riêng cho từng hash làm giảm khả năng dùng chung kết quả tính sẵn giữa các tài khoản, nhưng salt cũng không làm mật khẩu gốc khó đoán hơn.

### Vì sao SHA-256 chạy một lần không đủ?

SHA-256 và SHA-512 là các hàm hash mật mã **được thiết kế để chạy nhanh**. Việc lưu `SHA-256(password)`, kể cả khi tự thêm một salt, không mang lại work factor điều chỉnh được như password hasher chuyên dụng. Kẻ tấn công có hash bị lộ có thể tự thử ứng viên mà không gọi API đăng nhập.

Đối với mật khẩu, cần thuật toán dành riêng cho việc lưu password verifier như **Argon2id, scrypt, bcrypt hoặc PBKDF2** với salt và tham số phù hợp. Mã hóa mật khẩu bằng khóa có thể giải mã cũng không thay thế việc dùng password hashing: hệ thống xác thực chỉ cần **kiểm tra tính đúng**, không cần khôi phục mật khẩu cũ.

## 2. Cost parameter của từng thuật toán có nghĩa gì?

| Thuật toán | Tham số chi phí thường gặp | Tác dụng chính | Điểm dễ nhầm |
| --- | --- | --- | --- |
| **Argon2id** | `m` (bộ nhớ), `t` (số lượt xử lý), `p` (mức song song) | Tốn bộ nhớ và tính toán có điều chỉnh | `m` thường tính bằng **KiB**; `p` không có nghĩa dùng `p × m` RAM |
| **bcrypt** | `cost` (work factor, còn gọi `rounds` trong một số API) | Chi phí tính toán tăng theo lũy thừa hai | Tăng cost thêm 1 thường gần **gấp đôi** công việc, không tăng tuyến tính |
| **scrypt** | `N` (CPU/memory cost), `r` (block size), `p` (parallelization) | Điều chỉnh chi phí bộ nhớ và tính toán | `N` thường phải là lũy thừa của 2; `p` khác vai trò với `p` của Argon2id |
| **PBKDF2** | Số vòng lặp `iterations`, lựa chọn PRF như HMAC-SHA-256 | Tăng số lần tính toán PRF | Không có tham số bộ nhớ lớn tương đương Argon2id hay scrypt |

Những tham số này **không có cùng đơn vị đo**. Không thể kết luận “bcrypt cost 12 mạnh hơn Argon2id t=3” hoặc “PBKDF2 600.000 vòng tương đương scrypt N=16.384” chỉ từ các con số. Muốn so sánh phải xác định kiểu tấn công, phần cứng, thuật toán, cấu hình đầy đủ và cả mức tải hợp lệ.

### 2.1. Argon2id: `m`, `t` và `p`

Một verifier Argon2id thường có dạng PHC như sau (đây là **mẫu định dạng**, các trường giữ chỗ không phải hash dùng được):

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<hash>
              │       │   │
              │       │   └─ p: số làn/độ song song
              │       └───── t: số lượt xử lý
              └───────────── m: dung lượng bộ nhớ theo KiB
```

- **`m` / memory cost:** kích thước vùng nhớ của một lần thực hiện, thường được biểu diễn bằng KiB. Ví dụ `m=65536` nghĩa là khoảng **64 MiB** bộ nhớ làm việc, chưa tính chi phí phụ của tiến trình và thư viện.
- **`t` / time cost:** số lượt xử lý qua vùng nhớ. Tăng `t` thường làm tăng thời gian và số phép tính, nhưng tỷ lệ thời gian thực tế còn phụ thuộc phần cứng và cài đặt.
- **`p` / parallelism:** độ song song của phép tính. Tăng `p` có thể thay đổi việc phân công CPU và độ trễ; đây không phải phép nhân đơn giản lên tổng `m`. Một lần Argon2id vẫn dùng vùng nhớ tổng được cấu hình bằng `m`, cộng chi phí triển khai.

Argon2id là lựa chọn thường được ưu tiên cho **hệ thống mới** khi thư viện và hạ tầng hỗ trợ phù hợp. Để tăng chi phí tấn công, không nên chỉ tăng `t` rồi bỏ qua bộ nhớ. Một vùng nhớ lớn làm việc nhân rộng hàng loạt phép thử khó khăn hơn trong nhiều mô hình phần cứng; song mục tiêu cụ thể vẫn cần được đánh giá bằng khuyến nghị mới và benchmark.

**Lưu ý vận hành:** hai máy chủ có cùng `m, t, p` có thể có độ trễ khác nhau. Tham số `p` còn ảnh hưởng đến mức chiếm dụng luồng xử lý. Cần đo cả **độ trễ một lần xác minh** lẫn **thông lượng và RAM khi nhiều lần xác minh chạy đồng thời**.

### 2.2. bcrypt: cost tăng theo lũy thừa hai

Verifier bcrypt thường chứa phiên bản và work factor ở đầu chuỗi:

```text
$2b$12$<phần-salt-và-hash-bcrypt-được-mã-hóa>
    └─ cost = 12
```

Một phép gần đúng hữu ích là lượng công việc cốt lõi tỷ lệ với **`2^cost`**. Vì vậy:

| Cost bcrypt | Mức công việc tương đối với cost 10 |
| ---: | ---: |
| 10 | `1×` |
| 11 | `2×` |
| 12 | `4×` |
| 13 | `8×` |
| 14 | `16×` |

Đây là **tỷ lệ lý thuyết về công việc**, không phải số mili giây đo được hoặc cam kết mọi thư viện đều chạy đúng tỷ lệ đó. Bcrypt thường có giới hạn đầu vào **72 byte** (khác 72 ký tự Unicode); cần hiểu cách thư viện xử lý mật khẩu dài và tuyệt đối tránh cắt chuỗi âm thầm.

Không nên gọi tùy tiện tham số `rounds=12` là “12 vòng xử lý” như PBKDF2. Trong nhiều API bcrypt, `rounds` chính là số mũ cost; cách tên biến được đặt dễ gây nhầm.

### 2.3. scrypt: `N`, `r` và `p`

Với scrypt, các tham số thường là:

- **`N`:** CPU/memory cost, thường là một số lũy thừa của hai và lớn hơn 1.
- **`r`:** tham số *block size*, ảnh hưởng kích thước bộ nhớ của phép tính.
- **`p`:** tham số song song/tổ chức tính toán, làm tăng lượng công việc cần thực hiện theo cấu hình.

Một phép ước lượng phổ biến về lượng bộ nhớ chính mà một scrypt invocation sử dụng là:

```text
RAM chính (byte) ≈ 128 × N × r

Ví dụ minh họa:
N = 2^15 = 32768, r = 8
RAM chính ≈ 128 × 32768 × 8 = 33.554.432 byte ≈ 32 MiB
```

Đây là **ước lượng cho phần bộ nhớ chính**, chưa tính overhead, buffer và chiến lược thực thi của thư viện. `p` ảnh hưởng đến tổng công việc và có thể ảnh hưởng bộ nhớ thực tế khi thư viện thực thi các nhánh song song. Không được xem công thức ước lượng này là hạn mức RAM tuyệt đối trong production.

### 2.4. PBKDF2: số vòng lặp và PRF

PBKDF2 lặp một *pseudorandom function* (PRF), thường là **HMAC-SHA-256**, để dẫn xuất kết quả từ mật khẩu và salt. Với cùng PRF, độ dài đầu ra và nền tảng chạy, tăng `iterations` thường làm thời gian tính toán tăng xấp xỉ tuyến tính.

```text
PBKDF2-HMAC-SHA-256:
password + salt + iterations + dkLen -> derived key

300.000 vòng  -> mốc so sánh 1×
600.000 vòng  -> gần 2× lượng công việc PRF
900.000 vòng  -> gần 3× lượng công việc PRF
```

Các giá trị này **chỉ để giải thích tỷ lệ**, không phải khuyến nghị triển khai hiện hành. Số vòng lặp phải được lựa chọn theo chuẩn/khuyến nghị cập nhật, yêu cầu tương thích hoặc tuân thủ và kết quả đo thực tế. Đổi PRF, độ dài khóa đầu ra hoặc nền tảng chạy có thể làm phép so sánh đơn giản không còn chính xác.

PBKDF2 có thể cần dùng trong những môi trường có yêu cầu chuẩn hóa cụ thể. Tuy nhiên, do chi phí chủ yếu là tính toán, bài toán chống thử đoán bằng GPU/ASIC có đặc tính khác Argon2id và scrypt. “Nhiều vòng lặp hơn” không đồng nghĩa với “có cùng khả năng chống dò trên phần cứng chuyên dụng”.

## 3. Cost làm thay đổi hiệu quả dò đoán ngoại tuyến như thế nào?

Giả sử một bản sao bảng người dùng bị lộ gồm **hash, salt, tên thuật toán và tham số**. Đối tượng tấn công có thể chọn một mật khẩu dự đoán, chạy lại thuật toán với salt và cost đã lưu, rồi so sánh kết quả. Vì toàn bộ phép thử diễn ra trên phần cứng của họ, **rate limiting ở API đăng nhập không trực tiếp ngăn được**.

Mối quan hệ khái niệm:

```text
Ngân sách thử đoán cố định:
  cost mỗi phép thử tăng  ->  số ứng viên thử được thường giảm

Mật khẩu được chọn ngẫu nhiên và đều từ N khả năng:
  thử q ứng viên khác nhau -> xác suất đoán đúng = min(q / N, 1)
```

Tuy nhiên, không thể tính tốc độ tấn công thật chỉ bằng cách lấy độ trễ trên **một CPU máy chủ** rồi nhân số giây. Đối tượng tấn công có thể dùng nhiều máy, GPU hoặc phần cứng khác; hiệu quả song song, dung lượng RAM, băng thông bộ nhớ và chi phí năng lượng cũng ảnh hưởng. Trên mật khẩu do người dùng tự chọn, những ứng viên phổ biến thường được thử trước nên xác suất đoán thành công không đơn giản là `q/N`.

**Vì vậy, cost có tác dụng khi mật khẩu chưa bị đoán ngay bằng một số ứng viên đầu tiên.** Thuật toán tốn tài nguyên không bù được mật khẩu quá phổ biến, mật khẩu dùng lại ở nơi khác hoặc mật khẩu gốc đã nằm trong log.

## 4. Cost cao nhất có phải luôn là lựa chọn tốt nhất?

**Không.** Máy chủ cần chạy thuật toán khi người dùng đăng ký, đăng nhập, đổi và đặt lại mật khẩu. Cost càng cao, mỗi yêu cầu hợp lệ càng chiếm tài nguyên lâu hoặc nhiều hơn. Nếu cho phép vô hạn yêu cầu xác minh đồng thời, hệ thống có thể bị nghẽn ngay cả khi sử dụng thuật toán mạnh.

Ví dụ về **ngân sách bộ nhớ**: giả sử mỗi lần Argon2id cấu hình khoảng 64 MiB RAM chính. Nếu có 200 phép xác minh chạy đồng thời, chỉ phần bộ nhớ làm việc đã khoảng:

```text
200 × 64 MiB = 12.800 MiB ≈ 12,5 GiB
```

Chưa tính web server, runtime, connection pool, hàng đợi, bộ nhớ phụ của thư viện hay các tiến trình khác. Ví dụ không khẳng định ứng dụng nào sẽ thật sự có 200 phép hash đồng thời; nó cho thấy **số yêu cầu được nhận cùng lúc là một tham số bảo mật vận hành**, đặc biệt với KDF dùng nhiều bộ nhớ.

Một cấu hình hữu dụng cần cân bằng đồng thời:

| Yếu tố | Câu hỏi cần trả lời |
| --- | --- |
| **Độ trễ đăng nhập** | Một người dùng hợp lệ sẽ đợi bao lâu ở p50, p95 và p99? |
| **Thông lượng thực tế** | Mỗi instance xử lý được bao nhiêu lần verify/giây khi tải tăng? |
| **RAM và CPU cao điểm** | Nhiều phép hash song song có vượt giới hạn container hoặc máy chủ không? |
| **Khả năng chống dò đoán ngoại tuyến** | Tham số có đủ lớn theo khuyến nghị hiện hành và mô hình đe dọa không? |
| **Tính sẵn sàng** | Nếu xuất hiện đợt login lỗi lớn, hệ thống có giữ được tài nguyên cho lưu lượng hợp lệ không? |
| **Khả năng triển khai đa nền tảng** | Các node, thư viện và phiên bản có xác minh đúng verifier của nhau không? |
| **Khả năng nâng cấp** | Có lưu algorithm/version/cost và hỗ trợ rehash mà không khóa người dùng không? |

Không có một số mili giây tối ưu dùng cho mọi sản phẩm. Một ứng dụng dùng máy chủ nhỏ, giới hạn RAM chặt sẽ khác dịch vụ phân tán với phần cứng chuyên dụng; các yêu cầu tuân thủ cũng có thể giới hạn lựa chọn thuật toán. Nếu có **SLO đăng nhập** (ví dụ mục tiêu độ trễ đầu-cuối), phải dành ngân sách cho mạng, DB, MFA, xử lý ứng dụng và password verification, không dành hết cho KDF.

## 5. Quy trình chọn cost có thể kiểm chứng

### Bước 1 — Xác định thuật toán và các ràng buộc

Ưu tiên thuật toán password hashing được duy trì và phù hợp yêu cầu tổ chức. **Argon2id** thường là lựa chọn ưu tiên cho hệ thống mới; **scrypt** là một lựa chọn dùng nhiều bộ nhớ; **bcrypt** và **PBKDF2** cần được cấu hình phù hợp và có trường hợp phải duy trì để tương thích hoặc tuân thủ.

Ghi rõ phiên bản thư viện, kiến trúc CPU, memory limit mỗi instance, số lượt đăng nhập dự kiến, tỷ lệ reset/đổi mật khẩu và yêu cầu về độ trễ. Lấy mức tham số khởi đầu từ **tài liệu khuyến nghị được cập nhật**, không suy ra từ các con số minh họa trong bài này.

### Bước 2 — Đo riêng hash và verify trên phần cứng thực tế

Đo **tạo hash** khi đăng ký/đổi mật khẩu và **verify** khi đăng nhập. Phải thử cùng loại máy, container, bản thư viện và cấu hình giống production nhất có thể. Đo nhiều lần sau khi làm nóng tiến trình để quan sát biến động. Dùng dữ liệu thử nghiệm và không ghi mật khẩu thật ra log.

Đối với Argon2id hoặc scrypt, đo thêm mức dùng bộ nhớ; đối với bcrypt và PBKDF2, đo CPU, thông lượng và độ trễ. Việc chỉ lấy một phép đo duy nhất có thể bỏ qua dao động do CPU throttling, GC, tranh chấp tài nguyên và tải nền.

### Bước 3 — Kiểm tra tải đồng thời, giới hạn tài nguyên

Benchmark từng request **chưa đủ**. Tăng dần mức đồng thời và quan sát p50/p95/p99, CPU, bộ nhớ, số request bị từ chối, timeout và độ dài hàng đợi. Với thuật toán memory-hard, số phép hash **đang chạy** phải được giới hạn theo RAM thực tế.

Tính trước giới hạn tổng gần đúng từ:

```text
RAM khả dụng cho hashing
-------------------------  ≈ số phép hashing đồng thời tối đa về RAM
RAM mỗi phép hashing
```

Đây chỉ là **giới hạn tài nguyên sơ bộ**; còn CPU, băng thông bộ nhớ, overhead và các thành phần ứng dụng khác. Thực tế nên dành biên an toàn, giới hạn worker/queue và thử tình huống nhiều yêu cầu sai liên tiếp.

### Bước 4 — Chọn cấu hình và giám sát sau triển khai

Chọn cấu hình đáp ứng yêu cầu an ninh và vẫn nằm trong giới hạn độ trễ/tài nguyên đã đo. Giám sát những chỉ số như thời gian verify, CPU, RAM, OOM, tỷ lệ timeout, tốc độ đăng nhập lỗi và số lần nâng cấp hash. Khi thay đổi hạ tầng hoặc tăng lưu lượng, benchmark lại; khi phần cứng và hướng dẫn an ninh thay đổi, xem xét **nâng cost**.

```mermaid
flowchart TD
    A[Chọn thuật toán và ràng buộc] --> B[Tham khảo khuyến nghị hiện hành]
    B --> C[Chọn bộ cost ứng viên]
    C --> D[Benchmark hash và verify]
    D --> E[Kiểm thử tải đồng thời và giới hạn RAM]
    E --> F{Đạt yêu cầu bảo mật, độ trễ và tài nguyên?}
    F -->|Chưa| G[Điều chỉnh cost hoặc năng lực hạ tầng]
    G --> C
    F -->|Đạt| H[Triển khai, giám sát và lên kế hoạch rehash]
```

## 6. Thực hành đo cost của Argon2id bằng Python

Ví dụ dưới đây sử dụng thư viện `argon2-cffi` để thử hai cấu hình **minh họa**, tạo hash, verify rồi in độ trễ đo được bằng `time.perf_counter()`. Không có số mili giây được ghi sẵn vì chúng phụ thuộc máy chạy. **Đây là ví dụ đo một luồng**, chưa thay thế kiểm thử tải đồng thời hay đánh giá tham số production.

```python
from statistics import median
from time import perf_counter

from argon2 import PasswordHasher

SAMPLE_PASSWORD = "example-only-randomized-password"

# memory_cost tính theo KiB. Đây là bộ cấu hình LAB để so sánh,
# KHÔNG phải một khuyến nghị cố định cho production.
CONFIGS = [
    {"name": "A", "memory_cost": 32768, "time_cost": 2, "parallelism": 1},
    {"name": "B", "memory_cost": 65536, "time_cost": 3, "parallelism": 1},
]


def percentile_nearest_rank(samples, fraction):
    ordered = sorted(samples)
    index = max(0, min(len(ordered) - 1, int((len(ordered) * fraction) + 0.999999) - 1))
    return ordered[index]


for cfg in CONFIGS:
    ph = PasswordHasher(
        memory_cost=cfg["memory_cost"],
        time_cost=cfg["time_cost"],
        parallelism=cfg["parallelism"],
        hash_len=32,
        salt_len=16,
    )
    make_ms = []
    verify_ms = []

    # Số mẫu nhỏ để minh họa cách đo; thống kê tải thật cần nhiều mẫu hơn.
    for _ in range(8):
        begin = perf_counter()
        verifier = ph.hash(SAMPLE_PASSWORD)
        make_ms.append((perf_counter() - begin) * 1000)

        begin = perf_counter()
        verified = ph.verify(verifier, SAMPLE_PASSWORD)
        verify_ms.append((perf_counter() - begin) * 1000)
        assert verified is True

    print(
        cfg["name"],
        "create_median_ms=", round(median(make_ms), 1),
        "verify_median_ms=", round(median(verify_ms), 1),
        "verify_p95_rough_ms=", round(percentile_nearest_rank(verify_ms, 0.95), 1),
    )
```

Trong ví dụ này, phép đo p95 với tám mẫu chỉ là **phép minh họa thống kê**, không đủ để công bố SLO. Trong thực tế cần nhiều mẫu, thử điều kiện máy nóng/lạnh, kiểm thử cạnh tranh CPU và RAM, giám sát tần suất OOM, đánh giá thêm năng lực chịu tải khi có đăng nhập thất bại. Khi ghi telemetry, chỉ ghi **thời gian và chỉ số tài nguyên**, không ghi mật khẩu hoặc nguyên chuỗi verifier.

**Không lấy tỷ lệ thời gian A/B rồi kết luận tốc độ tấn công ngoại tuyến cũng có đúng tỷ lệ ấy.** Đối tượng tấn công có thể sử dụng phần cứng khác và tối ưu đa mục tiêu. Benchmark giúp hiểu khả năng chịu tải hệ thống hợp lệ; mô hình rủi ro offline cần xem xét thêm sức mạnh phần cứng của đối tượng tấn công.

## 7. Cost được lưu ở đâu và khi nào cần nâng cấp?

**Cost phải được lưu cùng password verifier**, hoặc được mã hóa trong một cấu trúc dữ liệu tham chiếu không nhập nhằng. Thư viện cần biết chính xác thuật toán, phiên bản, salt và các tham số đã dùng để tạo hash cũ, vì thay cost mà không tính lại hash sẽ làm xác minh thất bại.

Ví dụ Argon2id lưu tất cả metadata trong **một chuỗi PHC**:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<hash>
```

Với bcrypt, cost thường nằm trong chuỗi **modular crypt** như `$2b$12$...`. Với PBKDF2 hoặc scrypt, định dạng lưu do thư viện và ứng dụng quyết định; phải giữ đủ PRF, số vòng/tham số, salt, phiên bản và hash. Salt và cost **không cần giữ bí mật**. Cần hạn chế quyền đọc toàn bộ verifier vì nếu nó bị lấy cắp, đối tượng tấn công có dữ liệu để đoán ngoại tuyến.

### Rehash khi người dùng đăng nhập thành công

Khi cập nhật cost, những tài khoản đang lưu hash cũ vẫn cần đăng nhập được. Luồng chuyển đổi thông thường:

1. Đọc verifier và sử dụng **tham số cũ được ghi trong verifier** để xác minh mật khẩu vừa nhập.
2. Nếu sai, trả thông báo chung và áp dụng kiểm soát đăng nhập; không tạo hash mới từ mật khẩu chưa được xác minh.
3. Nếu đúng, kiểm tra xem thuật toán/phiên bản/cost có cần nâng cấp không.
4. Khi cần, tạo verifier **mới** từ mật khẩu vừa được xác minh với salt ngẫu nhiên mới và cost hiện tại.
5. Lưu thay thế bằng thao tác cập nhật có điều kiện hoặc giao dịch để không ghi đè một thay đổi mật khẩu khác vừa xảy ra.

```text
saved = database.get_verifier(user_id)
ok = password_hasher.verify(saved, password_input)

if not ok:
    return generic_login_failure()

if policy.needs_rehash(saved):
    fresh = password_hasher.hash(password_input)  # salt, cost mới
    database.compare_and_swap_verifier(user_id, old=saved, new=fresh)

continue_authentication_and_establish_session()
```

Đây là **mã giả**; API `verify`, `needs_rehash` và cách xử lý ngoại lệ khác nhau theo thư viện. Cần tránh tiết lộ tài khoản có tồn tại qua lỗi hoặc thời gian xử lý, và giới hạn việc gọi KDF tốn tài nguyên bằng các kiểm soát thích hợp.

**Không thể đổi cost của hash cũ chỉ bằng sửa trường metadata.** Nếu thiếu mật khẩu gốc, muốn tạo verifier theo cost mới thường phải đợi người dùng xác minh thành công hoặc yêu cầu đặt lại mật khẩu qua kênh phục hồi hợp lệ. Những tài khoản không đăng nhập lâu cần chính sách chuyển đổi rõ ràng.

### Triển khai nhiều phiên bản và nhiều node

Khi hệ thống có nhiều instance, cần đảm bảo mỗi instance hiểu các verifier được tạo bởi các phiên bản được hỗ trợ. Nếu một node bắt đầu sinh hash theo cost mới trong khi node khác chưa thể verify định dạng mới, người dùng sẽ gặp lỗi đăng nhập ngẫu nhiên.

Cách triển khai an toàn thường là **triển khai khả năng đọc/verify định dạng mới trước**, sau đó mới bật chính sách tạo hash mới và theo dõi tỷ lệ chuyển đổi. Không lưu cost như một biến toàn cục duy nhất rồi áp dụng lại cho mọi hash đời cũ: chính **metadata của từng verifier** mới mô tả cách xác minh chính xác.

## 8. Cost và kiểm soát tấn công online là hai lớp phòng vệ khác nhau

Một tấn công **offline** sẽ không đi qua hệ thống rate limiting. Khi hash đã bị lộ, tăng cost giúp tăng tài nguyên kẻ tấn công cần bỏ ra cho mỗi phép thử. Ngược lại, một tấn công **online** dùng màn hình đăng nhập phải chịu các biện pháp tại máy chủ.

Tuy nhiên, KDF tốn tài nguyên có thể bị chính kẻ tấn công online lợi dụng: gửi nhiều yêu cầu đăng nhập nhằm khiến máy chủ tính hash liên tục và cạn CPU/RAM. Vì vậy ứng dụng cần:

- Giới hạn tốc độ thử và phát hiện hành vi bất thường theo ngữ cảnh; áp dụng MFA hoặc xác thực chống lừa đảo khi phù hợp.
- Đặt giới hạn tài nguyên/hàng đợi cho tác vụ hashing, theo dõi timeout và thiết lập backpressure khi quá tải.
- Thiết kế thông báo lỗi chung, xử lý tài khoản không tồn tại cẩn thận để giảm rò rỉ thông tin và chênh lệch thời gian có thể quan sát.
- Kiểm soát tạo tài khoản, đổi mật khẩu, đặt lại mật khẩu và những endpoint cũng gọi KDF, không chỉ endpoint đăng nhập.
- Không cho phép client tự chọn work factor tùy ý hoặc cung cấp tham số KDF vượt giới hạn máy chủ; parser verifier hoặc metadata bị sửa có thể gây tiêu thụ tài nguyên bất thường.
- Tránh lưu mật khẩu rõ vào DB, log, tracing hoặc bản sao lưu; bảo vệ các bản ghi verifier bằng phân quyền tối thiểu.

**Không được tự hạ cost trong giờ cao điểm mà không có thiết kế bảo mật và chính sách rõ ràng.** Hạ cost làm giảm độ an toàn của các verifier mới. Khi quá tải, giải pháp vận hành thường là giới hạn đồng thời, tổ chức queue, điều chỉnh hạ tầng hoặc thay đổi triển khai có kiểm soát; sau đó đánh giá lại tham số dựa trên benchmark.

## 9. Những sai lầm thường gặp với cost parameter

| Nhầm lẫn | Vì sao sai? | Cách tiếp cận đúng |
| --- | --- | --- |
| “Argon2id `t=3` tương đương bcrypt `cost=3`” | Hai thuật toán có ý nghĩa cost khác nhau | Đọc tài liệu từng thuật toán và đánh giá cấu hình đầy đủ |
| “`m=65536` nghĩa là 65.536 byte” | Nhiều API Argon2 dùng **KiB** | Kiểm tra đơn vị, quy đổi sang MiB và tính khả năng chạy đồng thời |
| “`p=4` của Argon2id nghĩa là RAM gấp bốn lần” | Tổng memory cost không đơn giản nhân theo p | Đo độ trễ, RAM và sử dụng CPU theo triển khai cụ thể |
| “bcrypt tăng cost 12 lên 13 thì tăng khoảng 8%” | Lượng công việc lõi tăng xấp xỉ gấp hai | Hiểu tính lũy thừa hai và benchmark |
| “PBKDF2 nhiều vòng bằng scrypt nhiều bộ nhớ” | Chi phí CPU và RAM có đặc tính khác | Đánh giá mối đe dọa và phần cứng |
| “Chọn cost lớn nhất mà máy chạy nổi với một lần verify” | Bỏ qua nhiều request đồng thời và nguy cơ DoS | Đo tải, giới hạn hàng đợi và biên an toàn tài nguyên |
| “Thay tham số cost trong DB là nâng cấp hash” | Hash không còn khớp với tham số mới | Verify bằng cấu hình cũ rồi rehash từ mật khẩu hợp lệ |
| “Salt nhiều bit làm cost cao hơn” | Salt không thay work factor | Dùng salt ngẫu nhiên riêng **và** cost chuyên dụng |
| “Đã bật MFA thì không cần cost cao” | MFA không làm giảm tốc độ đoán hash ngoại tuyến | Kết hợp password hashing và MFA/rate limiting |
| “Một chỉ số ms máy chủ cho biết chính xác thời gian crack” | Phần cứng, song song, phân phối mật khẩu khác nhau | Xem đây là đo năng lực hệ thống, không là dự báo tấn công |

## 10. Tình huống thực tế

**Tình huống A — Một ứng dụng mới dùng Argon2id.** Nhóm phát triển thử `m=32768,t=2,p=1` và `m=65536,t=3,p=1`. Cấu hình thứ hai đòi hỏi nhiều tài nguyên hơn, nhưng **chưa thể kết luận nên chọn nó** trước khi xem số verify đồng thời, RAM khả dụng, độ trễ đầu-cuối và khuyến nghị an ninh. Cần đo cả hai dưới tải và quyết định theo ngân sách thực tế.

**Tình huống B — Hệ thống hiện tại dùng bcrypt cost 10.** Sau khi đo tải và đánh giá nguy cơ, tổ chức muốn nâng cost lên 12. Độ phức tạp công việc lõi tăng khoảng **4 lần**, không phải thêm 2 vòng xử lý. Khi người dùng đăng nhập đúng, hệ thống có thể tạo verifier cost 12 với salt mới. Các hash cost 10 vẫn phải được verify theo cost 10 trong thời gian chuyển đổi.

**Tình huống C — PBKDF2 đã được thiết lập lâu năm.** Một đồng nghiệp đề nghị tăng từ 300.000 lên 600.000 iterations. Nếu PRF và độ dài đầu ra giữ nguyên, lượng công việc thường tăng khoảng **2 lần**, nhưng điều đó không nói PBKDF2 đã ngang sức chống GPU với một cấu hình Argon2id bất kỳ. Cần kiểm tra yêu cầu chuẩn/tuân thủ, khuyến nghị hiện hành và tài nguyên vận hành.

**Tình huống D — RAM hạn chế khi mở rộng dịch vụ.** Mỗi lần Argon2id dùng 64 MiB vùng nhớ chính; hệ thống có thể phải xử lý hàng trăm login đồng thời. Một phép verify độc lập chạy nhanh chưa có nghĩa triển khai an toàn về tài nguyên. Cần giới hạn concurrency, đo RAM peak và tính tài nguyên khi có các đợt đăng nhập bất thường.

**Tình huống E — Muốn giảm độ trễ nên đổi sang SHA-256.** Phương án này phá vỡ lớp chống dò đoán offline. Thay vì bỏ password KDF, cần đánh giá phân bố tải, giới hạn hàng đợi, tối ưu phần ứng dụng ngoài KDF, nâng năng lực hạ tầng và cân nhắc cấu hình cost phù hợp sau kiểm thử.

## 11. Bảng kiểm trước khi chốt cấu hình

| Câu hỏi | Bằng chứng nên có |
| --- | --- |
| Thuật toán có phù hợp việc lưu mật khẩu không? | Thư viện chuyên dụng, phiên bản được duy trì, khuyến nghị hiện hành |
| Biết chính xác đơn vị và tác dụng của từng cost không? | Bảng cấu hình chỉ rõ `m/t/p`, `N/r/p`, `cost` hoặc `iterations` |
| Salt được sinh và lưu đúng cách không? | Salt ngẫu nhiên riêng, được thư viện quản lý hoặc lưu cùng verifier |
| Có benchmark hash và verify trên máy chạy thật không? | Số liệu nhiều mẫu, p50/p95/p99 và cấu hình benchmark ghi rõ |
| Có thử tải đồng thời và trường hợp xấu không? | CPU/RAM peak, độ dài queue, timeout/OOM và biên an toàn |
| Có kế hoạch giảm nguy cơ online DoS không? | Rate limiting, worker limit, backpressure, giám sát bất thường |
| Có quản lý tham số cho hash cũ không? | Verifier chứa thuật toán, phiên bản, salt và cost đã dùng |
| Có đường nâng cấp mà không mất tài khoản không? | Verify hash cũ, kiểm tra needs-rehash, cập nhật an toàn sau khi đúng |
| Có kiểm tra tương thích nhiều node/phiên bản không? | Node đọc được verifier cũ/mới trước khi thay chính sách ghi |
| Có bảo vệ verifier và mật khẩu gốc không? | DB/backup/log được phân quyền; không ghi mật khẩu rõ |

## 12. Ghi nhớ

- **Cost parameter quy định mức tài nguyên cho mỗi phép tạo hoặc kiểm tra password hash.** Cost cao thường làm tấn công dò đoán ngoại tuyến tốn kém hơn, nhưng không làm mật khẩu gốc tăng entropy.
- **Không so sánh cost bằng con số trần giữa các thuật toán.** Argon2id có `m/t/p`, scrypt có `N/r/p`, bcrypt tăng gần theo `2^cost`, PBKDF2 phụ thuộc số vòng lặp và PRF.
- **Bảo mật phải đi cùng tính sẵn sàng.** Đo trên hạ tầng thực tế, thử tải đồng thời, quan sát p95/p99, RAM/CPU và giới hạn công việc hashing.
- **Lưu cost cùng verifier và duy trì khả năng verify cấu hình cũ.** Sau xác minh thành công, có thể tạo hash mới bằng salt và cost hiện tại để nâng cấp dần.
- **Cost chỉ là một lớp phòng vệ.** Cần kết hợp mật khẩu khó đoán, salt riêng, hạn chế lộ dữ liệu, rate limiting, MFA và quy trình xử lý sự cố an toàn.

### Tài liệu tham khảo

- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): lựa chọn thuật toán, điều chỉnh work factor, salt, pepper và rehash.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): định nghĩa tham số `m`, `t`, `p` và các cân nhắc khi cấu hình Argon2.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): ý nghĩa các tham số `N`, `r`, `p` và yêu cầu bộ nhớ.
- [RFC 8018 — PKCS #5: Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2, PRF, salt, iteration count và độ dài khóa dẫn xuất.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b/): lưu password verifier, phòng dò đoán ngoại tuyến và yêu cầu về luồng đăng nhập.
