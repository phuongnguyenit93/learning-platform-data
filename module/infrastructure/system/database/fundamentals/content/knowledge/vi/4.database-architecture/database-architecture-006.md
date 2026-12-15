# Cơ sở dữ liệu tác nghiệp, kho dữ liệu và hồ dữ liệu: vai trò tổng quan

Một hệ thống bán hàng phải làm đồng thời nhiều việc: nhận đơn và trừ tồn kho ngay khi khách mua; trả lời câu hỏi “doanh thu theo tháng tăng hay giảm?”; và lưu dữ liệu lượt xem, lượt tìm kiếm, log ứng dụng để phân tích hành vi về sau. Các công việc này khác nhau về **mục đích**, **mẫu truy cập**, **độ trễ chấp nhận được** và **cách quản lý dữ liệu**. Vì vậy, không phải dữ liệu nào cũng nên được xử lý bằng cùng một kho lưu trữ và cùng một kiểu truy vấn.

Trong chương **Kiến trúc cơ sở dữ liệu** của mô-đun **DATABASE_FUNDAMENTALS**, ba khái niệm quan trọng là:

- **Cơ sở dữ liệu tác nghiệp (operational database)** phục vụ hoạt động thường ngày của ứng dụng.
- **Kho dữ liệu (data warehouse)** tổ chức dữ liệu để báo cáo, phân tích và so sánh theo nhiều chiều.
- **Hồ dữ liệu (data lake)** lưu trữ dữ liệu đa dạng, thường gồm cả dữ liệu thô, để có thể xử lý và khai thác cho nhiều nhu cầu sau này.

Bài này tập trung vào vai trò tổng quan, cách ba thành phần phối hợp và tiêu chí lựa chọn. Các chủ đề bảng, khóa, ràng buộc, SQL, giao dịch, truy cập đồng thời, chỉ mục và vận hành sẽ được gắn với từng kiểu công việc tương ứng.

## 1. Tại sao cần phân biệt các nơi lưu dữ liệu?

Xét ba yêu cầu của cùng một doanh nghiệp:

| Yêu cầu | Đặc tính nổi bật | Nơi thường xử lý |
| --- | --- | --- |
| “Khách 42 vừa đặt đơn 101. Hãy xác nhận đơn, cập nhật trạng thái và kiểm tra số lượng còn bán.” | Đọc/ghi từng bản ghi, nhiều yêu cầu đồng thời, dữ liệu cần chính xác ngay trong quy trình giao dịch. | Cơ sở dữ liệu tác nghiệp và các dịch vụ giao dịch liên quan. |
| “Tổng giá trị đơn đã thanh toán theo ngày, kênh bán, nhóm khách trong 12 tháng là bao nhiêu?” | Quét, nhóm, kết hợp nhiều tập dữ liệu; phân tích lịch sử, có thể chấp nhận độ trễ đồng bộ được quy định. | Kho dữ liệu hoặc nền tảng phân tích tương đương. |
| “Hãy lưu sự kiện tìm kiếm, log, tệp CSV từ đối tác và ảnh sản phẩm để sau này phân tích.” | Dữ liệu đa dạng định dạng, khối lượng lớn, cách sử dụng chưa được xác định hoàn toàn. | Hồ dữ liệu cùng công cụ xử lý và quản trị phù hợp. |

Một cơ sở dữ liệu **có thể** phục vụ nhiều nhu cầu cùng lúc, nhất là khi hệ thống còn nhỏ. Việc tách thành các thành phần chuyên dụng là **quyết định kiến trúc dựa trên nhu cầu**, không phải điều kiện bắt buộc đối với mọi ứng dụng.

## 2. Cơ sở dữ liệu tác nghiệp: giữ cho ứng dụng vận hành đúng

**Cơ sở dữ liệu tác nghiệp** là nơi ứng dụng đọc và ghi dữ liệu để xử lý nghiệp vụ hiện tại: đăng nhập, đặt hàng, thanh toán, quản lý tài khoản, tồn kho hoặc lịch hẹn. Công việc điển hình là các thao tác nhỏ, cần phản hồi nhanh và có nhiều người dùng hoặc tiến trình truy cập đồng thời.

Khối lượng công việc này thường được gọi là **OLTP (Online Transaction Processing)**. “Giao dịch” ở đây nhấn mạnh việc xử lý các tác vụ nghiệp vụ với yêu cầu nhất quán; không có nghĩa mọi thao tác đều bắt buộc là một giao dịch SQL nhiều câu lệnh.

### 2.1. Đặc điểm của công việc tác nghiệp

- **Đọc/ghi thường xuyên:** tạo đơn hàng, sửa địa chỉ, đổi trạng thái, điều chỉnh tồn kho.
- **Truy cập theo định danh:** biết `order_id` hoặc `customer_id` để tìm một số bản ghi liên quan.
- **Phản hồi nhanh:** ứng dụng cần trả kết quả đủ nhanh cho thao tác người dùng; mục tiêu độ trễ cụ thể phụ thuộc yêu cầu hệ thống.
- **Tính toàn vẹn:** khóa chính, khóa ngoại, kiểm tra kiểu dữ liệu, ràng buộc và quy tắc nghiệp vụ giúp hạn chế trạng thái không hợp lệ.
- **Đồng thời và giao dịch:** nhiều yêu cầu có thể cập nhật cùng dữ liệu; hệ quản trị và thiết kế ứng dụng phải phối hợp để tránh mất cập nhật hoặc ghi dở.

Ví dụ, một thiết kế quan hệ đơn giản có thể dùng hai bảng:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    ordered_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(14, 2) NOT NULL
        CHECK (total_amount >= 0),
    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
```

Câu lệnh tác nghiệp thường nhắm vào một đơn cụ thể:

```sql
SELECT order_id, customer_id, status, total_amount
FROM orders
WHERE order_id = 101;
```

Đây là SQL minh họa, không phải lược đồ hoàn chỉnh của hệ thống bán hàng. Trong triển khai thật, cần thiết kế thêm chi tiết đơn hàng, thanh toán, hoàn tiền, kiểm tra trạng thái và cơ chế ghi nhận thay đổi. Việc cập nhật nhiều bảng liên quan có thể cần **giao dịch**; gọi dịch vụ thanh toán bên ngoài còn đòi hỏi cơ chế phối hợp riêng vì giao dịch của một DBMS không tự bao trùm hệ thống bên ngoài.

### 2.2. Cơ sở dữ liệu tác nghiệp có nhất thiết là SQL?

**Không.** PostgreSQL, MySQL và nhiều DBMS quan hệ phù hợp cho tác nghiệp, nhưng một hệ tài liệu hoặc khóa–giá trị cũng có thể phục vụ tác nghiệp nếu đáp ứng mẫu truy cập và yêu cầu nhất quán. “Tác nghiệp” mô tả **vai trò và khối lượng công việc**, còn “quan hệ”, “tài liệu” và “khóa–giá trị” mô tả **mô hình dữ liệu**.

### 2.3. Vì sao không nên tùy tiện chạy báo cáo rất nặng trên cơ sở dữ liệu đang phục vụ khách?

Một truy vấn quét hàng triệu đơn hàng và tổng hợp nhiều năm có thể cạnh tranh **CPU, bộ nhớ, I/O, kết nối và tài nguyên lưu trữ** với các thao tác đặt hàng. Tùy DBMS và mức cô lập, nó còn có thể ảnh hưởng đến khóa hoặc thời gian duy trì phiên đọc.

Khi tải phân tích lớn, có thể tách công việc sang bản sao đọc, kho dữ liệu hoặc hệ phân tích chuyên dụng. Bản sao đọc giúp giảm tải một số trường hợp, nhưng vẫn cần đánh giá độ trễ nhân bản, loại truy vấn và tài nguyên; nó không tự trở thành kho dữ liệu đã làm sạch và tích hợp dữ liệu.

## 3. Kho dữ liệu: trả lời câu hỏi phân tích và báo cáo

**Kho dữ liệu (data warehouse, DWH)** là hệ thống tập hợp, chuẩn hóa và tổ chức dữ liệu từ một hoặc nhiều nguồn để phục vụ **phân tích**, **báo cáo**, **dashboard** và các quyết định kinh doanh. Nó thường chú trọng khả năng khai thác lịch sử, kết hợp dữ liệu và tạo các chỉ số được định nghĩa thống nhất.

Công việc phân tích thường được gọi là **OLAP (Online Analytical Processing)**: truy vấn nhiều bản ghi, lọc theo thời gian, nhóm theo chiều phân tích, tính tổng/trung bình và so sánh các giai đoạn. OLAP là **kiểu khối lượng công việc**; không phải tên bắt buộc của một sản phẩm lưu trữ cụ thể.

### 3.1. Từ các đơn hàng riêng lẻ đến bức tranh kinh doanh

Cơ sở dữ liệu tác nghiệp trả lời câu hỏi:

> “Đơn hàng 101 hiện có trạng thái gì?”

Kho dữ liệu thường trả lời câu hỏi:

> “Mỗi ngày trong tháng, tổng giá trị các đơn ở trạng thái đã thanh toán là bao nhiêu, phân theo kênh bán?”

Để giải quyết, kho dữ liệu có thể tích hợp thông tin từ hệ đơn hàng, hệ thanh toán, CRM, marketing và dữ liệu tham chiếu; đồng thời chuẩn hóa múi giờ, đơn vị tiền tệ, mã khách hàng hoặc tên kênh bán.

Ví dụ một bảng phân tích `fact_orders` có **mức chi tiết (grain)** được định nghĩa là **một hàng cho mỗi đơn hàng**:

| order_id | order_date | sales_channel | customer_segment | current_status | gross_amount (VND) |
| ---: | --- | --- | --- | --- | ---: |
| 101 | 2026-12-01 | Web | Mới | paid | 500.000 |
| 102 | 2026-12-01 | App | Quay lại | cancelled | 200.000 |
| 103 | 2026-12-02 | Web | Quay lại | paid | 100.000 |

Trong ví dụ này, `gross_amount` là tổng giá trị đơn hàng ghi nhận, **chưa được coi là doanh thu kế toán**. Quy ước đang dùng là chỉ tính các đơn có `current_status = 'paid'`, chưa xử lý các tình huống hoàn tiền, thanh toán từng phần hoặc trạng thái thay đổi sau ngày đặt. Mỗi chỉ số thực tế cần định nghĩa nghiệp vụ rõ ràng.

Truy vấn tổng giá trị đơn đang ở trạng thái `paid` theo **ngày đặt hàng**:

```sql
SELECT
    order_date,
    SUM(gross_amount) AS paid_order_value
FROM fact_orders
WHERE current_status = 'paid'
GROUP BY order_date
ORDER BY order_date;
```

Kết quả với dữ liệu giả định:

| order_date | paid_order_value (VND) |
| --- | ---: |
| 2026-12-01 | 500.000 |
| 2026-12-02 | 100.000 |

Nếu ngày hôm sau đơn 101 được hoàn tiền hoặc điều chỉnh, **kết quả có thể thay đổi** khi dữ liệu kho được đồng bộ. Muốn báo cáo “trạng thái đúng như tại thời điểm cuối mỗi ngày”, cần lưu ảnh chụp trạng thái, lịch sử thay đổi hoặc mô hình thời gian phù hợp; chỉ lưu `current_status` sẽ không đủ tái dựng mọi mốc quá khứ.

### 3.2. Fact, dimension và data mart là gì?

Trong kho dữ liệu quan hệ, một mô hình phân tích thường có:

- **Bảng fact (sự kiện/số đo):** lưu số lượng, số tiền, lượt giao dịch hoặc các số đo gắn với một mức chi tiết xác định. Ví dụ một hàng/đơn hàng hoặc một hàng/dòng sản phẩm của đơn.
- **Bảng dimension (chiều phân tích):** mô tả đối tượng dùng để lọc hoặc nhóm, như khách hàng, sản phẩm, ngày, địa điểm và kênh bán.
- **Data mart:** tập dữ liệu phân tích được tổ chức cho một miền nghiệp vụ hoặc nhóm sử dụng, chẳng hạn doanh thu, tài chính hay chăm sóc khách hàng.

Ví dụ, nếu có bảng fact ở **mức dòng đơn hàng**, việc cộng `order_total` đã lặp lại trên mỗi dòng có thể gây **đếm trùng doanh thu**. Vì vậy, luôn xác định grain trước khi viết phép `SUM` hoặc nối các bảng.

Kho dữ liệu không bắt buộc phải dùng mô hình hình sao (*star schema*), nhưng fact/dimension là những khái niệm hữu ích để học cách tổ chức truy vấn phân tích rõ ràng.

### 3.3. Tại sao kho dữ liệu thường khác thiết kế tác nghiệp?

Tác nghiệp thường tối ưu các cập nhật nhỏ, tính toàn vẹn và truy vấn theo khóa. Phân tích thường tối ưu **đọc nhiều dữ liệu, tổng hợp theo cột và chạy song song**. Vì vậy, nhiều hệ phân tích dùng lưu trữ dạng cột, nén dữ liệu, phân vùng theo thời gian và khả năng thực thi phân tán.

Đây là **xu hướng thiết kế**, không phải quy luật tuyệt đối: DBMS tác nghiệp cũng có thể phân tích; kho dữ liệu cũng có thể quản lý cập nhật và giao dịch tùy sản phẩm.

## 4. Hồ dữ liệu: lưu dữ liệu đa dạng để xử lý và khai thác

**Hồ dữ liệu (data lake)** là kiến trúc lưu trữ tập dữ liệu ở nhiều định dạng, thường trên hệ lưu trữ đối tượng hoặc hạ tầng tệp phân tán. Nó hữu ích khi tổ chức cần giữ **dữ liệu thô và bán cấu trúc**, tích hợp nguồn mới linh hoạt hoặc phục vụ các công việc phân tích, khoa học dữ liệu và học máy.

Ví dụ dữ liệu đưa vào hồ:

| Loại dữ liệu | Ví dụ | Công dụng tiềm năng |
| --- | --- | --- |
| Có cấu trúc | Tệp CSV hoặc Parquet xuất từ đơn hàng, sản phẩm, tồn kho. | Ghép và phân tích dữ liệu nguồn, lưu lịch sử. |
| Bán cấu trúc | Log JSON, sự kiện `add_to_cart`, dữ liệu từ API. | Phân tích hành vi, lỗi hệ thống, hành trình người dùng. |
| Phi cấu trúc | Ảnh sản phẩm, tài liệu PDF, bản ghi âm nếu được phép lưu. | Tìm kiếm, khai thác nội dung, xử lý bằng mô hình học máy. |

Một cách sắp xếp đối tượng minh họa:

```text
lake/
  raw/
    orders/ingest_date=2026-12-15/part-001.json
    clickstream/event_date=2026-12-14/part-001.json
    products/images/A12.jpg
  standardized/
    orders/order_date=2026-12-14/part-001.parquet
  curated/
    sales/daily_order_value/part-001.parquet
```

Các tên thư mục chỉ là **quy ước minh họa**. Không phải hệ lưu trữ nào cũng có thư mục vật lý theo đúng nghĩa; trên object storage, đó có thể là tiền tố của tên đối tượng. Phân vùng theo ngày chỉ có ích nếu phù hợp mẫu đọc và quy mô dữ liệu.

### 4.1. Schema-on-read và schema-on-write

Một cách phân biệt thường gặp:

- **Schema-on-write:** dữ liệu được kiểm tra, chuyển đổi theo cấu trúc mong đợi trước hoặc trong lúc ghi vào một lớp dữ liệu. Kho dữ liệu quản trị chặt chẽ thường dùng cách này.
- **Schema-on-read:** dữ liệu có thể được lưu ở dạng thô trước; khi đọc, công cụ phân tích diễn giải và áp dụng lược đồ tương ứng. Hồ dữ liệu thường tạo điều kiện thuận lợi cho cách này.

Đây là **lựa chọn trong đường đi xử lý**, không phải hai quy tắc tuyệt đối loại trừ nhau. Một hồ dữ liệu có thể chứa bảng được kiểm tra lược đồ nghiêm ngặt, còn kho dữ liệu có thể tiếp nhận dữ liệu thô vào vùng staging trước khi biến đổi.

**Lưu tệp không đồng nghĩa với có thể truy vấn ngay bằng SQL.** Muốn đọc dữ liệu trong lake, thường cần công cụ tính toán/truy vấn, bộ đọc định dạng, metadata/catalog và quyền truy cập. Với dữ liệu nhiều nguồn, việc duy trì chất lượng, khám phá và theo dõi nguồn gốc là điều kiện để hồ dữ liệu thực sự hữu ích.

### 4.2. Hồ dữ liệu có phải nơi lưu mọi thứ vô thời hạn?

Không. Cần quy định dữ liệu nào được phép đưa vào, mức độ nhạy cảm, thời gian giữ lại, dung lượng, phân quyền và phương án xóa. “Lưu thô” **không** có nghĩa miễn kiểm soát bảo mật, bản quyền dữ liệu hoặc dữ liệu cá nhân. Nếu không có catalog, quy ước và quản trị, hồ dữ liệu có thể trở thành nơi chứa tệp khó tìm, khó tin cậy và tốn chi phí.

## 5. Ba thành phần phối hợp trong một kiến trúc

Trong hệ thống bán hàng, **luồng tác nghiệp** và **luồng phân tích** thường được tách:

```mermaid
flowchart LR
    A["Ứng dụng bán hàng"] -->|Đọc / ghi đơn| B[("CSDL tác nghiệp")]
    B -->|Batch hoặc CDC| C["Nạp và biến đổi dữ liệu"]
    C --> D[("Kho dữ liệu")]
    C --> E[("Hồ dữ liệu")]
    F["Log, lượt xem, CSV, tệp khác"] --> E
    E -->|Lọc, kiểm tra, chuẩn hóa| G["Xử lý dữ liệu lake"]
    G --> D
    D --> H["BI / Dashboard / Báo cáo"]
    E -->|Qua engine phù hợp| I["Khám phá dữ liệu / ML"]
```

Sơ đồ là **một kiến trúc khả dĩ**: không bắt buộc mọi hệ thống phải có cả ba nơi, cũng không bắt buộc dữ liệu phải đi qua hồ trước khi vào kho. Có thể đồng bộ trực tiếp từ DBMS tác nghiệp sang kho, dùng hồ làm nơi tiếp nhận dữ liệu thô, hoặc nạp dữ liệu khác nhau bằng những tuyến khác nhau.

Một tình huống điển hình:

1. Khách đặt đơn trên ứng dụng. Dịch vụ nghiệp vụ kiểm tra điều kiện và ghi đơn vào **CSDL tác nghiệp**.
2. Hệ thống nạp dữ liệu lấy đơn mới hoặc thay đổi trạng thái từ nguồn tác nghiệp. Nếu cần lưu dấu vết dữ liệu gốc, nó có thể ghi các bản ghi/sự kiện vào **hồ dữ liệu**.
3. Bước xử lý chuẩn hóa tên trạng thái, đơn vị tiền tệ, ngày, loại bản ghi và đối chiếu trùng lặp.
4. Dữ liệu đã được kiểm tra và mô hình hóa được đưa vào **kho dữ liệu** để chạy báo cáo.
5. Dashboard đọc chỉ số từ kho; nhóm khoa học dữ liệu có thể khai thác dữ liệu lịch sử/sự kiện thô qua công cụ dành cho hồ.

Khi đơn hàng trong hệ tác nghiệp thay đổi, báo cáo trên kho có thể chưa thay đổi ngay. **Độ mới (freshness)** của dữ liệu phân tích phụ thuộc tần suất, độ trễ, lỗi và chính sách đồng bộ của đường truyền dữ liệu.

## 6. ETL, ELT, batch, streaming và CDC: dữ liệu đi từ đâu đến đâu?

Phần nối các hệ thống thường được gọi là **data pipeline (đường ống dữ liệu)**. Các thuật ngữ sau mô tả những việc khác nhau, không phải những nhãn thay thế hoàn toàn cho nhau.

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Extract (trích xuất)** | Đọc dữ liệu từ nguồn. | Lấy thay đổi đơn hàng từ hệ tác nghiệp. |
| **Transform (biến đổi)** | Làm sạch, đổi kiểu, đối chiếu mã, khử trùng, chuẩn hóa và tính giá trị dẫn xuất. | Chuẩn hóa trạng thái `PAID`/`paid`; thống nhất đơn vị tiền tệ. |
| **Load (nạp)** | Ghi dữ liệu vào đích. | Nạp `fact_orders` vào kho. |
| **ETL** | Extract → Transform → Load: biến đổi trước khi nạp vào đích phân tích. | Chuẩn hóa dữ liệu tại tầng xử lý rồi ghi bảng báo cáo. |
| **ELT** | Extract → Load → Transform: nạp dữ liệu trước, biến đổi trong nền tảng đích. | Nạp bảng staging rồi dùng SQL tạo bảng phân tích. |
| **Batch** | Xử lý theo đợt, ví dụ 15 phút hoặc cuối ngày. | Tạo báo cáo mỗi đêm. |
| **Streaming** | Xử lý dòng sự kiện liên tục hoặc gần liên tục. | Nhận sự kiện ứng dụng từng đợt rất nhỏ khi chúng phát sinh. |
| **CDC (Change Data Capture)** | Thu nhận thay đổi tại nguồn, như thêm/sửa/xóa bản ghi, qua log hoặc cơ chế khác. | Phát hiện đơn 101 chuyển từ `pending` sang `paid`. |

**CDC không tự động làm dữ liệu kho hoàn toàn chính xác.** Đường ống vẫn phải xét đến sự kiện lặp lại, sai thứ tự, xóa bản ghi, sửa dữ liệu cũ, lỗi nạp lại và khôi phục sau gián đoạn. Nếu một đơn xuất hiện hai lần trong bảng fact vì nạp lặp, phép cộng tiền có thể sai; cần **idempotency**, khóa/định danh ổn định hoặc quy tắc cập nhật phù hợp.

### 6.1. Thời điểm phát sinh và thời điểm nhận dữ liệu

Đừng nhầm:

- **Event time / business time:** thời điểm giao dịch hoặc sự kiện thực sự xảy ra.
- **Ingestion time:** thời điểm hệ phân tích nhận được bản ghi.
- **Processing time:** thời điểm bước tính toán xử lý bản ghi.

Ví dụ đơn được đặt lúc 23:58 ngày 14/12 nhưng hệ phân tích chỉ nhận lúc 00:05 ngày 15/12. Báo cáo “đơn đặt ngày 14/12” phải dựa trên **thời điểm đặt hàng** theo múi giờ kinh doanh đã quy ước, không vô tình nhóm theo thời điểm nạp.

Với dữ liệu đến muộn hoặc sự kiện thay đổi sau đó, kiến trúc báo cáo có thể cần **tính lại khoảng thời gian trước đó** hoặc duy trì lịch sử/snapshot. Mục tiêu “báo cáo gần thời gian thực” phải đi kèm mức chậm trễ cho phép, cách sửa sai và phương pháp giám sát.

### 6.2. Chất lượng dữ liệu trong đường ống

Các kiểm tra tối thiểu đáng cân nhắc gồm:

- **Tính đầy đủ:** có thiếu ngày, thiếu bản ghi, thiếu mã khách hoặc thiếu trường bắt buộc không?
- **Tính duy nhất:** `order_id` xuất hiện nhiều lần có phải bản cập nhật hợp lệ hay bản ghi nạp trùng?
- **Tính hợp lệ:** tiền có âm trái quy tắc, trạng thái có ngoài danh mục, ngày có sai định dạng không?
- **Tính nhất quán:** bản ghi đơn hàng và thanh toán có cùng quy ước mã, tiền tệ, múi giờ không?
- **Tính kịp thời:** dữ liệu nạp mới nhất cách thời điểm hiện tại bao lâu; có đợt xử lý thất bại không?

Quy định dữ liệu sai bị loại bỏ, cách ly hay giữ kèm cờ cảnh báo là một phần của **thiết kế pipeline**, cần khả năng theo dõi và xử lý lại.

## 7. So sánh trực tiếp

| Tiêu chí | CSDL tác nghiệp | Kho dữ liệu | Hồ dữ liệu |
| --- | --- | --- | --- |
| **Mục đích chính** | Vận hành nghiệp vụ hiện tại. | Phân tích và báo cáo nhất quán. | Lưu và khai thác dữ liệu đa dạng, kể cả thô. |
| **Truy vấn điển hình** | Lấy/sửa vài bản ghi theo khóa; tạo giao dịch. | Lọc, nối, nhóm, tổng hợp trên dữ liệu lớn. | Đọc, khám phá, xử lý tệp/sự kiện; truy vấn tùy công cụ. |
| **Dữ liệu thường gặp** | Thực thể và trạng thái nghiệp vụ. | Dữ liệu lịch sử đã tích hợp, chuẩn hóa, mô hình hóa. | CSV, JSON, Parquet, log, hình ảnh, dữ liệu nguồn khác. |
| **Cấu trúc** | Thường có cấu trúc/ràng buộc phục vụ tính đúng. | Thường có bảng hoặc mô hình phân tích rõ ràng. | Có thể từ thô đến đã chuẩn hóa; lược đồ áp dụng theo lớp. |
| **Cập nhật** | Liên tục, nhiều yêu cầu nhỏ. | Nạp theo đợt, vi lô hoặc luồng tùy kiến trúc. | Nạp tệp/sự kiện; sửa/xóa tùy định dạng, engine và quản trị. |
| **Độ mới** | Phục vụ trạng thái mà ứng dụng cần nhìn thấy theo hợp đồng nhất quán. | Phụ thuộc lịch và độ trễ pipeline; có thể gần thời gian thực. | Phụ thuộc nạp và xử lý; không có bảo đảm chung. |
| **Toàn vẹn và giao dịch** | Thường là yêu cầu thiết yếu của hoạt động ghi nghiệp vụ. | Cần tính đúng của số liệu và quy tắc mô hình; giao dịch tùy hệ quản trị. | Phụ thuộc cách tổ chức tệp/bảng và công nghệ sử dụng. |
| **Tối ưu điển hình** | Độ trễ thao tác nhỏ, ghi đồng thời, truy cập chọn lọc. | Quét/đọc cột, tổng hợp, truy vấn lịch sử. | Chi phí lưu trữ, mở rộng định dạng, xử lý khối lượng lớn. |

**Lưu ý:** bảng mô tả **vai trò phổ biến**, không phải giới hạn kỹ thuật cứng. Một sản phẩm hoặc nền tảng có thể cung cấp nhiều vai trò, nhưng cần đánh giá thực tế bằng truy vấn, tải, tính năng giao dịch, chi phí và yêu cầu vận hành.

## 8. Data lakehouse và data mart nằm ở đâu?

Hai thuật ngữ thường xuất hiện khi tìm hiểu kiến trúc hiện đại:

**Data lakehouse** cố gắng kết hợp tính linh hoạt và chi phí lưu trữ của hồ dữ liệu với khả năng quản lý dữ liệu dạng bảng và truy vấn phân tích gần với kho dữ liệu. Kiến trúc này thường dựa vào **định dạng bảng và metadata** hỗ trợ những tính năng như quản lý phiên bản, cập nhật/xóa, kiểm soát schema hoặc giao dịch tùy công nghệ. Không phải bất kỳ thư mục tệp Parquet nào cũng tự động là lakehouse, và mức bảo đảm ACID phải kiểm tra theo hệ cụ thể.

**Data mart** là một phần dữ liệu phân tích phục vụ một bộ phận hoặc miền nghiệp vụ, ví dụ mart doanh thu, nhân sự hay sản phẩm. Nó có thể nằm trong kho dữ liệu, được dựng từ lakehouse hoặc là tập dữ liệu độc lập. Data mart không phải một nguồn tác nghiệp mới chỉ vì được dùng trong một dashboard.

Một nền tảng cũng có thể vừa lưu bản thô, vừa cung cấp bảng được quản trị để truy vấn SQL; vì vậy **tên tiếp thị của dịch vụ chưa đủ để quyết định vai trò**. Hãy kiểm tra dữ liệu đi vào, hợp đồng truy cập, cách cập nhật, chất lượng và người sử dụng.

## 9. Ví dụ quyết định kiến trúc theo quy mô

### Trường hợp A — Ứng dụng nhỏ, một nguồn dữ liệu

Ứng dụng quản lý lịch hẹn có vài nghìn lịch và chỉ cần báo cáo “số lượt đặt theo ngày”:

- DBMS tác nghiệp có thể đáp ứng cả chức năng đặt lịch lẫn truy vấn tổng hợp định kỳ.
- Tạo chỉ mục phù hợp, đo tải, xem xét bảng tổng hợp hoặc bản sao đọc nếu báo cáo gây ảnh hưởng.
- **Chưa có lý do bắt buộc** để vận hành đồng thời cả kho và hồ dữ liệu.

### Trường hợp B — Doanh nghiệp bán hàng đa kênh

Hệ thống có các nguồn đơn hàng, thanh toán, quản lý kho, CRM và quảng cáo; lãnh đạo cần báo cáo thống nhất:

- Mỗi hệ tác nghiệp tiếp tục giữ trách nhiệm xử lý nghiệp vụ riêng.
- Dùng pipeline để tích hợp, làm sạch, chuẩn hóa mã và đơn vị đo.
- Kho dữ liệu hoặc nền tảng phân tích tương đương là nơi thuận lợi để định nghĩa chỉ số chung và phục vụ BI.
- Có thể thêm hồ dữ liệu để lưu log sự kiện, dữ liệu chưa rõ cách sử dụng và bản ghi thô phục vụ kiểm tra hoặc xử lý lại.

### Trường hợp C — Phân tích hành vi và dữ liệu đa định dạng

Đơn vị cần giữ luồng sự kiện click, tệp văn bản, ảnh và dữ liệu xuất từ đối tác:

- Hồ dữ liệu có thể tiếp nhận nhiều loại tệp theo các quy tắc phân quyền, catalog và vòng đời.
- Đội phân tích hoặc ML dùng công cụ phù hợp để làm sạch, biến đổi và khai thác.
- Các số liệu đã được định nghĩa rõ, cần báo cáo lặp lại, có thể được xuất thành mart/kho dữ liệu hoặc bảng lakehouse được quản trị.

Trong cả ba trường hợp, cần đánh giá **khối lượng dữ liệu, độ mới, tính đúng, độ trễ, số lượng nguồn, khả năng đội ngũ, bảo mật, chi phí vận hành và độ khó khôi phục**. Bổ sung hệ thống mới đồng nghĩa bổ sung đồng bộ, giám sát và xử lý lỗi.

## 10. Các rủi ro cần kiểm soát khi tách dữ liệu

### 10.1. Định nghĩa chỉ số phải nhất quán

“Doanh thu ngày 01/12” có thể mang nhiều ý nghĩa: tổng giá trị đơn **đặt** trong ngày, tổng tiền **thanh toán** trong ngày hay doanh thu **được ghi nhận** theo chính sách kế toán. Những phép tính này khác nhau.

Nếu nguồn tác nghiệp lưu trạng thái hiện tại và kho chỉ sao chép trạng thái, truy vấn theo **ngày đặt** sẽ không nhất thiết cho kết quả của **doanh thu nhận trong ngày**. Cần định nghĩa sự kiện thời gian đúng, trạng thái hoàn/huỷ, đơn vị tiền tệ, độ trễ cập nhật và lịch sử thay đổi.

### 10.2. Bảo mật và quyền truy cập

- Chỉ cấp tài khoản ứng dụng, pipeline và người phân tích **quyền cần thiết**; thường không cho tài khoản BI sửa bảng tác nghiệp.
- Hạn chế sao chép thông tin cá nhân sang mọi tầng; áp dụng che giấu, giảm thiểu hoặc xử lý dữ liệu nhạy cảm theo yêu cầu phù hợp.
- Bảo vệ dữ liệu khi truyền và lưu trữ; kiểm soát khóa mã hóa, nhật ký truy cập và thời gian lưu.
- Không giả định dữ liệu đã mã hóa hoặc băm luôn là **ẩn danh**; khả năng tái định danh còn phụ thuộc ngữ cảnh.

### 10.3. Theo dõi nguồn gốc và khả năng khôi phục

**Data lineage (dòng dõi dữ liệu)** cho biết bảng/chỉ số được tạo từ nguồn nào, qua bước biến đổi nào và thời điểm nào. Khi báo cáo lệch, phải có khả năng lần về dữ liệu gốc, phát hiện lỗi và chạy lại pipeline.

Các chỉ số vận hành hữu ích gồm độ trễ đồng bộ, số bản ghi nạp/thất bại, tỷ lệ lỗi kiểm tra, số lần chạy lại và thời điểm cập nhật dữ liệu cuối cùng. Với dữ liệu quan trọng, cần xác định cơ chế backup và restore ở từng tầng; **hồ dữ liệu không tự động thay thế cho sao lưu và phương án khôi phục của nguồn tác nghiệp**.

### 10.4. Tính nhất quán giữa các tầng

Kho và hồ có thể chứa **bản sao hoặc phiên bản khác thời điểm** của dữ liệu tác nghiệp. Ví dụ lệnh hủy đơn đã hoàn tất trong hệ chính nhưng kho mới cập nhật sau vài phút.

Giao diện báo cáo cần thể hiện thời điểm làm mới hoặc độ trễ kỳ vọng. Các thao tác quyết định nghiệp vụ ngay lập tức (như xác nhận còn đủ tồn kho khi thanh toán) thường phải dựa vào nguồn và cơ chế nhất quán thích hợp, không lấy một bản sao phân tích có độ trễ làm nguồn quyết định duy nhất.

## 11. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “OLTP là tên một sản phẩm cơ sở dữ liệu.” | OLTP mô tả khối lượng công việc xử lý giao dịch; nhiều loại DBMS có thể phục vụ nó. |
| “Kho dữ liệu chỉ là bản sao nguyên xi của CSDL tác nghiệp.” | Kho thường tích hợp nhiều nguồn, làm sạch, định nghĩa số liệu và tổ chức cho truy vấn phân tích. |
| “OLAP có nghĩa dữ liệu luôn là thời gian thực.” | OLAP mô tả kiểu phân tích; độ mới phụ thuộc pipeline và kiến trúc triển khai. |
| “Hồ dữ liệu là một cơ sở dữ liệu SQL với bảng được định nghĩa sẵn.” | Lake có thể chứa tệp đa định dạng; truy vấn SQL cần thêm công cụ/bảng và metadata phù hợp. |
| “Dữ liệu thô không cần kiểm soát.” | Dữ liệu thô vẫn cần quyền truy cập, nguồn gốc, chất lượng, chính sách giữ và xóa. |
| “Có dữ liệu trong lake thì SQL có thể nối mọi tệp tự động.” | Phải có engine đọc định dạng, schema, catalog và logic nối phù hợp. |
| “Cứ thêm kho dữ liệu là báo cáo sẽ không sai.” | Sai số có thể đến từ định nghĩa KPI, dữ liệu nguồn, nạp trùng, độ trễ và phép biến đổi. |
| “Mọi dự án đều phải có OLTP, warehouse và lake ngay từ đầu.” | Kiến trúc nên tăng theo nhu cầu có kiểm chứng và năng lực vận hành. |

## 12. Tự kiểm tra và vận dụng

**Câu 1.** Hệ thống vừa nhận thanh toán và cần lập tức đổi trạng thái đơn hàng. Nên ưu tiên thành phần nào?

**Gợi ý trả lời:** cơ sở dữ liệu tác nghiệp của dịch vụ liên quan, với giao dịch và quy tắc xử lý trạng thái phù hợp; kho phân tích đồng bộ sau theo chính sách độ mới đã chọn.

**Câu 2.** Ban quản lý muốn báo cáo tổng giá trị đơn đã thanh toán theo quý của ba kênh bán trong ba năm. Dữ liệu lại nằm ở ba hệ thống khác nhau. Hướng kiến trúc nào phù hợp?

**Gợi ý trả lời:** tích hợp và chuẩn hóa dữ liệu từ các nguồn vào kho dữ liệu hoặc nền tảng phân tích tương đương; xác định cách hợp nhất mã kênh, múi giờ, trạng thái, đơn vị tiền và quy tắc trùng đơn trước khi tổng hợp.

**Câu 3.** Nhóm phân tích muốn lưu hàng triệu sự kiện `product_view` dạng JSON, ảnh sản phẩm và các tệp xuất từ đối tác để dùng cho nhiều nghiên cứu khác nhau. Vai trò của hồ dữ liệu là gì?

**Gợi ý trả lời:** lưu các định dạng đa dạng và dữ liệu thô có quản trị; về sau dùng engine/công cụ phù hợp để đọc, chuẩn hóa và đưa dữ liệu đã kiểm tra vào bảng hoặc công cụ phục vụ phân tích.

**Câu 4.** Một đơn đặt ngày 14/12 nhưng sự kiện CDC đến kho vào ngày 15/12. Muốn thống kê số đơn **theo ngày đặt**, phải dùng ngày nào?

**Gợi ý trả lời:** ngày đặt từ trường nghiệp vụ sau khi đã thống nhất múi giờ; ngày nạp chỉ phản ánh thời điểm pipeline nhận được dữ liệu.

**Câu 5.** Dashboard sáng nay thiếu các đơn mới dù trang quản lý đơn hàng đang hiển thị đầy đủ. Điều gì cần kiểm tra trước?

**Gợi ý trả lời:** lịch và trạng thái pipeline, lần đồng bộ gần nhất, độ trễ CDC/batch, bản ghi lỗi và điều kiện lọc của báo cáo. Không vội sửa dữ liệu tác nghiệp khi chưa xác định nguyên nhân.

**Câu 6.** Kho dữ liệu có mỗi đơn hàng lặp hai dòng do một lần nạp lại. Vì sao chỉ số tổng giá trị có thể sai, và cần xử lý thế nào?

**Gợi ý trả lời:** phép `SUM` cộng cả hai bản sao; cần xác định grain, khóa duy nhất, phân biệt bản cập nhật với bản ghi trùng và áp dụng quy tắc nạp có thể chạy lại an toàn (idempotent).

## Ghi nhớ

- **CSDL tác nghiệp:** giữ trạng thái đúng để ứng dụng xử lý nghiệp vụ; ưu tiên giao dịch, toàn vẹn và thao tác đọc/ghi thường xuyên.
- **Kho dữ liệu:** biến dữ liệu thành nguồn phân tích được tổ chức, tích hợp và định nghĩa chỉ số rõ ràng; ưu tiên tổng hợp, lịch sử và truy vấn báo cáo.
- **Hồ dữ liệu:** cung cấp nơi lưu dữ liệu đa dạng, kể cả dữ liệu thô, để xử lý và khai thác linh hoạt; cần công cụ đọc, catalog và quản trị.

Mối quan hệ giữa ba thành phần là **dòng dữ liệu và mục đích sử dụng**: nghiệp vụ phát sinh dữ liệu, pipeline đưa dữ liệu đến nơi lưu/truy vấn phù hợp, còn công cụ phân tích tạo thông tin cho quyết định. Khi thiết kế, luôn hỏi: **ai ghi, ai đọc, cần câu trả lời mới đến mức nào, dữ liệu phải đúng theo quy tắc nào và hệ thống có thể vận hành đến đâu?**
