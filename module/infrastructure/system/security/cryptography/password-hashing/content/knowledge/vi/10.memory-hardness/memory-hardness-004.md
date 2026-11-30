# Parallelism: độ song song trong password hashing và memory hardness

## 1. Vì sao độ song song quan trọng khi bảo vệ mật khẩu?

Giả sử một dịch vụ lưu mật khẩu bằng thuật toán hash nhanh như SHA-256. Khi database bị lộ, kẻ tấn công có thể chạy hàng nghìn hoặc hàng triệu phép thử mật khẩu **độc lập** trên nhiều lõi CPU, GPU hay phần cứng chuyên dụng. Giới hạn số lần đăng nhập ở API không làm chậm các phép thử đó vì chúng diễn ra trên bản sao dữ liệu.

**Memory hardness** là đặc tính khiến mỗi phép tính cần lượng bộ nhớ đáng kể và có các phụ thuộc truy cập dữ liệu; việc mở rộng sang nhiều phép tính đồng thời đòi hỏi thêm dung lượng và băng thông bộ nhớ, chứ không chỉ tăng số đơn vị tính toán. Đó là một lý do Argon2id và scrypt hữu ích khi bảo vệ mật khẩu trước dò đoán ngoại tuyến.

Nhưng **memory-hard không có nghĩa là không thể chạy song song**. Argon2id còn có một tham số tên là `p`, thường gọi là *parallelism*. Vì vậy cần phân biệt rõ: «một phép hash dùng nhiều lane xử lý» và «kẻ tấn công thử nhiều mật khẩu cùng lúc» là hai khái niệm khác nhau.

Bài thuộc chương **Memory hardness** của mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Ta sẽ làm rõ độ song song ở từng tầng, cách hiểu tham số `m`, `t`, `p` của Argon2id, so sánh với bcrypt, scrypt, PBKDF2, rồi thực hành lựa chọn chi phí và nâng cấp hash phù hợp với hạ tầng xác thực.

## 2. Ba loại song song cần phân biệt

| Tầng | Đối tượng chạy đồng thời | Ai quyết định? | Ý nghĩa bảo mật và vận hành |
| --- | --- | --- | --- |
| **Bên trong một phép hash** | Nhiều *lane* của một lần tính Argon2id | Tham số `p` và cách cài đặt thư viện | Có thể khai thác nhiều lõi để giảm độ trễ một phép hash, nhưng vẫn dùng tài nguyên của cùng một phép xác minh |
| **Giữa các yêu cầu đăng nhập** | Nhiều tác vụ xác minh mật khẩu của nhiều tài khoản | Ứng dụng, hàng đợi, thread pool, giới hạn đồng thời | Tác động trực tiếp đến tải CPU/RAM, thời gian chờ và khả năng chịu DoS |
| **Giữa các ứng viên tấn công** | Nhiều mật khẩu đoán thử trên bản sao hash | Kẻ tấn công và phần cứng của họ | Quyết định năng suất dò đoán ngoại tuyến; cần xem giới hạn bộ nhớ và băng thông |

Ví dụ hệ thống chọn Argon2id với `p=4`:

- **Một** lời gọi tạo hoặc kiểm tra hash có thể sử dụng tối đa nhiều lane xử lý của **cùng phép tính** theo đặc tả.
- **Mười** yêu cầu đăng nhập đồng thời tạo ra mười phép xác minh riêng; không phải một phép tính với `p=40`.
- Kẻ tấn công có thể chạy **nhiều nghìn ứng viên độc lập** theo năng lực hạ tầng, bất kể `p` của mỗi phép hash là bao nhiêu. Họ vẫn phải tính đúng thuật toán và tham số đã lưu cho từng ứng viên.

Một sơ đồ khái niệm:

```mermaid
flowchart TD
    A["Một password hash mục tiêu"] --> B["Nhiều mật khẩu ứng viên độc lập"]
    B --> C["Phép thử 1: Argon2id(m, t, p)"]
    B --> D["Phép thử 2: Argon2id(m, t, p)"]
    B --> E["Phép thử N: Argon2id(m, t, p)"]
    C --> F["Mỗi phép thử có các lane nội bộ"]
    D --> F
    E --> F
    F --> G["Tranh chấp dung lượng, băng thông RAM và năng lực xử lý"]
```

Sơ đồ không ngụ ý các phép thử phải được triển khai bằng cùng số thread vật lý: thư viện và nền tảng phần cứng có thể lập lịch các lane khác nhau.

## 3. Vì sao memory hardness hạn chế khả năng mở rộng song song?

Với hash mật mã nhanh, mỗi phép tính thường cần ít bộ nhớ và rất nhiều phép thử độc lập có thể được thực hiện bằng phần cứng có năng lực tính toán cao. Với **Argon2id/scrypt**, mỗi phép thử còn phải xử lý vùng nhớ đáng kể. Nếu muốn chạy thêm phép thử đồng thời, kẻ tấn công phải giải quyết cả:

1. **Dung lượng RAM/VRAM:** mỗi phép thử cần một vùng nhớ làm việc tương ứng với thuật toán và cấu hình.
2. **Băng thông bộ nhớ:** nhiều phép thử cùng đọc/ghi vùng nhớ, có thể khiến bộ nhớ chứ không phải CPU trở thành nút thắt.
3. **Độ trễ và phụ thuộc dữ liệu:** không phải mọi bước đều có thể tự do sắp xếp hay bỏ qua mà không trả chi phí.
4. **Giá phần cứng và điện năng:** bộ nhớ đủ lớn, đủ nhanh và khả năng truy cập đồng thời cũng là tài nguyên có chi phí.

Đây là sự **tăng chi phí kinh tế của việc dò đoán**, không phải bằng chứng GPU/ASIC bất lực trước thuật toán memory-hard. Kẻ tấn công có thể phân tán trên nhiều máy, khai thác đặc điểm phần cứng và đánh đổi thời gian với bộ nhớ theo những cách nhất định.

### Ví dụ giới hạn theo dung lượng bộ nhớ

Giả sử một cấu hình Argon2id sử dụng khoảng **64 MiB bộ nhớ làm việc cho mỗi phép tính**. Một thiết bị có **8 GiB bộ nhớ khả dụng chỉ dành cho các phép tính này** có giới hạn dung lượng lý thuyết khoảng:

```text
8 GiB / 64 MiB = 128 phép tính đồng thời
```

**128 không phải thông lượng thực tế.** Hệ điều hành, thư viện, dữ liệu phụ trợ, giới hạn CPU, băng thông bộ nhớ, khả năng phân bổ bộ nhớ và cơ chế lập lịch khiến số phiên đồng thời hiệu quả có thể thấp hơn đáng kể. Một phép tính chạy xong trong bao lâu cũng không suy ra được từ phép chia dung lượng này.

Nếu tăng chi phí bộ nhớ của **mỗi phép hash** từ 64 MiB lên 128 MiB trong khi giữ nguyên khả năng cung cấp bộ nhớ của thiết bị, giới hạn theo *dung lượng* giảm đi một nửa. Nhưng thời gian thực và tốc độ thử/giây **không bắt buộc** giảm đúng một nửa: còn phụ thuộc mức sử dụng băng thông, CPU và thuật toán.

**Kết luận kỹ thuật:** để đánh giá độ khó dò đoán ngoại tuyến phải nhìn **chi phí cho một ứng viên và mức song song có thể đạt được**, thay vì chỉ hỏi «hash mất bao nhiêu mili-giây trên laptop của tôi?».

## 4. Hiểu chính xác `m`, `t` và `p` trong Argon2id

Argon2id kết hợp các chiến lược truy cập bộ nhớ của họ Argon2 để làm password hashing. Ba tham số chính:

| Tham số | Đơn vị và ý nghĩa | Hiểu sai thường gặp |
| --- | --- | --- |
| `m` — *memory cost* | Lượng bộ nhớ cho **toàn bộ một phép hash**, thường khai báo bằng KiB | «`p=4` thì phải nhân `m` lên bốn lần» |
| `t` — *time cost* | Số lượt đi qua cấu trúc bộ nhớ (*passes*) | «`t=3` đồng nghĩa đúng ba giây» |
| `p` — *parallelism* | Số *lane* làm việc trong cấu trúc Argon2, tạo khả năng xử lý song song | «`p=4` khiến hash an toàn gấp bốn hoặc phục vụ gấp bốn số lượt đăng nhập» |

Trong cấu trúc Argon2, bộ nhớ được chia cho các lane; những phần việc độc lập trong từng giai đoạn có thể được xử lý song song, còn các phụ thuộc giữa giai đoạn tạo ràng buộc đồng bộ. **`m` chỉ tổng bộ nhớ của phép hash, không phải số MiB cấp riêng cho mỗi lane.**

Ví dụ hai cấu hình minh họa:

```text
A: Argon2id(memory_cost=65536 KiB, time_cost=3, parallelism=1)
B: Argon2id(memory_cost=65536 KiB, time_cost=3, parallelism=4)
```

Cả A và B đều yêu cầu khoảng **64 MiB cho một phép hash** theo tham số `m`. B có bốn lane, **không tự biến thành 256 MiB**. Trong thực tế, bộ nhớ tổng của tiến trình còn phụ thuộc phần overhead thư viện và các thread được dùng.

Một định dạng hash có thể chứa:

```text
$argon2id$v=19$m=65536,t=3,p=4$[salt-base64]$[hash-base64]
```

Đây chỉ là **minh họa cấu trúc PHC**, không phải chuỗi hash hoàn chỉnh để xác minh. Salt là dữ liệu ngẫu nhiên riêng cho từng hash; tham số `m`, `t`, `p` và salt được lưu công khai cùng hash. Người xác minh phải sử dụng **chính tham số lịch sử trong bản ghi** trước khi cân nhắc nâng cấp hash.

### Tăng `p` có giúp hay làm yếu hệ thống?

Không thể trả lời chỉ bằng số `p`.

- Trên máy có nhiều lõi và đủ băng thông RAM, tăng `p` **có thể** giảm độ trễ của **một** phép hash vì một phần công việc được xử lý song song.
- Tăng `p` cũng có thể tăng số thread/lõi bận cho **mỗi** phép xác minh, làm giảm số yêu cầu đăng nhập có thể xử lý đồng thời và gây tranh chấp bộ nhớ.
- Khi CPU hoặc băng thông bộ nhớ đã bão hòa, tăng `p` có thể **không cải thiện** hoặc thậm chí làm xấu độ trễ/throughput.
- Với kẻ tấn công, các lane của một phép hash cũng có thể được tính song song. Tăng `p` **không phải** một phép tăng bảo mật tuyến tính theo `p`.
- `p` là tham số thuật toán ảnh hưởng đến kết quả hash. Khi đổi cấu hình, cần lưu và xác minh theo tham số của hash cũ; không được thay `p` trong metadata rồi giả định verifier vẫn hợp lệ.

Vì thế, không nên coi `p=1` luôn nhanh hơn, `p=4` luôn an toàn hơn, hay `p=8` luôn sử dụng tám lõi hiệu quả. Hãy đo thực tế với cấu hình `m`, `t` và `p` **cùng nhau**.

## 5. So sánh ý nghĩa parallelism giữa các thuật toán

Các thuật toán password hashing đều nhằm nâng chi phí đoán mật khẩu, nhưng cách kiểm soát tài nguyên khác nhau.

| Thuật toán | Điều chỉnh chi phí | Liên quan đến song song | Nhận xét |
| --- | --- | --- | --- |
| **Argon2id** | `m`, `t`, `p` | `p` là số lane trong **một** phép hash; `m` là tổng bộ nhớ của phép đó | Thường được ưu tiên cho hệ thống mới khi thư viện và hạ tầng hỗ trợ |
| **scrypt** | `N`, `r`, `p` | `p` điều khiển số phần tính toán độc lập; cách phân bổ bộ nhớ/thread phụ thuộc triển khai | Memory-hard; tham số `p` của scrypt **không đồng nghĩa** `p` của Argon2 |
| **bcrypt** | `cost`, thường ở dạng số mũ số vòng làm việc | Một phép băm không có tham số lane như Argon2; **nhiều ứng viên khác nhau** vẫn có thể chạy đồng thời | Chú ý giới hạn đầu vào thường gặp 72 byte và chi phí thực tế của thư viện |
| **PBKDF2-HMAC** | `iterations` cùng PRF/HMAC | Mỗi phép dẫn xuất có các bước phụ thuộc; **các mật khẩu ứng viên độc lập vẫn song song được** | Tăng chi phí CPU nhưng không memory-hard như Argon2id/scrypt |
| **SHA-256 trực tiếp** | Không có work factor chuyên cho password hashing | Rất thuận lợi cho tính toán quy mô lớn | Không dùng độc lập để lưu mật khẩu, dù có thêm salt |

Với scrypt, `N` và `r` chi phối mạnh lượng bộ nhớ/công việc của mỗi phần tính toán, còn `p` tăng tổng công việc có thể được xử lý bằng các phần độc lập. **Không sao chép cùng một bộ số `N,r,p` thành `m,t,p` của Argon2**: tên tham số giống nhau không bảo đảm cùng đơn vị hoặc hiệu quả.

Với bcrypt hoặc PBKDF2, việc thiếu tham số `p` **không** làm kẻ tấn công phải thử từng mật khẩu nối tiếp. Họ có thể chạy các phép thử **độc lập** trên nhiều lõi hoặc máy. Vì vậy khác biệt quan trọng không chỉ là một phép hash có hỗ trợ nhiều thread, mà là **tài nguyên tối thiểu để thử nhiều ứng viên cùng lúc**.

### Salt và pepper không thay thế memory hardness

- **Salt** cần ngẫu nhiên và riêng cho từng hash; giúp chống việc các tài khoản dùng cùng mật khẩu có cùng digest và giảm hiệu quả bảng tính sẵn. Salt không làm mỗi phép thử hash nhanh trở nên memory-hard.
- **Pepper**, nếu có, là secret nằm ngoài database. Nó có thể bảo vệ tình huống chỉ lộ hash mà chưa lộ secret, nhưng đòi hỏi quản lý khóa và xoay vòng. Nếu pepper bị lộ, chi phí của KDF và chất lượng mật khẩu vẫn là tuyến phòng vệ chính.
- **MFA** và rate limit bảo vệ luồng đăng nhập trực tuyến; chúng không trực tiếp làm chậm phép thử offline trên database đã bị sao chép.

## 6. Chọn tham số để đáp ứng cả bảo mật và tải đăng nhập

Một hệ thống cần trả lời **hai câu hỏi đồng thời**:

1. Mỗi ứng viên mật khẩu sẽ khiến kẻ tấn công phải chi bao nhiêu CPU/bộ nhớ/băng thông?
2. Khi nhiều người dùng xác minh đồng thời, máy chủ có đủ RAM/CPU để phục vụ mà không tự gây từ chối dịch vụ?

### 6.1. Quy trình benchmark thực tế

1. **Chọn thuật toán và thư viện đã được duy trì.** Với hệ thống mới, thường xem xét Argon2id trước; tham khảo khuyến nghị bảo mật hiện hành để có mức chi phí xuất phát.
2. **Giữ `m` và `t` cố định, so sánh `p`** ở một vài giá trị có ý nghĩa, ví dụ 1, 2, 4. Đo thời gian hash và verify trên phần cứng đích; không suy đoán rằng tăng `p` sẽ cải thiện tuyến tính.
3. **Thử thay đổi `m`/`t` cùng `p`** để tìm cấu hình cân bằng giữa chi phí ngoại tuyến và độ trễ chấp nhận được. Kiểm tra cả cấu hình tối thiểu áp dụng cho các máy yếu hơn trong cụm.
4. **Đo ở tải đồng thời thực tế**: độ trễ p50/p95/p99, throughput xác minh/giây, bộ nhớ đỉnh, băng thông bộ nhớ, CPU, hàng đợi và tỷ lệ timeout.
5. **Kiểm tra tình huống lạm dụng**: nhiều đăng nhập sai, bot gửi yêu cầu song song hoặc đầu vào cực dài. Bảo đảm quota, giới hạn kích thước input, giới hạn công việc đồng thời và giám sát hoạt động đúng.
6. **Ghi lại cấu hình trong hash** và có lộ trình nâng cấp cho tài khoản cũ. Đánh giá lại định kỳ khi phần cứng hoặc mô hình rủi ro thay đổi.

Đừng chỉ benchmark **một phép hash đơn lẻ** trên máy phát triển rồi dùng kết quả đó làm cấu hình sản xuất. Một giá trị `p` giảm độ trễ đơn lẻ đôi khi lại làm giảm thông lượng đăng nhập của cả cụm vì các lời gọi cùng tranh lõi CPU hoặc băng thông RAM.

### 6.2. Giới hạn đồng thời trên máy chủ

Ví dụ một dịch vụ đặt `m=64 MiB` cho mỗi phép xác minh. Nếu cho phép 100 phép chạy đồng thời trên một nút, riêng vùng nhớ làm việc lý thuyết đã khoảng **6,25 GiB**, chưa tính RAM của ứng dụng, cache, kết nối và overhead thư viện.

Một giới hạn sơ bộ về số phép hash đồng thời là:

```text
max_concurrent_by_memory
    <= floor(memory_budget_for_hashes / memory_per_hash)
```

Đây chỉ là **giới hạn dung lượng**. Còn phải đo CPU, số lane/thread, băng thông và độ trễ để đặt hạn mức thấp hơn khi cần. Nếu `p` tăng, tổng RAM định mức cho **mỗi** phép Argon2id vẫn do `m` quy định, nhưng nhu cầu thực thi song song trên CPU có thể tăng.

Các cơ chế hữu ích gồm: hàng đợi giới hạn kích thước, semaphore/thread pool cho tác vụ KDF, rate limit theo IP/tài khoản và giám sát. Nếu hệ thống không có chỗ xử lý, nên trả lỗi dịch vụ phù hợp hoặc điều tiết an toàn; không âm thầm chuyển sang hash nhanh hơn hay giảm tham số bảo mật để tăng tốc đăng nhập.

## 7. Thực hành Python: so sánh `p=1`, `p=2` và `p=4`

Ví dụ dùng thư viện `argon2-cffi` để đo thời gian tạo và xác minh **một** password hash với cùng `m`, `t` nhưng `p` khác nhau. Thư viện tự sinh salt ngẫu nhiên, đồng thời đóng gói thuật toán, tham số và salt vào chuỗi hash.

```python
from statistics import median
from time import perf_counter

from argon2 import PasswordHasher

SAMPLE = "chi-la-mat-khau-demo-khong-su-dung-thuc-te"


def benchmark_one_parallelism(p: int, repeats: int = 3) -> dict:
    hasher = PasswordHasher(
        time_cost=3,
        memory_cost=65536,  # KiB = 64 MiB cho TOÀN BỘ phép hash
        parallelism=p,
        hash_len=32,
        salt_len=16,
    )
    hash_times = []
    verify_times = []

    for _ in range(repeats):
        start = perf_counter()
        stored = hasher.hash(SAMPLE)
        hash_times.append(perf_counter() - start)

        start = perf_counter()
        assert hasher.verify(stored, SAMPLE)
        verify_times.append(perf_counter() - start)

    return {
        "p": p,
        "hash_median_ms": round(median(hash_times) * 1000, 1),
        "verify_median_ms": round(median(verify_times) * 1000, 1),
    }


for lanes in (1, 2, 4):
    print(benchmark_one_parallelism(lanes))
```

**Cách đọc kết quả:**

- Các giá trị thời gian được **đo trên máy chạy mã**, không phải benchmark có thể suy ra trước. Kết quả có thể khác trên máy thật, máy ảo, container, CPU chia sẻ hoặc cấu hình thư viện khác.
- Ba lần đo chỉ để minh họa. Khi chọn tham số sản xuất, cần đo nhiều lượt sau warm-up, kiểm tra cả độ trễ cao, RAM và các request đồng thời.
- Chỉ đo và in **thời gian**, không in mật khẩu, hash thực hay token nhạy cảm vào log vận hành.
- `p=4` có thể nhanh hơn hoặc không nhanh hơn `p=1` trên một máy; bài thử này **chưa chứng minh** cấu hình nào chống brute force ngoại tuyến tốt hơn hoặc chịu tải đồng thời tốt hơn.
- Không chạy thử tải nặng tùy tiện trên máy chủ sản xuất; dùng môi trường staging có giới hạn tài nguyên.

### Xác minh hash cũ và nâng cấp khi đổi tham số

Tham số `p` là một phần của metadata hash đã lưu. Khi thay đổi cấu hình đang áp dụng, hãy **xác minh bằng thuật toán và tham số lịch sử trước**, rồi chỉ rehash khi mật khẩu người dùng vừa nhập được xác minh đúng:

```python
from argon2.exceptions import InvalidHashError, VerificationError

current = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=2,
    hash_len=32,
    salt_len=16,
)


def verify_and_upgrade(
    stored_hash: str, candidate_password: str
) -> tuple[bool, str | None]:
    try:
        # verify() đọc m, t, p và salt từ stored_hash.
        current.verify(stored_hash, candidate_password)
    except (VerificationError, InvalidHashError):
        return False, None

    if current.check_needs_rehash(stored_hash):
        # Sinh salt mới, lưu tham số m/t/p của cấu hình hiện tại.
        return True, current.hash(candidate_password)
    return True, None
```

Nếu có hash mới, backend cần cập nhật bản ghi bằng transaction hoặc điều kiện «hash cũ vẫn bằng giá trị đã xác minh» để tránh ghi đè một lần đổi mật khẩu đồng thời. Các tài khoản cũ lưu bcrypt, PBKDF2 hoặc scrypt cần bộ xác minh tương thích theo định dạng lịch sử, rồi chuyển sang định dạng mới sau khi xác thực thành công hoặc đặt lại mật khẩu.

**Không thể lấy một chuỗi hash cũ và sửa trực tiếp `p=1` thành `p=4`** để nâng cấp. Thay đổi tham số làm thay đổi phép tính; để tạo hash mới đúng phải có mật khẩu gốc ở thời điểm đăng nhập hoặc reset hợp lệ.

## 8. Những cách hiểu sai và hậu quả

| Nhận định | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| «`p=4` nghĩa là một hash dùng RAM gấp bốn `p=1` nếu giữ nguyên `m`» | **Sai** | `m` là tổng bộ nhớ định mức cho một phép Argon2id; các lane chia phần bộ nhớ này |
| «`p=4` luôn làm hash chạy nhanh gấp bốn» | **Sai** | Phụ thuộc lõi CPU, bộ nhớ, đồng bộ, thư viện và tải đồng thời |
| «Tăng `p` cũng là tăng khả năng chịu ngoại tuyến gấp bốn» | **Sai** | Kẻ tấn công có thể khai thác lane song song; phải đánh giá tài nguyên thực và tham số tổng thể |
| «Memory-hard nghĩa là GPU không thể crack» | **Sai** | GPU/ASIC vẫn chạy được, nhưng có thêm chi phí bộ nhớ và băng thông |
| «Một request có `p=4` tương đương bốn request `p=1`» | **Sai** | Một phép hash nhiều lane khác với bốn phép hash độc lập |
| «Rate limit chặn được chương trình đang thử hash đã lấy từ database» | **Sai** | Rate limit của dịch vụ chỉ tác động các request trực tuyến |
| «Salt riêng giải quyết được vấn đề chạy song song hàng loạt» | **Chưa đủ** | Salt giảm chia sẻ kết quả giữa các bản ghi, nhưng từng ứng viên vẫn có thể được thử với salt đã biết |
| «Tăng `m` vô hạn là phương án an toàn nhất» | **Sai** | Chi phí cao quá mức có thể gây DoS và làm dịch vụ không phục vụ được người dùng |

### Phân tích tình huống

Một máy chủ xác thực có 8 lõi CPU, RAM giới hạn cho khối xác minh và nhiều lượt đăng nhập vào đầu giờ làm việc. Nhóm phát triển chọn Argon2id với `m=65536 KiB`, `t=3` và tăng `p` từ 1 lên 8 vì cho rằng «sử dụng nhiều lõi hơn sẽ vừa nhanh vừa an toàn hơn».

Điểm cần đánh giá trước khi triển khai:

1. **Độ trễ một hash** có giảm không khi tăng `p` trên chính CPU, thư viện và môi trường triển khai?
2. **Thông lượng khi nhiều request đồng thời** có tăng hay các phép xác minh giành cùng tám lõi và gây hàng đợi dài hơn?
3. Mỗi lần verify vẫn cần khoảng **64 MiB theo `m`**, vậy RAM, băng thông bộ nhớ và overhead có đủ cho số request được phép chạy đồng thời?
4. Nếu bot tạo nhiều lượt đăng nhập sai, giới hạn song song, rate limit và cơ chế từ chối khi quá tải hoạt động thế nào?
5. Khi cấu hình `p` thay đổi, các hash đã lưu sẽ được xác minh và **nâng cấp** ra sao mà không khóa người dùng?

**Đáp án định hướng:** không có cơ sở kết luận `p=8` tối ưu chỉ từ số lõi CPU. Cần benchmark cả tác vụ đơn lẻ và tải đồng thời, chọn `m,t,p` theo rủi ro và năng lực thật, giới hạn số công việc KDF chạy cùng lúc, rồi nâng cấp hash dần sau lần đăng nhập hợp lệ.

## 9. Câu hỏi tự kiểm tra

1. Trong Argon2id, `p` là số lane của một phép tính hay số request đăng nhập mà ứng dụng chấp nhận cùng lúc?
2. Nếu `m=65536 KiB` và `p=4`, mỗi hash cần 64 MiB hay 256 MiB bộ nhớ định mức?
3. Tại sao memory hardness làm tấn công quy mô lớn đắt hơn nhưng không khiến GPU bất lực?
4. Vì sao đo latency của một phép verify không đủ để chọn `p` cho hệ thống có nhiều đăng nhập đồng thời?
5. `p` của scrypt có thể được hiểu và đặt bằng cùng con số `p` của Argon2id mà không kiểm tra khác biệt không?
6. Một hệ thống dùng bcrypt hoặc PBKDF2 không có tham số lane có ngăn được kẻ tấn công kiểm tra nhiều mật khẩu ứng viên song song không?
7. Vì sao tăng cost quá cao có thể làm chính dịch vụ gặp vấn đề từ chối dịch vụ?
8. Khi chuyển `p=1` sang `p=2` cho hash mới, tại sao không thể chỉ sửa metadata của hash đã lưu?
9. Salt, pepper, rate limit và MFA đóng vai trò gì khác với memory hardness?

**Điểm cần ghi nhớ:** **parallelism** xuất hiện ở ba tầng: các lane trong một password hash, nhiều lần xác minh trên máy chủ, và nhiều mật khẩu ứng viên mà kẻ tấn công thử cùng lúc. Argon2id dùng `m` cho **tổng bộ nhớ mỗi phép hash**, `t` cho số lượt và `p` cho số lane; tăng `p` không tương đương tăng RAM tuyến tính hay tự tăng độ an toàn. Muốn chống dò đoán ngoại tuyến, phải kết hợp thuật toán memory-hard có salt riêng, tham số được benchmark, mật khẩu khó đoán và quy trình nâng cấp hash. Để bảo vệ dịch vụ trực tuyến, cần thêm giới hạn đồng thời, rate limit, MFA và quản lý phiên an toàn.

### Tài liệu tham khảo

- IETF, [RFC 9106 — Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106.html) — cấu trúc lane, các tham số `m,t,p` và mục tiêu memory hardness.
- IETF, [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914.html) — các tham số `N,r,p` và thiết kế scrypt.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — chọn thuật toán, salt, pepper, work factor và điều chỉnh chi phí.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — hướng dẫn lưu trữ và xác minh mật khẩu.
