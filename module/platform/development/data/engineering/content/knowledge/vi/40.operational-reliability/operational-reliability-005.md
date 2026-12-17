# Thiết lập backup, phục hồi và mục tiêu RPO, RTO

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **Recovery Point Objective (RPO)**, **Recovery Time Objective (RTO)**, điểm khôi phục thực tế và thời gian khôi phục thực tế bằng mốc thời gian, không nhầm với lịch backup hoặc thời gian khởi động một job.
2. Xác định **phạm vi khôi phục của một data product** bao gồm nguồn, CDC, pipeline, kho dữ liệu/lakehouse, catalog, metadata, quyền, mã triển khai và đầu ra mà người dùng đang đọc.
3. Lựa chọn chính sách backup, replication, snapshot, log replay và kiểm thử phục hồi phù hợp từng thành phần và rủi ro; phân biệt **time travel** với một bản backup độc lập.
4. Thiết kế quy trình phục hồi có thứ tự, tránh mất/lặp dữ liệu khi replay streaming, tránh phục hồi mã lỗi và ngăn snapshot cũ tái đưa dữ liệu đã bị xóa theo chính sách riêng tư.
5. Lập **ngân sách RPO/RTO** có khả năng kiểm chứng, phân vai thực thi và ghi lại bằng chứng từ các lần diễn tập.
6. Điều tra tình huống mất dữ liệu/gián đoạn, tính RPO/RTO đạt được và đề xuất cải tiến khi không đạt mục tiêu.

Trong module **DATA_ENGINEERING**, kho dữ liệu và kiến trúc lakehouse kết nối nguồn nghiệp vụ, batch/stream ingestion, Spark/dbt, điều phối, kiểm thử chất lượng, lineage và DataOps. Nếu một bảng Gold biến mất hoặc một pipeline ghi sai số liệu, việc “còn một bản backup” chỉ có giá trị khi nhóm vận hành **có thể khôi phục được một kết quả đúng, đủ mới, truy vấn được và có bằng chứng** trong giới hạn thời gian đã thỏa thuận.

## 1. Phục hồi cái gì và cho ai?

Giả sử một dashboard sử dụng bảng **gold.booking_daily**, được tạo từ các sự kiện đặt thuê. Phần có thể mất không chỉ là bảng Gold:

~~~mermaid
flowchart LR
    S["Ứng dụng nghiệp vụ<br/>Database / API"] --> C["CDC / Event stream"]
    C --> B[("Bronze<br/>Raw data")]
    B --> V[("Silver<br/>Chuẩn hóa")]
    V --> G[("Gold<br/>Booking metrics")]
    G --> BI["SQL endpoint / BI"]
    O["Orchestrator + checkpoint"] -. "điều phối" .-> C
    O -. "điều phối" .-> G
    M["Git + artifacts + config"] -. "mã đã triển khai" .-> O
    K["Catalog + IAM + secrets"] -. "metadata và quyền" .-> G
    K -. "quyền truy vấn" .-> BI
~~~

Nếu khôi phục được file Gold nhưng catalog không nhận bảng, service account mất quyền đọc, lịch chạy vẫn dùng code lỗi hoặc dashboard cache giữ số cũ thì **dịch vụ dữ liệu chưa thực sự được khôi phục**.

Vì vậy, phải chọn một **ranh giới dịch vụ (recovery scope)** trước khi nói về RPO/RTO. Ví dụ:

> Dịch vụ được khôi phục khi các truy vấn đã duyệt trên gold.booking_daily chạy thành công, schema/metric đúng, dữ liệu đạt ngưỡng mới tối thiểu theo hợp đồng, nguồn có thể tiếp tục nạp mà không bỏ/lặp sự kiện, và người dùng được thông báo rằng bảng đã sẵn sàng.

Định nghĩa trên có thể khác cho dashboard theo ngày và pipeline chống gian lận gần thời gian thực. Không có **một** RPO/RTO chung phù hợp cho mọi asset trong một nền tảng dữ liệu.

### 1.1. Phân biệt trạng thái khôi phục

| Trạng thái | Điều đạt được | Chưa thể kết luận |
| --- | --- | --- |
| **Backup available** | Có artifact/snapshot được lưu | Backup còn toàn vẹn, có khóa giải mã và restore được |
| **Storage restored** | Tập dữ liệu/volume tồn tại sau phục hồi | Dataset đúng, catalog và quyền đã sẵn sàng |
| **Pipeline operational** | Job có thể chạy lại và commit | Không có mất/lặp record, metric có đúng không |
| **Data product validated** | Kiểm thử dữ liệu, quyền và truy vấn consumer đạt | Toàn bộ downstream/export đã đồng bộ chưa |
| **Service recovered** | Người dùng được phục vụ theo tiêu chí khôi phục đã thống nhất | Các tác vụ hậu kiểm dài hạn đã hoàn tất hay chưa |

Trong các thỏa thuận vận hành, phải nói rõ trạng thái nào là **điểm dừng đồng hồ RTO**. Nếu một dashboard không được truy vấn đến khi cache refresh xong, không thể coi chỉ việc Spark khởi động thành công là phục hồi hoàn tất.

## 2. RPO và RTO: định nghĩa, công thức, ví dụ

**RPO – Recovery Point Objective:** mức mất dữ liệu tối đa **có thể chấp nhận**, thường biểu diễn bằng khoảng thời gian. RPO trả lời: *“Nếu xảy ra sự cố, trạng thái dữ liệu có thể phải lùi tối đa bao lâu so với thời điểm sự cố?”*

**RTO – Recovery Time Objective:** khoảng thời gian gián đoạn dịch vụ tối đa **có thể chấp nhận** từ mốc sự cố đã quy ước đến khi dịch vụ phục hồi theo tiêu chí đã thỏa thuận. RTO trả lời: *“Mất bao lâu để dịch vụ có thể dùng lại?”*

Đối với tình huống phục hồi theo thời điểm:

\[
\text{Mất dữ liệu theo thời gian (thực tế)} =
t_{\text{failure}}-t_{\text{latest recoverable consistent point}}
\]

\[
\text{Thời gian phục hồi (thực tế)} =
t_{\text{service validated}}-t_{\text{service interruption}}
\]

Đây là **cách đo minh họa** cho một kịch bản sự cố. Hệ thống nhiều nguồn cần định nghĩa thêm mốc và cách đánh giá trên từng luồng; không thể lấy timestamp lớn nhất của một bảng rồi khẳng định toàn bộ hệ thống khôi phục nhất quán đến thời điểm đó.

### 2.1. Ví dụ hai đồng hồ khác nhau

Tất cả mốc dưới đây dùng **UTC** để tránh nhầm múi giờ:

| Mốc | Thời điểm |
| --- | --- |
| Snapshot đầy đủ gần nhất | 10:00 |
| Log CDC/WAL liên tục và đã bảo vệ, replay được đến | 10:18 |
| Hệ thống ngừng phục vụ vì sự cố | 10:20 |
| Đã restore, replay, xác minh dữ liệu và mở lại truy vấn | 11:05 |

Giả định snapshot 10:00 và log liên tục đến 10:18 có thể kết hợp thành **một điểm phục hồi nhất quán**, không có khoảng trống và dữ liệu 10:18–10:20 thực sự không thể phục hồi từ nguồn khác.

- **Mất dữ liệu thực tế theo mốc phục hồi:** 10:20 − 10:18 = **2 phút**.
- **Thời gian gián đoạn thực tế:** 11:05 − 10:20 = **45 phút**.
- Nếu mục tiêu là **RPO ≤ 5 phút, RTO ≤ 60 phút** thì diễn tập này **đạt cả hai**.

Một lịch “snapshot mỗi 60 phút” không chứng minh RPO = 60 phút trong mọi trường hợp. RPO có thể thấp hơn nếu có log replay đầy đủ; ngược lại có thể tệ hơn nếu snapshot/log bị hỏng, log hết retention hoặc khôi phục không đọc được khóa mã hóa.

### 2.2. Những đại lượng dễ nhầm

| Đại lượng | Đo gì? | Không được nhầm với |
| --- | --- | --- |
| **RPO** | Giới hạn lùi dữ liệu có thể chấp nhận | Khoảng cách giữa hai lần backup đã cấu hình |
| **RTO** | Giới hạn thời gian dịch vụ không dùng được | Thời gian chạy lệnh restore storage đơn thuần |
| **Actual recovery point** | Snapshot/offset/transaction cuối cùng khôi phục được và đã kiểm chứng | “Latest” của log mà chưa replay thử |
| **Actual recovery time** | Thời gian đến khi đạt tiêu chí service recovered | Thời gian máy/cluster khởi động |
| **SLO freshness** | Dữ liệu đến người dùng trễ bao lâu so với sự kiện/lịch nghiệp vụ | Mất dữ liệu sau thảm họa |
| **Backup retention** | Giữ bản sao trong bao lâu | Mức mất dữ liệu hoặc khả năng phục hồi |
| **RPO theo dữ liệu** | Phạm vi sự kiện/transaction thiếu sau recovery | Chỉ độ trễ của dashboard trước khi sự cố |
| **MTTD/MTTR** | Đo phát hiện và xử lý sự cố theo định nghĩa tổ chức | Mục tiêu RPO/RTO, vì điểm đầu/cuối có thể khác |

Ví dụ: dashboard batch của ngày D được cam kết có số lúc 08:00 ngày D+1. Mặc dù dữ liệu đã đủ bản sao để phục hồi (RPO tốt), dashboard vẫn có thể **trễ freshness SLO** do job tổng hợp chưa chạy lại. Ngược lại, dashboard truy vấn được rất nhanh sau sự cố (RTO tốt) nhưng đã mất 30 phút sự kiện nguồn (RPO kém).

### 2.3. Chọn mục tiêu theo tác động nghiệp vụ

Mẫu phân tầng **giả định**, không phải SLO mặc định của một nhà cung cấp:

| Data product | Hình thức phục vụ | RPO mục tiêu | RTO mục tiêu | Điều kiện “phục hồi” |
| --- | --- | --- | --- | --- |
| Giao dịch/CDC phục vụ tác vụ quan trọng | Near real-time | ≤ 5 phút | ≤ 30 phút | Đọc được dữ liệu nhất quán, pipeline tiếp tục từ offset hợp lệ |
| Dữ liệu tổng hợp quản lý đặt thuê | Batch có dữ liệu ngày | ≤ 60 phút thay đổi nguồn đã commit | ≤ 2 giờ | Gold đúng metric, dashboard dùng được |
| Báo cáo phân tích nội bộ ít cấp thiết | Batch hằng ngày | ≤ 24 giờ | ≤ 8 giờ | Có dataset đúng và lịch chạy trở lại |
| Kho lưu trữ dài hạn không trực tiếp phục vụ | Archive | Tùy nghĩa vụ và dữ liệu gốc | Có thể nhiều ngày | Tập dữ liệu archive đọc lại theo yêu cầu |

Với bảng batch, có thể đặt RPO theo **đơn vị partition hoặc kỳ dữ liệu** nếu đó là định nghĩa phù hợp và được chủ sở hữu đồng ý. Nhưng phải ghi rõ: “không mất kỳ ngày đã hoàn tất” và “được phép xử lý lại ngày đang chạy” có ý nghĩa khác với “RPO 60 phút”.

## 3. Khả năng phục hồi phải thiết kế theo dạng sự cố

Không có một cơ chế backup nào xử lý tốt mọi tình huống.

| Sự cố | Điều có thể mất/hỏng | Cơ chế phòng vệ và phục hồi |
| --- | --- | --- |
| Xóa nhầm bảng/partition | Dữ liệu logic, metadata bảng | Snapshot/PITR nếu còn hợp lệ; backup độc lập; rebuild từ Bronze |
| Spark/dbt ghi sai công thức | Output vẫn commit thành công nhưng số sai | Phiên bản mã, snapshot input, bảng Gold version tốt, backfill có kiểm chứng |
| Hỏng hoặc mất một vùng hạ tầng | Storage, compute, catalog, IAM/kết nối | Bản sao độc lập theo vùng/thất bại, cấu hình hạ tầng tái tạo được |
| Lộ credential/quyền bị chiếm | Backup và hệ thống chính có thể bị xóa cùng lúc | Tài khoản/vùng backup tách biệt, immutable retention, quản lý khóa và kiểm toán |
| Event stream bị cắt log retention | Không còn offset/CDC để replay từ snapshot | Backup nguồn đủ mới, giữ log dài hơn khoảng sự cố dự kiến, cảnh báo log gap |
| Cấu hình catalog/IAM lỗi | Dữ liệu còn nhưng truy vấn không được | Backup/export metadata, policy-as-code, lịch sử catalog và runbook restore |
| Mất checkpoint streaming | Job không biết vị trí đã tiêu thụ | Checkpoint được bảo vệ, offset audit, sink idempotency và kế hoạch khởi tạo lại |
| Restore chứa dữ liệu đã được xóa theo yêu cầu hợp lệ | Dữ liệu cũ xuất hiện trở lại | Privacy ledger, restore cô lập, replay correction/erasure trước khi mở truy cập |
| Backup bị hỏng/không giải mã được | Không có điểm phục hồi khả dụng | Kiểm tra checksum, restore drill, quản trị khóa và nhiều điểm phục hồi |

**Replication khác backup:** bản sao đồng bộ có thể giúp failover nhanh nhưng cũng có thể đồng bộ **lệnh xóa nhầm hoặc dữ liệu hỏng**. Backup cần bảo tồn một trạng thái đủ tách biệt để quay về điểm tốt, trong khi replication chủ yếu nhằm giảm gián đoạn và khả năng mất dữ liệu do hỏng hạ tầng.

## 4. Kiểm kê thứ phải bảo vệ trong một nền tảng dữ liệu

Một data product phụ thuộc vào cả **data plane** lẫn **control plane**. Ma trận inventory giúp nhóm vận hành tránh tình trạng chỉ backup bảng mà quên mọi thứ để chạy lại.

| Lớp | Tài sản cần xem xét | Cách bảo vệ / điểm kiểm tra |
| --- | --- | --- |
| **OLTP/source** | Database, transaction log, schema, khóa nghiệp vụ | Backup + PITR, WAL/binlog retention, xác minh restore nhất quán |
| **CDC/stream** | Topic, event log, offset, schema registry, connector state | Retention có tính toán, schema/connector config version, lưu offset/checkpoint |
| **Landing/Bronze** | File raw, ingestion metadata, object version | Storage protection, bản sao độc lập, checksum, lịch dọn có kiểm soát |
| **Silver** | Snapshot, table metadata, schema, partitions, DQ result | Table version/log, copy độc lập, kế hoạch rebuild và kiểm thử |
| **Gold/semantic** | Materialized tables, views, metric definition | Good snapshot, compiled SQL/manifest, contract tests, dữ liệu đối chiếu |
| **Catalog/metastore** | Table location, namespace, ownership, policy, grants | Export/config-as-code, khả năng phục dựng và kiểm chứng quyền |
| **Orchestrator** | DAG/workflow, schedules, variables, retry history | Code/IaC, metadata backup theo nhu cầu, khôi phục schedule an toàn |
| **Compute/config** | Spark image, library, dbt packages, secrets reference | Git SHA, artifact registry, lockfile, IaC, quản lý khóa và secret |
| **Checkpoint/state** | Streaming checkpoint, state store, input offsets, sink commits | Lưu bền, cùng snapshot logic nếu có, kế hoạch idempotent replay |
| **Observability/lineage** | Run ID, input/output version, audit, validation result | Lưu theo chính sách, bảo vệ khỏi sửa trái phép, liên kết với recovery |
| **Serving** | SQL endpoint, BI semantic layer, cache, export | DDL, cấu hình quyền, refresh, invalidate và xác nhận consumer |
| **Privacy/security** | Suppression/erasure ledger, key material, IAM | Bản sao hạn chế quyền, khả năng khôi phục quyết định và khóa mã hóa |

Không nhất thiết **backup cùng cách** cho mọi tài sản. Một bảng Gold có thể được tái tạo từ Bronze và code đã cố định, trong khi dữ liệu nguồn mất vĩnh viễn là rủi ro lớn hơn. Nhưng khi RTO ngắn, rebuild một năm dữ liệu bằng Spark có thể vượt thời gian cho phép, nên vẫn cần snapshot hoặc bản sao Gold có thể đưa vào phục vụ nhanh.

### 4.1. Time travel không đương nhiên là backup

Với các định dạng lakehouse có snapshot, người dùng có thể đọc bảng ở version cũ. Tính năng này hữu ích khi một job ghi sai dữ liệu, nhưng không bảo đảm phục hồi sau khi:

- Storage gốc bị xóa/hỏng hoặc mất quyền truy cập toàn bộ region.
- Catalog/transaction log cùng bị hủy hoặc ghi đè.
- File/snapshot đã hết retention hoặc bị dọn.
- Tài khoản quản trị bị xâm nhập và xóa cả dữ liệu lẫn lịch sử.
- Khóa mã hóa dùng chung bị mất hoặc bị thu hồi sai cách.

Đối với **Delta Lake**, cần xét transaction log, file vật lý, time travel và cơ chế dọn file hết tham chiếu. Với **Apache Iceberg**, cần xét snapshot, manifest, catalog, snapshot expiration và orphan files. Với **Hudi**, cần xét timeline, cleaner, archive và các cấu hình retention. Mỗi engine có giới hạn và thao tác riêng: **không áp dụng mặc định một câu lệnh RESTORE/VACUUM chung cho mọi định dạng**.

### 4.2. Bản sao phải chịu được lỗi chung

Một nguyên tắc phổ biến là có nhiều bản sao, phân tách miền lỗi và giữ ít nhất một bản độc lập hoặc offline/immutable phù hợp. Trong môi trường cloud, cần kiểm tra cụ thể:

- Backup đặt **khác tài khoản, vai trò quản trị hoặc vùng lỗi** với dữ liệu nguồn khi yêu cầu.
- Quyền xóa backup tách khỏi quyền vận hành pipeline; kiểm tra quy tắc chống sửa/xóa và thời hạn giữ bất biến.
- Backup được **mã hóa**, khóa và cơ chế khôi phục khóa được bảo vệ riêng, có diễn tập giải mã.
- Chọn retention theo nghĩa vụ nghiệp vụ, quyền riêng tư và nhu cầu khôi phục; không giữ dữ liệu lâu vô hạn chỉ “để an toàn”.
- Có checksum/integrity validation và restore drill, không chỉ nhìn thông báo “backup succeeded”.
- Có giám sát job backup, dung lượng, retention, replication lag và việc tạo **restore point có thể dùng được**.

Một bản copy ở bucket khác nhưng cùng IAM administrator có quyền xóa mọi thứ có thể **không đủ độc lập** trước tình huống credential bị chiếm.

## 5. Thiết kế chính sách backup: ảnh chụp, tăng dần và log

### 5.1. Chọn cơ chế theo dạng dữ liệu

| Cơ chế | Ưu điểm | Rủi ro/giới hạn cần kiểm tra |
| --- | --- | --- |
| **Full backup** | Dễ hiểu điểm khởi đầu để restore | Thời gian, dung lượng, chi phí lớn |
| **Incremental backup** | Chỉ lưu thay đổi từ lần trước | Restore phụ thuộc chuỗi backup; một mắt xích hỏng có thể gây lỗi |
| **Differential backup** | Lưu thay đổi từ mốc full | Kích thước tăng theo thời gian đến lần full tiếp theo |
| **PITR bằng transaction log** | Có thể đi đến mốc gần sự cố | Cần full/base backup nhất quán và chuỗi WAL/binlog không đứt |
| **Lakehouse snapshot/time travel** | Phục hồi logic nhanh khi file/log còn | Không chắc bảo vệ khỏi xóa/hỏng toàn storage |
| **Object versioning** | Bảo tồn các phiên bản object | Không tự xử lý nhất quán đa bảng/catalog; cần retention/version cleanup |
| **Cross-region replication** | Giảm RTO khi một region lỗi | Có replication lag; có thể truyền dữ liệu xấu hoặc lệnh xóa |
| **Rebuild from source/Bronze** | Linh hoạt, kiểm tra lại phép biến đổi | RTO lớn, phụ thuộc log retention và độ tin cậy dữ liệu nguồn |

**Chiến lược thực tế thường kết hợp nhiều cơ chế:** ví dụ OLTP full backup + WAL; raw immutable extract; lakehouse snapshots + backup độc lập; mã/dbt manifest; và replica vùng khác dành cho dịch vụ có RTO ngắn.

### 5.2. Tính khoảng bảo vệ log

Giả sử hệ thống có snapshot mỗi 60 phút, CDC log được lưu liên tục nhưng có thể chỉ giữ **24 giờ**. Nếu sự cố kéo dài hơn 24 giờ hoặc detection/response chậm, các log cần thiết sau snapshot có thể đã hết hạn trước khi recovery hoàn tất. Khi đó RPO thực tế không còn đạt thiết kế ban đầu.

Phải tính ít nhất:

~~~text
required_log_retention
    >= worst_case_detection_delay
     + recovery_preparation_delay
     + expected_restore_and_replay_window
     + safety_margin
~~~

Đây là **nguyên tắc hoạch định**, không phải công thức duy nhất cho mọi CDC system: với source log có retention động theo dung lượng, còn cần ước lượng tốc độ ghi tối đa và nhu cầu của consumer chậm nhất. Với Kafka, retention theo topic/partition và cơ chế compaction có thể ảnh hưởng khả năng replay; phải xác nhận loại dữ liệu nào thật sự còn lưu.

### 5.3. Consistency quan trọng hơn timestamp mới nhất

Một pipeline có thể cần đồng thời:

~~~text
silver.booking_events      @ delta:215
silver.booking_requests    @ delta:132
gold.booking_daily         @ delta:87
~~~

Nếu mỗi bảng được backup ở một thời điểm khác nhau, khôi phục riêng “version mới nhất” có thể tạo **trạng thái không nhất quán**: Gold đã được xây bằng events 215 nhưng bảng requests được trả về một bản cũ không chứa các khóa mà Gold tham chiếu.

Một **recovery manifest** cần lưu:

1. Dataset ID và version/transaction thực tế đã đọc hoặc ghi.
2. Mốc snapshot/log/offset tương ứng; nhận diện điểm cắt nhất quán nếu nhiều nguồn.
3. Code commit, artifact digest, config/dbt manifest và run ID tạo ra output.
4. Quan hệ phụ thuộc và thời điểm Gold được kiểm thử.
5. Phương pháp khôi phục nếu engine không có transaction atomic xuyên nhiều bảng.

Khi không thể chụp một snapshot nhất quán xuyên toàn bộ nguồn, hãy **khôi phục từ mốc nguồn chung và chạy lại downstream** theo thứ tự phụ thuộc, với điều kiện còn dữ liệu và mã để replay.

## 6. Ngân sách RTO và thiết kế kiến trúc phục hồi

RTO phải tính **toàn bộ critical path**. Có thể chia ngân sách phục hồi thành:

~~~mermaid
flowchart LR
    A["Phát hiện và quyết định"] --> B["Cô lập / bảo vệ bằng chứng"]
    B --> C["Cấp tài nguyên + quyền"]
    C --> D["Restore dữ liệu/metadata"]
    D --> E["Replay / chạy lại pipeline"]
    E --> F["Data quality + consumer checks"]
    F --> G["Cutover + thông báo"]
~~~

Trong một diễn tập giả định:

| Chặng | Ngân sách tối đa |
| --- | ---: |
| Phát hiện, triage, quyết định kích hoạt DR | 10 phút |
| Cô lập lỗi và chọn recovery point | 5 phút |
| Khởi tạo compute, mạng, IAM, catalog | 15 phút |
| Restore snapshot và cấu hình | 20 phút |
| Replay CDC hoặc rebuild Gold | 20 phút |
| Kiểm thử, đối chiếu, bảo mật | 10 phút |
| Cutover và xác nhận consumer | 5 phút |
| **Tổng critical path giả định** | **85 phút** |

Nếu mục tiêu là **RTO ≤ 90 phút**, thiết kế này có **5 phút dự phòng trên giấy**. Vì thực tế có nhiễu, cần đo trên drill và có khoảng dự phòng hợp lý, không coi tổng ngân sách 85 phút là cam kết chắc chắn đạt 90 phút. Một số chặng có thể chạy song song; khi đó RTO là **độ dài critical path**, không phải luôn là tổng mọi thời gian thực hiện.

### 6.1. Chọn cold, warm hay hot recovery

| Mô hình | Đặc điểm | Phù hợp khi |
| --- | --- | --- |
| **Cold standby** | Hạ tầng phụ chưa chạy đầy đủ; khôi phục từ backup khi sự cố | Chi phí thấp hơn, chấp nhận RTO dài |
| **Warm standby** | Có môi trường dự phòng sẵn một phần; dữ liệu/bản sao được cập nhật | Cần RTO trung bình và có thể chịu replication lag |
| **Hot standby / active-active** | Môi trường dự phòng có khả năng phục vụ nhanh | Yêu cầu RTO rất ngắn, đổi lại chi phí và độ phức tạp lớn |

Hot standby vẫn cần **backup phiên bản tốt**: dữ liệu hỏng logic có thể nhanh chóng truyền sang cả hai phía. Không được dùng “có hai region” làm bằng chứng RPO bằng 0 nếu replication không đồng bộ và chưa đo lag.

### 6.2. RPO và RTO có thể xung đột

Backup liên tục giúp giảm RPO nhưng có thể tăng chi phí và độ phức tạp. Rebuild toàn bộ Gold từ raw giúp kiểm chứng logic nhưng có thể vượt RTO; giữ bản Gold sẵn ở vùng phụ giúp RTO ngắn hơn nhưng cần kiểm soát **dữ liệu sai cũng bị nhân bản**.

Một chiến lược cân bằng có thể là:

- Source/CDC: backup bền, log replay đủ thời gian.
- Bronze/raw: giữ copy độc lập và catalog có thể tái dựng.
- Silver/Gold: snapshot tốt, job Spark/dbt có thể chạy lại từ pinned input.
- Serving: có facade/view và quyền đã được kiểm thử để chuyển target nhanh.
- Có **release manifest** để biết snapshot nào thuộc code và metric contract nào.

## 7. Runbook phục hồi: phục hồi cả dịch vụ, không chỉ data file

Runbook phải chỉ rõ **kịch bản kích hoạt**, người chịu trách nhiệm, quyền thao tác, lệnh/runbook tham chiếu, trạng thái chặn và bằng chứng hoàn thành.

### 7.1. Pha 1 — phát hiện, phân loại, cô lập

1. Kích hoạt incident ID, ghi thời gian bắt đầu gián đoạn và data product bị ảnh hưởng.
2. Chọn loại sự cố: lỗi logic, xóa nhầm, mất storage/region, log gap, lỗi IAM/catalog, hỏng checkpoint hoặc nghi bị xâm nhập.
3. Xác định asset/consumer chịu ảnh hưởng, version output cuối cùng đáng tin, quyết định có dừng pipeline để tránh ghi tiếp dữ liệu lỗi không.
4. Nếu có dấu hiệu xâm nhập, **không tin** vào backup hoặc credential cùng miền bị chiếm cho đến khi xác minh; bảo vệ bằng chứng theo quy trình an ninh.
5. Thông báo trạng thái chính xác cho consumer, tránh ghi “đã phục hồi” trước khi validation đạt.

### 7.2. Pha 2 — chọn điểm khôi phục và môi trường sạch

1. Liệt kê backup/snapshot khả dụng, kiểm tra checksum, object version, log chain, retention và khả năng giải mã.
2. Chọn **recovery point nhất quán** thay vì chỉ version mới nhất của từng dataset riêng lẻ.
3. Xác định checkpoint/source position, các transaction đã commit và vùng dữ liệu có thể mất.
4. Cấp cluster/vùng phục hồi từ **IaC và artifact đã xác minh**, nạp lại cấu hình và quyền tối thiểu; không tự sao chép credential chưa kiểm chứng.
5. Khôi phục trước vào **môi trường cô lập**, chưa cho BI/job tự động đọc hoặc ghi đè dữ liệu production.

### 7.3. Pha 3 — restore và replay đúng thứ tự phụ thuộc

Thứ tự tham khảo:

~~~text
1. Identity / IAM / catalog / key availability
2. Source database hoặc bản sao raw + log
3. CDC topics, connector state, schema, offsets
4. Bronze (raw input đã xác minh)
5. Silver (sửa trạng thái và dedup)
6. Gold / metric models / materialized outputs
7. Serving view, API, cache, dashboards
8. Bật lại lịch chạy và giám sát sau khôi phục
~~~

Không phải mọi hệ thống phải restore tất cả lớp. Nếu Bronze và Silver độc lập còn nguyên, có thể chỉ cần rebuild Gold. Nhưng **đừng chạy lại orchestrator trước khi xác định đầu vào đúng và chính sách dedup**: retry có thể ghi đè snapshot tốt hoặc phát lại dữ liệu đã được xử lý.

### 7.4. Pha 4 — kiểm chứng có tính quyết định

Một tập kiểm chứng tối thiểu:

- **Integrity:** object/table có checksum hoặc metadata version đúng; không thiếu partition đã commit trước recovery point.
- **Schema:** kiểu, grain, khóa, nullable và hợp đồng với consumer còn đúng.
- **Data quality:** uniqueness, non-null, quan hệ khóa, rule nghiệp vụ, số liệu reconcile với source.
- **Streaming continuity:** kiểm tra [start_offset, end_offset), checkpoint, duplicate/drop, late-event handling và sink commit ID.
- **Access:** BI/app có thể truy vấn qua quyền hợp lệ; các principal không được phép vẫn bị từ chối.
- **Freshness và lịch:** dữ liệu mới bắt đầu cập nhật, backlog đang giảm, task theo lịch tiếp tục an toàn.
- **Privacy:** áp dụng những quyết định xóa/chỉnh sửa/hạn chế xử lý vẫn có hiệu lực trước khi cho consumer dùng bản restore.
- **Consumer acceptance:** query/dashboard trọng yếu và metric contract đạt; cache và materialized view đã được làm mới.

Nếu không đạt, trạng thái vẫn là **RECOVERING** hoặc **PARTIALLY_RECOVERED** và phải ghi rõ giới hạn, không gắn “RTO đạt” theo mốc cluster khởi động.

### 7.5. Pha 5 — cutover, theo dõi và hậu kiểm

- Chuyển điểm phục vụ theo cơ chế được platform đảm bảo, giữ đường quay lui nếu có thể.
- Theo dõi truy vấn người dùng, sai lệch chỉ số, latency, resource, backlog và độ trễ data freshness.
- Ghi actual recovery point, actual service recovery time, mức mất dữ liệu/transaction và bằng chứng kiểm thử.
- Thống nhất data restatement/backfill nếu khoảng dữ liệu còn thiếu và công bố chính xác số liệu nào cần hiệu chỉnh.
- Đóng incident sau khi có xác nhận của data product owner và các tác vụ hậu kiểm được phân công.

## 8. Streaming, CDC và tính nhất quán khi replay

Streaming mang lại RPO nhỏ hơn nếu log còn đầy đủ, nhưng dễ gặp lỗi mất/lặp dữ liệu khi restore:

### 8.1. Ba trạng thái phải khớp

| Trạng thái | Ví dụ | Rủi ro nếu khôi phục sai |
| --- | --- | --- |
| **Source position** | Kafka partition offsets / CDC LSN | Bỏ lỡ hoặc đọc lại một đoạn event |
| **Processing state** | Checkpoint/state store, watermark, dedup state | Tính toán sai hoặc mất trạng thái cửa sổ |
| **Sink commit** | Delta version, transaction ID, output partition | Event được xử lý lại tạo duplicate/overwrite |

Một checkpoint cũ và output mới có thể dẫn đến **replay một đoạn đã commit**. Ngược lại, checkpoint mới hơn output có thể bỏ qua event mà sink chưa ghi. Cần một cơ chế xác định quan hệ chính xác giữa **offset range và output commit**. Đừng khẳng định “exactly once” cho cả pipeline chỉ vì một connector quảng cáo hỗ trợ tính năng đó; phải kiểm tra từ nguồn tới sink và cả tác động ngoài hệ thống.

### 8.2. Ví dụ manifest của microbatch

~~~json
{
  "run_id": "stream-20261216-01/batch-418",
  "job_id": "prod.booking/booking_events_ingest",
  "code_revision": "git-sha-from-deployment",
  "source": {
    "topic": "prod.booking.events",
    "offsets": {
      "0": {"start": 120000, "end": 120400},
      "1": {"start": 88200, "end": 88510}
    }
  },
  "sink": {
    "dataset": "lake://prod/bronze/booking_events",
    "committed_version": "delta:218"
  },
  "checkpoint_ref": "restricted-checkpoint-location",
  "status": "COMMITTED"
}
~~~

Các khoảng offset là **nửa mở [start,end)**; mỗi partition có offset riêng. Bản ghi minh họa trên không tự chứng minh transaction nguyên tử giữa Kafka và Delta. Khi thiết kế thực, phải có audit và chính sách xử lý trường hợp event/commit/checkpoint không đồng bộ.

### 8.3. Một quy trình replay an toàn

1. Kiểm tra snapshot nguồn, retention và **offset cuối đã commit vào sink** qua audit đáng tin.
2. Chụp trạng thái sink hiện tại và cô lập output trước khi thử replay.
3. Quyết định replay từ checkpoint nhất quán hoặc khởi tạo lại state theo quy trình được hỗ trợ; không xóa checkpoint tùy tiện.
4. Dùng **dedup/idempotent merge**, transaction key hoặc sink-supported idempotency cho từng batch.
5. Xử lý event đến muộn, xóa/chỉnh sửa dữ liệu theo chính sách và các phiên bản đã có trước recovery.
6. Đối chiếu số event distinct theo khóa, dải offset không hở, số output và metric; chỉ mở truy cập khi đạt.

Với **dbt/Spark batch**, nguyên lý tương tự: pin input snapshot; ghi code version và run ID; xử lý partition/key có thể chạy lại không sinh bản ghi trùng hoặc tính hai lần.

## 9. Bảo mật, quyền riêng tư và kiểm toán trong khôi phục

Backup thường chứa dữ liệu thô và lịch sử mà đường truy vấn hằng ngày đã không còn hiển thị. Vì vậy backup không nên trở thành **lỗ hổng truy cập dữ liệu nhạy cảm**.

### 9.1. Bảo vệ backup

- Mã hóa khi lưu và truyền, có phân quyền độc lập cho **backup reader**, **backup writer**, **backup deleter** và **recovery operator**.
- Credential phục hồi có cơ chế cấp khi cần, ghi nhận người phê duyệt; không để pipeline thông thường tự xóa backup hoặc thay policy retention.
- Bảo vệ catalog, key material, secret và metadata đủ để giải mã; tránh backup dữ liệu thành công nhưng mất khóa.
- Dùng log kiểm toán và kiểm thử negative permission: workload ingestion không xóa được backup, nhà phân tích không đọc được raw personal data.
- Xác định thời gian lưu, quy trình tiêu hủy và kiểm tra những bản sao không còn được phép giữ.

### 9.2. Phục hồi dữ liệu đã bị chỉnh sửa hoặc xóa hợp lệ

Giả sử backup được tạo trước một yêu cầu xóa dữ liệu cá nhân đã được phê duyệt. Nếu restore trực tiếp vào vùng phục vụ, bản ghi đã xóa có thể xuất hiện lại. Quy trình:

~~~mermaid
flowchart LR
    A["Backup cũ"] --> B["Restore cách ly"]
    L["Ledger correction / erasure / restriction<br/>được bảo vệ và khôi phục"] --> C["Replay quyết định còn hiệu lực"]
    B --> C
    C --> D["Rebuild dependent tables"]
    D --> E["Kiểm tra privacy + data quality"]
    E --> F{"Đạt tất cả?"}
    F -- "Không" --> G["Tiếp tục cách ly"]
    F -- "Có" --> H["Cutover / mở truy cập"]
~~~

Hành động với backup phải tuân chính sách pháp lý/vận hành hiện hành; có trường hợp backup không hỗ trợ xóa một hàng ngay nhưng phải có **retention và restore gate** để dữ liệu cũ không quay lại phục vụ trái phép. Không ghi nhận “đã xóa vật lý mọi bản sao” nếu thực tế mới chặn truy cập hoặc chờ hết retention.

## 10. Diễn tập DR và đo kết quả

Một backup chưa từng được khôi phục thành công là **khả năng phục hồi chưa được chứng minh**. Cần diễn tập các tình huống thực tế:

| Kịch bản diễn tập | Điều cần chứng minh | Tần suất gợi ý để thiết kế kế hoạch |
| --- | --- | --- |
| Xóa nhầm một partition Gold | Rebuild/restore đúng, không mất dữ liệu hợp lệ khác | Theo chu kỳ thay đổi của data product |
| Hỏng catalog hoặc mất grant | Tái tạo table/view/grants và BI truy vấn được | Khi có thay đổi lớn ở catalog/IAM |
| Mất checkpoint stream | Replay không mất/lặp, backlog quay về bình thường | Theo nhịp thay đổi streaming/connector |
| Lỗi logic dbt/Spark đã publish | Chọn version tốt, rollback/forward fix và xác nhận metric | Trong quy trình CI/CD, canary và release rehearsal |
| Sự cố region hoặc account | Khôi phục trong miền lỗi độc lập, quản lý khóa đúng | Theo chính sách khôi phục thảm họa của tổ chức |
| Backup cũ trước yêu cầu xóa dữ liệu | Restore gate áp lại policy, không hồi sinh dữ liệu bị xóa | Kèm diễn tập privacy và retention |

Không có một tần suất bắt buộc chung cho mọi tổ chức. Đội phụ trách nên chọn mức phù hợp với **mức độ quan trọng, thay đổi kiến trúc, rủi ro và nghĩa vụ**; diễn tập lại sau thay đổi lớn như chuyển engine, đổi catalog hoặc đổi cơ chế mã hóa.

### 10.1. Chỉ số phục hồi nên theo dõi

| Chỉ số | Cách đo |
| --- | --- |
| **Backup success rate** | Số backup hoàn tất/backup được lên lịch, nhưng cần kiểm tra chất lượng |
| **Validated restore success rate** | Tỷ lệ diễn tập phục hồi đạt kiểm tra dữ liệu + consumer |
| **Actual RPO distribution** | Khoảng cách giữa thời điểm sự cố giả định và mốc nhất quán khôi phục được |
| **Actual RTO distribution** | Thời gian từ ngừng phục vụ giả định đến hoàn tất kiểm chứng và cutover |
| **Log/replica lag** | Khoảng trễ nguồn → log/replica có thể replay, theo từng topic/partition |
| **Recovery backlog** | Dữ liệu chưa replay/chưa rebuild sau restore |
| **Recovery coverage** | Tỷ lệ asset quan trọng có owner, backup, manifest, runbook và drill đạt |
| **Recovery integrity issues** | Lỗi checksum, schema, số liệu, permission và privacy trong diễn tập |

Một “restore job succeeded” không thể thay cho **validated restore success**. Đặt cảnh báo khi lần backup cuối quá cũ, log gap xuất hiện, checkpoint không thể đọc, retention sắp làm mất recovery point hoặc diễn tập vượt ngưỡng.

### 10.2. Mẫu báo cáo diễn tập

~~~yaml
# Hồ sơ mẫu, không phải schema của một sản phẩm DR cụ thể.
drill_id: DR-2026-014
service: booking_daily_analytics
scenario: region_outage_simulation
objective:
  rpo_minutes: 15
  rto_minutes: 90
timestamps_utc:
  service_interruption: "2026-12-10T10:20:00Z"
  last_consistent_recoverable_point: "2026-12-10T10:12:00Z"
  validated_service_recovery: "2026-12-10T11:35:00Z"
actual:
  rpo_minutes: 8
  rto_minutes: 75
  rpo_result: PASS
  rto_result: PASS
evidence:
  backup_manifest_ref: "restricted://recovery/DR-2026-014/manifest"
  replay_run_id: "replay-DR-2026-014"
  schema_and_metric_tests: PASSED
  consumer_smoke_test: PASSED
  privacy_restore_gate: PASSED
notes:
  - "Mốc phục hồi nhất quán được xác minh từ backup + log chain."
  - "Các dữ liệu sau recovery point cần kế hoạch bù nếu còn nguồn."
~~~

Trong mẫu: 10:20 − 10:12 = **8 phút** và 11:35 − 10:20 = **75 phút**. Hai chỉ số đều đạt ngưỡng minh họa. Không thay những mốc đã đo bằng timestamp backup dự kiến nếu diễn tập thực tế không thể restore đến mốc đó.

## 11. Bài thực hành: chọn phương án phục hồi và đo RPO/RTO

### 11.1. Đề bài

Một doanh nghiệp đặt thuê giả định có data product **gold.booking_daily** trên lakehouse; nguồn sự kiện được ghi ở database nghiệp vụ và phát qua CDC. Sản phẩm được báo cáo qua SQL endpoint; điều kiện “phục hồi hoàn tất” là **có Gold đúng, schema/metric tests đạt, consumer smoke test đạt và pipeline tiếp tục nhận dữ liệu**.

Đội vận hành đã thống nhất:

- **RPO mục tiêu:** không quá **15 phút** dữ liệu đã commit của nguồn tính đến thời điểm sự cố.
- **RTO mục tiêu:** không quá **90 phút** kể từ lúc dịch vụ bị gián đoạn tới lúc đạt tất cả kiểm tra và mở truy cập.
- Mọi thời điểm bên dưới dùng **UTC**.
- Tất cả log được nói là “liên tục” đều đã được kiểm chứng không có gap và được lưu ở miền độc lập; không có sự kiện ngoài nguồn được mô tả.
- Gold có thể build lại chính xác từ Bronze/Silver, mã và metric contract đã cố định phiên bản; privacy ledger được áp trước cutover.

**Sự cố:** dịch vụ ngừng lúc **14:20**. Có hai phương án khả thi:

| Yếu tố | Phương án A – snapshot đơn thuần | Phương án B – snapshot + CDC replay |
| --- | --- | --- |
| Snapshot nền có thể đọc | 14:00 | 14:00 |
| Log nguồn có thể replay đến | Không có | 14:16 |
| Điểm dữ liệu nhất quán phục hồi được | 14:00 | 14:16 |
| Dự kiến hoàn tất restore/validate/cutover | 15:15 | 15:45 |
| Nguồn vận hành sau sự cố | Chưa thể cung cấp lại 14:00–14:20 | Các sự kiện 14:16–14:20 không còn khả năng khôi phục |

Ngoài ra, lúc 14:19 một job dbt lỗi đang thử công bố Gold với số confirmed sai nhưng **không có output commit thành công**. Team phải chọn artifact v1 đã kiểm thử; không được cho job lỗi tự chạy lại khi restore.

**Yêu cầu:**

1. Tính **RPO thực tế, RTO thực tế** cho hai phương án, xác định phương án nào đạt cả hai mục tiêu.
2. Phân biệt việc backup tồn tại lúc 14:00 với việc cả data product có thể phục hồi về điểm 14:16. Điều kiện nào khiến B đạt RPO 4 phút?
3. Nêu thứ tự ít nhất bảy bước phục hồi cho B, trong đó có catalog/IAM, stream state, Bronze/Silver/Gold, data quality, privacy và consumer.
4. Nêu ba rủi ro nếu khôi phục checkpoint hoặc Kafka offset sai; đề xuất cơ chế phát hiện mất/lặp dữ liệu.
5. Nếu v1 Gold được khôi phục trong 20 phút nhưng BI chỉ truy vấn thành công lúc 15:45, khi nào đồng hồ RTO dừng theo định nghĩa đề bài?
6. Đề xuất ít nhất năm bằng chứng cho báo cáo diễn tập, và một cải tiến để giảm RTO của B xuống dưới 90 phút mà không làm mất kiểm chứng chất lượng.

### 11.2. Đáp án tự đối chiếu

**Câu 1 – tính toán:**

| Phương án | Actual RPO | Actual RTO | RPO ≤15 phút? | RTO ≤90 phút? |
| --- | --- | --- | --- | --- |
| **A** | 14:20 − 14:00 = **20 phút** | 15:15 − 14:20 = **55 phút** | **Không** | Có |
| **B** | 14:20 − 14:16 = **4 phút** | 15:45 − 14:20 = **85 phút** | Có | Có |

**B** đạt cả hai mục tiêu; **A** chỉ đạt RTO, vì mất dữ liệu theo thời gian vượt RPO 15 phút. Không chọn A chỉ vì hoàn thành sớm hơn nếu yêu cầu nghiệp vụ không cho phép mất 20 phút dữ liệu.

**Câu 2 – điều kiện RPO:** phương án B chỉ phục hồi đến 14:16 nếu có **snapshot nền hợp lệ 14:00 + chuỗi CDC/WAL không đứt + mapping offset/transaction đúng + dữ liệu nguồn và các dependency có thể khôi phục nhất quán tới 14:16**. Nếu một input quan trọng bị thiếu hoặc log bị hỏng, không được dùng timestamp 14:16 của một nguồn duy nhất để kết luận RPO cả data product.

**Câu 3 – thứ tự tham khảo:** (1) mở incident, dừng job Gold lỗi và lưu bằng chứng; (2) xác minh snapshot/log/artifact và lựa chọn điểm 14:16; (3) khôi phục tài nguyên, quyền/IAM, catalog và khóa vào môi trường cô lập; (4) restore source/raw/snapshot 14:00; (5) replay CDC an toàn đến 14:16, khôi phục/khởi tạo stream state với offset audit; (6) rebuild Bronze/Silver với dedup và kiểm thử; (7) chạy dbt Gold bằng artifact **v1 đã kiểm chứng**, không chạy bản lỗi; (8) áp privacy ledger và kiểm thử schema/metric, số dòng, freshness, quyền; (9) cutover, consumer smoke test, bật lại lịch và giám sát; (10) lưu báo cáo kết quả. Tùy thiết kế, áp ledger ngay trước/đồng thời replay theo policy còn hiệu lực, không chờ đến khi dữ liệu đã mở cho consumer.

**Câu 4 – streaming:** offset quá cũ → phát lại tạo bản ghi trùng; offset quá mới → bỏ sót event chưa commit; checkpoint/state không khớp sink commit → tính sai cửa sổ/dedup hoặc ghi trùng. Bằng chứng cần gồm event ID/source revision, start/end offset theo partition, sink transaction ID và kết quả reconcile distinct events với output. Cần idempotent MERGE/sink semantics được kiểm chứng.

**Câu 5 – RTO:** dừng đồng hồ lúc **15:45**, vì đề bài định nghĩa phục hồi bao gồm consumer smoke test và mở truy cập. Thời gian riêng restore Gold không đại diện cho thời gian phục hồi dịch vụ.

**Câu 6 – bằng chứng và cải tiến:** lưu incident/drill ID; mốc 14:20/14:16/15:45; snapshot/CDC offset/manifest; Git SHA/artifact v1; run IDs và input/output versions; schema/metric test results; bản ghi privacy restore gate; consumer smoke test; audit cutover; người phê duyệt. Cải tiến có thể là **giữ hạ tầng warm standby và catalog/IAM được phục dựng sẵn**, tự động hóa replay/validation hoặc duy trì bản Gold dự phòng tốt; vẫn phải chạy kiểm tra chất lượng và quyền trước khi mở truy cập. Không cải thiện RTO bằng cách bỏ bớt kiểm chứng quan trọng.

## 12. Checklist thiết lập backup và phục hồi

Trước khi xác nhận một data product đã sẵn sàng vận hành:

- [ ] Có **ranh giới dịch vụ** và điều kiện “recovered” được người dùng/owner chấp thuận?
- [ ] Có **RPO/RTO riêng theo mức quan trọng**, tính theo mốc rõ ràng và phù hợp batch/stream?
- [ ] Có inventory đầy đủ **source, CDC/log, Bronze, Silver, Gold, catalog, IAM, code, state, dashboard, privacy ledger**?
- [ ] Backup/snapshot/log được lưu theo retention hợp lệ, có bản độc lập theo miền lỗi và có cơ chế chống xóa/sửa khi phù hợp?
- [ ] Có kiểm tra checksum, khả năng giải mã/khôi phục khóa, và thực sự **restore thử**?
- [ ] Có manifest ghi dataset/version, input offsets, run ID, artifact, contract và bằng chứng consistency?
- [ ] Có kế hoạch xử lý snapshot/backup và file history theo đúng định dạng Delta/Iceberg/Hudi đang dùng?
- [ ] Có runbook cô lập lỗi, chọn recovery point, replay, dedup, kiểm thử, cutover và phân công owner?
- [ ] Có kiểm chứng **RPO thực tế** từ dữ liệu có thể phục hồi, không chỉ từ lịch backup?
- [ ] Có kiểm chứng **RTO thực tế** đến khi consumer được phục vụ, không chỉ đến lúc job thành công?
- [ ] Có kiểm tra quyền/PII, privacy correction/erasure, cache, export và các downstream khi restore?
- [ ] Có thực hành failure drill, lưu kết quả, action items và thử lại sau khi sửa hạn chế?

Thiết lập backup tốt không dừng ở việc sao chép dữ liệu. Một nền tảng dữ liệu đáng tin cậy phải **biết bản sao nào phục hồi được, phục hồi nhất quán đến mốc nào, mất bao lâu để người dùng có thể sử dụng lại và bằng chứng nào chứng minh điều đó**. Khi kết nối backup, RPO/RTO, run-level lineage, quản trị mã dbt/Spark, kiểm thử chất lượng và diễn tập DataOps, đội vận hành có thể đưa ra cam kết có cơ sở và khôi phục có kiểm soát thay vì chỉ hy vọng bản sao còn hoạt động.
