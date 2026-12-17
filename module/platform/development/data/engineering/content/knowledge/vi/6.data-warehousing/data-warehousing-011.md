# Đối soát số liệu kho với hệ thống nguồn và báo cáo nghiệp vụ

Kho dữ liệu có thể chạy hết tác vụ, không có cột bắt buộc bị rỗng và vẫn trả số tiền khác hệ thống thanh toán. Ngược lại, hai báo cáo có tổng khác nhau chưa chắc một bên sai: chúng có thể dùng thời điểm chốt, trạng thái, ngày nghiệp vụ hoặc cách ghi nhận hoàn tiền khác nhau.

Đối soát là tạo bằng chứng giải thích sự tương ứng giữa dữ liệu nguồn, dữ liệu trong kho và con số người dùng đang sử dụng. Cần thống nhất phạm vi trước khi so; xác định khóa và grain; so cả tập bản ghi lẫn giá trị; sau đó phân loại chênh lệch, sửa đúng nguyên nhân và kiểm chứng lại. Đây là một phần vận hành warehouse hoặc lakehouse, không chỉ là một truy vấn kiểm tra tổng cuối ngày.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt đối soát tiếp nhận, đối soát biến đổi và đối soát báo cáo nghiệp vụ.
- Chốt cùng phạm vi, thời điểm dữ liệu, grain, đơn vị và định nghĩa trước khi so sánh.
- Dùng kiểm tra số lượng, tập khóa, giá trị từng bản ghi và tổng theo lát cắt để tìm chênh lệch.
- Nhận diện sai số bù nhau và những trường hợp tổng hoặc số dòng khớp nhưng dữ liệu vẫn sai.
- Thiết kế ngưỡng, trạng thái ngoại lệ và điều kiện công bố có thể giải thích.
- Gắn đối soát vào điều phối, dbt, Spark, lineage và quy trình xử lý sự cố DataOps.

## 2. Đối soát nhằm chứng minh điều gì?

### 2.1. Ba ranh giới cần kiểm tra

```mermaid
flowchart LR
    S[Hệ thống nguồn và bằng chứng chốt] --> A[Tiếp nhận và dữ liệu gốc]
    A --> T[Chuẩn hóa và mô hình kho]
    T --> B[Bảng phục vụ]
    B --> R[Báo cáo nghiệp vụ]
    S -. Đối soát tiếp nhận .-> A
    A -. Đối soát biến đổi .-> T
    T -. Đối soát đầu ra .-> R
```

| Ranh giới | Câu hỏi chính | Ví dụ lỗi |
|---|---|---|
| Nguồn → tiếp nhận | Có nhận đúng và đủ thay đổi trong phạm vi không? | Bỏ tệp, mất xóa, đọc lặp một khoảng CDC |
| Tiếp nhận → mô hình kho | Có áp dụng đúng phiên bản, khóa và quy tắc không? | Nhân dòng khi join, chọn sai trạng thái hiện tại |
| Kho → báo cáo | Người dùng có thấy đúng định nghĩa và phiên bản không? | Cache cũ, bộ lọc khác, dùng nhầm ngày hoặc measure |

Một kiểm tra tổng tại kho không tự xác định lỗi nằm ở ranh giới nào. Cần số đo và dấu vết ở các điểm chuyển giao để thu hẹp phạm vi điều tra.

### 2.2. Hệ thống nguồn có thẩm quyền trong phạm vi nào?

Nguồn thanh toán có thể có thẩm quyền về trạng thái thu tiền, nhưng không tự có thẩm quyền cho mọi chỉ tiêu kế toán hoặc phân loại khách. Một báo cáo nghiệp vụ có thể chứa điều chỉnh đã được xác nhận mà bảng giao dịch chưa biểu diễn trực tiếp.

Với từng dữ kiện, xác định nguồn tham chiếu và người chịu trách nhiệm. Nếu nguồn tự có lỗi, việc kho sao chép giống hoàn toàn chỉ chứng minh độ trung thực với nguồn, chưa chứng minh đúng thực tế. Cần tách chênh lệch do pipeline khỏi vấn đề chất lượng ở nguồn và vấn đề định nghĩa.

Không mặc định báo cáo cũ luôn đúng chỉ vì nó đã được sử dụng lâu. Cũng không mặc định mô hình mới đúng chỉ vì công thức được viết bằng SQL rõ ràng.

## 3. Chốt hợp đồng đối soát trước khi chạy truy vấn

Một hợp đồng cần nêu:

| Mục | Nội dung phải thống nhất |
|---|---|
| Đầu ra và mục đích | Đối soát dữ liệu chi tiết, một chỉ tiêu hay cả báo cáo? |
| Grain | Một giao dịch, phiên bản, dòng hàng, sự kiện hay ngày tổng hợp? |
| Khóa và namespace | Khóa duy nhất trong nguồn nào, có cần ánh xạ không? |
| Phạm vi nghiệp vụ | Loại giao dịch, trạng thái, nguồn, đơn vị tổ chức và ngoại lệ |
| Kỳ | Vai trò ngày, múi giờ và ranh giới đầu/cuối kỳ |
| Thời điểm chốt | Snapshot, vị trí nguồn, manifest hoặc phiên bản đầu vào nào? |
| Giá trị | Đơn vị, tiền tệ, dấu, làm tròn và cách tính |
| Thay đổi | Cập nhật, xóa, hoàn, đảo, sự kiện muộn và sửa lịch sử |
| Bằng chứng | Tập khóa nguồn, bảng đối chiếu, tổng kiểm soát hoặc tài liệu được xác nhận |
| Điều kiện đạt | Không chênh lệch hay ngưỡng cụ thể, phạm vi và lý do |
| Hành động | Chặn công bố, công bố tạm, xử lý ngoại lệ hoặc điều chỉnh |

Nếu hợp đồng chưa rõ, một chênh lệch có thể chỉ phản ánh hai câu hỏi khác nhau. Tính số nhanh hơn không giải quyết được việc chưa thống nhất chỉ tiêu.

### 3.1. Tách ngày nghiệp vụ và mốc dữ liệu được biết

Hai điều kiện thường cùng cần có:

```text
Giao dịch thuộc kỳ nghiệp vụ nào?
Thông tin về giao dịch đã nằm trong phiên bản dữ liệu được chốt chưa?
```

Một khoản hoàn thuộc ngày 04/05 nhưng đến kho ngày 06/05 vẫn thuộc kỳ nghiệp vụ 04/05. Nếu đối soát phiên bản tại 05/05, cần biết nguồn lúc đó đã công bố khoản hoàn hay chưa và kho có đủ thời gian theo cam kết để nhận nó chưa.

Không dùng ngày tiếp nhận làm thay ngày nghiệp vụ để hai số khớp. Cách đó thay đổi ý nghĩa đầu ra và có thể chuyển chênh lệch sang kỳ khác.

## 4. Tạo đầu vào so sánh ổn định

### 4.1. Đừng so một nguồn đang đổi với một kho ở thời điểm khác

Nếu đọc nguồn lúc 08:00, kho lúc 08:20 rồi nguồn có thêm hoàn tiền ở giữa, chênh lệch không còn dễ diễn giải. Cần một phương pháp tạo phạm vi so ổn định, chẳng hạn:

- Snapshot hoặc cơ chế đọc tại một phiên bản được nguồn hỗ trợ.
- Một manifest đã chốt và các tệp tương ứng.
- Một khoảng vị trí thay đổi đã xác định, kèm trạng thái áp dụng ở đích.
- Bản trích xuất đối soát được lưu bền vững cùng metadata.

Không phải mọi nguồn đều hỗ trợ time travel hoặc snapshot nhất quán qua nhiều bảng. Khi không có, cần mô tả giới hạn và chọn quy trình phù hợp, ví dụ xuất bộ dữ liệu đối soát do nguồn chịu trách nhiệm công bố.

### 4.2. Hạn chế tác động lên hệ thống giao dịch

Đối soát có thể cần đọc nhiều dữ liệu. Phải biết đường đọc được phép, tải, lịch và mức cô lập phù hợp. Có thể dùng bản xuất, replica hoặc cơ chế của nguồn, nhưng cũng phải biết độ trễ và tính nhất quán của chúng.

Một replica trễ không tự là bằng chứng nguồn đã thiếu giao dịch. Một truy vấn quét toàn bộ bảng vào giờ cao điểm cũng có thể ảnh hưởng nghiệp vụ dù chỉ là thao tác đọc.

### 4.3. Lưu phiên bản của mẫu số

Manifest hoặc tổng kiểm soát có thể được sửa sau khi phát hiện lỗi nguồn. Nếu không lưu phiên bản, phép đo hôm nay có thể khác hôm qua mà không biết vì sao.

Bằng chứng nên có định danh phạm vi, thời điểm, nguồn phát hành và phiên bản. Việc cập nhật căn cứ đối soát cần tạo một lần đánh giá mới, không âm thầm ghi đè lịch sử vi phạm cũ.

## 5. Thứ tự đối soát từ phạm vi lớn đến bản ghi

Một đường kiểm tra hữu ích:

```text
Cùng hợp đồng và mốc dữ liệu
→ schema, đơn vị, kiểu và phạm vi
→ khóa bắt buộc và tính duy nhất
→ số dòng, số khóa distinct
→ tập khóa thiếu/thừa
→ giá trị theo từng khóa
→ tổng theo nguồn/kỳ/nhóm và toàn kỳ
→ báo cáo, phiên bản công bố và quyền truy cập
```

Có thể tính một số tổng kiểm soát song song để phát hiện sớm, nhưng không bỏ qua kiểm tra khóa. Full outer join hai bảng đều có khóa lặp có thể tự tạo nhiều-nhiều, làm chính truy vấn đối soát bị nhân dòng.

### 5.1. Đếm dòng khác đếm đối tượng

Nguồn có bốn thanh toán, đích cũng có bốn dòng. Đích vẫn có thể thiếu một thanh toán và chứa một thanh toán khác hai lần.

Nên so cả:

- Số dòng tại grain mong muốn.
- Số khóa distinct.
- Số khóa thiếu và số khóa thừa.
- Phân bố số dòng trên mỗi khóa.

Nếu đầu vào là nhật ký phiên bản, phải dựng tập đối tượng đúng theo hợp đồng trước. Đếm mọi phiên bản rồi so với bảng trạng thái hiện tại là so hai grain khác nhau.

### 5.2. Tổng khớp không chứng minh giá trị khớp

Một giao dịch tăng 100000 và giao dịch khác giảm 100000 sẽ giữ tổng toàn kỳ. Hai khoản hoàn gắn nhầm sản phẩm có thể giữ tổng hoàn nhưng sai doanh thu theo sản phẩm.

Ngoài chênh lệch có dấu, có thể dùng tổng chênh lệch tuyệt đối trên những giá trị đã ghép đúng khóa để phát hiện bù nhau. Cần tách khóa thiếu/thừa và khóa trùng khỏi phép đo giá trị; không để chúng bị che trong một số tổng duy nhất.

## 6. Tình huống xuyên suốt: thanh toán và hoàn tiền

Tất cả dữ kiện trong phần này là giả định học tập. Tiền dùng **VND nguyên**, không có tỷ giá, phí hoặc thuế. Ngày nghiệp vụ theo **Asia/Ho_Chi_Minh**. Phạm vi là từ **01/05/2026 đến hết 04/05/2026**, được biểu diễn bằng khoảng ngày `[2026-05-01, 2026-05-05)`.

### 6.1. Mốc dữ liệu và hợp đồng

Nguồn cung cấp một bộ đối soát đã chốt tại **08:00 ngày 05/05/2026**, gồm trạng thái thanh toán hiện hành tại mốc đó và các khoản hoàn thành công trong phạm vi. Kho phải được đối chiếu với chính bộ này, không phải trạng thái nguồn thay đổi sau đó.

Quy tắc:

- Grain thanh toán là một `payment_id` trong nguồn SHOP_A, ở phiên bản hiện hành đã chọn.
- Chỉ `SUCCEEDED` được tính là thu thành công.
- Grain hoàn là một `refund_id` trong nguồn SHOP_A.
- Tiền thu ghi theo `paid_date`; tiền hoàn theo `refund_date`.
- Thu và hoàn được lưu dương ở hai tập chi tiết; chỉ mang dấu âm khi tính hoạt động có dấu.
- Chỉ tiêu đối soát là tiền thu trừ tiền hoàn trong phạm vi, không tự đồng nghĩa doanh thu kế toán hoặc lợi nhuận.
- Bộ chuẩn không có đảo giao dịch, cập nhật sau mốc chốt hay nhiều phiên bản hoàn.

### 6.2. Thanh toán trong bộ nguồn đã chốt

| payment_id | status | paid_date | amount_vnd |
|---|---|---|---:|
| P1 | SUCCEEDED | 2026-05-01 | 100000 |
| P2 | SUCCEEDED | 2026-05-01 | 200000 |
| P3 | SUCCEEDED | 2026-05-02 | 150000 |
| P4 | FAILED | 2026-05-02 | 90000 |
| P5 | SUCCEEDED | 2026-05-02 | 0 |
| P6 | PENDING | NULL | 70000 |

Sau lọc đúng hợp đồng, có bốn thanh toán P1/P2/P3/P5, tiền thu **450000**. P5 có số tiền 0 hợp lệ trong tình huống, vẫn được đếm là một thanh toán thành công. Không lọc `amount_vnd > 0` thay cho trạng thái.

### 6.3. Hoàn tiền trong bộ nguồn

| refund_id | payment_id | refund_date | refund_amount_vnd |
|---|---|---|---:|
| R1 | P1 | 2026-05-03 | 20000 |
| R2 | P1 | 2026-05-04 | 30000 |
| R3 | P3 | 2026-05-04 | 10000 |

Có ba khoản hoàn, tổng **60000**. P1 có hai khoản hoàn khác ID, không phải hai bản sao.

Kết quả theo ngày hoạt động:

| Ngày | Thu | Hoàn | Thu trừ hoàn |
|---|---:|---:|---:|
| 01/05 | 300000 | 0 | 300000 |
| 02/05 | 150000 | 0 | 150000 |
| 03/05 | 0 | 20000 | -20000 |
| 04/05 | 0 | 40000 | -40000 |
| Tổng | 450000 | 60000 | 390000 |

### 6.4. Kho đang có lỗi

Tập thanh toán được kho công bố có:

```text
P1: 100000, ngày 01/05
P2: 200000, ngày 01/05
P2: 200000, ngày 01/05 — bị ghi lặp
P5: 0, ngày 02/05
```

P3 chưa có. Tập hoàn chỉ có R1 và R2; thiếu R3.

| Chỉ số | Nguồn đúng phạm vi | Kho lỗi | Kho trừ nguồn |
|---|---:|---:|---:|
| Dòng thanh toán thành công | 4 | 4 | 0 |
| Khóa thanh toán distinct | 4 | 3 | -1 |
| Tiền thu | 450000 | 500000 | 50000 |
| Khoản hoàn | 3 | 2 | -1 |
| Tiền hoàn | 60000 | 50000 | -10000 |
| Thu trừ hoàn | 390000 | 450000 | 60000 |

Số dòng thanh toán khớp nhưng dữ liệu sai. Chênh lệch tiền thu 50000 là kết quả bù giữa P2 bị cộng thêm 200000 và P3 thiếu 150000. Hoàn thiếu 10000 lại làm chỉ tiêu sau hoàn cao thêm 10000, nên chênh lệch cuối là 60000.

Chỉ sửa tổng cuối từ 450000 xuống 390000 không khắc phục khóa trùng, giao dịch thiếu hay phân bổ theo ngày. Phải sửa dữ liệu và logic gây ra chênh lệch.

## 7. SQL đối soát thanh toán theo khóa

Các ví dụ dùng cú pháp gần PostgreSQL. Khi chuyển sang Spark SQL hoặc engine khác, cần kiểm tra kiểu, phép so sánh `NULL` và khả năng full outer join tương ứng.

Giả sử hai view đầu vào đã được tạo theo hợp đồng:

```text
source_payments_expected
- source_system, payment_id, paid_date, amount_vnd
- chỉ thanh toán thành công đúng phạm vi và mốc chốt
- một dòng mỗi khóa; đã kiểm tra khóa, ngày và tiền không thiếu

warehouse_payments_actual
- source_system, payment_id, paid_date, amount_vnd
- tập thanh toán mà kho thực sự đang tính cho cùng phạm vi
- chưa giả định khóa duy nhất; phải kiểm tra
```

Không xây `source_payments_expected` bằng cách tùy tiện lấy mọi dòng thành công trong nhật ký phiên bản. Phải áp dụng quy tắc chọn phiên bản hiện hành trước nếu nguồn có cập nhật.

### 7.1. Phát hiện khóa lặp trước khi ghép

```sql
SELECT
    source_system,
    payment_id,
    COUNT(*) AS actual_row_count
FROM warehouse_payments_actual
GROUP BY source_system, payment_id
HAVING COUNT(*) > 1;
```

Bộ lỗi trả P2 với số dòng 2. Cần kiểm tra khóa thiếu riêng; namespace và payment_id đều bắt buộc trong hợp đồng bài.

### 7.2. Gom theo khóa để chẩn đoán, không dùng làm cách sửa

```sql
WITH expected_by_key AS (
    SELECT
        source_system,
        payment_id,
        COUNT(*) AS expected_row_count,
        SUM(amount_vnd) AS expected_amount_vnd,
        MIN(paid_date) AS expected_min_date,
        MAX(paid_date) AS expected_max_date
    FROM source_payments_expected
    GROUP BY source_system, payment_id
),
actual_by_key AS (
    SELECT
        source_system,
        payment_id,
        COUNT(*) AS actual_row_count,
        SUM(amount_vnd) AS actual_amount_vnd,
        MIN(paid_date) AS actual_min_date,
        MAX(paid_date) AS actual_max_date
    FROM warehouse_payments_actual
    GROUP BY source_system, payment_id
)
SELECT
    COALESCE(e.source_system, a.source_system) AS source_system,
    COALESCE(e.payment_id, a.payment_id) AS payment_id,
    e.expected_row_count,
    a.actual_row_count,
    e.expected_amount_vnd,
    a.actual_amount_vnd,
    e.expected_min_date,
    e.expected_max_date,
    a.actual_min_date,
    a.actual_max_date,
    CASE
        WHEN e.payment_id IS NULL THEN 'UNEXPECTED_KEY'
        WHEN a.payment_id IS NULL THEN 'MISSING_KEY'
        WHEN e.expected_row_count <> 1 THEN 'EXPECTED_KEY_CONFLICT'
        WHEN a.actual_row_count <> 1 THEN 'ACTUAL_KEY_CONFLICT'
        WHEN e.expected_amount_vnd IS DISTINCT FROM a.actual_amount_vnd
          OR e.expected_min_date IS DISTINCT FROM a.actual_min_date
        THEN 'VALUE_MISMATCH'
        ELSE 'MATCH'
    END AS reconciliation_status
FROM expected_by_key AS e
FULL OUTER JOIN actual_by_key AS a
    ON a.source_system = e.source_system
   AND a.payment_id = e.payment_id
ORDER BY source_system, payment_id;
```

`IS DISTINCT FROM` là phép so sánh có xử lý SQL `NULL` của PostgreSQL. Với Spark SQL có thể cần biểu thức như `NOT (left_value <=> right_value)` trong các điều kiện tương ứng. Không thay cú pháp mà bỏ qua kiểu và ý nghĩa `NULL`.

Gom theo khóa trước join tránh chính phép đối chiếu tạo nhiều-nhiều. Việc giữ count và min/max ngày giúp không che phần trùng. Tổng theo khóa của P2 là 400000, trạng thái `ACTUAL_KEY_CONFLICT`; P3 là `MISSING_KEY`.

Thứ tự CASE ưu tiên một loại lỗi chính. Bảng chẩn đoán vẫn giữ dữ liệu để thấy một khóa có thể sai nhiều điều cùng lúc. Trong triển khai, có thể lưu nhiều cờ lỗi hoặc bảng lỗi chi tiết thay vì ép mọi vấn đề vào một nhãn.

Không dùng kết quả `SUM` này để biến P2 thành “một thanh toán 400000”. Đây là phép chẩn đoán; mô hình nghiệp vụ cần một bản ghi đúng có giá trị 200000.

### 7.3. Không dùng DISTINCT trên giá trị tiền

`SUM(DISTINCT amount_vnd)` bỏ trùng theo giá trị, không theo danh tính thanh toán. Hai thanh toán khác ID cùng 100000 đều cần được tính. Cần sửa cơ chế chọn phiên bản/loại gửi lại/ghi đích theo khóa đúng, rồi tính tổng từ dữ liệu đã đạt grain.

## 8. Đối soát hoàn và tránh nhân tiền thu

Thực hiện đối chiếu khóa và giá trị cho refund_id tương tự payment_id. Kiểm tra thêm khoản hoàn trỏ đúng thanh toán theo phạm vi đã xác định.

Không nối payment trực tiếp với nhiều refund rồi cộng amount thanh toán trên tập nối: P1 sẽ xuất hiện hai lần vì có R1/R2. Khi cần số sau hoàn theo thanh toán, tổng hợp hoàn về payment trước khi nối:

```sql
WITH refund_by_payment AS (
    SELECT
        source_system,
        payment_id,
        SUM(refund_amount_vnd) AS refund_amount_vnd
    FROM refunds_in_reconciliation_scope
    GROUP BY source_system, payment_id
)
SELECT
    p.source_system,
    p.payment_id,
    p.amount_vnd,
    COALESCE(r.refund_amount_vnd, 0) AS refund_amount_vnd,
    p.amount_vnd - COALESCE(r.refund_amount_vnd, 0) AS amount_after_refunds_vnd
FROM payments_in_reconciliation_scope AS p
LEFT JOIN refund_by_payment AS r
    ON r.source_system = p.source_system
   AND r.payment_id = p.payment_id;
```

Truy vấn giả định payment đã duy nhất và nguồn hoàn đã đầy đủ trong phạm vi nên không có hoàn trong phạm vi có thể hiểu là 0. Nếu nguồn hoàn chưa đủ, phải giữ trạng thái chưa đủ thay vì công bố con số như đã chốt.

Phép nối còn có giới hạn phạm vi: hoàn trong kỳ có thể thuộc thanh toán ngoài kỳ. Trong bộ chuẩn mọi khoản đều liên quan thanh toán trong kỳ, nhưng không được mặc định điều đó cho dữ liệu thật. Đối soát hoạt động theo ngày hoàn phải giữ cả những hoàn hợp lệ của thanh toán cũ, theo hợp đồng.

## 9. Đối soát báo cáo nghiệp vụ bằng bảng giải thích chênh lệch

### 9.1. Hỏi báo cáo đang biểu diễn phiên bản nào

Một báo cáo hiển thị 430000 trong khi bộ nguồn đã chốt ở trên cho 390000. Trước khi kết luận báo cáo sai, kiểm tra:

- Phiên bản dữ liệu hoặc thời điểm làm mới.
- Bộ lọc thời gian, trạng thái, nguồn và tổ chức.
- Tiền tệ, đơn vị hiển thị và làm tròn.
- Ngày giao dịch, ngày thanh toán hay ngày hoàn được dùng.
- Công thức và các điều chỉnh được phép.
- Quyền của người xem có làm giảm phạm vi dữ liệu không?
- Báo cáo có cache hoặc mô hình tính riêng không?

Giả sử điều tra xác nhận báo cáo 430000 dùng dữ liệu chốt **trước đầu ngày 04/05**, nên có đủ tiền thu 450000 nhưng mới trừ R1 là 20000. R2/R3 phát sinh ngày 04/05 chưa thuộc phiên bản đó.

### 9.2. Bảng bridge minh họa

| Bước giải thích | Thay đổi, VND | Giá trị sau bước |
|---|---:|---:|
| Báo cáo ở phiên bản cũ | Không áp dụng | 430000 |
| Bổ sung R2 đúng phạm vi mới | -30000 | 400000 |
| Bổ sung R3 đúng phạm vi mới | -10000 | 390000 |
| Bộ nguồn đã chốt mới | 0 chênh lệch còn lại | 390000 |

Bảng bridge giải thích một khác biệt do thời điểm dữ liệu, không chứng minh báo cáo 430000 đáp ứng yêu cầu hiện tại. Nếu người dùng yêu cầu phiên bản đến 08:00 ngày 05/05, báo cáo cũ chưa đạt độ mới và phải được cập nhật.

Cũng không được dùng bridge hợp lý trên giấy để bỏ qua lỗi kho đang có 450000. Kho vẫn cần sửa P2, nạp P3/R3 và kiểm chứng đầu ra. Một khác biệt có lời giải thích không làm mọi khác biệt khác tự hợp lệ.

### 9.3. Điều chỉnh ngoài nguồn phải có dấu vết riêng

Nếu nghiệp vụ có bút toán hoặc điều chỉnh được phê duyệt ngoài tập giao dịch, nên mô hình hóa nguồn, phạm vi, thời điểm hiệu lực, người chịu trách nhiệm và phiên bản phù hợp. Không sửa trực tiếp số tổng kho chỉ để khớp bảng tính.

Khi đó bridge có thể gồm những điều chỉnh thật được truy vết. Không đặt một dòng “khác biệt khác” bằng đúng số còn thiếu rồi coi đã đối soát xong.

## 10. Ngưỡng, độ chính xác và điều kiện đạt

### 10.1. Không dùng một ngưỡng cho mọi loại lỗi

| Loại kiểm tra | Ví dụ điều kiện |
|---|---|
| Khóa trùng ở grain hiện hành | Không có trong phạm vi bắt buộc duy nhất |
| Khóa nguồn thiếu ở kho | Không có sau khi nguồn đã chốt và hạn tiếp nhận đã qua, trừ ngoại lệ cụ thể |
| Tiền VND nguyên của bộ bài | Khớp chính xác theo khóa và tổng |
| Số tính có làm tròn được chấp nhận | Ngưỡng và thời điểm làm tròn theo chỉ tiêu |
| Chênh lệch tạm do dữ liệu muộn | Được đo, giới hạn theo hợp đồng và không gắn nhãn chốt |
| Thuộc tính ngoài phạm vi | Không tuyên bố đã kiểm chứng chỉ vì không có trong phép đo |

Một ngưỡng tổng 1% có thể bỏ qua hàng nghìn giao dịch bị mất hoặc một nguồn nhỏ mất toàn bộ. Cần giới hạn theo khóa, nguồn, lát cắt và mức độ quan trọng khi cần.

### 10.2. Ghi rõ mẫu số và trường hợp bằng 0

Một tỷ lệ chênh lệch có thể dùng:

```text
Tỷ lệ chênh lệch tổng tuyệt đối
    = ABS(tổng kho - tổng nguồn) / ABS(tổng nguồn)
```

Nếu tổng nguồn bằng 0, tỷ lệ này không xác định theo công thức. Cần quy tắc riêng, không tự chia cho 1 để tạo một con số thuận tiện. Nếu nguồn có cả số âm/dương bù nhau, mẫu số tổng có thể rất nhỏ và tỷ lệ không phản ánh tốt mức ảnh hưởng.

Chỉ số tỷ lệ cần được xem cùng chênh lệch tuyệt đối, số khóa ảnh hưởng và phân bố. Với bộ bài, chênh lệch cuối 60000 trên nguồn 390000 khoảng 15,38%, nhưng con số đó không thay thế ba nguyên nhân ở P2/P3/R3.

### 10.3. Ngoại lệ cần là dữ kiện có quản lý

Một ngoại lệ nên có mã, lý do, phạm vi, thời hạn, chủ sở hữu và hành động tiếp theo. Ví dụ, nguồn đối tác xác nhận một tệp chưa thể cung cấp, nên báo cáo chỉ được công bố tạm và hiển thị phần thiếu theo thỏa thuận.

Không giảm mẫu số xuống số đã nhận để đạt 100%. Không nới ngưỡng tự động mỗi khi thất bại. Khi yêu cầu thay đổi, lưu phiên bản và đánh giá tác động; giữ nguyên bằng chứng của các lần vi phạm theo hợp đồng cũ.

## 11. Phân loại chênh lệch để sửa đúng chỗ

| Nhóm nguyên nhân | Dấu hiệu gợi ý | Hướng điều tra |
|---|---|---|
| Phạm vi/thời điểm | Chênh gần thời điểm chốt, khác ngày làm mới | Snapshot, watermark/vị trí nguồn, cache và lịch công bố |
| Tiếp nhận thiếu/lặp | Thiếu một dải khóa, tệp hoặc lặp cả lô | Manifest, checkpoint, retry, nguồn phát lại |
| Phiên bản/trạng thái | Có giao dịch cũ nhưng thiếu cập nhật mới | Quy tắc chọn hiện hành, thứ tự, CDC và bản cũ đến sau |
| Grain/join | Số dòng tăng sau nối, tổng đổi theo số bản ghi con | Cardinality, khóa và tổng hợp đúng cấp độ |
| Kiểu/đơn vị | Sai theo hệ số, cắt phần thập phân, giá trị NULL sau cast | Kiểu nguồn/đích, đơn vị, tiền tệ, parser và làm tròn |
| Thời gian | Tổng toàn kỳ khớp nhưng lệch theo ngày | Múi giờ, vai trò ngày, khoảng lọc và dữ liệu muộn |
| Dimension/ánh xạ | Tổng đúng nhưng sai sản phẩm hoặc khu vực | Danh tính tích hợp, phiên bản lịch sử, khoảng hiệu lực |
| Định nghĩa báo cáo | Số khác theo trạng thái hoặc loại giao dịch | Hợp đồng, bộ lọc và điều chỉnh nghiệp vụ |
| Chất lượng nguồn | Kho khớp nguồn nhưng không khớp chứng từ đúng | Người sở hữu nguồn và căn cứ tham chiếu độc lập |

Đây là các giả thuyết, không phải cách suy ra chắc chắn nguyên nhân chỉ từ một biểu hiện. Dùng lineage và phép đo ở từng ranh giới để xác nhận.

## 12. Sửa và đối soát lại có kiểm soát

Với bộ lỗi của bài, các hành động cần hướng tới:

1. Sửa logic ghi hoặc xử lý gửi lại khiến P2 bị lặp, giữ đúng một thanh toán P2 là 200000.
2. Xác định vì sao P3 thiếu, tiếp nhận hoặc xử lý lại đúng bản ghi 150000.
3. Bổ sung R3 là 10000, đồng thời sửa nguyên nhân bỏ sót nếu có.
4. Tính lại các kỳ/bảng bị ảnh hưởng: thu ngày 01/05 và 02/05, hoàn ngày 04/05, tổng theo phạm vi và các đầu ra phụ thuộc.
5. Chạy lại đối soát khóa, giá trị, tổng và báo cáo.
6. Công bố phiên bản sau sửa theo điều kiện và lưu bằng chứng.

Không sửa trực tiếp số tổng thành 390000 rồi giữ nguyên dữ liệu chi tiết. Không dùng `DISTINCT` tùy ý nếu chưa biết hai dòng P2 là gửi lại hay hai sự kiện hợp lệ bị dùng sai khóa.

### 12.1. Chạy lại phải giữ kết quả ổn định

Sau sửa, chạy lại cùng phạm vi phải vẫn có bốn payment thành công, ba refund, tiền thu 450000, tiền hoàn 60000 và chỉ tiêu cuối 390000.

Cần biết lần ghi đã commit gì và checkpoint nằm ở đâu. Nếu nguồn đã bị vượt qua ở checkpoint nhưng biến đổi chưa hoàn tất, có thể cần xây lại từ lớp tiếp nhận đã giữ hoặc phạm vi nguồn thích hợp. Chỉ đọc dữ liệu mới sau checkpoint không tự sửa phần cũ bị thiếu.

### 12.2. Công bố sau sửa cần bảo vệ người dùng

Nếu chi tiết mới và bảng tổng hợp cũ cùng được đọc, sản phẩm có thể không nhất quán. Dùng cơ chế công bố phù hợp để người dùng nhận phiên bản đã kiểm tra, hoặc hiển thị trạng thái tạm rõ theo hợp đồng.

Ghi kỳ, lý do và thời điểm điều chỉnh khi yêu cầu sử dụng cần giải thích sự thay đổi. Không để người dùng phải tự đoán vì sao số hôm qua vừa khác số hôm nay.

## 13. Đưa đối soát vào vận hành nền tảng

### 13.1. Lưu kết quả đối soát như dữ liệu vận hành

Một cấu trúc tham khảo:

```text
reconciliation_run_id
product/dataset và check_id
source_snapshot_or_manifest_version
warehouse_input_or_product_version
business_scope và data_cutoff
expected_count, actual_count
missing_key_count, unexpected_key_count, duplicate_key_count
expected_amount, actual_amount, difference và đơn vị
status, started_at, completed_at
exception_id nếu có
code_version và owner
```

Chỉ ghi các trường áp dụng với phép kiểm tra tương ứng. Bảng chi tiết chênh lệch có thể lưu khóa và mã lỗi, nhưng không cần sao chép mọi trường nhạy cảm vào log chung.

### 13.2. Điều phối theo phạm vi dữ liệu

Đối soát cần chờ đúng snapshot/manifest và phiên bản đầu ra. “Job nguồn thành công” không đủ nếu job đó thuộc ngày khác hoặc chỉ một trong nhiều nguồn.

Các kiểm tra quan trọng nên gắn với điều kiện công bố. Cảnh báo cần có chủ sở hữu và cách phản ứng; chỉ gửi một thông báo rồi tiếp tục công bố số chốt có thể không đáp ứng yêu cầu.

Không phải chênh lệch nào cũng cần dừng mọi sản phẩm. Phạm vi chặn phải theo các phụ thuộc và hậu quả của đầu ra bị ảnh hưởng.

### 13.3. dbt tổ chức kiểm tra mô hình

Trên nền tảng được hỗ trợ, dbt có thể tổ chức dimension/fact/tổng hợp và các truy vấn kiểm tra khóa, quan hệ hoặc đối soát nghiệp vụ. Phép kiểm tra so nguồn cần có dữ liệu nguồn tham chiếu đúng phạm vi và phiên bản, không tự xuất hiện từ đồ thị mô hình.

Với incremental, kiểm chứng cả dữ liệu đến muộn, bản sửa và retry. Full refresh đúng chưa chứng minh cách cập nhật từng phần sẽ giữ cùng kết quả.

### 13.4. Spark hỗ trợ đối soát lớn nhưng vẫn cần thiết kế khóa

Có thể đối soát theo phân vùng và đi sâu vùng chênh lệch, hoặc join chi tiết khi tài nguyên phù hợp. Theo dõi skew, shuffle, kích thước và số dòng; khóa trùng có thể làm truy vấn đối soát phình lớn.

Hash hoặc checksum có thể hỗ trợ phát hiện khác biệt với cách chuẩn hóa rõ, nhưng không tự chứng minh danh tính, ý nghĩa hay mọi giá trị đều đúng. Cần xem kiểu, NULL, thứ tự khi liên quan, thuật toán và giới hạn bằng chứng. Khi đã phát hiện chênh, cần đường truy tới bản ghi cụ thể.

### 13.5. Lakehouse cần dữ liệu và metadata đúng phiên bản

Dùng snapshot/giao thức bảng được hỗ trợ để tạo tập so ổn định, kiểm tra tương thích nếu nhiều engine đọc/ghi. Một thư mục tệp không tự cho biết phiên bản bảng nào là đầu ra đã công bố.

Giữ dữ liệu chi tiết và metadata đủ cho backfill theo chính sách. Sau yêu cầu xóa hoặc giới hạn sử dụng, đối soát/khôi phục không được tự đưa dữ liệu bị loại trở lại từ bản cũ.

### 13.6. DataOps giữ thay đổi có thể giải thích

Quản lý phiên bản hợp đồng, code, cấu hình thời gian, tham chiếu và ngưỡng. Lưu những phép kiểm tra có khả năng phát hiện rủi ro thật, chọn phạm vi chạy lại theo ảnh hưởng của thay đổi.

Sau sự cố, bổ sung một ca có thể phát hiện nguyên nhân đã xảy ra nếu nó chưa được bao phủ. Không chỉ thêm một kiểm tra tổng khác khi lỗi gốc là phiên bản sai hoặc khóa thiếu.

## 14. Bộ tình huống nghiệm thu đối soát

| Ca độc lập | Bằng chứng cần có |
|---|---|
| Thiếu một khóa, lặp một khóa khác | Đếm dòng có thể khớp nhưng tập khóa/count theo khóa phát hiện |
| Hai giá trị sai bù nhau | So từng khóa hoặc tổng chênh tuyệt đối phát hiện |
| Báo cáo dùng snapshot cũ | Metadata và bridge giải thích, kiểm tra độ mới vẫn ghi nhận đúng |
| Hoàn của thanh toán kỳ trước | Không mất khoản hoàn hợp lệ do lọc/join sai phạm vi |
| Sai ngày nghiệp vụ | Tổng theo ngày và ca sát ranh giới thời gian phát hiện |
| Nhiều khoản hoàn cho một payment | Tiền thu không bị nhân khi nối |
| Retry sau ghi một phần | Không nhân hoặc bỏ mất giao dịch |
| Đổi định nghĩa/ngưỡng | Phiên bản mới và ảnh hưởng được lưu, không sửa lịch sử đo âm thầm |
| Một nguồn không gửi gì | Tập kỳ vọng/manifest phát hiện, không chỉ đo phần đã đến |
| Quyền người xem khác nhau | Phạm vi báo cáo được giải thích, không so hai tập bị lọc khác nhau như cùng tập |

Dùng dữ liệu và môi trường kiểm thử có phạm vi rõ. Không cộng các ca lỗi riêng vào bộ chuẩn 390000 rồi tiếp tục dùng kết quả đó như kỳ vọng chung.

## 15. Bài tập tự kiểm tra

### Bài 1: Cùng số dòng có đủ không?

Nguồn có P1/P2/P3/P5. Kho có P1/P2/P2/P5. Cả hai đều bốn dòng.

Nêu những phép kiểm tra nào cần có trước khi kết luận đủ dữ liệu. Trong bộ bài, chênh tiền thu được tạo bởi những thành phần nào?

### Bài 2: Giải thích chênh lệch cuối

Nguồn có tiền thu 450000, hoàn 60000. Kho có tiền thu 500000, hoàn 50000.

Tính chỉ tiêu thu trừ hoàn ở mỗi bên và chênh kho trừ nguồn. Vì sao chênh tiền hoàn âm lại làm chỉ tiêu cuối của kho tăng thêm?

### Bài 3: Báo cáo cũ và kho lỗi

Báo cáo nghiệp vụ là 430000 ở phiên bản trước đầu ngày 04/05; bộ nguồn mới là 390000 vì thêm R2/R3. Kho hiện có lỗi nên là 450000.

Có thể dùng giải thích “báo cáo khác thời điểm” để chấp nhận luôn kho không? Hãy tách vấn đề độ mới báo cáo với lỗi dữ liệu kho và nêu bằng chứng cần có.

### Bài 4: Sai số bù nhau

Trong một ca độc lập, payment A tăng sai 10000, payment B giảm sai 10000, mọi khóa đều có đủ và không trùng.

Kiểm tra tổng toàn kỳ có phát hiện không? Cần so ở cấp nào và chỉ số chênh lệch nào giúp tránh triệt tiêu hai lỗi?

### Bài 5: Ngưỡng và nguồn bằng 0

Một phép kiểm tra chỉ dùng tỷ lệ chênh tổng, lấy tổng nguồn làm mẫu số. Nguồn kỳ này bằng 0, kho bằng 50000.

Có được tự đổi mẫu số thành 1 rồi so với ngưỡng cũ không? Cần làm rõ quy tắc gì và giữ những số đo nào?

### Bài 6: Phục hồi sau bỏ sót

Checkpoint tiếp nhận đã đi qua R3, nhưng R3 chưa có trong fact do biến đổi lỗi. Pipeline lần sau chỉ đọc dữ liệu nguồn mới.

Vì sao chờ lần chạy sau chưa chắc sửa được? Cần xác định đầu vào, phạm vi xử lý lại và các đầu ra nào trước khi công bố lại?

## 16. Gợi ý tự đối chiếu

**Bài 1:** Kiểm tra khóa bắt buộc, count theo khóa, số distinct, tập thiếu/thừa và giá trị theo khóa. P2 lặp cộng thêm 200000, P3 thiếu làm giảm 150000, nên tiền thu kho cao hơn 50000. Đếm bốn dòng không phát hiện hai loại lỗi bù số lượng.

**Bài 2:** Nguồn là 390000, kho là 450000; chênh 60000. Chênh tiền thu +50000 và chênh tiền hoàn -10000 đi vào công thức `chênh thu - chênh hoàn = 50000 - (-10000)`. Hoàn bị thiếu làm phần bị trừ nhỏ đi, nên kết quả cuối tăng sai thêm 10000.

**Bài 3:** Không. Báo cáo cũ có thể giải thích bằng `430000 - 30000 - 10000 = 390000`, với metadata thời điểm và các khoản hoàn tương ứng. Nếu yêu cầu phiên bản mới, báo cáo còn vấn đề độ mới. Kho vẫn phải giải quyết P2 lặp, P3 thiếu và R3 thiếu, rồi đối soát đúng cùng bộ nguồn. Một bridge cho báo cáo không xác nhận tính đúng của kho.

**Bài 4:** Tổng có dấu không phát hiện vì hai sai lệch triệt tiêu. So giá trị theo khóa sẽ phát hiện hai payment. Tổng chênh lệch tuyệt đối trong tập được ghép đúng là 20000; cũng cần giữ số khóa sai. Kiểm tra khóa và grain trước join để phép đối chiếu không tự nhân dòng.

**Bài 5:** Không tự đổi công thức vì làm thay ý nghĩa và đơn vị của tỷ lệ. Cần quy tắc mẫu số 0 được chủ sở hữu xác nhận, giữ chênh tuyệt đối 50000, trạng thái không tính được tỷ lệ theo công thức cũ và thông tin khóa ảnh hưởng. Ngưỡng tỷ lệ không thay kiểm tra tuyệt đối hoặc danh tính giao dịch.

**Bài 6:** Mốc mới không còn chứa R3 nên phần lỗi cũ có thể không được đọc lại. Cần tìm bản nguồn/landing đã giữ hoặc một phạm vi tái trích xuất được phép, sửa nguyên nhân và xử lý lại đúng khóa/phạm vi. Cập nhật fact hoàn, ngày hoạt động 04/05 và các tổng phụ thuộc theo hợp đồng, kiểm tra chạy lại an toàn, rồi công bố phiên bản đã đối soát.

## 17. Ghi nhớ

Đối soát bắt đầu bằng cùng định nghĩa, kỳ, snapshot và grain. Sau đó kiểm tra khóa, tập bản ghi, giá trị và các lát cắt; dùng tổng kiểm soát để hỗ trợ, không thay cho toàn bộ bằng chứng.

Hãy giải thích khác biệt do thời điểm hoặc định nghĩa riêng với lỗi tiếp nhận/biến đổi; sửa nguyên nhân thay vì chỉnh số tổng. Khi đối soát có phiên bản, chủ sở hữu, điều kiện công bố và đường phục hồi, warehouse, lakehouse, dbt, Spark cùng DataOps mới cung cấp được các con số có thể kiểm chứng từ nguồn đến báo cáo.