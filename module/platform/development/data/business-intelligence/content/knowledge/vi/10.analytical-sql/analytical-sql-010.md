# Đọc kế hoạch thực thi và tối ưu truy vấn phục vụ BI

Trong **Business Intelligence (BI)**, một truy vấn SQL có thể trả về đúng kết quả nhưng quá chậm để chạy trước cuộc họp, làm mới dashboard hoặc phục vụ nhiều người dùng đồng thời. Ngược lại, một truy vấn chạy rất nhanh nhưng **đếm trùng đơn hàng, nhân số tiền khi JOIN hoặc bỏ sót dữ liệu** cũng không đáp ứng mục tiêu kinh doanh. Tối ưu SQL phục vụ BI vì thế phải bảo đảm đồng thời ba yếu tố: **đúng nghiệp vụ, đủ nhanh và vận hành ổn định**.

Bài thuộc chương **SQL phân tích** trong module **BUSINESS_INTELLIGENCE**: xây dựng báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, mô hình dữ liệu, kiểm tra số liệu và làm mới báo cáo bằng Excel, Power BI, Tableau hoặc Looker. Trọng tâm là cách đọc **kế hoạch thực thi (execution plan)** để tìm nguyên nhân tốn tài nguyên, lựa chọn cải tiến hợp lý và chứng minh cải tiến không làm sai KPI. Các bảng dữ liệu, kế hoạch và thời gian mô tả trong bài là **ví dụ giả định**, không phải benchmark của hệ thống cụ thể.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **câu SQL**, **kế hoạch ước lượng** và **kế hoạch thực thi thực tế**; nhận diện những giới hạn khi đo trên môi trường đang sử dụng.
2. Đọc các nút thường gặp: **scan, filter, join, aggregate, sort, materialize**, cùng estimated rows, actual rows, loops, thời gian, bộ nhớ, đĩa và I/O.
3. Phát hiện các nguyên nhân hiệu năng kém như **đọc quá nhiều dữ liệu, sai ước lượng cardinality, JOIN nhân dòng, sort/hash spill, thiếu partition pruning**.
4. Viết lại truy vấn BI theo **grain và bộ lọc thời gian đúng**, xử lý nhiều dòng hoàn tiền trước khi nối, bảo toàn KPI.
5. Chọn giữa **đổi cấu trúc SQL, index, partition, thống kê, bảng tổng hợp và mô hình BI** theo đặc điểm hệ quản trị và tải làm việc.
6. Thiết kế thử nghiệm trước/sau có kiểm tra **kết quả số liệu, thời gian, tài nguyên, độ ổn định và tác động vận hành**.

## 1. Kế hoạch thực thi là gì và vì sao cần đọc?

SQL mô tả **kết quả mong muốn**, còn bộ tối ưu của hệ quản trị cơ sở dữ liệu (*optimizer*) quyết định **cách lấy và xử lý dữ liệu**. Cùng một truy vấn có thể được thực hiện bằng quét toàn bảng, dùng index, JOIN theo vòng lặp, JOIN băm hoặc xử lý theo lô ở kho dữ liệu cột.

Ví dụ yêu cầu nghiệp vụ:

> Hiển thị số đơn đã thanh toán và giá trị tiền sau hoàn theo **ngày thanh toán × kênh** cho hai ngày đã khóa, có thể lọc kênh trong dashboard.

Có ít nhất ba câu hỏi cần trả lời trước khi bấm “tối ưu”:

- **Đúng số chưa?** Mỗi đơn được đếm một lần? Mỗi khoản hoàn gắn đúng đơn? Dữ liệu đến mốc chốt nào?
- **Chậm ở đâu?** Đọc nhiều partition, khớp nhiều bản ghi, đổ dữ liệu ra đĩa khi nhóm/sắp xếp hay thời gian chờ trên mạng?
- **Tối ưu cho tải nào?** Một báo cáo mỗi sáng, dashboard tương tác dưới nhiều bộ lọc hay nhiều lịch làm mới chạy đồng thời?

Không nên tối ưu một câu SQL đang cho kết quả sai. **Bước 0 của tối ưu BI là xác nhận grain, định nghĩa KPI và nguồn đối soát.**

### 1.1. Các loại kế hoạch

| Khái niệm | Thông tin cho biết | Giới hạn |
|---|---|---|
| **Kế hoạch ước lượng** (*estimated plan*) | Optimizer dự định dùng scan, join, sort nào; chi phí và số dòng dự đoán | Không phải đo thực tế; phụ thuộc thống kê và giả định |
| **Kế hoạch thực tế** (*actual plan*) | Nút đã chạy, số dòng, lần lặp, thời gian và các chỉ báo tài nguyên được ghi nhận | Việc đo có thể phát sinh chi phí; số liệu thay đổi theo cache/tải và hệ quản trị |
| **Hồ sơ thực thi / query profile** | Thời gian chờ, bytes scanned, shuffle, spill, slot/worker hoặc stage | Tên chỉ số và cách tính khác nhau theo nền tảng |
| **Nhật ký truy vấn BI** | Thời gian tổng từ lúc người dùng mở báo cáo đến khi hiển thị | Bao gồm mạng, mô hình dữ liệu, cache, kết xuất và công cụ BI; không chỉ SQL |

Đối với **PostgreSQL**, lệnh EXPLAIN thường trình bày kế hoạch dự kiến; EXPLAIN ANALYZE thực thi và bổ sung đo đạc. Với SQL Server có **estimated/actual execution plan**; các kho phân tích đám mây có giao diện query profile riêng. **Không thể áp dụng một định dạng kế hoạch hoặc một chỉ số chi phí duy nhất cho mọi hệ thống.**

### 1.2. Đừng coi “cost” là số mili giây

Trong kế hoạch PostgreSQL, **cost** là đại lượng nội bộ để optimizer so sánh các phương án, **không phải** thời gian thực tế, tiền hạ tầng hay số byte đọc. Hai kế hoạch có cost 500 và 900 không có nghĩa thời gian là 500 ms và 900 ms.

Tương tự, **estimated rows** là số dòng dự đoán; **actual rows** được ghi nhận khi có instrument thực thi. Nếu hai giá trị lệch nhiều, lựa chọn JOIN hoặc cấp phát bộ nhớ có thể bị ảnh hưởng. Tuy nhiên cần xem **đúng phạm vi nút, loops và tính song song** khi so; không áp dụng một tỷ lệ cố định cho mọi plan.

## 2. Đọc kế hoạch thực thi theo thứ tự

### 2.1. Cấu trúc cây

Kế hoạch thường là một **cây thao tác**: nút con đọc và tạo dòng cho nút cha; dữ liệu được xử lý từ phía **lá** lên kết quả cuối. Ví dụ minh họa về một query tổng hợp:

~~~text
Aggregate / Group By
  └─ Join
       ├─ Filter → Scan fact_order
       └─ Aggregate by order_id
            └─ Filter → Scan fact_refund
~~~

Đây là sơ đồ logic **giản lược**, không phải đầu ra nguyên văn của PostgreSQL hay một kho dữ liệu cụ thể. Một engine có thể sắp xếp lại bước, đẩy filter xuống, chọn thuật toán khác hoặc chạy nhiều nhánh song song.

### 2.2. Sáu câu hỏi khi quan sát plan

1. **Nguồn lớn nhất bị quét ở đâu?** Bao nhiêu partition, hàng, byte? Bộ lọc ngày có được áp dụng sớm không?
2. **Ước lượng có khớp thực tế?** Một nút dự đoán ít dòng nhưng trả rất nhiều dòng?
3. **JOIN làm thay đổi số dòng thế nào?** Quan hệ 1:1, 1:N hay N:M? Có thể đang nhân bản thước đo?
4. **Bước nào tốn tài nguyên?** Sort, hash build, aggregate, shuffle hoặc I/O? Có spill ra đĩa?
5. **Tác vụ nào lặp lại nhiều lần?** Nested loop quét lại cùng nguồn hay correlated subquery thực thi quá nhiều lần?
6. **Bước nào thật sự ảnh hưởng tới SLA báo cáo?** Thời gian query, refresh semantic/extract hay hiển thị?

Trong plan có **thời gian**, tránh mặc định nút có giá trị cao nhất là nút nên sửa trước: thời gian của nút cha có thể **bao gồm thời gian nút con**, và cách ghi nhận theo engine khác nhau. Nên xem quan hệ cây và chỉ số tài nguyên, không cộng cơ học tất cả thời gian trên từng dòng.

### 2.3. Một ví dụ minh họa về ước lượng và thực tế

~~~text
HashAggregate (estimated rows=20, actual rows=24, loops=1)
  Hash Join (estimated rows=1,000, actual rows=90,000, loops=1)
    Seq Scan fact_order (estimated rows=1,000, actual rows=90,000, loops=1)
      Filter: paid_date within report period
    Hash
      Seq Scan dim_channel (actual rows=6, loops=1)
~~~

**Đây là ký pháp mô phỏng**, không phải plan thực tế hoặc lời khẳng định một engine sẽ chọn đúng cấu trúc này. Một điểm đáng điều tra: nút scan đơn hàng dự đoán **1.000 dòng** nhưng thực tế có **90.000 dòng**. Có thể do thống kê cũ, phân phối ngày lệch, tương quan giữa cột hoặc điều kiện lựa chọn không được ước lượng tốt. Nhìn một chênh lệch chưa đủ kết luận; cần kiểm tra phân phối dữ liệu và tham số truy vấn.

## 3. Nhận diện các toán tử phổ biến

| Toán tử | Hoạt động | Khi có thể tốt | Khi cần điều tra |
|---|---|---|---|
| **Sequential/Table Scan** | Đọc bảng hoặc phần lớn bảng | Bảng nhỏ, lọc không chọn lọc, kho dữ liệu cột quét theo lô | Lọc ngày hẹp nhưng quét toàn lịch sử do thiếu pruning/index |
| **Index Seek/Scan** | Truy nhập qua cấu trúc index | Điều kiện chọn lọc và dữ liệu phù hợp | Nhiều lần đọc ngẫu nhiên, index không phủ cột, lookup quá nhiều |
| **Nested Loop Join** | Với mỗi dòng đầu vào, tìm dòng khớp phía sau | Phía ngoài ít dòng, phía trong có index phù hợp | Phía ngoài lớn và phía trong bị quét lặp |
| **Hash Join** | Băm một phía rồi dò phía còn lại | JOIN tương đương trên tập lớn, có bộ nhớ phù hợp | Hash table quá lớn, spill, skew theo khóa |
| **Merge Join** | Nối hai luồng đã sắp xếp theo khóa | Đầu vào đã có thứ tự hoặc cần kết quả có thứ tự | Chi phí sort lớn hoặc sai kiểu dữ liệu khóa |
| **Hash/Stream Aggregate** | Gom nhóm, COUNT, SUM, AVG… | Grain và số nhóm phù hợp, phép tính có thể đẩy xuống | Quá nhiều nhóm, mất bộ nhớ hoặc cộng sai do JOIN |
| **Sort/Top-N** | Sắp xếp dữ liệu | Cần ORDER BY hoặc window function | Sort trên tập lớn, spill, sort không cần cho KPI |
| **Materialize/Spool** | Lưu trung gian để dùng lại hoặc cho các nút sau | Kết quả nhỏ được tái sử dụng hiệu quả | Ghi/đọc trung gian lớn, dữ liệu bị tính thừa |
| **Exchange/Shuffle** | Chuyển dữ liệu giữa worker/partition | Phân tán dữ liệu giúp chạy song song | Truyền lượng lớn dữ liệu, lệch tải giữa worker |

**Không có toán tử luôn tốt hoặc luôn xấu.** Một full scan trong kho dữ liệu cột có partition pruning có thể tối ưu hơn index seek trên hàng triệu bản ghi. Một nested loop trên 5 dòng là bình thường; nested loop trên hàng triệu dòng phía ngoài có thể gây vấn đề nếu phía trong không có đường truy cập hiệu quả.

### 3.1. Các chỉ số nên đọc bên cạnh tên toán tử

| Chỉ số | Cách diễn giải |
|---|---|
| **Estimated rows / Actual rows** | So dự đoán và số dòng đã xử lý tại nút; sai khác lớn có thể ảnh hưởng chiến lược |
| **Loops / Executions** | Một nút chạy bao nhiêu lần; với actual rows theo vòng lặp cần hiểu đơn vị engine |
| **Actual time / duration** | Thời gian đo ở nút hoặc stage; có thể chịu tác động cache/tải |
| **Buffers / logical reads / physical reads** | Đọc từ cache và lưu trữ, tùy engine |
| **Bytes/partitions scanned** | Đặc biệt hữu ích cho warehouse cột và hệ thống tính phí theo dữ liệu quét |
| **Memory grant / peak memory** | Bộ nhớ dành cho hoặc đã sử dụng trong hash/sort |
| **Disk spill / temp bytes** | Dữ liệu trung gian tràn bộ nhớ phải ghi đĩa |
| **Rows removed by filter** | Số dòng bị loại sau khi đọc; là tín hiệu về khả năng đẩy filter xuống |
| **Workers / parallelism / shuffle** | Độ phân tán; skew có thể làm một worker chậm hơn các worker khác |

Chỉ số “Rows Removed by Filter” lớn **không tự động là lỗi**: nó có thể là hệ quả hợp lý khi đọc bảng nhỏ hoặc khi filter không thể đẩy xuống sâu hơn. Hãy xét tổng chi phí và phương án khả thi trước khi tạo thêm index hay mart.

## 4. Đọc kế hoạch trên một hệ quản trị: ví dụ PostgreSQL

### 4.1. Ba cấp độ kiểm tra

**Cấp 1 — Kế hoạch ước lượng (không thực thi SELECT):**

~~~sql
EXPLAIN
SELECT paid_date, channel, SUM(paid_amount) AS gross_paid
FROM fact_order
WHERE status = 'PAID'
  AND paid_date >= DATE '2026-05-01'
  AND paid_date <  DATE '2026-05-03'
GROUP BY paid_date, channel;
~~~

**Cấp 2 — Thực thi để đo (cần thận trọng tài nguyên):**

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT paid_date, channel, SUM(paid_amount) AS gross_paid
FROM fact_order
WHERE status = 'PAID'
  AND paid_date >= DATE '2026-05-01'
  AND paid_date <  DATE '2026-05-03'
GROUP BY paid_date, channel;
~~~

**Cấp 3 — Thu thập plan và dữ liệu vận hành:** ghi thêm môi trường, query ID, dung lượng bảng, thống kê, phiên bản schema/index, tham số, cache, độ đồng thời, thời gian thực thi và lượng đọc.

Ở PostgreSQL, **EXPLAIN ANALYZE thực sự chạy truy vấn**, không chỉ dự đoán. Với lệnh cập nhật/xóa dữ liệu, nó có thể tạo tác dụng phụ; chỉ sử dụng theo phương án an toàn và quyền được phê duyệt. Truy vấn SELECT lớn vẫn có thể làm tải hệ thống sản xuất. Khi có thể, đo trên môi trường đại diện hoặc bản dữ liệu được kiểm soát.

### 4.2. Đọc plan có số thực tế

Một kế hoạch PostgreSQL có thể hiển thị các thành phần như sau:

~~~text
HashAggregate  (cost=... rows=4 ...)
               (actual time=... rows=4 loops=1)
  Group Key: paid_date, channel
  -> Seq Scan on fact_order
       (cost=... rows=... ...)
       (actual time=... rows=... loops=1)
       Filter: (status = 'PAID' AND paid_date >= ...)
       Rows Removed by Filter: ...
       Buffers: shared hit=..., read=...
Planning Time: ...
Execution Time: ...
~~~

Đây là **mẫu hình minh họa**, các dấu ba chấm không phải kết quả đo. Nên đọc từ các nút scan đến group, xem tập dòng đầu vào, số nhóm, lượng đọc và thời gian. **Planning Time** tách biệt **Execution Time**; thời gian người dùng chờ trên dashboard còn có mạng, phép tính semantic và rendering.

Trong PostgreSQL, các con số actual time và rows ở nút được ghi theo **trung bình cho mỗi loop** đối với phần thông tin tương ứng; khi đánh giá tổng hoạt động lặp cần xem loops và hướng dẫn của phiên bản hệ thống. Không cộng thời gian từng nút để ra tổng thời gian chạy vì cấu trúc lồng nhau và song song.

### 4.3. Không so hai plan bằng mỗi cost

Nếu thêm index khiến cost dự báo giảm nhưng **Execution Time tăng**, nguyên nhân có thể là:

- Tập dữ liệu nhỏ, quét tuần tự hiệu quả hơn.
- Index lookup phải đọc nhiều trang dữ liệu rải rác.
- Cache của một lần thử khác lần kia.
- Thống kê cũ, tham số khác hoặc tải hệ thống thay đổi.
- Query không được xem trên cùng dữ liệu/phạm vi.

Cần đo nhiều lần, cùng môi trường và dữ liệu tương đương, đồng thời ghi rõ **lần chạy lạnh/ấm cache**. Một thử nghiệm nhanh duy nhất không đủ để công bố tối ưu thành công.

## 5. Quy trình tìm và xử lý truy vấn BI chậm

Một quy trình phù hợp có sáu bước:

1. **Chốt hợp đồng kết quả:** KPI, grain, ngày nghiệp vụ, filter, snapshot, số liệu nguồn chuẩn.
2. **Thu thập baseline:** câu SQL chính xác, tham số, plan thực tế, thời gian, số dòng trả về, I/O và tài nguyên.
3. **Tìm nút gây chi phí hoặc kết quả bất thường:** quét dữ liệu lớn, JOIN fan-out, estimate sai, sort/spill, shuffle.
4. **Đề xuất một giả thuyết tối ưu cụ thể:** “lọc ngày trước JOIN sẽ giảm dòng tham gia hash join” thay vì “SQL này nên nhanh hơn”.
5. **Thử từng thay đổi có kiểm soát:** viết lại query, tạo index/partition phù hợp, làm mới thống kê, đổi aggregation hoặc mô hình dữ liệu.
6. **Đối chiếu và quyết định:** kết quả KPI phải khớp; đo độ trễ/tài nguyên qua nhiều lần và kiểm tra tác động đến làm mới, ghi dữ liệu và các report khác.

Thứ tự ưu tiên thường là **sửa lỗi grain/logic → giảm dữ liệu phải xử lý → kiểm tra thống kê và vật lý dữ liệu → tối ưu lớp tiêu thụ**. Tuy nhiên một vấn đề hiển thị do dashboard cache cũ không cần sửa SQL chỉ để tạo cảm giác đang tối ưu.

## 6. Tình huống xuyên suốt: đơn hàng và hoàn tiền

### 6.1. Định nghĩa và phạm vi

Một nhóm BI cần báo cáo **số đơn thanh toán, tổng tiền thanh toán và tiền sau hoàn theo ngày thanh toán × kênh** cho kỳ **01–02/05/2026**, theo múi giờ **UTC+07**.

Quy tắc bài tập:

- **FactOrder:** mỗi dòng là **một đơn**, Order ID duy nhất trong nguồn mẫu.
- **FactRefund:** mỗi dòng là **một lần hoàn**, Refund ID duy nhất; một đơn có thể có nhiều hoàn.
- Chỉ tính đơn trạng thái **PAID**, ngày thanh toán trong hai ngày trên.
- Hoàn tiền trạng thái **CONFIRMED**, có confirmed_at trước **T = 04/05/2026 00:00 UTC+07**, gắn về **ngày thanh toán của đơn gốc**.
- Cùng đồng tiền **VND**, không có nguồn khác, không có hoàn vượt tiền, không có đơn ngoài phạm vi hoặc sự kiện trùng.
- Số tiền thanh toán là giá trị **sau giảm giá**; không tính thuế/phí/hạch toán doanh thu kế toán.

**Đây là bộ dữ liệu giả định, không phải quy tắc doanh thu bắt buộc.** Khi dùng nguồn thật, cần xác nhận cả status, cutoff, grain, quyền sử dụng và chính sách điều chỉnh lịch sử.

### 6.2. Dữ liệu đơn hàng

| Order ID | PaidDate | Channel | Status | PaidAmount (VND) |
|---|---|---|---|---:|
| **O101** | 01/05/2026 | WEB | PAID | **500.000** |
| **O102** | 01/05/2026 | WEB | PAID | **300.000** |
| **O103** | 01/05/2026 | APP | PAID | **200.000** |
| **O104** | 02/05/2026 | WEB | PAID | **400.000** |
| **O105** | 02/05/2026 | APP | PAID | **600.000** |
| **O106** | 02/05/2026 | APP | PAID | **100.000** |
| **Tổng** | | | | **2.100.000** |

Dữ liệu hoàn tiền (mọi sự kiện đều CONFIRMED trước mốc T):

| Refund ID | Order ID | Ngày xác nhận | RefundAmount (VND) |
|---|---|---|---:|
| **RF01** | O101 | 02/05/2026 | **100.000** |
| **RF02** | O101 | 03/05/2026 | **50.000** |
| **RF03** | O105 | 03/05/2026 | **200.000** |
| **Tổng** | | | **350.000** |

**Một đơn O101 có hai dòng hoàn**. Đây là trường hợp quyết định thiết kế JOIN đúng và đánh giá kế hoạch thực thi.

### 6.3. SQL sai: JOIN một-nhiều rồi SUM tiền cấp đơn

~~~sql
-- Ví dụ SQL có lỗi nhân số tiền; không dùng để phát hành KPI.
SELECT
    o.paid_date,
    o.channel,
    COUNT(DISTINCT o.order_id) AS paid_orders,
    SUM(o.paid_amount) AS gross_paid,
    SUM(COALESCE(r.refund_amount, 0)) AS refunds,
    SUM(o.paid_amount) - SUM(COALESCE(r.refund_amount, 0))
        AS net_after_refund
FROM fact_order AS o
LEFT JOIN fact_refund AS r
    ON r.order_id = o.order_id
   AND r.status = 'CONFIRMED'
   AND r.confirmed_at < TIMESTAMP '2026-05-04 00:00:00'
WHERE o.status = 'PAID'
  AND o.paid_date >= DATE '2026-05-01'
  AND o.paid_date <  DATE '2026-05-03'
GROUP BY o.paid_date, o.channel
ORDER BY o.paid_date, o.channel;
~~~

Câu SQL là ví dụ theo cú pháp kiểu PostgreSQL; timestamp đã được giả định lưu theo UTC+07 nhất quán. Khi triển khai thật, dùng kiểu thời gian có timezone/quy đổi phù hợp.

**Vấn đề:** O101 có hai hoàn tiền nên JOIN tạo **hai dòng** cho O101 và một dòng cho mỗi đơn còn lại. Kết quả đầu vào sau JOIN là **7 dòng**, không phải **6 đơn**.

- COUNT(DISTINCT Order ID) vẫn có thể trả đúng **6 đơn**.
- Nhưng SUM(PaidAmount) đếm **500.000 VND của O101 hai lần**, tạo **2.600.000 VND**, sai tăng **500.000 VND**.
- Tiền hoàn vẫn là **350.000 VND** trong bộ mẫu.
- Giá trị sau hoàn sai thành **2.250.000 VND**, trong khi đúng phải là **1.750.000 VND**.

Đây là **lỗi logic do grain và cardinality**, không phải vấn đề được giải quyết bằng cách thêm index. Dù plan chạy nhanh hơn, kết quả vẫn không dùng được cho quyết định.

### 6.4. SQL đúng: tổng hợp hoàn về một dòng/đơn trước khi JOIN

~~~sql
WITH selected_orders AS (
    SELECT order_id, paid_date, channel, paid_amount
    FROM fact_order
    WHERE status = 'PAID'
      AND paid_date >= DATE '2026-05-01'
      AND paid_date <  DATE '2026-05-03'
),
refund_by_order AS (
    SELECT
        r.order_id,
        SUM(r.refund_amount) AS refunded_amount
    FROM fact_refund AS r
    JOIN selected_orders AS o
      ON r.order_id = o.order_id
    WHERE r.status = 'CONFIRMED'
      AND r.confirmed_at < TIMESTAMP '2026-05-04 00:00:00'
    GROUP BY r.order_id
)
SELECT
    o.paid_date,
    o.channel,
    COUNT(*) AS paid_orders,
    SUM(o.paid_amount) AS gross_paid,
    SUM(COALESCE(r.refunded_amount, 0)) AS refunds,
    SUM(o.paid_amount - COALESCE(r.refunded_amount, 0))
        AS net_after_refund
FROM selected_orders AS o
LEFT JOIN refund_by_order AS r
  ON o.order_id = r.order_id
GROUP BY o.paid_date, o.channel
ORDER BY o.paid_date, o.channel;
~~~

**Điều kiện đúng:** selected_orders có đúng một dòng cho mỗi Order ID trong tập này; refund_by_order có tối đa một dòng/đơn; dữ liệu hoàn tiền đã được đối soát và chỉ thuộc đúng các đơn mẫu. Nếu Order ID không duy nhất giữa nhiều hệ nguồn, phải JOIN theo **Source System + Order ID**, không dùng mã đơn một mình.

Việc **lọc tập đơn trước** rồi chỉ tổng hợp refunds của các đơn liên quan có thể giúp giảm dữ liệu xử lý. Nhưng mức độ tối ưu thực tế phụ thuộc optimizer, phân phối khóa và cấu trúc lưu trữ. **CTE không bảo đảm được materialize hoặc inline giống nhau trên mọi hệ quản trị hay phiên bản**. Phải đọc plan thực tế sau khi sửa.

### 6.5. Kết quả đúng để nghiệm thu

| PaidDate | Channel | Paid Orders | Gross Paid (VND) | Refunds (VND) | Net After Refund (VND) |
|---|---|---:|---:|---:|---:|
| **01/05** | WEB | **2** | **800.000** | **150.000** | **650.000** |
| **01/05** | APP | **1** | **200.000** | **0** | **200.000** |
| **02/05** | WEB | **1** | **400.000** | **0** | **400.000** |
| **02/05** | APP | **2** | **700.000** | **200.000** | **500.000** |
| **Tổng** | | **6** | **2.100.000** | **350.000** | **1.750.000** |

Lưu ý: trong bộ mẫu, **không có khoản hoàn nào cho O103, O104 hay O106**. Giá trị 0 ở các dòng đó hợp lệ vì ví dụ đã giả định nguồn hoàn được cung cấp đầy đủ đến T. Nếu nguồn chưa hoàn tất, không tự thay NULL bằng 0 rồi công bố kết quả chính thức.

### 6.6. Đọc plan trước và sau khi sửa

Một kế hoạch minh họa cho truy vấn sai có thể có dạng:

~~~text
Aggregate by paid_date, channel
  └─ Left Join on order_id            <-- 7 dòng sau JOIN
       ├─ Filter + Scan fact_order    <-- 6 đơn
       └─ Filter + Scan fact_refund   <-- 3 hoàn
~~~

Truy vấn đúng cho phép giảm về cùng grain:

~~~text
Aggregate by paid_date, channel      <-- 4 nhóm
  └─ Left Join on order_id           <-- 6 dòng
       ├─ Selected paid orders       <-- 6 đơn
       └─ Aggregate refunds by order <-- 2 đơn có hoàn
            └─ Filter fact_refund    <-- 3 hoàn
~~~

Hai sơ đồ là **minh họa logic cardinality** chứ không khẳng định một bộ máy tối ưu sẽ in đúng thứ tự vật lý đó. Trong dữ liệu nhỏ, chênh lệch thời gian có thể không đáng kể; với dữ liệu lớn và nhiều hoàn/sự kiện trên mỗi đơn, giảm số dòng trước JOIN có thể mang lại tác động lớn. Lợi ích quan trọng trước tiên là **KPI đúng**.

## 7. Tối ưu truy vấn theo hướng giảm dữ liệu xử lý

### 7.1. Filter càng sớm càng tốt — nếu giữ đúng nghiệp vụ

Khi người dùng chỉ yêu cầu hai ngày, đừng đưa toàn bộ lịch sử nhiều năm vào JOIN rồi mới loại bỏ phần không dùng ở cuối. Hãy viết điều kiện **ngày, trạng thái, kênh** rõ ràng và xem optimizer có đẩy filter xuống hay không.

**Không nên** dùng hàm trên cột lọc nếu nó cản trở sử dụng index hoặc partition pruning. Ví dụ tìm giao dịch tháng 5:

~~~sql
-- Có thể làm cản trở việc dùng index/partition ở một số engine:
WHERE DATE_TRUNC('month', paid_at) = TIMESTAMP '2026-05-01 00:00:00'

-- Dùng khoảng nửa mở phù hợp khi paid_at được chuẩn hóa theo cùng múi giờ:
WHERE paid_at >= TIMESTAMP '2026-05-01 00:00:00'
  AND paid_at <  TIMESTAMP '2026-06-01 00:00:00'
~~~

Đây là **hai mẫu WHERE minh họa độc lập**, không phải một truy vấn SQL hoàn chỉnh. Khoảng **[đầu kỳ, đầu kỳ sau)** tránh bỏ sót phần giây nhỏ cuối ngày/tháng. Với kiểu dữ liệu có timezone, phải dựng ranh giới theo **múi giờ nghiệp vụ** trước khi chuyển sang kiểu dữ liệu/timestamp lưu thực tế.

Không bao giờ đổi điều kiện thời gian chỉ để nhanh hơn mà làm đổi ý nghĩa KPI. Ví dụ **ngày thanh toán** không đồng nghĩa **ngày tạo đơn** hay **ngày nạp vào kho**.

### 7.2. Chỉ chọn những cột và dòng cần thiết

Các thói quen nên áp dụng:

- Tránh SELECT * với bảng rộng khi chỉ cần 4 cột cho báo cáo, đặc biệt ở kho dữ liệu cột hoặc khi truyền dữ liệu ra ứng dụng.
- Đẩy bộ lọc phù hợp vào truy vấn nguồn trước khi tải dữ liệu về Excel/Power Query.
- Không dùng ORDER BY trong subquery chỉ để làm đẹp nếu bước sau không cần thứ tự và engine vẫn phải sort.
- Giảm grain ở thời điểm hợp lý, nhưng **không tổng hợp quá sớm** khi report cần drill-down đến chi tiết.
- Tránh dùng DISTINCT như cách che dữ liệu trùng trước khi hiểu nguồn trùng ở đâu.

Chỉ yêu cầu ít cột không bảo đảm mọi engine đọc ít byte hơn, nhưng giúp giảm chuyển dữ liệu và có thể hỗ trợ column pruning, index-only scan hoặc giảm bộ nhớ trung gian.

### 7.3. JOIN trên khóa và kiểu dữ liệu thống nhất

Một JOIN tốt thường cần:

1. Khóa nghiệp vụ/khóa kỹ thuật phù hợp grain.
2. Kiểu dữ liệu tương thích, không phải ép kiểu trên từng dòng vì khóa bị lưu khác nhau.
3. Điều kiện hiệu lực nếu JOIN SCD Type 2: một thực thể có nhiều phiên bản.
4. Quan hệ 1:1 hoặc 1:N được hiểu trước khi SUM.
5. Bộ lọc nguồn được áp dụng đúng — không vô tình biến LEFT JOIN thành INNER JOIN.

Ví dụ sai:

~~~sql
-- Điều kiện bên phải trong WHERE khiến các đơn không có hoàn bị loại:
FROM fact_order AS o
LEFT JOIN fact_refund AS r ON o.order_id = r.order_id
WHERE r.status = 'CONFIRMED'
~~~

Nếu muốn **giữ tất cả đơn** và lọc hoàn đã xác nhận, đặt điều kiện ở ON hoặc trong CTE tổng hợp bên phải. Thay đổi SQL làm khác semantics của JOIN là **lỗi đúng-sai**, dù có thể làm kế hoạch nhanh hơn.

## 8. Index, thống kê và partition: chọn theo hệ quản trị

### 8.1. Index phù hợp workload trên hệ row-store

Ở một cơ sở dữ liệu có B-tree index, nếu thường truy vấn đơn theo trạng thái và khoảng ngày thanh toán, có thể **đánh giá thử** index dạng:

~~~sql
-- Ví dụ cú pháp PostgreSQL, chỉ cân nhắc sau khi đo plan và tải ghi:
CREATE INDEX idx_fact_order_status_paid_date
ON fact_order (status, paid_date)
INCLUDE (order_id, channel, paid_amount);
~~~

Đối với khoản hoàn được tra theo Order ID và cutoff, có thể thử:

~~~sql
-- Partial index: chỉ chứa hoàn ở trạng thái CONFIRMED.
CREATE INDEX idx_refund_confirmed_order_time
ON fact_refund (order_id, confirmed_at)
INCLUDE (refund_amount)
WHERE status = 'CONFIRMED';
~~~

**Không xem đây là lệnh bắt buộc để chạy trong sản xuất.** Index phải được phê duyệt, đo trước/sau và cân nhắc dung lượng, chi phí ghi, khóa dữ liệu và quy trình triển khai. Thứ tự cột quan trọng vì workload khác nhau. Nếu status có rất ít giá trị, index bắt đầu bằng status có thể chưa phù hợp; nếu cần tối ưu khoảng ngày chủ yếu, biến thể bắt đầu bằng paid_date có thể đáng thử. **Đọc kế hoạch thực tế** rồi mới chọn.

Index cũng không khắc phục được JOIN nhân dòng, thiếu nguồn hay công thức KPI sai.

### 8.2. Thống kê và ước lượng cardinality

Optimizer quyết định scan/join dựa trên **thống kê** và giả định về phân phối. Khi estimated rows thấp hơn actual rows rất nhiều, cân nhắc:

- Thống kê đã cũ sau batch nạp lớn hoặc thay đổi phân phối theo ngày?
- Có **skew** — một kênh chứa phần lớn đơn hàng?
- Nhiều điều kiện lọc có tương quan, chẳng hạn trạng thái và ngày?
- Có biến/tham số làm optimizer không biết giá trị thực khi lập kế hoạch?
- Join key có độ duy nhất khác giả định?

Tùy hệ quản trị, có thể cập nhật thống kê, dùng extended/multicolumn statistics hoặc thiết kế truy vấn để ước lượng tốt hơn. **Không phải cứ UPDATE STATISTICS hay ANALYZE là chắc chắn nhanh hơn**; kế hoạch có thể đổi theo cách không mong đợi, nên đo cùng bộ workload sau thay đổi.

### 8.3. Partitioning và pruning

Với fact chứa lịch sử nhiều năm, có thể chia partition theo **ngày/tháng nghiệp vụ**. Truy vấn chỉ đọc kỳ D nếu điều kiện lọc trên partition key được engine nhận ra.

- Kiểm tra trong plan/query profile có **partition pruning** thật sự.
- Dùng điều kiện ngày đúng kiểu dữ liệu, tránh bọc hàm không cần thiết.
- Không partition quá nhỏ tạo nhiều metadata/job, hoặc partition quá lớn làm giảm khả năng loại bỏ dữ liệu.
- Với các nền tảng có clustering/sort key, cân nhắc trật tự dữ liệu và tính chọn lọc.
- Đừng quên **ngày hoàn tiền** khác **ngày đơn thanh toán**: chỉ prune refunds theo ngày xác nhận mà quên các hoàn thuộc cohort cũ có thể làm sai KPI.

**Partition theo thời gian không tự giải quyết mọi JOIN.** Nếu báo cáo nhóm theo ngày đơn nhưng refunds có thể phát sinh nhiều ngày sau, cần chiến lược truy vấn/snapshot phù hợp cho các khoản hoàn được gắn về đơn gốc.

### 8.4. Khác biệt giữa row-store và warehouse cột

| Môi trường | Cơ chế nên quan sát | Lựa chọn cần cân nhắc |
|---|---|---|
| **PostgreSQL/SQL Server kiểu row-store** | Index access, logical/physical reads, estimate, nested loop/hash, spill | Composite/covering index, thống kê, truy vấn theo khoảng, tiền tổng hợp |
| **Kho dữ liệu cột** | Bytes/partitions scanned, column pruning, pushdown, shuffle, slot/worker, spill | Lọc partition, clustering/sort/distribution, hạn chế cột và dữ liệu shuffle |
| **Hệ BI có cache/extract** | Query nguồn so với refresh/query lớp tiêu thụ | Cache đúng scope, extract đủ mới, mô hình tổng hợp, dashboard filter |
| **Mô hình semantic dùng chung** | Quan hệ fact/dimension, measure và số lượng query phát sinh | Star schema, certified measures, aggregate table phù hợp nhu cầu |

Không mặc định một kho dữ liệu cột hỗ trợ index theo đúng cú pháp PostgreSQL. Với BigQuery, Snowflake, Redshift, SQL Server hay PostgreSQL, tên feature và hành vi optimizer khác nhau; phải xem **kế hoạch/hồ sơ thực thi và tài liệu đúng phiên bản hệ thống** trước khi điều chỉnh vật lý.

## 9. Từ SQL đúng tới kiến trúc BI có thể mở rộng

### 9.1. Khi nào nên dựng bảng tổng hợp hoặc data mart?

Nếu một dashboard luôn xem **tổng doanh thu theo ngày × kênh** trên hàng trăm triệu dòng, có thể tạo bảng tổng hợp đã đối soát:

~~~text
mart_sales_daily_channel
grain: 1 dòng / business_date × channel × metric_version × snapshot_id

fields:
business_date
channel
paid_orders
gross_paid_amount
refunds_as_of_amount
net_after_refund_amount
metric_version
snapshot_id
published_at
~~~

Bảng này giúp tránh tính lại nhiều JOIN lớn ở mỗi lần người dùng mở dashboard, nhưng phải xác định:

- Dữ liệu nguồn được làm mới và **chốt** ra sao?
- KPI có **cộng được** từ ngày/kênh lên tổng kỳ không?
- Có cần drill-down tới Order ID để điều tra?
- Một kỳ có nhiều snapshot thì phải chọn **đúng một bản** cho báo cáo chính thức.
- Thay đổi metric version hoặc hoàn tiền đến muộn sẽ cập nhật lịch sử như thế nào?

Không nên cộng **tỷ lệ đã tính sẵn** ở các nhóm. Ví dụ tỷ lệ chuyển đổi theo ngày/kênh muốn tính cho cả tháng phải lấy **tổng đơn / tổng phiên** với định nghĩa đồng nhất, không SUM hoặc AVG thiếu trọng số của tỷ lệ từng ngày.

### 9.2. Đặt phép tính ở lớp nào?

Có ba nơi thường xuất hiện phép tính KPI:

1. **Warehouse/mart:** SQL tính tiền, số đơn, tổng theo grain đã phê duyệt; có thể giúp tái sử dụng và đối soát.
2. **Semantic model:** measure tham chiếu bảng fact/dimension, áp dụng filter context; phù hợp tương tác.
3. **Report/workbook:** tính toán trình bày, tỷ lệ hoặc thước đo phát sinh; dễ lệch định nghĩa nếu sao chép tự do.

Không có quy tắc tuyệt đối mọi phép tính phải ở warehouse hoặc trong Power BI. Nhưng **một Metric ID có một định nghĩa nghiệp vụ được duyệt**, có thể có nhiều hiện thực kỹ thuật phải được kiểm thử đối chiếu. Khi tối ưu bằng cách dời SQL từ BI xuống mart, không được vô tình đổi nghĩa KPI theo bộ lọc.

### 9.3. Kiểm tra toàn bộ chuỗi làm mới

~~~mermaid
flowchart TD
    A["Nguồn đầy đủ theo cutoff"] --> B["SQL/ETL nạp và chuẩn hóa"]
    B --> C["Mart: grain và KPI đã đối soát"]
    C --> D["BI semantic / extract: refresh"]
    D --> E["Dashboard: filter, quyền và hiển thị"]
    E --> F["Người dùng ra quyết định"]
~~~

Một truy vấn mart giảm từ 20 giây xuống 2 giây **không bảo đảm dashboard nhanh tương ứng** nếu refresh đang chậm do nhiều truy vấn, mạng, render phức tạp hoặc cache. Cần đo riêng **query latency**, **refresh duration** và **end-to-end report readiness**.

## 10. Thiết kế thử nghiệm tối ưu có thể kiểm chứng

### 10.1. Mẫu hồ sơ đo trước và sau

| Trường | Cần ghi |
|---|---|
| **Query ID / phiên bản SQL** | Baseline và phiên bản tối ưu |
| **Hệ quản trị/phiên bản** | Nền tảng, vùng chạy, cấu hình tài nguyên |
| **Tham số và kỳ dữ liệu** | Cùng bộ lọc, cutoff, mốc snapshot, metric version |
| **Dữ liệu và thống kê** | Số dòng, partition, trạng thái index/stats |
| **Đúng-sai** | Tổng đơn, tổng tiền, các nhóm và trường hợp biên |
| **Hiệu năng** | Thời gian qua nhiều lượt chạy, số byte/đọc trang, CPU và spill nếu có |
| **Điều kiện thử** | Cache lạnh/ấm, mức đồng thời, kết nối và khung giờ |
| **Tác động vận hành** | Chi phí ghi/index, thời gian nạp, lịch refresh, quyền |
| **Quyết định** | Giữ/đảo thay đổi, người xác nhận, kết quả nghiệm thu |

Để giảm sai lệch thử nghiệm, dùng **cùng snapshot**, tham số và môi trường; chạy nhiều lần để thấy dao động. Với hệ thống sản xuất, cần giới hạn tác động lên tài nguyên và không đo bằng truy vấn gây thay đổi dữ liệu khi chưa được phê duyệt.

### 10.2. So sánh kết quả nghiệp vụ — không chỉ thời gian

Giả sử phương án A và B đều trả 4 dòng theo ngày/kênh. Hãy đối chiếu:

- **Số nhóm và khóa nhóm:** cả hai cùng các ngày/kênh và thứ tự chỉ khác nếu ORDER BY không được yêu cầu.
- **Số đơn:** cả hai cho 6 đơn trong bộ mẫu, không trùng.
- **Tổng tiền thanh toán:** 2.100.000 VND.
- **Tổng hoàn:** 350.000 VND.
- **Giá trị sau hoàn:** 1.750.000 VND.
- **Các nhóm:** 01/05 WEB 650.000; 01/05 APP 200.000; 02/05 WEB 400.000; 02/05 APP 500.000 VND.

Một truy vấn nhanh hơn nhưng trả **2.250.000 VND** sau hoàn phải **bị loại** vì không đáp ứng định nghĩa KPI.

### 10.3. Phát hiện chênh lệch bằng SQL

Khi hai bản kết quả có cùng các cột khóa nhóm, có thể đối chiếu trực tiếp từng nhóm. Ví dụ cú pháp hướng tới PostgreSQL, với hai bảng kết quả đã lưu trong môi trường thử nghiệm:

~~~sql
SELECT
    COALESCE(a.paid_date, b.paid_date) AS paid_date,
    COALESCE(a.channel, b.channel) AS channel,
    a.net_after_refund AS baseline_net,
    b.net_after_refund AS candidate_net
FROM result_baseline AS a
FULL OUTER JOIN result_candidate AS b
  ON a.paid_date = b.paid_date
 AND a.channel = b.channel
WHERE a.paid_date IS NULL
   OR b.paid_date IS NULL
   OR a.net_after_refund IS DISTINCT FROM b.net_after_refund;
~~~

**Lưu ý:** đây là truy vấn so sánh khi cả hai bảng kết quả được thiết kế có **một dòng mỗi paid_date × channel**, khóa không NULL. Nếu null có ý nghĩa trong khóa nhóm hoặc dữ liệu số thực cần dung sai, phải điều chỉnh theo chính sách kiểm thử. Ngoài chỉ số net, nên so cả số đơn, gross và refunds để biết lỗi nằm ở đâu.

Với bộ mẫu, bản baseline có thể là **truy vấn đúng đã được xác nhận**, không phải truy vấn chạy trước đó nhưng sai. **“Kết quả cũ” không đồng nghĩa “nguồn chân lý”**; phải so với nguồn kiểm soát và Metric Owner.

## 11. Những bẫy tối ưu SQL thường gặp

| Bẫy | Vì sao nguy hiểm | Cách kiểm soát |
|---|---|---|
| Thấy **Seq Scan** liền tạo index | Có thể bảng nhỏ hoặc cần đọc phần lớn dữ liệu | Xem selectivity, bytes/reads và thử nghiệm |
| Chỉ nhìn **cost** rồi tuyên bố nhanh hơn | Cost không phải thời gian thực tế | Đo actual execution và tài nguyên |
| Dùng DISTINCT để che JOIN nhân dòng | Đếm đơn có thể đúng nhưng SUM tiền vẫn sai | Gộp dữ liệu về grain chung trước JOIN |
| JOIN nhiều sự kiện 1:N mà không tổng hợp | Tạo hàng nhiều-nhiều giả và nhân số tiền | Kiểm cardinality trước và sau JOIN |
| Biến LEFT JOIN thành INNER JOIN vì filter ở WHERE | Mất những đơn không có refund | Đặt điều kiện đúng bên và kiểm số dòng |
| Đổi cột ngày thanh toán sang ngày tạo đơn | SQL nhanh nhưng KPI đổi kỳ | Chốt ngày nghiệp vụ và timezone |
| Quét toàn lịch sử rồi lọc ở cuối | Tốn nhiều I/O, shuffle và bộ nhớ | Đẩy filter sớm, partition pruning |
| Coi CTE luôn được materialize hoặc luôn inline | Thay đổi không đúng engine/version | Đọc plan thực tế |
| Chọn index chỉ từ một query | Tăng chi phí ghi/lưu trữ hoặc làm chậm tải khác | Đo workload tổng, không chỉ một câu |
| Chỉ đo một lượt trên cache ấm | Kết quả không đại diện | Đo lặp, ghi điều kiện cache và đồng thời |
| Tối ưu SQL nhưng không kiểm refresh BI | Người dùng vẫn thấy bản cũ hoặc chậm | Đo end-to-end và xác minh snapshot |
| Dùng một tổng kiểm thử duy nhất | Sai nhóm được bù trừ mà tổng vẫn đúng | Kiểm theo kỳ, kênh, trạng thái, các ca biên |
| Tạo aggregate mart nhưng không quản lý snapshot | Cộng hai bản công bố cùng kỳ | Khóa grain có version/as-of và chọn một revision |

## 12. Bài tập thực hành

**Chỉ sử dụng bộ dữ liệu sáu đơn và ba khoản hoàn ở mục 6**, với trạng thái PAID/CONFIRMED, kỳ 01–02/05/2026 và mốc T = 04/05/2026 00:00 UTC+07. Không tự bổ sung đơn hoặc khoản hoàn khác.

**Câu 1.** Vì sao JOIN FactOrder với FactRefund có thể tạo **7 dòng** dù chỉ có **6 đơn**? COUNT(DISTINCT Order ID) có giải quyết toàn bộ lỗi không?

**Câu 2.** Tính Gross Paid, Refunds và Net After Refund từ dữ liệu gốc. Truy vấn sai ở mục 6.3 cho tổng tiền thanh toán và tiền sau hoàn bằng bao nhiêu?

**Câu 3.** Viết phát biểu **grain** của hai bảng gốc và bảng refund_by_order. Nêu lý do câu SQL đúng ở mục 6.4 giữ được tổng tiền.

**Câu 4.** Một kế hoạch ước lượng 500 dòng ở scan fact_order nhưng actual trả 80.000 dòng. Hãy nêu **ít nhất bốn điều cần kiểm tra** trước khi chọn index hoặc cách JOIN khác.

**Câu 5.** Giải thích vì sao điều kiện dùng DATE_TRUNC trên cột timestamp có thể làm khó index/partition pruning. Viết điều kiện khoảng nửa mở cho toàn bộ tháng 05/2026, giả sử dữ liệu dùng một múi giờ đã thống nhất.

**Câu 6.** Với dashboard xem doanh thu theo ngày × kênh hằng ngày, hãy đề xuất một phương án giảm độ trễ mà vẫn cho người dùng truy vết tới đơn hàng khi cần.

**Câu 7.** Khi EXPLAIN (ANALYZE, BUFFERS) cho thấy query sau tối ưu có cost thấp nhưng thời gian thực tế cao hơn, bạn cần làm gì để xác nhận quyết định thay đổi?

**Câu 8.** Nếu warehouse đã trả đúng 1.750.000 VND nhưng dashboard hiển thị giá trị khác, vì sao không nên tự động sửa index ở warehouse?

### Gợi ý tự đối chiếu

1. O101 có **hai lần hoàn**, nên sau LEFT JOIN nó có hai dòng và các đơn khác mỗi đơn một dòng: **7 dòng**. COUNT(DISTINCT) có thể sửa việc đếm đơn nhưng **không sửa SUM(PaidAmount)** đã nhân.
2. Đúng: Gross Paid = **2.100.000 VND**, Refunds = **350.000 VND**, Net = **1.750.000 VND**. Truy vấn sai: Gross Paid = **2.600.000 VND**, Net = **2.250.000 VND**, cao hơn **500.000 VND**.
3. FactOrder: **một dòng/đơn**, Order ID duy nhất; FactRefund: **một dòng/sự kiện hoàn**, Refund ID duy nhất; refund_by_order: **một dòng/Order ID**, tiền hoàn đã gộp. LEFT JOIN lúc này tối đa một dòng bên phải cho một đơn.
4. Kiểm **thống kê cũ**, phân phối ngày/kênh/status, độ chọn lọc của điều kiện, tương quan giữa cột, tham số và khả năng partition pruning; đo logical/physical reads và xem plan tổng thể.
5. Hàm trên cột có thể làm bộ tối ưu khó dùng cấu trúc truy cập sẵn có. Dùng **paid_at >= 2026-05-01 00:00:00** và **paid_at < 2026-06-01 00:00:00** với cùng quy ước timezone, thay vì lấy bằng ngày cuối có thể bỏ sót phần giây.
6. Tạo **data mart tổng hợp ngày × kênh × snapshot/version** đã kiểm thử cho dashboard; giữ fact chi tiết riêng để drill-down. Chỉ công bố một snapshot chính thức và có lineage tới đơn.
7. Xác nhận hai query có **cùng dữ liệu, snapshot, tham số và kết quả KPI**, đo nhiều lượt, xem cache/I/O/spill/đồng thời và tác động index/ETL. Không kết luận từ cost duy nhất.
8. Kiểm **filter, semantic model, measure, quan hệ, cache/extract, quyền và kỳ/snapshot** ở công cụ BI. Nếu warehouse đúng, đổi index có thể không liên quan lỗi hiển thị.

### Checklist trước khi tuyên bố tối ưu SQL BI thành công

- [ ] Đã chốt **Metric ID, định nghĩa KPI, grain, nguồn, thời gian và cutoff**.
- [ ] Có baseline về **kết quả số liệu lẫn hiệu năng**, không chỉ một số mili giây.
- [ ] Đã đọc scan, join, aggregate, sort/spill, row estimate và tài nguyên.
- [ ] Đã kiểm tra JOIN không nhân thước đo; phép tổng hợp giữ đúng grain.
- [ ] Filter được áp dụng đúng ngày nghiệp vụ, trạng thái và phạm vi; không bỏ sót dữ liệu.
- [ ] Mọi lựa chọn index, stats, partition hoặc mart phù hợp **hệ quản trị và workload thực tế**.
- [ ] Đã thử nghiệm cùng snapshot/phiên bản và đo nhiều lượt theo điều kiện ghi nhận.
- [ ] Tổng KPI, từng nhóm quan trọng và trường hợp biên đều **khớp nguồn chuẩn**.
- [ ] Có đánh giá thời gian refresh, mức đồng thời, tài nguyên và hiệu năng end-to-end của dashboard.
- [ ] Thay đổi được ghi version, nghiệm thu và có phương án rollback khi không đạt.

**Ghi nhớ:** Đọc kế hoạch thực thi không phải cuộc thi tìm “toán tử nhanh nhất”. Đó là phương pháp hiểu **SQL đang đọc bao nhiêu dữ liệu, nối bao nhiêu dòng và dùng tài nguyên ở đâu**. Với BI, truy vấn tối ưu chỉ được chấp nhận khi **đúng số liệu, giảm chi phí xử lý có thể đo và duy trì báo cáo đáng tin cậy**.
