# Kiểm thử trên quy mô dữ liệu đại diện cho sản xuất

Một thay đổi schema có thể chạy đúng với vài trăm bản ghi nhưng thất bại khi gặp hàng trăm triệu bản ghi. Một truy vấn có thể nhanh trong môi trường thử nghiệm nhưng chậm nghiêm trọng khi bảng có phân bố dữ liệu lệch, nhiều tenant lớn hoặc một số khóa trở thành điểm nóng. Một quy trình backfill có thể hoàn tất trên tập dữ liệu nhỏ nhưng khóa bảng, làm tăng replication lag hoặc chiếm hết connection khi chạy trên production.

Vì vậy, kiểm thử thay đổi dữ liệu cần dùng tập dữ liệu có quy mô và đặc điểm gần với production. **Dữ liệu đại diện (representative data)** không chỉ có cùng số lượng bản ghi. Nó cần phản ánh những đặc tính ảnh hưởng đến hành vi của hệ thống: phân bố giá trị, độ đa dạng, quan hệ giữa bảng, tỷ lệ dữ liệu rỗng, dữ liệu hiếm, tenant lớn, bản ghi cũ, kích thước payload, mức độ cập nhật và tốc độ tăng trưởng.

**Kiểm thử trên quy mô dữ liệu đại diện cho sản xuất** là quá trình xác minh thay đổi dữ liệu, truy vấn, migration, import/export, backfill, cleanup hoặc xử lý hàng loạt trên một tập dữ liệu có đặc điểm và quy mô đủ gần với workload production để kết quả có giá trị dự báo. Việc kiểm thử cần đánh giá đồng thời tính đúng đắn, hiệu năng, khả năng mở rộng, độ an toàn dữ liệu và tác động đến dịch vụ đang chạy.

Trong module DevOps Reliability Operations, hoạt động này hỗ trợ đánh giá mức sẵn sàng vận hành trước khi phát hành. Kết quả cần cho biết thay đổi có giữ đúng invariant, nằm trong latency và capacity budget, không gây lock hoặc backlog ngoài giới hạn, có thể dừng/tiếp tục an toàn và có kế hoạch khôi phục phù hợp. Đây là bằng chứng quan trọng trong Operational Readiness Review (ORR).

## 1. Vì sao quy mô và đặc điểm dữ liệu làm thay đổi kết quả kiểm thử?

Dữ liệu production có thể khác dữ liệu phát triển ở cả số lượng lẫn hình dạng. Tập dữ liệu nhỏ thường bỏ qua những trường hợp chỉ xuất hiện khi hệ thống đã tích lũy dữ liệu lâu năm hoặc có lượng người dùng lớn.

Một số khác biệt thường gặp:

- Bảng production có hàng trăm triệu dòng, trong khi test chỉ có vài nghìn dòng.
- Phần lớn request tập trung vào một nhóm tenant hoặc một số khóa phổ biến.
- Một số bản ghi có payload lớn bất thường hoặc chứa nhiều phần tử con.
- Dữ liệu cũ có schema version khác, trường bị thiếu hoặc giá trị không còn theo quy ước hiện tại.
- Quan hệ giữa bảng có độ sâu lớn, nhiều bản ghi con hoặc nhiều liên kết chéo.
- Có tỷ lệ đáng kể bản ghi soft-deleted, archived, expired hoặc trạng thái trung gian.
- Dữ liệu có phân bố lệch: một số khách hàng có hàng triệu giao dịch, phần lớn chỉ có vài giao dịch.
- Các truy vấn production thường chạy đồng thời với backup, báo cáo, CDC, replication hoặc job nền.

### Ví dụ: truy vấn tìm đơn hàng

Một truy vấn tìm đơn hàng theo tenant và thời gian có thể nhanh trên tập test cân bằng, nơi mỗi tenant có khoảng 100 đơn. Trong production, một tenant lớn có 40 triệu đơn, nhiều đơn có cùng ngày tạo và trạng thái phổ biến chiếm phần lớn dữ liệu. Truy vấn có thể chọn execution plan khác, đọc nhiều page hơn hoặc tạo contention trên index.

Nếu chỉ kiểm thử bằng dữ liệu nhỏ, đội có thể kết luận sai rằng index hiện tại đủ tốt. Dữ liệu đại diện cần mô phỏng được phân bố tenant, độ tập trung theo thời gian, tỷ lệ trạng thái và số lượng bản ghi trên mỗi tenant.

### Kiểm thử dữ liệu nhỏ vẫn có giá trị, nhưng cho câu hỏi khác

Tập dữ liệu nhỏ phù hợp để kiểm tra logic cơ bản, schema validation, API contract và các trường hợp chức năng. Nó không đủ để kết luận về hiệu năng ở quy mô lớn, lock contention, memory pressure, query plan, throughput backfill hoặc thời gian restore.

Cần xác định câu hỏi mà mỗi cấp kiểm thử trả lời. Không nên dùng kết quả unit test hoặc integration test với vài dòng dữ liệu làm bằng chứng capacity của một thao tác hàng loạt trên production.

## 2. Xác định những đặc tính làm dữ liệu trở nên đại diện

Trước khi tạo dataset, cần hiểu hệ thống sử dụng dữ liệu như thế nào. Không phải mọi bảng đều cần cùng một tỷ lệ mẫu; cần chọn đặc tính có ảnh hưởng đến luồng đang kiểm thử.

### Các chiều cần xem xét

| Chiều dữ liệu | Điều cần mô phỏng | Ảnh hưởng có thể có |
|---|---|---|
| Volume | Tổng số dòng, dung lượng bảng, index và file | Thời gian scan, storage, backup và restore |
| Cardinality | Số lượng giá trị phân biệt của một cột | Selectivity, index và query plan |
| Distribution | Phân bố tần suất của giá trị | Độ chọn lọc và độ lệch workload |
| Skew / hot keys | Một số key hoặc tenant chiếm phần lớn hoạt động | Contention, partition imbalance và hotspot |
| Null / missing | Tỷ lệ trường null, thiếu hoặc mặc định | Logic fallback, validation và index behavior |
| Data shape | Kích thước, độ sâu và số phần tử lồng nhau | Serialization, memory, CPU và network |
| Relationships | Số bản ghi con, độ sâu foreign key và liên kết | Join cost, cascade và tính toàn vẹn |
| Temporal distribution | Tuổi dữ liệu, phân bố theo ngày/tháng/mùa | Partition pruning, retention và time-range query |
| State distribution | Tỷ lệ trạng thái pending, active, archived, deleted | Filter selectivity và nhánh xử lý |
| Write pattern | Tỷ lệ insert/update/delete và batch size | Lock, log volume, replication và index maintenance |
| Tenant distribution | Số tenant và mức độ chênh lệch quy mô | Isolation, fairness và noisy neighbor |
| Growth | Tốc độ tăng dòng, dung lượng và index | Forecast capacity và thời điểm vượt giới hạn |

### Volume không chỉ là số dòng

Cùng một bảng có 10 triệu dòng nhưng kích thước có thể khác nhau nhiều lần do payload, text, JSON, blob hoặc số lượng index. Cần đo:

- Row count và tổng dung lượng dữ liệu.
- Dung lượng index và tỷ lệ index/table.
- Kích thước trung vị và tail của bản ghi.
- Số partition và phân bố dữ liệu theo partition.
- Dung lượng transaction log, WAL hoặc binlog phát sinh.
- Dung lượng backup, snapshot và dữ liệu cần truyền khi restore.

Với hệ thống lưu file hoặc object, cần xét cả số object, phân bố kích thước, prefix, metadata và tỷ lệ object nhỏ. Một triệu file 1 KB có thể tạo overhead khác một nghìn file 1 GB.

### Cardinality và selectivity

Cardinality là số giá trị phân biệt của một thuộc tính. Selectivity mô tả mức độ một điều kiện lọc thu hẹp tập dữ liệu. Hai yếu tố này ảnh hưởng đến việc database chọn index, scan hoặc join strategy.

Ví dụ, cột status chỉ có năm giá trị có cardinality thấp. Cột customer_id có thể có hàng triệu giá trị khác nhau. Một index trên status có thể hữu ích hoặc không tùy phân bố thực tế, số bản ghi mỗi trạng thái và cách query kết hợp các điều kiện khác.

Tập test cần phản ánh cardinality và phân bố tương quan giữa các cột. Nếu dữ liệu status và created_at có tương quan mạnh nhưng dataset sinh ngẫu nhiên độc lập, query planner có thể đưa ra quyết định khác production.

### Skew và hot keys

Dữ liệu thường không phân bố đồng đều. Một tenant lớn, một sản phẩm bán chạy hoặc một partition có lượng ghi vượt trội có thể tạo hotspot.

Cần mô phỏng:

- Tenant lớn nhất và nhóm tenant lớn.
- Top key chiếm tỷ lệ request hoặc ghi cao.
- Partition có số lượng bản ghi và tốc độ cập nhật khác biệt.
- Một số tài khoản hoặc entity có nhiều quan hệ con.
- Burst trên một nhóm key thay vì chỉ tăng tải đồng đều toàn hệ thống.

Nếu dataset chia đều mọi tenant, kiểm thử có thể bỏ lỡ contention và hiện tượng noisy neighbor trong production.

## 3. Xây dựng profile dữ liệu production

Một **data profile** mô tả hình dạng và phân bố dữ liệu mà không nhất thiết chứa giá trị nhạy cảm. Nó là căn cứ để tạo dữ liệu tổng hợp hoặc chọn mẫu an toàn.

Profile nên được tạo theo phạm vi được phê duyệt, có thể sử dụng thống kê tổng hợp, metadata hoặc truy vấn chỉ đọc. Không cần sao chép dữ liệu cá nhân nguyên bản chỉ để biết số lượng, phân bố hoặc độ dài trường.

### Thông tin nên thu thập

- Row count theo bảng, partition, tenant và khoảng thời gian.
- Tổng dung lượng table, index, object và log.
- Min, max, median, percentile của trường số hoặc kích thước.
- Tỷ lệ null, empty, missing và giá trị mặc định.
- Cardinality và tần suất các giá trị phổ biến.
- Tỷ lệ theo trạng thái nghiệp vụ.
- Số lượng bản ghi con trên mỗi parent.
- Phân bố độ sâu quan hệ hoặc kích thước aggregate.
- Tỷ lệ insert, update, delete và tốc độ tăng theo thời gian.
- Tần suất truy vấn theo route hoặc nhóm thao tác.
- Top tenant/key theo dữ liệu và theo hoạt động.
- Dữ liệu cũ, dữ liệu lưu trữ và các phiên bản schema còn tồn tại.

### Ví dụ data profile

| Thuộc tính | Production profile minh họa | Dataset kiểm thử cần phản ánh |
|---|---|---|
| Orders | 120 triệu dòng | Gần quy mô hoặc có lý do rõ nếu dùng scale factor |
| Tenants | 18.000 tenant | Có tenant nhỏ, trung bình và một nhóm rất lớn |
| Orders per tenant | Median 900, p99 1,2 triệu | Giữ phân bố lệch, không chia đều |
| Status | 70% completed, 18% pending, 8% cancelled, 4% khác | Giữ tỷ lệ trạng thái gần thực tế |
| Created date | 24 tháng, tăng mạnh vào cuối tuần | Mô phỏng độ tập trung theo thời gian |
| Order items | Median 2, p99 35 | Có đơn một dòng và đơn nhiều dòng |
| Optional fields | 12% một trường ghi chú bị null | Giữ tỷ lệ null tương tự |
| Payload size | p95 8 KB, một số payload lớn hơn | Có tail dữ liệu lớn |

Các con số chỉ là ví dụ minh họa. Profile thật cần có nguồn, thời điểm thu thập, phạm vi và người xác nhận. Khi dùng dữ liệu tổng hợp, cần kiểm tra rằng quan hệ giữa các thuộc tính quan trọng vẫn được giữ.

### Profile phải gắn với workload

Không cần mô phỏng mọi cột nếu bài test chỉ tập trung vào một thao tác cụ thể. Tuy nhiên, cần giữ các thuộc tính ảnh hưởng đến query, serialization, lock, index, memory hoặc kết quả nghiệp vụ của thao tác đó.

Ví dụ:

- Test index tìm đơn cần cardinality, skew, time distribution và query predicates.
- Test migration đổi kiểu dữ liệu cần các giá trị biên, null, định dạng cũ và bản ghi lỗi.
- Test xóa dữ liệu hết hạn cần phân bố tuổi, partition và số lượng bản ghi mỗi batch.
- Test export cần payload size, số bản ghi, encoding và tốc độ ghi file.
- Test backfill cần tốc độ cập nhật đồng thời, replication và transaction log.

## 4. Chọn phương pháp tạo dữ liệu an toàn

Có nhiều cách tạo dataset đại diện. Lựa chọn phụ thuộc độ nhạy dữ liệu, mục tiêu kiểm thử, khả năng giữ quan hệ và yêu cầu bảo mật.

### Dữ liệu tổng hợp (synthetic data)

Synthetic data được tạo theo schema, quy tắc và phân bố đã xác định, không sao chép trực tiếp bản ghi cá nhân production.

Ưu điểm:

- Có thể tạo dữ liệu ở quy mô lớn và lặp lại được.
- Có thể kiểm soát trường hợp biên, lỗi và dữ liệu hiếm.
- Không cần đưa dữ liệu cá nhân thật vào môi trường test nếu generator được thiết kế đúng.
- Có thể tạo tenant, key nóng, payload lớn và trạng thái hiếm theo kịch bản.

Giới hạn:

- Dữ liệu tổng hợp dễ mất tương quan giữa các trường.
- Generator đơn giản thường phân bố đều, không phản ánh skew.
- Có thể không tái tạo được các lỗi lịch sử hoặc định dạng cũ.
- Quan hệ và constraint phức tạp cần được mô hình hóa cẩn thận.

Generator cần có seed, version và cấu hình để có thể tái tạo cùng một dataset. Cần kiểm tra profile đầu ra so với profile tham chiếu, không chỉ kiểm tra tổng số dòng.

### Dữ liệu production đã ẩn danh hoặc biến đổi

Trong một số trường hợp, dữ liệu tổng hợp không tái tạo đủ hình dạng và quan hệ. Tổ chức có thể sử dụng bản sao đã được masking hoặc biến đổi theo quy trình bảo mật được phê duyệt.

Cần bảo đảm:

- Xác định trường nhạy cảm và phân loại dữ liệu trước khi sao chép.
- Masking hoặc tokenization được áp dụng nhất quán giữa các bảng.
- Không thể đảo ngược dữ liệu nhạy cảm từ bản test nếu không có quyền và cơ chế được phê duyệt.
- Bảo vệ dữ liệu suy diễn, quasi-identifiers và tổ hợp thuộc tính có thể tái nhận diện.
- Xóa hoặc thay credential, token, key, email, phone và endpoint production.
- Giới hạn quyền truy cập, thời gian lưu và khả năng export.
- Có kiểm tra sau masking và audit.
- Tuân thủ chính sách dữ liệu, pháp lý và hợp đồng liên quan.

Chỉ thay tên hoặc email không bảo đảm dữ liệu đã an toàn. Ngày sinh, địa chỉ, lịch sử giao dịch hoặc tổ hợp thuộc tính có thể nhận diện lại một cá nhân. Cần dùng phương pháp masking phù hợp và đánh giá rủi ro tái nhận diện.

### Lấy mẫu từ production

Sampling có thể giảm dung lượng nhưng dễ làm mất phân bố và quan hệ quan trọng. Lấy ngẫu nhiên 1% bản ghi có thể bỏ qua tenant lớn, sự kiện hiếm hoặc quan hệ dài.

Một phương pháp lấy mẫu cần xác định:

- Đơn vị lấy mẫu: row, tenant, account, aggregate, time window hay partition.
- Cách giữ quan hệ cha/con và foreign key.
- Cách giữ nhóm giá trị hiếm hoặc dữ liệu biên.
- Cách giữ skew và hot keys.
- Cách biến đổi dữ liệu nhạy cảm.
- Cách kiểm tra profile sau khi lấy mẫu.
- Những kết luận nào không thể rút ra từ sample.

Với test quy mô lớn, có thể dùng synthetic data để mở rộng sample đã masking, nhưng phải giữ logic và phân bố có ý nghĩa.

### Kết hợp nhiều nguồn

Một dataset tốt có thể kết hợp:

- Synthetic data cho quy mô và trường hợp biên.
- Masked sample cho phân bố, tương quan và dữ liệu lịch sử.
- Fixture nhỏ được tạo thủ công cho các trường hợp nghiệp vụ quan trọng.
- Dataset chuyên biệt cho lỗi, null, duplicate, out-of-order hoặc schema version cũ.

Mỗi nguồn cần có provenance, owner và chính sách lưu trữ rõ ràng.

## 5. Bảo vệ dữ liệu khi tạo và sử dụng dataset

Kiểm thử trên dữ liệu đại diện không có nghĩa phải sao chép toàn bộ dữ liệu production sang mọi môi trường. Việc di chuyển dữ liệu có thể tạo thêm rủi ro bảo mật và tuân thủ.

### Nguyên tắc an toàn

- Chỉ thu thập những thuộc tính cần thiết cho mục tiêu kiểm thử.
- Ưu tiên thống kê tổng hợp hoặc synthetic data.
- Mask dữ liệu nhạy cảm trước khi đưa vào môi trường test.
- Không sao chép secret, credential, access token, private key hoặc session.
- Tách network và identity của test khỏi production.
- Dùng account và endpoint giả lập cho external provider.
- Mã hóa dữ liệu khi truyền và khi lưu.
- Giới hạn quyền đọc, export và thời gian tồn tại.
- Ghi audit cho việc tạo, sao chép, truy cập và xóa dataset.
- Có quy trình xóa dữ liệu test sau khi hoàn tất.

### Ngăn kết nối nhầm đến production

Một môi trường performance test có thể tạo tải lớn hoặc chạy script cập nhật hàng triệu dòng. Cần kiểm tra:

- Connection string và DNS trỏ đúng môi trường test.
- IAM role không có quyền ghi production.
- Payment, email, SMS và webhook dùng sandbox hoặc mock.
- Bucket, queue, topic và database có namespace riêng.
- Secret và certificate thuộc test environment.
- Egress policy ngăn kết nối không được phép.
- Pipeline hiển thị rõ target environment trước khi chạy.

Với thao tác có nguy cơ phá hủy dữ liệu, cần dùng account thử nghiệm, dataset có thể tái tạo và điều kiện dừng rõ ràng. Không dùng một bản sao production còn kết nối tới provider thật mà không có kiểm soát.

## 6. Giữ quan hệ và tính hợp lệ của dataset

Một tập dữ liệu có số lượng đúng nhưng quan hệ bị hỏng sẽ không đại diện cho production. Ví dụ, nếu lấy ngẫu nhiên order mà không lấy customer tương ứng, foreign key bị thiếu và query join có thể trả kết quả khác thực tế.

Cần bảo toàn:

- Primary key và foreign key.
- Quan hệ một-nhiều, nhiều-nhiều và thứ tự nghiệp vụ.
- Aggregate boundary.
- Unique constraint và natural key.
- Trạng thái chuyển tiếp hợp lệ.
- Timestamp và thứ tự sự kiện.
- Quan hệ giữa tenant và dữ liệu của tenant.
- Partition key và phân bố shard.
- Các bảng phụ thuộc vào cùng một entity.

### Tạo dữ liệu theo dependency order

Một cách phổ biến là tạo parent trước child:

1. Tenant, account hoặc customer.
2. Product, catalog hoặc reference data.
3. Order hoặc aggregate gốc.
4. Order item, payment và reservation.
5. Event, audit record và projection.
6. Search index, cache hoặc analytics fixture.

Thứ tự cụ thể phụ thuộc schema và cách tạo dữ liệu. Với quan hệ vòng hoặc dữ liệu event-sourced, có thể cần staging table, deferred constraint hoặc quy trình import chuyên biệt.

### Kiểm tra tính toàn vẹn

Sau khi tạo dataset, chạy kiểm tra:

- Số lượng bản ghi theo bảng và partition.
- Số lượng orphan record.
- Duplicate ở các khóa phải duy nhất.
- Giá trị nằm ngoài miền hợp lệ.
- Trạng thái không thể chuyển theo state machine.
- Timestamp không hợp lý hoặc sai thứ tự.
- Quan hệ tenant bị chéo.
- Tổng hợp số lượng hoặc số tiền không khớp.
- Tỷ lệ null và phân bố lệch so với profile mục tiêu.

Có thể dùng các truy vấn kiểm tra khái quát:

~~~sql
-- Tìm order không có customer tương ứng
SELECT COUNT(*) AS orphan_orders
FROM orders o
LEFT JOIN customers c ON c.id = o.customer_id
WHERE c.id IS NULL;

-- Kiểm tra khóa nghiệp vụ bị trùng
SELECT tenant_id, external_reference, COUNT(*) AS duplicate_count
FROM orders
GROUP BY tenant_id, external_reference
HAVING COUNT(*) > 1;

-- Đếm dữ liệu theo trạng thái
SELECT status, COUNT(*) AS row_count
FROM orders
GROUP BY status;
~~~

Các truy vấn chỉ là mẫu minh họa. Tên bảng, cột và constraint cần điều chỉnh theo schema thực tế. Không chạy truy vấn nặng trên production chỉ để tạo profile nếu chưa đánh giá tác động và được phê duyệt.

## 7. Mô phỏng workload giống production

Dataset chỉ là một phần của kiểm thử. Hệ thống còn cần workload phản ánh cách người dùng và job thực sự đọc, ghi và xử lý dữ liệu.

### Thành phần của workload profile

- Tỷ lệ read/write/delete.
- Phân bố endpoint hoặc query type.
- Arrival rate và concurrency.
- Burst và khoảng thời gian cao điểm.
- Tỷ lệ truy vấn theo tenant hoặc key nóng.
- Kích thước request và response.
- Tỷ lệ cache hit/miss.
- Số join, sort, aggregation và pagination.
- Batch size và số worker.
- Tỷ lệ retry, timeout và duplicate event.
- Tác vụ nền chạy đồng thời: backup, CDC, report, compaction và vacuum.
- Thời gian giữ tải và chu kỳ lặp.

Một workload có 80% read và 20% write có thể rất khác workload 80% write dù cùng tổng request/s. Tương tự, một batch 100.000 bản ghi có thể tạo lock và log volume khác nhiều request đơn lẻ.

### Phân bố tải

Không nên chỉ gửi request theo tốc độ cố định nếu production có burst, giờ cao điểm hoặc tenant skew. Có thể mô phỏng:

- Constant arrival rate để đo sustainable throughput.
- Ramp-up theo bậc để tìm saturation.
- Burst ngắn để kiểm tra queue và autoscaling.
- Diurnal pattern để mô phỏng chu kỳ ngày.
- Hot-key workload để kiểm tra contention.
- Long-running soak để phát hiện leak hoặc tăng backlog.
- Concurrent background jobs để kiểm tra cạnh tranh tài nguyên.

### Open-loop và closed-loop load

Trong closed-loop test, client gửi request mới sau khi request trước hoàn tất. Khi hệ thống chậm, tốc độ gửi tự giảm; điều này có thể che giấu quá tải.

Trong open-loop test, arrival rate được định trước và không giảm chỉ vì response chậm. Cách này phản ánh tốt hơn lượng tải đến từ bên ngoài trong nhiều hệ thống, nhưng cần kiểm soát để tránh tạo quá tải không giới hạn.

Báo cáo nên nêu mô hình tải đã dùng và đo offered load, accepted load, completed throughput cùng dropped/rejected requests. Nếu chỉ báo cáo throughput hoàn tất, hệ thống từ chối nhiều request có thể trông như vẫn ổn định.

## 8. Kiểm thử thay đổi dữ liệu và migration ở quy mô thực tế

Thay đổi dữ liệu có thể bao gồm thêm cột, đổi kiểu, tạo index, backfill, chuẩn hóa, chuyển partition, thay schema event hoặc xóa dữ liệu cũ. Những thao tác này có hành vi khác khi quy mô tăng.

### Expand-and-contract migration

Một chiến lược giảm rủi ro là chia thay đổi schema thành các bước tương thích:

1. **Expand:** thêm cấu trúc mới mà ứng dụng cũ vẫn hoạt động.
2. **Dual compatibility:** cập nhật ứng dụng để đọc hoặc ghi theo cách tương thích trong giai đoạn chuyển tiếp.
3. **Backfill:** điền dữ liệu mới theo batch có giới hạn.
4. **Validate:** đối chiếu số lượng, giá trị và invariant.
5. **Switch reads:** chuyển đọc sang cấu trúc mới sau khi đủ điều kiện.
6. **Stop old writes:** ngừng ghi cấu trúc cũ khi mọi consumer đã sẵn sàng.
7. **Contract:** xóa cấu trúc cũ sau khi xác nhận không còn consumer phụ thuộc.

Mỗi bước cần có tiêu chí hoàn tất, metric, owner và cách dừng. Không xóa cột cũ chỉ vì một phiên bản ứng dụng đã deploy nếu còn worker, report hoặc consumer chưa được nâng cấp.

### Kiểm thử backfill

Backfill cần được thử trên số lượng dữ liệu và phân bố gần thực tế. Theo dõi:

- Rows/s hoặc entities/s được xử lý.
- Thời gian mỗi batch.
- CPU, memory, I/O và transaction log.
- Lock wait, deadlock và query latency của workload chính.
- Replication lag và CDC lag.
- Queue depth và oldest event age.
- Tỷ lệ lỗi, retry và số bản ghi phải xử lý lại.
- Khả năng pause/resume và tiếp tục từ checkpoint.
- Tổng thời gian ước tính khi chạy trên toàn bộ dữ liệu.

Batch quá lớn có thể giữ transaction lâu, tăng log và lock. Batch quá nhỏ có thể tạo overhead điều phối, query và commit. Cần đo để chọn batch size và concurrency phù hợp.

### Tính idempotent và resumable

Một job backfill có thể bị dừng giữa chừng do deploy, lỗi worker hoặc quá tải. Khi chạy lại, nó không nên ghi trùng hoặc làm sai dữ liệu.

Nên xác định:

- Checkpoint theo primary key, partition hoặc version.
- Điều kiện chọn bản ghi chưa xử lý.
- Idempotency của phép biến đổi.
- Cách xử lý bản ghi được cập nhật đồng thời.
- Cách phát hiện bản ghi lỗi và đưa vào retry/dead-letter.
- Cách xác minh job đã hoàn tất toàn bộ phạm vi.
- Cách rollback hoặc chạy compensation nếu cần.

Không nên chỉ lưu một offset mà không kiểm tra thay đổi đồng thời. Nếu bản ghi được sửa sau khi checkpoint đi qua, backfill có thể bỏ sót hoặc ghi đè dữ liệu mới.

## 9. Đo hiệu năng và tác động lên dịch vụ

Một thao tác có thể hoàn tất nhanh khi chạy riêng nhưng làm production-like workload chậm đi khi chạy đồng thời. Cần đo cả hiệu năng của thay đổi và tác động đến các chức năng khác.

### Nhóm metric cần thu thập

| Nhóm | Metric |
|---|---|
| Workload | Offered rate, accepted rate, completed throughput, concurrency |
| Latency | p50, p95, p99, max có ngữ cảnh; query và transaction duration |
| Correctness | Success rate, validation failures, duplicate, missing và mismatch |
| Database | CPU, memory, IOPS, buffer/cache hit, locks, deadlocks, connections |
| Storage | Table/index size, read/write bytes, free space, I/O latency |
| Replication | Replication lag, WAL/binlog generation, replica apply rate |
| Queue/CDC | Depth, consumer lag, oldest event age, retries và dead-letter |
| Application | Heap, GC, thread/worker pool, connection pool và in-flight |
| Network | Throughput, retransmit, packet drops và egress |
| Migration job | Rows/s, batch duration, checkpoint, retry và progress |
| Cost | Compute hours, storage growth, I/O, network egress và service cost |

### Đo tác động đồng thời

Trong test migration, nên chạy một workload đại diện cho traffic chính cùng lúc. So sánh baseline và migration run:

- p95/p99 latency của luồng chính.
- Error rate và business success rate.
- Throughput hoàn tất.
- Lock wait và connection acquire wait.
- Replication lag và queue age.
- CPU/I/O và thời gian phản hồi của database.
- Số request bị từ chối hoặc timeout.

Nếu migration hoàn tất nhanh nhưng làm luồng đặt hàng vi phạm SLO, nó chưa đạt tiêu chí vận hành.

### Đánh giá hiệu năng trước và sau thay đổi

Với index hoặc schema change, cần so sánh cùng workload và cùng cấu hình:

- Query plan và số rows scanned.
- Logical/physical reads.
- CPU và I/O trên mỗi request.
- Latency percentiles.
- Write amplification và thời gian cập nhật index.
- Storage growth.
- Lock hoặc contention.
- Tác động đến backup và restore.

Không nên chỉ nhìn một query chạy nhanh hơn. Thêm index có thể tăng read performance nhưng làm write chậm, tăng storage và kéo dài backup.

## 10. Kiểm tra tính đúng đắn sau thay đổi

Hiệu năng tốt không có ý nghĩa nếu thay đổi làm sai dữ liệu. Mọi bài test data change cần có validation trước và sau.

### Các lớp kiểm tra

**Structural validation**

- Schema đúng version.
- Constraint, index, partition và foreign key tồn tại.
- Kiểu dữ liệu và nullability đúng.
- Không còn consumer phụ thuộc cấu trúc cũ ngoài kế hoạch.

**Row-level validation**

- Số lượng bản ghi phù hợp.
- Giá trị được biến đổi đúng.
- Không mất hoặc nhân đôi bản ghi.
- Giá trị null/default được xử lý theo quy tắc.
- Timestamp và version hợp lệ.

**Aggregate validation**

- Tổng số đơn, số dư, tổng số lượng hoặc giá trị nghiệp vụ khớp.
- Count theo tenant, trạng thái, ngày và partition hợp lý.
- Tổng trước/sau migration được giải thích nếu có thay đổi nghiệp vụ.
- Các invariant vẫn được bảo toàn.

**Referential validation**

- Không có orphan record ngoài quy tắc cho phép.
- Quan hệ parent-child đầy đủ.
- Tenant boundary không bị phá vỡ.
- Event và projection tham chiếu đúng entity.

**Behavioral validation**

- API và job đọc/ghi được dữ liệu mới.
- Các luồng chuyển trạng thái hoạt động.
- Report và downstream consumer phản ánh đúng dữ liệu.
- Retry và replay không tạo tác dụng phụ lặp.
- Rollback hoặc compensation hoạt động theo thiết kế.

### So sánh checksum và hash

Checksum hoặc hash có thể giúp phát hiện khác biệt byte-level hoặc nội dung giữa hai tập dữ liệu, nhưng không tự chứng minh ý nghĩa nghiệp vụ đúng. Khi dữ liệu được chuyển đổi hợp lệ, byte của hai phiên bản có thể khác nhau. Cần xác định canonical representation và đối chiếu theo khóa, version, aggregate hoặc quy tắc nghiệp vụ.

Ví dụ, so sánh tổng số đơn và tổng tiền theo tenant/ngày có thể phát hiện sai lệch tổng hợp, nhưng vẫn cần kiểm tra bản ghi cụ thể khi có mismatch.

## 11. Xác định tiêu chí đạt và ngưỡng dừng

Trước khi chạy test, cần định nghĩa tiêu chí đạt để tránh diễn giải kết quả theo cảm tính sau khi đã có dữ liệu.

Một bộ tiêu chí có thể gồm:

- Dataset đạt profile mục tiêu về volume, cardinality, skew, quan hệ và kích thước.
- Tỷ lệ dữ liệu được mask hoặc synthetic đúng chính sách.
- Migration/backfill hoàn thành trong cửa sổ thời gian cho phép.
- Không phá business invariant hoặc constraint.
- Không có duplicate/missing ngoài giới hạn được phê duyệt.
- p95/p99 của workload chính không vượt SLO hoặc degradation budget.
- Lock, replication lag và queue age nằm trong giới hạn.
- Job có thể pause/resume và tiếp tục an toàn.
- Có checkpoint, log và bằng chứng tiến độ.
- Tác động chi phí và storage nằm trong dự báo.
- Có rollback/restore hoặc compensation đã kiểm chứng.

### Ngưỡng dừng

Cần dừng hoặc pause test nếu:

- Test target không chắc chắn là môi trường cô lập.
- Có dấu hiệu kết nối tới production ngoài phạm vi phê duyệt.
- Data validation phát hiện sai lệch nghiêm trọng.
- Error rate hoặc latency của workload chính vượt ngưỡng.
- Lock, replication lag hoặc queue age tăng không kiểm soát.
- Storage hoặc transaction log gần đầy.
- Backfill tạo duplicate hoặc bỏ sót bản ghi.
- Không thể pause/resume an toàn.
- Dataset chứa dữ liệu nhạy cảm chưa được xử lý đúng chính sách.

Ngưỡng cụ thể cần được xác định trước theo SLO, RPO/RTO, capacity budget và mức criticality. Người có quyền dừng test và kênh liên lạc cần được ghi trong test plan.

## 12. Quy trình kiểm thử trên dữ liệu đại diện

Một quy trình thực tế có thể triển khai theo các bước:

1. **Xác định thay đổi và câu hỏi kiểm thử.** Nêu rõ migration, query, backfill, import hoặc cleanup cần xác minh điều gì.
2. **Xác định luồng nghiệp vụ và invariant.** Chọn dữ liệu, consumer và kết quả không được sai.
3. **Lập data profile.** Thu thập volume, distribution, cardinality, skew, null, relationship, temporal shape và growth.
4. **Chọn phương pháp dataset.** Synthetic, masked sample hoặc kết hợp; ghi provenance và policy.
5. **Kiểm tra dataset.** Xác minh quan hệ, constraint, profile và độ an toàn.
6. **Chuẩn bị môi trường gần production.** Cấu hình database, storage, network, instance, index và dependency phù hợp.
7. **Thiết kế workload.** Request mix, concurrency, arrival rate, batch size, burst và background activity.
8. **Chạy baseline.** Đo hiệu năng và correctness trước thay đổi.
9. **Chạy thay đổi trên quy mô đại diện.** Thu thập progress, resource, lock, lag, error và cost.
10. **Chạy validation sau thay đổi.** Kiểm tra row-level, aggregate, invariant và downstream.
11. **Kiểm tra dừng, tiếp tục và phục hồi.** Thử pause/resume, retry, rollback hoặc compensation theo phạm vi.
12. **So sánh và báo cáo.** So baseline với kết quả, nêu điều kiện, giới hạn và rủi ro còn lại.
13. **Đưa bằng chứng vào ORR.** Ghi owner, quyết định, trigger và kế hoạch theo dõi production.

~~~mermaid
flowchart TD
    A["Xác định thay đổi và mục tiêu test"] --> B["Lập data profile production"]
    B --> C["Tạo synthetic / masked dataset"]
    C --> D["Kiểm tra an toàn và tính toàn vẹn"]
    D --> E["Chuẩn bị môi trường production-like"]
    E --> F["Chạy baseline workload"]
    F --> G["Chạy migration / data change"]
    G --> H["Đo hiệu năng và tác động"]
    H --> I["Validate dữ liệu và invariant"]
    I --> J["Test pause / resume / recovery"]
    J --> K["So sánh, ghi bằng chứng ORR"]
~~~

### Mẫu test plan

~~~yaml
data_scale_test:
  change:
    name: order-schema-migration
    owner: commerce-data-team
    release_reference: "change-or-release-id"

  dataset:
    source: synthetic-plus-masked-sample
    target_rows: 120000000
    tenant_count: 18000
    preserve_skew: true
    preserve_relationships: true
    include_legacy_records: true
    privacy_review: approved

  workload:
    read_write_mix:
      read_percent: 80
      write_percent: 20
    arrival_profile: peak-with-bursts
    background_jobs:
      - backup
      - cdc
      - reporting

  acceptance:
    business_invariants: pass
    missing_or_duplicate_records: within-approved-threshold
    primary_workload_slo: pass
    replication_lag: within-budget
    migration_window: within-approved-window
    pause_resume: verified

  safety:
    environment: isolated-performance
    production_write_access: denied
    external_providers: sandbox-or-mocked
    stop_conditions: documented

  evidence:
    baseline_report: "link-to-baseline"
    test_report: "link-to-results"
    validation_report: "link-to-data-checks"
    runbook: "link-to-runbook"
~~~

Mẫu này chỉ minh họa cấu trúc tài liệu. Số lượng dòng, tỷ lệ workload, ngưỡng mismatch và tiêu chí SLO phải được xác định từ profile và yêu cầu thực tế; không dùng các giá trị mẫu làm cam kết production.

## 13. Duy trì khả năng tái lập và quản lý dataset

Một lần kiểm thử thành công chỉ có giá trị nếu có thể giải thích và tái lập trong điều kiện tương đương. Dataset và generator cần được quản lý như một phần của test artifact.

Nên lưu:

- Dataset ID và version.
- Generator version, seed và tham số.
- Data profile mục tiêu và profile thực tế.
- Nguồn dữ liệu, phương pháp masking và approval reference.
- Thời điểm tạo, refresh và hết hạn.
- Schema version và migration history.
- Workload script version và test configuration.
- Môi trường, resource size và dependency versions.
- Checksum hoặc manifest để xác định dataset.
- Kết quả validation trước khi test.
- Quy trình cleanup và người chịu trách nhiệm.

### Refresh dữ liệu

Dataset cũ có thể không còn đại diện khi production tăng trưởng hoặc thay đổi hành vi. Cần xác định chu kỳ refresh theo tốc độ thay đổi và mục tiêu test. Sau mỗi lần refresh, chạy lại profile comparison và privacy checks.

Không nên refresh bằng cách copy production trực tiếp vào môi trường test nếu chưa masking và phê duyệt. Một pipeline refresh an toàn cần thực hiện masking trước khi dữ liệu rời khỏi boundary được bảo vệ, hoặc tạo synthetic dataset từ profile tổng hợp.

### Cleanup và retention

Sau khi test, cần:

- Xóa dữ liệu nhạy cảm hoặc dataset hết hạn theo chính sách.
- Thu hồi credential tạm thời.
- Xóa snapshot và volume test không còn cần.
- Xóa log hoặc artifact chứa payload nhạy cảm theo retention policy.
- Giữ lại kết quả tổng hợp và báo cáo đã được phép lưu.
- Ghi audit cho cleanup.

## 14. Đưa kết quả vào Operational Readiness Review

ORR cần xác nhận thay đổi dữ liệu đã được thử trên quy mô và hình dạng đủ đại diện, đồng thời có bằng chứng rằng dịch vụ vẫn đáp ứng yêu cầu khi thao tác chạy.

Các câu hỏi cần trả lời:

- Dataset có phản ánh volume, cardinality, skew, null, quan hệ và temporal distribution không?
- Nguồn dữ liệu test có được synthetic hoặc masking theo chính sách không?
- Test environment có bị cô lập khỏi production và external provider thật không?
- Workload có phản ánh read/write mix, concurrency, burst và background job không?
- Baseline và post-change metrics có thể so sánh không?
- Migration/backfill có checkpoint, idempotency, pause/resume và cách xử lý bản ghi lỗi không?
- Business invariant, row count, aggregate và referential integrity có được xác minh không?
- p95/p99, error rate, lock, replication lag và queue age có nằm trong budget không?
- Có kiểm tra storage, transaction log, backup và restore impact không?
- Có rollback, compensation hoặc recovery plan đã được thử không?
- Dataset, script và kết quả có version, owner và thời hạn lưu không?
- Các giả định và giới hạn của test có được ghi rõ không?

Có thể sử dụng ba trạng thái ORR:

| Trạng thái | Điều kiện liên quan đến kiểm thử dữ liệu |
|---|---|
| **Ready** | Dataset đủ đại diện; kiểm thử correctness và performance đạt; thao tác có thể dừng/tiếp tục an toàn; bằng chứng và owner rõ |
| **Ready with actions** | Còn giới hạn về quy mô hoặc kịch bản chưa thử nhưng có biện pháp bù, owner, thời hạn và người chấp nhận rủi ro |
| **Not ready** | Test chỉ dùng dữ liệu nhỏ không đại diện, có sai lệch dữ liệu, vượt SLO/capacity hoặc không có cách kiểm soát và phục hồi |

Nếu chưa thể tạo dataset bằng đúng quy mô production, có thể dùng scale factor hoặc mô hình dự báo đã hiệu chỉnh bằng benchmark. Tuy nhiên, cần ghi rõ phần nào đã đo trực tiếp, phần nào là ngoại suy và rủi ro của giả định. Không nên trình bày một test 1% dữ liệu như bằng chứng đầy đủ cho 100% nếu không có cơ sở.

## 15. Ví dụ: kiểm thử backfill trên hệ thống đơn hàng

Một hệ thống có 120 triệu đơn hàng, 18.000 tenant và một migration cần bổ sung trường chuẩn hóa để hỗ trợ truy vấn theo trạng thái giao hàng. Đội dự kiến chạy backfill trên production sau khi deploy phiên bản tương thích.

### Profile dữ liệu và dataset

Dataset test được tạo từ synthetic data kết hợp sample đã masking. Nó giữ:

- Phân bố tenant lệch, gồm một nhóm tenant rất lớn.
- Tỷ lệ trạng thái đơn và phân bố theo thời gian.
- Quan hệ order-item, payment và shipment.
- Các bản ghi cũ dùng schema version trước.
- Trường null, giá trị biên và payload lớn.
- Các tenant có nhiều cập nhật đồng thời.

Trước khi test, đội kiểm tra foreign key, duplicate key, row count, phân bố trạng thái và tổng số đơn theo tenant/ngày. Dataset không chứa credential hoặc thông tin cá nhân nguyên bản.

### Workload và migration

Đội chạy một workload gồm đọc lịch sử đơn, tạo đơn mới, cập nhật trạng thái giao hàng và job báo cáo. Backfill chạy theo batch dựa trên khóa tăng dần, có checkpoint và concurrency limit. Trong mỗi batch, script chỉ cập nhật bản ghi chưa có version mới và ghi tiến độ.

Các metric được theo dõi gồm:

- Rows/s và batch duration.
- p95/p99 của API đọc và ghi.
- Database CPU, I/O, connection và lock wait.
- Replication lag và transaction log growth.
- Queue age của event giao hàng.
- Số bản ghi retry và lỗi validation.

### Kết quả và quyết định

Giả sử test cho thấy batch size lớn nhất tạo lock wait tăng và p99 của API vượt budget. Đội giảm batch size và concurrency, sau đó chạy lại để xác nhận throughput backfill vẫn đủ hoàn tất trong cửa sổ cho phép mà không vi phạm SLO.

Sau migration, đội so sánh số bản ghi đã cập nhật với số bản ghi đủ điều kiện, kiểm tra phân bố giá trị mới, đối chiếu tổng theo tenant và chạy query plan cho truy vấn mới. Test cũng dừng worker giữa chừng rồi resume từ checkpoint để xác nhận không bỏ sót hoặc cập nhật trùng.

ORR xem xét báo cáo baseline, migration run, validation, pause/resume, ngưỡng dừng, owner và runbook. Nếu test không đạt trên tenant lớn nhất hoặc không thể chứng minh resume an toàn, rollout cần được giới hạn hoặc hoãn cho đến khi có bằng chứng bổ sung.

## 16. Những sai lầm thường gặp

**Chỉ sao chép số lượng bản ghi.** Hai dataset cùng row count có thể có cardinality, skew và payload khác nhau. Cần so sánh data profile nhiều chiều.

**Chia dữ liệu đều cho mọi tenant.** Cách này bỏ qua tenant lớn và hotspot. Cần giữ phân bố thực tế hoặc kịch bản tail có chủ đích.

**Lấy mẫu ngẫu nhiên làm mất quan hệ.** Bản ghi con có thể thiếu parent, event mất thứ tự hoặc foreign key không còn hợp lệ. Cần sampling theo aggregate hoặc giữ dependency.

**Dùng dữ liệu nhỏ để kết luận hiệu năng.** Query plan, index, lock và memory behavior thay đổi theo quy mô. Cần test ở scale phù hợp hoặc ghi rõ giới hạn ngoại suy.

**Dùng production data chưa masking.** Điều này tạo rủi ro lộ dữ liệu và credential. Cần synthetic data hoặc quy trình masking được phê duyệt.

**Chỉ đo thời gian migration.** Migration nhanh nhưng làm API chính vi phạm SLO vẫn là thất bại. Cần chạy workload đồng thời và đo tác động.

**Không mô phỏng dữ liệu cũ.** Legacy records, null, schema version cũ và trạng thái hiếm thường là nơi migration thất bại. Cần đưa chúng vào profile.

**Không kiểm thử pause/resume.** Job có thể chạy tốt một lần nhưng không an toàn khi bị gián đoạn. Cần checkpoint, idempotency và test resume.

**Không xác minh dữ liệu sau thay đổi.** Script chạy hết không chứng minh không mất hoặc nhân đôi bản ghi. Cần row-level, aggregate và invariant checks.

**Bỏ qua background workload.** Backup, CDC, report và replication cạnh tranh cùng tài nguyên. Cần mô phỏng các tác vụ liên quan.

**Không lưu dataset và generator version.** Kết quả không thể tái lập hoặc giải thích khi production thay đổi. Cần quản lý provenance và version.

**Không cleanup dữ liệu test.** Dataset và credential tạm có thể tồn tại lâu hơn cần thiết. Cần retention và cleanup owner.

## Kết luận

Kiểm thử trên quy mô dữ liệu đại diện cho sản xuất cần mô phỏng cả kích thước lẫn hình dạng dữ liệu: phân bố, cardinality, skew, quan hệ, trạng thái, dữ liệu cũ và tốc độ thay đổi. Dataset phải được tạo hoặc masking an toàn, kiểm tra tính toàn vẹn và gắn với một workload có read/write mix, concurrency, burst và background activity phù hợp.

Một thay đổi dữ liệu chỉ sẵn sàng khi đã chứng minh tính đúng đắn, hiệu năng, tác động lên workload chính, khả năng pause/resume và phương án phục hồi trong điều kiện đủ gần production. Data profile, test plan, baseline, telemetry, validation và runbook cần được lưu cùng owner và giới hạn kiểm thử. Những bằng chứng này giúp ORR đánh giá liệu thay đổi có thể vận hành an toàn ở quy mô production hay chưa.

