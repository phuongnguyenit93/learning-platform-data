# Kiểm thử hồi quy bằng ảnh chụp dữ liệu đã kiểm chứng

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **kiểm thử hồi quy chất lượng dữ liệu** và vai trò của **ảnh chụp dữ liệu đã kiểm chứng** (*verified/golden snapshot*) khi cập nhật parser, quy tắc, SQL, Java, schema hoặc pipeline.
2. Phân biệt **dữ liệu đầu vào bất biến**, **bộ kết quả kỳ vọng được xác nhận độc lập**, **kết quả thực thi mới**, **bằng chứng chênh lệch** và **quyết định chấp nhận thay đổi**.
3. Thiết kế **manifest phiên bản hóa** cho snapshot gồm source identity, phạm vi, grain, cutoff, schema/parser/reference versions, bản kê record, checksum, người phê duyệt, độ bao phủ và giới hạn tái hiện.
4. Kiểm thử cả **PASS đúng, FAIL đúng, false negative, false positive, quy tắc không chạy, kết quả bị nhân bản, kết quả không thuộc tập kỳ vọng, sai evidence và thay đổi nghĩa do version**.
5. Dùng **PostgreSQL** để đối soát **expected record–rule pairs** với kết quả mới qua `LEFT JOIN`, `GROUP BY`, kiểm trùng, so trạng thái, so mẫu số và ghi bằng chứng khác biệt.
6. Dùng **Java 17+** triển khai bộ so sánh định danh bất biến, giữ từng emission thay vì ghi đè và phát hiện thiếu/lặp/sai kết quả.
7. Lựa chọn **so sánh chính xác** và **so sánh ngữ nghĩa có quy tắc** cho số thập phân, dấu thời gian, thứ tự mảng, JSON null, Unicode và các thay đổi schema tương thích.
8. Xây dựng **cổng CI/release**, mutation tests, bộ ca biên, xử lý hồi quy có chủ đích, cách cập nhật baseline qua phê duyệt và khả năng tái hiện tại đúng thời điểm.
9. Bảo vệ dữ liệu nhạy cảm trong golden snapshots, xác định retention, quyền truy cập, môi trường cô lập và audit cho các quyết định kiểm thử.

**Bối cảnh:** Đây là bài trong chương **Kiểm thử chất lượng** thuộc module **DATA_QUALITY**. Module đánh giá dữ liệu qua **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, thực hành profiling, quy tắc/chỉ số, phát hiện bất thường, xử lý bản ghi lỗi và giám sát pipeline bằng **SQL/Java**. Đề bài cụ thể là dùng **ảnh chụp dữ liệu đã kiểm chứng** để phát hiện khi một thay đổi phần mềm làm sai kết quả chất lượng trước đây.

> **Tư tưởng cốt lõi:** “Golden” nghĩa là **kỳ vọng và nguồn đã được kiểm chứng theo phạm vi/phương pháp cụ thể**, **không** nghĩa tất cả dữ liệu đều sạch. Một snapshot tốt cố ý chứa cả bản ghi lỗi đã biết và các trường hợp mơ hồ có nhãn; hồi quy phải làm lộ ra việc **mất quy tắc, đổi kết quả hoặc đổi mẫu số** dù job vẫn SUCCESS.

## 1. Tình huống: cùng 18 dòng kết quả, nhưng ba hồi quy bị che giấu

Nhóm vận hành kiểm tra sáu bản ghi đơn hàng `O-001` đến `O-006` bằng ba quy tắc bắt buộc:

- `CUSTOMER_REQUIRED` — mã khách hàng hiện diện và không rỗng.
- `AMOUNT_NONNEGATIVE` — số tiền theo đơn vị nhỏ nhất là số nguyên không âm.
- `CURRENCY_ALLOWED` — currency thuộc `VND` hoặc `USD` theo policy mẫu.

Trong **golden snapshot** đã duyệt, hệ kỳ vọng **6 × 3 = 18 cặp record–rule**; có 15 PASS và 3 FAIL được biết trước:

| Record | Customer | Amount (minor units) | Currency | Kết luận kỳ vọng |
| --- | --- | ---: | --- | --- |
| O-001 | C-01 | 1.000 | VND | 3 PASS |
| O-002 | SQL NULL | 1.200 | VND | CUSTOMER_REQUIRED FAIL |
| O-003 | C-03 | -50 | VND | AMOUNT_NONNEGATIVE FAIL |
| O-004 | C-04 | 200 | XYZ | CURRENCY_ALLOWED FAIL |
| O-005 | C-05 | 700 | USD | 3 PASS |
| O-006 | C-06 | 900 | VND | 3 PASS |

Sau khi tối ưu Java validator, candidate build phát ra **18 dòng** — bằng golden. Nhưng:

1. `O-002/CUSTOMER_REQUIRED` bị đổi từ **FAIL thành PASS** (**false negative**).
2. `O-005/CURRENCY_ALLOWED` **không có kết quả** vì một nhánh executor bị bỏ qua.
3. `O-001/CUSTOMER_REQUIRED` được **phát hai lần** do retry không idempotent, bù đúng số dòng bị thiếu.

```text
Expected record-rule pairs = 18
Candidate emitted rows     = 18
Candidate distinct pairs   = 17
Missing pairs              = 1
Duplicate pair keys        = 1
Outcome mismatches         = 1
```

Các kiểm tra hời hợt có thể báo xanh:

```text
candidate process exit code = 0
expected row count          = 18
actual row count            = 18
parser errors               = 0
```

Nhưng **cổng hồi quy phải FAIL**. Một `COUNT(*)` không phát hiện **một thiếu + một trùng bù nhau**, và một quality score tổng hợp không thể giải thích sự thay đổi ở chính record/rule nào.

### 1.1. Vì sao cần bản ghi lỗi trong golden snapshot?

Nếu snapshot chỉ có sáu records hợp lệ, một validator bị vô hiệu hóa hoàn toàn và luôn trả PASS vẫn có thể vượt các phép kiểm đơn giản. Một bộ kiểm thử hồi quy đủ mạnh cần:

- **Positive cases:** dữ liệu hợp lệ được chấp nhận đúng.
- **Negative cases:** lỗi đã biết vẫn bị phát hiện đúng.
- **Boundary cases:** bằng ngưỡng, sát ngưỡng, null, empty, overflow, Unicode, timezone, duplicate key.
- **Unknown/unready cases:** reference chưa finalized, source thiếu, parser error; không ép chúng thành PASS hay FAIL không có căn cứ.

Golden snapshot **không tự chứng minh policy nghiệp vụ là đúng tuyệt đối**. Nó là một **mốc kỳ vọng có nguồn gốc, phiên bản và giới hạn**, phải được review và cập nhật có kiểm soát khi contract thực sự thay đổi.

## 2. “Ảnh chụp dữ liệu đã kiểm chứng” chính xác là gì?

Trong bài, **verified snapshot** là một đơn vị kiểm thử có thể truy hồi, gồm:

1. **Input snapshot:** tập source documents/rows/files đã đóng băng ở một thời điểm/cutoff, với định danh và phiên bản rõ ràng.
2. **Source manifest:** mô tả có thẩm quyền về những partitions/files/record identities phải có, expected scope/grain, counts và evidence.
3. **Expected rule manifest:** danh mục rule bắt buộc/không bắt buộc, phiên bản, applicability, phương pháp kiểm tra, comparator, threshold, data/reference versions.
4. **Reviewed oracle:** kết quả kỳ vọng đã được **xác nhận bằng một cách độc lập** với candidate đang thử; có thể gồm PASS, FAIL, NOT_APPLICABLE có căn cứ, REVIEW_REQUIRED.
5. **Integrity/approval metadata:** digest và representation version, người/quy trình phê duyệt, thời điểm, tình trạng retention và quyền.
6. **Replay contract:** cách chạy lại parser, SQL/Java, reference lookup, clock, timezone, seed và môi trường đủ để so kết quả một cách có nghĩa.

### 2.1. Snapshot không đồng nghĩa backup

| Khái niệm | Mục đích chính | Chưa đủ cho regression khi thiếu |
| --- | --- | --- |
| Raw backup | Phục hồi bytes sau sự cố | Expected outputs/oracle, policy, scope |
| Database dump | Sao lưu bảng ở một thời điểm | Source version, reference state, exact semantic contract |
| Golden input snapshot | Cố định dữ liệu test | Expected rule outcomes |
| Golden output snapshot | Cố định một tập kết quả kỳ vọng | Nguồn độc lập, review và correctness proof |
| Verified regression package | Input + expected manifest/oracle + evidence/approval | Có thể cần bổ sung môi trường/tài nguyên để replay |
| Production monitoring baseline | So xu hướng/độ lệch thực tế | Không thay đối soát exact record-rule của fixture |

**Không gọi kết quả mới “golden” chỉ vì nó vừa chạy không lỗi.** Nếu baseline được tạo bởi cùng code bug rồi so với chính nó, bài test có thể chứng minh hai lần chạy đều sai giống nhau.

### 2.2. Thế nào là “đã kiểm chứng”?

Một golden package cần **lời khẳng định có phạm vi**:

```text
Golden package G1:
  Source rows/versions: reviewed against producer manifest
  Required rules: approved policy v3
  Expected results: reviewed by steward + independent check
  Reference data: ref-currency-v2, ref-customer-v5
  Transform/parser build: known and archived
  As-of: 2026-12-09T23:00:00Z
  Evidence integrity: verified against trusted manifest
  Coverage: 6/6 source records, 18/18 required pairs
  Approval: REVIEWED / APPROVED_FOR_REGRESSION
```

Nếu chỉ có snapshot G1 trên ổ local nhưng **không có checksum đáng tin hoặc người xác nhận expected outcomes**, nó là **fixture hữu ích**, chưa phải **attestation chính thức**. Trong SQL demo bên dưới, integrity được đánh nhãn **DEMO_NOT_CRYPTO_VERIFIED** để không tạo cảm giác một chuỗi ref tự chứng minh bytes.

### 2.3. “Golden” có thể chứa sai dữ liệu nguồn

Golden ở đây có O-002 thiếu customer, O-003 amount âm và O-004 currency XYZ. Các lỗi được giữ **có chủ đích** để kiểm thử rằng engine **không bỏ sót chúng**. Tên “đã kiểm chứng” ám chỉ **kết quả kỳ vọng về các lỗi đó đã được xác nhận**, không phải lỗi đã được sửa khỏi input.

## 3. Các đối tượng và ranh giới của một regression run

```mermaid
flowchart TD
    A["Frozen input + source manifest G1"] --> B["Expected applicable rules R-v3"]
    B --> C["Independent reviewed oracle"]
    A --> D["Candidate parser + SQL/Java DQ engine"]
    B --> D
    C --> E["Canonical expectation ledger"]
    D --> F["Actual result emissions + artifacts"]
    E --> G["Expected-to-actual reconciliation"]
    F --> G
    G --> H{"Missing, duplicate, mismatch, version/evidence gap?"}
    H -->|"Có"| I["REGRESSION_FAIL + diffs/owner"]
    H -->|"Không"| J["Review scope/coverage/security gates"]
    J --> K{"All required gates verified?"}
    K -->|"Không"| I
    K -->|"Có"| L["REGRESSION_PASS_PENDING_RELEASE_APPROVAL"]
```

Các đối tượng cần tách:

| Đối tượng | Định danh gợi ý | Bản chất |
| --- | --- | --- |
| Golden package | `golden_id+golden_version` | Bộ input/oracle được duyệt, không sửa âm thầm |
| Source record version | `source_namespace+record_id+record_version` | Đơn vị dữ liệu được kiểm |
| Rule expectation | `golden_id+rule_id+scope_key` | Rule/version phải chạy và expected outcome |
| Candidate build | `commit_sha+build_digest+rule_bundle_version` | Cái được đánh giá |
| Regression run | `test_run_id` | Một lần kiểm candidate trên golden |
| Execution attempt | `test_run_id+attempt_id` | Retry/crash/timeout, không phải source record |
| Actual emission | `test_run+source_key+rule_key+attempt` | Có thể trùng do replay; giữ để phát hiện |
| Reconciliation diff | `test_run+source_key+rule_key+diff_type` | Thiếu, thừa, sai outcome/metric/evidence |
| Release decision | `candidate+golden-set+policy+approval` | Cổng cho deploy, không tự phát hành |

**Một regression test PASS** chỉ chứng minh candidate tương thích với **tập golden và contract đã chọn**. Nó không bảo đảm tất cả dữ liệu production tương lai đều tốt hoặc không có bug ở ngoài coverage.

## 4. Chốt grain và danh mục kỳ vọng trước khi so kết quả

### 4.1. Không dùng `COUNT(*)` thay cho source identity

Trong ví dụ, mỗi record thuộc một phiên bản nguồn xác định:

```text
(golden_id, source_system, source_record_id, source_version)
```

Kết quả required rule theo mỗi record có khóa:

```text
(test_run_id, source_record_id, source_version,
 rule_id, rule_scope_key)
```

Nếu một event chứa nhiều items hoặc rule đánh theo cả cửa sổ, thêm **đúng grain** vào `scope_key` như `items/0`, `partition/day`, `group_key` hoặc `window_id`. **Đừng cố biến rule window-level thành một row per record** nếu nghiệp vụ cần so toàn tập.

### 4.2. “Đủ bản ghi” khác “đủ quy tắc”

Một pipeline có thể đọc đủ 6 orders nhưng chỉ chạy 2/3 required rules:

```text
source_record_coverage = 6 / 6
expected_rule_pair_coverage = 12 / 18
```

Nếu rule bị bỏ khỏi code, bảng actual sẽ không có row; một bài test chỉ đọc actual và `GROUP BY rule_id` **không thể tự biết rule nào bị thiếu**. Phải bắt đầu từ **approved expected-rule manifest** rồi `LEFT JOIN` actual.

### 4.3. Không giả định `NOT_APPLICABLE` khi evaluator không chạy

`NOT_APPLICABLE` chỉ hợp lệ khi có **scope/applicability evidence** (ví dụ country-specific rule chỉ áp cho country A). Một rule timeout, disabled, mất reference hoặc chưa chạy **không** là N/A:

```text
NOT_EVALUATED       -> chưa có result
EVALUATION_ERROR    -> lỗi kỹ thuật khi kiểm
REFERENCE_NOT_READY -> dependency chưa đủ
REVIEW_REQUIRED     -> cần xác minh thủ công
NOT_APPLICABLE      -> rule ngoài scope theo policy có chứng cứ
PASS                -> đã đo và đạt
FAIL                -> đã đo và vi phạm
```

Trong regression, nếu golden kỳ vọng `PASS` mà candidate trả `EVALUATION_ERROR`, kết luận là **không chứng minh được tương đương**, không phải “tạm PASS”. Nếu golden kỳ vọng lỗi kỹ thuật để test failure handling, cần test **đúng loại error**, **không** gán lỗi kỹ thuật thành lỗi dữ liệu.

## 5. Những gì phải cố định để replay có cùng nghĩa

| Yếu tố | Tại sao có thể đổi kết quả? | Kiểm soát |
| --- | --- | --- |
| Raw source bytes/object versions | Bytes/field values thay sau backfill | Immutable refs/digest |
| Source manifest | Missing partition/record làm mẫu số đổi | Signed/approved expected scope |
| Schema/decoder version | Null/default/duplicate keys khác nghĩa | Parser build + contract |
| Rule ID/version/parameters | Logic và threshold đổi | Rule manifest, fingerprints |
| Reference dataset version | Customer/currency lookup thay | Pinned reference snapshot, as-of |
| Evaluation clock | Freshness và window cutoff thay | Frozen clock/injected time |
| Timezone/calendar | Date partitions, DST, business days | Explicit timezone and calendar version |
| Normalization/canonicalization | Unicode, whitespace, currency units khác | Canonicalization version |
| Sampling seed/frame | Random subset thay mỗi lần | Seed, frame, weights hoặc full census |
| Sorting and iteration | Output order có thể không ổn định | Compare by stable keys, not row order |
| Concurrency/retry | Duplicate/missing emissions | Idempotent keys and attempt ledger |
| Tolerances | ±0.01 khác ±0.1 | Exact comparator policy version |
| Infrastructure/runtime | Collation/library behavior khác | Build, engine/database version and locale |
| Sensitive-data masking | Tokenization có thể đổi output | Versioned privacy/masking policy |

### 5.1. Không sử dụng `CURRENT_DATE` làm chuẩn cố định

Một rule:

```sql
-- Anti-pattern trong regression fixture:
WHERE received_at >= CURRENT_DATE - INTERVAL '7 days'
```

Sẽ kiểm **một phạm vi khác** khi chạy lại vào ngày khác. Hãy truyền explicit `evaluation_as_of` hoặc **frozen reference clock**; test evidence phải ghi mốc đã sử dụng.

### 5.2. Không dùng latest reference

Nếu golden dùng `customer-reference-v5` nhưng candidate dùng v6, khác biệt có thể do **reference data thay**, không phải code regression. Để so **cùng nghĩa**, pin cùng snapshot. Nếu mục tiêu là kiểm **upgrade reference**, lập **migration test riêng** với expected outcome changes được duyệt.

### 5.3. Không coi checksum là phép kiểm nghiệp vụ

SHA-256 xác minh bytes khớp expected digest **từ nguồn đáng tin**, không chứng minh nội dung đó có customer ID đúng hoặc amount hợp lệ. Một bản snapshot có digest khớp vẫn có thể chứa lỗi cố ý. Cần cả **integrity assurance** và **semantic oracle**.

## 6. Quy trình xây dựng và phê duyệt golden snapshot

Không bắt đầu bằng việc chạy bản build mới rồi xuất mọi output thành expected. Quy trình nên tách **nguồn dữ liệu**, **định nghĩa kỳ vọng** và **chấp thuận**.

### 6.1. Chọn nguồn và phạm vi phủ

Trước tiên mô tả rủi ro cần phát hiện:

| Rủi ro | Trường hợp nên có trong golden |
| --- | --- |
| Thiếu/NULL | Missing field, explicit NULL, blank string, empty array |
| Sai kiểu/miền | Số âm, chuỗi thay số, currency không hỗ trợ, timestamp sai |
| Không chính xác | Sai số lượng khi join, giá đơn vị nhầm, reference ID không tồn tại |
| Không nhất quán | Header amount khác tổng items, cross-field contradiction |
| Trùng | Duplicate source record/version, duplicate business key, retry emissions |
| Không kịp thời | Event đến muộn, missing period, future timestamp và expired record |
| Parser/structure | Unicode normalization, nested arrays/maps, duplicate JSON keys |
| Vận hành | Worker timeout, reference unavailable, evidence upload fail, partial retries |
| An toàn | Payload có PII, chuỗi dài/độc hại, quyền hạn và retention |

**Không chỉ chọn bản ghi “phổ biến”.** Bộ hồi quy cần tập hợp những **ca lỗi từng gặp**, các trường hợp cực trị và negative cases được thiết kế cố ý. Có thể dùng dữ liệu tổng hợp/ẩn danh có kiểm soát để bổ sung ranh giới hiếm gặp mà không cần giữ PII production vô thời hạn.

### 6.2. Thu thập ảnh chụp từ nguồn có thẩm quyền

1. Chốt `source_snapshot_id`, cutoff, partitions/files, expected record identities và versions.
2. Xác minh **độ đầy đủ nguồn** từ manifest/delivery ledger độc lập; không chỉ `COUNT(*)` trên bảng đã ingest.
3. Ghi source refs và exact byte digests khi có, cả parser/decoder version và raw representation.
4. Phân loại dữ liệu nhạy cảm, quyền truy cập, hạn lưu và khả năng replay.
5. Nếu có CDC/PATCH, dựng **full snapshot** đúng operation semantics trước khi đánh rule cần toàn bản ghi.

### 6.3. Xây oracle độc lập

Một kết quả expected được xác nhận có thể đến từ:

- Nghiệp vụ/data steward kiểm mẫu đã chọn và ghi lý do.
- Một phép tính **độc lập** bằng SQL hoặc Java implementation khác, review kết quả chênh lệch.
- Reference authoritative snapshot đã chốt version.
- Test design từ business requirement và boundary values có expected rõ.
- Property/invariant toán học được chứng minh theo grain.

**Tránh oracle vòng tròn:** Chạy implementation A để tạo output, rồi kiểm implementation B bằng output A **mà không thẩm định A**. Cả hai có thể dùng cùng parser bug, cùng reference sai hoặc cùng cách đếm sai. Nên có **human-reviewed exception list, cross-check logic khác đường đi và mutation tests**.

### 6.4. Nêu rõ ai/phương pháp xác nhận

Một record-level oracle nên có:

```json
{
  "golden_id": "G1",
  "source_record_id": "O-002",
  "source_version_id": "V1",
  "rule_id": "CUSTOMER_REQUIRED",
  "rule_version": "3.0.0",
  "expected_outcome": "FAIL",
  "expected_reason_code": "MISSING_CUSTOMER",
  "review_method": "SOURCE_FIELD_REVIEW",
  "reviewer_ref": "restricted:review/team-data-steward",
  "approval_ref": "restricted:approval/G1-v1",
  "source_evidence_ref": "restricted:raw/G1/O-002/V1"
}
```

**Không bịa reviewer signature hoặc digest khi chưa có.** Fixture SQL sắp tới giữ trường `approval_state='DEMO_ONLY'`; nó minh họa đối soát nhưng **chưa phải pipeline chứng cứ production**.

### 6.5. Khóa golden sau phê duyệt

Một golden package đã duyệt nên là **immutable hoặc versioned append-only**. Khi phát hiện oracle sai:

```text
G1 v1 -> approved, later found wrong expectation
G1 v2 -> corrected expectation, reviewed, with supersedes
G1 v1 -> retained as historical evidence under retention policy
```

Không chỉnh một file `golden.csv` trong place rồi để CI hôm nay so với một baseline khác CI hôm qua mà không có thay đổi ID/version và approval.

## 7. Những phép so sánh cần hỗ trợ

### 7.1. So sánh exact theo khóa và outcome

Với một rule deterministic trên input/reference frozen, tiêu chí có thể là:

```text
expected source-record key set == observed key set
expected required rule key set == actual distinct rule key set
exactly one settled result per logical key
expected outcome == actual outcome
expected reason code == actual reason code
expected metric unit and comparator == actual
evidence exists and corresponds to same source/rule/version
```

**Không yêu cầu thứ tự vật lý rows giống nhau** nếu kết quả có grain/set semantics. Nếu dữ liệu là **ordered sequence**, thứ tự chính là một phần của grain; lưu ordinal rồi so.

### 7.2. So sánh theo multiset/bag, không làm mất duplicate

SQL table có ngữ nghĩa **bag of rows**. Nếu lấy `DISTINCT` trước khi kiểm:

```text
golden:   [A, B, C]
actual:   [A, A, C]
COUNT:    3 vs 3
DISTINCT: 3 vs 2
```

Trên record–rule, một duplicate có thể bị che bởi mapping `Map<RuleKey, Result>` vì key sau **ghi đè** trước. Hãy kiểm **multiplicity** của emissions trước khi chuẩn hóa thành một map.

### 7.3. Canonicalize trước khi so — nhưng có phiên bản

| Thuộc tính | Exact byte comparison? | Canonical/semantic comparison? |
| --- | --- | --- |
| Source raw file | Có nếu mục tiêu byte fidelity | Không thay thế kiểm raw integrity |
| JSON object key order | Có thể khác dù cùng đối tượng | Sort keys theo canonicalization version |
| JSON array order | Thường có nghĩa | Bảo toàn ordinal nếu source contract ordered |
| SQL NULL vs JSON null | Khác semantic khi parse | Phân biệt presence/type, không gộp tùy tiện |
| String Unicode | NFC/NFD có thể khác bytes | Chỉ normalize theo field contract |
| Khoảng trắng | Có thể có nghĩa trong tên/mã | Trim/collapse **chỉ khi rule quy định** |
| Decimal 1.0 vs 1.00 | Bytes khác | Có thể so giá trị nếu scale không có nghĩa |
| Currency | 100 USD và 100 VND không tương đương | So cùng currency/minor unit/version |
| Timestamp | Cùng instant khác offset hiển thị | So instant hoặc local-calendar theo contract |
| JSON object field không quan trọng | Có thể biến đổi bởi serializer | Ignore field **được allowlist rõ** |
| Generated run ID | Thường đổi mỗi lần chạy | Map theo test context, không xóa lineage |

**Không chuẩn hóa quá mức.** Ví dụ, `"A B"` và `"AB"` có thể là hai business keys khác nhau; bỏ mọi whitespace để “ít diff” có thể biến lỗi dữ liệu thành PASS giả.

### 7.4. Numeric comparisons có tolerance phải có ngân sách

Với **money minor units**, thường nên **so exact integer**. Với float measurement từ thuật toán thống kê có sai số chấp nhận được, xác định:

\[
|a-e| \le \max(\varepsilon_{\mathrm{abs}},
   \varepsilon_{\mathrm{rel}}\cdot |e|).
\]

Ở đây `a` là actual, `e` là expected. Ngưỡng cần được **phê duyệt theo đơn vị và mục đích**; không nên tự dùng `±1%` cho mọi số tiền. Một tolerance rộng có thể che lỗi nghiêm trọng, còn tolerance bằng 0 cho floating point reduction không kết hợp thứ tự có thể gây flaky tests.

### 7.5. Phân biệt thay đổi tương thích và hồi quy thật

Các thay đổi có thể **có chủ đích**:

```text
Rule CUSTOMER_REQUIRED v3 -> v4:
  country-specific exemption added
  expected outcome for selected records changes
```

Không tự coi mọi diff là bug; nhưng **cũng không auto-approve diff**. Nên có:

- **Compatibility run:** cùng rule/reference/cutoff, xác nhận candidate mới không đổi outcome ngoài ý muốn.
- **Migration run:** thử rule mới với golden expectation **phiên bản mới**, có danh sách expected changes được duyệt.
- **Shadow run:** song song hai implementations trên cùng source, so các metrics/record-level diff trước khi rollout.

**Test PASS** với golden mới không chứng minh bản golden mới đúng. Phải review lý do mọi expected change, nhất là khi số FAIL giảm.

## 8. Thiết kế độ bao phủ và giới hạn của regression snapshots

### 8.1. Coverage có nhiều mẫu số

Các metric không nên gộp:

\[
\mathrm{SourceCoverage}
=\frac{\#\mathrm{captured\ expected\ source\ versions}}
{\#\mathrm{expected\ source\ versions}},
\]

\[
\mathrm{RulePairCoverage}
=\frac{\#\mathrm{expected\ pairs\ with\ conclusive\ actual}}
{\#\mathrm{expected\ applicable\ record-rule\ pairs}},
\]

\[
\mathrm{GoldenCaseCoverage}
=\frac{\#\mathrm{approved\ test\ cases\ executed}}
{\#\mathrm{approved\ applicable\ test\ cases}}.
\]

Nếu 18 rows được phát nhưng chỉ 17 distinct pairs, **row coverage không được báo 100%**. Nếu một source record không có mặt, `RulePairCoverage` trên **actual source rows** sẽ tạo mẫu số sai; phải dùng **expected source frame**.

### 8.2. Risk-based suite vs statistical population estimate

Một golden gồm 6 records hoặc vài nghìn edge cases **không phải mẫu ngẫu nhiên đại diện production**. Nó đặc biệt tốt để phát hiện **hồi quy đã biết và contract violation**, nhưng **không** cho phép nói “xác suất lỗi production dưới 0,1%” chỉ từ việc tất cả golden tests PASS.

Muốn suy luận tỷ lệ lỗi toàn population cần **sampling frame, selection design, n, weights, uncertainty và source completeness** khác; thường kết hợp regression suite với profiling, monitor production và statistical drift controls.

### 8.3. Mutation testing cho chính bộ kiểm thử

Trước khi tin suite, hãy **cố ý gây lỗi**:

- Xóa result của một required rule.
- Đổi một expected FAIL thành PASS.
- Nhân đôi một emission từ retry.
- Tăng amount ở một record sát threshold.
- Đổi reference version.
- Bỏ qua source partition.
- Đảo thứ tự array trong rule cần preserve ordinal.
- Trả `NOT_APPLICABLE` không có applicability evidence.

Suite tốt phải **FAIL và chỉ ra đúng source/rule/path**, không chỉ thay một chỉ số tổng.

## 9. PostgreSQL: lưu golden package, source và required rule manifest

Các truy vấn dưới đây thiết kế cho **PostgreSQL**. Fixture sử dụng một golden package `G1` và regression run `T1`. Các giá trị `restricted:...` là **tham chiếu minh họa**, không trỏ tới object storage thật và chưa có digest đã xác minh. Đừng đánh dấu `APPROVED` chỉ vì đã chạy SQL; việc phê duyệt và xác minh bytes trong production là quy trình riêng.

### 9.1. Bảng manifest và run metadata

```sql
CREATE TABLE dq_reg_golden_packages (
    golden_id                 TEXT PRIMARY KEY,
    source_snapshot_ref       TEXT NOT NULL,
    source_manifest_ref       TEXT NOT NULL,
    source_schema_version     TEXT NOT NULL,
    rule_manifest_version     TEXT NOT NULL,
    reference_snapshot_ref    TEXT NOT NULL,
    parser_contract_version   TEXT NOT NULL,
    canonicalization_version  TEXT NOT NULL,
    evaluation_as_of          TIMESTAMPTZ NOT NULL,
    expected_source_record_n  INTEGER NOT NULL
        CHECK (expected_source_record_n > 0),
    approved_state            TEXT NOT NULL
        CHECK (approved_state IN (
            'DEMO_ONLY','REVIEWED','APPROVED','REVOKED'
        )),
    integrity_state           TEXT NOT NULL
        CHECK (integrity_state IN (
            'DEMO_NOT_CRYPTO_VERIFIED',
            'VERIFIED','FAILED','EXPIRED'
        )),
    approval_ref              TEXT,
    created_at                TIMESTAMPTZ NOT NULL,
    CHECK (
        approved_state <> 'APPROVED'
        OR approval_ref IS NOT NULL
    )
);

CREATE TABLE dq_reg_test_runs (
    test_run_id             TEXT PRIMARY KEY,
    golden_id               TEXT NOT NULL
        REFERENCES dq_reg_golden_packages(golden_id),
    candidate_build         TEXT NOT NULL,
    candidate_rule_bundle   TEXT NOT NULL,
    test_mode               TEXT NOT NULL
        CHECK (test_mode IN (
            'COMPATIBILITY','MIGRATION','SHADOW'
        )),
    test_started_at         TIMESTAMPTZ NOT NULL,
    test_finished_at        TIMESTAMPTZ,
    execution_state         TEXT NOT NULL
        CHECK (execution_state IN (
            'CREATED','RUNNING','FINISHED',
            'FAILED_EXECUTION'
        ))
);
```

**Tách `execution_state` và quyết định hồi quy:** `FINISHED` chỉ nghĩa evaluator hoàn tất attempt; không có nghĩa results khớp golden. Trên fixture, `T1` có thể FINISHED nhưng **REGRESSION_FAIL**.

### 9.2. Bảng expected source records

```sql
CREATE TABLE dq_reg_expected_sources (
    golden_id           TEXT NOT NULL
        REFERENCES dq_reg_golden_packages(golden_id),
    source_record_id    TEXT NOT NULL,
    source_version_id   TEXT NOT NULL,
    raw_payload         JSONB NOT NULL
        CHECK (jsonb_typeof(raw_payload) = 'object'),
    raw_evidence_ref    TEXT NOT NULL,
    PRIMARY KEY (
        golden_id, source_record_id, source_version_id
    )
);
```

Giả định **một source record version = một JSON object** và tất cả expected records đã được xác thực theo source manifest. Với batch partitions/files, cần một bảng **expected files/partitions** và kiểm đủ nguồn trước khi so records. Trong bài này, mã `O-001` là source ID ổn định trong golden; `raw_payload->>'order_id'` phải được kiểm có khớp source ID và version, không tự lấy payload value thay envelope khi bị mâu thuẫn.

### 9.3. Required rules được tách khỏi actual outputs

```sql
CREATE TABLE dq_reg_expected_rules (
    golden_id            TEXT NOT NULL
        REFERENCES dq_reg_golden_packages(golden_id),
    rule_id              TEXT NOT NULL,
    rule_version         TEXT NOT NULL,
    required             BOOLEAN NOT NULL DEFAULT TRUE,
    applies_to           TEXT NOT NULL,
    evaluation_mode      TEXT NOT NULL
        CHECK (evaluation_mode IN (
            'FULL_CENSUS','SAMPLE','WINDOW'
        )),
    expected_metric_unit TEXT,
    PRIMARY KEY (golden_id, rule_id)
);
```

Trong fixture, ba rules là **FULL_CENSUS / ALL_RECORDS**. Các rule có `applies_to` theo từng quốc gia, payment type hoặc business window cần **expected applicability records**; không bỏ một rule ra khỏi matrix chỉ vì candidate không chạy.

### 9.4. Expected outcomes độc lập với candidate

```sql
CREATE TABLE dq_reg_expected_outcomes (
    golden_id          TEXT NOT NULL,
    source_record_id   TEXT NOT NULL,
    source_version_id  TEXT NOT NULL,
    rule_id            TEXT NOT NULL,
    rule_version       TEXT NOT NULL,
    expected_outcome   TEXT NOT NULL
        CHECK (expected_outcome IN (
            'PASS','FAIL','NOT_APPLICABLE',
            'REVIEW_REQUIRED'
        )),
    expected_reason_code TEXT,
    oracle_evidence_ref  TEXT NOT NULL,
    review_method        TEXT NOT NULL,
    PRIMARY KEY (
        golden_id, source_record_id,
        source_version_id, rule_id
    ),
    FOREIGN KEY (
        golden_id, source_record_id, source_version_id
    ) REFERENCES dq_reg_expected_sources(
        golden_id, source_record_id, source_version_id
    ),
    FOREIGN KEY (golden_id, rule_id)
        REFERENCES dq_reg_expected_rules(golden_id, rule_id),
    CHECK (
        expected_outcome <> 'FAIL'
        OR NULLIF(BTRIM(expected_reason_code),'') IS NOT NULL
    )
);
```

**Oracle evidence ref** phải gắn với phê duyệt/review, nhưng SQL sample không chứng thực chữ ký. Production cần ràng buộc `rule_version` khớp expected rule manifest và `expected_outcomes` đủ mọi required pairs; những ràng buộc liên bảng thường triển khai bằng reconciliation finalizer, không chỉ bằng CHECK.

### 9.5. Actual emissions giữ nguyên cả duplicates

```sql
CREATE TABLE dq_reg_actual_emissions (
    test_run_id        TEXT NOT NULL
        REFERENCES dq_reg_test_runs(test_run_id),
    emission_id        TEXT NOT NULL,
    source_record_id   TEXT NOT NULL,
    source_version_id  TEXT NOT NULL,
    rule_id            TEXT NOT NULL,
    rule_version       TEXT NOT NULL,
    actual_outcome     TEXT NOT NULL
        CHECK (actual_outcome IN (
            'PASS','FAIL','NOT_APPLICABLE',
            'EVALUATION_ERROR','REFERENCE_NOT_READY',
            'REVIEW_REQUIRED'
        )),
    actual_reason_code TEXT,
    attempt_id         TEXT NOT NULL,
    evidence_ref       TEXT,
    evaluated_at       TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (test_run_id, emission_id),
    CHECK (
        actual_outcome NOT IN ('PASS','FAIL')
        OR NULLIF(BTRIM(evidence_ref),'') IS NOT NULL
    )
);
```

**Tại sao không gắn FK trực tiếp vào expected outcomes?** Ta cố ý muốn phát hiện **unrecognized source ID, unexpected rule ID, version mismatch và extra rows** thay vì để chúng biến mất trước khi audit. Final result table có thể dùng khóa logical duy nhất và idempotent compare-on-conflict, nhưng **emission/attempt ledger phải cho thấy worker đã phát gì**.

## 10. PostgreSQL: tạo golden fixture sáu bản ghi

### 10.1. Golden package và test run

```sql
INSERT INTO dq_reg_golden_packages (
    golden_id, source_snapshot_ref, source_manifest_ref,
    source_schema_version, rule_manifest_version,
    reference_snapshot_ref, parser_contract_version,
    canonicalization_version, evaluation_as_of,
    expected_source_record_n, approved_state,
    integrity_state, approval_ref, created_at
) VALUES (
    'G1','restricted:raw-snapshot/G1-v1',
    'restricted:source-manifest/G1-v1',
    'orders-schema-v2','rules-v3',
    'restricted:references/G1-ref-v2',
    'parser-v4','canonical-v2',
    TIMESTAMPTZ '2026-12-09 23:00:00+00',
    6,'DEMO_ONLY','DEMO_NOT_CRYPTO_VERIFIED',NULL,
    TIMESTAMPTZ '2026-12-09 23:05:00+00'
);

INSERT INTO dq_reg_test_runs (
    test_run_id, golden_id, candidate_build,
    candidate_rule_bundle, test_mode,
    test_started_at, test_finished_at, execution_state
) VALUES (
    'T1','G1','candidate-build-042',
    'rules-v3','COMPATIBILITY',
    TIMESTAMPTZ '2026-12-10 00:10:00+00',
    TIMESTAMPTZ '2026-12-10 00:10:10+00',
    'FINISHED'
);
```

Trong production, muốn có kết luận release-grade phải **nâng package lên APPROVED và integrity VERIFIED sau đúng quy trình**, không dùng dữ liệu `DEMO_ONLY` để cấp phép phát hành.

### 10.2. Sáu source record versions

```sql
INSERT INTO dq_reg_expected_sources (
    golden_id, source_record_id, source_version_id,
    raw_payload, raw_evidence_ref
) VALUES
('G1','O-001','V1',
 '{"order_id":"O-001","customer_id":"C-01",
   "amount_minor":1000,"currency":"VND"}'::jsonb,
 'restricted:raw/G1/O-001/V1'),
('G1','O-002','V1',
 '{"order_id":"O-002","customer_id":null,
   "amount_minor":1200,"currency":"VND"}'::jsonb,
 'restricted:raw/G1/O-002/V1'),
('G1','O-003','V1',
 '{"order_id":"O-003","customer_id":"C-03",
   "amount_minor":-50,"currency":"VND"}'::jsonb,
 'restricted:raw/G1/O-003/V1'),
('G1','O-004','V1',
 '{"order_id":"O-004","customer_id":"C-04",
   "amount_minor":200,"currency":"XYZ"}'::jsonb,
 'restricted:raw/G1/O-004/V1'),
('G1','O-005','V1',
 '{"order_id":"O-005","customer_id":"C-05",
   "amount_minor":700,"currency":"USD"}'::jsonb,
 'restricted:raw/G1/O-005/V1'),
('G1','O-006','V1',
 '{"order_id":"O-006","customer_id":"C-06",
   "amount_minor":900,"currency":"VND"}'::jsonb,
 'restricted:raw/G1/O-006/V1');

INSERT INTO dq_reg_expected_rules (
    golden_id, rule_id, rule_version,
    required, applies_to, evaluation_mode,
    expected_metric_unit
) VALUES
('G1','CUSTOMER_REQUIRED','3.0.0',TRUE,
 'ALL_RECORDS','FULL_CENSUS','BOOLEAN'),
('G1','AMOUNT_NONNEGATIVE','2.1.0',TRUE,
 'ALL_RECORDS','FULL_CENSUS','BOOLEAN'),
('G1','CURRENCY_ALLOWED','2.0.0',TRUE,
 'ALL_RECORDS','FULL_CENSUS','BOOLEAN');
```

**Để schema thật mạnh hơn:** Lưu country/tenant, source partition/version và stable record grain; `rule_version`/`reference_snapshot` phải gắn với expected result. Chỉ lưu `rule_id` và output state trong một CSV sẽ làm mất ngữ cảnh khi rule được sửa.

### 10.3. Golden expected outcomes là danh sách đã review

Các giá trị sau được **khai báo thủ công** bằng fixture chứ **không tính bằng chính candidate validator**.

```sql
INSERT INTO dq_reg_expected_outcomes (
    golden_id, source_record_id, source_version_id,
    rule_id, rule_version,
    expected_outcome, expected_reason_code,
    oracle_evidence_ref, review_method
)
SELECT
    'G1', v.source_id, 'V1',
    v.rule_id,
    CASE v.rule_id
        WHEN 'CUSTOMER_REQUIRED' THEN '3.0.0'
        WHEN 'AMOUNT_NONNEGATIVE' THEN '2.1.0'
        ELSE '2.0.0'
    END AS rule_version,
    v.outcome, v.reason,
    'restricted:oracle/G1/'
        || v.source_id || '/' || v.rule_id,
    'INDEPENDENT_REVIEWED_FIXTURE'
FROM (VALUES
    ('O-001','CUSTOMER_REQUIRED','PASS',NULL),
    ('O-001','AMOUNT_NONNEGATIVE','PASS',NULL),
    ('O-001','CURRENCY_ALLOWED','PASS',NULL),

    ('O-002','CUSTOMER_REQUIRED','FAIL','MISSING_CUSTOMER'),
    ('O-002','AMOUNT_NONNEGATIVE','PASS',NULL),
    ('O-002','CURRENCY_ALLOWED','PASS',NULL),

    ('O-003','CUSTOMER_REQUIRED','PASS',NULL),
    ('O-003','AMOUNT_NONNEGATIVE','FAIL','NEGATIVE_AMOUNT'),
    ('O-003','CURRENCY_ALLOWED','PASS',NULL),

    ('O-004','CUSTOMER_REQUIRED','PASS',NULL),
    ('O-004','AMOUNT_NONNEGATIVE','PASS',NULL),
    ('O-004','CURRENCY_ALLOWED','FAIL','CURRENCY_NOT_ALLOWED'),

    ('O-005','CUSTOMER_REQUIRED','PASS',NULL),
    ('O-005','AMOUNT_NONNEGATIVE','PASS',NULL),
    ('O-005','CURRENCY_ALLOWED','PASS',NULL),

    ('O-006','CUSTOMER_REQUIRED','PASS',NULL),
    ('O-006','AMOUNT_NONNEGATIVE','PASS',NULL),
    ('O-006','CURRENCY_ALLOWED','PASS',NULL)
) AS v(source_id, rule_id, outcome, reason);
```

**Kỳ vọng:** 18 rows, 15 PASS, 3 FAIL. `oracle_evidence_ref` trong fixture là chuỗi demo, **không khẳng định** đã thực sự có một reviewer độc lập hay file evidence có chữ ký; trong một hệ sản xuất, không được tự gán review method mà thiếu quy trình và artifact tương ứng.

### 10.4. Kiểm golden có đủ expected pairs, không chỉ tổng 18

```sql
WITH expected_pairs AS (
    SELECT
        s.golden_id, s.source_record_id, s.source_version_id,
        r.rule_id, r.rule_version
    FROM dq_reg_expected_sources AS s
    JOIN dq_reg_expected_rules AS r
      ON r.golden_id = s.golden_id
     AND r.required
     AND r.applies_to = 'ALL_RECORDS'
     AND r.evaluation_mode = 'FULL_CENSUS'
    WHERE s.golden_id = 'G1'
)
SELECT
    p.source_record_id,
    p.rule_id,
    p.rule_version,
    e.expected_outcome
FROM expected_pairs AS p
LEFT JOIN dq_reg_expected_outcomes AS e
  ON e.golden_id = p.golden_id
 AND e.source_record_id = p.source_record_id
 AND e.source_version_id = p.source_version_id
 AND e.rule_id = p.rule_id
WHERE e.rule_id IS NULL
   OR e.rule_version IS DISTINCT FROM p.rule_version
ORDER BY p.source_record_id, p.rule_id;
```

**Kỳ vọng:** không có hàng. Nếu golden oracle thiếu một rule hoặc sử dụng version cũ, **đừng bắt candidate phải khớp một baseline không hoàn chỉnh**; sửa thông qua golden version mới có review, không tự chuyển missing expectation thành PASS.

## 11. PostgreSQL: tạo candidate output có ba lỗi hồi quy

Để mô phỏng một build mới mắc lỗi, phần này lấy danh sách expected outcomes **chỉ làm nguồn sinh fixture lỗi**; trong hệ thật, `dq_reg_actual_emissions` được nạp từ **candidate validator độc lập chạy trên raw snapshot**, không copy oracle. Việc dùng `SELECT` từ oracle dưới đây là **kỹ thuật dựng ca kiểm thử cố ý**, không phải thiết kế pipeline golden-vs-candidate được phép trong production.

### 11.1. Candidate phát 17 logical keys, mất một required result

```sql
INSERT INTO dq_reg_actual_emissions (
    test_run_id, emission_id, source_record_id,
    source_version_id, rule_id, rule_version,
    actual_outcome, actual_reason_code, attempt_id,
    evidence_ref, evaluated_at
)
SELECT
    'T1',
    'E-' || e.source_record_id || '-' || e.rule_id,
    e.source_record_id,
    e.source_version_id,
    e.rule_id,
    e.rule_version,
    CASE
        WHEN e.source_record_id = 'O-002'
         AND e.rule_id = 'CUSTOMER_REQUIRED'
            THEN 'PASS' -- Hồi quy cố ý: false negative.
        ELSE e.expected_outcome
    END,
    CASE
        WHEN e.source_record_id = 'O-002'
         AND e.rule_id = 'CUSTOMER_REQUIRED'
            THEN NULL
        ELSE e.expected_reason_code
    END,
    'A1',
    'restricted:actual/T1/'
        || e.source_record_id || '/' || e.rule_id,
    TIMESTAMPTZ '2026-12-10 00:10:04+00'
FROM dq_reg_expected_outcomes AS e
WHERE e.golden_id = 'G1'
  AND NOT (
      e.source_record_id = 'O-005'
      AND e.rule_id = 'CURRENCY_ALLOWED'
  );
```

**Kỳ vọng:** 17 rows. Đã thiếu `O-005/CURRENCY_ALLOWED` và thay `O-002/CUSTOMER_REQUIRED` thành PASS. Hệ thực tế cần lưu cả **attempt diagnostics** khi có rule bị skip, nhưng kể cả **không có attempt row**, audit phải phát hiện **missing expected pair** từ manifest.

### 11.2. Candidate phát lại một result để che total count

```sql
INSERT INTO dq_reg_actual_emissions (
    test_run_id, emission_id, source_record_id,
    source_version_id, rule_id, rule_version,
    actual_outcome, actual_reason_code, attempt_id,
    evidence_ref, evaluated_at
) VALUES (
    'T1','E-RETRY-O-001-CUSTOMER_REQUIRED',
    'O-001','V1','CUSTOMER_REQUIRED','3.0.0',
    'PASS',NULL,'A2',
    'restricted:actual/T1/O-001/CUSTOMER_REQUIRED/retry',
    TIMESTAMPTZ '2026-12-10 00:10:05+00'
);
```

**Kỳ vọng:** tổng 18 emission rows nhưng chỉ 17 distinct logical keys. **Emissions** là nơi ghi những gì candidate thật sự phát; một final output idempotent có thể hợp nhất replay cùng content thành một logical result, nhưng test phải **vẫn kiểm được raw attempts/multiplicity** nếu contract yêu cầu không tạo duplicate side effects.

### 11.3. Phép kiểm đếm tổng cố ý đánh lừa

```sql
SELECT
    (SELECT COUNT(*)
     FROM dq_reg_expected_outcomes
     WHERE golden_id = 'G1') AS expected_rows,
    (SELECT COUNT(*)
     FROM dq_reg_actual_emissions
     WHERE test_run_id = 'T1') AS actual_emissions,
    (SELECT COUNT(*)
     FROM (
         SELECT DISTINCT source_record_id,
                         source_version_id, rule_id
         FROM dq_reg_actual_emissions
         WHERE test_run_id = 'T1'
     ) AS x) AS actual_distinct_pairs;
```

**Kỳ vọng:** `expected_rows=18`, `actual_emissions=18`, `actual_distinct_pairs=17`. Một test chỉ có `expected_rows=actual_emissions` sẽ **PASS sai**.

## 12. PostgreSQL: audit đầy đủ expected–actual theo từng rule key

### 12.1. Giữ multiplicity trước khi chọn một actual outcome

Không dùng `ROW_NUMBER() ... WHERE rn=1` như bước đầu tiên rồi mất dấu duplicate. Trước tiên nhóm actual emissions theo logical key và tính:

```sql
CREATE VIEW dq_reg_actual_key_rollup AS
SELECT
    test_run_id,
    source_record_id,
    source_version_id,
    rule_id,
    COUNT(*) AS emission_n,
    COUNT(DISTINCT rule_version) AS distinct_rule_version_n,
    COUNT(DISTINCT actual_outcome) AS distinct_outcome_n,
    MIN(rule_version) AS min_rule_version,
    MAX(rule_version) AS max_rule_version,
    MIN(actual_outcome) AS min_actual_outcome,
    MAX(actual_outcome) AS max_actual_outcome,
    MIN(actual_reason_code) AS min_reason_code,
    MAX(actual_reason_code) AS max_reason_code,
    BOOL_AND(
        NULLIF(BTRIM(evidence_ref),'') IS NOT NULL
    ) AS all_have_evidence_ref,
    ARRAY_AGG(
        emission_id ORDER BY emission_id
    ) AS emission_ids
FROM dq_reg_actual_emissions
GROUP BY
    test_run_id, source_record_id,
    source_version_id, rule_id;
```

Các `MIN/MAX` ở đây chỉ phục vụ phát hiện sự khác nhau trong cùng key. **Nếu emission_n>1, không được lấy MIN actual outcome làm “kết quả đã chọn” rồi gọi đúng**; duplicate/conflict cần một bước xử lý riêng.

### 12.2. View so từng expected pair với actual emissions

```sql
CREATE VIEW dq_reg_expected_actual_audit AS
WITH expected_pairs AS (
    SELECT
        t.test_run_id,
        t.golden_id,
        s.source_record_id,
        s.source_version_id,
        r.rule_id,
        r.rule_version AS required_rule_version
    FROM dq_reg_test_runs AS t
    JOIN dq_reg_expected_sources AS s
      ON s.golden_id = t.golden_id
    JOIN dq_reg_expected_rules AS r
      ON r.golden_id = t.golden_id
     AND r.required
     AND r.applies_to = 'ALL_RECORDS'
     AND r.evaluation_mode = 'FULL_CENSUS'
),
comparisons AS (
    SELECT
        p.*,
        e.expected_outcome,
        e.expected_reason_code,
        e.rule_version AS oracle_rule_version,
        a.emission_n,
        a.distinct_rule_version_n,
        a.distinct_outcome_n,
        a.min_rule_version,
        a.max_rule_version,
        a.min_actual_outcome,
        a.max_actual_outcome,
        a.min_reason_code,
        a.max_reason_code,
        a.all_have_evidence_ref,
        a.emission_ids,
        CASE
            WHEN e.rule_id IS NULL
                THEN 'GOLDEN_EXPECTATION_MISSING'
            WHEN e.rule_version IS DISTINCT FROM
                 p.required_rule_version
                THEN 'GOLDEN_RULE_VERSION_MISMATCH'
            WHEN a.rule_id IS NULL
                THEN 'MISSING_REQUIRED_RESULT'
            WHEN a.emission_n <> 1
                THEN 'DUPLICATE_OR_CONFLICTING_EMISSIONS'
            WHEN a.min_rule_version IS DISTINCT FROM
                 p.required_rule_version
                THEN 'CANDIDATE_RULE_VERSION_MISMATCH'
            WHEN a.min_actual_outcome IS DISTINCT FROM
                 e.expected_outcome
                THEN 'OUTCOME_MISMATCH'
            WHEN a.min_reason_code IS DISTINCT FROM
                 e.expected_reason_code
                THEN 'REASON_CODE_MISMATCH'
            WHEN NOT COALESCE(
                a.all_have_evidence_ref, FALSE
            )
                THEN 'MISSING_EVIDENCE_REF'
            ELSE 'MATCH_METADATA_ONLY'
        END AS audit_state
    FROM expected_pairs AS p
    LEFT JOIN dq_reg_expected_outcomes AS e
      ON e.golden_id = p.golden_id
     AND e.source_record_id = p.source_record_id
     AND e.source_version_id = p.source_version_id
     AND e.rule_id = p.rule_id
    LEFT JOIN dq_reg_actual_key_rollup AS a
      ON a.test_run_id = p.test_run_id
     AND a.source_record_id = p.source_record_id
     AND a.source_version_id = p.source_version_id
     AND a.rule_id = p.rule_id
)
SELECT *
FROM comparisons;
```

**Vì sao `MATCH_METADATA_ONLY` mà không gọi `PASS_VERIFIED`?** View đã so outcomes, reason codes và **sự hiện diện metadata** của `evidence_ref`, nhưng chưa thực sự mở/verify artifact bytes và digest. Golden còn `DEMO_ONLY`. Cổng production phải có artifact verification, source manifest trust và approvals mới được coi là regression PASS theo quyền phát hành.

### 12.3. Danh sách ba sai lệch

```sql
SELECT
    source_record_id,
    rule_id,
    expected_outcome,
    min_actual_outcome AS actual_outcome,
    emission_n,
    audit_state,
    emission_ids
FROM dq_reg_expected_actual_audit
WHERE test_run_id = 'T1'
  AND audit_state <> 'MATCH_METADATA_ONLY'
ORDER BY source_record_id, rule_id;
```

**Kỳ vọng:**

| Record | Rule | Expected | Actual | Audit state |
| --- | --- | --- | --- | --- |
| O-001 | CUSTOMER_REQUIRED | PASS | PASS ×2 | DUPLICATE_OR_CONFLICTING_EMISSIONS |
| O-002 | CUSTOMER_REQUIRED | FAIL | PASS | OUTCOME_MISMATCH |
| O-005 | CURRENCY_ALLOWED | PASS | Không có | MISSING_REQUIRED_RESULT |

Vì có 18 expected pairs, 3 pairs không khớp, **15 pairs còn lại `MATCH_METADATA_ONLY`**. Điều này không đồng nghĩa có 15 business records tốt; các dòng đang ở grain **record–rule**.

### 12.4. Tổng hợp theo trạng thái mà không che lỗi

```sql
SELECT
    test_run_id,
    COUNT(*) AS expected_pair_n,
    COUNT(*) FILTER (
        WHERE audit_state = 'MATCH_METADATA_ONLY'
    ) AS metadata_matching_pair_n,
    COUNT(*) FILTER (
        WHERE audit_state = 'MISSING_REQUIRED_RESULT'
    ) AS missing_pair_n,
    COUNT(*) FILTER (
        WHERE audit_state = 'DUPLICATE_OR_CONFLICTING_EMISSIONS'
    ) AS duplicate_pair_n,
    COUNT(*) FILTER (
        WHERE audit_state = 'OUTCOME_MISMATCH'
    ) AS outcome_mismatch_pair_n,
    COUNT(*) FILTER (
        WHERE audit_state NOT IN (
            'MATCH_METADATA_ONLY',
            'MISSING_REQUIRED_RESULT',
            'DUPLICATE_OR_CONFLICTING_EMISSIONS',
            'OUTCOME_MISMATCH'
        )
    ) AS other_problem_pair_n
FROM dq_reg_expected_actual_audit
WHERE test_run_id = 'T1'
GROUP BY test_run_id;
```

**Kỳ vọng T1:** `expected_pair_n=18`, `metadata_matching_pair_n=15`, `missing_pair_n=1`, `duplicate_pair_n=1`, `outcome_mismatch_pair_n=1`, `other_problem_pair_n=0`.

### 12.5. Phát hiện outputs ngoài expected universe

Một candidate có thể phát thêm một rule không thuộc golden hoặc một source record không nằm trong snapshot. Những rows đó **không bao giờ xuất hiện** ở view bắt đầu từ expected matrix; cần **anti-join chiều ngược**:

```sql
SELECT
    a.source_record_id,
    a.source_version_id,
    a.rule_id,
    a.emission_n,
    a.emission_ids
FROM dq_reg_actual_key_rollup AS a
LEFT JOIN dq_reg_expected_actual_audit AS e
  ON e.test_run_id = a.test_run_id
 AND e.source_record_id = a.source_record_id
 AND e.source_version_id = a.source_version_id
 AND e.rule_id = a.rule_id
WHERE a.test_run_id = 'T1'
  AND e.rule_id IS NULL
ORDER BY a.source_record_id, a.rule_id;
```

**Kỳ vọng T1:** 0 rows. Nếu một rule optional tạo thêm diagnostics, điều đó có thể hợp lệ theo product contract; nhưng nó phải có **namespace, rule manifest và allowlist**. Đừng âm thầm xóa mọi unexpected rows rồi tự tuyên no regression.

### 12.6. So false negatives và false positives theo rule

```sql
SELECT
    rule_id,
    COUNT(*) FILTER (
        WHERE expected_outcome = 'FAIL'
          AND min_actual_outcome = 'PASS'
          AND emission_n = 1
    ) AS false_negative_n,
    COUNT(*) FILTER (
        WHERE expected_outcome = 'PASS'
          AND min_actual_outcome = 'FAIL'
          AND emission_n = 1
    ) AS false_positive_n,
    COUNT(*) FILTER (
        WHERE audit_state = 'MISSING_REQUIRED_RESULT'
    ) AS missing_result_n
FROM dq_reg_expected_actual_audit
WHERE test_run_id = 'T1'
GROUP BY rule_id
ORDER BY rule_id;
```

**Kỳ vọng:** `CUSTOMER_REQUIRED` có **1 false negative**; `CURRENCY_ALLOWED` có **1 missing result**; không có false positive trong fixture. **Không gọi một rule missing là false negative theo nghĩa kết quả phân loại**, vì candidate chưa có kết luận để phân loại; nó là **coverage failure** riêng, cũng đủ chặn release.

### 12.7. Không xóa trùng theo `DISTINCT` trước khi kiểm

```sql
-- Anti-pattern trong regression verification:
SELECT DISTINCT
    source_record_id, source_version_id,
    rule_id, actual_outcome
FROM dq_reg_actual_emissions
WHERE test_run_id='T1';
```

Truy vấn có thể chỉ còn 17 rows và **không thấy có hai attempts** cho O-001. Để đánh giá tính nhất quán và idempotency, giữ emission ledger; nếu production có settled logical-result table riêng, kiểm **both raw emissions and settled state**.

## 13. PostgreSQL: chứng minh candidate thực sự đọc đúng nguồn

Một result đúng như golden chưa chứng minh candidate đã đọc **đúng raw bytes**. Một test engine có thể trả kết quả hardcoded hoặc cache cũ; output vẫn khớp nhưng không phát hiện input thay. Vì vậy cần **input receipt/ingest trace** và content-integrity verification riêng với kết quả rule.

### 13.1. Input receipt theo source version và attempt

```sql
CREATE TABLE dq_reg_candidate_input_receipts (
    test_run_id          TEXT NOT NULL
        REFERENCES dq_reg_test_runs(test_run_id),
    receipt_id           TEXT NOT NULL,
    source_record_id     TEXT NOT NULL,
    source_version_id    TEXT NOT NULL,
    parser_build         TEXT NOT NULL,
    parse_state          TEXT NOT NULL
        CHECK (parse_state IN (
            'PARSED','PARSE_ERROR','NOT_AVAILABLE'
        )),
    observed_raw_ref     TEXT NOT NULL,
    observed_at          TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (test_run_id, receipt_id)
);

INSERT INTO dq_reg_candidate_input_receipts (
    test_run_id, receipt_id, source_record_id,
    source_version_id, parser_build,
    parse_state, observed_raw_ref, observed_at
)
SELECT
    'T1',
    'REC-' || s.source_record_id,
    s.source_record_id,
    s.source_version_id,
    'parser-v4',
    'PARSED',
    s.raw_evidence_ref,
    TIMESTAMPTZ '2026-12-10 00:10:01+00'
FROM dq_reg_expected_sources AS s
WHERE s.golden_id='G1';
```

**Giới hạn của fixture:** SQL cố ý copy refs từ expected để minh họa schema/đếm; trong production, receipts phải do **candidate ingestion** ghi độc lập. Cùng `observed_raw_ref` text không bảo đảm bytes chưa bị đổi; cần **object version, expected digest đã xác minh từ trust chain và digest bytes candidate thực sự đọc**, cùng parser canonicalization policy.

### 13.2. Tìm expected source versions không có receipt

```sql
SELECT
    s.source_record_id, s.source_version_id,
    s.raw_evidence_ref
FROM dq_reg_expected_sources AS s
JOIN dq_reg_test_runs AS t
  ON t.golden_id=s.golden_id
LEFT JOIN dq_reg_candidate_input_receipts AS r
  ON r.test_run_id=t.test_run_id
 AND r.source_record_id=s.source_record_id
 AND r.source_version_id=s.source_version_id
WHERE t.test_run_id='T1'
GROUP BY
    s.source_record_id, s.source_version_id,
    s.raw_evidence_ref
HAVING COUNT(r.receipt_id)=0
ORDER BY s.source_record_id;
```

**Kỳ vọng:** 0 rows. `GROUP BY ... HAVING COUNT=0` để phát hiện missing; **duplicates** được kiểm riêng vì hai receipts cho cùng version cũng không được coi là hai source records.

### 13.3. Tìm receipt ngoài golden và duplicate reads

```sql
-- Candidate đã đọc source key ngoài tập được duyệt?
SELECT
    r.source_record_id, r.source_version_id,
    COUNT(*) AS receipts_n
FROM dq_reg_candidate_input_receipts AS r
JOIN dq_reg_test_runs AS t
  ON t.test_run_id=r.test_run_id
LEFT JOIN dq_reg_expected_sources AS s
  ON s.golden_id=t.golden_id
 AND s.source_record_id=r.source_record_id
 AND s.source_version_id=r.source_version_id
WHERE r.test_run_id='T1'
  AND s.source_record_id IS NULL
GROUP BY r.source_record_id, r.source_version_id;

-- Nhiều receipts cho cùng logical source version?
SELECT
    source_record_id, source_version_id,
    COUNT(*) AS receipt_attempts
FROM dq_reg_candidate_input_receipts
WHERE test_run_id='T1'
GROUP BY source_record_id, source_version_id
HAVING COUNT(*) > 1;
```

Trong fixture cả hai trả 0 hàng. Trong production, **nhiều attempts** đọc cùng record có thể hợp lệ do retry nhưng phải có **durable handoff và idempotent output**, chứ không tự chặn mọi duplicate receipt như data defect. Cần phân biệt **duplicate delivery attempts** với **duplicate logical sources**.

### 13.4. So source manifest declared count với bản kê source

```sql
SELECT
    p.golden_id,
    p.expected_source_record_n AS manifest_expected,
    COUNT(s.source_record_id) AS enumerated_expected
FROM dq_reg_golden_packages AS p
LEFT JOIN dq_reg_expected_sources AS s
  ON s.golden_id=p.golden_id
WHERE p.golden_id='G1'
GROUP BY p.golden_id,p.expected_source_record_n
HAVING p.expected_source_record_n
    <> COUNT(s.source_record_id);
```

**Kỳ vọng:** 0 hàng. Tuy nhiên cả `manifest_expected` và `enumerated_expected` có thể **cùng sai** nếu manifest do một pipeline lỗi tạo ra. Sản phẩm thật phải **xác nhận manifest có thẩm quyền từ producer/source registry** và đối chiếu file/partition identities, không chỉ số lượng.

## 14. PostgreSQL: cổng hồi quy và cách đọc kết quả

### 14.1. Tổng hợp những điều kiện kỹ thuật đã kiểm

```sql
WITH pair_audit AS (
    SELECT *
    FROM dq_reg_expected_actual_audit
    WHERE test_run_id='T1'
),
pair_counts AS (
    SELECT
        COUNT(*) AS expected_pair_n,
        COUNT(*) FILTER (
            WHERE audit_state='MATCH_METADATA_ONLY'
        ) AS metadata_match_n,
        COUNT(*) FILTER (
            WHERE audit_state<>'MATCH_METADATA_ONLY'
        ) AS pair_problem_n
    FROM pair_audit
),
extra_actual AS (
    SELECT COUNT(*) AS extra_actual_key_n
    FROM dq_reg_actual_key_rollup AS a
    LEFT JOIN pair_audit AS p
      ON p.test_run_id=a.test_run_id
     AND p.source_record_id=a.source_record_id
     AND p.source_version_id=a.source_version_id
     AND p.rule_id=a.rule_id
    WHERE a.test_run_id='T1'
      AND p.rule_id IS NULL
),
source_counts AS (
    SELECT
        COUNT(*) AS expected_source_n
    FROM dq_reg_expected_sources
    WHERE golden_id='G1'
)
SELECT
    t.test_run_id,
    t.execution_state,
    g.approved_state,
    g.integrity_state,
    p.expected_pair_n,
    p.metadata_match_n,
    p.pair_problem_n,
    x.extra_actual_key_n,
    s.expected_source_n,
    CASE
        WHEN p.pair_problem_n > 0
          OR x.extra_actual_key_n > 0
            THEN 'REGRESSION_FAIL'
        WHEN p.expected_pair_n=0
          OR t.execution_state<>'FINISHED'
          OR g.approved_state<>'APPROVED'
          OR g.integrity_state<>'VERIFIED'
            THEN 'INDETERMINATE_NOT_RELEASE_GRADE'
        ELSE 'METADATA_CHECKS_PASSED_REQUIRE_MORE_GATES'
    END AS technical_decision
FROM dq_reg_test_runs AS t
JOIN dq_reg_golden_packages AS g
  ON g.golden_id=t.golden_id
CROSS JOIN pair_counts AS p
CROSS JOIN extra_actual AS x
CROSS JOIN source_counts AS s
WHERE t.test_run_id='T1';
```

**Kỳ vọng T1: `REGRESSION_FAIL`** vì `pair_problem_n=3`. Nếu sửa hết ba lỗi, query chỉ có thể nói **`INDETERMINATE_NOT_RELEASE_GRADE`** vì golden `DEMO_ONLY` chưa có authenticated integrity/approval. **Ngay cả metadata pass**, vẫn cần source receipt/digest, expected rules coverage, dataset-level gates và approval ngoài query này.

### 14.2. Không nhầm regression pass với data quality pass

Nếu candidate cho kết quả:

```text
O-002 CUSTOMER_REQUIRED = FAIL
O-003 AMOUNT_NONNEGATIVE = FAIL
O-004 CURRENCY_ALLOWED = FAIL
all other pairs = PASS
```

thì **regression có thể PASS hoàn toàn** vì outcome khớp golden, **dù chính dữ liệu nguồn vẫn có ba lỗi**. Đây là hai câu hỏi khác nhau:

- **Regression correctness:** Engine mới có phát hiện đúng như oracle không?
- **Business data quality:** Dữ liệu trong golden có đủ điều kiện phát hành không?

Một test suite **nên có dữ liệu cố ý không đạt chất lượng** nhưng kết quả regression **PASS** khi engine bắt lỗi đúng. Ngược lại, candidate báo tất cả PASS có thể tạo một bảng “quality score=100%” nhưng regression **FAIL nghiêm trọng**.

### 14.3. Tách kết luận theo nhiều tầng

```text
execution_state       = FINISHED
source_integrity      = DEMO_NOT_CRYPTO_VERIFIED
oracle_approval       = DEMO_ONLY
required_pair_diff    = 3
regression_decision   = REGRESSION_FAIL
quality_of_G1_source  = KNOWN_INVALID_RECORDS_EXIST
deployment_decision   = BLOCKED_PENDING_REVIEW
```

Không giảm sự phức tạp này thành một boolean `success=true`. Một release candidate thường cần **nhiều golden packages** (historical bugs, business critical, schema versions, lateness, large nests), và chính sách tổng hợp phải nêu **suite nào bắt buộc, suite nào optional, điều kiện waiver và lý do/phạm vi phê duyệt**.

### 14.4. Không tự chấp nhận snapshot mới khi test fail

Anti-pattern:

```text
if regression_failed:
    overwrite_golden_with_candidate_output()
    retry_test()
    publish_if_green()
```

Quy trình đúng:

1. Chẩn đoán **diff cụ thể** và nguồn/rule version.
2. Phân loại **bug candidate**, **oracle sai**, **contract thay đổi có chủ đích**, **reference mismatch** hoặc **nondeterministic environment**.
3. Nếu candidate bug: sửa code, giữ golden hiện tại.
4. Nếu golden sai hoặc contract đổi: tạo **golden version mới**, thẩm định **expected changes** với data steward/policy owner.
5. Chạy cả regression/migration suites, ghi liên kết `supersedes` và approval trước khi cho phép release.

## 15. Bằng chứng ở sáu chiều dữ liệu và rule khác grain

Regression không giới hạn ở ba field rules của fixture. Với một data product đầy đủ, cần thiết kế snapshots cho từng chiều và tránh chọn sai grain:

| Chiều | Oracle tốt cần biết | Regression điển hình |
| --- | --- | --- |
| **Completeness** | Expected source partitions, required fields, expected children | Một partition biến mất nhưng validator vẫn báo đủ |
| **Validity** | Allowed type/domain/format version, null semantics | Parser tự thay wrong-type bằng empty |
| **Accuracy** | Source/reference đã chốt, đơn vị, mapping | Amount nhân 100 do tiền tệ sai, lookup dùng latest |
| **Consistency** | Bất biến cross-field/cross-table, grain rõ | Header total sai sau fan-out join |
| **Uniqueness** | Entity/business key vs source position, scope/window | Dedup theo SKU xóa hai items hợp lệ |
| **Timeliness** | Event/received time, cutoff, SLA/calendar, late policy | Dùng current clock khiến freshness rule đổi |

### 15.1. Record-level và dataset-level expectation là hai loại

Một `CUSTOMER_REQUIRED` trên từng record có thể lưu kết quả theo `(source_record,rule)`. Nhưng `DUPLICATE_ACTIVE_ORDER_ID` có thể là rule trên **toàn snapshot**:

```text
scope_key = dataset:orders-paid:asof-2026-12-09
expected_duplicate_group_count = 2
expected_affected_distinct_records = 5
```

Đừng biến duplicate-group count thành 5 bản ghi lỗi rồi so nhầm mẫu số. Dataset-level expected result cần bảng riêng `(golden_id,rule_id,scope_key,metric_name,metric_unit,expected_value)`, cộng evidence group keys/record refs.

### 15.2. Cửa sổ thời gian có trạng thái chờ

Một rule về uniqueness trên cửa sổ event-time phải biết:

```text
window_start/window_end
watermark/allowed_lateness policy
source partitions finalized as of cutoff
state-store version
late event correction/retraction semantics
```

Nếu candidate đóng cửa sổ sớm do watermark đổi, nó có thể bỏ trùng và báo PASS sai. Golden cần snapshot của **nguồn và state/watermark**, không chỉ CSV các rows đã được consumer nhìn thấy.

### 15.3. Sampling regression phải giữ phương pháp lấy mẫu

Với một sampled accuracy rule, golden phải có:

```text
population/frame version
selection method + deterministic seed
sampled source record identities
strata/weights if any
sample n and observed failures
uncertainty/decision policy
```

Không so `0 errors / sample of 100` với `0 errors / full 1M records` như cùng một phép đo. Cũng không coi sample 100 có 0 lỗi là chứng cứ 1M records hoàn toàn sạch.

## 16. Java 17+: bộ đối soát regression theo logical key, không che retry

Ví dụ Java 17 thuần JDK sau mô phỏng cùng fixture `G1/T1`. Nó **không kết nối PostgreSQL** và **không giả vờ chứng thực golden package**; mục đích là hiện thực phần logic so kết quả ở tầng ứng dụng:

- `Expected` giữ **approved golden outcome** theo record/rule/version.
- `Emission` giữ **mọi lần phát** của candidate; không đưa thẳng vào `Map<RuleKey,Emission>` khiến duplicate bị ghi đè.
- `compare` kiểm source–rule key kỳ vọng, multiplicity, rule version, outcome, reason code, evidence reference.
- Nếu actual key không thuộc golden, báo **UNEXPECTED** riêng.
- Nếu có **bất kỳ** missing, duplicate, mismatch hoặc unexpected, kết luận **REGRESSION_FAIL**.
- Giữ **bản ghi lỗi đã biết** trong expected, không tự tạo `PASS` cho tất cả.

### 16.1. Java 17 hoàn chỉnh

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class GoldenSnapshotRegressionDemo {
    enum Outcome {
        PASS, FAIL, NOT_APPLICABLE,
        EVALUATION_ERROR, REFERENCE_NOT_READY,
        REVIEW_REQUIRED
    }

    enum DifferenceType {
        MATCH_METADATA_ONLY,
        MISSING_REQUIRED_RESULT,
        DUPLICATE_EMISSIONS,
        RULE_VERSION_MISMATCH,
        OUTCOME_MISMATCH,
        REASON_CODE_MISMATCH,
        MISSING_EVIDENCE_REF,
        UNEXPECTED_RESULT
    }

    record RuleKey(
        String sourceRecordId,
        String sourceVersionId,
        String ruleId
    ) {}

    record Expected(
        RuleKey key,
        String ruleVersion,
        Outcome expectedOutcome,
        String expectedReasonCode
    ) {}

    record Emission(
        String emissionId,
        RuleKey key,
        String ruleVersion,
        Outcome actualOutcome,
        String actualReasonCode,
        String attemptId,
        String evidenceRef
    ) {}

    record Difference(
        RuleKey key,
        DifferenceType type,
        String detail,
        int emissionCount
    ) {}

    record Report(
        int expectedPairCount,
        int emissionRowCount,
        int distinctActualPairCount,
        List<Difference> differences
    ) {
        Report {
            differences = List.copyOf(differences);
        }

        long nonMatchingPairCount() {
            return differences.stream()
                .filter(d ->
                    d.type() != DifferenceType.MATCH_METADATA_ONLY
                )
                .count();
        }

        boolean metadataMatchPass() {
            return !differences.isEmpty()
                && nonMatchingPairCount() == 0
                && expectedPairCount > 0;
        }
    }

    static String ruleVersion(String ruleId) {
        return switch (ruleId) {
            case "CUSTOMER_REQUIRED" -> "3.0.0";
            case "AMOUNT_NONNEGATIVE" -> "2.1.0";
            case "CURRENCY_ALLOWED" -> "2.0.0";
            default -> throw new IllegalArgumentException(
                "Unknown rule: " + ruleId
            );
        };
    }

    static Expected ex(
        String sourceId,
        String ruleId,
        Outcome outcome,
        String reason
    ) {
        return new Expected(
            new RuleKey(sourceId, "V1", ruleId),
            ruleVersion(ruleId), outcome, reason
        );
    }

    static List<Expected> reviewedGoldenFixture() {
        // Thủ công mô tả oracle. Trong production:
        // đọc từ golden package có approval và digest.
        return List.of(
            ex("O-001","CUSTOMER_REQUIRED",
                Outcome.PASS,null),
            ex("O-001","AMOUNT_NONNEGATIVE",
                Outcome.PASS,null),
            ex("O-001","CURRENCY_ALLOWED",
                Outcome.PASS,null),

            ex("O-002","CUSTOMER_REQUIRED",
                Outcome.FAIL,"MISSING_CUSTOMER"),
            ex("O-002","AMOUNT_NONNEGATIVE",
                Outcome.PASS,null),
            ex("O-002","CURRENCY_ALLOWED",
                Outcome.PASS,null),

            ex("O-003","CUSTOMER_REQUIRED",
                Outcome.PASS,null),
            ex("O-003","AMOUNT_NONNEGATIVE",
                Outcome.FAIL,"NEGATIVE_AMOUNT"),
            ex("O-003","CURRENCY_ALLOWED",
                Outcome.PASS,null),

            ex("O-004","CUSTOMER_REQUIRED",
                Outcome.PASS,null),
            ex("O-004","AMOUNT_NONNEGATIVE",
                Outcome.PASS,null),
            ex("O-004","CURRENCY_ALLOWED",
                Outcome.FAIL,"CURRENCY_NOT_ALLOWED"),

            ex("O-005","CUSTOMER_REQUIRED",
                Outcome.PASS,null),
            ex("O-005","AMOUNT_NONNEGATIVE",
                Outcome.PASS,null),
            ex("O-005","CURRENCY_ALLOWED",
                Outcome.PASS,null),

            ex("O-006","CUSTOMER_REQUIRED",
                Outcome.PASS,null),
            ex("O-006","AMOUNT_NONNEGATIVE",
                Outcome.PASS,null),
            ex("O-006","CURRENCY_ALLOWED",
                Outcome.PASS,null)
        );
    }

    static void assertGoldenMatrix(
        List<Expected> expected
    ) {
        Set<String> sources = Set.of(
            "O-001","O-002","O-003",
            "O-004","O-005","O-006"
        );
        Set<String> rules = Set.of(
            "CUSTOMER_REQUIRED",
            "AMOUNT_NONNEGATIVE",
            "CURRENCY_ALLOWED"
        );
        Set<RuleKey> keys = new HashSet<>();
        for (Expected e : expected) {
            if (e == null || e.key() == null
                    || !sources.contains(
                        e.key().sourceRecordId()
                    )
                    || !rules.contains(e.key().ruleId())
                    || !"V1".equals(
                        e.key().sourceVersionId()
                    )
                    || !ruleVersion(e.key().ruleId())
                        .equals(e.ruleVersion())
                    || e.expectedOutcome() == null
                    || !keys.add(e.key())) {
                throw new IllegalStateException(
                    "Invalid/duplicate golden expectation"
                );
            }
        }
        if (keys.size() != sources.size() * rules.size()) {
            throw new IllegalStateException(
                "Golden required-rule coverage incomplete"
            );
        }
    }

    static List<Emission> faultyCandidateFixture(
        List<Expected> expected
    ) {
        // CHỈ fixture: tạo lỗi có chủ đích từ oracle
        // để thử khả năng phát hiện của comparator.
        // Production candidate phải chạy độc lập trên raw.
        List<Emission> result = new ArrayList<>();
        for (Expected e : expected) {
            RuleKey k = e.key();
            if (k.sourceRecordId().equals("O-005")
                    && k.ruleId().equals("CURRENCY_ALLOWED")) {
                continue; // Missing rule result.
            }
            boolean falseNegative =
                k.sourceRecordId().equals("O-002")
                && k.ruleId().equals("CUSTOMER_REQUIRED");
            result.add(new Emission(
                "E-" + k.sourceRecordId() + "-" + k.ruleId(),
                k,
                e.ruleVersion(),
                falseNegative ? Outcome.PASS
                              : e.expectedOutcome(),
                falseNegative ? null : e.expectedReasonCode(),
                "A1",
                "restricted:actual/T1/"
                    + k.sourceRecordId() + "/" + k.ruleId()
            ));
        }
        // Retry duplicate bù đúng một missing row.
        result.add(new Emission(
            "E-RETRY-O-001-CUSTOMER_REQUIRED",
            new RuleKey(
                "O-001","V1","CUSTOMER_REQUIRED"
            ),
            "3.0.0", Outcome.PASS, null,
            "A2",
            "restricted:actual/T1/O-001/CUSTOMER_REQUIRED/retry"
        ));
        return List.copyOf(result);
    }

    static boolean nonBlank(String text) {
        return text != null && !text.isBlank();
    }

    static Difference difference(
        RuleKey key,
        DifferenceType type,
        int count,
        String detail
    ) {
        return new Difference(key, type, detail, count);
    }

    static Report compare(
        List<Expected> expected,
        List<Emission> emitted
    ) {
        Objects.requireNonNull(expected);
        Objects.requireNonNull(emitted);

        Map<RuleKey, Expected> oracle = new HashMap<>();
        for (Expected e : expected) {
            if (e == null || e.key() == null
                    || oracle.putIfAbsent(e.key(), e) != null) {
                throw new IllegalStateException(
                    "Duplicate or invalid expected key"
                );
            }
        }

        Map<RuleKey, List<Emission>> byKey =
            new HashMap<>();
        Set<String> emissionIds = new HashSet<>();
        for (Emission e : emitted) {
            if (e == null || e.key() == null
                    || !nonBlank(e.emissionId())
                    || !emissionIds.add(e.emissionId())) {
                throw new IllegalStateException(
                    "Invalid/duplicate emission ID"
                );
            }
            byKey.computeIfAbsent(
                e.key(), ignored -> new ArrayList<>()
            ).add(e);
        }

        List<Expected> ordered = expected.stream()
            .sorted(
                Comparator.comparing(
                    (Expected e) ->
                        e.key().sourceRecordId()
                ).thenComparing(
                    e -> e.key().sourceVersionId()
                ).thenComparing(
                    e -> e.key().ruleId()
                )
            )
            .toList();

        List<Difference> output = new ArrayList<>();
        for (Expected e : ordered) {
            List<Emission> sameKey = byKey.get(e.key());
            if (sameKey == null || sameKey.isEmpty()) {
                output.add(difference(
                    e.key(),
                    DifferenceType.MISSING_REQUIRED_RESULT,
                    0, "No candidate result"
                ));
                continue;
            }
            if (sameKey.size() != 1) {
                output.add(difference(
                    e.key(),
                    DifferenceType.DUPLICATE_EMISSIONS,
                    sameKey.size(),
                    "Multiple emissions for logical key"
                ));
                continue;
            }
            Emission a = sameKey.get(0);
            if (!Objects.equals(
                    a.ruleVersion(), e.ruleVersion()
                )) {
                output.add(difference(
                    e.key(),
                    DifferenceType.RULE_VERSION_MISMATCH,
                    1, "Different rule versions"
                ));
            } else if (a.actualOutcome()
                    != e.expectedOutcome()) {
                output.add(difference(
                    e.key(),
                    DifferenceType.OUTCOME_MISMATCH,
                    1, "Expected " + e.expectedOutcome()
                        + ", got " + a.actualOutcome()
                ));
            } else if (!Objects.equals(
                    a.actualReasonCode(),
                    e.expectedReasonCode()
                )) {
                output.add(difference(
                    e.key(),
                    DifferenceType.REASON_CODE_MISMATCH,
                    1, "Reason code changed"
                ));
            } else if (!nonBlank(a.evidenceRef())) {
                output.add(difference(
                    e.key(),
                    DifferenceType.MISSING_EVIDENCE_REF,
                    1, "No evidence reference"
                ));
            } else {
                output.add(difference(
                    e.key(),
                    DifferenceType.MATCH_METADATA_ONLY,
                    1, "Outcome metadata matched"
                ));
            }
        }

        for (Map.Entry<RuleKey, List<Emission>> entry
                : byKey.entrySet()) {
            if (!oracle.containsKey(entry.getKey())) {
                output.add(difference(
                    entry.getKey(),
                    DifferenceType.UNEXPECTED_RESULT,
                    entry.getValue().size(),
                    "Not in golden expected matrix"
                ));
            }
        }
        output.sort(
            Comparator.comparing(
                (Difference d) -> d.key().sourceRecordId()
            ).thenComparing(d -> d.key().ruleId())
        );
        return new Report(
            expected.size(),
            emitted.size(),
            byKey.size(),
            output
        );
    }

    // Chỉ là primitive integrity check với digest expected
    // từ nguồn có thẩm quyền; không dùng self-hash
    // thành chứng cứ producer authenticity.
    static boolean matchesApprovedDigest(
        byte[] actualBytes,
        String digestHexFromTrustedManifest
    ) {
        if (actualBytes == null
                || digestHexFromTrustedManifest == null
                || !digestHexFromTrustedManifest.matches(
                    "[0-9a-fA-F]{64}"
                )) {
            return false;
        }
        try {
            byte[] digest =
                MessageDigest.getInstance("SHA-256")
                    .digest(actualBytes);
            return HexFormat.of()
                .formatHex(digest)
                .equalsIgnoreCase(
                    digestHexFromTrustedManifest
                );
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException(
                "SHA-256 not available", exception
            );
        }
    }

    public static void main(String[] args) {
        List<Expected> golden =
            reviewedGoldenFixture();
        assertGoldenMatrix(golden);

        List<Emission> candidate =
            faultyCandidateFixture(golden);
        Report report = compare(golden, candidate);
        System.out.println(
            "expected_pairs=" + report.expectedPairCount()
        ); // 18
        System.out.println(
            "emission_rows=" + report.emissionRowCount()
        ); // 18
        System.out.println(
            "distinct_actual_pairs="
                + report.distinctActualPairCount()
        ); // 17
        System.out.println(
            "non_matching_pairs="
                + report.nonMatchingPairCount()
        ); // 3
        System.out.println(
            "technical_decision="
                + (report.metadataMatchPass()
                   ? "MATCH_METADATA_ONLY"
                   : "REGRESSION_FAIL")
        ); // REGRESSION_FAIL

        report.differences().stream()
            .filter(d ->
                d.type() != DifferenceType.MATCH_METADATA_ONLY
            )
            .forEach(System.out::println);
        // O-001/CUSTOMER_REQUIRED duplicate
        // O-002/CUSTOMER_REQUIRED false negative
        // O-005/CURRENCY_ALLOWED missing
    }
}
```

### 16.2. Đọc kết quả Java

```text
expected_pairs=18
emission_rows=18
distinct_actual_pairs=17
non_matching_pairs=3
technical_decision=REGRESSION_FAIL
```

Ba dòng `Difference` cuối có thông tin đầy đủ khóa record–rule, loại diff và số emissions. **Thứ tự output** được cố định bởi comparator source/rule để logs/diff ổn định; không dựa vào iteration order của `HashMap`.

### 16.3. Các bất biến Java bảo vệ

1. **Không ghi đè emission trùng:** `Map<RuleKey,List<Emission>>` giữ tất cả attempts.
2. **Không tạo expected từ actual:** Oracle được truyền riêng; test khởi tạo expected matrix 6×3 có explicit review fixture.
3. **Không dùng source row count làm rule coverage:** 18 expected pairs được kiểm theo từng key.
4. **Không coi missing result là PASS:** `sameKey==null` tạo `MISSING_REQUIRED_RESULT`.
5. **Không bỏ rule version mismatch:** So expected và actual rule versions.
6. **Không chọn FAIL/PASS tùy tiện khi duplicate:** Có ≥2 emissions ⇒ `DUPLICATE_EMISSIONS` cho key đó.
7. **Không quên reason code:** Cùng FAIL nhưng lý do khác có thể là regression quan trọng.
8. **Không coi evidence ref rỗng là đủ:** Ref metadata bị thiếu là failure.
9. **Không chấp nhận unexpected:** Actual key không thuộc golden cũng được báo.
10. **Không đồng nhất digest với approval:** Helper SHA-256 chỉ có ý nghĩa khi expected digest đến từ nguồn tin cậy, cùng representation.

### 16.4. Ranh giới của demo

- **Không có database, artifact store hoặc chữ ký số thực.** Code chỉ kiểm metadata trong memory; `MATCH_METADATA_ONLY` **không là attestation production**.
- **Oracle fixture được khai báo thủ công:** Trong production phải có review/cấp quyền và bất biến snapshot; code không chứng minh process tạo G1 đúng.
- **Không so raw-source bytes thực:** `matchesApprovedDigest` được trình bày như helper nhưng không gọi với một digest giả. Để triển khai thật cần manifest verified, byte representation, checksum provenance và immutable version.
- **Không kiểm data/reference/schema compatibility end-to-end:** Java mới so outcome và version đã đưa vào expected; service thật cần checks theo đúng source/reference context.
- **Không có dataset/window rules:** Ví dụ chỉ có ba rules ở record grain; quy tắc uniqueness, consistency, timeliness có thể phải so group/window metrics khác.
- **Một retry identical có thể được chấp nhận ở settled result:** Code chọn báo duplicate emissions để phát hiện/review. Nếu system contract cho phép at-least-once, bổ sung **attempt ledger + idempotent settled keys** và tách **duplicate attempts được phép** khỏi **duplicate final side effects**.
- **Không là kết luận về toàn bộ production:** Chỉ phát hiện những thay đổi bộ fixture phủ; cần thêm suite về source integrity, privacy và negative cases.

## 17. Cổng CI/CD cho kiểm thử hồi quy chất lượng

Một pipeline release nên xem golden regression như **một cổng có bằng chứng**, không phải thêm một command “run tests” rồi bỏ qua exit code:

```mermaid
flowchart TD
    A["Candidate commit/build"] --> B["Resolve approved golden package versions"]
    B --> C{"Trust, retention, permission verified?"}
    C -->|"Không"| Z["INDETERMINATE / BLOCK"]
    C -->|"Có"| D["Freeze parser/rules/references/clock"]
    D --> E["Replay input into isolated test environment"]
    E --> F["Capture source receipts + candidate outcomes"]
    F --> G["Verify coverage and artifact durability"]
    G --> H["Bidirectional expected-actual reconciliation"]
    H --> I{"Any missing, duplicate, false result or context drift?"}
    I -->|"Có"| J["REGRESSION_FAIL + diff artifact"]
    I -->|"Không"| K["Run other DQ, security and performance gates"]
    K --> L{"All required suites meet policy?"}
    L -->|"Không"| Z
    L -->|"Có"| M["ELIGIBLE_FOR_REVIEW"]
    M --> N["Authorized deployment approval"]
```

### 17.1. Một pipeline mẫu theo pha

| Pha | Đầu vào | Kết quả và fail condition |
| --- | --- | --- |
| Resolve | Candidate build + golden-set manifest | Thiếu package/version/approval ⇒ BLOCK |
| Preflight integrity | Approved digest, object version, schema/reference refs | Mismatch/expired/no access ⇒ INDETERMINATE/BLOCK |
| Replay | Immutable raw + frozen clock + config | Source receipt lệch manifest ⇒ FAIL |
| Evaluate | Candidate SQL/Java DQ | Execution errors/unknown rule ⇒ không PASS |
| Persist | Outcomes/findings/artifacts | Mất artifact hoặc partial results ⇒ FAIL |
| Reconcile | Expected vs actual theo grain | Missing/duplicate/outcome/metric diff ⇒ FAIL |
| Security | Masking/ACL/retention checks | Raw PII rò rỉ ⇒ BLOCK |
| Performance | Latency, memory, batch limits | Vượt SLO nghiêm trọng ⇒ FAIL hoặc review theo policy |
| Approval | Suite report + golden/candidate versions | Không có authority ⇒ chưa deploy |

**Một stage lỗi không được tự biến thành “skipped optional”** khi rule thuộc required suite. Nếu test environment tạm thời không truy được raw hoặc reference, trạng thái đúng là **NOT_EVALUATED/INDETERMINATE**, không phải xanh do “không có FAIL”.

### 17.2. Định nghĩa cổng theo severity, không chỉ tổng điểm

Ví dụ:

```text
RELEASE_POLICY:
  critical_false_negatives_allowed = 0
  required_rule_missing_results_allowed = 0
  conflicting_final_results_allowed = 0
  source_manifest_missing_records_allowed = 0
  mandatory_golden_suite_failures_allowed = 0
  optional_performance_warnings_reviewable = true
```

Một lỗi false negative ở rule chặn thanh toán có thể nghiêm trọng hơn hàng trăm cảnh báo profiling. **Không tính điểm trung bình giữa những cổng cứng** rồi cho deploy vì “98% tests PASS”.

### 17.3. Sharding và parallel execution không được phá grain

Nếu 100.000 records chia thành 10 shards:

- Mỗi record/version phải thuộc đúng shard, hoặc nếu xuất hiện nhiều nơi phải có **explicit idempotent key**.
- Rule group/global/window level phải được đánh trên **toàn scope**, không phải coi từng shard là population độc lập.
- Tổng expected pair set sau merge phải bằng approved matrix; mất một shard không được bị che bằng shard khác nhân đôi.
- Khi collect artifacts, giữ `shard_id,run_id,build,digest,source_scope`; partial shard thất bại ⇒ cổng **INDETERMINATE/FAIL** theo policy.

### 17.4. Cách chạy nhiều bộ golden

Một release có thể cần:

```text
G-core-v4:       Required fields, types, nulls
G-finance-v3:    Currency amounts and reconciliation
G-nested-v2:     Arrays, flattening cardinality
G-identity-v5:   Duplicates and entity matching
G-stream-v2:     Late events, windows, retries
G-security-v1:   PII masking, evidence permissions
```

Danh mục phải **versioned và signed/approved**. Nếu một suite bị loại khỏi CI, đó là **thay đổi policy** cần review, không được diễn giải đơn giản rằng “số test còn lại đều xanh”.

## 18. Quản trị thay đổi expected outcomes và golden baseline

### 18.1. Ba tình huống có cùng diff nhưng quyết định khác

Giả sử O-002 expected `CUSTOMER_REQUIRED FAIL` nhưng candidate báo PASS:

1. **Candidate bug:** Parser coi SQL NULL là chuỗi `"null"`. Giữ golden G1; sửa candidate.
2. **Business rule được sửa có chủ đích:** Với country X, customer ID optional. Tạo rule V4, reviewed applicability và golden version mới; chạy migration suite.
3. **Golden oracle sai:** Raw thực có customer ID từ source version khác, expected từng được gán nhầm. Điều tra source snapshot/version, tạo corrected golden package mới với approval.

**Không cho một diff cùng lúc vừa là lý do sửa code, vừa là lý do tự sửa golden**. Cần phân loại dựa trên evidence độc lập.

### 18.2. Hồ sơ đề xuất cập nhật golden

```json
{
  "proposal_id": "G1-CHANGE-003",
  "old_golden_ref": "G1-v1",
  "proposed_golden_ref": "G1-v2",
  "reason_code": "APPROVED_RULE_SEMANTICS_CHANGE",
  "source_snapshot_changed": false,
  "rule_changes": [
    {
      "rule_id": "CUSTOMER_REQUIRED",
      "old_version": "3.0.0",
      "new_version": "4.0.0",
      "approved_scope": "COUNTRY_X_ONLY"
    }
  ],
  "review_required": true,
  "expected_diff_manifest_ref": "restricted:golden-diff/G1-v2",
  "approval_state": "PENDING"
}
```

Một proposal **PENDING** không có quyền thay đổi production baseline. Trong production cần identity/approval trail, sensitive-data review, golden package signature và giữ lịch sử theo retention.

### 18.3. Shadow evaluation cho thay đổi semantics

Chạy rule V3 và V4 trên **cùng source snapshot**:

```text
V3 outcomes -> compatibility reference
V4 outcomes -> candidate migration
per-record diff -> expected-change allowlist
unreviewed diff -> REVIEW_REQUIRED
```

Nếu V4 chuyển nhiều FAIL→PASS, không mặc định đó là cải thiện chất lượng; có thể rule yếu đi ngoài phạm vi phê duyệt. Phải lưu **approved source segments** và tính số diff theo group/tenant/field path để phát hiện collateral changes.

### 18.4. Khi golden data phải bị xóa theo privacy policy

Không được giữ raw PII vô thời hạn chỉ để tests tái lập. Một hướng phù hợp:

- Dùng **synthetic/redacted fixture** được kiểm độc lập khi vẫn giữ được semantics cần test.
- Lưu hashes/aggregate evidence có quyền và version trong thời hạn hợp lệ.
- Đánh `REPLAY_LIMITED` khi raw/reference không còn.
- Nếu xóa dữ liệu làm suite mất khả năng chạy, **đừng tiếp tục báo PASS** trên suite cũ; phải thay golden bằng fixture được duyệt khác và cập nhật phạm vi assurance.

## 19. Tính xác định, canonicalization và bẫy số liệu

### 19.1. So sánh bytes và so sánh semantic khác nhau

Hai JSON:

```json
{"order_id":"O-001","amount_minor":1000}
```

```json
{"amount_minor":1000,"order_id":"O-001"}
```

Có thể khác **raw bytes**, nhưng tương đương **JSON object semantic** theo contract cho phép thay đổi thứ tự keys. Golden phải ghi rõ mục tiêu:

- **Byte regression:** kiểm raw parse/serialization fidelity, audit file exact digest.
- **Semantic regression:** so các field được định nghĩa sau canonicalization.

Không dùng cùng một SHA-256 cho cả hai loại mà không ghi representation.

### 19.2. Dấu thời gian và thời gian nghiệp vụ

```text
2026-12-09T23:00:00Z
2026-12-10T06:00:00+07:00
```

Hai giá trị biểu diễn **cùng instant**, nhưng có thể thuộc **ngày báo cáo khác nhau** nếu business calendar được tính theo múi giờ/địa phương. Cần quyết định rule so **instant** hay **local business date** theo timezone của hợp đồng; không dùng server timezone ngẫu nhiên.

### 19.3. Numeric scale và rounding

So:

```text
BigDecimal("1.00") vs BigDecimal("1.0")
  compareTo -> 0 (numeric equivalence)
  equals    -> false (scale matters)
```

Nếu field là money minor units, tốt nhất lưu **exact integer**. Nếu field là decimal exchange rate, có thể phải giữ scale/rounding policy. Khi so giá trị sau phép chia, không dùng tolerance “cho qua” một thay đổi sai currency conversion.

### 19.4. Không bỏ các field vì output “nhiễu”

Các field như `evaluated_at`, `run_id` có thể thay đổi hợp lệ mỗi lần chạy. Có thể exclude khỏi **semantic outcome comparison** theo allowlist, nhưng vẫn phải ghi trong **audit metadata**. Nếu bỏ mọi timestamp, rule freshness có thể sai mà diff biến mất.

### 19.5. Thứ tự kết quả không ổn định

Một distributed pipeline có thể trả kết quả theo thứ tự khác:

```text
golden order: O-001, O-002, O-003
actual order: O-003, O-001, O-002
```

Nếu grain là **set of records**, so theo key chứ không theo dòng số 1/2/3. Nếu grain là **ordered event stream**, cần giữ `partition,offset,sequence` và test ordering. **Không sort array elements khi order có ý nghĩa** chỉ để làm test xanh.

## 20. Lỗi thường gặp khi dùng golden snapshot

| Sai lầm | Vì sao tạo PASS giả/flaky test | Biện pháp |
| --- | --- | --- |
| Lưu output mới làm golden ngay khi test fail | Baseline bị cập nhật theo bug | Change proposal + independent approval |
| Golden chỉ chứa PASS cases | Validator luôn PASS có thể vượt test | Negative/boundary cases với expected FAIL |
| So `COUNT(*)` của expected/actual | Một missing + một duplicate có thể bù | Exact key set + multiplicity |
| `SELECT DISTINCT` trước audit | Mất dấu replay/duplicate | Raw emission ledger, settled result riêng |
| Lấy actual làm danh mục expected rules | Rule bị tắt biến mất khỏi mẫu số | Approved required-rule manifest |
| Bỏ raw source khi đã có golden results | Không xác minh được candidate đọc đúng input | Source snapshot/receipt/digest |
| So với `latest` reference | Kết quả đổi vì reference, không do code | Pin ref snapshot/as-of |
| Dùng `NOW()`/`CURRENT_DATE` | Replay khác ngày đổi rule | Frozen clock |
| Không ghi timezone/collation | Test đổi theo môi trường | Versioned runtime/locale |
| Coi JSON key-order khác là data bug | False positive với semantic compare | Canonicalization theo contract |
| Bỏ thứ tự array thật | Che bug trong ordered data | Giữ ordinal trong key |
| Gộp SQL NULL, missing và JSON null | Che source completeness regression | Presence/type-aware comparison |
| Dùng tolerance quá rộng | Che numeric regression | Versioned per-metric thresholds |
| Dùng tolerance 0 cho float reductions | Flaky tests do thứ tự/tính toán | Kỹ thuật numerical reproducibility/tolerance có căn cứ |
| Dùng `Double` cho tiền | Precision/rounding sai | Integer minor units/BigDecimal |
| Chỉ so outcome mà không so reason | Fail khác nguyên nhân có thể bị che | Rule reason/version/path evidence |
| Không so rule version | Logic V2 được coi tương đương V3 | Immutable version refs |
| Retry ghi đè cùng key | Mất dấu duplicate hoặc output conflict | Compare-on-conflict + attempt ledger |
| Reference timeout ⇒ PASS | Dependency failure biến thành dữ liệu tốt | REFERENCE_NOT_READY/EVALUATION_ERROR |
| Golden pass nghĩa production sạch | Scope fixture bị phóng đại | Separate production metrics/sampling/drift |
| Golden chứa PII không có retention | Privacy/security violation | Synthetic/redacted controlled data |
| Digest được tự tính rồi tự tin là “trusted” | Không xác minh chain of custody | Expected digest từ authorized manifest |
| Cả expected và actual do một code path | Oracle vòng tròn | Independent review/implementation |
| Không kiểm expected manifest completeness | Baseline thiếu rules vẫn báo PASS | Check expected source×rule matrix |
| Rule dataset-level ép thành per-record | Wrong grain/denominator | Scope-specific expected result schema |
| Job finished ⇒ regression passed | Exit code không nói outcome khớp | Separate execution vs decision |
| Một flaky failure được auto-waive mãi | Trở thành lỗ hổng quality gate | Quarantine policy có thời hạn/owner |
| Không chặn extra output keys | Candidate tạo phantom records | Reverse anti-join |
| Chỉ kiểm source count tổng | Missing partition và duplicate bù nhau | Source identity/partition reconciliation |
| Không giữ dữ liệu lịch sử khi golden thay | Không audit được rollout cũ | Versioned golden packages |
| Mọi diff đều coi bug | Contract có thể đổi đúng quy trình | Compatibility vs migration suites |
| Mọi diff đều coi “intentional” | Bug được hợp thức hóa | Change manifest/approval |

## 21. Quan sát và chất lượng của chính hệ thống kiểm thử

Bộ golden regression cũng cần data quality và monitoring riêng: một suite **thiếu testcase** có thể chạy rất nhanh, mọi row có thể “PASS” nhưng không thực sự kiểm được phiên bản mới.

### 21.1. Metric theo đúng grain

| Metric | Định nghĩa | Không được hiểu là |
| --- | --- | --- |
| `golden_package_available_n` | Số approved packages truy hồi được | Test đã chạy |
| `source_manifest_integrity_pass_n` | Manifest/source bytes đã kiểm digest và authority | Dữ liệu business sạch |
| `expected_source_record_n` | Source records phải có trong snapshot | Số rows actual parser nhận |
| `received_distinct_source_record_n` | Source key/version candidate đã nhận | Đã chạy đủ rules |
| `expected_required_rule_pair_n` | Source×applicable required rules | Actual emissions rows |
| `candidate_distinct_rule_pair_n` | Các logical result keys khác nhau | Số emissions kể retries |
| `candidate_emission_row_n` | Dòng output của mọi attempts | Distinct source records |
| `missing_required_rule_pair_n` | Expected pair không có actual | Source invalid count |
| `duplicated_actual_rule_key_n` | Logical keys có nhiều emission | Số rows lặp dư |
| `extra_duplicate_emission_row_n` | Tổng `count-1` trên duplicated keys | Số keys bị trùng |
| `unexpected_actual_key_n` | Actual logical keys ngoài expected | Optional diagnostics đã được allowlist |
| `outcome_mismatch_pair_n` | Cặp expected/actual có state khác | Số business record sai |
| `false_negative_pair_n` | Expected FAIL → actual PASS | Mọi missing result |
| `false_positive_pair_n` | Expected PASS → actual FAIL | Mọi evaluator error |
| `reference_unready_pair_n` | Không có reference kết luận | Nguồn có dữ liệu lỗi |
| `evidence_verification_failure_n` | Artifact/digest không xác minh | Logic rule sai |
| `candidate_runtime_p95` | Thời gian một lần chạy, theo suite/scope | Rule correctness |
| `golden_baseline_change_n` | Số golden versions đổi và lý do | Hồi quy production |
| `golden_suite_disabled_n` | Suites bị disable/waive theo policy | Không còn rủi ro |
| `regression_failures_by_rule` | Số diff phân theo rule/version | Tỷ lệ lỗi của dữ liệu production |

### 21.2. Ví dụ dashboard T1

```text
Golden G1:
  input source records expected:  6
  expected record-rule pairs:    18
  expected PASS pairs:           15
  expected FAIL pairs:            3

Candidate T1:
  execution state:            FINISHED
  input receipts (fixture):   6
  output emissions:          18
  distinct actual pairs:     17
  metadata-matching pairs:   15
  missing required pairs:     1
  duplicated pair keys:       1
  outcome mismatches:         1
  false negatives:            1
  decision:             REGRESSION_FAIL
  golden integrity:     DEMO_NOT_CRYPTO_VERIFIED
```

**Không báo “100% coverage” chỉ vì 18 actual emissions / 18 expected pairs =100%.** Correct logical pair coverage là `17/18≈94,44%` **trước khi xét outcome đúng hay sai**, còn metadata match là `15/18≈83,33%`. Chính các mẫu số này giúp phát hiện lỗi “một thiếu + một phát lặp”.

### 21.3. Một số cảnh báo có hành động cụ thể

| Tín hiệu | Owner/next step |
| --- | --- |
| Một golden approved bị thay bytes/version | Security/CI platform incident |
| Golden manifest có ít expected rules hơn release trước | Data governance review |
| Candidate missing required rule pairs | Evaluator/orchestration owner; chặn deploy |
| Candidate tạo duplicated output keys | Idempotency/checkpoint owner |
| False negative xuất hiện ở critical rule | Data steward + product owner; BLOCK |
| Reference version không khớp | Reference data owner; chạy lại với pinned snapshot |
| Nhiều false positives sau Unicode parser update | Parser/schema owner; kiểm contract |
| Suite chưa chạy nhưng cổng CI green | CI/release controls incident |
| Runtime tăng vượt ngân sách | Profiling/performance owner; kiểm sink/CPU/locking |
| Golden sắp hết retention | Fixture/governance owner; thay bằng bản duyệt hợp lệ |
| Reviewer luôn auto-accept outcome changes | Golden governance/audit review |
| Một suite có 100% PASS nhưng không có negative cases | Test-design coverage risk |

### 21.4. Alert tổng hợp không được mất diff chi tiết

Một alert:

```json
{
  "candidate_build": "candidate-build-042",
  "test_run_id": "T1",
  "golden_id": "G1",
  "regression_state": "FAIL",
  "missing_required_pair_n": 1,
  "duplicate_pair_key_n": 1,
  "outcome_mismatch_pair_n": 1,
  "blocking_diff_ref": "restricted:regression/T1/diffs-v1",
  "owner": "data-quality-platform"
}
```

Alert chỉ cần các số **đúng grain** và con trỏ có kiểm quyền; details lưu `source version,rule ID/version,diff type,expected/actual reason,evidence refs`. Không đưa raw PII, số thẻ hay token vào alert channel rộng.

## 22. Runbook khi golden regression FAIL

### Bước 1 — Cô lập và ghi nhận phiên kiểm thử

Ghi chính xác:

```text
test_run_id
candidate commit/build digest
golden package version / source manifest
rule and reference versions
parser and canonicalization versions
evaluation_as_of / timezone
expected/actual source scopes
execution state and diff artifacts
```

**Không** thử lại tùy tiện với `latest` raw hoặc reference khiến sự cố không tái hiện được. Nếu test fixture có PII, tiếp tục điều tra trong môi trường **được phân quyền**.

### Bước 2 — Kiểm ngữ cảnh trước khi đổ lỗi candidate

1. Golden package còn approved, digest/integrity verified và chưa hết retention?
2. Candidate chạy đúng raw/source version và all expected partitions?
3. Oracle có đủ rule expectations và đúng version/cutoff?
4. Reference snapshot, clock, parser và normalization có giống approved compatibility contract?
5. Có đổi test environment/locale/DB version làm compare semantics khác?
6. Dữ liệu nguồn có raw bytes khác dù IDs giống?

Nếu không đủ ngữ cảnh, trạng thái có thể là **INDETERMINATE_ENVIRONMENT**. Không tuyên candidate bug dựa trên chênh lệch do input khác, cũng không tuyên PASS khi context chưa chắc.

### Bước 3 — Phân loại diff, ưu tiên false negative

```text
MISSING_REQUIRED_RESULT
  -> rule skipped, executor timeout, missing source, incorrect applicability

DUPLICATE_OR_CONFLICTING_EMISSIONS
  -> retries, fan-out joins, non-idempotent sink, wrong logical key

OUTCOME_MISMATCH (FAIL -> PASS)
  -> false negative, policy/code/parser/reference bug or approved semantic change

OUTCOME_MISMATCH (PASS -> FAIL)
  -> false positive or intentionally stricter rule, needs review

REASON_CODE_MISMATCH
  -> same outcome but different cause/diagnostics

RULE_VERSION_MISMATCH
  -> wrong deployment/configuration or migration test mixed versions

UNEXPECTED_RESULT
  -> input leak, unapproved rule, duplicate namespace or output key mutation

EVIDENCE_REF_MISSING
  -> validator ran but artifact/checkpoint sink incomplete
```

Trong T1, ưu tiên điều tra **O-002 CUSTOMER_REQUIRED FAIL→PASS** vì có nguy cơ bỏ lọt dữ liệu thiếu, đồng thời vẫn xử lý missing và duplicate. **Không dừng reconciliation sau khi tìm thấy lỗi đầu tiên** nếu các diff khác ảnh hưởng release scope.

### Bước 4 — Truy từng diff về raw và rule code

Ví dụ O-002:

```text
golden source:
  raw record O-002/V1
  customer_id explicit JSON null

approved oracle:
  CUSTOMER_REQUIRED V3 = FAIL
  reason = MISSING_CUSTOMER

candidate:
  CUSTOMER_REQUIRED V3 = PASS
  evidence_ref = restricted:actual/T1/O-002/CUSTOMER_REQUIRED
```

Kiểm **parser field presence**, cách chuyển JSON null sang SQL/Java, nguồn reference và test cases. Nếu candidate nhìn thấy chuỗi `"null"` thay vì null, đó có thể là bug conversion; cần chứng minh bằng logs đã sanitize hoặc field-type evidence.

Với O-005 missing, cần kiểm **attempt ledger** xem rule được schedule chưa, có timeout/skip không và raw receipts có đúng không. Với O-001 duplicate, xem source key, retry attempts và sink idempotency key; không gọi nó “source duplicate customer” nếu input chỉ có một record version.

### Bước 5 — Sửa một trong ba nguyên nhân

- **Candidate lỗi:** sửa parser/SQL/Java, giữ G1, chạy lại candidate build/version mới.
- **Golden oracle lỗi:** làm change proposal, review source/raw/rule, tạo G1-v2; không overwrite G1-v1.
- **Rule/business semantics đổi có chủ đích:** làm migration golden mới, version rule/policy và expected-diff allowlist có phê duyệt.

Nếu chưa xác định nguyên nhân, giữ **REGRESSION_FAIL/INDETERMINATE** và blocker; không tự chọn phương án ít công sửa nhất.

### Bước 6 — Re-run và đối soát kết quả

1. Lập regression run **mới** với candidate build cụ thể và golden IDs.
2. Kiểm nguồn/read receipts và approved expected rules.
3. Capture toàn bộ actual emissions/attempts.
4. Kiểm missing/duplicate/unexpected keys, rule version, outcome, reason, evidence.
5. Kiểm các dataset/window metrics và mutation tests liên quan.
6. Chạy security/performance gates trong phạm vi release policy.
7. Ghi decision artifact và approval **khác** execution status.

**Không sửa `T1` từ FAIL thành PASS sau khi candidate đã được sửa.** Tạo `T2` mới, liên kết remediation/commit và giữ T1 theo retention để giải thích chất lượng của quyết định phát hành trước đó.

## 23. Bảo mật, chi phí và vòng đời golden snapshots

### 23.1. Dữ liệu golden lấy từ production có thể rất nhạy cảm

Một golden snapshot có thể chứa bản ghi **được xác minh là lỗi**, chẳng hạn email sai, token rò rỉ, định danh khách hàng, địa chỉ hoặc free-text độc hại. Không được copy nguyên dữ liệu sang repository public/CI logs tùy tiện chỉ vì đó là test fixture.

| Vấn đề | Kiểm soát |
| --- | --- |
| PII/secrets trong raw | Synthetic/redacted, restricted storage, data classification |
| CI worker có quyền rộng | Least privilege, isolated test env, expiring scoped credentials |
| Logs của failing assertions | In source refs/reason codes, không dump raw payload |
| Golden object truy cập qua URL | Signed/expiring access + audit, không hardcode secrets |
| Checksum trong manifest | Expected digest có trusted signer/authority, key rotation |
| Retention và privacy deletion | Kế hoạch xóa bản gốc/backup/DLQ, lineage of derived copies |
| Candidate build không tin cậy | Sandboxed execution, network/egress controls |
| SQL injection từ fields | Parameterized queries, không string-concatenate raw data |
| Audit/approval | Tách quyền update oracle với deploy approve |

### 23.2. Đừng hash PII rồi tuyên đã ẩn danh

Một SHA-256 của email/phone có thể bị đoán lại từ danh sách ứng viên. Nếu cần liên kết dữ liệu giữa test runs, dùng **source reference có quyền** hoặc hệ tokenization kiểm soát khóa theo policy; **không** xuất deterministic hash ID nhạy cảm lên dashboard rộng.

### 23.3. Retention ảnh hưởng trực tiếp đến khả năng replay

| Loại | Có thể lưu | Khi hết hạn hợp lệ |
| --- | --- | --- |
| Raw golden bytes | Phục vụ exact replay | Xóa/ẩn đúng policy; không hứa exact replay |
| Synthetic/approved sanitized data | Edge cases không chứa PII | Quản lý theo retention riêng |
| Golden expected outcomes | Rule-level oracle | Có thể redacted/retained theo governance |
| Test run emissions/findings | Regression diff và incident | TTL, archive metadata theo policy |
| Reference snapshots | Exact lookup/replay | Báo reference unavailable nếu hết hạn |
| Approval/audit metadata | Lý do thay baseline | Giữ theo quyền và nhu cầu kiểm toán |
| Backups/DLQ | Recovery trong thời hạn được phép | Đồng bộ deletion obligations |

**Một golden EXPIRED không tự được xem là PASS** vì không còn bytes để so. Nếu chỉ còn aggregate evidence thì khả năng audit có thể **LIMITED**; cần thay bằng golden mới được phê duyệt hoặc giảm khẳng định về regression assurance.

### 23.4. Thiết kế suite có thể mở rộng mà không hết tài nguyên

- **Small deterministic core:** nhanh, chạy mỗi commit, tập trung critical positive/negative/boundary.
- **Medium realistic snapshots:** nhiều nguồn/schema versions, chạy mỗi PR hoặc release.
- **Large volume/performance:** kiểm memory, spill, cardinality, latency và statistical properties; có ngân sách.
- **Production shadow monitor:** không thay golden approval, nhưng phát hiện trôi quality khi phân bố dữ liệu thay.

**Đừng giảm bộ critical tests khi CI quá chậm mà không ghi risk.** Có thể tối ưu cached immutable artifacts, sharding có kiểm soát, pre-provision references và chạy parallel; vẫn phải giữ full expected coverage và bảo đảm mỗi shard được tính đúng một lần.

## 24. Bộ kiểm thử mẫu cho verified-snapshot regression

Các trường hợp sau kiểm **cả công cụ kiểm thử lẫn engine DQ**, vì một comparator sai có thể làm suite báo xanh trước bug mới.

| ID | Tình huống | Kết quả cần đạt |
| --- | --- | --- |
| T01 | Golden G1 có 6 expected source versions, 3 required rules | Golden expected matrix=18 pairs |
| T02 | Golden có 15 PASS và 3 FAIL đã biết | Regression PASS khi candidate cho đúng 15/3 theo từng key |
| T03 | Candidate trả FAIL→PASS cho O-002/customer | OUTCOME_MISMATCH, critical false negative |
| T04 | Candidate bỏ O-005/currency result | MISSING_REQUIRED_RESULT |
| T05 | Candidate phát lặp O-001/customer | DUPLICATE_EMISSIONS, dù outcomes cùng PASS |
| T06 | Một missing + một duplicate bù tổng actual rows=18 | Raw count comparison không được báo PASS |
| T07 | Candidate có 17 distinct keys/18 expected | Pair coverage deficit được ghi đúng |
| T08 | Candidate phát thêm O-007 ngoài source manifest | Reverse anti-join báo UNEXPECTED_RESULT |
| T09 | Candidate phát rule không có trong approved rule set | Unexpected rule được flag hoặc allowlist explicit |
| T10 | Candidate có kết quả cùng rule_id nhưng rule_version cũ | RULE_VERSION_MISMATCH |
| T11 | Cùng outcome FAIL nhưng reason khác | REASON_CODE_MISMATCH theo contract |
| T12 | Outcome PASS nhưng evidence ref rỗng | MISSING_EVIDENCE_REF |
| T13 | Evidence ref hiện diện nhưng object không tồn tại | Artifact verify fail; không release-grade PASS |
| T14 | Artifact bytes hash không khớp trusted manifest | Integrity incident và BLOCK |
| T15 | Digest tự tính từ payload rồi tự so | Không được coi provenance/authenticity VERIFIED |
| T16 | Golden package chưa APPROVED | INDETERMINATE_NOT_RELEASE_GRADE |
| T17 | Golden raw đã EXPIRED | Không hứa exact replay, suite unavailable/limited |
| T18 | Approved golden bị sửa in place | CI/audit integrity violation |
| T19 | Source manifest expected 6 nhưng golden expected table chỉ 5 | Preflight count/identity mismatch |
| T20 | Candidate nhận thiếu một source record | Receipt/source coverage test FAIL |
| T21 | Candidate nhận thêm source ngoài manifest | Unexpected source receipt flag |
| T22 | Candidate đọc đúng source key nhưng bytes khác | Raw digest/object version verification fail |
| T23 | Candidate đọc cùng record hai lần do retry | Attempt ledger giữ đủ, settled result idempotent |
| T24 | Cùng logical key có hai outcomes khác | CONFLICT, không chọn MIN/MAX làm truth |
| T25 | Cùng key có hai identical emissions | Phát hiện multiplicity; policy quyết định attempts có hợp lệ |
| T26 | `SELECT DISTINCT` trước audit làm mất duplicate | Test comparator tự FAIL |
| T27 | Expected rules list bị sinh từ actual rows | Mutation xóa một rule vẫn phải bị bắt |
| T28 | `NOT_APPLICABLE` không có applicability evidence | Không coi đã đạt |
| T29 | Reference lookup timeout ở candidate | EVALUATION_ERROR, không biến thành source invalid |
| T30 | Reference chưa chốt | REFERENCE_NOT_READY; không giả PASS |
| T31 | Dùng `NOW()` thay frozen clock | Regression test phát hiện non-determinism |
| T32 | Candidate dùng ref-currency-v3 thay golden v2 | Context mismatch, migration test riêng |
| T33 | JSON object đổi thứ tự keys | Semantic compare có thể MATCH theo canonicalization |
| T34 | JSON array đổi vị trí mà order có nghĩa | Ordinal/path comparator báo mismatch |
| T35 | Field absent trở thành JSON null | Phân biệt presence semantics theo schema |
| T36 | Unicode NFC vs NFD của một text field | Normalize chỉ khi contract cho phép |
| T37 | String `" A "` bị trim nhưng business key giữ spaces | Bắt semantic regression, không over-normalize |
| T38 | Decimal 1.0 vs 1.00 | So numeric hoặc scale đúng contract |
| T39 | Minor units 100 vs 100.01 | Exact-money assertion FAIL; không tolerance rộng |
| T40 | Two timestamps khác offset nhưng cùng instant | Instant comparator PASS khi đó là semantics |
| T41 | Business day được tính theo timezone sai | Timeliness regression FAIL |
| T42 | Parser đổi SQL NULL thành text `"null"` | Negative case O-002 phải bắt false negative |
| T43 | Thêm trường mới tương thích có default hợp lệ | Chạy schema-migration suite, expected change reviewed |
| T44 | Rule V4 có ngoại lệ customer theo country X | Migration golden có applicability evidence |
| T45 | Rule đổi semantics nhưng vẫn giữ version V3 | Governance/version audit FAIL |
| T46 | Candidate kết quả khác vì source data V2 thay V1 | Source snapshot mismatch, không đổ lỗi code |
| T47 | Một golden oracle từng được review sai | Change proposal/new golden version, giữ audit cũ |
| T48 | Candidate build tự cập nhật golden khi fail | CI policy phải từ chối |
| T49 | Golden chỉ có dữ liệu hợp lệ, validator luôn PASS | Negative-case coverage test phát hiện |
| T50 | Mutation xóa một result khỏi candidate | Suite phải phát hiện đúng source–rule |
| T51 | Mutation nhân emission từ retry | Suite phải phát hiện duplicate logical key |
| T52 | Mutation đảo quan hệ item/discount khi flatten | Dataset/grain-specific golden catches mismatch |
| T53 | Dataset-level uniqueness bị kiểm từng shard độc lập | Global scope/checks phát hiện |
| T54 | Late event đến sau watermark làm kết luận đổi | Versioned window snapshot/retraction test |
| T55 | Sampling fallback đổi seed hoặc frame | Reproducibility/uncertainty context mismatch |
| T56 | CI chỉ chạy 9/10 mandatory golden suites | Coverage gate FAIL, không 9/9 PASS |
| T57 | Một shard mất nhưng shard khác nhân output | Identity-level union reconciliation catches |
| T58 | Performance tăng p95 10 lần, outcomes đúng | Performance gate/risk review theo policy |
| T59 | Oracle và actual đều cùng parser bug | Independent review/mutation/property tests needed |
| T60 | Run FINISHED, regression FAIL, golden source có 3 invalid records | Ba trạng thái riêng, không gộp SUCCESS |
| T61 | CI logger in raw customer payload khi diff | Privacy/security gate BLOCK |
| T62 | Candidate tries external network from isolated fixture | Sandbox/egress policy enforce |
| T63 | Reviewer đổi expected FAIL→PASS không có diff manifest | Golden approval gate BLOCK |
| T64 | Một suite bị waiver hết hạn mà CI vẫn xanh | Waiver expiry/owner gate FAIL |

### 24.1. Cần kiểm chính hệ thống đối soát bằng mutation tests

Một comparator có thể mắc cùng lỗi với candidate. Ví dụ tester chỉ so `COUNT(*)` và không xem keys. Một bài mutation:

```text
Input fixture:
  golden = 18 distinct required pairs
  candidate = 17 distinct pairs + 1 duplicate

Expected behavior:
  audit finds 1 missing and 1 duplicated key

Broken comparator behavior:
  PASS because total rows match
```

Mutation này phải **FAIL comparator test**. Tương tự, nếu thay outcome O-002 FAIL→PASS mà regression không báo gì, suite **chưa đủ assurance** dù số cases và code coverage cao.

### 24.2. Bảng test cho sáu chiều chất lượng

| Chiều | Positive case | Negative/mutation case |
| --- | --- | --- |
| Completeness | 6/6 source, đủ 18 results | Mất source/rule mà tổng output vẫn bằng |
| Validity | Currency VND/USD đúng | XYZ được báo PASS |
| Accuracy | Amount minor 1.000 được bảo toàn | Đổi thành 100.000 do multiply |
| Consistency | Header = item sums đúng grain | Join siblings nhân bội, sum đổi |
| Uniqueness | Một logical result per source/rule | Retry phát hai final side effects |
| Timeliness | Frozen cutoff và source versions | NOW() hoặc late correction tự đổi baseline |

**Một rule có thể ảnh hưởng nhiều chiều**, nhưng cần **định danh metric/grain rõ**. Ví dụ duplicate emissions làm lệch tính duy nhất của pipeline output và có thể làm sai tổng amount; đó không có nghĩa số lỗi nguồn business tăng tương ứng.

## 25. Bài tập thực hành

### 25.1. Tình huống A — hiểu đúng golden G1

Sử dụng fixture `G1/T1` đã mô tả:

1. Có bao nhiêu source records, required rules, expected record–rule pairs?
2. Bao nhiêu outcomes PASS và FAIL trong golden? Những record/rule nào FAIL?
3. Tại sao O-002/O-003/O-004 có lỗi mà vẫn được giữ trong golden?
4. `approved_state=DEMO_ONLY` và `integrity_state=DEMO_NOT_CRYPTO_VERIFIED` nói lên giới hạn gì?
5. Nếu candidate trả đúng 15 PASS + 3 FAIL cho đúng keys, regression có thể PASS không dù source vẫn có lỗi?
6. Nếu candidate trả 18 PASS, regression sẽ báo các loại sai nào?
7. Tại sao một backup raw không đủ để làm golden regression package?
8. Nếu reference customer version đổi giữa hai lần chạy, có được coi outcome diff là candidate bug ngay không?

### 25.2. Tình huống B — tìm ba hồi quy trong T1

9. Số expected pairs, candidate emission rows và candidate distinct pairs là bao nhiêu?
10. Cặp record/rule nào missing? Vì sao count tổng vẫn 18?
11. Cặp nào duplicated? Có thể đó là lỗi dữ liệu nguồn trùng customer không?
12. Cặp nào false negative? Vì sao nghiêm trọng hơn việc engine chỉ chạy chậm?
13. Với T1, metadata-matching pairs và problem pairs lần lượt bao nhiêu?
14. `17/18` và `15/18` đo hai loại coverage/compatibility nào?
15. Viết SQL tìm expected rule pairs mà candidate không có emission.
16. Viết SQL tìm logical key có nhiều emissions, giữ cả attempt IDs.
17. Viết SQL tìm actual keys ngoài expected universe.
18. Vì sao `SELECT DISTINCT` không phải một cách khắc phục an toàn trước khi kiểm?

### 25.3. Tình huống C — thiết kế cổng regression

19. Liệt kê ít nhất 12 trường trong golden manifest cần để tái hiện theo ngữ cảnh.
20. Đề xuất khóa identity cho source, logical rule result và execution attempt.
21. Khi một expected rule không chạy vì timeout, outcome đúng là gì? Có được đánh PASS không?
22. Nếu golden đã hết retention nhưng metadata expected vẫn còn, kết luận replay phải có hạn chế gì?
23. Vì sao checksum SHA-256 không chứng minh business accuracy?
24. Thiết kế một cổng bắt buộc chống false negative, rule missing và extra output.
25. Nếu source snapshot có 10.000 records nhưng candidate chỉ nhận 9.999, phép kiểm nào phát hiện độc lập với outcomes?
26. Nếu source receipts có đủ IDs nhưng payload khác bytes nguồn được duyệt, cần làm gì?

### 25.4. Tình huống D — so sánh đúng semantics

27. Hai JSON object có cùng keys/values nhưng thứ tự keys khác. Khi nào coi MATCH, khi nào FAIL?
28. Hai JSON arrays cùng phần tử nhưng đổi thứ tự. Khi nào được phép normalize thứ tự?
29. `BigDecimal("1.0").compareTo(BigDecimal("1.00"))` bằng bao nhiêu? Vì sao `equals` có thể khác?
30. Một field money lưu minor units; nên so exact hay dùng tolerance 1%?
31. Cùng instant ở `Z` và `+07:00` có phải cùng business date trong mọi báo cáo không?
32. Trường missing và JSON null có luôn tương đương không?
33. Một rule lấy mẫu 100 records random mỗi lần chạy có phù hợp làm deterministic golden so per-record không?
34. Nếu business rule V4 cố ý đổi expected outcome của 10 records, cập nhật golden thế nào?

### 25.5. Tình huống E — vận hành, QA và bảo mật

35. Một comparator so expected/actual counts và báo PASS với T1. Mutation test nào chỉ ra comparator sai?
36. Một suite có 100% test cases PASS nhưng chỉ chứa positive cases. Nó bảo đảm điều gì và còn thiếu gì?
37. Một pipeline có 10 mandatory golden suites nhưng CI chỉ chạy 9; có được báo 9/9 PASS và deploy không?
38. Diff alert có chứa raw email/số thẻ. Cần sửa pipeline bằng cách nào vẫn giữ traceability?
39. Một golden chứa dữ liệu nhạy cảm phải bị xóa đúng policy. Làm sao duy trì kiểm thử mà không giữ trái phép?
40. Hãy đề xuất run report tối thiểu cho T1 đủ để data steward/engineer phân biệt lỗi source, rule, execution và evidence.

## 26. Đáp án và lý giải

### 26.1. Câu 1–8: golden G1

1. **6 source record versions**, **3 required rules** áp dụng cho mọi record, do đó **18 expected record–rule pairs**. Đây là expected pair **logical keys**, không phải số lần thực thi worker.
2. Golden có **15 PASS, 3 FAIL**: O-002/CUSTOMER_REQUIRED (MISSING_CUSTOMER), O-003/AMOUNT_NONNEGATIVE (NEGATIVE_AMOUNT), O-004/CURRENCY_ALLOWED (CURRENCY_NOT_ALLOWED).
3. Vì “golden” nghĩa **đã biết kỳ vọng đúng** theo scope và policy, không phải dữ liệu nguồn không có lỗi. Negative cases cho phép phát hiện validator bị vô hiệu hóa hoặc parser làm null biến thành giá trị hợp lệ giả.
4. `DEMO_ONLY` nghĩa không có approval chính thức cho sử dụng release-grade; `DEMO_NOT_CRYPTO_VERIFIED` nghĩa chưa xác minh byte integrity theo trusted manifest. SQL bài tập có thể chạy để học, **không cho phép deploy production** chỉ từ kết quả đó.
5. Có thể **regression metadata MATCH** khi candidate khớp toàn bộ 18 expected pairs và versions; regression release-grade còn phụ thuộc source integrity, approvals, dataset-level gates. **Source quality vẫn có 3 lỗi**; hai quyết định khác nhau.
6. Với đúng 18 distinct keys nhưng tất cả PASS, ít nhất **3 OUTCOME_MISMATCH** ở ba expected FAIL. Nếu candidate dùng `18 PASS` có duplicate/missing, còn thêm các diff; không chỉ so tổng PASS count.
7. Raw backup **không chứa oracle đã review, danh mục rules/applicability, cutoff/reference versions, approval và comparison semantics**. Replay có input mà không biết expected output nào đúng thì chưa phải regression test có chứng cứ.
8. Không. Trước hết so source, reference, rule, clock và parser versions. Nếu reference đổi, chạy migration/shadow test riêng hoặc pin lại đúng golden version để phân biệt nguyên nhân.

### 26.2. Câu 9–18: candidate T1

9. `expected=18`, `actual emissions=18`, `distinct actual pairs=17`.
10. **O-005/CURRENCY_ALLOWED** không có result. Một duplicate O-001/customer bù số dòng nên tổng 18 vẫn khớp.
11. **O-001/CUSTOMER_REQUIRED** phát hai emissions từ attempts A1 và A2. Đây là **duplicate result emission theo logical key**, không chứng minh producer có hai bản ghi khách hàng.
12. **O-002/CUSTOMER_REQUIRED**: expected FAIL, actual PASS. Đây là **false negative**, có thể làm dữ liệu thiếu customer lọt qua hard gate; thường nghiêm trọng hơn việc chưa có kết quả vì hệ thống tạo cảm giác đã an toàn.
13. **15 metadata-matching expected pairs**, **3 problem pairs**: 1 missing, 1 duplicate, 1 mismatch.
14. `17/18≈94,44%` là coverage của **distinct logical result keys** trước khi so đúng/sai; `15/18≈83,33%` là tỷ lệ **metadata outcome/reason/version khớp trong expected matrix**. Hai con số chưa chứng minh artifact integrity.
15. Dùng expected→actual anti-join, có thể dựa vào view:

```sql
SELECT
    source_record_id, source_version_id, rule_id
FROM dq_reg_expected_actual_audit
WHERE test_run_id='T1'
  AND audit_state='MISSING_REQUIRED_RESULT';
```

**Kỳ vọng:** O-005/V1/CURRENCY_ALLOWED. Nếu golden manifest thiếu expected outcome, cần xử lý `GOLDEN_EXPECTATION_MISSING` riêng trước khi tin kết quả.

16. Group raw emissions theo logical key:

```sql
SELECT
    source_record_id, source_version_id, rule_id,
    COUNT(*) AS emission_n,
    ARRAY_AGG(
        attempt_id ORDER BY emission_id
    ) AS attempts
FROM dq_reg_actual_emissions
WHERE test_run_id='T1'
GROUP BY source_record_id, source_version_id, rule_id
HAVING COUNT(*) > 1;
```

**Kỳ vọng:** O-001/V1/CUSTOMER_REQUIRED có 2 emissions, attempts `{A1,A2}`.

17. Reverse anti-join actual key set:

```sql
SELECT a.source_record_id,
       a.source_version_id,a.rule_id
FROM dq_reg_actual_key_rollup AS a
LEFT JOIN dq_reg_expected_actual_audit AS e
  ON e.test_run_id=a.test_run_id
 AND e.source_record_id=a.source_record_id
 AND e.source_version_id=a.source_version_id
 AND e.rule_id=a.rule_id
WHERE a.test_run_id='T1'
  AND e.rule_id IS NULL;
```

**Kỳ vọng:** không có hàng ở T1; thêm O-007 vào actual là ca mutation nên phát hiện.

18. `DISTINCT` có thể loại bản ghi lặp **trước khi chứng minh có retry, fan-out hay conflict**, đồng thời làm mất thông tin attempts. Muốn idempotent settled results, dùng khóa/transaction riêng nhưng giữ emission ledger và audit duplicates.

### 26.3. Câu 19–26: thiết kế cổng

19. Một manifest tốt nên có `golden_id/version,source_manifest_ref,source_snapshot_ref,source schema version,parser build,rule set/version,reference snapshot IDs,evaluation_as_of,time zone,canonicalization version,expected source record count/grain,expected rules count,approved expectation refs,digest algorithm+representation,verified digest/attestation,approval state+reviewer,retention/sensitivity,replay capability`. Ít nhất 12 trường có ngữ nghĩa rõ.
20. Source: `(source_namespace,source_record_id,source_version_id)`. Logical result: `(test_run_id,source_key,rule_id,scope_key)`. Execution attempt: `(test_run_id,attempt_id)` với attempt lineage tới logical key; không dùng attempt ID làm định danh business record.
21. Nếu rule không chạy: **NOT_EVALUATED/MISSING_REQUIRED_RESULT**. Nếu có attempt lỗi: **EVALUATION_ERROR**. Cả hai đều **không phải PASS**, và cũng chưa chứng minh source data FAIL.
22. Báo **REPLAY_LIMITED/UNAVAILABLE**, không cam kết exact bytes replay; không phục hồi từ backup/DLQ trái retention. Nếu chỉ còn metadata/aggregates, giới hạn kết luận dựa trên evidence còn hợp lệ.
23. SHA-256 chỉ xác nhận bytes phù hợp expected digest có authority; nó không cho biết rules/thresholds đúng, amount chính xác hay source thực sự đáng tin về mặt nghiệp vụ.
24. Cổng nên **BLOCK nếu false_negative_n>0, missing_required_pair_n>0, duplicate/conflict final keys>0, unexpected key ngoài allowlist>0 hoặc source/approval/integrity không đạt**. Cần kiểm trong cùng context/golden version; một warning optional không được dùng bù hard gate.
25. Dùng **source manifest IDs/versions** expected và **input receipts** actual, so hai chiều và kiểm partitions/files. Không lấy số actual emissions làm bằng chứng tất cả source records đã được đọc.
26. Phải kiểm **raw bytes/object version SHA-256** với expected digest từ nguồn có thẩm quyền; nếu mismatch, báo `SOURCE_INTEGRITY_MISMATCH` và chặn hoặc tách test context, không kết luận candidate so golden đã hợp lệ.

### 26.4. Câu 27–34: semantics

27. Nếu mục tiêu là JSON **object semantic** với canonicalization version cho phép reordering keys, coi MATCH. Nếu mục tiêu là **raw byte fidelity/signature**, bytes khác ⇒ FAIL. Luôn ghi comparison mode và representation.
28. Chỉ có thể normalize array order nếu **schema xác nhận thứ tự không có nghĩa** và có stable element identity/semantics. Nếu là ordered line items, giữ ordinal; sort array có thể che bug reorder.
29. `compareTo` trả **0** vì numeric values bằng nhau; `equals` có thể false vì `BigDecimal` scale khác. Chọn cách so theo contract của field.
30. Với amount theo minor units, **exact integer comparison** thông thường phù hợp. Không cho tolerance 1% vì có thể che mất/nhân tiền; chỉ dùng tolerance có policy và unit đúng cho metric thật sự xấp xỉ.
31. Cùng instant không bảo đảm mọi hệ thống báo cùng **business date** nếu dùng calendar/timezone hoặc cutoff khác. So UTC instant khi rule instant-based; so business day theo timezone/calendar version khi rule business-day-based.
32. Không. **Absent field**, **explicit JSON null** và **SQL NULL** có semantics riêng theo parser/schema/contract; cần presence/type-aware evidence.
33. Không phù hợp nếu mỗi lần chọn một tập mới và so exact per-record. Phải pin **frame, seed, sampled record IDs, strata/weights, reference version** hoặc dùng phép kiểm thống kê có uncertainty; không tự so hai random samples như cùng một tập.
34. Tạo **rule V4** và **golden version mới** có reviewed expected-diff manifest, scope applicability, approvals, migration/shadow run. Không overwrite golden V3 và không auto-accept toàn bộ diff.

### 26.5. Câu 35–40: vận hành và bảo mật

35. Mutation **một missing + một duplicate** làm `COUNT(actual)=COUNT(expected)=18`. Comparator chỉ so tổng sẽ báo PASS giả; suite phải yêu cầu phát hiện missing O-005/currency và duplicate O-001/customer, thêm mutation FAIL→PASS ở O-002.
36. Nó chứng minh một số positive fixtures vẫn được chấp nhận, **không** chứng minh validator bắt lỗi. Cần negative cases (known FAIL), boundary/null/invalid/reference/system-error cases.
37. Không. **10 mandatory suites expected, chỉ 9 executed** là missing required suite. Phải báo coverage 9/10 và BLOCK/INDETERMINATE, không tự lấy 9 làm mẫu số rồi tuyên 9/9 PASS.
38. Thay raw payload bằng **source version/ref hạn chế quyền, rule/path, reason code, diff type và evidence pointer**; logs/alerts aggregate đã sanitize, raw truy qua evidence service với audit/RBAC/ABAC.
39. Có thể chuyển sang synthetic/redacted fixtures đã review, bảo toàn các ca biên cần thiết, version lại golden và approval. Xóa raw/copies/backups đúng retention, báo hạn chế của golden cũ thay vì dùng lại bất hợp pháp.
40. Một run report có thể là:

```json
{
  "test_run_id": "T1",
  "candidate_build": "candidate-build-042",
  "golden_id": "G1",
  "golden_approval": "DEMO_ONLY",
  "golden_integrity": "DEMO_NOT_CRYPTO_VERIFIED",
  "evaluation_as_of": "2026-12-09T23:00:00Z",
  "rule_manifest_version": "rules-v3",
  "reference_snapshot_ref": "restricted:references/G1-ref-v2",
  "execution_state": "FINISHED",
  "expected_source_n": 6,
  "candidate_source_receipt_n": 6,
  "expected_rule_pair_n": 18,
  "actual_emission_n": 18,
  "distinct_actual_pair_n": 17,
  "metadata_match_pair_n": 15,
  "missing_required_pair_n": 1,
  "duplicated_pair_key_n": 1,
  "outcome_mismatch_pair_n": 1,
  "confirmed_false_negative_pair_n": 1,
  "regression_decision": "REGRESSION_FAIL",
  "release_allowed": false,
  "diff_artifact_ref": "restricted:regression/T1/diffs-v1",
  "owner": "data-quality-platform"
}
```

Đây là **report fixture**. Khi triển khai thật, bổ sung source raw digests có authority, object versions, candidate run evidence, permissions/retention, reviewer/approver và reason codes cho từng diff; không suy approval từ metadata `DEMO_ONLY`.

## 27. Checklist triển khai golden-snapshot regression

- [ ] Xác định **mục đích kiểm thử**: compatibility, migration, shadow, performance hay production drift; không trộn kỳ vọng khác nhau.
- [ ] Có **golden package ID và version bất biến**, không sửa baseline in place sau khi test fail.
- [ ] Golden chứa **immutable input/source snapshot** với source namespace, file/partition/record IDs và versions.
- [ ] Có **source manifest có thẩm quyền**, đủ expected identity frame; không dùng `COUNT(actual)` làm expected.
- [ ] Giữ parser/schema/normalizer version, duplicate object key policy và JSON null/absent semantics.
- [ ] Pin **reference data version**, policy/rule bundle/version và mọi parameters thresholds.
- [ ] Có **evaluation_as_of/frozen clock**, timezone/calendar version và window/watermark khi liên quan.
- [ ] Ghi sampling frame/seed/weights/n nếu rule dựa trên mẫu, không giả full census.
- [ ] Tách **golden input**, **approved expected oracle** và **candidate actual outcomes** thành các đối tượng khác nhau.
- [ ] Oracle do independent review hoặc một phép tính được thẩm định; không tự lấy candidate làm expected.
- [ ] Golden có cả known PASS, known FAIL, boundary, missing/null/wrong-type và reference-not-ready cases theo risk.
- [ ] Xây **expected required-rule manifest độc lập**; rule bị tắt/chưa chạy phải xuất hiện là missing.
- [ ] Kiểm expected source×applicable required-rule matrix đầy đủ **trước** khi tin oracle.
- [ ] Ghi source/record/scope grain đúng; dataset/window/group-level rules có manifest và metric riêng.
- [ ] Mọi expected result có rule ID/version, expected outcome/reason/metric unit và evidence/ref theo yêu cầu.
- [ ] Candidate phải được chạy **độc lập** trên cùng raw source/reference snapshot, không copy oracle vào actual.
- [ ] Lưu candidate build digest, parser/build config, run ID, attempt IDs và execution diagnostics.
- [ ] Capture **candidate source receipts** để kiểm source identity coverage ngoài output result count.
- [ ] Xác minh raw/object version, bytes và digest với **trusted manifest**, không chỉ tự hash actual rồi self-approve.
- [ ] Nếu integrity/approval chưa đạt, regression metadata match **không** tự cho release-grade PASS.
- [ ] Giữ raw **emissions/attempts** trước khi dedup, vì retry có thể tạo extra side effects.
- [ ] So **expected→actual** tìm missing pairs, duplicate keys, version/outcome/reason mismatch.
- [ ] So **actual→expected** để tìm unexpected source/rule/scope keys.
- [ ] So multiplicity theo logical key; không dựa vào `COUNT(*)` hoặc `DISTINCT` đơn độc.
- [ ] Nếu actual key trùng nhưng content fingerprints khác, báo conflict thay vì `ON CONFLICT DO NOTHING`.
- [ ] Phân biệt **execution_state=FINISHED** với **regression_decision=PASS/FAIL/INDETERMINATE**.
- [ ] Phân biệt **regression correctness** với **business quality của dữ liệu nguồn**.
- [ ] Không biến `NOT_EVALUATED,EVALUATION_ERROR,REFERENCE_NOT_READY` thành PASS hoặc N/A tùy tiện.
- [ ] `NOT_APPLICABLE` phải có scope/applicability evidence và policy version.
- [ ] Khi so money minor units, dùng exact integer/BigDecimal và unit contract, không tolerance rộng.
- [ ] Khi so float/statistical outputs, tolerance có unit, abs/relative budget và approved comparator version.
- [ ] Với JSON object, chọn canonicalization version; với array ordered giữ ordinal.
- [ ] Với Unicode/whitespace/collation/timezone, chỉ normalize theo semantic contract, không xóa diff tùy tiện.
- [ ] Khi bỏ generated metadata khỏi semantic compare, vẫn giữ nó trong audit/run evidence.
- [ ] Trước deploy, có **mutation tests** xóa một result, nhân một result, đổi FAIL→PASS và đổi reference.
- [ ] Theo dõi source coverage, required-pair coverage, metadata match, false negatives/positives, missing, duplicates, extras, integrity failures riêng.
- [ ] Critical false negative, missing required gate hoặc source integrity mismatch **phải block** theo policy.
- [ ] Không renormalize tỷ lệ PASS trên tập actual đã lọc rồi gọi full coverage.
- [ ] Chạy đủ **mandatory golden suites**; suite bị disable/waive có owner, reason, expiry và approval.
- [ ] Nếu source/rule semantics thay có chủ đích, dùng **new golden version + reviewed diff allowlist**, không auto-update baseline.
- [ ] Có compatibility và migration suites riêng khi đổi schema/reference/policy.
- [ ] Một run mới sau sửa lỗi tạo ID mới và liên kết remediation; không ghi đè lịch sử run FAIL.
- [ ] Ghi artifact diff có source record/version, rule ID/version, expected vs actual và reason code.
- [ ] Bảo vệ raw/PII, token/secret và findings trong CI logs; dùng restricted evidence refs và least privilege.
- [ ] Có retention/deletion policy cho golden raw, oracle, candidate outputs, backups và DLQ.
- [ ] Khi raw hết hạn, báo `REPLAY_LIMITED/UNAVAILABLE`, không giữ dữ liệu trái policy để chạy lại.
- [ ] Dùng synthetic/redacted golden có review khi có thể để giảm phụ thuộc dữ liệu nhạy cảm thật.
- [ ] CI stage và release approval phải kiểm object integrity, authority và đúng candidate/golden versions.
- [ ] Không tuyên PASS production ngoài phạm vi golden coverage; kết hợp monitoring/profiling/sampling/drift.
- [ ] Trước khi ghi `WRITTEN` trong workflow bài học, đọc lại Markdown đầy đủ và giữ metadata YAML nguyên vẹn; QA học thuật chuyên sâu là bước riêng.

## 28. Ghi nhớ

**Kiểm thử hồi quy bằng ảnh chụp dữ liệu đã kiểm chứng không phải là so hai con số tổng hoặc tự chấp nhận output mới.** Nó là phép so theo **nguồn, phạm vi, quy tắc, phiên bản và bằng chứng**: tập bản ghi đã đóng băng và expected manifest có thẩm quyền → oracle được review độc lập → candidate chạy đúng context → lưu toàn bộ emissions và artifacts → đối soát hai chiều → quyết định regression và release có kiểm soát.

Trong module **DATA_QUALITY**, golden snapshot cần chứa cả **bản ghi hợp lệ, bản ghi đã biết lỗi và các trạng thái chưa đủ căn cứ** để kiểm hệ thống có giữ đúng các chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời**. PostgreSQL cho phép bắt lỗi **thiếu một rule nhưng trùng một emission dù `COUNT(*)` vẫn đúng**, còn Java 17 hỗ trợ so logical keys, multiplicity và reason codes độc lập. **Một kết quả kiểm thử đáng tin là kết quả có thể giải thích đến từng source version, rule version và evidence — và một baseline chỉ là “golden” khi được xác minh, phê duyệt và quản trị thay đổi đúng phạm vi.**










