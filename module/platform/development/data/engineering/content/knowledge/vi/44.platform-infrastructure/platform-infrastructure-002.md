# Đánh giá dịch vụ quản lý sẵn với công cụ tự vận hành

Một nhóm Data Engineering muốn triển khai nền tảng xử lý đơn hàng gồm ingestion, Spark, dbt, kho dữ liệu lakehouse, bộ điều phối và hệ thống quan sát. Nhóm có thể **thuê dịch vụ quản lý sẵn** để tập trung vào pipeline hoặc **tự vận hành** các công cụ trên máy ảo/Kubernetes để có quyền kiểm soát sâu. Lựa chọn nào tốt hơn?

Không thể trả lời bằng câu “managed luôn rẻ và dễ” hoặc “self-hosted luôn linh hoạt”. Một dịch vụ có giá xử lý cao hơn nhưng chỉ chạy theo lô có thể có tổng chi phí thấp; một cụm tự quản lý tối ưu tốt có thể thuận lợi cho tải ổn định quy mô lớn, nhưng đòi hỏi trực, nâng cấp, vá lỗ hổng và diễn tập phục hồi. Nghiêm trọng hơn, việc giao công tác quản trị hạ tầng cho nhà cung cấp **không chuyển giao trách nhiệm về tính đúng, riêng tư và độ tươi của dữ liệu**.

Bài thuộc chương **Hạ tầng nền tảng** trong module **DATA_ENGINEERING**: thiết kế kho dữ liệu/lakehouse, luồng batch hoặc thời gian thực, orchestration, data quality, lineage và vận hành bằng dbt, Spark cùng DataOps. Chúng ta xây một phương pháp đánh giá có thể kiểm chứng bằng **workload, SLO, rủi ro, TCO, kiểm thử và kế hoạch chuyển đổi**, thay vì chọn công cụ theo mức độ phổ biến.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **SaaS**, dịch vụ dữ liệu được quản lý, hạ tầng được quản lý, công cụ **self-managed/self-hosted** và **mô hình lai** theo đúng ranh giới trách nhiệm.
2. Xác định **control plane**, **data plane**, vị trí dữ liệu, metadata, backup và những phần doanh nghiệp vẫn phải vận hành.
3. Lập ma trận so sánh Spark, orchestration, dbt, streaming, catalog và warehouse theo workload thực.
4. Đánh giá bảo mật, compliance, dữ liệu nhạy cảm, IAM, SLA/SLO, RTO/RPO và rủi ro nhà cung cấp.
5. Tính **Total Cost of Ownership (TCO)** có kể nhân công, hạ tầng, giám sát, egress, vận hành sự cố và khả năng khôi phục.
6. Thiết kế **proof of concept (PoC)** với tiêu chí đạt/trượt, kiểm thử tải, kiểm thử lỗi và kiểm tra khả năng rời nhà cung cấp.
7. Đề xuất lựa chọn có điều kiện, chuẩn bị **runbook triển khai, theo dõi và exit plan**.

## 2. Định nghĩa đúng các mô hình triển khai

| Mô hình | Bên cung cấp thường đảm nhiệm | Nhóm Data Engineering vẫn đảm nhiệm |
| --- | --- | --- |
| **SaaS** | Vận hành ứng dụng/dịch vụ, hạ tầng nền, phần lớn cập nhật phần mềm | Cấu hình nghiệp vụ, người dùng/quyền, dữ liệu, kiểm thử và tích hợp |
| **Managed data service** | Một hoặc nhiều thành phần compute/storage/broker/warehouse và quản trị hệ thống theo phạm vi hợp đồng | Pipeline, schema, chất lượng, phân quyền dữ liệu, chi phí, SLO sản phẩm |
| **Managed infrastructure** | Nền tảng VM/container, một số phần của Kubernetes hoặc networking | Công cụ dữ liệu, plugin, upgrade tương thích, dữ liệu, jobs và giám sát ứng dụng |
| **Self-managed/self-hosted** | Doanh nghiệp chủ động cài đặt, cấu hình, bảo trì và xử lý sự cố công cụ | Toàn bộ stack vận hành thuộc phạm vi doanh nghiệp; nhà cung cấp hạ tầng vẫn có trách nhiệm riêng |
| **Hybrid** | Nhiều bên chia các tầng theo ranh giới đã định | Đảm bảo tích hợp, truy vết, độ tin cậy xuyên các dịch vụ và quy trình xử lý sự cố |

Một công cụ **mã nguồn mở** không đồng nghĩa bắt buộc **tự vận hành**: có thể có nhà cung cấp host và quản lý công cụ mở. Ngược lại, việc sử dụng dịch vụ cloud không tự động biến mọi thành phần thành managed: tự cài Airflow trên VM cloud vẫn là tự vận hành Airflow.

Mức managed thay đổi theo sản phẩm, edition, khu vực, cấu hình mạng và hợp đồng. Phải đọc **phạm vi trách nhiệm và giới hạn cụ thể của lựa chọn đang xem xét**, không suy luận chỉ từ chữ “managed”.

### 2.1. Control plane và data plane

- **Control plane:** API cấu hình, scheduler, policy, catalog, metadata, giao diện quản trị, quản lý phiên bản và điều phối.
- **Data plane:** nơi dữ liệu thực được đọc/ghi và nơi code xử lý chạy; gồm worker, cluster, warehouse, broker, kho lưu trữ và kết nối đến nguồn/đích.
- **Management/observability plane:** log, metric, audit, CI/CD, secret references và tín hiệu phục vụ vận hành; đôi khi nằm chung control plane hoặc được tách riêng.

Một dịch vụ có thể có **control plane đặt ở khu vực A** còn **compute hoặc dữ liệu nằm tại khu vực B**. Khi đánh giá data residency, đừng chỉ hỏi “bucket lưu ở đâu?”; còn phải hỏi **metadata, payload trong log/error sample, query history, telemetry, backup và gói hỗ trợ** được lưu/xử lý ở đâu.

~~~mermaid
flowchart LR
    A[Ứng dụng / CDC / SaaS nguồn] --> B[Ingestion / Streaming]
    B --> C[Object storage - bronze]
    C --> D[Spark transform - silver]
    D --> E[dbt / SQL - gold]
    E --> F[BI / ML / API]
    G[Control plane: scheduler / policy / metadata] -. điều phối .-> B
    G -. điều phối .-> D
    G -. điều phối .-> E
    H[Telemetry / lineage / audit] -. ghi nhận .-> B
    H -. ghi nhận .-> D
    H -. ghi nhận .-> E
~~~

Sơ đồ thể hiện **chức năng**, không ngụ ý bắt buộc tất cả thành phần cùng nhà cung cấp. Thực tế có thể dùng **managed ingestion + object storage do doanh nghiệp kiểm soát + Spark được quản lý + dbt tự chạy + catalog riêng**.

## 3. Nguyên tắc cốt lõi: trách nhiệm được chia sẻ, không biến mất

Một cách so sánh hữu ích là hỏi: **khi lỗi xảy ra, ai phát hiện, ai có quyền sửa và ai chịu trách nhiệm với consumer?**

| Trách nhiệm | Managed service thường xử lý | Tự vận hành thường xử lý | Data product owner phải kiểm soát |
| --- | --- | --- | --- |
| Phần cứng/host và hạ tầng nền | Theo phạm vi dịch vụ | Theo phạm vi IaaS/VM đã thuê | Khả năng đáp ứng SLO |
| Cài đặt, vá lỗi runtime, nâng cấp control plane | Có thể do provider quản lý | Nhóm vận hành quản lý | Kiểm tra tương thích ứng dụng |
| Scale năng lực dịch vụ | Một phần hoặc đa phần, có cấu hình giới hạn | Tự xây autoscaling và quota | Tài nguyên phù hợp deadline/cost |
| Mã Spark, SQL/dbt, DAG, schema | Thường không | Nhóm xây | **Luôn thuộc nhóm xây sản phẩm** |
| Data quality, lineage, freshness | Provider có thể cung cấp công cụ | Tự ghép công cụ | **Định nghĩa và quyết định publish** |
| IAM dữ liệu, quyền từng bảng/tenant | Có công cụ và ranh giới chia sẻ | Tự triển khai và quản trị | Chính sách truy cập đúng mục đích |
| Backup/recovery cơ sở hạ tầng | Theo SLA/feature được mua | Tự thiết kế và kiểm thử | **RPO/RTO ở cấp dữ liệu và consumer** |
| Hỗ trợ/incident hạ tầng | Provider theo gói hỗ trợ | On-call nội bộ | Điều phối thông báo, khắc phục dữ liệu sai |
| Tuân thủ, retention, xóa dữ liệu cá nhân | Provider hỗ trợ trong phạm vi hợp đồng | Tự chứng minh | Chịu trách nhiệm với dữ liệu thuộc quyền quản lý |

**Shared responsibility** không chỉ là mục trong hợp đồng: cần ghi thành **RACI** hoặc quy trình phối hợp. Ví dụ, dịch vụ streaming thông báo “cluster healthy”, nhưng producer đã đổi schema làm consumer ghi NULL. Nhà cung cấp có thể không có trách nhiệm xác nhận hợp đồng dữ liệu của bạn; nhóm Data Engineering phải xử lý contract, replay và tác động downstream.

### 3.1. RACI rút gọn cho một sự cố

| Công việc | Data Platform | Domain owner | Nhà cung cấp | Security/Compliance |
| --- | --- | --- | --- | --- |
| Phát hiện pipeline bị trễ | R | C | C nếu lỗi dịch vụ | I |
| Điều tra lỗi hạ tầng managed | C | I | R | I |
| Kiểm tra dữ liệu bị thiếu/trùng | R | A | C | C khi có dữ liệu nhạy cảm |
| Phê duyệt replay/backfill | R | A | C khi cần khôi phục dịch vụ | C |
| Sửa IAM/secret bị lộ | R | C | C theo phạm vi dịch vụ | A |
| Thông báo consumer đã nhận dữ liệu sai | R | A | I | C |

Trong bảng: **R = Responsible (thực hiện)**, **A = Accountable (chịu trách nhiệm quyết định)**, **C = Consulted**, **I = Informed**. Đây chỉ là **ví dụ tổ chức**; khi triển khai thật phải chỉ định đúng người/nhóm và quy trình escalation. Không mặc định nhà cung cấp là A về dữ liệu của doanh nghiệp.

## 4. Đặt điều kiện bắt buộc trước khi chấm điểm

Không nên dùng một bảng điểm để cho phép một lựa chọn **vi phạm điều kiện không thể thương lượng** được “bù” bằng giá rẻ hoặc UI đẹp.

### 4.1. Những điều kiện loại trừ (hard constraints)

1. **Vị trí và quyền xử lý dữ liệu:** residency, dữ liệu cá nhân/nhạy cảm, quyền truy cập nhân viên hỗ trợ, mã hóa và hợp đồng xử lý.
2. **Kết nối:** mạng riêng, kết nối nguồn on-premises, IP allowlist, DNS, outbound control, egress hoặc cross-region restriction.
3. **Runtime tương thích:** phiên bản Spark/Java/Python/Scala, dbt adapter, thư viện UDF, Kafka protocol, table format và khả năng custom plugin.
4. **SLO và tính liên tục:** p95 latency, freshness, throughput, availability, RPO/RTO, nhu cầu multi-region và khả năng replay.
5. **Quyền quan sát và audit:** log/metric đủ để điều tra, quyền truy xuất nhật ký, lineage, thời hạn lưu giữ và xuất bằng chứng.
6. **Giới hạn tổ chức:** ngân sách, kỹ năng on-call, quy trình mua sắm, yêu cầu kiểm toán và deadline dự án.

Ví dụ, một managed service không hỗ trợ **khu vực lưu dữ liệu được phép** cần được loại hoặc đổi kiến trúc xử lý; không nên cộng thêm điểm “tốt về trải nghiệm lập trình” để hợp thức hóa lựa chọn.

### 4.2. SLO của dữ liệu khác SLA của dịch vụ

**SLA của nhà cung cấp** thường cam kết một mức khả dụng hoặc cơ chế bồi hoàn cho **dịch vụ cụ thể**, với điều kiện và thời gian loại trừ. **SLO của data product** là điều bạn cam kết với consumer: ví dụ bảng **gold.sales_daily được kiểm chứng và phát hành trước 07:00**, không chỉ API warehouse trả lời.

| Metric | Phạm vi | Ai cần đo |
| --- | --- | --- |
| Service availability | Endpoint/control plane/compute theo cách provider định nghĩa | Provider và bên sử dụng để xác minh |
| Job completion p95 | Ingestion + queue + compute + validation + publish | Data Engineering |
| Data freshness | Event/partition được phục vụ trễ bao lâu so với nhu cầu | Data product owner |
| Data correctness | Có đủ khóa, đúng schema, tổng số và contract không | Data quality/owner |
| Incident response | Ai nhận cảnh báo, xử lý sau bao lâu | On-call nội bộ + provider theo ranh giới |
| Recovery RPO/RTO | Mất bao nhiêu dữ liệu và cần bao lâu phục hồi | Chủ sở hữu hệ thống và sản phẩm |

Một dịch vụ có **99,9% khả dụng** theo hợp đồng không có nghĩa pipeline có **99,9% lần phát hành dữ liệu đúng hạn và đúng chất lượng**. Nếu mô hình hóa 30 ngày là **720 giờ**, 99,9% availability tương đương **tối đa 0,1% × 720 giờ = 0,72 giờ = 43,2 phút thời gian không khả dụng** theo định nghĩa toán học; phép quy đổi này **không thay thế cách tính thực tế của SLA** (có loại trừ và cửa sổ riêng).

### 4.3. Độ tin cậy của chuỗi phụ thuộc

Data product có thể phụ thuộc **nguồn → broker → compute → warehouse → orchestrator**. Một bước có SLA tốt không bảo đảm cả chuỗi tốt. Nếu các thành phần **độc lập** về lỗi và đều phải hoạt động đồng thời thì, theo mô hình đơn giản:

\[
A_{\text{chuỗi}}=\prod_i A_i
\]

Trong thực tế, lỗi có thể **tương quan**, có retry/buffer/fallback và cửa sổ dữ liệu; không dùng công thức tích như cam kết thực tế. Thử nghiệm bằng **fault injection và incident history**, theo dõi mốc data product sẵn sàng, mới đánh giá end-to-end.

## 5. So sánh theo các workload Data Engineering

### 5.1. Batch Spark và lakehouse

| Tiêu chí | Spark managed/ephemeral | Spark tự vận hành trên VM/Kubernetes |
| --- | --- | --- |
| Khởi tạo và lifecycle | Provider hỗ trợ provisioning, kết thúc job/cluster theo khả năng sản phẩm | Tự xây image, runtime, scheduler, node pool, autoscaling |
| Tương thích runtime | Có giới hạn/phiên bản được hỗ trợ | Linh hoạt hơn nhưng phải tự kiểm thử và bảo trì |
| Lựa chọn storage/table format | Tùy connector và hệ sinh thái provider | Chủ động tích hợp, chịu trách nhiệm bảo đảm tương thích |
| Debug executor/driver | Một số cấp log/metric được provider cung cấp | Có thể truy sâu hơn nếu có năng lực vận hành |
| Scale theo batch | Có thể thuận lợi cho tải gián đoạn | Phải tự đảm bảo node đủ và thu hồi đúng lúc |
| Bảo mật | IAM, network, encryption theo cấu hình và trách nhiệm chia sẻ | Tự cấu hình rộng hơn, nhưng dễ sai và tốn công rà soát |
| Chi phí | Phí dịch vụ + compute + storage + network | VM/node + storage/network + vận hành/monitoring |

Điều phải kiểm tra bằng **PoC** là liệu một job Spark có **cùng logic, data interval và runtime tương thích** chạy đạt p95 deadline, sử dụng table format đã chọn và tạo kết quả đối soát được hay không. Không chỉ so thời gian khởi tạo cluster.

**Ví dụ ranh giới thực tế:** dùng managed Spark nhưng dữ liệu vẫn nằm ở object storage thuộc tài khoản doanh nghiệp. Cần kiểm tra service identity, đường mạng, quyền đọc/ghi, log payload, versioned table snapshot và khả năng xuất artifact để chạy ở nơi khác.

### 5.2. Điều phối: managed Airflow và Airflow tự vận hành

Với một dịch vụ điều phối được quản lý, provider có thể giảm công việc về control plane, scheduler, upgrade hoặc scale worker **theo phạm vi dịch vụ**. Nhóm vẫn phải quản lý:

- DAG code, plugins và các dependency tương thích với phiên bản Airflow.
- Secrets/connections, quyền gọi hệ thống bên ngoài.
- Data interval, retry, backfill/catchup, max active runs và idempotency.
- Cách job chạy ở bên ngoài orchestration (Spark/warehouse/containers).
- Cảnh báo về **kết quả dữ liệu**, không chỉ trạng thái task.

Với Airflow tự quản lý, cần thêm quản trị metadata database, broker/executor, worker lifecycle, HA scheduler/webserver, backup, plugin isolation, patch/security và upgrade/migration. Đừng coi việc có Helm chart hoặc Docker Compose là **đã giải xong vấn đề vận hành production**.

Một **DAG portable** không nhất thiết hoàn toàn portable: có thể phụ thuộc operator riêng của cloud, provider hook, connection schema, IAM và path dữ liệu. Khả năng rời nền tảng cần thử chạy thật một DAG đại diện ở môi trường khác.

### 5.3. dbt: dịch vụ quản lý so với dbt Core tự chạy

So sánh theo **chức năng được cung cấp trong gói dịch vụ cụ thể**, không mặc định mọi tính năng xuất hiện ở mọi edition:

| Nhu cầu | Dịch vụ quản lý dbt | dbt Core tự chạy |
| --- | --- | --- |
| Job scheduler/CI UI | Có thể tích hợp sẵn tùy gói | Tự tích hợp CI/CD, orchestrator và logging |
| Runtime và package | Có chính sách phiên bản, dependency được hỗ trợ | Nhóm kiểm soát image, dbt/adapter và package locks |
| Môi trường và secrets | Provider có cơ chế quản trị, vẫn cần cấp quyền đúng | Secret manager/IAM do nhóm tích hợp |
| Metadata/artefacts | Có thể cung cấp tập trung theo edition | Nhóm lưu manifest, run_results, test reports |
| Chi phí | Phí tính năng/dịch vụ cộng compute warehouse | Compute warehouse + CI/orchestrator + nhân công vận hành |
| Tính di động | Project SQL/macros có thể đem theo, nhưng workflow riêng cần thay | Chủ động hơn nhưng vẫn phụ thuộc adapter/SQL dialect |

dbt build thành công **không chứng minh** bảng gold đã đạt contract; cần tiếp tục source freshness, data tests, business reconciliation và publish gate, bất kể chọn managed hay self-operated.

### 5.4. Streaming/ingestion: broker managed và tự quản lý

Cần phân biệt **managed broker/streaming infrastructure** với **managed connectors/CDC**: broker hoạt động tốt không bảo đảm connector đọc đủ bảng hoặc phát đúng schema.

| Tiêu chí | Managed streaming | Broker/connector tự vận hành |
| --- | --- | --- |
| Partition/broker lifecycle | Một phần được provider quản lý | Nhóm chịu replication, capacity, patch, balancing |
| Retention/offset | Có policy và giới hạn nhà cung cấp | Linh hoạt hơn nhưng phải tự kiểm thử lưu trữ/khôi phục |
| Schema Registry/contract | Có thể tích hợp hoặc yêu cầu service riêng | Tự triển khai/backup registry nếu cần |
| Lag/throughput | Phụ thuộc quota, partition, network, cơ chế tính phí | Phụ thuộc cluster sizing, disk/network, on-call |
| Exactly-once | Chỉ có bảo đảm trong phạm vi giao thức/transaction cụ thể | Cũng không tự bảo đảm tính đúng end-to-end |
| Chi phí | Có thể tính throughput, partition, retention, egress | Compute/disk/network + công quản trị và dư địa HA |

Khi chuyển môi trường, phải kiểm tra **format event, schema ID, partition ordering, consumer offsets, idempotency và khả năng replay**. Thay broker mà không thiết kế lại checkpoint và tính nhất quán sink có thể gây trùng hoặc mất sự kiện.

### 5.5. Warehouse, catalog và table format

Một managed warehouse có thể đem lại autoscaling, caching, query engine và audit tích hợp. Một query engine tự vận hành như Trino/Spark SQL cho quyền kiểm soát sâu hơn, nhưng cần quản trị scheduler, connector, version, metadata services và tối ưu truy vấn.

**Dữ liệu nằm ở object storage không tự bảo đảm không có vendor lock-in**:

- Table format (ví dụ Iceberg/Delta/Hudi) phải được chọn cùng **tính năng và phiên bản mà nhiều engine thực sự đọc/ghi được**.
- Catalog, ACL/row policy, function, transaction và connector có thể gắn chặt với vendor.
- SQL dialect, stored procedures, UDF, optimization feature, streaming write semantics có thể không chuyển trực tiếp được.
- Phải đo **chi phí egress và thời gian di chuyển**, và thử đọc/ghi dữ liệu ở engine thứ hai.

## 6. Ma trận đánh đổi tổng quan

| Tiêu chí | Managed service thường có lợi thế | Self-managed thường có lợi thế | Điều cần đo |
| --- | --- | --- | --- |
| **Time-to-first-production** | Ít thao tác hạ tầng hơn | Nếu đã có platform team mạnh có thể triển khai nhanh | Từ PR tới data product đạt SLO |
| **Vận hành thường nhật** | Đỡ việc patch, upgrade, HA ở các lớp được quản lý | Chủ động thời điểm và công cụ nâng cấp | On-call hours và MTTR thực |
| **Kiểm soát cấu hình** | Giới hạn theo API và sản phẩm | Tùy chỉnh sâu hơn | Có đáp ứng plugin/runtime cần dùng? |
| **Data residency** | Có vùng/đảm bảo theo dịch vụ | Chủ động vị trí nhiều lớp hơn | Vị trí data/control/log/backup và hợp đồng |
| **Độ ổn định** | Có SLA/support và năng lực chuyên môn provider | Chủ động fault domain, vận hành theo nhu cầu | p95 SLO, RTO/RPO, failure drill |
| **Tải gián đoạn** | Có thể dễ cấp phát/tắt theo job | Có thể cần hạ tầng nền tối thiểu | Billable compute-hours, startup overhead |
| **Tải lớn ổn định** | Có scale và discount theo hợp đồng | Có thể tối ưu nguồn lực nếu đội vận hành đủ mạnh | TCO theo đường cong tải |
| **Khóa nhà cung cấp** | API, identity, metadata, billing riêng có thể tăng lock-in | Giữ được linh hoạt nhưng vẫn có dependency | Chi phí/thời gian exit được thử nghiệm |
| **Audit/security** | Có chứng nhận/công cụ hỗ trợ theo phạm vi | Kiểm soát sâu và linh hoạt trong hạ tầng | Bằng chứng policy thực thi, không chỉ brochure |
| **Chi phí con người** | Giảm một phần toil | Đòi năng lực trực, nâng cấp, khắc phục | Giờ người và rủi ro vận hành |

**Chú ý:** Đây là xu hướng để đặt câu hỏi, **không phải thứ hạng cố định**. Managed vẫn có thể cần SRE; tự vận hành vẫn có thể dùng Kubernetes hoặc IaC và tự động hóa để giảm toil.

## 7. Bảo mật, quyền riêng tư và kiểm soát dữ liệu

Đánh giá security nên theo đường dữ liệu thực tế, không chỉ yêu cầu “service có mã hóa”.

### 7.1. Checklist bắt buộc

1. **IAM least privilege:** service account nào đọc bronze, ghi silver/gold và truy cập secret?
2. **Network boundary:** private connectivity, egress policy, endpoint, địa chỉ IP và đường từ provider tới nguồn nội bộ.
3. **Encryption/key custody:** dữ liệu at-rest/in-transit; ai giữ/quản lý khóa, luân chuyển và thu hồi ra sao?
4. **PII classification:** dữ liệu cá nhân được phép xuất khỏi vùng nào; masking/tokenization và row-level security ở đâu?
5. **Audit evidence:** ai sửa job/config, ai truy vấn dữ liệu, ai tải dữ liệu về, log giữ bao lâu?
6. **Backups/retention:** backup metadata, object storage, table snapshots, checkpoint, registry; xóa dữ liệu đúng hạn.
7. **Supply chain:** image, dependencies, plugin, UDF, artifact digest, vulnerability response.
8. **Incident handling:** trách nhiệm phát hiện, phạm vi truy cập hỗ trợ, thời gian thông báo và phối hợp.
9. **Data deletion:** yêu cầu xóa phải được áp dụng đến materialized views, cache, feature store, snapshot và bản sao hợp lệ theo policy.

Một chứng nhận hoặc cam kết của nhà cung cấp **chỉ hỗ trợ đánh giá**; không tự chứng minh cấu hình tenant đã đúng. Với self-managed, doanh nghiệp có thể kiểm soát chi tiết nhưng cũng phải tự chứng minh patches, backups, logging và thực thi policy.

### 7.2. Đánh giá log và metadata có thể nhạy cảm

Query text có thể chứa thông tin định danh; error stack trace có thể đưa payload mẫu; data catalog có thể tiết lộ tên bảng bí mật. Nếu control plane hoặc telemetry được provider xử lý ngoài vùng dữ liệu chính, phải xem đó là **luồng dữ liệu riêng trong threat model**.

Không chuyển raw PII vào công cụ kiểm thử PoC không được phê duyệt. Có thể dùng dữ liệu tổng hợp và schema tương đương; các bài kiểm tra quyền, masking và logging nên chạy trong môi trường được quản trị.

## 8. Độ tin cậy, backup và khả năng phục hồi

**High availability** khác **disaster recovery**, và cả hai khác **sửa dữ liệu sai**.

- **HA:** một node/worker hỏng nhưng dịch vụ tiếp tục phục vụ.
- **RPO (Recovery Point Objective):** lượng mất mát dữ liệu tối đa chấp nhận được, thường biểu diễn theo khoảng thời gian.
- **RTO (Recovery Time Objective):** thời gian tối đa dự kiến/cho phép để khôi phục dịch vụ chức năng quan trọng.
- **Data correction:** khôi phục tính đúng cho dữ liệu đã bị xử lý sai, có thể cần replay/backfill và thông báo consumer.

Managed service có thể backup metadata database nhưng **không mặc nhiên backup được mọi bảng, file export hoặc checkpoint mà bạn sở hữu**. Self-managed có thể có snapshots nhưng vẫn phải **thử restore**; backup chưa được kiểm tra chỉ là khả năng, không phải bằng chứng đáp ứng RTO.

### 8.1. Ví dụ tiêu chí khôi phục

Giả sử data product yêu cầu:

- **RPO ≤ 15 phút** cho dữ liệu ingestion sau khi nguồn đã xác nhận.
- **RTO ≤ 2 giờ** khi mất cụm xử lý ở khu vực chính.
- Bảng gold chỉ được publish khi **quality gate** đạt và không phục hồi bản ghi đã bị xóa theo chính sách.

Với **cả managed và self-managed**, bài diễn tập phải chứng minh từ dữ liệu nguồn/backup đã giữ:

1. Có thể xác định **offset/snapshot cuối cùng đúng**.
2. Có thể khởi động môi trường phục hồi đúng cấu hình và quyền.
3. Có thể replay/backfill một cách **idempotent** tới đúng trạng thái.
4. Có thể đo **mất mát và thời gian khôi phục thực**, bao gồm validation.
5. Có thể chuyển consumer sang đầu ra được kiểm chứng mà không phát bản ghi sai/trùng.

Provider SLA về endpoint không phải cam kết rằng một lệnh replay của khách hàng sẽ hoàn tất trong 2 giờ. Cần kiểm tra capacity cho backfill, retention sự kiện, quota, chi phí egress và thời gian phục hồi thực.

### 8.2. Runbook ứng phó đa bên

~~~text
Incident phát hiện
  → xác định thành phần: producer / network / provider / pipeline / data
  → cô lập blast radius và bảo toàn evidence
  → liên hệ provider nếu lỗi thuộc phạm vi managed
  → kiểm tra dữ liệu ảnh hưởng bằng lineage và snapshots
  → restore hoặc replay/backfill theo quyền được duyệt
  → data quality gate + consumer validation
  → thông báo và đóng incident với postmortem
~~~

Khi provider có status page “healthy” nhưng dữ liệu vẫn thiếu, nhóm không được dừng điều tra. Trạng thái dịch vụ và chất lượng dữ liệu là hai loại bằng chứng khác nhau.

## 9. FinOps: đánh giá tổng chi phí sở hữu (TCO)

**TCO** phải đo cùng một workload, yêu cầu dữ liệu và mức dịch vụ. So phí managed trên một số giờ job với tiền thuê VM tự quản lý nhưng **bỏ qua nhân công trực, retry và backup** sẽ thiên lệch.

### 9.1. Các cấu phần chi phí

| Thành phần | Managed | Self-managed |
| --- | --- | --- |
| Compute | Job vCPU-hour, warehouse credits hoặc capacity theo hợp đồng | VM/node/container, dự phòng HA và headroom |
| Storage | Bảng, object, log, backup, snapshots | Tương tự, cộng phần lưu cho hệ thống quản trị |
| Network | Egress, private link, cross-region | Egress, load balancer, ingress/cross-zone |
| Dịch vụ quản lý | Phí license/tier/support/orchestration theo nhà cung cấp | Công cụ mở có thể không thu license, nhưng có hạ tầng/monitoring |
| Nhân công | Tích hợp, policy, on-call, data quality, vendor management | Thêm setup, patch, upgrades, backup, HA, scaling |
| Reliability | Retry, downtime, recovery, chi phí vendor escalation | Retry, incident và thời gian sửa hệ thống |
| Migration/exit | Di chuyển dữ liệu/SQL/API, egress và đào tạo | Cũng có migration/upgrade, vận hành nền |

Một mô hình cơ bản:

\[
\operatorname{TCO}
= C_{\text{compute}}+C_{\text{storage}}+C_{\text{network}}
+C_{\text{platform}}+C_{\text{people}}+C_{\text{recovery}}
+C_{\text{migration amortized}}
\]

Trong đó **C_recovery** nên thể hiện các khoản có thể ước lượng đáng tin như lưu backup, kiểm thử phục hồi và xử lý sự cố; chi phí thiệt hại kinh doanh do gián đoạn có thể báo riêng thành **risk exposure**, tránh cộng một dự báo rất không chắc chắn vào hóa đơn như chi phí chắc chắn.

### 9.2. Một ví dụ định lượng 30 ngày

Tất cả mức giá sau **chỉ là giả định học tập bằng USD**, không phải bảng giá của bất kỳ nhà cung cấp nào.

**Workload:** 90 lượt chạy/tháng; mỗi lượt xử lý **45 phút với 8 vCPU** khi active. Tải chủ yếu theo đợt, pipeline có SLA đã kiểm thử; số vCPU là yêu cầu của job, không tự động tương đương một VM toàn thời gian.

| Chi phí trong 30 ngày | Managed job compute | Self-managed cluster |
| --- | ---: | ---: |
| Compute | \(90\times0{,}75\times8\times0{,}18=\$97{,}20\) | \(3\times720\times\$0{,}12=\$259{,}20\) |
| Orchestration/platform | \$150,00 | VM scheduler \(720\times\$0{,}05=\$36{,}00\) |
| Storage | \$80,00 | \$80,00 |
| Network | \$20,00 | \$20,00 |
| Monitoring bổ sung | Đã tính trong phí giả định ở trên | \$50,00 |
| Nhân công | \(5h\times\$35=\$175{,}00\) | \(20h\times\$35=\$700{,}00\) |
| **Tổng mô hình** | **\$522,20** | **\$1.145,20** |

Giả định self-managed giữ **ba node tính phí 24/7** để đáp ứng mức HA/khởi tạo của kiến trúc đang xét; đây không phải quy tắc bắt buộc cho mọi cluster tự vận hành. Giá **\$0,12/node-giờ** và **\$0,18/vCPU-giờ** là hai giả định độc lập. Để so kết luận thực, PoC phải xác nhận **cả hai phương án đáp ứng cùng throughput, độ trễ, bộ nhớ và độ tin cậy**, không chỉ nhìn số vCPU danh nghĩa.

Theo mô hình, managed thấp hơn self-managed:

\[
1145{,}20-522{,}20=623{,}00\ \text{USD/tháng}
\]

\[
\frac{623{,}00}{1145{,}20}\times100\%\approx54{,}40\%
\]

**Đây là kết quả của giả định**, không phải kết luận managed luôn rẻ hơn. Phần lớn khác biệt đến từ **số giờ compute nhàn rỗi** và **giờ vận hành**, nên cần đo thật hai yếu tố ấy.

### 9.3. Điểm hòa vốn và độ nhạy

Giữ các khoản cố định của ví dụ managed ngoài compute là **\$425/tháng** (150 + 80 + 20 + 175). Mỗi giờ chạy với 8 vCPU có giá giả định:

\[
8\times \$0{,}18=\$1{,}44/\text{giờ xử lý}
\]

Gọi \(H\) là **tổng số giờ job dùng 8 vCPU** trong tháng:

\[
C_{\text{managed}}(H)=425+1{,}44H
\]

Nếu **self-managed vẫn có tổng \$1.145,20** và vẫn đáp ứng được workload, điểm hòa vốn đơn giản:

\[
H=\frac{1145{,}20-425}{1{,}44}\approx500{,}14\text{ giờ/tháng}
\]

Khi \(H\) tăng, mức giá xử lý managed trong mô hình này tăng tuyến tính; self-managed có thể rẻ hơn **nếu** cluster hiện có đủ capacity, SLA vẫn đạt và chi phí nhân công/điện/VM không đổi. Nhưng với nhiều job đồng thời, tăng nhu cầu có thể yêu cầu **nhiều node hơn** và làm chi phí self-managed tăng theo bậc; điểm hòa vốn phải tính lại.

Nếu managed chạy **8 vCPU liên tục 720 giờ/tháng**, chi phí mô hình là \(425+720\times1{,}44=\$1.461{,}80\), cao hơn self-managed giả định \$316,60. Tình huống này cho thấy phải kiểm tra **đường cong tải**, không chỉ một ngày.

### 9.4. Chi phí trên kết quả có chất lượng

Một phương án có chi phí 500 USD nhưng để mất 2% event hợp lệ không thể được coi là tối ưu so với phương án 600 USD nhưng bảo đảm hợp đồng dữ liệu. Có thể dùng:

\[
\operatorname{CostPerSuccessfulRun}
=\frac{\text{Tổng chi phí được phân bổ trong kỳ}}
{\text{Số run đạt toàn bộ quality/SLO gate}}
\]

Với ví dụ, nếu toàn bộ 90 lượt chạy đều đạt, managed có **\$522,20/90 ≈ \$5,80/run đạt**; self-managed **\$1.145,20/90 ≈ \$12,72/run đạt**. Nếu có lỗi hoặc chi phí replay/backfill, phải tính lại cả **mẫu số và chi phí bổ sung**.

## 10. Quyết định dựa trên ma trận điểm, không theo cảm tính

Trước khi chấm điểm, loại những phương án **không đáp ứng hard constraints**. Sau đó dùng tiêu chí có trọng số phù hợp tổ chức, và ghi rõ ai phê duyệt trọng số.

Ví dụ bảng điểm **minh họa, không phải khảo sát nhà cung cấp**:

| Tiêu chí | Trọng số | Managed (1–5) | Self-managed (1–5) |
| --- | ---: | ---: | ---: |
| Tốc độ triển khai và ít toil | 20% | 5 | 2 |
| Đáp ứng SLO/khôi phục qua PoC | 25% | 4 | 4 |
| TCO workload theo đợt | 25% | 5 | 2 |
| Tùy biến và kiểm soát sâu | 15% | 3 | 5 |
| Khả năng thoát nhà cung cấp | 15% | 3 | 4 |
| **Tổng điểm có trọng số** | **100%** | **4,15/5** | **3,25/5** |

Cách tính managed:

\[
0{,}20\times5+0{,}25\times4+0{,}25\times5
+0{,}15\times3+0{,}15\times3=4{,}15
\]

Điểm self-managed:

\[
0{,}20\times2+0{,}25\times4+0{,}25\times2
+0{,}15\times5+0{,}15\times4=3{,}25
\]

**Lưu ý:** các điểm 1–5 trong bảng là **giả định của một ca học**, không phải đánh giá thực tế. Nếu thay workload bằng streaming 24/7, hoặc tổ chức có nền tảng Kubernetes rất trưởng thành, điểm TCO và toil có thể đổi. Điểm tổng chỉ giúp minh bạch đánh đổi, không chứng minh tính đúng của các giả định.

### 10.1. Phân tích độ nhạy

Không dừng ở một bảng điểm đẹp. Thử các giả định:

- Tải tăng gấp ba hoặc gần như liên tục.
- Managed fee tăng 20% hoặc egress tăng.
- Đội vận hành self-managed đã có người trực và chi phí biên thấp.
- SLA đòi RPO/RTO nghiêm ngặt hơn; một phương án cần DR ở vùng khác.
- Nhà cung cấp ngừng hỗ trợ runtime/plugin bắt buộc.
- Data residency hoặc audit requirement thay đổi.

Nếu quyết định đảo chiều chỉ vì thay một giả định nhỏ, cần thêm phép đo/đàm phán hợp đồng trước khi cam kết dài hạn.

## 11. Proof of Concept: kiểm tra cả tính đúng lẫn vận hành

Một PoC hữu ích phải đủ giống production để phơi bày rủi ro, nhưng **không sử dụng dữ liệu thật nhạy cảm ngoài phạm vi cho phép**.

### 11.1. Workload đại diện

Đề xuất ít nhất ba ca:

1. **Batch**: ingest → bronze → Spark transform → dbt → gold; có full/incremental run, partition lớn, data quality và deadline.
2. **Streaming**: event source → broker → stream processor → silver; kiểm tra burst, backlog, retry, schema evolution và late events.
3. **Recovery**: gián đoạn worker/cluster, khởi động lại, đọc từ checkpoint/offset, replay/backfill và reconcile dữ liệu downstream.

Nên chạy **cùng logic, cùng input snapshot/event sequence và cùng output contract** ở hai phương án. Phép so sánh về tốc độ và chi phí sẽ vô nghĩa nếu một bên bỏ validation hoặc dùng thuật toán khác.

### 11.2. Điều cần đo trong PoC

| Nhóm | Metric / bài kiểm tra | Tiêu chí định trước |
| --- | --- | --- |
| **Tính đúng** | Tập khóa, duplicate, tổng theo currency, schema contract | Không thiếu/trùng ngoài quy tắc được duyệt |
| **Hiệu năng** | End-to-end p50/p95, throughput, queue, startup | Đạt deadline và latency SLO |
| **Độ tin cậy** | Retry, failover, recovery, replay, fault drill | Đạt mục tiêu RPO/RTO khi thử |
| **Bảo mật** | IAM least privilege, audit, encryption, network, log payload | Không vi phạm điều kiện bắt buộc |
| **Khả năng vận hành** | MTTR, số bước runbook, thời gian nâng cấp | Trong năng lực on-call |
| **Chi phí** | Billable compute, platform fee, storage, network, vận hành | TCO trong các kịch bản tải |
| **Tính di động** | Build artifact, export data, chạy một job trên nền khác | Phần cần chuyển được đo và lập kế hoạch |

### 11.3. Negative tests quan trọng

Không chỉ chạy happy path:

- Nguồn bị chậm hai giờ; liệu orchestrator chờ readiness hay xuất bảng thiếu?
- Một sự kiện được giao lặp; MERGE/consumer có giữ idempotency không?
- Có bản ghi đến muộn sau watermark; contract và backfill xử lý ra sao?
- Schema đổi type hoặc xóa khóa; pipeline có chặn và cảnh báo đúng owner?
- Quota hoặc cluster node bị hết; autoscaler xử lý backlog và SLO như thế nào?
- Khóa/secret hết hạn; log có tiết lộ thông tin nhạy cảm?
- Control plane managed gián đoạn; data plane đang chạy có tiếp tục không và khôi phục job thế nào?
- Tự vận hành mất metadata database; có bản backup và cách restore có thể diễn tập không?

PoC phải tạo **bằng chứng lưu được**: run ID, input snapshot, output checksum/quality result, artifact/config revision, thời gian đo và chi phí tương ứng.

### 11.4. Định nghĩa PASS/FAIL trước khi thử

Một test plan minh họa:

~~~yaml
poc:
  id: DATA-PLATFORM-EVAL-01
  workload_ref: orders_batch_stream_recovery_v1
  data_source: approved_synthetic_dataset
  same_inputs_and_contracts_required: true
  acceptance:
    batch_publish_by_local: "07:00"
    streaming_freshness_p95_minutes_max: 5
    unique_business_keys_required: true
    failed_schema_change_must_block_publish: true
    rpo_minutes_max: 15
    rto_hours_max: 2
    audit_and_secret_checks_must_pass: true
  evidence:
    require_run_id: true
    require_input_snapshot_ref: true
    require_artifact_and_config_version: true
    require_cost_report: true
    require_reconciliation_report: true
~~~

Đây là **pseudo-YAML mô tả tiêu chí**, không phải cấu hình của một sản phẩm cụ thể. Ngưỡng trong ví dụ cần được owner phê duyệt; không phải chuẩn chung cho mọi data product.

## 12. Khóa nhà cung cấp và kế hoạch chuyển đổi

**Vendor lock-in** không chỉ là dữ liệu có thể xuất ra file hay không. Các lớp phụ thuộc:

| Lớp | Dạng phụ thuộc | Cách giảm rủi ro |
| --- | --- | --- |
| **Dữ liệu** | Định dạng proprietary, export quota, egress | Open formats phù hợp, kiểm thử export/import |
| **Metadata/catalog** | ACL, lineage, schema registry, table location | Contract và metadata có thể xuất/đối chiếu |
| **Compute/API** | Operator, job API, UDF, stored procedure | Tách business logic và adapter, version artifact |
| **Orchestration** | Workflow và event trigger riêng nhà cung cấp | Dùng interface trung gian khi lợi ích xứng đáng |
| **Identity/security** | IAM role, secret references, policy syntax | IaC, policy mapping, migration checklist |
| **Observability** | Log/metrics không xuất được, telemetry schema riêng | Chuẩn hóa event/trace, lưu evidence thuộc quyền quản lý |
| **Vận hành và kỹ năng** | Runbook, dashboard, chuyên môn chỉ có ở một vendor | Đào tạo, diễn tập chuyển đổi, ownership rõ |
| **Hợp đồng và giá** | Egress, phí export, discount, renewal | Theo dõi exit cost và ngày gia hạn |

Không tối đa hóa “portable” bằng mọi giá: đôi khi dùng tính năng riêng của provider tạo giá trị lớn hơn chi phí chuyển đổi. Quyết định tốt là **biết rõ cái gì bị khóa, mức độ và kế hoạch ra khỏi** chứ không mặc định tránh mọi tính năng cloud.

### 12.1. Exit plan tối thiểu

1. **Inventory:** danh sách tài sản, schema, data contract, artifact, DAG, IAM, secret references, quota và dependency.
2. **Data export:** cách xuất snapshot, table history cần giữ, checksum, metadata, tombstone và dữ liệu nhạy cảm.
3. **Compute portability:** một Spark/dbt job có thể chạy trên runtime mới và cho output tương đương đến đâu?
4. **Cutover:** chạy song song, so theo key/snapshot, shadow read, chuyển traffic theo từng wave.
5. **Rollback:** giữ bản nguồn trong thời gian được phê duyệt và xử lý ghi kép/trạng thái chuyển tiếp.
6. **Consumer impact:** dashboard, BI, ML, export, URL và quyền truy cập phải được xác minh.
7. **Offboarding:** thu hồi quyền, xử lý key, chứng minh xóa dữ liệu và đóng hợp đồng.

Đặt câu hỏi trong PoC: **Nếu phải chuyển đi trong 90 ngày, kế hoạch nào khả thi và phần nào chưa thử?** Không hứa “exit trong 90 ngày” nếu chưa có chứng cứ và năng lực thực thi.

## 13. Kiến trúc lai: chọn ranh giới theo trách nhiệm

Không bắt buộc toàn bộ nền tảng là managed hoặc self-managed. Các cấu trúc thường hợp lý:

### 13.1. Managed compute, storage do doanh nghiệp quản trị

~~~text
Ingestion → Object storage (bronze, snapshots)
          → Managed Spark jobs (silver)
          → dbt trên runtime đã kiểm soát (gold)
          → Warehouse/serving cho consumer
          ↘ Audit, lineage, observability dùng chung
~~~

Điểm kiểm soát: quyền data plane, vị trí object storage, metadata/catalog compatibility, cost egress, quyền truy cập provider và tính nhất quán data contract.

### 13.2. Managed control plane, self-managed specialized compute

Ví dụ orchestration managed gọi job Spark trên Kubernetes do đội platform quản trị. Có thể giảm công vận hành scheduler trong khi giữ các thư viện runtime đặc thù. Tuy nhiên **hai lớp chịu trách nhiệm khác nhau**, cần định rõ khi task không chạy:

- Orchestrator có phát yêu cầu đúng không?
- Kubernetes/node/registry có chấp nhận job?
- Job đã đọc đúng input snapshot và ghi output?
- Cảnh báo thuộc control plane, data plane hay chất lượng dữ liệu?

### 13.3. Streaming liên tục, batch xử lý theo lịch

Đường ingestion thời gian thực có thể phải chạy 24/7, trong khi Spark batch, dbt build và warehouse báo cáo có thể auto-suspend. Thiết kế hybrid cho phép **giữ năng lực cần thiết** thay vì giữ mọi compute luôn bật.

**Lựa chọn thành phần nên bám theo SLO của từng data product**, không dựa vào mục tiêu “100% managed” hay “100% open-source”.

## 14. Thực hiện chuyển đổi có kiểm soát

Một migration của data platform là **migration dữ liệu và quy trình vận hành**, không chỉ đổi endpoint.

### 14.1. Chuẩn bị

- Chốt **source of truth**, schema/contract version, input snapshot và mốc dữ liệu.
- Ghim **Git commit, artifact digest, dbt/Spark runtime và dependency**.
- Kiểm tra quyền đọc/ghi, network, secret references và key custody.
- Lập bản đồ **lineage**, owner, downstream data product và lịch cutover.
- Có giới hạn **chi phí chạy song song**, window deadline và phương án quay lui.

### 14.2. Chạy song song và đối soát

1. Tạo **candidate pipeline** trên nền mới, không ghi đè bảng production.
2. Cùng đọc input snapshot/offset có thể đối soát; tránh mỗi bên tự lấy “latest”.
3. So schema, distinct keys, checksum/value diffs, tổng theo currency, phân bố, freshness và p95.
4. Chạy retry, late events, backfill, replay và phục hồi một lỗi chủ động.
5. Chuyển một nhóm consumer thử nghiệm hoặc chỉ shadow read, đo chất lượng.
6. Khi tất cả gate đạt, phê duyệt chuyển đầu ra/consumer theo wave.
7. Theo dõi hậu cutover; chỉ gỡ nền cũ sau khi qua thời gian rollback được duyệt.

**Không tự động double-write** vào cùng bảng/cùng consumer nếu chưa có cơ chế giao dịch, idempotency và ownership. Trong nhiều ca, nên ghi ra namespace/snapshot candidate rồi promote sau validation.

### 14.3. Đóng migration đúng nghĩa

Xác nhận không còn job ẩn chạy ở nền cũ, đã chuyển monitoring/on-call/alert, backup và runbook mới đã kiểm thử, consumer không dùng endpoint cũ, quyền và dữ liệu trên nền cũ được xử lý theo retention/compliance. Không coi “DAG thành công trên hệ mới” là **toàn bộ migration hoàn tất**.

## 15. Bài thực hành: lựa chọn nền tảng cho pipeline đơn hàng

### 15.1. Bối cảnh giả định

Một nhóm phục vụ báo cáo đơn hàng có:

- **90 batch run/tháng**, mỗi run cần **8 vCPU trong 45 phút**, kết quả phải có đúng đủ dữ liệu.
- **Data product gold** phải publish trước **07:00** giờ địa phương; streaming ingestion là một đường riêng cần đo freshness.
- Nhóm có dữ liệu trong object storage do doanh nghiệp quản lý và yêu cầu network/IAM kiểm soát. Chưa có bằng chứng bất kỳ phương án nào đáp ứng điều kiện bảo mật/SLO, nên phải kiểm tra PoC.
- Hai phương án: **M** là managed compute+orchestration; **S** là self-managed Spark ba node hoạt động liên tục và scheduler VM riêng.
- **Kỳ tính 30 ngày = 720 giờ**, **1 run = 0,75 giờ**; các mức giá chỉ là giả định, không phải bảng giá thực.

Chi phí:

| Khoản | M | S |
| --- | ---: | ---: |
| Compute | \$0,18 mỗi vCPU-giờ trong lúc job chạy | 3 node × \$0,12/node-giờ × 720h |
| Orchestration | \$150/tháng | Scheduler VM \$0,05/giờ × 720h |
| Storage | \$80 | \$80 |
| Network | \$20 | \$20 |
| Monitoring bổ sung | Đã gộp trong giá dịch vụ giả định | \$50 |
| Công vận hành | 5 giờ × \$35 | 20 giờ × \$35 |

Điều kiện bắt buộc do nhóm xác định: **không xử lý raw PII ở vùng không được duyệt, kiểm tra audit và IAM thành công, RPO ≤ 15 phút, RTO ≤ 2 giờ, data quality PASS và đúng deadline**.

### 15.2. Nhiệm vụ

1. Tính **compute-hours** cho M theo vCPU-giờ và **node-hours** cho S; giải thích vì sao hai đơn vị không thể so bằng số trực tiếp.
2. Tính **TCO mô phỏng 30 ngày** của M và S; mức chênh là bao nhiêu USD, tương đương bao nhiêu phần trăm chi phí của S?
3. Nếu M chuyển sang chạy **8 vCPU liên tục 24 giờ/ngày trong 30 ngày**, còn những chi phí cố định khác không đổi, TCO M mới là bao nhiêu? Kết luận gì về lựa chọn theo tải?
4. Tìm **điểm hòa vốn số giờ chạy 8 vCPU** khi giữ mọi giả định khác, và nêu ít nhất hai điều kiện làm phép tính hòa vốn không còn đúng.
5. So sánh **SLA 99,9% của một endpoint** với yêu cầu bảng gold đúng giờ; 99,9% của 720 giờ quy đổi thành bao nhiêu phút không khả dụng theo lý thuyết?
6. Nêu **năm bài kiểm tra PoC** bắt buộc trước khi chọn M hoặc S, trong đó phải có fault/recovery, bảo mật và đối soát dữ liệu.
7. Giả sử M rẻ hơn nhưng **không hỗ trợ data residency bắt buộc**, còn S đáp ứng. Có thể dùng bảng điểm trọng số để vẫn chọn M không? Cần làm gì?
8. Giả sử S có quyền tùy biến sâu và M có lợi thế vận hành. Đề xuất một kiến trúc **hybrid** phù hợp nếu có Spark UDF đặc thù tự quản lý và nhu cầu orchestration được quản lý. Nêu điểm cần chịu trách nhiệm rõ.

### 15.3. Gợi ý tự đối chiếu

**Câu 1.** M dùng \(90\times0{,}75\times8=\) **540 vCPU-giờ** cho batch jobs. S dùng \(3\times720=\) **2.160 node-giờ**. Một node có bao nhiêu vCPU/memory và mức hiệu suất thực không được đồng nhất với vCPU-giờ; cần kiểm thử workload để xác minh năng lực tương đương.

**Câu 2.**

- M compute \(540\times\$0{,}18=\$97{,}20\). TCO \(97{,}20+150+80+20+175=\) **\$522,20**.
- S compute \(2.160\times\$0{,}12=\$259{,}20\); scheduler \(720\times\$0{,}05=\$36\). TCO \(259{,}20+36+80+20+50+700=\) **\$1.145,20**.
- Chênh lệch **\$623,00**, bằng khoảng **54,40%** TCO S trong mô hình.

**Câu 3.** M compute \(8\times720\times0{,}18=\$1.036{,}80\); tổng \(1.036{,}80+425=\) **\$1.461,80**. Lựa chọn tối ưu thay đổi theo **thời gian chạy và cách tính phí**. Chưa thể kết luận S tốt hơn ngoài thực tế nếu chưa chứng minh cluster S xử lý được tải liên tục và còn giữ SLA/cost như giả định.

**Câu 4.** \(425+1{,}44H=1.145{,}20\) nên **H≈500,14 giờ/tháng**. Công thức mất hiệu lực nếu S phải tăng số node hoặc giờ người, M có chiết khấu/tier mới, số vCPU thay đổi, job phải retry nhiều hơn hoặc quality/SLO không tương đương.

**Câu 5.** 99,9% × 720h nghĩa là phần không khả dụng toán học \(0,1\%\times720=0,72h=\) **43,2 phút**. Nhưng SLA này không chứng minh bảng gold hoàn tất trước 07:00 hay đủ dữ liệu; phải giám sát **end-to-end freshness, data quality và deadline**.

**Câu 6.** Ví dụ: kiểm tra output row IDs + tổng tiền theo currency bằng cùng snapshot; đo p95 ingestion-to-gold; giả lập node/control-plane outage và đo RPO/RTO; kiểm tra IAM least privilege/PII log; thử schema breaking/late event cùng replay idempotent; đo billable cost/egress; thử chạy lại một Spark job ở runtime khác để đánh giá portability.

**Câu 7.** **Không.** Hard constraint data residency phải đạt trước khi chấm điểm. Cần đổi region/service/kiến trúc, tìm phương án thay thế hoặc trình owner quyết định dựa trên chính sách; **không hợp thức hóa vi phạm bằng lợi thế chi phí**.

**Câu 8.** Dùng **managed orchestration control plane** điều phối **Spark self-managed** trong network phù hợp, cùng object storage/catalog và observability quản trị. Phải có RACI rõ giữa scheduler, Kubernetes/node, runtime/UDF, network/IAM, data quality, checkpoint/lineage và on-call khi job thất bại.

## 16. Những sai lầm phổ biến

1. **Đánh đồng cloud với managed:** chạy open-source trên VM cloud vẫn cần vận hành công cụ.
2. **Nhìn hóa đơn compute mà quên nhân công:** patch, upgrade, incident, backup và kỹ năng on-call có chi phí thật.
3. **Tin “managed” nghĩa là dữ liệu tự đúng:** provider không quyết định contract nghiệp vụ, uniqueness và freshness cho bạn.
4. **Nhầm SLA endpoint với SLO sản phẩm dữ liệu:** dịch vụ sẵn sàng nhưng dữ liệu đến muộn hoặc sai vẫn là sự cố.
5. **Không hỏi control plane, metadata và log ở đâu:** có thể vi phạm residency dù data bucket đặt đúng vùng.
6. **Chỉ so thử nghiệm lúc tải thấp:** không biết p95 latency, throughput, quota và khả năng scale trong cao điểm.
7. **Chỉ chạy happy path:** không biết khôi phục khi mạng ngắt, checkpoint lỗi, schema breaking hay lệch giờ.
8. **Không ghim runtime/artifact/config:** hai nền tảng chạy mã/adapter khác nhau khiến so sánh chất lượng vô nghĩa.
9. **Tự nhận open format là không lock-in:** catalog, SQL dialect, IAM và giao dịch vẫn có thể phụ thuộc vendor.
10. **Nghĩ self-managed được “miễn phí” nhờ open-source:** hệ thống vẫn cần hạ tầng, trực, bảo trì và phục hồi.
11. **Bỏ qua egress và data migration:** chuyển hàng chục TiB có thể tốn tiền và thời gian lớn.
12. **Giữ cluster tự quản lý 24/7 dù chạy batch ngắn:** phải đánh giá schedule/autoscale trước khi kết luận bất lợi TCO là cố định.
13. **Chấm điểm khi có hard constraint bị vi phạm:** an toàn và pháp lý không được bù bằng UX hoặc chi phí.
14. **Không thử restore:** backup chưa từng được phục hồi không phải bằng chứng RTO/RPO.
15. **Chỉ migration code, quên metadata và quyền:** data product có thể chạy nhưng lineage, audit hoặc consumer bị gãy.
16. **Chấm điểm vendor mà không thử exit path:** kế hoạch di chuyển có thể quá đắt hoặc không khả thi.
17. **Chọn hybrid mà không có RACI:** khi control plane báo success nhưng data plane không ghi bảng, không ai xử lý rõ.
18. **Dùng dữ liệu thật nhạy cảm trong PoC không kiểm soát:** yêu cầu xử lý/retention áp dụng cả môi trường thử nghiệm.
19. **Chỉ đo chi phí per run:** run “thành công” về trạng thái nhưng thiếu dữ liệu không được xem là kết quả đạt chuẩn.
20. **Coi chi phí tháng này là toàn bộ quyết định:** phải xem tăng trưởng, giá tương lai, DR, kỹ năng, SLA và chi phí thoát.

## 17. Câu hỏi ôn tập

1. Sự khác biệt thực chất giữa một SaaS data service, một công cụ trên managed Kubernetes và một công cụ self-hosted trên VM là gì?
2. Vì sao cần xác định riêng control plane và data plane khi đánh giá tính tuân thủ dữ liệu?
3. Cho ví dụ nhà cung cấp xử lý được một sự cố hạ tầng nhưng data product owner vẫn cần replay/backfill.
4. Vì sao 99,9% SLA của một API không chứng minh gold table được publish đúng giờ?
5. Những chi phí nào thường bị bỏ sót khi so managed với open-source tự vận hành?
6. Khi nào chi phí compute theo job phù hợp hơn cluster hoạt động liên tục? Khi nào ngược lại?
7. Sự khác nhau giữa HA, RPO, RTO và sửa dữ liệu sai là gì?
8. Những ràng buộc nào cần kiểm tra như hard constraint trước khi chấm điểm vendor?
9. Một hệ thống dùng format dữ liệu mở có thể còn những loại lock-in nào?
10. PoC nào chứng minh migration pipeline không bỏ hoặc nhân đôi dữ liệu?
11. Khi managed orchestration gọi self-managed Spark, nhóm nào chịu trách nhiệm về DAG, node, secrets và dữ liệu gold?
12. Nếu một dịch vụ managed có latency p95 tốt nhưng không xuất được audit evidence hoặc log cần thiết, quyết định ra sao?
13. Vì sao cần thử exit plan trước khi thay đổi nền tảng có dữ liệu quan trọng?
14. Khi nào nên chọn hybrid thay vì thống nhất toàn bộ stack vào một mô hình?

**Ghi nhớ:** Đánh giá dịch vụ quản lý sẵn với công cụ tự vận hành là quyết định **kiến trúc và vận hành của data product**, không đơn thuần là so giá máy chủ. Hãy bắt đầu từ **điều kiện bắt buộc, workload và SLO dữ liệu**, xác định ranh giới trách nhiệm, tính **TCO có nhân công**, kiểm thử khôi phục và tính đúng, đánh giá lock-in rồi mới chọn managed, self-managed hoặc hybrid. Dù chọn cách nào, nhóm Data Engineering vẫn phải giữ được **data quality, lineage, kiểm soát quyền, khả năng replay/backfill và bằng chứng về dữ liệu đã phát hành**.
