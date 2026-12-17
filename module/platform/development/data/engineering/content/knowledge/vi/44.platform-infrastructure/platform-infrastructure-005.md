# Thiết kế mạng, quyền dịch vụ và kết nối tới nguồn dữ liệu

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phác thảo kiến trúc mạng của nền tảng dữ liệu theo đường đi thực tế của dữ liệu: **nguồn → ingest → lưu trữ → xử lý → cung cấp**, đồng thời xác định **luồng điều khiển** và **luồng dữ liệu**.
2. Thiết kế kết nối tới database, hệ thống phát sự kiện, object storage và warehouse qua các lớp **định tuyến, DNS, firewall, TLS, xác thực và phân quyền**.
3. Xây dựng ma trận **service identity → tài nguyên → thao tác được phép**, theo nguyên tắc quyền tối thiểu, tách môi trường và hạn chế thông tin bí mật tồn tại lâu dài.
4. Phân biệt lỗi **không có đường mạng**, **không xác thực được danh tính máy chủ**, **xác thực client thất bại**, **thiếu quyền thao tác** và **dữ liệu không đạt yêu cầu** khi điều tra pipeline.
5. Thiết kế retry, giới hạn kết nối, giám sát, kiểm thử và thay đổi hạ tầng bằng mã để hệ thống có thể vận hành, bảo vệ dữ liệu và phục hồi có kiểm soát.

Bài thuộc chương **Hạ tầng nền tảng** của module **DATA_ENGINEERING**. Trong môi trường thiết kế kho dữ liệu và lakehouse, xây dựng pipeline batch/streaming, điều phối tác vụ, kiểm tra chất lượng, theo dõi lineage và vận hành với **dbt, Spark cùng các công cụ DataOps**, hạ tầng không chỉ là “mở được cổng mạng”. Một pipeline đáng tin cậy cần **đúng đường truyền, đúng danh tính, đúng quyền, đúng phạm vi dữ liệu và có bằng chứng vận hành**.

> Tên tài nguyên, địa chỉ, cổng và số liệu trong bài là **giả định học tập**. Cấu hình thật cần đối chiếu với nền tảng, phiên bản dịch vụ, quy tắc bảo mật của tổ chức và người sở hữu hệ thống nguồn. Không xem ví dụ YAML/SQL dưới đây là chính sách đủ để triển khai production nguyên trạng.

## 1. Bắt đầu từ đường đi dữ liệu và ranh giới tin cậy

Xét nền tảng phân tích đơn hàng, gồm:

- **Nguồn giao dịch:** PostgreSQL `orders_db`, cung cấp dữ liệu theo snapshot hoặc CDC khi được phê duyệt.
- **Nguồn streaming:** Kafka topic `orders.events.v1`, có sự kiện trạng thái đơn.
- **Vùng nhận dữ liệu:** object storage `landing/orders`, do ingest job ghi.
- **Tầng lakehouse:** `bronze.orders` và `silver.orders` do Spark xử lý.
- **Kho phục vụ phân tích:** dbt tạo `mart.daily_orders` trên warehouse.
- **Bộ điều phối:** scheduler chạy batch, trigger job Spark/dbt và theo dõi sự kiện.
- **Điều khiển nền tảng:** identity provider, secret manager, catalog, monitoring và hệ CI/CD.

### 1.1. Sơ đồ logic

~~~mermaid
flowchart LR
    subgraph SOURCE["Vùng nguồn — ranh giới sở hữu riêng"]
      PG["PostgreSQL orders_db"]
      K["Kafka orders.events.v1"]
    end
    subgraph DATA["Vùng xử lý dữ liệu"]
      ORCH["Orchestrator"]
      ING["Ingest / CDC connector"]
      SP["Spark batch / streaming"]
      OBJ["Object storage landing / lakehouse"]
      DBT["dbt runner"]
    end
    subgraph SERVE["Vùng cung cấp"]
      WH["Warehouse / mart"]
      BI["BI / consumer"]
    end
    subgraph CTRL["Dịch vụ điều khiển"]
      IAM["Identity + secret manager"]
      OBS["Logs / metrics / catalog"]
    end
    PG -->|"TLS + tài khoản nguồn"| ING
    K -->|"TLS + Kafka ACL"| ING
    ORCH -. "điều phối" .-> ING
    ORCH -. "điều phối" .-> SP
    ORCH -. "điều phối" .-> DBT
    ING -->|"Ghi landing"| OBJ
    OBJ -->|"Đọc/ghi bảng lakehouse"| SP
    SP -->|"Dữ liệu silver"| OBJ
    OBJ -->|"Load hoặc external read"| WH
    DBT -->|"SQL / metadata"| WH
    WH --> BI
    IAM -. "identity/credential" .-> ING
    IAM -. "identity/credential" .-> SP
    IAM -. "identity/credential" .-> DBT
    ORCH -. "run status" .-> OBS
    SP -. "metrics / lineage" .-> OBS
    DBT -. "artifacts / test results" .-> OBS
~~~

Các mũi tên nét liền thể hiện **đường xử lý/đọc ghi dữ liệu**, nét đứt thể hiện **quyền điều khiển hoặc metadata**. Không nhất thiết mọi thành phần ở một VPC, một khu vực địa lý hoặc một cloud.

**Ranh giới tin cậy (trust boundary)** là nơi thay đổi quyền sở hữu, mức bảo vệ hoặc cách xác thực, chẳng hạn:

1. Từ mạng ứng dụng/sản xuất vào mạng chạy ingest.
2. Từ workload Spark sang object storage hoặc warehouse do dịch vụ quản lý.
3. Từ namespace `dev` sang `prod`.
4. Từ sản phẩm dữ liệu nội bộ sang đối tác hoặc Internet.
5. Từ tài nguyên chạy job tới API điều khiển IAM, catalog hoặc orchestration.

Mỗi ranh giới cần trả lời: **ai đang kết nối, tới tài nguyên nào, qua đường nào, làm thao tác gì, theo phiên bản chính sách nào và lưu bằng chứng ở đâu?**

### 1.2. Phân biệt ba vấn đề độc lập

| Câu hỏi | Lớp kiểm soát | Ví dụ |
| --- | --- | --- |
| **Có tới được máy chủ không?** | DNS, routing, firewall, endpoint, proxy, TCP | Spark worker tới PostgreSQL cổng 5432 |
| **Máy chủ và client có đúng danh tính không?** | TLS/mTLS, IAM/OIDC, certificate, SASL, token | Client xác minh chứng chỉ PostgreSQL |
| **Danh tính đó được phép làm gì?** | Database GRANT, Kafka ACL, object IAM, warehouse RBAC | Chỉ `SELECT` bảng `public.orders` |

Cho phép TCP tới cổng 5432 **không** đồng nghĩa cho phép đọc mọi bảng. Ngược lại, dù role có `SELECT`, một firewall chặn đường mạng vẫn làm job không kết nối được. Không giải quyết lỗi network bằng cách cấp quyền `admin` rộng hơn.

## 2. Thiết kế topology, vùng mạng và đường truyền

### 2.1. Phân vùng theo trách nhiệm, không chỉ theo tên subnet

Một mô hình hạ tầng có thể phân các workload thành vùng:

| Vùng | Ví dụ workload | Chính sách kết nối mong muốn |
| --- | --- | --- |
| **Nguồn dữ liệu** | PostgreSQL/CDC, event broker | Chỉ nhận từ những workload ingest được cho phép |
| **Ingest** | Batch extract, CDC reader, Kafka consumer | Đọc nguồn, ghi landing, không sửa dữ liệu nguồn |
| **Compute** | Spark driver/executors, dbt runner | Đọc nguồn đã đăng ký, ghi output trong phạm vi |
| **Serving** | Warehouse, APIs, BI gateway | Consumer chỉ thấy sản phẩm đã công bố |
| **Control/management** | Scheduler, IAM, secrets, catalog, log collector | Quyền và network path tách khỏi data plane khi phù hợp |
| **Dev/CI** | Job thử nghiệm, test schema | Không tự có kết nối production hay credential production |

“Private subnet” là **thuộc tính định tuyến**, không phải bằng chứng bảo mật đầy đủ. Một workload private vẫn có thể đi ra Internet qua NAT gateway hoặc egress proxy. Hãy kiểm soát **đích thực sự được phép kết nối** và các quyền ứng dụng đi kèm.

### 2.2. Xác định chiều khởi tạo kết nối

Mỗi luồng cần xác định **bên khởi tạo**, protocol, port, DNS, đường định tuyến và điều kiện cho phép.

| Luồng giả định | Bên khởi tạo | Đích | Protocol/port ví dụ | Dữ liệu/ý nghĩa |
| --- | --- | --- | --- | --- |
| Batch đọc đơn hàng | Ingest worker | `orders-db.internal` | PostgreSQL/TCP 5432 + TLS | Read-only snapshot |
| Kafka consumer | Streaming worker | `broker.internal` | Kafka/TCP 9093 + TLS/SASL | Đọc topic + ghi offset theo consumer group |
| Ghi landing | Ingest worker | Object storage endpoint | HTTPS/TCP 443 | Ghi object ở prefix được phép |
| Spark đọc/ghi lakehouse | Spark executors | Object storage/catalog | HTTPS/TCP 443, tùy nền tảng | Data files và metadata |
| Chạy dbt | dbt runner | Warehouse endpoint | TLS trên cổng theo driver, ví dụ HTTPS 443 | SQL, session và metadata |
| Lấy secret/token | Workload | Identity/secret service | HTTPS/TCP 443 | Credential ngắn hạn |
| Gửi telemetry | Workload/collector | Monitoring endpoint | HTTPS/TCP 443 hoặc port chuyên dụng | Metrics/log không chứa payload nhạy cảm |

Các port chỉ minh họa. Không phải Kafka luôn dùng 9093 hoặc warehouse luôn dùng 443: endpoint, driver và môi trường thực tế quyết định. Với Kafka, một bootstrap server trả về **advertised broker addresses**; client có thể bootstrap thành công nhưng không truy cập được broker tiếp theo vì DNS, route hoặc firewall chưa cho phép.

### 2.3. Đường private và đường public có kiểm soát

Các lựa chọn kiến trúc:

- **Private endpoint/private service connection:** đường vào dịch vụ quản lý thông qua endpoint riêng khi nhà cung cấp hỗ trợ. Cần kiểm tra DNS, route, chính sách endpoint và bên được phép sử dụng.
- **VPN/site-to-site hoặc đường kết nối riêng:** thích hợp khi nguồn ở data center khác, môi trường hybrid hoặc đối tác. Cần tính độ sẵn có, MTU, DNS, định tuyến hai chiều và chi phí.
- **Peering/transit network:** kết nối giữa các vùng mạng; không mặc định có định tuyến chuyển tiếp qua mạng thứ ba. Kiểm tra CIDR overlap, route table, stateful firewall và policy.
- **NAT/egress proxy:** cho phép outbound qua điểm kiểm soát. NAT **không tự thực hiện allowlist hostname, kiểm tra danh tính hay ngăn rò rỉ**; nếu cần hạn chế egress theo tên dịch vụ, dùng proxy/firewall và cơ chế xác thực phù hợp.
- **Public endpoint có TLS và allowlist:** có thể là phương án được tổ chức chấp thuận trong một số trường hợp; cần đánh giá rủi ro, kiểm soát IP nguồn ổn định, mTLS/IAM, monitoring và lộ diện mạng.

Mục tiêu không phải “mọi thứ buộc phải cùng subnet”, mà là **giảm bề mặt truy cập, giới hạn đường đi, bảo vệ luồng và vẫn đáp ứng SLO**.

### 2.4. DNS là một phần của connectivity contract

Nhiều sự cố “mạng không hoạt động” đến từ DNS:

- `orders-db.internal` được giải ra IP cũ sau failover.
- Workload dùng resolver khác giữa laptop, node Spark và pod.
- Private endpoint tạo tên DNS chỉ có hiệu lực trong một vùng mạng.
- DNS split-horizon trả IP private trong một VPC nhưng public từ VPC khác.
- CNAME/TTL/cert hostname không khớp sau migration.
- Spark driver phân giải được, nhưng **Spark executors** ở node khác không truy cập cùng đích.

Đừng thay hostname production bằng IP hardcode chỉ để vượt qua lỗi DNS: có thể phá kiểm tra chứng chỉ, failover và chính sách quản trị. Cần phân tích đường DNS và cập nhật cấu hình bằng quy trình chính thức.

## 3. Kiểm soát kết nối theo nhiều lớp

### 3.1. Firewall, route và network policy

Đối với một request từ `ingest-worker` tới `orders-db.internal:5432`, các điều kiện cần đúng đồng thời:

1. Workload được đặt đúng network/subnet/namespace theo thiết kế.
2. DNS trả địa chỉ đúng và client có route đến địa chỉ đó.
3. Lớp egress cho phép **bên khởi tạo** đi tới đích và port/protocol cần thiết.
4. Lớp ingress của server hoặc managed service cho phép nguồn tương ứng.
5. Firewall trung gian/NACL/network policy/proxy không chặn đường đi hoặc đường phản hồi.
6. TLS handshake hoàn tất với chứng chỉ/danh tính phù hợp.
7. Database xác thực client và kiểm tra quyền SQL.
8. Số connection, quota, timeout và nguồn dữ liệu đáp ứng tình huống vận hành.

Một lớp allowlist thiếu không thể “bù” bằng cách cho phép `0.0.0.0/0` ở lớp khác.

### 3.2. Phân biệt chính sách ở các tầng

| Tầng | Điều kiểm soát được | Điều **không** tự bảo đảm |
| --- | --- | --- |
| Routing table | Có/không có đường tới CIDR hoặc endpoint | Danh tính client, quyền đọc dữ liệu |
| Stateful network firewall/security group | Port/protocol/nguồn/đích, tùy sản phẩm | Mức quyền SQL, schema, row-level access |
| Kubernetes NetworkPolicy | Lưu lượng ingress/egress cho pod trong phạm vi plugin hỗ trợ | Traffic ngoài phạm vi CNI, quyền IAM |
| DNS policy/resolver | Tên miền được phân giải, có thể lọc domain | Chứng chỉ hợp lệ, endpoint tin cậy |
| TLS/mTLS | Mã hóa đường truyền, xác minh server và có thể client | Client có quyền `SELECT`/`WRITE` |
| IAM/DB GRANT/Kafka ACL | Danh tính được phép thực hiện thao tác cụ thể | Route/TCP/DNS hoạt động |
| Data contract/quality gate | Đúng schema, chất lượng và độ mới | Security boundary, authentication |

**Tư duy defense in depth:** hai workload cùng truy cập được network endpoint vẫn không nên dùng chung danh tính và quyền dữ liệu.

### 3.3. Giới hạn egress theo mục đích

Một ingest worker chỉ cần truy cập:

- PostgreSQL nguồn.
- Secret/identity endpoint.
- Object storage landing đích.
- Log/metrics endpoint.

Nếu worker còn có thể gọi tùy ý mọi IP bên ngoài, một lỗi SSRF hoặc credential bị lộ sẽ mở rộng nguy cơ xuất dữ liệu. Có thể chặn outbound mặc định và mở những luồng đã đăng ký, nhưng lưu ý dịch vụ cloud quản lý có thể cần **nhiều endpoint/hostname động**. Phải kiểm tra đầy đủ luồng phụ thuộc, ví dụ metadata service, certificate chain, object storage redirect, catalog, service discovery và DNS.

Không tự ý chặn mọi traffic rồi deploy đồng loạt: cần test thực tế trong môi trường gần production, có rollback và owner mạng tham gia.

## 4. Danh tính workload: con người, dịch vụ và phiên chạy

### 4.1. Service identity khác với user identity

Một kỹ sư có thể có quyền truy vấn warehouse qua SSO để điều tra, nhưng **pipeline production không nên chạy bằng tài khoản cá nhân**. Tài khoản cá nhân có thể bị vô hiệu hóa, thay đổi quyền hoặc bị dùng sai mục đích; việc audit cũng khó xác định trách nhiệm tự động hóa.

Một hệ thống có thể dùng:

- **Workload identity/service account:** định danh cho một pipeline hoặc thành phần chạy.
- **Federated identity/role assumption:** workload nhận credential ngắn hạn từ một nguồn danh tính tin cậy qua OIDC/metadata hoặc cơ chế tương đương.
- **Service principal:** định danh ứng dụng được hệ thống xác thực chấp nhận.
- **Database role:** quyền trong PostgreSQL/warehouse, có thể được ánh xạ với IAM hoặc có credential riêng.
- **Kafka principal:** danh tính client theo cơ chế SASL/mTLS.
- **Key management principal:** danh tính cần được phép dùng khóa mã hóa khi đọc/ghi dữ liệu mã hóa.

**Không coi toàn bộ các identity này là một.** Ví dụ job Spark chạy bằng một IAM role nhưng kết nối PostgreSQL qua một DB role; cần quản lý cả hai lớp và mối liên kết.

### 4.2. Ma trận quyền theo nhiệm vụ

| Workload | Tài nguyên | Thao tác cần | Thao tác không nên có |
| --- | --- | --- | --- |
| `orders-ingest-prod` | `orders_db.public.orders` | `CONNECT` + `SELECT` được phê duyệt | `UPDATE`, `DELETE`, `ALTER`, quyền administrator |
| `orders-cdc-prod` | Publication/slot CDC theo thiết kế | Quyền đọc CDC chuyên biệt, phạm vi được thẩm định | Superuser chỉ để “cho dễ kết nối” |
| `orders-stream-prod` | Topic `orders.events.v1` + consumer group riêng | Consume/describe và hoạt động group cần thiết | Produce/delete topic khác, quyền cluster admin |
| `orders-ingest-prod` | `landing/orders/` | Ghi/list trong prefix và quyền mã hóa tối thiểu | Xóa toàn bucket, đọc prefix nhạy cảm không liên quan |
| `spark-transform-prod` | Bronze/Silver | Đọc bronze, ghi silver theo table protocol | Viết lại mart/production schema ngoài nhiệm vụ |
| `dbt-build-prod` | Warehouse schemas | Đọc nguồn được duyệt, tạo/cập nhật model ở schema đích | DDL trên toàn bộ database hoặc quyền user admin |
| `finance-report-reader` | Mart đã công bố | `SELECT` các view được phép | Đọc raw PII, sửa bảng hoặc truy cập staging |
| `pipeline-ci-dev` | Data/compute dev | Build/test trên namespace cô lập | Truy cập production secrets hoặc PII production mặc định |

Trong thực tế quyền của table format có thể yêu cầu thêm quyền **metadata, object list, read, write và commit**, hoặc các thao tác cleanup an toàn. Cần xác định theo giao thức storage/table format thay vì cấp `*` tràn lan vì thấy một lần `403 Forbidden`.

### 4.3. Phạm vi danh tính nên nhỏ đến đâu?

Chọn danh tính có **một nhiệm vụ và một miền quyền hợp lý**:

- Tách `dev`/`staging`/`prod`, tránh một role có thể ghi cả ba.
- Tách connector đọc database khỏi transformer ghi vào lakehouse khi có thể.
- Tách **reader của mart** khỏi **writer/owner** của mart.
- Tách quyền provision hạ tầng (CI deploy) khỏi quyền truy cập dữ liệu thường ngày (runtime job).
- Tách quyền **xóa/GC** khỏi quyền ghi dữ liệu thông thường nếu kiến trúc cho phép.
- Không dùng cùng credential tĩnh trên nhiều pipeline chỉ vì chúng chạy trong cùng cluster.

Tách quá vụn cũng tăng quản trị, nên thiết kế theo **trust boundary, dữ liệu nhạy cảm, rủi ro và trách nhiệm vận hành**, không đếm số role như mục tiêu tự thân.

## 5. Xác thực, secret management và TLS

### 5.1. Vòng đời credential

Một thiết kế được khuyến nghị thường ưu tiên:

1. Identity của workload được ràng buộc với môi trường thực thi (ví dụ service account được tin cậy, OIDC issuer, workload metadata).
2. Workload nhận **token/credential ngắn hạn** khi chạy thay vì nhúng password dài hạn vào repository.
3. Permission chỉ cấp những thao tác mà job cần.
4. Credential được lưu và truyền qua kênh được bảo vệ; không log token hoặc secret.
5. Token được gia hạn/rotation theo cơ chế được hỗ trợ, có kiểm tra lỗi hết hạn.
6. Quyền bị thu hồi khi job hoặc sản phẩm dữ liệu bị ngừng hỗ trợ.

Khi dịch vụ nguồn **chỉ hỗ trợ username/password**, hãy dùng secret manager và cách rotation được chấp thuận, giới hạn TTL và quyền đọc secret. Việc chỉ chuyển password từ file cấu hình sang biến môi trường **không tự bảo đảm bí mật an toàn**: biến môi trường có thể xuất hiện trong diagnostic dump hoặc cấu hình hiển thị. Tránh in config/raw exception chứa credential.

### 5.2. TLS không chỉ là bật mã hóa

Một kết nối nguồn production cần xác nhận:

- **Encryption in transit:** dữ liệu được mã hóa trên đường truyền.
- **Server authentication:** hostname và certificate chain của server được kiểm tra với CA tin cậy.
- **Client authentication:** password/token/mTLS/SASL phù hợp với source.
- **Certificate lifecycle:** chứng chỉ, CA, tên endpoint, ngày hết hạn và rotation có owner.
- **Giảm khả năng MITM:** tránh chế độ chỉ mã hóa nhưng bỏ kiểm tra danh tính server khi yêu cầu bảo mật là xác minh danh tính.

Với PostgreSQL dùng libpq, `sslmode=verify-full` yêu cầu kiểm tra CA và tên host theo khả năng thư viện; `sslmode=require` chủ yếu yêu cầu TLS và không nên bị nhầm với mức xác minh hostname đầy đủ. Cấu hình chi tiết có thể khác theo driver.

**Không đặt `sslmode=disable` hoặc “skip certificate verification” vào ví dụ production** để vượt một lỗi handshake. Cần kiểm tra CA trust, hostname, SNI hoặc endpoint đã được cấp phát đúng.

### 5.3. Nguyên tắc với secrets trong Spark và scheduler

- Spark driver và executors có **ranh giới process/host** khác nhau; không giả định biến ở driver luôn có và an toàn ở executors.
- Không đặt password/secret vào command line, Spark conf được hiển thị, log, notebook, YAML repository hoặc task arguments không kiểm soát.
- Dùng secret integration, credential provider hoặc identity federation được runtime hỗ trợ; kiểm tra cách connector truyền credential tới executor.
- Tránh XCom/task result chứa token, payload nguồn hoặc SQL có literal nhạy cảm.
- Khi credential rotation giữa job dài hạn, thiết kế **refresh/reconnect** thay vì dựa trên secret chỉ đọc một lần lúc khởi tạo.
- Giới hạn quyền truy cập Spark event log, UI, executor stderr, dbt artifacts và warehouse query history.

## 6. Thiết kế kết nối theo loại nguồn dữ liệu

### 6.1. PostgreSQL và các hệ quản trị quan hệ

Một kết nối đọc bảng không cần quyền quản trị toàn bộ database. Với batch extract:

- Tạo role đọc riêng, ví dụ `orders_extract_reader`.
- Giới hạn `CONNECT` vào database được phép, `USAGE` schema và `SELECT` các bảng cần thiết.
- Chỉ truy vấn những cột/đối tượng đã được data owner phê duyệt; nếu có dữ liệu nhạy cảm nên cung cấp view hạn chế cột hoặc masking phù hợp.
- Cấu hình TLS kiểm tra certificate, giới hạn connection pool, statement timeout và khả năng đọc từ replica nếu thỏa mục tiêu độ nhất quán.
- Bàn giao chính sách query load để tránh làm suy giảm OLTP production.
- Với snapshot nhiều bảng, xác định mức isolation và khả năng chụp snapshot nhất quán; không coi các truy vấn chạy nối tiếp là cùng một ảnh dữ liệu.

Ví dụ SQL cho PostgreSQL, **giả định role đã được người quản trị tạo theo quy trình bảo mật**:

~~~sql
-- Ví dụ quyền đọc của một batch extractor.
-- Người có thẩm quyền phải xem ownership và quyền mặc định đang tồn tại.
GRANT CONNECT ON DATABASE orders_db TO orders_extract_reader;
GRANT USAGE ON SCHEMA public TO orders_extract_reader;

GRANT SELECT ON TABLE public.orders TO orders_extract_reader;
GRANT SELECT ON TABLE public.order_items TO orders_extract_reader;

-- Không cấp quyền ghi hay quản trị cho role đọc snapshot.
-- Nếu schema có PII ngoài phạm vi, dùng view hạn chế theo chính sách.
~~~

Các câu `GRANT` trên **không mặc nhiên xóa quyền rộng đã được cấp trước đó** và không xét kế thừa quyền qua các role khác. Khi triển khai, cần kiểm tra effective privileges và quyền mặc định, ownership, RLS/masking nếu có. SQL trên không phải cấu hình đủ cho CDC.

### 6.2. Snapshot/batch khác CDC

Một CDC connector thường cần đọc **thay đổi được ghi trong transaction log** của nguồn, chứ không chỉ chạy `SELECT`:

| Mặt | Snapshot batch | CDC |
| --- | --- | --- |
| Đường mạng | Client tới DB read endpoint | Connector tới endpoint hỗ trợ log/replication |
| Quyền | `SELECT` các bảng/view được duyệt | Quyền replication/publication/slot theo sản phẩm và thiết kế |
| Trạng thái | Run/cutoff/snapshot ID | LSN/binlog position/offset, slot và checkpoint |
| Tác động nguồn | Scan dữ liệu, có thể tạo tải lớn | Giữ log/trạng thái; slot chậm có thể làm WAL tích tụ |
| Phục hồi | Re-run/backfill theo snapshot | Resume từ offset với thiết kế idempotent |
| Rủi ro | Snapshot không nhất quán nếu nhiều query rời | Lag, mất quyền/slot, schema drift |

Trong PostgreSQL, logical replication có yêu cầu về cấu hình nguồn, publication/slot, quyền và quản lý WAL phụ thuộc phiên bản và dịch vụ managed. **Không tự cấp `SUPERUSER` hoặc role `REPLICATION` rộng chỉ để thử kết nối**; quyền cần do DBA/source owner xem xét theo khả năng nền tảng. CDC có thể tạo ảnh hưởng đến WAL retention, recovery và storage nguồn nếu consumer bị chậm.

### 6.3. Ví dụ Python kết nối PostgreSQL với xác minh TLS

Đoạn mã dùng **psycopg phiên bản 3**, giả định package đã được cài và source owner cung cấp CA phù hợp qua secret/config an toàn. Ví dụ chỉ truy vấn số lượng, không in raw đơn hàng:

~~~python
import os
from datetime import datetime, timezone
import psycopg

# Mọi biến môi trường phải được cấp qua hệ thống secret/config được quản lý.
# Không đưa password vào log hoặc ghi source code.
def fetch_order_count(start_utc: datetime, end_utc: datetime) -> int:
    with psycopg.connect(
        host=os.environ["ORDERS_DB_HOST"],          # tên DNS khớp chứng chỉ
        dbname=os.environ["ORDERS_DB_NAME"],
        user=os.environ["ORDERS_DB_USER"],
        password=os.environ["ORDERS_DB_PASSWORD"],
        sslmode="verify-full",
        sslrootcert=os.environ["ORDERS_DB_CA_PATH"],
        connect_timeout=10,
        options="-c statement_timeout=60000",
        application_name="orders_snapshot_reader",
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT COUNT(*)
                FROM public.orders
                WHERE updated_at_utc >= %s
                  AND updated_at_utc < %s
                """,
                (start_utc, end_utc),
            )
            return int(cur.fetchone()[0])


if __name__ == "__main__":
    count = fetch_order_count(
        datetime(2026, 12, 15, tzinfo=timezone.utc),
        datetime(2026, 12, 16, tzinfo=timezone.utc),
    )
    print({"event": "SOURCE_READ_CHECK", "row_count": count})
~~~

Giới hạn:

- Đây là **ví dụ kết nối ngắn**, không phải thiết kế ingest production đầy đủ: chưa quản lý pool, retry, query batching, snapshot isolation, checkpoint và backpressure.
- `sslmode="verify-full"` cần CA đúng và hostname trong chứng chỉ khớp với đích; đừng tắt xác minh khi gặp lỗi.
- `application_name` dùng để hỗ trợ quan sát ở database; nếu cần liên kết run hãy đặt định danh phi nhạy cảm có độ dài hợp lệ và theo giới hạn của driver/source.
- `COUNT(*)` trên bảng lớn vẫn có thể đắt, gây tải I/O; chỉ dùng với bộ lọc/index/phương án lấy số liệu phù hợp hoặc trong môi trường thử nghiệm.
- Secret lấy từ biến môi trường chỉ là cơ chế đưa vào process của ví dụ; trên production ưu tiên integration danh tính ngắn hạn/secret manager và kiểm tra exposure của môi trường.
- Để bảo vệ hệ thống nguồn, cần timeout, hạn kết nối và cơ chế hạn tốc độ, không tạo vô số connection từ mỗi partition Spark.

### 6.4. Kafka hoặc event streaming

Kafka có các lớp cần cấp riêng:

- **Network:** broker bootstrap và tất cả địa chỉ broker mà metadata trả về đều reachable.
- **TLS:** chứng chỉ broker, hostname và CA đáng tin.
- **Client authentication:** ví dụ SASL/SCRAM, SASL/OAuth hoặc mTLS, theo hệ thống thực tế.
- **ACL:** đọc đúng topic, thao tác đúng consumer group, describe resource cần thiết; producer chỉ có quyền ghi đúng topic khi nhiệm vụ đòi hỏi.
- **Schema:** schema registry/contract có thể là endpoint khác, cần mạng và quyền riêng.
- **State:** offsets/checkpoint, retry, khả năng replay theo retention của topic.

Ví dụ một kết nối **SASL_SSL** chỉ chứng minh Kafka client được xác thực ở tầng broker khi cấu hình đúng; **không chứng minh** principal có quyền đọc `orders.events.v1` và group `orders-ingest-prod`. Nếu bị lỗi `TopicAuthorizationException`, cần xem ACL của principal/resource, không mở firewall toàn mạng.

Đặc biệt, khi broker nằm sau load balancer, advertised listeners phải có DNS/port **mà chính client thực sự truy cập được**. Một lệnh TCP test tới bootstrap server không đủ xác nhận kết nối toàn cluster.

### 6.5. Object storage và lakehouse

Một job lakehouse có thể cần:

- `LIST`/đọc object trong prefix nguồn.
- Ghi data files vào prefix đích được phép.
- Đọc/ghi metadata/transaction log theo table format.
- Gọi catalog/metastore và dùng KMS key để mã hóa/giải mã nếu được thiết kế.
- Commit snapshot theo cơ chế được engine hỗ trợ.
- Cleanup/orphan handling chỉ bằng danh tính được cấp quyền phù hợp.

Không chỉ cấp quyền tới data prefix mà quên metadata/catalog sẽ gây lỗi ghi bảng dù upload file thành công. Nhưng cấp quyền **DELETE toàn bucket** để xử lý orphan có rủi ro lớn; nên tách actor cleanup, review retention và kiểm tra reference của snapshot.

**Không coi việc Spark đã upload một số file là dữ liệu đã publish.** Với table format có transaction log, data files và metadata commit là những bước riêng; consumer phải đọc qua table protocol hoặc release manifest phù hợp.

### 6.6. Warehouse, dbt và nguồn SaaS/API

Với dbt/warehouse:

- Runner có đường TLS tới endpoint/driver; nếu warehouse có private connectivity, kiểm tra endpoint DNS và network policy.
- Role dbt được phép đọc những source relation đã duyệt, tạo/cập nhật objects trong **target schema** thích hợp.
- Tách service identity của production, CI và developer; không cho CI ghi đè bảng production.
- Theo dõi quota/concurrency, query timeout và billing, vì cấp đường mạng đúng không giải quyết nghẽn warehouse.
- Nếu dùng OAuth/service principal, xác định audience, scope, token lifetime và rotation.

Với SaaS API:

- TLS, domain allowlist/egress proxy, API scopes, pagination, rate limit, retry có backoff, cursor và watermark.
- Token phải có quyền tối thiểu; không ghi token/authorization header vào log.
- Không coi response HTTP 200 là dữ liệu hợp lệ nếu API trả trang thiếu, schema đổi hoặc sử dụng cursor sai.
- Khi API là hệ thống bên thứ ba, cần đánh giá hợp đồng dữ liệu, địa điểm xử lý và bảo vệ thông tin trước khi đưa dữ liệu ra ngoài.

## 7. Mã hóa ý định kết nối thành cấu hình có thể review

Một cách tổ chức DataOps là mô tả **ý định kết nối** trước rồi để team platform/security chuyển thành chính sách thật qua Infrastructure as Code (IaC).

Ví dụ file policy **mang tính thiết kế**:

~~~yaml
# Spec minh họa; KHÔNG phải cú pháp Terraform/Kubernetes/cloud IAM mặc định.
policy_id: conn-orders-ingest-prod-v1
owner: data-platform-team
environment: prod
requester_identity: workload:orders-ingest-prod
source:
  service: orders-db
  hostname: orders-db.internal
  protocol: tcp
  port: 5432
  tls: verify-server-name-and-ca
destination:
  logical_dataset: landing/orders
  operation: write
  transport: https
  storage_scope: prod/landing/orders/
authorization:
  database_role: orders_extract_reader
  allowed_sql_actions:
    - SELECT:public.orders
    - SELECT:public.order_items
  storage_actions:
    - list:prod/landing/orders/
    - write:prod/landing/orders/
logging:
  include:
    - pipeline_id
    - run_id
    - connection_target_id
    - result_code
  exclude:
    - password
    - token
    - raw_row_payload
review:
  source_owner: orders-domain-owner
  security_owner: platform-security
  expiry_review_date: "2027-03-31"
~~~

Đây chỉ là **một bản yêu cầu có thể kiểm tra**. Trong production, nguồn và đích là **hai đường kết nối** cần khai báo network rules riêng: worker → DB và worker → object storage; thêm worker → identity/secret/monitoring endpoints nếu cần. Tài liệu ở trên không tự tạo firewall rule hay SQL GRANT.

Từ spec này có thể phát sinh các công việc:

1. Gắn workload identity cụ thể vào runtime namespace/service account.
2. Cho phép đúng egress từ workload tới DB port và storage endpoint.
3. Kiểm tra inbound của source DB và các firewall trung gian.
4. Gắn DB role cùng permission/connection quota.
5. Cấp quyền object prefix/catalog/KMS theo write pattern.
6. Bật TLS validation, secret rotation và audit logs.
7. Chạy synthetic connectivity + authorization tests.
8. Lưu approval/change record và tự kiểm tra drift.

### 7.1. Đừng nhầm network rule với data authorization

Một quy tắc mạng cho phép `orders-ingest-prod` → DB port **chưa thể giới hạn bảng**. Quyền bảng phải được enforce tại PostgreSQL/warehouse bằng GRANT/RLS/view/masking hoặc policy engine phù hợp.

Ngược lại, policy object storage chỉ cho `write:prod/landing/orders/` có thể không đủ cho Spark table writer vì engine còn cần read/list, metadata transaction và commit protocol. Hãy khảo sát thao tác thực tế bằng **audit logs và contract của connector**, không bật quyền `*` chỉ vì job báo lỗi `AccessDenied`.

### 7.2. Phân quyền thay đổi và phê duyệt

Một request mở kết nối nên có:

- `request_id`, owner, purpose, dữ liệu/nhóm nhạy cảm, môi trường.
- Source/destination, protocol/port, identity và quyền chi tiết.
- Chứng minh nhu cầu và số liệu giới hạn nguồn, nếu là database OLTP.
- Ngày bắt đầu và thời điểm review/expire nếu là truy cập tạm.
- Kết quả threat/risk review theo chính sách tổ chức.
- Hướng giám sát, log và ứng phó khi truy cập bị lạm dụng.
- Cách rollback/revoke và người trực xử lý.

Đừng dùng rule bất biến chung cho mọi nhóm chỉ để giảm số ticket; việc bỏ phê duyệt và thiếu owner khiến rủi ro tích lũy lâu dài.

## 8. Mạng tốt nhưng hệ nguồn vẫn có thể quá tải

### 8.1. Connection pool và giới hạn đồng thời

Giả sử PostgreSQL nguồn chỉ cho phép **200 connection** theo thiết kế vận hành giả định. Các ứng dụng giao dịch đang sử dụng **60 connection**. Bốn job ingest được cấu hình mở **40 connection/job** khi chạy đồng thời.

Số connection dự kiến:

\[
60+4\times40 = \boxed{220},
\]

vượt khả năng giả định 200 connection **20 kết nối**. Chỉ mở firewall không giải quyết được; job có thể báo timeout, connection refused, lỗi quota hoặc gây ảnh hưởng hệ thống nguồn.

Nếu mỗi job có pool tối đa **20 connection**, tổng dự kiến:

\[
60+4\times20=\boxed{140},
\]

còn khoảng **60 connection** dự phòng trong mô hình đơn giản. Nhưng đây chưa phải khuyến nghị cài `20` cho mọi môi trường: cần xét reserved connections, peak OLTP, pooling, transaction duration, query cost, replica và nhu cầu CDC. **Nhiều kết nối hơn không tự tăng throughput** nếu nguồn bị giới hạn I/O hoặc locks.

### 8.2. Retry có giới hạn, backoff và jitter

Một chiến lược retry hợp lý:

- Chỉ retry lỗi **có khả năng thoáng qua**: timeout tạm thời, một số lỗi mạng/giới hạn dịch vụ, theo contract và mã lỗi.
- **Không retry vô hạn** lỗi xác thực/không đủ quyền, chứng chỉ không tin cậy hoặc schema không tương thích; đưa ra cảnh báo có owner.
- Dùng exponential backoff với jitter, giới hạn tổng số lần/thời gian.
- Cấu hình connection/statement timeout và concurrency theo giới hạn nguồn.
- Đảm bảo **idempotency** của ingest, checkpoint và sink; retry có thể tạo duplicate.
- Khi endpoint suy giảm, cân nhắc circuit breaker hoặc tạm dừng pipeline thay vì tạo retry storm.
- Với CDC, theo dõi lag và log retention; đừng retry bằng cách tạo nhiều replication slots không được quản lý.

Ví dụ tính khoảng nghỉ: base 1 giây, hệ số 2, tối đa 30 giây, cộng random jitter trong phạm vi được thiết kế. Đây là **cách mô tả chính sách**, không phải hằng số tối ưu cho mọi hệ nguồn.

### 8.3. Failover và replay

Khi database chuyển sang replica hoặc endpoint failover:

- DNS có thể thay IP; pool cũ cần tự reconnect theo cơ chế được hỗ trợ.
- Chứng chỉ server và hostname sau failover phải tiếp tục được xác minh.
- Snapshot/replica lag có thể làm đọc dữ liệu cũ; xác định yêu cầu consistency.
- CDC slot/offset và khả năng resume có thể khác theo dịch vụ và topology.
- Job không được tự tạo dữ liệu trùng do đọc lại sau failover.
- Cần có cơ chế dừng tạm/cô lập khi nguồn không đáp ứng độ nhất quán cam kết.

Đặc biệt, đọc từ read replica có thể giúp giảm tải nguồn chính nhưng không tự đáp ứng **freshness SLO** nếu replica lag. Hãy đo độ trễ thực tế thay vì chỉ xem kết nối `SUCCEEDED`.

## 9. Tách môi trường, CI/CD và quản lý thay đổi hạ tầng

### 9.1. Bảo đảm dev/staging không truy cập prod ngoài dự kiến

Tách biệt nên có ở nhiều lớp:

| Lớp | Dev/CI | Production |
| --- | --- | --- |
| Network | Namespace/subnet/endpoint dành cho thử nghiệm | Đường riêng tới nguồn/warehouse prod |
| Service identity | `orders-ingest-dev` | `orders-ingest-prod` |
| Secrets | Secrets dev và mẫu dữ liệu được phép dùng | Production secrets, quyền chặt |
| Storage | Prefix/bucket không ảnh hưởng prod | Storage và release chính thức |
| Warehouse | Schema CI tách theo PR/run | Schema được kiểm soát và publish |
| Observability | Log thử nghiệm, retention khác | Sự kiện có correlation/run metadata và audit |
| Approvals | Tự động theo phạm vi rủi ro thấp | Review kỹ thuật, owner nguồn và security |

Không cấp luôn network từ runner CI tới DB prod chỉ để integration test tiện hơn. Có thể dùng dữ liệu tổng hợp/giả lập, replica dành cho test hoặc môi trường được cấp phép riêng. Khi cần thử kết nối thật tới production, xác định phạm vi, danh tính, thời hạn và tránh truy vấn gây tải.

### 9.2. IaC và policy-as-code

Các thay đổi hạ tầng nên được review và trace qua:

~~~mermaid
flowchart LR
    PR["Pull request IaC / policy"] --> VAL["Lint + schema + security tests"]
    VAL --> PLAN["Plan / diff tài nguyên và quyền"]
    PLAN --> APP["Approval theo rủi ro"]
    APP --> DEP["Apply có kiểm soát"]
    DEP --> TEST["Connectivity + permission tests"]
    TEST --> MON["Monitor + drift detection"]
    MON -. "phát hiện drift" .-> PR
~~~

Điều nên kiểm tra trong pull request:

1. Rule mới mở port nào, từ identity/subnet nào tới service nào?
2. Có tạo inbound/outbound quá rộng như mọi CIDR hoặc mọi resource?
3. Có mở quyền DB/Kafka/object storage/warehouse ngoài đúng mục đích?
4. Có tiết lộ secret, access key, certificate private key hoặc raw SQL chứa dữ liệu nhạy cảm?
5. Có thay đổi DNS, route, proxy, KMS hoặc security policy khiến workload khác bị ảnh hưởng?
6. Có kế hoạch rollback khi áp dụng policy làm mất kết nối ingestion?
7. Có unit/contract tests cho các luồng được phép và các luồng phải bị từ chối?

**Không chỉ test kết nối thành công.** Một thiết kế bảo mật phải có **negative tests**: role ingest không được `DELETE` ở database; workload dev không truy cập prod; job xuất dữ liệu không đọc prefix PII ngoài phạm vi.

### 9.3. Terraform không thay thế kiểm tra quyền ở runtime

Một plan IaC có thể cho thấy permission được cấu hình đúng theo mong muốn, nhưng:

- Role đang chạy có thể khác role đã dự kiến (sai binding).
- Chính sách deny ở tổ chức, bucket, KMS hoặc endpoint có thể phủ quyết allow.
- Effective permissions có thể có từ nhóm/role kế thừa.
- DNS và tuyến mạng thực tế có thể khác do failover hoặc thay đổi resolver.
- Ứng dụng có thể cache credential cũ sau rotation.
- Warehouse/table grants có thể được thay đổi ngoài IaC.

Do đó sau apply cần kiểm tra **danh tính thực tại runtime** và hoạt động thực với các thao tác tối thiểu, có ghi nhận kết quả.

## 10. Observability: từ kết nối đến bản dữ liệu đã công bố

Đừng coi một chỉ số `TCP connection succeeded` là bằng chứng pipeline đã hoạt động đúng. Đường thành công đủ phải là:

~~~mermaid
flowchart TD
    DNS["Resolve DNS"] --> TCP["TCP / route / firewall"]
    TCP --> TLS["TLS verify server"]
    TLS --> AUTH["Authenticate client"]
    AUTH --> AZ["Authorize operation"]
    AZ --> READ["Đọc dữ liệu / nhận event"]
    READ --> WR["Ghi output + commit"]
    WR --> DQ["Quality gate"]
    DQ --> PUB["Publish product"]
~~~

Mỗi giai đoạn có thể thất bại độc lập. Ví dụ certificate xác minh thành công và query chạy, nhưng schema thay đổi khiến `dbt test` thất bại; đó là **lỗi hợp đồng dữ liệu**, không nên mở thêm cổng mạng.

### 10.1. Bộ metric và event khuyến nghị

| Tín hiệu | Trường/metric ví dụ | Dùng để làm gì? |
| --- | --- | --- |
| DNS | `dns_resolution_failures_total`, lookup latency | Phát hiện lỗi resolver/endpoint |
| TCP | `connection_timeouts_total`, connect latency | Route, firewall, nguồn quá tải |
| TLS | `tls_handshake_failures_total{reason}` | Chứng chỉ, CA, hostname, protocol |
| Authentication | `auth_failures_total{source_type}` | Token/secret/principal sai hoặc hết hạn |
| Authorization | `permission_denied_total{action}` | Thiếu quyền hoặc policy deny |
| Capacity | `open_connections`, `pool_wait_seconds` | Giới hạn nguồn, pool, contention |
| Streaming | `consumer_lag`, `checkpoint_age` | Nguồn đến nhưng xử lý không bắt kịp |
| Throughput | `records_ingested_total`, `bytes_processed_total` | Khối lượng đầu vào, tốc độ |
| Reliability | `retry_count`, `pipeline_failures_total` | Lỗi tạm thời hoặc lặp lại |
| Data quality | `schema_contract_violations`, `freshness_lag` | Dữ liệu usable chứ không chỉ reachable |
| Data release | `publish_completed`, `output_commit_id` | Kết quả chính thức đã có cho consumer |
| Security | Denied network flows, anomalous access | Phát hiện truy cập ngoài phạm vi |

Khi thiết kế metrics, tránh đưa `run_id`, `customer_id`, email hoặc địa chỉ nguồn cá nhân vào **label cardinality cao**. Định danh chi tiết nên ở log/trace có quyền truy cập và retention. Trong log, ghi mã lỗi đã chuẩn hóa cùng `pipeline_id`, `task_id`, `run_id` và `source_id`, không ghi password hoặc dữ liệu của bản ghi nguồn.

### 10.2. Ví dụ log an toàn

~~~json
{
  "event_time_utc": "2026-12-16T02:05:20Z",
  "level": "WARN",
  "event_type": "SOURCE_CONNECTION_FAILED",
  "environment": "prod",
  "pipeline_id": "orders_daily",
  "run_id": "run-20261216-0200",
  "task_id": "extract_orders",
  "source_id": "orders-db",
  "network_target_id": "orders-db-private-endpoint",
  "protocol": "postgresql_tls",
  "phase": "TLS_VERIFY",
  "error_code": "CERTIFICATE_HOSTNAME_MISMATCH",
  "retryable": false
}
~~~

Log này thể hiện vấn đề **xác minh danh tính endpoint**. Cách xử lý đúng là xem endpoint hostname, CA/certificate và sự thay đổi DNS, không tự chuyển sang TLS bỏ xác minh hoặc cấp thêm quyền DB.

### 10.3. Ai có quyền xem dữ liệu quan sát?

Network logs có thể chứa IP nội bộ và tên service; warehouse query history có thể có SQL literals; Spark event logs có thể chứa config và exception; database error logs đôi khi chứa thông tin nhạy cảm. Phân loại observability data, giới hạn quyền, che các trường bí mật và đặt retention phù hợp. Chỉ sử dụng **synthetic sentinel** để test dò rò rỉ, tránh đưa dữ liệu cá nhân thật vào log.

## 11. Runbook phân tầng khi pipeline không kết nối được nguồn

### 11.1. Chẩn đoán theo lớp

| Triệu chứng | Lớp cần kiểm tra đầu tiên | Bằng chứng | Hành động phù hợp |
| --- | --- | --- | --- |
| `UnknownHost`/DNS timeout | DNS | Resolver trả gì trong **runtime**? Private zone/TTL? | Kiểm tra zone, resolver, endpoint, không hardcode IP |
| TCP connect timeout | Routing/firewall/capacity | Route, firewall counters, flow logs, source status | Kiểm tra đường hai chiều, quota, health |
| TCP connection refused | Endpoint/listener | Có service đang nghe đúng port? | Đối chiếu endpoint, port, service state |
| TLS hostname mismatch | TLS/DNS | Tên DNS và SAN certificate có khớp? | Sửa endpoint/cert/CA theo quy trình |
| Token expired/password rejected | Authentication | Credential lifetime/rotation và principal | Làm mới token/secret, kiểm tra binding |
| PostgreSQL `permission denied` | DB authorization | Role hiệu lực, schema/table grants, RLS | Cấp đúng quyền cần; không cấp admin |
| Kafka topic/group authorization error | Broker ACL | Topic, consumer group, principal | Sửa ACL cụ thể đã phê duyệt |
| Object storage `403` | IAM/policy/KMS | Action/prefix, explicit deny, KMS key | Kiểm tra effective permissions, không cấp wildcard |
| Query timeouts nhưng connection OK | Query load/source capacity | Active sessions, wait, locks, plan | Giảm concurrency, tối ưu query, read replica |
| CDC lag lớn | Connector/log/throughput | Offset, slot retention, source WAL, target backpressure | Xử lý throughput/slot an toàn |
| API `429` | Quota/rate limit | Retry-after, token scope, request rate | Backoff, giảm rate, không tăng thread |
| Job xanh nhưng mart trễ | Pipeline/data serving | Commit, DQ, scheduler, publish event | Phân tích E2E, không mở firewall vô cớ |

Chẩn đoán nên thực hiện **từ đúng môi trường runtime**: container, pod, Spark driver và khi cần các executor. Laptop của kỹ sư ping hoặc telnet được nguồn không chứng minh production job kết nối được vì đường mạng và danh tính khác nhau.

### 11.2. Ví dụ chuỗi sự cố

Giả sử sau khi chuyển PostgreSQL sang private endpoint:

1. Ingest job báo `CERTIFICATE_HOSTNAME_MISMATCH`.
2. Network team xác nhận TCP 5432 đã thông.
3. Kỹ sư phát hiện client dùng hostname cũ nhưng DNS trỏ tới endpoint mới có SAN khác.
4. Source owner xác nhận hostname/certificate chuẩn của endpoint mới.
5. Team cập nhật cấu hình DNS/connection với quy trình review, giữ nguyên `verify-full`.
6. Chạy smoke test read-only với role `orders_extract_reader`.
7. Kiểm tra checkpoint/cutoff để ingest không bỏ hoặc nhập lại đơn hàng.
8. Xác minh dữ liệu landing và mart đúng, không chỉ xác minh kết nối.

**Không sửa** bằng `sslmode=disable` hoặc bỏ xác minh hostname: thay đổi đó làm mất một lớp bảo vệ thay vì xử lý nguyên nhân gốc.

### 11.3. Phục hồi sau mất kết nối

Một sự cố kết nối có thể gây:

- Run batch bỏ lỡ kỳ xử lý.
- CDC lag/WAL retention tăng.
- Streaming consumer lag hoặc checkpoint quá cũ.
- Bảng đích thiếu phân vùng hoặc mới ghi staging chưa commit.
- Retry tạo duplicate nếu sink thiếu idempotency.
- SLA/freshness downstream vi phạm.

Sau khi mạng hoạt động trở lại, cần **quy trình phục hồi dữ liệu**: xác định lần chạy cuối đã commit, offset/cutoff chính xác, nguồn còn dữ liệu để replay không, consumer có bị ảnh hưởng, cần backfill nào và test đối soát nào phải chạy. Network reconnect thành công **không đồng nghĩa hệ thống đã khôi phục dữ liệu đúng**.

## 12. Triển khai an toàn và kiểm thử end-to-end

### 12.1. Test matrix cho kết nối mới

| Nhóm test | Kết quả mong đợi | Ghi chú |
| --- | --- | --- |
| DNS ở driver/executor | Resolve đúng endpoint được phê duyệt | Kiểm tra runtime thật |
| Route/TCP | Port cần thiết reachable, port ngoài phạm vi bị chặn | Dùng synthetic tests có giới hạn |
| TLS certificate | CA và hostname verification đạt | Test lỗi chứng chỉ phải bị từ chối |
| Authentication | Đúng workload identity đăng nhập được | Không dùng tài khoản cá nhân |
| Authorization (positive) | `SELECT`/consume/write đúng tài nguyên | Ghi kết quả minimal, không dump dữ liệu |
| Authorization (negative) | `DELETE` ngoài phạm vi và dev→prod bị từ chối | Kiểm tra chính sách quyền tối thiểu |
| Secret rotation | Job reconnect được sau rotation hợp lệ | Không log secrets |
| Capacity/load | Pool/concurrency không làm nguồn nghẽn | Test với owner nguồn |
| Failover | DNS/cert/reconnect hoạt động theo mục tiêu phục hồi | Tránh duplicate/replay mất dữ liệu |
| Data quality | Input/output đủ, đúng contract, có lineage | Connection OK chưa đủ |
| Observability | Run/task/source ID và error code được ghi | Không chứa payload/PII |
| Rollback | Có thể thu hồi rule, credential và trạng thái | Không phá dữ liệu đã commit |

### 12.2. Phát hành theo giai đoạn

1. **Design review:** nguồn/đích, security classification, identity matrix, lưu lượng, SLO, chi phí.
2. **IaC plan:** diff của route/DNS/firewall/identity/quyền; quét config rủi ro.
3. **Non-prod tests:** dùng mock/synthetic data và service identity riêng.
4. **Canary production:** giới hạn một task hoặc một phần dữ liệu đã được duyệt, theo dõi source load và lỗi.
5. **Rollout theo đợt:** mở rộng connector/partitions theo mức chấp thuận; tránh thả hàng trăm source connections một lúc.
6. **Post-deploy validation:** query/quyền/quality/lineage, freshness và trạng thái publish.
7. **Close-out:** ghi runbook, owner, định kỳ kiểm tra drift, rotation và hạn truy cập.

Thay đổi mạng có thể gián đoạn nhiều pipeline cùng lúc; chuẩn bị rollback cấu hình và **cơ chế replay dữ liệu** trong trường hợp job đã bỏ lỡ sự kiện hoặc phân vùng.

## 13. Bài thực hành tình huống

### Dữ kiện giả định

Bạn là Data Engineer phụ trách `orders_daily`. Nền tảng có:

- PostgreSQL `orders-db.internal:5432` nằm trong vùng mạng nguồn, có source owner riêng.
- Kafka topic `orders.events.v1` với bootstrap `kafka.internal:9093`; client dùng TLS + SASL và consumer group `orders-ingest-prod`.
- Spark trên vùng compute khác mạng nguồn; truy cập object storage landing qua HTTPS private endpoint.
- dbt runner ghi vào `mart.daily_orders` trên warehouse qua endpoint TLS.
- Job ingest prod chạy bằng service identity `orders-ingest-prod`. CI chạy bằng `orders-ingest-ci`.
- Nguồn DB giới hạn giả định **200 concurrent connections**, các ứng dụng nghiệp vụ đang dùng **60**; bốn job ingest có thể chạy cùng lúc.
- Hiện mỗi job mở **40 DB connections**, tổng lý thuyết **220** khi đồng thời.
- Sau đổi private endpoint, Spark driver nhận `CERTIFICATE_HOSTNAME_MISMATCH`, trong khi phép TCP connect tới 5432 vẫn thành công.
- Một job khác báo `403 AccessDenied` khi ghi file metadata lakehouse. Người vận hành đề xuất cấp `storage:*` cho mọi job.
- Một Kafka consumer bootstrap được nhưng lỗi khi truy cập broker được quảng bá trong metadata; ứng dụng CI cũng không được phép đọc topic prod.
- Một lần mất kết nối 45 phút khiến batch không nhận đủ sự kiện; deadline mart là 07:00 theo hợp đồng dữ liệu.

### Câu hỏi

1. Thiết kế **ma trận kết nối** cho ít nhất bốn đường: Spark/ingest→DB, Kafka consumer→brokers, ingest→object storage, dbt→warehouse. Với mỗi đường nêu bên khởi tạo, endpoint, port/protocol, danh tính, quyền và yêu cầu TLS.
2. Vì sao một phép TCP connect thành công **không chứng minh** PostgreSQL client kết nối an toàn? Nêu các bước giải quyết hostname mismatch mà không giảm bảo mật.
3. Tính tổng connection trong cấu hình hiện tại. Nếu giảm tối đa còn 20 connection mỗi job, tổng mới là bao nhiêu và dư bao nhiêu so với giới hạn? Những yếu tố nào vẫn cần kiểm tra ngoài phép cộng?
4. Với lỗi `403`, liệt kê ít nhất **năm kiểm soát** cần xem trước khi sửa IAM; giải thích vì sao không nên cấp `storage:*`.
5. Vì sao Kafka bootstrap thành công nhưng fetch thất bại? Kiểm tra những đường mạng và ACL nào?
6. Thiết kế hai **negative tests** để chứng minh `orders-ingest-ci` không đọc dữ liệu prod và `orders-ingest-prod` không có quyền xóa đơn trong PostgreSQL.
7. Sau khi mạng phục hồi, có thể tuyên bố pipeline hoàn thành vì job `SUCCEEDED` không? Hãy nêu cách xác minh missing events, checkpoint, commit và freshness.
8. Đề xuất bốn chỉ số/log quan sát để tách lỗi network, auth, authorization và data-quality.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Ví dụ: ingest→`orders-db.internal:5432` dùng PostgreSQL TLS xác minh CA/hostname với DB role `orders_extract_reader` và `SELECT` có phạm vi; Kafka consumer→`kafka.internal:9093` và broker advertised addresses dùng SASL/TLS với topic/group ACL cụ thể; ingest→landing endpoint HTTPS 443 bằng workload identity có write/list prefix và quyền metadata/KMS phù hợp; dbt→warehouse qua driver TLS và role chỉ đọc source, ghi target schema được duyệt. Mọi kết nối cần kiểm tra route/firewall ingress/egress và danh tính runtime.
2. TCP chỉ xác nhận transport. Lỗi TLS hostname mismatch cần kiểm tra DNS, certificate SAN, CA và endpoint chuẩn cùng source owner; giữ xác minh hostname, không tắt TLS hay dùng IP hardcode.
3. Hiện tại `60 + 4 × 40 = 220`, vượt 20. Giảm pool: `60 + 4 × 20 = 140`, còn 60 trong mô hình. Còn phải kiểm tra peak workload, reserved connections, connection pool thực, query load, replica, transaction timeout, concurrency và khả năng các job tạo thêm kết nối.
4. Kiểm tra principal thực đang dùng, object path/prefix, required action (write/list/read/commit), bucket policy/explicit deny, endpoint policy, KMS key permissions, catalog/metastore và table-format protocol. Cấp `storage:*` có thể mở quyền đọc/xóa dữ liệu ngoài phạm vi; cần sửa đúng action/resource.
5. Client nhận metadata broker addresses có thể nằm ngoài network route, thiếu DNS/firewall; ngoài ra topic/group ACL hoặc SASL principal có thể thiếu. Cần thử tới tất cả broker được quảng bá trong đúng runtime và xác minh ACL.
6. Dùng test identity `orders-ingest-ci` thử truy cập prod topic/prefix theo cách không lấy dữ liệu thật: kết quả phải `DENIED`; dùng role `orders_extract_reader` kiểm tra privilege metadata hoặc thử thao tác ghi không gây side effect trong môi trường test được phép, bảo đảm `UPDATE/DELETE` không được cấp. Không thực hiện xóa thật trên production để test.
7. Không. Phải đối chiếu cutoff/offset, snapshot nguồn, data count, late events và checkpoint, xác định run cuối đã commit, kiểm tra duplicate và quality, backfill idempotent, xác nhận output snapshot đã publish đúng hạn. Scheduler `SUCCEEDED` không chứng minh consumer có dữ liệu đầy đủ.
8. Ví dụ `dns_resolution_failures_total`, `tls_handshake_failures_total{reason}`, `auth_failures_total`, `permission_denied_total{action}`, `consumer_lag`, `data_quality_contract_violations`, cùng log có `pipeline_id/run_id/task_id/source_id/phase/error_code`. Không ghi secrets hoặc payload.

</details>

## 14. Checklist thiết kế trước production

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| Có sơ đồ data/control flow và ranh giới tin cậy? | Topology + data flow diagram được owner xác nhận |
| Mỗi luồng có **source, destination, protocol, port, DNS, route và owner**? | Connectivity matrix không dùng rule mở rộng mặc định |
| Các mạng dev/CI/prod và vùng dữ liệu nhạy cảm được tách? | Network policy và IAM role bindings |
| Đã kiểm tra inbound và outbound tại đúng runtime? | Test driver/executor/connector và logs mạng |
| Private endpoint, VPN/proxy, DNS và failover được thiết kế rõ? | DNS/route test và phương án dự phòng |
| TLS xác minh server hostname và CA khi yêu cầu? | Cert test, rotation/expiry monitoring |
| Workload identity không dùng tài khoản cá nhân prod? | Identity binding và audit |
| Quyền DB/Kafka/object/warehouse theo nhiệm vụ tối thiểu? | Effective permissions và negative tests |
| Secrets được quản lý, không hardcode và có rotation? | Secret integration/review |
| Source owner chấp thuận tải, pool, CDC slot và rate limit? | Connection/concurrency budget |
| Có retry backoff, timeout, checkpoint và idempotency? | Integration/recovery tests |
| Có grant riêng cho catalog/metadata/KMS khi cần? | Audit logs và effective authorization |
| Có test schema, chất lượng và publish sau khi kết nối? | Data-quality gate và output commit |
| Observability phân biệt DNS/TCP/TLS/auth/authz/data? | Structured logs/metrics/dashboard |
| Hệ dev/CI không có đường đọc/write prod ngoài quy trình? | Isolation/negative test results |
| IaC, rule review, owner, rollback và drift detection đầy đủ? | PR approval và post-deploy verification |
| Có runbook cho mất kết nối và replay dữ liệu? | Restore drill, backlog/cutoff verification |
| Log, query history và artifacts không chứa dữ liệu nhạy cảm? | Access review, redaction, retention |

**Ghi nhớ:** Hạ tầng pipeline tin cậy cần thiết kế **đường mạng + danh tính workload + quyền thao tác + bảo vệ dữ liệu + kiểm chứng vận hành** như một thể thống nhất. Một cổng mở không thay thế database grants; một secret hợp lệ không thay thế TLS; một job chạy xong không thay thế kiểm tra chất lượng và commit. Hãy mô tả mỗi luồng thành một connectivity contract rõ owner, scope và bằng chứng; giới hạn đặc quyền, quan sát theo từng lớp, rồi thử phục hồi khi mạng hoặc nguồn dữ liệu gặp sự cố.

