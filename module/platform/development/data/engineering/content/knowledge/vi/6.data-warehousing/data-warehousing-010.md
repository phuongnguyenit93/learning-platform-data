# Phân tách lớp tích hợp, lớp nghiệp vụ và lớp tiêu thụ

Một dashboard có thể nối thẳng vào dữ liệu nguồn và tự quy đổi đơn vị, xử lý trạng thái rồi tính chỉ số. Khi dashboard thứ hai làm lại những bước đó theo cách khác, cùng câu hỏi có thể xuất hiện hai kết quả. Khi nguồn đổi schema, nhóm lại phải tìm và sửa từng báo cáo.

Phân tách lớp tích hợp, nghiệp vụ và tiêu thụ giúp đặt những trách nhiệm này vào các giao diện rõ ràng. Trong Data Engineering, các lớp có thể được triển khai trong một kho dữ liệu, trên lakehouse hoặc bằng sự kết hợp phù hợp. Luồng nạp theo lô hay thời gian thực, dbt, Spark, bộ điều phối, kiểm tra chất lượng, lineage và DataOps phải cùng giữ hợp đồng giữa các lớp. Mục tiêu là giúp dữ liệu có thể tái sử dụng, kiểm chứng và thay đổi có kiểm soát.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt trách nhiệm của ba lớp và xác định nơi đặt một quy tắc.
- Thiết kế giao diện dữ liệu với grain, khóa, thời gian và mức phục vụ rõ ràng.
- Tách chuẩn hóa nguồn khỏi định nghĩa chỉ số và cách trình bày cho người dùng.
- Quyết định dùng bảng, view hoặc phép biến đổi dùng chung theo nhu cầu.
- Phân tích tác động khi nguồn, quy tắc nghiệp vụ hoặc nhu cầu tiêu thụ thay đổi.
- Tránh việc thêm lớp vật lý mà không có trách nhiệm hoặc hợp đồng riêng.

## 2. Ba lớp trả lời ba nhóm câu hỏi

| Lớp | Câu hỏi chính | Trách nhiệm điển hình | Đầu ra |
|---|---|---|---|
| Tích hợp | Làm sao đưa các nguồn về dữ liệu nhất quán, có định danh và truy vết? | Chuẩn hóa kiểu, đơn vị, thời gian, khóa; xử lý bản sao/phiên bản; hòa hợp cấu trúc và tham chiếu | Thực thể, sự kiện hoặc quan hệ được tích hợp với hợp đồng rõ |
| Nghiệp vụ | Dữ liệu mang nghĩa gì cho các quá trình và chỉ số được sử dụng chung? | Áp quy tắc hợp lệ, trạng thái, lịch sử, phân loại, mô hình phân tích và định nghĩa chỉ số | Mô hình và chỉ số có chủ sở hữu, được nhiều sản phẩm tái sử dụng |
| Tiêu thụ | Người dùng hoặc ứng dụng cần giao diện và mức chi tiết nào? | Tổng hợp, chọn cột, giao diện truy vấn, quyền theo nhu cầu và tối ưu phục vụ | Data mart, bảng/view phục vụ, lớp ngữ nghĩa hoặc đầu ra cho ứng dụng |

Ranh giới cần được định nghĩa trong từng tổ chức. Không có quy tắc rằng lớp tích hợp “không có logic nghiệp vụ”: việc hiểu đơn vị, khóa hoặc trạng thái nguồn đã cần kiến thức miền. Điểm quan trọng là tập trung những quy tắc dùng chung và tránh lặp nghĩa ở nhiều nơi.

Tương tự, lớp tiêu thụ có thể có logic riêng cho một trường hợp sử dụng. Nếu logic đó trở thành định nghĩa dùng chung của doanh nghiệp, cần xem xét đưa về lớp có trách nhiệm quản lý tương ứng.

## 3. Đường đi dữ liệu và quan hệ với các lớp khác

```mermaid
flowchart LR
    A[Hệ thống nguồn] --> B[Thu thập và dữ liệu tiếp nhận]
    B --> C[Lớp tích hợp]
    C --> D[Lớp nghiệp vụ]
    D --> E[Lớp tiêu thụ]
    E --> F[BI, phân tích và ứng dụng]
    G[Quyền, chất lượng, metadata, lineage và vận hành] -.-> B
    G -.-> C
    G -.-> D
    G -.-> E
```

Lớp tiếp nhận có thể giữ biểu diễn nguồn, bản sao hoặc nhiều phiên bản để truy vết trong thời hạn cho phép. Nó không nhất thiết là giao diện phù hợp cho người dùng phân tích.

Các tên raw/bronze, cleaned/silver và curated/gold mô tả một cách tổ chức thường gặp, nhưng không có ánh xạ bắt buộc một-một với ba lớp trong bài. Một lớp vật lý có thể chứa nhiều trách nhiệm logic; một trách nhiệm logic cũng có thể được triển khai qua nhiều bảng.

Không cần tạo một bảng mới chỉ để mỗi mũi tên có một tên thư mục. Mỗi ranh giới nên có lý do về nghĩa, tái sử dụng, quyền, vòng đời hoặc hiệu năng.

## 4. Lớp tích hợp: ổn định giao diện trước khác biệt nguồn

### 4.1. Những khác biệt cần xử lý

- Cùng khái niệm nhưng tên cột hoặc kiểu dữ liệu khác nhau.
- Đơn vị tiền, số lượng hoặc quy ước dấu khác nhau.
- Timestamp có độ lệch, múi giờ hoặc độ chính xác khác nhau.
- Mã đối tượng chỉ duy nhất trong từng nguồn hoặc tenant.
- Bản gửi lại, nhiều phiên bản, cập nhật và xóa.
- Các bộ mã trạng thái hoặc danh mục nguồn khác nhau.
- Dữ liệu tham chiếu đến lệch thứ tự hoặc chưa đầy đủ.

Lớp tích hợp cần giữ provenance đủ để tìm lại nguồn và phạm vi đã tạo ra bản ghi. Một khóa thay thế không nên làm mất khóa nguồn cần thiết cho đối soát và sửa dữ liệu.

### 4.2. Không hợp nhất ngữ nghĩa chưa được xác nhận

Hai nguồn cùng có trường `amount` chưa chắc cùng nghĩa. Một nguồn có thể là giá trước giảm, nguồn khác là tiền đã thanh toán. Đổi tên cả hai thành `sales_amount` rồi union tạo một cột không có nghĩa thống nhất.

Cần mô tả và quy đổi khi có quy tắc hợp lệ, hoặc giữ hai đại lượng riêng. Khi chưa đủ thông tin bắt buộc, ghi rõ khoảng trống và người làm rõ thay vì tự chọn một cách diễn giải thuận tiện.

### 4.3. Đầu ra tích hợp nên có hợp đồng

Ví dụ một bảng đơn tích hợp có:

```text
Grain: một dòng cho mỗi đơn trong một nguồn, ở phiên bản được công bố.
Khóa: (source_system, order_id).
Thời gian: ordered_at là instant; ngày nghiệp vụ được tính theo quy tắc riêng.
Tiền: order_amount_vnd có đơn vị và thành phần được mô tả.
Trạng thái: mã chuẩn cùng ánh xạ nguồn có phiên bản.
Provenance: định danh nguồn, phiên bản, phạm vi nạp và metadata liên quan.
```

“Một dòng/đơn hiện tại” khác “một dòng/sự kiện thay đổi đơn”. Cả hai đều có thể là đầu ra tích hợp hợp lệ, nhưng downstream phải biết đang đọc loại nào.

## 5. Lớp nghiệp vụ: tập trung những định nghĩa có chủ sở hữu

### 5.1. Từ dữ liệu nhất quán đến dữ liệu có nghĩa sử dụng

Lớp nghiệp vụ có thể quản lý:

- Đơn nào hợp lệ cho một chỉ số cụ thể.
- Thời điểm hoặc trạng thái được dùng để ghi nhận chỉ số.
- Cách xử lý hủy, hoàn trả, thiếu tham chiếu hoặc dữ liệu tạm thời.
- Phân loại khách hàng, sản phẩm và các quan hệ dùng chung.
- Dimension conformed, fact với grain rõ và các quy tắc lịch sử.
- Thành phần và quy tắc tổng hợp của chỉ số.

Không nên có một cột chung tên `revenue` mà mỗi nhóm hiểu khác nhau. Nếu có nhiều chỉ số hợp lệ như giá trị đặt hàng, tiền thanh toán và doanh thu theo quy tắc riêng, hãy định nghĩa riêng với tên, phạm vi và chủ sở hữu rõ.

### 5.2. Không phải mọi quy tắc phải trở thành một tổng hợp

Lớp nghiệp vụ có thể công bố dữ liệu chi tiết đã áp quy tắc để các sản phẩm tiêu thụ tổng hợp theo nhiều góc nhìn. Nó cũng có thể cung cấp các tổng hợp dùng chung khi có nhu cầu và mức phục vụ cụ thể.

Nếu tổng hợp quá sớm và bỏ sản phẩm khỏi grain, lớp tiêu thụ không thể tự khôi phục phân tích theo sản phẩm. Cần chọn mức chi tiết đủ cho các nhu cầu được dự kiến, cùng giới hạn công bố.

### 5.3. Một số quy tắc có nhiều phiên bản hợp lệ

Một báo cáo có thể dùng thuộc tính khách hàng hiện tại, báo cáo khác dùng thuộc tính tại lúc bán. Một định nghĩa chỉ số có thể thay từ một ngày nhất định. Lớp nghiệp vụ cần quản lý những khác biệt này thay vì cố giấu dưới một tên.

Có thể cung cấp giao diện riêng hoặc tham số được kiểm soát. Tránh cho mọi dashboard tự chọn tùy ý các điều kiện mà không biết đang sử dụng phiên bản định nghĩa nào.

## 6. Lớp tiêu thụ: thiết kế cho người dùng và tải phục vụ

### 6.1. Những dạng đầu ra

- Data mart với fact và dimension phục vụ một nhóm câu hỏi.
- Bảng tổng hợp ngày/kênh hoặc tháng/sản phẩm.
- View cung cấp tập cột ổn định và quyền phù hợp.
- Lớp ngữ nghĩa định nghĩa cách truy vấn chỉ số.
- Tập dữ liệu hoặc giao diện phục vụ phân tích, mô hình hoặc ứng dụng.

Không phải đầu ra nào cũng có thể được phục vụ bằng cùng một engine. Nếu ứng dụng cần truy xuất theo khóa với độ trễ rất thấp, có thể cần lớp phục vụ riêng được đồng bộ từ sản phẩm dữ liệu. Cần xét toàn đường đi và tính đúng khi đồng bộ.

### 6.2. Giữ logic trình bày tách khỏi định nghĩa chung

Định dạng ngày, nhãn hiển thị và thứ tự cột có thể nằm ở lớp tiêu thụ. Quy tắc loại đơn bị hủy khỏi một chỉ số chuẩn nên có một nơi quản lý dùng chung.

Nếu một dashboard có bộ lọc riêng do nhu cầu cụ thể, hãy đặt tên hoặc tài liệu để không bị hiểu là cùng chỉ số chuẩn toàn doanh nghiệp. Khi nhiều sản phẩm cần cùng bộ lọc mới, xem lại nơi sở hữu quy tắc.

### 6.3. Tối ưu có thể tạo dữ liệu dẫn xuất mới

Một bảng ngày/kênh giảm công việc truy vấn nhưng cần làm mới khi đầu vào cũ được sửa. Một cache có thể khiến người dùng chưa thấy phiên bản mới dù bảng nghiệp vụ đã đúng.

Lớp tiêu thụ cần có grain, phạm vi, độ mới và chính sách điều chỉnh riêng. Tối ưu phục vụ không được làm chỉ số mất nghĩa hoặc để người dùng hiểu dữ liệu cũ là dữ liệu hiện tại.

## 7. Ví dụ xuyên suốt: tích hợp hai nguồn đơn hàng

### 7.1. Dữ kiện nguồn

Ví dụ giả định chỉ xét giá trị đặt hàng trước các quy tắc thuế, phí, hoàn trả hoặc ghi nhận kế toán. Tất cả đơn được tạo ngày nghiệp vụ 01/05/2025 tại `Asia/Ho_Chi_Minh` và đã nhận trước mốc chốt của bài.

| Nguồn | Mã đơn | Trạng thái nguồn | Giá trị nguồn | Đơn vị | Ghi chú |
|---|---|---|---:|---|---|
| web | 101 | P | 100.000 | VND | Sự kiện gốc E1 |
| web | 101 | P | 100.000 | VND | Bản gửi lại cùng E1 |
| pos | 101 | 20 | 200 | Nghìn VND | Một đơn khác của nguồn POS |
| web | 102 | X | 50.000 | VND | Đơn bị hủy |

Nhóm nguồn xác nhận:

- `P` của web và `20` của POS cùng nghĩa `paid` trong phạm vi chỉ số bài.
- `X` của web cùng nghĩa `canceled`.
- Giá trị POS là giá trị đặt hàng, cùng thành phần với giá trị web sau khi quy đổi.
- Mã đơn chỉ duy nhất trong từng nguồn.

Đây là các dữ kiện của ví dụ. Trong dự án thật, phải xác minh các tương đương này thay vì suy từ tên hoặc mã.

### 7.2. Kết quả lớp tích hợp

Sau chống trùng và chuẩn hóa:

| Nguồn | Mã đơn | Trạng thái chuẩn | Giá trị đặt hàng VND |
|---|---|---|---:|
| web | 101 | paid | 100.000 |
| pos | 101 | paid | 200.000 |
| web | 102 | canceled | 50.000 |

Có 3 đơn tích hợp, không phải 4 và cũng không phải 2. Bản gửi lại không tạo đơn mới; hai mã `101` thuộc namespace khác nhau không được gộp.

Đơn canceled vẫn có thể nằm ở đầu ra tích hợp để bảo toàn phạm vi và hỗ trợ những nhu cầu khác. Việc một chỉ số không tính nó không có nghĩa phải xóa khỏi mọi lớp.

### 7.3. Quy tắc lớp nghiệp vụ

Chỉ số học tập được đặt tên **giá trị đặt hàng của đơn paid tại mốc chốt**, nhóm theo ngày tạo đơn. Quy tắc chọn `paid`, giữ giá trị đã chuẩn hóa và theo dõi phần chưa đủ dữ liệu nếu có.

Đầu ra nghiệp vụ chi tiết có hai đơn hợp lệ:

```text
web/101 → 100.000 VND
pos/101 → 200.000 VND
```

Số đơn là 2, tổng giá trị 300.000 VND. Đây không phải tên thay thế cho doanh thu kế toán hoặc tiền thu thực tế; những chỉ số đó cần dữ liệu và quy tắc riêng.

### 7.4. Kết quả lớp tiêu thụ

Giả sử kênh web và cửa hàng được ánh xạ có chủ sở hữu rõ:

| Ngày nghiệp vụ | Kênh | Số đơn paid | Giá trị đặt hàng paid VND |
|---|---|---:|---:|
| 2025-05-01 | web | 1 | 100.000 |
| 2025-05-01 | store | 1 | 200.000 |

Lớp tiêu thụ có hai dòng ngày/kênh. Số dòng này không còn là số đơn. Nếu sau này web có thêm nhiều đơn, bảng vẫn có thể chỉ thêm vào nhóm ngày/web mà không tăng số dòng tương ứng từng đơn.

### 7.5. Những trách nhiệm được phân tách

```text
Tích hợp:
- Chống bản gửi lại E1.
- Giữ namespace nguồn.
- Quy đổi nghìn VND sang VND.
- Chuẩn hóa trạng thái theo ánh xạ đã xác nhận.

Nghiệp vụ:
- Chọn định nghĩa chỉ số và trạng thái được tính.
- Xác định ngày nghiệp vụ, mốc chốt và chính sách sửa.
- Cung cấp đầu ra chi tiết có hợp đồng.

Tiêu thụ:
- Tổng hợp theo ngày/kênh cần cho dashboard.
- Cung cấp tên cột, quyền và mức phục vụ phù hợp.
```

Một tổ chức có thể đặt một phần ánh xạ kênh ở lớp nghiệp vụ thay vì tích hợp tùy trách nhiệm. Điều không nên xảy ra là mỗi dashboard tự duy trì một bảng ánh xạ khác mà vẫn tuyên bố cùng định nghĩa.

## 8. Biểu đạt ranh giới bằng SQL và mô hình

### 8.1. Một giao diện tích hợp

Giả sử `stg_web_orders_current` và `stg_pos_orders_current` đã được chống trùng, chọn đúng phiên bản và kiểm tra theo hợp đồng. SQL minh họa việc chuẩn hóa, không tự thực hiện những điều kiện đã giả định đó:

```sql
SELECT
    'web' AS source_system,
    order_id,
    ordered_at,
    CASE status_code
        WHEN 'P' THEN 'paid'
        WHEN 'X' THEN 'canceled'
        ELSE 'unmapped'
    END AS order_status,
    amount_vnd AS order_amount_vnd
FROM stg_web_orders_current

UNION ALL

SELECT
    'pos' AS source_system,
    order_id,
    ordered_at,
    CASE status_code
        WHEN 20 THEN 'paid'
        ELSE 'unmapped'
    END AS order_status,
    amount_thousand_vnd * 1000 AS order_amount_vnd
FROM stg_pos_orders_current;
```

Cần chuẩn hóa kiểu `order_id`, kiểu tiền và timestamp tương thích giữa hai nhánh. Trạng thái `unmapped` phải có kiểm tra và chính sách, không âm thầm được coi là một trạng thái hợp lệ.

`UNION ALL` giữ các dòng theo namespace sau khi đầu vào đã được kiểm soát. Dùng `UNION` để loại trùng không thay thế nhận diện sự kiện hoặc khóa nguồn, và có thể che lỗi hoặc tạo thêm công việc.

### 8.2. Mô hình nghiệp vụ và tiêu thụ

Ví dụ PostgreSQL cho ngày nghiệp vụ:

```sql
-- Mô hình nghiệp vụ chi tiết
SELECT
    source_system,
    order_id,
    (ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS business_date,
    order_amount_vnd
FROM integrated_orders_current
WHERE order_status = 'paid';
```

Trong triển khai, mốc chốt và phiên bản đầu vào phải được quản lý; tên `current` không tự cho khả năng tái hiện một lần chốt cũ. Các điều kiện hợp lệ khác cần được thêm theo định nghĩa sản phẩm, không tự suy từ đoạn mã tối giản.

Một mô hình tiêu thụ có thể nối bảng ánh xạ kênh đúng khóa, rồi:

```sql
SELECT
    business_date,
    channel_code,
    COUNT(*) AS paid_order_count,
    SUM(order_amount_vnd) AS paid_order_amount_vnd
FROM business_paid_orders_with_channel
GROUP BY business_date, channel_code;
```

`COUNT(*)` chỉ đúng là số đơn nếu đầu vào thực sự một dòng/đơn. Nếu đầu vào là dòng hàng, phải dùng một mô hình hoặc phép tính đúng grain; không sao chép công thức theo tên bảng.

## 9. Hợp đồng giữa các lớp

| Thành phần hợp đồng | Cần xác định |
|---|---|
| Grain và khóa | Một dòng nghĩa gì, namespace nào, khóa nào nhận diện duy nhất? |
| Ngữ nghĩa | Tên trường, đơn vị, trạng thái và quy tắc sử dụng |
| Thời gian | Event time, hiệu lực, ngày nghiệp vụ, múi giờ và mốc chốt |
| Chất lượng | Kiểm tra bắt buộc, cảnh báo, phần chưa xác định và hành vi công bố |
| Thay đổi | Thêm/sửa/xóa, dữ liệu trễ, hồi tố, phiên bản và tương thích |
| Mức phục vụ | Khi nào đầu ra sẵn sàng, độ mới, khả năng đọc và phục hồi |
| Quyền và lưu giữ | Vai trò được dùng, trường nhạy cảm và thời hạn |
| Trách nhiệm | Chủ sở hữu dữ liệu, định nghĩa nghiệp vụ và vận hành |
| Truy vết | Phiên bản logic, đầu vào, phạm vi và lần công bố |

Một hợp đồng không nên chỉ là danh sách cột. Giữ nguyên tên cột nhưng đổi đơn vị có thể làm downstream sai mà không có lỗi schema.

Không phải mọi kiểm tra phải đặt ở lớp tiêu thụ. Cần bắt lỗi tại ranh giới có đủ thông tin và phù hợp tác động; kiểm tra ở cuối chỉ là một phần bảo vệ.

## 10. Phân lớp logic không bắt buộc sao chép vật lý mọi nơi

### 10.1. Bảng, view hoặc mô hình dùng chung

| Cách triển khai | Có thể phù hợp khi | Phần cần cân nhắc |
|---|---|---|
| View hoặc biểu thức logic | Biến đổi nhẹ, muốn cập nhật qua phụ thuộc trực tiếp | Truy vấn có thể tính lại nhiều lần, độ trễ và quyền |
| Bảng được materialize | Nhiều người dùng, biến đổi nặng, cần công bố phạm vi | Chi phí ghi/lưu, độ mới và làm mới khi hồi tố |
| Mô hình dùng chung trong mã | Cần tái sử dụng quy tắc mà chưa cần bảng riêng | Không tự tạo giao diện dữ liệu ổn định hoặc snapshot |
| Lớp ngữ nghĩa | Cần quản lý chỉ số và cách tổng hợp | Hỗ trợ công cụ, quyền, phiên bản và đường truy cập khác |

Chọn dựa trên nhu cầu thay vì đặt quy tắc “mỗi lớp phải là một bản sao đầy đủ”. Một lớp có thể có nhiều bảng với grain khác nhau; một bảng cũng có thể chứa nhiều chỉ số dùng chung nếu hợp đồng rõ.

### 10.2. Cân đối chi phí và độ trễ

Mỗi materialization thêm một nhịp làm mới và khả năng chậm. Nếu mỗi lớp chạy theo lịch riêng, độ trễ có thể cộng dồn do chờ. Cần đo từ nguồn tới đầu ra người dùng, không chỉ từng job.

Ngược lại, tính mọi thứ khi truy vấn có thể tạo chi phí lớn và hiệu năng không ổn định. Đầu tư một đầu ra nghiệp vụ dùng chung có thể giảm lặp phép biến đổi ở nhiều sản phẩm tiêu thụ.

## 11. Quản lý thay đổi và dữ liệu hồi tố

### 11.1. Khi nguồn đổi schema hoặc đơn vị

Lớp tích hợp nên hấp thụ khác biệt nếu có thể giữ nguyên hợp đồng downstream. Nhưng khi nghĩa nguồn thay đổi, có thể cần cập nhật định nghĩa nghiệp vụ và phiên bản sản phẩm.

Ví dụ POS đổi `amount_thousand_vnd` sang `amount_vnd` mà dữ liệu vẫn là số. Nếu không cập nhật ánh xạ, giá trị bị nhân sai 1.000 lần. Kiểm tra schema không đủ; cần đơn vị, thông báo thay đổi và đối soát.

### 11.2. Khi quy tắc nghiệp vụ đổi

Nếu chỉ số mới tính thêm một trạng thái, thay đổi nên được quản lý tại nơi sở hữu định nghĩa. Cần biết áp dụng từ ngày nào, có tính lại lịch sử không và sản phẩm tiêu thụ nào nhận phiên bản mới.

Không tự sửa từng dashboard rồi coi như đã cập nhật toàn hệ thống. Những đầu ra khác có thể còn dùng quy tắc cũ và tạo khác biệt không được giải thích.

### 11.3. Khi có dữ liệu đến muộn hoặc sửa quá khứ

Một đơn nhận hôm nay nhưng thuộc tháng trước có thể làm đổi đầu ra tích hợp, mô hình nghiệp vụ, tổng hợp ngày/tháng và các cửa sổ trượt. Mỗi lớp cần biết cách nhận thay đổi hoặc phạm vi tính lại.

Một lịch tiêu thụ chỉ làm mới ngày hiện tại không tự sửa tổng tháng cũ. Lineage cho biết phụ thuộc; logic thời gian cho biết những kỳ nào bị ảnh hưởng. Cần cả hai để nạp bù đúng phạm vi.

### 11.4. Tránh phụ thuộc ngược và vòng lặp

Mô hình tích hợp không nên phải đọc một bảng dashboard đặc thù để biết trạng thái chuẩn của nguồn. Những phụ thuộc ngược làm vòng đời khó hiểu và tăng rủi ro thay đổi.

Nếu một sản phẩm tiêu thụ tạo ra dữ liệu đầu vào nghiệp vụ mới, chẳng hạn phản hồi người dùng, hãy mô hình nó như một nguồn có hợp đồng riêng. Không tạo một vòng đọc–ghi ngầm giữa các lớp.

## 12. Vận hành và kiểm chứng đầu cuối

### 12.1. Kiểm tra theo trách nhiệm

- Tích hợp: đủ namespace, chống trùng, chọn phiên bản, kiểu/đơn vị và tham chiếu nguồn.
- Nghiệp vụ: đúng quy tắc chỉ số, thời gian, lịch sử, grain và đối soát.
- Tiêu thụ: tổng hợp đúng, không nhân/mất dữ liệu, quyền, độ mới và hiệu năng.

Các lớp nên chia sẻ kết quả kiểm tra có liên hệ với phạm vi dữ liệu. Một kiểm tra đạt trên phạm vi cũ không chứng minh phạm vi mới được công bố đã đạt.

### 12.2. Điều phối và công bố

Bộ điều phối cần biết đầu ra nào là điều kiện sẵn sàng, không chỉ “task trước đã kết thúc”. Nếu nguồn thiếu hoặc kiểm tra bắt buộc không đạt, phải có hành vi rõ: giữ phiên bản trước, chặn công bố, đánh dấu tạm thời hoặc xử lý khác theo hợp đồng.

Giữ phiên bản trước có thể duy trì khả năng đọc nhưng làm vi phạm độ mới. Không được coi đó là sẵn sàng đầy đủ nếu sản phẩm cần dữ liệu mới.

### 12.3. Quyền và dữ liệu nhạy cảm

Quyền phải được thực thi ở mọi lớp được truy cập. Che một cột ở dashboard không bảo vệ bản sao tích hợp nếu người dùng vẫn đọc được trực tiếp bản đầy đủ.

Có thể cung cấp các giao diện tiêu thụ với mức chi tiết hoặc trường khác nhau theo vai trò. Cần quản lý metadata và log để không vô tình sao chép thông tin nhạy cảm ra ngoài phạm vi quyền cần thiết.

### 12.4. Truy vết và số đo phục vụ

Một chỉ số nên truy được về mô hình nghiệp vụ, nguồn tích hợp, phạm vi đầu vào và phiên bản logic. Theo dõi độ trễ đầu cuối, phần dữ liệu chưa xử lý, vi phạm chất lượng và trạng thái công bố giúp tìm lớp gây vấn đề.

Khi sử dụng dbt và Spark trong cùng đường đi, phải thống nhất kiểu, timestamp, độ chính xác tiền và khóa. Tên lớp giống nhau không thay thế kiểm chứng qua giao diện thực tế.

## 13. Bài tập phân tách trách nhiệm

### 13.1. Đề bài

Dùng dữ kiện bốn dòng nguồn ở phần 7. Một nhóm đề xuất:

1. Dashboard tự nhân giá trị POS với 1.000.
2. Mỗi dashboard có bảng ánh xạ trạng thái riêng.
3. Lớp tích hợp xóa toàn bộ đơn canceled vì dashboard hiện tại không dùng.
4. Bảng nghiệp vụ có grain một dòng/đơn paid ở mốc chốt.
5. Bảng tiêu thụ tổng hợp ngày/kênh, nhưng được gọi và tài liệu hóa như “một dòng/đơn”.
6. Khi nguồn sửa đơn tháng trước, chỉ làm mới bảng tiêu thụ của ngày chạy.

Hãy:

- Phân loại vấn đề và đề xuất nơi sở hữu quy tắc phù hợp.
- Tính số dòng tích hợp, số đơn ở mô hình nghiệp vụ và tổng giá trị trong ví dụ.
- Viết grain bảng tiêu thụ đúng.
- Nêu ba thông tin hợp đồng cần có giữa tích hợp và nghiệp vụ.
- Nêu việc cần làm khi đơn cũ được sửa để các đầu ra liên quan đúng lại.

### 13.2. Phần tự đối chiếu

**Đề xuất 1:** Quy đổi đơn vị đã được xác nhận nên được quản lý ở giao diện chuẩn hóa dùng chung phù hợp, thường là lớp tích hợp. Nếu để từng dashboard tự làm, có thể có nơi quên hoặc nhân hai lần.

**Đề xuất 2:** Ánh xạ trạng thái dùng chung cần chủ sở hữu, phiên bản và kiểm tra. Những định nghĩa riêng hợp lệ phải có tên/phạm vi riêng, không cùng tên chỉ số mà khác quy tắc âm thầm.

**Đề xuất 3:** Nhu cầu dashboard hiện tại không đủ lý do xóa mọi đơn canceled khỏi lớp tích hợp. Các sản phẩm khác có thể cần phân tích hủy hoặc đối soát. Có thể lọc ở mô hình nghiệp vụ của chỉ số cụ thể, cùng giới hạn quyền và lưu giữ phù hợp.

**Đề xuất 4:** Đây là một grain có thể hợp lệ nếu thực sự một dòng/đơn, có namespace, mốc chốt và quy tắc `paid` được xác định. Tên bảng và kiểm tra phải giữ đúng hợp đồng đó.

**Đề xuất 5:** Grain thực là ngày nghiệp vụ/kênh, không phải đơn. Cần sửa tài liệu và chỉ số đếm; số dòng bảng không bằng số đơn.

**Đề xuất 6:** Không đủ để phản ánh sửa tháng trước. Cần xác định phạm vi nghiệp vụ và downstream bị ảnh hưởng, tính lại hoặc áp điều chỉnh an toàn, làm mới tổng hợp/cache liên quan và lưu bằng chứng công bố.

Số liệu đối chiếu: 4 dòng nhận thành 3 đơn tích hợp; mô hình nghiệp vụ có 2 đơn paid, tổng 300.000 VND. Bảng tiêu thụ có 2 dòng ngày/kênh trong bộ dữ kiện. Những con số này khác nhau vì grain và quy tắc khác nhau, không phải mọi lớp phải có cùng số dòng.

Hợp đồng cần có grain/khóa nguồn, đơn vị và trạng thái chuẩn, quy tắc thời gian/mốc chốt, chất lượng và cách xử lý chưa xác định, quyền, trách nhiệm và phiên bản thay đổi. Chọn ít nhất ba nhưng phải đủ cho quyết định thực tế.

## 14. Câu hỏi tự kiểm tra

- Một bảng tích hợp có thể đã chứa logic nghiệp vụ ở mức nào mà vẫn khác lớp định nghĩa chỉ số?
- Khi nào nên materialize một mô hình dùng chung, và khi nào một view đủ?
- Vì sao không nên đồng nhất ba lớp với ba tên bronze/silver/gold một cách máy móc?
- Nếu giữ nguyên hợp đồng downstream khi nguồn đổi schema, lớp nào thường hấp thụ thay đổi và cần kiểm chứng gì?
- Tại sao lineage chưa đủ để biết toàn bộ phạm vi ngày cần nạp bù?
- Một dashboard cập nhật thành công có thể vẫn dùng định nghĩa cũ hoặc dữ liệu cũ theo những cách nào?

Phân lớp có giá trị khi mỗi lớp có trách nhiệm và hợp đồng rõ. Lớp tích hợp tạo giao diện nguồn nhất quán, lớp nghiệp vụ quản lý nghĩa dùng chung, còn lớp tiêu thụ phục vụ nhu cầu cụ thể. Khi các ranh giới này được kiểm chứng và vận hành cùng nhau, nhóm có thể tái sử dụng dữ liệu, thay đổi có kiểm soát và giải thích kết quả từ nguồn đến người dùng.