# Đánh giá thiết kế bằng yêu cầu nhất quán và số liệu đo thực tế

> **Chương:** Phi chuẩn hóa · **Module:** `DATABASE_FUNDAMENTALS`  
> **Phạm vi:** Quyết định có nên phi chuẩn hóa dữ liệu dựa trên yêu cầu nghiệp vụ, toàn vẹn dữ liệu, mô hình nhất quán, hiệu năng đo được và chi phí vận hành. Ví dụ SQL dùng **PostgreSQL**.  
> **Bài toán xuyên suốt:** Hệ thống bán hàng có bảng `orders` và `order_items`. Màn hình danh sách đơn cần hiển thị nhanh số dòng hàng và tổng tiền, trong khi các thao tác thanh toán/đối soát phải đọc giá trị đủ tin cậy.

Một lập luận thường gặp là: “Truy vấn `JOIN` chậm, hãy chép tổng tiền, tên khách và trạng thái thanh toán vào một bảng rộng để đọc nhanh”. Nghe hợp lý, nhưng nếu giá trị gốc thay đổi mà bản sao chưa cập nhật, màn hình có thể hiển thị tổng tiền sai. Đối với một trang thống kê nội bộ, độ trễ vài giây có thể chấp nhận được; đối với bước xác nhận số tiền cần thu hoặc giữ tồn kho, độ trễ tương tự có thể gây sai nghiệp vụ.

**Phi chuẩn hóa (denormalization)** là chủ đích lưu thêm dữ liệu dư thừa, dữ liệu tổng hợp hoặc một cách biểu diễn tối ưu cho việc đọc so với mô hình nguồn đã chuẩn hóa. Đây không phải lời khuyên bỏ khóa, bỏ ràng buộc hoặc sao chép dữ liệu tràn lan. Quyết định đúng phải trả lời đồng thời:

1. **Tính đúng:** Những giá trị nào bắt buộc phải nhất quán, trong phạm vi giao dịch hay thời gian nào?
2. **Hiệu năng:** Có bằng chứng nào từ workload thực tế rằng cách đọc hiện tại không đáp ứng mục tiêu?
3. **Đánh đổi:** Thời gian ghi, lưu trữ, độ trễ đồng bộ, khả năng khôi phục, kiểm thử và vận hành có còn trong ngân sách chấp nhận được?

Một bản thiết kế **chỉ nhanh hơn** nhưng **không có hợp đồng nhất quán, không có số liệu đo và không có phương án đối soát** chưa phải một phương án có thể tin cậy để triển khai.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **nguồn dữ liệu có thẩm quyền** với **bản sao đọc, bảng tổng hợp, materialized view và cache**.
2. Viết được **hợp đồng nhất quán** cho từng tác vụ: cập nhật tức thời, ảnh chụp lịch sử, đọc dữ liệu có thể trễ, đối soát và báo cáo.
3. Xác định **chỉ số đo trước/sau**: độ trễ p50/p95/p99, throughput, CPU, I/O, số dòng quét, chi phí ghi, dung lượng và tuổi bản sao.
4. Dùng `EXPLAIN (ANALYZE, BUFFERS)` và thống kê truy vấn để tìm nguyên nhân chậm trước khi thay đổi mô hình.
5. Đánh giá ít nhất ba phương án: **tối ưu truy vấn/chỉ mục**, **tổng hợp đồng bộ cùng transaction**, **bản sao bất đồng bộ/event/CDC**.
6. Hiểu rủi ro **dual write**, event đến lặp hoặc đảo thứ tự, dữ liệu cũ, mất sự kiện và quá trình backfill.
7. Viết SQL PostgreSQL mẫu với các bảng nguồn, truy vấn tổng hợp, materialized view và bảng projection có version.
8. Định nghĩa **tiêu chí chấp nhận và rollback** dựa trên tính đúng, hiệu năng đo được và khả năng vận hành.

## 2. Phi chuẩn hóa là đánh đổi có chủ đích, không phải xóa bỏ chuẩn hóa

Một mô hình đã chuẩn hóa có thể gồm:

- `customers` giữ thông tin khách hàng hiện tại.
- `orders` giữ thông tin cấp đơn.
- `order_items` giữ từng dòng sản phẩm, số lượng và giá đã chốt.
- `payments` giữ các lần thanh toán và trạng thái giao dịch.

Để hiển thị số dòng và tổng tiền một đơn, truy vấn có thể tính từ `order_items`. **Phi chuẩn hóa** có thể lưu sẵn `line_count` và `items_subtotal_vnd` trong một bảng đọc `order_summary`; thay vì tính mỗi lần, ta đọc giá trị đã được tính trước.

```mermaid
flowchart LR
    A[("Orders + OrderItems<br/>nguồn có thẩm quyền")] --> B{"Cách phục vụ màn hình"}
    B --> C["JOIN / GROUP BY<br/>tính khi đọc"]
    B --> D[("OrderSummary<br/>bảng projection")]
    B --> E[("Materialized view<br/>làm mới theo lịch")]
    B --> F[("Cache / Search index<br/>bản sao chuyên dụng")]
    D --> G["Danh sách đơn"]
    E --> G
    F --> G
    C --> G
```

Các lựa chọn tối ưu những vấn đề khác nhau:

| Lựa chọn | Đặc điểm | Hệ quả đáng chú ý |
|---|---|---|
| Truy vấn trên nguồn chuẩn hóa | Tính từ dữ liệu có thẩm quyền khi đọc | Ít bản sao phải đồng bộ; có thể tốn `JOIN`/`GROUP BY` |
| View SQL thông thường | Lưu **định nghĩa truy vấn**, không lưu kết quả | Thường vẫn phải tính khi chạy; không mặc nhiên nhanh hơn |
| Bảng tổng hợp cập nhật cùng transaction | Lưu sẵn kết quả và cập nhật đồng bộ | Đọc nhanh, ghi phức tạp và tăng chi phí |
| Materialized view | Lưu kết quả truy vấn tại lần làm mới | Nhanh khi đọc, có độ trễ đến kỳ refresh; chi phí refresh |
| Projection bất đồng bộ | Dữ liệu đọc được cập nhật qua event/CDC | Tách tải đọc/ghi, nhưng có lag, replay và vận hành đồng bộ |
| Cache | Lưu tạm kết quả/tài nguyên hot | Cần TTL, invalidation, bảo vệ cache stampede |
| Read replica | Sao chép dữ liệu nguồn qua replication | Không nhất thiết phi chuẩn hóa schema; vẫn có replica lag |

**Điểm phân biệt:** Read replica, cache và materialized view có thể phục vụ mục tiêu đọc nhưng không phải cùng một cơ chế hay cùng một hợp đồng nhất quán. Một chỉ mục trên cột cũng **không phải phi chuẩn hóa** dữ liệu nghiệp vụ — đó là cấu trúc truy cập vật lý, thường nên xem xét trước.

### 2.1. Dư thừa nào là dữ liệu nghiệp vụ, dư thừa nào là tối ưu đọc?

Giả sử `products.current_price_vnd = 300000` nhưng một dòng đơn lịch sử lưu `order_items.unit_price_vnd = 250000`. Hai giá trị khác nhau **không nhất thiết là dư thừa sai cần khử**, bởi:

- Giá hiện tại thuộc sản phẩm.
- Giá tại thời điểm mua thuộc một sự kiện giao dịch và phải giữ lịch sử.

Ngược lại, `orders.cached_subtotal_vnd` được tính **từ chính các dòng hàng hiện hành** là dữ liệu dẫn xuất. Nếu một dòng bị sửa, bản sao này phải cập nhật theo hợp đồng đã định.

Không trộn **snapshot lịch sử có ý nghĩa riêng** với **bản sao dẫn xuất của trạng thái hiện tại**. Hai loại có chính sách thay đổi khác nhau.

## 3. Bắt đầu bằng hợp đồng nhất quán, không bằng câu “muốn nhanh hơn”

**Nhất quán (consistency)** có nhiều tầng nghĩa. Trong bài này, cần phân biệt:

1. **Toàn vẹn ràng buộc trong database:** PK, FK, UNIQUE, CHECK và các bất biến do giao dịch bảo vệ.
2. **Tính nguyên tử giao dịch:** hoặc các thay đổi liên quan cùng được commit, hoặc cùng bị rollback.
3. **Độ mới của bản sao:** dữ liệu projection/cached có thể chậm so với nguồn bao lâu.
4. **Tính nhất quán quan sát:** người vừa sửa có cần thấy ngay kết quả sửa (**read-your-writes**) không.
5. **Ý nghĩa số liệu nghiệp vụ:** một tổng tiền là *dự tính*, *đã chốt*, *đã thu*, hay *đã hoàn tiền*.

Bốn tầng đầu có thể đúng kỹ thuật mà tầng thứ năm vẫn sai nếu người viết nhầm tổng tiền dòng hàng với khoản tiền thực sự đã được cổng thanh toán xác nhận.

### 3.1. Bảng phân loại yêu cầu theo trường hợp sử dụng

| Tình huống | Yêu cầu tối thiểu cần làm rõ | Lựa chọn thường hợp lý |
|---|---|---|
| Xác nhận giá trị phải thu trước khi gọi cổng thanh toán | Không dùng tổng tiền cũ so với các dòng/giá đã chốt; giữ bất biến trong transaction | Đọc nguồn đủ nhất quán hoặc projection cập nhật nguyên tử có kiểm chứng |
| Đặt giữ tồn kho | Không được bán vượt số lượng khả dụng ở các giao dịch đồng thời | Transaction/khóa/cập nhật có điều kiện trên nguồn quản lý tồn |
| Màn hình danh sách đơn của nhân viên | Có thể chấp nhận số dòng/tổng dự tính trễ trong một khoảng được công bố | Projection hoặc cache có đo lag |
| Khách vừa thêm sản phẩm vào giỏ rồi xem lại | Cần **read-your-writes** hoặc thông báo đang đồng bộ | Đọc nguồn cho chính phiên đó, đồng bộ hoặc cơ chế version |
| Báo cáo doanh số ngày hôm trước | Chốt múi giờ, định nghĩa doanh số và mốc dữ liệu hoàn tất | Job tổng hợp theo kỳ, watermark, đối soát |
| Kết toán tài chính/đối soát | Có đường đối chiếu số liệu nguồn, xử lý hoàn trả và sự kiện đến muộn | Dữ liệu có thẩm quyền + quy trình reconciliation; không phụ thuộc cache tiện lợi |

**Không có câu trả lời toàn cục** rằng “hệ thống cần strong consistency” hoặc “eventual consistency là đủ”. Cần đánh giá **từng nghiệp vụ, từng phép đọc và từng đường cập nhật**.

### 3.2. Ví dụ viết hợp đồng rõ ràng

Thay vì:

> “Order summary phải gần như real-time.”

Nên viết:

> “Màn hình danh sách đơn có thể hiển thị `items_subtotal_vnd` tối đa **5 giây cũ** trong điều kiện vận hành bình thường; p99 của thời gian từ lúc transaction nguồn commit đến khi projection áp dụng phải không quá **5 giây** trong mục tiêu vận hành đã thống nhất. Khi độ trễ vượt ngưỡng, giao diện đánh dấu ‘Đang cập nhật’ hoặc chuyển sang đọc nguồn. Bước xác nhận thanh toán **không đọc** projection bất đồng bộ làm căn cứ chốt số tiền.”

Con số **5 giây** là **ví dụ minh họa**, không phải tiêu chuẩn chung. Hợp đồng thật cần thảo luận với chủ sản phẩm, bộ phận thanh toán và người vận hành, gồm cả **hành vi khi hệ thống lỗi**.

### 3.3. Phân biệt tính nguyên tử và độ trễ

Một pipeline bất đồng bộ có thể xử lý sự kiện **đúng thứ tự và không trùng** nhưng vẫn chậm 20 giây. Ngược lại, một hệ thống hầu như cập nhật trong 10 ms nhưng có một lần ghi thất lạc vẫn không đảm bảo tính đúng.

Khi đánh giá bản sao, hỏi cả hai:

- **Có bỏ sót/trùng/đảo thứ tự hay tính sai giá trị không?**
- **Nếu kết quả đúng thì nó đang phản ánh dữ liệu ở thời điểm nào?**

Một chỉ số lag tốt không chứng minh pipeline không mất dữ liệu; một phép đối soát đúng hôm nay không bảo đảm những lần đọc trước đó luôn đủ mới.

## 4. Xác định nguồn có thẩm quyền và quyền được quyết định

Trong một hệ thống bán hàng, `orders` và `order_items` có thể là **nguồn có thẩm quyền** để tính tổng các dòng của đơn. `payment_transactions` là nguồn về các khoản đã được cổng thanh toán xử lý và xác nhận, theo quy tắc đối soát.

`order_summary` có thể là **read model** để xem nhanh:

```text
Nguồn giao dịch:
    Orders + OrderItems  --->  tổng tiền dòng hàng đúng theo snapshot
               |
               v
    OrderSummary (projection) --->  danh sách/biểu đồ nhanh
               |
               v
    Dashboard nội bộ
```

**Không nên để bản sao trở thành nguồn định nghĩa số tiền giao dịch một cách ngầm định.** Nếu có tranh chấp, hệ thống phải biết đối chiếu về bảng/sự kiện có thẩm quyền.

### 4.1. Quy tắc quyền ghi một chiều

Với một projection:

- Ghi các thay đổi nghiệp vụ vào **nguồn có thẩm quyền**.
- Projection được sinh/cập nhật **từ nguồn hoặc từ sự kiện đáng tin cậy về thay đổi nguồn**.
- Không cho nhiều dịch vụ đồng thời sửa độc lập cùng một tổng dẫn xuất nếu không có giao thức rõ ràng.
- Nếu phép tính thay đổi phiên bản, có quy trình build lại projection và đối soát.
- Mọi trường trong projection có **nguồn dữ liệu, công thức, đơn vị và độ mới** được xác định.

Bản sao chỉ nên được coi là dữ liệu tham khảo hoặc cache trừ khi thiết kế quy định rõ nó là một phần giao dịch bảo vệ cùng các bất biến.

## 5. Đo workload trước khi đề xuất phi chuẩn hóa

“Query chậm” là một kết luận quá thiếu thông tin. Cần biết **query nào**, **chạy trong tải nào**, **dữ liệu lớn bao nhiêu**, **người dùng chịu ảnh hưởng ra sao**.

### 5.1. Khảo sát đường đọc và ghi

Trong ứng dụng có thể có:

- Màn hình danh sách đơn chạy `50.000` lần mỗi giờ.
- Chi tiết đơn chạy `8.000` lần mỗi giờ.
- Sửa giỏ/đơn chạy `2.000` lần mỗi giờ.
- Báo cáo doanh thu chạy `40` lần mỗi giờ.
- Các callback thanh toán, cập nhật trạng thái, hoàn tiền chạy theo sự kiện.

Những số này **chỉ minh họa cách lập bảng tải**, không phải số đo của một ứng dụng thật.

| Truy vấn/tác vụ | Lần/giờ (ví dụ) | Tỷ lệ đọc/ghi | Mục tiêu liên quan |
|---|---:|---|---|
| Danh sách đơn | 50.000 | Đọc | p95 dưới 100 ms |
| Chi tiết đơn | 8.000 | Đọc | p95 dưới 150 ms |
| Thêm/sửa dòng | 2.000 | Ghi | Đúng transaction, p95 dưới 100 ms |
| Báo cáo cuối ngày | 40 | Đọc tổng hợp | Hoàn tất trước giờ chốt, số liệu đối soát |
| Callback thanh toán | Tùy sự kiện | Ghi | Idempotent, không ghi nhận tiền lặp |

Đừng chỉ nhìn tỷ lệ đọc/ghi **toàn hệ thống**: một truy vấn tần suất thấp nhưng rất nặng có thể gây nghẽn; một truy vấn tần suất cao nhưng đã được index tốt có thể không cần projection.

### 5.2. Các chỉ số cần thu thập

| Nhóm | Chỉ số | Câu hỏi |
|---|---|---|
| Độ trễ | p50, p95, p99 theo endpoint/query | Người dùng ở đuôi phân phối chậm đến đâu? |
| Throughput | requests/s, queries/s, giao dịch/s | Tải có được đáp ứng ở mức đã đặt? |
| Database | CPU, IOPS, buffer cache hit, bộ nhớ, disk temp, locks | Giới hạn tài nguyên nằm ở đâu? |
| Kế hoạch truy vấn | số hàng thực tế, số hàng ước lượng, `Buffers`, thời gian từng node | Có quét rộng, sort spill hay JOIN nhân bản không? |
| Ghi | p95 của transaction, WAL, contention, số index cập nhật | Read model làm ghi đắt hơn bao nhiêu? |
| Lưu trữ | dung lượng bảng/index, tốc độ tăng | Bản sao tốn bao nhiêu tài nguyên? |
| Tính mới | lag p95/p99, lag tối đa, backlog, offset/watermark | Dữ liệu đọc chậm sau commit bao lâu? |
| Tính đúng | số hàng sai lệch, số tiền lệch, số event chưa xử lý | Có thể tin projection đến mức nào? |
| Vận hành | thời gian backfill/khôi phục, lỗi job, số lần retry | Có thể bảo trì khi lỗi không? |

**p95/p99 không phải thời gian trung bình.** p99 = 400 ms nghĩa là khoảng 99% quan sát không chậm hơn mức đó trong tập mẫu đã xác định, chứ không chứng minh mọi request đều dưới 400 ms.

### 5.3. Đặt SLO cùng điều kiện đo

Ví dụ một mục tiêu kỹ thuật:

- Danh sách đơn: p95 không quá **100 ms** ở tải **300 request/s**.
- Giao dịch thêm/sửa dòng: p95 không quá **100 ms** ở tải **30 transaction/s**.
- Dữ liệu hiển thị: p99 lag không quá **5 giây**.
- Đối soát: không có sai lệch không giải thích được giữa tổng projection và nguồn trên tập kiểm tra sau khi queue đã được xử lý đến watermark.
- Hệ thống phục hồi được projection sau lỗi mà không làm dừng thao tác tạo đơn.

Đây là **bộ SLO giả định**, giúp so sánh phương án. Con số nào cũng cần **đơn vị, khoảng đo, điều kiện tải và cách xử lý trường hợp outage**.

## 6. Tìm nguyên nhân chậm trước khi thêm dữ liệu dư thừa

Phi chuẩn hóa chỉ là một phương án trong nhiều cách tối ưu. Trước khi đổi schema, hãy xem xét:

1. **Chỉ mục thiếu hoặc sai thứ tự cột.**
2. **Bộ lọc không chọn lọc**, quét quá nhiều đơn hoặc quá nhiều dòng hàng.
3. **N+1 queries**: ứng dụng gọi một truy vấn dòng cho từng đơn thay vì gom một truy vấn có nhóm.
4. **Truy vấn lấy quá nhiều cột** hoặc không phân trang.
5. **`JOIN` nhiều bảng con 1:N gây nhân hàng**, rồi `DISTINCT`/`GROUP BY` tốn thêm.
6. **Thống kê planner cũ**, độ chọn lọc dữ liệu theo tenant lệch, các điều kiện không dùng được index phù hợp.
7. **Khóa tranh chấp, I/O chậm, connection pool đầy**: đây có thể không phải vấn đề của chuẩn hóa.
8. **Công thức báo cáo chưa định nghĩa rõ**, dẫn tới tính thừa dữ liệu không cần thiết.

### 6.1. PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)`

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    o.order_id,
    o.order_code,
    COALESCE(SUM(oi.quantity * oi.unit_price_vnd), 0)
        AS items_subtotal_vnd
FROM orders AS o
LEFT JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.customer_id = 1001
GROUP BY o.order_id, o.order_code
ORDER BY o.order_id DESC
LIMIT 20;
```

Đây là **truy vấn phân tích mẫu**, giả định bảng nguồn đã được tạo ở phần 8. `EXPLAIN ANALYZE` thực thi truy vấn, đo kế hoạch thật và đưa ra độ trễ thực nghiệm. Trên môi trường production phải cân nhắc tải và tác động, đặc biệt với câu lệnh thay đổi dữ liệu.

Khi đọc plan, xem:

- `actual rows` so với `estimated rows` ở các node lớn.
- `Seq Scan` có hợp lý với kích thước/tính chọn lọc không.
- `Nested Loop` lặp nhiều lần có làm tổng thời gian tăng không.
- `HashAggregate`, `Sort` có dùng bộ nhớ/đổ ra đĩa hay không.
- `shared hit/read` trong `BUFFERS`, I/O thực tế và lượng dữ liệu đã quét.
- Thời gian lập kế hoạch, thời gian thực thi và trường hợp một lần chạy bị warm cache làm kết quả quá lạc quan.

**Không mặc định `Seq Scan` luôn xấu hoặc `Index Scan` luôn tốt.** Với bảng nhỏ hoặc cần phần lớn số hàng, quét tuần tự có thể là lựa chọn tốt của planner.

### 6.2. Tối ưu phương án chuẩn hóa trước

Một chỉ mục có thể hữu ích nếu thường tìm đơn theo khách và thời gian:

```sql
CREATE INDEX idx_orders_customer_placed
ON orders (customer_id, placed_at DESC, order_id DESC);
```

Với bảng `order_items` có `PRIMARY KEY(order_id, line_no)`, chỉ mục khóa chính đã bắt đầu bằng `order_id` nên có thể hỗ trợ lấy dòng theo đơn. Không tự tạo chỉ mục trùng chức năng mà chưa đánh giá.

Các thay đổi ít rủi ro khác: chỉ lấy 20 đơn mới nhất **trước** khi tổng hợp dòng, dùng truy vấn batch đúng hạt dữ liệu, sửa `JOIN` nhân bản, điều chỉnh phân trang, tăng khả năng lọc, cập nhật thống kê khi phù hợp.

**Chỉ khi các phương án đơn giản không đạt SLO mới nên xem thêm bản sao dẫn xuất**, hoặc khi có nhu cầu đọc đặc biệt rõ như full-text/search hay tổng hợp đa chiều quy mô lớn.

## 7. Ví dụ nguồn chuẩn hóa để đo và đối chiếu

Trong database học tập mới, tạo lược đồ tối giản để tính **tổng tiền các dòng của đơn**:

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_code TEXT NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id),
    order_status TEXT NOT NULL
        CHECK (order_status IN ('draft', 'confirmed', 'cancelled')),
    placed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    source_version BIGINT NOT NULL DEFAULT 1
        CHECK (source_version >= 1)
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_code TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(14,0) NOT NULL
        CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

**Nguồn có thẩm quyền** của `items_subtotal_vnd` là công thức:

\[
\text{items\_subtotal\_vnd}(o)
=\sum_{\text{item belongs to }o}
\text{quantity}\times\text{unit\_price\_vnd}
\]

Tổng này **không đồng nghĩa khoản tiền đã thu**: nó chưa tính phí vận chuyển, chiết khấu cấp đơn, thuế, số tiền hoàn và trạng thái thanh toán. Cần định nghĩa từng chỉ số riêng nếu xây dashboard tài chính.

### 7.1. Dữ liệu mẫu

```sql
INSERT INTO customers(customer_code, display_name)
VALUES ('C001', 'Lan'), ('C002', 'Minh');

INSERT INTO orders(order_code, customer_id, order_status)
SELECT v.order_code, c.customer_id, v.order_status
FROM (VALUES
    ('O101', 'C001', 'confirmed'),
    ('O102', 'C001', 'draft'),
    ('O103', 'C002', 'confirmed')
) AS v(order_code, customer_code, order_status)
JOIN customers AS c ON c.customer_code = v.customer_code;

INSERT INTO order_items
    (order_id, line_no, product_code, quantity, unit_price_vnd)
SELECT
    o.order_id,
    v.line_no,
    v.product_code,
    v.quantity,
    v.unit_price_vnd
FROM (VALUES
    ('O101', 1, 'P001', 1, 450000::NUMERIC),
    ('O101', 2, 'P002', 2, 250000::NUMERIC),
    ('O102', 1, 'P003', 1, 150000::NUMERIC)
) AS v(order_code, line_no, product_code, quantity, unit_price_vnd)
JOIN orders AS o ON o.order_code = v.order_code;
```

Kết quả nguồn:

| Đơn | Trạng thái | Số dòng | Tổng tiền dòng |
|---|---|---:|---:|
| O101 | confirmed | 2 | 950000 VND |
| O102 | draft | 1 | 150000 VND |
| O103 | confirmed | 0 | 0 VND |

`O103` là ví dụ minh họa để thử tình huống **đơn không có dòng**. Trong nghiệp vụ thực, nếu `confirmed` bắt buộc có ít nhất một dòng, dữ liệu này sẽ không hợp lệ và phải có quy trình/ràng buộc khác để từ chối. Bài tập trung vào **đo tính đúng của phép tổng hợp**, không khẳng định mô hình trạng thái đơn ở đây đã hoàn chỉnh.

### 7.2. Truy vấn nguồn chuẩn hóa

```sql
SELECT
    o.order_id,
    o.order_code,
    o.source_version,
    COUNT(oi.line_no) AS line_count,
    COALESCE(
        SUM(oi.quantity * oi.unit_price_vnd), 0
    ) AS items_subtotal_vnd
FROM orders AS o
LEFT JOIN order_items AS oi ON oi.order_id = o.order_id
GROUP BY o.order_id, o.order_code, o.source_version
ORDER BY o.order_code;
```

Lưu ý hai điều:

- `COUNT(oi.line_no)` trả về **0** cho đơn không có dòng; `COUNT(*)` sau `LEFT JOIN` có thể trả **1** vì vẫn có hàng nối với các cột con `NULL`.
- `COALESCE(SUM(...), 0)` là công thức cho **tổng của tập dòng đã biết** trong bài, không phải phép thay thế bừa mọi giá trị tiền không biết thành 0.

`source_version` được dùng để quản lý các bản cập nhật. **Schema không tự tăng version khi sửa `order_items`.** Mọi đường ghi có thể ảnh hưởng projection phải tăng version đúng cách trong cùng transaction, hoặc có cơ chế phát hiện thay đổi đáng tin cậy khác. Đây là một điều kiện rất quan trọng nếu quyết định triển khai mô hình bất đồng bộ ở phần sau.

## 8. Phương án A: đọc trực tiếp nguồn và tối ưu SQL

Phương án đầu tiên không cần tạo bảng tổng hợp:

```sql
SELECT
    o.order_id,
    o.order_code,
    o.order_status,
    o.placed_at,
    COUNT(oi.line_no) AS line_count,
    COALESCE(
        SUM(oi.quantity * oi.unit_price_vnd), 0
    ) AS items_subtotal_vnd
FROM orders AS o
LEFT JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.customer_id = $1
GROUP BY
    o.order_id, o.order_code,
    o.order_status, o.placed_at
ORDER BY o.placed_at DESC, o.order_id DESC
LIMIT 20;
```

`$1` là tham số bind từ driver ứng dụng. Đây là truy vấn minh họa, chưa mặc định là tối ưu cho mọi quy mô. Nếu một khách có hàng triệu đơn, cách viết `GROUP BY` trên toàn bộ tập đơn của khách rồi `LIMIT` có thể tính quá nhiều nhóm trước khi chọn 20 nhóm cuối.

Một lựa chọn khác **lấy 20 đơn trước**, sau đó mới tính tổng cho 20 đơn:

```sql
WITH recent_orders AS MATERIALIZED (
    SELECT
        order_id, order_code, order_status, placed_at
    FROM orders
    WHERE customer_id = $1
    ORDER BY placed_at DESC, order_id DESC
    LIMIT 20
)
SELECT
    o.order_id, o.order_code, o.order_status, o.placed_at,
    COUNT(oi.line_no) AS line_count,
    COALESCE(
        SUM(oi.quantity * oi.unit_price_vnd), 0
    ) AS items_subtotal_vnd
FROM recent_orders AS o
LEFT JOIN order_items AS oi ON oi.order_id = o.order_id
GROUP BY
    o.order_id, o.order_code,
    o.order_status, o.placed_at
ORDER BY o.placed_at DESC, o.order_id DESC;
```

Từ khóa `MATERIALIZED` trong CTE ở đây là **hướng dẫn thực thi CTE của PostgreSQL**, không có nghĩa đã tạo materialized view lưu vĩnh viễn. Cú pháp này hỗ trợ PostgreSQL hiện đại và cần xem kế hoạch thực tế để xác định lợi ích.

**Bài học đo đạc:** Đừng so sánh bản tổng hợp mới với **một câu SQL gốc chưa được tối ưu** rồi kết luận phi chuẩn hóa thắng. Đường cơ sở phải là phương án chuẩn hóa đã được cải thiện hợp lý.

## 9. Phương án B: materialized view làm mới theo lịch

Nếu dashboard cho phép trễ, PostgreSQL có thể lưu kết quả truy vấn trong **materialized view**.

### 9.1. Tạo materialized view

```sql
CREATE MATERIALIZED VIEW order_summary_mv AS
SELECT
    o.order_id,
    o.order_code,
    o.customer_id,
    o.order_status,
    o.source_version,
    COUNT(oi.line_no) AS line_count,
    COALESCE(
        SUM(oi.quantity * oi.unit_price_vnd), 0
    ) AS items_subtotal_vnd
FROM orders AS o
LEFT JOIN order_items AS oi ON oi.order_id = o.order_id
GROUP BY
    o.order_id, o.order_code,
    o.customer_id, o.order_status, o.source_version;

CREATE UNIQUE INDEX uq_order_summary_mv_order
ON order_summary_mv(order_id);

CREATE INDEX idx_order_summary_mv_customer
ON order_summary_mv(customer_id, order_id DESC);
```

Đọc:

```sql
SELECT
    order_code, line_count, items_subtotal_vnd
FROM order_summary_mv
WHERE customer_id = $1
ORDER BY order_id DESC
LIMIT 20;
```

Kết quả đọc dựa trên **lần làm mới cuối cùng**, không tự động thay đổi ngay sau khi `order_items` được sửa.

### 9.2. Làm mới và yêu cầu phiên bản

```sql
REFRESH MATERIALIZED VIEW CONCURRENTLY order_summary_mv;
```

Trong PostgreSQL, `CONCURRENTLY` đòi hỏi materialized view đã được populate và có **ít nhất một unique index phù hợp, dùng các cột thông thường, bao phủ mọi hàng**; chỉ mục unique có biểu thức/điều kiện không đáp ứng yêu cầu này. Ở ví dụ, `uq_order_summary_mv_order` được tạo để phục vụ điều kiện đó.

Cần nhớ:

- Một materialized view **không phải cache tự tăng từng dòng** theo mọi `INSERT/UPDATE/DELETE`. `REFRESH` làm mới dữ liệu theo truy vấn định nghĩa và có chi phí phụ thuộc tập dữ liệu.
- `CONCURRENTLY` giúp các truy vấn đọc không bị chặn theo cách của refresh thông thường, nhưng **không có nghĩa refresh không tốn CPU/I/O, không cần khóa hay không có giới hạn**.
- Mỗi lần chỉ có một lần refresh concurrent trên cùng materialized view; phải lập kế hoạch lịch chạy, lỗi, nguồn và độ trễ.
- Nếu muốn refresh mỗi vài giây trên tập hàng rất lớn, chi phí có thể quá cao; projection cập nhật tăng dần có thể phù hợp hơn.
- Không đưa `REFRESH MATERIALIZED VIEW CONCURRENTLY` vào một transaction ứng dụng đang giữ khóa dữ liệu nghiệp vụ mà không hiểu giới hạn thực thi của phiên bản DBMS và tác động vận hành.

### 9.3. Khi nào materialized view có ích?

- Báo cáo định kỳ, bảng thống kê nhóm hoặc dashboard không yêu cầu tức thời.
- Công thức tổng hợp ổn định, nguồn đủ nhỏ hoặc có tài nguyên cho refresh.
- Độ trễ giữa hai lần refresh phù hợp với hợp đồng.
- Có quyền lên lịch, theo dõi thời gian refresh và cảnh báo khi job lỗi.

Nếu SLO là “mọi lần sửa dòng đơn phải hiển thị trong 100 ms”, refresh toàn bộ theo lịch thường **không phải** phương án ưu tiên.

## 10. Phương án C: bảng projection cập nhật cùng transaction

Nếu màn hình cần tổng dẫn xuất luôn đồng bộ với từng thay đổi nguồn **ngay sau commit**, có thể duy trì một bảng tổng hợp trong **cùng transaction**.

```sql
CREATE TABLE order_summary_sync (
    order_id BIGINT PRIMARY KEY
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    line_count INTEGER NOT NULL DEFAULT 0
        CHECK (line_count >= 0),
    items_subtotal_vnd NUMERIC(18,0) NOT NULL DEFAULT 0
        CHECK (items_subtotal_vnd >= 0),
    source_version BIGINT NOT NULL CHECK (source_version >= 1),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

**Đây chỉ là lược đồ projection**, chưa tự đồng bộ. Cần đảm bảo **mọi thao tác làm thay đổi các dòng đơn** đều cập nhật projection trong cùng transaction, hoặc dùng trigger/procedure có kiểm soát.

### 10.1. Một thao tác thêm dòng và cập nhật projection nguyên tử

Giả định ứng dụng đã tạo sẵn một hàng `order_summary_sync` cho đơn với `line_count=0` và `items_subtotal_vnd=0`, cùng version nguồn. Khi thêm dòng mới:

```sql
BEGIN;

-- Đảm bảo transaction cập nhật cùng đơn theo đúng thứ tự khóa.
UPDATE orders
SET source_version = source_version + 1
WHERE order_id = $1;

INSERT INTO order_items
    (order_id, line_no, product_code, quantity, unit_price_vnd)
VALUES ($1, $2, $3, $4, $5);

UPDATE order_summary_sync
SET line_count = line_count + 1,
    items_subtotal_vnd =
        items_subtotal_vnd + $4 * $5,
    source_version = (
        SELECT source_version FROM orders WHERE order_id = $1
    ),
    updated_at = now()
WHERE order_id = $1;

-- Kiểm tra UPDATE projection ảnh hưởng đúng một hàng.
-- Nếu không có projection hoặc bất kỳ câu lệnh nào lỗi, ROLLBACK.
COMMIT;
```

Ví dụ dùng tham số driver `$1..$5`, không phải file SQL tự chạy độc lập khi chưa bind. Một hệ thống thật cần **quy trình khởi tạo projection đồng bộ khi tạo đơn** và đóng gói toàn bộ đường ghi trong API/procedure để không bỏ sót thao tác.

**Tại sao phải cẩn thận?**

- `INSERT` dòng thành công nhưng `UPDATE` tổng thất bại: transaction cần rollback cả hai.
- Nếu ai đó ghi `order_items` trực tiếp mà không cập nhật summary: nguồn và bản sao lệch.
- Sửa `quantity`, đổi `unit_price`, xóa dòng, chuyển đơn sang trạng thái khác phải có logic tính lại hoặc delta tương ứng.
- Nếu có đồng thời hai transaction sửa cùng đơn, cần chiến lược khóa rõ ràng; ví dụ cập nhật hàng `orders` đầu tiên giúp serialize các thay đổi **khi mọi writer tuân thủ cùng quy ước**.
- Nếu ghi lại cùng request do timeout mà thiếu idempotency, tổng có thể cộng hai lần ngay cả khi từng transaction nguyên tử.
- Nếu các dòng có thể được hoàn/giảm giá, không được tự suy rằng subtotal chỉ tăng.

**Ghi đồng bộ mua độ mới bằng chi phí ghi và tăng liên kết giữa các đường cập nhật.** Nếu nhiều hàng dòng cùng cập nhật một tổng trên một đơn nóng, hàng summary có thể trở thành điểm tranh chấp.

### 10.2. Dùng trigger hay service code?

| Cách duy trì | Ưu điểm | Rủi ro |
|---|---|---|
| Service dùng transaction thống nhất | Logic nghiệp vụ rõ ở một nơi, dễ đi cùng event/outbox | Bất kỳ writer nào vượt service có thể làm lệch tổng |
| Stored procedure | Có thể giới hạn quyền ghi bảng và gom thao tác | Cần quy trình triển khai/versioning SQL |
| Trigger trên `order_items` | Bao phủ nhiều đường ghi tại DB, nguyên tử trong cùng transaction | Tăng chi phí ẩn khi ghi; xử lý batch/UPDATE/DELETE, recursion, khóa và kiểm thử khó hơn |
| Job tính lại toàn bảng | Đơn giản để kiểm tra/sửa lệch | Không cung cấp nhất quán tức thời nếu chỉ chạy định kỳ |

Đừng chỉ thêm trigger `AFTER INSERT` rồi kết luận đã đồng bộ: **`UPDATE quantity`, `UPDATE order_id`, `DELETE`, đổi đơn vị giá, thao tác bulk import và rollback** đều cần chính sách và kiểm thử đầy đủ.

## 11. Phương án D: projection bất đồng bộ, outbox và CDC

Một hệ thống có lượng đọc lớn có thể tách **đường giao dịch** và **đường đọc**. Sau khi thay đổi `orders/order_items` được commit, một cơ chế gửi thay đổi sang worker cập nhật `order_summary_async`.

```mermaid
flowchart LR
    A["API ghi đơn"] --> B[("PostgreSQL nguồn<br/>Orders + Items")]
    B --> C[("Outbox cùng transaction<br/>hoặc CDC từ WAL")]
    C --> D["Message broker / worker"]
    D --> E[("OrderSummaryAsync<br/>projection")]
    E --> F["API danh sách / dashboard"]
    D --> G["Retry / dead-letter<br/>monitoring"]
    B --> H["Đối soát nguồn"]
    E --> H
```

Luồng này cho phép projection có schema/index được tối ưu cho truy vấn riêng. Đổi lại, bản sao có **lag** và toàn bộ cơ chế đồng bộ trở thành một phần của sản phẩm cần vận hành.

### 11.1. Bẫy dual write

Đừng mặc định thiết kế sau là an toàn:

```text
1. COMMIT sửa đơn vào database A.
2. Gửi message lên broker B.
```

Nếu tiến trình bị chết sau bước 1 nhưng trước bước 2, DB đã thay đổi nhưng **message có thể mất**. Đảo thứ tự gửi trước commit cũng nguy hiểm: người tiêu thụ có thể thấy sự kiện của một giao dịch cuối cùng bị rollback.

**Transactional outbox** là một phương án: ghi bản ghi thay đổi nghiệp vụ và hàng `outbox` **trong cùng transaction** ở một database, sau đó có worker phát outbox ra broker. Một hướng khác là CDC từ transaction log/WAL với cơ chế theo dõi offset và xử lý lỗi. Không có giải pháp nào tự loại bỏ nhu cầu idempotency, ordering, retry và đối soát.

### 11.2. Ví dụ bảng outbox

```sql
CREATE TABLE order_outbox (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    source_version BIGINT NOT NULL CHECK (source_version >= 1),
    event_type TEXT NOT NULL
        CHECK (event_type IN ('order_changed')),
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ,
    UNIQUE (order_id, source_version)
);
```

Một lần thay đổi nguồn có thể tăng `source_version` và thêm một event:

```sql
BEGIN;

-- Các thay đổi order_items/đơn được thực hiện
-- bên trong cùng transaction, trước hoặc sau lệnh sau
-- theo giao thức khóa đã thiết kế.

UPDATE orders
SET source_version = source_version + 1
WHERE order_id = $1
RETURNING order_id, source_version;

-- Service lấy version vừa RETURNING rồi ghi outbox,
-- vẫn trong cùng transaction.
INSERT INTO order_outbox (order_id, source_version, event_type)
VALUES ($1, $2, 'order_changed');

COMMIT;
```

`$2` ở đây là version đã nhận từ `UPDATE ... RETURNING`, không phải số đoán từ trước. Ví dụ minh họa cách phối hợp lệnh qua driver, không phải một script tự chạy khi không có tham số.

**Điều kiện vận hành:** mọi đường làm thay đổi subtotal phải tăng version và tạo outbox trong cùng transaction; worker phải phát event đáng tin cậy và lưu tiến độ sau khi broker xác nhận. Việc đánh dấu `published_at` chỉ phản ánh một bước phát, **không chứng minh người tiêu thụ đã cập nhật projection**.

### 11.3. Event có thể đến lặp hoặc không theo thứ tự

Một broker/worker có thể áp dụng chính sách **at-least-once**: event được gửi lại nếu chưa có xác nhận chắc chắn. Một event có thể được xử lý nhiều lần. Nếu chỉ có phép cộng `subtotal = subtotal + delta` mà không chống trùng, bản sao có thể sai.

Ví dụ event nguồn version 3 và version 4 có thể tới theo thứ tự **4 rồi 3** nếu hệ thống không bảo đảm ordering phù hợp. Nếu áp dụng lại snapshot version 3 sau version 4, projection bị lùi.

Một chiến lược là **projection lưu version đã xử lý** và chỉ chấp nhận snapshot nguồn mới hơn:

```sql
CREATE TABLE order_summary_async (
    order_id BIGINT PRIMARY KEY,
    line_count INTEGER NOT NULL CHECK (line_count >= 0),
    items_subtotal_vnd NUMERIC(18,0) NOT NULL
        CHECK (items_subtotal_vnd >= 0),
    source_version BIGINT NOT NULL CHECK (source_version >= 1),
    refreshed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Nếu worker tạo được **một snapshot nhất quán** gồm `order_id`, `line_count`, `items_subtotal_vnd`, `source_version`, có thể upsert như sau:

```sql
INSERT INTO order_summary_async (
    order_id, line_count, items_subtotal_vnd, source_version, refreshed_at
)
VALUES ($1, $2, $3, $4, now())
ON CONFLICT (order_id) DO UPDATE
SET line_count = EXCLUDED.line_count,
    items_subtotal_vnd = EXCLUDED.items_subtotal_vnd,
    source_version = EXCLUDED.source_version,
    refreshed_at = EXCLUDED.refreshed_at
WHERE order_summary_async.source_version < EXCLUDED.source_version;
```

Vì bản ghi version cũ **không ghi đè** được version mới, cách này hữu ích với event đến đảo thứ tự hoặc replay. Tuy nhiên:

- **Không áp dụng cho một delta tăng/giảm đơn lẻ một cách mù quáng** nếu thiếu kiểm soát trùng/order. Ở ví dụ, event khiến worker **tính lại snapshot đầy đủ** hoặc chứa snapshot đúng phiên bản.
- `source_version` phải tăng ở **mọi thay đổi có tác động tới giá trị projection**, không được bỏ sót đường cập nhật.
- Nếu đọc `version=5` và các dòng hàng không cùng snapshot nhất quán, số liệu version 5 có thể không đúng. Nên tính trong một snapshot SQL/transaction phù hợp và hiểu mức cô lập sử dụng.
- Version mới hơn không chứng minh công thức tính đúng. Cần đối soát định kỳ.
- Nếu snapshot được tính lại từ nguồn sau khi nhận event version 3 nhưng nguồn đã lên version 5, worker phải ghi **version của snapshot nó thực sự đọc được**, không gán giả version 3 vào dữ liệu của version 5.

### 11.4. Đường đọc cần có chính sách khi dữ liệu cũ

Một số lựa chọn:

- Cho phép hiển thị dữ liệu gần đúng kèm nhãn “cập nhật lúc ...”.
- Khi vừa sửa, đọc lại nguồn của chính người dùng đến khi projection bắt kịp.
- Nếu projection chậm quá ngưỡng, tạm trả kết quả từ nguồn chính cho những truy vấn quan trọng.
- Với dashboard, hiển thị watermark “Dữ liệu đến 10:05:00” và giải thích báo cáo có thể có dữ liệu đến muộn.
- Với bước chốt tiền/tồn kho, **không dùng** projection async nếu chưa có giao thức đảm bảo mạnh tương đương.

**Đọc từ projection là một sản phẩm với hợp đồng nhất quán riêng**, không phải một thay thế vô hình cho nguồn.

## 12. Đo độ mới: thời gian commit, thời gian áp dụng, watermark

Đừng chỉ đo “worker chạy nhanh”. Một thước đo có ích là:

\[
\text{lag của một thay đổi}
= t_{\text{projection áp dụng}}
- t_{\text{source commit}}
\]

Trong thực tế cần chọn **đồng hồ, cách ghi nhận thời điểm commit và độ lệch giữa máy**; log ở hai dịch vụ có thể dùng đồng hồ khác nhau. Nếu có cơ chế **watermark/offset** đáng tin cậy, có thể đo khoảng cách tiến độ hoặc độ tuổi của thay đổi cuối cùng đã được áp dụng.

### 12.1. Các metric khác nhau

- **Delivery lag:** từ commit nguồn đến khi event được broker nhận.
- **Processing lag:** từ broker đến khi worker xử lý xong.
- **End-to-end visibility lag:** từ commit nguồn đến khi bản sao đã được ghi và người đọc có thể thấy.
- **Backlog:** số event hoặc độ trễ của offset chưa xử lý.
- **Max observed lag:** giá trị lớn nhất trong cửa sổ; dễ bị ảnh hưởng outlier nhưng quan trọng cho cảnh báo.
- **Stale-read ratio:** tỷ lệ lần đọc projection không theo kịp nguồn ở tiêu chí đã định.

**p99 lag ≤ 5 s** không đảm bảo **100% bản ghi** được cập nhật trong 5 giây. Nếu nghiệp vụ đặt giới hạn cứng, phải định nghĩa hành vi fallback và theo dõi trường hợp vượt hạn.

### 12.2. Cần giám sát độ đúng độc lập với độ mới

Bản sao có thể **đã bắt kịp version** nhưng vẫn sai do bug trong hàm tính hoặc event thiếu nội dung. Đối soát cần so sánh giá trị dẫn xuất từ nguồn với projection, trên các đơn có version phù hợp hoặc ở một checkpoint nhất quán.

Đối với tiền, một sai lệch nhỏ không mặc định được chấp nhận. Nếu tổng là `NUMERIC` chính xác theo đơn vị VND, mục tiêu thường là **khớp tuyệt đối** theo công thức và phạm vi đã định. Đối với dữ liệu đo đạc dùng floating-point, quy tắc sai số có thể khác.

## 13. Đối soát để biết projection có đúng không

Giả sử bảng `order_summary_async` đã được nạp một số dòng. Có thể tính lại dữ liệu nguồn để phát hiện sai lệch:

```sql
WITH canonical AS (
    SELECT
        o.order_id,
        o.source_version,
        COUNT(oi.line_no)::INTEGER AS line_count,
        COALESCE(
            SUM(oi.quantity * oi.unit_price_vnd), 0
        ) AS items_subtotal_vnd
    FROM orders AS o
    LEFT JOIN order_items AS oi ON oi.order_id = o.order_id
    GROUP BY o.order_id, o.source_version
)
SELECT
    c.order_id,
    c.source_version AS source_version_now,
    p.source_version AS projection_version,
    c.line_count AS source_lines,
    p.line_count AS projected_lines,
    c.items_subtotal_vnd AS source_subtotal,
    p.items_subtotal_vnd AS projected_subtotal
FROM canonical AS c
LEFT JOIN order_summary_async AS p
    ON p.order_id = c.order_id
WHERE p.order_id IS NULL
   OR c.source_version IS DISTINCT FROM p.source_version
   OR c.line_count IS DISTINCT FROM p.line_count
   OR c.items_subtotal_vnd IS DISTINCT FROM p.items_subtotal_vnd
ORDER BY c.order_id;
```

Đây là **truy vấn kiểm toán minh họa**:

- Projection thiếu hàng sẽ được phát hiện.
- Version khác nhau có thể do **lag hợp lệ**, chưa nhất thiết là bug.
- Giá trị khác nhau khi version bằng nhau là dấu hiệu mạnh cho việc tính sai hoặc mất đồng bộ.
- Nếu transaction khác đang ghi trong lúc quét, cần cân nhắc snapshot/mức cô lập và watermark để tránh cảnh báo giả.
- Với bảng hàng chục triệu đơn, không nên chạy full scan nặng liên tục trên production; có thể đối soát theo partition, khoảng ID, mẫu đại diện, hoặc chạy trên bản sao được thiết kế phù hợp.

### 13.1. “Lag bình thường” khác “sai lệch lâu dài”

Nếu nguồn ở version 8 và projection ở version 7 trong 300 ms sau commit, điều này có thể phù hợp với hợp đồng 5 giây. Nếu sau 10 phút vẫn là version 7 thì **không phù hợp**, dù số tiền trùng tình cờ.

Một báo cáo reconciliation nên phân loại ít nhất:

1. **Missing:** chưa có hàng projection.
2. **Stale:** version projection nhỏ hơn nguồn, nằm trong/ngoài ngưỡng.
3. **Value mismatch at same version:** số liệu không khớp dù version tương ứng.
4. **Orphan/unexpected:** projection có hàng nhưng nguồn không còn (nếu có chính sách xóa).
5. **Unverifiable:** dữ liệu/phiên bản cũ không đủ để đối soát tự động.

### 13.2. Backfill và sửa lệch

Một projection nên có khả năng **xóa và dựng lại từ nguồn** hoặc sửa bằng quy trình backfill an toàn, tùy yêu cầu vận hành. Khi backfill đang chạy, event mới vẫn có thể đến; version/offset giúp tránh việc dữ liệu backfill cũ **ghi đè** cập nhật mới.

Đừng dùng lệnh `TRUNCATE projection; INSERT SELECT ...` ngay trên hệ thống đang phục vụ đọc mà không có kế hoạch: trong khoảng trống, người dùng có thể thấy thiếu dữ liệu. Có thể dùng bảng staging, chuyển đổi theo phiên bản hoặc backfill từng vùng rồi chuyển đường đọc có kiểm soát.

## 14. Thiết kế thí nghiệm công bằng: baseline, candidate, workload

Để kết luận phi chuẩn hóa có ích, cần so sánh trên **cùng workload, dữ liệu và điều kiện**.

### 14.1. Ba cấu hình nên đo

- **A — Baseline chuẩn hóa:** SQL hiện tại, chỉ mục hiện tại.
- **B — Chuẩn hóa đã tối ưu:** sửa phân trang, giảm `JOIN` dư, chỉ mục phù hợp, batch query, cập nhật thống kê.
- **C — Phi chuẩn hóa:** projection/materialized view/cache được chọn; bao gồm **chi phí tạo và duy trì**.

Nếu chỉ so A với C, khả năng cao đã bỏ qua phương án B **ít rủi ro hơn**.

### 14.2. Giữ điều kiện thử nghiệm nhất quán

| Biến cần kiểm soát | Vì sao |
|---|---|
| Dung lượng dữ liệu | Query trên 1000 đơn khác rất xa 10 triệu đơn |
| Phân phối số dòng mỗi đơn | Một số đơn cực lớn có thể chi phối p99 |
| Tỷ lệ truy vấn theo khách/tenant | Tenant lớn có độ chọn lọc và cardinality khác |
| Tỷ lệ đọc/ghi và burst | Projection có thể làm chậm ghi khi nhiều cập nhật |
| Máy, CPU, RAM, storage, connection pool | Tránh so kết quả từ hai môi trường khác nhau |
| Trạng thái cache nóng/lạnh | Warm cache dễ che vấn đề I/O |
| Kịch bản cập nhật/xóa/hoàn tiền | Chỉ đo đọc sẽ bỏ qua chi phí nhất quán |
| Cửa sổ đo và số quan sát | p99 trên vài chục request không đáng tin |
| Kế hoạch truy vấn và số hàng thực tế | Xác minh cải thiện đến từ nguyên nhân nào |
| Chỉ số lag/sai lệch | Phương án “nhanh” nhưng dùng dữ liệu cũ không tương đương |

Đừng ép máy tải đến mức hệ thống đã bão hòa hoàn toàn rồi dùng mọi kết quả p99 để kết luận phương án nào tốt cho giờ bình thường. Cần đo **cả tải thường và tải đỉnh**, và quan sát ngưỡng bắt đầu suy giảm.

### 14.3. Lấy số liệu ở đâu?

Trong PostgreSQL, có thể dùng:

- `EXPLAIN (ANALYZE, BUFFERS)` để phân tích từng truy vấn đại diện.
- `pg_stat_statements` (khi được cấu hình/bật) để xem tần suất, tổng thời gian và hành vi các câu SQL thường gặp.
- Các view thống kê PostgreSQL và hệ giám sát về CPU, I/O, checkpoint, locks, cache, WAL.
- Tracing/metrics ở API để đo **end-to-end latency**, bao gồm mạng, ứng dụng, pool, serializer.
- Metrics của broker/worker cho backlog và thời gian từ commit tới projection.
- Truy vấn đối soát để đo chất lượng dữ liệu.

Một lần `EXPLAIN ANALYZE` nhanh không thay thế đo **p95/p99 của endpoint** dưới tải; một lần test API nhanh không giải thích được query planner. Hai góc nhìn bổ sung cho nhau.

## 15. Bộ số liệu ví dụ: có nên chọn bảng tổng hợp?

Giả sử nhóm đã kiểm tra workload trên tập **12 triệu đơn**, **45 triệu dòng hàng** và tải thử **300 lượt xem danh sách/s**, **30 lần sửa dòng/s**. Họ đặt mục tiêu:

- Đọc danh sách: p95 ≤ **100 ms**.
- Ghi thêm/sửa dòng: p95 ≤ **100 ms**.
- Nếu projection bất đồng bộ: p99 lag ≤ **5 s**.
- Không có sai lệch giá trị không giải thích được sau đối soát tại cùng version.

**Bảng bên dưới là số liệu GIẢ ĐỊNH dành cho bài học, không phải kết quả benchmark thật.**

| Chỉ tiêu | A: SQL ban đầu | B: SQL + index + phân trang | C: Projection async |
|---|---:|---:|---:|
| p50 danh sách | 90 ms | 42 ms | 24 ms |
| p95 danh sách | 230 ms | 112 ms | 58 ms |
| p99 danh sách | 510 ms | 260 ms | 145 ms |
| p95 sửa dòng | 38 ms | 43 ms | 48 ms |
| CPU DB nguồn tại tải đỉnh | 77% | 65% | 55% |
| Dung lượng thêm cho projection | 0 | 0* | +18 GB |
| p99 visibility lag | 0† | 0† | 3,2 s |
| Chi phí vận hành thêm | Thấp | Thấp–trung bình | Worker, broker, reconciliation |
| p95 đọc đạt 100 ms? | Không | Không | Có |
| p95 ghi đạt 100 ms? | Có | Có | Có |
| p99 lag đạt 5 s? | Không áp dụng | Không áp dụng | Có trong phép thử |

*Ghi chú:* Phương án B có thể cần **dung lượng chỉ mục bổ sung**; ô “0” ở đây chỉ nói không có bảng projection riêng, không nói tổng storage không tăng. Ký hiệu † biểu thị đọc trực tiếp nguồn trong cùng database không có **độ trễ đồng bộ projection**; vẫn phải xét transaction isolation, thời điểm quan sát và replica nếu có.

### 15.1. Cách đọc số liệu

- A chưa đạt mục tiêu đọc.
- B cải thiện đáng kể mà không thêm pipeline bất đồng bộ, nhưng p95 = 112 ms **vẫn vượt** ngưỡng 100 ms.
- C đạt p95 = 58 ms, ghi vẫn dưới 100 ms, lag p99 trong thử nghiệm dưới 5 s.
- C cần thêm 18 GB lưu trữ, worker, outbox/CDC, dashboard theo dõi lag, khả năng replay và chi phí khôi phục.

Nếu **màn hình chỉ để xem nhanh và chấp nhận bản sao trễ**, C có thể là ứng viên hợp lý. Nếu **tổng tiền được dùng để quyết định gọi cổng thanh toán** thì việc C nhanh hơn **không đủ**, bởi hợp đồng nhất quán của thao tác đó có thể cấm dữ liệu trễ. Có thể dùng **C cho màn hình** nhưng **B/nguồn** cho bước thanh toán.

### 15.2. Không biến một benchmark thành chân lý vĩnh viễn

Các số liệu còn cần:

- Số lần chạy, độ phân tán giữa các lần và giá trị p99 khi tải cao.
- Kiểm tra lag khi consumer chậm hoặc broker tạm ngưng.
- Test backfill 12 triệu đơn mất bao lâu.
- Test một tenant có số dòng vượt xa trung bình.
- Test ghi đồng thời, sửa/xóa đơn và sự kiện hoàn tiền.
- Test chi phí vận hành của +18 GB, số lần retry và thời gian phục hồi.
- Theo dõi kết quả sau triển khai để phát hiện workload thay đổi.

**Một thiết kế tối ưu dựa trên dữ liệu hôm nay cần có kế hoạch đánh giá lại khi dữ liệu và workload đổi.**

## 16. Quyết định theo hai cổng: tính đúng trước, hiệu năng sau

Thay vì cộng điểm chủ quan, có thể chia quy trình quyết định thành **hai cổng bắt buộc**.

### Cổng 1 — Tính đúng và vận hành

Phương án chỉ được xem xét tiếp nếu:

1. Nguồn có thẩm quyền và công thức tính được định nghĩa.
2. Đã xác định mọi đường ghi có thể làm bản sao thay đổi.
3. Có hợp đồng nhất quán cho từng trường hợp dùng dữ liệu.
4. Có phương án xử lý lag, mất kết nối, event trùng/đảo thứ tự.
5. Có phép đối soát và đường rebuild/rollback.
6. Có kiểm thử giao dịch, xóa/sửa, dữ liệu đến trễ và các trạng thái biên.
7. Hệ thống đáp ứng yêu cầu bảo mật, quyền truy cập và lưu trữ dữ liệu.
8. Chi phí vận hành bổ sung có chủ sở hữu rõ ràng.

**Nếu không đạt Cổng 1, không chọn chỉ vì p95 đọc thấp.**

### Cổng 2 — Lợi ích đo được

Khi tính đúng có thể được bảo đảm theo hợp đồng, đánh giá:

- Phương án chuẩn hóa đã tối ưu có đạt SLO không?
- Projection cải thiện p95/p99 và tải đỉnh bao nhiêu?
- Chi phí ghi, WAL, storage, backup, backfill tăng bao nhiêu?
- Số người dùng/tác vụ nào thực sự hưởng lợi?
- Có thể giảm số lần query, dùng phân trang/index mà không cần bản sao?
- Thay đổi có làm tăng thời gian xử lý sự cố hoặc khó rollback không?

Một quyết định hợp lý có thể là:

- **Giữ chuẩn hóa:** khi truy vấn đã đạt SLO hoặc phép đọc cần độ đúng tức thời.
- **Thêm chỉ mục/tối ưu SQL:** khi cải thiện đủ, ít rủi ro.
- **Thêm bảng đồng bộ:** khi cần đọc nhanh và có thể bảo vệ việc cập nhật trong transaction với chi phí ghi chấp nhận được.
- **Thêm projection async/materialized view:** khi dữ liệu đọc được phép trễ có kiểm soát và workload đủ lớn để bù chi phí đồng bộ.

## 17. Những bẫy trong hệ thống thật

### 17.1. Ghi hai nơi không nguyên tử

Ứng dụng cập nhật `orders` rồi gửi sang cache/search; nếu bước thứ hai thất bại, dữ liệu lệch. Dùng outbox/CDC hoặc cơ chế nhất quán đáng tin cậy phù hợp, không cho rằng hai lệnh thành công “thường xuyên” nghĩa là an toàn.

### 17.2. Một thay đổi nguồn ảnh hưởng nhiều projection

Sửa tên khách hàng có thể ảnh hưởng mọi đơn nếu bảng `order_summary` giữ tên **hiện tại**. Một tên đổi có thể đòi cập nhật hàng nghìn/hàng triệu projection. Nếu đơn cần **tên người nhận tại thời điểm mua**, đó là snapshot lịch sử và không nên bị sửa theo tên mới.

Hãy phân biệt `customer_name_current` (bản sao hiện tại, cần invalidation) với `recipient_name_at_purchase` (dữ liệu lịch sử gốc theo thời điểm). Tránh dùng cùng một cột cho hai nghĩa.

### 17.3. Chi phí ghi lớn hơn lợi ích đọc

Một bảng tổng hợp theo ngày có thể bị nhiều giao dịch cùng cập nhật một hàng “doanh thu hôm nay” và gây lock contention. Từ chỗ đọc nhanh, hệ thống có thể làm chậm mọi giao dịch bán hàng. Cân nhắc tổng hợp theo shard/partition/đợt hoặc async, nhưng phải xem lại hợp đồng nhất quán.

### 17.4. Event được phát nhưng projection chưa áp dụng

Outbox `published_at` khác trạng thái consumer đã áp dụng event. Cần giám sát cả bước **phát**, **nhận**, **xử lý** và **đối soát**, không lấy một cột published làm bằng chứng end-to-end.

### 17.5. Sai lệch do công thức, không phải do độ trễ

Nếu một service tính tổng `quantity × unit_price`, service khác cộng phí vận chuyển, service khác trừ giảm giá, các bảng đều “được cập nhật nhanh” nhưng dùng **công thức khác nhau** sẽ cho số khác. Đặt tên chỉ số, đơn vị, rounding và phiên bản công thức rõ ràng.

### 17.6. Bỏ qua hoàn tiền, điều chỉnh và dữ liệu đến muộn

Một phép cộng delta chỉ chạy khi `INSERT` dòng hàng mà bỏ `UPDATE/DELETE`, hoàn tiền hoặc đơn hủy sẽ gây lệch lâu dài. Mọi loại sự kiện có tác động tới metric đều cần bản đồ ảnh hưởng rõ ràng.

### 17.7. Cache không có đường miss/fallback

Khi cache hết hạn hoặc worker down, API có thể không biết phải đọc nguồn hay trả “đang cập nhật”. Mỗi bản sao cần chính sách **cache miss, stale value, timeout, retry và circuit breaker** phù hợp.

### 17.8. Không phân biệt dữ liệu thật với dữ liệu thử nghiệm

Khi xây dashboard, đừng nhập các con số giả định trong bài làm benchmark production. Phải có dấu thời gian, môi trường, phiên bản code/schema, cấu hình phần cứng và phương pháp đo trước khi đưa ra quyết định.

## 18. Kế hoạch triển khai an toàn theo giai đoạn

Một lộ trình triển khai projection async có thể là:

```mermaid
flowchart TD
    A["Đo baseline và chốt SLO"] --> B["Thiết kế nguồn + hợp đồng dữ liệu"]
    B --> C["Tạo projection và bộ đối soát"]
    C --> D["Backfill có checkpoint"]
    D --> E["Dual read / shadow comparison<br/>không dùng để quyết định nghiệp vụ"]
    E --> F{"Đúng + đủ nhanh + lag đạt mục tiêu?"}
    F -->|Không| G["Sửa công thức/đồng bộ, hoặc rollback"]
    G --> E
    F -->|Có| H["Canary đọc cho nhóm nhỏ"]
    H --> I["Mở rộng dần và giám sát"]
```

### 18.1. Trước triển khai

- Chốt nguồn có thẩm quyền, ý nghĩa từng cột và định nghĩa chỉ số.
- Đặt SLO đọc/ghi và giới hạn lag của từng nghiệp vụ.
- Xây query baseline và đối soát trên dữ liệu có quy mô.
- Mô tả tất cả đường cập nhật `INSERT/UPDATE/DELETE`, hoàn tiền, trạng thái đơn, sự kiện đến muộn.
- Thiết lập cảnh báo consumer backlog, event lỗi và mismatch.
- Chuẩn bị rollback đường đọc về nguồn.

### 18.2. Shadow read

Cho ứng dụng **đọc cả nguồn và projection nhưng chỉ trả kết quả từ nguồn** trong một giai đoạn. So sánh có xét version/watermark:

- Nếu projection cũ hợp lệ theo hợp đồng, đánh dấu là **stale hợp lệ**, không hiểu ngay là bug.
- Nếu hai bên cùng version mà giá trị khác, cần điều tra.
- Đo thêm chi phí của việc dual read, không để shadow gây áp lực quá mức lên nguồn.

### 18.3. Canary và mở rộng

- Chỉ chuyển một tỷ lệ nhỏ người dùng/tenant sang đọc projection.
- Giám sát p95/p99, error rate, lag, CPU/I/O, số lần fallback và sai lệch.
- Nếu metric vượt giới hạn, **chuyển lại đường đọc về nguồn** theo kế hoạch.
- Chỉ khi số liệu ổn định mới mở rộng phạm vi; không xóa ngay các đường đọc cũ cần cho kiểm chứng.

### 18.4. Rollback phải là hành động vận hành thật

Một feature flag “tắt projection” có ích nếu nguồn vẫn phục vụ được tải sau khi bật lại. Cần thử **khả năng chịu tải fallback**, vì khi mọi người cùng quay về nguồn có thể tạo đột biến.

Rollback không nhất thiết là **xóa bảng projection**, đặc biệt khi nó cần cho điều tra hay có dữ liệu đối soát. Nên tách **quay về đường đọc đúng** khỏi **dọn dẹp tài nguyên** theo kế hoạch.

## 19. Ví dụ quyết định theo tình huống

### Tình huống A — Danh sách đơn chậm, thanh toán phải đúng ngay

- Danh sách đơn hiển thị 20 đơn gần nhất, tổng tiền dự tính.
- Thanh toán yêu cầu giá trị đúng với dữ liệu đã chốt trong transaction.
- SQL chuẩn hóa đã tối ưu vẫn vượt mục tiêu p95.

**Phương án:** Có thể tạo projection async cho **danh sách**, nhưng tại bước **thanh toán** dùng dữ liệu có thẩm quyền hoặc tổng được bảo vệ nguyên tử. Hai đường đọc có hợp đồng khác nhau.

### Tình huống B — Báo cáo ngày hôm trước chỉ chạy một lần

- Báo cáo cần số liệu hoàn chỉnh vào 07:00.
- Dữ liệu có thể đến muộn hoặc hoàn tiền sau kỳ chốt.
- Lượng dữ liệu lớn nhưng chỉ đọc sau batch.

**Phương án:** Có thể dùng bảng tổng hợp theo ngày hoặc materialized view theo lịch, với **watermark, phiên bản số liệu, múi giờ, định nghĩa doanh thu và quy trình điều chỉnh kỳ cũ**. Không cần làm mọi event cập nhật dashboard trong vài mili giây nếu nghiệp vụ không đòi.

### Tình huống C — Hệ thống nhỏ, một nghìn đơn

- Danh sách đơn p95 18 ms.
- Ghi đơn p95 14 ms.
- Chưa có vấn đề tải, index vừa đủ.

**Phương án:** Giữ nguồn chuẩn hóa. Thêm worker, bảng cache và event pipeline lúc này có thể tạo rủi ro và chi phí mà chưa mang lợi ích đo được.

### Tình huống D — Ứng dụng cần tìm kiếm văn bản toàn phần

- Cần tìm tên sản phẩm, ghi chú và thuộc tính tự do bằng ranking.
- DB giao dịch không được tối ưu cho cách truy vấn đó.
- Kết quả search cho phép độ trễ cập nhật được công bố.

**Phương án:** Có thể dùng search index riêng. Đây là một bản sao chuyên dụng cho **mục tiêu truy vấn khác**, không phải lời tuyên bố rằng toàn bộ dữ liệu transactional nên được phi chuẩn hóa thành search document.

### Tình huống E — Muốn hiển thị số tồn kho “đã sẵn sàng bán”

- Cần chặn overselling trong trạng thái đặt giữ hàng.
- Cache tồn kho nhanh nhưng cập nhật chậm.

**Phương án:** Đừng dùng số cache trễ làm điểm quyết định cuối để giữ/bán tồn kho. Sử dụng nguồn/quy trình giao dịch phù hợp để cấp phát, còn cache có thể phục vụ hiển thị ước lượng với nhãn rõ ràng nếu sản phẩm cho phép.

## 20. Bài tập áp dụng có đáp án

### Bài 1 — Có nên thêm bảng summary?

Một cửa hàng có 20.000 đơn, truy vấn danh sách sau khi thêm chỉ mục đạt p95 30 ms; SLO là 100 ms. Có nên xây pipeline projection async ngay để “kiến trúc hiện đại hơn” không?

**Đáp án:** Chưa có lý do đo được. Giữ mô hình chuẩn hóa, theo dõi workload và chỉ tạo projection khi có nhu cầu nhất quán/hiệu năng cụ thể đủ lớn so với chi phí.

### Bài 2 — Nhất quán theo từng nghiệp vụ

Hai chức năng dùng `items_subtotal_vnd`: danh sách đơn cho nhân viên chấp nhận trễ 5 giây, xác nhận số tiền phải thanh toán thì không. Cùng dùng một projection async cho cả hai có an toàn không?

**Đáp án:** Không. Projection async có thể phù hợp cho danh sách, nhưng bước chốt tiền cần đọc dữ liệu nguồn hoặc cơ chế được bảo vệ trong giao dịch tương ứng.

### Bài 3 — Ảnh chụp lịch sử và bản sao hiện tại

`order_items.unit_price_vnd` là giá đã mua, `products.current_price_vnd` là giá đang bán. Hai cột cùng chứa số tiền có phải “dư thừa sai” nên xóa một không?

**Đáp án:** Không. Hai cột biểu diễn **hai thời điểm/ngữ nghĩa** khác nhau. Đơn lịch sử cần giữ giá đã chốt.

### Bài 4 — Chọn số liệu đo

Nhóm phát triển nói: “Query từ 200 ms còn 80 ms”. Cần hỏi thêm gì trước khi phê duyệt denormalization?

**Đáp án:** p95/p99 hay một lần chạy? Cùng dữ liệu và tải không? Có đã tối ưu chỉ mục? Chi phí ghi, storage, lag, sai lệch, độ phục hồi ra sao? Có đạt SLO nghiệp vụ không?

### Bài 5 — Đếm con sau `LEFT JOIN`

Một đơn không có dòng. Vì sao `COUNT(*)` sau `LEFT JOIN order_items` có thể bằng 1, còn `COUNT(oi.line_no)` bằng 0?

**Đáp án:** `LEFT JOIN` giữ một hàng đại diện đơn với phần con `NULL`. `COUNT(*)` đếm hàng đó, còn `COUNT(oi.line_no)` chỉ đếm giá trị dòng thật không `NULL`.

### Bài 6 — Bẫy dual write

Dịch vụ commit thay đổi `orders` rồi chết trước khi gửi message. Hậu quả và một hướng khắc phục?

**Đáp án:** Projection có thể không biết thay đổi và bị stale mãi. Dùng transactional outbox cùng transaction, hoặc CDC đáng tin cậy có quản lý offset, retry và đối soát.

### Bài 7 — Event đến sai thứ tự

Projection đang ở version 9, sau đó nhận snapshot version 8. Có được ghi đè không?

**Đáp án:** Không. Khi dùng snapshot có version tăng đơn điệu, `UPSERT` nên chỉ áp dụng version mới hơn. Vẫn cần bảo đảm version gắn với snapshot nguồn nhất quán.

### Bài 8 — Idempotency

Worker nhận lại event “subtotal +100000” hai lần. Nếu áp dụng phép cộng hai lần, điều gì xảy ra?

**Đáp án:** Tổng bị cộng thừa 100000. Cần dedupe theo event ID cùng transaction, hoặc thiết kế cập nhật bằng snapshot/version có điều kiện thay vì cộng delta tùy tiện.

### Bài 9 — Cái gì được tính là chấp nhận được?

Một projection có p95 đọc 40 ms nhưng p99 lag 12 giây, trong khi SLO lag 5 giây. Có đạt điều kiện triển khai theo giả định không?

**Đáp án:** Không. Độ trễ đọc đáp ứng nhưng hợp đồng độ mới không đạt. Cần tối ưu pipeline, fallback, hoặc sửa lại kiến trúc/SLO bằng quyết định nghiệp vụ chính thức.

### Bài 10 — So sánh baseline công bằng

Phương án A là SQL chưa index với p95 300 ms; C là bảng summary p95 50 ms. Có thể kết luận denormalization là giải pháp tối ưu không?

**Đáp án:** Chưa. Cần đo thêm B — SQL chuẩn hóa đã tối ưu hợp lý với index, phân trang và sửa N+1; đồng thời đo chi phí ghi và độ mới của C.

### Bài 11 — Sai lệch khi cùng version

Canonical có version 12, subtotal 950000; projection cũng version 12 nhưng subtotal 900000. Đây có chỉ là lag hợp lệ không?

**Đáp án:** Không thể giải thích bằng **chênh version** vì cùng version. Đây là dấu hiệu công thức/đồng bộ/backfill sai hoặc một đường ghi quên tăng version. Cần kiểm tra trên snapshot nhất quán và sửa nguồn gây lỗi.

### Bài 12 — Tổng hợp hai quan hệ 1:N

Một đơn có 3 dòng hàng và 2 lần thử thanh toán. Nếu JOIN cả hai bảng con trước khi SUM tiền dòng, có nguy cơ gì?

**Đáp án:** Tạo 3 × 2 = 6 hàng; số tiền dòng bị nhân đôi. Nên tổng hợp `order_items` theo `order_id` trước rồi nối bảng thanh toán hoặc dùng truy vấn tránh nhân hàng.

### Bài 13 — Materialized view

Materialized view vừa được refresh lúc 10:00; lúc 10:01 có đơn mới. Truy vấn view lúc 10:02 có mặc nhiên thấy đơn mới không?

**Đáp án:** Không. Materialized view chỉ phản ánh kết quả của lần refresh gần nhất, trừ khi đã được refresh lại thành công.

### Bài 14 — Khi rollback

Canary bật projection cho 5% lượt xem nhưng consumer lag tăng đột biến và hàng cache sai với cùng version. Việc đầu tiên về đường đọc là gì?

**Đáp án:** Theo runbook, chuyển các trường hợp bị ảnh hưởng về đường đọc nguồn an toàn/fallback, đánh dấu dữ liệu stale hoặc tạm ngưng chức năng cần projection; đồng thời điều tra và đối soát. Không xóa tùy tiện dữ liệu phục vụ chẩn đoán.

### Bài 15 — Dữ liệu lớn và chi phí

Đọc nhanh hơn 40 ms, nhưng tạo bảng dẫn xuất thêm 500 GB, write p95 vượt SLO và backfill mất nhiều ngày. Có nên chọn chỉ dựa vào tốc độ đọc không?

**Đáp án:** Không. Phải cân nhắc mục tiêu người dùng, khả năng ghi, lưu trữ, backup/rebuild, chi phí vận hành và hợp đồng nhất quán. Một cải thiện đọc có thể không đáng để đánh đổi.

## 21. Checklist đánh giá thiết kế trước khi quyết định

Trước khi phê duyệt phi chuẩn hóa, hãy kiểm tra:

1. **Trường nào là dữ liệu gốc, trường nào là dẫn xuất?** Ai là chủ sở hữu công thức?
2. **Bản sao phục vụ tác vụ nào?** Danh sách, chi tiết, tìm kiếm, dashboard hay quyết định giao dịch?
3. **Tác vụ đó chấp nhận độ trễ bao lâu?** Có cần read-your-writes hoặc nhất quán ngay sau commit không?
4. **Đã có đường đọc nguồn khi projection sai/chậm không?**
5. **Đã đo baseline chuẩn hóa và phương án chuẩn hóa tối ưu chưa?**
6. **Có SLO cụ thể với p95/p99, throughput, tải và cửa sổ đo không?**
7. **Đã đo cả chi phí ghi, CPU, I/O, storage, lock và WAL chưa?**
8. **Có kế hoạch cập nhật cho mọi INSERT, UPDATE, DELETE và trạng thái biên chưa?**
9. **Bản sao cập nhật đồng bộ hay bất đồng bộ?** Mô hình lỗi và rollback là gì?
10. **Nếu async, event có thể trùng/đảo thứ tự không?** Dedupe, version, checkpoint và retry thế nào?
11. **Có truy vấn đối soát theo source version/watermark không?** Ai xử lý mismatch?
12. **Có thể rebuild projection từ nguồn không?** Backfill xử lý event mới đồng thời ra sao?
13. **Báo cáo có định nghĩa đúng đơn vị, thời gian, trạng thái, hoàn tiền và tỷ giá chưa?**
14. **Đã thử shadow read, canary và rollback trong tải gần thực tế chưa?**
15. **Có chủ sở hữu dashboard/alert, runbook và chi phí vận hành dài hạn không?**
16. **Đã kiểm tra quyền truy cập, dữ liệu cá nhân, lưu giữ và xóa bản sao chưa?**
17. **Nếu workload thay đổi, tiêu chí nào khiến nhóm xem xét lại quyết định?**

## 22. Ghi nhớ cốt lõi

**Phi chuẩn hóa là một lựa chọn tối ưu có chủ đích, không phải mặc định khi thấy `JOIN`.** Một bảng tổng hợp, materialized view, cache hoặc projection có thể giảm chi phí đọc, nhưng sẽ tạo ra câu hỏi mới: dữ liệu nào là nguồn có thẩm quyền, bản sao mới đến đâu, ai cập nhật, sai lệch được phát hiện thế nào và xử lý khi lỗi ra sao?

Khi đánh giá một thiết kế, hãy đi theo thứ tự:

1. **Định nghĩa tính đúng và nhất quán** cho từng thao tác nghiệp vụ.
2. **Đo** thời gian, tải, truy vấn và chi phí của mô hình chuẩn hóa trước.
3. **Tối ưu cách đọc hiện có** bằng SQL, index, phân trang và cấu trúc truy vấn hợp lý.
4. **Chỉ thêm dữ liệu dư thừa** khi lợi ích đo được vượt rủi ro/chi phí và có cơ chế đồng bộ đáng tin.
5. **Kiểm chứng lại** bằng đối soát, benchmark công bằng, canary và theo dõi thực tế sau triển khai.

Trong **DATABASE_FUNDAMENTALS**, đây là cách nối kiến thức về **chuẩn hóa, khóa/ràng buộc, SQL, transaction, truy cập đồng thời, chỉ mục, hệ quản trị quan hệ/phi quan hệ và vận hành kho dữ liệu** thành một quyết định kiến trúc có thể giải thích và kiểm chứng: **đúng trước, nhanh có số liệu, và đủ sức vận hành khi sự cố xảy ra**.
