# Parallelization của scrypt

Khi cấu hình scrypt, lập trình viên thường thấy ba tham số **`N`, `r` và `p`**. Trong đó, `p` được gọi là *parallelization parameter*, nên dễ nảy sinh một kết luận sai: “Tăng `p` từ 1 lên 4 nghĩa là thuật toán chạy nhanh gấp bốn lần nhờ bốn luồng CPU.” Thực tế, **`p` quy định số nhánh xử lý độc lập được scrypt thực hiện**, còn tốc độ và mức dùng bộ nhớ phụ thuộc vào cách thư viện lập lịch các nhánh đó trên phần cứng.

Bài **“Parallelization của scrypt”** thuộc chương **scrypt** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Module hướng tới lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt và PBKDF2, thực hành sử dụng salt, cấu hình chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. Bài này tập trung vào **ý nghĩa `p`, tác động khi thay đổi `p`, quan hệ của nó với `N` và `r`, và cách đo/triển khai scrypt an toàn**.

## 1. Nhắc lại scrypt dùng để làm gì

**scrypt** là một *password-based key derivation function* (KDF) được thiết kế để một phép dẫn xuất cần đáng kể cả **tính toán** lẫn **bộ nhớ**. Đó là một cách làm tăng chi phí của việc kiểm tra hàng loạt mật khẩu dự đoán khi đối tượng tấn công đã lấy được password verifier.

Một lần tính scrypt có thể biểu diễn:

```text
derived_key = scrypt(
    password,
    salt,
    N,       # CPU/memory cost
    r,       # block-size parameter
    p,       # parallelization parameter
    dkLen    # số byte đầu ra
)
```

| Thành phần | Vai trò | Có phải bí mật không? |
| --- | --- | --- |
| Mật khẩu | Bí mật do người dùng nhập; nguồn entropy có thể thấp | **Có**, không lưu dạng rõ |
| Salt | Giá trị ngẫu nhiên riêng cho mỗi lần tạo verifier | Không; lưu cùng verifier |
| `N` | Quy mô công việc và vùng nhớ của thành phần ROMix; thường là lũy thừa của 2 | Không |
| `r` | Tham số kích thước khối, ảnh hưởng bộ nhớ và chi phí của ROMix | Không |
| `p` | Số nhánh ROMix độc lập, ảnh hưởng tổng công việc và khả năng song song hóa | Không |
| `dkLen` | Độ dài khóa được dẫn xuất, ví dụ 32 byte | Không |

Nếu dùng scrypt để **xác minh mật khẩu**, hệ thống phải lưu đủ `N, r, p`, salt, định dạng/phiên bản liên quan và kết quả hash. Nếu dùng scrypt để **dẫn xuất khóa mã hóa**, phải lưu các tham số để tạo lại khóa khi giải mã. Scrypt không phải cơ chế mã hóa hai chiều, và một khóa dẫn xuất dài 32 byte **không biến mật khẩu yếu thành bí mật có 256 bit entropy**.

## 2. `p` biểu diễn điều gì bên trong scrypt?

Theo cấu trúc mô tả trong RFC 7914, scrypt thực hiện ba giai đoạn ở mức khái niệm:

1. Một bước PBKDF2 ban đầu với mật khẩu và salt tạo ra dữ liệu gồm **`p` khối**.
2. Mỗi khối được xử lý bởi một lần **ROMix** với cùng cấu hình `N` và `r`. Các lần ROMix này có thể xử lý **độc lập với nhau**.
3. Các khối đã xử lý được ghép lại và đưa qua bước PBKDF2 cuối để tạo khóa có độ dài `dkLen`.

```mermaid
flowchart TB
    A[Mật khẩu + salt] --> B[PBKDF2 ban đầu]
    B --> C1[Khối B0]
    B --> C2[Khối B1]
    B --> C3[Khối B2]
    B --> C4[Khối B3]
    C1 --> R1[ROMix N, r]
    C2 --> R2[ROMix N, r]
    C3 --> R3[ROMix N, r]
    C4 --> R4[ROMix N, r]
    R1 --> D[Ghép các khối đã xử lý]
    R2 --> D
    R3 --> D
    R4 --> D
    D --> E[PBKDF2 cuối]
    E --> F[Khóa dẫn xuất]
```

Sơ đồ minh họa riêng trường hợp **`p=4`**. Khi `p=1` chỉ có một nhánh; khi `p=2` có hai nhánh. Việc các nhánh không phụ thuộc kết quả ROMix của nhau tạo cơ hội thực thi đồng thời, **nhưng không bắt buộc thư viện phải mở đúng `p` luồng hệ điều hành**.

**Điểm then chốt:** `p` là tham số xác định **công việc mật mã cần tính**, không đơn thuần là công tắc hiệu năng như “số worker trong thread pool”. Một thư viện có thể tuần tự xử lý tất cả nhánh, thư viện khác có thể phân phối chúng lên nhiều lõi CPU, và cách chạy trên GPU có thể lại khác.

### Phân biệt ba khái niệm “song song”

| Khái niệm | Nghĩa chính xác | Ví dụ |
| --- | --- | --- |
| `p` của scrypt | Số nhánh ROMix độc lập mà **một lần dẫn xuất** phải hoàn thành | `p=4` tạo bốn nhánh |
| Số luồng/worker của chương trình | Số tác vụ hệ điều hành hoặc runtime thực sự chạy đồng thời | Thư viện có thể chạy `p=4` trên một luồng |
| Số yêu cầu đăng nhập đồng thời | Số lần scrypt độc lập đang được máy chủ phục vụ | 100 request login, mỗi request có `p=2` |

Ba con số này có liên quan về nhu cầu tài nguyên nhưng **không được thay thế cho nhau**. Hệ thống có thể có 100 lần xác minh chạy đồng thời, trong khi mỗi lần xác minh chỉ cấu hình `p=1`; ngược lại, một lần xác minh với `p=4` không có nghĩa sẽ huy động được bốn lõi.

## 3. Tăng `p` làm thay đổi tổng công việc như thế nào?

Giữ nguyên mật khẩu, salt, `N`, `r` và cách cài đặt. Vì mỗi nhánh cần một ROMix, tăng `p` thường làm **khối lượng công việc của các nhánh** tăng gần tỷ lệ thuận với `p`. Các bước PBKDF2 và overhead cũng cần được tính, nên **độ trễ đo được không có công thức phổ quát tuyến tính tuyệt đối**.

```text
Số nhánh ROMix = p

Với N, r không đổi:
  công việc ROMix tổng ≈ p × công việc của một nhánh

Nếu p tăng từ 1 lên 4:
  có 4 nhánh ROMix thay vì 1
  KHÔNG suy ra chắc chắn độ trễ tăng 4× hoặc giảm 4×
```

Giả sử một ROMix tốn thời gian `T` trong điều kiện thử nghiệm:

- **Thực thi tuần tự:** bốn nhánh có thể cần gần `4T` cộng chi phí khác.
- **Thực thi đồng thời với đủ tài nguyên:** bốn nhánh có thể hoàn thành trong thời gian gần `T` hơn, nhưng phải cấp tài nguyên tính toán và bộ nhớ cho các nhánh cùng lúc.
- **Thực thi có tranh chấp:** nếu thiếu lõi CPU, băng thông bộ nhớ hoặc RAM, thời gian có thể tăng đáng kể và không đi theo một trong hai ví dụ lý tưởng.

Việc tăng `p` có thể **tăng chi phí tấn công** do tổng công việc tăng, nhưng không nên coi nó là phương tiện tăng sức chống GPU tốt nhất trong mọi trường hợp. Một kẻ tấn công cũng có thể song song hóa những nhánh độc lập và cả các mật khẩu dự đoán khác nhau. Để lựa chọn tham số scrypt, phải xem xét **`N` và `r` cùng `p`**, thay vì nâng riêng `p` như một chỉ số độ mạnh.

## 4. Bộ nhớ của scrypt: `N` và `r` quyết định phần chính

Một ước lượng thường dùng cho vùng nhớ làm việc chính của **một nhánh ROMix** là:

```text
M_branch ≈ 128 × N × r  (byte)
```

Đây là công thức xấp xỉ cho **vùng nhớ chính**, chưa tính các buffer, chi phí runtime hoặc những cấu trúc dữ liệu phụ. Với `N=2^15=32768` và `r=8`:

```text
M_branch ≈ 128 × 32768 × 8
         = 33.554.432 byte
         = 32 MiB
```

Thêm `p` vào bài toán cần phân biệt **công việc tổng** và **bộ nhớ đỉnh**:

| Cấu hình, cùng `N=2^15, r=8` | Số nhánh ROMix | Vùng nhớ chính nếu xử lý từng nhánh | Vùng nhớ các nhánh nếu giữ tất cả đồng thời |
| --- | ---: | ---: | ---: |
| `p=1` | 1 | ≈ 32 MiB | ≈ 32 MiB |
| `p=2` | 2 | ≈ 32 MiB | ≈ 64 MiB |
| `p=4` | 4 | ≈ 32 MiB | ≈ 128 MiB |
| `p=8` | 8 | ≈ 32 MiB | ≈ 256 MiB |

Các giá trị chỉ cộng **vùng nhớ ROMix chính theo kịch bản lý tưởng**. Các bước PBKDF2 ban đầu và cuối, buffer của `p` khối, overhead thực thi và cách thư viện tái sử dụng vùng nhớ còn tạo khác biệt. Một triển khai xử lý tuần tự có thể tái sử dụng phần lớn workspace; một triển khai chạy `p` nhánh đồng thời phải có đủ vùng nhớ cho các nhánh đang hoạt động.

Vì thế, câu “**scrypt luôn dùng `128 × N × r × p` byte RAM**” là quá đơn giản, cũng như câu “**`p` không ảnh hưởng RAM**” là không đúng trong mọi cách triển khai. Cách báo cáo chính xác hơn:

> Vùng nhớ làm việc chính của mỗi nhánh xấp xỉ `128Nr` byte; tổng đỉnh RAM còn phụ thuộc số nhánh thật sự chạy đồng thời và chi phí bổ sung của thư viện.

### Sơ đồ hai chiến lược thực thi `p=4`

```text
TUẦN TỰ (tái sử dụng workspace):
  thời gian: [ROMix 0] [ROMix 1] [ROMix 2] [ROMix 3]
  bộ nhớ:    [ ~M ]      [ ~M ]      [ ~M ]      [ ~M ]

SONG SONG (nếu đủ CPU và RAM):
  thời gian: [ROMix 0]
             [ROMix 1]
             [ROMix 2]
             [ROMix 3]
  bộ nhớ:    [ ~M ][ ~M ][ ~M ][ ~M ] cùng lúc

Ở đây M ≈ 128 × N × r byte cho mỗi nhánh.
```

Sơ đồ minh họa ý tưởng, **không cam kết** thư viện đang dùng sẽ chọn một trong hai chiến lược cụ thể. Cần đo thực tế trên phiên bản thư viện và máy chủ dự định triển khai.

## 5. Vì sao `p` không phải “số luồng CPU”?

Có ba lý do:

1. **Định nghĩa thuật toán khác cơ chế lập lịch.** RFC mô tả `p` nhóm tính toán ROMix độc lập; nó không bắt buộc một thư viện phải tạo `p` thread hay process.
2. **Hệ điều hành và runtime có giới hạn riêng.** Một server có thể chỉ được cấp hai vCPU dù `p=8`, hoặc đang chạy nhiều yêu cầu cùng lúc khiến các nhánh phải chia sẻ CPU.
3. **Bộ nhớ có thể là nút thắt.** Trên máy đã gần hết RAM, mở rộng xử lý nhánh song song có thể gây thiếu bộ nhớ, paging hoặc giảm throughput.

Trong lập trình, nếu API nhận `p`, hãy hiểu đó là **tham số của KDF**, không phải lời hứa cải thiện latency. Những tên API như `parallelism` có thể dẫn đến giả định sai nếu không đọc tài liệu.

**Cũng không nên nhầm `p` của scrypt với `p` của Argon2id.** Cả hai đều liên quan đến song song, nhưng cơ chế nội bộ và cách phân bổ bộ nhớ **khác nhau**:

- Với scrypt, các nhánh ROMix có thể được tính độc lập, mỗi nhánh có workspace cỡ `128Nr`.
- Với Argon2id, `p` mô tả các làn xử lý trong một cấu trúc bộ nhớ được cấu hình bằng tổng tham số `m`; không được suy ra bộ nhớ tổng đơn giản bằng `m × p`.

Vì vậy, **không thể so sánh “scrypt p=4” với “Argon2id p=4” bằng một tỷ lệ trực tiếp**.

## 6. Đối tượng tấn công có GPU thì `p` giúp gì?

Khi kẻ tấn công có một bản sao của password verifier, họ có thể thử các mật khẩu dự đoán **ngoại tuyến**. GPU có khả năng xử lý nhiều phép tính độc lập song song; hai cấp độ song song cần được xét:

- **Giữa các ứng viên mật khẩu:** mỗi ứng viên có thể được kiểm tra độc lập với những ứng viên khác.
- **Giữa các nhánh ROMix trong một lần scrypt:** cùng một ứng viên nhưng `p` nhánh có thể được tính độc lập trước khi ghép kết quả.

Scrypt làm tăng chi phí tấn công bằng việc yêu cầu vùng nhớ và truy cập bộ nhớ đáng kể. Tuy nhiên, bản thân khả năng song song hóa các nhánh **không biến mất** khi tăng `p`; trên phần cứng phù hợp, kẻ tấn công có thể tận dụng chính tính độc lập này. `N` và `r` có vai trò đặc biệt quan trọng trong việc xác định bộ nhớ của mỗi nhánh.

```mermaid
flowchart TD
    A[Đối tượng có verifier, salt và N/r/p] --> B[Chọn nhiều mật khẩu dự đoán]
    B --> C[Mỗi ứng viên có p nhánh ROMix]
    C --> D[Phân bổ CPU/GPU và workspace]
    D --> E[Giới hạn bởi tính toán, dung lượng và băng thông]
    E --> F[Kiểm tra kết quả với verifier]
    F --> G{Có ứng viên khớp?}
    G -->|Không| B
    G -->|Có| H[Đã đoán ra mật khẩu]
```

Không có phép chuyển đổi phổ quát từ `N, r, p` sang “mật khẩu/giây trên GPU”. Tốc độ còn tùy thiết bị, lượng VRAM, băng thông bộ nhớ, chiến lược phân bổ các ứng viên và thư viện triển khai. Không lấy kết quả benchmark trên CPU server để tuyên bố tốc độ dò đoán của GPU/ASIC.

Điều tương tự áp dụng cho các thuật toán khác:

| Thuật toán | Cơ chế tăng chi phí chính | Liên hệ đến song song |
| --- | --- | --- |
| **scrypt** | Bộ nhớ và tính toán qua `N, r, p` | `p` tạo các nhánh ROMix độc lập; số nhánh chạy cùng lúc tùy implementation |
| **Argon2id** | Bộ nhớ `m`, thời gian `t`, làn `p` | `p` là mức song song trong cấu trúc bộ nhớ Argon2id, không cùng ngữ nghĩa với scrypt |
| **bcrypt** | Work factor tăng gần `2^cost` | Nhiều phép kiểm tra ứng viên vẫn có thể chạy song song, nhưng không có núm điều chỉnh bộ nhớ lớn như scrypt |
| **PBKDF2** | Nhiều vòng PRF, thường HMAC | Nhiều ứng viên độc lập có thể chạy song song; chi phí chủ yếu là tính toán |

Trong hệ thống mới, **Argon2id** thường được ưu tiên nếu môi trường và thư viện hỗ trợ. **scrypt** vẫn là lựa chọn password KDF memory-hard phù hợp trong nhiều trường hợp. Quan trọng hơn tên thuật toán là **cấu hình đủ mạnh, mật khẩu khó đoán, salt riêng và cơ chế vận hành an toàn**.

## 7. Thực hành đo tác động của `p` bằng Python

Thư viện chuẩn Python cung cấp `hashlib.scrypt` để dẫn xuất byte khóa. Ví dụ này dùng **cùng mật khẩu thử nghiệm, cùng salt, cùng `N` và `r`**, chỉ thay đổi `p` rồi đo thời gian. Mục đích là quan sát hành vi của thư viện trên máy đang chạy, **không phải đo tốc độ cracking hay chứng nhận tham số production**.

```python
import hashlib
import secrets
from statistics import median
from time import perf_counter

PASSWORD = b"lab-only-password-not-used-by-any-account"
SALT = secrets.token_bytes(16)

# Bộ tham số cho bài thực hành, không phải khuyến nghị production.
N = 1 << 14
R = 8
P_VALUES = (1, 2, 4)
MAX_MEMORY_BYTES = 128 * 1024 * 1024  # Giới hạn tài nguyên API.
SAMPLES = 5


def derive(p: int) -> bytes:
    return hashlib.scrypt(
        PASSWORD,
        salt=SALT,
        n=N,
        r=R,
        p=p,
        dklen=32,
        maxmem=MAX_MEMORY_BYTES,
    )


for p in P_VALUES:
    measurements_ms = []
    for _ in range(SAMPLES):
        start = perf_counter()
        key = derive(p)
        measurements_ms.append((perf_counter() - start) * 1000)
        assert len(key) == 32

    one_branch_mib = 128 * N * R / (1024 * 1024)
    print(
        f"p={p}",
        f"ROMix_branches={p}",
        f"one_branch_main_memory_MiB={one_branch_mib:.1f}",
        f"median_ms={median(measurements_ms):.1f}",
    )

# Không in khóa dẫn xuất, mật khẩu thật hay verifier của người dùng.
```

Khi chạy chương trình, hãy **ghi lại điều kiện đo**: phiên bản Python/OpenSSL, CPU, số vCPU được cấp, RAM khả dụng và tải nền. Với `N=2^14, r=8`, vùng nhớ chính theo công thức `128Nr` là khoảng **16 MiB cho một nhánh**. `MAX_MEMORY_BYTES` là giới hạn dành cho API, **không phải số đo RSS thực tế hay cam kết đúng 128 MiB đã được cấp**.

**Diễn giải kết quả đúng:**

- Nếu `p=4` chậm hơn `p=1` gần bốn lần trên một runtime, đó có thể là dấu hiệu các nhánh được thực hiện gần tuần tự hoặc gặp giới hạn tài nguyên.
- Nếu `p=4` không chậm hơn bốn lần, không thể kết luận phép tính cần ít công việc hơn; thư viện có thể tận dụng song song hoặc có các khác biệt triển khai.
- Nếu phép gọi bị từ chối vì `maxmem` hoặc giới hạn runtime, đó là **ràng buộc tài nguyên cần xử lý**, không phải bằng chứng rằng cấu hình bảo mật không hợp lệ về mặt mật mã.
- Không khẳng định `p=4` là “bảo mật gấp bốn lần”. Chi phí tấn công thực tế phụ thuộc cả phần cứng, cấu hình và thứ tự đoán ứng viên.

Trong ứng dụng thật, phải đo cả **tạo hash** và **verify**, thử tải đăng nhập đồng thời, theo dõi độ trễ p95/p99, RAM, CPU, timeout và các tình huống lỗi. Với scrypt, việc `maxmem` có mặt trong một API cũng không thay thế cơ chế giới hạn concurrency của ứng dụng.

## 8. Chọn `p` cùng `N` và `r`, không chọn riêng lẻ

Ba tham số scrypt tạo ra sự đánh đổi tương tác:

| Nếu thay đổi | Tác động xu hướng | Cần kiểm tra |
| --- | --- | --- |
| Tăng `N`, giữ `r,p` | Vùng nhớ mỗi nhánh và lượng công việc tăng | Điều kiện `N` hợp lệ, memory limit, độ trễ |
| Tăng `r`, giữ `N,p` | Vùng nhớ chính mỗi nhánh tăng gần tỷ lệ `r`, công việc cũng tăng | RAM, giới hạn tham số, băng thông |
| Tăng `p`, giữ `N,r` | Nhiều nhánh ROMix hơn, tổng công việc tăng | Số nhánh thực thi đồng thời, CPU, memory peak, latency |
| Tăng cả `N,r,p` | Có thể nâng chi phí đáng kể nhưng tăng rủi ro quá tải | Benchmark hệ thống và khả năng chống dò đoán offline |

Một quy trình lựa chọn có thể áp dụng:

1. **Xác định threat model:** giả định verifier/backup bị lộ, đối tượng tấn công có phần cứng song song và ngân sách thử đoán.
2. **Chọn bộ tham số khởi đầu theo tài liệu cập nhật và ràng buộc hiện tại:** không coi giá trị trong bài thực hành là chính sách mặc định.
3. **Đo bộ nhớ từng nhánh và bộ nhớ đỉnh thực tế:** công thức `128Nr` chỉ là cơ sở ước lượng, không thay thế đo runtime.
4. **Đo độ trễ và throughput:** thử `p` theo nhóm cấu hình hợp lệ, giữ `N,r` cố định khi so sánh ảnh hưởng `p`.
5. **Thử tải đồng thời:** nhiều lần verify cùng lúc có thể gây tranh chấp CPU/RAM dù một lần đo riêng lẻ rất nhanh.
6. **Chốt cấu hình theo yêu cầu bảo mật và SLO:** cân đối chi phí offline, trải nghiệm người dùng và tính sẵn sàng, đồng thời giám sát sau triển khai.

```mermaid
flowchart TD
    A[Chọn thuật toán và mô hình đe dọa] --> B[Đề xuất bộ N, r, p]
    B --> C[Benchmark một lần hash/verify]
    C --> D[Đo RAM và tải đồng thời]
    D --> E{Đạt yêu cầu an ninh và SLO?}
    E -->|Chưa| F[Điều chỉnh tham số hoặc hạ tầng]
    F --> B
    E -->|Đạt| G[Triển khai, quan sát, lập kế hoạch nâng cấp]
```

Đối với một sản phẩm mới, đánh giá **Argon2id** trước cũng hợp lý, vì thuật toán này thường được ưu tiên trong các hướng dẫn hiện đại. Nhưng nếu lựa chọn scrypt, vẫn phải **cấu hình và benchmark đầy đủ `N, r, p`**, thay vì mặc định `p` càng cao càng tốt.

## 9. Lưu `p` ở đâu để xác minh và nâng cấp?

**`p` là metadata của password verifier**, không phải bí mật. Khi tạo hash, hệ thống cần lưu **cùng với salt, `N`, `r`, độ dài kết quả, thuật toán/định dạng và giá trị hash**. Nếu thông số dùng khi verify không giống lúc tạo hash, kết quả có thể khác dù người dùng nhập đúng mật khẩu.

Không phải thư viện scrypt nào cũng trả về chuỗi verifier tự mô tả. Ví dụ, `hashlib.scrypt` trong Python trả về **byte khóa**, không tự cung cấp một định dạng bản ghi để lưu vào DB. Nếu dùng API này trong một hệ thống xác thực, ứng dụng phải quản lý cấu trúc verifier cẩn thận hoặc ưu tiên thư viện password hashing có định dạng/verify cấp cao được duy trì.

Ví dụ cấu trúc dữ liệu **minh họa**:

```json
{
  "algorithm": "scrypt",
  "format_version": 1,
  "n": 32768,
  "r": 8,
  "p": 2,
  "dklen": 32,
  "salt": "<chuoi-encoded-salt>",
  "hash": "<chuoi-encoded-hash>"
}
```

Hai chuỗi giữa `<...>` chỉ là chỗ giữ chỗ, **không phải dữ liệu xác thực hợp lệ**. Không tùy tiện sửa `p=2` thành `p=4` trong một bản ghi đã lưu: mật khẩu cùng salt và các tham số khác có thể tạo **hash khác**, khiến verify thất bại.

### Luồng rehash an toàn

```text
saved = database.get_verifier(user_id)

# Parser được giới hạn chặt thuật toán, N/r/p, kích thước và phiên bản.
params = parse_and_validate(saved)
ok = verify_scrypt(password_input, params, saved.salt, saved.hash)

if not ok:
    return generic_login_failure()

if policy.needs_rehash(params):
    # Hash mới với N/r/p hiện hành và salt ngẫu nhiên mới.
    fresh = create_scrypt_verifier(password_input, current_policy)
    database.update_if_unchanged(user_id, old=saved, new=fresh)

continue_mfa_and_establish_session()
```

Đây là **mã giả** nhằm làm rõ ý tưởng. Việc so sánh hash cần thực hiện bằng API phù hợp hoặc so sánh hằng thời gian, ví dụ `hmac.compare_digest` cho hai giá trị byte có cùng kích thước. Không tự ghép chuỗi verifier theo cách dễ bị nhập nhằng định dạng, không lưu mật khẩu gốc và không ghi byte khóa dẫn xuất vào log.

Khi cần nâng `N, r, p`, bước verify dùng **tham số cũ đã lưu**. Chỉ khi người dùng nhập đúng mật khẩu, hệ thống mới có thể sinh hash mới với salt mới và cấu hình mới. Bắt buộc lưu `p` từ đầu để các tài khoản có cấu hình khác nhau vẫn verify được. Với tài khoản không đăng nhập lâu, cần kế hoạch phục hồi/đặt lại mật khẩu nếu muốn ngừng hỗ trợ cấu hình cũ.

### Chống metadata độc hại làm cạn tài nguyên

Nếu một bản ghi hoặc một yêu cầu chưa đáng tin có thể đưa `N=2^30`, `r` hoặc `p` cực lớn vào thư viện, ứng dụng có nguy cơ cấp phát quá nhiều RAM hoặc CPU. **Cần kiểm tra chặt tham số và giới hạn tài nguyên trước khi gọi KDF**, kể cả khi metadata được lưu trong DB nội bộ:

- Chỉ chấp nhận các thuật toán và phiên bản mà hệ thống thực sự hỗ trợ.
- Giới hạn `N` ở lũy thừa hai hợp lệ và trong tập/range do hệ thống đánh giá; kiểm tra `r,p` trước khi nhân để tránh overflow và chi phí quá mức.
- Giới hạn kích thước salt, hash và bản ghi; áp dụng `maxmem` nếu API hỗ trợ.
- Giới hạn số lần hash/verify chạy đồng thời, kể cả khi người dùng liên tục nhập sai mật khẩu.

## 10. `p` và nguy cơ quá tải hệ thống đăng nhập

Một cuộc tấn công **online** không cần lấy được database: đối tượng tấn công có thể gửi nhiều request đăng nhập để khiến máy chủ phải chạy KDF. Nếu mỗi request dùng `p` cao, tổng nhu cầu CPU và có thể cả RAM càng đáng quan tâm.

Giả sử mỗi nhánh ROMix cần khoảng **32 MiB vùng nhớ chính**, một triển khai thực thi đồng thời `p=4` nhánh có thể cần xấp xỉ **128 MiB** cho riêng các workspace của một phép verify. Nếu ứng dụng nhận đồng thời **40 phép verify** ở điều kiện đó:

```text
40 × 4 × 32 MiB = 5.120 MiB = 5 GiB
```

Đây là **kịch bản tính theo bộ nhớ của các nhánh đồng thời**, không phải cam kết `hashlib.scrypt` hay thư viện bất kỳ sẽ dùng đúng 5 GiB. Bộ nhớ đỉnh thực tế có thể khác do số nhánh được chạy cùng lúc, cách tái sử dụng workspace, overhead và giới hạn CPU. Dù vậy, ví dụ đủ để cho thấy **phải kiểm thử số yêu cầu đăng nhập đồng thời** chứ không chỉ một phép hash.

Các kiểm soát vận hành cần kết hợp:

- **Rate limiting và giám sát** thử đăng nhập bất thường, kể cả signup, đổi/đặt lại mật khẩu.
- **Worker pool và hàng đợi có giới hạn** để tránh đồng thời kích hoạt quá nhiều KDF tiêu tốn bộ nhớ.
- **Giới hạn thời gian và bộ nhớ** cho tác vụ KDF; xác định cách từ chối/backpressure khi hết ngân sách.
- **MFA**, quản lý phiên và thông báo bất thường để giảm nguy cơ chiếm tài khoản khi mật khẩu bị đoán hoặc dùng lại.
- **Phân quyền DB, backup và log** để giảm nguy cơ người khác sao chép verifier và thử offline.

Không coi việc hạ `p` đột ngột là cách chữa quá tải duy nhất. Hạ cost làm verifier mới rẻ hơn để thử đoán; cần đánh giá thiết kế, triển khai và tài nguyên tổng thể trước khi sửa chính sách.

## 11. Những sai lầm thường gặp về parallelization

| Nhận định sai | Vì sao sai? | Cách hiểu đúng |
| --- | --- | --- |
| “`p=4` nghĩa là thư viện mở đúng bốn thread.” | KDF chỉ quy định bốn nhánh, không quy định scheduler | Kiểm tra tài liệu/benchmark implementation |
| “Tăng `p` từ 1 lên 4 chắc chắn chạy nhanh gấp bốn.” | Tổng công việc tăng; tốc độ phụ thuộc xử lý đồng thời và tài nguyên | Đo latency, throughput và RAM thực tế |
| “`p` càng lớn thì chống GPU càng tốt, không cần tăng `N`.” | GPU có thể song song hóa nhánh; bộ nhớ mỗi nhánh vẫn do `N,r` quyết định | Đánh giá đủ bộ `N,r,p` và threat model |
| “RAM scrypt luôn bằng `128Nrp`.” | Công thức bỏ qua reuse/sequential execution và overhead | Phân biệt RAM mỗi nhánh với peak RSS |
| “`p` của scrypt và Argon2id giống hệt nhau.” | Cấu trúc nhớ và ý nghĩa nội bộ khác nhau | Không so sánh trực tiếp hai giá trị `p` |
| “Có salt thì không cần memory-hard work factor.” | Salt không làm từng phép thử mật khẩu yếu tốn tài nguyên | Salt riêng và cost đủ mạnh đều cần |
| “Tăng `p` sau này chỉ cần sửa metadata.” | Hash không còn tương ứng với tham số đã dùng | Verify hash cũ, tạo hash mới với salt mới |
| “Một phép hash nhanh chứng minh server chịu được tải.” | Bỏ qua hàng trăm request song song và peak RAM | Đo concurrency, p95/p99, giới hạn queue/worker |
| “Đã có rate limiting nên người lấy DB không thể crack.” | Offline không qua API | Dùng KDF đúng và hạn chế lộ verifier |

## 12. Tình huống áp dụng

**Tình huống A — Một API Python có `p=4` nhưng CPU chỉ được cấp 1 vCPU.** Nhóm phát triển cho rằng bốn nhánh sẽ tự chạy cùng lúc. **Đánh giá:** không có bảo đảm đó. Cần đo trên đúng môi trường triển khai; hiệu năng có thể chịu giới hạn CPU và số nhánh chạy đồng thời.

**Tình huống B — Tăng `p` từ 1 lên 8 mà giữ `N,r` thấp.** Nhóm cho rằng GPU sẽ không có đủ bộ nhớ. **Đánh giá:** chưa chắc. Bộ nhớ của một nhánh chủ yếu do `128Nr` quyết định; các nhánh có thể được xử lý tuần tự hoặc song song trên phần cứng phù hợp. Phải đánh giá toàn bộ tham số theo hướng dẫn hiện hành.

**Tình huống C — Một container thường xuyên bị OOM khi nhiều người đăng nhập.** Đơn vị vận hành thấy mỗi phép scrypt chạy được riêng lẻ. **Đánh giá:** phải đo đồng thời, giới hạn worker và tài nguyên, kiểm tra peak RAM của implementation. Không được chỉ dựa vào một phép benchmark đơn lẻ.

**Tình huống D — Muốn đổi `p` mà không có mật khẩu gốc.** Đội dữ liệu định cập nhật cột `p` trong DB. **Đánh giá:** không được; sẽ phá vỡ khả năng xác minh. Cần rehash sau lần nhập mật khẩu đúng hoặc thiết kế luồng đặt lại hợp lệ.

**Tình huống E — So sánh scrypt `p=4` với Argon2id `p=4`.** Nhóm suy ra hai thuật toán dùng bốn lần RAM. **Đánh giá:** sai. Scrypt có các nhánh ROMix độc lập với workspace riêng; Argon2id sử dụng các làn trong vùng nhớ tổng `m`. Benchmark/đánh giá từng thuật toán đúng đơn vị của nó.

**Tình huống F — Mật khẩu yếu và dữ liệu đã bị lộ.** Tài khoản dùng một mật khẩu phổ biến; scrypt có `p` lớn. **Đánh giá:** mật khẩu vẫn có thể bị đoán sớm. Ngoài scrypt, cần kiểm tra mật khẩu phổ biến/bị lộ, mật khẩu riêng từng dịch vụ, MFA và xử lý sự cố phù hợp.

## 13. Bảng kiểm trước khi triển khai

| Câu hỏi | Điều cần xác minh |
| --- | --- |
| `p` có đúng là parallelization parameter của scrypt không? | Số nhánh ROMix, không nhầm với worker thread |
| `N` có hợp lệ và được đánh giá bảo mật không? | Lũy thừa hai phù hợp, giới hạn theo thư viện và chính sách |
| `r` và `p` có nằm trong ràng buộc hợp lệ của API không? | Có kiểm tra kiểu, phạm vi, overflow và memory limit |
| Có ước lượng bộ nhớ từng nhánh? | `128Nr` byte là cơ sở, không phải peak RSS |
| Có đo peak RAM theo `p` và tải đồng thời? | Dữ liệu trên hạ tầng giống production, không suy đoán |
| Có benchmark độ trễ, CPU và throughput? | So sánh cấu hình với `N,r` cố định để cô lập tác động `p` |
| Có hạn chế online DoS? | Rate limiting, giới hạn worker/queue và giám sát |
| Có lưu `N,r,p`, salt, phiên bản và hash? | Đủ metadata để verify nhiều đời cấu hình |
| Có lộ trình rehash? | Verify bằng cấu hình cũ, tạo hash mới sau khi mật khẩu đúng |
| Có bảo vệ password verifier khỏi export/log? | Phân quyền DB, backup, log và quy trình ứng phó |

## 14. Ghi nhớ

- **`p` là số nhánh ROMix độc lập của scrypt**, không tự động là số thread CPU hay số request login được xử lý song song.
- **Khi giữ `N,r` cố định, tăng `p` làm tổng công việc ROMix tăng**; thời gian thực tế phụ thuộc cách triển khai và tài nguyên song song.
- **Vùng nhớ chính của một nhánh khoảng `128Nr` byte.** Bộ nhớ đỉnh còn tùy số nhánh thực sự chạy đồng thời và overhead; không áp dụng máy móc `128Nrp` cho mọi implementation.
- **Chọn `N, r, p` như một bộ tham số.** Memory hardness nhằm tăng chi phí thử đoán ngoại tuyến, không ngăn tuyệt đối GPU hoặc cứu được mật khẩu yếu.
- **Lưu `p` cùng salt, `N`, `r` và hash.** Khi tăng cost, phải verify cấu hình cũ rồi rehash từ mật khẩu đúng với salt mới.
- **Bảo mật và tính sẵn sàng cùng quan trọng.** Đo RAM, CPU và độ trễ dưới tải đồng thời, giới hạn worker và bảo vệ luồng đăng nhập bằng rate limiting, MFA cùng phân quyền dữ liệu.

### Tài liệu tham khảo

- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): cấu trúc PBKDF2/ROMix, bộ tham số `N,r,p` và các ràng buộc.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): cấu hình scrypt, Argon2id, salt, work factor và nâng cấp hash.
- [Python — hashlib.scrypt](https://docs.python.org/3/library/hashlib.html#hashlib.scrypt): API `n,r,p,dklen,maxmem` và cách dẫn xuất khóa với scrypt.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): tham số và cấu trúc Argon2 để phân biệt với scrypt.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b/): bảo vệ password verifier, dò đoán ngoại tuyến và vòng đời xác thực.
