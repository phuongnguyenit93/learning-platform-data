# Tích hợp kiểm tra chất lượng vào quy trình CI/CD

**Chương:** Kiểm thử chất lượng  
**Module:** `DATA_QUALITY`  
**Ngôn ngữ:** Tiếng Việt

Một nhóm phát triển thay đổi phép biến đổi dữ liệu doanh thu. Unit tests đều xanh, container build thành công và ứng dụng triển khai không lỗi. Tuy nhiên, bản dữ liệu đã phát hành vẫn thiếu một nguồn giao dịch, bảng thanh toán bị nhân đôi sau `JOIN` và bộ kiểm tra chất lượng lỗi kết nối nhưng workflow lại xem “không có bản ghi lỗi” là đã đạt. **Triển khai thành công phần mềm không đồng nghĩa phát hành thành công dữ liệu đáng tin.**

Tích hợp kiểm tra chất lượng vào **CI/CD** có nghĩa là biến các yêu cầu chất lượng thành **quy tắc kiểm chứng tự động, có kết quả và bằng chứng**, đặt đúng vị trí trong vòng đời từ pull request đến dữ liệu production. Một phép kiểm có thể xác nhận *code và data contract không bị phá*, còn một phép khác xác nhận *batch/snapshot mới thực sự có đủ dữ liệu từ mọi nguồn đã được chờ đợi*. Cả hai đều cần thiết, nhưng không thể thay thế nhau.

Bài học sử dụng ngữ cảnh `DATA_QUALITY`: đánh giá **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**; thực hành profiling, version hóa quy tắc và chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline và kiểm soát phát hành bằng **SQL, Java 17+ và cấu hình CI/CD**.

Các tên dịch vụ, ngày giờ, đường dẫn CI, bảng dữ liệu, ngưỡng và số liệu minh họa bên dưới **không phải cấu hình của dự án đang chạy**. Chúng là một bài học tự chứa để người học thích nghi với repository, nền tảng CI/CD và hợp đồng nghiệp vụ đã được phê duyệt.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt kiểm thử **code**, **schema/contract**, **transformation**, **data snapshot**, **nguồn dữ liệu**, **security** và **release readiness**.
2. Thiết kế quality gates ở PR, merge, build, staging, pre-production, production publish và hậu kiểm.
3. Định nghĩa quy tắc kiểm tra theo **asset, source, intended usage, grain, business period, snapshot và policy version**.
4. Xử lý đúng `PASS`, `FAIL`, `PENDING`, `CHECK_ERROR`, `MISSING_RESULT`, `NOT_APPLICABLE`, `SUPPRESSED` và cảnh báo không chặn.
5. Viết SQL phát hiện **missing source, missing keys, duplicate keys, invalid values, orphan references, sai tổng tiền và dữ liệu quá hạn**.
6. Viết Java kiểm tra kết quả mandatory rules và đảm bảo không tự biến lỗi phép đo thành trạng thái đạt.
7. Xây dựng một workflow CI ví dụ dùng Java và PostgreSQL service, rồi giải thích **đâu là giới hạn** của workflow đó.
8. Chọn cách triển khai **immutable artifact, staging shadow-run, canary, atomic snapshot publication, rollback và restatement**.
9. Thiết kế monitoring và incident handling khi validator, source, registry hay data store lỗi.
10. Giải thích vì sao **CI xanh** không thể tự chứng minh production dataset đầy đủ, chính xác và được phép sử dụng.

## 1. CI/CD của phần mềm khác vòng đời chất lượng dữ liệu như thế nào?

### 1.1. CI: tin tưởng vào thay đổi code và quy tắc

**Continuous Integration (CI)** thường được kích hoạt bởi commit, pull request hoặc merge. Kiểm thử có khả năng chạy trên dữ liệu thử nghiệm, schema giả lập, test database hay một tập snapshots được cố định:

- Code compile, unit tests và static checks.
- SQL syntax/dialect, migration compatibility và schema constraints.
- Golden fixtures: input và expected output được duyệt.
- Property/metamorphic tests: retry, shuffle, pagination, joins, version correction.
- Quy tắc DQ không tự mâu thuẫn; ngưỡng và `NOT_APPLICABLE` có chính sách rõ.
- Security checks: hard-coded credentials, quyền tối thiểu, log dữ liệu nhạy cảm, dependency vulnerabilities.
- Test coverage của **các quy tắc bắt buộc**, không chỉ tỷ lệ dòng code.

CI bảo đảm ở mức có căn cứ rằng **phiên bản thay đổi vượt qua những bài kiểm được chạy trên phạm vi đã chọn**. Nó không thể biết một nguồn production ngày mai có bị im lặng hoặc số tiền trong sổ kế toán thật có khớp hay không.

### 1.2. CD: triển khai ứng dụng, nhưng phát hành dữ liệu có thêm một gate

**Continuous Delivery/Deployment (CD)** đưa một artifact đã kiểm thử qua staging, canary và môi trường production. Với dữ liệu, cần phân biệt:

1. **Deploy code/pipeline:** đưa một phiên bản code/config vào chạy.
2. **Materialize dataset:** xử lý batch/stream, tạo **snapshot/version mới**.
3. **Verify dataset:** đối soát nguồn và kết quả trong **scope cụ thể**.
4. **Publish/promote dataset:** cho product/consumer nhìn thấy snapshot đã đạt gate.

Pipeline có thể **triển khai code thành công** nhưng **chưa được phát hành snapshot mới** nếu nguồn chưa đủ, checker lỗi hoặc phát hiện vi phạm nghiêm trọng. Không buộc phải rollback code chỉ vì nguồn upstream tạm gián đoạn; trong nhiều hệ thống phương án đúng là **giữ last-known-good data version**, pause promotion và báo incident.

### 1.3. Hai kiểu “xanh” không tương đương

| Tín hiệu | Chứng minh điều gì? | Không chứng minh điều gì? |
| --- | --- | --- |
| `BUILD_SUCCESS` | Mã/build artifact được tạo. | Dữ liệu đúng hay đủ. |
| `CI_TESTS_PASSED` | Bộ kiểm của commit/build đã đạt. | Nguồn production hiện tại hoàn chỉnh. |
| `DEPLOY_HEALTHY` | Phiên bản service/pipeline chạy và health endpoint đáp. | Transformation giữ toàn bộ business keys. |
| `BATCH_COMPLETED` | Job kết thúc theo logic scheduler. | Quarantine đã được đối soát hoặc source không thiếu. |
| `DQ_VERIFIED` | Những expected rules **đã đo đủ và đạt** trên scope/version. | Tự động được quyền publish nếu privacy/critical gates còn chặn. |
| `DATASET_PUBLISHED` | Một version được promote sau controls. | Mọi consumer downstream đã đọc thành công hay external effects an toàn nếu chưa kiểm riêng. |

Đừng định nghĩa `deploy_success=true` tương đương `data_quality_pass=true`.

## 2. Bản đồ kiến trúc kiểm thử từ commit đến dữ liệu phục vụ

~~~mermaid
flowchart TD
    A[Pull request / commit] --> B[Build + unit + static + security checks]
    B --> C[Schema/contract + SQL/Java fixture tests]
    C --> D{CI mandatory checks PASS?}
    D -->|FAIL hoặc CHECK_ERROR| X[Chặn merge và lưu evidence]
    D -->|PASS| E[Build immutable artifact và manifest]
    E --> F[Deploy staging + migration compatibility]
    F --> G[Shadow run / canary với source snapshot được pin]
    G --> H[Đối soát expected source và input/output]
    H --> I[Đo DQ 6 chiều + rule coverage]
    I --> J{Runtime DQ + privacy gates đạt?}
    J -->|FAIL| K[Quarantine / rollback data promotion / incident]
    J -->|PENDING hay CHECK_ERROR| L[Giữ last-known-good snapshot, retry/alert]
    J -->|PASS| M[Atomic publish / versioned release]
    M --> N[Monitoring, drift, SLA, late corrections]
    N --> O{Incident hoặc regression?}
    O -->|Có| K
    O -->|Không| P[Tiếp tục vận hành và đối soát]
    K --> Q[Correction hoặc fixed version / revalidation]
    L --> Q
    Q --> H
~~~

Sơ đồ thể hiện **decision model** chứ không phải một giao dịch nguyên tử tự động xuyên CI server, PostgreSQL, object storage, Kafka và external API. Mỗi ranh giới cần hợp đồng retry, atomicity, authorization và evidence riêng.

### 2.1. “Shift left” và “shift right” phải đi cùng nhau

**Shift left:** bắt lỗi sớm trong PR/CI: sai nullability, nhầm business key, chuẩn hóa phá identity, join nhân dòng, migration không tương thích.

**Shift right:** kiểm nguồn thực và data product sau deploy: source manifest, byte/readiness coverage, record-level errors, streaming watermark, late arrivals, outbox lag, drift, accuracy với sổ nguồn.

Một lỗi phát hiện sớm rẻ hơn; một lỗi chỉ xuất hiện với dữ liệu sản xuất vẫn cần **runtime verification**. Tránh đưa bản sao PII thật vào pull request test artifacts nếu không có quy trình bảo vệ quyền dữ liệu.

## 3. Phân loại phép kiểm và vị trí phù hợp

| Nhóm test | PR/CI | Staging / pre-publish | Sau publish | Tại sao? |
| --- | --- | --- | --- | --- |
| Unit/golden fixture Java | **Bắt buộc** | Có thể lặp | Khi regression | Logic deterministic, nhanh. |
| SQL transformation invariants | **Bắt buộc với fixtures** | **Bắt buộc với snapshot** | Sample/monitor | Phát hiện mất/nhân rows. |
| Schema/data contract | **Bắt buộc** | **Bắt buộc** | Monitor drift | Tránh producer/consumer không tương thích. |
| Referential integrity | Fixture | Snapshot thực | Monitor | Parent/reference source có thể đến muộn. |
| Source manifest/keyset coverage | Simulate source missing | **Bắt buộc với nguồn thật** | Theo window | CI không tự thấy source im lặng. |
| Accuracy/control totals | Fixture | Source authoritative | Reconciliation | Cần sổ nguồn/snapshot đúng kỳ. |
| Duplicate/idempotency | Unit + integration | Replay staging | Business ledger | Side effects có thể trùng dưới retry. |
| Timeliness/watermarks | Clock-injection tests | Window readiness | SLA alert | Kỳ vọng thay đổi theo deadline. |
| Drift/profiling | Baseline tests | Shadow/canary | Monitoring | Cần dữ liệu đại diện và đủ lịch sử. |
| PII/secret leakage | Static/fixture checks | ACL/trace tests | Security audit | Quarantine/error logs cũng nhạy cảm. |
| Cost/performance | Bounded load test | Capacity test | Resource alarms | Ngưỡng shape/volume có thể tăng. |
| Governance/approval | Policy lint | **Release gate** | Audit | Dữ liệu đạt số đo chưa chắc được phép dùng. |

### 3.1. Không cố chạy mọi test nặng trong mọi PR

CI có giới hạn thời gian và chi phí. Có thể tách:

- **Fast checks** cho mọi commit: schema, unit, contract lint, 100–1.000 records fixture.
- **Integration checks** trước merge hoặc theo từng PR: PostgreSQL test instance, representative joins, migration.
- **Nightly/periodic checks**: replay lịch sử, performance, fuzzing, large-sample profiling.
- **Release checks**: mandatory runtime DQ trên **snapshot cụ thể** cần publish; không dùng kết quả nightly của snapshot cũ làm vé phát hành dữ liệu mới.

Không dùng `continue-on-error: true` hoặc `|| true` cho **mandatory data-quality tests** chỉ để workflow xanh. Nếu test nặng thực sự optional, công khai policy, coverage và cảnh báo, không giả làm mandatory PASS.

## 4. Định nghĩa một quality gate có thể đánh giá bằng máy

### 4.1. Quy tắc không chỉ là một boolean

Một rule cần metadata tối thiểu:

~~~text
asset_id / intended_usage / tenant_scope / source_scope
rule_id / rule_version / policy_version
dimension (completeness, validity, accuracy, ...)
measurement_name / units / grain / numerator / denominator
applicability_condition / allows_not_applicable
thresholds / exactness / tolerance / reference_version
mandatory / severity / critical_hard_gate
execution_stage (CI_FIXTURE, STAGING, RUNTIME)
owner / escalation / evidence_requirements
effective_from / approved_by
~~~

Đặc biệt, **expected rule registry** phải độc lập với các kết quả thực chạy: nếu hệ thống chỉ đếm các rows PASS, một rule không chạy có thể biến mất khỏi mẫu số.

### 4.2. Trạng thái kiểm tra và quyết định không giống nhau

| Measurement state | Outcome | Ý nghĩa | Gate cho mandatory |
| --- | --- | --- | --- |
| `COMPLETE` | `PASS` | Đo xong, đạt threshold. | Có thể tiếp tục. |
| `COMPLETE` | `FAIL` | Vi phạm đã có bằng chứng. | Chặn theo mức policy. |
| `COMPLETE` | `NOT_APPLICABLE` | Không áp dụng theo điều kiện **đã chứng minh**. | Chỉ chấp nhận khi rule cho phép. |
| `PENDING` | `UNKNOWN` | Chưa đủ source/pages/window. | Chưa phát hành. |
| `CHECK_ERROR` | `UNKNOWN` | Checker, DB, parser, reference bị lỗi. | Chặn/hold, không coi data FAIL. |
| `MISSING_RESULT` | `UNKNOWN` | Rule kỳ vọng không có kết quả. | Chặn, báo coverage gap. |
| `PARTIAL_WITH_CONFIRMED_FAIL` | `FAIL` | Đã thấy vi phạm; profile chưa đầy đủ. | Chặn, không bịa tổng count. |
| `SUPPRESSED` | Theo policy | Quyền sử dụng không cho xuất. | Chặn, kể cả mọi phép DQ khác PASS. |

**Một check lỗi không phải data invalid; nhưng cũng không phải PASS.** Khi parser timeout, không biết record hợp lệ hay không; khi đã thấy một payment capture trùng, đó là violation confirmed dù các phép đo khác chưa xong.

### 4.3. Fail-closed ở publish gate; không phải mọi lỗi đều rollback code

Ở **release boundary**, những điều kiện bắt buộc chưa có bằng chứng phải cho `HOLD/BLOCK`; tuyệt đối không publish một snapshot chưa được xác minh vào vị trí “ready”.

Ở **operational boundary**, quy trình có thể giữ code đang chạy, cho phép pipeline tiếp tục ingest vào staging/quarantine và xử lý source khi khôi phục. `fail-closed` nghĩa là **không phát hành dữ liệu chưa xác minh**, không nhất thiết tắt toàn bộ service.

### 4.4. Gate policy minh họa

| Rule | Phase | Mandatory | Hard gate? | Condition |
| --- | --- | --- | --- | --- |
| `JAVA_UNIT_TESTS` | CI | Có | Có | Không có unit test FAIL. |
| `SQL_GOLDEN_RECONCILIATION` | CI | Có | Có | Keyset, per-key amount và quarantine expected. |
| `SCHEMA_COMPATIBILITY` | CI/pre-deploy | Có | Có | Producer/consumer tương thích theo contract. |
| `SOURCE_MANIFEST_COVERAGE` | Runtime | Có | Có | Required source manifests đã COMPLETE trong scope. |
| `CURRENT_KEYSET_EQUALS_EXPECTED` | Runtime | Có | Có | Missing/extra IDs=0 theo spec. |
| `PAYMENT_AMOUNT_ACCURACY` | Runtime | Có | Có | Per-operation currency/amount reconciliation. |
| `CRITICAL_DUPLICATE_EFFECT` | Runtime | Có | Có | Không có confirmed duplicate capture. |
| `OPTIONAL_TAG_RATE` | Runtime | Không | Không | Alert nếu tags thiếu nhiều. |
| `PROFILE_DRIFT_P95` | Postpublish | Tùy usage | Tùy | Cảnh báo, không suy data FAIL. |

**Chỉ là policy mẫu.** Với một data product cho khám phá, missing 0,1% optional tags có thể cho WARN; với settlement liên quan tiền, một confirmed double-charge có thể chặn dù tổng score cao. Không dùng điểm trọng số để bù một **critical hard gate**.

## 5. Ví dụ xuyên suốt: một batch settlement cần hai nguồn

Ngày nghiệp vụ `2026-12-09`, data product `settlement_daily` cho tenant `A` chờ hai nguồn:

- `PAYMENT_GATEWAY_A`: expected 1.000 logical payment IDs.
- `BANK_SETTLEMENT`: expected 1.000 confirmed bank operation IDs theo manifest có thẩm quyền.

Một bản chạy thực nhận:

~~~text
PAYMENT_GATEWAY_A:
  physical receipts                 = 1,020
  exact retries                     =    20
  distinct logical IDs observed     = 1,000
  invalid current events            =     5
  accepted current events           =   995

BANK_SETTLEMENT:
  physical receipts                 =   980
  distinct operation IDs observed   =   980
  manifest COMPLETE expected        = 1,000
  missing expected operation IDs    =    20

DQ runtime measurements:
  schema validity                   = PASS
  payment logical uniqueness        = PASS
  bank keyset                       = FAIL (20 missing)
  cross-source amount reconciliation= CHECK_ERROR (ledger timeout)
  critical duplicate capture        = PASS
~~~

### 5.1. Tính các tỷ lệ phải có mẫu số rõ ràng

\[
\operatorname{GatewayKeyCoverage}=1000/1000=100\%.
\]

\[
\operatorname{GatewayUsableCoverage}=995/1000=99{,}5\%.
\]

\[
\operatorname{BankKeyCoverage}=980/1000=98\%.
\]

**Không** dùng 1.020 physical receipts để nói gateway đã vượt 100% completeness; 20 bản ghi gửi lại **không** làm tăng business coverage.

**Không** cộng `5 invalid current events` vào `20 missing bank IDs` rồi báo 25 “payment lỗi”: chúng thuộc **hai nguồn/grains khác nhau** và có thể tương ứng cùng những operations. Muốn union phải có business operation linkage và exact distinct keys.

### 5.2. Quyết định phát hành

Ngay cả khi code vừa triển khai đã vượt mọi kiểm CI, snapshot mới phải có:

~~~text
release_state = BLOCKED
reason_1 = BANK_SOURCE_MISSING_20
reason_2 = MANDATORY_RECONCILIATION_CHECK_ERROR
last_known_good_snapshot = retained
new_staging_snapshot = stored, not published
owner = settlement / data platform / source steward
~~~

Nếu ngân hàng nạp bù 20 IDs và ledger checker phục hồi, cần **chạy lại toàn bộ mandatory rules trên snapshot mới**, giữ history của lần FAIL/CHECK_ERROR. Không sửa report lịch sử của deadline trước đó để tạo cảm giác dữ liệu luôn đúng hạn.

### 5.3. Một nguồn im lặng hoàn toàn

Giả sử nguồn bank không gửi bản ghi nào:

~~~text
observed bank records = 0
manifest = not received
expected source registry = BANK_SETTLEMENT required
~~~

Đây là **MISSING_MANIFEST/UNKNOWN**, không là “0 invalid records ⇒ 100% chất lượng”. Nếu manifest được xác minh là `COMPLETE` và expected count=0 trong cùng business scope, đó có thể là `COMPLETE_ZERO` hợp lệ; tỷ lệ 0/0 cần hiển thị **N/A**, không gán 100%.

## 6. Đơn vị kiểm thử: fixture nhỏ cho CI và snapshot thật cho release

### 6.1. Một fixture cần cố tình có đủ “trường hợp xấu”

CI nên có các tình huống:

~~~text
G100 rev1 payment +10000 VND, valid
G100 rev1 receipt gửi lại chính xác, same fingerprint
G101 rev1 refund -2000 VND, valid
G102 rev1 capture +5000 VND, valid
G103 rev1 capture 0 VND, invalid
G104 rev1 capture +7000 USD, outdated revision
G104 rev2 capture +7200 USD, valid correction
G105 rev1 capture +3000, currency missing
~~~

Theo contract mẫu:

- `8 physical receipts`, `7 distinct source event versions`, `6 current event IDs`.
- `4 accepted current events`: G100, G101, G102, G104 rev2.
- `2 quarantined current events`: G103 invalid amount; G105 missing currency.
- `VND accepted amountMinor total=10000−2000+5000=13000`.
- `USD accepted amountMinor total=7200`.

Một test `COUNT(output)=4` có thể vẫn PASS nếu G104 bị mất và event không có trong nguồn tự xuất hiện. Cần **expected keysets và value equality**. Một test aggregate VND=13000 có thể PASS dù G100 giảm 100 và G102 tăng 100; cần **per-key accuracy**.

### 6.2. Hai preconditions không thể bỏ

**Snapshot cố định:** cùng source contract, policy/version, data/reference snapshot, timezone và business period. Nếu input được sửa giữa hai query, test có thể báo lỗi giả.

**Grain cố định:** physical receipts, source event versions, current event IDs, operation IDs, rows after join và quarantine cases là các số đếm **khác nhau**; một kiểm soát không thể dùng `COUNT(*)` chung cho mọi tầng.

### 6.3. Các quan hệ biến đổi dùng trong CI

| Input mutation | Expected business relation | Khi nào không nên áp? |
| --- | --- | --- |
| Đảo thứ tự receipts | Accepted/quarantine projections giữ nguyên. | Pipeline chủ đích first-arrival-wins. |
| Thêm exact retry | Physical receipts tăng, current output không đổi. | Nguồn coi mỗi receipt là operation độc lập. |
| Thêm revision mới hợp lệ | Current value đổi theo revision có thẩm quyền. | Revision không tăng đơn điệu/có valid-time khác. |
| Thêm cùng key/revision nhưng payload khác | Detect conflict và không chọn winner ngẫu nhiên. | Nếu source contract có cơ chế sửa cùng revision được xác thực khác. |
| Chia batch theo partition rồi hợp nhất | Tương đương xử lý toàn bộ **sau global merge**. | Chỉ nối outputs từng partition mà không merge state. |
| Gọi normalize hai lần | `N(N(x))=N(x)`. | Không đủ chứng minh semantic correctness. |
| Thêm valid event thuộc source khác | Projection tenant/source không liên quan không đổi. | Có global top-N/threshold/quotas ảnh hưởng. |
| Late event đến sau deadline | Tạo restatement/version mới nếu hợp lệ. | Không làm historical on-time SLA tự PASS. |

**Metamorphic test** không cần full golden output nhưng luôn cần **preconditions** và quan hệ trên đúng output view. Nó không tự chứng minh external payment/email được gửi đúng một lần; cần operation ledger/provider mock và integration tests.

## 7. PostgreSQL: dựng fixture và đầu ra thử nghiệm

Các ví dụ dưới đây dành cho **PostgreSQL 14+**, sử dụng `TEMP TABLE` trong cùng một session kết nối. Dữ liệu chỉ là synthetic fixture; không triển khai DDL này lên production bằng tài khoản quản trị dữ liệu thật. Với pipeline thực, sử dụng schema riêng, migration có version, test DB cô lập và identity/permission phù hợp.

### 7.1. Tạo bảng nguồn receipt và dữ liệu kiểm thử

~~~sql
CREATE TEMP TABLE dq_ci_receipts (
    receipt_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    source_revision INTEGER NOT NULL CHECK (
        source_revision >= 1
    ),
    operation_type TEXT NOT NULL,
    amount_minor BIGINT,
    currency TEXT,
    canonical_fingerprint TEXT NOT NULL,
    business_date DATE NOT NULL,
    source_snapshot_id TEXT NOT NULL
);

INSERT INTO dq_ci_receipts VALUES
 ('r1','A','PAYMENT_GATEWAY_A','G100',1,
  'CAPTURE',10000,'VND','FP-G100',
  DATE '2026-12-09','SRC-SNAP-09'),
 ('r2','A','PAYMENT_GATEWAY_A','G100',1,
  'CAPTURE',10000,'VND','FP-G100',
  DATE '2026-12-09','SRC-SNAP-09'),
 ('r3','A','PAYMENT_GATEWAY_A','G101',1,
  'REFUND',-2000,'VND','FP-G101',
  DATE '2026-12-09','SRC-SNAP-09'),
 ('r4','A','PAYMENT_GATEWAY_A','G102',1,
  'CAPTURE',5000,'VND','FP-G102',
  DATE '2026-12-09','SRC-SNAP-09'),
 ('r5','A','PAYMENT_GATEWAY_A','G103',1,
  'CAPTURE',0,'VND','FP-G103',
  DATE '2026-12-09','SRC-SNAP-09'),
 ('r6','A','PAYMENT_GATEWAY_A','G104',1,
  'CAPTURE',7000,'USD','FP-G104-R1',
  DATE '2026-12-09','SRC-SNAP-09'),
 ('r7','A','PAYMENT_GATEWAY_A','G104',2,
  'CAPTURE',7200,'USD','FP-G104-R2',
  DATE '2026-12-09','SRC-SNAP-09'),
 ('r8','A','PAYMENT_GATEWAY_A','G105',1,
  'CAPTURE',3000,NULL,'FP-G105',
  DATE '2026-12-09','SRC-SNAP-09');
~~~

### 7.2. Expected oracle được viết độc lập

~~~sql
CREATE TEMP TABLE dq_ci_expected (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    expected_revision INTEGER NOT NULL,
    expected_action TEXT NOT NULL CHECK (
        expected_action IN ('ACCEPT', 'QUARANTINE')
    ),
    expected_amount_minor BIGINT,
    expected_currency TEXT,
    expected_reason TEXT,
    PRIMARY KEY (tenant_id, source_system, event_id)
);

-- Bảng này là golden fixture từ data contract, không
-- được tạo tự động bằng SELECT từ bảng actual.
INSERT INTO dq_ci_expected VALUES
 ('A','PAYMENT_GATEWAY_A','G100',1,
  'ACCEPT',10000,'VND',NULL),
 ('A','PAYMENT_GATEWAY_A','G101',1,
  'ACCEPT',-2000,'VND',NULL),
 ('A','PAYMENT_GATEWAY_A','G102',1,
  'ACCEPT',5000,'VND',NULL),
 ('A','PAYMENT_GATEWAY_A','G103',1,
  'QUARANTINE',0,'VND','NON_POSITIVE_CAPTURE'),
 ('A','PAYMENT_GATEWAY_A','G104',2,
  'ACCEPT',7200,'USD',NULL),
 ('A','PAYMENT_GATEWAY_A','G105',1,
  'QUARANTINE',3000,NULL,'MISSING_CURRENCY');
~~~

### 7.3. Các bảng output giả lập của implementation under test

~~~sql
CREATE TEMP TABLE dq_ci_accepted (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    selected_revision INTEGER NOT NULL,
    amount_minor BIGINT NOT NULL,
    currency TEXT NOT NULL,
    PRIMARY KEY (tenant_id, source_system, event_id)
);

CREATE TEMP TABLE dq_ci_quarantine (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    selected_revision INTEGER NOT NULL,
    reason_code TEXT NOT NULL,
    evidence_ref TEXT NOT NULL,
    PRIMARY KEY (tenant_id, source_system, event_id)
);

-- Trong CI thực tế, hai bảng này nên được sinh bằng
-- pipeline under test, KHÔNG copy expected oracle.
-- Dữ liệu ở đây chỉ thể hiện output đúng để chạy
-- độc lập các phép so và mutation demo.
INSERT INTO dq_ci_accepted VALUES
 ('A','PAYMENT_GATEWAY_A','G100',1,10000,'VND'),
 ('A','PAYMENT_GATEWAY_A','G101',1,-2000,'VND'),
 ('A','PAYMENT_GATEWAY_A','G102',1,5000,'VND'),
 ('A','PAYMENT_GATEWAY_A','G104',2,7200,'USD');

INSERT INTO dq_ci_quarantine VALUES
 ('A','PAYMENT_GATEWAY_A','G103',1,
  'NON_POSITIVE_CAPTURE','secure-ref:q/G103'),
 ('A','PAYMENT_GATEWAY_A','G105',1,
  'MISSING_CURRENCY','secure-ref:q/G105');
~~~

**Giới hạn:** việc tự INSERT output đúng trong ví dụ không kiểm implementation ETL của doanh nghiệp. Khi đưa vào CI thật, phải **thực sự chạy transformation build đang kiểm** để tạo `dq_ci_accepted` và `dq_ci_quarantine`, sau đó so với oracle độc lập. Một test tạo expected và actual bằng cùng logic có thể bị **circular oracle**.

## 8. PostgreSQL: xác minh input grain, duplicates và revisions

### 8.1. Đếm receipts, event versions và current keys

~~~sql
SELECT
    COUNT(*) AS physical_receipts,
    COUNT(DISTINCT (
        tenant_id, source_system,
        event_id, source_revision
    )) AS distinct_event_versions,
    COUNT(DISTINCT (
        tenant_id, source_system, event_id
    )) AS distinct_current_event_ids
FROM dq_ci_receipts;
~~~

Kết quả mong đợi là **8 / 7 / 6**. Không dùng `COUNT(*)=COUNT(DISTINCT event_id)` để chặn exact retries: ở nguồn cho phép gửi lại, 8 receipts và 6 current IDs **đều hợp lệ**.

### 8.2. Cùng event/revision nhưng nhiều nội dung canonical

~~~sql
SELECT
    tenant_id, source_system, event_id, source_revision,
    COUNT(*) AS receipt_count,
    COUNT(DISTINCT canonical_fingerprint)
        AS content_variant_count
FROM dq_ci_receipts
GROUP BY tenant_id, source_system,
         event_id, source_revision
HAVING COUNT(DISTINCT canonical_fingerprint) > 1;
~~~

Kỳ vọng **0 rows**. `r1` và `r2` cùng fingerprint là exact retries. Nếu một receipt mới vẫn là `G100/rev1` nhưng amount 12.000 và fingerprint khác, query phải phát hiện `KEY_PAYLOAD_CONFLICT`. Không dùng `DISTINCT ON` chọn ngẫu nhiên winner. Fingerprint thực tế phải kèm **canonicalization version**; không so trực tiếp hash từ hai thuật toán/versions khác.

### 8.3. Kiểm revision được chọn

~~~sql
WITH authoritative_current AS (
    SELECT tenant_id, source_system, event_id,
           MAX(source_revision) AS expected_revision
    FROM dq_ci_receipts
    GROUP BY tenant_id, source_system, event_id
),
actual_current AS (
    SELECT tenant_id, source_system, event_id,
           selected_revision
    FROM dq_ci_accepted
    UNION ALL
    SELECT tenant_id, source_system, event_id,
           selected_revision
    FROM dq_ci_quarantine
)
SELECT
    s.tenant_id, s.source_system, s.event_id,
    s.expected_revision, o.selected_revision
FROM authoritative_current AS s
JOIN actual_current AS o
  ON o.tenant_id = s.tenant_id
 AND o.source_system = s.source_system
 AND o.event_id = s.event_id
WHERE o.selected_revision
      IS DISTINCT FROM s.expected_revision;
~~~

Kỳ vọng **0 rows**, **chỉ khi** nguồn có thẩm quyền đã xác nhận `source_revision` tăng đơn điệu và snapshot đủ. Trong nghiệp vụ dùng valid-time/corrections đặc biệt, `MAX(revision)` có thể sai; phải thay bằng hàm lựa chọn được business owner duyệt. Query dùng inner join nên chưa phát hiện missing/extra keys; phần tiếp theo xử lý hai hướng.

### 8.4. Assert lỗi SQL thật sự làm CI thất bại

Một truy vấn `SELECT ... WHERE violation` hiển thị 0/1 rows **không tự làm lệnh `psql` trả lỗi**. Cần định nghĩa assert khi có vi phạm, ví dụ:

~~~sql
DO $$
DECLARE
    invalid_count BIGINT;
BEGIN
    SELECT COUNT(*) INTO invalid_count
    FROM (
        SELECT tenant_id, source_system,
               event_id, source_revision
        FROM dq_ci_receipts
        GROUP BY tenant_id, source_system,
                 event_id, source_revision
        HAVING COUNT(DISTINCT canonical_fingerprint) > 1
    ) AS conflicts;

    IF invalid_count <> 0 THEN
        RAISE EXCEPTION
            'DQ KEY_PAYLOAD_CONFLICT: % keys',
            invalid_count;
    END IF;
END
$$;
~~~

Nếu không có conflict, block hoàn tất. Nếu có, `RAISE EXCEPTION` làm statement thất bại và **`psql -v ON_ERROR_STOP=1`** trả exit code khác 0. Đừng “sửa” thành `RAISE NOTICE` khi đây là hard gate; một NOTICE không tự làm job đỏ.

## 9. PostgreSQL: keyset equality, per-key correctness và quarantine coverage

### 9.1. Missing/extra accepted keys theo hai hướng

~~~sql
WITH expected_keys AS (
    SELECT tenant_id, source_system, event_id
    FROM dq_ci_expected
    WHERE expected_action = 'ACCEPT'
),
observed_keys AS (
    SELECT tenant_id, source_system, event_id
    FROM dq_ci_accepted
),
missing AS (
    SELECT * FROM expected_keys
    EXCEPT SELECT * FROM observed_keys
),
extra AS (
    SELECT * FROM observed_keys
    EXCEPT SELECT * FROM expected_keys
)
SELECT 'MISSING_ACCEPTED' AS discrepancy, *
FROM missing
UNION ALL
SELECT 'EXTRA_ACCEPTED' AS discrepancy, *
FROM extra;
~~~

Kỳ vọng **0 rows**. Nếu expected={G100,G101,G102,G104} nhưng observed={G100,G101,G102,X999}, `COUNT=4` vẫn có thể PASS, còn query này sẽ trả **missing G104** và **extra X999**.

`EXCEPT` là phép **set difference**, không kiểm bag multiplicity. Dưới bảng staging không có PK, phải thêm `GROUP BY ... HAVING COUNT(*)>1` hoặc dùng `EXCEPT ALL` phù hợp grain.

### 9.2. Sai số tiền nhưng tổng vẫn có thể đúng

~~~sql
SELECT
    e.tenant_id, e.source_system, e.event_id,
    e.expected_revision, a.selected_revision,
    e.expected_amount_minor, a.amount_minor,
    e.expected_currency, a.currency
FROM dq_ci_expected AS e
JOIN dq_ci_accepted AS a
  ON a.tenant_id = e.tenant_id
 AND a.source_system = e.source_system
 AND a.event_id = e.event_id
WHERE e.expected_action = 'ACCEPT'
  AND (
     e.expected_revision
        IS DISTINCT FROM a.selected_revision
     OR e.expected_amount_minor
        IS DISTINCT FROM a.amount_minor
     OR e.expected_currency
        IS DISTINCT FROM a.currency
  );
~~~

Kỳ vọng **0 rows**. Nếu G100 amount 9.900 còn G102 amount 5.100, tổng VND vẫn 13.000 nhưng **có hai per-key mismatches**. `IS DISTINCT FROM` an toàn khi expected có NULL: SQL `<>` thông thường có thể trả UNKNOWN khiến mismatch biến mất khỏi `WHERE`.

**Cần chạy cùng 9.1:** query `INNER JOIN` này không thấy event bị thiếu hoàn toàn.

### 9.3. Quarantine reason và quyết định loại trừ nhau

~~~sql
WITH observed_actions AS (
    SELECT tenant_id, source_system, event_id,
           selected_revision,
           'ACCEPT'::TEXT AS action,
           NULL::TEXT AS reason
    FROM dq_ci_accepted
    UNION ALL
    SELECT tenant_id, source_system, event_id,
           selected_revision,
           'QUARANTINE'::TEXT AS action,
           reason_code AS reason
    FROM dq_ci_quarantine
),
counts AS (
    SELECT tenant_id, source_system, event_id,
           COUNT(*) AS decisions_per_key
    FROM observed_actions
    GROUP BY tenant_id, source_system, event_id
),
errors AS (
    SELECT
        COALESCE(e.tenant_id, a.tenant_id) AS tenant_id,
        COALESCE(e.source_system, a.source_system) AS source_system,
        COALESCE(e.event_id, a.event_id) AS event_id,
        e.expected_action, a.action,
        e.expected_revision, a.selected_revision,
        e.expected_reason, a.reason,
        COALESCE(c.decisions_per_key, 0) AS decisions_per_key
    FROM dq_ci_expected AS e
    FULL OUTER JOIN observed_actions AS a
      ON a.tenant_id = e.tenant_id
     AND a.source_system = e.source_system
     AND a.event_id = e.event_id
    LEFT JOIN counts AS c
      ON c.tenant_id = a.tenant_id
     AND c.source_system = a.source_system
     AND c.event_id = a.event_id
)
SELECT *
FROM errors
WHERE expected_action IS DISTINCT FROM action
   OR expected_revision IS DISTINCT FROM selected_revision
   OR expected_reason IS DISTINCT FROM reason
   OR decisions_per_key <> 1;
~~~

Kỳ vọng **0 rows**. Query bắt source key không có decision, extra decision, wrong route, sai reason/revision và event ở cả accepted/quarantine. Trong production phải mở rộng `REJECT`, `HOLD/PENDING/CHECK_ERROR` và nhiều evaluation versions; test phải theo **một decision current cho một snapshot/policy**, không gộp toàn lịch sử.

### 9.4. Chặn bằng SQL assertion và exit code

~~~sql
DO $$
DECLARE n BIGINT;
BEGIN
    WITH expected_keys AS (
        SELECT tenant_id, source_system, event_id
        FROM dq_ci_expected
        WHERE expected_action = 'ACCEPT'
    ),
    missing AS (
        SELECT * FROM expected_keys
        EXCEPT
        SELECT tenant_id, source_system, event_id
        FROM dq_ci_accepted
    ),
    extra AS (
        SELECT tenant_id, source_system, event_id
        FROM dq_ci_accepted
        EXCEPT
        SELECT * FROM expected_keys
    )
    SELECT COUNT(*) INTO n FROM (
        SELECT * FROM missing
        UNION ALL SELECT * FROM extra
    ) AS discrepancies;

    IF n > 0 THEN
        RAISE EXCEPTION
            'DQ ACCEPTED_KEYSET_MISMATCH: % differences', n;
    END IF;
END
$$;
~~~

Một CI job phải gọi `psql` với `ON_ERROR_STOP` và kiểm **process exit code**, không chỉ grep “ERROR” trong log. Nếu test DB kết nối thất bại, job phải **thất bại/được đánh dấu CHECK_ERROR**, không âm thầm skip và tạo PASS artifact.

## 10. PostgreSQL: control totals và giới hạn của aggregate equality

~~~sql
WITH expected_totals AS (
    SELECT
        tenant_id, source_system, expected_currency AS currency,
        COUNT(*) AS expected_count,
        COUNT(expected_amount_minor) AS known_amounts,
        SUM(expected_amount_minor::NUMERIC) AS total_minor
    FROM dq_ci_expected
    WHERE expected_action = 'ACCEPT'
    GROUP BY tenant_id, source_system, expected_currency
),
observed_totals AS (
    SELECT
        tenant_id, source_system, currency,
        COUNT(*) AS observed_count,
        COUNT(amount_minor) AS known_amounts,
        SUM(amount_minor::NUMERIC) AS total_minor
    FROM dq_ci_accepted
    GROUP BY tenant_id, source_system, currency
)
SELECT
    COALESCE(e.tenant_id, o.tenant_id) AS tenant_id,
    COALESCE(e.source_system, o.source_system) AS source_system,
    COALESCE(e.currency, o.currency) AS currency,
    e.expected_count, o.observed_count,
    e.total_minor AS expected_minor_total,
    o.total_minor AS observed_minor_total,
    CASE
        WHEN e.tenant_id IS NULL THEN 'UNEXPECTED_GROUP'
        WHEN o.tenant_id IS NULL THEN 'MISSING_GROUP'
        WHEN e.known_amounts <> e.expected_count
          OR o.known_amounts <> o.observed_count
             THEN 'UNKNOWN_AMOUNT'
        WHEN e.expected_count <> o.observed_count
             THEN 'COUNT_MISMATCH'
        WHEN e.total_minor IS DISTINCT FROM o.total_minor
             THEN 'AMOUNT_MISMATCH'
        ELSE 'RECONCILED'
    END AS state
FROM expected_totals AS e
FULL OUTER JOIN observed_totals AS o
  ON o.tenant_id = e.tenant_id
 AND o.source_system = e.source_system
 AND o.currency IS NOT DISTINCT FROM e.currency;
~~~

Kỳ vọng **VND: 3 accepted, 13.000 minor units**; **USD: 1 accepted, 7.200 minor units**. Không cộng hai đồng tiền để tạo một tổng không có đơn vị. Nếu cần FX, phải pin FX snapshot, chiều quy đổi, rounding và effective time.

Tổng cộng đúng **không chứng minh mọi key đúng**. Nếu source ngân hàng hoàn toàn vắng mặt, `expected_totals` tự tạo từ **chính output** cũng có thể rỗng; đó là một **oracle vòng tròn**. Dữ liệu production phải dùng manifest/source ledger độc lập, so per-key và có expected source registry.

## 11. SQL runtime: expected-source registry để phát hiện nguồn im lặng

**Bảng nguồn đã thấy không đủ làm mẫu số completeness.** Nếu một source bắt buộc không gửi record nào, mọi truy vấn `GROUP BY source_system` trên input sẽ bỏ qua nguồn đó.

### 11.1. Required source grid và manifest trạng thái

~~~sql
WITH required_sources(
    tenant_id, source_system, business_date, required
) AS (
    VALUES
        ('A','PAYMENT_GATEWAY_A',DATE '2026-12-09',TRUE),
        ('A','BANK_SETTLEMENT',DATE '2026-12-09',TRUE)
),
source_manifest(
    tenant_id, source_system, business_date,
    manifest_state, expected_key_count
) AS (
    VALUES
        ('A','PAYMENT_GATEWAY_A',DATE '2026-12-09',
         'COMPLETE',1000::BIGINT),
        ('A','BANK_SETTLEMENT',DATE '2026-12-09',
         'COMPLETE',1000::BIGINT)
),
observed_source_keys(
    tenant_id, source_system, business_date,
    observed_distinct_key_count
) AS (
    VALUES
        ('A','PAYMENT_GATEWAY_A',DATE '2026-12-09',
         1000::BIGINT),
        ('A','BANK_SETTLEMENT',DATE '2026-12-09',
         980::BIGINT)
)
SELECT
    r.tenant_id, r.source_system, r.business_date,
    m.manifest_state, m.expected_key_count,
    o.observed_distinct_key_count,
    CASE
        WHEN m.source_system IS NULL THEN 'MISSING_MANIFEST'
        WHEN m.manifest_state <> 'COMPLETE'
            THEN 'MANIFEST_NOT_FINAL'
        WHEN m.expected_key_count IS NULL
          OR m.expected_key_count < 0
            THEN 'INVALID_EXPECTED_COUNT'
        WHEN o.observed_distinct_key_count IS NULL
            THEN CASE
                WHEN m.expected_key_count = 0
                  THEN 'NEEDS_ZERO_CONFIRMATION'
                ELSE 'SOURCE_NOT_OBSERVED'
            END
        WHEN o.observed_distinct_key_count
             < m.expected_key_count
            THEN 'KEYSET_INCOMPLETE'
        WHEN o.observed_distinct_key_count
             > m.expected_key_count
            THEN 'COUNT_EXCEEDS_MANIFEST'
        WHEN m.expected_key_count = 0
            THEN 'COMPLETE_ZERO'
        ELSE 'COUNTS_EQUAL_KEYSET_STILL_REQUIRED'
    END AS preliminary_state
FROM required_sources AS r
LEFT JOIN source_manifest AS m
  ON m.tenant_id = r.tenant_id
 AND m.source_system = r.source_system
 AND m.business_date = r.business_date
LEFT JOIN observed_source_keys AS o
  ON o.tenant_id = r.tenant_id
 AND o.source_system = r.source_system
 AND o.business_date = r.business_date
WHERE r.required = TRUE;
~~~

Kết quả ngân hàng là `KEYSET_INCOMPLETE` vì 980/1.000. Gateway có `COUNTS_EQUAL_KEYSET_STILL_REQUIRED`: **số lượng bằng nhau không chứng minh tập IDs bằng nhau**. Cần so **exact source keyset** với manifest/danh sách có thẩm quyền, không chỉ expected count. Nếu source bị im lặng, `LEFT JOIN` vẫn giữ dòng kỳ vọng và cảnh báo.

### 11.2. Missing khác confirmed zero

Nếu expected manifest thực sự nói `COMPLETE`, expected=0 nhưng không có bảng events, ta phải xác minh **manifest là nguồn có thẩm quyền và không có record bị lọc/không đọc được**; trạng thái `NEEDS_ZERO_CONFIRMATION` có thể chuyển `COMPLETE_ZERO` sau khi đủ evidence. Nếu manifest vắng hoặc PENDING, không tự suy record count=0 là complete.

Nếu source contract chỉ công bố **expected count** chứ không cung cấp keyset, chúng ta mới biết **count-level coverage** chứ chưa có bằng chứng exact keyset. Gate quan trọng có thể yêu cầu thêm checksum/keyset manifest và completeness watermark.

### 11.3. Đừng so các nguồn khác grain

Một payment event có thể tương ứng nhiều bank ledger entries (fee, reversal, refund) hoặc ngược lại. Không yêu cầu bằng số receipts hay bằng từng event ID trừ khi mapping source contract nói vậy. Ví dụ `PAYMENT_GATEWAY_A` cung cấp `event_id`, còn `BANK_SETTLEMENT` cung cấp `operation_id`; cần mapping `(tenant, operation_type, operation_id, effective_period)` và kiểm cardinality theo nghiệp vụ.

## 12. SQL runtime: sáu chiều chất lượng theo nguồn, key và thời gian

### 12.1. Validity: loại trường bắt buộc và miền giá trị

~~~sql
SELECT
    tenant_id, source_system, event_id,
    source_revision, amount_minor, currency,
    CASE
        WHEN currency IS NULL
            THEN 'MISSING_CURRENCY'
        WHEN currency NOT IN ('VND','USD')
            THEN 'UNSUPPORTED_CURRENCY'
        WHEN amount_minor IS NULL
            THEN 'MISSING_AMOUNT'
        WHEN operation_type = 'CAPTURE'
          AND amount_minor <= 0
            THEN 'INVALID_CAPTURE_AMOUNT'
        WHEN operation_type = 'REFUND'
          AND amount_minor >= 0
            THEN 'INVALID_REFUND_AMOUNT'
        WHEN operation_type NOT IN ('CAPTURE','REFUND')
            THEN 'UNKNOWN_OPERATION'
        ELSE 'PASS'
    END AS preliminary_state
FROM dq_ci_receipts;
~~~

**Lưu ý:** truy vấn này chạy trên **receipts**, nên G100 có hai rows và G104 có hai revisions. Không dùng count FAIL/PASS của receipts để tuyên bố `current_event_valid_rate`; chọn current logical event theo contract và chống same-key conflict trước. `preliminary_state` mới là một rule-level result, **không thay release decision**.

### 12.2. Uniqueness và tính nhất quán của relation join

~~~sql
WITH orders(
    tenant_id, order_id, customer_id,
    business_date
) AS (
    VALUES
        ('A','O1','C1',DATE '2026-12-09'),
        ('A','O2','C2',DATE '2026-12-09'),
        ('B','O3','C1',DATE '2026-12-09')
),
customer_dim(
    tenant_id, customer_id,
    valid_from, valid_to, customer_version
) AS (
    VALUES
        ('A','C1',DATE '2026-01-01',
         DATE '2027-01-01',1),
        ('A','C2',DATE '2026-01-01',
         DATE '2027-01-01',1),
        ('B','C1',DATE '2026-01-01',
         DATE '2027-01-01',1)
),
joined AS (
    SELECT o.tenant_id, o.order_id,
           c.customer_version
    FROM orders AS o
    LEFT JOIN customer_dim AS c
      ON c.tenant_id = o.tenant_id
     AND c.customer_id = o.customer_id
     AND o.business_date >= c.valid_from
     AND o.business_date < c.valid_to
)
SELECT tenant_id, order_id,
       COUNT(*) AS result_rows,
       COUNT(customer_version) AS matched_customer_rows
FROM joined
GROUP BY tenant_id, order_id
HAVING COUNT(*) <> 1
    OR COUNT(customer_version) <> 1;
~~~

Kỳ vọng **0 rows**. Nếu bỏ `tenant_id` khỏi `JOIN`, order tenant B có thể match customer tenant A và B, gây **fanout/cross-tenant data leak**. Nếu customer SCD versions chồng thời hạn, một order có thể join nhiều parents. Nếu parent thiếu, `LEFT JOIN` giữ order nhưng matched count=0; **row count=1 một mình không chứng minh referential integrity**.

### 12.3. Accuracy: đối soát header và child lines

~~~sql
WITH lines(
    invoice_id, line_id, amount_minor, currency
) AS (
    VALUES
        ('INV1','L1',10000::BIGINT,'VND'),
        ('INV1','L2', 5000::BIGINT,'VND'),
        ('INV2','L1', 7200::BIGINT,'USD')
),
headers(
    invoice_id, header_amount_minor, currency
) AS (
    VALUES
        ('INV1',15000::BIGINT,'VND'),
        ('INV2', 7200::BIGINT,'USD')
),
line_totals AS (
    SELECT invoice_id, currency,
           SUM(amount_minor::NUMERIC) AS total_minor,
           COUNT(*) AS line_count
    FROM lines
    GROUP BY invoice_id, currency
)
SELECT h.invoice_id,
       h.header_amount_minor, l.total_minor,
       h.currency
FROM headers AS h
LEFT JOIN line_totals AS l
  ON l.invoice_id = h.invoice_id
 AND l.currency = h.currency
WHERE l.invoice_id IS NULL
   OR h.header_amount_minor
      IS DISTINCT FROM l.total_minor;
~~~

Kỳ vọng 0 rows. Cần thêm test **extra/unexpected currency groups** và `line_id` uniqueness; query chỉ bắt thiếu/khác sum ở nhóm header đã có. Nếu cả header và lines được tính từ **cùng một implementation lỗi**, tổng có thể vẫn khớp; cần independent source ledger khi quan trọng.

### 12.4. Timeliness: deadline và thời điểm ready thực tế

~~~sql
WITH readiness(
    tenant_id, source_system, business_date,
    business_deadline, ready_at,
    measurement_state
) AS (
    VALUES
        ('A','PAYMENT_GATEWAY_A',
         DATE '2026-12-09',
         TIMESTAMPTZ '2026-12-10 08:00:00+07',
         TIMESTAMPTZ '2026-12-10 07:55:00+07',
         'COMPLETE'),
        ('A','BANK_SETTLEMENT',
         DATE '2026-12-09',
         TIMESTAMPTZ '2026-12-10 08:00:00+07',
         NULL::TIMESTAMPTZ,
         'PENDING')
)
SELECT tenant_id, source_system,
       business_date, business_deadline,
       ready_at, measurement_state,
       CASE
           WHEN measurement_state <> 'COMPLETE'
               THEN 'NOT_FINAL'
           WHEN ready_at IS NULL
               THEN 'READY_TIME_UNKNOWN'
           WHEN ready_at > business_deadline
               THEN 'LATE'
           ELSE 'ON_TIME'
       END AS timeliness_state
FROM readiness;
~~~

Gateway `ON_TIME`, bank `NOT_FINAL`, không phải “bank đúng hạn vì không có late records”. Nếu bank khôi phục ngày hôm sau thì có thể **tăng current completeness**, nhưng trạng thái `on_time_at_original_deadline` vẫn không đổi. Không dùng `event_time` thay `ready_at` để làm đẹp SLA.

### 12.5. Giám sát phân bố và bất thường

Một thay đổi đột ngột của `NULL rate`, p95 row width hoặc số distinct keys có thể đáng cảnh báo dù hard gates chưa vượt. Tuy nhiên:

- **Drift alert** không tự là data error; cần kiểm cohort, seasonality, source version và expected workload.
- **Hard security/resource limit** vẫn phải chặn nếu payload quá sâu/rộng/lớn.
- So thống kê phải giữ `rule version, sample size, denominator, business calendar` và source readiness.
- Một checker outage làm “0 invalid” có thể khiến dashboard trông cải thiện giả; báo `mandatory_coverage` song song.

## 13. SQL: registry để bắt kết quả mandatory bị thiếu

### 13.1. Tập kỳ vọng phải tồn tại trước khi chạy test

~~~sql
WITH expected_rules(
    asset_id, policy_version, rule_id,
    stage, mandatory, allows_not_applicable
) AS (
    VALUES
        ('settlement','DQ-v3','SOURCE_MANIFEST',
         'RUNTIME',TRUE,FALSE),
        ('settlement','DQ-v3','KEYSET',
         'RUNTIME',TRUE,FALSE),
        ('settlement','DQ-v3','PER_KEY_AMOUNT',
         'RUNTIME',TRUE,FALSE),
        ('settlement','DQ-v3','DUPLICATE_CAPTURE',
         'RUNTIME',TRUE,FALSE),
        ('settlement','DQ-v3','OPTIONAL_TAGS',
         'RUNTIME',FALSE,TRUE)
),
observed_results(
    asset_id, policy_version, rule_id, stage,
    measurement_state, outcome
) AS (
    VALUES
        ('settlement','DQ-v3','SOURCE_MANIFEST',
         'RUNTIME','COMPLETE','PASS'),
        ('settlement','DQ-v3','KEYSET',
         'RUNTIME','COMPLETE','FAIL'),
        ('settlement','DQ-v3','PER_KEY_AMOUNT',
         'RUNTIME','CHECK_ERROR','UNKNOWN'),
        ('settlement','DQ-v3','OPTIONAL_TAGS',
         'RUNTIME','COMPLETE','PASS')
)
SELECT e.rule_id,
       COALESCE(o.measurement_state,'MISSING_RESULT')
           AS measurement_state,
       COALESCE(o.outcome,'UNKNOWN') AS outcome,
       CASE
           WHEN o.rule_id IS NULL
               THEN 'MISSING_RESULT'
           WHEN o.measurement_state <> 'COMPLETE'
               THEN 'INCOMPLETE_CHECK'
           WHEN o.outcome = 'PASS'
               THEN 'VERIFIED_PASS'
           WHEN o.outcome = 'NOT_APPLICABLE'
            AND e.allows_not_applicable
               THEN 'VERIFIED_NOT_APPLICABLE'
           ELSE 'NON_PASS'
       END AS gate_rule_state
FROM expected_rules AS e
LEFT JOIN observed_results AS o
  ON o.asset_id = e.asset_id
 AND o.policy_version = e.policy_version
 AND o.rule_id = e.rule_id
 AND o.stage = e.stage
WHERE e.mandatory = TRUE
ORDER BY e.rule_id;
~~~

Kết quả: `SOURCE_MANIFEST=PASS`, `KEYSET=NON_PASS`, `PER_KEY_AMOUNT=INCOMPLETE_CHECK`, `DUPLICATE_CAPTURE=MISSING_RESULT`. Đây là **ba lý do độc lập để chặn phát hành**. Dữ liệu không được gọi FAIL về accuracy khi checker chưa đo xong; nhưng cũng không được “mượn” SOURCE_MANIFEST PASS để bỏ qua rule thiếu.

### 13.2. Chống duplicate execution results và orphan results

Production nên áp unique key:

~~~text
(asset_id, tenant_id, business_period,
 source_snapshot_id, output_snapshot_id,
 policy_version, stage, evaluation_id, rule_id,
 rule_instance_id)
~~~

Nếu một rule có nhiều instance paths hoặc phép đo per-column, quy định **expected result count**, không chấp nhận một PASS từ một instance đại diện cho toàn bộ tập. Cần phát hiện **unexpected result rule IDs** từ policy khác, duplicate results, profile incomplete và mismatch source/output snapshot. Cùng một rule chạy lại có `evaluation_id` mới phải giữ lịch sử; không overwrite để che FAILED cũ.

### 13.3. Khi đã phát hiện một FAIL sớm

Nếu keyset comparison dừng ở missing key thứ nhất, có thể báo:

~~~text
outcome = FAIL
evidence = observed missing key
comparison_complete = false
missing_total = UNKNOWN (at least one)
gate = BLOCKED
~~~

Không dùng `missing_total=1` làm tổng cuối khi chưa quét hết keys. Một phép đo có bằng chứng FAIL vẫn đủ chặn release; full scan/incident triage có thể chạy riêng để xác định phạm vi lỗi.

## 14. Tạo test runner SQL đáng tin trong CI

### 14.1. Kết thúc script bằng assertion có exit code

Ví dụ một đoạn `psql` kiểm fixture counts:

~~~sql
DO $$
DECLARE
    receipts BIGINT;
    source_versions BIGINT;
    logical_events BIGINT;
    accepted BIGINT;
    quarantined BIGINT;
BEGIN
    SELECT
        COUNT(*),
        COUNT(DISTINCT (
            tenant_id, source_system,
            event_id, source_revision
        )),
        COUNT(DISTINCT (
            tenant_id, source_system, event_id
        ))
    INTO receipts, source_versions, logical_events
    FROM dq_ci_receipts;

    SELECT COUNT(*) INTO accepted
    FROM dq_ci_accepted;
    SELECT COUNT(*) INTO quarantined
    FROM dq_ci_quarantine;

    IF receipts <> 8
       OR source_versions <> 7
       OR logical_events <> 6
       OR accepted <> 4
       OR quarantined <> 2 THEN
        RAISE EXCEPTION
          'DQ fixture mismatch: receipts %, versions %, events %, accepted %, quarantine %',
          receipts, source_versions, logical_events,
          accepted, quarantined;
    END IF;
END
$$;
~~~

**Lưu ý:** đây chỉ là **smoke check số đếm fixture**; không thay 9.1/9.2/9.3 và mandatory registry. Với production gate, đừng viết một block chỉ kiểm `COUNT > 0` rồi cho rằng dataset đúng. Cần audit SQL test definitions/versions và expected outputs.

### 14.2. Hành vi lỗi của runner

Để tránh “job xanh giả”:

- Dùng `psql -X -v ON_ERROR_STOP=1` để script SQL error làm CLI thất bại; `-X` tránh startup file cục bộ ảnh hưởng test.
- Trong shell, không nối `|| true` vào các bước mandatory.
- Trường hợp DB không sẵn sàng hoặc migration fail là `CHECK_ERROR/INFRA_FAILURE`, **không PASS**; CI job phải dừng.
- Dùng transaction hoặc disposable test DB để các fixtures không rò giữa tests; `TEMP TABLE` chỉ tồn tại trong một session.
- Nếu test runner trả **0 tests executed**, coi là **configuration failure** thay vì “0 failures”.
- Ghi tên test/rule/policy/build, duration, error code và evidence refs; redact credentials khỏi logs.

### 14.3. Bộ thử tốt cần chứa mutation cố tình làm sai

~~~sql
-- Một mutation CÓ CHỦ Ý: giảm G100 amount,
-- tăng G102 amount cùng một lượng.
-- Aggregate sum vẫn 13.000, per-key phải FAIL.
WITH mutated_output AS (
    SELECT tenant_id, source_system, event_id,
        CASE
            WHEN event_id = 'G100' THEN amount_minor - 100
            WHEN event_id = 'G102' THEN amount_minor + 100
            ELSE amount_minor
        END AS amount_minor
    FROM dq_ci_accepted
)
SELECT
    e.event_id, e.expected_amount_minor,
    a.amount_minor AS mutated_amount_minor
FROM dq_ci_expected AS e
JOIN mutated_output AS a
  ON a.tenant_id = e.tenant_id
 AND a.source_system = e.source_system
 AND a.event_id = e.event_id
WHERE e.expected_action = 'ACCEPT'
  AND e.expected_amount_minor
      IS DISTINCT FROM a.amount_minor;
~~~

Kỳ vọng **2 mismatched rows: G100, G102**. Mutation này phải chạy trong **test-only query**, không cập nhật dữ liệu thật. Nếu suite không phát hiện, nó có thể chỉ đang kiểm tổng tiền chứ không kiểm accuracy từng payment.

## 15. Java 17+: policy engine đánh giá quality gate

Một CI hoặc release runner không nên suy diễn “không có exception” hay “không có dòng FAIL” là `PASS`. Nó cần kiểm **tất cả rules dự kiến**. Ví dụ dưới đây là một **decision engine thuần**; dữ liệu `sourceReady` và `permissionApproved` phải do tầng xác thực/manifest/governance đáng tin cung cấp, **không tin trực tiếp cờ trong payload**.

### 15.1. Model bất biến của quy tắc và kết quả

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class DataQualityGate {
    private DataQualityGate() {}

    public enum MeasureState {
        COMPLETE, PENDING, CHECK_ERROR
    }

    public enum Outcome {
        PASS, FAIL, UNKNOWN, NOT_APPLICABLE
    }

    public enum GateVerdict {
        READY,
        READY_WITH_WARNINGS,
        BLOCKED_PRIVACY,
        BLOCKED_SOURCE_NOT_READY,
        BLOCKED_CONFIRMED_FAIL,
        BLOCKED_MISSING_RESULT,
        BLOCKED_CHECK_ERROR,
        BLOCKED_PENDING,
        BLOCKED_INVALID_APPLICABILITY
    }

    public record ExpectedRule(
            String ruleId,
            boolean mandatory,
            boolean allowsNotApplicable,
            boolean criticalHardGate) {}

    public record RuleResult(
            String ruleId,
            MeasureState measurementState,
            Outcome outcome,
            boolean applicabilityVerified,
            String evidenceRef) {}

    public record GateReport(
            GateVerdict verdict,
            boolean mayPublish,
            List<String> reasons,
            int mandatoryExpected,
            int mandatoryComplete,
            int optionalWarnings) {}

    private static boolean filled(String value) {
        return value != null && !value.isBlank();
    }

    public static GateReport evaluate(
            List<ExpectedRule> policy,
            List<RuleResult> results,
            boolean sourceReadyFromVerifiedManifest,
            boolean permissionApprovedByGovernance) {

        if (policy == null || results == null) {
            throw new IllegalArgumentException(
                    "Missing policy or results");
        }

        Map<String, ExpectedRule> expected = new HashMap<>();
        int mandatoryExpected = 0;
        for (ExpectedRule rule : policy) {
            if (rule == null
                    || !filled(rule.ruleId())
                    || expected.putIfAbsent(
                        rule.ruleId(), rule) != null) {
                throw new IllegalArgumentException(
                    "Duplicate/invalid expected rule");
            }
            if (rule.criticalHardGate()
                    && !rule.mandatory()) {
                throw new IllegalArgumentException(
                    "Critical gate must be mandatory");
            }
            if (rule.mandatory()) {
                mandatoryExpected++;
            }
        }
        if (mandatoryExpected == 0) {
            throw new IllegalArgumentException(
                    "No mandatory expected rules");
        }

        Map<String, RuleResult> actual = new HashMap<>();
        for (RuleResult result : results) {
            if (result == null
                    || !filled(result.ruleId())
                    || !expected.containsKey(result.ruleId())
                    || result.measurementState() == null
                    || result.outcome() == null
                    || actual.putIfAbsent(
                        result.ruleId(), result) != null) {
                throw new IllegalArgumentException(
                    "Unknown/duplicate/invalid result");
            }
            boolean complete =
                    result.measurementState()
                        == MeasureState.COMPLETE;
            if (complete && result.outcome() == Outcome.UNKNOWN) {
                throw new IllegalArgumentException(
                    "COMPLETE with UNKNOWN outcome");
            }
            if (!complete
                    && result.outcome() != Outcome.UNKNOWN) {
                throw new IllegalArgumentException(
                    "Incomplete measurement with final outcome");
            }
        }

        List<String> reasons = new ArrayList<>();
        int mandatoryComplete = 0;
        int optionalWarnings = 0;
        boolean confirmedFail = false;
        boolean missing = false;
        boolean checkError = false;
        boolean pending = false;
        boolean invalidApplicability = false;

        for (ExpectedRule rule : policy) {
            RuleResult result = actual.get(rule.ruleId());
            if (result == null) {
                reasons.add(rule.ruleId() + ":MISSING_RESULT");
                if (rule.mandatory()) {
                    missing = true;
                } else {
                    optionalWarnings++;
                }
                continue;
            }

            switch (result.measurementState()) {
                case PENDING -> {
                    reasons.add(rule.ruleId() + ":PENDING");
                    if (rule.mandatory()) {
                        pending = true;
                    } else {
                        optionalWarnings++;
                    }
                    continue;
                }
                case CHECK_ERROR -> {
                    reasons.add(rule.ruleId() + ":CHECK_ERROR");
                    if (rule.mandatory()) {
                        checkError = true;
                    } else {
                        optionalWarnings++;
                    }
                    continue;
                }
                case COMPLETE -> {
                    // Tiếp tục xử lý outcome bên dưới.
                }
            }

            if (rule.mandatory()) {
                mandatoryComplete++;
            }

            switch (result.outcome()) {
                case PASS -> {
                    // Không tạo finding.
                }
                case FAIL -> {
                    reasons.add(rule.ruleId() + ":CONFIRMED_FAIL");
                    if (rule.mandatory() || rule.criticalHardGate()) {
                        confirmedFail = true;
                    } else {
                        optionalWarnings++;
                    }
                }
                case NOT_APPLICABLE -> {
                    if (!rule.allowsNotApplicable()
                            || !result.applicabilityVerified()) {
                        reasons.add(
                            rule.ruleId() + ":INVALID_NA");
                        if (rule.mandatory()) {
                            invalidApplicability = true;
                        } else {
                            optionalWarnings++;
                        }
                    }
                }
                case UNKNOWN -> throw new IllegalStateException(
                    "Validated UNKNOWN should not reach here");
            }
        }

        if (!sourceReadyFromVerifiedManifest) {
            reasons.add("SOURCE_MANIFEST_NOT_READY");
        }
        if (!permissionApprovedByGovernance) {
            reasons.add("GOVERNANCE_PERMISSION_NOT_APPROVED");
        }

        Collections.sort(reasons);
        GateVerdict verdict;
        if (!permissionApprovedByGovernance) {
            verdict = GateVerdict.BLOCKED_PRIVACY;
        } else if (!sourceReadyFromVerifiedManifest) {
            verdict = GateVerdict.BLOCKED_SOURCE_NOT_READY;
        } else if (confirmedFail) {
            verdict = GateVerdict.BLOCKED_CONFIRMED_FAIL;
        } else if (invalidApplicability) {
            verdict = GateVerdict.BLOCKED_INVALID_APPLICABILITY;
        } else if (missing) {
            verdict = GateVerdict.BLOCKED_MISSING_RESULT;
        } else if (checkError) {
            verdict = GateVerdict.BLOCKED_CHECK_ERROR;
        } else if (pending) {
            verdict = GateVerdict.BLOCKED_PENDING;
        } else if (optionalWarnings > 0) {
            verdict = GateVerdict.READY_WITH_WARNINGS;
        } else {
            verdict = GateVerdict.READY;
        }

        boolean publishable =
                verdict == GateVerdict.READY
                || verdict == GateVerdict.READY_WITH_WARNINGS;
        return new GateReport(
                verdict, publishable,
                List.copyOf(reasons),
                mandatoryExpected, mandatoryComplete,
                optionalWarnings);
    }
}
~~~

### 15.2. Tính chất của engine

1. **No missing rule → PASS:** phải có registry kỳ vọng. Không có mandatory rules là lỗi policy.
2. **Duplicate results là lỗi:** cùng rule ID xuất hiện hai lần mà không có instance key rõ là conflict, không chọn last result.
3. **Outcome và measurement state tương thích:** `CHECK_ERROR` phải `UNKNOWN`; một `COMPLETE/UNKNOWN` vô nghĩa.
4. **Rule FAIL confirmed** khác `CHECK_ERROR` hoặc `PENDING`.
5. **NOT_APPLICABLE** chỉ hợp lệ nếu rule cho phép và applicability đã được xác minh.
6. **Optional FAIL** có thể cho `READY_WITH_WARNINGS` theo policy; không áp cho critical mandatory rules.
7. **Nguồn và quyền** là gates độc lập; tất cả DQ rules PASS vẫn không đủ để publish khi source chưa có manifest hoặc dữ liệu bị suppression.
8. **Deterministic reasons:** lý do được sắp xếp để test/log không phụ thuộc thứ tự trả kết quả.
9. **Không chứa raw PII:** reason strings dùng rule IDs/code, evidence refs phải được bảo vệ ở tầng tích hợp.
10. **Không thực thi publish:** method chỉ quyết định; caller còn phải kiểm scope version, idempotent promotion, quyền và audit.

**Giới hạn cố ý:** code này chỉ mô hình một result cho mỗi rule ID. Với `items[*]` hoặc kiểm theo từng tenant/partition, cần `ruleInstanceId` và registry expected instances/count, không dùng một PASS của một instance đại diện mọi instances. Engine cũng không tự chứng minh source manifest đã xác thực; boolean chỉ do hệ thống governance cung cấp.

### 15.3. Một test run bằng Java không phụ thuộc thư viện ngoài

~~~java
import java.util.List;

public final class DataQualityGateDemo {
    private DataQualityGateDemo() {}

    private static void require(
            boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        var policy = List.of(
            new DataQualityGate.ExpectedRule(
                "SOURCE_MANIFEST",true,false,true),
            new DataQualityGate.ExpectedRule(
                "KEYSET",true,false,true),
            new DataQualityGate.ExpectedRule(
                "PER_KEY_AMOUNT",true,false,true),
            new DataQualityGate.ExpectedRule(
                "DUPLICATE_CAPTURE",true,false,true),
            new DataQualityGate.ExpectedRule(
                "OPTIONAL_TAGS",false,true,false)
        );

        var results = List.of(
            new DataQualityGate.RuleResult(
                "SOURCE_MANIFEST",
                DataQualityGate.MeasureState.COMPLETE,
                DataQualityGate.Outcome.PASS,
                true,"secure-ref:manifest"),
            new DataQualityGate.RuleResult(
                "KEYSET",
                DataQualityGate.MeasureState.COMPLETE,
                DataQualityGate.Outcome.FAIL,
                true,"secure-ref:keyset-diff"),
            new DataQualityGate.RuleResult(
                "PER_KEY_AMOUNT",
                DataQualityGate.MeasureState.CHECK_ERROR,
                DataQualityGate.Outcome.UNKNOWN,
                false,"secure-ref:checker-outage"),
            new DataQualityGate.RuleResult(
                "OPTIONAL_TAGS",
                DataQualityGate.MeasureState.COMPLETE,
                DataQualityGate.Outcome.PASS,
                true,"secure-ref:tag-summary")
        );

        var blocked = DataQualityGate.evaluate(
                policy, results, true, true);
        require(!blocked.mayPublish(),
                "Snapshot with missing/failed rules published");
        require(blocked.verdict()
                == DataQualityGate.GateVerdict
                   .BLOCKED_CONFIRMED_FAIL,
                "Confirmed FAIL must block");
        require(blocked.reasons().contains(
                "DUPLICATE_CAPTURE:MISSING_RESULT"),
                "Missing rule was ignored");
        require(blocked.reasons().contains(
                "PER_KEY_AMOUNT:CHECK_ERROR"),
                "Checker outage was hidden");
        require(blocked.mandatoryExpected() == 4,
                "Wrong expected mandatory count");

        var good = List.of(
            new DataQualityGate.RuleResult(
                "SOURCE_MANIFEST",
                DataQualityGate.MeasureState.COMPLETE,
                DataQualityGate.Outcome.PASS,true,"ref"),
            new DataQualityGate.RuleResult(
                "KEYSET",
                DataQualityGate.MeasureState.COMPLETE,
                DataQualityGate.Outcome.PASS,true,"ref"),
            new DataQualityGate.RuleResult(
                "PER_KEY_AMOUNT",
                DataQualityGate.MeasureState.COMPLETE,
                DataQualityGate.Outcome.PASS,true,"ref"),
            new DataQualityGate.RuleResult(
                "DUPLICATE_CAPTURE",
                DataQualityGate.MeasureState.COMPLETE,
                DataQualityGate.Outcome.PASS,true,"ref"),
            new DataQualityGate.RuleResult(
                "OPTIONAL_TAGS",
                DataQualityGate.MeasureState.COMPLETE,
                DataQualityGate.Outcome.PASS,true,"ref")
        );

        var noPermission = DataQualityGate.evaluate(
                policy, good, true, false);
        require(!noPermission.mayPublish(),
                "Governance denial was ignored");
        require(noPermission.verdict()
                == DataQualityGate.GateVerdict.BLOCKED_PRIVACY,
                "Wrong privacy gate verdict");

        var ready = DataQualityGate.evaluate(
                policy, good, true, true);
        require(ready.mayPublish(),
                "Fully verified fixture should be ready");

        System.out.println(
                "DQ fixture and policy gate checks PASS");
    }
}
~~~

Đây là cách gọi minh họa cho hai lớp Java cùng package. Trong project thật, dùng JUnit/TestNG hoặc build test framework phù hợp, bảo đảm **0 tests discovered là thất bại**, không bỏ qua test vì tên sai hoặc runner cấu hình thiếu. Mã đã minh họa logic nhưng **chưa được chạy/biên dịch trên máy học viên** trong bài viết này.

## 16. Java 17+: property, metamorphic và dữ liệu không đo được

### 16.1. Tính bất biến của exact retry

Một event `G100/rev1` đến lần nữa ở receipt `r9` không được làm tăng số payment current. Đặt oracle trên **business projection**, không trên raw receipt count:

~~~text
Base input:
  receipts = 8
  current logical events = 6
  accepted = 4
  quarantine = 2

Mutated input:
  add exact retry receipt r9 of G100/rev1

Expected:
  receipts = 9
  current logical events = 6
  accepted = 4
  quarantine = 2
  financial effects = unchanged
~~~

Một property-based generator cần source keys/revisions/fingerprints hợp lệ, deterministic seed, và **shrinking** để rút nhỏ counterexample khi FAIL. Đừng dùng Java `HashMap` iteration order làm business order nếu contract không quy định ordering.

### 16.2. Không tạo oracle vòng tròn

Một test sai:

~~~java
// PHẢN VÍ DỤ: expected và actual đều từ cùng hàm.
var actual = transform(input);
var expected = transform(input);
if (!actual.equals(expected)) {
    throw new AssertionError("Impossible comparison");
}
~~~

Hai phía dùng **cùng lỗi** nên test gần như vô dụng. Dùng golden input/output fixture đã được business owner xác minh hoặc reference calculation độc lập; metamorphic tests bổ sung nhưng không thay source reconciliation thật.

### 16.3. Biến Java test failure thành process failure

~~~java
public final class RequireNoDqFailures {
    private RequireNoDqFailures() {}

    public static void requirePublishable(
            DataQualityGate.GateReport report) {
        if (report == null || !report.mayPublish()) {
            throw new IllegalStateException(
                    "DQ_RELEASE_BLOCKED:"
                    + (report == null
                       ? "NO_RESULT"
                       : report.verdict().name()));
        }
    }
}
~~~

Trong CI test code, exception/assertion fail phải được test runner dịch thành **exit status không 0**. Tránh catch exception rồi chỉ `System.out.println` và return 0. Tuy nhiên đối với production runtime, **không dùng `System.exit` trong Kafka consumer** để xử lý mọi DQ FAIL; nên trả typed gate verdict, lưu durable evidence/case, rồi pause promotion hoặc route quarantine theo protocol.

### 16.4. Vì sao `CHECK_ERROR` không được retry vô hạn?

- Mỗi checker cần **timeout, bounded retry, backoff và circuit breaker**.
- Sau retry budget, trạng thái vẫn `CHECK_ERROR` và cần owner/escalation; không tự chuyển PASS.
- Một validator lỗi hạ tầng không làm tăng confirmed invalid rate, nhưng **giảm mandatory verification coverage**.
- Khi khôi phục, tạo `evaluation_id` mới và lưu historical CHECK_ERROR, không overwrite audit.
- Nếu checker dùng authoritative source, cần pin **reference snapshot**; retry sau khi reference cập nhật có thể cần kiểm lại toàn bộ context.

## 17. Workflow GitHub Actions minh họa cho PR/CI

Ví dụ này giả định dự án đã có `pom.xml` chạy unit tests Java và một file SQL fixture test được đưa vào repository bởi nhóm dự án, chẳng hạn `src/test/sql/dq-fixture.sql`. **Bài học này không tạo file ấy**; đường dẫn là cấu trúc minh họa cần điều chỉnh. Các action tags, image versions và dependency permissions phải được kiểm theo chính sách supply-chain tại thời điểm áp dụng (production thường pin commit SHA thay vì chỉ major tag).

### 17.1. Mẫu CI có PostgreSQL service

~~~yaml
name: data-quality-ci

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  java-unit:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: maven
      - name: Compile and run Java tests
        run: mvn -B --no-transfer-progress verify

  postgres-dq-integration:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    services:
      postgres:
        image: postgres:16
        env:
          POSTGRES_DB: dq_ci
          POSTGRES_USER: dq_ci
          POSTGRES_PASSWORD: test-only-ephemeral
        ports:
          - 5432:5432
        options: >-
          --health-cmd "pg_isready -U dq_ci -d dq_ci"
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
    steps:
      - uses: actions/checkout@v4
      - name: Install PostgreSQL client
        run: |
          sudo apt-get update
          sudo apt-get install -y postgresql-client
      - name: Run SQL fixture and assertions
        env:
          PGHOST: 127.0.0.1
          PGPORT: '5432'
          PGDATABASE: dq_ci
          PGUSER: dq_ci
          PGPASSWORD: test-only-ephemeral
        run: |
          psql -X -v ON_ERROR_STOP=1 \
            --single-transaction \
            -f src/test/sql/dq-fixture.sql

  ci-quality-gate:
    needs: [java-unit, postgres-dq-integration]
    if: ${{ always() }}
    runs-on: ubuntu-latest
    steps:
      - name: Fail when a mandatory job failed or skipped
        env:
          JAVA_RESULT: ${{ needs.java-unit.result }}
          SQL_RESULT: ${{ needs.postgres-dq-integration.result }}
        run: |
          test "$JAVA_RESULT" = success
          test "$SQL_RESULT" = success
~~~

**Điều kiện để ví dụ thực sự hữu ích:**

1. `mvn verify` phải có **JUnit/TestNG runner** đúng cấu hình, bắt test failure và **fail nếu 0 tests** theo policy; có file Java chứa test thật, không chỉ một `main` chưa được gọi.
2. File `dq-fixture.sql` phải bao gồm **fixture setup, chạy transformation under test và SQL assertions**; nếu chỉ INSERT hai bảng expected/actual giống nhau, nó không chứng minh transformation thật.
3. `PGPASSWORD` ở đây **chỉ là credential cố định cho PostgreSQL service ephemeral của CI**, tuyệt đối không sao chép cách này với production DB.
4. `psql -v ON_ERROR_STOP=1` báo statement errors; phải có `RAISE EXCEPTION`/assertion khi DQ vi phạm, không chỉ SELECT rows.
5. CI runner phải bị cô lập khỏi network/credentials production; đặc biệt không cấp quyền đọc PII thật cho forked PR.
6. `ci-quality-gate` kiểm **cả hai jobs success**, kể cả khi một job bị skip/cancel. Branch protection phải yêu cầu check tương ứng, không chỉ có workflow định nghĩa.
7. Timeout/infra outage khiến job thất bại; trong DQ semantics, đó là **CHECK_ERROR/INCOMPLETE**, không phải “0 defect”.
8. Cần thêm dependency scanning, signed artifacts, cache integrity và least-privilege permissions theo tổ chức trước production.

**Mẫu trên là CI-only.** Nó không publish dữ liệu production và không được dùng `push main` như lệnh tự động phát hành snapshot chưa kiểm runtime.

### 17.2. Nếu tổ chức dùng GitLab/Jenkins/Azure DevOps

Ý tưởng tương đương:

~~~text
stages:
  compile_unit
  schema_contract
  sql_integration
  security_policy
  immutable_build
  staging_shadow
  runtime_snapshot_dq
  governed_release
  postpublish_monitor

must_have:
  mandatory job failure propagates to pipeline failure
  skipped mandatory job is not a PASS
  expected rule manifest is versioned
  release job consumes only signed DQ attestation
  release authorization and environment permissions enforced
~~~

Không phụ thuộc tên nền tảng: **một release gate phải xác nhận test executions có thật, đủ phạm vi, đúng artifact/snapshot/policy và không bị bypass**.

### 17.3. JUnit 5 giúp `mvn verify` thật sự phát hiện lỗi

`main` trong ví dụ Java ở phần 15.3 **không tự được JUnit chạy** nếu build chưa khai báo test discovery. Mẫu lớp dưới dùng JUnit Jupiter và tên file `DataQualityGateTest.java` theo quy ước phổ biến của Maven Surefire (đường dẫn test source phù hợp package).

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

public final class DataQualityGateTest {
    private static final DataQualityGate.ExpectedRule
            MANDATORY_KEYSET =
                new DataQualityGate.ExpectedRule(
                    "KEYSET",true,false,true);

    @Test
    void missingMandatoryRuleMustBlock() {
        var report = DataQualityGate.evaluate(
                List.of(MANDATORY_KEYSET),
                List.of(), true, true);
        assertFalse(report.mayPublish());
        assertEquals(
                DataQualityGate.GateVerdict
                    .BLOCKED_MISSING_RESULT,
                report.verdict());
        assertTrue(report.reasons().contains(
                "KEYSET:MISSING_RESULT"));
    }

    @Test
    void checkErrorMustNotBecomePass() {
        var report = DataQualityGate.evaluate(
                List.of(MANDATORY_KEYSET),
                List.of(new DataQualityGate.RuleResult(
                    "KEYSET",
                    DataQualityGate.MeasureState.CHECK_ERROR,
                    DataQualityGate.Outcome.UNKNOWN,
                    false, "secure-ref:checker-outage")),
                true, true);
        assertFalse(report.mayPublish());
        assertEquals(
                DataQualityGate.GateVerdict
                    .BLOCKED_CHECK_ERROR,
                report.verdict());
    }

    @Test
    void allPassStillNeedsPrivacyPermission() {
        var report = DataQualityGate.evaluate(
                List.of(MANDATORY_KEYSET),
                List.of(new DataQualityGate.RuleResult(
                    "KEYSET",
                    DataQualityGate.MeasureState.COMPLETE,
                    DataQualityGate.Outcome.PASS,
                    true, "secure-ref:verified-keys")),
                true, false);
        assertFalse(report.mayPublish());
        assertEquals(
                DataQualityGate.GateVerdict.BLOCKED_PRIVACY,
                report.verdict());
    }

    @Test
    void duplicateResultsAreInvalidConfiguration() {
        var pass = new DataQualityGate.RuleResult(
                "KEYSET",
                DataQualityGate.MeasureState.COMPLETE,
                DataQualityGate.Outcome.PASS,
                true,"secure-ref:keys");
        assertThrows(IllegalArgumentException.class, () ->
                DataQualityGate.evaluate(
                    List.of(MANDATORY_KEYSET),
                    List.of(pass, pass), true, true));
    }
}
~~~

Các imports của `DataQualityGate` và test class phải được đặt đúng package. Để chạy được, `pom.xml` của dự án cần cấu hình **JUnit Jupiter test dependency và Maven Surefire version tương thích**; ví dụ phần cấu hình plugin (mang tính minh họa):

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-surefire-plugin</artifactId>
  <version>3.2.5</version>
  <configuration>
    <failIfNoTests>true</failIfNoTests>
  </configuration>
</plugin>
~~~

**Cần thêm JUnit Jupiter vào test dependencies** và khóa phiên bản phụ thuộc phù hợp; bản plugin trong ví dụ không phải khẳng định phiên bản mới nhất. Với một multi-module Maven project, kiểm tên test, include patterns và tên module; đừng giả sử `mvn verify` chạy bộ test chỉ vì class đã tồn tại. Kiểm CI report tổng `testsRun>0` và các test case bắt buộc có trong suite. Mẫu này **không tự biên dịch/chạy trên dự án người học** nếu chưa cấu hình dependencies.

## 18. CD không được dùng một “quality green” lỗi thời

### 18.1. Immutable artifact và bằng chứng cùng phiên bản

Trong một đợt phát hành dữ liệu, cần gắn định danh:

~~~text
code_commit_sha
build_artifact_digest
container_image_digest
schema_version
transformation_version
rule_registry_digest / policy_version
source_manifest_id / input_snapshot_id
reference_snapshot_id
output_snapshot_id
evaluation_id / verification_as_of
test_suite_digest / completed_mandatory_rule_count
governance_authorization_id
dataset_release_id / published_at
~~~

**Không** cho job triển khai code build A dùng kết quả test của build B. Cũng không dùng kết quả DQ của `output_snapshot=S1` để publish `S2` chỉ vì cùng bảng và ngày nghiệp vụ. Quality attestation phải ràng buộc **chính xác artifact, data snapshot, policy, source/reference scope và evaluation window**.

### 18.2. Mẫu quyết định promotion theo từng environment

| Mốc | Kiểm soát bắt buộc | Nếu thất bại |
| --- | --- | --- |
| PR | Build, unit tests, policy lint, schema/SQL fixtures. | Không merge. |
| Main merge/build | Artifact digest, dependency/security provenance. | Không tạo release candidate. |
| Dev/staging deploy | Migration, compatibility và pipeline health. | Không sang canary. |
| Shadow-run | So expected business projection, keyset/amount, fanout. | Không promote. |
| Runtime data DQ | Source manifests, mandatory evaluations, hard gates. | Giữ staging snapshot. |
| Governance approval | Permission/privacy, change approval, critical incident status. | Không publish. |
| Atomic data publish | New snapshot active pointer theo preconditions. | Giữ last-known-good pointer. |
| Postpublish | Monitors, lineage, SLA, late correction/retractions. | Incident/rollback/restatement. |

### 18.3. Atomic publish bằng versioned pointer

Thay vì cập nhật từng bảng serving trong khi consumers đang đọc, có thể:

1. Ghi output vào **immutable candidate snapshot** có `candidate_id`.
2. Chốt manifest nguồn và reference versions, hoàn tất mandatory rules.
3. Ghi **release attestation** đủ evidence/permission (không chỉ một status string do job tự đặt).
4. Dùng database transaction/CAS có điều kiện để cập nhật `active_snapshot_id` từ previous sang candidate.
5. Khi CAS fail vì một phiên publish khác đã tiến lên, **revalidate hoặc retry có kiểm soát**; không overwrite bằng snapshot cũ.

Trong PostgreSQL (cấu trúc minh họa, cần migration và quyền riêng):

~~~sql
CREATE TABLE IF NOT EXISTS dq_active_snapshots (
    asset_id TEXT PRIMARY KEY,
    active_snapshot_id TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);

-- Publish transaction do service được phân quyền gọi;
-- candidate attestation phải được kiểm độc lập trước.
BEGIN;

UPDATE dq_active_snapshots
SET active_snapshot_id = 'candidate-S2',
    updated_at = clock_timestamp()
WHERE asset_id = 'settlement_daily'
  AND active_snapshot_id = 'last-good-S1';

-- Caller PHẢI xác nhận affected row count = 1;
-- nếu 0 thì ROLLBACK/recheck, không giả publish OK.
COMMIT;
~~~

**Đây là primitive CAS minh họa chứ chưa là production release procedure.** Truy vấn không tự xác minh attestation, snapshot freshness hay quyền; transaction/caller phải thực hiện các checks trong cùng giao thức an toàn, khóa/version fencing và kiểm số rows thực cập nhật. Ngoài PostgreSQL, object stores/table formats có cơ chế atomic commit/manifest riêng: đừng hứa atomicity liên hệ thống nếu chưa có protocol.

### 18.4. Một quality attestation không thể tự ký cho chính nó

Ví dụ bản ghi verification:

~~~json
{
  "assetId": "settlement_daily",
  "candidateSnapshotId": "candidate-S2",
  "artifactDigest": "sha256:example-build-digest",
  "policyVersion": "DQ-v3",
  "sourceManifestIds": [
    "gateway-manifest-09",
    "bank-manifest-09"
  ],
  "mandatoryExpected": 8,
  "mandatoryComplete": 8,
  "mandatoryPassed": 8,
  "hardGateFailures": 0,
  "sourceReady": true,
  "permissionApproved": true,
  "verifiedAt": "2026-12-10T03:00:00Z",
  "evidenceRef": "secure-ref:dq/verification/S2"
}
~~~

**Giả định minh họa:** các cờ `true` ở đây chỉ được xem là có giá trị khi service **trusted** đã xác thực từng thành phần, quyền ký, freshness và chống replay. Không tin file JSON tự khai trong repository hoặc một `pull_request` chưa được phê duyệt để quyết định publish production.

### 18.5. Vì sao không “copy một file green.json” sang production?

Vì có thể bị:

- **TOCTOU:** source/reference/snapshot thay đổi giữa test và publish.
- **Stale policy:** test dùng `DQ-v2`, release yêu cầu `DQ-v3`.
- **Wrong artifact:** image tag `latest` đã trỏ sang build khác.
- **Skipped rule:** `mandatoryExpected` đã bị giảm không có phê duyệt.
- **False attestation:** một job không đáng tin viết `status=PASS` nhưng không đo data.
- **Cross-tenant scope mismatch:** test tenant A nhưng publish tenant B.
- **Privilege bypass:** developer hoặc CI token có quyền sửa `active_snapshot_id` trực tiếp.

Giải pháp: **immutable digest, verified evaluation manifest, controlled release identity, read-only verification inputs, scoped authorization và atomic promotion**. Nếu cần thay đổi policy exceptions, có approval/version/expiry và audit, không sửa evidence lịch sử.

## 19. Schema migration và hợp đồng dữ liệu trong CD

### 19.1. Migration thành công không có nghĩa consumer an toàn

Một thay đổi schema:

~~~text
BEFORE:
  payments.amount_minor BIGINT NOT NULL
  payments.currency CHAR(3) NOT NULL

AFTER:
  payments.amount_decimal NUMERIC(18,2)
  payments.currency nullable
~~~

DDL có thể thành công, nhưng consumer cũ đang đọc `amount_minor` có thể hỏng; data-quality validator mới chỉ kiểm `amount_decimal IS NOT NULL` có thể bỏ qua conversion/rate chính xác. Cần **contract compatibility và semantic migration** riêng.

Đánh giá tối thiểu:

- **Backward compatibility:** code mới đọc được data cũ không?
- **Forward compatibility:** code cũ đọc được data mới trong giai đoạn rollout không?
- **Nullability/domain:** field mới có cho phép NULL không, và có trái contract nghiệp vụ không?
- **Semantics:** amount chuyển từ minor units sang decimal major units có **đổi đơn vị**, dù datatype vẫn là numeric.
- **Keys:** business IDs, tenant/source namespace và revision semantics có đổi không?
- **Temporal correctness:** event-time/business-date và timezone có đổi cách tính không?
- **Reference snapshots:** mapping mã tiền, status hoặc category có version mới không?
- **Data lineage/consumer contracts:** view, API, dashboard và máy tính toán downstream chịu ảnh hưởng gì?

### 19.2. Mẫu expand–migrate–contract

Với hệ thống cần rolling deploy:

1. **Expand:** thêm field/table/schema mới tương thích, không xóa ngay field cũ đang dùng.
2. **Dual-read/dual-write có kiểm soát** nếu cần; tránh bảo đảm hai writers atomic nếu không có protocol.
3. **Backfill có source snapshot/version**, đo missing/extra keys, lượng data đã chuyển và per-key equivalence.
4. **Shadow comparison:** consumers mới và cũ trên cùng scope tạo kết quả business tương đương hoặc có differences được phê duyệt.
5. **Canary:** kiểm observation và performance trước tăng phạm vi.
6. **Contract:** bỏ field cũ chỉ khi mọi consumer liên quan đã nâng cấp và quyền/retention cho phép.

Không coi `SELECT COUNT(*)` của bảng mới bằng bảng cũ là đủ. Một payment amount chuyển sai đơn vị vẫn có thể giữ đúng số dòng.

### 19.3. Kiểm đổi đơn vị: minor units và decimal

Giả sử VND source dùng amount_minor và target lưu `amount_decimal` theo một contract mới. Nếu conversion chỉ là chia 100 thì phải **chắc chắn** “minor” ở hệ thống nguồn thực sự tương ứng 1/100 VND — điều này **không phổ quát** giữa các hệ thống tiền tệ. Quy tắc cần xuất phát từ **currency exponent/contract** được duyệt theo từng currency, không áp `/100` bừa cho VND/USD.

Để thử:

~~~text
source_key = A/PAYMENT_GATEWAY_A/G100
source_amount_minor = 10000
source_currency = VND
source_minor_unit_policy = currency-source-contract-v3
target_amount = convert(source, versioned-unit-policy)

assert target_amount == independent_expected_amount
assert target_currency == VND
assert target_units and rounding mode match policy
~~~

Một `CAST` hoặc `ROUND` hợp lệ về SQL chưa chứng minh financial accuracy. Dữ liệu sai unit phải bị **FAIL/QUARANTINE**, không thay bằng tolerance lớn để bỏ qua.

### 19.4. Database constraint giúp gì và không giúp gì?

Constraints như `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY` bảo vệ nhiều lỗi trong transaction scope; nhưng:

- Không chắc nguồn **đã gửi đủ** những rows phải có.
- Không tự biết business revision hiện hành từ external source.
- Một FK đúng trên customer row **không chứng minh valid-time đúng** nếu join sai thời điểm.
- Một unique key theo `(event_id)` có thể gộp nhầm hai tenants nếu thiếu namespace.
- Một constraint chạy sau transform không phát hiện record bị filter/drop trước đó.

Vì vậy đặt **database constraints + reconciliation + source manifest + workflow gates** cùng nhau.

## 20. Shadow-run, canary và rollout an toàn

### 20.1. Shadow-run kiểm hai phiên bản trên cùng phạm vi

Ví dụ pipeline `transform-v1` đang phục vụ, `transform-v2` chạy thử:

~~~text
input_snapshot = S1
reference_snapshot = R1
policy_version = DQ-v3

active_v1 = T_v1(S1, R1)
shadow_v2 = T_v2(S1, R1)

compare:
  logical event keyset
  selected revisions
  per-key values and currency
  accepted/quarantine decision partition
  aggregate totals by business period
  timeliness as-of
  performance/resource metrics
~~~

Nếu v2 thay đổi **có chủ đích** (ví dụ phát hiện thêm dữ liệu invalid), expected differences phải được mô tả và phê duyệt, không buộc mọi output bitwise giống v1. Dùng **independent oracle** để tránh hai phiên bản cùng có lỗi nhưng kết quả bằng nhau.

### 20.2. Canary theo tenant/source/partition

Một rollout an toàn có thể bắt đầu với nhóm tenant/nguồn ít rủi ro hoặc subset được phê duyệt:

| Giai đoạn | Scope minh họa | Gate trước mở rộng |
| --- | --- | --- |
| Shadow | Không publish, một snapshot cố định. | Keyset, amount, quarantine deltas và performance. |
| Canary 1 | 1% eligible low-risk sources. | Mandatory coverage, no critical findings, operational health. |
| Canary 2 | 10% eligible sources. | Reconciliation theo group, no hotspot/backpressure. |
| Wider rollout | 50% scope. | DQ/performance/late-event gates, incident-free window. |
| Full release | Phạm vi được phê duyệt. | Tất cả gating conditions và governance approval. |

**Tỷ lệ 1/10/50 chỉ là ví dụ**. Không dùng `1% canary PASS` làm bằng chứng các cohorts chưa chạy đã đạt quality; phải kiểm gate theo từng tenant/source/asset khi phạm vi mở rộng. Với nghiệp vụ tài chính, canary cần tránh kích hoạt side effects hai lần vì cả v1 và v2 cùng chạy.

### 20.3. Shadow-run không nên gọi external business API

Nếu transformation có phát lệnh capture/refund/email:

- Shadow output dùng **stub/no-op sink** hoặc isolate sink với namespace riêng.
- Không dùng provider idempotency token production của v1 trong shadow theo cách làm đổi trạng thái thực.
- Đối soát **effect ledger** sau canary thật, không suy side effects bằng bảng dữ liệu chỉ đọc.
- Nếu provider trả timeout sau effect, lưu `UNKNOWN_EFFECT` và reconcile; **không thử token mới** để “chạy test lại”.
- Reviewer/approver cần quyền rõ khi cho phép một canary có tác động thực.

### 20.4. Hai thay đổi đồng thời có thể gây false mismatch

Nếu v2 code chạy trên input snapshot S2 còn v1 trên S1, chênh lệch có thể do **new data**, không phải code. Nếu policy đổi từ DQ-v2 sang DQ-v3 đồng thời, tỷ lệ invalid có thể đổi chỉ do threshold.

Để phân tích:

~~~text
code effect:
  compare T_v1(S1, P1) vs T_v2(S1, P1)

source/data effect:
  compare T_v2(S1, P1) vs T_v2(S2, P1)

policy effect:
  compare T_v2(S2, P1) vs T_v2(S2, P2)
~~~

Không trình bày một chênh lệch duy nhất là “regression do deploy” nếu ba yếu tố đã đổi cùng lúc.

### 20.5. Canary gate phải kiểm cả measurement coverage

Nếu validator outage khiến số confirmed invalid giảm từ 100 xuống 0, dashboard có thể báo đẹp hơn. Bảng canary nên giữ:

~~~text
expected_rules
completed_rule_evaluations
check_errors / missing_results / pending
observed_invalid_events
eligible_current_events
source_manifest_coverage
critical_incidents
data_usable_by_deadline
~~~

**Không tăng rollout khi thiếu mandatory verification**, kể cả error-rate trông thấp.

## 21. Rollback, forward-fix và restatement

### 21.1. Có ít nhất ba thứ khác nhau để “rollback”

| Loại rollback | Điều được đổi | Cần thận trọng |
| --- | --- | --- |
| **Code rollback** | Quay về build ứng dụng trước. | Code cũ có thể không hiểu schema/data mới. |
| **Data snapshot rollback** | Active pointer quay về last-known-good dataset version. | Không tự hoàn tác external effects đã chạy. |
| **Business correction/restatement** | Phát hành snapshot mới sửa số liệu lịch sử. | Phải giữ as-of/provenance và SLA lịch sử. |

Đừng dùng `DELETE FROM curated WHERE bad` như giải pháp tự động duy nhất: có thể xóa data phục vụ mà không còn cách truy tìm sự kiện gốc, làm metrics cải thiện giả.

### 21.2. Khi checker lỗi nhưng code không lỗi

Ví dụ ledger validator `CHECK_ERROR`:

~~~text
CI build           = PASS
deployed service   = HEALTHY
staging snapshot   = READY_FOR_CHECKS
ledger validation  = CHECK_ERROR
publish gate       = HOLD
active snapshot    = previous known-good
runbook            = retry bounded, alert owner
~~~

**Không nhất thiết rollback code.** Quay lại build cũ không chữa được ledger service đang outage; đôi khi còn làm schema mismatch. Đường xử lý là khôi phục checker, kiểm source/reference version, revalidate candidate rồi promote nếu đủ conditions.

### 21.3. Khi code mới tạo sai hàng loạt

Ví dụ transform-v2 `JOIN` thiếu tenant key và tạo fanout:

1. **Dừng promotion và giữ candidate bất biến** để điều tra.
2. Kiểm consumer có đọc candidate chưa; nếu chưa publish, có thể xóa candidate theo retention policy sau khi giữ evidence.
3. Nếu đã publish, **đóng băng publication**, thông báo incident và đánh giá impact.
4. Chọn rollback pointer về last-known-good hoặc publish **corrected v3** tùy downstream/compatibility.
5. Chạy **keyset, duplicate, per-key totals, referential và privacy tests** trên version sửa.
6. Không tự hoàn tác money/email effects bằng data pointer; cần business ledger/provider reconciliation.
7. Ghi incident, affected snapshots, window, owner, change diff, approval và timeline.

### 21.4. Backfill không xóa timeliness breach lịch sử

Giả sử bank source hoàn thành lúc 10:00 trong khi deadline là 08:00:

~~~text
business_deadline       = 2026-12-10T08:00+07:00
ready_at_original       = UNKNOWN/NOT_READY
backfill_ready_at       = 2026-12-10T10:00+07:00
current_keyset_complete = true after backfill
on_time_at_deadline     = false
~~~

**Completeness của snapshot mới** có thể 100%; **timeliness của deadline gốc** vẫn FAIL. Data product phải thể hiện cả “hiện nay đủ” và “đã trễ”, không sửa lại `ready_at` thành `event_time` để che SLA.

### 21.5. Migration rollback phải được luyện tập

Một schema đã thay đổi không phải luôn dễ đảo ngược: dữ liệu bị truncate/lossy cast, consumer đã viết vào cột mới, hoặc replication slots/CDC đã tiến trạng thái. Trước merge nên kiểm:

- Forward migration với source fixture cũ/mới.
- Rollback feasibility (nếu không thể, có **forward fix plan**).
- Backward/forward read compatibility.
- State/version fencing khi rolling deploy.
- Recovery time, restore/source replay windows, retention và access.
- “Không mất/nhân business operation” sau recovery.

## 22. Streaming và batch gates không giống nhau

### 22.1. Batch: đóng phạm vi rồi đối soát

Một batch thường có `business_date`, file/manifest, expected sources, deadline và source snapshot. Gate có thể chạy sau khi:

~~~text
all mandatory source manifests COMPLETE
all expected files/shards accounted for
checksum/record counts verified
transform output candidate materialized
all required DQ rules evaluated
quarantine/reject/hold accounted for
atomic release authorization approved
~~~

Không giả source zero chỉ vì thư mục batch chưa có files. Nếu manifest chưa tới, trạng thái **PENDING/MISSING_MANIFEST**, không phải `COMPLETE_ZERO`.

### 22.2. Stream: watermark và window finality

Streaming DQ có các quan hệ:

~~~text
event_time vs processing_time
watermark / allowed lateness
source partition offsets / checkpoint
event identity/revision vs physical broker coordinates
late parent/reference joins
window finality / restatement policy
expected source heartbeats
~~~

Một window 10 phút chưa qua allowed lateness không nhất thiết sai vì đang thiếu parent; state có thể `PENDING`. Khi source chưa COMPLETE nhưng watermark đã tăng, cần chứng minh theo **source contract** rằng có đủ bằng chứng để kết luận orphan/late. Consumer `lag=0` hoặc Kafka offsets đã commit **không chứng minh** business data đầy đủ.

### 22.3. “Exactly once” phải ghi rõ phạm vi

Kafka transactions có thể bảo đảm xử lý atomic giữa **Kafka output records và consumer offsets** trong domain Kafka theo cấu hình đúng. Chúng **không tự** bao phủ:

- PostgreSQL/quarantine case store.
- Object storage.
- Third-party payment provider.
- Email/webhook/CRM side effects.

Với DB, dùng inbox/outbox, unique keys, durable receipt/case, idempotent consumers và reconciliation. Với business effect, dùng **stable operation IDs** và provider idempotency/recovery. CI cần kiểm **crash sau DB commit nhưng trước offset commit** và **outbox publish xong nhưng trước ACK**, không chỉ test trường hợp thành công.

### 22.4. Event time phụ thuộc lịch nghiệp vụ

Theo SLA, `business_date` và kỳ báo cáo có thể dùng timezone `Asia/Ho_Chi_Minh`, nhưng event stream UTC cần chuyển bằng rule/calendar đã chốt. Ngày lễ, cuối tuần, ca trực hoặc batch cutoff có thể thay expected arrival pattern.

**Không áp một threshold “sau 24h luôn trễ” lên mọi nguồn**. Event time, publish time và source readiness có ý nghĩa khác nhau; snapshot lịch sử phải giữ deadline-as-of khi correction đến muộn.

## 23. Security, privacy và phân quyền trong CI/CD

### 23.1. Ranh giới tin cậy của CI

Một pull request từ fork hoặc cộng tác viên chưa được kiểm duyệt có thể sửa test script. Nếu workflow cung cấp production credentials cho job đó, script có thể đọc dữ liệu thật hoặc ghi thay đổi bất hợp pháp.

Nguyên tắc:

- Chạy PR tests trên **synthetic/anonymized fixtures** trong môi trường cô lập.
- Permission workflow tối thiểu; không cung cấp production DB/service secrets cho PR không tin cậy.
- Dùng protected environments, approvers, short-lived credentials (OIDC khi provider hỗ trợ) cho deploy.
- Không sử dụng một workflow trigger cho PR để tự gọi production publish với quyền cao.
- Cấm bypass mandatory checks bằng branch protection và release policy; audit mọi exception.
- Pin dependencies/actions/container images hoặc kiểm supply-chain signatures/digests theo chính sách tổ chức.

### 23.2. Bảo vệ evidence và dữ liệu lỗi

Một bản ghi quarantine có thể chứa **nhiều PII/secret hơn bảng chính**, vì dữ liệu chưa qua valid rules. Các artifact CI nên lưu:

~~~text
test_case_id / rule_version / outcome
expected/observed counts with unit/scope
safe reason codes
opaque evidence reference (restricted access)
artifact/snapshot/policy digests
timing / owner / incident reference
~~~

Không đưa toàn bộ raw payment payload, email, số thẻ, access token vào CI job logs, Slack messages hoặc public PR artifacts. Hash các identifiers dễ đoán cũng có thể bị dò; cần phân quyền/dữ liệu giảm thiểu.

### 23.3. Privacy gate thắng data-quality score

Một dataset có thể **đầy đủ/chính xác** nhưng bị `SUPPRESSED` do quyền sử dụng đã thay đổi. Khi reprocess/backfill:

1. Kiểm current privacy/consent/erasure scope.
2. Chặn dữ liệu bị cấm vào curated/serving.
3. Xử lý raw/quarantine/backups/downstream theo retention/erasure policy.
4. Ghi audit có giới hạn, không cố giữ PII vô thời hạn chỉ để “bằng chứng QA”.

Một run `CI PASS` không thay được bước kiểm quyền hiện hành trước publish.

### 23.4. Thủ tục exception phải hữu hạn và có người chịu trách nhiệm

Với rule optional, có thể dùng waiver:

~~~text
exception_id
rule_id / scope / intended_usage
reason_and_business_impact
approver / approval_time
expiry_time
mitigations
evidence_ref / policy_version
~~~

Không dùng waiver vĩnh viễn hoặc tự nới hard gate trên payment integrity để deploy gấp. Exception chỉ hợp lệ theo governance policy có thẩm quyền; **privacy/legal/security critical gates** có thể không cho waiver.

## 24. Observability và cách không làm đẹp giả các chỉ số

### 24.1. Hai mẫu số đặc biệt quan trọng

**Expected source scopes:** tập mọi `(tenant,source,business_period)` phải có theo registry, **kể cả source không gửi gì**.

**Expected rule instances:** tập các `(scope,snapshot,policy,rule,instance)` phải chạy, **kể cả checker không thực thi**.

Nếu chỉ đếm **những gì đã thấy**, một source hoặc checker biến mất sẽ làm denominator giảm, tạo tỷ lệ PASS cao giả.

### 24.2. Metrics tối thiểu cho CI và runtime

| Metric | Đơn vị/mẫu số | Ý nghĩa và nguy cơ |
| --- | --- | --- |
| `ci_mandatory_jobs_expected` | Số jobs required theo policy/commit. | Không suy từ jobs đã chạy. |
| `ci_mandatory_jobs_succeeded` | Jobs success / expected jobs. | Skipped không phải PASS. |
| `unit_tests_executed` | Tổng số unit tests đã phát hiện và chạy. | 0 tests ≠ all pass. |
| `schema_contract_regressions` | Vi phạm/schema contracts. | Có thể không phát hiện data missing. |
| `sql_fixture_assertion_failures` | Assertion failures / run. | SQL chỉ SELECT không tự fail exit code. |
| `source_manifest_coverage` | Verified COMPLETE source scopes / expected scopes. | Source im lặng phải vẫn ở denominator. |
| `source_keyset_coverage` | Distinct observed required keys / expected keys. | Physical retry không tăng distinct keyset. |
| `physical_receipts` | Broker/file intake records. | Không thay business event count. |
| `logical_events_current` | Current business event IDs theo scope. | Có thể ít hơn event versions. |
| `invalid_current_events` | Distinct current keys có confirmed FAIL. | Không nhân theo rule failures. |
| `technical_check_errors` | Rule executions/instances CHECK_ERROR. | Không đếm như data invalid. |
| `pending_evaluations` | Instances chưa đủ source/window. | Không suy PASS. |
| `missing_rule_results` | Expected instances thiếu kết quả. | Nhất thiết làm gate không đầy đủ. |
| `critical_quality_violations` | Critical confirmed events/operations. | Một case có thể block dù 99,99% tốt. |
| `duplicate_business_effects` | Confirmed operations bị side effect lặp. | Cần operation ledger/provider. |
| `per_key_amount_mismatches` | Matched keys sai amount/currency. | Aggregate sums có thể che bù trừ. |
| `control_total_delta` | Minor units theo currency/scope. | Không gộp USD và VND. |
| `output_snapshot_skew` | So sánh source/reference/output khác as-of. | Tạo false regression. |
| `publish_gate_blocked` | Snapshot candidates bị chặn. | Phân biệt FAIL và CHECK_ERROR. |
| `last_known_good_age` | Thời gian kể từ snapshot được phép sử dụng. | Giữ dữ liệu cũ quá lâu là risk. |
| `data_ready_lag` | ready_at−business deadline (đúng timezone). | Backfill muộn không xóa SLA cũ. |
| `quarantine_backlog_age_p95` | Tuổi cases chưa xử lý. | Retry count ≠ số case. |
| `outbox_delivery_lag` | Outbox created→confirmed sent. | ACK missing có thể gây redelivery. |
| `release_attestation_freshness` | Tuổi verification so với publish attempt. | DQ PASS của snapshot cũ vô nghĩa. |

### 24.3. Ví dụ source retry che mất IDs

~~~text
expected logical IDs           = 10,000
observed logical IDs           =  9,900
extra physical retry receipts  =    100
total physical receipts        = 10,000

WRONG:
  physical_receipts / expected = 100%

CORRECT:
  keyset_coverage = 9900 / 10000 = 99%
  missing_keys = 100
  physical_retry_rate separately reported
~~~

Nếu 20 mandatory checker results còn thiếu, một dashboard chỉ chia `passed / completed` sẽ bỏ qua 20 instances. Để phản ánh verification coverage, mẫu số phải là **expected mandatory instances**.

### 24.4. Cảnh báo gắn với hành động

| Tín hiệu | Cảnh báo / người nhận | Quyết định |
| --- | --- | --- |
| CI SQL assertion FAIL | Developer, reviewer. | Chặn merge. |
| Dependency/schema scanner FAIL | Security/owner. | Chặn artifact theo policy. |
| Source manifest missing sau deadline | Source steward/on-call. | Chặn snapshot, điều tra nguồn. |
| CHECK_ERROR tăng sau deploy | Data platform/validator owner. | Hold, retry bounded, không đổi thành PASS. |
| New canary per-key mismatches | Release owner. | Dừng rollout và rollback/correction. |
| One confirmed duplicate capture | Finance/security incident owner. | Critical block, operation reconciliation. |
| Last-known-good quá cũ | Product/data owner. | Escalate SLA; không lén publish candidate lỗi. |
| Backfill đến sau deadline | Timeliness owner. | Historical breach và restatement nếu cần. |
| Outbox lag tăng | Kafka/DB on-call. | Publish recovery/reconciliation. |
| Erasure suppression không được tôn trọng | Privacy/security owner. | Chặn sử dụng và incident. |

Một alert chỉ có giá trị khi có **runbook, owner, severity, retry budget và escalation path**. Không gửi mọi mismatch như critical security incident; nhưng cũng không hạ cấp một confirmed financial integrity failure vì các chỉ số trung bình đẹp.

## 25. Runbook xử lý CI/CD data quality gate thất bại

### 25.1. Chẩn đoán đầu tiên

Khi gate đỏ, hỏi theo thứ tự:

1. **Bản nào?** Commit, artifact digest, input/output snapshots, policy/reference versions, as-of.
2. **Checker đã chạy chưa?** Expected vs observed mandatory results; `CHECK_ERROR`, `PENDING`, `MISSING_RESULT` hay `COMPLETE/FAIL`?
3. **Nguồn đã đầy đủ chưa?** Required registry/manifest/heartbeat, expected keyset, watermark, deadline.
4. **Grain nào sai?** Receipt, current event, operation, line hay aggregate?
5. **Có ảnh hưởng bảo mật/side effect không?** Tenant leak, duplicate capture, consent/erasure.
6. **Candidate đã publish chưa?** Nếu chưa, giữ last-known-good; nếu rồi, incident/rollback/restatement.
7. **Ai có quyền phê duyệt?** Owner, steward, security, release approver.

### 25.2. Quy trình theo nguyên nhân

| Nguyên nhân | Không nên làm | Hướng xử lý |
| --- | --- | --- |
| CI unit FAIL | Tắt test. | Sửa implementation/test spec, xem golden oracle. |
| SQL test DB down | Đánh dấu data invalid. | CHECK_ERROR, sửa hạ tầng CI, chạy lại. |
| Source missing manifest | Giảm expected sources. | Chờ/escalate theo SLA, xác minh source contract. |
| PER_KEY_AMOUNT confirmed FAIL | Nới tolerance tùy tiện. | So authoritative ledger, correction, rerun. |
| Reference snapshot lệch | So values hai thời điểm rồi tuyên bug. | Pin cùng as-of, re-evaluate. |
| Duplicate logical ID/fingerprint conflict | `ON CONFLICT DO NOTHING`. | Giữ hai evidence, xác định source authority. |
| Large quarantine backlog | Drop cases khi quá TTL. | Owner, bounded retry, correction/retention policy. |
| Privacy suppression | Bypass vì data đúng. | Dừng publish/replay, governance handling. |
| Canary tạo duplicate side effects | Retry với operation ID mới. | Reconcile provider, stable idempotency, incident. |
| Late correction | Sửa ready_at lịch sử. | New version/restatement, giữ deadline-as-of. |

### 25.3. Evidence gợi ý cho một incident

~~~json
{
  "incidentId": "DQ-INC-20261210-001",
  "assetId": "settlement_daily",
  "intendedUsage": "financial_settlement",
  "businessDate": "2026-12-09",
  "candidateSnapshotId": "candidate-S2",
  "codeArtifactDigest": "sha256:illustrative",
  "policyVersion": "DQ-v3",
  "sourceManifestRef": "secure-ref:manifest/bank-09",
  "measurementState": "COMPLETE",
  "outcome": "FAIL",
  "reasonCode": "BANK_KEYSET_INCOMPLETE",
  "expectedKeys": 1000,
  "observedKeys": 980,
  "missingKeys": 20,
  "evidenceRef": "secure-ref:reconciliation/S2",
  "releaseState": "BLOCKED",
  "ownerTeam": "settlement-data",
  "historicalDeadline": "2026-12-10T08:00:00+07:00"
}
~~~

Không đưa account numbers, emails, access tokens hay raw PII vào incident public channel. `missingKeys=20` chỉ có ý nghĩa khi source expected keyset/manifest được xác minh; nếu thiếu manifest, báo `UNKNOWN` thay vì bịa số.

### 25.4. Hoàn tất một incident

Một case chỉ nên được đóng sau khi:

- Nguyên nhân đã xác nhận hoặc nêu rõ phần chưa xác minh.
- Có correction/repair evidence và rerun trên candidate mới.
- Các **mandatory rules đủ kết quả**, hard gates không còn confirmed FAIL.
- Source/keysets/reference/permissions được kiểm lại.
- Product owner/approver đã quyết định publish/rollback/restatement theo quyền.
- External effects/retries đã đối soát, không có double payment.
- Historical SLA và audit record giữ nguyên sự thật.

Trạng thái “đã sửa lỗi” trong ticket không thay được DQ verification; **release là quyết định mới có evidence**, không phải thao tác xóa finding cũ.

## 26. Các lỗi thiết kế CI/CD data quality thường gặp

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Xem `mvn verify` PASS là production DQ PASS. | Upstream source thiếu không bị phát hiện. | Tách code CI và runtime snapshot DQ. |
| Chỉ kiểm số rows sau ETL. | Dedupe/join/filter hợp lệ có thể đổi count; missing và extra triệt tiêu. | Contract mapping, keyset, per-key, bag và totals. |
| Dùng `CI test fixture` làm bằng chứng nguồn production COMPLETE. | Source hiện tại vẫn có thể im lặng. | Expected source manifest độc lập theo kỳ. |
| Chỉ đo các rules có kết quả. | Rule không chạy biến mất; báo 100% PASS. | Registry expected mandatory rules và MISSING_RESULT. |
| Checker timeout → số vi phạm 0. | Chất lượng trông tốt giả. | CHECK_ERROR/UNKNOWN và hold. |
| Đặt `continue-on-error` cho mandatory job. | CI xanh khi DQ test đã thất bại. | Propagate non-zero exit, required status check. |
| Lệnh SQL chỉ `SELECT violations`. | Có rows lỗi nhưng `psql` exit 0. | `RAISE EXCEPTION`/assertion và ON_ERROR_STOP. |
| SQL test được skip vì file/path không tồn tại. | 0 tests executed nhưng job xanh. | Fail on missing test artifact và 0 test count. |
| Test expected tạo từ cùng implementation under test. | Golden oracle vòng tròn. | Reference source/fixtures độc lập. |
| Tính current event count bằng raw receipt count. | Retry bị xem là business event. | Identity grain và revision/dedup rules. |
| Dùng `DISTINCT` mọi nơi. | Che same-key revision conflict/duplicate có ý nghĩa. | Detect conflict trước collapse exact retries. |
| Chọn current row bằng ingestion time. | Replay/late event overwrite dữ liệu mới. | Source authority/revision/valid-time policy. |
| So monetary totals không theo currency. | Giá trị vô nghĩa giữa đơn vị. | Per-key và per-currency/minor units, FX policy. |
| Chỉ kiểm aggregate sums. | Sai lệch các rows bù nhau. | Per-key amount/currency equality. |
| INNER JOIN expected–actual rồi so fields. | Missing keys biến mất khỏi join. | Anti-join hai hướng, multiplicity. |
| Bỏ tenant khỏi dimension JOIN. | Fanout và rò dữ liệu cross-tenant. | Join full namespace và valid time. |
| `NOT IN` dùng với nullable keys. | SQL UNKNOWN che missing rows. | Validate identity, dùng NOT EXISTS/IS NOT DISTINCT FROM. |
| Đưa NULL amount thành 0. | Dữ liệu chưa biết thành giá trị xác thực giả. | UNKNOWN/FAIL theo contract, không default tùy tiện. |
| Migration đã chạy nên không cần contract test. | Code cũ/consumer có thể không đọc schema mới. | Expand-contract và backward/forward compatibility. |
| Dùng `latest` tag để publish build. | Test build A, deploy build B. | Immutable digests/signatures. |
| Dùng PASS của `snapshot-S1` cho `S2`. | Stale/TOCTOU attestation. | Bind source/output/policy/artifact/evaluation IDs. |
| Một job tự ghi `green.json` rồi tự publish. | Bypass verification/authorization. | Trusted attestation và protected release role. |
| Canary và live pipeline cùng capture payment. | Side effects lặp. | No-op/mock shadow sink và operation ledger. |
| Dùng một lần canary PASS cho mọi source. | Unseen cohorts còn lỗi. | Gate theo scope/version mở rộng. |
| Rollback code khi chỉ ledger checker outage. | Không giải quyết nguồn gốc; có thể gây mismatch. | Hold data promotion, bounded retry, repair checker. |
| Rollback active pointer rồi nghĩ đã undo email/payment. | External effects đã xảy ra. | Business reconciliation, compensation có phê duyệt. |
| Chỉnh thời điểm ready sau backfill. | Sai timeliness/SLA lịch sử. | Versioned as-of và deadline evidence. |
| Source không gửi gì, query trả 0 FAIL. | False 100% DQ. | Required source registry và verified COMPLETE_ZERO. |
| Quarantine không có owner/SLA. | Backlog tăng, lỗi không được sửa. | Case lifecycle, escalation, evidence. |
| Retry checker vô hạn. | Resource exhaustion, che sự cố. | Timeout, backoff, bounded retry, incident. |
| Forked PR có production DB credentials. | Rò rỉ dữ liệu hoặc phá hủy môi trường. | Ephemeral test secrets và protected environments. |
| Log nguyên payload lỗi. | PII/secrets vào artifact/metrics. | Redaction, opaque refs, ACL/retention. |
| Bỏ qua erasure vì raw/backfill “đúng”. | Phát hành dữ liệu không còn được phép sử dụng. | Privacy gate hiện hành trước replay/publish. |
| Waiver một critical rule vô thời hạn. | Mất ranh giới an toàn. | Scoped, approved, time-limited exceptions. |
| Không lưu rule policy version trong evidence. | Không tái lập vì ngưỡng đã đổi. | Versioned registry và immutable snapshots. |
| Đo quá ít cohorts rồi nhận định chất lượng tăng. | Simpson's paradox/data drift giả. | Cohort/snapshot-aware metrics và source coverage. |
| Alert chỉ gửi “failed”. | Không biết owner, impact, next action. | Reason code, evidence ref, runbook và escalation. |

## 27. Bộ kiểm thử ranh giới cho CI/CD DATA_QUALITY

### 27.1. Nhóm A: thay đổi mã, hợp đồng và CI runner

| Ca | Sự cố / biến thể | Kết quả mong đợi |
| --- | --- | --- |
| **T01** | Java unit/golden test FAIL. | CI mandatory gate đỏ, không merge. |
| **T02** | Maven chạy nhưng 0 tests discovered. | CI test-configuration FAIL, không “all pass”. |
| **T03** | SQL chỉ SELECT trả 3 violation rows. | Test harness phải assert/RAISE EXCEPTION; không tự PASS. |
| **T04** | PostgreSQL service không kết nối được. | Infrastructure CHECK_ERROR, CI thất bại/hold. |
| **T05** | SQL fixture file không tồn tại. | File-not-found job đỏ, không skip. |
| **T06** | SQL assert throws nhưng script `|| true`. | Policy check phát hiện bypass, không merge. |
| **T07** | `java-unit` success, `postgres-dq-integration` cancelled. | Required gate không SUCCESS. |
| **T08** | Tester thay đổi expected output để trùng actual sai. | Golden fixture review/independence check. |
| **T09** | Schema thêm field bắt buộc không default cho old producer. | Compatibility test FAIL/chặn rollout. |
| **T10** | Đổi amount từ minor units sang major units nhưng chỉ CAST datatype. | Semantic equivalence/money tests FAIL. |
| **T11** | Revision selection đổi thành `MAX(ingested_at)`. | Metamorphic shuffle/late replay test phát hiện. |
| **T12** | Java policy registry có duplicate rule ID. | Config validation FAIL. |
| **T13** | Policy registry không có mandatory rule nào. | Gate config invalid, không `READY`. |
| **T14** | Rule mandatory khai `NOT_APPLICABLE` nhưng chưa chứng minh condition. | BLOCKED_INVALID_APPLICABILITY. |
| **T15** | Critical gate bị chuyển thành optional trong PR. | Policy review/approval check FAIL. |

### 27.2. Nhóm B: bản ghi và transformation invariants

| Ca | Sự cố / biến thể | Kết quả mong đợi |
| --- | --- | --- |
| **T16** | 8 receipts, 1 retry, 1 correction. | 7 event versions, 6 current IDs, 4 accepted, 2 quarantine. |
| **T17** | Thêm 100 exact retries G100. | Physical receipts tăng; current business rows không tăng. |
| **T18** | Cùng G100/rev1 có hai canonical fingerprints. | KEY_PAYLOAD_CONFLICT, không chọn arbitrary winner. |
| **T19** | G104 revision1 xuất lại sau revision2. | Không overwrite current revision2. |
| **T20** | G104 revision3 authorized amount7.500 USD. | Current amount/revision đổi có căn cứ, history giữ. |
| **T21** | Expected accepted 4 keys, observed 4 keys nhưng thiếu G104 thêm X999. | Keyset missing+extra FAIL dù count bằng. |
| **T22** | G100 amount −100, G102 +100. | Per-key FAIL dù VND aggregate bằng. |
| **T23** | G105 thiếu currency bị đưa ACCEPT. | Validity/route FAIL. |
| **T24** | G103 amount0 bị drop không quarantine. | Decision coverage FAIL. |
| **T25** | G100 ở cả curated và quarantine. | Non-disjoint decisions FAIL. |
| **T26** | Curated có hai rows cùng logical key. | Uniqueness FAIL dù receipts nhiều là bình thường. |
| **T27** | Customer JOIN bỏ tenant namespace. | Cross-tenant/fanout check FAIL. |
| **T28** | Parent missing ở LEFT JOIN. | Row còn nhưng matched-parent count0; referential FAIL. |
| **T29** | SCD parent có hai versions valid cùng as-of. | Fanout FAIL, không chọn arbitrary dimension row. |
| **T30** | Input bag {A,A,B}, output bag {A,B} ở bước phải bảo toàn occurrences. | Bag mismatch; `EXCEPT` set đơn thuần không đủ. |

### 27.3. Nhóm C: nguồn, checker và dữ liệu theo thời gian

| Ca | Sự cố / biến thể | Kết quả mong đợi |
| --- | --- | --- |
| **T31** | Gateway expected 1.000 IDs, observed 1.000 IDs +20 retries. | Keyset coverage100%, physical count1.020; không 102%. |
| **T32** | Bank expected 1.000, observed 980. | Missing20, KEYSET FAIL, chặn release. |
| **T33** | Bank gửi 0 records và không manifest. | MISSING_MANIFEST/UNKNOWN, không COMPLETE_ZERO. |
| **T34** | Bank manifest COMPLETE expected0 từ authoritative source. | COMPLETE_ZERO có evidence, 0/0 metric N/A. |
| **T35** | SOURCE_MANIFEST rule result không tồn tại. | MISSING_RESULT, không suy PASS. |
| **T36** | Ledger checker timeout trước khi so amount. | CHECK_ERROR/UNKNOWN; không confirmed invalid. |
| **T37** | Critical duplicate payment confirmed, các rules khác PASS. | BLOCKED_CONFIRMED_FAIL. |
| **T38** | Optional tags rule FAIL, usage cho WARN. | READY_WITH_WARNINGS nếu mọi mandatory và quyền/nguồn đạt. |
| **T39** | Mandatory rule FAIL và optional rule PASS. | FAIL không được bù bằng optional PASS. |
| **T40** | Source manifest chưa FINAL, watermark chưa đủ. | PENDING/NOT_READY, không publish. |
| **T41** | Late parent đến trong grace window. | Recheck đúng source snapshot và rules. |
| **T42** | Backfill đủ keys lúc 10:00, deadline08:00. | Current complete có thể PASS, on-time SLA lịch sử FAIL. |
| **T43** | Rule policy version đổi từ v2 lên v3. | Re-score/pin baseline; không gọi giảm lỗi là data cải thiện tự động. |
| **T44** | Source reference snapshot đổi giữa hai queries. | Snapshot context mismatch, không kết luận values sai ngay. |
| **T45** | Drift p95 tăng sau deploy nhưng chưa vượt hard cap. | Investigate baseline/cohort; không xác nhận FAIL vô căn cứ. |

### 27.4. Nhóm D: CD, reliability, bảo mật và incident

| Ca | Sự cố / biến thể | Kết quả mong đợi |
| --- | --- | --- |
| **T46** | CI test artifact A, deploy image digest B. | Block wrong artifact, attestation mismatch. |
| **T47** | DQ PASS snapshot S1, publish candidate S2. | Block stale attestation, revalidate S2. |
| **T48** | PR từ fork cố đọc production DB secret. | Không có secrets/permission cho PR test. |
| **T49** | Release job cố chạy sau mandatory CI job skipped. | `ci-quality-gate` không success, không publish. |
| **T50** | Shadow v1 và v2 cùng gọi payment capture. | Security/integration test FAIL, mock/no-op sink. |
| **T51** | Canary 1% cohort PASS, 99% chưa kiểm. | Không coi full scope đã verified. |
| **T52** | Candidate S2 đã verified nhưng CAS active pointer cập nhật 0 rows. | Không báo published; recheck stale active version. |
| **T53** | DB/outbox commit xong, source offset commit thất bại. | Redelivery idempotent, không nhân logical effects. |
| **T54** | Outbox Kafka publish thành công, crash trước mark delivered. | Stable ID + consumer dedup/reconciliation; không double charge. |
| **T55** | Provider timeout sau khi có thể đã capture. | UNKNOWN_EFFECT; không dùng token mới. |
| **T56** | Privacy suppression đến trước replay. | Block phát hành dữ liệu bị cấm. |
| **T57** | Quarantine error logs chứa token/payment PII. | Security gate FAIL, sanitize logs/artifacts. |
| **T58** | Waiver hard gate không approver hoặc đã hết hạn. | Rejected exception, giữ BLOCK. |
| **T59** | Code rollback sau destructive schema migration. | Chặn không compatible; forward-fix/restore plan. |
| **T60** | Canary invalid count giảm vì checker không chạy. | Mandatory coverage báo CHECK_ERROR; không tăng rollout. |

Ở **T51**, kiểm thử phải xác định rõ **canary cohort**, tenant/source identities và tập dữ liệu đã kiểm; tỷ lệ 1% chỉ mô tả phạm vi thử nghiệm, không chứng minh 99% còn lại đạt điều kiện phát hành.

### 27.5. Bốn chaos/crash drills bắt buộc

**Kịch bản A — mất source hoàn toàn**

~~~text
required_sources = gateway + bank
gateway manifest COMPLETE
bank no receipts, no manifest

EXPECTED:
  CI unit may PASS (code is fine)
  runtime SOURCE_NOT_READY
  no publication of candidate
  alert bank source owner
  previous active snapshot retained
~~~

**Kịch bản B — checker hỏng**

~~~text
keyset complete but per-key amount checker timeout
other mandatory checks PASS

EXPECTED:
  PER_KEY_AMOUNT CHECK_ERROR/UNKNOWN
  mandatory coverage < 100%
  no data FAIL invented
  release blocked until reliable revalidation
~~~

**Kịch bản C — publisher crash sau gửi**

~~~text
outbox event key = stable operation/evaluation ID
Kafka publish succeeded
publisher crashes before delivered flag update
publisher restarts and retries same logical message

EXPECTED:
  downstream inbox dedupes routing message
  business operation effect ledger prevents duplicates
  reconciliation handles unknown provider status
~~~

**Kịch bản D — concurrent release**

~~~text
active snapshot = S1
release A wants S2, release B wants S3
both verified against expected predecessor S1
release A CAS succeeds, active -> S2
release B CAS affects 0 rows

EXPECTED:
  release B does not claim success
  revalidate/fence against new active version
  preserve both release attempts and audit
~~~

### 27.6. Assertions theo quan hệ, không chỉ exit code

Trong một bài kiểm end-to-end, cần tối thiểu:

\[
\operatorname{ExpectedSourceKeyset}
=\operatorname{ObservedEligibleKeyset}
\]

theo scope được **manifest xác minh**, nếu product yêu cầu đầy đủ 100%.

\[
\operatorname{AcceptedKeys}\cap\operatorname{QuarantineKeys}
=\varnothing
\]

và kết hợp HOLD/REJECT theo decision state model đã chốt.

\[
\operatorname{ActualAmountMinor}(k)
=\operatorname{ExpectedAmountMinor}(k)
\]

cho từng key được accepted khi không có conversion; đồng thời currency phải bằng nhau.

\[
\#\operatorname{BusinessEffects}(\text{operationId})
\le 1
\]

cho operation được phép thực hiện tối đa một lần, với evidence từ **business/provider ledger** chứ không chỉ số rows Kafka output.

Các bất biến cần được áp dụng **đúng grain và preconditions**. Nếu nguồn cho phép một operation có nhiều partial captures, phải định nghĩa lại operation/action identity; không áp `≤1` tùy tiện cho mọi dòng có cùng payment ID.

## 28. Bài tập thực hành

### Bài tập A — Xây dựng gate cho CI và runtime

Nhóm phát triển `settlement_daily` triển khai pipeline Java 17+ và PostgreSQL. Release candidate `build-digest-A1` đã chạy xong PR CI và staging:

~~~text
JAVA_UNIT_TESTS           COMPLETE PASS
SQL_GOLDEN_FIXTURE        COMPLETE PASS
SCHEMA_COMPATIBILITY      COMPLETE PASS
SECURITY_DEPENDENCIES     COMPLETE PASS

SOURCE_MANIFEST_GATEWAY   COMPLETE PASS
SOURCE_MANIFEST_BANK      PENDING UNKNOWN
KEYSET_BANK               NOT_EXECUTED (missing result)
PER_KEY_AMOUNT            CHECK_ERROR UNKNOWN
CRITICAL_DOUBLE_CAPTURE   COMPLETE PASS
OPTIONAL_TAGS             COMPLETE FAIL

staging candidate         S2
active serving snapshot   S1
permissionApproved        true
~~~

**Yêu cầu:**

1. CI của code có được gọi PASS không? Điều này nói gì/không nói gì?
2. Runtime DQ có thể cho `READY_WITH_WARNINGS` không? Vì sao?
3. Liệt kê chính xác các measurement states và outcomes không đủ phát hành.
4. Optional tags FAIL ảnh hưởng gate như thế nào nếu policy cho WARN?
5. Nếu bank manifest đến sau và checker phục hồi, cần đo/đối soát lại trên snapshot nào?
6. Có cần rollback code `build-digest-A1` chỉ vì bank source chưa tới không?
7. Viết một mẫu evidence ngắn gồm ít nhất 12 trường cho quyết định BLOCKED.
8. Nêu quyền quyết định cuối cùng của CI job, runtime validator và release approver.

### Bài tập B — SQL fixture, duplicate và sums

Fixture nhận:

~~~text
r1 G100 rev1 CAPTURE +10000 VND, FP100
r2 G100 rev1 CAPTURE +10000 VND, FP100 (retry)
r3 G101 rev1 REFUND  -2000 VND, FP101
r4 G102 rev1 CAPTURE +5000 VND, FP102
r5 G103 rev1 CAPTURE     0 VND, FP103
r6 G104 rev1 CAPTURE +7000 USD, FP104-R1
r7 G104 rev2 CAPTURE +7200 USD, FP104-R2
r8 G105 rev1 CAPTURE +3000 NULL, FP105
~~~

Contract cho biết G103 và G105 bị cách ly; G104 rev2 là revision mới có thẩm quyền.

**Yêu cầu:**

1. Tính physical receipts, distinct event versions, current logical IDs, accepted/quarantine current IDs.
2. Tính VND/USD accepted totals. Có thể cộng hai loại currency không?
3. Nếu output thiếu G104 nhưng thêm G999, vì sao count-only CI vẫn PASS?
4. Viết SQL skeleton kiểm missing/extra expected accepted keys.
5. Nếu G100 amount giảm 100 còn G102 tăng 100, test nào FAIL dù control total đúng?
6. Nếu thêm r9 G100/rev1 amount 12.000 fingerprint khác, xác định state.
7. Nêu vì sao `COUNT(DISTINCT event_id)` và `MAX(ingested_at)` chưa đủ chứng minh correction đúng.
8. Viết một SQL assertion khiến `psql -v ON_ERROR_STOP=1` thoát lỗi khi output có duplicate key.

### Bài tập C — Thiết kế workflow CI/CD có quality gate thật

Một workflow giả định:

~~~yaml
jobs:
  unit:
    steps:
      - run: mvn test
  sql-test:
    continue-on-error: true
    steps:
      - run: psql -f fixture.sql
  deploy:
    needs: [unit]
    steps:
      - run: deploy-to-production
~~~

**Yêu cầu:**

1. Chỉ ra ít nhất **sáu rủi ro** trong workflow.
2. Bổ sung `needs` hoặc một aggregate gate sao cho SQL test thất bại không được deploy.
3. Vì sao chỉ thêm `needs: [unit,sql-test]` vẫn chưa đủ nếu `continue-on-error`?
4. Trong PostgreSQL, làm thế nào để một query trả rows vi phạm khiến job fail?
5. Nêu chỗ dùng test fixture, chỗ dùng runtime source manifests và chỗ publish versioned dataset.
6. Phân biệt jobs cần chạy ở PR và jobs có quyền production secrets.
7. Nêu cách chống stale build/snapshot attestation.
8. Vì sao `0 tests executed` không được coi như all tests pass?

### Bài tập D — Runtime source coverage và timeliness

Ngày 09/12, expected source registry yêu cầu gateway và bank:

~~~text
gateway:
  expected current payment IDs = 1,000
  observed current payment IDs = 1,000
  physical receipts = 1,020 (20 retries)
  accepted IDs = 995
  quarantined IDs = 5
  manifest COMPLETE

bank:
  expected operation IDs = 1,000
  observed operation IDs = 980
  manifest COMPLETE
  checker amount reconciliation = CHECK_ERROR

deadline for both = 2026-12-10 08:00 +07:00
bank backfill reaches 1,000 IDs at 10:00 +07:00
~~~

**Yêu cầu:**

1. Tính gateway keyset coverage, usable coverage và bank keyset coverage trước backfill.
2. Vì sao 1.020 gateway receipts không phải 102% completeness?
3. Vì sao bank missing IDs và ledger CHECK_ERROR không được gộp thành một data-invalid count?
4. Khi backfill tới 1.000 bank IDs, có thể công bố source fully verified ngay không?
5. Kết luận current completeness và historical on-time tại deadline 08:00.
6. Nếu bank không có bất kỳ receipts/manifest nào, cần dùng nguồn thông tin nào để phát hiện?
7. Nếu bank manifest COMPLETE expected0 và không có receipts, gọi trạng thái gì? Tỷ lệ record 0/0?
8. Đề xuất monitoring/alerts đủ phát hiện cả sự cố source và validator.

### Bài tập E — Canary, migration và rollback

Pipeline `transform-v1` đang phục vụ. `transform-v2` thêm cột decimal amount, sửa join customer để dùng bảng SCD mới. Canary 1% sources cho kết quả count bằng v1 nhưng có nhiều customer matches hơn ở một số orders. Trong lúc đó, source snapshot S2 mới hơn S1.

**Yêu cầu:**

1. Vì sao `count_equal` không đủ cho phép tăng canary?
2. Nêu test bắt dimension SCD overlap và join fanout.
3. Làm thế nào so hiệu ứng **code v1/v2** mà không trộn hiệu ứng **source S1/S2**?
4. Cần kiểm semantic conversion nào khi đổi minor units sang decimal amount?
5. Nếu transform-v2 không đạt, nên rollback code hay chỉ không promote data? Tùy điều kiện nào?
6. Nếu schema migration đã không còn backward compatible, cần phương án nào?
7. Nếu S2 đã publish và consumers đã đọc, rollback active pointer có đủ khắc phục external payment/email effects không?
8. Nêu ba ràng buộc của canary trước khi mở rộng từ 1% lên 10%.

### Bài tập F — Reliability, side effects và privacy

Outbox sender lấy một payment operation `OP-1001`. Nó publish Kafka event rồi crash trước khi ghi `published_at`. Sau restart, event được gửi lại. Provider payment API lần trước có thể đã capture nhưng timeout. Đồng thời một privacy suppression đối với customer liên quan vừa có hiệu lực.

**Yêu cầu:**

1. `published_at=NULL` chứng minh được điều gì, và không chứng minh điều gì?
2. Có nên tạo operation ID mới để tránh Kafka message trùng không?
3. Phân biệt Kafka transaction với PostgreSQL/external payment effect atomicity.
4. Thiết kế idempotency identifiers cho inbox, outbox và business operation ledger.
5. Provider timeout nên gắn trạng thái nào? Trước retry cần kiểm gì?
6. Privacy suppression cần đặt ở đâu trước reprocess/release?
7. Có thể lấy một DQ attestation PASS hôm qua để phát hành snapshot hôm nay không?
8. Viết năm assertions cho integration chaos test.

### Bài tập G — Chấm chất lượng test suite và xử lý trạng thái UNKNOWN

Đội data platform có 12 mandatory rules. Một lần chạy:

~~~text
8 rules COMPLETE/PASS
1 rule COMPLETE/FAIL (critical)
1 rule PENDING/UNKNOWN
1 rule CHECK_ERROR/UNKNOWN
1 rule MISSING_RESULT
2 optional rules COMPLETE/PASS
~~~

Đội khác đề xuất hiển thị `PASS_RATE=10/10=100%` bằng cách chỉ đếm các rules có kết quả PASS trong một dashboard đã lọc bỏ FAIL và UNKNOWN.

**Yêu cầu:**

1. Tính số mandatory expected, mandatory complete, mandatory PASS và số chưa complete.
2. Vì sao 8/12 không phải một score chung đủ để cho release?
3. Nêu gate decision khi có một confirmed critical FAIL, dù optional tests PASS.
4. Nếu sửa critical FAIL nhưng CHECK_ERROR/MISSING_RESULT vẫn còn, có được release không?
5. Xác định sự khác nhau giữa confirmed data-invalid count và checker failure count.
6. Đề xuất hai mutation tests làm lộ bộ kiểm chỉ đo row count.
7. Nếu một rule có wildcard 10.000 instances nhưng chỉ 9.900 results, phải đo expected coverage theo grain nào?
8. Thiết kế cách tránh report `0% invalid` khi cả nguồn và validator cùng mất.

## 29. Gợi ý đáp án và cách đối chiếu

### Đáp án A — CI PASS nhưng runtime BLOCKED

1. **CI code có thể PASS** vì Java unit, SQL fixture, compatibility và dependency security đã chạy đầy đủ và đạt. Điều đó nói các test đã cấu hình trên code/build đạt, **không** nói bank source snapshot hay amount ledger trong production đã đầy đủ.
2. **Không.** `READY_WITH_WARNINGS` chỉ phù hợp nếu **tất cả mandatory rules hoàn tất và đạt**, source ready, permission approved; ở đây bank manifest PENDING, KEYSET_BANK missing và PER_KEY_AMOUNT CHECK_ERROR.
3. `SOURCE_MANIFEST_BANK=PENDING/UNKNOWN`; `KEYSET_BANK=MISSING_RESULT/UNKNOWN`; `PER_KEY_AMOUNT=CHECK_ERROR/UNKNOWN`. Cả ba chặn release; không đếm là confirmed data-invalid. `CRITICAL_DOUBLE_CAPTURE=COMPLETE/PASS` không bù được.
4. `OPTIONAL_TAGS=COMPLETE/FAIL` với on-fail WARN sẽ tăng optional warning và evidence nhưng không chặn *nếu* mandatory gates đều đạt. Ở đây mandatory chưa đạt nên vẫn BLOCK.
5. Chốt bank source manifest và source keyset, kiểm source/ledger reconciliation trên **new candidate snapshot** với đúng reference/policy version; không dùng lại PASS của S2 nếu data đã thay đổi. Nếu S2 được cập nhật in place thì phải chốt **immutable revision/S3** và tạo evaluation mới.
6. **Không mặc định rollback code** nếu nguyên nhân là bank source/validator outage và code không gây lỗi; giữ last-known-good S1, giữ candidate staging, retry/escalate. Nếu deployment code gây checker lỗi thì cần chẩn đoán/rollback code tương ứng.
7. Evidence ví dụ: `asset_id`, `tenant`, `source`, `business_period`, `input_snapshot_id`, `output_snapshot_id`, `build_digest`, `policy_version`, `manifest_ref`, `rule_id`, `measurement_state`, `outcome`, `reason_code`, `owner`, `attempt_id`, `evaluated_at`, `release_state`.
8. **CI job** cho/không cho artifact merge theo code/fixture tests. **Runtime validator** kiểm snapshot nguồn/dữ liệu thực và tạo signed attestation. **Release approver/service** xác minh attestation, permissions và atomic promotion, không tự sửa kết quả để cho publish.

### Đáp án B — Grain và assertions

1. `physical=8`, `distinct source versions=7`, `current IDs=6`, `accepted=4` và `quarantine=2`. Retry r2 không phải business event mới; G104/r2 thay current G104/r1.
2. `accepted VND = 10.000−2.000+5.000=13.000 minor units` và `accepted USD=7.200 minor units`. Không thể cộng USD/VND thành tổng có nghĩa nếu không có FX snapshot/rate/rounding.
3. `COUNT(accepted)=4` vẫn đúng; cần missing/extra **keyset equality** hai hướng để thấy G104 missing, G999 extra.
4. Ví dụ:

   ~~~sql
   WITH expected_keys AS (
       SELECT tenant_id, source_system, event_id
       FROM dq_ci_expected
       WHERE expected_action = 'ACCEPT'
   ),
   missing AS (
       SELECT * FROM expected_keys
       EXCEPT
       SELECT tenant_id, source_system, event_id
       FROM dq_ci_accepted
   ),
   extra AS (
       SELECT tenant_id, source_system, event_id
       FROM dq_ci_accepted
       EXCEPT
       SELECT * FROM expected_keys
   )
   SELECT 'MISSING' AS state, * FROM missing
   UNION ALL
   SELECT 'EXTRA' AS state, * FROM extra;
   ~~~

5. **Per-key amount accuracy FAIL** ở G100 và G102, dù VND total vẫn 13.000. Query `INNER JOIN expected/actual` so `IS DISTINCT FROM`, kèm keyset query vì INNER JOIN không thấy missing.
6. `KEY_PAYLOAD_CONFLICT` nếu r9 có cùng key/revision nhưng canonical payload khác. Không coi exact retry hay chọn latest arrival; giữ raw/canonical evidence và source authority.
7. `COUNT(DISTINCT event_id)` không phân biệt source revisions, cũng có thể gộp cross-tenant IDs. `MAX(ingested_at)` không tự là winner authority; network retry/late arrival có thể đến sau revision mới hơn. Cần `(tenant,source,event_id)` và source revision/valid-time policy.
8. Một assertion chống duplicate cho **bảng staging không có PK**:

   ~~~sql
   DO $$
   BEGIN
     IF EXISTS (
         SELECT 1
         FROM dq_ci_accepted
         GROUP BY tenant_id, source_system, event_id
         HAVING COUNT(*) > 1
     ) THEN
       RAISE EXCEPTION
         'DQ_DUPLICATE_CURRENT_EVENT';
     END IF;
   END
   $$;
   ~~~

   Bảng fixture hiện có PK nên duplicate sẽ bị chặn trước khi lưu; bài test này quan trọng ở **staging/unconstrained sink**. CI cần `psql -v ON_ERROR_STOP=1`, không nuốt exception. Một test chỉ có `SELECT violation rows` thường exit 0.

### Đáp án C — Sửa workflow

1. Ít nhất: `sql-test continue-on-error`; `psql` thiếu `ON_ERROR_STOP`; không có SQL assertions/`RAISE EXCEPTION`; `deploy needs` chỉ yêu cầu unit; không kiểm mandatory job skipped; không có runtime source verification; không gắn artifact digest/snapshot; không tách PR credentials khỏi deploy; thiếu protected environment/approval; không bảo đảm số tests > 0.
2. Tạo `ci-quality-gate needs [unit,sql-test]` và assert cả hai job status `success`; deploy code chỉ sau CI gate, **data publish** chỉ sau runtime DQ attestation và governance gate.
3. `continue-on-error` có thể làm kết quả job được xem là success tùy platform semantics, dù step SQL fail; do đó phải bỏ với mandatory tests và enforce step exit codes.
4. Dùng `DO $$ ... RAISE EXCEPTION ... $$;` khi có discrepancy, và `psql -X -v ON_ERROR_STOP=1 -f ...`; ngoài ra assert số tests executed > 0.
5. **PR CI** chạy synthetic fixture/schema/SQL integration. **Staging/prepublish** kiểm source manifest, keysets và reference snapshot thật theo quyền. **Publish** dùng release service có quyền, verified attestation và atomic snapshot pointer/CAS.
6. PR job không có prod secrets; protected environment và approvals/OIDC short-lived credentials cho CD sau merge/verification. Không để forked PR gọi deployment với quyền cao.
7. Pin `commit SHA, image/artifact digest, policy digest, input/reference/output snapshot IDs, evaluation ID`; release service so attestation đúng phiên bản và chưa hết hiệu lực.
8. **0 tests** nghĩa là runner có thể cấu hình sai hoặc bài kiểm bị skip; không chứng minh chức năng gì. CI policy phải fail khi missing mandatory tests.

### Đáp án D — Source và timeliness

1. Gateway keyset coverage `1000/1000=100%`; usable coverage `995/1000=99,5%`; bank keyset coverage `980/1000=98%` trước backfill. Các tỷ lệ theo **logical IDs**, không receipts.
2. Có 20 exact retries tạo 20 physical receipts thêm mà không tạo thêm current business IDs. `1020/1000` không phải completeness; số 102% chỉ là receipt count/expected keys **sai đơn vị**.
3. `20 bank missing IDs` là **confirmed completeness failure** nếu manifest có thẩm quyền đầy đủ. `CHECK_ERROR` ở amount reconciliation là **chưa xác minh accuracy**, không chứng minh số amount sai. Không gộp thành 21 incidents hoặc 20+1 invalid events.
4. **Không tự động.** Cần kiểm input snapshot mới, exact bank keyset, amounts, mandatory rule coverage, permission/security và candidate release. Nếu backfill làm thay input version, tạo evaluation mới và restatement nếu sản phẩm đã công bố.
5. Current bank keyset coverage có thể lên **100%** ở snapshot 10:00, nhưng **on-time at 08:00** vẫn FAIL nếu source chưa đủ vào deadline. Lưu original ready/deadline-as-of.
6. Required source registry/manifest expectation, heartbeats, checkpoint/watermark và business calendar; không chỉ query `GROUP BY` trên raw rows đã thấy.
7. Nếu verified COMPLETE expected0 và observed0, trạng thái `COMPLETE_ZERO` theo scope; **0/0=N/A** đối với tỷ lệ record; không nói 100% do không có mẫu số.
8. Theo dõi required-source coverage, expected vs observed keys, duplicate receipt rates, completed/expected mandatory rules, CHECK_ERROR/PENDING counts, per-key amount mismatches, source/ready lag và incident/owner alerts.

### Đáp án E — Canary và rollback

1. Count bằng nhau vẫn có thể có **per-key wrong values**, fanout 2× ở một số customers và drop 2× ở nơi khác, hoặc wrong tenant matches. Cần keyset, multiplicity và customer valid-time match checks.
2. Với mỗi order key, kiểm `COUNT(valid customer matches)=1` tại as-of; `HAVING COUNT(*)<>1 OR COUNT(customer_key)<>1` sau LEFT JOIN, đồng thời expected/actual order keys. Dimension SCD không được có hai valid intervals chồng tại cùng effective date nếu contract chỉ cho một.
3. So `T_v1(S1,P1,R1)` với `T_v2(S1,P1,R1)` để cô lập code effect; sau đó `T_v2(S1,P1,R1)` vs `T_v2(S2,P1,R1)` cho source effect. Nếu policy/reference đổi, phân tích thêm với cùng inputs.
4. Currency exponent/source minor-unit policy, decimal precision, rounding, sign, nullability, VAT/discount semantics và per-key equivalence; không áp `/100` đồng loạt cho mọi currency.
5. Nếu v2 chưa publish và nguyên nhân là data/reference outage, có thể giữ code và **không promote candidate**. Nếu code mới làm sai/ảnh hưởng service, rollback code hoặc fix forward theo compatibility; nếu data đã phát hành, cân nhắc snapshot rollback/restatement.
6. Thực hiện **expand–migrate–contract**, forward-fix hoặc restore/recovery plan; không tự rollback migration phá dữ liệu/consumer schema.
7. Không. Active pointer đổi chỉ ảnh hưởng read data version; payment/email external effects đã xảy ra cần provider reconciliation/compensation theo quyền và business ledger.
8. Canary scope/tenant/source đã đo đủ, mandatory test coverage đạt, không có critical findings, values/keysets đúng theo contract; đồng thời xác minh performance/backpressure và operation side effects/permissions trước mở rộng.

### Đáp án F — Idempotency và quyền

1. `published_at=NULL` nghĩa là publisher chưa có **bằng chứng ghi nhận delivered bền vững** trong sổ của nó; **không** chứng minh Kafka/consumer/provider chưa nhận event.
2. Không. Operation ID mới có thể khiến provider coi retry là **lệnh khác** và double-charge. Retry cần stable operation identity/idempotency token theo protocol.
3. Kafka transactions có thể atomic với Kafka output/offsets theo phạm vi Kafka; PostgreSQL outbox và external API không tự nằm trong transaction ấy. Cần inbox/outbox + reconciliation.
4. Broker/receipt identity theo full coordinates; outbox routing event ID ổn định theo case/evaluation/event type; consumer inbox theo routing event ID; **business effect ledger** theo `(tenant,operation_type,business_operation_id)`. Không suy event ID = payment operation ID.
5. `UNKNOWN_EFFECT`; trước retry đối soát provider status, ledger, idempotency token và business operation history. Không dùng token mới vì một HTTP timeout.
6. Privacy/suppression gate trước đọc raw archive không được phép, trước reprocess, trước release và downstream publish; xử lý deletion/backup/retention phù hợp.
7. Không. Attestation gắn `snapshot, build, policy, sources, reference, permissions` và verification-as-of; snapshot hôm nay hoặc quyền hiện tại có thể khác.
8. Assertions: (a) one logical case/output per event/version; (b) stable outbox delivery ID qua retry; (c) provider stub effect count không vượt business policy; (d) CHECK_ERROR/UNKNOWN_EFFECT không tự PASS; (e) suppression ngăn publish; thêm DB commit/offset failure không làm mất event và không nhân effect.

### Đáp án G — Coverage và critical gate

1. Mandatory expected = **12**; mandatory COMPLETE = **9** (8 PASS +1 FAIL); mandatory PASS = **8**; mandatory chưa COMPLETE = **3** (PENDING, CHECK_ERROR, MISSING_RESULT). Optional 2 PASS **không tăng mandatory PASS**.
2. `8/12≈66,67%` là **tỷ lệ mandatory rules PASS trong expected set**, không phải chất lượng tổng của dữ liệu hoặc phép cho phép release. Ngay cả 11/12 PASS cũng không bù được critical FAIL; hard gates không được làm trung bình.
3. Verdict **BLOCKED_CONFIRMED_FAIL**, đồng thời giữ `PENDING/CHECK_ERROR/MISSING_RESULT` trong reasons; không được bỏ thông tin coverage chỉ vì đã thấy một FAIL.
4. Không. Khi critical đã sửa, các mandatory states chưa đo xong vẫn phải chặn. Chỉ có thể xét release sau revalidation đáng tin cho toàn expected set và source/governance gates.
5. Confirmed data-invalid count là **distinct business keys** có vi phạm giá trị/quan hệ đã xác nhận. Checker failure count là **số rule executions hoặc instances không đo được**. Chúng khác grain, không cộng để gọi “tổng record lỗi”.
6. Mutation 1: thay expected key G104 bằng X999 nhưng giữ output count. Mutation 2: đổi G100 amount−100 và G102 amount+100, aggregate giữ nguyên. Keyset/per-key tests phải bắt.
7. Theo `(scope,snapshot,policy,rule,instance_key)`; nếu expected=10.000 và observed=9.900 instances thì **coverage=99%**, dù một rule ID có result PASS. Không dùng một PASS tổng thay 100 missing instances.
8. Giữ source registry/manifest expected scopes và expected rule instances; báo `source_manifest_coverage`, `mandatory_evaluation_coverage`, `CHECK_ERROR`, `missing_rules`. Khi nguồn hoặc checker mất, hiện `UNKNOWN/INCOMPLETE`, không hiện `0% invalid` làm tín hiệu chất lượng tốt.

## 30. Checklist triển khai DQ gates trong CI/CD

### 30.1. Dữ liệu, rule contract và định danh

- [ ] Có `SERVICE/asset, intended_usage`, business owner, source owner và policy owner rõ ràng.
- [ ] Định nghĩa đúng **sáu chiều chất lượng** và business impact của từng nhóm lỗi.
- [ ] Rule registry có `rule_id/version, expected instances, metric grain, thresholds, unit, applicability, severity, mandatory/hard gate`.
- [ ] Có manifest/expected-source registry độc lập, bao gồm **những nguồn có thể không xuất hiện**.
- [ ] Phân biệt `physical receipt, source event version, current logical event, business operation, curated row, quarantine case`.
- [ ] Business key bao gồm đúng tenant/source namespace; không dùng broker offset hay run ID làm operation ID.
- [ ] Source snapshot, reference snapshot, event-time window, timezone và policy version có thể tái lập.
- [ ] Có nguyên tắc phân biệt `MISSING_PROPERTY/NULL/EMPTY/UNKNOWN` nếu fields/arrays cần kiểm.
- [ ] Không gộp đơn vị: VND/USD, minor/major currency units, event count/receipt count, byte/row count.

### 30.2. Pull request và build CI

- [ ] Build/compile và Java unit tests thật sự được **test runner phát hiện**.
- [ ] CI fail nếu không có mandatory tests hoặc `tests executed=0`.
- [ ] Schema compatibility, contract lint và dependency/security scanning nằm trong required checks.
- [ ] Có golden fixtures độc lập với transformation implementation under test.
- [ ] Có SQL fixtures chạy trên PostgreSQL version/dialect tương thích và test migration.
- [ ] SQL violations dùng assertions có **nonzero exit**, `psql -v ON_ERROR_STOP=1`.
- [ ] Không dùng `continue-on-error`/`|| true` cho mandatory tests.
- [ ] Có test keyset hai hướng, uniqueness/multiplicity và per-key values; aggregate chỉ là một lớp bổ sung.
- [ ] Có metamorphic tests với preconditions: exact retry, shuffle, revision correction, partition merge.
- [ ] Mutation tests phát hiện row drop, duplicate, wrong amount, wrong tenant join và skipped mandatory rule.
- [ ] PR không tin cậy chỉ có synthetic fixtures/ephemeral credentials; không cấp quyền prod.
- [ ] Required jobs/cancellation/skipped statuses không bị coi success.

### 30.3. Build artifact và schema migration

- [ ] Đóng gói artifact có **immutable commit SHA/digest**, không phụ thuộc tag `latest` thay đổi.
- [ ] Khóa dependency/plugin/action versions theo supply-chain policy.
- [ ] Migration forward/backward/read compatibility được kiểm trên dữ liệu hợp lệ/sai kiểu.
- [ ] Phân biệt schema valid với **semantic accuracy**, đặc biệt đơn vị/rounding/currency.
- [ ] Có kế hoạch expand–migrate–contract hoặc forward-fix nếu migration không thể đảo ngược.
- [ ] Tài khoản CI migration/test không có quyền sửa dữ liệu production ngoài phạm vi được duyệt.

### 30.4. Runtime data verification trước publish

- [ ] Candidate snapshot được tạo trong staging/shadow, **không tự ghi đè bản đang phục vụ**.
- [ ] Required source manifests COMPLETE, keyset/expected counts và timeliness-as-of có bằng chứng.
- [ ] Có coverage của mỗi expected mandatory rule và expected rule instance.
- [ ] `PASS/FAIL/PENDING/CHECK_ERROR/MISSING_RESULT/NOT_APPLICABLE/SUPPRESSED` có semantics riêng.
- [ ] SQL/Java validator outages không được chuyển thành PASS hoặc confirmed invalid data.
- [ ] Có kiểm no missing/extra keys, duplicate current events, per-key amount/currency và reference consistency.
- [ ] Dữ liệu bị filter/reject/quarantine/hold có decision coverage và raw/evidence refs.
- [ ] Có critical hard gates, không cho warning/quality score bù confirmed violation.
- [ ] Shadow/canary dùng **cùng input/reference/policy scope** khi so code versions.
- [ ] Không kích hoạt external business side effects từ shadow-run.
- [ ] Canary mở rộng theo cohorts/tenant/source có điều kiện, không lấy 1% làm proof toàn bộ.

### 30.5. Release, governance và reliability

- [ ] Quality attestation gắn `build, source, reference, candidate snapshot, policy, evaluation_id, as-of`.
- [ ] Attestation do trusted verifier tạo, không tin một file `green.json` trong PR.
- [ ] Release service kiểm authorization, privacy, suppression và approved exceptions còn hiệu lực.
- [ ] Atomic publish dùng manifest/pointer/CAS với rollback trên affected rows=0.
- [ ] Deploy code và publish data là **hai quyết định riêng**.
- [ ] Last-known-good snapshot được giữ khi source chưa ready/validator CHECK_ERROR.
- [ ] Có cơ chế idempotent inbox/outbox, stable business operation key và reconciliation với external provider.
- [ ] Retry bounded, backoff, dead-letter/quarantine ownership và incident escalation.
- [ ] Backfill/reprocess không xóa historical timeliness breach hoặc audit evidence.
- [ ] Có runbook cho code rollback, data snapshot rollback và restatement/forward-fix.
- [ ] Không đưa PII/credentials/raw sensitive payload vào CI logs, metrics hoặc error topic chia sẻ.

### 30.6. Giám sát và cải tiến

- [ ] Dashboard hiển thị **expected sources, observed source scopes, logical keys, retries và missing IDs**.
- [ ] Dashboard hiển thị **mandatory verification coverage**, CHECK_ERROR, PENDING và MISSING_RESULT.
- [ ] Có per-currency control totals, per-key mismatches, duplicate effects, quarantine backlog/SLA.
- [ ] Có canary/shadow deltas, policy/code/source drift explanation và source snapshot skew.
- [ ] Có last-known-good age và freshness của attestation.
- [ ] Có cảnh báo/quyền owner cho critical cases, source outage, checker outage, privacy incident.
- [ ] Có bộ **chaos/crash tests** trước rollout: DB commit/offset fail, outbox duplicate delivery, provider UNKNOWN_EFFECT, concurrent promotion.
- [ ] Có bằng chứng CI test count >0, mutation test sensitivity và review các uncovered risks.
- [ ] Runbooks được tập dượt, có postmortem và regression fixture sau mỗi incident nghiêm trọng.

## 31. Lộ trình thực hành theo ba mức trưởng thành

| Mức | Phạm vi | Điều kiện tối thiểu | Bước nâng cấp |
| --- | --- | --- | --- |
| **Cơ bản** | Java/SQL unit + schema fixtures trong PR. | CI job fail rõ khi SQL assertion fail, tests discovered >0. | Thêm independent oracle và test source missing. |
| **Có kiểm soát** | Mandatory registry + runtime source/snapshot reconciliation. | Release không mở khi PENDING/CHECK_ERROR/MISSING_RESULT hoặc hard FAIL. | Thêm versioned attestation và shadow/canary. |
| **Đáng tin cậy ở production** | Immutable artifacts, governed atomic data publication, rollback/restatement, security/side-effect controls. | No stale/wrong artifact/snapshot publish, lineage + audit và proactive monitoring. | Continuous improvement qua incidents, drift, mutation/chaos tests. |

Đừng cố tích hợp một nền tảng DQ khổng lồ trước khi xác định **grain, source expectation, mandatory rules và exit status**. Một quy tắc nhỏ nhưng được đo đúng scope, có owner và thực sự chặn release khi thất bại có giá trị hơn nhiều biểu đồ “100% PASS” khi checker không chạy.

### 31.1. Mini-project gợi ý cho người học

Thực hiện trên một repository test cô lập, không dùng dữ liệu production:

1. Tạo `payment fixture` có ít nhất 8 receipts, một exact retry, một correction và hai invalid events.
2. Viết một transformation tham chiếu Java hoặc SQL; tạo curated/quarantine output với stable business identities.
3. Viết expected oracle **độc lập** và SQL assertions bắt missing/extra, per-key amount và route coverage.
4. Tạo quality gate Java với expected registry; thêm test `MISSING_RESULT` và `CHECK_ERROR`.
5. Cấu hình CI jobs Java và PostgreSQL service. Khi cố ý đổi một amount, workflow bắt buộc **đỏ**.
6. Mô phỏng source bank vắng mặt ở runtime; CI của code **vẫn có thể xanh**, nhưng data publish **bị chặn**.
7. Mô phỏng source backfill và rerun; lập new candidate snapshot, giữ historical deadline, chỉ promote sau verified attestation.
8. Ghi một báo cáo gồm code digest, policy version, input/output snapshots, rule outcomes, ảnh hưởng nghiệp vụ và quyết định release.

**Tiêu chí hoàn thành:** hệ thống chặn được một biến đổi sai **và** một nguồn thực bị thiếu, trong khi vẫn phân biệt được checker outage với confirmed data error, không lộ PII và không nhân side effects khi replay.

## Ghi nhớ

- **CI xanh không có nghĩa dữ liệu production đạt chất lượng.** CI kiểm thay đổi mã/schema/contract trên fixtures; runtime DQ kiểm nguồn và snapshot thật.
- **Deploy code, tạo candidate và publish dataset là ba sự kiện khác nhau.** Chỉ promotion qua verified gate mới đưa dữ liệu mới vào vùng phục vụ.
- **Expected source registry và expected mandatory-rule registry quyết định mẫu số**; chỉ đếm các nguồn/rules đã xuất hiện dẫn tới false 100% PASS.
- **CHECK_ERROR, PENDING và MISSING_RESULT không phải data FAIL đã xác nhận, nhưng cũng không được PASS.** Gate phát hành phải giữ HOLD/BLOCK và evidence.
- **Một dòng SQL SELECT lỗi chưa làm CI thất bại.** Dùng assertion/`RAISE EXCEPTION` và truyền exit code; không bỏ qua mandatory jobs.
- **So đúng grain và version.** 1.020 physical receipts có thể chỉ đại diện 1.000 logical IDs; correct sums không bảo đảm correct per-key values.
- **Atomic snapshot promotion, attestation và quyền release** bảo vệ khỏi publish sai artifact/snapshot/policy; last-known-good phải được giữ khi candidate chưa đạt.
- **Shadow/canary, rollback, restatement và replay cần kiểm idempotency side effects.** Kafka transaction không tự bao phủ external payment.
- **Historical SLA không được sửa giả** khi source nạp bù muộn; privacy/erasure có thể chặn dữ liệu dù mọi phép DQ khác PASS.
- Với `DATA_QUALITY`, CI/CD đáng tin là chuỗi **build → kiểm chứng → phát hành có điều kiện → giám sát → xử lý sự cố** dựa trên độ **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** cùng bằng chứng có thể kiểm toán.
