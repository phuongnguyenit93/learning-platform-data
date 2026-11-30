# Tăng chi phí tính toán

**Work factor** (hệ số công việc hoặc mức chi phí) là tập tham số quyết định một lần **password hashing** tốn bao nhiêu thời gian, CPU và, đối với một số thuật toán, bộ nhớ. Khi lưu mật khẩu bằng Argon2id, scrypt, bcrypt hoặc PBKDF2, máy chủ chủ động chọn chi phí đủ lớn để việc kiểm tra một mật khẩu ứng viên trở nên tốn kém. Điều này làm chậm kẻ tấn công khi họ lấy được bảng hash và thử đoán mật khẩu **ngoại tuyến**.

Bài **“Tăng chi phí tính toán”** thuộc chương **Work factor** trong module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Trọng tâm là hiểu tác dụng và giới hạn của chi phí, chọn tham số trên phần cứng thực, cân bằng độ trễ và tải đồng thời, rồi nâng cấp hash theo thời gian. Tăng work factor không thay thế **salt ngẫu nhiên riêng**, mật khẩu khó đoán, phân biệt hashing với mã hóa thông thường hoặc bảo vệ luồng đăng nhập.

## 1. Vì sao password hashing phải cố ý tốn tài nguyên?

Các hàm băm tổng quát như SHA-256 được thiết kế để tính nhanh. Trong kiểm tra tính toàn vẹn, tốc độ cao rất hữu ích; trong lưu mật khẩu, tốc độ cao cho phép kẻ tấn công thử rất nhiều ứng viên sau khi lấy được cơ sở dữ liệu. Dùng `SHA256(password)` hoặc tự ghép `SHA256(salt || password)` không tạo ra lớp bảo vệ đủ chi phí cho mục tiêu này.

Hàm password hashing chuyên dụng đưa vào các phép tính lặp lại và, với thuật toán *memory-hard*, yêu cầu bộ nhớ đáng kể trong khi băm. Mỗi lần đăng nhập hợp lệ phải trả chi phí này một lần. Nếu kẻ tấn công thử hàng triệu mật khẩu, chi phí ấy lặp lại cho từng ứng viên và từng salt liên quan.

```text
Đăng ký:
  password + salt mới + chính sách chi phí hiện tại
              |
              v
     Password hashing chậm có chủ đích
              |
              v
   chuỗi lưu trữ gồm thuật toán, tham số, salt, hash

Đăng nhập:
  password vừa nhập + chuỗi hash đã lưu
              |
              v
    verify() dùng lại salt/tham số đã lưu
              |
              v
   đúng / sai  --> đúng và hash cũ? --> rehash để nâng cấp

Kẻ tấn công có bản sao bảng hash:
  từng mật khẩu dự đoán + salt của bản ghi
              |
              v
      lặp lại công việc tính toán tương ứng
```

**Hai loại chi phí cần phân biệt:**

- **Thời gian xác minh hợp lệ:** thời gian máy chủ tiêu tốn mỗi lần xử lý yêu cầu đăng nhập hoặc đổi mật khẩu, ảnh hưởng độ trễ và năng lực phục vụ.
- **Chi phí tấn công ngoại tuyến:** lượng công việc kẻ tấn công phải thực hiện cho mỗi ứng viên trên phần cứng của họ, tính cả khả năng song song và tối ưu phần cứng.

Độ trễ 200 ms trên máy chủ **không có nghĩa** kẻ tấn công chỉ thử được 5 mật khẩu/giây: họ có thể dùng nhiều lõi, nhiều GPU hoặc phần cứng khác. Work factor làm tăng chi phí, nhưng không cho phép suy ra trực tiếp tốc độ bẻ khóa chỉ từ thời gian một request.

## 2. Các trục tăng chi phí

| Trục chi phí | Ý nghĩa | Thuật toán tiêu biểu | Hệ quả vận hành |
| --- | --- | --- | --- |
| **Thời gian/lượt xử lý** | Tăng số phép tính mà mỗi lần thử phải thực hiện | Argon2id: `t`; PBKDF2: số vòng lặp | Tăng CPU time và độ trễ; tải đồng thời dễ làm đầy hàng đợi |
| **Bộ nhớ làm việc** | Buộc phép tính cần một lượng RAM nhất định, làm việc nhân bản ồ ạt đắt hơn | Argon2id: `m`; scrypt: `N` và `r` | Tăng RAM, băng thông bộ nhớ; phải giới hạn đồng thời và kiểm thử rủi ro cạn bộ nhớ |
| **Mức song song nội tại** | Kiểm soát cách một phép hash phân chia công việc | Argon2id: `p`; scrypt: tham số `p` với ý nghĩa thuật toán riêng | Thay đổi cách dùng CPU, thời gian hoàn tất, khả năng phục vụ nhiều request; không mặc định tăng mức bảo vệ |
| **Hệ số công việc** | Tăng chi phí theo công thức đặc thù của thuật toán | bcrypt: `cost` | Tăng `cost` một đơn vị thường xấp xỉ **gấp đôi** công việc tính toán |

Không thể đặt cùng con số `3`, `12` hoặc `100000` cho các thuật toán rồi kết luận chúng tương đương bảo mật. Cách diễn giải tham số, yêu cầu tài nguyên và năng lực triển khai khác nhau.

### 2.1. CPU-hard và memory-hard khác nhau

**PBKDF2** thực hiện nhiều vòng lặp PRF (thường HMAC). **bcrypt** cũng yêu cầu lượng tính toán tăng theo cost. Cả hai có giá trị sử dụng trong môi trường phù hợp nhưng không tạo áp lực bộ nhớ lớn giống những hàm memory-hard hiện đại.

**Argon2id** và **scrypt** dùng bộ nhớ làm việc đáng kể. Kẻ tấn công muốn chạy rất nhiều phép thử song song phải tính cả giới hạn RAM, băng thông và hiệu năng xử lý bộ nhớ của phần cứng. Điều này có thể làm tăng giá thành tấn công quy mô lớn so với thuật toán chủ yếu đòi CPU, nhưng không loại bỏ khả năng tấn công.

**Không đánh đồng “cấp nhiều RAM” với “bất khả phá”.** Bộ nhớ quá lớn cũng khiến chính dịch vụ hợp lệ dễ bị làm nghẽn khi có nhiều request đồng thời.

## 3. Work factor của Argon2id, bcrypt, scrypt và PBKDF2

| Thuật toán | Tham số điều chỉnh chính | Cách tham số ảnh hưởng | Lưu ý khi tăng chi phí |
| --- | --- | --- | --- |
| **Argon2id** | `memory_cost` (KiB), `time_cost` (số pass), `parallelism` (lane) | Tăng bộ nhớ và thời gian; mức song song quyết định bố trí công việc trong một phép hash | Benchmark đồng thời RAM/CPU; `memory_cost` là dung lượng bộ nhớ làm việc của **một phép băm**, không nên nhân thêm với `parallelism` như thể mỗi lane cấp toàn bộ `m` |
| **scrypt** | `N`, `r`, `p` | `N` là CPU/memory cost, `r` ảnh hưởng kích thước khối, `p` tăng công việc song song theo thiết kế | Bộ nhớ làm việc cốt lõi thường tỷ lệ gần `128 × N × r` byte, chưa tính overhead; giới hạn và hành vi thư viện vẫn phải được kiểm tra |
| **bcrypt** | `cost` (logarithmic work factor) | Số bước chính tăng xấp xỉ theo `2^cost`; tăng cost thêm 1 thường làm thời gian gần gấp đôi | Chủ yếu tính toán CPU; nhiều triển khai giới hạn đầu vào khoảng 72 **byte**, cần làm rõ cách xử lý mật khẩu dài |
| **PBKDF2-HMAC** | Số vòng lặp, PRF (ví dụ HMAC-SHA-256) | Tăng vòng lặp gần tuyến tính với công việc của phép tính trên cùng triển khai | Không memory-hard; dùng số vòng lặp theo chính sách hiện hành và benchmark trên hạ tầng thật |

**Argon2id** thường là lựa chọn ưu tiên cho hệ thống mới khi có thư viện được duy trì. **scrypt** có thể phù hợp nếu Argon2id không sẵn có; **bcrypt** hữu ích với hệ thống cần tương thích; **PBKDF2** có thể cần trong môi trường yêu cầu tiêu chuẩn/triển khai nhất định. Hệ thống phải hiểu thuật toán đang dùng và có kế hoạch nâng cấp khi điều kiện thay đổi.

### 3.1. Tăng tham số nào trước?

Với **Argon2id**, nên xem xét khả năng cấp phát bộ nhớ thực tế trước: lựa chọn `memory_cost` tương thích RAM và mức request đồng thời, sau đó đo độ trễ với `time_cost` và `parallelism` phù hợp. Việc tăng `p` không đương nhiên làm công việc của kẻ tấn công khó hơn; nó có thể giúp một hash sử dụng nhiều lõi để hoàn thành sớm hơn nhưng cạnh tranh với request khác. Cần đo toàn bộ dịch vụ.

Với **scrypt**, thay `N`, `r` hoặc `p` đều có thể làm biến đổi CPU/RAM theo cách khác nhau; đừng lấy một cấu hình trên Internet rồi áp dụng mà không hiểu giới hạn thư viện. Với **bcrypt**, tăng `cost` theo các mức nhỏ và xem lại độ trễ, đặc biệt khi có nhiều request đồng thời. Với **PBKDF2**, tăng số vòng lặp và xem xét PRF hiện hành, nhưng nhớ rằng CPU/GPU của kẻ tấn công cũng tiến bộ.

## 4. Salt và work factor bổ trợ nhau ra sao?

**Salt** là giá trị ngẫu nhiên khác nhau giữa các lần tạo hash; nó thường nằm ngay trong chuỗi hash cùng tham số. Salt **không phải bí mật** và **không tăng entropy mật khẩu**. Salt ngăn việc nhiều tài khoản có cùng mật khẩu tạo chung một hash và khiến bảng rainbow hoặc bảng hash tính sẵn khó tái sử dụng giữa các salt.

**Work factor** làm **mỗi phép thử** tốn tài nguyên hơn. Hai cơ chế giải quyết các khía cạnh khác nhau của dò đoán ngoại tuyến.

| Cấu hình | Rủi ro chủ yếu |
| --- | --- |
| SHA-256 thuần, không salt | Băm quá nhanh; dễ dùng lại kết quả đã tính; cùng mật khẩu tạo cùng hash |
| SHA-256 + salt riêng | Giảm tái sử dụng bảng tính sẵn nhưng mỗi lần thử vẫn rất nhanh |
| Thuật toán password hashing tốn chi phí nhưng salt chung | Mỗi phép thử tốn hơn, nhưng có thể tái sử dụng công việc theo salt chung, nhận biết hash trùng |
| **Argon2id/scrypt/bcrypt/PBKDF2 có salt riêng và chi phí phù hợp** | Giảm cả khả năng dùng lại kết quả tính trước lẫn tốc độ thử; còn phụ thuộc entropy mật khẩu và cấu hình cụ thể |

**Pepper** là bí mật bổ sung có thể được quản lý ở nơi tách khỏi database theo thiết kế được kiểm chứng; nó không phải salt và không thay thế việc chọn chi phí phù hợp. Nếu mật khẩu thuần bị lộ qua log, phishing hoặc mã độc, cả salt lẫn chi phí băm đều không cứu được bí mật đã bị biết.

## 5. Tăng work factor có làm tăng bảo mật tuyến tính?

Trong mô hình đơn giản, nếu một phép hash tốn `c` đơn vị tài nguyên và kẻ tấn công thử `q` ứng viên, chi phí tuần tự gần `q × c`. Khi tăng `c`, chi phí tổng tăng nếu các giả định còn giữ nguyên. Tuy nhiên, không thể khẳng định mức độ khó phá của mật khẩu tăng theo số vòng lặp một cách tương đương với số bit entropy.

Giả sử một ứng viên đòi lượng công việc lớn hơn **4 lần** trên cùng loại triển khai và tài nguyên:

- **Đối với kẻ tấn công:** phép thử có thể đắt hơn trên một cấu hình phần cứng nhất định, nhưng họ còn có thể song song hóa, đổi chiến lược đoán, tối ưu kiến trúc hoặc nhắm vào nhiều tài khoản.
- **Đối với dịch vụ:** thời gian CPU/RAM của mỗi lần xác minh tăng; lượng tài nguyên cho toàn bộ lưu lượng đăng nhập cũng tăng, có thể làm giảm thông lượng.
- **Đối với người dùng:** mật khẩu yếu vẫn bị đoán sớm nếu nằm ở đầu danh sách; tăng chi phí không biến mật khẩu `123456` thành bí mật đủ mạnh.

Không nên nói “nếu tăng số vòng lặp gấp đôi thì thêm một bit entropy cho mật khẩu”. **Entropy của bí mật** mô tả độ khó dự đoán đầu vào, còn **work factor** mô tả chi phí thực hiện kiểm tra một đầu vào. Hai đại lượng phải được đánh giá riêng.

### Tính thử ngân sách tài nguyên cho dịch vụ

Giả sử **một phép băm Argon2id minh họa** cần khoảng **64 MiB RAM làm việc** và tại thời điểm cao điểm có **16 phép băm chạy đồng thời**:

\[
64\ \text{MiB/operation} \times 16\ \text{operations} = 1024\ \text{MiB}
\]

Chỉ riêng bộ nhớ làm việc của thuật toán đã xấp xỉ **1 GiB**, chưa tính bộ nhớ tiến trình, web framework, cache, kết nối, bộ đệm, phân mảnh hoặc overhead thư viện. Nếu số phép chạy cùng lúc là 64, phần bộ nhớ này tăng gần **4 GiB**. Vì vậy thông số khả dụng phải được cân với **giới hạn đồng thời**, số worker/process, bộ nhớ máy và tải bất thường.

Đây là ví dụ tính nguồn lực, không phải mức tham số mặc định nên dùng. Ngoài RAM, cần xem sử dụng CPU, băng thông bộ nhớ, độ trễ p95/p99 và khả năng một yêu cầu hashing chiếm tài nguyên quá lâu.

## 6. Quy trình hiệu chỉnh work factor trên hệ thống thực

Đừng chọn một giá trị chỉ vì “càng cao càng an toàn”. Một quy trình có thể kiểm chứng gồm các bước:

1. **Xác định môi trường và mục tiêu:** liệt kê phiên bản thư viện, cấu hình CPU/RAM, container limit, số worker, số phiên đăng nhập đồng thời, SLO độ trễ và giới hạn tài nguyên. Xác định mức tác động có thể chấp nhận cho endpoint đăng nhập, đăng ký, đổi và reset mật khẩu.
2. **Chọn ứng viên ban đầu:** dựa trên hướng dẫn bảo mật **hiện hành** của thuật toán/thư viện và chính sách tổ chức; tránh tự chọn tham số “đẹp” mà không đo. Với Argon2id, ghi cả `m`, `t`, `p`; với bcrypt ghi `cost`; với scrypt ghi `N,r,p`; với PBKDF2 ghi PRF và số vòng lặp.
3. **Benchmark trên máy tương đương production:** đo thời gian `hash` và `verify` với dữ liệu giả, có warm-up và nhiều lần lặp; thử cả mức tải đồng thời giống thực tế. Xác minh kết quả trên cấu hình máy yếu nhất nằm trong nhóm phục vụ.
4. **Đo hiệu ứng cấp hệ thống:** theo dõi độ trễ p50/p95/p99, thông lượng, %CPU, RAM/peak RSS, băng thông bộ nhớ nếu có, hàng đợi và lỗi cạn tài nguyên. Mức chi phí từng hash tốt không đủ nếu toàn hệ thống bị nghẽn.
5. **Thử kịch bản bị lạm dụng:** kiểm tra rate limiting và giới hạn số công việc hashing đang chạy cho một client/tài khoản/hệ thống. Không để số lượng yêu cầu không xác thực vô hạn kích hoạt tính toán RAM cao.
6. **Chọn chính sách có dư địa vận hành:** cấu hình phải đủ tốn kém đối với kẻ tấn công nhưng vẫn đảm bảo khả năng phục vụ khách hợp lệ, kể cả khi tăng đột biến. Ghi rõ thuật toán, tham số, ngày hiệu lực và cơ sở đo.
7. **Giám sát và rà soát:** lặp lại đánh giá khi thay đổi phần cứng, thư viện, quy mô tải hoặc chính sách bảo mật. Kế hoạch nâng cấp hash là thành phần của thiết kế ban đầu.

Một nhóm có thể đặt **ngân sách độ trễ minh họa**, chẳng hạn mong muốn phần hash nằm trong một mức vài trăm mili giây ở tải danh định; đó là mục tiêu vận hành do nhóm chọn, **không phải bảo đảm an toàn hoặc con số khuyến nghị phổ quát**. Nếu ứng dụng chạy trên hệ thống có tài nguyên khác, cách hiệu chỉnh phải thay đổi.

### 6.1. Ví dụ Python: đo chi phí Argon2id với dữ liệu giả

Ví dụ sử dụng `argon2-cffi` (`pip install argon2-cffi`) và các tham số **chỉ minh họa**. Chương trình không dùng mật khẩu thật, không ghi giá trị hash vào log; mục đích là đo các phép tính cơ bản.

```python
from statistics import median
from time import perf_counter

from argon2 import PasswordHasher


def benchmark_hasher(
    *,
    memory_kib: int = 65536,
    time_cost: int = 3,
    parallelism: int = 1,
    samples: int = 7,
) -> tuple[float, float]:
    if samples < 1:
        raise ValueError("samples phải lớn hơn 0")

    hasher = PasswordHasher(
        time_cost=time_cost,
        memory_cost=memory_kib,
        parallelism=parallelism,
        salt_len=16,
    )
    fake_password = "sample-only-password-not-for-real-accounts"

    # Warm-up: tránh kết luận chỉ từ lần gọi khởi động.
    warmup_hash = hasher.hash(fake_password)
    assert hasher.verify(warmup_hash, fake_password)

    hash_ms = []
    verify_ms = []
    for _ in range(samples):
        t0 = perf_counter()
        stored_hash = hasher.hash(fake_password)  # salt mới ở mỗi lần tạo
        hash_ms.append((perf_counter() - t0) * 1000)

        t1 = perf_counter()
        assert hasher.verify(stored_hash, fake_password)
        verify_ms.append((perf_counter() - t1) * 1000)

    # Chỉ trả về thời gian; không in hoặc gửi các chuỗi hash.
    return median(hash_ms), median(verify_ms)


# Chạy trên máy kiểm thử với tài nguyên phù hợp:
# med_hash, med_verify = benchmark_hasher()
# Đo thêm p95, RAM và tải đồng thời ở hệ thống đo riêng.
```

**Cách đọc kết quả:** thời gian trung vị chỉ là điểm khởi đầu. Độ trễ thực tế ở production còn gồm kiểm tra dữ liệu, truy vấn DB, network, hàng đợi và cấp session. Ví dụ trên **không đo** đỉnh RAM, mức đồng thời, p95/p99 hoặc sức chịu tải trước DoS; cần công cụ đo hệ thống và load test riêng. Không chạy benchmark hàng loạt với thông số RAM rất cao trên hệ thống đang phục vụ người dùng.

### 6.2. Một bảng ghi kết quả hiệu chỉnh

| Thông số cần lưu | Ví dụ dạng ghi nhận | Ý nghĩa |
| --- | --- | --- |
| Thuật toán và phiên bản | `Argon2id / thư viện X phiên bản Y` | Giúp tái hiện kết quả và đánh giá khi nâng cấp |
| Cấu hình | `m=65536 KiB, t=3, p=1` (minh họa) | Xác định chính xác ứng viên được thử |
| Máy thử | CPU, RAM, container limit, số worker | Cho biết kết quả đo áp dụng cho môi trường nào |
| Thời gian đo | Median và p95 của hash/verify | Kiểm tra độ trễ thường gặp và lúc tải cao |
| Tải đồng thời | Số tác vụ hashing chạy song song | Liên hệ một phép băm với áp lực tài nguyên tổng |
| Tài nguyên | Peak RSS, CPU, lỗi bộ nhớ và thời gian chờ | Phát hiện giới hạn vận hành và điểm dễ gây nghẽn |
| Quyết định chính sách | Tham số chấp nhận, ngày review tiếp theo | Hỗ trợ nâng cấp có kiểm soát và kiểm toán |

Không đưa mật khẩu thật, hash thật, token hoặc pepper vào báo cáo benchmark. Kết quả về độ trễ và tham số cấu hình có thể được theo dõi mà không cần giữ bí mật xác thực.

## 7. Work factor và khả năng chống từ chối dịch vụ

Hashing tốn tài nguyên tạo ra một đánh đổi: **càng đắt cho kẻ tấn công ngoại tuyến, càng đắt cho máy chủ khi xử lý nhiều request xác thực**. Một kẻ tấn công trực tuyến có thể gửi nhiều lần đăng nhập sai để khiến dịch vụ chạy hàng loạt phép băm, chiếm CPU/RAM và làm người dùng hợp lệ phải chờ.

Cần bảo vệ trên nhiều lớp:

- **Giới hạn lưu lượng:** áp dụng rate limiting theo nhiều tín hiệu phù hợp (tài khoản, nguồn truy cập, thiết bị, hành vi), không chỉ theo một địa chỉ IP. Tránh chính sách khiến kẻ tấn công khóa hàng loạt tài khoản nạn nhân một cách dễ dàng.
- **Giới hạn đồng thời và hàng đợi:** số phép băm chạy cùng lúc phải nằm trong ngân sách tài nguyên; đặt timeout, giới hạn backlog và cơ chế từ chối tải phù hợp.
- **Phân vùng tài nguyên:** tách luồng hashing hoặc giới hạn worker/process để bảo vệ các thành phần quan trọng khác; đánh giá giới hạn RAM ở container.
- **Chống liệt kê tài khoản:** phản hồi đăng nhập sai cần đủ chung; nếu dùng hash giả cho tài khoản không tồn tại để giảm chênh lệch thời gian, vẫn phải tính chi phí và bảo vệ khỏi bị lợi dụng gây tải cao.
- **Giám sát:** theo dõi tỷ lệ thất bại, độ trễ verify, hàng đợi, lỗi bộ nhớ và tải máy. Sự tăng bất thường có thể báo hiệu brute force, credential stuffing hoặc sự cố vận hành.
- **Hạn chế log nhạy cảm:** chỉ ghi mã sự kiện, kết quả tổng quát và thông số vận hành được phép, không ghi mật khẩu, chuỗi hash, salt kèm hash hay token phiên.

Không nên giải quyết bài toán tải bằng cách tự động **giảm work factor cho riêng những request đông hoặc đáng ngờ**. Hành vi ấy có thể tạo ra các bản ghi hash yếu, khác chính sách và khó dự đoán. Thay vào đó, kiểm soát admission, điều phối tài nguyên và kế hoạch tăng năng lực phù hợp.

## 8. Nâng cấp work factor mà không biết mật khẩu gốc

Chi phí phù hợp hôm nay có thể trở nên rẻ khi phần cứng phát triển. Một hash cũ cũng có thể dùng thuật toán không còn đáp ứng chính sách. Hệ thống nên lưu hash theo **định dạng tự mô tả** gồm thuật toán, phiên bản, tham số, salt và kết quả, giúp xác minh với cấu hình cũ và nhận diện nhu cầu nâng cấp.

Với Argon2id, chuỗi lưu trữ có dạng minh họa:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
```

Giá trị bên trong dấu góc là ví dụ mô tả định dạng, không phải hash có thể đem vào đăng nhập. Các tham số được lưu để verify biết chính xác cách kiểm tra. Sau khi người dùng đăng nhập thành công, hệ thống tạm có **mật khẩu vừa nhập đúng** và có thể tạo hash mới theo chính sách.

### 8.1. Ví dụ rehash an toàn khi đăng nhập

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError


# Chính sách mới: thông số chỉ mang tính minh họa.
current_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB
    parallelism=1,
)


def verify_and_prepare_upgrade(
    supplied_password: str, stored_hash: str
) -> tuple[bool, str | None]:
    try:
        current_hasher.verify(stored_hash, supplied_password)
    except (VerificationError, InvalidHashError):
        return False, None

    if current_hasher.check_needs_rehash(stored_hash):
        # Tạo salt mới theo chính sách hiện tại.
        return True, current_hasher.hash(supplied_password)
    return True, None
```

Tích hợp vào cơ sở dữ liệu:

1. Lấy hash đã lưu theo tài khoản đã tra cứu; xác minh bằng API của thư viện. **Không** hash lại mật khẩu với salt mới rồi so sánh hai chuỗi hash, vì hai salt khác nhau thường dẫn đến kết quả khác nhau.
2. Chỉ sau khi verify thành công mới gọi kiểm tra chính sách. Nếu `new_hash` khác `None`, ghi hash mới bằng **cập nhật có điều kiện**: chỉ thay khi cột hash trong DB vẫn bằng `stored_hash` đã đọc, tránh ghi đè lần đổi mật khẩu diễn ra đồng thời.
3. Chỉ phát hành phiên sau khi xác thực hợp lệ và các điều kiện bảo vệ đăng nhập được đáp ứng. Quyết định xử lý khi cập nhật hash thất bại phải theo chính sách dịch vụ; cần ghi mã lỗi kỹ thuật an toàn và có khả năng thử lại khi phù hợp.
4. Với tài khoản lâu không đăng nhập hoặc hash dùng thuật toán cũ không thể xác minh an toàn, sử dụng **quy trình đặt lại mật khẩu**. Không thể đơn thuần tăng tham số trên một chuỗi hash cũ mà không có mật khẩu gốc.

API `check_needs_rehash` trong ví dụ áp dụng cho các chuỗi Argon2 tương thích được thư viện hỗ trợ. **Không giả định một hasher Argon2id có thể xác minh trực tiếp bcrypt, scrypt hoặc PBKDF2**. Nếu di trú xuyên thuật toán, cần một lớp nhận dạng định dạng cho phép **đúng các thuật toán cũ đã được phê duyệt**, xác minh bằng thư viện tương ứng rồi tạo hash mới khi mật khẩu đúng.

### 8.2. Triển khai nâng cấp theo đợt

- **Bước chuẩn bị:** thống kê tỷ lệ các định dạng/chi phí cũ bằng cách đọc metadata, không xuất giá trị hash; xác định chính sách và sức chịu tải của hạ tầng.
- **Triển khai thư viện và logic verify mới:** bảo đảm các hash còn được cho phép có thể được xác minh; quan sát lỗi, độ trễ và việc phát sinh hash mới.
- **Bật rehash dần:** cân nhắc khả năng nhiều người dùng đăng nhập trong cùng thời điểm; mỗi lần đăng nhập có thể gồm một phép verify cũ **và** một phép hash mới, làm tăng chi phí trong giai đoạn chuyển đổi.
- **Theo dõi và giảm nợ kỹ thuật:** đo tỷ lệ tài khoản còn hash cũ, đặt mốc ngừng hỗ trợ thuật toán yếu, dùng reset cho tài khoản không chuyển đổi được.
- **Đánh giá phiên bản và chính sách:** khi tăng chi phí lần nữa, tiếp tục dùng cùng nguyên tắc xác minh hash cũ và cập nhật có điều kiện.

**Không được tăng work factor bằng cách ghi đè metadata** như từ `t=2` thành `t=3` mà giữ nguyên kết quả băm. Hash cũ được tạo với thông số cũ và sẽ không khớp phép xác minh mới. Không nên lấy hash cũ làm “mật khẩu” để chạy KDF mới rồi tuyên bố di trú hoàn chỉnh: làm như vậy vẫn giữ các rủi ro từ hash cũ đã bị lộ và có thể phá logic xác minh.

## 9. Những sai lầm khi tăng chi phí

| Sai lầm | Vì sao nguy hiểm? | Hướng khắc phục |
| --- | --- | --- |
| Chỉ thêm salt vào SHA-256 | Salt cản bảng tính sẵn nhưng SHA-256 vẫn quá nhanh | Dùng password hashing chuyên dụng có salt và tham số chi phí |
| Chọn tham số theo một bài viết cũ, không benchmark | Phần cứng, thư viện và lưu lượng thay đổi theo thời gian | Tham khảo chính sách hiện hành, đo trên hạ tầng thật và review định kỳ |
| Tăng Argon2id memory_cost mà bỏ qua concurrency | Nhiều phép băm đồng thời có thể hết RAM | Tính ngân sách RAM, giới hạn tác vụ và kiểm thử tải |
| Tăng parallelism rồi suy ra hash khó phá hơn | Có thể chỉ làm một phép băm hoàn thành sớm hơn trên nhiều lõi | Đo cả thời gian, CPU, băng thông và thông lượng hệ thống |
| Chỉ đo median với một người dùng | Không phát hiện tình huống p95/p99 cao, queue dài hoặc OOM | Đo nhiều mẫu và tải đồng thời, theo dõi peak RSS |
| Giảm work factor khi có nhiều lượt đăng nhập | Tạo hash yếu hoặc chính sách không nhất quán | Giới hạn lưu lượng và đồng thời ở tầng dịch vụ |
| Tăng tham số của hash cũ trong DB | Hash không còn khớp với metadata, gây lỗi xác minh | Rehash từ mật khẩu đúng sau đăng nhập, sinh salt mới |
| Dùng cùng một benchmark để so vòng lặp Argon2id/PBKDF2/bcrypt | Tham số khác ý nghĩa, phần cứng tối ưu khác nhau | Đo từng thuật toán trong đúng mô hình chi phí và tải |
| Ghi mật khẩu, hash hoặc pepper vào log khi benchmark | Lộ bí mật qua công cụ giám sát và tệp kết quả | Dùng dữ liệu giả, ghi chỉ số thời gian/tài nguyên an toàn |

## 10. Bài tập đánh giá thiết kế

### Tình huống A: tăng memory_cost mà không tính RAM

Một dịch vụ dùng Argon2id với `m = 64 MiB` cho mỗi phép băm. Nhóm phát triển muốn tăng lên `m = 256 MiB` và cho phép 32 lần xác minh chạy đồng thời trên một instance, chưa tính overhead ứng dụng.

**Câu hỏi:** bộ nhớ làm việc tối thiểu theo mô hình đơn giản tăng từ mức nào tới mức nào?

**Giải thích:** `64 MiB × 32 = 2048 MiB` (khoảng 2 GiB) tăng thành `256 MiB × 32 = 8192 MiB` (khoảng 8 GiB). Con số thực tế còn cao hơn do overhead và bộ nhớ các phần khác. Nếu instance không đáp ứng được ngân sách, cần điều chỉnh tham số, giới hạn đồng thời hoặc kiến trúc phục vụ trước khi triển khai.

### Tình huống B: thông lượng tăng nhưng chính sách lỗi thời

Ứng dụng tăng số máy chủ gấp bốn lần và vì vậy xử lý đăng nhập nhanh hơn. Có thể kết luận hash hiện tại đã chống dò đoán ngoại tuyến tốt gấp bốn không?

**Giải thích:** Không. Tăng số máy chủ giúp năng lực phục vụ request của dịch vụ; nó không làm một hash bị đánh cắp đắt hơn trên máy kẻ tấn công. Chi phí tấn công phụ thuộc thuật toán, tham số và phần cứng của kẻ tấn công.

### Tình huống C: di trú từ bcrypt sang Argon2id

Database chứa nhiều hash bcrypt với work factor thấp và dự án đã chọn Argon2id theo chính sách mới. Có thể chuyển hàng loạt các bản ghi cũ bằng cách sửa prefix thành `$argon2id$` hoặc băm chuỗi bcrypt đang lưu không?

**Giải thích:** Không. Thay nhãn không thay kết quả mật mã. Băm một hash cũ cũng không tương đương băm mật khẩu gốc theo Argon2id. Cần xác minh bcrypt bằng thư viện đúng thuật toán trong giai đoạn chuyển đổi, dùng mật khẩu vừa nhập hợp lệ để tạo hash Argon2id mới với salt mới, hoặc yêu cầu reset.

### Tình huống D: CPU tăng 100% sau khi tăng vòng lặp

Ứng dụng tăng PBKDF2 iterations và thấy CPU sử dụng gần 100%, hàng đợi xác thực tăng; kẻ tấn công lại gửi nhiều yêu cầu đăng nhập thất bại. Nên tự động giảm số vòng lặp cho request “khả nghi” hay làm gì?

**Giải thích:** Không nên tạo chính sách hashing yếu theo điều kiện tải. Cần rà soát tham số dựa trên ngân sách tài nguyên, giới hạn tốc độ, hạn chế số phép verify đồng thời, bảo vệ hàng đợi và đo lại khả năng phục vụ. Nếu cần đổi chính sách, thực hiện rõ ràng và nâng cấp hash an toàn, nhất quán.

### Checklist review work factor

- [ ] Thuật toán password hashing chuyên dụng được duy trì, có salt ngẫu nhiên riêng và định dạng lưu trữ chứa tham số.
- [ ] Work factor được chọn trên cơ sở hướng dẫn hiện hành và benchmark trên phần cứng gần production.
- [ ] Đã đo độ trễ hash/verify, p95/p99, thông lượng, CPU, RAM và mức đồng thời thực.
- [ ] Có ngân sách tài nguyên cho trường hợp peak và cơ chế giới hạn yêu cầu xác thực.
- [ ] Có kế hoạch rehash khi mật khẩu được xác minh thành công và reset cho tài khoản không thể di trú.
- [ ] Không ghi mật khẩu, hash, pepper hay token vào log, tracing, báo lỗi hoặc kết quả đo.
- [ ] Có lịch rà soát tham số khi thay phần cứng, cập nhật thư viện hoặc xuất hiện rủi ro mới.

**Tăng chi phí tính toán** là cách nâng giá thành của mỗi lần thử mật khẩu ngoại tuyến, đồng thời tạo áp lực tài nguyên thật cho hệ thống xác thực. Thiết kế đúng phải đo cả **khả năng chống đoán**, **độ trễ hợp lệ**, **mức tải đồng thời** và **khả năng nâng cấp hash**. Salt riêng giúp ngăn tái sử dụng phép tính giữa nhiều bản ghi; work factor làm mỗi lần thử đắt hơn; cả hai cần được kết hợp với mật khẩu khó đoán và bảo vệ luồng đăng nhập.
