# Dự án thực hành: Benchmark và kiểm thử password KDF

## 1. Mục tiêu dự án

Trong dự án này, bạn xây dựng một phòng lab cho dịch vụ xác thực. Lab phải lưu password verifier an toàn, xác minh password, nhận biết verifier cần nâng cấp, đo hiệu năng của các password KDF và kiểm thử những lỗi có thể làm lộ credential hoặc khiến login mất khả năng phục vụ.

Bạn sẽ dùng **Argon2id** làm đường lưu password chính trong ứng dụng mẫu. Bạn cũng tạo benchmark adapter cho **bcrypt, scrypt và PBKDF2** để hiểu sự khác nhau về chi phí CPU/RAM. Các phép đo chỉ có ý nghĩa với đúng máy, runtime, thư viện và profile đã chọn; không dùng kết quả của lab để suy ra một cost chung cho production.

Bài **“Benchmark và kiểm thử”** thuộc chương **Thực hành tổng hợp** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module hướng dẫn cách lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2, sử dụng salt, điều chỉnh work factor, nâng cấp verifier và bảo vệ luồng login.

### Kết quả cần nộp

Hoàn thành dự án khi bạn có:

1. Một service nhỏ tạo và xác minh password verifier bằng Argon2id;
2. Test chứng minh password đúng/sai, salt độc lập và verifier malformed được xử lý an toàn;
3. Luồng rehash sau khi xác minh thành công, có bảo vệ cập nhật đồng thời;
4. Benchmark harness đo hash và verify riêng cho bốn KDF;
5. Báo cáo p50/p95/p99, throughput, CPU/RAM và cấu hình môi trường;
6. Test cho parser bounds, rate limit, concurrency, queue và log redaction;
7. Kết luận có căn cứ về profile được duyệt, giới hạn vận hành và phần còn thiếu.

## 2. Bài toán và threat model

Ứng dụng có endpoint login công khai. Khi người dùng đăng ký hoặc đổi password, server tạo verifier và lưu vào credential database. Khi login, server đọc verifier và chạy KDF để kiểm tra password candidate.

Các rủi ro cần xử lý:

- Database dump làm attacker có thể dò đoán password ngoại tuyến;
- Hash nhanh hoặc cost quá thấp khiến mỗi candidate rẻ;
- Salt dùng chung làm lộ cấu trúc và cho phép precomputation;
- Pepper bị lưu cùng database hoặc bị ghi vào log;
- Verifier bị sửa parameters để ép server cấp phát CPU/RAM quá lớn;
- Login không có rate limit/concurrency cap làm KDF worker bị bão hòa;
- Rehash race ghi đè password vừa được reset;
- Password, verifier hoặc token lọt vào logs, traces hay test artifacts.

Phạm vi lab dùng account/password tổng hợp. Không import database, verifier, token hoặc credential production. Không chạy load test gây quá tải trên production hay hệ thống bên ngoài phạm vi được phép.

## 3. Phân biệt password hashing và encryption

Password verifier là kết quả một chiều từ password KDF. Server xác minh bằng cách chạy thuật toán với password candidate và metadata của verifier. Ứng dụng không cần khôi phục password gốc.

Encryption có thể đảo ngược khi có key. Nó phù hợp với secret mà ứng dụng cần đọc lại, ví dụ một số loại MFA seed hoặc service credential. Encryption at rest bảo vệ storage media và backup, nhưng không thay thế password KDF.

| Dữ liệu | Cách xử lý trong lab |
| --- | --- |
| Password người dùng | Chỉ tồn tại trong bộ nhớ trong thời gian cần thiết; không lưu/log |
| Password verifier | Lưu encoded string do thư viện KDF tạo |
| Salt | Sinh ngẫu nhiên riêng cho từng verifier; lưu trong encoded verifier |
| Pepper | Tùy chọn; nếu dùng phải lấy từ secret manager/KMS, không đặt trong database |
| Benchmark fixture | Dùng password giả và verifier tổng hợp |
| KMS key material | Không đưa vào source, report, test output hoặc log |

## 4. Sơ đồ project và công cụ

Tổ chức lab thành các phần độc lập để benchmark không vô tình trở thành đường code production.

```text
password-kdf-lab/
  pyproject.toml
  README.md
  src/
    kdf_lab/
      __init__.py
      profiles.py
      passwords.py
      benchmark.py
      adapters.py
      admission.py
  tests/
    test_passwords.py
    test_migration.py
    test_verifier_bounds.py
    test_admission.py
    test_logging.py
  reports/
    benchmark-report.md
    environment.txt
```

Vai trò:

- `profiles.py` định nghĩa profile đã được duyệt và bounds;
- `passwords.py` chứa service Argon2id;
- `adapters.py` chứa các adapter benchmark cho bốn KDF;
- `benchmark.py` đo latency/throughput;
- `admission.py` minh họa concurrency/queue limits;
- `tests/` kiểm thử correctness và security behavior;
- `reports/` lưu report đã loại bỏ secret.

### 4.1. Môi trường

Chuẩn bị:

- Python 3.11 trở lên;
- Virtual environment riêng;
- `argon2-cffi`;
- `bcrypt`;
- `pytest`;
- Một máy hoặc container staging có resource limit rõ ràng;
- Công cụ quan sát CPU/RSS/container memory phù hợp với hệ điều hành.

Ví dụ dependency list:

```text
argon2-cffi
bcrypt
pytest
```

Pin phiên bản package bằng lockfile trong project thực tế. Ghi Python version, OS, CPU model, RAM, container limit, library versions và commit ID trong benchmark report.

Các lệnh khởi tạo môi trường tham khảo:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install argon2-cffi bcrypt pytest
python -m pytest -q
```

Trên macOS/Linux, kích hoạt bằng `source .venv/bin/activate`. Trong CI, cài dependency từ lockfile đã review thay vì resolve package mới mỗi lần chạy.

## 5. Chọn profile và tách policy khỏi code

Không nhúng tham số KDF tùy tiện trong nhiều module. Ứng dụng phải nhận profile từ cấu hình đã được duyệt, còn test fixture có profile riêng, chi phí thấp chỉ để test nhanh.

### 5.1. Profile Argon2id

Profile cần ghi tối thiểu:

| Trường | Ý nghĩa |
| --- | --- |
| profile_id/version | Nhận diện chính xác cấu hình |
| algorithm | Argon2id |
| library/version | Thư viện và phiên bản đã kiểm tra |
| time_cost | Số pass/iteration |
| memory_cost | Bộ nhớ, đơn vị theo API thư viện |
| parallelism | Số lane/parallelism |
| salt_len | Độ dài salt |
| hash_len | Độ dài kết quả |
| approved_at/owner | Người duyệt và thời điểm |
| bounds | Min/max parser được phép nhận |

Giá trị production phải lấy từ password storage standard và benchmark trên hạ tầng thật. Không copy một con số trong bài lab làm production recommendation.

### 5.2. Khai báo profile bằng dataclass

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Argon2Profile:
    profile_id: str
    time_cost: int
    memory_cost_kib: int
    parallelism: int
    salt_len: int = 16
    hash_len: int = 32


def validate_profile(profile: Argon2Profile, policy) -> None:
    if profile.profile_id not in policy.approved_profile_ids:
        raise ValueError("profile is not approved")
    if not policy.min_time_cost <= profile.time_cost <= policy.max_time_cost:
        raise ValueError("time_cost out of bounds")
    if not policy.min_memory_kib <= profile.memory_cost_kib <= policy.max_memory_kib:
        raise ValueError("memory_cost out of bounds")
    if not 1 <= profile.parallelism <= policy.max_parallelism:
        raise ValueError("parallelism out of bounds")
    if not policy.min_salt_len <= profile.salt_len <= policy.max_salt_len:
        raise ValueError("salt length out of bounds")
    if not policy.min_hash_len <= profile.hash_len <= policy.max_hash_len:
        raise ValueError("hash length out of bounds")
```

`policy` ở đây là policy object được nạp từ nguồn cấu hình tin cậy. Trong production, validate cả kiểu dữ liệu, overflow, profile version, output length và combination của parameters. Test fixture có thể dùng giá trị nhỏ, nhưng phải đánh dấu rõ là test-only.

## 6. Xây dựng PasswordService với Argon2id

Dùng API cấp cao của `argon2-cffi` để thư viện tự sinh salt, tạo encoded verifier và xác minh password. Không tự ghép salt/hash thành format riêng cho password storage.

```python
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


def build_password_hasher(profile, policy):
    validate_profile(profile, policy)
    return PasswordHasher(
        time_cost=profile.time_cost,
        memory_cost=profile.memory_cost_kib,
        parallelism=profile.parallelism,
        salt_len=profile.salt_len,
        hash_len=profile.hash_len,
        type=Type.ID,
    )


class PasswordService:
    def __init__(self, hasher):
        self._hasher = hasher

    def hash_password(self, password: str) -> str:
        if not isinstance(password, str):
            raise TypeError("password must be text")
        if password == "":
            raise ValueError("empty password is not accepted")
        return self._hasher.hash(password)

    def verify(self, encoded_verifier: str, password: str) -> bool:
        if not isinstance(encoded_verifier, str) or not isinstance(password, str):
            return False
        try:
            return self._hasher.verify(encoded_verifier, password)
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return False

    def needs_rehash(self, encoded_verifier: str) -> bool:
        return self._hasher.check_needs_rehash(encoded_verifier)
```

Điểm cần hiểu:

- `PasswordHasher.hash` sinh salt ngẫu nhiên và trả encoded verifier;
- `verify` nhận encoded verifier trước, password candidate sau;
- `check_needs_rehash` kiểm tra verifier có khác profile hiện tại không;
- `Type.ID` chọn Argon2id;
- Library xử lý format và phép xác minh; không tự viết phép so sánh digest.

Production cần bổ sung input length/encoding policy, account policy, rate limit, admission control, exception classification, pepper integration nếu dùng, audit event và session handling.

## 7. Test fixture chi phí thấp

Unit test cần chạy nhanh và ổn định. Tạo một hasher riêng với parameters thấp chỉ dùng trong test. Không import test profile vào production config và không dùng nó để tạo verifier cho người dùng thật.

```python
import pytest
from argon2 import PasswordHasher
from argon2.low_level import Type


@pytest.fixture
def test_hasher():
    return PasswordHasher(
        time_cost=1,
        memory_cost=1024,
        parallelism=1,
        salt_len=16,
        hash_len=32,
        type=Type.ID,
    )
```

Giá trị trên chỉ để test behavior, không phải cấu hình bảo mật. Benchmark phải dùng profile đã được duyệt riêng; test fixture không được dùng để kết luận hiệu năng production.

## 8. Kiểm thử correctness và salt

### 8.1. Password đúng và sai

```python
def test_password_verification(test_hasher):
    service = PasswordService(test_hasher)
    encoded = service.hash_password("Synthetic-Lab-Password-01")

    assert service.verify(encoded, "Synthetic-Lab-Password-01")
    assert not service.verify(encoded, "Wrong-Lab-Password")
```

### 8.2. Plaintext không được lưu

Test phải xác nhận store chỉ nhận encoded verifier. Không serialize password object hoặc request body vào database fixture.

### 8.3. Salt độc lập

```python
def test_same_password_gets_distinct_salts(test_hasher):
    password = "Synthetic-Lab-Password-02"
    first = test_hasher.hash(password)
    second = test_hasher.hash(password)

    # PHC string: $algorithm$version$parameters$salt$hash
    first_salt = first.split("$")[4]
    second_salt = second.split("$")[4]

    assert first_salt != second_salt
    assert test_hasher.verify(first, password)
    assert test_hasher.verify(second, password)
```

So sánh phần salt trong PHC string giúp test đúng thuộc tính cần kiểm tra. So sánh toàn bộ verifier cũng có thể cho thấy hai kết quả khác nhau, nhưng không nói rõ trường salt nào đã thay đổi.

### 8.4. Malformed verifier

```python
def test_malformed_verifier_is_rejected(test_hasher):
    service = PasswordService(test_hasher)
    assert not service.verify("not-a-phc-verifier", "Synthetic-Password")
```

Trong production, parser còn cần giới hạn độ dài verifier và parameters trước khi chạy KDF. Test này chỉ kiểm tra behavior cơ bản của API.

## 9. Kiểm thử rehash và migration

Khi profile hiện tại thay đổi, ứng dụng có thể nâng verifier sau khi password cũ đã MATCH. Không cần giải mã verifier hoặc biết plaintext trước khi người dùng đăng nhập.

### 9.1. Rehash test

```python
def test_old_profile_needs_rehash():
    old_hasher = PasswordHasher(
        time_cost=1, memory_cost=1024, parallelism=1, type=Type.ID
    )
    current_hasher = PasswordHasher(
        time_cost=2, memory_cost=2048, parallelism=1, type=Type.ID
    )

    encoded_old = old_hasher.hash("Synthetic-Migration-Password")

    assert old_hasher.verify(encoded_old, "Synthetic-Migration-Password")
    assert current_hasher.check_needs_rehash(encoded_old)
```

Các parameters ở đây chỉ tạo khác biệt giữa hai test profile. Không dùng chúng để đề xuất cost production.

### 9.2. Luồng rehash an toàn

1. Đọc credential record và version hiện tại;
2. Parse/validate verifier;
3. Verify password candidate;
4. Nếu mismatch, từ chối và không rehash;
5. Nếu match và cần upgrade, hash password bằng current profile;
6. Cập nhật bằng compare-and-swap theo credential version;
7. Nếu có conflict, reload record và xác minh candidate với verifier mới nhất;
8. Không ghi đè password reset/change vừa xảy ra;
9. Ghi event rehash_committed, rehash_conflict hoặc rehash_deferred, không ghi secret.

### 9.3. Pseudocode CAS

```python
record = store.load(user_id)
if not password_service.verify(record.verifier, candidate):
    return reject_login()

if password_service.needs_rehash(record.verifier):
    replacement = password_service.hash_password(candidate)
    committed = store.compare_and_swap(
        user_id=user_id,
        expected_version=record.version,
        new_verifier=replacement,
    )
    if not committed:
        latest = store.load(user_id)
        if not password_service.verify(latest.verifier, candidate):
            return reject_login()

return issue_session_with_credential_version(store.current_version(user_id))
```

Đây là pseudocode, không phải implementation store hoàn chỉnh. Session nên gắn với credential version/session epoch hoặc cơ chế tương đương để password reset có thể revoke session cũ.

## 10. Xây dựng benchmark adapter cho bốn KDF

Mục tiêu là đo riêng thao tác tạo verifier và verify. Dùng cùng password tổng hợp, nhưng mỗi lần tạo verifier phải dùng salt ngẫu nhiên mới.

### 10.1. Quy tắc benchmark

- Chỉ benchmark profile được security owner phê duyệt;
- Không giảm cost để thắng benchmark;
- Không so sánh trực tiếp số cost giữa các thuật toán;
- Đo hash và verify riêng;
- Đo cả một login path trong benchmark service-level;
- Dùng cùng phần cứng/runtime và ghi rõ môi trường;
- Warm-up trước khi lấy mẫu;
- Lặp lại nhiều batch và báo p50/p95/p99;
- Đo concurrency, throughput, queue và peak memory riêng;
- Không benchmark trên production.

### 10.2. Adapter Argon2id

```python
from argon2 import PasswordHasher
from argon2.low_level import Type


def argon2_adapter(profile):
    hasher = PasswordHasher(
        time_cost=profile.time_cost,
        memory_cost=profile.memory_cost_kib,
        parallelism=profile.parallelism,
        salt_len=profile.salt_len,
        hash_len=profile.hash_len,
        type=Type.ID,
    )
    return {
        "hash": lambda password: hasher.hash(password),
        "verify": lambda encoded, password: hasher.verify(encoded, password),
    }
```

### 10.3. Adapter bcrypt

```python
import bcrypt


def bcrypt_adapter(cost):
    def make_hash(password):
        password_bytes = password.encode("utf-8")
        if len(password_bytes) > 72:
            raise ValueError("bcrypt input exceeds documented byte limit")
        salt = bcrypt.gensalt(rounds=cost)
        return bcrypt.hashpw(password_bytes, salt)

    def verify(encoded, password):
        password_bytes = password.encode("utf-8")
        if len(password_bytes) > 72:
            return False
        return bcrypt.checkpw(password_bytes, encoded)

    return {"hash": make_hash, "verify": verify}
```

bcrypt có giới hạn input truyền thống 72 byte. Hành vi với input dài có thể khác theo phiên bản thư viện (reject hoặc legacy truncation). Adapter lab chủ động reject để tránh benchmark vô tình đo hai password khác nhau theo semantics. Không tự thêm pre-hash để vượt giới hạn nếu chưa có thiết kế migration tương thích.

### 10.4. Adapter scrypt

```python
import hashlib
import hmac
import secrets


def scrypt_adapter(n, r, p, maxmem_bytes):
    if n <= 1 or (n & (n - 1)) != 0 or r < 1 or p < 1 or maxmem_bytes <= 0:
        raise ValueError("scrypt parameters are outside the adapter contract")

    def make_hash(password):
        salt = secrets.token_bytes(16)
        digest = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=n,
            r=r,
            p=p,
            dklen=32,
            maxmem=maxmem_bytes,
        )
        return (salt, digest)

    def verify(encoded, password):
        salt, expected = encoded
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=n,
            r=r,
            p=p,
            dklen=len(expected),
            maxmem=maxmem_bytes,
        )
        return hmac.compare_digest(actual, expected)

    return {"hash": make_hash, "verify": verify}
```

Ước lượng bộ nhớ cơ bản của scrypt thường tỷ lệ với `128 × N × r` byte, chưa tính overhead và implementation. Chọn `maxmem` đủ theo profile được duyệt; không nhận N/r/p từ request client.

### 10.5. Adapter PBKDF2

```python
import hashlib
import hmac
import secrets


def pbkdf2_adapter(iterations, digest_name="sha256"):
    if iterations < 1 or digest_name not in {"sha256", "sha384", "sha512"}:
        raise ValueError("PBKDF2 parameters are outside the adapter allowlist")

    def make_hash(password):
        salt = secrets.token_bytes(16)
        derived = hashlib.pbkdf2_hmac(
            digest_name,
            password.encode("utf-8"),
            salt,
            iterations,
            dklen=32,
        )
        return (salt, derived)

    def verify(encoded, password):
        salt, expected = encoded
        actual = hashlib.pbkdf2_hmac(
            digest_name,
            password.encode("utf-8"),
            salt,
            iterations,
            dklen=len(expected),
        )
        return hmac.compare_digest(actual, expected)

    return {"hash": make_hash, "verify": verify}
```

Trong ứng dụng thật, dùng format self-describing/chuẩn được thư viện hỗ trợ và lưu PRF, iterations, salt, output length. Adapter này là fixture benchmark, không phải format lưu credential production.

## 11. Benchmark harness và thống kê

Dùng monotonic clock để đo thời gian. Không in password, salt hoặc verifier vào console.

### 11.1. Đo một thao tác

```python
import math
import statistics
import time


def percentile(samples, q):
    ordered = sorted(samples)
    index = max(0, math.ceil(q * len(ordered)) - 1)
    return ordered[min(index, len(ordered) - 1)]


def measure(operation, warmup, iterations):
    if warmup < 0 or iterations < 1:
        raise ValueError("warmup must be non-negative and iterations must be positive")
    for _ in range(warmup):
        operation()

    samples_ms = []
    started = time.perf_counter()
    for _ in range(iterations):
        tick = time.perf_counter()
        operation()
        samples_ms.append((time.perf_counter() - tick) * 1000)
    elapsed = time.perf_counter() - started

    return {
        "samples": len(samples_ms),
        "p50_ms": percentile(samples_ms, 0.50),
        "p95_ms": percentile(samples_ms, 0.95),
        "p99_ms": percentile(samples_ms, 0.99),
        "mean_ms": statistics.fmean(samples_ms),
        "throughput_ops_sec": len(samples_ms) / elapsed,
    }
```

Đây là cách tính quantile nearest-rank đơn giản. Report phải ghi phương pháp percentile. p99 từ sample nhỏ rất nhiễu; cần đủ nhiều mẫu, nhiều batch và confidence interval hoặc phương pháp thống kê phù hợp trước khi dùng làm quyết định capacity.

### 11.2. Benchmark hash và verify riêng

```python
from argon2.exceptions import VerifyMismatchError


def verify_outcome(adapter, encoded, password):
    try:
        return bool(adapter["verify"](encoded, password))
    except VerifyMismatchError:
        return False


def benchmark_adapter(adapter, synthetic_password, warmup, iterations):
    hash_result = measure(
        lambda: adapter["hash"](synthetic_password),
        warmup=warmup,
        iterations=iterations,
    )

    fixture = adapter["hash"](synthetic_password)
    def verify_match():
        if not verify_outcome(adapter, fixture, synthetic_password):
            raise AssertionError("synthetic matching password did not verify")

    def verify_mismatch():
        if verify_outcome(adapter, fixture, "Different-Synthetic-Password"):
            raise AssertionError("synthetic mismatching password was accepted")

    verify_result = measure(
        verify_match,
        warmup=warmup,
        iterations=iterations,
    )
    mismatch_result = measure(
        verify_mismatch,
        warmup=warmup,
        iterations=iterations,
    )

    return {
        "hash": hash_result,
        "verify_match": verify_result,
        "verify_mismatch": mismatch_result,
    }
```

Để đo mismatch, tạo một operation riêng xác minh password sai và xác nhận kết quả là mismatch. Không gộp match/mismatch vào một mẫu nếu không báo tỷ lệ của từng loại. Với Argon2id, API high-level ném exception khi mismatch; adapter benchmark cần bắt đúng exception và trả kết quả boolean để phép đo không bị dừng.

### 11.3. Quy trình benchmark công bằng

1. Xác nhận profile nằm trong allowlist;
2. Ghi CPU, RAM, OS, Python, package versions và container limits;
3. Đóng các workload không liên quan hoặc ghi rõ tải nền;
4. Warm-up;
5. Chạy từng adapter theo thứ tự được xáo trộn giữa các batch;
6. Lặp lại nhiều batch;
7. Đo hash, verify match và verify mismatch riêng;
8. Đo concurrency và sustained load trong bài riêng;
9. Thu CPU, RSS/peak memory, queue, errors và throughput;
10. Lưu raw samples hoặc aggregate phù hợp mà không chứa secret.

Không chạy lần lượt toàn bộ Argon2id rồi toàn bộ bcrypt nếu nhiệt độ CPU, turbo hoặc cloud CPU credit có thể thay đổi theo thời gian. Interleave batch giúp giảm bias thứ tự.

## 12. So sánh kết quả đúng cách

Không kết luận Argon2id nhanh/chậm hơn bcrypt chỉ từ một phép đo trên máy cá nhân. Mỗi thuật toán có tham số và mục tiêu tài nguyên khác nhau.

| KDF | Tham số phải ghi | Tài nguyên thường cần quan sát |
| --- | --- | --- |
| Argon2id | version, memory, time, parallelism, output length | RAM, memory bandwidth, CPU, p95/p99 |
| bcrypt | prefix/version, cost, input byte semantics | CPU, throughput, p95/p99 |
| scrypt | N, r, p, maxmem, output length | RAM, CPU, worker concurrency |
| PBKDF2 | PRF, iterations, output length | CPU time, throughput, p95/p99 |

So sánh profile đã được duyệt theo yêu cầu security và SLO. Nếu profile A có latency thấp hơn nhưng nằm dưới security floor thì không phải lựa chọn hợp lệ.

## 13. Đo concurrency và capacity

Benchmark tuần tự chỉ cho biết chi phí của một phép tính trong điều kiện hiện tại. Production thường có nhiều login đồng thời.

### 13.1. Các mức tải

- **Single operation:** một verify tại một thời điểm;
- **Concurrent burst:** nhiều verify cùng bắt đầu;
- **Sustained load:** tải duy trì đủ lâu để thấy thermal/throttling và memory pressure;
- **Mixed workload:** login mới, legacy verify, mismatch, dummy verify và rehash;
- **Overload boundary:** xác định điểm queue bắt đầu tăng và SLO bắt đầu vi phạm.

### 13.2. Memory concurrency estimate

\[
\text{max concurrent} \leq
\left\lfloor
\frac{\text{KDF memory budget}}
{\text{measured peak memory per verify}}
\right\rfloor
\]

Đây chỉ là upper bound theo RAM. Giới hạn thực tế còn phải thỏa CPU, latency, KMS, database pool và fairness. Dùng peak memory đo từ process/container, không coi `tracemalloc` là số đo đầy đủ cho native allocation.

Ví dụ giới hạn số phép verify đồng thời trong một process:

```python
from threading import BoundedSemaphore


class KdfAdmission:
    def __init__(self, max_in_flight):
        if max_in_flight < 1:
            raise ValueError("max_in_flight must be positive")
        self._slots = BoundedSemaphore(max_in_flight)

    def verify(self, password_service, verifier, candidate):
        if not self._slots.acquire(blocking=False):
            raise RuntimeError("KDF capacity exhausted")
        try:
            return password_service.verify(verifier, candidate)
        finally:
            self._slots.release()
```

Đây là lớp giới hạn concurrency đơn giản, không thay thế queue/rate limiter phân tán. Nếu cần queue, dùng queue có max size, deadline và worker pool riêng; khi đầy phải reject sớm. Trong hệ thống đa instance, local semaphore cần đi cùng global/tenant admission budget.

### 13.3. Queue và admission

KDF phải chạy trong worker pool có concurrency cap và queue bounded. Khi queue đầy, từ chối/challenge theo policy trước khi cấp thêm slot. Không cho phép client điều khiển algorithm hoặc cost. Đo queue wait tách biệt với verify duration.

### 13.4. Load test có kiểm soát

Chỉ chạy trên staging được phê duyệt với:

- Synthetic accounts/passwords;
- Request count, concurrency và duration có giới hạn;
- Stop conditions rõ;
- Theo dõi CPU/RAM/queue/OOM;
- Không có traffic tới production;
- Người chịu trách nhiệm theo dõi và dừng test.

Một bài test DoS qua verify chỉ mô phỏng burst có giới hạn trên staging. Mục tiêu là chứng minh KDF in-flight không vượt cap, queue không vượt max size và overload request bị từ chối trước khi chiếm thêm KDF slot.

## 14. Kiểm thử parser và parameter bounds

Verifier là input của KDF. Nếu verifier bị hỏng hoặc chứa parameters vượt giới hạn, ứng dụng có thể bị ép cấp phát quá nhiều tài nguyên.

Test cần bao gồm:

| Test | Input | Kỳ vọng |
| --- | --- | --- |
| P-01 | PHC hợp lệ thuộc allowlist | Parse thành công |
| P-02 | Algorithm không hỗ trợ | Reject trước KDF |
| P-03 | Version không hỗ trợ | Reject/fail closed |
| P-04 | Verifier quá dài | Reject trước parse tốn tài nguyên |
| P-05 | Memory/time cost vượt bounds | Reject trước allocation |
| P-06 | scrypt N/r/p không hợp lệ | Reject trước KDF |
| P-07 | bcrypt cost ngoài allowlist | Reject |
| P-08 | PBKDF2 PRF/iterations ngoài policy | Reject |
| P-09 | Salt/output length sai | Reject |
| P-10 | Integer overflow hoặc combination bất thường | Reject an toàn |

Không tự viết parser format cryptographic nếu thư viện cung cấp parser. Kiểm tra bounds sau parse nhưng trước khi gọi KDF; đồng thời giới hạn độ dài chuỗi trước parse.

## 15. Kiểm thử rate limit và concurrency

Mục tiêu là xác minh một request chưa xác thực không thể tạo số phép verify vượt capacity.

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| A-01 | Login trong quota | Được admission |
| A-02 | Vượt source quota | Throttle/challenge trước KDF |
| A-03 | Vượt principal quota | Progressive delay/challenge, không lockout vĩnh viễn |
| A-04 | Traffic phân tán | Global KDF cap vẫn giữ service ổn định |
| A-05 | Worker pool đầy | Không nhận thêm KDF ngoài cap |
| A-06 | Queue đầy | Reject sớm, không tăng queue vô hạn |
| A-07 | Worker ném exception | Permit được giải phóng trong finally |
| A-08 | Request bị cancel | Queue/permit được thu hồi an toàn |
| A-09 | Rate-limit backend lỗi | Emergency policy có bounds |
| A-10 | Dummy verify | Cũng đi qua admission/rate limit |
| A-11 | Burst mô phỏng DoS qua verify | Global KDF cap và bounded queue giữ invariants |

### 15.1. Test concurrency invariant

Trong test, ghi lại số KDF operation đồng thời cực đại. Assertion cần bảo đảm:

```text
observed_max_in_flight <= configured_max_in_flight
observed_queue_depth <= configured_max_queue
```

Đồng thời kiểm tra mọi code path release permit khi success, mismatch, exception, timeout và cancellation. Không chỉ test happy path.

## 16. Kiểm thử login behavior và thông tin lỗi

Public API nên tránh tiết lộ account existence. Internal event cần phân biệt mismatch với dependency/parser failure.

| Trường hợp | Public behavior | Internal outcome |
| --- | --- | --- |
| Account tồn tại, password sai | Generic authentication failure | mismatch |
| Account không tồn tại | Generic authentication failure | unknown_principal |
| Verifier malformed | Generic safe failure | invalid_verifier |
| Parameters vượt bounds | Generic safe failure | parameter_out_of_bounds |
| KMS unavailable | Safe service error theo API policy | pepper_unavailable |
| KDF runtime failure | Safe service error | kdf_runtime_error |
| Rate limit | Throttled response/Retry-After | throttled |
| Capacity exhausted | 429/503 theo API contract | capacity_rejected |

Không trả MATCH khi dependency lỗi. Không ghi password, verifier, pepper, reset token hoặc authorization header vào log.

## 17. Kiểm thử rehash và password reset race

### 17.1. Các ca bắt buộc

- Password đúng với legacy verifier tạo verifier mới theo current profile;
- Password sai không tạo verifier mới;
- Current verifier không bị rehash lặp lại;
- Rehash failure không ghi record một phần;
- CAS conflict không ghi đè password reset;
- Khi conflict, xác minh candidate với verifier mới nhất trước khi cấp session;
- Session gắn với credential version/session epoch;
- KMS outage không kích hoạt fallback bỏ pepper.

### 17.2. Kiểm tra log

Dùng caplog hoặc test logger để xác nhận log chỉ ghi event code, profile ID allowlisted và correlation ID phù hợp. Không đưa candidate password hoặc encoded verifier vào log để debug test.

## 18. Kiểm thử timing và constant-time comparison

Với Argon2id và bcrypt, ưu tiên API verify của thư viện. Với adapter scrypt/PBKDF2, so sánh derived bytes bằng `hmac.compare_digest`.

Không viết vòng lặp tự dừng ở byte đầu tiên khác nhau. Không tự so sánh chuỗi digest bằng toán tử bằng trong code xác minh custom nếu thư viện cung cấp API an toàn.

Timing test không chứng minh tuyệt đối không có side channel. Nó chỉ có thể phát hiện regression thô trong một môi trường cụ thể. Đánh giá timing cần:

- Tách account tồn tại/không tồn tại;
- Tách match/mismatch;
- Warm-up và đủ mẫu;
- Kiểm soát noise, CPU frequency và network;
- Báo median/quantile và độ bất định;
- Không đưa kết luận bảo mật mạnh từ một histogram nhỏ.

## 19. Báo cáo benchmark

Tạo một report cho mỗi profile/environment.

### 19.1. Template

| Trường | Giá trị |
| --- | --- |
| Run ID | |
| Commit/build | |
| Date/time UTC | |
| Host/CPU/RAM | |
| OS/kernel/container | |
| Python version | |
| KDF library versions | |
| Profile ID/version | |
| Parameters | |
| Input fixture class | Synthetic |
| Warm-up count | |
| Samples/batches | |
| Hash p50/p95/p99 | |
| Verify match p50/p95/p99 | |
| Verify mismatch p50/p95/p99 | |
| Throughput | |
| Peak RSS / CPU | |
| Concurrency / queue | |
| Error rate | |
| Test status | |
| Reviewer/owner | |

### 19.2. Bảng so sánh

| KDF/profile | Hash p50 | Verify p50 | Verify p95 | Verify p99 | Peak memory | Throughput | SLO |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Argon2id approved | | | | | | | |
| bcrypt approved | | | | | | | |
| scrypt approved | | | | | | | |
| PBKDF2 approved | | | | | | | |

Không điền số đo giả làm kết quả thực. Nếu dùng dữ liệu minh họa, ghi rõ synthetic/example và không dùng để phê duyệt production.

### 19.3. Kết luận phải trả lời

- Profile nào đạt security floor?
- Profile nào đạt login SLO ở tải mục tiêu?
- RAM/CPU nào là bottleneck?
- Có queue growth hoặc OOM không?
- Kết quả có lặp lại giữa các batch không?
- Sample size có đủ để diễn giải p99 không?
- Có regression giữa các library version không?
- Cần điều chỉnh worker cap/queue hay profile?
- Ai phê duyệt và khi nào cần benchmark lại?

## 20. Tình huống tích hợp: login service

Ghép các thành phần thành luồng:

1. Client gửi login qua TLS;
2. Gateway giới hạn request size và áp rate limit;
3. Auth service kiểm tra input;
4. Admission control cấp slot hoặc từ chối sớm;
5. Credential store trả verifier và credential version;
6. Parser kiểm tra format/algorithm/parameters;
7. PasswordService xác minh Argon2id;
8. Nếu MATCH và cần nâng cấp, rehash theo current profile với CAS;
9. Kiểm tra account/MFA policy;
10. Cấp session gắn credential version;
11. Ghi outcome/latency metrics không có secret.

Đo riêng lookup, admission wait, KDF verify, rehash, store write, MFA và session issue. Nếu chỉ đo end-to-end, khó xác định bottleneck.

## 21. Kế hoạch thực hiện theo milestone

| Milestone | Công việc | Bằng chứng hoàn thành |
| --- | --- | --- |
| M1 — Setup | Tạo project, virtualenv, pin dependencies | README và environment record |
| M2 — Password service | Argon2id hash/verify | Positive/negative tests |
| M3 — Salt/format | Xác minh salt độc lập và PHC format | Salt test, malformed verifier test |
| M4 — Migration | check_needs_rehash, CAS flow | Rehash và race tests |
| M5 — Benchmark | Adapters bốn KDF, hash/verify metrics | Raw/aggregate report |
| M6 — Capacity | Concurrency, queue và resource observation | Capacity report |
| M7 — Security tests | Bounds, rate limit, logs, timing behavior | Test report |
| M8 — Final review | Tổng hợp finding và profile decision | README/report/checklist |

## 22. Rubric đánh giá

| Hạng mục | Tỷ trọng | Tiêu chí |
| --- | ---: | --- |
| Password storage | 20% | Argon2id, salt tự sinh, không plaintext |
| Correctness tests | 15% | Match/mismatch, malformed, salt uniqueness |
| Migration | 15% | Rehash sau MATCH, CAS, reset race |
| Benchmark quality | 20% | Hash/verify tách biệt, quantile, reproducibility |
| Capacity/abuse controls | 15% | Concurrency, queue, parser bounds, rate limit |
| Evidence/report | 10% | Environment, profile, result, limitations |
| Secret hygiene | 5% | Không log/export password, verifier, pepper |

Điểm số không thay thế review security. Một lab nhanh nhưng dùng profile yếu hoặc log verifier không được xem là đạt.

## 23. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng SHA-256 đơn lẻ để lưu password | Offline guessing rẻ | Dùng password KDF |
| Tự sinh một salt cố định | Verifier có cùng salt | Dùng CSPRNG riêng mỗi lần |
| So sánh digest bằng vòng lặp tự viết | Timing leakage | Dùng verify API hoặc compare_digest |
| Benchmark hash nhưng gọi đó là verify latency | Sai workload | Đo hai thao tác riêng |
| Chỉ báo mean | Che tail latency | Báo p50/p95/p99 và sample size |
| So trực tiếp cost giữa KDF | Kết luận sai | So profile đã duyệt và tài nguyên đo được |
| Dùng test profile cho production | Bảo vệ yếu | Tách test config và production policy |
| Chạy benchmark trên production | Gây outage | Dùng staging có giới hạn |
| Tin parameters trong verifier | KDF resource exhaustion | Parser bounds trước KDF |
| Queue vô hạn | Memory/latency tăng | Queue bounded và admission |
| Rehash trước khi MATCH | Ghi verifier từ candidate sai | Rehash sau verify thành công |
| Update verifier không CAS | Ghi đè password reset | Credential version/CAS |
| Log encoded verifier | Hỗ trợ offline guessing | Redaction và synthetic fixtures |
| Không ghi library version | Không tái lập được | Lockfile và environment metadata |

## 24. Bàn giao dự án

README cần nêu:

- Cách cài dependencies và chạy tests;
- Cách nạp approved benchmark profiles;
- Cách chạy hash/verify benchmark trong staging;
- Hardware/runtime metadata;
- Kết quả và phương pháp thống kê;
- Security test results;
- Known limitations;
- Findings, owner và remediation;
- Người review và ngày review.

Không commit .env chứa secret, database dump, password thật, verifier production, KMS key hoặc benchmark output có dữ liệu nhạy cảm.

## 25. Câu hỏi tự đánh giá

1. Vì sao password verifier cần password KDF thay vì SHA-256 đơn lẻ?
2. Salt giải quyết vấn đề gì và vì sao không cần giữ bí mật?
3. Vì sao Argon2id và bcrypt không thể so trực tiếp số cost?
4. Hash latency và verify latency khác nhau thế nào?
5. Vì sao p99 cần sample size đủ lớn?
6. Tại sao phải warm-up và interleave benchmark batches?
7. Vì sao tracemalloc không phản ánh đầy đủ native memory của KDF?
8. Khi nào check_needs_rehash trả về true?
9. Vì sao rehash chỉ thực hiện sau password MATCH?
10. CAS ngăn tình huống nào khi password reset đồng thời?
11. Vì sao verifier parameters phải được validate trước khi chạy KDF?
12. Queue bounded bảo vệ service ra sao?
13. Dummy verification giảm account enumeration nhưng tạo thêm rủi ro nào?
14. Vì sao bcrypt cần xử lý rõ giới hạn 72 byte?
15. Khi KMS lỗi, vì sao không được fallback bỏ pepper?
16. Vì sao không đưa username hoặc raw IP vào metric labels?
17. Một benchmark đạt SLO nhưng profile dưới security floor có được chọn không?
18. Bằng chứng nào cần có trước khi đưa profile mới vào production?

## 26. Tiêu chí hoàn thành

Bạn hoàn thành dự án khi có thể tạo và xác minh password verifier Argon2id bằng API thư viện, chứng minh salt độc lập, xử lý password sai/malformed an toàn, nâng cấp verifier sau MATCH mà không ghi đè password reset đồng thời, benchmark được bốn KDF trên các profile đã duyệt, giải thích p50/p95/p99 và resource capacity, đồng thời có test cho parser bounds, rate limit, concurrency, queue và secret hygiene.

Kết quả benchmark phải gắn với hardware, runtime, library version, parameters, sample size và phương pháp đo. Kết luận phải phân biệt rõ số đo thực tế với ví dụ minh họa, nêu giới hạn và có reviewer. Chưa có các bằng chứng đó thì chưa thể dùng kết quả lab để phê duyệt cấu hình production.

### Tài liệu tham khảo

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password KDF, salt, pepper và work factor.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/): API hash, verify và rehash.
- [bcrypt Python package](https://pypi.org/project/bcrypt/): API bcrypt và input semantics.
- [Python hashlib documentation](https://docs.python.org/3/library/hashlib.html): scrypt và PBKDF2-HMAC.
- [Python hmac documentation](https://docs.python.org/3/library/hmac.html): compare_digest.
- [pytest documentation](https://docs.pytest.org/): fixture và test runner.
- [RFC 9106 — Argon2](https://www.rfc-editor.org/rfc/rfc9106): đặc tả Argon2.
- [RFC 7914 — scrypt](https://www.rfc-editor.org/rfc/rfc7914): đặc tả scrypt.
- [RFC 8018 — PKCS #5](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2.
