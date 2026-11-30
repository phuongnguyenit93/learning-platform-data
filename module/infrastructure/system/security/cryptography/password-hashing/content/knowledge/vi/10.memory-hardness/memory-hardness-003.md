# Time cost trong memory-hard password hashing

> **Chương:** Memory hardness
>
> **Học phần:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; hiểu Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Bài này tập trung vào **time cost** và cách chọn giá trị đó trong thiết kế password hashing.

## 1. Time cost là gì?

**Time cost** là tham số điều chỉnh lượng công việc thuật toán phải thực hiện khi tạo hoặc xác minh một password hash. Trong **Argon2id**, tham số **t** chỉ số lượt xử lý (*passes*) trên vùng bộ nhớ của thuật toán. Giá trị t tăng thường làm một phép hash tốn thời gian xử lý hơn, khiến kẻ tấn công phải trả thêm chi phí cho **mỗi mật khẩu thử đoán**.

Không nên hiểu t là số giây, số mili giây, thời hạn đăng nhập hay số lần máy chủ được phép thử mật khẩu. Chẳng hạn **t = 3** nghĩa là thuật toán thực hiện ba lượt xử lý theo thiết kế của Argon2id; thời gian thực tế phụ thuộc vào cấu hình bộ nhớ, số lane, CPU, băng thông RAM, thư viện và tải máy chủ.

Ví dụ chuỗi lưu trữ theo định dạng PHC của Argon2id:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
~~~

Đây chỉ là **mẫu cấu trúc**, không phải hash hợp lệ để đem xác minh. Các thành phần cần nhận diện:

| Phần | Ý nghĩa |
| --- | --- |
| **argon2id** | Biến thể Argon2 kết hợp các đặc điểm của Argon2i và Argon2d; thường được ưu tiên cho password hashing. |
| **m = 65536** | Memory cost, tính bằng KiB: 65.536 KiB tương đương 64 MiB cho **một phép hash**. |
| **t = 3** | Time cost: ba lượt xử lý vùng nhớ. |
| **p = 1** | Mức song song (*lanes/parallelism*) được cấu hình. |
| **salt** | Giá trị ngẫu nhiên riêng cho mỗi lần tạo hash, dùng lại khi verify. |
| **hash** | Kết quả password hashing; không phải mật khẩu mã hóa có thể giải mã ngược. |

Một bản ghi hash lưu **cả m, t và p** vì thư viện cần thông số đã dùng tại thời điểm tạo hash để kiểm tra mật khẩu cũ. Việc tăng t trong cấu hình hiện tại không khiến hash cũ tự động thay đổi.

## 2. Tại sao time cost quan trọng trước dò đoán ngoại tuyến?

Hãy xét tình huống kẻ tấn công có bản sao bảng người dùng gồm salt và hash mật khẩu. Vì không phải đi qua API đăng nhập, chúng có thể thử đoán mật khẩu **ngoại tuyến** trên GPU, máy chủ lớn hoặc phần cứng chuyên dụng. Rate limiting của website không trực tiếp chặn các phép thử như vậy.

Password hashing chuyên dụng tăng chi phí cho mỗi phép thử:

1. **Salt riêng** làm giảm lợi ích của việc tính trước một bảng hash và dùng chung kết quả giữa nhiều người dùng.
2. **Memory cost** buộc phép thử phải tiêu thụ một lượng RAM đáng kể. Mở rộng nhiều phép thử song song đòi hỏi thêm tài nguyên bộ nhớ/băng thông.
3. **Time cost** yêu cầu thuật toán thực hiện thêm công việc trên vùng nhớ đó, khiến chi phí tính toán và thời gian giữ tài nguyên tăng.
4. **Thuật toán được thiết kế và đánh giá công khai** như Argon2id mang lại tính chất an toàn đã được phân tích; không thay bằng các vòng lặp SHA-256 tự chế.

Nếu kẻ tấn công thử N ứng viên, chi phí tổng có thể tăng khi chi phí của mỗi phép hash tăng. Tuy nhiên, **tăng t không bảo đảm số giây tấn công tăng đúng theo một tỷ lệ cố định**: phần cứng, mức song song, chiến lược tối ưu và các đánh đổi giữa thời gian và bộ nhớ (*time–memory tradeoff*) đều ảnh hưởng kết quả thực tế.

Nguy cơ không biến mất với mật khẩu yếu. Một mật khẩu phổ biến có thể bị đoán sau rất ít lần thử dù hash được tạo bằng Argon2id có t lớn. Time cost phải đi cùng chính sách mật khẩu đủ mạnh, phát hiện mật khẩu đã lộ và các lớp bảo vệ xác thực khác.

## 3. Phân biệt time cost, memory cost và parallelism

Ba tham số trong Argon2id phối hợp với nhau, không thể đánh giá riêng lẻ:

| Tham số | Điều chỉnh cái gì? | Tác động đáng chú ý |
| --- | --- | --- |
| **m — memory cost** | Tổng dung lượng bộ nhớ thuật toán dùng cho một hash. | Tăng chi phí RAM và làm khó việc chạy rất nhiều phép đoán song song với ít bộ nhớ. |
| **t — time cost** | Số lượt xử lý trên vùng nhớ. | Tăng lượng công việc và thời gian giữ tài nguyên cho một lần hash/verify. |
| **p — parallelism** | Số lane xử lý trong Argon2. | Ảnh hưởng cách phân chia công việc và khả năng tận dụng các lõi; lợi ích thực tế phụ thuộc thư viện và phần cứng. |

**Lưu ý về m và p:** Trong giao diện Argon2 thường gặp, **m biểu thị tổng memory cost của một phép hash**, không phải m cho từng lane. Chọn p = 4 không đồng nghĩa một hash tự động dùng 4 × m bộ nhớ; trái lại, **40 phép hash đồng thời** có thể cần xấp xỉ 40 × m vùng nhớ hashing.

Ví dụ định tính với cùng m = 64 MiB, p = 1:

| Cấu hình | Bộ nhớ danh nghĩa mỗi phép hash | Công việc theo t | Nhận xét |
| --- | ---: | --- | --- |
| t = 1 | 64 MiB | Ít lượt xử lý hơn | Không mặc định đủ an toàn; cần xem khuyến nghị thuật toán/cấu hình. |
| t = 2 | 64 MiB | Nhiều hơn t = 1 | Thường mất thời gian hơn khi phần cứng không đổi. |
| t = 3 | 64 MiB | Nhiều hơn t = 2 | Chi phí CPU/băng thông và thời gian giữ RAM có thể tăng. |
| t = 4 | 64 MiB | Nhiều hơn t = 3 | Cần kiểm tra độ trễ và khả năng chịu tải của dịch vụ. |

Bảng không khẳng định thời gian chạy tăng chính xác 2×, 3× hoặc 4×; đó phải là **số đo thực tế**. Đồng thời, tăng t **không thay thế** việc chọn m đủ lớn: cấu hình rất ít RAM có thể để lại lợi thế song song đáng kể cho phần cứng tấn công dù tăng nhiều lượt xử lý.

~~~mermaid
flowchart LR
    A["Password + salt riêng"] --> B["Argon2id"]
    M["m: lượng bộ nhớ"] --> B
    T["t: số lượt xử lý"] --> B
    P["p: số lane"] --> B
    B --> C["Hash lưu kèm m, t, p và salt"]
    C --> D["Verify sử dụng thông số của hash đã lưu"]
~~~

## 4. “Time cost” có nghĩa khác nhau giữa các thuật toán

Trong phạm vi học phần, Argon2id, scrypt, bcrypt và PBKDF2 đều có cách cấu hình độ khó tính toán. Nhưng **không thể so sánh trực tiếp các con số tham số** của chúng.

| Thuật toán | Tham số chính liên quan thời gian | Quan hệ với bộ nhớ | Điểm cần hiểu |
| --- | --- | --- | --- |
| **Argon2id** | **t**: số lượt xử lý trên vùng nhớ. | Có **m** riêng; thuật toán có đặc tính memory-hard. | Chọn cặp m/t cùng p; đo độ trễ và RAM đồng thời. |
| **scrypt** | **N** (*CPU/memory cost*), **r**, **p** cùng quyết định chi phí. | N và r ảnh hưởng đáng kể lượng RAM; p ảnh hưởng lượng công việc/khả năng song song. | Tăng N thường tác động cả bộ nhớ và thời gian; không quy N thành “số lượt t” của Argon2id. |
| **bcrypt** | **cost** theo thang lũy thừa: tăng một đơn vị thường gần gấp đôi công việc của thuật toán. | Không memory-hard theo nghĩa Argon2id/scrypt. | cost = 12 không tương đương Argon2id t = 12; nhiều triển khai giới hạn 72 byte đầu vào. |
| **PBKDF2-HMAC** | **iteration count**: số vòng lặp PRF. | Chủ yếu dựa vào CPU, không memory-hard như Argon2id/scrypt. | Cần số vòng lặp theo hướng dẫn hiện hành; không dùng số vòng để so trực tiếp với t của Argon2id. |

Ví dụ, PBKDF2 với hàng trăm nghìn vòng lặp **không nhất thiết** chống GPU tốt hơn Argon2id t = 3, vì thuật toán và mức tiêu thụ bộ nhớ khác nhau. Tương tự, bcrypt cost = 12 không có nghĩa 12 giây hay 12 lần lặp theo cấu trúc Argon2id.

Nếu phải dùng thuật toán khác do yêu cầu tương thích hoặc tuân thủ, hãy chọn tham số từ **khuyến nghị riêng của thuật toán và thư viện**, rồi đánh giá rủi ro và tải trên môi trường thực tế.

## 5. Chọn time cost thế nào cho hệ thống mới?

Không tồn tại một giá trị t tối ưu cho tất cả dịch vụ. Thiết kế cần đồng thời đạt **độ khó dò đoán ngoại tuyến** và **khả năng xác minh đăng nhập hợp lệ** trong tải thực tế.

Quy trình đề xuất:

1. **Chọn thuật toán chuẩn và phiên bản thư viện được duy trì.** Argon2id là lựa chọn phổ biến cho hệ thống mới nếu môi trường cho phép. Lấy một bộ cấu hình (m, t, p) khởi điểm từ tài liệu chính thức và hướng dẫn an toàn hiện hành.
2. **Đặt memory cost trước hoặc cùng lúc với time cost.** Khả năng chống mở rộng phép đoán trên GPU/ASIC phụ thuộc đáng kể vào bộ nhớ; không tối ưu riêng t trong một cấu hình m quá thấp.
3. **Đo riêng tạo hash và verify.** Kiểm tra đăng ký, đăng nhập đúng/sai, đổi mật khẩu, đặt lại mật khẩu, tăng tham số và xác minh hash cũ.
4. **Đo trên hạ tầng sản xuất hoặc môi trường tương đương.** Số liệu laptop cá nhân không đủ để suy ra độ trễ trên container, máy ảo, CPU chia sẻ hoặc hệ thống có giới hạn RAM.
5. **Tải đồng thời quan trọng không kém độ trễ một yêu cầu.** Chạy thử với nhiều yêu cầu song song, quan sát CPU, RSS/bộ nhớ, băng thông RAM, độ trễ p95/p99 và số lỗi.
6. **Ghi nhận chính sách có thể nâng cấp.** Cấu hình hiện tại là một mốc được đo đạc, không phải giá trị bất biến; chuẩn bị cơ chế rehash hash cũ khi người dùng đăng nhập thành công.

Một cấu hình **minh họa** là m = 65.536 KiB (64 MiB), t = 3, p = 1. Đây không phải cam kết đạt một độ trễ cụ thể hay mức bảo mật tối thiểu cho mọi môi trường. Cần đối chiếu OWASP, RFC 9106 và yêu cầu công nghệ đang dùng trước khi chọn thực tế.

### Đo hash và verify bằng Python

Ví dụ sau dùng **argon2-cffi** (cài qua pip) và chỉ đo trên mật khẩu **giả lập**. Nó không chạy trong quá trình viết tài liệu; người học có thể chạy trên môi trường thử nghiệm được phép để tự thu thập số đo.

~~~bash
pip install argon2-cffi
~~~

~~~python
from statistics import median
from time import perf_counter

from argon2 import PasswordHasher, Type

TEST_PASSWORD = "day-la-mat-khau-minh-hoa-du-dai-2026"

def benchmark(memory_kib: int, time_cost: int, repetitions: int = 6):
    hasher = PasswordHasher(
        time_cost=time_cost,
        memory_cost=memory_kib,
        parallelism=1,
        salt_len=16,
        hash_len=32,
        type=Type.ID,
    )

    hash_times_ms = []
    verify_times_ms = []

    for _ in range(repetitions):
        start = perf_counter()
        encoded_hash = hasher.hash(TEST_PASSWORD)
        hash_times_ms.append((perf_counter() - start) * 1000)

        start = perf_counter()
        assert hasher.verify(encoded_hash, TEST_PASSWORD)
        verify_times_ms.append((perf_counter() - start) * 1000)

    # Chỉ in metadata và số đo; không in mật khẩu hoặc hash.
    print(
        f"m={memory_kib} KiB, t={time_cost}, p=1 | "
        f"hash median={median(hash_times_ms):.1f} ms | "
        f"verify median={median(verify_times_ms):.1f} ms"
    )

for m in (19456, 65536):
    for t in (2, 3):
        benchmark(memory_kib=m, time_cost=t)
~~~

Đoạn mã thay đổi **cả m lẫn t để người học nhìn thấy tác động riêng và tác động kết hợp**. Các số đo in ra sẽ thay đổi theo máy, tải nền và phiên bản thư viện; không có một kết quả mẫu cố định. Sáu lần đo và median chỉ giúp khảo sát ban đầu, **không đủ** để kết luận p95/p99 hoặc khả năng phục vụ tải lớn.

Khi đánh giá production, cần thêm khởi động thử, nhiều lượt lặp, phân phối độ trễ, chạy song song, trạng thái CPU bị giới hạn, áp lực bộ nhớ, độ trễ do secret manager nếu có pepper và ảnh hưởng của việc cấp phát bộ nhớ lặp lại. Không dùng mật khẩu thật trong benchmark hoặc log.

## 6. Time cost, RAM đồng thời và nguy cơ từ chối dịch vụ

Một phép hash chậm hơn giúp tăng chi phí dò đoán, nhưng server đăng nhập cũng phải thực hiện nó. Nếu endpoint cho phép vô hạn yêu cầu song song, đối thủ có thể gửi nhiều lần thử mật khẩu để làm cạn CPU/RAM — một hình thức **từ chối dịch vụ do xác minh mật khẩu tốn tài nguyên**.

Giả sử mỗi hash Argon2id dùng m = 64 MiB:

~~~text
10 phép hash đồng thời × 64 MiB = khoảng 640 MiB
20 phép hash đồng thời × 64 MiB = khoảng 1.280 MiB = 1,25 GiB
40 phép hash đồng thời × 64 MiB = khoảng 2.560 MiB = 2,5 GiB
~~~

Đây là **bộ nhớ danh nghĩa dành cho vùng hashing**, chưa tính runtime, thread, request buffer, cache hoặc các dịch vụ khác. Tăng t từ 2 lên 3 không nhất thiết tăng **RAM mỗi phép hash**, nhưng có thể làm nó giữ RAM lâu hơn; nếu lưu lượng đến không giảm, nhiều yêu cầu có thể chồng lên nhau hơn hoặc tạo hàng đợi dài hơn.

Các lớp phòng vệ phải đi cùng quyết định tăng t:

- **Rate limiting đa chiều** theo IP, tài khoản và tín hiệu rủi ro; tránh dùng một cơ chế khóa tài khoản cứng để kẻ xấu lợi dụng chặn người dùng thật.
- **Giới hạn số tác vụ hash đồng thời** theo ngân sách RAM và CPU; xếp hàng có giới hạn hoặc từ chối có kiểm soát khi quá tải.
- **Giới hạn kích thước đầu vào và request** trước khi chạy phép hash tốn tài nguyên; bảo toàn đúng nội dung mật khẩu hợp lệ, không âm thầm cắt chuỗi.
- **Phân biệt lỗi xác thực với lỗi tài nguyên** trong telemetry nội bộ; phản hồi ra ngoài không làm lộ tài khoản có tồn tại hay không.
- **Bảo vệ toàn bộ luồng đăng nhập** bằng HTTPS/TLS, MFA khi phù hợp, kiểm tra mật khẩu đã lộ và quản lý phiên/cookie an toàn.

Đừng giải quyết quá tải bằng cách thay Argon2id bằng một lần SHA-256 hay bằng cách **giảm t âm thầm cho các hash mới** dưới áp lực tấn công. Cần chính sách vận hành rõ ràng, giới hạn tải, năng lực xử lý phù hợp và giám sát.

## 7. Thay đổi time cost và nâng cấp hash cũ

Khi phần cứng và mức đe dọa thay đổi, hệ thống có thể cần tăng t hoặc m. Cơ sở dữ liệu khi đó vẫn có các hash được tạo theo chính sách cũ. Vì mật khẩu gốc **không được lưu**, server không thể tạo hash mới từ hash cũ bằng cách sửa chuỗi tham số hay tính hash của hash cũ.

Cách nâng cấp phổ biến là **rehash sau đăng nhập thành công**:

1. Lấy chuỗi hash đang lưu, chứa thuật toán, m, t, p và salt gốc.
2. Dùng **verify** với mật khẩu người dùng vừa nhập; thư viện phải xác minh theo **thông số được lưu trong hash cũ**, không ép dùng t mới cho bước verify.
3. Nếu xác minh thành công, kiểm tra hash có cần nâng cấp theo chính sách hiện tại không.
4. Nếu cần, tạo hash **từ chính mật khẩu vừa nhập**, dùng salt mới và m, t, p hiện hành.
5. Cập nhật có điều kiện theo hash cũ để không ghi đè một thao tác đổi/reset mật khẩu diễn ra đồng thời.
6. Tiếp tục MFA, kiểm tra trạng thái tài khoản và thiết lập phiên đăng nhập an toàn.

Ví dụ sử dụng API của **argon2-cffi**:

~~~python
from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

current_policy = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=1,
    type=Type.ID,
)

def verify_and_maybe_rehash(
    candidate_password: str,
    stored_hash: str,
) -> tuple[bool, str | None]:
    try:
        current_policy.verify(stored_hash, candidate_password)
    except VerifyMismatchError:
        return False, None
    except (InvalidHashError, VerificationError) as exc:
        # Báo sự cố/hash lỗi ở kênh nội bộ, không log bí mật.
        raise RuntimeError("Cannot verify stored password hash") from exc

    if current_policy.check_needs_rehash(stored_hash):
        # Hash mới dùng tham số mới và salt mới.
        return True, current_policy.hash(candidate_password)

    return True, None
~~~

Khi cập nhật CSDL, dùng điều kiện tương đương:

~~~sql
UPDATE users
SET password_hash = :new_hash
WHERE id = :user_id
  AND password_hash = :previous_hash;
~~~

Nếu không có bản ghi nào được cập nhật, có thể đã xảy ra thay đổi đồng thời. Tải lại trạng thái xác thực và xử lý theo chính sách; **không** cấp phiên dựa vào một mật khẩu cũ vừa bị reset ở luồng khác. Trong hệ thống đang chuyển từ bcrypt/PBKDF2 sang Argon2id, cần bộ xác minh tương thích với định dạng cũ cho giai đoạn chuyển tiếp, rồi hash lại mật khẩu đã xác minh bằng Argon2id.

**Cẩn trọng:** Thuật toán và tham số trong hash là dữ liệu cần được phân tích có giới hạn. Không cho phép dữ liệu hash không đáng tin cậy buộc server cấp phát bộ nhớ hoặc chạy vòng lặp ngoài mức vận hành cho phép. Chỉ chấp nhận những định dạng, phiên bản và giới hạn tài nguyên được hỗ trợ.

## 8. Những hiểu lầm phổ biến về time cost

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “t = 3 tức là phải mất 3 giây để hash.” | t là số lượt xử lý; thời gian phụ thuộc máy và m/p. |
| “Chỉ cần tăng t lên rất cao, m thấp cũng an toàn.” | Memory hardness phụ thuộc mạnh vào m; cần đánh giá **cặp m và t**. |
| “m phải nhân thêm p để biết RAM của một hash.” | Trong giao diện Argon2 phổ biến, m là tổng bộ nhớ của phép hash; tải đồng thời mới khiến RAM cộng dồn theo số phép hash. |
| “Tăng t lúc server khởi động sẽ khiến hash cũ mạnh hơn ngay.” | Hash cũ vẫn giữ tham số cũ cho đến khi xác minh bằng mật khẩu hợp lệ và rehash. |
| “Tăng t làm giảm tỷ lệ người dùng chọn mật khẩu yếu.” | Tham số hash không thay chính sách mật khẩu; cần kiểm tra mật khẩu phổ biến/đã lộ và hỗ trợ passphrase dài. |
| “bcrypt cost = 12 và Argon2id t = 12 có độ mạnh tương đương.” | Thang chi phí và tính chất bộ nhớ hoàn toàn khác, không so bằng số thô. |
| “Mất nhiều thời gian hơn thì luôn tốt hơn.” | Quá tốn tài nguyên có thể gây độ trễ xấu, timeout và DoS; cần benchmark và hạn mức tải. |
| “Rate limiting đủ để bảo vệ hash đã bị đánh cắp.” | Rate limiting bảo vệ endpoint **trực tuyến**; nó không chặn việc thử hash **ngoại tuyến** từ bản sao DB. |
| “Rehash bằng cách hash lại chuỗi hash cũ.” | Phải hash lại **mật khẩu gốc vừa được xác minh**, với salt và tham số mới. |

## 9. Tình huống vận hành: nên tăng t từ 2 lên 3 không?

Một dịch vụ dùng Argon2id m = 64 MiB, t = 2, p = 1, sắp tăng t = 3. Trong giờ cao điểm có thể xuất hiện khoảng 40 lượt verify đồng thời.

**Không thể kết luận chỉ bằng so sánh 2 và 3.** Hai cấu hình cùng tiêu thụ xấp xỉ 64 MiB cho một tác vụ, nhưng 40 tác vụ cần khoảng 2,5 GiB vùng RAM hashing nếu chạy đồng thời. t = 3 có thể làm từng tác vụ kéo dài hơn, giảm thông lượng, tăng số yêu cầu xếp hàng hoặc gây thiếu bộ nhớ nếu hệ thống không chặn concurrency.

Cách quyết định:

1. Đối chiếu mức cấu hình hiện tại với tài liệu khuyến nghị cho Argon2id, xác định có cần tăng **m** cùng hoặc trước **t** không.
2. Đo hash/verify trên môi trường mục tiêu với cả hai cấu hình; đánh giá p50, p95/p99, CPU, RSS, số request chạy song song và độ dài hàng đợi.
3. Kiểm thử tải cùng rate limiting, giới hạn tác vụ hash và cơ chế thoát khi quá tải; không chỉ test một request đơn lẻ.
4. Nếu cấu hình mới đạt yêu cầu bảo mật và khả năng đáp ứng, triển khai chính sách mới cho mật khẩu tạo mới, còn hash cũ nâng cấp sau đăng nhập đúng.
5. Theo dõi tỷ lệ rehash, lỗi verify, timeout, bộ nhớ và thời gian phản hồi; có kế hoạch xử lý tài khoản lâu không đăng nhập.

### Checklist trước khi đưa vào production

- Đã chọn **Argon2id hoặc thuật toán chuyên dụng phù hợp**, có salt riêng cho từng hash.
- **t, m, p** được chọn cùng nhau theo khuyến nghị và benchmark, không suy từ tên biến hay con số cố định.
- Độ trễ và bộ nhớ được đo **ở tải đồng thời** trên hạ tầng thực tế.
- Endpoint đăng nhập có giới hạn tốc độ, giới hạn hash concurrency và giới hạn kích thước input.
- Hash lưu đầy đủ thuật toán, salt và tham số để verify các bản ghi cũ.
- Quy trình rehash chỉ diễn ra sau verify thành công, cập nhật có điều kiện và không ghi mật khẩu vào log.
- Có giám sát hiệu năng, cảnh báo khi vượt ngân sách CPU/RAM và lịch rà soát tham số khi môi trường thay đổi.

**Ghi nhớ:** Time cost làm tăng lượng công việc cần để thử một mật khẩu, còn **memory cost** là nền tảng của đặc tính memory-hard. Thiết kế an toàn cần phối hợp t với m, p, salt, độ mạnh mật khẩu và kiểm soát tải đăng nhập; không có giá trị t chung phù hợp cho mọi hệ thống.

**Tài liệu tham khảo:** [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [argon2-cffi API](https://argon2-cffi.readthedocs.io/en/stable/api.html) và [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Đối chiếu tài liệu và phiên bản thư viện khi lựa chọn tham số cho môi trường sản xuất.
