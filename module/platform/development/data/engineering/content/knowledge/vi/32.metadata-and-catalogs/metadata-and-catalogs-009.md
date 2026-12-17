# Theo dõi mức sử dụng và nhận diện dataset không còn được tiêu thụ

## 1. Mục tiêu học tập

Trong hệ thống **DATA_ENGINEERING**, kỹ sư thiết kế data warehouse/lakehouse, xây dựng luồng batch và streaming, điều phối tác vụ, kiểm tra chất lượng, theo dõi lineage và vận hành bằng dbt, Spark cùng các công cụ DataOps. Khi hệ thống lớn dần, số lượng dataset, bảng, view, file, topic và data product thường tăng nhanh hơn khả năng quản lý thủ công. Một phần tài sản dữ liệu có thể không còn phục vụ nhu cầu thực tế nhưng vẫn phát sinh chi phí lưu trữ, tính toán, kiểm thử, phân quyền và bảo trì.

Bài học này hướng dẫn cách sử dụng **metadata và catalog** để trả lời:

- Dataset nào **đang có người hoặc hệ thống tiêu thụ**? Tiêu thụ qua SQL, BI, API, job Spark, dbt, xuất file hay streaming?
- Dataset nào **ít được dùng** hoặc **không quan sát thấy tiêu thụ** trong một khoảng thời gian?
- Có đủ dữ kiện để kết luận không còn nhu cầu hay chỉ **thiếu telemetry**, bị che bởi view, tài khoản dịch vụ hoặc mối phụ thuộc gián tiếp?
- Làm thế nào giảm chi phí và độ phức tạp **mà không làm hỏng dashboard, pipeline, sản phẩm dữ liệu hoặc yêu cầu lưu giữ bắt buộc**?

Sau bài này, người học có thể thiết kế mô hình usage metadata, chuẩn hóa sự kiện sử dụng từ nhiều nền tảng, tính chỉ số theo cửa sổ thời gian, phân loại ứng viên ngừng sử dụng, phối hợp owner xác nhận và vận hành quy trình deprecation có khả năng khôi phục.

**Thông điệp cốt lõi:** *Không quan sát thấy truy cập* không tương đương *không còn ai cần dữ liệu*. Cần kết hợp **audit/access logs, lineage, catalog, lịch chạy, quyền sở hữu, độ phủ quan sát và bối cảnh nghiệp vụ** trước khi đưa ra quyết định.

## 2. Hiểu đúng “mức sử dụng” và “không còn được tiêu thụ”

**Dataset** là tập dữ liệu có ý nghĩa logic; nó có thể được hiện thực bằng một hoặc nhiều **asset** như table, view, file prefix, topic hoặc API. Catalog liên kết các asset này với owner, mô tả, phân loại, nguồn gốc, pipeline và data product. Vì vậy, việc đo mức sử dụng cần biết đang đo ở **cấp asset**, **dataset** hay **data product**.

Ví dụ, dataset **customer-orders** gồm bảng silver **prod.silver.orders** và view gold **prod.gold.v_completed_orders**. Người dùng có thể chỉ truy vấn view gold. Nếu thống kê mỗi bảng silver theo log trực tiếp mà không xét truy cập qua view và lineage, hệ thống có thể gán nhầm bảng silver là “không dùng”.

| Khái niệm | Ý nghĩa | Điều không nên suy ra |
|---|---|---|
| **Truy cập trực tiếp** | Có thao tác đọc hoặc lấy dữ liệu từ asset được hệ quan sát ghi lại | Mọi truy cập đều là nhu cầu nghiệp vụ chính đáng |
| **Tiêu thụ gián tiếp** | Asset đầu nguồn hỗ trợ view, model, pipeline, dashboard hoặc data product đang hoạt động | Chỉ tồn tại dependency là chắc chắn có người dùng |
| **Tương tác catalog** | Có người tìm, mở trang tài liệu, xem schema hoặc yêu cầu quyền | Xem metadata đồng nghĩa đã dùng dữ liệu |
| **Ít sử dụng** | Số lần đọc/consumer thấp theo chuẩn đã thống nhất | Có thể ngừng dùng ngay |
| **Không quan sát thấy sử dụng** | Không có sự kiện tiêu thụ trong cửa sổ đo với các nguồn log hiện có | Dữ liệu chắc chắn không được tiêu thụ |
| **Không còn nhu cầu sau xác minh** | Đã xét log, phụ thuộc, owner, mùa vụ, tuân thủ và kế hoạch sử dụng; được phê duyệt cho vòng đời tiếp theo | Được phép xóa vĩnh viễn không cần phương án phục hồi |

Một bảng “không có SELECT” vẫn có thể được đọc qua view, xuất sang hệ bên ngoài, được xử lý bằng connector có audit riêng, được dùng khi khôi phục sự cố hoặc chỉ cần mỗi quý. Ngược lại, bảng có nhiều lượt đọc tự động từ health check chưa chắc có giá trị nghiệp vụ.

### 2.1. Các loại tín hiệu tiêu thụ

1. **Read data:** query đọc bảng/view, Spark scan, API response lấy dữ liệu, object GET, consumer đọc Kafka topic.
2. **Read gián tiếp:** truy cập downstream đang hoạt động có thể lần theo lineage về upstream, nhưng cần xét đường đi thực thi và phạm vi thời gian.
3. **Workflow dependency:** DAG, model dbt, job lập lịch hoặc dashboard khai báo tham chiếu tới asset; đây là bằng chứng phụ thuộc thiết kế, không tự chứng minh lần chạy thành công.
4. **Discovery:** tìm kiếm, mở trang catalog, xem định nghĩa, đăng ký hoặc yêu cầu quyền; hữu ích để đánh giá khả năng khám phá, không thay thế số liệu đọc.
5. **Contract/ownership:** SLA/SLO, cam kết cung cấp, owner, consumer đăng ký và mục đích tuân thủ; là ràng buộc quyết định ngay cả khi mức dùng thấp.

### 2.2. Cần đo theo khoảng thời gian

Không nên chỉ nhìn **last_accessed_at**. Một lượt truy cập hiếm cách đây bốn tháng có thể là báo cáo theo năm; một ngàn lượt truy cập hôm qua có thể do job lặp lỗi. Nên so sánh nhiều cửa sổ **7/30/90/180 ngày** hoặc theo chu kỳ nghiệp vụ, kết hợp lần dùng gần nhất, số consumer duy nhất, xu hướng và loại công việc.

Nếu hệ thống chỉ lưu access log 30 ngày, không thể kết luận “không dùng 180 ngày”. Sự vắng mặt của sự kiện ngoài vùng lưu log là **thiếu bằng chứng**, không phải bằng chứng không sử dụng.

## 3. Tín hiệu đến từ hệ thống nào?

| Nguồn quan sát | Thu thập gì | Điểm cần lưu ý |
|---|---|---|
| **Warehouse query history/audit log** | Query ID, thời điểm, tài khoản, đối tượng đọc, kết quả, dữ liệu quét hoặc thời lượng | SQL text có thể thiếu, bị ẩn, biến động theo engine; nên ưu tiên object access record nếu có |
| **Lakehouse engine/Spark jobs** | Job run, input/output asset, trạng thái, time, scan/reader metrics | Các đọc trực tiếp file/object storage có thể không đi qua metastore |
| **dbt artifacts và run results** | Model/source dependency, mô hình đã chạy, trạng thái và thời gian | **ref()/source()** cho biết dependency; phải kết hợp run và access để hiểu việc tiêu thụ thực |
| **BI/semantic layer** | Dashboard/report, refresh, lượt xem, chủ sở hữu, bảng hoặc semantic model đầu vào | Dashboard có thể cache dữ liệu; xem dashboard không nhất thiết kích hoạt query tại warehouse |
| **API và data sharing** | Request thành công, consumer/client ID, endpoint, dữ liệu xuất | Nên ánh xạ endpoint hoặc bản export sang asset gốc |
| **Streaming platform** | Topic, consumer group, offset/progress, event volume, lần poll/read | Consumer group còn tồn tại không có nghĩa nó hoạt động; lag tăng cũng không đồng nghĩa không có nhu cầu |
| **Object storage access log** | Đọc object/prefix, principal, mốc thời gian | GET có thể là kiểm tra hệ thống hoặc replication; cần lọc theo mục đích |
| **Catalog, owner và governance** | Nhãn, hợp đồng sử dụng, consumer đăng ký, deprecation, retention, cấm xóa | Hỗ trợ ra quyết định dù không tạo ra access event |

Các tên công cụ là ví dụ về nguồn metadata; **khả năng cung cấp trường nào tùy dịch vụ, phiên bản, quyền audit và cấu hình**. Không mặc định SQL audit log của mọi engine có thể phân giải các bảng tham chiếu từ mọi câu query.

### 3.1. Phân biệt các sự kiện cần đếm

Một hệ thống theo dõi đáng tin cậy cần phân biệt:

- **READ_SUCCESS**: yêu cầu thành công và có thao tác đọc dữ liệu; không bắt buộc trả ít nhất một dòng vì query ra rỗng vẫn là tiêu thụ.
- **READ_FAILED**: có ý định dùng nhưng bị lỗi hoặc bị từ chối; dùng làm tín hiệu điều tra, **không đếm là đọc thành công**.
- **WRITE/MAINTENANCE**: insert, merge, vacuum, compact, backup, thống kê; là hoạt động duy trì dữ liệu, **không phải bằng chứng có consumer**.
- **METADATA_LOOKUP**: mô tả bảng, xem schema/catalog; là discovery, không phải read dữ liệu.
- **SYNTHETIC/HEALTH_CHECK**: hoạt động kiểm tra kỹ thuật; có thể duy trì riêng để tránh thổi phồng mức tiêu thụ nghiệp vụ.

Đôi khi một query vừa đọc bảng nguồn vừa ghi bảng đích. Nên lưu **quan hệ input asset và output asset**; bản ghi đọc nguồn được tính là consumption, còn ghi bảng đích không được tính là ai đó đã sử dụng bảng đích.

## 4. Kiến trúc thu thập usage metadata

~~~mermaid
flowchart LR
    W["Warehouse audit và query history"] --> I["Collectors"]
    S["Spark / lakehouse / storage logs"] --> I
    B["BI / API / streaming"] --> I
    I --> N["Chuẩn hóa sự kiện và asset ID"]
    C["Catalog: owner, schema, labels"] --> N
    N --> E["Usage event store"]
    D["dbt, DAG, lineage và consumer registry"] --> A["Impact analysis"]
    E --> A
    A --> M["Usage metrics + evidence coverage"]
    M --> X["Candidate review và workflow"]
    X --> C
~~~

Các bước triển khai:

1. **Kiểm kê asset:** tạo khóa ổn định cho mọi bảng, view, topic, dataset và data product; xác định môi trường prod/test/dev để tránh cộng dồn.
2. **Ingest audit dữ liệu:** định kỳ hoặc theo sự kiện, thu thập trong phạm vi retention được cho phép và lưu mốc watermark; xử lý replay/duplicate.
3. **Chuẩn hóa:** chuyển timestamp về UTC, ánh xạ principal, engine, object identifier, loại sự kiện và outcome sang schema chung.
4. **Enrich:** thêm owner, domain, sensitivity, lifecycle status, lớp bronze/silver/gold, thông tin contract và lineage.
5. **Tính usage window:** tạo chỉ số theo cửa sổ thời gian, gắn mức độ đầy đủ của telemetry.
6. **Đề xuất ứng viên:** áp dụng quy tắc có thể giải thích, gửi tới owner/steward để xác minh và theo dõi trạng thái.
7. **Quan sát sau thay đổi:** giám sát access bị từ chối, job lỗi, khiếu nại của consumer và khả năng khôi phục.

**Chìa khóa ánh xạ asset:** không join đơn thuần theo **table_name**; cùng tên có thể xuất hiện ở nhiều catalog, engine hoặc môi trường. Một khóa logic có thể gồm **platform + environment + full qualified name**, đi kèm định danh nội bộ bất biến và bảng alias/rename. Nếu truy vấn view làm engine ghi cả view và bảng nền, tránh cộng bản ghi này thành hai **consumer độc lập**; giữ một event/query ID và nhiều quan hệ asset nếu cần.

## 5. Thiết kế bảng sự kiện tiêu thụ và hồ sơ quan sát

Dưới đây là **mô hình dữ liệu minh họa** để xây kho usage metadata nội bộ. Đây không phải schema được mọi warehouse cung cấp sẵn.

### 5.1. Các bảng chính

| Bảng logic | Trường tiêu biểu | Vai trò |
|---|---|---|
| **catalog_assets** | asset_id, platform, environment, qualified_name, asset_type, owner, lifecycle_status, created_at_utc | Danh mục tài sản chuẩn hóa |
| **asset_usage_events** | event_id, event_at_utc, asset_id, principal_id, principal_type, event_type, outcome, source_system, operation_id | Bằng chứng tiêu thụ trực tiếp |
| **telemetry_coverage** | asset_id, window_start_utc, window_end_utc, coverage_status, missing_sources, collected_at_utc | Theo dõi liệu có đủ log để diễn giải số 0 |
| **asset_dependencies** | upstream_asset_id, downstream_asset_id, dependency_type, last_verified_at_utc | Lần theo lineage và hợp đồng |
| **consumer_bindings** | asset_id, consumer_id, consumer_type, owner, contract_status, last_confirmed_at_utc | Đăng ký consumer, kể cả truy cập gián tiếp |
| **asset_usage_daily** | usage_date_utc, asset_id, successful_reads, distinct_principals, distinct_operations | Tổng hợp thời gian để đo xu hướng |

**Khuyến nghị về event ID:** một query có thể đọc nhiều bảng. Event nên có định danh ổn định ở mức **(source_system, operation_id, asset_id, relation)** hoặc khóa tương đương để **upsert idempotent** khi collector chạy lại. Chỉ số **distinct_operation** không nên bị tăng vì một query được ghi vào log nhiều lần.

**Principal** là người hoặc tài khoản dịch vụ; trong nhiều hệ thống, một tài khoản BI dùng chung cho hàng trăm người. Vì vậy, nên lưu **principal_id** ở lớp kỹ thuật và **logical_consumer_id** nếu có từ BI/API registry, nhưng **không tự suy ra người dùng cá nhân** từ service account.

### 5.2. Bản ghi metadata ví dụ

~~~yaml
asset_id: asset-prod-gold-sales-daily
platform: lakehouse
environment: prod
qualified_name: prod.gold.fct_sales_daily
asset_type: table
dataset_id: dataset-commerce-sales
owner: team-data-commerce
business_steward: team-sales-analytics
data_product_id: dp-commerce-daily-sales
classification: internal
lifecycle_status: active
usage_observation:
  window_start_utc: "2026-09-17T00:00:00Z"
  window_end_utc: "2026-12-16T00:00:00Z"
  coverage_status: complete
  direct_read_operations: 124
  distinct_principals: 4
  last_successful_read_at_utc: "2026-12-15T02:35:00Z"
  indirect_consumers_verified: 2
  usage_classification: active
  classified_at_utc: "2026-12-16T01:00:00Z"
~~~

**Các số và tên ở trên là tình huống giả định.** Khoảng đo dùng nửa khoảng **[2026-09-17 00:00 UTC, 2026-12-16 00:00 UTC)**, tương ứng 90 ngày trọn vẹn. **coverage_status: complete** trong ví dụ nghĩa là mọi nguồn log liên quan tới asset trong giai đoạn này được xác nhận có dữ liệu, không chỉ collector chạy thành công một lần.

**Lưu ý bảo mật:** usage metadata có thể tiết lộ hành vi làm việc, tên đối tượng nhạy cảm và luồng dữ liệu nội bộ. Áp dụng quyền xem metadata theo vai trò, giới hạn retention, che SQL literal chứa dữ liệu nhạy cảm, hạn chế thu thập query text nếu chỉ cần thống kê asset và không đưa token/credential vào event.

## 6. Tính mức sử dụng từ sự kiện đã chuẩn hóa

Khi đã có bảng sự kiện chuẩn hóa, có thể tạo báo cáo theo từng asset. Ví dụ truy vấn SQL bên dưới **chỉ minh họa logic**, dùng kiểu **TIMESTAMP** và cú pháp phổ biến; điều chỉnh cách khai báo timestamp, phân vùng và hàm theo engine thực tế.

Giả định:

- **catalog_assets** chỉ gồm một dòng cho mỗi **asset_id** ở trạng thái active.
- **asset_usage_events** có một dòng duy nhất theo asset và operation sau khử trùng; trường **event_type = 'READ'**, **outcome = 'SUCCESS'** chỉ truy cập dữ liệu thực.
- **telemetry_coverage** có một dòng tổng hợp đã đánh giá độ phủ theo asset/cửa sổ, không chỉ phản ánh dữ liệu đọc vào có hay không.
- Thời điểm phân tích là cuối ngày **2026-12-15 UTC**; cửa sổ 90 ngày bắt đầu **2026-09-17 00:00 UTC**.

~~~sql
WITH valid_reads AS (
    SELECT
        asset_id,
        operation_id,
        principal_id,
        event_at_utc
    FROM asset_usage_events
    WHERE event_type = 'READ'
      AND outcome = 'SUCCESS'
      AND event_at_utc >= TIMESTAMP '2026-09-17 00:00:00'
      AND event_at_utc <  TIMESTAMP '2026-12-16 00:00:00'
),
usage_90d AS (
    SELECT
        asset_id,
        COUNT(DISTINCT operation_id) AS read_operations_90d,
        COUNT(DISTINCT principal_id) AS principals_90d,
        MAX(event_at_utc) AS last_read_at_utc
    FROM valid_reads
    GROUP BY asset_id
)
SELECT
    a.asset_id,
    a.qualified_name,
    a.owner,
    COALESCE(u.read_operations_90d, 0) AS read_operations_90d,
    COALESCE(u.principals_90d, 0) AS principals_90d,
    u.last_read_at_utc,
    c.coverage_status,
    CASE
        WHEN c.coverage_status IS NULL
          OR c.coverage_status <> 'COMPLETE'
          THEN 'INSUFFICIENT_OBSERVABILITY'
        WHEN COALESCE(u.read_operations_90d, 0) = 0
          THEN 'NO_OBSERVED_DIRECT_READ'
        ELSE 'HAS_DIRECT_READ'
    END AS direct_usage_signal
FROM catalog_assets AS a
LEFT JOIN usage_90d AS u
  ON a.asset_id = u.asset_id
LEFT JOIN telemetry_coverage AS c
  ON a.asset_id = c.asset_id
 AND c.window_start_utc = TIMESTAMP '2026-09-17 00:00:00'
 AND c.window_end_utc = TIMESTAMP '2026-12-16 00:00:00'
WHERE a.environment = 'prod'
  AND a.lifecycle_status = 'active';
~~~

Truy vấn trả về **tín hiệu truy cập trực tiếp**. Nhãn **NO_OBSERVED_DIRECT_READ** chưa phải quyết định deprecate. Cần bước phân tích lineage, consumer, mục đích lưu trữ, lịch dùng và ngoại lệ ở các mục tiếp theo.

**Điều chỉnh theo engine:** Nếu các **operation_id** chỉ duy nhất trong từng source system, khóa distinct phải gồm **source_system + operation_id** hoặc một ID đã chuẩn hóa. Nếu audit query history không nêu được asset đã đọc, tuyệt đối không quy một query chung thành một lần đọc của mọi bảng trong schema.

### 6.1. Chỉ số hữu ích hơn số query đơn lẻ

| Metric | Cách định nghĩa | Lưu ý |
|---|---|---|
| **Read operations** | Số thao tác đọc thành công, khử trùng, trong kỳ | Nhiều lượt query lặp có thể do bot |
| **Distinct principals** | Số tài khoản duy nhất có đọc | Không tương đương số người thật nếu dùng service account |
| **Logical consumers** | Số ứng dụng/dashboard/data product/đội đã đăng ký và đang hoạt động | Đòi hỏi ánh xạ consumer, không tự suy được từ principal |
| **Last successful read** | Thời điểm đọc dữ liệu thành công gần nhất | Không đủ để kết luận vòng đời nếu chỉ đo một mốc |
| **Active days** | Số ngày có ít nhất một thao tác đọc | Phân biệt workload đều đặn và truy cập đột biến |
| **Usage trend** | So sánh 30 ngày gần đây với 30 ngày trước đó | Cần xét tính mùa vụ và thay đổi lịch vận hành |
| **Compute/storage cost** | Chi phí vận hành asset trong kỳ theo phương pháp phân bổ | Dung lượng lưu trữ không phản ánh toàn bộ compute/tối ưu hóa |
| **Telemetry coverage** | Tỷ lệ ngày/nguồn bắt buộc có log hợp lệ | Quyết định có diễn giải được số 0 hay không |
| **Downstream active impact** | Số consumer/asset downstream có bằng chứng sử dụng trong kỳ | Lineage phải đủ độ sâu và cập nhật |

Ví dụ A có 120 lượt đọc nhưng tất cả đến từ một job kiểm tra kỹ thuật; B có 6 lượt đọc từ ba dashboard quan trọng. **Không nên xếp hạng giá trị theo số lượt đọc thô**. Có thể phân tách theo consumer_type (**human, service_account, job, dashboard, application**) và **business criticality** để thảo luận đúng bối cảnh.

## 7. Phân tích tiêu thụ gián tiếp bằng lineage

Một đồ thị phụ thuộc có thể là:

~~~mermaid
flowchart LR
    R["bronze.orders"] --> S["silver.orders"]
    S --> G["gold.fct_sales_daily"]
    G --> B["Dashboard quản trị bán hàng"]
    S --> Q["Job kiểm tra gian lận"]
    G --> API["API báo cáo"]
~~~

Nếu chỉ đo read trong warehouse dành cho **silver.orders**, hệ thống có thể bỏ sót việc Spark đọc các file trực tiếp hoặc dbt chạy qua một adapter khác. Cần nối usage event với đồ thị lineage để xác định **các downstream đang được tiêu thụ**.

Hướng phân tích:

1. Lấy danh sách downstream trực tiếp và bắc cầu từ asset gốc bằng đồ thị lineage/metadata.
2. Xác minh **độ mới** của từng cạnh phụ thuộc: model có còn tồn tại, job có chạy gần đây, dashboard đã bị lưu trữ hay không.
3. Đối chiếu telemetry của downstream để biết consumer có thực sự hoạt động trong kỳ.
4. Ghi lại **đường dẫn bằng chứng**: bảng nguồn → transformation → bảng đích → dashboard/consumer.
5. Nếu lineage thiếu hoặc có mâu thuẫn, gán trạng thái **needs_review**, không kết luận không sử dụng.

**Lưu ý:** Đồ thị lineage cho biết **ảnh hưởng có thể xảy ra**, còn usage event xác nhận **hoạt động quan sát được**. Một model dbt vẫn tham chiếu nguồn nhưng không được chạy hai năm chưa chắc tạo ra nhu cầu hiện tại; một consumer đang hoạt động nhưng chưa khai báo lineage đầy đủ thì vẫn có nguy cơ khi xóa nguồn.

### 7.1. Batch, streaming và BI cần diễn giải riêng

- **Batch:** đối chiếu các lần chạy thành công theo lịch của DAG/Spark/dbt, actual inputs và outputs. Job chạy hàng quý cần cửa sổ quan sát đủ dài; job “scheduled” nhưng thất bại liên tục không phải bằng chứng hệ thống dùng dữ liệu thành công.
- **Streaming:** ghi nhận consumer group đang tiến offset, lần đọc mới nhất và tốc độ tiêu thụ, kiểm tra nhu cầu từ downstream application. Offset đứng yên có thể do topic không có event mới; cần xét đồng thời lưu lượng nguồn, producer activity và kỳ vọng nghiệp vụ.
- **BI:** kết hợp lượt xem dashboard, refresh và query lineage. Dashboard có cache có thể vẫn được sử dụng dù warehouse không phát sinh SELECT trong mỗi lượt xem; xem dashboard có thể còn lưu cached snapshot cũ nên cần kiểm tra freshness.
- **Export/API:** một lần xuất file có thể cung cấp dữ liệu cho ứng dụng bên ngoài suốt nhiều tuần; cần metadata của luồng xuất và contract, không áp dụng máy móc quy tắc “không SELECT trong 30 ngày”.

## 8. Phân loại dataset theo trạng thái sử dụng

Nên dùng **nhiều trạng thái có giải thích** thay vì nhãn nhị phân active/unused. Gợi ý chính sách nội bộ:

| Trạng thái | Điều kiện tham khảo | Hành động |
|---|---|---|
| **ACTIVE_OBSERVED** | Có read thành công hoặc consumer downstream đã xác minh hoạt động | Duy trì; tiếp tục quan sát |
| **LOW_USAGE** | Vẫn có nhu cầu nhưng tần suất thấp theo lịch/chu kỳ | Trao đổi tối ưu tài nguyên, tránh ảnh hưởng consumer |
| **NO_OBSERVED_USAGE** | Không thấy read trong cửa sổ đo có độ phủ tốt; chưa xét đủ nghĩa vụ và consumer gián tiếp | Mở phiên rà soát |
| **INSUFFICIENT_OBSERVABILITY** | Log thiếu, collector lỗi, source không được theo dõi hoặc cửa sổ ngắn hơn chu kỳ thực | Sửa khả năng quan sát trước khi phân loại |
| **PROTECTED_OR_REQUIRED** | Dữ liệu cần giữ theo pháp lý, backup, kiểm toán, disaster recovery, hợp đồng hoặc an toàn vận hành | Giữ theo chính sách, tối ưu chi phí nếu được |
| **DEPRECATION_CANDIDATE** | Không thấy nhu cầu sau rà soát kỹ thuật/nghiệp vụ; có owner và kế hoạch chuyển đổi | Thông báo, giám sát, ngừng cung cấp theo quy trình |
| **DEPRECATED / RETIRED** | Đã phê duyệt, thông báo và chuyển giai đoạn vòng đời | Chặn dùng mới hoặc gỡ khỏi đường truy cập theo kế hoạch; lưu/khôi phục theo chính sách |

**Các ngưỡng là ví dụ để tổ chức tự hiệu chỉnh**, không có ngưỡng 90 ngày áp dụng an toàn cho mọi dataset.

### 8.1. Bộ quy tắc đề xuất ứng viên

Một asset chỉ nên được đề xuất **DEPRECATION_CANDIDATE** khi đồng thời có các điều kiện sau:

1. Asset ở môi trường production và đã qua thời gian vận hành tối thiểu; không áp dụng cho asset mới tạo chưa đủ cửa sổ quan sát.
2. Quan sát có **độ phủ đầy đủ** trên các đường truy cập liên quan trong kỳ đã chọn.
3. Không có read thành công được xác minh, không có downstream đang hoạt động hoặc hợp đồng consumer còn hiệu lực chưa được xử lý.
4. Đã kiểm tra mùa vụ, kỳ đóng sổ, audit, khôi phục, lưu trữ và kế hoạch triển khai sắp tới.
5. Owner kỹ thuật và steward nghiệp vụ đã xác nhận; có phương án rollback, thông báo và thời hạn chờ hợp lý.

Với dữ liệu có giá trị pháp lý hoặc chính sách retention bắt buộc, **không được suy từ không có read sang xóa dữ liệu**, dù mọi chỉ số usage bằng 0.

### 8.2. Gợi ý cấu hình policy có thể kiểm toán

~~~yaml
policy_id: catalog-unused-assets-review-v1
scope:
  environment: prod
  asset_types: [table, view, dataset]
observation:
  windows_days: [30, 90, 180]
  min_history_days: 180
  require_complete_telemetry: true
candidate_rule:
  no_successful_direct_reads_days: 90
  no_verified_active_downstream: true
  owner_review_required: true
  business_steward_review_required: true
exclusions:
  - legal_hold
  - mandatory_retention
  - disaster_recovery
  - seasonal_or_annual_workload
  - contractual_consumer
workflow:
  notify_consumers: true
  monitor_before_retirement_days: 30
  require_restore_plan: true
~~~

YAML là **quy ước minh họa cho policy nội bộ**, không phải cấu hình sẵn có của catalog nào. Đặc biệt, **min_history_days: 180** nghĩa là phải có dữ liệu quan sát dài hơn 90 ngày để xét tính mùa vụ và xu hướng; không phải chỉ thu thập 90 ngày rồi tự đánh dấu 180 ngày hợp lệ.

## 9. Bài toán minh họa: sáu dataset trong catalog

**Giả định:** Nhóm Data Engineering rà soát tại cuối ngày **15/12/2026 UTC**. Log đã được đồng bộ đầy đủ trong 180 ngày đối với các asset A, B, C, E, F; riêng D chỉ có 20 ngày do connector mới được bật. Ngưỡng sàng lọc là **không quan sát thấy đọc trực tiếp trong 90 ngày gần nhất**. Lineage, hợp đồng và owner được kiểm tra độc lập.

| Asset | Read thành công 90 ngày | Bằng chứng bổ sung | Phân loại hợp lý |
|---|---:|---|---|
| **A: prod.gold.fct_sales_daily** | 124 | Bốn principal, hai dashboard hoạt động hằng tuần | **ACTIVE_OBSERVED** |
| **B: prod.silver.orders** | 0 trong audit warehouse trực tiếp | Spark/dbt đọc file trực tiếp; bảng gold A phụ thuộc và đang được tiêu thụ | **ACTIVE_OBSERVED gián tiếp**, cần bảo vệ upstream |
| **C: prod.sandbox.old_promo_metrics** | 0 | Không có downstream còn hoạt động; owner xác nhận chiến dịch đã kết thúc; không có hold | **DEPRECATION_CANDIDATE**, sau kiểm tra độ phủ |
| **D: prod.raw.legacy_events** | 0 | Chỉ có log 20 ngày trong khi cần 90 | **INSUFFICIENT_OBSERVABILITY** |
| **E: prod.audit.year_end_snapshot** | 0 | Dùng cho đối soát cuối năm và có retention bắt buộc | **PROTECTED_OR_REQUIRED** |
| **F: prod.gold.new_partner_report** | 0 | Vừa triển khai 10 ngày, consumer dự kiến kích hoạt tháng tới | **Chưa đủ thời gian đo**, theo dõi onboarding |

Điểm rút ra: Trong sáu asset, **chỉ C** đủ điều kiện trở thành **ứng viên** sau rà soát; ngay cả C cũng chưa được xóa hoặc ngừng phục vụ tự động. B, D, E và F có bốn nguyên nhân khác nhau khiến “0 read” **không được** diễn giải là “không còn giá trị”.

### 9.1. Tính toán và diễn giải chỉ số

Giả sử riêng asset A có 124 thao tác đọc thành công trong 90 ngày và bốn principal. Khi đó:

- Tốc độ trung bình: **124 / 90 ≈ 1,38 thao tác/ngày**.
- Số principal kỹ thuật phân biệt được: **4**, **không đồng nghĩa bốn người dùng thật**.
- Nếu 100 thao tác do một tài khoản dịch vụ BI thực hiện, cần ánh xạ báo cáo và nhóm người xem trước khi đánh giá giá trị sử dụng.

Giả sử kiểm kê production phát hiện **200 asset** nhưng chỉ **160 asset** có log đầy đủ theo policy. **Độ phủ quan sát = 160 / 200 = 80%**. Nếu trong 160 asset đó có **25 asset không thấy read**, tỷ lệ này là **25 / 160 = 15,625%** trong nhóm đủ quan sát; không thể phát biểu “12,5% của toàn kho đã không còn ai dùng” chỉ bằng phép **25 / 200**.

## 10. Quy trình xử lý dataset nghi ngờ không còn tiêu thụ

Không nên cho collector tự gọi lệnh DROP TABLE. Tín hiệu usage phải đi vào một workflow quản lý vòng đời có phê duyệt.

~~~mermaid
flowchart TD
    A["Phát hiện ít hoặc không có read"] --> B{"Telemetry đủ và hợp lệ?"}
    B -- "Không" --> X["Sửa collector, đo lại"]
    B -- "Có" --> C["Kiểm tra lineage, job, BI, API, stream"]
    C --> D{"Có consumer, hold hoặc chu kỳ đặc biệt?"}
    D -- "Có" --> K["Duy trì / gắn ngoại lệ và ngày rà soát"]
    D -- "Không" --> E["Owner và steward xác minh"]
    E --> F{"Phê duyệt giảm vòng đời?"}
    F -- "Không" --> K
    F -- "Có" --> G["Thông báo + đánh dấu deprecated"]
    G --> H["Thời gian giám sát và chuyển đổi"]
    H --> I{"Phát sinh phụ thuộc hoặc sự cố?"}
    I -- "Có" --> R["Hoàn tác / điều tra"]
    I -- "Không" --> J["Retire theo policy + giữ khả năng phục hồi"]
~~~

Các bước vận hành cụ thể:

**Bước 1 — Tạo hồ sơ bằng chứng.** Lưu asset ID, owner, mốc báo cáo, cửa sổ truy cập, các nguồn log, số read thành công, lịch chạy gần nhất, downstream đang hoạt động và độ tin cậy quan sát. Nếu thiếu dữ liệu, ghi rõ **nguồn thiếu** thay vì đặt số 0.

**Bước 2 — Đối chiếu nhu cầu.** Tìm các dashboard đang dùng, pipeline batch/quý/năm, consumer group, API client, job xuất dữ liệu, data product contract và yêu cầu retention. Gọi đúng owner/steward xác nhận cách sử dụng ngoài hệ thống log.

**Bước 3 — Phân tích tác động.** Từ lineage, xác định asset trực tiếp và bắc cầu bị ảnh hưởng; kiểm tra lịch chạy, job owner, cảnh báo, quyền truy cập và phụ thuộc thủ công được đội nghiệp vụ công bố. Nếu là **dataset logic** có nhiều asset, quyết định cho từng interface, không xóa toàn bộ chỉ vì một bảng không có read.

**Bước 4 — Thông báo và chuyển trạng thái.** Gắn **deprecated**, mô tả ngày dự kiến, phương án thay thế, liên hệ owner và thời gian phản hồi. Ưu tiên chuyển người dùng sang dataset/data product được duy trì thay vì loại bỏ đường truy cập đột ngột.

**Bước 5 — Giám sát giai đoạn chờ.** Trong khoảng theo chính sách nội bộ (ví dụ **30 ngày**, cần kéo dài nếu workload theo quý/năm), quan sát read mới, lỗi query, thất bại pipeline, phản hồi của consumer và hiệu quả chuyển đổi. Nếu thấy bằng chứng sử dụng còn hiệu lực, tạm dừng quyết định.

**Bước 6 — Retire có kiểm soát.** Tùy loại asset và yêu cầu retention, có thể ngừng lịch tạo dữ liệu, chuyển dữ liệu sang tier rẻ hơn, đóng interface cũ, đặt redirect tới sản phẩm thay thế hoặc thực hiện quy trình xóa được phê duyệt. **Retire** không nhất thiết là xóa vật lý.

**Bước 7 — Xác nhận và ghi lại.** Lưu ai phê duyệt, ngày quyết định, thay đổi truy cập/chi phí, phương án restore, các consumer đã xác nhận và kết quả giám sát. Cập nhật catalog, lineage và các liên kết tài liệu bị ảnh hưởng.

### 10.1. Điều kiện rollback

Một kế hoạch có thể phục hồi phải chỉ rõ:

- Cách khôi phục dữ liệu hoặc interface cũ từ snapshot/version/backup có hiệu lực.
- Cách bật lại lịch Spark/dbt/DAG và xác nhận schema, chất lượng, quyền truy cập.
- Thời hạn mà snapshot/backup còn dùng được và RTO dự kiến theo chính sách.
- Ngưỡng dừng, chẳng hạn một dashboard quan trọng lỗi, job phụ thuộc thất bại hoặc owner xuất trình hợp đồng tiêu thụ chưa được ghi nhận.

Không hứa có thể khôi phục nếu vòng đời snapshot hoặc retention thực tế đã hết hạn.

## 11. Gắn usage vào catalog và dashboard DataOps

Trang asset nên hiển thị đủ **bằng chứng** để người xem hiểu tại sao xuất hiện nhãn “cần rà soát”:

| Trường hiển thị | Ví dụ |
|---|---|
| **Asset** | prod.sandbox.old_promo_metrics |
| **Owner** | team-growth-analytics |
| **Usage window** | 90 ngày, theo UTC |
| **Successful direct reads** | 0 |
| **Last observed read** | Không có trong cửa sổ; không suy diễn ngày dùng cuối nếu thiếu lịch sử |
| **Telemetry status** | COMPLETE, kiểm tra 15/12/2026 |
| **Known downstream** | Không có consumer hoạt động đã xác minh |
| **Exceptions** | Không phát hiện hold; chờ xác nhận steward |
| **Suggested state** | NO_OBSERVED_USAGE / REVIEW_PENDING |
| **Review owner & deadline** | team-growth-analytics; ngày theo workflow |
| **Action history** | Thông báo, phê duyệt, cập nhật trạng thái |

Các biểu đồ/chỉ số vận hành hữu ích:

1. **Tỷ lệ asset quan sát đủ:** số asset có log đủ / tổng asset trong phạm vi, phân theo platform, environment và domain.
2. **Phân phối mức dùng:** số asset theo nhóm 0, 1–10, 11–100, trên 100 read trong 30/90 ngày (chỉ tính nhóm telemetry hợp lệ).
3. **Candidate funnel:** số asset phát hiện → cần owner rà soát → được phê duyệt → đã deprecate → đã retire; theo dõi cả các trường hợp được giữ.
4. **Bảo vệ downstream:** số ứng viên có dependency đang hoạt động hoặc unknown.
5. **Chi phí tiết kiệm thực tế:** chênh lệch chi phí vận hành sau deprecation so với baseline tương đương, loại trừ thay đổi workload không liên quan.
6. **Tín hiệu sự cố sau thay đổi:** failed read, query error, job failure, rollback và phản hồi consumer.

Không sử dụng “số bảng đã xóa” làm KPI duy nhất. Cách làm đó có thể tạo động lực xóa tài sản mà chưa xác minh tác động.

### 11.1. Cảnh báo và điều phối

Ví dụ một cảnh báo mang tính **đề xuất rà soát**:

> Asset **prod.sandbox.old_promo_metrics** không có sự kiện READ_SUCCESS được quan sát trong 90 ngày; telemetry được xác nhận đủ. Hệ thống hiện chưa ghi nhận consumer downstream hoạt động. Đề nghị owner kiểm tra mục đích lưu giữ, lịch sử sử dụng theo mùa vụ và phản hồi trước khi đổi trạng thái vòng đời.

Thông báo phải có **liên kết hồ sơ bằng chứng** và ghi nguồn dữ liệu, ngưỡng, lần tính toán. Không diễn đạt thành “dataset này chắc chắn vô dụng”.

## 12. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách xử lý |
|---|---|---|
| Đếm mọi query chứa tên bảng | SQL text có comment, alias, dynamic SQL; trùng tên hoặc không thực sự đọc | Dùng object-level access metadata nếu có; chỉ parser đã kiểm chứng mới hỗ trợ khi thiếu nguồn |
| Tính metadata lookup là read | Khảo sát schema bị hiểu thành nhu cầu dữ liệu | Tách **METADATA_LOOKUP** khỏi **READ_SUCCESS** |
| Bỏ qua service accounts | Một tài khoản chung che giấu nhiều consumer thật | Nối BI app/client/workflow ID, giữ rõ độ bất định |
| Đếm WRITE/compaction/backup là tiêu thụ | Bảng được bảo trì sẽ luôn có “usage” giả | Lưu event_type và role đọc/ghi |
| Không xét lineage | Xóa upstream của model/dashboard đang hoạt động | Kiểm tra downstream và lịch chạy thực tế |
| Dùng 30 ngày cho workload cuối năm | Gắn nhầm báo cáo chỉ chạy một lần/năm | Cấu hình ngưỡng theo chu kỳ và loại tài sản |
| Không phân biệt “không log” với “không read” | Collector hỏng tạo ứng viên giả | Đưa coverage status vào mọi phép tính |
| So sánh usage test/dev với production | Nhiễu môi trường và phân loại sai | Tách platform/environment và mục tiêu đo |
| Bỏ qua data sharing/export | Dữ liệu được dùng ngoài warehouse audit | Tích hợp API/export/access registry |
| Xóa ngay sau khi gắn “unused” | Mất phụ thuộc ẩn, không kịp phục hồi | Deprecation, phê duyệt, giám sát, restore |

### 12.1. Khó khăn kỹ thuật thực tế

**Log retention:** hệ nguồn có thể chỉ lưu ngắn hạn; muốn phân tích dài hơn cần ingest theo lịch vào kho audit riêng được quản trị và giữ trong thời hạn cho phép.

**Chi phí thu thập:** không phải nguồn log nào cũng miễn phí. Cần chọn trường tối thiểu, phân vùng theo event time, xử lý tăng dần bằng watermark, giảm truy vấn scan lặp, và cân nhắc materialized summary.

**Late arrival và deduplication:** event gửi muộn khiến số liệu của hôm qua thay đổi. Thiết kế upsert bằng event key ổn định và cửa sổ xử lý lại ngắn theo độ trễ quan sát thực tế.

**Schema drift:** khi bảng được rename, di chuyển hoặc thay object ID, cần alias và lịch sử định danh; nếu không, số liệu sử dụng bị chia đôi và dễ xuất hiện “asset mới chưa dùng”.

**False positives do cache:** dashboard vẫn phục vụ từ cache khi không có query; cần dùng cả BI view/refresh audit và hiểu thời hạn dữ liệu cache.

**Privacy:** tránh hiển thị query text chứa literal nhạy cảm cho mọi người có quyền mở catalog; ưu tiên aggregate theo asset/consumer và áp dụng phân quyền lên telemetry.

## 13. Bài thực hành: xây bộ phân loại dataset chưa có tín hiệu tiêu thụ

**Bối cảnh:** Một nhóm đang vận hành lakehouse với Spark cho bronze/silver, dbt cho gold, BI dashboard, API và một số job streaming. Catalog đã có owner, qualified name, lineage và trạng thái vòng đời. Nhóm muốn giảm các dataset cũ nhưng phải giữ an toàn cho báo cáo quan trọng, job cuối kỳ và yêu cầu retention.

**Dữ kiện giả định:**

| Asset | Read thành công 90 ngày | Coverage | Downstream và bối cảnh |
|---|---:|---|---|
| **gold.daily_orders** | 65 | Đủ 180 ngày | Dashboard hoạt động hằng tuần |
| **silver.order_events** | 0 trong warehouse log | Đủ cho warehouse, thiếu Spark file read | Input của mô hình gold đang chạy |
| **gold.old_campaign** | 0 | Đủ 180 ngày ở mọi đường tiêu thụ đã biết | Owner nói chiến dịch dừng, chưa có xác nhận retention |
| **audit.annual_snapshot** | 0 | Đủ 180 ngày | Báo cáo kiểm toán năm và bắt buộc lưu |
| **raw.partner_feed** | 0 | Chỉ đủ 14 ngày | API collector mới cấu hình |

**Yêu cầu:**

1. Thiết kế tối thiểu các trường trong **asset_usage_events**, **telemetry_coverage** và quan hệ **asset_dependencies** để trả lời “ai đọc, lúc nào, qua đường nào và có đủ log không?”.
2. Phân loại từng asset thành **ACTIVE_OBSERVED**, **NO_OBSERVED_USAGE**, **INSUFFICIENT_OBSERVABILITY**, **PROTECTED_OR_REQUIRED** hoặc **DEPRECATION_CANDIDATE**; giải thích sự khác nhau giữa bằng chứng và đề xuất.
3. Chỉ ra vì sao **silver.order_events** có thể bị gắn nhầm “không dùng” và cần bổ sung telemetry nào.
4. Xây luồng rà soát **gold.old_campaign**: xác minh retention, lineage, chủ sở hữu, thời gian thông báo, bước deprecate và điều kiện rollback.
5. Đề xuất hai metric cấp catalog để kiểm tra chất lượng quy trình phát hiện unused, ghi rõ mẫu số.

### Gợi ý tự đối chiếu

- **gold.daily_orders** có READ thành công, nên là **ACTIVE_OBSERVED**.
- **silver.order_events** có dependency thực; warehouse audit không bao phủ Spark file read, nên cần hoàn thiện **observability** và tránh đề xuất xóa.
- **gold.old_campaign** có tín hiệu **NO_OBSERVED_USAGE** đủ quan sát; chỉ trở thành **DEPRECATION_CANDIDATE** sau khi xác minh owner, retention, consumer và phê duyệt.
- **audit.annual_snapshot** cần được bảo vệ theo yêu cầu lưu trữ; 180 ngày chưa đủ phản ánh chu kỳ một năm.
- **raw.partner_feed** thiếu dữ liệu quan sát; phải xử lý collector, không tự suy “không ai dùng”.
- Metric khả dụng: **telemetry coverage = asset có log đủ / tổng asset production thuộc phạm vi** và **confirmed candidate rate = ứng viên được owner xác minh / tổng ứng viên đã gửi rà soát**; muốn so sánh cần định nghĩa rõ thời kỳ, trạng thái đã xử lý và số trường hợp chưa phản hồi.

## 14. Checklist triển khai trong dự án

Trước khi để một dataset hiện trạng thái **“có thể ngừng cung cấp”**, xác minh:

- [ ] Asset có ID ổn định, môi trường và qualified name đúng; các lần đổi tên được liên kết lịch sử.
- [ ] Độ phủ log đủ **cả thời lượng và đường truy cập** liên quan; collector không có sự cố chưa giải quyết.
- [ ] Đã tách read thành công với failed read, write, maintenance, metadata lookup và health check.
- [ ] Đã xét người dùng thực, tài khoản dịch vụ, BI cache, API/export, Spark, dbt và streaming.
- [ ] Lineage trực tiếp và bắc cầu đã được kiểm tra; dependency lỗi thời được đánh dấu thay vì xóa âm thầm.
- [ ] Đã đối chiếu mùa vụ, báo cáo cuối kỳ, DR/backup, hợp đồng tiêu thụ và retention/legal hold.
- [ ] Owner kỹ thuật cùng steward nghiệp vụ xác nhận phương án và cách thông báo.
- [ ] Có kế hoạch deprecation, khoảng giám sát, điều kiện rollback và khả năng phục hồi.
- [ ] Catalog ghi lý do, nguồn bằng chứng, mốc đo, người phê duyệt và ngày rà soát kế tiếp.

## 15. Tổng kết kiến thức

**Theo dõi mức sử dụng dataset** là bài toán kết hợp **observability, metadata, lineage và quản trị vòng đời**. Audit log đo hoạt động đọc trực tiếp; BI, Spark, streaming, API và data product contract làm rõ tiêu thụ ở những đường truy cập khác; catalog là nơi gắn các tín hiệu với asset, owner, business meaning và chính sách.

Chỉ số bằng 0 là **đầu mối để điều tra**, không phải lệnh xóa. Quy trình vận hành tốt luôn ghi **cửa sổ đo, độ phủ telemetry, các consumer gián tiếp, ngoại lệ nghiệp vụ, quyết định có người phê duyệt và phương án khôi phục**. Đây là cách giảm tài sản dữ liệu không cần thiết trong data warehouse/lakehouse mà vẫn bảo toàn độ tin cậy cho pipeline batch/streaming và người dùng cuối.
