# Kiểm chứng mô hình bằng truy vấn và trường hợp sử dụng thực tế

Một mô hình dữ liệu có sơ đồ đẹp, khóa được đặt tên rõ và các bảng đều nạp thành công vẫn có thể không đáp ứng người dùng. Báo cáo có thể cộng hai lần tiền bán khi nối với hoàn tiền, dùng khu vực hiện tại cho một giao dịch quá khứ hoặc không cập nhật đúng kỳ khi dữ liệu đến muộn.

Kiểm chứng mô hình là chứng minh rằng các bảng và quan hệ hỗ trợ được những câu hỏi đã thống nhất, với kết quả đúng và điều kiện vận hành phù hợp. Cần đi từ trường hợp sử dụng đến truy vấn, dữ liệu đối chiếu, kiểm tra bất biến và thử nghiệm thay đổi. Việc này áp dụng cho cả warehouse lẫn lakehouse, dù phép biến đổi được tổ chức bằng dbt, chạy trên Spark hay trên một engine SQL khác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Chuyển một trường hợp sử dụng thành hợp đồng đầu ra và truy vấn nghiệm thu.
- Thiết kế bộ dữ liệu nhỏ đủ phân biệt mô hình đúng với mô hình có lỗi.
- Kiểm tra grain, khóa, quan hệ và lịch sử trước khi kiểm tra chỉ tiêu.
- Nhận diện lỗi fanout khi nối nhiều bảng sự kiện.
- Phân biệt các câu hỏi thời gian có tổng giống nhau nhưng phân bổ theo ngày khác nhau.
- Kiểm chứng cập nhật, dữ liệu muộn, chạy lại, quyền và hiệu năng trong điều kiện sử dụng thực tế.

## 2. Kiểm chứng mô hình phải bao gồm những gì?

Có ít nhất năm lớp bằng chứng:

| Lớp | Câu hỏi | Ví dụ bằng chứng |
|---|---|---|
| Cấu trúc | Bảng có đúng kiểu, khóa và grain không? | Khóa duy nhất, không thiếu bắt buộc, kiểu tiền phù hợp |
| Quan hệ | Phép nối có đúng số dòng và đúng thực thể không? | Khóa ngoại, số lần khớp, kiểm tra lịch sử chiều |
| Ngữ nghĩa | Chỉ tiêu có đúng định nghĩa và thời gian không? | Truy vấn nghiệm thu cùng kết quả tính độc lập |
| Thay đổi | Kết quả còn đúng khi dữ liệu đến muộn, sửa hoặc chạy lại không? | Ca cập nhật, retry, backfill và phiên bản công bố |
| Sử dụng | Người dùng có nhận được đầu ra đúng quyền, đúng hạn và đủ nhanh không? | Truy vấn bằng danh tính thực hành, tải đại diện, thời điểm sẵn sàng |

Kiểm tra một khóa không rỗng chỉ chứng minh một điều kiện cấu trúc. Nó chưa chứng minh khóa nối đúng khách. Tổng tiền đúng toàn kỳ chưa chứng minh các ngày, sản phẩm hoặc khu vực đều đúng.

Kiểm chứng không nhất thiết phải tạo rất nhiều bài kiểm tra. Mỗi phép kiểm tra cần có một rủi ro hoặc yêu cầu cụ thể mà nó có khả năng phát hiện.

## 3. Từ trường hợp sử dụng đến hợp đồng đầu ra

Thay vì chỉ ghi “mô hình phục vụ phân tích bán hàng”, hãy xác định các câu hỏi mà mô hình phải trả lời:

1. Giá trị hàng bán theo ngày bán và sản phẩm là bao nhiêu?
2. Sau khi trừ các khoản hoàn đã ghi nhận, các giao dịch của từng ngày bán còn lại bao nhiêu?
3. Dòng điều chỉnh theo ngày hoàn khác thế nào với cách nhìn theo ngày bán?
4. Giá trị hàng bán theo khu vực khách tại thời điểm bán là bao nhiêu?
5. Có thể truy từ một số tổng hợp về đơn, dòng hàng và khoản hoàn tương ứng không?

Với từng câu hỏi, ghi rõ:

```text
Người dùng và hành động:
Grain đầu ra:
Phạm vi nguồn, trạng thái và kỳ:
Định nghĩa chỉ tiêu, đơn vị và dấu:
Ngày hoặc thời điểm dùng để phân nhóm:
Cách nhìn lịch sử:
Điều kiện dữ liệu đủ để công bố:
Quyền truy cập và mức phục vụ:
Kết quả/bằng chứng nghiệm thu:
```

Cùng một bảng có thể hỗ trợ nhiều câu hỏi, nhưng không nên dùng một tên chỉ tiêu mơ hồ cho những cách nhìn khác nhau. Nếu “doanh thu thuần” còn chưa được định nghĩa, chưa có một truy vấn duy nhất để chứng minh nó đúng.

## 4. Bộ dữ liệu nhỏ phải tạo ra khả năng phát hiện lỗi

Một fixture chỉ có một khách, một sản phẩm, một đơn và không có thay đổi thường quá dễ. Nhiều mô hình sai vẫn cho đúng kết quả trên fixture đó.

Bộ dữ liệu kiểm chứng nên có một số trường hợp có chủ đích:

- Một đơn có nhiều dòng hàng.
- Một dòng bán có nhiều khoản hoàn.
- Hai giao dịch có cùng giá trị tiền nhưng khác khóa.
- Một thực thể có thuộc tính đổi theo thời gian.
- Dữ liệu đến sau ngày nghiệp vụ.
- Một quan hệ thiếu hoặc một khóa bị lặp trong ca lỗi riêng.

Giữ fixture đủ nhỏ để có thể tính bằng tay. Dữ liệu lớn kiểm tra hiệu năng và hình dạng tải; nó không thay thế một bộ nhỏ giúp nhìn rõ ngữ nghĩa.

### 4.1. Không dùng cùng lỗi làm cả thực thi lẫn chuẩn đối chiếu

Nếu truy vấn kiểm tra sao chép nguyên công thức, phép nối và bộ lọc của mô hình, hai bên có thể cùng sai. Cần một căn cứ độc lập phù hợp: phép tính bằng tay trên fixture, dữ liệu nguồn có thẩm quyền hoặc cách đối soát khác về cấu trúc.

Với chỉ tiêu phức tạp, chủ sở hữu nghiệp vụ cần xác nhận định nghĩa và các ví dụ. Người viết SQL không nên tự quyết định mọi trường hợp chỉ vì engine cho phép thực hiện.

## 5. Tình huống xuyên suốt: bán hàng, hoàn tiền và khu vực khách

Tất cả dữ kiện dưới đây là giả định học tập. Tiền dùng **VND nguyên**, chưa có thuế, phí giao hàng hoặc tỷ giá. Ngày nghiệp vụ dùng năm **2026**, múi giờ **Asia/Ho_Chi_Minh**. Bộ chuẩn được đánh giá sau khi đã nhận đủ dữ liệu đến hết ngày 05/05.

### 5.1. Hợp đồng mô hình

- `fct_sale_line`: một dòng cho một dòng hàng đã bán được tính trong phạm vi bài.
- `fct_refund`: một dòng cho một khoản hoàn thành công của một dòng bán.
- `dim_customer_version`: một dòng cho một phiên bản thuộc tính khách theo khoảng hiệu lực nghiệp vụ.
- Giá trị hàng bán thuần giảm giá của dòng là `quantity × unit_price_vnd - line_discount_vnd`.
- `line_discount_vnd` là giảm giá của cả dòng, không phải giảm cho mỗi đơn vị.
- Hoàn tiền được lưu bằng số dương ở fact hoàn; khi tạo hoạt động có dấu thì mang dấu âm.
- Khoản hoàn gắn với khu vực tại thời điểm bán khi phân tích theo khu vực lịch sử của giao dịch.
- Bộ chuẩn không có sửa giao dịch, đảo khoản hoàn, hoàn vượt tiền dòng hoặc nhiều tiền tệ.

Các giả định giới hạn phạm vi kiểm chứng. Khi nguồn thực tế cho phép các tình huống khác, phải bổ sung hợp đồng và ca tương ứng.

### 5.2. Dimension khách có lịch sử

| customer_version_key | customer_id | region | valid_from | valid_to |
|---:|---|---|---|---|
| 101 | C1 | SOUTH | 2026-01-01 | 2026-05-03 |
| 102 | C1 | NORTH | 2026-05-03 | NULL |
| 201 | C2 | NORTH | 2026-01-01 | NULL |

Khoảng hiệu lực là nửa mở `[valid_from, valid_to)`. Khách C1 đổi khu vực đúng đầu ngày 03/05. `valid_to IS NULL` thể hiện không có mốc kết thúc đã biết trong mô hình của bài.

Đây là lịch sử đã xác nhận cho cách nhìn theo hiệu lực nghiệp vụ. Nếu cần tái dựng hệ thống đã biết gì tại một thời điểm quá khứ, phải có thêm lịch sử khả dụng hoặc phiên bản ghi nhận phù hợp.

### 5.3. Fact dòng bán

| sale_line_id | order_id | sale_date | customer_version_key | product_id | quantity | unit_price_vnd | line_discount_vnd | net_item_amount_vnd |
|---|---|---|---:|---|---:|---:|---:|---:|
| L1 | O1 | 2026-05-01 | 101 | A | 2 | 100000 | 20000 | 180000 |
| L2 | O1 | 2026-05-01 | 101 | B | 1 | 50000 | 0 | 50000 |
| L3 | O2 | 2026-05-02 | 201 | A | 1 | 120000 | 0 | 120000 |
| L4 | O3 | 2026-05-03 | 102 | B | 3 | 50000 | 10000 | 140000 |

`net_item_amount_vnd` là cột dẫn xuất theo công thức đã nêu. Trong triển khai có thể lưu vật lý hoặc tính trong mô hình; nếu lưu, phải kiểm tra nó không lệch với các thành phần.

### 5.4. Fact hoàn tiền

| refund_id | sale_line_id | refund_date | refund_amount_vnd |
|---|---|---|---:|
| R1 | L1 | 2026-05-04 | 20000 |
| R2 | L1 | 2026-05-05 | 30000 |
| R3 | L3 | 2026-05-05 | 10000 |

L1 có hai khoản hoàn hợp lệ. Chúng không phải bản sao cần loại. Không dùng `sale_line_id` làm khóa duy nhất của fact hoàn.

### 5.5. Kết quả tính độc lập

```text
Tiền hàng trước giảm = 200000 + 50000 + 120000 + 150000 = 520000
Giảm giá dòng = 20000 + 0 + 0 + 10000 = 30000
Giá trị hàng bán sau giảm = 520000 - 30000 = 490000
Hoàn tiền = 20000 + 30000 + 10000 = 60000
Giá trị sau các khoản hoàn trong phạm vi = 490000 - 60000 = 430000
```

Có bốn dòng bán, ba đơn và bảy đơn vị hàng. Bài chỉ cung cấp số tiền hoàn, không cung cấp số lượng hàng trả; vì vậy không thể tự suy ra số lượng hàng thuần sau trả.

Các số trên không chứng minh tiền đã thu ở một hệ thống thanh toán và không phải lợi nhuận. Tên đầu ra cần giữ đúng phạm vi dữ kiện của bài.

## 6. Kiểm tra cấu trúc và quan hệ trước khi truy vấn nghiệp vụ

Các SQL sau dùng những cấu trúc phổ biến. Người học tạo bảng/fixture theo schema trong bài, chọn kiểu tiền đủ phạm vi và kiểm tra cú pháp tương ứng với engine thực hành.

### 6.1. Khóa phải phản ánh grain

Ví dụ kiểm tra dòng bán bị trùng:

```sql
SELECT
    sale_line_id,
    COUNT(*) AS row_count
FROM fct_sale_line
GROUP BY sale_line_id
HAVING COUNT(*) > 1;
```

Kết quả mong đợi là không có dòng. Kiểm tra tương tự cho `refund_id` và `customer_version_key`. Thêm kiểm tra khóa không thiếu, vì một truy vấn nhóm không tự chứng minh `NULL` được phép hay không.

Nếu engine không thực thi `PRIMARY KEY`, việc khai báo khóa trong tài liệu không thay thế phép kiểm tra dữ liệu.

### 6.2. Không có khoản hoàn mồ côi

```sql
SELECT
    r.refund_id,
    r.sale_line_id
FROM fct_refund AS r
LEFT JOIN fct_sale_line AS s
    ON s.sale_line_id = r.sale_line_id
WHERE s.sale_line_id IS NULL;
```

Bộ chuẩn không trả dòng. Trong hệ thống thật, hoàn có thể đến trước dòng bán do hai nguồn trễ khác nhau. Khi đó cần trạng thái chờ đối soát và giới hạn thời gian phù hợp, thay vì xóa ngay bản ghi hợp lệ chưa nối được.

### 6.3. Khóa phiên bản phải có hiệu lực tại ngày bán

```sql
SELECT
    s.sale_line_id,
    s.customer_version_key,
    s.sale_date
FROM fct_sale_line AS s
LEFT JOIN dim_customer_version AS d
    ON d.customer_version_key = s.customer_version_key
WHERE d.customer_version_key IS NULL
   OR s.sale_date < d.valid_from
   OR (d.valid_to IS NOT NULL AND s.sale_date >= d.valid_to);
```

Bộ chuẩn không trả dòng. Kiểm tra này mạnh hơn việc khóa ngoại chỉ tồn tại: key 101 có tồn tại nhưng không đúng cho L4 ngày 03/05.

Cũng cần kiểm tra bản thân lịch sử dimension không chồng lấn trong phạm vi customer_id, mốc kết thúc lớn hơn mốc bắt đầu và các khoảng trống được xử lý theo hợp đồng.

### 6.4. Cột dẫn xuất phải khớp công thức

```sql
SELECT
    sale_line_id
FROM fct_sale_line
WHERE net_item_amount_vnd <>
      quantity * unit_price_vnd - line_discount_vnd
   OR net_item_amount_vnd IS NULL;
```

Truy vấn giả định các thành phần bắt buộc đã được kiểm tra không thiếu. Nếu một thành phần có thể `NULL`, cần quyết định cách diễn giải và viết kiểm tra phù hợp với logic ba giá trị, tránh để phép so sánh trở thành `UNKNOWN` rồi không phát hiện lỗi.

## 7. Trường hợp sử dụng 1: tổng theo ngày bán và sản phẩm

```sql
SELECT
    sale_date,
    product_id,
    SUM(quantity) AS sold_quantity,
    SUM(net_item_amount_vnd) AS net_item_amount_vnd
FROM fct_sale_line
GROUP BY sale_date, product_id
ORDER BY sale_date, product_id;
```

Kết quả chuẩn:

| Ngày bán | Sản phẩm | Số lượng | Giá trị hàng sau giảm, VND |
|---|---|---:|---:|
| 2026-05-01 | A | 2 | 180000 |
| 2026-05-01 | B | 1 | 50000 |
| 2026-05-02 | A | 1 | 120000 |
| 2026-05-03 | B | 3 | 140000 |

Ngoài tổng 490000, kiểm tra tập khóa `(sale_date, product_id)` và từng giá trị. Nếu L4 bị gán sang ngày 02/05, tổng toàn kỳ vẫn đúng nhưng bảng theo ngày đã sai.

### 7.1. Kiểm tra số đơn khác kiểm tra số dòng

```sql
SELECT
    COUNT(*) AS sale_line_count,
    COUNT(DISTINCT order_id) AS order_count,
    SUM(quantity) AS sold_quantity
FROM fct_sale_line;
```

Kết quả là 4 dòng bán, 3 đơn và 7 đơn vị hàng. Đặt tên `order_count` cho `COUNT(*)` trên fact dòng hàng sẽ tạo một chỉ tiêu sai dù không có phép nối nào.

Distinct order count cũng không cộng được tùy ý qua mọi nhóm: một đơn có sản phẩm A và B xuất hiện ở cả hai nhóm. Cộng số đơn riêng của hai nhóm có thể đếm cùng đơn hai lần.

## 8. Trường hợp sử dụng 2: trừ hoàn theo giao dịch bán gốc

Câu hỏi là: các giao dịch của mỗi ngày bán còn lại bao nhiêu sau tất cả khoản hoàn đã ghi nhận trong phạm vi đối soát? Vì hoàn có grain khác dòng bán, cần tổng hợp về grain dòng trước khi nối.

```sql
WITH refund_by_line AS (
    SELECT
        sale_line_id,
        SUM(refund_amount_vnd) AS refund_amount_vnd
    FROM fct_refund
    GROUP BY sale_line_id
)
SELECT
    s.sale_date,
    SUM(s.net_item_amount_vnd) AS sold_amount_vnd,
    SUM(COALESCE(r.refund_amount_vnd, 0)) AS refund_amount_vnd,
    SUM(
        s.net_item_amount_vnd - COALESCE(r.refund_amount_vnd, 0)
    ) AS amount_after_refunds_vnd
FROM fct_sale_line AS s
LEFT JOIN refund_by_line AS r
    ON r.sale_line_id = s.sale_line_id
GROUP BY s.sale_date
ORDER BY s.sale_date;
```

| Ngày bán | Giá trị bán | Hoàn thuộc giao dịch gốc | Sau hoàn |
|---|---:|---:|---:|
| 2026-05-01 | 230000 | 50000 | 180000 |
| 2026-05-02 | 120000 | 10000 | 110000 |
| 2026-05-03 | 140000 | 0 | 140000 |
| Tổng | 490000 | 60000 | 430000 |

`COALESCE` ở đây dựa trên hợp đồng: khi dữ liệu hoàn đã đủ theo phạm vi và không có dòng hoàn cho một dòng bán, phần hoàn trong phạm vi bằng 0. Nếu nguồn hoàn chưa được tiếp nhận đầy đủ, không được coi việc chưa thấy hoàn là bằng chứng hoàn bằng 0 trong một báo cáo đã chốt.

### 8.1. Ca lỗi fanout cần tạo ra kết quả sai nhìn thấy được

Nếu nối trực tiếp fact bán với fact hoàn, L1 xuất hiện hai lần. Tổng tiền bán trên tập nối tăng từ 490000 lên **670000**, vì 180000 của L1 bị cộng thêm một lần. Sau trừ tổng hoàn 60000, kết quả sai thành **610000**.

Đây là lý do fixture cần nhiều khoản hoàn cho cùng một dòng. Nếu mỗi dòng bán chỉ có tối đa một khoản hoàn, một truy vấn sai về tính tổng quát có thể vô tình vượt qua kiểm tra.

`SUM(DISTINCT net_item_amount_vnd)` không phải cách sửa. Hai dòng bán khác nhau có thể cùng giá trị; bỏ trùng theo tiền sẽ làm mất giao dịch hợp lệ. Cần đưa quan hệ về grain đúng hoặc dùng cách kết hợp fact phù hợp.

## 9. Trường hợp sử dụng 3: hoạt động theo ngày ghi nhận riêng

Một câu hỏi khác là: mỗi ngày có bao nhiêu giá trị bán và bao nhiêu hoàn được ghi nhận theo ngày của từng hoạt động? Cách này không đưa khoản hoàn về ngày bán gốc.

```sql
WITH signed_activity AS (
    SELECT
        sale_date AS activity_date,
        net_item_amount_vnd AS signed_amount_vnd
    FROM fct_sale_line

    UNION ALL

    SELECT
        refund_date AS activity_date,
        -refund_amount_vnd AS signed_amount_vnd
    FROM fct_refund
)
SELECT
    activity_date,
    SUM(signed_amount_vnd) AS activity_net_amount_vnd
FROM signed_activity
GROUP BY activity_date
ORDER BY activity_date;
```

| Ngày hoạt động | Giá trị có dấu, VND |
|---|---:|
| 2026-05-01 | 230000 |
| 2026-05-02 | 120000 |
| 2026-05-03 | 140000 |
| 2026-05-04 | -20000 |
| 2026-05-05 | -40000 |
| Tổng | 430000 |

Tổng toàn phạm vi giống phần trước nhưng phân bổ ngày khác. Một phép kiểm tra chỉ so tổng 430000 sẽ không phân biệt được hai định nghĩa.

Tên `activity_net_amount` giúp tránh khẳng định rằng đây là dòng tiền ngân hàng hoặc doanh thu kế toán. Nguồn dữ kiện hiện có chỉ bao gồm bán hàng và hoàn theo hợp đồng bài.

`UNION ALL` giữ các hoạt động hợp lệ, không tự loại bản sao do tiếp nhận. Bảo đảm danh tính sự kiện phải được thực hiện ở lớp chuẩn hóa trước đó.

## 10. Trường hợp sử dụng 4: khu vực tại thời điểm bán

```sql
SELECT
    d.region,
    SUM(s.net_item_amount_vnd) AS sold_amount_vnd
FROM fct_sale_line AS s
JOIN dim_customer_version AS d
    ON d.customer_version_key = s.customer_version_key
GROUP BY d.region
ORDER BY d.region;
```

Kết quả:

| Khu vực lịch sử | Giá trị bán, VND |
|---|---:|
| NORTH | 260000 |
| SOUTH | 230000 |

O1 của C1 thuộc SOUTH, O3 của cùng khách thuộc NORTH. Nếu chọn khu vực hiện tại của C1 cho mọi giao dịch, toàn bộ 490000 của bộ dữ liệu sẽ thuộc NORTH, vì C2 cũng ở NORTH.

Cả hai cách nhìn có thể hữu ích cho các nhu cầu khác nhau, nhưng không được gọi cùng một chỉ tiêu lịch sử mà không đổi hợp đồng.

### 10.1. Kiểm tra gán sai phiên bản dù tổng vẫn đúng

Trong một ca thử riêng, đổi `customer_version_key` của L4 từ 102 thành 101. Tổng tiền toàn hệ thống không đổi. Nhưng NORTH còn 120000, SOUTH tăng lên 370000, trái hợp đồng tại thời điểm bán.

Kiểm tra khóa ngoại đơn thuần không phát hiện vì 101 tồn tại. Kiểm tra ngày hiệu lực ở phần trước và kết quả theo khu vực đều có thể phát hiện.

### 10.2. Hoàn tiền được gắn về khu vực nào?

Theo hợp đồng bài, khoản hoàn gắn với khu vực của giao dịch bán gốc. Sau tổng hợp hoàn về dòng, kết quả sau hoàn theo khu vực là:

| Khu vực lịch sử | Giá trị bán | Hoàn | Sau hoàn |
|---|---:|---:|---:|
| NORTH | 260000 | 10000 | 250000 |
| SOUTH | 230000 | 50000 | 180000 |
| Tổng | 490000 | 60000 | 430000 |

Không nối khoản hoàn với khu vực hiện tại của khách rồi kết hợp với bán theo khu vực lịch sử, nếu hợp đồng đòi cùng một cách phân loại. Việc trộn hai cách nhìn có thể làm số theo khu vực khó giải thích dù tổng vẫn khớp.

## 11. Kiểm chứng khả năng truy vết và sử dụng

### 11.1. Truy từ tổng về chi tiết

Với con số SOUTH sau hoàn là 180000, người kiểm tra phải tìm được:

```text
O1/L1: bán 180000, hoàn R1 20000 và R2 30000 → còn 130000
O1/L2: bán 50000, không có hoàn trong phạm vi → còn 50000
Tổng: 180000
```

Sau đó cần lần tiếp về nguồn, phạm vi tiếp nhận và phiên bản phép biến đổi theo yêu cầu. Không nhất thiết chép toàn bộ payload nguồn vào mọi dòng tổng hợp; có thể dùng khóa, quan hệ lineage và metadata lần chạy.

### 11.2. Dùng truy vấn mà người dùng thật sự cần

Truy vấn nghiệm thu không chỉ gồm `SELECT COUNT(*)`. Nên có các truy vấn đại diện:

- Lọc một khoảng ngày và một khu vực được phép.
- Xem sản phẩm đóng góp vào một ngày tổng hợp.
- Truy về khoản hoàn tạo ra thay đổi số liệu.
- So sánh ngày bán với ngày hoạt động mà không trộn định nghĩa.
- Kiểm tra một khách đổi khu vực qua các thời điểm.

Nếu người dùng phải tự đoán join, tự loại trùng và tự sửa định nghĩa ở mỗi dashboard, mô hình chưa tạo đủ hợp đồng sử dụng. Có thể cần bảng phục vụ, view, mô hình ngữ nghĩa hoặc tài liệu rõ hơn.

### 11.3. Quyền cũng là một phần của kiểm chứng

Dùng các danh tính thực hành để kiểm tra người được phép đọc đúng đầu ra và người không có quyền không đọc được các trường hoặc vùng nguồn hạn chế. Khảo sát cả dashboard, engine và đường đọc tệp nếu nền tảng có nhiều cách truy cập.

Không dùng dữ liệu cá nhân thật chỉ để tạo fixture thuận tiện. Dữ liệu tổng hợp đủ cho các phép kiểm tra mô hình trong bài.

## 12. Kiểm chứng thay đổi theo thời gian

### 12.1. Dữ liệu đến muộn

Giả sử R2 có ngày hoàn 05/05 nhưng đến nền tảng vào 07/05. Khi R2 xuất hiện:

- Báo cáo theo ngày hoạt động phải cập nhật 05/05.
- Báo cáo theo ngày bán gốc phải cập nhật 01/05.
- Báo cáo khu vực lịch sử phải tăng khoản hoàn của SOUTH.
- Tổng sau hoàn giảm 30000 so với phiên bản trước khi có R2.

Ngày tiếp nhận dùng để phát hiện thay đổi không thay thế ngày nghiệp vụ bị ảnh hưởng. Đây là điều quan trọng khi viết mô hình dbt incremental hoặc một tác vụ Spark chỉ đọc dữ liệu mới.

### 12.2. Chạy lại cùng đầu vào

Sau khi chạy lại cùng phạm vi, tập khóa, số dòng và giá trị đầu ra phải giữ đúng hợp đồng. Nếu fact hoàn bị append thêm R1/R2/R3 một lần nữa, tổng hoàn tăng sai dù mọi tác vụ đều báo thành công.

Ca kiểm chứng nên so trước/sau theo khóa và giá trị, không chỉ trạng thái job. Cần biết lần ghi nào đã commit, checkpoint ở đâu và retry có đọc lại đầu vào hay không.

### 12.3. Sửa dữ kiện bán

Trong một ca độc lập, quantity của L4 được sửa từ 3 thành 2, giá và giảm giá tổng dòng giữ nguyên. Giá trị dòng mới là `2 × 50000 - 10000 = 90000`, giảm 50000.

Những đầu ra cần đổi gồm ngày bán 03/05, sản phẩm B, đơn O3, khu vực NORTH và các tổng có L4. Nếu chỉ sửa fact dòng mà không cập nhật bảng tổng hợp, mỗi bảng có thể trông hợp lệ riêng nhưng sản phẩm dữ liệu đã lệch nhau.

Ca sửa này không được cộng vào bộ chuẩn khi đối chiếu tổng 490000/430000. Mỗi phép thử phải có trạng thái đầu vào, kỳ vọng và cách đưa môi trường về trạng thái xác định.

### 12.4. Thêm phiên bản chiều hoặc sửa lịch sử

Một thay đổi tương lai không nhất thiết đòi cập nhật mọi fact quá khứ. Hiệu chỉnh lịch sử lại có thể yêu cầu gán lại phiên bản cho một phạm vi giao dịch.

Cần xác định loại thay đổi, người quyết định và phạm vi tính lại. Đừng dùng quy tắc “dimension thay đổi thì cập nhật toàn bộ” hoặc “fact không bao giờ được sửa” cho mọi tình huống.

## 13. Đối chiếu đầu ra một cách đầy đủ

Một quy trình so sánh có thể gồm:

1. Kiểm tra schema, kiểu, đơn vị và tên chỉ tiêu theo hợp đồng.
2. Kiểm tra khóa không thiếu và duy nhất ở grain đầu ra.
3. So tập khóa để phát hiện dòng thừa hoặc thiếu.
4. So giá trị theo từng khóa.
5. So các bất biến và lát cắt quan trọng theo ngày, nguồn, sản phẩm và khu vực.
6. Kiểm tra lại sau thay đổi, retry và backfill cần thiết.

Không mặc định thứ tự dòng có ý nghĩa khi truy vấn không có `ORDER BY`. Với tiền VND nguyên của bài, các phép tính cần khớp chính xác. Không đặt sai số làm tròn tùy ý để che chênh lệch.

### 13.1. Bất biến là gì?

Bất biến là điều phải giữ đúng trong phạm vi đã xác định, chẳng hạn:

```text
Tổng giá trị bán theo sản phẩm = tổng giá trị bán chi tiết
Tổng giá trị bán theo khu vực lịch sử = tổng chi tiết có phiên bản khách hợp lệ
Tổng sau hoàn = tổng bán - tổng hoàn trong cùng phạm vi
Mỗi dòng bán khớp đúng một phiên bản khách được phép
Mỗi khoản hoàn khớp đúng một dòng bán trong bộ chuẩn đã đầy đủ
```

Bất biến không thay thế ngữ nghĩa: cả hai vế có thể cùng dùng sai dữ liệu. Cần kết hợp kết quả chuẩn và đối soát nguồn để có bằng chứng mạnh hơn.

Cũng cần xét tính cộng được. Tổng số khách distinct theo từng ngày không nhất thiết bằng khách distinct toàn kỳ; không nên tạo một “bất biến” sai rồi ép mô hình tuân theo nó.

### 13.2. Tổng khớp không loại bỏ sai số bù nhau

Một ngày tăng 10000 và ngày khác giảm 10000 vẫn giữ tổng toàn kỳ. Hai khoản hoàn gắn nhầm dòng có thể giữ tổng hoàn nhưng làm sai sản phẩm hoặc khu vực.

Vì vậy, chọn mức chi tiết kiểm tra theo rủi ro. Đối với chỉ tiêu quan trọng, so từng khóa có thể cần thiết; với khối lượng lớn hơn, có thể tổ chức đối soát theo phân vùng rồi đi sâu vùng chênh lệch, miễn không coi tổng là bằng chứng duy nhất.

## 14. Hiệu năng và thời gian sẵn sàng là điều kiện của trường hợp sử dụng

Sau khi giữ được ngữ nghĩa, đo trên dữ liệu và truy vấn đại diện:

- Thời gian từ nguồn đủ điều kiện đến đầu ra được công bố.
- Độ trễ p95/p99, tỷ lệ lỗi và timeout cho tải đọc.
- Mức đồng thời và phân bố loại truy vấn.
- Số byte quét, sort, shuffle, spill và bộ nhớ theo engine.
- Thời gian cập nhật, backfill và ảnh hưởng lên báo cáo đang chạy.
- Chi phí lưu trữ, tính toán và công việc vận hành áp dụng.

Fixture bốn dòng không chứng minh hiệu năng trên hai năm dữ liệu. Một bộ đo lớn chỉ lặp lại cùng truy vấn trên cache ấm cũng chưa đại diện cho mọi cách sử dụng.

Ghi rõ cấu hình, phiên bản, trạng thái cache và phạm vi thử. Không buộc mọi mô hình dùng cùng kế hoạch vật lý; điều cần giữ là đầu ra, quyền, mức phục vụ và giới hạn chi phí.

Nếu cần một bảng tổng hợp để đáp ứng tốc độ, kiểm chứng nó với dữ liệu chi tiết và kiểm tra đường cập nhật sau dữ liệu muộn. Tối ưu đọc tạo thêm trách nhiệm đồng bộ, không làm trách nhiệm đó biến mất.

## 15. Đưa bằng chứng vào quy trình DataOps

### 15.1. Với dbt

Có thể tổ chức kiểm tra khóa, quan hệ, dữ liệu kỳ vọng và các phép đối soát nghiệp vụ trên engine được hỗ trợ. Fixture nhỏ giúp kiểm tra thay đổi mô hình, nhưng cần bổ sung kiểm tra trên dữ liệu vận hành cho độ mới, bao phủ và xung đột thực tế.

Mô hình incremental cần có ca kiểm tra phạm vi ảnh hưởng, không chỉ ca full refresh. Một logic đúng khi xây lại toàn bộ vẫn có thể sai khi chỉ đọc lô mới.

### 15.2. Với Spark

Dùng cùng hợp đồng và fixture để so kết quả, đồng thời kiểm tra kiểu tiền, ngày giờ và phép join. Thử dữ liệu lệch hoặc nhiều khoản hoàn để phát hiện tăng số dòng và tải tài nguyên.

Nếu nhiều engine cùng dùng bảng lakehouse, cần kiểm chứng giao thức bảng, schema và tính năng đọc/ghi. Khả năng đọc chung tệp không tự bảo đảm cùng ngữ nghĩa hoặc cập nhật an toàn.

### 15.3. Với điều phối và công bố

Các kiểm tra quan trọng cần gắn với điều kiện công bố. Nếu đối soát thất bại mà pipeline vẫn cập nhật dashboard như dữ liệu đã chốt, kiểm tra chưa bảo vệ được người dùng.

Bộ điều phối nên theo phạm vi dữ liệu và phụ thuộc cần thiết. “Tác vụ hoàn thành” khác “mọi nguồn của kỳ đã đủ và mọi bảng phục vụ cùng sẵn sàng”.

### 15.4. Lưu bằng chứng đủ để giải thích quyết định

Với mỗi lần nghiệm thu hoặc thay đổi lớn, ghi:

```text
Phiên bản mô hình/code và cấu hình
Fixture hoặc phạm vi nguồn được dùng
Truy vấn/cách kiểm tra và kết quả kỳ vọng
Kết quả thực tế, chênh lệch và cách xử lý
Phiên bản tham chiếu hoặc dimension liên quan
Giới hạn hiệu năng/quyền/phạm vi chưa kiểm chứng
Chủ sở hữu xác nhận và điều kiện công bố
```

Không phải mọi thay đổi nhỏ đều cần chạy lại mọi phép thử lớn. Chọn kiểm tra theo ảnh hưởng và rủi ro, giữ những ca có khả năng phát hiện lỗi quan trọng thay vì tích lũy phép kiểm tra lặp lại cùng một điều.

## 16. Bài tập tự kiểm tra

### Bài 1: Tìm fixture không đủ mạnh

Một mô hình nối trực tiếp fact bán với fact hoàn. Bộ thử chỉ có một khoản hoàn cho mỗi dòng bán và tổng tiền đúng.

Vì sao chưa đủ kết luận mô hình đúng? Hãy thêm một ca nhỏ có khả năng phân biệt logic đúng với logic fanout và nêu kết quả cần kiểm tra.

### Bài 2: Phân biệt số đơn và số dòng

Dùng bộ chuẩn của bài. `COUNT(*)` trên fact dòng bán là bao nhiêu? `COUNT(DISTINCT order_id)` là bao nhiêu? Vì sao cộng số đơn riêng của nhóm sản phẩm A và B có thể khác số đơn toàn kỳ?

### Bài 3: Tổng đúng nhưng lịch sử sai

L4 ngày 03/05 được gán nhầm customer version 101. Tổng tiền bán vẫn 490000.

Kết quả NORTH và SOUTH sai thành bao nhiêu? Phép kiểm tra nào phát hiện được mà khóa ngoại tồn tại không phát hiện?

### Bài 4: Hai cách nhìn thời gian

Sau khi đã có đầy đủ ba khoản hoàn, giá trị sau hoàn của ngày bán 01/05 là bao nhiêu? Giá trị hoạt động có dấu của ngày 05/05 là bao nhiêu?

Vì sao không đặt hai cột cùng tên mà không giải thích? Phép đối chiếu nào giúp phát hiện chọn sai ngày dù tổng toàn kỳ khớp?

### Bài 5: Dữ liệu đến muộn

R2 đến ngày 07/05 nhưng refund_date là 05/05 và dòng bán L1 thuộc 01/05.

Hãy liệt kê phạm vi ngày cần cập nhật cho hai báo cáo thời gian, khu vực bị ảnh hưởng và mức thay đổi của tổng sau hoàn. Vì sao chỉ xây lại phân vùng ngày 07/05 là sai?

### Bài 6: Đủ điều kiện công bố chưa?

Fact chi tiết mới đã qua kiểm tra, nhưng bảng tổng hợp còn phiên bản cũ. Truy vấn mẫu trên mỗi bảng đều không có khóa trùng và mở trong một giây.

Có đủ bằng chứng công bố sản phẩm dữ liệu chưa? Cần bổ sung điều kiện gì về tính nhất quán phiên bản, đối soát và truy cập người dùng?

## 17. Gợi ý tự đối chiếu

**Bài 1:** Quan hệ một-nhiều chưa được kích hoạt trong fixture. Có thể thêm khoản hoàn thứ hai cho cùng dòng bán, giống L1 có R1/R2. Kiểm tra số dòng sau join và tổng tiền bán: join trực tiếp trong bộ chuẩn làm tổng bán tăng lên 670000, kết quả sau hoàn sai thành 610000. Tổng hợp hoàn về dòng trước khi nối giữ tổng bán 490000 và sau hoàn 430000.

**Bài 2:** Có 4 dòng bán và 3 đơn. Sản phẩm A có O1/O2; B có O1/O3. Mỗi nhóm có 2 đơn nhưng cộng thành 4 đã tính O1 hai lần, trong khi toàn kỳ chỉ có 3 đơn. Distinct count không tự cộng được qua các nhóm chồng lấn.

**Bài 3:** NORTH còn 120000, SOUTH thành 370000. Key 101 tồn tại nhưng hết hiệu lực trước ngày L4. Kiểm tra sale_date thuộc khoảng hiệu lực, cùng kết quả chuẩn theo khu vực, sẽ phát hiện lỗi. Tổng tiền toàn kỳ và khóa ngoại tồn tại đều chưa đủ.

**Bài 4:** Ngày bán 01/05 có 230000 trừ 50000 hoàn liên quan, còn 180000. Ngày hoạt động 05/05 có R2/R3 nên bằng -40000. Hai số trả lời hai câu hỏi khác nhau. Đối chiếu tập khóa ngày và từng giá trị theo hợp đồng phát hiện sai lệch, thay vì chỉ so tổng 430000.

**Bài 5:** Báo cáo theo ngày hoàn cập nhật 05/05, báo cáo theo ngày bán cập nhật 01/05; khoản hoàn thuộc SOUTH theo phiên bản khách của L1. Tổng sau hoàn giảm 30000. Ngày tiếp nhận chỉ là mốc phát hiện dữ liệu mới, không phải kỳ nghiệp vụ nhận tác động.

**Bài 6:** Chưa đủ. Cần bảo đảm tập đầu ra phục vụ cùng phạm vi/phiên bản theo hợp đồng, tổng hợp khớp chi tiết và đã công bố qua đường người dùng được phép truy cập. Có thể giữ phiên bản đã kiểm tra trước đó hoặc dùng cơ chế công bố cả tập phiên bản phù hợp. Khóa duy nhất và tốc độ từng bảng không thay thế điều kiện đầu cuối.

## 18. Ghi nhớ

Kiểm chứng mô hình bắt đầu từ câu hỏi sử dụng, grain, thời gian và định nghĩa chỉ tiêu. Một bộ dữ liệu nhỏ có nhiều quan hệ, lịch sử và trường hợp biên giúp phát hiện những lỗi mà tổng toàn kỳ hoặc sơ đồ khóa không thể chỉ ra.

Hãy chứng minh tính đúng theo khóa và lát cắt, kiểm tra thay đổi và công bố, rồi đo mức phục vụ trên tải đại diện. Khi đưa các bằng chứng đó vào dbt, Spark, điều phối và DataOps, mô hình warehouse hoặc lakehouse trở thành một hợp đồng có thể vận hành và giải thích được.