# Kiểm thử hồi quy và đánh giá hiệu năng bộ kiểm tra

## Mục tiêu học tập

Trong chương **Thực hành tổng hợp** của dịch vụ **DATA_QUALITY**, một lần sửa bộ kiểm tra có thể làm thay đổi kết quả đánh giá chất lượng dữ liệu hoặc làm pipeline chậm đến mức vi phạm SLA, dù tất cả unit tests cũ đều “xanh”. Bài học này xây dựng một bài thực hành end-to-end về **regression correctness**, **differential testing**, **golden datasets**, **benchmarking** và **quyết định phát hành có bằng chứng** với PostgreSQL và Java 17. Phạm vi chất lượng bao gồm sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, không chỉ kiểm định dạng.

Sau bài này, người học có thể:

1. Xác định baseline v1, candidate v2, contract của quy tắc, source/reference snapshots và mẫu số cần kiểm.
2. Phân biệt **regression test**, **differential test**, **performance test**, **soak/load test** và **quyết định rollout**.
3. Dùng **48 logical events và 9 rules** để tạo **432 kết quả/phiên bản**, **864 kết quả cho cả hai phiên bản** mà không mất UNKNOWN hoặc NOT_APPLICABLE.
4. Kiểm sự thay đổi nghiệp vụ có chủ đích trong Q03 cho nghiệp vụ SALE/REFUND: **6 trường hợp thay đổi đúng**, không có thay đổi bất ngờ ở Q01, Q02, Q04–Q09.
5. Hiểu lý do **tổng PASS/VIOLATION của v1 và v2 giống nhau nhưng kết quả theo record khác nhau**, nên totals-only test là chưa đủ.
6. Thiết kế immutable golden signatures và allowlist cho từng thay đổi đã được phê duyệt, không tự “cập nhật expected” để làm test xanh.
7. Đánh giá Q01 completeness, Q02 validity, Q03 accuracy/domain, Q04 validity, Q05 consistency, Q06 uniqueness, Q07 timeliness, Q08 referential integrity và Q09 ledger accuracy.
8. Viết SQL tạo fixture, evaluator hai phiên bản, kiểm từng event×rule, invariants, thống kê theo batch/source và đối chiếu population.
9. Viết Java 17 so golden vectors, strict-vs-cached evaluation equivalence, deterministic expanded load và benchmark có warm-up.
10. Đo p50/p95, throughput, CPU/heap/GC/DB buffer và phân biệt các số đo thực với ngưỡng SLO mang tính ví dụ.
11. Phát hiện benchmark bị nhiễu bởi JIT, warm cache, test population thay đổi, SQL plan/cast, source skew và garbage collector.
12. Thiết kế release gates gồm correctness **bắt buộc PASS**, reference finality/coverage, error budget, cost/SLO, approval và rollback.

## 1. Bài toán: một bản sửa đúng chức năng vẫn có thể gây sự cố

Giả sử hệ thống kiểm tra `amount_text` của giao dịch. Phiên bản cũ `v1` đánh dấu **mọi amount âm** là lỗi. Business xác nhận cần hỗ trợ loại giao dịch `REFUND`: amount của REFUND **phải âm**, còn `SALE` phải **không âm**. Phiên bản `v2` sửa logic đúng hợp đồng, đồng thời đội kỹ thuật đề xuất tối ưu việc parse decimal để giảm thời gian tính.

Rủi ro nằm ở cả hai hướng:

- Nếu chỉ chạy **test tổng số vi phạm**, v1 và v2 có thể có cùng totals nhưng sai các sự kiện khác nhau.
- Nếu chỉ chạy **test chức năng**, một triển khai parse lại JSON/decimal quá nhiều lần có thể làm p99 latency tăng mạnh.
- Nếu chỉ đo **benchmark**, một đoạn code nhanh nhờ bỏ Q05/Q08/Q09 hoặc bỏ records không parse được sẽ cho số đẹp nhưng chất lượng sai.
- Nếu dùng cùng một hàm tính để vừa tạo “golden expected” vừa tạo actual, lỗi trong hàm đó có thể làm cả hai cùng sai.
- Nếu chuẩn bị dữ liệu sai, đếm physical retries thành logical events hoặc so snapshot khác nhau sẽ tạo regression giả.
- Nếu từ kết quả thử nghiệm lập tức bật chặn, nguồn tham chiếu PENDING và duplicate business keys có thể gây tác động thật trước khi có approval.

**Nguyên tắc:** *correctness/coverage là điều kiện cần; performance improvement không được mua bằng việc làm sai dữ liệu*. Một bộ kiểm tra nhanh hơn nhưng âm thầm bỏ 13 trạng thái không đủ điều kiện so sánh không phải cải tiến.

### 1.1. Tách bốn loại evidence

| Evidence | Trả lời | Không đủ để kết luận |
|---|---|---|
| Golden per-event×rule | Candidate trả đúng disposition theo policy không? | Policy có phù hợp mọi nghiệp vụ thật không? |
| Differential v1→v2 | Những thay đổi nào được phép? | Tất cả thay đổi có được business owner chấp thuận chưa? |
| Population/source reconciliation | Có mất/nhân đôi records và rule outcomes không? | Độ chính xác của reference snapshots |
| Benchmark/SLI | Chi phí thực thi và độ trễ trong điều kiện nào? | Rule có thể chuyển sang chặn production |

### 1.2. Ba chiều thay đổi phải được tách

- **Policy semantics:** `v1` so với `v2`; chỉ Q03 được thay đổi theo approved specification.
- **Execution profile:** `NAIVE` parse lại ở mỗi rule so với `CACHED` parse một lần trên event; trong **cùng phiên bản policy**, kết quả phải hoàn toàn giống nhau.
- **Environment:** máy chạy, SQL plan, JDK/JIT, nguồn dữ liệu, concurrency, reference cache, thông số GC; cần kiểm soát trước khi so thời gian.

Không gọi NAIVE/CACHED là v1/v2 policy để tránh nhầm **thay đổi logic có chủ đích** với **tối ưu thuật toán không được đổi output**.

## 2. Hợp đồng chất lượng của bộ kiểm tra

### 2.1. Grain và authoritative inputs

Mỗi source event có `event_id` duy nhất E001–E048, thuộc một trong ba batch. `order_id` là **business key** có thể thiếu hoặc trùng; `event_id` không thay thế rule uniqueness trên business order. Timestamps được biểu diễn bằng số phút tương đối từ **2026-12-01T00:00:00Z**, tránh phụ thuộc múi giờ hệ thống trong fixture.

| Field | Ý nghĩa |
|---|---|
| `event_id` | ID của logical event/revision giả lập (unique) |
| `batch_id,source_system` | B01 WEB, B02 POS, B03 PARTNER; mỗi nguồn16 events |
| `order_id` | Business order key, có thể NULL/duplicate |
| `transaction_kind` | SALE hoặc REFUND, authoritative context của Q03 |
| `amount_text` | Raw decimal text, không trim/round trước kiểm tra |
| `ledger_amount_text` | Ledger amount raw text ở cùng transaction grain |
| `currency,ledger_currency` | Đồng tiền nguồn và reference |
| `customer_id,customer_ref_exists` | Customer key và kết quả lookup giả lập |
| `reference_state` | FINAL/PENDING cho ledger/customer reference snapshot |
| `event_minute,received_minute` | Số phút tương đối, dùng đo lag |

**Giả định sư phạm:** `customer_ref_exists` và `ledger_amount_text` là kết quả của một lookup snapshot mà thử nghiệm đã đóng băng; **không** được lấy một cờ producer tự khai làm authoritative trong production. Một cửa sổ có thể FINAL nhưng reference accuracy chưa được chứng minh; cần source manifest, as-of joins, owner và audit.

### 2.2. Chín quy tắc và các chiều chất lượng

| ID | Dim | Contract | Khi không đủ bằng chứng |
|---|---|---|---|
| Q01 | Completeness | `order_id` không NULL | NULL → VIOLATION |
| Q02 | Validity | `amount_text` ASCII decimal strict, chính xác scale2 | Malformed → VIOLATION |
| Q03 | Business accuracy | v1: cấm amount âm; v2: SALE≥0, REFUND<0 | Amount invalid → NOT_APPLICABLE_BAD_AMOUNT |
| Q04 | Validity | `currency` thuộc USD/EUR | Ngoài tập → VIOLATION |
| Q05 | Consistency | `currency=ledger_currency` | Reference PENDING → UNKNOWN_REFERENCE |
| Q06 | Uniqueness | `order_id` xuất hiện đúng một lần trong population frozen | NULL → NOT_APPLICABLE_MISSING_KEY |
| Q07 | Timeliness | 0≤received−event≤60 phút | Lag âm → UNKNOWN_CLOCK_SKEW |
| Q08 | Referential | Customer nonnull tồn tại trong FINAL reference | NULL → NOT_APPLICABLE_MISSING_KEY; PENDING → UNKNOWN_REFERENCE |
| Q09 | Accuracy | Amount nguồn = amount ledger, exact NUMERIC scale2 | PENDING → UNKNOWN_REFERENCE; amount lỗi → NOT_APPLICABLE_BAD_AMOUNT |

**Các ngưỡng là minh họa**, không là policy thật. Q06 đếm duplicate theo `order_id` trong **toàn frozen population**. Với multi-tenant/multiple order revisions thực tế, phải thêm tenant/business identity, revision, event-status và active window; không dùng thử nghiệm này để chặn dữ liệu production.

### 2.3. Những trạng thái cần phân biệt

| Status | Ý nghĩa | Có được coi PASS không? |
|---|---|---|
| `PASS` | Thỏa điều kiện quy tắc trong phạm vi so được | Có, riêng rule này |
| `VIOLATION` | Confirmed rule contract breach trên input đủ điều kiện | Không |
| `UNKNOWN_REFERENCE` | Reference chưa FINAL tại cutoff | Không |
| `UNKNOWN_CLOCK_SKEW` | Nhận trước event time, cần điều tra timestamp | Không |
| `NOT_APPLICABLE_BAD_AMOUNT` | Q03/Q09 không so được vì decimal không hợp lệ | Không |
| `NOT_APPLICABLE_MISSING_KEY` | Q06/Q08 không so được vì khóa NULL | Không |
| `EVALUATOR_ERROR` | Lỗi kỹ thuật không trả được disposition | Không, riêng error SLI |

Trong fixture không có EVALUATOR_ERROR; thêm fault injection ở regression để đảm bảo coverage không âm thầm mất.

### 2.4. Sự thay đổi được phê duyệt chỉ nằm ở Q03

| Loại | v1 (bug cũ) | v2 (contract mới) | Số events |
|---|---|---|---:|
| REFUND amount âm | VIOLATION | PASS | 3 |
| REFUND amount dương | PASS | VIOLATION | 3 |
| SALE amount âm | VIOLATION | VIOLATION | 3 |
| Amount invalid | NOT_APPLICABLE_BAD_AMOUNT | Không đổi | 4 |
| Các rules Q01/Q02/Q04..Q09 | Không đổi | Không đổi | Toàn bộ |

Allowlist đúng sáu *event×rule* pairs: E010/Q03, E011/Q03, E026/Q03, E027/Q03, E042/Q03 và E043/Q03. Mỗi thay đổi phải khớp cả **trước và sau**, không chỉ khớp số6.

## 3. Dữ liệu thực hành 48 logical events

### 3.1. Các trường hợp cố ý được cài vào fixture

| Nhóm | Events | Golden behavior |
|---|---|---|
| `order_id=NULL` | E013 | Q01 VIOLATION, Q06 NOT_APPLICABLE_MISSING_KEY |
| Amount raw invalid | E004,E020,E036,E047 | Q02 VIOLATION, Q03/Q09 NOT_APPLICABLE_BAD_AMOUNT (trừ reference PENDING; trong fixture không trùng) |
| SALE âm | E006,E022,E038 | Q03 VIOLATION cả hai phiên bản |
| REFUND âm | E010,E026,E042 | Q03 v1 VIOLATION → v2 PASS |
| REFUND dương | E011,E027,E043 | Q03 v1 PASS → v2 VIOLATION |
| Unsupported currency | E008,E024,E040 | Q04 VIOLATION |
| Mismatch currency khi FINAL | E009,E025,E041 | Q05 VIOLATION |
| Currency mismatch nhưng PENDING | E048 | Q05 UNKNOWN_REFERENCE |
| Order key trùng | E037 và E039 đều `O037` | Q06 VIOLATION trên **cả hai** |
| Arrival lag>60 | E012,E028,E044,E046 | Q07 VIOLATION |
| Arrival trước event | E030 | Q07 UNKNOWN_CLOCK_SKEW |
| Customer key NULL | E014,E031,E045 | Q08 NOT_APPLICABLE_MISSING_KEY |
| Customer ref thiếu khi FINAL | E015,E029,E046 | Q08 VIOLATION |
| Reference PENDING | E016,E032,E043,E048 | Q05/Q08/Q09 UNKNOWN_REFERENCE (theo applicability) |
| Amount khác ledger khi FINAL | E005,E021,E037,E045 | Q09 VIOLATION |
| Ledger amount không hợp lệ | E035 `NaN` | Q09 NOT_APPLICABLE_BAD_AMOUNT |

E043 vừa là **REFUND dương**, vừa có **reference PENDING**. Q03 vẫn kết luận theo `amount_text` và `transaction_kind`, trong khi Q05/Q08/Q09 trả UNKNOWN_REFERENCE. Đây là ví dụ không được gộp mọi rule thành một PASS/FAIL chung.

### 3.2. Source table, đủ 48 records

Ký hiệu `␠` chỉ một dấu cách ở đầu `amount_text` của E047; SQL và Java giữ raw whitespace thật. Chữ T/F ở cột `CustRef` thể hiện boolean lookup giả lập; `Lag` = received−event (phút).

| Event | Source | Order | Kind | Amount raw | Ledger raw | CCY/Ledger | Customer | CustRef | Ref | Lag |
|---|---|---|---|---|---|---|---|---|---|---:|
| E001 | WEB | O001 | SALE | `101.00` | `101.00` | USD/USD | C001 | T | FINAL | 8 |
| E002 | WEB | O002 | SALE | `102.00` | `102.00` | USD/USD | C002 | T | FINAL | 11 |
| E003 | WEB | O003 | SALE | `103.00` | `103.00` | USD/USD | C003 | T | FINAL | 14 |
| E004 | WEB | O004 | SALE | `oops` | `oops` | USD/USD | C004 | T | FINAL | 17 |
| E005 | WEB | O005 | SALE | `105.00` | `106.00` | USD/USD | C005 | T | FINAL | 20 |
| E006 | WEB | O006 | SALE | `-8.00` | `-8.00` | USD/USD | C006 | T | FINAL | 23 |
| E007 | WEB | O007 | SALE | `107.00` | `107.00` | USD/USD | C007 | T | FINAL | 5 |
| E008 | WEB | O008 | SALE | `108.00` | `108.00` | XYZ/XYZ | C008 | T | FINAL | 8 |
| E009 | WEB | O009 | SALE | `109.00` | `109.00` | USD/EUR | C009 | T | FINAL | 11 |
| E010 | WEB | O010 | REFUND | `-5.00` | `-5.00` | USD/USD | C010 | T | FINAL | 14 |
| E011 | WEB | O011 | REFUND | `6.00` | `6.00` | USD/USD | C011 | T | FINAL | 17 |
| E012 | WEB | O012 | SALE | `112.00` | `112.00` | USD/USD | C012 | T | FINAL | 90 |
| E013 | WEB | `NULL` | SALE | `113.00` | `113.00` | USD/USD | C013 | T | FINAL | 23 |
| E014 | WEB | O014 | SALE | `114.00` | `114.00` | USD/USD | — | T | FINAL | 5 |
| E015 | WEB | O015 | SALE | `115.00` | `115.00` | USD/USD | C015 | F | FINAL | 8 |
| E016 | WEB | O016 | SALE | `116.00` | `116.00` | USD/USD | C016 | T | PENDING | 11 |
| E017 | POS | O017 | SALE | `117.00` | `117.00` | USD/USD | C017 | T | FINAL | 14 |
| E018 | POS | O018 | SALE | `118.00` | `118.00` | USD/USD | C018 | T | FINAL | 17 |
| E019 | POS | O019 | SALE | `119.00` | `119.00` | USD/USD | C019 | T | FINAL | 20 |
| E020 | POS | O020 | SALE | `12,34` | `12,34` | USD/USD | C020 | T | FINAL | 23 |
| E021 | POS | O021 | SALE | `121.00` | `120.00` | USD/USD | C021 | T | FINAL | 5 |
| E022 | POS | O022 | SALE | `-3.00` | `-3.00` | USD/USD | C022 | T | FINAL | 8 |
| E023 | POS | O023 | SALE | `123.00` | `123.00` | USD/USD | C023 | T | FINAL | 11 |
| E024 | POS | O024 | SALE | `124.00` | `124.00` | JPY/JPY | C024 | T | FINAL | 14 |
| E025 | POS | O025 | SALE | `125.00` | `125.00` | USD/EUR | C025 | T | FINAL | 17 |
| E026 | POS | O026 | REFUND | `-7.00` | `-7.00` | USD/USD | C026 | T | FINAL | 20 |
| E027 | POS | O027 | REFUND | `8.00` | `8.00` | USD/USD | C027 | T | FINAL | 23 |
| E028 | POS | O028 | SALE | `128.00` | `128.00` | USD/USD | C028 | T | FINAL | 120 |
| E029 | POS | O029 | SALE | `129.00` | `129.00` | USD/USD | C029 | F | FINAL | 8 |
| E030 | POS | O030 | SALE | `130.00` | `130.00` | USD/USD | C030 | T | FINAL | -3 |
| E031 | POS | O031 | SALE | `131.00` | `131.00` | USD/USD | — | T | FINAL | 14 |
| E032 | POS | O032 | SALE | `132.00` | `132.00` | USD/USD | C032 | T | PENDING | 17 |
| E033 | PARTNER | O033 | SALE | `133.00` | `133.00` | USD/USD | C033 | T | FINAL | 20 |
| E034 | PARTNER | O034 | SALE | `134.00` | `134.00` | USD/USD | C034 | T | FINAL | 23 |
| E035 | PARTNER | O035 | SALE | `135.00` | `NaN` | USD/USD | C035 | T | FINAL | 5 |
| E036 | PARTNER | O036 | SALE | `15.005` | `15.005` | USD/USD | C036 | T | FINAL | 8 |
| E037 | PARTNER | O037 | SALE | `137.00` | `140.00` | USD/USD | C037 | T | FINAL | 11 |
| E038 | PARTNER | O038 | SALE | `-5.00` | `-5.00` | USD/USD | C038 | T | FINAL | 14 |
| E039 | PARTNER | O037 | SALE | `139.00` | `139.00` | USD/USD | C039 | T | FINAL | 17 |
| E040 | PARTNER | O040 | SALE | `140.00` | `140.00` | GBP/GBP | C040 | T | FINAL | 20 |
| E041 | PARTNER | O041 | SALE | `141.00` | `141.00` | USD/EUR | C041 | T | FINAL | 23 |
| E042 | PARTNER | O042 | REFUND | `-2.00` | `-2.00` | USD/USD | C042 | T | FINAL | 5 |
| E043 | PARTNER | O043 | REFUND | `3.00` | `3.00` | USD/USD | C043 | T | PENDING | 8 |
| E044 | PARTNER | O044 | SALE | `144.00` | `144.00` | USD/USD | C044 | T | FINAL | 180 |
| E045 | PARTNER | O045 | SALE | `145.00` | `145.01` | USD/USD | — | T | FINAL | 14 |
| E046 | PARTNER | O046 | SALE | `146.00` | `146.00` | USD/USD | C046 | F | FINAL | 61 |
| E047 | PARTNER | O047 | SALE | `␠10.00` | `␠10.00` | USD/USD | C047 | T | FINAL | 20 |
| E048 | PARTNER | O048 | SALE | `148.00` | `148.00` | USD/EUR | C048 | T | PENDING | 23 |

### 3.3. Expected distributions không được suy từ row đã lọc

Tổng source: **48 unique event IDs**, **16 WEB / 16 POS / 16 PARTNER**. Mỗi version có **48×9=432** outcomes, cả hai là **864**. Giai đoạn SHADOW test không có side effect block/publish.

| Status | v1 | v2 |
|---|---:|---:|
| PASS | **376** | **376** |
| VIOLATION | **30** | **30** |
| NOT_APPLICABLE_BAD_AMOUNT | **9** | **9** |
| NOT_APPLICABLE_MISSING_KEY | **4** | **4** |
| UNKNOWN_REFERENCE | **12** | **12** |
| UNKNOWN_CLOCK_SKEW | **1** | **1** |
| **Tổng** | **432** | **432** |

**Điểm bẫy của bài:** tổng statuses v1 và v2 **giống hệt nhau**, thậm chí mỗi batch B01/B02/B03 có totals giống nhau. Nhưng sáu event×Q03 đã thay đổi. Test chỉ `GROUP BY status` sẽ **bỏ lọt regression**.

### 3.4. Expected outcomes theo rule

| Rule | PASS | VIOLATION | Unknown ref | Clock skew | NA bad amount | NA missing key |
|---|---:|---:|---:|---:|---:|---:|
| Q01 | 47 | 1 | 0 | 0 | 0 | 0 |
| Q02 | 44 | 4 | 0 | 0 | 0 | 0 |
| Q03 | 38 | 6 | 0 | 0 | 4 | 0 |
| Q04 | 45 | 3 | 0 | 0 | 0 | 0 |
| Q05 | 41 | 3 | 4 | 0 | 0 | 0 |
| Q06 | 45 | 2 | 0 | 0 | 0 | 1 |
| Q07 | 43 | 4 | 0 | 1 | 0 | 0 |
| Q08 | 38 | 3 | 4 | 0 | 0 | 3 |
| Q09 | 35 | 4 | 4 | 0 | 5 | 0 |
| **Tổng** | **376** | **30** | **12** | **1** | **9** | **4** |

Cột Q03 có cùng counts giữa v1/v2 nhưng **khác event IDs**. Golden test phải khóa both identifier and before/after statuses. Một rule còn có các trạng thái UNKNOWN/NA ở đúng denominator; không tính **30/432** là tỷ lệ lỗi nghiệp vụ duy nhất, vì một event có thể vi phạm nhiều rules.

## 4. Phương pháp kiểm hồi quy ba tầng

### 4.1. Contract invariants

Các bất biến tối thiểu:
- **Input identity:** 48 distinct event IDs và business-grain defined; reference snapshots cố định.
- **Outcome conservation:** 48×9×2=864 và **mỗi event×rule×version đúng một disposition**.
- **Unknown preservation:** E016/E032/E043/E048 không bị tự chuyển sang PASS/VIOLATION cho Q05/Q08/Q09.
- **Nullable precedence:** E013 Q01 VIOLATION nhưng Q06 NOT_APPLICABLE_MISSING_KEY; E014/E031/E045 Q08 không tự PASS.
- **Strict parse:** `12,34`, `15.005`, `oops` và leading space đều invalid, không tự trim/round.
- **Exact comparison:** dùng `NUMERIC`/`BigDecimal`, không tính tiền bằng binary double.
- **Known semantic delta only:** sáu Q03 pairs được phép, **zero unexpected changes**.
- **Optimization parity:** NAIVE và CACHED phải có same statuses trên mọi source record/rule trong cùng version.
- **Metrics integrity:** malformed/source coverage gaps làm giảm coverage hoặc tăng error metric, không giảm denominator.
- **No shadow side effects:** executor thử nghiệm chỉ return outcomes và diagnostics.

### 4.2. Các lớp thử nghiệm

| Lớp | Test | Output |
|---|---|---|
| Unit/golden | Input biên decimal, NULL, REFUND, duplicate | Exact status per Q rule |
| Cross-version | v1 vs v2 | Allowlist sáu authorized deltas, 0 unexpected |
| Cross-language | SQL vs Java | 864 signature outcomes tương đương |
| Metamorphic | Thay thứ tự input, thêm physical retry | Same results sau định nghĩa grain |
| Adversarial | Reference PENDING, timeout, malformed data | Explicit UNKNOWN/ERROR, no false PASS |
| Differential optimization | NAIVE vs CACHED (same policy) | Zero semantic drift |
| Integration | Source manifest → evaluator → evidence sink | Reconcile expected source/outcome keys |
| Performance | Warm-up, repeated runs, scale/load/soak | Measured p50/p95/p99, throughput, environment |
| Release gate | Correctness+coverage+SLO+risk approval | PROMOTE / HOLD / ROLLBACK |

## 5. Thiết lập PostgreSQL: fixture và schema

### 5.1. Chỉ dùng bảng TEMP trong session học tập

Các ví dụ PostgreSQL 14+ ở mục 5–12 dùng một session với `TEMP TABLE/VIEW`, không kết nối vào bảng đơn hàng thật. Thứ tự: tạo dữ liệu → prepared layer → two-version outcomes → golden/diff → benchmark. Nếu mở session mới, chạy lại DDL và fixture.

~~~sql
CREATE TEMP TABLE dq_reg_input (
    event_id TEXT PRIMARY KEY,
    batch_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    order_id TEXT,
    transaction_kind TEXT NOT NULL CHECK (
      transaction_kind IN ('SALE','REFUND')),
    amount_text TEXT,
    ledger_amount_text TEXT,
    currency TEXT NOT NULL,
    ledger_currency TEXT NOT NULL,
    customer_id TEXT,
    customer_ref_exists BOOLEAN NOT NULL,
    reference_state TEXT NOT NULL CHECK (
      reference_state IN ('FINAL','PENDING')),
    event_minute INTEGER NOT NULL,
    received_minute INTEGER NOT NULL
);

INSERT INTO dq_reg_input(
  event_id,batch_id,source_system,order_id,
  transaction_kind,amount_text,ledger_amount_text,
  currency,ledger_currency,customer_id,
  customer_ref_exists,reference_state,
  event_minute,received_minute
) VALUES
    ('E001', 'B01', 'WEB', 'O001', 'SALE', '101.00', '101.00', 'USD', 'USD', 'C001', TRUE, 'FINAL', 0, 8),
    ('E002', 'B01', 'WEB', 'O002', 'SALE', '102.00', '102.00', 'USD', 'USD', 'C002', TRUE, 'FINAL', 10, 21),
    ('E003', 'B01', 'WEB', 'O003', 'SALE', '103.00', '103.00', 'USD', 'USD', 'C003', TRUE, 'FINAL', 20, 34),
    ('E004', 'B01', 'WEB', 'O004', 'SALE', 'oops', 'oops', 'USD', 'USD', 'C004', TRUE, 'FINAL', 30, 47),
    ('E005', 'B01', 'WEB', 'O005', 'SALE', '105.00', '106.00', 'USD', 'USD', 'C005', TRUE, 'FINAL', 40, 60),
    ('E006', 'B01', 'WEB', 'O006', 'SALE', '-8.00', '-8.00', 'USD', 'USD', 'C006', TRUE, 'FINAL', 50, 73),
    ('E007', 'B01', 'WEB', 'O007', 'SALE', '107.00', '107.00', 'USD', 'USD', 'C007', TRUE, 'FINAL', 60, 65),
    ('E008', 'B01', 'WEB', 'O008', 'SALE', '108.00', '108.00', 'XYZ', 'XYZ', 'C008', TRUE, 'FINAL', 70, 78),
    ('E009', 'B01', 'WEB', 'O009', 'SALE', '109.00', '109.00', 'USD', 'EUR', 'C009', TRUE, 'FINAL', 80, 91),
    ('E010', 'B01', 'WEB', 'O010', 'REFUND', '-5.00', '-5.00', 'USD', 'USD', 'C010', TRUE, 'FINAL', 90, 104),
    ('E011', 'B01', 'WEB', 'O011', 'REFUND', '6.00', '6.00', 'USD', 'USD', 'C011', TRUE, 'FINAL', 100, 117),
    ('E012', 'B01', 'WEB', 'O012', 'SALE', '112.00', '112.00', 'USD', 'USD', 'C012', TRUE, 'FINAL', 110, 200),
    ('E013', 'B01', 'WEB', NULL, 'SALE', '113.00', '113.00', 'USD', 'USD', 'C013', TRUE, 'FINAL', 120, 143),
    ('E014', 'B01', 'WEB', 'O014', 'SALE', '114.00', '114.00', 'USD', 'USD', NULL, TRUE, 'FINAL', 130, 135),
    ('E015', 'B01', 'WEB', 'O015', 'SALE', '115.00', '115.00', 'USD', 'USD', 'C015', FALSE, 'FINAL', 140, 148),
    ('E016', 'B01', 'WEB', 'O016', 'SALE', '116.00', '116.00', 'USD', 'USD', 'C016', TRUE, 'PENDING', 150, 161),
    ('E017', 'B02', 'POS', 'O017', 'SALE', '117.00', '117.00', 'USD', 'USD', 'C017', TRUE, 'FINAL', 160, 174),
    ('E018', 'B02', 'POS', 'O018', 'SALE', '118.00', '118.00', 'USD', 'USD', 'C018', TRUE, 'FINAL', 170, 187),
    ('E019', 'B02', 'POS', 'O019', 'SALE', '119.00', '119.00', 'USD', 'USD', 'C019', TRUE, 'FINAL', 180, 200),
    ('E020', 'B02', 'POS', 'O020', 'SALE', '12,34', '12,34', 'USD', 'USD', 'C020', TRUE, 'FINAL', 190, 213),
    ('E021', 'B02', 'POS', 'O021', 'SALE', '121.00', '120.00', 'USD', 'USD', 'C021', TRUE, 'FINAL', 200, 205),
    ('E022', 'B02', 'POS', 'O022', 'SALE', '-3.00', '-3.00', 'USD', 'USD', 'C022', TRUE, 'FINAL', 210, 218),
    ('E023', 'B02', 'POS', 'O023', 'SALE', '123.00', '123.00', 'USD', 'USD', 'C023', TRUE, 'FINAL', 220, 231),
    ('E024', 'B02', 'POS', 'O024', 'SALE', '124.00', '124.00', 'JPY', 'JPY', 'C024', TRUE, 'FINAL', 230, 244),
    ('E025', 'B02', 'POS', 'O025', 'SALE', '125.00', '125.00', 'USD', 'EUR', 'C025', TRUE, 'FINAL', 240, 257),
    ('E026', 'B02', 'POS', 'O026', 'REFUND', '-7.00', '-7.00', 'USD', 'USD', 'C026', TRUE, 'FINAL', 250, 270),
    ('E027', 'B02', 'POS', 'O027', 'REFUND', '8.00', '8.00', 'USD', 'USD', 'C027', TRUE, 'FINAL', 260, 283),
    ('E028', 'B02', 'POS', 'O028', 'SALE', '128.00', '128.00', 'USD', 'USD', 'C028', TRUE, 'FINAL', 270, 390),
    ('E029', 'B02', 'POS', 'O029', 'SALE', '129.00', '129.00', 'USD', 'USD', 'C029', FALSE, 'FINAL', 280, 288),
    ('E030', 'B02', 'POS', 'O030', 'SALE', '130.00', '130.00', 'USD', 'USD', 'C030', TRUE, 'FINAL', 290, 287),
    ('E031', 'B02', 'POS', 'O031', 'SALE', '131.00', '131.00', 'USD', 'USD', NULL, TRUE, 'FINAL', 300, 314),
    ('E032', 'B02', 'POS', 'O032', 'SALE', '132.00', '132.00', 'USD', 'USD', 'C032', TRUE, 'PENDING', 310, 327),
    ('E033', 'B03', 'PARTNER', 'O033', 'SALE', '133.00', '133.00', 'USD', 'USD', 'C033', TRUE, 'FINAL', 320, 340),
    ('E034', 'B03', 'PARTNER', 'O034', 'SALE', '134.00', '134.00', 'USD', 'USD', 'C034', TRUE, 'FINAL', 330, 353),
    ('E035', 'B03', 'PARTNER', 'O035', 'SALE', '135.00', 'NaN', 'USD', 'USD', 'C035', TRUE, 'FINAL', 340, 345),
    ('E036', 'B03', 'PARTNER', 'O036', 'SALE', '15.005', '15.005', 'USD', 'USD', 'C036', TRUE, 'FINAL', 350, 358),
    ('E037', 'B03', 'PARTNER', 'O037', 'SALE', '137.00', '140.00', 'USD', 'USD', 'C037', TRUE, 'FINAL', 360, 371),
    ('E038', 'B03', 'PARTNER', 'O038', 'SALE', '-5.00', '-5.00', 'USD', 'USD', 'C038', TRUE, 'FINAL', 370, 384),
    ('E039', 'B03', 'PARTNER', 'O037', 'SALE', '139.00', '139.00', 'USD', 'USD', 'C039', TRUE, 'FINAL', 380, 397),
    ('E040', 'B03', 'PARTNER', 'O040', 'SALE', '140.00', '140.00', 'GBP', 'GBP', 'C040', TRUE, 'FINAL', 390, 410),
    ('E041', 'B03', 'PARTNER', 'O041', 'SALE', '141.00', '141.00', 'USD', 'EUR', 'C041', TRUE, 'FINAL', 400, 423),
    ('E042', 'B03', 'PARTNER', 'O042', 'REFUND', '-2.00', '-2.00', 'USD', 'USD', 'C042', TRUE, 'FINAL', 410, 415),
    ('E043', 'B03', 'PARTNER', 'O043', 'REFUND', '3.00', '3.00', 'USD', 'USD', 'C043', TRUE, 'PENDING', 420, 428),
    ('E044', 'B03', 'PARTNER', 'O044', 'SALE', '144.00', '144.00', 'USD', 'USD', 'C044', TRUE, 'FINAL', 430, 610),
    ('E045', 'B03', 'PARTNER', 'O045', 'SALE', '145.00', '145.01', 'USD', 'USD', NULL, TRUE, 'FINAL', 440, 454),
    ('E046', 'B03', 'PARTNER', 'O046', 'SALE', '146.00', '146.00', 'USD', 'USD', 'C046', FALSE, 'FINAL', 450, 511),
    ('E047', 'B03', 'PARTNER', 'O047', 'SALE', ' 10.00', ' 10.00', 'USD', 'USD', 'C047', TRUE, 'FINAL', 460, 480),
    ('E048', 'B03', 'PARTNER', 'O048', 'SALE', '148.00', '148.00', 'USD', 'EUR', 'C048', TRUE, 'PENDING', 470, 493);
~~~

**Không** thêm `UNIQUE(order_id)` vào fixture: Q06 cần phát hiện E037/E039 cùng O037 thay vì database không cho nạp. Tính duy nhất của logical source `event_id` khác tính duy nhất của business order `order_id`.

### 5.2. Fixture manifest và bộ rules

~~~sql
CREATE TEMP TABLE dq_reg_manifest (
    batch_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    expected_events INTEGER NOT NULL
       CHECK (expected_events>0),
    source_snapshot TEXT NOT NULL
);

INSERT INTO dq_reg_manifest VALUES
 ('B01','WEB',16,'synthetic-web-final-v1'),
 ('B02','POS',16,'synthetic-pos-final-v1'),
 ('B03','PARTNER',16,'synthetic-partner-final-v1');

CREATE TEMP TABLE dq_reg_rules (
    rule_id TEXT PRIMARY KEY,
    dimension TEXT NOT NULL,
    applicability TEXT NOT NULL,
    severity TEXT NOT NULL
);

INSERT INTO dq_reg_rules VALUES
 ('Q01','completeness','all','HIGH'),
 ('Q02','validity','all','HIGH'),
 ('Q03','business_accuracy','valid_amount','HIGH'),
 ('Q04','validity','all','MEDIUM'),
 ('Q05','consistency','final_reference','HIGH'),
 ('Q06','uniqueness','order_id_not_null','HIGH'),
 ('Q07','timeliness','valid_clock','MEDIUM'),
 ('Q08','referential','customer_id_and_final','HIGH'),
 ('Q09','accuracy','amounts_and_final','HIGH');
~~~

Các manifest/snapshot names là **synthetic fixtures**, không khẳng định source production đã có tính FINAL hoặc đúng authoritative. Production phải đối chiếu file partitions/offsets, reference catalog version, ingestion timestamps và owner.

## 6. PostgreSQL: chuẩn hóa input trước khi chạy rules

### 6.1. Lớp parse độc lập với policy version

Một tối ưu phổ biến là **parse một lần cho mỗi sự kiện**, sau đó reuse trong các rule thay vì mỗi rule tự cast riêng. Tuy nhiên phải giữ nguyên semantic, reason và precedence.

~~~sql
CREATE TEMP VIEW dq_reg_parse AS
WITH lexical AS (
 SELECT
   e.*,
   (
     e.amount_text IS NOT NULL
     AND char_length(e.amount_text)<=48
     AND e.amount_text ~
       '^[+-]?(0|[1-9][0-9]*)([.][0-9]+)?$'
   ) AS amount_lexical,
   (
     e.ledger_amount_text IS NOT NULL
     AND char_length(e.ledger_amount_text)<=48
     AND e.ledger_amount_text ~
       '^[+-]?(0|[1-9][0-9]*)([.][0-9]+)?$'
   ) AS ledger_lexical,
   COUNT(*) OVER (PARTITION BY e.order_id)
       AS order_key_count
 FROM dq_reg_input AS e
)
SELECT
  l.*,
  CASE WHEN amount_lexical
     THEN amount_text::NUMERIC
     ELSE NULL::NUMERIC END AS amount_num,
  CASE WHEN ledger_lexical
     THEN ledger_amount_text::NUMERIC
     ELSE NULL::NUMERIC END AS ledger_num
FROM lexical AS l;

CREATE TEMP VIEW dq_reg_ready AS
SELECT
    p.*,
    (
      p.amount_lexical
      AND p.amount_num=TRUNC(p.amount_num,2)
    ) IS TRUE AS amount_valid,
    (
      p.ledger_lexical
      AND p.ledger_num=TRUNC(p.ledger_num,2)
    ) IS TRUE AS ledger_amount_valid,
    p.received_minute-p.event_minute AS lag_minutes
FROM dq_reg_parse AS p;
~~~

**Không** ép input vào `NUMERIC(18,2)` trước khi kiểm. PostgreSQL có thể làm tròn `15.005` sang15.01 và che lỗi scale; `" 10.00"`, `"12,34"`, `"oops"` phải bị nhận diện theo **raw bytes** trước khi normalize. `NUMERIC` giữ độ chính xác thập phân; dùng `DOUBLE PRECISION` để so amount tài chính là sai hướng.

### 6.2. Lưu ý về COUNT() OVER và business key

`COUNT(*) OVER (PARTITION BY order_id)` trả2 cho E037/E039 (O037), và1 cho các order IDs còn lại; NULL nằm ở partition riêng. Trong fixture chỉ có E013 order_id NULL, nên COUNT cho nó bằng1, nhưng Q06 **vẫn trả NOT_APPLICABLE_MISSING_KEY** thay vì PASS. Trong hệ thống thật phải đếm theo business identity (tenant, source, order ID, active revision, thời hạn), chứ không mặc định mọi order cùng text ở hai tenants là duplicate.

## 7. PostgreSQL: cùng một evaluator cho v1 và v2

### 7.1. Sinh outcomes độc lập với action router

~~~sql
CREATE TEMP VIEW dq_reg_outcomes AS
SELECT
    p.event_id,
    p.batch_id,
    p.source_system,
    policy.policy_version,
    verdict.rule_id,
    verdict.status
FROM dq_reg_ready AS p
CROSS JOIN (
    VALUES ('v1'::TEXT),('v2'::TEXT)
) AS policy(policy_version)
CROSS JOIN LATERAL (
    VALUES

    ('Q01'::TEXT,
      CASE WHEN p.order_id IS NULL
        THEN 'VIOLATION' ELSE 'PASS' END),

    ('Q02',
      CASE WHEN NOT p.amount_valid
        THEN 'VIOLATION' ELSE 'PASS' END),

    ('Q03',
      CASE
        WHEN NOT p.amount_valid
          THEN 'NOT_APPLICABLE_BAD_AMOUNT'
        WHEN policy.policy_version='v1'
          THEN CASE WHEN p.amount_num<0
            THEN 'VIOLATION' ELSE 'PASS' END
        WHEN p.transaction_kind='SALE'
          THEN CASE WHEN p.amount_num<0
            THEN 'VIOLATION' ELSE 'PASS' END
        WHEN p.transaction_kind='REFUND'
          THEN CASE WHEN p.amount_num>=0
            THEN 'VIOLATION' ELSE 'PASS' END
        ELSE 'EVALUATOR_ERROR'
      END),

    ('Q04',
      CASE WHEN p.currency IN ('USD','EUR')
        THEN 'PASS' ELSE 'VIOLATION' END),

    ('Q05',
      CASE
        WHEN p.reference_state<>'FINAL'
          THEN 'UNKNOWN_REFERENCE'
        WHEN p.currency IS DISTINCT
             FROM p.ledger_currency
          THEN 'VIOLATION'
        ELSE 'PASS'
      END),

    ('Q06',
      CASE
        WHEN p.order_id IS NULL
          THEN 'NOT_APPLICABLE_MISSING_KEY'
        WHEN p.order_key_count>1
          THEN 'VIOLATION'
        ELSE 'PASS'
      END),

    ('Q07',
      CASE
        WHEN p.lag_minutes<0
          THEN 'UNKNOWN_CLOCK_SKEW'
        WHEN p.lag_minutes>60
          THEN 'VIOLATION'
        ELSE 'PASS'
      END),

    ('Q08',
      CASE
        WHEN p.customer_id IS NULL
          THEN 'NOT_APPLICABLE_MISSING_KEY'
        WHEN p.reference_state<>'FINAL'
          THEN 'UNKNOWN_REFERENCE'
        WHEN NOT p.customer_ref_exists
          THEN 'VIOLATION'
        ELSE 'PASS'
      END),

    ('Q09',
      CASE
        WHEN p.reference_state<>'FINAL'
          THEN 'UNKNOWN_REFERENCE'
        WHEN NOT p.amount_valid
             OR NOT p.ledger_amount_valid
          THEN 'NOT_APPLICABLE_BAD_AMOUNT'
        WHEN p.amount_num<>p.ledger_num
          THEN 'VIOLATION'
        ELSE 'PASS'
      END)
) AS verdict(rule_id,status);
~~~

Bản SQL trên là **hàm đánh giá thuần** theo source fixture, không gọi API chặn/quarantine hay thay publication. `policy_version` được lấy từ trusted cấu hình thử nghiệm; production cần rule/config/artifact signatures, nguồn snapshot FINAL, reason precedence và reviewer approvals.

### 7.2. Kết quả kỳ vọng theo version

~~~sql
SELECT
    policy_version,
    status,
    COUNT(*) AS outcome_count
FROM dq_reg_outcomes
GROUP BY policy_version,status
ORDER BY policy_version,status;
~~~

Cả v1/v2 phải có **376 PASS, 30 VIOLATION, 9 NA_BAD_AMOUNT, 4 NA_MISSING_KEY, 12 UNKNOWN_REFERENCE, 1 UNKNOWN_CLOCK_SKEW**. Kết quả đúng về tổng **không phải** bằng chứng đã pass regression: phải kiểm sáu changed event IDs và 426 unchanged event×rule pairs.

### 7.3. Bảng theo batch để bắt thiếu population

~~~sql
SELECT
    policy_version,batch_id,source_system,status,
    COUNT(*) AS n
FROM dq_reg_outcomes
GROUP BY policy_version,batch_id,source_system,status
ORDER BY policy_version,batch_id,status;
~~~

Tổng theo mỗi version:

| Batch | PASS | VIOLATION | NA bad | NA key | UNKNOWN ref | UNKNOWN clock | Tổng |
|---|---:|---:|---:|---:|---:|---:|---:|
| B01 | 128 | 9 | 2 | 2 | 3 | 0 | 144 |
| B02 | 129 | 8 | 2 | 1 | 3 | 1 | 144 |
| B03 | 119 | 13 | 5 | 1 | 6 | 0 | 144 |
| **Tổng** | **376** | **30** | **9** | **4** | **12** | **1** | **432** |

Mỗi batch có16 input records×9 rules=144 outcomes/phiên bản. Không tự loại Q09 NA/UNKNOWN khỏi denominator 144 khi báo evaluator coverage.

## 8. PostgreSQL: expected deltas phải được phê duyệt

### 8.1. Lưu thay đổi Q03 theo before/after

~~~sql
CREATE TEMP TABLE dq_reg_approved_delta (
    event_id TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    old_status TEXT NOT NULL,
    new_status TEXT NOT NULL,
    approval_ref TEXT NOT NULL,
    PRIMARY KEY(event_id,rule_id)
);

INSERT INTO dq_reg_approved_delta VALUES
 ('E010','Q03','VIOLATION','PASS','SALE_REFUND_POLICY_V2'),
 ('E011','Q03','PASS','VIOLATION','SALE_REFUND_POLICY_V2'),
 ('E026','Q03','VIOLATION','PASS','SALE_REFUND_POLICY_V2'),
 ('E027','Q03','PASS','VIOLATION','SALE_REFUND_POLICY_V2'),
 ('E042','Q03','VIOLATION','PASS','SALE_REFUND_POLICY_V2'),
 ('E043','Q03','PASS','VIOLATION','SALE_REFUND_POLICY_V2');
~~~

Một approval reference trong fixture là string tổng hợp để dạy quy trình; không là phê duyệt production thật.

### 8.2. Actual differences từ full join

~~~sql
CREATE TEMP VIEW dq_reg_actual_delta AS
SELECT
    COALESCE(a.event_id,b.event_id) AS event_id,
    COALESCE(a.rule_id,b.rule_id) AS rule_id,
    a.status AS old_status,
    b.status AS new_status
FROM (
    SELECT event_id,rule_id,status
    FROM dq_reg_outcomes
    WHERE policy_version='v1'
) AS a
FULL OUTER JOIN (
    SELECT event_id,rule_id,status
    FROM dq_reg_outcomes
    WHERE policy_version='v2'
) AS b
  ON a.event_id=b.event_id
 AND a.rule_id=b.rule_id
WHERE a.status IS DISTINCT FROM b.status;
~~~

Full join giúp phát hiện một phiên bản bỏ mất outcome thay vì chỉ so các keys có ở cả hai. Tuy nhiên nếu **cả hai** đều bỏ cùng một key, diff cũng không thấy; vì vậy integrity assertion phải kiểm source×rules×versions riêng.

### 8.3. Expected-vs-actual symmetric difference

~~~sql
SELECT
    COALESCE(e.event_id,a.event_id) AS event_id,
    COALESCE(e.rule_id,a.rule_id) AS rule_id,
    e.old_status AS approved_before,
    a.old_status AS actual_before,
    e.new_status AS approved_after,
    a.new_status AS actual_after
FROM dq_reg_approved_delta AS e
FULL OUTER JOIN dq_reg_actual_delta AS a
  ON e.event_id=a.event_id
 AND e.rule_id=a.rule_id
WHERE e.event_id IS NULL
   OR a.event_id IS NULL
   OR e.old_status IS DISTINCT FROM a.old_status
   OR e.new_status IS DISTINCT FROM a.new_status
ORDER BY event_id,rule_id;
~~~

**Kỳ vọng 0 rows.** Nếu E010/Q03 có actual đổi từ VIOLATION→VIOLATION, query này báo **thiếu expected change**. Nếu Q09 đổi ở bất kỳ event nào, query báo **unexpected change**. Không chỉ `COUNT(diff)=6`: một expected change biến mất và một unexpected change xuất hiện vẫn cho COUNT6.

### 8.4. Kiểm bất biến đối với rules không được sửa

~~~sql
SELECT *
FROM dq_reg_actual_delta
WHERE rule_id<>'Q03'
ORDER BY event_id,rule_id;
~~~

Kỳ vọng **0 rows**. Đây là test chống hồi quy phi chức năng: tối ưu parser mới không được thay currency, uniqueness, freshness, customer FK hoặc money reconciliation.

## 9. PostgreSQL: conservation và golden integrity

### 9.1. Không thiếu input, rule hoặc version

~~~sql
WITH expected AS (
 SELECT
    e.event_id,
    r.rule_id,
    v.policy_version
 FROM dq_reg_input AS e
 CROSS JOIN dq_reg_rules AS r
 CROSS JOIN (VALUES ('v1'::TEXT),('v2'::TEXT))
   AS v(policy_version)
),
bad_cardinality AS (
 SELECT
    e.event_id,e.rule_id,e.policy_version,
    COUNT(a.status) AS actual_outcomes
 FROM expected AS e
 LEFT JOIN dq_reg_outcomes AS a
   ON a.event_id=e.event_id
  AND a.rule_id=e.rule_id
  AND a.policy_version=e.policy_version
 GROUP BY e.event_id,e.rule_id,e.policy_version
 HAVING COUNT(a.status)<>1
),
unexpected AS (
 SELECT a.event_id,a.rule_id,a.policy_version
 FROM dq_reg_outcomes AS a
 WHERE NOT EXISTS (
   SELECT 1 FROM expected AS e
   WHERE e.event_id=a.event_id
     AND e.rule_id=a.rule_id
     AND e.policy_version=a.policy_version
 )
)
SELECT
    (SELECT COUNT(*) FROM expected) AS expected_slots,
    (SELECT COUNT(*) FROM dq_reg_outcomes) AS actual_rows,
    (SELECT COUNT(*) FROM bad_cardinality) AS missing_or_duplicate,
    (SELECT COUNT(*) FROM unexpected) AS extra_keys;
~~~

Kỳ vọng: **expected_slots=864, actual_rows=864, missing_or_duplicate=0, extra_keys=0**. Một kiểm `COUNT(*)=864` đơn lẻ không phát hiện khi một key bị thiếu và key khác bị nhân đôi.

### 9.2. Không đánh tráo distinct business keys và event IDs

~~~sql
SELECT
   COUNT(*) AS source_events,
   COUNT(DISTINCT event_id) AS unique_event_ids,
   COUNT(*) FILTER (WHERE order_id IS NULL)
     AS missing_order_keys,
   COUNT(DISTINCT order_id) AS unique_nonnull_orders,
   COUNT(*) FILTER (WHERE order_id='O037')
     AS duplicated_order_rows
FROM dq_reg_input;
~~~

Kỳ vọng **48 source events, 48 distinct event IDs, 1 NULL order_id, 46 distinct nonnull order IDs, 2 rows of O037**. Trong PostgreSQL, `COUNT(DISTINCT order_id)` **không** tính NULL.

### 9.3. Đối soát manifest và population

~~~sql
SELECT
    m.batch_id,m.source_system,
    m.expected_events,
    COUNT(e.event_id) AS observed_events,
    COUNT(DISTINCT e.event_id) AS unique_events,
    m.expected_events=COUNT(DISTINCT e.event_id)
      AS count_matches
FROM dq_reg_manifest AS m
LEFT JOIN dq_reg_input AS e
  ON e.batch_id=m.batch_id
 AND e.source_system=m.source_system
GROUP BY m.batch_id,m.source_system,m.expected_events
ORDER BY m.batch_id;
~~~

Mỗi batch phải trả observed16/expected16/unique16. Muốn kiểm **manifest thừa/thiếu partition names** ở production, phải so key sets và offsets, không chỉ so count; count bằng nhau vẫn có thể tráo hai logical source IDs.

### 9.4. One-sided counters là chưa đủ

Ví dụ:
- Một Q09 INVALID bị bỏ, một Q09 PASS bị nhân đôi → total 432 không đổi.
- Một REFUND âm đổi từ VIOLATION→PASS và một REFUND dương đổi ngược → PASS/VIOLATION totals không đổi.
- E037/E039 có cùng order key; nếu group by `order_id` rồi giữ một bất kỳ, source 48 thành47, Q06 không còn phát hai duplicates.

Vì vậy kiểm **identity+version+rule+disposition**, rồi mới aggregate; ghi `EVALUATOR_ERROR` nếu không đánh giá được thay vì âm thầm drop.

## 10. PostgreSQL: chỉ số theo quality dimension

### 10.1. Query cho dashboard có mẫu số minh bạch

~~~sql
SELECT
    a.policy_version,
    r.dimension,
    a.status,
    COUNT(*) AS outcome_count
FROM dq_reg_outcomes AS a
JOIN dq_reg_rules AS r
  ON r.rule_id=a.rule_id
GROUP BY a.policy_version,r.dimension,a.status
ORDER BY a.policy_version,r.dimension,a.status;
~~~

Không cộng tổng outcome statuses thành “đơn hàng đúng/sai” nếu một event có nhiều rules. Đối với:
- **Completeness** Q01 chỉ bắt NULL order key.
- **Validity** Q02 và Q04 kiểm schema/value.
- **Accuracy** Q03 sign semantics và Q09 ledger comparison.
- **Consistency** Q05 so source/ledger currency.
- **Uniqueness** Q06 kiểm business key trên frozen source window.
- **Timeliness** Q07 dùng lag trong phút.
- **Referential** Q08 kiểm customer key với snapshot FINAL.

Một Q09 UNKNOWN không thể được gộp vào PASS chỉ vì Q02 PASS: parse đúng không chứng minh amount khớp ledger.

### 10.2. Tỷ lệ có ý nghĩa và cách ghi

Dùng `NULLIF(denominator,0)` để chia, nhưng chú ý:
- `Q09 VIOLATION / (PASS + VIOLATION)` = **4/(35+4)=4/39** trên final comparable cases; có 4 UNKNOWN và 5 NA trên48.
- `Q07 late rate` = **4/(43+4)=4/47** trên cases có clock hợp lệ; E030 CLOCK_SKEW được báo riêng.
- `Q05 mismatch among final comparable` = **3/(41+3)=3/44**, còn4 PENDING.
- `Q03 policy v1 và v2` đều6 VIOLATION, nhưng **khác ID**; không có giá trị khi chỉ báo 6/44.
- `Q06 duplicate violation count2` là **số event rows**, trong khi số business order keys bị trùng là1 (O037).

Người dùng dashboard phải biết mẫu số đang là **source events**, **eligible comparisons**, **rule outcomes** hay **business entities**; tên metric phải phản ánh grain.

## 11. Thiết kế benchmark: đo đúng phép tính, đúng population

### 11.1. Thứ tự bắt buộc trước khi lấy số hiệu năng

1. **Khóa policy/reference version:** v2 phải được xác minh trên golden per-event×rule trước khi đo.
2. **Khóa data shape:** lượng input, phân phối source, malformed, PENDING, duplicates và refund đúng nhau giữa phương án.
3. **Khóa output contract:** cả hai phiên bản execution (NAIVE/CACHED) phải trả cùng **432 outcomes/48 events** hoặc **432.000 outcomes/48.000 events**.
4. **Khóa hardware/software:** JDK, heap, GC, PostgreSQL version, CPU quota, clock, cache policy, parallelism, I/O và runtime flags.
5. **Warm up:** chạy một số vòng để JIT/SQL cache ổn định, nhưng ghi riêng cold-start nếu cold-start là SLO.
6. **Lặp nhiều lần:** ghi raw runs, median, p95/p99 phù hợp sample size, không chỉ một thời gian chạy.
7. **So đồng thời CPU/memory/GC/DB buffers:** throughput tăng nhưng memory/GC hoặc source lag vỡ SLO thì chưa đạt.
8. **Tách synthetic benchmark khỏi production evidence:** fixture cố ý có lặp phân phối để kiểm toán, không đại diện cho mọi business traffic.

### 11.2. Các đơn vị không được đánh tráo

| Đơn vị | Ví dụ | Ý nghĩa |
|---|---|---|
| Source events | 48 hoặc 48.000 | Logical input rows |
| Rule outcomes | 432, 432.000 | Source events×9 rules trong **một** policy version |
| Two-version outcomes | 864, 864.000 | Regression v1+v2, **không** gộp vào sản lượng production |
| End-to-end batch latency | ms/batch | Includes read, prepare, evaluate, outcome emission tùy test boundary |
| Per-rule evaluation time | ns/rule | Microbenchmark; không tự bằng p99 pipeline latency |
| Throughput | source events/s | Cần cùng scope và machine |
| Outcome throughput | rule outcomes/s | Bằng events/s×9 khi đủ coverage |
| Memory | bytes allocated, heap used, GC pause | Không tính từ file byte size |
| SQL plan | buffer hits/read, temp spill, rows, time | Chỉ đo query được EXPLAIN ANALYZE thực sự |

Một báo cáo ghi “candidate nhanh hơn 30%” phải nói **nhanh hơn ở boundary nào**, có bao nhiêu raw repetitions, CI variance và phân phối source. Không đưa số tốc độ giả định thành kết quả đo máy.

## 12. PostgreSQL: tạo tải phóng đại có bảo toàn case mix

### 12.1. 48.000 logical events từ 48 seed events

Tạo 1.000 bản sao **có namespace riêng**, giữ nguyên dữ liệu lỗi theo bản mẫu. Với E037 và E039, cả hai tiếp tục chia sẻ `O037-<replica>` ở **mỗi** replica để giữ đúng duplicate rate. Với E013, order_id vẫn NULL.

~~~sql
CREATE TEMP TABLE dq_reg_perf_input AS
SELECT
   e.event_id || '-' || gs.copy_id::TEXT AS event_id,
   e.batch_id,
   e.source_system,
   CASE WHEN e.order_id IS NULL THEN NULL::TEXT
        ELSE e.order_id || '-' || gs.copy_id::TEXT
   END AS order_id,
   e.transaction_kind,
   e.amount_text,
   e.ledger_amount_text,
   e.currency,
   e.ledger_currency,
   e.customer_id,
   e.customer_ref_exists,
   e.reference_state,
   e.event_minute,
   e.received_minute
FROM dq_reg_input AS e
CROSS JOIN generate_series(1,1000) AS gs(copy_id);

CREATE UNIQUE INDEX dq_reg_perf_event_pk
ON dq_reg_perf_input(event_id);

ANALYZE dq_reg_perf_input;

SELECT
   COUNT(*) AS source_rows,
   COUNT(DISTINCT event_id) AS unique_events,
   COUNT(*) FILTER (WHERE order_id IS NULL)
       AS null_order_rows,
   COUNT(*) FILTER (WHERE order_id LIKE 'O037-%')
       AS duplicated_order_rows
FROM dq_reg_perf_input;
~~~

Kỳ vọng **48.000 source rows**, **48.000 unique events**, **1.000 NULL order rows** và **2.000 rows thuộc 1.000 duplicated O037-copy keys**. Kết quả này kiểm **case mix không vô tình bị mất khi tạo tải**; nó không chứng minh đã đo p95 latency.

### 12.2. Benchmark SQL ở đúng hotspot (parse + window uniqueness)

~~~sql
EXPLAIN (ANALYZE,BUFFERS)
WITH lexical AS (
 SELECT
   event_id,order_id,amount_text,
   COUNT(*) OVER (PARTITION BY order_id)
       AS order_key_count,
   (
     amount_text IS NOT NULL
     AND char_length(amount_text)<=48
     AND amount_text ~
        '^[+-]?(0|[1-9][0-9]*)([.][0-9]+)?$'
   ) AS lexical_ok
 FROM dq_reg_perf_input
), parsed AS (
 SELECT
   event_id,order_id,order_key_count,lexical_ok,
   CASE WHEN lexical_ok
        THEN amount_text::NUMERIC
        ELSE NULL::NUMERIC
   END AS amount_num
 FROM lexical
)
SELECT
   COUNT(*) AS rows_processed,
   COUNT(*) FILTER (
     WHERE order_id IS NULL
   ) AS missing_orders,
   COUNT(*) FILTER (
     WHERE order_id IS NOT NULL
       AND order_key_count>1
   ) AS duplicate_rows,
   COUNT(*) FILTER (
     WHERE NOT (
       lexical_ok
       AND amount_num=TRUNC(amount_num,2)
     ) IS TRUE
   ) AS invalid_amount_rows
FROM parsed;
~~~

Kỳ vọng về **giá trị SQL SELECT** (bất kể thời gian EXPLAIN): `rows_processed=48000`, `missing_orders=1000`, `duplicate_rows=2000`, `invalid_amount_rows=4000`. Bốn seed invalid là E004/E020/E036/E047; lặp1.000 lần thành4.000.

**Phạm vi benchmark này chỉ gồm parse/uniqueness hotspot**, không bao gồm toàn bộ chín rules, reference lookups qua mạng hay downstream sink. Không so thời gian câu EXPLAIN này với Java full-rule run rồi gọi là “PostgreSQL nhanh/chậm hơn Java”: **khác boundary, không so được**.

### 12.3. Tại sao EXPLAIN ANALYZE không phải phép đọc vô hại chung?

Trong ví dụ này câu SELECT read-only nên `EXPLAIN (ANALYZE,BUFFERS)` chỉ thực thi SELECT trên TEMP table. Tuy nhiên với SQL có side effects (DML, function có ghi dữ liệu), **EXPLAIN ANALYZE thực thi thật**, không được chạy tùy tiện trên production. Cần kiểm kế hoạch, rows, buffer read/hits, temp I/O, planning vs execution time và warm/cold cache.

### 12.4. Kiểm plan regression

Giả sử phiên bản mới tạo thêm window sorts/materializations:
- Quan sát số rows/loops, sort method, temp spill.
- So latency trên cùng replica source, cùng PostgreSQL version/config và statistics.
- Kiểm index/partition pruning, schema/data distribution skew.
- Sau data expansion chạy `ANALYZE` để thống kê không quá cũ; **không** dùng 48 rows để quyết định query plan cho 48 triệu rows.
- Giải thích nếu win chỉ đến từ warm cache sau khi run candidate; đổi thứ tự A/B và lặp.

Không tự gán cache hits là throughput tốt; một plan có nhiều buffer hits vẫn có CPU/GC/worker contention.

## 13. SLI/SLO và cách đặt ngưỡng

### 13.1. SLO minh họa, phải được duyệt trước khi benchmark

Một nhóm vận hành có thể chọn **ngưỡng giả định** cho bài thực hành:

| Gate | Ngưỡng minh họa | Kết luận |
|---|---|---|
| Golden regression | 0 mismatch per event×rule×version | HARD GATE |
| Approved v1→v2 delta | Chính xác 6 pairs Q03, đúng before/after | HARD GATE |
| Unexpected delta | 0 | HARD GATE |
| NAIVE↔CACHED parity | 0 mismatch ở cùng policy | HARD GATE |
| Input/evaluation coverage | 100% expected logical keys | HARD GATE |
| Source/ref finality | Theo contract từng rule, không tự PASS khi PENDING | HARD GATE |
| Batch p95 (48k ×9, controlled environment) | Ví dụ ≤ 2.000 ms | Cần đo thực và sign-off |
| End-to-end throughput | Ví dụ ≥ 20.000 source events/s | Cần đo thực và sign-off |
| p99 Kafka/DB source lag | Theo SLA pipeline, ví dụ ≤ 5 phút | Cần monitoring upstream/downstream |
| Peak RSS/heap/GC pause | Trong resource budget được duyệt | Cần measurement |
| Canary false block | 0 confirmed critical false blocks | STOP/Rollback |
| Error budget | Dựa SLO theo dataset/risk, có owner | STOP nếu vượt |

**Không kết luận PASS hiệu năng** chỉ từ tài liệu: không có số measured p95/throughput trong fixture. Chỉ có correctness vectors và **phương pháp** thu số. Các ngưỡng trên có tính minh họa và phụ thuộc năng lực môi trường đo.

### 13.2. SLI đúng mẫu số và phiên bản

- `evaluation_coverage = returned_outcomes / expected_event_rule_slots`, với expected=432 mỗi policy ở fixture.
- `unique_source_coverage = distinct_evaluated_ids / manifest_expected_ids`; nếu manifest thiếu, báo UNKNOWN.
- `rule_violation_rate = confirmed_violations / comparable_rule_evaluations` theo từng rule (tách UNKNOWN/NA).
- `business_impact = blocked/held source records or amount`, không suy từ rule violation count nếu action router vẫn SHADOW.
- `latency_p95/p99` nên đo theo batch/window và source, không trộn hàng nhỏ/lớn rồi so toàn cục.
- `throughput_source = processed_logical_events / seconds`; ghi số threads, batch size, concurrency và outcome count.
- `CPU_ns_per_event` hoặc `bytes_allocated_per_event` phải đo bằng profiler/metrics; không suy từ n dòng code.

### 13.3. p95 từ bảy mẫu không nói lên p99 đáng tin cậy

Nếu chỉ có bảy raw runs:
- Nearest-rank p50 là phần tử thứ4 sau sort.
- Nearest-rank p95 là phần tử thứ7 (max) vì `ceil(0,95×7)=7`.
- p99 cũng là max trên bảy mẫu, **không** tạo được ước lượng tail latency production đáng tin.
- Cần nhiều mẫu/window hơn, kiểm warmup, outliers, periodic GC, interference và confidence intervals khi thực sự dùng để ra quyết định.
- Với load test nên chạy ở nhiều concurrency levels và ghi saturation throughput + p95/p99 under load, không chỉ một bench đơn luồng.

### 13.4. Không so hai profile khi một bên làm ít việc

Nếu CACHED bỏ Q09 khi reference PENDING, còn NAIVE vẫn ghi UNKNOWN_REFERENCE, tổng source count có thể vẫn48. Đó là **semantic coverage regression**, không là speedup hợp lệ. Mỗi measurement phải kèm:
- Count output statuses và hash/checksum;
- Expected 9 dispositions mỗi source;
- Input size/mix và run version;
- JVM/Postgres versions, warmup and repeats;
- Measured p50/p95, memory, CPU/GC, I/O;
- Any error/timeouts/retries/partial decisions.

## 14. Fault injection và metamorphic regression

### 14.1. Input mutation phải có expected change

| Mutation | Golden behavior |
|---|---|
| E001 order_id→NULL | Q01 VIOLATION, Q06 NOT_APPLICABLE_MISSING_KEY |
| E002 amount 102.00→102.005 | Q02 VIOLATION; Q03/Q09 NA_BAD_AMOUNT |
| E003 amount→" 103.00" | Q02 VIOLATION; không auto trim |
| E010 REFUND âm→SALE âm | Q03 v1 VIOLATION, v2 VIOLATION |
| E011 REFUND dương→SALE dương | Q03 v1 PASS, v2 PASS |
| E013 NULL order ID→synthetic valid ID | Q01 PASS và Q06 PASS nếu key unique |
| E037/E039 duplicate→distinct keys | Q06 PASS trên cả hai |
| E016 PENDING→FINAL | Q05/Q08/Q09 re-evaluate theo new source snapshot |
| E030 receive time<event time | Q07 UNKNOWN_CLOCK_SKEW, không VIOLATION/0 lag |
| E035 ledger "NaN"→valid amount | Q09 NA_BAD_AMOUNT→PASS |
| E047 raw leading space→valid raw | Q02 VIOLATION→PASS theo approved normalization |
| E048 PENDING ledger mismatch→FINAL | Q05 UNKNOWN_REFERENCE→VIOLATION |
| Physical replay cùng event ID và revision | Một logical verdict, không đếm đôi |
| Same event ID nhưng payload khác | CONFLICT/hold và provenance, không last-write-wins |
| Reference lookup lỗi/time-out | EVALUATOR_ERROR hoặc UNKNOWN riêng, không PASS |
| Source manifest thiếu1 row | Coverage FAIL dù 47 còn lại PASS |
| Canary routing enabled during regression bench | Test FAIL: evaluator không có quyền block |

Mỗi mutation phải dùng **dataset version riêng** và không sửa golden gốc. Khi sửa business contract hợp lệ, thêm approval reference và expected delta, giữ v1/v2 as-was-known cho audit.

### 14.2. Metamorphic properties

Không phụ thuộc thứ tự physical event input cho Q01–Q09 khi business uniqueness tính trên **full frozen population**. Một số phép biến đổi hữu ích:
1. Đảo thứ tự 48 events → per-ID signatures giữ nguyên.
2. Thêm physical retry giống hệt nhưng dedup theo `event_id+revision` → logical verdicts giữ nguyên.
3. Đổi tên event IDs và order IDs bằng một bijection bảo toàn duplicate grouping → statuses giữ nguyên.
4. Replicate 1.000 namespaces độc lập → 48.000 input, status counts gấp1.000 **nếu** rule scope/reference semantics bất biến.
5. Chuyển `reference_state=FINAL` thành PENDING → Q05/Q08/Q09 phải UNKNOWN theo precedence.
6. Thay amount text có trailing zero (ví dụ `10.000`) → numeric equality và exact scale check cho phép nếu phần thừa chỉ là0.
7. Thay amount text từ `10.000` sang `10.001` → Q02 VIOLATION; không được silent round.

**Lưu ý:** replication với order IDs giữ nguyên thay vì thêm namespace sẽ tạo thousands of duplicates giả và phá Q06. Đó là lỗi thiết kế load generator, không phải kiểm thử đúng.

## 15. Kiến trúc triển khai, kiểm chứng và phê duyệt

### 15.1. Pipeline end-to-end

~~~mermaid
flowchart TD
  A["Frozen source manifest 48 events"] --> B["Parse + immutable evidence"]
  A --> M["Expected golden snapshots"]
  B --> C["Rule evaluator policy v1"]
  B --> D["Rule evaluator policy v2"]
  C --> E["Cross-version delta checker"]
  D --> E
  M --> F["Golden per-event × rule × version"]
  C --> F
  D --> F
  E --> G{"Only approved changes?"}
  F --> H{"Exactly 864 correct outcomes?"}
  G -->|No| I["STOP / regression incident"]
  H -->|No| I
  G -->|Yes| J["Equivalent NAIVE/CACHED evaluation"]
  H -->|Yes| J
  J --> K{"Zero implementation drift?"}
  K -->|No| I
  K -->|Yes| L["Measured performance A/B + load/soak"]
  L --> N{"Approved SLO and risk gates?"}
  N -->|No| O["Hold / optimize / rerun"]
  N -->|Yes| P["Change approval + shadow/canary"]
  P --> Q["Operational SLI/rollback review"]
~~~

### 15.2. Quality gate order

1. Verify manifest/source snapshots and workload identity.
2. Verify strict parser and applicability outcomes.
3. Verify per-event×rule×version golden and correct coverage.
4. Verify only six approved policy changes.
5. Verify NAIVE/CACHED exact same semantics.
6. Measure performance with repeatability and environment metadata.
7. Assess impact to completeness, validity, accuracy, consistency, uniqueness, timeliness and consumers.
8. Obtain owner sign-offs, rollout mode, kill switch, rollback/runbook.
9. Run SHADOW before active blocking; measure would-block vs actually-blocked separately.
10. Canary only with supported source finality/false-positive review/SLO and stop conditions.

Trong fixture, chỉ có **thiết kế phép đo và dữ liệu expected**. Người học phải thực thi trên môi trường thật để xác minh acceptance; tài liệu không tự cung cấp kết quả benchmark hay chữ ký production.

## 16. Test evidence ledger và quyền truy cập

### 16.1. Những field cần có trong một kết quả regression

~~~json
{
  "source_event_id": "E010",
  "source_snapshot": "synthetic-web-final-v1",
  "business_revision": 1,
  "rule_id": "Q03",
  "old_policy_version": "v1",
  "new_policy_version": "v2",
  "old_status": "VIOLATION",
  "new_status": "PASS",
  "approved_delta_ref": "SALE_REFUND_POLICY_V2",
  "diff_type": "APPROVED_SEMANTIC_CHANGE",
  "benchmark_profile": "NOT_MEASURED",
  "applied_business_action": "NONE_TEST_ONLY",
  "source_coverage": "48_of_48",
  "review_state": "SYNTHETIC_CONTRACT_GOLDEN"
}
~~~

Với dữ liệu thật, không ghi raw customer IDs/PII vào metric labels hay logs công cộng. Dùng secure pointers, retention, RBAC và immutable run IDs.

### 16.2. Mọi phép benchmark phải có provenance

| Thuộc tính | Ví dụ cần ghi |
|---|---|
| Run ID, ngày, commit/release hash | Trace tính tái lập |
| JDK/Postgres version | Có thể đổi JIT/optimizer |
| OS/kernel/hardware/CPU quota | Độ trễ và saturation |
| Heap/GC, threads, concurrency | Tải CPU/GC |
| Input manifest, checksum, rows | Same population/case mix |
| Rule/catalog/reference versions | Same semantics |
| Profile NAIVE/CACHED | Same policy under test |
| Warmups, measured trials, raw nanosecond durations | Để tái tính percentile |
| p50/p95/p99 and throughput | Measured, unit clear |
| Memory, CPU, I/O/spill, GC pauses | Resource trade-offs |
| Errors, timeouts, missing results | Không bỏ outcome xấu |
| Risk decision and owners | Approval khác benchmark result |

## 17. Java 17: thực hành hồi quy, hai cấu hình thực thi và benchmark

### 17.1. Ranh giới Java

Class Java 17 dưới đây **không cần thư viện bên thứ ba**; dữ liệu và toàn bộ golden vectors được nhúng để học viên có thể biên dịch độc lập. Nhiệm vụ của nó:

- Parse `amount_text/ledger_amount_text` bằng `BigDecimal` từ **raw String**, chính xác scale2; không qua `double`.
- Tính Q06 trên **frozen population** (Map order_id→count), tránh dùng unique event_id để kiểm business duplicate.
- Chạy v1/v2 và kiểm chữ ký **đủ chín rules trên từng event**, có 48 cặp expected frozen.
- Đối chiếu **NAIVE** (parse lặp trong mỗi rule) với **CACHED** (parse một lần cho mỗi event). Với **cùng policy**, không chấp nhận khác một status nào.
- Khóa allowlist 6 before/after Q03 deltas; không chỉ so tổng statuses.
- Thử input malformed, trailing zeros, refund sign, reference PENDING, clock skew, business duplicate, retry và conflicting event ID.
- Phóng đại lên48.000 logical events bằng cách thêm namespace sao chép, **giữ đúng cặp duplicate O037** trong mỗi replica.
- Đo bằng `System.nanoTime()` với warm-up, lặp và nearest-rank p50/p95, in thời gian **đo được khi chạy**, không bịa trước.

### 17.2. Mã Java 17 tự chứa

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

public final class DqRegressionPerformanceLab {
    private static final String[] RULES={
        "Q01","Q02","Q03","Q04","Q05",
        "Q06","Q07","Q08","Q09"
    };
    private static final Pattern DECIMAL=Pattern.compile(
        "^[+-]?(?:0|[1-9][0-9]*)(?:[.][0-9]+)?$"
    );
    private static volatile long blackhole;

    record Event(
        String id,String batch,String source,
        String orderId,String kind,
        String amountText,String ledgerAmountText,
        String currency,String ledgerCurrency,
        String customerId,boolean customerExists,
        String referenceState,
        int eventMinute,int receivedMinute
    ) {}

    record Parsed(BigDecimal amount,BigDecimal ledger) {}
    record Golden(String oldSig,String newSig) {}

    private static void require(boolean ok,String reason) {
        if (!ok) throw new IllegalStateException(reason);
    }

    static List<Event> source() {
        return List.of(
            new Event("E001", "B01", "WEB", "O001", "SALE", "101.00", "101.00", "USD", "USD", "C001", true, "FINAL", 0, 8),
            new Event("E002", "B01", "WEB", "O002", "SALE", "102.00", "102.00", "USD", "USD", "C002", true, "FINAL", 10, 21),
            new Event("E003", "B01", "WEB", "O003", "SALE", "103.00", "103.00", "USD", "USD", "C003", true, "FINAL", 20, 34),
            new Event("E004", "B01", "WEB", "O004", "SALE", "oops", "oops", "USD", "USD", "C004", true, "FINAL", 30, 47),
            new Event("E005", "B01", "WEB", "O005", "SALE", "105.00", "106.00", "USD", "USD", "C005", true, "FINAL", 40, 60),
            new Event("E006", "B01", "WEB", "O006", "SALE", "-8.00", "-8.00", "USD", "USD", "C006", true, "FINAL", 50, 73),
            new Event("E007", "B01", "WEB", "O007", "SALE", "107.00", "107.00", "USD", "USD", "C007", true, "FINAL", 60, 65),
            new Event("E008", "B01", "WEB", "O008", "SALE", "108.00", "108.00", "XYZ", "XYZ", "C008", true, "FINAL", 70, 78),
            new Event("E009", "B01", "WEB", "O009", "SALE", "109.00", "109.00", "USD", "EUR", "C009", true, "FINAL", 80, 91),
            new Event("E010", "B01", "WEB", "O010", "REFUND", "-5.00", "-5.00", "USD", "USD", "C010", true, "FINAL", 90, 104),
            new Event("E011", "B01", "WEB", "O011", "REFUND", "6.00", "6.00", "USD", "USD", "C011", true, "FINAL", 100, 117),
            new Event("E012", "B01", "WEB", "O012", "SALE", "112.00", "112.00", "USD", "USD", "C012", true, "FINAL", 110, 200),
            new Event("E013", "B01", "WEB", null, "SALE", "113.00", "113.00", "USD", "USD", "C013", true, "FINAL", 120, 143),
            new Event("E014", "B01", "WEB", "O014", "SALE", "114.00", "114.00", "USD", "USD", null, true, "FINAL", 130, 135),
            new Event("E015", "B01", "WEB", "O015", "SALE", "115.00", "115.00", "USD", "USD", "C015", false, "FINAL", 140, 148),
            new Event("E016", "B01", "WEB", "O016", "SALE", "116.00", "116.00", "USD", "USD", "C016", true, "PENDING", 150, 161),
            new Event("E017", "B02", "POS", "O017", "SALE", "117.00", "117.00", "USD", "USD", "C017", true, "FINAL", 160, 174),
            new Event("E018", "B02", "POS", "O018", "SALE", "118.00", "118.00", "USD", "USD", "C018", true, "FINAL", 170, 187),
            new Event("E019", "B02", "POS", "O019", "SALE", "119.00", "119.00", "USD", "USD", "C019", true, "FINAL", 180, 200),
            new Event("E020", "B02", "POS", "O020", "SALE", "12,34", "12,34", "USD", "USD", "C020", true, "FINAL", 190, 213),
            new Event("E021", "B02", "POS", "O021", "SALE", "121.00", "120.00", "USD", "USD", "C021", true, "FINAL", 200, 205),
            new Event("E022", "B02", "POS", "O022", "SALE", "-3.00", "-3.00", "USD", "USD", "C022", true, "FINAL", 210, 218),
            new Event("E023", "B02", "POS", "O023", "SALE", "123.00", "123.00", "USD", "USD", "C023", true, "FINAL", 220, 231),
            new Event("E024", "B02", "POS", "O024", "SALE", "124.00", "124.00", "JPY", "JPY", "C024", true, "FINAL", 230, 244),
            new Event("E025", "B02", "POS", "O025", "SALE", "125.00", "125.00", "USD", "EUR", "C025", true, "FINAL", 240, 257),
            new Event("E026", "B02", "POS", "O026", "REFUND", "-7.00", "-7.00", "USD", "USD", "C026", true, "FINAL", 250, 270),
            new Event("E027", "B02", "POS", "O027", "REFUND", "8.00", "8.00", "USD", "USD", "C027", true, "FINAL", 260, 283),
            new Event("E028", "B02", "POS", "O028", "SALE", "128.00", "128.00", "USD", "USD", "C028", true, "FINAL", 270, 390),
            new Event("E029", "B02", "POS", "O029", "SALE", "129.00", "129.00", "USD", "USD", "C029", false, "FINAL", 280, 288),
            new Event("E030", "B02", "POS", "O030", "SALE", "130.00", "130.00", "USD", "USD", "C030", true, "FINAL", 290, 287),
            new Event("E031", "B02", "POS", "O031", "SALE", "131.00", "131.00", "USD", "USD", null, true, "FINAL", 300, 314),
            new Event("E032", "B02", "POS", "O032", "SALE", "132.00", "132.00", "USD", "USD", "C032", true, "PENDING", 310, 327),
            new Event("E033", "B03", "PARTNER", "O033", "SALE", "133.00", "133.00", "USD", "USD", "C033", true, "FINAL", 320, 340),
            new Event("E034", "B03", "PARTNER", "O034", "SALE", "134.00", "134.00", "USD", "USD", "C034", true, "FINAL", 330, 353),
            new Event("E035", "B03", "PARTNER", "O035", "SALE", "135.00", "NaN", "USD", "USD", "C035", true, "FINAL", 340, 345),
            new Event("E036", "B03", "PARTNER", "O036", "SALE", "15.005", "15.005", "USD", "USD", "C036", true, "FINAL", 350, 358),
            new Event("E037", "B03", "PARTNER", "O037", "SALE", "137.00", "140.00", "USD", "USD", "C037", true, "FINAL", 360, 371),
            new Event("E038", "B03", "PARTNER", "O038", "SALE", "-5.00", "-5.00", "USD", "USD", "C038", true, "FINAL", 370, 384),
            new Event("E039", "B03", "PARTNER", "O037", "SALE", "139.00", "139.00", "USD", "USD", "C039", true, "FINAL", 380, 397),
            new Event("E040", "B03", "PARTNER", "O040", "SALE", "140.00", "140.00", "GBP", "GBP", "C040", true, "FINAL", 390, 410),
            new Event("E041", "B03", "PARTNER", "O041", "SALE", "141.00", "141.00", "USD", "EUR", "C041", true, "FINAL", 400, 423),
            new Event("E042", "B03", "PARTNER", "O042", "REFUND", "-2.00", "-2.00", "USD", "USD", "C042", true, "FINAL", 410, 415),
            new Event("E043", "B03", "PARTNER", "O043", "REFUND", "3.00", "3.00", "USD", "USD", "C043", true, "PENDING", 420, 428),
            new Event("E044", "B03", "PARTNER", "O044", "SALE", "144.00", "144.00", "USD", "USD", "C044", true, "FINAL", 430, 610),
            new Event("E045", "B03", "PARTNER", "O045", "SALE", "145.00", "145.01", "USD", "USD", null, true, "FINAL", 440, 454),
            new Event("E046", "B03", "PARTNER", "O046", "SALE", "146.00", "146.00", "USD", "USD", "C046", false, "FINAL", 450, 511),
            new Event("E047", "B03", "PARTNER", "O047", "SALE", " 10.00", " 10.00", "USD", "USD", "C047", true, "FINAL", 460, 480),
            new Event("E048", "B03", "PARTNER", "O048", "SALE", "148.00", "148.00", "USD", "EUR", "C048", true, "PENDING", 470, 493)
        );
    }

    static Map<String,Golden> golden() {
        Map<String,Golden> m=new LinkedHashMap<>();
        m.put("E001",new Golden("PPPPPPPPP","PPPPPPPPP"));
        m.put("E002",new Golden("PPPPPPPPP","PPPPPPPPP"));
        m.put("E003",new Golden("PPPPPPPPP","PPPPPPPPP"));
        m.put("E004",new Golden("PVAPPPPPA","PVAPPPPPA"));
        m.put("E005",new Golden("PPPPPPPPV","PPPPPPPPV"));
        m.put("E006",new Golden("PPVPPPPPP","PPVPPPPPP"));
        m.put("E007",new Golden("PPPPPPPPP","PPPPPPPPP"));
        m.put("E008",new Golden("PPPVPPPPP","PPPVPPPPP"));
        m.put("E009",new Golden("PPPPVPPPP","PPPPVPPPP"));
        m.put("E010",new Golden("PPVPPPPPP","PPPPPPPPP"));
        m.put("E011",new Golden("PPPPPPPPP","PPVPPPPPP"));
        m.put("E012",new Golden("PPPPPPVPP","PPPPPPVPP"));
        m.put("E013",new Golden("VPPPPMPPP","VPPPPMPPP"));
        m.put("E014",new Golden("PPPPPPPMP","PPPPPPPMP"));
        m.put("E015",new Golden("PPPPPPPVP","PPPPPPPVP"));
        m.put("E016",new Golden("PPPPUPPUU","PPPPUPPUU"));
        m.put("E017",new Golden("PPPPPPPPP","PPPPPPPPP"));
        m.put("E018",new Golden("PPPPPPPPP","PPPPPPPPP"));
        m.put("E019",new Golden("PPPPPPPPP","PPPPPPPPP"));
        m.put("E020",new Golden("PVAPPPPPA","PVAPPPPPA"));
        m.put("E021",new Golden("PPPPPPPPV","PPPPPPPPV"));
        m.put("E022",new Golden("PPVPPPPPP","PPVPPPPPP"));
        m.put("E023",new Golden("PPPPPPPPP","PPPPPPPPP"));
        m.put("E024",new Golden("PPPVPPPPP","PPPVPPPPP"));
        m.put("E025",new Golden("PPPPVPPPP","PPPPVPPPP"));
        m.put("E026",new Golden("PPVPPPPPP","PPPPPPPPP"));
        m.put("E027",new Golden("PPPPPPPPP","PPVPPPPPP"));
        m.put("E028",new Golden("PPPPPPVPP","PPPPPPVPP"));
        m.put("E029",new Golden("PPPPPPPVP","PPPPPPPVP"));
        m.put("E030",new Golden("PPPPPPKPP","PPPPPPKPP"));
        m.put("E031",new Golden("PPPPPPPMP","PPPPPPPMP"));
        m.put("E032",new Golden("PPPPUPPUU","PPPPUPPUU"));
        m.put("E033",new Golden("PPPPPPPPP","PPPPPPPPP"));
        m.put("E034",new Golden("PPPPPPPPP","PPPPPPPPP"));
        m.put("E035",new Golden("PPPPPPPPA","PPPPPPPPA"));
        m.put("E036",new Golden("PVAPPPPPA","PVAPPPPPA"));
        m.put("E037",new Golden("PPPPPVPPV","PPPPPVPPV"));
        m.put("E038",new Golden("PPVPPPPPP","PPVPPPPPP"));
        m.put("E039",new Golden("PPPPPVPPP","PPPPPVPPP"));
        m.put("E040",new Golden("PPPVPPPPP","PPPVPPPPP"));
        m.put("E041",new Golden("PPPPVPPPP","PPPPVPPPP"));
        m.put("E042",new Golden("PPVPPPPPP","PPPPPPPPP"));
        m.put("E043",new Golden("PPPPUPPUU","PPVPUPPUU"));
        m.put("E044",new Golden("PPPPPPVPP","PPPPPPVPP"));
        m.put("E045",new Golden("PPPPPPPMV","PPPPPPPMV"));
        m.put("E046",new Golden("PPPPPPVVP","PPPPPPVVP"));
        m.put("E047",new Golden("PVAPPPPPA","PVAPPPPPA"));
        m.put("E048",new Golden("PPPPUPPUU","PPPPUPPUU"));
        return Map.copyOf(m);
    }

    static Map<String,String> allowedChanges() {
        Map<String,String> m=new LinkedHashMap<>();
        // two symbols: Q03 oldStatus -> Q03 newStatus.
        m.put("E010","VP");
        m.put("E011","PV");
        m.put("E026","VP");
        m.put("E027","PV");
        m.put("E042","VP");
        m.put("E043","PV");
        return Map.copyOf(m);
    }

    static BigDecimal decimalOrNull(String raw) {
        if (raw==null || raw.length()>48
            || !DECIMAL.matcher(raw).matches()) {
            return null;
        }
        try {
            return new BigDecimal(raw).setScale(
                2,RoundingMode.UNNECESSARY);
        } catch (NumberFormatException
                 | ArithmeticException invalid) {
            return null;
        }
    }

    static Parsed prepare(Event e) {
        return new Parsed(
            decimalOrNull(e.amountText()),
            decimalOrNull(e.ledgerAmountText())
        );
    }

    static Map<String,Integer> countOrders(
        List<Event> events
    ) {
        Map<String,Integer> result=new HashMap<>();
        for (Event e:events) {
            if (e.orderId()!=null) {
                result.merge(e.orderId(),1,Integer::sum);
            }
        }
        return result;
    }

    static String assess(
        Event e,Parsed p,String rule,String policy,
        Map<String,Integer> orderCounts
    ) {
        require("v1".equals(policy)||"v2".equals(policy),
            "Unknown policy version");
        return switch(rule) {
            case "Q01" -> e.orderId()==null
                ?"VIOLATION":"PASS";

            case "Q02" -> p.amount()==null
                ?"VIOLATION":"PASS";

            case "Q03" -> {
                if (p.amount()==null) {
                    yield "NOT_APPLICABLE_BAD_AMOUNT";
                }
                if ("v1".equals(policy)) {
                    yield p.amount().signum()<0
                        ?"VIOLATION":"PASS";
                }
                if ("SALE".equals(e.kind())) {
                    yield p.amount().signum()<0
                        ?"VIOLATION":"PASS";
                }
                if ("REFUND".equals(e.kind())) {
                    yield p.amount().signum()>=0
                        ?"VIOLATION":"PASS";
                }
                throw new IllegalStateException(
                    "Unknown trusted transaction kind");
            }

            case "Q04" ->
                ("USD".equals(e.currency())
                 ||"EUR".equals(e.currency()))
                ?"PASS":"VIOLATION";

            case "Q05" ->
                !"FINAL".equals(e.referenceState())
                ?"UNKNOWN_REFERENCE"
                :e.currency().equals(e.ledgerCurrency())
                    ?"PASS":"VIOLATION";

            case "Q06" -> e.orderId()==null
                ?"NOT_APPLICABLE_MISSING_KEY"
                :orderCounts.getOrDefault(e.orderId(),0)>1
                    ?"VIOLATION":"PASS";

            case "Q07" -> {
                long lag=(long)e.receivedMinute()
                    -e.eventMinute();
                yield lag<0
                    ?"UNKNOWN_CLOCK_SKEW"
                    :lag>60?"VIOLATION":"PASS";
            }

            case "Q08" -> e.customerId()==null
                ?"NOT_APPLICABLE_MISSING_KEY"
                :!"FINAL".equals(e.referenceState())
                    ?"UNKNOWN_REFERENCE"
                    :e.customerExists()
                        ?"PASS":"VIOLATION";

            case "Q09" -> {
                if (!"FINAL".equals(e.referenceState())) {
                    yield "UNKNOWN_REFERENCE";
                }
                if (p.amount()==null || p.ledger()==null) {
                    yield "NOT_APPLICABLE_BAD_AMOUNT";
                }
                yield p.amount().compareTo(p.ledger())!=0
                    ?"VIOLATION":"PASS";
            }

            default -> throw new IllegalArgumentException(
                "Unknown rule "+rule);
        };
    }

    static char compact(String status) {
        return switch(status) {
            case "PASS" -> 'P';
            case "VIOLATION" -> 'V';
            case "UNKNOWN_REFERENCE" -> 'U';
            case "UNKNOWN_CLOCK_SKEW" -> 'K';
            case "NOT_APPLICABLE_BAD_AMOUNT" -> 'A';
            case "NOT_APPLICABLE_MISSING_KEY" -> 'M';
            default -> throw new IllegalStateException(
                "Unrecognized evaluation status "+status);
        };
    }

    static String signature(
        Event e,String policy,
        Map<String,Integer> orderCounts,
        boolean cached
    ) {
        Parsed saved=cached?prepare(e):null;
        StringBuilder result=new StringBuilder(RULES.length);
        for (String r:RULES) {
            Parsed p=cached?saved:prepare(e);
            result.append(compact(assess(
                e,p,r,policy,orderCounts)));
        }
        return result.toString();
    }

    // Source IDs are immutable logical identities.
    // Identical physical retries are deduplicated; conflicts reject.
    static List<Event> deduplicate(List<Event> deliveries) {
        Map<String,Event> unique=new LinkedHashMap<>();
        for (Event e:deliveries) {
            Event existing=unique.putIfAbsent(e.id(),e);
            if (existing!=null && !existing.equals(e)) {
                throw new IllegalStateException(
                    "Conflicting payload for "+e.id());
            }
        }
        return List.copyOf(unique.values());
    }

    static void negativeTests(
        List<Event> fixture,Map<String,Integer> counts
    ) {
        Event b=fixture.get(0);

        Event malformed=new Event(
            "X001","TEST","WEB","O001","SALE",
            "15.005","15.005","USD","USD",
            "C001",true,"FINAL",0,1);
        require("VA".equals(
            ""+compact(assess(malformed,prepare(malformed),
                "Q02","v2",counts))
            +compact(assess(malformed,prepare(malformed),
                "Q03","v2",counts))),
            "Invalid scale must not be rounded into PASS");

        Event trailingZero=new Event(
            "X002","TEST","WEB","O002","SALE",
            "10.000","10.000","USD","USD",
            "C002",true,"FINAL",0,1);
        require(decimalOrNull(trailingZero.amountText())
                .compareTo(new BigDecimal("10.00"))==0,
            "Exact trailing-zero normalization");

        Event missingKey=new Event(
            "X003","TEST","WEB",null,"SALE",
            "10.00","10.00","USD","USD",
            null,true,"PENDING",0,1);
        Parsed pk=prepare(missingKey);
        require("VIOLATION".equals(
            assess(missingKey,pk,"Q01","v2",counts))
            && "NOT_APPLICABLE_MISSING_KEY".equals(
                assess(missingKey,pk,"Q06","v2",counts))
            && "NOT_APPLICABLE_MISSING_KEY".equals(
                assess(missingKey,pk,"Q08","v2",counts)),
            "Null key has explicit precedence");

        Event refundNegative=fixture.get(9); // E010
        require("VIOLATION".equals(
            assess(refundNegative,prepare(refundNegative),
                "Q03","v1",counts))
            && "PASS".equals(
                assess(refundNegative,prepare(refundNegative),
                    "Q03","v2",counts)),
            "Approved negative-refund semantic delta");

        Event refundPositive=fixture.get(10); // E011
        require("PASS".equals(
            assess(refundPositive,prepare(refundPositive),
                "Q03","v1",counts))
            && "VIOLATION".equals(
                assess(refundPositive,prepare(refundPositive),
                    "Q03","v2",counts)),
            "Approved positive-refund semantic delta");

        Event clockSkew=fixture.get(29); // E030
        require("UNKNOWN_CLOCK_SKEW".equals(
            assess(clockSkew,prepare(clockSkew),
                "Q07","v2",counts)),
            "Do not silently clamp negative lag to zero");

        Event pending=fixture.get(47); // E048
        require("UNKNOWN_REFERENCE".equals(
            assess(pending,prepare(pending),
                "Q05","v2",counts)),
            "Pending ledger mismatch is not final violation");

        require(counts.getOrDefault("O037",0)==2,
            "Business key duplicates E037 and E039");

        List<Event> retries=new ArrayList<>(fixture);
        retries.add(fixture.get(0));
        require(deduplicate(retries).size()==48,
            "Identical physical replay must not double count");

        Event conflicting=new Event(
            b.id(),b.batch(),b.source(),b.orderId(),b.kind(),
            "999.00",b.ledgerAmountText(),b.currency(),
            b.ledgerCurrency(),b.customerId(),
            b.customerExists(),b.referenceState(),
            b.eventMinute(),b.receivedMinute());
        retries.add(conflicting);
        boolean rejected=false;
        try {
            deduplicate(retries);
        } catch (IllegalStateException expectedConflict) {
            rejected=true;
        }
        require(rejected,
            "Same ID with conflicting payload must reject");
    }

    static void goldenRegression() {
        List<Event> data=source();
        List<Event> unique=deduplicate(data);
        Map<String,Integer> counts=countOrders(unique);
        Map<String,Golden> gold=golden();
        Map<String,String> approved=allowedChanges();

        require(unique.size()==48 && gold.size()==48
                && approved.size()==6,
            "Golden source and approved delta sizes");
        require(counts.getOrDefault("O037",0)==2,
            "Expected duplicate order key");

        Map<Character,Integer> oldCounts=new HashMap<>();
        Map<Character,Integer> newCounts=new HashMap<>();
        Map<String,Integer> byBatch=new HashMap<>();
        Set<String> beforeFlagged=new HashSet<>();
        Set<String> afterFlagged=new HashSet<>();
        int changedPairs=0,unexpected=0,slots=0;

        for (Event e:unique) {
            byBatch.merge(e.batch(),1,Integer::sum);
            Golden g=gold.get(e.id());
            require(g!=null,"Missing gold "+e.id());

            String oldCached=signature(
                e,"v1",counts,true);
            String newCached=signature(
                e,"v2",counts,true);
            require(oldCached.equals(g.oldSig())
                && newCached.equals(g.newSig()),
                "Golden mismatch "+e.id());

            require(oldCached.equals(
                    signature(e,"v1",counts,false))
                && newCached.equals(
                    signature(e,"v2",counts,false)),
                "NAIVE/CACHED mismatch "+e.id());

            slots+=oldCached.length()+newCached.length();

            for (int j=0;j<RULES.length;j++) {
                char oldStatus=oldCached.charAt(j);
                char newStatus=newCached.charAt(j);
                oldCounts.merge(oldStatus,1,Integer::sum);
                newCounts.merge(newStatus,1,Integer::sum);
                if (oldStatus=='V') beforeFlagged.add(e.id());
                if (newStatus=='V') afterFlagged.add(e.id());

                if (oldStatus!=newStatus) {
                    changedPairs++;
                    String expectedChange=approved.get(e.id());
                    boolean valid=j==2
                        && expectedChange!=null
                        && expectedChange.equals(
                            ""+oldStatus+newStatus);
                    if (!valid) unexpected++;
                }
            }
        }

        require(slots==864 && changedPairs==6
                && unexpected==0,
            "Only six Q03 approved changes");
        require(byBatch.get("B01")==16
                && byBatch.get("B02")==16
                && byBatch.get("B03")==16,
            "Expected 16 source events per batch");
        require(beforeFlagged.size()==28
                && afterFlagged.size()==28,
            "Distinct flagged population may be unchanged");

        for (Map<Character,Integer> countsByStatus:
                List.of(oldCounts,newCounts)) {
            require(countsByStatus.getOrDefault('P',0)==376
                && countsByStatus.getOrDefault('V',0)==30
                && countsByStatus.getOrDefault('A',0)==9
                && countsByStatus.getOrDefault('M',0)==4
                && countsByStatus.getOrDefault('U',0)==12
                && countsByStatus.getOrDefault('K',0)==1,
                "Exact per-version status histogram");
        }

        List<Event> reversed=new ArrayList<>(unique);
        Collections.reverse(reversed);
        for (Event e:reversed) {
            require(signature(e,"v2",counts,true).equals(
                    gold.get(e.id()).newSig()),
                "Order-dependent result "+e.id());
        }
        negativeTests(unique,counts);
        System.out.println(
            "golden=PASS source=48 rules=9 versions=2 "
            +"outcomes=864");
        System.out.println(
            "per_version: P=376 V=30 A=9 M=4 U=12 K=1");
        System.out.println(
            "approved_Q03_deltas=6 unexpected_deltas=0");
        System.out.println(
            "NAIVE_vs_CACHED_mismatches=0");
    }

    static List<Event> expand(
        List<Event> seed,int copies
    ) {
        require(copies>0,"Copies must be positive");
        List<Event> large=new ArrayList<>(
            seed.size()*copies);
        for (int c=1;c<=copies;c++) {
            String suffix="-"+c;
            for (Event e:seed) {
                large.add(new Event(
                    e.id()+suffix,e.batch(),e.source(),
                    e.orderId()==null?null:e.orderId()+suffix,
                    e.kind(),e.amountText(),
                    e.ledgerAmountText(),e.currency(),
                    e.ledgerCurrency(),e.customerId(),
                    e.customerExists(),e.referenceState(),
                    e.eventMinute(),e.receivedMinute()));
            }
        }
        return List.copyOf(large);
    }

    static long evaluatedChecksum(
        List<Event> records,String version,boolean cached
    ) {
        Map<String,Integer> orderCounts=countOrders(records);
        long digest=0x1234ABCD5678EF01L;
        for (Event e:records) {
            Parsed p=cached?prepare(e):null;
            for (String rule:RULES) {
                Parsed x=cached?p:prepare(e);
                String status=assess(
                    e,x,rule,version,orderCounts);
                digest=(digest*31L)+compact(status);
            }
        }
        blackhole=digest; // observable sink discourages DCE.
        return digest;
    }

    static long timeOnce(
        List<Event> rows,String version,boolean cached
    ) {
        long start=System.nanoTime();
        evaluatedChecksum(rows,version,cached);
        return System.nanoTime()-start;
    }

    static void report(
        String profile,long[] samples,int events
    ) {
        Arrays.sort(samples);
        int n=samples.length;
        long p50=samples[(int)Math.ceil(0.50*n)-1];
        long p95=samples[(int)Math.ceil(0.95*n)-1];
        double throughput=(events*1_000_000_000.0)/p50;
        System.out.printf(Locale.ROOT,
            "%s p50_ms=%.3f p95_ms=%.3f "
            +"median_events_per_sec=%.1f%n",
            profile,p50/1_000_000.0,
            p95/1_000_000.0,throughput);
    }

    static void benchmark() {
        List<Event> data=expand(source(),1000);
        require(data.size()==48_000,
            "Expanded workload 48k events");
        Map<String,Integer> counts=countOrders(data);
        require(counts.getOrDefault("O037-1",0)==2
                && counts.getOrDefault("O037-1000",0)==2,
            "Every replica preserves business duplicates");

        long a=evaluatedChecksum(data,"v2",false);
        long b=evaluatedChecksum(data,"v2",true);
        require(a==b,
            "Benchmark optimization changes semantics");

        // Warm-up JIT and caches before collecting samples.
        for (int i=0;i<3;i++) {
            timeOnce(data,"v2",i%2==0);
            timeOnce(data,"v2",i%2!=0);
        }

        int trials=7;
        long[] naive=new long[trials];
        long[] cached=new long[trials];
        for (int i=0;i<trials;i++) {
            if ((i&1)==0) {
                naive[i]=timeOnce(data,"v2",false);
                cached[i]=timeOnce(data,"v2",true);
            } else {
                cached[i]=timeOnce(data,"v2",true);
                naive[i]=timeOnce(data,"v2",false);
            }
        }

        System.out.println(
            "benchmark: 48000 source events; "
            +"432000 rule outcomes per measured trial");
        report("NAIVE",naive,data.size());
        report("CACHED",cached,data.size());
        System.out.println(
            "Performance numbers above are measured "
            +"at runtime, not hard-coded acceptance evidence.");
    }

    public static void main(String[] args) {
        goldenRegression();
        benchmark();
    }
}
~~~

### 17.3. Console output: phần nào biết trước?

Phần **deterministic assertions** mong đợi:

~~~text
golden=PASS source=48 rules=9 versions=2 outcomes=864
per_version: P=376 V=30 A=9 M=4 U=12 K=1
approved_Q03_deltas=6 unexpected_deltas=0
NAIVE_vs_CACHED_mismatches=0
benchmark: 48000 source events; 432000 rule outcomes per measured trial
~~~

Các dòng sau bắt đầu bằng `NAIVE p50_ms=...` và `CACHED p50_ms=...` được tính **trong lần chạy thật**; tài liệu **không** điền số liệu đo giả. Có thể lưu nội dung class thành `DqRegressionPerformanceLab.java` và chạy với Java 17 theo quy trình thực hành tại máy học viên.

### 17.4. Vì sao chỉ dùng digest vẫn chưa đủ cho correctness?

Benchmark checksum là **guard nhẹ chống compiler bỏ công việc**, không là golden truth đầy đủ. Trước khi benchmark, code kiểm per-event v1/v2 signatures trên 48 source events và sáu diffs. Với workload expanded, kiểm cả unique IDs và duplicate grouping; nếu đưa code vào production, phải dùng differential tests/spot golden trên expanded input và integrity counts ở output, không dựa duy nhất vào một số hash dễ va chạm.

### 17.5. Vì sao kết quả runtime không tự là SLO pass?

Java demo đo **đánh giá trong bộ nhớ một thread**, không bao gồm Kafka/JDBC/network, reference service, serialization/outbox, checkpoint hoặc consumer publication. Ngay cả khi p50 của profile CACHED giảm, cần:
- Ghi hardware/JDK/heap/GC/config, số warmups và raw trial samples.
- Đo ít nhất p95/p99 dưới concurrency/load đại diện.
- Đo allocation/heap/GC pauses, CPU, source lag và downstream ack SLO.
- Kiểm provenance, idempotency, snapshot finality và business owner approvals.
- Chạy shadow/canary có rollback, không tự bật hard block từ một microbenchmark.

## 18. Phân tích lỗi hồi quy theo nguyên nhân

### 18.1. Bảng chẩn đoán theo trường hợp

| Dấu hiệu | Kiểm tra ưu tiên | Anti-pattern |
|---|---|---|
| PASS/V totals bằng nhau nhưng golden đỏ | Per-event×rule signatures và approved allowlist | Chỉ GROUP BY status |
| E010 v2 Q03 VIOLATION | Transaction_kind REFUND, policy version và sign branch | Đổi expected thành v1 |
| E011 v2 Q03 PASS | Positive REFUND, branch theo business status | Bỏ qua do total30 vẫn đúng |
| E047 Q02 PASS | Raw leading space bị trim trước validation | Sửa fixture để test xanh |
| E036 Q02 PASS | DECIMAL/NUMERIC scale2 bị ROUND trước test | Coi 15.005 hợp lệ |
| E048 Q05 VIOLATION | Reference PENDING vs FINAL precedence | Dùng ledger chưa FINAL |
| E037/E039 Q06 PASS | Đếm business order key O037 trên frozen population | Đếm event_id hoặc local chunks |
| E030 Q07 PASS | Negative lag, clock skew | Clamp lag âm thành0 |
| E045 Q08 PASS | Customer key NULL và NOT_APPLICABLE | Coi NULL là có reference |
| E035 Q09 PASS | Ledger NaN parse and reason code | COALESCE invalid thành0 |
| E005 Q09 PASS | Source/ledger amount mismatch | Chỉ validate numeric format |
| Outcome count thấp | Join/filter/timeouts, missing source outcomes | Gọi output rows là population |
| Outcome count cao | Join fan-out/reference duplicates/replay | DISTINCT để che mất căn nguyên |
| CACHED nhanh nhưng khác statuses | Cache key/parse/scale/reference version | Chấp nhận semantic drift |
| p95 tăng mạnh tại PARTNER | Skew, GC, reference latency | So global median rồi kết luận |

### 18.2. Triage ví dụ E043

E043 là **REFUND amount 3.00**, nên Q03 v1 PASS → v2 VIOLATION. Nhưng reference_state=PENDING nên Q05/Q08/Q09 đều UNKNOWN_REFERENCE. Nếu một implementation trả Q09 PASS:
1. Ghi run/source/policy/reference versions cùng ID an toàn.
2. So per-event SQL và Java expected signatures.
3. Kiểm thứ tự kiểm reference finality trước compare amount.
4. Định vị lỗi evaluator, không sửa golden theo output sai.
5. Rerun toàn864 slots và mutation tests.
6. Kiểm lại benchmark vì fix có thể đổi CPU/latency.
7. Nếu đã rollout, đánh giá partitions/consumers affected và quyết định restatement có quyền.

Golden là **hợp đồng đã khóa** cho fixture; nó không thay business authority thực. Khi business contract thay đổi được duyệt, tạo golden/policy version mới, lưu lịch sử v1/v2 và explicit change reason.

## 19. Benchmark chịu được phản biện

### 19.1. Phân biệt các kiểu thử tải

| Kịch bản | Mục đích |
|---|---|
| Cold-start | Class loading, JIT, plans, cache-warmup |
| Warm steady state | Throughput, p50/p95 với working set ổn định |
| Burst | Queue backlog, saturation, p99, timeouts |
| Load by source | Skew WEB/POS/PARTNER, malformed và PENDING rates |
| High violation ratio | Error ledger/alert writer capacity |
| Reference outage | UNKNOWN/ERROR, fail behavior, timeouts |
| Large payload | Parser CPU, memory, depth limits |
| Replay/backfill | Idempotency và duplicate business-key semantics |
| Slow sink | End-to-end completion, checkpoint age, publication ack |
| Long soak | Heap leaks, GC pauses, resource exhaustion |

48.000 source events trong bài chỉ là **1.000 lần lặp một bộ48 case**, không mô phỏng temporal correlation, true event cardinality hoặc network saturation. Nó hữu ích để lộ lỗi input generator và logic dưới tải có kiểm soát, nhưng chưa phải production acceptance.

### 19.2. Nhiễu và sai lệch trong so A/B

- So **cùng v2 policy** khi đánh giá caching optimization. So v1 với v2 là đo hai semantics khác nhau.
- Khóa CPU quota/heap/GC/concurrency và input manifest.
- Alternating run order hạn chế warm-cache bias; lặp nhiều lần, giữ raw samples.
- Một kết quả p50 nhanh hơn có thể đi kèm p99/GC xấu hơn; đo cả tail.
- Profiler/GC logs và EXPLAIN BUFFERS cần xem công đoạn thực sự tắc.
- So NUMERIC parser SQL với full Java 9-rule benchmark là **khác boundary**, không được công bố speedup cross-language.
- p95 từ7 mẫu là max theo nearest rank, không đủ ổn định để suy tail latency production.
- Nếu một profile bỏ Q09/UNKNOWN/invalid source events, nó **không đạt correctness** dù throughput tăng.

### 19.3. Hash output chưa thay được golden

Benchmark Java có checksum để chống trình biên dịch loại bỏ quá nhiều công việc; hash có thể va chạm và không chỉ ra record nào sai. Trước đo, đối chiếu v1/v2 per-ID signatures, six approval pairs và NAIVE/CACHED parity. Sau khi phóng đại tải, kiểm số source IDs và expected outcome counts; khi đưa vào production cần thêm sample per-key và source-to-output reconciliation.

## 20. Release gates và rollback theo DATA_QUALITY

### 20.1. Correctness là cổng bắt buộc

| Kết quả kiểm | Quyết định |
|---|---|
| Golden vector mismatch | STOP_CORRECTNESS |
| Bất kỳ change ngoài six allowed Q03 pairs | STOP_UNAPPROVED_DELTA |
| Expected slot thiếu/nhân đôi | STOP_COVERAGE |
| UNKNOWN bị đổi thành PASS | STOP_REFERENCE_INTEGRITY |
| NAIVE/CACHED khác statuses | STOP_OPTIMIZATION_DRIFT |
| SQL vs Java khác ở same snapshot | STOP_CROSS_LANGUAGE |
| Chưa đo latency/throughput trên environment approved | HOLD_PERF_NOT_ASSESSED |
| Có đo nhưng không đạt SLO | HOLD_PERF_SLO |
| Correctness/perf đạt nhưng thiếu business approval | HOLD_GOVERNANCE |
| Full gates có đủ evidence và signed approvals | Có thể đề xuất canary, chưa tự enforce |
| Confirmed false block trong canary | ROLLBACK new rule action |

### 20.2. Tối ưu không phá sáu chiều chất lượng

| Quality dimension | Nguy cơ | Guard |
|---|---|---|
| Completeness | Bỏ malformed rows | Manifest và source/outcome conservation |
| Validity | Trim/ROUND raw value để parse nhanh | Q02 strict lexical/scale golden |
| Accuracy | Dùng double hoặc bỏ ledger compare | BigDecimal/NUMERIC và Q03/Q09 |
| Consistency | Cache sai reference snapshot | Versioned Q05/ledger source |
| Uniqueness | Đếm duplicate trong từng partition nhỏ | Full business-key window Q06 |
| Timeliness | Bulk parse làm backlog lâu | Event/process lag Q07 và pipeline SLO |
| Referential integrity | Cache customer exists thiếu tenant/as-of | Q08 và authoritative lookup |

Trong fixture cùng một `reference_state` phục vụ Q05/Q08/Q09 để đơn giản hóa. Production có thể có ledger/customer/reference manifests khác nhau; không gộp chỉ để giảm một lookup nếu hợp đồng không cho phép.

### 20.3. Quy trình release có phanh

1. Khóa source, business rule và reference versions.
2. Chạy toàn golden/delta/parity và coverage tests.
3. Benchmark ở environment đại diện, kiểm p50/p95/p99, throughput và error budgets.
4. Có reviewer, business owner, data steward và platform/SRE approvals.
5. Dùng SHADOW để đo would-block, **không** chặn thêm hoặc tắt legacy controls.
6. Lấy mẫu reviewer cả flagged và passed records, xác minh false blocks.
7. Chạy CANARY nhỏ với assignment ổn định, đo actual exposure và stop triggers.
8. Nếu có confirmed false blocks/SLO breach, rollback **chỉ new-rule actions**.
9. Recovery dữ liệu held/blocked bằng authorized review/replay idempotent.
10. Ghi source-output reconciliations và hậu kiểm sau release.

### 20.4. Khi nào được gọi một phép đo là hoàn tất?

Phải có môi trường và raw performance data, không chỉ đoạn Java in `golden=PASS`. Bộ tài liệu hiện cung cấp **fixture, expected outputs, code và phương pháp**, không có bằng chứng Java/PostgreSQL đã được thực thi, không có số measured p95/throughput và không có production change approval.

## 21. Runbook khi kiểm thử thất bại

### 21.1. Mười lăm bước

1. Tạo incident/run ID, severity, source manifest và owner.
2. Cố định commit/policy/reference/config versions.
3. Đối soát48 distinct input event IDs và3 source cohorts.
4. Kiểm 864 expected rule outcome slots cùng cardinality từng key.
5. Kiểm các golden vectors trước khi so tổng PASS/VIOLATION.
6. Kiểm approved Q03 deltas: 6 expected,0 unexpected.
7. Kiểm Q02 scale, Q05/Q08/Q09 finality, Q06 duplicate, Q07 clock skew.
8. Chạy NAIVE↔CACHED parity trong cùng v2 policy.
9. Kiểm source/replay dedup và conflicting IDs.
10. Nếu correctness pass, phân tích p50/p95 raw runs và input shape.
11. Xem CPU/heap/GC, sort spills, reference cache/timeout và source skew.
12. Rerun với alternating A/B order và cùng hardware/quota.
13. Đánh giá consumer impact, SLO, false-block risk và rollback target.
14. Khắc phục có version, rerun full golden/load/soak thay vì một case.
15. Đóng incident sau owner sign-off, evidence và downstream reconciliation.

### 21.2. Phân công trách nhiệm

| Lỗi | Owner chính |
|---|---|
| Q03 SALE/REFUND policy | Business rule owner, data steward |
| Q02 parse/scale | Data engineering, producer |
| Q05/Q09 ledger FINAL/equality | Ledger/finance source owner |
| Q06 business duplicate identity | Data model/ingestion owner |
| Q07 lag/clock skew | Pipeline/SRE |
| Q08 FK reference | Customer master owner |
| Java cache semantic drift | Java implementation owner |
| SQL optimizer/spill | DBA/performance owner |
| CPU/GC/resource | Platform/SRE |
| Missing reference or reviewer approval | Governance/change owner |
| False block/recovery | Incident commander and business owner |

Nếu chưa có số runtime hoặc approvals, trạng thái đúng là **NOT_MEASURED/HOLD**, không phải PERF_PASS chỉ nhờ Golden assertions thành công.

## 22. Bài tập thực hành A–AD có lời giải

### Bài tập A — Grain của tập nguồn

Có ba batches B01, B02, B03; mỗi batch16 logical source events.

**Lời giải:** Tổng **48 distinct event IDs**. Nếu mỗi message được retry2 lần nhưng logical IDs/revisions không đổi, expected logical input vẫn48, không96.

### Bài tập B — Số evaluation slots

Mỗi sự kiện được đánh giá bằng9 rules trong2 policy versions.

**Lời giải:** \(48\times9\times2=\mathbf{864}\) outcomes; **432/phiên bản**. Không dùng count physical Kafka messages làm denominator.

### Bài tập C — Tổng v1/v2 có chứng minh bằng nhau?

Cả hai policy có376 PASS và30 VIOLATION.

**Lời giải:** Không chứng minh semantic parity: REFUND âm/dương đổi ngược Q03 trên **sáu events**. Bài bắt buộc per-event×rule golden.

### Bài tập D — Sáu thay đổi Q03

E010/E026/E042 là REFUND âm, E011/E027/E043 là REFUND dương.

**Lời giải:** Ba cặp **VIOLATION→PASS**, ba cặp **PASS→VIOLATION**. Đúng6 allowlist pairs và0 unexpected; tổng PASS/VIOLATION có thể vẫn y nguyên.

### Bài tập E — Q03 trên REFUND âm

E010 có REFUND amount -5.00.

**Lời giải:** `v1=VIOLATION` vì policy cũ cấm âm; `v2=PASS` vì contract yêu cầu REFUND âm. Đây là approved semantic change, không phải lỗi.

### Bài tập F — Q03 trên REFUND dương

E011 có REFUND amount 6.00.

**Lời giải:** `v1=PASS`, `v2=VIOLATION`. Nếu v2 vẫn PASS, regression suite cần FAIL dù tổng các lỗi bằng30.

### Bài tập G — Q03 trên SALE âm

E006 là SALE amount -8.00.

**Lời giải:** Cả v1 và v2 đều **VIOLATION**. Q03 chỉ thay đổi semantics REFUND, không hợp pháp hóa SALE âm.

### Bài tập H — Missing business key

E013 có order_id=NULL nhưng event_id=E013 không NULL.

**Lời giải:** Q01 **VIOLATION**; Q06 **NOT_APPLICABLE_MISSING_KEY**. Một event_id kỹ thuật hợp lệ không thay business order_id.

### Bài tập I — Scale mismatch

E036 có amount `15.005`.

**Lời giải:** Q02 **VIOLATION**; Q03 và Q09 **NOT_APPLICABLE_BAD_AMOUNT** (source amount không hợp lệ). Làm tròn `15.005` thành `15.01` trước validation là sai.

### Bài tập J — Raw whitespace

E047 raw amount là một dấu cách rồi `10.00`.

**Lời giải:** Q02 **VIOLATION**, không tự TRIM để PASS. Nếu business contract đổi để cho whitespace, cần rule/golden version mới.

### Bài tập K — Allowed currency khác consistency

E008 có source XYZ và ledger XYZ, reference FINAL.

**Lời giải:** Q04 **VIOLATION** vì XYZ ngoài tập USD/EUR; Q05 **PASS** vì hai giá trị text khớp. Một rule PASS không làm sạch lỗi dimension khác.

### Bài tập L — Cross-system mismatch

E009 source USD nhưng ledger EUR, reference FINAL.

**Lời giải:** Q04 **PASS**, Q05 **VIOLATION**. Kiểm allowed domain không thay kiểm giữa nguồn với ledger.

### Bài tập M — Mismatch nhưng reference PENDING

E048 source USD/ledger EUR, reference PENDING.

**Lời giải:** Q05 **UNKNOWN_REFERENCE**, không VIOLATION tại cutoff này. Cần wait/finalization rồi versioned re-evaluation.

### Bài tập N — Uniqueness theo business order

E037 và E039 có hai event IDs nhưng cùng order_id=O037.

**Lời giải:** Q06 **VIOLATION trên cả hai events**. Một order business key bị trùng, hai event rows bị flag; không đồng nhất số entity keys với row violations.

### Bài tập O — Key counts tổng thể

Tập có48 event IDs, E013 order NULL, E037/E039 cùng O037.

**Lời giải:** `COUNT(DISTINCT event_id)=48`; `COUNT(DISTINCT order_id)=46` (NULL không tính). Có một duplicated business key và hai flagged rows.

### Bài tập P — Clock skew

E030 received_minute=287, event_minute=290.

**Lời giải:** Lag = **-3 phút**, Q07 **UNKNOWN_CLOCK_SKEW**. Không clamp về0 hoặc gọi PASS/VIOLATION trễ.

### Bài tập Q — Timeliness comparable rate

Q07 có4 VIOLATION,43 PASS và1 CLOCK_SKEW.

**Lời giải:** Late rate trên valid-clock comparable = **4/47≈8,51%**, clock skew **1/48** reported riêng. Không gộp clock skew là timely PASS.

### Bài tập R — Customer FK không tìm được

E015 có customer_id=C015, customer_ref_exists=false, ref FINAL.

**Lời giải:** Q08 **VIOLATION**. Tính nonnull của customer ID không bảo đảm tồn tại ở master.

### Bài tập S — Missing customer

E045 có customer_id=NULL, ledger amount khác source amount.

**Lời giải:** Q08 **NOT_APPLICABLE_MISSING_KEY**; Q09 vẫn **VIOLATION** vì reference FINAL, source145.00 khác ledger145.01. Không để lỗi một rule xóa phép đo của rule khác.

### Bài tập T — Ledger amount khác source

E005 amount105.00, ledger106.00, reference FINAL.

**Lời giải:** Q02 **PASS** nhưng Q09 **VIOLATION**. Hợp lệ định dạng không chứng minh chính xác so với sổ cái.

### Bài tập U — Ledger không parse được

E035 có amount135.00, ledger raw `NaN`.

**Lời giải:** Q02 **PASS**, Q09 **NOT_APPLICABLE_BAD_AMOUNT**; không được ép ledger NaN thành0 hoặc so binary floating-point.

### Bài tập V — Accuracy comparable rate

Q09 có4 VIOLATION,35 PASS,4 UNKNOWN_REFERENCE,5 NOT_APPLICABLE_BAD_AMOUNT.

**Lời giải:** Trong **39 comparable** cases, mismatch rate = **4/39≈10,26%**. Báo separately4 UNKNOWN+5 NA trên48 nguồn.

### Bài tập W — Một thay đổi hợp lệ bị mất, một thay đổi lạ xuất hiện

Chỉ kiểm `COUNT(actual_deltas)=6`.

**Lời giải:** Chưa đủ. Có thể thiếu approved E010/Q03 và phát sinh unexpected E005/Q09: count vẫn6. Phải dùng **symmetric difference** cùng before/after status values.

### Bài tập X — Outcome conservation trên batch

Mỗi batch có16 events×9 rules mỗi version.

**Lời giải:** **144 outcomes/batch/version**, **288/batch across two versions**. Nếu chỉ143, phải tìm missing key, không tự bỏ khỏi denominator.

### Bài tập Y — Phóng đại workload

Replicate đủ48 seed events 1.000 lần, đổi event/order namespace theo copy.

**Lời giải:** **48.000 logical events** và **432.000 rule outcomes trong một policy version**. Ở cả hai versions là864.000 outcomes. Tỷ lệ case mix giữ nguyên nếu copy đúng.

### Bài tập Z — Duplicates khi phóng đại

E037/E039 cùng O037 trong mỗi replica.

**Lời giải:** Có **1.000 distinct duplicated business keys** và **2.000 flagged event rows**. Nếu không suffix order ID theo replica, Q06 sẽ thấy 2.000 rows cùng một key và benchmark thay đổi semantics.

### Bài tập AA — Throughput lý thuyết để hiểu đơn vị

Giả sử trong **ví dụ số học, không phải kết quả đo**, xử lý48.000 events mất2,4 giây.

**Lời giải:** \(48000/2.4=\mathbf{20.000}\) source events/s và **180.000 rule outcomes/s** khi 9 rules đầy đủ. Con số này chỉ là bài toán unit conversion, không là benchmark của Java/PostgreSQL.

### Bài tập AB — Nearest-rank p95 bảy trial

Có7 thời gian batch đo thật và đã sắp tăng dần.

**Lời giải:** Index nearest-rank p95 = `ceil(0,95×7)=7`, là **giá trị lớn nhất**. Không tuyên bố đã đo production p99 chính xác từ bảy trial.

### Bài tập AC — Correctness PASS nhưng chưa chạy benchmark

Đã đối chiếu Golden 864 outcomes, nhưng không có p95/throughput đo trên môi trường approved.

**Lời giải:** **HOLD_PERF_NOT_ASSESSED**, không tự ghi PERF_PASS hoặc PROMOTE. Correctness không thay performance measurement hoặc owner approval.

### Bài tập AD — Quyết định tích hợp cuối cùng

Một bài kiểm vừa có six approved Q03 deltas, zero unexpected, coverage432/432 ở v2, NAIVE/CACHED parity, nhưng chưa có review business, benchmark thực và rollback drill.

**Lời giải:** **Không enforce production.** Hoàn tất independent business review, runtime verification, representative load/soak, SLO/error-budget gates và owner approvals; sau đó SHADOW, canary và rollout có kill switch. Không nhầm bước viết bài học với bằng chứng đã thực thi.

## 23. Golden tests G01–G50: hồi quy từng sự kiện

### 23.1. Mã hóa status không làm mất thông tin

Các vector gồm **9 ký tự** theo thứ tự `Q01,Q02,...,Q09`; mỗi ký tự mang **một** status duy nhất:

| Ký hiệu | Status đầy đủ |
|---|---|
| `P` | PASS |
| `V` | VIOLATION |
| `A` | NOT_APPLICABLE_BAD_AMOUNT |
| `M` | NOT_APPLICABLE_MISSING_KEY |
| `U` | UNKNOWN_REFERENCE |
| `K` | UNKNOWN_CLOCK_SKEW |

Golden là **expected frozen từ contract**, không được sinh bằng chính SQL/Java evaluator tại thời điểm assert rồi tự so với mình. Bảng được tạo sẵn từ fixture trong tài liệu; mã Java có bảng goldens độc lập và SQL có literal expected vectors riêng.

### 23.2. Ma trận G01–G48: 48 × 2 × 9 trạng thái

Mỗi event có hai vectors (v1/v2). Cột thứ năm chỉ ra diff có trong allowlist hay không. Trong sản phẩm thực tế phải lưu cả rule/reference/config versions và source manifest.

| Test ID | Event / source | v1 Q01..Q09 | v2 Q01..Q09 | Expected delta |
|---|---|---|---|---|
| G01 | E001 / WEB | `PPPPPPPPP` | `PPPPPPPPP` | UNCHANGED |
| G02 | E002 / WEB | `PPPPPPPPP` | `PPPPPPPPP` | UNCHANGED |
| G03 | E003 / WEB | `PPPPPPPPP` | `PPPPPPPPP` | UNCHANGED |
| G04 | E004 / WEB | `PVAPPPPPA` | `PVAPPPPPA` | UNCHANGED |
| G05 | E005 / WEB | `PPPPPPPPV` | `PPPPPPPPV` | UNCHANGED |
| G06 | E006 / WEB | `PPVPPPPPP` | `PPVPPPPPP` | UNCHANGED |
| G07 | E007 / WEB | `PPPPPPPPP` | `PPPPPPPPP` | UNCHANGED |
| G08 | E008 / WEB | `PPPVPPPPP` | `PPPVPPPPP` | UNCHANGED |
| G09 | E009 / WEB | `PPPPVPPPP` | `PPPPVPPPP` | UNCHANGED |
| G10 | E010 / WEB | `PPVPPPPPP` | `PPPPPPPPP` | APPROVED Q03 |
| G11 | E011 / WEB | `PPPPPPPPP` | `PPVPPPPPP` | APPROVED Q03 |
| G12 | E012 / WEB | `PPPPPPVPP` | `PPPPPPVPP` | UNCHANGED |
| G13 | E013 / WEB | `VPPPPMPPP` | `VPPPPMPPP` | UNCHANGED |
| G14 | E014 / WEB | `PPPPPPPMP` | `PPPPPPPMP` | UNCHANGED |
| G15 | E015 / WEB | `PPPPPPPVP` | `PPPPPPPVP` | UNCHANGED |
| G16 | E016 / WEB | `PPPPUPPUU` | `PPPPUPPUU` | UNCHANGED |
| G17 | E017 / POS | `PPPPPPPPP` | `PPPPPPPPP` | UNCHANGED |
| G18 | E018 / POS | `PPPPPPPPP` | `PPPPPPPPP` | UNCHANGED |
| G19 | E019 / POS | `PPPPPPPPP` | `PPPPPPPPP` | UNCHANGED |
| G20 | E020 / POS | `PVAPPPPPA` | `PVAPPPPPA` | UNCHANGED |
| G21 | E021 / POS | `PPPPPPPPV` | `PPPPPPPPV` | UNCHANGED |
| G22 | E022 / POS | `PPVPPPPPP` | `PPVPPPPPP` | UNCHANGED |
| G23 | E023 / POS | `PPPPPPPPP` | `PPPPPPPPP` | UNCHANGED |
| G24 | E024 / POS | `PPPVPPPPP` | `PPPVPPPPP` | UNCHANGED |
| G25 | E025 / POS | `PPPPVPPPP` | `PPPPVPPPP` | UNCHANGED |
| G26 | E026 / POS | `PPVPPPPPP` | `PPPPPPPPP` | APPROVED Q03 |
| G27 | E027 / POS | `PPPPPPPPP` | `PPVPPPPPP` | APPROVED Q03 |
| G28 | E028 / POS | `PPPPPPVPP` | `PPPPPPVPP` | UNCHANGED |
| G29 | E029 / POS | `PPPPPPPVP` | `PPPPPPPVP` | UNCHANGED |
| G30 | E030 / POS | `PPPPPPKPP` | `PPPPPPKPP` | UNCHANGED |
| G31 | E031 / POS | `PPPPPPPMP` | `PPPPPPPMP` | UNCHANGED |
| G32 | E032 / POS | `PPPPUPPUU` | `PPPPUPPUU` | UNCHANGED |
| G33 | E033 / PARTNER | `PPPPPPPPP` | `PPPPPPPPP` | UNCHANGED |
| G34 | E034 / PARTNER | `PPPPPPPPP` | `PPPPPPPPP` | UNCHANGED |
| G35 | E035 / PARTNER | `PPPPPPPPA` | `PPPPPPPPA` | UNCHANGED |
| G36 | E036 / PARTNER | `PVAPPPPPA` | `PVAPPPPPA` | UNCHANGED |
| G37 | E037 / PARTNER | `PPPPPVPPV` | `PPPPPVPPV` | UNCHANGED |
| G38 | E038 / PARTNER | `PPVPPPPPP` | `PPVPPPPPP` | UNCHANGED |
| G39 | E039 / PARTNER | `PPPPPVPPP` | `PPPPPVPPP` | UNCHANGED |
| G40 | E040 / PARTNER | `PPPVPPPPP` | `PPPVPPPPP` | UNCHANGED |
| G41 | E041 / PARTNER | `PPPPVPPPP` | `PPPPVPPPP` | UNCHANGED |
| G42 | E042 / PARTNER | `PPVPPPPPP` | `PPPPPPPPP` | APPROVED Q03 |
| G43 | E043 / PARTNER | `PPPPUPPUU` | `PPVPUPPUU` | APPROVED Q03 |
| G44 | E044 / PARTNER | `PPPPPPVPP` | `PPPPPPVPP` | UNCHANGED |
| G45 | E045 / PARTNER | `PPPPPPPMV` | `PPPPPPPMV` | UNCHANGED |
| G46 | E046 / PARTNER | `PPPPPPVVP` | `PPPPPPVVP` | UNCHANGED |
| G47 | E047 / PARTNER | `PVAPPPPPA` | `PVAPPPPPA` | UNCHANGED |
| G48 | E048 / PARTNER | `PPPPUPPUU` | `PPPPUPPUU` | UNCHANGED |
| **G49** | **Toàn48 events** | **432 outcomes: P376,V30,A9,M4,U12,K1** | **432 outcomes: P376,V30,A9,M4,U12,K1** | **6 approved Q03, 0 unexpected** |
| **G50** | **Release acceptance** | Baseline preserved, source48 | v2 golden/parity phải PASS | **Hiệu năng và approvals: NOT_MEASURED/HOLD cho đến khi chạy thật** |

**Không suy** v1 và v2 giống nhau vì cả hai có P376/V30. G10/G11/G26/G27/G42/G43 là sáu cặp cố ý khác, những G khác phải giống về tất cả9 status.

### 23.3. SQL golden signature comparison, kỳ vọng 0 rows

~~~sql
WITH expected(
    event_id,policy_version,expected_signature
) AS (
 VALUES
    ('E001','v1','PPPPPPPPP'),
    ('E001','v2','PPPPPPPPP'),
    ('E002','v1','PPPPPPPPP'),
    ('E002','v2','PPPPPPPPP'),
    ('E003','v1','PPPPPPPPP'),
    ('E003','v2','PPPPPPPPP'),
    ('E004','v1','PVAPPPPPA'),
    ('E004','v2','PVAPPPPPA'),
    ('E005','v1','PPPPPPPPV'),
    ('E005','v2','PPPPPPPPV'),
    ('E006','v1','PPVPPPPPP'),
    ('E006','v2','PPVPPPPPP'),
    ('E007','v1','PPPPPPPPP'),
    ('E007','v2','PPPPPPPPP'),
    ('E008','v1','PPPVPPPPP'),
    ('E008','v2','PPPVPPPPP'),
    ('E009','v1','PPPPVPPPP'),
    ('E009','v2','PPPPVPPPP'),
    ('E010','v1','PPVPPPPPP'),
    ('E010','v2','PPPPPPPPP'),
    ('E011','v1','PPPPPPPPP'),
    ('E011','v2','PPVPPPPPP'),
    ('E012','v1','PPPPPPVPP'),
    ('E012','v2','PPPPPPVPP'),
    ('E013','v1','VPPPPMPPP'),
    ('E013','v2','VPPPPMPPP'),
    ('E014','v1','PPPPPPPMP'),
    ('E014','v2','PPPPPPPMP'),
    ('E015','v1','PPPPPPPVP'),
    ('E015','v2','PPPPPPPVP'),
    ('E016','v1','PPPPUPPUU'),
    ('E016','v2','PPPPUPPUU'),
    ('E017','v1','PPPPPPPPP'),
    ('E017','v2','PPPPPPPPP'),
    ('E018','v1','PPPPPPPPP'),
    ('E018','v2','PPPPPPPPP'),
    ('E019','v1','PPPPPPPPP'),
    ('E019','v2','PPPPPPPPP'),
    ('E020','v1','PVAPPPPPA'),
    ('E020','v2','PVAPPPPPA'),
    ('E021','v1','PPPPPPPPV'),
    ('E021','v2','PPPPPPPPV'),
    ('E022','v1','PPVPPPPPP'),
    ('E022','v2','PPVPPPPPP'),
    ('E023','v1','PPPPPPPPP'),
    ('E023','v2','PPPPPPPPP'),
    ('E024','v1','PPPVPPPPP'),
    ('E024','v2','PPPVPPPPP'),
    ('E025','v1','PPPPVPPPP'),
    ('E025','v2','PPPPVPPPP'),
    ('E026','v1','PPVPPPPPP'),
    ('E026','v2','PPPPPPPPP'),
    ('E027','v1','PPPPPPPPP'),
    ('E027','v2','PPVPPPPPP'),
    ('E028','v1','PPPPPPVPP'),
    ('E028','v2','PPPPPPVPP'),
    ('E029','v1','PPPPPPPVP'),
    ('E029','v2','PPPPPPPVP'),
    ('E030','v1','PPPPPPKPP'),
    ('E030','v2','PPPPPPKPP'),
    ('E031','v1','PPPPPPPMP'),
    ('E031','v2','PPPPPPPMP'),
    ('E032','v1','PPPPUPPUU'),
    ('E032','v2','PPPPUPPUU'),
    ('E033','v1','PPPPPPPPP'),
    ('E033','v2','PPPPPPPPP'),
    ('E034','v1','PPPPPPPPP'),
    ('E034','v2','PPPPPPPPP'),
    ('E035','v1','PPPPPPPPA'),
    ('E035','v2','PPPPPPPPA'),
    ('E036','v1','PVAPPPPPA'),
    ('E036','v2','PVAPPPPPA'),
    ('E037','v1','PPPPPVPPV'),
    ('E037','v2','PPPPPVPPV'),
    ('E038','v1','PPVPPPPPP'),
    ('E038','v2','PPVPPPPPP'),
    ('E039','v1','PPPPPVPPP'),
    ('E039','v2','PPPPPVPPP'),
    ('E040','v1','PPPVPPPPP'),
    ('E040','v2','PPPVPPPPP'),
    ('E041','v1','PPPPVPPPP'),
    ('E041','v2','PPPPVPPPP'),
    ('E042','v1','PPVPPPPPP'),
    ('E042','v2','PPPPPPPPP'),
    ('E043','v1','PPPPUPPUU'),
    ('E043','v2','PPVPUPPUU'),
    ('E044','v1','PPPPPPVPP'),
    ('E044','v2','PPPPPPVPP'),
    ('E045','v1','PPPPPPPMV'),
    ('E045','v2','PPPPPPPMV'),
    ('E046','v1','PPPPPPVVP'),
    ('E046','v2','PPPPPPVVP'),
    ('E047','v1','PVAPPPPPA'),
    ('E047','v2','PVAPPPPPA'),
    ('E048','v1','PPPPUPPUU'),
    ('E048','v2','PPPPUPPUU')
), actual AS (
 SELECT
   event_id,policy_version,
   STRING_AGG(
     CASE status
       WHEN 'PASS' THEN 'P'
       WHEN 'VIOLATION' THEN 'V'
       WHEN 'NOT_APPLICABLE_BAD_AMOUNT' THEN 'A'
       WHEN 'NOT_APPLICABLE_MISSING_KEY' THEN 'M'
       WHEN 'UNKNOWN_REFERENCE' THEN 'U'
       WHEN 'UNKNOWN_CLOCK_SKEW' THEN 'K'
       ELSE '?'
     END,
     '' ORDER BY rule_id
   ) AS actual_signature
 FROM dq_reg_outcomes
 GROUP BY event_id,policy_version
)
SELECT
    COALESCE(e.event_id,a.event_id) AS event_id,
    COALESCE(e.policy_version,a.policy_version)
      AS policy_version,
    e.expected_signature,
    a.actual_signature
FROM expected AS e
FULL OUTER JOIN actual AS a
  ON a.event_id=e.event_id
 AND a.policy_version=e.policy_version
WHERE e.expected_signature
      IS DISTINCT FROM a.actual_signature
ORDER BY event_id,policy_version;
~~~

**Expected: 0 rows.** Nếu một version chỉ trả8 rules, vector có8 ký tự nên không bằng golden9. Nếu có event ngoài expected, FULL JOIN vẫn báo dư. Nếu có duplicate event×rule mà số output9 được bù bằng missing rule, phép signature có thể sai; tuy nhiên **key cardinality test mục9.1 vẫn bắt buộc riêng** để không phụ thuộc vào collision/bù trừ.

### 23.4. G49: tổng hợp độc lập, không thay per-event tests

~~~sql
SELECT
   policy_version,
   COUNT(*) AS total,
   COUNT(*) FILTER (WHERE status='PASS') AS p,
   COUNT(*) FILTER (WHERE status='VIOLATION') AS v,
   COUNT(*) FILTER (
     WHERE status='NOT_APPLICABLE_BAD_AMOUNT'
   ) AS a,
   COUNT(*) FILTER (
     WHERE status='NOT_APPLICABLE_MISSING_KEY'
   ) AS m,
   COUNT(*) FILTER (
     WHERE status='UNKNOWN_REFERENCE'
   ) AS u,
   COUNT(*) FILTER (
     WHERE status='UNKNOWN_CLOCK_SKEW'
   ) AS k,
   (
     COUNT(*)=432
     AND COUNT(*) FILTER (WHERE status='PASS')=376
     AND COUNT(*) FILTER (WHERE status='VIOLATION')=30
     AND COUNT(*) FILTER (
       WHERE status='NOT_APPLICABLE_BAD_AMOUNT'
     )=9
     AND COUNT(*) FILTER (
       WHERE status='NOT_APPLICABLE_MISSING_KEY'
     )=4
     AND COUNT(*) FILTER (
       WHERE status='UNKNOWN_REFERENCE'
     )=12
     AND COUNT(*) FILTER (
       WHERE status='UNKNOWN_CLOCK_SKEW'
     )=1
   ) AS golden_g49_pass
FROM dq_reg_outcomes
GROUP BY policy_version
ORDER BY policy_version;
~~~

Kỳ vọng hai dòng v1/v2 với `golden_g49_pass=TRUE`. Dù vậy đây vẫn chỉ là **population histogram**, không bắt đủ các trường hợp status đã hoán đổi; G01–G48 và approved-delta symmetric comparison là bắt buộc.

### 23.5. G50: kiểm phê duyệt phát hành không thể giả định

G50 yêu cầu:
1. Source 48 events, nine rules, expected manifest and reference snapshots.
2. 864 complete outcomes và đúng per-event goldens.
3. Sáu approved Q03 pairs, không có unexpected changes.
4. NAIVE/CACHED parity 0 mismatch và cross-language verification.
5. Java/PostgreSQL **runtime thực sự chạy** trên môi trường cho phép; log failures và raw benchmark samples.
6. Load/cold/warm/soak, measured p50/p95/p99/throughput, memory, GC, CPU, reference I/O và source lag.
7. SLO gates, risk owners, reviewer/canary exposure and rollback readiness.
8. Shadow then canary; không tự trao quyền chặn dữ liệu cho candidate evaluator.

Vì bài học chưa có performance log và chữ ký production, trạng thái G50 hiện là **NOT_MEASURED/HOLD**, không phải PASS. Đây là một kết luận có trách nhiệm, không phải lỗi của golden dataset.

### 23.6. Adversarial regression tests bổ sung

| Fault/mutation | Expected outcome |
|---|---|
| E001 order_id→NULL | Q01 V, Q06 M |
| E004 raw `oops` | Q02 V, Q03/Q09 A |
| E020 raw `12,34` | Q02 V, không parse locale |
| E036 raw `15.005` | Q02 V, không ROUND |
| E047 leading whitespace | Q02 V, không TRIM |
| Exact trailing zeros `10.000` | Q02 P nếu không thay đổi giá trị |
| SALE amount âm | Q03 V cả v1/v2 |
| REFUND âm | v1 Q03 V, v2 Q03 P |
| REFUND dương | v1 Q03 P, v2 Q03 V |
| Invalid amount+reference PENDING | Q09 UNKNOWN theo precedence |
| Unsupported XYZ cùng ledger XYZ | Q04 V, Q05 P khi FINAL |
| USD vs EUR khi reference PENDING | Q05 U, không V |
| Same order O037 in two logical events | Q06 V trên cả hai |
| Null business order ID | Q01 V, Q06 M |
| Received before event | Q07 K, không PASS |
| Customer key NULL | Q08 M |
| Final customer ref missing | Q08 V |
| Ledger amount NaN | Q09 A |
| Source amount vs ledger mismatch | Q09 V |
| Identical physical retry | Same logical status, no double count |
| Same event ID conflicting payload | Reject conflict, not last-write-wins |
| Reference outage/time-out | Explicit UNKNOWN/ERROR, never false PASS |
| v2 change ngoài Q03 | STOP_UNAPPROVED_DELTA |
| CACHED drops any rule | Golden/cardinality regression FAIL |
| p95 good nhưng data missing | STOP correctness, not release |
| No performance measurements | HOLD_NOT_MEASURED |
| No business sign-off | HOLD_GOVERNANCE |

## 24. Checklist bàn giao và kiểm tra kỹ thuật

- [ ] Đã khóa source manifest, source IDs/revisions, policy/ref snapshots và cutoff.
- [ ] 48 source events đúng3 batches ×16, mỗi source row có immutable event ID.
- [ ] Có distinction giữa logical event ID và business order key.
- [ ] 9 rules được mô tả theo sáu chiều DATA_QUALITY và referential integrity.
- [ ] Q01 xử lý order_id=NULL; Q06 xử lý duplicates ở full frozen population.
- [ ] Parser strict ASCII decimal, không TRIM/ROUND input sai.
- [ ] BigDecimal/NUMERIC exact comparison, không dùng binary double cho tiền.
- [ ] Q03 v1/v2 được phân biệt bởi business kind SALE/REFUND.
- [ ] Approved six Q03 before/after pairs có owner/reference/version.
- [ ] Các rules ngoài Q03 không được đổi semantics giữa v1/v2.
- [ ] Reference PENDING là UNKNOWN, không gộp PASS/VIOLATION.
- [ ] Q07 xử lý clock skew âm riêng, không clamp về0.
- [ ] Q08 có customer-null NOT_APPLICABLE trước reference lookup.
- [ ] Q09 giữ ledger invalid/reference unknown trong denominator.
- [ ] Input validation không xóa event khỏi manifest population.
- [ ] 864 expected key slots có exactly one outcome; zero extra keys.
- [ ] Mỗi phiên bản có432 outcomes; totals P376,V30,A9,M4,U12,K1.
- [ ] Per-batch totals đúng144 outcomes/version.
- [ ] SQL expected signatures và Java frozen goldens khớp48×2 cases.
- [ ] G01–G48 theo từng event, không chỉ G49 status totals.
- [ ] Expected-vs-actual approved delta symmetric difference trả0 rows.
- [ ] NAIVE/CACHED same policy v2 cho0 status differences.
- [ ] Event order reordering không làm thay per-ID results.
- [ ] Identical physical retry dedup, conflicting payload rejects.
- [ ] Expanded performance workload 48.000 unique event IDs.
- [ ] Expanded duplicate keys đúng1.000 O037-copy và2.000 rows.
- [ ] Expanded malformed source amount đúng4.000 rows.
- [ ] Expanded workload không vô tình thay source mix hoặc reference finality.
- [ ] PostgreSQL EXPLAIN chỉ đo đúng hotspot đã nêu, không nhận là full pipeline.
- [ ] Java benchmark bao đủ9 rules, không bỏ outcome lỗi để nhanh hơn.
- [ ] Có warm-up, repeated trials, alternating measurement order.
- [ ] Raw samples, p50/p95/p99, throughput và environment được lưu.
- [ ] Không coi bảy trials là ước lượng production tail đáng tin.
- [ ] Heap/GC/CPU/DB buffer/spill, source lag và throughput được đánh giá.
- [ ] Production SLO targets có owner, không áp từ số giả.
- [ ] Fault-injection gồm reference outage, evaluator error, backlog/sink failure.
- [ ] Performance PASS chỉ sau actual measured results có provenance.
- [ ] Không dùng event/customer IDs hay PII làm metric labels.
- [ ] Evidence ledger có rule/source/config versions, run ID và reviewer status.
- [ ] Rollout SHADOW không tạo block/hold do rule mới; legacy vẫn hiệu lực.
- [ ] Canary actual exposure có kiểm SLO và false blocks.
- [ ] Rollback có inventory held/blocked và release có quyền/idempotent.
- [ ] 30 bài tập A–AD và 50 golden tests G01–G50 đã đối chiếu.
- [ ] Chưa tự tuyên bố STEP 6 Content QA, Java/PostgreSQL runtime hoặc production release đã hoàn thành.

## 25. Tổng kết

1. **Kiểm thử hồi quy phải dựa trên event×rule×version**, không chỉ tổng PASS/FAIL. Hai phiên bản v1/v2 của fixture có cùng 376 PASS và 30 VIOLATION, nhưng sáu Q03 status thay đổi hợp lệ.
2. **Mọi thay đổi có chủ đích cần allowlist trước/sau**, chấp nhận đúng sáu REFUND cases và không chấp nhận bất kỳ thay đổi ngoài Q03.
3. **Kiểm tra bảo toàn population quan trọng như kiểm predicate.** 48 events×9 rules×2 versions=864 dispositions; missing/duplicate slots phải FAIL dù summary count tình cờ bằng.
4. **UNKNOWN và NOT_APPLICABLE không phải PASS.** PENDING ledger/customer và negative clock skew phải giữ lý do của mình; malformed amounts không được biến thành hợp lệ bằng trim/round.
5. **Đo hiệu năng chỉ sau khi đúng semantics.** NAIVE/CACHED phải trả giống nhau trên v2; SQL query plan benchmark và Java full-rule benchmark cần đúng boundary, cùng workload và số outcome.
6. **48.000 events phóng đại kiểm được load generator**, nhưng chưa đại diện traffic thật; dữ liệu phải giữ per-source anomalies và duplicate business key grouping.
7. **Số đo thật khác ngưỡng minh họa.** p50/p95/throughput của Java chỉ xuất hiện sau thực thi; không ghi giả chúng trong tài liệu để tuyên bố đạt SLO.
8. **Release là quyết định quản trị có bằng chứng**, gồm correctness, reference authority, coverage, measured performance, business approvals, shadow/canary và rollback.
9. **Thực hành tổng hợp DATA_QUALITY** giúp kiểm đồng thời tính đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời — cải tiến bộ kiểm tra chỉ thành công khi **nhanh hơn (nếu chứng minh được), không làm sai dữ liệu và không tạo rủi ro chặn ngoài ý muốn**.











