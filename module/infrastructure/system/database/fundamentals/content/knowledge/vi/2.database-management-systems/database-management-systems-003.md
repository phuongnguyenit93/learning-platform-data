# Các thành phần chính: xử lý truy vấn, quản lý lưu trữ và quản lý giao dịch

Trong một **hệ quản trị cơ sở dữ liệu (Database Management System – DBMS)**, lệnh SQL mà ứng dụng gửi tới chỉ là điểm bắt đầu. Hệ thống còn phải hiểu yêu cầu, tìm dữ liệu trên bộ nhớ hoặc đĩa, điều phối nhiều người dùng cùng truy cập và bảo đảm kết quả vẫn đúng nếu một thao tác thất bại. Ba nhóm thành phần phối hợp chặt chẽ để thực hiện các công việc đó là **bộ xử lý truy vấn**, **bộ quản lý lưu trữ** và **bộ quản lý giao dịch**.

Bài học thuộc chương **Hệ quản trị dữ liệu** của học phần **DATABASE_FUNDAMENTALS**. Đây là kiến thức nền để tiếp tục tìm hiểu bảng, khóa, ràng buộc toàn vẹn, chuẩn hóa, SQL, chỉ mục, giao dịch, truy cập đồng thời cũng như việc lựa chọn và vận hành cơ sở dữ liệu quan hệ hoặc phi quan hệ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt trách nhiệm của ba nhóm thành phần chính trong DBMS và giải thích cách chúng tương tác.
2. Mô tả đường đi của một truy vấn từ phân tích SQL, lập kế hoạch đến thực thi.
3. Giải thích vì sao DBMS cần trang dữ liệu, bộ đệm (buffer), chỉ mục (index) và nhật ký ghi trước (write-ahead log).
4. Liên hệ giao dịch với tính chất ACID, khóa, MVCC, mức cô lập và khôi phục sau sự cố.
5. Dùng một ví dụ SQL và kế hoạch thực thi để nhận diện vấn đề về truy vấn, I/O và cạnh tranh truy cập.

## 2. Bức tranh tổng thể của DBMS

Một ứng dụng có thể gọi câu lệnh SQL qua trình điều khiển (driver), thư viện truy cập dữ liệu hoặc ORM. DBMS tiếp nhận yêu cầu, xác minh quyền và cấu trúc dữ liệu, thực thi thao tác phù hợp rồi trả kết quả. Bên trong, ba nhóm thành phần chia sẻ thông tin và tài nguyên:

| Thành phần | Câu hỏi cần giải quyết | Trách nhiệm điển hình |
|---|---|---|
| **Xử lý truy vấn (query processing)** | *Cần làm gì và thực hiện theo cách nào?* | Phân tích truy vấn, kiểm tra tên bảng/cột, tối ưu kế hoạch, thực thi các phép lọc, nối, sắp xếp, tổng hợp. |
| **Quản lý lưu trữ (storage management)** | *Dữ liệu ở đâu và truy cập thế nào?* | Quản lý tệp/trang, bản ghi, cấu trúc chỉ mục, bộ đệm, đọc và ghi dữ liệu vật lý. |
| **Quản lý giao dịch (transaction management)** | *Làm sao nhiều thao tác vẫn đúng khi chạy đồng thời hoặc gặp lỗi?* | Điều phối bắt đầu/hoàn tất/hủy giao dịch, mức cô lập, khóa hoặc phiên bản dữ liệu, ghi nhật ký và hỗ trợ khôi phục. |

~~~mermaid
flowchart TB
    A["Ứng dụng / SQL client"] --> B["Xử lý truy vấn<br/>Phân tích → tối ưu → thực thi"]
    B <--> C["Quản lý lưu trữ<br/>Bản ghi, chỉ mục, buffer"]
    C <--> D[("RAM / SSD / đĩa")]
    E["Quản lý giao dịch<br/>Giao dịch, đồng thời, khôi phục"] -. "điều phối truy cập" .-> B
    E -. "phối hợp ghi / log" .-> C
    F["Catalog, thống kê, phân quyền"] -. "cung cấp metadata" .-> B
~~~

*Sơ đồ khái niệm:* catalog hệ thống, quản lý người dùng, bộ nhớ và các tiến trình nền cũng rất quan trọng; chúng hỗ trợ nhiều thành phần thay vì luôn thuộc riêng một nhóm. Cấu trúc tiến trình thực tế thay đổi theo sản phẩm DBMS.

Ví dụ, với lệnh `SELECT`, bộ xử lý truy vấn quyết định nên quét bảng hay dùng chỉ mục; bộ quản lý lưu trữ lấy các trang dữ liệu cần thiết; bộ quản lý giao dịch xác định phiên bản bản ghi mà truy vấn được phép nhìn thấy theo mức cô lập. Với lệnh `UPDATE`, hệ thống còn phải phối hợp thay đổi dữ liệu, kiểm soát xung đột và bảo vệ khả năng khôi phục.

## 3. Bộ xử lý truy vấn: từ SQL đến kết quả

### 3.1. Các bước xử lý

Một câu lệnh SQL thường đi qua các bước sau:

1. **Phân tích cú pháp (parsing):** chuyển chuỗi SQL thành cấu trúc có thể hiểu được; báo lỗi nếu cú pháp sai.
2. **Phân giải tên và kiểm tra ngữ nghĩa (binding/validation):** xác định bảng, cột, kiểu dữ liệu, hàm và quyền truy cập; chẳng hạn phát hiện một cột không tồn tại.
3. **Viết lại và tạo kế hoạch logic:** biểu diễn yêu cầu bằng các phép toán quan hệ như chọn/lọc (selection), chiếu cột (projection), nối (join), nhóm và tổng hợp (aggregation). Hệ thống có thể đơn giản hóa biểu thức hoặc đẩy điều kiện lọc xuống gần nguồn dữ liệu.
4. **Tối ưu hóa (optimization):** xét các phương án thực thi, ước lượng số dòng trung gian và chi phí dựa trên thống kê, chỉ mục sẵn có, khả năng đọc/ghi và đặc điểm truy vấn.
5. **Thực thi (execution):** chạy các toán tử của **kế hoạch vật lý** để đọc bản ghi, lọc, nối, tính toán và trả dữ liệu cho ứng dụng.

**Kế hoạch logic** mô tả phép toán cần thực hiện; **kế hoạch vật lý** chỉ rõ cách làm, ví dụ quét tuần tự (sequential scan) hay quét chỉ mục (index scan), nối bằng vòng lặp lồng nhau (nested loop) hay nối băm (hash join). Hai câu SQL có thể có cùng ý nghĩa logic nhưng tốc độ khác nhau nếu kế hoạch thực thi khác nhau.

### 3.2. Ví dụ: truy vấn báo cáo bán hàng

Các ví dụ dưới đây sử dụng cú pháp **PostgreSQL** để minh họa; kiểu dữ liệu, toán tử và cú pháp tối ưu hóa có thể khác ở MySQL, SQL Server hoặc một DBMS khác.

~~~sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    name       TEXT NOT NULL,
    price      NUMERIC(12, 2) NOT NULL CHECK (price >= 0),
    stock      INTEGER NOT NULL CHECK (stock >= 0)
);

CREATE TABLE orders (
    order_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    qty        INTEGER NOT NULL CHECK (qty > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_orders_time_product
    ON orders (created_at, product_id);
~~~

Hai bảng thể hiện quan hệ một-nhiều: một sản phẩm có thể xuất hiện trong nhiều đơn hàng. **Khóa chính** bảo đảm định danh duy nhất, **khóa ngoại** bảo vệ tham chiếu và **CHECK** hạn chế các giá trị không hợp lệ. Các ràng buộc này hỗ trợ tính nhất quán của dữ liệu nhưng không thay thế quy tắc nghiệp vụ trong ứng dụng.

Giả sử cần thống kê số lượng bán của mỗi sản phẩm trong một khoảng thời gian:

~~~sql
SELECT p.product_id, p.name, SUM(o.qty) AS sold_qty
FROM orders AS o
JOIN products AS p ON p.product_id = o.product_id
WHERE o.created_at >= TIMESTAMPTZ '2026-01-01 00:00:00+07'
GROUP BY p.product_id, p.name
ORDER BY sold_qty DESC
LIMIT 10;
~~~

Về mặt logic, DBMS phải lọc đơn hàng theo thời gian, nối với sản phẩm, nhóm theo sản phẩm, cộng số lượng, sắp xếp và lấy 10 dòng đầu. Về mặt vật lý, bộ tối ưu có thể chọn quét `orders` bằng chỉ mục `idx_orders_time_product` hoặc quét toàn bảng; quyết định phụ thuộc vào lượng dữ liệu, độ chọn lọc của điều kiện và ước lượng chi phí.

Có thể xem kế hoạch của PostgreSQL bằng:

~~~sql
EXPLAIN
SELECT p.product_id, p.name, SUM(o.qty) AS sold_qty
FROM orders AS o
JOIN products AS p ON p.product_id = o.product_id
WHERE o.created_at >= TIMESTAMPTZ '2026-01-01 00:00:00+07'
GROUP BY p.product_id, p.name
ORDER BY sold_qty DESC
LIMIT 10;
~~~

Các tên toán tử như `Seq Scan`, `Index Scan`, `Hash Join`, `HashAggregate` hoặc `Sort` mô tả cách thực thi đã chọn. `EXPLAIN (ANALYZE, BUFFERS)` thực sự chạy lệnh và bổ sung thời gian, số dòng thực tế cùng thông tin sử dụng buffer; khi phân tích một câu lệnh thay đổi dữ liệu, cần thận trọng vì nó **có thể ghi dữ liệu**.

> **Lưu ý:** chỉ mục không mặc nhiên giúp mọi truy vấn nhanh hơn. Với bảng nhỏ hoặc điều kiện lấy phần lớn bản ghi, quét tuần tự có thể rẻ hơn. Chỉ mục cũng chiếm dung lượng và tạo thêm công việc khi `INSERT`, `UPDATE` hoặc `DELETE`.

### 3.3. Thống kê và chất lượng kế hoạch

Bộ tối ưu thường dựa vào **thống kê** (số dòng, phân bố giá trị, độ chọn lọc) để ước lượng số dòng đi qua từng toán tử. Ước lượng quá thấp hoặc quá cao có thể dẫn đến lựa chọn phép nối hoặc kiểu quét kém hiệu quả. Khi xử lý một truy vấn chậm, cần so sánh số dòng *ước lượng* và *thực tế*, đồng thời xét lượng đọc/ghi, điều kiện lọc và chỉ mục; không nên chỉ nhìn vào thời gian của một lần chạy.

## 4. Bộ quản lý lưu trữ: từ bản ghi logic đến trang vật lý

Trong SQL, lập trình viên làm việc với bảng và dòng. Tuy nhiên, DBMS thường tổ chức dữ liệu thành các **trang (page/block)** trên thiết bị lưu trữ, quản lý vị trí bản ghi trong trang và cung cấp cách tìm dữ liệu hiệu quả.

### 4.1. Những bộ phận thường gặp

| Bộ phận | Chức năng | Tác động thực tế |
|---|---|---|
| **File/page manager** | Sắp xếp tệp, trang dữ liệu, vùng trống và vị trí bản ghi. | Quyết định cách đọc/ghi các khối dữ liệu vật lý. |
| **Record/access methods** | Cung cấp phương thức duyệt bản ghi, quét bảng và truy cập theo khóa. | Biến yêu cầu từ bộ thực thi thành thao tác trên dữ liệu. |
| **Index manager** | Duy trì cấu trúc tra cứu như B-tree; một số hệ dùng hash hoặc LSM-tree. | Giảm lượng dữ liệu phải đọc cho các truy vấn phù hợp. |
| **Buffer manager** | Lưu các trang thường dùng trong RAM và quyết định trang nào được nạp hoặc ghi ra đĩa. | Giảm I/O nhưng phải quản lý trang đã sửa đổi (*dirty page*). |
| **Phần lưu trữ bền vững** | Ghi tệp dữ liệu, tệp chỉ mục và phối hợp với nhật ký phục hồi. | Giữ dữ liệu qua lần khởi động lại theo bảo đảm cấu hình của DBMS. |

Không phải mọi DBMS đều lưu dữ liệu giống nhau. PostgreSQL thường lưu dòng bảng trong heap và giữ chỉ mục ở cấu trúc riêng; InnoDB của MySQL tổ chức dữ liệu theo clustered index; cơ sở dữ liệu dạng cột ưu tiên đọc các cột cần thiết cho phân tích; hệ key-value có thể dùng LSM-tree. Dù khác về cách tổ chức, chúng đều phải giải quyết bài toán bố trí, truy cập và duy trì dữ liệu.

### 4.2. Bộ đệm và I/O

Khi một toán tử cần đọc bản ghi:

1. Bộ quản lý lưu trữ xác định trang chứa dữ liệu (qua chỉ mục hoặc vị trí quét).
2. **Buffer manager** tìm trang trong RAM; nếu thiếu (*cache miss*), trang được đọc từ thiết bị lưu trữ.
3. Bộ thực thi nhận các bản ghi phù hợp. Nếu bản ghi bị sửa, trang trong bộ đệm có thể trở thành **dirty**.
4. DBMS ghi các trang dirty ra đĩa sau đó, tùy chính sách của hệ thống; việc này không nhất thiết xảy ra ngay lúc `UPDATE` hoặc `COMMIT` được gọi.

Điểm đáng chú ý là **đọc logic** (tham chiếu một trang dữ liệu) không đồng nghĩa với **đọc vật lý** từ đĩa: trang đã nằm trong buffer có thể được sử dụng mà không phải đọc đĩa thêm. Vì vậy, dung lượng buffer, độ chọn lọc truy vấn và cách bố trí chỉ mục đều tác động đến hiệu năng.

### 4.3. Write-ahead logging (WAL) và checkpoint

Nhiều DBMS giao dịch sử dụng **write-ahead log (WAL)**: mô tả thay đổi được ghi vào nhật ký trước khi trang dữ liệu liên quan được ghi bền vững xuống tệp dữ liệu. Nguyên tắc này cho phép DBMS khôi phục các cập nhật đã cam kết ngay cả khi trang dữ liệu chưa kịp được ghi vào tệp chính lúc xảy ra sự cố.

Một **checkpoint** tạo mốc thuận lợi cho quá trình phục hồi, chẳng hạn ghi hoặc đồng bộ những trang liên quan và lưu trạng thái cần thiết. Checkpoint không có nghĩa toàn bộ nhật ký lập tức bị xóa; việc giữ hoặc tái sử dụng log tùy cơ chế khôi phục và sao chép của từng hệ.

WAL nối kết chặt chẽ **lưu trữ** và **giao dịch**: storage manager quản lý trang dữ liệu, trong khi transaction/recovery manager phối hợp trạng thái commit, log và quy trình phục hồi. Mức bảo đảm bền vững còn phụ thuộc vào cấu hình ghi đồng bộ và độ tin cậy của lớp lưu trữ.

## 5. Bộ quản lý giao dịch: tính đúng đắn khi nhiều thao tác cùng diễn ra

**Giao dịch (transaction)** là đơn vị thao tác logic mà ứng dụng muốn xử lý nhất quán. Chẳng hạn, khi đặt mua một món hàng, hệ thống cần giảm số lượng tồn kho **và** ghi nhận đơn hàng; không được chỉ thực hiện một nửa quy trình rồi coi là thành công.

### 5.1. Bốn tính chất ACID

| Tính chất | Ý nghĩa | Ví dụ đặt hàng |
|---|---|---|
| **Atomicity – nguyên tử** | Các thay đổi của giao dịch được hoàn tất như một đơn vị hoặc bị hủy khi thất bại. | Nếu không ghi được đơn hàng thì thao tác giảm tồn kho của cùng giao dịch không được duy trì. |
| **Consistency – nhất quán** | Giao dịch thành công phải giữ các ràng buộc và quy tắc được hệ thống biểu đạt. | `CHECK (stock >= 0)` và khóa ngoại không bị vi phạm. |
| **Isolation – cô lập** | Các giao dịch đồng thời không được quan sát hoặc tác động lên nhau theo cách vượt quá mức cô lập đã chọn. | Hai khách cùng mua sản phẩm cuối phải được xử lý theo quy tắc kiểm soát cạnh tranh. |
| **Durability – bền vững** | Khi DBMS xác nhận commit thành công, thay đổi được bảo vệ trước sự cố trong phạm vi bảo đảm của hệ thống. | Đơn hàng đã xác nhận vẫn được khôi phục sau sự cố máy chủ. |

**Consistency cần cả thiết kế lược đồ lẫn logic nghiệp vụ.** DBMS có thể kiểm tra khóa, ràng buộc và tính toàn vẹn do người thiết kế khai báo, nhưng không tự biết mọi quy tắc kinh doanh nếu quy tắc đó chưa được mô hình hóa.

### 5.2. Ví dụ giao dịch mua hàng an toàn trước cạnh tranh

Đoạn mã PostgreSQL sau giảm hai đơn vị tồn kho và chỉ tạo đơn khi phép giảm tồn kho thực sự thành công:

~~~sql
BEGIN;

WITH reserved AS (
    UPDATE products
    SET stock = stock - 2
    WHERE product_id = 101
      AND stock >= 2
    RETURNING product_id, price
)
INSERT INTO orders (product_id, qty, unit_price)
SELECT product_id, 2, price
FROM reserved
RETURNING order_id;

COMMIT;
~~~

Giả sử sản phẩm `101` đã tồn tại. Nếu câu lệnh `INSERT ... RETURNING` trả về một `order_id`, cả việc giảm kho và tạo đơn đã thực hiện thành công trước khi `COMMIT` xác nhận giao dịch. Nếu không có dòng trả về, sản phẩm không tồn tại **hoặc** tồn kho không đủ; khi đó không có đơn mới và không có số lượng tồn bị trừ. Ứng dụng cần kiểm tra số dòng trả về, chỉ báo thành công sau khi commit thành công và dùng `ROLLBACK` khi phải hủy hoặc khi xử lý lỗi trong giao dịch.

Hai điểm thiết kế giúp tránh bán vượt tồn kho:

- Điều kiện `stock >= 2` nằm **trong cùng câu UPDATE** với phép trừ, thay vì đọc tồn kho trước rồi cập nhật vô điều kiện ở một bước riêng.
- Với PostgreSQL, hai giao dịch cùng cập nhật một dòng sẽ được điều phối bằng khóa dòng; dưới `READ COMMITTED`, khi giao dịch chờ tiếp tục, điều kiện `WHERE` được đánh giá lại đối với phiên bản dòng thích hợp.

Nếu cần sửa nhiều sản phẩm trong một đơn, ứng dụng phải xác nhận **tất cả** thao tác hợp lệ trước khi commit; lỗi ở một bước phải dẫn đến rollback toàn bộ. Có thể sắp xếp thứ tự khóa các dòng nhất quán để giảm nguy cơ deadlock.

### 5.3. Điều khiển truy cập đồng thời

DBMS thường phối hợp một hoặc nhiều kỹ thuật:

- **Khóa (locking):** ngăn các thao tác xung đột truy cập cùng tài nguyên theo cách không an toàn. Khóa có thể áp dụng ở mức dòng, trang, bảng hoặc phạm vi khác tùy hệ quản trị.
- **MVCC (Multi-Version Concurrency Control):** duy trì nhiều phiên bản bản ghi để truy vấn đọc có thể thấy một ảnh chụp dữ liệu phù hợp mà không cần chờ mọi thao tác ghi. Các phiên bản cũ cần được dọn dẹp theo cơ chế riêng của DBMS.
- **Phát hiện/giải quyết deadlock:** khi các giao dịch chờ nhau theo vòng, DBMS có thể hủy một giao dịch để các giao dịch khác tiếp tục; ứng dụng nên chuẩn bị xử lý thử lại.
- **Mức cô lập (isolation level):** quy định các hiệu ứng đồng thời mà giao dịch có thể quan sát, từ đó ảnh hưởng đến tính đúng đắn và khả năng chạy song song.

Các hiện tượng thường được nhắc đến gồm *dirty read* (đọc dữ liệu chưa commit), *non-repeatable read* (đọc lại một dòng cho kết quả khác sau commit của giao dịch khác), *phantom read* (chạy lại truy vấn điều kiện và thấy tập dòng thay đổi) và *serialization anomaly* (kết quả không tương đương một thứ tự chạy tuần tự hợp lệ).

| Mức cô lập SQL | Ý tưởng chính | Điều cần nhớ |
|---|---|---|
| **READ UNCOMMITTED** | Cho phép mức cô lập rất thấp theo chuẩn SQL. | Có thể cho phép dirty read; không phải DBMS nào cũng triển khai đúng tên gọi này. |
| **READ COMMITTED** | Truy vấn không đọc dữ liệu chưa commit. | Hai lần đọc trong cùng giao dịch vẫn có thể thấy kết quả khác nhau. |
| **REPEATABLE READ** | Giữ kết quả đọc ổn định hơn trong một giao dịch. | Bảo đảm chính xác với phantom và các bất thường khác tùy DBMS; vẫn cần hiểu kiểu triển khai. |
| **SERIALIZABLE** | Cam kết kết quả tương đương một lịch chạy tuần tự. | Có thể phải chờ hoặc hủy giao dịch xung đột; ứng dụng cần cơ chế retry phù hợp. |

Ví dụ, PostgreSQL xử lý `READ UNCOMMITTED` theo hành vi của `READ COMMITTED`. `SERIALIZABLE` có thể trả lỗi serialization failure; thử lại phải thực hiện **toàn bộ giao dịch**, không chỉ gửi lại câu lệnh vừa lỗi.

### 5.4. Commit, rollback và khôi phục

Khi giao dịch thành công, `COMMIT` xác nhận kết quả theo quy tắc của DBMS; `ROLLBACK` hủy các thay đổi chưa commit của giao dịch. Để chịu lỗi, hệ quản trị phối hợp:

1. **Transaction state:** theo dõi giao dịch đang chạy, đã commit hay đã hủy.
2. **Log/recovery:** ghi thông tin cần thiết để phục hồi trạng thái dữ liệu; xử lý các thay đổi đã commit và công việc còn dang dở theo thuật toán phục hồi của hệ.
3. **Concurrency control:** giải phóng tài nguyên, quản lý các xung đột và bảo đảm những phiên bản dữ liệu được phép hiển thị.

Ví dụ, một giao dịch có thể đã được xác nhận commit trong nhật ký nhưng một số trang dữ liệu vẫn đang là dirty page ở RAM. Nếu máy chủ mất điện, quá trình phục hồi sử dụng log và trạng thái đã lưu để tái lập kết quả bền vững theo bảo đảm của hệ quản trị. Vì vậy, **commit không đồng nghĩa với việc mọi trang dữ liệu của giao dịch đã được ghi ngay vào tệp bảng**.

## 6. Ba thành phần phối hợp trong một yêu cầu thực tế

Xét lệnh mua hàng ở mục 5.2, đường đi điển hình là:

| Bước | Thành phần tham gia | Điều xảy ra |
|---|---|---|
| 1 | Xử lý truy vấn | Phân tích `WITH ... UPDATE ... INSERT` và kiểm tra bảng, cột, kiểu dữ liệu, quyền cùng ràng buộc liên quan. |
| 2 | Xử lý truy vấn | Chọn kế hoạch tìm `product_id = 101`, thường có thể dùng chỉ mục từ khóa chính. |
| 3 | Giao dịch | Xác định quyền ghi, điều phối các khóa/phiên bản bản ghi, xử lý cạnh tranh nếu có yêu cầu cập nhật cùng dòng. |
| 4 | Lưu trữ | Nạp trang chứa sản phẩm vào buffer (nếu chưa có), sửa dữ liệu và duy trì các cấu trúc cần thiết. |
| 5 | Xử lý truy vấn + lưu trữ | Lấy kết quả `RETURNING` để ghi dòng đơn hàng và cập nhật cấu trúc dữ liệu/chỉ mục tương ứng. |
| 6 | Giao dịch + phục hồi | Ghi trạng thái và thông tin nhật ký cần thiết để commit bền vững theo cấu hình. |
| 7 | DBMS → ứng dụng | Trả kết quả; ứng dụng xác nhận đặt hàng chỉ khi đã kiểm tra số dòng và commit thành công. |

Một câu `SELECT` cũng cần cả ba nhóm: bộ xử lý tạo kế hoạch; bộ lưu trữ cung cấp trang; bộ giao dịch xác định dữ liệu nào có thể đọc theo mức cô lập. Không nên hình dung ba nhóm này như ba chương trình độc lập chạy tuần tự: trong nhiều hệ thống, chúng là các mô-đun có lời gọi và trách nhiệm đan xen.

## 7. Phân biệt nguyên nhân khi hệ thống chậm hoặc sai

| Biểu hiện | Thành phần nên kiểm tra trước | Cách kiểm tra phù hợp |
|---|---|---|
| `SELECT` trả chậm khi bảng lớn | Xử lý truy vấn và chỉ mục | Đọc kế hoạch `EXPLAIN`, điều kiện lọc, kiểu join và ước lượng số dòng. |
| Truy vấn phải đọc nhiều trang dữ liệu | Lưu trữ và buffer | Xem logical/physical reads, cache hit, dung lượng bộ nhớ, kế hoạch scan. |
| Lệnh `UPDATE` bị chờ dù xử lý ít dòng | Quản lý giao dịch | Kiểm tra giao dịch giữ khóa, thời lượng giao dịch và deadlock. |
| Hai giao dịch cập nhật gây mất kết quả mong đợi | Giao dịch và logic ứng dụng | Xem mức cô lập, điều kiện cập nhật, khóa dòng và cách retry. |
| Sau sự cố, cần xác định trạng thái đơn hàng | Giao dịch, recovery và vận hành | Xem trạng thái commit, log, cơ chế khôi phục và quy trình sao lưu/khôi phục. |

Chẩn đoán hiệu năng cần nối kết các thành phần. Ví dụ, một kế hoạch join tạo quá nhiều dòng trung gian khiến buffer bị quá tải, làm I/O tăng và kéo dài thời gian giữ khóa. Tăng chỉ mục hoặc RAM riêng lẻ có thể không giải quyết được nguyên nhân ban đầu.

## 8. Liên hệ với cơ sở dữ liệu phi quan hệ và kho dữ liệu

Ba chức năng **hiểu yêu cầu – truy cập dữ liệu – bảo vệ tính đúng đắn** cũng xuất hiện trong nhiều hệ phi quan hệ, nhưng mức độ và ranh giới triển khai có thể khác:

- Với **document database** hoặc **key-value store**, truy vấn có thể được biểu diễn qua API thay vì SQL; hệ thống vẫn phải lựa chọn cách tìm bản ghi, duy trì chỉ mục và quản lý lưu trữ.
- Với **hệ phân tán**, quản lý giao dịch có thể liên quan nhiều nút, giao thức phối hợp và các mức nhất quán khác nhau. Không phải mọi sản phẩm đều hỗ trợ giao dịch đa bản ghi với cùng bảo đảm như một RDBMS truyền thống.
- Với **kho dữ liệu phân tích**, công cụ truy vấn thường tối ưu phép quét số lượng lớn, tổng hợp và lưu trữ theo cột; cách đánh đổi giữa đọc và ghi khác so với hệ xử lý giao dịch trực tuyến (OLTP).

Khi lựa chọn DBMS, cần xét kiểu truy vấn, mô hình dữ liệu, chỉ mục, giao dịch yêu cầu, mức độ cạnh tranh, dung lượng và phương án vận hành. Tên gọi “SQL” hay “NoSQL” tự nó chưa đủ để suy ra cách triển khai, hiệu năng hoặc bảo đảm giao dịch.

## 9. Tự kiểm tra

**Câu 1.** Một truy vấn dùng `WHERE` và `JOIN` chạy rất chậm dù không ghi dữ liệu. Thành phần nào chọn cách nối bảng, và thành phần nào thực sự đọc các trang cần thiết?

**Gợi ý:** bộ xử lý truy vấn chọn kế hoạch; bộ quản lý lưu trữ cung cấp trang và bản ghi. Cần kiểm tra kế hoạch cùng số lượng đọc.

**Câu 2.** Vì sao `COMMIT` có thể trả thành công dù chưa ghi mọi dirty page của giao dịch vào tệp bảng?

**Gợi ý:** WAL và cơ chế phục hồi cho phép bảo vệ các thay đổi đã cam kết theo cấu hình bền vững mà không cần ép ghi ngay từng trang dữ liệu.

**Câu 3.** Có một sản phẩm còn đúng một đơn vị; hai khách gửi yêu cầu mua gần như đồng thời. Vì sao cách `SELECT stock` rồi `UPDATE products SET stock = stock - 1` vô điều kiện lại nguy hiểm?

**Gợi ý:** hai giao dịch có thể cùng đọc tồn kho ban đầu. Cần kết hợp kiểm tra và cập nhật nguyên tử, xử lý khóa/xung đột và chỉ tạo đơn khi cập nhật thành công.

**Câu 4.** Nếu chỉ mục `created_at` đã tồn tại nhưng bộ tối ưu vẫn chọn `Seq Scan`, điều đó có chắc chắn là lỗi không?

**Gợi ý:** không. Với bảng nhỏ, điều kiện kém chọn lọc hoặc chi phí truy cập chỉ mục cao, quét tuần tự có thể hợp lý.

## 10. Ghi nhớ

- **Query processor** chuyển yêu cầu logic thành kế hoạch thực thi và chạy các phép toán dữ liệu.
- **Storage manager** tổ chức bản ghi, trang, chỉ mục và buffer để đọc/ghi hiệu quả.
- **Transaction manager** phối hợp tính nguyên tử, cô lập, commit/rollback và phục hồi để giữ kết quả đúng khi có cạnh tranh hoặc sự cố.
- **WAL, buffer và MVCC/locking** cho thấy ba thành phần gắn bó với nhau: một truy vấn vừa cần hiệu năng truy cập, vừa cần quy tắc hiển thị và khả năng khôi phục.
- Muốn hiểu một DBMS, hãy lần theo **câu lệnh → kế hoạch → truy cập trang → điều phối giao dịch → kết quả được xác nhận**.
