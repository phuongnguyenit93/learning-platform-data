# Phân tích measure cộng được, bán cộng được và không cộng được

Một dashboard có thể hiển thị đúng tỷ lệ ở từng cửa hàng nhưng sai tỷ lệ toàn hệ thống nếu lấy trung bình những tỷ lệ đó. Một bảng tồn kho có thể đúng từng ngày nhưng sai cuối tháng nếu cộng các số dư hằng ngày. Những lỗi này xuất phát từ việc chưa xác định phép đo được tổng hợp theo cách nào.

Trong kho dữ liệu, measure là giá trị đo lường gắn với grain của fact. Phân loại **cộng được, bán cộng được và không cộng được** giúp xác định có thể dùng `SUM` qua những chiều nào và khi nào phải chọn mốc hoặc tính lại từ những thành phần nền.

Sau bài học, bạn có thể:

- Đánh giá tính cộng được theo grain, chiều phân tích, phạm vi và đơn vị.
- Phân biệt lượng phát sinh với số dư, trạng thái và số tích lũy.
- Tính tỷ lệ và trung bình tổng từ thành phần đúng.
- Nhận diện distinct count và nhóm chồng lấn không thể cộng đơn giản.
- Thiết kế metadata, SQL và kiểm tra để người dùng tổng hợp đúng.
- Giữ đủ dữ liệu cho mô hình dbt, Spark và các sản phẩm trên kho dữ liệu hoặc lakehouse.

## 1. Measure luôn gắn với grain

Grain trả lời câu hỏi một dòng fact đại diện cho điều gì. Ví dụ:

| Bảng | Grain | Measure ví dụ |
| --- | --- | --- |
| Bán hàng chi tiết | Một dòng hàng của một giao dịch | Số lượng bán, giá trị dòng |
| Tổng hợp đơn ngày-cửa hàng | Một ngày nghiệp vụ-cửa hàng | Số đơn đủ điều kiện, số đơn PAID, giá trị đơn PAID |
| Snapshot tồn kho | Một sản phẩm-kho-mốc chụp | Số lượng hiện có |
| Trạng thái hồ sơ | Một hồ sơ xử lý | Mốc hoàn tất, thời lượng xử lý |

Không thể đánh giá một cột chỉ bằng việc nó có kiểu số. Mã sản phẩm là số không vì thế trở thành measure để cộng. Giá trị tiền trên một dòng bị nhân sau phép nối cũng không còn có thể cộng như khi còn ở grain ban đầu.

### 1.1. Điều kiện để phép cộng có nghĩa

Trước khi dùng `SUM`, cần kiểm tra:

1. Các dòng có cùng định nghĩa phép đo không?
2. Đơn vị và hệ quy chiếu có tương thích không?
3. Grain có đúng và dữ liệu đã xử lý trùng phù hợp chưa?
4. Các nhóm có rời nhau theo chiều đang tổng hợp không?
5. Khoảng thời gian, mốc chốt và phạm vi có thống nhất không?
6. Đầu vào có đủ hoặc có phần chưa biết cần thể hiện không?

Một measure thường được gọi là cộng được vẫn có thể bị dùng sai nếu các điều kiện này không được giữ.

## 2. Ba nhóm tính cộng được

| Nhóm | Ý nghĩa | Ví dụ có điều kiện |
| --- | --- | --- |
| Cộng được, hay additive | Có thể cộng qua tất cả các chiều liên quan đã được mô hình hóa phù hợp | Số lượng bán hoặc giá trị dòng giao dịch cùng đơn vị, không chồng lấn |
| Bán cộng được, hay semi-additive | Cộng được qua một số chiều nhưng không qua một số chiều khác | Tồn kho tại cùng mốc có thể cộng qua các kho rời nhau, thường không cộng qua thời gian |
| Không cộng được, hay non-additive | Không lấy tổng các giá trị đã tính để tạo chỉ số ở mức cao hơn theo cách thông thường | Tỷ lệ, trung bình, giá đơn vị, distinct count hoặc phân vị |

Đây là cách phân loại về khả năng tổng hợp, không phải mức chất lượng. Một measure không cộng được vẫn rất hữu ích; cần công thức tổng hợp đúng.

Tính cộng được cũng phụ thuộc tập chiều được xét. Một số đếm có thể cộng qua các cửa hàng không chồng lấn nhưng không cộng qua các nhãn khách hàng giao nhau.

## 3. Measure cộng được: lượng phát sinh trên những phần rời nhau

Giả sử mỗi dòng hàng hợp lệ có:

```text
line_value_vnd = quantity × unit_price_vnd
```

Nếu dữ liệu cùng đơn vị VND, các dòng không bị lặp và quy tắc giá trị thống nhất, có thể cộng giá trị dòng theo đơn, cửa hàng hoặc các kỳ không chồng lấn.

```sql
SELECT
    order_business_date,
    store_key,
    SUM(line_value_vnd) AS item_value_vnd
FROM fct_order_items
GROUP BY order_business_date, store_key;
```

Cần xác định giá trị dòng là trước hay sau giảm giá, có gồm những khoản khác không và giao dịch hủy hoặc hoàn trả được biểu diễn như thế nào. Không nên cộng các dòng gross và net như thể cùng một phép đo.

### 3.1. Giá trị âm không tự làm phép đo mất tính cộng được

Một mô hình có thể biểu diễn khoản điều chỉnh hoặc hoàn trả bằng giá trị âm theo hợp đồng. Nếu ngữ nghĩa nhất quán và không tính lặp, tổng có thể vẫn có nghĩa.

Vì vậy, điều kiện “mọi measure cộng được phải không âm” là không đúng. Kiểm tra dấu phải theo loại phép đo và nghiệp vụ.

### 3.2. Đơn vị và tiền tệ

Không cộng trực tiếp 100 VND và 100 USD rồi gọi kết quả là 200 đơn vị tiền. Có thể giữ riêng theo mã tiền hoặc quy đổi theo một chính sách được xác định về tiền đích, tỷ giá và thời điểm.

Số lượng cũng cần đơn vị. Tổng 10 chiếc và 5 lít không tự là một phép đo có thể sử dụng. Nếu số lượng được quy đổi về đơn vị chuẩn, cần giữ được quy tắc và phạm vi áp dụng.

## 4. Snapshot và measure bán cộng được

Xét số tồn của cùng một sản phẩm, cùng đơn vị tại hai kho rời nhau, đo vào cùng mốc mỗi ngày:

| Ngày snapshot | Kho A | Kho B | Tổng tại mốc |
| --- | ---: | ---: | ---: |
| 01/11 | 100 | 50 | 150 |
| 02/11 | 80 | 70 | 150 |

Có thể cộng qua kho tại cùng mốc: ngày 02/11 có `80 + 70 = 150` đơn vị. Nhưng cộng qua cả hai ngày cho 300 không phải tồn kho cuối ngày 02/11.

Tồn tại mốc cuối là 150. Trung bình hai snapshot tổng là `(150 + 150) / 2 = 150`, với phạm vi hai mốc đầy đủ và đều theo cách đo của ví dụ.

### 4.1. Chọn phép tổng hợp theo câu hỏi

| Câu hỏi | Cách tính cần xem xét |
| --- | --- |
| Tồn tại mốc cuối kỳ | Chọn trạng thái tại mốc được quy định rồi cộng qua các đối tượng phù hợp |
| Tồn trung bình của các snapshot ngày | Trung bình trên các mốc hợp lệ với phạm vi đầy đủ |
| Tồn trung bình theo thời gian | Tính theo khoảng thời gian mà mỗi trạng thái có hiệu lực |
| Biến động tồn trong kỳ | Dùng số phát sinh hoặc đối soát đầu-cuối cùng những yếu tố điều chỉnh |
| Mức tồn lớn nhất | Tính theo định nghĩa, ví dụ lớn nhất của tổng tại từng mốc |

Không nên lấy `MAX` của từng kho rồi cộng và gọi đó là mức tồn toàn hệ thống lớn nhất nếu các kho đạt đỉnh ở những mốc khác nhau. Cần tính tổng tại mỗi mốc, sau đó mới lấy lớn nhất theo câu hỏi đó.

### 4.2. Chọn cùng mốc

Một truy vấn minh họa:

```sql
SELECT
    product_key,
    SUM(on_hand_quantity) AS total_on_hand_quantity
FROM fct_inventory_snapshots
WHERE snapshot_at_utc = TIMESTAMP '2026-11-02 23:00:00'
GROUP BY product_key;
```

Kết quả chỉ đầy đủ nếu mọi kho thuộc phạm vi đã được phản ánh ở mốc này. Nếu lấy snapshot mới nhất riêng từng kho, có thể đang cộng những thời điểm khác nhau. Cách đó chỉ được dùng khi sản phẩm chấp nhận và thể hiện rõ giới hạn.

Không có dòng không tự nghĩa là tồn bằng 0. Cần phân biệt ngoài phạm vi, không có tồn đã xác nhận và chưa có dữ liệu.

## 5. Trung bình theo thời gian không luôn là trung bình các dòng

Giả sử một giá trị tồn được xác nhận không đổi giữa các mốc:

```text
100 đơn vị từ 01/01/2026 00:00 đến trước 04/01/2026 00:00
40 đơn vị từ 04/01/2026 00:00 đến trước 05/01/2026 00:00
```

Trong khoảng bốn ngày, trung bình theo thời gian là:

```text
(100 × 3 ngày + 40 × 1 ngày) / 4 ngày = 85 đơn vị
```

Trung bình đơn giản của hai giá trị 100 và 40 là 70, khác câu hỏi cần trả lời. Các khoảng giữ giá trị có độ dài khác nhau.

Công thức khái quát:

```text
Trung bình theo thời gian
    = tổng(giá trị × thời lượng có hiệu lực trong cửa sổ)
      / tổng thời lượng cửa sổ được bao phủ
```

Phải lấy phần giao của khoảng hiệu lực và cửa sổ phân tích. Nếu có khoảng chưa biết, cần chính sách về độ bao phủ; không kéo một giá trị qua vùng thiếu dữ liệu mà không có cơ sở.

Với snapshot đều và đầy đủ, trung bình các snapshot trả lời trung bình tại các mốc chụp. Nó có thể là cách đo được chấp nhận nhưng không tự là trung bình liên tục chính xác khi có thay đổi giữa hai mốc.

## 6. Measure tích lũy cũng cần giới hạn theo thời gian

Giả sử chỉ số lũy kế trong tháng có giá trị:

| Mốc | Số lũy kế |
| --- | ---: |
| Ngày 1 | 100 |
| Ngày 2 | 160 |
| Ngày 3 | 190 |

Tổng ba dòng là 450 nhưng số lũy kế tại ngày 3 là 190. Các dòng đã chứa phần của những ngày trước.

Muốn tìm phát sinh có thể xem chênh lệch giữa các mốc trong điều kiện phù hợp. Tuy nhiên, phải hiểu reset đầu kỳ, sửa lịch sử, thay đổi phạm vi và dữ liệu thiếu. Chênh lệch một chỉ số lũy kế không luôn là nhật ký giao dịch chi tiết đủ để tái hiện mọi biến động.

Số lũy kế có thể cộng qua các nhóm rời nhau nếu cùng phạm vi kỳ và định nghĩa. Nó thường không cộng qua các mốc của chính kỳ đó. Đây là một ví dụ khác cần chỉ rõ chiều không cộng được.

## 7. Tỷ lệ: tính lại từ tử số và mẫu số

Xét sản phẩm đơn hàng theo ngày và cửa hàng. Trong cùng ngày, cùng mốc chốt và cùng định nghĩa:

- Mỗi đơn đủ điều kiện thuộc đúng một cửa hàng trong phạm vi.
- Đơn PAID là tập con của đơn đủ điều kiện.
- Giá trị đơn PAID dùng VND và đã được xác định đầy đủ.

| Cửa hàng | Đơn đủ điều kiện | Đơn PAID | Tỷ lệ PAID | Giá trị đơn PAID VND |
| --- | ---: | ---: | ---: | ---: |
| A | 4 | 2 | 50% | 200 |
| B | 10 | 8 | 80% | 1.600 |

Tỷ lệ toàn bộ là:

```text
(2 + 8) / (4 + 10) = 10 / 14 ≈ 71,43%
```

Không phải:

```text
(50% + 80%) / 2 = 65%
```

Cửa hàng có mẫu số lớn hơn phải đóng góp theo số đối tượng thực tế trong chỉ số tổng. Lấy trung bình đơn giản của tỷ lệ cửa hàng trả lời trung bình tỷ lệ của hai cửa hàng với trọng số ngang nhau, một câu hỏi khác.

### 7.1. Dạng tổng hợp đúng

```sql
SELECT
    order_business_date,
    SUM(eligible_order_count) AS eligible_order_count,
    SUM(paid_order_count) AS paid_order_count,
    CAST(SUM(paid_order_count) AS DECIMAL(24, 6))
        / NULLIF(SUM(eligible_order_count), 0) AS paid_order_ratio
FROM daily_store_order_metrics
GROUP BY order_business_date;
```

Cú pháp kiểu và phép chia cần điều chỉnh theo bộ máy. Giá trị `paid_order_ratio` được định nghĩa theo miền tỷ lệ 0–1; hiển thị phần trăm có thể nhân 100 ở lớp phù hợp, không trộn hai biểu diễn trong cùng trường.

### 7.2. Mẫu số bằng 0 và dữ liệu thiếu

Nếu không có đơn đủ điều kiện, tỷ lệ có thể được xem là không áp dụng theo hợp đồng, thay vì 0%. `NULLIF` tránh chia cho 0 nhưng không tự quyết định nhãn giao diện.

Nếu mẫu số thiếu do nguồn chưa giao, không nên coi đó là một trường hợp không có đơn. Tỷ lệ tổng chỉ đáng tin trong phạm vi có cùng định nghĩa và mức đầy đủ cần thiết.

Một kiểm tra `paid_order_count <= eligible_order_count` phù hợp vì trong ví dụ tử số là tập con của mẫu số. Không áp dụng quy tắc này cho mọi tỷ số; có những tỷ số hợp lệ lớn hơn 1 theo định nghĩa khác.

## 8. Trung bình: giữ tổng và số phần tử đúng

Từ bảng trên:

- Cửa hàng A có giá trị đơn PAID trung bình `200 / 2 = 100 VND`.
- Cửa hàng B có giá trị trung bình `1.600 / 8 = 200 VND`.

Trung bình toàn bộ đơn PAID:

```text
(200 + 1.600) / (2 + 8) = 1.800 / 10 = 180 VND
```

Trung bình hai giá trị 100 và 200 là 150 VND, không phải trung bình của mười đơn.

### 8.1. Giữ các thành phần nền

Thay vì chỉ lưu `average_paid_order_value_vnd`, nên giữ những thành phần cần thiết:

```text
paid_order_value_sum_vnd
paid_order_count
```

Rồi tính:

```sql
SELECT
    order_business_date,
    SUM(paid_order_value_vnd)
        / NULLIF(SUM(paid_order_count), 0)
        AS average_paid_order_value_vnd
FROM daily_store_order_metrics
GROUP BY order_business_date;
```

Với kiểu số của nền tảng, cần bảo đảm phép chia không bị cắt phần thập phân ngoài ý muốn và độ chính xác phù hợp yêu cầu.

Các tổng và số đếm chỉ giúp tổng hợp theo những chiều còn được giữ và có phần rời nhau. Nếu bảng chỉ tổng hợp theo cửa hàng mà đã bỏ khách hàng, không thể tự tính lại trung bình cho từng nhóm khách chưa được lưu.

### 8.2. Mẫu số phải phù hợp với tử số

Nếu có đơn PAID thiếu số tiền và `SUM` bỏ qua nó nhưng mẫu số vẫn đếm mọi đơn PAID, chỉ số không còn là trung bình giá trị của tập đầy đủ.

Cần chọn theo hợp đồng, chẳng hạn ngăn công bố hoàn tất hoặc công bố trung bình trên những đơn có giá trị đã biết với số lượng và giới hạn rõ. Thay `NULL` bằng 0 là một giả định khác, không phải phép sửa trung tính.

### 8.3. Giá đơn vị và thời lượng trung bình

Giá bán bình quân theo đơn vị hàng thường được tính bằng tổng giá trị phù hợp chia tổng số lượng phù hợp, không phải trung bình đơn giản các đơn giá dòng. Nếu có hoàn trả, giảm giá hoặc đơn vị khác nhau, phải xác định lại các thành phần.

Thời gian xử lý trung bình cũng cần tổng thời lượng và số hồ sơ được tính theo cùng tiêu chí. Hồ sơ chưa hoàn tất không tự có thời lượng hoàn tất bằng 0. Cần phân biệt thời lượng của hồ sơ hoàn tất với tuổi của hồ sơ đang mở.

## 9. Distinct count: tập hợp có thể chồng lấn

Giả sử khách mua tại cửa hàng A là `{C01, C02}`, còn tại B là `{C02, C03, C04}`.

- Số khách khác nhau tại A là 2.
- Số khách khác nhau tại B là 3.
- Toàn bộ có 4 khách khác nhau vì C02 xuất hiện ở cả hai.

Cộng 2 + 3 thành 5 đã đếm C02 hai lần. Distinct count không cộng đơn giản qua những nhóm có giao nhau.

```sql
SELECT COUNT(DISTINCT customer_key) AS known_customer_count
FROM eligible_order_detail;
```

Truy vấn cần đầu vào với phạm vi cùng điều kiện. `COUNT(DISTINCT ...)` thường không tính `NULL`; kết quả không tự bao gồm những khách chưa nhận diện và cần được mô tả là số khách đã biết khi phù hợp.

### 9.1. Distinct count ngày không tự cộng thành distinct count tháng

Một khách mua ở nhiều ngày chỉ được tính một lần trong số khách khác nhau của tháng. Nếu chỉ giữ số distinct từng ngày, không còn biết những tập khách giao nhau ra sao.

Để tính lại chính xác, có thể cần dữ liệu định danh ở grain thích hợp hoặc một cấu trúc tập hợp phù hợp. Một số hệ thống hỗ trợ cấu trúc tóm tắt có thể hợp nhất để ước lượng distinct count; phải dùng đúng khả năng bộ máy, cùng định nghĩa, phạm vi định danh và mức sai số được chấp nhận.

Không được cộng các giá trị ước lượng riêng lẻ rồi coi đó là kết quả hợp nhất. Ước lượng cũng cần được công bố như ước lượng khi sản phẩm yêu cầu phân biệt.

### 9.2. Phạm vi định danh

Hai nguồn đều có `customer_id = 1001` chưa chứng minh cùng một khách. Ngược lại, cùng một người có thể có nhiều ID. Distinct count phụ thuộc quy tắc nhận diện và ánh xạ, không chỉ phụ thuộc hàm SQL.

Cần giữ đủ phạm vi nguồn, tenant hoặc định danh chuẩn theo hợp đồng. Thay đổi quy tắc hợp nhất khách có thể làm thay đổi số distinct lịch sử.

## 10. Nhóm chồng lấn làm thay đổi khả năng cộng

Giả sử một đơn O01 trị giá 100 VND được gắn hai chiến dịch A và B. Nếu mỗi chiến dịch nhận toàn bộ giá trị các đơn thuộc chiến dịch, A có 100 và B có 100.

Hai giá trị đều đúng cho câu hỏi theo nhóm, nhưng cộng lại 200 không phải tổng của một đơn 100 VND. Vấn đề là nhóm không rời nhau, dù giá trị đơn ở grain nguồn có thể cộng được.

Có ba hướng tùy mục đích:

- Giữ chỉ số theo nhóm chồng lấn và ghi rõ không cộng các nhóm thành tổng chung.
- Tính tổng chung riêng từ tập đơn đúng grain.
- Áp dụng quy tắc phân bổ được chấp nhận, với trọng số bao phủ đủ và tổng bằng 1 cho mỗi đơn trong phạm vi.

Nếu chia đều, A và B nhận 50 VND mỗi bên, tổng là 100. Nhưng phân bổ là một định nghĩa nghiệp vụ riêng, không chứng minh mỗi chiến dịch gây ra giá trị tương ứng.

### 10.1. Quan hệ nhiều đối nhiều và phép nối

Một bảng nối có thể nhân dòng hợp lệ theo quan hệ. Trước khi cộng, cần biết measure đã được nhân theo số quan hệ chưa.

`SUM(DISTINCT amount_vnd)` không sửa lỗi theo thực thể: hai đơn khác nhau cùng giá trị có thể bị gộp. Muốn tổng đúng một lần mỗi đơn, phải đưa đầu vào về grain đơn hoặc dùng phép lọc quan hệ phù hợp rồi mới cộng.

## 11. Không cộng được không có nghĩa là không thể tổng hợp

| Chỉ số | Cách tổng hợp phù hợp cần xem xét |
| --- | --- |
| Tỷ lệ | Tổng tử số / tổng mẫu số cùng phạm vi |
| Trung bình | Tổng giá trị / số đối tượng được tính |
| Trung bình theo thời gian | Tổng giá trị-thời lượng / tổng thời lượng đủ điều kiện |
| Distinct count | Hợp các tập định danh rồi đếm, hoặc hợp nhất cấu trúc ước lượng được hỗ trợ |
| Giá trị nhỏ nhất | Lấy nhỏ nhất trên những giá trị nhỏ nhất của các phần bao phủ phù hợp |
| Giá trị lớn nhất | Lấy lớn nhất trên những giá trị lớn nhất của các phần bao phủ phù hợp |
| Trung vị hoặc phân vị | Tính từ phân bố đủ dùng hoặc cấu trúc tóm tắt tương thích được hỗ trợ |

Không thể lấy trung bình các trung vị nhóm rồi gọi đó là trung vị toàn bộ. Hai nhóm có kích thước và phân bố khác nhau không được đại diện đầy đủ bởi mỗi nhóm một trung vị.

Với `MIN` và `MAX`, kết quả có thể tính lại từ các giá trị cực trị của những phần dữ liệu phù hợp, dù phép cộng không có nghĩa. Những cách kết hợp này khác nhau; từ điển và lớp ngữ nghĩa cần mô tả cụ thể thay vì chỉ ghi một nhãn “không cộng được”.

## 12. Metadata cần có cho measure

Một measure được công bố nên có:

1. Định nghĩa và mục đích sử dụng.
2. Grain cùng tập đối tượng được đo.
3. Đơn vị, tiền tệ, kiểu và độ chính xác.
4. Chiều được cộng, chiều không được cộng và điều kiện rời nhau.
5. Công thức rollup hoặc thành phần nền cần giữ.
6. Vai trò thời gian: phát sinh, snapshot, tích lũy hay thời lượng.
7. Quy tắc giá trị thiếu và mẫu số bằng 0.
8. Mốc chốt, dữ liệu đến muộn và điều chỉnh.
9. Chủ sở hữu cùng kiểm tra liên quan.

Ví dụ YAML dưới đây chỉ mô tả khái niệm, không phải cú pháp cấu hình có thể chạy trực tiếp trong một công cụ:

```yaml
name: paid_order_ratio
kind: derived_ratio
base_grain:
  - order_business_date
  - store_key
components:
  numerator: paid_order_count
  denominator: eligible_order_count
rollup_rule: sum_numerator_divided_by_sum_denominator
representation: ratio_0_to_1
zero_denominator: not_applicable
conditions:
  - same_eligibility_definition
  - same_source_cutoff_contract
  - disjoint_orders_across_rollup_groups
  - required_input_coverage
```

Một số dư snapshot có thể được mô tả riêng về chiều thời gian không cộng và quy tắc chọn mốc cuối. Việc khai báo metadata chỉ hữu ích khi công thức thực thi và giao diện người dùng làm theo đúng quy tắc.

## 13. Thiết kế bảng tổng hợp và lớp phục vụ

Khi tạo bảng tổng hợp, nên giữ những thành phần đủ cho các phép rollup được yêu cầu. Ví dụ:

```text
Ngày-cửa hàng:
    eligible_order_count
    paid_order_count
    paid_order_value_vnd

Tỷ lệ và trung bình:
    tính lại từ các thành phần ở mức người dùng đang xem
```

Không nhất thiết phải lưu cả tỷ lệ ở mọi mức. Nếu lưu để phục vụ hiệu năng hoặc tiện dùng, vẫn cần công thức tổng hợp đúng; không cấu hình mặc định `SUM` cho cột tỷ lệ.

Đối với số dư, lớp phục vụ cần biết người dùng muốn mốc cuối, trung bình snapshot hay trung bình theo thời gian. Một bảng có thể hỗ trợ nhiều cách nhìn qua những measure được đặt tên và định nghĩa riêng.

### 13.1. Giữ đúng mức chi tiết cần thiết

Lưu tổng và số đếm có thể đủ cho trung bình theo những nhóm đã giữ. Nó không tự đủ cho median, distinct customer hoặc một chiều phân nhóm mới đã bị loại khỏi dữ liệu.

Khi chọn bảng tổng hợp, cần biết những câu hỏi nào được hỗ trợ và câu hỏi nào phải quay về lớp chi tiết. Đây là quyết định kiến trúc về lưu trữ, hiệu năng, lịch sử và chi phí, không chỉ là viết một `GROUP BY`.

### 13.2. Nối các fact

Nối fact giao dịch với snapshot hoặc một fact khác có thể nhân dòng. Khi cần kết hợp các chỉ số theo ngày-cửa hàng, thường phải tổng hợp riêng từng nhánh về grain tương thích rồi mới nối.

Ngay cả khi khóa nối duy nhất, cần kiểm tra hai nhánh có cùng nghĩa ngày, phạm vi và thời điểm chốt không. Số phát sinh cả ngày và snapshot lúc 18:00 không tự dùng chung ranh giới chỉ vì cùng nhãn ngày.

## 14. Kiểm tra tính tổng hợp trong pipeline

| Tình huống | Điều cần kiểm tra |
| --- | --- |
| Rollup các nhóm rời nhau | Tổng thành phần khớp tổng trực tiếp ở lớp chi tiết cùng phạm vi |
| Tỷ lệ | Tử số-mẫu số đúng định nghĩa, đủ dữ liệu, xử lý 0 và NULL |
| Trung bình | Tổng và số lượng phù hợp, không lấy trung bình nhóm ngoài ý muốn |
| Snapshot | Đủ mốc và đối tượng, không trộn thời điểm khi chưa được phép |
| Distinct count | Tính giao nhau và phạm vi định danh đúng; phương pháp ước lượng được ghi rõ nếu dùng |
| Quan hệ nhiều đối nhiều | Không nhân measure ngoài quy tắc, trọng số và bao phủ được kiểm tra |
| Thay đổi hoặc backfill | Rollup mới vẫn đúng ngữ nghĩa và dữ liệu cũ được sửa theo phạm vi |

Một bộ dữ liệu kiểm tra nên có hai nhóm với mẫu số khác nhau, hai đơn có cùng giá trị, một khách xuất hiện ở hai nhóm, một snapshot thiếu và một mẫu số bằng 0. Những trường hợp này phát hiện lỗi mà dữ liệu cân bằng hoặc không chồng lấn có thể che mất.

Nếu so sánh các phép tính số gần đúng, cần dung sai được xác định theo kiểu và yêu cầu. Với số tiền và số đếm, nên dùng kiểu cùng quy tắc làm tròn phù hợp, tránh coi mọi chênh lệch là không đáng kể.

Trong dbt, có thể đặt các mô hình thành phần cùng kiểm tra nghiệp vụ theo khả năng môi trường. Trong Spark, các bước tổng hợp và nối phân tán cũng phải giữ những grain và điều kiện tương tự. DataOps giúp quản lý phiên bản công thức, đối soát khi thay đổi và quan sát kết quả sau công bố.

## 15. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu phù hợp hơn |
| --- | --- |
| Cột kiểu số đều dùng SUM được | Cần ý nghĩa, grain, đơn vị và chiều phân tích |
| Số đếm luôn cộng được | Có thể đếm lặp qua thời gian hoặc nhóm chồng lấn |
| Tổng snapshot là số dư cuối kỳ | Phải chọn mốc hoặc công thức thời gian phù hợp |
| AVG của tỷ lệ nhóm là tỷ lệ tổng | Cần tổng tử số và tổng mẫu số, trừ khi hỏi một trung bình nhóm riêng |
| AVG của trung bình nhóm là trung bình mọi đối tượng | Cần trọng số theo số đối tượng phù hợp |
| Distinct count ngày cộng thành distinct count tháng | Các tập đối tượng có thể giao nhau |
| SUM DISTINCT số tiền sửa được phép nối nhân dòng | Nó khử giá trị bằng nhau, không khử theo thực thể |
| Không cộng được là không thể rollup | Có thể có công thức hoặc cấu trúc kết hợp khác |
| Giữ số liệu tổng là đủ cho mọi chỉ số sau này | Phụ thuộc thành phần và mức chi tiết còn được giữ |

## 16. Bài tập tự đánh giá

Hai nhóm có dữ liệu cùng ngày, cùng mốc chốt và đơn vị VND:

| Nhóm | Đơn đủ điều kiện | Đơn PAID | Giá trị đơn PAID |
| --- | ---: | ---: | ---: |
| X | 10 | 5 | 500 |
| Y | 30 | 24 | 3.600 |

Khách đã nhận diện ở X là `{K01, K02, K03}`, ở Y là `{K03, K04}`. Snapshot tổng số đơn đang mở tại ba mốc ngày liên tiếp lần lượt là 20, 15 và 10; mỗi snapshot đủ phạm vi và cùng nhịp.

Hãy tính và giải thích:

1. Tỷ lệ PAID của toàn bộ đơn.
2. Giá trị trung bình của mỗi đơn PAID toàn bộ.
3. Số khách khác nhau toàn bộ.
4. Số đang mở ở mốc cuối và trung bình số đang mở tại ba mốc.
5. Vì sao cộng 20 + 15 + 10 không cho số đơn khác nhau?
6. Cần giữ những thành phần nào để tính lại các chỉ số trên theo một kỳ dài hơn?

**Gợi ý tự đối chiếu:**

- Tổng đơn đủ điều kiện là 40, đơn PAID là 29. Tỷ lệ là `29 / 40 = 72,5%`, khác trung bình hai tỷ lệ 50% và 80% là 65%.
- Giá trị đơn PAID là 4.100 VND. Trung bình là `4.100 / 29`, xấp xỉ `141,38 VND`; cách làm tròn theo hợp đồng.
- Tập khách hợp có bốn phần tử, không phải tổng 3 + 2 = 5.
- Số đang mở tại mốc cuối là 10. Trung bình tại ba mốc là `(20 + 15 + 10) / 3 = 15`.
- Một đơn có thể hiện diện ở nhiều snapshot nên tổng 45 không là số đơn khác nhau và không là số dư cuối kỳ.
- Cần giữ tổng, số đếm đúng grain, phạm vi cùng thời gian; định danh hoặc cấu trúc phù hợp cho distinct count; snapshot hoặc lịch sử trạng thái đủ để chọn mốc và tính cách trung bình đã định. Một bộ số trung bình hoặc tỷ lệ cuối cùng không tự đủ cho mọi phép tính lại.
