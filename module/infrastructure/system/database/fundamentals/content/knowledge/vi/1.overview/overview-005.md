# Thuật ngữ nền tảng và mối liên hệ giữa dữ liệu, mô hình, lược đồ và truy vấn

Trong một hệ thống đặt hàng, chúng ta có thể nói: “Khách hàng Lan đã đặt hai đơn hàng”, “mỗi đơn hàng thuộc về một khách hàng”, “bảng đơn hàng có cột `customer_id`”, hoặc “hãy tính tổng tiền Lan đã đặt trong tháng 12”. Bốn phát biểu này liên quan mật thiết nhưng thuộc **bốn lớp khái niệm khác nhau**: **dữ liệu**, **mô hình dữ liệu**, **lược đồ** và **truy vấn**.

Phân biệt được các lớp này là nền tảng để hiểu hệ quản trị cơ sở dữ liệu (DBMS), mô hình quan hệ và phi quan hệ, bảng, khóa, ràng buộc toàn vẹn, SQL, giao dịch, truy cập đồng thời, chỉ mục và những quyết định thiết kế, kết nối, vận hành cơ sở dữ liệu.

## 1. Bức tranh chung

| Khái niệm | Câu hỏi được trả lời | Ví dụ trong hệ thống đặt hàng |
| --- | --- | --- |
| **Dữ liệu (data)** | Những giá trị, sự kiện nào đang được ghi nhận? | Khách hàng số 1 tên Lan; đơn hàng 101 trị giá 150.000 đồng. |
| **Mô hình dữ liệu (data model)** | Dữ liệu được tổ chức và liên hệ theo những nguyên tắc nào? | Mô hình quan hệ biểu diễn dữ liệu bằng các quan hệ, thường được hiện thực dưới dạng bảng gồm hàng và cột. |
| **Lược đồ (schema)** | Hệ thống này có những cấu trúc, thuộc tính, kiểu dữ liệu và quy tắc cụ thể nào? | Có bảng `customers`, bảng `orders`; `orders.customer_id` tham chiếu `customers.customer_id`. |
| **Trạng thái dữ liệu (database instance/state)** | Tại thời điểm này, các cấu trúc ấy đang chứa giá trị gì? | Bảng `orders` hiện có các đơn 101, 102, 103. |
| **Truy vấn (query)** | Cần lấy hoặc tính thông tin gì từ dữ liệu hiện có? | Tìm những khách hàng có tổng giá trị đơn hàng trong tháng từ 100.000 đồng trở lên. |
| **DBMS (hệ quản trị cơ sở dữ liệu)** | Phần mềm nào lưu trữ, kiểm tra, truy xuất và điều phối việc dùng dữ liệu? | PostgreSQL, MySQL hoặc một hệ quản trị khác. |

Có thể hình dung mối liên hệ như sau:

```mermaid
flowchart TD
    A["Yêu cầu nghiệp vụ: quản lý khách hàng và đơn hàng"] --> B["Chọn mô hình dữ liệu, ví dụ: quan hệ"]
    B --> C["Thiết kế lược đồ: bảng, cột, khóa, ràng buộc"]
    C --> D["Nhập hoặc cập nhật dữ liệu thực tế"]
    C --> E["Viết truy vấn dựa trên cấu trúc đã định nghĩa"]
    D --> F["Trạng thái dữ liệu tại thời điểm truy vấn"]
    E --> G["DBMS kiểm tra và thực thi truy vấn"]
    F --> G
    G --> H["Kết quả: danh sách, tổng hợp hoặc giá trị cần tìm"]
```

**Điểm mấu chốt:** mô hình cung cấp *cách biểu diễn*; lược đồ quy định *cấu trúc cụ thể*; dữ liệu là *các giá trị thực tế*; truy vấn diễn đạt *điều muốn biết hoặc thao tác cần thực hiện*; DBMS là hệ thống *thực thi và quản lý*.

## 2. Dữ liệu: các giá trị mang ý nghĩa trong một ngữ cảnh

**Dữ liệu** là những sự kiện, quan sát hoặc giá trị được ghi nhận để xử lý. Ví dụ:

- `1`: mã khách hàng.
- `"Nguyễn Lan"`: tên khách hàng.
- `101`: mã đơn hàng.
- `150000.00`: số tiền của đơn hàng, tính bằng VND.
- `2026-12-01`: ngày đặt hàng.

Một giá trị đứng riêng có thể rất mơ hồ. `150000` là số tiền, số lượng hay mã định danh? Ngữ cảnh do **tên thuộc tính**, **kiểu dữ liệu**, **đơn vị đo** và **quy tắc nghiệp vụ** cung cấp sẽ giúp diễn giải giá trị đúng.

**Thông tin (information)** là kết quả khi dữ liệu được đặt vào ngữ cảnh hoặc được xử lý để trả lời một câu hỏi. Từ các đơn hàng 101 (150.000 đồng) và 102 (50.000 đồng), hệ thống có thể rút ra thông tin: “Lan đã đặt hàng với tổng giá trị 200.000 đồng”. Hai bản ghi đơn hàng là dữ liệu đầu vào; tổng hợp có ý nghĩa nghiệp vụ là thông tin thu được.

Một số thuật ngữ sát với dữ liệu:

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Bản ghi (record), hàng (row)** | Một tập giá trị mô tả một đối tượng hoặc một sự kiện cụ thể trong bảng. |
| **Thuộc tính (attribute), cột (column)** | Một đặc điểm được lưu cho các bản ghi, chẳng hạn `full_name` hoặc `ordered_at`. |
| **Kiểu dữ liệu (data type)** | Miền giá trị và cách DBMS xử lý một cột, ví dụ số nguyên, chuỗi, ngày, số thập phân. |
| **Giá trị `NULL`** | Dấu hiệu không có giá trị xác định trong SQL; không đồng nghĩa với số `0`, chuỗi rỗng `''` hay `false`. |
| **Siêu dữ liệu (metadata)** | Dữ liệu mô tả dữ liệu, ví dụ tên cột, kiểu dữ liệu, ràng buộc và định nghĩa bảng. |

Trong mô hình quan hệ, thứ tự hàng không phải một phần ý nghĩa logic của quan hệ. Khi cần thứ tự hiển thị ổn định trong kết quả SQL, hãy chỉ định `ORDER BY`.

## 3. Mô hình dữ liệu: bộ nguyên tắc tổ chức dữ liệu

**Mô hình dữ liệu** mô tả cách biểu diễn dữ liệu, các quan hệ có thể có giữa những đơn vị dữ liệu và những phép thao tác hợp lệ. Mô hình chưa nhất thiết chỉ ra *tên bảng* hoặc *giá trị bản ghi* của một ứng dụng cụ thể.

Một số mô hình phổ biến:

| Mô hình | Cách biểu diễn tiêu biểu | Tình huống phù hợp |
| --- | --- | --- |
| **Quan hệ (relational)** | Quan hệ gồm các bộ (tuple) và thuộc tính; trong SQL thường nhìn thấy dưới dạng bảng, hàng, cột. | Quản lý đơn hàng, tài khoản, tồn kho với khóa và các ràng buộc rõ ràng. |
| **Tài liệu (document)** | Các tài liệu JSON/BSON hoặc dạng tương tự, có thể chứa cấu trúc lồng nhau. | Hồ sơ, nội dung có thuộc tính thay đổi hoặc cần đọc nhiều trường cùng lúc. |
| **Khóa–giá trị (key–value)** | Mỗi khóa dẫn đến một giá trị. | Bộ nhớ đệm, phiên đăng nhập, thiết lập đơn giản. |
| **Đồ thị (graph)** | Đỉnh và cạnh mô tả đối tượng và liên kết. | Mạng quan hệ, đường đi hoặc phân tích kết nối phức tạp. |

Các mô hình không tự động quyết định sản phẩm DBMS nào “tốt nhất”; lựa chọn còn phụ thuộc truy vấn, tính toàn vẹn, quy mô, tính nhất quán, khả năng vận hành và chi phí.

Trong công việc thiết kế còn gặp ba **mức mô tả**:

1. **Mức khái niệm (conceptual):** diễn đạt đối tượng nghiệp vụ và mối liên hệ, ví dụ “một khách hàng có thể có nhiều đơn hàng”; có thể dùng sơ đồ ER.
2. **Mức logic (logical):** chuyển ý tưởng thành cấu trúc theo mô hình đã chọn, ví dụ hai quan hệ `Customers` và `Orders`, với thuộc tính và khóa.
3. **Mức vật lý (physical):** quyết định cách DBMS tổ chức và truy xuất dữ liệu, chẳng hạn kiểu lưu trữ, phân vùng hoặc chỉ mục.

Do đó, **mô hình quan hệ** là một bộ nguyên tắc chung, còn **mô hình logic của riêng hệ thống đặt hàng** là cách áp dụng các nguyên tắc đó vào nghiệp vụ cụ thể.

## 4. Lược đồ: bản thiết kế cụ thể của một cơ sở dữ liệu

**Lược đồ (database schema)** mô tả cấu trúc và quy tắc của dữ liệu trong một hệ thống: có những đối tượng nào, thuộc tính gì, kiểu dữ liệu ra sao, khóa và ràng buộc được áp dụng thế nào.

Trong ví dụ đặt hàng, chọn mô hình quan hệ và thiết kế:

```text
customers
---------
customer_id  INTEGER       PRIMARY KEY
full_name    VARCHAR(100)  NOT NULL

orders
------
order_id     INTEGER        PRIMARY KEY
customer_id  INTEGER        NOT NULL, FOREIGN KEY -> customers.customer_id
ordered_at   DATE           NOT NULL
total_amount DECIMAL(12,2)  NOT NULL, CHECK (total_amount >= 0)
```

Lược đồ trên diễn đạt được những quy tắc nghiệp vụ quan trọng:

- `customer_id` định danh duy nhất từng khách hàng trong `customers`.
- `order_id` định danh duy nhất từng đơn hàng trong `orders`.
- `orders.customer_id` là **khóa ngoại (foreign key)**: một đơn hàng phải tham chiếu đến một khách hàng đã tồn tại.
- `NOT NULL` không cho phép các trường được đánh dấu nhận giá trị `NULL`.
- `CHECK (total_amount >= 0)` không cho lưu số tiền âm. Quy tắc này chưa bảo đảm mọi điều kiện kinh doanh khác (chẳng hạn khớp với chi tiết mặt hàng).

Với một DBMS quan hệ hỗ trợ cú pháp SQL thông dụng, lược đồ tương ứng có thể được khai báo bằng **DDL (Data Definition Language)**:

```sql
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    ordered_at DATE NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL
        CHECK (total_amount >= 0),
    FOREIGN KEY (customer_id)
        REFERENCES customers (customer_id)
);
```

**Schema khác dữ liệu đang lưu.** Lược đồ `orders` không thay đổi chỉ vì có thêm đơn hàng 104. Nhưng nếu cần bổ sung cột `status` để theo dõi trạng thái xử lý, cấu trúc phải được thay đổi có kiểm soát (thường gọi là *schema migration*). Lược đồ vì vậy tương đối ổn định hơn dữ liệu nghiệp vụ, dù vẫn phát triển theo thời gian.

> Lưu ý về từ “schema”: trong ngữ cảnh thiết kế, *database schema* là bản mô tả cấu trúc. Trong một số DBMS như PostgreSQL, `SCHEMA` còn là tên một **không gian tên (namespace)** chứa bảng và các đối tượng khác. Cần xác định ngữ cảnh khi gặp thuật ngữ này.

## 5. Trạng thái dữ liệu: các bản ghi thực sự đang tồn tại

Khi đã có bảng, ứng dụng có thể thêm dữ liệu bằng câu lệnh SQL:

```sql
INSERT INTO customers (customer_id, full_name)
VALUES
    (1, 'Nguyễn Lan'),
    (2, 'Trần Minh');

INSERT INTO orders (order_id, customer_id, ordered_at, total_amount)
VALUES
    (101, 1, '2026-12-01', 150000.00),
    (102, 1, '2026-12-03',  50000.00),
    (103, 2, '2026-12-04',  80000.00);
```

Giả sử chưa có dữ liệu nào khác, trạng thái dữ liệu trong hai bảng là:

**`customers`**

| customer_id | full_name |
| ---: | --- |
| 1 | Nguyễn Lan |
| 2 | Trần Minh |

**`orders`**

| order_id | customer_id | ordered_at | total_amount (VND) |
| ---: | ---: | --- | ---: |
| 101 | 1 | 2026-12-01 | 150.000 |
| 102 | 1 | 2026-12-03 | 50.000 |
| 103 | 2 | 2026-12-04 | 80.000 |

Tại một thời điểm cụ thể, tập hợp các giá trị hiện có được gọi là **trạng thái** hoặc **thể hiện dữ liệu (instance)**. Trạng thái có thể đổi sau thao tác `INSERT`, `UPDATE`, `DELETE` mà không cần đổi lược đồ.

Một trạng thái **hợp lệ** phải thỏa các ràng buộc đã định nghĩa. Chẳng hạn, nếu chưa có khách hàng mang mã `999`, DBMS sẽ từ chối chèn đơn hàng tham chiếu tới `customer_id = 999` khi khóa ngoại được thực thi bình thường. Đây là vai trò của **tính toàn vẹn dữ liệu**.

## 6. Truy vấn: đặt câu hỏi trên dữ liệu theo cấu trúc đã biết

**Truy vấn (query)** mô tả thông tin cần tìm hoặc phép xử lý cần thực hiện trên dữ liệu. Ở hệ quan hệ, SQL là ngôn ngữ phổ biến để khai báo và làm việc với dữ liệu. SQL không chỉ có `SELECT`: nó còn có lệnh định nghĩa cấu trúc, thêm/sửa/xóa dữ liệu, quản lý quyền và giao dịch (mức hỗ trợ, cú pháp cụ thể tùy DBMS).

Giả sử yêu cầu nghiệp vụ là:

**“Trong tháng 12/2026, khách hàng nào có tổng giá trị đơn hàng từ 100.000 VND trở lên?”**

```sql
SELECT
    c.customer_id,
    c.full_name,
    SUM(o.total_amount) AS total_spent
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.ordered_at >= '2026-12-01'
  AND o.ordered_at <  '2027-01-01'
GROUP BY c.customer_id, c.full_name
HAVING SUM(o.total_amount) >= 100000
ORDER BY total_spent DESC;
```

Với dữ liệu mẫu ở trên, kết quả là:

| customer_id | full_name | total_spent (VND) |
| ---: | --- | ---: |
| 1 | Nguyễn Lan | 200.000 |

Đọc câu truy vấn theo ý nghĩa:

1. **`FROM` và `JOIN ... ON`**: ghép đơn hàng với đúng khách hàng thông qua khóa `customer_id`.
2. **`WHERE`**: giữ các đơn trong khoảng ngày từ 01/12/2026 đến trước 01/01/2027.
3. **`GROUP BY`**: gom các đơn theo từng khách hàng.
4. **`SUM` và `HAVING`**: tính tổng từng nhóm và chỉ giữ nhóm có tổng ít nhất 100.000.
5. **`SELECT`**: chọn các cột cần trả về; **`ORDER BY`**: sắp xếp kết quả theo tổng tiền giảm dần.

Đây là một ví dụ về **truy vấn khai báo (declarative query)**: người viết nêu điều kiện và kết quả mong muốn; DBMS quyết định các bước xử lý vật lý để thực hiện. Trong thực tế, bộ tối ưu truy vấn có thể chọn quét bảng hoặc dùng chỉ mục, tùy dữ liệu và cấu hình. Một chỉ mục phù hợp có thể giảm thời gian truy xuất nhưng **không thay đổi ý nghĩa logic của kết quả**.

Lưu ý hai giới hạn của ví dụ:

- `JOIN` ở đây là **inner join**; khách hàng không có đơn hàng trong phạm vi xét sẽ không xuất hiện. Muốn giữ cả khách hàng chưa mua, cần xem xét `LEFT JOIN` và cách đặt điều kiện lọc.
- `total_amount` được giả định là giá trị đơn hàng đã lưu. Trong ứng dụng thật, có thể cần bảng chi tiết đơn hàng, quy tắc giảm giá/thuế/hoàn tiền và định nghĩa rõ “doanh thu” khác “tổng giá trị đơn”.

Kết quả của `SELECT` là **tập kết quả** được tính từ dữ liệu và truy vấn tại thời điểm thực thi; không mặc nhiên trở thành một bảng lưu vĩnh viễn trong cơ sở dữ liệu.

## 7. Mối liên hệ thay đổi như thế nào khi chuyển sang mô hình phi quan hệ?

Bốn lớp khái niệm vẫn hiện diện ở hệ phi quan hệ, dù hình thức khác đi. Ví dụ, cùng một đơn hàng có thể được biểu diễn dưới dạng tài liệu JSON:

```json
{
  "order_id": 101,
  "customer": {
    "customer_id": 1,
    "full_name": "Nguyễn Lan"
  },
  "ordered_at": "2026-12-01",
  "total_amount": 150000.00,
  "currency": "VND"
}
```

- **Dữ liệu:** các giá trị `101`, `"Nguyễn Lan"`, `150000.00`.
- **Mô hình:** tài liệu có các trường và đối tượng lồng nhau, thay vì bắt buộc tách dữ liệu thành các bảng quan hệ.
- **Lược đồ:** tập trường, kiểu dữ liệu và các quy tắc mà ứng dụng hoặc DBMS mong đợi; có thể được xác thực chặt chẽ hoặc linh hoạt tùy sản phẩm và cấu hình.
- **Truy vấn:** yêu cầu tìm tài liệu có `customer.customer_id = 1`, lọc theo ngày hoặc tổng hợp số tiền; cú pháp truy vấn tùy hệ quản trị.

Không nên suy ra rằng **“NoSQL = không có lược đồ”**. Hệ tài liệu có thể cho phép các tài liệu khác cấu trúc, nhưng ứng dụng vẫn cần quy ước hoặc quy tắc xác thực để đọc, ghi và diễn giải dữ liệu một cách tin cậy.

Việc nhúng thông tin khách hàng vào mỗi đơn giúp đọc một đơn hàng thuận tiện, nhưng có thể lặp lại tên khách hàng ở nhiều tài liệu. Nếu tên thay đổi, cần quyết định có cập nhật các bản sao hay giữ chúng như bản chụp tại thời điểm đặt hàng. Đây là **lựa chọn thiết kế mô hình và lược đồ**, không phải lỗi hay lợi ích tuyệt đối của một mô hình.

## 8. Các khái niệm liên quan trong toàn bộ vòng đời cơ sở dữ liệu

Từ bốn lớp chính, nhiều chủ đề nền tảng có thể được định vị rõ ràng:

| Chủ đề | Quan hệ với dữ liệu, mô hình, lược đồ và truy vấn |
| --- | --- |
| **Khóa chính, khóa ngoại** | Là thành phần lược đồ giúp định danh bản ghi và biểu diễn liên kết giữa các bảng. |
| **Ràng buộc toàn vẹn** | Là quy tắc của lược đồ nhằm giới hạn trạng thái dữ liệu hợp lệ. |
| **Chuẩn hóa** | Là phương pháp xem xét thiết kế lược đồ quan hệ để giảm dư thừa và các bất thường khi cập nhật. |
| **Chỉ mục (index)** | Là cấu trúc hỗ trợ truy xuất, giúp một số truy vấn chạy nhanh hơn; thường có chi phí dung lượng và cập nhật. |
| **Giao dịch (transaction)** | Gom các thao tác dữ liệu thành đơn vị công việc có quy tắc hoàn tất hoặc hoàn tác; hỗ trợ bảo toàn tính nhất quán. |
| **Truy cập đồng thời** | Giải quyết việc nhiều phiên đọc/ghi các trạng thái dữ liệu cùng lúc, liên quan đến cô lập và tranh chấp. |
| **Kết nối ứng dụng–DBMS** | Là cách chương trình gửi câu lệnh/truy vấn, nhận kết quả và xử lý lỗi hoặc giao dịch. |
| **Bảo mật, sao lưu và vận hành** | Bảo vệ dữ liệu, kiểm soát quyền truy cập và khả năng khôi phục khi có sự cố. |
| **Kho dữ liệu (data warehouse)** | Tổ chức dữ liệu phục vụ phân tích; mô hình, lược đồ và truy vấn có thể được tối ưu khác hệ giao dịch. |

Ví dụ: khi truy vấn thống kê doanh thu trở nên chậm, **đừng mặc định sửa dữ liệu hoặc thêm cột**. Hãy phân biệt câu hỏi nghiệp vụ, cách viết truy vấn, số lượng dữ liệu, chỉ mục và kế hoạch thực thi. Ngược lại, nếu một đơn hàng có thể tham chiếu khách hàng không tồn tại, vấn đề trước tiên thuộc **thiết kế hoặc thực thi ràng buộc toàn vẹn**, chứ không phải tốc độ truy vấn.

## 9. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Mô hình dữ liệu chính là các bảng đang có.” | Mô hình là tập nguyên tắc tổ chức; danh sách bảng, cột, khóa cụ thể thuộc lược đồ; các hàng đang lưu là trạng thái dữ liệu. |
| “Có lược đồ thì đã có dữ liệu.” | Lược đồ có thể tồn tại khi mọi bảng đều rỗng. |
| “Thêm một bản ghi là thay đổi schema.” | Thêm bản ghi là thay đổi trạng thái dữ liệu; thêm cột hoặc đổi ràng buộc mới là thay đổi lược đồ. |
| “Câu `SELECT` tạo ra một bảng lưu sẵn.” | `SELECT` trả kết quả theo yêu cầu; muốn lưu kết quả cần cơ chế riêng như tạo bảng hoặc materialized view. |
| “Đặt chỉ mục sẽ làm thay đổi khách hàng nào được chọn.” | Chỉ mục tác động chủ yếu đến hiệu năng truy xuất, không làm đổi điều kiện logic của truy vấn đúng. |
| “Hệ phi quan hệ không cần cấu trúc hoặc kiểm tra dữ liệu.” | Hệ phi quan hệ vẫn cần mô hình và hợp đồng cấu trúc ở mức phù hợp; ràng buộc có thể do DBMS hoặc ứng dụng bảo đảm. |
| “SQL và DBMS là cùng một thứ.” | SQL là ngôn ngữ; DBMS là phần mềm thực thi, quản lý và lưu trữ dữ liệu. |

## 10. Tình huống vận dụng

Một nhóm phát triển muốn bổ sung chức năng **lọc đơn theo trạng thái** (`pending`, `paid`, `cancelled`). Hãy đặt từng thay đổi vào đúng lớp:

1. **Yêu cầu nghiệp vụ:** người dùng muốn xem những đơn đã thanh toán.
2. **Mô hình dữ liệu:** vẫn có thể dùng mô hình quan hệ với hai bảng khách hàng và đơn hàng.
3. **Lược đồ:** cần quyết định cách biểu diễn trạng thái, ví dụ thêm cột `status` và ràng buộc giới hạn các giá trị hợp lệ; việc đổi cấu trúc cần kế hoạch migration.
4. **Dữ liệu:** mỗi đơn hàng được gán giá trị trạng thái hiện tại như `paid`.
5. **Truy vấn:** thêm điều kiện `WHERE status = 'paid'` để chỉ lấy các đơn phù hợp.
6. **Vận hành:** khi dữ liệu lớn lên, đo hiệu năng thực tế và cân nhắc chỉ mục; khi nhiều tiến trình đổi trạng thái, cần quy tắc giao dịch và truy cập đồng thời thích hợp.

### Tự kiểm tra

**Câu 1.** “Bảng `orders` có cột `ordered_at` kiểu `DATE`” thuộc lớp nào?  
**Đáp án:** lược đồ, vì mô tả một cấu trúc và kiểu dữ liệu cụ thể.

**Câu 2.** “Đơn 104 được tạo lúc 09:00” thuộc lớp nào?  
**Đáp án:** dữ liệu/trạng thái dữ liệu, vì đây là giá trị của một sự kiện thực tế.

**Câu 3.** “Biểu diễn thông tin bằng các quan hệ có hàng và cột” thuộc lớp nào?  
**Đáp án:** mô hình dữ liệu quan hệ, vì đó là nguyên tắc biểu diễn chung.

**Câu 4.** “Tìm tổng tiền của mọi đơn đã thanh toán” thuộc lớp nào?  
**Đáp án:** yêu cầu truy vấn; để thực hiện cần xác định lược đồ, dữ liệu và định nghĩa nghiệp vụ của “đã thanh toán”.

**Câu 5.** “Vì sao cùng một truy vấn cho kết quả khác nhau ở hai ngày khác nhau?”  
**Đáp án:** trạng thái dữ liệu có thể đã thay đổi (thêm, sửa, xóa hoặc cập nhật trạng thái đơn hàng) dù mô hình, lược đồ và nội dung truy vấn vẫn giữ nguyên.

**Ghi nhớ:** khi thảo luận vấn đề cơ sở dữ liệu, hãy xác định rõ đang bàn về **cách biểu diễn (mô hình)**, **cấu trúc và quy tắc (lược đồ)**, **giá trị hiện có (dữ liệu)**, hay **cách khai thác/biến đổi dữ liệu (truy vấn)**. Cách phân loại này giúp chọn đúng nơi cần thiết kế, sửa lỗi và tối ưu.
