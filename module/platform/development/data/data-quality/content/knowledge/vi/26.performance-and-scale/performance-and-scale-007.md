# Tối ưu kiểm tra duy nhất và đối sánh trên tập lớn

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt **kiểm tra duy nhất chính xác theo khóa nghiệp vụ** với **đối sánh thực thể có sai khác** và kiểm soát lỗi *false positive/false negative* ở từng bước.
2. Định nghĩa **grain**, tenant, khoảng thời gian, phiên bản nguồn, giá trị NULL, quy tắc chuẩn hóa và hợp đồng dữ liệu trước khi tối ưu hiệu năng.
3. Ước lượng chi phí **sắp xếp, hash aggregation, index lookup, network shuffle và so sánh cặp bậc hai**, nhận diện điểm nghẽn CPU, memory, I/O, skew và spill.
4. Sử dụng **PostgreSQL** để profiling, kiểm trùng khóa thô/chuẩn hóa, xác định nhóm trùng và bản ghi xung đột mà không che các lần phát dữ liệu.
5. Lựa chọn phương án **unique index, partial index, composite index, hash/sort grouping, partitioning và incremental state** dựa trên độ đúng, phạm vi kiểm và chi phí thay vì áp một kỹ thuật cho mọi dữ liệu.
6. Xây dựng pipeline **blocking/candidate generation → feature comparison → decision/review → entity linking** cho đối sánh trên tập lớn, có kiểm tra recall và giới hạn hot blocks.
7. Hiểu vì sao **Bloom filter/HyperLogLog/hash fingerprint là bộ lọc hoặc ước lượng** chứ không thay thế phép xác nhận trùng chính xác khi quyết định có tác động cao.
8. Thiết kế so khớp nhiều lượt theo email, điện thoại, token/canonical name; loại trùng candidate pairs, tránh đối sánh chéo tenant và không tự nối gián tiếp thành một thực thể.
9. Tích hợp **Java 17** vào pipeline để xử lý theo dòng, hash/map theo khóa, external sort theo bucket, định dạng chứng cứ và đánh giá threshold/decision có thể tái lập.
10. Theo dõi các chỉ số **trùng khóa, tỉ lệ ứng viên, recall/precision đã gán nhãn, tốc độ xử lý, P95/P99, spill, max-block size và độ phủ kiểm tra** mà không đánh đổi độ chính xác để tăng throughput.

**Bối cảnh:** Bài độc lập trong chương **Hiệu năng và quy mô**, module **DATA_QUALITY**. Module đánh giá chất lượng theo sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, kết hợp data profiling, thiết lập quy tắc/chỉ số, nhận diện bất thường, xử lý bản ghi lỗi và giám sát pipeline bằng **SQL/Java**. Chủ đề ở đây không chỉ là chạy `GROUP BY` nhanh hơn, mà là **kiểm đúng đối tượng và khung quan sát**, rồi giảm chi phí thuật toán mà **không tạo PASS giả hoặc tự gộp hai khách hàng khác nhau**.

> **Hai bất biến:** (1) Nếu hợp đồng yêu cầu **mỗi khóa logic xuất hiện đúng một lần trong tập đã chốt**, kiểm tra duy nhất phải có kết quả **chính xác hoặc nêu rõ chưa đánh giá đầy đủ**. (2) Nếu đối sánh hai bản ghi bằng đặc trưng không chắc chắn, **ứng viên và điểm số không phải kết luận cùng thực thể**; một kết quả *auto-link* phải thỏa chính sách bằng chứng, ngưỡng và quyền phê duyệt.

**Phạm vi thực hành:** Các tập dữ liệu PostgreSQL/Java trong bài đều là **fixture tổng hợp**, không phải bản ghi khách hàng thật. Số lượng, chi phí, threshold và thời gian chỉ để minh họa; không được coi là benchmark máy chủ/DB hoặc chính sách nhận dạng thực thể áp dụng sẵn cho tổ chức.

## 1. Vì sao kiểm duy nhất và đối sánh trở nên đắt khi dữ liệu lớn?

Một bảng có vài nghìn dòng có thể kiểm bằng:

```sql
SELECT tenant_id,order_id,source_version_id,COUNT(*)
FROM some_staging_table
GROUP BY tenant_id,order_id,source_version_id
HAVING COUNT(*)>1;
```

Khi bảng có hàng trăm triệu dòng từ nhiều tenant, nhiều partitions, CDC updates và retry, câu truy vấn có thể đòi:

- Đọc phần lớn bảng hoặc nhiều object files.
- Phân phối lại các dòng cùng khóa về một worker (*shuffle*).
- Dựng hash table hoặc sort theo khóa.
- Ghi dữ liệu trung gian xuống đĩa khi vượt `work_mem`/memory budgets.
- Chờ một partition nóng có triệu dòng cùng giá trị rỗng/“unknown”.
- Đối chiếu bản mới với lịch sử, không chỉ những dòng cùng batch.

Đối sánh thực thể còn khó hơn: nếu so mọi cặp trong \(N\) bản ghi, số cặp là

\[
\binom{N}{2}=\frac{N(N-1)}{2}.
\]

Với **10.000.000 bản ghi**, đó là **49.999.995.000.000** cặp (xấp xỉ 50 nghìn tỷ). Chỉ riêng việc duyệt từng cặp đã vượt xa ngân sách của đa số pipeline thông thường; cần **candidate generation/blocking, index/search strategy và xác minh từng cặp ứng viên**.

### 1.1. Một truy vấn nhanh nhưng sai không phải tối ưu

```text
SELECT DISTINCT order_id ...
```

có thể trả đủ số khóa, nhưng **xóa dấu vết retry** và **che hai payload khác nhau cùng khóa**. Dùng `COUNT(DISTINCT order_id)` để đo nguồn kỳ vọng hoặc dùng `SUM(DISTINCT amount)` để sửa lỗi nhân doanh thu đều có thể tạo **PASS giả**.

### 1.2. Tính đúng đứng trước tốc độ

Thứ tự ưu tiên:

1. Xác định **business identity + namespace + version + window**.
2. Xác định **source-of-truth/expected manifest** và tập đã finalize.
3. Xác định **canonicalization semantics** và xử lý giá trị rỗng.
4. Có phép kiểm **exact/verifiable** làm baseline.
5. Mới chọn index, partition, incremental, blocking, approximate filters.
6. Đối chiếu kết quả tối ưu với baseline qua fixtures, mutation tests và sampling có thiết kế.
7. Công bố **coverage, cost và mức bất định**, không biến kết quả chưa đủ thành PASS.

## 2. Ba bài toán thường bị gọi chung là “dedup”

| Bài toán | Đầu vào và grain | Câu hỏi | Kết quả có thể chấp nhận |
| --- | --- | --- | --- |
| **Exact uniqueness** | Ví dụ `(tenant_id,order_id,source_version_id)` | Một logical key có xuất hiện nhiều dòng trong cùng scope không? | Exact duplicated groups/extra rows; FAIL hoặc COMPLETE PASS |
| **Canonical uniqueness** | Khóa sau phép chuẩn hóa có hợp đồng | Có key trùng sau `trim/case/Unicode` không? | Exact so trên **canonical key**, kèm raw variants và transform version |
| **Entity matching / record linkage** | Hai hay nhiều records nói về cùng người/công ty? | Có cùng thực thể dù tên/điện thoại/email khác? | Candidate, feature evidence, score/policy, AUTO_LINK/REVIEW/NO_LINK |

**Không thể dùng một unique index trên `email_normalized` để kết luận hai khách hàng cùng người**: email có thể là địa chỉ gia đình/chia sẻ hoặc từng được tái sử dụng. Ngược lại, **một entity** có thể có nhiều order IDs và hợp lệ với hợp đồng uniqueness ở order grain.

### 2.1. Grain và namespace phải công khai

Giả sử cùng `order_id=O-100` xuất hiện:

- TENANT-A, O-100, version V1;
- TENANT-B, O-100, version V1;
- TENANT-A, O-100, version V2.

Đây là **ba nguồn khóa hợp lệ khác nhau** nếu hợp đồng là `(tenant,order,version)`. Nếu final table muốn một bản hiện hành/order, grain **khác**: `(tenant,order)` với quy tắc phiên thắng và audit CDC. Không thể tự dùng `DISTINCT order_id` để thay hợp đồng.

### 2.2. Các loại sự kiện dễ tạo duplicate giả

```text
producer retry of same delivery attempt
broker at-least-once redelivery
CDC UPDATE with new source version
backfill of an already published partition
sink commit replay after checkpoint recovery
legitimate many-to-one source mapping
valid shared phone/email across two people
```

Mỗi tình huống cần giải pháp khác: **idempotent ingestion**, **temporal/versioned state**, **business key validation**, **matching review**. “Xóa trùng” bằng một thao tác chung có thể xóa lịch sử hợp lệ.

## 3. Chi phí thuật toán và hình dạng dữ liệu

### 3.1. Chính xác: hash, sort và index

Với \(N\) dòng và \(K\) khóa phân biệt:

| Phương án | Công việc điển hình | Dung lượng trạng thái | Ghi chú |
| --- | --- | --- | --- |
| Hash aggregate | Kỳ vọng \(O(N)\) với phân phối/hash phù hợp | \(O(K)\) cộng metadata | Có thể spill, hot key/skew |
| Sort + scan groups | \(O(N\log N)\) trong mô hình so sánh phổ thông | In-memory sort hoặc external runs | Streaming group sau sort có memory theo max group |
| B-tree index probe per new row | Khoảng \(O(\log N)\) mỗi probe khi index thích hợp | Index trên đĩa/cache | Random I/O, contention, write amplification |
| Unique index/constraint | Enforce trong ghi ở một scope | Index + locking/MVCC | Giảm nguy cơ race nhưng phải đúng grain/partition |
| Incremental key state | Theo số records mới + affected keys | State theo khóa đang có hiệu lực | Chỉ an toàn khi CDC/retractions/idempotency đúng |

Độ phức tạp trên là **mô hình**, không phải cam kết thời gian: network, I/O, serialization, key width, concurrent writes, collation và skew có thể chi phối.

### 3.2. Đối sánh: từ toàn bộ cặp sang candidate pairs

Gọi \(C\) là số cặp ứng viên sau blocking:

\[
\text{Pair reduction rate}
=1-\frac{C}{N(N-1)/2}.
\]

Nếu dùng chính sách tenant isolation, mẫu số đánh giá công bằng hơn có thể là **số cặp hợp lệ trong cùng tenant**, không phải toàn bộ cặp xuyên tenant vốn không được so. Dù \(C\ll N^2\), một block chứa 100.000 records vẫn sinh

\[
\binom{100.000}{2}=4.999.950.000
\]

cặp. **Đếm kích thước block trước khi self-join** là điều kiện vận hành thiết yếu.

### 3.3. Throughput không được đo độc lập với chất lượng

```text
rows/sec ↑ nhưng bỏ sót bản ghi kỳ vọng -> không đạt
candidate pairs/sec ↑ nhưng precision quá thấp -> review overload
pair reduction ↑ nhưng candidate recall ↓ -> bỏ sót match thật
index lookup nhanh nhưng missing source partitions -> false PASS
hash-only decision nhanh nhưng collision/NULL semantics sai -> false merge
```

Một phương án tốt phải trình bày **correctness + coverage + latency + cost + resource headroom**.

## 4. Kiến trúc kiểm duy nhất và đối sánh đa tầng

```mermaid
flowchart TD
    A["Trusted source manifest + immutable raw capture"] --> B["Schema/NULL/tenant/version precheck"]
    B --> C["Versioned canonicalization"]
    C --> D["Exact uniqueness and key conflict audit"]
    D --> E["Safe final sink / quarantine failures"]
    C --> F["Blocking keys and index / candidate generation"]
    F --> G["Candidate pairs with distinct pair identity"]
    G --> H["Exact features + optional fuzzy evidence"]
    H --> I{"Match decision policy"}
    I -->|"Strong verified evidence"| J["Approved link; versioned cluster"]
    I -->|"Ambiguous"| K["Manual review queue"]
    I -->|"Insufficient"| L["No link or unresolved"]
    E --> M["DQ metrics, lineage and release gates"]
    J --> M
    K --> M
    L --> M
```

**Hai nhánh có quyền quyết định khác nhau:** Exact uniqueness có thể BLOCK final publication nếu contract-critical key trùng. Entity matching thường chỉ sinh **candidate links hoặc review**, không tự đổi business identities và không được silently merge master records thiếu thẩm quyền.

### 4.1. Phải giữ dữ liệu gốc và provenance

```text
raw_key
canonical_key
canonicalization_version
source_event_id / source_version
delivery_attempt / ingestion_run
rule_id and evaluation run
conflict fields / sanitized evidence refs
decision type and reviewer
```

Không chỉ giữ canonical value rồi bỏ raw; như vậy khó giải thích tại sao hai key được gom vào cùng group, đặc biệt khi phép chuẩn hóa đổi hoặc có bug.

## 5. Fixture A: 15 dòng giao nhận và 14 khóa đủ điều kiện kiểm

Bài giả lập **15 dòng nguồn đã được nhận** thuộc hai tenants. Có **một key NULL** phải báo INVALID_KEY; còn **14 dòng** có đủ `tenant_id, external_order_id, source_version_id` để kiểm uniqueness.

| Row | Tenant | Raw order ID | Version | Amount cents | Ý nghĩa |
| --- | --- | --- | --- | ---: | --- |
| 1 | A | `O-100` | V1 | 10.000 | Bản nhận đầu |
| 2 | A | `O-100` | V1 | 10.000 | Retry, trùng exact và content |
| 3 | A | `O-101` | V1 | 20.000 | Hợp lệ |
| 4 | A | `O-102` | V1 | 15.000 | Hợp lệ |
| 5 | B | `O-100` | V1 | 9.000 | Tenant khác, hợp lệ |
| 6 | A | `O-103` | V1 | 7.000 | Hợp lệ |
| 7 | A | `O-104` | V1 | 8.000 | Source value thứ nhất |
| 8 | A | `O-104` | V1 | **8.200** | Trùng key nhưng **xung đột amount** |
| 9 | A | `O-105` | V1 | 6.000 | Hợp lệ |
| 10 | A | `O-105` | **V2** | 6.500 | Phiên khác, hợp lệ ở versioned grain |
| 11 | A | `O-106` | V1 | 4.000 | Hợp lệ |
| 12 | A | `O-107` | V1 | 5.000 | Có raw key sạch |
| 13 | A | ` O-107 ` | V1 | 5.000 | Chỉ trùng **sau TRIM** |
| 14 | A | `O-108` | V1 | 3.000 | Hợp lệ |
| 15 | A | **NULL** | V1 | 1.234 | **Invalid key**, không gom NULL thành một đơn hàng |

Khi kiểm **raw exact key** trên 14 dòng đủ điều kiện:

```text
raw exact duplicate groups = 2  [A/O-100/V1, A/O-104/V1]
raw exact extra rows       = 2
raw distinct exact keys    = 12
ineligible NULL-key rows   = 1
```

Khi áp dụng quy tắc chuẩn hóa có kiểm `TRIM(order_id)`:

```text
canonical duplicate groups = 3
canonical extra rows       = 3
canonical distinct keys    = 11
eligible rows              = 14
invalid key rows           = 1
```

**Hai câu trả lời đều đúng nhưng nói về hai hợp đồng khác nhau.** Một nhóm raw exact duplicate có thể cùng payload (O-100) hoặc có **content conflict** (O-104). Nhóm `O-107` chỉ xuất hiện sau canonicalization và cần lưu hai raw variants.

### 5.1. Các nhầm lẫn cần tránh

- **Row 5** không trùng row 1 vì tenant khác.
- **Row 10** không trùng row 9 khi version nằm trong khóa.
- **Row 8** không được chọn `MAX(amount)`/`MIN(amount)` như “bản đúng” nếu chưa có authoritative source/version rule.
- **Row 15** không được coi là một order có key NULL hợp lệ; nếu có 10.000 rows cùng NULL, `GROUP BY NULL` sẽ tạo **hot bucket giả**.
- **Row 13** có thể được canonical hóa theo `TRIM` nhưng phải giữ raw variant, rule version và tác động tới mọi consumer.

## 6. Xác định khóa trước khi tối ưu

### 6.1. Một data product có thể có nhiều tầng uniqueness

| Tầng | Khóa ví dụ | Quy tắc |
| --- | --- | --- |
| Ingestion delivery | `source_topic,partition,offset` | Một event log identity |
| Source event | `tenant,source_event_id` | Event retry idempotency |
| Versioned order | `tenant,order_id,source_version` | Một immutable source order version |
| Current order state | `tenant,order_id` | Một current winner sau CDC apply |
| Published batch row | `run_id,tenant,order_id` | Một order/run đã tổng hợp |
| Matching candidate pair | `tenant,min(entity_a,entity_b),max(...)` | Không xử lý hai chiều lặp |
| Entity cluster member | `cluster_version,entity_id` | Không tự coi transitive matches verified |

Không thể dùng một index cố định cho mọi tầng. **Business rule** quyết định khóa, còn công cụ tối ưu phải phục vụ đúng khóa ấy.

### 6.2. Nguồn kỳ vọng độc lập

Nếu manifest nói phải có 1 triệu distinct order keys nhưng actual staging chỉ có 950.000 unique rows, `GROUP BY HAVING COUNT(*)>1` có thể PASS **uniqueness** mà **completeness** vẫn FAIL. Ngược lại, 1 triệu output rows có thể là **999.999 keys + một duplicate** và đồng thời thiếu một expected key. Phải kiểm:

```text
expected_set − actual_set (missing)
actual_set − expected_set (unexpected)
actual multiplicity per expected key (duplicate)
content/version fidelity per key
```

**Tối ưu uniqueness không được làm mất đối soát đầy đủ và chính xác** của module DATA_QUALITY.

## 7. Chuẩn hóa khóa đúng ngữ nghĩa, có version và kiểm được

### 7.1. “Chuẩn hóa” không đồng nghĩa “xóa mọi ký tự”

Các thao tác có thể hợp lệ **khi được business owner phê duyệt**:

- Xóa khoảng trắng đầu/cuối của một mã đơn hàng nếu nguồn cam kết chúng không có nghĩa.
- Chuyển email domain/local part theo chính sách có thẩm quyền; **không mặc định mọi email case-insensitive như nhau**.
- Chuẩn hóa Unicode theo form được chọn (NFC/NFKC) sau khi kiểm tác động.
- Chuẩn hóa số điện thoại qua thư viện/phương pháp theo vùng và khả năng xác minh.
- Giữ khoảng trắng trong tên riêng khi phù hợp; không “xóa hết dấu” như một bước bắt buộc định danh.

Những thao tác có thể **làm hai thực thể khác nhau thành cùng khóa**: bỏ dấu tiếng Việt, bỏ ký tự `+` trong địa chỉ email, bỏ leading zeros trong mã định danh, tự loại dấu chấm khỏi mọi địa chỉ email. Mỗi thuật toán canonicalization phải có **version, scope/locale, test corpus và collision-review policy**.

### 7.2. Khóa so khớp và khóa định danh không giống nhau

```text
raw order ID:
  " O-107 "

canonical order key trim-v1:
  "O-107"

raw customer name:
  "Nguyễn Văn An"

matching feature (transliteration/token name):
  "nguyen van an"

authoritative entity ID:
  NOT DERIVED solely from name feature
```

Chuẩn hóa tên để tạo **blocking key** có thể làm mất khác biệt quan trọng. Không dùng tên chuẩn hóa làm **identity primary key**. Một người có thể đổi tên, nhiều người có cùng tên; phone/email cũng có thể chia sẻ.

### 7.3. NULL, empty string và placeholder

`NULL`, `''`, `'N/A'`, `'unknown'` và `'0000000000'` không nên mặc định được xem là cùng một **giá trị identity thực**. Với exact key NOT NULL:

```text
NULL-key row -> INVALID_KEY / QUARANTINE
empty/whitespace-only -> INVALID_KEY after canonicalization
placeholder token -> invalid/unknown according to contract
valid canonical key -> eligible exact uniqueness
```

Nếu đưa tất cả NULL vào một block matching, số cặp sẽ bùng nổ. Với dữ liệu không đủ đặc trưng, cần **route to unresolved/no candidate**, không dùng một “UNKNOWN” key chung để merge.

## 8. PostgreSQL: lược đồ nhận dữ liệu và nguồn kỳ vọng độc lập

Các SQL dưới đây sử dụng **PostgreSQL** trong database sandbox, chạy theo thứ tự. Không thực thi các lệnh xóa/DDL minh họa trên dữ liệu production. Tập dữ liệu đều là **giả lập**.

### 8.1. Bảng giao nhận cố ý chưa unique theo business key

```sql
CREATE TABLE dq_scale_raw_emissions (
    row_id             BIGINT PRIMARY KEY,
    ingestion_run_id   TEXT NOT NULL,
    tenant_id          TEXT NOT NULL,
    raw_order_id       TEXT,
    source_version_id  TEXT NOT NULL,
    amount_cents       BIGINT NOT NULL,
    received_at        TIMESTAMPTZ NOT NULL,
    source_event_ref   TEXT NOT NULL,
    payload_marker     TEXT NOT NULL,
    CHECK (amount_cents>=0)
);
```

Bảng **emissions** phải chấp nhận retry và conflicts để điều tra. `payload_marker` là **ký hiệu đơn giản của nội dung** trong fixture, **không phải SHA-256 thật**. Production nên ghi immutable raw object refs, trustworthy digests, attempt IDs và provenance. Không gộp các emissions bằng unique key ngay khi capture nếu điều đó khiến nguồn lỗi bị che mất; final *settled* table có thể enforce uniqueness riêng.

### 8.2. Manifest độc lập ở canonical grain

```sql
CREATE TABLE dq_scale_expected_keys (
    manifest_version    TEXT NOT NULL,
    tenant_id           TEXT NOT NULL,
    canonical_order_id  TEXT NOT NULL,
    source_version_id   TEXT NOT NULL,
    expected_ref        TEXT NOT NULL,
    PRIMARY KEY (
        manifest_version,
        tenant_id,canonical_order_id,source_version_id
    )
);
```

**Nguồn độc lập** rất quan trọng. Nếu tạo bảng `expected_keys` bằng `SELECT DISTINCT` từ chính staging cần kiểm, mỗi record bị thiếu sẽ bị loại khỏi mẫu số, còn mọi key bất ngờ sẽ tự được chấp nhận. Trong fixture, ta khai báo expected keys bằng danh sách business-known riêng.

### 8.3. Thêm 15 dòng cố ý có duplicate và NULL

```sql
INSERT INTO dq_scale_raw_emissions (
    row_id,ingestion_run_id,
    tenant_id,raw_order_id,source_version_id,
    amount_cents,received_at,
    source_event_ref,payload_marker
) VALUES
(1,'LOAD-1','TENANT-A','O-100','V1',10000,
 TIMESTAMPTZ '2026-12-10 01:00:00+00',
 'evt-001','P-O100-10000'),
(2,'LOAD-1','TENANT-A','O-100','V1',10000,
 TIMESTAMPTZ '2026-12-10 01:01:00+00',
 'evt-001-retry','P-O100-10000'),
(3,'LOAD-1','TENANT-A','O-101','V1',20000,
 TIMESTAMPTZ '2026-12-10 01:02:00+00',
 'evt-003','P-O101-20000'),
(4,'LOAD-1','TENANT-A','O-102','V1',15000,
 TIMESTAMPTZ '2026-12-10 01:03:00+00',
 'evt-004','P-O102-15000'),
(5,'LOAD-1','TENANT-B','O-100','V1',9000,
 TIMESTAMPTZ '2026-12-10 01:04:00+00',
 'evt-005','P-B-O100-9000'),
(6,'LOAD-1','TENANT-A','O-103','V1',7000,
 TIMESTAMPTZ '2026-12-10 01:05:00+00',
 'evt-006','P-O103-7000'),
(7,'LOAD-1','TENANT-A','O-104','V1',8000,
 TIMESTAMPTZ '2026-12-10 01:06:00+00',
 'evt-007','P-O104-8000'),
(8,'LOAD-1','TENANT-A','O-104','V1',8200,
 TIMESTAMPTZ '2026-12-10 01:07:00+00',
 'evt-008','P-O104-8200'),
(9,'LOAD-1','TENANT-A','O-105','V1',6000,
 TIMESTAMPTZ '2026-12-10 01:08:00+00',
 'evt-009','P-O105-V1-6000'),
(10,'LOAD-1','TENANT-A','O-105','V2',6500,
 TIMESTAMPTZ '2026-12-10 01:09:00+00',
 'evt-010','P-O105-V2-6500'),
(11,'LOAD-1','TENANT-A','O-106','V1',4000,
 TIMESTAMPTZ '2026-12-10 01:10:00+00',
 'evt-011','P-O106-4000'),
(12,'LOAD-1','TENANT-A','O-107','V1',5000,
 TIMESTAMPTZ '2026-12-10 01:11:00+00',
 'evt-012','P-O107-5000'),
(13,'LOAD-1','TENANT-A',' O-107 ','V1',5000,
 TIMESTAMPTZ '2026-12-10 01:12:00+00',
 'evt-013','P-O107-5000'),
(14,'LOAD-1','TENANT-A','O-108','V1',3000,
 TIMESTAMPTZ '2026-12-10 01:13:00+00',
 'evt-014','P-O108-3000'),
(15,'LOAD-1','TENANT-A',NULL,'V1',1234,
 TIMESTAMPTZ '2026-12-10 01:14:00+00',
 'evt-015','P-NULL-1234');
```

### 8.4. Khai báo 11 canonical expected keys

```sql
INSERT INTO dq_scale_expected_keys (
    manifest_version,tenant_id,
    canonical_order_id,source_version_id,expected_ref
) VALUES
('M-1','TENANT-A','O-100','V1','expected:A/O100/V1'),
('M-1','TENANT-A','O-101','V1','expected:A/O101/V1'),
('M-1','TENANT-A','O-102','V1','expected:A/O102/V1'),
('M-1','TENANT-B','O-100','V1','expected:B/O100/V1'),
('M-1','TENANT-A','O-103','V1','expected:A/O103/V1'),
('M-1','TENANT-A','O-104','V1','expected:A/O104/V1'),
('M-1','TENANT-A','O-105','V1','expected:A/O105/V1'),
('M-1','TENANT-A','O-105','V2','expected:A/O105/V2'),
('M-1','TENANT-A','O-106','V1','expected:A/O106/V1'),
('M-1','TENANT-A','O-107','V1','expected:A/O107/V1'),
('M-1','TENANT-A','O-108','V1','expected:A/O108/V1');
```

Trong hệ thật, manifest phải có **producer authority, completeness/cutoff, signature/version và source snapshots**. Ký hiệu `M-1` và references ở trên chỉ là dữ liệu học tập, chưa chứng minh chất lượng source.

## 9. PostgreSQL: precheck, canonicalization và exact groups

### 9.1. Không gộp NULL vào một nhóm trùng hợp lệ

```sql
SELECT
    COUNT(*) AS received_rows,
    COUNT(*) FILTER (
        WHERE raw_order_id IS NULL
           OR BTRIM(raw_order_id)=''
    ) AS invalid_order_id_rows,
    COUNT(*) FILTER (
        WHERE raw_order_id IS NOT NULL
          AND BTRIM(raw_order_id)<>''
    ) AS eligible_rows
FROM dq_scale_raw_emissions
WHERE ingestion_run_id='LOAD-1';
```

**Kỳ vọng:** `received=15`, `invalid=1`, `eligible=14`. Nếu source manifest kỳ vọng 15 **business orders**, việc có một invalid key ngăn đánh giá full uniqueness/completeness; đừng báo “PASS vì 14 khóa hợp lệ không có vấn đề” khi số hợp lệ vẫn trùng.

### 9.2. View canonical version trim-v1

```sql
CREATE VIEW dq_scale_canonical_emissions AS
SELECT
    row_id,ingestion_run_id,
    tenant_id,raw_order_id,
    NULLIF(BTRIM(raw_order_id),'')
        AS canonical_order_id,
    'trim-v1'::text AS canonicalization_version,
    source_version_id,
    amount_cents,received_at,
    source_event_ref,payload_marker
FROM dq_scale_raw_emissions;
```

**Contract của bài chỉ chuẩn hóa khoảng trắng đầu/cuối**. Không tự chuyển toàn bộ order IDs sang lowercase hoặc xóa dấu/gạch nối. Mỗi lần đổi rule canonicalization phải tạo **version mới** và tính lại tác động, không sửa thầm các khóa đã công bố.

### 9.3. Nhóm duplicate theo raw exact identity

```sql
SELECT
    tenant_id,raw_order_id,source_version_id,
    COUNT(*) AS row_n,
    COUNT(*)-1 AS extra_rows,
    ARRAY_AGG(row_id ORDER BY row_id) AS row_ids,
    COUNT(DISTINCT amount_cents) AS distinct_amounts
FROM dq_scale_raw_emissions
WHERE ingestion_run_id='LOAD-1'
  AND raw_order_id IS NOT NULL
  AND BTRIM(raw_order_id)<>''
GROUP BY tenant_id,raw_order_id,source_version_id
HAVING COUNT(*)>1
ORDER BY tenant_id,raw_order_id;
```

**Kỳ vọng:**

| Key | Rows | Extra | Amount variants | Dấu hiệu |
| --- | ---: | ---: | ---: | --- |
| TENANT-A/O-100/V1 | 2 | 1 | 1 | Exact duplicate |
| TENANT-A/O-104/V1 | 2 | 1 | **2** | Conflict, không silent dedup |

### 9.4. Nhóm theo canonical identity

```sql
SELECT
    tenant_id,canonical_order_id,
    source_version_id,
    COUNT(*) AS row_n,
    COUNT(*)-1 AS extra_rows,
    COUNT(DISTINCT raw_order_id) AS raw_spellings_n,
    COUNT(DISTINCT amount_cents) AS amount_variants_n,
    ARRAY_AGG(
        row_id ORDER BY row_id
    ) AS row_ids
FROM dq_scale_canonical_emissions
WHERE ingestion_run_id='LOAD-1'
  AND canonical_order_id IS NOT NULL
GROUP BY
    tenant_id,canonical_order_id,source_version_id
HAVING COUNT(*)>1
ORDER BY tenant_id,canonical_order_id;
```

**Kỳ vọng:** đúng ba nhóm `O-100`, `O-104`, `O-107` của TENANT-A; **mỗi nhóm 2 rows, 1 extra**. Với O-107, `raw_spellings_n=2`; O-104 có `amount_variants_n=2`. Những con số đó là **bằng chứng loại trùng khác nhau**, không phải ba orders nên xóa tùy ý.

### 9.5. Đếm distinct và tỷ lệ trùng đúng mẫu số

```sql
WITH valid AS (
    SELECT *
    FROM dq_scale_canonical_emissions
    WHERE ingestion_run_id='LOAD-1'
      AND canonical_order_id IS NOT NULL
),
groups AS (
    SELECT
        tenant_id,canonical_order_id,
        source_version_id,COUNT(*) AS n
    FROM valid
    GROUP BY
        tenant_id,canonical_order_id,source_version_id
)
SELECT
    (SELECT COUNT(*) FROM valid) AS eligible_n,
    COUNT(*) AS distinct_canonical_key_n,
    COUNT(*) FILTER (WHERE n>1)
        AS duplicate_key_group_n,
    COALESCE(
        SUM(n-1) FILTER (WHERE n>1),0
    ) AS extra_row_n,
    ROUND(
        100.0 * COALESCE(
            SUM(n-1) FILTER (WHERE n>1),0
        ) / NULLIF((SELECT COUNT(*) FROM valid),0),2
    ) AS extra_row_share_pct
FROM groups;
```

**Kỳ vọng:** `eligible=14`; `distinct canonical keys=11`; `duplicate groups=3`; `extra rows=3`; `extra row share=3/14≈21,43%`. **Tỷ lệ nhóm trùng trên 11 keys** là `3/11≈27,27%`, khác với 3/14; mỗi metric cần mẫu số và grain rõ ràng.

## 10. PostgreSQL: xác định xung đột, retry và biến thể chuẩn hóa

### 10.1. Không dùng `MIN(amount_cents)` làm “giá trị đúng”

```sql
SELECT
    tenant_id,canonical_order_id,
    source_version_id,
    COUNT(*) AS row_n,
    COUNT(DISTINCT amount_cents) AS amount_variants_n,
    COUNT(DISTINCT payload_marker) AS content_markers_n,
    ARRAY_AGG(
        row_id ORDER BY row_id
    ) AS evidence_row_ids
FROM dq_scale_canonical_emissions
WHERE canonical_order_id IS NOT NULL
GROUP BY
    tenant_id,canonical_order_id,source_version_id
HAVING COUNT(*)>1
ORDER BY canonical_order_id;
```

Kết quả:

```text
O-100  rows=2  amount_variants=1  content_markers=1
O-104  rows=2  amount_variants=2  content_markers=2
O-107  rows=2  amount_variants=1  content_markers=1
```

**O-104** phải được gắn `CONFLICTING_VALUES_SAME_KEY` và điều tra nguồn/version; **O-100** có thể là delivery retry giống nhau, nhưng cần event ID/source evidence để xác nhận; **O-107** là canonical collision do raw spelling.

### 10.2. Phát hiện nhiều raw spellings cho một canonical key

```sql
SELECT
    tenant_id,canonical_order_id,
    source_version_id,
    ARRAY_AGG(
        DISTINCT raw_order_id
    ) AS raw_spellings,
    COUNT(DISTINCT raw_order_id)
        AS raw_spelling_n
FROM dq_scale_canonical_emissions
WHERE canonical_order_id IS NOT NULL
GROUP BY
    tenant_id,canonical_order_id,source_version_id
HAVING COUNT(DISTINCT raw_order_id)>1;
```

**Kỳ vọng:** TENANT-A/O-107/V1 có `"O-107"` và `" O-107 "`. Cần gắn `normalization_rule_version=trim-v1` trong finding để sau này reproduce.

### 10.3. Ưu tiên source/version thay vì arbitrary winner

Nếu có hai payload amounts khác nhau cùng `(tenant,order,version)`, không được chọn:

```sql
-- ANTI-PATTERN: che xung đột business content.
SELECT tenant_id,canonical_order_id,
       MAX(amount_cents)
FROM dq_scale_canonical_emissions
GROUP BY tenant_id,canonical_order_id;
```

Truy vấn trên còn **bỏ source_version_id**, làm V1/V2 của O-105 bị gộp sai. Hệ phải xác định **approved source order/version, event idempotency, trusted corrected version hoặc conflict investigation**. Một final table có thể chứa một current winner **sau khi** quyết định được ghi thành evidence, nhưng raw emission ledger phải còn theo retention.

## 11. SQL đối soát manifest và coverage để tránh “PASS vì chưa thấy lỗi”

### 11.1. Expected → actual canonical keys

```sql
WITH actual AS (
    SELECT DISTINCT
        tenant_id,canonical_order_id,
        source_version_id
    FROM dq_scale_canonical_emissions
    WHERE ingestion_run_id='LOAD-1'
      AND canonical_order_id IS NOT NULL
)
SELECT
    e.tenant_id,e.canonical_order_id,
    e.source_version_id
FROM dq_scale_expected_keys AS e
LEFT JOIN actual AS a
  ON a.tenant_id=e.tenant_id
 AND a.canonical_order_id=e.canonical_order_id
 AND a.source_version_id=e.source_version_id
WHERE e.manifest_version='M-1'
  AND a.canonical_order_id IS NULL
ORDER BY e.tenant_id,e.canonical_order_id;
```

**Kỳ vọng:** 0 keys thiếu trong fixture. Điều này **không có nghĩa uniqueness PASS**: vẫn có ba canonical duplicate groups và một invalid-key row cần xử lý.

### 11.2. Actual → expected canonical keys

```sql
WITH actual AS (
    SELECT DISTINCT
        tenant_id,canonical_order_id,
        source_version_id
    FROM dq_scale_canonical_emissions
    WHERE ingestion_run_id='LOAD-1'
      AND canonical_order_id IS NOT NULL
)
SELECT
    a.tenant_id,a.canonical_order_id,
    a.source_version_id
FROM actual AS a
LEFT JOIN dq_scale_expected_keys AS e
  ON e.manifest_version='M-1'
 AND e.tenant_id=a.tenant_id
 AND e.canonical_order_id=a.canonical_order_id
 AND e.source_version_id=a.source_version_id
WHERE e.canonical_order_id IS NULL
ORDER BY a.tenant_id,a.canonical_order_id;
```

**Kỳ vọng:** 0 unexpected keys. Đây là kiểm **độ phủ source identity**, không thay thế kiểm content fidelity.

### 11.3. Một dashboard đúng nên tách kết luận

```text
Manifest M-1 expected canonical keys:         11
Distinct observed canonical keys:            11
Expected-minus-observed keys:                 0
Observed-minus-expected keys:                 0
Eligible non-null-key emissions:             14
Invalid key emissions:                        1
Canonical duplicated-key groups:              3
Canonical extra emissions:                    3
Conflicting amount groups:                    1
Normalization raw-spelling groups:            1

Source identity coverage in fixture:   COMPLETE
Unique-final-order-grain check:         FAIL
Invalid-key rule:                       FAIL
Release gate (illustrative critical):   BLOCK
```

Không cộng `3 duplicate groups +1 conflict +1 normalization group` thành 5 distinct affected logical orders, vì conflict và normalization là **phân loại con của các nhóm đã đếm**.

## 12. Lựa chọn execution plan và chỉ mục theo mục đích

### 12.1. Đọc `EXPLAIN` thay vì đoán chỉ mục luôn nhanh hơn

Ví dụ:

```sql
EXPLAIN (ANALYZE,BUFFERS,VERBOSE)
SELECT
    tenant_id,
    BTRIM(raw_order_id) AS canonical_order_id,
    source_version_id,
    COUNT(*) AS n
FROM dq_scale_raw_emissions
WHERE ingestion_run_id='LOAD-1'
  AND raw_order_id IS NOT NULL
  AND BTRIM(raw_order_id)<>''
GROUP BY
    tenant_id,BTRIM(raw_order_id),source_version_id
HAVING COUNT(*)>1;
```

**Trong sandbox nhỏ, kết quả plan có thể là Seq Scan + HashAggregate và vẫn tốt nhất.** Không bịa số mili giây hay khẳng định PostgreSQL bắt buộc chọn một operator. Ở production, ghi **server/version, table size, distribution, indexes, work_mem, cache warm/cold, concurrency, plan và latency**.

Chỉ số cần quan sát:

| Chỉ số/plan node | Điều muốn biết |
| --- | --- |
| `Seq Scan` / `Index Scan` / `Index Only Scan` | Có quét toàn bộ hay dùng lọc hiệu quả? |
| `HashAggregate` | Số group, memory, batches/spill |
| `Sort` / `GroupAggregate` | Sort method, disk spill, order keys |
| `Buffers: shared hit/read` | Cache hit và I/O thật |
| `temp read/written` | Disk spill do memory pressure |
| `rows estimated vs actual` | Thống kê cardinality có lệch không |
| Parallel workers | Chi phí phối hợp và skew, không chỉ số cores |
| Query runtime at steady load | P95/P99 và overhead contention |

`EXPLAIN ANALYZE` **thực thi truy vấn**, có thể tốn I/O đáng kể. Chỉ thực hiện trên **môi trường/đoạn dữ liệu được phép**, tránh chạy tùy tiện trên bảng production đang chịu tải. Đối với câu lệnh ghi, phải dùng transaction sandbox hoặc phương pháp đo được duyệt.

### 12.2. Expression index cho canonical key có kiểm soát

```sql
CREATE INDEX dq_scale_idx_trim_key_v1
ON dq_scale_raw_emissions (
    tenant_id,
    (BTRIM(raw_order_id)),
    source_version_id
)
WHERE raw_order_id IS NOT NULL
  AND BTRIM(raw_order_id)<>'';
```

Chỉ mục này hữu ích cho **lookup có filter tenant/key/version**, nhưng không bảo đảm toàn bộ `GROUP BY` luôn nhanh hơn Seq Scan. Query expression/predicate phải tương thích với index; thống kê, độ chọn lọc, cache và lượng dữ liệu quyết định planner. Index có **chi phí ghi, VACUUM, bloat, storage**, đặc biệt với stream nhiều updates.

Một cách an toàn hơn cho canonicalization nhiều bước là **lưu canonical key/version đã tính bằng một dịch vụ có kiểm**, tạo composite index trên cột canonical, và giữ raw key. Khi đổi thuật toán, backfill theo **canonicalization_version** thay vì silently cập nhật cùng một cột mà không biết lineage.

### 12.3. Index cho ingestion run và audit window

```sql
CREATE INDEX dq_scale_idx_ingestion_run_key
ON dq_scale_raw_emissions (
    ingestion_run_id,tenant_id,
    source_version_id,raw_order_id
);

CREATE INDEX dq_scale_idx_received_at
ON dq_scale_raw_emissions (received_at);
```

Chỉ tạo **những index phục vụ access patterns thực**. Index trên `received_at` giúp một số lọc thời gian, nhưng không đảm bảo predicate theo key dùng index này; index riêng cho nhiều trường có thể làm batch load chậm hơn. Với tables rất lớn, cân nhắc **BRIN** cho cột thời gian tương quan với thứ tự lưu, nếu thực tế đáp ứng, nhưng không thay B-tree key lookup.

### 12.4. Điều chỉnh statistics trước khi ép plan

Khi estimated distinct keys khác actual nhiều, có thể cải thiện bằng:

- Chạy thống kê được phê duyệt sau ingest lớn.
- Tăng statistics target **có chọn lọc** cho các cột khóa quan trọng khi cần.
- Dùng extended statistics cho các cột tương quan, nơi PostgreSQL hỗ trợ.
- Kiểm partition-level stats, NULL fractions và hot key histograms.
- Đo lại workload với cùng data distribution sau cập nhật.

Không ép `enable_seqscan=off` hoặc tăng `work_mem` vô hạn để lấy một plan “có vẻ nhanh”; tác động tới concurrency và tổng memory có thể tệ hơn.

## 13. Unique constraint và final sink: phát hiện sớm nhưng không mất chứng cứ

### 13.1. Staging giữ mọi emission; final table cưỡng chế grain

```sql
CREATE TABLE dq_scale_final_order_versions (
    tenant_id          TEXT NOT NULL,
    canonical_order_id TEXT NOT NULL,
    source_version_id  TEXT NOT NULL,
    amount_cents       BIGINT NOT NULL,
    canonical_rule     TEXT NOT NULL,
    source_row_id      BIGINT NOT NULL,
    approved_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        tenant_id,canonical_order_id,source_version_id
    )
);
```

Primary key trong final table ngăn **hai final rows cùng logical version key**. Nó **không tự xác định ai đúng** trong O-104 và không phân biệt một delivery retry với một conflicting payload. Nếu dùng `ON CONFLICT DO NOTHING` trên raw errors, có thể âm thầm bỏ bản ghi thứ hai; **cần so content/hash/source version trước khi gọi idempotent**.

### 13.2. Chỉ tạo candidate khi không có xung đột trong scope

```sql
WITH grouped AS (
    SELECT
        tenant_id,canonical_order_id,
        source_version_id,
        COUNT(*) AS emission_n,
        COUNT(DISTINCT amount_cents) AS amount_n,
        COUNT(DISTINCT payload_marker)
            AS payload_n,
        MIN(row_id) AS example_row_id,
        MIN(amount_cents) AS one_amount
    FROM dq_scale_canonical_emissions
    WHERE ingestion_run_id='LOAD-1'
      AND canonical_order_id IS NOT NULL
    GROUP BY tenant_id,canonical_order_id,source_version_id
)
SELECT
    tenant_id,canonical_order_id,
    source_version_id,one_amount,
    example_row_id
FROM grouped
WHERE emission_n=1
  AND amount_n=1
  AND payload_n=1
ORDER BY tenant_id,canonical_order_id,source_version_id;
```

**Kỳ vọng:** 8 groups (11 canonical groups trừ ba groups có duplicates). Đây chỉ là **candidate tạm thời**; nếu business policy chấp nhận exact retry giống nhau và có đủ source evidence, O-100/O-107 có thể được xử lý theo idempotent settlement riêng; O-104 vẫn cần conflict investigation. **Không** khẳng định 8 candidates là toàn bộ dữ liệu có thể publish trong final batch.

### 13.3. Sink phải chặn cả race ở cùng key

Hai ingestion workers có thể cùng kiểm `NOT EXISTS` rồi cùng ghi. App-only check có **time-of-check/time-of-use race**; database unique constraint, transaction isolation và idempotent write/compare-on-conflict giúp bảo vệ. Có thể dùng một unique key registry nếu partitioning không hỗ trợ global uniqueness trực tiếp, nhưng nó phải được cập nhật cùng transaction/coordination.

### 13.4. Không chọn bản ghi thắng bằng “đến sau”

`MAX(received_at)`/last-write-wins chỉ đúng khi được hợp đồng **cho phép** và tie-break/source version được xác định. Một retry đến sau không có nghĩa dữ liệu mới hơn. CDC cần version/offset ordering có thẩm quyền, xử lý out-of-order events và khả năng tombstone.

## 14. Incremental uniqueness: kiểm bản mới với toàn bộ trạng thái liên quan

### 14.1. Hai phép kiểm bắt buộc

Với batch mới \(B_t\) và tập khóa có hiệu lực trước đó \(S_{t-1}\):

\[
\text{duplicates within batch}
=\text{keys appearing } >1 \text{ in } B_t
\]

\[
\text{cross-batch collisions}
=\operatorname{keys}(B_t)\cap S_{t-1}.
\]

**Chỉ check trong microbatch** sẽ bỏ trùng giữa batch hôm nay và hôm qua. Nhưng cũng không được coi mọi key xuất hiện lịch sử là lỗi nếu hợp đồng cho phép **source version mới** hoặc order state update; cần định nghĩa state key/validity window.

### 14.2. State store minh họa

```sql
CREATE TABLE dq_scale_active_key_registry (
    tenant_id            TEXT NOT NULL,
    canonical_order_id   TEXT NOT NULL,
    source_version_id    TEXT NOT NULL,
    active_source_ref    TEXT NOT NULL,
    canonical_rule       TEXT NOT NULL,
    last_confirmed_at    TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        tenant_id,canonical_order_id,source_version_id
    )
);
```

Query overlap:

```sql
WITH incoming AS (
    SELECT DISTINCT
        tenant_id,canonical_order_id,
        source_version_id
    FROM dq_scale_canonical_emissions
    WHERE ingestion_run_id='LOAD-1'
      AND canonical_order_id IS NOT NULL
)
SELECT
    i.tenant_id,i.canonical_order_id,
    i.source_version_id,
    r.active_source_ref
FROM incoming AS i
JOIN dq_scale_active_key_registry AS r
  ON r.tenant_id=i.tenant_id
 AND r.canonical_order_id=i.canonical_order_id
 AND r.source_version_id=i.source_version_id;
```

**Fixture registry rỗng** nếu không seed thêm; query lúc đó 0 rows. Trong production, registry phải chứa state được checkpoint/committed cùng final sink, nếu không sẽ có gap sau crash. Nếu có rows overlap, phân biệt **duplicate event retry**, **same-version conflict** và **legitimate reprocess replay** bằng lineage/idempotency policy.

### 14.3. CDC update, delete và replay

```text
source order O-105 V1 amount=6000
source order O-105 V2 amount=6500
```

Hai phiên **hợp lệ** trong versioned data product. Với current-state table, áp V2 thay V1 **theo source ordering đã xác minh**, không đếm “cùng order ID hai lần” như current duplicate. Khi nhận CDC DELETE/tombstone, remove/close active state theo ordering và retention contract; không dùng `DELETE` tùy tiện để che findings trên raw ledger.

### 14.4. Giao dịch ba bước và thứ tự commit

Một thiết kế nhất quán cần:

1. **Validate source envelope** và tính canonical key theo approved version.
2. **Compare/claim key** trong database/state store có atomicity với final record hoặc transactional outbox.
3. **Commit checkpoint** chỉ sau khi write/evidence đã durable; retry dùng cùng event idempotency key.

Nếu commit checkpoint trước khi ghi final sink, crash có thể **mất dữ liệu**. Nếu ghi final trước khi checkpoint và không idempotent, retry có thể **nhân dữ liệu**. Không có bảo đảm exactly-once tổng thể chỉ bằng một flag cấu hình broker; tính chất end-to-end phụ thuộc mọi sink/state side effects.

### 14.5. TTL của key state không tự theo tuổi nghiệp vụ

Nếu source có quyền replay/backfill tới 90 ngày nhưng key registry chỉ giữ 7 ngày, collisions từ ngày thứ 8 có thể lọt. Nếu giữ state vô hạn thì tốn storage và có nghĩa vụ privacy/retention. Phải đồng bộ **replay horizon, watermark, deletion rules, source version semantics và state TTL**; khi không đủ history để kiểm, báo **UNVERIFIED_HISTORY_SCOPE**, không PASS.

## 15. Partitioning: nhanh hơn khi scope đúng, sai khi key nằm xuyên partition

### 15.1. Chia partition theo ngày chưa chắc đảm bảo global uniqueness

Giả sử bảng partition theo `source_day`, nhưng hợp đồng key là `(tenant_id,order_id)` **duy nhất suốt năm**. Unique index trong từng ngày chỉ chứng minh **per-day uniqueness**. Một order trùng ở hai ngày vẫn lọt nếu không có cross-partition index/state/registry phù hợp.

**Trong PostgreSQL, unique/primary-key constraints trên partitioned table có điều kiện về partition key**: không thể đơn giản coi unique index trên từng child là một global unique constraint nếu uniqueness key không bao gồm partition key. Cần chọn partition strategy phù hợp với key hoặc có **global key registry/coordination**.

### 15.2. Partition pruning phải bám predicate

Chia theo `tenant_id`/`business_day` có thể giảm số partitions scan khi query biết exact filters. Nhưng nếu query chỉ nói `WHERE order_id='O-100'` mà tenant/day vắng mặt, planner có thể phải quét nhiều partitions. **Partition quá nhỏ** làm tăng metadata/plan overhead, **partition quá lớn** làm giảm pruning/parallelism.

### 15.3. Hash partition theo key và range partition theo thời gian

| Chiến lược | Hữu ích | Rủi ro |
| --- | --- | --- |
| Hash by tenant+logical key | Co-locate cùng key để group/index | Key hotspots và rebalancing |
| Range by event date | Time window scans, expiry | Cross-day duplicates cần global check |
| Hybrid tenant/hash + date | Isolation và pruning | Tăng độ phức tạp và index maintenance |
| File partition theo source system | Ingest parallelism | Cross-source entity matching không co-located |

Không có chiến lược duy nhất tốt cho cả **exact uniqueness** và **fuzzy entity matching**: blocking keys theo email/phone có phân phối khác order ID.

## 16. Skew, hot keys và bộ nhớ

### 16.1. Vì sao một key “unknown” có thể làm nghẽn cả cluster?

Giả sử 10 triệu customer records, 2 triệu thiếu phone. Nếu tạo blocking key `phone='UNKNOWN'`, một block có 2 triệu records sinh:

\[
\frac{2.000.000\times1.999.999}{2}
=1.999.999.000.000
\]

cặp — gần 2 nghìn tỷ cặp từ **một giá trị rỗng**. Không được xử lý block này bằng cách tăng RAM/cores rồi gọi là tối ưu.

**Giải pháp:** không tạo blocking key từ NULL/placeholder, áp minimum evidence rules, dùng multiple independent passes và review coverage. Với hot block hợp lệ (tên phổ biến, domain phổ biến), tách bằng thêm feature đáng tin hoặc giới hạn candidates có đánh giá recall.

### 16.2. Salt là tối ưu phân phối, không được bỏ sót so sánh

Salting hash có thể chia một hot key thành nhiều reducers, nhưng với exact uniqueness nếu mỗi replica của **cùng logical key** bị đưa vào hai salt buckets khác nhau và **không có final merge**, duplicate sẽ bị bỏ sót. Một thiết kế hai pha:

```text
Phase 1: local partial aggregates per salted bucket
Phase 2: global combine by ORIGINAL full logical key
Phase 3: exact duplicate verdict and evidence
```

Với matching pair generation, chia block thành shards rồi chỉ so **nội bộ shard** sẽ bỏ mọi cặp ở hai shards khác nhau. Muốn đầy đủ phải có **cross-shard pair schedule** hoặc blocking passes khác với recall được kiểm; tránh sinh ra sai kết quả bằng một “performance optimization”.

### 16.3. Pre-aggregation có thể giảm network shuffle

Nếu 1 triệu emissions chứa rất nhiều retries cùng key, có thể local aggregate mỗi worker thành `(key,count,content conflict summaries)` rồi shuffle summaries. Cần giữ:

```text
original key and canonical version
total emission count
content-hash/fingerprint variants
source event/attempt provenance references
sample evidence records (bounded)
conflict flags and missingness
```

Không preaggregate kiểu `SELECT DISTINCT key` rồi bỏ **count và content evidence**, vì giảm network nhưng mất phát hiện lỗi.

## 17. Bloom filter, hash fingerprint, HyperLogLog: dùng đúng vị trí

### 17.1. Bloom filter

Bloom filter hỗ trợ **kiểm khả năng tồn tại** trong tập key, thường có:

- Kết quả **definitely not present** theo giả định implementation/maintenance chính xác.
- Kết quả **possibly present** có thể là **false positive**.
- Xóa keys đòi biến thể/giải pháp riêng; filter stale có thể tạo vấn đề.

Do đó:

```text
Bloom says ABSENT -> skip expensive exact lookup
  only if filter is complete/current for required scope

Bloom says MAYBE PRESENT -> exact key lookup
  before declaring duplicate/denying record
```

Nếu filter **chưa được xây đủ**, kết quả ABSENT cũng không an toàn cho global uniqueness. Không dùng Bloom `MAYBE` như kết luận trùng chính thức, đặc biệt khi có downstream side effects.

### 17.2. Fingerprint/hash không phải khóa danh tính tuyệt đối

Một hash nhanh dùng để chia bucket hoặc so sơ bộ **có thể va chạm**. SHA-256 có xác suất collision cực thấp trong nhiều bối cảnh và dùng hữu ích cho integrity, nhưng để kết luận hai **business identities** trùng vẫn cần cùng **canonical key/tenant/version** và chính sách provenance; hai payload bytes giống nhau không đồng nghĩa hai khách hàng là một người.

Không dùng `hash(canonical_name)` làm PK duy nhất cho thực thể. Nếu hash collision xảy ra hoặc canonicalization gộp hai giá trị khác nhau, một phép `ON CONFLICT DO NOTHING` sẽ làm mất bản ghi.

### 17.3. HyperLogLog và cardinality sketches

HyperLogLog là phương pháp **ước lượng số khóa phân biệt** với sai số; thích hợp cho dashboard profiling hoặc chọn chiến lược xử lý. Nó **không chỉ ra nhóm trùng cụ thể**, và `estimated_distinct≈N` không chứng minh exact uniqueness PASS. Với critical quality gates, cần exact grouping/index/key-state validation, hoặc verdict **UNVERIFIED** khi ngân sách không đủ.

### 17.4. Sampling có thể phát hiện xu hướng nhưng không chứng minh không trùng

Lấy mẫu 1% có thể thấy skew/duplicate hotspots, nhưng **không thấy duplicate trong mẫu không chứng minh toàn bộ dữ liệu không trùng**. Nếu dùng sampling để ước lượng tỷ lệ duplicate, cần sampling frame, unit, selection probabilities, stratification, confidence bounds và mô tả **missed rare critical keys**.

## 18. Fixture B: đối sánh tám hồ sơ khách hàng với blocking an toàn

Khác với kiểm `order_id` duy nhất, đối sánh khách hàng cần xác định hai **hồ sơ có thể thuộc cùng một người** dù khác tên dấu/case/số điện thoại. Một phone/email dùng chung **không mặc định là identity proof**.

### 18.1. Tám hồ sơ tổng hợp

| ID | Tenant | Tên hiển thị | Email | Điện thoại | Khu vực |
| --- | --- | --- | --- | --- | --- |
| **C001** | A | Nguyễn Văn An | an.nguyen@example.com | 0901 123 456 | HCM |
| **C002** | A | Nguyen Van An | AN.NGUYEN@EXAMPLE.COM | +84 901 123 456 | HCM |
| **C003** | A | Nguyễn Văn Ân | NULL | 0901123456 | HCM |
| **C004** | A | Trần Thị Bình | binh@example.com | 090 222 3333 | HCM |
| **C005** | A | Tran Thi Binh | BINH@EXAMPLE.COM | +84 90 222 3333 | HCM |
| **C006** | A | Trần Bình | NULL | 0902223333 | HCM |
| **C007** | **B** | Nguyen Van An | AN.NGUYEN@EXAMPLE.COM | +84 901 123 456 | HCM |
| **C008** | A | Lê Hoa | hoa@example.com | 0903334444 | HN |

Trong fixture:

- **C001 ↔ C002:** Email cùng canonical value và phone cùng canonical value; **gold label MATCH** do giả định có xác minh nghiệp vụ độc lập.
- **C004 ↔ C005:** Tương tự, **gold label MATCH**.
- **C001/C002 ↔ C003** và **C004/C005 ↔ C006:** Chỉ chung phone, có thể là shared/family phone, **không auto-link**; trong tập nhãn đánh giá giả lập có thể đặt NON_MATCH để kiểm thuật toán không gộp.
- **C007** tuy trùng email/phone với C001 nhưng **khác tenant**, không được tạo candidate xuyên tenant khi scope matching bị giới hạn theo tenant.
- **C008** không có blocking key trùng hồ sơ A khác, không phát sinh cặp ứng viên từ hai pass được xét.

**Gold labels trong bài là giả định test**, không chứng minh người thật giống/khác nhau. Trong production, nhãn cần có annotation guideline, nguồn thẩm quyền, reviewer agreement, quyền truy cập và validity period.

### 18.2. Chuẩn hóa phone/email dùng riêng cho ví dụ

```text
C001/C002/C003 normalized_phone = +84901123456
C004/C005/C006 normalized_phone = +84902223333
C007 normalized_phone = +84901123456 (TENANT-B)
C008 normalized_phone = +84903334444

C001/C002 normalized_email = an.nguyen@example.com
C004/C005 normalized_email = binh@example.com
C007 normalized_email = an.nguyen@example.com (TENANT-B)
C008 normalized_email = hoa@example.com
```

**Giới hạn quan trọng:** Tên/email/phone ở đây đã được chuẩn hóa **và kiểm thủ công trong fixture**, không phải công thức SQL có thể áp cho mọi nước/nhà cung cấp. Phone cần region/country parsing với định dạng, extension và invalid-number checks; email cần domain IDN, case policy và provider semantics. Không tự xóa dấu `+`/dấu chấm trong local-part hoặc chuyển mọi phone bắt đầu `0` thành `+84` khi không biết quốc gia.

### 18.3. Candidate pairs dự kiến

Có 8 hồ sơ nên nếu so toàn bộ sẽ có:

\[
\binom{8}{2}=28 \text{ cặp}.
\]

Theo tenant, A có 7 hồ sơ và B có 1:

\[
\binom{7}{2}+\binom{1}{2}=21 \text{ cặp hợp lệ}.
\]

Blocking **cùng tenant + cùng normalized email OR cùng normalized phone** tạo **6 cặp không trùng**:

| Pair | Blocking reason | Đánh giá ban đầu |
| --- | --- | --- |
| C001–C002 | Email + phone | Strong candidate, cần chính sách link |
| C001–C003 | Phone only | REVIEW/không tự gộp |
| C002–C003 | Phone only | REVIEW/không tự gộp |
| C004–C005 | Email + phone | Strong candidate, cần chính sách link |
| C004–C006 | Phone only | REVIEW/không tự gộp |
| C005–C006 | Phone only | REVIEW/không tự gộp |

Giảm số cặp:

\[
1-\frac{6}{28}\approx78{,}57\%
\quad\text{(so với toàn bộ 8 hồ sơ)};
\]
\[
1-\frac{6}{21}\approx71{,}43\%
\quad\text{(so với cặp cùng tenant được phép)}.
\]

**Không nói “đạt recall 100% trên thế giới” từ sáu cặp này.** Trong gold labels nhỏ có hai true matches và cả hai xuất hiện trong candidates; đó mới là **candidate recall 2/2=100% trên đúng tập nhãn fixture**. Một khách hàng đã đổi cả phone lẫn email có thể bị bỏ sót bởi blocking này.

## 19. PostgreSQL: lược đồ entity snapshot có normalized features

### 19.1. Vì sao lưu normalized features nhưng vẫn giữ raw?

Trong hệ production, có thể có nhiều phiên:

```text
entity_record_id + source_record_version
raw_name/email/phone reference
email_norm + normalization_rule_version
phone_norm + country/phone_parser_version
name_match_key + transliteration_version
matching_as_of / source_snapshot
classification/tenant/consent governance
```

Trong fixture chỉ tạo một bản của mỗi record, không modeling PII access layer. **Đây là dữ liệu tổng hợp**, không dùng nó làm mẫu lưu plaintext PII production.

### 19.2. Tạo bảng tám records

```sql
CREATE TABLE dq_scale_entity_records (
    record_id            TEXT PRIMARY KEY,
    tenant_id            TEXT NOT NULL,
    display_name         TEXT NOT NULL,
    email_raw            TEXT,
    phone_raw            TEXT,
    region_code          TEXT NOT NULL,
    email_norm           TEXT,
    phone_norm           TEXT,
    name_match_key       TEXT NOT NULL,
    normalization_version TEXT NOT NULL,
    source_record_version TEXT NOT NULL
);

INSERT INTO dq_scale_entity_records (
    record_id,tenant_id,display_name,
    email_raw,phone_raw,region_code,
    email_norm,phone_norm,name_match_key,
    normalization_version,source_record_version
) VALUES
(
    'C001','TENANT-A','Nguyễn Văn An',
    'an.nguyen@example.com','0901 123 456','HCM',
    'an.nguyen@example.com','+84901123456',
    'nguyen van an','demo-norm-v1','S1'
),
(
    'C002','TENANT-A','Nguyen Van An',
    'AN.NGUYEN@EXAMPLE.COM','+84 901 123 456','HCM',
    'an.nguyen@example.com','+84901123456',
    'nguyen van an','demo-norm-v1','S1'
),
(
    'C003','TENANT-A','Nguyễn Văn Ân',
    NULL,'0901123456','HCM',
    NULL,'+84901123456',
    'nguyen van an','demo-norm-v1','S1'
),
(
    'C004','TENANT-A','Trần Thị Bình',
    'binh@example.com','090 222 3333','HCM',
    'binh@example.com','+84902223333',
    'tran thi binh','demo-norm-v1','S1'
),
(
    'C005','TENANT-A','Tran Thi Binh',
    'BINH@EXAMPLE.COM','+84 90 222 3333','HCM',
    'binh@example.com','+84902223333',
    'tran thi binh','demo-norm-v1','S1'
),
(
    'C006','TENANT-A','Trần Bình',
    NULL,'0902223333','HCM',
    NULL,'+84902223333',
    'tran binh','demo-norm-v1','S1'
),
(
    'C007','TENANT-B','Nguyen Van An',
    'AN.NGUYEN@EXAMPLE.COM','+84 901 123 456','HCM',
    'an.nguyen@example.com','+84901123456',
    'nguyen van an','demo-norm-v1','S1'
),
(
    'C008','TENANT-A','Lê Hoa',
    'hoa@example.com','0903334444','HN',
    'hoa@example.com','+84903334444',
    'le hoa','demo-norm-v1','S1'
);
```

**Không áp normalizer tự động trong SQL ở đây** vì phone/email semantics thay đổi theo locale/provider. Việc record C003 có cùng `name_match_key` với C001 sau bỏ dấu chính là minh họa **canonical feature collision**, không phải bằng chứng cùng người.

### 19.3. Index theo tenant + từng blocking feature

```sql
CREATE INDEX dq_scale_entity_email_block_idx
ON dq_scale_entity_records (
    tenant_id,email_norm,record_id
)
WHERE email_norm IS NOT NULL;

CREATE INDEX dq_scale_entity_phone_block_idx
ON dq_scale_entity_records (
    tenant_id,phone_norm,record_id
)
WHERE phone_norm IS NOT NULL;
```

Không tạo index theo `email domain` đơn thuần rồi self-join triệu người dùng `gmail.com` trong một block. Index giúp truy cặp theo feature nếu có độ chọn lọc, nhưng cần đánh giá lookup strategy, statistics, storage và ingestion update overhead.

## 20. PostgreSQL: blocking nhiều lượt và dedup candidate pairs

### 20.1. Tạo bộ khóa blocking non-null, tenant-scoped

```sql
CREATE VIEW dq_scale_entity_block_keys AS
SELECT
    tenant_id,record_id,
    'EMAIL'::text AS block_kind,
    email_norm AS block_value
FROM dq_scale_entity_records
WHERE email_norm IS NOT NULL
  AND email_norm<>''
UNION ALL
SELECT
    tenant_id,record_id,
    'PHONE'::text AS block_kind,
    phone_norm AS block_value
FROM dq_scale_entity_records
WHERE phone_norm IS NOT NULL
  AND phone_norm<>'';
```

Với fixture, hai records mạnh thường xuất hiện trong cả email và phone passes. Cần giữ **loại evidence** nhưng chỉ tính **một candidate pair** khi tổng hợp.

### 20.2. Xem block distribution trước khi self-join

```sql
SELECT
    tenant_id,block_kind,block_value,
    COUNT(*) AS block_size,
    (
        COUNT(*)*(COUNT(*)-1)/2
    ) AS potential_pairs
FROM dq_scale_entity_block_keys
GROUP BY tenant_id,block_kind,block_value
HAVING COUNT(*)>1
ORDER BY potential_pairs DESC,tenant_id,block_kind;
```

**Kỳ vọng:** hai phone blocks của TENANT-A có size **3**, mỗi block sinh **3 cặp**; hai email blocks A có size **2**, mỗi block sinh **1 cặp**. Tổng candidate pair **occurrences** theo passes **3+3+1+1=8**, nhưng sau dedup còn **6 distinct pairs**.

Ở production, thay `block_value` bằng **an toàn metadata/token có quyền**, không đưa raw email/phone lên dashboard rộng; đo max size, P95/P99, số blocks có quá nhiều keys và chi phí pairwise trước khi chạy join.

### 20.3. Sinh evidence cho từng cặp theo block

```sql
CREATE VIEW dq_scale_candidate_evidence AS
SELECT
    a.tenant_id,
    a.record_id AS left_id,
    b.record_id AS right_id,
    a.block_kind,
    a.block_value
FROM dq_scale_entity_block_keys AS a
JOIN dq_scale_entity_block_keys AS b
  ON b.tenant_id=a.tenant_id
 AND b.block_kind=a.block_kind
 AND b.block_value=a.block_value
 AND b.record_id>a.record_id;
```

**Bộ so sánh** `b.record_id>a.record_id` chọn duy nhất thứ tự canonical theo ID để tránh cả (A,B) lẫn (B,A) ở cùng pass. Cần record IDs ổn định; không dùng vị trí row/offset có thể thay đổi sau repartition.

### 20.4. Hợp nhất bằng identity của cặp

```sql
CREATE VIEW dq_scale_candidate_pairs AS
SELECT
    tenant_id,left_id,right_id,
    COUNT(*) AS blocking_pass_hits,
    ARRAY_AGG(
        block_kind ORDER BY block_kind
    ) AS block_reasons
FROM dq_scale_candidate_evidence
GROUP BY tenant_id,left_id,right_id;
```

Giờ kiểm:

```sql
SELECT
    COUNT(*) AS unique_candidate_pairs,
    SUM(blocking_pass_hits) AS total_pass_hits,
    COUNT(*) FILTER (
        WHERE blocking_pass_hits=2
    ) AS pairs_found_by_both_passes
FROM dq_scale_candidate_pairs;
```

**Kỳ vọng:** `unique_candidate_pairs=6`, `total_pass_hits=8`, `pairs_found_by_both_passes=2` (C001–C002, C004–C005).

### 20.5. Kiểm danh sách cặp và không vượt tenant

```sql
SELECT
    tenant_id,left_id,right_id,
    blocking_pass_hits,block_reasons
FROM dq_scale_candidate_pairs
ORDER BY tenant_id,left_id,right_id;
```

Kỳ vọng sáu cặp đã nêu ở mục 18.3, **không có C007**. Nếu self-join chỉ theo `phone_norm` mà quên tenant, C007 có thể tạo cặp trái scope. Với cross-tenant matching được cho phép trong use case khác, phải có **authorization/consent/contract scope riêng**, không âm thầm gỡ predicate tenant.

### 20.6. Cái giá của blocking quá mạnh

Một bản ghi đã thay email và số điện thoại có thể không có shared block nào với hồ sơ cũ, dù tên/địa chỉ có bằng chứng. Cần kiểm **candidate recall trên ground truth độc lập**, cân nhắc thêm pass khác (token name+postcode, verified address, phonetic key...) và **đo hot-block cost**. Không tuyên “0 candidates ⇒ chắc chắn không cùng người”.

## 21. Feature comparison và quyết định hai giai đoạn

### 21.1. Phân biệt điểm số heuristic với xác suất

Một score chỉ để hướng dẫn fixture:

```text
normalized email equal and non-null: +5
normalized phone equal and non-null: +3
region equal:                       +1
name-match-key equal:               +1
```

Tổng tối đa 10. **Score 10 không có nghĩa xác suất cùng người 100%**. Nếu không có calibration và ground truth độc lập, không gắn nhãn “98,3% confidence” chỉ vì cộng vài trọng số.

### 21.2. SQL feature matrix cho candidate pairs

```sql
CREATE VIEW dq_scale_scored_candidates AS
SELECT
    p.tenant_id,p.left_id,p.right_id,
    p.block_reasons,
    (
        a.email_norm IS NOT NULL
        AND a.email_norm=b.email_norm
    ) AS same_email,
    (
        a.phone_norm IS NOT NULL
        AND a.phone_norm=b.phone_norm
    ) AS same_phone,
    (a.region_code=b.region_code) AS same_region,
    (
        a.name_match_key=b.name_match_key
    ) AS same_name_key,
    (
        CASE WHEN a.email_norm IS NOT NULL
               AND a.email_norm=b.email_norm
             THEN 5 ELSE 0 END
        + CASE WHEN a.phone_norm IS NOT NULL
                AND a.phone_norm=b.phone_norm
               THEN 3 ELSE 0 END
        + CASE WHEN a.region_code=b.region_code
               THEN 1 ELSE 0 END
        + CASE WHEN a.name_match_key=b.name_match_key
               THEN 1 ELSE 0 END
    ) AS demo_score
FROM dq_scale_candidate_pairs AS p
JOIN dq_scale_entity_records AS a
  ON a.tenant_id=p.tenant_id
 AND a.record_id=p.left_id
JOIN dq_scale_entity_records AS b
  ON b.tenant_id=p.tenant_id
 AND b.record_id=p.right_id;
```

### 21.3. Quyết định bảo thủ

```sql
SELECT
    left_id,right_id,
    same_email,same_phone,
    same_name_key,demo_score,
    CASE
        WHEN same_email AND same_phone
            THEN 'STRONG_CANDIDATE_APPROVAL_REQUIRED'
        ELSE 'MANUAL_REVIEW_NO_AUTO_MERGE'
    END AS decision
FROM dq_scale_scored_candidates
ORDER BY left_id,right_id;
```

**Kỳ vọng:**

| Pair | Email same | Phone same | Name key same | Score | Đề xuất |
| --- | --- | --- | --- | ---: | --- |
| C001–C002 | true | true | true | **10** | Strong candidate |
| C001–C003 | false | true | true | 5 | Review |
| C002–C003 | false | true | true | 5 | Review |
| C004–C005 | true | true | true | **10** | Strong candidate |
| C004–C006 | false | true | false | 4 | Review |
| C005–C006 | false | true | false | 4 | Review |

Những phone-only pairs **không auto-link**, dù một số có cùng name key sau bỏ dấu. **Strong candidate** cũng không được gọi “đã merge” khi chưa kiểm policy về shared email/phone, authority, reviewer hoặc stable ID. Trong fixture, nếu hai cặp strong được gold labels xác minh độc lập, mới có thể đánh `LINK_VERIFIED` theo workflow minh họa.

### 21.4. Vì sao exact email/phone đôi khi vẫn không đủ

Email có thể được chia sẻ bởi bộ phận hỗ trợ, thuê bao điện thoại có thể chuyển chủ, số liên lạc của gia đình có thể được nhập cho nhiều hồ sơ. Trong ngành ngân hàng/y tế hoặc master data nhạy cảm, **strong matching evidence không tự thay authoritative identifier verification**. Cần hiểu **entity type và hậu quả sai gộp**, không chỉ threshold.

## 22. Entity graph: cạnh giống nhau chưa chắc có tính bắc cầu

### 22.1. Cạm bẫy transitive closure

Giả sử:

```text
A ~ B: cùng email/phone được xác minh
B ~ C: cùng phone (chỉ review)

Không suy:
  A == C
```

Một thuật toán union-find nối tất cả edges có score trên ngưỡng thấp có thể tạo **gián tiếp false merge**: một số điện thoại dùng chung nối nhiều hộ gia đình/doanh nghiệp thành một cluster.

### 22.2. Hai lớp dữ liệu nên tách

| Lớp | Thành phần | Có được xuất bản như identity chính thức? |
| --- | --- | --- |
| Candidate graph | Cặp + features + score + evidence | **Không** |
| Verified link graph | Cặp đã qua policy/reviewer, versioned decisions | Chỉ theo business/authority rules |
| Cluster proposal | Thành phần liên thông/tập gợi ý | Không tự thành master ID |
| Approved entity cluster | ID ổn định, conflict checks, temporal validity | Có thể, nếu đúng quy trình |

Với dữ liệu có nguy cơ false merge cao, một cluster cần **pairwise consistency** hoặc constraints (khác authoritative national ID, khác tenant, bất tương thích tuổi/ngày sinh, ...), cùng **negative links/cannot-link** được lưu. Không dùng union-find như chứng minh bản chất cùng người.

### 22.3. Cluster versioning và unlink

Khi phát hiện một cạnh được duyệt sai, có thể phải **split cluster**. Cần giữ:

```text
source record IDs/versions
candidate edge IDs and block provenance
feature/normalization/model versions
reviewer/decision time and rationale
must-link / cannot-link policies
cluster_version and supersedes reference
consumer lineage and invalidation status
```

Nếu chỉ ghi `master_id` đè lên từng record và bỏ lịch sử, khó phục hồi các báo cáo/decisions bị ảnh hưởng bởi false merge.

## 23. Đo blocking recall, candidate precision và auto-link precision

### 23.1. Cần nhãn đúng từ nguồn độc lập với thuật toán

Một hệ thống thử nghiệm phải phân biệt:

```text
candidate generated?        -> blocking stage
pair similarity features?   -> comparison stage
algorithm recommendation?   -> decision stage
human/authoritative label?  -> independent ground truth
final approved link?        -> governed production action
```

Nếu gold labels được tạo bằng cách **lấy chính những cặp score cao** làm MATCH rồi kiểm lại model, số precision/recall sẽ bị **circular evaluation**. Trong fixture này, ta quy ước độc lập rằng **chỉ C001–C002 và C004–C005 thuộc cùng thực thể**, mọi cặp khác **trong cùng tenant** là NON_MATCH; đó là một **tập nhãn tổng hợp** để kiểm thuật toán, không phải bằng chứng con người thật.

### 23.2. Tạo gold labels cho toàn bộ 21 cặp được phép

```sql
CREATE TABLE dq_scale_gold_pairs (
    tenant_id    TEXT NOT NULL,
    left_id      TEXT NOT NULL,
    right_id     TEXT NOT NULL,
    gold_label   TEXT NOT NULL
        CHECK (gold_label IN ('MATCH','NON_MATCH')),
    label_ref    TEXT NOT NULL,
    PRIMARY KEY (tenant_id,left_id,right_id),
    CHECK (left_id<right_id)
);

-- Cặp nhãn được định nghĩa trước bởi người thiết kế
-- fixture tổng hợp, không suy ra từ candidate/score.
INSERT INTO dq_scale_gold_pairs (
    tenant_id,left_id,right_id,gold_label,label_ref
)
SELECT
    a.tenant_id,a.record_id,b.record_id,
    CASE
        WHEN (
            a.record_id='C001'
            AND b.record_id='C002'
        ) OR (
            a.record_id='C004'
            AND b.record_id='C005'
        ) THEN 'MATCH'
        ELSE 'NON_MATCH'
    END,
    'synthetic:gold-v1/' ||
        a.record_id || '-' || b.record_id
FROM dq_scale_entity_records AS a
JOIN dq_scale_entity_records AS b
  ON b.tenant_id=a.tenant_id
 AND b.record_id>a.record_id;
```

**Kỳ vọng:** 21 labeled same-tenant pairs, **2 MATCH** và **19 NON_MATCH**. Không có cặp cross-tenant trong oracle vì đó là **quy tắc scope** của fixture. Trong production, gold labels có thể cần blinded review, conflict adjudication, sampling frame, inter-rater agreement và temporal validity.

### 23.3. Candidate-generation metrics

```sql
WITH totals AS (
    SELECT
        COUNT(*) AS allowed_pairs,
        COUNT(*) FILTER (
            WHERE gold_label='MATCH'
        ) AS true_matches
    FROM dq_scale_gold_pairs
),
candidate_labels AS (
    SELECT
        COUNT(*) AS candidates,
        COUNT(*) FILTER (
            WHERE g.gold_label='MATCH'
        ) AS true_matches_captured
    FROM dq_scale_candidate_pairs AS p
    JOIN dq_scale_gold_pairs AS g
      ON g.tenant_id=p.tenant_id
     AND g.left_id=p.left_id
     AND g.right_id=p.right_id
)
SELECT
    t.allowed_pairs,c.candidates,
    t.true_matches,c.true_matches_captured,
    ROUND(
        100.0*c.true_matches_captured
        / NULLIF(t.true_matches,0),2
    ) AS candidate_recall_pct,
    ROUND(
        100.0*c.true_matches_captured
        / NULLIF(c.candidates,0),2
    ) AS candidate_precision_pct,
    ROUND(
        100.0*(t.allowed_pairs-c.candidates)
        / NULLIF(t.allowed_pairs,0),2
    ) AS pair_reduction_pct
FROM totals AS t CROSS JOIN candidate_labels AS c;
```

**Kỳ vọng:** `allowed_pairs=21`, `candidates=6`, `true_matches=2`, `captured=2`, **candidate recall=100%**, **candidate precision≈33,33%**, **pair reduction≈71,43%** — **chỉ trong gold-labeled fixture 8 hồ sơ**.

**Không nhầm candidate precision với độ chính xác auto-link.** Candidate precision 33,33% chỉ cho biết bao nhiêu trong các **cặp để xem xét** thực sự positive theo nhãn; một pipeline tốt thường cho nhiều candidates hơn true matches để giữ recall, sau đó lọc bằng scoring/review.

### 23.4. Auto-link proposal precision trước approval

```sql
WITH proposed AS (
    SELECT
        s.tenant_id,s.left_id,s.right_id
    FROM dq_scale_scored_candidates AS s
    WHERE s.same_email AND s.same_phone
)
SELECT
    COUNT(*) AS strong_proposals,
    COUNT(*) FILTER (
        WHERE g.gold_label='MATCH'
    ) AS gold_true_proposals,
    COUNT(*) FILTER (
        WHERE g.gold_label='NON_MATCH'
    ) AS gold_false_proposals
FROM proposed AS p
JOIN dq_scale_gold_pairs AS g
  ON g.tenant_id=p.tenant_id
 AND g.left_id=p.left_id
 AND g.right_id=p.right_id;
```

**Kỳ vọng:** 2 strong proposals, **2 true**, **0 false** trên fixture. Đây chưa phải “auto-merge verified” trong production; phải có link policy, consent/authority, review hoặc assurance gates phù hợp. Với chỉ hai examples, không thể suy model precision≈100% trên 100 triệu bản ghi thật.

### 23.5. Nếu auto-link mọi cặp chung phone

Trong fixture, **6 cặp** đều có phone bằng nhau, nhưng **chỉ hai là MATCH theo gold labels**. Một rule auto-link `same_phone=true` sẽ có **4 false positives** và precision `2/6≈33,33%`, dù candidate recall vẫn 100%. **False merge** thường gây hậu quả lớn hơn chỉ tạo một review task thừa.

### 23.6. Recall cần đo cả cặp không được tạo

Nếu chỉ review **các cặp đã sinh** rồi đo recall trong subset đó, false negatives nằm ngoài candidate set sẽ không bao giờ bị nhìn thấy. Cần có:

- Gold sample từ **toàn population** hoặc pairs được lấy theo sampling design có kiểm soát.
- Known-positive pairs bị mất vì thay email/phone.
- Hard negatives: shared phone/email, tên giống, household, reused contact.
- Tenant/locale/source strata và temporal drift.
- Recall bounds/uncertainty theo nhãn đã xác minh.

Không có gold coverage đầy đủ thì báo **candidate recall unknown outside reviewed frame**, không gắn 100% chỉ vì các pair trong block trông hợp lý.

## 24. Giới hạn số cặp và tối ưu nhiều tầng

### 24.1. Block-size budget có thể tính trước

```sql
WITH blocks AS (
    SELECT
        tenant_id,block_kind,block_value,
        COUNT(*)::numeric AS n
    FROM dq_scale_entity_block_keys
    GROUP BY tenant_id,block_kind,block_value
)
SELECT
    tenant_id,block_kind,
    COUNT(*) AS block_n,
    MAX(n) AS max_block_size,
    SUM(n*(n-1)/2) AS pair_occurrences_before_dedup
FROM blocks
GROUP BY tenant_id,block_kind
ORDER BY tenant_id,block_kind;
```

Đây là chi phí cặp **theo từng pass trước dedup**. Nếu cùng pair có trong hai passes, `SUM` sẽ đếm hai lần, còn số candidate distinct sau union nhỏ hơn; riêng câu thống kê này giúp dự báo work/shuffle.

### 24.2. Khi một block quá nóng

Không nên chỉ chạy:

```sql
-- ANTI-PATTERN nếu không có coverage/review:
WHERE block_size<=1000;
```

và gọi mọi cặp bị loại là **NO_MATCH**. Với các blocks > budget:

1. Ghi `BLOCK_OVER_BUDGET` với số items/potential pairs.
2. Xem key có **NULL/placeholder/generic shared value** không; nếu có, loại key đó khỏi blocker theo contract.
3. Bổ sung điều kiện đáng tin: region + name phonetic + verified age band, không dùng protected/sensitive attributes trái policy.
4. Thêm pass độc lập để giữ recall cho nhóm bị bỏ từ block lớn.
5. Có thể dùng ANN/LSH/vector retrieval khi phù hợp nhưng cần measured recall, tenant isolation, index version và exact verification của candidates.
6. Route khó sang sampling/manual review với status **UNASSESSED**, không auto negative.

### 24.3. Kỹ thuật thường dùng và yêu cầu xác minh

| Kỹ thuật | Lợi ích | Rủi ro cần test |
| --- | --- | --- |
| Exact block by normalized email | Precise candidate reduction | Shared/reused email; changed email missed |
| Phone block | Bắt format khác nhau | Family/business shared phone; null hot |
| Multiple blocking passes | Tăng candidate recall | Duplicate pair work, hot blocks |
| Sorted neighborhood | So những records gần nhau trên sort key | Không bảo đảm recall ngoài window |
| MinHash/LSH | Candidate retrieval cho tokens/sets | Approximate misses/collisions |
| ANN embedding retrieval | Tìm gần nghĩa/tên/địa chỉ | Drift, fairness, privacy, uncalibrated similarity |
| Exact verified identifiers | Strong match/no-match constraints | Authority/version/reassignment/errors |
| Incremental index | Tránh full recompute | Stale index, delete/retraction, watermarks |
| Human review | Chặn auto false merges khó | Throughput, bias và disagreement |

Không có kỹ thuật nào miễn yêu cầu **kiểm đúng scope, gold labels, rollback/unlink và evidence trace**.

### 24.4. So sánh cost theo pipeline

Tổng chi phí có thể tách:

\[
T_{\text{pipeline}}=
T_{\text{ingest/canonicalize}}
+T_{\text{index/block}}
+T_{\text{candidate pairs}}
+T_{\text{compare}}
+T_{\text{review}}
+T_{\text{publish}}.
\]

Một phương pháp giảm `T_compare` nhưng đẩy một triệu candidates vô nghĩa sang `T_review` **không tối ưu end-to-end**. Cần đo **total cost per verified match**, human workload và error harm, không chỉ CPU seconds.

## 25. Quản trị dữ liệu nhạy cảm khi đối sánh

### 25.1. Hash email/phone không tự làm dữ liệu vô danh

Email, phone thường có không gian giá trị thấp/dễ đoán; hash không khóa có thể bị dictionary attack. Kể cả HMAC/tokenization với secret, token giống nhau qua datasets vẫn **cho phép linkage**, nên vẫn có thể là dữ liệu có thể định danh trong bối cảnh. Cần:

- Phân loại và xác định lawful purpose cho matching.
- Tenant isolation/consent/scope trước candidate generation.
- HMAC/keyed tokenization với key management khi thích hợp.
- Không chia sẻ raw values/block keys với worker không cần biết.
- Kỳ hạn lưu raw/normalized features/candidate pairs/review evidence.
- Audit các lần export, manual review và merge/unlink.

**Không** sử dụng một hash chung toàn tổ chức để nối chéo tenant khi policy cấm, dù hash không lộ plaintext trực tiếp.

### 25.2. Blocking key có thể tiết lộ PII qua log

Đừng log:

```text
block_value=an.nguyen@example.com
block_value=+84901123456
candidate_pair=C001,C002 with raw identity data
```

ở kênh monitoring phổ thông. Có thể ghi aggregate:

```text
block_kind=EMAIL
tenant_scope=authorized_aggregate
block_size_bucket=2-5
candidate_pair_n=...
elapsed_seconds=...
normalization_version=demo-norm-v1
```

Record-level evidence nên ở restricted store, có TTL/ACL và policy xóa; ngay cả ID nội bộ có thể giúp liên kết về cá nhân nếu có registry.

### 25.3. Rủi ro false merge và cơ chế hoàn tác

Một false positive có thể:

- Nối lịch sử của hai khách hàng thành một account.
- Gửi báo cáo/notification nhầm người.
- Trộn customer eligibility, balance hoặc fraud flags.
- Làm sai KPI distinct customer counts.
- Gây khó khăn khi tách lại cluster vì downstream đã materialize.

Vì vậy, policy cần **two-person review** cho high-impact changes khi thích hợp, negative/cannot-link constraints, versioned entity graph, downstream invalidation plan và audit. Độ chính xác của **entity matching** thuộc chiều **chính xác/nhất quán/duy nhất**, không chỉ là “tính toán giống nhau bao nhiêu phần trăm”.

## 26. Kiểm chứng tối ưu bằng benchmark và kế hoạch triển khai

### 26.1. Một benchmark có ý nghĩa cần cùng dữ liệu và hợp đồng

Nên cố định:

```text
input snapshot and expected manifest
tenant/namespace/version distribution
canonicalization and matching rules
hardware, storage and network budget
DB/Java/runtime/library versions
indexes, partitions, cache warm/cold
concurrent ingestion and query load
query parameters and evaluation cutoff
gold labels and required quality gates
```

So:

- Baseline **exact** (e.g. full group audit).
- Candidate optimized (index/incremental/blocking).
- Row-level/finding-level result equality ở phạm vi exact.
- Pair-generation recall trên labels, false positives, review volume.
- Wall-clock, CPU, I/O, temp spill, memory peak, network bytes.
- Repeat runs, P50/P95/P99, variability và warm/cold behavior.

Nếu chỉ đo một truy vấn với bảng 15 rows trong fixture, **không thể suy throughput trên 100 triệu rows**.

### 26.2. Có thể đạt cùng latency nhưng coverage khác

Một pipeline chạy 1 phút có thể kiểm 100% snapshot; pipeline khác 30 giây nhưng bỏ 10% cold partitions. Cần:

```text
evaluation_scope_start/end
expected_partitions
observed/verified partitions
number of records/keys assessed
number failed/unassessed/skipped
exact vs sampled or estimated
as_of / watermark
timeliness SLO and freshness
```

**Thời gian ngắn hơn không đồng nghĩa chất lượng tốt hơn** nếu không so các tập dữ liệu/rules tương đương.

### 26.3. Canaries và dual-run

Khi thay thuật toán từ full group scan sang incremental state hoặc thay blocking:

1. Pin source snapshot và canonicalization version.
2. Chạy song song old/new trên **một cửa sổ có nhãn/expected frame**.
3. Diff exact duplicate key sets/counts, conflict cases và missing partitions.
4. Diff candidate pairs/approved links; đo recall loss và new false-merge risks.
5. Có threshold/rollback conditions được duyệt.
6. Chuyển dần scope, quan sát skew/latency/coverage.
7. Ghi versioned findings và audit decision. Không overwrite lịch sử.

### 26.4. Không báo gain mơ hồ

Ví dụ báo cáo benchmark đúng:

```text
Input: 10M versioned records, snapshot S-v3
Baseline: full exact grouping, 100% partitions assessed
Optimized: incremental + global key state
Correctness: exact duplicate/conflict key sets equal
Performance: measured P95 wall time and resource usage
Constraints: replay horizon 90d, no unassessed partitions
Known gaps: NONE within benchmark scope
```

Những chỗ `measured` phải được thay bằng **số đo có nguồn thật** trong benchmark; không bịa P95, số cores hoặc speedup trong bài minh họa. Nếu key-state đã bị expire trước replay horizon, không được tuyên equal correctness dù latency đạt.

## 27. Java 17+: kiểm duy nhất và sinh cặp đối sánh có giới hạn

Ví dụ sau dùng **JDK 17** thuần, không cần DB driver hay thư viện ngoài. Nó dựng **15 emissions** của fixture A và **8 entity records** của fixture B rồi:

1. Đếm **invalid keys, duplicate groups, extra rows, value conflicts và canonical spelling variants**.
2. So tập canonical logical keys với **manifest độc lập**.
3. Tạo email/phone blocking keys **cùng tenant và non-null**.
4. Sinh cặp chỉ một lần theo `left_id<right_id`, gộp evidence từ nhiều passes.
5. So feature chính xác trong fixture và phân loại `STRONG_CANDIDATE` hoặc `REVIEW`.
6. So với **gold positives tổng hợp đã khai báo trước**.
7. Ném assertion nếu kết quả lệch những giá trị kỳ vọng.

**Không có code nào tự thực hiện merge người dùng, xóa bản ghi hay gửi dữ liệu ra ngoài.** Bản demo giữ các nhóm trong memory vì dữ liệu nhỏ; để xử lý thực tế theo stream cần external sort/state store và bounded candidate budgets như giải thích ở mục 28.

### 27.1. Mã Java hoàn chỉnh

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class LargeScaleUniquenessMatchingDemo {
    record Emission(
        int rowId,
        String tenant,
        String rawOrderId,
        String version,
        long amountCents
    ) {}

    record OrderKey(
        String tenant,
        String orderId,
        String version
    ) {}

    record UniquenessSummary(
        int receivedRows,
        int eligibleRows,
        int invalidKeyRows,
        int distinctKeys,
        int duplicateGroups,
        int extraRows,
        int conflictingAmountGroups,
        int rawSpellingVariantGroups,
        boolean expectedKeysMatch
    ) {}

    record Entity(
        String id,
        String tenant,
        String emailNorm,
        String phoneNorm,
        String nameMatchKey,
        String region
    ) {}

    record BlockKey(
        String tenant,
        String kind,
        String value
    ) {}

    record PairKey(
        String tenant,
        String leftId,
        String rightId
    ) {
        PairKey {
            if (leftId.compareTo(rightId)>=0) {
                throw new IllegalArgumentException(
                    "Canonical pair requires left < right"
                );
            }
        }
    }

    record PairFeatures(
        boolean sameEmail,
        boolean samePhone,
        boolean sameRegion,
        boolean sameName,
        int score
    ) {
        boolean strongCandidate() {
            return sameEmail && samePhone;
        }
    }

    record MatchingSummary(
        long allGlobalPairs,
        long allowedSameTenantPairs,
        int blockingPassHits,
        int distinctCandidatePairs,
        int truePositiveGoldPairs,
        int capturedTruePositivePairs,
        int strongCandidatePairs,
        int strongCandidateTruePositives,
        int reviewPairs
    ) {}

    static String trimSpaces(String raw) {
        if (raw==null) {
            return null;
        }
        // Align with PostgreSQL BTRIM(raw_order_id)
        // for this fixture: remove ASCII SPACE U+0020
        // only; keep other characters unchanged.
        int start=0;
        int end=raw.length();
        while (start<end && raw.charAt(start)==' ') {
            start++;
        }
        while (end>start && raw.charAt(end-1)==' ') {
            end--;
        }
        return start==end
            ? null : raw.substring(start,end);
    }

    static List<Emission> rawFixture() {
        return List.of(
            new Emission(1,"TENANT-A","O-100","V1",10000),
            new Emission(2,"TENANT-A","O-100","V1",10000),
            new Emission(3,"TENANT-A","O-101","V1",20000),
            new Emission(4,"TENANT-A","O-102","V1",15000),
            new Emission(5,"TENANT-B","O-100","V1",9000),
            new Emission(6,"TENANT-A","O-103","V1",7000),
            new Emission(7,"TENANT-A","O-104","V1",8000),
            new Emission(8,"TENANT-A","O-104","V1",8200),
            new Emission(9,"TENANT-A","O-105","V1",6000),
            new Emission(10,"TENANT-A","O-105","V2",6500),
            new Emission(11,"TENANT-A","O-106","V1",4000),
            new Emission(12,"TENANT-A","O-107","V1",5000),
            new Emission(13,"TENANT-A"," O-107 ","V1",5000),
            new Emission(14,"TENANT-A","O-108","V1",3000),
            new Emission(15,"TENANT-A",null,"V1",1234)
        );
    }

    static Set<OrderKey> expectedManifest() {
        // Independent synthetic manifest. Never derive
        // expected keys from incoming emissions!
        return Set.of(
            new OrderKey("TENANT-A","O-100","V1"),
            new OrderKey("TENANT-A","O-101","V1"),
            new OrderKey("TENANT-A","O-102","V1"),
            new OrderKey("TENANT-B","O-100","V1"),
            new OrderKey("TENANT-A","O-103","V1"),
            new OrderKey("TENANT-A","O-104","V1"),
            new OrderKey("TENANT-A","O-105","V1"),
            new OrderKey("TENANT-A","O-105","V2"),
            new OrderKey("TENANT-A","O-106","V1"),
            new OrderKey("TENANT-A","O-107","V1"),
            new OrderKey("TENANT-A","O-108","V1")
        );
    }

    static UniquenessSummary audit(
        List<Emission> rows,
        Set<OrderKey> expected,
        boolean canonical
    ) {
        Map<OrderKey,List<Emission>> groups =
            new LinkedHashMap<>();
        int invalid=0;

        for (Emission row : rows) {
            String normalized=trimSpaces(row.rawOrderId());
            if (normalized==null) {
                invalid++;
                continue;
            }
            String keyText = canonical
                ? normalized : row.rawOrderId();
            OrderKey key = new OrderKey(
                row.tenant(),keyText,row.version()
            );
            groups.computeIfAbsent(
                key,k -> new ArrayList<>()
            ).add(row);
        }

        int duplicateGroups=0;
        int extraRows=0;
        int amountConflicts=0;
        int spellingVariants=0;
        for (List<Emission> group : groups.values()) {
            if (group.size()>1) {
                duplicateGroups++;
                extraRows += group.size()-1;
                Set<Long> amounts = new HashSet<>();
                Set<String> spellings = new HashSet<>();
                for (Emission row : group) {
                    amounts.add(row.amountCents());
                    spellings.add(row.rawOrderId());
                }
                if (amounts.size()>1) amountConflicts++;
                if (spellings.size()>1) spellingVariants++;
            }
        }

        Set<OrderKey> actual=groups.keySet();
        boolean allExpected = canonical
            && actual.equals(expected);
        return new UniquenessSummary(
            rows.size(),rows.size()-invalid,
            invalid,groups.size(),duplicateGroups,
            extraRows,amountConflicts,
            spellingVariants,allExpected
        );
    }

    static List<Entity> entityFixture() {
        // Normalized features are approved synthetic
        // fixtures, NOT universal phone/email parsers.
        return List.of(
            new Entity(
                "C001","TENANT-A",
                "an.nguyen@example.com","+84901123456",
                "nguyen van an","HCM"
            ),
            new Entity(
                "C002","TENANT-A",
                "an.nguyen@example.com","+84901123456",
                "nguyen van an","HCM"
            ),
            new Entity(
                "C003","TENANT-A",
                null,"+84901123456",
                "nguyen van an","HCM"
            ),
            new Entity(
                "C004","TENANT-A",
                "binh@example.com","+84902223333",
                "tran thi binh","HCM"
            ),
            new Entity(
                "C005","TENANT-A",
                "binh@example.com","+84902223333",
                "tran thi binh","HCM"
            ),
            new Entity(
                "C006","TENANT-A",
                null,"+84902223333",
                "tran binh","HCM"
            ),
            new Entity(
                "C007","TENANT-B",
                "an.nguyen@example.com","+84901123456",
                "nguyen van an","HCM"
            ),
            new Entity(
                "C008","TENANT-A",
                "hoa@example.com","+84903334444",
                "le hoa","HN"
            )
        );
    }

    static PairKey pair(Entity a,Entity b) {
        if (!a.tenant().equals(b.tenant())
                || a.id().equals(b.id())) {
            throw new IllegalArgumentException(
                "Pair must be distinct and same-tenant"
            );
        }
        return a.id().compareTo(b.id())<0
            ? new PairKey(a.tenant(),a.id(),b.id())
            : new PairKey(a.tenant(),b.id(),a.id());
    }

    static Map<PairKey,Set<String>> candidates(
        List<Entity> entities,
        long maxPairsPerBlock
    ) {
        Map<BlockKey,List<Entity>> blocks =
            new HashMap<>();
        for (Entity e : entities) {
            if (e.emailNorm()!=null
                    && !e.emailNorm().isBlank()) {
                blocks.computeIfAbsent(
                    new BlockKey(
                        e.tenant(),"EMAIL",e.emailNorm()
                    ),k -> new ArrayList<>()
                ).add(e);
            }
            if (e.phoneNorm()!=null
                    && !e.phoneNorm().isBlank()) {
                blocks.computeIfAbsent(
                    new BlockKey(
                        e.tenant(),"PHONE",e.phoneNorm()
                    ),k -> new ArrayList<>()
                ).add(e);
            }
        }

        Map<PairKey,Set<String>> result =
            new LinkedHashMap<>();
        for (var entry : blocks.entrySet()) {
            List<Entity> group=entry.getValue();
            long n=group.size();
            long pairs=n*(n-1)/2;
            if (pairs>maxPairsPerBlock) {
                // Do not silently drop. Production
                // must record UNASSESSED_HOT_BLOCK and
                // schedule alternative candidate passes.
                throw new IllegalStateException(
                    "BLOCK_OVER_BUDGET: "
                    + entry.getKey().kind()
                );
            }
            for (int i=0;i<group.size();i++) {
                for (int j=i+1;j<group.size();j++) {
                    PairKey key=pair(
                        group.get(i),group.get(j)
                    );
                    result.computeIfAbsent(
                        key,k -> new LinkedHashSet<>()
                    ).add(entry.getKey().kind());
                }
            }
        }
        return result;
    }

    static PairFeatures features(Entity a,Entity b) {
        boolean sameEmail = a.emailNorm()!=null
            && a.emailNorm().equals(b.emailNorm());
        boolean samePhone = a.phoneNorm()!=null
            && a.phoneNorm().equals(b.phoneNorm());
        boolean sameRegion = a.region().equals(b.region());
        boolean sameName = a.nameMatchKey()
            .equals(b.nameMatchKey());
        int score = (sameEmail?5:0)
            + (samePhone?3:0)
            + (sameRegion?1:0)
            + (sameName?1:0);
        return new PairFeatures(
            sameEmail,samePhone,
            sameRegion,sameName,score
        );
    }

    static long choose2(long n) {
        return n*(n-1)/2;
    }

    static MatchingSummary evaluateMatching(
        List<Entity> entities,
        Map<PairKey,Set<String>> candidates,
        Set<PairKey> positiveGold
    ) {
        Map<String,Long> tenantSizes = new HashMap<>();
        Map<String,Entity> byId = new HashMap<>();
        for (Entity e : entities) {
            tenantSizes.merge(
                e.tenant(),1L,Long::sum
            );
            if (byId.putIfAbsent(e.id(),e)!=null) {
                throw new IllegalArgumentException(
                    "Duplicate record ID"
                );
            }
        }

        long allowedPairs=0;
        for (long n : tenantSizes.values()) {
            allowedPairs += choose2(n);
        }

        int passHits=0,capturedPos=0;
        int strong=0,strongTrue=0,review=0;
        for (var entry : candidates.entrySet()) {
            PairKey key=entry.getKey();
            passHits+=entry.getValue().size();
            if (positiveGold.contains(key)) capturedPos++;
            Entity a=byId.get(key.leftId());
            Entity b=byId.get(key.rightId());
            PairFeatures f=features(a,b);
            if (f.strongCandidate()) {
                strong++;
                if (positiveGold.contains(key)) strongTrue++;
            } else {
                review++;
            }
            System.out.printf(
                "%s-%s score=%d reasons=%s "
                    + "decision=%s%n",
                key.leftId(),key.rightId(),
                f.score(),entry.getValue(),
                f.strongCandidate()
                    ? "STRONG_CANDIDATE"
                    : "REVIEW"
            );
        }
        return new MatchingSummary(
            choose2(entities.size()),allowedPairs,
            passHits,candidates.size(),
            positiveGold.size(),capturedPos,
            strong,strongTrue,review
        );
    }

    static Set<PairKey> goldPositives() {
        // Independent synthetic labels for this fixture.
        return Set.of(
            new PairKey("TENANT-A","C001","C002"),
            new PairKey("TENANT-A","C004","C005")
        );
    }

    static void expect(
        String label,long observed,long expected
    ) {
        if (observed!=expected) {
            throw new AssertionError(
                label + ": expected=" + expected
                    + " observed=" + observed
            );
        }
    }

    static void expectTrue(
        String label,boolean actual
    ) {
        if (!actual) {
            throw new AssertionError(label);
        }
    }

    public static void main(String[] args) {
        List<Emission> rows=rawFixture();
        Set<OrderKey> expected=expectedManifest();

        UniquenessSummary raw=audit(rows,expected,false);
        UniquenessSummary normalized=
            audit(rows,expected,true);

        expect("received",raw.receivedRows(),15);
        expect("eligible",raw.eligibleRows(),14);
        expect("invalid",raw.invalidKeyRows(),1);
        expect("raw exact distinct",raw.distinctKeys(),12);
        expect("raw duplicate groups",raw.duplicateGroups(),2);
        expect("raw extra rows",raw.extraRows(),2);
        expect("canonical distinct",normalized.distinctKeys(),11);
        expect(
            "canonical duplicates",normalized.duplicateGroups(),3
        );
        expect("canonical extra",normalized.extraRows(),3);
        expect(
            "amount conflicts",
            normalized.conflictingAmountGroups(),1
        );
        expect(
            "raw spelling variants",
            normalized.rawSpellingVariantGroups(),1
        );
        expectTrue(
            "manifest coverage",normalized.expectedKeysMatch()
        );
        System.out.println(
            "exact: eligible=14 distinct=12 "
                + "duplicates=2 extra=2 invalid=1"
        );
        System.out.println(
            "canonical: eligible=14 distinct=11 "
                + "duplicates=3 extra=3 conflicts=1 "
                + "spelling_variants=1 manifest_match=true"
        );

        List<Entity> entityRecords=entityFixture();
        Map<PairKey,Set<String>> pairs =
            candidates(entityRecords,1000);
        MatchingSummary summary=evaluateMatching(
            entityRecords,pairs,goldPositives()
        );

        expect("global pairs",summary.allGlobalPairs(),28);
        expect(
            "same-tenant possible",
            summary.allowedSameTenantPairs(),21
        );
        expect(
            "blocking hits",summary.blockingPassHits(),8
        );
        expect(
            "unique candidate pairs",
            summary.distinctCandidatePairs(),6
        );
        expect(
            "gold positives",summary.truePositiveGoldPairs(),2
        );
        expect(
            "captured positives",
            summary.capturedTruePositivePairs(),2
        );
        expect(
            "strong pairs",summary.strongCandidatePairs(),2
        );
        expect(
            "strong true",
            summary.strongCandidateTruePositives(),2
        );
        expect("review pairs",summary.reviewPairs(),4);

        System.out.println(
            "matching: global_pairs=28 allowed_pairs=21"
                + " pass_hits=8 candidates=6"
                + " gold_positives=2 captured=2"
                + " strong=2 review=4"
        );
    }
}
```

### 27.2. Kết quả tóm tắt kỳ vọng

```text
exact: eligible=14 distinct=12 duplicates=2 extra=2 invalid=1
canonical: eligible=14 distinct=11 duplicates=3 extra=3
           conflicts=1 spelling_variants=1 manifest_match=true

Candidate pairs (order of map iteration not guaranteed):
  C001-C002  score=10  STRONG_CANDIDATE
  C001-C003  score=5   REVIEW
  C002-C003  score=5   REVIEW
  C004-C005  score=10  STRONG_CANDIDATE
  C004-C006  score=4   REVIEW
  C005-C006  score=4   REVIEW

matching: global_pairs=28 allowed_pairs=21
          pass_hits=8 candidates=6
          gold_positives=2 captured=2 strong=2 review=4
```

Java `HashMap` không bảo đảm thứ tự in từng cặp hoặc thứ tự `Set` reasons; **không so output string nguyên văn** để kiểm fixture, mà kiểm pair sets, counts và decision fields.

### 27.3. Giới hạn sản phẩm demo so với hệ thống lớn

| Demo | Production cần bổ sung |
| --- | --- |
| Dựng 15/8 records trong memory | Stream/file ingestion, immutable source snapshots, manifests |
| `Map<Key,List<Row>>` không giới hạn memory | External sort, bounded accumulators/state store |
| Manual phone/email normalized fixture | Approved parser/version, test corpus, invalid formats |
| Gold matches từ fixture | Independent labeled evaluation across population |
| Score heuristic | Calibration, thresholds theo use case, review/approval |
| Throw khi hot block | Resumable tasks/alternate blocking, coverage metrics |
| Không dùng nguồn phân tán | Partition ownership, shuffle metrics, retries |
| Không thực thi output merge | Governed cluster versions, cannot-link, rollback |
| Không kiểm identity provider | Tenant authorization, privacy boundaries, encryption |
| Không có SQL driver | Transactional final sink, idempotency/lineage/audit |

**Không suy từ ví dụ nhỏ rằng map giữ mọi raw rows là thuật toán phù hợp cho hàng trăm triệu dòng**. Phần tiếp theo mô tả cách chuyển sang xử lý có giới hạn bộ nhớ.

## 28. Java 17 ở quy mô lớn: external sort, group streaming và checkpoint

### 28.1. Vì sao `Map<Key,List<Row>>` không scale tuyến tính tốt?

Trong Java demo, mỗi item được giữ trong một `List<Emission>` của một `Map`. Với hàng chục triệu records, bộ nhớ bao gồm object headers, hash buckets, strings, lists, GC overhead và duplicate object references; tổng có thể lớn hơn rất nhiều raw payload bytes. Tăng heap không tự giải quyết skew/cross-worker state consistency.

### 28.2. Thiết kế streaming sorted groups

Một kiến trúc có thể:

1. Đọc records tuần tự từ raw source qua parser có bounds.
2. Tính canonical key và ghi vào **spillable sorted runs** theo `(tenant,canonical_key,version,source_event_id)`; lưu references chứ không cần giữ raw bytes trong heap.
3. External merge sort hoặc dùng index scan **đã sort theo key**.
4. Với mỗi key, giữ accumulator:
   - `count` tổng;
   - `first observed amount` và `conflict flag`;
   - số raw spelling variants (nếu yêu cầu exact, dùng set hoặc spillable structure);
   - bounded evidence refs/sample;
   - source version/rule id.
5. Khi key đổi, **flush finding/evidence** rồi đặt lại accumulator.
6. Đối soát expected manifest sorted keys với actual sorted keys bằng **merge join**.
7. Checkpoint nguồn/sort segments và output finding transaction id; retry idempotent.

Tại thời điểm scan group, memory phụ thuộc **accumulator của một key**, không phải toàn bộ record rows. Tuy nhiên nếu một key có hàng triệu **distinct content variants**, lưu mọi variants trong RAM vẫn tràn; dùng bounded samples + exact spillable variant audit khi cần conclusive classification.

### 28.3. Pseudocode duy nhất về xử lý nhóm theo thứ tự

```java
// Illustrative streaming pattern: sorted iterator supplied
// by external sort / index; no external I/O in snippet.
OrderKey currentKey = null;
long count = 0;
Long firstAmount = null;
boolean amountConflict = false;

for (Emission row : sortedCanonicalRows) {
    OrderKey key = canonicalKeyOf(row);
    if (!key.equals(currentKey)) {
        if (currentKey != null) {
            emitGroupSummary(
                currentKey,count,amountConflict
            );
        }
        currentKey = key;
        count = 0;
        firstAmount = null;
        amountConflict = false;
    }
    count++;
    if (firstAmount == null) {
        firstAmount = row.amountCents();
    } else if (firstAmount != row.amountCents()) {
        amountConflict = true;
    }
}
if (currentKey != null) {
    emitGroupSummary(currentKey,count,amountConflict);
}
```

**Đây là pseudocode minh họa, không đứng một mình để biên dịch** vì cần `sortedCanonicalRows`, `canonicalKeyOf` và `emitGroupSummary` do pipeline cung cấp. Input phải **được sort đúng và đầy đủ**, NULL keys xử lý riêng. Nếu thiếu một sorted segment/partition, thuật toán vẫn nhanh nhưng không được PASS. Số đếm long cần có overflow handling và trạng thái source completeness.

### 28.4. Chứng cứ và memory budget

Đối với mỗi duplicated key, có thể giữ:

```text
tenant,logical key,source version
first_seen_at,last_seen_at
total_emission_count
distinct content variants summary
sample of evidence row IDs (bounded)
full evidence ref to spillable store
rule and normalization version
run/checkpoint/partition coverage
```

Nếu chỉ giữ hai sample rows mà nói “đã kiểm đúng hai emissions” trong khi count=5.000 thì sai về mức độ kiểm. Giữ **exact count**, bounded samples và tham chiếu để truy đầy đủ trong phạm vi retention.

### 28.5. Checkpoint nên theo logical progress có integrity

Không lưu mỗi “đã xử lý 4 triệu dòng” rồi cho rằng resume đúng: cần **source object/version, partition/offset, sort run digest, canonical rule version, last committed key, outbox/finding commit status**. Khi retry, tránh phát lại cùng finding thành nhiều findings được tính riêng. Định nghĩa idempotency key chẳng hạn `(evaluation_run_id,rule_id,tenant,canonical_key,version)`.

## 29. Dashboard giám sát tính đúng và tài nguyên

### 29.1. Không chỉ theo rows/s

| Metric | Grain/đơn vị | Ý nghĩa |
| --- | --- | --- |
| `source_rows_expected` | Manifest/snapshot rows | Mẫu số nguồn có authority |
| `source_rows_observed` | Emissions trong scope | Kiểm completeness và capture |
| `non_null_eligible_rows` | Records | Số đủ điều kiện exact uniqueness |
| `invalid_key_rows` | Records | NULL/blank/bad canonical keys |
| `distinct_logical_key_n` | Canonical keys/versions | Số keys đã kiểm |
| `duplicate_key_group_n` | Distinct logical groups | Nhóm multiplicity >1 |
| `extra_emission_rows_n` | Emission rows | Tổng số hàng dư so với một dòng/key |
| `content_conflict_group_n` | Distinct groups | Cùng key khác amount/source content |
| `normalization_collision_group_n` | Distinct groups | Nhiều raw forms cùng canonical key |
| `source_identity_missing_n` | Expected key set | Chưa thấy các khóa nguồn kỳ vọng |
| `source_identity_unexpected_n` | Actual key set | Khóa ngoài manifest |
| `evaluation_coverage_pct` | Expected partitions/files/rules | Phần phạm vi đã kiểm kết luận |
| `candidate_pair_n` | Unique pairs per stage | Workload matching sau dedup |
| `blocking_pass_hit_n` | Pair occurrences | Có thể > candidate_pair_n |
| `max_block_size` | Records per block | Dấu hiệu skew/hot bucket |
| `pair_reduction_pct` | Comparison population | Có ghi mẫu số toàn bộ/same tenant |
| `candidate_recall_pct` | Independently labeled true links | Độ phủ matching trên gold frame |
| `auto_link_precision_pct` | Verified proposals | False-merge risk trong scope nhãn |
| `manual_review_backlog_n` | Candidate pairs | Workload người kiểm |
| `throughput_records_per_sec` | Rows/s | Capacity, không có nghĩa quality PASS |
| `shuffle_bytes_n` | Bytes/network | Network cost |
| `sort_spill_bytes_n` | Bytes/temp | Memory/I/O pressure |
| `query_p95_seconds` | Evaluation runs | Tail latency |
| `index_state_freshness_seconds` | State snapshot | Stale incremental index |

**Đừng dùng raw email/phone/customer_id làm metric labels.** Với các nhóm nhỏ, tổng hợp theo tenant cũng có thể nhạy cảm; phân quyền và small-cell suppression theo policy.

### 29.2. Công thức dashboard cần mẫu số chính xác

Tỷ lệ extra rows trong fixture:

\[
\text{extra-emission share}=\frac{3}{14}\approx21{,}43\%.
\]

Tỷ lệ duplicated canonical groups:

\[
\text{duplicate-group share}=\frac{3}{11}\approx27{,}27\%.
\]

Tỷ lệ candidate pair reduction trên same-tenant:

\[
\text{pair reduction}=\frac{21-6}{21}\approx71{,}43\%.
\]

Tất cả **không** đồng nghĩa tỷ lệ khách hàng thực bị gộp sai. Muốn đo false merge thực cần audited decisions và independent identity evidence.

### 29.3. Năm trạng thái không được ép về 0/1

```text
PASS_EXACT_FULL_SCOPE
FAIL_EXACT_CONTRACT
UNASSESSED_SOURCE_OR_PARTITION
EVALUATION_ERROR
APPROXIMATE_ONLY_NOT_RELEASE_GRADE
```

Một HLL estimate hoặc sample clean không được hiển thị `PASS_EXACT_FULL_SCOPE`. Nếu incremental state index **stale/unknown**, kết quả không được suy “0 duplicates”, và pipeline cần fail closed đối với critical publish gates.

### 29.4. Độ trễ tăng chưa chắc vì thuật toán tệ

Phân tích:

- Tổng input rows và distinct keys có đổi?
- Phân phối hot keys, NULL/placeholder có tăng?
- Có thêm partitions và cross-tenant source mix?
- Canonicalization rule v2 làm nhiều keys collide hơn?
- DB statistics/index bloat, cache, disk throughput có đổi?
- Tăng concurrent producers/retries hay sink conflicts?
- Gold samples/reviewers có cùng sampling frame?
- Có downstream manual-review queue backlog không?

Nếu chỉ nhìn query P95 mà không xem data distribution và coverage, một optimization có thể “thành công” vì skip hẳn partition khó nhất.

## 30. Runbook chẩn đoán sự cố hiệu năng hoặc độ đúng

### 30.1. Khi exact uniqueness scan quá chậm

1. Pin **run_id, snapshot/version, manifest, key contract, canonical rule** và số dòng nguồn.
2. Kiểm **expected partitions/files** có đủ và không có ingestion lag.
3. Chạy plan inspection được phê duyệt, xem `Seq Scan/HashAggregate/Sort`, temp spill, actual rows, buffer reads và I/O.
4. Profiling key distribution: cardinality, NULL rate, max key frequency, skew.
5. Thử index/partition pruning/local preaggregate trên cùng snapshot có thể so kết quả.
6. So exact group sets/counts với baseline; không chỉ xem execution time.
7. Chọn plan dựa trên **end-to-end throughput, memory, concurrency và index write cost**.
8. Lưu benchmark evidence, fallback/rollback criteria; chỉ promote khi correctness equal trong tested scope.

### 30.2. Khi candidate pairs bùng nổ

1. Query block sizes trước self-join và tính \(\sum n_b(n_b-1)/2\).
2. Xác định hot key có phải NULL/placeholder, generic email, shared phone hoặc tên quá phổ biến.
3. Kiểm normalization v1/v2 có vừa gộp nhiều raw forms không.
4. Thêm blocking pass/secondary keys có căn cứ, kiểm candidate recall trên independent gold frame.
5. Nếu tạm cap block, ghi **unassessed pairs/blocks** và ảnh hưởng recall; không tự gán NO_MATCH.
6. Chuyển các cặp score thấp chưa đủ chứng cứ sang review/unknown, không forced merge.
7. Giám sát candidate work và reviewer SLA tách biệt.

### 30.3. Khi phát hiện false entity merge

1. **Ngừng propagation** của cluster version bị nghi vấn theo policy.
2. Bảo toàn source record versions, candidate edges, feature/model/normalization versions, approval history.
3. Kiểm root evidence của mọi edge trong cluster; đặc biệt các cạnh chỉ shared phone/name.
4. Xác định impacted derived data products, master IDs, reports/permissions và consumers.
5. Đưa vào `CANNOT_LINK` nếu có bằng chứng và được phê duyệt; tạo **cluster correction version**.
6. Rebuild/invalidate downstream outputs có xác nhận, không silent overwrite history.
7. Thêm regression hard negatives vào gold evaluation và test threshold/cluster logic.
8. Giữ trạng thái unknown khi một edge chưa xác minh.

### 30.4. Khi bản ghi mới trùng với history registry

```text
Incoming key = tenant/order/version
  -> exact active/history lookup
  -> same event idempotency key?
       yes + same content: dedupe retry with evidence
       yes + conflicting content: integrity conflict
       no + approved new version: apply CDC policy
       no + same version: investigate duplicate/conflict
       state unavailable: cannot certify global uniqueness
```

Không coi **same-key** luôn là bản ghi lỗi nghiệp vụ: có thể là retry delivery, approved replay hoặc CDC mutation. Nhưng cũng không coi **any retry** an toàn: cùng event ID mà payload khác là dấu hiệu integrity violation.

### 30.5. Khi một partition không được quét

Nếu có 100 expected partitions nhưng chỉ 99 được đọc và 99 không có duplicates:

```text
Partition coverage: 99/100 (99%)
Exact uniqueness for 99 read partitions: may PASS locally
Global full-scope uniqueness: UNASSESSED / NOT VERIFIED
Required critical release gate: BLOCK or wait by policy
```

Nếu thiếu partition chứa keys trùng với 99 partitions khác, kiểm local vẫn có thể PASS giả. Không dùng phép `COALESCE(missing_partitions,0)` trong monitoring.

### 30.6. Khi lỗi đến từ normalizer

Ví dụ rule mới bỏ dấu/gạch nối làm `O-A1` và `OA1` thành cùng canonical key. Cần:

- Pin raw inputs, old/new canonical versions.
- Diff distinct keys, collision groups, changes in duplicate verdicts.
- Kiểm collision cases với business owner, không tự chọn winner.
- Tạm giữ old approved key state nếu chưa re-evaluate toàn scope.
- Update index/registry materializations và downstream lineage có migration plan.
- Không tuyên quality improved chỉ vì số distinct keys giảm.

## 31. Kiểm thử regression: cả hiệu năng và tính đúng

### 31.1. Baseline fixtures cần mutation chủ đích

| Mutation | Một tối ưu sai sẽ làm gì? | Phép kiểm phải bắt |
| --- | --- | --- |
| Missing expected key + extra unexpected key | Row count vẫn khớp | Two-way identity set difference |
| Duplicate 0-amount row | Tổng tiền không đổi | Key multiplicity |
| Same key conflicting amount | Arbitrary winner | Content conflict |
| Tenant-B cùng order ID | Cross-tenant false duplicate | Composite namespace key |
| V1/V2 cùng order ID | False duplicate current | Versioned vs current-grain policy |
| Raw ` O-107 ` vs `O-107` | Miss canonical collision | Versioned canonical key |
| NULL key burst | Hot group và false identity | Invalid-key handling |
| Shared phone across family | False auto merge | Independent positive evidence |
| Missing blocking pass | Candidate recall giảm | Gold coverage comparison |
| Splitting hot block by random salt | Cross-shard pair missed | Candidate pair coverage test |
| Index stale after delete/CDC | Phantom duplicate/missed match | State freshness and retractions |
| Retry after crash | Double rows/finding count | Idempotency/commit tests |
| Partial partition scan | False global PASS | Manifest partition coverage |
| Score threshold changed | Unreviewed false merge | Hard negatives + approval gate |
| HLL estimate close to row count | False exact PASS | Exact or unassessed requirement |

### 31.2. Negative và positive controls

Một test suite chỉ có data bị lỗi có thể khiến engine **FAIL mọi run** mà vẫn qua tests. Cần cả:

**Positive clean controls:** một tenant/key/version duy nhất mỗi record; CDC update V2 hợp lệ; hai khách hàng khác nhau shared phone nhưng **không** được auto merge; valid source manifest đầy đủ.

**Negative controls:** duplicate exact cùng amount; duplicate exact khác amount; canonical collision; unauthorized cross-tenant candidates; missing source partition; stale incremental registry; hot-block overflow.

**Property-based tests:** thứ tự arrival thay đổi không đổi verdict exact ở cùng finalized snapshot; chia partitions rồi merge không đổi distinct/duplicate groups; candidate pair set không chứa self-pairs hoặc mirrored duplicates; không có candidate xuyên tenant.

## 32. Ma trận 90 ca kiểm thử

Các test này kiểm **kết quả và coverage**, không chỉ query execution time. Với dữ liệu thật, mỗi case cần **source snapshot, manifest, rule/model version, expected verdict, responsible owner và evidence ref**.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Fixture LOAD-1 có 15 emissions | 15 received rows, không tự coi 15 distinct orders |
| T02 | Row 15 thiếu order ID | 1 INVALID_KEY, loại khỏi group hợp lệ và báo riêng |
| T03 | 14 emissions có canonical key hợp lệ | eligible=14 |
| T04 | Group by raw exact identity | 2 duplicate groups: O-100/O-104 A/V1 |
| T05 | Raw exact duplicate groups mỗi nhóm size2 | 2 extra rows |
| T06 | B/O-100/V1 và A/O-100/V1 | Không trùng do khác tenant |
| T07 | A/O-105/V1 và A/O-105/V2 | Không trùng ở versioned grain |
| T08 | A/O-104/V1 amount 8k và 8.2k | Conflict group, không chọn MIN/MAX |
| T09 | A/O-100/V1 content marker giống nhau | Candidate idempotent retry, vẫn audit attempts |
| T10 | Raw ` O-107 ` và `O-107` | Canonical collision theo trim-v1 |
| T11 | Canonical duplicate groups | 3 nhóm, không 2 |
| T12 | Canonical extra rows | 3 rows |
| T13 | Canonical distinct key count | 11 keys |
| T14 | Raw distinct eligible key count | 12 keys |
| T15 | Canonical extra row share | 3/14≈21,43% |
| T16 | Canonical duplicate group share | 3/11≈27,27% |
| T17 | Manifest M-1 có 11 expected keys | Independent expected-set inventory |
| T18 | Expected→actual canonical sets | 0 missing in fixture |
| T19 | Actual→expected canonical sets | 0 unexpected in fixture |
| T20 | Expected coverage complete nhưng duplicates còn | Uniqueness FAIL, không PASS |
| T21 | Missing expected key và unexpected key thay thế | Two-way anti-join FAIL dù count bằng nhau |
| T22 | Duplicate có amount=0 | Multiplicity FAIL dù sum không đổi |
| T23 | Hai orders có cùng amount hợp lệ | `SUM(DISTINCT amount)` không được dùng chữa duplication |
| T24 | Tất cả raw order IDs NULL | Invalid-key surge, không tạo một source entity |
| T25 | Empty/whitespace-only key | INVALID_KEY sau canonicalization |
| T26 | Placeholder `UNKNOWN` thành blocking key | Hot-block detection, không pair explosion |
| T27 | Unicode/case normalization đổi version | Diff collisions, không silently migrate |
| T28 | Email có `+tag` | Không tự bỏ tag cho mọi provider |
| T29 | Phone thiếu country/region | Không áp chuyển đổi quốc tế tùy tiện |
| T30 | Sink final uniqueness index cùng grain | Không ghi hai final rows cùng key |
| T31 | Same key but differing payload with `ON CONFLICT DO NOTHING` | Reject silent conflict, log finding |
| T32 | Hai workers cùng insert same key | Atomic constraint/idempotency prevents race |
| T33 | Key registry history rỗng nhưng dữ liệu cũ tồn tại | Cannot certify global uniqueness |
| T34 | Incoming batch locally unique, historical key overlap | Cross-batch collision detected |
| T35 | CDC V2 được phép cập nhật V1 | Current/versioned semantics honored |
| T36 | CDC tombstone đến sau/out of order | Apply source ordering and retractions |
| T37 | Checkpoint trước sink write rồi crash | Test detects data loss risk |
| T38 | Sink write trước checkpoint, retry | Idempotent retry prevents duplication |
| T39 | Date partition unique nhưng key trùng ngày khác | Global check fail, no false PASS |
| T40 | Salted hot key split without final combine | Negative test catches missed duplicates |
| T41 | Local partial aggregate bỏ original emission count | Evidence/extra-row metric FAIL |
| T42 | External sort omits segment | Coverage gate prevents exact PASS |
| T43 | Index-only scan plan giả định mà không đo | Record actual plan, do not claim measured speedup |
| T44 | Index adds write overhead | Compare end-to-end workloads and storage |
| T45 | HashAggregate spills to temp | Spill/IO budget tracked, not semantic failure |
| T46 | Sample shows no duplicates | Cannot declare exact uniqueness PASS |
| T47 | HyperLogLog distinct≈row count | Approximate only, not release-grade proof |
| T48 | Bloom MAYBE_PRESENT | Exact lookup before duplicate verdict |
| T49 | Bloom filter stale/incomplete | No safe global ABSENT conclusion |
| T50 | Hash collision for two business keys | Exact key compare prevents false duplicate |
| T51 | Eight entity records total | 28 global possible pairs |
| T52 | Seven A + one B entities | 21 permitted same-tenant pairs |
| T53 | Email block A C001/C002 | One pair from email pass |
| T54 | Email block A C004/C005 | One pair from email pass |
| T55 | Phone block A C001/C002/C003 | Three pair hits |
| T56 | Phone block A C004/C005/C006 | Three pair hits |
| T57 | UNION ALL two passes | 8 candidate pass hits |
| T58 | Dedup by canonical pair identity | 6 distinct candidate pairs |
| T59 | One pair in both passes | Pair counted once, both reasons retained |
| T60 | C007 same contact values but TENANT-B | No cross-tenant candidate |
| T61 | C008 has unique email+phone block | No candidate in fixture passes |
| T62 | Candidate pair mirrored (B,A) | Canonical ordering eliminates duplicate |
| T63 | Candidate pair self-link A,A | Never generated |
| T64 | Phone-only C001/C003 | REVIEW, not auto merge |
| T65 | Phone-only C004/C006 | REVIEW, not auto merge |
| T66 | Same email+phone C001/C002 | Strong candidate, still approval required |
| T67 | Same email+phone C004/C005 | Strong candidate, still approval required |
| T68 | Demo score 10 | Not a calibrated 100% identity probability |
| T69 | Demo score 5 shared phone/name feature | Not enough for auto merge |
| T70 | Name accent stripped to same match key | Feature collision, not authoritative ID |
| T71 | Six candidate pairs vs 21 allowed | Pair reduction≈71,43% |
| T72 | Six candidate pairs vs 28 global | Pair reduction≈78,57%, different denominator |
| T73 | Synthetic gold has two true matches | Candidate recall 2/2 in this fixture |
| T74 | Two positives among six candidates | Candidate precision 2/6≈33,33% |
| T75 | Strong proposals two, both gold positive | 2/2 on small fixture, no production guarantee |
| T76 | Auto merge all phone-only pairs | Four false positives in gold fixture |
| T77 | Gold labels only from generated candidates | Recall outside candidate set unknown |
| T78 | Email/phone both changed on same real customer | Blocking may miss, add independently evaluated pass |
| T79 | 100k records in a single block | ~4,999,950,000 pairs, hot-block warning |
| T80 | Two million NULL phones mapped to one key | ~1,999,999,000,000 possible pairs, reject |
| T81 | Hot block exceeds pair budget | UNASSESSED/BLOCK_OVER_BUDGET, not NO_MATCH |
| T82 | Random salt splits block into two shards | Cross-shard pairs not silently discarded |
| T83 | Candidate graph A~B, B~C weak | Do not infer A=C |
| T84 | False merge discovered after publication | Versioned unlink/cluster correction and downstream audit |
| T85 | Tenant-crossing HMAC token identical | No unauthorized cross-tenant matching |
| T86 | Raw email/phone used as public metric label | Privacy/data minimization control FAIL |
| T87 | Incremental index older than required replay horizon | History coverage unknown; critical gate BLOCK |
| T88 | 99/100 expected partitions checked, none duplicate | Full-scope exact PASS prohibited |
| T89 | New faster plan drops a partition | Benchmark fails correctness/coverage equivalence |
| T90 | Candidate volume decreases but gold recall decreases | Optimization rejected or risk-reviewed; not “pure improvement” |

### 32.1. Bốn bài kiểm thử biến thể ưu tiên

**Mutation A — tổng count đúng nhưng set sai:** Xóa A/O-101/V1 và thêm A/O-999/V1. Số distinct keys có thể không đổi, nhưng **expected-minus-actual và actual-minus-expected** phải phát hiện.

**Mutation B — xung đột cùng key:** Đổi O-104 row 8 từ 8.200 thành 8.000 cents. Số duplicate groups vẫn **3**, nhưng amount-conflict groups giảm từ 1 xuống 0; test phải kiểm **hai metric riêng** và không suy “không còn duplicate”.

**Mutation C — đứt pair vì blocking:** Thay email/phone C002 bằng liên lạc mới, vẫn giữ gold MATCH với C001. Pass email/phone có thể bỏ cặp thật; **candidate recall giảm**, bắt buộc review blocking strategy.

**Mutation D — nhiều cặp nhưng false merge:** Tăng threshold policy để auto-link mọi same-phone. Fixture có **6 auto-pairs nhưng chỉ 2 gold MATCH**; test phải phát hiện 4 false positives, đặc biệt trước khi union-find/cluster publish.

## 33. Bài tập thực hành

### 33.1. Phần A — grain, độ đúng và dữ liệu trùng

1. Vì sao kiểm trùng bằng `COUNT(DISTINCT order_id)` có thể bỏ sót lỗi trong data product có tenant và source version?
2. Với 15 raw emissions của fixture A, có bao nhiêu dòng đủ điều kiện exact uniqueness? Tại sao cần ghi riêng row 15?
3. Đếm raw exact duplicate groups, extra rows và distinct exact keys trong fixture A.
4. Sau canonicalization `trim-v1`, đếm duplicate groups, extra rows, distinct canonical keys và số nhóm có raw spelling variants.
5. Hai dòng O-104/V1 có amounts 8.000 và 8.200 cents. Vì sao chọn `MAX(amount)` làm winner là nguy hiểm?
6. O-105/V1 và O-105/V2 có phải duplicate không? Hãy xét **versioned table** và **current-state table** riêng.
7. Tính tỷ lệ extra emissions trên eligible rows và tỷ lệ duplicated groups trên canonical distinct keys, giải thích mẫu số.
8. Một batch có 1.000 expected keys, 1.000 output rows, nhưng một expected key mất và một key khác bị nhân. Vì sao không gọi toàn bộ chất lượng PASS?

### 33.2. Phần B — SQL và tối ưu chính xác

9. Viết SQL tìm canonical duplicate keys và số rows mỗi nhóm từ `dq_scale_canonical_emissions`.
10. Viết SQL tìm những duplicate groups có **hai amount variants trở lên**.
11. Viết SQL đếm số bản ghi invalid key trước canonicalization (NULL/whitespace-only).
12. Viết expected→actual anti-join theo `(tenant,canonical_order_id,source_version_id)` cho manifest M-1.
13. Viết actual→expected anti-join và giải thích ý nghĩa nếu số hàng trả về là 0.
14. Vì sao unique index nên đặt ở final settled table thay vì xóa mọi duplicate khi ingest raw?
15. Nêu ưu/nhược điểm của index `(tenant,canonical_order_id,source_version_id)` khi workload có 90% writes và chỉ 10% audits.
16. Giả sử bảng chia theo ngày nhưng khóa yêu cầu duy nhất trong cả năm. Một unique index mỗi partition đã đủ không? Đề xuất hai cách bảo vệ.
17. Trong incremental pipeline, cần những bước nào để phát hiện **trùng trong batch** và **trùng với history**?
18. Giải thích tại sao commit checkpoint trước sink write hoặc sink write trước checkpoint nhưng thiếu idempotency đều có nguy cơ sai.

### 33.3. Phần C — đối sánh và blocking

19. Tính số cặp toàn bộ của 8 records và số cặp hợp lệ nếu chỉ được so trong cùng tenant.
20. Viết các phone-block groups A có size >1 trong fixture B và số pairs mỗi group.
21. Hai email blocks A tạo bao nhiêu pass hits? Tổng pass hits từ email+phone là bao nhiêu?
22. Liệt kê sáu candidate pairs sau khi dedup, không tạo cặp qua TENANT-B.
23. Tính pair reduction trên mẫu số toàn 8 records và trên mẫu số cặp cùng tenant; tại sao hai tỷ lệ khác nhau?
24. Vì sao C001–C003 không được auto-link dù cùng phone và cùng `name_match_key` sau bỏ dấu?
25. Viết SQL tạo `dq_scale_candidate_pairs` từ `dq_scale_candidate_evidence` mà không nhân đôi cặp đã xuất hiện ở hai blocking passes.
26. Với score +5 email, +3 phone, +1 region, +1 name key, tính score của C001–C002, C001–C003 và C004–C006.
27. Trong fixture có hai gold MATCH. Tính candidate recall, candidate precision và strong-proposal precision, nêu giới hạn của các tỷ lệ.
28. Vì sao không thể đánh giá candidate recall bằng cách chỉ dán nhãn cặp **đã** được blocking đưa ra?

### 33.4. Phần D — hiệu năng, skew và xác suất

29. Tính số pairwise comparisons nếu có 10 triệu hồ sơ và dùng all-pairs; vì sao không thực tế?
30. Một block có 100.000 records. Nó sinh bao nhiêu cặp? Có nên chỉ tăng heap để xử lý không?
31. Một phone block chứa 2.000.000 rows với giá trị `UNKNOWN`. Vì sao đây là lỗi canonicalization/blocking hơn là chỉ lỗi hạ tầng?
32. Phân biệt `HashAggregate`, `Sort/GroupAggregate` và index lookup theo CPU, memory, I/O và độ phân phối.
33. Một cluster salt cùng logical key sang bốn workers. Nếu mỗi worker chỉ group nội bộ, có thể báo uniqueness PASS không? Cần bước nào?
34. Bloom filter cho `MAYBE_PRESENT` hoặc HLL ước lượng distinct≈N. Có thể dùng một trong hai làm critical uniqueness PASS không?
35. Một benchmark dùng 99/100 expected partitions và chạy nhanh hơn baseline 30%. Có được tuyên tối ưu thành công không?
36. Nếu key registry lưu 7 ngày nhưng source replay horizon 90 ngày, nguy cơ gì xuất hiện với cross-batch duplicate?

### 33.5. Phần E — vận hành, an toàn và quyết định

37. Một cặp C001–C002 có email/phone khớp nhưng chưa xác minh nguồn định danh. Viết trạng thái quyết định hợp lý và bước tiếp theo.
38. Một cluster chứa A~B verified, B~C chỉ shared-phone weak. Có thể gộp A/B/C không? Vì sao?
39. Một đội báo “pair reduction đạt 95%” sau khi bỏ hẳn blocks có hơn 1.000 records. Những metric/bằng chứng nào còn thiếu?
40. Đề xuất một **báo cáo tối ưu pipeline DQ** ngắn có correctness coverage, exact duplicate findings, candidate metrics, latency/resource metrics, owners và các điều chưa xác minh.

## 34. Đáp án và hướng dẫn giải

### 34.1. Phần A — câu 1–8

1. `COUNT(DISTINCT order_id)` có thể gộp **TENANT-A/O-100** và **TENANT-B/O-100** thành một, hoặc gộp **V1/V2** thành một nếu version thuộc grain. Nó còn không phát hiện `COUNT(*)>COUNT(DISTINCT full_key)` khi chỉ kiểm tổng distinct. Phải dùng đúng composite namespace/version key và grouping.
2. **14/15 eligible** vì row 15 có `raw_order_id=NULL`; nó là **INVALID_KEY** chứ không phải một order với key “NULL”. Nếu có nhiều invalid rows, không đếm chúng thành một duplicated business order.
3. Hai nhóm raw exact duplicate **A/O-100/V1** và **A/O-104/V1**; mỗi size2 ⇒ **2 extra rows**; raw distinct eligible keys=**12**.
4. Sau trim-v1 có ba groups **O-100/O-104/O-107**, mỗi size2 ⇒ **3 extra rows**, distinct canonical keys=**11**; một nhóm O-107 có **hai raw spellings**.
5. Không biết nguồn nào có thẩm quyền, timestamp/event nào là correction hợp lệ. `MAX=8200` hoặc `MIN=8000` chỉ là phép chọn số, không giải quyết xung đột business content. Cần authoritative producer/ledger/version evidence và review.
6. Trong **versioned table** khóa `(tenant,order,source_version)`, V1 và V2 là **hai bản hợp lệ**. Trong **current-state table** chỉ cho một `(tenant,order)` có hiệu lực, cần CDC ordering/policy chọn current winner; không xóa mất lịch sử V1.
7. Extra emission share `3/14≈21,43%`. Duplicate-group share `3/11≈27,27%`. Mẫu số thứ nhất là **hàng emission đủ điều kiện**; mẫu số thứ hai là **logical canonical keys**; không gọi chúng cùng một tỷ lệ.
8. Missing+duplicate có thể bù count, row count=expected nhưng identity coverage FAIL. Cần **expected→actual, actual→expected, per-key multiplicity và content fidelity**; thiếu source/partition làm full-scope verdict **UNVERIFIED/FAIL theo rule**, không PASS.

### 34.2. Phần B — câu 9–18

9. Query canonical groups:

```sql
SELECT
    tenant_id,canonical_order_id,
    source_version_id,
    COUNT(*) AS row_n
FROM dq_scale_canonical_emissions
WHERE ingestion_run_id='LOAD-1'
  AND canonical_order_id IS NOT NULL
GROUP BY tenant_id,canonical_order_id,source_version_id
HAVING COUNT(*)>1
ORDER BY tenant_id,canonical_order_id;
```

**Kỳ vọng:** A/O-100/V1, A/O-104/V1, A/O-107/V1; mỗi nhóm `row_n=2`.

10. Query conflict:

```sql
SELECT
    tenant_id,canonical_order_id,source_version_id,
    COUNT(DISTINCT amount_cents) AS amount_variants
FROM dq_scale_canonical_emissions
WHERE canonical_order_id IS NOT NULL
GROUP BY tenant_id,canonical_order_id,source_version_id
HAVING COUNT(*)>1
   AND COUNT(DISTINCT amount_cents)>1;
```

**Kỳ vọng:** một nhóm A/O-104/V1 có 2 variants. Nếu hai emissions có cùng amount nhưng khác trường khác (status/customer), cần kiểm **payload content fields/hash/provenance** nữa.

11. Invalid key precheck:

```sql
SELECT COUNT(*) AS invalid_key_rows
FROM dq_scale_raw_emissions
WHERE ingestion_run_id='LOAD-1'
  AND (
      raw_order_id IS NULL
      OR BTRIM(raw_order_id)=''
  );
```

**Kỳ vọng:** 1, row 15.

12. Expected→actual:

```sql
WITH observed AS (
    SELECT DISTINCT
        tenant_id,canonical_order_id,source_version_id
    FROM dq_scale_canonical_emissions
    WHERE ingestion_run_id='LOAD-1'
      AND canonical_order_id IS NOT NULL
)
SELECT
    e.tenant_id,e.canonical_order_id,e.source_version_id
FROM dq_scale_expected_keys AS e
LEFT JOIN observed AS o
  ON o.tenant_id=e.tenant_id
 AND o.canonical_order_id=e.canonical_order_id
 AND o.source_version_id=e.source_version_id
WHERE e.manifest_version='M-1'
  AND o.canonical_order_id IS NULL;
```

**Kỳ vọng:** 0 missing canonical keys trong fixture. Điều đó **chỉ** xác nhận set coverage theo manifest.

13. Actual→expected:

```sql
WITH observed AS (
    SELECT DISTINCT
        tenant_id,canonical_order_id,source_version_id
    FROM dq_scale_canonical_emissions
    WHERE ingestion_run_id='LOAD-1'
      AND canonical_order_id IS NOT NULL
)
SELECT
    o.tenant_id,o.canonical_order_id,o.source_version_id
FROM observed AS o
LEFT JOIN dq_scale_expected_keys AS e
  ON e.manifest_version='M-1'
 AND e.tenant_id=o.tenant_id
 AND e.canonical_order_id=o.canonical_order_id
 AND e.source_version_id=o.source_version_id
WHERE e.canonical_order_id IS NULL;
```

**Kỳ vọng:** 0 unexpected keys. Nếu cả hai anti-joins đều 0 nhưng groups có duplicates, **release uniqueness gate vẫn FAIL**.

14. Raw emission log giữ **retry/conflicting payloads/attempt evidence**. Final settled table có unique composite key để chặn hai final rows, nhưng phải dùng **idempotency + compare-on-conflict** chứ không nuốt lỗi bằng `DO NOTHING`. Data retention/privacy policy áp dụng cho raw evidence.
15. Composite index giúp lookup/audit theo tenant/key/version nhưng mỗi insert/update phải cập nhật B-tree, có **write amplification, page splits, WAL, cache và bloat**. Với 90% writes, benchmark full ingest+audit cost, cân nhắc partial/index on settled state thay vì nhiều index raw. Không có ngưỡng fixed nào luôn tối ưu.
16. **Không đủ** nếu uniqueness xuyên ngày mà partition theo ngày. Có thể (a) chọn partition/key layout co-locate cùng logical key và constraints đúng grain; (b) dùng **transactional global key registry/coordination** cùng final sink. Kiểm multi-day backfills và CDC.
17. Kiểm duplicate **within batch**, so incoming keys với **active/history key state đúng replay horizon**, xác minh version/idempotency policy và commit atomic với sink/checkpoint. Registry không đủ history ⇒ verdict **unknown**, không giả PASS.
18. Checkpoint trước sink write rồi crash có thể **mất dữ liệu**; sink write trước checkpoint rồi crash có thể **ghi lặp khi retry**. Transaction/outbox/idempotency và compare-on-conflict giải quyết theo sink semantics, không chỉ dựa vào broker delivery guarantee.

### 34.3. Phần C — câu 19–28

19. Toàn bộ có `8×7/2=28` cặp. Trong tenant A có 7 hồ sơ ⇒ `7×6/2=21` cặp; tenant B có một hồ sơ ⇒ 0. Tổng **21 permitted pairs** theo chính sách không đối sánh xuyên tenant.
20. Hai phone blocks A: `+84901123456` chứa C001/C002/C003 (3 pairs), `+84902223333` chứa C004/C005/C006 (3 pairs). C008 phone riêng, C007 cùng phone nhưng tenant B nên không vào block A.
21. Email A: một pair C001–C002 và một pair C004–C005 ⇒ **2 hits**. Phone A: **6 hits**, tổng **8 pass hits**, dedup còn **6 distinct pairs**.
22. C001–C002, C001–C003, C002–C003, C004–C005, C004–C006, C005–C006. Không có C007 vì khác tenant; không có C008 do không chia sẻ blocking key.
23. Global reduction `(28−6)/28≈78,57%`. Same-tenant permitted reduction `(21−6)/21≈71,43%`. Mẫu số global bao gồm **7 cặp liên quan TENANT-B** vốn bị chính sách loại, nên số global có vẻ lớn hơn.
24. Phone có thể dùng chung hoặc được chuyển chủ; tên match key sau bỏ dấu có thể trùng ở hai người khác. Cần **independent identity evidence/cannot-link controls**. Score5 trong fixture chỉ dẫn tới **REVIEW**.
25. SQL pair merge:

```sql
SELECT
    tenant_id,left_id,right_id,
    COUNT(*) AS blocking_pass_hits,
    ARRAY_AGG(
        block_kind ORDER BY block_kind
    ) AS reasons
FROM dq_scale_candidate_evidence
GROUP BY tenant_id,left_id,right_id
ORDER BY tenant_id,left_id,right_id;
```

**Kỳ vọng:** sáu rows, hai cặp có 2 hits (email + phone), bốn cặp 1 hit. `left_id<right_id` ở upstream đã chặn mirrored pairs.
26. **C001–C002:** 5+3+1+1=**10**. **C001–C003:** 0+3+1+1=**5**. **C004–C006:** 0+3+1+0=**4**. Điểm là heuristic, không là confidence probability.
27. Candidate recall `2/2=100%` trên **gold frame fixture**. Candidate precision `2/6≈33,33%`. Strong-proposal precision `2/2=100%` trên **hai positive fixtures**; không suy ra precision trong production hoặc rằng đã merge đúng nếu chưa approval.
28. Vì missing-positive pairs **không được blocking đưa ra**, dán nhãn chỉ generated pairs sẽ không nhìn thấy false negatives. Cần gold pairs/sampling từ **full candidate universe/independent reference**, bao gồm hard cases đổi contact và rare groups.

### 34.4. Phần D — câu 29–36

29. `10.000.000×9.999.999/2=49.999.995.000.000` cặp, gần **50 nghìn tỷ**. Chi phí so sánh, data transfer, candidate evidence và human review không thực tế nếu không giảm bằng blocking/index/filters có kiểm recall.
30. `100.000×99.999/2=4.999.950.000` cặp (gần 5 tỷ). Chỉ tăng heap không giải quyết all-pair complexity; cần kiểm generic/hot block, split bằng feature đáng tin, đa lượt blocking và recall validation; nếu cap, ghi rõ unassessed.
31. `2.000.000×1.999.999/2=1.999.999.000.000` cặp từ **placeholder**, không có giá trị định danh thật. Cần loại `NULL/UNKNOWN` khỏi valid blocking keys, sửa normalization/validity rules và thống kê coverage, không gọi thêm 100 workers làm câu trả lời.
32. **HashAggregate** thường dùng state theo distinct keys, có thể spill; **Sort/GroupAggregate** cần sort hoặc input sorted, có thể spill và scan groups; **index lookup** tốt cho incremental probes có key lọc chọn lọc nhưng thêm random I/O/write amplification. Cần đo actual plan, memory/bytes, concurrency và completeness; không có một phương án luôn nhanh nhất.
33. Không được PASS: cùng logical key có thể bị phân tán sang nhiều shards, local groups chỉ thấy một dòng/key. Cần **global merge by original key** hoặc coordinator chính xác; matching pair blocks còn cần cross-shard pair comparisons nếu đòi full coverage.
34. Không. Bloom `MAYBE_PRESENT` có false positives, phải lookup exact; HLL ước lượng distinct có sai số và không chỉ ra key trùng. Chỉ dùng để hỗ trợ planning/profiling; critical uniqueness cần exact evaluation hoặc **UNVERIFIED**.
35. Không. Bỏ một expected partition làm evaluation coverage **99%**, không chứng minh full snapshot uniqueness. Benchmark gain 30% không so đúng workload/contract; cần bù partition rồi mới đánh giá tối ưu.
36. Một key đã từng xuất hiện cách đây 30–90 ngày bị registry quên có thể được ghi lại như “mới”, tạo duplicate xuyên batch. Phải giữ history/canonical references đủ **replay horizon**, hoặc báo state coverage thiếu và không claim global PASS.

### 34.5. Phần E — câu 37–40

37. Ghi `STRONG_CANDIDATE_APPROVAL_REQUIRED`, kèm **email+phone agreement, canonicalization versions, tenant scope, feature evidence, source versions**, nhưng không tự publish master merge. Tiếp tục kiểm authority/shared contact, existing cluster/cannot-link constraints và approval theo rủi ro.
38. Không. Cạnh B~C chỉ shared phone **không chứng minh identity**, nên không có tính bắc cầu từ A~B tới A~C. Phải giữ **candidate graph khác verified link graph**, xét all-pair constraints/reviewer và versioned cluster lifecycle.
39. Còn thiếu **candidate recall trên independent labels**, số/size blocks bị bỏ, số true matches bị mất, false positives/negatives, manual review load, source/tenant coverage, before/after end-to-end latency/CPU/I/O, threshold/normalizer versions. “95% reduction” có thể chỉ là drop một nhóm khó.
40. Một báo cáo tối thiểu:

```text
Data product: order_version_quality + entity_match_candidates
Evaluation snapshot: S-20261210-demo
Canonicalization: trim-v1 (orders); demo-norm-v1 (entities)
Scope: tenant A/B, manifest M-1, LOAD-1

Exact uniqueness:
  received 15; key-eligible 14; invalid-key 1
  raw exact distinct 12; duplicate groups 2; extra rows 2
  canonical distinct 11; duplicate groups 3; extras 3
  amount-conflict groups 1; raw spelling collision groups 1
  expected-minus-actual keys 0; actual-minus-expected 0
  critical unique-order final release: FAIL / BLOCK

Entity candidate generation:
  8 records; same-tenant permitted pairs 21
  generated pass hits 8; unique candidate pairs 6
  pair reduction vs permitted 71.43%
  fixture true-positive gold links 2
  fixture candidate recall 2/2 (not generalizable)
  strong proposals 2, review pairs 4
  approved production merges: NONE (demo)

Performance:
  run duration/P95/spill/shuffle: NOT MEASURED IN FIXTURE
  memory/state/index versions: TO BE BENCHMARKED
  hot-block and completeness coverage: REQUIRED

Governance:
  raw values remain protected
  no cross-tenant candidate links
  source and feature versions pinned
  no auto merge without review/authority

Owners:
  source/producer steward
  data platform engineering
  DQ rule owner
  identity/matching business owner
  security/privacy reviewer

Before rollout:
  benchmark with authoritative snapshot
  exact-result diff vs baseline
  gold-frame recall/precision by strata
  staging/rollout with rollback and downstream lineage
```

**Không được đổi phần `NOT MEASURED` thành một P95 hoặc speedup tự bịa.** Tính đúng của fixture giúp chọn test cases, nhưng **thời gian chạy thật** phải lấy từ benchmark được phê duyệt.

## 35. Checklist tối ưu kiểm tra duy nhất và đối sánh

### 35.1. Xác định phạm vi đúng trước khi tối ưu

- [ ] Business owner phê duyệt **logical grain**, key fields, tenant namespace và source version semantics.
- [ ] Phân biệt **source delivery identity**, logical record identity, current-state identity, entity identity.
- [ ] Có manifest/expected source identities độc lập, snapshot/cutoff và tính đầy đủ của source inventory.
- [ ] Đặt rõ **uniqueness scope**: within batch, within partition, cross-batch hay toàn lifecycle.
- [ ] Không lấy `COUNT(DISTINCT order_id)` hoặc output row count thay manifest identity check.
- [ ] Kiểm hai chiều **expected→actual** và **actual→expected**, cộng duplicate groups và content fidelity.
- [ ] Có invariant **one final row per approved logical key** hoặc giải thích vì sao hợp đồng cho phép nhiều rows.
- [ ] Không trộn tenant A/B, source systems hoặc V1/V2 khi chúng khác namespace/version.
- [ ] Giá trị NULL/blank/placeholder được phân loại rõ, không bị tạo thành giả business ID.
- [ ] Thông tin source/rule/normalizer/build/query version có thể tái lập chính xác.
- [ ] Các quy tắc **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** có verdict riêng, không cho uniqueness PASS che completeness FAIL.

### 35.2. Exact uniqueness và bảo toàn chứng cứ

- [ ] Có baseline exact algorithm trên một snapshot/scale đủ đại diện.
- [ ] Raw attempt ledger giữ retry/event IDs, content versions và provenance theo retention policy.
- [ ] Khi nhóm trùng có **amount/content variants**, phân loại CONFLICT riêng.
- [ ] Khi chuẩn hóa có nhiều raw spellings, gắn canonicalization version và evidence.
- [ ] Không chọn arbitrary winner bằng `MAX(amount)`, `MIN`, latest arrival hoặc `DO NOTHING` thiếu policy.
- [ ] Không dùng `SUM(DISTINCT amount)` để xóa trùng theo business identity.
- [ ] Final sink enforce unique composite key/atomicity theo **đúng** grain.
- [ ] Mỗi retry idempotent với source event/run/version và compare-on-conflict.
- [ ] CDC updates/tombstones/out-of-order events được xử lý theo source ordering có authority.
- [ ] Incremental state có lifecycle, expiry và history đủ replay/backfill horizon.
- [ ] Nếu state/manifest/partition chưa đủ, verdict **UNASSESSED**, không “0 duplicate”.
- [ ] Mutation tests gồm NULL, cross-tenant, V1/V2, amount conflict, missing+unexpected và canonical collision.

### 35.3. SQL execution plan, index và phân tán

- [ ] Đo **actual** plan/latency/IO/temp spill/concurrency, không suy từ SQL text.
- [ ] Index/partial index chỉ tạo khi phục vụ access patterns và được so với write overhead.
- [ ] Query lọc theo partition key nếu muốn pruning; có global uniqueness strategy khi cần xuyên partitions.
- [ ] Distinct key cardinality, NULL rate và hot key frequencies được profiling.
- [ ] `HashAggregate`/`Sort`/`GroupAggregate` được chọn dựa trên memory, spill, key width và data distribution.
- [ ] Local preaggregate giữ **counts, conflicts và evidence refs**, không chỉ `DISTINCT key`.
- [ ] Salted exact key groups có global combine, tránh split-key false PASS.
- [ ] Dùng external sort/streaming group với bounded accumulator khi memory map không đủ.
- [ ] Candidate indexing và state checkpoint ghi exact source snapshot/rule version.
- [ ] Không tăng `work_mem`/heap/parallelism vô hạn mà không đánh giá cluster-level resource budgets.
- [ ] Full-scan vs incremental benchmark so **cùng dữ liệu, cùng coverage, cùng required rules**.
- [ ] Có fallback khi index/cache stale hoặc một partition không được đọc.

### 35.4. Blocking và entity matching trên tập lớn

- [ ] Entity matching xác định rõ **allowed tenant/scope** và authorization, không tự cross-tenant link.
- [ ] Normalized email/phone/name features có parser/locale/provider và version được kiểm.
- [ ] Không sử dụng raw normalized name/email/phone như authoritative person ID.
- [ ] Không tạo block từ NULL/UNKNOWN/placeholder/generic contact values.
- [ ] Có thống kê block sizes/max/P95/P99 và \(\sum n_b(n_b-1)/2\) trước self-join.
- [ ] Có **pair identity canonical**, không sinh mirrored/self pairs và không nhân cặp trùng giữa blocking passes.
- [ ] Giữ blocking evidence theo pair, không chỉ score tổng.
- [ ] Multiple blocking passes cân bằng pair budget với measured recall.
- [ ] Khi block quá lớn, gắn **UNASSESSED_HOT_BLOCK**, không tự báo NO_MATCH.
- [ ] Chia hot block/salt không làm mất cross-shard pairs cần được kiểm.
- [ ] Candidate generation không bị coi là xác nhận cùng người.
- [ ] Same-phone/same-name chưa đủ auto merge; có hard negatives và shared-contact tests.
- [ ] Strong proposals có business approval/identity evidence theo mức rủi ro.
- [ ] Cluster graph phân biệt candidate, verified link, proposed cluster và approved cluster.
- [ ] Có cannot-link constraints, edge/cluster versioning và correction/unlink workflow.
- [ ] Gold labels đến từ nguồn độc lập, có annotation standard và phân tầng nhóm dữ liệu.
- [ ] Đo candidate recall trên **full labeled frame**, không chỉ candidates đã được thấy.
- [ ] Báo candidate precision, auto-link precision, manual review volume riêng.
- [ ] Score heuristic không trình bày như xác suất đã hiệu chuẩn.

### 35.5. Vận hành, bảo mật, giám sát và phê duyệt phát hành

- [ ] Pipeline có nguồn data classification, purpose/consent và retention cho raw/candidate features.
- [ ] Không dùng raw PII/email/phone làm logs/metric labels hoặc không gian blocking công khai.
- [ ] Cross-tenant inference/token linking được chặn nếu policy không cho phép.
- [ ] Hash/fingerprint/Bloom/HLL được dùng **đúng vai trò**, không thay exact oracle vô căn cứ.
- [ ] Correctness gate phân biệt **PASS exact/FAIL/unassessed/evaluation error/approximate-only**.
- [ ] Monitoring bao gồm source coverage, invalid keys, duplicate groups, extra rows, conflicts và normalization drift.
- [ ] Matching metrics gồm block size, candidates, pair reduction mẫu số rõ, recall/precision có gold refs.
- [ ] Hệ thống đo throughput, P95/P99, I/O, shuffle, spill, memory, index freshness và human review backlog.
- [ ] Canary/dual-run compare set findings và candidate edges, không chỉ compare aggregate counts.
- [ ] Có owner quyết định rollback, split cluster, reprocess và thông báo consumers.
- [ ] Các lỗi false merge được trace đến **approved cluster version và downstream artifacts**.
- [ ] Benchmark/QA dùng fixture synthetic cho training, còn production evidence cần source authority và security controls.
- [ ] Khi chưa có benchmark, ghi **NOT_MEASURED** thay vì tạo số liệu giả.
- [ ] Nếu một partition/label group chưa được đánh giá, không gộp vào thống kê “đã kiểm 100%”.
- [ ] Release policy nêu rõ trường hợp **critical uniqueness FAIL** phải BLOCK dù latency SLA tốt.

## 36. Ghi nhớ

**Tối ưu kiểm tra duy nhất** không phải thao tác loại bớt dòng cho query chạy nhanh. Nó là cách xác minh **một khóa logic xuất hiện bao nhiêu lần trong đúng namespace, version và snapshot**, giữ được cả nội dung khác nhau cùng khóa, expected source coverage và chứng cứ cần điều tra. **Tối ưu đối sánh** là giảm **số cặp cần so** bằng blocking/index/multi-pass nhưng vẫn duy trì **recall, tenant boundaries và quyết định liên kết có căn cứ**, tránh false merge từ tên/điện thoại giống nhau.

Trong fixture A của module **DATA_QUALITY**, **15 emissions** gồm **1 invalid key**; trên **14 dòng đủ khóa**, có **2 raw exact duplicate groups**, nhưng sau chuẩn hóa `trim-v1` thành **3 canonical duplicate groups**, **3 extra emissions**, **11 distinct canonical keys**. Bảng expected manifest vẫn có đủ 11 keys nên **completeness identity set có thể đạt trong scope đó**, trong khi **critical uniqueness phải FAIL**. Nhóm O-104 có **conflicting amount values** và không thể sửa bằng cách chọn giá trị lớn/nhỏ tùy tiện.

Trong fixture B, **8 hồ sơ** có 28 cặp toàn bộ, **21 cặp cùng tenant được phép**, nhưng hai lượt blocking email/phone cho **6 distinct candidate pairs** (giảm khoảng **71,43%** công việc so với 21). Chỉ **hai cặp** là strong proposals với cả email và phone trùng nhau; **bốn cặp chỉ chung phone** phải giữ REVIEW, không tự gộp. Candidate recall đạt **2/2 trên tập nhãn tổng hợp nhỏ**, không phải cam kết recall trên dữ liệu thật.

Một kiến trúc đáng tin đi theo chuỗi **business grain và expected frame → raw capture/provenance → versioned canonicalization → exact uniqueness/key conflict checks → safe final sink/CDC state → blocking and dedup candidate pairs → feature comparison and governed decisions → independent gold evaluation → monitoring/benchmark trên cùng coverage**. **Thành công không chỉ là giảm CPU, RAM hoặc số cặp; thành công là giảm chi phí mà vẫn giữ đúng dữ liệu, đúng quyền và đúng mức chắc chắn của kết luận.**










