# Đưa cửa kiểm soát vào vận hành theo mức độ rủi ro

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **cửa kiểm soát chất lượng dữ liệu (data quality gate)** và phân biệt giữa kết quả kiểm tra, tình trạng bằng chứng, quyết định được đề xuất, phê duyệt và phát hành thật.
2. Phân loại mức rủi ro theo **tác động nghiệp vụ, tính nhạy cảm, mức độ không thể đảo ngược, độ lan truyền và thời gian khắc phục**, không đồng nhất rủi ro với một tỷ lệ lỗi duy nhất.
3. Thiết kế các nhóm quy tắc **bắt buộc chặn (HARD)**, **có ngân sách sai lệch được phê duyệt (BUDGET)** và **chỉ quan sát (MONITOR)**; xác định rõ nguồn chấp thuận, phạm vi áp dụng và phiên bản.
4. Phân biệt **PASS, FAIL, PENDING, NOT_RUN, ERROR và UNKNOWN/UNASSESSED**; bảo đảm lỗi bắt buộc đã xác nhận vẫn chặn phát hành, còn việc thiếu bằng chứng không bị hiển thị thành PASS.
5. Xây dựng một **risk-based decision table** có ưu tiên đúng cho confirmed blocker, thiếu manifest/độ phủ, quy tắc chưa kết luận, cảnh báo và điều kiện phê duyệt.
6. Viết **PostgreSQL** quản lý manifest nguồn, chính sách theo data product, tập quy tắc bắt buộc, kết quả có phiên bản, đối soát độ phủ và quyết định cửa kiểm soát.
7. Viết **Java 17** kiểm lại chính sách bằng một bộ máy quyết định độc lập, có các assertions để ngăn “fail-open” khi dữ liệu hoặc source evidence thiếu.
8. Áp dụng **phát hành có điều kiện, bản xem trước, cách ly, giữ nguyên bản đã phê duyệt trước đó, rollback và sửa lại downstream** theo rủi ro thực tế.
9. Theo dõi cảnh báo, SLO, lỗi hệ kiểm, drift của chính sách, tỷ lệ exception, false pass/false block và hiệu quả khắc phục theo vòng cải tiến.
10. Thiết kế kịch bản kiểm thử, bảng kiểm triển khai, quyền phê duyệt và bài tập tình huống thực hành với đáp án.

**Bối cảnh:** Bài thuộc chương **Vận hành và cải tiến**, module **DATA_QUALITY**. Module hướng đến đánh giá dữ liệu theo độ **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** thay vì chỉ nhìn định dạng, đồng thời thực hành profiling, quy tắc/chỉ số, phát hiện bất thường, xử lý dữ liệu lỗi, giám sát pipeline và kiểm soát bằng **SQL/Java**.

> **Nguyên tắc trung tâm:** Mức rủi ro quyết định **cần bằng chứng nào, tiêu chuẩn đạt gì, quyền chấp thuận thuộc ai và đầu ra được phép sử dụng ra sao**; mức rủi ro **không phải** lý do chuyển bản ghi chưa kiểm thành PASS. Một chỉ số đẹp trên 99% dữ liệu đã quan sát không chứng minh dữ liệu thuộc 1% chưa đến là đúng. Một HARD rule đã xác nhận lỗi phải được xử lý theo chính sách chặn, ngay cả khi những kiểm tra khác vẫn PENDING.

**Phạm vi ví dụ:** Các tên sản phẩm dữ liệu, loại lỗi, ngưỡng, source references, chủ thể phê duyệt và số liệu trong bài đều là **dữ liệu tổng hợp để học**. Ví dụ SQL dựa trên PostgreSQL, mã Java dùng JDK 17; chúng mô tả cơ chế, **không thực hiện gửi thanh toán, bật phát hành hoặc sửa dữ liệu production**. Các ngưỡng ngân sách chỉ hợp lệ khi business owner, DQ owner và bên chịu rủi ro thực tế đã phê duyệt.

## 1. Cửa kiểm soát trong hành trình dữ liệu là gì?

Một pipeline ingest có thể chạy thành công về mặt kỹ thuật nhưng dữ liệu vẫn **sai hoặc chưa thể tin cậy**. Ví dụ: tập tin có định dạng CSV đúng, 4/4 partitions đã xuất hiện nhưng một partition chỉ có 980/1.000 dòng; 2 giao dịch có số tiền không hợp lệ, và kiểm đối chiếu nguồn tham chiếu đang timeout. Trạng thái scheduler `SUCCESS` **không đồng nghĩa** sản phẩm dữ liệu đã đủ điều kiện phục vụ consumers.

Một cửa DQ đặt tại **ranh giới phát hành/tiêu thụ dữ liệu**:

```mermaid
flowchart LR
    A["Source + manifest có thẩm quyền"] --> B["Immutable raw capture"]
    B --> C["Rules: đầy đủ/hợp lệ/chính xác/nhất quán/duy nhất/kịp thời"]
    C --> D["Evidence + expected-rule coverage"]
    D --> E{"Risk-aware gate"}
    E -->|"Confirmed critical fail"| F["BLOCK / quarantine / incident"]
    E -->|"Required evidence missing"| G["UNASSESSED / hold"]
    E -->|"Allowed soft deviation"| H["REVIEW with warnings"]
    E -->|"All required checks pass"| I["REVIEW for release"]
    H --> J["Owner approval / versioned publish"]
    I --> J
    F --> K["Correct / replay / reassess"]
    G --> K
    J --> L["Downstream consumers + monitoring"]
    K --> D
```

### 1.1. Sáu trạng thái không nên trộn

| Tầng | Ví dụ trạng thái | Câu hỏi được trả lời |
| --- | --- | --- |
| **Vận hành kỹ thuật** | Job finished / timed out | Engine có thực thi không? |
| **Độ phủ bằng chứng** | 4/4 partitions, 3.980/4.000 expected rows | Đã kiểm đủ đối tượng chưa? |
| **Kết quả quy tắc** | PASS / FAIL / PENDING / ERROR | Có bằng chứng về tuân thủ/vi phạm không? |
| **Phán quyết cửa** | BLOCK / UNASSESSED / REVIEW_REQUIRED | Có đủ điều kiện chuyển sang bước phê duyệt không? |
| **Phê duyệt** | Approved / rejected / awaiting | Người có thẩm quyền đã chấp thuận chưa? |
| **Công bố và tác động** | Published v2 / retracted / consumer pending | Dữ liệu nào đang thực sự được dùng? |

`PENDING` hoặc `ERROR` **không thể tự biến thành PASS**. `REVIEW_REQUIRED` **không** có nghĩa dữ liệu đã được công bố. Một source archive có thể đủ 100% nhưng một rule critical vẫn FAIL; ngược lại, tất cả rules đều PASS trên phần dữ liệu nhận được nhưng source coverage thiếu thì **chưa được khẳng định full-scope PASS**.

### 1.2. Các nơi thường đặt gate

- **Trước chấp nhận source batch:** kiểm manifest, checksum, schema, số dòng, source identity, thời điểm.
- **Trước chuyển raw → curated:** kiểm completeness, key validity, uniqueness, reference consistency.
- **Trước tạo báo cáo/tính tiền:** kiểm đối soát amount, cửa sổ kế toán, event-time và dữ liệu nguồn có thẩm quyền.
- **Trước publish API/search/feature:** kiểm privacy, invalid keys, freshness, drift, quality coverage.
- **Trước promote model/feature:** kiểm feature contracts, leakage, drift và source provenance.
- **Trước chia sẻ bên ngoài:** kiểm dữ liệu nhạy cảm, quyền truy cập, cam kết hợp đồng và owner approval.

Không nên gắn cùng một ngưỡng 2% vào tất cả vị trí: một tỷ lệ lỗi hiển thị nhãn không dấu có thể được xử lý khác một lỗi **nhầm beneficiary trong chuyển tiền**.

## 2. Rủi ro là hệ quả khi dữ liệu sai được sử dụng

### 2.1. Đánh giá theo data product và consumer

| Thành phần | Câu hỏi xem xét |
| --- | --- |
| **Tác động** | Lỗi dẫn tới mất tiền, quyết định sai, dữ liệu cá nhân lộ hay chỉ sai nhãn? |
| **Xác suất / mức phơi nhiễm** | Bao nhiêu đối tượng, khoảng thời gian và consumers có thể bị ảnh hưởng? |
| **Khả năng phát hiện** | Consumer có nhận ra sai lệch trước khi ra quyết định không? |
| **Khả năng đảo ngược** | Có thể rollback hoàn toàn, hay tiền đã được chuyển hoặc thông báo đã phát? |
| **Độ lan truyền** | Bao nhiêu bảng, cache, mô hình, API, báo cáo hoặc đối tác phụ thuộc? |
| **Độ nhạy cảm** | Có PII, dữ liệu tài chính hoặc bí mật kinh doanh không? |
| **Độ trễ cho phép** | Chờ dữ liệu đúng được bao lâu trước khi tạo rủi ro khác? |
| **Nguồn thẩm quyền** | Có ledger/registry/owner đủ tin để xác nhận trạng thái đúng không? |

Rủi ro của một dataset **không chỉ là % invalid rows**. Một lỗi giữa 10 triệu giao dịch có thể vẫn có mức tác động cao nếu đó là giao dịch lớn hoặc liên quan đến quyền truy cập. Ngược lại, một sai lệch đã được cô lập ở bảng thử nghiệm chưa có consumer có thể ưu tiên thấp hơn.

### 2.2. Ví dụ phân tầng nghiệp vụ

| Tier minh họa | Sản phẩm/consumer | Hậu quả lỗi | Chính sách cơ bản |
| --- | --- | --- | --- |
| **HIGH** | Thanh toán/đối soát phục vụ tính tiền | Tác động tài chính, khó đảo ngược | Critical identity/amount/uniqueness/reconciliation **HARD**, không tolerance cho confirmed failures |
| **MEDIUM** | Dashboard điều hành có review | Quyết định quản trị sai, có khả năng sửa có version | HARD cho số liệu lõi và quyền; BUDGET có giới hạn cho nhãn không thiết yếu |
| **LOW** | Gợi ý nội dung không điều khiển quyền | Ảnh hưởng trải nghiệm, có fallback | HARD cho dữ liệu bảo mật/các trường tối thiểu; BUDGET có ngưỡng cho thuộc tính mềm |

**LOW không có nghĩa “bỏ kiểm PII”**. Các nghĩa vụ pháp lý, bảo mật, truy cập và các quy tắc bắt buộc khác có thể là HARD ở *mọi* tier. Chính sách thật có thể nhiều chiều hơn ba mức này.

### 2.3. Không nhầm risk tier và severity của một finding

**Risk tier** mô tả sản phẩm và tình huống sử dụng; **rule severity** mô tả vi phạm cụ thể trong sản phẩm. Một lỗi `amount_cents<0` trên sản phẩm HIGH là blocker; một dòng nhãn category không chuẩn trên LOW có thể được phép hiển thị cảnh báo dưới ngân sách được duyệt. Nhưng nếu nhãn category điều khiển chính sách an toàn hoặc quyền truy cập, lỗi đó phải nâng thành HARD theo context.

## 3. Ba loại chính sách cửa: HARD, BUDGET và MONITOR

### 3.1. HARD — yêu cầu bắt buộc

Quy tắc HARD đại diện điều kiện **không được bỏ qua chỉ vì tỷ lệ lỗi nhỏ**, ví dụ:

- Khóa giao dịch có nguồn thẩm quyền và hợp lệ.
- Không tạo giao dịch hai lần dẫn đến double settlement.
- Số tiền không âm và currency/counterparty đúng contract.
- Không xuất PII trái phép cho consumer không có quyền.
- Dữ liệu đối soát bắt buộc khớp theo scope thời kỳ được duyệt.
- Source integrity/manifest có đầy đủ partition, watermark và evidence.

Khi có **confirmed HARD FAIL**, gate phải chặn theo policy dù rule khác chưa hoàn tất. Khi rule HARD **không có bằng chứng** (NOT_RUN/PENDING/ERROR, source missing, result từ snapshot khác), gate **không được PASS**. Thường chuyển sang **UNASSESSED/HOLD**, trừ khi đã có blocker rõ hơn.

### 3.2. BUDGET — ngoại lệ giới hạn có người chịu rủi ro

Ví dụ lỗi nhãn của dashboard có ngân sách tối đa **1%** và lỗi category của ứng dụng gợi ý tối đa **5%**. Dù nằm dưới ngưỡng:

- Rule result vẫn ghi `FAIL` với số dòng sai thật.
- Gate diễn giải `TOLERATED_WITHIN_APPROVED_BUDGET` **chỉ khi đủ coverage**.
- Báo cáo ghi mức sai lệch, trend, downstream restrictions và owner, không gọi `quality rule PASS`.
- Ngưỡng được pin theo **policy version và data product**, không lấy từ hằng số ngẫu nhiên trong code.
- Cần **remediation/backlog và thời hạn** nếu có, tránh để tolerated deviation trở thành vĩnh viễn.

Nếu lỗi lớn hơn ngân sách, gate **BLOCK_BUDGET_EXCEEDED** hoặc chuyển quy trình escalation được phê duyệt. Không tự tăng threshold để “đưa pipeline về màu xanh”.

### 3.3. MONITOR — chỉ quan sát theo phạm vi rõ

Một rule MONITOR có thể theo dõi drift/lineage mà ở giai đoạn hiện tại chưa là điều kiện chặn release. Khi MONITOR ERROR:

- Không hiển thị `PASS`.
- Gắn `MONITOR_UNASSESSED`, alert operator và ghi mất khả năng quan sát.
- Có thể cho tiến tới **REVIEW_WITH_WARNING** nếu **mọi HARD và BUDGET đều đủ bằng chứng**, độc lập với MONITOR, và chính sách thật cho phép.
- Nếu MONITOR là bằng chứng duy nhất cho một nghĩa vụ pháp lý/bảo mật quan trọng, **phân loại MONITOR là sai thiết kế**; phải nâng thành HARD.

## 4. Đánh giá không chỉ dựa trên phần trăm lỗi

### 4.1. Ba mẫu số khác nhau

```text
Source expected population:       4,000 business rows
Captured source population:       3,980 rows
Rows validated by one rule:       3,980 rows
Known failed amount rows:         2
Pending independent references:  10
```

Tỷ lệ known amount invalid trên captured rows là \(2/3980\approx0{,}05025\%\); tỷ lệ source missing là \(20/4000=0{,}5\%\). Không được lấy `2/3980` để nói **“99,95% toàn bộ dữ liệu nguồn đạt chất lượng”** nếu 20 rows chưa xuất hiện. Và nếu amount rule là HARD, **hai failures vẫn chặn** dù tỷ lệ rất nhỏ.

### 4.2. Chứng cứ không có ≠ không có lỗi

Với quy tắc đối chiếu tham chiếu, một request timeout:

```text
reference lookup: ERROR_TIMEOUT
tested rows conclusively: 3,970 of 4,000 expected
unknown rows: 30 (includes missing captured and pending lookups)
reference accuracy verdict: UNASSESSED
```

Không ghi `fail_count=0` thành PASS khi lookup thất bại. Cần tách `known_fail_count`, `evaluated_count`, `expected_count` và `state=ERROR/PENDING`. Nếu đã biết một **HARD failure ở quy tắc khác**, gate vẫn có thể báo **BLOCK_CONFIRMED** đồng thời ghi số quy tắc chưa kết luận; không phải chờ tất cả rule timeout mới cho BLOCK.

### 4.3. Cảnh báo khi mẫu nhỏ

Một ngân sách 5% trên chỉ 20 records cho phép một lỗi, nhưng **tính ổn định thống kê** và tác động một cá thể có thể khác 5% trên ba triệu records. Policy phải xét minimum sample size, critical subgroups, amount-weighted exposure và sự tập trung lỗi. Không tự áp `error_ratio <= 5%` như một định luật chất lượng.

## 5. Mô hình trạng thái từ quan sát đến công bố

### 5.1. Tách trạng thái execution, evidence và decision

```text
Evaluation execution:
  QUEUED / RUNNING / SUCCEEDED / FAILED / CANCELLED

Rule outcome:
  PASS / FAIL / PENDING / ERROR / NOT_RUN

Coverage:
  COMPLETE / PARTIAL / MISSING / UNVERIFIED

Risk gate recommendation:
  BLOCK_CONFIRMED
  UNASSESSED_SOURCE_SCOPE
  UNASSESSED_REQUIRED_RULE
  REVIEW_REQUIRED_WITH_WARNINGS
  REVIEW_REQUIRED

Approval:
  NOT_REQUESTED / PENDING / APPROVED / REJECTED / EXPIRED

Publication:
  NOT_PUBLISHED / PREVIEW_ONLY / PUBLISHED_VERSIONED
  RETRACTED / SUPERSEDED
```

Một biểu diễn `success=true` duy nhất **không đủ** cho hệ thống DQ phục vụ quyết định.

### 5.2. Bảng quyết định ưu tiên

| Ưu tiên | Điều kiện | Khuyến nghị |
| ---: | --- | --- |
| 1 | Có confirmed HARD failure hoặc BUDGET vượt ngưỡng theo bằng chứng hợp lệ | **BLOCK_CONFIRMED** |
| 2 | Chưa chứng minh đủ nguồn/manifest/snapshot/finalization | **UNASSESSED_SOURCE_SCOPE** |
| 3 | Bất kỳ HARD/BUDGET bắt buộc nào NOT_RUN/PENDING/ERROR, thiếu result hoặc thiếu coverage | **UNASSESSED_REQUIRED_RULE** |
| 4 | Đủ bằng chứng bắt buộc, có BUDGET failures nằm trong ngưỡng hoặc MONITOR bất thường/chưa kiểm | **REVIEW_REQUIRED_WITH_WARNINGS** |
| 5 | Bắt buộc đạt; không có cảnh báo | **REVIEW_REQUIRED** |

**Ưu tiên 1 không xóa các thông tin ưu tiên 2/3**: bảng gate cần trả **các cờ nguyên nhân độc lập** (confirmed_fail, source_gap, required_unknown, monitor_unknown). Chính sách chọn trạng thái chính chỉ để định tuyến. Khi nguồn chưa có authoritative manifest, không thể cho full-scope release chỉ nhờ code chạy xong.

### 5.3. Khi không có quy tắc bắt buộc nào được khai báo

Một dataset có **0 obligations** không có nghĩa tất cả checks đạt. Trạng thái phải là `UNASSESSED_POLICY_MISSING` hoặc chặn theo governance. Vì thế **expected rules manifest** là một phần kiểm soát, không phải `COUNT(*)` các rule vừa tình cờ chạy.

## 6. Ví dụ xuyên suốt: bốn lô có rủi ro khác nhau

Giả định công ty có ba data products; mỗi product chỉ phục vụ các consumer được xác định trong hợp đồng:

| Batch | Product / tier | Phạm vi nguồn kỳ vọng | Điều đang xảy ra |
| --- | --- | --- | --- |
| `PAY-BLOCK` | Payments, **HIGH** | 4 partitions × 1.000 = **4.000 rows** | Nhận **3.980**, 2 amount fails, 1 duplicate và reference pending |
| `PAY-CLEAN` | Payments, **HIGH** | 1 partition × 100 = **100 rows** | Nhận đủ 100; hai HARD checks PASS |
| `OPS-DASH` | Dashboard, **MEDIUM** | 2 partitions × 500 = **1.000 rows** | Nhận đủ; 8 nhãn lỗi, ngưỡng BUDGET **1%**, monitor lineage ERROR |
| `RECS-LOW` | Recommendations, **LOW** | 2 partitions × 1.500 = **3.000 rows** | Nhận đủ; 120 category errors, ngưỡng BUDGET **5%**, monitor drift PENDING |

**Tất cả con số là dữ liệu giả**; expected rows đến từ independent source manifest đã chốt theo fixture. Mốc snapshot, version của nguồn và của chính sách được pin. Khi đọc bài, đừng suy từ `PAY-CLEAN` rằng HIGH chỉ cần hai rules: đây là **tập nghĩa vụ minh họa riêng cho batch/scope**, hợp đồng thật có thể còn nhiều quy tắc khác.

### 6.1. Kết quả kỳ vọng của các rules

| Batch/rule | Gate class | Expected evaluated | Evaluated | Failed | Execution finding |
| --- | --- | ---: | ---: | ---: | --- |
| PAY-BLOCK / `PAY_ID` | HARD | 4.000 | 3.980 | 0 | PASS trên 3.980 đã xét, **coverage thiếu** |
| PAY-BLOCK / `PAY_AMOUNT` | HARD | 4.000 | 3.980 | **2** | FAIL đã biết |
| PAY-BLOCK / `PAY_REFERENCE` | HARD | 4.000 | 3.970 | 0 | PENDING, chưa kết luận |
| PAY-BLOCK / `PAY_UNIQUE` | HARD | 4.000 | 3.980 | **1** | FAIL đã biết |
| PAY-CLEAN / `CLEAN_ID` | HARD | 100 | 100 | 0 | PASS |
| PAY-CLEAN / `CLEAN_AMOUNT` | HARD | 100 | 100 | 0 | PASS |
| OPS-DASH / `DASH_SCHEMA` | HARD | 1.000 | 1.000 | 0 | PASS |
| OPS-DASH / `DASH_KPI` | HARD | 1.000 | 1.000 | 0 | PASS |
| OPS-DASH / `DASH_LABEL` | BUDGET 1% | 1.000 | 1.000 | **8** | FAIL, **0,8%** dưới ngân sách |
| OPS-DASH / `DASH_LINEAGE` | MONITOR | 1.000 | 0 | 0 | ERROR, chưa có kết luận |
| RECS-LOW / `REC_ID` | HARD | 3.000 | 3.000 | 0 | PASS |
| RECS-LOW / `REC_CATEGORY` | BUDGET 5% | 3.000 | 3.000 | **120** | FAIL, **4%** dưới ngân sách |
| RECS-LOW / `REC_DRIFT` | MONITOR | 3.000 | 0 | 0 | PENDING, chưa có kết luận |

### 6.2. Phán quyết dự kiến

| Batch | Confirmed blocker | Source coverage | Required rules | Cảnh báo | Khuyến nghị gate |
| --- | --- | --- | --- | --- | --- |
| PAY-BLOCK | 2 HARD failures | 3.980/4.000 | PAY_ID/PAY_REF chưa đủ bằng chứng | Có | **BLOCK_CONFIRMED** + đánh dấu gaps |
| PAY-CLEAN | 0 | Đủ | Đầy đủ PASS | 0 | **REVIEW_REQUIRED** |
| OPS-DASH | 0 | Đủ | HARD PASS; BUDGET ≤1% | BUDGET failed, MONITOR ERROR | **REVIEW_REQUIRED_WITH_WARNINGS** |
| RECS-LOW | 0 | Đủ | HARD PASS; BUDGET ≤5% | BUDGET failed, MONITOR pending | **REVIEW_REQUIRED_WITH_WARNINGS** |

**Không batch nào tự được đánh dấu `PUBLISHED` chỉ vì một kết quả gate thuận lợi.** `PAY-CLEAN` cần approval riêng, còn hai batch có cảnh báo cần trình bày giới hạn/đối tượng có thể sử dụng. `PAY-BLOCK` phải bị giữ lại, nhưng **cũng phải ghi source gap và pending references**, không chỉ trả một chữ BLOCK.

### 6.3. Cơ chế tính ngân sách đúng đơn vị

Ngưỡng thường được lưu ở **basis points (bp)** để tránh so sánh số thực tùy tiện:

\[
1\%=100\ \text{bp},\qquad 5\%=500\ \text{bp}.
\]

Nếu \(f\) là số rows sai, \(n\) là **population đã được kiểm đủ** và \(b\) là ngân sách bp, điều kiện cho phép là:

\[
10\,000\times f\ \leq\ n\times b.
\]

Trong fixture dashboard: \(8\times10\,000=80\,000\leq1000\times100=100\,000\). Recommendations: \(120\times10\,000=1\,200\,000\leq3000\times500=1\,500\,000\).

**Điều kiện trước**: input/snapshot/expected rule coverage phải đầy đủ và rule state có kết luận. Một BUDGET rule **PENDING** với `failed=0` không được “lọt” qua phép so trên; và một HARD rule không có ngân sách giảm nhẹ.

## 7. Vì sao một tỷ lệ lỗi chung không đủ?

### 7.1. Sai lệch 0,05% có thể là blocker

Hai giao dịch amount sai trên 3.980 rows đã nhận không thể được công bố ở sản phẩm payments nếu amount là quy tắc HARD. Cùng tỷ lệ tương tự ở nhãn hiển thị có thể xử lý bằng cảnh báo nếu rủi ro cho phép. **Business impact** quyết định chính sách, còn tỷ lệ lỗi là bằng chứng định lượng.

### 7.2. Lỗi có thể tập trung vào một phân nhóm quan trọng

Một batch chỉ sai 0,5% tổng rows nhưng tất cả 0,5% thuộc một tenant lớn, khu vực nhạy cảm, sản phẩm có giá trị cao hoặc những giao dịch bị hoàn tiền. Quy tắc nên có **stratified thresholds và mandatory slices** khi cần. Một global 1% budget không được ngầm che 100% failure của phân nhóm critical.

### 7.3. Tỷ lệ so với source expected, không chỉ rows đã sống sót

Đầu vào có 4.000 rows, 20 missing và 2 amount failed. Tính:

```text
known failed amount count:           2
known invalid rate among captured:   2/3980 ≈ 0.05025%
missing source rows:                20
source shortfall:                   20/4000 = 0.5%
total source quality pass rate:      UNKNOWN / not established
```

Không suy rằng 3.978/4.000 đã PASS: ta chưa biết 20 missing rows có amount hợp lệ không, và reference rule vẫn pending. Hai đại lượng **captured correctness** và **source completeness** phải giữ riêng.

### 7.4. Khi có quy tắc cần kiến thức tham chiếu

Đối chiếu khách hàng, tài khoản, mã sản phẩm hoặc currency có thể phụ thuộc bảng tham chiếu. Nếu reference service timeout, pipeline có thể:

- **Giữ bản ghi** ở vùng staging/deferred validation.
- Dùng approved reference snapshot đã pin nếu policy cho phép, có evidence freshness.
- Retry có backoff/jitter và hạn mức, không làm overload upstream.
- Giới hạn publish theo tính chất người dùng được phép, không phát hành kết luận `PASS` giả.

Không dùng “không tra được, coi như hợp lệ” cho HARD reference checks.

## 8. PostgreSQL: lưu chính sách và bằng chứng riêng rẽ

Các đoạn SQL dưới đây là **fixture PostgreSQL độc lập**, dự kiến chạy trong **database thử nghiệm riêng** theo thứ tự. Trường dữ liệu, IDs và references đều giả lập. Trong production cần kiểm phân quyền, schema migration, indexes, partitions, cleanup, backup và transaction semantics.

### 8.1. Bảng batch và mốc kiểm

```sql
CREATE TABLE dq_gate_batches (
    batch_id              TEXT PRIMARY KEY,
    data_product          TEXT NOT NULL,
    risk_tier             TEXT NOT NULL
        CHECK (risk_tier IN ('HIGH','MEDIUM','LOW')),
    policy_version        TEXT NOT NULL,
    source_snapshot_ref   TEXT NOT NULL,
    evaluation_as_of      TIMESTAMPTZ NOT NULL,
    source_finalized      BOOLEAN NOT NULL,
    manifest_verified     BOOLEAN NOT NULL,
    owner_role            TEXT NOT NULL
);

INSERT INTO dq_gate_batches VALUES
('PAY-BLOCK','PAYMENTS','HIGH','risk-demo-v1',
 'synthetic:pay-block-snapshot',
 TIMESTAMPTZ '2026-12-10 09:00:00+00',
 TRUE,TRUE,'PAYMENTS_STEWARD'),
('PAY-CLEAN','PAYMENTS','HIGH','risk-demo-v1',
 'synthetic:pay-clean-snapshot',
 TIMESTAMPTZ '2026-12-10 09:00:00+00',
 TRUE,TRUE,'PAYMENTS_STEWARD'),
('OPS-DASH','OPERATIONS_DASHBOARD','MEDIUM',
 'risk-demo-v1','synthetic:dash-snapshot',
 TIMESTAMPTZ '2026-12-10 09:00:00+00',
 TRUE,TRUE,'ANALYTICS_OWNER'),
('RECS-LOW','RECOMMENDATIONS','LOW',
 'risk-demo-v1','synthetic:recs-snapshot',
 TIMESTAMPTZ '2026-12-10 09:00:00+00',
 TRUE,TRUE,'RECOMMENDATIONS_OWNER');
```

**Lưu ý:** Hai cờ `source_finalized/manifest_verified` là **giả định được dựng cho bài học**, không phải bằng chứng thật. Production phải có source-manifest authority/signature, object versions, checkpoints và quy trình chốt scope; một consumer không thể tự set TRUE để hợp thức hóa dữ liệu.

### 8.2. Bảng expected manifest và captured inventory

```sql
CREATE TABLE dq_gate_expected_partitions (
    batch_id            TEXT NOT NULL
        REFERENCES dq_gate_batches(batch_id),
    partition_id        TEXT NOT NULL,
    expected_rows       BIGINT NOT NULL
        CHECK (expected_rows>=0),
    manifest_evidence   TEXT NOT NULL,
    PRIMARY KEY (batch_id,partition_id)
);

CREATE TABLE dq_gate_captured_partitions (
    batch_id            TEXT NOT NULL,
    partition_id        TEXT NOT NULL,
    captured_rows       BIGINT NOT NULL
        CHECK (captured_rows>=0),
    source_evidence     TEXT NOT NULL,
    captured_at         TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (batch_id,partition_id),
    FOREIGN KEY (batch_id,partition_id)
        REFERENCES dq_gate_expected_partitions(
            batch_id,partition_id
        )
);
```

**Giới hạn cố ý của DDL:** FOREIGN KEY trên captured partitions **ngăn ghi những partition không có trong manifest**. Production cần **vùng raw capture/quarantine riêng** cho unknown partitions, để không làm chúng biến mất vì lỗi insert; và một query unexpected→expected để tính coverage hai chiều. Fixture này chỉ tập trung vào **expected partition có đủ rows hay không**, không mô phỏng nguồn gửi partition lạ.

### 8.3. Nạp nguồn kỳ vọng

```sql
INSERT INTO dq_gate_expected_partitions
    (batch_id,partition_id,expected_rows,manifest_evidence)
VALUES
('PAY-BLOCK','p01',1000,'synthetic:manifest/PAY/p01'),
('PAY-BLOCK','p02',1000,'synthetic:manifest/PAY/p02'),
('PAY-BLOCK','p03',1000,'synthetic:manifest/PAY/p03'),
('PAY-BLOCK','p04',1000,'synthetic:manifest/PAY/p04'),
('PAY-CLEAN','p01',100,'synthetic:manifest/CLEAN/p01'),
('OPS-DASH','p01',500,'synthetic:manifest/DASH/p01'),
('OPS-DASH','p02',500,'synthetic:manifest/DASH/p02'),
('RECS-LOW','p01',1500,'synthetic:manifest/RECS/p01'),
('RECS-LOW','p02',1500,'synthetic:manifest/RECS/p02');

INSERT INTO dq_gate_captured_partitions
    (batch_id,partition_id,captured_rows,
     source_evidence,captured_at)
VALUES
('PAY-BLOCK','p01',1000,'synthetic:capture/PAY/p01',
 TIMESTAMPTZ '2026-12-10 08:01:00+00'),
('PAY-BLOCK','p02',1000,'synthetic:capture/PAY/p02',
 TIMESTAMPTZ '2026-12-10 08:01:00+00'),
('PAY-BLOCK','p03',980,'synthetic:capture/PAY/p03',
 TIMESTAMPTZ '2026-12-10 08:01:00+00'),
('PAY-BLOCK','p04',1000,'synthetic:capture/PAY/p04',
 TIMESTAMPTZ '2026-12-10 08:01:00+00'),
('PAY-CLEAN','p01',100,'synthetic:capture/CLEAN/p01',
 TIMESTAMPTZ '2026-12-10 08:01:00+00'),
('OPS-DASH','p01',500,'synthetic:capture/DASH/p01',
 TIMESTAMPTZ '2026-12-10 08:01:00+00'),
('OPS-DASH','p02',500,'synthetic:capture/DASH/p02',
 TIMESTAMPTZ '2026-12-10 08:01:00+00'),
('RECS-LOW','p01',1500,'synthetic:capture/RECS/p01',
 TIMESTAMPTZ '2026-12-10 08:01:00+00'),
('RECS-LOW','p02',1500,'synthetic:capture/RECS/p02',
 TIMESTAMPTZ '2026-12-10 08:01:00+00');
```

### 8.4. Kiểm nguồn theo từng partition

```sql
SELECT
    e.batch_id,e.partition_id,e.expected_rows,
    c.captured_rows,
    e.expected_rows-COALESCE(c.captured_rows,0)
        AS missing_or_excess_rows,
    CASE
        WHEN c.partition_id IS NULL
            THEN 'MISSING_PARTITION'
        WHEN c.captured_rows<>e.expected_rows
            THEN 'ROW_COUNT_MISMATCH'
        ELSE 'MATCHED'
    END AS source_partition_state
FROM dq_gate_expected_partitions AS e
LEFT JOIN dq_gate_captured_partitions AS c
  ON c.batch_id=e.batch_id
 AND c.partition_id=e.partition_id
 AND c.captured_at<=b.evaluation_as_of
ORDER BY e.batch_id,e.partition_id;
```

**Kỳ vọng:** chỉ `PAY-BLOCK/p03` là `ROW_COUNT_MISMATCH` (expected 1.000, captured 980); 8 partitions còn lại matched. `missing_or_excess_rows` âm nếu captured vượt expected; không làm `GREATEST(0,...)` rồi bỏ mất extra rows khi audit.

## 9. PostgreSQL: expected rule obligations có phiên bản

### 9.1. Bảng nghĩa vụ, không lấy “rule nào chạy thì tính rule đó”

```sql
CREATE TABLE dq_gate_rule_obligations (
    batch_id           TEXT NOT NULL
        REFERENCES dq_gate_batches(batch_id),
    rule_id            TEXT NOT NULL,
    rule_version       TEXT NOT NULL,
    gate_class         TEXT NOT NULL
        CHECK (gate_class IN ('HARD','BUDGET','MONITOR')),
    max_failure_bp     INTEGER NOT NULL DEFAULT 0
        CHECK (max_failure_bp BETWEEN 0 AND 10000),
    expected_eval_rows BIGINT NOT NULL
        CHECK (expected_eval_rows>0),
    owner_role         TEXT NOT NULL,
    rationale_ref      TEXT NOT NULL,
    PRIMARY KEY (batch_id,rule_id),
    CHECK (
        gate_class='BUDGET' OR max_failure_bp=0
    )
);
```

Mỗi row là **một nghĩa vụ phải xem xét trong batch**. Với datasets có expected population bằng 0 được xác thực, một policy riêng phải hỗ trợ **declared empty scope** thay vì âm thầm bỏ rule vì `expected_eval_rows>0`; ràng buộc này chỉ phục vụ fixture không rỗng. `rule_version` và `rationale_ref` là dữ kiện cần thiết để tái lập chính sách; production còn cần policy signature/effective period, source authority và requirements thuộc người dùng/đối tác.

### 9.2. Nạp chính xác 13 obligations

```sql
INSERT INTO dq_gate_rule_obligations (
    batch_id,rule_id,rule_version,gate_class,
    max_failure_bp,expected_eval_rows,
    owner_role,rationale_ref
) VALUES
('PAY-BLOCK','PAY_ID','v1','HARD',0,4000,
 'PAYMENTS_STEWARD','synthetic:policy/PAY-ID'),
('PAY-BLOCK','PAY_AMOUNT','v1','HARD',0,4000,
 'PAYMENTS_STEWARD','synthetic:policy/PAY-AMOUNT'),
('PAY-BLOCK','PAY_REFERENCE','v1','HARD',0,4000,
 'PAYMENTS_STEWARD','synthetic:policy/PAY-REFERENCE'),
('PAY-BLOCK','PAY_UNIQUE','v1','HARD',0,4000,
 'PAYMENTS_STEWARD','synthetic:policy/PAY-UNIQUE'),

('PAY-CLEAN','CLEAN_ID','v1','HARD',0,100,
 'PAYMENTS_STEWARD','synthetic:policy/CLEAN-ID'),
('PAY-CLEAN','CLEAN_AMOUNT','v1','HARD',0,100,
 'PAYMENTS_STEWARD','synthetic:policy/CLEAN-AMOUNT'),

('OPS-DASH','DASH_SCHEMA','v1','HARD',0,1000,
 'ANALYTICS_OWNER','synthetic:policy/DASH-SCHEMA'),
('OPS-DASH','DASH_KPI','v1','HARD',0,1000,
 'ANALYTICS_OWNER','synthetic:policy/DASH-KPI'),
('OPS-DASH','DASH_LABEL','v1','BUDGET',100,1000,
 'ANALYTICS_OWNER','synthetic:policy/DASH-LABEL'),
('OPS-DASH','DASH_LINEAGE','v1','MONITOR',0,1000,
 'ANALYTICS_OWNER','synthetic:policy/DASH-LINEAGE'),

('RECS-LOW','REC_ID','v1','HARD',0,3000,
 'RECOMMENDATIONS_OWNER','synthetic:policy/REC-ID'),
('RECS-LOW','REC_CATEGORY','v1','BUDGET',500,3000,
 'RECOMMENDATIONS_OWNER','synthetic:policy/REC-CATEGORY'),
('RECS-LOW','REC_DRIFT','v1','MONITOR',0,3000,
 'RECOMMENDATIONS_OWNER','synthetic:policy/REC-DRIFT');
```

**Không suy rằng rule không có trong obligations là không quan trọng.** Một cơ chế governance phải có authoritative **data contract → policy manifest reconciliation** để xác nhận mọi rule cần thiết đã được đưa vào bảng. Fixture giả định 13 obligations là đầy đủ **trong phạm vi bài học**, không phải bộ tiêu chuẩn chung của các sản phẩm có tên tương tự.

### 9.3. Một mức rủi ro không có nghĩa mọi rule cùng nghiêm ngặt

Mỗi HIGH/MEDIUM/LOW có thể gồm nhiều HARD, BUDGET và MONITOR. Ví dụ ngay ở LOW, `REC_ID` vẫn HARD vì thiếu ID có thể làm join sai; ở MEDIUM, `DASH_KPI` HARD vì KPI điều hành phải đúng. Phân loại **theo field/consumer/impact**, không chỉ tên product.

## 10. PostgreSQL: lưu kết quả kiểm tra và attempt audit

### 10.1. Tách kết quả rule khỏi policy

```sql
CREATE TABLE dq_gate_rule_evaluations (
    batch_id             TEXT NOT NULL,
    rule_id              TEXT NOT NULL,
    attempt_no           INTEGER NOT NULL
        CHECK (attempt_no>0),
    source_snapshot_ref  TEXT NOT NULL,
    policy_version       TEXT NOT NULL,
    rule_version         TEXT NOT NULL,
    result_state         TEXT NOT NULL
        CHECK (result_state IN (
            'PASS','FAIL','PENDING','ERROR','NOT_RUN'
        )),
    evaluated_rows       BIGINT NOT NULL
        CHECK (evaluated_rows>=0),
    failed_rows          BIGINT NOT NULL
        CHECK (failed_rows>=0),
    evidence_ref         TEXT NOT NULL,
    recorded_at          TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (batch_id,rule_id,attempt_no),
    FOREIGN KEY (batch_id,rule_id)
        REFERENCES dq_gate_rule_obligations(batch_id,rule_id),
    CHECK (failed_rows<=evaluated_rows),
    CHECK (
        (result_state='PASS' AND failed_rows=0)
        OR (result_state='FAIL' AND failed_rows>0)
        OR result_state IN ('PENDING','ERROR','NOT_RUN')
    )
);
```

**Bằng chứng là bất biến theo attempt**: muốn rerun thì tạo `attempt_no` mới và giữ attempt cũ, không `UPDATE` đè các findings đã dùng làm quyết định release. Trong production, cần source object digest, rule evaluator build, rule outcome signatures, authorization và immutable/append-only controls (DDL một mình không bảo đảm cấm UPDATE).

### 10.2. Nạp 13 rule evaluations tổng hợp

```sql
INSERT INTO dq_gate_rule_evaluations (
    batch_id,rule_id,attempt_no,source_snapshot_ref,
    policy_version,rule_version,
    result_state,evaluated_rows,failed_rows,
    evidence_ref,recorded_at
) VALUES
('PAY-BLOCK','PAY_ID',1,'synthetic:pay-block-snapshot',
 'risk-demo-v1','v1','PASS',3980,0,
 'synthetic:result/PAY-ID',
 TIMESTAMPTZ '2026-12-10 08:20:00+00'),
('PAY-BLOCK','PAY_AMOUNT',1,'synthetic:pay-block-snapshot',
 'risk-demo-v1','v1','FAIL',3980,2,
 'synthetic:result/PAY-AMOUNT',
 TIMESTAMPTZ '2026-12-10 08:20:00+00'),
('PAY-BLOCK','PAY_REFERENCE',1,'synthetic:pay-block-snapshot',
 'risk-demo-v1','v1','PENDING',3970,0,
 'synthetic:result/PAY-REFERENCE',
 TIMESTAMPTZ '2026-12-10 08:20:00+00'),
('PAY-BLOCK','PAY_UNIQUE',1,'synthetic:pay-block-snapshot',
 'risk-demo-v1','v1','FAIL',3980,1,
 'synthetic:result/PAY-UNIQUE',
 TIMESTAMPTZ '2026-12-10 08:20:00+00'),

('PAY-CLEAN','CLEAN_ID',1,'synthetic:pay-clean-snapshot',
 'risk-demo-v1','v1','PASS',100,0,
 'synthetic:result/CLEAN-ID',
 TIMESTAMPTZ '2026-12-10 08:20:00+00'),
('PAY-CLEAN','CLEAN_AMOUNT',1,'synthetic:pay-clean-snapshot',
 'risk-demo-v1','v1','PASS',100,0,
 'synthetic:result/CLEAN-AMOUNT',
 TIMESTAMPTZ '2026-12-10 08:20:00+00'),

('OPS-DASH','DASH_SCHEMA',1,'synthetic:dash-snapshot',
 'risk-demo-v1','v1','PASS',1000,0,
 'synthetic:result/DASH-SCHEMA',
 TIMESTAMPTZ '2026-12-10 08:20:00+00'),
('OPS-DASH','DASH_KPI',1,'synthetic:dash-snapshot',
 'risk-demo-v1','v1','PASS',1000,0,
 'synthetic:result/DASH-KPI',
 TIMESTAMPTZ '2026-12-10 08:20:00+00'),
('OPS-DASH','DASH_LABEL',1,'synthetic:dash-snapshot',
 'risk-demo-v1','v1','FAIL',1000,8,
 'synthetic:result/DASH-LABEL',
 TIMESTAMPTZ '2026-12-10 08:20:00+00'),
('OPS-DASH','DASH_LINEAGE',1,'synthetic:dash-snapshot',
 'risk-demo-v1','v1','ERROR',0,0,
 'synthetic:result/DASH-LINEAGE-ERROR',
 TIMESTAMPTZ '2026-12-10 08:20:00+00'),

('RECS-LOW','REC_ID',1,'synthetic:recs-snapshot',
 'risk-demo-v1','v1','PASS',3000,0,
 'synthetic:result/REC-ID',
 TIMESTAMPTZ '2026-12-10 08:20:00+00'),
('RECS-LOW','REC_CATEGORY',1,'synthetic:recs-snapshot',
 'risk-demo-v1','v1','FAIL',3000,120,
 'synthetic:result/REC-CATEGORY',
 TIMESTAMPTZ '2026-12-10 08:20:00+00'),
('RECS-LOW','REC_DRIFT',1,'synthetic:recs-snapshot',
 'risk-demo-v1','v1','PENDING',0,0,
 'synthetic:result/REC-DRIFT-PENDING',
 TIMESTAMPTZ '2026-12-10 08:20:00+00');
```

### 10.3. Kết quả đã xảy ra khác phán quyết cửa

`DASH_LABEL` có `result_state='FAIL'` và `failed_rows=8`, **không phải PASS**. Gate có thể chấp nhận 8/1.000 vì một **ngân sách được phê duyệt**. Nếu dashboard downstream dùng nhãn đó để phân loại đúng quyền hoặc dẫn dắt quyết định quan trọng, quy tắc **không còn thích hợp là BUDGET** và phải review policy.

`DASH_LINEAGE` có `ERROR, evaluated_rows=0` nhưng không có phát hiện fail; điều đó vẫn là **unknown**, không phải `0 violations, all good`. Tách execution health/observability khỏi result of business checks.

## 11. PostgreSQL: tính lại nguồn từ manifest

### 11.1. View đánh giá đủ partition và đủ rows

```sql
CREATE VIEW dq_gate_source_assessments AS
SELECT
    b.batch_id,b.data_product,b.risk_tier,
    b.policy_version,b.source_snapshot_ref,
    b.source_finalized,b.manifest_verified,
    COUNT(e.partition_id) AS expected_partition_n,
    COUNT(c.partition_id) AS captured_partition_n,
    COALESCE(SUM(e.expected_rows),0) AS expected_rows,
    COALESCE(SUM(c.captured_rows),0) AS captured_rows,
    COUNT(e.partition_id) FILTER (
        WHERE c.partition_id IS NULL
    ) AS missing_partition_n,
    COUNT(e.partition_id) FILTER (
        WHERE c.partition_id IS NOT NULL
          AND c.captured_rows<>e.expected_rows
    ) AS mismatched_partition_n
FROM dq_gate_batches AS b
LEFT JOIN dq_gate_expected_partitions AS e
  ON e.batch_id=b.batch_id
LEFT JOIN dq_gate_captured_partitions AS c
  ON c.batch_id=e.batch_id
 AND c.partition_id=e.partition_id
GROUP BY
    b.batch_id,b.data_product,b.risk_tier,
    b.policy_version,b.source_snapshot_ref,
    b.source_finalized,b.manifest_verified;
```

Nguồn **bắt đầu từ `dq_gate_batches`** để một batch không có manifest/capture vẫn xuất hiện trong kết quả. `COUNT(e.partition_id)=0` là **manifest missing/unverified**, không đồng nghĩa expected empty batch hợp lệ. `COALESCE` ở đây chỉ dùng để **hiển thị count**; nhánh quyết định vẫn kiểm expected partition count và flags trước khi có thể PASS.

### 11.2. Xem nguồn trước khi đánh giá quy tắc

```sql
SELECT
    batch_id,expected_partition_n,
    captured_partition_n,expected_rows,captured_rows,
    missing_partition_n,mismatched_partition_n,
    CASE
        WHEN NOT manifest_verified
          OR NOT source_finalized
          OR expected_partition_n=0
            THEN 'UNVERIFIED_SOURCE_FRAME'
        WHEN missing_partition_n>0
          OR mismatched_partition_n>0
          OR expected_rows<>captured_rows
            THEN 'SOURCE_INCOMPLETE_OR_MISMATCH'
        ELSE 'SOURCE_COUNTS_MATCHED'
    END AS source_gate_state
FROM dq_gate_source_assessments
ORDER BY batch_id;
```

**Kỳ vọng:**

| Batch | Expected rows | Captured rows | Source gate |
| --- | ---: | ---: | --- |
| PAY-BLOCK | 4.000 | 3.980 | SOURCE_INCOMPLETE_OR_MISMATCH |
| PAY-CLEAN | 100 | 100 | SOURCE_COUNTS_MATCHED |
| OPS-DASH | 1.000 | 1.000 | SOURCE_COUNTS_MATCHED |
| RECS-LOW | 3.000 | 3.000 | SOURCE_COUNTS_MATCHED |

**Chưa đủ để nói full source PASS:** Count-matched không ngăn **một expected event bị thiếu và một event bất ngờ bù số lượng**. Production phải kiểm **expected→actual và actual→expected source identities**, object hashes/sequence bounds, partition manifests, cutoffs và stale watermarks. Fixture này giới hạn ở partition/row-count check.

## 12. PostgreSQL: đánh giá rules từ obligations thay vì từ results

### 12.1. Phải chọn attempt phù hợp snapshot/policy

Nếu một evaluator ghi:

```text
PAY_AMOUNT attempt 1: FAIL, source snapshot A
PAY_AMOUNT attempt 2: PASS, source snapshot B
```

thì không thể ghép `attempt2 PASS` với manifest **snapshot A** và nói lô A đã PASS. **Cùng batch/rule ID không đủ**: cần scope, source version, policy version, rule version và cutoff tương thích.

### 12.2. View rule assessment với trạng thái riêng

```sql
CREATE VIEW dq_gate_rule_assessments AS
WITH ranked_evaluations AS (
    SELECT
        r.*,
        ROW_NUMBER() OVER (
            PARTITION BY r.batch_id,r.rule_id
            ORDER BY r.attempt_no DESC
        ) AS attempt_rank
    FROM dq_gate_rule_evaluations AS r
    JOIN dq_gate_batches AS b
      ON b.batch_id=r.batch_id
    WHERE r.recorded_at<=b.evaluation_as_of
),
latest AS (
    SELECT *
    FROM ranked_evaluations
    WHERE attempt_rank=1
)
SELECT
    b.batch_id,b.data_product,b.risk_tier,
    o.rule_id,o.rule_version,o.gate_class,
    o.expected_eval_rows,o.max_failure_bp,
    r.attempt_no,r.result_state,
    r.evaluated_rows,r.failed_rows,
    r.evidence_ref,
    CASE
        WHEN r.attempt_no IS NULL
            THEN CASE
                WHEN o.gate_class='MONITOR'
                    THEN 'MONITOR_UNKNOWN'
                ELSE 'REQUIRED_UNKNOWN'
            END
        WHEN r.source_snapshot_ref<>b.source_snapshot_ref
          OR r.policy_version<>b.policy_version
          OR r.rule_version<>o.rule_version
            THEN CASE
                WHEN o.gate_class='MONITOR'
                    THEN 'MONITOR_UNKNOWN'
                ELSE 'REQUIRED_UNKNOWN'
            END

        -- Evaluating more than the approved unit frame
        -- is inconsistent evidence, not a reliable pass.
        WHEN r.evaluated_rows>o.expected_eval_rows
            THEN CASE
                WHEN o.gate_class='MONITOR'
                    THEN 'MONITOR_UNKNOWN'
                ELSE 'REQUIRED_UNKNOWN'
            END

        -- Confirmed failures from the correct scope
        -- can block before all other checks finish.
        WHEN o.gate_class='HARD'
         AND r.result_state='FAIL'
         AND r.failed_rows>0
            THEN 'HARD_FAIL_CONFIRMED'
        WHEN o.gate_class='BUDGET'
         AND r.result_state='FAIL'
         AND r.failed_rows::numeric*10000
             >o.expected_eval_rows::numeric*o.max_failure_bp
            THEN 'BUDGET_EXCEEDED'

        -- Missing/partial required evidence is not PASS.
        WHEN r.result_state IN (
            'PENDING','ERROR','NOT_RUN'
        )
            THEN CASE
                WHEN o.gate_class='MONITOR'
                    THEN 'MONITOR_UNKNOWN'
                ELSE 'REQUIRED_UNKNOWN'
            END
        WHEN r.evaluated_rows<>o.expected_eval_rows
            THEN CASE
                WHEN o.gate_class='MONITOR'
                    THEN 'MONITOR_UNKNOWN'
                ELSE 'REQUIRED_UNKNOWN'
            END

        WHEN o.gate_class='HARD'
         AND r.result_state='PASS'
            THEN 'HARD_PASS'
        WHEN o.gate_class='BUDGET'
         AND r.result_state='PASS'
            THEN 'BUDGET_PASS'
        WHEN o.gate_class='BUDGET'
         AND r.result_state='FAIL'
            THEN 'BUDGET_TOLERATED'
        WHEN o.gate_class='MONITOR'
         AND r.result_state='PASS'
            THEN 'MONITOR_PASS'
        WHEN o.gate_class='MONITOR'
         AND r.result_state='FAIL'
            THEN 'MONITOR_FINDING'

        ELSE CASE
            WHEN o.gate_class='MONITOR'
                THEN 'MONITOR_UNKNOWN'
            ELSE 'REQUIRED_UNKNOWN'
        END
    END AS assessed_state
FROM dq_gate_batches AS b
JOIN dq_gate_rule_obligations AS o
  ON o.batch_id=b.batch_id
LEFT JOIN latest AS r
  ON r.batch_id=o.batch_id
 AND r.rule_id=o.rule_id;
```

**Đọc kỹ thứ tự các nhánh:**

- `r.attempt_no IS NULL` là **không có result**, không phải PASS.
- Kết quả thuộc snapshot/policy/rule version khác → không thể dùng làm chứng cứ cho run hiện tại.
- HARD `FAIL` có evidence và `failed_rows>0` → **confirmed blocker** dù còn 20 rows chưa kiểm.
- BUDGET `FAIL` có **known failures vượt số lượng được phép trên expected population** → confirmed exceed; không cần đoán trạng thái những rows còn thiếu để biết ít nhất đã vượt.
- Nếu chưa vượt budget nhưng coverage thiếu, trạng thái vẫn `REQUIRED_UNKNOWN`, **không`BUDGET_TOLERATED`**.
- MONITOR `ERROR/PENDING` → `MONITOR_UNKNOWN`; không xóa, nhưng chính sách minh họa không xem nó là blocker bắt buộc.

**Lưu ý giới hạn production:** DDL này chỉ giữ **latest attempt** được xem xét theo `attempt_no` trước cutoff. Trong hệ thống thật, một attempt mới hơn có thể bị stale/superseded/retracted; phải có **append-only revision log, authority/fencing, conflict-on-retry checks** và định nghĩa rõ latest valid evaluation, không lấy arbitrary `MAX(attempt_no)` làm oracle bất biến.

### 12.3. Xem status từng rule

```sql
SELECT
    batch_id,rule_id,gate_class,
    result_state,evaluated_rows,failed_rows,
    max_failure_bp,assessed_state
FROM dq_gate_rule_assessments
ORDER BY batch_id,rule_id;
```

**Kỳ vọng đáng chú ý:**

| Batch/rule | `assessed_state` | Vì sao |
| --- | --- | --- |
| PAY-BLOCK/PAY_AMOUNT | `HARD_FAIL_CONFIRMED` | Hai amount failures |
| PAY-BLOCK/PAY_UNIQUE | `HARD_FAIL_CONFIRMED` | Một duplicate đã thấy |
| PAY-BLOCK/PAY_ID | `REQUIRED_UNKNOWN` | 3.980/4.000, không được gọi full PASS |
| PAY-BLOCK/PAY_REFERENCE | `REQUIRED_UNKNOWN` | PENDING; mới đánh giá 3.970 |
| PAY-CLEAN/CLEAN_ID,CLEAN_AMOUNT | `HARD_PASS` | Đủ 100/100 và fail=0 |
| OPS-DASH/DASH_LABEL | `BUDGET_TOLERATED` | 8/1.000 = 0,8% ≤1% |
| OPS-DASH/DASH_LINEAGE | `MONITOR_UNKNOWN` | ERROR, không đủ evidence |
| RECS-LOW/REC_CATEGORY | `BUDGET_TOLERATED` | 120/3.000 = 4% ≤5% |
| RECS-LOW/REC_DRIFT | `MONITOR_UNKNOWN` | PENDING |

### 12.4. Không đổi semantics của kết quả rule

`BUDGET_TOLERATED` là **interpretation ở policy layer**. Raw rule `result_state` vẫn `FAIL`. Nếu một dashboard chỉ hiển thị màu xanh cho tolerated failures mà không cho người xem thấy `failed_rows, budget, owner, profile_version`, người dùng có thể hiểu lầm chất lượng đã tốt lên trong khi lỗi thực chưa được sửa.

## 13. PostgreSQL: tổng hợp cổng cho tất cả batches

### 13.1. Tổng hợp cờ, giữ số lượng mỗi trạng thái

```sql
CREATE VIEW dq_gate_rule_summaries AS
SELECT
    batch_id,
    COUNT(*) AS obligation_n,
    COUNT(*) FILTER (
        WHERE gate_class='HARD'
    ) AS hard_obligation_n,
    COUNT(*) FILTER (
        WHERE assessed_state IN (
            'HARD_FAIL_CONFIRMED','BUDGET_EXCEEDED'
        )
    ) AS confirmed_blocker_n,
    COUNT(*) FILTER (
        WHERE assessed_state='REQUIRED_UNKNOWN'
    ) AS required_unknown_n,
    COUNT(*) FILTER (
        WHERE assessed_state='BUDGET_TOLERATED'
    ) AS tolerated_budget_n,
    COUNT(*) FILTER (
        WHERE assessed_state IN (
            'MONITOR_UNKNOWN','MONITOR_FINDING'
        )
    ) AS monitor_warning_n,
    COUNT(*) FILTER (
        WHERE assessed_state IN (
            'HARD_PASS','BUDGET_PASS','MONITOR_PASS'
        )
    ) AS fully_passing_rule_n
FROM dq_gate_rule_assessments
GROUP BY batch_id;
```

`obligation_n` đến từ policy **đã khai báo**, không phải `COUNT(*)` các rules có `PASS`. `MONITOR_UNKNOWN` vẫn nằm trong mẫu số và được hiển thị; chỉ **không được chặn bắt buộc** theo chính sách minh họa.

### 13.2. View gate recommendation

```sql
CREATE VIEW dq_gate_recommendations AS
SELECT
    s.batch_id,s.data_product,s.risk_tier,
    s.expected_partition_n,
    s.captured_partition_n,
    s.expected_rows,s.captured_rows,
    s.missing_partition_n,s.mismatched_partition_n,
    s.source_finalized,s.manifest_verified,
    COALESCE(r.obligation_n,0) AS obligation_n,
    COALESCE(r.confirmed_blocker_n,0)
        AS confirmed_blocker_n,
    COALESCE(r.required_unknown_n,0)
        AS required_unknown_n,
    COALESCE(r.tolerated_budget_n,0)
        AS tolerated_budget_n,
    COALESCE(r.monitor_warning_n,0)
        AS monitor_warning_n,
    CASE
        WHEN COALESCE(r.confirmed_blocker_n,0)>0
            THEN 'BLOCK_CONFIRMED'
        WHEN COALESCE(r.obligation_n,0)=0
            THEN 'UNASSESSED_POLICY_MISSING'
        WHEN NOT s.source_finalized
          OR NOT s.manifest_verified
          OR s.expected_partition_n=0
          OR s.missing_partition_n>0
          OR s.mismatched_partition_n>0
          OR s.captured_rows<>s.expected_rows
            THEN 'UNASSESSED_SOURCE_SCOPE'
        WHEN COALESCE(r.required_unknown_n,0)>0
            THEN 'UNASSESSED_REQUIRED_RULE'
        WHEN COALESCE(r.tolerated_budget_n,0)>0
          OR COALESCE(r.monitor_warning_n,0)>0
            THEN 'REVIEW_REQUIRED_WITH_WARNINGS'
        ELSE 'REVIEW_REQUIRED'
    END AS gate_recommendation
FROM dq_gate_source_assessments AS s
LEFT JOIN dq_gate_rule_summaries AS r
  ON r.batch_id=s.batch_id;
```

**Điểm thiết kế:** `source_assessments` bắt đầu từ **mọi batch**, nên lô không có rule không bị biến mất. Trạng thái `BLOCK_CONFIRMED` được ưu tiên trước missing source để **không che lỗi đã biết**; đồng thời cột `missing_partition_n/mismatched_partition_n/required_unknown_n` vẫn báo tình trạng chưa đủ bằng chứng.

### 13.3. Query kết quả bốn lô

```sql
SELECT
    batch_id,risk_tier,
    expected_rows,captured_rows,
    confirmed_blocker_n,required_unknown_n,
    tolerated_budget_n,monitor_warning_n,
    gate_recommendation
FROM dq_gate_recommendations
ORDER BY batch_id;
```

Kết quả kỳ vọng:

| Batch | Confirmed | Required unknown | Tolerated | Monitor warning | Gate |
| --- | ---: | ---: | ---: | ---: | --- |
| PAY-BLOCK | 2 | 2 | 0 | 0 | **BLOCK_CONFIRMED** |
| PAY-CLEAN | 0 | 0 | 0 | 0 | **REVIEW_REQUIRED** |
| OPS-DASH | 0 | 0 | 1 | 1 | **REVIEW_REQUIRED_WITH_WARNINGS** |
| RECS-LOW | 0 | 0 | 1 | 1 | **REVIEW_REQUIRED_WITH_WARNINGS** |

**Không có trạng thái `AUTO_PUBLISH`** ở đây. Một cổng DQ chỉ cấp một *khuyến nghị bước tiếp theo* dựa trên evidence; khi cần deploy tự động cho những use cases được owner chấp thuận trước, vẫn cần **policy-as-code version, contract scoping, principal authorization và publication transaction** riêng.

### 13.4. Quan sát sự khác nhau giữa “đã chặn” và “chưa biết”

Trong `PAY-BLOCK`:

```text
HARD_FAIL_CONFIRMED: PAY_AMOUNT, PAY_UNIQUE
REQUIRED_UNKNOWN:    PAY_ID, PAY_REFERENCE
SOURCE_GAP:          PAY p03 has 980 of 1000
GATE:                BLOCK_CONFIRMED
PUBLISHED:           NO
```

Người vận hành không nên xóa `REQUIRED_UNKNOWN` khỏi ticket chỉ vì gate đã BLOCK: để mở lại lô sau khi sửa amount và uniqueness, **vẫn cần bổ sung 20 rows và kiểm reference**. Nếu xử lý được lỗi đã biết nhưng bỏ sót bằng chứng, lô sẽ chuyển từ BLOCK sang **UNASSESSED**, không tự thành PASS.

## 14. Kiểm tra nguồn theo danh tính, không chỉ đếm hàng

### 14.1. Count-matching không đủ

Một partition expected 1.000 source event IDs, captured 1.000 rows vẫn có thể **thiếu event E-555** và **lặp event E-444**. Đếm đúng 1.000 không chứng minh completeness. Với source identity có authority, cần hai phép đối soát:

```sql
-- Template only; authoritative tables below are
-- conceptual and are NOT part of the executable fixture.
-- Expected minus observed source-event identities:
SELECT e.batch_id,e.source_event_id
FROM expected_source_ids AS e
LEFT JOIN observed_source_ids AS o
  ON o.batch_id=e.batch_id
 AND o.source_event_id=e.source_event_id
WHERE e.batch_id='PAY-BLOCK'
  AND o.source_event_id IS NULL;
```

```sql
-- Unexpected observed source IDs:
SELECT o.batch_id,o.source_event_id
FROM observed_source_ids AS o
LEFT JOIN expected_source_ids AS e
  ON e.batch_id=o.batch_id
 AND e.source_event_id=o.source_event_id
WHERE o.batch_id='PAY-BLOCK'
  AND e.source_event_id IS NULL;
```

**Hai bảng `expected_source_ids` và `observed_source_ids` chỉ dùng để minh họa SQL anti-join**, không được tạo trong fixture. Production phải dùng **bằng chứng producer/source manifest thực**; không tạo expected set từ chính observed table rồi tự tuyên khớp.

### 14.2. Không dùng tổng amount để thay key identity reconciliation

Một lần nhân bản giao dịch 0 đồng không làm sum amount tăng. Một dòng thiếu 50.000 và một dòng dư 50.000 có thể khiến tổng tiền vẫn khớp. Cần **per-key count, event source identity, unique/replay semantics và amount fidelity** theo grain.

### 14.3. Coverage rule phải có expected population riêng

Rule `PAY_REFERENCE` chỉ kết luận 3.970/4.000 rows, nhưng `failed_rows=0`. Một dashboard tính `1 - 0/3970 = 100%` là **false pass**. Đúng là:

```text
known reference rejects:          0
conclusively evaluated rows:     3,970
expected source rows:            4,000
unresolved:                         30
release-grade reference verdict: UNASSESSED
```

Với rule group-level (unique/join/reconciliation), `expected_eval_rows` có thể **không bằng raw source rows**. Production phải lưu **unit/grain và expected checks** (keys, groups, partitions, pairs) per rule; fixture dùng row-based counts để minh họa đơn giản, không sao chép nguyên ngữ nghĩa này cho mọi rule.

## 15. Cơ chế phê duyệt và phiên bản công bố

### 15.1. Khuyến nghị gate không tự cấp quyền

Một release decision hoàn chỉnh cần ít nhất:

```text
batch_id + data product + expected consumer scope
source snapshot, manifest and watermarks
policy/rule/evaluator versions
all required rule results and evidence refs
gate recommendation and unresolved findings
risk owner + DQ owner approvals
valid_from/expiry/conditions
publication version and rollback reference
downstream consumer acknowledgement where necessary
```

Với `REVIEW_REQUIRED`, engine chỉ kết luận không thấy vi phạm của bộ nghĩa vụ khai báo trong scope có bằng chứng; **business owner vẫn phải approve** và quyền phát hành phải nằm ở principal/service được ủy quyền. Với cảnh báo, approval cần nêu rõ rủi ro còn tồn tại, mức phơi nhiễm và remediation plan.

### 15.2. Bảng minh họa cho approval có thời hạn

```sql
CREATE TABLE dq_gate_approvals (
    batch_id              TEXT NOT NULL
        REFERENCES dq_gate_batches(batch_id),
    approval_id            TEXT NOT NULL,
    gate_recommendation    TEXT NOT NULL
        CHECK (gate_recommendation IN (
            'REVIEW_REQUIRED',
            'REVIEW_REQUIRED_WITH_WARNINGS'
        )),
    decision_evidence_ref TEXT NOT NULL,
    approved_by_role      TEXT NOT NULL,
    approved_at           TIMESTAMPTZ NOT NULL,
    expires_at            TIMESTAMPTZ NOT NULL,
    approved_scope_ref    TEXT NOT NULL,
    residual_risk_ref     TEXT NOT NULL,
    approval_state        TEXT NOT NULL
        CHECK (approval_state IN (
            'PENDING','APPROVED','REJECTED','REVOKED'
        )),
    PRIMARY KEY (batch_id,approval_id),
    CHECK (expires_at>approved_at)
);

CREATE TABLE dq_gate_publications (
    publication_id       TEXT PRIMARY KEY,
    batch_id             TEXT NOT NULL,
    approval_id          TEXT NOT NULL,
    publication_version  TEXT NOT NULL,
    source_snapshot_ref  TEXT NOT NULL,
    evidence_ref         TEXT NOT NULL,
    published_at         TIMESTAMPTZ NOT NULL,
    publication_state    TEXT NOT NULL
        CHECK (publication_state IN (
            'PUBLISHED','RETRACTED','SUPERSEDED'
        )),
    UNIQUE (batch_id,publication_version),
    FOREIGN KEY (batch_id,approval_id)
        REFERENCES dq_gate_approvals(
            batch_id,approval_id
        )
);
```

**Cố ý không có `INSERT` vào hai bảng này trong fixture.** Không lô nào được công bố chỉ vì chạy SQL. Các ràng buộc trên chỉ bảo vệ **hình dạng dữ liệu**; **chúng chưa enforce** rằng approval thật sự `APPROVED`, chưa hết hạn, evidence digest không thay đổi và gate recommendation vẫn còn hợp lệ. Production cần **authorization boundary và transactional release service** kiểm lại chính sách/trạng thái ngay trước publish, xử lý TOCTOU/concurrent change và audit người phê duyệt.

### 15.3. Không dùng approval có hiệu lực vô hạn

Một waiver “được chấp thuận từ năm ngoái” không chứng minh được chấp thuận cho source snapshot hôm nay. Approval phải có **scope, expiry, owner, evidence version và revoke path**, đặc biệt khi business risk tăng hoặc consumer mới được thêm vào. Nếu nguồn/cấu trúc/rule versions đổi, cần đánh giá lại.

### 15.4. Bốn hành động sau gate khác nhau

| Kết quả | Hành động điển hình | Không được làm |
| --- | --- | --- |
| `BLOCK_CONFIRMED` | Quarantine, incident, correct/replay, giữ previous approved | Không auto override critical violation |
| `UNASSESSED_*` | Bổ sung source/evidence, retry kiểm, giữ hold | Không báo PASS vì fail=0 |
| `REVIEW_REQUIRED_WITH_WARNINGS` | Review residual risk, consumer restriction, expiry, remediation | Không ẩn warnings trong dashboard |
| `REVIEW_REQUIRED` | Approval thông thường hoặc policy-approved automation | Không coi bản preview là published |

## 16. Ngoại lệ, waiver và phát hành có điều kiện

### 16.1. Ngoại lệ không phải nút tắt rule

Một ngoại lệ hợp lệ phải trả lời:

- **Điều kiện gì đã không đạt?** Rule ID/version, finding count, source scope.
- **Tại sao vẫn có thể sử dụng?** Hệ quả thực tế đã được người chịu rủi ro đánh giá.
- **Ai được phép chấp thuận?** Risk owner, DQ owner, compliance/security khi cần.
- **Dùng cho ai, ở đâu, tới khi nào?** Consumer scope, region, temporal cutoff, expiry.
- **Còn bảo vệ gì?** Fallback, row suppression có kiểm, no-writeback, read-only labels, monitoring, manual checks.
- **Xử lý triệt để thế nào?** Ticket, owner, SLO, rollback/revoke plan.

**Không dùng BUDGET rule để giảm mức nghiêm trọng của một HARD rule** sau khi đã thấy lỗi. Nếu một ngoại lệ cho nghĩa vụ critical được pháp chế/điều hành chấp thuận ở hoàn cảnh đặc biệt, đó phải là **quy trình governance riêng có thẩm quyền và audit**, không phải một tham số code tự chuyển FAIL thành PASS.

### 16.2. Phát hành một phần theo ranh giới có authority

Giả sử batch có 100 partitions, 99 partitions đã đầy đủ và một partition thiếu. Có thể phát hành 99 partitions không? **Không thể trả lời chỉ bằng số 99%**. Cần xem:

- Business keys và unique/reconciliation obligations có thể **giao nhau giữa partitions** không?
- Consumer có chấp nhận **partial completeness** mà không đưa ra quyết định tài chính sai?
- Output có gắn `PARTIAL_SCOPE`, included/excluded partitions, expected coverage, expiry và restrictions không?
- Có nguồn thẩm quyền để xác nhận **99 partitions đó thực sự chốt** không?
- Người dùng downstream có thể **nhận diện thiếu dữ liệu** và tránh đọc nó như full dataset không?
- Rollback/replay khi partition còn lại đến được định nghĩa chưa?

Với payments, **cross-partition uniqueness** và reconciliation có thể làm cả “99 partitions sạch” bị ảnh hưởng. Không tự tách để né critical gate. Với một sản phẩm nội dung không critical, partial preview có thể được phép **trong isolated consumer scope**, được đánh dấu rõ và không thay bản đã duyệt.

### 16.3. Hold-last-good không có nghĩa dữ liệu cũ mãi đúng

Khi batch mới BLOCK, consumer có thể tiếp tục dùng **previous approved version** nếu policy cho phép. Nhưng cần xem:

- Freshness limit và business event-time window.
- Quy tắc nào bị vi phạm, có thể làm previous version đã sai không?
- Consumer có được thông báo đang đọc **stale-but-approved** không?
- Có regulatory/settlement deadlines buộc phải ngừng sử dụng thay vì giữ dữ liệu cũ không?

Đừng hiển thị “service healthy” chỉ vì API vẫn trả dữ liệu cũ. Báo rõ `last_approved_version, staleness, current_batch_blocked`.

## 17. Trước khi chuyển gate vào production

### 17.1. Đối chiếu hợp đồng giữa các đội

| Nhóm trách nhiệm | Điều cần phê duyệt |
| --- | --- |
| Source/producer owner | Manifest, version/cutoff, expected IDs và correction process |
| Data product owner | Grain, consumer use cases, tác động sai và quality SLO |
| DQ rule owner | Expected rules, logic, versions, evidence, false positive/negative |
| Data platform owner | Scheduler, retries, checkpoint, idempotency, rollback, telemetry |
| Risk/compliance/security | Hard obligations, exceptions, protected data, approvals |
| Consumer owner | Hành vi khi BLOCK/UNASSESSED/PARTIAL/stale và nhận thông báo |

Nếu một rule là HARD mà đội consumer lại **không có fallback khi BLOCK**, đó là một **rủi ro thiết kế cần giải quyết trước khi phát hành**, không phải lý do để bỏ rule.

### 17.2. Bốn chế độ triển khai theo mức tin cậy

```text
SHADOW_ONLY:
  compute gate, never block / never publish by itself

CANARY:
  limited approved scope, compare with baseline controls

ENFORCED:
  policy-aware hold/approval/release; evidence and rollback

EMERGENCY_RECOVERY:
  predefined incident plan, human roles,
  no silent bypass of critical requirements
```

Chuyển `SHADOW_ONLY→ENFORCED` cần đo **false blocks, false passes, decision stability, source completeness và consumer impact**, không chỉ số lượng rule được tạo. Một shadow gate PASS trong 99% runs có thể sai nếu 1% runs còn lại gồm các giao dịch critical.

### 17.3. Công bố phải gắn với chính xác evaluation

Nếu cùng batch ID được replay, source snapshot hoặc rule version có thể đổi. Approval từ run trước **không tự gắn** sang run sau. Cần **decision evidence ref/digest** và transaction kiểm rằng publication đọc đúng snapshot/policy đã được approve. Chỉ mục `batch_id` không đủ để buộc điều này.

## 18. Runbook lỗi gate và khôi phục

### 18.1. Khi HARD FAIL đã xác nhận

1. Ghi `incident_id, batch_id, policy/rule version, source snapshot, failure evidence`.
2. **Ngăn new publish** trong scope; xác định previous approved artifact có thể giữ hay phải retract.
3. Kiểm source completeness, rule evaluator correctness và nguồn authoritative.
4. Phân biệt **source data bug** với **false-positive rule bug**; cả hai đều cần evidence.
5. Quarantine error rows/groups, tránh sửa tùy tiện trong curated.
6. Source owner sửa bằng **new source version/correction event** hoặc approved deterministic mapping.
7. Re-evaluate expected rules trên snapshot mới/được pin, giữ attempts.
8. Xin approval mới; publish một **versioned artifact** và audit downstream.
9. Bổ sung regression tests, phòng ngừa lặp lại.

### 18.2. Khi rule PENDING/ERROR

1. Kiểm error do timeout, thiếu source reference, parser, quyền truy cập hay compute pressure.
2. Giữ trạng thái `UNASSESSED_REQUIRED_RULE` nếu rule bắt buộc và chưa có blocker đã xác nhận.
3. Retry có **bounded exponential backoff/jitter**, tránh retry storm khi reference service quá tải.
4. Chỉ dùng snapshot fallback khi được **phê duyệt theo độ mới và scope**.
5. Không chuyển trạng thái sang PASS vì `failed_rows=0` trong lúc error.
6. Theo dõi `attempt_no`, source snapshot, rule version và compare-on-retry.
7. Nếu quá deadline, escalation theo risk tier và consumer impact, không force-pass.

### 18.3. Khi SOURCE_INCOMPLETE

1. Đối chiếu expected manifest và captured partitions/hashes/offsets.
2. Phân biệt missing event IDs, row count mismatch và late partitions.
3. Kiểm ingestion lag, DLQ, retention horizon, producer outages và backfills.
4. Replay source có **idempotency** để không tạo duplicates mới.
5. Bảo đảm completeness gate được tính từ **source authority**, không từ tập đã nhận.
6. Sau khi đủ nguồn, re-evaluate các rules critical trên **cùng finalized scope**.

### 18.4. Khi BUDGET failures tăng

Nếu `RECS-LOW/REC_CATEGORY` tăng từ 120/3000 lên 180/3000 = 6%, vượt ngưỡng 5%:

```text
old: 120/3000 = 4% -> BUDGET_TOLERATED
new: 180/3000 = 6% -> BUDGET_EXCEEDED
gate: BLOCK_CONFIRMED (unless separate authorized policy)
```

Không chữa bằng cách nâng budget 5%→7% ở runtime mà không có **policy version, source-owner risk assessment và rollout**. Đầu tiên kiểm data distribution, producer mapping, reference set và consumer impact. Tolerance được thiết kế để quản lý rủi ro có giới hạn, không để hợp thức hóa drift liên tục.

## 19. Java 17: máy quyết định risk gate độc lập

Ví dụ sau dùng JDK 17 thuần, mô phỏng **cùng bốn batches, 9 expected partitions, 13 obligations và 13 results** như phần PostgreSQL. Chương trình:

- Không đọc database/source thật, không gọi mạng hoặc publish.
- Phân biệt enum `HARD/BUDGET/MONITOR` và `PASS/FAIL/PENDING/ERROR/NOT_RUN`.
- Tính completeness từ expected partition inventory, **không** từ results đã có.
- Gắn result với **snapshot/policy/rule version** trước khi xem xét.
- Ưu tiên **confirmed failures** trước unresolved/missing evidence.
- Ghi cờ source gap, required unknown, budget tolerated và monitor warnings riêng.
- Kiểm rằng `REVIEW_REQUIRED` vẫn chỉ là **khuyến nghị**, không phải approval.
- Chạy một số negative mutation tests không cần chỉnh dữ liệu production.

### 19.1. Java 17 — định nghĩa dữ liệu và chính sách

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class RiskBasedDqGateDemo {
    enum Mode { HARD, BUDGET, MONITOR }
    enum State { PASS, FAIL, PENDING, ERROR, NOT_RUN }

    enum RuleDecision {
        HARD_PASS,
        HARD_FAIL_CONFIRMED,
        BUDGET_PASS,
        BUDGET_TOLERATED,
        BUDGET_EXCEEDED,
        MONITOR_PASS,
        MONITOR_FINDING,
        MONITOR_UNKNOWN,
        REQUIRED_UNKNOWN
    }

    enum GateDecision {
        BLOCK_CONFIRMED,
        UNASSESSED_POLICY_MISSING,
        UNASSESSED_SOURCE_SCOPE,
        UNASSESSED_REQUIRED_RULE,
        REVIEW_REQUIRED_WITH_WARNINGS,
        REVIEW_REQUIRED
    }

    record Batch(
        String id,
        String product,
        String tier,
        String policyVersion,
        String sourceSnapshot,
        boolean sourceFinalized,
        boolean manifestVerified
    ) {}

    record ExpectedPartition(
        String batchId,
        String partitionId,
        long expectedRows
    ) {}

    record CapturedPartition(
        String batchId,
        String partitionId,
        long capturedRows
    ) {}

    record Obligation(
        String batchId,
        String ruleId,
        String ruleVersion,
        Mode mode,
        long expectedEvaluationRows,
        int maxFailureBasisPoints
    ) {}

    record Evaluation(
        String batchId,
        String ruleId,
        int attempt,
        String sourceSnapshot,
        String policyVersion,
        String ruleVersion,
        State state,
        long evaluatedRows,
        long failedRows
    ) {}

    record SourceAudit(
        int expectedPartitions,
        int capturedPartitions,
        long expectedRows,
        long capturedRows,
        int missingPartitions,
        int mismatchPartitions,
        int unexpectedPartitions,
        boolean complete
    ) {}

    record GateResult(
        String batchId,
        GateDecision decision,
        SourceAudit source,
        int obligations,
        int confirmedBlockers,
        int requiredUnknown,
        int budgetTolerated,
        int monitorWarnings
    ) {}

    static final String POLICY="risk-demo-v1";

    static List<Batch> fixtureBatches() {
        return List.of(
            new Batch(
                "PAY-BLOCK","PAYMENTS","HIGH",POLICY,
                "synthetic:pay-block-snapshot",true,true
            ),
            new Batch(
                "PAY-CLEAN","PAYMENTS","HIGH",POLICY,
                "synthetic:pay-clean-snapshot",true,true
            ),
            new Batch(
                "OPS-DASH","OPERATIONS_DASHBOARD","MEDIUM",
                POLICY,"synthetic:dash-snapshot",true,true
            ),
            new Batch(
                "RECS-LOW","RECOMMENDATIONS","LOW",
                POLICY,"synthetic:recs-snapshot",true,true
            )
        );
    }

    static List<ExpectedPartition> expectedPartitions() {
        return List.of(
            new ExpectedPartition("PAY-BLOCK","p01",1000),
            new ExpectedPartition("PAY-BLOCK","p02",1000),
            new ExpectedPartition("PAY-BLOCK","p03",1000),
            new ExpectedPartition("PAY-BLOCK","p04",1000),
            new ExpectedPartition("PAY-CLEAN","p01",100),
            new ExpectedPartition("OPS-DASH","p01",500),
            new ExpectedPartition("OPS-DASH","p02",500),
            new ExpectedPartition("RECS-LOW","p01",1500),
            new ExpectedPartition("RECS-LOW","p02",1500)
        );
    }

    static List<CapturedPartition> capturedPartitions() {
        return List.of(
            new CapturedPartition("PAY-BLOCK","p01",1000),
            new CapturedPartition("PAY-BLOCK","p02",1000),
            new CapturedPartition("PAY-BLOCK","p03",980),
            new CapturedPartition("PAY-BLOCK","p04",1000),
            new CapturedPartition("PAY-CLEAN","p01",100),
            new CapturedPartition("OPS-DASH","p01",500),
            new CapturedPartition("OPS-DASH","p02",500),
            new CapturedPartition("RECS-LOW","p01",1500),
            new CapturedPartition("RECS-LOW","p02",1500)
        );
    }

    static List<Obligation> obligations() {
        return List.of(
            new Obligation(
                "PAY-BLOCK","PAY_ID","v1",
                Mode.HARD,4000,0
            ),
            new Obligation(
                "PAY-BLOCK","PAY_AMOUNT","v1",
                Mode.HARD,4000,0
            ),
            new Obligation(
                "PAY-BLOCK","PAY_REFERENCE","v1",
                Mode.HARD,4000,0
            ),
            new Obligation(
                "PAY-BLOCK","PAY_UNIQUE","v1",
                Mode.HARD,4000,0
            ),
            new Obligation(
                "PAY-CLEAN","CLEAN_ID","v1",
                Mode.HARD,100,0
            ),
            new Obligation(
                "PAY-CLEAN","CLEAN_AMOUNT","v1",
                Mode.HARD,100,0
            ),
            new Obligation(
                "OPS-DASH","DASH_SCHEMA","v1",
                Mode.HARD,1000,0
            ),
            new Obligation(
                "OPS-DASH","DASH_KPI","v1",
                Mode.HARD,1000,0
            ),
            new Obligation(
                "OPS-DASH","DASH_LABEL","v1",
                Mode.BUDGET,1000,100
            ),
            new Obligation(
                "OPS-DASH","DASH_LINEAGE","v1",
                Mode.MONITOR,1000,0
            ),
            new Obligation(
                "RECS-LOW","REC_ID","v1",
                Mode.HARD,3000,0
            ),
            new Obligation(
                "RECS-LOW","REC_CATEGORY","v1",
                Mode.BUDGET,3000,500
            ),
            new Obligation(
                "RECS-LOW","REC_DRIFT","v1",
                Mode.MONITOR,3000,0
            )
        );
    }

    static String snapshot(String batchId) {
        return switch (batchId) {
            case "PAY-BLOCK" ->
                "synthetic:pay-block-snapshot";
            case "PAY-CLEAN" ->
                "synthetic:pay-clean-snapshot";
            case "OPS-DASH" ->
                "synthetic:dash-snapshot";
            case "RECS-LOW" ->
                "synthetic:recs-snapshot";
            default -> throw new IllegalArgumentException(
                "Unknown fixture batch "+batchId
            );
        };
    }

    static Evaluation eval(
        String batchId,String ruleId,State state,
        long evaluated,long failed
    ) {
        return new Evaluation(
            batchId,ruleId,1,snapshot(batchId),
            POLICY,"v1",state,evaluated,failed
        );
    }

    static List<Evaluation> evaluations() {
        return List.of(
            eval("PAY-BLOCK","PAY_ID",State.PASS,3980,0),
            eval("PAY-BLOCK","PAY_AMOUNT",State.FAIL,3980,2),
            eval("PAY-BLOCK","PAY_REFERENCE",State.PENDING,3970,0),
            eval("PAY-BLOCK","PAY_UNIQUE",State.FAIL,3980,1),
            eval("PAY-CLEAN","CLEAN_ID",State.PASS,100,0),
            eval("PAY-CLEAN","CLEAN_AMOUNT",State.PASS,100,0),
            eval("OPS-DASH","DASH_SCHEMA",State.PASS,1000,0),
            eval("OPS-DASH","DASH_KPI",State.PASS,1000,0),
            eval("OPS-DASH","DASH_LABEL",State.FAIL,1000,8),
            eval("OPS-DASH","DASH_LINEAGE",State.ERROR,0,0),
            eval("RECS-LOW","REC_ID",State.PASS,3000,0),
            eval("RECS-LOW","REC_CATEGORY",State.FAIL,3000,120),
            eval("RECS-LOW","REC_DRIFT",State.PENDING,0,0)
        );
    }

    static String partitionKey(
        String batchId,String partitionId
    ) {
        return batchId+"::"+partitionId;
    }

    static String ruleKey(
        String batchId,String ruleId
    ) {
        return batchId+"::"+ruleId;
    }

    static SourceAudit auditSource(
        Batch batch,
        List<ExpectedPartition> expected,
        List<CapturedPartition> captured
    ) {
        Map<String,Long> expectedMap=new HashMap<>();
        Map<String,Long> capturedMap=new HashMap<>();
        long totalExpected=0;
        long totalCaptured=0;

        for (ExpectedPartition p:expected) {
            if (!p.batchId().equals(batch.id())) continue;
            String k=partitionKey(
                p.batchId(),p.partitionId()
            );
            if (p.expectedRows()<0
                || expectedMap.putIfAbsent(
                    k,p.expectedRows()
                )!=null) {
                throw new IllegalArgumentException(
                    "Invalid/duplicate expected partition: "+k
                );
            }
            totalExpected+=p.expectedRows();
        }

        for (CapturedPartition p:captured) {
            if (!p.batchId().equals(batch.id())) continue;
            String k=partitionKey(
                p.batchId(),p.partitionId()
            );
            if (p.capturedRows()<0
                || capturedMap.putIfAbsent(
                    k,p.capturedRows()
                )!=null) {
                throw new IllegalArgumentException(
                    "Invalid/duplicate captured partition: "+k
                );
            }
            totalCaptured+=p.capturedRows();
        }

        int missing=0;
        int mismatched=0;
        int unexpected=0;
        for (var entry:expectedMap.entrySet()) {
            Long got=capturedMap.get(entry.getKey());
            if (got==null) {
                missing++;
            } else if (!got.equals(entry.getValue())) {
                mismatched++;
            }
        }
        for (String key:capturedMap.keySet()) {
            if (!expectedMap.containsKey(key)) {
                unexpected++;
            }
        }

        boolean complete =
            batch.sourceFinalized()
            && batch.manifestVerified()
            && !expectedMap.isEmpty()
            && missing==0
            && mismatched==0
            && unexpected==0
            && totalExpected==totalCaptured;

        return new SourceAudit(
            expectedMap.size(),capturedMap.size(),
            totalExpected,totalCaptured,
            missing,mismatched,unexpected,complete
        );
    }

    static RuleDecision unknownFor(Mode mode) {
        return mode==Mode.MONITOR
            ? RuleDecision.MONITOR_UNKNOWN
            : RuleDecision.REQUIRED_UNKNOWN;
    }

    static boolean exceedsBudget(
        long failed,long expected,int maxBp
    ) {
        // Avoid long overflow in general-purpose code.
        java.math.BigInteger left =
            java.math.BigInteger.valueOf(failed)
                .multiply(
                    java.math.BigInteger.valueOf(10000)
                );
        java.math.BigInteger right =
            java.math.BigInteger.valueOf(expected)
                .multiply(
                    java.math.BigInteger.valueOf(maxBp)
                );
        return left.compareTo(right)>0;
    }

    static RuleDecision assessRule(
        Batch batch,Obligation o,Evaluation e
    ) {
        if (e==null) {
            return unknownFor(o.mode());
        }
        if (!e.sourceSnapshot().equals(
                batch.sourceSnapshot()
            )
            || !e.policyVersion().equals(
                batch.policyVersion()
            )
            || !e.ruleVersion().equals(
                o.ruleVersion()
            )
            || e.evaluatedRows()<0
            || e.failedRows()<0
            || e.failedRows()>e.evaluatedRows()
            || e.evaluatedRows()
                >o.expectedEvaluationRows()
            || (e.state()==State.PASS
                && e.failedRows()!=0)
            || (e.state()==State.FAIL
                && e.failedRows()==0)) {
            return unknownFor(o.mode());
        }

        // Known HARD failures block regardless of
        // whether remaining rows/rules were evaluated.
        if (o.mode()==Mode.HARD
            && e.state()==State.FAIL
            && e.failedRows()>0) {
            return RuleDecision.HARD_FAIL_CONFIRMED;
        }
        // More confirmed failures than allowed budget
        // is already a sufficient blocker.
        if (o.mode()==Mode.BUDGET
            && e.state()==State.FAIL
            && exceedsBudget(
                e.failedRows(),
                o.expectedEvaluationRows(),
                o.maxFailureBasisPoints()
            )) {
            return RuleDecision.BUDGET_EXCEEDED;
        }

        if (e.state()==State.ERROR
            || e.state()==State.PENDING
            || e.state()==State.NOT_RUN
            || e.evaluatedRows()
                !=o.expectedEvaluationRows()) {
            return unknownFor(o.mode());
        }

        if (o.mode()==Mode.HARD) {
            return e.state()==State.PASS
                ? RuleDecision.HARD_PASS
                : RuleDecision.REQUIRED_UNKNOWN;
        }
        if (o.mode()==Mode.BUDGET) {
            return e.state()==State.PASS
                ? RuleDecision.BUDGET_PASS
                : RuleDecision.BUDGET_TOLERATED;
        }
        return e.state()==State.PASS
            ? RuleDecision.MONITOR_PASS
            : e.state()==State.FAIL
                ? RuleDecision.MONITOR_FINDING
                : RuleDecision.MONITOR_UNKNOWN;
    }

    static Map<String,Evaluation> latest(
        List<Evaluation> evaluations
    ) {
        Map<String,Evaluation> byRule=new HashMap<>();
        for (Evaluation e:evaluations) {
            String k=ruleKey(e.batchId(),e.ruleId());
            if (e.attempt()<=0) {
                throw new IllegalArgumentException(
                    "Invalid attempt "+k
                );
            }
            Evaluation old=byRule.get(k);
            if (old==null || e.attempt()>old.attempt()) {
                byRule.put(k,e);
            } else if (e.attempt()==old.attempt()) {
                throw new IllegalArgumentException(
                    "Conflicting same-attempt evaluation "+k
                );
            }
        }
        return byRule;
    }

    static GateResult decide(
        Batch batch,
        List<ExpectedPartition> expected,
        List<CapturedPartition> captured,
        List<Obligation> obligations,
        List<Evaluation> evaluations
    ) {
        SourceAudit src=auditSource(
            batch,expected,captured
        );
        Map<String,Evaluation> results=latest(evaluations);

        int n=0;
        int blockers=0;
        int requiredUnknown=0;
        int tolerated=0;
        int monitorWarnings=0;
        Set<String> obligationsSeen=new HashSet<>();

        for (Obligation o:obligations) {
            if (!o.batchId().equals(batch.id())) continue;
            String k=ruleKey(o.batchId(),o.ruleId());
            if (!obligationsSeen.add(k)) {
                throw new IllegalArgumentException(
                    "Duplicate rule obligation "+k
                );
            }
            n++;
            if (o.expectedEvaluationRows()<=0
                || o.maxFailureBasisPoints()<0
                || o.maxFailureBasisPoints()>10000
                || (o.mode()!=Mode.BUDGET
                    && o.maxFailureBasisPoints()!=0)) {
                throw new IllegalArgumentException(
                    "Invalid rule policy "+k
                );
            }
            RuleDecision rd=assessRule(
                batch,o,results.get(k)
            );
            switch (rd) {
                case HARD_FAIL_CONFIRMED,
                     BUDGET_EXCEEDED -> blockers++;
                case REQUIRED_UNKNOWN -> requiredUnknown++;
                case BUDGET_TOLERATED -> tolerated++;
                case MONITOR_UNKNOWN,
                     MONITOR_FINDING -> monitorWarnings++;
                default -> { }
            }
        }

        GateDecision decision;
        if (blockers>0) {
            decision=GateDecision.BLOCK_CONFIRMED;
        } else if (n==0) {
            decision=GateDecision.UNASSESSED_POLICY_MISSING;
        } else if (!src.complete()) {
            decision=GateDecision.UNASSESSED_SOURCE_SCOPE;
        } else if (requiredUnknown>0) {
            decision=GateDecision.UNASSESSED_REQUIRED_RULE;
        } else if (tolerated>0 || monitorWarnings>0) {
            decision=GateDecision.REVIEW_REQUIRED_WITH_WARNINGS;
        } else {
            decision=GateDecision.REVIEW_REQUIRED;
        }
        return new GateResult(
            batch.id(),decision,src,n,
            blockers,requiredUnknown,
            tolerated,monitorWarnings
        );
    }

    static void expect(
        String label,Object actual,Object expected
    ) {
        if (!Objects.equals(actual,expected)) {
            throw new AssertionError(
                label+": expected="+expected
                +" actual="+actual
            );
        }
    }

    static Batch getBatch(
        List<Batch> batches,String id
    ) {
        return batches.stream()
            .filter(b -> b.id().equals(id))
            .findFirst()
            .orElseThrow();
    }

    public static void main(String[] args) {
        List<Batch> batches=fixtureBatches();
        List<ExpectedPartition> expected=
            expectedPartitions();
        List<CapturedPartition> captured=
            capturedPartitions();
        List<Obligation> rules=obligations();
        List<Evaluation> results=evaluations();

        Map<String,GateResult> decisions=new HashMap<>();
        for (Batch b:batches) {
            GateResult g=decide(
                b,expected,captured,rules,results
            );
            decisions.put(b.id(),g);
            System.out.printf(
                "%s [%s] source=%d/%d "
                +"parts=%d/%d blockers=%d unknown=%d "
                +"tolerated=%d monitor=%d -> %s%n",
                b.id(),b.tier(),
                g.source().capturedRows(),
                g.source().expectedRows(),
                g.source().capturedPartitions(),
                g.source().expectedPartitions(),
                g.confirmedBlockers(),
                g.requiredUnknown(),
                g.budgetTolerated(),
                g.monitorWarnings(),
                g.decision()
            );
        }

        GateResult blocked=decisions.get("PAY-BLOCK");
        expect(
            "PAY-BLOCK gate",blocked.decision(),
            GateDecision.BLOCK_CONFIRMED
        );
        expect(
            "PAY-BLOCK known HARD failures",
            blocked.confirmedBlockers(),2
        );
        expect(
            "PAY-BLOCK required unresolved",
            blocked.requiredUnknown(),2
        );
        expect(
            "PAY-BLOCK expected source",
            blocked.source().expectedRows(),4000L
        );
        expect(
            "PAY-BLOCK captured source",
            blocked.source().capturedRows(),3980L
        );
        expect(
            "PAY-BLOCK mismatched partitions",
            blocked.source().mismatchPartitions(),1
        );
        expect(
            "PAY-CLEAN recommendation",
            decisions.get("PAY-CLEAN").decision(),
            GateDecision.REVIEW_REQUIRED
        );
        expect(
            "DASH recommendation",
            decisions.get("OPS-DASH").decision(),
            GateDecision.REVIEW_REQUIRED_WITH_WARNINGS
        );
        expect(
            "RECS recommendation",
            decisions.get("RECS-LOW").decision(),
            GateDecision.REVIEW_REQUIRED_WITH_WARNINGS
        );
        expect(
            "DASH tolerated budget count",
            decisions.get("OPS-DASH").budgetTolerated(),1
        );
        expect(
            "RECS tolerated budget count",
            decisions.get("RECS-LOW").budgetTolerated(),1
        );

        // Mutation 1: remove mandatory result.
        List<Evaluation> absentClean=new ArrayList<>(results);
        absentClean.removeIf(
            e -> e.batchId().equals("PAY-CLEAN")
                && e.ruleId().equals("CLEAN_AMOUNT")
        );
        expect(
            "Missing mandatory result cannot PASS",
            decide(
                getBatch(batches,"PAY-CLEAN"),
                expected,captured,rules,absentClean
            ).decision(),
            GateDecision.UNASSESSED_REQUIRED_RULE
        );

        // Mutation 2: exceed REC_CATEGORY's 5% budget.
        List<Evaluation> overBudget=new ArrayList<>(results);
        overBudget.removeIf(
            e -> e.batchId().equals("RECS-LOW")
                && e.ruleId().equals("REC_CATEGORY")
        );
        overBudget.add(
            eval(
                "RECS-LOW","REC_CATEGORY",
                State.FAIL,3000,180
            )
        );
        expect(
            "6% category failure blocks",
            decide(
                getBatch(batches,"RECS-LOW"),
                expected,captured,rules,overBudget
            ).decision(),
            GateDecision.BLOCK_CONFIRMED
        );

        // Mutation 3: result belongs to another snapshot.
        List<Evaluation> wrongSnapshot=new ArrayList<>(results);
        wrongSnapshot.removeIf(
            e -> e.batchId().equals("OPS-DASH")
                && e.ruleId().equals("DASH_SCHEMA")
        );
        wrongSnapshot.add(
            new Evaluation(
                "OPS-DASH","DASH_SCHEMA",1,
                "synthetic:WRONG-snapshot",
                POLICY,"v1",State.PASS,1000,0
            )
        );
        expect(
            "Cross-snapshot result not accepted",
            decide(
                getBatch(batches,"OPS-DASH"),
                expected,captured,rules,wrongSnapshot
            ).decision(),
            GateDecision.UNASSESSED_REQUIRED_RULE
        );

        // Mutation 4: captured partition not in manifest.
        List<CapturedPartition> unexpected=new ArrayList<>(captured);
        unexpected.add(
            new CapturedPartition("PAY-CLEAN","p99",10)
        );
        expect(
            "Unknown source partition not ignored",
            decide(
                getBatch(batches,"PAY-CLEAN"),
                expected,unexpected,rules,results
            ).decision(),
            GateDecision.UNASSESSED_SOURCE_SCOPE
        );

        // Mutation 5: no declared policy obligations.
        List<Obligation> missingPolicy=new ArrayList<>(rules);
        missingPolicy.removeIf(
            o -> o.batchId().equals("PAY-CLEAN")
        );
        expect(
            "Zero obligations not treated as PASS",
            decide(
                getBatch(batches,"PAY-CLEAN"),
                expected,captured,missingPolicy,results
            ).decision(),
            GateDecision.UNASSESSED_POLICY_MISSING
        );

        System.out.println(
            "Gate logic verified on the synthetic fixture. "
            +"No batch was approved or published."
        );
    }
}
```

### 19.2. Kết quả chương trình minh họa

```text
PAY-BLOCK [HIGH] source=3980/4000 parts=4/4
  blockers=2 unknown=2 tolerated=0 monitor=0
  -> BLOCK_CONFIRMED

PAY-CLEAN [HIGH] source=100/100 parts=1/1
  blockers=0 unknown=0 tolerated=0 monitor=0
  -> REVIEW_REQUIRED

OPS-DASH [MEDIUM] source=1000/1000 parts=2/2
  blockers=0 unknown=0 tolerated=1 monitor=1
  -> REVIEW_REQUIRED_WITH_WARNINGS

RECS-LOW [LOW] source=3000/3000 parts=2/2
  blockers=0 unknown=0 tolerated=1 monitor=1
  -> REVIEW_REQUIRED_WITH_WARNINGS

Gate logic verified on the synthetic fixture.
No batch was approved or published.
```

Chương trình xuất mỗi summary trên **một dòng thực tế**, bảng trên xuống dòng để dễ đọc. Mã kiểm ba nhánh nguy hiểm: **required result bị mất**, **soft failure vượt budget**, **result từ snapshot sai**, cùng hai biến thể **partition lạ** và **policy obligations rỗng**.

### 19.3. Giới hạn của demo Java

- Số liệu, policies và source references đều hardcoded; không có producer signature/manifest authority thật.
- Mã Java chọn attempt mới nhất theo số thứ tự và **không mô hình hóa cutoff/immutable revisions nâng cao** như SQL; hệ thật cần source snapshot fencing và audit.
- Rule `expectedEvaluationRows` có đơn vị **rows** trong ví dụ; uniqueness/reconciliation trên tập lớn có thể cần **keys, groups hoặc partitions** làm unit.
- Chưa có durable storage, offset checkpoint, concurrent workers, publisher transaction, approval auth, incident ticket hoặc downstream consumer.
- Đã dùng `BigInteger` cho phép so budget để tránh overflow `long` trong phép nhân, nhưng accumulation source totals vẫn dùng `long` và cần overflow checks trong hệ production.
- **Risk tier không tự chuyển thành một threshold runtime**: các obligations chứa chính sách tương ứng đã được owner lựa chọn trước. Nếu thiếu obligation quan trọng so với data contract thực tế, bộ máy này **không thể tự biết**; cần đối soát authoritative policy manifest.

**Đặc biệt:** Đây là bộ **mô phỏng quyết định**, không chứng nhận tính đúng nghiệp vụ của policies hay kết quả chạy production. Theo quy trình học liệu, QA chuyên môn/thực thi thực tế được đánh giá ở giai đoạn riêng; kết quả phía trên là **dự kiến từ fixture**, không phải log chạy chương trình trên hệ thật.

## 20. Ngân sách lỗi phải có chặn phụ và phân nhóm rủi ro

### 20.1. Một ngưỡng tổng không bảo vệ mọi nhóm

Giả sử `REC_CATEGORY` được phép 5% trên 3.000 rows. Nếu 120 lỗi đều thuộc **một phân loại sản phẩm nhạy cảm** hoặc **một tenant nhỏ chỉ có 120 rows**, tỷ lệ global 4% có thể che 100% lỗi ở nhóm đó.

Một policy đủ chặt có thể bổ sung:

```text
global category invalid share <= 5%
AND per-tenant invalid share <= approved per-tenant budget
AND regulated category invalid share == 0
AND source completeness == 100%
AND all mandatory IDs/privacy rules PASS
AND monitor-only deviations disclosed
```

Mọi điều kiện có **unit, slice, authoritative denominator, owner và revision** riêng. Đừng mở rộng ngân sách lỗi cho vấn đề bảo mật hay tính tiền chỉ vì pipeline được phân loại LOW về một khía cạnh.

### 20.2. Một “ngân sách lỗi còn lại” không giống SLO error budget của uptime

DQ budget thường giới hạn **số dòng/giá trị sai có thể chấp nhận trong một scope**. Reliability SLO error budget đo **mức không đáp ứng SLI theo thời gian/yêu cầu dịch vụ**. Chúng có thể cùng tồn tại, nhưng **mẫu số, đơn vị và tiêu chí khôi phục khác nhau**. Đừng dùng 99,9% API uptime để kết luận 99,9% source rows chính xác.

### 20.3. Có ngân sách không có nghĩa lỗi được bỏ qua vĩnh viễn

`RECS-LOW` 120 errors có thể chỉ được đưa vào **manual correction backlog** hoặc fallback “unknown category”, với giới hạn consumer và expiry. DQ owner phải báo **tỷ lệ được xử lý, thời gian tồn đọng, tác động trải nghiệm**; nếu lỗi tăng liên tục, tier/policy cần review thay vì cho phép một ngưỡng cố định làm “màu xanh”.

## 21. Giám sát gate dưới góc nhìn dịch vụ vận hành

### 21.1. Những metric tối thiểu

| Metric | Grain | Mục đích |
| --- | --- | --- |
| `dq_gate_run_total` | Batch/risk tier/product | Tổng số gate được đánh giá |
| `dq_gate_decisions_total` | Gate recommendation | Phân biệt BLOCK/UNASSESSED/REVIEW |
| `dq_gate_confirmed_blockers_n` | Batch/rule severity | Lỗi chắc chắn phải chặn |
| `dq_gate_required_unknown_n` | Batch/required rule | Quy tắc chưa đủ evidence |
| `dq_gate_source_missing_rows_n` | Expected source frame | Thiếu source rows |
| `dq_gate_missing_partitions_n` | Expected manifest | Thiếu partitions |
| `dq_gate_unexpected_source_ids_n` | Source identity set | Nguồn ngoài manifest |
| `dq_gate_rule_coverage_pct` | Expected checks/units | Độ phủ quy tắc |
| `dq_gate_budget_used_bp` | Rule/scope | Sai lệch so với budget |
| `dq_gate_monitor_unknown_n` | Monitor rules | Mất khả năng quan sát |
| `dq_gate_decision_latency_p95` | End-to-end batch decisions | Gate có chốt đúng hạn không? |
| `dq_gate_approval_pending_seconds` | Approval requests | Chậm tại bước phê duyệt |
| `dq_gate_waiver_active_n` | Approved exception scope | Quản lý ngoại lệ |
| `dq_gate_waiver_expired_n` | Exceptions | Cảnh báo waiver quá hạn |
| `dq_gate_publication_staleness_seconds` | Published products | Phiên approved mới nhất cũ đến đâu |
| `dq_gate_replay_backlog_n` | Source partitions / failed batches | Recovery workload |
| `dq_gate_evidence_ref_inaccessible_n` | Auditable evidence refs | Ghi chứng cứ nhưng không đọc lại được |
| `dq_gate_collector_heartbeat_age` | Telemetry subsystem | Phân biệt 0 lỗi với monitor chết |

**Không gắn source raw ID, user ID, số điện thoại, email, account number vào metric labels**; điều đó làm lộ dữ liệu và gây cardinality explosion. Audit chi tiết lưu ở hệ có quyền, metrics chỉ tổng hợp có scope và privacy rules.

### 21.2. Phân biệt rule outcome, coverage và decision khi tính dashboard

```sql
SELECT
    risk_tier,
    gate_recommendation,
    COUNT(*) AS batches,
    SUM(expected_rows) AS expected_rows,
    SUM(captured_rows) AS captured_rows,
    SUM(confirmed_blocker_n) AS confirmed_blockers,
    SUM(required_unknown_n) AS required_unknown_rules,
    SUM(tolerated_budget_n) AS tolerated_rules,
    SUM(monitor_warning_n) AS monitor_warnings
FROM dq_gate_recommendations
GROUP BY risk_tier,gate_recommendation
ORDER BY risk_tier,gate_recommendation;
```

Truy vấn này phục vụ **tổng quan**. Đừng biến group `REVIEW_REQUIRED_WITH_WARNINGS` thành `PASS_ALL_RULES`: trong fixture hai rule BUDGET đều có **raw result FAIL**, và MONITOR ERROR/PENDING cần được hiển thị.

### 21.3. Thống kê budget consumed bằng đúng mẫu số

```sql
SELECT
    batch_id,rule_id,
    evaluated_rows,failed_rows,
    expected_eval_rows,max_failure_bp,
    ROUND(
        10000.0*failed_rows
        /NULLIF(expected_eval_rows,0),2
    ) AS observed_failed_bp,
    assessed_state
FROM dq_gate_rule_assessments
WHERE gate_class='BUDGET'
ORDER BY batch_id,rule_id;
```

**Kỳ vọng:** `DASH_LABEL=80 bp` so budget100 bp; `REC_CATEGORY=400 bp` so budget500 bp. Chỉ diễn giải dưới budget **khi evaluated=expected, result state hợp lệ và source coverage full**. Nếu rule đó chỉ đánh giá 10/1000 rows, phép chia `0/1000=0` **không đủ để cho release**.

### 21.4. Tín hiệu bắt buộc để biết monitoring còn sống

```text
last_expected_evaluation_run
last_successful_collector_heartbeat
last_source_manifest_seen
expected_partitions_per_run
last_rule_evidence_at
last_publication_approval_at
pipeline_queue_depth and lag
```

Dashboard **0 confirmed blockers** khi evaluator chết không phải một kết quả DQ thuận lợi. Trạng thái cần là **STALE_MONITOR/UNASSESSED** nếu expected evaluations chưa xảy ra.

## 22. Chọn cảnh báo theo mức độ rủi ro

### 22.1. Đừng dùng một kênh alert cho mọi findings

| Tình huống | Tuyến cảnh báo minh họa | Hành động |
| --- | --- | --- |
| HARD FAIL ở HIGH financial product | Incident nghiêm trọng, on-call + source owner | BLOCK, preserve evidence, kiểm published version |
| Source partition thiếu, chưa có confirmed fail | Ingestion/data platform on-call | HOLD, kiểm nguồn, deadline và replay |
| Reference evaluator ERROR của HARD | DQ platform + reference owner | UNASSESSED, retry có giới hạn, escalation |
| BUDGET gần đầy | Data steward/owner trend alert | Sửa producer, watch threshold |
| BUDGET vượt ngưỡng | Consumer/product incident theo tier | BLOCK, điều tra và đánh giá rủi ro |
| MONITOR ERROR nhưng không blocking theo approved policy | Alert cảnh báo giám sát | Review observability, hạn hoàn thành |
| Approved waiver sắp hết hạn | Risk owner + reviewer | Renew/revoke có evidence |
| Last-good version vượt freshness SLO | Consumer/data product on-call | Cảnh báo stale, có thể ngừng phục vụ |

Không nâng mọi warning thành pager incident gây nhiễu, nhưng cũng không đưa **HARD financial violations** vào email digest hàng tuần. Routing phải dựa trên impact/tier và urgency, có owner/backup, không chỉ keyword.

### 22.2. Hysteresis và chống “flapping”

Nếu một tỷ lệ nhãn lỗi dao động 0,99% và 1,01% quanh ngưỡng 1%, dashboard và alert có thể liên tục đổi trạng thái. **Không dùng hysteresis để thay đổi quyết định chặn release đã định nghĩa**, vì `>1%` vẫn vượt ngân sách. Có thể áp hysteresis/aggregation cho **thông báo không critical**, trong khi gate tính trên fixed snapshot/contract, có `policy_version` rõ.

### 22.3. Đừng tắt cảnh báo bằng cách tắt gate

Một sự cố produce dữ liệu sai liên tục có thể tạo nhiều alerts. Khắc phục là **dedup incidents, grouping by root cause, quiet period có kiểm và ownership**, không xóa mandatory rules hoặc tự sửa status sang PASS.

## 23. Điều kiện chuyển trạng thái và incident lifecycle

### 23.1. Mỗi thay đổi có chứng cứ

```text
NEW_BATCH
  -> RAW_CAPTURED
  -> SOURCE_MANIFEST_RECONCILED
  -> REQUIRED_RULES_EVALUATED
  -> GATE_RECOMMENDATION
  -> APPROVAL_PENDING/APPROVED
  -> PUBLISHED_VERSIONED
  -> CONSUMER_VERIFIED
```

Nhánh lỗi:

```text
SOURCE_GAP / RULE_ERROR / HARD_FAIL / BUDGET_EXCEEDED
  -> HOLD or BLOCK
  -> INCIDENT or remediation ticket
  -> SOURCE_CORRECTION / RULE_FIX / REPLAY
  -> NEW EVALUATION RUN (retain old)
  -> NEW APPROVAL (if eligible)
  -> NEW PUBLICATION VERSION + downstream comparison
```

Không cho transition `BLOCK→PUBLISHED` chỉ bằng edit trong một cột, không có re-evaluation và approval theo policy.

### 23.2. Repeated retries không được làm trùng lỗi

Gate có thể retry sau mất kết nối. **Idempotency key** cần theo đúng grain:

```text
evaluation_run_id
batch/source snapshot
rule_id/rule_version
attempt identity
finding identity = rule + source key + source version
publication decision version
```

Nếu cùng lỗi source được phát lại ba lần, không đếm thành **ba lỗi business khác nhau** trong KPI chỉ vì có ba processing attempts. Nhưng vẫn cần đếm attempt/retry load và giữ forensic trace. Nếu retry cùng event ID trả payload khác, đó là **source integrity conflict**, không nên `ON CONFLICT DO NOTHING` im lặng.

### 23.3. Sự khác nhau giữa sửa dữ liệu và sửa rule

- **Data correction:** Producer sửa amount/ID bằng phiên bản nguồn mới, vẫn dùng rule đúng đã phê duyệt.
- **Rule correction:** Rule SQL/Java có bug, cần evaluator version mới và chạy lại đúng snapshot.
- **Policy correction:** Ngưỡng/mức HARD/BUDGET thay đổi do approval mới; cần policy version và impact review.
- **Source inventory correction:** Manifest sai, cần authoritative manifest version mới và đối soát lại.

Không gộp bốn nguyên nhân thành hành động `set flag pass`. Nếu rule bug làm false block, việc khắc phục cũng phải tạo **evidence và test** để không chuyển thành false pass.

## 24. Streaming và cửa kiểm soát liên tục

### 24.1. Batch gate không thể chuyển nguyên xi sang từng sự kiện

Với stream, một cửa chất lượng có thể đánh theo:

- **Sự kiện đơn lẻ:** key/format/field checks.
- **Cửa sổ thời gian:** completeness, timeliness, drift, business aggregates.
- **State trên nhiều sự kiện:** uniqueness, referential integrity, source revisions.
- **Publication boundary:** danh sách windows/partitions đã finalized theo watermark/manifest.

Một event vượt qua kiểm tra cú pháp **không chứng minh** cả cửa sổ không có duplicates hoặc amounts đối soát đúng. Event-time watermarks là **ước lượng về tính đầy đủ theo chính sách cho phép late data**, không tự tạo authoritative source counts.

### 24.2. Khi cửa sổ chưa đóng

```text
window: 09:00–09:05 UTC
event-time watermark: 09:04 UTC
allowed lateness: 2 minutes
expected upstream partitions: 4
observed partitions: 3
```

Không báo full-window PASS. Trạng thái phù hợp có thể là `WINDOW_OPEN/UNASSESSED_SOURCE_SCOPE`, tiếp tục bảo quản events/evidence. Khi đủ bằng chứng hoặc vượt deadline, escalation theo tier; không cố đẩy downstream critical decisions bằng provisional counts.

### 24.3. Khi dữ liệu đến muộn sau publication

Nếu một late event hợp lệ xuất hiện sau khi report v1 đã được duyệt, có thể cần:

1. Ghi late event và source version.
2. Đánh giá lại completeness, uniqueness, amounts và affected windows.
3. Tính **new DQ verdict** với source cutoff/correction policy.
4. Phát hành report v2/retraction/compensation nếu được approval.
5. Thông báo consumer đã đọc report v1 và audit downstream.

Không overwrite report lịch sử mà không cho biết version thay đổi, đặc biệt với dữ liệu tài chính/compliance.

### 24.4. Backpressure không biến pending thành PASS

Khi validator chậm hơn ingress, queue tăng. Có thể pause source, bounded queue, admission control, scale theo bottleneck, circuit breaker và deferred validation. Nhưng **không được tắt HARD rule hoặc commit final publish trước durable evidence** chỉ để giữ throughput. Nếu cần provisional output, phải có hợp đồng consumer rõ rằng **không được dùng để ra quyết định critical** và label `NOT_VERIFIED`.

## 25. Bảo mật và quản trị cửa chất lượng

### 25.1. Tách quyền sửa chính sách và quyền phê duyệt

Một người có quyền sửa `max_failure_bp` trong database **không nhất thiết** có quyền release sản phẩm dữ liệu. Cần:

- Role-based access / separation of duties.
- Pull request/code review cho policy-as-code và rule versions.
- Approval theo data product/risk tier và owner đã ủy quyền.
- Restricted raw evidence refs, tránh leak PII/ledger.
- Audit trail của mọi lần đổi threshold/HARD→BUDGET, who/when/why.
- Signed/versioned snapshot hoặc content hash nếu yêu cầu.
- Revoke/expire approvals, khôi phục previous approved artifact có kiểm.

### 25.2. Override không được chuyển dữ liệu nhạy cảm sang kênh ít bảo vệ

Quarantine không đồng nghĩa “ghi hết bản ghi lỗi ra log công khai”. Bản ghi sai có thể chứa số tài khoản, điện thoại, địa chỉ; cần encryption, retention, purpose limitation, tenant isolation và access logs. DQ metrics nên tổng hợp theo scope, không đưa raw IDs vào labels.

### 25.3. Gate cũng có thể là mục tiêu bị vô hiệu hóa

Một attacker hoặc lỗi cấu hình có thể:

- Thay expected population thành 0 để tránh kiểm.
- Bỏ rule bắt buộc khỏi obligations.
- Đổi HARD thành MONITOR.
- Tăng budget từ 1% lên 100%.
- Dùng result từ snapshot cũ.
- Ghi approval giả hoặc kéo dài expiry vô hạn.
- Đẩy evaluator vào ERROR và cấu hình fail-open.

Phải bảo vệ **policy provenance, manifest authority, decision engine, evaluator identities, approval credentials và publication boundary**. Validation code đúng không giúp nếu người dùng có thể tùy ý thay rule scope/threshold.

## 26. Đánh giá false pass, false block và cải tiến hệ thống

### 26.1. Hai loại sai lầm khác nhau

| Loại | Ví dụ | Tác động |
| --- | --- | --- |
| **False pass** | Rule FAIL nhưng bị đếm thành PASS do scope thiếu; publish payment sai | Rủi ro nghiệp vụ, có thể không đảo ngược |
| **False block** | Query bug báo trùng giao dịch nhưng dữ liệu nguồn đúng, chặn thanh toán | Giảm availability, tăng thời gian/cost xử lý |

Rủi ro false pass và false block **không đối xứng** ở mọi product. Với giao dịch critical, false pass có thể nghiêm trọng hơn; với sản phẩm cần real-time nhưng có fallback, false block cũng gây ảnh hưởng vận hành lớn. Điều cần làm là **tăng độ chính xác của rule/evidence**, không đơn giản giảm mức chặn.

### 26.2. Vòng cải tiến định lượng

```mermaid
flowchart TD
    A["Observe gate findings & incident outcomes"] --> B["Root cause by producer/rule/contract"]
    B --> C["Estimate business exposure + false pass/block"]
    C --> D["Propose rule/policy/engineering changes"]
    D --> E["Shadow replay on pinned source snapshots"]
    E --> F["Compare exact decisions + coverage"]
    F --> G{"Approved by owners?"}
    G -->|"No"| D
    G -->|"Yes"| H["Canary + monitored rollout"]
    H --> I["Reconcile consumer outcomes"]
    I --> A
```

Đo **mean time to detect**, **time to restore trusted data**, số batch bị chặn sai, số confirmed failures được phát hiện sớm, exception debt và consumer incidents. Một gate tốt làm giảm **thiệt hại thực**, không chỉ tăng số rule hoặc tăng tỷ lệ PASS.

### 26.3. Phân tích thay đổi nguồn

Nếu lô Recommendations liên tục có 4% invalid category, câu hỏi cải tiến:

1. Lỗi tập trung ở producer nào, release nào, tenant nào?
2. Có mapping cũ, source schema drift hay reference catalog chưa đồng bộ?
3. Fallback consumer đang làm gì với category invalid?
4. Có tăng 4%→4,5%→4,9% qua nhiều runs không?
5. Chi phí fix upstream so với manual correction/consumer impact?
6. Mức ngân sách 5% còn phù hợp với use case hiện tại không?

**Ngân sách đang nằm trong ngưỡng** không có nghĩa không cần root-cause analysis. Không đợi tới 5,01% mới xem xu hướng.

## 27. Hoạch định triển khai risk gate theo từng giai đoạn

### 27.1. Chuẩn bị hợp đồng trước khi viết `if (errorRate > threshold)`

Một risk gate **không thể suy mọi rule bắt buộc từ tên “HIGH”**. Đầu tiên business owner phải xác nhận:

```text
data product and intended consumer decisions
logical grain and source identity
authoritative source manifest / partition inventory
business impact and risk tier
hard obligations (non-waivable in ordinary path)
budgeted rules + denominator + subgroups + max bp
monitor-only rules with reason and review date
evidence completeness rules and snapshot semantics
approval roles / separation of duties
previous-approved-version fallback policy
publication scope and versioning
recovery deadlines and downstream communication
```

Nếu không có một dòng mô tả **trường hợp FAIL này có ảnh hưởng gì**, khó giải thích vì sao nó là HARD hoặc BUDGET. Nếu không có **ai sở hữu ngân sách**, ngưỡng 1% dễ trở thành số tùy tiện mà engineering âm thầm đổi.

### 27.2. Shadow evaluation trên những giai đoạn dữ liệu có thật

Trước khi bật chặn, có thể replay các snapshots đã biết kết quả nghiệp vụ và so:

- Những batch từng gây incident có bị chặn đúng thời điểm không?
- Những batch sạch có bị chặn sai vì missing rule metadata hoặc false positives không?
- Có **ngày nghỉ, end-of-month, late data, multi-tenant skew, empty batches** chưa test không?
- Có quy tắc source authority bị stale khi reference cập nhật không?
- Có rule PENDING quá deadline và service cuối cùng đã fail-open không?
- Có quyết định DQ được tính trên **hai snapshots khác nhau** không?

Không được dùng shadow pass rate làm chứng nhận production nếu **historical expected manifests và incident labels không độc lập**.

### 27.3. Canary có mục tiêu và rollback rõ ràng

Trong canary, chọn data product/tenant/consumer có thẩm quyền sử dụng **preview/isolated output**; không canary bằng cách thả unverified payment events vào luồng giao dịch thật. Theo dõi: exact decision parity, source coverage, unknown states, on-call load, consumer validation, false pass/block evidence và fallback staleness. Rollback policy phải biết **bản published nào đang active** và làm sao ngừng dùng artifact rủi ro.

### 27.4. Định nghĩa tiêu chí “đã vận hành” đúng nghĩa

Một gate chưa thể coi là live chỉ vì code đã merge:

| Tiêu chí | Bằng chứng cần thấy |
| --- | --- |
| Expected contract | Source manifest, rule obligation manifest, owner |
| Enforcement | Test chặn confirmed HARD failures, pending required, scope gap |
| Authorization | Approvals có scope/expiry, không sửa trực tiếp PASS |
| Recovery | Runbook, controlled replay/correction, idempotency |
| Observability | Dashboards + collector heartbeat + alert routing |
| Consumer controls | READ restricted preview, fallback, versioning, revoke |
| Improvement | Feedback loop, QA incidents, drift/regression testing |

“Có dashboard màu xanh” là rất xa so với **đã vận hành hiệu quả**.

## 28. Ghi nhận quyết định có thể giải thích

### 28.1. Decision envelope cho audit và consumers

```text
decision_id: synthetic:GATE-PAY-BLOCK-001
data_product: PAYMENTS
batch_id: PAY-BLOCK
risk_tier: HIGH
source_snapshot: synthetic:pay-block-snapshot
policy_version: risk-demo-v1
source_expected_partitions: 4
source_captured_partitions: 4
source_expected_rows: 4000
source_captured_rows: 3980
source_mismatched_partitions: 1 (p03)
confirmed_hard_fails: 2 (amount, uniqueness)
required_unknown: 2 (ID coverage, reference pending)
gate_recommendation: BLOCK_CONFIRMED
approved_to_publish: false
published_new_version: false
owners: PAYMENTS_STEWARD + platform on-call
next_action: preserve evidence; source correction;
             replay; rerun all required checks;
             reapprove a new version only when eligible
```

Một bản quyết định phải cho consumer biết **vì sao chưa được dùng** và điều gì còn thiếu để đánh giá lại. Đừng trả mỗi `isQualityPass=false` mà không có origin, rule ID/evidence và owner, vì đội vận hành sẽ mất thời gian đoán lỗi.

### 28.2. Record ngân sách với cảnh báo

```text
decision_id: synthetic:GATE-OPS-DASH-001
batch_id: OPS-DASH
source_expected/captured: 1000/1000
critical rules: DASH_SCHEMA PASS, DASH_KPI PASS
budgeted rule: DASH_LABEL FAIL, 8/1000=0.8%
approved budget: 1.0% (100 bp), policy risk-demo-v1
monitoring: DASH_LINEAGE ERROR, no conclusion
gate_recommendation: REVIEW_REQUIRED_WITH_WARNINGS
business_approval: NOT_GRANTED_IN_FIXTURE
publication: NOT_PUBLISHED
residual risk: label quality and missing monitor evidence
consumer limitation: must be approved if published
remediation: fix labels, restore lineage monitor
```

Đừng gọi bản này **all checks passed**. Nó chỉ có **2/2 HARD rules đủ điều kiện**, một BUDGET rule đã FAIL nhưng trong ngưỡng và một MONITOR rule ERROR chưa kết luận. Cách trình bày minh bạch là một phần của kiểm soát chất lượng.

### 28.3. Tránh thừa thông tin nhạy cảm trong audit công khai

Evidence envelope nên chứa `source_record_ref` dạng có quyền thay vì raw account/customer values. Những bảng raw payment amounts hoặc error payloads cần access control riêng. Reviewers có thể được cung cấp **bounded redacted sample** và đường dẫn tới full evidence restricted, không export toàn bộ lỗi cho mọi thành viên Slack/email.

## 29. Các anti-pattern dễ biến cửa DQ thành hình thức

| Anti-pattern | Vì sao nguy hiểm | Cách thiết kế thay thế |
| --- | --- | --- |
| `job.exit_code=0` ⇒ data PASS | Engine chạy xong không chứng minh nghiệp vụ | Rule evidence + coverage + gate |
| Chỉ đếm số rules đã PASS | Rules chưa chạy biến mất | Expected obligations LEFT JOIN |
| `failed=0` khi ERROR | Không có kết quả bị hiểu là không có lỗi | Explicit UNKNOWN/ERROR |
| Dùng tỷ lệ lỗi trên captured rows và bỏ missing | False full-scope pass | Manifest/identity reconciliation |
| Dùng 1% cho mọi nguồn | Không phản ánh risk impact | Product/rule-specific policy |
| HIGH tier được hạ HARD thành SOFT vì thời hạn | Che critical risk | Incident escalation/governance riêng |
| BUDGET rule FAIL được đổi nhãn PASS | Che vi phạm thực | FAIL + TOLERATED interpretation |
| BUDGET rule PENDING được tính 0% | Thấp giả tạo | Required unknown |
| MONITOR ERROR bị xóa khỏi bảng | Mất observability | MONITOR_UNKNOWN warning |
| Chọn attempt mới nhất từ snapshot khác | Gộp bằng chứng không tương thích | Snapshot/policy/rule version fencing |
| Source count khớp nhưng IDs sai | Thiếu một event + trùng event khác | Two-way source identity checks |
| Không kiểm empty batch | No rows ⇒ no findings ⇒ PASS | Explicit expected empty contract |
| Không có policy obligations | 0/0 checks tính 100% | UNASSESSED_POLICY_MISSING |
| Chỉ dùng aggregate percent | Lỗi tập trung tenant critical | Subgroup/amount exposure gates |
| Tăng ngưỡng khi production đỏ | Hợp thức hóa data drift | Approved versioned policy change |
| Waiver không expiry/scope | Override tồn tại vô hạn | Bounded waiver with risk owner |
| Khuyến nghị REVIEW được coi như PUBLISHED | Bỏ bước approval | Separate approval and publisher |
| Tự sửa `is_pass=true` trong DB | Không có kiểm soát nguồn | Append-only decision + auth |
| HOLD previous version nhưng không báo stale | Consumer tưởng dữ liệu mới | Staleness labels and SLO |
| Quarantine ghi raw PII vào logs | Lộ dữ liệu nhạy cảm | Restricted evidence refs |
| Retry không idempotent | Nhân findings/side effects | Exact identity and attempts |
| Source correction ghi đè raw | Mất audit lineage | Versioned source correction |
| Tính ngưỡng bằng float không rõ mẫu số | Sai rounding/boundary | Integer bp, exact population |
| Không kiểm overflow khi tính budget | So ngưỡng sai trên dữ liệu lớn | Numeric/BigInteger + tests |
| Local partition pass ⇒ global uniqueness pass | Trùng xuyên partitions bị bỏ | Global identity reconciliation |
| Watermark ⇒ expected source complete | Watermark không là source manifest | Manifest and lateness policy |
| Chỉ đo BLOCK rate | Gate có thể block mọi batch | False-pass/false-block evaluation |
| Tắt alerts khi nhiều lỗi | Che root cause | Group incident, repair producer |
| Không lưu policy/rule/evaluator version | Không thể tái lập quyết định | Versioned evidence envelope |
| Bản preview bị API gọi như production | Consumer dùng dữ liệu chưa kiểm | Access isolation + restrictions |

### 29.1. Năm câu hỏi cần có trong code review

1. Nếu một **HARD rule FAIL** trên một dòng đã xác nhận, hệ có bao giờ phát hành vì tỷ lệ lỗi nhỏ không?
2. Nếu **source/manifest/required rule không có**, hệ trả UNKNOWN hay vô tình PASS?
3. Nếu một **MONITOR ERROR**, người vận hành và approver có nhìn thấy không?
4. Nếu nguồn đến sau cutoff hoặc kết quả thuộc policy version khác, gate có từ chối ghép bằng chứng không?
5. Nếu một review policy cho phép cảnh báo, **ai đã chấp thuận**, có ràng buộc consumers/expiry và có thể rollback không?

## 30. Ma trận 90 ca kiểm thử cửa DQ theo mức rủi ro

Mỗi test được lưu với **input fixture/snapshot, manifest/policy/rule version, expected gate recommendation, source/rule flags, error evidence, owner và run ID**. Khi kiểm hệ thực, phải xác nhận sự khác nhau giữa **logic test giả lập** và business source truth có thẩm quyền.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| T01 | `PAY-BLOCK` có 4 expected partitions | `expected_partition_n=4` |
| T02 | `PAY-BLOCK/p03` expected 1.000, captured 980 | `ROW_COUNT_MISMATCH`, thiếu 20 |
| T03 | `PAY-BLOCK` tổng expected 4.000 | Source expected 4.000 |
| T04 | `PAY-BLOCK` tổng captured 3.980 | Source captured 3.980, không gọi full complete |
| T05 | Bốn tên partitions đều có | Presence 4/4 **không** phủ quyết mismatch p03 |
| T06 | `PAY-CLEAN` expected và captured 100 | Source count matched |
| T07 | `OPS-DASH` 2×500 | 1.000 expected/captured |
| T08 | `RECS-LOW` 2×1.500 | 3.000 expected/captured |
| T09 | Tổng các expected partitions fixture | 9 partitions |
| T10 | Source capture timestamp sau `evaluation_as_of` | Không tính như evidence tại cutoff |
| T11 | `PAY_ID` PASS trên 3.980/4.000 | `REQUIRED_UNKNOWN`, không full PASS |
| T12 | `PAY_AMOUNT` FAIL 2/3.980 | `HARD_FAIL_CONFIRMED` |
| T13 | `PAY_UNIQUE` FAIL 1/3.980 | `HARD_FAIL_CONFIRMED` |
| T14 | `PAY_REFERENCE` PENDING 3.970/4.000 | `REQUIRED_UNKNOWN` |
| T15 | `PAY_REFERENCE` failed=0 khi PENDING | Không chuyển thành PASS |
| T16 | PAY batch còn 2 HARD FAIL và 2 unknown | `BLOCK_CONFIRMED`, vẫn ghi unknown |
| T17 | `PAY-CLEAN/CLEAN_ID` PASS 100/100 | `HARD_PASS` |
| T18 | `PAY-CLEAN/CLEAN_AMOUNT` PASS 100/100 | `HARD_PASS` |
| T19 | PAY-CLEAN có hai HARD PASS + đủ nguồn | `REVIEW_REQUIRED`, chưa publish |
| T20 | PAY-CLEAN đổi một rule PASS thành FAIL 1 row | `BLOCK_CONFIRMED` dù chỉ 1% |
| T21 | `DASH_SCHEMA` PASS 1000/1000 | `HARD_PASS` |
| T22 | `DASH_KPI` PASS 1000/1000 | `HARD_PASS` |
| T23 | `DASH_LABEL` FAIL 8/1000, budget1% | Raw FAIL; `BUDGET_TOLERATED` |
| T24 | DASH_LABEL exactly 10/1000 | 1% bằng ngưỡng, tolerated nếu all evidence complete |
| T25 | DASH_LABEL 11/1000 | 1,1% >1%, `BUDGET_EXCEEDED` |
| T26 | `DASH_LINEAGE` ERROR 0 eval | `MONITOR_UNKNOWN`, có cảnh báo |
| T27 | OPS-DASH hard passes + tolerated + monitor unknown | `REVIEW_REQUIRED_WITH_WARNINGS` |
| T28 | `REC_ID` PASS 3000/3000 | `HARD_PASS` |
| T29 | `REC_CATEGORY` FAIL 120/3000, budget5% | 4% ⇒ `BUDGET_TOLERATED` |
| T30 | `REC_DRIFT` PENDING | `MONITOR_UNKNOWN` |
| T31 | REC_CATEGORY exactly 150/3000 | 5% bằng ngân sách, tolerated |
| T32 | REC_CATEGORY 151/3000 | >5%, `BUDGET_EXCEEDED` |
| T33 | REC_CATEGORY 180/3000 | 6%, `BLOCK_CONFIRMED` |
| T34 | `BUDGET` 0 fails nhưng result PENDING | `REQUIRED_UNKNOWN`, không budget PASS |
| T35 | `BUDGET` 8 fails/1000 nhưng eval500/1000 | `REQUIRED_UNKNOWN` nếu chưa đủ coverage |
| T36 | HARD FAIL 1 row, 1 other rule ERROR | Confirmed blocker thắng, ERROR vẫn ghi |
| T37 | Required rule ERROR nhưng không known fail | `UNASSESSED_REQUIRED_RULE` |
| T38 | Required rule NOT_RUN | `UNASSESSED_REQUIRED_RULE` |
| T39 | Required result missing hoàn toàn | `UNASSESSED_REQUIRED_RULE` |
| T40 | Monitor missing hoàn toàn, required rules đủ | Warning nếu MONITOR class được phê duyệt |
| T41 | Một expected partition không xuất hiện | `UNASSESSED_SOURCE_SCOPE` nếu chưa có known blocker |
| T42 | Source 1000 rows nhưng 999 captured | `UNASSESSED_SOURCE_SCOPE` |
| T43 | Count 1000 vẫn thiếu event ID và thêm event lạ | Identity anti-joins phát hiện, count-only không đủ |
| T44 | Source manifest không có partition nào | `UNASSESSED_SOURCE_SCOPE`/missing policy, không PASS |
| T45 | Không khai báo bất kỳ expected rule | `UNASSESSED_POLICY_MISSING` |
| T46 | No evaluation results nhưng obligations có | Required unknown, không return empty table |
| T47 | Batch có expected declared zero rows hợp lệ | Cần separate approved empty-scope contract |
| T48 | Captured partition không có trong manifest | Unexpected source finding/hold |
| T49 | Expected manifest chưa verified | `UNASSESSED_SOURCE_SCOPE` |
| T50 | Source chưa finalized | `UNASSESSED_SOURCE_SCOPE` |
| T51 | Hard result thuộc source snapshot khác | `REQUIRED_UNKNOWN` |
| T52 | Result policy version khác batch | `REQUIRED_UNKNOWN` |
| T53 | Result rule version khác obligation | `REQUIRED_UNKNOWN` |
| T54 | Result recorded sau as-of | Không dùng làm bằng chứng của cutoff trước |
| T55 | Có nhiều attempts, older PASS/newer FAIL cùng scope | Latest authorized attempt selected; retain prior evidence |
| T56 | Có two same-attempt conflicting results | Reject/flag evaluator integrity, không chọn ngẫu nhiên |
| T57 | `PASS` mà `failed_rows>0` | Invalid result contract; không dùng làm PASS |
| T58 | `FAIL` mà `failed_rows=0` | Inconsistent result; require investigation |
| T59 | `failed_rows>evaluated_rows` | Reject invalid evaluation |
| T60 | `evaluated_rows>expected_rows` | Evidence scope mismatch/unknown, không release |
| T61 | Chuyển PAY_AMOUNT HARD→BUDGET không approval | Unauthorized policy drift; reject |
| T62 | Tăng REC_CATEGORY budget5%→7% tại runtime | Policy version/owner approval required |
| T63 | Waiver hết hạn | Không còn quyền release theo waiver |
| T64 | Waiver cho DASH_LABEL dùng để bỏ PAY_AMOUNT HARD | Không có quyền áp sang product/rule khác |
| T65 | REVIEW_REQUIRED không có business approval | Không được publish |
| T66 | REVIEW_WITH_WARNINGS được review nhưng scope khác | Không dùng approval cho scope này |
| T67 | Approval đã REVOKED | Publisher phải từ chối |
| T68 | Publish dùng source snapshot mới hơn approval | Reject TOCTOU/stale approval |
| T69 | PAY-BLOCK bị BLOCK, previous approved version vẫn hoạt động | Báo stale/freshness; không coi new batch PASS |
| T70 | Previous approved version vượt freshness SLO | Escalation/stop use theo consumer contract |
| T71 | 99/100 partitions clean, unique key global | Không tự partial publish nếu có cross-partition risk |
| T72 | Partial preview cho low-risk consumer được duyệt | Gắn scope/unknown/restrictions, không gọi full source |
| T73 | Source retry cùng event identity và payload | Idempotent final effect, audit attempts |
| T74 | Same event ID nhưng payload khác khi replay | Integrity conflict, không ignore |
| T75 | Checkpoint trước durable evidence/sink rồi crash | Test phát hiện mất dữ liệu/bằng chứng |
| T76 | Sink commit trước checkpoint, retry | Dùng idempotency tránh double publish |
| T77 | Stream watermark chưa qua window cutoff | Window unassessed/open |
| T78 | Window finalized nhưng thiếu expected partition | Không full pass |
| T79 | Late correction sau report v1 | Versioned restatement + downstream notification |
| T80 | Validator backpressure khiến HARD rule chậm | Hold/defer có quyền, không force-pass |
| T81 | Source errors tập trung một tenant critical | Subgroup/amount risk gate cần bắt |
| T82 | Tỷ lệ lỗi giảm vì bỏ các records invalid trước metric | Benchmark/correctness fail |
| T83 | Gate báo 0 lỗi khi collector chết | `MONITOR_STALE` hoặc UNASSESSED |
| T84 | Incident alert repeated do same root cause | Dedup notifications, không tắt gate |
| T85 | False-positive HARD rule liên tục block dữ liệu sạch | Review rule/evidence, not silent bypass |
| T86 | Gate policy vừa đổi nhưng consumers còn artifact cũ | Versioned diff/canary/rebuild controls |
| T87 | User có quyền update gate recommendation trực tiếp | Separation of duties/auth audit |
| T88 | Raw payment account trong metric label | Privacy/security test FAIL |
| T89 | Tăng throughput nhờ bỏ một validation partition | Reject optimization, coverage unchanged required |
| T90 | Gate đúng nhưng downstream cache vẫn đọc version retracted | Incident chưa khép, consumer remediation required |

### 30.1. Bốn mutation tests bắt buộc khi code review

**Mutation A — mất bằng chứng chứ không thấy lỗi:** Xóa result `CLEAN_AMOUNT` của PAY-CLEAN. Trước đó REVIEW_REQUIRED, sau khi mất evidence phải thành **UNASSESSED_REQUIRED_RULE**, không giữ trạng thái cũ.

**Mutation B — vượt budget đúng điểm ranh giới:** Đổi `DASH_LABEL` 10→11 failed rows trên 1.000 rows. Đúng 10 (=1%) vẫn được tolerance theo điều kiện, 11 phải **BLOCK_CONFIRMED**. Kiểm code dùng **`>` chứ không dùng `>=`** nếu hợp đồng ghi “không quá 1%”.

**Mutation C — giả result từ source khác:** Giữ `PASS 1000/1000` cho `DASH_SCHEMA` nhưng sửa `source_snapshot_ref`. Gate phải **UNASSESSED_REQUIRED_RULE**; không được cộng một result “đẹp” của snapshot khác.

**Mutation D — nguồn thiếu nhưng mọi check trên phần còn lại PASS:** PAY-BLOCK giả sử sửa được 2 amount failures và duplicate, còn p03 thiếu 20 rows, PAY_ID/PAY_REFERENCE chưa đủ. Kết quả không còn BLOCK_CONFIRMED, nhưng phải **UNASSESSED_SOURCE_SCOPE**, không chuyển thẳng sang REVIEW.

### 30.2. Positive controls để tránh máy luôn BLOCK

Cần có **PAY-CLEAN** đủ nguồn/obligations/HARD PASS cho `REVIEW_REQUIRED`; **OPS-DASH** và **RECS-LOW** cho `REVIEW_REQUIRED_WITH_WARNINGS` khi BUDGET FAIL nhưng trong ngưỡng và MONITOR chưa kết luận. Nếu implementation luôn BLOCK, negative tests có thể đạt nhưng nó vẫn **sai về availability và nghiệp vụ**. Đừng chỉ test failures.

## 31. Bài tập thực hành

### 31.1. Phần A — phân loại rủi ro và thiết kế chính sách

1. Giải thích vì sao quality gate không thể chỉ dựa vào scheduler success hoặc error percentage.
2. Phân biệt risk tier của data product, severity của một rule, trạng thái thực thi rule và gate recommendation.
3. Nêu ít nhất năm yếu tố cần xét khi gán rủi ro cho một data product có consumer ra quyết định.
4. Vì sao cùng một tỷ lệ sai 0,05% có thể được xử lý khác nhau giữa dữ liệu thanh toán và nhãn sản phẩm?
5. Phân biệt `HARD`, `BUDGET` và `MONITOR`; đưa một ví dụ và điều kiện chặn cho mỗi loại.
6. Vì sao `MONITOR ERROR` không phải PASS? Trong điều kiện nào MONITOR có thể không cản bước review?
7. Một rule “mã sản phẩm” ở LOW-risk recommendation có bắt buộc là BUDGET không? Nêu điều kiện khiến nó phải HARD.
8. Vì sao một ngân sách sai lệch 5% vẫn cần owner, time window, denominator, subgroups và expiry?

### 31.2. Phần B — fixture và truy vấn PostgreSQL

9. Tính số expected/captured rows của bốn batches và xác định partition có vấn đề.
10. Viết SQL liệt kê expected partitions có captured thiếu hoặc không đúng số dòng.
11. Nếu tất cả bốn `PAY-BLOCK` partitions đều xuất hiện, vì sao source coverage vẫn chưa đủ?
12. Viết SQL tổng hợp source expected/captured/missing từ `dq_gate_expected_partitions` và `dq_gate_captured_partitions` theo batch.
13. Tại sao phải tạo bảng `dq_gate_rule_obligations` độc lập với `dq_gate_rule_evaluations`?
14. Viết SQL lấy latest attempt của từng `(batch_id,rule_id)` bằng `ROW_NUMBER`; nêu rủi ro nếu attempt thuộc snapshot khác.
15. Tính trạng thái của `PAY_ID, PAY_AMOUNT, PAY_REFERENCE` và `PAY_UNIQUE` trong `PAY-BLOCK`.
16. Viết SQL đếm `confirmed_blocker_n, required_unknown_n, tolerated_budget_n, monitor_warning_n` từ `dq_gate_rule_assessments`.

### 31.3. Phần C — budgets, uncertainty và gate priority

17. Tính budget basis points của 1% và 5%; nêu phép so integer tránh rounding.
18. Với 1.000 rows, ngưỡng 1%, 8,10,11 lỗi lần lượt tạo trạng thái nào nếu mọi evidence đã đầy đủ?
19. Với 3.000 rows, ngưỡng 5%, 120,150,151,180 lỗi lần lượt tạo trạng thái nào?
20. Vì sao một rule FAIL 2/3980 ở HIGH vẫn BLOCK, dù 2/3980 rất nhỏ?
21. Vì sao `PAY_ID` có raw `PASS` nhưng rule assessment là `REQUIRED_UNKNOWN`?
22. Nếu `PAY_AMOUNT` và `PAY_UNIQUE` được sửa đúng nhưng p03 vẫn thiếu 20 rows, gate chuyển thành gì?
23. Nếu `DASH_LINEAGE` MONITOR có ERROR, tại sao không được xóa rule khỏi dashboard? Gate có thể tiếp tục đến bước review không?
24. Trong trường hợp chỉ còn một HARD rule `PENDING`, không có known failures và nguồn đầy đủ, gate nên trả gì? Vì sao không phải BLOCK_CONFIRMED hay REVIEW_REQUIRED?

### 31.4. Phần D — Java, approval và vận hành

25. Giải thích tại sao Java demo dùng `BigInteger` khi so `failed×10000` với `expected×budget_bp`.
26. Viết một mutation cho `PAY-CLEAN`: xóa result CLEAN_AMOUNT; nêu khuyến nghị gate dự kiến.
27. Viết một mutation cho `RECS-LOW`: sửa category failure count thành 180; nêu lý do BLOCK.
28. Nếu `DASH_SCHEMA` PASS nhưng `source_snapshot_ref` không giống batch, tại sao không được chấp nhận?
29. Vì sao chỉ trả `REVIEW_REQUIRED` chưa cho phép publisher ghi vào `dq_gate_publications`?
30. Mô tả các thuộc tính bắt buộc của một approval cho batch có cảnh báo. Một waiver hết hạn cần xử lý thế nào?
31. Giải thích “hold-last-good” có điều kiện và tại sao freshness SLO vẫn quan trọng khi batch mới bị chặn.
32. Trong môi trường streaming, khi một cửa sổ chưa đóng hoặc watermark chưa đủ, có được công bố tính duy nhất toàn cửa sổ không?

### 31.5. Phần E — sự cố, cải tiến và báo cáo

33. Một source batch có 1000 expected IDs, 1000 captured rows nhưng thiếu một ID và lặp một ID khác. Cần phép kiểm nào ngoài row counts?
34. Một nhóm category lỗi 4% toàn batch nhưng 100% lỗi ở tenant nhỏ. Cửa nào cần bổ sung?
35. DQ evaluator PENDING do reference outage, pipeline sắp vượt deadline. Hãy nêu cách xử lý an toàn.
36. Vì sao tăng budget 5%→7% để bỏ cảnh báo không được coi là một bug fix thông thường?
37. Phân biệt false pass và false block; cách giảm cả hai mà không tắt cửa critical?
38. Viết ví dụ incident ticket cho `PAY-BLOCK`: nguồn, confirmed failures, unknown, owner, hành động và publish status.
39. Đề xuất ít nhất sáu metric/alert giúp vận hành gate, gồm một tín hiệu phát hiện **monitoring bị chết**.
40. Soạn **báo cáo kết quả cửa DQ theo rủi ro** cho cả bốn batches, gồm tier, source coverage, rule outcomes, gate, approval/publish status và việc cần làm.

## 32. Đáp án và giải thích

### 32.1. Phần A — câu 1–8

1. Scheduler success chỉ nói **engine đã hoàn tất công việc**, không chứng minh source đầy đủ, rule có evidence hay kết quả nghiệp vụ đúng. % lỗi trên phần đã nhận không bao phủ missing records và có thể che HARD violations. Gate phải kết hợp **risk impact, expected source/rule coverage, result states và approval**.
2. **Risk tier:** tính chất product/consumer impact (HIGH/MEDIUM/LOW). **Rule severity/class:** HARD/BUDGET/MONITOR cho từng điều kiện. **Execution result:** PASS/FAIL/PENDING/ERROR/NOT_RUN. **Gate recommendation:** BLOCK/UNASSESSED/REVIEW. Một dataset MEDIUM vẫn có HARD KPI/privacy; một rule raw FAIL có thể được xem là BUDGET_TOLERATED nếu policy cho phép.
3. Tác động tài chính/nhân sự/an toàn, quy mô phơi nhiễm, độ nhạy cảm dữ liệu, khó đảo ngược, lan truyền downstream, khả năng phát hiện trước khi ra quyết định, thời hạn/freshness, nguồn authority và expected consumer use. Không gán risk tier chỉ từ tỷ lệ invalid field.
4. 0,05% sai amount trên payments có thể gây chuyển tiền sai hoặc sai ledger nên **HARD chặn**. 0,05% nhãn giao diện không thiết yếu có thể được chấp nhận có cảnh báo nếu downstream chịu được và có owner approval. Mức rủi ro do **hậu quả** quyết định, không phải % đơn thuần.
5. **HARD:** PAY_AMOUNT; confirmed failure BLOCK, unknown không PASS. **BUDGET:** DASH_LABEL, tối đa 1% với full coverage, vượt ngưỡng BLOCK; trong ngưỡng vẫn raw FAIL + warning. **MONITOR:** DASH_LINEAGE, ERROR được ghi `MONITOR_UNKNOWN` và alert; theo policy demo không chặn review khi mọi required checks đạt.
6. Monitor ERROR nghĩa là **không có kết luận kiểm**, không được ghi 0 lỗi như một PASS. Nếu owner đã phê duyệt MONITOR không là bằng chứng duy nhất cho nghĩa vụ critical, HARD/BUDGET đầy đủ và warnings được disclose, gate có thể `REVIEW_REQUIRED_WITH_WARNINGS`. Nếu monitor đang bảo vệ privacy/critical obligation thì phân loại MONITOR là sai và cần nâng HARD.
7. **Không.** Mã sản phẩm có thể là HARD nếu quyết định đúng giá, quyền, nội dung bị hạn chế hoặc một identity join quan trọng. Risk tier LOW của consumer gợi ý không tự biến mọi rule thành soft; phân loại theo **rule impact và source contract**.
8. Nếu không có denominator/scope thì 5% không có nghĩa; không có owner thì thiếu người chịu residual risk; không có time window/expiry thì lỗi có thể kéo dài vĩnh viễn; không có subgroup checks thì nhóm critical bị che. Budget phải đi cùng **phiên bản, phê duyệt, monitoring và remediation**.

### 32.2. Phần B — câu 9–16

9. `PAY-BLOCK` expected4.000/captured3.980 (p03 thiếu20); `PAY-CLEAN` 100/100; `OPS-DASH` 1.000/1.000; `RECS-LOW` 3.000/3.000. Tổng **8.100 expected, 8.080 captured**, 9 expected partitions, trong đó 8 matched và 1 mismatch.
10. Query:

```sql
SELECT
    e.batch_id,e.partition_id,
    e.expected_rows,c.captured_rows
FROM dq_gate_expected_partitions AS e
LEFT JOIN dq_gate_captured_partitions AS c
  ON c.batch_id=e.batch_id
 AND c.partition_id=e.partition_id
WHERE c.partition_id IS NULL
   OR c.captured_rows<>e.expected_rows
ORDER BY e.batch_id,e.partition_id;
```

**Kỳ vọng:** một row `PAY-BLOCK/p03 (1000 vs980)`. Trong production cần xét captured cutoff và unexpected partitions ở capture ledger ngoài FK như mô tả mục 8/14.
11. **4/4 tên partitions không đồng nghĩa 4/4 đúng nội dung**; `p03` chỉ có 980 thay vì 1000. Source row coverage 3980/4000=99,5%; full-scope uniqueness/amount accuracy chưa được chứng minh cho 20 rows thiếu. Nếu còn wrong event IDs bù counts, phải kiểm manifest identities.
12. SQL:

```sql
SELECT
    e.batch_id,
    COUNT(*) AS expected_parts,
    COUNT(c.partition_id) AS captured_parts,
    SUM(e.expected_rows) AS expected_rows,
    COALESCE(SUM(c.captured_rows),0) AS captured_rows,
    COUNT(*) FILTER (
        WHERE c.partition_id IS NULL
    ) AS missing_parts,
    COUNT(*) FILTER (
        WHERE c.partition_id IS NOT NULL
          AND c.captured_rows<>e.expected_rows
    ) AS mismatched_parts
FROM dq_gate_expected_partitions AS e
LEFT JOIN dq_gate_captured_partitions AS c
  ON c.batch_id=e.batch_id
 AND c.partition_id=e.partition_id
GROUP BY e.batch_id
ORDER BY e.batch_id;
```

Kết quả cho bốn batch có manifest. **Để bắt cả batch không có manifest**, bắt đầu từ `dq_gate_batches` như `dq_gate_source_assessments`, không chỉ expected table.
13. Nếu chỉ lưu evaluations, **rule chưa chạy sẽ không có row**, khiến gate tưởng không có nghĩa vụ. Obligations là **manifest được phê duyệt** theo batch/product/policy; `LEFT JOIN` từ obligations sang latest results giúp tạo `REQUIRED_UNKNOWN` cho missing evaluation và giữ mẫu số.
14. SQL:

```sql
WITH ranked AS (
    SELECT
        r.*,
        ROW_NUMBER() OVER (
            PARTITION BY batch_id,rule_id
            ORDER BY attempt_no DESC
        ) AS rn
    FROM dq_gate_rule_evaluations AS r
)
SELECT *
FROM ranked
WHERE rn=1;
```

Đây mới là lựa chọn attempt kỹ thuật. Production phải kiểm **result provenance, snapshot/policy/rule version, as-of và supersession authority**; nếu attempt mới thuộc snapshot khác, nó không được chứng minh kết quả của manifest cũ.
15. `PAY_ID` raw PASS3980/4000 ⇒ **REQUIRED_UNKNOWN**; `PAY_AMOUNT` FAIL2 ⇒ **HARD_FAIL_CONFIRMED**; `PAY_REFERENCE` PENDING3970/4000 ⇒ **REQUIRED_UNKNOWN**; `PAY_UNIQUE` FAIL1 ⇒ **HARD_FAIL_CONFIRMED**. Batch có **2 blockers và 2 unknown**, source gap20, recommendation **BLOCK_CONFIRMED**.
16. SQL:

```sql
SELECT
    batch_id,
    COUNT(*) FILTER (
        WHERE assessed_state IN (
            'HARD_FAIL_CONFIRMED','BUDGET_EXCEEDED'
        )
    ) AS confirmed_blocker_n,
    COUNT(*) FILTER (
        WHERE assessed_state='REQUIRED_UNKNOWN'
    ) AS required_unknown_n,
    COUNT(*) FILTER (
        WHERE assessed_state='BUDGET_TOLERATED'
    ) AS tolerated_budget_n,
    COUNT(*) FILTER (
        WHERE assessed_state IN (
            'MONITOR_UNKNOWN','MONITOR_FINDING'
        )
    ) AS monitor_warning_n
FROM dq_gate_rule_assessments
GROUP BY batch_id
ORDER BY batch_id;
```

Kỳ vọng: PAY-BLOCK (2,2,0,0), PAY-CLEAN (0,0,0,0), OPS-DASH (0,0,1,1), RECS-LOW (0,0,1,1).

### 32.3. Phần C — câu 17–24

17. Một phần trăm là **100 basis points**, năm phần trăm là **500 bp** (10.000 bp = 100%). So sánh bằng `failed_rows::numeric * 10000 <= expected_rows::numeric * max_failure_bp` trong PostgreSQL, hoặc `BigInteger` ở Java, tránh rounding và overflow. **Chỉ so khi result/coverage đủ**; không dùng công thức này để hợp thức hóa PENDING.
18. Với 1.000 rows, 1% budget cho phép tối đa **10 lỗi**. `8/1000=0,8%` ⇒ `BUDGET_TOLERATED`; `10/1000=1,0%` ⇒ vẫn tolerated nếu điều kiện “không quá 1%”; `11/1000=1,1%` ⇒ `BUDGET_EXCEEDED`. Rule raw result **FAIL trong cả ba trường hợp**, nếu có lỗi.
19. Với 3.000 rows, 5% cho phép tối đa **150 lỗi**. `120/3000=4%` ⇒ tolerated; `150/3000=5%` ⇒ tolerated; `151/3000≈5,0333%` ⇒ exceeded; `180/3000=6%` ⇒ exceeded và gate BLOCK. Một số lớn các lỗi ở subgroup critical có thể buộc gate nghiêm hơn dù tổng vẫn dưới 5%.
20. `PAY_AMOUNT` là quy tắc **HARD** trên sản phẩm HIGH có tác động tài chính; **hai violations đã biết đủ chặn**, không phụ thuộc tỷ lệ 2/3980. Ngoài ra source còn thiếu 20 rows nên không được tuyên source/full-rule PASS.
21. Raw `PASS` chỉ xác nhận 3.980 rows đã kiểm không có ID failure; obligation yêu cầu 4.000 source rows. Thiếu coverage20 ⇒ **REQUIRED_UNKNOWN**. Nếu chỉ nhìn `result_state='PASS'` rồi chọn release, đó là **fail-open do thiếu bằng chứng**.
22. Khi hai HARD failures đã được **sửa có chứng cứ và re-evaluate**, nếu p03 vẫn thiếu20 và reference/ID cũng chưa kết luận, gate chuyển thành **UNASSESSED_SOURCE_SCOPE** (nếu không có blocker mới), vì source completeness được xét trước required unknown. Hai cờ unknown vẫn phải hiển thị.
23. `DASH_LINEAGE ERROR` là mất khả năng kiểm monitor; xóa rule sẽ che lỗi hệ thống và làm giả tỷ lệ pass. Theo policy demo, vì tất cả HARD và BUDGET đã có kết luận, gate có thể cho **REVIEW_REQUIRED_WITH_WARNINGS**, nhưng cảnh báo phải được owner nhìn thấy và có remediation.
24. **UNASSESSED_REQUIRED_RULE**: thiếu bằng chứng để biết rule bắt buộc PASS hay FAIL, nhưng chưa có confirmed violation nên không gọi `BLOCK_CONFIRMED`. Cũng không thể gọi `REVIEW_REQUIRED` vì policy chưa đủ điều kiện. Hành động là HOLD, retry/escalate có giới hạn theo rủi ro.

### 32.4. Phần D — câu 25–32

25. Phép `failed*10000` và `expected*budgetBp` có thể vượt `long` trong dữ liệu cực lớn, khiến comparison sai âm/dương. `BigInteger` đảm bảo số nguyên đủ lớn khi so ở Java; SQL có thể cast `numeric`. Ngoài số học, vẫn phải kiểm population/denominator authority và rule coverage.
26. Tạo một `List<Evaluation>` mới, loại row có `batchId='PAY-CLEAN'` và `ruleId='CLEAN_AMOUNT'` rồi đánh giá lại. `CLEAN_AMOUNT` có obligation nhưng không result ⇒ `REQUIRED_UNKNOWN`; nguồn sạch nên gate **UNASSESSED_REQUIRED_RULE**, không giữ REVIEW_REQUIRED cũ.
27. Sửa `REC_CATEGORY` thành `State.FAIL, evaluated=3000, failed=180`; budget 5% của 3.000 cho phép150, nên **180>150** ⇒ `BUDGET_EXCEEDED`; gate **BLOCK_CONFIRMED** dù các HARD rules khác PASS.
28. Kết quả PASS thuộc snapshot khác **không chứng minh** dữ liệu trong batch hiện tại đạt rule. Nếu cho dùng kết quả đó, một run cũ có thể che nguồn mới sai. Policy phải kiểm source snapshot, policy/rule versions, cutoff, evaluator identity và supersession; trong demo kết quả mismatch ⇒ **REQUIRED_UNKNOWN**.
29. `REVIEW_REQUIRED` chỉ là **khuyến nghị đủ điều kiện được xem xét**. Publisher còn cần principal authorization, approval đúng scope, trạng thái APPROVED còn hạn, decision evidence/hash khớp source snapshot và policy, transaction/idempotency, không có gate chuyển sang BLOCK. DDL approval/publication không tự enforce các business rules này.
30. Approval cần: `batch_id, source_snapshot, policy/rule versions, gate recommendation, risk owner, approver role, approved_scope_ref, residual_risk_ref, approved_at, expires_at, conditions, decision_evidence_ref`. Waiver hết hạn phải **ngừng được áp**, review/renew bằng bằng chứng mới hoặc HOLD; không tự gia hạn.
31. `Hold-last-good` giữ **previous approved version** khi phiên mới bị BLOCK/UNASSESSED, chỉ nếu consumer contract cho phép. Nó có thể đã **stale** quá độ mới cần thiết; cần nhãn `last_approved_version, staleness, batch_blocked` và SLO/alert. Với dữ liệu tài chính hoặc compliance, bản cũ có thể không còn được phép dùng.
32. **Không**. Một window chưa đóng hoặc chưa đủ upstream partitions không chứng minh full-scope uniqueness/reconciliation. Cần watermark/lateness policy, source manifest/expected IDs, state đầy đủ và finalization. Nếu cung cấp preview, phải cô lập, label `NOT_VERIFIED/PARTIAL` và không dùng cho quyết định critical.

### 32.5. Phần E — câu 33–40

33. Cần **expected→actual và actual→expected source identity anti-joins**, count/multiplicity theo event ID, source version/content integrity và partition manifests. Một missing ID có thể được bù bởi duplicate ID khiến count vẫn 1.000, nhưng completeness/uniqueness đã vi phạm.
34. Thêm **subgroup/tenant-specific HARD gate hoặc ngân sách riêng** với expected denominator, severity và consumer impact. Một global 4% không bảo đảm mọi tenant đều an toàn; nếu toàn bộ lỗi ở một tenant nhỏ, tỷ lệ sai của tenant đó là 100%. Mọi subgroup policy phải được owner phê duyệt.
35. Giữ `UNASSESSED_REQUIRED_RULE` nếu không có known blocker; retry có backoff/jitter, bounded concurrency và circuit breaker; dùng approved reference snapshot nếu policy cho phép; thông báo owner/consumer về deadline/freshness, giữ previous approved version có điều kiện; không `failed=0⇒PASS` hoặc tắt HARD để kịp hạn.
36. Tăng budget là **thay đổi phạm vi rủi ro được phép**, không chỉ sửa logic chương trình. Cần business impact assessment, owner approval, policy version mới, source snapshot replay/dual-run, affected consumers, expiry/rollback. Nếu nguyên nhân là source dữ liệu sai, ưu tiên sửa producer thay vì nới ngưỡng.
37. **False pass:** publish dữ liệu sai/chưa đủ bằng chứng. **False block:** chặn nhầm dữ liệu sạch do bug rule/evidence. Cải thiện bằng independent source oracle, positive/negative control fixtures, incident feedback, versioned rules, shadow/canary, exact coverage comparison và điều tra root cause; không tắt HARD hay nâng budget âm thầm.
38. Mẫu ticket:

```text
INCIDENT: DQ-PAY-BLOCK-SYNTHETIC
Product/tier: PAYMENTS / HIGH
Batch/snapshot: PAY-BLOCK / synthetic:pay-block-snapshot
Policy: risk-demo-v1
Expected/captured: 4000/3980
Source gap: p03 = 980/1000, missing 20
Confirmed HARD FAIL: PAY_AMOUNT (2), PAY_UNIQUE (1)
Required unknown: PAY_ID (3980/4000)
                  PAY_REFERENCE (PENDING,3970/4000)
Gate: BLOCK_CONFIRMED
New publication: NOT AUTHORIZED / NOT PUBLISHED
Owner: PAYMENTS_STEWARD + on-call/platform
Next: preserve error evidence; inspect source and
      ledger; correct/replay; rerun required checks;
      request fresh approval; rebuild downstream if needed
```

**Không đính kèm raw account IDs trong ticket công khai.**
39. Ít nhất sáu: `confirmed_blockers_n`, `required_unknown_n`, `source_missing_rows_n`, `missing_partitions_n`, `budget_used_bp`, `waiver_expired_n`, `approval_pending_seconds`, `publication_staleness_seconds`, `decision_latency_p95` và **`collector_heartbeat_age`**. Một dashboard có 0 blockers nhưng `collector_heartbeat_age` vượt ngưỡng là **MONITOR_STALE**, không green.
40. Báo cáo tham khảo:

```text
DATA_QUALITY / risk-based DQ gates
Fixture date/as-of: 2026-12-10 09:00 UTC
Policy: risk-demo-v1
Scope: 4 synthetic batches, 9 expected partitions
Input expected: 8100 rows; captured: 8080 rows
Rule obligations: 13; evidence results: 13
Independent production source authority: NOT VERIFIED

PAY-BLOCK — PAYMENTS / HIGH
  expected/captured: 4000/3980
  source: p03 short 20 rows
  HARD FAIL: PAY_AMOUNT=2; PAY_UNIQUE=1
  required unknown: PAY_ID, PAY_REFERENCE
  gate: BLOCK_CONFIRMED
  next: quarantine, fix, replay, rerun, approve new version

PAY-CLEAN — PAYMENTS / HIGH
  expected/captured: 100/100
  HARD: CLEAN_ID PASS, CLEAN_AMOUNT PASS
  gate: REVIEW_REQUIRED
  approval: NOT RECORDED; publication: NOT PUBLISHED

OPS-DASH — OPERATIONS_DASHBOARD / MEDIUM
  expected/captured: 1000/1000
  HARD: DASH_SCHEMA PASS; DASH_KPI PASS
  BUDGET: DASH_LABEL FAIL 8/1000 = 0.8% <= 1%
  MONITOR: DASH_LINEAGE ERROR
  gate: REVIEW_REQUIRED_WITH_WARNINGS
  next: owner review; fix labels and monitor; restrict use

RECS-LOW — RECOMMENDATIONS / LOW
  expected/captured: 3000/3000
  HARD: REC_ID PASS
  BUDGET: REC_CATEGORY FAIL 120/3000 = 4% <= 5%
  MONITOR: REC_DRIFT PENDING
  gate: REVIEW_REQUIRED_WITH_WARNINGS
  next: review residual risk and category remediation

Published new version in this fixture: NONE
Actual gate P95/CPU/memory/SLA: NOT MEASURED
Required before production:
  authoritative manifests + identity anti-joins
  signed/approved rule policy and source snapshot
  exact evaluation/producer evidence and owners
  authorization/expiry/transactional publisher
  shadow+canary, independent regression corpus,
  observability, rollback and consumer verification
```

Đây là **báo cáo học liệu tổng hợp**; không được thay `NOT MEASURED/NOT VERIFIED` bằng con số tùy đoán, cũng không gọi `REVIEW_REQUIRED` là `PUBLISHED`.

## 33. Checklist đưa cửa kiểm soát theo mức rủi ro vào production

### 33.1. Mục đích, phạm vi và chủ sở hữu

- [ ] Data product, downstream consumers và business decisions cần bảo vệ được khai báo.
- [ ] Mỗi product có **risk tier và lý do dựa trên impact**, không chỉ tỷ lệ lỗi.
- [ ] Các bên chịu rủi ro, DQ rule owner, source owner và publisher owner được chỉ định cụ thể.
- [ ] Critical financial/privacy/security/compliance requirements được phân loại **HARD** đúng nơi.
- [ ] Các rule BUDGET có scope, denominator, subgroup thresholds, max bp và owner approval.
- [ ] Rule MONITOR có rationale, expiry/review date và không thay thế critical obligations.
- [ ] Data contract định nghĩa source identity, logical grain, valid versions và cutoff.
- [ ] Consumer có hợp đồng khi BLOCK/UNASSESSED/PARTIAL/stale.
- [ ] Risk acceptance không chỉ nằm trong ý kiến một developer hoặc một file config vô danh.

### 33.2. Nguồn, completeness và evidence

- [ ] Source manifest/expected IDs/files/partitions có **authority độc lập** với observed input.
- [ ] Source capture nhận diện **missing, unexpected, duplicated và conflicting identities**.
- [ ] Count-matched không được dùng thay exact expected/actual key reconciliation.
- [ ] `source_finalized/manifest_verified` có bằng chứng thật, không do consumer tự đặt TRUE.
- [ ] Batch/window/as-of/source snapshot/rule versions được pin và tái lập.
- [ ] Late data, CDC replay, tombstones và out-of-order events được xét theo source semantics.
- [ ] Required evaluated population/grain được khai báo **riêng cho mỗi rule**.
- [ ] Rule results có `evaluated_n/failed_n/unknown_n` và execution state, không chỉ fail count.
- [ ] Rules chưa chạy vẫn được nhận diện nhờ **expected obligations**.
- [ ] Không có obligations hoặc source manifest không được coi là PASS rỗng.
- [ ] Empty batch hợp lệ cần independent declared zero-count và empty-scope policy.
- [ ] Evidence refs có nguồn, timestamp, authorization và retention, có thể đọc lại để điều tra.
- [ ] Raw source không bị sửa/xóa vì một lỗi ở curated layer; corrections có version.
- [ ] Cross-snapshot, stale rule version và policy mismatches không được nhận làm evidence.

### 33.3. Logic gate và tính đúng của decision engine

- [ ] Confirmed HARD failure luôn **BLOCK**, dù tỷ lệ lỗi rất nhỏ và rule khác còn pending.
- [ ] BUDGET vượt ngưỡng đã được chứng minh **BLOCK** theo approved policy.
- [ ] `PASS` trên subset nhỏ hơn required population tạo **REQUIRED_UNKNOWN**.
- [ ] `PENDING/ERROR/NOT_RUN` không chuyển thành PASS dù failed count bằng 0.
- [ ] Source incomplete khi chưa có confirmed blocker tạo **UNASSESSED_SOURCE_SCOPE**.
- [ ] Required rule unknown khi source đủ tạo **UNASSESSED_REQUIRED_RULE**.
- [ ] BUDGET tolerated được giữ nguyên raw `FAIL` và báo warning.
- [ ] MONITOR errors/findings được alert; không âm thầm xóa khỏi report.
- [ ] Ngưỡng so bằng integer basis points/numeric, có tests tại điểm `=budget` và `>budget`.
- [ ] Budget tính theo authoritative expected units, có coverage và subgroup checks.
- [ ] Thứ tự ưu tiên của gate không xóa cờ source gap/required unknown đi kèm BLOCK.
- [ ] Tổng số source rows/partitions được đối soát cả theo count và theo identity khi có yêu cầu.
- [ ] Java và SQL có conformance tests trên **cùng snapshot/policy**; không so riêng pass rate.
- [ ] Retry/rule attempt ordering có fencing, append-only audit, không dùng stale result làm oracle.

### 33.4. Authorization, phê duyệt và công bố

- [ ] `REVIEW_REQUIRED` và `REVIEW_REQUIRED_WITH_WARNINGS` không tự tạo `PUBLISHED`.
- [ ] Approval đúng risk owner/role, scope, source snapshot, rule/policy version và consumer restrictions.
- [ ] Approval có `approved_at, expires_at, revoke`; không dùng waiver vô hạn.
- [ ] Policy-as-code thay đổi có code review/authorized approval, version và impact diff.
- [ ] HARD→BUDGET/MONITOR và threshold increase cần governance chứ không tự hotpatch.
- [ ] Publisher kiểm lại gate/evidence và approval **ngay tại transaction boundary**, tránh TOCTOU.
- [ ] Publication ID/version là unique và có immutable/reproducible lineage.
- [ ] Old approved version/hold-last-good có staleness limit, consumer labels và rollback policy.
- [ ] Partial preview nếu có được cô lập và đánh dấu **NOT_VERIFIED/PARTIAL_SCOPE**, hạn chế cách sử dụng.
- [ ] Quarantine/incident không đưa raw PII/ledger vào hệ log/metric công khai.
- [ ] Có quyền tách biệt giữa tác giả rule, evaluator operator, risk approver và publisher.
- [ ] Khi retraction/rollback xảy ra, affected consumers/caches/reports được xác minh.

### 33.5. Quan trắc, khôi phục và cải tiến

- [ ] Dashboard hiển thị BLOCK, UNASSESSED, WARNINGS và REVIEW thành các trạng thái riêng.
- [ ] Metrics theo product/tier có source expected/observed và rule coverage được hiển thị.
- [ ] Có collector heartbeat và alert cho **data-monitoring stale**, không báo zero violations giả.
- [ ] Có alert routing theo impact, owner/backup và thời hạn escalation.
- [ ] Retry/backpressure bounded, checkpoint và idempotency được kiểm crash/replay.
- [ ] Chạy shadow/canary với **independent expected business cases** trước khi enforce.
- [ ] Positive tests bảo đảm dữ liệu sạch được REVIEW, không bị BLOCK vô cớ.
- [ ] Negative tests có HARD fail, missing source, pending rule, wrong snapshot, exceed budget.
- [ ] Mutation tests có missing required result, changed threshold, stale approval và unexpected partition.
- [ ] Benchmark gắn với input frame/risk policy, giữ correctness coverage khi tối ưu throughput.
- [ ] SLO/SLA cho time-to-detect, time-to-restore, staleness và consumer notification được đo.
- [ ] Có quy trình root-cause analysis phân biệt producer, rule, policy và manifest bugs.
- [ ] Theo dõi false-pass, false-block, repeat incidents, exception debt và residual risk theo thời gian.
- [ ] Không tuyên throughput/latency/cost improvement khi chưa benchmark thực.
- [ ] Bất kỳ incident critical nào đều có owner, evidence, correction/replay, fresh decision và downstream verification.

## 34. Ghi nhớ

Đưa cửa kiểm soát chất lượng dữ liệu vào vận hành **không phải chỉ gắn một điều kiện `error_rate <= threshold` vào cuối pipeline**. Cửa kiểm soát là một hợp đồng về **data product, mức rủi ro, nguồn thẩm quyền, tập quy tắc phải chạy, phạm vi bằng chứng, hậu quả của sai lệch và quyền phê duyệt**. Quy tắc HARD xác nhận lỗi phải chặn; quy tắc BUDGET có ngân sách sai lệch được phê duyệt và phải lưu trạng thái FAIL kèm tolerance; quy tắc MONITOR quan sát nhưng không được biến lỗi/timeout thành PASS.

Trong fixture **DATA_QUALITY**, bốn batches có **8.100 rows kỳ vọng và 8.080 rows được ghi nhận**, với **9 expected partitions**. `PAY-BLOCK` thiếu 20 rows, có **2 confirmed HARD failures và 2 required rules chưa đủ bằng chứng**, nên `BLOCK_CONFIRMED`. `PAY-CLEAN` có đủ source và HARD PASS nên `REVIEW_REQUIRED`. `OPS-DASH` có 8/1.000 lỗi nhãn dưới ngưỡng 1%, còn `RECS-LOW` có 120/3.000 lỗi category dưới ngưỡng 5%; cả hai đều `REVIEW_REQUIRED_WITH_WARNINGS` do BUDGET raw FAIL và MONITOR chưa kết luận. **Không batch nào được tuyên đã APPROVED hoặc PUBLISHED trong bài**.

Một cửa vận hành đáng tin thực hiện chuỗi **định nghĩa risk/consumer → xác nhận expected source manifest → khai báo expected rule obligations → thu nhận immutable evaluations → tính HARD/BUDGET/MONITOR và coverage → gate recommendation → authorized approval → versioned publication → downstream monitoring/correction/rollback**. Cần thấy được cả **lỗi đã chắc chắn, phần chưa biết và rủi ro còn được chấp nhận**; đừng dùng thành công kỹ thuật hoặc một tỷ lệ lỗi đẹp để che đi những gì hệ thống vẫn chưa chứng minh.














