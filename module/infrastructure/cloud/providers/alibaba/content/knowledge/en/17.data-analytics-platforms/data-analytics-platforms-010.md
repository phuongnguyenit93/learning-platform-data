# Lineage, chất lượng dữ liệu và phân quyền khai thác trên Alibaba Cloud

## 1. Bối cảnh và mục tiêu bài học

Một doanh nghiệp thương mại điện tử chạy **Spring Boot trên ECS/ACK**; đơn hàng nằm trong **ApsaraDB RDS for MySQL**, sự kiện ứng dụng nằm trong **OSS/SLS**, dữ liệu phân tích được nạp sang **MaxCompute**, tổng hợp doanh thu được cung cấp qua **Hologres** và dashboard **Quick BI**. Khi báo cáo “Doanh thu hôm nay” giảm bất thường, người phụ trách cần trả lời ba câu hỏi:

1. **Lineage — dữ liệu đến từ đâu?** Báo cáo lấy từ bảng nào, qua những phép biến đổi nào, và sẽ ảnh hưởng hệ thống nào nếu sửa một cột nguồn?
2. **Chất lượng — số liệu có đáng tin?** Có thiếu partition, trùng order_id, currency sai, tổng tiền âm, dữ liệu đến trễ hoặc thay đổi schema không?
3. **Quyền khai thác — ai được xem hoặc xuất dữ liệu?** Chuyên viên tài chính được đọc tổng doanh thu, nhưng có nên xem số điện thoại hay địa chỉ khách hàng và tải toàn bộ bảng giao dịch không?

Ba trụ cột này kết hợp thành **quản trị dữ liệu (data governance)**: biết nguồn gốc, xác nhận độ tin cậy và chỉ cho đúng đối tượng sử dụng trong phạm vi cần thiết. Một hệ thống data warehouse chạy nhanh nhưng không có lineage và kiểm tra chất lượng có thể trả lời sai; một kho dữ liệu sạch nhưng phân quyền sai có thể dẫn tới lộ dữ liệu.

Bài **“Lineage, chất lượng dữ liệu và phân quyền khai thác”** thuộc chương **Nền tảng dữ liệu và phân tích**, mô-đun **CLOUD_PROVIDERS_ALIBABA**. Bài sử dụng các dịch vụ như **DataWorks, Data Map, Data Quality, Data Security Guard, MaxCompute, Hologres, Data Lake Formation (DLF), OSS, RDS và Quick BI** để minh họa một hệ thống phân tích vận hành an toàn, mở rộng được và có kiểm soát chi phí.

### 1.1. Sau khi học, bạn có thể

1. Phân biệt **metadata, catalog, table lineage, column lineage, task dependency và business lineage**.
2. Dùng **DataWorks Data Map** để tra nguồn, đích, impact analysis và nhận ra những cạnh lineage không thể suy ra tự động.
3. Thiết kế **hợp đồng dữ liệu (data contract)**, owner, freshness SLO và bộ quy tắc chất lượng cho đơn hàng, sự kiện và tổng hợp.
4. Cấu hình và giải thích workflow **DataWorks Data Quality**: templates, rules, monitors, scheduling, strong/weak policies, blocking và alert.
5. Phân biệt **quyền RAM, quyền DataWorks workspace, quyền MaxCompute object, LabelSecurity, Row Access Policy, quyền Hologres/OSS và quyền xem báo cáo**.
6. Lập kế hoạch bảo vệ dữ liệu nhạy cảm bằng **Data Security Guard**: classification/grading, detection, masking, risk detection và audit.
7. Thiết kế quyền đọc tối thiểu và quy trình request–approve–expire–revoke cho nhà phân tích hoặc một dashboard.
8. Xử lý sự cố chất lượng bằng lineage để khoanh vùng downstream, dừng phát hành dữ liệu sai rồi backfill có đối soát.
9. Thực hành trong sandbox với dữ liệu giả, kiểm thử cảnh báo, quyền truy cập, rollback và cleanup.
10. Lập bảng lựa chọn DataWorks edition, tài nguyên, compute charges và chi phí governance đúng hoàn cảnh.

### 1.2. Phạm vi và giới hạn

- **DataWorks** hỗ trợ phát triển, điều phối, quản lý metadata, chất lượng và quyền tùy phiên bản; **nó không thay thế tài nguyên thực thi/lưu trữ** MaxCompute, Hologres, EMR hoặc OSS.
- Ví dụ SQL dùng **MaxCompute SQL/SQL phổ biến ở mức minh họa**. Với Hologres (PostgreSQL-compatible), RDS MySQL hoặc Spark SQL, cú pháp, kiểu dữ liệu và permission model có thể khác.
- Quyền xem **metadata** không đồng nghĩa quyền **SELECT bảng dữ liệu**, và quyền SELECT không nhất thiết bao gồm **download/export**.
- **Dữ liệu đã được xem/sao chép ra ngoài** không thể được thu hồi bằng cách REVOKE một quyền database.
- Mọi dashboard và query trong bài dùng dữ liệu giả; không dùng đơn hàng, số điện thoại hay AccessKey production để thực hành.
- Chức năng có thể thay đổi theo **region, edition, engine version và entitlement** trong năm 2026; cần kiểm tra Console và tài liệu tại thời điểm triển khai.

## 2. Bốn khái niệm nền tảng: data asset, metadata, lineage, quality

| Khái niệm | Định nghĩa | Ví dụ từ ứng dụng bán hàng |
|---|---|---|
| **Data asset** | Bảng, file, dataset, API, model hoặc báo cáo có giá trị nghiệp vụ | fact_orders_daily |
| **Technical metadata** | Schema, kiểu cột, location, partition, owner, lifecycle, storage size | order_id STRING, dt STRING |
| **Business metadata** | Mô tả, định nghĩa chỉ số, đơn vị, owner/steward, độ nhạy | net_revenue là doanh thu sau hoàn tiền |
| **Operational metadata** | Lịch chạy, task status, updated time, row counts, cost, SLA | ETL hoàn tất lúc 02:15 |
| **Data lineage** | Quan hệ nguồn → phép biến đổi → đầu ra và tác động | RDS.orders → ods_orders → dwd_orders → dws_sales |
| **Data quality** | Tính phù hợp với yêu cầu sử dụng: đầy đủ, hợp lệ, duy nhất, nhất quán, đúng hạn | order_id không trùng, doanh thu >= 0 theo định nghĩa |
| **Data ownership** | Trách nhiệm ra quyết định và xử lý chất lượng/đặc tả | Finance owner của revenue metric |
| **Data access policy** | Quyền cho một principal thực hiện hành động trên asset | finance-analyst SELECT view tổng hợp |
| **Sensitivity classification** | Phân nhóm mức nhạy cảm cho table/column | phone/email = dữ liệu nhạy cảm |
| **Data contract** | Thỏa thuận producer–consumer về schema, semantics, SLO và quy trình thay đổi | order_status enum, freshness < 2 giờ |

**Data asset được đặt tên không có nghĩa đã được quản trị.** Cần có chủ sở hữu, mô tả, lineage, tiêu chí chất lượng, phân loại dữ liệu và cách xin quyền.

### 2.1. Technical lineage khác business lineage

**Technical lineage** mô tả bảng/cột từ task SQL hoặc đồng bộ. **Business lineage** liên kết số liệu dashboard với khái niệm như doanh thu thuần, chiết khấu, số đơn hoàn tất. Một cột tên **amount** có thể là tiền trước giảm giá, sau giảm giá hoặc số đã thanh toán. SQL lineage có thể chỉ ra đường chuyển dữ liệu nhưng không tự định nghĩa ý nghĩa kế toán của cột.

Do đó **business glossary/data dictionary** phải bổ sung định nghĩa metric và stewardship. Một báo cáo có lineage kỹ thuật đầy đủ vẫn có thể sai vì hai phòng ban dùng định nghĩa “đơn hàng thành công” khác nhau.

### 2.2. Data dependency không phải data lineage

Task A được scheduler cấu hình chạy trước task B **không chứng minh** B thực sự đọc dữ liệu A. Ngược lại, B có thể đọc bảng C thông qua script/connection ngoài DataWorks mà scheduler không thấy. **Task dependency** dùng để điều phối; **data lineage** nói về dữ liệu thực đi qua table/column/field. Hai đồ thị có thể bổ sung nhưng không thể thay nhau.

## 3. Kiến trúc tham chiếu từ hệ thống giao dịch đến dashboard

~~~mermaid
flowchart LR
    subgraph SRC["Sources"]
        RDS["RDS MySQL\norders, payments, customers"]
        OSS["OSS / SLS\napplication events"]
    end
    RDS --> INT["DataWorks Data Integration\nbatch/CDC"]
    OSS --> INT
    INT --> ODS["MaxCompute ODS\nraw copies"]
    ODS --> DWD["MaxCompute DWD\ncleaned facts/dimensions"]
    DWD --> DWS["MaxCompute DWS\naggregates"]
    DWS --> HOL["Hologres serving"]
    HOL --> BI["Quick BI reports"]
    DWS --> API["DataService/API\ncontrolled consumers"]

    MAP["DataWorks Data Map\ncatalog/lineage/impact"] -. "metadata + lineage" .-> ODS
    MAP -. "metadata + lineage" .-> DWS
    DQ["DataWorks Data Quality\nrules + monitors"] -. "gates" .-> DWD
    DQ -. "gates" .-> DWS
    SEC["Data Security Guard\nclassification/masking/audit"] -. "inspect" .-> DWD
    ACL["RAM + workspace RBAC +\nMaxCompute/Hologres permissions"] -. "enforce" .-> DWS
    ACL -. "enforce" .-> HOL
~~~

### 3.1. Trách nhiệm từng lớp

| Lớp | Dữ liệu/chức năng | Ai kiểm soát? |
|---|---|---|
| **RDS/OSS** | Nguồn nghiệp vụ, object và event gốc | App owner, DBA, storage owner |
| **DataWorks Data Integration** | Batch/CDC synchronization, schema mapping, lịch nạp | Data engineer, platform |
| **MaxCompute ODS** | Bản sao gần nguồn, partition theo ngày | Data engineering, source steward |
| **MaxCompute DWD** | Dữ liệu đã làm sạch, chuẩn hóa key/currency/status | Domain data owner |
| **MaxCompute DWS/ADS** | Aggregates và data mart có hợp đồng metric | Data product owner |
| **Hologres** | Serving query nhanh/SQL cho BI hoặc ứng dụng | Analytics platform/team |
| **Quick BI** | Dataset/dashboard/role-level consumption | BI owner và người duyệt khai thác |
| **Data Map** | Tìm kiếm, mô tả, lineage, impact | Metadata steward |
| **Data Quality** | Rule checks, alert, block downstream | Producer + data steward |
| **Data Security Guard** | Phát hiện dữ liệu nhạy cảm, masking, risk audit | Security/data governance |
| **MaxCompute/OSS/Hologres ACL** | Quyền đọc/ghi/export thật | Resource owner/security admin |

### 3.2. Tách data plane với control plane

- **Data plane:** nơi xử lý và lưu dữ liệu (MaxCompute, Hologres, OSS, RDS, EMR).
- **Control plane:** DataWorks lập lịch/ghi metadata, Data Map tạo đồ thị lineage, Data Quality điều phối checks, Security Guard hỗ trợ kiểm soát dữ liệu.
- **Enforcement plane:** các quyền **RAM/MaxCompute ACL/LabelSecurity/Row Policy/Hologres GRANT/OSS policy** và cơ chế mask/row filter thực thi tại nguồn hoặc lớp serving phù hợp.

DataWorks có thể hiển thị nút **Request Permissions**; phê duyệt phải thực sự cấp quyền ở **engine/data asset** tương ứng. Gán vai trò Developer trong DataWorks không đồng nghĩa tài khoản đã có SELECT bất kỳ bảng production nào.

### 3.3. Không mặc định toàn bộ pipeline đều hiển thị lineage

Lúc thiết kế, phải lập **coverage matrix**. Ví dụ Data Map có thể suy lineage từ DataWorks scheduling, Data Integration và một số SQL jobs, nhưng **SQL chạy ad hoc ngoài scheduler, mã UDF phức tạp, ứng dụng Java tự ghi dữ liệu hoặc tool ngoài Alibaba Cloud** có thể không được tự nhận diện. Khi không có quan hệ lineage cần thiết, phải bổ sung metadata/contract hoặc tích hợp lineage theo phương án được sản phẩm hỗ trợ; không vẽ cạnh giả để đánh lừa impact analysis.

## 4. DataWorks trong hệ sinh thái analytics: công cụ nào làm gì?

| Dịch vụ | Bản chất | Trong bài này |
|---|---|---|
| **DataWorks Data Map** | Enterprise data catalog, metadata, table/column lineage, impact | Khám phá nguồn và downstream |
| **DataWorks Data Quality (DQC)** | Rule engine để kiểm tra và chặn/alert dữ liệu sai | Tin cậy dữ liệu đầu ra |
| **DataWorks Data Security Guard** | Data discovery, classification, masking, audit, risk | Phát hiện và quản trị dữ liệu nhạy cảm |
| **DataWorks Data Asset Governance** | Quản trị asset, vấn đề tài nguyên/quality/security và health scores | Báo cáo sức khỏe, action items, tối ưu |
| **DataWorks Approval/Security Center** | Luồng yêu cầu và xét duyệt một số quyền | Request–approve cho data access |
| **MaxCompute** | Data warehouse/compute engine phân tán | SQL analytics, bảng ODS/DWD/DWS và object ACL |
| **Hologres** | Real-time analytics/serving trên engine riêng | BI serving và quyền PostgreSQL-style |
| **DLF + OSS** | Lake metadata/catalog và object storage | Govern tables trên data lake |
| **EMR / Spark / Flink** | Compute/stream processing | ETL/streaming sources và metadata theo điều kiện |
| **Quick BI** | BI và visual analytics | Người tiêu dùng cuối, data permission bổ sung |
| **RAM / ActionTrail / SLS** | Cloud identity/audit/logging | IAM, event log, incident evidence |

### 4.1. DataWorks edition quyết định gì?

Theo bảng chức năng năm 2026, DataWorks có **Basic, Standard, Professional, Enterprise**:

- **Data Map metadata search và catalog** có ở các edition, nhưng **table/column lineage** cần **Standard trở lên**.
- **Data albums** thuộc **Professional trở lên**.
- **Data Quality** có các rule template/monitor cơ bản; **dynamic threshold, custom quality rule templates, quality reports** là tính năng **Enterprise**.
- **Data Security Guard** có yêu cầu tối thiểu **Standard**; những kỹ thuật masking/risk và entitlements phụ thuộc edition và nguồn.
- **Data Asset Governance** đầy đủ yêu cầu **Enterprise**, có giới hạn vùng và tính năng riêng.
- Một số **custom webhook** cho chất lượng chỉ dành cho **Enterprise**.
- Dù edition đã mua, resource groups, scheduled instances, quality rule runs và MaxCompute/OSS storage/compute có thể **được tính phí riêng**.

Đừng lập kế hoạch “dùng Basic nhưng mở Data Map lineage, dynamic quality threshold và enterprise audit như nhau”. Trước khi tạo dự án, kiểm tra **Edition Features, region availability, quota và Billing** trong account.

## 5. Data Map: dữ liệu phải tìm được trước khi quản trị

Data Map là **data catalog** trong DataWorks. Các chức năng cốt lõi gồm **metadata acquisition**, tìm kiếm assets, xem thông tin table, tagging/category, **table/column lineage**, impact analysis và quyền truy cập metadata theo phạm vi.

### 5.1. Metadata acquisition

| Nguồn | Phương thức thường gặp | Điều kiện/giới hạn |
|---|---|---|
| **MaxCompute** | Built-in metadata collection | Có project/region/quyền và DataWorks workspace liên kết |
| **DLF catalog** | Built-in collection | DLF metadata/cấu hình lake đúng |
| **Hologres, EMR Hive, RDS MySQL, PostgreSQL** | Custom metadata collection theo nguồn | Connector, credentials, resource group và network |
| **StarRocks, AnalyticDB, Lindorm, Tablestore** | Collection qua tích hợp được hỗ trợ | Coverage metadata khác nhau theo engine |
| **OSS raw files** | Theo DLF/external tables hoặc metadata tự quản | File trong bucket không tự thành table có column lineage |
| **Custom Python/Java ETL** | Cần kiểm tra có parser/lineage integration không | Không phải code nào cũng được suy lineage tự động |

Data Map **có thể nhìn thấy metadata của một table mà không có đủ lineage**; đây là hai tính năng riêng. Thu thập schema thành công chưa đồng nghĩa biết mọi nguồn đầu vào của table.

### 5.2. Metadata nào phải có cho một data product?

| Trường metadata | Ví dụ |
|---|---|
| Asset name | dws_sales_daily |
| Business description | Tổng doanh thu thuần theo ngày, currency VND |
| Owner / steward | Finance Data Product Owner / Data Engineering |
| Source of truth | RDS orders/payments |
| Producer | task aggregate_sales_daily |
| Consumer | Hologres sales_dashboard, finance API |
| Freshness SLO | Hoàn tất chậm nhất 07:00 Asia/Ho_Chi_Minh |
| Data quality policy | completeness, uniqueness, reconciliation |
| Sensitivity | Internal aggregate; raw customer columns Restricted |
| Retention | 36 tháng aggregates; raw data theo chính sách |
| Access method | Published view với SELECT, request approval |
| Lineage status | Verified / Partial / Missing edge |
| Incident contact | Data on-call và owner rõ ràng |

Một quy tắc quản trị hữu ích là **không publish một dataset quan trọng chưa có owner, SLA, mô tả và quyền truy cập hợp lệ**. Tuy nhiên điều đó là **policy doanh nghiệp**, không phải DataWorks tự chặn mọi dataset chưa khai đủ metadata theo mặc định.
## 6. Data lineage từ table đến column và dashboard

### 6.1. Đồ thị lineage của doanh thu

~~~mermaid
flowchart LR
    RDS["RDS.orders\norder_id, amount, status, updated_at"] --> SYNC["Data Integration\nsync_orders"]
    SYNC --> ODS["MaxCompute.ods_orders\n1 bản ghi/sự kiện nguồn"]
    ODS --> CLEAN["SQL clean_orders\nnormalize status/currency"]
    CLEAN --> DWD["MaxCompute.dwd_orders\nfact records"]
    DWD --> AGG["SQL aggregate_sales"]
    AGG --> DWS["MaxCompute.dws_sales_daily\npaid_amount, order_count"]
    DWS --> HOL["Hologres.sales_daily"]
    HOL --> QBI["Quick BI revenue dashboard"]
    RDS2["RDS.refunds\nrefund_amount"] --> SYNC2["Data Integration sync_refunds"]
    SYNC2 --> REF["MaxCompute.dwd_refunds"]
    REF --> AGG
~~~

**Table lineage** chỉ ra bảng nguồn/đích, chẳng hạn **dwd_orders → dws_sales_daily**. **Column lineage** mô tả **dws_sales_daily.net_revenue_vnd** nhận dữ liệu từ **dwd_orders.amount_vnd** và **dwd_refunds.refund_amount_vnd** qua phép trừ/tổng hợp. **Impact analysis** trả lời: nếu đổi kiểu hoặc semantics cột **amount_vnd**, những bảng/API downstream nào có thể bị ảnh hưởng?

### 6.2. Ví dụ column lineage

| Trường đầu ra | Nguồn | Phép biến đổi | Rủi ro thay đổi |
|---|---|---|---|
| dt | orders.paid_at | Chuyển về ngày theo timezone kinh doanh | Lệch ngày khi UTC→Asia/Ho_Chi_Minh |
| order_count | orders.order_id, status | COUNT DISTINCT của đơn đã thanh toán | Trùng sự kiện làm overcount |
| gross_amount_vnd | orders.amount, currency | SUM sau chuẩn hóa đơn vị tiền tệ | Decimal overflow hoặc FX rate |
| refund_amount_vnd | refunds.amount | SUM hoàn tiền hợp lệ cùng kỳ | Hoàn tiền trễ so với ngày gốc |
| net_revenue_vnd | gross, refund | gross_amount - refund_amount | Định nghĩa finance có thể khác |
| customer_phone | customers.phone | Copy hoặc mask theo policy | PII, không nên đi tới báo cáo tổng hợp |

**Không được suy từ tên field rằng dữ liệu có độ nhạy thấp.** Một field đã được rename, hash hoặc join vẫn có thể chứa thông tin xác định cá nhân. Lineage giúp truy nguyên nguồn nhạy cảm; classification/masking và engine permission mới bảo vệ được đường khai thác.

### 6.3. Đọc đúng đồ thị

Khi Data Map hiển thị cạnh lineage, cần xác định:

1. **Loại cạnh:** source-to-target table, field derivation hay task dependency?
2. **Độ mới:** lineage offline có thể cập nhật **T+1**, nên thay đổi vừa deploy có thể chưa phản ánh.
3. **Phạm vi:** lineage có thể chỉ là một phần đường đi, đặc biệt với script tự viết, UDF, API bên ngoài, ad-hoc SQL.
4. **Owner:** ai xác nhận phép biến đổi, ai cập nhật hợp đồng khi đổi column?
5. **Ảnh hưởng:** downstream tables, views, APIs, dashboards nào được ghi nhận; dashboard ngoài DataWorks có xuất hiện tự động không?

Theo tài liệu Data Map năm 2026, lineage thường được suy từ **scheduling jobs và data synchronization**, không bao gồm lineage do **SQL chạy thủ công/ad-hoc**. Một trang tài liệu lưu ý offline lineage cập nhật **T+1**; trang chi tiết của MaxCompute mô tả thu lineage từ operation thực tế nhưng vẫn không bao gồm manual operations. Vì vậy luôn kiểm tra **nguồn lineage, thời điểm cập nhật và môi trường cụ thể**, không hứa real-time lineage cho mọi nguồn.

### 6.4. Tác vụ có sự phụ thuộc nhưng không đóng góp dữ liệu

Ví dụ task **check_source_ready** chạy trước **aggregate_sales** để bảo đảm môi trường đã sẵn sàng. Dependency này không có nghĩa **check_source_ready** là nguồn data cho dws_sales_daily. Ngược lại, một Java job chạy ngoài DataWorks có thể ghi một object OSS được task sau đọc, nhưng Data Map không thấy do thiếu metadata integration. Hãy ghi **untracked edge** trong data contract để lineage không tạo cảm giác phủ hết.

## 7. Xem và kiểm tra lineage trong DataWorks Data Map

### 7.1. Chuẩn bị

1. Đã kích hoạt **DataWorks Standard hoặc cao hơn** cho tính năng lineage.
2. Workspace đã liên kết tài nguyên tính toán **MaxCompute/Hologres/EMR/DLF** theo nhu cầu và có quyền metadata.
3. Cấu hình **metadata acquisition** cho nguồn không được collected mặc định.
4. ETL hoặc sync jobs đã chạy đúng cách và metadata/lineage đã kịp cập nhật.
5. Có data owner, mô tả và quyền tối thiểu cho người xem metadata.

### 7.2. Thao tác theo Console

1. Mở **DataWorks → Data Map** tại region/workspace đúng.
2. Tìm asset bằng tên, schema, project hoặc từ khóa mô tả, ví dụ **dws_sales_daily**.
3. Mở **Table Details → Lineage Information**.
4. Chọn **Table Lineage** để truy từ đầu vào đến các bảng/downstream.
5. Chọn **Column/Field Lineage** để xem nguồn cho **net_revenue_vnd**.
6. Dùng **Impact Analysis**, lọc mức độ sâu/loại object và tải kết quả nếu được cấp quyền.
7. Xác nhận từng cạnh quan trọng bằng SQL/job configuration; ghi những cạnh **Missing/Unverified**.
8. Nếu sắp đổi cột, gửi thông báo tới owner/downstream consumers, đánh giá schema contract và làm rehearsal.
9. Sau deploy, kiểm tra metadata refresh và chạy lại data quality tests liên quan.
10. Ghi change record: cột sửa, hệ thống ảnh hưởng, người duyệt và bằng chứng test.

**Lineage view không phải bằng chứng quyền SELECT.** Data Map có thể hiển thị tên bảng/cột mà user chưa được đọc nội dung; nếu không có quyền truy vấn/preview, dùng workflow **Request Permissions** thay vì yêu cầu DBA xuất file tùy tiện.

### 7.3. Giới hạn theo nguồn và parser

| Tình huống | Rủi ro lineage thiếu | Cách kiểm chứng |
|---|---|---|
| DataWorks SQL tasks + MaxCompute | Có thể phân tích table/column lineage nếu parser hỗ trợ | Chạy task, kiểm tra Data Map sau refresh |
| Data Integration sync MySQL→MaxCompute | Mapping là nguồn chính của lineage | Kiểm tra columns và mapping rules |
| EMR Hive | Thiếu **EMR-HOOK** có thể không hiển thị lineage | Xác minh hook và metadata collector |
| DLF tables | Phụ thuộc DLF metadata và compute engine được liên kết | Kiểm tra DLF, Serverless Spark/Flink/StarRocks integration |
| Python/PyODPS code | Truy vết có thể cần khai báo scheduling parameters | Đối chiếu SQL thực/metadata và docs PyODPS |
| Ad-hoc SQL ở Console riêng | Không được Data Map bắt tự động | Bổ sung documentation/lineage integration |
| UDF biến đổi dữ liệu | Không luôn suy ra logic field-level | Ghi UDF contract và test |
| External SaaS/dashboard | Dữ liệu tiêu thụ không tự hiển thị đầy đủ | Đăng ký consumer và BI ownership |

**Data Map metadata collection** hỗ trợ nhiều nguồn như MySQL, SQL Server, Hologres, Lindorm, AnalyticDB và Tablestore, nhưng **hỗ trợ metadata** không bảo đảm **end-to-end column lineage** cho mọi connector.

### 7.4. Impact analysis trước breaking change

Giả sử bảng **dwd_orders** muốn đổi cột **amount_vnd DECIMAL** thành **amount_cents BIGINT**. Các bước an toàn:

1. Tìm downstream ở Data Map theo **table/field lineage**.
2. Liệt kê query SQL, Hologres materialized view, Quick BI measure và API nếu được quản lý.
3. Phân loại những consumer dùng **SELECT \***, dùng alias, hoặc có schema contract strict.
4. Áp chiến lược **expand–migrate–contract**: thêm cột mới, dual produce, kiểm tra số liệu, migrate downstream, chỉ xóa cột cũ sau thời hạn.
5. Cập nhật business glossary và chất lượng: currency, unit, precision, allowable values.
6. Kiểm thử finance reconciliation và báo cáo trước/sau với cùng ngày dữ liệu.
7. Chỉ deploy sau approval, có rollback plan cho ETL và serving layer.

Một graph thiếu external consumer không cho phép kết luận “không ai bị ảnh hưởng”; cần **consumer registry và owner review**.

## 8. Thiết kế metadata governance và trách nhiệm sở hữu

### 8.1. Data stewardship và RACI

| Tác vụ | Data owner | Data steward | Data engineer | Security admin | Analyst |
|---|---|---|---|---|---|
| Định nghĩa revenue metric | **Accountable** | Consult | Implement | Review nếu sensitive | Consult |
| Mô tả asset và glossary | Approve | **Responsible** | Technical metadata | Review | Read |
| Định nghĩa quality thresholds | Approve | **Responsible** | Implement | Consult | Feedback |
| Xử lý failed quality gate | Decide accept/reject | Triage | Fix/backfill | Consult | Informed |
| Phân loại PII | Accountable | Propose | Tag/source list | **Approve policy** | Informed |
| Cấp quyền SELECT/export | Approve business need | Check purpose | Implement grant | **Review risk** | Request |
| Thu hồi khi nhân sự đổi vai trò | Approve | Validate owner | Revoke engine access | Audit | No action |
| Cập nhật lineage sau migration | Notify consumers | Verify graph | **Implement** | Verify classification | Re-test |

Những vai trò là **RACI đề xuất**, không phải tên các role được Alibaba Cloud tự tạo. Cần mapping sang roles **DataWorks Workspace Administrator/Developer/O&M/Data Governance Administrator/Security Administrator**, RAM policies và quyền engine.

### 8.2. Data product contract tối thiểu

Một data contract có thể lưu trong repo và được mô tả ở Data Map:

~~~yaml
# Ví dụ contract nội bộ, KHÔNG phải schema YAML API DataWorks.
asset: finance.dws_sales_daily
owner: finance-data-owner
steward: data-governance
source_of_truth: rds.orders_and_refunds
grain: one_row_per_business_date_and_currency
primary_keys: [business_date, currency]
freshness:
  due_time_local: "07:00"
  timezone: "Asia/Ho_Chi_Minh"
quality:
  critical:
    - "order_count >= 0"
    - "unique(business_date,currency)"
    - "daily aggregates reconcile with approved source"
  warning:
    - "day_over_day_change <= approved_threshold"
sensitivity: internal_aggregate
consumers:
  - quickbi.finance_revenue
  - api.finance_metrics
version: "1.0"
change_policy: "notify_downstream_and_test_before_breaking_change"
~~~

Trong ví dụ trên, **freshness** và **ngưỡng sai lệch** phải do business owner phê duyệt; không phải ai cũng tự đặt ±10% rồi coi là chuẩn. **Số đơn hôm nay bằng 0** có thể hợp lệ trong ngày nghỉ với một doanh nghiệp, nhưng là sự cố nghiêm trọng với hệ thống thanh toán 24/7.

### 8.3. Metadata quality cũng cần kiểm thử

Các metric quản trị:

- **Owner coverage:** bao nhiêu phần trăm bảng quan trọng có owner?
- **Description coverage:** bao nhiêu trường có giải thích business meaning?
- **Lineage coverage:** bao nhiêu assets có upstream/downstream đã xác minh?
- **Classification coverage:** bao nhiêu bảng/cột sensitive được phân loại?
- **Rule coverage:** bao nhiêu critical tables có chất lượng được monitor?
- **Access review coverage:** tỷ lệ quyền nhạy cảm được rà soát đúng chu kỳ.

Không nhầm **đếm số bảng có rule** với **chất lượng tốt**: một bảng có 50 rules nhưng tất cả đặt ngưỡng quá lỏng vẫn có thể phát hành dữ liệu bẩn.

## 9. Data Quality: sáu chiều và cách xác nhận dữ liệu đáng tin

**DataWorks Data Quality** cho phép định nghĩa rules kiểm tra tables/fields, gắn với scheduling tasks, gửi alert hoặc chặn downstream khi dữ liệu sai theo sức mạnh của rule.

| Chiều chất lượng | Ý nghĩa | Ví dụ kiểm tra |
|---|---|---|
| **Completeness** | Không thiếu dữ liệu phải có | order_id không NULL, partition có đủ đơn |
| **Uniqueness** | Khóa không bị trùng | COUNT(*) = COUNT(DISTINCT order_id) |
| **Validity** | Giá trị thuộc domain/format hợp lệ | status in allowed enum, currency = VND |
| **Accuracy** | Số liệu đúng với chuẩn nghiệp vụ | Total = sum(line items) sau discount theo rule |
| **Consistency** | Các nguồn/tables phù hợp nhau | dws gross = dwd aggregate, refunds reconcile |
| **Timeliness/Freshness** | Dữ liệu đến đúng hạn | dt hôm qua hoàn tất trước 07:00 |
| **Integrity** | References/keys không mồ côi | order_items.order_id phải có order |
| **Distribution/Anomaly** | Thống kê không lệch bất thường | Số order giảm 70% cần alert |

**Một số dimensions mở rộng** như integrity, consistency, freshness được dùng trong ngành data engineering; tên chính thức của rule templates/metrics trong DataWorks có thể khác. Không giả định mọi phép kiểm tra đều là một built-in template: các rule phức tạp có thể cần **custom SQL** hoặc chương trình kiểm thử nghiệp vụ.

### 9.1. Data Quality so với monitoring hạ tầng

- **CloudMonitor/MaxCompute runtime:** job có chạy/CPU có lỗi không?
- **DataWorks Operation Center:** task thành công hay failed, SLA/baseline có bị trễ không?
- **Data Quality:** dữ liệu mà task vừa ghi **có đúng về nội dung hay không**?
- **Business reconciliation:** kết quả có đúng định nghĩa kế toán/thanh toán không?

Một job **Succeeded** vẫn có thể tạo partition rỗng vì source query trả 0 rows. Một Data Quality check **Passed** cũng không chứng minh business correctness nếu không có rule đúng.

### 9.2. Chọn ngưỡng theo tác động nghiệp vụ

| Rule | Ngưỡng gợi ý ban đầu | Sức mạnh |
|---|---|---|
| order_id null count | **= 0** | Strong |
| duplicate business order keys | **= 0** | Strong |
| amount_vnd < 0 với bảng paid-only | **= 0**, nếu finance định nghĩa như vậy | Strong |
| Reference order_item không có parent | **= 0** | Strong |
| Row count yesterday | **> 0** khi chắc chắn ngày đó có giao dịch | Strong hoặc Weak theo lịch |
| DoD revenue change | Cảnh báo khi vượt ngưỡng theo mùa/weekday | Weak |
| Dữ liệu trễ hơn 07:00 local | Alert/block theo cam kết báo cáo | Strong nếu publish trước giờ bắt buộc |
| Null discount_code | Có thể hợp lệ | **Không tạo rule 0 null** |

Ngưỡng ví dụ phải được xem như **policy đề xuất để hiệu chỉnh**, không phải default của DataWorks. Không dùng **strong blocking** cho rule có false positives cao, vì có thể làm toàn bộ downstream ngừng chạy trong thời gian dài.

## 10. SQL kiểm tra chất lượng dữ liệu: minh họa trên MaxCompute

Giả sử bảng **dwd_orders** có các cột **dt STRING, order_id STRING, customer_id STRING, order_status STRING, amount_vnd DECIMAL(18,2), currency STRING**. **dt** có thể là partition column hoặc cột thường tùy schema thật.

### 10.1. Completeness, duplication và validity

~~~sql
-- Ví dụ SELECT read-only, phù hợp nguyên lý MaxCompute SQL.
-- Thay bảng, partition dt và enum bằng schema thực đã được duyệt.
SELECT
  COUNT(*) AS total_rows,
  SUM(CASE WHEN order_id IS NULL OR order_id = '' THEN 1 ELSE 0 END) AS missing_order_ids,
  COUNT(order_id) - COUNT(DISTINCT order_id) AS duplicate_order_count,
  SUM(CASE WHEN amount_vnd < 0 THEN 1 ELSE 0 END) AS negative_amount_count,
  SUM(CASE WHEN currency <> 'VND' OR currency IS NULL THEN 1 ELSE 0 END) AS bad_currency_count,
  SUM(CASE WHEN order_status NOT IN ('PAID','REFUNDED','CANCELLED') OR order_status IS NULL
      THEN 1 ELSE 0 END) AS bad_status_count
FROM dwd_orders
WHERE dt = '20261128';
~~~

**Diễn giải:** Nếu mỗi hàng là **một đơn hàng**, COUNT(order_id) − COUNT(DISTINCT order_id) phản ánh số khóa không NULL bị trùng, còn số order_id NULL được đếm riêng ở missing_order_ids. Nếu dữ liệu ở **event-grain** gồm nhiều status updates hợp lệ cho một order, phép kiểm tra này sẽ báo trùng sai; phải định nghĩa grain trước khi đặt rule. Giá trị amount âm đôi khi là business return/refund hợp lệ; rule chỉ đúng cho bảng/metric có contract rõ ràng.

### 10.2. Độ mới của partition

~~~sql
-- Kiểm tra partition có dữ liệu theo ngày, không đại diện SLA tuyệt đối.
SELECT dt, COUNT(*) AS row_count
FROM dwd_orders
WHERE dt IN ('20261127', '20261128')
GROUP BY dt
ORDER BY dt;
~~~

**COUNT(*) > 0 không chứng minh freshness đến 07:00.** Cần kết hợp **scheduling completion timestamp**, watermark/last source updated_at và thời gian **dữ liệu cuối cùng thực sự được nạp**. Với CDC, freshness tốt hơn khi đo **max source event timestamp so với current time** hoặc replication lag, chứ không chỉ thấy partition có dữ liệu.

### 10.3. Đối soát giữa dữ liệu chi tiết và tổng hợp

~~~sql
-- Ví dụ so sánh tổng số order PAID giữa DWD và DWS.
-- dws_sales_daily đã được tạo và công thức kinh doanh nhất quán.
WITH detailed AS (
  SELECT dt, COUNT(DISTINCT order_id) AS paid_orders
  FROM dwd_orders
  WHERE dt = '20261128' AND order_status = 'PAID'
  GROUP BY dt
),
aggregated AS (
  SELECT dt, SUM(paid_order_count) AS paid_orders
  FROM dws_sales_daily
  WHERE dt = '20261128'
  GROUP BY dt
)
SELECT
  d.dt,
  d.paid_orders AS dwd_paid_orders,
  a.paid_orders AS dws_paid_orders,
  d.paid_orders - a.paid_orders AS mismatch
FROM detailed d
LEFT JOIN aggregated a ON d.dt = a.dt;
~~~

Nếu trả **NULL** cho dws_paid_orders, đó có thể là **thiếu partition**, không nên coi NULL = 0 rồi bỏ qua. Nếu DWS phân nhóm theo ngày **business timezone** nhưng DWD dùng UTC, totals có thể lệch gần nửa đêm; phải thống nhất time/grain/status.

### 10.4. Phát hiện dòng liên kết mồ côi

~~~sql
-- Hạn chế trên một partition lab thay vì quét toàn bộ lịch sử.
SELECT COUNT(*) AS orphan_items
FROM dwd_order_items i
LEFT JOIN dwd_orders o
  ON i.order_id = o.order_id AND i.dt = o.dt
WHERE i.dt = '20261128'
  AND o.order_id IS NULL;
~~~

Đây là một **giả định domain**: order_items và orders cùng dt theo business key. Trong hệ thống thật có thể có **late-arriving dimension/parent**, vì vậy yêu cầu join partition cần xem business contract và watermark. Nếu các bảng rất lớn, join cross-shuffle có thể tốn chi phí đáng kể; dùng sampling/partition pruning hoặc rule engine tối ưu theo engine.

### 10.5. Kết quả SQL không tự thành DataWorks Quality rule

Các câu SQL trên là ví dụ để hiểu logic. Để có **alert hoặc block downstream**, cần cấu hình **Data Quality rule/monitor và trigger** tương ứng trong Console hoặc API được hỗ trợ. Chạy SQL thủ công và nhận 0 dòng lỗi **không tạo ra guardrail tự động**; phải gắn rule vào lịch/data-producing task, lưu run records và cảnh báo.
## 11. DataWorks Data Quality: templates, rules, monitors và blocking

### 11.1. Bốn khối trong hệ thống Data Quality

Theo tài liệu DataWorks 2026, quy trình có bốn khái niệm:

1. **Template:** logic kiểm tra tái sử dụng, như row count, distinct count, null count, range và custom SQL.
2. **Monitoring Rule:** instance cụ thể của template gắn với table/column và ngưỡng.
3. **Monitor:** kế hoạch kiểm tra phạm vi dữ liệu như một partition, gắn rules với data-producing scheduling node.
4. **Rule strength/action:** **Strong/Weak**, fail/block downstream hoặc chỉ alert theo policy.

~~~mermaid
flowchart TD
    NODE["Data Studio job\nbuild DWD partition dt"] --> SUCCESS{"Task write successful?"}
    SUCCESS -->|Không| FAIL["Scheduling failure alert"]
    SUCCESS -->|Có| MON["Data Quality monitor\nscope: dt partition"]
    MON --> R1["Strong: duplicate order_id = 0"]
    MON --> R2["Strong: null order_id = 0"]
    MON --> R3["Weak: row count anomaly"]
    R1 --> VERDICT{"Quality verdict"}
    R2 --> VERDICT
    R3 --> VERDICT
    VERDICT -->|Strong fails| BLOCK["Block dependent publication\nalert owner"]
    VERDICT -->|Pass or weak warning| PASS["Continue DWS / serving"]
~~~

DataWorks có thể **intercept/stop dirty data propagation** theo cơ chế scheduler/rule đã cấu hình. **Không có nghĩa một quality gate fail sẽ tự rollback transaction ghi DWD**: dữ liệu staging có thể đã tồn tại. Nên xây đường **quarantine** hoặc publish từ verified partition sau khi pass.

### 11.2. Quy trình cấu hình trong Console

1. Vào **DataWorks → Data Quality → Rule List** (hoặc giao diện tương ứng phiên bản).
2. Chọn datasource/table đã được metadata acquired, ví dụ **MaxCompute.dwd_orders**.
3. Chọn built-in template **null count, distinct count, row count** hoặc custom SQL.
4. Đặt threshold/logic, **Strong hoặc Weak**, owner và giải thích business semantics.
5. Tạo **Monitor**, chọn data scope như partition **dt = business_date_parameter**, dùng đúng cú pháp scheduling parameter được sản phẩm hỗ trợ.
6. Chọn **Preview** để chứng minh partition thực kiểm tra đúng ngày.
7. Liên kết monitor với **data-producing scheduling node**.
8. Cấu hình alert subscription, channel/recipients và escalation.
9. Chạy thử trên sandbox, đọc **Running Records**, SQL và dữ liệu lỗi.
10. Deploy theo dev→prod workflow, lưu version và quyền người chỉnh sửa.

**Một biến tham số lịch sai có thể kiểm tra nhầm partition và tạo false pass.** Thử cả ngày có dữ liệu, ngày thiếu dữ liệu và ngày có business exception.

### 11.3. Quality Monitoring Node trong Data Studio

Theo tài liệu cập nhật 06/2026, **Quality Monitoring Node** có giới hạn:

- Một node giám sát **một bảng**, nhưng chứa được nhiều rules.
- Với bảng partitioned, phải dùng **partition filter expression**; bảng non-partitioned có thể monitor toàn bảng.
- Datasource/table phải được **bound vào workspace**.
- Tính năng yêu cầu **serverless resource group** theo hướng dẫn.
- Rules được tạo trong Data Studio node có vòng đời riêng; hiển thị trong Data Quality module nhưng không nhất thiết được quản lịch ở nơi khác.
- Redeploy sau khi sửa rules ở node có thể **thay thế** bộ rules cũ.

Chọn rõ **rule ownership**: cấu hình từ Rule List/Monitor hay Data Studio Quality Monitoring Node. Tránh hai nhóm thay rules ở hai nơi mà không biết cơ chế đồng bộ.

### 11.4. Giới hạn và lỗi cấu hình

| Điều kiện | Rủi ro |
|---|---|
| Chưa acquired metadata | Không chọn được table |
| Resource group không tới datasource | Quality SQL không thực thi |
| Virtual/dry-run scheduling node | Không tự trigger quality check |
| Sai partition expression | Check sai business date |
| Strong quá nhạy | Chặn toàn bộ downstream do false positive |
| Không xác minh alert recipient | Dữ liệu lỗi nhưng không ai biết |
| Chưa deploy rules từ dev sang prod | Guardrail chưa hoạt động |
| Nhiều rules quét bảng tỷ dòng | Engine compute bill tăng |
| Thiếu owner | Không ai quyết định cách backfill |

Các nguồn hỗ trợ bao gồm MaxCompute, EMR, Hologres, AnalyticDB và một số RDBMS/Lindorm/StarRocks tùy module. **Hỗ trợ metadata hoặc datasource không đồng nghĩa mọi kiểu monitoring node và rule đều hỗ trợ đầy đủ**: xem compatibility đúng trang tính năng.

## 12. Strong/Weak rule theo hợp đồng chất lượng

### 12.1. Strength phải dựa trên hậu quả thực tế

| Rule | Dataset | Strength gợi ý | Hành động |
|---|---|---|---|
| Duplicate business order key = 0 | dwd_orders (one row/order) | Strong | Block publish |
| order_id NULL count = 0 | dwd_orders | Strong | Quarantine |
| DWD và DWS totals khớp | dws_sales_daily | Strong | Tạm dừng serving |
| Row count giảm 20% vs yesterday | ods_orders | Weak | Alert và điều tra mùa vụ |
| Missing all rows ngày hệ thống nghỉ | dws_sales_daily | Weak/không áp dụng | Đối chiếu holiday calendar |
| Source row count dưới watermark target | ods_orders | Strong nếu contract bắt buộc | Alert/block |
| Dữ liệu chưa sẵn sàng trước 07:00 | finance.daily_revenue | Strong khi có SLA | Hold dashboard/giữ snapshot cũ |
| Discount code NULL trong đơn không giảm giá | dwd_orders | Không tạo null=0 | NULL hợp lệ |

Các ngưỡng **minh họa**, không phải default Alibaba Cloud. **Strong blocking** nên có độ chính xác cao; nếu false positives lớn, hãy điều chỉnh rule/metric đúng, không tùy tiện bật pass-all.

### 12.2. Điều gì xảy ra khi Strong fail?

~~~mermaid
flowchart LR
    SOURCE["Source"] --> RAW["ODS raw"]
    RAW --> TRANS["ETL staging partition"]
    TRANS --> DQ["Data Quality validation"]
    DQ -->|Pass| PUB["Publish validated data"]
    DQ -->|Fail| HOLD["Hold partition / quarantine\nowner investigates"]
    PUB --> BI["Hologres / Quick BI"]
~~~

Luồng publish có thể cần các bước ETL/permissions riêng; **DataWorks không cung cấp atomic transaction chung** xuyên MaxCompute, Hologres và dashboard. Dữ liệu staging chưa đạt có thể đã hiện diện, nên không cấp cho consumer quyền SELECT vào staging.

Khi fail:

1. Kiểm tra rule scope, partition và business date chính xác.
2. Xem bản ghi lỗi đã ẩn PII, truy source logs và watermarks.
3. Dùng lineage để khoanh producer/upstream/downstream.
4. Phân loại lỗi data, lỗi ETL code, lag, thiếu resource hoặc lỗi rule.
5. Sửa ở nguồn hoặc ETL rồi backfill/reprocess theo runbook.
6. Rerun quality checks trên cùng data contract/version.
7. Promote sau owner approval; thông báo dashboard/consumers.
8. Ghi incident và phòng ngừa tái diễn.

### 12.3. Freshness phải đo nhiều điểm

Một báo cáo **D-1 sẵn sàng trước 07:00 Asia/Ho_Chi_Minh** có thể yêu cầu:

- 06:30: source CDC/landing đủ dữ liệu theo cutoff đã định.
- 06:40: transform DWD hoàn tất.
- 06:50: quality gates pass.
- 06:55: DWS/Hologres serving refresh xong.
- 07:00: Quick BI query và API dùng được bản đã xác nhận.

**Partition tồn tại** không đồng nghĩa đủ dữ liệu. Cần **last source event time, ingestion lag và data watermark**; khi event tới trễ sau nửa đêm phải quyết định theo ngày nghiệp vụ, không đổi nghĩa metric tùy ý.

### 12.4. Thống kê bất thường

So với hôm trước có thể báo sai vào ngày lễ/flash sale. Nên so cùng weekday, mùa, campaign và channel. DataWorks **dynamic threshold** thuộc khả năng Enterprise trong feature matrix 2026; ở edition thấp hơn có thể dùng ngưỡng cố định hoặc custom SQL theo thiết kế. Anomaly không luôn là dirty data, thường là Weak rule ban đầu.

## 13. Chất lượng từ ingest đến publish

| Tầng | Rule cần áp dụng | Chủ sở hữu |
|---|---|---|
| **ODS/ingest** | Schema drift, CDC lag, null keys, count source-vs-ODS | Ingestion team |
| **DWD/cleaned facts** | Unique grain, enums, currencies, referential integrity | Domain owner |
| **DWS/aggregates** | Cross-table reconciliation, totals, freshness | Finance analytics |
| **Hologres/BI serving** | Query readiness, dashboard metric parity, stale reads | BI owner |
| **Security** | Không PII ngoài hợp đồng, correct masking/ACL/export | Security |

### 13.1. Grain quyết định uniqueness

Trong ODS dạng event có thể có 3 rows cho cùng một order_id (CREATED, PAID, REFUNDED). Đặt uniqueness(order_id) ở ODS là sai. Sau bước dedupe theo **source transaction version/CDC order**, DWD có thể đạt **one row/order** và kiểm tra uniqueness.

~~~mermaid
flowchart LR
    ODS["ODS status events\nmultiple rows/order"] --> REDUCE["Reduce by order/version"]
    REDUCE --> DWD["DWD one row/order"]
    DWD --> CHECK{"Unique order_id?\nValid amount/status?"}
    CHECK -->|Fail| HOLD["Hold/reconcile"]
    CHECK -->|Pass| DWS["DWS aggregates"]
    DWS --> REC{"Match finance contract?"}
    REC -->|Fail| HOLD
    REC -->|Pass| PUB["Approved serving"]
~~~

**MAX(updated_at)** không đủ nếu hai events có timestamp giống nhau hoặc client clock lệch; ưu tiên event version/sequence và ordering được bảo đảm khi có.

### 13.2. Một dataset sạch vẫn có thể sai

Phép tính **net_revenue = gross − refunds** có thể 0 NULL, 0 duplicate nhưng sai nếu **refund theo ngày gốc hay ngày hoàn** không được thống nhất. Data Quality thực thi công thức; **data steward/finance owner** phải quyết định đúng business semantics và version của metric. Bản thay đổi định nghĩa cần cập nhật lineage, contract, test và thông báo người dùng.

## 14. Phân quyền nhiều lớp: từ IAM đến dashboard

### 14.1. Khung enforcement

~~~mermaid
flowchart TD
    U["RAM user / CloudSSO identity"] --> RAM["RAM cloud API permissions"]
    RAM --> DW["DataWorks Workspace RBAC"]
    DW --> META["Data Map metadata visibility"]
    DW --> APP["Security Center Approval"]
    APP --> ENG["MaxCompute/Hologres/OSS\nData ACL and policies"]
    ENG --> SERV["Views / DataService / Quick BI"]
    SERV --> EXP["Download / export / API access"]
    DSG["Data Security Guard"] -. "classification, mask, risk" .-> ENG
    DSG -. "audit and controls" .-> EXP
~~~

| Lớp | Quyền cần quyết định | Sai lầm |
|---|---|---|
| RAM/CloudSSO | Console/API, AssumeRole | Cấp full access để xem một dashboard |
| DataWorks tenant/workspace | Developer, Analyst, O&M, Deployer, Security Admin | Nghĩ Developer = data SELECT toàn bộ |
| Data Map | Visibility metadata/project/table, preview | Mở preview nhạy cảm cho mọi member |
| MaxCompute | Project CreateInstance, table SELECT, labels, rows | Chỉ GRANT SELECT nhưng quên execution permission |
| Hologres | SQL database/schema/table/view GRANT | Tin MaxCompute ACL áp tự động sang Hologres |
| OSS/DLF | Bucket/prefix/access policy, DLF lake grants | Public bucket do muốn đọc CSV |
| Quick BI | Workspace/dataset/report, row/column access | Share dashboard toàn doanh nghiệp |
| DataService API | API execution, tokens, throttling | Không coi API là một đường truy cập dữ liệu |
| Export | MaxCompute Tunnel/BI download/copy object | Revoke SELECT nhưng file tải về vẫn tồn tại |

### 14.2. Các vai trò DataWorks và quyền engine

DataWorks có **Project Owner, Workspace Administrator, Data Analyst, Developer, O&M Engineer, Deployer, Visitor, Security Administrator, Data Governance Administrator** theo workspace. Vai trò giúp dùng chức năng phù hợp, nhưng **quyền dữ liệu nằm ở engine/data source** và có mapping riêng.

- **Data Analyst** có thể dùng Data Analysis, nhưng cần MaxCompute **Select** cho bảng và quyền thực thi query.
- **Developer** có thể sửa workflow dev, không tự có quyền deploy production nếu không được cấp O&M/deploy path.
- **Workspace Administrator** có quyền rộng, chỉ cấp cho platform owners.
- **Security Administrator** dùng các chức năng Data Security Guard theo scope, không cần có quyền thao tác SQL production ngoài nhiệm vụ.

### 14.3. Metadata visibility không tự bảo vệ nội dung

Data Map hỗ trợ quản **module/project/table visibility**, có thể chọn hiển thị cho tenant members, workspace members hoặc private. Theo tài liệu, metadata có thể mặc định khá rộng cho tenant. Nhưng **ẩn bảng khỏi search không thay đổi engine SELECT**. Bật **Data Preview** cho workspace members có thể làm lộ dữ liệu; khi mở preview cần xét PII và entitlement riêng.

## 15. MaxCompute permissions: ACL, LabelSecurity và Download

### 15.1. Role-based access cho bảng tổng hợp

Trong một MaxCompute project lab, admin đã tạo **finance_reader** role. Lệnh ví dụ:

~~~sql
-- Chỉ chạy bởi MaxCompute project owner/admin trong SANDBOX.
USE analytics_lab;

GRANT Describe, Select
  ON TABLE dws_sales_daily
  TO ROLE finance_reader;

-- Thu hồi quyền không còn cần:
REVOKE Describe, Select
  ON TABLE dws_sales_daily
  FROM ROLE finance_reader;
~~~

Không giả định gán role trong DataWorks tự động chạy GRANT trên MaxCompute. Để query, principal cần ở trong project và **CreateInstance** ở project thực thi; object Select/Describe phải đúng project/schema. Không cấp Admin để sửa lỗi SELECT khi có thể truy nguyên từng quyền.

### 15.2. LabelSecurity cho dữ liệu nhạy cảm

MaxCompute hỗ trợ **Label-based access control**, mặc định **tắt**, với sensitivity/access level **0–9**:

- Cột **customer_phone** có thể được đặt mức nhạy cảm cao (ví dụ level 4).
- User/role **finance_reader** chỉ có access level 1 thì dù có SELECT cũng **không được đọc** cột mức 4, trừ explicit authorization theo policy.
- LabelSecurity hoạt động cùng **ACL/roles**, không thay thế quyền SELECT.

~~~sql
-- Ví dụ lệnh project-wide, chỉ để minh họa trên sandbox.
-- Thực thi phải do owner duyệt vì ảnh hưởng cả project.
SET LabelSecurity=true;
~~~

Sau khi bật cần cấu hình labels cho table/column và user/roles bằng lệnh **SET LABEL** theo tài liệu, rồi **test âm tính** truy vấn các cột nhạy cảm. Không bật trên production trước khi khảo sát chính sách **No-ReadUp, Trusted-User**, ảnh hưởng đến views và tools.

### 15.3. Download là quyền riêng khi control được kích hoạt

~~~sql
-- Chỉ bởi admin được ủy quyền và khi Download control đã bật.
USE analytics_lab;
GRANT Download ON TABLE dws_sales_daily TO ROLE finance_exporter;

-- Revoke khi quyền xuất hết hạn.
REVOKE Download ON TABLE dws_sales_daily FROM ROLE finance_exporter;
~~~

**Download control** có tác dụng trên đường MaxCompute Tunnel tương ứng; không tự vô hiệu các kênh xuất qua ứng dụng/API/BI hoặc việc chụp màn hình. Với báo cáo nhạy cảm, phải kiểm soát tất cả data egress paths và watermark/audit theo chính sách.

### 15.4. Chia sẻ cross-project bằng packages

MaxCompute hỗ trợ **packages** để chia sẻ objects qua projects mà không nhất thiết copy raw data. Cần kiểm tra quyền project/role, ACL hoặc LabelSecurity của package, quyền của consumer và lifecycle/region constraints. Không tạo bản sao customer PII trong nhiều projects chỉ vì ngại quy trình phê duyệt truy cập.
## 16. Row-level access control: chỉ cho xem hàng được phép

### 16.1. Khi nào cần row filters?

Một bảng **dwd_sales_by_store** chứa giao dịch của mọi chi nhánh. Nhân viên vùng miền Nam chỉ được xem các rows có **sales_region='SOUTH'**. Nếu chỉ GRANT SELECT nguyên bảng, người dùng có thể xem cả vùng khác. Giải pháp có thể là:

1. **Row Access Policy** trên MaxCompute table để lọc theo role/user.
2. **View lọc dữ liệu** và chỉ grant SELECT view đó.
3. **Dataset row-level security** của Quick BI hoặc một serving API để hạn chế theo user context.
4. Bảng đã được **de-identify/aggregate** nếu consumer không cần cấp row detail.

Tùy quy mô và ngữ cảnh, chọn giải pháp phù hợp. Policy ở engine có lợi vì thực thi gần dữ liệu; BI filter giúp trải nghiệm dashboard nhưng **không thay engine ACL** cho người cũng có đường SQL.

### 16.2. MaxCompute Row Access Policy

Tài liệu MaxCompute 2026 cung cấp cú pháp **CREATE ROW ACCESS POLICY ... ON ... TO ROLE ... FILTER USING ...**. Ví dụ **minh họa cho bảng sandbox không phải transactional table**:

~~~sql
-- Thao tác quản trị; chỉ chạy trong SANDBOX có kiểm soát.
USE analytics_lab;

CREATE ROW ACCESS POLICY region_south_policy
  ON sales_by_region
  TO ROLE (south_analyst)
  FILTER USING (sales_region = 'SOUTH');
~~~

Sau khi tạo phải:

- Bảo đảm role **south_analyst** đã được cấp SELECT bảng và user là member đúng role.
- Query dưới **principal south_analyst**, xác minh chỉ có rows SOUTH.
- Test principal không có policy phù hợp **không được vô tình nhìn dữ liệu**.
- Test các policies khác trên bảng: nhiều rules **PERMISSIVE/RESTRICTIVE** có logic OR/AND theo tài liệu; một rule mới có thể ảnh hưởng các role trước.
- Xác nhận chi phí: engine có thể **scan nhiều dữ liệu hơn số rows trả về** khi áp filter.
- Đọc giới hạn: Row Access Policy **không áp trên transactional tables, views, materialized views** theo tài liệu; một số external engines như Hologres **không truy cập trực tiếp dữ liệu được bảo vệ bằng MaxCompute row policy**.

**Cảnh báo:** khi thêm Row Access Policy đầu tiên, tài liệu nêu hành vi access của users khác cũng thay đổi; cần thiết kế default policy/allowlist hợp lệ, không áp thẳng lên shared production table. Chỉ admin/table owner mới được sửa policy.

### 16.3. View-level filter và nguồn rò rỉ

Ví dụ một SQL view chỉ hiển thị dữ liệu tổng hợp vùng SOUTH:

~~~sql
-- SQL khái niệm, cần điều chỉnh theo engine.
CREATE VIEW finance_south_aggregate AS
SELECT business_date, sales_region, SUM(net_amount_vnd) AS net_amount_vnd
FROM sales_by_region
WHERE sales_region = 'SOUTH'
GROUP BY business_date, sales_region;
~~~

Nếu user vẫn có **SELECT bảng gốc**, view lọc không có ý nghĩa bảo vệ. Cần revoke raw SELECT, grant đúng view và kiểm tra việc engine định nghĩa **security definer/invoker** thế nào. Với bài toán nhạy cảm, có thể tạo **materialized aggregate đã loại PII** trong project/serving namespace riêng, dễ kiểm soát hơn row policy phức tạp.

## 17. Data Security Guard: nhận diện, phân loại, che dữ liệu và audit

**Data Security Guard** trong DataWorks hỗ trợ **sensitive data discovery, data classification/grading, dynamic/static masking theo tính năng, risk detection, watermark/tracing và audit**. Đây là lớp **bổ sung** cho IAM và engine permissions, không được dùng thay toàn bộ kiểm soát truy cập.

### 17.1. Ba pha của quy trình

~~~mermaid
flowchart LR
    INVENTORY["1. Preparation\ninventory, classify, grading"] --> DETECT["2. Protection\ndetect, mask, risk rules"]
    DETECT --> AUDIT["3. Audit/response\nlogs, traces, incident"]
    AUDIT --> UPDATE["Review classification\nupdate rules and owners"]
    UPDATE --> INVENTORY
~~~

1. **Preparation:** định nghĩa data categories, sensitivity levels và detection rules theo schema/source.
2. **Active protection:** scan metadata/data theo quyền; phát hiện cột nhạy cảm, cấu hình masking và policy, cảnh báo hành vi bất thường.
3. **Post-event audit:** xem data operations, query/export histories, risk events và xử lý sự cố.

### 17.2. Ví dụ classification ở dữ liệu thương mại điện tử

| Cột | Phân loại nội bộ gợi ý | Xử lý |
|---|---|---|
| order_id đã ngẫu nhiên hóa | Internal | Chỉ người phục vụ nghiệp vụ, xét rủi ro re-identification |
| order_total_vnd | Confidential financial | Aggregate khi chia sẻ rộng |
| customer_phone | Restricted PII | Mask, cấp nguyên bản theo approval ngắn hạn |
| email / street_address | Restricted PII | Mask/tokenize hoặc loại khỏi DWS |
| payment_card_token | Restricted/regulated | Không giải mã hoặc lưu PAN nếu không cần |
| product_category | Public/Internal tùy contract | Cho BI đọc theo mục đích |
| customer_id đã hash | Pseudonymous, có thể vẫn sensitive | Không mặc nhiên public vì hash có thể join lại |

**Sensitivity levels là policy doanh nghiệp**, không mặc định tương ứng chính xác với mức 0–9 của MaxCompute LabelSecurity. Cần có bảng mapping giữa business classification và engine labels.

### 17.3. Dynamic masking so với static masking

| Phương thức | Ý nghĩa | Ví dụ |
|---|---|---|
| **Dynamic masking** | Che giá trị trong **kết quả query/preview** theo người dùng hoặc mô-đun được hỗ trợ | 090******8 |
| **Static masking** | Biến đổi dữ liệu rồi lưu thành dataset mới | Thay phone bằng token trước chia sẻ |
| **Hashing** | Tạo dấu vết một chiều nếu thiết kế tốt | HMAC customer ID với secret key |
| **Redaction** | Loại/che toàn bộ hoặc một phần ký tự | customer_phone = NULL cho analyst |
| **Format-preserving encryption** | Mã hóa bảo toàn format theo policy hỗ trợ | Giá trị nhạy cảm có pattern |
| **Rounding/interval** | Giảm độ chính xác số liệu | Tuổi 32 → nhóm 30–39 |
| **Watermark** | Dấu truy vết trong file/data export khi hỗ trợ | Truy xuất nguồn rò rỉ |

**Dynamic masking không nhất thiết che mọi đường**: nếu user có đường MaxCompute SQL trực tiếp, Hologres query, OSS object copy hoặc third-party connector mà masking ở giao diện DataWorks không áp, họ có thể vẫn xem raw. Do đó phải kiểm tra **masking thực thi ở layer nào**, có phiên bản/edition hỗ trợ ra sao và có bypass nào hay không.

Tài liệu Data Security Guard có ghi **một số engine (MaxCompute, EMR, Hologres) hỗ trợ chỉ data detection và dynamic masking** trong phạm vi được nêu; không suy rằng static masking/risk controls đồng nhất ở mọi nguồn.

### 17.4. Quy trình bật rule che số điện thoại

1. Xác nhận DataWorks edition/role và quyền **Data Security Guard** tại đúng region.
2. Trong **Data Security → Sensitive Data Management**, tạo category **Customer PII** hoặc dùng template có sẵn.
3. Định nghĩa detection rule cho column phone/email theo data source và purpose.
4. Chạy discovery/scan trên **workspace/data source lab được duyệt**, kiểm tra false positives và false negatives.
5. Gắn classification/grading; data owner phê duyệt.
6. Cấu hình masking rule theo principal/module/data source được hỗ trợ.
7. Test **allowed principal** và **denied/masked principal** bằng account riêng.
8. Test đường DataWorks preview, SQL engine và dashboard/export theo phạm vi bảo vệ.
9. Ghi security events, policy version và procedure exception có thời hạn.
10. Đặt lịch review khi schema/lineage thay đổi.

Không sử dụng **dữ liệu PII thật** để debug regex trong public notebook/chat. Dùng mẫu giả có định dạng đại diện, rồi thử với data security team trong môi trường kiểm soát.

### 17.5. Lợi ích và giới hạn của watermark/audit

Audit có thể lưu các sự kiện như **IP, user, timestamp, query/data operations và lineage context** theo sản phẩm. Watermark hỗ trợ truy vết khi dữ liệu bị leak nhưng **không phải biện pháp ngăn copy**, và có thể bị mất khi người dùng thay định dạng/tổng hợp lại dữ liệu. Cần phối hợp **least privilege, download controls, DLP/risk detection, hợp đồng sử dụng và incident response**.

## 18. Quy trình xin quyền: Request → Review → Grant → Revoke

### 18.1. Điều kiện để phê duyệt

Người yêu cầu cần nêu:

- **Who:** RAM principal/role, phòng ban, owner.
- **What:** table/view/column, environment, project, region, action (SELECT, DOWNLOAD, API).
- **Why:** mục đích kinh doanh và ticket/contract.
- **How much:** query pattern, time range, data volume và nơi tiêu thụ.
- **How long:** expiry date, thời hạn tối đa của quyền.
- **Security:** mức sensitivity, PII masking, residency và audit.
- **Approval:** data owner, security reviewer nếu cần, ai triển khai grant/revoke.

Không chấp nhận yêu cầu chung chung “cấp FullAccess cho toàn bộ project để làm báo cáo cuối tháng”.

### 18.2. Luồng chuẩn

~~~mermaid
sequenceDiagram
    participant ANALYST as Analyst
    participant MAP as Data Map / Security Center
    participant OWNER as Data owner
    participant SEC as Security
    participant ENG as MaxCompute/Hologres admin
    participant AUD as Audit
    ANALYST->>MAP: Request SELECT aggregate for 30 days
    MAP->>OWNER: Ownership + business justification
    OWNER->>SEC: Escalate if sensitive
    SEC-->>OWNER: Approve with masking/expiry
    OWNER->>ENG: Authorized grant scope
    ENG->>ENG: Apply engine-level permissions
    ENG-->>ANALYST: Least-privilege access
    ENG->>AUD: Record request/grant/expiry
    Note over ENG,AUD: Scheduled access review and revoke
~~~

### 18.3. DataWorks Approval Center

Theo tài liệu 10/2026, **Security Center → Approval Center** có các mục **My Requests**, **To Be Processed**, **Approved by Me**. Người duyệt xem requester, project/table và lịch sử phê duyệt; có thể **Approve hoặc Reject** cùng nhận xét. Một request nhiều bảng có thể tự được tách theo **table owner**.

Sau khi phê duyệt, cần **xác minh engine grant thực tế**: scope SELECT không được biến thành UPDATE/DROP, và Download không được cấp nếu không yêu cầu. Đừng giả định workflow có expiration tự động trong mọi loại grant; nếu API/feature không tự expire, phải có **automation hoặc lịch review/revoke** riêng.

### 18.4. Offboarding và revocation

1. Khi user đổi vai trò, kiểm kê **RAM role membership, DataWorks workspaces, MaxCompute roles/ACL, Hologres roles, Quick BI datasets, API tokens, OSS policies và downloads**.
2. Thu hồi access không còn hợp đồng, test truy cập bị deny.
3. Xem service accounts không còn owner, rotation/revocation theo quy trình.
4. Lưu audit record về thời gian thu hồi và người duyệt.
5. Với dữ liệu đã export trước đó, xử lý theo **retention/data disposal** ở destination; revoke SQL không xóa file người dùng đã tải.

## 19. Hologres, OSS/DLF và Quick BI: nơi cấp quyền phải đúng chỗ

### 19.1. Hologres có permission model riêng

Hologres tương thích PostgreSQL trong nhiều tác vụ SQL/role. Nếu dashboard đọc từ Hologres:

- Tạo **serving schema/view** không chứa PII ngoài mục đích.
- Cấp **USAGE schema + SELECT view** cho BI service role.
- Không cấp quyền bảng raw và không để BI dùng superuser.
- Dùng **Hologres data masking/column policies** khi tính năng và version hỗ trợ.
- Row-level filtering trong MaxCompute không tự chuyển thành cùng policy trong Hologres.
- Test truy cập bằng đúng BI runtime identity, không test bằng admin account.

Ví dụ mẫu quyền PostgreSQL-style, chỉ dành cho môi trường đã tạo schema và role:

~~~sql
-- Hologres/PostgreSQL-compatible, SANDBOX ONLY.
GRANT USAGE ON SCHEMA reporting TO bi_reader;
GRANT SELECT ON reporting.finance_sales_public TO bi_reader;

-- Nếu role không cần nữa:
REVOKE SELECT ON reporting.finance_sales_public FROM bi_reader;
~~~

Đây là ví dụ minh họa; thực thi cần **object owner/grantor** hợp lệ và phải kiểm tra inheritance/default privileges, group roles, version Hologres. Không đoán tên của raw table hoặc user production.

### 19.2. DLF và OSS: quản trị dữ liệu lake

Khi bảng analytics nằm trên **OSS** và metadata ở **Data Lake Formation**, lưu ý:

- **Metadata table/schema** ở DLF không tự cấp quyền đọc **OSS object bytes**.
- Có thể tồn tại cả **RAM OSS policy** và **DLF catalog/lake permissions** theo engine/thiết kế; cần kiểm tra effective policy của Spark/EMR/Flink/Hologres connector.
- Không lưu raw PII ở bucket public hoặc chia sẻ signed URLs vô hạn.
- Object lifecycle/TTL phải theo compliance, backup/replication và data deletion contract.
- Data Map chỉ hiển thị lineage cho các jobs/integrations được parser hỗ trợ; không phải mọi file copy giữa OSS prefixes đều có lineage.
- Audit bao gồm **GetObject/PutObject/ListBucket** và các API query/catalog được hỗ trợ; tránh log nội dung nhạy cảm.

**Security posture của data lake phụ thuộc storage bytes và engine access cùng lúc.** Đặt view lọc trên catalog không bảo vệ nếu một principal có thể đọc thẳng object path qua OSS API.

### 19.3. Quick BI là đường khai thác, không phải source of truth

Một dashboard cần kiểm soát:

1. Ai được mở **workspace/dashboard**?
2. Dataset dùng **credential/service role** nào để query Hologres/MaxCompute?
3. Có **row/column-level access** trong Quick BI hay dataset không?
4. Có thể **download raw data, export XLSX/CSV/PDF, share public link** không?
5. Nếu cache/dataset refresh trễ, người xem có biết **data-as-of timestamp** không?
6. Dashboard định nghĩa net revenue có trùng data contract Finance không?

**Không dùng quyền Quick BI thay cho engine ACL** khi người dùng cũng có SQL/OSS/API path. Ngoài ra, chế độ public link/embedded dashboards cần rà riêng authentication, token expiration, rate limits và PII leakage.

### 19.4. DataService API

Khi công bố một metric qua DataWorks DataService hoặc API:

- Chỉ publish fields đúng hợp đồng (aggregate, không raw phone).
- Tạo identity/API access riêng, authentication, scopes và quotas.
- Đặt query timeout, max limit và rate limiting.
- Theo dõi request logs, service owner, response freshness.
- Không coi API đã đăng ký metadata là đã tự được phân quyền dữ liệu underlying.
## 20. Incident runbook: dashboard doanh thu thấp bất thường

**Tình huống:** lúc 07:15, Finance nhận thấy dashboard doanh thu ngày D-1 giảm 42% so với cùng ngày trong tuần trước. Job DataWorks hiển thị **Succeeded**, nhưng nguồn RDS vẫn hoạt động bình thường.

### 20.1. Đừng sửa dashboard trước khi xác định dữ liệu sai ở đâu

~~~mermaid
flowchart TD
    ALERT["07:15 BI revenue anomaly"] --> TRIAGE["Identify dataset / metric version\nbusiness date and freshness"]
    TRIAGE --> LIN["Data Map upstream lineage\nHologres ← DWS ← DWD ← ODS ← RDS"]
    LIN --> CHECK{"First layer with mismatch?"}
    CHECK -->|ODS| ING["Investigate CDC lag, partition\nsource schema and SQL sync"]
    CHECK -->|DWD| ETL["Investigate dedupe,\njoin and currency mapping"]
    CHECK -->|DWS| AGG["Investigate group by,\nrefund definitions"]
    CHECK -->|Hologres/BI| CACHE["Investigate serving refresh,\nfilter and dashboard cache"]
    ING --> REPAIR["Fix source task / backfill staging"]
    ETL --> REPAIR
    AGG --> REPAIR
    CACHE --> REPAIR
    REPAIR --> DQ["Rerun strong rules +\nsource reconciliation"]
    DQ --> DEC{"Approved to republish?"}
    DEC -->|No| HOLD["Keep last validated snapshot\nwarn consumers"]
    DEC -->|Yes| PUB["Controlled publish +\nrefresh Hologres/BI"]
    PUB --> POST["Incident report and\nupdate contract/rules"]
~~~

### 20.2. Điều tra theo từng bước

1. **Xác nhận số liệu:** dashboard tên gì, business date, currency, filter, phiên bản semantic metric và timestamp của dữ liệu.
2. **Đọc lineage:** tìm dws_sales_daily, dwd_orders, refund source, ODS sync tasks và báo cáo downstream bị ảnh hưởng.
3. **Đối chiếu Data Quality:** xem rules đã chạy chưa, kiểm tra strong/weak status và quality scope có đúng partition không.
4. **So source count:** RDS orders và ODS count theo key/day; nếu CDC lag, kiểm tra watermark và nguồn network.
5. **So DWD count:** số unique orders, invalid status/currency, dedupe logic, missing joins và late-arriving events.
6. **So DWS totals:** gross, refunds, tax, discount, timezone và business definition.
7. **Kiểm tra Hologres:** serving table/view đã refresh chưa, roles/filters có khiến dữ liệu thiếu một số vùng không.
8. **Kiểm tra Quick BI:** cache, dataset sync, applied row filters và quyền người xem.
9. **Quyết định hành động:** nếu chưa xác nhận dữ liệu đúng, **hold** phiên bản mới và thông báo “last verified as of ...”.
10. **Backfill/reconcile:** sửa một nguyên nhân, rerun data/quality gates, publish theo change approval và smoke test dashboard.
11. **Ghi hậu kiểm:** ảnh hưởng, nguyên nhân gốc, độ trễ, thời gian phục hồi, dữ liệu đã xuất trong cửa sổ lỗi, hành động phòng ngừa.

### 20.3. Failure modes phổ biến

| Triệu chứng | Dấu hiệu phân biệt | Cách khắc phục |
|---|---|---|
| Lineage thiếu upstream | Manual SQL/UDF/connector ngoài DataWorks | Bổ sung contract/manual lineage integration |
| Lineage cũ | Offline refresh T+1 hoặc job chưa cập nhật metadata | Xác minh task mới, chờ/sync collector |
| Quality check pass nhưng dữ liệu sai | Rule trên sai partition hoặc threshold quá lỏng | Đổi scope, test âm tính, bổ sung business reconciliation |
| Strong fail nhưng dashboard vẫn cập nhật | Publication không phụ thuộc quality gate | Sửa DAG/serving publish workflow |
| DQ task không trigger | Virtual node, dry-run hoặc monitor chưa gắn producer | Kiểm tra node type và association |
| Data Quality SQL timeout | Resource group/network/engine compute quá tải | Query optimization, capacity, partition pruning |
| Data Map hiển thị bảng nhưng SELECT fail | Metadata visibility khác engine ACL | Request/verify data permission |
| SELECT fail dù GRANT table | Thiếu CreateInstance, LabelSecurity hoặc role membership | Kiểm tra effective privileges |
| Analyst thấy dữ liệu sai vùng | Row filter hoặc BI dataset setting sai | Test với principal thật, sửa policy |
| Dữ liệu PII hiện trên preview | Data Map preview rộng hoặc masking không áp lên path | Thu quyền preview, rà policy và incident |
| Dashboard tải file bị lộ | Export rights/share public link/role quá rộng | Revoke path, audit, xử lý file đã thoát |
| MaxCompute bill tăng sau khi thêm rules | Nhiều full-table scans, rules trùng lặp | Partition filter, hợp nhất checks và cadence |
| DWS trễ dù DWD ổn | Hologres refresh/task scheduler/chứa stale cache | Kiểm tra serving freshness và BI dataset |
| ODS thiếu một ngày | CDC lag, source credentials, vSwitch/network | Sửa ingest, backfill và so transaction watermark |

### 20.4. Lỗi dữ liệu khác lỗi phân quyền

Một analyst thấy tổng doanh thu vùng SOUTH thấp hơn đồng nghiệp có thể không phải do source dữ liệu sai: **MaxCompute Row Policy, Hologres view, Quick BI row filters** có thể loại các vùng khác theo quyền. Báo cáo nên ghi rõ **scope của người dùng** (tenant, region, role), **as-of timestamp**, timezone và định nghĩa metric để tránh nhầm quyền filtering với anomaly.

## 21. Observability và bằng chứng tuân thủ

### 21.1. Dashboard quản trị cần gì?

| Dimension | Chỉ số | Chủ sở hữu |
|---|---|---|
| **Lineage coverage** | % critical assets có upstream/downstream verified | Metadata steward |
| **Owner coverage** | % tables có owner và business description | Governance |
| **Quality coverage** | % critical outputs có rules/monitors active | Data QA |
| **Rule pass rate** | Strong fail count, false positive count, reruns | Data owner |
| **Freshness** | P95 data delay, watermark vs SLO, late arrivals | Ingestion/BI |
| **Reconciliation** | DWD vs DWS totals, RDS vs ODS rows | Domain owner |
| **Security classification** | % sensitive fields identified/classified | Security |
| **Access approvals** | Open requests, expired grants, high-risk exceptions | Security/data owner |
| **Data egress** | Exports, Download grants, OSS GET spikes | Security |
| **Cost** | Quality rule instances, scan bytes, resource group CU | Platform/Finance |

Các metrics có thể phải kết hợp từ **DataWorks Quality Dashboard, Running Records, Data Map, Security Center/Approval Center, ActionTrail/SLS, MaxCompute billing** và dashboard nội bộ. Không giả định một biểu đồ “Governance Score” có sẵn trong tất cả edition.

### 21.2. Chọn SLO cho data product

Ví dụ chính sách cho **finance.daily_revenue**:

- **Freshness:** partition D-1 được xác nhận trước 07:00 giờ Việt Nam ít nhất 99% ngày trong quý (SLO nội bộ).
- **Completeness:** 100% business order IDs cần thiết có trong window đã chốt; backlog late-arrivals được theo dõi.
- **Uniqueness:** 0 duplicate key trong DWD one-row-per-order.
- **Consistency:** sai khác doanh thu nguồn–đích không vượt mức được Finance duyệt.
- **Accessibility:** đúng role finance_reader SELECT được validated view, role không có phép không đọc được.
- **Privacy:** không có PII raw trong DWS/Quick BI dataset; restricted column không bypass mask qua SQL/export.
- **Lineage:** mọi bảng/cột critical có nguồn và owner được xác minh.

**Đây là mục tiêu ví dụ**, không phải SLA do Alibaba Cloud cung cấp cho business report. Những số 99%, 100% và tolerance phải được data owner xác nhận phù hợp với dữ liệu thực.

### 21.3. Audit và quyền riêng tư

Lưu bằng chứng: **who/what/when/why, approval record, effective GRANT/REVOKE, query/export event, masking policy version, access review**. Nhưng bản thân audit logs cũng có **metadata sensitive** (IP, user, table names) và có chi phí retention. Chỉ lưu chi tiết cần thiết theo security policy, không ghi raw customer records trong alert payload.

Khi incident lộ dữ liệu, cần xác định:

1. Người/vai trò, đối tượng và đường access nào đã đọc/export.
2. Có phải Data Map preview, MaxCompute Tunnel, Quick BI download, DataService hoặc OSS object copy?
3. Masking đã áp trên đúng path chưa?
4. Có file nào đã rời vùng kiểm soát; xử lý theo data-loss response và legal retention?
5. Những consumers downstream theo lineage có bản sao dữ liệu nhạy cảm không?
6. Quyền nào cần revoke và workflow/cấu hình nào phải sửa?

## 22. Mô hình chi phí: governance không miễn phí

DataWorks là **lớp phát triển/điều phối và quản trị**, còn SQL thực thi trên **MaxCompute/Hologres/EMR/AnalyticDB** và lưu trữ ở engine/OSS. Cần cộng chi phí cả hai.

### 22.1. Các hạng mục bill

| Hạng mục | Cách tính/nguồn | Cách kiểm soát |
|---|---|---|
| **DataWorks software edition** | Basic/Standard/Professional/Enterprise theo chính sách | Chọn features cần, đừng mua Enterprise chỉ vì tên |
| **Serverless resource groups** | CU-hours hoặc subscription capacity | Giới hạn task concurrency, autoscale hợp lý |
| **Scheduled instances** | Số task instances theo billing policy | Gộp jobs, tránh schedule thừa |
| **Data Quality rule-check instances** | Số lần rule được trigger/hoàn tất, có free quota theo chính sách | Gộp scans, chọn cadence theo data criticality |
| **MaxCompute SQL** | Bytes scanned/compute units/quotas tùy gói | Partition pruning, tránh full scan |
| **Hologres** | Compute/storage và serving workload | Materialized aggregates, efficient indexes |
| **OSS/DLF/EMR** | Storage, requests, jobs và network | Lifecycle/retention, đúng tier |
| **Data Security Guard** | Edition/feature và tài nguyên phụ thuộc | Phân loại/risk scans theo scope |
| **Alerts** | SMS/call/webhook theo edition/quota | Tránh alert storms, dùng email khi phù hợp |
| **Data transfer/egress** | Network cross-region/public hoặc export | Private VPC, ít copies không cần thiết |
| **Quick BI/API** | Product subscription/requests/export theo gói | Giới hạn share/export và refresh |
| **O&M/audit** | Nhân sự, log storage, compliance | RACI, automation và retention |

Tài liệu billing DataWorks tháng 10/2026 nêu Data Quality tính theo **thành công của rule-check instances** vượt quota miễn phí, và SQL của quality rules trên MaxCompute phát sinh **phí engine riêng**. Không giả định phí Data Quality đã bao gồm compute scan.

### 22.2. Công thức tham chiếu

\[
C_{\mathrm{monthly}} =
C_{\mathrm{edition}} + C_{\mathrm{resource\ groups}} +
C_{\mathrm{schedule}} + C_{\mathrm{quality}} +
C_{\mathrm{compute}} + C_{\mathrm{storage}} +
C_{\mathrm{security/monitoring}} + C_{\mathrm{network}}
\]

Công thức là mô hình quản trị, không phải API billing. Cần dùng đơn giá thực theo region/edition/account, billing time và discounts.

### 22.3. Ví dụ ước tính số lần quality rule runs

Giả sử doanh nghiệp có **40 critical tables**, mỗi table gắn **5 rules**, kiểm tra **1 lần/ngày** trong 30 ngày:

\[
40 \times 5 \times 1 \times 30 = 6.000\ \text{rule-check executions/tháng}
\]

Nếu thay thành **24 lần/ngày**, số lượt có thể thành **144.000**. Đây là **bài tập về số lượt chạy**, không phải con số chính xác hóa đơn (thực tế phụ thuộc cách DataWorks định nghĩa billable instance, free quota và run status), chưa cộng SQL compute. Với bảng tỷ dòng, 5 rules đều full scan có thể làm engine bill lớn hơn nhiều so với DataWorks Quality fee.

### 22.4. Tối ưu không làm giảm khả năng bảo vệ

- **Critical financial tables:** kiểm tra đầy đủ/duy nhất/đối soát trước publish, không bỏ strong rules để giảm phí.
- **Noncritical log tables:** sampling hoặc kiểm tra thưa hơn nếu contract cho phép.
- **Partition pruning:** luôn giới hạn ngày/vùng thay vì full history.
- **Rule composition:** gộp nhiều metrics trong một SQL pass khi rule engine/ownership cho phép, vẫn giữ traceability từng check.
- **Change-driven checks:** một số checks chỉ cần khi schema/version thay đổi.
- **Alert dedup:** gom thông báo theo incident, tránh SMS/phone storms.
- **Metadata acquisition:** thiết kế lịch theo freshness cần, không crawl quá nhiều nguồn không sử dụng.
- **Retention:** không nhân bản raw PII sang BI datasets nhiều lần, dùng shared approved views/aggregates.
- **Cost attribution:** tag workspace/project, owner và downstream data product.

**Không giảm chi phí bằng cách bỏ phân quyền, xóa audit cần cho tuân thủ hoặc cho analyst dùng admin account**. Một sự cố lộ dữ liệu có thể lớn hơn nhiều tiền compute tiết kiệm được.

### 22.5. Chọn DataWorks edition theo nhu cầu

| Nhu cầu | Edition nên đánh giá | Điều kiện |
|---|---|---|
| ETL và simple quality check, không cần lineage graph | Basic có thể đủ | Xác minh bảng tính năng/region |
| Data Map table/column lineage và impact | **Standard hoặc cao hơn** | Feature matrix 2026 |
| Data albums và một số quyền/phân loại nâng cao | **Professional trở lên** | Tùy module/tính năng |
| Dynamic quality thresholds, custom quality reports, Data Asset Governance | **Enterprise** | Phí software + resource/engine riêng |
| Data Security Guard | **Standard trở lên** để bắt đầu | Feature cụ thể theo edition và source |
| Kết nối DLF/EMR/Hologres | Theo tích hợp/region và metadata acquisition | Không chỉ dựa vào tên edition |

Trước khi dùng, cần chọn account/region, xem **DataWorks Features by Edition** và **Billing Overview** đang áp dụng, sau đó mới mua/enable modules trong môi trường được phê duyệt.
## 23. Bài thực hành end-to-end: lineage, quality và quyền trên dữ liệu đơn hàng giả

**Mục tiêu:** xây hai datasets MaxCompute lab, tạo một workflow đọc dữ liệu nguồn, đo và chặn dữ liệu bẩn trước khi publish, xem table/column lineage, và chứng minh rằng một analyst được phép đọc aggregate nhưng không được đọc raw PII. Bài thực hành không yêu cầu tự mua dịch vụ; nếu thiếu quyền/quota, thực hiện **thiết kế trên giấy với SQL và expected results**.

### 23.1. Điều kiện, quyền và ngân sách

| Thành phần | Yêu cầu |
|---|---|
| Account | Alibaba Cloud sandbox có owner, budget và quyền được phê duyệt |
| DataWorks | Workspace dev/test; **Standard trở lên** nếu bắt buộc xem lineage |
| Compute | MaxCompute project lab, resource group và network nếu cần |
| Dataset | Chỉ chứa **mã order và số điện thoại giả**; không có PII thật |
| Quality | Data Quality Rule List/Monitor hoặc Quality Monitoring Node đã được cấp |
| Security | Có tài khoản analyst thử nghiệm **không phải admin**, role lab được quản lý |
| Privacy | Nếu Data Security Guard không được cấp, thực hiện phần masking trên giấy |
| Resource limit | Tối đa một số bảng nhỏ, lịch chạy test giới hạn, tránh full scans production |
| Cleanup | Chỉ xóa assets do bài lab tạo và sau khi được owner chấp thuận |

**Không đổi các project policies toàn tổ chức để làm lab**. Những thao tác như bật LabelSecurity, tạo Row Access Policy, sửa metadata visibility, GRANT/REVOKE hoặc tạo public OSS endpoint ảnh hưởng security và phải được thực hiện **chỉ trong project được giao**, có xác minh owner. Không dùng tài khoản root.

### Phần A — Lập data contract và sơ đồ luồng

Giả sử một project **analytics_lab** có bảng **dw_lab_orders_010** (staging), bảng **dw_lab_paid_010** (derived), và báo cáo **lab_daily_paid**. Data contract:

- Grain nguồn: **một row / order** theo giả định.
- Primary business key: **order_id**, không được NULL/trùng.
- Domain: status chỉ nhận **PAID, REFUNDED, CANCELLED**.
- Amount: số tiền **>= 0** trong staging giả định.
- Currency: **VND**.
- Customer phone: dữ liệu **restricted PII**, không được đưa vào published aggregate.
- Quality acceptance: **0 missing key, 0 duplicate non-null key, 0 negative amount, 0 invalid status**.
- Freshness: job lab chỉ chạy bằng tay khi được phép; không có SLA 07:00 như production.

~~~mermaid
flowchart LR
    INPUT["MaxCompute dw_lab_orders_010\n5 rows intentionally dirty"] --> DQ["Data Quality checks"]
    DQ -->|Fail| HOLD["Do not publish"]
    INPUT --> FIX["Repair in approved lab workflow"]
    FIX --> CLEAN["dw_lab_paid_010\nvalidated derived dataset"]
    CLEAN --> MAP["Data Map lineage"]
    CLEAN --> GRANT["Role finance_reader\nSELECT only approved output"]
    GRANT --> TEST["Analyst positive / negative tests"]
~~~

**Đồ thị trên là mục tiêu lab**, không phải auto-generated Data Map graph: để Data Map biết lineage, transformation cần chạy qua **DataWorks scheduling/job và parser được hỗ trợ**.

### Phần B — Tạo bảng staging chứa dữ liệu giả có lỗi

Trong **MaxCompute SQL** ở đúng project lab, project owner đã cấp quyền create table/insert:

~~~sql
-- Chỉ thực thi trong analytics_lab SANDBOX, không dùng prod project.
USE analytics_lab;

CREATE TABLE IF NOT EXISTS dw_lab_orders_010 (
  order_id STRING,
  order_status STRING,
  amount_vnd DECIMAL(18,2),
  currency STRING,
  customer_phone STRING
) LIFECYCLE 7;

-- Chỉ INSERT một lần khi bảng đang rỗng.
INSERT INTO TABLE dw_lab_orders_010
  (order_id, order_status, amount_vnd, currency, customer_phone)
VALUES
  ('LAB-001','PAID',CAST(120000.00 AS DECIMAL(18,2)),'VND','0900000001'),
  ('LAB-002','PAID',CAST(250000.00 AS DECIMAL(18,2)),'VND','0900000002'),
  ('LAB-002','PAID',CAST(250000.00 AS DECIMAL(18,2)),'VND','0900000002'),
  (NULL,'PAID',CAST(-1.00 AS DECIMAL(18,2)),'VND','0900000004'),
  ('LAB-004','INVALID',CAST(99000.00 AS DECIMAL(18,2)),'VND','0900000005');
~~~

Đây là dữ liệu **cố ý sai** để kiểm thử bộ rule. MaxCompute table thường **không tự enforce PRIMARY KEY như RDS**, nên bản ghi trùng vẫn có thể được lưu. **LIFECYCLE 7** ở đây là vòng đời table theo MaxCompute, không phải bảo đảm backup 7 ngày.

Nếu table đã tồn tại với data từ lần thử trước, **không INSERT lại** vì sẽ làm tăng số bản ghi. Hãy dùng một project/table riêng do lab cấp hoặc nhờ owner dọn theo quy trình; không chạy TRUNCATE/DROP trên shared assets.

### Phần C — Chạy SQL kiểm tra độc lập

~~~sql
USE analytics_lab;

SELECT
  COUNT(*) AS total_rows,
  SUM(CASE WHEN order_id IS NULL THEN 1 ELSE 0 END) AS missing_order_id,
  COUNT(order_id) - COUNT(DISTINCT order_id) AS duplicate_non_null_keys,
  SUM(CASE WHEN amount_vnd < 0 THEN 1 ELSE 0 END) AS negative_amount,
  SUM(CASE
        WHEN order_status NOT IN ('PAID','REFUNDED','CANCELLED')
             OR order_status IS NULL THEN 1 ELSE 0 END) AS invalid_status
FROM dw_lab_orders_010;
~~~

Kết quả mong đợi **nếu INSERT đúng một lần**:

| total_rows | missing_order_id | duplicate_non_null_keys | negative_amount | invalid_status |
|---:|---:|---:|---:|---:|
| **5** | **1** | **1** | **1** | **1** |

Các checks trên minh họa **grain one row/order**, không áp dụng nguyên xi cho pipeline **event-grain** trong đó order_id trùng là hợp lệ. Công thức **COUNT(order_id) − COUNT(DISTINCT order_id)** chỉ tính các order_id **không NULL** khi đo duplicates; số khóa NULL được kiểm tra riêng để không đếm lỗi hai lần.

### Phần D — Tạo Data Quality Strong rules

1. DataWorks → **Data Quality → Rule List**, chọn **dw_lab_orders_010**.
2. Tạo Strong rule cho **missing_order_id = 0**.
3. Tạo Strong rule cho **duplicate_non_null_keys = 0**.
4. Tạo Strong rule cho **negative_amount = 0**.
5. Tạo Strong rule cho **invalid_status = 0**.
6. Chọn Monitor/data scope **toàn bảng non-partitioned** trong lab.
7. Gắn monitor với một node DataWorks đang sinh dữ liệu lab (nếu có quyền), hoặc chạy manual rule test theo phương thức được hỗ trợ.
8. Chạy test, xem **Running Records**, xác nhận **4 Strong checks failed** trên 5 rows.
9. Xác minh downstream node được chặn **chỉ khi workflow đã liên kết Strong blocking**; nếu chỉ test manual rule và chưa gắn scheduler thì không khẳng định downstream tự block.
10. Ghi ảnh chụp/kết quả rule checks **không hiển thị phone**.

Nếu chỉ hỗ trợ một rule template riêng lẻ, có thể dùng **custom SQL/metric rule** theo bản DataWorks đang dùng. Đừng tự dùng user project admin để chạy cả job production.

### Phần E — Sửa dữ liệu bằng một transformation có kiểm chứng

Trong thực tế, dữ liệu lỗi phải được sửa **ở source hoặc ETL theo data contract**; riêng lab này có thể tạo derived table chỉ chứa rows hợp lệ, dedupe khi thông tin trùng hoàn toàn:

~~~sql
-- Đọc dữ liệu giả và tạo kết quả lab riêng; không ghi đè nguồn.
USE analytics_lab;

CREATE TABLE IF NOT EXISTS dw_lab_paid_010 LIFECYCLE 7 AS
SELECT
  order_id,
  MAX(amount_vnd) AS amount_vnd,
  'VND' AS currency
FROM dw_lab_orders_010
WHERE order_id IS NOT NULL
  AND order_status = 'PAID'
  AND amount_vnd >= 0
  AND currency = 'VND'
GROUP BY order_id;

SELECT order_id, amount_vnd
FROM dw_lab_paid_010
ORDER BY order_id;
~~~

Kết quả mong đợi: **LAB-001 = 120000**, **LAB-002 = 250000**; rows lỗi bị loại. **Không coi MAX(amount_vnd) là quy tắc deduplication đúng cho production**: một order hợp lệ có thể nhiều line items/tax/discount; đây chỉ là thủ thuật lab khi duplicate rows có nội dung giống nhau.

**Lưu ý:** dùng **DataWorks SQL task được scheduler hỗ trợ** để chạy transformation thì Data Map có khả năng thu lineage; chạy CTAS ad-hoc trực tiếp trong Console **không bảo đảm** lineage. Với bài lab, code mẫu cần được đưa vào một scheduled node đúng sản phẩm nếu mục tiêu bắt buộc kiểm tra lineage.

### Phần F — Xem lineage và đánh giá tác động

1. Đảm bảo DataWorks edition **Standard+** và MaxCompute project đã được metadata collected.
2. Chạy transformation dưới hình thức **DataWorks scheduled task** phù hợp, không chỉ ad-hoc SQL.
3. Chờ metadata/lineage refresh theo tài liệu (offline lineage có thể **T+1**).
4. Trong Data Map, mở **dw_lab_paid_010 → Lineage Information**.
5. Xác minh upstream **dw_lab_orders_010**, column lineage cho **amount_vnd** nếu parser hỗ trợ.
6. Ghi những field/cạnh không hiển thị và đối chiếu source SQL.
7. Dùng **Impact Analysis** để xem nếu xóa/đổi type của amount_vnd sẽ ảnh hưởng derived table nào.
8. Bổ sung document rằng **customer_phone** không được đưa vào output.

Nếu graph không xuất hiện dù job đã chạy, ghi lý do có thể **edition, source support, manual SQL, parser hoặc metadata refresh**. Không vẽ graph giả rồi báo “Data Map PASS”.

### Phần G — Phân quyền theo nguyên tắc ít nhất

1. Tạo (hoặc nhờ project owner tạo) role **lab_finance_reader** có quyền **Describe/Select** chỉ với **dw_lab_paid_010**, không grant raw table.
2. Gán role cho **RAM user lab analyst** theo cú pháp user/role MaxCompute thực tế.
3. Dưới principal analyst, thử **SELECT dw_lab_paid_010**: thành công.
4. Thử **SELECT dw_lab_orders_010**: phải bị từ chối nếu không có quyền từ role khác.
5. Thử **Download** raw data qua MaxCompute Tunnel nếu Download control bật: phải bị từ chối nếu chưa cấp.
6. Kiểm tra bảng derived có **không chứa customer_phone**.
7. Nếu Data Security Guard được cấp, cấu hình classification/masking cột phone giả và thử cả principal masked/unmasked theo scope phù hợp.
8. Lưu permission audit/screenshot redacted; sau đó revoke role lab và xác nhận quyền truy cập không còn.

**Quan trọng:** test deny phải dùng principal thật không thuộc **Admin, Super_Administrator hoặc role SELECT khác**. Nếu một người có nhiều role, hiệu lực quyền có thể tích lũy; test bằng admin không kiểm chứng được least privilege.

### Phần H — Lập báo cáo và cleanup

Bảng kết quả tối thiểu:

| Kiểm tra | Kỳ vọng | Bằng chứng |
|---|---|---|
| Dirty staging | 5 rows, 4 loại lỗi mỗi loại count=1 | SQL kết quả |
| Strong rules | Fail đúng 4 rules | Data Quality Running Records |
| Downstream blocking | Fail khi scheduler đã wired | Task dependency/Quality result |
| Validated output | LAB-001 và LAB-002 | SQL SELECT |
| Table lineage | Raw→derived khi scheduled job được parser hỗ trợ | Data Map graph hoặc ghi hạn chế |
| Column lineage | amount_vnd nguồn→đích | Data Map/SQL mapping |
| Positive access | Analyst SELECT derived thành công | Query result |
| Negative access | Analyst SELECT raw bị deny | Permission error/audit |
| Phone privacy | Không xuất hiện ở derived/dashboard | Table schema/query |
| Chi phí | Rule runs + compute/query + resources | Billing estimate/usage |
| Cleanup | Không có bảng/job/role thử còn quyền | Owner checklist |

Cleanup: dừng scheduled tasks/monitors của lab, xóa **chỉ assets lab sở hữu** sau approval, revoke roles/permissions lab, thu hồi temporary resource group nếu được tạo riêng, kiểm tra OSS objects và logs/exports chứa số điện thoại giả. **Không xóa MaxCompute project/Workspace shared, không tắt Data Security Guard toàn tổ chức, không đổi chính sách LabelSecurity ngoài phạm vi được phép**.

## 24. Bốn tình huống áp dụng thực tế

### 24.1. Công ty A — Chỉnh đơn vị tiền tệ của báo cáo tài chính

**Bối cảnh:** đội Data Engineering muốn đổi **amount_vnd** từ DECIMAL đồng sang BIGINT cents vì một hệ thống ngoài cần định dạng mới.

**Lineage:** Data Map tìm downstream tables/fields Hologres, API và Quick BI có thể bị ảnh hưởng. **Quality:** kiểm tra chuyển đổi unit, rounding, sum reconciliation, schema/null/uniqueness. **Security:** không cấp rộng raw payment fields cho nhóm sửa báo cáo. **Triển khai:** expand–migrate–contract, dual columns, A/B metrics trước khi bỏ cột cũ.

**Kết luận:** một câu ALTER schema có thể ảnh hưởng hàng chục consumers; lineage + owner approval giúp hạn chế breaking change.

### 24.2. Công ty B — CDC đến trễ làm dashboard thiếu đơn

**Bối cảnh:** RDS vẫn nhận orders, nhưng Data Integration lag 90 phút vì network/throughput. MaxCompute DWD đã có partition và DataWorks task thành công.

**Lineage:** tracing từ Hologres DWS xuống ODS sync, xác định ingest lag. **Quality:** kiểm tra source watermark/freshness, không chỉ row count; Strong rule block publication, giữ dữ liệu đã xác minh hôm trước. **Security:** role Finance chỉ đọc published data, không được tự truy raw để sửa. **Runbook:** repair source sync, backfill, reconcile source counts/amounts và rerun DQ.

### 24.3. Công ty C — Nhà phân tích cần dữ liệu theo vùng

**Bối cảnh:** analyst miền Nam chỉ cần báo cáo vùng SOUTH, trong khi fact table chứa mọi vùng, có email/phone.

**Lineage:** kiểm tra field nào từ bảng raw đi tới dataset BI, bảo đảm phone không được thêm vào aggregate. **Quality:** verify số doanh thu miền Nam so với source. **Security:** cấp SELECT view/vùng theo role, Row Access Policy hoặc Quick BI row filters, hạn chế export. **Audit:** ghi approved scope/expiry và test negative cho vùng khác.

### 24.4. Công ty D — Data lake OSS chia sẻ chéo phòng ban

**Bối cảnh:** nhiều CSV trong OSS được đăng ký vào DLF, Spark tính toán, Finance dùng dashboard còn Security kiểm tra tài liệu nhạy cảm.

**Lineage:** cần xác định jobs nào được Data Map theo dõi; copy object thủ công có thể là blind spot. **Quality:** checks schema drift, column types, file freshness, duplicates. **Permission:** phối hợp **DLF table permissions, Spark/EMR identity và OSS object policy**; không dựa chỉ vào Data Map metadata visibility. **Cost:** object request/storage, compute scan, resource group và DQ runs.
## 25. Checklist triển khai governance theo từng giai đoạn

### 25.1. Giai đoạn 1 — Inventory và data ownership

1. Chọn **5–10 data products quan trọng** với Finance, Customer và Operations.
2. Xác định **source of truth**, owner, steward, SLA và consumers.
3. Thu metadata bằng **Data Map**, chuẩn hóa tên, mô tả, business glossary và classification.
4. Lập danh sách **lineage blind spots**: ad-hoc SQL, Java ETL, SaaS dashboards, OSS copy ngoài hệ thống.
5. Xác định data contracts: grain, primary business key, event time, currency, version, schema change.
6. Kiểm tra edition **Standard+** và metadata collection cho những bảng cần lineage.
7. Đặt owner coverage và lineage coverage thành metrics quản trị.

**Kết quả:** catalog được owner duyệt, sơ đồ upstream/downstream có chỗ thiếu được đánh dấu, danh sách consumer chịu tác động khi đổi schema.

### 25.2. Giai đoạn 2 — Chất lượng trước phát hành

1. Mỗi critical output có **3–7 rules thật sự liên quan**, không tạo nhiều rule trùng lặp chỉ để tăng coverage.
2. Phân biệt **event-grain với order-grain**, chọn đúng unique key và freshness watermark.
3. **Strong rules** cho lỗi phá vỡ tính đúng đắn, **Weak** cho anomaly cần điều tra.
4. Gắn Monitor vào đúng **scheduling node/partition scope**.
5. Thử một batch **cố ý dirty** trong sandbox để chứng minh downstream bị block.
6. Thử một batch hợp lệ để không gây false positives.
7. Cấu hình alert owner, escalation, run records, retention và version.
8. Rerun/backfill theo quy trình có thể rollback.

**Kết quả:** quality dashboard, owner đã xác nhận thresholds, evidence về dirty-data injection và downstream blocking.

### 25.3. Giai đoạn 3 — Least privilege và bảo vệ PII

1. Phân loại data theo business sensitivity, mapping tới **MaxCompute LabelSecurity** hoặc source-specific controls.
2. Tách RAM, DataWorks workspace roles và **engine permissions**.
3. Cho analyst dùng **approved aggregate views/datasets** thay vì bảng raw nếu có thể.
4. Chỉ dùng Row Access Policy/LabelSecurity khi engine/table type hỗ trợ và đã test compatibility.
5. Dùng Data Security Guard để tìm sensitive data, **mask đúng đường query** và audit hành vi.
6. Đặt workflow **request–approve–grant–expire/revoke**, review quyền định kỳ.
7. Test cả **allow/deny**, SELECT/Download/API/OSS/BI export.
8. Giới hạn Data Map preview và metadata visibility nếu chứa PII/metadata nhạy cảm.

**Kết quả:** role matrix, effective grants, permission deny tests và security exception có owner/thời hạn.

### 25.4. Vận hành định kỳ

| Nhịp gợi ý | Hoạt động | Bằng chứng |
|---|---|---|
| Mỗi pipeline run | Quality gates, watermark, task/monitor logs | Strong/Weak status, job ID |
| Hằng ngày | Freshness, DWS reconciliation, missing partitions | Data health dashboard |
| Hằng tuần | Lineage/metadata checks cho schema mới | Updated catalog/graph |
| Hằng tháng | Rà quyền mới và bất thường trong download/export | Approval Center, ActionTrail/SLS |
| Hằng quý | Re-certification quyền, DR tabletop, cost optimization | Review signatures và report |
| Trước breaking change | Impact analysis, consumer approvals, contract tests | Change ticket, rollback target |

Đây là **lịch gợi ý của nhóm vận hành**, không phải lịch bắt buộc của DataWorks; nhóm regulated có thể cần kiểm tra thường xuyên hơn.

### 25.5. Tiêu chí nghiệm thu production

- Owner/data contract/sensitivity đã được đăng ký.
- Critical lineage đã được xác minh hoặc có blind spots và phương án kiểm soát.
- Strong quality rules chặn được việc **publish dữ liệu sai**, không chỉ gửi alert.
- Người dùng chỉ được truy cập dữ liệu theo business role; PII không lọt qua BI/API/export.
- Data freshness/SLO được kiểm tra bằng ít nhất một chu kỳ representative.
- Backfill/retry không tạo double counting, dữ liệu được reconciliation.
- Quota/cost cho scheduler, DQ SQL scans và storage được duyệt.
- Runbook, incident owner, audit và lịch review quyền có hiệu lực.

## 26. Câu hỏi tự đánh giá

1. Data lineage khác task dependency ở điểm nào?
2. Technical lineage và business lineage giải quyết các câu hỏi gì khác nhau?
3. Vì sao đổi tên một field chứa PII không làm nó hết nhạy cảm?
4. Data Map tự thu lineage của mọi ad-hoc SQL không?
5. Offline lineage có thể cập nhật sau bao lâu theo một số tài liệu?
6. Khi nào dùng table lineage và khi nào cần field/column lineage?
7. Impact analysis giúp ích gì khi đổi amount_vnd sang amount_cents?
8. Vì sao xem được Data Map metadata nhưng SELECT MaxCompute vẫn bị deny?
9. Metadata collection thành công có chứng minh lineage end-to-end đầy đủ không?
10. ODS events có thể có nhiều rows cho cùng order_id; uniqueness(order_id) có đúng không?
11. COUNT(*) − COUNT(DISTINCT order_id) có đếm nhầm NULL thành duplicate không?
12. COUNT(order_id) − COUNT(DISTINCT order_id) có ý nghĩa gì?
13. Khi nào nên đặt Strong và khi nào Weak?
14. Template, Monitoring Rule và Monitor khác nhau thế nào?
15. Vì sao Strong fail không tự rollback các row mà ETL đã ghi?
16. Partition tồn tại có chứng minh dashboard đạt freshness SLO không?
17. Những điều kiện nào khiến Quality Monitoring Node không trigger?
18. Khi quality check fail vì timezone/partition sai, cần sửa gì trước?
19. Vì sao DataWorks Developer role không tự cấp SELECT cho mọi bảng?
20. MaxCompute CreateInstance permission liên quan gì tới SELECT?
21. MaxCompute LabelSecurity có chặn cột dù có SELECT bảng không?
22. Tại sao bật LabelSecurity phải được thử trên sandbox trước?
23. MaxCompute Row Access Policy có áp dụng được cho transactional table/view không?
24. PERMISSIVE/RESTRICTIVE policy ảnh hưởng nhiều roles ra sao?
25. Vì sao GRANT SELECT view vùng SOUTH không đủ nếu user còn SELECT bảng raw?
26. Download permission có đồng nghĩa với SELECT không?
27. Thu hồi SELECT có xóa file user đã tải xuống trước đó không?
28. Dynamic masking khác static masking ở đâu?
29. Vì sao masking tại DataWorks Preview có thể không che khi query bằng tool khác?
30. Quy trình xét quyền customer_phone cần những thông tin gì?
31. Data Security Guard hỗ trợ những biện pháp nào?
32. Data Map metadata visibility có thay thế MaxCompute ACL được không?
33. Vì sao phải xét Quick BI dataset freshness, cache và row filters khi báo cáo sai?
34. DataWorks Data Quality có thể tính phí ở những lớp nào?
35. Có nên tắt Strong rules để giảm chi phí query không?
36. Một pipeline Succeeded nhưng business metric sai: bắt đầu từ đâu?
37. Manual ETL không xuất hiện trong lineage có nghĩa không có upstream không?
38. Tại sao late arrivals cần watermark/reconciliation?
39. Khi data owner thay đổi, vì sao cần review quyền/export?
40. Bài thực hành nào chứng minh được cả quality, lineage và engine-level deny?

**Gợi ý trả lời:** (1–3) Data flows khác scheduler dependencies, field có nguồn gốc/sensitivity; (4–6) Data Map có giới hạn manual SQL, offline cập nhật T+1 ở một số nguồn; (7–9) truy downstream, metadata visibility khác data SELECT; (10–12) grain quyết định uniqueness, COUNT(order_id) bỏ NULL; (13–16) Strong chặn critical dirty data, Weak alert, monitor gắn producer/partition, không tự rollback; (17–20) resource groups, node type, SQL scope, engine permissions; (21–24) LabelSecurity và Row Policy giới hạn theo loại bảng, role policy logic; (25–29) raw SELECT/export paths có thể bypass view/masking, revoke không xóa bản sao; (30–35) business justification, approval, scope, audit; DQ compute bill riêng; (36–40) trace lineage, quality, serving, quyền, backfill và lab negative tests.
## 27. Tài liệu chính thức Alibaba Cloud

Các nguồn dưới đây được đối chiếu để soạn bài, tập trung vào tài liệu cập nhật **năm 2026**. Khi triển khai production cần kiểm tra lại **region, workspace edition, entitlement, API/SQL version, quyền engine và giá** vì tính năng/billing có thể thay đổi.

### 27.1. DataWorks: catalog, metadata và lineage

- [Data Map Overview](https://www.alibabacloud.com/help/en/dataworks/user-guide/data-map/) — metadata acquisition, catalog, table/column lineage, impact.
- [Data Lineage Analysis](https://www.alibabacloud.com/help/en/dataworks/user-guide/view-lineages) — xem lineage của tables/APIs, giới hạn manual SQL, EMR/DLF và độ trễ cập nhật.
- [View MaxCompute Tables in Data Map](https://www.alibabacloud.com/help/en/dataworks/user-guide/maxcompute-table-data) — table lineage, field lineage và impact analysis.
- [Data Map Permission Management](https://www.alibabacloud.com/help/en/dataworks/user-guide/overview-of-permission-management-in-data-map) — metadata access theo module/project/table.
- [DataWorks Key Concepts](https://www.alibabacloud.com/help/en/dataworks/user-guide/terms) — metadata, lineage, Data Quality và Data Security Guard.
- [Cloud Products Integrated with DataWorks](https://www.alibabacloud.com/help/en/dataworks/user-guide/services-that-work-with-dataworks) — MaxCompute, EMR, Hologres, RDBMS và DLF.

### 27.2. DataWorks: Quality và data governance

- [Data Quality Overview](https://www.alibabacloud.com/help/en/dataworks/user-guide/data-quality/) — template, rules, monitors, Strong/Weak và blocking.
- [Data Quality New Version](https://www.alibabacloud.com/help/en/dataworks/user-guide/new-data-quality) — trigger conditions, supported engines, Data Quality instance fees.
- [Quality Monitoring Node](https://www.alibabacloud.com/help/en/dataworks/user-guide/quality-monitoring) — một bảng mỗi node, partition filter và serverless resource group.
- [Configure Monitoring Rules by Table](https://www.alibabacloud.com/help/en/dataworks/user-guide/configure-monitoring-rules-by-table) — rules, metadata prerequisite, thresholds và associations.
- [Data Quality Rule Configuration](https://www.alibabacloud.com/help/en/dataworks/user-guide/monitoring-rules) — built-in/custom templates và batch configuration.
- [Data Asset Governance](https://www.alibabacloud.com/help/en/dataworks/user-guide/data-asset-governance/) — asset quality, governance plans, health scores, edition limits.

### 27.3. DataWorks: security, roles và approvals

- [Data Security Guard Overview](https://www.alibabacloud.com/help/en/dataworks/user-guide/data-security-guard/) — classification, masking, risk monitoring, audit.
- [Get Started with Data Security Guard](https://www.alibabacloud.com/help/en/dataworks/user-guide/getting-started-with-data-security-guard) — detect sensitive data, grading, masking rules.
- [DataWorks Workspace Default Roles](https://www.alibabacloud.com/help/en/dataworks/user-guide/permissions-of-built-in-workspace-level-roles) — Analyst, Developer, O&M, Security Administrator.
- [Manage Workspace Permission](https://www.alibabacloud.com/help/en/dataworks/user-guide/manage-permissions-on-workspace-level-services) — role membership và scope.
- [Approval Center](https://www.alibabacloud.com/help/en/dataworks/approval-center) — My Requests, Pending Approval và lịch sử phê duyệt.

### 27.4. MaxCompute: data-plane permissions

- [MaxCompute Permissions](https://www.alibabacloud.com/help/en/maxcompute/user-guide/maxcompute-permissions) — action/object permissions và yêu cầu CreateInstance.
- [Authorization Overview](https://www.alibabacloud.com/help/en/maxcompute/user-guide/permissions) — ACL, policies, roles, label control và packages.
- [GRANT Statement](https://www.alibabacloud.com/help/en/maxcompute/grant) — table/column-level permissions.
- [Permission-Related Command Set](https://www.alibabacloud.com/help/en/maxcompute/user-guide/permission-related-command-set) — GRANT/REVOKE role, Download và Label.
- [Label-Based Access Control](https://www.alibabacloud.com/help/en/maxcompute/user-guide/label-based-access-control) — sensitivity/access level 0–9.
- [SET LABEL](https://www.alibabacloud.com/help/en/maxcompute/all-statements-set-label) — labels trên tables, columns, users và roles.
- [Row-Level Access Control](https://www.alibabacloud.com/help/en/maxcompute/user-guide/row-level-access-control) — Row Access Policy syntax, PERMISSIVE/RESTRICTIVE, giới hạn external engines.
- [Cross-Project Package Access](https://www.alibabacloud.com/help/en/maxcompute/user-guide/access-control-for-packages) — chia sẻ data objects giữa projects.
- [MaxCompute CREATE TABLE](https://www.alibabacloud.com/help/en/maxcompute/create-table) — table schema/lifecycle.
- [MaxCompute VALUES](https://www.alibabacloud.com/help/en/maxcompute/values) — tạo sample data lab qua INSERT INTO VALUES.
- [Hologres Data Masking](https://www.alibabacloud.com/help/en/hologres/security-and-compliance/data-masking) — che dữ liệu theo cột/user tại serving engine.

### 27.5. DataWorks editions và giá

- [Features by DataWorks Edition](https://www.alibabacloud.com/help/en/dataworks/user-guide/differences-among-dataworks-editions) — Basic/Standard/Professional/Enterprise và giới hạn.
- [DataWorks Billing Overview](https://www.alibabacloud.com/help/en/dataworks/billing-overview) — software, resource groups, scheduled instances, Quality và underlying engines.
- [DataWorks Core Billing Scenarios](https://www.alibabacloud.com/help/en/dataworks/charge-scenario-and-cost-description) — các tầng phí Data Integration, Data Studio và Data Quality.
- [DataWorks Purchase Guide](https://www.alibabacloud.com/help/en/dataworks/purchase-guide) — chọn edition, resource group và phương thức billing.

**Kết luận:** nền tảng dữ liệu đáng tin cậy phải đồng thời **truy được dữ liệu từ nguồn tới người dùng (lineage)**, **chứng minh đầu ra đạt hợp đồng trước khi phát hành (quality)** và **chỉ cho đúng principal khai thác theo mục đích/giới hạn được phê duyệt (permissions)**. Alibaba Cloud DataWorks hỗ trợ cả ba khía cạnh, nhưng correctness của số liệu nghiệp vụ, quyền thực thi ở MaxCompute/Hologres/OSS, việc xử lý blind spots và chất lượng vận hành vẫn cần owner rõ ràng, kiểm thử và giám sát chủ động.
