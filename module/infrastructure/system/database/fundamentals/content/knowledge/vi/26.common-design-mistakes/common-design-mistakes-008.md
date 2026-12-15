# Nhầm bản chụp lịch sử với dữ liệu dư thừa cần xóa bỏ

Một khách hàng đặt mua chiếc máy tính vào tháng Ba với giá 25 triệu đồng và yêu cầu giao tới địa chỉ A. Đến tháng Sáu, sản phẩm được đổi tên, giá niêm yết tăng lên 27 triệu đồng, khách hàng chuyển nhà sang địa chỉ B. Khi xem lại đơn hàng tháng Ba, hệ thống cần trả lời: khách đã mua sản phẩm nào, với giá bao nhiêu và yêu cầu giao đến đâu tại thời điểm đặt hàng?

Nếu đơn hàng chỉ lưu `product_id` và `customer_id` rồi luôn lấy tên, giá, địa chỉ hiện tại từ các bảng danh mục, lịch sử tháng Ba có thể bị viết lại theo trạng thái tháng Sáu. Một số trường cần được lưu thành **bản chụp lịch sử (historical snapshot)** để giữ đúng sự kiện đã xảy ra.

Tuy nhiên, nếu mọi bảng đều sao chép toàn bộ thông tin khách hàng và sản phẩm mà không có mục đích, hệ thống sẽ phát sinh nhiều bản sao khó đồng bộ, khó sửa, tốn dung lượng và có thể lưu dữ liệu cá nhân lâu hơn cần thiết. Khi đó, dữ liệu lặp lại trở thành **dư thừa không có chủ đích**.

Sai lầm nằm ở việc coi mọi dữ liệu xuất hiện nhiều lần là giống nhau. Một bản chụp có thể là bằng chứng của một giao dịch; một bản sao khác có thể chỉ là cache hoặc bản sao trạng thái hiện tại. Quyết định giữ hay xóa phải dựa trên ý nghĩa, thời điểm, quyền sở hữu và cách sử dụng dữ liệu.

Bài học thuộc chương **Lỗi thiết kế thường gặp** của module DATABASE_FUNDAMENTALS. Ta sẽ phân biệt snapshot lịch sử với dữ liệu dư thừa, thiết kế snapshot cho đơn hàng và địa chỉ tại thời điểm giao, hiểu audit/history, event log, temporal data và slowly changing dimensions, rồi xây dựng quy tắc đồng bộ, lưu giữ, truy vấn và xóa an toàn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao cùng một giá trị xuất hiện ở nhiều bảng chưa chắc là dư thừa.
- Phân biệt snapshot lịch sử, dữ liệu chuẩn hiện tại, bản sao đồng bộ, cache và dữ liệu dẫn xuất.
- Xác định thông tin nào phải giữ nguyên theo sự kiện đã xảy ra và thông tin nào phải luôn lấy từ nguồn hiện tại.
- Thiết kế snapshot cho đơn hàng, hóa đơn, giao hàng, hợp đồng và các giao dịch khác.
- Phân biệt thời điểm hiệu lực nghiệp vụ với thời điểm hệ thống ghi nhận dữ liệu.
- Dùng audit log, event history, temporal table hoặc Slowly Changing Dimension khi phù hợp.
- Nhận diện update anomaly, inconsistency và chi phí đồng bộ do sao chép không có chủ đích.
- Thiết kế khóa nguồn, version, timestamp và lineage để truy vết bản chụp.
- Xác định trường hợp có thể tái tạo từ nguồn và trường hợp phải giữ bản chụp bất biến.
- Đặt retention, quyền riêng tư và quy trình xóa cho snapshot lịch sử.
- Viết truy vấn và kiểm thử để bảo đảm lịch sử không bị thay đổi ngoài ý muốn.

## 2. Bản chụp lịch sử và dữ liệu dư thừa khác nhau ở đâu?

### 2.1. Snapshot lịch sử trả lời một câu hỏi về quá khứ

Snapshot là tập giá trị được ghi nhận tại một thời điểm hoặc một sự kiện để giữ lại trạng thái có ý nghĩa trong ngữ cảnh đó.

Ví dụ:

- Tên sản phẩm và đơn giá đã được khách chấp nhận khi đặt hàng.
- Địa chỉ giao hàng mà khách đã xác nhận cho một đơn cụ thể.
- Thuế suất, chiết khấu và điều khoản áp dụng khi lập hóa đơn.
- Tên pháp lý và địa chỉ bên ký tại thời điểm ký hợp đồng.
- Tỷ giá dùng để quy đổi một giao dịch.
- Nội dung cấu hình hoặc chính sách đã được áp dụng khi một quyết định được đưa ra.

Nếu nguồn hiện tại thay đổi, snapshot vẫn phải phản ánh sự kiện cũ theo quy tắc nghiệp vụ và pháp lý đã xác định.

### 2.2. Dữ liệu dư thừa lặp lại trạng thái hiện tại mà không có lý do rõ

Một bản sao thường trở thành dư thừa khi:

- Không có câu hỏi nghiệp vụ nào cần nó.
- Có thể lấy lại từ nguồn có thẩm quyền với chi phí chấp nhận được.
- Không có quy tắc về ai được cập nhật và khi nào phải đồng bộ.
- Giá trị bị sao chép nhưng không lưu thời điểm/version nguồn.
- Các bản sao được chỉnh sửa độc lập và dần khác nhau.
- Không ai biết bản nào là đúng khi xảy ra xung đột.

Ví dụ, bảng `customers`, `orders`, `support_tickets` và `marketing_contacts` cùng lưu `current_phone` rồi mỗi nơi cho phép cập nhật riêng. Nếu đây đều là số điện thoại hiện tại của khách hàng, nhiều bản sao không có cơ chế đồng bộ sẽ tạo ra các phiên bản mâu thuẫn.

### 2.3. Cùng một giá trị có thể vừa cần lưu ở nhiều nơi, vừa cần tránh sao chép

Một đơn hàng có thể lưu `customer_id` để tham chiếu hồ sơ hiện tại, đồng thời lưu `shipping_address_snapshot` để biết đơn đó đã được xác nhận giao tới đâu. Hai giá trị có liên quan nhưng trả lời hai câu hỏi khác nhau:

- Hồ sơ khách hàng hiện tại có địa chỉ nào?
- Đơn hàng cụ thể này đã được xác nhận giao tới địa chỉ nào?

Không nên xóa snapshot chỉ vì địa chỉ cũng tồn tại ở bảng khách hàng.

### 2.4. Bảng phân biệt nhanh

| Loại dữ liệu | Ý nghĩa | Có thể thay đổi theo nguồn hiện tại? | Ví dụ |
|---|---|---|---|
| Master/current state | Trạng thái chuẩn hiện tại của thực thể | Có | Tên và số điện thoại hiện tại của khách |
| Historical snapshot | Giá trị tại thời điểm sự kiện | Không được viết lại chỉ vì nguồn đổi | Địa chỉ giao hàng đã xác nhận |
| Audit/history | Ghi lại thay đổi và tác nhân | Thêm bản ghi mới; lịch sử cũ được bảo vệ | Ai đổi trạng thái đơn và lúc nào |
| Event log | Sự kiện đã xảy ra theo thứ tự | Thường append; sửa sai bằng event mới | PaymentAuthorized |
| Cache | Bản sao tạm để tăng tốc | Có thể hết hạn/tái tạo | Product detail cache |
| Materialized view | Kết quả dẫn xuất được lưu để truy vấn | Có thể refresh/tái tạo | Tổng doanh thu theo ngày |
| Replica/read model | Bản sao phục vụ đọc hoặc tích hợp | Đồng bộ theo cơ chế đã định | Read replica, search index |

Đừng quyết định dựa trên số lần xuất hiện của một giá trị. Hãy xác định vai trò và hợp đồng của từng bản sao.

## 3. Ví dụ đơn hàng: dữ liệu nào cần snapshot?

Giả sử hệ thống có bảng sản phẩm và khách hàng:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    current_name VARCHAR(200) NOT NULL,
    current_price DECIMAL(14, 2) NOT NULL,
    currency_code CHAR(3) NOT NULL,
    is_active BOOLEAN NOT NULL
);

CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    current_name VARCHAR(200) NOT NULL,
    current_email VARCHAR(320),
    current_phone VARCHAR(40)
);
```

Các bảng này biểu diễn thông tin hiện tại. Khi tạo đơn, nếu chỉ lưu khóa tham chiếu:

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
```

sau khi tên hoặc giá sản phẩm thay đổi, truy vấn lịch sử nối với `products` sẽ hiển thị giá mới. Điều đó có thể làm sai hóa đơn hoặc báo cáo doanh thu lịch sử.

Một mô hình phù hợp hơn lưu các giá trị giao dịch đã chấp thuận:

```sql
CREATE TABLE order_items (
    order_item_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    product_id BIGINT REFERENCES products(product_id),
    product_name_snapshot VARCHAR(200) NOT NULL,
    sku_snapshot VARCHAR(80),
    unit_price_snapshot DECIMAL(14, 2) NOT NULL,
    currency_code CHAR(3) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    discount_snapshot DECIMAL(14, 2) NOT NULL DEFAULT 0,
    tax_rate_snapshot DECIMAL(8, 5),
    line_total_snapshot DECIMAL(14, 2) NOT NULL
);
```

Ở đây:

- `product_id` giữ liên kết tới sản phẩm hiện tại nếu sản phẩm vẫn còn.
- `product_name_snapshot` và `sku_snapshot` giữ mô tả tại thời điểm bán.
- `unit_price_snapshot`, `discount_snapshot`, `tax_rate_snapshot` và `line_total_snapshot` giữ điều kiện giao dịch đã áp dụng.
- `currency_code` xác định đơn vị tiền tệ, tránh diễn giải một con số tách rời đơn vị.
- Snapshot không tự động cập nhật khi danh mục sản phẩm thay đổi.

Không phải mọi trường của sản phẩm đều cần sao chép. Mô tả marketing dài, ảnh hiện tại hoặc số lượng tồn có thể không cần giữ trong từng dòng đơn. Chỉ lưu những thuộc tính cần để giải thích, thực hiện hoặc kiểm chứng giao dịch.

## 4. Snapshot địa chỉ và thông tin liên hệ

### 4.1. Địa chỉ khách hàng không nhất thiết là địa chỉ của đơn hàng

Khách hàng có thể có địa chỉ nhà, địa chỉ công ty, địa chỉ thanh toán và địa chỉ giao hàng. Một đơn hàng có thể giao tới địa chỉ khác với địa chỉ mặc định hiện tại.

Một mô hình đơn giản:

```sql
CREATE TABLE order_addresses (
    order_address_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    address_role VARCHAR(20) NOT NULL
        CHECK (address_role IN ('SHIPPING', 'BILLING')),
    recipient_name_snapshot VARCHAR(200) NOT NULL,
    phone_snapshot VARCHAR(40),
    address_line1_snapshot VARCHAR(250) NOT NULL,
    address_line2_snapshot VARCHAR(250),
    ward_snapshot VARCHAR(120),
    district_snapshot VARCHAR(120),
    city_snapshot VARCHAR(120) NOT NULL,
    postal_code_snapshot VARCHAR(30),
    country_code CHAR(2) NOT NULL
);
```

Bản chụp cho biết người nhận và địa chỉ được xác nhận cho đơn đó. Nếu khách chuyển nhà, lịch sử giao hàng không bị thay đổi.

### 4.2. Thông tin liên hệ có thể nhạy cảm

Snapshot địa chỉ/số điện thoại là dữ liệu cá nhân. Việc cần giữ bằng chứng giao dịch không có nghĩa được giữ mọi trường mãi mãi.

Cần xác định:

- Trường nào thật sự cần cho chứng từ, tranh chấp hoặc thực hiện nghĩa vụ.
- Có thể giữ mã vùng hoặc thông tin rút gọn thay vì toàn bộ dữ liệu không.
- Ai được truy cập snapshot.
- Thời hạn lưu theo mục đích và quy định áp dụng.
- Khi hết hạn, xóa, ẩn danh hoặc hạn chế truy cập như thế nào.
- Các bản sao ở log, backup, search index và data warehouse được xử lý ra sao.

Không sao chép email, số điện thoại và địa chỉ vào mọi bảng chỉ để tiện truy vấn.

### 4.3. Thông tin cần lấy hiện tại và thông tin cần giữ lịch sử

| Thuộc tính | Màn hình hồ sơ hiện tại | Đơn hàng đã hoàn tất |
|---|---|---|
| Tên hiển thị hiện tại | Đọc từ customer master | Có thể cần tên tại thời điểm giao dịch nếu chứng từ yêu cầu |
| Email đăng nhập hiện tại | Đọc từ customer master | Thường không cần snapshot nếu không liên quan giao dịch |
| Địa chỉ giao hàng | Dùng lựa chọn hiện tại khi tạo đơn mới | Giữ địa chỉ đã xác nhận cho đơn cũ |
| Số điện thoại người nhận | Dùng số hiện tại khi liên hệ chung | Giữ số được cung cấp cho lần giao nếu cần chứng minh |
| Trạng thái tài khoản | Đọc trạng thái hiện tại | Không sao chép vào đơn nếu không có yêu cầu lịch sử cụ thể |

Snapshot nên được thiết kế theo ngữ cảnh nghiệp vụ, không phải bằng cách sao chép toàn bộ bản ghi khách hàng.

## 5. Quy tắc thiết kế snapshot

### 5.1. Chỉ snapshot thuộc tính có ý nghĩa lịch sử

Hỏi từng thuộc tính:

1. Giá trị này có thể thay đổi sau khi sự kiện xảy ra không?
2. Nếu thay đổi, có cần biết giá trị cũ để giải thích sự kiện không?
3. Có nguồn chứng từ/nguồn xác nhận nào xác định giá trị tại thời điểm đó không?
4. Có thể tái tạo chính xác từ dữ liệu lịch sử khác không?
5. Việc lưu lại có mục đích và thời hạn hợp lệ không?

Nếu câu trả lời cho câu 2 là không, snapshot có thể không cần thiết.

### 5.2. Snapshot cần gắn với sự kiện và thời điểm

Một snapshot nên có liên kết tới ID của đơn hàng/giao dịch/sự kiện, thời điểm nghiệp vụ có hiệu lực, thời điểm hệ thống ghi nhận, phiên bản nguồn hoặc ID nguồn nếu có, đơn vị đo/tiền tệ/timezone/quy tắc làm tròn liên quan, nguồn tạo snapshot và phiên bản quy tắc áp dụng.

Nếu chỉ lưu `price = 25000000` mà không lưu currency, thời điểm và ngữ cảnh, giá trị có thể khó diễn giải về sau.

### 5.3. Snapshot phải bất biến theo quy tắc, không phải không bao giờ được sửa trong mọi tình huống

Thông thường, khi đơn đã xác nhận, các trường snapshot không được cập nhật tự động theo master data. Nhưng có thể có quy trình sửa sai có kiểm soát, ví dụ sửa lỗi nhập địa chỉ trước khi giao hoặc lập chứng từ điều chỉnh.

Khi cần sửa:

- Ghi lý do và người/tiến trình thực hiện.
- Lưu phiên bản trước/sau hoặc audit record.
- Phân biệt sửa lỗi với thay đổi nghiệp vụ mới.
- Không âm thầm ghi đè dữ liệu chứng từ đã phát hành.
- Dùng chứng từ điều chỉnh hoặc event mới khi quy định nghiệp vụ yêu cầu.

### 5.4. Không snapshot giá trị có thể tái tạo một cách đáng tin cậy nếu không cần giữ

Một số tổng hợp có thể tính lại từ order items, thuế và phí. Nhưng nếu quy tắc tính có thể thay đổi hoặc kết quả đã được khách chấp nhận, cần cân nhắc lưu cả kết quả đã chốt cùng các thành phần để giải thích.

Quyết định phụ thuộc mục đích chứng từ, độ chính xác cần tái hiện và khả năng tái tạo trong tương lai.

## 6. Dữ liệu dư thừa và các anomaly

### 6.1. Update anomaly

Nếu `current_phone` được sao chép ở 5 bảng, đổi số điện thoại cần cập nhật đủ 5 nơi. Nếu một nơi bị bỏ sót, hệ thống có hai số điện thoại cùng được coi là hiện tại.

### 6.2. Insert anomaly

Có thể không tạo được thông tin khách hàng nếu thiết kế bắt buộc phải tạo đơn hàng trước, hoặc phải tạo một bản sao sản phẩm ở nhiều bảng dù chưa có giao dịch nào.

### 6.3. Delete anomaly

Xóa một dòng đơn hàng có thể vô tình xóa luôn thông tin sản phẩm duy nhất còn lưu trong hệ thống nếu hai loại thông tin bị trộn trong cùng cấu trúc.

### 6.4. Snapshot không tự động là anomaly

Một dòng order item lặp tên sản phẩm và giá từ catalog có thể là snapshot cần thiết. Nó không phải lỗi chuẩn hóa nếu có ý nghĩa “giá và tên được chấp nhận trong giao dịch này”.

Ngược lại, nếu bảng báo cáo lưu `customer_current_phone` như bản sao trạng thái hiện tại nhưng không có version hay đồng bộ, đó có thể là duplication không kiểm soát.

### 6.5. Bảng so sánh

| Hiện tượng | Dấu hiệu | Rủi ro | Cách xử lý |
|---|---|---|---|
| Snapshot có chủ đích | Gắn với order/event và thời điểm | Có thể lưu quá nhiều dữ liệu nếu phạm vi rộng | Giữ trường cần thiết, đặt retention |
| Bản sao current state | Cùng thuộc tính hiện tại ở nhiều nơi | Update anomaly, drift | Chọn source of truth, đồng bộ hoặc bỏ bản sao |
| Cache | Có TTL/invalidating policy | Stale read | Có thể tái tạo và hết hạn |
| Materialized view | Dẫn xuất từ nguồn | Kết quả cũ khi chưa refresh | Lập lịch/trigger refresh và đối soát |
| Audit history | Append thay đổi và actor | Tăng dung lượng, quyền truy cập phức tạp | Partition/retention, kiểm soát truy cập |
| Replica | Sao chép theo protocol | Lag/failover risk | Theo dõi replication và consistency contract |

## 7. Chuẩn hóa và denormalization: dùng đúng mục đích

### 7.1. Normalization giảm lặp trạng thái chuẩn

Trong mô hình quan hệ, thông tin khách hàng hiện tại thường nằm ở một bảng customer; sản phẩm hiện tại ở product; đơn hàng tham chiếu bằng khóa ngoại.

Cách này giảm việc cập nhật cùng một thuộc tính ở nhiều nơi và giúp constraint bảo vệ quan hệ.

### 7.2. Denormalization có thể có chủ đích

Có thể sao chép dữ liệu để giảm số phép join cho workload đọc, lưu snapshot tại thời điểm nghiệp vụ, phục vụ search/read model, tổng hợp số liệu cho dashboard hoặc giữ dữ liệu ở service sở hữu bản ghi sự kiện.

Nhưng mỗi bản sao cần một lý do và một hợp đồng cập nhật.

### 7.3. Không dùng normalization để xóa lịch sử

Chuẩn hóa không có nghĩa chỉ lưu giá trị mới nhất. Nếu cần lịch sử, có thể dùng bảng history, version table, event log hoặc snapshot riêng. Việc tách lịch sử thành bảng riêng vẫn có thể duy trì mô hình dữ liệu chuẩn hóa.

### 7.4. Không dùng snapshot để thay thế master data

Nếu snapshot của địa chỉ đơn hàng được dùng để cập nhật hồ sơ khách hàng hiện tại, hệ thống có thể vô tình đưa một địa chỉ giao hàng cũ trở lại thành địa chỉ hiện tại. Snapshot là bằng chứng của sự kiện, không phải nguồn mặc định để ghi ngược master.

## 8. Hai loại thời gian: valid time và transaction time

Trong dữ liệu lịch sử, cần phân biệt hai câu hỏi:

- **Valid time:** thông tin có hiệu lực trong thế giới nghiệp vụ từ lúc nào đến lúc nào?
- **Transaction time:** database biết/ghi nhận thông tin đó từ lúc nào đến lúc nào?

Ví dụ khách chuyển địa chỉ có hiệu lực từ ngày 1 tháng Sáu, nhưng thông báo cho công ty vào ngày 4 tháng Sáu:

- Valid time bắt đầu ngày 1/6.
- Transaction time bắt đầu ngày 4/6.

Nếu chỉ lưu một `updated_at`, hệ thống có thể không trả lời được cả hai câu hỏi.

### 8.1. Bảng lịch sử hai thời gian ở mức khái niệm

```sql
CREATE TABLE customer_address_history (
    customer_id BIGINT NOT NULL,
    address_line1 VARCHAR(250) NOT NULL,
    city VARCHAR(120) NOT NULL,
    valid_from TIMESTAMP NOT NULL,
    valid_to TIMESTAMP,
    recorded_from TIMESTAMP NOT NULL,
    recorded_to TIMESTAMP,
    PRIMARY KEY (customer_id, valid_from, recorded_from)
);
```

Đây là mô hình minh họa; cần constraint hoặc logic transaction để ngăn các khoảng thời gian chồng lấn ngoài ý muốn và xác định cách xử lý dữ liệu đến muộn.

### 8.2. Sửa thông tin đến muộn

Nếu khách báo ngày 4/6 rằng địa chỉ đã thay đổi từ 1/6, hệ thống có thể cần ghi lại cả thời điểm hiệu lực và thời điểm tiếp nhận. Không nên sửa lịch sử mà xóa dấu vết rằng hệ thống chỉ biết thông tin vào ngày 4/6.

### 8.3. Truy vấn theo thời điểm

Một báo cáo có thể hỏi:

- Địa chỉ có hiệu lực vào ngày 2/6 là gì?
- Hệ thống đã biết địa chỉ nào vào ngày 2/6?
- Sau khi nhận thông tin muộn ngày 4/6, báo cáo lịch sử được hiệu chỉnh ra sao?

Đây là lý do mô hình temporal data hữu ích trong tài chính, bảo hiểm, nhân sự và quản lý hợp đồng.

## 9. Audit log, event history và temporal table

### 9.1. Audit log

Audit log ghi lại ai làm gì, khi nào, đối tượng nào và kết quả ra sao. Nó có thể cần actor ID, action, entity key, timestamp, request/correlation ID và before/after values theo chính sách.

Audit không nhất thiết là snapshot đầy đủ của toàn bộ bảng. Ghi mọi cột vào log có thể tăng dung lượng và sao chép PII không cần thiết.

### 9.2. Event history

Event history lưu các sự kiện có ý nghĩa nghiệp vụ, ví dụ:

- OrderPlaced.
- PriceConfirmed.
- PaymentAuthorized.
- ShipmentDispatched.
- AddressCorrectionApproved.

Event thường mô tả điều đã xảy ra, không chỉ ghi giá trị hiện tại. Consumer có thể xây dựng projection/read model từ chuỗi sự kiện.

Event log cần version schema, event ID, aggregate ID, event time, recorded time và quy tắc xử lý event trùng/đến sai thứ tự.

### 9.3. Temporal table

Một số DBMS cung cấp system-versioned temporal tables để lưu các phiên bản hàng theo transaction time. Tính năng và cú pháp khác nhau theo engine. Temporal table giúp truy vấn trạng thái mà database đã ghi nhận ở thời điểm trước đó, nhưng không tự biết thời điểm hiệu lực nghiệp vụ nếu ứng dụng không lưu riêng.

### 9.4. Slowly Changing Dimension (SCD)

Trong kho dữ liệu, SCD Type 1 ghi đè giá trị cũ khi không cần lịch sử. SCD Type 2 thêm phiên bản mới, giữ thời gian hiệu lực và đánh dấu bản ghi hiện tại. Một số mô hình còn dùng Type 3 để giữ một số giá trị trước đó trong cột riêng.

Chọn kiểu theo câu hỏi phân tích. Nếu cần báo cáo doanh thu theo phân khúc khách hàng tại thời điểm mua, SCD Type 2 hoặc snapshot dimension key có thể cần thiết. Nếu chỉ cần tên hiện tại, Type 1 có thể phù hợp.

## 10. Snapshot và event sourcing không giống nhau

### 10.1. Snapshot giao dịch

Snapshot giữ một tập thuộc tính tại một sự kiện cụ thể, ví dụ dòng hàng trong đơn. Nó thường được lưu cùng aggregate hoặc chứng từ.

### 10.2. Event sourcing

Event sourcing lưu chuỗi sự kiện làm nguồn sự thật cho trạng thái aggregate. Trạng thái hiện tại được dựng bằng cách áp dụng các event theo thứ tự hợp lệ.

Ví dụ:

1. AccountOpened.
2. MoneyDeposited.
3. MoneyWithdrawn.
4. AccountAddressChanged.

Event sourcing không chỉ là bật audit log. Nó yêu cầu thiết kế event schema, versioning, replay, idempotency, event ordering, projection và xử lý sửa sai.

### 10.3. Snapshot trong event sourcing

Khi event stream dài, có thể lưu snapshot trạng thái aggregate tại một version để giảm thời gian replay. Snapshot này là tối ưu hóa; event log vẫn là nguồn có thẩm quyền nếu kiến trúc xác định như vậy.

Phải lưu version/sequence của event cuối đã áp dụng. Nếu không, hệ thống có thể bỏ sót hoặc áp dụng lặp event khi khôi phục.

### 10.4. Khi nào không cần event sourcing?

Nếu chỉ cần vài trường lịch sử hoặc audit đơn giản, bảng history hoặc audit trail thường dễ vận hành hơn. Event sourcing làm tăng yêu cầu về schema evolution, replay, projection và debugging. Không chọn chỉ vì muốn “lưu mọi thứ”.

## 11. Snapshot, cache và materialized view

### 11.1. Cache là bản sao có thể tái tạo

Cache lưu dữ liệu để tăng tốc, thường có TTL, invalidation hoặc refresh. Nếu cache mất, hệ thống có thể nạp lại từ source of truth.

Cache thường không phải chứng từ lịch sử. Không dùng cache làm nơi duy nhất giữ thông tin giao dịch đã xác nhận.

### 11.2. Materialized view là kết quả dẫn xuất

Materialized view lưu kết quả của query để đọc nhanh. Nó có thể được refresh định kỳ hoặc incremental tùy DBMS. Kết quả có thể cũ so với nguồn.

Cần biết nguồn nào tạo ra view, lần refresh gần nhất, độ trễ cho phép, cách refresh thất bại và chạy lại, và có thể tái tạo từ nguồn hay không.

### 11.3. Read model và search index

Search index có thể chứa tên, địa chỉ hoặc trạng thái để tìm kiếm. Nó thường là projection từ nguồn khác và có thể trễ. Không nên coi search index là bản lịch sử pháp lý hoặc nguồn chuẩn cho dữ liệu giao dịch.

### 11.4. Phân loại trước khi xóa

Trước khi xóa một bản sao, hãy hỏi:

- Nó có thể tái tạo không?
- Có phải bằng chứng của một sự kiện không?
- Có consumer nào phụ thuộc không?
- Có cần giữ để đáp ứng hợp đồng hoặc quy định không?
- Xóa ở đây có đồng nghĩa xóa ở replica/cache/backup không?
- Có thể phát lại từ event/source sau này không?

Nếu chưa trả lời được, đừng xóa chỉ vì nhìn thấy dữ liệu lặp.

## 12. Đồng bộ bản sao và tránh drift

### 12.1. Chọn source of truth

Mỗi thuộc tính hoặc loại dữ liệu cần xác định nguồn có thẩm quyền. Ví dụ:

- Customer service sở hữu hồ sơ khách hiện tại.
- Catalog service sở hữu tên và giá niêm yết hiện tại.
- Order service sở hữu snapshot và trạng thái đơn.
- Payment service sở hữu trạng thái thanh toán theo hợp đồng với provider.

Không để nhiều service cùng ghi một thuộc tính mà không có quy tắc phân xử.

### 12.2. Version và timestamp

Bản sao trạng thái hiện tại nên có thông tin giúp phát hiện bản cũ:

- Source entity ID.
- Source version hoặc sequence.
- Source updated time.
- Ingested/replicated time.
- Event ID hoặc batch ID.
- Transformation version.

Timestamp đơn lẻ có thể không đủ vì đồng hồ các hệ thống lệch nhau và event có thể đến sai thứ tự. Version/sequence do nguồn cấp thường đáng tin hơn để xác định thứ tự thay đổi.

### 12.3. Idempotent update

Consumer có thể nhận cùng event nhiều lần. Dùng event ID/unique key và kiểm tra version để không áp dụng lặp hoặc làm trạng thái lùi.

Ví dụ một projection chỉ áp dụng event có version mới hơn version đã ghi nhận. Cần xác định cách xử lý event bị thiếu version, trùng version nhưng payload khác và event đến muộn.

### 12.4. Reconciliation

Đối soát định kỳ giúp tìm bản sao bị lệch:

- So số lượng theo khóa và phạm vi.
- Tìm key thiếu hoặc dư.
- So sánh version và checksum phù hợp.
- So sánh các trường hiện tại theo source of truth.
- Phân biệt lag bình thường với sai lệch kéo dài.
- Sửa bằng replay hoặc rebuild projection từ nguồn.
- Ghi nhận kết quả và theo dõi tái diễn.

Không đồng bộ ngược một snapshot lịch sử sang master hiện tại chỉ vì giá trị snapshot khác master. Chúng có thể đúng ở hai thời điểm khác nhau.

## 13. Thay đổi schema và nguồn gốc snapshot

### 13.1. Schema evolution

Tên sản phẩm có thể tách thành brand, model và display name. Khi schema nguồn đổi, snapshot cũ vẫn cần được hiểu theo schema lúc được tạo.

Có thể lưu snapshot schema/version, source system và source record ID, transformation/version của mapping, event type/version, mốc thời gian và đơn vị.

Không giả định dữ liệu lịch sử luôn có cấu trúc giống dữ liệu mới nhất.

### 13.2. Giữ raw payload hay chỉ snapshot đã chuẩn hóa?

Raw payload có thể hỗ trợ replay và audit nhưng thường chứa nhiều dữ liệu không cần thiết, định dạng không ổn định và thông tin nhạy cảm.

Chỉ giữ raw khi có mục đích, quyền truy cập, retention và quy trình xóa rõ. Nếu chỉ cần chứng minh các trường đã áp dụng, snapshot có cấu trúc và provenance có thể đủ.

### 13.3. Nguồn và quy tắc biến đổi

Một snapshot được tạo từ nhiều nguồn nên có lineage đủ để giải thích cách hình thành. Ví dụ giá cuối cùng gồm giá catalog, coupon, thuế, phí vận chuyển và quy tắc làm tròn. Lưu kết quả chốt cùng các thành phần cần thiết sẽ dễ giải thích hơn chỉ lưu một con số không có nguồn gốc.

## 14. Retention, quyền riêng tư và xóa dữ liệu lịch sử

### 14.1. Giữ lịch sử không đồng nghĩa giữ vô thời hạn

Mỗi loại snapshot/history cần mục đích lưu, cơ sở và thời hạn lưu phù hợp, phân loại dữ liệu cá nhân/nhạy cảm, người/role được truy cập, cách xử lý khi hết hạn, phạm vi các bản sao và backup, và cách ghi nhận việc xóa hoặc ẩn danh.

### 14.2. Xóa hay ẩn danh?

Nếu cần giữ tổng giá trị giao dịch nhưng không còn cần nhận dạng cá nhân, có thể xem xét ẩn danh hoặc tách dữ liệu nhận dạng khỏi chứng từ. Nhưng phải đánh giá liệu dữ liệu còn có thể tái nhận dạng qua khóa, địa chỉ, nội dung hoặc bảng liên kết khác không.

Pseudonymization thay thế định danh trực tiếp bằng mã nhưng vẫn có thể liên kết lại qua bảng mapping; không được coi là anonymization hoàn toàn.

### 14.3. Xóa một snapshot có thể ảnh hưởng chứng từ

Trước khi xóa, xác định nghĩa vụ lưu trữ và tác động tới hóa đơn/chứng từ, tranh chấp và bảo hành, kiểm toán, điều tra gian lận, báo cáo và đối soát, replica, warehouse, cache, search index, event log và backup.

Nếu có legal hold hoặc yêu cầu bảo toàn hợp lệ, xử lý theo chính sách. Không tự ý giữ hoặc xóa vượt ngoài mục đích và quy định áp dụng.

### 14.4. Không nhân bản PII chỉ để tiện truy vấn

Nếu nhiều bảng chỉ cần customer ID, hãy dùng ID và phân quyền truy cập master. Snapshot chỉ lưu trường thực sự cần tại thời điểm nghiệp vụ. Việc sao chép PII làm tăng số nơi cần kiểm soát, xóa, audit và bảo vệ.

## 15. Di chuyển từ mô hình sao chép dư thừa sang mô hình có chủ đích

Khi phát hiện cùng một thuộc tính hiện tại xuất hiện ở nhiều bảng:

1. Liệt kê tất cả bản sao và consumer.
2. Phân loại mỗi bản sao: snapshot, cache, projection, history hay duplicate current state.
3. Xác định source of truth và owner.
4. Kiểm tra bản sao có cần giữ cho lịch sử không.
5. Đo mức drift và các quy tắc cập nhật hiện tại.
6. Thiết kế schema/contract cho bản sao còn cần.
7. Thêm source ID, version, event time hoặc snapshot context khi phù hợp.
8. Xây backfill và reconciliation để chuẩn hóa dữ liệu cũ.
9. Chuyển consumer theo từng bước, có thể chạy song song và so kết quả.
10. Chỉ ngừng/xóa bản sao sau khi xác nhận không còn consumer và đã đáp ứng retention.
11. Theo dõi sau migration để phát hiện lỗi đồng bộ hoặc truy vấn bị ảnh hưởng.

Không xóa cột/bảng chỉ vì thấy lặp. Một cột có thể đang phục vụ hóa đơn, báo cáo hoặc tích hợp mà chưa được nhận diện.

## 16. Kiểm thử để bảo vệ ý nghĩa lịch sử

### 16.1. Kiểm thử thay đổi master data

- Tạo sản phẩm và đơn hàng.
- Thay đổi tên/giá sản phẩm.
- Đọc lại đơn cũ.
- Xác nhận snapshot vẫn giữ giá trị đã chốt.
- Xác nhận màn hình catalog vẫn hiển thị giá hiện tại.

### 16.2. Kiểm thử thay đổi địa chỉ

- Tạo đơn giao tới địa chỉ A.
- Khách cập nhật địa chỉ master thành B.
- Đọc đơn cũ và xác nhận địa chỉ snapshot vẫn là A.
- Tạo đơn mới và xác nhận mặc định mới có thể là B.

### 16.3. Kiểm thử đồng bộ projection

- Phát event version 5 rồi version 4.
- Gửi lặp event version 5.
- Mất ACK sau khi consumer ghi.
- Chạy lại consumer.
- Xác nhận projection không lùi version và không nhân đôi tác động.

### 16.4. Kiểm thử retention và xóa

- Xác định snapshot nào hết hạn.
- Kiểm tra legal hold và ngoại lệ.
- Xóa/ẩn danh đúng phạm vi.
- Xác minh replica, cache, search index và warehouse theo chính sách.
- Kiểm tra quy trình backup expiry/restore replay để dữ liệu đã xóa không bị tái xuất hiện ngoài ý muốn.

### 16.5. Bộ ca kiểm thử mẫu

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| S01 | Giá catalog thay đổi sau khi đặt hàng | Giá snapshot của đơn cũ không đổi |
| S02 | Tên sản phẩm đổi sau khi bán | Tên trên chứng từ lịch sử giữ đúng ngữ cảnh |
| S03 | Khách đổi địa chỉ | Đơn cũ giữ địa chỉ đã xác nhận |
| S04 | Tạo đơn mới sau đổi địa chỉ | Đơn mới dùng lựa chọn hiện tại theo quy trình |
| S05 | Master bị xóa/ẩn danh | Snapshot giao dịch tuân theo retention và policy |
| S06 | Event được gửi lặp | Projection không áp dụng hiệu ứng hai lần |
| S07 | Event đến sai thứ tự | Version cũ không ghi đè trạng thái mới |
| S08 | Cache hết hạn | Có thể tái tạo từ source of truth |
| S09 | Materialized view refresh trễ | Hiển thị freshness và cảnh báo theo SLA |
| S10 | Snapshot bị sửa thủ công | Audit/permission phát hiện và ghi nhận |
| S11 | Schema nguồn thay đổi | Snapshot cũ vẫn giải nghĩa được |
| S12 | Xóa dữ liệu cá nhân | Phạm vi bản sao và backup được xử lý theo chính sách |
| S13 | Reconciliation phát hiện drift | Sửa từ nguồn chuẩn, không ghi ngược snapshot |
| S14 | Migration bỏ cột trùng | Không còn consumer phụ thuộc trước khi xóa |

## 17. Ví dụ truy vấn: xem snapshot và master cạnh nhau

Một truy vấn có thể hiển thị giá tại thời điểm đặt hàng và giá hiện tại để hỗ trợ chăm sóc khách hàng:

```sql
SELECT
    oi.order_item_id,
    oi.product_id,
    oi.product_name_snapshot,
    oi.unit_price_snapshot,
    p.current_name,
    p.current_price,
    oi.currency_code
FROM order_items AS oi
LEFT JOIN products AS p
    ON p.product_id = oi.product_id
WHERE oi.order_id = :order_id;
```

Hai mức giá khác nhau không tự động là lỗi. Một là giá lịch sử đã chốt, một là giá niêm yết hiện tại. Giao diện nên gắn nhãn rõ để người dùng không hiểu nhầm.

### 17.1. Tìm snapshot thiếu provenance

```sql
SELECT order_id, order_item_id
FROM order_items
WHERE snapshot_created_at IS NULL
   OR source_version IS NULL;
```

Truy vấn này giả định schema có các cột metadata tương ứng. Với hệ thống thực, xác định trường provenance nào bắt buộc và có ngoại lệ hợp lệ nào.

### 17.2. Tìm bản sao trạng thái hiện tại bị lệch

Giả sử một read model sao chép số điện thoại hiện tại và lưu version nguồn:

```sql
SELECT
    r.customer_id,
    r.current_phone,
    c.current_phone AS source_phone,
    r.source_version,
    c.version AS source_version_now
FROM customer_read_model AS r
JOIN customers AS c
    ON c.customer_id = r.customer_id
WHERE r.source_version < c.version;
```

Kết quả chỉ chỉ ra read model có version cũ hơn. Nó không chứng minh projection bị hỏng; có thể chỉ đang lag trong giới hạn cho phép. So sánh với freshness SLA trước khi cảnh báo hoặc sửa.

### 17.3. Không so snapshot với master bằng phép bằng rồi tự sửa

Không chạy cập nhật hàng loạt để thay `unit_price_snapshot` bằng `products.current_price`. Điều đó sẽ viết lại lịch sử giao dịch. Nếu cần điều chỉnh chứng từ, dùng quy trình nghiệp vụ và audit riêng.

## 18. Checklist quyết định giữ hay xóa bản sao

Trước khi tạo hoặc xóa một bản sao dữ liệu, hãy trả lời:

- Bản sao này trả lời câu hỏi nghiệp vụ nào?
- Nó biểu diễn trạng thái hiện tại hay một sự kiện trong quá khứ?
- Có thời điểm hiệu lực và thời điểm ghi nhận không?
- Có source of truth rõ ràng không?
- Có thể tái tạo chính xác từ nguồn khác không?
- Nếu nguồn thay đổi, bản sao có phải giữ nguyên không?
- Ai được cập nhật và cơ chế đồng bộ là gì?
- Có version, event ID hoặc lineage để phát hiện drift không?
- Bản sao có chứa PII/secret hoặc dữ liệu nhạy cảm không?
- Có retention, access policy và quy trình xóa không?
- Consumer nào phụ thuộc vào bản sao?
- Nếu xóa, có ảnh hưởng báo cáo, hóa đơn, audit, backup hoặc replay không?
- Đã có kiểm thử thay đổi master, replay event và retention chưa?

Nếu bản sao giữ bằng chứng của một sự kiện đã xảy ra, hãy thiết kế nó như dữ liệu lịch sử. Nếu bản sao chỉ lặp trạng thái hiện tại, hãy xác định rõ source, version, đồng bộ và khả năng tái tạo; nếu không có lý do giữ, có thể loại bỏ sau khi kiểm tra dependency.

## 19. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao sai | Cách hiểu đúng |
|---|---|---|
| Một giá trị xuất hiện hai lần luôn là dư thừa | Có thể một bản là master, bản kia là snapshot lịch sử | Xác định vai trò và thời điểm |
| Luôn JOIN để lấy dữ liệu hiện tại khi xem đơn cũ | Giá trị master có thể đã đổi | Dùng snapshot cho thuộc tính giao dịch cần tái hiện |
| Snapshot là bản sao nên có thể cập nhật theo master | Sẽ viết lại sự kiện quá khứ | Bảo vệ snapshot theo quy tắc bất biến |
| Snapshot nghĩa là sao chép toàn bộ bản ghi nguồn | Tăng PII, dung lượng và phạm vi bảo vệ | Chỉ lưu trường cần thiết |
| Chuẩn hóa nghĩa là xóa mọi dữ liệu lặp | Có thể mất chứng từ/lịch sử | Tách master và history theo mục đích |
| Audit log thay thế mọi snapshot | Log có thể không đủ trường hoặc không tiện tái hiện chứng từ | Chọn mô hình theo câu hỏi cần trả lời |
| Cache và snapshot là một | Cache tái tạo được; snapshot giữ ngữ nghĩa lịch sử | Đặt retention và consistency khác nhau |
| Read replica phải giống primary tức thời | Async replication có lag | Định nghĩa staleness budget và read routing |
| Event sourcing chỉ là ghi audit | Nó còn là mô hình nguồn sự thật và replay | Chỉ dùng khi chấp nhận chi phí vận hành |
| Xóa master thì phải xóa mọi snapshot | Có thể còn nghĩa vụ chứng từ hoặc retention | Đánh giá mục đích, quyền và quy định trước |
| Bản sao mới nhất luôn là bản đúng | Timestamp có thể lệch hoặc nguồn không có thẩm quyền | Dùng owner và version/sequence |
| Chỉ cần giữ snapshot, không cần metadata | Không biết nguồn, thời điểm và đơn vị | Lưu provenance và context tối thiểu |

## 20. Quy trình lựa chọn mô hình dữ liệu

1. Xác định câu hỏi nghiệp vụ mà dữ liệu cần trả lời.
2. Phân loại thuộc tính thành current state, historical fact, audit/event, cache hoặc derived data.
3. Xác định source of truth và owner cho current state.
4. Viết invariant và thời điểm snapshot được chốt.
5. Chọn schema: foreign key, snapshot columns, history table, temporal table, event log hay projection.
6. Xác định valid time, transaction time, source version và provenance nếu cần.
7. Đặt quy tắc bất biến, quyền sửa và audit cho snapshot.
8. Đặt freshness/replication contract cho bản sao hiện tại.
9. Đặt retention, privacy, legal hold và deletion policy.
10. Kiểm thử thay đổi master, replay, out-of-order event, drift và restore.
11. Chuyển consumer và migration có kiểm soát.
12. Chỉ xóa dữ liệu cũ khi đã xác minh không còn dependency và đáp ứng retention.

```mermaid
flowchart TD
    A["Thuộc tính cần lưu"] --> B{"Cần tái hiện sự kiện quá khứ?"}
    B -->|"Có"| C["Historical snapshot / event / history"]
    B -->|"Không"| D{"Là trạng thái chuẩn hiện tại?"}
    D -->|"Có"| E["Master data / source of truth"]
    D -->|"Không"| F{"Có thể tái tạo từ nguồn?"}
    F -->|"Có"| G["Cache / materialized view / projection"]
    F -->|"Không"| H["Xác định mục đích, owner và retention"]
    C --> I["Gắn event, thời điểm, version và provenance"]
    E --> J["Quy định quyền ghi và khóa"]
    G --> K["Quy định refresh, lag và rebuild"]
    H --> L["Review trước khi lưu hoặc xóa"]
    I --> M["Kiểm thử lịch sử và retention"]
    J --> M
    K --> M
    L --> M
```

## 21. Bài tập tình huống

**Tình huống 1 — Giá sản phẩm thay đổi.** Đơn hàng tháng Ba tham chiếu product_id. Đến tháng Sáu, catalog đổi giá. Hóa đơn cũ phải hiển thị giá nào?

**Gợi ý:** giá đã chấp thuận trong giao dịch tháng Ba. Lưu unit price, currency và các thành phần giá cần thiết trong order item snapshot.

**Tình huống 2 — Địa chỉ đổi sau khi giao.** Khách chuyển nhà và cập nhật customer master. Có nên cập nhật địa chỉ của các đơn đã giao?

**Gợi ý:** không tự động. Đơn cũ cần giữ địa chỉ giao đã xác nhận; địa chỉ master dùng cho giao dịch mới.

**Tình huống 3 — Lặp số điện thoại.** Bảng customer, support ticket và marketing contact đều lưu current_phone nhưng mỗi bảng có thể cập nhật riêng. Đây là loại dữ liệu nào?

**Gợi ý:** nhiều bản sao current state không có source/version/sync rõ ràng. Chọn customer master làm nguồn chuẩn, các projection phải có hợp đồng đồng bộ hoặc bỏ bản sao không cần.

**Tình huống 4 — Snapshot quá rộng.** Nhóm sao chép toàn bộ customer row vào mỗi order, gồm email đăng nhập, ngày sinh và ghi chú nội bộ. Rủi ro là gì?

**Gợi ý:** PII bị nhân rộng, khó xóa và tăng phạm vi truy cập. Chỉ snapshot các trường cần cho thực hiện/chứng minh giao dịch.

**Tình huống 5 — Đơn hàng không có product_id.** Sản phẩm đã bị ngừng kinh doanh và catalog row được xóa. Có nên xóa order item snapshot?

**Gợi ý:** không. Có thể giữ product_id nullable hoặc tham chiếu archived identity theo mô hình, còn tên/SKU/giá snapshot giữ nội dung giao dịch theo retention.

**Tình huống 6 — Giá tổng khác tính lại.** Hóa đơn cũ có total 10.000.000 nhưng thuật toán thuế mới tính ra 10.200.000. Có nên cập nhật total cũ?

**Gợi ý:** không âm thầm. Lưu quy tắc/thuế đã áp dụng; nếu cần điều chỉnh, lập chứng từ điều chỉnh theo quy trình.

**Tình huống 7 — Event đến sai thứ tự.** Projection nhận CustomerAddressChanged version 8 rồi version 7. Hệ thống nên làm gì?

**Gợi ý:** không ghi version 7 đè version 8. Dùng sequence/version, idempotency và quy trình phát hiện event thiếu.

**Tình huống 8 — Snapshot và valid time.** Khách thông báo ngày 4/6 rằng địa chỉ đã đổi từ 1/6. Cần lưu những mốc nào?

**Gợi ý:** valid_from là ngày 1/6; recorded_from là ngày 4/6. Giữ dấu vết hệ thống chỉ biết thay đổi vào ngày 4/6.

**Tình huống 9 — Cache hết hạn.** Cache sản phẩm chứa giá cũ nhưng có TTL 30 giây và tái tạo được từ catalog. Có cần lưu cache như lịch sử không?

**Gợi ý:** không. Cache là bản sao tạm để tăng tốc; cần TTL/invalidation và không dùng nó làm chứng từ giao dịch.

**Tình huống 10 — Read model bị lag.** Read model customer có source_version 12, master đã version 14. Đây có chắc là dữ liệu hỏng?

**Gợi ý:** chưa. Có thể đang lag bình thường. So với freshness SLA, backlog và thời gian đồng bộ trước khi rebuild hoặc cảnh báo.

**Tình huống 11 — Xóa PII.** Khách yêu cầu xóa dữ liệu cá nhân nhưng hóa đơn có thời hạn lưu theo nghĩa vụ pháp lý. Có thể giữ toàn bộ snapshot không?

**Gợi ý:** cần đánh giá mục đích, căn cứ và thời hạn. Giữ phần bắt buộc, hạn chế truy cập, ẩn danh/xóa phần không còn cần và xử lý các bản sao theo chính sách.

**Tình huống 12 — Audit hay event sourcing?** Ứng dụng chỉ cần biết ai đổi trạng thái đơn và lúc nào. Có cần event sourcing không?

**Gợi ý:** chưa chắc. Audit/history table có thể đáp ứng với chi phí thấp hơn. Event sourcing chỉ phù hợp khi event stream là nguồn sự thật và hệ thống cần replay/projection.

**Tình huống 13 — Xóa bảng duplicate.** Một nhóm tìm thấy bảng customer_export_copy không còn ai nhớ dùng. Có thể xóa ngay không?

**Gợi ý:** chưa. Tìm dependency, job, report, downstream và retention; xác minh consumer không còn rồi mới migration/xóa có kiểm soát.

**Tình huống 14 — Snapshot bị sửa.** Nhân viên cập nhật địa chỉ snapshot của đơn cũ mà không có audit. Cần bổ sung gì?

**Gợi ý:** quyền sửa giới hạn, workflow correction, before/after audit, actor, reason và chứng từ điều chỉnh khi cần.

**Tình huống 15 — Event sourcing snapshot.** Aggregate snapshot ở version 100 nhưng event stream replay bắt đầu từ version 95. Rủi ro là gì?

**Gợi ý:** có thể áp dụng lặp event 95–100 lên trạng thái đã chứa chúng. Snapshot phải lưu sequence/version cuối đã áp dụng và replay chỉ tiếp tục từ version kế tiếp.

## Tổng kết

**Không phải mọi dữ liệu lặp lại đều là dư thừa.** Snapshot lịch sử giữ giá trị đã áp dụng cho một sự kiện như giá sản phẩm, thuế, điều khoản hoặc địa chỉ giao hàng. Master data mô tả trạng thái hiện tại; cache, replica và materialized view là các bản sao có cơ chế refresh hoặc tái tạo; audit/event history ghi lại thay đổi theo thời gian.

Thiết kế tốt phải chỉ rõ bản ghi nào là nguồn chuẩn, bản sao nào có mục đích, snapshot được chốt khi nào, dữ liệu có thể sửa theo quy trình nào và retention ra sao. Lưu provenance, version, valid time và transaction time khi cần để giải thích dữ liệu. Đừng đồng bộ snapshot cũ ngược vào master, cũng đừng xóa bản chụp chỉ vì thấy cùng giá trị ở bảng khác.

Trước khi xóa một bản sao, hãy kiểm tra consumer, chứng từ, audit, backup, replica, quyền riêng tư và thời hạn lưu. **Giữ đúng lịch sử cần thiết và loại bỏ bản sao trạng thái hiện tại không có chủ đích** giúp dữ liệu vừa đáng tin cậy theo thời gian, vừa dễ đồng bộ và vận hành.

