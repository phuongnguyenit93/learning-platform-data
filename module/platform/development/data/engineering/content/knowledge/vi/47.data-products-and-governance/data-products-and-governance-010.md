# Loại bỏ dataset trùng lặp hoặc không còn giá trị sử dụng

## 1. Mục tiêu và bối cảnh

Trong một nền tảng dữ liệu, một bảng được tạo ra rất nhanh nhưng thường tồn tại lâu hơn nhu cầu ban đầu. Sau vài năm, cùng một khái niệm như đơn hàng, khách hàng hoặc doanh thu có thể xuất hiện trong nhiều kho dữ liệu, vùng lakehouse, mô hình dbt và thư mục thử nghiệm Spark. Hệ quả không chỉ là tốn dung lượng: người dùng không biết số liệu nào đáng tin, các luồng nạp chạy thừa, quyền truy cập bị phân tán và thay đổi upstream khó đánh giá tác động.

Loại bỏ dataset là hoạt động quản trị vòng đời của **sản phẩm dữ liệu**, không phải thao tác dọn bảng theo cảm tính. Một quyết định đúng cần chứng minh rằng giá trị sử dụng còn lại đã được bảo toàn ở nơi khác, hoặc nhu cầu đã thực sự chấm dứt; đồng thời tuân thủ các ràng buộc lưu giữ, kiểm toán và bảo vệ dữ liệu.

Sau bài học, bạn có thể:

- Phân biệt dataset trùng thực sự với dữ liệu giống nhau nhưng có mục đích khác.
- Kết hợp catalog, lineage, lịch sử truy cập và bằng chứng nghiệp vụ để lập danh sách ứng viên.
- Chọn giữ lại, hợp nhất, lưu trữ hoặc ngừng cung cấp một dataset.
- Thiết kế kế hoạch chuyển đổi consumer, kiểm chứng, khôi phục và thu hồi tài nguyên.
- Đo giá trị sau thay đổi thay vì chỉ báo cáo số bảng đã xóa.

Bài học đặt trong phạm vi kỹ thuật dữ liệu: kho dữ liệu và lakehouse, xử lý theo lô hoặc thời gian thực, điều phối tác vụ, kiểm tra chất lượng, theo dõi nguồn gốc và vận hành với dbt, Spark cùng thực hành DataOps. Các đoạn mã dưới đây là mẫu phân tích hoặc kiểm tra; không phải lệnh xóa tài nguyên đang vận hành.

## 2. Dataset nào thực sự nên được xem xét?

### 2.1. Phân biệt các dạng trùng lặp

| Dạng | Dấu hiệu | Hướng xử lý ban đầu |
|---|---|---|
| Bản sao vật lý | Cùng dữ liệu, cùng phạm vi, được nạp vào hai vị trí | Xác định bản chuẩn và nhu cầu cách ly trước khi hợp nhất |
| Trùng ngữ nghĩa | Tên hoặc schema khác nhưng trả lời cùng câu hỏi nghiệp vụ | Đối chiếu định nghĩa và hợp đồng dữ liệu |
| Trùng một phần | Hai bảng giao nhau theo cột, thời gian hoặc nhóm đối tượng | Tìm phần dùng chung, không mặc định xóa một bảng |
| Bản dẫn xuất phục vụ truy cập | Materialized view, bảng aggregate, chỉ mục tìm kiếm hoặc cache | Đánh giá chi phí so với độ trễ và tải truy vấn |
| Bản sao có chủ đích | Dữ liệu phục hồi, kiểm toán, phân vùng pháp lý hoặc cách ly tenant | Giữ nếu yêu cầu còn hiệu lực; quản trị như một tài sản riêng |
| Tài sản tạm bị bỏ quên | Bảng thử nghiệm, kết quả backfill hoặc checkpoint không còn dùng | Kiểm tra chủ sở hữu, thời hạn và khả năng tái tạo |

Một bảng tổng hợp doanh thu theo ngày không phải bản sao vô ích của bảng dòng hàng: nó có grain khác và có thể bảo đảm thời gian phản hồi cho dashboard. Tương tự, một snapshot chốt cuối tháng có thể khác dữ liệu hiện tại do cần tái lập báo cáo tại thời điểm chốt.

Không nhầm **loại bỏ dataset** với **khử bản ghi trùng trong dataset**. Khử bản ghi trùng sửa chất lượng dữ liệu bên trong một bảng. Loại bỏ dataset thay đổi giao diện mà các ứng dụng, báo cáo và nhóm nghiệp vụ đang phụ thuộc.

### 2.2. Không còn truy cập không đồng nghĩa không còn giá trị

Một dataset có thể chỉ được dùng vào kỳ quyết toán năm, điều tra sự cố hoặc phục hồi thảm họa. Việc không có truy vấn trong 90 ngày chưa đủ chứng minh nó vô dụng. Mặt khác, một bảng vẫn có truy vấn mỗi giờ có thể chỉ được truy cập bởi tác vụ kiểm tra tự động đã lỗi thời.

Cần tách ba câu hỏi:

1. **Có được truy cập không?** Đây là bằng chứng kỹ thuật.
2. **Ai còn cần và để làm gì?** Đây là bằng chứng về nhu cầu.
3. **Có buộc phải giữ hoặc buộc phải xóa không?** Đây là ràng buộc quản trị.

Không dùng một chỉ số thay thế cho cả ba câu hỏi.

## 3. Hồ sơ đánh giá cho mỗi ứng viên

Một hồ sơ tối thiểu nên chứa thông tin đủ để người ngoài nhóm tạo bảng cũng hiểu quyết định.

| Nhóm thông tin | Nội dung cần ghi |
|---|---|
| Nhận diện | ID ổn định, catalog/schema/tên, loại tài sản, môi trường |
| Trách nhiệm | Product owner, technical owner, người có thẩm quyền phê duyệt |
| Ý nghĩa | Mục đích, grain, khóa nghiệp vụ, các metric và điều kiện lọc |
| Hợp đồng | Schema, freshness, lịch cập nhật, vùng thời gian, chất lượng cam kết |
| Nguồn gốc | Upstream, job tạo dữ liệu, downstream trực tiếp và gián tiếp |
| Mức sử dụng | Người dùng, service account, lần dùng cuối, tần suất, cửa sổ quan sát |
| Chi phí | Dung lượng, compute, orchestration, egress, bản sao, chi phí hỗ trợ |
| Tuân thủ | Phân loại dữ liệu, retention, legal hold, giới hạn vùng lưu trữ |
| Phương án | Bản chuẩn thay thế, kế hoạch chuyển đổi, điều kiện rollback |
| Bằng chứng | Truy vấn so sánh, thời điểm lấy số liệu, phạm vi và hạn chế của log |

Đối với lakehouse, cần nhận diện cả đối tượng catalog và vị trí lưu trữ. Hai tên bảng có thể trỏ tới cùng vùng dữ liệu, hoặc cùng một dataset có nhiều snapshot và file chưa còn được tham chiếu. Nếu chỉ đếm tên bảng, bạn có thể đánh giá sai cả mức trùng lẫn số tiền tiết kiệm.

### 3.1. Kết hợp nhiều nguồn bằng chứng

- **Catalog:** mô tả, owner, nhãn nhạy cảm, hợp đồng và trạng thái vòng đời.
- **Lineage:** graph từ nguồn đến mô hình, dashboard, export, feature và API tiêu thụ.
- **Audit/query log:** truy vấn đọc, ghi, tải xuống và service account có liên quan.
- **Lịch điều phối:** tác vụ theo ngày, tháng, quý hoặc khi có sự kiện đặc biệt.
- **Kho mã và cấu hình do nhóm quản lý:** tham chiếu tên bảng trong dbt, Spark, SQL, notebook và công cụ BI.
- **Xác nhận nghiệp vụ:** nhu cầu theo mùa, nghĩa vụ kiểm toán, kế hoạch sản phẩm.
- **Thông tin vận hành:** cảnh báo, sự cố, yêu cầu hỗ trợ và khả năng tái tạo dữ liệu.

Lineage tĩnh có thể bỏ sót SQL động, notebook cá nhân hoặc file export ngoài nền tảng. Audit log cũng có thể hết hạn trước chu kỳ sử dụng thực tế. Vì vậy, ghi rõ: “Không phát hiện lượt đọc trong log được thu thập từ ngày X đến ngày Y”, thay vì khẳng định “Không ai dùng”.

Mở rộng điều tra theo mức rủi ro. Dataset phục vụ báo cáo quản trị có thể cần kiểm tra cả kỳ chốt năm; bảng tạm cho một thử nghiệm đã kết thúc có thể có quy trình ngắn hơn. Không đặt một ngưỡng thời gian chung cho mọi tài sản.

### 3.2. Tạo danh sách ứng viên bằng SQL

Giả sử tổ chức đã chuẩn hóa hai bảng metadata:

- `governance.dataset_inventory`: `dataset_id`, `environment`, `lifecycle_state`, `storage_gib`, `retention_eligible`, `has_legal_hold`.
- `governance.dataset_usage_daily`: `dataset_id`, `usage_date`, `business_read_count`; dữ liệu đã phân biệt truy cập nghiệp vụ với probe kỹ thuật theo quy ước được duyệt.

Ví dụ truy vấn dưới đây dùng cú pháp kiểu PostgreSQL và tham số ngày cố định để kết quả có thể tái lập. Với hệ quản trị khác, cần điều chỉnh cú pháp ngày và boolean.

```sql
-- Đầu ra chỉ là ứng viên để đánh giá, không phải danh sách được phép xóa.
WITH usage_window AS (
    SELECT
        dataset_id,
        SUM(business_read_count) AS reads_in_window
    FROM governance.dataset_usage_daily
    WHERE usage_date >= DATE '2026-01-01'
      AND usage_date <  DATE '2026-04-01'
    GROUP BY dataset_id
)
SELECT
    i.dataset_id,
    i.storage_gib,
    COALESCE(u.reads_in_window, 0) AS reads_in_window,
    CASE
        WHEN u.dataset_id IS NULL THEN 'NO_USAGE_ROW_CHECK_COVERAGE'
        ELSE 'ZERO_RECORDED_BUSINESS_READS'
    END AS evidence_state
FROM governance.dataset_inventory AS i
LEFT JOIN usage_window AS u
  ON i.dataset_id = u.dataset_id
WHERE i.environment = 'production'
  AND i.lifecycle_state = 'ACTIVE'
  AND i.retention_eligible = TRUE
  AND i.has_legal_hold = FALSE
  AND COALESCE(u.reads_in_window, 0) = 0
ORDER BY i.storage_gib DESC, i.dataset_id;
```

`NULL` về mức sử dụng là **thiếu bằng chứng**, không tự động là không sử dụng. Truy vấn giữ nhãn này để người đánh giá kiểm tra coverage: log có thu đủ engine, endpoint, tài khoản và export không? Bảng mới tạo giữa kỳ quan sát cũng không có cùng thời gian phơi nhiễm với bảng đã tồn tại cả quý.

Một inventory có owner rỗng cần được đưa vào luồng xác định trách nhiệm, không nên được coi là tài sản vô chủ để xóa ngay.

## 4. Chứng minh hai dataset có thể thay thế nhau

### 4.1. So khớp hợp đồng trước, so khớp dữ liệu sau

Hai bảng có cùng số dòng hôm nay chưa chắc tương đương. Trước khi chọn bản chuẩn, đối chiếu các yếu tố sau:

- **Grain và khóa:** một dòng là đơn hàng, dòng hàng hay phiên bản của đơn hàng?
- **Phạm vi:** có cùng thị trường, tenant, loại đơn hàng và khoảng lịch sử không?
- **Thời gian:** dùng event time hay ingestion time, UTC hay giờ địa phương, chốt theo ngày nào?
- **Metric:** doanh thu trước hay sau hoàn tiền, tiền tệ nào, xử lý thuế và làm tròn ra sao?
- **Thay đổi:** update, delete, CDC và late-arriving data có được phản ánh giống nhau không?
- **Tính lịch sử:** lưu trạng thái hiện tại hay lịch sử hiệu lực; có yêu cầu truy vấn tại thời điểm cũ không?
- **Dịch vụ:** độ trễ, khả dụng, hiệu năng và mức ổn định schema có đáp ứng consumer không?
- **Bảo mật:** row-level filter, che cột, quyền truy cập và mục đích sử dụng có tương thích không?

Một bảng cập nhật theo luồng và bảng batch qua đêm có thể trả cùng số liệu vào buổi sáng nhưng không thay thế được nhau cho cảnh báo gần thời gian thực.

### 4.2. Thiết kế bộ kiểm tra tương đương

Đầu tiên, chuẩn hóa hai phía về một schema so sánh có chủ đích. Không ép `SELECT *` khi thứ tự cột, kiểu dữ liệu hoặc cột kỹ thuật khác nhau. Cố định mốc dữ liệu: cùng snapshot hoặc cùng watermark đã ổn định. Nếu so hai bảng đang tiếp tục được cập nhật ở các thời điểm khác nhau, sai lệch có thể chỉ do luồng nạp chưa đồng bộ.

Bộ kiểm tra thường gồm:

1. Số dòng và tính duy nhất của khóa.
2. Tỷ lệ null, miền giá trị và các điều kiện nghiệp vụ quan trọng.
3. Độ phủ thời gian và số lượng theo phân đoạn như ngày, thị trường, tenant.
4. Tổng metric và phân bố; không chỉ một tổng toàn bộ vì sai lệch có thể bù trừ.
5. Sai khác từng khóa, kể cả bản ghi chỉ có ở một phía.
6. Kịch bản biên: đổi ngày theo múi giờ, hoàn tiền, dữ liệu đến muộn, cập nhật và xóa.
7. Kết quả của truy vấn hoặc dashboard đại diện cùng thời gian phản hồi.

Đối với metric có sai số làm tròn được cho phép, ghi ngưỡng tuyệt đối hoặc tương đối trong hợp đồng và giải thích lý do. Không tự nới ngưỡng chỉ để bộ kiểm tra xanh. Mã tiền tệ không được cộng chung nếu chưa có quy tắc chuyển đổi.

Ví dụ sau giả định đã kiểm tra `order_id` duy nhất, không null ở hai phía và đã chuẩn hóa `net_amount` về kiểu decimal cùng scale. Mỗi dòng đại diện một đơn hàng; `currency` và `business_date` bắt buộc có giá trị. Hai CTE chỉ lấy một kỳ đã chốt để so sánh.

```sql
WITH old_data AS (
    SELECT order_id, business_date, currency, net_amount
    FROM sales.orders_legacy
    WHERE business_date >= DATE '2026-02-01'
      AND business_date <  DATE '2026-03-01'
), new_data AS (
    SELECT order_id, business_date, currency, net_amount
    FROM gold.fact_orders
    WHERE business_date >= DATE '2026-02-01'
      AND business_date <  DATE '2026-03-01'
)
SELECT
    COALESCE(o.order_id, n.order_id) AS order_id,
    CASE
        WHEN o.order_id IS NULL THEN 'ONLY_NEW'
        WHEN n.order_id IS NULL THEN 'ONLY_OLD'
        ELSE 'VALUE_MISMATCH'
    END AS difference_type
FROM old_data AS o
FULL OUTER JOIN new_data AS n
  ON o.order_id = n.order_id
WHERE o.order_id IS NULL
   OR n.order_id IS NULL
   OR o.business_date IS DISTINCT FROM n.business_date
   OR o.currency IS DISTINCT FROM n.currency
   OR o.net_amount IS DISTINCT FROM n.net_amount;
```

`IS DISTINCT FROM` trong cú pháp này so sánh có xét null. Với engine không hỗ trợ, cần biểu thức null-safe tương đương. Kiểm tra duy nhất trước phép join là quan trọng: khóa trùng có thể nhân dòng, khiến kết quả đối chiếu khó diễn giải.

Hash có thể hỗ trợ sàng lọc ở quy mô lớn nhưng không thay thế định nghĩa ngữ nghĩa. Cần chuẩn hóa thứ tự cột, kiểu, null và mã hóa; vẫn phải điều tra sai lệch và kiểm tra các phân đoạn quan trọng. Một mẫu ngẫu nhiên không đủ bảo đảm dataset dùng cho đối soát tài chính tương đương toàn bộ.

### 4.3. Dùng dbt và Spark đúng vai trò

Trong dbt, có thể dùng test tính duy nhất, không null, quan hệ tham chiếu và test SQL tùy chỉnh để so sánh hai mô hình. Mô hình thay thế nên có mô tả, owner và hợp đồng rõ ràng; dependency trong graph cần trỏ về bản chuẩn. Các tham chiếu viết trực tiếp ngoài graph vẫn phải được kiểm kê riêng.

Với Spark, hai phép anti-join theo khóa có thể phát hiện phần chỉ tồn tại ở mỗi phía; phép so sánh cột sau join phát hiện thay đổi giá trị. Khi khối lượng lớn, chia theo partition hoặc kỳ nghiệp vụ để giới hạn tài nguyên và lưu kết quả kiểm tra có thể truy vết. Không chạy full scan hàng petabyte chỉ để chứng minh một bảng thử nghiệm nhỏ không còn được dùng.

Đối với pipeline streaming, cần kiểm tra cả tiến độ consumer, state, checkpoint và khả năng replay. Dừng writer không có nghĩa downstream đã xử lý xong mọi sự kiện. Không xóa checkpoint chỉ vì bảng đích bị xem là trùng: việc khởi động lại có thể thay đổi khả năng khôi phục hoặc gây xử lý lại dữ liệu.

## 5. Quyết định giữ, hợp nhất, lưu trữ hay loại bỏ

### 5.1. Các cổng bắt buộc trước ưu tiên chi phí

Dùng hai lớp quyết định:

**Lớp 1: điều kiện chặn.** Nghĩa vụ lưu giữ, legal hold, consumer trọng yếu chưa chuyển, chưa có owner phê duyệt, thiếu coverage hoặc chưa chứng minh bản thay thế đều có thể chặn việc loại bỏ. Lợi ích tài chính cao không vượt qua được các điều kiện này.

**Lớp 2: ưu tiên giữa các ứng viên đủ điều kiện.** So sánh giá trị sử dụng, mức trùng, chi phí có thể tránh, rủi ro, công sức chuyển đổi và khả năng tái tạo. Nên bắt đầu với tài sản có bằng chứng rõ, ít consumer và dễ phục hồi.

Một điểm số chỉ giúp sắp thứ tự. Nó không phải giấy phép xóa tự động.

| Quyết định | Khi phù hợp | Điều kiện cần ghi |
|---|---|---|
| Giữ và cải thiện | Còn giá trị riêng hoặc yêu cầu cách ly hợp lệ | Owner, mục đích, chi phí và ngày xem xét tiếp |
| Hợp nhất | Nhiều dataset đáp ứng cùng hợp đồng | Bản chuẩn, mapping, consumer và kiểm chứng |
| Lưu trữ | Hiếm dùng nhưng còn nghĩa vụ hoặc giá trị lịch sử | Nơi lưu, quyền, chi phí, khả năng đọc và hạn hết lưu |
| Ngừng cung cấp | Không còn nhu cầu; đã đáp ứng ràng buộc | Quy trình deprecation, rollback và bằng chứng đóng |
| Điều tra thêm | Dữ liệu thiếu hoặc các bên chưa thống nhất | Câu hỏi còn mở, người giải quyết và thời hạn |

Lưu trữ không có nghĩa “ném vào object storage rồi quên”. Cần giữ schema, định dạng có thể đọc, cách giải mã nếu có, hướng dẫn khôi phục và trách nhiệm quản lý. Bản lưu cũng là dữ liệu phải áp dụng phân quyền, retention và xử lý yêu cầu xóa phù hợp.

### 5.2. Chọn bản chuẩn theo giá trị dài hạn

Không mặc định giữ bảng mới nhất hoặc rẻ nhất. Ưu tiên dataset có:

- Định nghĩa được nghiệp vụ chấp nhận và phạm vi đúng.
- Owner thực sự chịu trách nhiệm.
- Pipeline kiểm soát chất lượng, phục hồi và quan sát được.
- Hợp đồng đáp ứng consumer với chi phí tổng thể hợp lý.
- Chính sách bảo mật, lineage và tài liệu đầy đủ.

Một bản chuẩn tốt nhưng thiếu hiệu năng có thể cần aggregate hoặc materialization có chủ đích. Mục tiêu là giảm bản sao vô ích, không ép mọi nhu cầu vào một bảng khổng lồ.

## 6. Quy trình ngừng cung cấp an toàn

### 6.1. Trạng thái và cổng chuyển tiếp

```mermaid
flowchart LR
    A[Ứng viên] --> B[Đánh giá bằng chứng]
    B --> C{Đủ điều kiện?}
    C -->|Chưa| D[Giữ hoặc điều tra thêm]
    C -->|Có| E[Thông báo ngừng cung cấp]
    E --> F[Chuyển consumer và kiểm chứng]
    F --> G[Ngừng ghi vào bản cũ]
    G --> H[Theo dõi trong cửa sổ khôi phục]
    H --> I{Đạt tiêu chí đóng?}
    I -->|Không| J[Khôi phục hoặc sửa chuyển đổi]
    I -->|Có| K[Thu hồi tài nguyên và cập nhật catalog]
```

Đây là trạng thái của một quy trình quản trị, không phải thuật toán bắt buộc cho mọi engine. Thứ tự dừng ghi, chặn truy cập và thu hồi vật lý phải được thiết kế theo quan hệ phụ thuộc thực tế.

### 6.2. Các bước thực hiện

**Bước 1: đăng ký đề xuất.** Ghi lý do, phạm vi, dữ liệu nhạy cảm, bản thay thế, lợi ích dự kiến và bằng chứng. Chỉ định người chịu trách nhiệm về quyết định nghiệp vụ và người thực hiện kỹ thuật.

**Bước 2: rà soát tác động.** Xác nhận upstream/downstream, lịch sử dụng theo mùa, ràng buộc lưu giữ và khả năng tái tạo. Một bản sao không được phép xóa nếu bản chuẩn chưa có lịch sử mà consumer vẫn cần.

**Bước 3: thống nhất hợp đồng chuyển đổi.** Ghi mapping cột, filter, kiểu dữ liệu, quyền, freshness, truy vấn mẫu và mốc kết thúc hỗ trợ bản cũ. Thời gian báo trước phụ thuộc mức quan trọng và thỏa thuận dịch vụ, không chọn tùy tiện một số ngày cố định.

**Bước 4: chuyển consumer.** Cập nhật dashboard, mô hình dbt, job Spark, lịch orchestration, API hoặc export theo nhóm nhỏ. Ưu tiên consumer ít rủi ro, sau đó mới đến báo cáo quan trọng. Mỗi consumer cần có người xác nhận kết quả và tiêu chí chấp nhận.

**Bước 5: chạy kiểm chứng.** Đối chiếu dữ liệu ở cùng mốc; theo dõi lỗi, độ trễ, chi phí và quyền truy cập. Chạy song song có kiểm soát nếu cần. Tránh để giai đoạn song song không có hạn kết thúc, tạo thêm chi phí và sự mơ hồ.

**Bước 6: ngừng tạo bản sao cũ.** Khi downstream đã chuyển và được xác nhận, vô hiệu hóa đúng writer hoặc tác vụ vật chất hóa cũ trong cấu hình được quản lý phiên bản. Không tắt một job dùng chung nếu job đó còn tạo các đầu ra khác. Nếu bản cũ còn được đọc trong giai đoạn chuyển tiếp, phải biểu thị rõ thời điểm dữ liệu ngừng cập nhật.

**Bước 7: giữ cửa sổ khôi phục theo chính sách.** Giữ khả năng phục hồi đã được kiểm tra trong phạm vi cho phép. Theo dõi cả truy cập ngoài dự kiến và nhu cầu hỗ trợ, đồng thời không cho phép phát sinh consumer mới phụ thuộc vào tài sản sắp loại bỏ.

**Bước 8: thu hồi tài nguyên.** Sau khi đạt cổng đóng, xử lý bảng, file, snapshot, tác vụ, quyền chuyên dụng, cấu hình cảnh báo và tài liệu liên quan theo runbook của nền tảng. Chỉ thu hồi tài khoản hoặc secret nếu đã xác minh không dùng chung.

**Bước 9: đóng hồ sơ.** Cập nhật catalog thành đã ngừng cung cấp, dẫn đến bản thay thế và lưu bằng chứng quyết định theo chính sách. Đo lợi ích thực tế sau kỳ tính phí phù hợp; kiểm tra có chi phí nào chỉ bị chuyển sang nơi khác hay không.

### 6.3. View tương thích là cầu nối, không phải bản sao mới

Một view có thể giữ tên cột hoặc giao diện cũ trong khi dữ liệu đến từ bản chuẩn. Điều này giảm công sức chuyển đổi nhưng cần kiểm tra:

- Kiểu dữ liệu, null, điều kiện lọc và ngữ nghĩa thời gian vẫn đúng.
- Cơ chế quyền của view không mở rộng dữ liệu mà consumer được phép thấy.
- Hiệu năng đáp ứng nhu cầu; chi phí truy vấn không tăng vượt lợi ích.
- Consumer ghi dữ liệu hoặc phụ thuộc vào thuộc tính vật lý được xử lý riêng.
- View có owner và thời hạn xem xét lại.

Giữ view tương thích có thể loại bỏ bản sao vật lý nhưng chưa loại bỏ giao diện cũ. Báo cáo kết quả phải phân biệt hai điều này. Nếu không còn lợi ích khi đổi tên consumer, tổ chức có thể chủ đích duy trì view như một giao diện ổn định, thay vì xóa chỉ để giảm số đối tượng catalog.

## 7. Đặc thù thu hồi trong kho dữ liệu và lakehouse

### 7.1. Xóa tên bảng không bảo đảm giải phóng dung lượng

Cần tách ít nhất bốn lớp:

1. **Giao diện logic:** tên bảng, view, hợp đồng và quyền truy cập.
2. **Metadata:** catalog, phiên bản bảng, manifest hoặc snapshot.
3. **Dữ liệu vật lý:** object, file dữ liệu và các bản sao lưu.
4. **Hoạt động vận hành:** writer, lịch chạy, consumer, cảnh báo và tài nguyên compute.

Tác động của thao tác xóa phụ thuộc loại bảng, engine và cấu hình lưu trữ. Một bảng ngoài có thể mất đăng ký catalog nhưng file vẫn còn; một cơ chế quản lý khác có thể thu hồi dữ liệu theo chính sách riêng. Không suy ra hành vi chỉ từ tên lệnh.

Các cơ chế snapshot, time travel và retention có thể giữ dữ liệu sau khi giao diện đã biến mất. Ngược lại, thu gom file quá sớm có thể phá truy vấn đang chạy hoặc làm mất khả năng rollback. Trước khi thu hồi, xác nhận tham chiếu dùng chung, consumer dài hạn, snapshot được bảo vệ và chính sách của nền tảng đang dùng.

Không thao tác trực tiếp lên thư mục dữ liệu để “dọn nhanh” khi định dạng bảng còn quản lý các file đó. Runbook cần dùng cơ chế được nền tảng hỗ trợ và được người có trách nhiệm duyệt.

### 7.2. Dữ liệu nhạy cảm và nghĩa vụ lưu giữ

Quyết định lifecycle thông thường không thay thế quy trình xử lý yêu cầu xóa dữ liệu cá nhân. Nếu có yêu cầu xóa hợp lệ hoặc nghĩa vụ lưu giữ đặc biệt, người phụ trách quản trị phải xác định phạm vi áp dụng cho bản chính, bản dẫn xuất, export, snapshot và bản lưu. Không tự hứa rằng việc xóa bảng đồng nghĩa dữ liệu đã biến mất khỏi mọi bản sao.

Ngược lại, không tạo thêm bản backup chứa dữ liệu nhạy cảm chỉ để dễ rollback nếu chính sách không cho phép. Khả năng phục hồi phải được thiết kế trong cùng ràng buộc bảo vệ dữ liệu, không đứng ngoài ràng buộc đó.

## 8. Khôi phục và quan sát sau chuyển đổi

Một kế hoạch rollback cần trả lời rõ:

- Ai quyết định quay lại và dựa trên ngưỡng lỗi nào?
- Khôi phục đối tượng, quyền, cấu hình điều phối và dữ liệu bằng cách nào?
- Có thể phục hồi về mốc nào, mất bao lâu và chấp nhận thiếu dữ liệu bao nhiêu?
- Nếu writer cũ đã dừng, bù phần dữ liệu phát sinh bằng replay hay backfill thế nào?
- Làm sao ngăn ghi trùng, gửi lại sự kiện hoặc tạo hai bản chuẩn sau khôi phục?
- Khi nào hết khả năng rollback, ai xác nhận và thông báo cho consumer ra sao?

Lưu một snapshot chưa đủ. Cần kiểm tra khả năng đọc, quyền cần thiết, tính nhất quán của dữ liệu và thời gian phục hồi trong môi trường phù hợp. Khi phục hồi có replay, phải kiểm tra tính idempotent và quy tắc xử lý cập nhật/xóa.

Các tín hiệu nên quan sát gồm lỗi không tìm thấy bảng, truy vấn vào giao diện cũ, vi phạm freshness, thay đổi metric, độ trễ consumer streaming, chi phí mới ở bản chuẩn và số yêu cầu hỗ trợ. Một cảnh báo chỉ hữu ích nếu có người nhận và hành động rõ ràng.

## 9. Tính lợi ích đúng cách

Chi phí tiết kiệm không đơn giản là dung lượng dataset nhân giá lưu trữ. Một phép ước tính minh bạch có thể viết:

```text
Tiết kiệm định kỳ ròng
  = Chi phí thực sự tránh được ở bản cũ
  - Chi phí tăng thêm ở bản chuẩn
  - Chi phí tương thích và lưu trữ còn duy trì

Lợi ích trong một giai đoạn
  = Tổng tiết kiệm định kỳ ròng trong giai đoạn
  - Chi phí chuyển đổi và phục hồi thử nghiệm một lần
```

Phân biệt chi phí biến đổi với chi phí cố định đã cam kết. Dừng một job trên cụm trả tiền cố định có thể giải phóng công suất nhưng chưa giảm hóa đơn ngay. Dung lượng nén, snapshot dùng chung hoặc cơ chế tính phí của nhà cung cấp cũng làm số byte logic khác dung lượng bị tính phí.

Đo thêm các kết quả phi tài chính:

- Số hợp đồng metric trùng hoặc mâu thuẫn đã được hợp nhất.
- Tỷ lệ consumer đã chuyển và tỷ lệ phát sinh phụ thuộc mới vào bản cũ.
- Tỷ lệ ứng viên có owner, quyết định và bằng chứng đầy đủ.
- Số sự cố hoặc sai lệch nghiệp vụ sau chuyển đổi.
- Thời gian từ đề xuất đến đóng; các hồ sơ quá hạn hoặc không rõ trách nhiệm.
- Chênh lệch giữa tiết kiệm dự kiến và thực tế.

Không dùng “càng nhiều bảng bị xóa càng tốt” làm mục tiêu. Chỉ số đó có thể khuyến khích loại bỏ những aggregate đang giúp nền tảng tiết kiệm compute.

## 10. Bài tập tình huống

### 10.1. Dữ kiện và yêu cầu

Một nhóm bán lẻ đang đánh giá ba dataset. Các số dưới đây là giả định học tập; mỗi dataset được tính lưu trữ độc lập, không có chia sẻ block hoặc giảm giá cam kết. Giá lưu trữ là **0,02 USD/GiB/tháng**.

| Dataset | Dung lượng | Compute/tháng | Mục đích và bằng chứng |
|---|---:|---:|---|
| `gold.fact_orders` | 1.200 GiB | 110 USD | Bản chuẩn được quản lý, đáp ứng hợp đồng cần thiết |
| `sales.orders_legacy` | 900 GiB | 80 USD | Bản sao vật lý, còn ba consumer đang dùng |
| `tmp.orders_debug` | 200 GiB | 25 USD | Không thấy lượt đọc trong log 90 ngày, đang có legal hold |

Nhóm đã xác nhận `gold.fact_orders` và `sales.orders_legacy` cùng grain một dòng mỗi đơn hàng, cùng phạm vi lịch sử, cùng định nghĩa tiền tệ và số tiền sau hoàn trả, cùng chính sách cập nhật/xóa. Khác biệt tên cột có thể được xử lý bằng view tương thích. Quyền của ba consumer có thể được giữ nguyên qua view; hiệu năng đã được kiểm chứng. Bộ kiểm tra tương đương trên các kỳ đại diện và trường hợp biên đã đạt.

Sau khi ba consumer được chuyển hoặc dùng view đã được phê duyệt, phần compute tăng thêm ở bản chuẩn là **12 USD/tháng**. View không có lưu trữ vật chất riêng và chi phí truy vấn của nó đã nằm trong khoản tăng 12 USD. Trong tháng đầy đủ đầu tiên sau chuyển đổi, một bản lưu độc lập của `sales.orders_legacy` được giữ đủ tháng để rollback, dung lượng vẫn là 900 GiB; không còn bảng vật lý cũ ngoài bản lưu này. Từ tháng đầy đủ thứ hai, bản lưu hết hạn và được thu hồi theo chính sách. Bài tập không tính chi phí nhân công một lần.

Hãy trả lời:

1. Dataset nào là ứng viên hợp nhất, dataset nào bị chặn? Cần điều kiện nào trước khi ngừng cung cấp?
2. Tổng chi phí hiện tại của ba dataset mỗi tháng là bao nhiêu?
3. Nếu chỉ hợp nhất `sales.orders_legacy`, tiết kiệm ròng tháng đầu và mỗi tháng sau đó là bao nhiêu?
4. Viết ba tiêu chí đóng hồ sơ mà việc “không có lỗi job” chưa đủ thay thế.
5. Nếu phát hiện một consumer quý chưa nằm trong lineage, kế hoạch cần thay đổi thế nào?

### 10.2. Tự đối chiếu

**Quyết định:** `sales.orders_legacy` là ứng viên hợp nhất, nhưng chỉ được ngừng writer và thu hồi vật lý sau khi ba consumer được xác nhận chuyển đổi, phê duyệt quản trị hoàn tất và kế hoạch rollback sẵn sàng. `gold.fact_orders` được giữ làm bản chuẩn. `tmp.orders_debug` bị chặn bởi legal hold; 90 ngày không thấy lượt đọc không vượt qua điều kiện chặn này. Người có thẩm quyền phải giải quyết tình trạng hold trước khi có quyết định lifecycle mới.

**Chi phí hiện tại:**

- `gold.fact_orders`: 1.200 × 0,02 + 110 = **134 USD/tháng**.
- `sales.orders_legacy`: 900 × 0,02 + 80 = **98 USD/tháng**.
- `tmp.orders_debug`: 200 × 0,02 + 25 = **29 USD/tháng**.
- Tổng: 134 + 98 + 29 = **261 USD/tháng**.

**Tiết kiệm sau hợp nhất:**

- Trạng thái ổn định: tránh 98 USD ở bản cũ, tăng 12 USD ở bản chuẩn; tiết kiệm **86 USD/tháng**. Tổng chi phí mới là **175 USD/tháng**.
- Tháng đầu: bản lưu thêm 900 × 0,02 = 18 USD; tiết kiệm **68 USD**, tổng chi phí là **193 USD**.
- Không cộng thêm 29 USD tiết kiệm từ bảng debug vì chưa được phép loại bỏ bảng đó. Cũng không tính hai lần chi phí lưu bảng cũ và bản lưu, vì đề bài nói chỉ còn bản lưu.

**Tiêu chí đóng mẫu:** tất cả consumer trong phạm vi đã được xác nhận và không còn truy cập ngoài dự kiến trong cửa sổ quan sát phù hợp; đối chiếu metric và hợp đồng dịch vụ đạt; quyền và ràng buộc lưu giữ được bảo toàn; bằng chứng thu hồi tài nguyên và chi phí thực tế đã được ghi nhận. Có thể chọn ít nhất ba tiêu chí phù hợp, nhưng phải có ngưỡng và người chịu trách nhiệm chấp nhận.

**Consumer quý mới phát hiện:** tạm dừng cổng thu hồi liên quan, bổ sung consumer và owner vào hồ sơ, kiểm tra hợp đồng riêng của họ và điều chỉnh cửa sổ quan sát theo chu kỳ quý hoặc dùng kiểm chứng tái lập được người phụ trách chấp nhận. Không suy ra consumer không quan trọng chỉ vì ít truy vấn. Nếu consumer không thể chuyển kịp, cần duy trì một giao diện đáp ứng yêu cầu hoặc hoãn loại bỏ phần liên quan.

## 11. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách tránh |
|---|---|---|
| Chọn bảng có tên giống nhau để xóa | Tên không thể hiện grain, lịch sử hoặc mục đích | Đối chiếu hợp đồng và lineage |
| Dùng `last_access` duy nhất | Bỏ sót truy cập ngoài log hoặc nhu cầu theo mùa | Nhiều nguồn bằng chứng và xác nhận owner |
| Chỉ so tổng doanh thu | Sai lệch giữa nhóm có thể bù trừ | So khóa, phân đoạn và trường hợp biên |
| Xóa catalog rồi báo đã tiết kiệm | File, snapshot hoặc job vẫn tồn tại | Kiểm tra từng lớp logic, metadata, vật lý, vận hành |
| Tắt writer trước khi có phương án thay thế | Consumer có thể nhận dữ liệu cũ mà không lỗi | Chuyển đổi và biểu thị freshness rõ ràng |
| Giữ bản backup vô thời hạn | Tái tạo vấn đề chi phí và rủi ro dữ liệu | Hạn giữ, owner và kiểm tra thu hồi |
| Để view tương thích không có quản trị | Giao diện cũ trở thành phụ thuộc vĩnh viễn ngoài ý muốn | Chủ đích duy trì hoặc có mốc xem xét lại |
| Chỉ đo số bảng đã xóa | Không phản ánh giá trị hoặc rủi ro | Đo tiết kiệm ròng, chất lượng và sự cố |

## 12. Checklist trước khi đóng

- [ ] Đã xác định phạm vi dataset, grain, mục đích và owner chịu trách nhiệm.
- [ ] Đã phân biệt thiếu log với không có sử dụng; kiểm tra nhu cầu theo mùa.
- [ ] Đã đánh giá lineage, tham chiếu ngoài graph và consumer ghi/đọc.
- [ ] Đã xử lý mọi điều kiện chặn về retention, legal hold và bảo mật.
- [ ] Bản chuẩn hoặc phương án lưu trữ đáp ứng hợp đồng còn cần thiết.
- [ ] Bộ kiểm tra dữ liệu, metric, hiệu năng và quyền đạt tiêu chí đã thỏa thuận.
- [ ] Consumer được xác nhận chuyển đổi; không nhận thêm phụ thuộc ngoài ý muốn.
- [ ] Writer, lịch chạy và tài nguyên dùng riêng được xử lý đúng phạm vi.
- [ ] Khả năng rollback có mốc hết hạn, cách thực hiện và người quyết định.
- [ ] File, snapshot, bản lưu và metadata được thu hồi theo cơ chế của nền tảng.
- [ ] Catalog và hồ sơ quyết định thể hiện trạng thái cuối cùng cùng bản thay thế.
- [ ] Lợi ích thực tế được đo sau chuyển đổi, bao gồm chi phí phát sinh ở nơi khác.

Một chương trình tinh gọn dữ liệu tốt không chỉ làm nền tảng nhỏ hơn. Nó làm rõ dữ liệu nào có giá trị, ai chịu trách nhiệm, consumer nên dùng giao diện nào và bằng chứng nào bảo đảm rằng việc loại bỏ không đánh đổi độ tin cậy của sản phẩm dữ liệu.

