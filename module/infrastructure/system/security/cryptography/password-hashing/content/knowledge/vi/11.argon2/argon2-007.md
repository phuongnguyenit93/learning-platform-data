# Argon2 trong thư viện

**Argon2** là họ thuật toán dẫn xuất khóa dựa trên mật khẩu (*password-based key derivation function*, password KDF) được thiết kế để khiến việc thử đoán mật khẩu tốn thời gian và, đặc biệt với cấu hình phù hợp, tốn **bộ nhớ làm việc**. Trong hệ thống xác thực, biến thể **Argon2id** thường được chọn để lưu và xác minh mật khẩu vì kết hợp các đặc tính của Argon2i và Argon2d trong một thiết kế cân bằng.

Trong module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`, bài **“Argon2 trong thư viện”** thuộc chương **Argon2** tập trung vào **cách dùng thư viện thực tế** thay vì tự cài đặt thuật toán mật mã: tạo hash với salt ngẫu nhiên, lưu đúng định dạng, xác minh bằng API, điều chỉnh chi phí trên hạ tầng thật, nâng cấp hash và bảo vệ luồng đăng nhập. Kết quả mong đợi là người học biết lựa chọn API cấp cao an toàn, phân biệt password hashing với mã hóa có thể giải mã, và nhận diện các lỗi tích hợp làm mất lợi ích của Argon2id.

## 1. Vì sao nên dùng thư viện Argon2 có sẵn?

Password hashing không đơn thuần là gọi một hàm băm tổng quát. Mỗi bản ghi xác thực cần thuật toán phù hợp, salt riêng, tham số chi phí, định dạng lưu và quy trình xác minh nhất quán. Các thư viện được duy trì tốt giải quyết đồng thời nhiều yêu cầu này:

- Sinh **salt ngẫu nhiên** mới bằng nguồn ngẫu nhiên an toàn khi tạo hash.
- Chọn thuật toán/phiên bản và biểu diễn tham số chi phí chính xác.
- Đưa kết quả vào định dạng lưu trữ gồm đủ dữ liệu để xác minh trong tương lai.
- Cung cấp thao tác `verify` thay vì yêu cầu ứng dụng tự ghép byte rồi so sánh chuỗi.
- Hỗ trợ phát hiện hash không còn phù hợp chính sách hiện hành để **rehash**.
- Giảm nguy cơ sai khác giữa môi trường phát triển, đăng ký, đăng nhập và đổi mật khẩu.

**Không tự triển khai Argon2 bằng các phép băm SHA-256, vòng lặp hoặc mã hóa tùy ý.** Một công thức như `SHA256(password + salt)` vẫn là hàm băm nhanh; nó không có đặc tính memory-hard của Argon2id. Mã hóa đối xứng cũng không thích hợp làm mặc định cho cơ sở dữ liệu mật khẩu: máy chủ chỉ cần **xác minh**, không cần **giải mã để khôi phục mật khẩu người dùng**.

### 1.1. Ba biến thể Argon2

| Biến thể | Đặc điểm khái quát | Lưu ý khi lưu mật khẩu |
| --- | --- | --- |
| **Argon2d** | Truy cập bộ nhớ phụ thuộc dữ liệu, tập trung vào một số mục tiêu chống tối ưu thời gian–bộ nhớ | Không nên tự động chọn cho hệ thống có nguy cơ kênh kề; cần hiểu rõ threat model |
| **Argon2i** | Mẫu truy cập bộ nhớ không phụ thuộc mật khẩu theo cách thiết kế nhằm giảm một số rủi ro kênh kề | Có đặc tính và đánh đổi khác Argon2d; không cần chọn theo tên mà bỏ qua tham số |
| **Argon2id** | Phương án lai, kết hợp hai kiểu truy cập để cân bằng các mục tiêu | Lựa chọn thường phù hợp cho **password hashing** khi dùng thư viện đáng tin cậy và cấu hình đúng |

Không có biến thể nào có thể khôi phục mật khẩu từ hash. Chỉ mật khẩu vừa được người dùng nhập mới được đưa vào phép xác minh. Không được suy luận rằng nhãn “Argon2id” đủ bảo đảm an toàn nếu tham số rất thấp hoặc mật khẩu quá dễ đoán.

## 2. API cấp cao và API cấp thấp

Nhiều thư viện có hai tầng giao diện:

| Giao diện | Thường cung cấp | Khi nào nên dùng? |
| --- | --- | --- |
| **Cấp cao** (*password hasher*) | `hash(password)`, `verify(encoded_hash, password)`, kiểm tra nhu cầu rehash, tạo salt và chuỗi lưu tự động | **Ưu tiên** cho đăng ký, đăng nhập và thay mật khẩu trong ứng dụng |
| **Cấp thấp** (*raw hash / KDF*) | Dẫn xuất các byte đầu ra từ password, salt, tham số, độ dài đầu ra | Chỉ khi có giao thức xác định rõ cách quản lý salt, tham số, encoding, xác minh và vòng đời khóa; cần review bổ sung |

API cấp thấp không mặc nhiên kém an toàn; nó chỉ giao nhiều trách nhiệm hơn cho người gọi. Một lỗi phổ biến là dùng `hash_raw`, chỉ lưu phần digest, rồi không thể xác minh hoặc nâng cấp vì đã mất salt và tham số. Một lỗi khác là lấy đầu ra Argon2 làm khóa mã hóa nhưng bỏ qua cơ chế mã hóa có xác thực, nonce và quản lý khóa của ứng dụng.

Đối với **password storage**, hãy để API cấp cao quản lý salt và định dạng lưu trữ trừ khi có lý do kỹ thuật rõ ràng, được kiểm chứng.

## 3. Hiểu chuỗi hash Argon2id được lưu

Một thư viện có thể trả về chuỗi theo định dạng **PHC string** tương tự:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
```

Đây là **minh họa cấu trúc**, không phải giá trị hash thật. Các trường có vai trò:

- `argon2id`: định danh thuật toán/biến thể.
- `v=19`: phiên bản thuật toán được mã hóa theo định dạng Argon2 thường gặp.
- `m=65536`: bộ nhớ làm việc được biểu diễn theo **KiB** trong định dạng Argon2, tức 64 MiB.
- `t=3`: số lượt xử lý bộ nhớ (*time cost*).
- `p=1`: tham số mức song song (*parallelism*).
- `salt-encoded`: salt được sinh khi tạo hash; thông thường có thể lưu **công khai**.
- `hash-encoded`: kết quả password hashing, dùng khi xác minh.

Các số trên **chỉ phục vụ giải thích**, không phải chính sách bắt buộc cho mọi hệ thống. Khi tạo hash bằng API cấp cao, lưu **toàn bộ chuỗi do thư viện trả về** thay vì chỉ phần cuối sau dấu `$`. Nhờ vậy lúc đăng nhập thư viện có thể xác minh với đúng salt và tham số của bản ghi, kể cả khi chính sách mặc định đã được nâng cấp.

**Salt không phải pepper.** Salt cần khác nhau giữa các lần tạo hash và có thể nằm cạnh hash; pepper, nếu dùng, là bí mật ngoài cơ sở dữ liệu theo một thiết kế bổ sung đã được đánh giá. Salt không làm mật khẩu người dùng có thêm entropy; nó cản việc dùng lại bảng tính sẵn và khiến cùng mật khẩu thường tạo hash khác nhau.

## 4. Thực hành Python với `argon2-cffi`

Thư viện `argon2-cffi` cung cấp lớp `PasswordHasher` thuận tiện cho ứng dụng xác thực. Có thể cài trong môi trường Python phù hợp bằng lệnh sau (ví dụ hướng dẫn; **không** chạy trên production khi chưa có quy trình quản lý phụ thuộc):

```bash
python -m pip install argon2-cffi
```

### 4.1. Cấu hình chính sách và tạo hash

```python
from argon2 import PasswordHasher
from argon2.low_level import Type


# Mọi tham số dưới đây đều là ví dụ cần benchmark trước khi triển khai.
password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB: 65536 KiB = 64 MiB cho một phép băm
    parallelism=1,
    hash_len=32,        # byte đầu ra của hash
    salt_len=16,        # 16 byte salt ngẫu nhiên
    type=Type.ID,       # Argon2id
)


def make_password_hash(password: str) -> str:
    # Salt mới được thư viện tự sinh cho từng lần gọi.
    # Lưu nguyên chuỗi kết quả vào trường password_hash của DB.
    return password_hasher.hash(password)


# Ví dụ bằng mật khẩu giả, không dùng để tạo tài khoản thật:
sample = "only-for-documentation-not-a-real-password"
first_hash = make_password_hash(sample)
second_hash = make_password_hash(sample)

assert first_hash != second_hash  # salt khác nhau giữa hai lần tạo hash
assert first_hash.startswith("$argon2id$")
```

Đừng viết `salt = "company-default"` hoặc sử dụng email/tên người dùng làm salt. Với API cấp cao trên, **không cần tự sinh salt**; việc sinh sai hoặc tái sử dụng salt ở tầng ứng dụng có thể làm mất khả năng cô lập các bản ghi.

Không in `first_hash` hay `second_hash` vào log trong sản phẩm thật. Dù hash và salt không phải mật khẩu bản rõ, chúng vẫn là **tài sản nhạy cảm**: nếu bị sao chép, đối thủ có thể đoán mật khẩu ngoại tuyến. Khóa truy cập database, bảo vệ backup và kiểm soát log vẫn cần thiết.

### 4.2. Xác minh: dùng `verify`, không so sánh hai hash mới

```python
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        return bool(password_hasher.verify(stored_hash, password))
    except VerifyMismatchError:
        # Password không khớp hash hợp lệ.
        return False
    except (InvalidHashError, VerificationError):
        # Hash bị lỗi/không được thư viện hỗ trợ hoặc lỗi xác minh khác.
        # Ứng dụng thật nên báo về giám sát bằng MÃ LỖI, không log đầu vào.
        return False


assert verify_password(sample, first_hash)
assert not verify_password("different-sample", first_hash)
```

Trong ví dụ trên, `stored_hash` chính là **chuỗi đã lưu từ lần đăng ký**. `verify` tự đọc salt và các tham số của chuỗi đó. Nếu dùng `hash(password)` lần nữa rồi so sánh với hash cũ bằng `==`, kết quả gần như luôn khác vì lần băm mới có **salt mới**.

Phân biệt **mật khẩu sai** với **hash hỏng hoặc lỗi xác minh** trong giám sát nội bộ để phát hiện sự cố dữ liệu, nhưng không cung cấp phản hồi chi tiết cho người đăng nhập. Với hash hỏng, không nên tự động thay bằng hash mới từ mật khẩu bất kỳ: phải đi qua quy trình xác thực hoặc khôi phục đã định nghĩa.

### 4.3. Phát hiện và nâng cấp hash cũ sau đăng nhập thành công

Khi đổi tham số Argon2id, hash đã lưu giữ tham số cũ và vẫn cần được xác minh đúng theo chúng. `check_needs_rehash` cho biết chuỗi hash có khớp chính sách `PasswordHasher` hiện tại không.

```python
def verify_and_prepare_rehash(
    password: str, stored_hash: str
) -> tuple[bool, str | None]:
    try:
        password_hasher.verify(stored_hash, password)
    except (VerifyMismatchError, InvalidHashError, VerificationError):
        return False, None

    if password_hasher.check_needs_rehash(stored_hash):
        # Chỉ khi password đã xác minh đúng mới được sinh hash thay thế.
        # Lời gọi hash() này sinh salt mới và dùng tham số chính sách mới.
        new_hash = password_hasher.hash(password)
        return True, new_hash
    return True, None
```

Để tích hợp vào database và tránh ghi đè một lần đổi mật khẩu xảy ra đồng thời, hãy cập nhật có điều kiện. Ví dụ pseudocode (không phụ thuộc ORM):

```text
account = repository.find_by_login(login)
if account không tồn tại:
    xử lý thất bại bằng phản hồi chung và biện pháp giảm lộ tài khoản
else:
    ok, new_hash = verify_and_prepare_rehash(input_password,
                                               account.password_hash)
    if not ok:
        từ chối đăng nhập bằng phản hồi chung
    else:
        if new_hash is not None:
            repository.update_hash_if_unchanged(
                account.id,
                expected_old_hash=account.password_hash,
                replacement_hash=new_hash
            )
        hoàn tất kiểm soát MFA/rủi ro và cấp phiên theo chính sách
```

`update_hash_if_unchanged` tương ứng với kiểu cập nhật **compare-and-swap**: chỉ thay cột hash khi giá trị hiện tại vẫn bằng bản ghi đã xác minh. Nếu người dùng đổi mật khẩu ở luồng khác trước đó, lần rehash chậm không được ghi đè mật khẩu mới.

Trong production, cần quy định rõ điều gì xảy ra khi cập nhật hash thất bại, khi database trả lỗi, khi MFA chưa hoàn tất và khi tài khoản bị khóa. Một phép `verify` đúng không nhất thiết đồng nghĩa cấp phiên ngay; còn các điều kiện xác thực và chính sách tài khoản khác.

### 4.4. Kiểm tra nhanh các bất biến

```python
def self_check() -> None:
    password = "sample-strong-passphrase-for-tests-only"
    a = password_hasher.hash(password)
    b = password_hasher.hash(password)

    assert a != b                           # salt khác
    assert password_hasher.verify(a, password)
    assert password_hasher.verify(b, password)
    assert not verify_password("wrong-password", a)
    assert not password_hasher.check_needs_rehash(a)


# Chỉ gọi self_check() trong môi trường thử nghiệm có ngân sách CPU/RAM.
```

Các phép kiểm tra này giúp khẳng định **luồng sử dụng thư viện**, không phải kiểm thử mật mã độc lập hoặc chứng minh tham số đã phù hợp production.

## 5. Ví dụ tương ứng trong các hệ sinh thái khác

Cách gọi và giá trị mặc định phụ thuộc thư viện, nhưng nguyên tắc dùng API `hash`, `verify` và lưu nguyên chuỗi định dạng chung vẫn tương tự.

### 5.1. Node.js với gói `argon2`

```javascript
const argon2 = require("argon2");

const policy = {
  type: argon2.argon2id,
  memoryCost: 65536, // KiB, thông số minh họa
  timeCost: 3,
  parallelism: 1,
};

async function createHash(password) {
  return await argon2.hash(password, policy);
}

async function verifyHash(encodedHash, password) {
  try {
    return await argon2.verify(encodedHash, password);
  } catch {
    // Xử lý hash hỏng/lỗi xác minh như đăng nhập thất bại,
    // và ghi mã sự kiện nội bộ không chứa bí mật.
    return false;
  }
}

// Ứng dụng tự quản lý DB, rate limiting và quá trình nâng cấp hash.
```

Các phiên bản thư viện có thể cung cấp hàm hoặc tùy chọn kiểm tra rehash riêng. Khi nâng cấp cấu hình, **đọc API của phiên bản đang triển khai**; đừng tự so sánh phần chuỗi hash hoặc dựa vào giả định rằng `verify` dùng tham số hiện tại thay vì tham số đã lưu.

### 5.2. PHP với API `password_hash` và `password_verify`

```php
<?php
$options = [
    'memory_cost' => 65536, // KiB, minh họa
    'time_cost'   => 3,
    'threads'     => 1,
];

// Cần PHP/build có hỗ trợ PASSWORD_ARGON2ID.
function createPasswordHash(string $password, array $options): string {
    return password_hash($password, PASSWORD_ARGON2ID, $options);
}

function verifyAndPlanUpgrade(
    string $password,
    string $storedHash,
    array $options
): array {
    if (!password_verify($password, $storedHash)) {
        return [false, null];
    }

    if (password_needs_rehash($storedHash, PASSWORD_ARGON2ID, $options)) {
        return [true, password_hash($password, PASSWORD_ARGON2ID, $options)];
    }

    return [true, null];
}
```

Tùy phiên bản/runtime, lỗi cấp phát bộ nhớ hoặc hashing có thể làm lệnh ném ngoại lệ. Ví dụ tập trung vào API chính, không thay thế xử lý lỗi dịch vụ. Cũng giống Python, phải cập nhật hash mới **có điều kiện** để tránh đè lên thay đổi đồng thời, và chỉ rehash sau khi xác minh thành công.

### 5.3. Một lưu ý với API cấp thấp trong Go hoặc các ngôn ngữ khác

Một số thư viện chỉ cung cấp hàm tạo **byte dẫn xuất** (ví dụ `IDKey`) mà không có lớp password hasher cấp cao. Khi đó ứng dụng phải tự bảo đảm: tạo salt qua CSPRNG, mã hóa/giải mã định dạng lưu có phiên bản, kiểm tra tham số giới hạn hợp lệ, so sánh kết quả theo cơ chế phù hợp và thiết kế rehash. Nên ưu tiên wrapper đã được duy trì, kiểm thử và review thay vì viết parser hoặc định dạng tùy biến mà thiếu đánh giá.

**Quy tắc chung:** cùng một hệ thống không nên có các nhánh đăng ký, đăng nhập và reset dùng ba chính sách Argon2 khác nhau một cách ngẫu nhiên. Định dạng lưu phải giúp xác minh chính xác chính sách của **hash hiện có**, còn việc tạo hash mới theo **chính sách hiện hành**.

## 6. Chọn tham số Argon2id theo hạ tầng

Ba tham số cần hiểu trước khi chọn cấu hình:

| Tham số | Đơn vị và ý nghĩa | Điều cần kiểm tra khi tăng |
| --- | --- | --- |
| `memory_cost` / `m` | KiB bộ nhớ làm việc cho **một phép hash** | RAM đồng thời, băng thông, peak RSS và nguy cơ hết bộ nhớ |
| `time_cost` / `t` | Số lượt xử lý khối bộ nhớ | Độ trễ, CPU time và chi phí verify/hash trên máy thực |
| `parallelism` / `p` | Số lane/mức song song trong **một phép băm** | Tương tác với số lõi, việc cạnh tranh tài nguyên và thông lượng toàn dịch vụ |
| `salt_len` | Số byte salt ngẫu nhiên | Đủ rộng để trùng ngẫu nhiên cực hiếm; không nhầm với memory_cost |
| `hash_len` | Số byte kết quả | Phù hợp định dạng/thư viện; tăng độ dài không tự động tăng khả năng chống đoán mật khẩu |

Với `argon2-cffi`, `memory_cost=65536` là **65.536 KiB = 64 MiB**, **không phải 65.536 byte**. Trong thuật toán Argon2, bộ nhớ `m` là dung lượng của cả phép băm, không nhân thêm `p` như thể mỗi lane lại giữ nguyên `m`.

### 6.1. Tính thử ngân sách cho xác minh đồng thời

Giả sử một cấu hình dùng **64 MiB** làm việc cho mỗi phép hash. Nếu có **24 phép xác minh cùng chạy**, phần bộ nhớ làm việc lý tưởng đã cần:

\[
24 \times 64\ \text{MiB} = 1536\ \text{MiB} = 1{,}5\ \text{GiB}.
\]

Đây chỉ là tính toán sơ bộ: RAM thực tế còn bao gồm tiến trình, runtime, garbage collector, kết nối, cache, bộ đệm, phân mảnh và overhead thư viện. Có nhiều instance hoặc container không có nghĩa mỗi instance được chia sẻ một vùng RAM vô hạn. Tính năng hashing memory-hard có thể bị lợi dụng để **gây nghẽn đăng nhập hoặc DoS** nếu số tác vụ chưa xác thực không bị giới hạn.

**Chọn work factor là bài toán hai phía:** tăng chi phí thử cho kẻ tấn công **và** giữ được khả năng phục vụ người dùng hợp lệ. Không nên dùng một con số “tiêu chuẩn” bất biến cho mọi sản phẩm, phần cứng và mức tải.

### 6.2. Benchmark đơn luồng để bắt đầu đánh giá

Ví dụ đo thời gian `hash` và `verify` với mật khẩu **giả**, chỉ trả về chỉ số thời gian:

```python
from statistics import median
from time import perf_counter

from argon2 import PasswordHasher
from argon2.low_level import Type


def benchmark_policy(
    *,
    memory_kib: int,
    time_cost: int,
    parallelism: int,
    samples: int = 5,
) -> tuple[float, float]:
    if samples < 1:
        raise ValueError("samples phải dương")

    hasher = PasswordHasher(
        type=Type.ID,
        memory_cost=memory_kib,
        time_cost=time_cost,
        parallelism=parallelism,
        salt_len=16,
    )
    fake_password = "benchmark-only-not-a-real-secret"

    # Làm nóng môi trường trước khi ghi số đo.
    initial = hasher.hash(fake_password)
    assert hasher.verify(initial, fake_password)

    hash_durations_ms = []
    verify_durations_ms = []
    for _ in range(samples):
        start = perf_counter()
        encoded = hasher.hash(fake_password)
        hash_durations_ms.append((perf_counter() - start) * 1000)

        start = perf_counter()
        assert hasher.verify(encoded, fake_password)
        verify_durations_ms.append((perf_counter() - start) * 1000)

    return median(hash_durations_ms), median(verify_durations_ms)


# Sử dụng trong môi trường thử nghiệm được kiểm soát:
# hash_ms, verify_ms = benchmark_policy(
#     memory_kib=65536, time_cost=3, parallelism=1
# )
```

Phép đo tuần tự **không đủ để kết luận cấu hình chịu được production**. Cần đo thêm tải đồng thời, p95/p99, thông lượng, CPU/RAM đỉnh, số worker, thời gian xếp hàng và lỗi OOM trên phần cứng tương đương hệ thống chạy thật. Nếu benchmark khiến máy hết bộ nhớ, đừng tiếp tục tăng tham số chỉ vì kỳ vọng “càng nặng càng an toàn”.

### 6.3. Tham số trong hash cũ không tự đổi khi cập nhật thư viện

Khi nâng cấp phiên bản thư viện, **giá trị mặc định** có thể thay đổi theo phiên bản hoặc cấu hình framework. Hash đã lưu vẫn mang tham số cũ để verify; việc cập nhật package **không tự tạo lại hash cũ**. Nên định nghĩa rõ chính sách, ghi nhận phiên bản và thực hiện rehash sau xác minh thành công.

Không sửa trực tiếp `m`, `t` hoặc `p` trong PHC string rồi kỳ vọng hash vẫn hợp lệ; digest được tính với đúng tham số cũ. Không nên lấy digest cũ làm mật khẩu đầu vào cho Argon2 mới để thay thế rehash thật bằng mật khẩu gốc.

## 7. Luồng đăng nhập an toàn khi dùng thư viện

Một ứng dụng sử dụng Argon2id cần kiểm soát cả các yếu tố ngoài lời gọi hashing:

```mermaid
flowchart TD
    A[Nhận yêu cầu đăng nhập qua TLS] --> B[Giới hạn kích thước và kiểm tra định dạng]
    B --> C[Rate limit và kiểm soát tải]
    C --> D[Tra bản ghi tài khoản]
    D --> E[Verify bằng hash và salt đã lưu]
    E --> F{Mật khẩu hợp lệ?}
    F -->|Không| G[Phản hồi thất bại chung, ghi sự kiện an toàn]
    F -->|Có| H[Kiểm tra trạng thái tài khoản và MFA]
    H --> I{Chính sách cho phép?}
    I -->|Không| G
    I -->|Có| J[Rehash nếu cần, cập nhật có điều kiện]
    J --> K[Cấp phiên và ghi sự kiện không chứa bí mật]
```

Trong sơ đồ, thứ tự và vị trí của một số kiểm tra bổ sung sẽ tùy threat model; **không thực hiện các phép hashing nặng vô hạn** chỉ vì có yêu cầu từ mạng. Những kiểm soát quan trọng:

1. **Truyền và xử lý mật khẩu:** dùng TLS; không log request body, `Authorization`, cookie, mật khẩu, pepper hoặc thông tin nhạy cảm từ trace và crash report. Mật khẩu cần được chuyển đến API verify mà không bị rò rỉ sang các dịch vụ quan sát.
2. **Giới hạn đầu vào hợp lý:** hỗ trợ mật khẩu/passphrase dài theo chính sách nhưng không nhận kích thước vô hạn gây chiếm RAM. Phân biệt giới hạn độ dài đầu vào với việc **cắt ngắn âm thầm**: cắt ngắn làm thay đổi bí mật và phải tránh.
3. **Unicode nhất quán:** nếu áp dụng chuẩn hóa, phải có chính sách rõ ràng cho đăng ký và đăng nhập; không tự ý `strip()`, hạ chữ thường hoặc bỏ dấu trên một nhánh mà nhánh khác không làm.
4. **Phản hồi xác thực chung:** tránh tiết lộ tài khoản có tồn tại hay không từ thông báo khác nhau. Nếu thực hiện một phép verify giả để giảm chênh lệch thời gian, phải tính đến mức RAM/CPU mà kẻ tấn công có thể khiến hệ thống tiêu tốn.
5. **Rate limiting và giới hạn đồng thời:** theo tài khoản/thiết bị/tín hiệu nguồn truy cập thích hợp, kiểm soát worker và hàng đợi trước khi băm. Rate limit giúp chống dò **trực tuyến**, nhưng không ngăn cracking **ngoại tuyến** sau khi hash đã lộ.
6. **Kiểm soát tham số khi verify:** hash và metadata lấy từ DB phải được bảo vệ tính toàn vẹn. Một chuỗi hash bị sửa với tham số chi phí phi lý có thể dẫn đến tiêu tốn tài nguyên không mong muốn; chỉ cho phép định dạng/thuật toán lịch sử đã được phê duyệt và có giới hạn tài nguyên.
7. **Không tự kiểm tra mật khẩu bằng cách giải mã:** Argon2id là hàm một chiều, hash không chứa bản rõ có thể phục hồi. Đối với kho cần đọc lại mật khẩu như password manager, bài toán khác là mã hóa có xác thực và quản lý khóa.

Lưu ý với mô hình **pepper** bổ sung: nếu tổ chức dùng pepper, cần xác định thứ tự xử lý mật mã, vị trí giữ bí mật, cách luân chuyển và trường hợp khôi phục; không tự ghép pepper vào mật khẩu theo công thức chưa được đánh giá. Thư viện Argon2 không tự giải quyết mọi yêu cầu quản lý pepper.

## 8. Di trú từ bcrypt, PBKDF2 hoặc scrypt sang Argon2id

Thư viện `PasswordHasher` trong ví dụ **không phải công cụ xác minh đa thuật toán tùy ý**. Một bản ghi bcrypt không thể được kiểm tra bằng cách đổi tiền tố thành `$argon2id$`; dữ liệu và thuật toán khác nhau. Khi hệ thống cũ chứa nhiều định dạng:

1. **Nhận dạng định dạng hash được lưu** bằng cơ chế an toàn và danh sách thuật toán cũ **được phép tạm thời**, không dùng giá trị tự do từ request để chọn bất kỳ thuật toán nào.
2. **Xác minh theo thuật toán gốc** bằng thư viện phù hợp, với salt và tham số đi kèm hash đó. Không biến chuỗi hash cũ thành mật khẩu thay cho mật khẩu người dùng.
3. **Khi xác minh thành công**, tạo hash Argon2id mới từ **mật khẩu vừa nhập**, sinh salt mới và dùng chính sách hiện hành.
4. **Cập nhật có điều kiện**, theo dõi tỷ lệ hash còn cũ bằng metadata, rồi giảm dần hỗ trợ thuật toán lỗi thời.
5. **Đặt lại mật khẩu an toàn** cho tài khoản không đăng nhập hoặc hash không thể xác minh theo chính sách. Không thể tự khôi phục mật khẩu gốc từ hash một chiều.

Trong giai đoạn chuyển đổi, một lần đăng nhập có thể cần **verify hash cũ + tạo hash mới**, tiêu tốn thêm CPU/RAM. Phải benchmark giai đoạn này và tránh mở rộng vô hạn lượng tác vụ nâng cấp cùng thời điểm. Khi rò rỉ hash cũ đã xảy ra, rehash chỉ bảo vệ bản lưu mới; nó **không thu hồi** bản sao hash bị đánh cắp trước đó, vì thế có thể cần chính sách reset hoặc biện pháp bổ sung theo mức độ rủi ro.

## 9. Lỗi tích hợp thường gặp và cách sửa

| Lỗi | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Tự gọi SHA-256 nhiều lần thay vì dùng Argon2id | Thiếu thiết kế memory-hard và định dạng nâng cấp | Dùng thư viện password hashing được duy trì |
| Tự dùng salt cố định cho mọi tài khoản | Mất lợi ích cô lập các hash, tăng giá trị bảng tính sẵn | Cho API cấp cao sinh salt riêng cho mỗi lần tạo hash |
| Hash lại mật khẩu rồi so sánh chuỗi | Hash mới chứa salt khác, dù mật khẩu đúng vẫn không bằng hash cũ | Gọi `verify(stored_hash, password)` |
| Chỉ lưu digest, bỏ salt/tham số | Không thể tái tạo đúng phép xác minh và khó di trú | Lưu nguyên PHC string hoặc định dạng chuẩn của thư viện |
| Nâng `memory_cost` mà không đo tải đồng thời | RAM tăng mạnh, có thể gây OOM và DoS | Đặt ngân sách RAM, giới hạn tác vụ và load test |
| Tin rằng tham số mặc định của thư viện là bất biến | Nâng cấp thư viện có thể thay chính sách hashing mới | Đặt/kiểm soát chính sách, dùng `check_needs_rehash` |
| Rehash cả khi mật khẩu sai | Có thể ghi đè hash từ dữ liệu không hợp lệ | Chỉ tạo hash mới sau verify thành công |
| Rehash bằng cách sửa metadata hoặc băm hash cũ | Kết quả không tương thích hoặc không giảm rủi ro lịch sử | Dùng mật khẩu vừa xác minh để hash mới với salt mới |
| Dùng Argon2id để “mã hóa” mật khẩu cần khôi phục | Không có hàm giải ngược; mục đích thuật toán sai | Dùng mã hóa có xác thực và quản lý khóa nếu thật sự cần khôi phục |
| Log mật khẩu, hash hoặc pepper để debug | Tạo đường rò rỉ có thể bỏ qua password storage | Ghi sự kiện được cho phép, mã lỗi và số liệu vận hành |
| Không phân biệt lỗi hash hỏng với mật khẩu sai trong nội bộ | Che giấu sự cố dữ liệu hoặc nâng cấp hỏng | Phản hồi chung cho người dùng, giám sát mã lỗi an toàn ở phía server |
| Cho phép hash từ DB với cost không giới hạn | Hash bị sửa hoặc dữ liệu xấu có thể tiêu tốn RAM/CPU quá mức | Bảo vệ tính toàn vẹn và giới hạn chính sách/định dạng hỗ trợ |

## 10. Bài tập tình huống

### Tình huống A: hai hash của cùng một mật khẩu

Hai lần gọi `PasswordHasher.hash("mat-khau-vi-du")` tạo ra hai chuỗi khác nhau. Một kỹ sư kết luận thư viện chạy không ổn định và đề nghị đặt salt cố định để kết quả giống nhau.

**Giải thích:** Kết quả khác nhau là **đúng** vì thư viện sinh salt mới mỗi lần tạo hash. Khi xác minh, `verify` lấy salt đã lưu cho hash tương ứng. Đặt salt cố định làm giảm khả năng chống bảng tính sẵn và nhận biết mật khẩu trùng.

### Tình huống B: tăng `memory_cost` từ 64 MiB lên 256 MiB

Một instance cho phép chạy đồng thời **20 tác vụ hashing**. Nếu chỉ tính vùng nhớ làm việc, ngân sách thay đổi như thế nào?

**Giải thích:**

\[
20 \times 64\ \text{MiB} = 1280\ \text{MiB}
\quad\longrightarrow\quad
20 \times 256\ \text{MiB} = 5120\ \text{MiB}.
\]

Từ khoảng **1,25 GiB** tăng lên khoảng **5 GiB**, chưa tính overhead ứng dụng. Không thể chọn cấu hình mới chỉ dựa vào thời gian verify đơn lẻ; phải tính cả mức đồng thời, giới hạn container, CPU và băng thông bộ nhớ.

### Tình huống C: nâng cấp khi có hai yêu cầu cùng lúc

Luồng 1 đọc hash cũ rồi đang rehash; luồng 2 đổi mật khẩu người dùng và cập nhật hash mới trước khi luồng 1 ghi. Nếu luồng 1 ghi đè trực tiếp thì chuyện gì xảy ra?

**Giải thích:** Luồng 1 có thể ghi lại hash của **mật khẩu cũ**, làm mất lần đổi mới. Cần cập nhật kiểu compare-and-swap, chỉ ghi hash nâng cấp nếu giá trị DB vẫn trùng hash đã xác minh trước đó.

### Tình huống D: hash bcrypt cũ không xác minh qua Argon2id

Nhóm phát triển chuyển sang Argon2id và chỉ giữ API `argon2.PasswordHasher.verify` cho mọi bản ghi. Người dùng có hash bcrypt trước đó đều không đăng nhập được.

**Giải thích:** Không thể yêu cầu Argon2id verify chuỗi bcrypt. Trong thời gian di trú có kiểm soát, xác minh bằng thư viện bcrypt theo định dạng cũ, sau khi mật khẩu đúng thì tạo hash Argon2id mới và cập nhật an toàn. Tài khoản không thể chuyển đổi cần luồng reset.

### Tình huống E: mật khẩu nằm trong log

Hệ thống dùng Argon2id với salt riêng và tham số được benchmark tốt, nhưng middleware debug ghi toàn bộ body của request `POST /login`.

**Giải thích:** Mật khẩu bản rõ có thể bị lộ qua log, khiến kẻ tấn công không cần crack hash. Phải loại bỏ ghi trường nhạy cảm từ nguồn, kiểm soát truy cập/retention log và đánh giá phạm vi sự cố; không chỉ tăng `time_cost`.

## 11. Checklist review triển khai Argon2id

- [ ] Dùng **Argon2id** qua thư viện uy tín có API cấp cao cho password hashing; không tự chế biến thể.
- [ ] Lưu nguyên chuỗi hash chuẩn gồm thuật toán, phiên bản, salt, tham số và kết quả.
- [ ] Salt mới được sinh ngẫu nhiên **mỗi lần tạo hash**; salt không được tái dùng toàn ứng dụng.
- [ ] Đăng nhập dùng API `verify` của đúng thuật toán, không so sánh hai hash mới.
- [ ] `memory_cost`, `time_cost` và `parallelism` được benchmark trên hạ tầng thật, tính cả tải đồng thời và khả năng DoS.
- [ ] Có xử lý lỗi hash hỏng, mật khẩu sai, không tồn tại tài khoản bằng phản hồi chung và giám sát an toàn.
- [ ] Luồng đổi mật khẩu, reset và đăng nhập xử lý đầu vào Unicode, độ dài và giới hạn kích thước nhất quán.
- [ ] Có `check_needs_rehash` hoặc cơ chế tương đương để nâng cấp sau xác minh; DB cập nhật có điều kiện.
- [ ] Khi di trú từ bcrypt, scrypt hay PBKDF2, xác minh theo định dạng cũ được phép rồi hash lại từ mật khẩu vừa nhập.
- [ ] Không ghi mật khẩu, hash, token hoặc pepper vào log/debug/trace; backup DB và quyền truy cập được bảo vệ.
- [ ] Hệ thống định kỳ đánh giá cấu hình, bản phát hành thư viện và chính sách nâng cấp hash.

**Kết luận:** dùng Argon2id **đúng cách trong thư viện** nghĩa là để API đáng tin cậy tạo salt, tạo chuỗi lưu tự mô tả và xác minh; lựa chọn tham số trên cơ sở tài nguyên thực; chỉ rehash khi mật khẩu đúng và cập nhật an toàn. Salt làm giảm khả năng dùng lại phép tính đã chuẩn bị, còn time/memory cost nâng giá mỗi lần đoán ngoại tuyến. Cả hai phải đi cùng mật khẩu khó đoán, kiểm soát đăng nhập và chính sách nâng cấp dài hạn.
