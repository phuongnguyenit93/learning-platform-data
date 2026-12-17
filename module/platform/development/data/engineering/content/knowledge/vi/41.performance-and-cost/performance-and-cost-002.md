# Phân tích chi phí lưu trữ, tính toán, quét dữ liệu và truyền dữ liệu

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Tách tổng chi phí một nền tảng dữ liệu thành **lưu trữ (storage)**, **tính toán (compute)**, **dữ liệu được quét (scan/read)** và **truyền dữ liệu (data transfer)**; biết khi nào một khoản đã nằm trong giá compute và không được tính trùng.
2. Chuẩn hóa đơn vị `GB`, `GiB`, `TB`, `vCPU-hour`, `GiB-hour`, `TB scanned` và `GB egress` để xây mô hình chi phí theo thời gian.
3. Đọc các tín hiệu vận hành của kho dữ liệu, lakehouse, Spark, dbt và scheduler để tìm nguyên nhân làm chi phí tăng.
4. So sánh các phương án như partition pruning, incremental processing, file compaction, caching, autoscaling và giảm egress **bằng số liệu trước–sau**.
5. Cân bằng tiết kiệm với **độ mới, chất lượng, độ tin cậy, khả năng phục hồi, bảo mật, lineage và nhu cầu consumer**.

Bài thuộc chương **Hiệu năng và chi phí** của module **DATA_ENGINEERING**. Khi thiết kế kho dữ liệu/lakehouse, xây pipeline batch hoặc thời gian thực, điều phối tác vụ và dùng dbt, Spark cùng công cụ DataOps, tối ưu đúng không phải chỉ là “chạy nhanh hơn”, mà là **tạo dữ liệu đáng tin cậy đúng hạn với chi phí có thể giải thích**.

> **Quy ước của bài:** Mọi đơn giá, dung lượng và số lượng sự kiện bên dưới là **giả định để học cách tính**, không phải bảng giá hiện hành của bất kỳ nhà cung cấp nào. Hóa đơn thực tế phụ thuộc region, dịch vụ, mô hình định giá, hợp đồng, phần chiết khấu, thời điểm và cấu hình cụ thể.

## 1. Mô hình hóa nơi chi phí phát sinh

Một luồng dữ liệu điển hình:

~~~mermaid
flowchart LR
    SRC["Ứng dụng / message broker"] --> ING["Ingest: batch / streaming"]
    ING --> BR["Bronze / raw"]
    BR --> SP["Spark xử lý"]
    SP --> SI["Silver / chuẩn hóa"]
    SI --> DBT["dbt / warehouse queries"]
    DBT --> MA["Gold / mart"]
    MA --> BI["BI / API / export"]
    BR -. "Storage + snapshots" .-> C1["Chi phí lưu trữ"]
    SP -. "CPU, RAM, thời gian" .-> C2["Chi phí tính toán"]
    DBT -. "Bytes scanned / compute" .-> C3["Chi phí đọc / truy vấn"]
    BI -. "Egress / replication" .-> C4["Chi phí truyền dữ liệu"]
~~~

Chi phí cần đánh giá theo **toàn bộ vòng đời**: ingest, biến đổi, chạy lại, lưu bản sao, thử nghiệm CI, quan sát pipeline, sao lưu, export, dọn dữ liệu và truy vấn của consumer.

Có thể dùng mô hình khái niệm:

\[
C_{\mathrm{total}} =
C_{\mathrm{storage}}+
C_{\mathrm{compute}}+
C_{\mathrm{scan}}+
C_{\mathrm{transfer}}+
C_{\mathrm{other}}.
\]

Đây là **mô hình phân loại kế toán**, không phải công thức luôn có bốn dòng hóa đơn độc lập. Ví dụ một dịch vụ warehouse trả phí theo slot/credit compute có thể không tính thêm phí `TB scanned` cho cùng truy vấn; nếu vẫn quy đổi mức scan thành “chi phí tương đương” để phân tích thì **không được cộng số quy đổi đó lần nữa vào tổng tiền phải trả**.

`C_other` có thể gồm orchestration, request/API operations, metadata/catalog, streaming broker, monitoring, backup, support, phí license hoặc chi phí nhân sự tùy phạm vi phân tích. Trước khi so sánh phương án, phải viết rõ **khoản nào được tính và khoản nào không**.

### 1.1. Các mô hình định giá thường gặp

| Mô hình | Đại lượng thường tính tiền | Cách đánh giá |
| --- | --- | --- |
| Object storage | Dung lượng vật lý trung bình × thời gian lưu, request và các cấp lưu trữ | `GB-month`/`TB-month`, version, bản sao, retrieval |
| Cluster Spark | vCPU/RAM hoặc node/instance × thời gian sử dụng; có thể thêm phí dịch vụ | `vCPU-hour`, `GiB-hour`, node-hour |
| Warehouse provisioned/credit | Compute capacity × thời gian chạy hoặc mức sử dụng credit | slot-hour, credit, warehouse-hour |
| Warehouse on-demand scan | Dữ liệu được tính phí đọc/quét theo định nghĩa của dịch vụ | `TB scanned` hoặc đơn vị được công bố |
| Network | Byte chuyển giữa zone/region, ra Internet hoặc giữa dịch vụ | `GB transferred`, chiều và vùng mạng |
| Streaming | Throughput, partition, request, thời gian giữ, broker compute | MiB/s, GB ingress/egress, partition-hour |

Cần phân biệt **chi phí hóa đơn** (billed cost) với **đại lượng chẩn đoán hiệu năng** (bytes scanned, CPU time, shuffle bytes). Một phép tối ưu làm scan giảm mạnh có thể cải thiện latency và tiết kiệm gián tiếp, nhưng mức tiết kiệm hóa đơn chỉ xảy ra theo quy tắc tính phí thực tế.

## 2. Đơn vị và công thức tính chuẩn

### 2.1. Lưu trữ

Nếu nhà cung cấp tính theo **GB-month**:

\[
C_{\mathrm{storage}}=\sum_i
\overline{S_i}\times P_{i,\mathrm{GB\text{-}month}},
\]

với `\overline{S_i}` là dung lượng lưu trữ trung bình quy đổi ra GB trong kỳ, `P_i` là giá trên GB-tháng cho lớp lưu trữ `i`. Nếu dung lượng biến động từng ngày/giờ, lấy tích phân theo thời gian hoặc tổng số đơn vị dung lượng-thời gian theo quy tắc của nhà cung cấp; không đơn giản lấy kích thước tại ngày cuối tháng.

- **GB/TB hệ thập phân:** 1 GB = \(10^9\) byte; 1 TB = 1.000 GB.
- **GiB/TiB hệ nhị phân:** 1 GiB = \(2^{30}\) byte; 1 TiB = 1.024 GiB.
- Do đó 1 TiB **không bằng** 1 TB; cần chuẩn hóa theo đơn vị giá và đơn vị metric.

Ví dụ lưu 500 GB trung bình cả tháng với giá giả định 0,025 USD/GB-month thì chi phí dung lượng là **12,50 USD/tháng**, chưa kể request, version, bản sao và retrieval.

### 2.2. Tính toán

Nếu mô hình minh họa tính riêng CPU và RAM:

\[
C_{\mathrm{compute}}
=H_{\mathrm{vCPU}}\times P_{\mathrm{vCPUh}}
+H_{\mathrm{RAM}}\times P_{\mathrm{GiBh}}.
\]

Trong đó:

- `H_vCPU` = số vCPU được tính phí × số giờ tương ứng.
- `H_RAM` = GiB RAM được tính phí × số giờ tương ứng.
- Nếu đã trả tiền theo **instance-hour** hoặc credit/slot đã bao gồm CPU/RAM, **không cộng thêm** hai khoản CPU/RAM giả định.

Quan sát sự khác biệt giữa **allocated/requested** và **actually utilized**. Với cluster tính theo tài nguyên cấp phát, CPU nhàn rỗi vẫn có thể mất tiền. Với dịch vụ serverless, hóa đơn có thể tính dựa trên một chỉ số khác, không phải CPU usage trong Grafana.

### 2.3. Quét dữ liệu

Trong mô hình định giá theo byte quét:

\[
C_{\mathrm{scan}}=B_{\mathrm{billable\ scanned}}\times P_{\mathrm{per\ unit}}.
\]

**Billable scanned** không phải lúc nào cũng bằng số byte file đang lưu, số byte trả về, hay network I/O. Dịch vụ có thể có quy tắc riêng cho dữ liệu nén, cột được chọn, metadata, cache, lượng tối thiểu tính phí hoặc phần đọc từ external table. Phải lấy **chỉ số được tính tiền từ query history/billing** khi tính tiền thật.

Trong hệ tính phí compute, `bytes_scanned` vẫn rất hữu ích để tìm full-table scans, partition pruning kém và workload lãng phí, nhưng khi đó chỉ nên xem là chỉ số hiệu năng hoặc quy đổi với nhãn “ước tính”, không mặc nhiên là khoản phí scan riêng.

### 2.4. Truyền dữ liệu

\[
C_{\mathrm{transfer}}=\sum_{(a,b)}
B_{a\rightarrow b}\times P_{a\rightarrow b},
\]

trong đó `a → b` là một **hướng kết nối** (ví dụ storage vùng A → compute vùng B, dịch vụ → Internet). Giá có thể khác theo hướng, vùng, loại kết nối hoặc có ngưỡng miễn phí. Dữ liệu **ingress**, **egress**, giao tiếp nội vùng, liên vùng và replication cần được phân loại riêng.

Đừng nhầm **Spark shuffle bytes** với **Internet egress bytes**. Shuffle có thể tiêu thụ network nội bộ và làm chậm job, nhưng việc có một số GiB shuffle không tự chứng minh có cùng số GB transfer bị tính tiền theo giá Internet.

## 3. Ví dụ định lượng: phân tích hóa đơn một pipeline

Xét một nền tảng giả định `customer_activity_pipeline`: nhận **30 triệu sự kiện/ngày**, dùng Spark để xử lý thành bảng silver, dùng warehouse/dbt tạo mart, sau đó export một phần cho consumer. Kỳ phân tích là **30 ngày**; tất cả kích thước TB/GB dưới đây đều là **hệ thập phân**.

Giả định giá để thực hành:

| Khoản mục | Mức sử dụng giả định | Đơn giá giả định |
| --- | --- | --- |
| Storage active | 3,0 TB trung bình | 25 USD/TB-month |
| Storage cho bản lưu thêm do snapshot/version | 0,8 TB **vật lý tăng thêm**, không trùng 3,0 TB active | 25 USD/TB-month |
| Storage archive | 1,2 TB trung bình | 5 USD/TB-month |
| Spark CPU | 120 vCPU được tính phí × 6 giờ/ngày | 0,04 USD/vCPU-hour |
| Spark RAM | 480 GiB được tính phí × 6 giờ/ngày | 0,005 USD/GiB-hour |
| Warehouse theo **mô hình scan on-demand riêng** | 18 TB được tính phí quét/ngày | 5 USD/TB scanned |
| Egress tới vùng/đích bị tính phí | 2,0 TB/tháng = 2.000 GB/tháng | 0,09 USD/GB |

**Giả định quan trọng:** dòng Spark và warehouse đại diện cho **hai workload có hóa đơn độc lập**. Khoản warehouse trong ví dụ trả phí **chỉ theo scan**, không còn phí compute cho chính các truy vấn đó. Mô hình cố tình bỏ qua phí request/operation, monitoring, CI, support, các ngưỡng miễn phí, chiết khấu, thuế và chi phí phát sinh khác để người học tập trung tính bốn khoản chính.

### 3.1. Tính lần lượt

**Lưu trữ:**

\[
C_{\mathrm{storage}}
=(3{,}0+0{,}8)\times25+1{,}2\times5
=95+6=\boxed{101\ \mathrm{USD}}.
\]

**Compute Spark:**

\[
\begin{aligned}
C_{\mathrm{CPU}}&=120\times6\times30\times0{,}04=864,\\
C_{\mathrm{RAM}}&=480\times6\times30\times0{,}005=432,\\
C_{\mathrm{Spark}}&=\boxed{1.296\ \mathrm{USD}}.
\end{aligned}
\]

**Warehouse scan:**

\[
C_{\mathrm{scan}}=18\times30\times5
=\boxed{2.700\ \mathrm{USD}}.
\]

**Network egress:**

\[
C_{\mathrm{transfer}}=2.000\times0{,}09
=\boxed{180\ \mathrm{USD}}.
\]

**Tổng trong phạm vi mô hình:**

\[
C_{\mathrm{model}}=101+1.296+2.700+180
=\boxed{4.277\ \mathrm{USD/30\ ngày}}.
\]

| Thành phần | USD/30 ngày | Tỷ trọng gần đúng |
| --- | ---: | ---: |
| Warehouse scan | 2.700 | 63,1% |
| Spark compute | 1.296 | 30,3% |
| Network egress | 180 | 4,2% |
| Storage | 101 | 2,4% |
| **Tổng** | **4.277** | **100%** |

Tỷ trọng đã làm tròn. **Khoản scan** đang chiếm phần lớn chi phí của mô hình này; việc tối ưu vài GB storage có thể có lợi, nhưng chỉ riêng tỷ trọng cho thấy nên **điều tra scan và Spark trước**. Nếu một nhà cung cấp khác tính warehouse theo credit/compute, thứ tự ưu tiên có thể thay đổi.

### 3.2. Chuẩn hóa theo sản lượng

Trong 30 ngày có:

\[
30.000.000\ \mathrm{events/day}\times30
=900.000.000\ \mathrm{events}.
\]

Chi phí mô hình trên một triệu sự kiện:

\[
\frac{4.277}{900}
\approx\boxed{4{,}75\ \mathrm{USD/triệu\ events}}.
\]

Con số này hữu ích khi so sánh tháng sau nếu **định nghĩa sự kiện không thay đổi**, khối lượng và đặc tính dữ liệu tương đối tương đồng. Nếu workload thay đổi (truy vấn báo cáo thêm, retention dài hơn, consumer mới), chi phí/triệu event có thể tăng mà không phải do pipeline kém hiệu quả. Cần phân tách thêm theo sản phẩm dữ liệu, tầng xử lý và consumer.

## 4. Phân tích chi phí lưu trữ: byte thực, bản sao và vòng đời

### 4.1. Những khoản storage thường bị bỏ quên

Báo cáo dung lượng bảng đang sử dụng có thể nhỏ hơn tổng dung lượng bị tính phí:

- **Raw/bronze:** dữ liệu gốc, file lỗi, DLQ, staging.
- **Silver/gold:** dữ liệu đã chuẩn hóa, bảng mart, bảng trung gian materialized.
- **Transaction snapshots/time travel:** file cũ còn được giữ vì history, retention, branch/tag hoặc rollback.
- **Replication/backup:** nhiều vùng, nhiều cấp lưu trữ, phiên bản object.
- **Spark spill/shuffle/checkpoint:** ổ local hoặc object store, một số nằm ngoài dung lượng bảng chính.
- **Dev/staging/test:** bản sao dữ liệu để thử nghiệm và kiểm tra CI.
- **Catalog, metadata, logs:** thường chiếm ít dung lượng hơn dữ liệu nhưng có chi phí riêng và nghĩa vụ bảo mật.

Một file dữ liệu có thể được **tham chiếu bởi nhiều snapshot** mà chỉ tồn tại **một bản vật lý**. Khi ước tính overhead của time travel, không cộng tổng dung lượng logic của tất cả snapshot nếu các snapshot chia sẻ file; phải đo **unique physical bytes còn được lưu và tính phí**.

### 4.2. Đặc tính file và hiệu quả nén

Với dữ liệu cột như Parquet, chi phí lưu trữ và quét phụ thuộc:

- Kiểu dữ liệu, mã hóa cột, mức nén và cardinality.
- Kích thước file, số lượng file, cấu trúc partition.
- Dữ liệu null, timestamp, string dài, JSON lồng nhau.
- Mức độ trùng lặp giữa các tầng raw/silver/mart.
- Chính sách giữ dữ liệu gốc và khả năng tái lập kết quả.

Ví dụ có 10.000 file Parquet nhỏ mỗi file 1 MB so với 100 file 100 MB, tổng gần như đều 10 GB. Nhưng nhiều file nhỏ có thể làm tăng metadata operations, chi phí lập kế hoạch, request và số task Spark, khiến latency hoặc chi phí compute tăng. **Compaction** giúp giảm số file nhỏ nhưng có chi phí đọc/ghi và tạo file mới; sau compaction, file cũ có thể vẫn còn đến khi hết retention và được GC an toàn.

Một tối ưu có ích cần xem **tiết kiệm cả vòng đời**:

\[
\text{Lợi ích ròng}
=\text{giảm chi phí vận hành sau tối ưu}
-\text{chi phí tổ chức và chạy tối ưu}.
\]

Không chạy compaction liên tục nếu chi phí rewrite vượt lợi ích query tiết kiệm được.

### 4.3. Retention, archive và quyền riêng tư

Có thể dùng storage lifecycle để chuyển dữ liệu ít đọc sang lớp giá thấp, nhưng lớp archive thường đánh đổi **độ trễ truy xuất, retrieval fee, thời hạn lưu tối thiểu và độ sẵn có**. Khi dữ liệu cần audit, replay, backfill hoặc xử lý yêu cầu riêng tư, phải làm rõ:

1. Bản gốc còn cần cho việc tái lập bao lâu?
2. Consumer có cần truy vấn lịch sử trực tiếp không?
3. Snapshot/time travel, orphan cleanup và backup đang giữ dữ liệu gì?
4. Có dữ liệu cá nhân phải xóa hoặc hạn chế truy cập theo chính sách không?
5. Nếu restore dữ liệu cũ, có nguy cơ tái đưa dữ liệu đã xử lý riêng tư vào pipeline không?

**Không tự giảm retention hoặc xóa checkpoint** chỉ để đạt mục tiêu chi phí. Quyết định phải dựa trên hợp đồng dữ liệu, recovery objective, bảo mật và chủ sở hữu chính sách tương ứng.

## 5. Chi phí compute: Spark, cluster và thời gian cấp phát

### 5.1. Quan sát đúng vòng đời cluster

Với Spark, chi phí tính toán không chỉ do một transformation:

~~~mermaid
flowchart LR
    START["Khởi tạo cluster / acquire capacity"] --> WAIT["Queue / chờ tài nguyên"]
    WAIT --> EXEC["Read + transform + join + shuffle"]
    EXEC --> WRITE["Write + commit"]
    WRITE --> IDLE["Chờ job tiếp / idle"]
    IDLE --> STOP["Giải phóng tài nguyên"]
~~~

Nếu một cluster có 120 vCPU và 480 GiB RAM được tính phí trong 6 giờ, nhưng xử lý hữu ích chỉ chiếm 3 giờ, tối ưu SQL chưa chắc là lợi ích lớn nhất. **Giảm thời gian idle hoặc thời gian cluster còn sống** có thể tạo khác biệt rõ hơn, tùy mô hình billing.

Các chỉ số nên xem:

| Chỉ số | Ý nghĩa | Cảnh báo diễn giải |
| --- | --- | --- |
| Allocated vCPU-hours/GiB-hours | Tài nguyên có thể bị tính phí | Đúng theo SKU và thời gian của nhà cung cấp |
| CPU utilization | Mức sử dụng CPU thực tế | Thấp không có nghĩa job vô ích: có thể I/O bound |
| Executor memory, GC time | Áp lực bộ nhớ và garbage collection | RAM nhiều nhưng bị spill có thể do partition skew |
| Shuffle read/write bytes | Dữ liệu trao đổi giữa stages | Không đồng nghĩa billed Internet egress |
| Spill to disk/memory | Dữ liệu không nằm hết trong RAM/aggregation | Có thể làm tăng thời gian và I/O |
| Skew/max task duration | Một số task kéo dài hơn phần còn lại | Trung bình nhanh có thể che task cực chậm |
| Cluster idle/runtime | Thời gian có trả phí nhưng không xử lý hữu ích | Tùy cơ chế autoscaling và startup |
| Retry/recompute | Công việc bị lặp sau failure | Có thể làm tăng compute và nguy cơ sai dữ liệu |

### 5.2. Ví dụ điều tra job Spark chậm

Job `normalize_events` mất 6 giờ mỗi ngày. Từ event log và Spark UI, giả sử thấy:

- 40% task chạy rất nhanh nhưng một nhóm nhỏ kéo dài do skew ở khóa `customer_region`.
- Shuffle 4 TB/ngày; một số executor spill mạnh ra đĩa.
- Cluster còn hoạt động 50 phút sau khi kết thúc công việc vì còn chờ lịch chạy kế tiếp.
- Có retry vì một nguồn dữ liệu không ổn định.

Những con số này **chỉ là tín hiệu chẩn đoán**, chưa định lượng được giảm bao nhiêu tiền. Có thể thử:

1. Kiểm tra join cardinality và khóa bị lệch, chọn thuật toán join phù hợp, tránh cartesian join ngoài ý muốn.
2. Dùng adaptive query execution (AQE) hoặc kỹ thuật xử lý skew **khi phiên bản/runtime hỗ trợ**, kiểm chứng execution plan trước–sau.
3. Điều chỉnh partition và file sizes để giảm task overhead và spill.
4. Nếu job hoàn tất sớm hơn, cấu hình dừng cluster/autoscaling để **thời gian tài nguyên bị tính phí cũng giảm thật**.
5. Kiểm tra retry/upstream availability để tránh xử lý lại toàn bộ dữ liệu không cần thiết.

Không tăng `spark.sql.shuffle.partitions` hay số executor theo một con số cố định áp cho mọi pipeline. Quá nhiều partition có thể tăng scheduler overhead; quá ít partition có thể làm task lớn và spill. Phải dựa trên plan, khối lượng, skew, cluster shape và thí nghiệm.

### 5.3. Hiệu năng không tăng tuyến tính với số node

Thêm tài nguyên có thể rút ngắn thời gian nhưng chưa chắc giảm tổng chi phí:

- Nếu tăng gấp đôi số node và runtime giảm một nửa, **node-hours có thể gần như không đổi** (chưa tính startup, storage, network và overhead).
- Nếu runtime chỉ giảm 20% khi node tăng gấp đôi, compute cost có thể tăng khoảng 60% trong một mô hình chỉ dựa vào node-hours: `2 × 0,8 = 1,6` lần.
- Ngược lại, dùng thêm tài nguyên có thể đáng giá khi deadline dữ liệu bắt buộc hoặc giảm rủi ro trễ SLA.

**Tiêu chí tối ưu:** không chỉ xem thời gian chạy mà xem `cost_per_successful_run` cùng dữ liệu đầu ra đúng, đủ và đúng hạn.

## 6. Chi phí quét dữ liệu: warehouse, dbt và truy vấn lặp

### 6.1. Tại sao trả về vài dòng vẫn có thể quét hàng TB?

Một truy vấn có thể trả ra 20 hàng nhưng phải quét hàng tỷ dòng để tính tổng. **Số dòng output không bằng số byte đọc**. Với columnar warehouse, đọc đúng cột, partition và cấu trúc lưu phù hợp thường quan trọng hơn số hàng kết quả.

Ví dụ bảng `silver.customer_events` chứa rất nhiều ngày. Truy vấn kém chọn lọc:

~~~sql
-- MINH HỌA truy vấn thiếu giới hạn thời gian:
SELECT
    product_id,
    COUNT(*) AS view_count
FROM silver.customer_events
WHERE event_type = 'VIEW'
GROUP BY product_id;
~~~

Nếu sản phẩm chỉ cần báo cáo một ngày, truy vấn trên có thể đọc dữ liệu của toàn bộ lịch sử. Giả sử bảng được **partition bằng cột `event_date` dạng DATE**, hãy đưa bộ lọc đúng cột partition:

~~~sql
SELECT
    product_id,
    COUNT(*) AS view_count
FROM silver.customer_events
WHERE event_date = DATE '2026-12-15'
  AND event_type = 'VIEW'
GROUP BY product_id;
~~~

Ví dụ trên chỉ cải thiện scan khi bảng có tổ chức lưu trữ và query planner hỗ trợ **partition pruning** theo `event_date`. Nếu bảng không phân vùng theo cột này, thêm điều kiện vẫn có thể giảm số kết quả nhưng không đảm bảo giảm byte được tính phí như mong đợi.

### 6.2. Những nguyên nhân scan cao

| Dấu hiệu | Giả thuyết nguyên nhân | Cách kiểm tra |
| --- | --- | --- |
| Query báo cáo ngày quét toàn bộ lịch sử | Thiếu filter partition, điều kiện không đẩy xuống storage | `EXPLAIN`/query plan; bytes scanned; partitions read |
| `SELECT *` từ bảng rất rộng | Đọc nhiều cột không cần thiết | Cột được sử dụng, query history |
| dbt model full-refresh hằng ngày | Rebuild toàn bộ dữ liệu thay vì chỉ phần mới | dbt run artifact, phần được xử lý, chiến lược incremental |
| Join nở số dòng | Khóa join không duy nhất hoặc join thiếu điều kiện | Row count trước/sau join, cardinality, uniqueness |
| Nhiều dashboard chạy truy vấn giống nhau | Tính đi tính lại cùng aggregate | Query fingerprints, cache/materialization, consumer usage |
| Metadata/file count lớn | Quá nhiều file nhỏ hoặc partition nhỏ | Query planning time, listing operations, file size distribution |
| Clustering/data skipping kém | Đọc nhiều block/file không liên quan | Block/file pruned, clustering statistics nếu engine có |
| Cột partition bị ép kiểu/hàm | Filter khó được optimizer nhận diện | Query plan trước/sau; thử filter trực tiếp |

Một mẫu anti-pattern là lọc bằng hàm trên timestamp:

~~~sql
-- Có thể gây khó cho pruning/pushdown trên một số hệ thống:
WHERE DATE(event_time_utc) = DATE '2026-12-15'
~~~

Nếu dữ liệu được partition theo `event_date`, nên filter trực tiếp `event_date`. Nếu được lưu theo timestamp/partition range, có thể dùng khoảng thời gian UTC phù hợp:

~~~sql
WHERE event_time_utc >= TIMESTAMP '2026-12-15 00:00:00'
  AND event_time_utc <  TIMESTAMP '2026-12-16 00:00:00'
~~~

Không có một biểu thức tối ưu cho mọi engine. Luôn kiểm tra kế hoạch thực thi và đảm bảo không đổi sai **múi giờ/ngày nghiệp vụ**.

### 6.3. Incremental dbt và chi phí dữ liệu đến muộn

Với mô hình dbt xử lý sự kiện, thay full-refresh bằng incremental có thể giảm scan/write đáng kể. Nhưng phải thiết kế:

- `unique_key` và chiến lược `merge`/append/overwrite phù hợp.
- Cửa sổ **lookback** đủ để bắt dữ liệu đến muộn.
- Định danh sự kiện để dedup và rerun idempotent.
- Reconciliation giữa dữ liệu mới và các phân vùng cũ bị ảnh hưởng.
- Full refresh hoặc rebuild có kiểm soát khi thay logic/contract.

Mẫu Jinja minh họa, với giả định mô hình có cột `updated_at_utc` và biến `incremental_cutoff_utc` được xác định theo quy trình điều phối:

~~~sql
SELECT
    event_id,
    event_date,
    product_id,
    event_type,
    updated_at_utc
FROM {{ source('raw', 'customer_events') }}
{% if is_incremental() %}
WHERE updated_at_utc >=
    CAST('{{ var("incremental_cutoff_utc") }}' AS TIMESTAMP)
{% endif %}
~~~

**Lưu ý:** Đây là đoạn SQL/Jinja rút gọn để giải thích, **chưa đủ để vận hành incremental model**. Logic trên còn cần ràng buộc kiểu timestamp, unique key, lookback, cách MERGE, xử lý xóa/cập nhật và cách lấy cutoff tin cậy. Việc render biến vào SQL cần kiểm soát giá trị đầu vào và định dạng. Không dùng watermark “lớn nhất ở bảng đích” một cách đơn giản nếu late data hoặc một run trước bị dừng giữa chừng có thể gây mất bản ghi.

### 6.4. Cache và materialization có chi phí riêng

Nếu 100 dashboard đều chạy phép tính nặng giống nhau, tạo mart đã tổng hợp hoặc cache có thể giảm scan. Nhưng hãy đưa **chi phí tạo, làm mới, lưu trữ và kiểm tra** vào tổng so sánh.

Ví dụ tiết kiệm 1.800 USD/tháng phí scan nhờ pre-aggregation, nhưng phải trả thêm 200 USD/tháng compute và 20 USD/tháng storage, thì **tiết kiệm ròng mô hình = 1.580 USD/tháng**, trước các chi phí khác. Con số này là ví dụ riêng để minh họa net benefit, **không cộng với tình huống mục 3**.

Cần kiểm tra freshness: mart làm mới 1 lần/giờ có thể rẻ nhưng không đáp ứng dashboard cần cập nhật mỗi phút. Tối ưu chi phí chỉ hợp lệ trong phạm vi hợp đồng dịch vụ được consumer chấp thuận.

## 7. Chi phí truyền dữ liệu và kiến trúc đặt vùng

### 7.1. Đường truyền có thể phát sinh phí

~~~mermaid
flowchart LR
    A["Storage / lakehouse<br/>Region A"] --> B["Compute<br/>Region A"]
    B --> C["Warehouse<br/>Region B"]
    C --> D["BI / API<br/>Region B"]
    D --> E["Đối tác / Internet"]
    A -. "đọc nội vùng" .-> T1["Network path 1"]
    B -. "truyền liên vùng" .-> T2["Network path 2"]
    D -. "egress ra ngoài" .-> T3["Network path 3"]
~~~

Những đường cần phân biệt:

- **Ingest từ bên ngoài:** nhà cung cấp có thể tính phí ingress, hoặc miễn phí phần lớn đường vào; phải xác minh.
- **Truyền giữa vùng (cross-region):** chuyển dữ liệu, replication, sao lưu, copy/restore, stream mirror.
- **Truyền giữa zone hoặc dịch vụ:** có thể có phí, tùy loại kết nối và kiến trúc mạng.
- **Egress ra Internet/đối tác:** export file, API payload hoặc BI ngoài đám mây.
- **Mạng nội bộ của Spark:** shuffle và broadcast tạo traffic, có thể ảnh hưởng latency hoặc bill theo mạng tùy nền tảng, nhưng **không tương đương Internet egress**.

### 7.2. Ví dụ tiết kiệm bằng giảm xuất dữ liệu

Giả sử trong mô hình mục 3, hệ thống export **2 TB/tháng** đến đích có đơn giá giả định 0,09 USD/GB. Chi phí là **180 USD**.

Nếu thay export toàn bộ bằng giao diện cung cấp **chỉ những trường và bản ghi mà consumer thực sự cần**, giảm egress xuống **1 TB/tháng**, thì:

\[
C_{\mathrm{egress,new}}=1.000\times0{,}09=90\ \mathrm{USD}.
\]

Tiết kiệm tiềm năng: **90 USD/tháng**, nếu các điều kiện tính phí không thay đổi. Tuy nhiên phải kiểm tra:

- Số liệu trả về vẫn đủ theo data contract, quyền truy cập và mục đích sử dụng.
- Compression/encoding có thể đổi byte truyền thực tế khác tỷ lệ số dòng.
- Một API chọn lọc có thể tăng số request hoặc compute; nên đo cả thay đổi phụ.
- Không đưa dữ liệu cá nhân không cần thiết ra ngoài chỉ để cho tiện xử lý ở consumer.

### 7.3. Di chuyển dữ liệu hay đưa compute đến gần dữ liệu?

Một chiến lược thường hữu ích là đặt compute gần data để giảm truyền liên vùng. Nhưng cũng phải tính:

- Khả năng dịch vụ/khu vực đáp ứng SLO.
- Giá compute/storage giữa các region.
- Chính sách định vị và bảo vệ dữ liệu.
- Chi phí replication, backup, failover và traffic của consumer.
- Độ trễ và tính sẵn có khi nguồn/đích ở vùng khác nhau.

Ví dụ chuyển compute gần storage có thể tiết kiệm network nhưng làm tăng giá compute hoặc mất khả năng phục hồi đa vùng. Quyết định nên so **tổng chi phí** cùng rủi ro, không chỉ một dòng egress.

## 8. Ghép số liệu kỹ thuật với hóa đơn để phân bổ chi phí

Dữ liệu vận hành và hóa đơn thường được ghi ở hai cấp khác nhau. Một cluster Spark chạy nhiều task, warehouse phục vụ nhiều dashboard; hóa đơn có thể chỉ ghi service/project, trong khi nhóm kỹ thuật muốn biết **sản phẩm dữ liệu hoặc consumer nào** tiêu thụ nguồn lực.

### 8.1. Thiết kế hệ thống cost attribution

Một số khóa hữu ích:

| Khóa | Vì sao cần? |
| --- | --- |
| `environment`, `account/project`, `region` | Xác định nguồn tính phí và điều kiện địa lý |
| `service`, `resource_id` | Nối cost line item với cluster, warehouse, bucket |
| `pipeline_id`, `job_id`, `run_id` | Liên kết một khoản sử dụng với lần chạy |
| `dataset_id`, `data_product_id` | Phân bổ theo sản phẩm dữ liệu và chủ sở hữu |
| `consumer_id` | Tìm nhu cầu BI/API/export gây scan hoặc egress |
| `cost_component` | Phân loại storage, compute, scan, transfer, other |
| `usage_quantity`, `usage_unit` | Chuẩn hóa lượng tài nguyên được tính phí |
| `billed_amount`, `currency` | Tiền thực tế theo hóa đơn |
| `price_version`/`billing_period` | Giải thích thay đổi giá, hiệu lực và kỳ chi phí |
| `allocation_method` | Biết phân bổ trực tiếp, theo tỷ lệ hay chưa phân bổ |

Nếu một cluster dùng chung cho ba pipeline mà không ghi tài nguyên từng run, có thể phân bổ gần đúng theo **vCPU-hours được yêu cầu/CPU-seconds đo được hoặc thời lượng chạy**. Nhưng đây là **ước tính phân bổ**, không phải chứng minh 100% từng khoản. Phần idle/overhead chung cần có quy tắc rõ và thể hiện thành khoản chưa phân bổ nếu không đủ bằng chứng.

### 8.2. Mẫu SQL tổng hợp chi phí

Giả sử đã chuẩn hóa các dòng hóa đơn thành bảng `finops.cost_line_items`, mỗi dòng có `bill_date`, `data_product_id`, `cost_component`, `billed_amount_usd`, `record_type` và các trường nhận diện bổ sung. Truy vấn sau **chỉ dùng các dòng hóa đơn thực**, không trộn với “chi phí scan quy đổi”:

~~~sql
SELECT
    data_product_id,
    cost_component,
    SUM(billed_amount_usd) AS billed_cost_usd
FROM finops.cost_line_items
WHERE bill_date >= DATE '2026-11-01'
  AND bill_date <  DATE '2026-12-01'
  AND record_type = 'BILLED'
GROUP BY
    data_product_id,
    cost_component
ORDER BY billed_cost_usd DESC;
~~~

Đây là **schema giả định**, không phải một view mặc định của nền tảng. Với billing thật, cần xử lý credit/refund, discount, thuế nếu nằm trong phạm vi, bảng giá thay đổi, kỳ ghi nhận, nguồn dữ liệu đến muộn và currency conversion nếu có. Nếu người dùng chỉ có cost theo project thì kết quả `data_product_id` cần được phân bổ/đánh dấu độ tin cậy thay vì bịa ownership.

### 8.3. Kết hợp số liệu cost và performance

Đối với mỗi `pipeline_id` hoặc `data_product_id`, một dashboard có thể trình bày:

- Tổng USD/tháng theo bốn nhóm chi phí.
- USD trên một triệu event hợp lệ, một TB xử lý, một lần publish thành công.
- GB/TB lưu trữ vật lý, số bản snapshot cũ, tuổi dữ liệu và file count.
- vCPU-hours/GiB-hours, job duration P50/P95, CPU utilization, shuffle/spill, retry count.
- Billed bytes scanned, số query, bytes scanned/query, cache hit và partitions scanned.
- Egress GB theo đích, region, loại dữ liệu, consumer.
- Freshness SLO, tỉ lệ job thành công, data-quality failure, số lần backfill.

**Giá trị của dashboard là tìm quan hệ nguyên nhân**, không chỉ tô đỏ khi chi phí tăng. Nếu billed scan tăng 80% nhưng số dashboard views và lượng dữ liệu tăng gấp đôi, cần chuẩn hóa trước khi kết luận có lãng phí. Nếu chi phí giảm nhưng SLO vi phạm tăng, phải xem lại phương án tối ưu.

## 9. Quy trình phân tích một đợt tăng chi phí bất thường

Khi hóa đơn tăng mạnh, tiến hành theo thứ tự:

1. **Xác nhận số liệu:** kỳ hóa đơn, currency, giá mới, credit, discount, hạch toán phí đến muộn, nguồn cost data và tài nguyên thuộc phạm vi.
2. **Khoanh vùng thành phần tăng:** storage, compute, scan, transfer hay other. So cùng số ngày và có phân tầng theo môi trường/region.
3. **Truy owner và workload:** project, job, pipeline, consumer, dataset, tags, query fingerprints, run IDs.
4. **Đối chiếu với thay đổi:** PR/deploy, data contract, retention, job schedule, dashboard refresh, backfill, số lượng khách hàng/sự kiện.
5. **Đọc số liệu kỹ thuật:** query plan/bytes billed, Spark UI/event log, object storage inventory, traffic path, retry counts.
6. **Lập giả thuyết có thể kiểm tra:** ví dụ “bỏ filter partition khiến truy vấn dashboard quét thêm 12 TB/ngày”.
7. **Chạy thử có đối chứng:** cùng ngày dữ liệu, cùng tập truy vấn, cùng chất lượng và mức tải; đo chi phí tiền thật nếu có thể.
8. **Triển khai theo rủi ro:** thay một yếu tố hoặc nhóm yếu tố có liên quan, có rollback và test chất lượng.
9. **Đo sau triển khai:** latency, billed cost, SLO, độ chính xác, retry/backfill, storage overhead.
10. **Ghi lại:** nguyên nhân, lợi ích ròng, giới hạn đo, owner và kiểm soát để tránh tái phát.

### 9.1. Những “tối ưu” có thể làm tổng chi phí tăng

- Bật cache khiến scan giảm nhưng tăng RAM/compute hoặc lưu trữ cache quá lớn.
- Tạo mart materialized giúp dashboard nhanh nhưng có thêm job refresh và snapshot giữ lâu.
- Thêm hàng trăm partition nhỏ làm giảm scan trong một số query nhưng tăng listing/metadata, small-files và maintenance.
- Bật replication đa vùng “cho nhanh” nhưng tăng storage và transfer đáng kể.
- Giảm executor quá nhiều làm job kéo dài, retry nhiều hơn hoặc vi phạm freshness.
- Xóa dữ liệu thô quá sớm dẫn tới không thể audit/replay, phải phục hồi tốn kém hoặc vi phạm chính sách.
- Chuyển xử lý sang streaming liên tục dù nhu cầu chỉ là báo cáo ngày, khiến tài nguyên chạy 24/7 mà không có giá trị tương ứng.

Luôn so **cost toàn hệ thống sau thay đổi**, không chỉ một ô của bảng dashboard.

## 10. So sánh trước–sau: phương án tối ưu có đáng triển khai?

Tiếp tục mô hình giả định ở mục 3. Nhóm đề xuất:

1. Thêm filter partition, tối ưu các query dbt và dashboard: **warehouse scan giảm từ 18 xuống 6 TB/ngày**.
2. Giảm skew, file nhỏ và thời gian chạy cluster: **Spark từ 6 xuống 4 giờ/ngày**, giữ nguyên 120 vCPU và 480 GiB RAM được tính phí.
3. Giới hạn export theo nhu cầu consumer: **egress từ 2 TB xuống 1 TB/tháng**.
4. Giữ nguyên lượng storage: 3,0 TB active + 0,8 TB overhead vật lý của snapshot + 1,2 TB archive.

**Các giả định độc lập này chỉ để thực hành.** Trong dự án thật cần đo tác động chéo: tăng materialization có thể giúp giảm scan nhưng làm tăng lưu trữ và giờ Spark. Chỉ nhận lợi ích sau khi đo thực tế.

### 10.1. Chi phí sau tối ưu

| Thành phần | Trước (USD) | Sau (USD) | Phép tính sau |
| --- | ---: | ---: | --- |
| Storage | 101 | 101 | Không đổi |
| Spark CPU + RAM | 1.296 | 864 | `120 × 4 × 30 × 0,04 + 480 × 4 × 30 × 0,005` |
| Warehouse scan | 2.700 | 900 | `6 × 30 × 5` |
| Egress | 180 | 90 | `1.000 × 0,09` |
| **Tổng** | **4.277** | **1.955** | **Cùng phạm vi mô hình** |

\[
\Delta C=4.277-1.955=\boxed{2.322\ \mathrm{USD/30\ ngày}}.
\]

Tỷ lệ giảm:

\[
\frac{2.322}{4.277}\times100\%\approx\boxed{54{,}3\%}.
\]

Nếu vẫn xử lý 900 triệu sự kiện hợp lệ trong kỳ, chi phí mô hình sau tối ưu là:

\[
\frac{1.955}{900}\approx
\boxed{2{,}17\ \mathrm{USD/triệu\ events}}.
\]

Điều kiện bắt buộc: sản lượng, chất lượng, freshness và khả năng phục hồi **không suy giảm ngoài ngưỡng được chấp thuận**. Nếu Spark hoàn tất sớm nhưng cluster vẫn bị tính phí đủ 6 giờ vì không cấu hình dừng tài nguyên, **chi phí compute trên hóa đơn chưa giảm như bảng**.

### 10.2. Ví dụ chi phí ẩn của tối ưu

Giả sử để giảm scan, đội cần tạo thêm một bảng tổng hợp 0,4 TB **active storage** và một job Spark thêm **1 giờ/ngày** dùng đúng cấu hình 120 vCPU + 480 GiB. Khi đó phần chi phí tăng thêm trong cùng mô hình là:

\[
\begin{aligned}
C_{\mathrm{extra\ storage}}&=0{,}4\times25=10,\\
C_{\mathrm{extra\ compute}}&=
120\times1\times30\times0{,}04+
480\times1\times30\times0{,}005=216.
\end{aligned}
\]

Tổng sau khi tính thêm: `1.955 + 10 + 216 = 2.181 USD`; tiết kiệm ròng so baseline `4.277 - 2.181 = 2.096 USD`, tương đương khoảng **49,0%**.

Cách tính này giả định giờ Spark bổ sung **không trùng** với 4 giờ đã tối ưu, và không có các khoản phí mới khác. Nếu đơn giá warehouse đã bao gồm một phần chi phí khác hoặc dữ liệu không được cập nhật kịp, phải tính lại. **Đây là lý do cần đo tổng cost và SLO**, không chỉ nhìn bytes scanned.

## 11. Lựa chọn tối ưu theo mục tiêu và mức rủi ro

| Biện pháp | Khi thường hữu ích | Mặt trái và điều kiện |
| --- | --- | --- |
| Partition pruning / projection | Query thường lọc theo ngày/khóa và chỉ cần một số cột | Phải có partition/plan phù hợp, giữ đúng ý nghĩa thời gian |
| Incremental ETL/ELT | Chỉ một phần dữ liệu thay đổi trong mỗi lần chạy | Late arrivals, delete/update, dedup và backfill phức tạp |
| Clustering / data skipping | Query có predicate phù hợp và storage có metadata hỗ trợ | Tốn write/maintenance, hiệu quả phụ thuộc workload |
| File compaction | Nhiều file nhỏ gây task/listing overhead | Chi phí rewrite, snapshot và GC |
| Pre-aggregation / materialized mart | Nhiều query lặp lại trên tập lớn | Storage/refresh, nguy cơ dữ liệu cũ |
| Autoscaling / dừng cluster khi idle | Có thời gian nhàn rỗi thực sự bị tính phí | Startup latency và resource availability |
| Chọn cấu hình Spark phù hợp | Bottleneck CPU/RAM/shuffle đã được đo | Scale nhiều không chắc tiết kiệm |
| Giảm export / nén / chọn đúng cột | Egress đáng kể và consumer chỉ cần tập con | API/request/compute mới, độ tương thích |
| Colocation compute và storage | Phí cross-region hoặc độ trễ đường truyền cao | Giá dịch vụ, tính sẵn có, quy định dữ liệu |
| Retention/lifecycle tiering | Dữ liệu cũ ít được truy xuất và cho phép archive | Retrieval phí cao, audit, backup, riêng tư |
| Query cache | Truy vấn lặp lại, freshness cho phép | Invalidation, cache storage/compute |
| Retry/backfill có kiểm soát | Lỗi ngắt quãng gây xử lý lặp nhiều | Idempotency, nguồn/đích và commit phải đáng tin |

Một tối ưu tốt phải có **giả thuyết → chỉ số baseline → thử nghiệm → quyết định giữ/bỏ → giám sát hậu triển khai**. Với sản phẩm dữ liệu nhạy cảm, việc thử nghiệm trên dữ liệu thật phải tuân thủ quyền truy cập, chính sách log, bảo vệ PII và kiểm soát bản sao.

## 12. Bài tập tự kiểm tra

### Đề bài

Một nhóm vận hành pipeline `customer_activity_pipeline` trong 30 ngày (các giả định giống mục 3). Có:

- Storage active 3,0 TB và 0,8 TB unique snapshot overhead, giá 25 USD/TB-month.
- Storage archive 1,2 TB, giá 5 USD/TB-month.
- Spark tính phí 120 vCPU + 480 GiB RAM trong 6 giờ/ngày; giá 0,04 USD/vCPU-hour và 0,005 USD/GiB-hour.
- Warehouse scan billed 18 TB/ngày với giá 5 USD/TB; **không có phí compute bổ sung cho chính truy vấn warehouse này** trong bài.
- Egress 2 TB/tháng, đơn giá 0,09 USD/GB, quy ước 1 TB = 1.000 GB.
- Pipeline xử lý 30 triệu sự kiện hợp lệ/ngày.

Đội đề xuất giảm scan còn 6 TB/ngày, Spark còn 4 giờ/ngày, egress còn 1 TB/tháng, không đổi storage. Để giảm scan, có thể cần thêm 0,4 TB materialized table và thêm 1 giờ Spark mỗi ngày.

**Câu hỏi:**

1. Tính từng khoản storage, Spark compute, warehouse scan, egress và tổng chi phí ban đầu.
2. Thành phần nào lớn nhất? Tại sao không thể tự lấy số `Spark shuffle bytes` nhân với đơn giá Internet egress?
3. Tính tổng chi phí mới và phần trăm giảm khi **không có overhead mới**.
4. Tính tổng chi phí mới nếu **phải trả thêm** 0,4 TB storage và 1 giờ Spark/ngày ngoài 4 giờ đã tối ưu.
5. Một kỹ sư đề xuất xóa snapshot cũ để giảm 0,8 TB ngay lập tức. Cần hỏi gì trước khi đồng ý?
6. Nếu job Spark runtime từ 6 giờ còn 4 giờ nhưng cluster vẫn bị tính phí 6 giờ do chưa auto-stop, dòng chi phí nào cần sửa?
7. Chọn ít nhất bốn metric bổ sung để chứng minh tối ưu không làm dữ liệu sai hoặc trễ: gợi ý từ query plan, SLO, chất lượng và actual billing.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Storage `(3,0+0,8)×25+1,2×5 = 101 USD`; CPU `864 USD`; RAM `432 USD`; Spark `1.296 USD`; scan `2.700 USD`; egress `2.000×0,09=180 USD`; tổng `4.277 USD`.
2. Scan `2.700 USD` lớn nhất, khoảng 63,1% chi phí mô hình. Spark shuffle chủ yếu là lưu lượng dữ liệu giữa tasks/nodes và không tương đương lượng outbound Internet bị tính tiền.
3. Storage `101`; Spark `864`; scan `900`; egress `90`; tổng **`1.955 USD`**, tiết kiệm **`2.322 USD`** (khoảng 54,3%).
4. Storage tăng `10 USD`; Spark tăng `216 USD`; tổng **`2.181 USD`**, tiết kiệm ròng `2.096 USD` (khoảng 49,0%). Các khoản phát sinh khác trong thực tế chưa được tính.
5. Kiểm tra retention, time travel, snapshot references, audit/replay, backup, writer đang chạy, data lifecycle/privacy và khả năng xóa an toàn của table format. Không coi snapshot logic đều chiếm thêm dung lượng vật lý độc lập.
6. Không được giảm compute bill từ `1.296` xuống `864` nếu tài nguyên vẫn bị tính tiền đủ 6 giờ; phải căn cứ billable hours thực tế rồi tính lại tổng.
7. Ví dụ billable bytes scanned/query, partitions pruned, Spark allocated vCPU-hours, job wall time, P95 publish lag, freshness SLO, data-quality checks (uniqueness/completeness), output reconciliation, retry count, billed egress và cost theo sản phẩm dữ liệu.

</details>

## 13. Checklist phân tích trước khi tối ưu

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Đã phân biệt giá trên GB/GB-month, GiB, TB, vCPU-hour, credit và billed scan? | Tài liệu đơn vị và giả định |
| Đã dùng **billing model thực** và tránh đếm trùng compute với scan? | Mapping line item hóa đơn |
| Storage có tính unique physical bytes, snapshot, archive và backup phù hợp? | Storage inventory, retention |
| Compute được đo theo tài nguyên và thời gian **bị tính phí**? | Billing/resource timeline |
| Query scanning đo theo billed bytes khi cần dự toán tiền? | Query history/statement plan |
| Network phân biệt traffic nội bộ, liên vùng và egress? | Flow/billing theo đường truyền |
| Có liên kết cost với owner, pipeline, data product, run hoặc consumer? | Attribution tags và phương pháp phân bổ |
| Có baseline cùng khối lượng và kỳ quan sát? | Cost/usage report trước–sau |
| Các giả thuyết tối ưu có thử nghiệm với plan, latency và output thật? | Experiment/run IDs |
| Đã tính overhead storage, refresh, maintenance, network và retry? | Bảng net savings |
| Có bảo vệ freshness, correctness, retention, privacy và khả năng phục hồi? | SLO/quality/security tests |
| Có cơ chế theo dõi chi phí sau khi triển khai và rollback phù hợp? | Dashboard, budget/anomaly alert, runbook |

**Ghi nhớ:** Chi phí Data Engineering thường đến từ **byte được lưu theo thời gian, tài nguyên compute được cấp phát, dữ liệu được tính phí quét và lượng dữ liệu di chuyển giữa các địa điểm**. Muốn tối ưu hiệu quả, hãy chuẩn hóa đơn vị, đối chiếu metric với hóa đơn, tìm nguồn chi phí lớn, thử thay đổi trên workload thật và so **lợi ích ròng** cùng độ tin cậy của dữ liệu. Giảm một metric kỹ thuật không tự động đồng nghĩa hóa đơn giảm hay hệ thống tốt hơn.

