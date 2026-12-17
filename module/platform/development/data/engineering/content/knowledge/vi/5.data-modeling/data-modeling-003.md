# Lựa chọn chuẩn hóa và phi chuẩn hóa theo kiểu truy cập

Một ứng dụng đặt hàng cần cập nhật địa chỉ của khách hàng mà không sửa hàng nghìn dòng đơn cũ. Một báo cáo doanh thu theo sản phẩm lại cần đọc rất nhiều dòng hàng và gắn thông tin sản phẩm để tổng hợp. Nếu chỉ dùng một quy tắc “càng ít bảng càng tốt” hoặc “mọi thứ đều phải chuẩn hóa tối đa”, ít nhất một trong hai nhu cầu có thể trở nên khó thực hiện.

Chuẩn hóa và phi chuẩn hóa là những lựa chọn về cách biểu diễn quan hệ và đặt dữ liệu. Chúng ảnh hưởng đến tính nhất quán khi ghi, số phép nối khi đọc, khả năng lưu lịch sử, chi phí cập nhật và cách ngăn người dùng cộng sai chỉ tiêu. Lựa chọn phù hợp bắt đầu từ ngữ nghĩa dữ liệu và kiểu truy cập, rồi được kiểm chứng trên tải thực tế.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao chuẩn hóa giúp hạn chế bất thường khi thêm, sửa và xóa dữ liệu.
- Phân biệt dữ liệu lặp không cần thiết với dữ kiện lịch sử có ý nghĩa riêng.
- Chọn mô hình cho giao dịch, phân tích, phục vụ ứng dụng và dữ liệu bán cấu trúc.
- Nhận diện thay đổi grain và lỗi nhân chỉ tiêu khi nối hoặc trải rộng bảng.
- Xác định nguồn có thẩm quyền, quy tắc cập nhật và hợp đồng độ mới cho dữ liệu phi chuẩn hóa.
- Lập phương án kiểm chứng bằng tính đúng, tải đọc/ghi, khả năng phục hồi và chi phí vận hành.

## 2. Chuẩn hóa nhằm bảo vệ những phụ thuộc nào?

### 2.1. Phụ thuộc hàm là quan hệ về ý nghĩa

Một phụ thuộc hàm `X → Y` có nghĩa: trong phạm vi quan hệ và hợp đồng đang xét, một giá trị X xác định một giá trị Y.

Ví dụ:

```text
customer_id → customer_name, current_region
product_id → current_product_name
(order_id, line_no) → product_id, quantity, unit_price_at_order
```

Điều này không chỉ là quan sát rằng dữ liệu hôm nay chưa có xung đột. Nó là quy tắc nghiệp vụ cần duy trì. Khóa cũng phải có phạm vi: `customer_id` của hai hệ thống khác nhau không tự là cùng một khách nếu chưa có quy tắc định danh dùng chung.

Thêm cột thời gian có thể thay đổi phụ thuộc. Với lịch sử nhiều phiên bản sản phẩm, `product_id` không còn xác định duy nhất mọi tên từng được dùng; có thể cần khóa phiên bản hoặc khoảng hiệu lực.

### 2.2. Một bảng rộng có thể chứa nhiều loại dữ kiện

Giả sử có bảng:

```text
order_line_report(
    order_id, line_no, order_date,
    customer_id, customer_name,
    product_id, current_product_name,
    quantity, unit_price_at_order
)
```

Nếu khóa là `(order_id, line_no)`:

- `order_date` được xác định bởi `order_id`, không cần toàn bộ khóa dòng hàng.
- `customer_name` theo nghĩa tên hiện tại được xác định bởi `customer_id`.
- `current_product_name` được xác định bởi `product_id`.
- `quantity` và `unit_price_at_order` thuộc dữ kiện của dòng hàng.

Trộn các dữ kiện đó có thể tạo nhiều bản sao của cùng một tên hiện tại. Khi sửa tên sản phẩm, phải cập nhật mọi dòng liên quan nếu muốn bảng luôn phản ánh hiện tại.

### 2.3. Ba loại bất thường do dữ liệu dư thừa

| Bất thường | Ví dụ trong bảng rộng dùng làm nơi ghi chính |
|---|---|
| Thêm | Không thêm được sản phẩm chưa từng xuất hiện trong đơn nếu sản phẩm chỉ tồn tại trong dòng hàng |
| Cập nhật | Đổi tên sản phẩm ở một số dòng nhưng bỏ sót các dòng khác, làm cùng mã có nhiều tên hiện tại |
| Xóa | Xóa dòng đơn cuối cùng của một sản phẩm rồi vô tình mất thông tin sản phẩm cần giữ |

Chuẩn hóa phân tách các sự thật theo phụ thuộc và khóa để giảm những vấn đề này. Nó không tự bảo đảm ứng dụng thực thi mọi quy tắc; vẫn cần ràng buộc, giao dịch, kiểm tra và quyền phù hợp.

## 3. Hiểu các dạng chuẩn ở mức có thể áp dụng

Không cần biến mọi quyết định thành bài tập ký hiệu, nhưng cần hiểu những nguyên tắc cơ bản:

| Dạng chuẩn | Ý tưởng cốt lõi | Câu hỏi thực hành |
|---|---|---|
| 1NF | Quan hệ có các thuộc tính với giá trị thuộc miền đã định, không dùng các nhóm cột lặp để biểu diễn một danh sách thay đổi | Có đang dùng `item_1`, `item_2`, `item_3` hoặc nhét nhiều mã cần thao tác độc lập vào chuỗi phân cách không? |
| 2NF | Với các khóa ứng viên ghép, thuộc tính không khóa phụ thuộc đầy đủ vào khóa, thay vì chỉ một phần khóa | Ngày đơn có đang lặp trên mọi dòng chỉ vì khóa bảng gồm order_id và line_no không? |
| 3NF | Với mỗi phụ thuộc không tầm thường `X → A`, X là siêu khóa hoặc A thuộc một khóa ứng viên | Có đang lưu tên hiện tại của khách như một thuộc tính phụ thuộc qua customer_id trong bảng đơn không? |

Khóa ứng viên là tập thuộc tính tối thiểu có thể định danh duy nhất một dòng. Siêu khóa cũng định danh được dòng nhưng có thể chứa thuộc tính thừa. Quyết định chỉ dựa trên khóa chính được chọn có thể bỏ sót các phụ thuộc liên quan những khóa ứng viên khác.

Cách giải thích quen thuộc “thuộc tính không khóa không phụ thuộc bắc cầu vào khóa” hữu ích cho nhiều ví dụ 3NF đơn giản, nhưng không thay thế định nghĩa khi có nhiều khóa ứng viên.

### 3.1. Thêm khóa kỹ thuật không xóa phụ thuộc nghiệp vụ

Nếu thêm `row_id` vào bảng rộng, không vì thế mà tên sản phẩm hiện tại ngừng phụ thuộc `product_id`. Khóa kỹ thuật giúp định danh dòng, nhưng không loại bỏ nhu cầu kiểm tra các khóa và phụ thuộc tự nhiên.

Tương tự, mọi bảng đều có một cột `id` không chứng minh mô hình đã chuẩn hóa tốt. Cần xem những sự thật khác nhau có đang bị sao chép vào nhiều dòng hay không.

### 3.2. Mảng và JSON không nên được đánh giá chỉ bằng khẩu hiệu về tính nguyên tử

Trong mô hình quan hệ cổ điển, danh sách phần tử cần thao tác độc lập thường được biểu diễn bằng quan hệ con. Engine hiện đại có thể hỗ trợ kiểu mảng, struct hoặc JSON với các phép toán riêng.

Việc chọn các kiểu đó cần gắn với miền dữ liệu, ngữ nghĩa và truy cập. Không thể kết luận mọi cột JSON đều là thiết kế xấu, cũng không thể kết luận lưu mọi thứ vào JSON làm các phụ thuộc và khóa biến mất.

Nếu dòng hàng cần cập nhật theo khóa, kiểm tra quan hệ, nối với sản phẩm và tổng hợp thường xuyên, bảng con thường biểu đạt những yêu cầu đó rõ. Nếu một cấu trúc chủ yếu được đọc nguyên tài liệu và phù hợp với engine, biểu diễn lồng có thể hữu ích.

## 4. Phi chuẩn hóa là một quyết định có trách nhiệm cập nhật

Phi chuẩn hóa chủ động đưa các dữ kiện vốn có thể tách ra vào cùng biểu diễn, hoặc tạo dữ liệu tổng hợp/dẫn xuất để phục vụ truy cập. Các dạng thường gặp:

- Lặp thuộc tính sản phẩm trên bảng dòng bán hàng.
- Gộp một số cấp phân loại sản phẩm vào cùng bảng chiều.
- Lưu một số chỉ tiêu đã tính sẵn trong bảng phục vụ.
- Tạo bảng tổng hợp theo ngày, cửa hàng và nhóm sản phẩm.
- Đặt danh sách con trong cấu trúc lồng để đọc cùng cha.
- Tạo một bảng rộng dành cho một nhóm truy vấn cụ thể.

Phi chuẩn hóa thường đổi một phần công việc đọc thành công việc xây, lưu và cập nhật biểu diễn. Nó có thể giảm số phép nối hoặc lượng dữ liệu phải quét, nhưng không tự nhanh hơn trong mọi trường hợp.

### 4.1. Cần biết đâu là nguồn có thẩm quyền

Với một bản sao thuộc tính, phải trả lời:

```text
Dữ kiện gốc do hệ thống hoặc bảng nào quyết định?
Bản sao biểu diễn hiện tại hay một thời điểm quá khứ?
Ai cập nhật và bằng cơ chế nào?
Độ trễ giữa nguồn và bản sao được chấp nhận là bao nhiêu?
Khi hai nơi khác nhau, đối soát và sửa theo bên nào?
Có thể xây lại từ đâu và trong thời gian nào?
```

Một bảng đọc được sinh từ pipeline khác với việc cho nhiều ứng dụng cùng sửa các bản sao. Mô hình một nguồn ghi có thẩm quyền và nhiều biểu diễn đọc có thể giúp giảm xung đột, nhưng vẫn cần kiểm soát độ mới, xóa và khả năng phục hồi.

### 4.2. Tránh hai nguồn sự thật do cập nhật độc lập

Nếu ứng dụng sửa `product_name` trong bảng sản phẩm còn người dùng sửa cùng thuộc tính trong bảng báo cáo, cần một quy tắc thẩm quyền rõ. Nếu không, khó xác định giá trị nào phải thắng khi đồng bộ.

Đối với đầu ra dẫn xuất, thường nên thay đổi logic hoặc dữ liệu nguồn theo quy trình, rồi tái tạo đầu ra. Những điều chỉnh thủ công thực sự cần thiết phải có mô hình và dấu vết riêng, thay vì sửa lén bản tổng hợp rồi để lần chạy sau ghi đè.

## 5. Dữ kiện lịch sử khác với bản sao dư thừa

### 5.1. Giá hiện tại khác giá đã thỏa thuận lúc mua

Giả sử `products.current_price_vnd` hiện là 120000, còn một dòng hàng được mua trước đó có `unit_price_at_order_vnd` bằng 100000.

Lưu cả hai không nhất thiết là lỗi dư thừa. Chúng mô tả hai dữ kiện khác nhau: giá hiện tại của danh mục và giá thực tế của một giao dịch. Đổi giá hiện tại không được tự làm thay đổi số tiền của đơn cũ.

Không dùng chuẩn hóa như lý do bỏ giá giao dịch rồi tính lại mọi đơn từ bảng giá hiện tại. Tính ít cột hơn nhưng mất ngữ nghĩa là thiết kế sai.

### 5.2. Địa chỉ hoặc khu vực có thể có nhiều ý nghĩa

- Địa chỉ liên hệ hiện tại của khách.
- Địa chỉ giao hàng đã xác nhận cho một đơn.
- Khu vực khách thuộc về tại thời điểm bán.
- Khu vực hiện tại dùng để nhìn lại toàn bộ lịch sử.

Những trường này có thể khác nhau một cách hợp lệ. Cần tên và hợp đồng rõ, thay vì cùng đặt là `region` rồi tranh luận có nên lặp hay không.

### 5.3. Bảng chiều lịch sử phải gắn với cách truy vấn

Khi cần báo cáo theo phiên bản thuộc tính tại thời điểm giao dịch, có thể dùng bảng chiều giữ lịch sử, chẳng hạn nhiều phiên bản có khoảng hiệu lực theo một thiết kế SCD phù hợp.

Một khóa phiên bản chiều trong fact giúp chọn đúng phiên bản đã xác định. Nếu chỉ nối bằng khóa khách vào tất cả phiên bản chiều, một giao dịch có thể nhân thành nhiều dòng. Nếu dùng khoảng thời gian, cần kiểm tra không chồng lấn và xử lý đúng ranh giới hiệu lực.

Việc ghi thuộc tính lịch sử trực tiếp vào fact cũng có thể hợp lệ trong một thiết kế, nhưng phải cân nhắc kích thước, khả năng sửa và sự thống nhất với các đầu ra khác. Quyết định phụ thuộc câu hỏi lịch sử, không chỉ số bảng.

## 6. Chọn theo kiểu truy cập

| Kiểu truy cập | Đặc điểm cần ưu tiên | Hướng mô hình thường đáng xem xét |
|---|---|---|
| Giao dịch, cập nhật chọn lọc | Ràng buộc, tính nhất quán khi ghi, thao tác nhiều thực thể | Các bảng theo thực thể/quan hệ, chuẩn hóa phù hợp và giao dịch |
| Phân tích đa chiều | Quét lớn, lọc theo chiều, tổng hợp theo nhiều lát cắt | Fact với grain rõ và dimension; một số chiều được phi chuẩn hóa |
| Báo cáo cố định, tần suất cao | Đọc lặp lại cùng chỉ tiêu, hạn phản hồi rõ | Bảng tổng hợp hoặc bảng rộng có kiểm soát |
| API tra cứu theo khóa | Ít thực thể, cần đầu ra đúng hình dạng với độ trễ thấp | Biểu diễn đọc chuyên dụng nếu cần, có nguồn và quy tắc đồng bộ |
| Đọc nguyên tài liệu cha/con | Các phần tử thường được dùng cùng nhau | Dữ liệu lồng nếu engine và cơ chế cập nhật phù hợp |
| Khám phá chưa biết trước | Cần chi tiết, nhiều cách nối và câu hỏi thay đổi | Dữ liệu chuẩn hóa/tích hợp đủ chi tiết, thêm mô hình phục vụ dần |

Đây là định hướng, không phải quy tắc tuyệt đối. Một hệ thống SQL duy nhất có thể phục vụ nhiều loại tải ở quy mô phù hợp. Một bảng chuẩn hóa có thể truy vấn nhanh với chỉ mục và kế hoạch tốt; một bảng rộng có thể chậm vì quá lớn hoặc phải cập nhật nhiều.

### 6.1. Không dùng số phép JOIN làm thước đo duy nhất

Một phép join trên khóa đúng và dữ liệu được tổ chức tốt có thể rất hiệu quả. Bỏ join bằng cách lặp cột dài trên hàng tỷ dòng có thể làm tăng I/O và chi phí cập nhật, dù định dạng cột có khả năng nén phần lặp.

Cần đo lượng dữ liệu đọc, số dòng sau join, thời gian, bộ nhớ, shuffle và mức đồng thời. Nếu một truy vấn sai grain tạo hàng triệu dòng ngoài ý muốn, phi chuẩn hóa không phải cách sửa ngữ nghĩa đó.

### 6.2. Tối ưu mô hình chuẩn trước khi tạo thêm bản sao

Trước khi sao chép dữ liệu, kiểm tra:

- Có đang đọc cột hoặc lịch sử không cần thiết không?
- Có chỉ mục, thống kê hoặc tổ chức dữ liệu phù hợp không?
- Bộ lọc có được áp dụng đúng phạm vi không?
- Grain và quan hệ một-nhiều có làm nhân dòng không?
- Có thể tổng hợp dữ liệu con trước khi nối không?
- Nhu cầu là một truy vấn chậm đơn lẻ hay cả một nhóm truy cập lặp lại?

Nếu vẫn cần một biểu diễn mới, các số đo đó giúp xác định nó phải cải thiện điều gì.

## 7. Tình huống xuyên suốt: đơn hàng và dòng hàng

Tất cả dữ kiện dưới đây là giả định học tập. Số tiền là VND nguyên, chưa có thuế hoặc hoàn tiền. Mỗi đơn đã hoàn tất theo phạm vi bài và phí giao hàng được thu một lần cho đơn.

### 7.1. Các bảng theo thực thể và sự kiện

```text
customers
- customer_id: khóa khách
- current_customer_name

products
- product_id: khóa sản phẩm
- current_product_name

orders
- order_id: khóa đơn
- customer_id: khóa khách
- order_date: ngày nghiệp vụ đã chuẩn hóa
- shipping_fee_vnd: phí giao hàng của cả đơn

order_lines
- order_id, line_no: khóa ghép của dòng hàng
- product_id: khóa sản phẩm
- quantity
- unit_price_at_order_vnd
- line_discount_vnd: tổng tiền giảm của dòng, không phải giảm mỗi đơn vị
```

Giá dòng hàng là dữ kiện giao dịch. `current_product_name` là tên hiện tại để hiển thị; ví dụ không mô phỏng lịch sử đổi tên. Trong nền tảng thật cần xác định cách nhìn lịch sử trước khi dùng tên này cho mọi báo cáo.

### 7.2. Dữ liệu mẫu

Bảng đơn:

| order_id | customer_id | order_date | shipping_fee_vnd |
|---|---|---|---:|
| O1 | C1 | 2026-05-01 | 30000 |
| O2 | C2 | 2026-05-01 | 20000 |

Bảng dòng hàng:

| order_id | line_no | product_id | quantity | unit_price_at_order_vnd | line_discount_vnd |
|---|---:|---|---:|---:|---:|
| O1 | 1 | A | 2 | 100000 | 20000 |
| O1 | 2 | B | 1 | 50000 | 0 |
| O2 | 1 | A | 3 | 80000 | 0 |

Quy tắc tính:

```text
Giá trị hàng thuần của dòng
    = quantity × unit_price_at_order_vnd - line_discount_vnd

Tổng tiền đơn trong bài
    = tổng giá trị hàng thuần của các dòng + shipping_fee_vnd
```

Vì đã dùng giảm giá tổng dòng, không nhân `line_discount_vnd` thêm với quantity.

Kết quả đối chiếu:

| Đơn | Giá trị hàng thuần | Phí giao hàng | Tổng tiền đơn |
|---|---:|---:|---:|
| O1 | 230000 | 30000 | 260000 |
| O2 | 240000 | 20000 | 260000 |
| Tổng | 470000 | 50000 | 520000 |

Các con số chỉ mô tả giá trị đơn theo hợp đồng bài, không chứng minh đã thu tiền và không phải lợi nhuận.

## 8. Một bảng rộng có thể làm chỉ tiêu bị nhân như thế nào?

Giả sử nối orders vào order_lines rồi tạo bảng mỗi dòng là một dòng hàng:

| Đơn/dòng | Giá trị hàng thuần | shipping_fee_vnd được lặp |
|---|---:|---:|
| O1/1 | 180000 | 30000 |
| O1/2 | 50000 | 30000 |
| O2/1 | 240000 | 20000 |

Nếu cộng `shipping_fee_vnd` trên ba dòng, được **80000**, trong khi phí đúng là **50000**. Tổng giá trị hàng cộng phí bị tính thành **550000**, cao hơn tổng đúng 520000 là 30000.

Lỗi xuất hiện vì phí có grain đơn nhưng được cộng ở grain dòng hàng. Việc bảng rộng truy vấn thuận tiện không làm chỉ tiêu đó trở thành cộng được theo mọi dòng.

### 8.1. Tổng hợp đúng cấp độ trước khi nối

SQL dưới đây dùng các cấu trúc phổ biến; người học tạo bảng theo schema ở phần trước và kiểm tra kiểu số phù hợp với engine thực hành:

```sql
WITH line_amounts AS (
    SELECT
        order_id,
        line_no,
        quantity * unit_price_at_order_vnd - line_discount_vnd
            AS net_item_amount_vnd
    FROM order_lines
),
order_item_totals AS (
    SELECT
        order_id,
        SUM(net_item_amount_vnd) AS net_item_amount_vnd
    FROM line_amounts
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.order_date,
    t.net_item_amount_vnd,
    o.shipping_fee_vnd,
    t.net_item_amount_vnd + o.shipping_fee_vnd AS order_total_vnd
FROM orders AS o
JOIN order_item_totals AS t
    ON t.order_id = o.order_id
ORDER BY o.order_id;
```

Bảng `order_item_totals` có một dòng mỗi đơn, nên phép nối về đơn có grain phù hợp. Bài giả định mỗi đơn có ít nhất một dòng hàng hợp lệ. Nếu đơn rỗng được phép, cần một hợp đồng riêng và có thể dùng left join với cách diễn giải giá trị thiếu đã xác nhận.

### 8.2. Không dùng DISTINCT để che lỗi grain

`SUM(DISTINCT shipping_fee_vnd)` cũng không đúng nói chung. Nếu hai đơn khác nhau cùng có phí 30000, biểu thức chỉ cộng mức phí đó một lần dù cả hai đều là khoản phí hợp lệ.

Cần phân biệt theo khóa đơn hoặc tổng hợp ở grain đơn. `DISTINCT` trên giá trị tiền không tạo ra danh tính giao dịch.

### 8.3. Nếu cần phân bổ phí cho sản phẩm

Báo cáo theo sản phẩm có thể cần phân bổ phí đơn xuống dòng hàng. Khi đó phải có quy tắc, chẳng hạn theo giá trị hàng, số lượng, khối lượng hoặc một quy ước nghiệp vụ khác.

Cần xác định mẫu số, trường hợp tổng bằng 0, cách làm tròn và phân bổ phần dư để tổng phí đã phân bổ đúng bằng phí đơn. Không tự chia đều theo số dòng chỉ vì cách đó dễ viết SQL.

Sau phân bổ, cột mới nên có tên như `allocated_shipping_fee_vnd`, kèm quy tắc và phiên bản. Nó khác với bản sao phí của cả đơn đặt trên mỗi dòng.

## 9. Chọn mô hình phục vụ cho tình huống

### 9.1. Giữ mô hình ghi theo các sự thật riêng

Ứng dụng có thể ghi khách, sản phẩm, đơn và dòng hàng vào các bảng theo thực thể, với khóa và ràng buộc cần thiết. Các thay đổi cùng một thao tác nghiệp vụ được phối hợp bằng giao dịch hoặc cơ chế của hệ thống nguồn.

Mô hình này tránh việc đổi tên hiện tại phải sửa mọi dòng hàng. Nó cũng cho phép sản phẩm tồn tại trước khi có đơn.

### 9.2. Tạo fact dòng hàng cho phân tích sản phẩm

Một bảng phân tích có thể gồm:

```text
fct_order_line
- order_id, line_no
- order_date_key
- customer_key theo hợp đồng chiều
- product_key theo hợp đồng chiều
- quantity
- net_item_amount_vnd
```

Bảng này giữ các chỉ tiêu thuộc grain dòng hàng. Không thêm phí nguyên đơn như một chỉ tiêu cộng được nếu chưa có quy tắc sử dụng rõ.

Một bảng chiều sản phẩm có thể gộp tên, nhóm và ngành hàng vào cùng một hàng phiên bản để giảm các phép nối theo cấp phân loại. Đây là một dạng phi chuẩn hóa thường hữu ích, nhưng cần cách cập nhật và lịch sử nhất quán.

### 9.3. Tạo fact hoặc bảng phục vụ grain đơn

Một đầu ra riêng có thể có một dòng mỗi đơn:

```text
fct_order
- order_id
- order_date_key
- customer_key
- net_item_amount_vnd
- shipping_fee_vnd
- order_total_vnd
```

Các số tiền dẫn xuất được tính theo cùng hợp đồng và được kiểm tra với bảng dòng hàng. Nếu dòng hàng thay đổi, bảng đơn dẫn xuất phải cập nhật đúng; lưu trước không làm phép tính miễn trách nhiệm đồng bộ.

Không nối fact đơn với fact dòng hàng rồi cộng mọi measure của cả hai ở grain dòng hàng. Khi kết hợp nhiều fact, thường cần đưa chúng về cùng grain mục tiêu hoặc dùng thiết kế phân bổ/quan hệ phù hợp.

### 9.4. Thêm bảng rộng hoặc bảng tổng hợp khi có bằng chứng

Nếu phần lớn truy vấn lặp lại theo ngày và nhóm sản phẩm, có thể tạo một bảng tổng hợp chuyên dụng. Nó phải ghi rõ:

- Grain và khóa.
- Các chiều còn giữ và các chiều đã mất.
- Chỉ tiêu nào cộng được và theo những chiều nào.
- Ngày dữ liệu, độ mới và thời điểm công bố.
- Cách sửa khi thuộc tính nguồn hoặc định nghĩa thay đổi.

Một bảng tổng hợp theo ngày/nhóm sản phẩm không thể tự trả lời mọi câu hỏi theo khách. Muốn giữ khả năng khám phá, cần dữ liệu chi tiết phù hợp bên dưới.

## 10. Mô hình sao, snowflake, bảng rộng và dữ liệu lồng

| Mô hình | Điều nó thường hỗ trợ | Đánh đổi cần quản lý |
|---|---|---|
| Mô hình sao | Fact có grain rõ nối với các dimension, truy vấn phân tích dễ hiểu | Chiều dùng chung, lịch sử và measure phải nhất quán |
| Snowflake của chiều | Tách cấp/quan hệ chiều thành nhiều bảng khi có lợi | Nhiều phép nối và trách nhiệm quản lý khóa/phiên bản |
| Bảng rộng | Một nhóm truy cập cần nhiều thuộc tính cùng lúc | Dữ liệu lặp, thời gian cập nhật, nguy cơ trộn grain |
| Bảng tổng hợp | Truy vấn lặp lại trên cùng mức tổng hợp | Mất chi tiết, thêm đường cập nhật và khả năng lệch chỉ tiêu |
| Cấu trúc lồng | Đọc cha và con cùng nhau, giảm một số phép nối vật lý | Bung mảng, cập nhật phần tử, kiểm tra khóa và engine tương thích |

“Mô hình sao” không có nghĩa mọi thứ đều đã phi chuẩn hóa vào một bảng. Fact và dimension vẫn tách vai trò. Ngược lại, một dimension có nhiều thuộc tính lặp theo phân loại có thể chủ động bớt chuẩn hóa để phục vụ đọc.

Không có một mô hình đúng cho tất cả lớp dữ liệu. Lớp chuẩn hóa dùng chung và lớp phục vụ có thể khác nhau vì có mục tiêu khác nhau, miễn là có đường truy vết và hợp đồng rõ.

## 11. Thiết kế đồng bộ và công bố cho dữ liệu phi chuẩn hóa

### 11.1. Phân loại thay đổi trước khi chọn cơ chế cập nhật

Một thay đổi có thể ảnh hưởng:

- Một dòng fact, như sửa số lượng của một dòng hàng.
- Một đơn và các tổng dẫn xuất của đơn.
- Nhiều giao dịch quá khứ nếu bảng rộng chứa thuộc tính hiện tại cần đổi.
- Chỉ các giao dịch tương lai nếu bảng giữ ảnh chụp lịch sử theo hợp đồng.
- Nhiều kỳ nếu định nghĩa chỉ tiêu thay đổi.

Vì vậy, phạm vi dữ liệu mới nhận không bằng phạm vi đầu ra phải cập nhật. Một cột tên sản phẩm đổi hôm nay có thể tác động đến nhiều năm bảng rộng nếu hợp đồng là tên hiện tại.

### 11.2. Chọn mức nhất quán được phép

Một hệ thống ghi có thể cần các thay đổi nhất quán ngay trong phạm vi giao dịch. Một bảng phân tích dẫn xuất có thể chấp nhận cập nhật sau vài phút, nếu người dùng biết độ mới và phạm vi.

Nếu đồng bộ bất đồng bộ, cần đo phần trễ, phát hiện bỏ sót và xử lý khi hai đầu ra không đồng bộ. Không chỉ ghi “eventual consistency” mà không có giới hạn và cách phát hiện lỗi.

### 11.3. Công bố đầu ra sau khi kiểm tra

Khi xây lại một bảng rộng hoặc tổng hợp, người dùng không nên vô tình đọc một phiên bản ghi dở. Tùy nền tảng, có thể dùng giao dịch bảng, bảng thay thế, snapshot hoặc một cơ chế công bố phiên bản đã kiểm tra.

Nếu bảng đơn và bảng dòng cần được dùng cùng nhau, phải biết chúng thuộc cùng phạm vi đầu vào hoặc có độ lệch chấp nhận được. Tính nguyên tử của từng bảng riêng không tự tạo giao dịch nhất quán giữa mọi bảng.

### 11.4. Quyền và xóa phải lan theo bản sao

Lặp một thuộc tính hạn chế vào bảng rộng làm tăng nơi cần bảo vệ. Cột đã bị che trong dimension có thể vẫn xuất hiện nguyên giá trị ở fact hoặc tệp xuất nếu không khảo sát đầy đủ.

Lineage giúp tìm các bản sao và đầu ra bị ảnh hưởng. Khi backfill hoặc khôi phục, cần tiếp tục tôn trọng các yêu cầu xóa và giới hạn sử dụng còn hiệu lực, tránh đưa dữ liệu trở lại từ bản cũ.

## 12. Hiện thực trong warehouse, lakehouse, dbt và Spark

### 12.1. Phân biệt thiết kế logic với vật chất hóa

Một mô hình logic có thể được hiện thực bằng view, bảng hoặc bảng tổng hợp được duy trì theo cơ chế engine hỗ trợ. Hai mô hình khác nhau về logic có thể cùng nằm trên một hệ thống lưu trữ.

View không tạo một bản sao vật lý theo cách bảng thông thường, nhưng có thể vẫn thực hiện join và tính toán ở lúc đọc. Bảng được vật chất hóa có thể cải thiện phục vụ nhưng thêm storage, cập nhật và độ trễ. Cần chọn theo tải và hợp đồng, không chỉ theo tên lớp.

### 12.2. dbt tổ chức các biểu diễn dẫn xuất

Trong môi trường được hỗ trợ, dbt có thể tổ chức mô hình chuẩn hóa, fact, dimension và bảng tổng hợp theo phụ thuộc, cùng kiểm tra và tài liệu.

Với mô hình incremental, cần xác định khóa và phạm vi ảnh hưởng. Chỉ cập nhật các dòng có timestamp mới có thể bỏ sót những dòng fact cũ cần đổi do thuộc tính chiều hiện tại thay đổi.

Các kiểm tra khóa duy nhất, không rỗng, quan hệ và đối soát measure cần bám grain thật. Nếu engine không thực thi khóa ngoại hoặc khóa chính, tài liệu khai báo chưa đủ thay cho phép kiểm tra dữ liệu.

### 12.3. Spark cần quản lý cả ngữ nghĩa và tài nguyên

Spark có thể join, tổng hợp và xây bảng rộng ở quy mô phù hợp. Tuy nhiên, join nhiều-nhiều sai vẫn nhân dòng dù compute mạnh hơn. Cần kiểm tra cardinality, grain và tổng trước/sau join trên tập đại diện.

Bảng rộng có thể làm tăng lượng shuffle và I/O nếu mang quá nhiều cột. Dữ liệu lồng hoặc theo cột có thể cải thiện một số cách truy cập, nhưng phải kiểm tra engine có bỏ qua cột/tệp không cần thiết và người dùng có bung mảng đúng không.

### 12.4. Lakehouse vẫn cần cơ chế bảng và quyền tương thích

Lưu fact và dimension thành tệp không tự giải quyết cập nhật, giao dịch hay lịch sử. Khi nhiều engine đọc/ghi, phải kiểm tra giao thức bảng, catalog, schema và tính năng được hỗ trợ.

Bảo trì tệp, snapshot và compaction cần đi qua cơ chế phù hợp. Không sửa trực tiếp một số tệp để “đồng bộ tên sản phẩm” ngoài giao thức quản lý bảng.

### 12.5. DataOps quản lý hợp đồng và thay đổi

Lưu phiên bản mô hình, định nghĩa measure, quy tắc lịch sử, kiểm tra và cấu hình công bố. Khi đổi một bảng chuẩn hóa dùng chung, xác định những bảng rộng và bảng tổng hợp phụ thuộc phải xây lại.

Một tối ưu vật lý không nên âm thầm thay đổi chỉ tiêu. Bằng chứng trước/sau cần đủ để phân biệt cải thiện hiệu năng với việc vô tình bỏ qua dữ liệu hoặc thay đổi grain.

## 13. Quy trình quyết định và kiểm chứng

### 13.1. Bước 1: xác định sự thật và khóa

Mỗi bảng cần phát biểu grain, khóa ứng viên, phụ thuộc quan trọng và ý nghĩa thời gian. Phân biệt hiện tại, phiên bản lịch sử và dữ kiện giao dịch.

### 13.2. Bước 2: lập hồ sơ truy cập

Ghi truy vấn chính, điều kiện lọc, chiều nhóm, độ rộng đầu ra, mức đồng thời, số lần đọc và tần suất cập nhật. Ghi cả tác vụ sửa, xóa, backfill và khôi phục.

### 13.3. Bước 3: có mô hình đúng làm chuẩn

Dùng bộ dữ liệu nhỏ có quan hệ một-nhiều, giá trị bằng nhau, dữ liệu muộn và thay đổi thuộc tính. Tính được đầu ra bằng tay hoặc cách đối chiếu đáng tin cậy trước khi thử tối ưu.

### 13.4. Bước 4: thử những biểu diễn cần thiết

Có thể so mô hình chuẩn hóa, mô hình sao và một bảng rộng/bảng tổng hợp cho tải mục tiêu. Không cần thử mọi biến thể. Mỗi phương án phải đáp ứng cùng định nghĩa, lịch sử, quyền và độ mới.

### 13.5. Bước 5: đo đọc, ghi và toàn vòng đời

| Nhóm đo | Ví dụ |
|---|---|
| Tính đúng | Tập khóa, số dòng, measure theo kỳ/nhóm, lịch sử và trạng thái |
| Đọc | p95/p99, tỷ lệ lỗi, số byte quét, bộ nhớ, shuffle, đồng thời |
| Ghi/cập nhật | Thời gian nạp, phạm vi sửa, xung đột và tải lên nguồn |
| Đồng bộ | Độ trễ thuộc tính/measure, tỷ lệ bỏ sót, kết quả đối soát |
| Phục hồi | Chạy lại, backfill, xóa rồi xử lý lại, công bố sau lỗi |
| Chi phí | Storage kể cả lịch sử, compute, I/O và công sức vận hành áp dụng |

Đo cả cache lạnh và ấm nếu hai trạng thái đều có ý nghĩa. Ghi cấu hình, phiên bản, quy mô và phạm vi thử để tránh dùng kết quả nhỏ như bằng chứng cho mọi tải.

### 13.6. Bước 6: ghi quyết định và điều kiện xem lại

Nêu lý do chọn, sự thật nào được sao chép, nguồn có thẩm quyền, chính sách hiện tại/lịch sử, cách cập nhật và giới hạn. Đặt điều kiện xem lại như tải tăng, thời gian đồng bộ không đạt hoặc xuất hiện yêu cầu phân tích mới mà bảng tổng hợp không đáp ứng.

## 14. Những nhầm lẫn thường gặp

### “Chuẩn hóa luôn chậm”

Hiệu năng phụ thuộc dữ liệu, chỉ mục, cách tổ chức, engine và truy vấn. Chuẩn hóa có thể làm tăng số join, đồng thời giảm độ rộng và công việc cập nhật. Cần đo tổng thể.

### “Phi chuẩn hóa nghĩa là không cần join”

Bảng rộng vẫn có thể cần nối với dữ liệu khác, và bảng tổng hợp vẫn phụ thuộc các phép nối khi xây. Nó chuyển một phần công việc sang trước, không xóa mọi quan hệ.

### “Ít bảng hơn là ít phức tạp hơn”

Một bảng trộn nhiều grain và nhiều quy tắc lịch sử có thể khó dùng hơn vài bảng có hợp đồng rõ. Độ đơn giản cần được đánh giá từ cả người ghi, người đọc và người vận hành.

### “Sao chép tên vào fact luôn là lỗi”

Nếu đó là tên lịch sử tại một thời điểm với mục đích cụ thể, nó có thể là một dữ kiện chủ động lưu. Nếu là bản sao tên hiện tại, cần đồng bộ khi nguồn đổi. Phải hiểu ý nghĩa trước khi gắn nhãn.

### “Bảng rộng có tổng đúng nên mọi truy vấn đều đúng”

Tổng toàn kỳ có thể che sai lệch theo ngày hoặc sản phẩm. Một measure cấp đơn có thể đúng khi chọn mỗi đơn một dòng nhưng sai khi cộng trên bảng dòng hàng.

### “Đã có raw thì mọi bảng phục vụ đều tái tạo được”

Khả năng tái tạo còn phụ thuộc lịch sử thuộc tính, phiên bản code, dữ liệu tham chiếu, quy tắc thời gian và thời hạn giữ đầu vào. Chỉ giữ ảnh hiện tại không đủ dựng mọi trạng thái quá khứ.

## 15. Bài tập tự kiểm tra

### Bài 1: Phân biệt dữ kiện với bản sao

Bảng products có giá hiện tại 120000. Một đơn cũ giữ giá mua 100000 ở dòng hàng. Cùng lúc, bảng dòng hàng cũng giữ tên sản phẩm hiện tại để hiển thị.

Trường nào mô tả dữ kiện giao dịch riêng? Trường nào cần chính sách đồng bộ nếu thực sự biểu diễn hiện tại? Điều gì xảy ra nếu dùng giá hiện tại để tính lại đơn cũ?

### Bài 2: Tính sai do grain

Dùng bộ đơn O1/O2 của bài. Một bảng rộng có một dòng mỗi dòng hàng và lặp `shipping_fee_vnd` của đơn trên mọi dòng.

Tổng phí khi cộng trực tiếp là bao nhiêu? Tổng tiền hàng cộng phí thành bao nhiêu? Vì sao `SUM(DISTINCT shipping_fee_vnd)` không phải giải pháp tổng quát?

### Bài 3: Chọn mô hình cho đọc và ghi

Một ứng dụng cần cập nhật thông tin sản phẩm thường xuyên. Nhóm phân tích cần báo cáo theo ngày và nhóm sản phẩm, đồng thời còn muốn truy về từng dòng hàng.

Hãy đề xuất mô hình ghi, mô hình phân tích chi tiết và một biểu diễn tối ưu tùy chọn. Với mỗi biểu diễn dẫn xuất, nêu nguồn có thẩm quyền và cách kiểm tra không lệch số liệu.

### Bài 4: Hiện tại hay lịch sử?

Khách chuyển từ khu vực A sang B. Một bảng rộng chứa khu vực khách trên mọi giao dịch hai năm.

Nếu yêu cầu là báo cáo theo khu vực hiện tại, cần cập nhật phạm vi nào? Nếu là khu vực tại thời điểm giao dịch, việc sửa mọi dòng sang B có đúng không? Cần làm rõ gì trước khi chọn cơ chế cập nhật?

### Bài 5: Đánh giá một tối ưu

Một bảng rộng giúp truy vấn mẫu giảm từ 8 giây xuống 3 giây. Tuy nhiên, nó chậm đồng bộ thuộc tính 24 giờ, trong khi hợp đồng cho phép tối đa 30 phút, và chưa có thử nghiệm xóa.

Có đủ bằng chứng chấp nhận phương án không? Cần kiểm tra hoặc thay đổi những gì ngoài thời gian truy vấn?

## 16. Gợi ý tự đối chiếu

**Bài 1:** Giá mua là dữ kiện của giao dịch, không bị thay bởi giá danh mục hiện tại. Tên theo nghĩa hiện tại là bản sao cần đồng bộ hoặc phải được lấy qua một biểu diễn thích hợp khi đọc. Nếu muốn giữ tên lúc mua, phải đổi hợp đồng và cách đặt tên cho rõ. Dùng giá hiện tại tính lại đơn cũ sẽ làm thay đổi giao dịch lịch sử ngoài ý nghĩa đã thỏa thuận.

**Bài 2:** Phí bị cộng thành `30000 + 30000 + 20000 = 80000`; giá trị hàng vẫn 470000 nên tổng sai là 550000. Phí đúng là 50000, tổng đúng 520000. `SUM(DISTINCT ...)` phân biệt giá trị, không phân biệt đơn; hai đơn cùng mức phí sẽ bị gộp sai. Cần tổng hợp ở grain đơn hoặc dùng measure phân bổ có quy tắc.

**Bài 3:** Có thể giữ sản phẩm, đơn và dòng hàng theo các sự thật riêng cho đường ghi. Xây fact dòng hàng và dimension sản phẩm cho phân tích; thêm bảng ngày/nhóm sản phẩm khi tải lặp và số đo cho thấy hữu ích. Tất cả lấy từ nguồn có thẩm quyền và logic có phiên bản, kiểm tra khóa/quan hệ/grain, đối soát tiền và phạm vi ngày, đồng thời quản lý lịch sử thuộc tính.

**Bài 4:** Với khu vực hiện tại, những giao dịch thuộc khách đó trong phạm vi đầu ra hiện tại có thể cần cập nhật khi dùng bản sao thuộc tính. Với khu vực tại thời điểm giao dịch, không được sửa toàn bộ sang B chỉ vì khách vừa chuyển. Cần xác định thời điểm hiệu lực, nguồn lịch sử, cách xử lý hiệu chỉnh và mục tiêu truy vấn trước khi chọn đồng bộ hay lưu phiên bản.

**Bài 5:** Chưa đạt hợp đồng dù truy vấn nhanh hơn. Cần sửa cơ chế đồng bộ hoặc đổi biểu diễn để đáp ứng 30 phút; kiểm tra cập nhật/xóa, backfill, quyền, khả năng phục hồi, chi phí và tính đúng theo grain. Nếu nghiệp vụ thực sự muốn đổi giới hạn độ mới, đó là thay đổi hợp đồng có chủ sở hữu, không phải kết luận tự động từ kết quả hiệu năng.

## 17. Ghi nhớ

Chuẩn hóa giúp đặt các sự thật theo khóa và phụ thuộc phù hợp để hạn chế bất thường khi ghi. Phi chuẩn hóa có thể cải thiện một kiểu đọc bằng cách tạo bản sao hoặc kết quả dẫn xuất, đồng thời thêm trách nhiệm về đồng bộ, lịch sử, quyền và khả năng xây lại.

Hãy bắt đầu từ grain, danh tính, thời gian và tải truy cập. Giữ một mô hình đúng làm chuẩn, thử những biểu diễn cần thiết, rồi đo cả đọc, ghi và vòng đời vận hành. Cách làm này giúp lựa chọn mô hình warehouse hoặc lakehouse và triển khai với dbt, Spark, điều phối cùng DataOps dựa trên bằng chứng.