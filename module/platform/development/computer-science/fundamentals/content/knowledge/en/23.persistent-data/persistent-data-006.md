# Lược đồ, dư thừa dữ liệu và các bất thường khi cập nhật

Một cửa hàng lưu đơn hàng bằng một bảng duy nhất. Mỗi lần khách mua thêm sản phẩm, bảng lại ghi tên khách, email, địa chỉ, tên sản phẩm và giá bán. Ban đầu cách này có vẻ tiện: chỉ cần đọc một dòng là biết người mua và mặt hàng. Nhưng một ngày khách đổi email, quản trị viên phải sửa hàng chục dòng. Nếu bỏ sót một dòng, cùng một khách sẽ có hai email. Nếu xóa đơn hàng cuối cùng, thông tin khách có thể biến mất. Nếu muốn lưu một khách mới chưa mua gì, bảng không có dòng đơn hàng để gắn thông tin.

Vấn đề không nằm ở một câu lệnh SQL cụ thể. Nó bắt đầu từ **lược đồ (*schema*)**: ta đang tổ chức sự thật nào trong bảng nào, khóa nào nhận diện thực thể, thuộc tính nào phụ thuộc vào thực thể nào, và những quan hệ nào phải được duy trì qua thao tác thêm, sửa, xóa.

~~~text
Một bảng “tất cả trong một”:

OrderLinesFlat
┌──────────┬─────────────┬──────────────────┬────────────┬──────────────┐
│ order_id │ customer_id │ customer_email   │ product_id │ product_name │
├──────────┼─────────────┼──────────────────┼────────────┼──────────────┤
│ O100     │ C01         │ an@example.test  │ P01        │ Bút xanh     │
│ O100     │ C01         │ an@example.test  │ P02        │ Sổ A5       │
│ O101     │ C01         │ an@example.test  │ P01        │ Bút xanh     │
│ O102     │ C02         │ binh@example.test│ P02        │ Sổ A5       │
└──────────┴─────────────┴──────────────────┴────────────┴──────────────┘

    Một sự thật: email hiện tại của C01 = an@example.test
           bị lặp lại ba lần.

    Một sự thật: tên hiện tại của P01 = Bút xanh
           bị lặp lại hai lần.
~~~

Những địa chỉ email kết thúc bằng `example.test` trong bài là dữ liệu giả định để giảng dạy. Các tên bảng, cột và mã là minh họa; không có cơ sở dữ liệu thực được đọc hoặc thay đổi.

Bài **“Lược đồ, dư thừa dữ liệu và các bất thường khi cập nhật”** thuộc chương **Dữ liệu bền vững** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Bài nối các ý tưởng cốt lõi của khoa học máy tính — biểu diễn thông tin, mô hình hóa, logic, cấu trúc dữ liệu và tính đúng đắn — với cách hệ quản trị cơ sở dữ liệu lưu giữ và duy trì dữ liệu theo thời gian. Khi xét một phép chuẩn hóa hoặc denormalization, ta sẽ xác định rõ **sự thật cần biểu diễn, quy tắc phụ thuộc, ràng buộc và giao dịch** thay vì chỉ áp dụng một công thức tách bảng máy móc.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **schema**, bảng, hàng, cột, miền giá trị, bản ghi, khóa và ràng buộc dữ liệu trong một cơ sở dữ liệu quan hệ.
2. Phân biệt **dữ liệu dư thừa do lặp cùng một sự thật** với dữ liệu lặp có chủ đích để lưu **lịch sử, ảnh chụp hoặc bản sao phục vụ truy vấn**.
3. Tìm ra **bất thường khi cập nhật (*update anomaly*)**, **bất thường khi chèn (*insertion anomaly*)** và **bất thường khi xóa (*deletion anomaly*)** trong một lược đồ cụ thể.
4. Mô tả **phụ thuộc hàm (*functional dependency*, FD)**, khóa ứng viên, khóa chính, khóa ngoại và khóa ghép.
5. Kiểm tra ý tưởng **phụ thuộc đầy đủ vào khóa**, phụ thuộc bộ phận và phụ thuộc bắc cầu.
6. Nêu trực giác của các dạng chuẩn **1NF, 2NF, 3NF và BCNF**, đồng thời hiểu vì sao các khái niệm này dựa vào phụ thuộc và giả định nghiệp vụ.
7. Thực hiện một phép tách bảng hợp lý từ một bảng đơn hàng phẳng thành các bảng khách hàng, sản phẩm, đơn hàng và dòng hàng.
8. Giải thích **lossless decomposition** (tách không mất thông tin) và **dependency preservation** (giữ được khả năng kiểm tra phụ thuộc) ở mức thực dụng.
9. Chọn và mô tả các ràng buộc SQL như `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `NOT NULL` và `CHECK`.
10. Phân biệt **tính đúng của schema** với tính nguyên tử và cô lập của **giao dịch**, kể cả khi hai tác vụ sửa dữ liệu đồng thời.
11. Nhận biết sự khác nhau giữa **trạng thái hiện tại** và **sự kiện lịch sử**, tránh “chuẩn hóa” mất đơn giá lúc mua, địa chỉ giao hàng hoặc bằng chứng giao dịch.
12. Lập luận khi nào cần **denormalization**, bảng tổng hợp, cache, bản sao và cơ chế cập nhật/đồng bộ tương ứng.
13. Phân tích tác động của **migration**, thêm/sửa ràng buộc và backfill trên dữ liệu đang tồn tại.
14. Thử nghiệm các tình huống thêm/sửa/xóa và xác nhận bất biến dữ liệu bằng truy vấn SQL.
15. Chọn một mô hình dữ liệu theo **bài toán và truy vấn thực tế** mà không đánh đồng chuẩn hóa với hiệu năng tuyệt đối.

## 2. Lược đồ dữ liệu là gì?

Một **lược đồ cơ sở dữ liệu** mô tả cấu trúc và các quy tắc có thể áp dụng cho dữ liệu được lưu: có những bảng/quan hệ nào, các thuộc tính có kiểu dữ liệu gì, khóa nào xác định bản ghi, những bảng liên hệ với nhau thế nào, và những ràng buộc nào phải giữ.

### 2.1. Từ dữ liệu rời rạc thành mô hình

Giả sử bài toán có khách hàng, sản phẩm và đơn hàng:

- **Khách hàng:** mã khách, email hiện tại, tên hiển thị.
- **Sản phẩm:** mã sản phẩm, tên hiện tại, giá niêm yết hiện tại.
- **Đơn hàng:** mã đơn, khách tạo đơn, thời điểm tạo, trạng thái.
- **Dòng hàng:** một sản phẩm, số lượng, đơn giá đã chốt tại thời điểm mua, gắn với một đơn cụ thể.

Ngay lập tức có ít nhất bốn loại sự thật khác nhau. Nếu gộp tất cả vào một dòng, ta vẫn có thể biểu diễn giá trị, nhưng việc sửa dữ liệu trở nên khó giữ nhất quán.

### 2.2. Ví dụ định nghĩa bảng đơn giản

Dưới đây là cú pháp SQL quan hệ mang tính khái niệm:

~~~sql
CREATE TABLE customers (
    customer_id VARCHAR(20) PRIMARY KEY,
    current_name VARCHAR(100) NOT NULL,
    current_email VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE products (
    product_id VARCHAR(20) PRIMARY KEY,
    current_name VARCHAR(150) NOT NULL,
    list_price DECIMAL(12, 2) NOT NULL,
    CHECK (list_price >= 0)
);
~~~

- `VARCHAR(n)` biểu diễn chuỗi ký tự có độ dài tối đa theo DBMS/collation cụ thể.
- `DECIMAL(12, 2)` là ví dụ lưu giá trị tiền chính xác theo hệ thập phân trong những DBMS hỗ trợ, không dùng số thực nhị phân không kiểm soát để biểu diễn giá tiền.
- `PRIMARY KEY` định danh một hàng trong bảng theo quy tắc của DB.
- `UNIQUE` thể hiện một ràng buộc duy nhất **nếu nghiệp vụ thật sự yêu cầu**. Trong thực tế email có thể không phải định danh vĩnh viễn hoặc có chính sách cho phép trùng, nên không áp đặt `UNIQUE` khi chưa hiểu nghiệp vụ.
- `CHECK` và `NOT NULL` giúp hạn chế giá trị vô nghĩa, nhưng tính khả dụng của một biểu thức và cách kiểm tra `NULL` tùy hệ quản trị.

Ví dụ này chưa phải toàn bộ schema sản xuất: thường còn index, timestamp, collation, chính sách sửa/xóa, bảo mật và các yêu cầu khác.

### 2.3. Schema không đồng nghĩa mẫu dữ liệu hiện có

Hai bảng có thể có đúng những dòng như nhau ở thời điểm hôm nay nhưng khác **ràng buộc**. Bảng A cấm trùng mã khách bằng khóa chính; bảng B không cấm. Hôm nay không có dòng trùng **chưa chứng minh** bảng B bảo đảm không trùng vào ngày mai.

Thiết kế schema trả lời **dữ liệu nào được phép tồn tại** và quan hệ nào phải giữ. Việc xem vài bản ghi mẫu chỉ cung cấp bằng chứng về trạng thái hiện tại, không đủ xác định tất cả quy tắc nghiệp vụ.

### 2.4. Khóa và định danh

Một **superkey** là tập thuộc tính có thể nhận diện duy nhất mỗi hàng theo những quy tắc phụ thuộc đang xét. **Candidate key** là superkey tối thiểu: bỏ một thuộc tính bất kỳ thì không còn bảo đảm định danh duy nhất. **Primary key** là một khóa được chọn làm định danh chính của bảng.

Khóa có thể là:

- **Khóa tự nhiên:** mã quốc gia, mã nghiệp vụ, nếu thật sự có tính duy nhất và ổn định trong phạm vi quy định.
- **Khóa thay thế (surrogate key):** mã số được sinh như `customer_id`, không mang nhiều ý nghĩa nghiệp vụ.
- **Khóa ghép:** tổ hợp nhiều cột, ví dụ `(order_id, line_no)` để định danh một dòng trong đơn hàng.

Một mã tự sinh đơn giản hóa việc tham chiếu, nhưng **không thay thế ràng buộc duy nhất cho các business keys**. Nếu nghiệp vụ quy định mỗi khách chỉ được có một tài khoản ứng với một định danh xác thực, cần mô tả và cưỡng chế quy tắc đó ở cấp thích hợp.

### 2.5. Lược đồ logic và lược đồ vật lý

**Mô hình logic** nói có Customer, Order và mối quan hệ nào. **Mô hình vật lý** quyết định table/index, partition, storage, clustering và cơ chế truy vấn. Hai điều liên hệ nhưng không phải một.

Có thể giữ mô hình logic chuẩn hóa rồi thêm index để tăng tốc mà **không làm lặp lại sự thật nghiệp vụ**. Ngược lại, tạo một bảng materialized aggregate hoặc cột cache là **thêm dữ liệu dẫn xuất cần đồng bộ**, không chỉ là một index.

## 3. Dư thừa dữ liệu: lặp một sự thật ở nhiều nơi

**Dư thừa dữ liệu (*data redundancy*)** trong ngữ cảnh thiết kế quan hệ thường là việc cùng một thông tin nghiệp vụ được ghi ở nhiều bản ghi/vị trí sao cho một thay đổi logic phải được phản ánh ở nhiều nơi mới nhất quán.

### 3.1. Ví dụ một bảng đơn hàng phẳng

Giả sử bảng `order_lines_flat`:

| order_id | order_date | customer_id | customer_name | current_email | product_id | current_product_name | quantity |
|---|---|---|---|---|---|---|---:|
| O100 | 2026-01-05 | C01 | An | an@example.test | P01 | Bút xanh | 2 |
| O100 | 2026-01-05 | C01 | An | an@example.test | P02 | Sổ A5 | 1 |
| O101 | 2026-01-06 | C01 | An | an@example.test | P01 | Bút xanh | 3 |
| O102 | 2026-01-07 | C02 | Bình | binh@example.test | P02 | Sổ A5 | 1 |

Mỗi dòng tương ứng một sản phẩm xuất hiện trong một đơn. Với mô hình này, ta giả sử mỗi sản phẩm xuất hiện tối đa một lần trong mỗi đơn, nên `(order_id, product_id)` tạm đóng vai trò khóa ghép. Trong hệ thực, cùng một sản phẩm có thể xuất hiện ở nhiều dòng khuyến mại/lô khác nhau; khi đó cần `line_no` hoặc `order_line_id` làm định danh.

Các quy tắc giả định:

- Một `customer_id` xác định **tên và email hiện tại** của một khách.
- Một `product_id` xác định **tên sản phẩm hiện tại** của một sản phẩm.
- Một `order_id` xác định **ngày tạo và khách** của một đơn.
- Cặp `(order_id, product_id)` xác định **số lượng** của dòng trong ví dụ.

Những sự thật về khách và sản phẩm đang bị lặp theo số dòng hàng. Nếu C01 có 50 đơn và mỗi đơn 4 dòng, cùng email hiện tại có thể nằm trên khoảng 200 dòng.

### 3.2. Dư thừa không chỉ là tốn byte

Ngoài chi phí lưu trữ, việc lặp thông tin tạo ra:

1. **Nhiều vị trí cập nhật:** sửa một email hiện tại cần đụng nhiều dòng.
2. **Nhiều trạng thái có thể mâu thuẫn:** một dòng còn email cũ, dòng khác là email mới.
3. **Khó thêm thực thể độc lập:** một khách chưa mua gì không có chỗ lưu.
4. **Mất thông tin ngoài ý muốn:** xóa đơn hàng cuối làm biến mất cả hồ sơ khách.
5. **Khó cưỡng chế quy tắc:** DB khó biết tất cả bản sao của cùng một sự thật phải bằng nhau nếu không có cơ chế bổ sung.

Tốn vài byte có thể không quan trọng bằng việc mất **khả năng duy trì bất biến dữ liệu**.

### 3.3. Không phải mọi giá trị trùng là dư thừa sai

Hai khách trùng tên “An” không có nghĩa cùng một sự thật bị lặp: mỗi khách có bản ghi riêng. Hai dòng hàng có cùng số lượng 2 cũng không có nghĩa nên đưa số 2 vào một bảng “số lượng”.

Một giá trị chỉ là **bản sao cần đồng bộ** nếu nó cùng đại diện cho một sự thật logic. Cần hỏi:

> Nếu một giá trị đổi do nghiệp vụ, những chỗ nào *bắt buộc* đổi theo để hệ thống vẫn nói cùng một sự thật?

Nếu trả lời “rất nhiều dòng không liên quan trực tiếp tới sự kiện thay đổi”, đây là tín hiệu lược đồ có dư thừa đáng xét.

### 3.4. Dữ liệu hiện tại khác ảnh chụp lịch sử

Giả sử tên sản phẩm hiện tại là “Bút xanh cao cấp”, còn tên hiển thị trên đơn năm trước cần giữ đúng như lúc phát hành hóa đơn: “Bút xanh”. Hai giá trị này **không phải hai bản sao lỗi của cùng một sự thật tại cùng thời điểm**.

Tương tự:

- `products.list_price`: giá niêm yết **hiện tại**.
- `order_lines.unit_price_at_purchase`: đơn giá **đã chốt khi mua**.
- `customers.current_address`: địa chỉ liên hệ hiện tại.
- `orders.shipping_address_snapshot`: địa chỉ giao hàng **được chốt cho đơn đó**.

“Chuẩn hóa” bằng cách xóa giá lịch sử và luôn truy vấn giá hiện tại có thể làm sai hóa đơn cũ. Thiết kế tốt không phải giảm mọi dữ liệu trùng chữ, mà là **mỗi thông tin có chủ sở hữu và thời điểm hiệu lực rõ ràng**.

## 4. Bất thường khi cập nhật (*update anomaly*)

### 4.1. Khi sửa một sự thật phải sửa nhiều dòng

C01 đổi email từ `an@example.test` sang `an.new@example.test`. Nếu email hiện tại của C01 được lặp trên ba dòng hàng, phải cập nhật cả ba.

~~~sql
UPDATE order_lines_flat
SET current_email = 'an.new@example.test'
WHERE customer_id = 'C01';
~~~

Câu lệnh này có vẻ đúng trong dữ liệu mẫu, nhưng rủi ro vẫn tồn tại:

- Một import job có thể bỏ sót hoặc sinh dòng mới với email cũ.
- Hai thao tác đồng thời có thể ghi những bản sao khác nhau.
- Một lỗi ứng dụng có thể cập nhật chỉ một đơn thay vì mọi dòng thuộc khách.
- Nếu thông tin mới mâu thuẫn giữa các bản sao, ta không có nguồn sự thật duy nhất.

### 4.2. Cập nhật thiếu tạo trạng thái mâu thuẫn

~~~sql
-- Câu lệnh lỗi: chỉ sửa email ở một đơn.
UPDATE order_lines_flat
SET current_email = 'an.new@example.test'
WHERE customer_id = 'C01'
  AND order_id = 'O100';
~~~

Sau đó có thể tồn tại:

~~~text
O100 / C01 → an.new@example.test
O101 / C01 → an@example.test
~~~

Nếu quy tắc là “mỗi customer_id có đúng một email hiện tại”, dữ liệu đã **vi phạm bất biến** dù mọi dòng riêng lẻ đều chứa một email có vẻ hợp lệ.

### 4.3. Tách hồ sơ khách làm giảm số nơi phải sửa

Nếu email hiện tại được lưu ở đúng bảng `customers`:

~~~sql
UPDATE customers
SET current_email = 'an.new@example.test'
WHERE customer_id = 'C01';
~~~

Các đơn hàng tham chiếu `customer_id`, không chép email hiện tại vào từng dòng. Đọc email hiện tại từ một dòng hàng có thể cần join, nhưng **quy tắc cập nhật tập trung vào một bản ghi có chủ sở hữu rõ**.

### 4.4. Một transaction không biến schema dư thừa thành tối ưu

Có thể gói câu lệnh UPDATE hàng loạt trong transaction để tránh tình trạng chỉ sửa một phần do lỗi giữa chừng, tùy DBMS và cơ chế giao dịch. Điều đó giảm một số rủi ro thực thi nhưng **không giải quyết tận gốc việc cùng một sự thật nằm ở nhiều chỗ**: mọi luồng ghi vẫn phải tuân thủ quy tắc sửa tất cả bản sao và kiểm tra tính nhất quán.

**Transaction giữ nguyên tử của một nhóm thao tác; normalization giảm số nơi phải duy trì cùng một sự thật.** Hai cơ chế bổ sung, không thay nhau.

## 5. Bất thường khi chèn (*insertion anomaly*)

### 5.1. Không lưu được khách mới nếu chưa có đơn

Bảng `order_lines_flat` yêu cầu một dòng có `order_id` và `product_id` để làm khóa ghép. Khi khách C03 đăng ký tài khoản nhưng chưa đặt đơn, sẽ có vấn đề:

- Không có một `order_id` thật để điền.
- Không có `product_id` thật.
- Điền giá trị giả sẽ sinh một “đơn hàng” hoặc “dòng hàng” không tồn tại về nghiệp vụ.
- Cho `NULL` ở một phần khóa hoặc dùng dòng rỗng phá vỡ định nghĩa “mỗi hàng là một dòng hàng”.

Đây là **bất thường khi chèn**: muốn lưu một loại sự thật độc lập nhưng bị buộc phải tạo một sự kiện khác.

### 5.2. Không lưu được sản phẩm chưa bán

Một sản phẩm P03 vừa được thêm vào danh mục, chưa có đơn hàng. Nếu thông tin sản phẩm chỉ xuất hiện trong dòng hàng, người quản lý không có chỗ hợp lệ để lưu P03. Càng dùng nhiều giá trị giả để lách, dữ liệu càng khó hiểu.

### 5.3. Tách thực thể giúp chúng tồn tại độc lập

~~~sql
INSERT INTO customers (customer_id, current_name, current_email)
VALUES ('C03', 'Chi', 'chi@example.test');

INSERT INTO products (product_id, current_name, list_price)
VALUES ('P03', 'Thước 20 cm', 12000.00);
~~~

Việc thêm khách và sản phẩm không phải đợi một order được tạo. Lược đồ phản ánh **vòng đời riêng** của từng thực thể.

### 5.4. Tách bảng không có nghĩa mọi bảng đều cho phép hàng tùy ý

Sau khi chuẩn hóa, việc thêm `order_lines` vẫn phải yêu cầu một `order_id` và `product_id` tồn tại nếu có foreign key phù hợp. Đây không phải bất thường: **dòng hàng về bản chất phải thuộc một đơn và một sản phẩm**.

Sự khác biệt là ta không còn buộc **khách hàng hoặc sản phẩm độc lập** phải tồn tại nhờ một dòng hàng giả.

## 6. Bất thường khi xóa (*deletion anomaly*)

### 6.1. Xóa một sự kiện làm mất một sự thật khác

Giả sử khách C02 chỉ có một đơn O102 với một dòng sản phẩm P02. Nếu bảng `order_lines_flat` vừa là nơi duy nhất lưu C02 vừa là nơi lưu đơn hàng:

~~~sql
DELETE FROM order_lines_flat
WHERE order_id = 'O102';
~~~

Sau lệnh đó, không còn dòng nào chứa tên và email hiện tại của C02. Việc **xóa một đơn hàng** đã vô tình làm mất **hồ sơ khách**, dù nghiệp vụ không yêu cầu xóa khách.

Tương tự, nếu P03 chỉ xuất hiện ở một dòng duy nhất, xóa dòng ấy có thể làm mất tên sản phẩm khỏi hệ thống.

### 6.2. Xóa bản ghi phụ thuộc không nhất thiết xóa thực thể cha

Với bảng riêng:

~~~sql
DELETE FROM order_lines
WHERE order_id = 'O102';

DELETE FROM orders
WHERE order_id = 'O102';
~~~

Các dòng trong `customers` và `products` vẫn tồn tại, miễn chính sách xóa không được cấu hình cascade ngược chiều gây mất dữ liệu ngoài ý muốn.

### 6.3. Chính sách xóa thực thể có chủ đích

Nếu muốn xóa một khách hàng, phải quy định rõ:

- Có được xóa khi khách vẫn có đơn hàng không?
- Đơn hàng có cần giữ để kiểm toán/kế toán?
- Có dùng ẩn danh hóa dữ liệu cá nhân, xóa mềm hay lưu tối thiểu?
- Các foreign key có được `RESTRICT`, `SET NULL` hay `CASCADE`?
- Ai được phép thực hiện thao tác, và yêu cầu pháp lý/lưu trữ là gì?

**Anomaly** là mất dữ liệu *không chủ định do cách ghép sự thật vào cùng hàng*. Một hành động xóa có chủ đích theo chính sách retention không tự là anomaly.

### 6.4. Ba bất thường trong một bảng

| Bất thường | Hành động hợp lệ về nghiệp vụ | Hệ quả xấu của bảng phẳng |
|---|---|---|
| **Update** | Khách đổi email hiện tại | Phải sửa nhiều dòng, có thể mâu thuẫn |
| **Insert** | Thêm khách/sản phẩm mới chưa có đơn | Không có dòng hàng hợp lệ để chứa sự thật |
| **Delete** | Xóa đơn/dòng hàng | Mất luôn thông tin khách hoặc sản phẩm cuối cùng |

Đây là ba động cơ kinh điển để thiết kế lược đồ theo **thực thể, phụ thuộc và vòng đời**.

## 7. Phụ thuộc hàm: xác định mỗi sự thật thuộc về ai

Một **phụ thuộc hàm** (*functional dependency*, FD) \(X\to Y\) có nghĩa: trong mọi trạng thái hợp lệ của quan hệ theo quy tắc nghiệp vụ, hai hàng có cùng giá trị thuộc tính \(X\) phải có cùng giá trị thuộc tính \(Y\).

### 7.1. Những phụ thuộc trong hệ bán hàng

Giả sử:

\[
\begin{aligned}
\text{customer\_id}&\to\text{current\_name,current\_email}\\
\text{product\_id}&\to\text{current\_product\_name,list\_price}\\
\text{order\_id}&\to\text{customer\_id,order\_date}\\
(\text{order\_id},\text{product\_id})&\to\text{quantity}.
\end{aligned}
\]

FD cuối cùng dựa trên giả định **một sản phẩm chỉ xuất hiện một lần trong mỗi đơn**. Nếu cùng sản phẩm có thể xuất hiện ở hai dòng với chương trình khuyến mãi khác nhau, cần khóa `(order_id, line_no)` hoặc `order_line_id`; không dùng FD cũ một cách máy móc.

### 7.2. FD là quy tắc, không phải trùng hợp ở dữ liệu mẫu

Hôm nay một sản phẩm chỉ có một đơn hàng không chứng minh `product_id → order_id`. Ba khách cùng sống ở một thành phố cũng không chứng minh `city → customer_id`.

Hãy hỏi: *“Biết X, trong **mọi tình huống nghiệp vụ hợp lệ**, ta có xác định duy nhất Y không?”* Nếu không chắc, không được tự đưa FD vào schema.

### 7.3. Trạng thái hiện tại và giá trị lịch sử có FD khác nhau

Trong bảng Catalog: `product_id → current_list_price`. Trong bảng OrderLines: `order_line_id → unit_price_at_purchase`.

Hai giá trị không bắt buộc bằng nhau: thay giá hiện tại **không được làm thay đổi giá hợp đồng đã chốt**. Việc mang snapshot lịch sử vào order line không phải dư thừa sai nếu mô hình xác định rõ thời điểm và chủ sở hữu dữ liệu.

### 7.4. Khóa ứng viên, khóa ghép và phụ thuộc đầy đủ

**Superkey** là một tập thuộc tính nhận diện duy nhất mỗi bộ trong mọi trạng thái hợp lệ. **Candidate key** là superkey tối thiểu: bỏ bất kỳ phần tử nào thì không còn đủ. **Primary key** là khóa được chọn làm định danh chính khi hiện thực SQL.

Trong OrderLinesFlat, cặp `(order_id, product_id)` là khóa ứng viên theo giả định trên; mỗi một `order_id` riêng không đủ vì một đơn có nhiều sản phẩm.

Một thuộc tính **phụ thuộc đầy đủ** vào tập khóa \(K\) nếu \(K\to A\) nhưng không có tập con thực sự của \(K\) cũng xác định \(A\). `quantity` có thể phụ thuộc đầy đủ vào cặp, nhưng `order_date` chỉ phụ thuộc `order_id`; đây là **phụ thuộc bộ phận**.

### 7.5. Phụ thuộc bắc cầu

Từ `order_id → customer_id` và `customer_id → current_email`, suy ra:

\[
\text{order\_id}\to\text{current\_email}.
\]

Nếu lưu email hiện tại trên mọi đơn, hệ thống đang đặt một sự thật của Customer vào bảng Orders. Thêm nhiều đơn làm tăng số bản sao cần sửa mỗi khi email thay đổi.

### 7.6. Ba tiên đề suy luận Armstrong

1. **Phản xạ:** nếu \(Y\subseteq X\), thì \(X\to Y\).
2. **Bổ sung:** nếu \(X\to Y\), thì \(XZ\to YZ\).
3. **Bắc cầu:** nếu \(X\to Y\), \(Y\to Z\), thì \(X\to Z\).

Những quy tắc này hỗ trợ suy luận FD và tính **bao đóng thuộc tính**, nhưng không bảo đảm DBMS đã có constraint tương ứng. Ví dụ nếu \(A\to B\), \(B\to C\), \((A,D)\to E\), thì \(A^+=\{A,B,C\}\), còn \((A,D)^+=\{A,D,B,C,E\}\).

## 8. Dạng chuẩn 1NF: không trộn nhóm lặp vào cột cố định

**First Normal Form (1NF)** là điểm khởi đầu của mô hình quan hệ, trong đó thuộc tính có miền giá trị xác định và không tổ chức các nhóm lặp thành nhiều cặp cột phụ thuộc vị trí theo kiểu bảng con khó thao tác.

### 8.1. Thiết kế nhóm lặp không thích hợp

~~~text
orders(
  order_id,
  product_1, qty_1,
  product_2, qty_2,
  product_3, qty_3
)
~~~

Thiết kế này giới hạn cứng ba sản phẩm/đơn. Muốn sản phẩm thứ tư phải sửa schema; các câu SQL phải lặp logic kiểm tra và cập nhật qua nhiều cột.

Thiết kế quan hệ thường dùng:

~~~text
orders(order_id, ...)
order_lines(order_id, line_no, product_id, quantity, ...)
~~~

Mỗi dòng hàng có một hàng riêng; thêm mặt hàng là INSERT chứ không phải thêm cột.

### 8.2. Chuỗi phân tách bằng dấu phẩy và JSON

Cột `product_ids='P01,P02,P03'` gây khó khăn khi cần kiểm tra foreign key tới từng sản phẩm, query từng dòng hoặc cập nhật chính xác. Bảng quan hệ liên kết thường thích hợp hơn nếu mỗi phần tử có **danh tính, ràng buộc và vòng đời độc lập**.

Tuy nhiên, **không nên tuyên bố mọi cột JSON/array luôn vi phạm 1NF theo mọi mô hình**. Các DBMS hiện đại có kiểu JSON/array với toán tử riêng. Một snapshot hay payload được lưu và xử lý như một giá trị có thể có lý do chính đáng; điều cần xét là *phần dữ liệu nào cần quản lý bằng phụ thuộc và constraint độc lập*.

### 8.3. 1NF không giải quyết tất cả bất thường

Bảng `order_lines_flat` ở phần 3 có một giá trị cho mỗi cột và không dùng `product_1, product_2`, nhưng email khách vẫn lặp trên nhiều đơn. 1NF chưa đủ vì còn vấn đề **phụ thuộc vào khóa và phụ thuộc bắc cầu**.

## 9. Dạng chuẩn 2NF: loại bỏ phụ thuộc bộ phận vào khóa ứng viên

Một quan hệ ở **2NF** nếu đạt 1NF và mọi thuộc tính **không thuộc bất kỳ khóa ứng viên nào** (*non-prime*) phụ thuộc đầy đủ vào từng khóa ứng viên, không chỉ vào một phần của khóa ghép.

### 9.1. Bảng dòng hàng chưa đạt 2NF

~~~text
OrderItemFlat(order_id, product_id, order_date, product_name, quantity)
Candidate key: (order_id, product_id)

order_id              → order_date
product_id            → product_name
(order_id, product_id) → quantity
~~~

- `order_date` chỉ phụ thuộc `order_id`.
- `product_name` chỉ phụ thuộc `product_id`.
- `quantity` phụ thuộc vào cả cặp trong giả định.

Hai thuộc tính đầu là **phụ thuộc bộ phận**, tạo ra lặp thông tin ngày đơn và tên sản phẩm trên nhiều dòng.

### 9.2. Tách dữ liệu theo chủ sở hữu

~~~text
Orders(order_id, order_date)
Products(product_id, product_name)
OrderLines(order_id, product_id, quantity)
~~~

Bây giờ đổi tên sản phẩm chỉ cần sửa Products. Sửa ngày của một đơn chỉ cần sửa Orders. Số lượng vẫn là sự thật gắn với dòng hàng.

### 9.3. Khóa thay thế không tự hết bất thường

Nếu thay khóa ghép bằng `order_line_id` tự sinh nhưng vẫn đặt `customer_email`, `order_date` và `product_name` trong bảng dòng hàng, sự dư thừa vẫn còn. Một bảng có khóa chính một cột có thể thỏa 2NF về mặt hình thức trong giả định khóa thích hợp nhưng vẫn vi phạm 3NF do phụ thuộc bắc cầu.

**Thêm ID không phải là phép chuẩn hóa.** Hãy xét các khóa ứng viên và FD nghiệp vụ, không chỉ tên cột được gắn `PRIMARY KEY`.

## 10. Dạng chuẩn 3NF: xử lý phụ thuộc bắc cầu

### 10.1. Trực giác

Giả sử:

~~~text
Orders(order_id, order_date, customer_id, current_email)
order_id    → customer_id
customer_id → current_email
~~~

Một đơn xác định khách, khách xác định email hiện tại, nên email **không thuộc về từng đơn**. Tách thành:

~~~text
Customers(customer_id, current_email)
Orders(order_id, order_date, customer_id)
~~~

Khi email đổi, sửa một hàng Customers. Đơn hàng chỉ giữ khóa ngoại `customer_id`.

### 10.2. Định nghĩa chính xác của 3NF

Quan hệ đạt **3NF** nếu với mọi phụ thuộc hàm không tầm thường \(X\to A\) suy ra từ tập FD, ít nhất một trong các điều kiện đúng:

1. \(X\) là một **superkey**; hoặc
2. \(A\) là **prime attribute**, tức thuộc một khóa ứng viên.

Câu nói dân gian “mỗi thuộc tính phải phụ thuộc vào khóa, toàn bộ khóa và không phụ thuộc thứ gì ngoài khóa” hữu ích để nhớ trực giác nhưng **không thay được định nghĩa chính xác**, nhất là với quan hệ có nhiều khóa ứng viên.

### 10.3. Lược đồ sau khi phân tích

~~~text
Customers(customer_id, current_name, current_email)
Products(product_id, current_name, list_price)
Orders(order_id, customer_id, order_date, status)
OrderLines(order_id, line_no, product_id, quantity, unit_price_at_purchase)
~~~

Những FD cơ bản:

\[
\begin{aligned}
\text{customer\_id}&\to\text{current\_name,current\_email}\\
\text{product\_id}&\to\text{current\_name,list\_price}\\
\text{order\_id}&\to\text{customer\_id,order\_date,status}\\
(\text{order\_id},\text{line\_no})&\to\text{product\_id,quantity,unit\_price\_at\_purchase}.
\end{aligned}
\]

Dòng hàng lưu **giá lúc mua** là chủ đích; không được gán giá lịch sử bằng giá niêm yết hiện tại.

### 10.4. JOIN không phải dấu hiệu thiết kế sai

Muốn đọc tên sản phẩm hiện tại trong một đơn:

~~~sql
SELECT o.order_id, o.order_date,
       p.current_name AS current_product_name,
       ol.quantity, ol.unit_price_at_purchase
FROM orders AS o
JOIN order_lines AS ol ON ol.order_id = o.order_id
JOIN products AS p ON p.product_id = ol.product_id
WHERE o.order_id = 'O100'
ORDER BY ol.line_no;
~~~

Bộ tối ưu truy vấn và các index thích hợp có thể thực thi JOIN hiệu quả. Không nên giữ dữ liệu lặp chỉ để tránh mọi JOIN nếu điều đó làm khó duy trì tính đúng.

Đồng thời, một báo cáo hóa đơn lịch sử cần dùng `product_name_at_purchase` (nếu nghiệp vụ yêu cầu chụp tên) thay vì tên catalog hiện tại; truy vấn đúng phụ thuộc **ý nghĩa của dữ liệu**, không chỉ số JOIN.

## 11. BCNF: determinant phải là superkey

**Boyce–Codd Normal Form (BCNF)** yêu cầu mọi FD không tầm thường \(X\to Y\) của một quan hệ có \(X\) là **superkey**. BCNF chặt hơn 3NF vì không có ngoại lệ vế phải là prime attribute.

### 11.1. Một quan hệ 3NF nhưng không BCNF

Giả định:

- Sinh viên được ghi danh vào nhiều khóa học.
- Mỗi khóa học có đúng **một giảng viên**.
- Trong phạm vi bài toán, mỗi giảng viên phụ trách **đúng một khóa học**.
- Một sinh viên chỉ có một bản ghi ghi danh cho mỗi khóa học.

~~~text
Enrollments(student_id, course_id, instructor_id)

course_id     → instructor_id
instructor_id → course_id

Candidate keys:
  (student_id, course_id)
  (student_id, instructor_id)
~~~

Cả ba thuộc tính đều **prime** vì thuộc ít nhất một candidate key; quan hệ có thể đáp ứng 3NF. Nhưng `course_id` không phải superkey của Enrollments (nhiều sinh viên đăng ký cùng khóa), nên FD `course_id → instructor_id` vi phạm BCNF.

### 11.2. Tách thành hai quan hệ

~~~text
Courses(course_id, instructor_id)
Enrollments(student_id, course_id)
~~~

Thông tin giảng viên được lưu ở Courses một lần, không lặp theo từng sinh viên. Đây là phép tách phù hợp với **những FD giả định**. Nếu một giảng viên thực tế dạy nhiều khóa, FD `instructor_id → course_id` không còn đúng và phải mô hình hóa lại.

### 11.3. Vì sao không luôn chọn dạng chuẩn cao nhất?

Một số phép tách BCNF có thể không **dependency-preserving** đối với tập FD ban đầu, khiến việc cưỡng chế quy tắc cần kiểm tra qua nhiều quan hệ. Thiết kế 3NF có thể được ưu tiên khi cần giữ FD và lossless join trong một quy trình tổng hợp lược đồ thích hợp.

Không chọn chuẩn hóa chỉ theo khẩu hiệu “càng nhiều bảng càng chuẩn”. Phải chứng minh/kiểm tra **tính không mất thông tin, khả năng kiểm tra phụ thuộc và mục tiêu nghiệp vụ**.

## 12. Phép tách không mất thông tin và bảo toàn phụ thuộc

### 12.1. Lossless decomposition

Nếu quan hệ gốc \(R\) được tách thành \(R_1,R_2\), một phép tách **không mất thông tin** (*lossless-join*) phải cho phép JOIN những phép chiếu tương ứng để tái tạo chính xác các bộ ban đầu, không thêm bộ giả trong mô hình quan hệ.

Với phép tách nhị phân xét theo FD, điều kiện đặc trưng bảo đảm lossless là giao thuộc tính \(R_1\cap R_2\) xác định toàn bộ \(R_1\) hoặc toàn bộ \(R_2\).

Ví dụ `OrdersFlat(order_id, customer_id, customer_email)` với FD `customer_id → customer_email` có thể tách thành `Orders(order_id, customer_id)` và `Customers(customer_id, customer_email)`; giao là `customer_id` và nó xác định Customers.

### 12.2. Một phép tách sai tạo hàng giả

Dữ liệu ban đầu:

| student_id | course_id | room_id |
|---|---|---|
| S01 | C01 | R01 |
| S01 | C02 | R02 |

Nếu tách tùy tiện thành:

~~~text
StudentCourses(student_id, course_id)
StudentRooms(student_id, room_id)
~~~

khi JOIN trên `student_id`, kết quả có bốn tổ hợp, gồm hai hàng **không tồn tại trong quan hệ ban đầu**: `(S01,C01,R02)` và `(S01,C02,R01)`. Phép tách mất thông tin về cặp course–room.

### 12.3. Dependency preservation

Phép tách **bảo toàn phụ thuộc** (*dependency-preserving*) cho phép suy ra các FD gốc từ các FD áp được trên quan hệ thành phần mà không buộc phải JOIN toàn bộ mỗi lần kiểm tra.

**Lossless join** và **dependency preservation** là hai mục tiêu khác nhau. Có thể tách không mất bộ dữ liệu nhưng khiến một constraint phải kiểm tra xuyên bảng, tăng chi phí và độ phức tạp.

### 12.4. Khác biệt giữa tập hợp quan hệ và SQL thực tế

Lý thuyết quan hệ làm việc với **tập các bộ**, còn SQL thực tế thường có **bag/multiset semantics** trong kết quả, `NULL` và outer joins. Nếu một bảng cho phép trùng customer_id, JOIN có thể nhân số dòng Orders; ràng buộc `PRIMARY KEY`/`UNIQUE`/`FOREIGN KEY` là cách hiện thực các giả định logic thành kiểm tra hệ thống.

### 12.5. Quy trình tách bảng có cơ sở

1. Ghi rõ các thực thể, quan hệ và vòng đời.
2. Thu thập FD/khóa ứng viên từ quy tắc nghiệp vụ.
3. Tìm update/insert/delete anomalies.
4. Tách thông tin theo determinant và thực thể chủ.
5. Kiểm tra lossless join, khả năng bảo toàn phụ thuộc.
6. Định nghĩa PK, FK, uniqueness, nullability và hành vi xóa.
7. Kiểm thử với **dữ liệu có một–nhiều và nhiều–nhiều**, không chỉ một dòng mỗi thực thể.
8. Đối chiếu nhu cầu truy vấn và vận hành, bổ sung index/denormalization có kiểm soát nếu cần.

## 13. Từ mô hình logic sang SQL có ràng buộc

Một lược đồ tốt không chỉ là sơ đồ trên giấy. Các quy tắc quan trọng cần được kiểm tra ở **những điểm ghi dữ liệu**, nhất là khi có nhiều ứng dụng/process cùng truy cập DB.

### 13.1. DDL cho bốn bảng

Ví dụ sau dùng phong cách SQL quan hệ phổ biến; một số tên kiểu, chức năng `CHECK`, cú pháp khóa ngoại và chính sách thời gian cần điều chỉnh cho DBMS cụ thể.

~~~sql
CREATE TABLE customers (
    customer_id       VARCHAR(20) PRIMARY KEY,
    current_name      VARCHAR(100) NOT NULL,
    current_email     VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE products (
    product_id        VARCHAR(20) PRIMARY KEY,
    current_name      VARCHAR(150) NOT NULL,
    list_price        DECIMAL(12, 2) NOT NULL,
    CHECK (list_price >= 0)
);

CREATE TABLE orders (
    order_id          VARCHAR(20) PRIMARY KEY,
    customer_id       VARCHAR(20) NOT NULL,
    order_date        DATE NOT NULL,
    status            VARCHAR(20) NOT NULL,
    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
        ON DELETE RESTRICT,
    CHECK (status IN ('DRAFT', 'CONFIRMED', 'CANCELLED'))
);

CREATE TABLE order_lines (
    order_id              VARCHAR(20) NOT NULL,
    line_no               INTEGER NOT NULL,
    product_id            VARCHAR(20) NOT NULL,
    quantity              INTEGER NOT NULL,
    unit_price_at_purchase DECIMAL(12, 2) NOT NULL,
    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id)
        REFERENCES orders(order_id)
        ON DELETE RESTRICT,
    FOREIGN KEY (product_id)
        REFERENCES products(product_id)
        ON DELETE RESTRICT,
    CHECK (line_no > 0),
    CHECK (quantity > 0),
    CHECK (unit_price_at_purchase >= 0)
);
~~~

Các ràng buộc `ON DELETE RESTRICT` minh họa chính sách **không tự xóa hồ sơ khách/sản phẩm/đơn khi có dữ liệu phụ thuộc**. Hệ thống thực có thể có archive/anonymization/cascade khác theo nghiệp vụ; không nên biến chính sách ví dụ thành quy tắc bắt buộc cho mọi cửa hàng.

### 13.2. Vì sao dùng line_no thay vì khóa (order_id, product_id)?

Một đơn có thể có hai dòng cùng `product_id` nhưng khác mức giảm giá, lô sản phẩm, quà tặng hoặc trạng thái giao hàng. Nếu dùng `(order_id, product_id)` làm khóa, hệ thống vô tình cấm nghiệp vụ ấy.

`PRIMARY KEY (order_id, line_no)` nhận diện **vị trí dòng trong đơn**. Nếu mọi dòng còn cần mã toàn cục, có thể bổ sung `order_line_id` làm surrogate key và unique constraint trên cặp vị trí theo policy.

### 13.3. Foreign key bảo đảm điều gì?

`orders.customer_id → customers.customer_id` yêu cầu mỗi đơn tham chiếu khách hợp lệ theo ràng buộc DB. `order_lines.product_id → products.product_id` ngăn dòng hàng trỏ tới sản phẩm không tồn tại.

Nó **không tự bảo đảm** khách được phép mua một sản phẩm nhất định, địa chỉ giao hàng đúng hoặc sản phẩm đủ tồn kho. Những quy tắc có điều kiện và qua nhiều bảng cần logic nghiệp vụ/giao dịch, constraint khác hoặc trigger theo DBMS.

### 13.4. INSERT theo thứ tự quan hệ tham chiếu

~~~sql
INSERT INTO customers
    (customer_id, current_name, current_email)
VALUES
    ('C01', 'An', 'an@example.test'),
    ('C02', 'Bình', 'binh@example.test');

INSERT INTO products
    (product_id, current_name, list_price)
VALUES
    ('P01', 'Bút xanh', 15000.00),
    ('P02', 'Sổ A5', 35000.00);

INSERT INTO orders
    (order_id, customer_id, order_date, status)
VALUES
    ('O100', 'C01', '2026-01-05', 'CONFIRMED'),
    ('O101', 'C01', '2026-01-06', 'CONFIRMED'),
    ('O102', 'C02', '2026-01-07', 'CONFIRMED');

INSERT INTO order_lines
    (order_id, line_no, product_id, quantity, unit_price_at_purchase)
VALUES
    ('O100', 1, 'P01', 2, 15000.00),
    ('O100', 2, 'P02', 1, 35000.00),
    ('O101', 1, 'P01', 3, 15000.00),
    ('O102', 1, 'P02', 1, 35000.00);
~~~

Các câu lệnh minh họa giá và số lượng cố định, không có quản lý thuế/phí/chiết khấu. Với đơn thật, nên áp quy tắc **chốt giá một lần** và transaction phù hợp cho thời điểm xác nhận.

### 13.5. Cập nhật dữ liệu hiện tại không chạm dữ liệu lịch sử

~~~sql
UPDATE customers
SET current_email = 'an.new@example.test'
WHERE customer_id = 'C01';

UPDATE products
SET list_price = 17000.00
WHERE product_id = 'P01';
~~~

Sau thay đổi, `products.list_price` của P01 là 17.000, nhưng giá `unit_price_at_purchase` của O100/O101 vẫn là 15.000. Đây là **hành vi đúng theo giả định lịch sử**, không phải bất thường update.

### 13.6. JOIN đọc nhiều sự thật đúng lúc

~~~sql
SELECT
    o.order_id,
    c.current_name AS customer_current_name,
    p.current_name AS product_current_name,
    ol.quantity,
    ol.unit_price_at_purchase,
    ol.quantity * ol.unit_price_at_purchase AS line_amount
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
JOIN order_lines AS ol
    ON ol.order_id = o.order_id
JOIN products AS p
    ON p.product_id = ol.product_id
WHERE o.order_id = 'O100'
ORDER BY ol.line_no;
~~~

JOIN kết hợp các thông tin độc lập cho một **truy vấn đọc**, khác với việc phải ghi bản sao của mọi thông tin trong cùng bảng. Nhưng query hiển thị **tên hiện tại** của khách/sản phẩm; nếu hóa đơn cần tên lúc mua, phải dùng snapshot/lịch sử thích hợp.

### 13.7. Tổng tiền có thể tính từ dòng hàng

~~~sql
SELECT
    order_id,
    SUM(quantity * unit_price_at_purchase) AS merchandise_total
FROM order_lines
GROUP BY order_id;
~~~

Giá trị này là **tổng tiền hàng theo mô hình giản lược**. Nó không tính thuế, phí ship, giảm giá, điều chỉnh hoàn tiền, tỷ giá hoặc thời điểm hiệu lực. Một số tổng đã chốt trên hóa đơn có thể cần lưu snapshot vì luật nghiệp vụ/kiểm toán hoặc vì công thức thay đổi theo thời gian.

### 13.8. Chỉ số không thay quan hệ logic

Thêm index trên `orders.customer_id` hoặc `order_lines.product_id` thường hữu ích nếu workload truy vấn các cột ấy thường xuyên. Ví dụ theo dialect cho phép:

~~~sql
CREATE INDEX idx_orders_customer
ON orders(customer_id);

CREATE INDEX idx_order_lines_product
ON order_lines(product_id);
~~~

Index là **cấu trúc truy cập bổ sung** có thể tăng tốc một số truy vấn nhưng cũng tốn dung lượng/chi phí cập nhật. Nó **không phải bản sao nghiệp vụ** cần ứng dụng tự cập nhật bằng cách sửa hai hàng độc lập; DBMS quản lý tính nhất quán index theo cơ chế của nó.

### 13.9. Đọc kế hoạch truy vấn trước khi denormalize

Một JOIN chậm có thể do thiếu index, thống kê stale, predicate không chọn lọc, kiểu dữ liệu không phù hợp hoặc truy vấn lấy quá nhiều dòng. Trước khi nhân bản email/sản phẩm vào mọi order line chỉ để “tránh JOIN”, hãy đo SQL plan, data distribution, latency và chi phí ghi.

Chuẩn hóa và **tối ưu truy vấn** là hai lớp thiết kế có thể bổ trợ nhau.

## 14. Ràng buộc toàn vẹn và giá trị NULL

Schema thường phải xử lý những trường hợp dữ liệu chưa có, không hợp lệ hoặc mâu thuẫn. Không nên chỉ dựa vào ứng dụng kiểm tra trước khi INSERT.

### 14.1. Primary key

`PRIMARY KEY` yêu cầu giá trị định danh không được NULL và duy nhất theo quy tắc DBMS. Với khóa ghép, **toàn bộ tổ hợp** là duy nhất, không nhất thiết mỗi cột riêng là duy nhất.

Ví dụ hai dòng sau có thể hợp lệ nếu khóa là `(order_id, line_no)`:

~~~text
O100 / 1 / P01
O100 / 2 / P01
~~~

Chúng là hai dòng khác nhau của cùng đơn và cùng sản phẩm, nếu nghiệp vụ cho phép.

### 14.2. Unique không phải luôn giống primary key

`UNIQUE` cho phép diễn đạt một candidate key hoặc ràng buộc nghiệp vụ khác. Nhưng **cách xử lý nhiều NULL trong UNIQUE** thay đổi giữa DBMS và có ngoại lệ/cú pháp hỗ trợ như `NULLS NOT DISTINCT` ở một số hệ.

Nếu email phải luôn có, kết hợp `NOT NULL UNIQUE` giúp thể hiện yêu cầu rõ hơn. Nếu email tùy chọn, phải thiết kế quy tắc cho trường thiếu một cách chủ động.

### 14.3. CHECK và logic ba giá trị

Trong SQL, `NULL` thường đại diện cho giá trị chưa biết/không áp dụng theo mô hình, và biểu thức so sánh với NULL có thể cho `UNKNOWN` chứ không phải `TRUE`/`FALSE` thông thường.

Một CHECK có thể **không từ chối** kết quả UNKNOWN theo ngữ nghĩa chuẩn, nên:

~~~sql
quantity INTEGER CHECK (quantity > 0)
~~~

không nhất thiết ngăn NULL nếu không có `NOT NULL`. Cần viết rõ:

~~~sql
quantity INTEGER NOT NULL CHECK (quantity > 0)
~~~

khi nghiệp vụ yêu cầu luôn có số lượng nguyên dương.

### 14.4. Thiếu trường, NULL, chuỗi rỗng và số 0

Bốn trạng thái có thể khác nhau:

- **Thiếu trường** trong payload gửi lên: ứng dụng chưa cung cấp giá trị.
- **NULL** trong cột: không có/không biết giá trị theo mô hình.
- **Chuỗi rỗng** `''`: giá trị chuỗi tồn tại nhưng không có ký tự.
- **Số 0**: một giá trị số có ý nghĩa cụ thể.

Với `quantity`, zero có thể bị cấm. Với `discount_amount`, zero có thể là một giá trị hợp lệ. Với `email`, chuỗi rỗng thường không nên được coi tương đương với “chưa cung cấp” trừ khi API/schema quy định rõ.

### 14.5. Foreign key và NULL

Một foreign key nullable có thể mang nghĩa “quan hệ tùy chọn”. Nhưng nếu mỗi đơn **bắt buộc có khách**, `orders.customer_id` cần `NOT NULL` ngoài FK. Nếu khách muốn xóa tài khoản nhưng đơn phải lưu, có thể dùng thực thể khách ẩn danh/snapshot hoặc chính sách khác, không vội đặt `customer_id=NULL` mà phá quy tắc nghiệp vụ.

### 14.6. Referential actions khi xóa/sửa khóa

| Policy | Ý nghĩa khái quát | Rủi ro/điều kiện cần xem |
|---|---|---|
| `RESTRICT` / `NO ACTION` | Không cho phá tham chiếu khi điều kiện kiểm tra áp dụng | Khác biệt thời điểm kiểm tra tùy DBMS/deferrable constraints |
| `CASCADE` | Tự động lan hành động tới hàng con | Có thể xóa dữ liệu quan trọng nếu đặt sai chiều |
| `SET NULL` | Đặt khóa ngoại thành NULL | Cột phải cho phép NULL và nghiệp vụ chấp nhận |
| `SET DEFAULT` | Đặt khóa ngoại thành giá trị mặc định | Giá trị phải hợp lệ và được DBMS hỗ trợ |

Không áp `ON DELETE CASCADE` cho Orders chỉ vì muốn dọn các dòng phụ thuộc mà không xem chính sách hóa đơn/kiểm toán. **Hành vi xóa là một quyết định nghiệp vụ có tính pháp lý/vòng đời**, không chỉ là cú pháp thuận tiện.

### 14.7. Ràng buộc liên hàng và xuyên bảng

Nhiều bất biến không biểu diễn được bằng CHECK cục bộ đơn giản, ví dụ tổng tiền đơn phải bằng tổng dòng + phí - giảm giá, hay tồn kho phải đủ khi xác nhận nhiều đơn cùng lúc. Có thể cần:

- Constraint chuyên biệt, generated columns hoặc trigger theo DBMS.
- Transaction bao nhiều thao tác.
- Atomic conditional UPDATE tại nguồn dữ liệu.
- Validation nghiệp vụ cùng kiểm chứng cuối cùng ở DB.
- Quy trình reconciliation định kỳ cho dữ liệu từ hệ ngoài.

**Không nhầm “có CHECK” với “mọi bất biến đã được cưỡng chế”**.

## 15. Dữ liệu lịch sử, snapshot và phiên bản theo thời gian

Một số “dư thừa” là **có chủ đích** vì hệ thống lưu sự thật qua thời gian.

### 15.1. Giá hiện tại và giá lúc mua

Nếu sản phẩm P01 tăng giá từ 15.000 lên 17.000, đơn O100 đã chốt giá 15.000 phải tiếp tục có số tiền lịch sử ấy. Vì vậy:

~~~text
Products.list_price                    → 17000 (hiện tại)
OrderLines[O100,1].unit_price_at_purchase → 15000 (lúc mua)
~~~

Đây không phải hai giá trị cạnh tranh để quyết định “cái nào đúng”; chúng trả lời **hai câu hỏi khác nhau**.

### 15.2. Địa chỉ giao hàng và địa chỉ tài khoản

Khách C01 có thể đổi địa chỉ nhà sau khi đơn đã được giao. Địa chỉ giao hàng trên đơn thường cần giữ theo **điều khoản vận chuyển tại thời điểm đặt**. Nếu chỉ join `customers.current_address`, việc sửa profile sẽ làm báo cáo đơn cũ như đã gửi tới địa chỉ mới.

Một mô hình có thể dùng:

~~~text
Customers(customer_id, current_address, ...)
Orders(order_id, customer_id, shipping_address_snapshot, ...)
~~~

Snapshot thuộc về **đơn hàng**, không phải bản sao email hiện tại phải được đồng bộ liên tục.

### 15.3. Snapshot và bảng lịch sử không giống nhau

- **Snapshot:** chốt giá trị tại thời điểm sự kiện để giữ bằng chứng cho đơn/hóa đơn.
- **Temporal/versioned table:** lưu nhiều phiên bản một thực thể với khoảng thời gian hiệu lực hoặc thời gian hệ thống ghi nhận.
- **Audit log:** ghi hành động/thay đổi, thường có người/thời điểm/kết quả.
- **Event log/event sourcing:** lưu chuỗi sự kiện nghiệp vụ làm nguồn dựng lại trạng thái theo hợp đồng cụ thể.

Các mô hình có điểm tương đồng nhưng không thay thế nhau tự động. Một snapshot hóa đơn không đủ để trả lời “email hiện tại của khách ở mọi ngày trong quá khứ”; một audit log chưa chắc có tất cả dữ liệu để dựng lại trạng thái chính xác nếu sự kiện thiếu hoặc quy tắc thay đổi.

### 15.4. Slowly Changing Dimension (SCD)

Trong kho dữ liệu phân tích, kỹ thuật **SCD Type 2** thường lưu nhiều phiên bản chiều dữ liệu theo khoảng hiệu lực để truy vấn lịch sử đúng thời điểm.

Ví dụ logic:

~~~text
customer_version_id | customer_id | city      | valid_from | valid_to
V1                  | C01         | Hà Nội    | 2025-01-01 | 2026-02-01
V2                  | C01         | Đà Nẵng   | 2026-02-01 | NULL
~~~

Muốn biết thành phố tại thời điểm đơn O100, cần join bản version có khoảng hiệu lực bao chứa ngày đó. Đây là **mô hình thời gian**, không phải nhân bừa dữ liệu hiện tại vào các dòng không liên quan.

### 15.5. Quy định kiểu thời gian và khoảng hiệu lực

Cần nêu rõ:

- Giá trị được coi có hiệu lực từ khi nào?
- Khoảng thời gian có dạng \([from,to)\) hay đóng hai đầu?
- Mốc thời gian dùng múi giờ nào, lưu UTC hay offset?
- Có được sửa ngược dữ liệu quá khứ không?
- Nếu hai phiên bản chồng khoảng hiệu lực, DB phát hiện thế nào?

Một bảng version chứa `valid_from/valid_to` chưa tự bảo đảm khoảng không chồng nhau. Muốn duy trì bất biến có thể cần constraint loại trừ, lock/giao dịch hoặc cơ chế chuyên biệt theo DBMS.

## 16. Giao dịch và bất thường cập nhật khi có nhiều tác vụ

Chuẩn hóa giảm **số bản sao dữ liệu logic**, nhưng không tự loại bỏ race condition khi nhiều tiến trình cùng sửa nguồn sự thật.

### 16.1. Lost update trên một hàng đã chuẩn hóa

Giả sử số lượng tồn kho của P01 là 1. Hai request cùng:

~~~text
Task A                         Task B
----------------------------   ----------------------------
SELECT stock = 1               SELECT stock = 1
Kiểm tra stock >= 1            Kiểm tra stock >= 1
UPDATE stock = 0               UPDATE stock = 0
Báo bán thành công              Báo bán thành công
~~~

Dù cột `stock` chỉ được lưu trong **một hàng Products** (không dư thừa), hai task vẫn có thể cùng cho phép bán một đơn vị duy nhất. Đây là **race/transaction isolation anomaly**, khác update anomaly do **lặp cùng một sự thật ở nhiều dòng**.

### 16.2. Atomic conditional update

Một cách kiểm soát đơn giản trong DBMS quan hệ hỗ trợ atomic row updates:

~~~sql
UPDATE inventory
SET stock = stock - 1
WHERE product_id = 'P01'
  AND stock >= 1;
~~~

Ứng dụng phải kiểm tra **số hàng được ảnh hưởng**: 1 hàng nghĩa cập nhật đã đáp ứng điều kiện tại điểm được DB đảm bảo; 0 hàng nghĩa không thể trừ theo điều kiện đó. Cần tạo `inventory` với khóa theo product và `stock NOT NULL CHECK (stock >= 0)`.

Trong nghiệp vụ tạo đơn và trừ kho đồng thời, phải bao các bước trong **transaction phù hợp**, xử lý thất bại/rollback và chính sách lock/isolation theo DBMS.

### 16.3. Transaction không sửa sai mọi schema

ACID mô tả nhóm thuộc tính transaction trong mô hình phù hợp:

- **Atomicity:** nhóm thao tác commit hoặc rollback theo cơ chế transaction.
- **Consistency:** các quy tắc được hệ thống/nghiệp vụ cưỡng chế giữ từ trạng thái hợp lệ sang hợp lệ; DB không tự biết mọi luật chưa được mã hóa.
- **Isolation:** xử lý ảnh hưởng giữa giao dịch đồng thời theo mức/thuật toán isolation.
- **Durability:** khi commit được xác nhận theo chính sách DB, thay đổi được lưu bền theo những bảo đảm và failure model đã công bố.

Một transaction có thể cập nhật hàng trăm bản sao email chính xác, nhưng bản thân lược đồ vẫn dễ sai nếu một đường ghi khác bỏ sót. Ngược lại, lược đồ chuẩn hóa vẫn cần transaction để bảo vệ những bất biến xuyên bảng.

### 16.4. Ví dụ tạo đơn với giao dịch

~~~sql
BEGIN;

-- Giả sử đã xác thực khách, sản phẩm và tính giá phù hợp.
INSERT INTO orders
    (order_id, customer_id, order_date, status)
VALUES
    ('O103', 'C01', '2026-01-08', 'DRAFT');

INSERT INTO order_lines
    (order_id, line_no, product_id, quantity, unit_price_at_purchase)
VALUES
    ('O103', 1, 'P01', 2, 17000.00);

UPDATE orders
SET status = 'CONFIRMED'
WHERE order_id = 'O103'
  AND status = 'DRAFT';

COMMIT;
~~~

Đây là mô hình giao dịch **tối giản**, chưa có reserve inventory/thuế/thanh toán. Trong hệ thật, phải kiểm tra kết quả từng lệnh, tồn kho và lỗi của các dependency. Không gửi thanh toán ra hệ ngoài trong lúc giữ lock DB lâu mà không thiết kế vấn đề timeout, idempotency và phục hồi.

### 16.5. Tính nhất quán khi retry

Client có thể mất kết nối ngay sau khi server commit. Khi retry tạo đơn với một ID mới, có nguy cơ tạo **hai đơn** dù người dùng chỉ bấm một lần. Cần idempotency key, ràng buộc unique thích hợp và logic xử lý trạng thái đã hoàn tất.

Một schema bình thường hóa không tự bảo đảm “mỗi thao tác bên ngoài chỉ đúng một lần”; đó là hợp đồng **giao dịch, hệ phân tán và nghiệp vụ**.

### 16.6. Isolation level có giới hạn khác nhau

Các mức như `READ COMMITTED`, `REPEATABLE READ` hay `SERIALIZABLE` có nghĩa và cách triển khai khác nhau theo DBMS. Mức isolation không phù hợp có thể cho phép những tình huống như non-repeatable reads, phantoms hoặc write skew theo cơ chế cụ thể.

Không kết luận chỉ cần dùng `BEGIN/COMMIT` là mọi logic đọc–kiểm tra–ghi đã an toàn; cần hiểu **khóa, điều kiện UPDATE, constraint và isolation semantics của DBMS thực tế**.

### 16.7. Không cho phép khóa ngoại chỉ được kiểm tra ở một service

Nếu hai ứng dụng độc lập cùng ghi DB, check `customer_id` tồn tại **chỉ trong API A** không đủ bảo đảm các hàng từ API B luôn hợp lệ. Các quy tắc cốt lõi nên được DB cưỡng chế khi có khả năng; ứng dụng có thể bổ sung validation để trả lỗi dễ hiểu nhưng không thay việc kiểm tra cuối cùng tại nguồn dữ liệu.

## 17. Denormalization: khi nào lặp dữ liệu có chủ đích?

**Denormalization** là việc chủ động lưu thêm thông tin dẫn xuất, tổng hợp hoặc một số bản sao để cải thiện một đặc tính như tốc độ đọc, khả năng hoạt động độc lập hoặc phục vụ phân tích. Nó **không xóa rủi ro bất thường cập nhật**; thay vào đó, hệ thống cần cơ chế đồng bộ và hợp đồng nhất quán rõ ràng.

### 17.1. Chuẩn hóa là điểm xuất phát, không phải mệnh lệnh cấm mọi bản sao

Một website có thể thường xuyên hiển thị tên sản phẩm và tổng lượt mua. Nếu mỗi lần truy cập đều cần đếm hàng triệu dòng OrderLines, một bảng/tổng dẫn xuất có thể giúp tăng tốc.

Ví dụ:

~~~text
Products(product_id, current_name, list_price, ...)
ProductStatistics(product_id, purchase_count, updated_at)
~~~

`ProductStatistics.purchase_count` **không phải sự thật độc lập** nếu nó được định nghĩa là tổng các lần mua đã được ghi ở một nguồn khác. Nó là **giá trị suy ra**, có thể lệch nếu không cập nhật đúng.

### 17.2. Một bản sao phải có nguồn sự thật

Trước khi thêm cột denormalized, cần trả lời:

1. **Canonical source of truth** là bảng/hệ nào?
2. Giá trị dẫn xuất được tính bằng công thức nào?
3. Các sự kiện nào khiến giá trị không còn đúng?
4. Có cần nhất quán ngay trong một transaction không, hay được phép trễ?
5. Nếu projection bị hỏng hoặc lỡ event, có thể rebuild từ đâu?
6. Có version/timestamp để người đọc biết độ mới không?
7. Khi nguồn dữ liệu bị xóa/chỉnh sửa, projection được cập nhật ra sao?

Không có hợp đồng này, denormalization thường chỉ tạo lại đúng những update anomalies mà thiết kế chuẩn hóa muốn tránh.

### 17.3. Cập nhật đồng bộ trong một transaction

Nếu tổng và chi tiết nằm cùng DB, một cách là sửa cả dòng hàng và tổng trong **một transaction**. Nhưng phải đảm bảo mọi đường ghi đều dùng cùng logic, xử lý rollback và điều kiện cập nhật đồng thời.

Ví dụ cấu trúc quy trình, không phải một truy vấn triển khai hoàn chỉnh:

~~~text
BEGIN TRANSACTION
  cập nhật OrderLines của order O100
  cập nhật/tính lại Orders.merchandise_total theo quy tắc
  kiểm tra ràng buộc nghiệp vụ
COMMIT
~~~

Nếu có đồng thời hai transaction, việc tính lại tổng bằng cách đọc trạng thái không được khóa/cô lập phù hợp vẫn có thể bị race. **Cùng transaction** chưa tự đủ khi phần đọc–sửa chịu isolation không đúng.

### 17.4. Projection bất đồng bộ và eventual consistency

Một kiến trúc khác:

~~~text
Transactional source tables
        │ thay đổi/committed event
        v
Event stream / outbox
        │
        v
Projection worker
        │
        v
Read model / materialized summary
~~~

Khi transaction nguồn commit, worker có thể cập nhật read model **sau đó một khoảng trễ**. Điều này có thể chấp nhận cho dashboard, số lượt xem hoặc báo cáo, nhưng có thể không chấp nhận cho **số dư khả dụng trước khi chuyển tiền**.

Cần nêu rõ:

- Độ trễ tối đa dự kiến hoặc SLO freshness.
- Cách đánh dấu kết quả chưa đồng bộ.
- Idempotency/deduplication khi event được giao lại.
- Thứ tự cập nhật/phiên bản để tránh event cũ ghi đè event mới.
- Quy trình reconciliation/rebuild projection.
- Cách xử lý sự kiện thiếu hay worker dừng.

### 17.5. Materialized view, cache và copy không đồng nghĩa

| Hình thức | Ai quản lý / đặc điểm | Rủi ro cần xét |
|---|---|---|
| **Database index** | DBMS duy trì từ bảng nguồn | Overhead ghi/lưu trữ, không phải thuộc tính nghiệp vụ mới |
| **Materialized view** | Kết quả truy vấn lưu lại, refresh theo DBMS/chính sách | Staleness, chi phí refresh |
| **Application cache** | Ứng dụng/cache server lưu giá trị đã đọc | TTL, invalidation, cache stampede |
| **Read replica** | Bản sao dữ liệu DB phục vụ đọc | Replication lag, consistency của read |
| **Denormalized column** | Cột dẫn xuất lưu cùng hoặc khác bảng | Invariant khi sửa nguồn |
| **Search index** | Mô hình đọc cho tìm kiếm | Đồng bộ, xử lý xóa và quyền truy cập |
| **Data warehouse fact/dimension** | Thiết kế tối ưu truy vấn phân tích/lịch sử | ETL, snapshot, lineage và data freshness |

Không phải mọi bản sao thuộc cùng một nghĩa **dư thừa lược đồ quan hệ**. Vấn đề chung là cần biết *chủ sở hữu dữ liệu, mức nhất quán và vòng đời bản sao*.

### 17.6. Denormalization có thể làm truy vấn đọc nhanh hơn nhưng ghi đắt hơn

Một bảng đã được join sẵn có thể giảm một số bước truy vấn cho dashboard, nhưng:

- Mỗi thay đổi tên sản phẩm có thể phải cập nhật nhiều dòng hoặc refresh.
- Bảng rộng có thể tốn lưu trữ và I/O.
- Index trên bảng rộng có thể tốn nhiều dung lượng.
- Một lần cập nhật có thể tạo write amplification.
- Nếu đồng bộ lỗi, báo cáo có thể mâu thuẫn với giao dịch nguồn.

Cân bằng **read latency, write cost, consistency, storage và vận hành** theo workload thực, không chỉ giả định “JOIN chắc chắn chậm”.

### 17.7. Tách mô hình ghi và mô hình đọc

Một kiến trúc có thể lưu **write model** chuẩn hóa để bảo vệ bất biến, đồng thời xây **read model** tối ưu màn hình danh sách hoặc phân tích. Đây là ý tưởng liên quan tới CQRS trong một số hệ thống, nhưng không nhất thiết phải xây kiến trúc phân tán phức tạp để có một materialized view.

Cần sử dụng mức phức tạp vừa đủ. Một ứng dụng nhỏ thường nên bắt đầu bằng bảng chuẩn hóa cùng index và query phù hợp, chỉ tạo projection khi có bằng chứng đo đạc.

### 17.8. Snapshot lịch sử khác denormalized current-value cache

Hai dòng:

~~~text
order_lines.unit_price_at_purchase = 15000
products.list_price = 17000
~~~

không cần đồng bộ về cùng giá trị. Đây là **hai sự thật khác nhau**. Ngược lại, nếu `orders.cached_customer_current_email` được định nghĩa là phản chiếu `customers.current_email`, nó **phải có hợp đồng invalidation/refresh** khi email đổi.

**Cùng là “lặp thông tin”, nhưng một bản là snapshot lịch sử và một bản là cache hiện tại; quy tắc cập nhật khác nhau hoàn toàn.**

## 18. Thay đổi schema trên hệ thống đang chạy (*schema migration*)

Một mô hình đẹp trên giấy chưa giải quyết việc dữ liệu đang nằm trong bảng cũ và có nhiều phiên bản ứng dụng cùng chạy. **Migration** phải giữ dữ liệu, tính đúng và khả năng triển khai liên tục.

### 18.1. Phân biệt thay đổi schema và đổi ý nghĩa dữ liệu

- **Thay đổi cấu trúc:** thêm cột, thêm bảng, tạo index, thay foreign key.
- **Di chuyển dữ liệu:** backfill customer từ bảng phẳng vào bảng Customers.
- **Đổi logic ghi/đọc:** ứng dụng bắt đầu đọc email từ Customers thay vì OrderLinesFlat.
- **Đổi semantics:** quyết định `customer_email` là email hiện tại hay email tại thời điểm đặt.
- **Thay ràng buộc:** thêm UNIQUE/NOT NULL/CHECK/FK sau khi làm sạch dữ liệu.

Nếu chưa xác định semantics, một migration có thể “thành công” về SQL nhưng **làm sai lịch sử**.

### 18.2. Quy trình expand → migrate → contract

Một quy trình triển khai thường gồm:

1. **Expand:** tạo bảng/constraint mới có khả năng tương thích với ứng dụng hiện tại.
2. **Backfill:** di chuyển dữ liệu cũ theo quy tắc đã thống nhất, xử lý mâu thuẫn.
3. **Đồng bộ chuyển tiếp:** đảm bảo mọi thay đổi mới được phản ánh trong nguồn mới trong giai đoạn hai mô hình cùng tồn tại.
4. **Read switch:** chuyển ứng dụng đọc từ nguồn mới, đo sai khác và giám sát.
5. **Write switch:** chuyển dứt điểm quyền ghi về một nguồn rõ ràng.
6. **Contract:** bỏ cột/bảng cũ sau khi không còn phụ thuộc và có phương án rollback/phục hồi.

Thứ tự chi tiết phụ thuộc DBMS, công cụ triển khai và chiến lược tránh downtime. Không được giả định có thể thêm NOT NULL trực tiếp vào bảng hàng tỷ dòng mà không ảnh hưởng khóa/bộ nhớ/lưu lượng.

### 18.3. Backfill khách hàng từ bảng phẳng

Một truy vấn sơ bộ tìm dữ liệu duy nhất:

~~~sql
SELECT customer_id, current_name, current_email
FROM order_lines_flat
GROUP BY customer_id, current_name, current_email;
~~~

**Cảnh báo:** truy vấn này chỉ liệt kê các tổ hợp khác nhau; nó **không tự giải quyết** nếu cùng `customer_id` có hai email hiện tại. Khi mâu thuẫn, cần quy tắc chọn giá trị chính xác từ hệ thống nguồn đáng tin, thời điểm cập nhật, audit log hoặc xác minh nghiệp vụ. Không nên tùy tiện chọn `MIN(email)` hoặc “dòng mới nhất theo order_date” vì ngày đơn **không nhất thiết là ngày đổi email**.

Sau khi xác nhận dữ liệu đã nhất quán, mới INSERT vào Customers với các constraint tương ứng.

### 18.4. Phát hiện mâu thuẫn trước migration

Ví dụ truy vấn kiểm tra một khách có nhiều email khác nhau:

~~~sql
SELECT customer_id,
       COUNT(DISTINCT current_email) AS distinct_emails
FROM order_lines_flat
GROUP BY customer_id
HAVING COUNT(DISTINCT current_email) > 1;
~~~

**Lưu ý:** `COUNT(DISTINCT ...)` thường bỏ qua NULL. Nếu muốn coi NULL và giá trị non-NULL là hai trạng thái khác nhau, phải bổ sung logic kiểm tra theo DBMS. Đồng thời, chữ hoa/thường và khoảng trắng của email có thể cần policy chuẩn hóa/so sánh phù hợp; không tự thay dữ liệu thô mà thiếu quy tắc.

### 18.5. Dual-write nguy hiểm khi không xác định owner

Trong giai đoạn chuyển tiếp, nếu API A ghi bảng cũ còn API B ghi bảng mới, các bản sao có thể lệch. Ngay cả một API ghi **hai bảng theo hai transaction riêng**, lỗi ở giữa có thể làm một bên thành công và bên kia thất bại.

Nếu phải ghi song song, cần:

- Một **nguồn sự thật** được xác định.
- Transaction chung nếu cùng DB và mô hình phù hợp.
- Hoặc outbox/event idempotent nếu dữ liệu đi qua nhiều hệ.
- Cơ chế kiểm tra sai khác và replay.
- Khả năng rollback/forward-fix khi version ứng dụng khác nhau.

### 18.6. Thêm constraint cho dữ liệu đang bẩn

Thêm `UNIQUE(current_email)` có thể thất bại nếu đã có bản ghi trùng; thêm `NOT NULL` có thể thất bại nếu có NULL; thêm FK có thể thất bại do orphan rows.

Quy trình thực dụng:

1. Kiểm kê dữ liệu hiện tại.
2. Phát hiện và phân loại vi phạm.
3. Sửa dữ liệu bằng quy tắc được phê duyệt.
4. Thêm constraint theo cách DBMS hỗ trợ.
5. Kiểm tra constraint thật sự được validate/enforce.
6. Đo tác động tới write latency, khóa và triển khai.

Một số DBMS hỗ trợ tạo constraint/index online hoặc validate theo nhiều giai đoạn; chi tiết cần theo tài liệu hệ quản trị dùng trong dự án.

### 18.7. Rollback schema không giống rollback code

Nếu đã xóa cột chứa dữ liệu, deploy lại phiên bản ứng dụng cũ **không tự khôi phục dữ liệu đã mất**. Tương tự, nếu đã đổi schema sang mô hình không tương thích, rollback code có thể gây lỗi đọc/ghi.

Nên thiết kế migration sao cho có khoảng tương thích, backup/restore đã thử và phương án tiến tới trước (*roll-forward*) khi không thể rollback an toàn.

### 18.8. Thay đổi schema là thay đổi hợp đồng

API, báo cáo, job ETL và dịch vụ khác có thể phụ thuộc cột cũ. Muốn đổi cấu trúc cần biết ai đọc/ghi, phân kỳ version và cập nhật consumer. Trong hệ thống lớn, **schema registry/data contracts/lineage** có thể giúp phát hiện phụ thuộc, nhưng không thay việc kiểm thử semantics.

## 19. Phát hiện dư thừa và sai lệch bằng SQL

Trước khi sửa lược đồ, ta cần có bằng chứng dữ liệu đang có hiện tượng nào.

### 19.1. Dòng trùng theo business key

Nếu nghiệp vụ quy định mỗi `order_id, product_id` chỉ xuất hiện một dòng:

~~~sql
SELECT order_id, product_id, COUNT(*) AS n
FROM order_lines_flat
GROUP BY order_id, product_id
HAVING COUNT(*) > 1;
~~~

Nếu nghiệp vụ cho phép sản phẩm xuất hiện ở nhiều dòng, truy vấn này **không chứng minh lỗi**; nó chỉ kiểm tra giả định khóa cần xem lại.

### 19.2. Một mã sản phẩm có nhiều tên hiện tại

~~~sql
SELECT product_id,
       COUNT(DISTINCT current_product_name) AS different_names
FROM order_lines_flat
GROUP BY product_id
HAVING COUNT(DISTINCT current_product_name) > 1;
~~~

Kết quả khác rỗng là một tín hiệu vi phạm FD `product_id → current_product_name` **theo giả định tên hiện tại phải duy nhất**. Nếu dữ liệu cố ý ghi tên ở thời điểm mua, việc khác nhau theo đơn có thể **hoàn toàn đúng** — lại cần kiểm tra semantics trước khi gán lỗi.

### 19.3. Tìm đơn không có khách trong schema cũ

Nếu DB chưa có foreign key, một truy vấn kiểm tra orphan tham chiếu:

~~~sql
SELECT o.order_id
FROM orders AS o
LEFT JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL;
~~~

Khi `orders.customer_id NOT NULL` và foreign key được enforce, lý tưởng không có orphan hàng hợp lệ. Nếu FK đang bị vô hiệu hóa hoặc dữ liệu nhập ngoài luồng, truy vấn giúp đối soát.

### 19.4. Tìm dòng hàng có product không tồn tại

~~~sql
SELECT ol.order_id, ol.line_no, ol.product_id
FROM order_lines AS ol
LEFT JOIN products AS p
  ON p.product_id = ol.product_id
WHERE p.product_id IS NULL;
~~~

Nếu dữ liệu có lịch sử và chính sách “xóa sản phẩm nhưng giữ dòng hàng”, có thể cần **tombstone/catalog archive** hoặc snapshot phù hợp thay vì cho phép FK hỏng. Không “sửa” bằng cách xóa tất cả order lines trỏ tới product đã mất nếu chúng là bằng chứng giao dịch.

### 19.5. Kiểm tra dữ liệu sai phạm vi

~~~sql
SELECT order_id, line_no, quantity, unit_price_at_purchase
FROM order_lines
WHERE quantity <= 0
   OR unit_price_at_purchase < 0
   OR quantity IS NULL
   OR unit_price_at_purchase IS NULL;
~~~

Truy vấn giúp tìm dữ liệu cũ nếu ràng buộc chưa được bật/được bỏ qua trước đây. Một schema đã có `NOT NULL CHECK` được enforce trên mọi thao tác mới có thể ngăn lỗi tái phát; riêng việc thêm constraint không tự sửa các dòng cũ vi phạm.

### 19.6. Giữ các kỳ vọng theo ca kiểm thử

Không đủ để thấy một query `SELECT COUNT(*)` trả cùng số dòng trước/sau migration. Cần kiểm:

- Số **khách hàng độc lập** sau khi tách.
- Số **đơn hàng** và số dòng hàng.
- Mỗi order line tham chiếu order/product hợp lệ.
- Giá lịch sử của từng dòng không bị thay đổi.
- Tổng tiền theo định nghĩa nghiệp vụ giữ nguyên.
- Không sinh duplicate order ID hoặc business key.
- Các thao tác thêm khách chưa có đơn và xóa đơn không làm mất hồ sơ không liên quan.
- Các query báo cáo quan trọng trả kết quả tương đương theo semantics cũ/mới.

### 19.7. Dùng dữ liệu mâu thuẫn để kiểm tra migration

Nếu dữ liệu kiểm thử chỉ có một khách và một đơn, hầu như mọi phép tách đều trông “đúng”. Hãy thêm:

- Một khách có nhiều đơn, mỗi đơn nhiều dòng.
- Hai khách trùng tên nhưng khác ID.
- Một sản phẩm được mua trong nhiều đơn, ở nhiều mức giá lịch sử.
- Một khách chưa từng mua hàng.
- Một sản phẩm chưa từng được bán.
- Hai dòng sản phẩm giống nhau trong một đơn nếu nghiệp vụ cho phép.
- Một dòng dữ liệu cũ chứa email mâu thuẫn cần chính sách xử lý.
- Một orphan FK giả lập để xác minh phát hiện.

**Kiểm thử những trường hợp dễ hỏng là một phần của thiết kế schema**, không chỉ chạy câu CREATE TABLE thành công.

## 20. Tình huống thiết kế lược đồ trong hệ thống thực

### 20.1. Thông tin hiện tại và snapshot khi giao dịch

Khách C01 đổi email, tên hoặc địa chỉ giao hàng. Trang hồ sơ cần **giá trị hiện tại**, còn hóa đơn/đơn giao hàng cần **thông tin đã chốt lúc mua**.

~~~text
Customers(customer_id, current_name, current_email, current_address)
Orders(order_id, customer_id, shipping_name_snapshot,
       shipping_address_snapshot, placed_at)
~~~

Thay profile không cập nhật snapshot đã chốt. Cùng một chữ “An” ở cả hai bảng không nhất thiết là dư thừa sai vì **hai sự thật có thời điểm và chủ sở hữu khác nhau**.

### 20.2. Giá sản phẩm và giá đơn hàng

Products lưu `list_price` hiện tại; OrderLines lưu `unit_price_at_purchase`. Nếu sản phẩm tăng giá sau ngày đặt, tổng đơn hàng lịch sử **không tự thay đổi**. Đừng tính lại hóa đơn cũ bằng cách join giá hiện tại.

### 20.3. Nhiều nhãn cho một sản phẩm

Một sản phẩm có nhiều nhãn, một nhãn thuộc nhiều sản phẩm. Mô hình:

~~~text
Products(product_id, ...)
Tags(tag_id, tag_name)
ProductTags(product_id, tag_id)
~~~

Đặt khóa chính ghép `(product_id, tag_id)` và foreign keys. Đây là quan hệ **nhiều–nhiều**, không nên giới hạn cứng bằng các cột `tag_1, tag_2, tag_3` hoặc chuỗi dấu phẩy khi nhãn cần truy vấn/ràng buộc độc lập.

### 20.4. Một khách có nhiều địa chỉ

~~~text
Customers(customer_id, ...)
CustomerAddresses(address_id, customer_id, label, address_fields, ...)
Orders(order_id, customer_id, shipping_address_snapshot, ...)
~~~

Các địa chỉ đã lưu có vòng đời riêng; địa chỉ giao hàng chốt của một đơn có vòng đời khác. Nếu một khách chỉ được có **một địa chỉ mặc định**, cần quy tắc duy nhất theo từng khách và xử lý đồng thời, không chỉ một cờ boolean không kiểm soát.

### 20.5. Tồn kho nhiều kho

~~~text
Products(product_id, ...)
Warehouses(warehouse_id, ...)
Inventory(product_id, warehouse_id, stock)
~~~

Khóa `(product_id, warehouse_id)` gắn số tồn với **cặp sản phẩm–kho**. Nếu thêm `Products.total_stock`, đây là **giá trị tổng hợp** cần đồng bộ hoặc tính lại, không phải thuộc tính độc lập.

Đồng thời, tồn kho khả dụng có thể khác tồn kho vật lý vì đã giữ hàng, đang vận chuyển, trả hàng hay kiểm kê; schema phải định nghĩa chính xác điều đang đếm.

### 20.6. Nhân viên và phòng ban

~~~text
Departments(department_id, department_name, manager_employee_id)
Employees(employee_id, employee_name, department_id)
~~~

Nếu tên phòng phụ thuộc `department_id`, không nên lặp vào từng dòng Employees chỉ để hiển thị nhanh. Nếu phòng có nhiều đời trưởng phòng, có thể thêm bảng nhiệm kỳ với khoảng thời gian hiệu lực, thay vì ghi đè lịch sử.

### 20.7. Học viên đăng ký nhiều lớp

~~~text
Students(student_id, ...)
Classes(class_id, ...)
Enrollments(student_id, class_id, enrolled_at, grade)
~~~

Điểm thuộc về **một lần đăng ký**, không thuộc về học viên hoặc lớp riêng lẻ. Nếu cho phép học lại cùng lớp nhiều lần, cần `attempt_no` hoặc `enrollment_id`; khóa ghép (student_id, class_id) có thể không còn phù hợp.

### 20.8. Trạng thái đơn và lịch sử thay đổi

~~~text
Orders(order_id, current_status, ...)
OrderStatusEvents(event_id, order_id, from_status, to_status,
                  changed_at, actor_id)
~~~

Có thể xem trạng thái hiện tại là projection từ event log, hoặc event log là audit phụ còn Orders là nguồn chính theo thiết kế. **Phải xác định chủ sở hữu và cách commit/đồng bộ**, không chỉ lưu cả hai rồi hy vọng chúng luôn bằng nhau.

### 20.9. Báo cáo doanh thu theo ngày

Một dashboard cần doanh thu ngày theo danh mục, nguồn giao dịch có hàng triệu dòng. Có thể tạo:

~~~text
DailyCategoryRevenue(date, category_id, gross_amount,
                     refunds_amount, refreshed_at)
~~~

Giá trị này là **tổng hợp dẫn xuất**, có thể trễ. Cần xử lý hoàn tiền muộn, điều chỉnh thuế/tiền tệ và event giao lại, có idempotency hoặc cơ chế rebuild/reconciliation.

### 20.10. JSON payload nguyên bản

Một ứng dụng nhận payload JSON được ký số hoặc cần giữ bằng chứng chính xác. Lưu nguyên bản có thể hợp lý, đồng thời trích một số trường thành cột để index. Việc “chuẩn hóa” bằng cách chỉ giữ các bảng con có thể làm mất khả năng khôi phục **bytes payload gốc** và kiểm tra chữ ký.

Nhưng nếu từng phần tử trong JSON cần FK, update độc lập và join thường xuyên, cần cân nhắc một mô hình quan hệ hoặc phối hợp.

### 20.11. Ranh giới tenant và khóa duy nhất

Hai tổ chức có thể cùng có mã khách nội bộ `C001`. Khi đó ràng buộc:

~~~text
Customers(tenant_id, customer_code, name, ...)
UNIQUE (tenant_id, customer_code)
~~~

có thể phù hợp hơn `UNIQUE(customer_code)` trên toàn hệ. Mọi query, FK và permission phải giữ đúng **tenant boundary**, vì chuẩn hóa dữ liệu không tự làm chống lộ dữ liệu nhiều tenant.

### 20.12. Natural key đổi theo thời gian

Số điện thoại và email có thể đổi hoặc được tái cấp. Nếu dùng chúng làm khóa chính của toàn bộ quan hệ, việc đổi có thể lan sang nhiều FK hoặc gây nhập nhằng lịch sử.

Dùng `customer_id` ổn định làm surrogate key có thể đơn giản hóa tham chiếu; nhưng các **business uniqueness rules** vẫn cần ràng buộc riêng nếu có. Không phải mọi natural key đều xấu: chỉ chọn theo tính ổn định và duy nhất thật sự trong phạm vi nghiệp vụ.

## 21. Ngộ nhận và lỗi phổ biến khi thiết kế lược đồ

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Càng nhiều cột càng sai” | Cần xét FD và vòng đời; nhiều cột thuộc cùng một thực thể vẫn hợp lý |
| “Nhiều bảng là đã đạt 3NF” | Dạng chuẩn không được xác định bằng số lượng bảng |
| “Primary key tự sinh xóa mọi update anomaly” | FD qua những thuộc tính khác vẫn làm dữ liệu lặp |
| “Hôm nay không có dòng trùng nghĩa là schema cấm trùng” | Cần khóa/constraint để bảo vệ trạng thái tương lai |
| “Mọi giá trị giống chữ nhau là bản sao lỗi” | Có thể là sự thật của hai thực thể hoặc hai thời điểm |
| “Email là khóa duy nhất ổn định cho mọi khách hàng” | Email có thể đổi và có uniqueness policy khác nhau |
| “1NF đủ để hết cập nhật bất thường” | Phụ thuộc bộ phận và bắc cầu vẫn tồn tại |
| “2NF giải quyết luôn mọi phụ thuộc bắc cầu” | Cần xét 3NF |
| “3NF chỉ là câu khẩu quyết” | Định nghĩa chính xác xét superkey và prime attributes |
| “BCNF luôn bảo toàn mọi FD khi tách” | Một số phép tách BCNF không dependency-preserving |
| “Chia bảng rồi JOIN luôn ra dữ liệu cũ” | Cần lossless join, tránh hàng giả |
| “JOIN luôn chậm nên phải lưu bảng phẳng” | Hiệu năng phụ thuộc index, planner, dữ liệu và tải |
| “Index và denormalized cache giống nhau” | Index do DBMS quản lý, cache nghiệp vụ cần nguồn sự thật/synchronization |
| “Materialized view luôn mới tức thì” | Refresh/staleness tùy DBMS và chính sách |
| “Transaction biến schema phẳng thành normalized” | Transaction giúp nguyên tử, không xóa dư thừa logic |
| “Chuẩn hóa ngăn mọi race condition” | Vẫn cần atomic update, locking/isolation |
| “Schema tự biết mọi bất biến nghiệp vụ” | DB chỉ cưỡng chế những luật được thể hiện qua constraint/logic |
| “CHECK quantity > 0 tự cấm NULL” | Trong SQL, CHECK gặp UNKNOWN có thể được chấp nhận; cần NOT NULL |
| “UNIQUE nullable có cùng semantics ở mọi DBMS” | NULL uniqueness có khác biệt theo hệ |
| “Giá hiện tại phải bằng giá lúc mua” | Snapshot lịch sử không tự đồng bộ với catalog |
| “Xóa đơn cuối phải xóa khách” | Đó là deletion anomaly nếu không phải chính sách có chủ đích |
| “Sản phẩm chưa bán không cần bản ghi” | Catalog và order lines có vòng đời độc lập |
| “Foreign key chứng minh khách được phép mua” | FK kiểm tra tham chiếu, authorization phải làm riêng |
| “Bật CASCADE ở mọi FK cho tiện” | Có thể xóa dữ liệu lịch sử và vi phạm retention |
| “JSON luôn sai” | Phụ thuộc cách xử lý, truy vấn, ràng buộc và dữ liệu nguyên bản |
| “Không chuẩn hóa luôn nhanh hơn” | Có thể tăng write amplification và lỗi nhất quán |
| “Tới BCNF là mục tiêu bất biến” | Cần cân bằng khả năng giữ FD, hiệu năng và vận hành |
| “Lock Python bảo vệ dữ liệu DB của mọi server” | Lock process không thay transaction/constraint DB |
| “Thêm NOT NULL tự làm sạch dữ liệu cũ” | Dữ liệu vi phạm cần được backfill/sửa trước validate |
| “Rollback code cũng rollback schema” | Migration dữ liệu cần kế hoạch riêng |
| “Dual-write chắc chắn đồng bộ nếu chạy đủ hai lệnh” | Giữa hai transaction có thể lỗi; cần hợp đồng/outbox/đối soát |
| “Event retry luôn an toàn” | Projection cần idempotency/deduplication |
| “Dữ liệu mẫu sạch đủ chứng minh migration an toàn” | Phải xét dữ liệu lỗi, concurrent writes và version ứng dụng |
| “Tổng đơn luôn chỉ bằng SUM(quantity × unit_price)” | Còn chiết khấu, thuế, phí, hoàn tiền, tỷ giá và snapshot |
| “Một timestamp đủ định nghĩa toàn bộ lịch sử” | Phân biệt hiệu lực/ngày ghi, timezone và khoảng thời gian |
| “Chuẩn hóa tự giải quyết bảo mật dữ liệu” | Vẫn cần access control, retention và bảo vệ dữ liệu cá nhân |

## 22. Bài luyện tập có lời giải định hướng

Mỗi bài bắt đầu từ **nghiệp vụ và phụ thuộc**, rồi mới yêu cầu đề xuất cấu trúc SQL. Với ví dụ kiểm tra SQL, hãy đọc kết quả dự kiến trong mô hình, không cần kết nối một cơ sở dữ liệu thực.

### Bài 1 — Nhận diện sự thật bị lặp

Bảng phẳng có ba dòng cùng `customer_id=C01`, cùng `current_email=an@example.test` vì C01 mua ba sản phẩm.

**Yêu cầu:** Giá trị nào là dữ liệu dư thừa theo nghiệp vụ? Cách sửa?

**Hướng giải:** Nếu email mô tả **email hiện tại của C01**, nó là một sự thật được lặp trên ba dòng. Chuyển email về Customers khóa theo customer_id, OrderLines chỉ giữ thông tin dòng và đơn; lấy email hiện tại qua join khi đọc.

### Bài 2 — Update anomaly

Khách C01 có 20 đơn, mỗi đơn trung bình 5 dòng hàng. Email hiện tại lặp trên mỗi dòng.

**Yêu cầu:** Sửa email có thể cần cập nhật bao nhiêu dòng nếu dùng bảng phẳng?

**Hướng giải:** Khoảng \(20\times5=100\) dòng. Bảng Customers có một dòng C01 thì thay email ở một nơi. Điều đáng sợ không chỉ 100 thao tác ghi mà là **100 bản sao có thể lệch**.

### Bài 3 — Insert anomaly

Có sản phẩm mới P99 chưa được khách nào mua. Bảng duy nhất là `OrderLinesFlat(order_id, product_id, product_name, quantity)` và khóa gồm `(order_id,product_id)`.

**Yêu cầu:** Vì sao không thể lưu P99 đúng nghĩa mà không tạo đơn giả?

**Hướng giải:** Bảng diễn đạt **dòng hàng của đơn**, không diễn đạt **sản phẩm độc lập**. P99 cần hàng trong Products với `product_id` làm khóa, không cần order_id hay quantity của đơn chưa có.

### Bài 4 — Delete anomaly

Khách C02 chỉ có đơn O102. Người dùng yêu cầu hủy/xóa đơn theo policy được phép; mọi hồ sơ khách nằm ở OrderLinesFlat.

**Yêu cầu:** Rủi ro gì?

**Hướng giải:** Xóa dòng cuối của O102 làm mất tên/email C02 ngoài ý muốn. Tách Customers và Orders/OrderLines cho phép xóa sự kiện đơn mà không tự xóa thực thể khách, còn hành vi xóa khách phải có policy riêng.

### Bài 5 — Từ dữ liệu mẫu suy ra FD?

Bảng có ba dòng đều ghi `city='Huế'` và mỗi dòng một customer_id.

**Yêu cầu:** Có kết luận `city → customer_id` không?

**Hướng giải:** Không. Một thành phố có thể có nhiều khách. FD là **quy tắc mọi trạng thái hợp lệ**, không rút ra từ sự trùng hợp của vài bản ghi.

### Bài 6 — Phụ thuộc bắc cầu

Các quy tắc: `order_id → customer_id`, `customer_id → current_email`.

**Yêu cầu:** Suy ra phụ thuộc nào? Vì sao email nên ở Customers?

**Hướng giải:** `order_id → current_email` theo tính bắc cầu. Nhưng email hiện tại là sự thật thuộc **khách**, không thuộc đơn. Đặt ở Customers tránh cập nhật nhiều đơn khi khách đổi email.

### Bài 7 — Khóa ghép

Một OrderLines cho phép một đơn có nhiều sản phẩm, mỗi sản phẩm xuất hiện tối đa một lần trong một đơn.

**Yêu cầu:** `order_id` có phải khóa không? `(order_id,product_id)` có thể là khóa không?

**Hướng giải:** `order_id` không đủ vì một đơn có nhiều dòng. Cặp `(order_id,product_id)` có thể là candidate key theo giả định; phải kiểm tra không còn một khóa nhỏ hơn. Nếu cho phép cùng product lặp nhiều dòng, cặp này không còn duy nhất.

### Bài 8 — Sản phẩm lặp lại trong cùng đơn

Một đơn có hai dòng P01 với hai giá khuyến mại khác nhau.

**Yêu cầu:** Chọn khóa nào cho OrderLines?

**Hướng giải:** Có thể dùng `(order_id,line_no)` hoặc surrogate `order_line_id`; không dùng `(order_id,product_id)` nếu nghiệp vụ cho phép lặp sản phẩm. Dòng hàng xác định giá/qty riêng.

### Bài 9 — Phụ thuộc bộ phận và 2NF

~~~text
OrderItems(order_id, product_id, order_date, product_name, qty)
Key: (order_id, product_id)
order_id → order_date
product_id → product_name
~~~

**Yêu cầu:** Những cột nào gây vấn đề 2NF? Tách ra sao?

**Hướng giải:** `order_date` và `product_name` phụ thuộc chỉ một phần của khóa ghép. Tách Orders(order_id,order_date), Products(product_id,product_name), OrderLines(order_id,product_id,qty).

### Bài 10 — Khóa surrogate có chữa FD không?

Bảng dòng hàng có khóa `line_id` tự sinh, nhưng vẫn lưu `customer_email` hiện tại theo `customer_id`.

**Yêu cầu:** Bất thường đã hết chưa?

**Hướng giải:** Chưa. `line_id → customer_id → current_email` tạo FD bắc cầu; đổi email vẫn phải sửa nhiều dòng. Thêm ID không thay semantics dữ liệu.

### Bài 11 — 1NF và nhóm lặp

Schema có `phone_1, phone_2, phone_3` cho mỗi khách; khách có thể có số lượng số điện thoại không giới hạn.

**Yêu cầu:** Thiết kế thay thế?

**Hướng giải:** Tạo CustomerPhones(phone_id hoặc customer_id + slot/key, phone_number, type, ...) có FK tới Customers, cùng ràng buộc uniqueness/phạm vi đúng nghiệp vụ. Không cần thêm cột khi có số mới.

### Bài 12 — JSON là sai trong mọi trường hợp?

Ứng dụng nhận một payload JSON có chữ ký và phải lưu nguyên bản để kiểm toán. Payload không được chỉnh riêng từng thuộc tính.

**Yêu cầu:** Bắt buộc tách thành hàng chục bảng không?

**Hướng giải:** Không. Lưu nguyên bản có giá trị pháp lý/kỹ thuật và có thể kết hợp các cột trích xuất/index cho truy vấn. Vấn đề cần xét là thuộc tính nào cần ràng buộc/join/update độc lập, không chỉ sự hiện diện JSON.

### Bài 13 — 3NF: email hiện tại trong Orders

~~~text
Orders(order_id, customer_id, order_date, current_email)
order_id → customer_id
customer_id → current_email
~~~

**Yêu cầu:** Đề xuất tách schema và giải thích.

**Hướng giải:** Customers(customer_id,current_email), Orders(order_id,customer_id,order_date). Email hiện tại phụ thuộc vào khách; tách giảm phụ thuộc bắc cầu và update anomaly.

### Bài 14 — 3NF nhưng không BCNF

Giả định mỗi khóa học có đúng một giảng viên và mỗi giảng viên phụ trách đúng một khóa; sinh viên có thể đăng ký nhiều khóa. Quan hệ `Enrollments(student_id,course_id,instructor_id)` với FD `course_id → instructor_id` và `instructor_id → course_id`.

**Yêu cầu:** Vì sao quan hệ có thể 3NF nhưng không BCNF?

**Hướng giải:** Các khóa ứng viên gồm `(student_id,course_id)` và `(student_id,instructor_id)`, nên mọi thuộc tính đều prime; các FD có vế phải prime có thể thỏa 3NF. Nhưng course_id không phải superkey của toàn Enrollments, nên FD course_id → instructor_id vi phạm BCNF.

### Bài 15 — Tách BCNF

Tiếp ví dụ trên.

**Yêu cầu:** Tách bảng để không lặp giảng viên trên mỗi lượt ghi danh.

**Hướng giải:** Courses(course_id,instructor_id) và Enrollments(student_id,course_id), với các khóa/constraints phù hợp. Không áp dụng FD instructor_id → course_id cho trường học thật nếu một giảng viên được dạy nhiều khóa.

### Bài 16 — Lossless join

~~~text
R(order_id, customer_id, current_email)
customer_id → current_email
~~~

**Yêu cầu:** Tách thành Orders(order_id,customer_id) và Customers(customer_id,current_email) có lý do lossless nào?

**Hướng giải:** Giao cột là `customer_id`; nó xác định bản ghi Customers theo FD. JOIN trên customer_id khôi phục thông tin email của mỗi order theo mô hình, nếu dữ liệu tham chiếu và constraint được giữ.

### Bài 17 — Một phép tách sinh hàng giả

R có các bộ `(S01,C01,R01)` và `(S01,C02,R02)`. Tách thành StudentCourses(student_id,course_id) và StudentRooms(student_id,room_id).

**Yêu cầu:** JOIN theo student_id sinh thêm những bộ nào?

**Hướng giải:** Sinh thêm `(S01,C01,R02)` và `(S01,C02,R01)`, không có trong dữ liệu gốc. Đã mất quan hệ ghép course–room, nên phép tách không lossless.

### Bài 18 — Khóa ngoại

Một order có customer_id không tồn tại trong Customers.

**Yêu cầu:** FK xử lý gì và không xử lý gì?

**Hướng giải:** FK `orders.customer_id REFERENCES customers(customer_id)` có thể ngăn tham chiếu mồ côi khi được enforce. Nó không tự xác định người dùng đang thao tác có quyền tạo đơn cho khách ấy, cũng không bảo vệ giá/lượng tồn kho.

### Bài 19 — CHECK và NULL

Cột `quantity INTEGER CHECK (quantity>0)` không có NOT NULL.

**Yêu cầu:** Có thể có quantity NULL không?

**Hướng giải:** Theo SQL CHECK thông thường, biểu thức UNKNOWN do NULL không làm CHECK fail như FALSE. Muốn bắt buộc quantity là số nguyên dương, thêm `NOT NULL CHECK(quantity>0)`. Cần xem DBMS cụ thể.

### Bài 20 — ON DELETE CASCADE

Nhà phát triển đặt CASCADE từ Customers tới Orders để thao tác xóa khách đơn giản.

**Yêu cầu:** Rủi ro là gì?

**Hướng giải:** Xóa khách có thể xóa cả đơn/hóa đơn lịch sử cần lưu. Cần chính sách retention, ẩn danh hóa hoặc RESTRICT phù hợp. `CASCADE` chỉ nên dùng khi xóa các hàng phụ thuộc cùng vòng đời là nghiệp vụ đúng.

### Bài 21 — Giá niêm yết khác đơn giá lúc mua

Ngày 5/1 P01 giá 15.000; ngày 8/1 tăng lên 17.000. O100 được xác nhận ngày 5/1.

**Yêu cầu:** Giá nào dùng trong báo cáo đơn O100? Có cần cập nhật dòng đơn O100 không?

**Hướng giải:** Dùng `unit_price_at_purchase=15000` đã chốt. Không cập nhật giá lịch sử chỉ vì Products.list_price đổi; hai trường lưu hai sự thật ở thời điểm khác nhau.

### Bài 22 — Bất thường do concurrent updates khác dư thừa

Inventory đã chuẩn hóa, chỉ một hàng stock=1. Hai request cùng đọc stock=1 rồi đều xác nhận bán.

**Yêu cầu:** Vấn đề này có phải do email/sản phẩm bị lặp không? Cách xử lý?

**Hướng giải:** Không. Đây là race/transaction anomaly trên một nguồn dữ liệu; cần atomic conditional UPDATE, transaction, isolation/lock/constraint phù hợp và kiểm tra số hàng bị ảnh hưởng.

### Bài 23 — Chọn denormalization có bằng chứng

Một dashboard rất chậm vì tính tổng hàng triệu dòng mỗi lần đọc; đọc nhiều hơn ghi rất nhiều.

**Yêu cầu:** Có được thêm bảng tổng hợp không? Phải ghi rõ gì?

**Hướng giải:** Có thể thêm materialized view/read model nếu benchmark chứng minh lợi ích. Cần nguồn sự thật, công thức tính, lịch refresh/event, độ trễ chấp nhận được, idempotency, monitoring và cách rebuild khi sai lệch.

### Bài 24 — Materialized summary bị lệch

Projection cập nhật tổng doanh thu mỗi khi nhận event bán hàng. Broker giao lại cùng event hai lần.

**Yêu cầu:** Rủi ro và giải pháp?

**Hướng giải:** Nếu cộng trực tiếp mỗi lần, doanh thu bị đếm đôi. Cần idempotency/dedup theo event/order ID hoặc thiết kế lại tổng từ nguồn, cùng khả năng reconciliation.

### Bài 25 — Nhiều khách cùng tên

Có hai khách C01 và C02 đều tên An.

**Yêu cầu:** Có nên dùng current_name làm khóa để loại “dư thừa” không?

**Hướng giải:** Không. Hai chuỗi trùng là giá trị của **hai thực thể khác nhau**; current_name không xác định duy nhất customer_id. Dùng khóa thích hợp và chỉ thêm uniqueness theo luật nghiệp vụ thật.

### Bài 26 — Migration gặp email mâu thuẫn

Bảng cũ có C01 với `an@example.test` trên O100 và `an.new@example.test` trên O101. Khi backfill Customers, ứng dụng dùng `MIN(email)`.

**Yêu cầu:** Tại sao lựa chọn này không có căn cứ?

**Hướng giải:** Thứ tự chữ cái không chứng minh email nào hiện tại; order_date cũng không nhất thiết là thời gian cập nhật hồ sơ. Phải tìm nguồn authoritative, audit timestamp/identity hoặc quy trình xử lý mâu thuẫn được phê duyệt.

### Bài 27 — Dual-write qua hai hệ thống

API ghi DB A thành công rồi bị lỗi trước khi ghi DB B.

**Yêu cầu:** Những bản sao có thể ra sao? Có thể gộp transaction chung dễ dàng không?

**Hướng giải:** Dữ liệu lệch vì một bên đã commit. Nếu hai hệ không hỗ trợ giao dịch chung được thiết kế rõ, không thể giả định atomicity. Cần xác định source of truth, outbox/event/idempotency, retry/reconciliation và xử lý các trạng thái lỗi.

### Bài 28 — Tenant-scoped key

Hai tổ chức đều có `customer_code='C001'`.

**Yêu cầu:** `UNIQUE(customer_code)` toàn cục có phù hợp không nếu mã chỉ duy nhất trong mỗi tổ chức?

**Hướng giải:** Không. Có thể dùng `UNIQUE(tenant_id,customer_code)` và tenant-qualified foreign keys/queries. Phải phân biệt uniqueness scope và authorization scope.

### Bài 29 — Kiểm tra orphan sau migration

Orders đã được backfill, Customers cũng đã có dữ liệu. Một số Orders có customer_id không còn trong Customers.

**Yêu cầu:** Phép kiểm tra nào hữu ích?

**Hướng giải:** LEFT JOIN Orders–Customers, lọc nơi Customers.customer_id IS NULL, hoặc NOT EXISTS theo DBMS. Sau làm sạch, thêm/validate FK và đảm bảo mọi đường ghi giữ constraint; không xóa Orders mồ côi tùy ý nếu chúng chứa lịch sử quan trọng.

### Bài 30 — Bài toán thiết kế tổng hợp

Một hệ bán hàng cần: khách mới chưa mua hàng, danh mục sản phẩm chưa bán, nhiều dòng cùng sản phẩm trong một đơn, giá và địa chỉ giao hàng lịch sử, cập nhật email hiện tại, tồn kho theo kho, báo cáo doanh thu nhanh, và xử lý retry từ message broker.

**Yêu cầu:** Đề xuất các bảng nguồn và bảng dẫn xuất, kèm ít nhất năm bất biến.

**Hướng giải:** Bảng nguồn có thể gồm Customers, Products, Orders, OrderLines (khóa order_id + line_no), Warehouses, Inventory (product_id + warehouse_id), và các bảng địa chỉ/snapshot theo yêu cầu. Báo cáo DailyRevenue là projection dẫn xuất có freshness/rebuild. Các bất biến tối thiểu: customer_id PK; order.customer_id FK; orderline.order_id và product_id FK; quantity nguyên dương; price_at_purchase không âm và không đổi tự động khi list_price đổi; inventory stock không âm với atomic update; idempotency key không được tạo đơn trùng; tenant scope/permission phù hợp; dòng hàng trong một đơn có line_no duy nhất. Có thể bổ sung transaction cho xác nhận đơn và chính sách xóa lịch sử rõ ràng.

## 23. Tổng kết và checklist thiết kế dữ liệu bền vững

### 23.1. Cây câu hỏi khi nhìn thấy một cột bị lặp

~~~text
Một giá trị xuất hiện ở nhiều hàng/bảng?
                    |
                    v
Có phải cùng MỘT sự thật nghiệp vụ không?
       /                             \
     Không                           Có
      |                               |
      v                               v
Khác thực thể, khác thời điểm,    Ai là owner/source of truth?
snapshot hoặc bản ghi hợp lệ         |
      |                               v
Giữ theo semantics            Giá trị cần nhất quán tức thời?
đã định nghĩa                      /             \
                                Có              Không
                                 |                |
                                 v                v
                           Chuẩn hóa hoặc      Projection/cache có
                           atomic transaction  freshness/rebuild
                                 \                /
                                  v              v
                                  Kiểm chứng FD,
                                  constraints và workflow
~~~

Đây là **cây lập luận**, không thay được việc hiểu nghiệp vụ. Một snapshot lịch sử và một cache giá trị hiện tại có quy tắc đồng bộ khác nhau, dù cùng chứa chuỗi hoặc con số giống nhau.

### 23.2. Checklist mô hình logic

- [ ] Xác định rõ **thực thể, quan hệ, vòng đời và thời điểm hiệu lực** của từng sự thật.
- [ ] Với mỗi cột, biết nó phụ thuộc vào **khóa/thuộc tính nào** theo quy tắc nghiệp vụ.
- [ ] Phân biệt khóa ứng viên, khóa chính, khóa ghép và surrogate key.
- [ ] Không đoán FD chỉ từ vài dòng dữ liệu mẫu.
- [ ] Đã xét ba bất thường **update, insert, delete**.
- [ ] Các nhóm lặp được mô hình hóa thành quan hệ phù hợp khi cần update/query độc lập.
- [ ] Đã xét phụ thuộc bộ phận và bắc cầu, 1NF/2NF/3NF/BCNF theo giả định thật.
- [ ] Phép tách có kiểm tra **lossless join** và khả năng giữ phụ thuộc.
- [ ] Không nhầm các snapshot lịch sử với bản sao giá trị hiện tại phải đồng bộ.
- [ ] Nếu dùng JSON/document, có lý do rõ về vòng đời, truy vấn và constraint.

### 23.3. Checklist toàn vẹn SQL

- [ ] Mọi bảng cần định danh đã có khóa phù hợp và uniqueness theo scope.
- [ ] Các quan hệ bắt buộc có FK và NOT NULL tương ứng.
- [ ] Kiểu dữ liệu/precision cho tiền, timestamp và mã phù hợp.
- [ ] Các giá trị không hợp lệ được giới hạn bằng CHECK/domain/logic thích hợp.
- [ ] Đã xét `NULL`, UNKNOWN, giá trị rỗng và 0 là các trạng thái khác nhau.
- [ ] Policy ON DELETE/UPDATE không làm mất dữ liệu lịch sử không chủ định.
- [ ] Không dùng FK như một cơ chế thay thế authorization.
- [ ] Bất biến xuyên hàng/bảng có transaction/atomic update phù hợp.
- [ ] Có kiểm soát concurrent writes và idempotency cho retry từ hệ ngoài.
- [ ] Các ràng buộc được **enforce và validate** thực sự trên DBMS đang dùng.

### 23.4. Checklist hiệu năng và denormalization

- [ ] Đã đo query plan/index/latency trước khi thêm bản sao.
- [ ] Nguồn sự thật của mỗi giá trị dẫn xuất có tên và owner rõ.
- [ ] Cơ chế cập nhật bản sao đồng bộ hay bất đồng bộ được quy định.
- [ ] Người đọc biết **freshness/độ trễ chấp nhận được**.
- [ ] Event lặp và sửa dữ liệu muộn không làm projection đếm sai.
- [ ] Có thể rebuild/reconcile dữ liệu dẫn xuất từ nguồn đúng.
- [ ] Có đánh giá write amplification, storage và công sức vận hành.
- [ ] Không dùng bảng tổng hợp làm nguồn quyết định thanh toán/tồn kho nếu nó có thể trễ vượt yêu cầu tính đúng.

### 23.5. Checklist migration và kiểm chứng

- [ ] Đã kiểm kê các phụ thuộc từ API, report, ETL, dịch vụ khác.
- [ ] Có phân biệt schema change, backfill và đổi semantics.
- [ ] Dữ liệu cũ đã được quét để tìm FD conflicts, duplicates và orphans.
- [ ] Quy tắc giải quyết mâu thuẫn được duyệt; không chọn giá trị tùy tiện.
- [ ] Đã lên kế hoạch expand/migrate/contract và tương thích nhiều version ứng dụng.
- [ ] Dual-write có nguồn sự thật và cơ chế khôi phục khi một phía lỗi.
- [ ] Constraint mới được kiểm chứng với dữ liệu hiện hành.
- [ ] Có backup/restore test và chiến lược rollback/roll-forward.
- [ ] Những giá trị lịch sử quan trọng được so sánh trước/sau chuyển đổi.
- [ ] Test bao gồm **khách chưa có đơn, sản phẩm chưa bán, nhiều dòng/đơn và dữ liệu mâu thuẫn**.

### 23.6. Tám kết luận phải nhớ

1. **Schema là hợp đồng về cấu trúc và tính hợp lệ của dữ liệu**, không chỉ danh sách tên cột.
2. **Data redundancy nguy hiểm nhất khi một sự thật có nhiều bản sao phải được sửa đồng bộ**.
3. **Update, insertion và deletion anomalies** xuất hiện khi nhiều loại sự thật/vòng đời bị gắn sai vào cùng một bản ghi.
4. **Functional dependencies và candidate keys** là công cụ để tìm nơi một thuộc tính thực sự thuộc về.
5. **1NF–3NF/BCNF** cung cấp phương pháp tổ chức dữ liệu; việc tách phải xét lossless join và dependency preservation.
6. **Constraints và transactions** bổ sung cho schema: một bên bảo vệ cấu trúc/tham chiếu, bên kia bảo vệ các chuyển trạng thái đồng thời theo khả năng hệ thống.
7. **Snapshot lịch sử, cache và materialized view** có thể là bản sao có chủ đích, nhưng mỗi loại cần semantics, chủ sở hữu và quy tắc nhất quán phù hợp.
8. **Migration và denormalization là công việc vận hành có rủi ro dữ liệu**, phải kiểm thử, quan sát và có đường khôi phục.

**Kết luận:** Một lược đồ bền vững tốt không cố làm mọi hàng nhỏ nhất hoặc mọi truy vấn không có JOIN. Nó tìm đúng chỗ cho **mỗi sự thật**, dùng khóa và phụ thuộc để giảm các bản sao phải đồng bộ, bảo vệ quan hệ bằng constraints và giữ các thay đổi bằng giao dịch phù hợp. Khi cần lưu lịch sử hoặc tối ưu tốc độ đọc, hệ thống có thể bổ sung snapshot và dữ liệu dẫn xuất — nhưng phải định nghĩa rõ giá trị nào là nguồn sự thật, khi nào được phép khác nhau, cách phát hiện và sửa sai lệch. Cách tư duy ấy giúp dữ liệu tồn tại đúng nghĩa khi số lượng bản ghi, người dùng và tiến trình ghi dữ liệu cùng tăng theo thời gian.
