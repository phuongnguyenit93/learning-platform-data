# Dữ liệu tổng hợp, bộ đếm và giá trị được tính sẵn

> **Chương:** Phi chuẩn hóa  
> **Phạm vi:** `DATABASE_FUNDAMENTALS` — xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn, chuẩn hóa, SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục cùng nguyên tắc chọn, kết nối và vận hành dữ liệu.

## 1. Khi một phép tính đơn giản trở thành vấn đề vận hành

Một hệ thống bán hàng hiển thị danh sách đơn hàng. Với mỗi đơn, giao diện cần biết **số dòng hàng** và **tổng tiền**. Nếu có bảng chi tiết đơn hàng, hai thông tin đó có thể được tính lại từ dữ liệu gốc bằng `COUNT(*)` và `SUM(quantity * unit_price)`.

Với vài đơn hàng, tính lại khi truy vấn rất dễ hiểu. Nhưng khi trang quản trị phải tải hàng trăm đơn một lần, nhiều người truy cập đồng thời và mỗi đơn có nhiều dòng, các phép tổng hợp lặp đi lặp lại có thể tạo chi phí đáng kể. Nhóm phát triển đề nghị lưu sẵn:

```text
sales_orders
  order_id | status | item_count | order_total
       101 | PAID   |          3 |   350000.00
       102 | DRAFT  |          1 |    80000.00
```

Khi đó giao diện chỉ cần đọc `item_count` và `order_total`, không cần nhóm lại tất cả dòng chi tiết ở mỗi lần truy vấn. Đây là một dạng **phi chuẩn hóa có chủ đích**: lưu thêm thông tin có thể suy ra từ dữ liệu khác để hỗ trợ mục tiêu đọc hoặc phục vụ báo cáo.

Nhưng xuất hiện một câu hỏi quan trọng: nếu một dòng hàng bị sửa hoặc xóa, **ai cập nhật hai giá trị lưu sẵn?** Nếu ứng dụng cập nhật `order_items` nhưng quên cập nhật `sales_orders.order_total`, hai nơi sẽ cho hai con số khác nhau.

Vì vậy, phi chuẩn hóa không chỉ là chuyện “đọc nhanh hơn”. Nó là một **quyết định đánh đổi giữa hiệu năng đọc, chi phí ghi, dung lượng và trách nhiệm duy trì tính nhất quán**.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **dữ liệu gốc**, **dữ liệu tổng hợp**, **bộ đếm**, **giá trị được tính sẵn** và **bản sao báo cáo**.
2. Giải thích khi nào nên tính trực tiếp bằng SQL, khi nào nên lưu giá trị dẫn xuất, và lợi ích/rủi ro tương ứng.
3. Thiết kế cột tổng tiền hoặc bộ đếm có định nghĩa chính xác về **đơn vị đếm**, **phạm vi** và **trạng thái được tính**.
4. Dùng giao dịch, thao tác cập nhật nguyên tử và ràng buộc để tránh mất cập nhật hoặc tạo trạng thái nửa chừng.
5. Phân biệt cập nhật **đồng bộ trong giao dịch** và cập nhật **bất đồng bộ theo sự kiện**, bao gồm độ trễ và cơ chế chống xử lý lặp.
6. Hiểu vai trò của `GENERATED COLUMN`, view, materialized view, bảng tổng hợp và cache.
7. Viết truy vấn đối soát, thiết kế kiểm thử và kế hoạch xây dựng lại dữ liệu dẫn xuất khi bị lệch.
8. Đánh giá quyết định phi chuẩn hóa bằng số đo thực tế thay vì dựa vào khẩu hiệu “không JOIN sẽ nhanh”.

## 2. Hiểu các khái niệm trước khi thiết kế

### 2.1. Dữ liệu gốc và nguồn sự thật

**Dữ liệu gốc (source data)** là những giá trị mà hệ thống coi là cơ sở để xác định một sự thật nghiệp vụ, chẳng hạn:

- Dòng đơn hàng gồm số lượng và **đơn giá tại thời điểm bán**.
- Bản ghi đăng ký học viên vào một lớp.
- Giao dịch thanh toán đã được xác nhận.
- Sự kiện người dùng bấm thích bài viết theo quy tắc đã định.

**Nguồn sự thật (source of truth)** là nơi hoặc mô hình được chọn làm căn cứ khi có nhiều bản sao hoặc giá trị dẫn xuất khác nhau. Nguồn sự thật phải được định nghĩa ở mức **ngữ nghĩa**, không chỉ nói “bảng A là chính”: điều kiện trạng thái, thời gian và cách xử lý xóa/hủy vẫn phải rõ.

Ví dụ, nếu `order_items` lưu số lượng và đơn giá được chốt, ta có thể định nghĩa:

\[
\operatorname{orderTotal}(o)
= \sum_{i:\,i.order\_id=o.order\_id}
  i.quantity \times i.unit\_price
\]

Khi tổng tiền ở bảng `sales_orders` là **giá trị lưu sẵn từ công thức trên**, bảng chi tiết đóng vai trò dữ liệu gốc cho chỉ tiêu này, trừ khi hệ thống có cơ chế chốt sổ đặc biệt được định nghĩa riêng.

### 2.2. Dữ liệu tổng hợp (aggregate)

**Dữ liệu tổng hợp** được tạo bằng phép tính trên **một tập hàng**, ví dụ:

- Tổng số đơn hàng đã thanh toán trong ngày.
- Doanh thu theo tháng và chi nhánh.
- Số học viên đang tham gia mỗi khóa.
- Tổng lượng tồn của một sản phẩm trên nhiều vị trí kho.
- Số giao dịch và tổng tiền theo một tài khoản.

Các phép tổng hợp SQL thường gặp gồm `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`. Một bản tổng hợp phải có **đơn vị một hàng (*grain*)**. Chẳng hạn, bảng tổng hợp doanh thu theo ngày và cửa hàng có khóa logic `(business_date, store_id)`; không phải “một hàng ứng với một đơn hàng”.

### 2.3. Bộ đếm (counter)

**Bộ đếm** là một giá trị đại diện số lượng của một tập đối tượng hoặc sự kiện:

- `posts.like_count` — số lượt thích đang có hiệu lực.
- `courses.active_enrollment_count` — số đăng ký hoạt động.
- `sales_orders.item_count` — số dòng chi tiết.
- `folders.file_count` — số tệp trong thư mục theo quy tắc được chọn.

Bộ đếm **không tự có nghĩa duy nhất** khi chỉ nhìn tên. Ví dụ “số sản phẩm của đơn” có thể là:

1. Số **dòng hàng**: `COUNT(*)`.
2. Tổng số **đơn vị sản phẩm**: `SUM(quantity)`.
3. Số **mã sản phẩm phân biệt**: `COUNT(DISTINCT product_id)`.

Với hai dòng hàng có số lượng 2 và 3 của cùng một sản phẩm, ba phép tính trên lần lượt có thể cho **2, 5, 1**. Tên, công thức và đơn vị cần được ghi vào từ điển dữ liệu.

### 2.4. Giá trị được tính sẵn (precomputed/derived value)

Đây là một giá trị có thể tính từ dữ liệu khác nhưng được tạo hoặc lưu trước thời điểm truy vấn đọc:

- `line_amount = quantity * unit_price`.
- `order_total = SUM(line_amount)`.
- `customer_lifetime_value` từ các đơn thỏa tiêu chí.
- Một nhãn hạng thành viên dựa trên điểm tích lũy.
- Chỉ tiêu `sales_last_30_days` được cập nhật định kỳ.

Một giá trị có thể tính sẵn **ngay trong DBMS**, **trong giao dịch ứng dụng**, **bằng worker sự kiện**, **bằng batch định kỳ** hoặc **trong kho phân tích**. Mỗi cách có hợp đồng nhất quán khác nhau.

### 2.5. Phi chuẩn hóa là một lựa chọn, không phải mặc định

Mô hình quan hệ được chuẩn hóa giảm sự lặp dữ liệu gây dị thường khi cập nhật. Phi chuẩn hóa **cố ý chấp nhận một phần dữ liệu dư thừa** để cải thiện một mục tiêu cụ thể. Điều này không có nghĩa dữ liệu chuẩn hóa là “chậm”, hoặc hễ lưu một giá trị tính toán là hệ thống sai về chuẩn hóa.

Trước khi phi chuẩn hóa, hãy chứng minh lý do: truy vấn nào chậm, mức tải đọc/ghi nào đáng kể, thời gian phản hồi mong muốn bao nhiêu, và người dùng có chấp nhận độ trễ dữ liệu không.

## 3. Ba cách trả lời cùng một câu hỏi

Giả sử mỗi đơn hàng có nhiều dòng hàng. Muốn hiển thị tổng tiền và số dòng, ta có ba hướng chính.

| Hướng | Cách vận hành | Điểm mạnh | Rủi ro hoặc chi phí |
|---|---|---|---|
| **Tính khi đọc** | `JOIN`, `GROUP BY` và `SUM/COUNT` tại thời điểm truy vấn | Đơn giản về nguồn sự thật, ít dữ liệu lặp | Tốn tính toán lặp lại, có thể tăng độ trễ khi tải đọc lớn |
| **Lưu sẵn và cập nhật đồng bộ** | Ghi thay đổi dòng hàng **và** tổng/bộ đếm trong cùng transaction | Đọc nhanh, trạng thái đã commit có thể nhất quán | Mọi đường ghi phải tuân quy tắc; thêm lock và thao tác ghi |
| **Lưu sẵn và cập nhật bất đồng bộ** | Sự kiện/CDC/batch cập nhật bản tổng hợp sau dữ liệu gốc | Tách tải đọc/ghi, phù hợp báo cáo và nhiều hệ | Có độ trễ; cần idempotency, xử lý sự kiện trễ/lặp, đối soát |

Còn một số biến thể: **view thường** (tính khi truy vấn), **materialized view** (lưu kết quả truy vấn để refresh), **generated column** (tính từ các cột cùng hàng), **bảng tổng hợp**, cache trong ứng dụng hoặc hệ thống phân tích riêng.

**Đừng trộn lẫn cơ chế:** một cột `GENERATED ALWAYS AS` từ hai cột trong cùng hàng không giống một tổng `SUM` của nhiều hàng; materialized view không tự có cùng độ tươi với bảng gốc chỉ vì tên nó chứa chữ “view”.

## 4. Từ bảng chuẩn hóa đến dữ liệu lưu sẵn

Dưới đây là ví dụ **PostgreSQL**, được rút gọn để tập trung vào bộ đếm và tổng tiền. Để dùng trên hệ thống thật còn phải bổ sung bảng khách hàng, sản phẩm, phân quyền và quy trình nghiệp vụ.

### 4.1. Hai bảng dữ liệu chính

```sql
CREATE TABLE sales_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(12) NOT NULL DEFAULT 'DRAFT',
    placed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    paid_at TIMESTAMPTZ,

    -- Hai giá trị dẫn xuất được lưu tại bảng đơn hàng.
    item_count INTEGER NOT NULL DEFAULT 0,
    order_total NUMERIC(18, 2) NOT NULL DEFAULT 0,

    CONSTRAINT ck_order_status
        CHECK (status IN ('DRAFT', 'PAID', 'CANCELED')),
    CONSTRAINT ck_item_count_nonnegative
        CHECK (item_count >= 0),
    CONSTRAINT ck_total_nonnegative
        CHECK (order_total >= 0),
    CONSTRAINT ck_paid_time
        CHECK (status <> 'PAID' OR paid_at IS NOT NULL)
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL
        REFERENCES sales_orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(14, 2) NOT NULL CHECK (unit_price >= 0),

    -- Tính từ các cột CÙNG HÀNG.
    line_amount NUMERIC(18, 2)
        GENERATED ALWAYS AS (quantity * unit_price) STORED,

    PRIMARY KEY (order_id, line_no)
);
```

Ở đây:

- `quantity` và `unit_price` là dữ liệu nguồn để tính giá trị của một **dòng hàng**.
- `line_amount` là giá trị tính sẵn **trong cùng hàng**, được PostgreSQL duy trì bằng biểu thức generated column.
- `item_count` và `order_total` là giá trị lưu sẵn ở **bảng cha**, được suy ra từ nhiều hàng con.
- `customer_id` và `product_id` chỉ là ID trong ví dụ tối giản; ở mô hình đầy đủ sẽ có quan hệ/khóa ngoại tới bảng tương ứng.
- `CHECK (item_count >= 0)` và `CHECK (order_total >= 0)` ngăn giá trị âm, nhưng **không chứng minh** chúng bằng tổng/đếm thực tế của `order_items`.

**Quy tắc nghiệp vụ của ví dụ:** trước khi đơn được thanh toán, có thể chỉnh các dòng hàng; sau khi chuyển sang `PAID`, giá và số lượng được khóa theo quy trình ứng dụng. Nếu nghiệp vụ cho phép sửa sau thanh toán, cần quy tắc điều chỉnh/hoàn tiền riêng để không phá lịch sử.

### 4.2. Hai định nghĩa chính thức

Với một đơn hàng `o`:

\[
\operatorname{itemCount}(o)
=\left|\{i\in\mathrm{order\_items}:i.order\_id=o.order\_id\}\right|
\]

\[
\operatorname{orderTotal}(o)
=\sum_{i.order\_id=o.order\_id}i.line\_amount
\]

Nếu không có dòng nào, ta **quy ước tổng bằng 0** cho mục đích này. Trong SQL, `SUM` trên tập không có giá trị khác `NULL` trả `NULL`, vì vậy khi hiển thị hoặc đối soát thường cần `COALESCE`.

### 4.3. Dữ liệu minh họa

Đơn hàng có ba dòng:

| line_no | product_id | quantity | unit_price | line_amount |
|---:|---:|---:|---:|---:|
| 1 | 501 | 2 | 125.000,00 | 250.000,00 |
| 2 | 502 | 1 | 80.000,00 | 80.000,00 |
| 3 | 503 | 4 | 5.000,00 | 20.000,00 |

Khi đó:

- `item_count = 3` — ba **dòng hàng**.
- `SUM(quantity) = 7` — bảy **đơn vị sản phẩm**.
- `order_total = 350000.00` — tổng tiền ba dòng, chưa giả định có giảm giá, thuế hoặc phí vận chuyển.

Nếu nghiệp vụ yêu cầu tổng thanh toán gồm thuế/phí/chiết khấu, **không thể** dùng riêng công thức trên rồi gọi đó là “số tiền khách phải trả”. Tên chỉ tiêu phải khớp với thành phần công thức đã được phê duyệt.

## 5. Cách tính trực tiếp từ nguồn: cơ sở để đối chiếu

Trước khi lưu sẵn, ta nên biết cách lấy kết quả đúng **từ dữ liệu gốc**.

### 5.1. Tổng hợp bằng SQL

```sql
SELECT
    o.order_id,
    COUNT(i.line_no) AS actual_item_count,
    COALESCE(SUM(i.line_amount), 0)::NUMERIC(18, 2)
        AS actual_order_total
FROM sales_orders AS o
LEFT JOIN order_items AS i
       ON i.order_id = o.order_id
GROUP BY o.order_id
ORDER BY o.order_id;
```

Giải thích:

1. `LEFT JOIN` giữ cả đơn chưa có dòng hàng.
2. `COUNT(i.line_no)` đếm **dòng con có giá trị line_no**, không đếm hàng NULL giả tạo từ outer join.
3. Với đơn chưa có dòng, `COUNT(i.line_no) = 0`.
4. `SUM(i.line_amount)` không có dòng phù hợp sẽ cho `NULL`; `COALESCE(..., 0)` chuyển thành 0 theo **quy ước của chỉ tiêu**.
5. `GROUP BY o.order_id` trả một nhóm cho mỗi đơn hàng (giả định khóa chính đã bảo đảm duy nhất).

Nếu viết `COUNT(*)` sau `LEFT JOIN`, một đơn trống vẫn có thể được đếm thành **1** vì outer join tạo một hàng với các cột bảng con bằng `NULL`. Đây là lỗi phổ biến khi thiết kế bộ đếm.

### 5.2. Đếm dòng, số lượng và sản phẩm phân biệt

```sql
SELECT
    order_id,
    COUNT(*) AS number_of_lines,
    COALESCE(SUM(quantity), 0) AS number_of_units,
    COUNT(DISTINCT product_id) AS distinct_products
FROM order_items
GROUP BY order_id;
```

Ba chỉ tiêu trên không thay thế nhau. Một phần định nghĩa bắt buộc của `item_count` là: **đếm dòng hay đếm số đơn vị?** Trong bài này, nó đếm **dòng hàng**.

### 5.3. Tránh nhân số dòng khi JOIN thêm bảng khác

Giả sử mỗi dòng hàng có nhiều bản ghi khuyến mãi hoặc sự kiện theo dõi. Nếu nối trực tiếp `order_items` với một bảng một–nhiều khác rồi dùng `SUM(i.line_amount)`, cùng một dòng hàng có thể lặp lại và bị cộng nhiều lần.

Giải pháp là tổng hợp ở **đúng grain** trước khi nối hoặc dùng những tập con phù hợp:

```sql
WITH item_summary AS (
    SELECT order_id,
           COUNT(*) AS item_count,
           SUM(line_amount) AS order_total
    FROM order_items
    GROUP BY order_id
)
SELECT o.order_id,
       COALESCE(s.item_count, 0) AS item_count,
       COALESCE(s.order_total, 0) AS order_total
FROM sales_orders AS o
LEFT JOIN item_summary AS s
       ON s.order_id = o.order_id;
```

Giữ grain một hàng mỗi đơn trong bảng tổng hợp sẽ giúp tránh phóng đại kết quả khi dữ liệu đi qua nhiều phép JOIN.

## 6. Vì sao và khi nào lưu sẵn dữ liệu tổng hợp?

### 6.1. Trường hợp có lợi

Một bộ đếm/tổng tính sẵn có thể hợp lý khi:

- Danh sách phải đọc hàng nghìn đối tượng, mỗi đối tượng cần số lượt thích hoặc tổng tiền.
- Một truy vấn nhóm dữ liệu nhiều lần mỗi giây dù dữ liệu nguồn thay đổi ít.
- Dashboard được xem liên tục nhưng có thể chấp nhận độ trễ cập nhật ngắn.
- Chỉ số được dùng làm điều kiện ghi nguyên tử, ví dụ `remaining_seats > 0` khi giữ chỗ.
- Cần lưu **snapshot đã chốt** của một phép tính tại thời điểm nghiệp vụ, ví dụ giá bán đã cam kết.
- Hệ báo cáo cần truy vấn dữ liệu tổng hợp theo ngày/tháng nhanh mà không quét tập giao dịch lớn.

### 6.2. Những trường hợp chưa nên phi chuẩn hóa

Hãy cân nhắc giữ mô hình chuẩn hóa khi:

- Dữ liệu ít, truy vấn tính lại nhanh và không gây tải đáng kể.
- Chỉ tiêu ít khi được đọc nhưng dữ liệu nguồn cập nhật liên tục.
- Công thức thường thay đổi hoặc có nhiều cách hiểu chưa thống nhất.
- Cần tính đúng ngay theo trạng thái mới nhất, nhưng kiến trúc chỉ có xử lý bất đồng bộ.
- Không có nguồn lực giám sát và sửa lệch dữ liệu.
- Chỉ thiếu chỉ mục hoặc truy vấn đang viết chưa hợp lý; có thể tối ưu mà không thêm dữ liệu dư thừa.

Phi chuẩn hóa thường là **một bước tối ưu dựa trên bằng chứng**, không phải cách bù cho việc chưa hiểu `GROUP BY`, chỉ mục hoặc kế hoạch thực thi.

### 6.3. Lưu snapshot lịch sử khác với cache tổng hợp

Một chi tiết đơn hàng nên giữ `unit_price` tại thời điểm đặt mua. Giá này có thể khác `products.current_price` hiện tại. Đây là **giá trị lịch sử có ý nghĩa nghiệp vụ**, không chỉ là cache mà ta được phép tự ý ghi đè bằng giá hiện tại.

Ngược lại, `sales_orders.item_count` trong bản nháp là một **bản sao dẫn xuất** của số dòng hàng, có thể tái tính từ nguồn nếu nguồn đầy đủ.

Hãy phân biệt ngay trong từ điển dữ liệu:

| Loại | Ví dụ | Có thể tự xây lại từ đâu? |
|---|---|---|
| Dữ liệu gốc | `order_items.quantity`, đơn giá đã chốt | Từ sự kiện/nguồn nghiệp vụ tương ứng |
| Giá trị tính cùng hàng | `line_amount` | Từ `quantity * unit_price` |
| Bộ đếm lưu sẵn | `item_count` | Từ số hàng `order_items` |
| Tổng lưu sẵn | `order_total` | Từ các giá trị `line_amount` nếu chính sách cho phép |
| Snapshot lịch sử | Giá bán theo giao dịch, tỷ giá tại thời điểm chốt | **Không nhất thiết** khôi phục được từ bảng giá/tỷ giá hiện tại |
| Tổng hợp báo cáo | Doanh thu theo ngày/tháng | Từ tập giao dịch/sự kiện theo định nghĩa đã chốt |

## 7. Cập nhật đồng bộ: giữ dữ liệu nguồn và bộ đếm cùng giao dịch

Nếu một chỉ tiêu phải **đúng ngay sau khi transaction commit**, hãy tổ chức thay đổi dữ liệu gốc và dữ liệu dẫn xuất trong cùng phạm vi giao dịch, hoặc để DBMS tự duy trì bằng cơ chế phù hợp.

### 7.1. Ví dụ thêm dòng hàng và tăng tổng tiền

Giả sử một đơn có ID thực tế bằng `101`, đang `DRAFT`. Ta thêm dòng có số lượng 2, đơn giá 125.000, tức `line_amount = 250000`.

```sql
-- PostgreSQL: ví dụ trên một đơn DRAFT đã tồn tại.
BEGIN;

INSERT INTO order_items (
    order_id, line_no, product_id, quantity, unit_price
) VALUES (
    101, 1, 501, 2, 125000.00
);

UPDATE sales_orders
   SET item_count = item_count + 1,
       order_total = order_total + 250000.00
 WHERE order_id = 101
   AND status = 'DRAFT'
RETURNING order_id, item_count, order_total;

-- Backend PHẢI kiểm tra UPDATE trả đúng 1 hàng.
-- Nếu không, ROLLBACK toàn giao dịch thay vì COMMIT.
COMMIT;
```

**Giải thích từng bước:**

1. `INSERT` ghi dữ liệu gốc.
2. `UPDATE ... item_count = item_count + 1` tăng bộ đếm dựa trên **giá trị hiện tại trong DB**, không gán số đọc cũ từ ứng dụng.
3. `UPDATE ... order_total = order_total + 250000.00` cộng phần phát sinh.
4. Điều kiện `status = 'DRAFT'` hạn chế việc chỉnh đơn đã chốt theo chính sách ví dụ.
5. Cả hai bước trong cùng transaction: nếu `INSERT` lỗi hoặc `UPDATE` không thành công, backend phải rollback; nếu tất cả hợp lệ mới commit.
6. Trong ứng dụng thật, **giá trị delta phải lấy từ dữ liệu chi tiết đã được DB xác nhận**, hoặc tính theo phép tính đã kiểm thử chính xác; không tin vào tổng tiền do client tự gửi.

Đây là mẫu minh họa. Vì `INSERT` và `UPDATE` là hai câu lệnh, **quy trình phải kiểm tra số hàng UPDATE rồi quyết định COMMIT/ROLLBACK**. Chạy khối này thủ công rồi commit bất kể `RETURNING` rỗng có thể tạo lệch dữ liệu. Một stored procedure/transaction ở backend có thể đóng gói quy tắc để giảm nguy cơ bỏ bước.

### 7.2. Đúng khi có nhiều request đồng thời

So sánh hai kiểu cập nhật:

**Không an toàn khi tách đọc–ghi:**

```text
Request A đọc item_count = 3.
Request B đọc item_count = 3.
A tính 3+1 rồi SET item_count = 4.
B tính 3+1 rồi SET item_count = 4.
Cuối cùng có thể chỉ còn 4, dù đã thêm hai dòng.
```

Đó là **lost update**. Cách viết `SET item_count = item_count + 1` trong một lệnh `UPDATE` của DBMS dùng trạng thái được quản lý theo cơ chế khóa/đồng thời của hàng, tránh kiểu ghi đè đơn giản ở trên trong nhiều DBMS giao dịch phổ biến, bao gồm PostgreSQL.

Tuy nhiên, tăng nguyên tử **chưa đủ** nếu phần thêm dòng và tăng bộ đếm nằm trong hai transaction riêng, hoặc một đường ghi khác bỏ qua quy tắc.

### 7.3. Xóa hoặc sửa dòng cần cập nhật delta tương ứng

Nếu xóa dòng có `line_amount = 80000` thì phải:

- Xóa **đúng dòng** khỏi nguồn.
- Giảm `item_count` đúng một, **chỉ nếu thật sự có dòng bị xóa**.
- Trừ `order_total` đúng giá trị của dòng đã xóa.
- Bảo đảm cả nhóm thay đổi cùng commit/rollback.

Nếu sửa `quantity` từ 2 thành 3, bộ đếm **không đổi**, nhưng tổng tiền tăng thêm `1 * unit_price`. Nếu thay `product_id` mà vẫn giữ `line_no`, cần xem chính sách tính lại giá và lịch sử đơn giá.

**Công thức tổng quát:**

\[
\Delta_{\mathrm{total}}
= \mathrm{lineAmount}_{\mathrm{new}}
- \mathrm{lineAmount}_{\mathrm{old}}
\]

Trong trường hợp thêm mới, giá trị cũ xem là 0; khi xóa, giá trị mới xem là 0.

Cách hiệu quả là lấy giá trị cũ/mới từ `RETURNING`, CTE hoặc logic trong DB tùy sản phẩm. Không nên chỉ tin dữ liệu gửi từ client vì giữa lúc client đọc và lúc server ghi có thể xảy ra thay đổi.

### 7.4. Thêm, sửa, xóa đều là đường ghi

Một chương trình quản lý bảo đảm cả ba:

```text
INSERT order_items -> +1 dòng, +line_amount
DELETE order_items -> -1 dòng, -line_amount
UPDATE order_items ->  0 dòng, +(new_line_amount - old_line_amount)
```

Nếu có hành động **xóa đơn hàng**, **chuyển dòng giữa hai đơn**, **hủy đơn**, **khôi phục bản ghi**, **import dữ liệu** hoặc **ghi trực tiếp bằng công cụ quản trị**, từ điển dữ liệu phải xác định chúng có ảnh hưởng tổng hợp như thế nào. Chỉ triển khai nhánh `INSERT` thì chưa có giải pháp tổng hợp hoàn chỉnh.

## 8. Phương án để DBMS duy trì: generated column, trigger, procedure

### 8.1. Generated column: giá trị dẫn xuất từ các cột cùng hàng

Trong PostgreSQL, cột được sinh như:

```sql
line_amount NUMERIC(18, 2)
    GENERATED ALWAYS AS (quantity * unit_price) STORED
```

có thể giúp bảo vệ quan hệ **cùng hàng** giữa số lượng, đơn giá và tiền dòng hàng. Khi `quantity` hoặc `unit_price` thay đổi hợp lệ, DBMS tính lại giá trị sinh theo cơ chế của kiểu generated column.

Đối với PostgreSQL, biểu thức generated column được giới hạn theo quy tắc của sản phẩm, không phải chỗ để tùy ý dùng truy vấn con tổng hợp tất cả dòng hàng cùng đơn. Vì vậy, **không thể cứ đặt `order_total GENERATED ALWAYS AS (SUM(order_items...))`** rồi mong nó tự hoạt động như một generated column thông thường.

### 8.2. Trigger: dùng khi muốn bảo vệ mọi đường ghi trong DB

Trigger có thể chạy khi thêm, sửa hoặc xóa dòng nguồn để cập nhật tổng hợp. Về ý tưởng:

```text
AFTER INSERT order_items:
    +1 vào item_count
    +NEW.line_amount vào order_total

AFTER DELETE order_items:
    -1 khỏi item_count
    -OLD.line_amount khỏi order_total

AFTER UPDATE order_items:
    +(NEW.line_amount - OLD.line_amount) vào order_total
    nếu chuyển order_id: trừ ở đơn cũ, cộng ở đơn mới
```

**Ưu điểm:** nhiều ứng dụng cùng ghi qua DBMS vẫn phải đi qua trigger khi trigger đang được áp dụng và không bị bỏ qua bằng quyền/cấu hình đặc biệt.

**Chi phí:** trigger làm tăng việc ghi và phức tạp hành vi; có thể phát sinh tranh chấp khóa, khó theo dõi khi lỗi, sai khi thiết kế chuyển khóa hoặc dữ liệu bulk. Phải kiểm thử thao tác nhiều hàng, tác động đến thứ tự trigger, giao dịch, thời gian chạy và khả năng bật/tắt trigger theo DBMS.

Với một hệ có API ghi duy nhất, stored procedure hoặc giao dịch ở service có thể dễ quan sát hơn. Không có yêu cầu “mọi bảng phi chuẩn hóa đều phải có trigger”.

### 8.3. Cách nào cũng cần ràng buộc cơ bản

Một bộ đếm `NOT NULL CHECK (item_count >= 0)` giúp chặn giá trị âm. Nhưng nó **không chứng minh `item_count = COUNT(order_items)`**. Khóa và ràng buộc của dữ liệu nguồn vẫn cần:

- `PRIMARY KEY` trên dòng hàng.
- `FOREIGN KEY` về đơn hàng.
- `CHECK (quantity > 0)`.
- Quy tắc hạn chế sửa sau thanh toán.
- Quyền ghi và đường cập nhật thống nhất.

DBMS là tuyến bảo vệ tính toàn vẹn mạnh, nhưng **ràng buộc khai báo thường chỉ biểu đạt được một phần của quan hệ giữa một bộ đếm và tất cả các hàng nguồn**.

## 9. Bộ đếm tăng dần không đồng nghĩa với đếm đúng

Giả sử có bộ đếm lượt xem video. Hệ thống muốn mỗi **sự kiện xem hợp lệ** làm bộ đếm tăng một. Nếu client gửi sự kiện, mạng bị timeout rồi client gửi lại, một sự kiện có thể được nhận hai lần.

**Thao tác `UPDATE counter = counter + 1` nguyên tử vẫn có thể đếm hai lần.** Nó chỉ bảo vệ mất cập nhật khi hai yêu cầu cùng tăng, không nhận biết hai yêu cầu là cùng một sự kiện nghiệp vụ.

### 9.1. ID sự kiện và idempotency

Một cách phổ biến là gắn `event_id` duy nhất cho sự kiện được chấp nhận và chỉ tăng bộ đếm khi lần ghi sự kiện đó **thành công lần đầu**.

Ví dụ PostgreSQL:

```sql
CREATE TABLE posts (
    post_id BIGINT PRIMARY KEY,
    view_count BIGINT NOT NULL DEFAULT 0
        CHECK (view_count >= 0)
);

CREATE TABLE view_events (
    event_id UUID PRIMARY KEY,
    post_id BIGINT NOT NULL REFERENCES posts(post_id),
    observed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Sử dụng `event_id` **ổn định** giữa các lần retry của cùng một sự kiện:

```sql
-- $1 = event_id (UUID), $2 = post_id (BIGINT).
WITH inserted_event AS (
    INSERT INTO view_events (event_id, post_id)
    VALUES ($1, $2)
    ON CONFLICT (event_id) DO NOTHING
    RETURNING post_id
)
UPDATE posts AS p
   SET view_count = p.view_count + 1
  FROM inserted_event AS e
 WHERE p.post_id = e.post_id
RETURNING p.post_id, p.view_count;
```

Trong mẫu này:

- Sự kiện mới đi qua `INSERT ... RETURNING` và tăng bộ đếm **một lần**.
- Retry với cùng `event_id` gặp xung đột khóa chính; `DO NOTHING` không trả hàng, nên câu `UPDATE` không tăng bộ đếm.
- Thêm sự kiện và tăng bộ đếm thuộc cùng một câu lệnh có tính nguyên tử ở PostgreSQL.
- Nếu không thấy hàng trả về, cần phân biệt **sự kiện đã xử lý** với **lỗi thực sự** theo hợp đồng API; không nên luôn báo thất bại.
- Với lượng sự kiện rất lớn, giữ từng sự kiện vĩnh viễn làm tăng lưu trữ; cần thiết kế vòng đời và phạm vi chống trùng tương ứng.

**Quan trọng:** ví dụ này đếm **số sự kiện được ghi nhận**, không tự bảo đảm “mỗi người chỉ được xem một lần” hay lọc bot. Định nghĩa thế nào là lượt xem hợp lệ cần được thực hiện bằng chính sách nghiệp vụ riêng.

### 9.2. Không dùng ID mới mỗi lần thử lại

Nếu một API tự tạo `event_id` mới ở server cho **mỗi lần retry**, nó không thể nhận ra hai request thuộc cùng một sự kiện. Idempotency chỉ có tác dụng khi cùng một tác vụ logic dùng chung một khóa và quy tắc xử lý.

## 10. Dữ liệu tổng hợp bất đồng bộ: độ tươi là một phần của hợp đồng

Không phải chỉ tiêu nào cũng cần cập nhật ngay trong transaction gốc. Ví dụ dashboard doanh thu theo ngày có thể chấp nhận trễ vài phút, trong khi **số dư có thể chi tiêu** hoặc **số ghế cuối cùng** thường cần cơ chế nhất quán mạnh hơn theo yêu cầu nghiệp vụ.

Một kiến trúc tổng hợp bất đồng bộ:

```mermaid
flowchart LR
    A["Ứng dụng ghi giao dịch"] --> DB[("Bảng dữ liệu gốc")]
    DB --> O["Outbox / CDC / sự kiện"]
    O --> W["Worker tổng hợp"]
    W --> S[("Bảng tóm tắt / read model")]
    S --> R["API báo cáo / Dashboard"]
    DB --> C["Tác vụ đối soát"]
    C --> S
```

**Luồng:** ghi sự kiện nghiệp vụ → phát hiện thay đổi đáng tin cậy → worker xử lý → bảng tổng hợp được cập nhật → dashboard đọc.

### 10.1. Eventual consistency có nghĩa gì?

Nếu đơn vừa thanh toán lúc 10:00:00, bảng giao dịch đã commit nhưng bảng doanh thu theo ngày được worker cập nhật lúc 10:00:03, trong ba giây đó:

- Dữ liệu nguồn đã phản ánh đơn mới.
- Tổng hợp báo cáo **chưa phản ánh** đơn mới.
- Hai truy vấn hợp lệ có thể cho kết quả khác nhau.

Đó là **nhất quán cuối cùng (eventual consistency)**, miễn là pipeline hoạt động đúng và cuối cùng hội tụ về kết quả đã được định nghĩa. Không nên quảng cáo “doanh thu realtime chính xác tuyệt đối” nếu bảng tóm tắt chỉ refresh mỗi 15 phút.

### 10.2. Những cam kết cần ghi cho dữ liệu bất đồng bộ

| Thuộc tính | Câu hỏi cần quyết định |
|---|---|
| Độ tươi (*freshness*) | Chậm bao nhiêu giây/phút là chấp nhận được? |
| Mốc thời gian | Theo thời điểm giao dịch, sự kiện hay lúc worker nhận? |
| Trạng thái được tính | Chỉ PAID hay cả REFUNDED/CANCELED? |
| Giao hàng sự kiện | Có thể lặp, thất lạc hoặc đến không theo thứ tự không? |
| Chống lặp | Có `event_id`, offset hoặc mã phiên bản? |
| Đối soát | Khi nào so tổng hợp với dữ liệu nguồn? |
| Sửa sai | Rebuild toàn bộ, backfill theo cửa sổ hay bù delta? |
| Giám sát | Đo backlog, độ trễ, tỷ lệ lỗi và số dòng lệch như thế nào? |

Nên công bố trên dashboard “Dữ liệu được cập nhật đến ...” hoặc thông tin tương đương khi độ tươi ảnh hưởng quyết định của người dùng.

### 10.3. Outbox và nguy cơ dual-write

Một triển khai dễ lỗi:

1. Commit đơn hàng vào database.
2. Gửi một thông báo cập nhật thống kê qua message broker.

Nếu bước 1 thành công còn bước 2 thất bại, bảng báo cáo có thể bỏ sót đơn. Nếu làm ngược thứ tự, sự kiện có thể được gửi khi giao dịch cuối cùng rollback.

**Transactional outbox** giải quyết phần cốt lõi của vấn đề trong một DBMS: ghi bản ghi nghiệp vụ và **bản ghi outbox trong cùng transaction**, sau đó worker/bộ phát chuyển sự kiện sang hệ khác. Tuy nhiên, worker có thể phát lại thông điệp; bên nhận vẫn phải idempotent. Outbox không tự tạo bảo đảm xử lý duy nhất ở mọi tầng.

### 10.4. Sự kiện đến không đúng thứ tự

Ví dụ các trạng thái của đơn:

```text
DRAFT -> PAID -> REFUNDED
```

Nếu worker nhận thông điệp `REFUNDED` trước `PAID` và chỉ cộng/trừ theo thứ tự nhận, tổng doanh thu có thể tạm sai hoặc thậm chí âm. Cách khắc phục tùy kiến trúc:

- Dùng số phiên bản tăng theo từng thực thể, áp dụng sự kiện theo thứ tự hợp lệ.
- Dùng bảng ledger/sự kiện có ID duy nhất và phép tổng hợp từ sự kiện đầy đủ.
- Áp dụng thao tác idempotent và thiết kế phần bù có quy tắc.
- Khi phát hiện khoảng trống phiên bản, dừng/đệm/đọc lại trạng thái nguồn.
- Có khả năng dựng lại chỉ tiêu từ nguồn sự thật.

Không nên suy từ “broker chạy ổn định” rằng mọi consumer sẽ luôn nhận **đúng một lần theo đúng thứ tự toàn hệ thống**.

## 11. View thường, materialized view và bảng tổng hợp

### 11.1. View thường: không đồng nghĩa lưu kết quả

Một view SQL thường cung cấp cách đặt tên cho truy vấn:

```sql
CREATE VIEW v_order_totals AS
SELECT
    o.order_id,
    COUNT(i.line_no) AS item_count,
    COALESCE(SUM(i.line_amount), 0)::NUMERIC(18, 2)
        AS order_total
FROM sales_orders AS o
LEFT JOIN order_items AS i
       ON i.order_id = o.order_id
GROUP BY o.order_id;
```

Khi truy vấn view này, PostgreSQL thông thường thực thi kế hoạch dựa trên dữ liệu gốc. View **không tự là bảng cache đã tính sẵn**, dù cách dùng SQL giống bảng. Có thể tối ưu bằng chỉ mục trên nguồn, lọc sớm và truy vấn hợp lý.

### 11.2. Materialized view: lưu kết quả truy vấn

PostgreSQL hỗ trợ materialized view lưu kết quả của một câu truy vấn, và cần **REFRESH** để cập nhật từ nguồn.

Ví dụ doanh thu theo **ngày kinh doanh tại Việt Nam** từ các đơn đã thanh toán, giả định `order_total` là số tiền đã được chốt và giữ ổn định sau khi PAID:

```sql
CREATE MATERIALIZED VIEW mv_daily_paid_sales AS
SELECT
    (paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
        AS business_day,
    COUNT(*) AS paid_orders,
    SUM(order_total)::NUMERIC(20, 2) AS gross_amount
FROM sales_orders
WHERE status = 'PAID'
  AND paid_at IS NOT NULL
GROUP BY (paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE;

CREATE UNIQUE INDEX uq_mv_daily_paid_sales_day
    ON mv_daily_paid_sales (business_day);
```

Truy vấn báo cáo:

```sql
SELECT business_day, paid_orders, gross_amount
FROM mv_daily_paid_sales
ORDER BY business_day DESC;
```

Khi muốn cập nhật kết quả theo dữ liệu mới:

```sql
REFRESH MATERIALIZED VIEW CONCURRENTLY mv_daily_paid_sales;
```

**Điều kiện quan trọng:** trong PostgreSQL, `REFRESH ... CONCURRENTLY` yêu cầu materialized view đã được **nạp dữ liệu** và có ít nhất một chỉ mục `UNIQUE` thích hợp bao phủ mọi hàng, không phải chỉ mục biểu thức hoặc chỉ mục có điều kiện; còn có các quy tắc triển khai và giới hạn phiên bản khác. Ví dụ trên tạo materialized view đã nạp dữ liệu và chỉ mục unique cho một hàng mỗi ngày trước khi chạy refresh đồng thời.

**Không tự cập nhật:** việc thêm đơn `PAID` mới **không làm materialized view đổi ngay**. Cần lịch refresh hoặc quy trình kích hoạt thích hợp. Khoảng thời gian refresh quyết định độ trễ báo cáo.

### 11.3. Bảng tổng hợp tự quản lý

Thay vì mỗi lần refresh toàn bộ kết quả, có thể tạo bảng:

```sql
CREATE TABLE daily_paid_sales (
    business_day DATE PRIMARY KEY,
    paid_orders BIGINT NOT NULL DEFAULT 0
        CHECK (paid_orders >= 0),
    gross_amount NUMERIC(20, 2) NOT NULL DEFAULT 0
);
```

Một worker xử lý đơn PAID có thể dùng `INSERT ... ON CONFLICT DO UPDATE` để cộng số đơn/tổng tiền theo ngày. Nhưng **không đủ** nếu sự kiện bị gửi lại, đơn đổi trạng thái, hoàn tiền hoặc có bản ghi cũ được chỉnh sửa. Cần sự kiện duy nhất, quy tắc bù trừ, idempotency và đối soát. Bảng tự quản lý linh hoạt hơn materialized view nhưng có thêm trách nhiệm bảo trì.

### 11.4. So sánh ba dạng

| Dạng | Nơi lưu kết quả | Cập nhật khi nào? | Điểm cần nhớ |
|---|---|---|---|
| View thường | Thường không lưu kết quả của truy vấn như bản snapshot | Khi đọc, theo kế hoạch DBMS | Dễ giữ đúng theo dữ liệu nguồn hiện có |
| Materialized view | Có lưu kết quả | Khi refresh | Có độ trễ; refresh có chi phí và điều kiện |
| Bảng tổng hợp riêng | Có lưu kết quả | Theo transaction, worker hoặc batch do hệ thống thiết kế | Linh hoạt nhưng phải tự giải quyết idempotency và drift |
| Cache ứng dụng/phân tán | Bộ nhớ hoặc kho cache | Theo TTL/invalidation/update | Cần chiến lược hết hạn, xóa cache và tính đúng khi đọc |

Không có phương án duy nhất cho mọi loại chỉ tiêu.

## 12. Tổng hợp theo thời gian: ngày, múi giờ và trạng thái

Một chỉ số có vẻ đơn giản như “doanh thu hôm nay” vẫn có thể gây sai lệch nếu thiếu định nghĩa.

### 12.1. Chọn thời gian nào?

Trong đơn hàng có thể có:

- `placed_at` — lúc tạo đơn.
- `paid_at` — lúc thanh toán thành công.
- `refunded_at` — lúc hoàn tiền.
- `updated_at` — lúc chỉnh sửa dữ liệu.

Nếu báo cáo gọi là **doanh thu theo ngày thanh toán**, dùng `placed_at` sẽ sai khi khách đặt hôm trước nhưng trả tiền hôm sau. Cần chọn đúng thời điểm nghiệp vụ và giữ mốc đó qua các hệ báo cáo.

### 12.2. Quy định múi giờ và biên khoảng

Với timestamp có múi giờ ở PostgreSQL:

```sql
SELECT
    (paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
        AS business_day,
    COUNT(*) AS paid_orders
FROM sales_orders
WHERE status = 'PAID'
  AND paid_at IS NOT NULL
GROUP BY 1
ORDER BY 1;
```

Một thanh toán gần nửa đêm UTC có thể thuộc ngày khác ở Việt Nam. Không nên group chỉ theo ngày UTC rồi dán nhãn “ngày kinh doanh Việt Nam”.

Nếu doanh nghiệp có **ngày làm việc** bắt đầu lúc 04:00 thay vì 00:00, công thức lại phải khác. Từ điển dữ liệu cần ghi rõ cận khoảng, múi giờ và quy tắc thời gian đặc biệt.

### 12.3. Chọn trạng thái nào được tính?

Một đơn có thể trải qua `DRAFT`, `PAID`, `CANCELED`, `REFUNDED`. Nếu báo cáo chỉ lọc `status = 'PAID'`:

- Một đơn từng PAID nhưng giờ REFUNDED có thể biến khỏi báo cáo lịch sử nếu chỉ lưu trạng thái hiện tại.
- “Doanh thu gộp”, “doanh thu thuần” và “dòng tiền nhận” không cùng công thức.
- Một giao dịch thanh toán một phần hoặc hoàn tiền nhiều lần cần mô hình dữ liệu giao dịch riêng.

Trong bài, `mv_daily_paid_sales` chỉ minh họa **tổng đơn hiện đang mang trạng thái PAID theo ngày paid_at**. Không nên gọi nó là chỉ tiêu kế toán hay doanh thu thuần chính thức mà chưa có định nghĩa đầy đủ và quy trình đối soát.

## 13. Phát hiện dữ liệu dẫn xuất bị lệch (data drift)

**Data drift** trong ngữ cảnh này là sự chênh lệch giữa giá trị lưu sẵn và giá trị được suy ra từ nguồn sự thật theo công thức đã thống nhất, không phải thuật ngữ drift của mô hình machine learning.

### 13.1. Truy vấn đối soát đơn hàng

Với schema ở mục 4:

```sql
WITH actual AS (
    SELECT
        o.order_id,
        COUNT(i.line_no)::INTEGER AS actual_item_count,
        COALESCE(SUM(i.line_amount), 0)::NUMERIC(18, 2)
            AS actual_order_total
    FROM sales_orders AS o
    LEFT JOIN order_items AS i
           ON i.order_id = o.order_id
    GROUP BY o.order_id
)
SELECT
    o.order_id,
    o.item_count AS stored_item_count,
    a.actual_item_count,
    o.order_total AS stored_order_total,
    a.actual_order_total
FROM sales_orders AS o
JOIN actual AS a
  ON a.order_id = o.order_id
WHERE o.item_count <> a.actual_item_count
   OR o.order_total <> a.actual_order_total
ORDER BY o.order_id;
```

Kết quả **rỗng** nghĩa là không phát hiện lệch đối với các hàng được quét và công thức hiện tại. Nó **không tự chứng minh** dữ liệu nguồn chính xác về nghiệp vụ, không có gian lận và không có thay đổi trong lúc kiểm tra.

### 13.2. Đối soát cần ảnh chụp dữ liệu nhất quán

Nếu job đối soát đọc bảng cha và bảng con trong nhiều truy vấn riêng, giữa hai lần đọc có thể có một transaction thêm dòng hàng. Báo cáo lệch có thể phản ánh **hai thời điểm khác nhau** chứ không phải lỗi.

Nên dùng một câu truy vấn có ngữ nghĩa ảnh chụp phù hợp, hoặc transaction/mức cô lập tương ứng khi cần so nhiều bảng; kiểm tra đúng cơ chế MVCC của DBMS. Mặt khác, truy vấn đối soát cực lớn cũng tiêu tốn tài nguyên. Có thể chia lô theo ID, kiểm tra theo thời gian hoặc lấy mẫu trước rồi tổng kiểm định theo lịch.

### 13.3. Dữ liệu dẫn xuất không có nghĩa lúc nào cũng được phép “sửa tự động”

Nếu một đơn đã chốt thanh toán có `order_total = 350000`, nhưng các dòng hàng hiện tại cộng được 340000, cần điều tra:

- Dòng hàng bị sửa sau khi thanh toán?
- Có phí/chiết khấu nằm ngoài công thức?
- Công thức mới đã áp dụng nhưng snapshot cũ là giá trị lịch sử hợp pháp?
- Có sự kiện hoàn tiền chưa được phản ánh?
- Có lỗi import hoặc job chạy trùng?

**Đừng tự động lấy `SUM(order_items)` đè lên một giá trị đã được chốt với ý nghĩa pháp lý** khi chưa có chính sách xác định nguồn sự thật. Trong trường hợp lịch sử, cách sửa có thể là ghi giao dịch điều chỉnh, lưu phiên bản hoặc kiểm toán chứ không phải cập nhật ngầm.

### 13.4. Một số chỉ tiêu giám sát

- Số hàng có bộ đếm lệch.
- Giá trị tuyệt đối/tỷ lệ lệch theo thời gian.
- Thời gian chậm của worker tổng hợp.
- Số sự kiện chờ và thất bại.
- Tỷ lệ xử lý lặp bị bỏ qua.
- Thời gian hoàn thành rebuild/backfill.
- Số lần phải rollback vì vi phạm ràng buộc và xung đột.

Đặt cảnh báo theo mức ảnh hưởng nghiệp vụ; bộ đếm lượt xem trễ vài phút có thể chấp nhận được trong khi sức chứa lớp không thể vượt quá giới hạn được cấp.

## 14. Xây dựng lại, backfill và sửa lệch

Đã lưu dữ liệu dẫn xuất thì phải dự tính **ngày nó bị sai hoặc phải thay đổi công thức**.

### 14.1. Chiến lược rebuild

1. Chọn nguồn sự thật đã được phê duyệt.
2. Viết công thức tính lại theo đúng trạng thái, khoảng thời gian, đơn vị và quy tắc NULL.
3. Quyết định phạm vi: toàn bộ, theo ngày, theo khóa ngoại hoặc theo phiên bản.
4. Lấy snapshot nhất quán nếu cần và tránh thao tác đối soát làm nghẽn hệ thống.
5. Ghi kết quả vào bảng staging hoặc theo cách cập nhật an toàn.
6. Kiểm tra tổng số hàng, tổng giá trị, tỷ lệ lệch và các trường hợp biên.
7. Đổi nguồn đọc/cập nhật theo quy trình được kiểm soát; xử lý sự kiện phát sinh trong lúc rebuild.
8. Ghi nhật ký ai chạy, phiên bản công thức, phạm vi và kết quả.

### 14.2. Lỗi thường gặp khi rebuild trong lúc vẫn có cập nhật

Giả sử job rebuild bắt đầu từ dữ liệu lúc T1. Trong lúc nó tính, worker nhận thêm sự kiện T2 và cập nhật bộ đếm. Khi rebuild ghi đè bảng tổng hợp bằng snapshot T1, **thay đổi T2 có thể bị mất**.

Có thể áp dụng một trong những mô hình:

- Tạm dừng hoặc khóa đường cập nhật có kiểm soát, rebuild rồi tiếp tục.
- Dựng lại tới một **watermark**/offset cụ thể, sau đó phát lại các thay đổi sau mốc.
- Dùng bảng shadow, so sánh và chuyển đổi nguồn đọc nguyên tử.
- Ghi phiên bản hoặc offset áp dụng để từ chối event cũ khi phát lại.

Cách chọn phụ thuộc nguồn thay đổi và yêu cầu thời gian dừng dịch vụ. Không nên chạy một câu `UPDATE ... SET total = (SELECT SUM(...))` trên production với dữ liệu thay đổi liên tục rồi mặc nhiên tin rằng mọi delta đã được giữ.

### 14.3. Backfill khi mới thêm cột lưu sẵn

Giả sử bảng có sẵn hàng triệu đơn nhưng vừa được bổ sung `item_count` và `order_total`. Các cột mới có thể mang giá trị mặc định `0`, **không có nghĩa dữ liệu cũ thật sự bằng 0**.

Một kế hoạch triển khai có thể theo trình tự:

1. Bổ sung schema mới với phương thức tương thích phiên bản ứng dụng cũ.
2. Triển khai ghi kép có kiểm soát, hoặc cơ chế cập nhật giá trị mới cho những thay đổi phát sinh.
3. Backfill giá trị cũ theo lô, có khóa/phiên bản/watermark để tránh mất cập nhật.
4. Đối soát toàn bộ và giám sát chênh lệch.
5. Chuyển truy vấn đọc sang cột lưu sẵn khi chất lượng và độ tươi đạt yêu cầu.
6. Từng bước bỏ cách tính cũ nếu được phép, giữ phương án rollback.

Đây là **migration dữ liệu**, không chỉ là một `ALTER TABLE ADD COLUMN`.

## 15. Chi phí hiệu năng: đọc nhanh không đồng nghĩa tổng thể nhanh

### 15.1. Lợi ích cho read-heavy workload

Khi một dashboard có lượng đọc rất lớn và nguồn thay đổi ít, precompute giúp tránh phép `GROUP BY` lặp đi lặp lại. Nếu danh sách 100 đơn chỉ cần `order_id`, `item_count` và `order_total`, đọc cột từ bảng cha có thể đơn giản hơn tổng hợp bảng con ở từng trang.

Tuy nhiên, **có chỉ mục phù hợp và truy vấn được tối ưu**, một phép tổng hợp trực tiếp đôi khi đã đủ nhanh. Cần đo.

### 15.2. Chi phí cho write-heavy workload

Với một bảng chứa bộ đếm chung, mỗi thay đổi có thể phải cập nhật cùng một hàng:

- Tăng số thao tác ghi và log.
- Phát sinh tranh chấp row lock khi rất nhiều request nhắm một đối tượng.
- Làm chỉ mục hoặc trang dữ liệu bị cập nhật thường xuyên hơn.
- Tăng thời gian transaction và khả năng xung đột.
- Tạo việc cho pipeline sự kiện hoặc job refresh.

Ví dụ một video cực nổi tiếng có hàng nghìn lượt xem mỗi giây: cập nhật trực tiếp **một hàng view_count** cho mỗi sự kiện có thể trở thành điểm nóng. Có thể cần sharded counters, gom theo lô hoặc xử lý bất đồng bộ, tùy yêu cầu chính xác tức thời.

### 15.3. Sharded counter và giới hạn

Thay vì một hàng:

```text
post_id=42, view_count=1,000,000
```

có thể có nhiều bucket:

```text
post_id=42, bucket=0, count=120000
post_id=42, bucket=1, count=135000
...
post_id=42, bucket=7, count=125000
```

Tổng lượt xem được tính bằng `SUM(count)` trên các bucket hoặc được tổng hợp tiếp ở lớp đọc. Ghi phân tán giúp giảm tranh chấp một điểm, nhưng lại cần:
- Chiến lược chọn bucket ổn định.
- Đếm chính xác/chống lặp sự kiện.
- Đọc tổng hợp nhiều bucket hoặc cập nhật cache.
- Quy trình thay đổi số bucket và đối soát.

Đây là tối ưu chuyên sâu, không nên triển khai trước khi có bằng chứng bộ đếm đơn trở thành nút thắt.

### 15.4. Các chỉ số cần đo trước và sau

| Chỉ số | Câu hỏi |
|---|---|
| P50/P95/P99 độ trễ đọc | Người dùng có được cải thiện đáng kể không? |
| Thời gian/cost mỗi truy vấn | Bao nhiêu CPU, I/O, buffer hit hoặc scan? |
| Giao dịch ghi mỗi giây | Có tăng write amplification không? |
| Thời gian chờ lock | Bộ đếm có trở thành điểm nóng không? |
| Dung lượng hàng/chỉ mục/WAL | Cột và bảng tổng hợp tốn bao nhiêu chi phí? |
| Độ trễ freshness | Báo cáo có cập nhật đủ nhanh không? |
| Tỷ lệ sai lệch | Có bao nhiêu bộ đếm/tổng tiền khác nguồn? |
| Thời gian khôi phục | Nếu bảng tổng hợp hỏng, rebuild mất bao lâu? |

Nên dùng `EXPLAIN`/kế hoạch truy vấn, số liệu giám sát và bài benchmark có tải đọc/ghi giống thực tế. Tính “nhanh” không nằm trong tên gọi `materialized view` hay `denormalized`.

## 16. Sự khác biệt giữa hệ quản trị và công cụ

Khái niệm chung khá ổn định, nhưng cú pháp và bảo đảm kỹ thuật khác nhau.

| Chủ đề | Điều cần kiểm tra |
|---|---|
| Generated/computed column | Hỗ trợ `STORED`, `VIRTUAL`, cú pháp và giới hạn biểu thức |
| Materialized view | Có tính năng tích hợp không? Có tự refresh hay phải gọi/lên lịch? |
| Trigger | Thời điểm chạy, hỗ trợ nhiều hàng, thứ tự trigger, đặc tính transaction |
| Upsert | Cú pháp `ON CONFLICT`, `ON DUPLICATE KEY UPDATE` hoặc `MERGE` và hành vi cạnh tranh |
| Transaction/isolation | Mức cô lập mặc định, row lock, deadlock và cách retry |
| CDC/outbox | Có nguồn log thay đổi không, thứ tự/offset và chính sách lưu trữ |
| JSON/NoSQL | Có hỗ trợ bộ đếm nguyên tử theo document/key hoặc materialized projection riêng không? |
| Kho phân tích | Có bảng tổng hợp tăng dần, materialized view tự cập nhật hoặc refresh định kỳ không? |

Ví dụ:

- **PostgreSQL** có `GENERATED ... STORED` (tùy phiên bản), materialized view cần refresh và `INSERT ... ON CONFLICT`.
- **MySQL** hỗ trợ generated columns và `INSERT ... ON DUPLICATE KEY UPDATE`, nhưng không có materialized view tích hợp vận hành giống PostgreSQL theo cùng cú pháp.
- **SQL Server** có computed columns và indexed views với yêu cầu triển khai riêng; không thể copy `REFRESH MATERIALIZED VIEW` của PostgreSQL.
- **SQLite** hỗ trợ generated columns ở các phiên bản phù hợp và thao tác update trong transaction; phải kiểm tra ràng buộc/tính năng theo phiên bản.
- Trong **NoSQL**, một document có thể nhúng sẵn bộ đếm hoặc snapshot, nhưng vẫn phải giải quyết cạnh tranh, retry, giới hạn atomicity và dữ liệu dẫn xuất ở nhiều document.

Bài này dùng PostgreSQL để minh họa các nguyên lý, không giả định toàn bộ ví dụ có thể chạy y nguyên trên sản phẩm khác.

## 17. Quy trình ra quyết định phi chuẩn hóa có kiểm soát

Một quyết định phi chuẩn hóa nên được ghi rõ theo các bước:

1. **Đặt tên chỉ tiêu**: `item_count` là số dòng hàng, không phải tổng số sản phẩm.
2. **Chỉ ra nguồn sự thật**: các hàng `order_items` với quy tắc trạng thái nào.
3. **Viết công thức chuẩn**: cách `COUNT`, `SUM`, `NULL`, giảm giá/thuế và làm tròn.
4. **Đo truy vấn hiện tại**: có thật sự là nút thắt? Chỉ mục hay tối ưu SQL có giải quyết đủ không?
5. **Xác định độ tươi cần có**: ngay sau commit hay chấp nhận trễ 5 phút?
6. **Chọn cơ chế**: generated column, transaction, trigger, materialized view, batch, CDC/outbox hay cache.
7. **Bao phủ mọi thay đổi nguồn**: thêm, sửa, xóa, hủy, hoàn tiền, nhập/xuất, retry.
8. **Thiết kế idempotency** nếu có sự kiện và các lần thử lại.
9. **Thiết kế đối soát/rebuild** trước khi đưa vào production.
10. **Đo và giám sát** chi phí đọc/ghi, drift, lag, khả năng phục hồi.
11. **Đặt người sở hữu dữ liệu dẫn xuất**: ai xử lý cảnh báo, duyệt công thức, vận hành backfill?
12. **Ghi phiên bản công thức**: để khi nghiệp vụ thay đổi có thể xác định chỉ tiêu cũ/mới.

Một tài liệu quyết định thiết kế có thể ghi:

| Thuộc tính | Quyết định minh họa |
|---|---|
| Chỉ tiêu | `sales_orders.item_count` |
| Định nghĩa | Số dòng `order_items` thuộc đơn |
| Nguồn | `order_items` |
| Yêu cầu nhất quán | Đúng ngay ở trạng thái đã commit cho đơn DRAFT |
| Cơ chế | Cập nhật đồng bộ cùng transaction thêm/sửa/xóa |
| Ràng buộc | `NOT NULL CHECK(item_count >= 0)`; FK và PK ở nguồn |
| Sai lệch cho phép | 0 sau commit (trừ trạng thái migration đang kiểm soát) |
| Đối soát | `COUNT(i.line_no)` trên các đơn |
| Xử lý lệch | Khoanh vùng, điều tra rồi rebuild theo nguồn được phê duyệt |
| Test | Insert/delete/update, concurrent insert, rollback, retry |
| Người sở hữu | Dịch vụ đơn hàng và nhóm dữ liệu |

## 18. Những hiểu lầm và lỗi phổ biến

**“Lưu `order_total` làm cơ sở dữ liệu không còn chuẩn hóa nên luôn là sai.”** Phi chuẩn hóa có chủ đích có thể hợp lý khi đạt mục tiêu hiệu năng hoặc lịch sử; quan trọng là hợp đồng dữ liệu và cơ chế giữ đúng.

**“Một cột `item_count NOT NULL CHECK(item_count >= 0)` đã bảo đảm số đếm chính xác.”** Không. Nó chỉ kiểm tra không âm và không thiếu, không đối chiếu với số dòng thực tế.

**“Dùng `COUNT(*)` sau `LEFT JOIN` luôn đếm đúng con.”** Không. Hàng cha không có con vẫn tạo một hàng outer join; cần `COUNT(child.non_null_key)` hoặc tổng hợp con trước khi nối.

**“`COUNT(*)`, `SUM(quantity)` và `COUNT(DISTINCT product_id)` đều là số sản phẩm.”** Chúng có nghĩa khác nhau. Phải ghi rõ đơn vị chỉ tiêu.

**“Dữ liệu lưu sẵn chỉ cần cập nhật lúc `INSERT`.”** `UPDATE`, `DELETE`, hủy/hoàn tiền, thay đổi quan hệ và import cũng có thể ảnh hưởng.

**“Đặt hai lệnh ghi cạnh nhau nghĩa là đã an toàn.”** Phải đặt trong một transaction hoặc một câu lệnh nguyên tử thích hợp, kiểm tra thành công rồi commit; nếu một bước lỗi phải rollback.

**“`SET count = count + 1` là đủ chống xử lý lặp.”** Không. Câu này bảo vệ lost update ở cấp tăng giá trị nhưng không biết hai request có cùng một event ID hay không.

**“Materialized view PostgreSQL luôn mới như bảng nguồn.”** Không. Nó cần refresh và có độ trễ giữa các lần refresh.

**“UUID của sự kiện bảo đảm không bao giờ đếm trùng.”** Chỉ khi event ID ổn định qua retry, hệ thống có unique/idempotency phù hợp và quy trình xử lý lỗi được thiết kế đúng.

**“Khi rebuild, cứ ghi đè bảng tổng hợp bằng kết quả COUNT/SUM.”** Việc thay đổi nguồn trong khi rebuild có thể tạo mất delta hoặc ghi đè dữ liệu mới. Cần watermark, staging, khóa hoặc điều phối phù hợp.

**“Đơn đã thanh toán thì có thể tính lại giá từ danh mục hiện tại.”** Giá hiện tại có thể khác giá tại thời điểm mua. Snapshot tài chính cần được bảo toàn và điều chỉnh theo quy trình.

**“Không cần ghi thời gian vào định nghĩa doanh thu.”** Ngày đặt, ngày thanh toán và ngày ghi sổ không tương đương; múi giờ và trạng thái hoàn tiền cũng ảnh hưởng chỉ tiêu.

**“Tối ưu đọc luôn giúp hệ thống nhanh hơn.”** Cột hoặc bảng tổng hợp làm tăng ghi, lock, WAL, dung lượng và công việc khôi phục; phải đo workload toàn hệ.

## 19. Bài tập thực hành

### Bài 1. Phân biệt ba bộ đếm

Một đơn có ba dòng: sản phẩm A số lượng 2, sản phẩm A số lượng 1 và sản phẩm B số lượng 4. Tính `COUNT(*)`, `SUM(quantity)` và `COUNT(DISTINCT product_id)`.

*Đáp án:* Lần lượt **3 dòng**, **7 đơn vị**, **2 mã sản phẩm**. Chọn tên cột phù hợp với đúng định nghĩa, không gọi tất cả là `item_count`.

### Bài 2. Tổng tiền đơn hàng

Các dòng: 2 × 125.000, 1 × 80.000 và 4 × 5.000. Tính số dòng, tổng đơn vị và tổng tiền trước thuế/phí/giảm giá.

*Đáp án:* **3 dòng**, **7 đơn vị**, **350.000**. Nếu cần tổng phải thanh toán sau thuế/phí thì phải biết thêm quy tắc và dữ liệu tương ứng.

### Bài 3. Vì sao `COUNT(*)` sai với outer join?

Bảng `sales_orders` có đơn 10 không có dòng hàng. Câu `SELECT o.order_id, COUNT(*) FROM sales_orders o LEFT JOIN order_items i ... GROUP BY o.order_id` có thể trả số mấy cho đơn 10? Viết cách sửa.

*Đáp án:* Có thể trả **1** vì outer join tạo một hàng. Dùng `COUNT(i.line_no)`, với `line_no` được khai báo `NOT NULL`, hoặc tổng hợp con trước khi `LEFT JOIN`.

### Bài 4. Nhận diện lost update

Hai request đều đọc `view_count = 100`, cùng viết `SET view_count = 101`. Kết quả có thể sai ra sao?

*Đáp án:* Bộ đếm có thể chỉ thành **101** thay vì **102**. Dùng thao tác tăng nguyên tử trong DB, đồng thời ghi sự kiện gốc và xử lý retry/idempotency nếu cần.

### Bài 5. Thêm dòng rồi UPDATE không có hàng

Transaction đã thêm `order_items`, nhưng câu cập nhật `sales_orders` có điều kiện `status = 'DRAFT'` trả 0 hàng vì đơn đã PAID. Có được `COMMIT` không?

*Đáp án:* Không theo hợp đồng ví dụ. Phải rollback cả transaction hoặc trả lỗi theo quy trình; nếu commit riêng phần thêm dòng, `order_total` và `item_count` sẽ lệch.

### Bài 6. Xử lý sửa số lượng

Một dòng có `quantity=2`, `unit_price=50000`. Sửa số lượng thành 3 mà không thêm/xóa dòng. `item_count` và `order_total` thay đổi ra sao?

*Đáp án:* `item_count` giữ nguyên; `order_total` tăng **50.000**. Nếu nghiệp vụ đã chốt đơn, phải áp dụng quy tắc sửa sau thanh toán thay vì tự sửa.

### Bài 7. Chọn view hay materialized view

Một báo cáo doanh thu theo ngày chạy vào đầu giờ mỗi sáng; dữ liệu có thể trễ tối đa 10 phút. Mỗi truy vấn tổng hợp trực tiếp tốn nhiều tài nguyên. Có thể cân nhắc gì?

*Gợi ý đáp án:* Bảng tổng hợp hoặc materialized view được refresh theo lịch phù hợp, có chỉ tiêu freshness, giám sát thất bại, đối soát và công thức ngày/thời gian/trạng thái rõ ràng. Không cần yêu cầu mọi lần đọc truy vấn lại nguồn nếu chi phí quá cao.

### Bài 8. Retry sự kiện

API ghi nhận một lượt xem, đã commit nhưng client không nhận phản hồi và gửi lại cùng sự kiện. Nếu mỗi lần đều `UPDATE view_count = view_count + 1` thì chuyện gì xảy ra?

*Đáp án:* Cùng một lượt xem có thể bị đếm **hai lần**. Cần event ID ổn định, unique/idempotency và tăng số chỉ khi sự kiện được chấp nhận lần đầu.

### Bài 9. Rebuild giữa lúc hệ thống còn ghi

Job dựng lại doanh thu tính theo snapshot đến 10:00, nhưng worker đã cập nhật sự kiện 10:01 vào bảng tổng hợp. Job ghi đè kết quả 10:00 lúc 10:02. Rủi ro gì?

*Đáp án:* Mất các cập nhật đã áp dụng sau snapshot. Dùng watermark/offset, shadow table, đồng bộ khâu chuyển đổi hoặc cơ chế bảo vệ phù hợp.

### Bài 10. Phân biệt doanh thu theo ngày

Đơn được tạo lúc 23:30 ngày 1/12 theo giờ Việt Nam, thanh toán lúc 00:15 ngày 2/12. Nó thuộc ngày nào khi tính **số đơn thanh toán theo ngày Việt Nam**?

*Đáp án:* Ngày **2/12**, nếu ngày thanh toán được xác định từ `paid_at` theo múi giờ `Asia/Ho_Chi_Minh`. Không được dùng `placed_at` nếu chỉ tiêu đã định nghĩa theo ngày thanh toán.

### Bài 11. Bộ đếm số chỗ còn lại

Lớp có sức chứa 20, đã có 19 đăng ký hoạt động. Hai học viên cùng đăng ký chỗ cuối. Viết nguyên tắc bảo vệ nguồn.

*Gợi ý đáp án:* Dùng lệnh cập nhật chỗ còn lại có điều kiện `remaining_seats > 0` trong DB và ghi đăng ký cùng giao dịch, kiểm tra đúng một hàng cập nhật, bảo vệ unique trên cặp đăng ký, xử lý rollback/retry. Chỉ đọc `remaining_seats` từ UI rồi thêm hàng là không đủ.

### Bài 12. Phát hiện lệch

Một đơn lưu `item_count = 4` nhưng truy vấn từ `order_items` đếm được 3 dòng. Có nên tự đặt bộ đếm thành 3 ngay?

*Đáp án:* Trước tiên xác định công thức, nguồn sự thật, trạng thái đơn, phạm vi snapshot và khả năng có thao tác ghi đang diễn ra. Nếu đây thật là bản sao dẫn xuất và chính sách cho phép, có thể sửa/rebuild có kiểm soát; nếu là giá trị lịch sử đã chốt cần điều tra và ghi nhận thay đổi.

### Bài 13. Chỉ tiêu trung bình và NULL

Một nhóm có giá trị `score` là 80, 90, `NULL`. `AVG(score)` khác `AVG(COALESCE(score,0))` như thế nào?

*Đáp án:* `AVG(score)=85` vì bỏ qua NULL; `AVG(COALESCE(score,0))=170/3 ≈ 56,67`. Chỉ dùng cách thay NULL bằng 0 nếu quy tắc nghiệp vụ thực sự coi dữ liệu thiếu bằng 0.

### Bài 14. Giải thích độ tươi

Bảng nguồn có 1.001 đơn PAID, materialized view chưa được refresh nên báo cáo cho thấy 1.000. Có chắc dữ liệu sai không?

*Đáp án:* Không nhất thiết. Nếu báo cáo chấp nhận độ trễ và đã thông báo thời điểm refresh, đây có thể là trạng thái tạm thời hợp lệ. Nếu SLO yêu cầu cập nhật tức thời, thiết kế hiện tại không đáp ứng.

### Bài 15. Chọn cơ chế phù hợp

Điền cơ chế phù hợp cho mỗi trường hợp:

1. `line_amount = quantity * unit_price` trong cùng một hàng.
2. Tổng `order_total` phải đúng ngay sau khi commit.
3. Doanh thu theo tháng chấp nhận độ trễ vài phút.
4. Bộ đếm lượt xem có hàng nghìn sự kiện/giây và được phép trễ một ít.

*Gợi ý đáp án:* (1) Generated column hoặc tính trong transaction theo chính sách. (2) Transaction đồng bộ/trigger/stored procedure đảm bảo mọi đường ghi. (3) Materialized view hoặc bảng tổng hợp async. (4) Event pipeline + idempotency + gom lô/sharded counter khi đo được nhu cầu.

## 20. Checklist triển khai một giá trị tính sẵn

Trước khi phát hành cột, bảng hoặc view tổng hợp, hãy xác nhận:

- [ ] Có lý do hiệu năng/nghiệp vụ và số đo từ truy vấn thực tế.
- [ ] Chỉ tiêu có tên, đơn vị, công thức, grain và trường hợp biên rõ ràng.
- [ ] Nguồn sự thật và ý nghĩa của `NULL`, 0, trạng thái hủy/hoàn tiền đã được xác định.
- [ ] Phân biệt snapshot lịch sử với cache có thể tính lại.
- [ ] Đã chọn yêu cầu nhất quán ngay sau commit hay độ tươi chấp nhận trễ.
- [ ] Mọi đường `INSERT`, `UPDATE`, `DELETE`, import và thay đổi trạng thái được bao phủ.
- [ ] Cập nhật đồng bộ có giao dịch/rollback và xử lý cạnh tranh.
- [ ] Cập nhật async có idempotency, xử lý lặp, thứ tự và mất sự kiện.
- [ ] Có ràng buộc miền giá trị, PK/FK và giới hạn quyền ghi phù hợp.
- [ ] Có truy vấn đối soát, giám sát drift và lag.
- [ ] Có quy trình backfill/rebuild phù hợp khi nguồn vẫn thay đổi.
- [ ] Có kiểm thử đồng thời, rollback, retry, ranh giới ngày/timezone và thay đổi công thức.
- [ ] Đã đo chi phí bổ sung khi ghi, tranh chấp khóa, storage và khả năng khôi phục.
- [ ] Có chủ sở hữu dữ liệu dẫn xuất và tài liệu phiên bản.

## 21. Ghi nhớ

- **Dữ liệu tổng hợp** tính trên một tập hàng; **bộ đếm** là một chỉ tiêu số lượng có đơn vị cụ thể; **giá trị tính sẵn** có thể đến từ một hàng hoặc nhiều hàng.
- **Phi chuẩn hóa có chủ đích** giúp giảm chi phí đọc khi thực sự cần, nhưng làm tăng chi phí ghi và trách nhiệm duy trì nhất quán.
- **Đặt nguồn sự thật và công thức trước khi lưu bản sao**; nêu rõ trạng thái, thời gian, múi giờ, NULL, thuế/phí và đơn vị.
- **Generated column cùng hàng** khác tổng của nhiều hàng; **view thường** khác **materialized view**; bảng tổng hợp và cache có các bảo đảm độ tươi riêng.
- **Cập nhật đồng bộ** cần thao tác nguyên tử/giao dịch và bao phủ thêm–sửa–xóa, không chỉ một lệnh tăng bộ đếm.
- **Cập nhật bất đồng bộ** cần chấp nhận và truyền đạt độ trễ, xử lý sự kiện lặp/không đúng thứ tự và có cơ chế đối soát.
- **Ràng buộc không âm không bảo đảm bộ đếm đúng nguồn**; cần so sánh với dữ liệu nguồn bằng truy vấn chuẩn.
- **Rebuild/backfill phải tính tới dữ liệu thay đổi trong lúc chạy**; nếu không có watermark/đồng bộ phù hợp có thể ghi đè thay đổi mới.
- **Tối ưu dựa trên phép đo:** độ trễ đọc, chi phí ghi, hot row, độ tươi, độ lệch và khả năng khôi phục.

Một thiết kế phi chuẩn hóa tốt không chỉ giúp một truy vấn chạy nhanh. Nó còn cho phép người khác trả lời chính xác: **giá trị này nghĩa là gì, được tạo từ đâu, được cập nhật khi nào, có thể lệch bao lâu, và nếu lệch thì khôi phục ra sao?** Khi những câu hỏi đó có lời giải được kiểm chứng, dữ liệu tổng hợp, bộ đếm và giá trị được tính sẵn mới thực sự trở thành một phần đáng tin cậy của hệ quản trị cơ sở dữ liệu.
