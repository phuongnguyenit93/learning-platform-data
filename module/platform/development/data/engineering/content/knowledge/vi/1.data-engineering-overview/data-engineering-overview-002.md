# Phân biệt hệ thống giao dịch, phân tích và phục vụ mô hình học máy

Một nền tảng dữ liệu có thể cùng lúc trả lời ba câu hỏi rất khác nhau: “Đơn hàng này đã được thanh toán chưa?”, “Doanh thu thuần tháng trước là bao nhiêu?” và “Có nên chấp nhận giao dịch đang diễn ra không?”. Cả ba đều dùng dữ liệu, nhưng khác về đơn vị xử lý, yêu cầu độ trễ, cách tổ chức lưu trữ và hậu quả khi dữ liệu sai.

Trong kỹ thuật dữ liệu, hiểu những khác biệt này giúp thiết kế kho dữ liệu, lakehouse và pipeline phù hợp. Nó cũng giúp xác định dbt, Spark, bộ điều phối, kiểm tra chất lượng và theo dõi nguồn gốc dữ liệu nên tham gia ở đâu, thay vì chọn công cụ trước khi hiểu bài toán.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt hệ thống xử lý giao dịch, hệ thống phân tích và hệ thống phục vụ mô hình học máy theo tải công việc thực tế.
- Giải thích vì sao một bản ghi đơn hàng, một bảng doanh thu và một tập đặc trưng mô hình cần hợp đồng dữ liệu khác nhau.
- Phân biệt dữ liệu huấn luyện với dữ liệu dùng khi suy luận trực tuyến, đồng thời nhận diện rò rỉ dữ liệu và sai lệch giữa huấn luyện với phục vụ.
- Phác thảo luồng dữ liệu từ nguồn nghiệp vụ đến báo cáo và mô hình, kèm các yêu cầu về độ mới, tính đúng và khả năng vận hành.

## 2. Ba loại hệ thống bắt đầu từ ba mục tiêu

### 2.1. Hệ thống giao dịch: thực hiện và ghi nhận hành động nghiệp vụ

Hệ thống xử lý giao dịch trực tuyến, thường gọi là **OLTP** — Online Transaction Processing — hỗ trợ các thao tác như tạo đơn hàng, trừ tồn kho, ghi nhận thanh toán hoặc cập nhật địa chỉ giao hàng.

Một thao tác thường đọc hoặc ghi một lượng nhỏ bản ghi, nhưng có thể xảy ra đồng thời với rất nhiều thao tác khác. Mục tiêu là thực hiện đúng quy tắc nghiệp vụ và phản hồi đủ nhanh để người dùng hoặc dịch vụ tiếp tục làm việc.

Ví dụ, khi thanh toán thành công, ứng dụng cần chuyển trạng thái đơn hàng từ `PENDING` sang `PAID`. Nếu cùng một thông báo thanh toán được gửi lại, hệ thống phải xử lý sao cho không ghi nhận thanh toán hai lần. Khóa giao dịch, ràng buộc duy nhất và cơ chế xử lý lặp an toàn đều có thể tham gia vào việc bảo vệ quy tắc này.

Một hệ thống giao dịch thường là nguồn có thẩm quyền đối với một miền nghiệp vụ cụ thể. Cơ sở dữ liệu thanh toán quyết định trạng thái thanh toán; kho phân tích có thể có bản sao trạng thái đó, nhưng bản sao cập nhật chậm không nên được dùng để xác nhận lại một giao dịch đang diễn ra.

### 2.2. Hệ thống phân tích: tổng hợp và giải thích hoạt động

Hệ thống xử lý phân tích trực tuyến, thường gọi là **OLAP** — Online Analytical Processing — phục vụ truy vấn qua nhiều bản ghi và nhiều khoảng thời gian. Những câu hỏi điển hình gồm:

- Doanh thu thuần theo tháng, khu vực và kênh bán là bao nhiêu?
- Tỷ lệ khách quay lại thay đổi thế nào sau một chiến dịch?
- Nhóm sản phẩm nào có tỷ lệ hoàn tiền tăng bất thường?

Một truy vấn có thể quét hàng triệu hoặc hàng tỷ dòng, nối nhiều bảng và tính các phép tổng hợp. Dữ liệu thường cần được tích hợp từ nhiều nguồn, làm sạch, chuẩn hóa định nghĩa và lưu đủ lịch sử để giải thích kết quả.

Data warehouse và lakehouse có thể đảm nhiệm vai trò này. Sự khác nhau về định dạng tệp, giao thức bảng hay cơ chế quản trị không làm thay đổi mục tiêu chính: tạo dữ liệu có ý nghĩa thống nhất và hỗ trợ truy vấn phân tích hiệu quả.

### 2.3. Hệ thống phục vụ mô hình học máy: cung cấp dự đoán để ra quyết định

Hệ thống phục vụ mô hình nhận dữ liệu đầu vào, chạy mô hình và trả về dự đoán, điểm số, xếp hạng hoặc một đầu ra khác. Ví dụ:

- Dự đoán khả năng một giao dịch là gian lận.
- Xếp hạng sản phẩm theo mức độ phù hợp với một người dùng.
- Dự báo nhu cầu từng sản phẩm cho ngày hôm sau.

Cần phân biệt hai phần của vòng đời học máy:

| Phần | Mục tiêu | Ví dụ |
|---|---|---|
| Chuẩn bị dữ liệu và huấn luyện | Học quy luật từ dữ liệu lịch sử, đánh giá và tạo phiên bản mô hình | Tạo tập giao dịch có nhãn gian lận rồi huấn luyện mô hình |
| Phục vụ suy luận | Dùng phiên bản mô hình đã chọn để tạo đầu ra cho dữ liệu mới | Tính điểm rủi ro khi một giao dịch vừa đến |

Phục vụ mô hình có thể diễn ra **theo lô** hoặc **trực tuyến**. Dự báo nhu cầu hằng đêm không cần một API phản hồi trong vài chục mili giây. Ngược lại, chấm điểm gian lận trong luồng thanh toán phải đáp ứng ngân sách độ trễ của chính luồng thanh toán đó.

Điểm dự đoán cũng không tự trở thành quyết định nghiệp vụ. Một dịch vụ có thể kết hợp điểm rủi ro, ngưỡng chấp nhận, hạn mức và quy tắc tuân thủ để quyết định cho phép, từ chối hay yêu cầu xác minh bổ sung.

## 3. So sánh theo tải công việc, không chỉ theo sản phẩm

| Tiêu chí | Giao dịch | Phân tích | Phục vụ mô hình |
|---|---|---|---|
| Mục tiêu chính | Thực hiện thao tác nghiệp vụ đúng | Tổng hợp, khám phá và giải thích dữ liệu | Tạo dự đoán phục vụ quyết định |
| Đơn vị xử lý thường gặp | Một giao dịch, một khóa hoặc một nhóm bản ghi liên quan | Tập dữ liệu, nhiều nhóm và nhiều khoảng thời gian | Một yêu cầu suy luận hoặc một lô đối tượng |
| Kiểu đọc | Tra cứu chọn lọc theo khóa, chỉ mục | Quét, nối, lọc và tổng hợp | Lấy đầu vào và đặc trưng; có thể tra cứu theo khóa |
| Kiểu ghi | Thêm, sửa, xóa trạng thái nghiệp vụ | Nạp dữ liệu, cập nhật tăng dần, xây lại phân vùng hoặc mô hình dữ liệu | Cập nhật đặc trưng, lưu phiên bản mô hình, ghi dự đoán |
| Dữ liệu lịch sử | Theo nhu cầu nghiệp vụ và kiểm toán | Thường cần lịch sử dài, dữ liệu tích hợp nhiều nguồn | Cần lịch sử đúng thời điểm để huấn luyện và đối chiếu |
| Ưu tiên nổi bật | Tính đúng của giao dịch, kiểm soát đồng thời, độ trễ | Tính đúng của định nghĩa, khả năng quét và chi phí | Độ trễ, tính sẵn sàng, độ mới đặc trưng và chất lượng đầu ra |
| Hậu quả lỗi điển hình | Trừ tiền hai lần, bán vượt tồn kho | Báo cáo sai, quyết định kinh doanh sai | Dự đoán suy giảm hoặc quyết định tự động sai |

Đây là các đặc trưng phổ biến, không phải ranh giới tuyệt đối. Một nền tảng có thể hỗ trợ nhiều tải công việc; một dịch vụ giao dịch có thể gọi mô hình ngay trong đường xử lý yêu cầu. Tuy nhiên, các phần đó vẫn cần hợp đồng và cách đo riêng.

Ví dụ, cơ sở dữ liệu quan hệ có thể chạy báo cáo tốt ở quy mô nhỏ. Khi truy vấn tổng hợp bắt đầu cạnh tranh CPU, bộ nhớ, I/O hoặc khóa với giao dịch, cần cân nhắc bản sao đọc, kho phân tích hoặc cơ chế tách tài nguyên. Không có quy tắc rằng mọi báo cáo đều phải đi qua một hệ thống mới ngay từ đầu.

## 4. Vì sao hệ thống giao dịch được thiết kế như vậy?

### 4.1. Tính đúng nằm ở quy tắc nghiệp vụ

Giả sử có hai bảng:

```text
orders(order_id, customer_id, status, total_amount)
payments(payment_id, order_id, payment_status, amount)
```

Một quy tắc có thể là: cùng một `payment_id` chỉ được ghi nhận một lần. Một quy tắc khác là: số tiền thanh toán hợp lệ phải phù hợp với chính sách của đơn hàng.

Giao dịch cơ sở dữ liệu thường được giải thích bằng ACID:

- **Atomicity — tính nguyên tử:** các thay đổi trong phạm vi giao dịch cùng thành công hoặc cùng bị hủy.
- **Consistency — tính nhất quán:** giao dịch hợp lệ duy trì những ràng buộc được hệ thống thực thi.
- **Isolation — tính cô lập:** các giao dịch đồng thời tương tác theo mức cô lập đã chọn.
- **Durability — tính bền vững:** dữ liệu đã cam kết được bảo vệ theo bảo đảm của hệ thống lưu trữ.

ACID không tự hiểu mọi quy tắc kinh doanh. Nếu ứng dụng không kiểm tra đúng hạn mức hoặc không đặt đúng ràng buộc, cơ sở dữ liệu vẫn có thể lưu một trạng thái không phù hợp với mong muốn nghiệp vụ. Tương tự, một giao dịch ACID trong một cơ sở dữ liệu không tự bao phủ thanh toán ở một nhà cung cấp bên ngoài; luồng liên dịch vụ cần thiết kế phối hợp và xử lý lỗi riêng.

### 4.2. Tổ chức dữ liệu phục vụ tra cứu và cập nhật chọn lọc

Mô hình chuẩn hóa thường giúp hạn chế lặp dữ liệu và làm rõ quan hệ giữa các thực thể. Chỉ mục hỗ trợ những truy vấn như tìm đơn hàng theo `order_id` hoặc tìm các đơn gần đây của một khách hàng.

Lưu trữ theo hàng thường phù hợp khi ứng dụng cần nhiều thuộc tính của một số ít bản ghi. Tuy nhiên, lựa chọn vật lý phụ thuộc công nghệ và tải cụ thể; không nên suy ra rằng mọi hệ thống giao dịch đều bắt buộc dùng cùng một kiểu lưu trữ.

Để đánh giá hệ thống này, có thể đo số giao dịch mỗi giây, tỷ lệ lỗi, độ trễ p95/p99, thời gian chờ khóa và mức tranh chấp tài nguyên. p95 là phân vị 95 của độ trễ quan sát được trong một tập yêu cầu; nó phản ánh phần đuôi phân phối tốt hơn một giá trị trung bình đơn lẻ, nhưng vẫn cần xem cùng p99 và tỷ lệ lỗi.

## 5. Vì sao hệ thống phân tích cần cấu trúc khác?

### 5.1. Cùng dữ liệu nguồn, đơn vị phân tích có thể khác

Bảng `orders` không nhất thiết là đơn vị đúng để phân tích sản phẩm. Một đơn có nhiều mặt hàng; nếu cộng tiền đơn sau khi nối với từng mặt hàng, doanh thu có thể bị nhân lên.

Một bảng sự kiện phân tích cần khai báo rõ **grain**, tức mỗi dòng đại diện cho điều gì. Ví dụ:

```text
fact_order_line
- order_line_id: khóa của dòng hàng
- order_id: đơn hàng chứa dòng hàng
- product_id: sản phẩm
- customer_id: khách hàng
- order_date: ngày đặt hàng theo quy ước đã thống nhất
- quantity: số lượng
- gross_amount: tiền hàng trước điều chỉnh
- discount_amount: phần giảm giá phân bổ cho dòng hàng
- refund_amount: số tiền hoàn được phân bổ cho dòng hàng
```

Ở đây, grain là một dòng hàng trong đơn. Khi thêm hoàn tiền, cần quy định rõ nguồn, cách phân bổ và thời điểm ghi nhận. Nếu bảng hoàn tiền chứa nhiều sự kiện cho một dòng hàng, phải tổng hợp đúng cấp độ trước khi nối để tránh nhân bản dòng.

### 5.2. Phân tích cần định nghĩa và thời gian rõ ràng

“Doanh thu tháng này” có thể mang nhiều nghĩa: đơn được tạo trong tháng, tiền thu được trong tháng hoặc doanh thu sau hoàn tiền được ghi nhận trong tháng. Cả ba đều có thể là chỉ tiêu hợp lệ, nhưng không thể dùng thay nhau mà không đổi ý nghĩa.

Hợp đồng dữ liệu cho một chỉ tiêu cần nêu:

- Những trạng thái và loại giao dịch nào được tính.
- Tiền tệ, cách xử lý tỷ giá và đơn vị lưu trữ.
- Mốc thời gian dùng để phân nhóm, múi giờ và quy tắc chốt kỳ.
- Cách xử lý hủy, hoàn tiền, sự kiện đến muộn và điều chỉnh lịch sử.
- Mức độ mới dự kiến, chủ sở hữu và nơi tra cứu nguồn gốc.

Một truy vấn minh họa trên dữ liệu đã được chuẩn hóa định nghĩa có thể là:

```sql
SELECT
    order_date,
    SUM(gross_amount - discount_amount - refund_amount) AS net_amount
FROM fact_order_line
GROUP BY order_date;
```

Truy vấn này chỉ đúng với hợp đồng đã nêu của bảng. Nếu mục tiêu là báo cáo dòng tiền theo ngày hoàn tiền thực tế, một bảng gắn toàn bộ điều chỉnh về `order_date` không tự đáp ứng được mục tiêu đó.

### 5.3. Quét dữ liệu lớn cần tối ưu riêng

Lưu trữ theo cột thường giúp đọc những cột cần thiết và nén dữ liệu tốt cho truy vấn phân tích. Phân vùng có thể giúp giảm phạm vi dữ liệu phải đọc nếu điều kiện truy vấn phù hợp. Mô hình sao với bảng sự kiện và bảng chiều hỗ trợ nhiều cách tổng hợp quen thuộc.

Những kỹ thuật này có đánh đổi. Quá nhiều phân vùng nhỏ có thể làm tăng chi phí quản lý; quá nhiều bảng tổng hợp có thể làm tăng chi phí cập nhật và nguy cơ lệch định nghĩa. Cần đo lượng dữ liệu được quét, thời gian chạy, mức đồng thời và chi phí thực tế trước khi tối ưu.

Đối với lakehouse, việc dữ liệu nằm trong các tệp dùng chung không có nghĩa mọi tải công việc có thể cùng đọc, ghi tùy ý mà không điều phối. Cơ chế giao dịch bảng, quản lý schema, tối ưu tệp và cô lập tài nguyên vẫn là những phần của thiết kế.

## 6. Dữ liệu cho học máy có thêm yêu cầu về thời điểm

### 6.1. Đặc trưng, nhãn và khóa thực thể

Trong bài toán chấm điểm gian lận:

- **Thực thể:** khách hàng, tài khoản, thiết bị hoặc giao dịch.
- **Đặc trưng:** thông tin đầu vào như số giao dịch trước đó trong 24 giờ, tuổi tài khoản hoặc giá trị giao dịch hiện tại.
- **Nhãn:** kết quả cần học, chẳng hạn giao dịch được xác nhận gian lận theo một quy trình và thời hạn quan sát đã quy định.
- **Thời điểm dự đoán:** lúc hệ thống phải đưa ra điểm số.

Một tập huấn luyện có thể gồm một dòng cho mỗi giao dịch cần chấm điểm:

```text
transaction_id
customer_id
prediction_time
amount
prior_transaction_count_24h
account_age_days
fraud_label
label_observed_at
```

`fraud_label` có thể chỉ được biết sau nhiều ngày. Dùng nó làm mục tiêu huấn luyện là bình thường nếu dữ liệu đã đủ thời gian quan sát. Dùng kết quả điều tra tương lai làm đầu vào khi dự đoán một giao dịch quá khứ lại là rò rỉ thông tin.

### 6.2. Đúng theo thời điểm: chỉ dùng dữ liệu có thể biết khi dự đoán

Giả sử cần tái tạo dự đoán lúc 10:00 ngày 12/05:

| Thông tin | Thời điểm xảy ra | Thời điểm hệ thống nhận được | Có thể dùng ở 10:00? |
|---|---|---|---|
| Giao dịch trước đó của khách | 09:30 | 09:31 | Có, nếu đã đi qua pipeline và sẵn sàng ở nơi phục vụ |
| Giao dịch từ nguồn cập nhật chậm | 09:50 | 10:05 | Không |
| Kết luận điều tra giao dịch hiện tại | Sau ngày dự đoán | Sau ngày dự đoán | Không |

Thời điểm sự kiện xảy ra và thời điểm dữ liệu sẵn sàng sử dụng là hai khái niệm khác nhau. Nếu huấn luyện dùng tất cả sự kiện có `event_time < prediction_time`, nhưng bỏ qua việc một số sự kiện chỉ được nhận sau đó, mô hình vẫn có thể nhìn thấy thông tin không tồn tại trong điều kiện phục vụ thực tế.

**Point-in-time correctness** là yêu cầu tái tạo thông tin phù hợp với thời điểm cần dự đoán. Tùy kiến trúc, điều này đòi hỏi lưu phiên bản đặc trưng, thời điểm sự kiện, thời điểm tiếp nhận và/hoặc thời điểm giá trị đặc trưng trở nên khả dụng. Nếu hệ thống chỉ lưu giá trị hiện tại của mỗi khách hàng, việc tái dựng tập huấn luyện quá khứ một cách tin cậy có thể không còn khả thi.

### 6.3. Huấn luyện và phục vụ phải hiểu đặc trưng giống nhau

Một sai lệch thường gặp là tập huấn luyện tính “số giao dịch 24 giờ” theo một cách, trong khi dịch vụ trực tuyến dùng cách khác. Nguyên nhân có thể là:

- Khác biên cửa sổ thời gian hoặc múi giờ.
- Một bên tính cả giao dịch bị hủy, bên kia loại bỏ.
- Một bên tính cả giao dịch đang chấm điểm, bên kia chỉ tính giao dịch trước đó.
- Khác cách xử lý giá trị thiếu, giá trị mặc định hoặc kiểu dữ liệu.
- Dữ liệu trực tuyến bị trễ, mất sự kiện hoặc cập nhật sai thứ tự.

Đây là các dạng **training-serving skew**. Giải pháp cần kết hợp định nghĩa đặc trưng dùng chung, kiểm tra tương đương giữa hai đường xử lý, quản lý phiên bản và đối chiếu dữ liệu thực tế. Một feature store có thể hỗ trợ quản lý đặc trưng, nhưng không tự bảo đảm tính đúng nếu dữ liệu đầu vào hoặc quy tắc thời gian sai.

### 6.4. Online và offline phục vụ những cách truy cập khác nhau

Một kho đặc trưng **offline** thường tối ưu cho đọc lịch sử và tạo tập dữ liệu lớn phục vụ huấn luyện hoặc suy luận theo lô. Một kho đặc trưng **online** thường tối ưu tra cứu nhanh theo khóa thực thể, ví dụ lấy các đặc trưng mới nhất có hiệu lực cho `customer_id`.

Không phải bài toán nào cũng cần cả hai kho, và không phải kho phân tích nào cũng cần chuyển dữ liệu sang kho online. Với dự báo nhu cầu hằng đêm, có thể đọc dữ liệu từ warehouse hoặc lakehouse, chạy suy luận theo lô rồi ghi kết quả vào bảng phục vụ nghiệp vụ.

Đối với suy luận trực tuyến, tổng độ trễ gồm nhiều phần:

```text
độ trễ đầu cuối = nhận yêu cầu + lấy đặc trưng + tiền xử lý
                 + chạy mô hình + áp dụng quy tắc + trả kết quả
```

Do đó, mô hình chạy trong 5 ms chưa có nghĩa API sẽ đáp ứng trong 5 ms. Cần đo ở mức đầu cuối và theo từng thành phần. Các phân vị của từng thành phần cũng không thể cộng cơ học để suy ra đúng phân vị của tổng.

## 7. Một kiến trúc liên kết cả ba loại hệ thống

Ví dụ dưới đây là tình huống minh họa của một nền tảng thương mại điện tử:

```mermaid
flowchart TD
    A[Ứng dụng bán hàng] --> B[(Cơ sở dữ liệu giao dịch)]
    B -->|CDC hoặc sự kiện nghiệp vụ| C[Luồng tiếp nhận dữ liệu]
    C --> D[(Vùng dữ liệu gốc)]
    D --> E[Làm sạch và biến đổi]
    E --> F[(Warehouse hoặc lakehouse)]
    F --> G[Báo cáo và phân tích]
    F --> H[Tạo dữ liệu huấn luyện đúng thời điểm]
    H --> I[Huấn luyện và đánh giá mô hình]
    I --> J[Quản lý phiên bản mô hình]
    C --> K[Tính đặc trưng liên tục]
    K --> L[(Kho đặc trưng online)]
    A --> M[Dịch vụ suy luận]
    L --> M
    J --> M
    M --> A
    M --> N[Nhật ký dự đoán và kết quả thực tế]
    N --> D
```

Sơ đồ diễn tả luồng logic, không bắt buộc mỗi ô phải là một sản phẩm riêng. Các đường dữ liệu còn cần phân quyền, định nghĩa schema, theo dõi chất lượng và xử lý lỗi.

### 7.1. Từ nguồn giao dịch đến nền tảng dữ liệu

Có thể tiếp nhận dữ liệu theo lô, qua CDC — Change Data Capture — hoặc qua sự kiện nghiệp vụ. CDC ghi nhận thay đổi dữ liệu; sự kiện nghiệp vụ mô tả một điều có ý nghĩa trong miền nghiệp vụ. Hai cách có thể bổ sung nhau nhưng không tự tương đương về ngữ nghĩa.

Ví dụ, một bản cập nhật trạng thái trong bảng đơn hàng cho biết trạng thái đã đổi. Sự kiện `PaymentCaptured` có thể mang hợp đồng riêng về việc tiền đã được thu, định danh thanh toán và khả năng phát lại. Khi chọn nguồn, kỹ sư dữ liệu cần biết loại đảm bảo nào thực sự được cung cấp.

Hệ thống tiếp nhận cần xử lý các tình huống như phát lại, bản ghi trùng, sự kiện đến muộn, xóa và thay đổi schema. Không nên mặc định rằng một hàng đợi hoặc một công cụ biến đổi tự tạo ra bảo đảm “đúng một lần” cho toàn bộ chuỗi. Muốn kết quả không bị nhân đôi khi chạy lại, thường cần khóa định danh ổn định, checkpoint, cơ chế ghi phù hợp và logic xử lý lặp an toàn.

### 7.2. Biến đổi và điều phối

Trong phạm vi kỹ thuật dữ liệu:

- **dbt** có thể tổ chức các phép biến đổi dựa trên SQL, quản lý phụ thuộc mô hình, kiểm tra dữ liệu và tài liệu cho những môi trường được hỗ trợ.
- **Spark** có thể xử lý biến đổi phân tán trên dữ liệu lớn; lựa chọn chế độ theo lô hoặc xử lý luồng phụ thuộc bài toán và thiết kế thực tế.
- **Bộ điều phối** quản lý lịch chạy, phụ thuộc, retry, backfill và trạng thái tác vụ.
- **DataOps** đặt các thay đổi pipeline trong quy trình quản lý phiên bản, kiểm thử, triển khai, quan sát và xử lý sự cố.

Không nên suy luận “có nhiều dữ liệu nên phải dùng Spark” hoặc “đã có SQL nên không cần điều phối”. Quyết định cần dựa vào kích thước dữ liệu, thời gian hoàn thành yêu cầu, khả năng của nền tảng hiện có, chi phí và năng lực vận hành.

## 8. Chất lượng dữ liệu và vận hành: mỗi hệ thống đo điều gì?

### 8.1. Chia nhỏ hợp đồng thành các điều kiện có thể kiểm tra

| Hệ thống hoặc đầu ra | Ví dụ điều kiện cần bảo vệ | Ví dụ cách phát hiện lỗi |
|---|---|---|
| Giao dịch thanh toán | `payment_id` không bị ghi nhận trùng; chuyển trạng thái hợp lệ | Ràng buộc dữ liệu, kiểm tra quy tắc nghiệp vụ, đối soát |
| Bảng doanh thu | Grain không bị nhân bản; tiền tệ và trạng thái tính doanh thu đúng | Kiểm tra khóa, kiểm tra phép nối, đối soát tổng với nguồn |
| Đặc trưng mô hình | Giá trị đúng phiên bản và đúng thời điểm; độ mới trong giới hạn | Kiểm tra thời gian, tỷ lệ thiếu, đối chiếu offline/online |
| Dịch vụ suy luận | Nhận đúng schema, trả đầu ra hợp lệ trong ngân sách độ trễ | Kiểm tra hợp đồng API, tỷ lệ lỗi, phân vị độ trễ |
| Mô hình đang phục vụ | Chất lượng đáp ứng mục tiêu trên dữ liệu thực | Đánh giá khi có nhãn, giám sát phân phối và kết quả nghiệp vụ |

Một pipeline chạy thành công chỉ chứng minh rằng tác vụ hoàn tất theo điều kiện của nó. Nó chưa chứng minh dữ liệu đủ dòng, doanh thu đúng hay đặc trưng còn mới.

### 8.2. Độ trễ truy vấn khác độ mới dữ liệu

Một dashboard có thể mở trong 300 ms nhưng hiển thị dữ liệu của hôm qua. Một API mô hình có thể phản hồi trong 40 ms nhưng dùng đặc trưng cũ hai giờ. Vì vậy, cần tách:

- **Độ trễ xử lý yêu cầu:** từ lúc nhận yêu cầu đến lúc có kết quả.
- **Độ mới dữ liệu:** dữ liệu phản ánh hoạt động nguồn gần đến đâu, theo mốc đo đã thống nhất.
- **Tính đầy đủ:** dữ liệu kỳ vọng đã đến đủ hay chưa, kể cả dữ liệu đến muộn.

Ví dụ một SLO minh họa có thể là: “99% sự kiện thanh toán đã cam kết ở nguồn xuất hiện trong bảng chuẩn hóa trong vòng 5 phút, đo trong một tuần”. Để đo được, cần xác định rõ thời điểm bắt đầu, thời điểm dữ liệu khả dụng ở đích và cách tính sự kiện bị thiếu; không được loại những sự kiện mất hoàn toàn khỏi mẫu số rồi kết luận độ mới tốt.

Với suy luận trực tuyến, có thể đặt một SLO khác: “95% yêu cầu hợp lệ trả về trong 80 ms, đồng thời tỷ lệ lỗi dưới ngưỡng đã thống nhất”. Các con số ở đây chỉ minh họa cách phát biểu yêu cầu, không phải chuẩn chung cho mọi hệ thống.

### 8.3. Theo dõi nguồn gốc để giải thích sự thay đổi

Lineage cho biết một cột, một bảng, một đặc trưng hoặc một dự đoán bắt nguồn từ đâu và đã đi qua các phép biến đổi nào. Trong một sự cố, cần lần được chuỗi như:

```text
bảng thanh toán nguồn
→ lần tiếp nhận hoặc khoảng sự kiện
→ phiên bản phép biến đổi
→ bảng sự kiện phân tích
→ định nghĩa đặc trưng
→ phiên bản mô hình
→ dự đoán và phiên bản quy tắc quyết định
```

Không nhất thiết lưu mọi thông tin nhạy cảm trong nhật ký. Thiết kế cần có định danh để đối chiếu, chính sách truy cập, thời hạn lưu giữ và cơ chế xử lý dữ liệu cá nhân phù hợp với yêu cầu thực tế.

### 8.4. Dữ liệu đến muộn dẫn đến các cách xử lý khác nhau

Một khoản hoàn tiền đến muộn có thể yêu cầu tính lại bảng tổng hợp và cập nhật báo cáo. Một sự kiện giao dịch đến muộn có thể cần cập nhật đặc trưng cho các yêu cầu tương lai, nhưng không được âm thầm thay đổi nhật ký đầu vào của một dự đoán đã phát ra.

Khi sửa dữ liệu lịch sử hoặc backfill, cần xác định đầu ra nào được tái tạo, đầu ra nào phải giữ để kiểm toán và liệu thay đổi có được phép đẩy sang kho online hay không. Chẳng hạn, backfill dữ liệu cũ không được ghi đè đặc trưng mới bằng giá trị có thời điểm hiệu lực cũ hơn chỉ vì tác vụ backfill hoàn tất sau.

## 9. Quyết định thiết kế qua một tình huống cụ thể

Một cửa hàng trực tuyến có các yêu cầu giả định sau:

| Yêu cầu | Điều kiện minh họa | Hướng thiết kế ban đầu |
|---|---|---|
| Tạo đơn và xác nhận tồn kho | Phải giữ đúng quy tắc đặt hàng khi nhiều người mua cùng lúc | Hệ thống giao dịch với kiểm soát đồng thời và ràng buộc nghiệp vụ |
| Báo cáo doanh thu theo ngày | Dữ liệu cập nhật mỗi 15 phút; cần so sánh hai năm | Warehouse hoặc lakehouse với dữ liệu lịch sử và định nghĩa chỉ tiêu |
| Dự báo lượng bán ngày mai | Có kết quả trước 06:00 mỗi ngày | Pipeline dữ liệu và suy luận theo lô |
| Chấm điểm gian lận lúc thanh toán | Ngân sách tổng cho bước chấm điểm là 80 ms; đặc trưng số lần giao dịch không cũ quá 2 phút | Dịch vụ suy luận và đường cập nhật đặc trưng phù hợp |

Với yêu cầu cuối, cần tiếp tục trả lời: khi thiếu đặc trưng hoặc mô hình không phản hồi, dịch vụ áp dụng quy tắc nào? Giá trị mặc định chỉ là phương án hợp lệ nếu mô hình, đánh giá và nghiệp vụ đã chấp nhận điều kiện đó. Không nên tự thay mọi giá trị thiếu bằng 0 rồi coi kết quả vẫn tương đương.

Đối với báo cáo, chu kỳ chạy mỗi 15 phút cũng chưa tự bảo đảm dữ liệu chỉ trễ tối đa 15 phút. Cần cộng thời gian chờ lịch, tiếp nhận, xử lý và xuất bản, đồng thời xét thời gian trễ từ chính nguồn dữ liệu.

Nếu chỉ có dự báo theo lô, thêm kho đặc trưng online có thể tạo chi phí vận hành mà chưa giải quyết yêu cầu nào. Nếu chấm điểm trực tuyến phải quét bảng lịch sử nhiều năm cho mỗi yêu cầu, kiến trúc có thể không đáp ứng ngân sách độ trễ. Điểm xuất phát là yêu cầu đầu cuối rồi mới chọn cấu trúc phục vụ.

## 10. Những nhầm lẫn thường gặp

### “Dùng cùng một cơ sở dữ liệu thì không cần phân biệt tải công việc”

Một sản phẩm có thể hỗ trợ nhiều kiểu truy vấn, nhưng vẫn cần phân tích tranh chấp tài nguyên, mức cô lập và yêu cầu thời gian. Các hệ thống HTAP — Hybrid Transactional/Analytical Processing — kết hợp khả năng giao dịch và phân tích, nhưng không xóa đi sự khác nhau giữa mục tiêu của hai loại tải.

### “Dữ liệu báo cáo đúng thì dữ liệu huấn luyện cũng đúng”

Báo cáo có thể dùng dữ liệu đã được sửa và bổ sung đến thời điểm hiện tại. Huấn luyện mô hình để tái hiện một quyết định quá khứ phải giới hạn đầu vào theo thông tin có thể biết lúc đó. Một bảng tổng hợp chính xác hôm nay vẫn có thể gây rò rỉ khi dùng sai cho huấn luyện.

### “Dữ liệu thời gian thực luôn tốt hơn theo lô”

Tần suất cập nhật cao làm tăng yêu cầu về xử lý trạng thái, thứ tự sự kiện, theo dõi độ trễ và khôi phục. Báo cáo chốt ngày có thể phù hợp với xử lý theo lô; quyết định gian lận có thể cần dữ liệu mới hơn nhiều. Giá trị nghiệp vụ của độ mới phải đủ rõ để biện minh cho chi phí.

### “Mô hình có độ chính xác tốt thì dịch vụ phục vụ đã tốt”

Mô hình có thể hoạt động tốt trên tập đánh giá nhưng dịch vụ vẫn bị lỗi khi lấy đặc trưng, dùng sai phiên bản tiền xử lý hoặc hết thời gian phản hồi. Cũng cần phân biệt dữ liệu thay đổi phân phối với chất lượng dự đoán thực sự giảm; giám sát phân phối là tín hiệu điều tra, không thay thế đánh giá trên kết quả thực tế khi có nhãn.

### “Sao chép đầy đủ bảng nguồn là đủ để phân tích và học máy”

Sao chép giúp tiếp cận dữ liệu, nhưng chưa giải quyết grain, lịch sử trạng thái, quy tắc chỉ tiêu, nhãn, thời điểm khả dụng hoặc quyền truy cập. Đây chính là phần công việc thiết kế và vận hành dữ liệu mà kỹ sư dữ liệu phải làm rõ.

## 11. Bài tập tự kiểm tra

Các tình huống dưới đây độc lập và dùng dữ kiện minh họa.

### Bài 1: Phân loại nhu cầu

Một nền tảng có bốn tác vụ:

1. Khách đổi địa chỉ giao hàng của một đơn chưa xuất kho.
2. Chuyên viên tính tỷ lệ hoàn tiền theo nhóm sản phẩm trong sáu tháng.
3. Tác vụ hằng đêm tạo dự báo nhu cầu cho ngày tiếp theo.
4. API xếp hạng 20 sản phẩm cho một người dùng ngay khi mở trang chủ.

Hãy xác định tải công việc chính của từng tác vụ và nêu một yêu cầu chất lượng hoặc thời gian cần đo. Giải thích vì sao tác vụ 3 và 4 cùng dùng mô hình nhưng không nhất thiết cần cùng kiến trúc phục vụ.

### Bài 2: Phát hiện thông tin đến muộn

Một dự đoán được phát ra lúc 14:00. Sự kiện A xảy ra lúc 13:50 và đặc trưng liên quan đã khả dụng lúc 13:52. Sự kiện B xảy ra lúc 13:55 nhưng chỉ đến hệ thống lúc 14:03. Nhãn kết quả được xác nhận ba ngày sau.

Khi dựng lại đầu vào để đánh giá dự đoán lúc 14:00, thông tin nào được dùng? Thông tin nào có thể dùng làm mục tiêu đánh giá sau khi đã quan sát đủ? Vì sao chỉ lọc theo thời điểm xảy ra sự kiện là chưa đủ?

### Bài 3: Đọc đúng chỉ số vận hành

Một dashboard trả kết quả trong 200 ms nhưng lần nạp thành công gần nhất cách đây bốn giờ. Một API suy luận có p95 bằng 45 ms nhưng 12% yêu cầu không lấy được một đặc trưng bắt buộc.

Với mỗi hệ thống, hãy chỉ ra chỉ số đang tốt, vấn đề chưa được chỉ số đó phản ánh và một phép đo bổ sung cần có.

## 12. Gợi ý tự đối chiếu

**Bài 1:** Đổi địa chỉ là giao dịch vì thay đổi trạng thái nghiệp vụ và cần bảo vệ điều kiện “chưa xuất kho”. Phân tích hoàn tiền là tải phân tích, cần định nghĩa đúng tử số, mẫu số và thời gian ghi nhận. Dự báo hằng đêm là suy luận theo lô với hạn hoàn thành cụ thể. Xếp hạng khi mở trang là suy luận trực tuyến, cần độ trễ đầu cuối và phương án khi đầu vào hoặc dịch vụ lỗi. Theo lô tối ưu hoàn thành cả tập trước hạn; trực tuyến tối ưu phục vụ từng yêu cầu trong thời gian cho phép.

**Bài 2:** Có thể dùng A nếu logic đặc trưng cho phép và nó thật sự đã khả dụng trước 14:00. Không dùng B trong đầu vào tái hiện dự đoán 14:00, dù B xảy ra trước đó. Nhãn xác nhận sau ba ngày có thể dùng để đánh giá hoặc huấn luyện khi đủ thời gian quan sát, nhưng không được đưa vào đặc trưng của lần dự đoán đó. Chỉ nhìn `event_time` sẽ bỏ qua điều kiện dữ liệu đến muộn.

**Bài 3:** Dashboard có độ trễ truy vấn tốt nhưng độ mới dữ liệu kém; cần đo thời điểm dữ liệu khả dụng ở đích và tình trạng nạp. API có độ trễ p95 thấp theo mẫu được đo nhưng thiếu dữ liệu đầu vào ở tỷ lệ đáng kể; cần đo tỷ lệ lấy đặc trưng thành công, độ mới và hành vi khi thiếu đặc trưng. Nếu số liệu độ trễ chỉ tính các yêu cầu thành công, phải ghi rõ phạm vi đó và theo dõi cả lỗi hoặc timeout để tránh đánh giá sai trải nghiệm thực.

## 13. Ghi nhớ khi thiết kế nền tảng dữ liệu

Hệ thống giao dịch bảo vệ thao tác nghiệp vụ; hệ thống phân tích tạo góc nhìn tích hợp và có thể giải thích; hệ thống phục vụ mô hình cung cấp đầu ra dự đoán trong điều kiện vận hành cụ thể. Chúng có thể dùng chung dữ liệu hoặc hạ tầng, nhưng mỗi đầu ra cần được đánh giá theo mục tiêu của chính nó.

Trước khi chọn công cụ, hãy xác định đơn vị xử lý, khóa thực thể, grain, mốc thời gian, mức độ mới, độ trễ, lịch sử cần lưu và cách xử lý lỗi. Sau đó mới thiết kế đường tiếp nhận theo lô hoặc liên tục, biến đổi bằng công cụ phù hợp, điều phối tác vụ và theo dõi chất lượng cùng nguồn gốc dữ liệu từ đầu đến cuối.