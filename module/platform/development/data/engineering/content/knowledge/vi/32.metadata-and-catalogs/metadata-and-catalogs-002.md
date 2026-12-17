# Lập danh mục dataset, bảng, cột và sản phẩm dữ liệu

## 1. Mục tiêu học tập

Trong hệ thống **DATA_ENGINEERING**, dữ liệu thường đi qua nhiều nơi: nguồn nghiệp vụ, vùng lưu trữ thô, các bảng đã làm sạch, mô hình phân tích và sản phẩm dữ liệu dành cho người dùng cuối. Khi số lượng pipeline tăng lên, biết **dữ liệu nào tồn tại, nằm ở đâu, có ý nghĩa gì, ai chịu trách nhiệm và có thể dùng an toàn hay không** trở thành năng lực vận hành thiết yếu.

Sau bài này, bạn có thể:

1. Phân biệt **dataset**, **tài sản vật lý (bảng, view, topic, file)**, **cột/trường dữ liệu** và **sản phẩm dữ liệu (data product)**.
2. Thiết kế bản ghi danh mục có đủ metadata kỹ thuật, nghiệp vụ, quản trị và vận hành.
3. Đăng ký dataset, bảng, cột và sản phẩm dữ liệu từ một pipeline batch hoặc streaming trong kiến trúc data warehouse/lakehouse.
4. Thu thập schema tự động bằng metadata hệ thống, bổ sung ngữ nghĩa bằng dbt và liên kết lineage, chất lượng, owner, quyền truy cập.
5. Kiểm tra độ đầy đủ của catalog, phát hiện thay đổi schema và bảo trì danh mục theo vòng đời dữ liệu.

Trong bài, **metadata** là “dữ liệu mô tả dữ liệu”; **catalog** là nơi tập hợp, tra cứu và quản lý metadata đó. Catalog có thể do một nền tảng chuyên dụng cung cấp hoặc được xây dựng từ registry kết hợp công cụ lưu trữ, điều phối và quản trị hiện có.

## 2. Cần lập danh mục ở những cấp nào?

Một bảng trong kho dữ liệu có thể được biết dưới tên kỹ thuật **prod.silver.orders**, nhưng tên này chưa trả lời được: bảng chứa đơn đã hoàn tất hay mọi đơn, mức độ cập nhật ra sao, trường tiền tệ có bao gồm thuế không, và có được chia sẻ cho đối tác hay không.

| Cấp danh mục | Đơn vị quản lý | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|---|
| **Dataset** | Tập dữ liệu có ranh giới và ý nghĩa logic; có thể trải trên nhiều tài sản vật lý | Dữ liệu nói về cái gì, có nguồn từ đâu, dùng cho mục đích gì? | Tập dữ liệu “Đơn hàng thương mại điện tử” |
| **Bảng/tài sản vật lý** | Table, view, external table, tập file, Kafka topic, API hoặc materialization | Đọc qua interface nào, lưu ở hệ nào, schema và partition ra sao? | Bảng Iceberg **prod.silver.orders**, topic **commerce.orders.v1** |
| **Cột/trường** | Cột bảng hoặc trường lồng nhau trong sự kiện/JSON | Kiểu, đơn vị, ý nghĩa, nullability, phân loại nhạy cảm, luật chất lượng là gì? | **total_amount_vnd DECIMAL(20,0)** |
| **Sản phẩm dữ liệu** | Gói dữ liệu được sở hữu và cung cấp để đáp ứng một nhu cầu tiêu thụ rõ ràng | Ai là khách hàng, hợp đồng sử dụng là gì, chất lượng và cách yêu cầu quyền truy cập thế nào? | “Tổng giá trị đơn hoàn tất theo ngày” cho bộ phận kinh doanh |

**Dataset không mặc nhiên đồng nghĩa với một bảng.** Một dataset có thể có bản thô trên object storage, bản được chuẩn hóa trong lakehouse và view trình bày cho nhà phân tích. Ngược lại, một sản phẩm dữ liệu có thể xuất bản nhiều interface như bảng, API và dashboard. Catalog phải mô tả **quan hệ giữa các đối tượng**, tránh tạo nhiều bản ghi trùng lặp mà không liên kết.

Một cấu trúc liên kết dễ dùng:

~~~mermaid
flowchart TD
    D["Dataset: Đơn hàng"] --> A["Asset: topic commerce.orders.v1"]
    D --> B["Asset: prod.silver.orders"]
    B --> C["Cột: order_id, status, total_amount_vnd, ..."]
    A --> L["Lineage: ingest và chuẩn hóa"]
    L --> B
    B --> M["Model: prod.gold.fct_sales_daily"]
    M --> P["Data product: Giá trị đơn hoàn tất theo ngày"]
    P --> U["Người dùng: Kinh doanh, BI"]
~~~

Các quan hệ cần được ghi nhận rõ: **dataset chứa hoặc liên kết asset**, **asset có field**, **pipeline biến đổi asset đầu vào thành asset đầu ra**, và **data product xuất bản interface được tiêu thụ**. Lineage không thay thế danh mục, nhưng giúp người tìm dữ liệu biết mức độ phụ thuộc và ảnh hưởng khi thay đổi.

## 3. Một bản ghi catalog cần những metadata gì?

Lập danh mục bắt đầu từ **định danh ổn định**. Đừng dùng một mô tả tự do hoặc tên hiển thị làm khóa duy nhất: tên có thể đổi, hai hệ thống có thể cùng tên bảng. Dùng ID nội bộ hoặc URN ổn định, đồng thời lưu **tên đủ điều kiện** (qualified name), môi trường và nền tảng.

| Nhóm metadata | Trường tối thiểu nên có | Lý do |
|---|---|---|
| **Định danh** | **id**, **name**, **qualified_name**, **asset_type**, **platform**, **environment** | Định vị đúng đối tượng giữa nhiều engine và môi trường |
| **Ngữ nghĩa** | **description**, **domain**, **business_terms**, **tags**, **grain** khi là bảng phân tích | Hiểu dữ liệu phục vụ việc gì và một dòng đại diện cho điều gì |
| **Trách nhiệm** | **technical_owner**, **business_owner/steward**, kênh hỗ trợ | Biết ai xử lý khi dữ liệu sai hoặc định nghĩa mơ hồ |
| **Kỹ thuật** | **schema**, **data_type**, **nullable**, **format**, **location/interface**, **partition**, **update_mode** | Giúp kỹ sư tích hợp đúng với pipeline và công cụ |
| **Quản trị** | **classification**, **sensitivity**, **retention**, **access_policy**, **access_request** | Hỗ trợ đánh giá dữ liệu cá nhân, cấp quyền và vòng đời |
| **Tin cậy** | **freshness**, **quality_checks**, **last_observed_at**, **lineage**, **status** | Phân biệt dữ liệu có tồn tại với dữ liệu đang đáng tin cậy |
| **Vòng đời** | **version**, **created_at**, **last_changed_at**, **deprecation**, **replacement** | Biết đối tượng nào còn được hỗ trợ và chuẩn bị chuyển đổi |

Một số quy tắc thiết kế:

- **Description** nói về nội dung và phạm vi; **business term** liên kết tới định nghĩa được thống nhất, chẳng hạn “đơn hoàn tất”.
- **Owner kỹ thuật** chịu trách nhiệm pipeline, schema, hạ tầng; **steward/owner nghiệp vụ** xác nhận ý nghĩa và quy tắc sử dụng. Một người có thể kiêm vai trò, nhưng nên mô tả rõ.
- **Status catalog** như draft, active, deprecated, retired là trạng thái vòng đời của tài sản; không nhầm với trạng thái chạy job hay nhãn kiểm định chất lượng.
- **Freshness** thường là độ trễ giữa thời điểm dữ liệu phát sinh hoặc chốt kỳ và thời điểm dữ liệu sẵn sàng. Phải ghi mốc đo, múi giờ và ngưỡng thay vì chỉ nói “cập nhật hàng ngày”.
- **Phân loại nhạy cảm** có thể ở mức dataset lẫn cột. Một bảng được xếp “internal” tổng thể vẫn có thể chứa cột “restricted”; quy tắc thực thi cần bảo vệ theo mức nhạy cảm thực tế.
- **Tag** là metadata để tìm kiếm/quản trị; việc gắn nhãn PII **không tự động chặn truy cập** trừ khi policy của nền tảng được cấu hình để thực thi.
- Không lưu mật khẩu, token, khóa riêng, chuỗi kết nối chứa bí mật hoặc giá trị PII thật vào phần mô tả hay ví dụ mẫu trong catalog.

### 3.1. Metadata cho dataset

Dataset cần có **mô tả nghiệp vụ**, miền dữ liệu, nguồn gốc, vùng xử lý, tần suất hoặc kiểu cập nhật, người chịu trách nhiệm, mức độ nhạy cảm và danh sách các asset đại diện. Nếu cùng dataset có bản **bronze** và **silver**, mỗi asset cần nói rõ độ tin cậy và mức độ làm sạch; tránh để người dùng tự suy đoán bảng nào là bản chuẩn.

Ví dụ dataset “Đơn hàng”:

| Thuộc tính | Giá trị minh họa |
|---|---|
| ID | **dataset-commerce-orders** |
| Miền dữ liệu | **commerce** |
| Ý nghĩa | Đơn hàng được ghi nhận từ hệ thống giao dịch |
| Nguồn | Hệ thống đơn hàng; sự kiện phát qua topic |
| Cách cập nhật | Streaming vào bronze; chuẩn hóa theo lô nhỏ vào silver |
| Asset liên kết | **commerce.orders.v1**, **prod.silver.orders** |
| Trách nhiệm | Nhóm dữ liệu thương mại và đại diện nghiệp vụ vận hành |
| Phân loại | Internal; một số field định danh khách hàng có hạn chế cao hơn |

### 3.2. Metadata cho bảng hoặc asset

Với bảng quan hệ/lakehouse, ghi đủ **catalog/database/schema/table**, định dạng lưu trữ, khóa logic, partition, tần suất cập nhật, chính sách lưu trữ và lineage. Với **Kafka topic**, thay các thuộc tính vật lý bằng topic name, định dạng message, schema registry subject, key, retention và kiểu sự kiện. Với tập file, ghi URI hoặc mẫu path, định dạng, partition và quy tắc tạo file. Không ép mọi loại asset vào cấu trúc giả định chỉ có table.

Đặc biệt, cần phân biệt:

- **Khóa logic**: ví dụ **order_id** duy nhất theo hợp đồng nghiệp vụ; bảng lakehouse không nhất thiết có ràng buộc UNIQUE được engine thực thi.
- **Partition**: ví dụ **order_date**, dùng để giảm dữ liệu quét; không thay thế grain.
- **Grain**: ví dụ “một dòng cho mỗi order_id hiện hành” hoặc “một dòng cho mỗi ngày”; đây là mô tả nghiệp vụ quan trọng với bảng phân tích.
- **Storage format**: Iceberg/Delta/Parquet là thông tin triển khai; không tự suy ra SLA hay hợp đồng tiêu thụ từ định dạng.

### 3.3. Metadata cho cột/trường

Mỗi cột có thể cần **name**, **type**, **nullable**, mô tả nghiệp vụ, đơn vị, format, phạm vi hợp lệ, giá trị được phép, sensitivity, mapping sang thuật ngữ nghiệp vụ và kiểm tra chất lượng.

| Cột của **prod.silver.orders** | Kiểu minh họa | Mô tả cần ghi trong catalog | Kiểm tra điển hình |
|---|---|---|---|
| **order_id** | STRING | Mã đơn hàng ổn định; grain một dòng/đơn | NOT NULL; UNIQUE |
| **customer_id** | STRING | Định danh khách, có thể liên kết tới hồ sơ cá nhân | NOT NULL; phân loại restricted nếu chính sách yêu cầu |
| **ordered_at** | TIMESTAMP | Thời điểm đặt hàng; ghi rõ timestamp lưu UTC | Không null; không vượt xa thời điểm xử lý bất thường |
| **status** | STRING | Trạng thái đơn: pending, completed, cancelled | Thuộc tập giá trị cho phép |
| **total_amount_vnd** | DECIMAL(20,0) | Tổng giá trị đơn theo VND, trước hoàn tiền trong ví dụ này | Không âm; nêu cách xử lý điều chỉnh |
| **ingested_at** | TIMESTAMP | Thời điểm bản ghi được nạp vào hệ xử lý, lưu UTC | Phục vụ đo trễ nạp dữ liệu |

Các cột trùng tên chưa chắc trùng nghĩa: **created_at** của đơn khác **ingested_at** của bản ghi. Với field lồng nhau, cần lưu đường dẫn đầy đủ, chẳng hạn **shipping.address.city**, cùng kiểu, nullability và nhãn nhạy cảm tại cấp trường.

## 4. Ví dụ xuyên suốt: lakehouse đơn hàng và sản phẩm dữ liệu hằng ngày

**Bối cảnh giả định:** Một doanh nghiệp có hệ thống đơn hàng, pipeline Spark nạp sự kiện và bảng lakehouse, dbt tạo mô hình phục vụ BI. Toàn bộ tên schema, owner và SLA ở đây là minh họa để thực hành, không phải cấu hình mặc định của công cụ.

Luồng dữ liệu:

1. Ứng dụng phát sự kiện lên **commerce.orders.v1**.
2. Pipeline lưu bản gốc vào vùng **bronze**, giữ metadata nguồn và thời điểm nhận.
3. Spark chuẩn hóa, xử lý trùng khóa theo quy tắc nghiệp vụ rồi ghi **prod.silver.orders** với grain một dòng mỗi đơn hiện hành.
4. dbt tổng hợp **prod.gold.fct_sales_daily**: mỗi dòng là **một ngày theo Asia/Ho_Chi_Minh**; **gross_sales_vnd** là tổng **total_amount_vnd** của đơn có status **completed**, được nhóm theo ngày đặt hàng.
5. Data product **dp-commerce-daily-sales** xuất bản bảng gold cho BI, kèm người phụ trách, định nghĩa, quyền truy cập và SLO.

**Giới hạn của ví dụ:** gross_sales_vnd là **tổng giá trị đơn hoàn tất theo quy tắc minh họa**, chưa trừ hoàn tiền, điều chỉnh, phí hoặc các quy tắc ghi nhận doanh thu kế toán. Không được dán nhãn “doanh thu kế toán” nếu chưa được nghiệp vụ phê duyệt. Nếu status thay đổi muộn hoặc đơn được hoàn tiền, sản phẩm phải nêu chính sách backfill/điều chỉnh.

### 4.1. Ma trận danh mục bốn cấp

| Đối tượng | ID/qualified name mẫu | Nội dung catalog quan trọng |
|---|---|---|
| Dataset | **dataset-commerce-orders** | Đơn hàng; domain commerce; owner; nguồn và vùng dữ liệu |
| Topic nguồn | **commerce.orders.v1** | Schema sự kiện, event key, tần suất và retention |
| Bảng silver | **prod.silver.orders** | Grain, cột, phân loại, job tạo bảng, chất lượng |
| Cột silver | **prod.silver.orders.total_amount_vnd** | DECIMAL(20,0), VND, quy tắc giá trị và mô tả |
| Bảng gold | **prod.gold.fct_sales_daily** | Grain một ngày, cách tính gross_sales_vnd, lịch tạo |
| Data product | **dp-commerce-daily-sales** | Người tiêu thụ, interface, data contract, SLO, access request |

Nếu người dùng tìm “đơn hoàn tất”, catalog nên trả được cả **bảng gold dành cho BI** và **nguồn silver dùng khi cần truy nguyên**, đồng thời cho biết nên dùng đối tượng nào cho mục đích nào.

## 5. Quy trình lập danh mục có thể lặp lại

### Bước 1 — Xác định phạm vi và hệ quy chiếu

Xác định miền nghiệp vụ, môi trường (**dev/test/prod**), hệ lưu trữ, đối tượng cần kiểm kê, đối tượng tiêu thụ và trách nhiệm cập nhật. Đặt quy tắc định danh để hai asset cùng tên nhưng khác hệ hoặc môi trường không bị nhập làm một.

Một quy tắc đặt tên có thể là:

~~~text
dataset:   dataset-<domain>-<concept>
asset:     <environment>.<database-or-catalog>.<schema>.<object>
field:     <asset-qualified-name>.<field-path>
product:   dp-<domain>-<business-capability>
~~~

Dấu phân cách ở ví dụ trên chỉ minh họa; nếu engine dùng ba thành phần thay vì bốn, lưu **platform** và **environment** ở các trường riêng để định danh vẫn duy nhất.

### Bước 2 — Thu thập tài sản kỹ thuật

Đọc metadata từ metastore, information_schema, hệ quản lý table format, schema registry hoặc API của kho dữ liệu; thu được danh sách bảng, view, field, type, partition, location và thời điểm cập nhật metadata. Đối với streaming, lấy topic và schema phiên bản. **Quét schema chỉ tạo bộ khung kỹ thuật**, chưa thể suy ra đúng định nghĩa nghiệp vụ hoặc độ tin cậy.

Ví dụ kiểm kê bảng và cột từ một cơ sở dữ liệu hỗ trợ **information_schema**:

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
WHERE table_schema IN ('silver', 'gold')
ORDER BY table_schema, table_name, ordinal_position;
~~~

Tên schema và mức độ hỗ trợ **information_schema** tùy database/engine; câu truy vấn trên là điểm bắt đầu, không bao quát mọi định dạng hay topic. Với Spark SQL có metastore phù hợp, có thể tra cứu:

~~~sql
SHOW TABLES IN silver;
DESCRIBE TABLE EXTENDED silver.orders;
~~~

Trong pipeline Spark, có thể bổ sung schema đọc từ DataFrame, thông tin partition, snapshot và lịch sử commit từ table format khi engine cung cấp. Việc asset xuất hiện trong metastore **không chứng minh dữ liệu còn được cập nhật**; cần đối chiếu với lần chạy pipeline gần nhất.

### Bước 3 — Gắn danh tính nghiệp vụ và phân tầng

Ghép những tài sản kỹ thuật cùng biểu diễn một khái niệm vào dataset logic; phân biệt raw/bronze, standardized/silver, curated/gold, môi trường và độ tin cậy. Ghi rõ **nguồn ưu tiên** (nếu có nhiều bản có ý nghĩa tương tự) và mục đích dùng của từng bản.

### Bước 4 — Bổ sung mô tả và trách nhiệm

Với mỗi dataset/bảng/cột quan trọng, ghi description có thể kiểm chứng, owner kỹ thuật, steward nghiệp vụ, tài liệu quy tắc, business glossary và đầu mối hỗ trợ. Description tốt trả lời **“đại diện cho điều gì, không bao gồm điều gì, ở grain nào?”** thay vì lặp lại tên bảng.

Ví dụ mô tả yếu: “Bảng doanh số theo ngày”. Mô tả có thể sử dụng: “Một dòng mỗi ngày đặt hàng theo Asia/Ho_Chi_Minh; tổng total_amount_vnd cho các đơn completed, chưa trừ hoàn tiền; làm mới sau khi xử lý dữ liệu của ngày trước”.

### Bước 5 — Kiểm kê field và phân loại dữ liệu nhạy cảm

Đặt loại dữ liệu, nullability, đơn vị, timezone, enum và quy tắc kiểm tra cho các field. Phối hợp với người có thẩm quyền để xác định dữ liệu cá nhân, tài chính hoặc hạn chế chia sẻ; áp dụng nhãn ở cấp bảng và field. Chính sách truy cập, masking hoặc row filtering phải được thực thi ở hệ quản lý quyền tương ứng.

### Bước 6 — Gắn lineage và chất lượng

Liên kết asset nguồn, pipeline Spark, các model dbt và asset đầu ra. Kết hợp những kiểm tra có thể đo được, chẳng hạn **order_id không null và không trùng**, status thuộc tập hợp đã định, số bản ghi và độ trễ nạp nằm trong ngưỡng. Trên trang catalog, nên thể hiện **lần kiểm tra gần nhất và kết quả**, tránh biến một nhãn “trusted” thành cam kết không có dữ liệu chứng minh.

### Bước 7 — Định nghĩa sản phẩm dữ liệu

Chỉ xuất bản data product khi có **người dùng/mục tiêu sử dụng**, **owner chịu trách nhiệm**, **interface rõ ràng**, **mô tả hợp đồng**, **SLO**, **cách yêu cầu quyền truy cập**, và **cơ chế thông báo thay đổi**. Một bảng mới tạo chưa tự trở thành data product.

### Bước 8 — Công bố, xác minh và duy trì

Đưa metadata vào catalog có tìm kiếm; kiểm thử bằng các truy vấn của người tiêu thụ (“tìm bảng bán hàng theo ngày”, “ai sở hữu total_amount_vnd?”, “trường nào nhạy cảm?”). Định kỳ đồng bộ schema, kiểm tra chênh lệch giữa bản quét và tài liệu đã khai báo, cập nhật owner khi đổi nhóm và đánh dấu deprecated trước khi ngừng cung cấp.

## 6. Ví dụ khai báo metadata dưới dạng YAML

YAML sau minh họa một **registry nội bộ**, **không phải schema chuẩn** bắt buộc của OpenMetadata, DataHub hay dbt. Trong hệ thống thật, ánh xạ các khóa này sang mô hình của nền tảng catalog được chọn.

~~~yaml
catalog_version: 1
datasets:
  - id: dataset-commerce-orders
    name: Don hang
    domain: commerce
    description: >
      Don hang tu he thong giao dich, gom cac ban ghi duoc chuan hoa.
    technical_owner: team-data-commerce
    business_steward: team-commerce-operations
    tags: [orders, curated]
    assets:
      - platform: lakehouse
        environment: prod
        qualified_name: prod.silver.orders
        asset_type: table
        storage_format: iceberg
        grain: "1 row per order_id, current state"
        update_mode: micro_batch
        classification: internal
        columns:
          - name: order_id
            type: string
            nullable: false
            description: Stable identifier of an order
            tests: [not_null, unique]
          - name: customer_id
            type: string
            nullable: false
            description: Identifier linked to a customer profile
            classification: restricted
          - name: total_amount_vnd
            type: decimal(20,0)
            nullable: false
            unit: VND
            description: Order amount before refunds in this example
            tests: [not_null, non_negative]

data_products:
  - id: dp-commerce-daily-sales
    name: Tong gia tri don hoan tat theo ngay
    domain: commerce
    version: "1.0.0"
    technical_owner: team-data-commerce
    business_owner: team-commerce-operations
    description: >
      Tong gia tri don completed theo ngay dat hang Asia/Ho_Chi_Minh,
      chua tru hoan tien va dieu chinh.
    consumers: [sales-bi]
    interfaces:
      - type: table
        qualified_name: prod.gold.fct_sales_daily
        grain: "1 row per order_date"
    freshness_slo: "Data for day D ready by 09:00 ICT on D+1"
    access_request: "Internal data access workflow"
    classification: internal
    depends_on: [prod.silver.orders]
~~~

Ví dụ viết ASCII trong các chuỗi metadata để dễ copy giữa các hệ thống; khi công cụ hỗ trợ Unicode, **mô tả hiển thị nên dùng tiếng Việt có dấu** và thuật ngữ nhất quán. Các mục như **access_request** phải trỏ đến quy trình thực có thể thực hiện, không dùng nguyên chuỗi ví dụ khi đưa vào môi trường production.

Đọc YAML theo các quan hệ:

- **dataset-commerce-orders** là dataset logic; bản ghi có thể mở rộng danh sách asset để bao gồm topic nguồn và bảng bronze.
- **prod.silver.orders** là asset được mô tả ở cấp bảng và field.
- **dp-commerce-daily-sales** là sản phẩm khác với dataset nguồn; interface là bảng **prod.gold.fct_sales_daily**.
- **depends_on** tạo liên kết tối thiểu, nhưng lineage thực tế còn cần job/model đã tạo ra bảng gold.

## 7. Dùng dbt để mô tả bảng và cột phân tích

Với pipeline dùng dbt, có thể đặt description, metadata và data tests ngay cạnh model. Ví dụ tài liệu **models/schema.yml** dành cho model **fct_sales_daily**:

~~~yaml
version: 2

models:
  - name: fct_sales_daily
    description: >
      Mot dong moi ngay dat hang theo Asia/Ho_Chi_Minh.
      gross_sales_vnd la tong gia tri don completed,
      chua tru hoan tien va dieu chinh.
    meta:
      domain: commerce
      technical_owner: team-data-commerce
      product_id: dp-commerce-daily-sales
      classification: internal
    columns:
      - name: order_date
        description: Ngay dat hang theo Asia/Ho_Chi_Minh
        data_tests:
          - not_null
          - unique
      - name: gross_sales_vnd
        description: Tong gia tri VND truoc hoan tien cho don completed
        data_tests:
          - not_null
~~~

Giả định model có đúng **một dòng mỗi ngày**, nên phép kiểm tra **unique** trên **order_date** phù hợp. Nếu grain thay thành ngày và kênh bán hàng, phải đổi kiểm tra thành khóa ghép hoặc test tương đương. Các kiểm tra nâng cao như số tiền không âm, completeness theo ngày hay reconciliation với nguồn cần bổ sung bằng generic/custom test thích hợp. **Tên cột, kiểu, mô tả và test cần khớp SQL của model thực tế**.

dbt có thể tạo tài liệu và các artifact phục vụ thu thập metadata bằng lệnh:

~~~bash
dbt docs generate
~~~

Thông thường, dbt tạo **manifest.json** và **catalog.json** trong thư mục artifacts/target theo cấu hình phiên bản và adapter: metadata model, dependency từ **ref()/source()**, mô tả và thông tin cấu trúc khi adapter hỗ trợ. Công cụ catalog có thể ingest những artifact này để dựng lineage và tìm kiếm; cần cấu hình lần thu thập, quyền đọc và cách ghép các định danh với asset đã quét từ metastore. Không mặc định việc có YAML dbt đã đồng nghĩa catalog bên ngoài được cập nhật.

## 8. Kết nối metadata tự động với vận hành DataOps

Một catalog duy trì thủ công sẽ nhanh chóng lỗi thời khi pipeline thay đổi. Nên xác định **nguồn sự thật** cho từng loại metadata và lịch đồng bộ.

| Nguồn | Metadata thu được | Cách sử dụng |
|---|---|---|
| Metastore / information_schema / table format | Bảng, schema, field, kiểu, partition, vị trí, snapshot tùy engine | Quét cấu trúc kỹ thuật và phát hiện drift |
| dbt | Model, description, test, dependency, owner trong **meta** | Ngữ nghĩa model và lineage biến đổi |
| Spark / orchestrator | Job, đầu vào/đầu ra, lịch chạy, thời điểm và trạng thái | Liên kết pipeline và độ trễ vận hành |
| Schema registry / streaming platform | Topic, schema version, event key, compatibility, retention theo hệ | Kiểm kê luồng sự kiện |
| Quality/observability system | Kết quả test, freshness, volume, incidents | Tín hiệu mức độ tin cậy |
| Registry quản trị / stewardship | Business glossary, owner, sensitivity, policy, data product contract | Ngữ nghĩa và trách nhiệm |

Luồng triển khai tham khảo:

~~~mermaid
flowchart LR
    A["Metastore và schema registry"] --> H["Harvester / Ingestion"]
    B["dbt artifacts"] --> H
    C["Job, lineage và quality events"] --> H
    H --> N["Chuẩn hóa ID và hợp nhất asset"]
    G["Owner, glossary, policy"] --> N
    N --> K["Catalog có tìm kiếm và API"]
    K --> V["Người dùng và kiểm tra DataOps"]
    V --> G
~~~

**Nguyên tắc hợp nhất:** Một asset vật lý có thể được quan sát bởi nhiều connector. Khóa đối chiếu cần ít nhất **platform + environment + qualified_name**, và phải xử lý alias/rename có chủ đích. Đừng để hai lần ingest tạo hai trang catalog trái ngược nhau cho cùng một bảng.

**Khi job kết thúc**, nên ghi nhận trạng thái và freshness theo event hoặc lịch thu thập. Với luồng streaming, catalog cần mô tả topic, consumer/producer và schema version; chỉ ghi “real-time” không thay cho phép đo end-to-end latency. Với batch, chỉ ghi “daily” không đủ nếu người dùng cần biết dữ liệu ngày D xuất hiện lúc mấy giờ ngày D+1.

**Drift schema** có thể gồm thêm cột, đổi kiểu, đổi nullability, đổi tên, xóa cột hoặc thay đổi ý nghĩa mà schema kỹ thuật không đổi. Trong CI/CD, so sánh schema mới với contract đã công bố và đánh giá mức độ ảnh hưởng đến consumer. Cần gửi thông báo đến owner/consumer, không cập nhật lặng lẽ phần mô tả làm thay đổi nghĩa của số liệu.

## 9. Đóng gói một sản phẩm dữ liệu để có thể sử dụng được

Một bản ghi **data product** nên giống một bản cam kết sử dụng có người chịu trách nhiệm. Các mục cần có:

| Thành phần | Câu hỏi kiểm tra | Ví dụ sản phẩm ngày |
|---|---|---|
| **Purpose & consumers** | Ai dùng, quyết định nào được hỗ trợ? | Dashboard theo dõi giá trị đơn hoàn tất |
| **Owner & support** | Ai duy trì, liên hệ ở đâu? | Nhóm dữ liệu thương mại, kênh hỗ trợ nội bộ |
| **Interface** | Bảng, API hay file? Có cách kết nối và quyền đọc không? | **prod.gold.fct_sales_daily** |
| **Contract** | Schema, grain, đơn vị, ngữ nghĩa và thay đổi phiên bản ra sao? | Ngày địa phương; VND; status completed |
| **Freshness SLO** | Dữ liệu phải sẵn sàng khi nào và đo bằng cách nào? | Dữ liệu ngày D sẵn trước 09:00 ICT ngày D+1 |
| **Quality SLO** | Điều kiện nào khiến dữ liệu không được xem là đạt? | order_date duy nhất; không null; đối soát tổng nguồn |
| **Access & policy** | Phân loại, ai phê duyệt và kiểm soát ra sao? | Internal; quy trình xin quyền nội bộ |
| **Lineage & lifecycle** | Từ nguồn nào và khi đổi interface ai bị ảnh hưởng? | orders → dbt model → dashboard; version 1.0.0 |

Cần tách **SLO** (mục tiêu có thể đo), **SLA** (cam kết dịch vụ nếu tổ chức thỏa thuận) và **kết quả đo thực tế**. Ghi SLO 09:00 nhưng không có đo kiểm hoặc cảnh báo thì catalog mới là tài liệu, chưa thành cơ chế vận hành.

**Phiên bản hóa và thay đổi:** Bổ sung cột tùy chọn có thể ít ảnh hưởng; xóa cột, đổi đơn vị từ VND sang nghìn VND hoặc đổi grain thường là thay đổi phá vỡ hợp đồng. Công bố phiên bản mới, kiểm tra consumers qua lineage, mở giai đoạn chuyển đổi và gắn deprecation/replacement cho interface cũ. Không chỉ sửa mô tả mà giữ nguyên tên cột nếu đã đổi ý nghĩa.

## 10. Quyền truy cập và bảo mật khi xuất bản danh mục

Catalog tăng khả năng **khám phá** dữ liệu, không đồng nghĩa mọi người có quyền **đọc dữ liệu gốc**. Có thể cho phép tìm tên dataset và xem mô tả ở mức phù hợp, nhưng yêu cầu quyền riêng để truy cập bảng hoặc cột nhạy cảm.

Ví dụ, bảng silver có **customer_id** có thể liên kết tới hồ sơ khách hàng, trong khi bảng gold tổng hợp ngày không chứa customer_id. Người dùng BI có thể chỉ cần quyền đọc bảng gold. Việc mô tả cột trong catalog không cấp quyền đọc tự động; policy ở warehouse/lakehouse vẫn phải kiểm soát đúng vai trò. Metadata cũng có thể nhạy cảm nếu chứa thông tin cá nhân trong ví dụ, URI nội bộ bí mật hoặc mô tả tiết lộ dữ liệu hạn chế.

Ba lớp kiểm soát cần được phối hợp:

1. **Discovery policy**: ai xem được metadata, khả năng tìm kiếm và lineage.
2. **Data access policy**: ai có thể truy vấn, tải xuống, nhận masking, row-level filtering.
3. **Audit**: ai yêu cầu/cấp quyền, đã truy cập gì và thay đổi policy khi nào.

Việc gắn nhãn **restricted** là đầu vào cho cơ chế quản trị; cần có kiểm tra quyền thực tế bằng vai trò được cấp, tránh coi tag là biện pháp bảo mật hoàn chỉnh.

## 11. Kiểm tra độ hoàn thiện và sức khỏe của catalog

Không nên đánh giá catalog chỉ bằng **số lượng bảng đã quét**. Đặt các chỉ số có mẫu số rõ ràng để thấy khả năng sử dụng:

| Chỉ số | Cách đo gợi ý | Ý nghĩa |
|---|---|---|
| **Coverage** | Số asset production đã có catalog / tổng asset production phát hiện | Có bỏ sót tài sản không? |
| **Ownership completeness** | Asset quan trọng có owner hợp lệ / tổng asset quan trọng | Có người chịu trách nhiệm khi có sự cố không? |
| **Description completeness** | Field trọng yếu có mô tả hợp lệ / tổng field trọng yếu | Người dùng hiểu được nội dung không? |
| **Classification coverage** | Field cần phân loại đã được phê duyệt / tổng field cần phân loại | Có lỗ hổng quản trị không? |
| **Lineage coverage** | Asset gold có nguồn và job đầu vào xác định / tổng asset gold | Có đánh giá được tác động thay đổi không? |
| **Freshness compliance** | Số kỳ đáp ứng SLO / tổng kỳ được đo | Sản phẩm có đúng hạn không? |
| **Staleness** | Số asset có metadata quá hạn hoặc owner không còn hiệu lực | Danh mục có đang lỗi thời không? |

Ví dụ có 80/100 asset production được lập catalog thì coverage là **80%**; nếu chỉ 48/80 asset được lập danh mục có owner, ownership completeness trên nhóm đã lập danh mục là **60%**, còn nếu đo trên toàn bộ asset thì là **48%**. **Phải ghi mẫu số** để tránh so sánh sai.

Khi kiểm toán một bản ghi catalog, tự hỏi:

- ID có duy nhất và khớp hệ nguồn không? Có trùng object dưới tên khác không?
- Description và grain có được owner xác nhận, nhất là các chỉ số tài chính không?
- Các cột nhạy cảm có được nhận diện và policy thực sự được áp dụng không?
- Lần quét schema và chất lượng gần nhất là khi nào? Có drift chưa xử lý không?
- Lineage có đi tới mô hình và sản phẩm mà người dùng thực sự tiêu thụ không?
- Có thể tìm thấy đường dẫn yêu cầu quyền và người giải đáp sự cố không?

## 12. Những lỗi phổ biến và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ đồng bộ tên bảng/cột | Có catalog nhưng người dùng không hiểu ý nghĩa | Bổ sung business description, grain, glossary và steward |
| Đồng nhất dataset với mọi bảng bronze/silver/gold | Nhiều bản sao khó phân biệt, chọn sai nguồn | Tạo dataset logic và liên kết các asset theo tầng |
| Không có qualified name và môi trường | Nhập nhầm dev với prod hoặc trùng bảng giữa engine | Khóa định danh có platform, environment, object path |
| Coi data product chỉ là một table | Thiếu owner, SLO, contract, consumer | Công bố interface kèm cam kết sử dụng và kênh hỗ trợ |
| Suy diễn nhạy cảm từ tên cột một cách tuyệt đối | Bỏ sót PII hoặc phân loại sai | Kết hợp quét tự động và xác nhận từ người chịu trách nhiệm |
| Mô tả chỉ số mà không định nghĩa timezone/đơn vị/grain | Các báo cáo cho ra số khác nhau | Ghi rõ cách tính và các ngoại lệ, thử đối soát |
| Không đồng bộ metadata sau triển khai | Tài liệu không còn khớp bảng thực tế | Thu thập định kỳ và kiểm tra contract trong CI/CD |
| Đánh dấu “trusted” khi test đã cũ | Người dùng đánh giá sai độ tin cậy | Hiển thị kết quả test, timestamp, tình trạng sự cố |

## 13. Bài thực hành: đăng ký một nguồn và một sản phẩm

**Đề bài:** Từ tình huống đơn hàng ở mục 4, lập danh mục tối thiểu cho **dataset-commerce-orders**, **prod.silver.orders** và **dp-commerce-daily-sales**. Người dùng BI cần tổng giá trị đơn completed theo ngày, trong khi nhóm vận hành cần truy lại đơn gốc khi số liệu lệch.

**Dữ kiện đã cho:**

- Bảng silver: một dòng cho mỗi **order_id** hiện hành; chứa **customer_id**, **ordered_at** (UTC), **status**, **total_amount_vnd** (VND) và **ingested_at** (UTC).
- Product gold: một dòng mỗi **order_date** tại **Asia/Ho_Chi_Minh**; **gross_sales_vnd** là tổng total_amount_vnd của đơn completed theo ngày đặt hàng; ví dụ chưa tính hoàn tiền/điều chỉnh.
- Cam kết vận hành mẫu: dữ liệu ngày D sẵn sàng trước **09:00 ICT ngày D+1**.
- Vai trò mẫu: kỹ thuật do **team-data-commerce** phụ trách, ngữ nghĩa do **team-commerce-operations** xác nhận.

**Yêu cầu thực hiện:**

1. Lập bản ghi dataset và asset với ID, qualified name, owner, description, grain, nguồn, cập nhật và phân loại.
2. Mô tả ít nhất năm cột silver, ghi rõ type, unit/timezone, nullable và kiểm tra chất lượng thích hợp; đánh dấu nguy cơ dữ liệu cá nhân với **customer_id**.
3. Lập data product có interface, consumers, định nghĩa chỉ số, SLO, access request và lineage.
4. Nêu phương án phát hiện và xử lý thay đổi nếu **total_amount_vnd** bị đổi tên trong schema nguồn.

### Gợi ý tự đối chiếu

- Dataset logic là “Đơn hàng”; bảng silver là **asset**; bảng gold là **interface** của một **data product**. Không gộp ba đối tượng thành một bản ghi.
- Đơn vị phải là **VND**, timestamp **ordered_at** lưu UTC, còn ngày nhóm phải được quy đổi sang **Asia/Ho_Chi_Minh**. Hai ngày này không được dùng lẫn.
- Các kiểm tra ít nhất gồm **order_id NOT NULL/UNIQUE**, **status trong tập giá trị cho phép**, **total_amount_vnd NOT NULL và không âm** theo quy tắc dữ liệu giả định; cân nhắc kiểm tra số kỳ dữ liệu theo ngày.
- **customer_id** là định danh có thể liên kết về người; chính sách phân loại cần được chủ sở hữu phê duyệt và quyền đọc được thực thi ở hệ lưu trữ.
- Thay đổi tên cột phải được phát hiện bằng schema diff, đánh giá lineage sang bảng gold, kiểm thử SQL/dbt model và thông báo consumer; nếu đổi contract công khai thì cần kế hoạch phiên bản/chuyển đổi. Không chỉ sửa YAML mà bỏ qua pipeline.

## 14. Ghi nhớ khi ứng dụng trong dự án

Một catalog hữu ích phải trả lời được đồng thời bốn câu hỏi: **“Có dữ liệu gì?”**, **“Nó thực sự có nghĩa gì?”**, **“Dùng nó thế nào và có đáng tin không?”**, **“Ai chịu trách nhiệm?”**. Với kỹ sư dữ liệu, công việc không dừng ở đăng ký schema: phải liên kết dataset logic với bảng, cột, pipeline và sản phẩm dữ liệu; thu thập metadata từ Spark, dbt, metastore và các hệ DataOps; đồng thời để owner nghiệp vụ xác nhận định nghĩa, chính sách và cam kết tiêu thụ.

Khi các cấp này nhất quán, người dùng tìm đúng nguồn dữ liệu nhanh hơn, nhóm vận hành xác định ảnh hưởng của thay đổi chính xác hơn và các sản phẩm trên warehouse/lakehouse có hợp đồng sử dụng rõ ràng.
