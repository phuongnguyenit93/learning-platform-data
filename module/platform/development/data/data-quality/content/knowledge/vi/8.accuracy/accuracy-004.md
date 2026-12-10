# Đối soát tổng tiền, số lượng và chỉ tiêu nghiệp vụ

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **đối soát (reconciliation)** là kỹ thuật quan trọng để đánh giá **tính chính xác (accuracy)**, nhưng phép so sánh hai hệ thống chưa tự chứng minh cả hai đều đúng thực tế.
2. Định nghĩa rõ **nguồn chuẩn, phạm vi, grain, khóa nghiệp vụ, kỳ và phiên bản dữ liệu**, cùng quy ước số tiền, đơn vị tiền, trạng thái giao dịch và làm tròn.
3. Thực hiện đối soát **ba tầng**: từng khóa giao dịch, tổng tiền/số lượng theo nhóm, và **chỉ tiêu nghiệp vụ (business KPI)**.
4. Phân loại chênh lệch: **thiếu, thừa, trùng khóa, lệch giá trị, lệch đơn vị tiền, lệch trạng thái, sai công thức, lệch thời điểm**.
5. Viết truy vấn **PostgreSQL** dùng `FULL OUTER JOIN`, `COUNT`, `SUM`, `GROUP BY` để đo đúng số lượng và chênh lệch tiền, tránh bẫy `NULL`, join nhân bản ghi và giá trị số thực dấu phẩy động.
6. Sử dụng **Java 17** để so sánh bản ghi theo khóa và tính chênh lệch tiền chính xác bằng số nguyên đơn vị nhỏ nhất.
7. Thiết kế ngưỡng kiểm soát, quy trình điều tra/cách ly/nạp lại và bài toán giám sát chất lượng trong pipeline.

## 1. Đối soát là gì và liên quan thế nào đến accuracy?

Trong module **DATA_QUALITY**, dữ liệu cần được đánh giá theo **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**. Một trường `amount_vnd = 200000` có thể đúng kiểu `BIGINT`, không âm và hợp lệ về định dạng, nhưng **vẫn sai** nếu giao dịch thực tế được ghi nhận là 220.000 VND.

**Đối soát** là quá trình đối chiếu cùng đối tượng hoặc cùng chỉ tiêu giữa hai hay nhiều tập dữ liệu theo một **hợp đồng so sánh rõ ràng**, nhằm phát hiện và định lượng những điểm không khớp.

Ví dụ:

- Nguồn: sổ cái/nhật ký thanh toán có thẩm quyền của hệ thống nghiệp vụ.
- Đích: bảng phục vụ báo cáo quyết toán sau một chuỗi bước ingest, làm sạch, deduplicate và tổng hợp.
- Câu hỏi: **Tại kỳ quyết toán D, mọi settlement ID phải có đúng một lần ở đích và số tiền phải bằng chứng từ nguồn.**

Đối soát giúp tìm thấy **bất nhất với nguồn chuẩn**. Tuy nhiên, chỉ gọi đó là bằng chứng về **accuracy** khi nguồn tham chiếu thực sự có thẩm quyền, có thể kiểm chứng độc lập và phù hợp ngữ nghĩa. Hai hệ thống cùng nhận một số tiền sai từ một upstream chung có thể **khớp hoàn toàn** nhưng vẫn không chính xác so với thực tế.

### 1.1. Phân biệt các chiều chất lượng khi đối soát

| Chiều | Câu hỏi | Kiểm tra điển hình |
|---|---|---|
| **Đầy đủ (completeness)** | Có đủ các ID và thuộc tính kỳ vọng không? | Anti-join danh sách ID nguồn sang đích |
| **Hợp lệ (validity)** | Giá trị có thuộc miền và đúng quy tắc không? | `amount_minor >= 0` nếu nghiệp vụ yêu cầu; `currency` thuộc mã được phép |
| **Chính xác (accuracy)** | Giá trị có đúng theo bằng chứng nguồn chuẩn không? | So sánh số tiền, số lượng, thuế, phí, trạng thái đã ghi nhận |
| **Nhất quán (consistency)** | Các biểu diễn có tuân cùng ràng buộc không? | Tình trạng `SETTLED` đi kèm settlement reference hợp lệ |
| **Duy nhất (uniqueness)** | Một khóa logic có xuất hiện ngoài số lần cho phép không? | Kiểm tra khóa `settlement_id` theo grain |
| **Kịp thời (timeliness)** | Dữ liệu đúng có tới và được công bố đúng hạn không? | So event time, ingest time, publication cutoff |

Đối soát tổng tiền liên quan trực tiếp đến accuracy, nhưng để kết luận tin cậy cần thực hiện **cả kiểm tra completeness, uniqueness và timeliness**. Tổng tiền bằng nhau không đảm bảo từng giao dịch đúng.

## 2. Ba tầng đối soát: khóa, tổng hợp và chỉ tiêu

### 2.1. Tầng 1 — Đối soát từng khóa (*record/key-level*)

Ghép **từng đơn vị nghiệp vụ logic** từ nguồn và đích theo khóa được phê duyệt:

- Có ID ở nguồn nhưng không có ở đích → `MISSING_IN_TARGET`.
- Có ID ở đích nhưng không có trong danh sách nguồn hợp lệ → `UNEXPECTED_IN_TARGET`.
- Có cả hai bên nhưng tiền khác → `AMOUNT_MISMATCH`.
- Có cả hai bên nhưng đơn vị tiền khác → `CURRENCY_MISMATCH`.
- Có cả hai bên, các thuộc tính bắt buộc đều khớp → `MATCH`.

Đây là tầng cho biết **giao dịch nào bị ảnh hưởng** và hỗ trợ sửa/nạp lại có định danh. Nếu xuất hiện bản ghi trùng ở một bên, phải kiểm tra **uniqueness trước khi join**, nếu không phép ghép 1–n hoặc n–m có thể nhân số hàng và làm chênh lệch giả.

### 2.2. Tầng 2 — Đối soát tổng hợp (*aggregate-level*)

Tính cùng một loại tổng ở cả hai bên, trên **cùng tập và cùng quy ước**, ví dụ:

- `COUNT(*)` bản ghi sau khi đã xác nhận một hàng/ID.
- `COUNT(DISTINCT settlement_id)` số settlement ID phân biệt nếu cần theo dõi grain.
- `SUM(amount_minor)` tổng tiền theo **currency, source, kỳ, trạng thái**.
- `SUM(quantity)` tổng đơn vị hàng hóa; không thay bằng `COUNT(*)` nếu một hàng đại diện nhiều đơn vị.

Tầng này phát hiện chênh lệch nhanh với ít dữ liệu hơn. Tuy nhiên, các sai lệch dương và âm có thể **bù trừ**; do đó aggregate-level **không thể thay thế** key-level.

### 2.3. Tầng 3 — Đối soát chỉ tiêu nghiệp vụ (*semantic/KPI-level*)

Cùng dữ liệu đầu vào nhưng công thức KPI có thể khác nhau:

- Doanh thu gộp có tính giao dịch hủy không?
- Hoàn tiền được trừ ở ngày phát sinh hoàn hay ngày thanh toán gốc?
- Phí được khấu trừ trước hay sau VAT?
- Tỷ lệ chuyển đổi đếm đơn hàng, giao dịch thanh toán, hay khách hàng phân biệt?
- Giá trị báo cáo theo **gross**, **net**, tiền thu hộ hay tiền đã quyết toán?

Đối soát KPI phải có **hợp đồng định nghĩa chỉ tiêu** (*metric contract*) và các thành phần cấu thành. Việc một KPI đạt tổng có thể che dấu **sai sót trong từng cấu phần**.

### 2.4. Khi nào sử dụng tầng nào?

| Tình huống | Tầng ưu tiên | Bằng chứng bổ sung |
|---|---|---|
| Ghi sổ tiền hoặc quyết toán | **Key-level + aggregate + KPI** | Nguồn chuẩn độc lập, khóa và dấu vết chứng từ |
| Dashboard giao dịch gần thời gian thực | Aggregate theo cửa sổ, điều tra key-level khi bất thường | Watermark, timestamp, độ trễ nguồn–đích |
| Báo cáo đơn hàng bán lẻ | Số đơn/đơn vị theo nguồn và trạng thái, KPI doanh thu | Định nghĩa đơn hủy, hoàn, phí và currency |
| Tìm lỗi do job vừa deploy | Aggregate trước, drill-down theo khóa sau | Baseline trước/sau deploy và snapshot cố định |

## 3. Xác định đúng điều kiện đo trước khi chạy SQL

Một con số chênh lệch sẽ khó giải thích nếu không có **hợp đồng đối soát**.

### 3.1. Nguồn chuẩn (*source of truth*)

Nguồn chuẩn có thể là:

- Sổ cái thanh toán đã đối chiếu với ngân hàng.
- Manifest hoặc nhật ký bất biến của hệ thống phát sự kiện.
- Danh mục sản phẩm được quản lý và phê duyệt.
- Bảng nghiệp vụ đã được kiểm toán, có thời gian hiệu lực rõ.

Không phải bảng có tên `raw` luôn là nguồn chuẩn; raw có thể đã mất sự kiện **trước thời điểm ingest**. Nguồn được chọn cần có **quyền sở hữu, cơ chế kiểm chứng và phạm vi trách nhiệm**.

Nếu nguồn đang sai hoặc chưa final, kết quả có thể là **UNKNOWN / SOURCE_NOT_READY**, không tự đánh dấu đích sai hoặc đúng.

### 3.2. Grain và khóa

Giả sử một đơn hàng có thể có **nhiều giao dịch thanh toán** và một giao dịch có thể có **nhiều lần settlement**.

- `order_id` không đủ để đối soát từng lần thanh toán.
- `payment_id` có thể không đủ để đối soát các lần settlement một phần.
- `settlement_id` hoặc `(source_system, settlement_id)` phù hợp hơn nếu **hợp đồng nguồn quy định mỗi settlement là một đơn vị duy nhất**.

Trong bài, khóa logic minh họa là **`(source_system, settlement_date, settlement_id)`** với giả định một settlement ID chỉ có một bản ghi `POSTED` trên mỗi nguồn và ngày quyết toán. Nếu hệ thống thực dùng khóa ổn định xuyên ngày, hãy điều chỉnh hợp đồng; **không thêm ngày vào khóa chỉ để che lỗi sự kiện bị ghi sai kỳ**.

### 3.3. Phạm vi và thời điểm

Cần ghi rõ:

- **Kỳ nghiệp vụ:** ví dụ `settlement_date = 2026-12-09`, theo múi giờ `Asia/Ho_Chi_Minh`.
- **Trạng thái:** chỉ settlement `POSTED` đã chốt, không tính `PENDING` hoặc `CANCELLED`.
- **Snapshot:** nguồn và đích ở **phiên bản tương ứng** hoặc cutoff đã đủ thời gian đồng bộ.
- **Sự kiện đến muộn:** kỳ được phép nạp bù tới khi nào, sau đó cập nhật thế nào?
- **Trường bị thay đổi:** sửa/hủy/reversal có lịch sử riêng hay cập nhật trực tiếp?
- **Quy tắc liên bảng:** cả hai có cùng định nghĩa tiền và trạng thái `POSTED` không?

**So sánh snapshot A lúc 00:30 với snapshot B lúc 01:45** có thể tạo thiếu giả chỉ vì hai hệ thống chưa đồng bộ. Tuy nhiên, không được chờ vô hạn để làm mất vi phạm SLO kịp thời.

### 3.4. Currency, đơn vị tiền, dấu và làm tròn

Một hợp đồng tiền tệ tốt nên quy định:

| Thuộc tính | Ví dụ | Rủi ro |
|---|---|---|
| `currency` | `VND`, `USD`, `JPY` | Cộng các đồng tiền khác nhau không có nghĩa |
| Đơn vị lưu | **Đơn vị nhỏ nhất** của currency | 100 có thể là 100 VND hoặc 1 USD (100 cents) |
| Kiểu số | `BIGINT`/Java `BigInteger`, hoặc `NUMERIC`/`BigDecimal` | Float/double không phù hợp so tiền chính xác |
| Quy ước dấu | SALE dương, REFUND ghi trị tuyệt đối rồi trừ trong KPI | Double-negative hoặc cộng refund thay vì trừ |
| Quy tắc phí/thuế | Phí ở cột riêng, thuế trước/sau giảm giá | Cùng tên “doanh thu” nhưng công thức khác |
| Cấp làm tròn | Làm tròn từng line, từng payment hay sau tổng | Tổng tiền có thể lệch do thứ tự làm tròn |
| Ngày tỷ giá | Tỷ giá theo ngày ghi sổ hay ngày đặt hàng | Sai lệch khi chuyển đổi giữa currency |

Trong ví dụ SQL, `amount_minor BIGINT` của **VND** được hiểu là **số đồng nguyên**; đây là giả định của ví dụ. Với USD, đơn vị nhỏ nhất thường là cent và cần quy ước riêng. **Không bao giờ cộng trực tiếp các currency khác nhau** rồi gọi đó là một số tiền có ý nghĩa.

## 4. Ví dụ xuyên suốt: đếm bằng nhau nhưng giao dịch sai

Nguồn chuẩn và bảng đích cùng phạm vi ngày **09/12/2026**, nguồn `GATEWAY_A`, tiền `VND`, trạng thái `POSTED`. Một hàng đại diện một settlement ID.

| settlement_id | Nguồn chuẩn (VND) | Đích (VND) | Kết quả |
|---|---:|---:|---|
| P001 | 100.000 | 100.000 | MATCH |
| P002 | 200.000 | 180.000 | AMOUNT_MISMATCH |
| P003 | 50.000 | *Không có* | MISSING_IN_TARGET |
| P004 | 40.000 | 40.000 | MATCH |
| P005 | *Không có* | 30.000 | UNEXPECTED_IN_TARGET |
| **Tổng** | **390.000** | **350.000** | **-40.000** |

Chú ý:

- **Số ID nguồn = 4**, **số ID đích = 4**. Kiểm tra số lượng đơn thuần trả *bằng nhau*, dù một ID thiếu và một ID thừa.
- **Tổng nguồn = 390.000 VND**, **tổng đích = 350.000 VND**, chênh lệch có dấu theo quy ước `đích − nguồn = −40.000 VND`.
- Phân rã chênh lệch:
  - Thiếu P003: **−50.000**.
  - P002 ghi thiếu 20.000: **−20.000**.
  - Thừa P005: **+30.000**.
  - Tổng: **−50.000 − 20.000 + 30.000 = −40.000 VND**.
- Chênh lệch tuyệt đối từng lỗi cộng lại là **100.000 VND** (50.000 + 20.000 + 30.000). Giá trị này **khác** \(|−40.000| = 40.000\) vì một phần sai lệch đã bù trừ.

Do đó một báo cáo nên thể hiện cả **chênh lệch ròng có dấu**, **tổng độ lệch tuyệt đối**, **số ID lỗi** và **phân loại nguyên nhân**. Không được xem 40.000 VND chênh lệch là **thiệt hại tài chính đã xác nhận**; đó là mức lệch giữa hai tập dữ liệu, còn ảnh hưởng thực tế cần điều tra.

### 4.1. Khi tổng tiền cũng bằng nhau vẫn có thể sai

Giả sử nguồn có hai giao dịch A = 100.000 và B = 200.000, còn đích có A = 120.000 và B = 180.000. Tổng mỗi bên đều là **300.000**, số giao dịch đều **2**, nhưng **cả hai giao dịch đều sai**.

Vì vậy, **aggregate reconciliation PASS không kéo theo record reconciliation PASS**. Phải giữ lớp so khớp theo khóa đối với dữ liệu trọng yếu và theo chính sách được phê duyệt.

## 5. Quy trình đối soát chuẩn

~~~mermaid
flowchart LR
    A["Xác định nghiệp vụ, grain và nguồn chuẩn"] --> B["Cố định kỳ, snapshot, cutoff"]
    B --> C["Preflight: khóa, NULL, trùng, currency, status"]
    C --> D["Đối soát từng khóa"]
    D --> E["Đối soát số lượng và tổng tiền theo nhóm"]
    E --> F["Đối soát công thức KPI và cấu phần"]
    F --> G{"Có chênh lệch?"}
    G -->|"Không"| H["Ghi bằng chứng, trạng thái PASS"]
    G -->|"Có"| I["Phân loại thiếu/thừa/sai tiền/sai công thức"]
    I --> J["Khoanh vùng, cảnh báo, cách ly theo rủi ro"]
    J --> K["Sửa nguồn hoặc nạp bù idempotent"]
    K --> L["Đo lại, lưu phiên bản trước/sau"]
    L --> D
~~~

**Các bước preflight là bắt buộc.** Nếu một bên có hai hàng cùng khóa, phép `FULL OUTER JOIN` có thể trả nhiều hàng ngoài dự kiến, làm phép chênh lệch bị nhân và gây sai số. Nếu currency không khớp, không lấy USD trừ VND như hai số cùng đơn vị.

## 6. Thực hành PostgreSQL: dựng dữ liệu minh họa

Các ví dụ sau dùng PostgreSQL và **bảng tạm trong phiên làm việc**, không tạo file hay đối tượng thật trong học liệu. Trong pipeline sản xuất, bảng thường có tên/kiểu và chính sách quyền riêng, không dùng dữ liệu minh họa.

### 6.1. Hai bảng nguồn và đích

~~~sql
CREATE TEMP TABLE ledger_settlements (
    source_system   TEXT,
    settlement_date DATE,
    settlement_id   TEXT,
    currency        TEXT,
    amount_minor    BIGINT,
    status          TEXT
);

CREATE TEMP TABLE mart_settlements (
    source_system   TEXT,
    settlement_date DATE,
    settlement_id   TEXT,
    currency        TEXT,
    amount_minor    BIGINT,
    status          TEXT
);

INSERT INTO ledger_settlements VALUES
 ('GATEWAY_A', DATE '2026-12-09', 'P001', 'VND', 100000, 'POSTED'),
 ('GATEWAY_A', DATE '2026-12-09', 'P002', 'VND', 200000, 'POSTED'),
 ('GATEWAY_A', DATE '2026-12-09', 'P003', 'VND',  50000, 'POSTED'),
 ('GATEWAY_A', DATE '2026-12-09', 'P004', 'VND',  40000, 'POSTED');

INSERT INTO mart_settlements VALUES
 ('GATEWAY_A', DATE '2026-12-09', 'P001', 'VND', 100000, 'POSTED'),
 ('GATEWAY_A', DATE '2026-12-09', 'P002', 'VND', 180000, 'POSTED'),
 ('GATEWAY_A', DATE '2026-12-09', 'P004', 'VND',  40000, 'POSTED'),
 ('GATEWAY_A', DATE '2026-12-09', 'P005', 'VND',  30000, 'POSTED');
~~~

**Giả định:** hai tập đã được cố định tại các snapshot tương ứng, nguồn ledger đã final và hợp đồng quy định chính xác **một hàng POSTED / khóa**. Vì bảng tạm ở ví dụ không có unique constraint, bước preflight dưới đây phải xác nhận dữ liệu sạch về khóa trước khi dùng truy vấn so khớp.

### 6.2. Preflight: kiểm tra dữ liệu có đủ điều kiện so sánh

~~~sql
WITH rows_to_check AS (
    SELECT 'SOURCE' AS side, source_system, settlement_date,
           settlement_id, currency, amount_minor, status
    FROM ledger_settlements
    WHERE settlement_date = DATE '2026-12-09'

    UNION ALL

    SELECT 'TARGET' AS side, source_system, settlement_date,
           settlement_id, currency, amount_minor, status
    FROM mart_settlements
    WHERE settlement_date = DATE '2026-12-09'
)
SELECT
    side,
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE source_system IS NULL OR BTRIM(source_system) = ''
           OR settlement_id IS NULL OR BTRIM(settlement_id) = ''
           OR settlement_date IS NULL
    ) AS missing_key_rows,
    COUNT(*) FILTER (WHERE currency IS NULL
                         OR currency NOT IN ('VND','USD'))
        AS invalid_currency_rows,
    COUNT(*) FILTER (WHERE amount_minor IS NULL)
        AS missing_amount_rows,
    COUNT(*) FILTER (WHERE status IS DISTINCT FROM 'POSTED')
        AS non_posted_or_missing_status
FROM rows_to_check
GROUP BY side
ORDER BY side;
~~~

Trong hợp đồng ví dụ, các nhóm lỗi tiền, currency hoặc status phải được xử lý **trước khi kết luận accuracy**. Nếu có giao dịch hoàn tiền hợp lệ với số âm hoặc nhiều currency hơn, cần mở rộng quy tắc; không lấy `amount_minor < 0` làm lỗi mặc định cho mọi bảng.

Kiểm tra **trùng khóa** ở từng bên riêng:

~~~sql
WITH all_keys AS (
    SELECT 'SOURCE' AS side, source_system,
           settlement_date, settlement_id
    FROM ledger_settlements
    WHERE settlement_date = DATE '2026-12-09'

    UNION ALL

    SELECT 'TARGET' AS side, source_system,
           settlement_date, settlement_id
    FROM mart_settlements
    WHERE settlement_date = DATE '2026-12-09'
)
SELECT
    side, source_system, settlement_date, settlement_id,
    COUNT(*) AS copies
FROM all_keys
GROUP BY side, source_system, settlement_date, settlement_id
HAVING COUNT(*) > 1
ORDER BY side, copies DESC;
~~~

**Kỳ vọng ở ví dụ là không có dòng nào trả về.** Nếu có trùng, hãy dừng kết luận từ phép join 1–1; tìm nguyên nhân replay, phiên bản, partial settlement hoặc khóa khai báo chưa đúng. Không tự chọn một hàng ngẫu nhiên để làm kết quả trông sạch hơn.

Một nguồn chưa có dòng trong cả hai tập cũng có thể không xuất hiện trong truy vấn. Cần **registry/manifest nguồn kỳ vọng** và trạng thái final để biết nguồn nào đáng lẽ phải có dữ liệu; không tự coi trường hợp 0 hàng là 100% đúng.

## 7. PostgreSQL: đối soát từng khóa bằng FULL OUTER JOIN

Sau khi preflight bảo đảm khóa đủ và mỗi bên không trùng, dùng `FULL OUTER JOIN` để giữ cả bản ghi **thiếu ở đích** và **thừa ở đích**.

~~~sql
WITH src AS (
    SELECT source_system, settlement_date, settlement_id,
           currency, amount_minor
    FROM ledger_settlements
    WHERE settlement_date = DATE '2026-12-09'
      AND status = 'POSTED'
),
dst AS (
    SELECT source_system, settlement_date, settlement_id,
           currency, amount_minor
    FROM mart_settlements
    WHERE settlement_date = DATE '2026-12-09'
      AND status = 'POSTED'
),
paired AS (
    SELECT
        COALESCE(s.source_system, d.source_system) AS source_system,
        COALESCE(s.settlement_date, d.settlement_date)
            AS settlement_date,
        COALESCE(s.settlement_id, d.settlement_id) AS settlement_id,
        s.currency AS source_currency,
        d.currency AS target_currency,
        s.amount_minor AS source_amount_minor,
        d.amount_minor AS target_amount_minor,
        CASE
            WHEN s.settlement_id IS NULL THEN 'UNEXPECTED_IN_TARGET'
            WHEN d.settlement_id IS NULL THEN 'MISSING_IN_TARGET'
            WHEN s.currency IS DISTINCT FROM d.currency
                THEN 'CURRENCY_MISMATCH'
            WHEN s.amount_minor IS DISTINCT FROM d.amount_minor
                THEN 'AMOUNT_MISMATCH'
            ELSE 'MATCH'
        END AS reconciliation_status,
        CASE
            WHEN s.settlement_id IS NOT NULL
             AND d.settlement_id IS NOT NULL
             AND s.currency IS DISTINCT FROM d.currency
                THEN NULL
            ELSE
                COALESCE(d.amount_minor::numeric, 0)
                - COALESCE(s.amount_minor::numeric, 0)
        END AS target_minus_source_minor
    FROM src AS s
    FULL OUTER JOIN dst AS d
      ON d.source_system = s.source_system
     AND d.settlement_date = s.settlement_date
     AND d.settlement_id = s.settlement_id
)
SELECT *
FROM paired
ORDER BY source_system, settlement_date, settlement_id;
~~~

**Kết quả mong đợi:**

| ID | Trạng thái | Chênh lệch đích − nguồn (VND) |
|---|---|---:|
| P001 | MATCH | 0 |
| P002 | AMOUNT_MISMATCH | −20.000 |
| P003 | MISSING_IN_TARGET | −50.000 |
| P004 | MATCH | 0 |
| P005 | UNEXPECTED_IN_TARGET | +30.000 |

Một số lưu ý:

- `FULL OUTER JOIN` quan trọng vì `INNER JOIN` chỉ giữ các khóa có ở **cả hai** và sẽ loại bỏ P003/P005 — hai trường hợp cần điều tra nhất.
- `COALESCE` chỉ dùng để **trình bày chênh lệch của khóa vắng ở một phía**, sau khi đã định nghĩa rõ cách diễn giải, **không dùng để biến amount NULL của một bản ghi có thật thành 0 hợp lệ**. Preflight phải bảo đảm `amount_minor` có giá trị trước khi dùng số tiền đối soát.
- Với `CURRENCY_MISMATCH`, chênh lệch tiền đặt **NULL**: không trừ số tiền của hai currency khác nhau khi chưa có chính sách quy đổi được phê duyệt.
- Nếu một settlement bị ghi sai `settlement_date`, nó sẽ xuất hiện như **thiếu trong ngày đúng** và có thể là **thừa trong ngày khác**. Cần điều tra xuyên kỳ thay vì tự nạp bù hai lần.
- Một khóa có thể có nhiều lỗi; truy vấn đang ưu tiên hiển thị **một trạng thái chính**. Trong hệ thống thật nên lưu thêm các cờ lỗi riêng để không bỏ sót trạng thái sai hoặc nguồn thiếu currency.

### 7.1. Thống kê số lượng lỗi và chênh lệch từng loại

Dùng lại các CTE `src`, `dst`, `paired` của mục 7 và thay phần `SELECT` cuối bằng:

~~~sql
SELECT
    reconciliation_status,
    COUNT(*) AS affected_keys,
    SUM(target_minus_source_minor) AS signed_delta_minor,
    SUM(ABS(target_minus_source_minor)) AS absolute_delta_minor
FROM paired
GROUP BY reconciliation_status
ORDER BY reconciliation_status;
~~~

Với dữ liệu mẫu:

- `MATCH`: **2 khóa**.
- `AMOUNT_MISMATCH`: **1 khóa**, chênh lệch **−20.000**.
- `MISSING_IN_TARGET`: **1 khóa**, chênh lệch **−50.000**.
- `UNEXPECTED_IN_TARGET`: **1 khóa**, chênh lệch **+30.000**.
- Chênh lệch có dấu tổng = **−40.000**; tổng độ lệch tuyệt đối = **100.000**.

Nếu xuất hiện lỗi currency, tổng `SUM(target_minus_source_minor)` sẽ **bỏ qua NULL** cho các khóa đó. Vì vậy không được coi tổng tiền chênh lệch đã tính là **đầy đủ** khi có `CURRENCY_MISMATCH`; phải báo số khóa tiền chưa so được và xử lý riêng.

## 8. PostgreSQL: đối soát số lượng và tổng tiền theo nhóm

Một phép đối soát aggregate thường nhanh và hữu ích để kiểm tra **ngày × nguồn × currency** trước khi khoanh vùng xuống ID.

~~~sql
WITH src AS (
    SELECT source_system, settlement_date, currency,
           COUNT(*) AS source_rows,
           SUM(amount_minor::numeric) AS source_total_minor
    FROM ledger_settlements
    WHERE settlement_date = DATE '2026-12-09'
      AND status = 'POSTED'
    GROUP BY source_system, settlement_date, currency
),
dst AS (
    SELECT source_system, settlement_date, currency,
           COUNT(*) AS target_rows,
           SUM(amount_minor::numeric) AS target_total_minor
    FROM mart_settlements
    WHERE settlement_date = DATE '2026-12-09'
      AND status = 'POSTED'
    GROUP BY source_system, settlement_date, currency
)
SELECT
    COALESCE(s.source_system, d.source_system) AS source_system,
    COALESCE(s.settlement_date, d.settlement_date)
        AS settlement_date,
    COALESCE(s.currency, d.currency) AS currency,
    COALESCE(s.source_rows, 0) AS source_rows,
    COALESCE(d.target_rows, 0) AS target_rows,
    COALESCE(d.target_rows, 0)
        - COALESCE(s.source_rows, 0) AS count_delta,
    COALESCE(s.source_total_minor, 0) AS source_total_minor,
    COALESCE(d.target_total_minor, 0) AS target_total_minor,
    COALESCE(d.target_total_minor, 0)
        - COALESCE(s.source_total_minor, 0) AS amount_delta_minor
FROM src AS s
FULL OUTER JOIN dst AS d
  ON d.source_system = s.source_system
 AND d.settlement_date = s.settlement_date
 AND d.currency = s.currency
ORDER BY source_system, settlement_date, currency;
~~~

Kết quả với nhóm `GATEWAY_A / 2026-12-09 / VND`:

~~~text
source_rows         = 4
target_rows         = 4
count_delta         = 0
source_total_minor  = 390000
target_total_minor  = 350000
amount_delta_minor  = -40000
~~~

**Hai lỗi cần tránh:**

1. `COUNT(*)` có nghĩa là **số hàng vật lý**. Nó chỉ tương đương số settlement logic khi preflight đã chứng minh **mỗi khóa đúng một hàng**; nếu không, phải đo trùng và số ID phân biệt riêng.
2. Dùng `SUM(amount_minor::numeric)` để tính tổng trong PostgreSQL mà không đối mặt với giới hạn tích lũy của số nguyên cỡ nhỏ. Trong ứng dụng, không dùng `double` để cộng tiền rồi so sánh bằng phép bằng tuyệt đối.

### 8.1. Vì sao không so một tổng qua nhiều currency?

Nếu có 100 USD và 100.000 VND, biểu thức `SUM(amount)` cho kết quả 100.100 **không có đơn vị** và không thể so với sổ cái. Chỉ so từng **currency** hoặc phải chuyển đổi qua tỷ giá nguồn chuẩn, với ngày hiệu lực và chính sách làm tròn đã phê duyệt.

Một khoản chuyển đổi có thể bao gồm **hai chân bút toán**, mỗi chân thuộc currency khác nhau. Muốn kiểm toán, phải đối soát từng chân bút toán và tỷ giá theo ngữ nghĩa kế toán, không cộng đơn vị thô.

### 8.2. Tổng bằng nhau có thể che lỗi trái dấu

Nguồn: A = 100.000, B = 200.000. Đích: A = 120.000, B = 180.000.

~~~text
COUNT source = COUNT target = 2
SUM source   = SUM target   = 300000
A delta = +20000; B delta = -20000
SUM signed delta = 0
SUM absolute delta = 40000
~~~

Vì vậy có thể đặt hai guardrail:

- **Aggregate balance:** tổng tiền chênh lệch dưới ngưỡng được phê duyệt.
- **Key-level exception count:** số khóa lệch/thiếu/thừa bằng 0 hoặc theo chính sách trọng yếu.

Chỉ một phép kiểm tra tổng không đủ để tuyên bố dữ liệu chính xác.

## 9. Tại sao join 1–n dễ làm sai số tiền?

Giả sử bảng thanh toán có một hàng:

~~~text
payment_id = P100
amount_vnd = 100000
~~~

Bảng chi tiết sản phẩm có **3 hàng** thuộc payment P100. Nếu thực hiện:

~~~sql
SELECT SUM(p.amount_vnd)
FROM payments AS p
JOIN order_items AS i
  ON i.payment_id = p.payment_id;
~~~

thì số tiền P100 có thể bị cộng **3 lần**, ra **300.000** thay vì **100.000**.

**Cách sửa phụ thuộc grain của KPI:**

- Nếu đo tổng tiền thanh toán: lấy trực tiếp từ bảng `payments` đã có một hàng/payment, **không join vào item** chỉ để lọc thuộc tính.
- Nếu cần lọc thanh toán có ít nhất một item thỏa điều kiện, dùng `EXISTS` để kiểm tra sự tồn tại mà không nhân payment:
  
~~~sql
SELECT SUM(p.amount_vnd::numeric) AS total_amount
FROM payments AS p
WHERE EXISTS (
    SELECT 1
    FROM order_items AS i
    WHERE i.payment_id = p.payment_id
      AND i.item_status = 'FULFILLED'
);
~~~

- Nếu muốn phân bổ tiền cho từng sản phẩm, cần **quy tắc phân bổ** theo số lượng, giá trị, chiết khấu hoặc line item. Không tự chia đều nếu nghiệp vụ chưa chấp thuận.

**Bài học:** trước khi dùng `SUM` sau `JOIN`, phải chứng minh phép join **không thay đổi grain**, hoặc chủ động tổng hợp/phân bổ về grain phù hợp.

### 9.1. `SUM(DISTINCT amount)` không sửa được fan-out

Một cách “chữa” nguy hiểm là:

~~~sql
SELECT SUM(DISTINCT p.amount_vnd)
FROM payments AS p
JOIN order_items AS i ON i.payment_id = p.payment_id;
~~~

Nếu hai giao dịch khác nhau đều có số tiền 100.000, `SUM(DISTINCT amount_vnd)` chỉ cộng 100.000 **một lần**. `DISTINCT` trên **giá trị tiền** không tương đương khử trùng trên **khóa giao dịch**.

### 9.2. Chuẩn hóa khóa trước khi join

Các tình huống có thể gây mismatch giả:

- ID có khoảng trắng hoặc khác chữ hoa/chữ thường.
- Hai nguồn sử dụng namespace ID khác nhau.
- Số tài khoản bị mất số 0 đầu vì được lưu dạng số.
- Ngày nghiệp vụ của nguồn và đích khác timezone.
- `NULL` trong khóa có thể làm một bản ghi không ghép được, dù biểu diễn khác gợi ý cùng đối tượng.

Nên có **bảng mapping có kiểm toán** hoặc hợp đồng chuẩn hóa khóa trước đối soát. Không tự `TRIM`, đổi case hay ép kiểu mọi khóa nếu hợp đồng chưa cho phép — việc này có thể ghép nhầm hai ID thực sự khác nhau.

## 10. Đối soát KPI: đồng ý về ý nghĩa trước khi đồng ý về số

Trong lớp báo cáo doanh thu, cùng tên `net_revenue` có thể được tính theo nhiều công thức. Ví dụ quy tắc minh họa:

\[
\text{NetCollected}_{D,c}
= \text{SettledSales}_{D,c}
- \text{SettledRefunds}_{D,c}
- \text{SettledFees}_{D,c}
\]

Trong đó:

- \(D\): ngày quyết toán theo hợp đồng.
- \(c\): currency; mỗi currency phải tính riêng.
- `SettledSales`: tiền giao dịch bán **đã quyết toán**, không gồm hủy.
- `SettledRefunds`: tiền hoàn trả **đã quyết toán trong kỳ**, ghi giá trị dương để trừ.
- `SettledFees`: phí **đã ghi sổ trong kỳ**, ghi giá trị dương để trừ.
- VAT, chargeback, điều chỉnh và thuế khác **không nằm trong công thức minh họa**; nếu nghiệp vụ cần, phải mở rộng phiên bản định nghĩa KPI.

Không nên suy ra công thức trên là quy định kế toán chung. Đây là một **metric contract ví dụ** và cần được chủ sở hữu nghiệp vụ phê duyệt.

### 10.1. Đối soát từng thành phần trước KPI cuối

Giả sử:

| Thành phần (VND) | Nguồn chuẩn | Báo cáo | Chênh lệch |
|---|---:|---:|---:|
| Settled sales | 1.000.000 | 1.000.000 | 0 |
| Settled refunds | 100.000 | 80.000 | −20.000 |
| Settled fees | 20.000 | 40.000 | +20.000 |
| **Net collected** | **880.000** | **880.000** | **0** |

Cùng `net_collected = 880.000`, nhưng:

- Hoàn tiền ở báo cáo bị thiếu **20.000**.
- Phí ở báo cáo bị ghi **thừa 20.000**.
- Hai lỗi bù trừ làm KPI cuối **đúng tình cờ**, chưa chứng minh các cấu phần chính xác.

Khi có chênh lệch tổng, hãy drill-down từ **KPI → cấu phần → nhóm nguồn/ngày/currency → khóa giao dịch**. Khi KPI khớp, vẫn cần kiểm tra các cấu phần quan trọng và một số guardrail theo quy định.

### 10.2. Ví dụ SQL tổng hợp cấu phần và KPI

Giả định hai bảng đã chuẩn hóa:

~~~text
ledger_business_events(
    source_system, business_date, event_id,
    currency, event_type, status, amount_minor
)

mart_business_events(
    source_system, business_date, event_id,
    currency, event_type, status, amount_minor
)
~~~

Các ràng buộc được xác nhận từ trước: một hàng/event ID của mỗi bên; `amount_minor` **không NULL**, **không âm**, đơn vị nhỏ nhất đã được xác định; `event_type` trong `SALE`, `REFUND`, `FEE`; `status` có miền quy định. Ví dụ chỉ xét **sự kiện `SETTLED`**; các sự kiện chưa đủ điều kiện phải được theo dõi riêng.

~~~sql
WITH facts AS (
    SELECT
        'SOURCE' AS side, source_system, business_date,
        currency, event_type, status, amount_minor
    FROM ledger_business_events
    WHERE business_date = DATE '2026-12-09'

    UNION ALL

    SELECT
        'TARGET' AS side, source_system, business_date,
        currency, event_type, status, amount_minor
    FROM mart_business_events
    WHERE business_date = DATE '2026-12-09'
),
components AS (
    SELECT
        side, source_system, business_date, currency,
        COUNT(*) FILTER (
            WHERE status = 'SETTLED' AND event_type = 'SALE'
        ) AS settled_sale_events,
        COALESCE(SUM(
            CASE WHEN status = 'SETTLED' AND event_type = 'SALE'
                 THEN amount_minor::numeric ELSE 0 END
        ), 0) AS sales_minor,
        COALESCE(SUM(
            CASE WHEN status = 'SETTLED' AND event_type = 'REFUND'
                 THEN amount_minor::numeric ELSE 0 END
        ), 0) AS refunds_minor,
        COALESCE(SUM(
            CASE WHEN status = 'SETTLED' AND event_type = 'FEE'
                 THEN amount_minor::numeric ELSE 0 END
        ), 0) AS fees_minor
    FROM facts
    GROUP BY side, source_system, business_date, currency
)
SELECT
    side, source_system, business_date, currency,
    settled_sale_events,
    sales_minor,
    refunds_minor,
    fees_minor,
    sales_minor - refunds_minor - fees_minor AS net_collected_minor
FROM components
ORDER BY source_system, currency, side;
~~~

**Phép so này chưa hoàn tất chỉ vì có hai dòng SOURCE/TARGET.** Bước tiếp theo cần join hai kết quả theo `source_system, business_date, currency`, tính **chênh lệch từng cấu phần**, đếm `event_id` thiếu/thừa và kiểm tra các sự kiện có trạng thái hoặc loại giao dịch ngoài hợp đồng. Không được chỉ nhìn `net_collected_minor` rồi bỏ qua refund/fee.

### 10.3. Những KPI dễ bị hiểu sai

| KPI | Câu hỏi bắt buộc về ngữ nghĩa |
|---|---|
| **Số đơn** | Đơn tạo, đơn thanh toán, đơn giao xong hay đơn không bị hủy? |
| **Số giao dịch** | Đếm payment, settlement, sự kiện hay lượt retry? |
| **Sản lượng** | Số dòng sản phẩm, `SUM(quantity)` hay số đơn chứa sản phẩm? |
| **Doanh thu** | Gross/net, trước/sau thuế, phí, giảm giá, refund? |
| **AOV** | Doanh thu / số đơn hợp lệ hay tổng đơn tạo? |
| **Conversion rate** | Tử/mẫu là session, user, lead hay đơn hàng? Có deduplicate không? |
| **Tỷ lệ hoàn** | Refund theo ngày phát sinh hoàn hay ngày đơn hàng gốc? |

Hai nhóm dùng cùng công thức chữ nhưng khác **tập đủ điều kiện** có thể ra số khác nhau mà không nhất thiết do pipeline sai. Phải chuẩn hóa hợp đồng định nghĩa chỉ tiêu trước khi gắn nhãn `KPI_MISMATCH`.

## 11. Ngưỡng sai lệch: khi nào chênh lệch được chấp nhận?

Một hệ thống không nên dùng một ngưỡng chung cho mọi dữ liệu.

### 11.1. Đối soát chính xác tuyệt đối

Với sổ cái VND đã final, quy tắc có thể là:

\[
\Delta = \text{TargetTotal} - \text{SourceTotal},
\qquad
\text{PASS nếu }\Delta = 0
\]

Với từng settlement ID trọng yếu, yêu cầu **không thiếu/thừa/trùng và cùng số tiền/currency**, kể cả khi tổng của cả kỳ bằng nhau.

### 11.2. Đối soát có tolerance được phê duyệt

Một số dữ liệu ước lượng/ngoại tệ có thể dùng ngưỡng chênh lệch tuyệt đối và tương đối đã được chủ sở hữu phê duyệt:

\[
|\Delta|
\le
\max\!\left(
\epsilon_{\mathrm{abs}},
\epsilon_{\mathrm{rel}}\times |\text{SourceTotal}|
\right).
\]

Trong đó \(\epsilon_{\mathrm{abs}}\) có **đơn vị tiền cụ thể**; \(\epsilon_{\mathrm{rel}}\) không có đơn vị. Nếu nguồn bằng 0, thành phần tỷ lệ bằng 0 và chỉ ngưỡng tuyệt đối có nghĩa. Đây là **công thức chính sách minh họa**; một số hệ thống yêu cầu đồng thời cả hai điều kiện hoặc ngưỡng zero-tolerance.

Ví dụ một báo cáo ước lượng có:

- Tổng nguồn **10.000.000 VND**.
- Chênh lệch **8.000 VND**.
- Ngưỡng tuyệt đối **5.000 VND**.
- Ngưỡng tương đối **0,1%**.

Ngưỡng theo tỷ lệ là 10.000 VND, nên ngưỡng theo công thức trên là **10.000 VND**, và chênh lệch 8.000 VND **trong tolerance**.

**Trong tolerance không đồng nghĩa đúng tuyệt đối.** Cần lưu chênh lệch, lý do chấp nhận, chính sách và lịch sử ngoại lệ, đồng thời giữ hard gate cho tiền/ID quan trọng.

### 11.3. Error budget và SLO đối soát

Một sản phẩm dữ liệu có thể đặt:

- **SLI đối soát khóa:** `matched_expected_settlements / expected_settlements`.
- **SLO:** ít nhất 99,99% khóa nguồn khớp hoàn toàn trong kỳ 30 ngày.
- **Guardrail:** 0 settlement đã ghi sổ ở nhóm bắt buộc được công bố với currency hoặc tài khoản nhận tiền chưa xác minh.
- **Số tiền lệch tuyệt đối:** theo dõi tổng \(\sum |\Delta_i|\), không chỉ \(|\sum \Delta_i|\).

Nếu một số khóa chưa được xác minh vì nguồn chuẩn chưa hoàn chỉnh, phải báo **UNKNOWN / NOT_READY**, không loại khỏi mẫu số để làm đẹp tỷ lệ, cũng không gọi là PASS.

### 11.4. Phân nhóm để phát hiện bất thường

Ngoài toàn kỳ, giám sát:

- Theo **ngày/cửa sổ event time** và **cutoff báo cáo**.
- Theo **source_system, merchant_id, loại nghiệp vụ, currency**.
- Theo **nhóm giá trị tiền** hoặc đối tượng trọng yếu.
- Theo **trạng thái xử lý**, batch, phiên bản schema và phiên bản quy tắc.
- Theo **độ tuổi của lỗi**, số khóa chưa phân xử, số phiên bản báo cáo bị sửa.

Có thể dùng phát hiện bất thường cho sự tăng đột biến của số mismatch hoặc tổng lệch. Nhưng **anomaly detector chỉ là tín hiệu**, không thay thế quy tắc đối soát có giải thích và nguồn chuẩn.

## 12. Java 17: đối soát theo khóa và số nguyên tiền tệ

Java có thể tổng hợp hai snapshot của một kỳ và đối chiếu từng khóa. Dùng **`BigInteger` cho số tiền tính bằng đơn vị nhỏ nhất** để tránh sai số dấu phẩy động và tràn khi cộng nhiều `long`. Nếu đầu vào lưu tiền thập phân, có thể dùng `BigDecimal` với scale/quy tắc làm tròn rõ ràng.

~~~java
import java.math.BigInteger;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class SettlementReconciler {
    enum Result {
        MATCH,
        MISSING_IN_TARGET,
        UNEXPECTED_IN_TARGET,
        AMOUNT_MISMATCH,
        CURRENCY_MISMATCH
    }

    record Key(
            String sourceSystem, LocalDate settlementDate,
            String settlementId
    ) {
        Key {
            if (sourceSystem == null || sourceSystem.isBlank()
                    || settlementId == null || settlementId.isBlank()) {
                throw new IllegalArgumentException("Missing business key");
            }
            Objects.requireNonNull(settlementDate, "settlementDate");
        }
    }

    record Row(Key key, String currency, BigInteger amountMinor) {
        Row {
            Objects.requireNonNull(key, "key");
            if (currency == null || currency.isBlank()) {
                throw new IllegalArgumentException("Missing currency");
            }
            Objects.requireNonNull(amountMinor, "amountMinor");
        }
    }

    record Report(
            Map<Result, Long> counts,
            Map<String, BigInteger> targetMinusSourceByCurrency,
            List<String> exceptions
    ) {}

    static Map<Key, Row> indexUnique(List<Row> rows) {
        Map<Key, Row> indexed = new HashMap<>();
        for (Row row : rows) {
            if (indexed.putIfAbsent(row.key(), row) != null) {
                throw new IllegalArgumentException(
                        "Duplicate settlement key: " + row.key());
            }
        }
        return indexed;
    }

    static Map<String, BigInteger> totalsByCurrency(List<Row> rows) {
        Map<String, BigInteger> totals = new HashMap<>();
        for (Row row : rows) {
            totals.merge(
                    row.currency(), row.amountMinor(), BigInteger::add);
        }
        return totals;
    }

    static Report reconcile(List<Row> source, List<Row> target) {
        Map<Key, Row> src = indexUnique(source);
        Map<Key, Row> dst = indexUnique(target);

        Set<Key> keys = new HashSet<>(src.keySet());
        keys.addAll(dst.keySet());

        Map<Result, Long> counts = new EnumMap<>(Result.class);
        for (Result kind : Result.values()) {
            counts.put(kind, 0L);
        }
        List<String> exceptions = new ArrayList<>();

        for (Key key : keys) {
            Row s = src.get(key);
            Row d = dst.get(key);
            Result kind;

            if (s == null) {
                kind = Result.UNEXPECTED_IN_TARGET;
            } else if (d == null) {
                kind = Result.MISSING_IN_TARGET;
            } else if (!s.currency().equals(d.currency())) {
                kind = Result.CURRENCY_MISMATCH;
            } else if (!s.amountMinor().equals(d.amountMinor())) {
                kind = Result.AMOUNT_MISMATCH;
            } else {
                kind = Result.MATCH;
            }

            counts.put(kind, counts.get(kind) + 1);
            if (kind != Result.MATCH) {
                exceptions.add(key + " => " + kind);
            }
        }

        // Never combine monetary amounts from distinct currencies.
        Map<String, BigInteger> delta =
                new HashMap<>(totalsByCurrency(target));
        totalsByCurrency(source).forEach(
                (currency, amount) ->
                    delta.merge(currency, amount.negate(), BigInteger::add)
        );

        return new Report(
                Map.copyOf(counts),
                Map.copyOf(delta),
                List.copyOf(exceptions));
    }

    static Row row(String id, long amount) {
        return new Row(
                new Key("GATEWAY_A", LocalDate.of(2026, 12, 9), id),
                "VND", BigInteger.valueOf(amount));
    }

    public static void main(String[] args) {
        List<Row> source = List.of(
                row("P001", 100000),
                row("P002", 200000),
                row("P003",  50000),
                row("P004",  40000));

        List<Row> target = List.of(
                row("P001", 100000),
                row("P002", 180000),
                row("P004",  40000),
                row("P005",  30000));

        Report report = reconcile(source, target);
        System.out.println(report.counts());
        System.out.println(report.targetMinusSourceByCurrency());
        report.exceptions().forEach(System.out::println);
    }
}
~~~

Kết quả mong đợi, không phụ thuộc thứ tự in của `Map`:

~~~text
MATCH = 2
AMOUNT_MISMATCH = 1
MISSING_IN_TARGET = 1
UNEXPECTED_IN_TARGET = 1
CURRENCY_MISMATCH = 0
targetMinusSourceByCurrency = {VND=-40000}
~~~

**Điều kiện và giới hạn của chương trình:**

- Đầu vào phải là **hai snapshot đã được chốt hoặc có cutoff/phiên bản phù hợp**. Java không tự xác minh nguồn là source of truth.
- `indexUnique` từ chối khóa trùng thay vì tự bỏ bản sao. Đây là hành vi đúng cho hợp đồng **một settlement/khóa**.
- Chương trình gộp số tiền **riêng từng currency**. Hai tổng theo currency có thể được đối soát về mặt aggregate, nhưng **khác currency trên cùng khóa vẫn là lỗi**.
- `Row` không mang status vì ví dụ giả định dữ liệu đã qua bước lọc/kiểm tra `POSTED`; môi trường thật cần dữ liệu trạng thái và chính sách điều kiện áp dụng.
- Để biết tổng độ lệch tuyệt đối \(\sum|\Delta_i|\), cần mở rộng phần loop và chỉ cộng chênh lệch của các trường hợp có **đơn vị tiền tương thích**; không gộp USD và VND vào cùng một số.
- Một bản ghi đích có tiền khớp nguồn nhưng gắn sai merchant, ngày hạch toán hoặc trạng thái vẫn có thể không chính xác ở các trường đó. Hãy bổ sung quy tắc phù hợp theo `rule_id`.
- Đối soát trong Java trên toàn bộ dữ liệu lớn cần tối ưu I/O, phân vùng, tránh nạp toàn tập vào RAM; SQL/stream processing với state và checkpoint có thể phù hợp hơn.

## 13. Các tình huống dễ đưa ra kết luận sai

### 13.1. COUNT bằng nhau nhưng dữ liệu khác nhau

Nếu nguồn có ID `A,B,C,D` còn đích có `A,B,D,E`, cả hai đều có 4 ID nhưng một ID `C` thiếu và một ID `E` thừa. Phải dùng **full join/anti-join theo khóa**, không chỉ so số lượng.

### 13.2. SUM bằng nhau nhưng lỗi bù trừ

Hai giao dịch sai lần lượt **+20.000** và **−20.000** tạo chênh lệch tổng bằng 0. Phải đo **mismatch theo khóa** và tổng độ lệch tuyệt đối.

### 13.3. Một lệnh thanh toán được gửi lại

Retry hoặc replay có thể tạo hai hàng cùng `payment_id` hoặc `settlement_id`. Đếm thô và cộng tiền làm tăng count/tổng, dù nghiệp vụ chỉ có **một giao dịch logic**. Hãy xác định idempotency key và chỉ khử trùng theo chính sách có bằng chứng, không dùng `SELECT DISTINCT *` để che lỗi duplicate ở những hàng có metadata khác.

### 13.4. Đích khác vì sự kiện đến muộn

Nguồn đã chốt ngày 09/12, nhưng đích mới đến 00:15 ngày 10/12. Nếu so từ ảnh chụp 00:00 thì thiếu có thể chỉ là **chưa hội tụ**, không phải thất lạc vĩnh viễn. Tuy nhiên, nếu SLA yêu cầu trước 00:05 thì vẫn là lỗi **kịp thời**. Nên lưu:

- `as_of` và snapshot source/target.
- `source_watermark`, `target_watermark`.
- Cửa sổ chấp nhận đến muộn.
- Thời điểm công bố và trạng thái `PROVISIONAL / FINAL / CORRECTED`.

### 13.5. Nạp lại làm double count

Backfill có thể chèn lại settlement vào bảng aggregate nếu pipeline không idempotent. Khi phát hiện chênh lệch, cần xác minh **lịch sử nạp, khóa idempotent, partition và thao tác UPDATE/INSERT**. Không chèn thêm bản sao chỉ để tăng coverage.

### 13.6. Chỉ kiểm tra các khóa ghép được

Một truy vấn bắt đầu bằng `INNER JOIN` rồi chia `matched / joined` có thể ra 100%, dù 10.000 ID nguồn không tồn tại ở đích và không được join. **Mẫu số nguồn** phải bao gồm cả khóa chưa tới; cần báo số bản ghi không ghép được.

### 13.7. Đồng tiền đúng, số tiền sai do scale

Nguồn lưu `10000` cents = **100 USD**, đích diễn giải `10000` thành **10.000 USD**. Cả hai trường đều là integer và currency USD, nhưng **unit/scale** sai. Để so sánh accuracy, hợp đồng phải có **đơn vị tiền và thang số**, không chỉ cột `currency`.

### 13.8. Hai bên khớp nhưng cùng sai gốc

Cả dữ liệu nguồn và đích lấy một số tiền sai từ cùng API. Chúng sẽ khớp tuyệt đối. Kiểm soát quan trọng nên có **nguồn độc lập** (ví dụ chứng từ giao dịch được xác minh, sổ cái ngân hàng hoặc xác nhận thực tế) và quy trình kiểm chứng riêng.

## 14. Giám sát chất lượng và xử lý chênh lệch trong pipeline

### 14.1. Bộ chỉ số tối thiểu

| Metric | Ý nghĩa | Phạm vi nên phân rã |
|---|---|---|
| `expected_key_count` | Số khóa logic kỳ vọng từ nguồn chuẩn | Ngày, nguồn, merchant, currency |
| `matched_key_count` | Số khóa cùng có, các trường bắt buộc khớp | Nhóm nghiệp vụ |
| `missing_key_count` | Khóa nguồn chưa có ở đích | Source, ngày, khoảng tồn đọng |
| `unexpected_key_count` | Khóa đích không có trong phạm vi nguồn chuẩn | Source, batch, nguyên nhân |
| `duplicate_key_count` | Số khóa có hơn một hàng trong một bên | Source/target, partition |
| `amount_mismatch_count` | Số khóa tiền không khớp | Currency, merchant, ngưỡng giá trị |
| `signed_amount_delta` | Tổng có dấu đích − nguồn | **Từng currency**, trạng thái |
| `absolute_delta_sum` | Tổng độ lệch tuyệt đối của các khóa so được | Từng currency, mức độ ảnh hưởng |
| `unverifiable_count` | Khóa không đủ nguồn chuẩn/currency/giá trị để kết luận | Mã nguyên nhân, owner |
| `kpi_component_delta` | Chênh lệch sales/refunds/fees | Định nghĩa KPI và version |
| `reconciliation_latency` | Thời gian từ đóng nguồn tới khi đối soát final | SLA, watermark, batch |

Mỗi metric cần có **mẫu số**, grain, thời gian, phiên bản và trạng thái đánh giá để tránh tỷ lệ đẹp giả.

### 14.2. Mẫu bản ghi ngoại lệ có truy vết

~~~text
reconciliation_run_id
source_snapshot_id, target_snapshot_id
business_date, source_system, settlement_id
currency, source_amount_minor, target_amount_minor
difference_minor
exception_type, reason_code, severity
source_record_ref, target_record_ref
rule_version, metric_version, observed_at
owner, action, resolution_status
resolved_at, correction_run_id
~~~

Không nên lưu số tài khoản, tên khách hàng hoặc nội dung giao dịch nhạy cảm trong log phổ thông; dùng khóa truy vết và phân quyền tiếp cận chứng từ.

### 14.3. Quy trình phản hồi theo rủi ro

1. **Kiểm tra sự cố có thật không:** xác minh snapshot, nguồn chuẩn, currency, status, kỳ và cutoff.
2. **Tách lỗi hệ thống đo lường:** đảm bảo query không join fan-out, không bỏ NULL, không đổi đơn vị tiền hoặc grain.
3. **Khoanh vùng:** nhóm theo nguồn, merchant, currency, partition, giờ và phiên bản pipeline.
4. **Ước lượng tác động:** số ID ảnh hưởng, tổng độ lệch từng currency, số liệu đã công bố, thao tác nghiệp vụ nào có thể bị tác động.
5. **Áp dụng hành động:** cảnh báo, gắn `PROVISIONAL`, giữ báo cáo tài chính, cách ly bản ghi hoặc chặn lệnh thanh toán theo quy định.
6. **Sửa đúng nguồn:** khắc phục mapper, nguồn tiền, khóa join, trạng thái, replay hoặc backfill; dùng idempotency.
7. **Đo lại:** chạy đối soát trên phạm vi bị ảnh hưởng, kiểm tra không làm tăng duplicate hoặc tạo mất dữ liệu ở nơi khác.
8. **Lưu vết:** giữ kết quả trước/sau, người phê duyệt, thay đổi công thức, thời điểm tái công bố và thông báo cho người dùng dữ liệu.

Một sai lệch ở tổng tiền có thể cần xử lý ngay dù tỷ lệ lỗi rất nhỏ. Ngược lại, một trường hiển thị không trọng yếu lệch đơn vị nhỏ có thể được theo dõi theo chính sách khác. Không dùng chỉ số tổng để bỏ qua **giao dịch rủi ro cao**.

## 15. Bài tập thực hành có lời giải

### Tình huống A — Tổng tiền, số lượng và phân rã sai lệch

Nguồn đã xác minh và bảng đích có dữ liệu sau:

| ID | Nguồn (VND) | Đích (VND) |
|---|---:|---:|
| P001 | 100.000 | 100.000 |
| P002 | 200.000 | 180.000 |
| P003 | 50.000 | — |
| P004 | 40.000 | 40.000 |
| P005 | — | 30.000 |

**Câu hỏi:**

1. Đếm số ID nguồn và đích. Nếu so count, có phát hiện sai lệch không?
2. Tính tổng nguồn, tổng đích và chênh lệch có dấu `đích − nguồn`.
3. Phân loại từng khóa theo `MATCH`, `MISSING`, `UNEXPECTED`, `AMOUNT_MISMATCH`.
4. Tính tổng độ lệch tuyệt đối theo khóa.
5. Nếu chỉ có cảnh báo `ABS(SUM(target) - SUM(source)) > 50000`, hệ thống có phát hiện vấn đề không?
6. Có được gọi 40.000 VND là tổn thất tài chính thực tế chưa?

**Gợi ý lời giải:**

1. Cả hai có **4 ID**; count **không phát hiện** lỗi thiếu P003/thừa P005.
2. Nguồn **390.000**, đích **350.000**, chênh lệch **−40.000 VND**.
3. MATCH: P001, P004; AMOUNT_MISMATCH: P002; MISSING_IN_TARGET: P003; UNEXPECTED_IN_TARGET: P005.
4. \(|−20.000|+|−50.000|+|+30.000|=\mathbf{100.000}\) VND.
5. **Không**, vì \(|−40.000| < 50.000\) theo ngưỡng minh họa. Chỉ số `mismatch_count`, `missing_count` và `absolute_delta_sum` vẫn phải cảnh báo theo chính sách.
6. **Chưa.** Đây là độ lệch dữ liệu; thiệt hại tài chính cần kiểm chứng chứng từ, tác động thực tế và trạng thái quyết toán.

### Tình huống B — Doanh thu ròng khớp nhưng thành phần sai

Hai hệ thống cùng báo `net_collected = 880.000 VND`:

~~~text
SOURCE:
  settled_sales   = 1.000.000
  settled_refunds =   100.000
  settled_fees    =    20.000

TARGET:
  settled_sales   = 1.000.000
  settled_refunds =    80.000
  settled_fees    =    40.000
~~~

**Câu hỏi:**

1. Giải thích vì sao hai số net cùng bằng 880.000.
2. Thành phần nào bị lệch và tổng độ lệch tuyệt đối của thành phần là bao nhiêu?
3. Bạn có thể kết luận tính chính xác của KPI và mọi chứng từ là PASS không?
4. Nếu hai bên dùng công thức refund theo **ngày khác nhau**, có được lập tức xem đó là lỗi ETL không?

**Đáp án:**

1. Nguồn: \(1.000.000-100.000-20.000=880.000\). Đích: \(1.000.000-80.000-40.000=880.000\). Hai sai lệch bù trừ.
2. Refund chênh **−20.000**; fees chênh **+20.000**; tổng trị tuyệt đối thành phần **40.000 VND**.
3. **Không.** Phải đối soát refund, fee và khóa giao dịch cụ thể; số net đúng tình cờ không chứng minh thành phần đúng.
4. **Chưa.** Trước tiên phải thống nhất metric contract, ngày nghiệp vụ, cửa sổ cutoff và quy tắc phân bổ hoàn tiền. Nếu định nghĩa khác nhau, đó có thể là **mismatch ngữ nghĩa** hơn là lỗi truyền dữ liệu.

### Tình huống C — Join fan-out và số lượng nghiệp vụ

Có hai payment:

~~~text
P1: amount_vnd = 100000, 3 order_items
P2: amount_vnd = 200000, 2 order_items
~~~

Một truy vấn join payment với item rồi `SUM(payment.amount_vnd)`.

**Câu hỏi:**

1. Truy vấn join có thể trả ra số tiền bao nhiêu?
2. Tổng tiền payment đúng là bao nhiêu?
3. `SUM(DISTINCT payment.amount_vnd)` có phải biện pháp đúng trong mọi trường hợp không?
4. Nếu mục tiêu là tổng **số sản phẩm đã bán**, nên dùng `COUNT(*)` payment, count item hay `SUM(quantity)`?

**Đáp án:**

1. \(3\times100.000+2\times200.000=\mathbf{700.000}\) VND, do payment bị nhân theo số item.
2. \(100.000+200.000=\mathbf{300.000}\) VND.
3. **Không.** Hai payment hợp lệ có thể trùng giá trị amount; `SUM(DISTINCT amount)` sẽ mất tiền của một payment.
4. Phải dựa vào grain. Nếu mỗi item row có cột `quantity` phản ánh số lượng đơn vị, dùng **`SUM(quantity)` sau khi lọc trạng thái phù hợp**, không dùng số payment.

### Tình huống D — Cửa sổ đến muộn và tình trạng báo cáo

Nguồn chuẩn đã chốt 10.000 settlement ID của ngày 09/12. Tại 00:30 ngày 10/12, bảng đích có 9.990 ID. Đến 01:15, 10 ID còn lại mới xuất hiện; 6 trong số đó đã quá hạn SLA ingest 15 phút.

**Câu hỏi:**

1. Coverage tại 00:30 và 01:15 là bao nhiêu?
2. Số liệu 01:15 đạt 100% coverage có chứng minh 100% kịp thời không?
3. Báo cáo ngày đã xuất ở 00:30 phải xử lý thế nào khi 10 ID đến muộn?
4. Nếu chưa xác minh nguồn chuẩn đã chốt, có thể kết luận chính thức có đúng 10 ID thiếu không?

**Đáp án:**

1. `9.990/10.000 = 99,9%` tại 00:30; `10.000/10.000 = 100%` tại 01:15.
2. **Không**. Các ID đến quá SLA vẫn bị tính trễ, ngay cả khi đã có mặt ở snapshot sau.
3. Ghi phiên bản/cutoff, tính lại tổng, theo dõi ảnh hưởng và công bố bản **CORRECTED** nếu hợp đồng báo cáo yêu cầu; không ghi đè lịch sử mà không audit.
4. **Không**; khi manifest chưa final, số lượng kỳ vọng có thể thay đổi, trạng thái nên là provisional/unknown.

## 16. Checklist trước khi công bố kết quả đối soát

- [ ] Đã xác định **nguồn chuẩn có thẩm quyền**, cách kiểm chứng và owner.
- [ ] Hai bên dùng **cùng grain, khóa nghiệp vụ, kỳ, trạng thái và snapshot/cutoff**.
- [ ] Mẫu số bắt nguồn từ **tập kỳ vọng**, không chỉ các bản ghi ghép được.
- [ ] Đã kiểm tra **NULL, khóa trùng, sai trạng thái, currency, đơn vị và scale** trước khi so tiền.
- [ ] Đã đối soát **thiếu/thừa theo khóa**, không chỉ `COUNT(*)`.
- [ ] Đã đối soát **số lượng logic**, tổng tiền theo currency, tổng lệch có dấu và tổng lệch tuyệt đối.
- [ ] Đã xác minh join **không làm nhân grain**, không dùng `SUM(DISTINCT amount)` để chữa fan-out.
- [ ] Các KPI có **metric contract**, công thức, component, điều kiện trạng thái, ngày và quy tắc hoàn tiền/phí.
- [ ] Có chính sách **tolerance, hard gate, SLI/SLO** và ngoại lệ có phê duyệt.
- [ ] Khi nguồn hoặc lịch đối soát chưa sẵn, có trạng thái **UNKNOWN / NOT_READY**, không gán PASS.
- [ ] Có quy trình xử lý **late arrival, replay, backfill, idempotency, correction version**.
- [ ] Có thể truy xuất **ID bị ảnh hưởng, mức chênh lệch, nguyên nhân và bằng chứng**.
- [ ] Kết quả được phân tích theo **nguồn, ngày, merchant, currency, đối tượng rủi ro cao**.
- [ ] Khi có chênh lệch, xác định ảnh hưởng nghiệp vụ trước khi kết luận **tổn thất thực tế**.

## Ghi nhớ

- **Chính xác không đồng nghĩa hợp lệ**: một giá trị đúng kiểu có thể sai so với thực tế, và hai bản sao cùng sai có thể đối soát khớp.
- **Đối soát từng khóa** phát hiện thiếu, thừa và lệch giao dịch; **đối soát tổng hợp** phát hiện chênh lệch nhanh; **đối soát KPI** kiểm tra công thức và ngữ nghĩa nghiệp vụ. Ba tầng hỗ trợ nhau, không thay thế nhau.
- **Tổng tiền và count có thể cùng bằng nhau nhưng dữ liệu vẫn sai**, do lỗi bù trừ, missing/extra hoặc join fan-out.
- Tiền phải được so theo **currency, đơn vị, scale, dấu, thời gian hiệu lực và chính sách làm tròn**; dùng `NUMERIC`/`BigDecimal` hoặc số nguyên đơn vị nhỏ nhất thay vì `float/double`.
- SQL/Java giúp phát hiện sai lệch, nhưng kiểm soát dữ liệu đáng tin còn cần **nguồn chuẩn, snapshot, lineage, xử lý lỗi, đối soát sau sửa và giám sát các chiều chất lượng khác**.
