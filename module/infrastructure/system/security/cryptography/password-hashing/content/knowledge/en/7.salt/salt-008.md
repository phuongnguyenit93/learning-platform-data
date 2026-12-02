# Kiểm tra salt bị trùng trong hệ thống lưu mật khẩu

## 1. Vì sao cần kiểm tra salt bị trùng?

Trong chương **Salt**, câu hỏi “Kiểm tra salt bị trùng” không chỉ là thao tác đếm các giá trị giống nhau trong cơ sở dữ liệu. Đây còn là cách kiểm tra xem hệ thống có thực sự **tạo salt ngẫu nhiên, độc lập cho từng lần tạo password hash** hay đang vô tình tái sử dụng salt do lỗi lập trình, lỗi di trú dữ liệu hoặc bộ sinh ngẫu nhiên.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, chúng ta cần lưu và xác minh mật khẩu an toàn trước nguy cơ **dò đoán ngoại tuyến**, hiểu sự khác nhau giữa password hashing và mã hóa thông thường, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, và vận hành quy trình tạo salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ đăng nhập. Kiểm tra salt trùng liên hệ trực tiếp với cả việc thiết kế hash lẫn kiểm toán dữ liệu đang được lưu.

**Mục tiêu của bài:**

- Xác định thế nào là hai bản ghi có cùng salt và phân biệt salt trùng với hash trùng.
- Tính và diễn giải xác suất salt ngẫu nhiên bị trùng theo **nghịch lý ngày sinh** (*birthday bound*).
- Kiểm tra salt ở kho credential theo cách hạn chế truy cập, không lộ mật khẩu hoặc bản ghi hash.
- Nhận biết các nguyên nhân kỹ thuật có thể làm salt bị tái sử dụng.
- Lựa chọn hành động khắc phục phù hợp với số lượng, nguyên nhân và mức độ rủi ro của các bản ghi bị ảnh hưởng.

**Nguyên tắc:** Salt thường là dữ liệu **không bí mật**, nhưng phải được tạo bằng **bộ sinh số ngẫu nhiên mật mã (CSPRNG)**, đủ dài và độc lập giữa các lần tạo hash. Salt không thay thế thuật toán password hashing có chi phí phù hợp.

## 2. Salt trùng là gì, và nguy hiểm ở đâu?

Một bản ghi password hash có thể được biểu diễn về mặt logic bằng:

```text
record = {
    algorithm,
    version,
    cost_parameters,
    salt,
    digest
}
```

**Salt trùng** xảy ra khi hai hoặc nhiều lần tạo hash sử dụng cùng một chuỗi byte salt. Điều này có thể xảy ra giữa hai tài khoản khác nhau, hoặc giữa các phiên bản hash khác nhau của cùng một tài khoản nếu ứng dụng sao chép lại salt khi đáng lẽ phải tạo hash mới.

Ví dụ minh họa:

| Bản ghi | Thuật toán | Salt (hex, rút gọn để minh họa) | Mật khẩu thực tế |
|---|---|---|---|
| Người dùng A | Argon2id | `a1b2c3…` | Không lưu, không biết |
| Người dùng B | Argon2id | `a1b2c3…` | Không lưu, không biết |
| Người dùng C | Argon2id | `e4f5a6…` | Không lưu, không biết |

A và B có thể dùng **mật khẩu hoàn toàn khác nhau**. Chỉ riêng việc salt giống nhau **không chứng minh** mật khẩu giống nhau hay tài khoản đã bị chiếm. Nếu thuật toán và tham số giống nhau, hai bản ghi có cùng salt **và cùng digest** cần được điều tra sâu hơn: có thể là cùng mật khẩu đầu vào, sao chép bản ghi credential hoặc lỗi trong luồng tạo/cập nhật hash.

Điểm thiệt hại của việc tái sử dụng salt là nó làm giảm tính độc lập của các phép thử ngoại tuyến:

- Nếu hai tài khoản dùng **cùng thuật toán, cùng tham số và cùng salt**, kẻ tấn công có thể dùng lại kết quả tính của một ứng viên cho cả hai bản ghi.
- Nếu hai tài khoản dùng **salt khác nhau**, kẻ tấn công thông thường phải tính riêng theo salt từng bản ghi.
- Nếu chỉ **một vài** salt 128-bit thật sự ngẫu nhiên bị trùng do xác suất cực nhỏ, đây chưa phải bằng chứng hệ thống bị xâm phạm hay một lỗ hổng có thể trực tiếp khai thác. Tuy nhiên, một cụm trùng bất thường là tín hiệu mạnh cần điều tra bộ sinh salt và đường di trú.

**Không kết luận rằng salt trùng làm “vỡ” Argon2id hoặc khiến mật khẩu tự lộ**. KDF vẫn có chi phí mỗi lần thử. Trùng salt chủ yếu phá vỡ lợi ích tách biệt giữa các tài khoản và có thể phản ánh lỗi sinh ngẫu nhiên nghiêm trọng hơn.

### Salt trùng khác hash trùng

| Quan sát | Có thể suy ra điều gì? | Không được suy ra điều gì? |
|---|---|---|
| Salt giống nhau, digest khác nhau | Hai bản ghi tái sử dụng cùng salt | Không thể kết luận hai người có cùng mật khẩu |
| Salt khác nhau, digest khác nhau | Tương thích với việc tạo salt riêng | Không chứng minh chất lượng CSPRNG hoặc độ mạnh mật khẩu |
| Toàn bộ chuỗi hash giống nhau | Có thể có bản ghi được sao chép hoặc cùng đầu vào/cấu hình; cần kiểm tra nguồn dữ liệu | Không được mặc định là một vụ chiếm tài khoản |
| Salt ngắn hoặc không có salt | Có thể là cấu hình cũ, lỗi dữ liệu hoặc định dạng không hỗ trợ | Không thể xem mọi trường vắng salt là cùng một “salt rỗng” hợp lệ |
| Có một cặp salt giống nhau | Cần đặt trong bối cảnh kích thước salt và số bản ghi | Không đủ để chứng minh có lỗi RNG nếu không biết số lượng mẫu và định dạng |

## 3. Xác suất va chạm của salt ngẫu nhiên

Nếu mỗi salt có **b bit ngẫu nhiên thực sự**, được lấy **độc lập và đồng đều** từ tập `2^b` giá trị, thì với `n` salt, xác suất có ít nhất một cặp trùng được xấp xỉ bởi:

```text
P(có trùng) ≈ 1 − exp(−n(n − 1) / (2 × 2^b))
```

Khi xác suất còn rất nhỏ, có thể dùng gần đúng đơn giản:

```text
P(có trùng) ≈ n(n − 1) / (2 × 2^b)
```

Đây là **birthday bound**. Xác suất tăng gần theo **bình phương số salt**, không chỉ theo tỷ lệ tuyến tính. Vì vậy, một salt quá ngắn có thể chấp nhận được trong một phép thử nhỏ nhưng trở thành vấn đề khi hệ thống tăng quy mô.

### Ví dụ định lượng

Các số liệu sau được tính từ **mô hình lý thuyết đồng đều, độc lập**; chúng không phải thống kê lấy từ người dùng hoặc đo tốc độ tấn công:

| Độ ngẫu nhiên thực sự của salt | Số lần tạo salt `n` | Xác suất có ít nhất một cặp trùng (xấp xỉ) |
|---|---:|---:|
| 32 bit | 100.000 | Khoảng **69%** |
| 64 bit | 1.000.000 | Khoảng **2,7 × 10⁻⁸** |
| 64 bit | 1.000.000.000 | Khoảng **2,7%** |
| 128 bit | 1.000.000 | Khoảng **1,5 × 10⁻²⁷** |
| 128 bit | 1.000.000.000 | Khoảng **1,5 × 10⁻²¹** |

Với **128 bit ngẫu nhiên thật sự**, trùng salt là cực kỳ khó xảy ra ngay cả ở quy mô rất lớn. Đây là lý do salt 16 byte (128 bit), khi phù hợp với thuật toán và thư viện, là lựa chọn phổ biến.

Tuy nhiên, **16 byte lưu trữ không đồng nghĩa với 128 bit entropy**. Nếu một ứng dụng tạo 16 byte bằng cách lặp lại một số 32-bit, ghép một timestamp đoán được, hoặc sao chép hằng số cố định, không gian giá trị có thể nhỏ hơn rất nhiều so với hình thức dữ liệu.

Xác suất trong bảng **không áp dụng** khi:

- Salt được tạo từ PRNG không phù hợp cho mật mã, có trạng thái/seed bị lặp.
- Salt được tạo từ `username`, `user_id`, thời điểm, số tăng dần hoặc cấu hình dùng chung.
- Ứng dụng vô tình dùng cùng salt cho nhiều tài khoản trong một batch.
- Dữ liệu bị sao chép hoặc bản ghi được import lại, làm trùng dữ liệu **không xuất phát từ phép rút ngẫu nhiên độc lập**.
- Một số bản ghi thực chất là nhiều phiên bản của cùng một credential được ghi trong lịch sử.

**Đánh giá quan trọng:** Với bộ sinh salt được cho là CSPRNG 128-bit, chỉ vài salt trùng trong hàng triệu bản ghi cần được xem là bất thường về mặt kỹ thuật và điều tra nguồn dữ liệu. Không lấy xác suất nhỏ làm cơ sở khẳng định một nguyên nhân cụ thể trước khi kiểm tra.

## 4. Salt cần duy nhất tuyệt đối hay ngẫu nhiên đủ mạnh?

Mục tiêu thiết kế là **salt ngẫu nhiên độc lập**, với xác suất va chạm thấp đến mức có thể bỏ qua trong mô hình đe dọa phù hợp. Không bắt buộc mọi hệ thống phải tra toàn bộ DB để bảo đảm không có bất kỳ salt trùng nào trước khi lưu hash.

**Tại sao không cần kiểm tra toàn DB ở mỗi lần đăng ký?**

1. CSPRNG và độ dài salt phù hợp đã làm xác suất trùng cực nhỏ.
2. Một truy vấn kiểm tra toàn bộ kho credential trước mỗi phép hash thêm độ trễ, tải DB và một đường tranh chấp mới.
3. Kiểm tra rồi ghi không mặc nhiên bảo đảm duy nhất nếu có nhiều request đồng thời; muốn bảo đảm tuyệt đối còn phải có cơ chế ràng buộc/giao dịch và retry.
4. Một ràng buộc UNIQUE không sửa được lỗi chất lượng entropy của salt: nếu bộ sinh cho ra giá trị ít khác nhau, nó chỉ làm phát sinh nhiều lần thử lại hoặc lỗi đăng ký.

**Thực hành khuyến nghị:** Dùng thư viện password hashing có uy tín để **tạo salt từ CSPRNG cho từng lần hash**. Theo dõi bất thường qua kiểm tra theo kỳ, kiểm tra sau di trú và các phép thử có kiểm soát trên dữ liệu tổng hợp. Việc thêm ràng buộc duy nhất chỉ nên là quyết định vận hành có chủ đích, không coi là lớp thay thế sinh ngẫu nhiên.

Ví dụ hai người cùng dùng mật khẩu `example-passphrase`, khi dùng Argon2id đúng cách với salt riêng, hai chuỗi hash lưu thường khác nhau. Nhưng **so sánh hai chuỗi hash khác nhau không đủ để chứng minh salt khác nhau**, vì cost hay định dạng cũng có thể khác. Kiểm toán cần trích **salt gốc** từ định dạng đã biết.

## 5. Salt nằm ở đâu trong Argon2id, bcrypt, scrypt và PBKDF2?

| Thuật toán | Cách salt thường được lưu | Lưu ý khi kiểm toán |
|---|---|---|
| **Argon2id** | Thường nằm trong chuỗi PHC cùng algorithm, version, memory/time/parallelism và digest | Dùng parser/adapter tương thích định dạng; salt được mã hóa, cần đối chiếu theo **byte gốc** |
| **bcrypt** | Salt 128-bit được biểu diễn trong chuỗi hash bcrypt bằng bảng chữ cái mã hóa riêng | Không giải mã phần salt bcrypt bằng Base64 thông thường; phải dùng logic của thư viện tương thích |
| **scrypt** | Tùy API/framework: có thể lưu salt ở cột riêng hoặc gói cùng tham số `N, r, p` | Xác nhận đúng schema đang dùng trước khi đếm; không giả định một định dạng chuẩn duy nhất |
| **PBKDF2** | Thường lưu salt cùng PRF/HMAC, số vòng và digest ở schema/định dạng ứng dụng | Cần biết bản ghi có thực sự lưu salt hay chỉ có thông tin không đầy đủ của hệ thống cũ |

Với tất cả các thuật toán, nên để **thư viện** sinh salt mới thay vì tự tạo format chứa chuỗi “salt” theo suy đoán. Tránh dùng SHA-256/MD5 trực tiếp để lưu mật khẩu dù có thêm salt; những hàm này vẫn quá nhanh cho bài toán chống dò đoán ngoại tuyến.

Ví dụ chuỗi Argon2id theo dạng **minh họa cú pháp**:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<digest-encoded>
```

Phần `<salt-encoded>` biểu diễn salt; `m=65536` là ví dụ bộ nhớ theo KiB (64 MiB), `t=3` là time cost, `p=1` là độ song song. Đây **không phải** cấu hình khuyến nghị cho mọi hệ thống và các chuỗi `<...>` không phải hash có thể dùng để xác minh.

**Không kiểm tra trùng bằng toàn bộ chuỗi PHC/bcrypt.** Hai bản ghi dùng cùng salt nhưng mật khẩu khác nhau sẽ có digest khác nhau. Việc kiểm toán phải trích đúng phần salt theo định dạng đã được xác minh.

## 6. Quy trình kiểm tra salt trùng trong kho credential

Trước khi mở công cụ hoặc chạy một truy vấn, xác định **phạm vi dữ liệu** và **quyền truy cập**. Các bản ghi credential chứa hash thường có phân quyền nghiêm ngặt. Công tác kiểm toán nên chạy trong môi trường được cấp phép, truy xuất tối thiểu và chỉ xuất ra số liệu tổng hợp cần thiết.

```mermaid
flowchart TD
    A["Xác định phạm vi và định dạng hash"]
    B["Trích algorithm, version và salt đã giải mã"]
    C["Loại riêng trường thiếu/lỗi định dạng"]
    D["Nhóm theo thuật toán và chuỗi byte salt"]
    E{"Có salt lặp?"}
    F["Ghi số liệu tổng hợp và theo dõi theo kỳ"]
    G["Phân loại theo batch, thời gian và nguồn phát sinh"]
    H["Điều tra RNG / import / copy / rehash"]
    I["Sửa nguyên nhân và nâng cấp bản ghi bị ảnh hưởng"]

    A --> B --> C --> D --> E
    E -- "Không" --> F
    E -- "Có" --> G --> H --> I
```

### Bước 1: Thu thập đúng metadata

Tối thiểu cần biết: ID nội bộ bản ghi, thuật toán/phiên bản, salt ở dạng byte gốc, thời điểm tạo hoặc nâng cấp hash (nếu có), đường phát sinh credential (đăng ký, reset, di trú), phiên bản ứng dụng và batch import. Không cần lấy mật khẩu, token khôi phục, mã OTP hoặc chuỗi hash nguyên vẹn ra báo cáo.

Nếu một tài khoản có nhiều hash lịch sử, hãy **quy định rõ đơn vị kiểm tra**: chỉ hash đang hoạt động, hoặc mọi lần tạo hash. Với lịch sử, salt lặp trong cùng một credential không có ý nghĩa giống salt lặp giữa hai tài khoản đang hoạt động.

### Bước 2: Chuẩn hóa trước khi so

- Phải giải mã chính xác phần salt theo format (PHC, bcrypt hoặc schema riêng) bằng parser/adapter đã được kiểm thử; ưu tiên thư viện có API hỗ trợ.
- So **byte gốc**, không so chuỗi biểu diễn có thể khác nhau về padding, alphabet hoặc chữ hoa/chữ thường.
- Phân biệt salt rỗng/thiếu (lỗi dữ liệu) với salt hợp lệ có các byte giá trị `0x00`; không tự biến NULL thành một chuỗi trống để đếm.
- Nhóm theo thuật toán và ngữ cảnh format trước khi kết luận; nếu salt cùng chuỗi byte xuất hiện giữa hai thuật toán khác nhau, cần xem cách sinh và biểu diễn nhưng không mặc định điều đó làm phép thử KDF được tái sử dụng.
- Kiểm tra **độ dài tính theo byte**, số salt ngắn bất thường và tỷ lệ lặp theo từng phiên bản ứng dụng, không chỉ tổng tỷ lệ toàn hệ thống.

### Bước 3: Tính số nhóm trùng và số bản ghi ảnh hưởng

Các số liệu chính:

- **Số nhóm salt trùng:** số giá trị salt xuất hiện ít nhất hai lần trong một phạm vi kiểm tra.
- **Số bản ghi bị ảnh hưởng:** tổng số bản ghi thuộc các nhóm trùng.
- **Số cặp trùng:** nếu một salt xuất hiện `k` lần thì có `k(k−1)/2` cặp; tổng trên tất cả nhóm.
- **Tỷ lệ bản ghi có salt trùng:** số bản ghi trong nhóm trùng chia tổng bản ghi hợp lệ, nêu rõ phạm vi.
- **Phân bố theo thời điểm/batch và thuật toán:** giúp phân biệt lỗi phát sinh tập trung với sự kiện hiếm ngẫu nhiên.

Không xuất salt, digest hoặc danh sách tài khoản nguyên vẹn tới dashboard chung. Nếu cần điều tra đến từng bản ghi, dùng quy trình truy cập riêng có kiểm soát và lưu dấu audit.

### Bước 4: Đối chiếu với xác suất lý thuyết và diễn biến hệ thống

Một kết quả “không có salt trùng” cho một tập mẫu nhỏ **không chứng minh** nguồn ngẫu nhiên đủ mạnh. Ngược lại, cùng salt được sử dụng hàng loạt trong một batch thường chỉ ra lỗi rõ ràng. So kết quả với `n`, số bit ngẫu nhiên thực sự của generator và lịch sử thay đổi triển khai trước khi phân loại mức độ nghiêm trọng.

## 7. Thực hành SQL: báo cáo tổng hợp salt trùng

Giả sử hệ thống đã có **bảng tạm kiểm toán được tạo an toàn** từ kho credential với schema logic:

```sql
-- Bảng giả định phục vụ kiểm toán; không phải yêu cầu tạo trong DB production.
-- salt_bytes phải là byte gốc đã giải mã đúng format.
-- salt_bytes NULL biểu thị thiếu/lỗi parse, không phải salt hợp lệ.
credential_salt_audit (
    credential_id,
    algorithm,
    salt_bytes,
    created_at,
    source_batch
)
```

Một truy vấn theo cú pháp PostgreSQL minh họa cách chỉ xuất **số nhóm trùng và số bản ghi ảnh hưởng**, không xuất salt hay credential ID:

```sql
WITH per_salt AS (
    SELECT
        algorithm,
        salt_bytes,
        COUNT(*) AS occurrences
    FROM credential_salt_audit
    WHERE salt_bytes IS NOT NULL
    GROUP BY algorithm, salt_bytes
),
duplicates AS (
    SELECT algorithm, occurrences
    FROM per_salt
    WHERE occurrences > 1
)
SELECT
    algorithm,
    COUNT(*) AS duplicate_salt_groups,
    SUM(occurrences) AS affected_records,
    SUM(occurrences * (occurrences - 1) / 2) AS duplicate_pairs
FROM duplicates
GROUP BY algorithm
ORDER BY algorithm;
```

**Cách đọc:** nếu một nhóm có salt xuất hiện ba lần, nó đóng góp **một nhóm**, **ba bản ghi bị ảnh hưởng**, và **ba cặp trùng**. Truy vấn không dùng `password_hash` trong kết quả đầu ra, không chuyển salt ra log và không suy ra rằng các tài khoản bị ảnh hưởng có cùng mật khẩu.

Để phát hiện bản ghi thiếu salt hoặc có độ dài sai, dùng truy vấn riêng phù hợp với **chính sách của từng thuật toán/định dạng**. Ví dụ thống kê độ dài:

```sql
SELECT
    algorithm,
    OCTET_LENGTH(salt_bytes) AS salt_length_bytes,
    COUNT(*) AS records
FROM credential_salt_audit
WHERE salt_bytes IS NOT NULL
GROUP BY algorithm, OCTET_LENGTH(salt_bytes)
ORDER BY algorithm, salt_length_bytes;
```

Nếu không có trường `salt_bytes` riêng, không nên tìm salt bằng cách cắt chuỗi hash ở vị trí tùy tiện rồi chạy SQL. Hãy dùng parser đáng tin cậy ở một bước kiểm toán riêng trước khi tổng hợp. Kiểm tra cũng phải cân nhắc kích thước dữ liệu, tải DB và bản sao có quyền đọc thay vì làm gián đoạn luồng đăng nhập.

## 8. Ví dụ Python: kiểm tra dữ liệu tổng hợp đã trích salt

Đoạn mã chỉ nhận các **byte salt đã được parser hợp lệ trích ra**; nó không nhận mật khẩu và không xử lý chuỗi hash gốc. Các ID không được đưa vào kết quả. Dữ liệu ví dụ là tổng hợp tự tạo, trong đó có một cặp trùng có chủ ý.

```python
from collections import Counter

# Mỗi dòng gồm (algorithm, raw_salt_bytes).
# Trong ứng dụng thật, raw_salt_bytes đến từ parser hợp lệ,
# không tách trực tiếp từ chuỗi hash bằng thao tác tùy ý.
rows = [
    ("argon2id", bytes.fromhex("00112233445566778899aabbccddeeff")),
    ("argon2id", bytes.fromhex("aabbccddeeff00112233445566778899")),
    ("argon2id", bytes.fromhex("00112233445566778899aabbccddeeff")),  # trùng có chủ ý
    ("bcrypt",   bytes.fromhex("fedcba98765432100123456789abcdef")),
]

def summarize_duplicate_salts(records: list[tuple[str, bytes]]) -> dict:
    # Chỉ thống kê các bản ghi có salt hợp lệ đã được trích xuất.
    counts = Counter(records)
    groups = Counter()
    affected = Counter()
    pairs = Counter()

    for (algorithm, _salt), occurrences in counts.items():
        if occurrences > 1:
            groups[algorithm] += 1
            affected[algorithm] += occurrences
            pairs[algorithm] += occurrences * (occurrences - 1) // 2

    return {
        algorithm: {
            "duplicate_groups": groups[algorithm],
            "affected_records": affected[algorithm],
            "duplicate_pairs": pairs[algorithm],
        }
        for algorithm in sorted(groups)
    }

summary = summarize_duplicate_salts(rows)
assert summary == {
    "argon2id": {
        "duplicate_groups": 1,
        "affected_records": 2,
        "duplicate_pairs": 1,
    }
}
```

**Không dùng chương trình này làm parser hash production.** Nó giả định dữ liệu đầu vào đã có salt bytes đúng. Với Argon2id, bcrypt, scrypt hoặc PBKDF2, hãy dùng mã trích metadata có nhận biết định dạng, giới hạn kích thước đầu vào và kiểm soát lỗi. Không phát tán file kiểm toán chứa dữ liệu nguồn trong môi trường không được cấp quyền.

### Kiểm thử tính độc lập của hash mới

Với thư viện password hashing có uy tín, có thể tạo **hai hash của cùng một mật khẩu thử nghiệm**:

```python
from argon2 import PasswordHasher

hasher = PasswordHasher()
sample = "mat-khau-gia-lap-chi-dung-cho-kiem-thu"

first = hasher.hash(sample)
second = hasher.hash(sample)

assert first != second
assert hasher.verify(first, sample)
assert hasher.verify(second, sample)
```

Kết quả `first != second` là một **kiểm tra đơn giản** rằng hai lần tạo hash không trả cùng chuỗi trong ví dụ. Nó **không chứng minh** chất lượng bộ sinh ngẫu nhiên, và cũng không đủ để khẳng định salt luôn khác nếu thư viện hoặc tham số có lỗi. Muốn kiểm tra salt, cần trích salt từ hai kết quả bằng parser đáng tin và đối chiếu riêng. Trong kiểm thử tích hợp, hãy xác nhận mỗi lần gọi `hash` sinh salt mới bằng cơ chế của thư viện, và không truyền salt cố định vào hệ thống.

## 9. Nguyên nhân phổ biến khiến salt bị trùng

| Nhóm nguyên nhân | Dấu hiệu có thể gặp | Hướng xử lý |
|---|---|---|
| **Salt cố định hoặc lấy từ cấu hình** | Nhiều người dùng có cùng một salt, thường trùng toàn bộ theo phiên bản triển khai | Loại bỏ hằng số và sinh salt mới từ CSPRNG cho từng lần hash |
| **Dùng ID, email hoặc timestamp làm salt** | Salt có cấu trúc, lặp khi dữ liệu/đồng hồ trùng, không có đủ entropy | Thay bằng salt ngẫu nhiên; không coi giá trị “khác nhau theo user” là tương đương ngẫu nhiên |
| **PRNG không dành cho mật mã hoặc seed bị lặp** | Các chuỗi salt lặp theo lần khởi động, instance, worker hoặc batch | Dùng CSPRNG từ hệ điều hành/thư viện bảo trì; không tự seed bằng thời gian |
| **Tạo một salt cho cả batch** | Mọi bản ghi được import cùng đợt có salt giống nhau | Đặt thao tác tạo salt ở cấp **mỗi bản ghi/mỗi lần hash**, không ở cấp batch |
| **Sao chép toàn bộ credential** | Chuỗi hash, salt và metadata giống hệt, đôi khi giữa tài khoản khác nhau | Kiểm tra luồng clone tài khoản, backup/restore và lỗi mapping |
| **Di trú tái sử dụng salt cũ** | Salt xuất hiện lặp trong cùng tài khoản hoặc giữa bản ghi cũ/mới | Khi có mật khẩu hợp lệ, tạo hash mới bằng thư viện để có salt mới |
| **Tự viết parser sai** | Báo cáo cho thấy hàng triệu “salt rỗng” hoặc salt có cùng prefix | Sửa cách trích, không vội xử lý dữ liệu vì kết quả kiểm toán có thể sai |
| **Dùng biểu diễn không chuẩn hóa** | Salt bytes giống nhau nhưng mã hóa text khác nhau hoặc ngược lại | So theo byte gốc sau khi giải mã đúng định dạng |

Một trường hợp cần chú ý là **clone trạng thái bộ sinh ngẫu nhiên** khi triển khai nhiều process/container. Không nên tự xây PRNG có trạng thái sao chép giữa các instance. CSPRNG hiện đại của hệ điều hành và thư viện uy tín xử lý vấn đề seed/nguồn entropy tốt hơn các cách tự cài đặt; vẫn cần đánh giá môi trường đặc biệt hoặc các bản thư viện cũ.

## 10. Phân loại mức độ nghiêm trọng sau kiểm toán

Không nên biến mọi phát hiện “salt trùng” thành yêu cầu đặt lại mật khẩu hàng loạt ngay lập tức. Mức độ xử lý phụ thuộc bằng chứng về nguồn trùng và các lớp bảo vệ còn lại:

| Kết quả | Nhận định sơ bộ | Hành động |
|---|---|---|
| Không tìm thấy trùng; salt đủ dài và sinh bằng thư viện đáng tin | Phù hợp với kỳ vọng, **chưa chứng minh tuyệt đối** RNG an toàn | Lưu số liệu tổng hợp, kiểm tra định kỳ và sau thay đổi hệ thống |
| Một cặp trùng ở quy mô rất lớn với salt 128-bit | Rất bất thường nếu thực sự độc lập; có thể là lỗi trích/di trú | Xác minh parser, bản ghi, nguồn tạo và lịch sử thay đổi |
| Hàng trăm bản ghi cùng salt trong một batch | Gợi ý tái sử dụng salt do lỗi ứng dụng hoặc import | Cô lập nguyên nhân, chặn ghi mới sai, khoanh vùng và lên kế hoạch nâng cấp |
| Nhiều salt ngắn, salt thiếu hoặc có mẫu dự đoán | Có thể là thiết kế kém hoặc định dạng legacy | Ưu tiên khắc phục thuật toán/định dạng và xử lý credential theo nguy cơ |
| Toàn bộ chuỗi hash trùng giữa nhiều tài khoản | Nghi sao chép credential hoặc nhiều người có cùng đầu vào/cấu hình | Điều tra quản lý dữ liệu, tách quyền, đánh giá ảnh hưởng tài khoản |
| Đồng thời dùng KDF yếu hoặc fast hash | Đối thủ có thể thử ngoại tuyến với chi phí thấp | Đẩy nhanh di trú KDF, bảo vệ đăng nhập và đánh giá ứng phó dữ liệu đã lộ |

**Đặc biệt:** rủi ro còn phụ thuộc mật khẩu thực tế có dễ đoán hay không và chi phí KDF. Hai tài khoản trùng salt nhưng được bảo vệ bằng Argon2id cấu hình phù hợp khác đáng kể với cả triệu tài khoản dùng cùng salt và SHA-256 thuần. Salt trùng **không** tự làm password hashing biến thành mã hóa có thể giải mã.

## 11. Khắc phục an toàn khi phát hiện salt trùng

### 11.1. Sửa nguyên nhân cho những lần hash mới

Trước tiên, sửa đường sinh salt:

1. Dùng API tạo hash của **thư viện Argon2id/bcrypt/scrypt/PBKDF2 được bảo trì**, để thư viện quản lý salt nếu có thể.
2. Nếu cần tự truyền salt (một số API scrypt/PBKDF2), lấy byte trực tiếp từ CSPRNG như `secrets.token_bytes(...)` trong Python hoặc API tương đương của môi trường, với độ dài theo thiết kế thuật toán.
3. Tạo **một salt mới cho mỗi lần tạo hash**, bao gồm đăng ký, đổi mật khẩu, đặt lại mật khẩu và nâng cấp hash.
4. Không dùng seed có thể dự đoán, hằng số cấu hình hoặc salt tạo một lần khi khởi tạo server/batch.
5. Ghi đúng version, thuật toán và cost của hash để các bản ghi cũ tiếp tục được xác minh trong giai đoạn chuyển tiếp.

### 11.2. Xử lý các bản ghi hiện có

**Không thể đổi salt trong một hash đã lưu mà vẫn giữ nguyên digest.** Digest phụ thuộc vào salt; thay salt mà không tính lại từ mật khẩu thật khiến xác minh không còn đúng.

Khi người dùng đăng nhập hợp lệ, hệ thống có thể:

```text
1. Đọc bản ghi hash hiện có.
2. Verify mật khẩu vừa nhập theo thuật toán, salt, cost đang lưu.
3. Nếu xác minh thành công và chính sách yêu cầu nâng cấp:
   - Tạo hash mới từ chính mật khẩu vừa nhập.
   - Thư viện sinh salt ngẫu nhiên mới.
   - Cập nhật bản ghi có điều kiện (chỉ nếu hash cũ chưa thay đổi).
4. Hoàn tất kiểm tra MFA/rủi ro trước khi cấp phiên đầy đủ.
```

Nâng cấp có điều kiện giúp tránh ghi đè mật khẩu mới nếu người dùng đổi mật khẩu gần như đồng thời ở một phiên khác. Với tài khoản không đăng nhập hoặc hash quá yếu, có thể sử dụng **luồng đặt lại mật khẩu an toàn**, yêu cầu xác minh danh tính phù hợp.

**Không làm:** “bọc” lại `hash_cũ` trong một hash mới với salt mới và coi đó là đã cải thiện mật khẩu gốc. Điều này không làm bản sao hash cũ đã lộ biến mất, không phục hồi được mật khẩu đầu vào và có thể làm phức tạp việc xác minh.

Nếu phát hiện dấu hiệu cơ sở dữ liệu đã bị truy cập trái phép, xử lý theo quy trình sự cố: đánh giá bản sao lộ lọt, yêu cầu đổi mật khẩu khi cần, xem xét thu hồi phiên/token và khuyến khích MFA/passkey. **KDF mạnh không chặn người biết chính xác mật khẩu đã lộ đăng nhập trực tuyến**.

### 11.3. Không gây lỗi xác thực khi triển khai sửa

- Kiểm thử trên hash cũ và mới; tránh thay đổi định dạng/hash parser gây lỗi đăng nhập.
- Theo dõi tỷ lệ rehash thành công, hash lỗi, lỗi ghi DB và độ trễ đăng nhập.
- Tính toán ngân sách RAM/CPU khi nâng tham số Argon2id/scrypt; giới hạn số phép verify đồng thời.
- Không đưa salt/raw hash ra log để “dễ debug”; chỉ lưu số nhóm trùng, tần suất và metadata được kiểm soát.
- Có phương án rollback phần triển khai lỗi nhưng không quay lại bộ sinh salt kém an toàn.

## 12. Salt, pepper và mật khẩu yếu là ba vấn đề khác nhau

| Thành phần | Mục tiêu | Hệ quả khi quản lý sai |
|---|---|---|
| **Salt** | Tách các kết quả hash và hạn chế việc tái sử dụng tính toán giữa tài khoản | Salt trùng hoặc dự đoán được có thể làm giảm hiệu quả tách biệt giữa các bản ghi |
| **Pepper** | Bí mật bổ sung giữ ngoài kho hash để tăng rào cản nếu chỉ DB bị lộ | Pepper mất/lộ có thể gây mất khả năng xác minh hoặc mất lớp bảo vệ bổ sung; xoay khó |
| **Password KDF** | Tăng chi phí mỗi phép thử ngoại tuyến | Cost thấp hoặc dùng hash nhanh khiến việc dò đoán rẻ |
| **Mật khẩu của người dùng** | Bí mật đầu vào đủ khó đoán và riêng cho từng dịch vụ | Mật khẩu phổ biến/tái sử dụng có thể bị đoán hoặc dùng qua credential stuffing |
| **MFA/passkey và kiểm soát đăng nhập** | Giảm nguy cơ ATO ngay cả khi mật khẩu bị đoán hoặc lộ | Thiếu lớp xác thực bổ sung làm hậu quả password compromise nghiêm trọng hơn |

**Salt không cần bí mật**: việc thấy salt trong chuỗi Argon2id hay bcrypt là bình thường. **Pepper**, nếu dùng, cần lưu riêng trong hệ quản lý bí mật và có kế hoạch xoay/khôi phục. Thêm pepper không hợp thức hóa việc dùng salt yếu hoặc dùng SHA-256 thuần cho mật khẩu.

Một hệ thống dùng 128-bit salt ngẫu nhiên khác nhau nhưng chỉ lưu `SHA256(salt || password)` vẫn yếu trước dò đoán ngoại tuyến. Ngược lại, dùng Argon2id tốt nhưng lặp salt giữa hàng nghìn tài khoản làm giảm khả năng cô lập các phép thử. Cần bảo đảm **cả hai** thuộc tính: *password KDF phù hợp và salt độc lập*.

## 13. Tình huống thực hành

Một nền tảng có **2 triệu** tài khoản dùng Argon2id với salt 16 byte. Báo cáo kiểm toán cho thấy **1.200 tài khoản** có chung một salt và đều được tạo trong ba phút sau khi triển khai bản cập nhật nhập dữ liệu. Các tài khoản còn lại không có nhóm trùng đáng kể.

**Nhận định:** Nếu 16 byte thực sự đến từ CSPRNG 128-bit độc lập, việc 1.200 bản ghi cùng một salt gần như không phù hợp với giả thuyết trùng ngẫu nhiên. Mẫu tập trung theo thời gian gợi ý ứng dụng sinh một salt cho cả batch hoặc sao chép chuỗi hash trong luồng import. Tuy nhiên, cũng phải loại trừ **lỗi parser, export và đối chiếu trùng các bản sao** trước khi kết luận.

**Hướng xử lý:**

1. Xác nhận kết quả từ dạng byte salt gốc và xác định số tài khoản, số credential hiện hành và phiên bản triển khai có liên quan.
2. Kiểm tra đường sinh salt trong batch import, sửa để mỗi lần hash có salt mới từ thư viện.
3. Đánh giá có chỉ trùng salt hay **trùng cả digest/chuỗi hash**; nếu có nhiều hash giống hệt, điều tra lỗi mapping và sao chép tài khoản.
4. Ưu tiên rehash từ mật khẩu được nhập khi đăng nhập hợp lệ; nếu cần xử lý gấp hoặc có dữ liệu bị lộ, kích hoạt quy trình đặt lại mật khẩu an toàn với nhóm bị ảnh hưởng.
5. Đặt cảnh báo sau triển khai cho tỷ lệ trùng salt và tỷ lệ bản ghi thiếu/sai định dạng, nhưng không thu thập mật khẩu rõ.
6. Đo tải đăng nhập nếu đồng thời nâng tham số Argon2id, áp dụng kiểm soát đồng thời để tránh quá tải.

**Không nên làm:** thay salt trực tiếp trong 1.200 chuỗi hash hoặc sửa các digest bằng cách băm lại digest cũ. Điều đó có thể khiến đăng nhập hỏng và không khắc phục bản chất sự cố.

### Câu hỏi tự kiểm tra

1. Vì sao `salt = username` thường là một thiết kế kém ngay cả khi mỗi username khác nhau?
2. Có thể kết luận A và B cùng mật khẩu chỉ vì salt giống nhau không? Nếu cả digest cũng giống thì cần điều tra thêm điều gì?
3. Tại sao các nhóm salt trùng tăng nhanh khi không gian salt quá nhỏ?
4. Tại sao 16 byte giá trị lấy từ một PRNG seed bằng thời gian không bảo đảm 128 bit entropy?
5. Vì sao cần đối chiếu **byte salt** thay vì so chuỗi hash đầy đủ hoặc chuỗi mã hóa chưa chuẩn hóa?
6. Khi tìm thấy salt trùng, hệ thống có thể thay ngay salt đã lưu mà không biết mật khẩu người dùng không?
7. Nếu hệ thống dùng PBKDF2 với salt độc lập nhưng số vòng lặp quá ít, kiểm tra salt trùng có đủ để đánh giá an toàn mật khẩu không?
8. Nếu phát hiện hash trùng sau một đợt import, hai khả năng khác nhau nào cần phân biệt?

## 14. Checklist kiểm toán và phòng ngừa

- [ ] Mỗi bản ghi password hash mới có salt được tạo bằng CSPRNG hoặc chức năng tương đương của thư viện.
- [ ] Kích thước salt phù hợp thuật toán và mức rủi ro; không dùng salt cố định, suy ra từ user ID hoặc thời gian.
- [ ] Giai đoạn kiểm toán biết chính xác định dạng Argon2id/bcrypt/scrypt/PBKDF2 đang lưu và giải mã salt thành byte gốc.
- [ ] Phân biệt hash hiện hành, lịch sử cùng tài khoản, bản sao nhập dữ liệu và hash thiếu/sai định dạng.
- [ ] Thống kê số nhóm, bản ghi ảnh hưởng và số cặp trùng theo thuật toán, batch hoặc khoảng thời gian.
- [ ] Kiểm tra lỗi RNG, seed, salt dùng chung cho batch và đường đăng ký/đổi mật khẩu/di trú.
- [ ] Không đưa credential, salt nguyên văn hoặc hash ra log/report không được cấp quyền.
- [ ] Nếu cần khắc phục bản ghi cũ, có kế hoạch rehash từ mật khẩu vừa xác minh hoặc reset mật khẩu an toàn.
- [ ] Password hashing dùng KDF chuyên dụng với chi phí đã benchmark; có bảo vệ luồng đăng nhập trực tuyến và giới hạn tài nguyên verify.
- [ ] Có kiểm tra lại sau khi sửa lỗi và theo dõi sự xuất hiện của các nhóm trùng mới.

**Ghi nhớ:** “Không trùng salt” là một **tín hiệu** cho thấy cơ chế tạo salt có thể đang vận hành đúng, chứ không phải chứng minh hệ thống đã an toàn toàn diện. Mục tiêu cốt lõi là **salt ngẫu nhiên độc lập với không gian đủ lớn**, cộng với **password KDF điều chỉnh chi phí** và một vòng đời xác thực an toàn. Khi phát hiện salt trùng, cần xác minh phương pháp đo, tìm nguyên nhân, sửa bộ sinh salt và khắc phục bản ghi bằng cách hash lại từ **mật khẩu hợp lệ**, tuyệt đối không chỉnh salt/digest tùy tiện.
