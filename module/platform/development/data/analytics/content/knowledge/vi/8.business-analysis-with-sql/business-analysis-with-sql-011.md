# Đọc kế hoạch thực thi và so sánh chi phí của hai truy vấn cho cùng kết quả

> **Chương:** Bài toán kinh doanh với SQL  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** đọc được các thành phần chính trong kế hoạch thực thi SQL; nhận biết cách dữ liệu được lọc, nối và tổng hợp; kiểm tra hai truy vấn thực sự cho cùng kết quả; so sánh chi phí ước tính và thời gian thực tế trước khi lựa chọn cách viết cho nhu cầu kinh doanh.

## 1. Cùng kết quả không có nghĩa cùng cách thực hiện

Nhóm phân tích cần báo cáo **giá trị mặt hàng của từng đơn hoàn tất trong tháng 11/2026**. Có thể viết câu SQL theo hai cách:

- **Truy vấn A:** với mỗi đơn cần báo cáo, chạy một subquery tính tổng các dòng hàng thuộc đơn đó.
- **Truy vấn B:** tổng hợp toàn bộ bảng dòng hàng về cấp đơn trước, rồi nối với các đơn cần báo cáo.

Hai truy vấn có thể trả **đúng cùng một bảng** nhưng mức độ đọc dữ liệu, số lần tìm kiếm dòng hàng, nhu cầu bộ nhớ và thời gian chạy rất khác nhau. Tuy nhiên, **không thể biết truy vấn nào nhanh hơn chỉ từ cách viết**: hệ quản trị có thể biến đổi truy vấn, chọn chỉ mục hoặc đổi thuật toán nối dựa vào quy mô và thống kê.

Để ra quyết định, phải hoàn thành hai việc theo đúng thứ tự:

1. **Chứng minh tương đương về nghiệp vụ và đầu ra.** Truy vấn nhanh nhưng đếm thiếu đơn hoặc nhân đôi doanh thu không phải tối ưu.
2. **Đọc kế hoạch thực thi và đo trên điều kiện tương đương.** Xác định công việc hệ thống thực sự làm và phân biệt ước tính của bộ tối ưu với các phép đo trong môi trường chạy.

Bài sử dụng **PostgreSQL** để minh họa cú pháp `EXPLAIN`; nguyên lý so sánh tương tự ở các hệ SQL khác, nhưng tên node, đơn vị chi phí và cách hiển thị kế hoạch có thể khác.

## 2. Bộ dữ liệu và KPI tự chứa

**Câu hỏi kinh doanh:** “Đối với các đơn `completed` được tạo từ ngày **01/11 đến hết 30/11/2026**, mỗi đơn có giá trị mặt hàng sau giảm giá là bao nhiêu? Tổng theo cửa hàng và toàn chuỗi là bao nhiêu?”

Quy ước:

- `orders` có **một dòng trên mỗi `order_id`**. `order_items` có **một dòng trên mỗi `item_id`**; một đơn có thể có nhiều dòng hàng.
- `ordered_date` là cột kiểu **`DATE`** theo ngày kinh doanh Việt Nam; lọc bằng khoảng nửa mở `[2026-11-01, 2026-12-01)`. Nếu nguồn thực lưu timestamp, phải xử lý múi giờ trước khi dùng điều kiện này.
- Chỉ lấy các đơn có `status = 'completed'`, kể cả đơn chưa có dòng hàng trong bộ mẫu để **minh họa hành vi `NULL`**.
- Giá trị một dòng hàng: `quantity * unit_price_vnd - discount_vnd`; giảm giá là **tổng giảm của dòng**, không phải giảm trên từng đơn vị.
- Quy ước riêng của bài: **đơn không có dòng hàng được tạm biểu diễn với giá trị 0 VND**, đồng thời phải được gắn cờ kiểm tra chất lượng; không mặc nhiên áp dụng cách này trong báo cáo tài chính thực tế.
- Các cột số lượng, đơn giá và giảm giá đều không `NULL`; tiền tính bằng **VND nguyên**, chưa tính thuế, vận chuyển và hoàn tiền.

Tất cả dữ liệu sau là **giả định phục vụ học tập**, không phải kết quả thực tế.

**Bảng `orders`**

| order_id (PK) | store_id | ordered_date | status |
|:--|:--|:--|:--|
| O101 | A | 2026-11-02 | completed |
| O102 | A | 2026-11-05 | completed |
| O103 | A | 2026-11-07 | cancelled |
| O201 | B | 2026-11-10 | completed |
| O202 | B | 2026-11-11 | completed |
| O203 | B | 2026-12-01 | completed |
| O204 | B | 2026-11-30 | completed |

**Bảng `order_items`**

| item_id (PK) | order_id (FK) | quantity | unit_price_vnd | discount_vnd |
|:--|:--|--:|--:|--:|
| I01 | O101 | 2 | 100.000 | 20.000 |
| I02 | O101 | 1 | 150.000 | 0 |
| I03 | O102 | 1 | 200.000 | 0 |
| I04 | O103 | 1 | 900.000 | 0 |
| I05 | O201 | 2 | 100.000 | 10.000 |
| I06 | O202 | 1 | 350.000 | 25.000 |
| I07 | O202 | 1 | 50.000 | 0 |
| I08 | O203 | 1 | 400.000 | 0 |

O204 chưa có dòng nào trong `order_items`. Đây là tình huống cần kiểm tra trong dữ liệu thật, nhưng ở đây giữ lại để chứng minh hai cách SQL xử lý **đơn không có dòng hàng** như nhau.

### Đáp số nghiệp vụ dùng để đối chiếu

| Đơn thuộc kỳ và `completed` | Cửa hàng | Phép tính | Giá trị (VND) |
|:--|:--|:--|--:|
| O101 | A | `2 × 100.000 − 20.000 + 150.000` | **330.000** |
| O102 | A | `1 × 200.000` | **200.000** |
| O201 | B | `2 × 100.000 − 10.000` | **190.000** |
| O202 | B | `350.000 − 25.000 + 50.000` | **375.000** |
| O204 | B | Không có dòng hàng, tạm quy ước giá trị 0 | **0** |
| **Tổng** | — | **5 đơn, 6 dòng hàng thuộc đơn hợp lệ** | **1.095.000** |

Tổng theo cửa hàng là **A = 530.000 VND** và **B = 565.000 VND**. O103 bị hủy nên loại; O203 thuộc tháng 12 nên loại. Đây là các **đáp án cần khớp** trước khi thảo luận hiệu năng.

## 3. Hai truy vấn SQL trả cùng kết quả

### Truy vấn A — Correlated scalar subquery theo từng đơn

```sql
-- Truy vấn A: tổng tiền bằng subquery liên hệ theo order_id.
SELECT
    o.order_id,
    o.store_id,
    COALESCE(
        (
            SELECT SUM(
                i.quantity * i.unit_price_vnd - i.discount_vnd
            )
            FROM order_items AS i
            WHERE i.order_id = o.order_id
        ),
        0
    ) AS order_value_vnd
FROM orders AS o
WHERE o.status = 'completed'
  AND o.ordered_date >= DATE '2026-11-01'
  AND o.ordered_date <  DATE '2026-12-01'
ORDER BY o.order_id;
```

**Cách đọc:** với mỗi dòng đơn ở phần ngoài, subquery tìm các dòng hàng khớp `i.order_id = o.order_id` và cộng tiền. Subquery trả một giá trị vì dùng `SUM`. Nếu không có dòng hàng, `SUM` trả `NULL`; `COALESCE(..., 0)` đổi thành 0 theo quy ước bài tập.

Khi PostgreSQL **giữ subquery dưới dạng `SubPlan`** và có chỉ mục trên `order_items(order_id)`, cơ sở dữ liệu có thể tìm các dòng hàng liên quan cho từng đơn. Nếu có **ít đơn được chọn**, số dòng hàng thực sự phải xem có thể rất nhỏ.

### Truy vấn B — Tổng hợp dòng hàng trước rồi LEFT JOIN

```sql
-- Truy vấn B: tính một dòng/đơn cho toàn bảng dòng hàng.
SELECT
    o.order_id,
    o.store_id,
    COALESCE(t.order_value_vnd, 0) AS order_value_vnd
FROM orders AS o
LEFT JOIN (
    SELECT
        i.order_id,
        SUM(i.quantity * i.unit_price_vnd - i.discount_vnd)
            AS order_value_vnd
    FROM order_items AS i
    GROUP BY i.order_id
) AS t
    ON t.order_id = o.order_id
WHERE o.status = 'completed'
  AND o.ordered_date >= DATE '2026-11-01'
  AND o.ordered_date <  DATE '2026-12-01'
ORDER BY o.order_id;
```

**Cách đọc:** subquery trong `FROM` tính một dòng trên mỗi `order_id` của toàn `order_items`, rồi `LEFT JOIN` ghép tổng tiền vào `orders`. Nhờ kết quả `t` có tối đa một dòng cho mỗi mã đơn, phép nối này **không nhân số dòng đơn**. O204 vẫn được giữ và nhận giá trị 0.

**Điểm có thể tốn chi phí:** nếu bộ tối ưu thực sự tổng hợp **toàn bộ** `order_items` trước khi áp bộ lọc đơn, truy vấn B phải xử lý dòng hàng của cả đơn bị hủy lẫn đơn ngoài kỳ, rồi mới loại chúng khi nối với tập đơn. Ngược lại, nếu cần phần lớn các đơn, tổng hợp một lượt có thể hiệu quả hơn việc tìm dòng hàng lặp lại theo từng đơn.

**Cả hai cách đều có thể tạo kế hoạch khác với hình dung ở trên.** PostgreSQL có thể viết lại hoặc đẩy điều kiện, chọn hash join, nested loop, sort/group aggregate, hoặc quét theo chỉ mục. Chỉ `EXPLAIN` của môi trường thật mới cho biết kế hoạch được chọn.

### Tương đương về dữ liệu là điều kiện bắt buộc

Hai truy vấn trên chỉ có thể đối chiếu công bằng nếu cùng:

- bảng nguồn hoặc cùng snapshot, trạng thái đơn, thời gian, múi giờ và phép tính giá trị dòng;
- quy tắc giữ đơn không có dòng hàng (`LEFT JOIN` và `COALESCE`);
- grain kết quả **một dòng/mã đơn**, không có `order_id` trùng ở `orders`;
- kiểu số phù hợp và quy tắc xử lý giá trị thiếu. Nếu `unit_price_vnd` hay `discount_vnd` có thể `NULL` trong thực tế, phải định nghĩa lại cách tính ở **cả hai** truy vấn.

`ORDER BY` ở cuối khiến thứ tự trình bày ổn định, nhưng **thứ tự dòng không phải tiêu chí duy nhất để xác minh tương đương**. Đối chiếu đúng nhất là theo khóa `order_id` và giá trị.

## 4. Đọc kế hoạch thực thi với EXPLAIN

Trong PostgreSQL, dùng các câu lệnh sau **riêng cho từng truy vấn**:

```sql
-- Đặt EXPLAIN ngay trước câu SELECT A hoặc B.
EXPLAIN
SELECT ...;  -- ký hiệu "..." chỉ là chỗ thay bằng truy vấn đầy đủ

-- Chỉ dùng ở môi trường được phép đo thực tế:
EXPLAIN (ANALYZE, BUFFERS)
SELECT ...;
```

`EXPLAIN` thường **không chạy câu SELECT** mà hiển thị kế hoạch ước tính. `EXPLAIN (ANALYZE, BUFFERS)` **thực sự thực thi truy vấn** để lấy số đo; chạy trên hệ thống lớn có thể gây tải đáng kể. Với lệnh thay đổi dữ liệu, `ANALYZE` cũng có thể thực hiện thay đổi thật; bài này chỉ xét `SELECT` đọc dữ liệu. Trong hệ thống sản xuất, chỉ chạy khi có quyền và kế hoạch đo an toàn, ưu tiên bản sao hoặc môi trường staging đại diện.

### 4.1. Những trường trong plan phải biết đọc

| Trường/node | Cần hiểu điều gì? | Câu hỏi kiểm tra |
|:--|:--|:--|
| **`Seq Scan`** | Quét tuần tự bảng hoặc phần lớn bảng. | Lọc ít bản ghi mà vẫn đọc rất nhiều dòng? |
| **`Index Scan` / `Index Only Scan`** | Tìm dữ liệu qua chỉ mục; index-only còn phụ thuộc điều kiện visibility và cột cần đọc. | Chỉ mục có phù hợp với `WHERE`/`JOIN`? Có nhiều lần tìm nhỏ không? |
| **`Nested Loop`** | Với mỗi dòng phía ngoài, tìm dòng khớp phía trong. | `loops` ở phía trong cao đến mức nào? |
| **`Hash Join` / `Hash Left Join`** | Xây hash từ một phía, dò phía kia. | Tập hash có lớn không, có thiếu bộ nhớ hoặc tràn ra đĩa? |
| **`HashAggregate` / `GroupAggregate`** | Gom bản ghi theo khóa và tính tổng. | Gom bao nhiêu nhóm? Có sort hoặc ghi ra đĩa? |
| **`Sort`** | Sắp xếp trước khi trả kết quả hoặc phục vụ một toán tử. | `ORDER BY` có đáng kể chi phí không? Sort ở bộ nhớ hay đĩa? |
| **`cost=startup..total`** | Ước tính chi phí tương đối của planner theo hệ đơn vị nội bộ. | **Không phải** milliseconds hoặc VND. |
| **`rows` (ước tính)** | Số dòng optimizer kỳ vọng node tạo ra. | Có lệch lớn so với `actual rows` không? |
| **`actual time`, `actual rows`, `loops`** | Thời gian, số dòng và số lần chạy **đã đo** khi dùng `ANALYZE`. | Node nào làm việc nhiều lần hoặc bất ngờ tạo quá nhiều dòng? |
| **`Buffers: shared hit/read`** | Lượt truy cập block từ cache hoặc cần đọc block vào bộ đệm; không phải số dòng hay số byte chính xác. | Hai cách dùng bao nhiêu bộ đệm? Có thay đổi do cache? |
| **`Execution Time`** | Tổng thời gian thực thi được báo trong plan. | So nhiều lần chạy trong cùng điều kiện, đừng chỉ chọn một lần. |

Trong PostgreSQL, `actual rows` thường là **số dòng trung bình trên mỗi lần chạy node** nếu `loops > 1`; để xấp xỉ tổng số dòng node tạo, cần xét cả `loops`. Các dòng hiển thị dưới node phải đọc theo **quan hệ cha–con**; plan được diễn giải từ dữ liệu quét lên phép nối, tổng hợp và sắp xếp.

**Phân biệt ba đại lượng:**

- **Chi phí ước tính (`cost`)** hỗ trợ planner lựa chọn kế hoạch **trong cùng hệ PostgreSQL và cấu hình**; nó không phải thời gian đo trực tiếp.
- **Thời gian thực tế (`actual time`, `Execution Time`)** là đo trong lần chạy hiện tại, chịu ảnh hưởng cache, tải máy, kích thước dữ liệu, khả năng song song và cấu hình.
- **Chi phí vận hành tổng thể** còn liên quan RAM, I/O, độ ổn định khi khối lượng tăng và tác động đến các truy vấn khác; một phép đo nhanh nhất ở dữ liệu mẫu chưa chắc là lựa chọn tốt trong sản xuất.

## 5. Hai cấu trúc plan có thể xuất hiện

Các cây dưới đây là **sơ đồ minh họa có chủ đích, không phải kết quả `EXPLAIN` đã chạy**. Với bộ dữ liệu nhỏ ở mục 2, PostgreSQL nhiều khả năng chọn các `Seq Scan` rất rẻ; không nên mong thấy đúng cấu trúc minh họa hoặc suy ra thời gian thực tế từ số dòng ví dụ.

**Kịch bản A:** giả sử bảng `orders` rất lớn nhưng chỉ **1.000 đơn** khớp bộ lọc, và có chỉ mục `order_items(order_id)`. Một kế hoạch có thể trông như sau:

```text
Sort (ORDER BY o.order_id)
└─ Index/Bitmap Scan trên orders (lọc còn khoảng 1.000 đơn)
   └─ SubPlan 1 (cho biểu thức giá trị đơn)
      └─ Aggregate: SUM(value)
         └─ Index Scan trên order_items (order_id = o.order_id)
            [có thể được chạy khoảng 1.000 lần]
```

**Điểm cần đọc:** sự hiện diện của `SubPlan`, `Aggregate` và `Index Scan` với `loops` gần số đơn ngoài cho biết phần tính tiền được lặp. Nếu số đơn chọn ít, mỗi lượt tìm đúng vài dòng hàng thường có lợi. Nếu chọn hàng triệu đơn, lặp đi lặp lại có thể đắt.

**Kịch bản B:** một kế hoạch có thể tổng hợp `order_items` một lần rồi hash join:

```text
Sort (ORDER BY o.order_id)
└─ Hash Left Join (t.order_id = o.order_id)
   ├─ Index/Bitmap Scan trên orders (lọc còn khoảng 1.000 đơn)
   └─ Hash
      └─ HashAggregate (GROUP BY order_items.order_id)
         └─ Seq Scan trên order_items
            [có thể đọc hàng triệu dòng, kể cả đơn ngoài kỳ]
```

**Điểm cần đọc:** nếu `Seq Scan` chạy qua toàn bảng dòng hàng và `HashAggregate` gom lượng lớn nhóm trước khi nối với chỉ 1.000 đơn, truy vấn B có thể tốn nhiều I/O và bộ nhớ không cần thiết. Nhưng khi số đơn cần báo cáo chiếm phần lớn bảng, quét/tổng hợp một lần có thể tốt hơn.

Các sơ đồ trên không loại trừ khả năng PostgreSQL **biến đổi hoặc tối ưu lại** truy vấn: ví dụ, đẩy bộ lọc xuống, dùng `GroupAggregate` thay `HashAggregate`, hoặc cho cả hai SQL plan rất giống nhau. Nếu plan giống nhau, không nên tuyên bố một cú pháp “chắc chắn nhanh hơn”.

## 6. So sánh chi phí bằng một quy trình có thể kiểm chứng

### 6.1. Ví dụ cách đọc số liệu đo

Bảng sau là **số liệu giả lập chỉ để luyện diễn giải `EXPLAIN`**, không được tính từ bộ dữ liệu ở mục 2 và **không phải benchmark thật**. Giả sử có khoảng **1.000 đơn** cần báo cáo và **3 triệu dòng `order_items`** trong cơ sở dữ liệu lớn hơn:

| Chỉ số quan sát giả lập | Truy vấn A | Truy vấn B | Cách diễn giải |
|:--|--:|--:|:--|
| `total cost` ước tính | 8.500 | 72.000 | Planner dự đoán A ít công việc hơn trong kịch bản này; **cost không phải ms**. |
| `Execution Time` | 52 ms | 300 ms | A nhanh hơn **trong lần đo giả lập**, không phải cam kết phổ quát. |
| `shared hit` (block) | 4.300 | 23.000 | B chạm nhiều block đang có trong bộ đệm hơn ở kịch bản mô phỏng. |
| `shared read` (block) | 20 | 500 | B cần đọc thêm nhiều block hơn vào bộ đệm ở kịch bản mô phỏng. |
| Số lần chạy phần xử lý `order_items` | Khoảng 1.000 index lookup | Một lượt scan/tổng hợp lớn | A lặp nhiều truy cập nhỏ; B làm một lượt công việc lớn. |

Kết luận **chỉ trong giả định bảng này**: A có vẻ hợp với bộ lọc rất chọn lọc. Nếu báo cáo mở rộng sang **hầu hết đơn trong nhiều năm**, nhiều lookup của A có thể kém hơn một lượt tổng hợp/scan; phải **đo lại** với tỷ lệ lọc mới. Việc một cột `total cost` nhỏ hơn không đủ để xác định câu truy vấn nào đúng về nghiệp vụ hoặc luôn nhanh nhất.

### 6.2. Thực hành benchmark công bằng

1. **Chốt cùng kết quả:** cùng snapshot, tham số ngày, trạng thái, grain và quy tắc `COALESCE`; so mã đơn và giá trị đơn trước khi đo tốc độ.
2. **Chọn dữ liệu đại diện:** số đơn, số dòng hàng mỗi đơn, tỷ trọng đơn hoàn tất, số đơn không có dòng hàng, mức phân bố theo thời gian. Bộ dữ liệu vài dòng chỉ tốt để kiểm tra logic, không đủ đánh giá plan ở quy mô lớn.
3. **Chốt môi trường:** cùng máy/cụm hoặc replica, phiên bản PostgreSQL, cấu hình bộ nhớ/song song, chỉ mục và thống kê cập nhật phù hợp. Đọc plan sau khi xác nhận thống kê không quá cũ; lệnh cập nhật thống kê phải theo quyền và quy trình vận hành.
4. **Đo cả hai trên dữ liệu giống nhau:** chạy `EXPLAIN (ANALYZE, BUFFERS)` khi được phép; quan sát scan, join, aggregate, `rows` so với `actual rows`, `loops`, sort spill và `Execution Time`.
5. **Lặp và cân bằng thứ tự:** chạy nhiều lần, thay đổi thứ tự A/B để giảm ảnh hưởng cache; ghi thời gian từng lần và dùng trung vị hoặc phân bố thay vì chọn lần nhanh nhất. Đừng xóa cache sản xuất để tạo “thử nghiệm sạch”.
6. **Thử hơn một kiểu tải:** ví dụ báo cáo một ngày, một tháng và toàn năm. Thời gian một truy vấn có thể đảo chiều khi độ chọn lọc thay đổi.
7. **Ghi đánh đổi:** độ rõ ràng, chi phí vận hành, độ ổn định và khả năng bảo trì cùng với tốc độ. Tránh tạo chỉ mục mới chỉ để “thắng benchmark” khi chưa cân nhắc tác động đến ghi dữ liệu và dung lượng.

### 6.3. Vai trò của chỉ mục và thống kê

Hai chỉ mục có thể **được cân nhắc trong môi trường thật**, không bắt buộc hay luôn tối ưu:

```sql
-- Đề xuất để thảo luận với người quản trị, KHÔNG chạy trên sản xuất
-- nếu chưa đánh giá và được cấp quyền.
CREATE INDEX idx_order_items_order_id
    ON order_items (order_id);

CREATE INDEX idx_orders_status_date
    ON orders (status, ordered_date);
```

`order_items(order_id)` có thể hỗ trợ phần tra cứu theo đơn của A và một số kế hoạch nối. Chỉ mục trên bộ lọc `status, ordered_date` có thể giúp lấy tập đơn nhỏ. Nhưng:

- Bảng nhỏ hoặc điều kiện chọn phần lớn dòng có thể **quét tuần tự nhanh hơn** dùng index.
- Index làm tăng dung lượng và chi phí `INSERT`/`UPDATE`; index bổ sung có thể không được planner dùng.
- Sai lệch giữa `rows` dự đoán và `actual rows` có thể do thống kê cũ hoặc phân bố dữ liệu lệch; nên điều tra nguyên nhân, không chỉ ép kế hoạch.
- `CTE`, subquery hay cú pháp SQL trông “gọn” hơn **không tự cho biết chi phí**. Sự lựa chọn cuối phải dựa vào execution plan đo được trên môi trường mục tiêu.

## 7. Xác nhận hai truy vấn thực sự tương đương

Trước khi dùng số đo hiệu năng để đề xuất tối ưu, cần xác nhận **cùng tập khóa và cùng số tiền**. Trong PostgreSQL, có thể dùng phép so sánh sau; đây là **truy vấn kiểm thử**, không phải truy vấn chính để báo cáo:

```sql
WITH eligible AS (
    SELECT order_id, store_id
    FROM orders
    WHERE status = 'completed'
      AND ordered_date >= DATE '2026-11-01'
      AND ordered_date <  DATE '2026-12-01'
),
result_a AS (
    SELECT
        o.order_id, o.store_id,
        COALESCE((
            SELECT SUM(i.quantity * i.unit_price_vnd - i.discount_vnd)
            FROM order_items AS i
            WHERE i.order_id = o.order_id
        ), 0) AS order_value_vnd
    FROM eligible AS o
),
all_item_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price_vnd - discount_vnd)
            AS order_value_vnd
    FROM order_items
    GROUP BY order_id
),
result_b AS (
    SELECT
        o.order_id, o.store_id,
        COALESCE(t.order_value_vnd, 0) AS order_value_vnd
    FROM eligible AS o
    LEFT JOIN all_item_totals AS t
        ON t.order_id = o.order_id
)
SELECT
    COALESCE(a.order_id, b.order_id) AS order_id,
    a.store_id AS store_a, b.store_id AS store_b,
    a.order_value_vnd AS value_a, b.order_value_vnd AS value_b
FROM result_a AS a
FULL OUTER JOIN result_b AS b ON a.order_id = b.order_id
WHERE a.order_id IS NULL
   OR b.order_id IS NULL
   OR a.store_id IS DISTINCT FROM b.store_id
   OR a.order_value_vnd IS DISTINCT FROM b.order_value_vnd
ORDER BY order_id;
-- Với dữ liệu mẫu: 0 dòng khác biệt.
```

`IS DISTINCT FROM` là phép so sánh **có tính tới `NULL`** trong PostgreSQL, hữu ích hơn `<>` khi đối chiếu các cột có thể vắng dữ liệu. Phép `FULL OUTER JOIN` còn tìm mã đơn chỉ xuất hiện ở một phía. Điều kiện kiểm tra dựa trên giả định **`order_id` duy nhất trong mỗi kết quả**; nếu không, phải kiểm tra trùng khóa riêng vì phép nối kiểm thử có thể nhân dòng.

**Checklist kết quả cần đạt trên bộ dữ liệu ở mục 2:**

| Điều kiểm tra | Kỳ vọng |
|:--|:--|
| Số mã đơn sau lọc | **5** |
| Số dòng hàng thuộc 5 đơn đó | **6** |
| Hai truy vấn có cùng mã đơn và số tiền? | **Có, 0 dòng chênh lệch** |
| Doanh thu cửa hàng A | **530.000 VND** |
| Doanh thu cửa hàng B | **565.000 VND** |
| Tổng doanh thu | **1.095.000 VND** |
| Đơn O204 không có item | **Giữ 1 dòng, giá trị tạm 0 VND**, đánh dấu kiểm tra |

Nếu có dòng khác biệt, **dừng so chi phí** và tìm nguyên nhân: lọc trạng thái, kiểu ngày, cách JOIN, xử lý đơn trống, phép tính giảm giá hoặc bảng nguồn khác snapshot. Hai truy vấn sai khác về tập kết quả thì không phải bài toán “cùng kết quả”.

## 8. Bài tập tự kiểm tra

**Tình huống độc lập:** một nhóm phân tích so hai cách tính giá trị đơn. Cả hai đã vượt qua phép đối chiếu khóa và giá trị. Có **5.000.000 dòng hàng**, nhưng chỉ **200 đơn** thỏa bộ lọc một ngày. Người phân tích thu được **hai bảng plan đo thực tế** trong cùng môi trường thử nghiệm đại diện:

| Phép đo của bài tập (giả định) | Truy vấn P | Truy vấn Q |
|:--|--:|--:|
| `total cost` ước tính | 4.000 | 65.000 |
| `Execution Time` trung vị sau nhiều lần chạy | 35 ms | 310 ms |
| Node nổi bật | `Nested Loop` và `Index Scan` lặp theo đơn | `Seq Scan` dòng hàng + `HashAggregate` |
| Số đơn khớp bộ lọc | 200 | 200 |

Hãy trả lời **trước khi xem gợi ý**:

1. Truy vấn nào nên được **ưu tiên thử** cho báo cáo một ngày trong điều kiện đã đo? Vì sao? Có được nói `cost = 4.000` nghĩa là 4.000 ms không?
2. Nếu bộ lọc đổi thành **hầu hết các đơn trong ba năm**, có thể khẳng định cùng truy vấn vẫn nhanh hơn không?
3. Cần kiểm tra thêm ít nhất **ba yếu tố** nào trước khi đưa lựa chọn vào quy trình báo cáo định kỳ?

### Gợi ý tự đối chiếu

1. **Ưu tiên P** trong kịch bản báo cáo một ngày và môi trường đã đo: hai cách đúng cùng kết quả; thời gian trung vị P là **35 ms**, thấp hơn Q **310 ms**. Plan P tận dụng tra cứu theo khóa cho **rất ít đơn**. `cost` chỉ là **ước lượng tương đối của planner**, không phải thời gian ms.
2. **Không.** Khi chọn phần lớn đơn, index lookup lặp có thể trở nên đắt và quét/tổng hợp theo lô có thể tốt hơn. Phải benchmark lại trên phạm vi mới và kiểm tra plan thực tế.
3. Ví dụ: **cùng snapshot/phiên bản dữ liệu**, **cùng tham số và định nghĩa nghiệp vụ**, **tình trạng chỉ mục/thống kê**, **phân bố số dòng hàng trên mỗi đơn**, **độ ổn định của thời gian chạy qua nhiều lần** và **tải hệ thống/cache**. Cũng cần kiểm tra bộ nhớ và khả năng scale khi dữ liệu tăng.

## 9. Kết luận và cách áp dụng vào DATA_ANALYTICS

Để lựa chọn giữa hai truy vấn SQL cho **cùng câu hỏi kinh doanh**, hãy làm theo chuỗi: **chốt KPI và grain → đối chiếu kết quả theo khóa → đọc `EXPLAIN` → đo `ANALYZE` an toàn nếu được phép → so số lần quét, join, aggregate, I/O và thời gian → kiểm tra ở nhiều quy mô → ghi lựa chọn và giới hạn**.

Không có “mẫu SQL nhanh nhất” đúng cho mọi tập dữ liệu. Sự khác nhau giữa **cost ước tính** và **thời gian đo**, giữa **tập con rất nhỏ** và **toàn bộ bảng**, cũng như giữa **kết quả đúng** và **kết quả có vẻ hợp lý** quyết định chất lượng khuyến nghị. Từ nền tảng SQL đáng tin đó, nhóm DATA_ANALYTICS mới nên chuyển dữ liệu sang Python hoặc R để khám phá, kiểm định giả thuyết, phân khúc hoặc dự báo.
