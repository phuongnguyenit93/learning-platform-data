# Kiểm tra độ đầy đủ và các khoảng trống của lineage tự động

Khi một pipeline báo “đã bật lineage”, điều đó **không đồng nghĩa toàn bộ đường đi của dữ liệu đã được ghi nhận**. Công cụ có thể thấy quan hệ giữa hai bảng dbt nhưng bỏ qua bản trích xuất CSV; thấy công việc Spark đọc và ghi bảng nhưng không biết cột nào tạo ra cột nào; hoặc vẫn hiển thị đồ thị cũ sau khi pipeline chuyển sang nguồn khác. Nếu người vận hành tin tưởng một đồ thị thiếu cạnh, họ có thể bỏ sót tác động của thay đổi schema, cấp quyền nhầm cho dữ liệu nhạy cảm hoặc không truy ra nguyên nhân báo cáo sai số.

Bài học thuộc chương **Nguồn gốc dữ liệu (Data Lineage)** của module **DATA_ENGINEERING**. Trong phạm vi xây dựng kho dữ liệu/lakehouse, xử lý batch/streaming, điều phối tác vụ, kiểm tra chất lượng và vận hành DataOps với dbt, Spark cùng các công cụ liên quan, chúng ta cần **đánh giá chất lượng của chính metadata lineage** như đánh giá chất lượng dữ liệu.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích khác biệt giữa lineage **được công cụ thu thập**, **đường đi thực tế** và **phạm vi cần chứng minh** cho một mục đích sử dụng.
2. Thiết kế một **tập tham chiếu có bằng chứng** để so sánh đồ thị lineage tự động, tính coverage và nhận diện cạnh thiếu, cạnh sai hoặc thiếu độ chi tiết.
3. Phân biệt các khoảng trống do dbt, Spark, SQL động, tác vụ orchestration, streaming, API, file thủ công, BI và thay đổi môi trường.
4. Thực hiện đối soát ở cấp **tài sản**, **tác vụ**, **bảng**, **cột**, **đường đi đầu cuối** và **thời điểm**.
5. Đặt tiêu chí chặn xuất bản, cảnh báo, quy trình khắc phục và kiểm thử hồi quy để lineage được duy trì trong DataOps.

## 2. “Lineage đầy đủ” có nghĩa là gì?

Lineage mô tả cách một tài sản dữ liệu bắt nguồn từ tài sản khác và đi qua các hoạt động xử lý. Tùy hệ thống, đồ thị có thể biểu diễn:

- **Dataset/table lineage:** bảng, view, topic hoặc tệp nào cung cấp dữ liệu cho tài sản nào.
- **Column/field lineage:** trường đầu ra được tính hoặc chuyển từ những trường đầu vào nào.
- **Process/job lineage:** job, DAG task, notebook, câu SQL hoặc phiên chạy nào đọc/ghi dữ liệu.
- **Runtime lineage:** những đọc/ghi nào thực sự xảy ra trong một lần chạy xác định.
- **Logical/design lineage:** quan hệ dự kiến từ mã, manifest, cấu hình hoặc hợp đồng dữ liệu, dù chưa chạy.

Một ví dụ:

~~~mermaid
flowchart LR
    A[CRM: customers] --> B[Ingestion]
    B --> C[bronze.customers]
    C --> D[dbt dim_customer]
    D --> E[silver.dim_customer]
    E --> F[BI dashboard]
    E --> G[CSV export]
~~~

Nếu công cụ thu thập các cạnh đến **silver.dim_customer** nhưng không biết **BI dashboard** và **CSV export**, đồ thị vẫn có vẻ hợp lý khi nhìn từ pipeline ETL. Tuy vậy, đối với câu hỏi “những nơi nào sẽ bị ảnh hưởng nếu thay đổi dữ liệu khách hàng?”, lineage ấy còn thiếu phạm vi tiêu thụ.

**Độ đầy đủ (completeness)** là mức độ lineage hiện có bao phủ được các **tài sản, quan hệ, thuộc tính và thời điểm nằm trong phạm vi đánh giá**. Không có một phần trăm đầy đủ tuyệt đối cho mọi mục đích. Muốn đo được, phải nói rõ **ranh giới hệ thống**, **mức chi tiết**, **cửa sổ thời gian**, **tập chuẩn tham chiếu** và **tiêu chí chấp nhận**.

Độ đầy đủ khác với:

| Thuộc tính | Câu hỏi kiểm tra | Ví dụ lỗi |
| --- | --- | --- |
| **Completeness** | Thiếu tài sản, cạnh hay đường đi nào? | Bỏ sót bước xuất CSV |
| **Correctness/accuracy** | Cạnh được vẽ có đúng với mã hoặc runtime không? | Gán sai nguồn cho cột doanh thu |
| **Freshness** | Metadata phản ánh phiên bản pipeline hiện tại chưa? | Vẫn trỏ đến bảng đã ngừng dùng |
| **Granularity** | Mức chi tiết đủ để trả lời câu hỏi chưa? | Chỉ biết bảng nguồn, không biết cột nguồn |
| **Consistency** | Định danh và ngữ nghĩa có thống nhất giữa các hệ không? | Cùng một bảng thành hai node khác nhau |
| **Traceability/evidence** | Có bằng chứng và phiên bản để kiểm tra không? | Cạnh “tự suy ra” nhưng không biết từ đâu |

Một đồ thị có **100% số bảng trong kho** vẫn có thể thiếu phần lớn liên kết đến dịch vụ bên ngoài. Vì thế, luôn ghi cả tử số và mẫu số, không chỉ hiển thị một con số coverage.

## 3. Xác định phạm vi trước khi đo

### 3.1. Tập tài sản và ranh giới

Trước khi chạy kiểm tra, lập inventory của các thành phần liên quan:

| Lớp | Tài sản cần xem xét | Nguồn bằng chứng có thể dùng |
| --- | --- | --- |
| Nguồn | CSDL nghiệp vụ, API, file, CDC stream, message topic | Registry nguồn, cấu hình ingestion, hợp đồng dữ liệu |
| Ingestion | Connector, landing bucket, raw/bronze tables | Config connector, log ghi/đọc, manifest file |
| Biến đổi | dbt models, Spark jobs, SQL view, UDF, notebook | Mã, manifest, compiled SQL, job plan, sự kiện runtime |
| Điều phối | DAG, task, lịch, trigger, retry | Cấu hình orchestrator và các phiên chạy |
| Lưu trữ | Silver/gold tables, materialized view, object storage | Catalog, schema, transaction log và query history |
| Tiêu thụ | BI dataset, dashboard, API, ML feature, extract CSV | Cấu hình BI/API, lịch xuất, log truy cập hợp lệ |

Ghi rõ **môi trường** (dev/staging/prod), **namespace/catalog**, **database/schema**, **loại tài sản**, **vùng lưu trữ**, **mức chi tiết** và **khoảng thời gian**. Chẳng hạn **prod.analytics.orders** và **dev.analytics.orders** phải là hai định danh khác nhau. Khi có lịch sử đổi tên, cần bảng ánh xạ định danh và phiên bản, không tự gộp tùy tiện.

### 3.2. Xác định câu hỏi cần trả lời

Cùng một hệ thống có thể yêu cầu coverage khác nhau:

1. **Impact analysis:** từ cột nguồn đến các báo cáo và ứng dụng chịu ảnh hưởng.
2. **Incident debugging:** từ số liệu sai trên dashboard quay về dữ liệu và job trong phiên chạy liên quan.
3. **Quản trị dữ liệu nhạy cảm:** theo dấu trường PII từ nguồn đến bản sao, view, export và consumer.
4. **Kiểm tra tuân thủ/hợp đồng dữ liệu:** chứng minh dữ liệu đã trải qua bước kiểm tra, làm sạch hoặc phê duyệt trước khi publish.

Với impact analysis ở cấp cột, lineage chỉ có cấp bảng là **chưa đủ**, dù các cạnh bảng đều chính xác. Với sự cố theo từng phiên chạy, lineage thiết kế không thể thay thế bằng chứng runtime.

## 4. Tạo baseline (tập tham chiếu) có thể kiểm chứng

Vấn đề khó nhất của phép đo coverage là **mẫu số**: làm sao biết có bao nhiêu cạnh hoặc đường đi phải tồn tại khi chính đồ thị tự động có thể bỏ sót chúng?

Không nên dùng “tất cả cạnh hiện thu được” làm mẫu số, vì một bộ thu thập chỉ ghi một cạnh sẽ tự báo đạt 100%. Thay vào đó, lập **expected lineage** từ các bằng chứng độc lập ở những luồng quan trọng.

### 4.1. Các cách xây baseline

- **Theo hợp đồng và kiến trúc:** data flow, schema contract, bản thiết kế ingestion, đăng ký dataset, hợp đồng tích hợp bên ngoài.
- **Theo mã đã được xác nhận:** câu SQL/compiled SQL, dbt manifest, mã Spark, cấu hình job và những bảng đích khai báo.
- **Theo thực thi:** query history, I/O audit, log connector hoặc event của job ở khoảng thời gian cụ thể.
- **Theo người sở hữu:** người duy trì pipeline và người dùng downstream xác nhận bản trích xuất, dashboard hoặc API ngoài phạm vi quét.
- **Theo kiểm thử chủ động:** chạy luồng nhỏ với dữ liệu tổng hợp, kiểm tra tài sản và cột đã biết phải xuất hiện ở các điểm kiểm soát.

Không có nguồn nào hoàn hảo: mã có thể chứa nhánh không chạy; log có thể thiếu vì quá hạn lưu; người vận hành có thể bỏ sót bản sao thủ công. Baseline nên được **phiên bản hóa, ghi nguồn bằng chứng và có người duyệt**.

### 4.2. Schema kiểm kê cạnh

Một bản ghi cạnh tham chiếu có thể có các thuộc tính sau (tên trường chỉ là đề xuất trung lập với công cụ):

~~~yaml
edge_id: "lineage-042"
environment: prod
source: "warehouse.silver.orders"
target: "warehouse.gold.sales_daily"
relation: "data_flow"
granularity: dataset
valid_from: "2026-12-01T00:00:00Z"
evidence:
  kind: "compiled_sql_review"
  reference: "git-commit-and-job-version"
  verified_by: "data-platform-owner"
  verified_at: "2026-12-15T10:00:00Z"
criticality: high
~~~

Ở cấp cột, thêm **source_field**, **target_field**, **transformation_type** và khả năng nhận biết nhiều đầu vào tạo nên một đầu ra. Một phép tính doanh thu có thể phụ thuộc đồng thời vào **quantity**, **unit_price** và **discount**. Đừng biểu diễn quan hệ nhiều-ngõ-vào thành quan hệ một-một sai lệch.

**Lưu ý:** hai cạnh chỉ so sánh được khi chuẩn hóa cùng ngữ nghĩa. Quan hệ **job đọc dataset** khác quan hệ **dataset sinh dataset**; quan hệ lịch chạy **task A kích hoạt task B** không tự chứng minh dữ liệu từ A đi vào B.

## 5. Các chỉ số đo độ đầy đủ

Giả sử đã có:

- **E**: tập cạnh *được kỳ vọng* trong phạm vi mẫu chuẩn, đã kiểm chứng.
- **O**: tập cạnh *được công cụ quan sát* trong cùng phạm vi, cùng thời điểm và mức chi tiết.
- **M = E ∩ O**: các cạnh khớp sau chuẩn hóa định danh và ngữ nghĩa.

Khi đó:

\[
\operatorname{EdgeCoverage} = \frac{|M|}{|E|} \times 100\%
\]

Chỉ số này đo **mức thu hồi/recall so với baseline**, không chứng minh tất cả cạnh quan sát là đúng. Để đánh giá cạnh thừa hoặc sai:

\[
\operatorname{ObservedPrecision} = \frac{|M|}{|O|} \times 100\%
\]

Giả sử tập chuẩn gồm **12 cạnh**, công cụ báo **11 cạnh**, trong đó có **9 cạnh đúng**:

| Chỉ số | Tính toán | Kết quả |
| --- | --- | --- |
| Cạnh đúng trong phạm vi | \( |M| \) | 9 |
| Cạnh thiếu so với baseline | \(12 - 9\) | 3 |
| Cạnh quan sát không khớp baseline | \(11 - 9\) | 2 |
| **Edge coverage** | \(9 / 12\) | **75%** |
| **Precision trên mẫu** | \(9 / 11\) | **81,8%** |

Hai cạnh không khớp có thể là **cạnh sai** hoặc **cạnh thật mà baseline chưa biết**. Chưa xác minh thì gắn **unresolved**, không kết luận tất cả đều sai. Nếu baseline thực sự chỉ bao gồm mẫu được chọn, con số 75% chỉ đại diện **cho mẫu đó**; không quảng bá là coverage của toàn doanh nghiệp.

Cần đo thêm những chiều sau:

| Chỉ số | Mẫu số phù hợp | Điều phát hiện |
| --- | --- | --- |
| **Asset coverage** | Tài sản kỳ vọng trong inventory đã xác minh | Tài sản thiếu hẳn trên catalog/graph |
| **Dataset edge coverage** | Cạnh dataset được kiểm chứng | Thiếu quan hệ nguồn–đích ở cấp bảng |
| **Column edge coverage** | Quan hệ trường nguồn–đích đã xác minh | Missing mapping, UDF không giải thích |
| **Critical-edge coverage** | Cạnh được gắn mức quan trọng cao | Lỗ hổng trên đường báo cáo hoặc dữ liệu nhạy cảm |
| **End-to-end path coverage** | Các đường nguồn→consumer kỳ vọng | Đường đi đứt ở một hoặc nhiều đoạn |
| **Freshness compliance** | Cạnh thuộc diện phải cập nhật trong cửa sổ đo | Metadata chưa theo kịp pipeline |
| **Evidence coverage** | Cạnh cần có nguồn chứng minh | Cạnh không truy được bản phát sinh |

**Đường đi đầu cuối** chỉ được coi là đầy đủ khi mọi đoạn bắt buộc đã được xác minh ở mức chi tiết phù hợp. Không suy ra một đường đầy đủ chỉ vì node nguồn và node đích đều tồn tại. Cũng tránh nhân vô hạn các đường trong đồ thị có vòng lặp: nên xác định trước một **tập đường nghiệp vụ quan trọng** để kiểm tra.

Nếu không có baseline đáng tin cậy, báo **unknown/not assessed**, kèm phạm vi chưa biết. Tránh điền coverage bằng 0% hoặc 100% khi mẫu số chưa được xác định.

## 6. Quy trình đối soát lineage tự động

### Bước 1 — Chốt phiên bản và cửa sổ quan sát

Chọn cùng môi trường, nhánh mã, phiên bản mô hình, khoảng thời gian và phạm vi tài sản cho baseline và kết quả lineage. Với pipeline chưa chạy trong cửa sổ đã chọn, cần phân biệt **quan hệ logic đã xác minh** với **quan hệ runtime chưa được quan sát**.

### Bước 2 — Thu thập bằng chứng từ hai phía

Trích **expected** từ sơ đồ, mã, manifest và kết quả kiểm thử đã xác nhận. Trích **observed** từ catalog, event runtime, parser hoặc connector của hệ thống lineage. Lưu **bản chụp đồ thị** và metadata như source, ingestion timestamp, job run id, code version và phương thức phát hiện.

### Bước 3 — Chuẩn hóa định danh và kiểu quan hệ

Chuẩn hóa URI, tên catalog/database/schema/table, namespace, chữ hoa/thường theo quy tắc engine, đường dẫn object storage và alias sau đổi tên. Phân biệt:

- **data_flow:** một dataset được tạo hoặc tính từ dataset khác;
- **process_reads/process_writes:** một job đọc/ghi tài sản;
- **control_dependency:** một task phụ thuộc thứ tự chạy của task khác;
- **column_derivation:** trường đích được suy ra từ một hoặc nhiều trường nguồn.

Đừng “điền cạnh” chỉ bằng cách nối mọi bảng được cùng một job sử dụng. Một job đọc hai bảng để chạy kiểm tra chất lượng không có nghĩa cả hai đều sinh ra mọi cột ở bảng đích.

### Bước 4 — So khớp và gắn loại sai lệch

Đối chiếu cạnh theo **source, target, relation, granularity, environment, version/time**. Phân thành:

1. **Matched:** xuất hiện ở hai nguồn và có bằng chứng tương thích.
2. **Missing:** baseline có cạnh nhưng công cụ không ghi.
3. **Extra/unverified:** công cụ có cạnh nhưng baseline chưa chứng minh.
4. **Incorrect:** bằng chứng độc lập xác nhận cạnh quan sát không đúng.
5. **Stale:** từng đúng nhưng không đúng với phiên bản hoặc thời điểm hiện tại.
6. **Coarse/partial:** có dấu vết cấp bảng nhưng thiếu mapping cấp cột hoặc phép biến đổi cần thiết.
7. **Ambiguous:** chưa xác định được do alias, SQL động, nhánh điều kiện hoặc thiếu log.

### Bước 5 — Điều tra nguyên nhân và mức độ tác động

Với cạnh missing, tìm điểm mà bằng chứng ngừng xuất hiện: parser không đọc SQL? collector không nhận event? Event có nhưng pipeline ingest metadata lỗi? URI không khớp? Catalog lọc nhầm environment? Bản lineage đã quá hạn? Dữ liệu chạy bằng notebook thủ công nằm ngoài phạm vi quét?

Gắn **owner**, **mức ưu tiên**, **bằng chứng**, **tài sản bị ảnh hưởng**, **biện pháp sửa**, **thời hạn** và **trạng thái** cho mỗi gap. Ưu tiên theo tác động: đường PII ra consumer, báo cáo tài chính, bảng dùng chung hoặc pipeline hay đổi schema thường quan trọng hơn bảng thử nghiệm cô lập.

### Bước 6 — Xác minh lại và lưu test hồi quy

Sau khi sửa collector hoặc mapping, chạy lại cùng bộ dữ liệu/phiên bản tham chiếu. Kiểm tra **missing giảm và incorrect không tăng**; xác nhận đường nguồn→consumer thực sự được nối. Đưa ca lỗi vào bộ kiểm tra trước triển khai hoặc giám sát định kỳ.

~~~mermaid
flowchart TD
    A[Chọn phạm vi và câu hỏi] --> B[Lập baseline có bằng chứng]
    A --> C[Chụp observed lineage]
    B --> D[Chuẩn hóa và đối soát]
    C --> D
    D --> E{Đủ và đúng theo tiêu chí?}
    E -- Có --> F[Lưu bằng chứng và giám sát]
    E -- Không --> G[Phân loại gap, mức độ, owner]
    G --> H[Sửa collector / mã / mapping / quyền]
    H --> I[Chạy kiểm thử hồi quy]
    I --> D
~~~

## 7. Những điểm mù thường gặp khi thu thập tự động

| Hệ thống/bước xử lý | Khoảng trống thường gặp | Cách kiểm tra bổ sung |
| --- | --- | --- |
| **dbt** | Có dependency từ `ref()` nhưng thiếu downstream BI; macro, hook, SQL ngoại vi hoặc gọi bảng qua chuỗi động bị bỏ qua | Đối chiếu manifest, compiled SQL, source/exposure và hệ thống consumer thực |
| **Spark SQL/DataFrame** | Thu được bảng đọc/ghi nhưng thiếu lineage cấp cột qua UDF, RDD hoặc mã tùy biến | Kiểm tra plan/runtime event, mã biến đổi và mapping trường bằng test mẫu |
| **Orchestrator** | Chỉ có DAG task dependency, không biết tài sản mà task đọc và ghi | Kết hợp metadata input/output của task với I/O logs hoặc event của engine |
| **Stored procedure/dynamic SQL** | Parser tĩnh không biết tên bảng được tạo động lúc chạy | Bổ sung query history/runtime và kiểm thử các nhánh có thể xảy ra |
| **CDC/streaming** | Có topic nhưng thiếu relation đến bảng đích, sink đổi route theo payload, schema drift | So connector config, schema registry, log sink và phiên bản sự kiện |
| **Object storage/file** | Ghi tệp theo prefix động, tệp CSV ngoài catalog | Kiểm kê object, manifest, log export; chuẩn hóa URI và đường dẫn |
| **Notebook/manual job** | Chạy ngoài lịch điều phối chính, tạo bản sao không đăng ký | Kiểm tra job history, audit storage, quy trình đăng ký dataset |
| **BI/API/ML** | Công cụ lineage dừng ở bảng gold, không thấy dashboard, endpoint hoặc feature consumer | Đối chiếu cấu hình BI, dependency API, feature registry và quyền export |
| **Cross-account/cross-cloud** | Không thể nối namespace/định danh giữa hai miền hệ thống | Chuẩn hóa ID, thiết lập registry ánh xạ và đối soát hai phía |
| **Thay đổi schema/refactor** | Đổi tên cột, tách model, thay nguồn nhưng nhãn/cạnh cũ vẫn tồn tại | So commit, schema diff, lịch sử chạy và thời điểm xuất bản đồ thị |

### 7.1. dbt: đủ dependency chưa chắc đủ lineage cấp cột

dbt có thể cung cấp metadata về node và các dependency được khai báo trong dự án. Với mô hình dùng **`ref()`** hoặc **`source()`**, ta có thể dựng graph logic của các model. Tuy nhiên:

- Một **model phụ thuộc model khác** không nhất thiết chỉ ra **cột đích nào phụ thuộc cột nguồn nào**.
- Macro, SQL có điều kiện, thao tác bên ngoài luồng model và các hệ thống tiêu thụ cần được kiểm tra riêng.
- **Exposure** hỗ trợ mô tả consumer được khai báo, nhưng một dashboard chưa đăng ký vẫn có thể tồn tại.
- Kết quả build thành công cho biết job vận hành, không đủ để kết luận lineage toàn chuỗi đã bao phủ.

Kiểm tra thực tế nên đối chiếu **manifest**, **compiled SQL**, đối tượng thực trong warehouse và danh sách consumer do owner xác nhận. Nếu cấp cột là điều kiện kiểm soát, xây một số ca SQL đơn giản và phức tạp làm baseline: đổi tên cột, join, aggregate, window function và macro.

### 7.2. Spark: không đồng nhất plan, event và quan hệ nghiệp vụ

Spark cho phép diễn đạt cùng phép biến đổi bằng SQL, DataFrame API và mã tùy biến. Một tích hợp lineage có thể bắt được **input/output dataset** của job mà không phân giải được logic trong UDF. Ngoài ra, dữ liệu Spark đọc/ghi qua thư viện ngoài hoặc logic tự quản lý đường dẫn có thể không hiện đúng nếu connector không hỗ trợ.

Nếu sử dụng một giao thức/event như **OpenLineage**, nên kiểm tra ít nhất: định danh **job**, **run**, **input**, **output**, namespace nhất quán, thời điểm phát sự kiện, xử lý retry và phiên bản tích hợp. Sự kiện có **input/output** chưa chứng minh **column lineage** đã đầy đủ. Với pipeline phức tạp, cần kiểm thử thực nghiệm thay vì mặc định tin mọi lớp tích hợp.

### 7.3. Orchestration và streaming: thời điểm là một phần của bằng chứng

Task A chạy trước Task B là **phụ thuộc điều phối**; để kết luận dữ liệu A sinh ra được B sử dụng, cần bằng chứng về **output của A** và **input của B**. Tương tự, pipeline streaming có thể đổi topic đích, route theo nhánh hoặc nhận trường mới giữa các phiên bản schema. Lineage chỉ quét hàng đêm có thể **đúng cho ngày hôm trước nhưng sai ở thời điểm xảy ra sự cố**.

Gắn kết quả lineage với **run id**, **event time**, **ingestion time**, **schema version** và **thời điểm có hiệu lực** khi có thể. Xử lý event trễ, mất, trùng, hoặc retry để tránh tạo cạnh giả hoặc xóa nhầm cạnh vẫn còn hợp lệ.

## 8. Truy vấn đối soát: minh họa bằng SQL

Giả sử nhóm đã lưu hai bảng kiểm tra:

- `audit.expected_edges`: `scope_id, source_id, target_id, relation_type` cho các cạnh đã duyệt.
- `audit.observed_edges`: cùng các cột, là ảnh chụp công cụ lineage cho **chính scope_id** tương ứng.

Ví dụ SQL dưới dùng cú pháp phổ biến để phân loại **missing** và **extra** trong một phạm vi đã chuẩn hóa. Cần điều chỉnh cho dialect và lọc phiên bản/thời điểm trong triển khai thật:

~~~sql
WITH expected AS (
    SELECT DISTINCT source_id, target_id, relation_type
    FROM audit.expected_edges
    WHERE scope_id = 'prod-sales-dec-2026'
),
observed AS (
    SELECT DISTINCT source_id, target_id, relation_type
    FROM audit.observed_edges
    WHERE scope_id = 'prod-sales-dec-2026'
),
missing AS (
    SELECT e.source_id, e.target_id, e.relation_type, 'MISSING' AS gap_type
    FROM expected e
    WHERE NOT EXISTS (
        SELECT 1 FROM observed o
        WHERE o.source_id = e.source_id
          AND o.target_id = e.target_id
          AND o.relation_type = e.relation_type
    )
),
extra AS (
    SELECT o.source_id, o.target_id, o.relation_type, 'UNVERIFIED_EXTRA' AS gap_type
    FROM observed o
    WHERE NOT EXISTS (
        SELECT 1 FROM expected e
        WHERE e.source_id = o.source_id
          AND e.target_id = o.target_id
          AND e.relation_type = o.relation_type
    )
)
SELECT * FROM missing
UNION ALL
SELECT * FROM extra;
~~~

**Giới hạn của truy vấn:** nó chỉ phát hiện sai khác về *tập cạnh đã định nghĩa*. Nó chưa chứng minh một cạnh `UNVERIFIED_EXTRA` là sai, chưa phát hiện mapping cấp cột, chưa kiểm tra freshness, cũng chưa phát hiện tài sản hoàn toàn vắng khỏi cả baseline lẫn observed. Vì vậy cần kết hợp inventory, kiểm tra runtime và kiểm tra đường đi đầu cuối.

Một bảng quản lý gap tối thiểu nên có **gap_id, scope_id, gap_type, expected_asset/edge, observed_evidence, first_seen, last_seen, severity, owner, status, ticket, resolution_evidence**. Tránh lưu payload dữ liệu nhạy cảm nguyên văn làm bằng chứng; dùng mã job, đường dẫn đã kiểm soát hoặc hash tham chiếu khi phù hợp.

## 9. Xây bộ kiểm thử lineage trong DataOps

### 9.1. Các test có giá trị

| Kiểm thử | Dữ liệu vào/thiết lập | Điều kiện đạt |
| --- | --- | --- |
| **Known edge** | Một job tổng hợp từ bảng A sang B có bằng chứng rõ | Đồ thị có cạnh A→B đúng kiểu và environment |
| **Known column mapping** | `net_amount = quantity * unit_price - discount` | Cột đầu ra phụ thuộc đủ ba cột nguồn theo ngữ nghĩa engine hỗ trợ |
| **Known negative** | Hai bảng chỉ đồng xuất hiện trong task điều phối, không có data flow | Không suy ra cạnh data_flow giả |
| **Schema drift** | Thêm trường vào nguồn và truyền trường đó xuống bảng đích | Có lineage trường mới hoặc cảnh báo chưa đủ bằng chứng |
| **Rename/refactor** | Đổi tên bảng/cột và cập nhật mã | Mapping tên được xử lý; không giữ cạnh đang hoạt động trỏ nhầm |
| **Runtime gap** | Một nhánh job chỉ chạy khi có điều kiện | Metadata thể hiện phạm vi nhánh đã quan sát, không tự xem các nhánh chưa chạy là đã xác minh |
| **End-to-end** | Đường nguồn→bronze→silver→gold→dashboard được xác nhận | Tất cả đoạn bắt buộc và consumer có thể truy vết |
| **Failure/retry** | Job thất bại rồi chạy lại | Không ghi nhận đầu ra chưa được tạo như kết quả thành công |

Các test này nên dùng **dataset giả lập**, định danh nhất quán và kết quả mong đợi lưu dưới dạng dữ liệu kiểm thử. Không cần đưa bản ghi khách hàng thực vào bộ test.

### 9.2. Kiểm soát trong CI/CD và runtime

Tích hợp kiểm tra thành ba thời điểm:

1. **Khi thay đổi mã:** so dependency/compiled SQL, đánh dấu nguồn mới, cột mới và những chỗ mất coverage của tập luồng quan trọng.
2. **Khi chạy pipeline:** xác minh event đã đến hệ thu thập, có input/output, job run và environment đúng; theo dõi sự kiện thất lạc và độ trễ.
3. **Trước khi publish hoặc cấp quyền:** đánh giá đường đi từ nguồn đến tài sản gold/BI, kiểm tra PII hoặc dữ liệu quan trọng có đoạn lineage chưa rõ.

Một cấu hình quy tắc **minh họa**, không phải cú pháp của công cụ cụ thể:

~~~yaml
lineage_quality_gate:
  scope: "prod.customer_reporting"
  required_granularity: dataset
  thresholds:
    critical_edge_coverage: 1.0
    verified_end_to_end_paths: 1.0
    max_metadata_lag_minutes: 60
  on_failure:
    high_impact: block_publish
    other: alert_and_open_gap_ticket
  owner: data-platform-team
~~~

Các ngưỡng là **giả định để học**: tổ chức phải chọn dựa trên mức ảnh hưởng, khả năng thu thập và SLA. Đừng để chỉ số được “làm đẹp” bằng cách tự động loại các edge khó thu thập ra khỏi mẫu số. Nếu một tuyến quan trọng thiếu bằng chứng, có thể tạm dừng phát hành hoặc buộc phê duyệt ngoại lệ có thời hạn, thay vì lặng lẽ cho qua.

Các chỉ số vận hành hữu ích:

- Tỷ lệ **critical edges** đã kiểm chứng; số và tuổi của gap đang mở.
- **Lag** từ lúc pipeline thay đổi/chạy đến lúc catalog cập nhật.
- Số cạnh **stale**, **ambiguous** và **unverified_extra** theo công cụ/namespace.
- Tỷ lệ đường đầu cuối có đủ bằng chứng cho mỗi nhóm consumer.
- Số lần test hồi quy phát hiện mất lineage sau thay đổi schema, code hoặc connector.

Coverage cần đi kèm **trend và phạm vi**. Tăng coverage từ 70% lên 90% trên mẫu cố định có ý nghĩa; đổi mẫu số cùng lúc mà không công bố sẽ khiến kết quả khó so sánh.

## 10. Bài thực hành: tìm gap trong pipeline doanh thu

**Tình huống giả định:** Nhóm Data Engineering vận hành pipeline batch tạo báo cáo doanh thu:

~~~text
crm.customers ──ingest──> bronze.customers ──dbt──> silver.customers
orders.orders ──ingest──> bronze.orders ──Spark──> silver.orders
silver.customers ──join──┐
                         ├──> gold.customer_sales ──BI──> dashboard.sales
silver.orders ──join─────┘
gold.customer_sales ──export──> file.partner_monthly.csv
~~~

Mọi tài sản đều thuộc môi trường **prod**. Một lần kiểm tra ảnh chụp lineage cho thấy các cạnh kỳ vọng và quan sát như sau. Ký hiệu **A→B** là quan hệ `data_flow` cấp dataset; ở bài này, tất cả cạnh đều được owner xác minh từ mã và cấu hình pipeline.

| ID | Cạnh kỳ vọng | Công cụ đã ghi? | Mức độ |
| --- | --- | --- | --- |
| E1 | crm.customers → bronze.customers | Có | Thường |
| E2 | bronze.customers → silver.customers | Có | Thường |
| E3 | orders.orders → bronze.orders | Có | Thường |
| E4 | bronze.orders → silver.orders | Có | Thường |
| E5 | silver.customers → gold.customer_sales | Có | **Quan trọng** |
| E6 | silver.orders → gold.customer_sales | Có | **Quan trọng** |
| E7 | gold.customer_sales → dashboard.sales | **Không** | **Quan trọng** |
| E8 | gold.customer_sales → file.partner_monthly.csv | **Không** | **Quan trọng** |

Ngoài sáu cạnh **Có** ở trên, công cụ còn vẽ cạnh **bronze.customers → gold.customer_sales**. Owner kiểm tra mã triển khai hiện tại và xác nhận đây là **cạnh sai** do metadata cũ: bảng gold chỉ lấy khách hàng từ silver. Baseline gồm 8 cạnh; observed gồm 7 cạnh; 6 cạnh khớp.

### Nhiệm vụ

1. Tính **edge coverage** và **observed precision**. Chỉ ra số cạnh missing và incorrect.
2. Tính **critical-edge coverage** trên bốn cạnh E5–E8. Vì sao tỷ lệ này đáng quan tâm hơn tỷ lệ chung khi kiểm tra trước khi chia sẻ báo cáo?
3. Có hai đường đầu cuối cần xác minh: **crm.customers → dashboard.sales** và **orders.orders → file.partner_monthly.csv**. Có đường nào đã được chứng minh đầy đủ chỉ bằng observed graph không?
4. Đề xuất cách xác nhận E7, E8 bằng bằng chứng **độc lập** với công cụ lineage; nêu cách sửa vấn đề ở collector/catalog.
5. Giả sử ngày hôm sau Spark đổi tên **silver.orders** thành **silver.order_facts**, nhưng hệ thống thu thập vẫn nhận sự kiện chạy từ ngày trước. Hãy mô tả test phát hiện **stale lineage** và cách phân biệt thời điểm có hiệu lực.

### Gợi ý đối chiếu

| Câu | Kết quả mong đợi |
| --- | --- |
| 1 | Coverage = \(6/8 = 75\%\); precision = \(6/7 \approx 85{,}7\%\); missing = 2; incorrect = 1. |
| 2 | Critical-edge coverage = \(2/4 = 50\%\). Hai cạnh thiếu đều dẫn tới consumer, có nguy cơ bỏ sót downstream impact và đường xuất dữ liệu. |
| 3 | **Chưa có** đường nào đầy đủ trong observed graph vì mỗi đường cần ít nhất một cạnh consumer bị thiếu. |
| 4 | E7: kiểm tra cấu hình dataset/query của dashboard và chủ sở hữu BI. E8: kiểm tra job xuất, cấu hình output và manifest file. Chuẩn hóa danh tính consumer, bổ sung tích hợp hoặc đăng ký lineage có bằng chứng, xóa/đánh dấu lịch sử cạnh sai. |
| 5 | Đối chiếu code version, job run id, sự kiện input/output và mốc đổi tên; yêu cầu graph thể hiện cạnh hoạt động trỏ tới **silver.order_facts** sau thời điểm có hiệu lực, còn cạnh cũ chỉ hiện trong chế độ lịch sử. |

**Thử mở rộng:** Nếu muốn kiểm tra lineage cấp cột cho `gold.customer_sales.total_amount`, hãy lập một baseline chứa cột nguồn từ `silver.orders`, quy tắc lọc và phép tổng hợp. Sự tồn tại của E6 chỉ xác nhận dependency cấp bảng; chưa đủ để khẳng định cột `total_amount` đã có lineage cấp trường.

## 11. Lỗi đánh giá phổ biến

1. **Đo số node thay vì cạnh:** thấy đủ bảng nhưng không phát hiện bảng nào phụ thuộc bảng nào. Cần đo cả asset, edge và end-to-end path.
2. **Dùng output của chính công cụ làm baseline:** tỷ lệ luôn dễ đạt cao vì những quan hệ bị bỏ sót không nằm trong mẫu số. Cần đối chứng độc lập.
3. **Trộn môi trường và phiên bản:** quan hệ từ dev hoặc bản mã cũ bị nhận là cạnh đúng trong prod. Cần dùng định danh và hiệu lực theo thời gian.
4. **Đánh đồng task dependency với data flow:** đồ thị trông dày hơn nhưng chứa cạnh giả. Cần phân loại relation type và có negative test.
5. **Chỉ đo cấp bảng:** đủ để tìm tác động sơ bộ, thiếu để xác minh đường đi của một cột nhạy cảm hoặc phép tính. Cần đo column lineage khi bài toán yêu cầu.
6. **Bỏ qua đường tiêu thụ:** pipeline đến gold hoàn chỉnh nhưng dashboard, API, file xuất nằm ngoài graph. Cần kiểm kê và theo dõi consumer.
7. **Chỉ nhìn ảnh chụp một thời điểm:** không thấy độ trễ, event thất lạc hoặc lineage cũ. Cần theo dõi freshness và phiên bản.
8. **Xem cạnh extra là sai ngay:** baseline có thể còn thiếu. Cần phân loại unverified và điều tra trước khi xóa.
9. **Sửa thủ công mà không có test hồi quy:** lần nâng cấp connector tiếp theo lại tạo gap tương tự. Cần lưu ca kiểm thử và theo dõi kết quả qua các lần triển khai.

## 12. Câu hỏi ôn tập

1. Vì sao không thể kết luận lineage đạt 100% chỉ vì mọi bảng trong warehouse đều xuất hiện trên catalog?
2. Nếu một cạnh ở đồ thị tự động không có trong baseline, cần điều tra những khả năng nào trước khi gọi đó là cạnh sai?
3. Khi nào dependency từ `ref()` của dbt hoặc task dependency của orchestrator là bằng chứng **chưa đủ**?
4. Một hệ thống có edge coverage 95% nhưng thiếu cạnh duy nhất dẫn ra API xuất PII. Bạn đánh giá rủi ro thế nào và kiểm thử bổ sung ra sao?
5. Làm thế nào để phân biệt lineage sai do **thiếu collector**, do **namespace không khớp** và do **metadata đã stale**?
6. Vì sao kiểm thử lineage cấp cột cần xem xét phép JOIN, aggregation và UDF ngoài mapping tên trường?

**Ghi nhớ:** lineage tự động là **một nguồn bằng chứng có giới hạn**, không phải bản sao hoàn hảo của mọi luồng dữ liệu. Chất lượng lineage được kiểm chứng bằng phạm vi rõ ràng, baseline độc lập, so khớp cả cạnh đúng lẫn cạnh thiếu, kiểm tra thời gian và độ chi tiết, rồi đưa những gap quan trọng trở lại quy trình DataOps để khắc phục và kiểm thử hồi quy.
