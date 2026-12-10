# Phân biệt dữ liệu bất thường với dữ liệu sai thực tế

> **Chương:** Tính chính xác  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Phân biệt **dữ liệu bất thường** (*anomaly/outlier*) với **dữ liệu sai thực tế** (*inaccurate data*), xác định khi nào cần điều tra và khi nào đủ bằng chứng kết luận sai. Người học thực hành data profiling, phát hiện bất thường theo ngữ cảnh, đối soát nguồn chuẩn, đo báo sai/bỏ sót và triển khai quy trình xử lý bằng SQL/Java.

## 1. Vì sao một giá trị “lạ” chưa chắc là dữ liệu sai?

Giả sử một cửa hàng trực tuyến thường bán các đơn khoảng 100.000–500.000 VND. Hôm nay xuất hiện đơn **60.000.000 VND**. Một thuật toán phát hiện bất thường có thể gắn nhãn **nghi vấn** vì giá trị cao hơn đáng kể so với phân phối quen thuộc.

Nhưng có ít nhất ba khả năng:

1. **Đơn lớn hợp lệ:** khách doanh nghiệp mua số lượng lớn, giao dịch đã được xác minh.
2. **Dữ liệu sai thực tế:** giá trị đúng phải là 600.000 VND nhưng bộ chuyển đổi đơn vị hoặc phép nhân bị lỗi.
3. **Chưa đủ bằng chứng:** đơn có trạng thái mới, hệ thống đối soát chưa xác nhận giao dịch và chưa có chứng từ đầy đủ.

Ngược lại, một đơn có giá trị **199.000 VND** có thể rất “bình thường” trong phân phối, nhưng chứng từ đã chốt ghi **189.000 VND**. Đây là **sai thực tế** dù không có tín hiệu bất thường thống kê.

Do đó:

**Bất thường không đồng nghĩa sai; bình thường không đồng nghĩa đúng.**

Một hệ thống DATA_QUALITY tốt không dừng ở việc gắn cờ giá trị lạ. Nó cần **phân biệt tín hiệu để ưu tiên điều tra** với **kết luận chất lượng có bằng chứng**, đồng thời kết hợp kiểm đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời.

## 2. Định nghĩa và mối quan hệ giữa hai khái niệm

### 2.1. Dữ liệu bất thường (*anomaly*)

Một quan sát được gọi là **bất thường** nếu khác đáng kể so với **mô hình tham chiếu, tập so sánh hoặc quy luật được kỳ vọng**. Bất thường có thể dựa vào thống kê, quy tắc chuyên môn, mô hình học máy, thay đổi theo thời gian hoặc mối quan hệ giữa các biến.

Ví dụ: tổng tiền cao hơn nhiều so với đơn cùng phân khúc, số lượng hoàn tiền tăng đột biến, một đơn phát sinh giữa đêm dù kênh bán thường không hoạt động lúc đó.

Nhãn bất thường phụ thuộc **baseline, ngưỡng, phân khúc và thời điểm**. Nó là **tín hiệu ưu tiên kiểm chứng**, không phải chứng cứ đủ để khẳng định bản ghi sai.

### 2.2. Dữ liệu sai thực tế (*inaccurate data*)

Dữ liệu **không chính xác** khi giá trị được ghi nhận **không phản ánh đúng sự kiện, trạng thái hoặc đại lượng theo định nghĩa đã thống nhất**, được chứng minh bằng nguồn xác thực đủ tin cậy.

Ví dụ: một dòng đơn hàng ghi số tiền thanh toán 199.000 VND trong khi sổ giao dịch cuối kỳ xác nhận số tiền theo **cùng định nghĩa, đơn vị, kỳ và phạm vi** là 189.000 VND.

Để kết luận sai thực tế, cần trả lời:

- Ta đang đối soát **đại lượng nào**: giá niêm yết, tiền trước/ sau thuế, tiền cần thu, tiền thực thu, hay tiền sau hoàn?
- Dữ liệu được chốt tại **thời điểm nào**, có khoản giảm giá/hoàn tiền sau đó không?
- **Nguồn chuẩn** nào đáng tin và có đủ dữ liệu đến mốc đối soát chưa?
- Khóa ghép, nguồn, đơn vị tiền và grain có giống nhau không?
- Độ lệch có vượt **dung sai nghiệp vụ được phê duyệt** không?

Không có bằng chứng này, câu “sai thực tế” có thể chỉ là một phán đoán.

### 2.3. Bốn tình huống cơ bản

| | **Thực tế đúng** | **Thực tế sai** |
| --- | --- | --- |
| **Có tín hiệu bất thường** | **Cảnh báo giả về lỗi:** đơn B2B lớn hợp lệ, chương trình flash sale thật. | **Bất thường đồng thời sai:** tiền tăng gấp 100 lần do lỗi đơn vị. |
| **Không có tín hiệu bất thường** | **Bình thường và đúng:** đơn thông dụng khớp chứng từ. | **Lỗi bị bỏ sót bởi bộ phát hiện bất thường:** tiền sai nhỏ nhưng nằm trong phân phối quen thuộc. |

Bảng này chỉ dùng khi **thực tế đã được xác minh**. Nếu chưa đủ chứng cứ để biết đúng/sai, không ép dữ liệu vào một trong hai cột; phải giữ **`INSUFFICIENT_DATA`** hoặc trạng thái xác minh chưa hoàn tất.

### 2.4. Phân biệt với validity và consistency

| Loại kiểm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Validity** | Giá trị có nằm trong miền/khoảng/mã được phép không? | `total_amount_minor = -100` vi phạm rule tổng tiền đơn không âm. |
| **Anomaly detection** | Giá trị có khác mạnh so với phân phối/ngữ cảnh không? | Đơn 60 triệu giữa tập đơn thường 300 nghìn. |
| **Accuracy** | Giá trị có khớp bằng chứng về thực tế theo cùng ngữ nghĩa không? | Hóa đơn đã chốt ghi 600 nghìn, bản ghi ghi 60 triệu. |
| **Consistency** | Dữ liệu từ các nguồn có khớp nhau không? | Trạng thái đơn `PAID` nhưng trạng thái cổng thanh toán `AUTHORIZED`. |

Một **mâu thuẫn** giữa hai hệ thống chứng minh có sự khác biệt; để biết **bên nào sai**, cần thêm thông tin về nguồn chuẩn, watermark và ngữ nghĩa. Không được suy từ “hai hệ thống khác nhau” thành “hệ thống A sai” một cách tự động.

## 3. Nguyên nhân thường gây bất thường nhưng không sai

| Nguyên nhân | Tín hiệu dễ bị hiểu nhầm | Cách xác minh |
| --- | --- | --- |
| **Khách hàng/phân khúc khác biệt** | Đơn doanh nghiệp cao gấp nhiều lần đơn lẻ. | So với đơn cùng phân khúc B2B, số lượng và hợp đồng. |
| **Chiến dịch khuyến mại hoặc mùa vụ** | Số giao dịch tăng mạnh vào ngày mở bán. | Đối chiếu lịch chiến dịch và dữ liệu lịch sử cùng kỳ. |
| **Thay đổi sản phẩm/giá** | Giá bán mới vượt phân vị cũ. | Kiểm bảng giá phiên bản có hiệu lực, chứng từ và thông báo thay đổi. |
| **Phương thức/đơn vị đo khác nhau** | Tiền có vẻ quá lớn khi trộn VND với đồng tiền khác. | Chuẩn hóa đơn vị và tiền tệ trước khi so; không tự quy đổi thiếu tỷ giá/mốc. |
| **Sự kiện ngoại lệ hợp lệ** | Trả hàng, điều chỉnh sổ, số tiền âm. | Kiểm loại bản ghi và quy tắc nghiệp vụ theo grain. |
| **Nguồn đến muộn/backfill** | Đột biến bản ghi vào một giờ chạy. | So `occurred_at` với `ingested_at`, lịch batch và watermark. |
| **Nhóm nhỏ/hiếm** | Một mã khách chỉ xuất hiện vài lần. | Kiểm phân khúc và mẫu số, tránh kết luận từ tập quá ít. |

Một outlier có thể là thông tin hữu ích cho doanh nghiệp: khách hàng lớn bất thường có thể là một cơ hội hợp tác, doanh số ngày khai trương có thể cao thật. Tự xóa hoặc cắt mọi outlier để “làm sạch” có thể **làm sai dữ liệu đúng**.

## 4. Nguyên nhân dữ liệu sai nhưng không nổi bật thống kê

Một vài lỗi ít tạo ra giá trị cực đoan:

- **Sai nhỏ trong vùng bình thường:** tính nhầm 5.000 VND trên đơn 200.000 VND.
- **Hoán đổi giá trị:** hai khách có số tiền tương tự bị gán nhầm cho nhau.
- **Ghi nhầm khóa tham chiếu:** mã khách thuộc tập hợp hợp lệ nhưng trỏ đến người khác.
- **Lỗi lịch sử:** trạng thái thanh toán từ tuần trước bị giữ lại, vẫn là mã `PAID` hợp lệ.
- **Sai công thức có hệ thống:** toàn bộ đơn bị thiếu phí vận chuyển 10.000 VND; phân phối vẫn trông hợp lý.
- **Phân phối dữ liệu nguồn đã ô nhiễm:** nếu lỗi diễn ra trong phần lớn dữ liệu baseline, mô hình có thể coi sai lệch là “bình thường”.
- **Sai độ hạt (*grain*):** tổng tiền của từng dòng bị ghi thành tổng tiền đơn, nhưng vẫn trong khoảng cho phép.

Như vậy, thuật toán phát hiện bất thường **không thay thế được đối soát**, quản lý định nghĩa, kiểm khóa hay xác minh nguồn chuẩn.

## 5. Phân loại kết quả: tín hiệu phát hiện khác kết luận accuracy

Nên lưu **hai loại kết quả tách biệt** trên cùng đối tượng:

| Thuộc tính | Mã minh họa | Ý nghĩa |
| --- | --- | --- |
| `anomaly_signal` | `SUSPECT` | Giá trị bất thường theo bộ phát hiện, cần kiểm chứng. |
| `anomaly_signal` | `NOT_SUSPECT` | Bộ phát hiện **không đánh dấu**; chưa chứng minh đúng. |
| `anomaly_signal` | `NOT_SCORED` | Chưa đủ baseline/đầu vào để tính tín hiệu. |
| `accuracy_outcome` | `PASS` | Có đủ chứng cứ xác nhận giá trị đáp ứng rule accuracy. |
| `accuracy_outcome` | `FAIL` | Có đủ chứng cứ xác nhận khác biệt không được phép. |
| `accuracy_outcome` | `INSUFFICIENT_DATA` | Thiếu nguồn chuẩn, sai mốc so hoặc không đủ bằng chứng. |
| `accuracy_outcome` | `NOT_APPLICABLE` | Rule accuracy cụ thể không áp dụng cho bản ghi theo chính sách đã chốt. |
| `execution_status` | `SUCCEEDED`, `TIMED_OUT`, `SKIPPED` | Trạng thái thực thi kỹ thuật; không đồng nghĩa dữ liệu đúng/sai. |

Ví dụ, một đơn lớn bất thường có thể có `anomaly_signal = SUSPECT` nhưng `accuracy_outcome = PASS` sau khi đối soát đúng với chứng từ. Ngược lại, đơn bình thường về giá trị có thể `NOT_SUSPECT` nhưng `FAIL` khi số tiền không khớp.

### 5.1. Logic quyết định với bằng chứng

```mermaid
flowchart TD
    A["Bản ghi và ngữ cảnh nghiệp vụ"] --> B["Profiling và phát hiện bất thường"]
    B --> C{"Có tín hiệu nghi vấn?"}
    C -->|Có| D["Đưa vào hàng đợi kiểm chứng ưu tiên"]
    C -->|Không| E["Không cảnh báo; vẫn áp rule accuracy thiết yếu"]
    D --> F["Đối soát nguồn chuẩn và cùng thời điểm"]
    E --> F
    F --> G{"Nguồn và ngữ nghĩa đã đủ bằng chứng?"}
    G -->|Không| H["INSUFFICIENT_DATA + lý do + recheck"]
    G -->|Có| I{"Sai khác vượt dung sai được phê duyệt?"}
    I -->|Có| J["FAIL: dữ liệu sai đã xác nhận"]
    I -->|Không| K["PASS: đáp ứng rule accuracy"]
```

**Không có nhánh “không bất thường → đúng thực tế”.** Nếu không thể đối soát toàn bộ vì chi phí, cần quy định lấy mẫu/ưu tiên theo rủi ro và công bố rõ độ bao phủ. Với dữ liệu trọng yếu, không nên dùng detector bất thường làm bằng chứng duy nhất để phát hành.

### 5.2. Vì sao `INSUFFICIENT_DATA` quan trọng?

Giả sử trạng thái đơn là `PAID`, nhưng sự kiện thu tiền từ cổng thanh toán chưa đồng bộ đến thời điểm giao dịch. Không tìm thấy sự kiện tại lúc chạy **chưa chắc chứng minh đơn sai**.

- Rule về **độ chính xác trạng thái thanh toán**: `INSUFFICIENT_DATA` nếu thiếu watermark xác nhận nguồn đã đầy đủ.
- Rule về **độ kịp thời của nguồn thanh toán**: có thể `FAIL` riêng khi quá SLA đã cam kết.
- Khi cổng đã đủ dữ liệu và không có giao dịch được yêu cầu theo hợp đồng: có thể kết luận `FAIL` accuracy.

Đừng biến dữ liệu đến muộn thành cảnh báo sai, cũng đừng tự điền một giao dịch giả để mọi rule qua được.

## 6. Ví dụ xuyên suốt: đơn hàng và số tiền cần thu

Giả định một snapshot `orders_current` có **một dòng cho mỗi đơn hàng theo `source_system + order_id`** tại một kỳ đã chốt:

| Cột | Kiểu dự kiến | Ngữ nghĩa |
| --- | --- | --- |
| `batch_id` | text | Mã batch đang đo. |
| `source_system` | text | Nguồn đơn hàng. |
| `order_id` | text | Mã đơn trong nguồn. |
| `currency_code` | text | Đơn vị tiền, không mặc nhiên giống nhau giữa đơn. |
| `customer_segment` | text | Ví dụ `RETAIL`, `BUSINESS`. |
| `total_amount_minor` | bigint | **Số tiền phải thu đã chốt** theo đơn vị tiền nhỏ nhất, không phải tiền đã capture. |
| `accounting_date` | date | Ngày/kỳ kế toán để đối soát cùng định nghĩa. |
| `order_status` | text | Trạng thái của snapshot. |

Nguồn đối chiếu độc lập `reconciled_expected_amounts` cung cấp số tiền **phải thu đã chốt** theo cùng khóa, kỳ, tiền tệ và chính sách tính. Việc chỉ so với số tiền **thực thu** khi đơn chưa thu đủ hoặc đã hoàn tiền sẽ tạo FP nếu hai đại lượng không cùng nghĩa.

### 6.1. Tập dữ liệu minh họa

| Đơn | Phân khúc | Giá trị quan sát (VND) | Kỳ vọng đã đối soát (VND) | Tín hiệu bất thường | Kết luận accuracy |
| --- | --- | ---: | ---: | --- | --- |
| O101 | RETAIL | 290.000 | 290.000 | Không | `PASS` |
| O102 | BUSINESS | 60.000.000 | 60.000.000 | Có thể có nếu so nhầm với retail | `PASS` |
| O103 | RETAIL | 199.000 | 189.000 | Có thể không | `FAIL` |
| O104 | RETAIL | 35.000.000 | 350.000 | Có | `FAIL` |
| O105 | RETAIL | 450.000 | Chưa có chứng từ đã chốt | Không nhất thiết | `INSUFFICIENT_DATA` |
| O106 | RETAIL | 0 | 0 | Có thể lạ trong lịch sử | `PASS` nếu đơn 0 đồng được phép |

Những con số là **dữ liệu giả định để học**, không đại diện ngưỡng chuẩn của thị trường. Ngưỡng anomaly không xác định chính xác một bản ghi: cần thống kê theo loại đơn, mặt hàng, nguồn và mốc thời gian.

### 6.2. Một phát hiện có thể thuộc nhiều chiều chất lượng

Đơn O104 ghi 35.000.000 thay vì 350.000:

- **Validity:** nếu chính sách chỉ yêu cầu số tiền không âm, giá trị 35 triệu vẫn `PASS` rule không âm.
- **Anomaly:** có thể là `SUSPECT` vì lệch mạnh khỏi nhóm bán lẻ.
- **Accuracy:** `FAIL` nếu chứng từ đối soát xác nhận 350.000 theo cùng nghĩa.
- **Consistency:** nếu tổng tiền từ dòng hàng khác tổng đơn, có thể `FAIL` một rule nhất quán.

Mỗi nhãn phải giữ **`rule_id`, `rule_version`, phạm vi và chứng cứ**; không dùng một cờ `is_valid` chung để xóa các nguyên nhân khác nhau.

## 7. Cách phát hiện dữ liệu bất thường và giới hạn

### 7.1. Ngưỡng cố định từ nghiệp vụ

Ví dụ “không đơn bán lẻ nào được vượt hạn mức giao dịch 20 triệu theo hợp đồng kênh này”. Nếu đây là **ràng buộc đã được phê duyệt**, vượt 20 triệu có thể là **vi phạm rule nghiệp vụ**, không chỉ là anomaly.

Ngược lại, “giá trị trên 20 triệu là hiếm” chỉ tạo **tín hiệu nghi vấn**; chưa đủ để kết luận dữ liệu sai. Hai cách phát biểu không được đánh đồng.

### 7.2. Z-score

Với một tập so sánh được xác nhận phù hợp:

```text
z_score = (value - mean_of_peer_group) / stddev_of_peer_group
```

Giá trị có `|z_score| > 3` đôi khi được dùng làm ngưỡng cảnh báo sơ bộ. Nhưng:

- Chỉ là **ngưỡng minh họa**, không phải bằng chứng sai thực tế.
- Phân phối tiền đơn thường lệch phải, không nhất thiết gần phân phối chuẩn.
- Outlier mạnh có thể làm lệch mean và standard deviation.
- Nếu `stddev = 0`, không thể tính z-score theo công thức này.
- Phải so trong nhóm tương đồng và xét mùa vụ, biến động giá, chiến dịch.

Không tự đặt z-score thấp để “xóa lỗi”: threshold ảnh hưởng lớn đến FP/FN.

### 7.3. IQR (khoảng tứ phân vị)

Một lựa chọn đơn giản, thường bền vững hơn với outlier so với mean/stddev:

```text
Q1 = percentile_25
Q3 = percentile_75
IQR = Q3 - Q1
lower_fence = Q1 - 1.5 * IQR
upper_fence = Q3 + 1.5 * IQR

anomaly_signal =
    SUSPECT nếu value < lower_fence hoặc value > upper_fence
    NOT_SUSPECT nếu nằm trong khoảng
```

Hệ số **1,5** là quy ước sàng lọc thống kê, **không** phải ranh giới đúng/sai. Dữ liệu có đuôi dài hoặc hỗn hợp nhiều phân khúc có thể tạo rất nhiều cảnh báo hợp lệ. Với mẫu nhỏ hoặc `IQR = 0`, nên ghi rõ `NOT_SCORED` theo chính sách detector hoặc áp một mô hình thay thế đã được hiệu chuẩn.

### 7.4. Bất thường theo thời gian và quan hệ

- **Time series:** số đơn hoặc tỷ lệ lỗi tăng đột ngột theo giờ/ngày; cần xét lịch chạy, mùa vụ và chương trình marketing.
- **Tổ hợp thuộc tính:** đơn `RETAIL` mua 1 sản phẩm có giá trị cao vượt lịch sử, trong khi đơn `BUSINESS` tương tự là bình thường.
- **Quan hệ giữa trường:** `quantity * unit_price_minor` khác tổng dòng hàng; cần biết discount, tax và rounding trước khi gọi đây là lỗi.
- **Dữ liệu đa nguồn:** giao dịch thanh toán xuất hiện trong ledger nhưng đơn hàng không có; cần đối soát tiến độ nhận dữ liệu và khóa.
- **Thay đổi phân phối (*drift*):** tỷ lệ mã mới hay giá bán mới tăng; đây có thể là tín hiệu schema/business change chứ không chắc là lỗi.

Các phương pháp phức tạp như Isolation Forest hoặc mô hình học máy vẫn chịu cùng giới hạn: **điểm anomaly phản ánh sự khác biệt so với dữ liệu huấn luyện**, không phải xác suất “thực tế sai” nếu chưa được hiệu chuẩn với nhãn đáng tin.

## 8. Data profiling và baseline phải đúng ngữ cảnh

Trước khi chạy detector, hãy xác định:

| Câu hỏi | Quyết định cần có |
| --- | --- |
| **Một quan sát là gì?** | Đơn snapshot, dòng hàng, sự kiện thanh toán hay lần thay đổi trạng thái? |
| **Nhóm so sánh nào?** | Cùng `source_system`, `currency_code`, `customer_segment`, loại sản phẩm, chính sách. |
| **Khoảng thời gian baseline?** | 30 ngày gần đây, cùng thứ trong tuần hoặc mùa vụ; tránh trộn khi chính sách đổi. |
| **Bản ghi nào đủ tin làm baseline?** | Đã parse, đã loại lỗi kiểu/đơn vị, không chứa duplicate không hợp lệ; dùng snapshot đã chốt. |
| **Mẫu số tối thiểu?** | Bao nhiêu quan sát độc lập cần có để tính phân vị/độ lệch chuẩn hữu ích? |
| **Số bị thiếu xử lý thế nào?** | Đếm riêng `NULL`, không tự điền 0 để tính trung bình. |
| **Thời điểm và version của baseline?** | Lưu `baseline_version`, mốc dữ liệu và rule version để tái lập. |

Đặc biệt, không nên xây baseline bằng chính batch đang muốn phát hiện **lỗi hàng loạt**. Nếu một lỗi nhân 100 lần số tiền xảy ra trên hầu hết các bản ghi của batch, phân phối batch có thể “bình thường hóa” sự cố. Có thể kết hợp baseline lịch sử ổn định, quy tắc độc lập và đối soát.

### 8.1. Profiling đơn hàng theo nhóm

Giả sử `orders_current` là bảng snapshot theo đúng grain nói trên:

```sql
SELECT
    source_system,
    currency_code,
    customer_segment,
    COUNT(*) AS observed_rows,
    COUNT(*) FILTER (
        WHERE total_amount_minor IS NULL
    ) AS missing_amount_rows,
    MIN(total_amount_minor) AS min_amount_minor,
    MAX(total_amount_minor) AS max_amount_minor,
    AVG(total_amount_minor::numeric) AS avg_amount_minor,
    PERCENTILE_DISC(0.5) WITHIN GROUP (
        ORDER BY total_amount_minor
    ) AS median_amount_minor,
    COUNT(*) FILTER (
        WHERE total_amount_minor < 0
    ) AS negative_amount_rows
FROM orders_current
WHERE batch_id = :batch_id
GROUP BY source_system, currency_code, customer_segment;
```

Đây là **profiling**, chưa phải kết luận chính xác. `MIN/MAX/AVG` và percentile bỏ qua `NULL` trong phép tổng hợp; vẫn phải công bố số thiếu. `PERCENTILE_DISC` trả một giá trị thực đã xuất hiện, phù hợp biểu diễn tiền theo đơn vị nguyên; dùng `NUMERIC` nếu cần làm phép tính trên cận có hệ số thập phân.

Với nhóm có 1–2 bản ghi, median có thể tính được nhưng không đủ ổn định để chọn ngưỡng anomaly. Không nên gộp VND với USD hoặc B2B với retail rồi coi mọi giá trị xa trung bình là lỗi.

## 9. SQL PostgreSQL: gắn cờ anomaly riêng với kết luận accuracy

Các ví dụ giả định PostgreSQL và các bảng:

- `orders_current(batch_id, source_system, order_id, currency_code, customer_segment, total_amount_minor, accounting_date, order_status)`: snapshot đang kiểm, mỗi `(batch_id, source_system, order_id)` tối đa một dòng.
- `orders_baseline(source_system, currency_code, customer_segment, total_amount_minor, baseline_date, is_eligible)`: các đơn thuộc giai đoạn tham chiếu đã được sàng lọc.
- `reconciled_expected_amounts(source_system, order_id, accounting_date, currency_code, expected_amount_minor, reconciliation_status)`: số tiền phải thu theo **cùng ngữ nghĩa**, một dòng trên mỗi khóa và kỳ.
- `accuracy_run_context(run_id, source_system, accounting_date, reference_complete)`: trạng thái readiness của đối soát theo nguồn/kỳ; mỗi bộ khóa một dòng.

Các tham số `:batch_id`, `:run_id`, `:baseline_start`, `:baseline_end` do ứng dụng/driver bind, không phải biến tự sinh của PostgreSQL. Không tự tạo các bảng trên chỉ để minh họa nếu dự án chưa có mô hình dữ liệu tương ứng.

### 9.1. Tính IQR trên baseline lịch sử đã tách khỏi batch kiểm

```sql
WITH baseline_stats AS (
    SELECT
        source_system,
        currency_code,
        customer_segment,
        COUNT(*) AS baseline_n,
        PERCENTILE_DISC(0.25) WITHIN GROUP (
            ORDER BY total_amount_minor
        ) AS q1,
        PERCENTILE_DISC(0.75) WITHIN GROUP (
            ORDER BY total_amount_minor
        ) AS q3
    FROM orders_baseline
    WHERE is_eligible IS TRUE
      AND baseline_date >= :baseline_start
      AND baseline_date < :baseline_end
      AND total_amount_minor IS NOT NULL
    GROUP BY source_system, currency_code, customer_segment
),
scored AS (
    SELECT
        o.batch_id,
        o.source_system,
        o.order_id,
        o.currency_code,
        o.customer_segment,
        o.total_amount_minor,
        b.baseline_n,
        b.q1,
        b.q3,
        CASE
            WHEN o.total_amount_minor IS NULL
                THEN 'NOT_SCORED'
            WHEN b.baseline_n IS NULL OR b.baseline_n < 30
                THEN 'NOT_SCORED'
            WHEN b.q1 IS NULL OR b.q3 IS NULL OR b.q3 <= b.q1
                THEN 'NOT_SCORED'
            WHEN o.total_amount_minor::numeric
                     < b.q1::numeric
                       - 1.5 * (b.q3::numeric - b.q1::numeric)
              OR o.total_amount_minor::numeric
                     > b.q3::numeric
                       + 1.5 * (b.q3::numeric - b.q1::numeric)
                THEN 'SUSPECT'
            ELSE 'NOT_SUSPECT'
        END AS anomaly_signal
    FROM orders_current AS o
    LEFT JOIN baseline_stats AS b
      ON b.source_system = o.source_system
     AND b.currency_code = o.currency_code
     AND b.customer_segment = o.customer_segment
    WHERE o.batch_id = :batch_id
)
SELECT *
FROM scored
ORDER BY source_system, order_id;
```

**Giải thích:**

- `baseline_n >= 30` và `IQR > 0` là **chính sách minh họa**, không phải bảo đảm thống kê; cần hiệu chuẩn theo nhóm. Tập ít hơn 30 hoặc IQR bằng 0 được ghi `NOT_SCORED` để tránh điểm giả.
- Baseline đã tách khỏi batch hiện tại theo bảng và khoảng thời gian; nguồn baseline vẫn cần kiểm completeness/accuracy để không bị ô nhiễm.
- `PERCENTILE_DISC` dùng giá trị gốc; so cận dưới/trên bằng `numeric` để tránh làm tròn và tràn trong phép nhân.
- `SUSPECT` **không** được đổi thành `FAIL` accuracy. `NOT_SUSPECT` cũng không được đổi thành `PASS`.
- Nếu `source_system`, `currency_code` hoặc `customer_segment` bị thiếu, không có nhóm so sánh phù hợp thì `NOT_SCORED`; kiểm completeness/validity của ngữ cảnh bằng rule độc lập.

### 9.2. Xác nhận số tiền qua nguồn chuẩn đã chốt

Giả sử `reconciled_expected_amounts` thực sự là nguồn chuẩn **đã kiểm chứng** theo định nghĩa “số tiền phải thu”, cùng kỳ kế toán và đồng tiền. Chỉ so khi `accuracy_run_context.reference_complete IS TRUE` cho nguồn và kỳ:

```sql
SELECT
    o.source_system,
    o.order_id,
    o.accounting_date,
    o.currency_code,
    o.total_amount_minor,
    e.currency_code AS expected_currency_code,
    e.expected_amount_minor,
    CASE
        WHEN o.total_amount_minor IS NULL
          OR o.accounting_date IS NULL
          OR o.currency_code IS NULL
            THEN 'INSUFFICIENT_DATA'
        WHEN c.reference_complete IS DISTINCT FROM TRUE
            THEN 'INSUFFICIENT_DATA'
        WHEN e.reconciliation_status IS DISTINCT FROM 'FINAL'
          OR e.expected_amount_minor IS NULL
          OR e.currency_code IS NULL
            THEN 'INSUFFICIENT_DATA'
        WHEN o.currency_code <> e.currency_code
            THEN 'FAIL'
        WHEN o.total_amount_minor <> e.expected_amount_minor
            THEN 'FAIL'
        ELSE 'PASS'
    END AS accuracy_outcome,
    CASE
        WHEN c.reference_complete IS DISTINCT FROM TRUE
            THEN 'REFERENCE_NOT_READY'
        WHEN e.reconciliation_status IS DISTINCT FROM 'FINAL'
          OR e.expected_amount_minor IS NULL
            THEN 'REFERENCE_NOT_FINAL_OR_MISSING'
        WHEN o.currency_code IS NOT NULL
         AND e.currency_code IS NOT NULL
         AND o.currency_code <> e.currency_code
            THEN 'CURRENCY_MISMATCH'
        WHEN o.total_amount_minor IS NOT NULL
         AND e.expected_amount_minor IS NOT NULL
         AND o.total_amount_minor <> e.expected_amount_minor
            THEN 'AMOUNT_MISMATCH'
        ELSE 'CHECK_CONTEXT_OR_MATCH'
    END AS reason_code
FROM orders_current AS o
LEFT JOIN accuracy_run_context AS c
  ON c.run_id = :run_id
 AND c.source_system = o.source_system
 AND c.accounting_date = o.accounting_date
LEFT JOIN reconciled_expected_amounts AS e
  ON e.source_system = o.source_system
 AND e.order_id = o.order_id
 AND e.accounting_date = o.accounting_date
WHERE o.batch_id = :batch_id;
```

Trong một hệ thống thực tế, nên tính `reason_code` từ **cùng thứ tự `CASE` với `accuracy_outcome`** để lý do không xung đột. Ví dụ trên cô đọng chỉ để minh họa; cần hoàn thiện các nhánh cho `AMOUNT_MISSING`, `ACCOUNTING_DATE_MISSING`, `CURRENCY_MISSING` trước khi dùng làm log vận hành.

**Tiền đề không thể bỏ qua:**

1. Mỗi bảng context và reference phải có **một bản ghi duy nhất trên khóa được khai báo**; `LEFT JOIN` sẽ **nhân số dòng** nếu tham chiếu trùng. Hãy kiểm uniqueness và các kỳ chồng lấn riêng.
2. `reference_complete` phải được xác thực từ **manifest, watermark hoặc thủ tục chốt sổ**, không phải suy bằng “bảng đang có dòng”. Nếu không, thiếu tham chiếu có thể dẫn tới `FAIL` giả.
3. Nếu `expected_amount_minor` đã bao gồm hoàn tiền, còn `total_amount_minor` chưa gồm hoàn tiền, phép so khác ngữ nghĩa. Không được gọi đó là sai thực tế.
4. Ví dụ dùng **dung sai bằng 0** vì hai đại lượng đã cùng đơn vị nguyên và định nghĩa. Với giá trị đo lường có dung sai hợp lệ, dùng `ABS(o.total_amount_minor::numeric - e.expected_amount_minor::numeric) > :tolerance_minor`, kèm chính sách dung sai được phê duyệt và kiểm `:tolerance_minor >= 0`.
5. Giá trị `NULL` có thể đồng thời là `FAIL` của **rule completeness bắt buộc** và `INSUFFICIENT_DATA` của **rule accuracy đối soát**. Lưu hai phát hiện riêng.

### 9.3. Ghép tín hiệu với kết luận, không thay thế nhau

Khi lưu `anomaly_signal` vào bảng `dq_anomaly_results` và `accuracy_outcome` vào `dq_accuracy_results`, ghép theo **`run_id + source_system + order_id + accounting_date`** (hoặc khóa kỹ thuật tương ứng). Không tự gọi các tín hiệu detector là nhãn truth.

Ví dụ số liệu cần theo dõi:

| `anomaly_signal` | `accuracy_outcome` | Ý nghĩa điều tra |
| --- | --- | --- |
| `SUSPECT` | `FAIL` | Cảnh báo có lỗi thực tế đã xác nhận; ưu tiên khắc phục. |
| `SUSPECT` | `PASS` | Cảnh báo sai về accuracy trên tập đã đối soát, hoặc bất thường hợp lệ. |
| `NOT_SUSPECT` | `FAIL` | Lỗi thực tế mà detector bỏ sót. |
| `NOT_SUSPECT` | `PASS` | Không cảnh báo và đạt rule đối soát. |
| `SUSPECT` | `INSUFFICIENT_DATA` | Cần thêm bằng chứng; chưa được gọi TP hay FP. |
| `NOT_SCORED` | `FAIL` | Rule accuracy độc lập vẫn tìm được lỗi dù detector thiếu baseline. |

**Chỉ các bản ghi có `accuracy_outcome IN ('PASS','FAIL')` và detector đã trả `SUSPECT/NOT_SUSPECT` mới có thể tham gia **bảng nhầm lẫn** trong phạm vi đối chứng đó. Cần kiểm chất lượng nguồn tham chiếu và độ bao phủ trước khi suy rộng chỉ số.

### 9.4. Đo tỷ lệ lỗi và độ bao phủ

Đối với **một rule accuracy**, đặt:

- `P`: số `PASS`; `F`: số `FAIL`; `U`: số `INSUFFICIENT_DATA`.
- `A`: số `NOT_APPLICABLE`, nếu rule có loại trừ rõ.
- `T = P + F + U + A`: số bản ghi đã đưa vào phân loại.
- `N = P + F + U`: tập ứng viên; `D = P + F`: đã có kết luận.

```text
decision_coverage = D / N                        # khi N > 0
confirmed_inaccuracy_share = F / N                # khi N > 0
failure_share_among_decided = F / D                # khi D > 0
lower_possible_failure_share = F / N
upper_possible_failure_share = (F + U) / N
```

Hai cận cuối chỉ là **biên kịch bản bảo thủ** trên tập ứng viên quan sát, không phải khoảng tin cậy thống kê; nếu một số `U` sau này được chứng minh không thuộc phạm vi, phải tính lại mẫu số. Không cộng `A` vào `PASS`, không tự biến `U` thành `FAIL`.

Độ bao phủ **nguồn** là phép đo khác: cần manifest và số khóa được kỳ vọng. Nếu mất một batch trước khi vào `orders_current`, mọi tỷ lệ ở trên có thể không biết đến các đơn vắng mặt.

## 10. Java 17: tách bộ phát hiện và bộ xác minh

Đoạn mã dưới đây minh họa hai kết luận **độc lập**. Bộ phát hiện dùng ngưỡng IQR từ baseline cùng nhóm đã được hiệu chuẩn; bộ kiểm accuracy dùng **nguồn đối soát đã chốt theo cùng ngữ nghĩa và mốc kỳ**.

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.Objects;

public final class OrderAccuracyAssessment {
    public enum AnomalySignal {
        SUSPECT, NOT_SUSPECT, NOT_SCORED
    }

    public enum AccuracyOutcome {
        PASS, FAIL, INSUFFICIENT_DATA
    }

    public record OrderRow(
        String sourceSystem,
        String orderId,
        String currencyCode,
        String customerSegment,
        LocalDate accountingDate,
        Long observedAmountMinor
    ) {}

    public record Baseline(
        String sourceSystem,
        String currencyCode,
        String customerSegment,
        long sampleCount,
        BigDecimal q1Minor,
        BigDecimal q3Minor
    ) {}

    public record FinalReference(
        String sourceSystem,
        String orderId,
        String currencyCode,
        LocalDate accountingDate,
        Long expectedAmountMinor,
        boolean finalized
    ) {}

    public record SignalResult(
        AnomalySignal signal, String reasonCode
    ) {}

    public record AccuracyResult(
        AccuracyOutcome outcome, String reasonCode
    ) {}

    public static SignalResult detectAnomaly(
        OrderRow order, Baseline baseline
    ) {
        Objects.requireNonNull(order, "order");
        if (order.observedAmountMinor() == null) {
            return new SignalResult(
                AnomalySignal.NOT_SCORED, "AMOUNT_MISSING");
        }
        if (baseline == null
                || baseline.sampleCount() < 30
                || baseline.q1Minor() == null
                || baseline.q3Minor() == null) {
            return new SignalResult(
                AnomalySignal.NOT_SCORED, "BASELINE_NOT_READY");
        }
        if (!Objects.equals(order.sourceSystem(), baseline.sourceSystem())
                || !Objects.equals(order.currencyCode(), baseline.currencyCode())
                || !Objects.equals(order.customerSegment(),
                                   baseline.customerSegment())) {
            return new SignalResult(
                AnomalySignal.NOT_SCORED, "BASELINE_SCOPE_MISMATCH");
        }

        BigDecimal iqr = baseline.q3Minor().subtract(baseline.q1Minor());
        if (iqr.signum() <= 0) {
            return new SignalResult(
                AnomalySignal.NOT_SCORED, "BASELINE_NO_SPREAD");
        }
        BigDecimal factor = new BigDecimal("1.5");
        BigDecimal low = baseline.q1Minor()
            .subtract(iqr.multiply(factor));
        BigDecimal high = baseline.q3Minor()
            .add(iqr.multiply(factor));
        BigDecimal amount =
            BigDecimal.valueOf(order.observedAmountMinor());

        if (amount.compareTo(low) < 0 || amount.compareTo(high) > 0) {
            return new SignalResult(
                AnomalySignal.SUSPECT, "OUTSIDE_IQR_FENCE");
        }
        return new SignalResult(
            AnomalySignal.NOT_SUSPECT, "WITHIN_IQR_FENCE");
    }

    public static AccuracyResult verifyAmount(
        OrderRow order,
        FinalReference reference,
        boolean referenceComplete
    ) {
        Objects.requireNonNull(order, "order");
        if (order.observedAmountMinor() == null
                || order.currencyCode() == null
                || order.accountingDate() == null
                || order.sourceSystem() == null
                || order.orderId() == null) {
            return new AccuracyResult(
                AccuracyOutcome.INSUFFICIENT_DATA,
                "OBSERVATION_OR_CONTEXT_MISSING");
        }
        if (!referenceComplete || reference == null
                || !reference.finalized()
                || reference.expectedAmountMinor() == null
                || reference.currencyCode() == null) {
            return new AccuracyResult(
                AccuracyOutcome.INSUFFICIENT_DATA,
                "REFERENCE_NOT_FINAL_OR_MISSING");
        }
        if (!Objects.equals(order.sourceSystem(), reference.sourceSystem())
                || !Objects.equals(order.orderId(), reference.orderId())
                || !Objects.equals(order.accountingDate(),
                                   reference.accountingDate())) {
            return new AccuracyResult(
                AccuracyOutcome.INSUFFICIENT_DATA,
                "REFERENCE_KEY_OR_PERIOD_MISMATCH");
        }
        if (!Objects.equals(order.currencyCode(), reference.currencyCode())) {
            return new AccuracyResult(
                AccuracyOutcome.FAIL, "CURRENCY_MISMATCH");
        }
        if (!Objects.equals(order.observedAmountMinor(),
                            reference.expectedAmountMinor())) {
            return new AccuracyResult(
                AccuracyOutcome.FAIL, "AMOUNT_DIFFERS_FROM_FINAL_REFERENCE");
        }
        return new AccuracyResult(
            AccuracyOutcome.PASS, "MATCHES_FINAL_REFERENCE");
    }
}
```

**Lưu ý khi vận hành:**

- `referenceComplete` không chỉ là cờ do caller tự đặt; nó phải được dẫn từ manifest, watermark và thủ tục chốt kỳ đáng tin. `FinalReference` phải thực sự có **cùng định nghĩa “số tiền phải thu”** với `OrderRow`.
- Java kiểm so sánh **bằng nhau tuyệt đối** trên tiền ở đơn vị nguyên đã thống nhất. Nếu nghiệp vụ có dung sai, thiết kế một tham số `toleranceMinor` không âm và so bằng `BigDecimal`, không tùy tiện bỏ sai khác nhỏ.
- Nếu baseline và bản ghi dùng khác nguồn, đồng tiền hoặc phân khúc, kết quả detector là `NOT_SCORED`; không miễn kiểm accuracy.
- `NOT_SUSPECT` không chứng minh tiền đúng. Một kết quả `SUSPECT` cũng không được tự động biến thành `FAIL`.
- Đoạn mã chưa xác nhận uniqueness của bản ghi nguồn và tham chiếu, hiệu lực version, tính đầy đủ toàn batch hay độ mới của nguồn. Cần các rule SQL và cơ chế điều phối độc lập.

### 10.1. Kiểm thử các tình huống bắt buộc

| Tình huống | `anomaly_signal` | `accuracy_outcome` |
| --- | --- | --- |
| Đơn lớn đúng chứng từ, detector gắn cờ | `SUSPECT` | `PASS` |
| Đơn 199.000 nhưng chuẩn 189.000, vẫn nằm trong IQR | `NOT_SUSPECT` | `FAIL` |
| Bản ghi 35 triệu, chuẩn 350 nghìn | `SUSPECT` (nếu vượt IQR) | `FAIL` |
| Thiếu baseline nhưng có chứng từ cuối kỳ khớp | `NOT_SCORED` | `PASS` |
| Có tín hiệu nghi vấn, ledger chưa chốt | `SUSPECT` | `INSUFFICIENT_DATA` |
| Tiền quan sát `NULL` | `NOT_SCORED` | `INSUFFICIENT_DATA`; rule completeness riêng có thể `FAIL` |
| Mã tiền tệ khác nguồn chuẩn đã xác nhận | Tùy detector | `FAIL` theo hợp đồng |

## 11. Đánh giá bộ phát hiện: báo sai và bỏ sót

Khi đã có một tập bản ghi **được xác minh độc lập** là đúng/sai về accuracy, có thể coi `SUSPECT` là dự đoán “có lỗi” để tính bảng nhầm lẫn:

| Dự đoán anomaly | Thực tế sai (`accuracy FAIL`) | Thực tế đúng (`accuracy PASS`) |
| --- | ---: | ---: |
| `SUSPECT` | **TP**: phát hiện đúng lỗi thực tế | **FP**: cảnh báo hợp lệ/đúng thực tế |
| `NOT_SUSPECT` | **FN**: bỏ sót lỗi thực tế | **TN**: không cảnh báo đúng |

Ví dụ tập đối chứng đã hoàn tất có **1.000** đơn: 40 đơn sai thực tế và 960 đơn đúng. Detector đánh dấu `SUSPECT` 100 đơn, gồm 30 lỗi thật và 70 đơn đúng:

```text
TP = 30
FP = 70
FN = 40 - 30 = 10
TN = 960 - 70 = 890

precision = TP / (TP + FP) = 30 / 100 = 30%
recall    = TP / (TP + FN) = 30 / 40 = 75%
FPR       = FP / (FP + TN) = 70 / 960 ≈ 7.29%
FNR       = FN / (FN + TP) = 10 / 40 = 25%
```

**Đừng nhầm:** precision 30% của detector **không** nói rằng “chỉ 30% dữ liệu đúng”. Nó có nghĩa **30% cảnh báo trong tập đối chứng này trùng với lỗi đã xác minh**. Một detector có precision thấp vẫn có thể hữu ích làm bộ lọc ưu tiên nếu chi phí xác minh rẻ, còn bỏ sót lỗi tài chính trọng yếu rất đắt.

### 11.1. Chất lượng nhãn và sai lệch lấy mẫu

- Nếu chỉ xác minh **những đơn bị gắn cờ**, có thể ước tính precision trong nhóm đó nhưng **không biết FN/recall** ở phần không cảnh báo.
- Nếu lấy mẫu quá nhiều `SUSPECT` so với thực tế, các tỷ lệ trên mẫu chủ động **không đương nhiên đại diện** toàn quần thể; cần xác suất chọn mẫu và trọng số phù hợp nếu suy rộng.
- Các bản ghi có `INSUFFICIENT_DATA` về accuracy hoặc `NOT_SCORED` về detector **không đưa vào TP/FP/FN/TN**, nhưng phải công bố riêng số lượng và thời gian chờ.
- Khi điều chỉnh ngưỡng detector, nên kiểm trên tập dữ liệu **khác tập dùng để tối ưu ngưỡng**, tránh quá khớp.
- Có thể phân tích riêng theo phân khúc, nguồn, loại tiền và mức độ ảnh hưởng để không che hiệu năng kém trong nhóm rủi ro cao.

### 11.2. Chi phí điều tra và lỗi bỏ lọt

Một alert sai làm tốn thời gian triage, có thể cách ly nhầm dữ liệu đúng. Một lỗi bỏ sót có thể gây sai báo cáo tài chính hoặc quyết định vận hành.

```text
estimated_cost =
    FP * cost_per_false_alarm
    + FN * cost_per_missed_error
    + execution_and_reconciliation_cost
```

Đây là khung lập kế hoạch, không phải công thức có giá trị chính xác trong mọi doanh nghiệp. Chi phí phải phản ánh severity; một FN trị giá lớn có thể đáng quan tâm hơn hàng trăm FP nhỏ. **Mục tiêu tối ưu** không phải “ít cảnh báo nhất” hay “bắt mọi điểm lạ”, mà là chọn phương án cân bằng độ bao phủ, độ tin cậy, chi phí và SLA theo mục đích sử dụng.

## 12. Xử lý phát hiện và giám sát pipeline

Một quy trình có thể thực thi:

1. **Nhận dữ liệu:** lưu `raw_row_id`, khóa, nguồn, phiên bản và mốc ingest để không đánh rơi dòng không parse được.
2. **Data profiling:** kiểm `NULL`, loại tiền, phân phối, số mẫu, độ mới và các thay đổi đáng chú ý theo nhóm.
3. **Chạy detector:** sinh `SUSPECT/NOT_SUSPECT/NOT_SCORED`, `score`, `threshold`, `baseline_version`.
4. **Áp rule nghiệp vụ độc lập:** kiểm `NOT NULL`, khoảng hợp lệ, khóa trùng, quan hệ liên trường và freshness; không chờ detector mới chạy các rule quan trọng.
5. **Xác minh accuracy:** đối soát nguồn chuẩn đã đủ bằng chứng theo cùng `grain`, đơn vị và kỳ; trả `PASS/FAIL/INSUFFICIENT_DATA`.
6. **Phân loại hành động:** `FAIL` đã xác nhận xử lý sửa tại nguồn/cách ly/replay; `SUSPECT` chưa xác nhận ưu tiên điều tra; `INSUFFICIENT_DATA` giao owner và `recheck_at`; `PASS` lưu bằng chứng.
7. **Đo hiệu quả:** theo dõi TP/FP/FN/TN trên tập nhãn, phần chưa xác minh, thời gian phát hiện/sửa, coverage nguồn và chi phí.

### 12.1. Sơ đồ luồng

```mermaid
flowchart LR
    A["Nguồn + manifest + watermark"] --> B["Ingest và profiling"]
    B --> C["Anomaly detector theo nhóm"]
    B --> D["Rule hợp lệ / đầy đủ / duy nhất"]
    C --> E["Tín hiệu nghi vấn"]
    D --> F["Vi phạm đã có bằng chứng"]
    E --> G["Đối soát nguồn chuẩn"]
    F --> G
    G --> H{"Kết luận accuracy"}
    H -->|PASS| I["Ghi nhận đúng và lưu evidence"]
    H -->|FAIL| J["Cách ly / sửa upstream / replay"]
    H -->|INSUFFICIENT| K["Chờ watermark / recheck / escalation"]
    I --> L["Metrics, false alerts, missed errors"]
    J --> L
    K --> L
```

### 12.2. Nhật ký kết quả nên lưu

Một bản kết quả minh họa:

```yaml
run_id: "dq-20261210-1015"
dataset: "sales.orders_current"
dataset_version: "snapshot-20261210-1000"
source_system: "WEB_A"
record_key: "O102"
currency_code: "VND"
rule_id: "ORDER_AMOUNT_ACCURACY"
rule_version: "1.0"
anomaly_signal: "SUSPECT"
detector_version: "IQR_V2"
baseline_version: "retail-202611"
accuracy_outcome: "INSUFFICIENT_DATA"
reason_code: "RECONCILIATION_NOT_FINAL"
reference_version: null
reference_watermark: "2026-12-10T09:45:00+07:00"
evaluated_at: "2026-12-10T10:15:00+07:00"
execution_status: "SUCCEEDED"
owner: "reconciliation-team"
recheck_at: "2026-12-10T10:45:00+07:00"
```

Ví dụ trên **không có nhãn `FAIL`** vì đối soát chưa chốt. `recheck_at` chỉ là mốc giả định theo SLA, không phải quy định mặc định.

Với dữ liệu nhạy cảm, log chỉ nên chứa thông tin cần thiết, có quyền truy cập và thời hạn lưu phù hợp. Đừng lưu toàn bộ chứng từ/PII vào kết quả detector nếu chỉ cần khóa truy vết đến kho chứng cứ có kiểm soát.

### 12.3. KPI khuyến nghị

| KPI | Công dụng | Chú ý mẫu số |
| --- | --- | --- |
| Tỷ lệ bản ghi bị detector gắn cờ | Theo dõi mức bất thường, drift theo nguồn | `SUSPECT / (SUSPECT + NOT_SUSPECT)`; báo `NOT_SCORED` riêng. |
| Decision coverage của rule accuracy | Biết bao nhiêu ứng viên đã có bằng chứng | `(P+F)/(P+F+U)`, không tính `NOT_APPLICABLE` vào tử số. |
| Tỷ lệ lỗi đã xác nhận | Đo vi phạm accuracy theo nguồn đã kiểm | `F/(P+F+U)` hoặc `F/(P+F)`, phải ghi rõ dùng mẫu số nào. |
| Precision/recall detector | Đo báo sai và bỏ sót lỗi thực tế | Chỉ trên tập có nhãn đủ, đúng grain; báo kích thước và coverage. |
| Tỷ lệ lỗi theo mức tiền ảnh hưởng | Ưu tiên xử lý theo tác động | Cần chứng từ, đơn vị/tiền tệ và chính sách quy đổi phù hợp. |
| Tuổi `INSUFFICIENT_DATA` | Giám sát các đối soát chưa chốt | Cần owner, SLA và `recheck_at`. |
| Thời gian phát hiện/khắc phục | Đánh giá độ kịp thời vận hành | Tính từ mốc sự cố/nhận dữ liệu có nghĩa, không chỉ mốc alert. |
| Bao phủ ingest | Biết có mất cả batch trước khi đo không | Manifest nguồn, danh sách khóa kỳ vọng và watermark. |

Giảm tỷ lệ `SUSPECT` sau khi nâng ngưỡng có thể chỉ nghĩa là **ít cảnh báo hơn**, không chứng minh dữ liệu thật sự chính xác hơn. KPI phải đi kèm chỉ số **lỗi hậu kiểm bỏ sót**.

## 13. Bài thực hành

### Bài 1 — Phân biệt bất thường và sai thực tế

Phân loại theo **tín hiệu** và **kết luận có bằng chứng**:

| Tình huống | Anomaly | Accuracy |
| --- | --- | --- |
| Đơn B2B 60 triệu, chứng từ đã chốt khớp 60 triệu | Có thể `SUSPECT` nếu detector dùng nhầm baseline retail | `PASS` |
| Đơn retail 199 nghìn, chứng từ đã chốt 189 nghìn | Có thể `NOT_SUSPECT` | `FAIL` |
| Tiền đơn cực lớn, chưa có chứng từ/nguồn tham chiếu | `SUSPECT` nếu vượt ngưỡng | `INSUFFICIENT_DATA` |
| Đơn khuyến mại có số tiền 0, chứng từ khớp | Có thể `SUSPECT` do hiếm | `PASS` với rule đối soát; validity về số tiền cũng tùy chính sách |
| Khoản điều chỉnh hoàn tiền `-500` theo đúng hợp đồng có dấu | Có thể bị đánh lạ nếu trộn với đơn bán | Không sai nếu đúng grain và chứng từ |

**Câu hỏi:** Vì sao trường hợp cuối không được áp luôn rule “tổng tiền đơn không âm”? **Vì khác loại bản ghi/đại lượng**: khoản điều chỉnh có dấu và tổng tiền đơn có quy tắc khác nhau.

### Bài 2 — Tính IQR và quyết định tín hiệu

Giả sử baseline cùng phân khúc và tiền tệ đã đủ mẫu, có `Q1 = 100.000`, `Q3 = 300.000` (đơn vị nhỏ nhất là VND).

```text
IQR = 300,000 - 100,000 = 200,000
lower_fence = 100,000 - 1.5 * 200,000 = -200,000
upper_fence = 300,000 + 1.5 * 200,000 = 600,000
```

**Yêu cầu:** Xét các giá trị 150.000, 600.000, 650.000 và 60.000.000:

- 150.000 và 600.000: `NOT_SUSPECT` theo cận minh họa (cận được tính là thuộc trong).
- 650.000 và 60.000.000: `SUSPECT`.

**Câu hỏi:** Có thể gán `FAIL` accuracy cho 650.000 ngay không? **Không.** Phải đối soát thực tế; có thể là đơn hợp lệ.

### Bài 3 — Tỷ lệ và mẫu số

Một batch có manifest kỳ vọng **2.000** đơn, mới nhận **1.900** đơn. Rule accuracy trả `PASS = 1.700`, `FAIL = 80`, `INSUFFICIENT_DATA = 100`, `NOT_APPLICABLE = 20`.

Tính arrival coverage, candidate rows, decision coverage và tỷ lệ lỗi đã xác nhận trên ứng viên.

**Đáp án:**

```text
arrival_coverage = 1,900 / 2,000 = 95%
N = 1,700 + 80 + 100 = 1,880
D = 1,700 + 80 = 1,780
decision_coverage = 1,780 / 1,880 ≈ 94.68%
confirmed_failure_share = 80 / 1,880 ≈ 4.26%
upper_possible_failure_share = (80 + 100) / 1,880 ≈ 9.57%
```

Không có quyền khẳng định tỷ lệ lỗi accuracy của toàn bộ 2.000 đơn chỉ từ phần đã nhận. Cần xử lý 100 đơn chưa đến và xác nhận 100 đơn chưa đủ dữ liệu đối soát.

### Bài 4 — Bảng nhầm lẫn detector

Một tập đối chứng có 500 đơn đã xác minh, **20 lỗi thật**. Detector phát hiện 15 lỗi thật và gắn cờ sai 35 đơn đúng.

**Đáp án:**

```text
TP = 15
FN = 20 - 15 = 5
FP = 35
TN = (500 - 20) - 35 = 445
precision = 15 / (15 + 35) = 30%
recall = 15 / (15 + 5) = 75%
FPR = 35 / (35 + 445) ≈ 7.29%
FNR = 5 / (5 + 15) = 25%
```

Nếu bộ kiểm chỉ xác minh 50 đơn **đã bị cảnh báo** mà chưa kiểm phần không cảnh báo, **không thể tính FN và recall thật**. Phải kiểm nhóm không cảnh báo theo phương pháp lấy mẫu hoặc nguồn đối chứng đầy đủ.

### Bài 5 — Viết SQL và Java

1. Sửa CTE IQR mục 9.1 để phân nhóm thêm `product_category` và yêu cầu ít nhất 50 quan sát baseline; ghi `NOT_SCORED` cho nhóm thiếu mẫu.
2. Kiểm uniqueness của `(source_system, order_id, accounting_date)` ở bảng tham chiếu; ghi `FAIL` rule duy nhất khi trùng, không để `LEFT JOIN` tạo nhiều dòng kết quả accuracy.
3. Thêm kiểm `ABS(observed - expected) > tolerance` theo đơn vị nhỏ nhất, xử lý an toàn với giá trị `bigint` bằng chuyển sang `numeric`.
4. Viết ca Java cho `SUSPECT + PASS`, `NOT_SUSPECT + FAIL`, `NOT_SCORED + PASS` và thiếu nguồn đối soát.
5. Tạo một batch hoàn toàn rỗng dù manifest dự kiến có 100 đơn. Giải thích tại sao cả “0 bản ghi bất thường” và “0 bản ghi sai” đều không chứng minh pipeline đạt chất lượng.
6. Lưu `run_id`, `dataset_version`, `baseline_version`, `reference_version` và `recheck_at`; kiểm xem có thể tái lập phân loại cho cùng snapshot không.

### Bài 6 — Đánh giá nhận định

| Nhận định | Đúng/Sai | Giải thích |
| --- | --- | --- |
| “Bất thường thống kê luôn là dữ liệu sai.” | **Sai** | Có thể là giao dịch lớn hợp lệ, chiến dịch hoặc sự kiện hiếm thật. |
| “Giá trị nằm trong khoảng bình thường luôn chính xác.” | **Sai** | Sai thực tế có thể nhỏ và không khác phân phối. |
| “Đối soát hai hệ thống khác nhau đủ để biết hệ thống nào sai.” | **Sai** | Cần nguồn chuẩn, cùng ngữ nghĩa và thời điểm, độ mới và thứ tự sự kiện. |
| “Có thể dùng detector để ưu tiên điều tra.” | **Đúng** | Tín hiệu giúp tập trung nguồn lực nhưng không thay chứng từ. |
| “Baseline cần xét phân khúc, tiền tệ và thời điểm.” | **Đúng** | Trộn nhóm có thể làm tăng FP/FN. |
| “Không có watermark đối soát thì nên gán `FAIL` cho mọi giao dịch không thấy trong ledger.” | **Sai** | Có thể chỉ thiếu nguồn; cần `INSUFFICIENT_DATA` và rule SLA riêng. |
| “Rule accuracy có thể `FAIL` dù detector không báo nghi vấn.” | **Đúng** | Nhãn từ chứng cứ độc lập mới xác nhận lỗi thực tế. |
| “Giảm số alert chứng minh dữ liệu tốt lên.” | **Sai** | Có thể chỉ do thay threshold hoặc làm giảm độ bao phủ. |

## 14. Ghi nhớ

- **Anomaly** là tín hiệu lệch so với baseline, còn **inaccuracy** là sai khác **được chứng minh** so với thực tế theo cùng ngữ nghĩa và mốc thời gian. Không coi hai nhãn là một.
- Một giá trị lạ có thể đúng; một giá trị trông bình thường có thể sai. Để kết luận accuracy, phải có **nguồn chuẩn, khóa đúng, phiên bản, đơn vị, kỳ và bằng chứng đã sẵn sàng**.
- Lưu riêng `SUSPECT/NOT_SUSPECT/NOT_SCORED` và `PASS/FAIL/INSUFFICIENT_DATA`; không biến thiếu dữ liệu tham chiếu thành vi phạm đã xác nhận.
- Data profiling và detector giúp **ưu tiên kiểm chứng**, trong khi đối soát và rule nghiệp vụ cung cấp cơ sở kết luận. Theo dõi **precision/recall, FP/FN, coverage, mẫu số, chi phí và SLA**.
- Kiểm soát DATA_QUALITY cần kết hợp **SQL/Java, rule theo ngữ cảnh, xử lý bản ghi lỗi, watermark, replay an toàn và giám sát pipeline**, đồng thời kiểm đủ sáu chiều chất lượng thay vì chỉ kiểm hình dạng hay ngưỡng bất thường.
