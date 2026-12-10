# Tránh tính trùng lỗi giữa nhiều quy tắc

Một bản ghi đơn hàng có `amount_vnd` bị nhập sai đơn vị có thể đồng thời không đạt quy tắc **“giá trị không vượt hạn mức”** và **“tổng tiền khớp hóa đơn”**. Nếu hệ thống cho mỗi quy tắc thất bại trừ điểm độc lập, cùng một vấn đề nghiệp vụ có thể bị **phạt hai lần**. Nhưng nếu gộp tất cả cảnh báo trên cùng bản ghi thành một lỗi, hệ thống lại có thể che mất những sai phạm **độc lập** như vừa tham chiếu sai khách hàng, vừa trùng đơn hàng, vừa nạp dữ liệu trễ.

Đây là bài toán **tránh tính trùng lỗi giữa nhiều quy tắc** khi **chấm điểm chất lượng dữ liệu (quality scoring)**. Mục tiêu không phải làm số lỗi “ít đi” bằng mọi giá, mà là **đếm đúng đơn vị đang đo**, giữ được bằng chứng cho từng phép kiểm tra và tránh thưởng/phạt sai vì các quy tắc liên quan với nhau.

Bài thuộc chương **Chấm điểm chất lượng** của module **DATA_QUALITY**. Người học sẽ phân biệt **số lần kiểm tra thất bại**, **số vấn đề đã xác nhận**, **số bản ghi bị ảnh hưởng** và **số sự cố gốc**; xây quy trình nhóm cảnh báo có căn cứ, thiết kế điểm có trọng số và độ phủ, viết **PostgreSQL/Java 17**, rồi thực hành trên 12 bản ghi với 7 quy tắc. Nội dung liên hệ việc đánh giá độ **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** trong một pipeline thực tế.

**Nguyên tắc xuyên suốt:** khử trùng phép đếm **không có nghĩa xóa finding**. Mỗi kết quả quy tắc vẫn phải được lưu; chỉ **phương pháp tổng hợp và chấm điểm** mới quyết định những finding nào phản ánh cùng một vấn đề.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt đúng các grain **rule evaluation**, **failed check**, **record-level issue**, **impacted record**, **business entity** và **root-cause incident**.
2. Giải thích vì sao **nhiều FAIL cùng bản ghi** có thể là **một vấn đề hoặc nhiều vấn đề khác nhau** và không thể suy từ tên rule.
3. Thiết lập trạng thái `PASS`, `FAIL`, `NOT_EVALUATED`, `UNKNOWN` để tránh quy tắc phụ thuộc biến lỗi gốc thành nhiều FAIL.
4. Tính tỷ lệ kiểm tra đạt, tỷ lệ bản ghi bị ảnh hưởng, số vấn đề và **độ phủ đánh giá** với mẫu số rõ ràng.
5. Thiết kế phép khử trùng theo **issue_id được xác nhận** và chọn **một mức phạt cho một vấn đề** mà không che những vấn đề độc lập.
6. Tính điểm **naive** so với **issue-aware**, hiểu giới hạn của `SUM`, `MAX`, `COUNT(DISTINCT)` và việc gộp theo dimension.
7. Viết SQL PostgreSQL tổng hợp số lần FAIL, phân tích co-failure, phát hiện issue trùng và chấm điểm trên các hàng kết quả quy tắc.
8. Viết Java 17 tạo kết quả tương đương, lưu `record_id`, `rule_id`, `outcome`, `issue_id` và phiên bản.
9. Thiết kế quản trị rule dependency, idempotency, alert grouping, downstream impact, correction và giám sát drift của chất lượng điểm.
10. Giải bài tập phân biệt **trùng phép đo** với **lỗi độc lập**, có khả năng giải thích một điểm đã công bố.

## 2. Năm loại đơn vị đếm thường bị trộn lẫn

Một phép kiểm tra phát hiện lỗi không luôn tương ứng với **một vấn đề riêng biệt**.

| Đơn vị | Ví dụ | Dùng để trả lời |
|---|---|---|
| **Rule evaluation** | R03 kiểm tra hạn mức trên đơn O04 ở một lần chạy | Đã thực hiện bao nhiêu phép đo? |
| **Failed check / rule finding** | R03(O04)=FAIL | Quy tắc nào đang thất bại? |
| **Record-level issue** | `I04_UNIT`: O04 bị sai hệ số chuyển đơn vị | Có bao nhiêu vấn đề **phân biệt** trong một bản ghi? |
| **Impacted record** | O04 có ít nhất một vấn đề | Bao nhiêu bản ghi cần xử lý? |
| **Root-cause incident** | Một job chuyển đổi đơn vị sai gây lỗi trên 1.000 đơn | Có bao nhiêu sự cố vận hành gốc? |

Hai phép kiểm tra R03 và R04 có thể tạo **hai failed checks** trên O04 nhưng cùng trỏ tới **một vấn đề đã được xác minh**. Nếu cùng root-cause incident gây ra 1.000 bản ghi sai, số **incident** có thể là 1, nhưng số **impacted records** vẫn là 1.000. Không được đổi chỗ các mẫu số cho nhau.

### 2.1. Một quan hệ nhiều–nhiều

~~~mermaid
flowchart LR
    R["Bản ghi + snapshot"] --> E["Nhiều rule evaluations"]
    E --> F["Các failed checks"]
    F --> I["Các issue có bằng chứng"]
    I --> C["Root-cause incident(s)"]
    I --> S["Điểm record / dữ liệu cần sửa"]
    F --> A["Audit, drill-down, KPI theo rule"]
    C --> O["Owner, correction, backfill"]
~~~

Một issue có thể bị phát hiện bởi nhiều rule; một rule cũng có thể tìm nhiều issue ở các bản ghi khác nhau. Một bản ghi có thể thuộc nhiều issue độc lập. Mô hình **“một bản ghi = một lỗi”** hoặc **“một FAIL = một lỗi thật”** đều không đủ trong tổng quát.

### 2.2. Hình dung phép đếm

Giả sử `O04` có hai finding:

| Record | Rule | Kết quả | Vấn đề đã xác nhận |
|---|---|---|---|
| O04 | Giá trị không vượt hạn mức | FAIL | I04_UNIT |
| O04 | Số tiền khớp hóa đơn | FAIL | I04_UNIT |

Khi đó:

- **Failed checks** = 2.
- **Distinct issues trong O04** = 1.
- **Impacted records** = 1.
- **Root incidents**: chưa kết luận nếu chưa có điều tra root cause.

Đếm **2 check** khi đánh giá hiệu năng rule là đúng; đếm **2 lỗi nghiệp vụ khác nhau** để phạt record là không đúng **nếu chứng cứ xác minh chúng cùng một issue**.

Ngược lại, `O09` cũng thất bại ở hai rule đó, nhưng điều tra xác nhận **một lỗi vi phạm hạn mức độc lập** và **một lỗi đối soát hóa đơn khác**. `O09` có **2 failed checks, 2 issues, 1 impacted record**. Nếu tự nhóm O09 giống O04 chỉ vì cặp rule trùng nhau, hệ thống sẽ che một lỗi thật.

## 3. Trùng lỗi có nhiều nguyên nhân, không chỉ do tên quy tắc

| Dạng chồng lấn | Ví dụ | Cách xử lý hợp lý |
|---|---|---|
| **Rule trùng định nghĩa** | Hai rule cùng kiểm `amount > 0` với cùng scope | Phân tích governance, loại hoặc hợp nhất rule thừa |
| **Quan hệ bao hàm** | `email_required` và `contact_present` cùng FAIL vì trường email trống | Kiểm tra dependency, scope và chứng cứ trước khi nhóm |
| **Rule phụ thuộc** | Amount NULL khiến `amount_positive` không thể đánh giá | Ghi `NOT_EVALUATED`, **không** tạo FAIL phụ |
| **Cùng issue, nhiều triệu chứng** | Sai đơn vị làm lỗi hạn mức và lỗi hóa đơn | Hai finding, một `issue_id` đã xác minh |
| **Hai issue độc lập cùng record** | Tham chiếu khách hàng sai **và** nạp trễ | Giữ hai issue, có thể phạt riêng |
| **Một incident ảnh hưởng nhiều record** | Batch ETL nạp thiếu cột trên 10.000 dòng | Vẫn tính 10.000 affected records nếu scope là record |
| **Chạy lại job tạo finding lặp** | Cùng snapshot/rule bị ghi hai lần do retry | Idempotent upsert hoặc khóa event |
| **Một issue bị phát hiện trên nhiều chiều** | Sai đơn vị tạo finding validity và accuracy | Giữ hai chiều khi reporting, không tự cộng vào unique-issue count |
| **Chung thuộc tính nhưng khác nguyên nhân** | Amount vừa lớn hơn hạn mức, vừa có invoice ID sai | Không gộp nếu có hai vấn đề thực |

**Đồng thời FAIL không đủ để chứng minh cùng nguyên nhân.** Correlation, co-occurrence hoặc cùng dimension chỉ là **tín hiệu cần review**, không phải giấy phép xóa cảnh báo.

## 4. Trạng thái quy tắc: tránh biến một lỗi đầu vào thành nhiều FAIL

Một thiết kế chất lượng nên có ít nhất bốn outcome:

| Outcome | Nghĩa chính xác | Có tính là PASS? | Có tính vào tập FAIL? |
|---|---|---|---|
| **PASS** | Quy tắc đã được đánh giá và đạt | Có | Không |
| **FAIL** | Quy tắc đã được đánh giá và vi phạm | Không | Có |
| **NOT_EVALUATED** | Không thể/không nên chấm vì điều kiện tiên quyết không đạt | **Không** | **Không** |
| **UNKNOWN** | Chứng cứ, nguồn hoặc kết luận chưa đủ đáng tin | **Không** | **Không** |

Ví dụ:

~~~mermaid
flowchart TD
    A["amount của đơn O02"] --> B{"amount có mặt?"}
    B -- "Không" --> C["R01 REQUIRED_AMOUNT = FAIL"]
    C --> D["R02 POSITIVE = NOT_EVALUATED"]
    C --> E["R03 LIMIT = NOT_EVALUATED"]
    C --> F["R04 RECON = NOT_EVALUATED"]
    B -- "Có" --> G{"amount > 0?"}
    G -- "Không" --> H["R02 POSITIVE = FAIL"]
    H --> I["R03/R04 = NOT_EVALUATED"]
    G -- "Có" --> J["Đánh giá R03 và R04 theo contract"]
~~~

Nếu amount NULL, việc viết:

~~~sql
-- Cần tránh nếu rule phụ chưa đủ điều kiện được chấm:
-- CASE WHEN amount IS NULL OR amount <= 0 THEN 'FAIL'
--      ELSE 'PASS' END AS amount_positive
~~~

có thể biến **một lỗi thiếu amount** thành **hai lần FAIL** ở REQUIRED và POSITIVE, rồi lan sang LIMIT và RECON. Cách tốt hơn là **tách điều kiện tiên quyết**:

~~~sql
CASE
    WHEN amount_vnd IS NULL THEN 'NOT_EVALUATED'
    WHEN amount_vnd <= 0 THEN 'FAIL'
    ELSE 'PASS'
END AS amount_positive_outcome
~~~

R01 vẫn đo completeness; R02 chỉ phát biểu về dấu của **một giá trị thực sự tồn tại**. R03/R04 có thể còn phải đợi R02 đạt; nếu reference invoice thiếu hoặc độ tin cậy không đủ, chúng có thể `NOT_EVALUATED` hay `UNKNOWN` tùy hợp đồng, không tùy ý thành PASS.

### 4.1. Dependency DAG, không phải tập các rule chạy độc lập hoàn toàn

Một số quy tắc có mối quan hệ:

| Rule phụ | Điều kiện trước | Nếu điều kiện trước FAIL |
|---|---|---|
| R02 AMOUNT_POSITIVE | R01 REQUIRED_AMOUNT PASS | NOT_EVALUATED |
| R03 AMOUNT_LIMIT | R01 và R02 PASS | NOT_EVALUATED |
| R04 INVOICE_MATCH | R01, R02 và dữ liệu hóa đơn đủ điều kiện | NOT_EVALUATED/UNKNOWN với reason |
| R05 CUSTOMER_REFERENCE | Customer ID có khả năng đối chiếu | Theo contract riêng |
| R06 UNIQUE_ORDER | Business key định nghĩa được | Nếu key thiếu, cần rule completeness khác |
| R07 LOAD_SLA | Có event time và ingestion time | UNKNOWN nếu không thể đo |

**Không mọi rule cần bị tắt vì một rule khác FAIL.** Chẳng hạn số tiền âm không tự ngăn kiểm tra khóa đơn bị trùng hoặc độ trễ nạp. Dependency phải được mô tả theo **điều kiện dữ liệu thực**, không áp dụng “có một FAIL thì skip tất cả”.

### 4.2. Không dùng NOT_EVALUATED để làm điểm đẹp hơn

Đổi FAIL thành NOT_EVALUATED chỉ hợp lệ khi **quy tắc không có nghĩa hoặc không có đủ dữ liệu để tính**. Nếu R03 có thể xác minh một vi phạm hạn mức độc lập mà cố ý bỏ chấm để hạ điểm phạt, đó là **ẩn lỗi**, không phải tránh tính trùng.

Do đó phải báo riêng **evaluation coverage** và **số rule bị skip**, kèm `reason_code` và rule dependency. Những bản ghi chưa được chấm đủ không nên được gọi là **đạt toàn bộ chất lượng**.

## 5. Thiết kế bảy quy tắc cho bộ đơn hàng mẫu

Giả sử bảng `orders` gồm **12 bản ghi O01–O12**. Mỗi bản ghi được yêu cầu áp dụng **bảy kiểm tra** trong cùng một lần chấm trên snapshot đã chốt.

| Rule ID | Ý nghĩa | Chiều chất lượng | Mức phạt minh họa trên thang 100 |
|---|---|---|---:|
| **R01** | `amount` phải hiện diện | Completeness | **15** |
| **R02** | `amount > 0` sau khi có giá trị | Validity | **15** |
| **R03** | `amount` không vượt hạn mức hợp đồng | Validity | **30** |
| **R04** | `amount` khớp số tiền trên chứng từ tham chiếu | Accuracy | **35** |
| **R05** | Khách hàng có tham chiếu hợp lệ | Referential integrity | **20** |
| **R06** | Không trùng business key của đơn | Uniqueness | **25** |
| **R07** | Nạp dữ liệu đúng SLA | Timeliness | **5** |

Các mức phạt **chỉ là giả định giảng dạy**, không phải tiêu chuẩn áp dụng cho tổ chức thật. Một đơn thuộc nghiệp vụ tài chính quan trọng có thể đặt mức ảnh hưởng khác. Mục tiêu ví dụ là thấy **cách tính trùng** xảy ra và cách loại trùng có giải thích được.

**Hai điểm thiết kế:**

- `R01 → R02 → R03/R04` có dependency. Amount NULL không nên kích hoạt mọi rule phụ thành FAIL. Với amount không dương, R03/R04 tạm `NOT_EVALUATED` trong policy mẫu.
- Nếu R03 và R04 cùng FAIL, **không tự gộp**. Chỉ khi điều tra xác nhận **cùng một issue cụ thể** mới gán chung `issue_id`.

## 6. Bộ dữ liệu 12 bản ghi: kết quả đánh giá rõ ràng

Thay vì giả vờ những kết luận về hóa đơn/khách hàng có thể suy từ một trường số tiền, bộ ví dụ cung cấp **kết quả của engine rule và kết luận issue đã review**. Đây là dữ liệu mô phỏng cho bài học scoring; không phải output từ một database thật.

### 6.1. Trạng thái ngoại lệ theo từng bản ghi

Tất cả các cặp `record_id × rule_id` **không liệt kê bên dưới đều là PASS**. Các rule `NOT_EVALUATED` đã được ghi riêng, không phải lỗi. Một finding có `issue_id` do reviewer/hợp đồng gán trên cơ sở chứng cứ.

| Record | Rule FAIL | Rule NOT_EVALUATED | Issue đã xác nhận | Giải thích |
|---|---|---|---|---|
| **O01** | — | — | — | Đủ bảy rule, đều PASS |
| **O02** | R01 | R02, R03, R04 | **I02_AMT_MISSING** | Amount thiếu; rule phụ không được chấm |
| **O03** | R02 | R03, R04 | **I03_AMT_NEG** | Amount không dương |
| **O04** | **R03, R04** | — | **Cả hai: I04_UNIT** | Đã xác minh cùng lỗi chuyển đơn vị |
| **O05** | R04 | — | **I05_RECON** | Lỗi đối soát hóa đơn |
| **O06** | **R05, R07** | — | **I06_REF**, **I06_LATE** | Tham chiếu khách hàng sai **và** nạp trễ: hai issue |
| **O07** | R06 | — | **I07_DUP** | Trùng business key |
| **O08** | **R05, R06, R07** | — | **I08_REF**, **I08_DUP**, **I08_LATE** | Ba vấn đề độc lập đã xác minh |
| **O09** | **R03, R04** | — | **I09_LIMIT**, **I09_RECON** | Dù cùng cặp rule với O04, hai lỗi độc lập |
| **O10** | — | — | — | Đủ bảy rule, đều PASS |
| **O11** | R01 | R02, R03, R04 | **I11_AMT_MISSING** | Amount thiếu như O02 nhưng **bản ghi khác** |
| **O12** | R07 | — | **I12_LATE** | Nạp trễ |

**Bài học quan trọng:** R03 và R04 **đồng thời FAIL trên cả O04 lẫn O09**. O04 chỉ có **một issue** vì đã có bằng chứng cùng nguyên nhân chuyển đổi đơn vị. O09 có **hai issue** vì nguồn đối soát và tài liệu hạn mức xác minh hai vi phạm riêng. **Cùng tên rule hoặc cùng pattern không đồng nghĩa cùng issue.**

### 6.2. Tính số kết quả bằng tay

Có 12 bản ghi × 7 rule = **84 rule evaluations dự kiến**.

Đếm theo record:

| Record | Số FAIL | Số NOT_EVALUATED | Số issue phân biệt | Bị ảnh hưởng? |
|---|---:|---:|---:|---|
| O01 | 0 | 0 | 0 | Không |
| O02 | 1 | 3 | 1 | Có |
| O03 | 1 | 2 | 1 | Có |
| O04 | 2 | 0 | **1** | Có |
| O05 | 1 | 0 | 1 | Có |
| O06 | 2 | 0 | **2** | Có |
| O07 | 1 | 0 | 1 | Có |
| O08 | 3 | 0 | **3** | Có |
| O09 | 2 | 0 | **2** | Có |
| O10 | 0 | 0 | 0 | Không |
| O11 | 1 | 3 | 1 | Có |
| O12 | 1 | 0 | 1 | Có |
| **Tổng** | **15** | **8** | **14** | **10 record** |

Do đó:

- **FAIL** = 15 lượt.
- **NOT_EVALUATED** = 8 lượt.
- **PASS** = 84 − 15 − 8 = **61 lượt**.
- **Số issue phân biệt ở grain record** = **14**.
- **Số bản ghi có ít nhất một FAIL** = **10/12**.
- **Số bản ghi không có FAIL và không bị skip** = **2/12**, chính là O01 và O10.
- **Số bản ghi có ít nhất một NOT_EVALUATED** = **3**, gồm O02, O03, O11.

**Không gọi `15/12 = 125%` là “tỷ lệ bản ghi lỗi”.** 15 là **số failed checks**, 12 là **số bản ghi**; một bản ghi có thể có nhiều failed checks. Muốn tỷ lệ bản ghi bị ảnh hưởng, dùng **10/12 = 83,33%**.

### 6.3. Cách đọc 15, 14 và 10

| Chỉ số | Tử số | Diễn giải |
|---|---:|---|
| Failed-check count | **15** | Quy tắc bị vi phạm bao nhiêu lượt |
| Distinct record-level issue count | **14** | Có bao nhiêu vấn đề đã được xác nhận sau loại chồng lấn đúng bằng chứng |
| Affected-record count | **10** | Bao nhiêu bản ghi có ít nhất một FAIL |
| Clean fully evaluated records | **2** | Bao nhiêu bản ghi có đủ 7 PASS |
| Rule evaluation coverage | **76/84 = 90,48%** | Bao nhiêu rule evaluations thật sự PASS hoặc FAIL |
| Rule-check pass rate trên lượt đã chấm | **61/76 = 80,26%** | Tỷ lệ PASS trong các lượt đã chấm được |
| Affected-record rate | **10/12 = 83,33%** | Tỷ lệ record có ít nhất một rule FAIL |

**Rule-check pass rate 80,26% không phải record pass rate.** Một bản ghi có thể đạt 6/7 rule nhưng vẫn vi phạm một điều kiện trọng yếu. Không thể thay 10/12 bằng 15/76, cũng không thể cộng mọi tỷ lệ để suy ra điểm tổng mà không có chính sách trọng số và overlap.

### 6.4. Đếm FAIL theo rule và dimension

| Rule | Số FAIL | Record |
|---|---:|---|
| R01 | 2 | O02, O11 |
| R02 | 1 | O03 |
| R03 | 2 | O04, O09 |
| R04 | 3 | O04, O05, O09 |
| R05 | 2 | O06, O08 |
| R06 | 2 | O07, O08 |
| R07 | 3 | O06, O08, O12 |
| **Tổng** | **15** | Có overlap giữa các record |

Theo dimension:

| Dimension | Rule liên quan | Số record FAIL duy nhất trong dimension |
|---|---|---:|
| Completeness | R01 | **2** |
| Validity | R02, R03 | **3** |
| Accuracy | R04 | **3** |
| Referential integrity | R05 | **2** |
| Uniqueness | R06 | **2** |
| Timeliness | R07 | **3** |

Tổng số record FAIL theo dimension là **2+3+3+2+2+3=15**, nhưng chỉ có **10 record phân biệt toàn bộ**. Vì O04 vừa nằm trong Validity vừa nằm trong Accuracy, O06 và O08 nằm trong nhiều dimension, **không cộng số bản ghi theo chiều để lấy unique record count toàn hệ thống**.

Reporting theo từng chiều vẫn cần thiết: khử trùng **điểm phạt tổng** không có nghĩa xóa vấn đề khỏi dashboard dimension liên quan.

## 7. Định nghĩa cùng issue: dùng chứng cứ thay vì phỏng đoán

Một `issue_id` đáng tin cần đại diện cho **một vấn đề có thể mô tả và xử lý riêng** ở một **grain xác định**.

### 7.1. Một số tiêu chí nhóm

Hai finding có thể được nhóm nếu tất cả điều kiện quan trọng được xác minh:

1. Cùng **đối tượng nghiệp vụ** và snapshot/phiên bản phù hợp.
2. Cùng **sai lệch thực tế** hoặc cùng hành động khắc phục, không chỉ cùng field.
3. Có quan hệ **nhân quả hoặc redundancy được xác nhận**.
4. Không che mất một điều kiện vi phạm **độc lập**.
5. Có `evidence_ref`, `resolution_note`, `owner` hoặc rule chính sách quản trị đã được phê duyệt.
6. Quan hệ nhóm không bị thay đổi tùy tiện khi chạy lại scoring.

Ví dụ **O04**:

- R03 báo amount vượt hạn mức.
- R04 báo amount lệch hóa đơn.
- Kiểm tra raw, currency và transformation log xác nhận **cùng hệ số chuyển đổi bị áp hai lần**.
- Reviewer liên kết cả hai với **I04_UNIT**.

Ví dụ **O09**:

- R03 thất bại vì amount vượt giới hạn theo hợp đồng đã được duyệt.
- R04 thất bại vì số tiền được sao từ một chứng từ không thuộc đơn đó.
- Hai sai lệch có **bằng chứng và phương án sửa khác nhau**, nên phải giữ **I09_LIMIT** và **I09_RECON**.

### 7.2. Nếu chưa có chứng cứ thì sao?

Không gộp hai finding chỉ vì có thể trùng. Có thể dùng hai cấp:

- `suspected_group_id`: nhóm **ứng viên để reviewer điều tra**.
- `confirmed_issue_id`: định danh **đã được phê duyệt** dùng cho scoring đã chốt.

Nếu chưa có xác nhận, để `issue_link_status=PENDING` và **không khẳng định số unique issue cuối cùng**. Có thể công bố **provisional score/range** nếu chính sách cho phép: điểm thấp hơn khi phạt hai issue riêng, điểm cao hơn khi xác minh chúng cùng issue. **Không lấy cận cao như một điểm chắc chắn đạt**.

### 7.3. Không dùng root-cause incident làm record issue

Nếu lỗi ETL `INC-123` khiến O02 và O11 đều thiếu amount:

- Có thể có **1 root incident** = INC-123.
- Có **2 record-level issues** = I02_AMT_MISSING và I11_AMT_MISSING.
- Có **2 impacted records**.

Nếu gộp thành một issue trên toàn tập và trừ điểm chỉ một lần cho toàn bảng, nhiều dòng bị ảnh hưởng sẽ biến mất khỏi phép đo. **Root cause dùng cho incident management; record issue dùng cho chất lượng từng bản ghi; coverage dùng cho population.**

## 8. Chấm điểm một bản ghi có nhiều rule FAIL

Có nhiều cách tổng hợp, nhưng phải **công bố công thức và phạm vi**. Với mục tiêu minh họa, điểm record nằm trên thang \([0,100]\), bắt đầu từ 100; mỗi issue độc lập bị trừ một mức phạt.

### 8.1. Cách naive: trừ mọi FAIL

Gọi \(\mathcal{F}_r\) là tập failed checks trên record \(r\), \(w_j\) là trọng số/phạt của rule \(j\).

\[
\mathrm{Score}_{naive}(r)
=\max\left(0,\ 100-\sum_{e\in\mathcal{F}_r}w_{\mathrm{rule}(e)}\right).
\]

Với **O04**: R03 phạt 30 và R04 phạt 35:

\[
\mathrm{Score}_{naive}(O04)=100-(30+35)
=\boxed{35}.
\]

Nhưng đã biết **hai finding cùng một issue I04_UNIT**. Phạt 65 điểm có thể là **đếm trùng một sai lệch**.

### 8.2. Cách issue-aware: mỗi issue nhận mức phạt mạnh nhất

Gọi \(\mathcal{I}_r\) là tập issue **phân biệt của record** đã xác minh. Mỗi issue \(i\) có tập failed checks \(\mathcal{F}_{r,i}\).

Quy tắc chấm minh họa:

\[
\boxed{
\mathrm{Penalty}(r,i)
=\max_{e\in\mathcal{F}_{r,i}}
w_{\mathrm{rule}(e)}
}
\]

và:

\[
\boxed{
\mathrm{Score}_{issue}(r)
=\max\left(
0,\ 100-
\sum_{i\in\mathcal{I}_r}\mathrm{Penalty}(r,i)
\right)
}.
\]

Với O04, cùng **I04_UNIT** bị R03 và R04 phát hiện:

\[
\mathrm{Penalty}(O04,I04\_UNIT)
=\max(30,35)=35.
\]

\[
\mathrm{Score}_{issue}(O04)=100-35=\boxed{65}.
\]

**Không phải cứ đồng thời FAIL thì lấy MAX của tất cả.** O09 có hai issue đã xác nhận khác nhau, nên vẫn phạt \(30+35=65\), điểm **35**.

### 8.3. Vì sao chọn MAX thay cho SUM trong cùng issue?

`MAX` ở ví dụ thể hiện **một hậu quả được phát hiện bằng nhiều phép kiểm tra**, dùng mức phạt nghiêm trọng nhất trong số đó, không cộng hai khoản cho cùng sai lệch.

Tuy nhiên, đây là **chính sách thiết kế**, không phải định lý:

- Nếu R03 và R04 mô tả **hai hậu quả độc lập đã được xác nhận**, nên giữ hai issue.
- Nếu một issue có nhiều tác động đo được theo nhiều chiều, data owner có thể chọn **mô hình penalty đa chiều/có cap** thay vì MAX.
- Nếu dùng mức phạt kinh tế thực tế, phải tránh **cộng trùng phần tiền/phần khách hàng bị ảnh hưởng**.
- Khi rule được bổ sung hoặc trọng số thay đổi, MAX trong cùng issue có thể đổi. Cần **rule version/weight version** và regression tests.

### 8.4. Bảng so điểm tất cả 12 record

| Record | Failed rules | Naive penalty | Issue-aware penalty | Naive score | Issue-aware score | Ghi chú |
|---|---|---:|---:|---:|---:|---|
| O01 | — | 0 | 0 | **100** | **100** | Fully evaluated |
| O02 | R01 | 15 | 15 | **85** | **85** | Có 3 rule chưa chấm |
| O03 | R02 | 15 | 15 | **85** | **85** | Có 2 rule chưa chấm |
| O04 | R03, R04 | **65** | **35** | **35** | **65** | Cùng I04_UNIT |
| O05 | R04 | 35 | 35 | **65** | **65** | Một issue |
| O06 | R05, R07 | 25 | 25 | **75** | **75** | Hai issue độc lập |
| O07 | R06 | 25 | 25 | **75** | **75** | Một issue |
| O08 | R05, R06, R07 | 50 | 50 | **50** | **50** | Ba issue độc lập |
| O09 | R03, R04 | **65** | **65** | **35** | **35** | Hai issue độc lập |
| O10 | — | 0 | 0 | **100** | **100** | Fully evaluated |
| O11 | R01 | 15 | 15 | **85** | **85** | Có 3 rule chưa chấm |
| O12 | R07 | 5 | 5 | **95** | **95** | Một issue |
| **Tổng** | 15 finding | **315** | **285** | **885** | **915** | Tổng điểm 12 record |

Tính trung bình trên **cùng 12 record**:

\[
\overline{S}_{naive}=\frac{885}{12}
=\boxed{73{,}75},
\quad
\overline{S}_{issue}=\frac{915}{12}
=\boxed{76{,}25}.
\]

**Chênh 2,50 điểm là vì một issue bị trừ lặp 30 điểm ở O04.** Điểm cao hơn **không tự đồng nghĩa dữ liệu đã tốt hơn**: chỉ là thay cách xử lý overlap đã có chứng cứ.

### 8.5. Quan trọng: điểm ở record chưa được chấm đủ là provisional

O02, O03, O11 có các rule `NOT_EVALUATED`. Điểm **85** được nêu trong bảng là **điểm từng phần dựa trên các finding đã biết**, không phải chứng nhận record “đạt 85% chất lượng” trên mọi mặt.

Cần lưu `score_status=PROVISIONAL` cho các record đó. Nếu chỉ lấy **9 record đã chấm đủ 7 rule**, trung bình issue-aware là:

\[
\overline{S}_{issue,\ full}
=\frac{660}{9}\approx\boxed{73{,}33},
\]

nhưng chỉ có **9/12 = 75% record evaluation coverage**. Việc loại record khó chấm có thể làm điểm trung bình **thay đổi vì thay mẫu số**, không phải vì chất lượng tốt lên/xấu đi.

Do đó khi công bố score, phải ghi **cỡ mẫu, số record provisional, rule coverage và chính sách gộp**. Trong một hệ thống có yêu cầu nghiêm ngặt, có thể không phát hành điểm cuối cho record còn `NOT_EVALUATED`; chỉ phát hành **provisional score + finding + trạng thái review**.

## 9. Ba cách khử trùng khác nhau và nguy cơ

| Phương án | Công thức/ý tưởng | Ưu điểm | Rủi ro |
|---|---|---|---|
| **Trừ mọi FAIL** | \(\sum w_{rule}\) | Dễ tính, không bỏ finding | Phạt trùng issue, bias theo số rule |
| **Một phạt MAX/record** | \(\max_{FAIL} w\) | Không trừ hai lần trên một record | **Che** các issue độc lập trên O06/O08/O09 |
| **Một phạt MAX/issue** | \(\sum_{issue}\max w\) | Tránh phạt trùng issue, giữ lỗi độc lập | Cần `issue_id` đáng tin và governance |
| **Trần phạt theo dimension** | Ví dụ \(\min(cap_d,\sum w_d)\) | Bảo vệ khỏi nhiều rule con gần trùng trong dimension | Có thể che nhiều issue độc lập cùng dimension |
| **Điểm rule coverage/pass** | \(\#PASS/\#evaluated\) | Theo dõi thành công của các phép đo | Phụ thuộc số rule, không phản ánh hậu quả một lỗi |
| **Điểm theo unique affected record** | 100 × record không FAIL / tổng record | Rất dễ hiểu ở góc population | Mất khác biệt giữa một lỗi nhẹ và nhiều lỗi nặng |
| **Điểm theo giá trị ảnh hưởng** | Tỷ trọng amount/objects có bằng chứng bị ảnh hưởng | Hữu ích với business risk | Dễ trùng tiền, nhiều loại ảnh hưởng không cộng được |

**Không có một phép khử trùng phù hợp cho mọi mục tiêu.** Nếu dashboard dùng chỉ số *“tỷ lệ record lỗi”*, `COUNT(DISTINCT record_id)` là thích hợp. Nếu cần *“số rule FAIL”*, đếm 15 mới đúng. Nếu cần *“số issue”*, việc gán `issue_id` phải có căn cứ. Nếu cần *“điểm trọng yếu”*, phải phê duyệt mô hình mức phạt và cách xử lý unknown.

## 10. Mẫu số phải phù hợp mục tiêu đo

### 10.1. Đừng biến số lần thất bại thành tỷ lệ bản ghi

| Metric | Tử số | Mẫu số | Kết quả bài |
|---|---:|---:|---:|
| **Rule pass rate** | 61 PASS | 61 PASS + 15 FAIL = 76 lượt đã chấm | **80,26%** |
| **Rule evaluation coverage** | 76 đã chấm | 84 cần chấm | **90,48%** |
| **Affected-record rate** | 10 record có FAIL | 12 record áp dụng | **83,33%** |
| **Fully evaluated record share** | 9 record không skip | 12 record áp dụng | **75,00%** |
| **Confirmed issue count** | 14 `record_id + issue_id` phân biệt | **Không có mẫu số mặc định** | **14 issue** |
| **Known fail-check count** | 15 `record_id + rule_id` FAIL | **Không có mẫu số mặc định** | **15 fail** |
| **Issue-aware mean score, all** | Tổng điểm 915 | 12 record; gồm provisional | **76,25 điểm** |

Tùy chính sách, `UNKNOWN` và `NOT_EVALUATED` có thể cần mẫu số riêng. Đừng đưa chúng vào PASS để tăng tỷ lệ, cũng đừng âm thầm loại khỏi population mà không báo độ phủ.

### 10.2. Tỷ lệ lỗi theo dimension không cộng được

Nếu một record FAIL cả validity và accuracy, nó được tính trong **hai biểu đồ dimension**. Điều đó là **đúng** khi mỗi biểu đồ trả lời câu hỏi về chiều chất lượng riêng. Nhưng số unique affected record toàn hệ thống phải tính **UNION theo record_id**.

Ví dụ với O04:

~~~text
Validity impacted records: + O04
Accuracy impacted records: + O04
Global impacted records: + O04 chỉ một lần
Issue-aware penalty: I04_UNIT chỉ một lần
Audit trail: giữ cả R03 FAIL và R04 FAIL
~~~

Không “khử trùng” bằng cách xóa O04 khỏi Accuracy; làm vậy khiến báo cáo chi tiết về accuracy không còn đầy đủ.

## 11. Phát hiện overlap: chồng lấn không đủ để hợp nhất

Một công cụ hỗ trợ governance có thể tính **co-failure**: có bao nhiêu record bị hai rule FAIL đồng thời.

Với dữ liệu bài:

- R03 và R04 cùng FAIL trên **O04 và O09**.
- **Chỉ O04** có hai finding cùng `issue_id`.
- **O09** có hai issue độc lập.
- R05 và R07 cùng FAIL trên **O06 và O08**, nhưng ở cả hai record đều là **hai issue riêng**.

Có thể tính **Jaccard overlap** giữa tập record FAIL của hai rule:

\[
J(R_a,R_b)
=\frac{|\mathrm{FailRecords}(R_a)\cap\mathrm{FailRecords}(R_b)|}
{|\mathrm{FailRecords}(R_a)\cup\mathrm{FailRecords}(R_b)|}.
\]

R03 FAIL trên \(\{O04,O09\}\), R04 FAIL trên \(\{O04,O05,O09\}\):

\[
J(R03,R04)=\frac{2}{3}\approx\boxed{66{,}67\%}.
\]

Đây là **chỉ số tương quan finding**, **không phải bằng chứng hai rule tương đương** và **không phải tỷ lệ issue trùng**. Sự tương đồng cao có thể đến từ hai rule cùng kiểm một thuộc tính, nhưng một record vẫn có hai sai lệch độc lập.

### 11.1. Ma trận overlap nên có gì?

| Trường | Ý nghĩa |
|---|---|
| `left_rule/right_rule` | Cặp rule cần xem |
| `co_fail_records` | Record FAIL đồng thời |
| `same_confirmed_issue_records` | Record mà hai finding cùng issue đã xác nhận |
| `distinct_issue_records` | Record có hai issue riêng |
| `same_domain` | Chúng có chung field/cohort/định nghĩa không? |
| `dependency_type` | Rule phụ thuộc nhau hay độc lập? |
| `evidence_ref` | Chứng cứ xác minh quan hệ |
| `review_status` | PENDING/CONFIRMED/REJECTED |
| `rule_version` | Tránh so nhầm phiên bản |

Nên review **những rule luôn FAIL cùng nhau** để xem có trùng định nghĩa hoặc dependency bị viết sai. Nhưng việc tự hợp nhất trên tất cả record chỉ vì co-failure cao sẽ làm tăng false negatives ở tầng scoring.

## 12. PostgreSQL: chuẩn bị bộ dữ liệu kết quả quy tắc

Ví dụ chạy trong **một session PostgreSQL** và chỉ tạo **TEMP TABLE**. Không tác động production. Kết quả upstream đã được data steward gắn `issue_id` theo hợp đồng của bộ dữ liệu mô phỏng.

Ở sản xuất, khóa kết quả có thể cần `run_id`, `data_snapshot_id`, `rule_version`, `field_path`, `entity_namespace` hoặc `finding_instance_id`. Bài giả định **mỗi record × mỗi rule chỉ có một outcome trong cùng snapshot**.

~~~sql
CREATE TEMP TABLE dq_demo_records (
    record_id TEXT PRIMARY KEY
);

INSERT INTO dq_demo_records (record_id)
SELECT 'O' || lpad(n::TEXT, 2, '0')
FROM generate_series(1,12) AS g(n);
~~~

Cách dùng `lpad` tạo ra danh sách ID `O01` đến `O12` một cách tường minh, không phụ thuộc cú pháp format số.

~~~sql
CREATE TEMP TABLE dq_demo_rules (
    rule_id TEXT PRIMARY KEY,
    dimension TEXT NOT NULL,
    penalty NUMERIC(6,2) NOT NULL
        CHECK (penalty >= 0 AND penalty <= 100)
);

INSERT INTO dq_demo_rules (rule_id,dimension,penalty)
VALUES
('R01','COMPLETENESS',15),
('R02','VALIDITY',15),
('R03','VALIDITY',30),
('R04','ACCURACY',35),
('R05','REFERENTIAL',20),
('R06','UNIQUENESS',25),
('R07','TIMELINESS',5);

CREATE TEMP TABLE dq_demo_overrides (
    record_id TEXT NOT NULL REFERENCES dq_demo_records(record_id),
    rule_id TEXT NOT NULL REFERENCES dq_demo_rules(rule_id),
    outcome TEXT NOT NULL
        CHECK (outcome IN ('FAIL','NOT_EVALUATED')),
    issue_id TEXT,
    reason_code TEXT NOT NULL,
    PRIMARY KEY (record_id,rule_id),
    CHECK (
        (outcome = 'FAIL' AND issue_id IS NOT NULL)
        OR
        (outcome = 'NOT_EVALUATED' AND issue_id IS NULL)
    )
);
~~~

**Các hàng ngoại lệ** gồm 15 FAIL và 8 NOT_EVALUATED:

~~~sql
INSERT INTO dq_demo_overrides
    (record_id,rule_id,outcome,issue_id,reason_code)
VALUES
-- O02: amount không có; các rule phụ không chấm.
('O02','R01','FAIL','I02_AMT_MISSING','AMOUNT_NULL'),
('O02','R02','NOT_EVALUATED',NULL,'UPSTREAM_REQUIRED_FAIL'),
('O02','R03','NOT_EVALUATED',NULL,'UPSTREAM_REQUIRED_FAIL'),
('O02','R04','NOT_EVALUATED',NULL,'UPSTREAM_REQUIRED_FAIL'),

-- O03: amount không dương; R03/R04 chưa đủ điều kiện.
('O03','R02','FAIL','I03_AMT_NEG','AMOUNT_NON_POSITIVE'),
('O03','R03','NOT_EVALUATED',NULL,'UPSTREAM_DOMAIN_FAIL'),
('O03','R04','NOT_EVALUATED',NULL,'UPSTREAM_DOMAIN_FAIL'),

-- O04: hai rule phát hiện CÙNG issue đã xác minh.
('O04','R03','FAIL','I04_UNIT','AMOUNT_EXCEEDS_LIMIT'),
('O04','R04','FAIL','I04_UNIT','INVOICE_MISMATCH'),

-- O05: một issue đối soát độc lập.
('O05','R04','FAIL','I05_RECON','INVOICE_MISMATCH'),

-- O06: hai issue độc lập.
('O06','R05','FAIL','I06_REF','CUSTOMER_REFERENCE'),
('O06','R07','FAIL','I06_LATE','LATE_INGESTION'),

('O07','R06','FAIL','I07_DUP','DUPLICATE_BUSINESS_KEY'),

-- O08: ba issue độc lập.
('O08','R05','FAIL','I08_REF','CUSTOMER_REFERENCE'),
('O08','R06','FAIL','I08_DUP','DUPLICATE_BUSINESS_KEY'),
('O08','R07','FAIL','I08_LATE','LATE_INGESTION'),

-- O09: cùng cặp rule với O04, nhưng là HAI issue.
('O09','R03','FAIL','I09_LIMIT','AMOUNT_EXCEEDS_LIMIT'),
('O09','R04','FAIL','I09_RECON','INVOICE_MISMATCH'),

-- O11: thiếu amount trên record KHÁC O02.
('O11','R01','FAIL','I11_AMT_MISSING','AMOUNT_NULL'),
('O11','R02','NOT_EVALUATED',NULL,'UPSTREAM_REQUIRED_FAIL'),
('O11','R03','NOT_EVALUATED',NULL,'UPSTREAM_REQUIRED_FAIL'),
('O11','R04','NOT_EVALUATED',NULL,'UPSTREAM_REQUIRED_FAIL'),

('O12','R07','FAIL','I12_LATE','LATE_INGESTION');
~~~

**Vì sao không chỉ lưu FAIL?** Nếu chỉ lưu các rule có lỗi, không thể phân biệt **PASS** với **chưa chạy/chạy lỗi**. Trong ví dụ đã có một manifest nói rằng **mọi record phải có đúng bảy rule**, nên ta dựng một bảng đủ 84 cặp rồi **áp ngoại lệ**. Ở production phải có **execution manifest** và trạng thái job, không mặc định cặp chưa xuất hiện là PASS nếu không có bằng chứng rule thực sự đã chạy.

### 12.1. Dựng 84 outcome từ scope được chốt

~~~sql
CREATE TEMP VIEW dq_demo_rule_evals AS
SELECT
    r.record_id,
    q.rule_id,
    q.dimension,
    q.penalty,
    COALESCE(o.outcome, 'PASS') AS outcome,
    CASE WHEN o.outcome = 'FAIL'
         THEN o.issue_id
         ELSE NULL
    END AS issue_id,
    o.reason_code
FROM dq_demo_records AS r
CROSS JOIN dq_demo_rules AS q
LEFT JOIN dq_demo_overrides AS o
  ON o.record_id = r.record_id
 AND o.rule_id = q.rule_id;

SELECT
    record_id, rule_id, outcome, issue_id
FROM dq_demo_rule_evals
WHERE record_id IN ('O04','O09')
ORDER BY record_id, rule_id;
~~~

Cả O04 lẫn O09 có R03 và R04 FAIL, nhưng `issue_id` của O04 **giống nhau**, còn O09 **khác nhau**. Tính số issues bằng cách đếm **`(record_id,issue_id)`**, không phải `COUNT(DISTINCT rule_id)`.

Nếu ứng dụng thật cho phép một rule trả nhiều finding cho một dòng, phải mở rộng khóa `record_id,rule_id,field_path,instance_id` hoặc grain phù hợp; ví dụ mẫu **không giả định** luôn một rule cho đúng một field.

## 13. PostgreSQL: số failed checks, issues và affected records

Một truy vấn có thể công bố **nhiều mẫu số** mà không nhầm chúng:

~~~sql
SELECT
    COUNT(*) AS planned_checks,
    COUNT(*) FILTER (
        WHERE outcome = 'PASS'
    ) AS passed_checks,
    COUNT(*) FILTER (
        WHERE outcome = 'FAIL'
    ) AS failed_checks,
    COUNT(*) FILTER (
        WHERE outcome = 'NOT_EVALUATED'
    ) AS not_evaluated_checks,
    COUNT(DISTINCT record_id) AS record_count,
    COUNT(DISTINCT record_id) FILTER (
        WHERE outcome = 'FAIL'
    ) AS affected_records,
    COUNT(DISTINCT (record_id,issue_id)) FILTER (
        WHERE outcome = 'FAIL'
    ) AS distinct_record_issues,
    COUNT(DISTINCT record_id) FILTER (
        WHERE outcome = 'NOT_EVALUATED'
    ) AS records_with_skips,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE outcome IN ('PASS','FAIL')
        ) / NULLIF(COUNT(*),0), 2
    ) AS rule_evaluation_coverage_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE outcome = 'PASS'
        ) / NULLIF(COUNT(*) FILTER (
            WHERE outcome IN ('PASS','FAIL')
        ),0), 2
    ) AS rule_check_pass_rate_pct,
    ROUND(
        100.0 * COUNT(DISTINCT record_id) FILTER (
            WHERE outcome = 'FAIL'
        ) / NULLIF(COUNT(DISTINCT record_id),0), 2
    ) AS affected_record_rate_pct
FROM dq_demo_rule_evals;
~~~

Kết quả:

| planned_checks | passed_checks | failed_checks | not_evaluated_checks | record_count | affected_records | distinct_record_issues | records_with_skips |
|---:|---:|---:|---:|---:|---:|---:|---:|
| **84** | **61** | **15** | **8** | **12** | **10** | **14** | **3** |

Các tỷ lệ:

| rule_evaluation_coverage_pct | rule_check_pass_rate_pct | affected_record_rate_pct |
|---:|---:|---:|
| **90,48** | **80,26** | **83,33** |

**PostgreSQL lưu ý:** `COUNT(DISTINCT (record_id,issue_id))` đếm các tổ hợp record–issue phân biệt. Các finding FAIL trong dữ liệu mẫu có `issue_id` bắt buộc khác NULL. Nếu dữ liệu còn `issue_id` chưa xác minh, **không bỏ chúng khỏi số đếm rồi coi là không lỗi**; phải báo `pending_issue_link_count` hoặc một khoảng ước lượng theo chính sách review.

### 13.1. Số FAIL từng rule

~~~sql
SELECT
    rule_id, dimension,
    COUNT(*) FILTER (
        WHERE outcome = 'FAIL'
    ) AS fail_count,
    COUNT(*) FILTER (
        WHERE outcome = 'PASS'
    ) AS pass_count,
    COUNT(*) FILTER (
        WHERE outcome = 'NOT_EVALUATED'
    ) AS skipped_count
FROM dq_demo_rule_evals
GROUP BY rule_id,dimension
ORDER BY rule_id;
~~~

Kết quả:

| Rule | FAIL | PASS | NOT_EVALUATED |
|---|---:|---:|---:|
| R01 | 2 | 10 | 0 |
| R02 | 1 | 9 | 2 |
| R03 | 2 | 7 | 3 |
| R04 | 3 | 6 | 3 |
| R05 | 2 | 10 | 0 |
| R06 | 2 | 10 | 0 |
| R07 | 3 | 9 | 0 |

**Kiểm tra lại:** tổng cột FAIL = 15, PASS = 61, NOT_EVALUATED = 8. Mọi rule vẫn được đo đúng theo số lần mình được phép đánh giá; điểm record tổng mới dùng chính sách issue-aware.

### 13.2. Báo impacted record theo dimension

~~~sql
SELECT
    dimension,
    COUNT(DISTINCT record_id) FILTER (
        WHERE outcome = 'FAIL'
    ) AS affected_records_in_dimension
FROM dq_demo_rule_evals
GROUP BY dimension
ORDER BY dimension;
~~~

Kết quả gồm Completeness 2, Validity 3, Accuracy 3, Referential 2, Uniqueness 2 và Timeliness 3. **Tổng cộng 15 record–dimension hits**, nhưng chỉ có **10 record toàn cục**. Không cộng những số đó để tính tỷ lệ bản ghi lỗi toàn bộ.

## 14. PostgreSQL: phát hiện co-failure và kiểm tra issue thật

Truy vấn self-join chỉ giữa các dòng FAIL trên **cùng record**:

~~~sql
SELECT
    a.rule_id AS left_rule,
    b.rule_id AS right_rule,
    COUNT(*) AS co_fail_records,
    COUNT(*) FILTER (
        WHERE a.issue_id = b.issue_id
    ) AS same_confirmed_issue_records,
    COUNT(*) FILTER (
        WHERE a.issue_id <> b.issue_id
    ) AS different_issue_records
FROM dq_demo_rule_evals AS a
JOIN dq_demo_rule_evals AS b
  ON a.record_id = b.record_id
 AND a.rule_id < b.rule_id
WHERE a.outcome = 'FAIL'
  AND b.outcome = 'FAIL'
GROUP BY a.rule_id,b.rule_id
ORDER BY co_fail_records DESC, left_rule, right_rule;
~~~

Một phần kết quả:

| left_rule | right_rule | co_fail_records | same_confirmed_issue_records | different_issue_records |
|---|---|---:|---:|---:|
| **R03** | **R04** | **2** | **1** | **1** |
| R05 | R07 | 2 | 0 | 2 |
| R05 | R06 | 1 | 0 | 1 |
| R06 | R07 | 1 | 0 | 1 |

**Điểm mấu chốt:** co-failure R03–R04 có **2 record**, nhưng chỉ **1 record cùng issue**. Nếu hệ thống tự merge mọi kết quả của R03 và R04, nó sẽ che **I09_LIMIT hoặc I09_RECON**.

Nếu `issue_id` là một chuỗi gán tự động từ `rule_id` mà không có bằng chứng, truy vấn này chỉ tạo một **ảo giác đã khử trùng**. Cần có luồng `review_status`, `evidence_ref`, `approved_by`, `mapping_version` cho việc xác nhận cùng issue.

### 14.1. Danh sách issue được giữ cho điều tra

~~~sql
SELECT
    record_id, issue_id,
    COUNT(*) AS failed_checks_covered,
    ARRAY_AGG(rule_id ORDER BY rule_id) AS rule_ids,
    MAX(penalty) AS issue_penalty
FROM dq_demo_rule_evals
WHERE outcome = 'FAIL'
GROUP BY record_id,issue_id
ORDER BY record_id,issue_id;
~~~

O04 trả **một issue I04_UNIT**, `rule_ids={R03,R04}` và penalty **35**. O09 trả **hai issue riêng**, I09_LIMIT (30) và I09_RECON (35).

Phép nhóm này **không xóa** bản ghi rule FAIL: reviewer vẫn truy được bằng rule ID. Chỉ tổng hợp lại để tính issue-level penalty.

## 15. PostgreSQL: tính điểm naive và issue-aware

Dùng dữ liệu rule đã chốt; một issue nhận **MAX penalty giữa các failed checks thuộc nó**, rồi **SUM các issue độc lập** trong record.

~~~sql
CREATE TEMP VIEW dq_demo_record_scores AS
WITH naive_penalties AS (
    SELECT
        record_id,
        SUM(penalty) AS naive_penalty
    FROM dq_demo_rule_evals
    WHERE outcome = 'FAIL'
    GROUP BY record_id
),
per_issue AS (
    SELECT
        record_id, issue_id,
        MAX(penalty) AS issue_penalty
    FROM dq_demo_rule_evals
    WHERE outcome = 'FAIL'
    GROUP BY record_id,issue_id
),
issue_penalties AS (
    SELECT
        record_id,
        SUM(issue_penalty) AS issue_aware_penalty
    FROM per_issue
    GROUP BY record_id
),
coverage AS (
    SELECT
        record_id,
        COUNT(*) FILTER (
            WHERE outcome = 'NOT_EVALUATED'
        ) AS skipped_rules
    FROM dq_demo_rule_evals
    GROUP BY record_id
)
SELECT
    r.record_id,
    COALESCE(n.naive_penalty,0) AS naive_penalty,
    COALESCE(i.issue_aware_penalty,0) AS issue_aware_penalty,
    GREATEST(
        0::NUMERIC, 100::NUMERIC -
        COALESCE(n.naive_penalty,0)
    ) AS naive_score,
    GREATEST(
        0::NUMERIC, 100::NUMERIC -
        COALESCE(i.issue_aware_penalty,0)
    ) AS issue_aware_score,
    c.skipped_rules,
    CASE WHEN c.skipped_rules > 0
         THEN 'PROVISIONAL'
         ELSE 'FULLY_EVALUATED'
    END AS score_status
FROM dq_demo_records AS r
LEFT JOIN naive_penalties AS n
  ON n.record_id = r.record_id
LEFT JOIN issue_penalties AS i
  ON i.record_id = r.record_id
LEFT JOIN coverage AS c
  ON c.record_id = r.record_id;

SELECT *
FROM dq_demo_record_scores
ORDER BY record_id;
~~~

Rút gọn kết quả:

| Record | naive_score | issue_aware_score | skipped_rules | score_status |
|---|---:|---:|---:|---|
| O01 | 100 | 100 | 0 | FULLY_EVALUATED |
| O02 | 85 | 85 | 3 | PROVISIONAL |
| O03 | 85 | 85 | 2 | PROVISIONAL |
| O04 | **35** | **65** | 0 | FULLY_EVALUATED |
| O05 | 65 | 65 | 0 | FULLY_EVALUATED |
| O06 | 75 | 75 | 0 | FULLY_EVALUATED |
| O07 | 75 | 75 | 0 | FULLY_EVALUATED |
| O08 | 50 | 50 | 0 | FULLY_EVALUATED |
| O09 | 35 | 35 | 0 | FULLY_EVALUATED |
| O10 | 100 | 100 | 0 | FULLY_EVALUATED |
| O11 | 85 | 85 | 3 | PROVISIONAL |
| O12 | 95 | 95 | 0 | FULLY_EVALUATED |

### 15.1. Tổng hợp và độ phủ

~~~sql
SELECT
    COUNT(*) AS records_total,
    COUNT(*) FILTER (
        WHERE score_status = 'FULLY_EVALUATED'
    ) AS fully_evaluated_records,
    COUNT(*) FILTER (
        WHERE score_status = 'PROVISIONAL'
    ) AS provisional_records,
    SUM(naive_penalty) AS naive_penalty_total,
    SUM(issue_aware_penalty) AS issue_penalty_total,
    ROUND(AVG(naive_score),2) AS naive_mean_all,
    ROUND(AVG(issue_aware_score),2) AS issue_mean_all,
    ROUND(AVG(issue_aware_score) FILTER (
        WHERE score_status = 'FULLY_EVALUATED'
    ),2) AS issue_mean_full_only,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE score_status = 'FULLY_EVALUATED'
        ) / NULLIF(COUNT(*),0), 2
    ) AS record_evaluation_coverage_pct
FROM dq_demo_record_scores;
~~~

Kết quả:

| records_total | fully_evaluated_records | provisional_records | naive_penalty_total | issue_penalty_total | naive_mean_all | issue_mean_all | issue_mean_full_only | record_evaluation_coverage_pct |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **12** | **9** | **3** | **315** | **285** | **73,75** | **76,25** | **73,33** | **75,00** |

Điểm all-record **76,25 chỉ mang tính minh họa**, vì ba record vẫn có rule chưa đánh giá. Một hệ thống yêu cầu score cuối chỉ trên record đủ điều kiện phải có policy rõ ràng; không được hiển thị `76,25 = chất lượng chắc chắn của toàn bộ 12 record`.

### 15.2. Vì sao SQL lấy MAX theo issue mà không dùng COUNT(DISTINCT rule_id)?

`COUNT(DISTINCT rule_id)` cho O04 là **2**, vì hai rule khác nhau. `COUNT(DISTINCT issue_id)` cho O04 là **1**, vì đã có cùng một issue được xác minh. Nhưng nếu dùng `COUNT(DISTINCT issue_id)` trên toàn dataset mà issue ID **không unique toàn cục**, có nguy cơ gộp nhầm issue từ hai record. Vì thế grain của bài là **`(record_id,issue_id)`**.

Không thể thay `MAX(penalty)` bằng `SUM(DISTINCT penalty)`: nếu hai issue độc lập tình cờ có cùng trọng số, `SUM(DISTINCT)` sẽ **xóa nhầm một issue**. Phải **khử trùng theo định danh vấn đề trước**, rồi mới chọn hàm tổng hợp.

## 16. Java 17: tái lập 84 lượt chấm và điểm theo issue

Chương trình sau dùng Java 17, nhập **12 record**, **7 rule** và **23 ngoại lệ** (15 FAIL, 8 NOT_EVALUATED). Những cặp không có ngoại lệ được coi là PASS **chỉ vì manifest của bài quy định toàn bộ 84 lượt chấm đã tồn tại**. Không áp giả định này khi đọc log sản xuất có thể thiếu hàng do job lỗi.

Chương trình dùng:

- `Map<Key, Override>` để tra outcome theo record–rule.
- `Map<IssueKey,Integer>` để tính **mức phạt lớn nhất trong cùng issue**.
- `Set<String>` để đếm **record bị ảnh hưởng**.
- `Map<String,Integer>` để tổng hợp penalty theo record.
- `skipCount` để báo `PROVISIONAL`.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.IntStream;

public final class DeduplicatedQualityScoring {
    enum Outcome { PASS, FAIL, NOT_EVALUATED, UNKNOWN }

    record Rule(String id, String dimension, int penalty) {}
    record Key(String recordId, String ruleId) {}
    record IssueKey(String recordId, String issueId) {}

    record RuleOverride(
        String recordId,
        String ruleId,
        Outcome outcome,
        String issueId
    ) {}

    static RuleOverride fail(
            String record, String rule, String issue) {
        return new RuleOverride(
            record, rule, Outcome.FAIL, issue);
    }

    static RuleOverride skip(String record, String rule) {
        return new RuleOverride(
            record, rule, Outcome.NOT_EVALUATED, null);
    }

    static int get(Map<String, Integer> map, String key) {
        return map.getOrDefault(key, 0);
    }

    public static void main(String[] args) {
        List<String> records = IntStream.rangeClosed(1, 12)
            .mapToObj(n -> String.format(
                Locale.ROOT, "O%02d", n))
            .toList();

        List<Rule> rules = List.of(
            new Rule("R01", "COMPLETENESS", 15),
            new Rule("R02", "VALIDITY", 15),
            new Rule("R03", "VALIDITY", 30),
            new Rule("R04", "ACCURACY", 35),
            new Rule("R05", "REFERENTIAL", 20),
            new Rule("R06", "UNIQUENESS", 25),
            new Rule("R07", "TIMELINESS", 5)
        );

        List<RuleOverride> overrides = List.of(
            fail("O02","R01","I02_AMT_MISSING"),
            skip("O02","R02"),
            skip("O02","R03"),
            skip("O02","R04"),

            fail("O03","R02","I03_AMT_NEG"),
            skip("O03","R03"),
            skip("O03","R04"),

            fail("O04","R03","I04_UNIT"),
            fail("O04","R04","I04_UNIT"),

            fail("O05","R04","I05_RECON"),

            fail("O06","R05","I06_REF"),
            fail("O06","R07","I06_LATE"),

            fail("O07","R06","I07_DUP"),

            fail("O08","R05","I08_REF"),
            fail("O08","R06","I08_DUP"),
            fail("O08","R07","I08_LATE"),

            fail("O09","R03","I09_LIMIT"),
            fail("O09","R04","I09_RECON"),

            fail("O11","R01","I11_AMT_MISSING"),
            skip("O11","R02"),
            skip("O11","R03"),
            skip("O11","R04"),

            fail("O12","R07","I12_LATE")
        );

        Map<Key, RuleOverride> overridesByKey = new HashMap<>();
        for (RuleOverride override : overrides) {
            Key key = new Key(
                override.recordId(), override.ruleId());
            if (overridesByKey.putIfAbsent(key, override)
                    != null) {
                throw new IllegalArgumentException(
                    "Duplicate rule outcome: " + key);
            }
            if (override.outcome() == Outcome.FAIL
                    && override.issueId() == null) {
                throw new IllegalArgumentException(
                    "Confirmed FAIL requires issue ID");
            }
        }

        int plannedChecks = 0, passChecks = 0;
        int failChecks = 0, skipChecks = 0;
        Set<String> impactedRecords = new HashSet<>();
        Map<String, Integer> naivePenalties =
            new HashMap<>();
        Map<String, Integer> skipsByRecord =
            new HashMap<>();
        Map<IssueKey, Integer> maxPenaltyByIssue =
            new LinkedHashMap<>();

        for (String record : records) {
            for (Rule rule : rules) {
                plannedChecks++;
                Key key = new Key(record, rule.id());
                RuleOverride override = overridesByKey.get(key);
                Outcome outcome = override == null
                    ? Outcome.PASS : override.outcome();

                switch (outcome) {
                    case PASS -> passChecks++;
                    case FAIL -> {
                        failChecks++;
                        impactedRecords.add(record);
                        naivePenalties.merge(
                            record, rule.penalty(), Integer::sum);
                        IssueKey issue = new IssueKey(
                            record, override.issueId());
                        maxPenaltyByIssue.merge(
                            issue, rule.penalty(), Math::max);
                    }
                    case NOT_EVALUATED -> {
                        skipChecks++;
                        skipsByRecord.merge(
                            record, 1, Integer::sum);
                    }
                    case UNKNOWN -> throw
                        new IllegalStateException(
                            "Resolve UNKNOWN separately");
                }
            }
        }

        // Cộng phạt từ các issue phân biệt.
        Map<String, Integer> issuePenalties =
            new HashMap<>();
        for (var entry : maxPenaltyByIssue.entrySet()) {
            issuePenalties.merge(
                entry.getKey().recordId(),
                entry.getValue(),
                Integer::sum);
        }

        int totalNaiveScore = 0;
        int totalIssueScore = 0;
        int fullyEvaluatedCount = 0;
        int fullIssueScoreSum = 0;

        for (String record : records) {
            int naive = Math.max(
                0, 100 - get(naivePenalties, record));
            int issueAware = Math.max(
                0, 100 - get(issuePenalties, record));
            int skips = get(skipsByRecord, record);
            String status = skips == 0
                ? "FULLY_EVALUATED" : "PROVISIONAL";

            totalNaiveScore += naive;
            totalIssueScore += issueAware;
            if (skips == 0) {
                fullyEvaluatedCount++;
                fullIssueScoreSum += issueAware;
            }

            System.out.printf(Locale.ROOT,
                "%s naive=%d issue_aware=%d skips=%d status=%s%n",
                record, naive, issueAware, skips, status);
        }

        int planned = records.size() * rules.size();
        if (planned != plannedChecks ||
                plannedChecks !=
                    passChecks + failChecks + skipChecks) {
            throw new IllegalStateException(
                "Rule count reconciliation failed");
        }

        System.out.printf(Locale.ROOT,
            "checks=%d PASS=%d FAIL=%d SKIP=%d "
                + "issues=%d impacted_records=%d/%d%n",
            plannedChecks, passChecks, failChecks,
            skipChecks, maxPenaltyByIssue.size(),
            impactedRecords.size(), records.size());

        System.out.printf(Locale.ROOT,
            "evaluation_coverage=%.2f%% "
                + "check_pass_rate=%.2f%% "
                + "affected_record_rate=%.2f%%%n",
            100.0 * (passChecks+failChecks) / plannedChecks,
            100.0 * passChecks / (passChecks+failChecks),
            100.0 * impactedRecords.size() / records.size());

        System.out.printf(Locale.ROOT,
            "mean_naive=%.2f mean_issue=%.2f "
                + "mean_issue_full_only=%.2f "
                + "full_records=%d/%d%n",
            totalNaiveScore / (double) records.size(),
            totalIssueScore / (double) records.size(),
            fullIssueScoreSum / (double) fullyEvaluatedCount,
            fullyEvaluatedCount, records.size());
    }
}
~~~

Đầu ra rút gọn:

~~~text
O01 naive=100 issue_aware=100 skips=0 status=FULLY_EVALUATED
O02 naive=85 issue_aware=85 skips=3 status=PROVISIONAL
O03 naive=85 issue_aware=85 skips=2 status=PROVISIONAL
O04 naive=35 issue_aware=65 skips=0 status=FULLY_EVALUATED
O05 naive=65 issue_aware=65 skips=0 status=FULLY_EVALUATED
O06 naive=75 issue_aware=75 skips=0 status=FULLY_EVALUATED
O07 naive=75 issue_aware=75 skips=0 status=FULLY_EVALUATED
O08 naive=50 issue_aware=50 skips=0 status=FULLY_EVALUATED
O09 naive=35 issue_aware=35 skips=0 status=FULLY_EVALUATED
O10 naive=100 issue_aware=100 skips=0 status=FULLY_EVALUATED
O11 naive=85 issue_aware=85 skips=3 status=PROVISIONAL
O12 naive=95 issue_aware=95 skips=0 status=FULLY_EVALUATED
checks=84 PASS=61 FAIL=15 SKIP=8 issues=14 impacted_records=10/12
evaluation_coverage=90.48% check_pass_rate=80.26% affected_record_rate=83.33%
mean_naive=73.75 mean_issue=76.25 mean_issue_full_only=73.33 full_records=9/12
~~~

### 16.1. Vì sao dùng `Map<IssueKey,Integer>`?

Giá trị penalty được **gộp bằng `Math.max` trên đúng khóa `(record_id,issue_id)`**, nên:

- O04 với R03/R04 cùng I04_UNIT cho một penalty **35**.
- O09 có I09_LIMIT và I09_RECON cho hai penalty **30 + 35**.
- O06 có I06_REF và I06_LATE cho **20 + 5**.
- O08 có ba issue cho **20 + 25 + 5**.

Nếu dùng `Map<String,Integer>` chỉ theo `record_id` rồi lấy MAX, chương trình sẽ **che issue độc lập**. Nếu dùng `Map<String,Integer>` chỉ theo `issue_id` và issue ID có thể bị tái sử dụng giữa nguồn/record, chương trình sẽ **gộp nhầm các record khác nhau**.

### 16.2. Mở rộng cho dữ liệu lớn

Ví dụ dùng `List` và `Map` trong RAM; production cần:

- Lưu normalized **rule evaluation table** theo `run_id, record_id, rule_id, rule_version`.
- Giữ **issue linkage** trong bảng riêng để quản trị nhiều–nhiều, không dựa vào biến tạm trong code.
- Bảo đảm **idempotency** khi retry/replay: cùng một finding không được cộng hai lần.
- Cho phép `UNKNOWN`, `SKIPPED`, `FAILED_TO_EXECUTE` theo manifest thay vì mặc định PASS khi thiếu event.
- Dùng batch SQL, incremental aggregation hoặc stream processing có khóa, nhưng phải có chiến lược **retract/correct** khi issue link được sửa.
- Theo dõi **version của trọng số và scope**; thay một trọng số không được làm sửa ngầm điểm đã chốt.
- Có bộ **golden test cases** với issue trùng, issue độc lập, NULL, cross-dimension, retry, late arrival và bản sửa hồi tố.

## 17. Thiết kế schema quản trị liên kết finding–issue

Khi hệ thống lớn hơn bài tập, không nên chỉ nhét `issue_id` vào từng dòng kết quả rồi không có lịch sử review.

Một mô hình quan hệ có thể có:

~~~text
dq_rule_evaluation
  (evaluation_id, run_id, record_id, rule_id, rule_version,
   outcome, evaluated_at, reason_code, evidence_ref)

dq_issue
  (issue_id, issue_grain, record_id, issue_type,
   status, confirmed_at, confirmed_by,
   owner, root_cause_id, correction_ref)

dq_finding_issue_link
  (evaluation_id, issue_id, link_status,
   link_reason, evidence_ref, linked_at, link_version)

dq_score
  (record_id, data_snapshot_id, score_policy_version,
   rule_catalog_version, issue_link_snapshot_id,
   known_score, score_status, evaluated_at, result_version)
~~~

### 17.1. Vì sao dùng bảng liên kết riêng?

Một finding có thể:

- Được gắn nhầm vào issue trong lúc review đầu tiên.
- Bị tách thành **hai issue độc lập** sau điều tra.
- Được xác minh là triệu chứng cùng một issue khác.
- Bị đánh dấu `FALSE_ALARM` vì rule config sai.
- Cần lưu **các mốc thay đổi** chứ không ghi đè lịch sử.

Nếu mapping finding–issue thay đổi, score cần được **tính lại từ snapshot issue link** mới và tạo `result_version`. Không sửa điểm đã công bố mà không biết việc score thay do **dữ liệu đổi**, **rule đổi**, **trọng số đổi** hay **grouping đổi**.

### 17.2. Khóa định danh phải đúng grain

Trong ví dụ, `record_id` là duy nhất trong một dataset. Trong thực tế một `order_id` có thể lặp theo tenant/source, hoặc một đơn có nhiều phiên bản CDC.

Một khóa an toàn hơn:

\[
(\text{data\_snapshot},\text{tenant},\text{source},
\text{business\_key},\text{record\_version}).
\]

`issue_id` phải được tạo trong **namespace rõ ràng**, hoặc dùng `(record_key,local_issue_id)` để tránh va chạm. Nếu đánh giá theo entity (khách hàng) thay vì raw record, phải nói rõ khi nào hai record nguồn cùng một entity được tính một lần.

**Không có khóa cố định nào đúng cho mọi pipeline**. Hãy chọn theo mục tiêu: score bản ghi, score thực thể, score partition, score bảng hay score hệ thống.

## 18. Chấm điểm theo dimension mà không nhân đôi tác động

Nhiều mô hình chấm điểm muốn có sáu điểm riêng cho completeness, validity, accuracy, consistency, uniqueness và timeliness, sau đó có một **overall score**.

Điều này hợp lý nếu có hợp đồng rõ:

1. **Điểm từng dimension** giải thích quy tắc nào vi phạm chiều ấy.
2. **Overall score** không tự cộng từng dimension như thể chúng độc lập.
3. Các issue **cross-dimension** được liên kết để tránh phạt lặp theo cùng một tác động.
4. Các issue **thực sự độc lập** vẫn phải được thể hiện.

Ví dụ I04_UNIT tạo R03/Validity và R04/Accuracy. Dashboard vẫn có thể hiển thị:

~~~text
O04 — Validity: R03 FAIL
O04 — Accuracy: R04 FAIL
O04 — Unique issue: I04_UNIT
O04 — Overall penalty (issue-aware): 35
~~~

Nếu overall score được định nghĩa bằng trung bình trọng số các dimension, một issue cross-dimension **có thể ảnh hưởng hai thành phần**, nhưng đó là **một mô hình khác** với issue-aware MAX ở bài. Không được tuyên bố nó không đếm trùng trừ khi weight, các ràng buộc tương quan và tác động đã được đánh giá/kiểm thử.

### 18.1. Weighting theo dimension không được đặt tùy ý

Ví dụ một thang score:

\[
S_{\mathrm{overall}}=\sum_{d=1}^{D}\alpha_d\,S_d,
\quad
\alpha_d\ge0,\quad\sum_d\alpha_d=1.
\]

Đây là **trung bình trọng số**, không đảm bảo loại bỏ overlap giữa các dimension. Nếu một issue khiến hai \(S_d\) cùng giảm, overall score cũng giảm qua cả hai chiều. Việc đó **có thể phù hợp nếu đo tác động khác nhau**, nhưng nếu chỉ là hai biểu hiện của cùng một sai lệch thì cần xem lại mô hình.

Một cách thay thế là **issue-aware penalty** như mục 8, kết hợp bảng mô tả **dimension coverage** để vừa có điểm tổng hợp không phạt trùng vấn đề đã biết, vừa không làm mất thông tin phân tích.

## 19. Tác động nghiệp vụ: số tiền không được cộng theo số finding

Một sai lầm tương tự xảy ra khi tổng hợp **giá trị tài chính bị ảnh hưởng**.

Giả sử I04_UNIT làm lệch số tiền **2.000.000 VND** trên O04:

- R03 phát hiện vượt hạn mức, ghi `estimated_impact_vnd=2.000.000`.
- R04 phát hiện sai đối soát, cũng ghi `estimated_impact_vnd=2.000.000`.

Nếu cộng theo finding, dashboard sẽ báo **4.000.000 VND** dù chỉ có **một khoản sai lệch đã được xác minh**. Cần tính theo **issue/business object hoặc tập giao dịch không trùng**, không theo số rule.

Ngược lại, O08 có ba issue: tham chiếu khách hàng, trùng business key và nạp trễ. **Không thể cộng ba “impact” tùy tiện** nếu cùng một số tiền đang bị phơi nhiễm ở cả ba. Trước khi tổng hợp, phải xác định:

- Grain của ảnh hưởng: hóa đơn, dòng tiền, khách hàng, báo cáo hay sự cố?
- `impact_type`: sai lệch tiền, độ trễ, rủi ro tuân thủ hay số entity?
- Một số tiền đã được tính ở issue nào khác chưa?
- Có **phần giao giữa các tập đối tượng** bị ảnh hưởng không?
- Giá trị là **thiệt hại đã thực hiện**, **exposure**, **ước lượng** hay **mức độ nghiêm trọng**?
- Bằng chứng và mức độ chắc chắn có cho phép cộng hay không?

Với dữ liệu high-stakes, nên giữ nhiều chỉ số tác động **theo đơn vị riêng** thay vì gán một risk score “tổng tiền” không có chứng cứ.

## 20. Hậu quả của việc thêm hoặc bỏ một quy tắc

Một quality score không nên tăng/giảm bất ngờ chỉ vì catalog có thêm rule **gần giống rule cũ**.

Ví dụ:

- V1: O04 FAIL R03, mức phạt 30 → điểm 70.
- V2 thêm R04 cũng phát hiện **cùng I04_UNIT**, mức phạt 35.
- Naive sum: điểm tụt xuống **35** dù lỗi gốc không đổi.
- Issue-aware MAX: điểm từ 70 xuống **65**, do policy cho phép dùng **mức phạt lớn hơn của rule mới**.

Kết quả issue-aware **vẫn thay đổi**. Điều đó nhắc rằng mô hình `MAX rule weight per issue` **không bất biến tuyệt đối trước thêm rule**; nó chỉ tránh **cộng hai penalty**. Muốn điểm giữ nguyên khi thêm một detector tương đương, cần quản trị **issue severity độc lập với số rule**, ví dụ một bảng mức phạt theo `issue_type` đã được data owner duyệt.

### 20.1. Mô hình nâng cao: penalty theo loại issue

Một lựa chọn:

\[
\mathrm{Penalty}(r,i)
= \mathrm{SeverityWeight}(\mathrm{issue\_type}(i)),
\]

thay vì \(\max w_{rule}\). Ví dụ `WRONG_CURRENCY_UNIT` có penalty cố định 35 bất kể một hay năm rule phát hiện. Khi thêm rule tương đương, **điểm không đổi** nếu issue type/severity và chứng cứ không đổi.

Đánh đổi:

- Phải có **taxonomy issue type** và tiêu chí severity.
- Có thể cần trọng số theo **mức ảnh hưởng thực tế** của từng trường hợp.
- Trường hợp chưa xác định issue type không thể tự trừ một mức phạt chính xác.
- Thay taxonomy/weight phải có version, migration và backtesting.

**Chọn một mô hình nhất quán cho từng KPI.** Không đổi từ max-per-rule sang type-weight trong cùng chuỗi thời gian mà không ghi điểm gãy phương pháp.

## 21. Giám sát chất lượng của chính hệ thống chấm điểm

Một dashboard nên báo **nhiều lớp KPI** thay vì chỉ một số 76,25.

| KPI | Định nghĩa | Điều cần cảnh giác |
|---|---|---|
| **Planned check count** | Số record × rule cần chạy theo manifest | Thay rule catalog làm mẫu số đổi |
| **Rule evaluation coverage** | PASS + FAIL / planned checks | Rule bị skip hoặc job không chạy |
| **Failed-check count** | Tổng FAIL theo run, rule, scope | Số finding có thể tăng vì thêm detector |
| **Distinct issue count** | Distinct (record, issue) confirmed | Phụ thuộc chất lượng liên kết issue |
| **Affected-record count/rate** | Distinct record có FAIL / record áp dụng | Không cộng theo dimension |
| **Rule overlap rate** | Số cặp co-FAIL, same-issue vs distinct-issue | Tín hiệu governance, không tự hợp nhất |
| **Provisional-score share** | Record có skip/unknown / total | Điểm cao nhưng chưa chấm đủ |
| **Naive vs issue-aware delta** | Trung bình hoặc tổng penalty chênh do grouping | Tăng mạnh có thể do rule trùng |
| **Unlinked finding rate** | FAIL chưa được gán issue xác nhận / FAIL | Không phạt theo issue nếu thiếu bằng chứng |
| **Issue-link correction rate** | Liên kết issue bị tách/gộp sau review | Chất lượng quy trình adjudication |
| **Score distribution drift** | P50/P90, phân phối theo nhóm/phiên bản | Điểm thay do dữ liệu hay phương pháp? |
| **Critical issue coverage** | Issue nghiêm trọng được review/đánh giá / expected | Tránh bỏ sót trường hợp nguy hiểm |
| **Root incident duplication** | Nhiều ticket về cùng root cause | Phân loại incident, không xóa record issues |
| **Downstream retest rate** | Correction đã được kiểm tra lại / correction áp dụng | Bảo vệ ảnh hưởng sau sửa |

**Không dùng riêng `average_score` để quyết định pipeline đạt.** Một score cao có thể che một lỗi trọng yếu trên nhóm nhỏ. Cần có **hard gate** cho một số rule quan trọng theo policy, ví dụ không publish dữ liệu thanh toán khi business key trùng hoặc không xác định được tài khoản hưởng tiền.

### 21.1. Bất thường trong scoring có thể là lỗi đo lường

Nếu score trung bình đột ngột tăng sau khi thêm rule:

- Có thể rule phụ đang bị **NOT_EVALUATED** trên nhiều dòng.
- Có thể issue-linking vừa gộp sai các lỗi độc lập.
- Có thể một chiều quality bị loại khỏi scope mà không cập nhật mẫu số.
- Có thể nguồn mất partition chứa nhiều record lỗi.
- Có thể một correction đã làm chất lượng thật tốt lên.
- Có thể thay `score_policy_version`, `rule_version`, `weight_version` hoặc `baseline cohort`.

Hãy đối chiếu **population, coverage, distinct issues, rule outcomes và scoring version** trước khi tuyên bố chất lượng cải thiện.

## 22. Quy trình vận hành từ rule FAIL tới điểm công bố

~~~mermaid
flowchart TD
    A["Snapshot dữ liệu + expected rule manifest"] --> B["Chạy rule theo dependency"]
    B --> C["PASS / FAIL / NOT_EVALUATED / UNKNOWN"]
    C --> D["Lưu mọi evaluation có version và evidence"]
    D --> E["Nhận diện finding trùng/suspected issue"]
    E --> F{"Chứng cứ đủ để nhóm?"}
    F -- "Có" --> G["Approved issue links + issue_id"]
    F -- "Chưa" --> H["PENDING_LINK / provisional score"]
    G --> I["Tổng hợp penalty theo từng issue"]
    I --> J["Giữ issue độc lập cùng record"]
    J --> K["Điểm, coverage và KPI theo nhiều grain"]
    H --> K
    K --> L["Review tác động/owner và hard gates"]
    L --> M["Publish versioned result + audit"]
    M --> N["Correction/backfill + re-evaluation"]
~~~

Một triển khai thực tế nên có các checkpoint:

1. **Preflight data contract:** đúng grain, source, cohort, schema và thời điểm đánh giá.
2. **Execution manifest:** biết chính xác rule nào bắt buộc trên record nào.
3. **Dependency handling:** `NOT_EVALUATED` và `UNKNOWN` có reason, không nhập nhằng với PASS.
4. **Finding preservation:** mọi FAIL có `rule_id`, evidence, version; không xóa sau khi nhóm.
5. **Issue adjudication:** cùng issue phải có thẩm quyền/tiêu chí, có thể tách/gộp và audit.
6. **Score policy:** công thức, penalty, cap, unknown handling, phạm vi hard gate được phê duyệt.
7. **Aggregates:** công bố failed checks, issues, affected records, coverage, score riêng.
8. **Impact review:** không cộng trùng số tiền hoặc số đối tượng theo finding.
9. **Versioned publish:** lưu đầy đủ snapshot, issue link version, score version.
10. **Correction/retest:** sửa nguồn, không sửa điểm cho đẹp; kiểm tra lại downstream.
11. **Drift monitoring:** theo dõi tỷ lệ skip, overlap, unlinked issue và phân phối điểm qua các kỳ.
12. **Rollback/restatement:** có thể dựng lại điểm cũ khi sửa link hoặc thay trọng số.

## 23. Bài tập thực hành

Một kho dữ liệu chấm **8 bản ghi** với **5 rule**. Mức phạt của các rule:

| Rule | Ý nghĩa | Penalty |
|---|---|---:|
| A | Giá trị bắt buộc có mặt | 15 |
| B | Giá trị đúng miền | 20 |
| C | Số tiền khớp tham chiếu | 30 |
| D | Không trùng business key | 25 |
| E | Đến đúng SLA | 10 |

Hợp đồng: A là điều kiện trước của B/C; nếu A FAIL, B/C **NOT_EVALUATED**. Các issue đã được reviewer xác nhận. Những rule **không liệt kê** là PASS.

| Record | FAIL | NOT_EVALUATED | Issue mapping đã xác nhận |
|---|---|---|---|
| **X1** | — | — | — |
| **X2** | A | B, C | I2_MISSING |
| **X3** | B, C | — | **Cùng I3_UNIT** |
| **X4** | B, C | — | **I4_DOMAIN và I4_RECON** riêng |
| **X5** | D | — | I5_DUP |
| **X6** | D, E | — | **I6_DUP và I6_LATE** riêng |
| **X7** | — | — | — |
| **X8** | E | — | I8_LATE |

Dùng chính sách:

\[
S_{naive}(r)=\max(0,100-\sum_{\mathrm{FAIL}}w),
\qquad
S_{issue}(r)
=\max(0,100-\sum_i\max_{e\in i}w_e).
\]

**Câu hỏi**

1. Có bao nhiêu rule evaluations **dự kiến** cho 8 record?
2. Đếm PASS, FAIL và NOT_EVALUATED.
3. Có bao nhiêu **affected records** và tỷ lệ trên tất cả record?
4. Có bao nhiêu **record-level issues** đã xác nhận sau khi loại trùng đúng nghĩa?
5. Tính **rule evaluation coverage** và **check pass rate** với mẫu số thích hợp.
6. Tính naive score và issue-aware score cho **X3**.
7. Tính naive score và issue-aware score cho **X4**. Vì sao hai kết quả không được giống X3?
8. Tính điểm issue-aware của **X6**. Vì sao không chỉ lấy `MAX(25,10)`?
9. Tính hai điểm trung bình trên cả 8 record, nêu giới hạn diễn giải.
10. Có bao nhiêu record được chấm đủ 5 rule? Điểm issue-aware trung bình của nhóm đó là bao nhiêu?
11. Nếu cùng một incident ETL làm X2 và X3 gặp lỗi, có được giảm **affected records** từ 2 xuống 1 không?
12. Nếu thêm một rule F có penalty 35 và nó phát hiện lại **cùng I3_UNIT** ở X3, naive score X3 đổi ra sao? Issue-aware MAX đổi ra sao?
13. Vì sao dùng `SUM(DISTINCT penalty)` là sai khi hai issue độc lập có penalty bằng nhau?
14. Viết phác thảo SQL tính `COUNT(DISTINCT record_id)` và `COUNT(DISTINCT (record_id,issue_id))` từ bảng FAIL; nêu cách không bỏ record PASS.
15. Liệt kê ít nhất **10 metadata** để có thể tái lập điểm nếu rule catalog và grouping cùng thay đổi.

### 23.1. Đáp án gợi ý

**Câu 1–5**

- Planned evaluations = \(8\times5=\boxed{40}\).
- FAIL: X2 có 1; X3 có 2; X4 có 2; X5 có 1; X6 có 2; X8 có 1 ⇒ **9 failed checks**.
- NOT_EVALUATED: X2 có B/C ⇒ **2**.
- PASS = \(40-9-2=\boxed{29}\).
- Affected records: X2, X3, X4, X5, X6, X8 = **6/8 = 75%**.
- Distinct record issues: X2=1, X3=1, X4=2, X5=1, X6=2, X8=1 ⇒ **8 issues**.
- Rule evaluation coverage = \((29+9)/40=38/40=\boxed{95\%}\).
- Check pass rate = \(29/(29+9)=29/38\approx\boxed{76{,}32\%}\).

**Câu 6.** X3 có B=20 và C=30 cùng I3_UNIT: naive = \(100-20-30=\boxed{50}\); issue-aware = \(100-\max(20,30)=\boxed{70}\).

**Câu 7.** X4 có B=20 và C=30 nhưng **hai issue**: naive = **50**, issue-aware cũng **50**. Không nhóm theo rule pair; phải theo chứng cứ của từng record.

**Câu 8.** X6 có D=25 và E=10 là **hai issue độc lập**: issue-aware = \(100-25-10=\boxed{65}\). Lấy max toàn record sẽ che lỗi còn lại.

**Câu 9.** Bảng điểm:

| Record | Naive score | Issue-aware score | Độ phủ |
|---|---:|---:|---|
| X1 | 100 | 100 | Full |
| X2 | 85 | 85 | **Provisional** vì B/C chưa chấm |
| X3 | 50 | 70 | Full |
| X4 | 50 | 50 | Full |
| X5 | 75 | 75 | Full |
| X6 | 65 | 65 | Full |
| X7 | 100 | 100 | Full |
| X8 | 90 | 90 | Full |
| **Tổng** | **615** | **635** | 1 provisional |

Do đó naive mean \(=615/8=\boxed{76{,}875}\); issue-aware mean \(=635/8=\boxed{79{,}375}\). Có thể hiển thị **76,88** và **79,38**, nhưng một trong tám record có rule chưa được đánh giá, nên tổng thể vẫn có giới hạn chứng nhận.

**Câu 10.** Có **7/8 record được chấm đủ**. Tổng điểm issue-aware nhóm full \(=635-85=550\), trung bình \(550/7\approx\boxed{78{,}57}\).

**Câu 11.** **Không.** Hai record vẫn bị ảnh hưởng. Incident root cause có thể là một, nhưng impacted record = 2. Nếu muốn score entity thay vì record, phải có định nghĩa entity/khóa riêng, không tự giảm record count.

**Câu 12.** Thêm F=35 phát hiện I3_UNIT: naive X3 từ 50 xuống \(100-20-30-35=\boxed{15}\). Issue-aware MAX từ 70 xuống \(100-\max(20,30,35)=\boxed{65}\). Điều này chứng minh MAX-per-issue tránh cộng trùng nhưng **không hoàn toàn bất biến trước thêm rule có trọng số lớn hơn**; muốn bất biến phải thiết kế penalty theo issue type/severity cố định.

**Câu 13.** Nếu hai issue độc lập cùng bị phạt 20, `SUM(DISTINCT penalty)=20` thay vì 40, xóa nhầm một issue. Phải nhóm theo **`(record_id,issue_id)`** rồi cộng penalty, không distinct theo giá trị số.

**Câu 14.** Từ bảng `rule_evals` đã lưu đủ PASS/FAIL/SKIP:

~~~sql
SELECT
    COUNT(DISTINCT record_id) FILTER (
        WHERE outcome = 'FAIL'
    ) AS affected_records,
    COUNT(DISTINCT (record_id,issue_id)) FILTER (
        WHERE outcome = 'FAIL'
    ) AS distinct_record_issues,
    COUNT(*) FILTER (
        WHERE outcome = 'FAIL'
    ) AS failed_checks
FROM rule_evals;
~~~

Đây là **phác thảo** cho ba metric. Trong production phải lấy **tổng record từ manifest/record scope**, không chỉ từ bảng `FAIL`, để những record X1/X7 không biến mất khỏi mẫu số. Lưu `NOT_EVALUATED` và `UNKNOWN` riêng.

**Câu 15.** Ví dụ `run_id`, `data_snapshot_id`, `record_id`, `tenant_id`, `source_system`, `rule_id`, `rule_version`, `rule_catalog_version`, `outcome`, `reason_code`, `issue_id`, `issue_link_status`, `issue_link_version`, `evidence_ref`, `weight_policy_version`, `rule_penalty`, `score_formula_version`, `evaluation_manifest_id`, `evaluated_at`, `owner`, `result_version`, `supersedes_result_id`.

## 24. Checklist triển khai

- [ ] Đã chốt **grain** cần đo: rule evaluation, failed check, issue, record, entity và root incident.
- [ ] Đã có **manifest** quy tắc bắt buộc, tránh coi hàng log không xuất hiện là PASS.
- [ ] Đã phân biệt **PASS, FAIL, NOT_EVALUATED, UNKNOWN** và ghi reason/coverage.
- [ ] Đã kiểm soát **rule dependency** để lỗi điều kiện trước không lan thành nhiều FAIL giả.
- [ ] Đã giữ nguyên **mọi finding** dù chúng cùng issue, có drill-down theo rule.
- [ ] Đã dùng **chứng cứ/thẩm quyền** để xác nhận issue link, không auto-merge vì co-failure.
- [ ] Đã bảo toàn **các issue độc lập trên cùng record**.
- [ ] Đã chọn score formula/weights/cap có **version và phê duyệt**.
- [ ] Đã tính đúng **15 failed checks, 14 issues, 10 impacted records** trong golden example.
- [ ] Đã công bố **độ phủ rule và record**, không che score provisional.
- [ ] Đã tránh cộng unique record counts từ nhiều dimension để thành số global.
- [ ] Đã tránh cộng **trùng impact** theo finding hoặc incident khi đo ảnh hưởng.
- [ ] Đã có **idempotency, lineage, snapshot/as-of, run/issue/score version**.
- [ ] Đã giám sát **overlap, unlinked findings, skip rate và score drift**.
- [ ] Đã có **correction, backfill, rollback và restatement** thay vì ghi đè điểm lịch sử.

## 25. Ghi nhớ

- **Một FAIL không nhất thiết là một lỗi nghiệp vụ riêng.** Nhiều rule có thể phát hiện cùng một issue.
- **Một record có nhiều FAIL không nhất thiết chỉ có một issue.** Những lỗi độc lập phải giữ riêng, không auto-merge theo rule pair.
- **NOT_EVALUATED/UNKNOWN không phải PASS hay FAIL.** Đúng dependency giúp tránh nhân bản lỗi và bảo vệ độ phủ đánh giá.
- Phân biệt **failed checks**, **distinct (record,issue)**, **affected records** và **root incidents**; mỗi chỉ số có grain/mẫu số riêng.
- Trong ví dụ 12 record × 7 rule, có **84 lượt dự kiến, 61 PASS, 15 FAIL, 8 NOT_EVALUATED, 14 issue và 10 record bị ảnh hưởng**.
- Điểm naive trừ mọi FAIL cho trung bình **73,75**; điểm issue-aware dùng **MAX penalty theo từng issue** cho trung bình minh họa **76,25**, nhưng còn ba record provisional.
- **Không dùng `SUM(DISTINCT penalty)`**, `MAX penalty per record` hay `COUNT DISTINCT rule` để thay cho khử trùng issue có bằng chứng.
- Dashboard theo dimension vẫn hiển thị đủ các finding; **overall record count** dùng UNION để không đếm cùng record nhiều lần.
- Khi dữ liệu, rule, trọng số hoặc mapping issue thay đổi, phải có **snapshot, version, provenance và khả năng tái lập**.

Trong **DATA_QUALITY**, tránh tính trùng lỗi giữa nhiều quy tắc không có nghĩa làm báo cáo ít cảnh báo hơn, mà là **giữ nguyên thông tin đo lường trong khi tổng hợp đúng đơn vị nghiệp vụ**. Một hệ thống chấm điểm đáng tin vừa giải thích được **quy tắc nào thất bại**, vừa chỉ ra **bao nhiêu vấn đề phân biệt và bản ghi thực sự bị ảnh hưởng**, phân biệt **lỗi đã biết với kiểm tra chưa thể thực hiện**, và quản lý score cùng chứng cứ. Cách làm này giúp các chỉ số về **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** phản ánh chất lượng thực thay vì số lượng quy tắc được cấu hình.
