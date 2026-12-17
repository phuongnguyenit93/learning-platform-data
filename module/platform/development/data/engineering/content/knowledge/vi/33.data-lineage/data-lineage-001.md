# Mô hình hóa lineage từ nguồn đến báo cáo và sản phẩm tiêu thụ

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Biểu diễn nguồn gốc dữ liệu (data lineage) thành đồ thị có hướng, truy vết từ hệ thống nguồn đến mô hình dữ liệu, chỉ số, báo cáo và ứng dụng sử dụng dữ liệu.
2. Phân biệt lineage ở cấp tập dữ liệu, cấp cột và cấp lần chạy; xác định thông tin cần lưu để giải thích một giá trị đầu ra.
3. Xây dựng bản đồ phụ thuộc cho luồng thu thập, biến đổi theo lô hoặc luồng sự kiện trong kiến trúc lakehouse.
4. Dùng lineage để phân tích ảnh hưởng khi nguồn đổi schema, chỉ số sai hoặc chất lượng dữ liệu giảm.
5. Đề xuất cách thu thập, kiểm chứng và vận hành lineage với SQL/dbt, Spark, công cụ điều phối và metadata catalog.

## 1. Lineage trả lời những câu hỏi nào?

Trong hệ thống kỹ thuật dữ liệu (Data Engineering), một bảng trên dashboard có thể được tạo ra từ nhiều bảng giao dịch, sự kiện, phép lọc, phép nối và tác vụ điều phối. Nếu chỉ biết tên bảng cuối, đội vận hành khó giải thích vì sao số liệu thay đổi hoặc ai sẽ chịu ảnh hưởng khi một cột nguồn bị đổi tên.

**Data lineage** mô tả đường đi và phép biến đổi của dữ liệu: **dữ liệu đến từ đâu, đi qua những xử lý nào, hình thành đầu ra nào và ai đang sử dụng đầu ra đó**.

- **Upstream (thượng nguồn):** các nguồn, tập dữ liệu và phép biến đổi tạo ra một tài sản dữ liệu.
- **Downstream (hạ nguồn):** các tập dữ liệu, chỉ số, báo cáo, mô hình hoặc sản phẩm phụ thuộc vào tài sản đó.
- **Transformation (phép biến đổi):** phép lọc, nối, tổng hợp, chuẩn hóa, khử trùng lặp, tính cột hoặc xử lý nghiệp vụ.
- **Consumer (bên tiêu thụ):** dashboard BI, API, feature store, hệ thống phân tích, dịch vụ xuất dữ liệu hoặc nhóm nghiệp vụ dùng kết quả.

Ví dụ, khi chỉ số doanh số ngày 10/12 tăng bất thường, lineage phải dẫn từ ô chỉ số trên dashboard về bảng tổng hợp, bảng chi tiết, điều kiện xác định đơn thanh toán thành công và bản ghi giao dịch gốc. Theo chiều ngược lại, nếu trường **unit_price** đổi kiểu dữ liệu, lineage giúp tìm các bảng Gold, báo cáo và feature có thể bị ảnh hưởng.

Lineage **không thay thế** giám sát chất lượng, tài liệu định nghĩa chỉ số hoặc lịch sử dữ liệu. Nó liên kết các bằng chứng đó thành một chuỗi phụ thuộc có thể truy vấn và kiểm tra.

## 2. Chọn mô hình đồ thị trước khi vẽ sơ đồ

Một cách biểu diễn phù hợp là đồ thị có hướng **G = (V, E)**:

- **Đỉnh (V):** tài sản dữ liệu hoặc công việc xử lý, ví dụ bảng PostgreSQL, topic Kafka, file Parquet, bảng Silver, mô hình dbt, metric, dashboard, feature hoặc API.
- **Cạnh (E):** quan hệ có hướng như **đọc từ**, **ghi ra**, **dẫn xuất từ**, **công bố cho** và **được tiêu thụ bởi**.
- **Thuộc tính:** tên định danh, môi trường, schema, chủ sở hữu, phiên bản mã, quy tắc biến đổi, thời điểm, lần chạy và trạng thái chất lượng.

Ở mức triển khai, nên lưu đường đi **tài sản đầu vào → công việc xử lý → tài sản đầu ra**. Khi hiển thị tổng quan, có thể rút gọn thành cạnh **tài sản đầu vào → tài sản đầu ra**, nhưng vẫn giữ liên kết về công việc tạo cạnh đó. Ví dụ, biết hai bảng có quan hệ phụ thuộc là chưa đủ; cần biết tác vụ nào nối chúng và phiên bản logic được sử dụng.

| Phạm vi | Câu hỏi chính | Ví dụ |
|---|---|---|
| **Cấp tập dữ liệu (dataset-level)** | Bảng/tập tin/topic nào phụ thuộc vào bảng/tập tin/topic nào? | **silver.stg_orders → gold.fct_paid_order_items** |
| **Cấp cột (column-level)** | Cột đầu ra phụ thuộc trực tiếp hoặc gián tiếp vào những cột đầu vào nào? | **gmv_vnd ← quantity × unit_price**, có điều kiện **payment_status = SUCCEEDED** |
| **Cấp công việc (job-level)** | Tác vụ nào đọc và ghi các tài sản đó? | Tác vụ **build_fct_paid_order_items** đọc bốn bảng Silver và ghi bảng Gold |
| **Cấp lần chạy (run-level)** | Lần chạy cụ thể đã dùng dữ liệu, mã nguồn và cửa sổ thời gian nào? | Lần chạy 10/12 đọc snapshot đầu vào nào, kết thúc thành công lúc nào |
| **Cấp tiêu thụ (consumer-level)** | Chỉ số, dashboard, API hoặc sản phẩm nào sử dụng kết quả? | Dashboard doanh số và feature gợi ý sản phẩm cùng dùng bảng giao dịch đã thanh toán |

Hai chiều khác cần phân biệt:

- **Lineage logic** ghi lại quy tắc phụ thuộc theo thiết kế, chẳng hạn mô hình dbt tham chiếu đến hai bảng nguồn.
- **Lineage thực thi** phản ánh một lần chạy có thật, chẳng hạn phiên bản job, input snapshot, thời gian xử lý và output được tạo. Luồng chạy có nhánh động, ghi lỗi hoặc bị bỏ qua có thể khác sơ đồ thiết kế.

Một sơ đồ đẹp nhưng thiếu đích tiêu thụ, thiếu phép biến đổi hoặc chỉ giữ trạng thái hiện tại sẽ khó hỗ trợ điều tra sự cố.

## 3. Tình huống xuyên suốt: từ giao dịch đến BI và tính năng sản phẩm

Giả sử một nền tảng thương mại điện tử có bốn nguồn:

| Hệ thống nguồn | Tài sản | Trường cần thiết | Cách thu thập minh họa |
|---|---|---|---|
| PostgreSQL bán hàng | **sales.orders** | **order_id, customer_id, ordered_at, updated_at** | CDC theo thay đổi bản ghi |
| PostgreSQL bán hàng | **sales.order_items** | **order_id, product_id, quantity, unit_price_vnd, updated_at** | CDC theo thay đổi bản ghi |
| PostgreSQL danh mục | **catalog.products** | **product_id, category, updated_at** | Đồng bộ theo lô |
| Kafka thanh toán | **payment_events** | **event_id, order_id, status, event_at** | Tiếp nhận sự kiện |

Hai nhu cầu tiêu thụ:

1. **Báo cáo BI:** biểu đồ tổng giá trị hàng hóa của các đơn thanh toán thành công (GMV) theo ngày đặt hàng và danh mục sản phẩm.
2. **Tính năng sản phẩm:** feature **customer_category_spend_30d** tính tổng giá trị đã mua của từng khách hàng ở từng danh mục trong 30 ngày gần nhất, dùng làm đầu vào cho dịch vụ gợi ý.

**Giả định nghiệp vụ của ví dụ:** mọi đơn và đơn giá đều dùng VND; một đơn có nhiều dòng hàng nhưng chỉ một thanh toán cuối cùng; **SUCCEEDED** là trạng thái thanh toán thành công và không có hoàn tiền hoặc thanh toán từng phần; thời gian được chuẩn hóa về UTC. GMV trong bài được định nghĩa là tổng **quantity × unit_price_vnd** của các dòng hàng thuộc đơn đã thanh toán, **không** phải doanh thu kế toán sau thuế, phí và hoàn tiền. Trong thực tế, cần thay điều kiện thanh toán và định nghĩa metric theo quy tắc được phê duyệt.

### 3.1. Đồ thị đường đi của dữ liệu

~~~mermaid
flowchart LR
    O["PostgreSQL: sales.orders"] --> BO["bronze.raw_orders"]
    I["PostgreSQL: sales.order_items"] --> BI["bronze.raw_order_items"]
    P["PostgreSQL: catalog.products"] --> BP["bronze.raw_products"]
    E["Kafka: payment_events"] --> BE["bronze.raw_payment_events"]

    BO --> SO["silver.stg_orders"]
    BI --> SI["silver.stg_order_items"]
    BP --> SP["silver.stg_products"]
    BE --> SE["silver.stg_payment_events"]

    SO --> PO["silver.int_paid_orders"]
    SE --> PO
    PO --> F["gold.fct_paid_order_items"]
    SI --> F
    SP --> F

    F --> M["gold.daily_category_gmv"]
    M --> D["BI: Doanh số theo ngày/danh mục"]
    F --> FE["features.customer_category_spend_30d"]
    FE --> API["Dịch vụ gợi ý sản phẩm"]
~~~

Đây là **lineage cấp tập dữ liệu**: mỗi mũi tên chỉ phụ thuộc thượng nguồn → hạ nguồn. Để vận hành, bổ sung đỉnh job cho từng công đoạn, ví dụ **ingest_orders_cdc**, **normalize_payment_events**, **build_fct_paid_order_items**, **build_daily_category_gmv** và **publish_customer_features**.

Các vai trò lớp dữ liệu:

- **Bronze:** lưu bản ghi gần nguyên gốc, thông tin nguồn, thời điểm ingest và định danh CDC/sự kiện để có thể đối soát.
- **Silver:** chuẩn hóa kiểu, múi giờ, khóa, loại trùng sự kiện và thực thi quy tắc hợp lệ; bảng **int_paid_orders** xác định đơn đủ điều kiện.
- **Gold:** phục vụ truy vấn phân tích, gồm dữ liệu dòng hàng đã thanh toán và bảng tổng hợp chỉ số.
- **Lớp tiêu thụ:** semantic metric/dashboard và feature được công bố cho ứng dụng. Lineage cần tiếp tục đến điểm tiêu thụ cuối, không dừng ở bảng Gold.

### 3.2. Biến đổi từ bảng chuẩn hóa thành đầu ra

Trong phiên bản đơn giản, giả sử các bảng Silver đã chuẩn hóa và một đơn chỉ có một kết quả thanh toán cuối cùng. SQL minh họa như sau:

~~~sql
-- Ví dụ logic; cú pháp CREATE VIEW có thể khác giữa các engine.
CREATE VIEW silver.int_paid_orders AS
SELECT o.order_id, o.customer_id, o.ordered_at
FROM silver.stg_orders AS o
JOIN (
    SELECT DISTINCT order_id
    FROM silver.stg_payment_events
    WHERE status = 'SUCCEEDED'
) AS paid ON paid.order_id = o.order_id;

CREATE VIEW gold.fct_paid_order_items AS
SELECT
    o.order_id,
    o.customer_id,
    o.ordered_at,
    i.product_id,
    p.category,
    i.quantity,
    i.unit_price_vnd,
    i.quantity * i.unit_price_vnd AS item_gmv_vnd
FROM silver.int_paid_orders AS o
JOIN silver.stg_order_items AS i ON i.order_id = o.order_id
JOIN silver.stg_products AS p ON p.product_id = i.product_id;

CREATE VIEW gold.daily_category_gmv AS
SELECT
    CAST(ordered_at AS DATE) AS order_date,
    category,
    SUM(item_gmv_vnd) AS gmv_vnd
FROM gold.fct_paid_order_items
GROUP BY CAST(ordered_at AS DATE), category;
~~~

Trong pipeline thật, bảng trung gian **int_paid_orders** cần có logic chọn trạng thái cuối, khử trùng lặp theo **event_id**, xử lý sự kiện đến muộn và hoàn tiền nếu nghiệp vụ yêu cầu. Các câu lệnh trên rút gọn logic để có thể đọc được quy tắc truy vết. Ở quy mô lớn, bảng Gold thường được vật chất hóa, cập nhật tăng dần và chạy bù khi có dữ liệu sửa đổi.

Feature dùng cùng bảng giao dịch, nhưng có thêm điều kiện cửa sổ thời gian theo thời điểm tính feature:

~~~sql
-- :as_of_utc là tham số UTC, cú pháp INTERVAL tùy SQL engine.
SELECT
    customer_id,
    category,
    SUM(item_gmv_vnd) AS spend_30d_vnd
FROM gold.fct_paid_order_items
WHERE ordered_at >= :as_of_utc - INTERVAL '30 days'
  AND ordered_at <  :as_of_utc
GROUP BY customer_id, category;
~~~

**as_of_utc** phải được ghi cùng phiên bản feature; nếu không, cùng một tên feature có thể trả giá trị khác nhau ở hai thời điểm mà không thể đối soát. Với gợi ý trực tuyến, lineage còn cần ghi mối nối từ feature được công bố đến phiên bản dịch vụ hoặc mô hình đang tiêu thụ nó.

### 3.3. Kiểm chứng bằng bộ dữ liệu nhỏ

Giả sử các bản ghi nguồn sau khi nối theo khóa có dạng bên dưới. Mỗi dòng trong bảng là **hình ảnh đã ghép từ các nguồn**, không phải một bảng nguồn vật lý:

| order_id | customer_id | ordered_at (UTC) | product_id | category | quantity | unit_price_vnd | payment status |
|---|---|---|---|---|---:|---:|---|
| O101 | C01 | 2026-12-10 10:00 | P1 | Sách | 2 | 100.000 | SUCCEEDED |
| O101 | C01 | 2026-12-10 10:00 | P2 | Phụ kiện | 1 | 50.000 | SUCCEEDED |
| O102 | C02 | 2026-12-10 11:00 | P2 | Phụ kiện | 3 | 50.000 | FAILED |
| O103 | C01 | 2026-12-10 12:00 | P1 | Sách | 1 | 100.000 | SUCCEEDED |

Đơn **O102** bị loại vì thanh toán không thành công. Bảng báo cáo cho ngày 2026-12-10 nhận:

| order_date | category | gmv_vnd | Giải thích |
|---|---|---:|---|
| 2026-12-10 | Sách | 300.000 | O101: 2 × 100.000; O103: 1 × 100.000 |
| 2026-12-10 | Phụ kiện | 50.000 | O101: 1 × 50.000 |

Với **as_of_utc = 2026-12-11 00:00 UTC**, feature của khách **C01** lần lượt là **300.000 VND** ở Sách và **50.000 VND** ở Phụ kiện. Giá trị **150.000 VND** của O102 không xuất hiện trong báo cáo hoặc feature.

Vì cả hai đầu ra cùng xuất phát từ **gold.fct_paid_order_items**, lỗi ở phép lọc thanh toán hoặc công thức thành tiền có thể ảnh hưởng đồng thời tới dashboard và dịch vụ gợi ý.

## 4. Mô hình hóa lineage ở cấp cột: giá trị đến từ đâu?

Lineage cấp bảng nói rằng **gold.daily_category_gmv** phụ thuộc vào **gold.fct_paid_order_items**. Nhưng để lý giải giá trị **gmv_vnd = 300.000**, cần đi sâu vào cột, phép tính và **điều kiện làm thay đổi tập bản ghi**.

| Đầu ra | Phụ thuộc trực tiếp | Phụ thuộc gián tiếp, điều kiện |
|---|---|---|
| **gold.daily_category_gmv.order_date** | **silver.stg_orders.ordered_at** qua phép lấy ngày UTC | Khóa nối **order_id** và điều kiện thanh toán |
| **gold.daily_category_gmv.category** | **silver.stg_products.category** | **product_id** nối sản phẩm với dòng hàng; điều kiện thanh toán |
| **gold.daily_category_gmv.gmv_vnd** | **silver.stg_order_items.quantity**, **unit_price_vnd** qua phép nhân, sau đó **SUM** | **silver.stg_payment_events.status** quyết định đơn được tính; các khóa nối quyết định dòng nào tham gia |
| **features.customer_category_spend_30d.spend_30d_vnd** | **quantity**, **unit_price_vnd** qua phép nhân và tổng hợp | **orders.customer_id** để nhóm, **orders.ordered_at** để lọc 30 ngày, trạng thái thanh toán và các khóa nối |

Điểm dễ bị bỏ sót: cột **payment_events.status** không xuất hiện trong phép tính **quantity × unit_price_vnd**, nhưng lại ảnh hưởng tới **gmv_vnd** vì quyết định bản ghi nào được giữ. Mô hình lineage cấp cột đủ tốt cần phân biệt:

- **Phụ thuộc giá trị (value dependency):** đầu ra dùng trực tiếp giá trị cột, ví dụ **unit_price_vnd**.
- **Phụ thuộc điều khiển/lọc (control dependency):** đầu vào tham gia **WHERE**, **JOIN**, **HAVING** hoặc điều kiện nhánh, ví dụ **status**.
- **Phụ thuộc ngữ cảnh:** cửa sổ thời gian, phiên bản bảng danh mục, múi giờ, định nghĩa metric hoặc tham số **as_of_utc**.

Nếu chỉ lần theo cột trong mệnh đề **SELECT**, người vận hành có thể kết luận sai rằng đổi **payment_events.status** không ảnh hưởng tới báo cáo.

## 5. Bộ metadata tối thiểu cho một lineage dùng được

Khi quản trị dữ liệu trong lakehouse, không nên coi bản vẽ Mermaid hay tên job là nguồn sự thật duy nhất. Cần có định danh nhất quán và dữ liệu máy có thể truy vấn.

| Đối tượng | Metadata nên ghi | Lý do |
|---|---|---|
| **Tài sản dữ liệu** | Môi trường, hệ thống, namespace, tên, kiểu tài sản, schema, owner, phân loại dữ liệu | Phân biệt các bảng trùng tên giữa dev/prod và tìm người phụ trách |
| **Cạnh phụ thuộc** | ID tài sản nguồn/đích, loại quan hệ, cột liên quan, điều kiện lọc/nối, job tạo cạnh | Truy ngược công thức và truy xuôi ảnh hưởng |
| **Job/transform** | ID job, mã nguồn/phiên bản mô hình, tham số, engine, lịch chạy, logic biến đổi | Tái hiện cách tạo đầu ra |
| **Lần chạy** | run_id, thời gian bắt đầu/kết thúc, trạng thái, phiên bản mã, cửa sổ dữ liệu, snapshot/offset đầu vào, phiên bản đầu ra | Phân biệt bản đồ thiết kế và sự kiện thực thi |
| **Chỉ số và consumer** | Tên metric, công thức nghiệp vụ, dashboard/feature/API, phiên bản, owner, mức độ quan trọng | Truy đến nơi người dùng thật sự nhìn thấy hoặc sử dụng dữ liệu |
| **Tín hiệu vận hành** | Freshness, kiểm thử chất lượng, lỗi, số lượng bản ghi, cảnh báo | Gắn quan hệ phụ thuộc với độ tin cậy của kết quả |

Một bản ghi cạnh minh họa ở mức metadata nội bộ:

~~~yaml
upstream_asset: "prod/silver/stg_order_items"
downstream_asset: "prod/gold/fct_paid_order_items"
producing_job: "transform/build_fct_paid_order_items"
relation: "DERIVES_FROM"
column_mappings:
  - output: "item_gmv_vnd"
    inputs: ["quantity", "unit_price_vnd"]
    expression: "quantity * unit_price_vnd"
code_version: "<git-commit-sha>"
~~~

Đây là **cấu trúc minh họa do nhóm tự định nghĩa**, không phải schema chuẩn của OpenLineage. Nó cũng chỉ là một phần lineage của bảng Gold; cần lưu thêm quan hệ đến **stg_orders**, **stg_payment_events**, **stg_products** và các điều kiện nối/lọc.

**Nguyên tắc nhận dạng:** một tài sản nên có ID ổn định gồm môi trường + namespace/hệ thống + tên tài sản; cột cần liên kết với ID tài sản cha. Nếu có nhiều phiên bản schema hoặc snapshot, lưu phiên bản và khoảng hiệu lực để truy vết dữ liệu lịch sử. Không nên nối hai bảng chỉ vì chúng cùng tên.

## 6. Thu thập lineage qua các công cụ Data Engineering

Để giảm sơ đồ vẽ tay bị lỗi thời, nên thu thập metadata tại nơi phụ thuộc được khai báo hoặc thực thi.

1. **Nguồn và ingest:** đăng ký tài sản Postgres, topic Kafka, bảng/file Bronze; lưu mapping giữa nguồn và đích ingest. Với CDC, lưu thông tin vị trí log hoặc transaction và thời điểm nhận; với Kafka, lưu topic/partition/offset hoặc phạm vi sự kiện của lần xử lý.
2. **SQL/dbt:** phân tích khai báo **source** và **ref** để dựng quan hệ mô hình ở cấp tập dữ liệu; lưu manifest, phiên bản mô hình và môi trường. Khi cần lineage cấp cột, phân tích câu SQL đã biên dịch và bổ sung các trường hợp macro, câu SQL động hoặc UDF không suy ra được chắc chắn.
3. **Spark và công cụ điều phối:** tích hợp sự kiện lineage tại lần chạy để biết job nào đã đọc/ghi tài sản nào, kết quả thành công/thất bại và thông tin thời gian. Công cụ điều phối biết tác vụ A chạy trước B, nhưng quan hệ lịch chạy **không tự chứng minh** A đã cấp dữ liệu cho B.
4. **Metadata catalog:** hợp nhất tài sản/cạnh trùng định danh, quản lý owner, schema, chất lượng, quyền truy cập và quan hệ upstream/downstream; đánh dấu thông tin chưa có bằng chứng.
5. **BI, semantic layer và feature store:** ánh xạ metric, dataset của báo cáo, dashboard, feature và dịch vụ tiêu thụ về tài sản hạ nguồn. Nếu công cụ BI không tự cung cấp lineage, đăng ký phụ thuộc qua API catalog hoặc quy trình quản trị có kiểm tra.

**OpenLineage** là một chuẩn mở để trao đổi metadata của job, run và input/output dataset. Các công cụ có thể phát sự kiện lúc chạy, hoàn tất hoặc thất bại; thông tin thực thu phụ thuộc integration và engine. **dbt** giúp cung cấp các phụ thuộc khai báo trong project; việc có toàn bộ lineage cấp cột và các consumer ngoài dbt thường đòi hỏi bổ sung metadata. Không nên coi sự kiện job thành công là bằng chứng rằng số liệu đầu ra đúng về mặt nghiệp vụ.

### Ví dụ một quan hệ khai báo trong dbt

~~~sql
-- Mô hình gold/daily_category_gmv.sql (minh họa).
SELECT
    CAST(ordered_at AS DATE) AS order_date,
    category,
    SUM(item_gmv_vnd) AS gmv_vnd
FROM {{ ref('fct_paid_order_items') }}
GROUP BY CAST(ordered_at AS DATE), category
~~~

Lời gọi **ref('fct_paid_order_items')** tạo phụ thuộc khai báo giữa mô hình tổng hợp và mô hình chi tiết. Cần ánh xạ tên mô hình dbt sang tên bảng vật lý ở đúng môi trường, rồi bổ sung cạnh từ metric BI đến dashboard để đường đi không bị đứt tại mô hình dbt.

## 7. Dùng đồ thị lineage để phân tích tác động và điều tra sự cố

### 7.1. Phân tích ảnh hưởng trước khi đổi schema

Giả sử đội bán hàng dự định đổi tên **sales.order_items.unit_price_vnd** thành **selling_price_vnd**:

1. Xác định đúng tài sản/cột nguồn trong môi trường production.
2. Truy **downstream** theo các cạnh đến **silver.stg_order_items**, **gold.fct_paid_order_items**, **gold.daily_category_gmv** và **features.customer_category_spend_30d**.
3. Truy tiếp đến **dashboard doanh số** và **dịch vụ gợi ý**. Liệt kê owner, mức độ quan trọng, job tạo, lịch cập nhật và hợp đồng dữ liệu.
4. Xác định tác vụ SQL nào tham chiếu tên cột cũ; kiểm tra cả các biểu thức, điều kiện, dashboard query, feature definition.
5. Lên thay đổi tương thích, cập nhật hợp đồng dữ liệu, chạy thử pipeline và kiểm chứng metric/feature trước khi bỏ tên cũ.

Nếu hệ thống lưu cạnh **lineage_edges(upstream_asset_id, downstream_asset_id)** ở cấp tập dữ liệu, truy vấn đệ quy (cú pháp PostgreSQL) có thể tìm các đích hạ nguồn:

~~~sql
WITH RECURSIVE impacted(asset_id, path) AS (
    SELECT
        downstream_asset_id,
        ARRAY[upstream_asset_id, downstream_asset_id]
    FROM lineage_edges
    WHERE upstream_asset_id = 'silver.stg_order_items'

    UNION ALL

    SELECT
        e.downstream_asset_id,
        i.path || e.downstream_asset_id
    FROM impacted AS i
    JOIN lineage_edges AS e
      ON e.upstream_asset_id = i.asset_id
    WHERE NOT (e.downstream_asset_id = ANY(i.path))
)
SELECT DISTINCT asset_id
FROM impacted
ORDER BY asset_id;
~~~

Mảng **path** tránh đi lặp vô hạn khi đồ thị có chu trình. Đây là truy vấn **cấp tài sản**; để biết chính xác thay đổi một cột có tác động hay không, cần đi tiếp trên cạnh **cấp cột** và kiểm tra biểu thức đã ghi nhận.

### 7.2. Truy ngược khi dashboard sai

Giả sử dashboard báo GMV danh mục Sách là **400.000 VND** thay vì **300.000 VND** ở dữ liệu ví dụ:

- Từ metric trên dashboard, xác minh bảng và phiên bản dataset đang được dashboard truy vấn.
- Kiểm tra bản ghi Gold tạo ra phần chênh 100.000; lần theo **order_id**, **product_id** và thời điểm xử lý.
- Truy về **int_paid_orders** để xác định đã lọc đúng trạng thái và khử trùng lặp thanh toán hay chưa.
- Đối chiếu **stg_order_items**, các bản ghi CDC trùng hoặc cập nhật lại, và phiên bản **products.category** tương ứng.
- Kiểm tra run_id, phiên bản mã, phạm vi dữ liệu, watermark/offset và các test chất lượng của lần chạy đã tạo dữ liệu báo cáo.

Chỉ sau khi xác định nguyên nhân và phạm vi ảnh hưởng mới quyết định chạy bù phân vùng, tái tạo snapshot hoặc sửa logic. Lineage giúp khoanh vùng, nhưng **bằng chứng bản ghi và kiểm thử** mới xác nhận nguyên nhân.

## 8. Lineage theo thời gian: batch, streaming và lịch sử

Trong hệ thống theo lô hoặc gần thời gian thực, một cạnh phụ thuộc cố định chưa đủ giải thích kết quả lịch sử.

| Vấn đề | Metadata/ràng buộc cần bổ sung |
|---|---|
| **Dữ liệu đến muộn** | Event time, processing time, watermark, chính sách cập nhật lại phân vùng và phiên bản output |
| **CDC cập nhật/xóa** | Khóa nguồn, thứ tự bản ghi, loại thao tác, vị trí log, cách xử lý bản ghi xóa và chạy lại |
| **Tính toán tăng dần** | Cửa sổ dữ liệu, checkpoint, input snapshot, output partition, idempotency |
| **Thay đổi lịch sử sản phẩm** | Phiên bản hoặc khoảng hiệu lực của danh mục để tránh áp danh mục hiện tại lên mọi đơn cũ |
| **Thay đổi mã SQL/metric** | Commit, phiên bản cấu hình, thời gian hiệu lực định nghĩa chỉ số và lịch sử thay đổi |
| **Consumer thay phiên bản** | Phiên bản feature, mô hình ứng dụng, thời điểm xuất bản và khoảng thời gian sử dụng |

Ví dụ: sản phẩm P1 chuyển từ danh mục **Sách** sang **Quà tặng** vào ngày 15/12. Nếu báo cáo ngày 10/12 phải phản ánh danh mục **tại thời điểm mua**, phép nối vào bảng sản phẩm hiện hành là không đủ: cần dùng snapshot có hiệu lực lịch sử (ví dụ bảng dimension SCD Type 2) hoặc danh mục đã được chụp tại lúc giao dịch. Lineage phải ghi được **phiên bản dữ liệu tham chiếu** và quy tắc nối theo thời điểm; nếu không, cùng câu SQL có thể tạo hai kết quả lịch sử khác nhau.

## 9. Kiểm tra độ đầy đủ và độ tin cậy của lineage

Một catalog có đủ mũi tên vẫn có thể sai. Khi vận hành với DataOps, cần kiểm chứng đồng thời **đúng phụ thuộc**, **đúng kết quả** và **đúng phiên bản thời gian**.

**Các kiểm tra hữu ích:**

1. **Coverage:** mọi bảng Gold quan trọng, metric và feature có đường về nguồn xác định; mọi consumer quan trọng có owner và upstream; cạnh nào dựng thủ công được gắn nhãn nguồn chứng cứ.
2. **Schema và khóa:** **order_id**, **product_id** có kiểu tương thích; khóa đơn không rỗng; **event_id** được khử trùng lặp; không có dòng hàng bị nhân bản vì JOIN sai.
3. **Quy tắc nghiệp vụ:** đơn không thanh toán không đi vào **fct_paid_order_items**; công thức GMV dùng đúng đơn vị tiền và quy định hoàn tiền.
4. **Đối soát:** kết quả mẫu phải bằng **300.000 VND** cho Sách và **50.000 VND** cho Phụ kiện; tổng Gold phải khớp tổng dòng hàng hợp lệ sau khi xử lý.
5. **Vận hành:** độ mới dữ liệu, số bản ghi, tỷ lệ lỗi, run_id và phiên bản mã được liên kết với snapshot đầu ra; cảnh báo có thể dẫn tới tài sản/consumer bị ảnh hưởng.
6. **Bảo vệ dữ liệu:** **customer_id** được phân loại và kiểm soát quyền theo mục đích; không phơi dữ liệu khách hàng chỉ vì hệ thống lineage cho phép duyệt quan hệ.

**Các lỗi thường gặp** là chỉ vẽ lineage của job mà bỏ dashboard/API; coi thứ tự DAG điều phối là phụ thuộc dữ liệu; chỉ trích cột ở **SELECT** mà bỏ **JOIN/WHERE**; không ghi phiên bản; đồng nhất tập dữ liệu dev và prod; và tin rằng schema hợp lệ đồng nghĩa metric chính xác.

## 10. Quy trình áp dụng vào một dự án lakehouse

Có thể triển khai theo thứ tự sau:

1. **Chọn đầu ra ưu tiên:** một metric hoặc sản phẩm dữ liệu có owner rõ ràng, định nghĩa và mức độ quan trọng, ví dụ **daily_category_gmv**.
2. **Truy ngược đến nguồn:** liệt kê từng bảng, topic, file, job và phép biến đổi; với mỗi cạnh, ghi bằng chứng từ SQL, cấu hình ingest hoặc sự kiện chạy.
3. **Mở rộng sang consumer:** đăng ký dashboard, feature, API và dịch vụ phụ thuộc, kể cả consumer nằm ngoài kho dữ liệu.
4. **Bổ sung cấp cột:** ưu tiên các cột tính metric, khóa JOIN, điều kiện lọc và thông số thời gian ảnh hưởng đến nghiệp vụ.
5. **Gắn metadata vận hành:** môi trường, namespace, run_id, mã, snapshot, owner, quality test và SLA/freshness.
6. **Thử tác động thay đổi:** giả lập đổi schema **unit_price_vnd** hoặc lỗi thanh toán; so sánh danh sách tài sản bị ảnh hưởng với truy vấn và hệ thống đang chạy thật.
7. **Duy trì tự động:** cập nhật graph từ manifest, sự kiện job và catalog; kiểm tra cạnh thiếu, cạnh cũ và consumer không còn được ghi nhận.

Đầu ra tối thiểu để bàn giao là **đồ thị end-to-end có thể truy xuôi/truy ngược**, bảng giải thích công thức của các cột quan trọng, bằng chứng về lần chạy và danh sách owner/consumer. Với phạm vi này, lineage hỗ trợ cả phát triển luồng dữ liệu, review thay đổi và phản ứng sự cố.

## 11. Bài thực hành tự kiểm tra

**Đề bài.** Dùng đồ thị và số liệu đã cho, trả lời:

1. Nếu **silver.stg_payment_events.status** đổi từ chuỗi **SUCCEEDED** thành **SUCCESS**, những tài sản/consumer nào cần kiểm tra? Vì sao **gmv_vnd** vẫn bị ảnh hưởng dù không lấy giá trị từ cột **status**?
2. Nếu một bản ghi dòng hàng của O101 bị ingest hai lần nhưng không khử trùng lặp, GMV của danh mục Sách có thể bị lệch bao nhiêu? Những mắt xích nào nên được điều tra?
3. Nếu báo cáo ngày 10/12 phải giữ danh mục sản phẩm tại thời điểm mua, cần bổ sung mô hình dữ liệu và metadata lineage nào?

### Gợi ý tự đối chiếu

1. Kiểm tra **silver.int_paid_orders**, **gold.fct_paid_order_items**, **gold.daily_category_gmv**, dashboard, feature **customer_category_spend_30d** và dịch vụ gợi ý. **status** là phụ thuộc lọc: thay đổi giá trị có thể loại toàn bộ đơn thanh toán thành công khỏi tập kết quả.
2. Nếu dòng **O101–P1** (2 sản phẩm × 100.000 VND) bị nhân đôi, GMV Sách có thể tăng từ **300.000** lên **500.000 VND**, lệch **200.000 VND**. Đối chiếu log CDC, khóa bản ghi **raw_order_items**, logic khử trùng lặp ở Silver, quan hệ JOIN và lần chạy xây bảng Gold. Nếu dòng bị trùng khác, mức lệch tương ứng giá trị dòng đó.
3. Dùng danh mục sản phẩm có phiên bản theo thời gian, ví dụ SCD Type 2 với **valid_from/valid_to**, hoặc lưu category tại thời điểm giao dịch. Lineage phải ghi quan hệ nối theo **ordered_at**, ID/phiên bản snapshot và định nghĩa metric lịch sử.

## Ghi nhớ

Mô hình lineage có giá trị khi trả lời được **nguồn nào → xử lý nào → dữ liệu nào → chỉ số/báo cáo/feature nào → ai sử dụng**, đồng thời giải thích **cột, điều kiện nghiệp vụ, lần chạy và phiên bản** của kết quả. Bắt đầu ở cấp tập dữ liệu để bao phủ toàn tuyến, sau đó đi sâu cấp cột và cấp thực thi ở những điểm quan trọng để phân tích tác động, đối soát và vận hành dữ liệu đáng tin cậy.
