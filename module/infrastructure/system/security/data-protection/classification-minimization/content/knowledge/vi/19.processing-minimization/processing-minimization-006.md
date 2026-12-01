# Aggregate thay vì raw data – Tối thiểu hóa xử lý bằng dữ liệu tổng hợp

**Aggregate thay vì raw data** là nguyên tắc thiết kế luồng xử lý theo hướng **chỉ tạo, truyền và lưu kết quả tổng hợp đủ phục vụ mục đích**, thay vì sao chép hoặc cung cấp toàn bộ bản ghi gốc (raw records) cho các thành phần không cần xem dữ liệu chi tiết. Aggregation có thể là đếm số lượng, cộng doanh thu, tính tỷ lệ, trung bình, phân phối theo nhóm, hoặc xây dựng các chỉ số nghiệp vụ ở độ chi tiết được phê duyệt.

Ví dụ, nhóm vận hành muốn biết **mỗi tuần có bao nhiêu ticket giao hàng chậm theo khu vực**. Nếu mục đích chỉ là theo dõi xu hướng, nhóm này thường không cần email khách hàng, số điện thoại, địa chỉ đầy đủ, nội dung hội thoại hay file đính kèm. Một truy vấn tổng hợp được chạy **bên trong vùng dữ liệu có quyền truy cập phù hợp**, rồi trả về tuần, khu vực, loại lỗi và số lượng có thể đáp ứng mục đích với ít dữ liệu được chia sẻ hơn.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, nội dung này thuộc chương **Minimization xử lý**: kết nối kiểm kê và phân loại dữ liệu với mục đích xử lý, phạm vi chia sẻ, mức độ cần thiết của từng trường; từ đó thiết kế pipeline aggregate-first, giảm quyền đọc raw data, bảo vệ log và bản sao, lựa chọn retention, masking hoặc xóa khi thích hợp.

> **Nguyên tắc trung tâm:** nếu bài toán chỉ cần một **kết quả thống kê**, đừng chuyển cả **danh sách đối tượng** đến người hoặc hệ thống tiêu thụ chỉ để họ tự tính. Nhưng dữ liệu tổng hợp **không tự động ẩn danh**: độ chi tiết, nhóm nhỏ, nhiều truy vấn và khả năng liên kết với nguồn khác vẫn phải được đánh giá.

## 1. Vì sao xử lý raw data làm tăng bề mặt rủi ro?

Raw data là thông tin ở mức bản ghi hoặc sự kiện chi tiết, chẳng hạn một dòng đơn hàng, một ticket hỗ trợ, lịch sử truy cập, bản ghi thiết bị hoặc tài liệu người dùng gửi. Một bản ghi có thể chứa định danh trực tiếp (email, số điện thoại, tên), định danh gián tiếp (mã đơn, thời gian, khu vực) và trường tự do bất ngờ (nội dung ticket có thể chứa token, ảnh giấy tờ).

Khi một nhóm chỉ cần chỉ số tổng hợp nhưng được cấp raw data:

| Phần mở rộng không cần thiết | Ví dụ | Hậu quả |
| --- | --- | --- |
| **Thêm người có quyền đọc chi tiết** | Analyst tải toàn bảng ticket để đếm trạng thái | Quyền truy cập raw mở rộng vượt mục đích báo cáo. |
| **Thêm hệ thống chứa bản sao** | CSV được gửi qua email và nhập vào BI workspace | Khó quản lý nhãn, người nhận, TTL và xóa. |
| **Thêm trường nhạy cảm đi qua pipeline** | ETL lấy cả contactEmail và customerMessage | Tăng rủi ro log, lỗi, export, debug và lộ dữ liệu. |
| **Thêm cơ hội reuse ngoài mục đích** | Dataset phân tích được dùng tiếp cho marketing | Có thể vượt phạm vi được phê duyệt ban đầu. |
| **Thêm độ phức tạp retention** | Raw extract được giữ vô hạn trong notebook/test | Phải xử lý quyền, retention và các bản sao mới. |
| **Thêm rủi ro liên kết** | Mã khách hàng đi cùng địa điểm và timestamp chi tiết | Có thể nhận diện người từ dữ liệu tưởng không chứa tên. |

Một pipeline chỉ trả bảng thống kê có thể giúp giảm những rủi ro này. Tuy nhiên **raw source vẫn tồn tại** nếu còn phục vụ nghiệp vụ hoặc nghĩa vụ hợp lệ. Aggregate-first không thay quyền bảo vệ ở nguồn, cũng không tự xóa bản ghi gốc.

## 2. Phân biệt aggregation, projection, filtering và anonymization

Những kỹ thuật thường được kết hợp nhưng giải quyết các câu hỏi khác nhau.

| Kỹ thuật | Bản chất | Ví dụ | Giới hạn |
| --- | --- | --- | --- |
| **Projection** | Chỉ chọn trường cần thiết | Lấy issueType, resolvedAt, regionCode; bỏ email và free text | Vẫn có dữ liệu cấp bản ghi, có thể nhận diện qua liên kết. |
| **Row filtering** | Chỉ lấy bản ghi thuộc phạm vi cần | Chỉ ticket đã đóng trong một quý được duyệt | Tập kết quả vẫn có thể chứa raw records. |
| **Aggregation** | Tổng hợp nhiều bản ghi thành chỉ số theo nhóm | Đếm ticket theo tuần và vùng | Nhóm ít người hoặc truy vấn chồng lấn có thể tiết lộ dữ liệu. |
| **Generalization/bucketing** | Giảm độ chính xác của thuộc tính | Ngày thành tuần, tọa độ thành vùng rộng | Nhóm nhỏ vẫn có thể suy luận, nhất là khi kết hợp nguồn. |
| **Masking/redaction** | Che hoặc loại nội dung khỏi bản hiển thị/dẫn xuất | Email thành dạng che, bỏ nội dung ticket | Bản gốc có thể vẫn tồn tại; che không nhất thiết ẩn danh. |
| **Tokenization/pseudonymization** | Thay định danh bằng mã có thể liên kết | Thay customerId bằng scoped token | Nếu một token ổn định dùng nhiều nơi vẫn có khả năng theo dõi. |
| **Differential privacy** | Cơ chế ngẫu nhiên hóa có bảo đảm định lượng theo giả định rõ | Công bố thống kê có giới hạn ngân sách riêng tư | Cần thiết kế unit, độ nhạy, epsilon/delta, composition và utility. |
| **Anonymization** | Xử lý để giảm khả năng xác định chủ thể theo tiêu chí áp dụng | Phát hành tập kết quả đã qua đánh giá rủi ro | Không thể kết luận chỉ từ việc đã dùng GROUP BY. |

**Aggregation giảm mức chi tiết và khả năng truy cập raw**, nhưng không mặc nhiên là anonymization. Bảng “1 người mua sản phẩm X tại khu vực Y trong giờ Z” vẫn có thể tiết lộ thông tin về người đó nếu biết hoạt động của họ từ nguồn khác.

## 3. Bắt đầu từ câu hỏi nghiệp vụ, không từ bảng dữ liệu

Một lỗi thiết kế phổ biến là cấp quyền SELECT cho cả bảng rồi để nhóm phân tích tự thử nhiều phép tổng hợp. Thay vào đó, hãy biến yêu cầu báo cáo thành **đặc tả kết quả tối thiểu**.

### Sáu câu hỏi cần trả lời

1. **Quyết định nào cần được hỗ trợ?** Phân bổ nhân sự, theo dõi SLA, đánh giá chất lượng hay tối ưu vận hành?
2. **Chỉ số cụ thể là gì?** COUNT ticket, số đơn hoàn thành, tỷ lệ lỗi, thời gian xử lý trung bình?
3. **Đơn vị đo là gì?** Ticket, đơn hàng, lượt truy cập, khách hàng duy nhất hay giao dịch?
4. **Cần phân nhóm theo những chiều nào?** Tuần, khu vực rộng, loại lỗi; có thật cần giờ chính xác, mã bưu chính hay từng nhân viên?
5. **Cần cập nhật thường xuyên đến đâu?** Theo tháng, ngày, tuần hoặc gần thời gian thực; có thể dùng bản tổng hợp định kỳ?
6. **Ai là người nhận và dùng kết quả?** Bộ phận vận hành, dashboard nội bộ, bên thứ ba hay báo cáo công khai?

### Từ yêu cầu rộng đến đầu ra tối thiểu

| Yêu cầu ban đầu | Câu hỏi mục đích | Kết quả thay thế |
| --- | --- | --- |
| “Cho tôi mọi ticket đã đóng.” | Cần đánh giá số lỗi ở đâu? | Số ticket theo tuần, khu vực và issueType. |
| “Xuất mọi giao dịch để tính doanh thu.” | Cần tổng doanh thu hay kiểm tra từng giao dịch? | Doanh thu theo kỳ và nhóm sản phẩm; quy trình riêng cho đối soát chi tiết. |
| “Cần toàn bộ lịch sử truy cập để giám sát tải.” | Cần tải theo khoảng thời gian nào? | Request count và latency distribution theo time bucket. |
| “Dùng danh sách khách để xem tỷ lệ quay lại.” | Cần tỷ lệ tổng thể hoặc từng hồ sơ? | Cohort aggregates được phê duyệt, có đánh giá khả năng liên kết. |
| “Tải contactEmail để đếm khách hàng.” | Có cần email hay chỉ unique customer count? | COUNT(DISTINCT trustedCustomerRef) bên trong vùng tin cậy. |

Không phải tác vụ nào cũng có thể thay raw bằng aggregate. Điều tra một giao dịch cụ thể, xử lý yêu cầu của người dùng hoặc kiểm toán có căn cứ có thể cần một số dữ liệu cấp bản ghi. Khi đó áp dụng **truy cập chi tiết có giới hạn** theo purpose, phạm vi và thời hạn; không dùng ngoại lệ để mở raw cho mọi báo cáo.

## 4. Thiết kế granularity – dữ liệu cần chi tiết đến mức nào?

**Granularity** là mức chi tiết của phép tổng hợp: theo từng phút hay từng tuần, từng địa chỉ hay vùng, từng khách hàng hay toàn nhóm. Chọn granularity quá mịn có thể khiến “bảng aggregate” vẫn gần như là một bảng raw.

| Chiều | Độ chi tiết cao | Phương án giảm chi tiết khi phù hợp |
| --- | --- | --- |
| **Thời gian** | Timestamp đến giây | Ngày, tuần hoặc tháng. |
| **Vị trí** | Địa chỉ nhà, tọa độ chính xác | Quận/huyện, vùng vận hành rộng hoặc nhóm khu vực. |
| **Chủ thể** | CustomerId, email, deviceId | Nhóm khách, phân khúc được duyệt hoặc bỏ hẳn định danh. |
| **Sản phẩm** | Mã sản phẩm hiếm, biến thể rất cụ thể | Nhóm sản phẩm/chủng loại khi đủ cho quyết định. |
| **Sự kiện** | Chi tiết mọi thao tác | Loại sự kiện và số lượng. |
| **Giá trị** | Số tiền chính xác từng giao dịch | Tổng, trung vị, bucket hoặc thống kê phù hợp. |
| **Văn bản** | Toàn văn khiếu nại/ticket | Reason code, topic hoặc chỉ số được đánh giá. |

**Ít chiều hơn thường làm nhóm rộng hơn**, nhưng vẫn cần xét phân bố thực tế. Kết hợp tháng + vùng + sản phẩm hiếm + trạng thái lỗi có thể tạo nhóm một người. Việc bỏ tên không đủ nếu tổ hợp chiều còn lại nhận diện được chủ thể.

### Mức chi tiết nên dựa trên người nhận

Cùng dữ liệu nguồn có thể tạo ba đầu ra khác nhau:

- **Nhóm hỗ trợ được phân công:** xem ticket cụ thể theo quyền để giải quyết.
- **Trưởng nhóm vận hành:** xem số ticket theo khu vực và tuần, không cần danh tính.
- **Báo cáo ngoài tổ chức:** chỉ tiêu theo khoảng thời gian và vùng rộng hơn, với quy trình đánh giá rủi ro công bố.

Không nên chỉ có một bảng aggregate duy nhất cho mọi recipient rồi cho phép lọc tùy ý đến mức tạo lại từng bản ghi.

## 5. Mô hình aggregate-first trong ranh giới tin cậy

Một pipeline nên **tổng hợp gần nguồn** hoặc bên trong vùng xử lý được phép, sau đó chỉ đưa kết quả đã qua kiểm soát sang môi trường có quyền rộng hơn.

~~~mermaid
flowchart TD
    A["System of record: ticket / đơn / sự kiện"] --> B["Vùng xử lý tin cậy, quyền raw giới hạn"]
    C["Purpose + schema + label + policy registry"] --> B
    B --> D["Lọc bản ghi/field theo mục đích"]
    D --> E["Tổng hợp theo chiều được duyệt"]
    E --> F["Kiểm tra nhóm nhỏ, liên kết và quyền công bố"]
    F --> G{"Đủ điều kiện chia sẻ?"}
    G -->|Không| H["Gộp nhóm / bỏ chiều / suppression / review"]
    H --> F
    G -->|Có| I["Aggregate dataset + metadata và version"]
    I --> J["Dashboard / API đã phân quyền"]
    I --> K["Đối tác được duyệt với scope riêng"]
    I --> L["Retention / version / delete propagation"]
    B --> M["Audit metadata không chứa raw payload"]
~~~

**Không đưa dữ liệu raw sang một dịch vụ ít tin cậy hơn chỉ để thực hiện GROUP BY ở đó.** Nếu nơi xử lý aggregate cần quyền đọc raw, nơi này vẫn phải chịu kiểm soát tương ứng trong thời gian chạy: service identity, nguồn dữ liệu được phép, hàng/cột được truy cập, bộ nhớ tạm, lịch sử query, log và quyền vận hành.

### Tách ba lớp dữ liệu

1. **Nguồn raw:** system of record hoặc vùng lưu dữ liệu chi tiết có nghĩa vụ riêng.
2. **Processing workspace hạn chế:** tính toán có thời hạn và quyền tối thiểu; tránh lưu raw extract thường trực.
3. **Aggregate serving layer:** chỉ chứa chỉ số và chiều được phê duyệt; giới hạn lọc, export, retention và người nhận.

Một hệ thống dùng materialized view có thể tránh truyền raw sang BI; nhưng cần kiểm tra quyền đọc bảng gốc, quyền refresh, nội dung log SQL và bảng tạm của job.

## 6. Ví dụ SQL: đếm ticket thay vì xuất cả bảng

Giả sử hệ thống PostgreSQL lưu ticket với các cột ticket_id, account_ref, contact_email, customer_message, issue_type, region_code, status, resolved_at. Nhóm vận hành cần **số ticket đóng theo tuần, khu vực và loại vấn đề**.

### Cách làm cần tránh

~~~sql
-- Chỉ là ví dụ chống mẫu: trả raw records ngoài phạm vi cần thiết
SELECT
    ticket_id,
    account_ref,
    contact_email,
    customer_message,
    issue_type,
    region_code,
    resolved_at
FROM support_ticket
WHERE status = 'CLOSED';
~~~

Ngay cả khi dashboard sau đó chỉ hiển thị count, bản extract và pipeline trước dashboard đã nhận email và nội dung ticket. **Ẩn cột trong biểu đồ không xóa dữ liệu đã chuyển qua những thành phần này.**

### Cách tổng hợp tại nguồn

~~~sql
-- Chạy bằng service role được phê duyệt trong vùng có quyền raw
SELECT
    date_trunc('week', resolved_at)::date AS week_start,
    region_code,
    issue_type,
    COUNT(*) AS closed_ticket_count
FROM support_ticket
WHERE status = 'CLOSED'
  AND resolved_at >= :window_start
  AND resolved_at < :window_end
GROUP BY
    date_trunc('week', resolved_at)::date,
    region_code,
    issue_type
ORDER BY week_start, region_code, issue_type;
~~~

Truy vấn chỉ trả các chiều và số lượng; contact_email, customer_message và account_ref không xuất hiện trong kết quả. **Đây mới là bước giảm exposure**, chưa phải bằng chứng dữ liệu đã ẩn danh, vì có thể có nhóm chỉ chứa một ticket hoặc các chiều dễ liên kết với một người.

### Kiểm tra đơn vị thống kê

COUNT(*) đếm **bản ghi ticket**. Nếu một khách tạo nhiều ticket, đây không phải số lượng khách hàng duy nhất. Nếu mục đích là “bao nhiêu khách hàng đã gặp sự cố”, cần đếm theo customer reference đáng tin cậy **ngay trong vùng được phép**, đồng thời xem liệu việc phân biệt khách hàng có thật cần cho báo cáo và chính sách chống truy vấn suy luận hay không.

## 7. Giảm rủi ro nhóm nhỏ trước khi phát hành kết quả

Đối với nhiều báo cáo, số lượng của một nhóm quá nhỏ có thể làm lộ cá nhân. Một cơ chế thường gặp là **ngưỡng số đơn vị độc lập tối thiểu**, kết hợp gộp nhóm hoặc không công bố.

Ví dụ SQL minh họa đặt điều kiện số khách hàng khác nhau trong mỗi nhóm:

~~~sql
-- Minh họa: tham số :min_distinct_people do policy đã duyệt cung cấp.
-- Việc đáp ứng ngưỡng không tự đảm bảo không thể suy luận cá nhân.
SELECT
    date_trunc('week', resolved_at)::date AS week_start,
    region_code,
    issue_type,
    COUNT(*) AS closed_ticket_count
FROM support_ticket
WHERE status = 'CLOSED'
  AND resolved_at >= :window_start
  AND resolved_at < :window_end
GROUP BY
    date_trunc('week', resolved_at)::date,
    region_code,
    issue_type
HAVING COUNT(DISTINCT account_ref) >= :min_distinct_people;
~~~

**Đây chỉ là một lớp bảo vệ minh họa.** Việc dùng ngưỡng tối thiểu (đôi khi được liên hệ với các nguyên tắc như k-anonymity) không bảo đảm an toàn trong mọi trường hợp:

- Một nhóm đông người vẫn có thể có **cùng một thuộc tính nhạy cảm**.
- Nhiều truy vấn hoặc báo cáo chồng lấn có thể dùng phép trừ để suy ra nhóm bị ẩn.
- Một người có nhiều tài khoản hoặc nhiều bản ghi có thể làm sai giả định về đơn vị.
- Chiều thời gian/vùng hiếm có thể nhận diện một người ngay cả khi count không nhỏ.
- Tổng công bố và nhóm bị suppression có thể làm lộ con số bị ẩn.
- Nguồn dữ liệu ngoài như thông tin công khai, mạng xã hội hoặc thông báo sự cố có thể giúp liên kết.

Do đó phải kiểm tra **toàn bộ bề mặt công bố**, không chỉ điều kiện HAVING ở một truy vấn. Ngưỡng cần được xác định theo loại dữ liệu, số người đóng góp, recipient và rủi ro, không đặt tùy tiện một số áp dụng mọi hệ thống.

## 8. Suppression, complementary suppression và gộp nhóm

**Suppression** nghĩa là không công bố một ô hoặc nhóm kết quả có rủi ro. Khi một bảng vẫn hiển thị tổng theo hàng/cột, việc bỏ một ô có thể không đủ.

### Ví dụ suy luận bằng phép trừ

Giả sử báo cáo công khai có:

~~~text
Tổng ticket khu vực A:           42
Nhóm loại DELIVERY_DELAY:        41
Nhóm loại SPECIAL_COMPLAINT:   [ẩn]
~~~

Người đọc có thể tính số của nhóm bị ẩn là **42 − 41 = 1**. Chỉ đánh dấu nhóm nhỏ là HIDDEN không ngăn rò rỉ nếu vẫn công bố hai ô còn lại.

**Complementary suppression** là lựa chọn ẩn thêm ô hoặc tổng có liên quan để tránh suy ra ô đã ẩn bằng các phương trình đơn giản. Có thể dùng **gộp nhóm**, như chỉ công bố tổng của nhiều issueType hoặc mở rộng khoảng thời gian.

### Những đánh đổi

| Giải pháp | Ưu điểm | Giới hạn |
| --- | --- | --- |
| **Ẩn nhóm nhỏ** | Dễ thực hiện và giảm công bố trực tiếp | Có thể suy ra từ totals hoặc truy vấn khác. |
| **Ẩn bổ sung** | Giảm phép suy luận từ tổng | Làm mất thông tin và cần xét nhiều bảng liên quan. |
| **Gộp nhóm** | Tăng số đơn vị mỗi ô, giảm độ chi tiết | Có thể không đủ phân tích ở những khu vực hiếm. |
| **Giới hạn chiều/filter** | Ngăn người nhận tự tạo nhóm có một cá nhân | Hạn chế tính linh hoạt của dashboard. |
| **Cập nhật theo kỳ cố định** | Giảm truy vấn theo thời gian rất nhỏ | Vẫn có thể suy luận từ các kỳ liên tiếp. |
| **Chính sách có cơ chế riêng tư hình thức** | Có thể định lượng một số rủi ro trong mô hình rõ | Cần quản trị ngân sách riêng tư và đánh đổi độ chính xác. |

Một báo cáo cho nội bộ có thể dùng kiểm soát khác báo cáo công khai. Không nên gọi một bảng là “anonymized” chỉ vì đã ẩn các nhóm có số lượng nhỏ.

## 9. Differencing attack và nguy cơ từ truy vấn chồng lấn

**Differencing attack** là suy luận thông tin bằng cách so sánh hai hoặc nhiều kết quả tổng hợp có phạm vi gần giống nhau.

Ví dụ, người nhận xem:

~~~text
Query A: số ticket lỗi sản phẩm trong tháng = 80
Query B: số ticket lỗi sản phẩm trong tháng
         với điều kiện "ngoại trừ tài khoản X" = 79

Hiệu A - B = 1, có thể tiết lộ rằng tài khoản X thuộc nhóm.
~~~

Ngay cả khi từng query trả nhóm lớn, **sự khác biệt giữa hai query** có thể chỉ còn một cá nhân. Rủi ro tương tự xảy ra khi người dùng lọc theo thời gian rất hẹp, loại một cửa hàng, hoặc so sánh hai lần cập nhật của cùng dashboard.

### Kiểm soát ở cấp công bố

1. **Không cho filter tùy ý trên mọi chiều** nếu có thể tạo truy vấn loại trừ một chủ thể.
2. Dùng **dashboard và nhóm chỉ số được phê duyệt**, thay vì cấp SQL không giới hạn.
3. Đánh giá **kết hợp nhiều kết quả**, gồm cả các báo cáo đã công bố trước đây.
4. Giới hạn độ chi tiết theo recipient, kích thước nhóm và tần suất cập nhật.
5. Giám sát truy vấn bất thường, song không ghi raw payload hoặc định danh chi tiết vào log theo dõi.
6. Khi yêu cầu độ linh hoạt cao và có rủi ro lớn, xem xét kỹ thuật riêng tư chuyên biệt với các giả định và độ chính xác được đánh giá.

**Rate limiting đơn thuần không đảm bảo chống differencing**: chỉ một số ít truy vấn được chọn kỹ có thể đủ để suy luận. Không nên nhầm giới hạn tốc độ với bảo đảm riêng tư.

## 10. Aggregate vẫn có thể chứa dữ liệu nhạy cảm

Một số loại chỉ số có khả năng tiết lộ thông tin ngay cả khi không có định danh trực tiếp:

| Chỉ số/tình huống | Nguy cơ | Hướng xử lý |
| --- | --- | --- |
| Số trường hợp khiếu nại ở một chi nhánh nhỏ | Suy luận nhân viên hoặc khách hàng cụ thể | Gộp chi nhánh/kỳ, hạn chế người nhận, review. |
| Tổng doanh thu của một cửa hàng có một giao dịch | Lộ giá trị giao dịch cá nhân | Ngưỡng đơn vị đóng góp và kiểm soát công bố. |
| Điểm trung bình từ một nhóm rất nhỏ | Có thể suy ra điểm riêng lẻ | Gộp nhóm và xem xét phân bố/số lượng đóng góp. |
| Số sự cố an ninh theo một dịch vụ cụ thể | Lộ thông tin vận hành nội bộ | Phân loại kết quả theo rủi ro bảo mật, không mặc định PUBLIC. |
| Top-1 lỗi hiếm của một người | Tái nhận diện hoặc tiết lộ hoạt động | Không phát hành chi tiết hiếm nếu ngoài mục đích. |
| Tổng của một biến có đóng góp vượt trội | Một người có thể quyết định gần như toàn bộ chỉ số | Giới hạn đóng góp, xem skew và kiểm soát thống kê. |

**Sensitivity của aggregate phải được đánh giá theo kết quả, ngữ cảnh và người nhận**, không tự kế thừa nguyên vẹn mức của raw data nhưng cũng không tự động hạ xuống PUBLIC. Một chỉ số vận hành không có PII vẫn có thể là thông tin nội bộ quan trọng.

## 11. Differential privacy: khi nào nên cân nhắc?

**Differential privacy (DP)** là một khuôn khổ đưa ra bảo đảm định lượng về mức thay đổi của phân phối kết quả khi có hoặc không có đóng góp của một đơn vị được xác định, theo mô hình và tham số riêng tư đã thiết kế. Với aggregation, DP có thể giúp giảm một số rủi ro từ phép so sánh nhiều kết quả, nhưng **không phải nút bật “ẩn danh” phổ quát**.

### Những quyết định phải làm trước

| Quyết định | Câu hỏi cần trả lời |
| --- | --- |
| **Privacy unit** | Một cá nhân, hộ gia đình, tài khoản hay thiết bị là đơn vị bảo vệ? |
| **Contribution bounding** | Một đơn vị được đóng góp tối đa bao nhiêu bản ghi/giá trị? |
| **Neighboring datasets** | Hai tập được xem là lân cận khác nhau thế nào? |
| **Mechanism** | Sử dụng cơ chế nào tương thích với chỉ số và độ nhạy? |
| **Privacy budget** | Epsilon/delta và ngân sách tích lũy cho các lần công bố được quản trị thế nào? |
| **Utility validation** | Nhiễu tác động ra sao tới quyết định nghiệp vụ, đặc biệt nhóm nhỏ? |
| **Release governance** | Ai phê duyệt tập truy vấn, người nhận, tần suất và thời gian công bố? |

Thêm nhiễu ngẫu nhiên tùy ý vào số đếm **không đủ để tuyên bố hệ thống đáp ứng DP**. Nếu công bố nhiều lần cùng chỉ số với nhiễu độc lập không được quản trị, người nhận có thể lấy trung bình để giảm tác dụng của nhiễu. Ngoài ra, kết quả tổng hợp có độ chính xác thấp có thể không phù hợp cho quyết định cần độ chính xác tuyệt đối như đối soát tài chính hoặc xử lý khẩn cấp.

DP là một lựa chọn cần chuyên môn và kiểm thử; nhiều dashboard nội bộ có thể dùng kết hợp **phân quyền, dữ liệu theo kỳ, gộp nhóm, suppression có kiểm soát và hạn chế truy vấn** thay vì triển khai DP ngay lập tức.

## 12. Kiến trúc và hợp đồng truy cập aggregate

Hạn chế raw access hiệu quả hơn khi **hợp đồng giữa các service chỉ yêu cầu dữ liệu tổng hợp**.

### API không nên cung cấp raw rồi để client tự tính

~~~json
{
  "endpoint": "/reports/support-volume",
  "purposeRef": "SUPPORT_OPERATIONAL_REPORTING",
  "interval": "WEEK",
  "groupBy": ["regionGroup", "issueType"],
  "periodRef": "2026-W46"
}
~~~

Tham số minh họa được giới hạn ở những dimension được phê duyệt, không phải SQL tùy ý.

### Response chỉ mang kết quả và metadata cần thiết

~~~json
{
  "reportId": "support-volume-weekly",
  "periodRef": "2026-W46",
  "grouping": ["regionGroup", "issueType"],
  "policyRef": "AGGREGATE_DISCLOSURE@2.1",
  "sourcePolicyRef": "SUPPORT_DATA_ACCESS",
  "classification": "INTERNAL",
  "reviewStatus": "APPROVED",
  "rows": [
    {
      "regionGroup": "REGION_NORTH",
      "issueType": "DELIVERY_DELAY",
      "closedTicketCount": 248
    },
    {
      "regionGroup": "REGION_SOUTH",
      "issueType": "DELIVERY_DELAY",
      "closedTicketCount": 302
    }
  ]
}
~~~

Các số liệu chỉ là ví dụ giả định. Trong hệ thống thực, **reviewStatus=APPROVED không được do client tự gắn**, và việc label=INTERNAL phải xuất phát từ đánh giá được phê duyệt. Nếu báo cáo được phép công bố ra ngoài, phải kiểm tra lại mức công bố và khả năng suy luận cho recipient cụ thể.

### API cần kiểm tra

- Danh sách dimension/metric/period được phép, không cho groupBy cột định danh chưa duyệt.
- Actor, tổ chức/tenant, mục đích, quyền đọc chỉ số và quyền export.
- Ranh giới thời gian, độ chi tiết tối thiểu, khối lượng request và các filter tạo nhóm nhỏ.
- Release policy cho output (small-group, suppression, differencing và linkability).
- Trạng thái report/version, độ trễ dữ liệu và điều kiện tải file.
- Không cho phép ghép raw data từ endpoint khác để bypass mục tiêu minimization.

**Không tin purposeRef do client tự khai** như giấy phép. Backend phải kiểm tra purpose được ủy quyền trong bối cảnh actor và report.

## 13. Quyền truy cập: nhóm nào có thể xem raw và aggregate?

| Vai trò/thành phần | Nhu cầu thông thường | Quyền đề xuất |
| --- | --- | --- |
| **Hệ thống giao dịch (SoR)** | Xử lý ticket/đơn từng bản ghi | Raw access trong phạm vi giao dịch, có phân quyền. |
| **Aggregation job** | Đọc dữ liệu cần tính chỉ số | Quyền service giới hạn field/row, scope thời gian và purpose. |
| **Dashboard vận hành** | Hiển thị chỉ số đã duyệt | Chỉ đọc aggregate và filter theo quyền. |
| **Nhóm tài chính/đối soát** | Có thể cần raw theo nhiệm vụ cụ thể | Quyền theo role/case, không suy ra từ quyền dashboard. |
| **Data scientist** | Nghiên cứu theo mục đích được phê duyệt | Ưu tiên aggregate/synthetic; raw chỉ khi có đánh giá riêng. |
| **Đối tác bên ngoài** | Nhận các chỉ số có trong hợp đồng/mục đích | Bản tổng hợp theo recipient, kiểm soát chia sẻ và retention. |
| **Public audience** | Xem chỉ số công bố chính thức | Phải qua quy trình đánh giá rủi ro công bố riêng. |

Không nên tạo một tài khoản BI/service có toàn quyền raw trong mọi bảng vì “chỉ chạy aggregate”. Quyền có thể tách **READ_AGGREGATE**, **RUN_APPROVED_AGGREGATION**, **READ_RAW_SCOPED**, **EXPORT_AGGREGATE**, **EXPORT_RAW_SCOPED** và **MANAGE_POLICY**. Mỗi quyền cần được gắn với resource, action, purpose và đôi khi cả người nhận.

**Metadata cũng cần quyền:** tên nhóm, số liệu kinh doanh, kỳ và các chỉ tiêu có thể là thông tin nhạy cảm thương mại dù không có PII.

## 14. Mã giả cho aggregate endpoint an toàn

Mã giả mô tả mối quan hệ giữa **đặc tả truy vấn**, **policy**, **nguồn được ủy quyền** và **cơ chế phát hành**. Đây không phải một implementation production hoàn chỉnh.

~~~text
function getApprovedAggregate(actor, request):
    assertAuthenticated(actor)

    spec = trustedReportRegistry.resolve(request.reportId)
    if spec is null or spec.status != "APPROVED":
        deny("UNKNOWN_REPORT_SPEC")

    if not spec.allowedDimensions.containsAll(request.groupBy):
        deny("DISALLOWED_DIMENSION")
    if not spec.allowedPeriods.contains(request.periodRef):
        deny("DISALLOWED_PERIOD")
    if not spec.allowedMetrics.containsAll(request.metrics):
        deny("DISALLOWED_METRIC")

    context = resolveAuthorizedContext(
        actor = actor,
        tenantRef = actor.trustedTenant,
        reportSpec = spec,
        requestedRecipient = request.recipientRef
    )
    if not trustedPolicy.canReadAggregate(context):
        deny("NOT_AUTHORIZED")

    aggregate = trustedAggregationService.computeWithinProtectedZone(
        sourceScopeRef = spec.sourceScopeRef,
        rowPolicyRef = spec.rowPolicyRef,
        fieldAllowlist = spec.sourceFieldAllowlist,
        groupBy = request.groupBy,
        metrics = request.metrics,
        period = request.periodRef
    )

    releaseDecision = trustedDisclosurePolicy.review(
        aggregate = aggregate,
        reportSpec = spec,
        recipient = context.recipient,
        previousReleasesRef = spec.releaseHistoryRef
    )

    if not releaseDecision.approved:
        return approvedFallbackOrDeny(releaseDecision)

    output = applyApprovedGroupingAndSuppression(
        aggregate, releaseDecision
    )
    safeAudit(
        actorRef = actor.reference,
        reportRef = spec.reference,
        policyRef = releaseDecision.policyRef,
        outcome = "AGGREGATE_DELIVERED",
        resultShape = output.metadataOnly
    )
    return output
~~~

**Điểm quan trọng:** hàm computeWithinProtectedZone không được trả raw records về API trước khi release policy chạy. Các điều kiện lựa chọn phạm vi và metric phải được **bind và kiểm tra**, không ghép SQL từ chuỗi người dùng. Release-history có thể hỗ trợ đánh giá nhiều công bố chồng lấn; cách kiểm soát cụ thể phải phù hợp threat model.

Ở hệ thống cần dữ liệu mới liên tục, có thể duy trì aggregate incrementally; vẫn cần xét sự kiện đến muộn, cập nhật/xóa bản ghi và việc thay đổi kết quả gây suy luận.

## 15. Data minimization trong pipeline phân tán

Aggregation không có nghĩa mọi batch job đều phải đọc raw và ghi ra CSV tạm. Kiến trúc cần làm rõ nơi nào có quyền đọc chi tiết và nơi nào chỉ nên nhận aggregate.

| Giai đoạn | Lựa chọn giảm dữ liệu | Rủi ro nếu làm sai |
| --- | --- | --- |
| **Source extraction** | Dùng projection/row filter theo purpose | Extract nguyên bảng có PII vào staging. |
| **Transport** | Truyền result aggregate hoặc event chỉ có metric cần | Queue/event chứa định danh và payload thừa. |
| **Compute** | Tổng hợp trong vùng tin cậy, workspace có TTL | Notebook, worker temp chứa bản copy raw tồn tại lâu. |
| **Materialization** | Chỉ lưu dimension/metric đã duyệt | Aggregate table vẫn có customerId hoặc free text. |
| **Serving** | API/filter được quản trị theo recipient | Cho người dùng filter theo thuộc tính hiếm để tái tạo cá nhân. |
| **Export** | Chỉ xuất bản tổng hợp đúng scope, có expiry | Report CSV không có nhãn, chia sẻ ngoài tổ chức. |
| **Observability** | Log tổng số hàng, job status, policyRef | Log SQL parameters hoặc sample rows chứa thông tin nhạy cảm. |
| **Testing** | Synthetic data hoặc mẫu đã giảm thông tin | Dùng toàn bộ production dump cho một phép COUNT. |

### Tạo bảng tổng hợp có thể bảo vệ bằng schema

~~~sql
-- Ví dụ cấu trúc lớp báo cáo, không chứa thông tin liên hệ hoặc free text.
CREATE TABLE weekly_support_metrics (
    week_start          date NOT NULL,
    region_group        text NOT NULL,
    issue_type          text NOT NULL,
    closed_ticket_count bigint NOT NULL,
    report_version      integer NOT NULL,
    PRIMARY KEY (week_start, region_group, issue_type, report_version)
);
~~~

Không cần tạo cột contact_email, customer_message hay attachment trong bảng serving. Nhưng **thiết kế schema chưa đủ chứng minh an toàn**: quyền tính toán, query history, bảng trung gian, bản xuất, quyền lọc và các phiên bản cũ vẫn phải được kiểm tra.

## 16. Nguồn dữ liệu thay đổi: late events, corrections và xóa

Một aggregate theo tuần có thể thay đổi vì ticket đến muộn, ghi nhận bị sửa, đơn bị hủy hoặc dữ liệu nguồn được xử lý theo yêu cầu hợp lệ. Thiết kế lifecycle phải tránh việc báo cáo cập nhật trở thành đường lộ thông tin.

### Các quyết định thực tế

1. **Đơn vị tính:** một ticket hay một khách? Đếm tránh nhân đôi do retry/duplicate.
2. **Event time hay processing time:** báo cáo dựa trên thời điểm nghiệp vụ nào?
3. **Late-arrival window:** có cho sửa aggregate của kỳ đã công bố không?
4. **Correction policy:** thay số liệu trực tiếp hay phát hành revision kèm lý do?
5. **Deletion propagation:** khi raw bị xóa/sửa hợp lệ, aggregate có cần tính lại hoặc giới hạn sử dụng không?
6. **Release history:** kết quả đã phát hành có thể so sánh được với phiên bản mới để suy ra một đóng góp không?
7. **Hold/obligation:** có dữ liệu được giữ vì nghĩa vụ dù không còn phục vụ mục đích báo cáo không?
8. **Audit:** ghi revision, policy và tổng số bản ghi xử lý mà không log raw fields.

### Ví dụ tấn công từ bản cập nhật

Một báo cáo tháng trước cho biết có 10 giao dịch trong một nhóm nhỏ; hôm sau sau khi một người hủy giao dịch chỉ còn 9. Nếu việc hủy của người đó được biết, bản công bố mới có thể tiết lộ mức đóng góp. Vì vậy **cập nhật theo thời gian là một chiều disclosure**, không chỉ chuyện chất lượng dữ liệu.

Không mặc định mọi aggregate phải bị xóa khi một raw record bị xóa: cách xử lý phụ thuộc mục đích, phạm vi tính toán, trạng thái ẩn danh thực tế, nghĩa vụ và quyết định cụ thể. Nhưng cũng không được tuyên bố rằng mọi aggregate hoàn toàn ngoài phạm vi yêu cầu dữ liệu chỉ vì đã GROUP BY.

## 17. Metadata policy cho báo cáo aggregate

Một báo cáo tổng hợp có thể được quản trị như một sản phẩm dữ liệu riêng với version, mục đích, nguồn và quy tắc công bố. Ví dụ YAML là **cấu trúc thiết kế minh họa**, không phải cấu hình chuẩn của một engine.

~~~yaml
aggregateReport:
  reportId: SUPPORT_WEEKLY_VOLUME
  version: "2.1"
  ownerRole: support_operations
  technicalOwner: data_platform
  purposeRef: SUPPORT_OPERATIONAL_REPORTING
  reviewStatus: APPROVED

  source:
    assetRef: support-tickets
    sourceOfRecordRef: support-service
    sourcePolicyRef: SUPPORT_SCOPED_READ
    fieldAllowlist:
      - ticketRef
      - accountRef
      - issueType
      - regionCode
      - status
      - resolvedAt
    excludedFields:
      - contactEmail
      - customerMessage
      - phone
      - attachments

  aggregation:
    unit: CLOSED_TICKET
    timeBucket: WEEK
    dimensions: [regionGroup, issueType]
    metrics: [closedTicketCount]
    approvedFilterRefs: [CLOSED_TICKETS_IN_PERIOD]
    noArbitrarySql: true

  disclosure:
    policyRef: AGGREGATE_DISCLOSURE@2.1
    allowedRecipients: [operations_dashboard]
    groupRiskReviewRequired: true
    smallGroupPolicyRef: APPROVED_SMALL_GROUP_CONTROL
    crossReportInferenceReviewRef: AGGREGATE_RELEASE_HISTORY
    unknownPolicyAction: DENY_AND_REVIEW

  classification:
    sensitivity: INTERNAL
    vocabularyRef: DATA_LABELS@2.0
    assignmentDecisionRef: AGG_CLASSIFICATION_014

  lifecycle:
    aggregateRetentionPolicyRef: SUPPORT_METRICS_RETENTION
    rawWorkspacePolicyRef: AGGREGATION_TEMP_WORKSPACE
    materializationVersioning: true
    sourceCorrectionPolicyRef: METRICS_CORRECTION_RULES
    copyLineageRef: SUPPORT_METRIC_COPIES

  operationalControls:
    runAsScopedServiceIdentity: true
    prohibitRawPayloadLogging: true
    reviewOnNewDimension: true
    reviewOnNewRecipient: true
    auditMetadataOnly: true
~~~

**Các quyết định phải được kiểm chứng khi chạy thật.** Giá trị reviewStatus=APPROVED, sensitivity=INTERNAL và policyRef trong ví dụ không tự cấp quyền. Một consumer mới hoặc dimension mới có thể làm thay đổi rủi ro và cần review, dù source table và phép COUNT không đổi.

## 18. Retention của raw source, workspace và aggregate

Aggregation thường tạo ít nhất ba tập tài sản có vòng đời khác nhau:

| Tài sản | Mục đích | Retention cần xét |
| --- | --- | --- |
| **Raw source/SoR** | Vận hành giao dịch, xử lý yêu cầu hoặc nghĩa vụ riêng | Theo record class, purpose và retention trigger có thẩm quyền. |
| **Processing workspace** | Tạm lưu trong quá trình tính aggregate | Giữ tối thiểu, có TTL/cleanup khi thành công, thất bại hoặc retry. |
| **Aggregate materialization** | Phục vụ dashboard/báo cáo theo kỳ | Theo nhu cầu báo cáo, người nhận và trạng thái khả năng nhận diện. |
| **Report cache/CDN/export** | Phân phối kết quả nhanh hoặc tải file | Expiry, ACL và kiểm soát bản sao theo mức công bố. |
| **Log/job audit** | Theo dõi pipeline và điều tra lỗi | Lưu metadata tối thiểu, không ghi raw rows. |
| **Backup/snapshot** | Khôi phục các tài sản nói trên | Theo backup policy, có đối soát restore và quyết định xóa/sửa. |
| **Test/training sample** | Kiểm thử chất lượng hoặc phát triển mô hình | Ưu tiên dữ liệu giả; mẫu thật có phạm vi, quyền và thời hạn riêng. |

**Nhãn nhạy cảm không tự quyết định thời hạn lưu.** Một aggregate có mức INTERNAL có thể phải xóa khi mục đích báo cáo kết thúc, trong khi một bản ghi nguồn CONFIDENTIAL có thể cần giữ vì nghĩa vụ đã xác minh. Ngược lại, việc dữ liệu gốc có nghĩa vụ giữ không tự cho phép giữ mọi raw extract ngoài warehouse.

### Ngăn raw data tồn tại trong bản sao không mong đợi

- Tránh lưu kết quả SELECT * vào local disk hoặc object staging.
- Dọn bảng tạm, file tạm, checkpoint và retry/DLQ có chứa dữ liệu thô.
- Không đưa sample raw vào log, trace, notebook output, screenshot hoặc báo lỗi CI.
- Khi xử lý tài liệu có OCR, kiểm tra cả text trích xuất, thumbnail, index và cached preview.
- Với backup, biết snapshot nào có raw và khả năng restore; không tuyên bố đã xóa khắp nơi khi chưa kiểm chứng.
- Với đối tác, phân biệt việc mình đã xóa file export và việc đối tác đã xử lý bản nhận.

## 19. Không chia sẻ aggregate ngoài mục đích ban đầu

Một bảng aggregate được tạo để theo dõi vận hành không mặc nhiên được dùng để:

- Công bố rộng ra bên ngoài công ty.
- Chuyển tới công cụ AI hoặc nhà cung cấp phân tích mới.
- Kết hợp với dữ liệu khách hàng để tạo hồ sơ cá nhân.
- Tính điểm nhân viên hoặc quyết định ảnh hưởng cá nhân theo mục đích chưa đánh giá.
- Cho phép đối tác tự lọc xuống nhóm có ít người.
- Duy trì chỉ số vô thời hạn dù chương trình phân tích đã kết thúc.

**Purpose limitation vẫn áp dụng cho một số aggregate**, đặc biệt khi chúng có thể liên kết hoặc tiết lộ thông tin. Nếu muốn reuse, cần đánh giá mục đích mới, căn cứ/điều kiện phù hợp, đối tượng nhận, granularity, dữ liệu phụ có thể liên kết, retention và policy access. Không tự nhận rằng đã “anonymized” chỉ vì bảng không còn customerId.

Một bản aggregate **được đánh giá thực sự không còn nhận diện** có thể có phạm vi xử lý khác tùy khung pháp lý và ngữ cảnh, nhưng kết luận này đòi hỏi kiểm chứng, không phải giả định mặc định.

## 20. Kiểm thử aggregate-first và chất lượng kiểm soát

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| **Dashboard chỉ cần ticket count** | Không cấp quyền đọc contactEmail/customerMessage cho dashboard. |
| **API gọi groupBy=customerId** | Từ chối vì dimension không nằm trong allowlist được duyệt. |
| **Một nhóm chỉ có một người** | Không công bố trực tiếp theo policy; gộp, ẩn hoặc review. |
| **Ẩn ô nhỏ nhưng còn tổng/nhóm bổ sung** | Kiểm tra differencing và complementary suppression. |
| **Hai truy vấn chỉ khác một cá nhân** | Không cho phép suy luận ngoài scope được phê duyệt. |
| **Đếm ticket và đếm khách** | Xác minh metric dùng đúng đơn vị, tránh sai số do duplicate. |
| **Event đến muộn hoặc retry** | Kết quả aggregate không đếm trùng và có revision phù hợp. |
| **Một raw record bị sửa/xóa hợp lệ** | Đánh giá ảnh hưởng đến materialization và lịch sử công bố. |
| **Source có thêm cột PII** | Aggregate job vẫn chỉ đọc allowlist; schema change được review. |
| **Service nhận policy version không hỗ trợ** | Không nới quyền hoặc tự coi report là PUBLIC. |
| **Người dùng export toàn bộ kết quả** | Đúng quyền, recipient và retention; không xuất thêm raw columns. |
| **BI được cấp connection trực tiếp** | Không bypass API để đọc raw records ngoài purpose. |
| **Pipeline thất bại giữa chừng** | Không để lại raw staging không có owner hoặc TTL. |
| **Job log ở chế độ debug** | Không ghi raw SQL values, PII hoặc sample rows. |
| **Backup/restore dashboard** | Không phục hồi version công bố sai quyền hoặc bản dữ liệu đã xử lý hợp lệ. |
| **Dataset được copy sang test** | Ưu tiên synthetic; không tự hạ nhãn của dữ liệu raw. |
| **Báo cáo đưa cho bên thứ ba** | Có recipient review, kiểm soát truy vấn và dữ liệu kết hợp. |

### Chỉ số theo dõi

- **Raw-reader count:** số user/service có quyền đọc raw trước và sau thay đổi.
- **Raw field exposure:** số trường nhạy cảm được truy cập/truyền vào pipeline không thật cần.
- **Raw extract inventory:** số CSV, bảng staging, notebook hoặc job còn bản copy raw.
- **Approved aggregate adoption:** tỷ lệ báo cáo dùng endpoint/materialization tổng hợp thay raw export.
- **Small-group exposure:** số report có nhóm hiếm hoặc bị từ chối do rủi ro suy luận.
- **Disallowed queries:** số yêu cầu filter/dimension ngoài hợp đồng.
- **Aggregate correctness:** số liệu khớp đơn vị đếm và kỳ nghiệp vụ sau correction/retry.
- **Report lineage coverage:** tỷ lệ aggregate có owner, purpose, source, policyRef và recipient.
- **Temporary cleanup status:** thời gian tồn tại của staging và số artifact quá hạn.
- **Retention outcome:** số aggregate, log, export và backup hết hạn hoặc chưa đối soát.

Không đo “thành công” chỉ bằng việc có nhiều bảng aggregate. **Chỉ số cần phản ánh thực sự đã giảm người đọc raw, số bản sao nhạy cảm và khả năng tái nhận diện đến mức nào**, trong khi vẫn đáp ứng mục đích nghiệp vụ.

## 21. Tình huống thực hành: báo cáo chất lượng giao hàng

Một tổ chức vận hành hệ thống như sau:

~~~text
order-service:
  orderRef, customerRef, contactEmail, receiverPhone,
  deliveryAddress, regionCode, createdAt, deliveredAt, status

support-service:
  ticketRef, customerRef, orderRef, issueType,
  customerMessage, resolvedAt, resolutionCode

analytics-workspace:
  nightly raw CSV export từ cả hai service
  cho phép nhóm dashboard tự chạy SQL và tải file

dashboard-goal:
  1) số đơn giao thành công theo tuần và khu vực
  2) tỷ lệ ticket giao chậm theo tuần
  3) thời gian giải quyết ticket trung bình

extra-risk:
  một số khu vực rất ít đơn
  dashboard có filter tới từng ngày và nhóm sản phẩm hiếm
  BI log đang ghi query parameters và sample records
  CSV export được giữ ở kho dùng chung không có thời hạn
~~~

Đội phân tích đề xuất tiếp tục export raw vì “tất cả cột đã được mã hóa lúc lưu”, sau đó chỉ ẩn email/phone khỏi biểu đồ. Nhóm bảo mật muốn dùng **aggregate-first**, nhưng không làm mất khả năng ra quyết định vận hành.

### Nhiệm vụ

1. Xác định dữ liệu raw nào **không cần được chuyển** sang workspace cho ba chỉ số đã nêu.
2. Chọn **unit, dimensions, granularity và metric** phù hợp; tránh nhầm số ticket với số người.
3. Thiết kế truy vấn tổng hợp trong vùng dữ liệu có quyền, API và bảng serving tối thiểu.
4. Xác định rủi ro khi dashboard cho lọc theo ngày/vùng/sản phẩm rất hiếm, kể cả khi đã ẩn ô nhỏ.
5. Thiết kế bước kiểm tra disclosure cho nhóm nhỏ và nhiều lần công bố.
6. Xác định data map, owner, purpose, classification, retention và phương án xóa của raw export cũ.
7. Đề xuất test chứng minh quyền raw giảm nhưng chất lượng thống kê vẫn đủ dùng.

### Hướng giải tham khảo

**Câu 1 – Bỏ raw fields.** Đối với số đơn và ticket theo tuần, không cần đưa contactEmail, receiverPhone, deliveryAddress chi tiết hay customerMessage vào analytics. Việc mã hóa khi lưu không làm giảm số service được phép đọc hoặc số file chứa dữ liệu. Chỉ đọc các cột phục vụ phép tính trong vùng tin cậy.

**Câu 2 – Định nghĩa số liệu.** Đếm đơn giao thành công theo orderRef duy nhất; tỷ lệ ticket giao chậm phải xác định **mẫu số** hợp lý (ví dụ theo tổng đơn thuộc cùng kỳ hoặc tổng ticket theo mục đích báo cáo) và không âm thầm đổi nghĩa. Thời gian xử lý ticket cần quy ước từ mốc nào đến mốc nào, đơn vị thời gian và xử lý ticket mở lại. Chọn tuần và nhóm vùng đủ rộng nếu phục vụ quyết định phân bổ nguồn lực.

**Câu 3 – Kiến trúc.** Aggregation job chạy trong vùng được phép, lọc trường và bản ghi theo policy, ghi aggregate table chỉ có kỳ, nhóm vùng, loại vấn đề và metric. Dashboard đọc qua API có groupBy/filter allowlist; không có kết nối raw tùy ý.

**Câu 4 – Nhóm hiếm.** Lọc theo ngày và sản phẩm hiếm có thể cho kết quả một đơn, dù query là COUNT. So sánh tổng tuần và các subset hoặc bản dashboard cập nhật cũng có thể làm lộ đóng góp cá nhân.

**Câu 5 – Disclosure.** Dùng kiểm tra nhóm nhỏ theo đơn vị đóng góp phù hợp, gộp vùng/kỳ hoặc suppression; kiểm tra tổng và bảng kết hợp để tránh phép trừ, giới hạn số chiều/filter. Với công bố có rủi ro hoặc tính linh hoạt cao, đánh giá giải pháp có bảo đảm riêng tư phù hợp.

**Câu 6 – Bản sao và vòng đời.** Kiểm kê CSV cũ, notebook, index, cache, log, dashboard export và backup. Có owner, người nhận, purpose, sensitivity và retentionPolicyRef. Xử lý file quá hạn cùng các bản sao theo quyết định đã phê duyệt, không chỉ đổi tên kho lưu.

**Câu 7 – Kiểm thử.** Xác minh BI không còn đọc raw, schema serving không chứa contact fields, job tạm không lưu CSV raw, số liệu chính xác với retry/late events, filter nhóm nhỏ bị kiểm soát, log không chứa sample rows và retention/xóa có đối soát.

## 22. Những sai lầm thường gặp

| Sai lầm | Vì sao không đủ hoặc gây rủi ro | Cách cải thiện |
| --- | --- | --- |
| “GROUP BY là ẩn danh” | Nhóm nhỏ, phép trừ và liên kết nguồn vẫn có thể nhận diện | Đánh giá disclosure theo ngữ cảnh/người nhận. |
| “Chỉ ẩn cột email trên dashboard” | Raw extract vẫn đi qua ETL, BI và log | Tổng hợp ở nguồn, chỉ xuất metric cần thiết. |
| “Mã hóa raw data thì có thể cấp mọi quyền” | Người có quyền giải mã vẫn đọc được dữ liệu thô | Least privilege, purpose và aggregate-first. |
| Dùng cùng một report cho nội bộ và công khai | Mức công bố và rủi ro khác nhau | Review riêng theo recipient và mục đích. |
| Đếm hàng rồi gọi là số khách | Một người có thể tạo nhiều hàng | Xác định unit và metric chính xác. |
| Suppress ô nhỏ mà vẫn công bố tổng | Có thể tính lại ô bị ẩn | Complementary suppression và kiểm tra nhiều bảng. |
| Chỉ áp ngưỡng nhóm tối thiểu | Không chặn differencing hoặc nguồn ngoài | Xét query composition, linkability, update history. |
| Rate limit được coi là bảo đảm riêng tư | Vài truy vấn vẫn có thể đủ để suy luận | Giới hạn filter, có release governance. |
| Thêm nhiễu tùy ý rồi gọi là DP | Thiếu định nghĩa unit/budget/composition | Dùng thiết kế DP đã đánh giá hoặc không tuyên bố DP. |
| Không tính sự kiện đến muộn | Dashboard bị sai, report version không truy vết được | Correction/recompute và kiểm soát công bố lại. |
| Giữ raw CSV vì “có thể dùng sau” | Tăng bản sao và reuse ngoài mục đích | Chọn purpose, retention và cleanup. |
| Đưa mã khách/token cố định vào aggregate | Cho phép nối kết quả qua nhiều nguồn | Bỏ định danh khi không cần, scope rõ nếu cần. |
| Aggregate không có classification | Chỉ số vận hành có thể nhạy cảm thương mại | Đánh giá mức nhạy cảm của kết quả. |
| Xóa raw ở một nơi coi như xong | Raw staging, export, backup, log có thể còn | Lineage, propagation và đối soát. |
| Cấp BI quyền đọc bảng gốc để tiện | Mọi analyst có thể lấy chi tiết ngoài purpose | Dùng scoped aggregation service và API chỉ số. |

## 23. Checklist tự đánh giá

- Tôi có phân biệt **raw records, projection, filtering, aggregation, masking, tokenization và anonymization**?
- Với mỗi chỉ số, đã xác định **mục đích, đơn vị đo, chiều phân nhóm, độ chi tiết, kỳ và người nhận**?
- Có thể tính aggregate **bên trong vùng tin cậy** mà không export bảng raw sang nơi khác?
- Source query đã giới hạn **cột và hàng**, không dùng SELECT * rồi lọc ở dashboard?
- Tôi hiểu **COUNT(ticket) khác COUNT(DISTINCT customer)** và cách tránh đếm trùng?
- Báo cáo có xem xét **nhóm nhỏ, tổ hợp dimension hiếm và khả năng liên kết nguồn ngoài**?
- Có kiểm tra **suppression và các tổng khác** để không suy ra ô bị ẩn?
- Có biện pháp ngăn **differencing qua nhiều filter, nhiều phiên bản và nhiều lần công bố**?
- Tôi hiểu vì sao ngưỡng nhóm tối thiểu **không tự đảm bảo anonymization**?
- Nếu dùng differential privacy, có **privacy unit, contribution bounds, mechanism và budget** đã được đánh giá?
- API có **metric/dimension/period allowlist**, kiểm tra actor, purpose, tenant và recipient?
- Dashboard và đối tác chỉ được **đọc aggregate đã duyệt**, không bypass sang raw?
- Aggregate materialization có **owner, policy/version, classification và retention riêng**?
- Khi có correction, late event hoặc xóa hợp lệ, có đánh giá **ảnh hưởng tới chỉ số và công bố cũ**?
- Đã quản lý **workspace tạm, log, cache, index, export, backup và dữ liệu kiểm thử** theo data map?
- Có thể chứng minh **số service đọc plaintext/raw và số bản sao nhạy cảm thực sự đã giảm**?
- Có test cho **nhóm hiếm, câu hỏi truy vấn chồng lấn, quyền export, retry, restore và xử lý hết hạn**?
- Khi nhu cầu xử lý bắt buộc chi tiết, đã tách thành **ngoại lệ raw access có mục đích, quyền và thời hạn rõ**?

**Kết quả học tập mong đợi:** người học có thể chuyển yêu cầu xử lý raw data thành sản phẩm tổng hợp tối thiểu theo mục đích, lựa chọn granularity và phép đo phù hợp, thiết kế pipeline tổng hợp trong ranh giới tin cậy, kiểm soát disclosure của nhóm nhỏ và truy vấn chồng lấn, xây dựng API/policy cho aggregate, đồng thời bảo vệ nguồn dữ liệu, bản sao, log, môi trường test và vòng đời retention/xóa theo nguyên tắc phân loại và minimization.
