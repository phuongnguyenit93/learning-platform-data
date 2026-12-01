# Chia sẻ aggregate: tối thiểu hóa dữ liệu khi công bố kết quả tổng hợp

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **chia sẻ aggregate** trong **minimization chia sẻ**, xác định khi nào nên xuất **số đếm, tổng, tỷ lệ, trung bình hoặc phân bố** thay vì raw records.
2. Phân biệt **aggregation**, **pseudonymization**, **anonymization**, **masking** và **quyền công bố dữ liệu**, tránh coi mọi dữ liệu tổng hợp mặc nhiên không thể nhận diện.
3. Thiết kế **ma trận purpose–recipient–metric–dimension–time window** để chỉ chia sẻ kết quả cần cho nhiệm vụ và giới hạn thao tác truy vấn.
4. Nhận diện rủi ro **nhóm nhỏ (small cells), singling out, differencing, membership inference, linkability, attribute disclosure và repeated queries**.
5. Lựa chọn và kết hợp biện pháp như **giới hạn dimension, coarsening, suppression, top/bottom coding, kiểm soát truy vấn, kiểm tra chồng lấn, giới hạn độ chính xác**, hoặc **differential privacy** khi được thiết kế đúng.
6. Xây pipeline **tính toán tại nguồn → review kết quả → phê duyệt chia sẻ → contract/API → quản lý retention và bản sao**.
7. Áp dụng classification, field label, least privilege, masking, logging, data minimization, retention, xóa, backup và bảo vệ dữ liệu kiểm thử trong luồng chia sẻ tổng hợp.
8. Viết ví dụ SQL, API contract, metadata policy, kiểm thử và tiêu chí nghiệm thu cho một hệ thống báo cáo có nhiều bên nhận.

> **Nguyên tắc:** “Chỉ chia sẻ aggregate” có nghĩa **không truyền dữ liệu cá nhân chi tiết nếu bên nhận chỉ cần kết quả thống kê**. Tuy vậy, **một tổng, một tỷ lệ hoặc một câu trả lời có/không vẫn có thể tiết lộ thông tin về cá nhân** khi nhóm quá nhỏ hoặc có dữ liệu phụ trợ. Aggregate cần **được đánh giá riêng trước khi chia sẻ**, không mặc nhiên được gắn nhãn PUBLIC.

Bài thuộc chương **Minimization chia sẻ** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module này hướng tới chính sách phân loại và tối thiểu hóa từ kiểm kê, nhãn nhạy cảm, mục đích, phạm vi chia sẻ đến masking, giới hạn thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời. Chủ đề tập trung vào **dữ liệu thực sự rời khỏi phạm vi kiểm soát của bên giữ nguồn**, dù qua API, báo cáo, dashboard, file xuất, data product, event hoặc bên thứ ba.

## 1. Chia sẻ aggregate là gì?

**Aggregate** là kết quả tính toán từ nhiều giá trị hoặc bản ghi, ví dụ:

- **COUNT:** số đơn đã hoàn tất theo tuần.
- **SUM:** tổng sản lượng theo nhóm sản phẩm.
- **AVG:** giá trị trung bình theo kỳ.
- **RATIO:** tỷ lệ đơn giao đúng hạn.
- **HISTOGRAM:** phân bố số đơn theo các khoảng.
- **PERCENTILE:** phân vị phục vụ theo dõi hiệu năng.
- **TOP-K:** các nhóm được quan sát nhiều nhất theo mục đích đã duyệt.

**Chia sẻ aggregate** là cung cấp **kết quả có mức chi tiết, phạm vi, người nhận và thời hạn phù hợp**, thay vì chuyển danh sách raw records để bên nhận tự tính.

### 1.1. Ví dụ đơn giản

Đội vận hành cần trả lời:

> Có bao nhiêu đơn hàng vật lý đã giao theo vùng trong tuần vừa qua?

**Không nên mặc định gửi:**

~~~text
order_id, customer_id, email, phone, full_address,
delivery_timestamp, payment_reference, support_note
~~~

**Có thể chỉ cần:**

~~~text
report_week, approved_delivery_region, delivered_order_count
~~~

Một query hoặc service sở hữu dữ liệu tính số đếm trong ranh giới có quyền, sau đó mới xuất bảng aggregate đã được đánh giá. Bên nhận không cần nhận email, địa chỉ hoặc ghi chú hỗ trợ chỉ để tạo biểu đồ số đơn.

### 1.2. Tại sao “aggregate” chưa đồng nghĩa “anonymous”?

Giả sử báo cáo có:

| Vùng | Tuần | Số đơn |
|---|---|---:|
| A | W1 | 220 |
| B | W1 | 3 |
| C | W1 | 1 |

Nếu ai đó biết trong vùng C chỉ có một người dùng dịch vụ, kết quả **1** có thể tiết lộ một giao dịch của người đó. Ngay cả khi không có tên, báo cáo vẫn có rủi ro **liên kết và suy luận**.

Do đó, **trạng thái tổng hợp** là mô tả phương pháp xử lý, không phải kết luận pháp lý hoặc chứng minh đã ẩn danh.

### 1.3. Không phải mọi trường hợp đều nên dùng aggregate

Nếu bên giao hàng cần biết **địa chỉ của đúng đơn được giao**, một số đếm aggregate không đủ cho nhiệm vụ. Khi đó hãy chia sẻ **field cần thiết, đúng bản ghi, đúng thời gian, đúng bên nhận**, với quyền hẹp và retention phù hợp. Minimization là **chia sẻ vừa đủ**, không phải cấm mọi dữ liệu chi tiết.

## 2. Phân biệt aggregate, masking và de-identification

| Khái niệm | Thao tác | Điều vẫn cần xem |
|---|---|---|
| **Aggregation** | Tính chỉ số từ nhiều bản ghi | Nhóm nhỏ, truy vấn chồng lấn, dữ liệu phụ trợ |
| **Masking** | Ẩn toàn bộ hoặc một phần giá trị | Giá trị có thể còn nhận diện hoặc bản rõ vẫn ở nguồn |
| **Redaction** | Loại nội dung không nên hiển thị | Có bỏ hết thông tin cần loại không? |
| **Pseudonymization** | Thay định danh bằng mã/giá trị thay thế | Bản ánh xạ và khả năng liên kết vẫn tồn tại |
| **Generalization/coarsening** | Giảm độ chi tiết của vùng/thời gian/thuộc tính | Nhóm nhỏ hoặc dữ liệu hiếm vẫn có thể bị nhận diện |
| **Anonymization** | Xử lý để giảm khả năng nhận diện theo tiêu chí áp dụng | Cần bằng chứng đánh giá bối cảnh, đối tượng và phương pháp |
| **Differential privacy (DP)** | Cơ chế có bảo đảm thống kê theo định nghĩa/tham số cụ thể | Utility, privacy budget, composition và triển khai chính xác |
| **Secure aggregation** | Hạn chế bên tổng hợp nhìn đóng góp riêng lẻ theo giao thức | Output chung vẫn cần kiểm soát disclosure |

### 2.1. Hash ID rồi GROUP BY vẫn có thể nhạy cảm

Một dataset nhóm theo **hash(customer_id)** về bản chất có thể tạo mỗi nhóm một cá nhân. Việc bỏ tên hoặc thay ID bằng hash **không làm số đơn theo từng người trở thành tổng hợp an toàn công bố**.

### 2.2. Không đánh đồng dữ liệu aggregate và quyền dùng dữ liệu

Báo cáo không chứa dữ liệu định danh trực tiếp vẫn phải gắn với **purpose và bên nhận đã được xem xét**. Nếu quyền xử lý hay chia sẻ chưa phù hợp, chạy aggregate tại nguồn không tự tạo quyền công bố.

### 2.3. Tên field không đủ để kết luận an toàn

Một field tên **zone_count** có thể là thống kê nhiều người, nhưng cũng có thể là số đếm của một địa chỉ duy nhất. Cần xem **lineage, dimension, filter, thời gian, mẫu số, số chủ thể và thông tin phụ trợ**.

## 3. Bắt đầu từ mục đích và kết quả cần chia sẻ

Một thiết kế tổng hợp nên trả lời:

1. **Purpose:** bên nhận cần ra quyết định gì?
2. **Metric:** chỉ số nào đủ để ra quyết định đó?
3. **Population:** những bản ghi/chủ thể nào được phép đóng góp?
4. **Dimensions:** được phép nhóm theo thuộc tính nào?
5. **Time window:** cần giờ, ngày, tuần hay tháng?
6. **Precision:** cần số nguyên, khoảng, tỷ lệ làm tròn hay giá trị chính xác?
7. **Recipients:** ai được xem, tải, gọi API hoặc chia sẻ tiếp?
8. **Query control:** được dùng các bộ lọc nào, số lần truy vấn bao nhiêu?
9. **Output classification:** kết quả có thể tiết lộ gì?
10. **Retention:** người nhận và các bản sao được giữ trong điều kiện nào?

### 3.1. Ma trận purpose–metric

| Purpose | Outcome | Aggregate có thể đủ | Không cần xuất |
|---|---|---|---|
| OPERATIONS_REPORT | Định biên kho theo nhóm hàng | Count theo nhóm/tuần | Email, địa chỉ, ghi chú |
| DELIVERY_PERFORMANCE | Theo dõi tỷ lệ giao đúng hạn | Số đơn đúng hạn và tổng đơn theo vùng/kỳ đã duyệt | Raw địa chỉ, phone |
| PRODUCT_TRENDS | Ước lượng nhu cầu sản phẩm | Count hoặc distribution theo nhóm sản phẩm | Customer history từng người |
| SUPPORT_CAPACITY | Sắp xếp nhân lực | Count ticket theo loại và kỳ | Nội dung ticket hoặc hồ sơ khách |
| PAYMENT_OPERATIONS | Đối chiếu tổng khối lượng xử lý | Aggregate theo trạng thái/kỳ nếu đủ | Toàn bộ thông tin giao dịch cá nhân |
| SYSTEM_RELIABILITY | Theo dõi latency | Percentiles/histogram theo service | Raw request body hoặc token |

Các metric trên chỉ là **phương án có thể xem xét**; một số báo cáo cần độ chi tiết hơn để giải quyết vấn đề cụ thể. Bất kỳ mở rộng nào cũng cần ghi rõ lý do.

### 3.2. Chọn độ chi tiết phù hợp

Nếu nhóm điều hành chỉ cần xu hướng tháng, xuất dữ liệu mỗi phút có thể tạo điều kiện suy luận thói quen và làm tăng khả năng liên kết không cần. Nếu chỉ cần quận, không xuất tọa độ GPS chính xác.

Tuy nhiên, giảm độ chi tiết quá mức có thể làm mất khả năng phân tích đúng. Mục tiêu là **mức chi tiết thấp nhất vẫn đáp ứng outcome có căn cứ**, sau đó đánh giá rủi ro disclosure thực tế.

### 3.3. Một dataset có nhiều bên nhận

Không coi “reporting dataset đã duyệt” là đủ cho mọi bên nhận. BI nội bộ, đối tác vận chuyển và báo cáo công khai có:

- Mục đích khác nhau.
- Thông tin phụ trợ khác nhau.
- Quyền tải và chia sẻ lại khác nhau.
- Năng lực thực hiện nhiều truy vấn khác nhau.
- Nghĩa vụ và retention khác nhau.

Có thể cần **ba phiên bản aggregate** thay vì một file chung mở quyền cho tất cả.

## 4. Luồng thiết kế chia sẻ aggregate

~~~mermaid
flowchart TD
    A["Yêu cầu chia sẻ metric"] --> B["Purpose/recipient review"]
    B --> C["Inventory nguồn, category, lineage"]
    C --> D["Chọn population, fields, dimensions, time"]
    D --> E["Tính trong boundary được duyệt"]
    E --> F["Disclosure risk assessment"]
    F --> G{"Kết quả đủ điều kiện?"}
    G -- "Không" --> H["Coarsen / suppress / limit query / review"]
    H --> F
    G -- "Có" --> I["Approved output contract + classification"]
    I --> J["Authorize recipient and allowed operation"]
    J --> K["API / report / export"]
    K --> L["Audit, retention, copy/partner controls"]
    L --> M["Monitor + re-review when change"]
~~~

Luồng này phân biệt rõ **tính ra aggregate** và **cho phép chia sẻ aggregate**. Một query hoàn thành về mặt kỹ thuật chưa có nghĩa kết quả có thể công bố.

### 4.1. Hai ranh giới cần kiểm soát

**Ranh giới xử lý dữ liệu nguồn:** người/workload nào đọc raw, trong purpose gì và có tạo bản sao hay không.

**Ranh giới công bố kết quả:** ai được nhận metric nào, mức chi tiết nào, giữ bao lâu và có thể truy vấn thêm hay không.

Phải bảo vệ cả hai, vì một bên nhận aggregate có thể không được quyền raw data, còn service tính aggregate có thể cần quyền đọc một tập field hẹp ở nguồn.

### 4.2. Ưu tiên tính tại nguồn

Khi phù hợp, dùng:

- SELECT chỉ những cột cần cho phép tính.
- WHERE giới hạn scope theo tenant/kỳ.
- GROUP BY và phép tổng hợp trong database hoặc service nguồn.
- Output allowlist.
- Disclosure review trước khi xuất.
- Không tạo raw CSV/Parquet tại BI chỉ để tính số đếm.

**Tính tại nguồn giảm sự lan truyền bản rõ**, nhưng vẫn cần đánh giá kết quả và bản tạm/log của job.

## 5. Các dạng aggregate và rủi ro tương ứng

| Dạng | Ví dụ | Rủi ro đáng xem |
|---|---|---|
| **COUNT** | Số đơn trong vùng | Có/không có một người; nhóm một người |
| **SUM** | Tổng tiền giao dịch của một nhóm | Có thể tiết lộ số tiền cá nhân ở nhóm nhỏ |
| **AVG** | Giá trị đơn trung bình | Kết hợp COUNT để suy ra tổng; nhóm hiếm |
| **MIN/MAX** | Giá trị thấp/cao nhất | Có thể chính là giá trị của một cá nhân |
| **RATIO/RATE** | Tỷ lệ giao đúng hạn | Mẫu số nhỏ, tròn số, suy luận nhóm còn lại |
| **PERCENTILE** | p95 latency theo loại tác vụ | Nhóm nhỏ hoặc metadata nhạy cảm |
| **HISTOGRAM** | Phân bố theo độ tuổi/khu vực | Nhóm hiếm, tổ hợp bin mỏng |
| **TOP-K** | Top nhóm tìm kiếm | Category hiếm có thể tiết lộ hành vi |
| **CROSS-TAB** | Vùng × tuần × loại sản phẩm | Các ô rất nhỏ dù tổng chung lớn |
| **MODEL SCORE** | Điểm dự báo trung bình | Membership/inference khi có truy vấn chồng lấn |

Không có dạng nào mặc nhiên an toàn. Phân tích phải dựa vào **khả năng suy ra thông tin ở recipient**.

### 5.1. COUNT và membership inference

Nếu chỉ có một người trong nhóm, COUNT=1 có thể xác nhận một hoạt động. Ngay cả count lớn, phép so sánh **có và không có một người** vẫn có thể tạo thông tin.

### 5.2. AVG kết hợp COUNT

Với **COUNT = n** và **AVG = a**, người nhận có thể tính **SUM = n × a**, trong giới hạn độ chính xác đã công bố. Nếu họ biết n−1 giá trị từ nguồn khác, giá trị còn lại có thể bị suy ra.

### 5.3. Tỷ lệ với mẫu số nhỏ

Báo cáo “100% đúng hạn” ở một vùng chỉ có một đơn thực chất có thể nói về **đúng một trường hợp**. Vì vậy cần review **mẫu số và dữ liệu đầu vào**, không chỉ format phần trăm.

### 5.4. MIN/MAX và giá trị cực trị

MIN/MAX thường gắn với một quan sát cụ thể. Nếu metric thuộc vùng nhạy cảm, cực trị có thể tiết lộ giá trị cá nhân ngay cả khi có nhiều bản ghi. Cần xem mục đích, nhóm đóng góp và cách công bố.

## 6. Cần phân biệt số bản ghi và số chủ thể

Một nhóm có **200 đơn** chưa chắc có **200 khách hàng**. Có thể một người đặt 198 đơn, hai người còn lại đặt mỗi người một đơn.

### 6.1. Vì sao ảnh hưởng tới đánh giá rủi ro?

Nếu chính sách disclosure muốn đánh giá việc một cá nhân có bị cô lập không, chỉ dùng **COUNT(orders)** có thể dẫn tới đánh giá sai. Cần xem số **distinct contributing subjects**, mức đóng góp tối đa mỗi chủ thể và loại dữ liệu nguồn.

### 6.2. Ví dụ

| Nhóm | Số bản ghi | Số khách khác nhau | Nhận định |
|---|---:|---:|---|
| A | 120 | 115 | Nhiều chủ thể đóng góp |
| B | 120 | 2 | Ít chủ thể, đóng góp lệch |
| C | 10 | 10 | Có thể vẫn nhạy cảm theo ngữ cảnh |

Nhóm B **không nên được coi ít rủi ro chỉ vì count lớn**. Nhóm C dù đủ số chủ thể theo một ngưỡng giả định vẫn có thể có rủi ro liên kết từ thông tin phụ trợ.

### 6.3. Contribution bounding

Nếu dùng phương pháp bảo vệ thống kê, có thể cần **giới hạn mức đóng góp của mỗi cá nhân** trước khi tính chỉ số. Một người không nên có ảnh hưởng không giới hạn tới kết quả nếu mục tiêu cơ chế bảo vệ phụ thuộc giới hạn đóng góp.

Cách giới hạn phải tương thích nghiệp vụ: đếm đơn khác với đếm khách có đơn; không được âm thầm đổi metric rồi trình bày như cùng một chỉ số.

## 7. Small cells và nhóm hiếm

**Small cell** là ô tổng hợp có ít quan sát hoặc ít chủ thể đóng góp theo tiêu chí đánh giá, khiến khả năng suy ra thông tin tăng.

### 7.1. Ví dụ đa chiều

Bảng tổng theo **vùng** có thể có đủ nhiều đơn:

| Vùng | Tổng đơn |
|---|---:|
| North | 300 |
| South | 250 |

Nhưng khi thêm **loại sản phẩm nhạy cảm × ngày**, một ô có thể chỉ còn một đơn:

| Vùng | Ngày | Nhóm sản phẩm | Số đơn |
|---|---|---|---:|
| North | D1 | Common | 80 |
| North | D1 | Rare-X | 1 |

Sự kết hợp nhiều dimension làm tăng nguy cơ ngay cả khi mỗi dimension riêng lẻ là bình thường.

### 7.2. Khái niệm mức chi tiết an toàn

Có thể cân nhắc:

- Vùng rộng hơn.
- Khoảng thời gian dài hơn.
- Ít chiều phân nhóm hơn.
- Nhóm sản phẩm ở taxonomy cao hơn.
- Giới hạn những filter đủ làm mỏng population.
- Xem số chủ thể khác nhau.
- Xem thông tin công khai hoặc bên nhận đang có.

Độ chi tiết chấp nhận được không chỉ phụ thuộc một số đếm; còn phụ thuộc **ý nghĩa thuộc tính, khả năng liên kết, hậu quả disclosure và đối tượng nhận**.

### 7.3. Không có ngưỡng phổ quát

Một tổ chức có thể định nghĩa **minimum cell size** cho sản phẩm dữ liệu cụ thể, nhưng không nên tuyên bố có một ngưỡng k chung bảo đảm ẩn danh cho mọi dataset.

Nếu chỉ dùng k-anonymity hoặc cell-size threshold mà không xét truy vấn chồng lấn, tính đồng nhất thuộc tính, người nhận và dữ liệu phụ trợ, vẫn có nguy cơ lộ.

## 8. Differencing attack: phép trừ giữa các bảng kết quả

Một rủi ro quan trọng của chia sẻ aggregate là **nhiều kết quả riêng lẻ trông vô hại có thể được kết hợp để tiết lộ người cụ thể**.

### 8.1. Ví dụ

Giả sử dashboard công bố:

~~~text
Total orders in region X this week:          16
Total orders in region X excluding store S:  15
~~~

Suy ra số đơn của **store S** là 1. Nếu store S gắn với một khách/đơn có thể nhận biết, người nhận có thêm thông tin đáng kể.

Một ví dụ khác:

~~~text
Count before a new customer's transaction = 40
Count after the known transaction          = 41
~~~

Thay đổi **+1** có thể xác nhận hoạt động của người đó nếu người nhận biết thời điểm và phạm vi.

### 8.2. Vì sao suppression một ô không đủ?

Nếu bảng chi tiết che một ô nhưng vẫn công bố **tổng hàng, tổng cột hoặc các bảng chồng lấn**, giá trị đã che có thể bị giải ra bằng phép trừ.

Ví dụ:

~~~text
All categories count = 100
Visible categories   = 60 + 35
Suppressed category  = 100 - 95 = 5
~~~

Một ô “suppressed” nhưng tổng vẫn cho phép suy ra **5** là một kiểu **complementary disclosure**.

### 8.3. Biện pháp giảm rủi ro

- Kiểm tra các bảng/tổng được phát hành cùng lúc.
- Hạn chế filter cho phép tạo tập đối xứng/chồng lấn hẹp.
- **Complementary suppression:** che thêm ô hoặc tổng cần thiết để không suy ngược.
- Cố định những phép tổng hợp được duyệt thay vì truy vấn tùy ý.
- Xem **query history**, ngữ cảnh và tập báo cáo đã cung cấp.
- Dùng cơ chế DP có quản lý budget nếu phù hợp và được triển khai đúng.
- Giảm độ chính xác hoặc kết hợp nhóm khi không làm mất giá trị cần thiết.

**Không tuyên bố một vài ô bị che là đủ chống differencing** nếu chưa kiểm tra các bảng và truy vấn liên quan.

## 9. Membership, attribute inference và liên kết dữ liệu

### 9.1. Membership inference

Người nhận tìm cách xác định **một cá nhân có thuộc tập được tính hay không**. Điều này có thể xảy ra qua count, tỷ lệ, score hoặc câu trả lời yes/no.

### 9.2. Attribute inference

Biết một người thuộc nhóm, người nhận suy ra một thuộc tính không được công bố trực tiếp. Ví dụ tập các trường hợp thuộc nhóm rất nhỏ và tất cả đều có cùng thuộc tính nhạy cảm.

### 9.3. Linkability

Hai dataset aggregate có thể kết hợp theo **vùng, thời gian, nhóm hoặc khóa giả định** để thu hẹp tập người. Các đối tác khác nhau có dữ liệu bổ trợ khác nhau nên cùng một bảng có thể có mức rủi ro không giống nhau.

### 9.4. Auxiliary information

Nguồn thông tin phụ trợ gồm:

- Tin công khai về một sự kiện.
- Danh sách thành viên, địa điểm hoặc hoạt động của một nhóm nhỏ.
- Báo cáo kỳ trước.
- Dữ liệu đã được đối tác sở hữu hợp lệ.
- Dữ liệu mua từ bên khác.
- Các truy vấn khác mà recipient được phép chạy.

Đánh giá disclosure phải dựa trên **threat model và bối cảnh người nhận**, không giả định người nhận không biết gì.

## 10. Tập biện pháp bảo vệ aggregate

Không có biện pháp đơn lẻ phù hợp mọi loại metric và bên nhận.

| Biện pháp | Tác dụng | Giới hạn |
|---|---|---|
| **Coarsening** | Giảm granularity vùng/thời gian/thuộc tính | Có thể giảm utility; nhóm hiếm vẫn tồn tại |
| **Cell suppression** | Không công bố ô không đạt rule | Có thể suy ra từ tổng khác |
| **Complementary suppression** | Giảm suy ngược ô bị che | Đòi xem cấu trúc tổng và bảng kết hợp |
| **Top/bottom coding** | Gom giá trị cực trị vào khoảng | Không luôn ngăn nhận diện qua bối cảnh |
| **Rounding** | Giảm độ chính xác trình bày | Không tự bảo đảm riêng tư, nhất là truy vấn lặp |
| **Query allowlist** | Hạn chế nhóm/filter/metric được phép | Cần quản lý version và thay đổi |
| **Recipient scoping** | Chỉ bên có nhiệm vụ được xem | Bên nhận vẫn có thể suy luận từ kết quả |
| **Rate/quota limits** | Hạn chế khai thác nhiều truy vấn | Không thay proof về output disclosure |
| **Contribution bounding** | Giảm ảnh hưởng một chủ thể | Cần định nghĩa đơn vị đóng góp và metric đúng |
| **Differential privacy** | Bảo đảm thống kê theo cơ chế/tham số chính xác | Có trade-off utility, budget, và triển khai khó |
| **Human review** | Xem ngữ cảnh/nhóm hiếm | Khó scale, có thể không nhất quán |
| **Restricted release** | Chia sẻ trong môi trường có quyền hẹp | Không tự loại rủi ro suy luận |

### 10.1. Chọn biện pháp theo hậu quả

Một báo cáo vận hành về số đơn theo các vùng lớn có thể cần ít biện pháp phức tạp hơn một bảng thống kê hành vi cá nhân cực kỳ nhạy cảm theo khu vực nhỏ.

Cần xem:

- Tính nhạy cảm của dữ liệu/nhóm.
- Hậu quả nếu membership hoặc attribute bị suy ra.
- Độ chi tiết và số chủ thể đóng góp.
- Lịch sử công bố và khả năng lặp truy vấn.
- Recipient, khả năng truy xuất, reuse và chia sẻ tiếp.
- Độ chính xác nghiệp vụ tối thiểu.

### 10.2. Không sửa metric mà không công bố ý nghĩa

Nếu dashboard che nhóm nhỏ hoặc làm tròn số, cần diễn giải phương pháp phù hợp để người dùng không coi kết quả như số liệu chính xác tuyệt đối. Không làm sai báo cáo âm thầm để đổi lấy cảm giác an toàn.

## 11. Suppression đúng cách và rủi ro complementary disclosure

### 11.1. Primary suppression

Không hiển thị ô vi phạm ngưỡng đã được đánh giá. Ví dụ ô có quá ít chủ thể đóng góp bị hiển thị **SUPPRESSED**.

### 11.2. Complementary suppression

Nếu có tổng hàng/cột hoặc bảng liên quan, phải xem liệu **tính ngược** ô đã che có còn khả thi không. Có thể cần che thêm ô, không xuất tổng hoặc điều chỉnh cách nhóm.

### 11.3. Ví dụ

| Nhóm | Giá trị công bố |
|---|---:|
| A | 48 |
| B | 37 |
| C | SUPPRESSED |
| TOTAL | 90 |

Người nhận suy ra C = 90 − 48 − 37 = **5**.

Nếu công bố này có rủi ro, không thể chỉ thay 5 thành SUPPRESSED; cần xử lý **total hoặc ô khác** theo thiết kế phù hợp.

### 11.4. Kiểm thử liên báo cáo

Đánh giá:

- Tổng theo ngày và theo tuần.
- Tổng theo nhóm và theo vùng.
- Báo cáo theo tenant và toàn tổ chức.
- Phiên bản trước và sau bổ sung filter.
- Export qua các API khác nhau.
- Dashboard và file CSV được chia sẻ cho cùng recipient.

Một disclosure policy áp cho từng request độc lập có thể bỏ sót rủi ro khi kết hợp nhiều kết quả.

## 12. Differential privacy: áp dụng có điều kiện

**Differential privacy (DP)** là một khung bảo vệ thống kê mô tả mức thay đổi phân phối output khi dữ liệu của một cá thể thay đổi theo định nghĩa lân cận được chọn.

### 12.1. Những thành phần cần thiết

Một triển khai cần làm rõ:

- **Đơn vị bảo vệ:** record, user hay một đơn vị khác?
- **Neighboring datasets:** khác nhau ở một record hay toàn bộ đóng góp của một người?
- **Sensitivity của query:** mức một cá thể có thể tác động tới output.
- **Mechanism:** cơ chế nhiễu hoặc cơ chế khác đáp ứng bảo đảm đã chọn.
- **Tham số riêng tư:** ví dụ epsilon, delta theo cơ chế thích hợp.
- **Contribution bounding:** giới hạn số/lượng đóng góp.
- **Composition/privacy budget:** nhiều lần xuất kết quả tiêu tốn ngân sách riêng tư thế nào?
- **Utility:** độ chính xác còn đủ cho quyết định nghiệp vụ không?
- **Audit/versioning:** ai được truy vấn, tham số nào được dùng, bao nhiêu lần?

### 12.2. Không coi thêm nhiễu tùy ý là DP

Một pipeline tạo:

~~~text
released_count = true_count + random_integer(-2, 2)
~~~

không được tuyên bố là differential privacy chỉ vì cộng số ngẫu nhiên. Phải có **cơ chế, giả định, tham số và phân tích bảo đảm** phù hợp.

### 12.3. DP không tự cấp quyền công bố

Dù cơ chế DP được triển khai đúng, tổ chức vẫn cần xem **mục đích, điều kiện xử lý, bên nhận, retention, độ tin cậy kết quả và các nghĩa vụ áp dụng**.

### 12.4. Noise và tính chính xác

Thêm nhiễu có thể làm chỉ số âm, không cộng được thành tổng hoặc dao động giữa các lần công bố. Cần định nghĩa cách diễn giải và hậu xử lý thống nhất, đồng thời đánh giá ảnh hưởng tới mục đích.

Không chọn DP chỉ để dùng một thuật ngữ bảo mật; biện pháp phải tương xứng với threat model và nguồn lực.

## 13. Aggregation ở nguồn thay vì export raw dataset

~~~mermaid
flowchart LR
    A[("Protected order records")] --> B["Filter by approved population"]
    B --> C["Project required fields"]
    C --> D["GROUP BY / aggregation"]
    D --> E["Small-group and disclosure review"]
    E --> F["Approved aggregate dataset"]
    F --> G["Scoped report API"]
    G --> H["Approved recipient"]
    A --> I["Source retention / deletion"]
    F --> J["Output retention / deletion"]
    C --> K["Safe job metadata and audit"]
~~~

### 13.1. Giảm egress

Thay vì ETL chuyển mọi field rồi mới tính ở BI, hãy xem khả năng:

- Query trong database nguồn.
- Service nguồn tạo report theo operation đã duyệt.
- View/materialized aggregate có quyền riêng.
- Batch job trong protected processing boundary.
- Federated aggregation nếu nhiều đơn vị không thể chia sẻ raw.

Mục tiêu là **raw không rời khỏi boundary chỉ vì recipient cần một chỉ số**.

### 13.2. Tại sao nguồn vẫn cần least privilege?

Reporting worker phải có quyền theo scope nguồn và phép tính cần thiết; không nên cấp **SELECT * trên mọi bảng** chỉ vì job đặt gần database.

### 13.3. Kiểm soát dữ liệu tạm

Dù không export raw chính thức, compute engine có thể tạo:

- Spill file.
- Temporary table.
- Query result cache.
- Retry payload.
- Notebook output.
- Debug log.
- Object storage staging.

Các bản sao này phải nằm trong data inventory và có **quyền, retention, cleanup** phù hợp.

## 14. SQL: chỉ chia sẻ những cột aggregate được duyệt

Giả sử bảng đơn hàng:

~~~sql
CREATE TABLE orders (
    order_id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    product_group VARCHAR(80) NOT NULL,
    order_status VARCHAR(32) NOT NULL,
    delivery_region VARCHAR(80),
    customer_email VARCHAR(254),
    shipping_address TEXT,
    payment_reference VARCHAR(128),
    completed_at TIMESTAMP
);
~~~

### 14.1. Anti-pattern: export toàn bộ bản ghi

~~~sql
-- Không dùng làm nền tảng báo cáo chỉ cần count.
SELECT *
FROM orders
WHERE completed_at >= :from_time
  AND completed_at < :to_time;
~~~

Câu lệnh này trả cả contact, địa chỉ và tham chiếu không cần cho mục đích đếm.

### 14.2. Query tối thiểu hơn

~~~sql
-- PostgreSQL-like SQL để minh họa cấu trúc.
SELECT
    delivery_region,
    DATE_TRUNC('week', completed_at) AS report_week,
    COUNT(*) AS delivered_order_count
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND order_status = 'DELIVERED'
  AND completed_at >= :from_time
  AND completed_at < :to_time
GROUP BY
    delivery_region,
    DATE_TRUNC('week', completed_at);
~~~

**authorized_tenant_id** phải đến từ security context server, không tin tenant ID do client tự khai. Kết quả phải qua disclosure policy trước khi xuất.

### 14.3. Query với số chủ thể đóng góp

Nếu mô hình dữ liệu cho phép đếm số cá nhân khác nhau, có thể tính thêm thông tin **nội bộ cho disclosure review**:

~~~sql
SELECT
    delivery_region,
    DATE_TRUNC('week', completed_at) AS report_week,
    COUNT(*) AS order_count,
    COUNT(DISTINCT customer_id) AS contributor_count
FROM approved_order_reporting_source
WHERE tenant_id = :authorized_tenant_id
  AND completed_at >= :from_time
  AND completed_at < :to_time
GROUP BY delivery_region, DATE_TRUNC('week', completed_at);
~~~

**contributor_count** có thể chỉ dùng trong boundary để đánh giá kết quả. Không mặc định gửi thêm thông tin này cho mọi recipient. Dữ liệu quan hệ giữa order và customer cần được xử lý trong ranh giới có quyền phù hợp.

### 14.4. Không coi HAVING là đầy đủ

Ví dụ:

~~~sql
-- Chỉ là điều kiện mẫu; chưa chống các bảng chồng lấn.
HAVING COUNT(DISTINCT customer_id) >= :approved_min_contributors
~~~

Dù filter giúp loại một số nhóm nhỏ, nó **không giải quyết differencing, homogeneity, liên kết dữ liệu hoặc multiple-query attacks**. Một pipeline an toàn cần đánh giá các vấn đề đó ở mức thiết kế sản phẩm dữ liệu.

### 14.5. Không cho người gọi truyền SQL tùy ý

Endpoint báo cáo không nên cho client tự gửi:

~~~text
SELECT COUNT(*) FROM sensitive_table
WHERE personal_identifier = <arbitrary value>
~~~

Hãy dùng operation catalog, allowed dimensions, validated filters, purpose và recipient scope.

## 15. Output contract và metadata của aggregate

Một data contract nên định nghĩa rõ không chỉ tên cột.

| Thuộc tính | Ví dụ |
|---|---|
| **report_id** | DELIVERY_COUNTS_BY_REGION_WEEK |
| **purpose_id** | OPERATIONS_REPORTING |
| **source_assets** | orders, delivery facts đã duyệt |
| **metric** | delivered_order_count |
| **population** | Đơn DELIVERED thuộc tenant được phép |
| **unit** | Đơn hàng, không phải khách hàng |
| **dimensions** | delivery_region, report_week |
| **time semantics** | Mốc hoàn tất được owner định nghĩa |
| **allowed filters** | Kỳ và vùng trong phạm vi |
| **disclosure rules** | Review nhóm nhỏ, kết hợp và quyền |
| **output classification** | Theo đánh giá kết quả |
| **recipient scope** | Reporting workload được phê duyệt |
| **export modes** | Dashboard/API; CSV nếu riêng được duyệt |
| **retention** | Policy cho output và bản sao |
| **version** | Report definition và data policy version |

### 15.1. YAML minh họa

~~~yaml
report_id: DELIVERY_COUNTS_BY_REGION_WEEK_V1
menu_topic: CHIA_SE_AGGREGATE
owner: operations_data_owner
review_state: NEEDS_REVIEW
purpose_id: OPERATIONS_REPORTING
source:
  asset_id: commerce.orders
  data_category_in_source:
    - BUSINESS_OPERATIONAL
    - PERSONAL_LOCATION
  raw_export_allowed: false
population:
  record_scope: APPROVED_TENANT
  accepted_order_state: DELIVERED
  time_reference: APPROVED_COMPLETION_TIME
metric:
  name: delivered_order_count
  unit: ORDER
  operation: COUNT
dimensions:
  - delivery_region
  - report_week
filter_policy:
  arbitrary_sql_allowed: false
  authorized_filters_only: true
output:
  columns:
    - delivery_region
    - report_week
    - delivered_order_count
  classification: REQUIRES_OUTPUT_REVIEW
  disclosure_policy_ref: AGGREGATE_DISCLOSURE_POLICY_V1
  approved_precision: POLICY_DEFINED
sharing:
  recipients:
    - approved_operations_reporting_workload
  onward_sharing: DENY_UNLESS_SEPARATELY_APPROVED
  bulk_export: REQUIRES_SEPARATE_REVIEW
lifecycle:
  output_retention_policy_ref: RET_OPERATIONS_AGGREGATE_V1
  raw_staging_allowed: false
  log_raw_inputs: false
review_triggers:
  - ADD_DIMENSION
  - CHANGE_FILTER
  - ADD_RECIPIENT
  - CHANGE_PURPOSE
  - CHANGE_SOURCE_SCHEMA
  - CHANGE_RETENTION
~~~

Đây là schema giả định phục vụ học tập, **không phải policy đã có hiệu lực**. Giá trị NEEDS_REVIEW nghĩa là chưa được phép mở sharing theo quyết định đó; phải nối tới quy tắc thực thi và approvals.

### 15.2. Input/output cần nhãn riêng

Một phép tổng hợp tạo dataset mới. Nhãn và quyền của output cần được xét theo kết quả và bối cảnh, không tự động **sao chép nhãn raw** hoặc tự động **hạ xuống PUBLIC**.

### 15.3. Tài liệu ngữ nghĩa metric

Hãy định nghĩa “delivered_order_count” là số đơn hay số kiện, đơn bị giao lại tính thế nào, đơn hủy có nằm trong mẫu số không. Một aggregate được bảo vệ nhưng **sai định nghĩa nghiệp vụ** vẫn gây quyết định sai.

## 16. API chia sẻ aggregate theo nhiệm vụ

### 16.1. Contract REST minh họa

~~~text
GET /reports/delivery-counts?period=approved-week
Authorization: workload token có quyền phù hợp

Response 200:
{
  "report_id": "DELIVERY_COUNTS_BY_REGION_WEEK_V1",
  "period": "DEMO_WEEK",
  "groups": [
    {
      "region": "DEMO_REGION_A",
      "delivered_order_count": 120
    }
  ],
  "disclosure_status": "APPROVED"
}
~~~

Không dùng response này để tuyên bố mọi vùng đều công bố được. Những group không đáp ứng disclosure policy có thể được xử lý khác theo contract.

### 16.2. Không tự cấp quyền bằng tham số purpose

Client không được gửi một chuỗi “public-reporting” rồi được phép truy vấn trên mọi tenant. Server cần kiểm chứng:

- Identity và vai trò workload.
- Purpose đã duyệt.
- Các tenant/region trong phạm vi.
- Operation và filter cho phép.
- Những dữ liệu output được release theo policy.
- Giới hạn truy vấn và export.
- Quyền người nhận và thời hạn.

### 16.3. Đường tải file là một quyền riêng

Một người được xem dashboard không mặc định được tải CSV hoặc cấp link chia sẻ công khai. **DOWNLOAD_AGGREGATE, EXPORT_BATCH, PUBLIC_RELEASE** có thể là những operation khác nhau với risk review riêng.

### 16.4. Client-side suppression là chưa đủ

Nếu API trả raw count rồi UI chỉ che số dưới ngưỡng, người dùng vẫn có thể xem payload trong network response. Suppression hoặc biến đổi cần được áp **trước khi dữ liệu rời ranh giới được phê duyệt**.

## 17. Spring Boot: DTO aggregate và policy gate

Ví dụ Java/Spring Boot sau minh họa cấu trúc xử lý, **không phải ứng dụng hoàn chỉnh có thể chạy nguyên văn**.

### 17.1. DTO không chứa raw field

~~~java
record RegionCountRow(
    String region,
    long deliveredOrderCount
) {}

record DeliveryReportResponse(
    String reportId,
    String period,
    java.util.List<RegionCountRow> groups
) {}
~~~

Không đưa customerEmail, shippingAddress, paymentReference hay supportNote vào response DTO vì các trường này không thuộc outcome đang xét.

### 17.2. Repository projection

~~~java
// Spring Data-style projection mô tả ý tưởng.
interface RegionCountProjection {
    String getRegion();
    Long getDeliveredOrderCount();
}

interface DeliveryAggregateRepository {
    java.util.List<RegionCountProjection> countDeliveredByRegion(
        String authorizedTenantId,
        java.time.Instant from,
        java.time.Instant to
    );
}
~~~

Cần query thật chỉ lấy input cần thiết, giới hạn tenant/period và quyền database; không viết SELECT * rồi loop qua entity trong application khi có thể pushdown phép tổng hợp.

### 17.3. Controller/service có authorization và disclosure review

~~~java
// Pseudocode Java, các component/exception được lược bỏ.
public DeliveryReportResponse report(
        AuthenticatedActor actor,
        ReportPeriod period) {

    if (!reportPolicy.canExecute(
            actor, "DELIVERY_COUNTS_BY_REGION_WEEK_V1",
            "OPERATIONS_REPORTING", period)) {
        throw new AccessDeniedException("Not authorized");
    }

    var scope = reportPolicy.resolveTrustedScope(actor, period);
    var computed = aggregateRepository.countDeliveredByRegion(
        scope.tenantId(), scope.from(), scope.to());

    var releasable = disclosureReview.reviewAndTransform(
        actor, computed, scope.reportPolicyVersion());

    return new DeliveryReportResponse(
        "DELIVERY_COUNTS_BY_REGION_WEEK_V1",
        scope.periodLabel(),
        releasable
    );
}
~~~

Cần bảo đảm **disclosureReview** không chỉ lọc nhóm nhỏ mà còn đánh giá **query history, phép lọc chồng lấn và recipient-specific risk** khi bối cảnh yêu cầu.

### 17.4. Không trả lỗi kèm raw data

Nếu query thất bại, response và log chỉ nên dùng error code/trace reference và metadata phù hợp. Không in SQL bind chứa email, địa chỉ hoặc tham số nhạy cảm.

### 17.5. Streaming và pagination

Nếu API xuất nhiều nhóm, cần giới hạn số kết quả, scope và tần suất request; phân trang không được biến thành cách lấy toàn bộ dataset chi tiết hoặc bypass các ô suppressed.

## 18. Kiểm soát quyền người nhận và onward sharing

Một bảng aggregate có thể được chia sẻ:

- Nội bộ cho lãnh đạo vận hành.
- Cho từng đối tác theo các đơn được phân công.
- Cho nhà cung cấp dịch vụ phân tích.
- Công bố công khai.
- Cho một công cụ AI tạo tóm tắt.

Các luồng này không nên dùng chung một quyết định **ALLOW_ALL**.

### 18.1. Ma trận chia sẻ

| Recipient | Purpose | Phạm vi hợp lý | Biện pháp |
|---|---|---|---|
| Operations BI | Theo dõi vận hành | Kỳ và region được duyệt | Role và report contract |
| Delivery Partner A | Đánh giá nhiệm vụ của A | Chỉ giao dịch của A | Partner scope + disclosure review |
| Finance Team | Đối chiếu nội bộ | Tổng hoặc metric đã duyệt | Không mặc định cần raw PII |
| External Analyst | Nghiên cứu theo điều kiện | Dataset đã xem xét riêng | Hợp đồng, phép tính, hạn truy cập |
| Public Dashboard | Thông tin công khai | Metric có đánh giá công bố rộng | Review đối tượng/nhóm/bảng kết hợp |
| AI Reporting Tool | Tóm tắt báo cáo | Kết quả tổng hợp tối thiểu | Tool access, retention và recipient review |

### 18.2. Onward sharing

Ngay cả khi bên đầu tiên được phép đọc aggregate, việc gửi tiếp cho đối tác khác hoặc dùng huấn luyện mô hình có thể là **mục đích/người nhận mới**. Cần điều kiện chia sẻ tiếp, kiểm soát hợp đồng và quy trình phê duyệt tương ứng.

### 18.3. Không coi “đối tác nội bộ” là đủ

Một affiliate hoặc công ty cùng nhóm vẫn có thể là một bên nhận với quyền và mục đích khác. Không dùng nhãn **INTERNAL** để tự động cho tất cả service/đơn vị truy cập.

## 19. Xem xét phân loại và tính nhạy cảm của aggregate

### 19.1. Các câu hỏi đánh giá

1. Có bao nhiêu cá nhân/chủ thể đóng góp?
2. Có thể xác định một người qua dimension, thời gian hoặc nhóm hiếm?
3. Bên nhận có dữ liệu phụ trợ nào?
4. Kết quả thuộc loại thông tin nhạy cảm nào?
5. Có được suy ra hành vi, sức khỏe, tài chính, vị trí hoặc sở thích nhạy cảm không?
6. Có thể dùng truy vấn khác để tính ngược?
7. Từng người đóng góp nhiều hay ít?
8. Có bị ảnh hưởng bởi kết hợp nhiều bản release không?
9. Mức chi tiết này có thật cần cho purpose?
10. Bên nhận có quyền tải, giữ hoặc chia sẻ tiếp?

### 19.2. Sensitivity có thể đổi sau phép biến đổi, nhưng không tự động

Một số liệu tổng hợp theo vùng lớn có thể được review ở mức bảo vệ khác so với địa chỉ gốc. Nhưng nếu aggregate có một người hoặc dimension cực hiếm, vẫn có thể cần hạn chế mạnh.

### 19.3. Có thể có rủi ro kinh doanh dù không chứa PII

Aggregate còn có thể tiết lộ **doanh số, quy mô khách hàng, hiệu quả vận hành hoặc bí mật thương mại**. Data classification không chỉ là tìm email/phone; cần đánh giá giá trị và tác động tới tổ chức.

## 20. Privacy impact và threat model cho chia sẻ aggregate

### 20.1. Các đối tượng có thể bị ảnh hưởng

- Cá nhân có hành vi được phản ánh qua kết quả.
- Nhóm nhỏ hoặc nhóm nhạy cảm.
- Đối tác sở hữu dữ liệu thành phần.
- Khách hàng hoặc nhân viên bị suy luận hành vi.
- Tổ chức khi lộ dữ liệu kinh doanh.

### 20.2. Những khả năng của người nhận

Một threat model không nên chỉ giả định người nhận xem một bảng rồi dừng. Họ có thể:

- Chạy nhiều query được phép.
- Chọn filter hiếm hoặc khoảng thời gian hẹp.
- So sánh nhiều kỳ.
- Kết hợp với dữ liệu công khai hoặc dữ liệu riêng họ có.
- Gọi nhiều endpoint hoặc tải nhiều định dạng.
- Chia sẻ với công cụ AI/đối tác phụ.
- Dùng phần trăm/tổng để tính ngược số đếm.

### 20.3. Rủi ro trước và sau kiểm soát

Rà soát:

- **Raw exposure:** dữ liệu chi tiết có rời boundary không?
- **Output disclosure:** nhóm/tổng có thể tiết lộ gì?
- **Unauthorized reuse:** có mục đích mới không?
- **Retention:** kết quả lưu ở đâu và bao lâu?
- **Copies:** cache, export, email, BI, backup, SDK?
- **Residual risk:** còn nguy cơ gì sau suppression/coarsening/DP?

Đây là đánh giá theo bối cảnh, không phải một công thức tự động chứng minh đã đáp ứng mọi yêu cầu pháp lý.

## 21. Hợp đồng chia sẻ, version và change management

Một dataset aggregate cần có **người chịu trách nhiệm và quy trình thay đổi**.

### 21.1. Những thay đổi cần review

- Thêm dimension mới (ví dụ từ vùng sang phường).
- Giảm time window từ tuần xuống ngày/giờ.
- Cho phép filter theo nhóm sản phẩm nhạy cảm.
- Thêm metric MIN/MAX hoặc count theo từng người.
- Thêm recipient hoặc mở export công khai.
- Giữ output lâu hơn.
- Kết hợp với dataset mới.
- Thay suppression/disclosure rule.
- Đổi cách tính hoặc định nghĩa mẫu số.
- Thêm API dynamic query.
- Chuyển dữ liệu sang AI/analytics provider.

### 21.2. Versioning có ý nghĩa

Một bản báo cáo **v2** thêm dimension chi tiết không nên tự kế thừa APPROVED của v1. Cần review delta và các liên kết tới policy/source đã thay đổi.

### 21.3. Contract không thay runtime enforcement

Một dòng:

~~~yaml
onward_sharing: false
~~~

chỉ là metadata. Muốn có hiệu lực phải có IAM/API permission, hợp đồng khi phù hợp, quyền export, audit, test và cơ chế thu hồi/đóng truy cập.

## 22. Retention, xóa, backup và bản sao aggregate

### 22.1. Ít chi tiết không có nghĩa giữ mãi

Aggregate vẫn cần **purpose, retention trigger, thời hạn và end-of-life action**. Một báo cáo tuần có thể đã hết nhu cầu, dù không chứa raw field.

### 22.2. Ba loại dữ liệu cần tách

| Tài sản | Vai trò | Chính sách riêng |
|---|---|---|
| **Raw source** | Dữ liệu nghiệp vụ gốc | Purpose và retention nguồn |
| **Intermediate** | Temp table, spill, query cache | Ngắn hạn theo job và chính sách |
| **Released aggregate** | Dataset/API response/export | Purpose và retention của recipient/output |

Không lấy việc raw còn được phép giữ cho một mục đích để tự cho phép output được giữ cho mục đích khác.

### 22.3. Bản sao thường bị bỏ quên

- Download CSV/Excel.
- BI dashboard extract.
- Email attachment.
- Object storage file.
- CDN/cache.
- Notebook output.
- API gateway cache.
- Log, trace hoặc query history.
- Backup và snapshot.
- Đối tác và nhà cung cấp.
- Prompt, embedding hoặc kết quả AI nếu có.

**Không chỉ xóa bảng aggregate ở warehouse** rồi khẳng định toàn bộ bản release đã biến mất.

### 22.4. Nếu raw source bị xóa

Cần xem aggregate có còn khả năng liên kết người không, purpose riêng còn hiệu lực không và quyền/bản sao nào cần được xử lý. Không mặc định **mọi aggregate phải xóa** hoặc **mọi aggregate được giữ vĩnh viễn** theo một quy tắc đơn giản.

### 22.5. Backup/restore

Một snapshot cũ có thể tái tạo kết quả từng bị thu hồi hoặc bị hạn chế. Restore cần **reconcile với quyết định retention, xóa, classification và quyền hiện hành** trước khi mở truy cập.

## 23. Log và audit của việc chia sẻ aggregate

### 23.1. Nên ghi metadata nào?

Ví dụ:

~~~json
{
  "audit_event": "AGGREGATE_REPORT_RELEASED",
  "report_id": "DELIVERY_COUNTS_BY_REGION_WEEK_V1",
  "recipient_reference": "DEMO_RECIPIENT",
  "purpose_id": "OPERATIONS_REPORTING",
  "policy_version": "1.0",
  "decision": "ALLOW",
  "release_reference": "DEMO_RELEASE_ID",
  "occurred_at": "2026-01-01T00:00:00Z"
}
~~~

Metadata này minh họa, không chứa raw address/email. Tuy nhiên recipient reference và report ID có thể có ý nghĩa nhạy cảm; audit cũng cần phân quyền, retention và kiểm soát sửa/xóa.

### 23.2. Không đưa raw SQL parameter hoặc sample vào log

Một job dùng email/địa chỉ để tính thống kê không nên để query logger, exception hay APM in toàn bộ bind parameter hoặc sample rows khi không cần.

### 23.3. Kiểm toán cả DENY

Nếu một bên nhận cố gọi metric không được phép, audit nên ghi **ai, report/operation nào, quyết định và reason code an toàn**, không in raw payload hoặc tham số bí mật.

### 23.4. Không dùng log làm kho lưu report

Nếu pipeline log toàn bộ output aggregate mỗi lần API được gọi, log có thể trở thành bản sao có nhiều người đọc và retention khác. Chỉ log metric/log fields thực sự cần cho chẩn đoán.

## 24. Aggregate và dữ liệu kiểm thử

### 24.1. Synthetic data trước

Có thể kiểm thử disclosure bằng dữ liệu giả gồm:

- Nhóm một chủ thể.
- Nhóm có nhiều bản ghi nhưng chỉ một chủ thể đóng góp.
- Các tổng hàng/cột cho phép suy ra ô bị che.
- Nhiều bảng giao nhau theo thời gian.
- Giá trị cực trị, nhóm nhạy cảm và ít dữ liệu.
- Truy vấn từ hai tenant/recipient khác nhau.
- Kịch bản truy vấn lặp.

Không cần dùng dữ liệu cá nhân production thật để tạo hầu hết những trường hợp này.

### 24.2. Nếu cần dữ liệu thực cho đánh giá hiệu quả

Phải xác định purpose, phê duyệt, lượng mẫu, quyền reviewer, nơi xử lý, retention và cleanup. Không đưa raw sample vào bug ticket, tài liệu học hoặc ví dụ public.

### 24.3. Test fixture có thể lộ giả định riêng tư

Không dùng số liệu thật của một doanh nghiệp hoặc một nhóm nhỏ để giả làm dữ liệu tổng hợp an toàn. Trong bài học này tất cả con số/dataset ví dụ là giả định.

## 25. Kiểm thử chia sẻ aggregate

### 25.1. Không xuất raw field

~~~text
GIVEN purpose OPERATIONS_REPORTING only requires counts by region/week
WHEN reporting job executes
THEN output contains only approved region, period, count
AND email, phone, full address and support_note are not transferred
~~~

### 25.2. Phân quyền theo tenant

~~~text
GIVEN reporting_workload belongs to tenant_A
WHEN it requests aggregates for tenant_B
THEN request is denied
AND neither raw data nor tenant_B statistics are returned
~~~

### 25.3. Không cấp truy vấn SQL tùy ý

~~~text
GIVEN client can call approved aggregate report
WHEN it submits arbitrary filter or custom SQL referencing customer_email
THEN request is denied unless explicitly allowed and reviewed
~~~

### 25.4. Nhóm quá nhỏ

~~~text
GIVEN a group violates the report's approved disclosure criteria
WHEN the report is released
THEN group is suppressed, coarsened or otherwise handled per policy
AND raw group values are not present in response payload
~~~

### 25.5. Complementary suppression

~~~text
GIVEN a sensitive cell is suppressed
AND released totals or other cells could reconstruct it exactly
WHEN disclosure validation runs
THEN the release is rejected or adjusted according to policy
~~~

### 25.6. Repeated-query/differencing test

~~~text
GIVEN a recipient has already received a related release
WHEN it requests a slightly narrower overlapping group
THEN combined outputs are evaluated against the query-release policy
AND no trivial sensitive differencing bypass is allowed
~~~

Một test quy tắc đơn giản chưa chứng minh chống được mọi suy luận; cần threat model và kiểm tra tổ hợp phù hợp.

### 25.7. Đúng số bản ghi và số chủ thể

~~~text
GIVEN one test customer contributes many orders
WHEN contributor-based disclosure checks run
THEN count of distinct subjects is not mistaken for count of orders
AND metric semantics remain correct
~~~

### 25.8. Quyền xem khác quyền export

~~~text
GIVEN actor has VIEW_AGGREGATE_DASHBOARD permission only
WHEN actor requests bulk CSV export
THEN export is denied unless separately approved
~~~

### 25.9. Source projection

~~~text
GIVEN reporting job needs status, region and completion time only
WHEN query runs
THEN it does not materialize raw contact/address columns in output
AND the reporting workload cannot freely SELECT restricted source fields
~~~

### 25.10. Logs và error paths

~~~text
GIVEN synthetic raw records include fake sensitive markers
WHEN report generation succeeds, fails or retries
THEN markers do not appear in approved logs, traces or error responses
~~~

### 25.11. Retention và cleanup

~~~text
GIVEN an approved report's retention period or purpose has ended
WHEN lifecycle processing runs
THEN output and known copies are processed under policy
AND cleanup failures remain visible for retry and verification
~~~

### 25.12. Schema/dimension change

~~~text
GIVEN report v1 is approved with region and week
WHEN report v2 adds street-level area or hourly grouping
THEN a new disclosure/purpose review is required
AND old approval is not silently reused
~~~

### 25.13. Accuracy và utility

~~~text
GIVEN synthetic data with known expected order counts
WHEN aggregation and disclosure rules execute
THEN metric calculation matches documented business semantics
AND any suppression/coarsening is represented accurately in metadata
~~~

### 25.14. Bên nhận AI hoặc đối tác mới

~~~text
GIVEN an approved aggregate is scoped to internal operations
WHEN an AI vendor or external partner is added as recipient
THEN purpose, recipient, retention and disclosure review are required
AND sharing remains restricted until approved
~~~

**Lưu ý:** Đây là đặc tả kiểm thử, **không phải bằng chứng một hệ thống thật đã vượt qua**. Chỉ báo PASS khi có run result và evidence của dataflow, IAM, DB, API, log và bản sao liên quan.

## 26. Chỉ số giám sát minimization chia sẻ

| Chỉ số | Diễn giải |
|---|---|
| **Raw records exported** | Số bản ghi chi tiết rời boundary cho mục đích đang xét |
| **Raw sensitive fields exported** | Những loại field nhạy cảm đi qua recipient nào |
| **Aggregate-only release ratio** | Tỷ lệ chia sẻ dùng output tổng hợp khi purpose cho phép |
| **Output schema compliance** | Report có đúng allowed fields/dimensions không |
| **Disclosure review coverage** | Dataset/metric nào đã được đánh giá trước release |
| **Small-cell findings** | Các ô không đạt tiêu chí có được xử lý không |
| **Differencing-risk findings** | Báo cáo/truy vấn kết hợp dễ suy ngược |
| **Recipient scope violations** | Đơn vị ngoài phạm vi đã truy cập hoặc yêu cầu |
| **Unreviewed new dimensions** | Thay đổi tăng độ chi tiết chưa được duyệt |
| **Repeated-query anomalies** | Truy vấn chồng lấn, lọc rất hẹp theo pattern |
| **Export/CSV exceptions** | Các trường hợp tải/chia sẻ file ngoài contract |
| **Downstream copy inventory** | Nơi output được lưu ở BI, cache, file, đối tác |
| **Retention/deletion lag** | Độ trễ xử lý output/bản sao hết nhu cầu |
| **Metric correctness** | Chỉ số tính đúng theo định nghĩa nghiệp vụ |
| **Performance/egress** | Latency, bytes/rows chuyển, tải nguồn |
| **Policy version coverage** | Output có quyết định và phiên bản policy đúng |

### 26.1. Không đánh giá chỉ theo số byte

Một con số COUNT có thể chỉ vài byte nhưng tiết lộ thông tin nhạy cảm về một người. Ngược lại, một bảng tổng hợp lớn theo nhóm rộng có thể chứa nhiều byte nhưng ít thông tin cá nhân hơn. **Dung lượng và nội dung disclosure là hai thước đo khác nhau**.

### 26.2. Báo cáo rõ giới hạn quan sát

Nếu tổ chức chưa kiểm kê hết các file export/backup/đối tác, không tuyên bố **zero raw copies** chỉ dựa trên log API. Cần nêu rõ phạm vi kiểm tra và điều chưa xác minh.

## 27. Tình huống xuyên suốt: chia sẻ báo cáo giao hàng

### 27.1. Bối cảnh

Order Platform có:

- Orders DB lưu order_id, customer_id, email, địa chỉ, vùng giao, trạng thái và mốc thời gian.
- Delivery Service xử lý các đơn được phân công.
- Operations BI muốn theo dõi hiệu quả giao hàng.
- Các đối tác muốn xem báo cáo riêng về hiệu suất của mình.
- Nhóm quản lý muốn công bố một biểu đồ tổng quan.
- Log, backup, data lake và test environment.

Hiện tại ETL hằng đêm tải **SELECT \*** từ orders sang warehouse, rồi chia file CSV có email và địa chỉ cho bên phân tích để họ tự tạo pivot table.

### 27.2. Phân tích vấn đề

- Raw PII rời boundary nguồn dù dashboard chỉ cần số lượng/tỷ lệ.
- Mỗi bản CSV có retention và quyền chia sẻ khó kiểm soát.
- Mỗi partner có thể nhận cả đơn của partner khác.
- File export, email attachment và notebook tạo thêm bản sao.
- Query v2 thêm ngày/vùng chi tiết có thể sinh small cells.
- Một báo cáo public và một báo cáo nội bộ cần mức disclosure khác nhau.
- Xóa ở Orders DB không tự xóa dữ liệu đã nhân ở warehouse.

### 27.3. Mô hình mục tiêu

~~~mermaid
flowchart TD
    A[("Orders raw in protected zone")] --> B["Approved metrics calculator"]
    B --> C["Tenant + partner + period filter"]
    C --> D["Field projection and aggregation"]
    D --> E["Recipient-aware disclosure policy"]
    E --> F["Operations aggregate"]
    E --> G["Partner-scoped aggregate"]
    E --> H["Public release after separate review"]
    F --> I["Internal BI"]
    G --> J["Partner API"]
    H --> K["Public dashboard"]
    F --> L["Retention/lineage/audit"]
    G --> L
    H --> L
~~~

### 27.4. Metric 1: số đơn giao theo tuần

**Input cần:** trạng thái, mốc hoàn tất, nhóm/region và tenant/partner scope khi có liên quan.

**Output:** report_week, delivered_order_count hoặc count theo vùng sau review.

**Không cần output:** customer_email, full shipping_address, payment_reference, support_note.

### 27.5. Metric 2: tỷ lệ giao đúng hạn

Định nghĩa minh họa:

\[
\text{On-time rate} = \frac{\text{Number of eligible delivered orders on time}}{\text{Number of eligible delivered orders}} \times 100\%.
\]

Điều kiện *eligible*, *delivered* và *on time* phải do data owner xác định, gồm đơn hủy, giao nhiều lần, đổi hạn, timezone và trường hợp timestamp thiếu.

Ví dụ giả định có 200 đơn đủ điều kiện và 170 đơn đúng hạn thì tỷ lệ = **85%**. Khi công bố cần xem **mẫu số và phạm vi người đóng góp**; tỷ lệ 100% của một nhóm một đơn có rủi ro khác tỷ lệ 85% của nhóm lớn.

### 27.6. Kiểm soát đối tác

Partner A chỉ được nhận aggregate trên những đơn **nằm trong nhiệm vụ đã được xác minh**; không nhận tổng của partner B, raw contact hoặc lịch sử cá nhân.

Một đối tác có rất ít đơn cũng có thể **biết gần như mọi giao dịch của chính mình**. Vì vậy mục đích và nội dung chia sẻ phải được đánh giá theo bối cảnh: một số kết quả có thể phù hợp với nhiệm vụ hợp đồng, nhưng không tự được công bố rộng.

### 27.7. Kiểm soát công bố rộng

Report public nên có:

- Dimensions ít chi tiết hơn nếu cần.
- Kiểm tra nhóm hiếm.
- Xem các báo cáo trước và các tổng liên quan.
- Không công bố filter tùy ý chỉ vì BI nội bộ có filter đó.
- Review thông tin kinh doanh và khả năng suy luận cá nhân.
- Lịch phát hành/retention đã được duyệt.

### 27.8. Dọn luồng cũ

Chuyển sang aggregate-only API **không tự xóa các raw CSV đã chia trước đây**. Cần kiểm kê warehouse staging, data lake, notebook, file export, email và đối tác, xác định retention/điều kiện xử lý phù hợp và thực hiện cleanup có bằng chứng.

## 28. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Hướng khắc phục |
|---|---|---|
| “Aggregate là anonymous” | Có thể lộ nhóm nhỏ hoặc danh tính | Review khả năng suy luận và linkability |
| Chỉ bỏ tên/email khỏi bảng | ID, vùng, thời gian còn liên kết | Xem đủ quasi-identifiers và recipient |
| Dùng số bản ghi làm số người | Một người đóng góp nhiều bản ghi | Đếm/giới hạn contribution khi phù hợp |
| Dùng một threshold chung cho mọi dataset | Không xét sensitivity và auxiliary info | Risk-based disclosure policy |
| Suppress một ô nhưng để tổng đầy đủ | Dễ suy ngược bằng phép trừ | Complementary suppression/release review |
| Cho query tùy ý qua API | Membership/differencing attacks | Operation/dimension/filter allowlist |
| Chỉ giới hạn số request | Một request vẫn có thể lộ | Kiểm tra output và permission |
| Làm tròn số rồi tuyên bố DP | Không có bảo đảm thống kê phù hợp | Cơ chế DP đúng thiết kế nếu dùng |
| Chia sẻ COUNT=1 công khai vì không có ID | Tiết lộ người thuộc nhóm | Coarsen, suppress hoặc không release |
| Một người xem dashboard được tải raw CSV | Bỏ qua scope của operation | Tách VIEW và EXPORT |
| Chỉ kiểm tra frontend | Payload vẫn có ô bị che | Disclosure trước API/response |
| Mỗi recipient dùng cùng bảng chi tiết | Bối cảnh và mục đích khác nhau | Contract theo recipient |
| Đã chia sẻ nội bộ nên được gửi vendor | Mở rộng recipient/purpose | Review onward sharing |
| Tính tại nguồn là đủ | Output vẫn có thể lộ | Output assessment độc lập |
| Không kiểm tra SQL log | Bind parameter/raw sample có thể lộ | Log minimization và test |
| Không quản lý bản copy CSV | Retention/rights ngoài kiểm soát | Data map, cleanup và evidence |
| Thêm dimension nhưng giữ approval cũ | Small cells mới xuất hiện | Re-review schema và grouping |
| Hash customer_id rồi GROUP BY | Vẫn là nhóm theo cá nhân | Xem semantics và re-identification |
| Đánh nhãn PUBLIC theo tên “aggregate” | Sai classification đầu ra | Label review theo context |
| Coi tất cả partner là cùng một actor | Partner xem dữ liệu nhau | Assignment/tenant/recipient scope |
| Xóa ở source là xóa mọi report | Export/backup còn bản sao | Lineage và lifecycle riêng |
| Giữ aggregate mãi vì chỉ là thống kê | Không có retention theo purpose | Policy output riêng |
| Sửa số count âm thầm | Báo cáo sai quyết định | Disclosure metadata và utility review |
| Bỏ qua nhóm ít người trong test | Không phát hiện disclosure | Synthetic test cases, cross-report tests |

## 29. Bài tập thực hành: thiết kế release aggregate an toàn

**Bối cảnh:** Một tổ chức muốn chia sẻ hiệu suất giao hàng với Operations BI, ba đối tác và một dashboard công khai.

Nguồn có:

~~~text
orders(
    order_id,
    customer_id,
    tenant_id,
    partner_id,
    region,
    product_group,
    delivery_due_at,
    delivered_at,
    order_status,
    customer_email,
    shipping_address,
    support_note
)
~~~

Dataset tổng hợp giả định:

| Partner | Region | Week | Delivered | On time | Distinct customers |
|---|---|---|---:|---:|---:|
| P-A | NORTH | W1 | 120 | 110 | 105 |
| P-A | SOUTH | W1 | 2 | 2 | 2 |
| P-B | NORTH | W1 | 60 | 50 | 54 |
| P-C | RARE-Z | W1 | 1 | 1 | 1 |

Báo cáo toàn tổ chức còn chứa **tổng từng vùng** và các bảng cho tuần trước/sau. Người nhận muốn filter theo **ngày, đối tác, vùng, nhóm sản phẩm** và tải CSV.

### 29.1. Nhiệm vụ

1. Viết purpose statement riêng cho **Operations BI, Partner A và Public Dashboard**.
2. Liệt kê raw fields cần đọc để tính hai metric: số giao và tỷ lệ đúng hạn.
3. Thiết kế output schema riêng cho ba loại bên nhận.
4. Phân tích ô **P-A/SOUTH** và **P-C/RARE-Z**; không chỉ dựa vào số hàng.
5. Giải thích vì sao việc chia sẻ tổng vùng + dữ liệu suppressed có thể dẫn đến differencing.
6. Đề xuất dimension/time window phù hợp hơn cho public release.
7. Đánh giá quyền tải CSV so với chỉ xem dashboard.
8. Viết một policy metadata có purpose, recipient, disclosure, retention và review triggers.
9. Thiết kế 4 test bảo mật (BOLA, filter, small-cell, repeated queries) và 2 test về correctness/copy.
10. Nêu cách xử lý raw data đã được chia trong warehouse/CSV cũ.
11. Mô tả trường hợp cần chia sẻ raw field, nếu có, và quyền riêng cho ngoại lệ đó.
12. Giải thích vì sao không thể tuyên bố “đã ẩn danh hoàn toàn” chỉ vì bỏ email.

### 29.2. Gợi ý phân tích

- **Operations BI** có thể cần xu hướng theo nhóm sản phẩm hoặc vùng, nhưng không mặc định cần xem raw địa chỉ/khách.
- **Partner A** có thể cần báo cáo theo phần việc thuộc A; không tự xem dữ liệu của P-B/P-C.
- **Public** có thể chỉ cần chỉ số ở mức khu vực rộng/tháng, tùy đánh giá disclosure.
- **P-C/RARE-Z** là nhóm một khách, có nguy cơ suy ra một cá nhân hoặc giao dịch.
- **P-A/SOUTH** có hai khách, cũng có thể rủi ro nếu có auxiliary information.
- **Distinct customers** là thông tin kiểm tra hỗ trợ, không tự bảo đảm an toàn.
- **Filter theo ngày + sản phẩm + vùng** có thể tạo nhóm nhỏ hơn bảng W1.
- **CSV** cần quyền export và retention riêng; không được kéo theo role xem report.
- **Totals và các bản release trước** phải được xem xét cùng nhau.

### 29.3. SQL minh họa

~~~sql
SELECT
    partner_id,
    region,
    DATE_TRUNC('week', delivered_at) AS report_week,
    COUNT(*) AS delivered_orders,
    SUM(CASE
          WHEN delivered_at <= delivery_due_at THEN 1
          ELSE 0
        END) AS on_time_orders,
    COUNT(DISTINCT customer_id) AS distinct_customers
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND order_status = 'DELIVERED'
  AND delivered_at >= :from_time
  AND delivered_at < :to_time
GROUP BY
    partner_id,
    region,
    DATE_TRUNC('week', delivered_at);
~~~

Query tạo **bảng phục vụ đánh giá trong boundary**; không có nghĩa toàn bộ cột này được phép xuất. Cần bổ sung quyền/partner scope và disclosure review theo recipient trước khi chia sẻ.

Định nghĩa trạng thái DELIVERED, thời điểm giao và mẫu số phải được chuẩn hóa với owner. Nếu partner chỉ được xem số liệu của mình, scope phải được kiểm chứng server-side.

### 29.4. Test minh họa

~~~text
GIVEN partner_A has only partner_A reporting permission
WHEN partner_A requests partner_B aggregates
THEN access is denied

GIVEN a report group has one distinct contributor
WHEN public release is prepared
THEN the group is handled according to the approved disclosure rule
AND the source value is not exposed via API payload

GIVEN a cell is suppressed
WHEN public release includes row/column totals
THEN disclosure validation checks whether the cell can be reconstructed

GIVEN a recipient has multiple overlapping reports
WHEN a narrow filter request is made
THEN query-release policy evaluates differencing risk

GIVEN synthetic orders with known timestamps
WHEN on-time metric is calculated
THEN numerator and denominator match the documented business definition

GIVEN an old raw export is identified
WHEN migration to aggregate-only sharing is completed
THEN old copies follow approved retention/cleanup actions
AND incomplete cleanup remains visible for follow-up
~~~

Các test được viết dưới dạng yêu cầu, không phải chứng nhận đã chạy.

### 29.5. Bằng chứng nghiệm thu

- Inventory nguồn, classification và approved purpose.
- Ma trận recipient–metric–dimension–retention.
- Query/operation catalog và quyền DB thực tế.
- Output policy/disclosure assessment đã duyệt.
- Test BOLA, filter, suppression và differencing.
- Đối chiếu tính đúng của count/rate.
- Kiểm tra API payload, log và CSV.
- Danh sách bản sao, retention, đối tác và cleanup result.
- Access review và audit của các lần công bố.
- Giới hạn còn tồn tại và người chịu trách nhiệm.

## 30. Checklist triển khai “Chia sẻ aggregate”

- [ ] Purpose và outcome của từng bên nhận được mô tả rõ.
- [ ] Đã xác định metric, population, unit, dimensions, filters và time window.
- [ ] Đã kiểm kê các trường raw cần cho phép tính và những trường không cần.
- [ ] Khi phù hợp, aggregation được thực hiện trong boundary nguồn có quyền.
- [ ] Không mặc định export raw rows chỉ để BI/đối tác tự tạo pivot.
- [ ] Output không chứa các trường thừa và có contract được duyệt.
- [ ] Đã phân biệt số bản ghi với số chủ thể đóng góp.
- [ ] Đã xem nhóm nhỏ, nhóm hiếm, thuộc tính nhạy cảm và extreme values.
- [ ] Đã đánh giá tổng hàng/cột, bảng chồng lấn và nguy cơ differencing.
- [ ] Không dùng một suppression threshold chung làm bằng chứng ẩn danh tuyệt đối.
- [ ] Khi dùng DP, cơ chế/tham số/budget được thiết kế và kiểm chứng phù hợp.
- [ ] Query API dùng allowlist filter/metric/grouping, không cấp SQL tùy ý.
- [ ] Tenant, assignment, purpose, recipient và operation được xác minh phía server.
- [ ] VIEW dashboard không mặc định cấp DOWNLOAD_CSV/BULK_EXPORT.
- [ ] Output được gắn nhãn/phân loại riêng sau review, không mặc định PUBLIC.
- [ ] Một recipient mới hoặc thay dimension/time/filter kích hoạt re-review.
- [ ] Bên nhận và hành vi onward sharing có policy rõ.
- [ ] Log, query history, APM và error paths không lưu raw dữ liệu không cần.
- [ ] Intermediate table, cache, spill, retry và staging có lifecycle.
- [ ] Aggregate output, CSV, BI extract và partner copy có retention riêng.
- [ ] Backup/restore tuân thủ quyết định hạn chế/xóa đã có.
- [ ] Dữ liệu kiểm thử dùng synthetic khi có thể; không dùng raw production tùy tiện.
- [ ] Đã kiểm tra tính đúng của metric và giải thích việc suppression/coarsening.
- [ ] Có audit metadata cho các đợt release, không ghi raw PII trong ticket/log.
- [ ] Có kiểm thử access, small-cell, complementary suppression, repeated queries và cleanup.
- [ ] Có đo raw egress, bản sao, disclosure findings và policy compliance.
- [ ] Có owner, version, evidence, lịch review và residual risk rõ ràng.

**Ghi nhớ:** **Chia sẻ aggregate** giúp **giảm dữ liệu chi tiết rời khỏi hệ thống nguồn** khi bên nhận chỉ cần số liệu. Thiết kế hiệu quả bắt đầu từ **mục đích, người nhận, metric và mức chi tiết tối thiểu**, thực hiện tính toán trong phạm vi được phép, rồi **đánh giá rủi ro của chính kết quả** trước khi release. Một số đếm hoặc tỷ lệ vẫn có thể tiết lộ thông tin qua nhóm nhỏ, dữ liệu phụ trợ và truy vấn chồng lấn; vì vậy cần kết hợp **classification, purpose-based access, output/disclosure policy, hạn chế truy vấn, logging an toàn, retention, xóa bản sao và kiểm thử liên báo cáo**.
