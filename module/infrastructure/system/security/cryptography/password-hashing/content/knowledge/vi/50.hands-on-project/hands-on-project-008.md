# Thiết kế migration rehash

Migration rehash là quá trình đưa các password verifier cũ lên thuật toán hoặc bộ tham số mới trong khi người dùng vẫn đăng nhập được. Đây là bài thực hành tổng hợp: người học thiết kế cách nhận diện verifier legacy, xác minh đúng định dạng cũ, tạo verifier mới sau khi xác minh thành công, cập nhật dữ liệu an toàn trước các thao tác đồng thời và theo dõi quá trình chuyển đổi đến khi có thể loại bỏ profile cũ.

Mục tiêu của project là xây dựng một kế hoạch migration có thể triển khai và kiểm chứng. Thiết kế phải bảo vệ khả năng chống dò đoán ngoại tuyến, duy trì luồng đăng nhập, giới hạn tài nguyên KDF và tránh làm thay đổi mật khẩu mà người dùng đã chọn.

## 1. Mục tiêu và sản phẩm bàn giao

Sau project, bạn cần có thể:

- Kiểm kê verifier theo thuật toán, phiên bản và bộ tham số mà không xuất dữ liệu bí mật.
- Thiết kế registry để xác minh nhiều định dạng verifier trong giai đoạn chuyển đổi.
- Chỉ tạo verifier mới bằng profile mục tiêu đã được phê duyệt.
- Thực hiện rehash sau khi xác minh mật khẩu thành công.
- Bảo vệ cập nhật verifier trước race condition với đổi mật khẩu, reset mật khẩu và đăng nhập đồng thời.
- Xử lý tài khoản không hoạt động, verifier hỏng và các trường hợp đầu vào legacy đặc biệt.
- Theo dõi tiến độ, lỗi, chi phí KDF và tác động đến login SLO.
- Rollout theo giai đoạn, có tiêu chí dừng, phục hồi và loại bỏ verifier cũ.

Sản phẩm bàn giao của project gồm:

1. Tài liệu inventory và threat model.
2. Thiết kế verifier format và algorithm registry.
3. Sơ đồ luồng đăng nhập, rehash và cập nhật đồng thời.
4. Migration plan gồm cohort, rollout gates, rollback và xử lý tài khoản dormant.
5. Test matrix với kết quả kiểm chứng.
6. Dashboard/metric specification và báo cáo hoàn tất migration.

Các giá trị tài khoản, tỷ lệ, profile và số liệu trong bài là dữ liệu giả định cho môi trường lab. Khi triển khai thật, thay bằng baseline bảo mật, benchmark, thư viện và yêu cầu vận hành đã được tổ chức phê duyệt.

## 2. Bối cảnh lab

Bạn được giao nâng cấp dịch vụ đăng nhập của một ứng dụng có 500.000 tài khoản. Dịch vụ đã tồn tại nhiều năm và hiện có bốn nhóm verifier:

| Cohort giả định | Số tài khoản | Verifier hiện tại | Trạng thái |
|---|---:|---|---|
| Nhóm A | 350.000 | Argon2id với profile cũ | Cần đánh giá tham số |
| Nhóm B | 100.000 | bcrypt | Legacy |
| Nhóm C | 30.000 | PBKDF2 | Legacy |
| Nhóm D | 20.000 | scrypt | Legacy |
| Tổng | 500.000 | Nhiều profile | Cần migration có kiểm soát |

Nhóm bảo mật đã phê duyệt một profile Argon2id mục tiêu mới dựa trên baseline hiện hành và benchmark trên phần cứng production. Tham số cụ thể được quản lý trong cấu hình versioned của dịch vụ; project không tự đặt một con số chung cho mọi hệ thống.

Dịch vụ cần tiếp tục xác minh verifier cũ trong thời gian chuyển đổi. Mọi mật khẩu mới, mật khẩu được reset và verifier được nâng cấp phải dùng profile mục tiêu. Không được lưu mật khẩu dạng rõ hoặc chuyển đổi bằng cách băm lại chuỗi verifier cũ.

### Ràng buộc

- Mật khẩu đi qua HTTPS và chỉ tồn tại dạng rõ trong bộ nhớ trong thời gian xử lý cần thiết.
- Mỗi verifier có salt ngẫu nhiên riêng được tạo bởi CSPRNG.
- Nếu có pepper, khóa nằm trong KMS/HSM; database chỉ lưu metadata nhận diện phiên bản khóa.
- Verifier format được xem là dữ liệu đầu vào không đáng tin cậy: thuật toán phải nằm trong allowlist và tham số phải bị giới hạn.
- Người dùng không phải đổi mật khẩu chỉ vì hệ thống tăng tham số, nếu có thể xác minh thành công và rehash an toàn.
- Người dùng không đăng nhập trong thời gian migration phải có chính sách xử lý riêng.
- Log và metric không được chứa mật khẩu, verifier đầy đủ, salt, pepper hay token.

## 3. Xác định chiến lược migration

Có hai cách thường được cân nhắc, nhưng chúng không tương đương.

**Rehash-on-login** tận dụng mật khẩu dạng rõ mà người dùng vừa gửi sau khi xác minh thành công. Dịch vụ tạo verifier mới và thay thế verifier cũ. Cách này ít gây gián đoạn, nhưng tốc độ migration phụ thuộc vào tần suất đăng nhập.

**Password reset có mục tiêu** yêu cầu người dùng thiết lập mật khẩu mới. Cách này phù hợp với tài khoản không đăng nhập, verifier không thể xác minh an toàn, hoặc khi có rủi ro buộc phải thay đổi thông tin xác thực. Cần có recovery flow và xác minh danh tính phù hợp.

Không thể nâng cấp hàng loạt verifier offline chỉ bằng dữ liệu trong database. Verifier là kết quả một chiều; không thể lấy lại mật khẩu ban đầu để tạo hash theo thuật toán mới. Băm chuỗi verifier cũ bằng Argon2id sẽ tạo một giao thức xác minh khác và không tương đương với việc băm mật khẩu người dùng.

Với lab này, chọn chiến lược kết hợp:

- Rehash-on-login cho tài khoản có verifier hợp lệ và xác minh thành công.
- Password reset có mục tiêu cho tài khoản dormant đến hạn loại bỏ profile cũ, verifier hỏng hoặc trường hợp không thể bảo toàn ngữ nghĩa mật khẩu lịch sử.
- Password mới trong đăng ký, đổi mật khẩu và reset luôn dùng profile mục tiêu.
- Chỉ cho phép xác minh các profile legacy trong thời hạn migration được phê duyệt.

## 4. Thiết kế trạng thái verifier

Không cần lưu một trạng thái tĩnh nếu có thể suy ra từ thuật toán và tham số trong verifier, nhưng inventory nên phân loại được các nhóm vận hành:

| Trạng thái quản lý | Điều kiện | Hành động |
|---|---|---|
| CURRENT | Thuật toán, phiên bản và tham số đạt policy hiện tại | Tiếp tục xác minh; không cần rehash |
| UPGRADE_REQUIRED | Verifier hợp lệ nhưng profile yếu/cũ hơn profile mục tiêu | Rehash sau khi xác minh thành công |
| LEGACY_VERIFY_ONLY | Profile cũ được cho phép xác minh tạm thời | Không tạo verifier mới theo profile này |
| RESET_REQUIRED | Không thể xác minh hoặc không thể chuyển đổi mà vẫn giữ đúng ngữ nghĩa | Yêu cầu reset an toàn |
| INVALID | Format hỏng, thuật toán không cho phép hoặc tham số ngoài giới hạn | Từ chối theo quy trình lỗi và cảnh báo vận hành |
| RETIRED | Profile đã bị loại khỏi khả năng xác minh | Từ chối verifier cũ; chuyển sang recovery theo policy |

Trạng thái CURRENT/UPGRADE_REQUIRED có thể được tính từ `needs_rehash` hoặc policy registry. Các trạng thái RESET_REQUIRED và RETIRED có thể cần được quản lý trong inventory/work queue. Không để client tự chọn trạng thái hoặc thuật toán.

### Định dạng verifier

Dùng định dạng tự mô tả có version, chẳng hạn PHC string cho các thuật toán tương thích. Dữ liệu thường chứa tên thuật toán, phiên bản, tham số, salt và digest. bcrypt có định dạng riêng; adapter phải nhận diện chính xác biến thể và cost.

Ví dụ minh họa dưới đây không phải verifier thật:

```text
$argon2id$v=19$m=<approved-memory>,t=<approved-time>,p=<approved-parallelism>$<salt>$<digest>
$2b$<approved-cost>$<bcrypt-salt-and-digest>
pbkdf2-sha256$<approved-iterations>$<salt>$<digest>
```

Parser phải:

- Chỉ chấp nhận thuật toán và phiên bản nằm trong allowlist.
- Kiểm tra cú pháp, độ dài trường, encoding và kích thước salt/digest.
- Giới hạn memory/time/parallelism hoặc iteration trước khi gọi thư viện.
- Từ chối tham số cực lớn, âm, tràn số hoặc định dạng không nhận diện.
- Trả lỗi nội bộ có phân loại, không phản chiếu chi tiết verifier cho người dùng.
- Không tự động fallback thử nhiều thuật toán nếu metadata không hợp lệ.

Một bản ghi trong database có thể bị hỏng hoặc bị sửa. Nếu parser tin mọi tham số được lưu, kẻ tấn công có thể khiến endpoint login cấp phát quá nhiều RAM hoặc CPU.

## 5. Schema dữ liệu và versioning

Một schema đơn giản có thể lưu verifier và hai loại version khác nhau:

```sql
CREATE TABLE account_credentials (
    account_id          BIGINT PRIMARY KEY,
    password_verifier   TEXT NOT NULL,
    hash_revision       BIGINT NOT NULL DEFAULT 1,
    credential_version  BIGINT NOT NULL DEFAULT 1,
    password_changed_at TIMESTAMP NOT NULL,
    rehashed_at         TIMESTAMP NULL,
    updated_at          TIMESTAMP NOT NULL
);
```

Ý nghĩa:

- `password_verifier`: verifier có metadata thuật toán, tham số, salt và digest theo format đã chọn.
- `hash_revision`: tăng khi representation của verifier thay đổi do rehash.
- `credential_version`: tăng khi người dùng đổi/reset mật khẩu hoặc khi policy yêu cầu vô hiệu hóa credential/session liên quan.
- `password_changed_at`: thời điểm mật khẩu thực sự được thay đổi.
- `rehashed_at`: thời điểm verifier được nâng cấp; không được hiểu nhầm là thời điểm người dùng đổi mật khẩu.
- `updated_at`: thời điểm bản ghi được cập nhật.

Tách `hash_revision` khỏi `credential_version` giúp rehash không vô tình thu hồi toàn bộ session. Nếu hệ thống dùng `credential_version` trong access token hoặc session validation, chỉ tăng giá trị này khi credential thay đổi hoặc có quyết định thu hồi theo policy. Rehash chỉ cập nhật `hash_revision`.

Nếu schema hiện có dùng một version field duy nhất, cần đánh giá tác động tới session trước khi tái sử dụng nó. Không thay đổi ngữ nghĩa version mà không kiểm tra các consumer đang dựa vào trường đó.

## 6. Luồng xác minh và rehash

Luồng cần phân biệt xác minh mật khẩu, nâng cấp verifier và phát hành session. Một lần đăng nhập sai tuyệt đối không được kích hoạt rehash.

```mermaid
flowchart TD
    A[Nhận username và password qua HTTPS] --> B[Tra cứu credential]
    B --> C{Có tài khoản?}
    C -- Không --> D[Dummy verify theo policy]
    D --> X[Trả lỗi chung]
    C -- Có --> E[Parse verifier có giới hạn]
    E --> F{Profile được phép verify?}
    F -- Không --> R[Đánh dấu lỗi/RESET_REQUIRED]
    R --> X
    F -- Có --> G[Verify bằng adapter đúng thuật toán]
    G --> H{Mật khẩu đúng?}
    H -- Không --> X
    H -- Có --> I{Needs rehash?}
    I -- Không --> N[Kiểm tra credential_version]
    I -- Có --> J[Tạo verifier mới bằng profile mục tiêu]
    J --> K[CAS theo credential_version và hash_revision]
    K --> L{Cập nhật thành công?}
    L -- Có --> N
    L -- Không --> M[Đọc lại version và xử lý race]
    M --> N
    N --> O{Credential version còn nguyên?}
    O -- Không --> X
    O -- Có --> P[Áp dụng MFA/risk policy và phát hành session]
```

### Các nguyên tắc bắt buộc

1. Đọc verifier và version trước khi verify.
2. Parse verifier và kiểm tra giới hạn tài nguyên.
3. Chọn adapter theo metadata đã xác thực; không tự suy đoán dựa vào độ dài chuỗi.
4. Verify bằng chính sách xử lý đầu vào tương thích với verifier cũ.
5. Chỉ khi verify thành công mới đánh giá `needs_rehash`.
6. Tạo verifier mới từ mật khẩu người dùng vừa cung cấp, dùng salt mới.
7. Cập nhật bằng compare-and-swap hoặc transaction tương đương.
8. Xác nhận credential version chưa thay đổi trước khi phát hành session.
9. Áp dụng MFA/risk policy và logging an toàn như luồng đăng nhập bình thường.

Nếu account không tồn tại, dùng phản hồi chung và biện pháp dummy verify được hiệu chỉnh để giảm account enumeration. Dummy verify cũng tiêu thụ KDF capacity, vì vậy phải tính vào admission control và benchmark.

## 7. Pseudocode cho service

Ví dụ sau mô tả logic service độc lập với framework. Các hàm database và KDF là interface giả định; cần thay bằng thư viện đã được kiểm duyệt và adapter đang dùng trong hệ thống.

```python
def authenticate(account_name, password):
    row = credentials.find_by_account_name(account_name)

    if row is None:
        kdf_registry.dummy_verify(password)
        return generic_login_failure()

    parsed = verifier_parser.parse_with_limits(row.password_verifier)
    if not parsed.allowed:
        security_events.record("credential_verifier_invalid")
        return generic_login_failure()

    adapter = kdf_registry.adapter_for(parsed.algorithm, parsed.version)
    if adapter is None:
        security_events.record("credential_profile_not_allowed")
        return generic_login_failure()

    verified = adapter.verify(parsed, password)
    if not verified:
        return generic_login_failure()

    # Password has now been verified. Only now may rehash be considered.
    if policy.needs_rehash(parsed):
        replacement = target_hasher.hash(password)  # fresh random salt

        updated = credentials.compare_and_swap_hash(
            account_id=row.account_id,
            expected_credential_version=row.credential_version,
            expected_hash_revision=row.hash_revision,
            new_verifier=replacement,
        )

        if not updated:
            latest = credentials.find_by_id(row.account_id)

            # A concurrent rehash may have changed only hash_revision.
            # A password reset/change must invalidate this login attempt.
            if latest is None:
                return generic_login_failure()

            if latest.credential_version != row.credential_version:
                return generic_login_failure()

            # If another login already rehashed, continue only after
            # confirming the credential version is unchanged.
            security_events.record("rehash_race_observed")

    if not credentials.credential_version_matches(
        row.account_id, row.credential_version
    ):
        return generic_login_failure()

    risk_result = risk_engine.evaluate(row.account_id)
    return complete_login_with_mfa_policy(row.account_id, risk_result)
```

Pseudocode này không phải mã triển khai hoàn chỉnh. Trong production, việc kiểm tra version và tạo session cần được thiết kế cùng transaction/session store để không có khoảng đua giữa lần kiểm tra cuối và phát hành session. Nếu hệ thống không thể bảo đảm điều đó, phải định nghĩa rõ giới hạn chấp nhận và cơ chế thu hồi session ngay sau password change.

Không giữ password trong object dùng chung, cache, queue hoặc log. Giải phóng/giảm thời gian tồn tại của buffer theo khả năng của runtime và thư viện; không tuyên bố rằng ngôn ngữ có garbage collection bảo đảm xóa sạch mọi bản sao trong bộ nhớ.

## 8. Compare-and-swap và xử lý race condition

Race condition quan trọng nhất xảy ra khi hai thao tác cùng thay đổi credential:

- Request A đọc bcrypt verifier và bắt đầu verify.
- Request B reset mật khẩu, ghi verifier mới và tăng `credential_version`.
- Request A xác minh xong rồi tạo Argon2id verifier từ mật khẩu cũ.
- Nếu A ghi đè vô điều kiện, password reset của B bị mất.

Cần dùng optimistic concurrency. Ví dụ cập nhật verifier:

```sql
UPDATE account_credentials
SET password_verifier = :new_verifier,
    hash_revision = hash_revision + 1,
    rehashed_at = CURRENT_TIMESTAMP,
    updated_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND credential_version = :expected_credential_version
  AND hash_revision = :expected_hash_revision;
```

Nếu số dòng cập nhật là 1, rehash thành công. Nếu là 0, một thao tác khác đã thay đổi bản ghi hoặc version. Không retry bằng cách ghi đè. Đọc lại bản ghi và phân biệt:

- `credential_version` đổi: mật khẩu đã đổi/reset hoặc credential bị thu hồi; request đăng nhập cũ phải bị từ chối.
- Chỉ `hash_revision` đổi: một request khác có thể đã rehash cùng verifier; xác minh trạng thái mới và tiếp tục theo quy tắc an toàn.
- Bản ghi không còn tồn tại hoặc bị khóa: xử lý như login failure hoặc trạng thái tài khoản không cho phép.

Luồng password change/reset phải cập nhật verifier và tăng `credential_version` trong cùng transaction. Session validation phải so sánh version theo chính sách để các session cũ bị vô hiệu hóa khi cần.

## 9. Những trường hợp legacy cần xử lý riêng

### Bcrypt và giới hạn đầu vào

Nhiều triển khai bcrypt chỉ xử lý tối đa 72 byte đầu vào. Hành vi với phần vượt giới hạn phụ thuộc thư viện và phiên bản: có thư viện từ chối, có thư viện cắt bớt. Inventory phải xác định chính xác semantics lịch sử.

Nếu verifier cũ được tạo bằng cách cắt input ở 72 byte, một lần verify thành công không chứng minh phần sau byte thứ 72 là đúng. Không tự động rehash toàn bộ chuỗi mà người dùng vừa gửi sang Argon2id, vì phần hậu tố có thể chưa từng được xác thực. Đưa trường hợp này vào RESET_REQUIRED hoặc yêu cầu người dùng thiết lập mật khẩu mới qua quy trình xác minh danh tính an toàn.

### Unicode và normalization

Verifier cũ phải được xác minh với cùng encoding và normalization semantics đã dùng khi tạo nó. Không thay đổi trim, case folding, Unicode normalization hoặc cách đếm byte giữa chừng. Nếu không thể tái tạo semantics lịch sử, yêu cầu reset có kiểm soát thay vì âm thầm biến đổi mật khẩu.

### PBKDF2 và profile cũ

Đảm bảo adapter nhận đúng PRF, iteration count và output length được lưu. Tham số từ verifier cần được giới hạn trước khi chạy. Sau khi verify thành công, có thể tạo verifier Argon2id mục tiêu. Không suy ra rằng một số vòng lặp cụ thể tương đương với cost của Argon2id hoặc bcrypt.

### scrypt và giới hạn bộ nhớ

Với scrypt, adapter cần đọc đúng N, r, p và giới hạn bộ nhớ mà thư viện hỗ trợ. Kiểm tra N có dạng hợp lệ theo yêu cầu thuật toán, tránh tràn số khi tính chi phí và áp giới hạn bộ nhớ trước khi cấp phát. Không cho phép tham số tùy ý trong verifier quyết định mức RAM tối đa của worker đăng nhập.

### Pepper và key rotation

Nếu verifier cũ dùng pepper, dịch vụ phải có khả năng truy cập đúng phiên bản khóa để verify. Metadata chỉ lưu key identifier/version; khóa thực tế ở KMS/HSM. Rehash sang profile mới cần dùng quy trình pepper hiện hành đã phê duyệt. Nếu khóa cũ không còn truy cập được, không thể giả định verifier có thể xác minh; chuyển tài khoản sang recovery/reset theo incident hoặc key recovery policy.

### Verifier lỗi hoặc không nhận diện

Không thử lần lượt mọi thuật toán với cùng chuỗi. Từ chối format ngoài allowlist, ghi sự kiện không nhạy cảm, đưa bản ghi vào work queue điều tra và áp dụng recovery theo policy. Phân biệt lỗi dữ liệu với lỗi KMS hoặc lỗi thư viện để tránh reset người dùng hàng loạt khi sự cố phụ thuộc hạ tầng.

## 10. Inventory và migration work queue

Trước rollout, tạo snapshot inventory với thời điểm, nguồn dữ liệu và cohort. Không xuất verifier đầy đủ. Có thể tổng hợp theo profile:

| Profile | Số tài khoản ban đầu | Trạng thái mục tiêu |
|---|---:|---|
| Argon2id legacy | 350.000 | Rehash nếu tham số chưa đạt |
| bcrypt | 100.000 | Verify-only, rehash khi login thành công |
| PBKDF2 | 30.000 | Verify-only, rehash khi login thành công |
| scrypt | 20.000 | Verify-only, rehash khi login thành công |
| Argon2id target | 0 | Profile mới |
| Invalid/unknown | Đếm qua validation job | Điều tra hoặc reset theo policy |

Work queue chỉ nên lưu account reference giả danh, lý do, trạng thái, thời điểm và owner. Không lưu mật khẩu, verifier hoặc token reset. Phân quyền queue và audit truy cập vì ngay cả account reference cũng có thể là dữ liệu nhạy cảm.

Một tài khoản có thể thay đổi cohort khi được reset hoặc rehash. Snapshot ban đầu cần bất biến để tính tiến độ so với mẫu số cố định; inventory hiện tại cần phản ánh trạng thái mới nhất. Báo cáo cả hai để tránh mẫu số thay đổi khiến tỷ lệ migration gây hiểu nhầm.

## 11. Các bước triển khai project

### Bước A — Khảo sát và chốt baseline

- Thu thập inventory theo thuật toán, phiên bản và tham số.
- Xác minh thư viện, runtime, định dạng và hành vi input lịch sử.
- Xác định profile mục tiêu từ baseline bảo mật đã phê duyệt.
- Benchmark hash và verify trên phần cứng production tương đương.
- Ước lượng RAM/CPU ở tải đỉnh, concurrency, queue và dummy verify.
- Chốt thời hạn legacy verify-only và điều kiện reset.

**Đầu ra:** inventory snapshot, profile registry draft, threat model và capacity report.

### Bước B — Xây adapter xác minh

- Viết adapter riêng cho Argon2id, bcrypt, scrypt và PBKDF2.
- Kiểm thử positive/negative verification bằng fixture tổng hợp.
- Parse format với allowlist và giới hạn tài nguyên.
- Bảo đảm mỗi adapter giữ đúng semantics input lịch sử.
- Thêm kiểm thử verifier hỏng, thuật toán lạ và tham số quá lớn.
- Định nghĩa sự kiện audit không chứa secret.

**Đầu ra:** verifier adapter, parser tests và tài liệu compatibility.

### Bước C — Tạo mới theo profile mục tiêu

- Chuyển đăng ký, đổi mật khẩu và reset sang profile Argon2id mục tiêu.
- Sinh salt mới bằng CSPRNG cho từng verifier.
- Ghi metadata version để nhận diện profile.
- Giữ khả năng verify legacy theo allowlist trong giai đoạn migration.
- Thêm test bảo đảm không có code path tạo verifier legacy mới.

**Đầu ra:** write path mới và test xác nhận không phát sinh verifier cũ.

### Bước D — Thêm rehash-on-login

- Gọi `needs_rehash` sau khi verify thành công.
- Tạo verifier mới từ password vừa xác minh.
- Cập nhật bằng CAS với `credential_version` và `hash_revision`.
- Xử lý conflict, password reset đồng thời và hai login cùng rehash.
- Kiểm tra version trước khi phát hành session.
- Ghi metric kết quả và latency rehash riêng.

**Đầu ra:** login flow mới, concurrency tests và telemetry.

### Bước E — Rollout theo giai đoạn

- Bật ở staging với dữ liệu tổng hợp.
- Chạy canary trên nhóm nội bộ và cohort nhỏ.
- Tăng dần tỷ lệ sau khi các gate đạt.
- Theo dõi login success, KDF p95/p99, CPU/RAM, queue, timeout và rehash outcomes.
- Dừng rollout khi lỗi xác minh, latency hoặc memory pressure vượt ngưỡng đã phê duyệt.
- Duy trì verify-only cho legacy profiles còn được phép.

**Đầu ra:** rollout report và quyết định tiếp tục/dừng theo từng giai đoạn.

### Bước F — Xử lý cohort còn lại và đóng migration

- Xác định số tài khoản dormant theo snapshot và thời gian không hoạt động.
- Thông báo và yêu cầu reset theo thời hạn đã phê duyệt.
- Xử lý verifier invalid/unknown bằng recovery flow.
- Đối chiếu inventory và event stream để xác nhận tiến độ.
- Loại profile cũ khỏi allowlist verify sau khi đạt tiêu chí retire.
- Lưu evidence và đóng các action item.

**Đầu ra:** migration closure report và danh sách ngoại lệ còn hiệu lực.

## 12. SQL kiểm tra tiến độ

Giả sử hệ thống có bảng inventory tổng hợp `credential_inventory_snapshot` với các trường profile, trạng thái và thời điểm chụp. Truy vấn sau minh họa cách tính số lượng theo profile, không truy xuất verifier:

```sql
SELECT
    snapshot_id,
    verifier_profile,
    migration_state,
    COUNT(*) AS account_count
FROM credential_inventory_snapshot
WHERE snapshot_id = :baseline_snapshot
GROUP BY snapshot_id, verifier_profile, migration_state
ORDER BY verifier_profile, migration_state;
```

Để tính tỷ lệ đã nâng cấp trong cohort ban đầu, cần xác định tập tài khoản đủ điều kiện tại thời điểm bắt đầu và đối chiếu với trạng thái hiện tại:

```sql
SELECT
    COUNT(*) AS baseline_eligible,
    SUM(CASE WHEN current_state = 'CURRENT' THEN 1 ELSE 0 END)
        AS upgraded_accounts,
    100.0 * SUM(CASE WHEN current_state = 'CURRENT' THEN 1 ELSE 0 END)
        / NULLIF(COUNT(*), 0) AS upgraded_percent
FROM migration_cohort_status
WHERE baseline_snapshot = :baseline_snapshot
  AND eligible_at_start = TRUE;
```

Đây là schema minh họa. Nếu tài khoản bị xóa, hợp nhất hoặc vô hiệu hóa trong kỳ, định nghĩa denominator cần nêu rõ cách xử lý. Báo cáo riêng số tài khoản đã xóa/đóng và số tài khoản reset bắt buộc để không làm đẹp tỷ lệ migration bằng cách âm thầm bỏ cohort khó xử lý.

## 13. Metrics và cảnh báo

Nên phân biệt số lần thử, số tài khoản và số verifier. Một tài khoản có thể đăng nhập nhiều lần và tạo nhiều event; số event không phải số tài khoản đã nâng cấp.

| Metric | Ý nghĩa |
|---|---|
| `password_verify_total{profile,outcome}` | Số lần verify theo profile và kết quả |
| `password_rehash_total{from_profile,to_profile,outcome}` | Số lần rehash thành công, thất bại hoặc conflict |
| `password_rehash_duration_seconds` | Thời gian tạo và lưu verifier mới |
| `password_verifier_profile_accounts` | Số tài khoản theo profile trong snapshot/inventory |
| `password_legacy_accounts_remaining` | Số tài khoản còn profile legacy |
| `password_reset_required_accounts` | Số tài khoản cần reset theo policy |
| `auth_kdf_queue_wait_seconds` | Thời gian chờ admission/worker |
| `auth_kdf_verify_duration_seconds` | Thời gian verify KDF |
| `auth_login_failure_total{reason_class}` | Lỗi đăng nhập theo nhóm lý do an toàn |

Không thêm account ID, email, IP, salt, verifier hoặc token vào metric label. Những giá trị có cardinality cao chỉ được xử lý trong log điều tra có phân quyền và retention phù hợp; ưu tiên định danh giả danh.

Cảnh báo nên tập trung vào:

- Tỷ lệ verify error tăng sau rollout.
- p95/p99 KDF hoặc queue wait vượt SLO.
- CPU/RAM pressure và số lần admission reject tăng.
- Rehash conflict hoặc failure vượt baseline.
- Legacy cohort không giảm theo xu hướng dự kiến.
- Parser reject tăng đột biến hoặc xuất hiện profile không nhận diện.
- Tài khoản RESET_REQUIRED tồn đọng quá thời hạn.

## 14. Test matrix

Dùng fixture password giả, salt ngẫu nhiên và verifier tổng hợp. Không dùng mật khẩu khách hàng thật hoặc dump production.

| ID | Trường hợp | Kết quả mong đợi |
|---|---|---|
| RM-01 | Verify Argon2id target đúng password | Thành công, không rehash |
| RM-02 | Verify Argon2id legacy đúng password | Thành công và rehash nếu policy yêu cầu |
| RM-03 | Verify bcrypt đúng password | Thành công, tạo Argon2id sau verify |
| RM-04 | Verify PBKDF2 đúng password | Thành công, tạo Argon2id sau verify |
| RM-05 | Sai password với verifier legacy | Thất bại, không thay verifier |
| RM-06 | Username không tồn tại | Phản hồi chung, dummy work có giới hạn |
| RM-07 | Verifier có thuật toán không allowlist | Từ chối an toàn, ghi event |
| RM-08 | Verifier có tham số memory/iteration quá lớn | Parser từ chối trước khi cấp phát KDF |
| RM-09 | Verifier format hỏng | Không fallback thử nhiều thuật toán |
| RM-10 | Salt mới cho mỗi lần tạo verifier | Không tái sử dụng salt |
| RM-11 | Hai login cùng rehash | Một CAS thắng; request còn lại xử lý conflict an toàn |
| RM-12 | Reset password xảy ra giữa verify và CAS | Rehash cũ không ghi đè password mới |
| RM-13 | Password change xảy ra trước session issue | Credential version mismatch làm login cũ bị từ chối |
| RM-14 | Password dài hơn 72 byte với bcrypt legacy truncate | Không tự động rehash chuỗi chưa được xác minh đầy đủ; chuyển reset |
| RM-15 | Unicode password với legacy normalization | Verify giữ đúng semantics lịch sử |
| RM-16 | KMS không truy cập được khi verifier dùng pepper | Lỗi được phân loại; không fallback lộ secret |
| RM-17 | Rehash write thất bại sau verify | Không làm login thành công phụ thuộc vào ghi hash nếu policy cho phép; metric/alert được ghi và retry theo quy tắc |
| RM-18 | Log login success/failure | Không có password, verifier, salt, pepper hoặc token |
| RM-19 | Legacy profile đã retired | Không còn verify; recovery/reset theo policy |
| RM-20 | Rollback application version | Bản ứng dụng rollback vẫn hiểu verifier đã được tạo trong rollout hoặc có kế hoạch tương thích |
| RM-21 | Verify scrypt legacy với N/r/p và memory limit hợp lệ | Thành công theo adapter; tham số vượt giới hạn bị từ chối trước khi cấp phát |

Đối với RM-17, quyết định có tiếp tục cấp session khi rehash write lỗi phải được xác định trong policy. Thông thường, nếu password đã verify thành công và credential version vẫn nguyên vẹn, có thể cho đăng nhập tiếp tục trong khi ghi nhận lỗi nâng cấp; nếu lỗi liên quan đến tính toàn vẹn hoặc không thể xác nhận trạng thái credential, phải từ chối theo thiết kế an toàn. Không để một lỗi ghi rehash tạo ra vòng lặp retry KDF không giới hạn.

## 15. Kế hoạch rollout, stop và rollback

Mỗi giai đoạn cần có người chịu trách nhiệm, thời lượng quan sát và ngưỡng quyết định.

| Giai đoạn | Phạm vi | Điều kiện tiếp tục |
|---|---|---|
| Lab | Fixture tổng hợp | Adapter, parser, CAS và test matrix đạt |
| Staging | Dữ liệu giả lập tải production | KDF latency, memory và login behavior đạt mục tiêu |
| Internal | Tài khoản nhân viên thử nghiệm | Không có lỗi nghiêm trọng, hỗ trợ reset hoạt động |
| Canary | Cohort nhỏ được kiểm soát | Error rate, p95/p99, queue và rehash success ổn định |
| Progressive | Tăng dần cohort | Không có regression hoặc false positive không xử lý được |
| General | Toàn bộ luồng tạo verifier mới | Mọi instance dùng target profile; legacy chỉ verify trong thời hạn |

### Điều kiện dừng

Dừng tăng tỷ lệ rollout nếu:

- Login success rate giảm bất thường so với baseline.
- KDF latency hoặc queue wait vượt ngưỡng.
- Memory pressure, OOM hoặc timeout tăng.
- Parser reject tăng bất thường do format không tương thích.
- CAS conflict tăng mạnh hoặc phát hiện ghi đè credential.
- KMS/pepper dependency không ổn định.
- Hỗ trợ người dùng không xử lý được reset hoặc login failure.

### Rollback

Rollback ứng dụng phải giữ khả năng xác minh các verifier đã tạo. Trước rollout, xác nhận phiên bản cũ có thể parse/verify target format hoặc có kế hoạch triển khai tương thích. Không khôi phục backup cũ đè lên verifier mới nếu sẽ làm mất password change/reset sau thời điểm backup.

Có thể dừng tạo verifier mới trong khi giữ verify cho profile target nếu profile đó vẫn an toàn. Nếu target profile bị phát hiện có vấn đề bảo mật, quyết định chuyển sang profile an toàn khác cần được phê duyệt khẩn cấp; không tự động quay lại profile yếu đã bị retire.

## 16. Xử lý tài khoản dormant

Rehash-on-login không chạm đến tài khoản không đăng nhập. Đặt chính sách cụ thể theo rủi ro và vòng đời:

- Giữ verify legacy trong một khoảng thời gian có giới hạn nếu profile còn được chấp nhận.
- Gửi thông báo qua kênh đã xác minh trước thời điểm retire.
- Khi người dùng đăng nhập lại sau thời hạn, yêu cầu reset bằng recovery flow an toàn nếu verifier cũ đã bị retire.
- Với tài khoản có rủi ro compromise, áp dụng reset có mục tiêu sớm hơn.
- Với tài khoản đóng hoặc hết vòng đời, xóa/vô hiệu hóa theo chính sách retention và privacy.
- Theo dõi tỷ lệ thông báo thất bại, reset completion và support request.

Không ép reset mọi tài khoản chỉ vì migration chậm nếu chưa có đánh giá tác động. Đồng thời, không kéo dài legacy verify vô thời hạn mà không có người phê duyệt rủi ro.

## 17. Tiêu chí nghiệm thu

Project được xem là đạt về mặt kỹ thuật khi có bằng chứng cho tất cả điều kiện sau:

- [ ] Inventory ban đầu có snapshot ID, thời điểm và số lượng theo profile.
- [ ] Profile mục tiêu có nguồn phê duyệt và benchmark trên môi trường đại diện.
- [ ] Verifier parser có allowlist và giới hạn tài nguyên.
- [ ] Adapter verify được tất cả profile legacy còn được phép.
- [ ] Đăng ký, đổi mật khẩu và reset tạo verifier target.
- [ ] Rehash chỉ diễn ra sau verify thành công.
- [ ] Mỗi verifier mới có salt mới được sinh bằng CSPRNG.
- [ ] CAS bảo vệ rehash khỏi reset/password change đồng thời.
- [ ] Credential version được kiểm tra trước khi phát hành session.
- [ ] Bcrypt 72-byte semantics và Unicode legacy đã có quyết định tương thích.
- [ ] Không có mật khẩu, verifier đầy đủ, salt, pepper hoặc token trong log/metric.
- [ ] Dashboard theo dõi profile, rehash, lỗi, latency, queue và legacy backlog.
- [ ] Rollout gates, stop conditions và rollback đã được diễn tập.
- [ ] Dormant accounts và invalid verifiers có recovery plan.
- [ ] Legacy profile có tiêu chí retire, deadline, owner và bằng chứng xác nhận.
- [ ] Migration closure report đối chiếu snapshot ban đầu với trạng thái cuối.

## 18. Mẫu báo cáo migration

Dùng mẫu này để bàn giao kết quả cho nhóm bảo mật và vận hành:

```text
Project:
Service:
Baseline snapshot ID:
Target policy/profile version:
Review/approval reference:
Migration start/end:

Initial inventory:
- Argon2id legacy:
- bcrypt:
- scrypt:
- PBKDF2:
- Invalid/unknown:
- Eligible cohort:

Current inventory:
- Target profile:
- Legacy verify-only:
- Reset required:
- Retired:
- Disabled/deleted:

Rehash outcomes:
- Successful:
- Failed:
- Conflict:
- Not attempted:
- Reset completed:

Performance:
- Verify p50/p95/p99:
- Rehash duration:
- CPU/RAM:
- Queue wait:
- Login success rate:

Compatibility:
- bcrypt input semantics:
- Unicode/encoding:
- Pepper/key versions:
- Runtime/library versions:

Rollout:
- Stages completed:
- Stop events:
- Rollback events:
- Open risks:

Closure:
- Legacy profiles retired:
- Remaining exceptions:
- Owners and due dates:
- Evidence links:
- Approver:
```

Báo cáo chỉ ghi số liệu tổng hợp và tham chiếu evidence có phân quyền. Không đính kèm verifier, salt, password hoặc pepper.

## 19. Lỗi thiết kế cần tránh

- **Hash lại chuỗi hash cũ:** không tương đương với việc rehash mật khẩu; người dùng không thể xác minh theo cách dự kiến.
- **Rehash trước verify:** cho phép dữ liệu không hợp lệ hoặc mật khẩu sai gây thay đổi credential.
- **Cập nhật không có CAS:** có thể ghi đè password reset hoặc password change.
- **Dùng một version cho mọi mục đích:** rehash có thể vô tình thu hồi session hoặc ngược lại không thu hồi khi password đã đổi.
- **Tin tham số trong database:** verifier độc hại có thể gây cạn tài nguyên.
- **Chỉ hỗ trợ profile mới:** tài khoản legacy không thể đăng nhập trong giai đoạn migration.
- **Giữ legacy mãi mãi:** bề mặt xác minh cũ không bao giờ được loại bỏ.
- **Bỏ qua dormant accounts:** tỷ lệ rehash-on-login có thể dừng trước khi đạt mục tiêu.
- **Bỏ qua bcrypt truncation:** rehash có thể biến một hậu tố chưa được xác minh thành một phần của mật khẩu mới.
- **Thay đổi Unicode semantics:** người dùng có thể mất khả năng đăng nhập dù nhập cùng chuỗi nhìn thấy.
- **Để metric chứa định danh hoặc secret:** báo cáo migration trở thành nguồn rò rỉ mới.
- **Rollback không tương thích format:** phiên bản cũ có thể không xác minh được verifier mới.

## 20. Bài tập cuối project

Thực hiện các nhiệm vụ sau trên thiết kế hoặc lab application dùng tài khoản giả:

1. Tạo inventory gồm Argon2id legacy, bcrypt, scrypt và PBKDF2.
2. Xây registry chỉ cho phép các profile đã phê duyệt.
3. Viết adapter verify cho từng profile và parser có giới hạn.
4. Cấu hình profile Argon2id mục tiêu từ baseline lab đã được phê duyệt.
5. Thêm rehash-on-login và cập nhật bằng CAS.
6. Mô phỏng password reset đồng thời với rehash để chứng minh verifier mới không bị ghi đè.
7. Kiểm thử bcrypt input dài hơn 72 byte theo semantics của thư viện lab.
8. Kiểm thử Unicode, sai password, verifier lỗi, KMS outage và profile đã retire.
9. Tạo dashboard tổng hợp tiến độ và hiệu năng.
10. Viết rollout plan, stop conditions, dormant-account policy và migration closure report.

### Câu hỏi tự đánh giá

1. Vì sao không thể rehash hàng loạt offline khi chỉ có verifier?
2. Điều kiện nào cho phép rehash-on-login?
3. Vì sao cần tách hash revision khỏi credential version?
4. CAS bảo vệ điều gì khi reset và rehash xảy ra đồng thời?
5. Khi nào một verifier cần chuyển sang RESET_REQUIRED?
6. Vì sao bcrypt truncation có thể khiến rehash tự động thay đổi mật khẩu?
7. Cần kiểm soát gì khi parse tham số từ verifier?
8. Làm sao xác định migration đã hoàn tất nếu còn tài khoản dormant?
9. Vì sao rollback cần hiểu verifier format mới?
10. Bằng chứng nào đủ để retire một profile legacy?

Thiết kế migration rehash tốt phải duy trì khả năng xác minh trong suốt giai đoạn chuyển đổi, bảo vệ các thay đổi mật khẩu đồng thời và tạo được bằng chứng rằng verifier mới đáp ứng policy. Khi kết hợp rehash-on-login, reset có mục tiêu, versioning, giới hạn KDF và giám sát tiến độ, hệ thống có thể nâng cấp password hashing theo từng cohort mà vẫn giữ luồng đăng nhập an toàn và có thể vận hành.

