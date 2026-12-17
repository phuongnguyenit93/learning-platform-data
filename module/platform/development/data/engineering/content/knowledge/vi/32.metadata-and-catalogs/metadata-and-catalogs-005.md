# Thu thập metadata từ nguồn, pipeline và công cụ phục vụ dữ liệu

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt metadata của **nguồn dữ liệu**, **quá trình xử lý** và **lớp phục vụ dữ liệu**, đồng thời chọn nơi thu thập đáng tin cậy cho từng loại.
2. Thiết kế cách lấy metadata bằng quét định kỳ, API, artifact và sự kiện vận hành cho hệ thống xử lý theo lô hoặc thời gian thực.
3. Chuẩn hóa định danh, hợp nhất bản ghi và nối quan hệ lineage giữa PostgreSQL, Kafka, Spark, lakehouse, dbt, bộ điều phối và công cụ BI.
4. Xử lý metadata đến muộn, trùng lặp, thiếu hoặc mâu thuẫn; theo dõi độ phủ, độ mới và khả năng truy vết.
5. Đề xuất một quy trình thu thập có phân quyền và có thể vận hành trong thực tế.

## 1. Metadata là gì và vì sao phải thu thập từ nhiều phía?

Trong Data Engineering, ta thiết kế kho dữ liệu hoặc kiến trúc lakehouse, xây dựng luồng thu thập và biến đổi dữ liệu theo lô hay thời gian thực, điều phối tác vụ, kiểm tra chất lượng và theo dõi nguồn gốc dữ liệu. Để vận hành các luồng này bằng Spark, dbt và các công cụ DataOps, cần biết **dữ liệu nào đang tồn tại, được tạo như thế nào, có thể tin cậy đến đâu và ai chịu trách nhiệm**. Những câu trả lời ấy nằm trong metadata.

**Metadata** là thông tin mô tả tài sản dữ liệu và hoạt động xung quanh nó; metadata không đồng nghĩa với toàn bộ bản ghi nghiệp vụ. Ví dụ, catalog có thể biết bảng public.orders có cột amount kiểu NUMERIC(12,2), nhưng không cần sao chép tất cả đơn hàng.

| Nhóm metadata | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| Kỹ thuật (technical) | Tài sản nào, nằm ở đâu, cấu trúc ra sao? | Database, schema, bảng, topic, tên cột, kiểu dữ liệu, khóa, định dạng Parquet, partition |
| Nghiệp vụ (business) | Dữ liệu mang ý nghĩa gì và ai phụ trách? | Mô tả “doanh thu ghi nhận”, glossary, domain, data owner, nhãn nhạy cảm |
| Vận hành (operational) | Pipeline vừa chạy ra sao? | DAG/task, run ID, trạng thái, thời điểm bắt đầu/kết thúc, số bản ghi, thời gian trễ |
| Nguồn gốc (lineage) | Đầu ra phụ thuộc đầu vào nào? | public.orders → silver.orders → mart.daily_revenue; quan hệ cột amount → total_revenue |
| Chất lượng và quản trị | Dữ liệu có đạt cam kết và chính sách không? | Kết quả kiểm tra not_null, uniqueness, freshness, SLA/SLO, phân loại PII, quyền truy cập |
| Sử dụng (usage) | Tài sản đang phục vụ ai, ứng dụng nào? | Dashboard, báo cáo phụ thuộc, lượt truy vấn tổng hợp, mức độ sử dụng |

Một nguồn riêng lẻ không thể cung cấp đủ tất cả nhóm trên:

- Database nắm cấu trúc bảng hiện tại, nhưng thường không biết một dashboard dùng bảng ấy.
- Bộ điều phối như Airflow nắm trạng thái task, nhưng tên task chưa chứng minh task thực sự đọc/ghi dataset nào.
- dbt nắm quan hệ giữa model, source, test và mô tả khai báo; kết quả một lần chạy phải lấy thêm từ artifact vận hành.
- Spark hoặc engine xử lý nắm những dataset thực sự được đọc/ghi khi chạy nếu được instrument hoặc quan sát phù hợp.
- Công cụ BI nắm dashboard, chart, semantic model, người sở hữu và các phụ thuộc ở lớp tiêu thụ.

Vì vậy, catalog đáng tin cậy phải **gom chứng cứ từ nhiều nguồn**, lưu xuất xứ và thời điểm quan sát của từng thông tin, rồi hợp nhất thành góc nhìn thống nhất. Metadata còn thay đổi theo thời gian: schema có thể được sửa dù pipeline chưa chạy; một lần chạy có thể thất bại dù cấu hình DAG chưa đổi.

## 2. Xác định nguồn metadata cần thu thập

### 2.1. Cơ sở dữ liệu quan hệ và hệ thống giao dịch

Với PostgreSQL, MySQL, SQL Server và các hệ quản trị khác, collector thường đọc system catalog hoặc INFORMATION_SCHEMA qua kết nối **chỉ đọc**. Các trường phổ biến gồm:

- Định danh server/instance, database, schema, table/view.
- Danh sách cột, thứ tự cột, kiểu dữ liệu, nullability, default.
- Khóa chính, khóa ngoại, constraint, index và mô tả nếu hệ quản trị hỗ trợ.
- Thời điểm thay đổi schema khi có nguồn ghi nhận đáng tin; thống kê dung lượng hoặc số dòng nếu được phép.
- Quyền truy cập và người sở hữu kỹ thuật; **business owner** có thể phải đến từ registry quản trị riêng.

Ví dụ truy vấn cấu trúc cột bảng public.orders:

~~~sql
SELECT
    table_catalog,
    table_schema,
    table_name,
    column_name,
    ordinal_position,
    data_type,
    is_nullable
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'orders'
ORDER BY ordinal_position;
~~~

Để lấy khóa, cần hỏi thêm catalog hoặc các bảng constraint tương ứng; kết quả truy vấn cột ở trên **chưa đủ** để kết luận một cột là khóa chính.

~~~sql
SELECT
    tc.table_schema,
    tc.table_name,
    kcu.column_name,
    tc.constraint_type
FROM information_schema.table_constraints AS tc
JOIN information_schema.key_column_usage AS kcu
  ON tc.constraint_catalog = kcu.constraint_catalog
 AND tc.constraint_schema = kcu.constraint_schema
 AND tc.constraint_name = kcu.constraint_name
 AND tc.table_name = kcu.table_name
WHERE tc.table_schema = 'public'
  AND tc.table_name = 'orders'
  AND tc.constraint_type IN ('PRIMARY KEY', 'FOREIGN KEY');
~~~

**Giới hạn:** quyền đọc catalog có thể chỉ hiển thị các object mà tài khoản được cấp phép. Metadata lấy từ database phản ánh cấu trúc đang được database nhìn thấy; nó chưa nói cột có thực sự được pipeline downstream sử dụng hay không. Nếu connector bị thiếu quyền, phải ghi tình trạng “không quan sát được”, tránh diễn giải thành “tài sản không tồn tại”.

### 2.2. Hệ thống sự kiện, message broker và nguồn CDC

Với Kafka cùng Schema Registry, các thông tin hữu ích là tên topic, partition, schema subject/version, định dạng Avro/Protobuf/JSON Schema, compatibility policy và mô tả quan hệ producer/consumer nếu có nguồn cung cấp. Với CDC, có thể bổ sung database/table gốc, cách ánh xạ topic, trạng thái connector và watermark hoặc offset vận hành.

Cần phân biệt:

- **Schema đăng ký:** hợp đồng cấu trúc của message ở một version.
- **Event thực tế:** message hoặc transaction đã được phát ra.
- **Luồng dữ liệu:** quan hệ producer → topic → consumer; không phải mọi quan hệ này đều suy ra được chỉ từ Schema Registry.

Thay đổi version schema có thể là tín hiệu cảnh báo drift nhanh hơn lịch quét catalog định kỳ. Tuy nhiên, topic còn tồn tại không chứng minh đang có dữ liệu mới, và offset mới không tự chứng minh dữ liệu downstream đã được commit thành công.

### 2.3. Object storage và bảng trong lakehouse

Với S3 hoặc object storage tương đương, có thể thu thập bucket/prefix, object metadata, định dạng, thời điểm sửa và partition thể hiện trong đường dẫn. Không nên suy luận đầy đủ schema logic chỉ từ tên file.

Với bảng Iceberg, Delta Lake hoặc catalog như Hive Metastore/Glue, ưu tiên metadata ở **table catalog/transaction log** khi thích hợp: schema, partition spec, table properties, snapshot/version và location. Những thông tin này gần với cấu trúc bảng logic hơn một phép liệt kê file riêng lẻ. Cần xác định rõ catalog nào đang quản lý bảng để không tạo hai asset khác nhau chỉ vì cùng bảng xuất hiện qua nhiều đường truy cập.

### 2.4. API và nguồn ngoài

Đối với REST/GraphQL, thông tin có thể đến từ OpenAPI/GraphQL schema, tài liệu hợp đồng, catalog của nhà cung cấp, header phiên bản và log thực thi được cho phép. Schema tài liệu là **điều được công bố**, còn payload trong thực tế có thể khác. Nếu cần profiling dữ liệu để xác nhận, phải giới hạn mẫu, quyền và xử lý dữ liệu nhạy cảm theo chính sách.

## 3. Thu thập từ pipeline xử lý và điều phối

Metadata pipeline thường có hai lớp bổ sung nhau:

- **Thiết kế/khai báo (design-time):** pipeline được cấu hình để làm gì, quan hệ phụ thuộc dự kiến là gì.
- **Thực thi (run-time):** một lần chạy cụ thể đã bắt đầu, kết thúc, thất bại, đọc/ghi những tài sản nào và có chất lượng ra sao.

| Thành phần | Có thể lấy gì? | Nguồn thu thập | Điểm cần thận trọng |
| --- | --- | --- | --- |
| Airflow hoặc orchestrator | DAG, task, dependency, lịch, run ID, trạng thái, retry, thời lượng | API, metadata database có quyền phù hợp, sự kiện/integration | Task dependency không tự động là dataset lineage |
| Spark | Job/application, input/output được quan sát, thời gian, lỗi, thống kê khi có instrument | Event listener, integration OpenLineage, thông tin engine | SQL động/UDF hoặc thao tác ngoài engine có thể không suy ra đủ lineage |
| dbt | Model/source/seed/snapshot, ref/source dependencies, mô tả, test và kết quả build | manifest.json, run_results.json, sources.json khi chạy freshness, catalog.json khi sinh docs | Artifact phụ thuộc lệnh chạy và phiên bản dbt; không giả định file nào cũng có |
| Kafka Connect / CDC | Connector, task, trạng thái, cấu hình nguồn/đích đã lọc bí mật, offset | Connector API, metrics, sự kiện | Offset và trạng thái connector không tương đương tính đúng của bảng đích |
| Công cụ kiểm tra dữ liệu | Test definition, kết quả, tỷ lệ lỗi, thời điểm đánh giá | Artifact/test API hoặc sự kiện | Test “pass” tại một thời điểm không bảo đảm các lần cập nhật sau |

### 3.1. dbt: phối hợp metadata khai báo và kết quả chạy

Trong dbt, file manifest.json thể hiện đồ thị các node và dependency đã parse/compile, có thể mang mô tả và metadata tùy cách cấu hình. File run_results.json cung cấp thông tin kết quả thực thi cho các node trong lần lệnh tương ứng. Với kiểm tra freshness của source, có thể dùng artifact sources.json khi được tạo; catalog.json xuất hiện trong quy trình tạo docs phù hợp.

Ví dụ:

- Source khai báo: app.orders.
- Model: stg_orders sử dụng source('app', 'orders').
- Model: fct_daily_revenue sử dụng ref('stg_orders').
- Test: not_null trên fct_daily_revenue.order_date.

Từ manifest có thể suy ra đường phụ thuộc khai báo source → stg_orders → fct_daily_revenue. Muốn biết lần build gần nhất của fct_daily_revenue có thành công, cần kết quả chạy và thời điểm tương ứng. Muốn xác định dữ liệu của dashboard đã mới, còn cần quan sát dữ liệu đầu ra và lớp phục vụ.

**Không đánh đồng:** “model tồn tại trong manifest” với “model đã được build thành công”, hoặc “test có khai báo” với “test đã chạy và pass”.

### 3.2. Spark và OpenLineage: chứng cứ thực thi

OpenLineage là một mô hình/sự kiện mở để biểu diễn job, run, input và output dataset. Tích hợp tương ứng có thể phát event START, COMPLETE, FAIL cùng các facet bổ sung schema, thống kê hoặc thông tin thực thi.

Ví dụ event **minh họa rút gọn** cho một lần Spark ghi bảng silver.orders sau khi hoàn tất thành công. Giá trị namespace, tên và producer ở đây là ví dụ; triển khai thật phải dùng định danh ổn định và kiểm tra payload theo phiên bản đặc tả mà hệ thống chọn.

~~~json
{
  "eventType": "COMPLETE",
  "eventTime": "2026-12-16T01:05:00Z",
  "producer": "https://example.org/metadata-emitter/spark",
  "run": {
    "runId": "1a1df1ae-0cbd-4fd0-b9bc-04defeb43731"
  },
  "job": {
    "namespace": "spark-prod",
    "name": "orders_cleaning"
  },
  "inputs": [
    {
      "namespace": "iceberg://lakehouse-prod",
      "name": "bronze.orders_cdc"
    }
  ],
  "outputs": [
    {
      "namespace": "iceberg://lakehouse-prod",
      "name": "silver.orders"
    }
  ]
}
~~~

Khi thu nhận, hệ thống có thể tạo hoặc cập nhật các entity Job, Run, Dataset cùng các cạnh “job đọc dataset” và “job ghi dataset”. Với lần chạy này, có chứng cứ cho liên kết bronze.orders_cdc → orders_cleaning → silver.orders. Không nên tạo cạnh mức cột từ event trên vì payload **không mang** chứng cứ cột nguồn nào tạo cột đích nào.

Trong hệ thống streaming, một job có thể chạy lâu và liên tục nhận message. Thiết kế thu thập cần ghi rõ kỳ báo cáo, checkpoint, offset/watermark quan sát, và thời điểm dữ liệu được commit; không lấy một event START làm bằng chứng đầu ra đã sẵn sàng.

### 3.3. Pipeline tùy biến và công cụ phục vụ dữ liệu

Với script hoặc service tùy biến, có thể bổ sung instrumentation ở các ranh giới đọc/ghi, phát metadata khi commit thành công và ghi run ID để đối chiếu log. Nếu chỉ có câu lệnh SQL, parser có thể suy ra quan hệ tĩnh, nhưng SQL động, UDF và các đường truy cập ngoài parser có thể tạo lỗ hổng lineage.

Ở lớp phục vụ, connector đến BI/semantic layer nên lấy dashboard, chart/report, dataset hoặc model được tham chiếu, business owner và thông tin usage tổng hợp nếu được phép. Khi ghép lineage, đầu cuối thường là **dashboard/metric**, giúp đánh giá một thay đổi upstream sẽ ảnh hưởng người dùng nào. Cần tránh thu thập chi tiết truy vấn cá nhân hoặc tên người dùng vượt quá mục đích quản trị.

## 4. Các cách thu thập metadata

| Cơ chế | Phù hợp | Ưu điểm | Rủi ro/hạn chế |
| --- | --- | --- | --- |
| **Pull/snapshot** | Catalog database, bảng lakehouse, dashboard API | Khôi phục trạng thái tổng thể, dễ đối chiếu và phát hiện asset mới | Có độ trễ theo chu kỳ; có thể tốn tài nguyên; cần quyền quét |
| **Push/event** | Job run, schema change, data quality event | Gần thời gian thực, giữ ngữ cảnh lần chạy | Event có thể mất, trùng, đến sai thứ tự; cần cơ chế retry |
| **Artifact ingestion** | dbt manifest, run_results, tài liệu cấu hình được xuất | Có cấu trúc rõ, thuận tiện gắn build/version | Có thể lỗi thời hoặc thiếu nếu bước tạo artifact chưa chạy |
| **API/integration** | Orchestrator, BI, Schema Registry, warehouse | Dùng giao diện hệ thống công bố | Rate limit, pagination, thay đổi API, quyền truy cập |
| **Hybrid** | Hệ thống sản xuất có batch và streaming | Snapshot để đối soát, event để cập nhật nhanh | Cần chuẩn hóa ID và giải quyết mâu thuẫn |

Một thiết kế thực tế thường lấy **snapshot định kỳ + event có tính cập nhật**. Ví dụ: mỗi 15 phút đọc schema database phục vụ một hệ thống vừa; nhận sự kiện run ngay khi hoàn tất; mỗi ngày đối soát toàn bộ inventory. Đây là **tham số minh họa**, không phải tần suất mặc định cho mọi môi trường. Cần chọn dựa trên tốc độ thay đổi, SLA, chi phí và giới hạn truy cập.

Với mỗi connector, xác định trước:

1. **Phạm vi:** environment, instance, catalog/database/schema, dự án, job hoặc workspace.
2. **Quyền:** account chỉ đọc và các quyền bổ sung thực sự cần thiết; cơ chế lưu secret.
3. **Đơn vị thu thập:** schema snapshot, event, artifact hay API page.
4. **Khóa đối soát:** định danh asset, version/cursor, run ID hoặc event ID.
5. **Chính sách retry:** timeout, backoff, phân trang và chống trùng.
6. **Độ mới cam kết:** thời hạn metadata phải xuất hiện và ngưỡng cảnh báo.
7. **Bảo mật:** dữ liệu nào được phép xuất sang catalog, field nào cần che hoặc loại bỏ.

## 5. Kiến trúc thu thập và chuẩn hóa

Một kiến trúc triển khai tối thiểu có thể chia thành các bước sau:

~~~mermaid
flowchart LR
    A["DB / Lakehouse / Registry"] --> B["Snapshot & API collectors"]
    C["Airflow / Spark / dbt / Quality / BI"] --> D["Events & artifact ingestion"]
    B --> E["Raw metadata + provenance"]
    D --> E
    E --> F["Validate, normalize, resolve IDs"]
    F --> G["Metadata store + lineage graph"]
    G --> H["Catalog search / API"]
    G --> I["Impact analysis / quality / alerts"]
    G --> J["Governance / ownership"]
~~~

**Raw metadata** nên giữ bản gốc hoặc tham chiếu đến artifact gốc kèm nguồn và thời điểm, để có thể tái xử lý khi mapping thay đổi. Sau đó mới chuyển đổi thành mô hình chung. Một hệ thống catalog có thể dùng storage, search index và graph khác nhau; bài học tập trung vào yêu cầu logic chứ không ép chọn sản phẩm cụ thể.

### 5.1. Thiết kế entity và quan hệ

Các entity quan trọng thường gồm:

- **Dataset/Table/Topic/File collection:** tài sản mang hoặc nhóm dữ liệu.
- **Field/Column:** thành phần schema của tài sản.
- **Job/Pipeline** và **Run:** định nghĩa xử lý và một lần thực thi cụ thể.
- **Dashboard/Report/Metric:** lớp tiêu thụ hoặc semantic layer.
- **Owner/Team, Glossary term, Policy, Quality test:** ngữ cảnh quản trị.

Các quan hệ có ý nghĩa khác nhau: job **READS** dataset, job **WRITES** dataset, model **DEPENDS_ON** source, dashboard **CONSUMES** dataset, team **OWNS** asset, test **ASSERTS** dataset/field. Không nên biến tất cả thành một loại cạnh “phụ thuộc” rồi mất ngữ nghĩa.

**Lineage mức dataset** chỉ nói đầu ra phụ thuộc đầu vào. **Lineage mức cột** cần thêm biểu thức hoặc chứng cứ, chẳng hạn silver.orders.amount → mart.daily_revenue.total_revenue qua SUM(amount) sau lọc, group và logic nghiệp vụ. Nếu connector không xác minh được mapping cột, hãy đánh dấu trạng thái “unknown” thay vì suy diễn.

### 5.2. Định danh ổn định để nối metadata

Tên “orders” không đủ phân biệt các bảng ở production, staging hoặc các database khác nhau. Một ID nội bộ minh họa có thể là:

- dataset://prod/postgres/sales-prod/sales/public/orders
- dataset://prod/iceberg/lakehouse/bronze/orders_cdc
- dataset://prod/iceberg/lakehouse/silver/orders
- dataset://prod/warehouse/analytics/mart/daily_revenue

Đây là **quy ước minh họa của hệ thống nội bộ**, không phải một chuẩn URI bắt buộc. ID thực tế cần bao gồm đủ platform, environment, instance/catalog và namespace; xử lý identifier có phân biệt chữ hoa/thường theo semantics của nguồn. Khi nhận OpenLineage, có thể ánh xạ cặp dataset namespace + name sang ID nội bộ bằng quy tắc đã công bố.

Cần lưu **alias** khi một asset có nhiều tên truy cập (ví dụ một bảng Iceberg được công bố qua nhiều query engine). Chỉ hợp nhất khi có chứng cứ cùng đối tượng, chẳng hạn catalog ID/table UUID hoặc ánh xạ quản trị được duyệt; trùng tên không phải chứng cứ.

### 5.3. Chuẩn hóa nhưng giữ xuất xứ

Ví dụ một bản ghi canonical sau khi kết hợp schema nguồn với registry owner:

~~~json
{
  "asset_id": "dataset://prod/postgres/sales-prod/sales/public/orders",
  "kind": "dataset",
  "observed_at": "2026-12-16T01:00:00Z",
  "source_schema": {
    "system": "postgres",
    "collector": "pg-schema-collector",
    "columns": [
      {
        "name": "amount",
        "type": "NUMERIC(12,2)",
        "nullable": false
      }
    ]
  },
  "business_owner": {
    "value": "commerce-analytics",
    "source": "stewardship-registry"
  }
}
~~~

Không được tạo business owner từ tên database nếu chưa có quy tắc quản trị đáng tin. Đối với thuộc tính có thể xung đột, nên gắn **nguồn dữ liệu**, **thời điểm hiệu lực/quan sát**, **phiên bản** và trạng thái xác minh. Ví dụ: kiểu cột ưu tiên system catalog hoặc transaction log của bảng; owner nghiệp vụ ưu tiên registry stewardship; trạng thái run ưu tiên sự kiện/log thực thi; mô tả có thể lấy từ glossary đã duyệt.

Trường hợp catalog cho biết cột amount là NUMERIC nhưng một artifact cũ lại chứa VARCHAR, hệ thống không nên ghi đè theo thứ tự nhận ngẫu nhiên. Cần đối chiếu mốc thời gian, môi trường và nguồn có thẩm quyền rồi đánh dấu drift hoặc artifact lỗi thời.

### 5.4. Thời điểm và phiên bản phải minh bạch

Bốn loại thời điểm thường khác nhau:

- **effective_at:** thay đổi bắt đầu có hiệu lực tại nguồn, nếu biết.
- **observed_at:** collector nhìn thấy thông tin lần đầu hoặc lần cập nhật đó.
- **event_time/run_time:** sự kiện vận hành xảy ra ở hệ thống phát.
- **ingested_at:** hệ thống metadata tiếp nhận bản ghi.

Không giả định đồng hồ các hệ thống đồng bộ tuyệt đối. Với event đến trễ, giữ lịch sử và đánh giá version/time đáng tin; không thay thế trạng thái mới bằng snapshot cũ chỉ vì nó đến sau.

## 6. Ví dụ xuyên suốt: đơn hàng từ PostgreSQL đến dashboard

Giả sử một nền tảng thương mại có luồng sau:

~~~mermaid
flowchart LR
    P["PostgreSQL: public.orders"] --> K["Kafka: cdc.public.orders"]
    K --> B["Iceberg: bronze.orders_cdc"]
    B --> S["Spark: silver.orders"]
    S --> M["dbt: mart.daily_revenue"]
    M --> V["BI: Revenue dashboard"]
~~~

Phần dữ liệu được thiết kế như sau:

- PostgreSQL **sales-prod**, database sales, schema public, bảng orders có các cột order_id BIGINT, customer_id BIGINT, amount NUMERIC(12,2), updated_at TIMESTAMPTZ.
- CDC gửi thay đổi sang topic cdc.public.orders; connector nạp bản ghi vào bảng Iceberg bronze.orders_cdc.
- Spark làm sạch, deduplicate theo khóa và tạo silver.orders.
- dbt tính mart.daily_revenue theo ngày từ silver.orders; biểu thức tổng doanh thu dùng SUM(amount) sau các bộ lọc nghiệp vụ.
- Revenue dashboard trong công cụ BI đọc dữ liệu ở mart.daily_revenue.
- Airflow có thể điều phối công việc Spark và dbt theo lô lúc 01:00 UTC; nhánh CDC có thể chạy liên tục. Thời điểm lịch chạy không phải bằng chứng dữ liệu đã hoàn tất.

**Nguồn metadata cần kết hợp:**

| Tài sản/sự kiện | Nguồn thu thập phù hợp | Bằng chứng mong đợi |
| --- | --- | --- |
| public.orders | PostgreSQL system catalog | Tên bảng, schema, cột, kiểu dữ liệu, constraints |
| cdc.public.orders | Kafka/Schema Registry và cấu hình connector đã lọc secret | Topic, schema version, mapping từ nguồn CDC nếu có |
| bronze.orders_cdc | Iceberg catalog và event của ingestion | Định danh bảng, schema/snapshot, job thực sự ghi vào bảng |
| silver.orders | Iceberg catalog + Spark/OpenLineage | Schema đầu ra, run, input bronze và output silver |
| mart.daily_revenue | Warehouse catalog + dbt artifacts | Model dependency, test khai báo, trạng thái build |
| Revenue dashboard | BI API/semantic metadata | Dashboard ID, nguồn dữ liệu tham chiếu, owner |

Tại catalog, người dùng có thể tìm “daily revenue”, xem owner, schema, lịch sử run, test gần nhất và bấm lần ngược về bảng orders. Nếu một pipeline chưa phát lineage hoặc connector không truy cập được BI API, catalog phải biểu diễn phần **thiếu chứng cứ**, thay vì tự dựng một chuỗi hoàn chỉnh.

### Ví dụ phân tích tác động của schema drift

Giả sử team nguồn dự kiến đổi amount từ NUMERIC(12,2) sang VARCHAR. Collector PostgreSQL phát hiện schema thay đổi, trong khi dbt model vẫn dùng SUM(amount).

1. Tạo sự kiện schema drift cho public.orders với giá trị cũ, mới, thời điểm và nguồn quan sát.
2. Tìm các downstream asset dựa trên lineage có chứng cứ: topic/bronze, silver, model daily_revenue và dashboard.
3. Xác định điểm rủi ro: phép chuyển kiểu trong Spark hoặc SUM trong dbt có thể lỗi hoặc đổi ý nghĩa; **chưa kết luận sẽ lỗi** nếu chưa xem logic chuyển đổi.
4. Gửi cảnh báo cho owner liên quan, đính kèm lineage và version. Sau run, nối kết quả test/build thực tế vào cùng lịch sử.

Điều này minh họa giá trị của metadata: schema snapshot cho biết **điều gì đã đổi**, lineage cho biết **có thể ảnh hưởng ở đâu**, còn run/test result cho biết **điều gì thực sự đã xảy ra**.

## 7. Làm cho quá trình thu thập đáng tin cậy

### 7.1. Idempotency, retry và event đến sai thứ tự

Collector phải chịu được network timeout và việc một event được gửi lại. Nên có khóa hoặc fingerprint ổn định gồm định danh producer, loại asset/event, run ID, mốc thời gian hoặc event ID khi có. **Chỉ dùng run ID + event type có thể chưa đủ**, vì một run có thể phát nhiều event cùng loại. Lưu payload gốc hoặc checksum giúp nhận diện bản lặp.

Quy trình thường gồm: validate payload → lưu raw → nhận diện duplicate → chuẩn hóa ID → cập nhật snapshot/graph theo version → ghi chỉ số ingest. Với event FAIL đến sau COMPLETE, không thể mặc nhiên coi FAIL là trạng thái mới nhất; phải xem cùng run hay run khác, timestamp và semantics của producer. Retry cần backoff, dead-letter hoặc hàng đợi lỗi có thể xử lý lại.

### 7.2. Phát hiện tài sản bị xóa hoặc đổi tên

Khi quét snapshot không thấy bảng cũ, nguyên nhân có thể là bảng đã bị xóa, rename, quyền collector bị thay đổi hoặc job quét thiếu trang dữ liệu. Không xóa ngay khỏi catalog chỉ vì một lần quét thiếu kết quả. Nên đánh dấu “missing/unverified”, xác minh qua lần quét toàn bộ hoặc nguồn có thẩm quyền, rồi mới tạo tombstone/đánh dấu deprecated theo chính sách. Lịch sử lineage cần được giữ để điều tra.

Với rename, giữ alias hoặc quan hệ đổi tên nếu có sự kiện/chứng cứ từ hệ thống nguồn. Nếu không, ghi nhận hai định danh cùng nghi vấn liên quan để người quản trị xem xét.

### 7.3. Theo dõi sức khỏe của chính metadata pipeline

Có thể theo dõi các chỉ số sau, luôn gắn với phạm vi và mẫu số rõ ràng:

| Chỉ số | Cách tính/diễn giải | Tác dụng |
| --- | --- | --- |
| Độ phủ asset | Số asset hợp lệ đã catalog hóa / tổng asset kỳ vọng | Phát hiện thiếu connector hoặc quyền |
| Độ phủ owner | Số asset có owner được xác minh / số asset thuộc phạm vi | Đo khả năng quy trách nhiệm |
| Độ trễ thu thập | ingested_at − event_time hoặc observed_at − effective_at, tùy nguồn | Phát hiện metadata lỗi thời; không trộn các định nghĩa thời gian |
| Độ hoàn chỉnh lineage | Số pipeline quan trọng có input/output được quan sát / số pipeline quan trọng đã kiểm kê | Tìm khoảng trống tác động downstream |
| Tỷ lệ ingest lỗi | Bản ghi lỗi / tổng bản ghi xử lý trong kỳ | Xác định lỗi connector/parser |
| Sự cố drift chưa xử lý | Số thay đổi schema còn cần xác minh | Ưu tiên điều tra |

Ví dụ, trong phạm vi 100 bảng được kiểm kê, catalog có 95 bảng truy cập và định danh hợp lệ thì độ phủ là 95%. Nhưng nếu 5 bảng còn lại là bảng nguồn cấp doanh thu cốt lõi, chỉ số tổng hợp này chưa đủ để đánh giá rủi ro. Nên bổ sung phân tầng theo mức độ quan trọng.

Một dashboard vận hành metadata tối thiểu hiển thị: thời điểm thành công cuối của từng collector, lỗi/retry, độ trễ p95, số asset mới/xóa/đổi schema, tỷ lệ entity không ghép được và số cạnh lineage thiếu chứng cứ.

### 7.4. Bảo mật và quản trị

Metadata cũng có thể nhạy cảm: tên cột tiết lộ loại thông tin cá nhân, SQL có thể chứa literal dữ liệu, mô tả dashboard có thể phản ánh kế hoạch kinh doanh, lineage có thể tiết lộ cấu trúc hệ thống. Do đó:

- Chỉ cấp quyền cần thiết; tách credential theo nguồn và môi trường, lưu trong secret manager.
- Không sao chép password, token, connection string có mật khẩu hoặc sample dữ liệu PII vào metadata store.
- Hạn chế profiling và SQL text theo chính sách; mask hoặc loại bỏ literal trước khi ghi log và catalog khi cần.
- Bảo vệ metadata API/search bằng phân quyền, phân loại và audit; việc một asset được catalog hóa không đồng nghĩa mọi người được xem mọi thuộc tính.
- Có cơ chế cập nhật, xác minh, rollback metadata sai và theo dõi ai/chương trình nào đã chỉnh sửa business metadata.

## 8. Thực hành: thiết kế một bộ thu thập metadata tối thiểu

**Bối cảnh:** dùng pipeline ở mục 6. Nhóm triển khai có quyền đọc metadata PostgreSQL, Iceberg catalog và BI API; nhận được artifact dbt cùng sự kiện Spark; có registry steward quản lý business owner. Mục tiêu là tạo catalog đủ để tìm bảng, xác minh đầu ra và phân tích tác động của thay đổi schema.

**Đầu vào giả định:**

| Thời điểm UTC | Dữ kiện nhận được |
| --- | --- |
| 01:00 | Snapshot PostgreSQL: public.orders có cột amount NUMERIC(12,2) |
| 01:05 | Event Spark COMPLETE: bronze.orders_cdc → silver.orders |
| 01:08 | dbt manifest có dependency silver.orders → mart.daily_revenue |
| 01:10 | dbt run_results ghi model mart.daily_revenue thành công |
| 01:12 | BI API ghi nhận Revenue dashboard tham chiếu mart.daily_revenue |
| 02:00 | Snapshot PostgreSQL: amount chuyển thành VARCHAR; chưa có run downstream mới |

Đây là tình huống học tập độc lập; các mốc chỉ giúp phân tích thứ tự quan sát, không phải số liệu của một hệ thống thật.

**Yêu cầu triển khai:**

1. **Khai báo phạm vi connector.** Chọn nơi đọc schema nguồn, bảng lakehouse, dbt artifacts, event Spark và BI API. Xác định cách phân quyền, lịch snapshot và cơ chế phát event.
2. **Định danh tài sản.** Thiết lập canonical ID có environment/platform/namespace cho năm dataset: bảng nguồn, topic, bảng bronze, bảng silver, mart; thêm dashboard ID và job/run ID. Khi chưa có chứng cứ nối CDC topic với bảng bronze, đánh dấu liên kết “chưa xác minh”.
3. **Chuẩn hóa và đối soát.** Lưu raw metadata cùng observed_at/ingested_at, chuyển về entity chung; giữ thông tin provenance của schema, owner, run và kết quả dbt.
4. **Dựng lineage có chứng cứ.** Nối Spark input/output từ event, dbt dependencies từ manifest, dashboard consumption từ BI API. Chỉ nối các cạnh khác khi có cấu hình hoặc runtime evidence tương ứng.
5. **Phát hiện thay đổi.** So sánh snapshot 02:00 với 01:00; ghi schema drift của amount và truy vấn downstream để lập danh sách cần kiểm tra.
6. **Đo lường.** Tính độ phủ asset theo inventory đã xác nhận, độ trễ ingest của event Spark, số cạnh chưa được xác minh và thời điểm collector chạy thành công gần nhất.

Ví dụ cấu hình **khái niệm** dưới đây minh họa cách diễn đạt phạm vi và chu kỳ; nó không phải cấu hình trực tiếp của Airflow, OpenLineage hay một sản phẩm catalog cụ thể:

~~~yaml
metadata_collection:
  sources:
    - id: sales_postgres_schema
      kind: database_snapshot
      platform: postgres
      scope: sales-prod/sales/public
      interval: 15m
      permission: read_metadata
    - id: spark_lineage
      kind: runtime_events
      producer: spark-prod
      delivery: at_least_once
    - id: dbt_artifacts
      kind: artifacts
      inputs: [manifest.json, run_results.json]
      trigger: after_build
    - id: revenue_bi
      kind: api_snapshot
      scope: revenue_workspace
      interval: 1h
  reconciliation:
    full_inventory_interval: 24h
    keep_provenance: true
~~~

**Tự đối chiếu kết quả mong đợi:**

- Catalog ghi schema lúc 01:00 và thay đổi thành VARCHAR được quan sát lúc 02:00, kèm source và thời điểm; không làm mất lịch sử NUMERIC(12,2).
- Lần Spark run lúc 01:05 có trạng thái COMPLETE và liên kết bronze → silver. Lần dbt run lúc 01:10 được ghi thành công; sự thành công đó **không chứng minh** đã tương thích với thay đổi schema lúc 02:00.
- Đường silver → mart → dashboard có chứng cứ từ dbt/BI. Việc nối public.orders → Kafka → bronze cần thêm mapping CDC/ingestion được xác minh; nếu thiếu, catalog phải hiện khoảng trống.
- Cảnh báo lúc 02:00 nêu nguy cơ SUM(amount) và những downstream asset có thể ảnh hưởng, với trạng thái “cần xác minh” cho đến khi có build/test mới.
- Những chỉ số không thể tính vì thiếu mẫu số hoặc timestamp phải hiển thị “chưa đủ dữ liệu”, không bịa thành 100% hoặc 0 phút.

## 9. Sai lầm thường gặp và nguyên tắc ghi nhớ

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ quét database rồi coi catalog là đầy đủ | Thiếu pipeline, dashboard, run, business context | Kết hợp source, artifact, runtime và BI |
| Coi dependency của DAG là lineage dữ liệu | Dựng quan hệ sai giữa dataset | Lấy input/output thực tế hoặc mapping khai báo được xác minh |
| Dựa vào tên bảng để hợp nhất asset | Trộn production với staging hoặc khác namespace | Dùng ID ổn định, alias và chứng cứ trùng đối tượng |
| Ghi đè metadata theo thứ tự ingest | Snapshot cũ có thể thay thế thông tin mới | Lưu provenance, version, thời điểm và quy tắc ưu tiên |
| Coi catalog không có asset là asset đã bị xóa | Mất dấu tài sản do lỗi quyền hoặc pagination | Đối soát inventory, xác minh và dùng tombstone có kiểm soát |
| Đánh dấu “run thành công” là “dữ liệu đúng” | Bỏ qua chất lượng, commit, freshness | Ghép trạng thái run với test, freshness và dữ liệu đầu ra |
| Đưa secrets hoặc SQL chứa literal nhạy cảm vào catalog | Rò rỉ thông tin qua metadata | Áp dụng least privilege, redact, RBAC và audit |

Một hệ thống thu thập metadata vận hành tốt cần trả lời được: **bằng chứng này đến từ đâu, nói về asset nào, có hiệu lực khi nào, đủ mới không và còn thiếu điều gì?** Khi các câu trả lời được lưu cùng schema, lineage, run và chất lượng, metadata catalog mới trở thành nền tảng đáng tin cho thiết kế kho dữ liệu, kiến trúc lakehouse và DataOps.
