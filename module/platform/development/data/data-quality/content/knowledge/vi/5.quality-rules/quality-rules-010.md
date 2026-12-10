# Đánh giá báo sai và bỏ sót của quy tắc

> **Chương:** Quy tắc chất lượng  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Đánh giá một quy tắc phát hiện lỗi dữ liệu có **báo sai** (*false positive*) hay **bỏ sót** (*false negative*) hay không; thiết lập tập đối chứng, tính chỉ số, điều chỉnh ngưỡng và giám sát chất lượng quy tắc bằng SQL/Java. Đánh giá phải đặt trong ngữ nghĩa, phạm vi dữ liệu và thời điểm được xác nhận.

## 1. Một cảnh báo không đồng nghĩa một lỗi dữ liệu

Hệ thống bán hàng có một quy tắc: “Nếu đơn hàng `PAID` nhưng không tìm thấy giao dịch `CAPTURED` trong bảng thanh toán thì cảnh báo.” Quy tắc chạy mỗi 5 phút và báo 300 đơn nghi vấn.

Trong 300 đơn:

- Một số đơn thực sự được đánh dấu `PAID` khi tiền chưa được thu.
- Một số đơn đã thu tiền, nhưng dữ liệu từ cổng thanh toán **đến muộn**.
- Một số đơn dùng phương thức thanh toán khác, không có bản ghi `CAPTURED` ở cổng đang kiểm.
- Một số đơn đang chờ chứng từ hoặc dữ liệu đối chiếu, nên chưa thể kết luận.

Nếu chặn ngay tất cả đơn bị cảnh báo, hệ thống sẽ loại nhiều đơn hợp lệ (**báo sai**). Nếu nới điều kiện quá mức để không còn cảnh báo, hệ thống có thể để đơn sai lọt vào báo cáo (**bỏ sót**).

Vấn đề cốt lõi không chỉ là quy tắc có phát hiện trường hợp lạ hay không, mà là **quy tắc dự đoán lỗi có khớp với trạng thái thực tế đã được xác minh hay không**. Đây là một hoạt động đo chất lượng của **bộ kiểm tra**, khác với việc trực tiếp đo tỷ lệ bản ghi lỗi trong dữ liệu.

## 2. Định nghĩa báo sai, bỏ sót và quy ước nhãn

Để tránh nhầm dấu dương/âm, trong bài này quy ước:

- **Dương tính (*positive*)** = quy tắc **cảnh báo rằng bản ghi có lỗi**.
- **Âm tính (*negative*)** = quy tắc **không cảnh báo lỗi** sau khi đã thực sự kiểm.
- **Nhãn thực tế (*ground truth*)** = trạng thái lỗi/không lỗi đã được xác nhận độc lập theo **cùng định nghĩa, phạm vi và thời điểm**.

Khi đó:

| Kết quả quy tắc | Thực tế **có lỗi** | Thực tế **không lỗi** |
| --- | --- | --- |
| **Cảnh báo lỗi** (`FLAG`) | **TP – True Positive**: phát hiện đúng | **FP – False Positive**: báo sai |
| **Không cảnh báo** (`CLEAR`) | **FN – False Negative**: bỏ sót | **TN – True Negative**: không báo đúng |

**Báo sai (FP)**: quy tắc cho rằng dữ liệu sai, nhưng bằng chứng nghiệp vụ đáng tin xác nhận dữ liệu hợp lệ. Ví dụ cổng thanh toán đã thu tiền nhưng bản đối soát chưa được đồng bộ đến lúc chạy rule.

**Bỏ sót (FN)**: quy tắc cho rằng dữ liệu không có lỗi, trong khi đối chứng độc lập xác nhận vi phạm. Ví dụ một đơn `PAID` nhưng không có giao dịch thu tiền; rule bỏ qua vì kiểm nhầm `AUTHORIZED` như `CAPTURED`.

**Đúng dương tính (TP)** và **đúng âm tính (TN)** là hai trường hợp dự đoán phù hợp với bằng chứng. Chỉ đếm `TP/FP/FN/TN` khi **đã có nhãn đối chứng rõ ràng**; nếu chưa đủ bằng chứng thì chưa được gán một trong bốn ô.

### 2.1. Không đánh đồng ba trạng thái kết luận với bảng nhầm lẫn

Trong vận hành, kết quả của mỗi rule có thể là:

| Trạng thái runtime | Ý nghĩa | Có đưa vào TP/FP/FN/TN ngay không? |
| --- | --- | --- |
| `FLAG` | Rule đánh dấu nghi vấn có lỗi; có thể đối chiếu nhãn | **Có**, nếu có nhãn thực tế `ERROR` hoặc `OK`. |
| `CLEAR` | Rule đã kiểm và không đánh dấu lỗi | **Có**, nếu có nhãn thực tế `ERROR` hoặc `OK`. |
| `INSUFFICIENT_DATA` | Chưa đủ dữ liệu để áp dụng hoặc kết luận | **Không**; phải báo riêng và kiểm lại sau. |
| `NOT_APPLICABLE` | Bản ghi ngoài phạm vi của rule theo điều kiện đã xác nhận | **Không**; cần kiểm tính đúng của điều kiện loại trừ. |
| `EXECUTION_ERROR` | Rule chưa chạy đúng do timeout, lỗi truy cập hoặc lỗi hạ tầng | **Không**; đây là lỗi thực thi, cần báo riêng. |

`CLEAR` **không** đồng nghĩa `NOT_APPLICABLE`: `CLEAR` là kết quả của một rule **đã chạy trên đối tượng thuộc phạm vi**, còn `NOT_APPLICABLE` nghĩa là rule không được yêu cầu đánh giá trường hợp đó.

Tương tự, một giá trị `NULL` có thể là `FAIL` chắc chắn đối với quy tắc `order_id` bắt buộc, nhưng lại tạo `INSUFFICIENT_DATA` cho phép so sánh `amount >= 0` nếu giá trị số tiền còn thiếu. Cần thiết kế các rule độc lập và giữ lý do riêng.

## 3. Tính chỉ số từ bảng nhầm lẫn

Giả sử tập đối chứng có **2.000** đơn thuộc phạm vi rule, đã xác minh độc lập rằng có 100 đơn sai và 1.900 đơn đúng. Bộ kiểm tạo kết quả:

| | Thực tế sai | Thực tế đúng | Tổng |
| --- | ---: | ---: | ---: |
| Rule cảnh báo `FLAG` | TP = 80 | FP = 90 | 170 |
| Rule không cảnh báo `CLEAR` | FN = 20 | TN = 1.810 | 1.830 |
| **Tổng** | **100** | **1.900** | **2.000** |

Các phép đo:

| Chỉ số | Công thức | Kết quả | Giải thích |
| --- | --- | ---: | --- |
| **Precision** (*độ chính xác cảnh báo*) | `TP / (TP + FP)` | `80/170 ≈ 47,06%` | Trong các cảnh báo, bao nhiêu trường hợp là lỗi thật? |
| **Recall / Sensitivity / TPR** (*độ nhạy*) | `TP / (TP + FN)` | `80/100 = 80%` | Trong các lỗi thật, rule tìm được bao nhiêu? |
| **False positive rate (FPR)** | `FP / (FP + TN)` | `90/1900 ≈ 4,74%` | Trong các bản ghi đúng, bao nhiêu bị báo nhầm? |
| **False negative rate (FNR)** | `FN / (FN + TP)` | `20/100 = 20%` | Trong các lỗi thật, bao nhiêu bị bỏ sót? |
| **Specificity / TNR** | `TN / (TN + FP)` | `1810/1900 ≈ 95,26%` | Trong các bản ghi đúng, bao nhiêu không bị báo sai? |
| **Accuracy** (*độ đúng phân loại*) | `(TP + TN) / (TP + FP + FN + TN)` | `1890/2000 = 94,5%` | Tỷ lệ dự đoán đúng trên toàn tập đối chứng có nhãn. |
| **F1-score** | `2TP / (2TP + FP + FN)` | `160/270 ≈ 59,26%` | Trung bình điều hòa của precision và recall. |

Các mẫu số bằng 0 phải trả **không xác định** (`NULL` hoặc tương đương), không tự gán 0% hay 100%. Ví dụ không có bất kỳ cảnh báo nào thì precision là `0/0`: không thể suy luận rằng mọi cảnh báo đều chính xác.

### 3.1. Vì sao accuracy 94,5% vẫn có thể chưa phù hợp?

Chỉ 5% dữ liệu là lỗi thật (`100/2000`). Một bộ kiểm **luôn luôn nói “không lỗi”** sẽ có accuracy `1900/2000 = 95%`, cao hơn 94,5%, nhưng **recall bằng 0%** và bỏ sót cả 100 lỗi.

Vì vậy, khi tỷ lệ lỗi thật thấp, `accuracy` dễ tạo cảm giác tốt giả. Đối với rule quan trọng liên quan thanh toán, doanh thu, khóa đơn hoặc thông tin bắt buộc, cần chú trọng **recall, FP, chi phí xử lý cảnh báo, tác động của FN và tỷ lệ chưa đánh giá**.

### 3.2. Đừng nhầm accuracy của rule với accuracy của dữ liệu

`precision = 47,06%` **không có nghĩa** 47,06% đơn hàng đúng hay 52,94% đơn hàng sai. Nó nói rằng **trong 170 cảnh báo**, 80 được xác nhận có lỗi. Tỷ lệ lỗi thật trên **tập đối chứng** là `100/2000 = 5%`. Muốn suy rộng tỷ lệ lỗi về toàn bộ dữ liệu nguồn phải xác nhận phương pháp lấy mẫu và độ bao phủ.

Các công thức trên cũng giả định các nhãn đối chứng là đúng và cùng định nghĩa với rule; nếu nguồn đối chứng sai hoặc lệch thời điểm, chỉ số sẽ đánh giá sai bộ kiểm.

## 4. Xây dựng tập đối chứng đáng tin

Đây thường là phần khó nhất. Không có tập nhãn đúng, kết luận về FP/FN chỉ là phỏng đoán.

### 4.1. Chốt định nghĩa lỗi trước khi gán nhãn

Với quy tắc thanh toán, cần xác nhận:

1. `PAID` nghĩa là **đã thu tiền thực tế** (*captured*) hay mới được chấp thuận (*authorized*)?
2. Những phương thức thanh toán nào phải có sự kiện `CAPTURED` từ cổng được kiểm? Có hình thức chuyển khoản trực tiếp, ví nội bộ hoặc COD không?
3. Bản ghi đơn và giao dịch tham chiếu được so tại **thời điểm nào**? Có thể có hoàn tiền hoặc hủy sau thu tiền không?
4. Hệ thống tham chiếu nào là nguồn chuẩn? Watermark đã bao phủ tới thời điểm yêu cầu chưa?
5. Một đơn có thể có nhiều giao dịch/đợt thu tiền không? Quy tắc so tổng số tiền hay chỉ sự tồn tại của một giao dịch?

Một cảnh báo có thể là FP **do rule sai**, hoặc do nhãn tham chiếu bị gán sai. Hai khả năng đòi cách xử lý khác nhau. Tập đối chứng phải lưu **nguồn chứng cứ, mốc thời gian, quy tắc gán nhãn và người chịu trách nhiệm**.

### 4.2. Lấy mẫu đủ cả hai phía

**Chỉ kiểm thủ công các dòng bị cảnh báo sẽ không đo được FN**: phần `CLEAR` chưa được kiểm nên không biết có bao nhiêu lỗi thực sự bị bỏ lọt.

Quy trình gán nhãn nên:

- Chọn cả `FLAG` **và** `CLEAR`; chọn các nguồn, tenant, kỳ thời gian, trạng thái và nhóm rủi ro khác nhau.
- Ưu tiên **mẫu ngẫu nhiên xác suất** nếu muốn suy rộng tỷ lệ về toàn quần thể; với lỗi hiếm có thể lấy mẫu phân tầng/oversampling nhóm nghi vấn nhưng phải lưu xác suất chọn mẫu để tính chỉ số có trọng số.
- Có dữ liệu cố ý chứa các ca biên: `NULL`, giá trị 0, thanh toán nhiều lần, đơn đến muộn, giao dịch hoàn tiền, đồng tiền khác, trạng thái chuyển tiếp.
- Khi cần, cho hai người kiểm độc lập rồi phân xử mâu thuẫn; quản lý nhãn `UNRESOLVED` thay vì ép chọn `ERROR` hoặc `OK`.
- Giữ một tập đối chứng **chưa dùng để tinh chỉnh rule** nhằm đánh giá sau khi điều chỉnh ngưỡng, tránh chọn ngưỡng quá khớp mẫu.

**Lưu ý sai lệch chọn mẫu:** nếu lấy 100 cảnh báo và 100 dòng không cảnh báo một cách chủ động, tỷ lệ `TP/(TP+FP)` trên tập 200 này có thể **không phản ánh precision của toàn bộ hệ thống**, vì phần trăm `FLAG` đã bị thay đổi bởi cách lấy mẫu. Khi biết xác suất chọn từng nhóm, dùng các số đếm có trọng số và báo sai số phù hợp. Nếu không biết, chỉ công bố chỉ số trên tập kiểm mẫu.

### 4.3. Bằng chứng chưa đủ: không được ép vào bốn ô

Các bản ghi phải được loại khỏi **mẫu số của confusion matrix đã xác minh** khi:

- Dữ liệu đối soát còn đến muộn hoặc watermark chưa phủ thời điểm.
- Chưa rõ thay đổi ngữ nghĩa đã có hiệu lực hay chưa.
- Bản ghi nằm ngoài phạm vi rule nhưng chưa xác minh điều kiện loại trừ.
- Nguồn nhãn mâu thuẫn, chưa có kết luận cuối cùng.
- Phép kiểm bị timeout/chưa chạy.

Tuy nhiên, **không được bỏ các trường hợp đó khỏi báo cáo**: theo dõi riêng số `UNRESOLVED`, tỷ lệ gán nhãn, số `INSUFFICIENT_DATA`, số rule không chạy, tuổi chờ và tỷ lệ xử lý lại. Độ tin cậy cao trên 5% dòng có nhãn chưa nói được gì về 95% còn lại.

## 5. Báo sai và bỏ sót theo sáu chiều chất lượng

| Chiều | Ví dụ FP (báo sai) | Ví dụ FN (bỏ sót) | Điều kiện xác minh |
| --- | --- | --- | --- |
| **Đầy đủ** | Báo thiếu `customer_id` ở đơn khách vãng lai hợp lệ. | Không phát hiện cả batch chưa tới vì chỉ kiểm `NULL` trên dòng đã nhận. | Grain, điều kiện bắt buộc, manifest và số dòng/khóa nguồn. |
| **Hợp lệ** | Cấm số tiền đơn bằng 0 dù có khuyến mại hợp lệ 100%. | Chỉ kiểm kiểu số mà bỏ qua tiền âm không được phép. | Đơn vị, miền giá trị và ngoại lệ có hiệu lực. |
| **Chính xác** | Cảnh báo chênh lệch doanh thu do so trước thuế với sau thuế. | Bỏ sót tính nhầm chiết khấu vì giá trị vẫn dương. | Công thức nghiệp vụ, tiền tệ, cùng kỳ và chứng từ chuẩn. |
| **Nhất quán** | Báo trạng thái thanh toán lệch khi nguồn thứ hai chưa đồng bộ. | Coi `AUTHORIZED` là `CAPTURED`, bỏ qua xung đột thật. | Mốc thời gian, watermark, ánh xạ trạng thái chuẩn. |
| **Duy nhất** | Báo trùng `order_id` hợp lệ trong bảng **event log** nhiều sự kiện/đơn. | Không phát hiện duplicate **xuyên batch** do chỉ nhóm theo từng batch. | Grain, khóa nghiệp vụ, phạm vi nguồn/tenant và version. |
| **Kịp thời** | Báo chậm ở ngày nghỉ khi nguồn không có lịch phát hành. | Không phát hiện pipeline ngừng ingest vì `MAX(ingested_at)` của tập rỗng không được xử lý. | Lịch nguồn, SLA, watermark, timezone và hoạt động thực tế. |

Bảng minh họa rằng FP/FN có thể phát sinh vì **rule quá rộng/quá hẹp, thiếu ngữ nghĩa, sai phạm vi, sai thời điểm hoặc sai thiết kế đo**. Không nên mặc định sửa biểu thức SQL mà chưa hiểu loại nguyên nhân.

## 6. Thiết kế rule giảm cảnh báo sai nhưng vẫn phát hiện lỗi

### 6.1. Tách phạm vi áp dụng, tiền đề, điều kiện và hậu quả

Ví dụ rule: “Đơn thanh toán qua cổng A có trạng thái `PAID` phải có giao dịch `CAPTURED`”.

| Thành phần | Quy tắc ví dụ |
| --- | --- |
| **Phạm vi** | `payment_method = 'GATEWAY_A'`, đơn đã đến giai đoạn phải đối soát. |
| **Tiền đề** | Mã giao dịch và mã đơn đã biết; dữ liệu cổng A đã đồng bộ đủ đến thời điểm đối soát. |
| **Điều kiện đạt** | Có bằng chứng thu tiền theo định nghĩa đã chốt, không chỉ `AUTHORIZED`. |
| **Ngoại lệ hợp lệ** | Phương thức không qua cổng A: `NOT_APPLICABLE`; hoặc chính sách giao dịch giá trị 0 được xác minh riêng. |
| **Thiếu bằng chứng** | Watermark chưa đủ, không lấy được nguồn tham chiếu: `INSUFFICIENT_DATA`. |
| **Vi phạm** | Đã đủ tiền đề và vẫn không có bằng chứng thu tiền: `FLAG`. |

Quy tắc chung như “`PAID` mà không có `CAPTURED` trong bảng mới nhất là lỗi” tạo nhiều FP vì bỏ qua thời gian, phương thức thanh toán và đặc tả nghiệp vụ. Nhưng nếu miễn trừ **mọi** đơn đang có trạng thái trung gian, hệ thống có thể tăng FN. Cần điều kiện **được xác nhận, có thời hạn và có chỉ số giám sát**.

### 6.2. Ngưỡng là một quyết định đánh đổi

Đối với kiểm bất thường số lượng giao dịch, rule có thể cảnh báo khi `abs(z_score) > threshold` hoặc khi một chỉ số vượt giới hạn đã hiệu chuẩn. Nếu hạ ngưỡng, thường sẽ tăng **recall** và số cảnh báo, đồng thời có thể tăng **FP**; nâng ngưỡng thường giảm FP nhưng tăng nguy cơ **FN**. Quan hệ này phải được **đo trên tập nhãn kiểm chứng**, không giả định nó luôn tuyến tính hoặc giống nhau giữa các nguồn.

| Cấu hình minh họa trên cùng tập đối chứng | TP | FP | FN | TN | Precision | Recall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Nhạy hơn | 90 | 180 | 10 | 1.720 | 33,33% | 90% |
| Trung bình | 80 | 90 | 20 | 1.810 | 47,06% | 80% |
| Chặt hơn | 60 | 30 | 40 | 1.870 | 66,67% | 60% |

Ba dòng có cùng 100 lỗi thật và 1.900 bản ghi không lỗi. Đây là **dữ liệu mô phỏng** minh họa đánh đổi, không phải kết quả benchmark. Cần chọn cấu hình theo mức độ trọng yếu và nguồn lực xử lý, không chọn chỉ vì một con số F1 cao nhất.

### 6.3. Chi phí FP và FN

| Loại sai | Hậu quả điển hình | Cách đo |
| --- | --- | --- |
| **FP** | Điều tra thủ công không cần thiết, chặn đơn đúng, tăng thời gian xuất bản, mất lòng tin vào cảnh báo. | Phút xử lý/cảnh báo sai, số dòng bị cách ly oan, thời gian ngừng pipeline. |
| **FN** | Sai báo cáo, sai doanh thu, dòng trùng lọt, vấn đề khách hàng không được xử lý. | Số lỗi lọt qua phát hiện hậu kiểm, giá trị tiền ảnh hưởng, thời gian tồn tại và khắc phục. |

Nếu có thể lượng hóa một cách hợp lý, chi phí kỳ vọng có thể dùng để so sánh cấu hình:

```text
estimated_decision_cost =
    FP * cost_per_false_alarm
    + FN * cost_per_missed_error
    + execution_cost
    + labeling_and_maintenance_cost
```

Ví dụ chi phí điều tra một FP là 10 phút, còn bỏ lọt một lỗi thanh toán cần xử lý trung bình 180 phút. Với cấu hình trung bình trong bảng: `90 × 10 + 20 × 180 = 4.500 phút` xử lý dự tính (chưa tính compute và chi phí cố định). Cấu hình nhạy hơn: `180 × 10 + 10 × 180 = 3.600 phút`; cấu hình chặt hơn: `30 × 10 + 40 × 180 = 7.500 phút`. Đây chỉ là ví dụ **theo giả định chi phí bằng phút**, không chứng minh mọi quy tắc nên chọn cấu hình nhạy nhất.

Các lỗi có tác động tài chính/nguy cơ rất khác nhau, nên có thể cần áp **ưu tiên theo severity**, thay vì cho mọi FN một chi phí như nhau. Cũng cần giới hạn tải đối soát và thời gian phát hành để một rule “rất nhạy” không tự làm ngưng toàn bộ hệ thống.

## 7. SQL PostgreSQL: đối chiếu kết quả rule với nhãn thật

Giả sử có hai bảng minh họa:

- `dq_predictions(run_id, rule_id, rule_version, record_key, outcome, evaluated_at)`, với `outcome IN ('FLAG', 'CLEAR', 'INSUFFICIENT_DATA', 'NOT_APPLICABLE')`; **một dòng trên mỗi `run_id + rule_id + rule_version + record_key`**.
- `dq_labels(label_set_id, record_key, truth, evidence_as_of)`, với `truth IN ('ERROR', 'OK', 'UNRESOLVED')`; **một nhãn cuối cùng trên mỗi `label_set_id + record_key`**.

Trong hệ thống nhiều nguồn, `record_key` nên bao gồm hoặc đi kèm `source_system`, `tenant_id` và phiên bản định danh cần thiết. Ví dụ tối giản này giả định khóa đã duy nhất đúng phạm vi và nhãn được gán theo cùng ngữ nghĩa/thời điểm của `run_id`.

### 7.1. Tách bốn ô và các trường hợp chưa thể tính

```sql
WITH compared AS (
    SELECT
        p.record_key,
        p.outcome,
        l.truth
    FROM dq_predictions AS p
    LEFT JOIN dq_labels AS l
      ON l.record_key = p.record_key
     AND l.label_set_id = :label_set_id
    WHERE p.run_id = :run_id
      AND p.rule_id = :rule_id
      AND p.rule_version = :rule_version
),
counts AS (
    SELECT
        COUNT(*) AS total_predictions,
        COUNT(*) FILTER (
            WHERE outcome = 'FLAG' AND truth = 'ERROR'
        ) AS tp,
        COUNT(*) FILTER (
            WHERE outcome = 'FLAG' AND truth = 'OK'
        ) AS fp,
        COUNT(*) FILTER (
            WHERE outcome = 'CLEAR' AND truth = 'ERROR'
        ) AS fn,
        COUNT(*) FILTER (
            WHERE outcome = 'CLEAR' AND truth = 'OK'
        ) AS tn,
        COUNT(*) FILTER (
            WHERE outcome = 'INSUFFICIENT_DATA'
        ) AS insufficient_predictions,
        COUNT(*) FILTER (
            WHERE outcome = 'NOT_APPLICABLE'
        ) AS not_applicable_predictions,
        COUNT(*) FILTER (
            WHERE outcome IN ('FLAG', 'CLEAR')
              AND (truth IS NULL OR truth = 'UNRESOLVED')
        ) AS predictions_without_final_label
    FROM compared
)
SELECT
    *,
    tp + fp + fn + tn AS verified_comparisons,
    ROUND(tp::numeric / NULLIF(tp + fp, 0), 4) AS precision,
    ROUND(tp::numeric / NULLIF(tp + fn, 0), 4) AS recall,
    ROUND(fp::numeric / NULLIF(fp + tn, 0), 4) AS fpr,
    ROUND(fn::numeric / NULLIF(fn + tp, 0), 4) AS fnr,
    ROUND((tp + tn)::numeric /
          NULLIF(tp + fp + fn + tn, 0), 4) AS accuracy,
    ROUND(2.0 * tp / NULLIF(2 * tp + fp + fn, 0), 4) AS f1
FROM counts;
```

Các biểu thức `:run_id`, `:rule_id`, `:rule_version`, `:label_set_id` là **tham số của ứng dụng**, không phải biến có sẵn của PostgreSQL. Khi chạy trực tiếp, dùng cách bind của driver/công cụ đang có.

Truy vấn vẫn trả số đếm bằng 0 khi chưa có dòng, và các tỷ lệ dùng `NULLIF` để trả `NULL` nếu mẫu số không hợp lệ. **Không** cộng `INSUFFICIENT_DATA`, `NOT_APPLICABLE` hoặc nhãn `UNRESOLVED` vào các ô TP/FP/FN/TN.

**Giới hạn quan trọng:** `LEFT JOIN` có thể nhân kết quả nếu `dq_labels` chứa nhiều nhãn cho cùng `record_key` hoặc `dq_predictions` có dòng lặp. Phải kiểm tính duy nhất và chốt nhãn cuối cùng theo quy trình trước khi tính confusion matrix. Truy vấn trên cũng chưa kiểm các **bản ghi hoàn toàn không có trong `dq_predictions`**, nên cần một phép đo bao phủ thực thi độc lập từ manifest nguồn.

### 7.2. Tách lỗi do mất bao phủ

Trước khi báo recall, phải biết rule có chạy trên đủ dữ liệu không:

```sql
SELECT
    p.run_id,
    p.rule_id,
    COUNT(*) AS prediction_rows,
    COUNT(DISTINCT p.record_key) AS distinct_record_keys,
    COUNT(*) FILTER (
        WHERE p.outcome = 'INSUFFICIENT_DATA'
    ) AS insufficient_rows
FROM dq_predictions AS p
WHERE p.run_id = :run_id
  AND p.rule_id = :rule_id
GROUP BY p.run_id, p.rule_id;
```

`COUNT(DISTINCT)` bỏ qua `NULL`, vì vậy phải kiểm riêng khóa rỗng/thiếu nếu `record_key` có thể chưa được cấp. So số bản ghi đã được đánh giá với **manifest tập phải đánh giá** và danh sách khóa nguồn để tìm bản ghi bỏ sót toàn bộ. Một bộ kiểm có recall 95% **trên những dòng đã chạy** vẫn có thể có độ bao phủ rất thấp nếu nó chỉ chạy trên 10% dòng nguồn.

### 7.3. Điều tra nguyên nhân theo nhóm

Nếu bảng nhãn và dự đoán có thêm `source_system`, `payment_method`, `event_date`, nên nhóm các chỉ số theo những chiều đó; nếu không, độ chính xác trung bình có thể che một nguồn riêng đang rất tệ.

Chỉ phân nhóm khi mỗi nhóm có **mẫu số đủ để diễn giải**; ví dụ 1/1 cảnh báo đúng không nên được diễn đạt như bằng chứng chắc chắn precision 100%. Báo số TP/FP/FN/TN cùng tỷ lệ và chú thích khi mẫu nhỏ. Nếu rule có nhiều ngưỡng, cần khóa cố định `rule_version` để kết quả theo thời gian không lẫn các phiên bản khác nhau.

## 8. Java 17: tính confusion matrix có xử lý chưa đủ dữ liệu

Ví dụ Java sau tổng hợp **một rule trên một tập kiểm**, với `Prediction` là kết quả của rule, `Truth` là nhãn thực tế. `null` ở `truth` tương đương chưa có nhãn cuối cùng.

```java
import java.util.List;
import java.util.Objects;

public final class RuleErrorMetrics {
    public enum Prediction {
        FLAG, CLEAR, INSUFFICIENT_DATA, NOT_APPLICABLE
    }
    public enum Truth { ERROR, OK, UNRESOLVED }

    public record LabeledResult(
        String recordKey, Prediction prediction, Truth truth
    ) {}

    public record Metrics(
        long tp, long fp, long fn, long tn,
        long insufficient, long notApplicable, long unlabeled,
        Double precision, Double recall, Double fpr, Double fnr,
        Double accuracy, Double f1
    ) {}

    public static Metrics calculate(List<LabeledResult> results) {
        Objects.requireNonNull(results, "results");
        long tp = 0, fp = 0, fn = 0, tn = 0;
        long insufficient = 0, notApplicable = 0, unlabeled = 0;

        for (LabeledResult item : results) {
            Objects.requireNonNull(item, "result");
            Prediction prediction = Objects.requireNonNull(
                item.prediction(), "prediction"
            );
            if (prediction == Prediction.INSUFFICIENT_DATA) {
                insufficient++;
                continue;
            }
            if (prediction == Prediction.NOT_APPLICABLE) {
                notApplicable++;
                continue;
            }
            Truth truth = item.truth();
            if (truth == null || truth == Truth.UNRESOLVED) {
                unlabeled++;
                continue;
            }
            if (prediction == Prediction.FLAG && truth == Truth.ERROR) {
                tp++;
            } else if (prediction == Prediction.FLAG && truth == Truth.OK) {
                fp++;
            } else if (prediction == Prediction.CLEAR &&
                       truth == Truth.ERROR) {
                fn++;
            } else if (prediction == Prediction.CLEAR &&
                       truth == Truth.OK) {
                tn++;
            }
        }

        long verified = tp + fp + fn + tn;
        return new Metrics(
            tp, fp, fn, tn, insufficient, notApplicable, unlabeled,
            ratio(tp, tp + fp),
            ratio(tp, tp + fn),
            ratio(fp, fp + tn),
            ratio(fn, fn + tp),
            ratio(tp + tn, verified),
            ratio(2 * tp, 2 * tp + fp + fn)
        );
    }

    private static Double ratio(long numerator, long denominator) {
        if (denominator == 0L) return null;
        return (double) numerator / denominator;
    }
}
```

Một số giới hạn cần xử lý khi đưa vào hệ thống thực:

- **Không có kiểm tra khóa lặp** trong đoạn Java này: trước khi tính, phải bảo đảm mỗi bản ghi/rule có một dự đoán và một nhãn cuối cùng, hoặc dùng `Map` với chính sách trùng rõ ràng.
- `INSUFFICIENT_DATA` và `NOT_APPLICABLE` được đếm **bất kể có nhãn hay không**; vì thế `unlabeled` chỉ đếm các dòng đã có `FLAG/CLEAR` nhưng thiếu nhãn. Không diễn giải `unlabeled` là tổng tất cả nhãn còn thiếu trên toàn pipeline.
- **Không tính được tỷ lệ sai trên dữ liệu chưa kiểm** bằng lớp này. Cần thêm manifest, số bản ghi kỳ vọng, số dự đoán và độ bao phủ gán nhãn.
- `Double null` thể hiện mẫu số không hợp lệ. Khi serialize JSON hoặc đẩy dashboard, nên hiển thị “Không đủ dữ liệu” thay vì thay bằng 0.
- Các giá trị đếm và chỉ số cần gắn `rule_id`, `rule_version`, `dataset_version`, mốc `as_of` và `label_set_id` trong metadata của run để tái lập.

### 8.1. Kiểm thử các tình huống biên

| Dữ liệu đầu vào | Kết quả cần kiểm |
| --- | --- |
| `FLAG + ERROR` | TP tăng 1. |
| `FLAG + OK` | FP tăng 1. |
| `CLEAR + ERROR` | FN tăng 1. |
| `CLEAR + OK` | TN tăng 1. |
| `INSUFFICIENT_DATA + bất kỳ nhãn nào` | Tăng `insufficient`, không tăng bốn ô. |
| `NOT_APPLICABLE` | Tăng `notApplicable`, phải kiểm chính sách phạm vi riêng. |
| `CLEAR + UNRESOLVED` | Tăng `unlabeled`, không suy ra TN hoặc FN. |
| Danh sách rỗng | Mọi số đếm 0; các tỷ lệ không có mẫu số nên `null`. |

Nếu rule phát cảnh báo theo **nhóm** thay vì theo bản ghi (ví dụ một nhóm khóa trùng), cần thay **đơn vị đánh giá** trong ground truth cho khớp: không lấy số nhóm cảnh báo chia cho số dòng đối chứng.

## 9. Theo dõi FP/FN trong pipeline

```mermaid
flowchart TD
    A["Chốt rule, grain, phạm vi và version"] --> B["Đánh giá dữ liệu đầu vào"]
    B --> C["Lưu FLAG / CLEAR / INSUFFICIENT / N/A"]
    C --> D["Tập đối chứng độc lập có nhãn"]
    D --> E["Ghép cùng khóa, thời điểm và ngữ nghĩa"]
    E --> F["Đếm TP / FP / FN / TN và nhóm chưa biết"]
    F --> G["Tính precision, recall, FPR, FNR, coverage"]
    G --> H["Phân tích FP/FN theo nguyên nhân và tác động"]
    H --> I["Điều chỉnh rule / ngưỡng, quản lý phiên bản"]
    I --> J["Đánh giá lại trên tập kiểm độc lập"]
    J --> K["Triển khai, giám sát và truy vết"]
    K --> B
```

Mỗi lần chạy nên lưu:

| Trường | Mục đích |
| --- | --- |
| `run_id`, `rule_id`, `rule_version` | Truy vết chính xác lần kiểm và cấu hình. |
| `source_system`, `dataset_version`, `grain`, `scope` | Giữ tử số/mẫu số cùng phạm vi. |
| `evaluation_time`, `reference_watermark` | Kiểm dữ liệu nguồn và đối chứng có cùng thời điểm hay không. |
| `label_set_id`, `label_version`, `label_coverage` | Nhận biết nhãn đối chứng lấy từ đâu, thay đổi thế nào và phủ bao nhiêu. |
| `TP/FP/FN/TN`, `insufficient`, `not_applicable`, `unlabeled` | Báo số đếm trước tỷ lệ. |
| `execution_status`, `duration_ms`, `bytes_scanned` | Phân biệt rule sai với lỗi chạy và chi phí. |
| `owner`, `reason_code`, `recheck_at` | Xác định người xử lý và mốc đánh giá lại. |

**Đo từ nhiều nguồn:** nên phân tích tỷ lệ theo nguồn, tenant, phân khúc và thời điểm. Nếu tập nhãn bị thay đổi cơ cấu nguồn qua hai tháng, precision toàn hệ thống có thể thay đổi dù chất lượng rule trong từng nguồn không đổi; cần xem lại tỷ trọng và mẫu số trước khi quy sự thay đổi cho bản thân rule.

### 9.1. Xử lý FP

Khi xác minh một cảnh báo sai:

1. Đối chiếu nhãn và rule theo cùng mốc thời gian; xác nhận không phải nguồn tham chiếu chưa cập nhật.
2. Kiểm **phạm vi/ngoại lệ hợp lệ**: đơn khách vãng lai, thanh toán ngoài cổng, số tiền 0, ngày không phát sinh giao dịch, event log nhiều phiên bản.
3. Xem lỗi kiểu dữ liệu, `NULL`, `JOIN` nhân dòng, timezone, đơn vị và quy tắc làm tròn.
4. Cập nhật điều kiện hoặc khoảng chờ theo quyết định nghiệp vụ; lưu phiên bản rule và kiểm xem thay đổi có tăng FN không.

Không sửa dữ liệu thật chỉ để cảnh báo biến mất. Nếu FP do nguồn gán nhãn sai, cần sửa quy trình đối chứng, không áp dụng miễn trừ sai cho rule đúng.

### 9.2. Xử lý FN

Khi phát hiện lỗi lọt từ báo cáo hậu kiểm, đối soát hoặc sự cố:

1. Xác nhận đây là lỗi thật và **rule đáng lẽ phải kiểm được** theo phạm vi và mốc đã cam kết.
2. Xác minh rule đã chạy trên bản ghi chưa, hay bản ghi **không được ingest** và bị bỏ khỏi tập kiểm.
3. Kiểm đường lọt: `NULL` bị loại khỏi `WHERE`, ngưỡng quá lỏng, thiếu nhánh trạng thái, `JOIN` sai, rule chỉ chạy theo batch, hoặc dữ liệu đến muộn/backfill.
4. Thêm ca kiểm hồi quy và đo lại **recall, precision, coverage, độ trễ phát hiện** trên tập đối chứng độc lập trước khi phát hành phiên bản mới.

**Bỏ sót ở cấp nguồn** (cả batch không tới) không thể chỉ tính bằng FN của các bản ghi có dự đoán. Cần kiểm completeness/freshness từ manifest, số khóa kỳ vọng, watermark và lịch chạy.

## 10. Quy trình lựa chọn và phát hành quy tắc

Một quy trình có thể vận hành:

1. **Định nghĩa lỗi và tác động:** ghi nghiệp vụ, grain, tập áp dụng, mức độ nghiêm trọng, đơn vị, thời gian và bên sở hữu.
2. **Profiling:** khảo sát dữ liệu thực, phân phối, tỷ lệ thiếu, tính duy nhất, ngoại lệ đã biết, độ trễ và các đoạn dữ liệu khó.
3. **Xây rule đầu tiên:** viết điều kiện có thể chạy bằng SQL/Java; phân tách `FLAG`, `CLEAR`, `INSUFFICIENT_DATA`, `NOT_APPLICABLE`.
4. **Lập đối chứng:** xác minh cả nhóm có và không bị cảnh báo; ghi nhãn theo nguồn đáng tin, mốc thời gian và phương án lấy mẫu.
5. **Đo và phân tích:** tính TP/FP/FN/TN, precision/recall/FPR/FNR, độ bao phủ, thời gian phát hiện và chi phí.
6. **Chọn ngưỡng theo rủi ro:** xác định recall tối thiểu, giới hạn cảnh báo sai, chi phí triage và SLA phát hành. Các ngưỡng ví dụ trong bài không phải ngưỡng mặc định.
7. **Kiểm phiên bản trên dữ liệu độc lập:** so trước/sau, lưu nguyên nhân thay đổi, duy trì hồi quy ca biên và nhóm nguồn hiếm.
8. **Giám sát khi vận hành:** theo dõi cảnh báo, bỏ sót phát hiện hậu kiểm, tỷ lệ chờ, lỗi thực thi, drift và thay đổi nguồn; đánh giá lại khi dữ liệu hoặc ngữ nghĩa thay đổi.

Khi rule phục vụ mục đích nghiêm trọng như ghi nhận doanh thu, duy nhất khóa thanh toán hay cấp dữ liệu cho quyết định lớn, nên quy định **điều kiện chặn/quarantine riêng**. Một rule `WARNING` có thể được phép báo cảnh báo và tiếp tục pipeline, còn rule `CRITICAL` có thể chặn xuất bản theo chính sách. Kết quả `FLAG` là bằng chứng về hành vi của **rule**, còn quyết định vận hành phải dựa trên mức rủi ro và mức tin cậy của bằng chứng.

## 11. Bài thực hành

### Bài 1 — Lập bảng nhầm lẫn

Trong 500 bản ghi có nhãn đối chứng xác nhận, có **40 lỗi thật**. Rule tìm đúng 30 lỗi và cảnh báo nhầm 25 bản ghi hợp lệ.

**Yêu cầu:** Tính TP, FP, FN, TN, precision, recall, FPR và accuracy.

**Đáp án:**

```text
TP = 30
FN = 40 - 30 = 10
FP = 25
TN = (500 - 40) - 25 = 435
precision = 30 / (30 + 25) ≈ 54.55%
recall = 30 / (30 + 10) = 75.00%
FPR = 25 / (25 + 435) ≈ 5.43%
accuracy = (30 + 435) / 500 = 93.00%
```

Đánh giá thêm: “Accuracy 93%” có đủ để nói rule phù hợp cho kiểm soát dữ liệu tài chính không? **Chưa đủ**, vì còn bỏ sót 10/40 lỗi (25% lỗi thật), và FP có thể gây tốn công hoặc chặn bản ghi đúng.

### Bài 2 — Khi không có nhãn cho dòng CLEAR

Một đợt có 1.000 dòng, rule cảnh báo 100 dòng, đã kiểm thủ công tất cả cảnh báo và thấy 70 lỗi thật, 30 báo sai. Còn 900 dòng `CLEAR` **chưa gán nhãn**.

**Hỏi:** Tính được precision chưa? Tính được recall hoặc FN chưa?

**Gợi ý:** Trong phạm vi 100 cảnh báo đã gán nhãn, `precision = 70/100 = 70%`. **Chưa tính được recall** vì không biết có bao nhiêu lỗi thật trong 900 dòng `CLEAR`. Không được tuyên bố `FN=0` hoặc `recall=100%`; cần lấy mẫu có phương pháp/đối soát phần không cảnh báo.

### Bài 3 — Ngưỡng và chi phí

Dùng ba cấu hình ở mục 6.2 và giả định xử lý FP mất 5 phút, xử lý FN mất 120 phút, bỏ qua chi phí chạy để so:

| Cấu hình | FP | FN | Chi phí dự tính |
| --- | ---: | ---: | ---: |
| Nhạy hơn | 180 | 10 | `180×5 + 10×120 = 2.100` phút |
| Trung bình | 90 | 20 | `90×5 + 20×120 = 2.850` phút |
| Chặt hơn | 30 | 40 | `30×5 + 40×120 = 4.950` phút |

**Hỏi:** Có nên luôn chọn cấu hình nhạy hơn không? **Không mặc nhiên**: còn phụ thuộc tải xử lý theo giờ, tần suất chạy, độ tin cậy của nhãn, mức độ nghiêm trọng từng FN và ngưỡng cảnh báo chấp nhận được.

### Bài 4 — Thiết kế rule có ngữ cảnh

Đề bài: viết một rule kiểm đơn `PAID` nhưng không có `CAPTURED`:

- Xác định chính xác `payment_method` thuộc phạm vi, thời điểm thanh toán và độ trễ tối đa chấp nhận.
- Chỉ ra điều kiện `FLAG`, `CLEAR`, `INSUFFICIENT_DATA` và `NOT_APPLICABLE`.
- Lập ít nhất bốn bản ghi thử: thanh toán thành công, chưa thu tiền thực, giao dịch đã thu nhưng đến muộn, hình thức không qua cổng.
- Thiết kế cách lấy đối chứng **cả dòng `FLAG` lẫn `CLEAR`** và ghi `label_set_id`.
- Đề xuất chỉ số theo ngày, nguồn và phiên bản: `TP/FP/FN/TN`, precision, recall, coverage, số chưa có nhãn, tuổi chờ và số trường hợp xuất bản bị chặn.

**Yêu cầu kiểm chứng:** Nếu watermark chưa bao phủ mốc `PAID`, không được gọi thiếu `CAPTURED` là `FLAG` chắc chắn. Nếu dữ liệu tham chiếu đã đủ và cùng ngữ nghĩa, sai khác đã được xác nhận phải được xử lý theo chính sách.

### Bài 5 — Nhận diện ngộ nhận

| Phát biểu | Đúng/Sai | Giải thích |
| --- | --- | --- |
| “Không có cảnh báo thì quy tắc không bỏ sót.” | **Sai** | Cần kiểm độc lập nhóm `CLEAR` và dữ liệu chưa được kiểm. |
| “Precision 90% nghĩa là 90% dữ liệu nguồn đúng.” | **Sai** | Đây là độ đúng của **cảnh báo**, không phải chất lượng tổng thể dữ liệu. |
| “`NULL` luôn là `INSUFFICIENT_DATA`.” | **Sai** | `NULL` ở trường bắt buộc có thể là `FAIL` chắc chắn. |
| “Chỉ gán nhãn các dòng bị cảnh báo có thể đo recall.” | **Sai** | Không biết FN ở nhóm không cảnh báo. |
| “Tập đối chứng phải cùng ngữ nghĩa và mốc thời gian.” | **Đúng** | Khác kỳ hoặc định nghĩa có thể tạo FP/FN giả. |
| “Nâng recall có thể tăng cảnh báo sai.” | **Đúng, thường gặp** | Cần đo đánh đổi theo ngưỡng và chi phí trên dữ liệu thực. |
| “Một job chạy thành công chứng minh rule đáng tin.” | **Sai** | Logic, phạm vi, nhãn và độ bao phủ có thể vẫn sai. |

## 12. Ghi nhớ

- **Báo sai (FP)** là cảnh báo lỗi khi thực tế hợp lệ; **bỏ sót (FN)** là không cảnh báo khi thực tế có lỗi. Chỉ khẳng định hai nhãn này khi có bằng chứng đối chứng đáng tin.
- **Precision** trả lời “cảnh báo có đúng không?”, **recall** trả lời “tìm được bao nhiêu lỗi thật?”, còn **FPR/FNR** cho biết nguy cơ báo sai/bỏ sót theo mẫu số thích hợp. `Accuracy` tổng quát có thể che nguy cơ khi lỗi hiếm.
- Phải đo **độ bao phủ rule và độ bao phủ gán nhãn**. `INSUFFICIENT_DATA`, `NOT_APPLICABLE`, nhãn chưa giải quyết và lỗi job không thể tự đưa vào bảng nhầm lẫn.
- Để giảm FP/FN, cần hiểu **ngữ nghĩa, grain, nguồn chuẩn, thời điểm, ngoại lệ, ngưỡng và chi phí tác động**; tinh chỉnh rule rồi kiểm lại trên tập đối chứng độc lập.
- Hệ thống DATA_QUALITY đáng tin kết hợp **profiling, quy tắc SQL/Java, đối soát, đo sáu chiều chất lượng, xử lý lỗi và giám sát pipeline**. Mọi kết luận phải đi kèm phạm vi, phiên bản, mẫu số và bằng chứng.
