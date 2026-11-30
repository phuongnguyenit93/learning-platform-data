# EMR và vận hành hệ sinh thái Spark hoặc Hadoop trên Alibaba Cloud

Một cửa hàng trực tuyến phát sinh hàng triệu bản ghi clickstream, giao dịch và sự kiện vận hành mỗi ngày. Cơ sở dữ liệu RDS phục vụ giao dịch tức thời rất tốt, nhưng không phải nơi tối ưu để chạy một truy vấn tổng hợp quét hàng terabyte lịch sử, kết hợp dữ liệu từ OSS và xuất báo cáo định kỳ. Với bài toán này, doanh nghiệp cần một **nền tảng xử lý dữ liệu phân tán**: đọc dữ liệu lớn, lập lịch job, điều phối tài nguyên, quản lý metadata, phát hiện lỗi và kiểm soát chi phí.

**Alibaba Cloud E-MapReduce (EMR)** cung cấp nền tảng triển khai và vận hành hệ sinh thái **Apache Hadoop, Apache Spark, Hive, YARN** cùng nhiều công cụ liên quan. Từ năm 2026, EMR có các hình thức **EMR on ECS**, **EMR on ACK** và **EMR Serverless Spark**, với ranh giới trách nhiệm vận hành khác nhau. Chọn đúng hình thức quan trọng không kém việc viết một Spark transformation hiệu quả.

Bài thuộc chương **Nền tảng dữ liệu và phân tích** của mô-đun **CLOUD_PROVIDERS_ALIBABA**, liên hệ với ECS, VPC, RAM, OSS, RDS, ACK, serverless, DataWorks, Data Lake Formation (DLF) và kiểm soát chi phí. Trọng tâm là **thiết kế, triển khai, chạy và vận hành job Spark/Hadoop có thể phục hồi**, chứ không chỉ chạy thành công một ví dụ SparkPi.

> **Phạm vi tại 11/2026:** ví dụ thực hành ưu tiên **EMR on ECS kiểu DataLake**; có các nhánh lựa chọn EMR on ACK và EMR Serverless Spark. Region ví dụ là **Singapore (ap-southeast-1)**; khả năng cung cấp từng phiên bản/cluster type/feature phải kiểm tra trong Console tại region thực. Tên bucket, hostname, cluster ID, key và giá chỉ là placeholder. Các thao tác tạo/xóa cluster, scale, thay cấu hình hoặc cấp quyền chỉ thực hiện ở tài khoản lab được ủy quyền và đã có ngân sách.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **Hadoop ecosystem**, **Spark execution engine** và **EMR management platform**; hiểu Spark không đồng nghĩa Hadoop MapReduce cổ điển.
2. Chọn **EMR on ECS, EMR on ACK hay EMR Serverless Spark** theo workload, năng lực vận hành, SLO và chi phí.
3. Giải thích **Master, Core, Task node groups**, HDFS NameNode/DataNode, YARN ResourceManager/NodeManager và Spark Driver/Executors.
4. Lựa chọn **HDFS, OSS, OSS-HDFS/JindoSDK** và DLF/Hive metadata phù hợp với dữ liệu gốc, shuffle, lịch sử và lifecycle.
5. Tạo **DataLake cluster** ở VPC riêng, xác định version/components, quyền RAM, network, capacity và HA.
6. Đóng gói và gửi một **PySpark ETL job** hoặc **Spark SQL job**, quan sát YARN Application ID, Spark UI/History Server và kiểm tra kết quả.
7. Hiểu **YARN client/cluster deploy modes**, job concurrency, scheduling bằng DataWorks/EMR Workflow và replay idempotent.
8. Chẩn đoán **Pending, OutOfMemory, skew, shuffle spill, small files, AccessDenied, metadata drift**; điều chỉnh Spark và auto scaling Task nodes.
9. Thiết kế bảo mật, observability, backup, DR và công thức **TCO** cho EMR theo trách nhiệm thực tế.

## 2. EMR, Hadoop và Spark khác nhau ở đâu?

Ba thuật ngữ thường xuất hiện cùng nhau nhưng giải quyết các tầng khác nhau:

| Tầng | Thành phần | Trách nhiệm |
| --- | --- | --- |
| Cloud platform | Alibaba Cloud **EMR** | Tạo, quản lý và giám sát cluster/engine, tích hợp cloud services |
| Cluster resource manager | **YARN** hoặc **Kubernetes** | Phân phát CPU/memory, đặt containers/pods, chia sẻ tài nguyên |
| Distributed computation | **Spark**, Hadoop MapReduce, Hive/Tez | Thực thi DAG/jobs trên nhiều nodes |
| Storage | **HDFS**, **OSS**, **OSS-HDFS** | Giữ dữ liệu và phục vụ đọc/ghi |
| Metadata/catalog | Hive Metastore hoặc **DLF** | Quản lý database, tables, schemas, partitions và discovery |
| Query/user interface | Spark SQL, Hive, Trino, Kyuubi, notebooks | Cho phép phát triển SQL/ETL và khai thác dữ liệu |
| Orchestration | **DataWorks**, EMR Workflow | Lịch chạy, dependencies, retry, alert và lineage khi được hỗ trợ |

### 2.1 Hadoop không chỉ là MapReduce

Hệ sinh thái Hadoop gồm **HDFS** để lưu trữ phân tán, **YARN** quản lý tài nguyên và **MapReduce** là một compute framework. **Apache Spark** dùng in-memory/dataflow engine riêng và có thể chạy **trên YARN**, Kubernetes hoặc các môi trường khác; Spark đọc/ghi HDFS và OSS nhưng không bắt buộc mọi job Spark phải dùng MapReduce engine.

~~~mermaid
flowchart TB
  DEV["Data Engineer / DataWorks"] --> EMR["Alibaba Cloud EMR management"]
  EMR --> MASTER
  subgraph EMRCLUSTER["EMR on ECS DataLake cluster"]
    MASTER["Master: ResourceManager, NameNode, management"]
    CORE["Core: HDFS DataNodes + YARN NodeManagers"]
    TASK["Task: elastic NodeManagers + compute"]
    MASTER --> CORE
    MASTER --> TASK
  end
  DEV --> SPARK["Spark SQL / PySpark / Spark JAR"]
  SPARK --> YARN["YARN application manager"]
  YARN --> DRIVER["Driver"]
  DRIVER --> EXE["Executors"]
  EXE --> HDFS["HDFS nếu được cấu hình"]
  EXE --> OSS["OSS / OSS-HDFS qua JindoSDK"]
  SPARK --> DLF["Hive Metastore / DLF"]
~~~

**Lưu ý:** các dịch vụ được đặt trên node nào tùy EMR release, topology HA và lựa chọn cluster; sơ đồ là logic. Ví dụ Spark chạy qua YARN, nhưng trên EMR on ACK **Kubernetes** chịu trách nhiệm cấp Pods; EMR Serverless Spark lại che phần lớn hạ tầng này.

### 2.2 Spark execution model

Khi gửi một Spark application:

1. **Driver** tạo SparkSession/SparkContext, xây DAG từ transformations.
2. Một **action** như write/count/collect khiến Spark lập stages/tasks.
3. **Scheduler** cấp executors/containers theo resources và chạy tasks trên partitions.
4. Một stage có thể có **shuffle** (exchange dữ liệu giữa executors), gây network/disk I/O đáng kể.
5. Kết quả được ghi vào OSS/HDFS/database, driver ghi trạng thái thành công/thất bại.

~~~text
PySpark job:
  read Parquet → filter → groupBy → aggregate → write Parquet
                   │            │
                   │            └── shuffle theo group key
                   └── predicate pushdown có thể giảm lượng đọc

Driver: điều phối, lập DAG, nhận trạng thái
Executors: tính toán trên partitions, dùng CPU/heap/shuffle disk
YARN: cấp containers cho driver/executors theo mode
~~~

**Một job success không bảo đảm kết quả nghiệp vụ đúng.** Cần so row count, tổng tiền, partition/date, schema, dữ liệu muộn và chống ghi trùng khi retry.

## 3. Chọn mô hình triển khai EMR

Theo tài liệu Alibaba Cloud cập nhật 09–10/2026, EMR có ba đường chính cho Spark/Hadoop:

| Tiêu chí | **EMR on ECS** | **EMR on ACK** | **EMR Serverless Spark** |
| --- | --- | --- | --- |
| Compute | ECS node groups chuyên cho EMR | ACK/Kubernetes shared cluster | Compute Spark được Alibaba Cloud điều phối |
| Quản lý Spark/Hadoop runtime | **Semi-managed**: nhóm vận hành vẫn tinh chỉnh open-source services | **Semi-managed**: quản lý container/resource isolation + data components | **Fully managed** Spark compute/service |
| Hệ sinh thái | Hadoop/YARN/HDFS/Spark/Hive/Trino/Flink theo release | Spark/Presto và dịch vụ được hỗ trợ trên Kubernetes | Spark SQL, PySpark, JAR, notebook, Spark Submit |
| Storage lake | HDFS hoặc OSS/OSS-HDFS | OSS + DLF và storage cloud-native | OSS + catalog/lakehouse integrations theo workspace |
| Scheduling | EMR Workflow, DataWorks/YARN | EMR/ACK jobs, Kubernetes tooling | Workspace applications/SQL/workflows/resource queues |
| Tối ưu tài nguyên | Core/Task node groups, auto scaling Task | ACK node/Pod scaling, quotas/priorities | Service-managed elasticity, queue/resource settings |
| Linh hoạt tùy biến hệ thống | SSH/node config nhiều hơn | Container image/Pod config | Hạn chế quản trị OS, tập trung Spark jobs |
| Phù hợp | Hệ Hadoop hiện hữu, thành phần phong phú, kiểm soát engine | Đã có ACK và muốn pool compute online/offline | Chỉ cần chạy Spark, ít muốn quản trị cluster |
| Rủi ro chính | Cluster idle, config drift, Node/HDFS ops | Resource contention với ứng dụng online | Quota, startup, compatibility, chi phí compute/job |

**Không dùng tên “fully managed” cho EMR on ECS theo nghĩa doanh nghiệp không phải vận hành Hadoop.** EMR hỗ trợ quản lý vòng đời cluster; người dùng vẫn chịu trách nhiệm capacity, tuning, data protection, incident handling và cấu hình runtime. Xem [tổng quan EMR](https://www.alibabacloud.com/help/en/emr/product-introduction-1) và [lựa chọn mô hình triển khai](https://www.alibabacloud.com/help/en/emr/product-form-selection).

### 3.1 Quy tắc chọn nhanh

~~~mermaid
flowchart TD
  A["Cần triển khai Hadoop ecosystem / HDFS / nhiều components?"] -->|Có| ECS["EMR on ECS DataLake"]
  A -->|Không, chủ yếu Spark| B{"Đã có ACK và cần chia sẻ compute?"}
  B -->|Có| ACK["EMR on ACK, tách quota online/offline"]
  B -->|Không| SERV["EMR Serverless Spark"]
  ECS --> C["Đánh giá Core/Task, VPC, OSS-HDFS, HA"]
  ACK --> D["Đánh giá K8s scheduling, isolation, network"]
  SERV --> E["Đánh giá workspace, resource queues, job compatibility"]
~~~

Với dự án mới cần ETL dữ liệu trên OSS theo ngày, chỉ sử dụng **Spark**, hãy đánh giá **Serverless Spark trước**. Với hệ có các ứng dụng Spark, Hive, YARN, HDFS và custom ecosystem, **DataLake cluster EMR on ECS** vẫn là lựa chọn phù hợp nếu đội có năng lực O&M.

### 3.2 Cluster type trong EMR on ECS

Các lựa chọn có thể gồm **DataLake**, **DataFlow**, **OLAP**, **DataServing** và **Custom** tùy phiên bản. Với dữ liệu lịch sử + Spark/Hive, **DataLake** là nhánh được khuyến nghị cho dự án mới; **Hadoop cluster kiểu cũ** được Alibaba Cloud phân loại là legacy migration path, không nên chọn mặc định cho greenfield. Danh sách component thực tế phụ thuộc version (EMR 3.x/5.x, patch release); xác minh **Spark 3, Hive/Trino, OSS-HDFS, JindoCache, Ranger, DLF** trên phiên bản chọn. Xem [EMR cluster scenarios](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/select-a-business-scenario) và [DataWorks EMR nodes](https://www.alibabacloud.com/help/en/dataworks/user-guide/development-process-of-an-emr-node-in-dataworks).

## 4. Cấu trúc node group của EMR on ECS

**Master**, **Core**, **Task**, và **Gateway** có ý nghĩa khác nhau:

| Nhóm | Chức năng thường gặp | Có thể scale tùy ý? | Nguyên tắc |
| --- | --- | --- | --- |
| **Master** | Management, NameNode, ResourceManager, Hive Metastore/management services | Không giống Task | Ưu tiên HA, đủ RAM/CPU, không chạy ad hoc jobs nặng |
| **Core** | HDFS DataNodes, YARN NodeManagers và storage/compute | Scale-in cần quy trình data decommission | Không xóa tùy tiện khi HDFS giữ dữ liệu |
| **Task** | YARN NodeManagers và compute elastically | Thường là **đối tượng auto scaling chính** | Hữu ích với batch bursts, tránh lưu dữ liệu bền vững |
| **Gateway** | Client, spark-submit, tool, entrypoint | Theo topology và EMR version | Không nhồi toàn bộ driver vào gateway khi cluster mode khả dụng |

**Một số cluster modes không có đủ cả bốn nhóm hoặc bố trí component khác**, vì vậy phải xem sơ đồ deployment của EMR version thực tế.

### 4.1 YARN và Spark Driver/Executor

~~~text
Hadoop/YARN:
  ResourceManager → ApplicationMaster → NodeManagers → containers

Spark on YARN, cluster mode:
  spark-submit từ gateway
    → YARN application
    → Driver trong container quản lý bởi YARN
    → Executors trên YARN containers
    → Driver/executor logs trong YARN/History Server

Spark on YARN, client mode:
  Driver chạy trên node gửi lệnh spark-submit
    → Kết nối executors trên YARN
    → Node gửi lệnh phải tồn tại/được phép kết nối trong suốt job
~~~

Với **job được DataWorks scheduler submit vào YARN**, tài liệu Alibaba Cloud nhấn mạnh chế độ **cluster**, không dùng client mode cho scheduler jobs vì driver cần được YARN quản lý. Xem [Submit jobs through DataWorks](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/submit-jobs-through-alibaba-cloud-dataworks).

### 4.2 HDFS replication, decommission và trách nhiệm dữ liệu

HDFS phân chia file thành blocks trên DataNodes và có replication policy, nhưng **replica không thay backup**. Khi Core node mang blocks cần scale-in, phải có **decommission**, đủ dung lượng và thời gian di chuyển blocks; scale-in đột ngột có thể làm mất block replicas và ảnh hưởng job. Nếu dữ liệu lâu dài đã ở OSS/OSS-HDFS, có thể tách compute Task nodes và giảm ràng buộc local HDFS, nhưng **shuffle/local spill vẫn cần disks**.

## 5. Chọn storage: HDFS, OSS hay OSS-HDFS?

| Tiêu chí | **HDFS** | **OSS object storage** | **OSS-HDFS (JindoFS)** |
| --- | --- | --- | --- |
| Nơi lưu | Local/data disks của HDFS DataNodes | OSS buckets/objects | OSS-backed data lake với HDFS-compatible API/metadata |
| Độ bền dữ liệu khi xóa cluster | Phụ thuộc bảo vệ và backup riêng, có thể mất | Data độc lập với cluster compute | Data lưu ngoài compute nếu lifecycle/bucket giữ nguyên |
| Interface | hdfs:// NameNode, Hadoop FS | oss:// với JindoSDK/connector | oss:// với endpoint OSS-HDFS dạng oss-dls |
| Semantics | Filesystem blocks/rename phù hợp HDFS | Object semantics, rename có thể tốn copy/list | Cung cấp HDFS-compatible operations theo giới hạn/tính năng |
| Co giãn compute và storage | Liên kết với Core nodes | Tách biệt | Tách biệt và hỗ trợ HDFS applications |
| Phù hợp | Workload legacy HDFS, shuffle/checkpoint theo thiết kế | Lake raw/curated, Parquet, Iceberg | Lakehouse cần semantics gần HDFS và tích hợp Hadoop |

**JindoSDK** được cài sẵn trong EMR clusters và có thể truy cập OSS hoặc OSS-HDFS bằng Hadoop FileSystem API. Chỉ khác endpoint/prefix không có nghĩa mọi thao tác giống nhau về performance và cost: **rename/copy thư mục lớn** trên object storage có thể tốn hàng loạt requests. Tài liệu khuyến nghị thận trọng khi dùng JindoSDK với bucket bật OSS versioning ở những tổ hợp engine/version nhất định. Xem [Hadoop Shell cho OSS/OSS-HDFS](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/use-hadoop-shell-commands-to-access-oss-or-oss-hdfs) và [OSS/OSS-HDFS overview](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/oss-or-oss-hdfs/).

### 5.1 Ví dụ đường dẫn và kiểm tra quyền

~~~bash
# Chạy trên gateway của EMR lab có JindoSDK và role được cấp.
# Placeholder YOUR_BUCKET và region endpoint phải thay đúng.

hadoop fs -ls oss://YOUR_BUCKET/bronze/

# Đường OSS-HDFS có domain oss-dls đúng region.
hadoop fs -ls oss://YOUR_BUCKET.ap-southeast-1.oss-dls.aliyuncs.com/

# HDFS truyền thống, nếu cluster cài HDFS và defaultFS đúng.
hadoop fs -ls /user/
~~~

Không hardcode AccessKey ID/Secret trong source, shell script hay Hadoop XML. Dùng **RAM role của ECS/EMR** và chính sách OSS hẹp; với nhiều người dùng dữ liệu, xét Ranger và RAM role mapping theo hỗ trợ sản phẩm.

### 5.2 Lake zoning và định dạng

~~~text
oss://lake-demo/
  bronze/orders_ingest_date=2026-11-29/   raw append-only
  silver/orders_business_date=2026-11-28/  cleaned/deduplicated
  gold/daily_revenue/dt=2026-11-28/        trusted aggregates
  checkpoints/orders_stream/              offsets/state (isolate permissions)
  logs/spark-history/                      driver/event logs
~~~

**Bronze/Silver/Gold** là quy ước kiến trúc, không tự tạo ACL, catalog hay transaction semantics. Để ghi/đọc bảng có ACID, schema evolution và incremental updates, đánh giá **Iceberg, Hudi, Paimon** theo version và catalog được hỗ trợ. **Parquet** giảm bytes scan cho columnar queries, nhưng một thư mục Parquet tự nó không có transaction metadata như lakehouse table format.

### 5.3 Metadata: Hive Metastore và DLF

**Data Lake Formation (DLF)** hoặc **Hive Metastore** quản lý schema, partitions và đường dẫn table. Data files nằm ở OSS/HDFS **không tự có catalog đầy đủ**. Một truy vấn Spark SQL có thể đọc path trực tiếp, nhưng data catalog giúp discovery/governance và nhiều engines chia sẻ definitions. Cần định nghĩa **table ownership, schema version, partition repair/synchronization và authorization**; không ngộ nhận DLF đã sao lưu toàn bộ data files.

## 6. Thiết kế EMR DataLake cluster trước khi nhấn Create

### 6.1 Preflight tài nguyên

- Account có **EMR service activated** và đã cấp role ủy quyền dịch vụ/cluster theo hướng dẫn.
- Xác định **Region, VPC, vSwitch (các AZ), security groups**, private OSS endpoint, DNS và route.
- Đủ **ECS quota, vCPU, IPs, disk quota/inventory** tại từng zone; chọn tối thiểu 2–3 loại instance thay thế khi auto scaling.
- Có buckets OSS private cho input/output/logs và IAM policies hẹp (Get/List bronze, Put silver/gold/logs).
- DLF hoặc Hive Metastore được lựa chọn; quyết định DataLake table formats và schema policy.
- Có **budget alerts** cho ECS nodes, EMR service, storage, log service, DLF, workflow và outbound traffic.
- Đã chọn phiên bản EMR được hỗ trợ và kiểm tra version matrix **Spark/Scala/Python/Hadoop/JindoSDK**.

### 6.2 Quy hoạch node size

Ví dụ minh họa cho ETL chạy 2 giờ mỗi tối:

| Nhóm | Ví dụ lab | Lý do |
| --- | --- | --- |
| Master | HA tùy budget và SLO, không mặc định 1 master production | Metadata, service coordination |
| Core | Đủ HDFS nếu dùng local storage; nếu OSS-centric tối thiểu theo sản phẩm | Hadoop runtime, NodeManager |
| Task | Nhóm pay-as-you-go tăng theo workload | Spark executor capacity, scale down sau batch |
| Gateway | Một điểm submit/maintenance có quản trị | Không chạy ETL dài trên workstation |

**Không đưa một số nodes/size cố định làm “khuyến nghị” cho mọi workload**; phải lấy số dựa trên Spark memory, CPU cores, source throughput, shuffle size, storage retention, concurrency và budget. Với production, xét Master HA/multi-zone, lỗi disk/node, SLA và khả năng phục hồi.

### 6.3 Chế độ kiểm soát nguồn lực

YARN queue/capacity scheduling (khi được cấu hình) tách **batch ETL** khỏi **interactive SQL**, không để một job chiếm cả cluster. Đặt quota theo nhóm người dùng, max running applications, priority và timeout. Nếu Spark 3 dùng dynamic allocation, cần có external shuffle service hoặc shuffle tracking/remote shuffle phù hợp với release; không bật một cờ mà bỏ qua tài nguyên shuffle và khả năng thu hồi executor.

## 7. Tạo DataLake cluster EMR on ECS

### 7.1 Console workflow

1. Vào **Alibaba Cloud E-MapReduce → EMR on ECS → Create Cluster**, chọn region/resource group.
2. Chọn **DataLake** cho Spark/Hive/Hadoop jobs. Không mặc định chọn cluster type Hadoop cũ cho greenfield.
3. Chọn **EMR release** còn hỗ trợ và phiên bản Spark tương thích code/JAR, Python, Hadoop connectors, Iceberg/Hudi/Paimon.
4. Chọn **VPC/vSwitch** trong cùng region với OSS và nguồn dữ liệu; chỉ mở các security group rules cần thiết. Ưu tiên **private access** và gateway/bastion thay vì cấp public IP cho Master.
5. Chọn **high availability** cho critical production nếu đáp ứng điều kiện và budget; xác định Master/Core/Task nodes theo workload, instance class, disk type và capacity.
6. Chọn các services thực sự cần như HDFS/OSS-HDFS, YARN, Spark 3, Hive, DLF-Auth/Ranger theo tính năng và dependencies. Không cài đủ mọi engine chỉ để thử một job PySpark.
7. Chọn billing (subscription/pay-as-you-go), **resource tags**, log/audit settings, role/service-linked permissions và auto scaling policy nếu phù hợp.
8. Review các resource và giá. Tạo cluster, đợi trạng thái **Running**, mở **Services → Status** để kiểm tra các components.
9. Kiểm tra DataLake storage, metastore, private OSS network và IAM. Chỉ sau đó mới nạp data và submit job.

**Không có bước nào tự sửa mạng/RAM của account thật ở đây**; workflow cần operator có quyền và quy trình change. Cluster tạo được không đồng nghĩa **Spark có quyền đọc bucket hoặc ghi Gold tables**.

### 7.2 Preflight trước job đầu tiên

~~~bash
# Chạy trên gateway/master LAB có Hadoop/Spark clients đã cài.
# Chỉ đọc cấu hình và kiểm tra phụ thuộc, không tự sửa config.

whoami
java -version
python3 --version
spark-submit --version
hadoop version
hadoop getconf -confKey fs.defaultFS
yarn node -list
yarn application -list
hadoop fs -ls oss://YOUR_BUCKET/bronze/
~~~

Nếu cluster sử dụng **OSS-HDFS**, thay đường dẫn bằng endpoint OSS-HDFS phù hợp. Những lệnh có thể cần login vào Master/Gateway theo account được tạo; tài liệu hướng dẫn Cloud Shell/SSH tùy loại cluster và quyền được cấp.

### 7.3 Điều cần ghi vào inventory

~~~yaml
# Phiếu vận hành minh họa, không phải request Alibaba Cloud OpenAPI.
system: orders-analytics
environment: lab
region: ap-southeast-1
emr_type: on-ecs
cluster_scenario: DataLake
product_version: "<EMR_RELEASE_CHOSEN>"
spark_version: "<SPARK_VERSION>"
vpc: "<VPC_ID>"
owner: data-platform
storage:
  raw: "oss://YOUR_BUCKET/bronze/"
  curated: "oss://YOUR_BUCKET/silver/"
  reporting: "oss://YOUR_BUCKET/gold/"
metadata: "DLF_OR_HIVE_METASTORE"
job_logs: "oss://YOUR_BUCKET/logs/spark-history/"
compute:
  task_node_group: "<NODE_GROUP_ID>"
  scaling_policy: "REVIEWED"
security:
  ram_role: "<RAM_ROLE_NAME>"
  ranger_policy: "REVIEWED"
operations:
  incident_channel: "<INTERNAL_CHANNEL>"
  backup_restore_drill: "PENDING"
~~~

Lưu metadata này trong CMDB/IaC repository được phê duyệt; **không lưu secret values**. Phiếu cho phép truy dấu khi một ETL đột nhiên chuyển từ 20 phút sang 2 giờ sau khi nâng cấp Spark version.

## 8. Bài Spark ETL mẫu: tổng hợp doanh thu theo ngày

**Bài toán:** hệ đơn hàng lưu giao dịch chuẩn trên RDS; một pipeline được ủy quyền xuất dữ liệu **không có PII** sang OSS Bronze. Spark đọc CSV (phục vụ lab), kiểm tra schema/amount/status, tính doanh thu theo **business_date**, ghi Parquet để BI đọc.

### 8.1 Dữ liệu input

Tạo một file lab nhỏ trong OSS:

~~~csv
order_id,business_date,status,amount,currency
o-1001,2026-11-28,PAID,150000.00,VND
o-1002,2026-11-28,PAID,225000.00,VND
o-1003,2026-11-28,CANCELLED,50000.00,VND
o-1004,2026-11-29,PAID,320000.00,VND
o-1005,2026-11-28,PAID,125000.00,VND
~~~

Kết quả doanh thu ngày **2026-11-28**: 150.000 + 225.000 + 125.000 = **500.000 VND**. Đơn CANCELLED không được cộng. Bài không có logic refund/taxes/currency conversion, nên **không dùng làm báo cáo kế toán thật**.

### 8.2 PySpark script tự chứa

~~~python
# daily_orders.py
# Python/PySpark script minh họa cho Spark 3 trên EMR lab.
# Input: thư mục CSV đã kiểm tra; Output: đường dẫn mới cho một job run.
import sys
from pyspark.sql import SparkSession, functions as F, types as T

if len(sys.argv) != 3:
    raise SystemExit("Usage: daily_orders.py INPUT_PATH OUTPUT_PATH")

input_path = sys.argv[1]
output_path = sys.argv[2]

spark = (
    SparkSession.builder
    .appName("orders-daily-revenue-lab")
    .config("spark.sql.session.timeZone", "UTC")
    .config("spark.sql.adaptive.enabled", "true")
    .getOrCreate()
)

schema = T.StructType([
    T.StructField("order_id", T.StringType(), False),
    T.StructField("business_date", T.StringType(), False),
    T.StructField("status", T.StringType(), False),
    T.StructField("amount", T.DecimalType(18, 2), False),
    T.StructField("currency", T.StringType(), False),
])

raw = (
    spark.read
    .option("header", "true")
    .option("mode", "FAILFAST")
    .schema(schema)
    .csv(input_path)
)

typed = raw.withColumn("dt", F.to_date("business_date", "yyyy-MM-dd"))
invalid = typed.filter(
    F.col("order_id").isNull()
    | F.col("dt").isNull()
    | F.col("amount").isNull()
    | (F.col("amount") < F.lit(0))
    | (~F.col("status").isin("PAID", "CANCELLED", "PENDING"))
    | (F.col("currency") != F.lit("VND"))
)

# Phép count có chi phí scan; phù hợp input lab nhỏ.
invalid_count = invalid.count()
if invalid_count:
    raise ValueError("Input validation failed: invalid rows detected")

# Production cần deduplicate bằng order ID + trạng thái phiên bản
# và xử lý refund/chargeback theo business contract.
paid = typed.filter(F.col("status") == "PAID")
report = paid.groupBy("dt", "currency").agg(
    F.countDistinct("order_id").alias("paid_orders"),
    F.sum("amount").alias("revenue")
)

# Chỉ ghi vào output prefix thuộc LAB/RUN mới, tránh overwrite production.
report.write.mode("errorifexists").parquet(output_path)
spark.stop()
~~~

**Điểm kiểm soát:**

- **DecimalType** tránh lỗi biểu diễn tiền bằng floating point, nhưng vẫn cần currency handling và quy tắc rounding nghiệp vụ.
- **FAILFAST** chặn CSV parse sai; validation business vẫn phải kiểm tra status, amount, date, duplicates, late events.
- **countDistinct(order_id)** chỉ chống đếm ID trùng; **sum(amount)** vẫn cộng trùng doanh thu nếu nguồn có duplicate PAID rows. Với production phải deduplicate có kiểm soát **trước aggregate**.
- **mode(errorifexists)** giúp tránh tình cờ ghi đè cùng output path; một job fail giữa chừng có thể để lại partial files, cần cleanup/recovery logic.
- **Không dùng collect()** cho dataset lớn để đưa toàn bộ dữ liệu về driver; dùng bounded collect trong test nhỏ nếu cần.

### 8.3 Gửi job tới YARN

~~~bash
# Trên gateway/master EMR on ECS đã cấu hình Spark/Hadoop.
# Đặt file daily_orders.py vào đường dẫn riêng của user trong LAB.
# Thay YOUR_BUCKET và RUN_ID bằng tên thực, bảo đảm output chưa tồn tại.

spark-submit \
  --master yarn \
  --deploy-mode cluster \
  --name orders-daily-revenue-lab \
  --conf spark.sql.shuffle.partitions=16 \
  --conf spark.sql.adaptive.enabled=true \
  --executor-cores 2 \
  --executor-memory 2g \
  --num-executors 2 \
  /home/hadoop/jobs/daily_orders.py \
  oss://YOUR_BUCKET/bronze/orders_sample/ \
  oss://YOUR_BUCKET/gold/daily_revenue/run=RUN_ID/
~~~

Đây là **sizing lab**, không phải cấu hình chuẩn cho mọi workload. Cần đủ free YARN memory/vcores; Spark executor memory overhead/container memory khác với **--executor-memory**. Nếu driver chạy trên YARN cluster mode, theo dõi logs trong YARN/container/History Server, không kỳ vọng mọi dòng stdout hiện ở terminal submit.

### 8.4 Xác minh job và dữ liệu

~~~bash
# Lệnh chỉ đọc, chạy ở gateway/master có quyền.
yarn application -list -appStates ALL

# Dùng Application ID thực trả về từ submission:
yarn application -status application_EXAMPLE_ID
yarn logs -applicationId application_EXAMPLE_ID

# Kiểm tra output Parquet tồn tại.
hadoop fs -ls oss://YOUR_BUCKET/gold/daily_revenue/run=RUN_ID/
~~~

Trong **Spark SQL** hoặc notebook lab có quyền:

~~~sql
-- Nếu đã đăng ký view/table hoặc đọc Parquet bằng Spark:
SELECT dt, currency, paid_orders, revenue
FROM daily_revenue_lab
WHERE dt = DATE '2026-11-28';
~~~

Đoạn SQL trên chỉ chạy khi **daily_revenue_lab** đã được đăng ký trong catalog hoặc tạo **temporary view**. Không có view sẵn chỉ vì Parquet files được ghi ra OSS.

### 8.5 Kết quả kỳ vọng

~~~text
dt          currency  paid_orders  revenue
2026-11-28  VND       3            500000.00
2026-11-29  VND       1            320000.00
~~~

**Production-grade ETL** phải xử lý duplicate events, late arrivals, update/delete/cancel/refund và partition publishing. Nên ghi vào **staging path riêng theo run**, validate records/checksums, rồi commit bảng qua table format/catalog hoặc phương thức publish đã được đảm bảo atomicity. **Rename OSS directory** không mặc nhiên nguyên tử như HDFS.

## 9. Spark SQL, Hive và Hadoop MapReduce nên dùng khi nào?

| Engine/cách chạy | Mạnh ở đâu | Điểm cần nhớ |
| --- | --- | --- |
| **Spark SQL / DataFrames** | ETL, transformations, joins, aggregation lớn, columnar data | DAG/stages/shuffle, AQE, partitioning |
| **PySpark** | Team Python, data preparation/ML pipelines | Python UDF có overhead, driver/executor version compatibility |
| **Spark JAR (Scala/Java)** | Logic JVM, custom libraries/performance | Scala binary compatibility với Spark release |
| **Hive/Tez** | SQL warehouse ecosystem, legacy Hive queries | Metastore, Tez/YARN resources, file/table format |
| **Hadoop MapReduce** | Legacy batch jobs hoặc code MapReduce sẵn có | Disk-intensive stages, chậm hơn cho nhiều iterative patterns |
| **Trino/Presto** | Interactive federated SQL trên lake | Memory/connector tuning, không thay ETL transaction |

### 9.1 MapReduce wordcount là bài tập kiến trúc, không phải default ETL

~~~bash
# Minh họa cú pháp Hadoop examples JAR trên cluster có file tương ứng.
# Tên JAR phụ thuộc release; xác minh bằng lệnh tìm được người quản trị cho phép.
hadoop jar /path/to/hadoop-mapreduce-examples.jar wordcount \
  /user/hadoop/wordcount_input \
  /user/hadoop/wordcount_output_unique
~~~

Hadoop MapReduce gồm **Mapper → Shuffle/Sort → Reducer** và chạy trên YARN. Ngày nay với dữ liệu lakehouse Parquet/SQL, **Spark SQL hoặc Hive/Trino** thường linh hoạt hơn. Nhưng EMR vẫn hỗ trợ HDFS/YARN/MapReduce cho hệ sinh thái legacy cần chạy song song khi migration.

### 9.2 Data Lake table formats

**Iceberg, Hudi, Paimon** giải quyết những khía cạnh khác nhau của table metadata, snapshots, incremental ingest, deletes/updates và streaming. Không mặc định chọn một format vì tên đang phổ biến; kiểm tra hỗ trợ **EMR release, Spark version, DLF catalog, object storage semantics** và consumers khác. Giữ tách:

- **Format file:** Parquet, ORC, CSV.
- **Table format:** Iceberg, Hudi, Paimon.
- **Metadata catalog:** Hive Metastore, DLF.
- **Compute engine:** Spark, Hive, Trino.

Một bảng Iceberg có thể dùng **Parquet** lưu data files và **DLF** làm catalog, được Spark ghi và Trino đọc nếu version/connector tương thích. Những tầng này không thay thế nhau.

## 10. EMR on ACK: Spark trên Kubernetes

Nếu doanh nghiệp đã có **ACK Managed** cho các microservices, EMR on ACK cho phép chạy Spark workload trên tài nguyên Kubernetes, tận dụng node pools, namespaces, quotas và Elastic Container Instance theo tính năng được hỗ trợ. **Phải tạo ACK cluster trước** rồi mới tạo EMR on ACK cluster/service binding. Xem [EMR on ACK quick start](https://www.alibabacloud.com/help/en/emr/emr-on-ack/getting-started/quick-start-for-emr-on-ack).

### 10.1 Luồng thực thi

~~~mermaid
flowchart TD
  TEAM["Data team / EMR console"] --> MAN["EMR on ACK management"]
  MAN --> K8S["Existing ACK Managed cluster"]
  K8S --> DRIVER["Spark Driver Pod"]
  DRIVER --> EXEC["Executor Pods"]
  EXEC --> LAKE["OSS data lake / DLF"]
  K8S --> ONLINE["Online workloads in separate namespaces"]
  LIMIT["Quotas / priorities / node pools / taints"] -. "Isolation" .-> K8S
~~~

**Không chạy Spark jobs vào cùng namespace và quota không giới hạn của API production.** Spark shuffle/memory spikes có thể đẩy online Pods vào OOM/Pending nếu cluster không có isolation. Dùng namespace quota, PriorityClasses, node affinity, taints/tolerations, dedicated node pool hoặc virtual node/ECI khi phù hợp.

### 10.2 Thực hành nhánh ACK (không bắt buộc nếu đã làm ECS lab)

1. Xác nhận ACK cluster, CNI, vSwitch, RAM/RRSA, node pools, namespace quota.
2. Trong EMR Console chọn **EMR on ACK**, liên kết ACK cluster theo quick start được hỗ trợ.
3. Tạo/kiểm tra service và resource configuration; dùng image/JAR đã kiểm thử (JAR có thể được lưu trên OSS).
4. Submit Spark job ví dụ, ghi Job ID; theo dõi **Submitted, Running, Finished, Failed** và **Track URL** đến Spark UI/History Server.
5. Kiểm tra Pod CPU/memory, network, OSS access và dọn Pods/output của lab theo lifecycle.

Khi dùng **container images**, bảo đảm registry pull credentials/ACR access và JDK/Spark/JindoSDK version match. Đừng copy nguyên lệnh **--master yarn** từ ECS sang ACK; Kubernetes backend và EMR job submission có cấu hình riêng.

## 11. EMR Serverless Spark: giảm việc vận hành cụm

**EMR Serverless Spark** là fully managed compute/lakehouse service cho Spark SQL, PySpark, JAR, notebooks và Spark Submit. Người dùng vẫn phải quản lý **workspace, resource queues/quotas, code/dependencies, data policies, job failures và cost**, nhưng không cần SSH quản lý YARN/HDFS nodes.

### 11.1 Luồng phát triển

~~~text
Create Serverless Spark workspace
  → Grant workspace user/developer role
  → Create resource queue / execution settings
  → Upload JAR/PySpark resource to OSS or approved location
  → Develop Spark SQL / Application / Notebook / Spark Submit job
  → Run and inspect execution record / logs
  → Schedule / publish with resource quotas and alerts
~~~

Tài liệu Serverless Spark hướng dẫn **Spark Submit quick start** từ Workspace Console, với JAR mẫu **Spark 3.5.2 cho esr-4.x** hoặc **Spark 4.0.1 cho esr-5.x**. Không lấy JAR của phiên bản Scala/Spark khác ném vào engine tùy ý; phải kiểm tra matrix tương thích. Xem [Spark Submit quick start](https://www.alibabacloud.com/help/en/emr/emr-serverless-spark/getting-started/getting-started-with-the-development-of-spark-submit).

### 11.2 Ví dụ tham số Spark Submit trong giao diện Serverless

~~~text
--class org.apache.spark.examples.SparkPi
--conf spark.executor.memory=2g
oss://YOUR_BUCKET/artifacts/spark-examples-compatible.jar
~~~

**Đây là nội dung tham số để nhập vào Spark Submit application editor**, không phải một lệnh shell hoàn chỉnh chạy trên gateway YARN. Engine version, queue và URI JAR phải có thật. Ứng dụng Spark real-world có thể cần dependency packages đã được allowlist, network route và credentials để đọc OSS/DB.

### 11.3 Khi nào nên ưu tiên Serverless?

- Tải batch **gián đoạn**, chỉ cần Spark, không phải quản lý Hive/YARN/HDFS services.
- Nhóm dữ liệu ít nhân lực quản trị Linux/open-source stack.
- Cần workspace notebook + SQL + job management và tính đàn hồi theo nhu cầu.
- Có chính sách quota/budget để kiểm soát concurrent jobs và resources.

Ngược lại, nếu có **Hadoop MapReduce legacy, HDFS storage, YARN daemon customization hoặc engine mix rộng**, EMR on ECS thường kiểm soát tốt hơn. Nếu có ACK capacity và đội chuyên Kubernetes, EMR on ACK có thể tận dụng compute nhưng tăng trách nhiệm isolation.

## 12. Lập lịch và điều phối ETL với DataWorks hoặc EMR Workflow

Một Spark job chạy tay không đủ cho báo cáo hằng ngày. Workflow production cần dependency graph, retries, parameters, SLA và thông báo.

~~~mermaid
flowchart TD
  A["RDS export / OSS ingestion completed"] --> B["Validate Bronze schema"]
  B --> C["Spark Bronze → Silver"]
  C --> D["Spark Silver → Gold"]
  D --> E["Data quality reconciliation"]
  E --> F["Publish/refresh DLF metadata"]
  F --> G["BI / dashboards"]
  C --> FAIL["Failure route + alert + retry policy"]
  D --> FAIL
  E --> FAIL
~~~

### 12.1 DataWorks với EMR nodes

**DataWorks** cho phép định nghĩa EMR Spark/Hive/Spark SQL nodes, dependencies, resource groups, scheduling parameters, audit/lineage theo release và hook configuration. Khi chạy Spark job qua **DataWorks trên YARN**, dùng **cluster deploy mode** như tài liệu quy định; driver logs thường ở **YARN container logs**, không chỉ job launcher stdout.

### 12.2 EMR Workflow

**EMR Workflow** có orchestration/scheduling và có thể phát sinh **phí resource group cho scheduling** ngoài EMR/ECS. Hãy kiểm tra bản miễn phí/gói trả phí theo throughput/concurrency; không xem scheduler là “miễn phí” trong mọi thiết kế.

### 12.3 Idempotency và backfill

Trong job hàng ngày, đặt **business date = 2026-11-28** là tham số rõ ràng, không suy từ ngày hệ thống lúc job bắt đầu. Thiết kế:

1. Mỗi job run có **run_id**, code revision, input snapshot/watermark, business_date.
2. Chỉ xử lý partition hoặc batch được chỉ định; không quét lại toàn data lake khi retry.
3. Ghi staging path riêng rồi **validate và publish atomic theo table format/catalog**.
4. Nếu job fail giữa chừng, kiểm tra partial output và retry **không tạo thêm doanh thu**.
5. Có quy trình **backfill** một ngày/vùng dữ liệu với ảnh hưởng tới downstream cache và BI.
6. Giữ SLA và **last_successful_partition**, gửi alert khi thiếu dữ liệu dù scheduler đã báo job FINISHED.

**Một job FINISHED khác với dữ liệu đúng.** Thêm reconciliation checks: input rows, output rows, null ratio, duplicate IDs, total amount by day và drift giữa RDS canonical với Gold.

## 13. Security: từ RAM và VPC tới Hadoop/Ranger/DLF

EMR xử lý dữ liệu tập trung từ OSS, RDS và các hệ thống khác; một Spark job sai quyền có thể đọc rất nhiều dữ liệu. **Không chỉ bảo vệ cluster management console**, mà phải kiểm soát người/ứng dụng truy cập dữ liệu ở từng engine và namespace.

### 13.1 Ma trận quyền

| Chủ thể | Quyền cần thiết | Rủi ro khi cấp rộng |
| --- | --- | --- |
| Cloud admin/CI | Tạo/sửa EMR cluster, node groups, logs theo resource group | Thay đổi cluster/role của nhiều nhóm |
| EMR ECS instance role | Truy cập OSS/DLF/KMS cần thiết cho runtime | **Một shared role** có thể đọc mọi bucket |
| Data engineer | Submit Spark jobs, đọc Bronze và ghi Silver trong dự án | Ghi đè Gold hoặc đọc dữ liệu tenant khác |
| Reporting job | Đọc curated và ghi báo cáo output | Đọc raw có PII hoặc xóa data lake |
| Data catalog admin | Quản lý DLF database/tables/permissions | Sửa schema và làm hỏng downstream |
| Auditor | Xem config, job events, access logs | Không cần quyền sửa cluster hoặc xóa datasets |

EMR on ECS có role mặc định thường được gọi **AliyunECSInstanceForEMRRole** để component dùng cloud APIs. Nếu mọi người dùng chung role đó mà không có user-level data authorization, rất khó đạt **least privilege**. Từ **EMR-5.21.0+ / EMR-3.55.0+**, tài liệu mô tả **RAM mapping** để ánh xạ người dùng sang RAM roles riêng (điều kiện Ranger, Ranger-plugin và AssumeRole phải thỏa). Chỉ áp dụng theo version và mô hình dữ liệu phù hợp; đừng tự giả định những release cũ hỗ trợ. 

### 13.2 VPC và network boundary

~~~mermaid
flowchart TB
  USER["Engineer qua VPN/DMS-like controlled access"] --> GATE["Bastion / approved gateway"]
  subgraph VPC["VPC private"]
    GATE --> MASTER["EMR Master/Gateway"]
    MASTER --> TASK["Core/Task nodes"]
    TASK --> OSS["OSS internal endpoint / OSS-HDFS"]
    TASK --> DLF["DLF / Hive Metastore"]
    TASK --> RDS["RDS metadata/extract private endpoint"]
  end
  ADMIN["RAM / ActionTrail"] -. "Control-plane audit" .-> MASTER
  LOG["SLS / job logs"] -. "Observe" .-> TASK
~~~

**Kiểm soát cần có:**

1. Tạo cluster trong VPC và vSwitch được quản lý; mở **ECS security group inbound** chỉ từ Gateway/CI/DataWorks resource groups đã duyệt.
2. Đừng công khai **YARN ResourceManager UI, Spark UI, HiveServer2, NameNode UI, Jupyter notebooks** ra Internet.
3. Dùng private OSS endpoint/OSS-HDFS và database private endpoint đúng region; xem xét NAT/egress cho package installs.
4. Tránh dùng root SSH cho mọi data engineers; dùng bastion, role phù hợp, OS authentication và audit.
5. Khi truy cập OSS từ JindoSDK, cấp **IAM/RAM policies hẹp** gồm những object prefixes thật sự cần. Một số Hadoop/Hive/Spark workflows có thể cần permissions cho temporary/staging/version operations; kiểm tra docs, không phản xạ cấp oss:* toàn account.
6. Với ACK, thêm namespace RBAC, ServiceAccount/RRSA, NetworkPolicy (nếu CNI hỗ trợ), Pod security context và quota.
7. Encrypt in transit và at rest: OSS SSE/KMS, TLS tới RDS/metastore/endpoint, client cert/truststore theo sản phẩm.

### 13.3 Kerberos, Ranger, LDAP và DLF-Auth

- **Kerberos** hỗ trợ xác thực danh tính trong Hadoop ecosystem; high-security cluster cần principal/keytab, ticket renewal, clock synchronization và chính sách lưu keytabs an toàn.
- **Apache Ranger** tập trung quản lý chính sách quyền đối với HDFS, Hive và các hệ thống tích hợp, có plugin cho OSS/OSS-HDFS tùy release.
- **OpenLDAP** hoặc identity source quản lý users/groups cho policy; phải kiểm tra đồng bộ với RangerUserSync.
- **DLF-Auth** tích hợp xác thực/ủy quyền data catalog theo cấu hình DLF, phiên bản và hệ thống người dùng.

Ví dụ Ranger OSS/OSS-HDFS yêu cầu **EMR-5.15.0+ hoặc 3.49.0+** với Ranger/Ranger-plugin, rồi bật chức năng, deploy client config và có thể restart HiveServer2/Kyuubi/Trino để policy có hiệu lực. Sau khi đổi policy, có thể mất khoảng **một phút** để hiệu lực lan truyền; kiểm tra access-denied và access-allowed bằng account tương ứng.

**Ranger không thay RAM permissions:** một người có Ranger READ nhưng ECS role không có OSS GetObject vẫn có thể thất bại; ngược lại OSS role FullAccess không phải lý do bỏ Ranger policy. Phải kiểm tra **cả tầng cloud API lẫn tầng data engine authorization**.

### 13.4 Data governance và phân loại

| Zone | Dữ liệu | Quyền mặc định | Vòng đời |
| --- | --- | --- | --- |
| **Bronze** | Raw feeds, có thể chứa PII | Ít nhóm có quyền read, không public | Retention rõ, phục vụ reprocess |
| **Silver** | Validated, normalized, masked | ETL write; analysts read theo scope | Versioned/schema governance |
| **Gold** | Aggregated business data | BI/dashboard read-only; ETL write | Data quality/reconciliation |
| **Checkpoints** | Offsets, state, query checkpoints | Chỉ đúng app identity | Không xóa khi job streaming đang chạy |
| **Logs/history** | Job logs, Spark event logs, YARN logs | Operations/auditor, có redaction | Retention và phí SLS/OSS |

Không lưu **OSS AccessKey, RDS passwords, RDS jdbc URLs chứa secrets** trong notebook đã chia sẻ, environment dump hoặc logs. Với Spark, bí mật có thể xuất hiện qua **--conf, event logs hoặc Spark UI** nếu cấu hình sai; dùng cơ chế secure credential injection và masking phù hợp.

## 14. Hiệu năng Spark: tối ưu trước khi mua thêm nodes

### 14.1 Phân tích thời gian job theo pha

| Pha | Dấu hiệu | Điều tra |
| --- | --- | --- |
| Source read | Input scan chậm | OSS request rate, column pruning, predicate pushdown, file sizes |
| Parsing/transform | CPU cao, task time dài | UDF, serialization, data types, vectorization |
| Join/groupBy | Shuffle read/write và spill cao | Skew, broadcast join, partition size, AQE |
| Output | Nhiều small files/commit chậm | Partitioning strategy, file size, write path, OSS rename |
| Scheduler | Jobs chờ lâu dù execute nhanh | YARN queues, concurrency, NodeManager available resources |
| Driver | Driver OOM, GC, lost heartbeat | collect/toPandas, large task metadata, too many small files |

### 14.2 Spark UI và thông số phải xem

**Spark UI/History Server** thể hiện Jobs, Stages, SQL, Executors, Storage và Environment. Các chỉ số hữu ích:

- **Task duration min/median/max:** một task dài hơn phần còn lại nhiều lần thường gợi ý **data skew** hoặc I/O không cân bằng.
- **Shuffle read/write bytes:** volume trao đổi giữa partitions, thường tăng khi join/groupBy.
- **Memory/disk spill:** task thiếu memory, shuffle khối lượng lớn; cần đổi algorithm/partitioning hoặc resources.
- **Executor lost, GC time, peak execution memory:** xác định OOM/throttling.
- **Input records/files và output files/rows:** phát hiện small-file problem, dữ liệu lặp, write amplification.
- **YARN pending containers, used vcores/memory per queue:** xác định cluster thiếu capacity hay queue bị giới hạn.

### 14.3 Kỹ thuật thường có tác động lớn

1. **Column pruning:** chỉ đọc cột cần; Parquet/ORC giúp giảm bytes IO.
2. **Filter pushdown:** đặt điều kiện ngày/tenant sớm, partition prune đúng giá trị.
3. **AQE (Adaptive Query Execution):** bật và xác minh optimizer thực sự giảm skew/partitions phù hợp.
4. **Join strategy:** broadcast dimension table đủ nhỏ, có giới hạn memory; tránh broadcast bảng lớn gây driver/executor OOM.
5. **Partition cardinality:** nhiều partitions rất nhỏ tăng scheduler overhead; quá ít partitions không tận dụng CPU.
6. **File compaction:** gộp hàng ngàn file nhỏ khi pipeline hoạt động nhiều lần; dùng table format operations thích hợp.
7. **Avoid unnecessary count/cache:** mỗi action có thể kích hoạt lại tính toán; cache/persist DataFrames chỉ khi tái sử dụng và có memory budget.
8. **Built-in SQL functions** trước khi viết Python UDF cho từng dòng vì UDF có thể ảnh hưởng catalyst optimization.

### 14.4 Data skew: 1 tenant chiếm 80% dữ liệu

~~~text
Data distribution:
  tenant_hot: 80% rows
  99 tenant_cold: 20% rows

Spark groupBy(tenant_id):
  Nhiều tasks hoàn thành nhanh
  Một partition hot chạy quá lâu, spill ra disk

Giải pháp cần đánh giá:
  - AQE skew handling, partitioning
  - pre-aggregation theo source partition
  - salting hot key theo hashed suffix, sau đó final aggregation
  - hạn chế output tập trung vào 1 partition
~~~

**Salting** không phải phép màu: bước final aggregate vẫn phải tổng hợp buckets và bảo đảm tính đúng. Không áp cho bài toán yêu cầu thứ tự toàn cục/transaction semantics nếu chưa phân tích.

### 14.5 Chọn CPU và memory

~~~text
Requested application resources (khái niệm):
  driver_cores + Σ executor_cores
  driver_memory + Σ (executor_memory + overhead)

Overheads:
  JVM GC + Python workers + shuffle buffers + offheap/native memory
  YARN/Kubernetes reserved resources and services on nodes
~~~

**--executor-memory=2g** không có nghĩa container chỉ cần 2 GiB. YARN container memory includes overhead, Python processes và storage. Driver memory quá nhỏ có thể OOM vì schema planning hoặc một lệnh collect. Đừng fix OOM bằng cách tăng memory gấp 10 mà chưa xem stage/task memory, output cardinality và data skew.

## 15. Tự động mở rộng và lập kế hoạch tài nguyên

EMR on ECS có cơ chế scaling **Core/Task/Gateway** với giới hạn theo cluster type/version và phương thức billing. Auto scaling dựa trên Task node groups là hướng thường dùng để nhận khối lượng batch thay đổi.

### 15.1 Task node auto scaling

Theo tài liệu **Configure auto scaling (Hadoop clusters only)** cập nhật 09/2026, có thể tạo auto scaling group trên tab **Auto Scaling**, cấu hình rules theo **time** hoặc **load**. Auto scaling load có liên hệ với **CloudMonitor alarms** mà EMR tự tạo; **không tự ý xóa/sửa/tắt** các alarm hệ thống nếu không muốn phá cơ chế scaling.

**Quan trọng:** hướng dẫn có phạm vi **Hadoop cluster legacy**. **DataLake cluster** có thể có **Custom/Managed Auto Scaling rules** và giao diện khác. Không copy nguyên điều kiện/version hoặc tên API từ Hadoop cluster sang DataLake mà không đọc hướng dẫn đúng cluster type.

### 15.2 Ví dụ lịch batch

~~~text
Khung giờ 00:30–03:30:
  Spark ETL + compaction + data quality jobs
  Tăng Task nodes sau khi capacity available

Khung giờ còn lại:
  Giữ Core/Master để metadata/services hoạt động
  Task nodes giảm về floor phù hợp
  Log/history và dữ liệu vẫn giữ trên OSS
~~~

Chọn rule theo **queue pending applications, allocated YARN memory/vcores, workload backlog** và thời gian khởi tạo ECS thực tế. Nếu scale-up mất 5–15 phút, phải tạo capacity **trước giờ batch** hoặc chấp nhận queue delay. Auto scaling không tự giảm p99 job nếu bottleneck ở source OSS, serialized UDF hay partition skew.

### 15.3 Scale-in an toàn

- **Task nodes** có thể scale-in sau khi jobs kết thúc theo chính sách; không cắt containers đang chạy nếu không có cơ chế drain/retry.
- **Core nodes** giữ HDFS blocks và cần decommission/an toàn dữ liệu; không dùng thao tác scale-in nhanh của Task cho Core.
- **Gateway nodes** có thể chứa submission process/client config, phải kiểm tra sessions và tài nguyên local trước khi remove.
- **Spot/preemptible nodes** giảm giá nhưng có thể bị thu hồi; job cần checkpoint/retry, lưu durable output trên OSS.
- **ECS inventory** theo AZ/instance family có thể hết; khai báo candidate types phù hợp mà không phá RAM/IO requirements.

### 15.4 Dynamic allocation không đồng nghĩa auto scaling ECS

**Spark dynamic allocation** co giãn số executors **trong tài nguyên YARN/K8s sẵn có**; **EMR/ACK auto scaling** tạo hoặc xóa compute nodes, có độ trễ và quota riêng. Nếu Spark tăng executors lên 200 nhưng cluster chỉ đủ memory cho 40 containers, phần còn lại vẫn Pending. Cần phối hợp **job queue policy + executor limits + node autoscaling**, không bật hai công tắc rồi coi capacity là vô hạn.

## 16. Giám sát, logs, Spark History và chất lượng dữ liệu

### 16.1 Các bảng điều khiển cần có

| Nhóm | Metrics | Cảnh báo |
| --- | --- | --- |
| **Cluster health** | Master/Core/Task node count, disk/CPU/network | Master unavailable, DataNode missing blocks, node lost |
| **YARN** | Pending/Running applications, queue used vcores/memory | Queue saturation, applications stuck ACCEPTED |
| **Spark** | Failed jobs/stages/tasks, executor OOM, GC, shuffle spill | Error rate, p95 job duration, retry storm |
| **Storage** | OSS read/write errors, HDFS capacity/re-replication, small files | AccessDenied, 5xx, disk full, corrupt/missing blocks |
| **Catalog** | DLF/Hive metastore requests/errors, schema changes | Query fails, partition not found, stale metadata |
| **Pipeline** | Input/output row counts, null/dup ratio, data freshness | Missing business_date, broken invariant, late partitions |
| **Security** | RAM/ActionTrail role changes, Ranger denials, unusual job submitters | Privilege escalation, sensitive path accessed |
| **Cost** | ECS node-hours, EMR service-hours, OSS read/write, SLS/Workflow | Daily budget/compute waste, log volume spikes |

### 16.2 Log nơi nào?

- **YARN Application UI/CLI:** container stdout/stderr của MapReduce/Spark on YARN.
- **Spark UI/History Server:** DAG, SQL plan, executors, failed tasks, event logs.
- **EMR Services → Status/Configure/Logs:** daemon health, configuration history, component logs.
- **EMR Log Management + Simple Log Service (SLS):** tập trung log service và tìm kiếm; có phí log traffic/indexing/storage.
- **OSS/JindoFS persistent job logs:** tránh mất job history khi **pay-as-you-go cluster bị terminate**.
- **DataWorks/EMR Workflow:** run graph, dependencies, scheduling history và retries.

### 16.3 Lưu Spark/YARN logs khi cluster bị xóa

Tài liệu Alibaba Cloud cập nhật 06/2026 chỉ rõ **Hadoop job logs theo mặc định có thể nằm trên HDFS**. Với cluster pay-as-you-go bị release, logs cũng mất nếu không chuyển ra durable storage. Cần cấu hình **YARN remote application log directory**, **Spark event log directory** và **History Server** theo component config/version.

~~~properties
# Cấu hình khái niệm; đặt qua EMR Services → Configure
# hoặc configuration template được tài liệu version hỗ trợ.

# Spark:
spark.eventLog.enabled=true
spark.eventLog.dir=oss://YOUR_BUCKET/logs/spark-history/

# YARN (yarn-site.xml tương ứng):
yarn.nodemanager.remote-app-log-dir=oss://YOUR_BUCKET/logs/yarn-apps/
~~~

**Không paste dạng properties vào sai màn hình/tên key.** Một số EMR release dùng mapping tên config khác ở Console (ví dụ ConfigKey/ConfigValue), và History Server phải được cấu hình đọc cùng path. Bật OSS Log retention, tránh log secrets/PII và giới hạn quyền đọc logs.

### 16.4 SLS và EMR Doctor

**EMR Log Management** tích hợp **SLS** cho các components được hỗ trợ; kiểm tra actual log shipping status, retention và access policy. Các công cụ như **EMR Doctor** có thể giúp phân tích job/cluster performance, nhưng không thay Spark UI, storage metrics và application correctness checks. Nên gắn mỗi alert với **runbook và owner** thay vì chỉ tạo nhiều dashboards.

## 17. High availability, backup, disaster recovery và upgrade

### 17.1 HA ở nhiều tầng

| Tầng | Rủi ro | Bảo vệ khả dụng |
| --- | --- | --- |
| **EMR Master** | ResourceManager/NameNode/service endpoint unavailable | Chọn HA topology theo cluster type/version và AZ hỗ trợ |
| **YARN** | ApplicationMaster/container mất | Application/job retry, ResourceManager HA và queue controls |
| **Spark** | Executor chết hoặc bị thu hồi | Task/stage retry, durable checkpoints, bounded job retry |
| **HDFS** | DataNode disk lỗi, thiếu replica | Replication, block health monitoring, decommission trước scale-in |
| **OSS/OSS-HDFS** | Sai quyền, accidental delete, network/endpoint outage | Private access, versioning/lifecycle được kiểm chứng, backup/cross-region policies |
| **DLF/Hive metadata** | Catalog/Metastore unavailable hoặc schema sai | Backup/export metadata, controlled changes, HA service |
| **Scheduler** | DataWorks/Workflow outage làm thiếu kỳ ETL | Job state, deadline alerts và backfill thủ công/được tự động hóa |
| **Business output** | Job success nhưng dữ liệu sai | Validation, reconciliation và publish có phiên bản |

**HA không đồng nghĩa backup**. HDFS replication hoặc Spark task retries không cứu được một lệnh ghi đè sai toàn bộ table. Nếu data nằm OSS nhưng metadata/cấu hình key mất, cần restore catalog, IAM role và job code để ứng dụng đọc lại được.

### 17.2 RPO/RTO: từ input tới Gold

Giả sử doanh nghiệp đặt:

~~~text
RPO nguồn giao dịch: 15 phút
RPO pipeline Gold: 1 giờ
RTO tái tạo dashboard: 4 giờ

Backup/restore cần bao gồm:
  RDS canonical snapshot/binlog theo engine
  OSS raw/silver/gold, policy versioning và retention
  DLF/Hive schema/partition definitions
  Spark code/JAR, dependency versions và config
  Ranger/RAM policies, job schedule và data lineage
  Logs/checkpoint và runbook được lưu ngoài cluster tạm
~~~

Đây là **mục tiêu ví dụ của doanh nghiệp**, không phải SLA Alibaba Cloud. Khôi phục từ backup phải được thử trên **cluster/namespace lab khác**, xác minh **schema và business totals**, đo thời gian thực so với RPO/RTO.

### 17.3 Streaming checkpoint khác batch retry

Nếu chạy **Spark Structured Streaming** (ví dụ từ Kafka tới OSS), job cần **checkpoint directory bền vững**, offsets/state, sink idempotency và kế hoạch xử lý sau failover. Không xóa checkpoint chỉ để job “hết lỗi”: có thể khiến đọc lại dữ liệu cũ, bỏ lỡ sự kiện hoặc tạo output trùng. Với batch job theo ngày, dùng **input watermark/run_id/output partition version** và publish/retry có kiểm soát.

### 17.4 Nâng cấp version EMR/Spark

Không nâng cấp EMR release/Scala/JDK/Python/Spark/JindoSDK bằng cách tự thay hàng loạt JAR trên nodes production. Thay vào đó:

1. Đọc **release notes và compatibility matrix** cho release mục tiêu.
2. Kiểm tra các components bắt buộc, Spark SQL functions, UDFs, Iceberg/Hudi/Paimon, catalog và connectors.
3. Xây cluster **staging hoặc clone** nếu tính năng hỗ trợ, chạy replay dataset có golden results.
4. So sánh job duration, shuffle, output row count/amount và SQL physical plans.
5. Kiểm tra migration metadata/config/authorization, IAM và OSS path.
6. Lên change window, rollback path và backup trước khi cutover.
7. Theo dõi business SLA sau chuyển đổi; chỉ xóa cluster cũ khi đã xác minh job history/backup và chi phí.

**Version nâng cấp** có thể thay optimizer, default settings, Python UDF behavior và connectors; “job chạy xanh” vẫn cần đối soát kết quả.

## 18. Tối ưu chi phí EMR và các dịch vụ liên quan

### 18.1 EMR on ECS có những khoản nào?

Tài liệu Alibaba Cloud về EMR on ECS (2026) tách hai hạng mục lớn: **EMR service fee** và **ECS instance fee**. Ngoài ra còn **OSS, DLF, EMR Workflow, EBS/ESSD data disks, SLS, NAT/EIP và network traffic** tùy kiến trúc. Subscription trả theo kỳ; pay-as-you-go được đo theo thời gian sử dụng thực, kết toán theo chu kỳ theo tài liệu billing. **Không có job đang chạy không đồng nghĩa cluster không mất tiền**.

| Khoản | Động lực chi phí | Cách kiểm soát |
| --- | --- | --- |
| EMR service | Node/cluster management theo hình thức tính phí | Chọn deployment hợp lý, release cluster không dùng |
| ECS Master/Core | Nodes chạy nền liên tục, disk/storage | Sizing đúng, HA theo SLO, cân nhắc OSS decoupling |
| ECS Task | Executor capacity trong giờ batch | Time/load-based scaling, quotas, Spark tuning |
| OSS/OSS-HDFS | Dung lượng, requests, transfer, lifecycle | Parquet, partition pruning, compaction, retention |
| DLF/metastore | Catalog/metadata request/storage theo gói | Loại tables không dùng, tối ưu catalog operations |
| DataWorks/EMR Workflow | Resource groups, schedules và integrations | Chọn gói và concurrency đúng workload |
| Log Service (SLS) | Log write/index/storage và retention | Chọn log level, redact PII, retention theo SLO |
| Network | Cross-AZ/cross-region, Internet egress, NAT | Đặt compute gần OSS/DB, dùng private endpoints |
| Backup/DR | OSS snapshots/copies/retention/restore | Policy phù hợp RPO/RTO, không xóa bảo vệ để rẻ |

**Cẩn trọng với Core scale-in:** nếu HDFS giữ dữ liệu, việc giảm vài node để tiết kiệm phí có thể tạo rủi ro mất data lớn hơn khoản tiết kiệm. **Task** là nhóm thường dễ điều chỉnh hơn.

### 18.2 Ví dụ dự toán capacity

Giả sử một ETL chạy **2 giờ/ngày**, cần **4 Task ECS nodes** trong lúc chạy, mỗi node **8 vCPU**:

~~~text
Task node-hours/ngày:
  4 nodes × 2 giờ = 8 node-hours

Task vCPU-hours/ngày:
  4 nodes × 8 vCPU × 2 giờ = 64 vCPU-hours

Trong 30 ngày:
  8 × 30 = 240 Task node-hours
  64 × 30 = 1.920 Task vCPU-hours

Chưa tính:
  Master/Core luôn chạy, thời gian warmup/scale-down,
  EMR service fee, data disks, OSS, DLF, logs và network.
~~~

Đây **không phải giá USD**. Không thể lấy vCPU-hour của Spark executor nhân ngay với một đơn giá ECS nếu node instance class, giờ nhàn rỗi và EMR service fee khác nhau.

### 18.3 So sánh ba lựa chọn cho job 2 giờ/ngày

- **EMR on ECS:** trả phí Master/Core ngoài khung batch nếu giữ cluster luôn hoạt động; dùng Task auto scaling để giảm compute nhưng không xóa hết baseline.
- **EMR on ACK:** có thể tận dụng idle ACK node pool, nhưng phải tính cost của ACK management, nodes, scheduling contention và log/OSS.
- **Serverless Spark:** không cần duy trì YARN/HDFS nodes, nhưng tính phí compute resource/job/queue theo chính sách sản phẩm; kiểm tra startup delay, resource quotas, edition và giá vùng.

**Không tuyên bố serverless luôn rẻ nhất.** Với workload chạy ổn định 24/7, reserved/on-prem-like capacity có thể có unit economics khác. Với batch rất thưa, chi phí giữ Master/Core trong EMR on ECS có thể chiếm tỷ trọng lớn. So sánh **cùng dữ liệu, engine compatibility, SLO, kết quả và thời gian quan sát**.

### 18.4 Chỉ số unit economics

~~~text
Cost_per_successful_TB =
  (Compute + EMR service + IO/storage + logs + scheduling + network)
  / TB input hợp lệ đã được xử lý và publish đúng

Cost_per_quality_passed_partition =
  Tổng phí cho batch window
  / Số partitions được đối soát và publish thành công
~~~

Theo dõi cả **job retries, wasted scans, shuffle spill và small files**, vì một pipeline chạy 3 lần trước khi thành công có thể tốn nhiều lần phí mà bảng dashboard cuối vẫn chỉ hiện một ngày.

## 19. Bài thực hành tổng hợp: xây data lake ETL có kiểm chứng

**Bối cảnh:** nền tảng bán hàng dùng ECS/ACK cho orders-api, RDS cho giao dịch, OSS cho raw/curated data, EMR để phân tích doanh thu. Mục tiêu là một pipeline có evidence ở cả **data, compute, security, metrics và cost**.

### 19.1 Phần A — Thiết kế

1. Ghi workload: input **1 GB/ngày**, tăng dần tới 1 TB/ngày, chạy sau 01:00 giờ Việt Nam, SLO publish trước 03:00.
2. Chọn **EMR on ECS DataLake**, **on ACK** hoặc **Serverless Spark**; nêu tại sao phù hợp đội vận hành.
3. Thiết kế **VPC/vSwitch/private OSS**, source/sink buckets, data zones và metadata catalog.
4. Nếu dùng EMR on ECS, chọn Master/Core/Task và làm rõ chỗ nào chứa **durable data**, chỗ nào chỉ chứa compute.
5. Tạo budget/retention/monitoring checklist trước khi bật tài nguyên.

### 19.2 Phần B — Tạo cluster và kiểm tra quyền

6. Với tài khoản lab có quyền, tạo **DataLake cluster** theo mục 7, ghi lại version, services, VPC và node groups.
7. Test **Hadoop FileSystem access** tới OSS/HDFS; kiểm tra quyền cho đúng prefix.
8. Xác minh Spark/Hadoop clients và YARN nodes/queues; không sử dụng root/OSS AccessKey dài hạn.
9. Bật Spark/YARN history logs trên OSS hoặc SLS theo config tương thích.

### 19.3 Phần C — PySpark ETL

10. Upload CSV mẫu từ mục 8.1 vào bucket riêng của lab.
11. Gửi **daily_orders.py** bằng **spark-submit cluster mode**, chọn resources phù hợp lab.
12. Lưu Application ID, Spark job/stage metrics, input/output row count và checksum/sum.
13. Đọc Parquet output, xác minh doanh thu ngày 28/11/2026 = **500.000 VND**.
14. Chèn một dòng amount âm hoặc status lạ; quan sát **validation failure** và kiểm tra không publish Gold sai.
15. Mô phỏng một lần chạy lại cùng business_date: có chặn overwrite và chiến lược staging/retry không?

### 19.4 Phần D — Vận hành và scaling

16. Tạo simulated load 5–10 GB (trong budget), tăng số files/partitions; xem Spark UI về bytes input, shuffle, spill, task skew.
17. So job time với **spark.sql.shuffle.partitions** thấp/cao hơn và AQE bật/tắt theo phiên bản.
18. Kiểm tra **YARN pending containers** rồi thay Task node policy có kiểm soát nếu lab hỗ trợ.
19. Đặt alert job fail hoặc data freshness vượt SLA; không chỉ alert ECS CPU.
20. Tính **node-hours, OSS read/write và log bytes**, tránh dùng dữ liệu lab suy ra giá production trực tiếp.

### 19.5 Phần E — Khôi phục và dọn dẹp

21. Tải/đọc Spark event log hoặc YARN logs từ OSS sau khi job hoàn thành.
22. Tạo runbook restore từ Bronze và schema/metastore, thử reprocess một partition.
23. Dọn các staging paths, dữ liệu thử, resource groups, snapshots theo approval; **release cluster pay-as-you-go** khi kết thúc để tránh hóa đơn.
24. Lưu báo cáo với **workload profile, kiến trúc, lệnh/config, Application ID, metrics, policy review, cost và runbook**.

### 19.6 Rubric kiểm tra

| Tiêu chí | PASS khi |
| --- | --- |
| Thiết kế | Chọn hình thức EMR có rationale về operation/cost |
| Data correctness | Output đúng, kiểm tra duplicate/invalid/late events |
| Security | Không dùng public endpoint hoặc AccessKey trong code; quyền OSS hẹp |
| Operations | Có logs bền vững, metrics, alert và job ID |
| Recovery | Re-run/backfill không nhân đôi output hay xóa data gốc |
| Cost | Có baseline Master/Core/Task và chi phí liên quan |

## 20. Runbook xử lý sự cố

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| EMR cluster không tạo được | ECS inventory, quota, vSwitch IP, RAM role | Quota, AZ, instance candidates, deployment events |
| Component Spark/YARN unhealthy | Daemon crash/config mismatch, thiếu memory/disk | EMR Services status, daemon logs, configs |
| Job **ACCEPTED/PENDING** lâu | YARN queue resource, node exhaustion | RM UI/queue metrics, NodeManager resources |
| Job bị **KILLED** hoặc failed khi scale-in | Task bị thu hồi, preemption, resource pressure | Scaling history, YARN diagnostics, retry policy |
| Spark **ExecutorLostFailure** | OOM, node lost, network, disk I/O | Executor logs, GC/heap, ECS health |
| Spark driver OOM | collect/toPandas lớn, metadata/task explosion | Driver logs, input sizes, partition count |
| Shuffle spill nặng | Too many rows per partition, skew, memory | Spark stage metrics, skewed keys, AQE |
| Job rất nhiều tasks/file nhỏ | Nhiều tiny OSS objects/partitions | Input file sizes, compaction, partition pruning |
| OSS **AccessDenied** | Role thiếu Get/List/Put hoặc temporary staging permissions | RAM role, Ranger/OSS policy, bucket prefix |
| DLF/Hive table not found | Catalog config/schema partition missing | DLF/HMS endpoint, table definition, grants |
| Data thiếu sau job FINISHED | Filter, late events, output staged/partial, wrong business_date | Data quality checks, job parameters, output path |
| Spark History không có job cũ | EventLog chưa bật hoặc path không bền vững | spark.eventLog.dir, History Server config, OSS permissions |
| HDFS block missing/under-replicated | DataNode/disk failure, Core removed quá sớm | NameNode metrics, replication, decommission history |
| Spark on ACK Pods Pending | Namespace quota, resource requests/taints, image pull | kubectl describe, scheduler events, node pools |
| Serverless Spark task bị reject | Workspace permission, resource queue, version mismatch | Workspace roles, run records, engine/JAR compatibility |
| SLS bill tăng mạnh | Log verbosity/retention, debug spam | SLS ingest/index/retention, log filters |
| Data lake bill tăng | Repeated scans, retry storm, inefficient table layout | OSS requests, Spark jobs, small files, cost dashboard |

### 20.1 Lệnh chẩn đoán chỉ đọc trên ECS

~~~bash
# Trên EMR Gateway/Master đã được ủy quyền.
yarn node -list
yarn application -list -appStates ALL
yarn queue -status default
hadoop dfsadmin -report
hadoop fs -du -h oss://YOUR_BUCKET/gold/

# Xem ứng dụng cụ thể (thay Application ID thực).
yarn application -status application_EXAMPLE_ID
yarn logs -applicationId application_EXAMPLE_ID
~~~

**Lệnh yarn queue -status default** chỉ áp dụng khi queue tên **default** tồn tại và CLI được cài theo Hadoop release; thay tên nếu dùng multi-tenant queues. **hadoop dfsadmin -report** kiểm tra HDFS trong cluster có HDFS service, không báo tình trạng OSS objects.

### 20.2 Cây điều tra có thứ tự

~~~text
Account / Region / EMR cluster ID / Product version / Job ID
  ↓
Cluster service state + VPC/RAM/OSS access
  ↓
Scheduler queue: Pending hay Running?
  ↓
Driver/executor logs + Spark stages + shuffle/disk/memory
  ↓
Source paths / schema / DLF metadata / partitions
  ↓
Data quality: row counts, duplicates, business totals
  ↓
Retry/idempotency / restore / publish / alerts
  ↓
Cost impact và incident report
~~~

**Không phản xạ tăng toàn bộ cluster lên gấp đôi khi một task bị skew**, không cấp AdministratorAccess để bỏ qua lỗi OSS, và không xóa checkpoint/data prefix khi chưa hiểu job semantics. Xác định lỗi nằm ở **data, compute, IAM, storage hay scheduling** trước khi đổi cấu hình.

## 21. Bài tập tình huống và đáp án định hướng

### Tình huống A — EMR on ECS hay Serverless Spark?

Một đội chỉ có **hai jobs Spark SQL mỗi đêm**, mỗi job chạy khoảng 45 phút. Không dùng HDFS, Hadoop MapReduce hoặc dịch vụ Hadoop khác; dữ liệu nguồn/đích đều trên OSS.

1. Ứng viên nào giảm chi phí vận hành hạ tầng nhất?
2. Lợi ích nào của EMR on ECS không được tận dụng trong trường hợp này?
3. Nếu mỗi job cần JAR Scala binary khác, cần kiểm tra điều gì ở Serverless Spark?
4. Tại sao vẫn phải thiết lập IAM, observability, dữ liệu đầu ra và retry policy?
5. So sánh hóa đơn theo **compute duration + baseline nodes + logs + data storage**, không chỉ giá Spark CPU.

**Gợi ý:** đánh giá **EMR Serverless Spark** trước vì compute gián đoạn, ít cần Hadoop daemons. EMR on ECS vẫn hợp lý nếu có cluster dùng chung đủ tải hoặc các yêu cầu đặc thù được chứng minh.

### Tình huống B — Một Spark job chậm gấp 10 sau khi thêm customer lớn

Spark groupBy(customer_id) trên dữ liệu giao dịch, một customer mới chiếm 70% events. Cluster có CPU còn dư nhưng job bị kẹt một stage rất lâu, spill ra disk.

1. Đây có thể là thiếu nodes, data skew hay lỗi IAM?
2. Spark UI nào giúp xác định?
3. Đề xuất AQE skew optimization, salting và pre-aggregation.
4. Vì sao tăng số executors không nhất thiết giải quyết một partition quá lớn?
5. Cần kiểm tra tổng tiền như thế nào sau khi biến đổi chiến lược aggregate?

**Gợi ý:** xem task duration distribution, shuffle spill, partition sizes; sửa key distribution và đối soát totals trước khi scale resources.

### Tình huống C — Xóa cluster pay-as-you-go rồi mất logs

Một Spark ETL chạy cuối tuần, nhóm tắt/release cluster vào sáng hôm sau để tiết kiệm chi phí. Thứ Hai có lỗi nghiệp vụ nhưng không còn YARN logs.

1. Vì sao job logs đặt ở HDFS có thể mất?
2. Cấu hình nào giúp giữ **YARN remote app logs** và **Spark event logs** trên OSS?
3. Spark History Server cần trỏ đến đâu khi tạo cluster mới?
4. Phải xử lý secrets/PII trong log như thế nào?
5. Lưu OSS logs có chi phí nào?

**Gợi ý:** logs bền vững ở **OSS/SLS** độc lập cluster; cấu hình History Server đọc cùng đường sự kiện, kiểm tra IAM và retention.

### Tình huống D — Scale-in sai Core nodes

Một cluster dùng HDFS lưu raw data 30 ngày. Để giảm phí, đội giảm Core từ 6 xuống 2 nodes ngay khi hết giờ batch.

1. Vì sao giảm Core nguy hiểm hơn giảm Task?
2. NameNode/DataNodes và replication ảnh hưởng thế nào?
3. Quy trình decommission/kiểm tra free capacity ra sao?
4. Nếu chuyển raw data sang OSS/OSS-HDFS, điều gì có thể tách khỏi compute?
5. Shuffle/temp files vẫn cần gì ở node đang chạy?

**Gợi ý:** HDFS blocks có thể nằm trên Core disks; cần decommission và đảm bảo replication/capacity. OSS giúp durable storage độc lập hơn nhưng không xóa nhu cầu local shuffle disk.

### Tình huống E — DataWorks task thành công nhưng dashboard sai

Hàng ngày DataWorks gọi Spark để xuất Gold. Job ngày 28/11/2026 báo FINISHED nhưng revenue 550.000 VND thay vì 500.000 VND vì trùng một record PAID 50.000.

1. Vì sao **countDistinct order_id** không tự bảo đảm **sum(amount)** đúng?
2. Đề xuất cách deduplicate theo source version/transaction ID trước aggregation.
3. Có nên ghi output trực tiếp overwrite cùng path trong OSS không?
4. Tổ chức staging/validation/publish theo run_id và lakehouse table format như thế nào?
5. Alert dựa trên job status đã đủ chưa?

**Gợi ý:** cần idempotent source ingestion, chống duplicate chính xác trước sum, reconciliation với RDS canonical và **last_successful_partition**.

### Tình huống F — Spark on ACK làm ảnh hưởng orders-api

ACK cluster chạy các ứng dụng API và Spark ETL. Khi job Spark bắt đầu lúc 01:00, orders-api Pod Pending, ALB báo 5xx do thiếu available Pods.

1. Phân biệt vấn đề ở **Spark scheduler** và **Kubernetes scheduler**.
2. Dùng namespaces, quotas, priorities, affinity và node pools thế nào?
3. Trường hợp nào dùng ECI/virtual nodes hữu ích?
4. Vì sao Kubernetes HPA và Spark dynamic allocation không tạo ra resources ngay lập tức?
5. Chọn EMR on ACK hay Serverless Spark để giảm contention?

**Gợi ý:** cô lập online/offline resource budgets và bảo vệ API SLO. Có thể chuyển Spark sang capacity riêng/Serverless, nhưng phải so chi phí thực.

### Tình huống G — Quyền OSS AccessDenied

Sau khi bật Ranger, một analyst không thể đọc OSS Gold trong EMR dù RAM instance role có OSS Read access.

1. Kiểm tra thứ tự **Ranger policy**, user mapping, instance IAM role, OSS bucket policy, VPC và path.
2. Tại sao cấp thêm OSS FullAccess không phải giải pháp đúng?
3. Nếu cluster hỗ trợ RAM mapping, điều gì cần có trong AssumeRole trust và identity mapping?
4. Tại sao cần kiểm tra version của EMR/Ranger-plugin?
5. Làm sao thử positive/negative permission tests?

**Gợi ý:** cloud IAM và data-engine Ranger policy đều có thể từ chối; sử dụng least privilege, kiểm thử đúng người dùng thực thay vì root.

### Tình huống H — Dự toán chi phí 30 ngày

Một nhóm có 4 Task nodes loại 8 vCPU, chạy 2 giờ/ngày, trong 30 ngày; Master/Core luôn hoạt động.

1. Tính node-hours và vCPU-hours của riêng Task group.
2. Nêu vì sao đây không phải số tiền phải trả cuối.
3. Liệt kê ít nhất 6 chi phí khác cần cộng.
4. Nếu có 5 lần job retry tăng tổng runtime 10%, cần cập nhật cost model thế nào?
5. So kịch bản EMR on ECS với Serverless Spark theo unit economics nào?

**Gợi ý:** **240 Task node-hours**, **1.920 Task vCPU-hours** trong kịch bản lý tưởng, chưa tính idle/warmup và các tài nguyên khác. So **cost/successfully processed TB** sau data quality PASS.

## 22. Những ngộ nhận cần tránh

| Ngộ nhận | Giải thích đúng |
| --- | --- |
| “EMR là một hệ thống database.” | EMR là nền tảng quản lý/tổ chức compute và ecosystem dữ liệu; storage/catalog tách biệt |
| “Spark là Hadoop MapReduce.” | Spark có DAG engine riêng, có thể chạy trên YARN/Kubernetes |
| “EMR on ECS hoàn toàn không cần vận hành.” | Semi-managed; vẫn phải tuning, capacity, monitoring, security |
| “EMR on ACK tự mang sẵn một Kubernetes cluster mới.” | Cần ACK cluster đã tồn tại hoặc được chuẩn bị trước theo hướng dẫn |
| “Serverless Spark không cần nghĩ tới quota và chi phí.” | Vẫn có workspace roles, queues, resources, dependencies và billing |
| “Core và Task nodes xóa như nhau.” | Core có thể giữ HDFS data; Task chủ yếu compute |
| “Tăng YARN nodes sẽ giảm mọi job latency.” | Bottleneck có thể ở skew, OSS, metadata, UDF hoặc quá nhiều small files |
| “Spark dynamic allocation chính là ECS autoscaling.” | Một bên quản lý executors; bên kia cấp nodes |
| “Dữ liệu ở OSS đồng nghĩa ứng dụng có quyền đọc.” | Vẫn cần RAM/OSS bucket policy, Ranger và network |
| “HDFS replication là backup.” | Accidental delete có thể lan tới các replicas |
| “OSS rename một thư mục lớn là atomic như HDFS.” | Object storage có semantics/cost khác, cần publish đúng |
| “Mọi CSV hoặc Parquet đều đã là Iceberg table.” | Table format có metadata/transaction/snapshot riêng |
| “Job Spark FINISHED nghĩa dữ liệu doanh thu đúng.” | Cần đối soát, dedup, checksums và business quality |
| “Chạy retry job nghĩa là ghi đè kết quả cũ là an toàn.” | Có thể duplicate hoặc partial output; cần idempotent publish |
| “Đã có SLS thì không cần Spark event logs.” | Log message và Spark History/stage metrics phục vụ mục đích khác |
| “Dùng public IP Master để tiện debug không gây rủi ro.” | Exposes Hadoop/Spark web services và credential surfaces |
| “Bật Ranger là mọi user tự có RAM role riêng.” | User-level mapping còn phụ thuộc EMR version, config và AssumeRole |
| “Chọn Spot nodes sẽ luôn rẻ mà không đổi kết quả.” | Spot có thể bị thu hồi; cần retry/checkpoint và đo churn |
| “Ngừng chạy jobs sẽ ngừng phí cluster.” | Master/Core và EMR/ECS resources vẫn có thể tính phí |

## 23. Checklist trước khi production

- [ ] Đã phân loại workload: Spark-only batch, Hadoop ecosystem, interactive SQL, streaming; chọn đúng **EMR on ECS/ACK/Serverless**.
- [ ] EMR product version, Spark/Scala/Python/JDK, JindoSDK, Iceberg/Hudi/Paimon và DLF compatibility được kiểm tra.
- [ ] Đã xác định **source of truth, OSS lake zones, format, metadata catalog, retention và data ownership**.
- [ ] Đã chọn DataLake cluster (thay vì Hadoop legacy) khi xây hệ mới trên EMR on ECS, trừ khi có lý do khác.
- [ ] VPC, vSwitch, private endpoints, security groups, IAM roles và quotas đạt yêu cầu.
- [ ] Master HA, Core/HDFS replication và Task scaling đã xét theo business SLO.
- [ ] Không giữ durable data chỉ trên Task/local files bị xóa khi cluster release.
- [ ] Chỉ cấp **least privilege** OSS/DLF/HMS/RDS; Ranger và RAM mapping đúng version và người dùng.
- [ ] Spark job có input/schema validation, dedup, date parameters, reconciliation và deterministic output.
- [ ] Không dùng collect/toPandas trên dataset lớn; có Spark UI performance baseline.
- [ ] Đã kiểm tra skew, shuffle spill, memory overhead, small files, partition pruning và AQE.
- [ ] DataWorks/EMR Workflow dependencies, retries, backfill, alerts, SLA và owner được cấu hình.
- [ ] Với scheduled Spark on YARN, đã cấu hình **cluster deploy mode** theo yêu cầu.
- [ ] Job logs/Spark event logs được lưu bền vững vào OSS/SLS, retention được quy định.
- [ ] DLF/Hive schema, code artifacts, configs, policies và checkpoint đã có backup/rebuild plan.
- [ ] Đã thử failover, lost executor, permission denied, partial output và restore trên lab.
- [ ] Auto scaling rule và CloudMonitor alarms do EMR tạo không bị sửa/xóa vô ý.
- [ ] Có lifecycle/scale-in strategy phân biệt Core, Task, Gateway và Spot.
- [ ] Có unit economics: cost/successfully processed TB, ECS node-hours, EMR fee, OSS/DLF/SLS/Workflow.
- [ ] Có alerts cho job failure **và** data quality/freshness; dashboard service health không đủ.
- [ ] Dùng tags/resource groups, cost budget và cleanup plan; không để cluster lab chạy quên qua cuối tuần.

## 24. Tài liệu Alibaba Cloud chính thức

Các tài liệu dưới đây được đối chiếu theo trang Alibaba Cloud đến **tháng 11/2026**. Định mức/giá/quy trình có thể khác giữa account, region, release và edition; xem trang chi tiết tương ứng trước khi thay đổi production.

### Tổng quan và chọn hình thức triển khai

- [What is E-MapReduce (EMR)](https://www.alibabacloud.com/help/en/emr/product-introduction-1) — ba mô hình và ranh giới semi-managed/fully-managed.
- [Choose a deployment option](https://www.alibabacloud.com/help/en/emr/product-form-selection) — EMR on ECS, EMR on ACK, Serverless Spark.
- [What is EMR on ECS](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/product-overview/what-is-e-mapreduce-on-ecs) — kiến trúc, OSS-HDFS/JindoCache và billing.
- [Get started with EMR](https://www.alibabacloud.com/help/en/emr/getting-started-emr) — hướng dẫn các deployment forms.
- [Choose a business scenario](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/select-a-business-scenario) — DataLake, DataFlow, OLAP, DataServing, Custom.

### Cluster và Spark/Hadoop jobs

- [Create an EMR on ECS cluster](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/create-a-cluster-on-the-emr-on-ecs-page) — nodes, HA, VPC, service selection và autoscaling.
- [Manage EMR node groups](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/manage-node-groups) — Core/Task groups, disks và instance types.
- [Submit jobs through DataWorks](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/submit-jobs-through-alibaba-cloud-dataworks) — EMR Spark node, YARN cluster mode và lineage.
- [Edit and run EMR jobs](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/edit-jobs) — job launcher và resource calculation.
- [Create EMR on ACK and run jobs](https://www.alibabacloud.com/help/en/emr/emr-on-ack/getting-started/quick-start-for-emr-on-ack) — ACK prerequisite và Spark job.
- [View EMR on ACK jobs](https://www.alibabacloud.com/help/en/emr/emr-on-ack/user-guide/view-jobs) — job states/resources/UI links.
- [Serverless Spark Submit quick start](https://www.alibabacloud.com/help/en/emr/emr-serverless-spark/getting-started/getting-started-with-the-development-of-spark-submit) — workspace, compatible JAR và engine.
- [Serverless Spark CLI submission](https://www.alibabacloud.com/help/en/emr/emr-serverless-spark/use-cases/use-the-spark-submit-cli-to-submit-spark-tasks) — credentials/workspace roles và spark-submit tool.

### Storage, metadata và security

- [OSS/OSS-HDFS overview](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/oss-or-oss-hdfs/) — HDFS-compatible OSS-HDFS, JindoSDK và storage caveats.
- [Hadoop Shell with OSS/OSS-HDFS](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/use-hadoop-shell-commands-to-access-oss-or-oss-hdfs) — endpoint format và commands.
- [OSS and OSS-HDFS authorization](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/grant-permissions-to-access-oss-or-oss-hdfs) — least-privilege RAM.
- [Ranger policy for OSS/OSS-HDFS](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/enable-oss-oss-hdfs-in-ranger-and-configure-related-permissions) — plugin/version support.
- [RAM mapping for OSS/OSS-HDFS](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/enable-ram-mapping-when-configuring-oss-oss-hdfs-access) — users mapped to RAM roles.

### Scaling, logs và chi phí

- [Configure Hadoop cluster auto scaling](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/configure-auto-scaling-only-for-hadoop-clusters) — **Hadoop-only scope**, Task groups và CloudMonitor rules.
- [Scale in an EMR cluster](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/scale-in-a-cluster-1) — node-type/version constraints.
- [View auto scaling activities](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/view-auto-scaling-records) — scaling events/trends.
- [Store YARN and Spark logs in OSS](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/store-the-logs-of-yarn-mapreduce-and-spark-jobs) — durable log paths.
- [Manage logs and SLS integration](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/manage-logs) — service log shipping/charges.
- [EMR on ECS billable items](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/product-overview/billable-items) — EMR service + ECS và related services.
- [EMR pay-as-you-go](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/product-overview/pay-by-volume) — billing duration và release behavior.
