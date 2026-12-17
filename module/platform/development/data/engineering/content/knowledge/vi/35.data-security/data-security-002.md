# Thiết kế xác thực, danh tính dịch vụ và quyền tối thiểu

## 1. Mục tiêu và bối cảnh

Trong **DATA_ENGINEERING**, một pipeline có thể thu thập dữ liệu từ API hoặc message broker, nạp dữ liệu vào lakehouse, biến đổi bằng Spark/dbt, điều phối bằng Airflow hoặc công cụ tương đương, kiểm tra chất lượng, xuất bảng phân tích và phục vụ dashboard. Mỗi chặng đều cần truy cập tài nguyên: kho đối tượng, metastore, data warehouse, secret manager, hệ điều phối, schema registry, catalog và dịch vụ quan sát.

Nếu mọi job cùng sử dụng một tài khoản quản trị có quyền rộng, sự cố lộ khóa hoặc một lỗi lập trình trong job có thể ảnh hưởng tới toàn bộ dữ liệu. **Thiết kế xác thực, danh tính dịch vụ và quyền tối thiểu** giúp giới hạn phạm vi ảnh hưởng, làm rõ ai thực hiện thao tác nào và tạo bằng chứng kiểm toán.

Sau bài học, bạn có thể:

1. Phân biệt **xác thực (authentication)**, **phân quyền (authorization)** và **ghi nhận hoạt động (audit/accountability)**.
2. Chọn cơ chế danh tính phù hợp cho **người dùng**, **ứng dụng** và **workload** chạy tự động, ưu tiên thông tin xác thực ngắn hạn.
3. Lập **ma trận quyền tối thiểu** theo danh tính, hành động, tài nguyên, môi trường và thời hạn.
4. Thiết kế cách một pipeline Spark/dbt truy cập kho dữ liệu và dịch vụ phụ trợ mà không cần dùng chung tài khoản quản trị.
5. Kiểm tra cả thao tác **được phép** và **bị từ chối**, đồng thời vận hành cấp quyền, thu hồi, giám sát và xử lý sự cố.

Các tên bảng, role, policy và địa chỉ trong bài đều là **ví dụ giả định**. Cú pháp quyền và cách phát hành token khác nhau giữa các cloud, warehouse và công cụ lakehouse; khi triển khai phải tra cứu tài liệu của nền tảng và xác nhận bằng kiểm thử thực tế.

## 2. Mô hình truy cập: ai, làm gì, ở đâu, trong điều kiện nào?

Một yêu cầu truy cập dữ liệu nên được phân tích thành năm phần:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| **Principal / subject** | Danh tính đang yêu cầu thao tác | service account **svc-orders-transform-prod** |
| **Action** | Thao tác cần thực hiện | SELECT, INSERT, MERGE, READ_SECRET, READ_TOPIC |
| **Resource** | Đối tượng bị tác động | **prod.bronze.orders_raw** |
| **Context / condition** | Điều kiện về môi trường, mạng, thời gian, workload hoặc thuộc tính | Chỉ job chuyển đổi ở môi trường prod, token còn hạn |
| **Decision & enforcement** | Hệ thống quyết định và thực thi cho phép/từ chối | IAM, engine SQL, object store, API gateway, data access policy |

Mô hình tư duy:

~~~mermaid
flowchart LR
    A["Người dùng hoặc workload"] --> B["Chứng minh danh tính"]
    B --> C["Identity provider / trust"]
    C --> D["Principal + credential ngắn hạn"]
    D --> E["Kiểm tra chính sách truy cập"]
    P["Role / policy / điều kiện"] --> E
    E -->|"Cho phép"| F["Data API / SQL engine / storage"]
    E -->|"Từ chối"| G["Access denied"]
    F --> H["Audit log"]
    G --> H
~~~

Xác thực trả lời **“bên yêu cầu là ai?”**; phân quyền trả lời **“danh tính này được làm gì với tài nguyên nào?”**. Kết quả xác thực hợp lệ **không có nghĩa** được đọc mọi dataset. Sau khi có quyền ở một API, principal cũng **không mặc nhiên** có quyền ở mọi hệ khác.

### 2.1. Phân biệt ba khái niệm cốt lõi

**Authentication (AuthN):** Xác minh danh tính qua SSO, khóa công khai, token được cấp bởi nhà phát hành tin cậy, mTLS hoặc cơ chế khác. Phải kiểm tra đúng issuer, audience, thời hạn, chữ ký và ràng buộc cần thiết cho cơ chế đã chọn.

**Authorization (AuthZ):** Kiểm tra quyền của principal trên tài nguyên theo vai trò, thuộc tính và chính sách hiện hành. Ví dụ tài khoản dbt có thể đọc một view đã giới hạn cột và ghi bảng gold nhưng bị từ chối đọc bảng dữ liệu khách hàng thô.

**Audit/accountability:** Ghi lại **principal, thời điểm, hành động, tài nguyên, kết quả và nguồn yêu cầu** để điều tra sự cố và chứng minh việc thực thi chính sách. Audit log cũng phải có chính sách retention và phân quyền phù hợp; log có thể chứa tên đối tượng hoặc dữ liệu nhạy cảm.

**Nguyên tắc mặc định:** không có quyền hợp lệ thì từ chối (**deny by default**), và không bổ sung quyền chỉ để vượt qua lỗi mà chưa phân tích nhu cầu thực.

## 3. Những loại danh tính trong nền tảng dữ liệu

### 3.1. Danh tính con người

Nhà phân tích, kỹ sư vận hành và quản trị viên nên truy cập qua **identity provider của tổ chức**, SSO và xác thực đa yếu tố (MFA) phù hợp với mức rủi ro. Phân quyền chủ yếu qua **nhóm/vai trò**, tách quyền đọc dữ liệu khỏi quyền chỉnh sửa pipeline, cấu hình IAM hay quản trị hạ tầng.

Ví dụ **grp-sales-analysts-prod** chỉ được xem dữ liệu tổng hợp đã công bố; **grp-data-platform-operators** xem trạng thái job, metric và audit cần thiết. Người trực vận hành **không nhất thiết** cần đọc giá trị của bảng khách hàng.

### 3.2. Danh tính dịch vụ (service identity)

Job tự động cần một danh tính máy không phụ thuộc phiên đăng nhập cá nhân. Tùy hệ thống, nó có thể được gọi là **service account**, **service principal**, **workload identity**, **managed identity** hoặc một role được giả định (assumed role).

Danh tính cần trả lời: **job nào sở hữu**, thuộc **môi trường nào**, được chạy bởi **runtime nào**, **được quyền truy cập gì**, **ai chịu trách nhiệm**, và **cách thu hồi** khi job dừng hoạt động.

Không sử dụng chung một danh tính cho ingestion, biến đổi, dbt, dashboard và CI/CD chỉ vì tất cả thuộc cùng nhóm Data Engineering. Nếu một job bị chiếm quyền, danh tính riêng giúp giới hạn khả năng đọc/ghi của kẻ tấn công.

### 3.3. Danh tính hạ tầng và danh tính ứng dụng

Một cluster Spark, scheduler, job pod, connector đọc Kafka, BI service, CI runner và ứng dụng API có thể sở hữu các danh tính khác nhau. Phân biệt:

- **Control-plane identity:** triển khai job, thay đổi lịch, tạo tài nguyên hoặc thay đổi cấu hình.
- **Runtime/data-plane identity:** thực sự đọc nguồn, biến đổi và ghi dữ liệu trong lúc job chạy.
- **Consumer identity:** đọc sản phẩm dữ liệu qua SQL/API/dashboard.
- **Security/audit identity:** đọc log, đánh giá quyền hoặc quản lý policy, thường không cần quyền sửa dữ liệu nghiệp vụ.

Scheduler có quyền **khởi chạy** một job không nên tự động có quyền **đọc toàn bộ nguồn dữ liệu** của job đó. Nếu platform hỗ trợ, scheduler truyền hoặc gán workload identity đã giới hạn cho từng task.

## 4. Chọn cách xác thực: con người và workload khác nhau

| Cơ chế | Dùng cho | Điều cần hiểu |
|---|---|---|
| **SSO + MFA** | Người dùng tương tác | Kiểm soát vòng đời người dùng, chính sách đăng nhập và xác minh bổ sung |
| **OpenID Connect (OIDC)** | Xác thực trên nền OAuth 2.0; đăng nhập và thiết lập danh tính tin cậy | ID token mang thông tin danh tính; phải xác minh đúng issuer, audience và chữ ký |
| **SAML** | SSO doanh nghiệp, nhất là tích hợp hệ thống cũ | Assertion cần kiểm tra chữ ký, đối tượng nhận và thời hạn |
| **OAuth 2.0 access token** | Ủy quyền truy cập API theo scope/audience | OAuth 2.0 là framework ủy quyền; **access token không tự động là bằng chứng đăng nhập** |
| **Workload identity / federation** | Job trên Kubernetes, cloud, CI/CD hoặc hệ điều phối | Runtime cung cấp danh tính nguồn tin cậy để nhận credential đích thường có thời hạn ngắn |
| **Managed identity / assumed role** | Workload chạy trên hạ tầng hỗ trợ | Hệ thống tự cấp hoặc trao đổi credential gắn với workload/role |
| **mTLS** | Giao tiếp dịch vụ với dịch vụ | Chứng chỉ hai bên xác minh endpoint khi có cấu hình trust và kiểm tra chứng chỉ đúng |
| **API key / static secret** | Hệ thống chưa hỗ trợ federation | Cần secret manager, scope hẹp, rotation, thời hạn/thu hồi và audit; nên tránh khi có giải pháp an toàn hơn |

**Không dùng ID token như access token** cho tài nguyên tùy ý. Hệ thống nhận token phải biết loại token, mục đích, audience và quan hệ tin cậy; một JWT có chữ ký hợp lệ vẫn có thể bị từ chối nếu phát hành cho hệ khác.

### 4.1. Luồng federation cho job tự động

Một thiết kế điển hình với workload chạy trên nền tảng hỗ trợ liên kết danh tính:

~~~mermaid
sequenceDiagram
    participant O as Orchestrator
    participant J as Job Spark/dbt
    participant I as Workload/Identity Provider
    participant S as Security Token Service
    participant W as Warehouse/Lakehouse
    O->>J: Khởi chạy job với workload identity
    J->>I: Nhận chứng cứ danh tính runtime
    I-->>J: Token định danh nguồn
    J->>S: Trao đổi token theo trust policy
    S->>S: Kiểm tra issuer, audience, subject, điều kiện
    S-->>J: Credential đích giới hạn và ngắn hạn
    J->>W: Truy cập bằng credential đích
    W->>W: Kiểm tra quyền bảng/schema/resource
    W-->>J: Dữ liệu hoặc Access denied
~~~

Các kiểm tra nên được cấu hình **trước** khi cho phép trao đổi token: danh tính nguồn thuộc tổ chức nào, namespace/repository/service account nào, workload nào được gán role, audience nào được chấp nhận, và credential đích chỉ dùng cho tài nguyên nào.

**Chống “confused deputy”:** Không tin mọi token đến từ cùng một issuer nếu nhiều workload chia sẻ issuer. Trust policy cần ràng buộc **subject** và các claim đủ cụ thể, chẳng hạn job/service account và môi trường được phép; tránh wildcard cho toàn bộ namespace hoặc mọi repository nếu phạm vi không cần thiết.

**Credential ngắn hạn** giảm cửa sổ lạm dụng nhưng không thay thế quyền tối thiểu. Job cần xử lý gia hạn an toàn nếu chạy lâu, và cần cơ chế thu hồi/ngừng cấp credential mới khi có sự cố.

### 4.2. Khi buộc phải sử dụng secret tĩnh

Nếu một nguồn dữ liệu cũ chỉ hỗ trợ mật khẩu/API key, hãy đặt secret trong **secret manager** thay vì repository, file cấu hình hoặc biến môi trường được commit. Cấp quyền đọc **đúng secret** cho **đúng runtime identity**, thiết lập rotation, phát hiện thất bại xác thực và kế hoạch thay thế.

Biến môi trường có thể là phương thức **truyền bí mật vào tiến trình** nhưng không mặc nhiên bảo mật: giá trị vẫn có thể bị lộ qua log, debug dump, process inspection hoặc việc chia sẻ môi trường sai cách. Không in giá trị secret/token trong CI log hay output của job.

## 5. Nguyên tắc quyền tối thiểu (least privilege)

**Least privilege** nghĩa là mỗi danh tính chỉ có tập quyền **tối thiểu đủ thực hiện nhiệm vụ đã phê duyệt**, trong **đúng phạm vi tài nguyên**, **đúng môi trường** và **đúng thời gian**.

Năm chiều cần kiểm soát:

1. **Identity:** Danh tính riêng theo workload và môi trường; không dùng tài khoản cá nhân cho automation.
2. **Action:** Chỉ cấp thao tác cần dùng, ví dụ SELECT thay vì ALTER/DROP, READ thay vì WRITE, hoặc quyền đọc một secret thay vì toàn bộ secret store.
3. **Resource:** Giới hạn database/schema/table, bucket/prefix, topic, API endpoint hoặc model.
4. **Context:** Giới hạn workload, nguồn cấp token, mạng, môi trường, thiết bị hoặc thuộc tính khác theo khả năng nền tảng.
5. **Time:** Credential, quyền nâng cao và quyền tạm thời có thời hạn; định kỳ xem xét nhu cầu tồn tại của role.

Quyền tối thiểu cũng là **phân tách nhiệm vụ (separation of duties)**: một identity chạy pipeline không nên có cả quyền sửa policy cấp cho chính nó hoặc xóa audit log. CI/CD identity được phép triển khai không mặc định là identity đọc PII production.

### 5.1. RBAC, ABAC và policy trên dữ liệu

**RBAC (role-based access control):** Gắn principal vào role có tập quyền được định nghĩa, giúp quản lý tập trung, ví dụ **role_sales_bi_reader** chỉ SELECT bảng gold được phép.

**ABAC (attribute-based access control):** Xét thêm thuộc tính của principal, tài nguyên và ngữ cảnh: domain, classification, environment, purpose, thời điểm hoặc điều kiện truy cập. Dùng khi chỉ role không diễn tả đủ chính sách.

**Row/column policies:** Giới hạn dòng theo vùng hoặc tổ chức, che dữ liệu nhạy cảm, chỉ cấp SELECT trên một số cột hoặc view được kiểm soát. Khả năng thực thi phụ thuộc engine; **tag phân loại trong catalog không tự thực thi chặn truy cập** trừ khi đã được nối với policy enforcement.

Một mô hình thường dùng là **RBAC cho quyền nền tảng**, phối hợp **ABAC/policy ở cấp dữ liệu** cho các nguồn nhạy cảm. Không giả định hai engine có cùng cách kế thừa role, hỗ trợ cột hoặc deny precedence.

### 5.2. Phân quyền tại nhiều lớp

| Lớp | Ví dụ kiểm soát | Sai lầm cần tránh |
|---|---|---|
| **Identity/IAM** | Ai được gọi API, lấy token, đọc secret, khởi chạy job | Gán role quản trị toàn hệ cho mọi service principal |
| **Orchestrator/CI** | Ai tạo/sửa DAG, deploy model, kích hoạt job, gán runtime role | Cho tác giả workflow tự ý chọn role production có quyền rộng |
| **SQL engine/metastore** | USAGE, SELECT, INSERT, UPDATE, CREATE, quyền trên view/cột | Chỉ kiểm tra warehouse GRANT mà quên đường đọc file trực tiếp |
| **Object storage** | Đọc/ghi theo bucket, prefix hoặc object | Quyền cả bucket khi chỉ cần một prefix |
| **Streaming/schema registry** | Read/write topic, consumer group, đọc/đăng ký schema | Dùng cùng quyền producer và consumer trên mọi topic |
| **Catalog/governance** | Quyền xem metadata, chỉnh classification, cấp policy | Cho người sửa mô tả catalog sửa luôn policy hoặc quyền đọc dữ liệu |
| **Audit/logging** | Ghi log không sửa/xóa; quyền xem log có kiểm soát | Cho pipeline xóa bằng chứng truy cập của chính mình |

Trong lakehouse, có thể tồn tại **hai đường truy cập**: qua SQL engine với policy ở catalog và đọc file/object trực tiếp bằng Spark hoặc SDK. Cần hiểu **hệ nào thực thi quyền tại mỗi đường**, ai sở hữu storage credential và liệu đường đọc trực tiếp có thể bỏ qua row/column policy hay không.

## 6. Ví dụ thiết kế: pipeline đơn hàng ở môi trường production

**Tình huống giả định:** Một doanh nghiệp xử lý đơn hàng theo lô nhỏ và cung cấp số liệu tổng hợp cho BI.

~~~mermaid
flowchart LR
    A["API / topic đơn hàng"] --> B["Ingestion job"]
    B --> C["bronze.orders_raw"]
    C --> D["Spark transform"]
    D --> E["silver.orders"]
    E --> F["dbt sales"]
    F --> G["gold.fct_sales_daily"]
    G --> H["BI / Data product"]
    J["Secret manager và Identity provider"] -.-> B
    J -.-> D
    J -.-> F
~~~

- **Ingestion:** Đọc API/topic nguồn, ghi bản gốc vào vùng bronze, gửi log và metric.
- **Spark transform:** Đọc bronze, kiểm tra schema/chất lượng, chuẩn hóa và MERGE vào silver.
- **dbt sales:** Đọc dữ liệu đã giới hạn cho tính toán, tạo hoặc cập nhật bảng gold theo ngày.
- **BI:** Chỉ SELECT bảng gold đã công bố; không cần quyền đọc dữ liệu định danh khách hàng từ silver/bronze.

Tài sản mẫu:

| Tài nguyên | Chức năng | Mức nhạy cảm minh họa |
|---|---|---|
| **commerce.orders.v1** | Topic sự kiện đơn hàng | Internal; có thể có trường định danh |
| **prod.bronze.orders_raw** | Dữ liệu gốc, có trường cá nhân | Restricted |
| **prod.silver.orders** | Đơn chuẩn hóa, gồm **customer_id** | Restricted |
| **prod.silver.v_sales_orders_input** | View chỉ cung cấp các cột cần cho tổng hợp | Internal sau khi xác minh chính sách |
| **prod.gold.fct_sales_daily** | Một dòng/ngày, tổng giá trị đơn hoàn tất | Internal |
| **secrets/orders_source_read** | Credential nguồn khi federation không áp dụng được | Secret |

Phải xác nhận view **v_sales_orders_input** không lộ định danh gián tiếp và quyền truy cập được engine thực thi đúng; chỉ việc không SELECT **customer_id** chưa tự chứng minh dữ liệu đã được ẩn danh đầy đủ.

### 6.1. Thiết kế danh tính cho từng công đoạn

| Danh tính/nhóm | Cần cho công việc | Quyền nên có | Quyền không cần |
|---|---|---|---|
| **svc-orders-ingest-prod** | Nhận sự kiện và ghi bronze | Consume **commerce.orders.v1**, ghi prefix/bảng bronze, ghi metric; đọc duy nhất secret nguồn nếu thật sự cần | Đọc PII của các dataset khác, DROP silver/gold, quản trị IAM |
| **svc-orders-transform-prod** | Spark bronze → silver | Đọc vùng bronze liên quan; MERGE/ghi silver liên quan; ghi kết quả quality | Đọc toàn kho gold, đổi policy, xóa audit log |
| **svc-orders-dbt-prod** | dbt silver → gold | SELECT **v_sales_orders_input**, ghi model gold thuộc phạm vi dbt; đọc metadata cần thiết | Đọc trực tiếp các cột khách hàng không dùng, sửa bảng ngoài domain |
| **grp-sales-analysts-prod** | Phân tích | SELECT **gold.fct_sales_daily**, xem tài liệu catalog liên quan | Đọc raw/PII silver, ghi dữ liệu, thay quyền |
| **svc-data-observability-prod** | Giám sát job, quality, access | Đọc metric, metadata vận hành và audit đã phân quyền | UPDATE/DELETE dữ liệu nguồn, xóa log |
| **svc-platform-deploy-prod** | Deploy cấu hình đã phê duyệt | Quyền triển khai job/model và gán role runtime đã cho phép | Quyền SELECT dữ liệu nghiệp vụ nếu deploy không cần |

**Môi trường độc lập:** Các tên có hậu tố **prod** không được tái sử dụng cho **dev/test**. Policy dev không cấp ngầm quyền đọc production. Cần kiểm tra cả khả năng một pipeline test bị cấu hình nhầm path trỏ tới bucket production.

### 6.2. Ma trận hành động/tài nguyên

Ký hiệu **R = read**, **W = write/merge theo nhu cầu**, **C = consume**, **— = không cấp**. Ma trận là yêu cầu nghiệp vụ cần chuyển thành policy thực tế, chưa phải policy có thể triển khai nguyên xi.

| Principal | Topic orders | Bronze raw | Silver orders | Silver view sales | Gold sales |
|---|---:|---:|---:|---:|---:|
| Ingest | C | W | — | — | — |
| Spark transform | — | R | W | — | — |
| dbt sales | — | — | — | R | W |
| BI analysts | — | — | — | — | R |
| Observability | — | — | — | — | — |

Trường hợp Spark cần đọc dữ liệu silver để thực hiện MERGE, phải bổ sung **quyền đọc đúng bảng silver**; engine có thể yêu cầu thêm quyền transaction/metadata. Với dbt, materialization **table, view, incremental, full-refresh** có hành động khác nhau: role sản xuất có thể cần CREATE/ALTER/DROP trong đúng schema được quản lý, nhưng không vì thế được quyền DROP toàn database.

## 7. Chuyển ma trận thành policy thực thi

### 7.1. Cấp quyền SQL trên schema và bảng

Ví dụ **SQL mang tính minh họa** cho role đọc view và ghi bảng gold:

~~~sql
-- Pseudo-SQL: cu phap ROLE, VIEW, GRANT khac nhau theo engine.
CREATE ROLE role_dbt_sales_prod;
CREATE ROLE role_sales_bi_prod;

GRANT USAGE ON SCHEMA prod.silver TO ROLE role_dbt_sales_prod;
GRANT SELECT ON VIEW prod.silver.v_sales_orders_input
    TO ROLE role_dbt_sales_prod;

GRANT USAGE ON SCHEMA prod.gold TO ROLE role_dbt_sales_prod;
GRANT SELECT, INSERT, UPDATE ON TABLE prod.gold.fct_sales_daily
    TO ROLE role_dbt_sales_prod;

GRANT USAGE ON SCHEMA prod.gold TO ROLE role_sales_bi_prod;
GRANT SELECT ON TABLE prod.gold.fct_sales_daily
    TO ROLE role_sales_bi_prod;
~~~

Cú pháp **không dùng trực tiếp trên mọi hệ quản trị**; có hệ chỉ hỗ trợ role ở cấp account/database, có hệ cần GRANT cho schema, có hệ dùng policy ngoài SQL. Đối với model do dbt tạo lại toàn bộ, quyền **CREATE/REPLACE** phải được xét riêng. Chỉ nên cấp cho schema/model thuộc phạm vi dự án và kiểm thử thao tác thật của adapter.

Nếu cột nhạy cảm không được engine hỗ trợ SELECT theo cột, ưu tiên **view/projection có chính sách truy cập phù hợp** hoặc cơ chế masking/row filtering đã được kiểm thử. Đừng ghi GRANT SELECT trên toàn bộ **prod.silver.orders** rồi dựa vào quy ước rằng query sẽ “không bao giờ” chọn cột nhạy cảm.

### 7.2. Policy tài nguyên cho job — YAML minh họa

Đây là **biểu diễn yêu cầu cho công cụ policy-as-code nội bộ**, không phải schema IAM của một nhà cung cấp:

~~~yaml
policy_version: 1
principal: svc-orders-transform-prod
environment: prod
purpose: normalize_orders
trust:
  allowed_runtime: spark-orders-transform
  workload_namespace: data-prod
  token_audience: lakehouse-prod
permissions:
  - resource: prod.bronze.orders_raw
    actions: [read]
  - resource: prod.silver.orders
    actions: [read, insert, update]
  - resource: telemetry.job_metrics.orders_transform
    actions: [write]
forbidden_examples:
  - prod.gold.*
  - iam.policy_admin
  - audit_logs.delete
owner: team-data-commerce
review_frequency_days: 90
~~~

**trust** mô tả ràng buộc runtime danh tính nguồn; nó chỉ có tác dụng khi hệ cấp credential kiểm tra đúng claim theo cơ chế federation. **forbidden_examples** ghi ý định kiểm thử, không thay thế một chính sách deny thực tế. Nếu policy engine không có hành động **read/insert/update** tương ứng, phải ánh xạ sang các hành động cụ thể, đồng thời xem lại quyền read/write đối với object storage và metastore.

### 7.3. Đọc object storage và vượt đường policy

Giả sử warehouse áp dụng masking cho **customer_id** nhưng Spark dùng credential lưu trữ để đọc trực tiếp file Parquet chứa giá trị gốc. Nếu credential này được cấp quyền đọc cả vùng silver, chính sách masking ở warehouse có thể **không áp dụng** cho đường đọc đó.

Cách xử lý dựa trên kiến trúc thực tế: giới hạn credential storage theo prefix và workload, dùng cơ chế quản lý truy cập tích hợp với lakehouse khi có thể, cung cấp bản dữ liệu đã giới hạn/biến đổi cho consumer, và kiểm thử cả truy cập **qua SQL** lẫn truy cập **qua object API**. Không xem nhãn dữ liệu trong catalog là lớp enforcement độc lập.

## 8. Gắn danh tính với runtime, CI/CD và secret

### 8.1. Workload identity theo tác vụ

Với Airflow, Kubernetes, Spark operator hoặc dịch vụ điều phối tương tự, mô hình an toàn là:

1. Runtime nhận danh tính dành riêng cho **job + environment**.
2. Trust policy giới hạn **issuer, subject, audience, namespace/project** và các điều kiện liên quan.
3. Job trao đổi chứng cứ danh tính để lấy credential **ngắn hạn** dành cho đích cụ thể.
4. Quyền tài nguyên của credential chỉ cho phép các thao tác trong ma trận.
5. Sự kiện cấp credential, đọc/ghi tài nguyên và lỗi quyền được đưa vào audit.

Không cho mọi job cùng mang identity của scheduler hoặc node/cluster nếu nền tảng có khả năng gắn danh tính riêng từng workload. Nếu chưa hỗ trợ, phải ghi nhận hạn chế và áp dụng ranh giới bổ sung (namespace, host, network, quyền storage, job isolation).

### 8.2. CI/CD khác với runtime

CI runner dùng để test schema, build dbt, scan IaC hoặc deploy pipeline **không cần** quyền truy vấn dữ liệu production trong đa số trường hợp. Danh tính deploy có thể được cấp quyền tạo job, nhưng **được phép gán đúng danh tính runtime đã phê duyệt**; tránh để CI tự động gán bất kỳ role nào, kể cả role quản trị.

Với pipeline triển khai, áp dụng branch/environment protection, review cho thay đổi policy và hạn chế trust claims (ví dụ repository + branch/ref + workflow + environment). Không tin mọi workflow trong cùng tổ chức đều được quyền production.

### 8.3. Quản lý credential và secret

- **Không commit** password, API key, private key, service-account JSON hoặc token vào Git, notebook, DAG, dbt profile hoặc Markdown.
- Dùng **secret manager/connection backend** có phân quyền theo từng runtime; chỉ đọc secret thực sự cần.
- Đặt **thời hạn, rotation, thu hồi** và quy trình phát hành credential mới; không log giá trị bí mật.
- Không truyền secret qua tham số command-line hoặc URL nếu công cụ có thể ghi lại lịch sử/lệnh; hạn chế truy cập vào biến môi trường và workspace tạm.
- Với Spark/dbt, kiểm tra log debug, event log, query history và artifact để tránh ghi rõ giá trị credential hoặc dữ liệu nhạy cảm.
- Khi phát hiện rò rỉ, **thu hồi/rotate ngay** theo quy trình xử lý sự cố, xác định thời gian lộ, truy vấn audit và giới hạn quyền bị ảnh hưởng.

Một secret có thể cần được giữ tương thích trong thời gian rotate nếu nhiều worker chạy song song; thiết kế rotation cần kiểm thử cơ chế chuyển tiếp và xác nhận job dùng bản mới, thay vì xóa secret cũ tùy tiện trong lúc batch đang chạy.

## 9. Data product và phân quyền theo độ nhạy cảm

Quyền **khám phá metadata** không đồng nghĩa quyền **truy vấn giá trị dữ liệu**. Một người có thể nhìn thấy tên data product, định nghĩa, owner, SLO và cách xin quyền trên catalog, nhưng không được SELECT bảng underlying.

### 9.1. Phân loại và cấp quyền

| Tầng dữ liệu | Nội dung minh họa | Mô hình quyền |
|---|---|---|
| **Bronze/raw** | Sự kiện gốc, có thể chứa định danh và payload đầy đủ | Chỉ pipeline nạp, biến đổi cần thiết và nhóm xử lý sự cố được phê duyệt |
| **Silver/curated** | Dữ liệu sạch nhưng vẫn có PII | Giới hạn theo domain và cột; dùng masking/view khi phù hợp |
| **Gold/product** | Bảng tổng hợp đã kiểm tra và công bố | Role consumer chỉ đọc interface được phép |
| **Catalog** | Mô tả, lineage, chất lượng, owner | Quyền đọc metadata khác quyền dữ liệu; giới hạn metadata nhạy cảm |
| **Audit/observability** | Truy vấn, principal, đường truy cập, kết quả | Nhóm bảo mật/vận hành phù hợp; bảo vệ log khỏi sửa/xóa trái phép |

**Cẩn trọng với data product “đã tổng hợp”:** Tổng hợp theo nhóm quá nhỏ có thể cho phép suy luận dữ liệu cá nhân. Cần áp dụng kiểm tra khả năng nhận dạng lại, phân quyền người tiêu thụ và các biện pháp cần thiết theo chính sách dữ liệu, không chỉ bỏ cột **customer_id**.

### 9.2. Từ metadata đến yêu cầu truy cập

Một quy trình khả thi:

1. Consumer tìm data product trong catalog và biết owner, mục đích, classification, hợp đồng sử dụng.
2. Consumer yêu cầu quyền đọc **đúng interface** và nêu nhu cầu công việc; steward/owner hoặc hệ phê duyệt theo chính sách.
3. Hệ quyền gắn consumer vào role hoặc áp dụng policy với phạm vi, điều kiện, thời hạn phù hợp.
4. Consumer thử truy cập; audit ghi nhận kết quả và quyền được tái chứng nhận định kỳ.
5. Khi nhu cầu kết thúc, consumer rời nhóm hoặc quyền hết hạn; không chỉ bỏ nhãn “approved” trên catalog.

Lineage giúp phân tích tác động của việc thay đổi quyền và phát hiện pipeline downstream đang cần truy cập, nhưng **không tự cấp quyền** cho các asset upstream. Mỗi chặng phải có quyền phù hợp với đường truy cập thực tế.

## 10. Kiểm thử bảo mật trong quy trình DataOps

Để xác nhận thiết kế least privilege, kiểm thử **đường được phép** và **đường bị từ chối** bằng danh tính thật của workload trong môi trường thử nghiệm có cấu hình tương đương.

### 10.1. Ma trận kiểm thử quyền

| Danh tính | Thao tác thử | Kết quả mong đợi |
|---|---|---|
| Ingest prod | Consume topic **commerce.orders.v1** | **ALLOW** |
| Ingest prod | DROP **prod.gold.fct_sales_daily** | **DENY** |
| Spark transform prod | READ **prod.bronze.orders_raw** | **ALLOW** |
| Spark transform prod | ALTER IAM policy | **DENY** |
| dbt sales prod | SELECT **prod.silver.v_sales_orders_input** | **ALLOW** |
| dbt sales prod | SELECT trực tiếp **prod.silver.orders.customer_id** | **DENY** |
| BI analysts | SELECT **prod.gold.fct_sales_daily** | **ALLOW** |
| BI analysts | SELECT **prod.bronze.orders_raw** | **DENY** |
| Job dev | READ object thuộc prefix **prod** | **DENY** |
| CI runner | Xuất dữ liệu khách hàng production | **DENY** |

Các test cấp quyền phải được thực thi theo **đúng cơ chế** mà hệ thống hỗ trợ. Ví dụ, SQL để kiểm tra SELECT một cột vẫn có thể yêu cầu quyền metadata/schema; với môi trường lakehouse, cần thử thêm truy cập object storage trực tiếp nếu đường này có thể tồn tại.

### 10.2. Kiểm tra danh tính và token

Các ca thử quan trọng:

- Token **hết hạn**, issuer sai, audience sai hoặc signature không hợp lệ phải bị từ chối.
- Token của workload dev không thể trao đổi thành credential prod.
- Workload cùng cluster nhưng khác service account/namespace không thể giả danh workload đã được phê duyệt.
- Danh tính đúng nhưng **thiếu quyền hành động/tài nguyên** phải bị từ chối.
- Khi thu hồi role hoặc quyền consumer, quyền truy cập mới phải chấm dứt theo cơ chế và độ trễ thu hồi của nền tảng; cần kiểm tra ảnh hưởng của session/token còn sống.
- Job dài phải gia hạn credential theo cơ chế hỗ trợ; không tắt kiểm tra hết hạn để tránh lỗi job.

### 10.3. Phân tách test với dữ liệu thực

Ưu tiên **dữ liệu giả lập hoặc đã biến đổi phù hợp** khi chạy test. Không sao chép nguyên dữ liệu production có PII vào CI hoặc môi trường cá nhân để chứng minh quyền bị từ chối. Các test âm tính có thể dùng query an toàn, API kiểm tra quyền hoặc thao tác trên tài nguyên thử nghiệm có policy tương đương.

**Phép thử DENY thành công** là một kết quả tốt: nó chứng minh ranh giới quyền hoạt động theo thiết kế. Không “fix” test âm tính bằng cách cấp thêm quyền.

## 11. Giám sát, kiểm toán và vận hành vòng đời danh tính

### 11.1. Audit những sự kiện nào?

Tối thiểu nên ghi:

- Đăng nhập hoặc trao đổi credential/token: nguồn, principal, kết quả, thời gian.
- Cấp/sửa/thu hồi role, policy, secret access và workload trust.
- Truy cập dữ liệu: resource, action, principal, source job/query ID, thời điểm, kết quả, dữ liệu tối thiểu cần cho truy vết.
- Truy cập bị từ chối hoặc hành vi bất thường (principal mới truy cập bảng nhạy cảm, job dev gọi production, truy cập ngoài lịch).
- Truy cập đặc quyền tạm thời, phê duyệt break-glass, thời hạn và sự kiện hoàn trả quyền.

Audit log cần có **retention, phân quyền độc lập và bảo vệ tính toàn vẹn**. Không cấp cho identity của job vừa quyền ghi dữ liệu vừa quyền sửa hoặc xóa log an ninh của nó.

### 11.2. Phát hiện quyền dư thừa

So sánh **policy được cấp** với **hành động thực sự cần** dựa trên source code, dependency, runtime audit và owner confirmation. Quyền không thấy sử dụng lâu ngày là **ứng viên rà soát**, không phải căn cứ duy nhất để thu hồi tức thì: có job chạy theo quý/năm, quy trình DR và thao tác chỉ dùng khi khẩn cấp.

Một dashboard nên có: số service identity đang hoạt động, role đặc quyền, secret sắp hết hạn, identity không có owner, policy wildcard, lần truy cập dữ liệu nhạy cảm, lần bị DENY và số quyền đang chờ tái chứng nhận.

### 11.3. Vòng đời danh tính dịch vụ

| Giai đoạn | Thực hành cần có |
|---|---|
| **Create** | Đăng ký owner, workload, environment, mục đích, resource và thời hạn |
| **Bind** | Ràng buộc runtime/service account với trust policy; cấp role tối thiểu |
| **Run** | Phát hành credential đúng audience/thời hạn, ghi audit, kiểm tra policy |
| **Review** | Đối chiếu quyền với nhu cầu, test âm tính, đánh giá service account không còn dùng |
| **Rotate/renew** | Đổi secret/certificate, thay đổi trust và xác nhận pipeline không gián đoạn |
| **Revoke** | Khi job ngừng, owner đổi hoặc phát hiện lộ credential, thu hồi quyền và secret |
| **Retire** | Xóa binding không còn dùng, cập nhật catalog/tài liệu và giữ audit theo chính sách |

**Break-glass:** Nếu cần truy cập khẩn cấp để khắc phục production, dùng cơ chế đặc quyền **tạm thời, có lý do, phê duyệt hoặc kiểm soát tương ứng, TTL ngắn và audit rõ ràng**. Sau sự cố, thu hồi quyền và rà soát lại. Không cất một tài khoản admin dùng chung làm “phương án dự phòng” mặc định.

## 12. Tình huống lỗi và cách khắc phục

| Tình huống | Rủi ro | Cách thiết kế lại |
|---|---|---|
| Mọi DAG dùng cùng một tài khoản admin | Lỗi một job ảnh hưởng mọi dataset | Danh tính runtime theo task/domain và quyền được giới hạn |
| API key nằm trong mã nguồn hoặc notebook | Lộ khóa qua Git, log, artifact hoặc chia sẻ | Secret manager, rotation, kiểm tra lịch sử lộ khóa |
| OIDC trust chấp nhận mọi subject từ issuer | Workload khác có thể giả danh role | Giới hạn issuer, audience, subject/claim và môi trường |
| Role dbt có quyền DROP mọi schema | Lỗi build/full-refresh phá hủy bảng ngoài dự án | Chỉ cấp quyền trong schema/model do dbt quản lý |
| BI được SELECT bảng silver để tiện truy vấn | Lộ PII không cần thiết | Cung cấp data product/view gold và policy cột/hàng |
| SQL masking nhưng object path đọc trực tiếp mở | Bỏ qua policy ở SQL engine | Bảo vệ storage/data-plane ở mọi đường truy cập |
| Test dev truy cập production | Rò dữ liệu và sửa nhầm bảng | Danh tính, trust, resource prefix riêng từng môi trường |
| Chỉ test truy cập thành công | Overgrant không được phát hiện | Thêm test DENY và rà soát wildcard |
| Tăng quyền để sửa lỗi job rồi quên thu hồi | Quyền rộng tồn tại lâu | Cơ chế đặc quyền tạm thời, TTL và review |
| Role không có owner hoặc job đã ngừng | Danh tính mồ côi tồn tại | Lifecycle registry và rà soát định kỳ |
| Token hiện trong debug log | Người đọc log có thể tái sử dụng token còn hạn | Redact log, giảm quyền xem, credential ngắn hạn |
| Catalog có tag “restricted” nhưng không có enforcement | Tưởng rằng dữ liệu đã được bảo vệ | Gắn tag với policy thực tế và kiểm thử truy cập |

## 13. Quy trình thiết kế từ đầu cho một pipeline mới

**Bước 1 — Lập sơ đồ luồng dữ liệu.** Vẽ nguồn, đích, tài sản trung gian, cách truy cập (SQL, file, API, topic) và thành phần thực sự chạy job.

**Bước 2 — Phân ranh giới tin cậy.** Xác định môi trường, account/project, namespace, mạng, identity provider và hệ cấp credential. Ghi rõ nơi nào phải kiểm tra token, role và data policy.

**Bước 3 — Khai báo danh tính và owner.** Mỗi workload có identity tên rõ ràng, owner, môi trường, mục đích, vòng đời và cách vận hành khi có sự cố.

**Bước 4 — Lập ma trận quyền.** Với mỗi principal, liệt kê **action/resource** cần cho đường chạy thành công và đặc biệt các quyền không được cấp. Tách quyền triển khai khỏi quyền runtime.

**Bước 5 — Chọn cách cấp credential.** Ưu tiên federation/managed identity và token ngắn hạn; nếu buộc dùng secret tĩnh, cấp đúng secret cùng rotation và kiểm soát log.

**Bước 6 — Thực thi policy bằng cấu hình có kiểm soát.** Quản lý IAM/GRANT/ACL dưới version control hoặc quy trình quản trị đã được duyệt; kiểm tra thay đổi role và trust policy khi review.

**Bước 7 — Kiểm thử và chạy thật.** Kiểm thử use case được phép, quyền bị từ chối, truy cập xuyên môi trường, đường đọc file trực tiếp và job thất bại khi token hết hạn. Theo dõi audit sau khi chạy.

**Bước 8 — Vận hành và thu hồi.** Tự động nhắc review owner, thống kê quyền không còn dùng, cập nhật khi pipeline đổi schema/tài nguyên, rotate credential, và hủy binding khi job retired.

Một thiết kế hoàn chỉnh nên có **sơ đồ trust**, **danh mục principal**, **ma trận quyền**, **cấu hình policy**, **bằng chứng test ALLOW/DENY**, **dashboard audit**, **quy trình cấp/thu hồi** và **owner chịu trách nhiệm**.

## 14. Bài thực hành: phân quyền tối thiểu cho lakehouse đơn hàng

### 14.1. Dữ kiện

Giả sử có bốn workload ở production:

1. **orders_ingest:** consume topic **commerce.orders.v1**, ghi **prod.bronze.orders_raw**.
2. **orders_transform:** Spark đọc **prod.bronze.orders_raw**, MERGE **prod.silver.orders**. Silver có **order_id**, **customer_id**, **status**, **total_amount_vnd**, **ordered_at**.
3. **sales_dbt:** dbt đọc **prod.silver.v_sales_orders_input**, tạo/cập nhật **prod.gold.fct_sales_daily**; view chỉ cung cấp **status**, **total_amount_vnd**, **ordered_at**, không cung cấp customer_id.
4. **sales_bi:** nhóm phân tích chỉ SELECT **prod.gold.fct_sales_daily**.

Job chạy qua orchestrator với runtime identity riêng. Giả sử nền tảng hỗ trợ federation theo subject/audience, warehouse GRANT theo role và object storage ACL theo prefix. **orders_ingest** dùng một API secret cũ trong secret manager; các job còn lại không cần secret tĩnh.

Ràng buộc nghiệp vụ:

- **prod.bronze.orders_raw** và **prod.silver.orders** chứa dữ liệu hạn chế; **gold.fct_sales_daily** là tổng hợp nội bộ.
- Dev/test phải tách quyền khỏi production.
- CI/CD được quyền triển khai theo quy trình, **không được đọc dữ liệu đơn hàng production**.
- Nhóm an ninh muốn kiểm tra những truy cập trái phép đã bị từ chối.
- Khi job retired, identity, secret access và policy liên quan phải được thu hồi.

### 14.2. Yêu cầu thực hiện

1. Tạo danh sách principal/role cho bốn workload và CI/CD, ghi rõ owner, environment, runtime và mục đích.
2. Lập ma trận **principal × resource × action** và ít nhất **sáu ca kiểm thử DENY**.
3. Thiết kế trust condition cho **sales_dbt**: xác định đúng issuer/subject/audience và ngăn workload dev nhận role production.
4. Chỉ rõ **orders_ingest** có thể đọc secret nào, nơi inject và cách rotate mà không log secret.
5. Phân tích đường Spark đọc file trực tiếp có thể bỏ qua chính sách SQL hay không; đề xuất lớp enforcement tương ứng.
6. Xây checklist triển khai, kiểm toán và thu hồi quyền khi **sales_dbt** ngừng chạy.

### 14.3. Gợi ý tự đối chiếu

| Principal | Quyền cần | Ví dụ quyền phải bị từ chối |
|---|---|---|
| **orders_ingest** | Consume topic, ghi bronze, đọc đúng secret API nếu cần | DROP bảng gold, đọc mọi secret khác |
| **orders_transform** | Read bronze, read/write silver để MERGE | Đổi IAM policy, đọc bucket ngoài domain |
| **sales_dbt** | Read view sales input, write model gold | SELECT **silver.orders.customer_id**, quản trị secret |
| **sales_bi** | SELECT bảng gold | READ bronze/silver, UPDATE gold |
| **ci_deploy** | Triển khai workload/role được cho phép | SELECT raw production, gán role admin tùy ý |

Đối với federation, trust policy phải kiểm tra **đúng workload sales_dbt của production** cùng audience của dịch vụ đích; chỉ kiểm tra “token có chữ ký từ provider tổ chức” là chưa đủ.

Nếu cần thực hiện **full-refresh** dbt, xem lại quyền CREATE/REPLACE trong **đúng schema gold**. Quyền đó không biện minh cho khả năng DROP dữ liệu ngoài phạm vi model. Không thay đổi role chỉ vì một test DENY trả về 403/permission denied; điều này thường là kết quả cần có.

## 15. Checklist áp dụng trong dự án

Trước khi phát hành pipeline và sau mỗi lần thay đổi quyền, đối chiếu:

- [ ] Workload có **identity riêng, owner, mục đích và môi trường**; không sử dụng user cá nhân hoặc admin chung.
- [ ] Trust policy giới hạn **issuer, audience, subject/claim, runtime** và tài nguyên theo khả năng nền tảng.
- [ ] Credential ưu tiên **ngắn hạn**, được cấp qua federation/managed identity; secret tĩnh được quản lý và rotate nếu không thể tránh.
- [ ] Ma trận quyền chỉ cấp hành động cần thiết trên đúng **table/view, topic, bucket/prefix, API, secret**.
- [ ] Quyền CI/CD, orchestrator, runtime, BI và audit được phân tách rõ ràng.
- [ ] Có kiểm soát đường truy cập **qua SQL và trực tiếp qua storage**, cũng như row/column policy khi cần.
- [ ] Mọi tài sản hạn chế và cột nhạy cảm được phân loại; tag catalog đã nối với enforcement nếu chính sách yêu cầu.
- [ ] Test **ALLOW** và **DENY**, kể cả token sai/hết hạn và truy cập dev → prod, đã được thực hiện.
- [ ] Audit ghi được danh tính, hành động, tài nguyên, kết quả; log được bảo vệ khỏi truy cập và sửa/xóa trái phép.
- [ ] Có cơ chế **review, rotate, revoke, break-glass** và thu hồi role khi job hoặc người dùng không còn nhu cầu.

## 16. Tổng kết

Trong Data Engineering, bảo mật truy cập không dừng ở việc lưu mật khẩu vào secret manager. Cần thiết kế đồng thời **danh tính của từng actor**, **cách xác thực đáng tin cậy**, **quyền theo tài nguyên/hành động**, **ranh giới thực thi** và **audit có thể kiểm tra**.

Một pipeline Spark/dbt được phân quyền đúng sẽ chỉ nhận credential cần thiết cho lần chạy, chỉ đọc những nguồn được phép, chỉ ghi tài sản thuộc phạm vi công việc và bị từ chối khi đụng tới dữ liệu nhạy cảm hoặc quyền quản trị ngoài nhiệm vụ. Kiểm thử cả **đường được phép** và **đường bị chặn**, cùng việc quản lý vòng đời identity, là phần không thể thiếu của vận hành lakehouse/DataOps an toàn.
