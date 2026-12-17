# Xác định khóa, mức chi tiết, độ bao phủ và lịch sử của nguồn

Khi xây dựng hệ thống **Business Intelligence (BI)**, không thể chỉ nhìn thấy một bảng có cột doanh thu, ngày và khách hàng rồi dùng ngay để dựng báo cáo. Nhóm BI phải hiểu **một dòng đại diện cho điều gì**, **dòng nào định danh duy nhất**, **những giao dịch nào có hoặc không có trong nguồn** và **dữ liệu ở thời điểm trước có được giữ lại hay không**. Bốn câu hỏi này quyết định độ tin cậy của mô hình dữ liệu, bảng tính Excel và dashboard trên Power BI, Tableau hoặc Looker.

Bài thuộc chương **Nguồn dữ liệu** của module **BUSINESS_INTELLIGENCE**, phục vụ mục tiêu chuẩn hóa chỉ số, mô hình dữ liệu, đối soát và vận hành báo cáo cho quyết định kinh doanh. Ví dụ trong bài là **dữ liệu giả định để thực hành**, không phải dữ liệu doanh nghiệp thật.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **khóa định danh**, **mức chi tiết (grain)**, **độ bao phủ (coverage)** và **lịch sử (history)** của một nguồn dữ liệu.
2. Xác định khóa tự nhiên, khóa ghép, khóa kỹ thuật; kiểm tra trùng, thiếu khóa và mối quan hệ giữa các bảng.
3. Viết phát biểu grain chính xác, nhận diện lỗi nhân đôi số tiền khi nối các bảng ở nhiều mức chi tiết.
4. Đo và công bố độ bao phủ theo thời gian, kênh, trạng thái nghiệp vụ, nguồn và mức hoàn tất dữ liệu.
5. Phân biệt thời gian sự kiện, ghi nhận, nạp, hiệu lực, snapshot; xác định khả năng tính lại số liệu quá khứ.
6. Lập hồ sơ nguồn và đề xuất các bài kiểm tra trước khi sử dụng dữ liệu để xây KPI hoặc dashboard.

## 1. Bốn đặc tính cần biết trước khi dùng nguồn

| Đặc tính | Câu hỏi kiểm tra | Ví dụ trong hệ thống đơn hàng | Hệ quả nếu không làm rõ |
|---|---|---|---|
| **Khóa (key)** | Trường nào định danh duy nhất một bản ghi hoặc thực thể? | Order ID, Order Line ID, Refund ID | Đếm trùng đơn, nối nhầm giao dịch |
| **Mức chi tiết (grain)** | **Mỗi dòng** đại diện cho một đơn, một dòng hàng, một lần hoàn hay một ảnh chụp? | Một dòng cho mỗi Order Line ID | Cộng số tiền nhiều lần sau khi join |
| **Độ bao phủ (coverage)** | Dữ liệu có những ngày, kênh, trạng thái và đối tượng nào? Thiếu phần nào? | Chỉ đơn web/app, chỉ hai ngày đầu tháng | Báo cáo tưởng là toàn doanh nghiệp nhưng thực chất thiếu nguồn |
| **Lịch sử (history)** | Nguồn giữ sự kiện, trạng thái cũ và các bản cập nhật ra sao? Có truy lại được dữ liệu theo mốc chốt không? | Bảng chỉ giữ trạng thái đơn mới nhất hay lưu sự kiện hoàn tiền | Không thể giải thích vì sao báo cáo tháng trước đổi số |

Bốn đặc tính này liên quan trực tiếp đến KPI. Ví dụ, để tính **doanh thu của đơn đã thanh toán**, ta cần xác định đúng khóa đơn, đúng một dòng tiền ở độ hạt phù hợp, đủ phạm vi đơn đã thanh toán và quy tắc ghi nhận/lịch sử rõ ràng. Bỏ sót một trong bốn yếu tố có thể khiến công thức số học chính xác nhưng kết quả vẫn sai.

> **Quy tắc nhập môn:** Trước khi viết công thức tổng hợp, hãy ghi một câu mô tả grain của từng bảng và xác nhận khóa nào thực sự duy nhất tại grain đó.

## 2. Lập hồ sơ nguồn dữ liệu (*source profile*)

### 2.1. Thông tin phải thu thập

Một bản hồ sơ nguồn có thể bắt đầu trong Excel, bảng catalog hoặc tài liệu chuẩn hóa dữ liệu:

| Nhóm thông tin | Nội dung cần ghi |
|---|---|
| **Định danh nguồn** | Hệ thống, tên bảng/API/file, môi trường, người sở hữu và đầu mối hỗ trợ |
| **Mục đích** | Nghiệp vụ phát sinh dữ liệu, KPI và quyết định có thể hỗ trợ |
| **Khóa** | Khóa chính dự kiến, khóa thực thể, khóa nối, kiểm tra uniqueness/null, quy tắc thay khóa |
| **Grain** | Một dòng đại diện cho gì; event, thực thể hiện tại, snapshot hay bảng tổng hợp |
| **Phạm vi** | Phân khúc, kênh, địa lý, trạng thái, loại giao dịch và kỳ thời gian được bao gồm |
| **Độ bao phủ** | Kỳ bắt đầu/kết thúc, khoảng trống, tỷ lệ phân vùng nhận đủ, chênh lệch so với nguồn kiểm soát |
| **Thời gian** | Event time, thời điểm xử lý/ghi nhận, thời gian nạp, múi giờ, độ trễ cho phép |
| **Lịch sử** | Lưu bản cũ thế nào, lưu bao lâu, có CDC/snapshot/backfill/tombstone không |
| **Chất lượng** | Quy tắc null, trùng, orphan, đối soát số lượng/giá trị, cảnh báo |
| **Truy cập và vận hành** | Quyền sử dụng, dữ liệu nhạy cảm, lịch nạp, SLA, chủ xử lý sự cố, lịch thay đổi schema |

Không nhầm **có đủ cột** với **có đủ dữ liệu**: một bảng có cột Channel nhưng thiếu toàn bộ kênh đối tác vẫn không thể làm báo cáo doanh số mọi kênh.

### 2.2. Ba mức xác nhận bằng chứng

- **Tài liệu hệ thống:** mô tả schema, định nghĩa khóa, luồng nạp và chính sách lưu trữ. Đây là giả định ban đầu, cần kiểm nghiệm.
- **Khảo sát dữ liệu thực (*profiling*):** đếm dòng, đếm giá trị duy nhất, null, nhóm bất thường, thời gian nhỏ nhất/lớn nhất.
- **Đối soát với nguồn kiểm soát:** so tổng đơn, tiền, sự kiện hoặc manifest chuyển giao theo cùng bộ lọc và cùng thời điểm chốt.

Không khẳng định “nguồn đầy đủ 100%” chỉ từ việc câu lệnh SQL trả về một số dòng hoặc một ngày mới nhất. Phải biết **tổng thể kỳ vọng** là gì và chứng cứ nào chứng minh nó.

## 3. Xác định khóa: định danh đúng thực thể và bản ghi

### 3.1. Phân biệt các loại khóa

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Khóa tự nhiên (*natural/business key*)** | Mã có ý nghĩa trong nghiệp vụ, do hệ nguồn phát hành | Mã đơn hàng của một cửa hàng |
| **Khóa ghép (*composite key*)** | Tập nhiều trường mới xác định duy nhất bản ghi | System ID + Order ID; Order ID + Line No |
| **Khóa kỹ thuật (*surrogate key*)** | Khóa do kho dữ liệu tạo ra, không mang ý nghĩa nghiệp vụ | CustomerKey = 50217 |
| **Khóa ngoại (*foreign key*)** | Liên kết bản ghi tới thực thể hoặc bảng cha | order_lines.order_id → orders.order_id |
| **Khóa sự kiện (*event ID*)** | Định danh một lần phát sinh, kể cả nhiều sự kiện thuộc một thực thể | Refund ID, Payment Attempt ID |

**Order ID** có thể là duy nhất trong một hệ thống, nhưng không nhất thiết duy nhất khi gộp dữ liệu hai công ty con hoặc hai nền tảng. Khi đó cần khóa ghép **Source System + Order ID** hoặc quy tắc ánh xạ khóa toàn cục. Không dùng một mã trùng chuỗi ở hai nguồn để khẳng định là cùng giao dịch.

**Customer ID** của CRM cũng không mặc nhiên tương đương Customer ID của hệ thống bán hàng. Muốn gộp hai nguồn phải có cơ chế mapping/identity resolution được kiểm chứng; số điện thoại hoặc email không luôn là khóa ổn định, duy nhất hay đủ quyền sử dụng.

### 3.2. Khóa phụ thuộc grain

| Bảng | Một dòng đại diện cho | Khóa dự kiến |
|---|---|---|
| **orders** | Một đơn hàng | (source_system, order_id) |
| **order_lines** | Một dòng hàng của một đơn | (source_system, order_id, line_no), hoặc line_id nếu thực sự duy nhất |
| **payments** | Một lần thanh toán/giao dịch | (source_system, payment_id) |
| **refunds** | Một lần hoàn tiền | (source_system, refund_id) |
| **order_daily_snapshot** | Trạng thái một đơn tại một ngày chốt | (source_system, order_id, snapshot_date) |
| **sales_daily_by_channel** | Một tổng hợp theo ngày và kênh | (business_date, channel_id) cộng thêm các chiều khác nếu có |

Cùng một Order ID lặp ở bảng **order_lines** là chuyện bình thường vì đơn có nhiều dòng hàng; lặp Order ID trong bảng **orders** có grain “một dòng/đơn” mới là dấu hiệu cần kiểm tra. Không đặt quy tắc duy nhất cho từng cột khi thực tế grain đòi hỏi **khóa ghép**.

### 3.3. Kiểm tra khóa bằng SQL

Ví dụ SQL minh họa cho bảng có grain một dòng/đơn và Order ID được bảo đảm duy nhất trong một nguồn:

~~~sql
-- Mã đơn rỗng
SELECT COUNT(*) AS missing_order_id
FROM orders
WHERE order_id IS NULL;

-- Mã đơn trùng tại grain đã cam kết
SELECT order_id, COUNT(*) AS n
FROM orders
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

Nếu kho dữ liệu lưu nhiều nguồn hoặc nhiều phiên bản snapshot, phải thêm **source_system**, **snapshot_date** hoặc trường khóa tương ứng khi GROUP BY. Truy vấn không trả dòng trùng **chưa đủ** chứng minh khóa ổn định: cần xem phạm vi thời gian, thay đổi định danh và giá trị rỗng.

Kiểm tra dòng con không tìm thấy đơn cha:

~~~sql
SELECT l.order_id, COUNT(*) AS missing_parent_lines
FROM order_lines AS l
LEFT JOIN orders AS o
  ON l.order_id = o.order_id
WHERE o.order_id IS NULL
GROUP BY l.order_id;
~~~

Truy vấn giả định Order ID duy nhất trên toàn bộ các bảng. Nếu dữ liệu nhiều nguồn, bổ sung **source_system** vào điều kiện join. Dòng mồ côi (*orphan*) có thể do lỗi khóa, dữ liệu đến trễ, thiếu độ bao phủ hoặc chính sách lưu trữ khác nhau; cần điều tra trước khi xóa.

## 4. Xác định mức chi tiết (*grain*) và lực lượng bản ghi

### 4.1. Viết một câu mô tả cho từng bảng

Phát biểu grain tốt: **“Mỗi dòng là một lần hoàn tiền đã được tạo, định danh bằng Refund ID, cho một Order ID; một đơn có thể có nhiều lần hoàn.”**

Phát biểu chưa đủ: **“Bảng dữ liệu hoàn tiền.”**

Cần phân biệt:

- **Transaction fact:** một dòng cho mỗi giao dịch/sự kiện, như một lần thanh toán hoặc hoàn tiền.
- **Periodic snapshot fact:** một dòng cho mỗi tổ hợp thực thể × kỳ chụp, như tồn kho theo kho × SKU × cuối ngày.
- **Accumulating snapshot:** một dòng cho mỗi quy trình nghiệp vụ, được cập nhật khi đi qua các mốc, như một đơn từ tạo đến giao.
- **Dimension hiện tại:** một dòng cho mỗi thực thể, chứa trạng thái mới nhất, như hồ sơ sản phẩm hiện thời.
- **Dimension có lịch sử:** nhiều dòng cho một thực thể ở các khoảng hiệu lực khác nhau.
- **Bảng tổng hợp:** một dòng cho mỗi tổ hợp chiều đã chọn, như ngày × kênh; mất khả năng drill-down tới từng đơn nếu không giữ dữ liệu chi tiết riêng.

Một bảng có thể gọi là “Orders” nhưng thực tế là **event log** với nhiều trạng thái của cùng đơn. Tên bảng không quyết định grain; **dữ liệu và hợp đồng nguồn** mới quyết định.

### 4.2. Quan hệ 1:1, 1:N, N:M và nguy cơ nhân dòng

Giả sử một đơn có **hai dòng hàng** và **hai lần hoàn tiền**:

~~~mermaid
flowchart LR
    O["Order O101: 1 đơn"] --> L["Order Lines: 2 dòng"]
    O --> R["Refunds: 2 sự kiện"]
~~~

- Nối orders với order_lines theo Order ID tạo **2 dòng** cho O101.
- Nối orders với refunds theo Order ID tạo **2 dòng** cho O101.
- Nối cả hai bảng con trực tiếp với nhau qua Order ID có thể tạo **2 × 2 = 4 dòng** cho riêng O101, làm nhân số tiền hoặc số lượng.

Để báo cáo tiền thanh toán theo đơn, hãy **tổng hợp dòng hàng và hoàn tiền về một dòng/đơn trước khi join**, hoặc dùng các fact riêng và measure phù hợp. Hàm **COUNT(DISTINCT Order ID)** có thể cứu chỉ số đếm đơn trong một số trường hợp, nhưng **không sửa được SUM(Paid Amount)** đã nhân bản.

### 4.3. Khả năng cộng gộp của thước đo

| Thước đo | Cách tổng hợp thường đúng | Điều kiện |
|---|---|---|
| Tiền theo từng giao dịch độc lập | **SUM** | Không có dòng nhân bản, cùng đồng tiền/quy tắc |
| Số đơn | **COUNT DISTINCT Order ID** hoặc đếm bảng grain một dòng/đơn | Phải thống nhất trạng thái và nguồn |
| Tỷ lệ chuyển đổi | **Tổng đơn ÷ tổng phiên** | Tử/mẫu số đồng nhất; không AVG tỷ lệ từng nhóm |
| Tồn kho cuối ngày | Lấy **số dư tại mốc chốt**, có thể SUM theo SKU/kho | Không cộng snapshot qua nhiều ngày |
| Số khách hoạt động | **COUNT DISTINCT Customer ID** trong phạm vi kỳ | Không cộng số khách từng ngày thành số khách tháng |

Bảng tổng hợp ngày × kênh phù hợp để xem xu hướng doanh thu, nhưng không đủ để trả lời “đơn nào bị hoàn hai lần” nếu đã mất khóa đơn và sự kiện hoàn. **Grain quyết định câu hỏi nào dữ liệu trả lời được.**

## 5. Đánh giá độ bao phủ (*coverage*) theo đúng tổng thể

### 5.1. Các chiều độ bao phủ

Độ bao phủ không chỉ là “có dữ liệu từ năm nào”. Cần xét:

| Chiều | Câu hỏi | Ví dụ khoảng thiếu |
|---|---|---|
| **Thời gian** | Từ ngày nào đến ngày nào, có thiếu ngày/giờ không? | Không có dữ liệu cuối tuần vì job bị lỗi |
| **Kênh/nguồn** | Web, app, cửa hàng, đối tác đã được nạp đủ chưa? | Chưa kết nối đơn từ đại lý |
| **Địa lý/tổ chức** | Đủ chi nhánh, khu vực, công ty con không? | Chi nhánh mới chưa triển khai tích hợp |
| **Trạng thái nghiệp vụ** | Có đơn hủy, hoàn, đang xử lý hoặc chỉ đơn thành công? | Bảng chỉ giữ đơn đã thanh toán |
| **Trường/thuộc tính** | Trường bắt buộc có dữ liệu ở mọi phân khúc không? | Channel ID bị null ở một bản phát hành |
| **Lịch sử và lưu giữ** | Có đủ quá khứ để so sánh cùng kỳ không? | API chỉ trả 90 ngày gần nhất |
| **Độ trễ/cập nhật** | Kỳ mới nhất đã hoàn tất chưa? | Dữ liệu ngày D chỉ đầy đủ sau D+2 |
| **Phạm vi quyền truy cập** | Người dùng nhận được toàn bộ tập hợp họ cần và được phép xem không? | Quyền theo vùng loại một số chi nhánh |

**Không có dòng** có thể có nhiều nghĩa: thực sự không có giao dịch, nguồn chưa gửi dữ liệu, dữ liệu đã bị lọc hoặc tài khoản không có quyền. Dashboard chỉ được hiển thị **0** khi đã kiểm tra được nguồn/kỳ đủ điều kiện và thật sự không phát sinh giao dịch; nếu chưa biết, nên hiển thị **chưa có dữ liệu / chưa xác nhận**.

### 5.2. Định lượng coverage bằng mẫu số được xác định

Giả sử luồng nạp dự kiến có **8 phân vùng ngày × nguồn** trong một đợt, nhưng chỉ nhận đủ **7 phân vùng** theo manifest từ hệ nguồn:

**Coverage phân vùng = 7 / 8 × 100% = 87,5%.**

Con số 87,5% chỉ nói rằng **87,5% phân vùng kỳ vọng đã nhận đủ**, **không** chứng minh có 87,5% số đơn hoặc 87,5% doanh thu. Nếu phân vùng còn thiếu là ngày khuyến mãi lớn, phần doanh thu thiếu có thể cao hơn nhiều.

Với số dòng, có thể dùng:

**Coverage bản ghi = số bản ghi hợp lệ đã đối soát / số bản ghi kỳ vọng từ nguồn kiểm soát × 100%.**

Tỷ lệ này chỉ có ý nghĩa khi hai bên cùng **kỳ chốt, bộ lọc, grain và định nghĩa hợp lệ**. Nếu nguồn kiểm soát cũng thiếu dữ liệu, kết quả vẫn mang bất định. Ghi cả **mẫu số, phương pháp lấy mẫu số, ngày chốt và phạm vi**.

### 5.3. Phân biệt coverage, completeness, freshness và accuracy

- **Coverage:** nguồn phản ánh bao nhiêu phần của tổng thể nghiệp vụ cần báo cáo?
- **Completeness:** trong tập dữ liệu thuộc phạm vi, bản ghi/trường bắt buộc có đủ không?
- **Freshness:** độ mới của dữ liệu so với thời điểm dùng và cam kết cập nhật.
- **Accuracy:** giá trị có phản ánh đúng thực tế/nguồn chuẩn hay không?
- **Consistency:** định nghĩa và giá trị có thống nhất giữa nguồn, kỳ và hệ thống không?

Ví dụ, bảng có **100% bản ghi có Order ID** (*completeness* theo trường) vẫn có thể **thiếu 20% đơn từ kênh đối tác** (*coverage*) và dùng tỷ giá sai (*accuracy*). Không coi một tỷ lệ chất lượng là đại diện cho mọi khía cạnh.

### 5.4. Ma trận coverage trước khi ra mắt báo cáo

Một cách kiểm tra thực tế là lập lưới **ngày × kênh × trạng thái** rồi đối chiếu số dòng và giá trị với nguồn. Bảng minh họa:

| Ngày | Kênh | Trạng thái nhận dữ liệu | Đủ điều kiện lên báo cáo chính thức? |
|---|---|---|---|
| Ngày D−2 | Web | Đã nhận, đã đối soát | Có |
| Ngày D−2 | App | Đã nhận, đã đối soát | Có |
| Ngày D−1 | Web | Đã nhận, chờ đối soát | Chưa |
| Ngày D−1 | App | Chưa nhận đủ | Chưa |

Nếu dashboard tổng hợp cả D−1 như kỳ hoàn chỉnh, kết quả dễ thấp giả tạo. Cần **watermark** hoặc cờ “kỳ đã khóa số liệu”, phân biệt dữ liệu tạm thời và dữ liệu chính thức. Không tự ấn định rằng D−2 luôn hoàn chỉnh; điều đó phụ thuộc SLA và quy tắc nghiệp vụ thực tế.

## 6. Xác định lịch sử: nguồn có thể trả lời “tại thời điểm đó biết gì”?

### 6.1. Các loại thời gian thường bị nhầm

| Trường thời gian | Ý nghĩa | Dùng khi nào |
|---|---|---|
| **Event time** | Thời điểm sự kiện xảy ra ngoài thực tế | Phân tích hành vi, thời gian đặt hàng |
| **Business/recognition time** | Thời điểm nghiệp vụ được tính vào kỳ KPI | Doanh thu theo ngày thanh toán hoặc giao hàng |
| **Updated at** | Lần cuối bản ghi bị thay đổi ở nguồn | Kiểm tra biến động bản ghi, đồng bộ |
| **Ingested at** | Thời điểm pipeline nhận/lưu bản ghi | Đánh giá độ trễ, replay và lỗi nạp |
| **Valid from/to** | Khoảng thời gian một giá trị đúng trong nghiệp vụ | Giá sản phẩm, vùng quản lý, phân khúc khách theo thời gian |
| **Recorded/system from/to** | Khoảng thời gian hệ thống lưu và “biết” một phiên bản | Tái hiện báo cáo như được nhìn thấy tại mốc quá khứ |
| **Snapshot/as-of time** | Mốc trạng thái hoặc dữ liệu được chốt để tính | Tái hiện số báo cáo đã công bố |

Ví dụ, một đơn được đặt ngày **01/05**, thanh toán ngày **02/05**, sự kiện hoàn được xác nhận ngày **06/05**, nhưng bản ghi hoàn được nạp ngày **07/05**. “Doanh thu ngày nào?” phải theo **định nghĩa KPI**, không tự chọn cột timestamp dễ dùng nhất.

Nhiều hệ thống chỉ lưu một cột **updated_at** và thay thế dữ liệu cũ. Trong trường hợp đó, **không thể mặc nhiên tái hiện trạng thái lịch sử** chỉ vì biết thời điểm cập nhật gần nhất.

### 6.2. Những cách nguồn lưu lịch sử

| Cách lưu | Giữ được gì? | Giới hạn và kiểm tra |
|---|---|---|
| **Current-state overwrite / Type 1** | Giá trị mới nhất của thực thể | Không truy lại giá trị cũ nếu thiếu audit log/snapshot |
| **Append-only event log** | Các sự kiện đã phát sinh | Cần event ID, thứ tự/timestamp, xử lý trùng và sửa sai |
| **CDC (Change Data Capture)** | Lần thêm/sửa/xóa từ nguồn, tùy cơ chế | Cần thứ tự thay đổi, checkpoint, xử lý retry và delete |
| **Periodic snapshot** | Trạng thái tại từng mốc chụp | Không biết chính xác mọi biến động **giữa** hai snapshot |
| **SCD Type 2** | Phiên bản thuộc tính theo khoảng hiệu lực | Cần ngày bắt đầu/kết thúc đúng, không chồng lấn cùng thực thể |
| **Versioned/bitemporal data** | Hiệu lực nghiệp vụ và thời gian hệ thống ghi nhận | Phức tạp hơn nhưng hữu ích cho tái hiện dữ liệu “biết vào lúc nào” |

Trong **SCD Type 2**, mỗi phiên bản của một khách hàng có một khóa kỹ thuật khác nhưng cùng Customer ID nghiệp vụ, kèm khoảng hiệu lực:

| Customer ID | CustomerKey | Phân khúc | valid_from | valid_to |
|---|---:|---|---|---|
| C10 | 501 | Standard | 2026-01-01 | 2026-05-10 |
| C10 | 742 | Premium | 2026-05-10 | 9999-12-31 |

Quy ước khoảng nửa mở **[valid_from, valid_to)**: tại ngày **10/05**, phiên bản Premium có hiệu lực; phiên bản Standard không còn hiệu lực. Nếu join fact ngày 09/05 với phiên bản Premium chỉ vì nó “hiện tại”, báo cáo phân khúc lịch sử bị sai. Cần join theo **khóa nghiệp vụ + khoảng hiệu lực của sự kiện**, hoặc lưu đúng surrogate key của phiên bản tại thời điểm phát sinh.

### 6.3. Lưu lịch sử “đúng thời điểm” và “biết tại thời điểm đó”

Hai câu hỏi khác nhau:

1. **“Kết quả cho kỳ M theo thông tin đã được chốt tại T là bao nhiêu?”** → dùng **snapshot/as-of T**, cùng version định nghĩa KPI.
2. **“Kết quả đúng nhất cho kỳ M sau khi có dữ liệu sửa muộn là bao nhiêu?”** → có thể tính lại bằng dữ liệu hiện tại, tùy chính sách hồi tố.

Chênh lệch giữa hai câu trả lời **không tự động là lỗi**. Nếu có hoàn tiền hoặc giao dịch được ghi nhận trễ, kỳ M có thể được tính lại theo quy định. Cần lưu metadata để người đọc biết **đó là số đã công bố tại T hay số đã điều chỉnh về sau**.

Để tái hiện được báo cáo cũ, thông thường cần lưu: **version định nghĩa KPI + phạm vi dữ liệu + quy tắc xử lý kỳ + snapshot/watermark + phiên bản dữ liệu hoặc nhật ký biến động**. Nếu nguồn xóa lịch sử sau 30 ngày nhưng báo cáo yêu cầu so hai năm, phải thiết kế lưu trữ hoặc thống nhất giới hạn ngay từ đầu.

### 6.4. Bản ghi đến muộn, trùng, xóa và sửa

- **Late arrival:** event xảy ra hôm trước nhưng pipeline nhận sau; cần phân biệt ngày sự kiện và ngày nạp.
- **Retry/duplicate event:** nguồn gửi lại cùng Event ID; ingestion phải có quy tắc **idempotent** để tránh cộng tiền lần hai.
- **Update/correction:** giao dịch được điều chỉnh; phải quyết định ghi đè, lưu phiên bản hay phát sinh sự kiện bù trừ.
- **Delete/tombstone:** bản ghi đã bị xóa ở nguồn; pipeline chỉ nhận upsert mà không nhận delete có thể giữ dữ liệu đã hết hiệu lực.
- **Backfill:** nạp lại dữ liệu quá khứ; phải đối soát mốc nạp, lịch sử và tác động tới KPI trước khi phát hành.
- **Retention:** thời hạn tồn tại của dữ liệu ở mỗi lớp; phải tuân thủ chính sách lưu giữ và bảo vệ dữ liệu, không giữ vô hạn chỉ để tiện phân tích.

Mỗi cách xử lý ảnh hưởng tới **khóa, grain, coverage và history**. Ví dụ một sự kiện gửi lại làm khóa bị trùng; một bảng chỉ giữ trạng thái hiện tại làm lịch sử bị mất; một luồng không nhận delete khiến coverage có vẻ đầy đủ nhưng chứa bản ghi không còn hợp lệ.

## 7. Tình huống thực hành: đối soát đơn, dòng hàng và hoàn tiền

Giả định một doanh nghiệp có **bốn đơn** trong hai ngày **01–02/05/2026**, tất cả mốc thời gian dưới đây theo **UTC+07**. Bộ dữ liệu chỉ mô tả **hai ngày này**; không thể suy rằng nó bao phủ toàn bộ tháng 5 hoặc mọi kênh của doanh nghiệp.

### 7.1. Nguồn A: đơn hàng, grain một dòng/đơn

| Order ID | Ngày thanh toán | Kênh | Trạng thái | Số tiền đơn sau giảm (VND) |
|---|---|---|---|---:|
| O101 | 01/05/2026 | WEB | PAID | 500.000 |
| O102 | 01/05/2026 | APP | PAID | 300.000 |
| O103 | 02/05/2026 | WEB | PAID | 200.000 |
| O104 | — | APP | CANCELLED | 400.000 |

Quy ước ví dụ: Order ID là duy nhất trong phạm vi nguồn này; **O104 chưa thanh toán và không tính vào KPI doanh thu đã thanh toán**. Không coi dòng 400.000 VND của đơn hủy là tiền thực thu.

### 7.2. Nguồn B: dòng hàng, grain một dòng/đơn × dòng hàng

| Line ID | Order ID | Thành tiền dòng (VND) |
|---|---|---:|
| L01 | O101 | 350.000 |
| L02 | O101 | 150.000 |
| L03 | O102 | 300.000 |
| L04 | O103 | 200.000 |
| L05 | O104 | 400.000 |

Bảng có **5 dòng hàng** nhưng chỉ **4 đơn**. Tổng hai dòng của O101 là **500.000 VND**, khớp với tiền đơn ở bảng A. Bảng B có đủ dữ liệu để phân tích cấu phần hàng, nhưng cần quyết định xử lý đơn hủy khi tính doanh thu.

### 7.3. Nguồn C: hoàn tiền, grain một dòng/sự kiện hoàn

| Refund ID | Order ID | Ngày xác nhận | Trạng thái | Tiền hoàn (VND) |
|---|---|---|---|---:|
| RF01 | O101 | 03/05/2026 | CONFIRMED | 100.000 |
| RF02 | O101 | 06/05/2026 | CONFIRMED | 50.000 |

Giả sử không có khoản hoàn khác, cả hai Refund ID đều duy nhất và gắn đúng một đơn đã thanh toán. Với ví dụ này, **tiền hoàn quy về kỳ thanh toán của đơn gốc**, không phân vào ngày xác nhận hoàn.

Ta xét hai snapshot:

- **T1 = 04/05/2026 00:00 UTC+07**: chỉ RF01 đã được xác nhận tính đến mốc này.
- **T2 = 07/05/2026 00:00 UTC+07**: cả RF01 và RF02 đã được xác nhận tính đến mốc này.

Giả định các sự kiện được nạp trước mốc snapshot tương ứng và không có điều chỉnh khác.

### 7.4. Tính đúng và chỉ ra lỗi grain

Chỉ lấy đơn **PAID** trong hai ngày:

| Chỉ số | Phép tính | Kết quả |
|---|---|---:|
| Số đơn đã thanh toán | O101, O102, O103 | **3 đơn** |
| Tổng thanh toán sau giảm giá | 500.000 + 300.000 + 200.000 | **1.000.000 VND** |
| Hoàn xác nhận đến T1 | RF01 | **100.000 VND** |
| **Số tiền sau hoàn tại T1** | 1.000.000 − 100.000 | **900.000 VND** |
| Hoàn xác nhận đến T2 | RF01 + RF02 | **150.000 VND** |
| **Số tiền sau hoàn tại T2** | 1.000.000 − 150.000 | **850.000 VND** |

Nếu join trực tiếp bảng A với bảng B rồi **SUM(orders.paid_amount)** trên đơn PAID, dòng O101 bị lặp **hai lần**:

**500.000 × 2 + 300.000 + 200.000 = 1.500.000 VND** — **sai 500.000 VND** so với 1.000.000 VND thực tế theo nguồn A.

Nếu join trực tiếp A với B và C đồng thời, riêng O101 có **2 dòng hàng × 2 lần hoàn = 4 dòng sau join**. Cộng tiền hoàn cũng có thể bị nhân bởi số dòng hàng. Đây là lý do không dùng cách nối nhiều fact một-nhiều rồi cộng số tiền tùy ý.

### 7.5. Mẫu SQL tổng hợp sự kiện trước khi nối

Giả sử bảng **orders** có các cột order_id, paid_at, status, paid_amount; bảng **refunds** có refund_id, order_id, confirmed_at, refund_status, refund_amount. Các timestamp trong ví dụ đã được chuẩn hóa để so sánh theo **UTC+07**; khi triển khai thật phải xử lý múi giờ đúng với kiểu dữ liệu và hệ quản trị.

~~~sql
-- Kỳ thanh toán: [01/05/2026, 03/05/2026)
-- Snapshot: dữ liệu hoàn đã xác nhận trước 07/05/2026 00:00
WITH refund_by_order AS (
    SELECT
        order_id,
        SUM(refund_amount) AS refunded_amount
    FROM refunds
    WHERE refund_status = 'CONFIRMED'
      AND confirmed_at < TIMESTAMP '2026-05-07 00:00:00'
    GROUP BY order_id
)
SELECT
    COUNT(*) AS paid_order_count,
    SUM(o.paid_amount) AS paid_total,
    SUM(o.paid_amount - COALESCE(r.refunded_amount, 0)) AS net_after_refund
FROM orders AS o
LEFT JOIN refund_by_order AS r
    ON o.order_id = r.order_id
WHERE o.status = 'PAID'
  AND o.paid_at >= TIMESTAMP '2026-05-01 00:00:00'
  AND o.paid_at <  TIMESTAMP '2026-05-03 00:00:00';
~~~

Kết quả kỳ vọng tại **T2**: **paid_order_count = 3**, **paid_total = 1.000.000**, **net_after_refund = 850.000** (VND). Để tính theo T1, đổi mốc **confirmed_at** thành **04/05/2026 00:00**; kết quả còn **900.000 VND**.

Điều kiện để truy vấn đúng: Order ID không trùng trong orders; refund_by_order có tối đa một dòng cho mỗi Order ID; mọi khoản hoàn gắn đúng đơn; cùng đơn vị tiền tệ, và các sự kiện tương ứng thực sự có mặt ở snapshot. Nếu chưa có snapshot lịch sử hoặc dữ liệu bị ghi đè, chạy lại truy vấn sau này với một ngưỡng **confirmed_at** cũ **không đủ** chứng minh đã tái hiện chính xác “những gì hệ thống biết tại T1”.

**Đối soát riêng bảng dòng hàng:** nhóm line_amount theo Order ID rồi so với paid_amount của bảng A; không nối bảng hoàn vào kiểm tra đó nếu không có lý do. Nếu tổng dòng hàng khác tổng đơn, cần xem xét chiết khấu phân bổ, vận chuyển, thuế và quy tắc giá trước khi gọi đó là lỗi.

## 8. Quy trình profiling thực tế trước khi thiết kế dashboard

Một vòng đánh giá nguồn có thể thực hiện theo thứ tự sau.

### Bước 1: Xác định KPI và tập đối tượng

Ghi cụ thể: “Số đơn đã thanh toán và số tiền sau hoàn của đơn thanh toán trong ngày 01–02/05/2026, theo snapshot T2, theo kênh WEB/APP”. Đây là **phạm vi yêu cầu**, khác với phạm vi dữ liệu nguồn có thể cung cấp.

### Bước 2: Ghi grain và khóa cho từng bảng

Xác nhận orders một dòng/đơn; order_lines một dòng/dòng hàng; refunds một dòng/lần hoàn. Dùng các truy vấn kiểm tra tính duy nhất và null cho đúng tập khóa.

Ví dụ trên các bảng nguồn thật, kiểm tra **khóa ghép** nếu Order ID chỉ duy nhất trong một source_system:

~~~sql
SELECT source_system, order_id, COUNT(*) AS n
FROM orders
GROUP BY source_system, order_id
HAVING COUNT(*) > 1;
~~~

Không suy rằng một khóa “unique” từ kết quả 30 ngày gần đây sẽ luôn unique trong lịch sử vài năm hoặc ở nguồn mới sáp nhập.

### Bước 3: Kiểm tra cardinality và đối soát theo grain

Đếm số dòng bảng con trên mỗi Order ID, tìm orphan, giá trị âm hoặc số hoàn vượt tiền thanh toán. Xem **kỳ, kênh, trạng thái** khi đối chiếu tổng; đối chiếu cả tiền và số bản ghi, không chỉ nhìn một tổng cộng.

### Bước 4: Lập ma trận độ bao phủ và độ trễ

Liệt kê những kênh/kỳ/trạng thái kỳ vọng, nguồn nào cung cấp, thời điểm nguồn hoàn tất và những khoảng trống đã biết. Ghi thời điểm **last successful ingestion**, **last complete business period**, độ trễ cho phép và lý do thiếu. Một pipeline chạy thành công không chứng minh tất cả kênh đều đã gửi dữ liệu.

### Bước 5: Xác minh chính sách lịch sử

Hỏi hệ nguồn: có xóa bản ghi? Cập nhật trạng thái bằng overwrite? Có audit/CDC? Giữ snapshot bao lâu? Khi tính lại lịch sử có cần backfill? Mốc hiệu lực và quy tắc phân kỳ là gì? Thử tái tạo báo cáo theo một **as-of** đã lưu để biết khả năng replay.

### Bước 6: Chốt hợp đồng nguồn (*source contract*)

Cùng người sở hữu dữ liệu thống nhất schema, khóa, grain, kỳ bao phủ, quy tắc điều chỉnh, kỳ chốt, SLA, chất lượng, truy cập và cách thông báo thay đổi. Gắn hồ sơ này với KPI và báo cáo sử dụng nguồn.

### Bước 7: Tự động hóa các kiểm tra trọng yếu

Các cảnh báo hữu ích gồm **khóa trùng/null**, **orphan**, thiếu phân vùng, độ trễ vượt SLA, thay đổi schema, số tiền chênh với nguồn kiểm soát và bản ghi backfill làm đổi số đã công bố. Cảnh báo cần có người nhận và cách xử lý rõ ràng.

## 9. Đưa kiểm soát nguồn vào Excel, Power BI, Tableau và Looker

| Công cụ/lớp triển khai | Việc cần làm | Điểm dễ sai |
|---|---|---|
| **Excel / Power Query** | Kiểm tra mã trùng, giá trị rỗng, đối soát dòng; ghi kỳ chốt và nguồn trích xuất trong bảng điều khiển | VLOOKUP/XLOOKUP trên khóa không duy nhất chọn nhầm dòng; SUMIFS cộng nguồn đã trùng |
| **Power BI** | Thiết kế quan hệ đúng cardinality; dùng dimension/fact theo grain, kiểm tra filter và measure; hiện thời điểm làm mới | Quan hệ nhiều-nhiều hoặc bidirectional filter thiếu kiểm soát dẫn tới nhân/lọc sai |
| **Tableau** | Xác định grain từng bảng và ý nghĩa của quan hệ/join; kiểm tra phép tổng hợp và row-level detail | Join vật lý các bảng 1:N rồi SUM measure cấp đơn |
| **Looker** | Định nghĩa khóa và quan hệ trong semantic layer, kiểm tra số liệu khi join nhiều bảng và bộ lọc | Khai báo primary key/relationship khác grain thực tế |
| **Pipeline/kho dữ liệu** | Lưu kiểm tra chất lượng, watermark, bản ghi lỗi, CDC/snapshot và metadata lineage | Một job “thành công” nhưng nhận thiếu phạm vi hoặc xóa mất lịch sử |

Không phụ thuộc vào tính năng chống nhân bản của một công cụ để thay cho **mô tả grain và kiểm tra khóa**. Trong mọi công cụ, báo cáo nên hiển thị **ngày dữ liệu chốt**, **phạm vi được bao phủ** và trạng thái **chính thức/tạm thời** khi điều đó ảnh hưởng tới quyết định.

### Mẫu hồ sơ nguồn ngắn có thể áp dụng

| Trường | Ví dụ điền |
|---|---|
| Source ID | SRC_ORDERS |
| Nghiệp vụ | Đơn hàng bán trực tiếp |
| Chủ dữ liệu | Chủ hệ thống đơn hàng |
| Grain | Một dòng cho một Order ID trong một source_system |
| Khóa | source_system + order_id |
| Phạm vi | WEB/APP; bao gồm PAID và CANCELLED; chưa xác nhận nguồn đối tác |
| Thời gian | paid_at theo múi giờ thống nhất; ingested_at để giám sát nạp |
| Lịch sử | Chưa xác minh có giữ phiên bản trạng thái cũ; **cần kiểm tra trước khi dùng KPI theo lịch sử** |
| Độ bao phủ | Phải đối soát theo ngày × kênh × trạng thái |
| Kiểm soát | Trùng khóa, null paid_at ở PAID, orphan, tổng tiền và thời điểm khóa sổ |
| Quyết định | Chỉ dùng làm nguồn KPI đã thanh toán sau khi đối soát đầy đủ |

Trong hồ sơ thật, **“chưa xác minh” là trạng thái hợp lệ** và nên có người chịu trách nhiệm xác minh. Không tự điền “đầy đủ” chỉ để hoàn tất checklist.

## 10. Những sai lầm dễ gặp và cách tránh

| Sai lầm | Biểu hiện | Hành động sửa |
|---|---|---|
| Coi Order ID là khóa duy nhất ở bảng dòng hàng | Một đơn xuất hiện nhiều dòng và bị gọi nhầm là trùng | Xác định đúng grain và khóa dòng |
| Nối hai bảng fact 1:N trực tiếp rồi SUM | Doanh thu/hoàn tiền bị nhân | Tổng hợp về grain chung hoặc dùng mô hình đo riêng |
| Đếm đủ số cột rồi tuyên bố nguồn đủ dữ liệu | Báo cáo bỏ sót kênh hoặc ngày | Lập mẫu số coverage và đối soát với nguồn kỳ vọng |
| Biến **NULL/không nhận dữ liệu** thành **0** | Tín hiệu hoạt động giảm giả tạo | Phân biệt “không phát sinh” và “chưa xác nhận” |
| Coi MAX(ingested_at) là bằng chứng kỳ đã đầy đủ | Một dòng mới che các phân vùng còn thiếu | Dùng watermark, manifest và đối soát theo phân vùng |
| Dùng trạng thái hiện tại để báo cáo lịch sử | Đơn hủy hôm nay làm thay đổi báo cáo tháng trước | Chốt chính sách event/snapshot và version |
| Chỉ lưu updated_at, không lưu giá trị cũ | Không biết trạng thái nguồn vào thời điểm quyết định | CDC, snapshot hoặc nguồn audit theo yêu cầu |
| Không xử lý refund/payment retry | Tiền được cộng hai lần | Khóa sự kiện, idempotency, đối soát |
| Join SCD Type 2 chỉ bằng Customer ID | Một giao dịch khớp nhiều phiên bản khách | Dùng khóa surrogate đúng version hoặc khoảng hiệu lực |
| Gộp nguồn nhiều hệ thống không có source_system | Hai đơn trùng mã bị coi là một | Khóa ghép hoặc mapping có kiểm chứng |
| Bỏ qua dữ liệu bị xóa ở nguồn | Warehouse giữ sự kiện không còn hiệu lực | Theo dõi delete/tombstone theo chính sách |

## 11. Bài tập tự luyện

Dùng **duy nhất bộ dữ liệu O101–O104, L01–L05 và RF01–RF02 ở mục 7** cùng hai mốc T1/T2 đã quy định.

**Câu 1.** Xác định grain và khóa của ba bảng orders, order_lines, refunds. Vì sao Order ID không thể là khóa duy nhất của order_lines?

**Câu 2.** Tính số đơn đã thanh toán, tổng tiền đã thanh toán, số tiền sau hoàn tại **T1** và **T2**. Nêu lý do khiến hai snapshot khác nhau.

**Câu 3.** Nếu nối orders (đã lọc PAID) với order_lines rồi SUM(paid_amount), nhận được bao nhiêu? Lỗi này phát sinh ở grain nào?

**Câu 4.** Nếu muốn khẳng định nguồn bao phủ **toàn bộ tháng 5/2026, mọi kênh**, cần thêm những bằng chứng gì? Vì sao dữ liệu mẫu hai ngày không đủ?

**Câu 5.** Nếu bảng orders chỉ lưu trạng thái hiện tại, không có lịch sử hoặc snapshot, liệu có thể tái hiện chính xác KPI “số đơn PAID theo trạng thái đã biết tại T1” bằng cách lọc paid_at hay không? Giải thích.

**Câu 6.** Một dimension khách hàng SCD Type 2 có C10 ở Standard đến trước 10/05 và Premium từ 10/05. Một đơn phát sinh ngày 09/05 phải gắn với phiên bản nào?

### Gợi ý tự đối chiếu

1. **orders:** một dòng/đơn, Order ID duy nhất trong nguồn mẫu; **order_lines:** một dòng/dòng hàng, Line ID duy nhất; **refunds:** một dòng/sự kiện hoàn, Refund ID duy nhất. O101 có hai dòng L01/L02, nên Order ID lặp hợp lệ trong order_lines.
2. **3 đơn PAID**; tổng tiền **1.000.000 VND**; tại T1 hoàn **100.000**, còn **900.000 VND**; tại T2 hoàn **150.000**, còn **850.000 VND**. RF02 chỉ được xác nhận trước T2.
3. **1.500.000 VND**, sai tăng **500.000 VND**, vì tiền cấp **đơn** bị lặp khi join sang grain **dòng hàng**.
4. Cần danh sách nguồn/kênh kỳ vọng, lịch sử ngày trong tháng, trạng thái, số dòng và tổng giá trị nguồn kiểm soát theo cùng định nghĩa, manifest/đối soát, thời điểm chốt và thông tin trễ. Hai ngày mẫu không chứng minh có dữ liệu các ngày và kênh còn lại.
5. **Không thể bảo đảm.** paid_at chỉ cho biết thời điểm thanh toán, không khôi phục được trạng thái mà hệ thống **đã biết tại T1** nếu bản ghi bị sửa/ghi đè; cần event/audit/snapshot hoặc lịch sử tương đương.
6. Phiên bản **Standard** có hiệu lực ngày 09/05 vì khoảng hiệu lực dùng quy ước **[valid_from, valid_to)**; không dùng Premium của hiện tại để gán ngược lịch sử.

### Checklist trước khi dùng một nguồn cho BI

- [ ] Có mô tả **một dòng là gì** và **khóa duy nhất** tại grain đó.
- [ ] Đã kiểm tra null/trùng khóa, orphan và quan hệ 1:1, 1:N hoặc N:M.
- [ ] Đã xác định quy tắc cộng gộp và chống nhân số đo khi join.
- [ ] Có phạm vi thời gian, kênh, trạng thái, tổ chức và đối tượng được bao gồm/loại trừ.
- [ ] Coverage được so với **tổng thể kỳ vọng**; không coi dữ liệu trễ hoặc thiếu là 0.
- [ ] Có mốc khóa kỳ, thời điểm sự kiện, xử lý/nghiệp vụ, ingestion và múi giờ.
- [ ] Đã biết nguồn lưu lịch sử theo overwrite, event, CDC, snapshot hay SCD.
- [ ] Có cách xử lý sự kiện muộn, retry, cập nhật, xóa và backfill.
- [ ] Có người sở hữu nguồn, lịch nạp, quyền truy cập và kiểm tra chất lượng.
- [ ] Dashboard/KPI ghi đúng phạm vi áp dụng, thời điểm dữ liệu và giới hạn diễn giải.

**Ghi nhớ:** Khóa trả lời **“bản ghi nào?”**, grain trả lời **“một dòng là gì?”**, coverage trả lời **“nguồn phản ánh bao nhiêu phần của thực tế cần đo?”**, và history trả lời **“có biết dữ liệu đã như thế nào tại thời điểm trước không?”**. Xác minh đủ bốn đặc tính là điều kiện nền để hệ thống BI đưa ra các báo cáo có thể đối soát và hỗ trợ quyết định kinh doanh đáng tin cậy.
