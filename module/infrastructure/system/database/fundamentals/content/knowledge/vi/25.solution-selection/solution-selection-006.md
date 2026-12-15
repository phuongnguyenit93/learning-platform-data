# Chi phí triển khai, vận hành và kỹ năng của đội ngũ

Khi lựa chọn một hệ quản trị cơ sở dữ liệu, một dịch vụ database cloud hoặc một nền tảng kho dữ liệu, giá license hay giá máy chủ chỉ là một phần của quyết định. Một giải pháp có phí ban đầu thấp vẫn có thể trở nên đắt đỏ nếu cần nhiều công sức quản trị, khó tích hợp, tốn chi phí sao lưu và khôi phục, hoặc đòi hỏi đội ngũ phải học và duy trì nhiều kỹ năng mới.

**Tổng chi phí sở hữu (Total Cost of Ownership — TCO)** là cách nhìn toàn bộ chi phí trong một khoảng thời gian: từ đánh giá, triển khai, di chuyển dữ liệu, tích hợp, vận hành, bảo mật, hỗ trợ, mở rộng cho tới khi thay thế hoặc ngừng sử dụng giải pháp. Cùng với TCO, cần đánh giá **năng lực đội ngũ**: ai thiết kế schema, tối ưu truy vấn, quản lý backup, xử lý sự cố, bảo vệ dữ liệu và trực vận hành?

Bài thuộc chương **Lựa chọn giải pháp** của **DATABASE_FUNDAMENTALS**. Người học sẽ biết cách lập mô hình chi phí vòng đời, phân biệt chi phí đầu tư và chi phí định kỳ, đánh giá chi phí ẩn, so sánh tự quản trị với dịch vụ managed, tính đến migration và rủi ro phụ thuộc nhà cung cấp, đồng thời đối chiếu yêu cầu công nghệ với kỹ năng thực tế của nhóm. Các ví dụ số trong bài chỉ nhằm minh họa phương pháp tính, không phải báo giá thị trường.

## 1. Vì sao không nên chọn database chỉ theo giá ban đầu?

Giả sử hai giải pháp cùng đáp ứng truy vấn và dung lượng dữ liệu hiện tại:

- Giải pháp A không mất phí license nhưng nhóm phải tự cài đặt, nâng cấp, backup, giám sát và xử lý sự cố.
- Giải pháp B tính phí dịch vụ hằng tháng, nhưng nhà cung cấp quản lý phần lớn hạ tầng, bản vá và backup theo gói dịch vụ.

Nếu chỉ so sánh license, A có vẻ rẻ hơn. Nhưng khi tính giờ công DBA/platform, trực ngoài giờ, hạ tầng dự phòng, lưu trữ backup, kiểm thử phục hồi và thời gian ngừng dịch vụ, kết quả có thể khác.

Tương tự, một NoSQL database có thể phù hợp với dữ liệu linh hoạt và tải ghi phân tán, nhưng nếu ứng dụng cần nhiều phép join và transaction quan hệ, chi phí viết lại logic, đồng bộ dữ liệu và duy trì tính nhất quán có thể cao. Một data warehouse có thể tối ưu phân tích, nhưng không nhất thiết phù hợp để phục vụ giao dịch từng đơn hàng.

**Chi phí hợp lý là chi phí để đạt yêu cầu nghiệp vụ trong suốt vòng đời**, không phải mức giá thấp nhất của một thành phần.

### 1.1. Các câu hỏi cần trả lời trước khi so sánh

- Hệ thống phục vụ giao dịch, tìm kiếm, phân tích hay kết hợp nhiều mục đích?
- Dữ liệu hiện tại và tốc độ tăng trưởng dự kiến là bao nhiêu?
- Mức sẵn sàng, RPO, RTO, độ trễ và thông lượng cần đạt là gì?
- Có yêu cầu về vị trí lưu trữ, mã hóa, kiểm toán hoặc thời hạn lưu dữ liệu không?
- Giải pháp cần kết nối với ứng dụng, BI, ETL/ELT và các dịch vụ nào?
- Ai sẽ vận hành, trong giờ hành chính hay 24/7?
- Đội ngũ đã có kinh nghiệm với SQL, NoSQL, cloud, backup và tối ưu hiệu năng chưa?
- Khi cần chuyển sang giải pháp khác, dữ liệu và ứng dụng có thể rời đi với chi phí nào?

Không thể lập TCO đáng tin cậy nếu chưa biết quy mô, workload và mức dịch vụ cần đạt. Hãy ghi rõ giả định, khoảng ước lượng và điều chưa chắc chắn thay vì tạo một con số có vẻ chính xác nhưng thiếu cơ sở.

## 2. Tổng chi phí sở hữu (TCO)

TCO cộng các khoản chi phí cần thiết để đưa giải pháp vào sử dụng và duy trì nó trong khoảng thời gian đã chọn.

Một mô hình khái quát:

```text
TCO = Chi phí ban đầu
    + Chi phí vận hành định kỳ
    + Chi phí mở rộng và thay đổi
    + Chi phí rủi ro/sự cố dự kiến
    + Chi phí chuyển đổi hoặc kết thúc
```

Khi so sánh nhiều giải pháp, hãy dùng cùng khoảng thời gian, đơn vị tiền tệ, phạm vi hệ thống và giả định tải. Thường nên lập mô hình 3 hoặc 5 năm, sau đó chạy thêm kịch bản thấp/cơ sở/cao để thấy chi phí nhạy với yếu tố nào.

### 2.1. Chi phí ban đầu

Có thể gồm:

- Phân tích yêu cầu và thiết kế kiến trúc.
- Proof of Concept (PoC), thử nghiệm hiệu năng và bảo mật.
- Mua license hoặc cam kết dịch vụ ban đầu.
- Máy chủ, storage, network và môi trường triển khai.
- Thiết lập cluster, replication, backup, monitoring và alert.
- Xây dựng schema, index, phân quyền và quy trình migration.
- Chuyển dữ liệu từ hệ thống cũ.
- Sửa ứng dụng, driver, ORM, ETL và dashboard.
- Đào tạo đội ngũ và viết runbook.

Chi phí ban đầu không chỉ là hóa đơn mua phần mềm. Thời gian của kỹ sư, DBA, tester, kiến trúc sư và người dùng nghiệp vụ cũng là nguồn lực có giá trị.

### 2.2. Chi phí vận hành định kỳ

- License/subscription và phí hỗ trợ.
- Compute: CPU, RAM, node, instance hoặc capacity.
- Storage dữ liệu, index, log, temporary space và snapshot.
- Network, truyền dữ liệu liên vùng và egress.
- Backup, WAL/archive, retention và restore testing.
- Monitoring, logging, tracing và cảnh báo.
- Bản vá, nâng cấp, bảo trì và kiểm thử tương thích.
- Nhân lực vận hành, trực sự cố và hỗ trợ người dùng.
- Chi phí bảo mật, audit, quản lý secret và chứng chỉ.

### 2.3. Chi phí thay đổi và mở rộng

Workload hiếm khi giữ nguyên. Khi số người dùng, dữ liệu hoặc truy vấn tăng, có thể cần:

- Tăng CPU/RAM hoặc dung lượng storage.
- Thêm read replica, shard hoặc node.
- Tăng throughput, IOPS hoặc network bandwidth.
- Tái thiết kế index, partition và schema.
- Chuyển dữ liệu sang tier lưu trữ khác.
- Mở rộng pipeline ingest, transform và BI.
- Tăng mức backup, retention, HA hoặc DR.
- Tuyển thêm người hoặc thuê hỗ trợ chuyên môn.

Một giải pháp có chi phí thấp ở quy mô nhỏ nhưng tăng rất nhanh khi mở rộng có thể không phù hợp với dự báo 3–5 năm.

### 2.4. Chi phí kết thúc và chuyển đổi

Khi đổi nhà cung cấp hoặc ngừng hệ thống, vẫn có thể phát sinh:

- Export dữ liệu, schema, metadata và quyền.
- Chuyển dữ liệu qua network hoặc dịch vụ trung gian.
- Viết lại truy vấn, stored procedure, trigger và pipeline.
- Chuyển ứng dụng sang driver/API khác.
- Chạy song song hai hệ thống để đối chiếu.
- Kiểm tra dữ liệu, cutover và kế hoạch rollback.
- Lưu trữ bản sao theo yêu cầu pháp lý.
- Xóa dữ liệu an toàn và xác nhận việc xóa.

Đây là **exit cost**. Cần xem khả năng xuất dữ liệu ở định dạng mở, API, giới hạn export và mức độ phụ thuộc vào tính năng riêng của vendor ngay từ lúc lựa chọn.

## 3. CAPEX và OPEX

Hai nhóm chi phí thường được dùng trong lập kế hoạch ngân sách:

- **CAPEX (Capital Expenditure):** chi phí đầu tư tài sản hoặc hạ tầng có giá trị sử dụng qua nhiều kỳ, tùy chính sách kế toán.
- **OPEX (Operating Expenditure):** chi phí vận hành thường xuyên như subscription, dịch vụ cloud, hỗ trợ và nhân lực vận hành.

Ví dụ khái quát:

| Khoản mục | Có thể được xem là CAPEX | Có thể được xem là OPEX |
| --- | --- | --- |
| Hạ tầng | Mua máy chủ, thiết bị lưu trữ | Thuê compute/storage theo tháng |
| Phần mềm | License mua theo mô hình đầu tư | Subscription theo người dùng/capacity |
| Triển khai | Dự án cài đặt ban đầu đủ điều kiện vốn hóa theo chính sách | Dịch vụ tư vấn/vận hành định kỳ |
| Nhân lực | Một số công việc phát triển/triển khai có thể được vốn hóa tùy quy định | Hỗ trợ, trực vận hành, bảo trì thường xuyên |

Cách phân loại kế toán phụ thuộc quy định của tổ chức và chuẩn mực áp dụng. Người thiết kế giải pháp không nên tự quyết định khoản nào được vốn hóa; cần phối hợp với bộ phận tài chính/kế toán.

Điểm quan trọng về mặt lựa chọn là nhìn cả hai dòng chi phí. Mô hình tự mua máy chủ có thể cần CAPEX lớn và đội vận hành riêng; dịch vụ managed có thể giảm đầu tư ban đầu nhưng tạo OPEX định kỳ và chi phí theo mức sử dụng.

## 4. Những thành phần chi phí thường bị bỏ sót

Giá compute hoặc license thường dễ nhìn thấy trong báo giá. Nhiều khoản khác nằm ở các nhóm ngân sách khác nhau nên dễ bị bỏ qua.

### 4.1. Storage và dữ liệu phụ trợ

Không chỉ dữ liệu nghiệp vụ cần dung lượng. Còn có:

- Index và cấu trúc phụ trợ.
- WAL/transaction log và archive log.
- Temporary files, sort/hash spill.
- Snapshot và bản backup nhiều thế hệ.
- Bản sao read replica hoặc DR.
- Dữ liệu staging, lịch sử và audit.
- Metadata, catalog và kết quả trung gian của warehouse.

Một bảng dữ liệu tăng 1 TB không có nghĩa hệ thống chỉ cần thêm đúng 1 TB storage. Cần tính overhead của index, bản sao, backup, tăng trưởng và headroom để bảo trì.

### 4.2. Network và data transfer

Dịch vụ cloud có thể tính phí truyền dữ liệu ra ngoài, giữa vùng hoặc giữa dịch vụ. Kiến trúc tách ứng dụng và database ở các vùng khác nhau cũng làm tăng latency và có thể tăng chi phí truyền dữ liệu.

Với warehouse, chi phí có thể phát sinh khi ingest dữ liệu từ nhiều nguồn, sao chép dataset sang vùng khác, chạy truy vấn quét lượng dữ liệu lớn hoặc xuất kết quả cho công cụ BI.

### 4.3. Backup, HA và DR

Để đạt RPO/RTO thấp, có thể cần:

- Read replica hoặc standby.
- Lưu WAL/log liên tục.
- Bản backup offsite hoặc immutable.
- Môi trường DR ở vùng khác.
- Kiểm thử failover và restore định kỳ.
- Nhân lực trực và quy trình sự cố.

Replica và backup có mục đích khác nhau. Replica có thể tăng khả năng đọc hoặc sẵn sàng, nhưng có thể sao chép cả thao tác xóa/sửa sai. Vì thế, chi phí replica không thay thế ngân sách backup.

### 4.4. Bảo mật và tuân thủ

- Mã hóa dữ liệu khi lưu và truyền.
- Quản lý khóa, secret và certificate.
- IAM/role, phân quyền và audit.
- Quét lỗ hổng, bản vá và đánh giá cấu hình.
- Lưu log theo yêu cầu.
- Data masking và môi trường kiểm thử.
- Kiểm soát vị trí lưu dữ liệu và quy trình xóa.

Một giải pháp không hỗ trợ yêu cầu bảo mật bắt buộc có thể phát sinh chi phí tùy biến lớn hoặc bị loại khỏi danh sách lựa chọn.

### 4.5. Hiệu năng không đạt yêu cầu cũng là chi phí

Nếu truy vấn chậm, nhóm có thể phải thêm cache, read replica, index, materialized view, denormalization hoặc pipeline tiền xử lý. Nếu giải pháp không phù hợp với workload, chi phí tối ưu và độ phức tạp vận hành có thể tăng liên tục.

Cần đo workload đại diện trước khi cam kết. Một benchmark chỉ dùng SELECT đơn giản không phản ánh hệ thống thực có transaction, join, ghi đồng thời, backup và báo cáo.

## 5. Chi phí theo mô hình triển khai

### 5.1. Tự quản trị (self-managed)

Tổ chức tự cài đặt và vận hành DBMS trên máy chủ vật lý, máy ảo hoặc Kubernetes.

Các khoản cần tính:

- Máy chủ, storage, network và license nếu có.
- Thiết kế HA, backup và DR.
- Hệ điều hành, DBMS, extension và bản vá.
- Monitoring, logging và cảnh báo.
- Năng lực DBA/platform/SRE.
- Trực sự cố, nâng cấp, capacity planning và bảo mật.
- Thời gian xử lý sự cố và chi phí gián đoạn.

Self-managed có thể cho phép kiểm soát sâu và tối ưu theo môi trường riêng. Đổi lại, tổ chức phải tự chịu trách nhiệm cho nhiều công việc mà dịch vụ managed có thể cung cấp.

### 5.2. Dịch vụ managed database

Nhà cung cấp quản lý một phần hoặc phần lớn hạ tầng và tác vụ vận hành. Tùy dịch vụ, gói có thể bao gồm provisioning, patching, backup, monitoring, failover hoặc nâng cấp.

Chi phí có thể gồm:

- Phí instance/capacity và storage.
- Backup retention, snapshot và log archive.
- Read replica, multi-zone hoặc DR.
- I/O, throughput và network egress.
- Phí hỗ trợ hoặc mức SLA cao hơn.
- Chi phí tính năng bổ sung và giới hạn vượt gói.

Managed không có nghĩa là nhà cung cấp chịu mọi trách nhiệm. Khách hàng vẫn thường phải thiết kế schema, query, quyền ứng dụng, dữ liệu, retention, cấu hình backup, kiểm thử restore và quản lý người dùng. Phải đọc rõ shared responsibility model và SLA.

### 5.3. Database trong nền tảng cloud tự phục vụ

Một số dịch vụ cho phép cấp phát compute/storage theo nhu cầu, serverless hoặc tính phí theo mức sử dụng. Mô hình này có thể giảm tài nguyên nhàn rỗi nhưng chi phí khó dự đoán nếu workload biến động, truy vấn quét lớn hoặc ứng dụng tạo tải đột biến.

Cần theo dõi usage, đặt budget/alert, giới hạn concurrency và thử tải với kịch bản cao điểm. Kiểm tra cách tính phí cho storage, backup, compute khi idle, data transfer và các tính năng nâng cao.

### 5.4. So sánh trách nhiệm

| Công việc | Self-managed | Managed database |
| --- | --- | --- |
| Cấp phát hạ tầng | Tổ chức | Nhà cung cấp hỗ trợ theo dịch vụ |
| Cài đặt/bản vá engine | Chủ yếu tổ chức | Thường do nhà cung cấp quản lý một phần |
| Schema và query | Tổ chức | Tổ chức |
| Quyền truy cập ứng dụng | Tổ chức | Tổ chức, có thể dùng IAM tích hợp |
| Backup/restore | Tổ chức thiết kế và vận hành | Dịch vụ có thể hỗ trợ, khách hàng vẫn phải xác minh |
| HA/failover | Tổ chức thiết kế và kiểm thử | Có thể được cung cấp theo cấu hình/gói |
| Tối ưu workload | Tổ chức | Tổ chức, có thể có công cụ hỗ trợ |
| Bảo mật vật lý/hạ tầng | Tổ chức hoặc nhà cung cấp hạ tầng | Chủ yếu nhà cung cấp |
| Bảo mật dữ liệu và quyền nghiệp vụ | Tổ chức | Tổ chức |
| Kế hoạch rời dịch vụ | Tổ chức | Tổ chức |

Không nên suy ra trách nhiệm chỉ từ nhãn “managed”. Hãy xác nhận từng hạng mục trong tài liệu dịch vụ và hợp đồng.

## 6. Chi phí thay đổi theo loại giải pháp database

Các loại database giải quyết workload khác nhau, vì vậy cấu trúc chi phí cũng khác.

| Loại giải pháp | Lợi ích thường tìm kiếm | Nhóm chi phí cần chú ý |
| --- | --- | --- |
| **Relational OLTP** | Constraint, transaction, join và SQL | Compute, storage, index, HA, license/managed fee, tuning |
| **Document database** | Schema linh hoạt, dữ liệu dạng document | Dung lượng document, index, replication, consistency, thiết kế query |
| **Key-value / cache** | Truy cập theo key nhanh, giảm tải hệ thống chính | Memory, eviction, persistence, replication và đồng bộ cache |
| **Wide-column / distributed NoSQL** | Phân tán tải ghi/đọc, scale ngang theo mô hình phù hợp | Node, network, replication factor, compaction, partition design |
| **Graph database** | Truy vấn quan hệ nhiều bước theo đồ thị | Lưu trữ cạnh/nút, memory, index và kỹ năng mô hình hóa graph |
| **Data warehouse / OLAP** | Truy vấn phân tích trên dữ liệu lớn | Compute theo query, scan volume, storage, ingest/transform, BI và governance |

Không thể so sánh chi phí chỉ bằng số GB. Cần đo số thao tác, kích thước truy vấn, tỷ lệ đọc/ghi, độ đồng thời, độ trễ và mức nhất quán.

### 6.1. Relational database

RDBMS phù hợp khi dữ liệu có quan hệ rõ, cần transaction và constraint. Chi phí thường liên quan tới:

- Thiết kế schema, chuẩn hóa và migration.
- Index và tối ưu truy vấn join.
- Backup, replication và HA.
- License/edition hoặc managed service.
- Kỹ năng SQL, transaction, concurrency và tuning.

RDBMS không mặc nhiên đắt hoặc khó mở rộng. Nhiều workload có thể chạy hiệu quả trên một hệ quản trị quan hệ được thiết kế đúng; không nên chuyển sang NoSQL chỉ vì nghe nói “scale tốt hơn” khi chưa đo nút thắt.

### 6.2. Document và key-value database

Document store có thể giảm nhu cầu join khi dữ liệu được truy xuất theo aggregate/document. Nhưng cần đánh giá:

- Dữ liệu lặp do denormalization.
- Kích thước document và chi phí cập nhật.
- Index trên trường lồng nhau.
- Consistency và transaction đa document.
- Khả năng query/report trên nhiều thực thể.
- Chi phí chuyển đổi khi cấu trúc document thay đổi.

Key-value store/cache có thể tăng tốc đọc nhưng thêm một tầng cần đồng bộ, đặt TTL, xử lý cache miss và invalidation. Chi phí vận hành cache cần được tính cùng database gốc.

### 6.3. Distributed NoSQL

Scale ngang có thể đáp ứng tải lớn, nhưng không miễn phí. Cần thiết kế partition key, replication, consistency, quorum, repair, compaction và xử lý hot partition. Một lựa chọn có nhiều node có thể tốn compute/network và đòi hỏi kỹ năng phân tán mà nhóm chưa có.

Đừng chỉ so giá một node. Hãy so toàn bộ cụm cần thiết để đạt throughput, độ bền dữ liệu và khả năng phục hồi đã yêu cầu.

### 6.4. Data warehouse

Warehouse tối ưu truy vấn phân tích, tổng hợp và đọc dữ liệu lớn. Chi phí có thể gắn với:

- Dung lượng lưu trữ và lịch sử.
- Compute hoặc số lượng/độ lớn truy vấn.
- Ingest, orchestration và ELT/ETL.
- Data transformation, catalog và quality checks.
- BI license, người dùng và dashboard.
- Data governance, lineage và quyền truy cập.
- Egress hoặc chia sẻ dữ liệu.

Nếu người dùng chạy truy vấn quét toàn bộ bảng thường xuyên, compute có thể tăng nhanh. Partitioning, clustering, materialized view, incremental model và lịch chạy hợp lý giúp kiểm soát chi phí.

## 7. Chi phí migration và tích hợp

Chuyển từ database này sang database khác hiếm khi chỉ là copy dữ liệu. Có thể phải thay đổi cả ứng dụng, mô hình dữ liệu và quy trình vận hành.

### 7.1. Các phần việc migration

1. Kiểm kê bảng, view, index, constraint, trigger, procedure và extension.
2. Phân tích kiểu dữ liệu, collation, timezone và hành vi NULL.
3. Đánh giá SQL khác biệt giữa hai DBMS.
4. Chuyển schema và dữ liệu.
5. Chuyển ứng dụng, driver, ORM và connection pool.
6. Viết lại truy vấn hoặc pipeline không tương thích.
7. Đồng bộ dữ liệu trong giai đoạn chuyển tiếp.
8. Đối chiếu số lượng, checksum và quy tắc nghiệp vụ.
9. Kiểm thử hiệu năng, concurrency, backup và restore.
10. Cutover, giám sát và giữ kế hoạch rollback.

### 7.2. Những khác biệt dễ tạo chi phí

- Kiểu dữ liệu và cách chuyển đổi.
- Hàm ngày giờ, timezone và định dạng số.
- SQL dialect, pagination và upsert.
- Isolation level và locking semantics.
- Sequence/identity và cách sinh khóa.
- Stored procedure, trigger và extension.
- Collation, case sensitivity và sort order.
- JSON, array, full-text và spatial features.
- Kiểu lỗi, retry và transaction behavior.

Một ứng dụng dùng SQL chuẩn đơn giản có thể chuyển đổi dễ hơn hệ thống phụ thuộc sâu vào tính năng riêng của vendor.

### 7.3. Chiến lược giảm rủi ro migration

- Dùng schema và query có tính di động khi không mất lợi ích quan trọng.
- Tách logic truy cập dữ liệu khỏi business logic.
- Lưu migration dưới dạng script có version.
- Tạo bộ kiểm thử tương thích cho truy vấn quan trọng.
- Chạy thử trên dữ liệu có quy mô gần production.
- Dùng dual-run hoặc replication khi cần, nhưng kiểm soát nguồn ghi.
- Có tiêu chí cutover và rollback rõ ràng.
- Đo thời gian đồng bộ cuối và thời gian ngừng ghi.

### 7.4. Chi phí tích hợp không chỉ nằm ở code

Còn có network, IAM, secret manager, monitoring, audit, backup, data catalog, BI connector, ETL scheduler và quy trình hỗ trợ. Một database dễ kết nối về mặt driver nhưng khó tích hợp với công cụ quản trị, bảo mật hoặc phân tích hiện có vẫn có thể tạo tổng chi phí cao.

## 8. Kỹ năng của đội ngũ là một phần của kiến trúc

Một giải pháp chỉ vận hành tốt khi có người hiểu cách thiết kế, sử dụng và xử lý sự cố. Năng lực cần thiết phụ thuộc workload và mức tự động hóa.

### 8.1. Nhóm kỹ năng nền tảng

| Kỹ năng | Công việc liên quan |
| --- | --- |
| SQL và mô hình quan hệ | Schema, join, constraint, truy vấn và migration |
| Data modeling | Chọn entity, document, key, partition và grain phân tích |
| Transaction/concurrency | Hiểu isolation, lock, deadlock và retry |
| Index và query tuning | Đọc execution plan, chọn index, kiểm soát latency |
| Backup/restore | Thiết kế lịch, PITR, kiểm chứng và diễn tập |
| Security | Role, least privilege, encryption, audit và secret |
| Monitoring/operations | Metrics, logs, alert, capacity và incident response |
| Cloud/platform | Network, IAM, automation, infrastructure as code |
| Data engineering | Ingest, ELT/ETL, data quality, orchestration và lineage |
| Governance | Ownership, retention, classification và access policy |

### 8.2. Vai trò có thể cần

Tùy quy mô, một người có thể đảm nhiệm nhiều vai trò hoặc các vai trò được chia giữa nhiều nhóm:

- **Application developer:** truy vấn, transaction, ORM, xử lý lỗi và migration cùng code.
- **Database administrator (DBA):** schema, backup, restore, tuning, security và capacity.
- **Platform/SRE:** hạ tầng, automation, availability, monitoring và incident response.
- **Data engineer:** pipeline, ingestion, transform và chất lượng dữ liệu.
- **Analytics engineer/BI developer:** mô hình phân tích, metric và semantic layer.
- **Security/compliance:** quyền, mã hóa, audit và yêu cầu lưu trữ.
- **Product/data owner:** xác định mục tiêu dữ liệu, ưu tiên và tiêu chí chấp nhận.

Không phải dự án nào cũng cần tuyển riêng tất cả vai trò. Nhưng phải xác định rõ ai chịu trách nhiệm từng nhiệm vụ và người thay thế khi người chính vắng mặt.

### 8.3. Chi phí học và chuyển giao

Một công nghệ mới tạo chi phí học tập:

- Đọc tài liệu và đào tạo.
- PoC để kiểm chứng giả định.
- Xây dựng runbook và quy chuẩn nội bộ.
- Review code và truy vấn.
- Kèm cặp người mới.
- Hỗ trợ từ chuyên gia hoặc vendor.
- Thời gian giảm năng suất trong giai đoạn đầu.

Nếu giải pháp đòi hỏi kỹ năng hiếm trong tổ chức, cần tính cả thời gian tuyển dụng, thời gian onboarding và rủi ro phụ thuộc một cá nhân.

### 8.4. Bus factor và tri thức vận hành

Nếu chỉ một người biết cách phục hồi database hoặc tối ưu truy vấn, tổ chức có **bus factor** thấp: người đó vắng mặt có thể làm hệ thống khó vận hành.

Giảm rủi ro bằng cách:

- Viết runbook có thể thực thi.
- Lưu cấu hình và migration trong version control.
- Pairing/review giữa các thành viên.
- Luân phiên diễn tập restore và xử lý sự cố.
- Có người thay thế cho nhiệm vụ trọng yếu.
- Ghi lại quyết định kiến trúc và giới hạn đã biết.

## 9. Ma trận phù hợp giữa giải pháp và năng lực đội ngũ

Một giải pháp tốt trên lý thuyết có thể không phù hợp với đội ngũ hiện tại nếu thiếu năng lực vận hành cần thiết.

| Đặc điểm đội ngũ | Giải pháp có thể phù hợp để xem xét | Điều cần kiểm tra |
| --- | --- | --- |
| Mạnh SQL, ít thời gian quản trị hạ tầng | RDBMS managed | SLA, backup/restore, quyền truy cập và giới hạn dịch vụ |
| Có DBA/platform giàu kinh nghiệm | RDBMS self-managed hoặc managed tùy yêu cầu | Tổng giờ vận hành, HA/DR và khả năng trực |
| Có kinh nghiệm hệ phân tán và workload ghi lớn | Distributed NoSQL | Partitioning, consistency, repair, capacity và on-call |
| Có đội data engineering/BI | Data warehouse/OLAP | Ingest, governance, compute cost và chất lượng dữ liệu |
| Nhóm nhỏ, cần ra mắt nhanh | Managed relational hoặc dịch vụ đơn giản | Mức khóa vendor, chi phí tăng trưởng và khả năng export |
| Có nhiều hệ thống cũ phụ thuộc SQL vendor-specific | Giữ nền tảng tương thích trong giai đoạn đầu | Chi phí migration, test và kế hoạch giảm phụ thuộc |

Đây là gợi ý sàng lọc, không phải quy tắc cứng. Workload, dữ liệu và yêu cầu dịch vụ vẫn là tiêu chí chính.

## 10. Mô hình định lượng TCO

Để so sánh có căn cứ, hãy lập bảng chi phí theo từng năm và từng kịch bản.

### 10.1. Cấu trúc bảng tính

| Nhóm | Khoản mục | Năm 0 | Năm 1 | Năm 2 | Năm 3 |
| --- | --- | ---: | ---: | ---: | ---: |
| Ban đầu | PoC, thiết kế, triển khai | ✓ |  |  |  |
| Ban đầu | Migration và kiểm thử | ✓ |  |  |  |
| Hạ tầng | Compute và storage |  | ✓ | ✓ | ✓ |
| Dịch vụ | License/subscription/support |  | ✓ | ✓ | ✓ |
| Vận hành | DBA/platform/on-call |  | ✓ | ✓ | ✓ |
| Bảo vệ dữ liệu | Backup, archive, restore test |  | ✓ | ✓ | ✓ |
| Thay đổi | Scale, nâng cấp, tối ưu |  | ✓ | ✓ | ✓ |
| Kết thúc | Export và chuyển đổi |  |  |  | ✓ |

Ký hiệu ✓ chỉ cho biết khoản mục có thể phát sinh; khi lập bảng thật, điền số tiền, tần suất, giả định tăng trưởng và nguồn báo giá.

### 10.2. Tính chi phí nhân lực

Một ước lượng đơn giản:

```text
Chi phí nhân lực năm
= Tổng giờ công cho nhiệm vụ trong năm
  × Chi phí đầy đủ trên mỗi giờ công
```

Chi phí đầy đủ có thể bao gồm lương, phúc lợi, chi phí tuyển dụng/phân bổ và chi phí quản lý theo phương pháp tài chính của tổ chức. Không chỉ tính giờ thao tác trực tiếp; còn có đào tạo, review, trực, diễn tập, họp sự cố và bảo trì.

### 10.3. Tính chi phí dịch vụ theo mức sử dụng

Với dịch vụ tính phí theo consumption:

```text
Chi phí dịch vụ kỳ
= Compute
  + Storage
  + Backup / snapshot / log
  + I/O hoặc query usage
  + Network / egress
  + Support và tính năng bổ sung
```

Mỗi thành phần có thể dùng đơn vị tính khác nhau. Cần lấy cách đo và bảng giá từ báo giá/hợp đồng của nhà cung cấp tại thời điểm lập kế hoạch. Đừng lấy một con số mẫu trên blog làm chi phí cam kết.

### 10.4. Chi phí sự cố dự kiến

Có thể dùng mô hình kỳ vọng để đưa rủi ro vào phân tích:

```text
Chi phí sự cố kỳ vọng năm
= Tổng theo từng loại sự cố:
  Xác suất xảy ra × Tác động tài chính nếu xảy ra
```

Tác động có thể gồm doanh thu mất, giờ công khắc phục, chi phí hỗ trợ, dữ liệu phải nhập lại và nghĩa vụ khắc phục. Đây là ước lượng rủi ro, không phải dự báo chắc chắn. Không nên cộng trùng khoản chi phí đã được tính ở dòng khác.

### 10.5. Ví dụ so sánh minh họa trong 3 năm

Giả sử hai phương án cùng đáp ứng workload cơ sở. Đơn vị tính là triệu đồng; mọi số chỉ để minh họa cách lập bảng, không phải giá dịch vụ thực tế.

| Khoản mục | Phương án A: tự quản trị | Phương án B: managed |
| --- | ---: | ---: |
| Thiết lập, PoC, migration (một lần) | 180 | 120 |
| Hạ tầng/dịch vụ mỗi năm | 150 | 300 |
| Nhân lực vận hành mỗi năm | 240 | 90 |
| Backup, giám sát, hỗ trợ mỗi năm | 60 | 45 |
| Tổng năm 0 | 180 | 120 |
| Tổng năm 1 | 450 | 435 |
| Tổng năm 2 | 450 | 435 |
| Tổng năm 3 | 450 | 435 |
| **TCO 3 năm** | **1.530** | **1.425** |

Trong ví dụ này, managed có phí dịch vụ cao hơn nhưng giảm giờ công vận hành và chi phí thiết lập. Chênh lệch TCO không lớn; quyết định còn phụ thuộc SLA, quyền kiểm soát, khả năng restore, yêu cầu bảo mật, mức tăng trưởng và exit cost.

Nếu nhóm đã có DBA/platform team với công suất nhàn rỗi, chi phí nhân lực tăng thêm của phương án A có thể thấp hơn giả định. Nếu workload managed tăng mạnh hoặc phí egress cao, phương án B có thể đắt hơn. Vì vậy cần chạy nhiều kịch bản thay vì chọn từ một bảng duy nhất.

### 10.6. Chiết khấu dòng tiền khi cần

Với dự án dài hạn, bộ phận tài chính có thể yêu cầu quy đổi chi phí tương lai về giá trị hiện tại (Net Present Cost). Công thức đơn giản:

```text
Present Cost = Σ [Cost_t / (1 + r)^t]
```

Trong đó `Cost_t` là chi phí ở kỳ `t` và `r` là tỷ lệ chiết khấu do tổ chức quy định. Chỉ sử dụng khi đã thống nhất phương pháp với tài chính; không tự chọn tỷ lệ để làm một phương án trông có lợi hơn.

## 11. Đánh giá kịch bản và độ nhạy chi phí

Một con số TCO duy nhất che giấu nhiều giả định. Hãy thay đổi các yếu tố có ảnh hưởng lớn để biết giải pháp nào nhạy với tăng trưởng.

### 11.1. Ba kịch bản cơ bản

- **Thấp:** tăng trưởng dữ liệu và tải chậm, ít truy vấn đột biến, ít thay đổi schema.
- **Cơ sở:** dự báo trung tâm theo kế hoạch sản phẩm.
- **Cao:** tăng người dùng, dữ liệu hoặc workload nhanh; yêu cầu HA/DR cao hơn; thêm nguồn dữ liệu và dashboard.

So sánh cả TCO và khả năng đáp ứng SLO trong từng kịch bản. Một phương án rẻ ở kịch bản thấp nhưng không đạt RTO hoặc latency ở kịch bản cao có thể không phải lựa chọn an toàn.

### 11.2. Các biến nhạy cảm

- Tốc độ tăng dữ liệu và tỷ lệ index/data.
- Tần suất backup và thời gian retention.
- Số replica, vùng triển khai và replication factor.
- Số query, concurrency và lượng dữ liệu quét.
- Giá compute/storage/network.
- Số giờ vận hành và mức độ tự động hóa.
- Chi phí license theo core, node, user hoặc capacity.
- Chi phí migration và thời gian chạy song song.
- Chi phí hỗ trợ chuyên gia và trực ngoài giờ.

### 11.3. Kịch bản tải cao điểm

Tính theo trung bình tháng có thể bỏ qua đỉnh tải. Nếu cuối tháng có lượng báo cáo lớn hoặc chiến dịch bán hàng tăng đột biến, cần tính capacity và chi phí cho giai đoạn đó. Một số dịch vụ tính phí theo peak capacity hoặc số truy vấn, số khác tính theo tài nguyên giữ sẵn.

Kiểm thử load phải mô phỏng cả thời gian cao điểm, transaction ghi và truy vấn phân tích đồng thời. Chỉ kiểm thử một workload riêng lẻ có thể đánh giá thấp chi phí thực tế.

## 12. Đánh đổi giữa chi phí, hiệu năng, độ sẵn sàng và độ phức tạp

Không thể tối ưu mọi thuộc tính cùng lúc. Một quyết định thường là đánh đổi:

| Tăng cường | Lợi ích | Chi phí/độ phức tạp đi kèm |
| --- | --- | --- |
| Thêm read replica | Tăng khả năng đọc và hỗ trợ HA tùy kiến trúc | Compute, storage, replication lag và giám sát |
| Tăng retention backup | Khôi phục được nhiều mốc lịch sử hơn | Storage, kiểm soát quyền và kiểm thử |
| Multi-region DR | Giảm ảnh hưởng khi một vùng gặp sự cố | Network, đồng bộ, vận hành và kiểm thử failover |
| Index bổ sung | Tăng tốc một số truy vấn | Storage và chi phí ghi/update |
| Denormalization/materialized view | Giảm join hoặc tính toán lặp | Đồng bộ, refresh và xử lý dữ liệu cũ |
| Stronger consistency | Giảm rủi ro đọc trạng thái không mong muốn | Latency, coordination và giới hạn throughput tùy hệ thống |
| Managed service | Giảm một số công việc hạ tầng | Phí dịch vụ, giới hạn cấu hình và phụ thuộc vendor |

Mỗi khoản đầu tư phải gắn với yêu cầu có thể đo: truy vấn cần đạt latency nào, RPO/RTO nào, số người dùng đồng thời bao nhiêu, dữ liệu được phép cũ tới mức nào. Không mua cấu hình cao chỉ vì “có thể cần”.

## 13. Khóa nhà cung cấp và khả năng rời giải pháp

**Vendor lock-in** xảy ra khi việc chuyển khỏi một nhà cung cấp trở nên khó hoặc tốn kém do phụ thuộc vào API, định dạng, tính năng hoặc mô hình tính phí riêng.

Các nguồn phụ thuộc thường gặp:

- SQL dialect và stored procedure riêng.
- Extension hoặc tính năng không có ở DBMS khác.
- API quản lý và IAM độc quyền.
- Định dạng backup/restore riêng.
- Data warehouse dùng hàm, catalog hoặc pipeline đặc thù.
- Chi phí egress lớn và thời gian export dài.
- Công cụ giám sát, backup hoặc migration không có bản thay thế.

Giảm lock-in không có nghĩa phải tránh mọi tính năng riêng. Hãy ghi rõ lợi ích mà tính năng đó mang lại, chi phí rời đi và kế hoạch giảm rủi ro.

### 13.1. Cách kiểm tra portability

- Có thể export dữ liệu theo định dạng được hiểu rộng rãi không?
- Có thể export schema, constraint, role và metadata không?
- Có tài liệu về giới hạn tốc độ export/import không?
- Có thể khôi phục backup vào môi trường ngoài nhà cung cấp không?
- Ứng dụng phụ thuộc bao nhiêu vào API hoặc SQL riêng?
- Có thể chạy integration test trên DBMS thay thế không?
- Chi phí network và thời gian chuyển dữ liệu là bao nhiêu?

### 13.2. Exit plan

Ngay khi ký hợp đồng hoặc triển khai, nên ghi nhận:

- Định dạng và quyền sở hữu dữ liệu.
- Quy trình export và thời gian thực hiện.
- Chi phí egress, snapshot và hỗ trợ migration.
- Cách lấy lại khóa mã hóa.
- Thời hạn giữ dữ liệu sau khi chấm dứt.
- Cách xác nhận dữ liệu đã xóa an toàn.
- Phương án chạy song song và rollback.

Exit plan có thể không bao giờ được dùng, nhưng việc lập trước giúp tránh bị động khi chi phí hoặc điều kiện dịch vụ thay đổi.

## 14. Quy trình lựa chọn dựa trên TCO và năng lực

Một quy trình có thể áp dụng cho dự án mới hoặc thay thế database hiện có:

1. **Xác định workload:** OLTP, OLAP, document, key-value, graph hay hỗn hợp.
2. **Đặt yêu cầu định lượng:** dữ liệu, throughput, latency, concurrency, availability, RPO/RTO.
3. **Lập danh sách ràng buộc:** bảo mật, pháp lý, vị trí dữ liệu, tích hợp và công nghệ hiện có.
4. **Sàng lọc giải pháp:** chỉ giữ lựa chọn đáp ứng các yêu cầu bắt buộc.
5. **Lập TCO cùng phạm vi:** tính ban đầu, định kỳ, mở rộng, rủi ro và exit cost.
6. **Đánh giá kỹ năng:** mapping nhiệm vụ với người chịu trách nhiệm và năng lực hiện có.
7. **Thực hiện PoC:** chạy workload đại diện, migration thử, backup/restore và kiểm thử bảo mật.
8. **Chạy kịch bản chi phí:** thấp/cơ sở/cao và tải cao điểm.
9. **Đánh giá rủi ro:** lock-in, thiếu nhân lực, SLA, downtime và khả năng phục hồi.
10. **Ra quyết định có điều kiện:** ghi rõ lý do chọn, giả định, giới hạn và tiêu chí xem xét lại.

### 14.1. Ma trận chấm điểm

Có thể dùng trọng số để tổ chức thảo luận. Ví dụ:

| Tiêu chí | Trọng số minh họa |
| --- | ---: |
| Phù hợp workload và mô hình dữ liệu | 20% |
| TCO 3–5 năm | 20% |
| Hiệu năng và khả năng mở rộng | 15% |
| Availability, backup và recovery | 15% |
| Bảo mật và tuân thủ | 10% |
| Kỹ năng đội ngũ và vận hành | 10% |
| Tích hợp, portability và exit | 10% |
| **Tổng** | **100%** |

Chấm điểm từng giải pháp trên cùng thang điểm, ví dụ 1–5. Điểm tổng có thể tính:

```text
Weighted score = Σ (Weight_i × Score_i)
```

Trọng số chỉ là ví dụ. Nếu dữ liệu thuộc lĩnh vực chịu yêu cầu phục hồi nghiêm ngặt, backup/recovery có thể cần trọng số cao hơn. Nếu tổ chức có yêu cầu portability mạnh, exit/integration cần được nâng trọng số. Một giải pháp không đạt yêu cầu bắt buộc phải bị loại dù điểm trung bình cao.

## 15. Ví dụ tình huống lựa chọn

Một công ty bán lẻ cần hệ thống đơn hàng và báo cáo doanh thu. Nhóm đang cân nhắc ba thành phần:

- RDBMS cho giao dịch đơn hàng, khách hàng và tồn kho.
- Cache/key-value cho dữ liệu truy cập lặp lại.
- Data warehouse cho phân tích lịch sử và dashboard.

### 15.1. Không ép mọi workload vào một database

OLTP cần transaction và constraint để bảo vệ đơn hàng/tồn kho. Cache có thể giảm tải đọc nhưng dữ liệu cache có thể hết hạn hoặc bị mất; nguồn dữ liệu chuẩn vẫn là hệ thống chính. Warehouse nhận dữ liệu đã được ingest để phục vụ phân tích, tránh để báo cáo nặng làm ảnh hưởng truy vấn giao dịch.

Kiến trúc nhiều thành phần có thể phù hợp, nhưng cần tính chi phí đồng bộ, pipeline, giám sát, phân quyền và kỹ năng cho từng hệ thống.

### 15.2. Tính cả chi phí liên kết

Nếu dùng ba dịch vụ, nhóm cần tính:

- Chi phí RDBMS, replica, backup và DBA.
- Chi phí cache memory, eviction, HA và invalidation.
- Chi phí warehouse compute/storage, ingest và BI.
- Network/data transfer giữa các thành phần.
- Pipeline đồng bộ, retry, dead-letter và đối soát.
- Monitoring, alert, quyền truy cập và on-call cho toàn bộ luồng.
- Chi phí đào tạo và số lượng công nghệ nhóm phải duy trì.

Có thể chọn ít thành phần hơn ở giai đoạn đầu nếu workload chưa cần tách. Tách hệ thống chỉ nên thực hiện khi có lý do đo được về tải, độ trễ, khả năng mở rộng hoặc tính độc lập của workload.

### 15.3. Đánh giá năng lực

Nếu nhóm mạnh SQL nhưng chưa có kinh nghiệm vận hành distributed NoSQL, lựa chọn một RDBMS managed cho OLTP có thể giúp giảm công việc hạ tầng trong giai đoạn đầu. Nếu nhóm có đội data engineering, warehouse có thể được đưa vào theo lộ trình. Nếu chưa có người sở hữu pipeline và data quality, thêm warehouse ngay có thể tạo chi phí vận hành mà chưa mang lại giá trị.

Đây là quyết định theo năng lực và thời điểm, không phải kết luận rằng một công nghệ luôn tốt hơn công nghệ khác.

## 16. Khi nào nên chọn managed, self-managed hoặc trì hoãn mở rộng?

### Chọn managed để xem xét khi:

- Nhóm nhỏ và không muốn tự xây đội quản trị hạ tầng database.
- Cần triển khai nhanh, có dịch vụ hỗ trợ backup/patch/HA.
- Yêu cầu workload phù hợp giới hạn và khả năng cấu hình của dịch vụ.
- Phí dịch vụ thấp hơn tổng chi phí nhân lực và hạ tầng tự quản trị.

Trước khi chọn, xác minh SLA, quyền truy cập, khả năng export, backup/restore, giới hạn phiên bản và phí vượt mức.

### Chọn self-managed để xem xét khi:

- Cần kiểm soát sâu hệ điều hành, extension, cấu hình hoặc topology.
- Có yêu cầu triển khai đặc thù mà managed service không đáp ứng.
- Có đội ngũ đủ năng lực và lịch trực để chịu trách nhiệm.
- TCO toàn vòng đời có lợi sau khi tính nhân lực và DR.

Không chọn self-managed chỉ vì license miễn phí. Hãy tính chi phí con người, nâng cấp và thời gian phản ứng khi sự cố xảy ra.

### Trì hoãn tách thêm database khi:

- Workload hiện tại vẫn đáp ứng SLO trên một nền tảng đơn giản.
- Chưa có số liệu chứng minh nút thắt.
- Pipeline đồng bộ hoặc vận hành nhiều hệ thống sẽ vượt năng lực nhóm.
- Lợi ích scale độc lập chưa bù được chi phí tích hợp.

Có thể thiết kế ranh giới module và data access rõ ràng để sau này tách dễ hơn, trong khi hiện tại duy trì kiến trúc ít thành phần.

## 17. Bài tập thực hành kèm đáp án

### Bài 1 — TCO gồm những gì?

Một báo giá chỉ có phí license và máy chủ. Những nhóm chi phí nào cần bổ sung trước khi quyết định?

**Đáp án:** Triển khai/PoC, migration, nhân lực, backup/restore, HA/DR, storage/log/index, network, monitoring, security, support, mở rộng, sự cố và exit cost.

### Bài 2 — Self-managed miễn phí có phải miễn phí hoàn toàn?

Một DBMS không thu license nhưng cần DBA trực và tự dựng HA. Có thể kết luận TCO bằng 0 không?

**Đáp án:** Không. Cần tính hạ tầng, nhân lực, backup, monitoring, bản vá, trực sự cố, kiểm thử và chi phí downtime dự kiến.

### Bài 3 — RPO thấp làm phát sinh chi phí nào?

Một hệ thống giảm RPO từ 24 giờ xuống vài phút. Những thành phần nào có thể cần tăng cường?

**Đáp án:** Lưu transaction log/WAL liên tục, giám sát độ trễ archive, base backup phù hợp, storage và network, quy trình PITR, automation và restore drill.

### Bài 4 — Phí managed tăng theo tải

Một dịch vụ managed rẻ ở tải thấp nhưng phí compute và query tăng nhanh khi số người dùng tăng. Nên làm gì?

**Đáp án:** Lập kịch bản thấp/cơ sở/cao, đo workload đại diện, dự báo compute/storage/network, đặt budget/alert và so TCO theo cùng khoảng thời gian.

### Bài 5 — Chi phí cache

Thêm cache giúp giảm SELECT tới RDBMS. Vì sao TCO không chỉ cộng giá memory?

**Đáp án:** Cần tính logic cache, TTL, invalidation, đồng bộ, HA, monitoring, dữ liệu stale, xử lý cache miss và kỹ năng vận hành.

### Bài 6 — Warehouse có phải nơi thay OLTP?

Một dashboard quét hàng tỷ dòng làm chậm giao dịch đơn hàng. Có nên chuyển toàn bộ OLTP sang warehouse?

**Đáp án:** Không. Warehouse tối ưu workload phân tích; OLTP cần transaction và cập nhật nghiệp vụ. Nên tách luồng phân tích qua ingest/ELT nếu workload yêu cầu, rồi tính chi phí pipeline.

### Bài 7 — Migration có những phần việc gì?

Chuyển từ DBMS A sang DBMS B ngoài copy bảng còn phải kiểm tra gì?

**Đáp án:** SQL dialect, kiểu dữ liệu, timezone, collation, transaction/isolation, sequence, procedure/trigger, index, driver/ORM, quyền, pipeline, dữ liệu và hiệu năng.

### Bài 8 — Bus factor

Chỉ một DBA biết restore production. Rủi ro và cách giảm là gì?

**Đáp án:** Người đó vắng mặt có thể khiến phục hồi chậm hoặc thất bại. Cần runbook, đào tạo chéo, phân quyền phù hợp và diễn tập có nhiều người tham gia.

### Bài 9 — Tính tổng chi phí đơn giản

Phương án A có chi phí ban đầu 100 triệu và vận hành 20 triệu/tháng trong 3 năm. Bỏ qua chiết khấu và chi phí khác, TCO là bao nhiêu?

**Đáp án:** 100 + 20 × 36 = 820 triệu đồng.

### Bài 10 — So sánh nhân lực và dịch vụ

Phương án A tốn dịch vụ 100 triệu/năm và nhân lực 200 triệu/năm. Phương án B tốn dịch vụ 220 triệu/năm và nhân lực 60 triệu/năm. Chênh lệch chi phí trực tiếp mỗi năm là bao nhiêu?

**Đáp án:** A = 300 triệu; B = 280 triệu. B thấp hơn 20 triệu/năm theo giả định này. Cần kiểm tra các khoản còn thiếu và chất lượng dịch vụ trước khi chọn.

### Bài 11 — Điểm số có thể che giấu yêu cầu bắt buộc không?

Một giải pháp có điểm TCO và hiệu năng cao nhưng không đáp ứng yêu cầu mã hóa bắt buộc. Có nên chọn vì điểm tổng cao không?

**Đáp án:** Không. Điều kiện bắt buộc là tiêu chí loại trừ; điểm tổng không thể bù cho vi phạm yêu cầu nền tảng.

### Bài 12 — Vendor lock-in

Một dịch vụ có export dữ liệu nhưng stored procedure và API quản trị phụ thuộc sâu vào vendor. Exit plan cần tính gì?

**Đáp án:** Viết lại logic, thay API, migration dữ liệu, kiểm thử tương đương, chạy song song, downtime, egress và thời gian chuyển đổi.

### Bài 13 — Managed có chuyển hết trách nhiệm không?

Nhà cung cấp quản lý patch và backup. Ai vẫn phải xác nhận dữ liệu phục hồi đúng và ứng dụng hoạt động?

**Đáp án:** Chủ hệ thống/đội ứng dụng vẫn phải kiểm chứng restore, dữ liệu, quyền, luồng nghiệp vụ và mức dịch vụ; cần xác định rõ shared responsibility trong hợp đồng.

### Bài 14 — Đội ngũ chưa có kỹ năng phân tán

Workload có dấu hiệu cần scale ngang nhưng nhóm chưa từng vận hành distributed NoSQL. Bước tiếp theo hợp lý là gì?

**Đáp án:** Đo workload và nút thắt, chạy PoC có kiểm soát, đánh giá đào tạo/hỗ trợ và so với phương án RDBMS scale-up/managed trước khi cam kết cụm phân tán.

### Bài 15 — Quyết định theo vòng đời

Một giải pháp có TCO 3 năm thấp hơn nhưng cần thay thế sau 18 tháng vì hết khả năng mở rộng. Cần sửa cách đánh giá thế nào?

**Đáp án:** Mô hình ban đầu thiếu chi phí scale/migration/exit và không dùng cùng chân trời thời gian. Cần tính vòng đời dài hơn, kịch bản tăng trưởng và chi phí chuyển đổi.

## 18. Checklist trước khi lựa chọn giải pháp

**Yêu cầu và workload**

- [ ] Đã xác định OLTP, OLAP, document, key-value, graph hoặc workload hỗn hợp.
- [ ] Có số liệu dung lượng, tốc độ tăng trưởng, throughput, concurrency và latency.
- [ ] Có RPO/RTO, availability và yêu cầu phục hồi rõ ràng.
- [ ] Đã ghi các yêu cầu bảo mật, pháp lý và vị trí dữ liệu bắt buộc.

**Chi phí vòng đời**

- [ ] Đã tính chi phí PoC, triển khai và migration.
- [ ] Đã tính license/subscription, compute, storage và network.
- [ ] Đã tính index, log, backup, replica, DR và retention.
- [ ] Đã tính nhân lực, trực, support, đào tạo và monitoring.
- [ ] Đã tính scale, nâng cấp, tối ưu và tăng trưởng dữ liệu.
- [ ] Đã tính rủi ro downtime và chi phí exit.
- [ ] Các phương án dùng cùng thời hạn, đơn vị và giả định.
- [ ] Có kịch bản thấp/cơ sở/cao và phân tích độ nhạy.

**Kỹ năng và trách nhiệm**

- [ ] Có người sở hữu schema, query, migration và data quality.
- [ ] Có người chịu trách nhiệm backup, restore, security và incident.
- [ ] Có năng lực SQL/NoSQL, transaction, index và tuning phù hợp.
- [ ] Có lịch trực và người thay thế cho nhiệm vụ trọng yếu.
- [ ] Có kế hoạch đào tạo, chuyển giao và runbook.
- [ ] Đã xác nhận ranh giới trách nhiệm giữa tổ chức và nhà cung cấp.

**Khả năng triển khai và rời đi**

- [ ] PoC dùng workload gần thực tế.
- [ ] Đã thử backup/restore và migration.
- [ ] Đã xác minh driver, ORM, BI, ETL và công cụ vận hành.
- [ ] Có đánh giá vendor lock-in và định dạng export.
- [ ] Có exit plan, thời gian, chi phí và phương án rollback.
- [ ] Có tiêu chí đo lường để xem xét lại quyết định sau triển khai.

## 19. Tổng kết

Lựa chọn giải pháp database cần nhìn đồng thời vào chi phí vòng đời và năng lực vận hành.

1. **TCO rộng hơn license và hạ tầng.** Phải tính triển khai, migration, compute, storage, network, backup, HA/DR, bảo mật, nhân lực, mở rộng và exit cost.
2. **Self-managed và managed phân bổ trách nhiệm khác nhau.** Managed giảm một số việc hạ tầng nhưng không xóa trách nhiệm dữ liệu, schema, query, quyền và kiểm chứng phục hồi.
3. **Mỗi loại database có cấu trúc chi phí riêng.** RDBMS, document, key-value, distributed NoSQL và warehouse cần được so theo workload thực tế.
4. **Kỹ năng đội ngũ là một phần của kiến trúc.** Cần tính thời gian học, khả năng trực, bus factor, chuyển giao và người chịu trách nhiệm.
5. **Migration và vendor lock-in tạo chi phí dài hạn.** Định dạng export, portability, API và exit plan nên được đánh giá từ đầu.
6. **Quyết định phải dựa trên dữ liệu và kịch bản.** PoC, benchmark, restore test, TCO 3–5 năm và phân tích độ nhạy giúp giảm sai lệch giữa dự báo và thực tế.

Một giải pháp phù hợp là giải pháp đáp ứng workload và yêu cầu dịch vụ với tổng chi phí chấp nhận được, đồng thời có đội ngũ đủ năng lực để vận hành, khôi phục và thay đổi nó theo thời gian.
