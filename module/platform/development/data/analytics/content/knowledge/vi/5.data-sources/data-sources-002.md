# Đọc mô hình quan hệ, khóa chính, khóa ngoại và cấp độ bản ghi

> **Chương:** Nguồn dữ liệu  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** đọc được lược đồ dữ liệu quan hệ, nhận diện khóa chính/khóa ngoại và cấp độ mỗi bản ghi; dự báo số dòng khi nối bảng; tính KPI từ dữ liệu nhiều bảng mà không đếm trùng.

## 1. Vì sao phải đọc mô hình dữ liệu trước khi tính KPI?

Giả sử nhóm kinh doanh hỏi: **“Doanh thu của các đơn hoàn tất trong tháng 11 là bao nhiêu?”** Hệ thống có bảng đơn hàng, bảng mặt hàng trong đơn và bảng thanh toán. Nếu nối cả ba bảng rồi cộng giá trị hàng hóa, kết quả có thể bị **nhân đôi** khi một đơn chứa nhiều dòng hàng và nhiều giao dịch thanh toán.

Đọc mô hình dữ liệu trước khi tính giúp trả lời bốn câu hỏi:

1. **Mỗi bảng biểu diễn đối tượng gì?** Một khách hàng, một đơn, một dòng sản phẩm, hay một sự kiện thanh toán?
2. **Mỗi dòng đại diện cho điều gì?** Đây là *cấp độ bản ghi* (*grain*).
3. **Trường nào định danh bản ghi và liên kết sang bảng khác?** Đây là vai trò của khóa chính và khóa ngoại.
4. **Một bản ghi có thể khớp bao nhiêu dòng ở bảng liên quan?** Đây là *cardinality*, quyết định cách nối và tổng hợp.

Trong DATA_ANALYTICS, việc hiểu bốn điều này là nền tảng để tạo tập dữ liệu đúng cho khám phá, phân khúc, kiểm định, đánh giá thử nghiệm và dự báo. Công cụ Python/R hay SQL có thể thực hiện phép tính, nhưng không tự quyết định được định nghĩa nghiệp vụ và đơn vị phân tích thay cho người phân tích.

## 2. Các khái niệm cốt lõi

| Khái niệm | Ý nghĩa | Điều phải kiểm tra |
|:--|:--|:--|
| **Bảng (table)** | Tập bản ghi về một loại đối tượng/sự kiện. | Bảng là dữ liệu nguồn, bản chụp trạng thái hay lịch sử sự kiện? |
| **Dòng (row)** | Một bản ghi theo grain đã thiết kế. | Có thực sự duy nhất ở grain ấy không? |
| **Khóa chính (primary key, PK)** | Cột hoặc bộ cột định danh duy nhất mỗi dòng; trong hệ quản trị quan hệ, PK không được `NULL`. | Có trùng khóa hoặc thiếu khóa trong dữ liệu thực không? |
| **Khóa ngoại (foreign key, FK)** | Trường tham chiếu khóa định danh của bảng khác, tạo liên kết giữa các đối tượng. | Có giá trị không khớp bảng cha; FK có được phép `NULL` không? |
| **Grain** | Phát biểu chính xác “một dòng = một ...”. | Có phù hợp với đối tượng trong câu hỏi kinh doanh không? |
| **Cardinality** | Số bản ghi có thể liên hệ: 1–1, 1–n, n–n. | Nối bảng có làm một dòng ban đầu xuất hiện nhiều lần không? |
| **Khóa ghép (composite key)** | Bộ nhiều cột cùng định danh một dòng, ví dụ `(order_id, line_no)`. | Từng cột có thể trùng; cả bộ mới cần duy nhất. |

**Khóa chính là một ràng buộc của mô hình**, không có nghĩa mọi trường đặt tên `id` đều tự động duy nhất. Ở kho dữ liệu hoặc tệp CSV, PK/FK đôi khi chỉ được **mô tả về mặt logic**, chưa được hệ thống tự cưỡng chế. Vì thế vẫn phải kiểm tra dữ liệu nguồn.

### Phân biệt các kiểu khóa thường gặp

- **Khóa tự nhiên (natural/business key):** một mã có ý nghĩa trong nghiệp vụ, ví dụ mã đơn do hệ thống bán hàng phát sinh. Cần làm rõ phạm vi duy nhất: mã có thể chỉ duy nhất *trong từng cửa hàng*.
- **Khóa thay thế (surrogate key):** mã kỹ thuật được cấp để định danh bản ghi, ví dụ `order_sk` trong kho dữ liệu. Giá trị này thường không có ý nghĩa kinh doanh trực tiếp.
- **Khóa ứng viên (candidate key):** một bộ cột thỏa điều kiện định danh duy nhất, có thể được chọn làm PK; những bộ còn lại có thể được bảo vệ bằng ràng buộc `UNIQUE` phù hợp.
- **Khóa ngoại có thể tùy chọn:** chẳng hạn `sales_agent_id` của đơn tự phục vụ có thể `NULL` nếu lược đồ cho phép. `NULL` không tự đồng nghĩa lỗi. Giá trị **không NULL nhưng không có dòng cha tương ứng** mới là trường hợp cần xem xét tính toàn vẹn tham chiếu.

## 3. Đọc một sơ đồ quan hệ đơn hàng

Xét mô hình **giả định** của một cửa hàng trực tuyến, gồm năm bảng:

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "đặt"
    ORDERS ||--o{ ORDER_ITEMS : "gồm"
    PRODUCTS ||--o{ ORDER_ITEMS : "xuất hiện trong"
    ORDERS ||--o{ PAYMENTS : "có"
```

| Bảng | Grain: một dòng là ... | Khóa chính | Khóa ngoại | Quan hệ chính |
|:--|:--|:--|:--|:--|
| `customers` | Một khách hàng trong hệ thống | `customer_id` | — | 1 khách hàng → nhiều đơn (`1–n`) |
| `orders` | Một đơn hàng | `order_id` | `customer_id` → `customers.customer_id` | 1 đơn → nhiều dòng hàng |
| `order_items` | Một dòng sản phẩm được ghi nhận trong một đơn | `order_item_id` | `order_id` → `orders.order_id`; `product_id` → `products.product_id` | Nhiều dòng thuộc một đơn; nhiều dòng cùng tham chiếu một sản phẩm |
| `products` | Một sản phẩm trong danh mục hiện tại | `product_id` | — | 1 sản phẩm → nhiều dòng đơn |
| `payments` | Một lần ghi nhận giao dịch thanh toán của đơn | `payment_id` | `order_id` → `orders.order_id` | 1 đơn → 0, 1 hoặc nhiều giao dịch |

Đọc ký hiệu `||--o{` trong sơ đồ: phía `||` là **đúng một bản ghi**; phía `o{` là **không hoặc nhiều bản ghi**. Đây là mô hình quan hệ *cho phép* các tình huống đó; quy tắc nghiệp vụ thực tế có thể áp đặt chặt hơn, ví dụ đơn hoàn tất bắt buộc có ít nhất một dòng hàng.

Nhìn `orders` và `order_items`: `order_id` là PK ở bảng `orders` nhưng là FK **có thể lặp** ở `order_items`. Vì vậy, một mã đơn xuất hiện hai lần trong `order_items` không nhất thiết là dữ liệu trùng: nó có thể chứa hai sản phẩm khác nhau. Ngược lại, cùng một `order_item_id` xuất hiện hai lần là dấu hiệu vi phạm grain dự kiến.

Quan hệ giữa đơn và sản phẩm là **nhiều–nhiều** nếu nhìn ở mức đối tượng: mỗi đơn có thể chứa nhiều sản phẩm, và mỗi sản phẩm có thể nằm trong nhiều đơn. Bảng `order_items` tách quan hệ này thành hai quan hệ 1–n. Nếu một sản phẩm được phép xuất hiện ở nhiều dòng của cùng một đơn (ví dụ hai đợt giá), `(order_id, product_id)` **không** đủ duy nhất; dùng `order_item_id` hoặc `(order_id, line_no)` theo quy tắc thực tế.

## 4. Bộ dữ liệu mẫu: xác định grain trước khi nối

Tất cả giá trị bên dưới là **dữ liệu minh họa tự chứa**, đơn vị tiền là đồng Việt Nam (VND). Quy ước riêng của ví dụ: doanh thu mặt hàng được tính theo giá tại thời điểm bán, trừ giảm giá dòng; chỉ tính đơn có trạng thái `completed`. Không tính thuế, phí vận chuyển hay hoàn tiền vì mô hình mẫu không cung cấp các cấu phần ấy.

**Bảng `customers` — một dòng cho mỗi khách hàng**

| customer_id (PK) | name |
|:--|:--|
| C01 | Minh |
| C02 | Lan |

**Bảng `orders` — một dòng cho mỗi đơn**

| order_id (PK) | customer_id (FK) | ordered_at | status |
|:--|:--|:--|:--|
| O501 | C01 | 2026-11-02 | completed |
| O502 | C01 | 2026-11-03 | completed |
| O503 | C02 | 2026-11-04 | cancelled |

**Bảng `products` — một dòng cho mỗi sản phẩm**

| product_id (PK) | product_name |
|:--|:--|
| P01 | Sách |
| P02 | Phụ kiện |

**Bảng `order_items` — một dòng cho mỗi mặt hàng trong đơn**

| order_item_id (PK) | order_id (FK) | product_id (FK) | quantity | unit_price_vnd | discount_vnd |
|:--|:--|:--|--:|--:|--:|
| I01 | O501 | P01 | 2 | 100.000 | 20.000 |
| I02 | O501 | P02 | 1 | 150.000 | 0 |
| I03 | O502 | P01 | 1 | 100.000 | 0 |
| I04 | O503 | P02 | 1 | 150.000 | 0 |

**Bảng `payments` — một dòng cho mỗi giao dịch thanh toán**

| payment_id (PK) | order_id (FK) | payment_state | amount_vnd |
|:--|:--|:--|--:|
| T01 | O501 | captured | 180.000 |
| T02 | O501 | captured | 150.000 |
| T03 | O502 | captured | 100.000 |
| T04 | O503 | void | 150.000 |

Quan sát từ bảng mẫu:

- Khách C01 đặt **2 đơn**; `customer_id = C01` lặp trong `orders` là đúng quan hệ 1–n.
- Đơn O501 có **2 dòng hàng** và **2 giao dịch thanh toán**; `order_id = O501` lặp trong hai bảng con theo hai ý nghĩa khác nhau.
- O503 bị hủy: vẫn có dòng sản phẩm và giao dịch `void`, nhưng không thuộc doanh thu của **đơn hoàn tất**.
- Trạng thái thanh toán `captured` và `void` là thuộc tính **giao dịch thanh toán**, không thay thế trạng thái toàn đơn ở bảng `orders`.

### Tính câu hỏi kinh doanh ở grain phù hợp

Doanh thu mặt hàng của từng dòng = `quantity × unit_price_vnd − discount_vnd`:

| Đơn hoàn tất | Dòng hợp lệ | Doanh thu theo dòng (VND) | Tổng theo đơn (VND) |
|:--|:--|:--|--:|
| O501 | I01: `2 × 100.000 − 20.000 = 180.000`; I02: `1 × 150.000 = 150.000` | 180.000 + 150.000 | **330.000** |
| O502 | I03: `1 × 100.000 = 100.000` | 100.000 | **100.000** |
| **Tổng** | **3 dòng thuộc 2 đơn hoàn tất** | — | **430.000** |

Kết luận hợp lệ trong phạm vi mô hình mẫu: **doanh thu mặt hàng của các đơn hoàn tất trong tháng 11/2026 là 430.000 VND**. Đây là số tiền theo định nghĩa bài tập, không mặc nhiên là doanh thu đã ghi nhận theo chuẩn kế toán.

## 5. Bẫy nối bảng: một đơn có hai nhánh 1–n

Giả sử ta nối `orders` với **cả** `order_items` và `payments` chỉ bằng `order_id`:

```sql
-- Ví dụ sai cho mục tiêu SUM doanh thu theo dòng hàng.
SELECT
    SUM(oi.quantity * oi.unit_price_vnd - oi.discount_vnd) AS revenue_vnd
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
JOIN payments AS p ON p.order_id = o.order_id
WHERE o.status = 'completed';
```

Lược đồ đã cho phép một đơn có nhiều dòng hàng **và** nhiều thanh toán. Mỗi dòng hàng được ghép với **từng** thanh toán của cùng đơn, tạo ra *fanout* (nhân bản dòng sau JOIN):

| order_id | order_item_id | payment_id | Giá trị dòng hàng (VND) |
|:--|:--|:--|--:|
| O501 | I01 | T01 | 180.000 |
| O501 | I01 | T02 | 180.000 |
| O501 | I02 | T01 | 150.000 |
| O501 | I02 | T02 | 150.000 |
| O502 | I03 | T03 | 100.000 |

Thay vì **3 dòng hàng** hợp lệ, truy vấn trả **5 dòng sau JOIN**. O501 có `2 × 2 = 4` cặp dòng hàng–thanh toán; doanh thu O501 bị cộng thành `660.000`, cộng O502 `100.000` thành **760.000 VND**, sai **330.000 VND** so với đáp án đúng.

Đây không phải lỗi của `SUM`: lỗi nằm ở **grain của tập kết quả đã thay đổi**, khiến một chỉ số từ bảng `order_items` bị lặp khi nối sang bảng `payments`.

### Hai cách an toàn tùy câu hỏi

**Cách A — Chỉ nối những bảng cần cho KPI.** Để tính doanh thu mặt hàng của các đơn hoàn tất, chỉ cần `orders` để lọc trạng thái và `order_items` để cộng giá trị:

```sql
-- SQL minh họa; cột ordered_at được giả định là ngày/giờ hợp lệ
-- và đã quy về cùng múi giờ báo cáo.
SELECT
    SUM(oi.quantity * oi.unit_price_vnd - oi.discount_vnd) AS revenue_vnd
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.status = 'completed'
  AND o.ordered_at >= '2026-11-01'
  AND o.ordered_at <  '2026-12-01';
-- Kết quả trên dữ liệu mẫu: 430000
```

**Cách B — Tổng hợp mỗi bảng con về grain đơn hàng trước khi nối.** Khi cần so sánh giá trị hàng hóa với khoản tiền `captured`, tạo **một dòng trên mỗi `order_id`** trong từng bảng con rồi nối:

```sql
WITH item_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price_vnd - discount_vnd) AS item_revenue_vnd
    FROM order_items
    GROUP BY order_id
),
payment_totals AS (
    SELECT
        order_id,
        SUM(
            CASE
                WHEN payment_state = 'captured' THEN amount_vnd
                ELSE 0
            END
        ) AS captured_vnd
    FROM payments
    GROUP BY order_id
)
SELECT
    o.order_id,
    i.item_revenue_vnd,
    COALESCE(p.captured_vnd, 0) AS captured_vnd
FROM orders AS o
LEFT JOIN item_totals AS i
    ON i.order_id = o.order_id
LEFT JOIN payment_totals AS p
    ON p.order_id = o.order_id
WHERE o.status = 'completed'
  AND o.ordered_at >= '2026-11-01'
  AND o.ordered_at <  '2026-12-01';
-- O501: 330000 | 330000
-- O502: 100000 | 100000
```

Hai giá trị trùng nhau **trong dữ liệu minh họa** do giả định đơn giản. Trong hệ thống thực, thanh toán có thể tách đợt, còn chờ xử lý, bao gồm vận chuyển/thuế hoặc có hoàn tiền. Vì vậy không được mặc định `captured_vnd = item_revenue_vnd` mà chưa đối chiếu quy tắc nghiệp vụ và thời điểm chốt.

**Các lưu ý khi nối:**

- `INNER JOIN` loại bản ghi ở một phía **không tìm thấy dòng khớp**; `LEFT JOIN` giữ các dòng ở phía trái và điền `NULL` ở các cột phía phải khi không khớp.
- Nếu muốn đếm **số đơn có ít nhất một thanh toán thành công**, có thể dùng `EXISTS`; nếu dùng `COUNT(DISTINCT order_id)` sau JOIN, chỉ số đếm đơn có thể đúng nhưng **tổng tiền vẫn có thể sai vì fanout**.
- Trước khi nối, xác nhận có phải đang nối bằng **toàn bộ khóa liên kết** hay không: một hệ thống có khóa đơn ghép `(store_id, order_id)` sẽ nối sai nếu chỉ dùng `order_id`.
- Không tùy tiện dùng `DISTINCT` để “xóa trùng” số tiền: hai dòng hợp lệ có thể tình cờ có cùng số tiền, và `SUM(DISTINCT amount)` sẽ loại nhầm giá trị thật.

## 6. Kiểm tra khóa và quan hệ trên dữ liệu nguồn

**Đọc sơ đồ là bước đầu; phải kiểm tra xem dữ liệu có tuân theo sơ đồ hay không.** Các truy vấn SQL sau minh họa các kiểm tra tối thiểu; điều chỉnh theo hệ quản trị và khả năng truy cập của dự án.

### 6.1. Kiểm tra tính duy nhất của khóa chính

```sql
-- Kỳ vọng không trả dòng nào nếu order_id thực sự duy nhất.
SELECT order_id, COUNT(*) AS n
FROM orders
GROUP BY order_id
HAVING COUNT(*) > 1;
```

Với khóa ghép, cần nhóm theo **tất cả** cột tạo khóa. Ví dụ bảng sự kiện theo ngày có thể xác định grain là “một dòng mỗi `(store_id, snapshot_date)`”:

```sql
SELECT store_id, snapshot_date, COUNT(*) AS n
FROM store_daily_snapshots
GROUP BY store_id, snapshot_date
HAVING COUNT(*) > 1;
```

`store_daily_snapshots` chỉ là **tên ví dụ để minh họa khóa ghép**, không phải bảng có trong bộ dữ liệu đơn hàng ở phần 4. Ngoài kiểm tra trùng, phải kiểm tra `NULL` trên các cột khóa.

### 6.2. Kiểm tra khóa ngoại không khớp

```sql
-- Tìm dòng hàng có order_id không NULL nhưng không tồn tại đơn cha.
SELECT oi.order_item_id, oi.order_id
FROM order_items AS oi
LEFT JOIN orders AS o
    ON o.order_id = oi.order_id
WHERE oi.order_id IS NOT NULL
  AND o.order_id IS NULL;
```

Truy vấn không trả dòng trên dữ liệu mẫu. Với `order_id IS NULL`, cần đánh giá riêng quy tắc cho phép null hay không; đừng gộp tùy tiện với trường hợp “không có đơn cha”.

### 6.3. Xác nhận số dòng trước và sau nối

```sql
SELECT COUNT(*) AS item_rows
FROM order_items;
-- 4 trên toàn bộ dữ liệu mẫu

SELECT COUNT(*) AS item_payment_join_rows
FROM order_items AS oi
JOIN payments AS p ON p.order_id = oi.order_id;
-- 6 dòng trên toàn bộ dữ liệu mẫu:
-- O501: 2 x 2 = 4; O502: 1 x 1 = 1; O503: 1 x 1 = 1.
```

Nếu số dòng tăng, đó có thể là **đúng** với grain của phép nối, nhưng cần biết *vì sao* trước khi tính. Hãy lập kỳ vọng số dòng từ cardinality, rồi xác minh với kết quả thực tế. Đếm dòng giúp phát hiện fanout; nó không đủ để xác nhận đúng giá trị tiền hoặc toàn vẹn dữ liệu.

## 7. Những grain dễ gặp khi lập kế hoạch phân tích

| Nguồn dữ liệu | Grain ví dụ | Bẫy khi ghép hoặc tính chỉ số |
|:--|:--|:--|
| Khách hàng | Một dòng/khách hàng | Một người có nhiều đơn; JOIN với đơn làm nhân bản thuộc tính khách hàng. |
| Đơn hàng | Một dòng/đơn | Không nhầm số dòng sản phẩm với số đơn; đơn hủy vẫn có thể tồn tại. |
| Dòng hàng | Một dòng/dòng sản phẩm trong đơn | Một đơn nhiều dòng; giá theo lịch sử giao dịch khác giá hiện tại trong `products`. |
| Giao dịch thanh toán | Một dòng/lần thanh toán hoặc hoàn tiền | Một đơn có thể nhiều lần thu/hoàn; phải lọc đúng trạng thái và loại nghiệp vụ. |
| Sự kiện vận hành | Một dòng/sự kiện trạng thái | Sự kiện cập nhật nhiều lần; cần quy tắc chọn trạng thái cuối khi tạo bảng cấp đơn. |
| Snapshot hàng ngày | Một dòng/(đối tượng, ngày) | Cộng liên tiếp các ảnh chụp tồn kho sẽ đếm lại cùng tồn kho qua nhiều ngày. |
| Phiên truy cập | Một dòng/phiên | Một khách có nhiều phiên; JOIN nhiều đơn trong phiên có thể lặp phiên. |

Trong kho phân tích có thể dùng **bảng fact** (sự kiện/chỉ số) và **bảng dimension** (đặc tính đối tượng), nhưng vẫn phải hỏi grain. Ví dụ, bảng khách hàng lưu lịch sử thay đổi địa chỉ có thể có **nhiều phiên bản cho cùng `customer_id`**; nối theo `customer_id` mà không xét hiệu lực phiên bản vẫn có thể làm fanout. Không suy từ tên bảng “dimension” rằng đó chắc chắn là quan hệ 1–1.

## 8. Quy trình đọc một nguồn dữ liệu mới

Khi bắt đầu một câu hỏi kinh doanh, có thể dùng trình tự sau để hình thành kế hoạch thu thập và kiểm tra:

1. **Phát biểu KPI:** đơn vị đo, tử số/mẫu số hoặc phép cộng, thời kỳ, trạng thái hợp lệ, đơn vị tiền/tỷ lệ, thời điểm chốt.
2. **Chọn grain đích:** ví dụ “mỗi dòng sản phẩm” để tính doanh thu mặt hàng; “mỗi đơn” để đếm đơn; “mỗi khách hàng” để phân khúc khách.
3. **Vẽ quan hệ nguồn:** ghi bảng, PK, FK, khóa ghép nếu có và các quan hệ 1–n/n–n. Hỏi nguồn nào là snapshot, nguồn nào là lịch sử sự kiện.
4. **Kiểm tra dữ liệu:** độ duy nhất và null của khóa, FK mồ côi, tính đầy đủ, bản ghi đến trễ, phiên bản dữ liệu, múi giờ và đơn vị.
5. **Thiết kế đường nối:** tính trước số dòng dự kiến; chỉ mang các cột/bảng thật sự cần. Tổng hợp bảng con về grain đích trước khi kết hợp nhiều nhánh 1–n.
6. **Đối soát chỉ số:** so tổng theo đơn và tổng toàn chuỗi; so số dòng/số đơn duy nhất trước–sau JOIN; kiểm tra một vài mã đơn bằng tay.
7. **Ghi giới hạn:** phạm vi thiếu, quy ước loại trừ, chênh lệch giữa doanh thu mặt hàng và thanh toán, mức độ tin cậy của kết quả. Sau đó mới dùng SQL, Python hoặc R cho phân tích nâng cao.

Trong báo cáo, nên ghi ngắn: “**Grain đầu ra:** một dòng/đơn hoàn tất; **khóa:** `order_id`; **nguồn:** `orders` và `order_items`; **quy tắc cộng:** tổng giá trị dòng sau giảm giá; **kỳ:** tháng 11/2026”. Câu mô tả này giúp người đọc kiểm tra lại kết quả.

## 9. Bài tập tự kiểm tra

Xét **tình huống độc lập** với dữ liệu mẫu phần 4. Một đơn `O601` hoàn tất có hai dòng sản phẩm `J1` trị giá **120.000 VND** và `J2` trị giá **100.000 VND** (đã trừ giảm giá). Đơn được thanh toán qua hai giao dịch thành công `M61` = **100.000 VND** và `M62` = **120.000 VND**. Các mã dòng và mã thanh toán đều duy nhất trong bảng tương ứng.

Trước khi đọc lời giải, hãy trả lời:

1. Grain của `orders`, `order_items` và `payments` là gì? Cột nào có thể là PK và FK?
2. Nếu nối ba bảng chỉ bằng `order_id`, đơn `O601` tạo ra bao nhiêu dòng sau JOIN?
3. Kết quả sai là bao nhiêu nếu dùng `SUM(item_amount)` trên tập sau JOIN? Doanh thu mặt hàng đúng là bao nhiêu?
4. Nếu cần báo cáo một dòng mỗi đơn gồm `item_total` và `captured_total`, bạn sẽ tổng hợp ở cấp nào trước khi JOIN?

### Đáp án tự đối chiếu

- `orders`: một dòng/đơn (PK `order_id`). `order_items`: một dòng/dòng hàng (PK `order_item_id`, FK `order_id`). `payments`: một dòng/giao dịch (PK `payment_id`, FK `order_id`).
- `O601` có 2 dòng hàng và 2 thanh toán, nên JOIN hai nhánh 1–n tạo `2 × 2 = 4` dòng.
- `SUM(item_amount)` sau JOIN cộng `(120.000 + 100.000) × 2 = 440.000 VND`, **sai**. Giá trị đúng của đơn là `120.000 + 100.000 = 220.000 VND`.
- Tổng hợp `order_items` thành một dòng/`order_id` với `SUM(item_amount)` và `payments` thành một dòng/`order_id` với `SUM(amount_vnd)` sau khi chọn đúng trạng thái thanh toán; sau đó JOIN hai tập kết quả với `orders`. Với dữ liệu này, cả hai tổng đều là **220.000 VND**.

**Tự đánh giá:** Nếu bạn giải thích được vì sao JOIN sinh 4 dòng, vì sao `SUM(DISTINCT item_amount)` không phải cách sửa đáng tin cậy, và vì sao phải chọn grain đầu ra trước khi tính KPI, bạn đã nắm được nền tảng đọc quan hệ dữ liệu cho phân tích.

## 10. Ghi nhớ

**PK xác định một dòng; FK tạo đường liên kết; grain cho biết một dòng có ý nghĩa gì; cardinality dự báo phép nối có thể nhân bản những gì.** Khi số dòng bị nhân lên, việc cộng, đếm và tính tỷ lệ có thể sai dù câu lệnh SQL chạy thành công. Cách làm vững chắc là phát biểu KPI và grain đích trước, kiểm tra khóa thực tế, rồi chỉ nối/tổng hợp ở cấp độ phù hợp. Đó là nền tảng để các kết quả DATA_ANALYTICS bằng SQL, Python hay R có thể kiểm tra và dùng trong quyết định kinh doanh.
