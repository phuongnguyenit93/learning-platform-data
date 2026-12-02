# DataWorks và điều phối workflow dữ liệu

## 1. Bài toán: dữ liệu có nhưng báo cáo sáng nay vẫn sai

Một nền tảng thương mại điện tử trên **Alibaba Cloud** ghi giao dịch vào **ApsaraDB RDS MySQL**, giữ file/nhật ký thô ở **Object Storage Service (OSS)**, chạy ứng dụng trên **ECS/ACK** và xử lý sự kiện qua **Function Compute/EventBridge**. Đội phân tích muốn nhận báo cáo doanh thu **ngày hôm qua** trước 08:00 mỗi sáng. Dữ liệu cần được đồng bộ, làm sạch, tính tổng, kiểm chất lượng và phục vụ dashboard từ **MaxCompute/Hologres**.

Nếu chỉ cấu hình vài cron job độc lập, các tình huống sau dễ xảy ra:

- Bước tổng hợp bắt đầu lúc 02:10 nhưng **RDS → ODS** còn chạy đến 02:25; dashboard hiển thị kết quả thiếu.
- Bảng `dws_daily_sales` ghi đè nhầm partition của **hôm nay** thay vì **ngày nghiệp vụ hôm qua**.
- Một job thất bại và được chạy lại, nhưng dữ liệu được **append lần thứ hai**.
- Tác vụ đồng bộ kết nối vào RDS qua mạng riêng không thông vì **resource group chưa bind VPC/vSwitch** hoặc chưa được whitelist.
- Hàng trăm tác vụ cùng chạy lúc 00:00 làm **resource group** quá tải, kéo dài toàn bộ **critical path**.
- Không có **owner, SLA, data quality rule hoặc cảnh báo** nên người dùng phát hiện dữ liệu sai trước đội vận hành.

**DataWorks** giúp phát triển và điều phối pipeline theo **DAG (Directed Acyclic Graph)**, gắn lịch chạy, quan hệ phụ thuộc, tham số thời gian, data integration, chất lượng dữ liệu, triển khai và vận hành trên một nền tảng quản lý. Nó **không tự thay thế** compute/storage engines: MaxCompute, RDS, Hologres, EMR và những nguồn khác vẫn chịu trách nhiệm thực thi/lưu dữ liệu theo tích hợp và quyền đã cấu hình.

Trong module **CLOUD_PROVIDERS_ALIBABA**, bài thuộc chương **Nền tảng dữ liệu và phân tích**, liên kết các kỹ năng tài khoản/RAM, VPC/ECS, OSS/database, container/serverless, tích hợp sự kiện, giám sát, bảo mật và kiểm soát chi phí.

### Mục tiêu học tập

1. Giải thích DataWorks, Data Studio, Data Integration, **workflow**, **node/task**, **periodic instance** và Operation Center.
2. Dựng DAG cho pipeline RDS → ODS → DWD → DWS → ADS, có nhánh Data Quality trước xuất báo cáo.
3. Phân biệt **scheduled workflow**, standalone scheduled node và manual workflow; dùng **Zero-Load Node** hợp lý.
4. Cấu hình **schedule**, **same-cycle/previous-cycle dependencies**, cross-cycle và tài nguyên thực thi.
5. Sử dụng **`$bizdate`/`${yyyymmdd}`** và **`$cyctime`/`$[yyyymmddhh24miss]`** đúng thời gian nghiệp vụ.
6. Tổ chức workspace môi trường phát triển/production, data sources, RAM roles và **serverless resource group** có VPC access.
7. Viết ví dụ **MaxCompute SQL** có partition theo business date, hỗ trợ backfill và idempotency.
8. Triển khai **submit/commit → deploy → monitor**, kiểm soát quyền và rollback.
9. Xử lý failed/stuck instances, data backfill, upstream delays, resource saturation, quality failures và alert SLA.
10. Thiết kế thử nghiệm an toàn, CI/change management, FinOps và runbook vận hành.

**Phạm vi:** Ví dụ dùng **DataWorks mới (new Data Studio)**, MaxCompute SQL, RDS/OSS và Hologres như một hệ thống dữ liệu điển hình. Các tên workspace, node, project, bảng, thời điểm và ngưỡng là **giả định**. Tên menu/feature có thể khác giữa **new** và **legacy Data Studio**, Region, DataWorks edition và engine/version. Không dùng production credentials hoặc chạy backfill trên dữ liệu thật trong bài.

## 2. DataWorks nằm ở đâu trong hệ sinh thái dữ liệu Alibaba Cloud?

| Thành phần | Vai trò chính | DataWorks làm gì? |
| --- | --- | --- |
| **ApsaraDB RDS** | Dữ liệu giao dịch ứng dụng | Kết nối để đồng bộ từ bảng nghiệp vụ |
| **OSS** | File/object thô và lưu trữ dài hạn | Dữ liệu input/output theo connector hỗ trợ |
| **MaxCompute** | Data warehouse/compute SQL quy mô lớn | Tạo node SQL, gắn scheduling, theo dõi instance |
| **Hologres** | Phân tích tương tác/OLAP, serving | Kết nối/tạo node theo loại hỗ trợ, chuẩn bị bảng dashboard |
| **E-MapReduce (EMR)** | Spark/Hive và big data engines | Orchestrate job đã tích hợp |
| **Data Integration** | Đồng bộ batch hoặc real-time giữa nguồn và đích | Cấu hình source, target, mappings, network và task chạy |
| **Data Studio** | Soạn node/SQL/script và workflow | Vẽ DAG, dependencies, parameters, debug, commit |
| **Operation Center** | Quản lý task instances, logs, retry/backfill | Chẩn đoán trễ và vận hành sau deploy |
| **Data Quality** | Rule kiểm độ đầy đủ/đúng đắn | Kiểm tra dữ liệu và cảnh báo/chặn downstream theo policy |
| **Serverless resource group** | Tài nguyên DataWorks quản lý cho sync/schedule/service | Chạy một phần các task/điều phối, có CU/billing và mạng riêng |
| **RAM/VPC/CloudMonitor/SLS** | Security, network, observability | Cấp quyền, kết nối nguồn và quan sát vận hành |

**Điểm cần nhớ:** DataWorks là tầng **quản lý vòng đời và điều phối**, còn SQL `SELECT ...` của MaxCompute chạy bằng compute/billing của **MaxCompute**. Không suy rằng mua DataWorks sẽ được miễn phí MaxCompute/RDS/Hologres hoặc network traffic.

## 3. Các khái niệm về DAG, task và instance

~~~mermaid
flowchart LR
    SRC1["RDS orders"] --> SYNC["A: Đồng bộ orders → ODS"]
    SRC2["OSS events"] --> RAW["B: Kiểm tra file đầu vào"]
    SYNC --> DWD["C: DWD chuẩn hóa orders"]
    RAW --> DWD
    DWD --> DWS["D: DWS doanh thu theo ngày"]
    DWS --> QC["E: Data Quality validation"]
    QC --> ADS["F: Xuất ADS/Hologres"]
    ADS --> BI["Dashboard sẵn trước 08:00"]
~~~

Đây là **DAG logic**, không khẳng định RDS/OSS là các scheduling nodes. Các mũi tên `A → C`/`B → C` là **quan hệ phụ thuộc tác vụ**; `D → E → F` bảo đảm dữ liệu đạt tiêu chí rồi mới xuất bản.

| Thuật ngữ | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **Workflow** | Nhóm các nodes và edges mô tả một luồng nghiệp vụ | `daily_order_sales` |
| **Node/Task** | Đơn vị code/sync/check hay control | `ods_orders_sync`, `dws_sales_sql` |
| **Directed edge** | Downstream chỉ chạy khi prerequisite đạt theo rules | `ods_orders_sync → dwd_clean` |
| **DAG** | Graph có hướng **không có chu trình** | Không cho `A → B → C → A` |
| **Task definition** | Cấu hình/code/lịch và dependencies | Node chạy mỗi ngày 02:00 |
| **Periodic/recurring instance** | Lần thực thi cụ thể theo chu kỳ và business date | Instance xử lý `20261128` |
| **Manual instance** | Lần chạy thủ công theo yêu cầu | Smoke test một ngày |
| **Backfill instance** | Lần chạy bù historical date | Rerun partition `20261120` |
| **Scheduling time** | Thời điểm *dự kiến* đủ yếu tố lịch (không phải lúc thật bắt đầu) | 02:00:00 ngày 29/11 |
| **Business date** | Ngày dữ liệu được tính, thường **T-1** | 28/11 nếu chạy 29/11 |
| **Resource group** | Tài nguyên/thực thi DataWorks được cấu hình | Serverless CU group gắn VPC |
| **Operation Center** | Xem instances, statuses/logs và can thiệp có quyền | Đọc nguyên nhân failed/pending |

**Node đã tồn tại trong Data Studio chưa đồng nghĩa có lịch chạy production.** Chỉ sau **submit/commit và deploy** cùng scheduling đã được bật, production scheduler mới vận hành theo cấu hình.

## 4. Scheduled workflow, standalone node và manual workflow

| Cách tổ chức | Khi dùng | Điều kiện quan trọng |
| --- | --- | --- |
| **Scheduled workflow** | Pipeline lặp lại hằng ngày/giờ, nhiều nodes chung mục tiêu | Có lịch và dependencies trên workflow/nodes, deploy |
| **Standalone scheduled node** | SQL/job độc lập nhưng vẫn cần định kỳ | Tự cấu hình scheduling time và upstream dependencies |
| **Manual workflow/task** | Phân tích ad hoc, test, migration/backfill theo phép | Không tự chạy định kỳ chỉ vì đã được tạo |
| **Zero-Load Node** | Mốc bắt đầu/hợp nhất các nhánh không có code | Trả success khi đến lịch, **không sinh dữ liệu** |
| **SUB_PROCESS** | Tái sử dụng sub-workflow chuẩn hóa | Sub-workflow có điều kiện **không phụ thuộc ngoài**, được gọi thụ động |

Tài liệu **Scheduled workflow orchestration** cập nhật 21/09/2026 mô tả workflow canvas trong **new Data Studio**. Nếu Console chỉ hiển thị đường vào **Data Development** của phiên bản cũ, hướng dẫn nút bấm của new Data Studio sẽ không hoàn toàn khớp. Không trộn hướng dẫn UI của hai thế hệ vào cùng một automation script.

### 4.1. Workflow là nhóm logic, không phải database transaction

Ví dụ node C ghi xong 10 triệu rows, node D thất bại thì DataWorks **không rollback** node C như một transaction đa engine. Phải thiết kế từng node idempotent và có checkpoint/data quality gates, không dựa vào DAG để cung cấp ACID trên các nguồn.

### 4.2. Zero-Load Node sử dụng đúng mục đích

~~~mermaid
flowchart TB
    ROOT["Workspace root / zero load"] --> START["start_daily: Zero-Load Node"]
    START --> A["sync_orders"]
    START --> B["check_oss_ready"]
    A --> C["transform_dwd"]
    B --> C
    C --> OUT["aggregate_sales"]
~~~

**Zero-Load Node** không tiêu tốn tài nguyên tính toán theo tài liệu DataWorks; nó dùng để **giữ điểm phụ thuộc và lịch**, không tự kiểm file OSS/RDS có dữ liệu. Nếu dữ liệu ngoài DataWorks vừa được upload thủ công, scheduler **không biết lúc nào file thật sự sẵn sàng** chỉ từ Zero-Load Node; phải có kiểm tra tồn tại/completeness riêng.

### 4.3. SUB_PROCESS nên được áp dụng cẩn thận

Theo new Data Studio, có thể đặt sub-workflow là **Can be cited**, rồi main workflow dùng `SUB_PROCESS`. Sub-workflow không tự sinh periodic instances và không có dependencies bên ngoài; nó chỉ chạy khi caller gọi. Với workflow quá lớn (chẳng hạn trên 100 nodes), tách theo domain và tái sử dụng xử lý chung để giảm complexity; nhưng kiểm owner/permission và lịch chung, không chia nhỏ tùy tiện làm mất traceability.

## 5. Kiến trúc tham chiếu end-to-end

~~~mermaid
flowchart TB
    subgraph SOURCE["Nguồn dữ liệu"]
      RDS["RDS MySQL orders"]
      OSS["OSS raw file events"]
      EVT["EventBridge / FC / ACK APIs"]
    end
    subgraph WORKS["DataWorks: development + orchestration"]
      STUDIO["Data Studio: workflow DAG + SQL + scheduling"]
      INT["Data Integration: batch synchronization"]
      QUAL["Data Quality: rule / monitor"]
      OPS["Operation Center: instances / backfill / alerts"]
      RG["Serverless resource group + VPC"]
    end
    subgraph DATA["Data engines"]
      ODS["MaxCompute ODS"]
      DWD["MaxCompute DWD"]
      DWS["MaxCompute DWS/ADS"]
      HOLO["Hologres dashboard serving"]
    end
    RDS --> RG
    OSS --> RG
    EVT --> RDS
    STUDIO --> INT
    STUDIO --> QUAL
    STUDIO --> OPS
    RG --> INT
    INT --> ODS
    ODS --> DWD
    DWD --> DWS
    QUAL -. "quality gate" .-> DWS
    DWS --> HOLO
    OPS -. "monitor/repair" .-> STUDIO
~~~

Đường kẻ mô tả **logic tích hợp**, không có nghĩa mọi traffic MaxCompute đều đi qua cùng VPC resource group hoặc tất cả data engines được cấp phát bên trong DataWorks. Mỗi engine có **access control, network, quota, compute/billing** riêng.

### 5.1. Tách control plane và data plane

- **Control plane:** Data Studio lưu code/schedule/dependencies, Operation Center điều phối và theo dõi status.
- **Data plane:** Data Integration copy bytes; MaxCompute/EMR/Hologres xử lý query và lưu data; network VPC kết nối nguồn.
- **Security plane:** RAM workspace permissions, engine-specific roles, data source secrets, VPC SG/whitelist, audit và retention.
- **Ops/FinOps:** alerts, intelligent baseline, runbook, compute/storage/resource-group/scheduling fee.

Khi một node SQL lỗi `Permission denied`, không kết luận DataWorks scheduler có vấn đề; khi một node `Waiting for resources`, không sửa SQL vội. Cần xác định đúng **tầng lỗi**.

## 6. Chuẩn bị workspace, data sources và compute engine

Một lab an toàn nên có **DataWorks workspace sandbox** và **MaxCompute project** được cấp quyền ở Region tương thích, cùng RDS/OSS dữ liệu giả. Tách development và production theo chế độ workspace/edition được hỗ trợ.

| Tài nguyên | Cấu hình nên kiểm tra | Lý do |
| --- | --- | --- |
| RAM user/role | Có quyền vào DataWorks workspace và thao tác nodes, nhưng không dùng root | Least privilege |
| DataWorks workspace | Region, workspace mode, members, dev/prod separation | Không sửa dữ liệu thật khi học |
| MaxCompute project | Project/endpoint/SQL dialect, quota và partition table | Engine thực thi SQL |
| RDS MySQL | Private endpoint, database account read-only, whitelist | Sync dữ liệu nguồn |
| OSS | Bucket/prefix chứa file test, permissions | Input/file archive |
| Data source connection | Connector engine/instance, credential reference | Node có thể truy xuất nguồn |
| Serverless resource group | CU spec, Region/AZ, VPC/vSwitch, workspace binding | Network và tài nguyên chạy task |
| Operation Center | Scheduling enabled, owners, notifications | Production run có thể quan sát |

### 6.1. Tách quyền platform, engine và data

Một người có thể được phép **xem workflow** trong DataWorks nhưng không có quyền **SELECT** trên bảng MaxCompute. DataWorks role quản lý nodes/workflows; **MaxCompute/RDS/Hologres/OSS** có cơ chế quyền dữ liệu riêng. Tạo service account/role cho task chỉ có quyền đọc/ghi các data sources/tables cần thiết, không gắn `AdministratorAccess` toàn account.

### 6.2. Vòng đời secrets

Không nhúng RDS username/password, RAM AccessKey hay OSS signature vào SQL, node parameters, Git hoặc SLS. Dùng data source credential settings/secret management được hỗ trợ, giới hạn ai có quyền xem/sửa data source, rotation và audit. Script output/logs phải mask thông tin nhạy cảm.

## 7. Resource group và VPC networking

**Serverless resource groups** là hướng DataWorks khuyến nghị cho người dùng mới. Theo tài liệu cập nhật 2026, nhóm này hợp nhất năng lực scheduling, Data Integration và DataService vốn trước đây nằm ở các **legacy exclusive resource groups**. Người dùng cũ có thể còn các resource groups legacy, vì vậy không sao chép runbook mua exclusive group sang workspace mới không có lựa chọn đó.

### 7.1. Các bước kiểm tra đường mạng

1. Chọn **resource group cùng Region** với workspace theo điều kiện sản phẩm; mua/cấp quota/billing được phê duyệt.
2. **Bind resource group vào workspace** và cấu hình **VPC/vSwitch** kết nối được tới RDS/data source.
3. Nếu data source ở **VPC khác**, bổ sung CEN/peering/VPN/Express Connect theo điều kiện mạng, route hai chiều và DNS; không tự suy hai VPC đã có private path.
4. RDS whitelist phải có **CIDR hoặc nguồn IP thực của resource group** theo hướng dẫn network của loại group đó; SG/network policy không chặn DB port.
5. Dùng **Test Connectivity** trong data source settings và, khi có, chạy một sync job thử có giới hạn.
6. Kiểm cả **development** và **production resource group** nếu khác nhau; đường dev thông không chứng minh production thông.

### 7.2. Phân biệt scheduling resources và engine compute

Một node MaxCompute SQL được DataWorks lên lịch có thể cần DataWorks **scheduling resources** nhưng SQL statement chạy trên **MaxCompute computing resources**. Với Data Integration, job đồng bộ có thể cần DataWorks resource group trực tiếp thực hiện copy. Do đó bảng bill có thể gồm **DataWorks subscription/scheduling fees + resource group CU + MaxCompute CU/compute/storage + network**.

### 7.3. Quy hoạch CU và cạnh tranh tài nguyên

Tài liệu serverless resource group nêu **1 CU = 1 CPU core + 4 GiB memory**, có tùy chọn Subscription/Pay-as-you-go và giới hạn theo billing method. Ví dụ nếu 30 batch sync jobs đồng loạt bắt đầu lúc 02:00, một group nhỏ có thể khiến jobs xếp hàng dù MaxCompute SQL engine còn capacity. Cần staggering, resource group sizing, concurrency caps và alert cho **waiting for resources**.

**Không cố định giá/CU hoặc quota trong bài**: giá và hỗ trợ thay đổi theo Region/edition/billing; dùng Cost Management/Billing Console của account để đánh giá trước khi mua.

## 8. Data Integration: nguồn RDS, đích MaxCompute ODS

DataWorks **Data Integration** cho phép tạo batch/real-time synchronization tasks với connector hỗ trợ. Với pipeline đơn hàng hằng ngày, có thể bắt đầu bằng **batch sync RDS → MaxCompute ODS** trong sandbox.

### 8.1. Quy trình tạo batch synchronization

1. Đăng ký **RDS data source** (private endpoint, port, account read-only trên bảng lab), chọn **MaxCompute destination**.
2. Cấu hình serverless resource group và network VPC/whitelist cho đường nguồn-đích.
3. Chọn **batch synchronization**, table `shop_lab.orders`; giới hạn rows/cột cần đồng bộ, lọc theo checkpoint hoặc business date phù hợp.
4. Map kiểu dữ liệu cẩn thận: MySQL `DECIMAL` → MaxCompute DECIMAL, `DATETIME` → datetime/string theo engine, nullable, charsets.
5. Chọn đích `ods_orders` có partition `ds` theo business date (hoặc staging table + insert into partition).
6. Test data preview và thử một batch nhỏ, so row counts/checksums và bad records.
7. Submit/commit và deploy task theo flow của Data Studio; configure auto schedule/dependency.
8. Theo dõi Operation Center instances và Data Integration logs; đặt dirty data handling/row count alert.

**Chú ý về đồng bộ incremental:** lọc `updated_at >= t0 AND updated_at < t1` chỉ đúng khi có timestamp được duy trì nhất quán, timezone rõ, xử lý late updates/deletes và ranh giới checkpoint không mất dữ liệu. Với yêu cầu CDC near-real-time, chọn connector/solution **full + incremental** hoặc real-time theo loại nguồn hỗ trợ; không tự coi batch sync mỗi giờ là CDC chính xác tuyệt đối.

### 8.2. Full, incremental và snapshot consistency

| Chiến lược | Dùng khi | Rủi ro |
| --- | --- | --- |
| **Full snapshot** | Bảng nhỏ, data ít cập nhật | Tải RDS và thời gian copy/đọc |
| **Incremental theo watermark** | Bảng lớn có `updated_at`/ID thay đổi tin cậy | Late data, deletes, cập nhật ngoài cửa sổ |
| **CDC/binlog** | Cần theo dõi inserts/updates/deletes | Log retention, order, schema evolution, connector limits |
| **Hybrid full + incremental** | Nạp ban đầu và đồng bộ liên tục | Phải bảo đảm checkpoint/cutover |

Mô hình **ODS** cần định nghĩa snapshot hay change stream. Trên DWD không được mặc định dữ liệu incremental mỗi ngày là toàn bộ tập đơn hàng của ngày đó nếu nguồn gửi late updates.

### 8.3. Xử lý dirty data

Chọn dirty data threshold phù hợp; nếu vượt ngưỡng phải fail/alert và không âm thầm đẩy data sai xuống downstream. “Sync job success” chỉ chứng minh tool hoàn thành theo policy đã đặt, chưa chắc row count/amount đúng nghiệp vụ.

## 9. Thiết kế DAG bán hàng T+1

Đề bài: sau 00:00 ngày T, chạy pipeline xử lý đơn hàng của **ngày T-1**, dashboard sẵn trước 08:00 ngày T.

~~~mermaid
flowchart TD
    Z["start_daily — zero load"] --> R["sync_rds_orders — Data Integration"]
    Z --> F["check_oss_input — readiness/quality"]
    R --> O["ods_orders_partition — MaxCompute SQL"]
    O --> D["dwd_order_valid — MaxCompute SQL"]
    F --> D
    D --> W["dws_sales_daily — MaxCompute SQL"]
    W --> Q{"quality_sales — row/count/amount/null"}
    Q -->|Pass| A["ads_sales_publish — MaxCompute/Hologres"]
    Q -->|Fail| X["Alert + pause downstream"]
    A --> DASH["BI Dashboard"]
~~~

### 9.1. Trách nhiệm của từng node

| Node | Input | Output | Idempotency |
| --- | --- | --- | --- |
| `start_daily` | Lịch daily 02:00 | Không sinh data | Zero-load |
| `sync_rds_orders` | RDS orders, extraction window | MaxCompute ODS staging | Checkpoint/upsert hoặc overwrite target đúng phân vùng |
| `check_oss_input` | OSS file manifest/ready marker | Trạng thái file batch đã đủ | Không xóa file khi đọc |
| `ods_orders_partition` | Staging | ODS `ds=${bizdate}` | Insert overwrite vào partition |
| `dwd_order_valid` | ODS và reference data | DWD cleaned `ds` | Partition overwrite + dedup |
| `dws_sales_daily` | DWD | Sales aggregation `ds` | Partition overwrite |
| `quality_sales` | DWS | Pass/alert/block | Rule mạnh cho invariant quan trọng |
| `ads_sales_publish` | DWS validated | ADS/Hologres serving | Upsert/swap partition theo staging, kiểm rollback |

**Không** đặt `quality_sales` chỉ như một Zero-Load Node: Zero-Load không kiểm chất lượng. Để chặn downstream khi dữ liệu không đạt, liên kết **Data Quality monitoring node/rules** với task được hỗ trợ và chọn **Strong/Weak/blocking semantics** theo tài liệu, hoặc tạo validation task thực thi SQL trả failure theo cơ chế được hỗ trợ.

### 9.2. Không tạo dependency cycle

Một node `quality_sales` phụ thuộc `dws_sales_daily`, còn `ads_sales_publish` phụ thuộc `quality_sales`; không được đồng thời cấu hình `dws_sales_daily` phụ thuộc ngược `ads_sales_publish`. Trước deploy, xem DAG graph, upstream/downstream và lineage; **cycle** làm luồng không thể được lập lịch hợp lệ.

## 10. Điều kiện để một scheduled instance thực sự chạy

Đối với một **auto-triggered node**, có nhiều điều kiện đồng thời:

~~~text
Node đã commit và deploy production
  ∧ Scheduling đã bật, hiệu lực ngày phù hợp
  ∧ Đã tới scheduled time (theo timezone/schedule của workspace)
  ∧ Upstream instances thuộc dependency đã thành công
  ∧ Có resource group / engine capacity và data source truy cập được
  → Scheduler có thể đưa node vào chạy
~~~

**Có lịch 02:00 không có nghĩa job bắt đầu chính xác 02:00.** Nếu upstream chưa hoàn tất hoặc resource group hết CU, task có thể đợi. `scheduled time` vẫn là mốc cấu hình; không đổi sang “actual start time” khi tham số thời gian được resolve.

### 10.1. Scheduling cycle

DataWorks hỗ trợ **minute, hour, day, week, month, year** theo điều kiện mới; tài liệu 23/10/2026 nêu minute schedule có thể đạt granularity 1 phút. Các task **weekly/monthly/yearly** có thể tạo **dry-run instances** trên ngày không thực sự chạy, để duy trì dependency graph. Cần biết đây là **no-op control** chứ không phải node đã xuất dữ liệu mới.

### 10.2. Task definition khác periodic instance

Nếu `dws_sales_daily` có lịch hằng ngày, task definition là một; nhưng sẽ phát sinh instances theo từng ngày nghiệp vụ, mỗi instance có `instanceId`, state, scheduled time, runtime, logs, retries, parameters. **Rerun một instance** không tương đương deploy phiên bản code mới cho toàn bộ task.

### 10.3. Sự khác nhau giữa development test và production schedule

Run/debug trong Data Studio thường dùng parameter overrides của môi trường dev. Sau commit nhưng chưa **deploy**, Operation Center có thể vẫn chạy **phiên bản production cũ**. Nếu test tay thành công nhưng lịch không thấy, hãy kiểm **release/deployment status** trước khi nghi scheduler lỗi.

## 11. Scheduling dependency: cùng chu kỳ, trước chu kỳ và khác tần suất

Một cạnh `A → B` được hiểu là **instance B phải đợi instance A phù hợp** hoàn tất thành công. Điều khó không phải vẽ mũi tên mà là xác định **instance A của ngày/giờ nào**.

### 11.1. Same-cycle dependency

| Instance | Chạy dự kiến | Business date | Phụ thuộc |
| --- | --- | --- | --- |
| `sync_orders_20261128` | 29/11 02:00 | 28/11 | Source ready |
| `dwd_orders_20261128` | 29/11 sau upstream | 28/11 | **Cùng cycle** `sync_orders_20261128` |
| `dws_sales_20261128` | 29/11 sau DWD | 28/11 | **Cùng cycle** `dwd_orders_20261128` |

Đây là dependency phổ biến cho T+1: DWD ngày 28/11 phải chờ ODS ngày **28/11**, không lấy ODS ngày 27/11 hoặc 29/11.

### 11.2. Previous-cycle dependency

Một job **tăng lũy kế** ngày D có thể cần kết quả của ngày D-1:

~~~text
dws_balance(D-1) → dws_balance(D)
       ↑                ↑
  previous cycle      current cycle
~~~

Không dùng previous-cycle dependency để tạo ra dependency **nhầm một ngày**, như `ads_sales(D)` phụ thuộc `dws_sales(D-1)` nếu ADS cần doanh thu đúng ngày D. Chọn previous-cycle chỉ khi logic thật sự dùng trạng thái kỳ trước và có cơ chế khởi tạo ngày đầu.

### 11.3. Cross-cycle: hourly upstream → daily downstream

Giả sử `ods_hourly_events` chạy 24 lần/ngày và `daily_aggregates` chạy 02:00 hôm sau. Daily task phải đợi **đủ tập hourly instances** thuộc business window trước khi tổng hợp. Tài liệu DataWorks nêu cross-cycle dependencies có quy tắc mapping theo period/cycle; phải dùng dependency settings có hỗ trợ và kiểm trên **Instance DAG**:

~~~text
ods_hourly(00h) ─┐
ods_hourly(01h) ─┤
       ...       ├──► daily_aggregates(D)
ods_hourly(23h) ─┘
~~~

Không kết luận dựa trên “daily node phụ thuộc hourly node” mà mặc định nó chờ **đúng 24** theo kỳ bạn nghĩ. Phải xem instance mapping, timezone, effective date và các **dry-run instances** trong UI. Khi nguồn chạy real-time bên ngoài scheduler, nó có thể không tạo auto-triggered instances tương ứng để DataWorks tự nhận biết dữ liệu sẵn.

### 11.4. Dry-run và Zero-Load Node

Một weekly task được lập lịch thứ Hai có thể có **dry-run instances** các ngày khác nhằm giữ mối liên hệ DAG; một **Zero-Load Node** trả success mà không làm dữ liệu. Vì vậy downstream không được suy `upstream status=SUCCESS` có nghĩa **dữ liệu thật đã được cập nhật** khi upstream là dry-run/no-op. Thêm freshness check hoặc marker/data quality rule nếu cần.

### 11.5. Dependency tự nhận diện từ table lineage

DataWorks có thể gợi ý dependency từ **table lineage/code**, nhưng không thể phát hiện chính xác mọi tình huống:

- SQL đọc file OSS qua external logic; lineage có thể không có.
- Dynamic SQL tạo tên bảng runtime khiến hệ thống không parse được.
- Bảng do bên thứ ba cập nhật thủ công, không có auto-triggered task.
- SQL ghi bảng A nhưng node khai báo output B.
- Có dependency nghiệp vụ **không đọc/ghi bảng**, ví dụ dữ liệu chỉ xuất bản khi pháp chế duyệt.

**Bước an toàn:** xem lại auto-parsed upstream inputs/outputs rồi bổ sung dependencies thủ công theo từng asset/partition; không phê duyệt DAG chỉ vì công cụ vẽ tự động.

## 12. Scheduling parameters: T+1 business date khác thời gian chạy

Đây là nguồn lỗi dữ liệu thường gặp nhất trong workflow định kỳ.

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Scheduled time** | 29/11/2026 02:00:00 | Thời gian tác vụ được **lập lịch** |
| **Business date** | 28/11/2026 | Ngày nghiệp vụ dùng để tính partition T+1 |
| **Actual start** | 29/11/2026 03:17:42 | Bắt đầu thật sau khi đợi upstream/resources |
| **Actual end** | 29/11/2026 03:24:11 | Kết thúc thật |
| **Run date** | Ngày scheduler dự định tạo instance | Không nên lấy từ máy host khi rerun |

Ví dụ khi chạy ngày **29/11/2026**:

~~~text
$bizdate                  → 20261128
${yyyymmdd}               → 20261128
$cyctime                  → 20261129020000
$[yyyymmddhh24miss]      → 20261129020000

Code downstream muốn xuất ds=20261128,
không được lấy CURRENT_DATE() nếu workflow có thể bị chạy muộn.
~~~

**Lưu ý cú pháp:** `${...}` ở đây là **biểu thức định nghĩa parameter dựa trên business date** và `$[...]` là biểu thức dựa trên **scheduled time**. Trong node code, cũng có cú pháp `${parameterName}` là **placeholder của parameter được khai báo trong Scheduling Settings**. Ví dụ khai báo `pt=$bizdate`, rồi SQL dùng `${pt}`. Hai ngữ cảnh trông giống nhau nhưng không nên nhầm bước **gán giá trị trong UI** với bước **gọi biến trong SQL**.

### 12.1. Bảng so sánh chính xác

| Cú pháp giá trị parameter | Mốc gốc | Độ chính xác | Dùng cho |
| --- | --- | --- | --- |
| `$bizdate` | Ngày nghiệp vụ | Ngày, `yyyymmdd` | T+1 partitions |
| `${yyyymmdd}` | Business date | Ngày | Định dạng ngày nghiệp vụ |
| `${yyyymmdd-1}` | Business date trừ 1 ngày | Ngày | Nhu cầu đọc một kỳ cũ hơn |
| `$cyctime` | Giờ lập lịch | Giây, `yyyymmddhh24miss` | Hourly/minute windows |
| `$[yyyymmddhh24miss]` | Giờ lập lịch | Giây | Window scheduling |
| `$[hh24]` | Giờ lập lịch | Giờ | Hour partition |
| `CURRENT_DATE()` trong SQL engine | Clock của engine khi thật chạy | Phụ thuộc engine timezone | Chỉ dùng khi ý nghĩa là *actual execution date* |

**Không tự gán `pt=$[yyyymmdd]` cho báo cáo T+1** nếu yêu cầu `ds` của hôm qua. Kịch bản chạy muộn qua nửa đêm còn khiến `CURRENT_DATE()` khác business date hơn nữa.

### 12.2. Backfill làm giá trị parameters thay đổi thế nào?

Với một backfill **business date 15/03/2025**, theo tài liệu DataWorks tháng 10/2026:

- `$bizdate` / `${yyyymmdd}` → `20250315`.
- Mốc gốc của `$[...]` (scheduled time) khi backfill có thể được suy từ **business date + 1 day**, ví dụ `20250316` với scheduled-time format.
- Các giờ/phút cụ thể dựa trên scheduling settings của node.

**Không suy `scheduled time` khi backfill bằng thời điểm bạn nhấn nút Start**. Chỉ dựa vào **parameter preview** và giá trị trong actual instance để quyết định partition đích.

### 12.3. Tránh lỗi timezone

RDS `DATETIME`, MaxCompute partition `ds=yyyymmdd`, EventBridge UTC timestamps và DataWorks workspace schedule timezone có thể dùng các mốc khác nhau. Chọn một chuẩn (ví dụ **Asia/Ho_Chi_Minh cho ngày kinh doanh** và UTC cho event timestamps), mô tả conversion, kiểm DST nếu region khác và không trộn string local time với UTC timestamp khi join dữ liệu.

## 13. Mẫu node MaxCompute SQL theo business date

Ví dụ này giả định project MaxCompute lab đã có bảng:

~~~text
ods_orders(ds STRING partition; order_id STRING, user_id STRING,
           status STRING, amount DECIMAL(18,2), updated_at BIGINT)

dwd_orders_clean(ds STRING partition; order_id STRING, user_id STRING,
                 status STRING, amount DECIMAL(18,2))

dws_sales_daily(ds STRING partition; paid_orders BIGINT,
                gross_revenue DECIMAL(18,2))
~~~

Đây là **mô tả schema logic**, không phải DDL `CREATE TABLE` thực thi. Thực tế dùng DDL theo MaxCompute version, khai báo `PARTITIONED BY (ds STRING)` và types phù hợp; hạn chế độ chính xác số tiền và xử lý hoàn tiền theo nghiệp vụ.

### 13.1. Cài scheduling parameter cho node

Trong **Scheduling Properties → Scheduling Parameters**, khai báo:

~~~text
Parameter name: pt
Parameter value: $bizdate

Khi DataWorks tạo instance T+1 vào 29/11/2026:
  ${pt} → 20261128
~~~

Trong SQL:

~~~sql
-- MaxCompute SQL minh họa, chạy khi bảng lab đã được tạo.
-- Node DWD: giả sử ODS có thể có nhiều cập nhật một order trong cùng ds.
INSERT OVERWRITE TABLE dwd_orders_clean PARTITION (ds='${pt}')
SELECT order_id, user_id, status, amount
FROM (
    SELECT order_id, user_id, status, amount,
           ROW_NUMBER() OVER (
               PARTITION BY order_id
               ORDER BY updated_at DESC
           ) AS rn
    FROM ods_orders
    WHERE ds = '${pt}'
) t
WHERE rn = 1;
~~~

Đây là **dedup theo `updated_at`**, nhưng nếu hai updates cùng timestamp hoặc CDC batch thiếu một số updates, cần thêm **deterministic tie-breaker/change sequence/LSN**. Không dùng mã này để chứng minh snapshot cuối ngày đúng tuyệt đối khi nguồn có late-arriving events.

### 13.2. Node DWS doanh thu theo ngày

~~~sql
-- Mẫu SQL theo MaxCompute partition, không chứa credential.
INSERT OVERWRITE TABLE dws_sales_daily PARTITION (ds='${pt}')
SELECT
    COUNT(DISTINCT CASE WHEN status = 'PAID' THEN order_id ELSE NULL END)
        AS paid_orders,
    SUM(
        CASE WHEN status = 'PAID'
             THEN CAST(amount AS DECIMAL(18,2))
             ELSE CAST(0 AS DECIMAL(18,2))
        END
    ) AS gross_revenue
FROM dwd_orders_clean
WHERE ds = '${pt}';
~~~

**Lưu ý về semantics:** Query đang tính tổng **đơn có trạng thái PAID trong snapshot partition `ds=${pt}`**. Nó **không** nhất thiết bằng “mọi khoản tiền thực nhận ngày đó” nếu paid timestamp khác ngày tạo đơn, hoàn tiền về sau hoặc currency đa loại. Đặt tên metric và logic business một cách minh bạch; nếu doanh thu cần theo `paid_at`, xử lý partition theo event/payment business date đúng.

### 13.3. Vì sao dùng `INSERT OVERWRITE PARTITION` cho T+1?

Nếu rerun `dws_sales_daily(ds=20261128)` nhiều lần, thao tác **overwrite đúng partition** tránh cộng dồn duplicate rows do `INSERT INTO` append. Tuy nhiên:

- Một rerun có thể ghi **kết quả khác** nếu dữ liệu nguồn thay đổi sau late-arriving updates.
- Nếu upstream bị thiếu dữ liệu, overwrite có thể làm **mất snapshot đúng trước đó**; cần kiểm quality/commit hoặc staging/swap.
- Không được dùng `INSERT OVERWRITE` trên toàn bảng nếu chỉ muốn ghi một partition.
- Nếu destination là Hologres/RDS, cần idempotent `UPSERT`, staging table/transaction hoặc versioned publishing thay vì áp dụng cú pháp MaxCompute nguyên xi.

### 13.4. Node quality có thể dùng SQL kiểm chứng, nhưng không tự chặn downstream

~~~sql
-- Query kiểm thử (chỉ đọc); để tự chặn downstream phải cấu hình DQC rule.
SELECT
    COUNT(*) AS rows_checked,
    SUM(CASE WHEN order_id IS NULL THEN 1 ELSE 0 END) AS null_order_ids,
    SUM(CASE WHEN amount < 0 THEN 1 ELSE 0 END) AS negative_amounts
FROM dwd_orders_clean
WHERE ds = '${pt}';
~~~

Chỉ trả về một hàng số liệu **không** có nghĩa scheduling node thất bại khi dữ liệu không đạt. Liên kết SQL với **Data Quality monitoring rule/node**, đặt ngưỡng, **Strong/Weak policy**, hoặc tạo validation task trả **failure** theo node API nếu điều kiện sai.

## 14. Data Quality: tách hoàn tất kỹ thuật khỏi đúng dữ liệu

Data Quality trong DataWorks có cấu trúc:

~~~text
Rule template → Rule instance → Monitor/Data scope
              → Association with scheduled node
              → Rule result (pass/warn/block)
~~~

Tài liệu Data Quality năm 2026 hỗ trợ **table-level và field-level rule templates**, kiểm những nguồn được liệt kê như MaxCompute, EMR, Hologres, AnalyticDB và các hệ được tích hợp. **Không mặc định mọi data source có cùng kiểu rule và trigger.**

| Quy tắc | Ví dụ | Hành động |
| --- | --- | --- |
| **Completeness** | `COUNT(*) > 0` cho partition hôm qua | Strong: chặn publish khi thiếu |
| **Uniqueness** | `COUNT(DISTINCT order_id) = COUNT(*)` | Strong trên bảng DWD đã dedup |
| **Nullness** | `order_id` không null | Strong |
| **Validity** | `amount >= 0`, `status` trong enum | Strong/Weak tùy nghiệp vụ |
| **Freshness** | Partition mới nhất >= ngày nghiệp vụ cần | Alert hoặc block |
| **Volume drift** | Row count hôm qua chênh không quá x% baseline | Cảnh báo để điều tra ngày khuyến mãi |
| **Reconciliation** | Tổng tiền đầu ra khớp nguồn theo tolerance | Strong trước publish tài chính |

### 14.1. Strong vs Weak

- **Strong rule** có thể **chặn downstream** khi thất bại theo policy/association được cấu hình.
- **Weak rule** có thể gửi cảnh báo nhưng cho downstream tiếp tục theo policy.

Không coi “Data Quality enabled” là toàn bộ downstream tự chặn. Cần bảo đảm **monitor được gắn với đúng scheduled node/partition**, rule status/enable và blocking policy. Các **Zero-Load/dry-run nodes** không sinh data, tài liệu nêu chúng không dùng để trigger data quality checks theo cách của data-producing node.

### 14.2. Chọn ngưỡng theo nghiệp vụ

Trong ngày sale, row counts có thể tăng 10 lần nhưng dữ liệu vẫn đúng. Nếu dùng fixed upper bound, pipeline sẽ bị false positive và fail SLA. Nên đặt hard invariants (IDs unique, key not null) tách khỏi statistical drift alerts (traffic volume, average basket size); có baseline theo ngày trong tuần/lịch khuyến mãi.

## 15. Commit và deploy: không giống một lần chạy thử

Một thay đổi pipeline có vòng đời riêng:

~~~mermaid
flowchart LR
    DEV["Data Studio dev: edit code + schedule"] --> TEST["Test / parameter preview"]
    TEST --> COMMIT["Submit / Commit"]
    COMMIT --> REVIEW["Review / Approval theo workspace"]
    REVIEW --> DEPLOY["Deploy production"]
    DEPLOY --> OPS["Operation Center auto-triggered instances"]
    OPS --> VALID["Monitor result / validate data"]
~~~

| Bước | Ý nghĩa | Lỗi thường gặp |
| --- | --- | --- |
| **Edit** | Sửa code/node/configuration trong dev | Chưa khai báo data source/parameter |
| **Test/Run** | Chạy kiểm tra một trường hợp | Chỉ kiểm một date, chưa bảo đảm scheduling |
| **Commit** | Tạo phiên bản thay đổi để deploy | Code mới chưa được deploy |
| **Deploy** | Áp dụng task/code/schedule vào production | Sai role/resource group/destination |
| **Operation Center** | Theo dõi instances theo schedule thật | Không tự theo dõi nếu thiếu alert |
| **Rollback** | Trở lại code/config version trước theo quy trình | Data output đã ghi phải xử lý riêng |

**Không deploy khi chỉ có “SQL chạy thành công”**: phải kiểm DAG dependencies, output partition, data quality, authorizations, resource group, cost và expected next instance. Thay đổi lịch thời gian cũng có thể làm tạo/thiếu instances khác với lịch cũ.

### 15.1. Development vs production

Ở workspace chế độ phù hợp, dev và prod có thể có project/data source/resource group/permissions khác nhau. SQL test dev thành công nhưng prod lỗi vì:

- Production MaxCompute project không có table hoặc quyền ghi.
- Prod RDS whitelist chưa thêm nguồn resource group.
- Parameter defaults trong dev và actual runtime prod khác.
- Secret/OSS bucket/path của dev không tồn tại trong prod.
- Code commit chưa publish.

Kiểm **environment mapping** trong release checklist, không gán quyền quá rộng để “fix nhanh”.

### 15.2. Versioning và traceability

Trong node metadata, ghi owner, change request, SQL version, schema version, data contract, upstream table IDs và rollback guidance. Nếu có CI/repository integration ở edition hỗ trợ, coi DataWorks **deployed version** là source of runtime truth; không chỉ nhìn file SQL trong Git.

## 16. Operation Center: quản lý thực thi và sự cố

**Operation Center** là nơi xem scheduled task definitions và **instances thực**. Tài liệu DataWorks cập nhật 08/10/2026 nêu khả năng tìm auto-triggered nodes, manually triggered nodes, real-time nodes, inspect logs, rerun/recover và intelligent baseline.

### 16.1. Luồng điều tra một instance thất bại

1. Vào Operation Center của **đúng Region/workspace/environment**.
2. Mở **Auto Triggered Tasks/Instances** hoặc màn tương đương ở new UI.
3. Tìm task theo tên/node ID, chọn đúng **business date** và phiên bản instance.
4. Xem **Instance DAG**: upstream đã thành công hay vẫn Pending? Node có ở trạng thái Waiting for resources?
5. Mở **run logs** và engine-specific job logs (MaxCompute/Data Integration).
6. Đọc error code và statement/step lỗi, phân loại network/auth/SQL/dependency/data quality/quota.
7. Nếu lỗi sửa được tạm thời, chỉ **Rerun** với idempotency/partition boundary đã xác nhận.
8. Nếu lỗi do code, sửa Data Studio, test/commit/deploy phiên bản mới, sau đó cân nhắc rerun/backfill đúng nghiệp vụ.
9. Xác minh downstream và quality results trước khi tuyên bố báo cáo đã được phục hồi.

### 16.2. Các trạng thái nên hiểu

| Nhóm trạng thái | Diễn giải | Hành động |
| --- | --- | --- |
| **Waiting for scheduled time** | Chưa đến giờ trigger | Kiểm schedule/timezone |
| **Waiting for upstream** | Prerequisites chưa thành công | Kiểm upstream instance DAG |
| **Waiting for resources** | Resource group hoặc engine quota không đáp ứng | Xem CU, queue, worker concurrency |
| **Running** | Đang thực thi | Xem logs/traces và timeout |
| **Failed** | Engine/task báo lỗi | Classify, fix, controlled rerun |
| **Success** | Thao tác đã hoàn thành theo code | **Chưa** đồng nghĩa dữ liệu đúng |
| **Dry-run** | Node được scheduler cho qua không thực thi logic thật | Không dựa vào nó để xác nhận fresh data |
| **Frozen/Suspended** | Đã bị tạm dừng hoặc đóng băng theo O&M | Kiểm owner và change ticket |

Các nhãn trạng thái thực tế thay đổi theo Operation Center UI và node type. Phân biệt **node definition status** với **instance state** trước khi hành động.

## 17. Data backfill: chạy bù partition lịch sử

**Backfill** cho phép chạy task theo dải **business dates** cần tính lại, thường sau khi sửa logic hoặc xử lý late-arriving data. Tài liệu DataWorks cập nhật 29/10/2026 mô tả `Backfill data` và **Backfill Instances**.

~~~text
Tác vụ daily normally:
  Chạy 29/11/2026 → pt=20261128

Ngày 30/11 phát hiện thiếu nguồn của 25/11:
  Backfill business dates 20261124 .. 20261126
  → tạo instances có pt tương ứng:
     20261124, 20261125, 20261126
  → chạy theo task/dependency options và quyền đã duyệt.
~~~

### 17.1. Điều kiện trước khi nhấn Backfill

- Xác nhận **business date range** và `pt` preview; không nhập **execution date** nhầm business date.
- Xem **root task và downstream scope**: backfill một node có thể cần chạy lại downstream để số liệu đồng nhất.
- Kiểm **operation permissions** trên cả dependency chain. Tài liệu mới nêu task trung gian thiếu quyền có thể thành **dry run**, khiến luồng tưởng như hoàn thành nhưng data không cập nhật.
- Xác nhận `INSERT OVERWRITE PARTITION`/idempotent upsert, không append duplicate.
- Có quota/CU/compute/DB budget cho nhiều ngày, không làm nghẽn daily pipeline hiện tại.
- Nếu dashboard đang phục vụ dữ liệu cũ, quyết định publish theo staging và atomic swap/version.
- Lưu bảng đối soát số rows, amounts, checksums, lineage và rollback plan.

### 17.2. Rerun và Backfill không hoàn toàn giống nhau

| Hành động | Mục tiêu | Lưu ý |
| --- | --- | --- |
| **Rerun instance** | Chạy lại một instance cụ thể | Code/version/data có thể thay đổi theo policy |
| **Backfill dates** | Tạo/rerun instances cho nhiều business dates | Mapping `$bizdate`/`$cyctime`, scope DAG |
| **Deploy changed node** | Thay version/config cho future runs | Không tự tính lại partitions lịch sử |
| **Reprocess source** | Nạp lại dữ liệu từ RDS/OSS/CDC | Có thể cần reset checkpoint hoặc de-dup |
| **Rollback publish** | Trả dashboard về dataset trước | Không tự undo nguồn đã bị overwrite |

### 17.3. Hạn chế chạy song song backfill và daily khi output overlap

Nếu daily job và backfill cùng ghi `dws_sales_daily(ds=20261128)`, kết quả phụ thuộc lần hoàn thành cuối. Dùng **concurrency control / partition locks / staging run IDs** hoặc tách cửa sổ vận hành để ngăn conflicting writes. DataWorks scheduler không tự cấp multi-engine ACID cho mọi bảng.

## 18. Alerts, intelligent baseline và SLA dữ liệu

Một pipeline doanh nghiệp không chỉ cần biết “job failed” mà cần biết **có kịp 08:00 không**.

| Loại cảnh báo | Điều kiện mẫu | Hành động |
| --- | --- | --- |
| Task failure | Instance failed/SQL error | Notify owner, inspect logs |
| Task not finished | Chưa Success trước mốc 06:30 | Cảnh báo trước deadline BI |
| Resource wait | Chờ resource group > 15 phút | Scale/stagger jobs theo policy |
| Data Quality | Rows=0, nulls, duplicate/amount mismatch | Block publish hoặc alert |
| Baseline | Critical path dự đoán trễ deadline 08:00 | Intelligent baseline early warning |
| Source freshness | RDS sync watermark chậm > 60 phút | Source ingestion owner |
| Cost anomaly | CU/MaxCompute bill tăng khác thường | Điều tra retry/backfill/query scans |
| Governance | Node không có owner/SLA/lineage | Giao trách nhiệm trước production |

DataWorks **Intelligent Baseline/Monitoring** theo tài liệu 2026 có cảnh báo, phân tích gợi ý (bao gồm tính năng AI analysis tại một số edition), nhưng **bật monitoring không đồng nghĩa hệ thống tự sửa**. Hành động rerun, sửa code hay chuyển resource group vẫn cần người có quyền/approval xác nhận theo runbook.

### 18.1. Phân biệt deadline với schedule

~~~text
Pipeline scheduled: 02:00
Source sync:        02:10-03:00
DWD/DWS:            03:00-05:20
Quality gate:       05:20-05:40
Publish dashboard:  05:45
Business deadline:  08:00
Alert lead-time:    60-120 phút trước deadline
~~~

**Ví dụ thời gian trên là giả định.** SLA tính theo **availability của dữ liệu đã kiểm chứng** trước deadline, không phải số giờ kể từ khi Zero-Load Node báo Success.

### 18.2. Critical path và slack

Trong DAG nhiều nhánh, tổng thời gian hoàn tất do **nhánh lâu nhất** quyết định, không phải tổng tất cả durations.

\[
\text{Finish time} \approx
\max(\text{độ dài các đường từ start đến publish})
+\text{resource waiting overhead}.
\]

Nếu nhánh OSS readiness kéo dài từ 02:00 đến 07:30, tối ưu SQL DWD từ 20 xuống 10 phút có thể **không** giúp kịp SLA. Baseline và Instance DAG giúp nhận diện đúng đường găng.

## 19. Cross-workflow dependency và dữ liệu ngoài hệ thống

Pipeline thực tế không nằm trong một workflow duy nhất:

~~~mermaid
flowchart LR
    ACQ["Workflow acquisition: ingest raw"] --> CORE["Workflow core: cleanse/dedup"]
    CORE --> FIN["Workflow finance: daily revenue"]
    CORE --> OPS["Workflow ops: device analytics"]
    FIN --> PUB["BI publish"]
~~~

Với scheduled nodes khác workflow, có thể cấu hình **upstream outputs/inputs** hoặc dependencies phù hợp theo DataWorks workspace/project version. Cần khai báo đúng producer/output và kiểm instance mapping; không tự tạo placeholder tên bảng tùy ý rồi coi scheduler đã biết data ready.

### 19.1. Dependency vào dữ liệu không được scheduler sinh ra

Nếu một hệ thống bên ngoài đặt file trên OSS lúc 01:30 mỗi ngày, DataWorks không tự nhận biết file “đã sẵn sàng” chỉ từ một scheduled root node. Có thể:

- Có **ready marker/manifest** sau khi producer hoàn tất.
- Tạo file validation task được hỗ trợ trong workflow để kiểm count/checksum, trả failure nếu thiếu.
- Dùng event-driven activation/service integration nếu loại task/edition hỗ trợ.
- Thiết kế **timeout** và alert để không chờ vô hạn.

### 19.2. Tránh false dependency

Nếu `report_daily` chỉ đọc bảng `dim_store` được cập nhật hằng tháng, cấu hình report đợi node `dim_store_daily` không tồn tại có thể làm DAG blocked. Phân biệt bảng tĩnh/periodically updated, external sources và actual upstream owner; khi cần, dùng Zero-Load Node làm mốc lịch nhưng vẫn kiểm freshness nghiệp vụ.

## 20. Tổ chức workflow để dễ kiểm soát thay đổi

Một nhóm dữ liệu lớn có thể chọn cấu trúc:

~~~text
workspace: retail-analytics-sandbox
  domain_orders/
    workflow_daily_order_ods
      zero_load → sync_rds_orders → ods_snapshot
    workflow_daily_order_dwd
      clean_orders → dedup_orders
    workflow_daily_revenue
      dws_sales → data_quality → ads_publish
  domain_inventory/
    workflow_daily_stock
  shared/
    dimension_sync
    common_quality_checks
~~~

Đây là cấu trúc **minh họa**, không phải bắt buộc về thư mục project. Nên chia theo **business domain, owner, data contract, failure boundary và release cadence**:

- Workflow có owner, mục đích, input/output, timezone, business date, SLA, runbook.
- Các task lớn được phân rã nhưng tránh quá nhiều nodes cực nhỏ gây scheduling overhead.
- Task cần dữ liệu chung có **producer** rõ, không copy cùng SQL logic tại 20 nơi.
- Node names ổn định và dễ tra cứu trong Operation Center; không đặt chỉ `node1`, `test3`.
- Thay đổi upstream schema phải thông báo downstream consumers và có compatibility tests.

## 21. Workflows gần thời gian thực và batch: khác bài toán

Một **batch workflow** có thể cập nhật DWS mỗi ngày, phù hợp doanh thu T+1. Nhưng một hệ thống cần dashboard gần thời gian thực có thể dùng **Data Integration real-time sync** tới Hologres/stream processing, rồi workflow batch để **reconciliation/backfill**.

| Khả năng | Daily batch workflow | Near-real-time pipeline |
| --- | --- | --- |
| Cập nhật | Theo chu kỳ giờ/ngày | Liên tục hoặc độ trễ thấp |
| Nguồn | Snapshot/extract RDS, OSS files | CDC/binlog/event stream theo connector |
| SLA | Dữ liệu sẵn vào 08:00 | Lag tính giây/phút theo thiết kế |
| Fail/retry | Rerun partition theo business date | Resume checkpoints, replay, duplicate handling |
| Compute cost | Dồn theo lịch, có thể mua reserved/subscription | Tài nguyên duy trì liên tục |
| Chất lượng | Partition checks/batch reconciliations | Stream validation + batch reconciliation |
| Phù hợp | Finance/reports cuối ngày | Operations dashboard/live alert |

**Đừng dùng DAG scheduler như một message broker**. DataWorks là nền tảng điều phối; với event processing nhỏ và yêu cầu millisecond/second, EventBridge/MNS/Kafka/FC/streaming engine có thể phù hợp hơn, sau đó materialize dữ liệu cho workflow phân tích.

## 22. Lab 1: tạo scheduled workflow tối giản trong new Data Studio

**Mục tiêu:** tạo DAG gồm `start` → `count_orders` trong Data Studio mới và xác minh luồng development → production. Bài có thể làm bằng sơ đồ trên giấy nếu chưa được cấp workspace có billing.

### 22.1. Điều kiện

- Có **DataWorks workspace sandbox** và **MaxCompute project lab** ở Region được hỗ trợ.
- RAM user được cấp role Develop hoặc role workspace phù hợp, có quyền commit/deploy theo chính sách.
- Có serverless resource group được bind vào workspace và scheduling được bật.
- Được phép tạo bảng/SQL node trên project sandbox; có owner/budget.

### 22.2. Tạo workflow

1. Mở **DataWorks Console → Workspaces → Data Studio**; xác định đang dùng **new Data Studio** chứ không phải legacy Data Development.
2. Từ Project Directory chọn **Create Workflow**, đặt tên `wf_daily_orders_lab`, chọn **Periodic Scheduling**.
3. Thêm **Zero-Load Node** tên `start_orders_lab`.
4. Thêm một **MaxCompute SQL node** tên `count_orders_lab`.
5. Vẽ cạnh `start_orders_lab → count_orders_lab`.
6. Tạo SQL read-only trong node; ví dụ `SELECT COUNT(*) AS cnt FROM <bảng_lab_đã_có>;` và thay placeholder bằng tên bảng thực sandbox.
7. Cấu hình lịch daily **02:00** và timezone đúng workspace/workflow, effective date phù hợp.
8. Cấu hình node resource/compute/data source phù hợp, chọn upstream dependencies nếu UI yêu cầu.
9. Chạy **test/smoke test** một lần trong dev; kiểm SQL success, count và logs.
10. **Commit/submit**, review nếu có, **deploy** theo approval; kiểm Operation Center có scheduled node/instances và next run.
11. Nếu được phép, chỉ cho workflow chạy ở lịch sandbox hoặc kích hoạt **test** trong phạm vi được duyệt; không bật production workflow thật từ bài.

**Lưu ý kỹ thuật:** Theo tài liệu new Data Studio, **scheduling time của nodes nằm trong scheduled workflow có thể được quản lý thống nhất tại workflow**, không chỉnh riêng trong một node như standalone task. Nếu menu khác hướng dẫn, đối chiếu loại workflow và UI version trước khi thực hiện.

### 22.3. Kết quả cần lưu

| Kiểm chứng | Bằng chứng |
| --- | --- |
| Zero-Load + SQL node trên canvas | DAG không có cycle |
| SQL debug thành công | Logs và rows đọc chỉ ở sandbox |
| Scheduling parameter preview đúng | Business date theo T+1 nếu có |
| Commit/deploy thành công | Deployed version trong production view |
| Node hiển thị trong Operation Center | Task ID, owner, schedule |
| Trigger theo lịch đúng | Instance status/logs, không chỉ editor preview |

## 23. Lab 2: đồng bộ dữ liệu giả RDS → MaxCompute ODS

**Mục tiêu:** dùng **Data Integration** để đồng bộ một bảng RDS MySQL nhỏ vào ODS, bảo đảm network/permissions/type mapping và kiểm data completeness.

### 23.1. Tập dữ liệu giả

Trong **RDS MySQL sandbox đã có bảng lab riêng**, giả định một bảng `orders_lab` có schema:

~~~sql
-- DDL mẫu để đọc hiểu; chỉ thực hiện trên RDS sandbox được cấp quyền.
CREATE TABLE orders_lab (
    order_id VARCHAR(32) NOT NULL PRIMARY KEY,
    customer_id VARCHAR(32) NOT NULL,
    amount DECIMAL(18,2) NOT NULL,
    status VARCHAR(16) NOT NULL,
    updated_at DATETIME NOT NULL
);
~~~

Chỉ nhập **vài chục dòng giả**, không sao chép dữ liệu khách hàng thật. Bảng đích MaxCompute `ods_orders_lab` có các fields tương ứng và partition `ds` hoặc một staging table theo thiết kế.

### 23.2. Các bước

1. Đăng ký RDS MySQL data source với **private endpoint**, tài khoản SQL chỉ có SELECT trên `orders_lab`.
2. Kiểm **serverless resource group** bind VPC/vSwitch, RDS whitelist và `Test Connectivity` thành công.
3. Đăng ký MaxCompute destination và kiểm quyền ghi project/table sandbox.
4. Tạo **Data Integration batch synchronization node**; chọn `orders_lab` làm source.
5. Map `order_id/customer_id`, `DECIMAL(18,2)`, `status`, `updated_at` sang types MaxCompute phù hợp.
6. Giới hạn batch nhỏ, thiết lập destination staging/partition theo policy ghi đè/upsert được hỗ trợ.
7. Chạy test preview, xử lý dirty data, so `COUNT(*)` và **sum(amount)** nguồn-đích trong phạm vi snapshot xác định.
8. Đặt node upstream của DWD và lịch T+1; commit, deploy chỉ sau permission/owner approval.
9. Trong Operation Center, xác minh dữ liệu đúng **business date**, không phải giờ chạy hoặc ngày bàn phím máy thử.

### 23.3. Những lỗi dự kiến

| Lỗi | Cần xem |
| --- | --- |
| Source connection timeout | VPC/routing, resource group network binding, whitelist, SG |
| `Access denied` đọc RDS | Database account/grants, không phải RAM role duy nhất |
| Decimal bị làm tròn | Source/destination precision và mapping |
| MaxCompute write permission denied | Project/table policy và execution identity |
| Dirty data vượt threshold | Null, type mismatch, encoding, malformed row |
| Đích thiếu rows | Source snapshot consistency, extraction filter, partial job failure |
| Lặp rows sau rerun | Destination write mode, key/dedup/overwrite strategy |

**Không giả định batch đồng bộ một bảng đang cập nhật liên tục tạo ảnh chụp ACID cùng thời điểm**; cần cơ chế snapshot isolation/CDC để bảo đảm kết quả theo nhu cầu.

## 24. Lab 3: thực hành business date, dependency và backfill bằng mô phỏng

**Mục tiêu:** tính đúng partition cho một workflow T+1 mà không cần chạy trên Alibaba Cloud.

### 24.1. Tình huống 1: chạy đúng lịch

Workflow `daily_sales` dự kiến chạy lúc **02:00 ngày 29/11/2026**, xử lý giao dịch ngày 28/11:

| Cấu hình | Giá trị |
| --- | --- |
| `pt=$bizdate` | `20261128` |
| `run_at=$cyctime` | `20261129020000` |
| SQL partition output | `ds='20261128'` |
| Data Quality target | Partition `20261128` |
| ADS/dashboard date | 28/11/2026 |

### 24.2. Tình huống 2: upstream trễ

RDS sync chưa xong đến **03:17 ngày 29/11**. DataWorks node DWD/DWS chạy muộn:

- `pt` **vẫn là `20261128`** vì dựa trên business date của instance.
- `run_at` **vẫn là scheduled time `20261129020000`**, không đổi sang 03:17.
- Nếu code dùng `CURRENT_DATE()` sẽ chỉ may mắn giống ngày 29/11, vẫn khác ngày dữ liệu cần xử lý.
- Nếu job kéo dài qua 00:00 ngày 30/11, sự khác biệt càng lớn.

### 24.3. Tình huống 3: backfill ngày cũ

Ngày thực hiện là **01/12/2026**; người vận hành chọn backfill **business date `20261125`**:

~~~text
Backfill requested business date: 20261125
  pt=$bizdate             → 20261125
  $[yyyymmdd]             → 20261126 (mốc lập lịch mô phỏng)
  Output partition        → ds='20261125'
  Actual button-click day → 20261201 (không phải partition target)
~~~

Đây là quy tắc mặc định theo docs; với lịch hourly hoặc custom parameters phải preview theo task type. **Bài tập:** Vì sao `INSERT INTO ...` thay vì `INSERT OVERWRITE PARTITION` có thể nhân đôi số rows khi backfill? Nếu upstream source đã sửa dữ liệu lịch sử, làm sao xác minh output mới đúng trước khi publish?

### 24.4. Bài tập dependency

Thiết kế DAG:

~~~text
hourly A(00..23) → daily B → quality C → publish D
~~~

Hãy xác định **business window** của B, những hourly instances nào phải thành công, và phản ứng nếu A(13h) thất bại. Kết luận mong đợi: không cho B và D chạy chỉ vì 23/24 giờ đã thành công; sửa nguồn hoặc kiểm policy về dữ liệu thiếu, sau đó retry/upstream backfill có kiểm soát.

## 25. Lab 4: phát hiện lỗi và đặt baseline cho báo cáo 08:00

**Mục tiêu:** tạo runbook theo thời gian chạy pipeline; nếu có workspace sandbox, thực hành trong Operation Center mà không cố tình phá production.

### 25.1. Diễn tập trên giấy

Giả định pipeline:

| Node | Lịch bình thường | Duration | Deadline |
| --- | --- | --- | --- |
| `sync_orders` | 02:00 | 50 phút | 03:15 |
| `dwd_clean` | Sau sync | 35 phút | 04:15 |
| `dws_sales` | Sau DWD | 45 phút | 05:30 |
| `quality_check` | Sau DWS | 15 phút | 06:00 |
| `ads_publish` | Sau quality | 20 phút | 06:30 |
| Dashboard | Sau publish | 10 phút | **08:00** |

Ngày xảy ra sự cố, `sync_orders` chờ resource group đến 03:20 rồi mới chạy, mất 50 phút. Hãy tính earliest finish của từng node, xác định **đủ slack tới deadline hay không**, đặt cảnh báo ở mốc 04:00 và quyết định có cần trì hoãn job không quan trọng để dành CU cho pipeline chính.

### 25.2. Thực hành trong Operation Center

1. Tìm một instance sandbox của pipeline, quan sát dependency graph và owner.
2. Xem node **Waiting for upstream** và **Waiting for resource** khác nhau thế nào.
3. Đọc run logs của Data Integration/MaxCompute và error code.
4. Tạo **monitoring rule** với trạng thái error/not completed nếu edition và quyền cho phép.
5. Tạo **Intelligent Baseline** với guaranteed task `ads_publish` và committed time ví dụ 08:00.
6. Xác minh cảnh báo đi đúng người trực và không chứa dữ liệu nhạy cảm.
7. Thử dry-run alert theo khả năng console; không intentionally fail trên dữ liệu chung.
8. Ghi recovery plan: rerun chính xác instance nào, có cần backfill downstream và lúc nào publish dashboard.

### 25.3. Giải bài toán deadline

Nếu `sync_orders` bắt đầu 03:20 và chạy 50 phút, nó xong 04:10. Lần lượt DWD xong 04:45, DWS xong 05:30, Quality xong 05:45, Publish xong 06:05 và Dashboard xong 06:15 (bỏ qua resource wait khác). Vẫn trước 08:00, nhưng độ an toàn còn phụ thuộc **data freshness, retries, network và job variance**; không nên coi success=06:15 là lý do bỏ monitoring.

## 26. Lab 5: thiết kế pipeline chất lượng dữ liệu có blocking gate

**Mục tiêu:** phân biệt Data Quality rule với chỉ một SQL statement trả về số liệu. Đây là bài thiết kế; chỉ bật rule trên bảng sandbox khi được phép.

### 26.1. Quy tắc

| Quality dimension | Mục tiêu | Severity |
| --- | --- | --- |
| Row count | Partition `ds=${pt}` phải có rows | Strong/block |
| Duplicates | `order_id` unique sau DWD | Strong/block |
| Null key | `order_id`/`user_id` không null | Strong/block |
| Amount validity | `amount >= 0`, currency policy | Strong/block |
| Sudden volume change | Rows lệch >30% so baseline cùng thứ trong tuần | Weak/alert; điều chỉnh dịp sale |
| Revenue reconciliation | DWS amount khớp đối soát nguồn theo rule | Strong/block trước publish |

### 26.2. Các bước

1. Trong **Data Quality**, tạo rule từ template tương ứng trên **MaxCompute/Hologres** table được hỗ trợ.
2. Đặt monitoring data scope là **partition `ds=${pt}`** (đúng business date).
3. Liên kết monitor với **scheduled node sinh data**, không dùng Zero-Load Node làm đại diện data.
4. Đặt Strong/Weak policy; cấu hình owner/alert recipients và downstream block theo edition.
5. Với data giả, thử một partition có duplicate/null key được tạo trong sandbox; quan sát quality rule failure.
6. Đảm bảo `ads_publish` **không** lấy partition lỗi; nếu dựa trên quality monitoring rather than explicit node edge, xác minh integration đã block theo policy.
7. Sửa nguồn/logic; rerun đúng partition và verify quality pass trước khi publish.

**Không** cho phép người có role chỉ xem dashboard tùy tiện tắt strong rule để chạy qua; thay đổi policy quality là change cần review như thay SQL sản xuất.

## 27. Ma trận kiểm thử điều phối workflow

| ID | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| D01 | Workflow canvas có cycle | Bị phát hiện/sửa trước deploy |
| D02 | Zero-Load Node chạy | Trả success, **không sinh data** |
| D03 | SQL node dev chạy thành công | Không tự lịch production nếu chưa deploy |
| D04 | Commit xong nhưng chưa deploy | Operation Center vẫn dùng deployed version hiện tại |
| D05 | Workflow daily scheduling 02:00 | Instance tạo theo lịch/effective date |
| D06 | Upstream chưa Success lúc 02:00 | Downstream chờ, không đọc data chưa xong |
| D07 | Upstream thất bại | Downstream bị chặn theo dependency |
| D08 | Cross-cycle hourly→daily | Mapping các hourly instances đúng business window |
| D09 | Weekly task ngày không lịch | Có thể có dry-run instance, không phải dữ liệu mới |
| D10 | Business date T+1 | `pt=$bizdate` là ngày hôm qua |
| D11 | Upstream chạy muộn sau nửa đêm | Parameters giữ mốc instance, không lấy system clock |
| D12 | Backfill 20261125 | Chỉ ghi partition `ds=20261125` |
| D13 | Rerun SQL DWS | Không duplicate rows nhờ idempotent partition write |
| D14 | RDS private data source | Resource group VPC/whitelist/SG thông |
| D15 | RDS account thiếu SELECT | Task fail auth, không sửa bằng thêm SG |
| D16 | MaxCompute account thiếu INSERT | Node fail permission, sửa engine IAM |
| D17 | Data Integration dirty rows | Alert/fail theo threshold, không âm thầm bỏ qua |
| D18 | Data Quality strong rule fail | Publish bị block theo policy được cấu hình |
| D19 | Weak rule drift fail | Có alert; downstream behavior theo rule policy |
| D20 | Resource group thiếu CU | Task waiting for resources, có alert |
| D21 | Cạn MaxCompute quota | Engine queue/fail khác scheduler resource queue |
| D22 | Backfill thiếu quyền intermediate task | Có thể xảy ra dry-run; không coi kết quả là đủ |
| D23 | Data source ở VPC khác | Cần route/CEN/VPN và whitelist hai đầu |
| D24 | Cutover dev→prod có schema khác | Smoke test/approval phát hiện trước publish |
| D25 | Task success nhưng output rows=0 | Quality/freshness check phát hiện |
| D26 | Source RDS update late | CDC/watermark/backfill policy bảo đảm đúng partitions |
| D27 | `ads_publish` trễ so SLA 08:00 | Intelligent Baseline cảnh báo đúng owner |
| D28 | Đổi SQL có rollback | Phục hồi version và đối soát data đã ghi |
| D29 | Backfill chồng daily cùng partition | Có lock/staging/concurrency control |
| D30 | Scale scheduled sync jobs 10x | CU/network/DB impact trong budget và SLA |

**Bằng chứng nghiệm thu:** task ID, instance ID, business date, scheduled time, actual start/end, runtime version, data source type, resource group, SQL/quality output, errors, retries, downstream status và chi phí. Không chỉ chụp màn hình workflow xanh.

## 28. Troubleshooting: từ lỗi scheduler đến lỗi dữ liệu

| Triệu chứng | Lớp lỗi có khả năng | Hướng kiểm |
| --- | --- | --- |
| Task không sinh instance | Chưa deploy, scheduling disabled, effective date | Workflow release/scheduling settings |
| Task có instance nhưng Pending | Chưa tới scheduled time hoặc upstream chưa hoàn tất | Instance DAG, dependency mapping |
| Task Waiting for resources | Serverless resource group thiếu CU/engine quota | Resource group metrics, engine queue |
| Data Integration connect timeout | VPC/vSwitch/routing/SG/RDS whitelist | Test connectivity từ đúng resource group |
| MySQL `Access denied` | Database user password/SQL grants | Data source auth |
| MaxCompute permission denied | Engine project/table policy | Execution identity, role |
| SQL `Table not found` | Sai project/schema/partition hoặc deploy mapping | Correct environment/project/table |
| SQL chạy nhưng sai partition | Dùng scheduled time thay business date | Parameter preview `$bizdate`/`${pt}` |
| SQL success nhưng rows=0 | Filter sai, source empty/late, wrong ds | Source count, lineage, freshness |
| Downstream chạy trước data ready | Dependency thiếu/sai hoặc external data không có readiness gate | DAG, manifest/quality marker |
| Quality blocked | Strong rules không đạt ngưỡng | Rule details, input data, exceptions |
| Quality alert không đến người trực | Subscription/notification thiếu | Monitoring rules, channels, owner |
| Backfill ra ngày sai | Selected business date/parameter mapping sai | Preview instance parameters trước submit |
| Backfill partial missing | Thiếu quyền intermediate task, dry run hoặc failure | Backfill Instance DAG, operations permission |
| Dashboard chậm dù task success | Hologres serving/index/query/caching | Serving engine và publish/swap |
| Chi phí tăng | Backfill/duplicate jobs, DataWorks CUs, MaxCompute scan | Billing breakdown và resource metrics |

### 28.1. Runbook theo thứ tự điều tra

1. **Chốt sự cố:** UTC timestamp, Region/workspace, workflow/node/instance ID, business date, người trực và SLA.
2. **Kiểm pipeline scope:** data consumer nào bị ảnh hưởng và deadline, có dữ liệu cũ an toàn để phục vụ không?
3. **Kiểm deploy/schedule:** node đã ở production chưa, scheduling enabled, effective date/timezone?
4. **Mở Instance DAG:** upstream nào blocking, có dry-run, previous-cycle dependency mapping sai?
5. **Phân biệt resource wait với engine error:** DataWorks serverless CU group hay MaxCompute/RDS/Hologres?
6. **Mở logs:** lấy message/error code, credential/permissions, VPC/network, data source schema, bad rows.
7. **Kiểm business date/partition** bằng resolved params, không suy từ actual start time.
8. **Kiểm Data Quality và freshness:** Success có dữ liệu đúng/chưa, mạnh/yếu rule đang active?
9. **Quyết định hành động nhỏ nhất:** rerun exact instance, sửa source, scale group, backfill phạm vi nhỏ hay rollback deploy.
10. **Kiểm idempotency/destination conflict** trước khi chạy lại; bảo vệ daily pipeline khỏi backfill overlap.
11. **Đối soát output và phục hồi downstream**, kiểm thời điểm dashboard đã dùng dataset mới.
12. Ghi root cause, evidence, correction, owner và cảnh báo/contract cần bổ sung.

**Không** chữa mọi lỗi bằng nút **Rerun all downstream**. Việc làm đó có thể ghi trùng, tiêu thụ CU rất lớn, gây tải RDS hoặc tạo dữ liệu lệch giữa nhiều hệ thống.

## 29. Idempotency, checkpoint và phân vùng: điều kiện để rerun an toàn

Workflow scheduler mặc định không bảo đảm **exactly-once data effects** khi nhiều engines/queues đồng thời tham gia.

### 29.1. Ba cấp idempotency

| Cấp | Ví dụ | Phạm vi |
| --- | --- | --- |
| **Input ingestion** | Dùng source offset/primary key/CDC sequence để dedup | Không nhập cùng event 2 lần |
| **Transform** | `INSERT OVERWRITE PARTITION ds=${pt}` hoặc upsert deterministic keys | Rerun không append trùng |
| **Serving/publish** | Staging table + validated version + atomic swap/upsert có điều kiện | Dashboard không thấy dữ liệu trung gian |

Một pipeline có thể idempotent tại MaxCompute DWS nhưng **không idempotent ở Hologres publish** nếu exporter cứ `INSERT INTO ads_sales` trên mỗi retry. Xác minh **từng node**, không chỉ DAG.

### 29.2. Checkpoint và watermark

Nếu RDS source phát CDC:

- **Checkpoint/LSN/binlog position** đại diện phần dữ liệu đã đọc, không nhất thiết đã commit tất cả ở đích.
- **Watermark** đại diện mốc event time/updated time được coi là đã xử lý; late-arriving events phải được xác định policy.
- **Business date** của DataWorks T+1 là phạm vi partition cần tính, không tự thay thế checkpoint trong streaming engine.

Khi mất response sau khi ghi đích, cần replay idempotent theo **source primary key + event/change sequence**. Không ack source message trước khi đảm bảo output và checkpoint theo cơ chế được hỗ trợ.

### 29.3. Đối soát trước và sau rerun

~~~text
For each business date partition:
  source_row_count / source_watermark
  ods_row_count / duplicate_count
  dwd_row_count / null_key_count
  dws_total_amount / reconciliation_delta
  quality_rules_status
  ads_published_version + timestamp

Chỉ đánh dấu "restored" sau khi cả data và dashboard đã qua test.
~~~

## 30. Bảo mật, quyền và governance trong DataWorks

DataWorks orchestration có thể liên quan nhiều hệ thống chứa dữ liệu nhạy cảm. Cần **least privilege theo từng lớp**:

| Lớp | Quyền cần quản lý | Ví dụ |
| --- | --- | --- |
| Alibaba Cloud RAM | Truy cập DataWorks, resource groups, engine API | Developer chỉ phát triển nodes |
| DataWorks workspace | Member/Develop/Workspace Administrator/Deploy/Operation permissions | Operator được rerun nhưng không sửa SQL nếu policy yêu cầu |
| Data source identity | Kết nối RDS/OSS/Hologres bằng account có scope | RDS read-only cho ingestion |
| MaxCompute project/table | SQL execution và SELECT/INSERT privileges | DWD job chỉ sửa đúng phân vùng/table |
| Network VPC/SG | Source private endpoint reachable | Không mở RDS public 0.0.0.0/0 |
| Secrets/KMS | Credential storage/rotation/decryption | Không in SQL password vào logs |
| Data Quality | Rule strong/weak, disable/modify rights | Hạn chế ai được tắt blocking gate |
| Production operations | Rerun/backfill/freeze/kill/instance management | Có ticket/approval và audit |
| Data consumers | Column/row access, masking, retention, classification | BI không được đọc PII thô |

### 30.1. Tách develop, deploy và operate

Một mô hình phù hợp:

- **Developer:** đọc metadata, sửa code node ở dev, test với data giả.
- **Reviewer:** duyệt SQL, dependency, schedule, Data Quality và tác động chi phí.
- **Release manager:** deploy production và rollback code/config theo quyền.
- **Data operator:** xem Operation Center, rerun/backfill theo runbook và lịch trực.
- **Data owner/DBA:** quản lý quyền nguồn RDS, data contracts và quality invariants.
- **Security/FinOps:** giám sát role policies, network/secret và billing.

Không dùng tài khoản root để phát triển hay vận hành. Nếu task fail vì không đủ `SELECT`, cấp đúng quyền trên table thay vì mở `AliyunDataWorksFullAccess` hoặc quyền admin toàn dịch vụ.

### 30.2. Quản lý dữ liệu cá nhân

Sao chép bảng `orders` có thể chứa customer email, phone, shipping address; cần **data minimization** trong Data Integration mapping, masking/tokenization, retention policy, access audit và quy tắc tuân thủ vùng dữ liệu. Log không chứa raw connection strings, tokens, signed OSS URLs hoặc SQL literals có dữ liệu nhạy cảm.

### 30.3. Chống SQL injection qua dynamic parameter

DataWorks scheduling parameter replacement thường là **textual substitution**. Nếu một node nhận untrusted input rồi đưa `${param}` trực tiếp vào SQL string, có thể tạo câu lệnh không an toàn. Chỉ nhận **ngày theo định dạng kiểm tra nghiêm** (`yyyymmdd`), identifier từ allowlist hoặc dùng parameterized API nếu engine hỗ trợ. Không cho webhook public gửi trực tiếp SQL/partition name tùy ý.

### 30.4. Audit và lineage

Ghi rõ **node owner, input/output datasets, data classification, schema version, SLA, code version, request/instance ID và change ticket**. DataWorks có metadata/lineage features tùy edition; lineage auto-parsed không phải bằng chứng toàn bộ dữ liệu đều đã được quản lý. Định kỳ reconcile data source catalog với các bảng thực dùng.

## 31. Hiệu năng: tránh nghẽn vì lịch, dependency và compute

Một workflow chậm có thể do ít nhất bốn nguyên nhân:

1. **Upstream gate chậm:** node A không xong, node B không được chạy.
2. **Scheduler/resource group wait:** DataWorks thiếu CU/scheduling slots.
3. **Engine compute chậm:** SQL MaxCompute scan quá lớn, skew join, không partition pruning.
4. **External data source chậm:** RDS query/OSS API network or read-only replica lag.

| Nơi nghẽn | Biện pháp | Điều không nên làm |
| --- | --- | --- |
| Tất cả sync bắt đầu 02:00 | Stagger schedules, ưu tiên critical path | Scale resource vô hạn |
| RDS full CPU khi Data Integration chạy | Incremental sync, source indexes, read replica nếu được duyệt | Tăng sync parallelism |
| MaxCompute scan cả table | Partition pruning theo `ds`, optimize SQL | Tăng DataWorks scheduler CU để chữa SQL |
| DWS phụ thuộc quá nhiều nodes | Tách domain, giảm false dependencies, readiness markers | Bỏ dependency thật |
| Downstream stuck vì quality fail | Điều tra rule/data, ngăn publish sai | Disable strong rule không audit |
| Backfill nhiều ngày gây nghẽn | Batch dates, concurrency cap, run ngoài peak | Chạy 365 ngày song song |
| Hologres publish chậm | Index/distribution key, query/serving tuning | Tối ưu upstream không liên quan |

### 31.1. Tối ưu critical path

Dùng Operation Center DAG durations để xác định node nằm trên đường găng. Nếu nhánh DWD mất 3 giờ nhưng nhánh OSS readiness mất 4 giờ, tối ưu DWD còn 2 giờ có thể không thay đổi giờ publish. Ưu tiên task có **ít slack nhất** và dependencies ảnh hưởng SLA.

### 31.2. Tránh false parallelism

Chạy nhiều nodes song song chỉ khi độc lập thật. Nếu hai nodes cùng overwrite một partition hoặc phụ thuộc cùng một mutable table, tăng song song có thể tạo race condition. Tách bảng staging hoặc dùng versioned partitions/swap, không dựa vào tốc độ để đổi đúng đắn.

## 32. FinOps: DataWorks, resource group và data engines tính phí riêng

Tài liệu DataWorks **serverless resource group billing** cập nhật 13/10/2026 mô tả nhiều loại phí, gồm **resource usage CU** và **task scheduling fee** cho periodic tasks đã publish. Ngoài DataWorks, MaxCompute/Hologres/RDS/OSS còn có phí riêng.

~~~text
Chi phí data platform ≈
    DataWorks edition / features khi áp dụng
  + DataWorks serverless resource group CU usage hoặc subscription
  + periodic task scheduling fees cho scheduled production nodes
  + MaxCompute SQL compute + storage
  + Hologres instance / query / storage
  + RDS source instance + read traffic
  + OSS storage / requests / transfer
  + network cross-AZ/Region, NAT khi phát sinh
  + monitoring/logging/data-quality/ETL phụ trợ
  + wasted retries / duplicate runs / large backfills
~~~

**Đây là mô hình thành phần chi phí, không phải báo giá.** Billing method, DataWorks edition, Region và giờ chạy ảnh hưởng tổng tiền. Dùng Cost Management/Billing Console và tài liệu pricing đang áp dụng.

### 32.1. Ước tính peak CU (minh họa)

Giả định có 12 batch sync tasks dùng trung bình **2 DataWorks CU** mỗi task lúc chạy đồng thời, cộng 4 scheduler/validation workloads dùng **1 CU**:

\[
12\times 2+4\times1=28\ \text{CU đồng thời (ước lượng)}.
\]

Nếu resource group chỉ cấp 16 CU trong khoảng này, tasks có thể **queue/wait** tùy cơ chế và slot requirement thực, khiến SLA trễ. Không dùng số 28 như quota bắt buộc vì CU allocation thay đổi theo node type/execution engine/edition. Thử stagger six sync tasks trước và six tasks sau để giảm peak, nhưng kiểm lại critical path.

### 32.2. Số nodes ảnh hưởng phí scheduling

Một workflow có hàng trăm nodes periodic có thể sinh nhiều task instances/ngày; tùy pricing, **scheduling fees** không chỉ tính một lần theo workflow. Cân nhắc gộp những bước cực nhỏ khi không mất observability, chứ không tự tách mỗi `SELECT` thành một node chỉ để tạo nhiều DAG edges.

### 32.3. Chi phí backfill 90 ngày

Một query DWS bình thường chạy mỗi ngày một lần; backfill 90 business dates có thể tạo **90 lần compute hoặc nhiều hơn** nếu kéo theo nhiều upstream/downstream nodes. Trước khi ấn run, dự toán số instances, MaxCompute scan bytes/CU, DataWorks CU và chi phí lưu/ghi lại Hologres/OSS. Đặt giới hạn concurrency và budget alerts.

## 33. High availability, recovery và bảo toàn dữ liệu

### 33.1. Điều phối không thay backup

Operation Center có thể rerun workflow, nhưng không khôi phục được **nguồn RDS đã mất** nếu không có backup/PITR. MaxCompute partitions có thể bị overwritten sai, Hologres serving table có thể bị drop, OSS source có lifecycle riêng. Phải có backup/restore policy cho từng engine và RPO/RTO dữ liệu.

### 33.2. Tình huống một Region/engine có sự cố

Nếu Region đặt DataWorks/MaxCompute bị gián đoạn, không mặc định workflow được tự chạy ở Region khác. Cần:

- Xác định data residency và ứng dụng nào cần tiếp tục phục vụ dữ liệu cũ.
- Backup/export dữ liệu ở Region khác theo chính sách và tính năng sản phẩm.
- Có workflow/compute/data source ở DR Region được chuẩn bị, không chỉ tên task cũ.
- Xác minh RAM permissions, VPC connectivity, destination endpoints, triggers và data quality.
- Replay các partitions còn thiếu theo checkpoint và idempotency.

### 33.3. Recovery chain

~~~text
Khôi phục nguồn RDS/OSS
   → xác minh snapshot/checkpoint
   → backfill ODS đúng business date
   → chạy lại DWD/DWS idempotent
   → Data Quality pass
   → publish ADS/Hologres version mới
   → đối soát dashboard và ghi RPO/RTO thực tế
~~~

### 33.4. Tách SLA “dữ liệu mới” khỏi SLA “dashboard còn truy cập”

Một dashboard có thể vẫn hiển thị snapshot hôm qua dù pipeline hôm nay thất bại. Đây là tình trạng **service available nhưng data stale**. SLA cần có **data freshness indicator** và business date hiển thị rõ, không chỉ HTTP 200 hoặc BI query success.

## 34. Case study: báo cáo doanh thu T+1 của doanh nghiệp bán lẻ

**Bối cảnh giả định:** hệ thống nhận 2 triệu đơn/tháng trên RDS MySQL; ứng dụng chạy ECS/ACK, file/ảnh ở OSS, worker sự kiện qua Function Compute. Đội BI cần báo cáo doanh thu, số đơn và tỷ lệ hoàn tiền theo ngày trước **08:00 giờ Việt Nam**. MaxCompute là kho ODS/DWD/DWS; Hologres phục vụ dashboard.

### 34.1. Data contract

| Dataset | Grain | Primary/business key | Freshness SLA | Owner |
| --- | --- | --- | --- | --- |
| RDS `orders` | Một dòng/trạng thái đơn | `order_id`, `updated_at` | Theo hệ thống nguồn | App/DBA |
| ODS `orders_snapshot` | Snapshot `ds` | `order_id`, `ds` | 03:00 | Ingestion |
| DWD `orders_clean` | Một đơn/partition | `order_id`, `ds` | 04:30 | Data engineering |
| DWS `sales_daily` | Một ngày và dimension cần báo cáo | `ds`, store/channel | 06:00 | Analytics |
| ADS/Hologres `sales_dashboard` | Data mart theo ngày | `ds`, dimension | **08:00** | BI/data owner |

Data contract còn quy định timezone, currency, nullability, handling late updates/refunds, retention và quality rules. **DWS amount = PAID status** không tự đồng nghĩa tiền thực nhận; lựa chọn metric phải do finance/data owner phê duyệt.

### 34.2. Luồng và lịch

~~~mermaid
flowchart TD
    START["02:00 — start_daily"] --> RDS["02:00+ — sync RDS orders"]
    START --> OSS["Readiness — OSS manifest"]
    RDS --> ODS["ODS snapshot ds=$bizdate"]
    ODS --> DWD["DWD dedup + valid amount"]
    OSS --> DWD
    DWD --> DWS["DWS daily sales"]
    DWS --> Q["Data Quality strong rules"]
    Q --> PUB["Publish Hologres version"]
    PUB --> BI["08:00 — BI dashboard SLA"]
~~~

### 34.3. Thiết kế failure handling

- Nếu **RDS sync** thất bại, DWD/DWS không chạy với dữ liệu cũ để giả vờ completed; alert theo SLA.
- Nếu **ODS có duplicate orders**, DWD dedup theo source sequence và kiểm business key.
- Nếu **quality rule fail**, giữ bản Hologres đã xác minh trước đó, đánh dấu dashboard là *stale* và không publish partition sai.
- Nếu **DataWorks resource group chờ CU**, tạm dừng non-critical sync jobs, stagger và mở rộng group theo approval; không tăng concurrency vào RDS đang quá tải.
- Nếu **backfill sau sửa logic**, chạy từng business date với `INSERT OVERWRITE PARTITION` và reconcile before publish.
- Nếu **Hologres publish** thất bại giữa chừng, dùng staging/versioned publish hoặc transaction được engine hỗ trợ để tránh dashboard thấy nửa dataset.

### 34.4. Khả năng kiểm soát và nghiệm thu

Một ngày business date `20261128` chỉ được coi hoàn thành khi:

1. ODS watermark/row count đủ theo snapshot policy.
2. DWD data quality pass: không null key, không duplicate, amount hợp lệ.
3. DWS amount/count reconciliation đạt tolerance.
4. Hologres ADS version `20261128` published và BI truy vấn đúng version.
5. Operation Center instances thành công, không có downstream bị chạy bằng dry-run giả.
6. Dashboard hiển thị timestamp **ngày dữ liệu** và thời điểm cập nhật cuối.
7. SLA 08:00 được đo và có postmortem nếu trễ, dù báo cáo sau đó đã chạy xong.

### 34.5. Chọn lịch theo critical path

Nếu deadline 08:00 và tổng critical path p95 là 4 giờ, cần start đủ sớm và giữ margin cho retry, source delay và quality checks. Không đặt start lúc 04:00 chỉ vì average runtime đúng 4 giờ; tail latency sẽ làm nhiều ngày vượt SLA.

## 35. Checklist triển khai production

- [ ] Workspace đúng Region/mode (new vs legacy Data Studio), owner và release process được xác nhận.
- [ ] Có DAG **không chu trình**, node names rõ, dependencies cùng/kỳ trước/cross-cycle đúng.
- [ ] Đã phân biệt scheduled task definition, recurring instance, manual instance và backfill instance.
- [ ] Có Zero-Load Node chỉ dùng cho control; external readiness được kiểm tra bằng validation thực.
- [ ] Parameter `pt=$bizdate`/`$cyctime` có preview đúng cho T+1 và backfill.
- [ ] SQL ghi **đúng partition**, có idempotent rerun và source late-data policy.
- [ ] Data Integration data types, source snapshot/CDC, dirty data thresholds, row-count checks được kiểm.
- [ ] Resource group dùng model được DataWorks workspace hỗ trợ; VPC/vSwitch/whitelist thông trên cả dev/prod.
- [ ] Có RAM role/DB account ít quyền, TLS/secret rotation và audit.
- [ ] SQL MaxCompute/Hologres quyền table/project, partition pruning và cost estimation đạt yêu cầu.
- [ ] Data Quality rules linked đúng source node/partition và Strong/Weak semantics được test.
- [ ] Task code/scheduling đã commit và **deploy**, Operation Center nhận phiên bản mới.
- [ ] Deadline SLA/Intelligent Baseline, alerts và owner escalation có hiệu lực.
- [ ] Runbook phân loại network, dependency, resource wait, engine SQL, quality và backfill.
- [ ] Rerun/backfill policy có window/concurrency cap, không ghi trùng hoặc chồng partitions.
- [ ] Có staging/snapshot/atomic publishing và rollback cho dashboard.
- [ ] Chỉ số data freshness và quality được hiển thị tách khỏi task success.
- [ ] Bills DataWorks scheduling/CU, MaxCompute, RDS, OSS, Hologres và network được dự toán/alert.
- [ ] Backup/DR, retention, recovery drill và data residency theo policy.

## 36. Những sai lầm cần tránh

| Sai lầm | Hậu quả | Cách đúng |
| --- | --- | --- |
| “DataWorks thay thế MaxCompute và RDS” | Sai trách nhiệm thực thi và billing | DataWorks điều phối, data engine thực thi/lưu trữ |
| “Kéo mũi tên DAG là đủ bảo đảm dữ liệu đúng” | Upstream Success nhưng source thiếu data | Quality/freshness validation |
| “Node ở Data Studio đã tự chạy production” | Không có periodic instance | Commit + deploy + scheduling enabled |
| “Scheduled time là actual execution time” | T+1 partition sai khi trễ | Dùng instance scheduled time/business date |
| “`$bizdate` và `$cyctime` giống nhau” | Off-by-one day | Phân biệt T-1 và thời điểm lập lịch |
| “Khi backfill dùng `CURRENT_DATE()`” | Ghi dữ liệu lịch sử vào partition hôm nay | Parameter theo business date của backfill |
| “Đổi SQL dev là prod đã đổi” | Production vẫn dùng code cũ | Kiểm deployed version trong Operation Center |
| “DataStudio mới và legacy UI dùng cùng nút bấm” | Không tìm được menu, làm nhầm workflow | Kiểm phiên bản Data Studio |
| “Zero-Load Node xác nhận OSS file sẵn” | Downstream chạy thiếu source | Thêm manifest/checkpoint/validation |
| “Task weekly dry-run success nghĩa có data mới” | Báo cáo dùng dữ liệu cũ | Phân biệt no-op với data-producing node |
| “Tạo dependency tới data real-time là scheduler biết freshness” | Scheduler không có instance tương ứng | Readiness/sync checkpoint check |
| “Các hourly nodes chạy xong một số là đủ cho daily” | Aggregation thiếu data | Cross-cycle instance mapping đúng |
| “Một resource group dev thông thì prod cũng thông” | Prod sync timeout | Kiểm cả hai VPC/whitelist/group |
| “RAM DataWorks role đủ để đọc RDS/MaxCompute” | Engine SQL/DB access denied | Cấp quyền riêng tại data source/engine |
| “Tăng scheduling CU chữa mọi SQL chậm” | MaxCompute query vẫn scan cả bảng | Query/partition tuning đúng engine |
| “Task Success là data quality pass” | Dashboard sai | DQC rules + reconciliation |
| “Strong rule tự được kích hoạt khi tạo” | Không block như kỳ vọng | Link monitor/node/partition và policy |
| “Backfill cả năm song song là vô hại” | Quá tải RDS/engine, chi phí lớn | Chia windows, concurrency/budget caps |
| “Rerun luôn an toàn vì DAG deterministic” | Append duplicates / overwrite sai | Idempotent outputs, checkpoint, locks |
| “Chỉ nhìn HTTP dashboard 200 là đạt SLA” | Dữ liệu stale nhưng website vẫn hoạt động | Data freshness SLA theo business date |
| “AI Intelligent Monitoring sẽ tự sửa mọi lỗi” | Runbook/approval bị bỏ qua | Xem recommendations, xác nhận hành động |
| “Serverless nghĩa mọi thứ chỉ trả phí khi query” | Scheduling fees/CU và engine costs bị bỏ sót | FinOps từ DataWorks đến compute/storage |

## 37. Câu hỏi tự kiểm tra

**1. DataWorks khác MaxCompute ở điểm nào?** DataWorks chủ yếu cung cấp development/integration/orchestration/operation/governance; MaxCompute là engine lưu trữ và thực thi SQL/data warehouse.

**2. Một workflow có chu trình `A → B → A` hợp lệ không?** Không, DAG không được có directed cycles.

**3. Node và instance khác nhau thế nào?** Node là định nghĩa code/config; instance là một lần chạy gắn ngày/giờ và trạng thái cụ thể.

**4. Vì sao `start` thường là Zero-Load Node?** Nó gom dependencies và mốc lịch, không chạy data transformation.

**5. Zero-Load Node Success có chứng minh file OSS tồn tại không?** Không, cần kiểm nguồn thật.

**6. Workflow scheduled trên new Data Studio khác standalone node về cấu hình lịch?** Nodes trong workflow có thể dùng scheduling time chung của workflow; standalone node cấu hình riêng.

**7. Khi nào có thể dùng SUB_PROCESS?** Khi tái sử dụng sub-workflow có điều kiện isolation và được gọi thụ động bởi main workflow.

**8. `same-cycle` phụ thuộc gì?** Downstream kỳ D đợi upstream tương ứng cùng kỳ D.

**9. Khi nào dùng previous-cycle?** Khi logic kỳ D thật sự dùng kết quả kỳ D-1, ví dụ số dư lũy kế.

**10. Hourly → daily phải kiểm gì?** Mapping hourly instances với daily business window và dry-run/no-op behavior.

**11. Ngày 29/11/2026 chạy báo cáo T+1 lúc 02:00, `$bizdate` là gì?** `20261128`.

**12. Trong lần chạy đó `$cyctime` là gì?** `20261129020000` theo lịch đã đặt.

**13. Nếu job thật bắt đầu 04:00, `$cyctime` có đổi không?** Không; vẫn là scheduled-time của instance.

**14. `pt=$bizdate` dùng thế nào trong SQL?** Đăng ký parameter trong Scheduling Settings, SQL sử dụng `${pt}`.

**15. Backfill business date `20261125` sẽ ghi partition nào?** `ds=20261125`, với SQL dựa trên `${pt}`; phải preview.

**16. Vì sao cần `INSERT OVERWRITE PARTITION` khi rerun daily aggregation?** Để tránh append trùng trên partition đó; vẫn phải kiểm source completeness và staging.

**17. Tại sao `COUNT(*) > 0` không đủ đảm bảo quality?** Có thể có duplicates/nulls/invalid amounts và lệch tổng tiền.

**18. Strong vs Weak quality rule khác gì?** Strong có thể block downstream theo policy; Weak thường alert/cho qua theo policy.

**19. RDS private sync timeout thì kiểm gì?** Network binding resource group, VPC/vSwitch/SG/routing/whitelist và endpoint trước.

**20. DataWorks workspace role có tự cấp MaxCompute `INSERT`?** Không, cần engine table/project permissions.

**21. Vì sao DataWorks task có thể Waiting for resources dù MaxCompute đang rảnh?** DataWorks scheduler/resource group CU có thể thiếu, độc lập với SQL engine compute.

**22. Commit code có tự xuất hiện ở production runtime không?** Không; phải deploy theo workflow release.

**23. Operation Center giải quyết vấn đề gì?** Theo dõi task/instance DAG/logs, chẩn đoán, rerun/backfill và alerts.

**24. Khi task Success nhưng dashboard sai cần làm gì?** Xem partition/parameters, Data Quality, reconciliation, publish version và freshness.

**25. Tại sao backfill có thể dry-run một task trung gian?** Có thể do thiếu operation permission theo quy tắc backfill, cần xem permissions/instance graph.

**26. Có nên chạy rerun toàn bộ DAG sau mỗi lỗi?** Không; phải xác định phạm vi, idempotency và tác động tới DB/cost.

**27. Một DAG có 3 nhánh, thời gian SLA phụ thuộc vào gì?** Nhánh đường găng lâu nhất cùng resource wait/quality/publish.

**28. Intelligent Monitoring tự động áp dụng mọi sửa lỗi không?** Không; theo tài liệu cần xác nhận O&M actions.

**29. Khi dữ liệu nguồn đến trễ và cập nhật đơn quá khứ, cần làm gì?** Watermark/CDC/late-data policy và backfill partition đúng theo data contract.

**30. DataWorks bill có thể gồm những gì?** Edition/feature khi áp dụng, scheduling fees và serverless resource group CU, cộng engine compute/storage/network riêng.

## 38. Tài liệu chính thức và nguồn tham khảo

Các tài liệu sau được đối chiếu với **Alibaba Cloud DataWorks documentation công bố/cập nhật trong năm 2026**. Điều kiện edition, tên menu new/legacy Studio, node types và quota/billing thay đổi theo Region/account; luôn kiểm tra lại tại thời điểm triển khai.

1. [DataWorks – Scheduled workflow orchestration](https://www.alibabacloud.com/help/en/dataworks/user-guide/workflow) – workflow mới, DAG canvas, SUB_PROCESS, Zero-Load Node; cập nhật 21/09/2026.
2. [DataWorks – Node development in Data Studio](https://www.alibabacloud.com/help/en/dataworks/user-guide/node-development-of-data-studio/) – tạo scheduled nodes, chọn node types, workflow/standalone.
3. [DataWorks – Configure node scheduling](https://www.alibabacloud.com/help/en/dataworks/user-guide/node-scheduling/) – scheduling time, dependencies, runtime policies và parameters; cập nhật 23/10/2026.
4. [DataWorks – Scheduling times and cycles](https://www.alibabacloud.com/help/en/dataworks/user-guide/detailed-description-of-scheduling-cycle-of-data-studio) – recurring instances, weekly/monthly dry-run, cross-cycle.
5. [DataWorks – Scheduling dependency guide](https://www.alibabacloud.com/help/en/dataworks/user-guide/scheduling-dependency-configuration-guide-new) – same/previous cycle, dependency behavior và lineage.
6. [DataWorks – Zero-Load Nodes](https://www.alibabacloud.com/help/en/dataworks/user-guide/create-and-use-a-zero-load-node) – scheduler controls, no-op, workflow start.
7. [DataWorks – Scheduling settings](https://www.alibabacloud.com/help/en/dataworks/user-guide/configure-scheduling-settings) – bật scheduling, default resource/rerun policies.
8. [DataWorks – Scheduling parameter formats](https://www.alibabacloud.com/help/en/dataworks/user-guide/supported-formats-for-scheduling-parameters) – `$bizdate`, `$cyctime`, `${...}`, `$[...]`; cập nhật 2026.
9. [DataWorks – Configure and use scheduling parameters](https://www.alibabacloud.com/help/en/dataworks/user-guide/configure-and-use-scheduling-parameters) – khai báo parameter, node SQL placeholder, smoke test.
10. [DataWorks – Scheduling parameter FAQ](https://www.alibabacloud.com/help/en/dataworks/scheduling-parameters) – runtime delay/backfill/date boundary.
11. [DataWorks – Data Integration overview](https://www.alibabacloud.com/help/en/dataworks/user-guide/data-integration-overview) – batch/real-time sync và lifecycle.
12. [DataWorks – Batch synchronization FAQ](https://www.alibabacloud.com/help/en/dataworks/batch-synchronization) – network, whitelist, dirty data, task failure/concurrency.
13. [DataWorks – Serverless resource groups](https://www.alibabacloud.com/help/en/dataworks/user-guide/resource-group-management) – resource model mới và legacy migration.
14. [DataWorks – Create and use serverless resource group](https://www.alibabacloud.com/help/en/dataworks/user-guide/adding-and-using-serverless-resource-groups) – CU, VPC/network, workspace binding.
15. [DataWorks – Network connectivity solutions](https://www.alibabacloud.com/help/en/dataworks/user-guide/network-connectivity-scheme) – resource group ↔ data source private networking.
16. [DataWorks – Data Quality](https://www.alibabacloud.com/help/en/dataworks/user-guide/data-quality/) – templates, rules, monitors, Strong/Weak blocking.
17. [DataWorks – Configure quality monitoring rules](https://www.alibabacloud.com/help/en/dataworks/user-guide/monitoring-rules) – table/column rules, scopes, alerts.
18. [DataWorks – Quality monitoring node](https://www.alibabacloud.com/help/en/dataworks/user-guide/quality-monitoring) – gắn quality check vào data workflows.
19. [DataWorks – Operation Center overview](https://www.alibabacloud.com/help/en/dataworks/user-guide/overview-of-operation-center) – auto/manual/real-time instances và diagnostics.
20. [DataWorks – Backfill data instances](https://www.alibabacloud.com/help/en/dataworks/user-guide/backfill-data-for-an-auto-triggered-node-and-view-data-backfill-instances-of-the-node) – backfill business date, permissions, dry-run; cập nhật 29/10/2026.
21. [DataWorks – Task monitoring](https://www.alibabacloud.com/help/en/dataworks/user-guide/monitor/) – intelligent baseline, global/custom monitoring rules.
22. [DataWorks – Intelligent Monitoring](https://www.alibabacloud.com/help/en/dataworks/user-guide/intelligent-duty) – AI diagnostics and work items, con người xác nhận O&M action; cập nhật 26/10/2026.
23. [DataWorks – Serverless resource group billing](https://www.alibabacloud.com/help/en/dataworks/new-resource-group-overview) – CU pricing concepts, scheduling fees; cập nhật 13/10/2026.
24. [DataWorks – Batch operations and release](https://www.alibabacloud.com/help/en/dataworks/user-guide/perform-operations-on-multiple-dataworks-objects-at-a-time) – commit vs production deployment và rights.
25. [DataWorks – Data Quality rule configuration](https://www.alibabacloud.com/help/en/dataworks/user-guide/data-quality) – scope, data source types và rule associations.

**Tổng kết:** DataWorks giúp biến các bước **đồng bộ → làm sạch → tổng hợp → kiểm chất lượng → xuất bản** thành một DAG có **lịch, phụ thuộc, phiên chạy, tham số business date, owner, cảnh báo và khả năng phục hồi**. Thành công không chỉ là node màu xanh trong Operation Center: phải chứng minh **đúng partition theo ngày nghiệp vụ, source completeness, data quality, SLA và dữ liệu phục vụ người dùng**. Hãy kết hợp quyền RAM/engine, VPC resource group, idempotent writes, backfill an toàn và FinOps để vận hành workflow dữ liệu trên Alibaba Cloud một cách tin cậy.
