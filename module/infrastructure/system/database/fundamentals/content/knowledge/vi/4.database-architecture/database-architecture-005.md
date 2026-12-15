# OLTP và OLAP: khác biệt giữa xử lý giao dịch và phân tích

Một ứng dụng thương mại điện tử cần làm hai việc tưởng như giống nhau vì đều sử dụng dữ liệu đơn hàng:

- **Khi khách nhấn “Đặt hàng”**, hệ thống phải ghi nhận đơn, kiểm tra tồn kho và bảo đảm không bán quá số lượng còn lại.
- **Khi nhà quản lý hỏi “Doanh thu theo khu vực trong 12 tháng qua thay đổi thế nào?”**, hệ thống phải đọc, tổng hợp và so sánh rất nhiều giao dịch đã xảy ra.

Hai tình huống đòi hỏi cách tổ chức và xử lý dữ liệu khác nhau. **OLTP** (Online Transaction Processing) tối ưu cho **xử lý giao dịch hoạt động hằng ngày**; **OLAP** (Online Analytical Processing) tối ưu cho **phân tích dữ liệu để hiểu xu hướng và hỗ trợ quyết định**.

Bài học thuộc chương **Kiến trúc cơ sở dữ liệu** của module **DATABASE_FUNDAMENTALS**. Kiến thức về bảng, khóa, ràng buộc, SQL, giao dịch, chỉ mục và truy cập đồng thời giúp lý giải vì sao hai loại khối lượng công việc (*workload*) thường cần thiết kế khác nhau, và vì sao kho dữ liệu phân tích có thể tách khỏi cơ sở dữ liệu của ứng dụng.

## 1. OLTP và OLAP giải quyết hai loại câu hỏi

**OLTP** trả lời các câu hỏi như:

- “Khách hàng này đã đặt đơn hàng mới thành công chưa?”
- “Sản phẩm A còn đủ 2 đơn vị để bán không?”
- “Có thể chuyển tiền giữa hai tài khoản mà không làm mất hoặc nhân đôi số tiền không?”
- “Trạng thái hiện tại của đơn #1052 là gì?”

**OLAP** trả lời các câu hỏi như:

- “Doanh thu thuần của từng danh mục thay đổi theo tháng ra sao?”
- “Nhóm khách nào quay lại mua hàng nhiều nhất trong quý trước?”
- “Tỉ lệ hủy đơn giữa các khu vực có chênh lệch đáng kể không?”
- “Các hoạt động khuyến mãi ảnh hưởng đến giá trị đơn hàng trung bình thế nào?”

Cùng một sự kiện đặt hàng có thể phục vụ cả hai mục đích: trước hết là giao dịch cần xử lý **đúng**, sau đó là dữ liệu được **tổng hợp và diễn giải**.

| Tiêu chí | OLTP — xử lý giao dịch | OLAP — xử lý phân tích |
| --- | --- | --- |
| **Mục tiêu** | Phục vụ thao tác nghiệp vụ đang diễn ra; bảo toàn trạng thái hợp lệ. | Khám phá, tổng hợp, so sánh dữ liệu để trả lời câu hỏi kinh doanh. |
| **Người sử dụng** | Ứng dụng, API, giao dịch viên, khách hàng; nhiều yêu cầu đồng thời. | Nhà phân tích, báo cáo BI, bộ phận vận hành, quản lý, khoa học dữ liệu. |
| **Kiểu thao tác** | Thường là chèn, sửa, xóa và đọc số ít bản ghi theo khóa. | Thường đọc nhiều hàng, lọc, kết hợp, gom nhóm, tính toán tổng hợp. |
| **Phạm vi dữ liệu** | Trạng thái hiện hành và lịch sử cần cho nghiệp vụ. | Lịch sử dài, dữ liệu từ nhiều nguồn, đôi khi kèm các bản tổng hợp. |
| **Độ trễ mong muốn** | Thường phản hồi rất nhanh, theo yêu cầu tương tác của người dùng. | Một truy vấn phức tạp có thể chạy từ giây đến phút, tùy dữ liệu và SLA. |
| **Ưu tiên nhất quán** | Giao dịch, ràng buộc và xử lý đồng thời phù hợp với yêu cầu nghiệp vụ. | Nhất quán của số liệu, định nghĩa chỉ số, phạm vi và thời điểm dữ liệu. |
| **Cấu trúc thường gặp** | Bảng theo thực thể, thường được chuẩn hóa để giảm bất nhất. | Mô hình chiều (*dimensional*), star schema, bảng tổng hợp, lưu trữ cột. |
| **Cách đo hiệu quả** | Độ trễ p95/p99, throughput, tỉ lệ lỗi, mức tranh chấp khóa. | Thời gian truy vấn, chi phí tài nguyên, thời gian cập nhật dữ liệu, độ đúng chỉ số. |

Đây là **đặc điểm thường gặp**, không phải luật tuyệt đối. OLTP vẫn có truy vấn thống kê; OLAP vẫn có thao tác nạp và cập nhật dữ liệu. Một số hệ thống hiện đại hỗ trợ đồng thời cả hai loại tải.

## 2. Hiểu đúng chữ “transaction” và “analytical”

### 2.1. Giao dịch không chỉ là thanh toán

Trong cơ sở dữ liệu, **giao dịch (transaction)** là đơn vị thực thi gồm một hay nhiều thao tác có quy tắc xác nhận hoặc hoàn tác. Đăng ký tài khoản, đặt lịch, cập nhật tồn kho, ghi nhận điểm thi đều có thể là giao dịch OLTP, dù không liên quan đến tiền.

Ví dụ thao tác đặt hàng có thể cần hoàn thành một nhóm bước:

1. Kiểm tra hàng còn đủ theo điều kiện hiện tại.
2. Giảm tồn kho.
3. Tạo đơn hàng.
4. Tạo các dòng sản phẩm trong đơn.
5. Xác nhận giao dịch khi các bước trong CSDL đều thành công.

Nếu không ghi được dòng sản phẩm cuối cùng, hệ thống cần tránh trạng thái “đã trừ kho nhưng không tồn tại đơn hàng hợp lệ”. DBMS hỗ trợ **ACID** và cơ chế truy cập đồng thời để ứng dụng xây dựng quy trình đáng tin cậy.

### 2.2. Phân tích không có nghĩa “chỉ vẽ biểu đồ”

Một truy vấn OLAP có thể truy xuất hàng triệu dòng, liên kết dữ liệu bán hàng với sản phẩm, thời gian và khu vực, tính số liệu theo tháng, so sánh với cùng kỳ, hoặc tạo dữ liệu cho mô hình dự báo. Dashboard chỉ là một cách trình bày kết quả.

Ví dụ, câu hỏi “tháng nào có doanh thu cao nhất?” khác câu hỏi “đơn hàng #1052 hiện là trạng thái gì?”. Câu thứ nhất đòi hỏi định nghĩa **doanh thu**, **tháng** và **phạm vi dữ liệu**, không chỉ một câu `SUM(amount)`.

## 3. Ví dụ OLTP: xử lý đơn hàng an toàn

Giả sử ứng dụng sử dụng PostgreSQL với một lược đồ tối giản:

```sql
CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku        VARCHAR(40) NOT NULL UNIQUE,
    price      NUMERIC(12, 2) NOT NULL CHECK (price >= 0),
    on_hand    INTEGER NOT NULL CHECK (on_hand >= 0)
);

CREATE TABLE orders (
    order_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status     VARCHAR(20) NOT NULL
               CHECK (status IN ('pending', 'paid', 'cancelled')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE order_items (
    order_id   BIGINT NOT NULL REFERENCES orders(order_id),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, product_id)
);
```

Đây là **lược đồ minh họa**, giả định mỗi sản phẩm xuất hiện tối đa một dòng trong một đơn. Trong hệ thống thật, `customer_id` nên có khóa ngoại đến bảng khách hàng; trạng thái thanh toán và hoàn trả có thể cần thực thể riêng.

Một thao tác giảm tồn kho an toàn hơn cách “đọc số tồn rồi ghi lại số mới” là **cập nhật có điều kiện**:

```sql
-- PostgreSQL: truyền :product_id và :quantity bằng tham số phù hợp với driver.
UPDATE products
SET on_hand = on_hand - :quantity
WHERE product_id = :product_id
  AND on_hand >= :quantity
RETURNING product_id, on_hand;
```

Ký hiệu `:product_id`, `:quantity` biểu thị **tham số ứng dụng**, không phải cú pháp placeholder duy nhất của PostgreSQL; driver có thể dùng `$1`, `$2`. Ứng dụng phải kiểm tra có **đúng một hàng được cập nhật**. Nếu không có hàng nào, sản phẩm không tồn tại hoặc số tồn không đủ.

Trong một giao dịch, ứng dụng sẽ phối hợp câu cập nhật với thao tác tạo đơn và các dòng đơn. Nếu bất kỳ điều kiện bắt buộc nào thất bại, ứng dụng `ROLLBACK` và trả thông báo phù hợp. Khi nhiều sản phẩm được mua cùng lúc, cần xét thứ tự khóa và cơ chế xử lý deadlock/retry.

**Tại sao đây là OLTP?** Mỗi lần mua chỉ thay đổi một tập bản ghi nhỏ, nhưng có thể có rất nhiều người mua cùng lúc. Hệ thống cần độ trễ thấp, tính đúng đắn và khả năng xử lý tranh chấp khi cùng sửa một sản phẩm.

## 4. Ví dụ OLAP: phân tích doanh thu theo tháng và danh mục

Sau khi hệ thống hoạt động nhiều tháng, bộ phận kinh doanh muốn biết:

> “Mỗi tháng, từng danh mục sản phẩm đóng góp bao nhiêu doanh thu thuần và bao nhiêu sản phẩm đã bán?”

Một mô hình báo cáo đơn giản có thể gồm:

- `fact_sales` — các **dòng bán hàng** đã được chuẩn bị để phân tích;
- `dim_date` — lịch và các thuộc tính tháng, quý, năm;
- `dim_product` — tên và danh mục sản phẩm;
- `dim_region` — khu vực theo quy tắc phân loại của doanh nghiệp.

Ví dụ truy vấn SQL theo kiểu báo cáo:

```sql
SELECT d.calendar_month,
       p.category_name,
       SUM(f.quantity) AS units_sold,
       SUM(f.net_revenue) AS net_revenue
FROM fact_sales AS f
JOIN dim_date AS d
  ON f.date_key = d.date_key
JOIN dim_product AS p
  ON f.product_key = p.product_key
WHERE f.is_finalized = TRUE
  AND d.calendar_month >= '2026-01'
  AND d.calendar_month <= '2026-12'
GROUP BY d.calendar_month, p.category_name
ORDER BY d.calendar_month, net_revenue DESC;
```

Truy vấn giả định bảng chiều có `calendar_month` theo định dạng `YYYY-MM` và `fact_sales.net_revenue` được nạp theo **một định nghĩa doanh thu thuần thống nhất**. Cú pháp `TRUE`, quy tắc so sánh chuỗi và các tối ưu thực thi cần kiểm tra theo hệ quản trị được chọn.

Cần phân biệt rõ: **doanh thu thuần không tự động bằng tổng `quantity × unit_price`**. Nó có thể phải trừ chiết khấu và hoàn tiền, loại đơn chưa thanh toán hoặc hủy, xét thuế, vận chuyển và quy tắc ghi nhận. Nếu định nghĩa sai, dù câu SQL chạy nhanh và cho kết quả có vẻ hợp lý, báo cáo vẫn có thể sai về nghiệp vụ.

**Tại sao đây là OLAP?** Truy vấn nhóm rất nhiều dòng theo các chiều thời gian và danh mục, tính tổng theo những lát cắt khác nhau. Người dùng có thể liên tục thay điều kiện, độ chi tiết hoặc chỉ số để tìm nguyên nhân biến động.

## 5. Hai loại tải ảnh hưởng đến kiến trúc dữ liệu ra sao?

### 5.1. Đặc điểm I/O và truy cập bản ghi

OLTP thường tìm bản ghi theo **khóa chính, khóa duy nhất hoặc điều kiện lọc có chọn lọc cao**. Ví dụ: tìm đúng một đơn hàng theo `order_id`, cập nhật đúng một mặt hàng, tạo một dòng thanh toán.

OLAP thường phải đọc **một lượng lớn dữ liệu** để tổng hợp. Ví dụ: quét các giao dịch của cả năm, đọc một vài cột như ngày, danh mục và số tiền, rồi tính `SUM`/`COUNT`.

| Khía cạnh lưu trữ | Cấu hình OLTP thường ưu tiên | Cấu hình OLAP thường ưu tiên |
| --- | --- | --- |
| **Dạng lưu trữ** | Row-oriented hữu ích khi cần đọc/ghi đầy đủ một số ít hàng. | Column-oriented hữu ích khi chỉ cần vài cột trên rất nhiều hàng. |
| **Chỉ mục** | Khóa chính, chỉ mục phục vụ tra cứu và xác thực giao dịch. | Phân vùng, thống kê, tổ chức theo cột, clustering và các chỉ mục theo engine. |
| **Tác vụ ghi** | Ghi nhỏ, thường xuyên, nhiều người dùng. | Nạp theo lô hoặc luồng; có thể tối ưu cho ghi khối lượng lớn. |
| **Kiểu truy vấn** | Truy cập theo ID, cập nhật có điều kiện, giao dịch ngắn. | Quét dữ liệu, tổng hợp, nhiều phép `JOIN`, truy vấn ad hoc. |
| **Điểm dễ nghẽn** | Tranh chấp hàng/khóa, số kết nối, số giao dịch, I/O ghi. | Dữ liệu bị quét quá lớn, thiếu lọc phân vùng, shuffle, bộ nhớ và chi phí tính toán. |

**Lưu theo hàng (row store):** dữ liệu của một hàng được đặt gần nhau về mặt lưu trữ; thuận tiện khi đọc hoặc ghi phần lớn thuộc tính của vài hàng. **Lưu theo cột (column store):** giá trị của từng cột được đặt gần nhau, thường có khả năng nén tốt và thuận lợi cho các phép tổng hợp trên ít cột.

Đây là mô tả khái quát; thiết kế vật lý còn tùy DBMS. Một DBMS row store có thể chạy báo cáo tốt ở quy mô phù hợp; một kho cột cũng có thể hỗ trợ cập nhật. **OLTP/OLAP phân loại workload**, còn row store/column store mô tả một lựa chọn kỹ thuật.

### 5.2. Chuẩn hóa và mô hình chiều

Trong OLTP, bảng thường được thiết kế theo các thực thể và phụ thuộc dữ liệu để hạn chế dư thừa. Chẳng hạn tên khách hàng nằm trong `customers`; đơn hàng lưu `customer_id` và những dữ liệu cần chụp lại theo lịch sử.

Trong OLAP, thiết kế theo **sự kiện (fact)** và **chiều (dimension)** giúp phân tích linh hoạt hơn:

```mermaid
erDiagram
    DIM_DATE ||--o{ FACT_SALES : "ngày"
    DIM_PRODUCT ||--o{ FACT_SALES : "sản phẩm"
    DIM_REGION ||--o{ FACT_SALES : "khu vực"

    FACT_SALES {
        bigint order_line_id
        integer date_key FK
        integer product_key FK
        integer region_key FK
        integer quantity
        decimal net_revenue
        boolean is_finalized
    }

    DIM_DATE {
        integer date_key PK
        string calendar_month
        integer calendar_year
    }

    DIM_PRODUCT {
        integer product_key PK
        string category_name
        string product_name
    }

    DIM_REGION {
        integer region_key PK
        string region_name
    }
```

Đây là **star schema**: bảng sự kiện `fact_sales` liên kết đến các bảng chiều. Không bắt buộc bảng OLAP nào cũng theo star schema, và bảng chiều có thể cần quản lý lịch sử thuộc tính thay đổi theo thời gian.

### 5.3. “Grain” — hạt dữ liệu — quyết định số liệu có đúng hay không

**Grain** là mức chi tiết chính xác mà **mỗi hàng fact đại diện**. Ví dụ: “mỗi hàng `fact_sales` đại diện một dòng sản phẩm trong một đơn hàng được ghi nhận ở một thời điểm”.

Nếu bạn trộn hàng **cấp đơn hàng** với hàng **cấp dòng sản phẩm** rồi `JOIN` trực tiếp, giá trị đơn hàng có thể bị nhân lên. Ví dụ đơn A có hai dòng sản phẩm và `orders.total_amount = 300`. Khi `JOIN` sang hai dòng rồi `SUM(orders.total_amount)`, kết quả sai thành 600.

Cần chọn một trong các cách phù hợp: tổng hợp về cùng mức grain trước khi `JOIN`, dùng số đo ở fact đúng cấp, hoặc tạo bảng tổng hợp chuyên biệt. **Mô hình chiều giúp đọc dữ liệu dễ hơn, nhưng không thay thế việc định nghĩa đúng grain và chỉ số.**

## 6. Dòng dữ liệu từ OLTP đến OLAP

Nhiều hệ thống chọn tách **cơ sở dữ liệu giao dịch** và **kho dữ liệu phân tích** để tránh báo cáo nặng cạnh tranh tài nguyên với thao tác mua hàng đang diễn ra.

```mermaid
flowchart LR
    U["Khách hàng / nhân viên"] --> APP["Ứng dụng / API"]
    APP --> T[("CSDL OLTP\nđơn hàng, tồn kho")]
    T --> E["CDC hoặc trích xuất\nđịnh kỳ"]
    X["Nguồn khác\nCRM, marketing"] --> E
    E --> P["Làm sạch, đối soát,\nchuẩn hóa, biến đổi"]
    P --> W[("Kho dữ liệu OLAP\nfact và dimension")]
    W --> BI["Báo cáo / dashboard /\ntruy vấn phân tích"]
    BI --> A["Nhà phân tích"]
```

Trong đó:

- **CDC (Change Data Capture)** thu nhận các thay đổi chèn, cập nhật, xóa từ hệ nguồn theo cơ chế của DBMS/connector. CDC có thể dựa vào nhật ký thay đổi hoặc giải pháp tương đương.
- **ETL** (*Extract, Transform, Load*) trích xuất, biến đổi rồi nạp dữ liệu vào hệ đích.
- **ELT** (*Extract, Load, Transform*) nạp dữ liệu vào nơi phân tích trước, sau đó biến đổi bằng khả năng xử lý của hệ đích.
- **Batch** chuyển dữ liệu theo đợt (ví dụ mỗi giờ); **streaming** xử lý liên tục hoặc gần liên tục. Streaming **không tự bảo đảm** mọi báo cáo luôn tức thời hoặc chính xác tuyệt đối.
- **Kho dữ liệu (data warehouse)** lưu dữ liệu tích hợp và có cấu trúc phục vụ phân tích; **data mart** là phạm vi dữ liệu định hướng một bộ phận hoặc chủ đề.

### 6.1. Một sự kiện thay đổi có thể đi qua nhiều bước

Ví dụ một đơn hàng:

1. Lúc **10:00**, khách tạo đơn. Ứng dụng kiểm tra và ghi dữ liệu tại OLTP.
2. Một luồng CDC hoặc công việc trích xuất nhận bản ghi mới.
3. Pipeline chuyển trạng thái, chuẩn hóa thời gian, liên kết dữ liệu danh mục và tính những thước đo cần dùng.
4. Kho OLAP nhận dữ liệu được chuẩn bị.
5. Dashboard cập nhật ở lần tải/refresh tiếp theo.

Mốc giờ trên chỉ minh họa tiến trình; **độ trễ thực tế** phụ thuộc pipeline, khối lượng dữ liệu, lịch nạp và cơ chế làm mới báo cáo.

Khi đơn được hoàn tiền vào ngày hôm sau, pipeline phải cập nhật hoặc ghi thêm thông tin điều chỉnh để doanh thu báo cáo không bị đếm sai. Một hệ OLAP không mặc định nhận được mọi thay đổi từ OLTP chỉ vì hai nơi đều dùng SQL.

### 6.2. Dữ liệu chậm, trùng, sai thứ tự và bị xóa

Các vấn đề cần chủ động xử lý:

| Hiện tượng | Vì sao xảy ra | Biện pháp thường dùng |
| --- | --- | --- |
| **Dữ liệu đến chậm** | Lịch batch, nghẽn pipeline, mạng, sự kiện ngoại tuyến. | Đặt mục tiêu độ tươi (*freshness SLA*), theo dõi độ trễ, hỗ trợ nạp bù. |
| **Sự kiện bị gửi lại** | Retry hoặc cơ chế giao nhận ít nhất một lần. | Khóa sự kiện/phiên bản, xử lý idempotent, deduplicate. |
| **Thay đổi đến không đúng thứ tự** | Nhiều phân vùng, retry, trễ mạng. | Theo dõi phiên bản/offset, thứ tự trong phạm vi được bảo đảm, quy tắc xử lý cập nhật. |
| **Hoàn tiền/hủy sau bán** | Nghiệp vụ thay đổi trạng thái trong tương lai. | Sự kiện điều chỉnh hoặc cập nhật fact theo định nghĩa chỉ số. |
| **Xóa hoặc ẩn dữ liệu ở nguồn** | Yêu cầu nghiệp vụ hoặc chính sách lưu trữ. | Xử lý bản ghi xóa/tombstone, chính sách retention và đối soát ở hệ đích. |
| **Thay đổi cấu trúc nguồn** | Bổ sung cột, đổi kiểu, thay đổi ý nghĩa dữ liệu. | Quản lý schema evolution, kiểm thử tương thích và giám sát pipeline. |

Hệ phân tích đáng tin cậy cần **biết dữ liệu đang đầy đủ đến đâu**, không chỉ chạy truy vấn thành công.

## 7. Độ nhất quán: đúng giao dịch khác với đúng báo cáo

Cụm từ “dữ liệu đúng” mang những yêu cầu khác nhau ở hai phía.

### 7.1. Ở OLTP

Ứng dụng quan tâm liệu các trạng thái giao dịch có hợp lệ hay không:

- Tồn kho không âm.
- Đơn hàng không có dòng hàng trỏ tới sản phẩm không tồn tại (nếu áp dụng khóa ngoại).
- Các thao tác trong một giao dịch được xác nhận hoặc hoàn tác theo cơ chế DBMS.
- Hai giao dịch đồng thời được phối hợp theo mức cô lập và quy tắc nghiệp vụ.

Những yêu cầu này dựa trên **ACID, ràng buộc, kiểm soát đồng thời và xử lý lỗi**. Nói “DBMS hỗ trợ ACID” chưa đủ nếu ứng dụng chia một nghiệp vụ thành những giao dịch không phối hợp với nhau.

### 7.2. Ở OLAP

Báo cáo cần câu trả lời chính xác cho những câu hỏi khác:

- **Chỉ số:** “Doanh thu” tính trước hay sau hoàn tiền, thuế và vận chuyển?
- **Thời gian:** tính theo ngày đặt, ngày thanh toán hay ngày ghi nhận doanh thu? Theo múi giờ nào?
- **Phạm vi:** có tính đơn đang chờ trả tiền, đơn thử nghiệm, đơn gian lận hay không?
- **Độ tươi:** báo cáo phản ánh dữ liệu được nạp tới thời điểm nào?
- **Lịch sử:** khi sản phẩm đổi danh mục, doanh thu tháng cũ được gắn danh mục cũ hay mới?

Kho OLAP vẫn có thể có giao dịch, tính bền vững và các ràng buộc tùy nền tảng. **Tính chính xác báo cáo** còn phụ thuộc vào pipeline, logic chuyển đổi, định nghĩa chỉ số, các phép đối soát và quản lý lịch sử.

### 7.3. Đối soát dữ liệu

Một phép đối soát thực tế có thể so sánh **tổng doanh thu theo cùng trạng thái, cùng khoảng thời gian và cùng quy tắc ghi nhận** giữa hệ nguồn và kho phân tích.

Khi chênh lệch, cần xét cả:

- Dữ liệu chưa nạp xong hoặc bị lặp.
- Hoàn tiền/hủy làm thay đổi số liệu.
- Sự khác biệt múi giờ hoặc ranh giới ngày.
- Tính nhầm mức grain, nhân bản ghi khi `JOIN`.
- Khác biệt làm tròn và kiểu số.
- Quy tắc loại trừ đơn hàng khác nhau.

Không so sánh hai con số được tính bằng **hai định nghĩa khác nhau** rồi kết luận một hệ thống sai.

## 8. Gánh nặng truy vấn và lý do cần cách ly tài nguyên

Giả sử trang thanh toán cần đọc 1 dòng tồn kho để hoàn tất trong thời gian ngắn. Đồng thời, một báo cáo quét dữ liệu giao dịch của nhiều năm, thực hiện nhiều phép `JOIN` và tổng hợp lớn.

Nếu cả hai chạy trên cùng một hệ không được quản lý tải phù hợp, truy vấn báo cáo có thể cạnh tranh:

- **CPU** do tổng hợp và sắp xếp dữ liệu.
- **Bộ nhớ** cho hash join, sort và bộ đệm.
- **Đĩa/I/O** cho quét dữ liệu lớn.
- **Số kết nối** và tài nguyên phục vụ từng session.
- **Thời gian giữ snapshot, khóa hoặc tài nguyên giao dịch**, tùy DBMS.

Hậu quả có thể là độ trễ đặt hàng tăng hoặc yêu cầu giao dịch bị timeout.

Các lựa chọn giảm ảnh hưởng gồm tối ưu truy vấn, giới hạn tài nguyên, đặt lịch báo cáo, tạo bảng tổng hợp, dùng **read replica** hoặc tách sang kho OLAP. **Read replica** có thể giảm tải đọc nhưng vẫn có độ trễ sao chép, chi phí tài nguyên và không mặc định trở thành kho phân tích chuyên dụng.

Ví dụ báo cáo chỉ cần doanh thu mỗi ngày có thể dùng **bảng tổng hợp ngày** được cập nhật theo quy trình đáng tin cậy thay vì quét toàn bộ dữ liệu đơn hàng cho mỗi lần mở dashboard. Đổi lại, phải vận hành cơ chế tái tính khi có hoàn tiền hoặc sửa dữ liệu lịch sử.

## 9. Có nhất thiết phải dùng hai DBMS khác nhau?

**Không nhất thiết.** OLTP và OLAP nói về *mục đích và kiểu tải*; chúng không bắt buộc tương ứng với hai sản phẩm hoặc hai máy riêng.

| Cách triển khai | Phù hợp khi | Đánh đổi cần cân nhắc |
| --- | --- | --- |
| **Một DBMS cho cả giao dịch và báo cáo nhẹ** | Dữ liệu nhỏ hoặc trung bình, ít truy vấn phân tích nặng, đội ngũ muốn vận hành đơn giản. | Báo cáo có thể ảnh hưởng tới giao dịch; cần theo dõi và giới hạn tải. |
| **OLTP + read replica phục vụ đọc** | Cần giảm tải truy vấn đọc trên primary và chấp nhận độ trễ sao chép. | Replica thường giữ mô hình dữ liệu giao dịch; chưa tối ưu cho phân tích lịch sử quy mô lớn. |
| **OLTP + kho dữ liệu OLAP** | Báo cáo phức tạp, đa nguồn, lịch sử dài, tải phân tích lớn. | Phải xây dựng pipeline, quản lý độ tươi, chất lượng dữ liệu và chi phí hệ thứ hai. |
| **Hệ lai HTAP** (*Hybrid Transactional/Analytical Processing*) | Muốn hỗ trợ đồng thời giao dịch và truy vấn phân tích với độ tươi thấp, có sản phẩm phù hợp. | Cần đánh giá khả năng cách ly, hiệu năng, bảo đảm giao dịch và chi phí theo tải thực tế. |
| **Lakehouse / nền tảng phân tích trên data lake** | Cần phân tích dữ liệu nhiều định dạng và quy mô lớn, cùng quản lý bảng và pipeline. | Cơ chế nạp, quản trị dữ liệu, giao dịch, bảo mật và chi phí vận hành có đặc thù riêng. |

Một cơ sở dữ liệu PostgreSQL đơn lẻ có thể phục vụ ứng dụng mới và những báo cáo đơn giản. Khi lưu lượng, lượng dữ liệu và yêu cầu báo cáo tăng, mới cần cân nhắc tách tải. **Không chọn kiến trúc phức tạp chỉ vì “OLAP phải ở một hệ khác”.**

Ngược lại, việc quảng cáo một sản phẩm là “HTAP” không có nghĩa mọi câu truy vấn phân tích đều không ảnh hưởng đến giao dịch. Phải đo với tỷ lệ đọc/ghi, kích thước dữ liệu và yêu cầu độ trễ cụ thể.

## 10. Đo chất lượng OLTP và OLAP bằng tiêu chí nào?

### 10.1. Chỉ số nên theo dõi cho OLTP

| Chỉ số | Diễn giải |
| --- | --- |
| **Độ trễ p50/p95/p99** | Thời gian xử lý ở các phân vị, đặc biệt chú ý những yêu cầu chậm nhất. |
| **Throughput** | Số giao dịch/yêu cầu xử lý mỗi giây hoặc mỗi phút trong mức tải xác định. |
| **Tỉ lệ lỗi / timeout** | Tỉ lệ thao tác không hoàn thành đúng thời hạn hoặc lỗi nghiệp vụ/hạ tầng. |
| **Lock wait / deadlock / retries** | Mức tranh chấp và chi phí phối hợp truy cập đồng thời. |
| **CPU, I/O, kết nối** | Dấu hiệu tài nguyên bị giới hạn, pool hoặc truy vấn chưa phù hợp. |
| **Tính đúng nghiệp vụ** | Không âm tồn kho, không ghi trùng khoản thanh toán, không tạo đơn mồ côi. |

OLTP nhanh nhưng bán vượt tồn vẫn là hệ thống **sai**. Ngược lại, dữ liệu đúng nhưng phản hồi quá chậm cũng không đáp ứng yêu cầu ứng dụng.

### 10.2. Chỉ số nên theo dõi cho OLAP

| Chỉ số | Diễn giải |
| --- | --- |
| **Thời gian truy vấn** | Độ trễ của các báo cáo và truy vấn đại diện; cần xét cache và dữ liệu thực. |
| **Độ tươi dữ liệu** (*freshness*) | Chênh lệch giữa thời điểm mới nhất đã được xử lý đáng tin cậy và hiện tại. |
| **Độ đầy đủ và độ đúng** | Tỉ lệ dữ liệu thiếu/trùng; kết quả đối soát với nguồn. |
| **Chi phí truy vấn/nạp** | CPU, bộ nhớ, dữ liệu quét, thời gian tính toán, chi phí tài nguyên theo nền tảng. |
| **Thời gian nạp và phục hồi** | Thời gian chạy batch/stream, backfill, tái tính và xử lý sự cố. |
| **Sự ổn định định nghĩa chỉ số** | Các nhóm có cùng cách tính doanh thu, khách hàng hoạt động, tỉ lệ hủy hay không. |

**Ví dụ mục tiêu minh họa:** một API đơn hàng có thể đặt ngưỡng p95 theo đơn vị mili giây, còn dashboard theo ngày có thể chấp nhận dữ liệu chậm vài phút hoặc vài giờ. Đây là **yêu cầu do sản phẩm và doanh nghiệp xác định**, không phải định nghĩa mặc định của OLTP/OLAP.

## 11. Các sai lầm kiến trúc thường gặp

### Sai lầm 1: Chạy báo cáo lớn trực tiếp trên CSDL giao dịch giờ cao điểm

Báo cáo dùng nhiều tài nguyên làm tăng độ trễ đơn hàng. Giải pháp phải dựa trên đo đạc: tối ưu truy vấn, thêm chỉ mục phù hợp, đặt giới hạn tài nguyên hoặc tách tải đọc. Thêm chỉ mục không giải quyết mọi truy vấn tổng hợp quét khối lượng lớn.

### Sai lầm 2: Xem bản sao đọc là kho OLAP hoàn chỉnh

Replica thường sao chép cấu trúc vận hành của nguồn và có thể chậm hơn primary. Nó giúp giảm tải đọc nhưng chưa tự giải quyết việc tích hợp nhiều nguồn, dữ liệu lịch sử, mô hình chiều và định nghĩa báo cáo.

### Sai lầm 3: Dùng số liệu trong kho phân tích để quyết định tồn kho thời gian thực

Nếu pipeline có độ trễ, dashboard có thể vẫn hiển thị còn hàng trong khi các giao dịch mới đã mua hết. **Quyết định cần tính đúng tại thời điểm giao dịch** thường phải dựa vào hệ và cơ chế có bảo đảm phù hợp, thay vì bảng tổng hợp cập nhật chậm.

### Sai lầm 4: Sao chép dữ liệu vào kho rồi xem như tự động đúng

Những trường hợp hoàn tiền, dữ liệu đến muộn, bản ghi bị cập nhật hoặc gửi lặp có thể làm số liệu sai. Cần định nghĩa grain, bộ quy tắc chuyển đổi, xử lý lặp, backfill và đối soát.

### Sai lầm 5: Đánh đồng dữ liệu thời điểm hiện tại với lịch sử

Ví dụ sản phẩm từ danh mục “Điện thoại” chuyển sang “Phụ kiện” sau một năm. Nếu báo cáo doanh thu năm ngoái luôn `JOIN` sang **danh mục hiện tại**, kết quả có thể đổi dù giao dịch quá khứ không đổi. Cần xác định mục tiêu xem lịch sử **theo phân loại thời điểm bán** hay **theo phân loại hiện tại**.

### Sai lầm 6: Nghĩ rằng mọi hệ hỗ trợ SQL đều dùng chung chiến lược hiệu năng

OLTP thường dựa trên chỉ mục tra cứu chọn lọc; OLAP có thể dựa trên quét cột, partition pruning, tổ chức dữ liệu hoặc thực thi song song. Tính năng `INDEX`, `PARTITION`, `EXPLAIN` và quản lý tài nguyên khác nhau giữa các DBMS. Chọn phương pháp tối ưu theo workload và nền tảng.

## 12. Thiết kế một nền tảng bán hàng theo hai hướng sử dụng

Giả sử sản phẩm có ứng dụng đặt hàng trực tuyến và bộ phận phân tích cần theo dõi doanh thu. Có thể bắt đầu từ hai luồng:

**Luồng OLTP:**

1. Backend xác thực khách hàng, kiểm tra giỏ và giá bán áp dụng.
2. Backend dùng giao dịch DBMS để cập nhật tồn kho, tạo đơn và lưu các dòng sản phẩm.
3. DBMS thực thi khóa, ràng buộc và điều kiện cập nhật theo thiết kế.
4. Ứng dụng trả kết quả mua hàng, xử lý lỗi hoặc retry phù hợp.

**Luồng OLAP:**

1. Pipeline nhận các thay đổi đơn hàng, thanh toán, hủy/hoàn tiền và danh mục.
2. Dữ liệu được xác thực, khử trùng lặp, gắn chiều thời gian/sản phẩm/khu vực và áp dụng quy tắc ghi nhận doanh thu.
3. Kho dữ liệu lưu các dòng fact ở grain đã thống nhất, cùng các chiều phục vụ báo cáo.
4. Công cụ BI truy vấn tổng số tiền, số lượng, biến động theo khu vực và thời gian.
5. Bộ phận vận hành theo dõi độ trễ nạp và đối soát số liệu với OLTP.

Trong kiến trúc này, một thay đổi tồn kho vừa được ghi trong OLTP **không nhất thiết** đã xuất hiện trong OLAP. Dashboard cần hiển thị thời điểm dữ liệu được cập nhật, đặc biệt với các quyết định đòi hỏi độ mới cao.

### Câu hỏi cần trả lời trước khi triển khai

- API giao dịch cần trả lời nhanh đến mức nào và có bao nhiêu người dùng đồng thời?
- Mức cô lập và ràng buộc nào đủ để bảo vệ các quy tắc giao dịch?
- Báo cáo đọc dữ liệu bao xa về quá khứ, có bao nhiêu nguồn và cần cập nhật thường xuyên đến đâu?
- “Đơn hàng thành công”, “doanh thu” và “khách hàng hoạt động” được định nghĩa thế nào?
- Có yêu cầu sửa lại số liệu lịch sử, xử lý late event và backfill không?
- Cần cách ly tài nguyên để bảo vệ giao dịch đang chạy không?
- Hệ thống có nguồn lực vận hành pipeline, quan sát chất lượng dữ liệu và khôi phục khi lỗi không?

Những câu hỏi này thiết thực hơn việc chỉ chọn một nhãn “OLTP” hoặc “OLAP” cho toàn bộ hệ thống.

## 13. Tự kiểm tra bằng tình huống

**Tình huống A.** Khách thanh toán đơn hàng; hai yêu cầu đồng thời cùng muốn mua sản phẩm chỉ còn một đơn vị. Đây là bài toán thuộc loại tải nào và điều cần bảo đảm là gì?

**Gợi ý:** Chủ yếu là **OLTP**. Cần giao dịch và cơ chế đồng thời phù hợp để tối đa một lần giảm kho thành công, kèm tạo đơn nhất quán. Không thể chỉ đọc con số “còn một” rồi ghi lại số 0 từ hai yêu cầu riêng.

**Tình huống B.** Giám đốc yêu cầu doanh thu thuần theo khu vực trong 24 tháng, chia theo danh mục và chiến dịch tiếp thị. Đây là tải nào? Vì sao?

**Gợi ý:** Chủ yếu là **OLAP** vì cần tổng hợp lịch sử lớn, kết hợp dữ liệu nhiều nguồn và phân tích theo nhiều chiều. Cần định nghĩa rõ doanh thu thuần và phạm vi thời gian.

**Tình huống C.** Dashboard báo 1.000 đơn trong ngày, nhưng hệ OLTP có 1.017 đơn. Có thể kết luận dashboard sai ngay không?

**Gợi ý:** Chưa. Hãy kiểm tra thời điểm nạp, trạng thái đơn được tính, ranh giới ngày và múi giờ, cách khử lặp, xử lý đơn hủy và điều kiện lọc. Chỉ kết luận sau khi so sánh theo cùng một định nghĩa và thời điểm cắt dữ liệu.

**Tình huống D.** Một startup có 5 nhân viên, dữ liệu còn ít và chỉ cần báo cáo số đơn mỗi ngày. Có bắt buộc xây dựng kho dữ liệu riêng không?

**Gợi ý:** **Không.** Báo cáo nhỏ có thể chạy trên cùng DBMS nếu không gây ảnh hưởng đáng kể và được giám sát. Quyết định tách kho dựa vào khối lượng, độ phức tạp, nhu cầu đa nguồn, độ tươi, độ trễ, ngân sách và vận hành.

**Tình huống E.** Báo cáo cộng tổng tiền đơn hàng sau khi `JOIN` từ `orders` sang `order_items` và thấy doanh thu tăng gấp đôi. Vấn đề có thể ở đâu?

**Gợi ý:** **Sai grain và nhân bản ghi**: mỗi đơn có nhiều dòng hàng, khiến tổng tiền cấp đơn bị lặp. Cần tính từ fact đúng cấp hoặc tổng hợp trước khi kết hợp.

---

**Ghi nhớ:** **OLTP** ưu tiên thực hiện **giao dịch nhỏ, thường xuyên, đồng thời và chính xác** để phục vụ hoạt động đang diễn ra. **OLAP** ưu tiên **đọc và tổng hợp dữ liệu lớn, nhiều chiều, có lịch sử** để phục vụ phân tích. Hai hướng sử dụng có thể cùng tồn tại trên một DBMS, được cách ly bằng replica hoặc tách sang kho phân tích chuyên dụng. Chất lượng kiến trúc nằm ở việc đáp ứng **tính đúng, độ trễ, độ tươi, hiệu năng và chi phí** mà sản phẩm thực sự cần.
