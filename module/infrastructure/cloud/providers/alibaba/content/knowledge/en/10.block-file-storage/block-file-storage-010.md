# Lựa chọn CPFS cho workload cần filesystem song song

Một ứng dụng web thông thường có thể lưu file trên **NAS** hoặc **Object Storage Service (OSS)** mà không cần quan tâm quá nhiều đến kiến trúc I/O phân tán. Nhưng với hệ thống **AI training, phân tích gene, mô phỏng khoa học, render video, Electronic Design Automation (EDA)** hoặc pipeline xử lý ảnh quy mô lớn, hàng chục đến hàng nghìn máy tính toán có thể đọc/ghi **cùng một không gian tên file** trong thời gian ngắn. Khi các worker cùng mở tệp dữ liệu, đọc nhiều khối khác nhau, tạo checkpoint và cập nhật metadata, **điểm nghẽn của hệ thống có thể là storage thay vì CPU/GPU**.

**Cloud Parallel File Storage (CPFS)** của Alibaba Cloud được thiết kế cho các workload đòi hỏi **throughput cao, IOPS cao, nhiều thao tác metadata và truy cập filesystem đồng thời từ nhiều client**. Bài học không nhằm khuyến nghị CPFS cho mọi ứng dụng, mà hướng dẫn xác định **khi nào CPFS thật sự phù hợp**, chọn edition, giao thức, dung lượng, khả năng mở rộng, đường kết nối với OSS, mô hình bảo vệ dữ liệu và ngân sách.

Bài thuộc chương **Lưu trữ khối và tệp** của module **CLOUD_PROVIDERS_ALIBABA**. Người học đang tìm hiểu cách xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản/RAM, VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless và tích hợp sự kiện, đồng thời chú trọng bảo mật, khả năng mở rộng, giám sát và kiểm soát chi phí. Tình huống xuyên suốt là một nhóm **16 ECS xử lý bộ dữ liệu hình ảnh** bằng các job chạy song song, đầu vào nằm trong OSS, dữ liệu nóng được đọc/ghi trên CPFS và đầu ra được đưa trở lại OSS.

> **Giới hạn của ví dụ:** toàn bộ tên file, địa chỉ IP, region, dung lượng và số liệu benchmark trong bài là **giả định**. Hỗ trợ CPFS thay đổi theo edition, region, version, instance type và thời điểm. Cấu hình production phải kiểm tra tài liệu hiện hành, quota, giá và yêu cầu ứng dụng; không tạo/đổi/xóa filesystem thật chỉ dựa vào các ví dụ học tập.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả nhu cầu **parallel filesystem**, phân biệt file-level concurrency với block device hoặc object API.
2. So sánh **CPFS General-purpose Edition**, **CPFS for Lingjun**, **General-purpose/Extreme NAS**, **EBS/ESSD** và **OSS** theo access pattern.
3. Lựa chọn **CPFS-POSIX client**, **CPFS-NFS client/protocol service** và CSI/PV cho ACK theo yêu cầu I/O và khả năng tương thích.
4. Ước lượng **throughput theo capacity/spec**, xác định tác động từ kích thước file, metadata IOPS, concurrency và băng thông mạng.
5. Thiết kế **VPC/vSwitch**, mount target, fileset, export directory, security group, quyền và khả năng sẵn sàng.
6. Dùng **CPFS DataFlow** để kết nối dữ liệu từ **OSS bucket** vào môi trường xử lý và xuất kết quả, hiểu giới hạn đồng bộ.
7. Phân biệt **LRS/ZRS, replication và backup**, lập mục tiêu RPO/RTO phù hợp.
8. Dự toán **configured capacity**, DataFlow bandwidth, protocol service, các ECS quản lý POSIX, OSS, backup và mạng.
9. Lập checklist triển khai, quan sát hoạt động và thực hành kiểm chứng **chỉ đọc** để tránh mất dữ liệu.

## 2. Khi nào workload cần filesystem song song?

### 2.1. Một filesystem nhiều client, nhiều luồng I/O

Một filesystem song song đưa ra **namespace dùng chung** nhưng phân phối xử lý dữ liệu và metadata qua hạ tầng storage. Nhiều compute node có thể thực hiện I/O đồng thời, thay vì phụ thuộc một ECS duy nhất đứng ra cung cấp file qua NFS.

Ví dụ trong một phiên training AI:

- 16 worker cùng truy cập hàng trăm nghìn file ảnh hoặc shard dữ liệu.
- Mỗi worker đọc file theo thứ tự riêng, có thể tạo hàng trăm I/O đồng thời.
- Job định kỳ tạo checkpoint lớn và export model.
- Pipeline cần chia sẻ cấu trúc thư mục và metadata với các công cụ Linux vốn gọi `open`, `read`, `write`, `stat` và đôi khi MPI-IO.

~~~mermaid
flowchart LR
  subgraph C["Tầng compute"]
    E1["ECS Worker 1"]
    E2["ECS Worker 2"]
    E3["ECS Worker ..."]
    E4["ECS Worker 16"]
  end
  E1 -->|"POSIX / NFS"| P["CPFS client / protocol layer"]
  E2 -->|"POSIX / NFS"| P
  E3 -->|"POSIX / NFS"| P
  E4 -->|"POSIX / NFS"| P
  P --> FS["CPFS: một namespace / nhiều data nodes"]
  FS --> OUT["Dataset, workspace, checkpoints"]
  FS <-. "DataFlow import / export" .-> OSS["OSS: dữ liệu nguồn và lưu lâu dài"]
~~~

Hệ thống này có thể yêu cầu **throughput tổng** cao hơn một đĩa hoặc một NFS server tự quản lý, trong khi mỗi client vẫn dùng interface file quen thuộc.

### 2.2. Khi nhiều máy cùng dùng file chưa đủ để chọn CPFS

Nếu chỉ có hai ECS chia sẻ vài thư mục tài liệu, **NAS** thường đơn giản và kinh tế hơn. Nếu job chỉ tải một object từ OSS, xử lý rồi ghi object mới mà không cần thư mục hoặc lock chia sẻ, có thể gọi **OSS SDK trực tiếp** và dùng EBS/local disk làm scratch.

Chọn CPFS khi có **bằng chứng đo đạc** cho một hoặc nhiều nhu cầu sau:

- Tổng đọc/ghi đồng thời lớn, nhiều node và thông lượng cao.
- Workload nhạy với metadata operations: `open`, `stat`, `readdir`, `create`, `unlink`.
- Ứng dụng hoặc thư viện cần giao diện **POSIX/MPI-IO** và cùng một namespace.
- Truy cập file có nhiều tiến trình đồng thời, các file lớn được xử lý song song hoặc số lượng file rất nhiều.
- Cần kết hợp **file I/O hiệu năng cao trong pha tính toán** với **lưu trữ object OSS** cho dataset và kết quả.

**Không chọn CPFS chỉ vì nghe “nhanh nhất”**. I/O của một ứng dụng đơn luồng, đường mạng nhỏ, hoặc workload bị CPU-bound có thể không hưởng lợi tương xứng với mức chi phí.

## 3. Phân biệt CPFS với EBS, NAS và OSS

| Tiêu chí | EBS/ESSD | General-purpose/Extreme NAS | CPFS | OSS |
|---|---|---|---|---|
| **Giao diện** | Block device cho ECS; OS tạo filesystem | NFS/SMB tùy sản phẩm | POSIX client hoặc NFSv3 protocol service tùy edition | REST/SDK qua HTTP(S) |
| **Dùng chung nhiều máy** | Mặc định gắn với một ECS; multi-attach có điều kiện và cần cluster FS | Nhiều client dùng file chung | Nhiều client truy cập cùng namespace với mô hình parallel I/O | Nhiều client GET/PUT object |
| **Điểm mạnh** | Random I/O thấp độ trễ, disk cho OS/database | Chia sẻ file doanh nghiệp, vận hành đơn giản | Throughput/IOPS/metadata concurrency cao ở quy mô HPC/AI | Dữ liệu object dung lượng lớn, API, class/lifecycle |
| **Công cụ ứng dụng** | Local filesystem hoặc database engine | POSIX/SMB/NFS | POSIX, MPI-IO hoặc NFS theo client | OSS SDK, CLI, presigned URL |
| **Tính phí nổi bật** | GiB, IOPS/performance tier, snapshot | Class/dung lượng/backup | Capacity cấu hình, DataFlow/protocol bandwidth và client nodes nếu dùng | GB-month, requests, retrieval, egress |
| **Ví dụ tốt** | PostgreSQL data disk | Ứng dụng CMS/CI và home directory | AI training, EDA, render, HPC | Dataset nguồn, backup, static asset/CDN |
| **Lưu ý** | Không phải filesystem RWX mặc định | Có thể không đủ metadata/throughput cho hàng nghìn worker | Yêu cầu planning, client và capacity phù hợp | Không mặc định hỗ trợ POSIX file locking/random writes |

Tất cả các sản phẩm đều có nhiều lớp cấu hình. **Không so một NAS nhỏ nhất với một CPFS cấu hình lớn rồi kết luận CPFS luôn có latency tốt hơn ở mọi tác vụ**. Hãy giữ nguyên workload, concurrency, dữ liệu, region và phương pháp đo khi benchmark.

### Quy tắc quyết định ban đầu

~~~mermaid
flowchart TD
  S{"Ứng dụng bắt buộc thao tác qua file path?"}
  S -->|"Không; chỉ PUT/GET object"| O["OSS + SDK / DataLake"]
  S -->|"Có"| Q{"Chia sẻ filesystem cho nhiều compute nodes?"}
  Q -->|"Không"| E["EBS/ESSD hoặc local scratch"]
  Q -->|"Có"| H{"Có throughput / metadata bottleneck lớn?"}
  H -->|"Chưa có bằng chứng"| N["Bắt đầu đánh giá NAS"]
  H -->|"Có, đã benchmark"| P["Đánh giá CPFS theo edition/client"]
  P --> A{"Cần MPI-IO hoặc metadata IOPS rất cao?"}
  A -->|"Có"| PX["CPFS-POSIX client nếu hỗ trợ"]
  A -->|"Không / ACK / file lớn"| NF["CPFS-NFS protocol service"]
~~~

Mô hình trên là **hướng đánh giá**, không là quy định cứng. Một workflow có thể dùng **OSS + CPFS + EBS** đồng thời: OSS giữ dữ liệu dài hạn, CPFS là workspace dùng chung, EBS/local disk làm cache tạm cho mỗi node.

## 4. Hai hướng sản phẩm: CPFS General-purpose và CPFS for Lingjun

Alibaba Cloud có hai nhánh CPFS khác nhau, và **không được lấy giới hạn của nhánh này áp cho nhánh khác**.

### 4.1. CPFS General-purpose Edition

Thiết kế cho **ECS, một số workload container và HPC** đòi hỏi throughput/IOPS cao. Tài liệu mô tả:

- Namespace thống nhất, data và metadata parallel.
- Truy cập bằng **CPFS-POSIX client** và **CPFS-NFS (NFSv3) protocol service**.
- Hiệu năng có quan hệ với **dung lượng cấu hình** và mức **100 hoặc 200 MB/s/TiB baseline**.
- Có **fileset**, **DataFlow với OSS**, monitoring, backup và các tính năng bảo mật tùy version/tier.
- Thông số tối đa và tính năng **LRS/ZRS** phụ thuộc edition/region/allowlist.

Đây là hướng được dùng cho phần lớn bài thực hành bên dưới, trừ khi có ghi rõ sản phẩm khác.

### 4.2. CPFS for Lingjun

CPFS for Lingjun phục vụ hạ tầng AI/HPC chuyên biệt, có kiến trúc parallel và công nghệ mạng hiệu năng cao như **RDMA over Converged Ethernet (RoCE)** theo sản phẩm. Nó nhắm đến workload như huấn luyện mô hình lớn, autonomous driving, AIGC và cụm accelerator.

Tài liệu sản phẩm công bố khả năng throughput/IOPS rất cao **ở quy mô và điều kiện cụ thể**, nhưng không nên lấy những con số tối đa đó làm tốc độ mặc định cho một instance nhỏ. **Danh sách compute resources tương thích, khả năng gắn volume qua ACK/PAI/ECS và chế độ CSI có thể khác giữa sản phẩm/phân hệ.** Kiểm tra chính xác tài liệu “CPFS for Lingjun” và “ACK Lingjun storage volume” cho cluster đang dùng, thay vì mặc định mọi ECS hoặc ACK cluster đều mount được.

### 4.3. So sánh hai nhánh

| Điểm so sánh | General-purpose Edition | CPFS for Lingjun |
|---|---|---|
| Workload thường gặp | HPC trên ECS, dữ liệu chia sẻ, render, một số ACK | AI training/accelerator và cụm compute hiệu năng rất cao |
| Giao thức | CPFS-POSIX và NFSv3 protocol service | Giao thức/client theo Lingjun edition đang hỗ trợ |
| Quy hoạch | Capacity/baseline, POSIX/NFS, filesets/DataFlow | Compute compatibility, network fabric, POSIX/CSI, throughput |
| Nút thắt cần đo | Per-client network, small-file metadata, aggregate I/O | GPU data-loading, interconnect và distributed storage performance |
| Chi phí | Capacity, optional features, POSIX management ECS | Pricing riêng, compute chuyên dụng, data movement |
| Ràng buộc | Region/version, NFS/POSIX prereqs | Invitational preview/allowlist hoặc availability theo account và region |

**Luôn xác minh edition trong Console và tài liệu trước khi triển khai.** Một bảng giới hạn “CPFS” không có edition/phiên bản không đủ để đặt mục tiêu SLA hoặc lập ngân sách.

## 5. Chọn giao thức truy cập: CPFS-POSIX hay CPFS-NFS?

Đây là quyết định ảnh hưởng lớn tới hiệu năng, độ phức tạp và phí vận hành.

### 5.1. CPFS-POSIX client

**CPFS-POSIX client** được cài trên máy Linux phù hợp, cung cấp giao diện file chuẩn POSIX, hỗ trợ các nhu cầu như **MPI-IO** theo sản phẩm. Client kết nối đồng thời với nhiều data nodes và thường phù hợp khi cần metadata IOPS rất cao hoặc nhiều file nhỏ.

Theo hướng dẫn năm 2026, tạo **POSIX mount target** có thể tự sinh **ba ECS dạng pay-as-you-go** đóng vai trò **client management/quorum nodes** trong tài khoản người dùng. Đây là **chi phí thực tế** ngoài phí CPFS. Cũng cần kiểm tra:

- Linux distribution, kernel và client version có trong danh sách hỗ trợ.
- Kiến trúc CPU và tài nguyên CPU/RAM tối thiểu của compute node.
- VPC/vSwitch, tài nguyên IP và khả năng mua các instance management nodes.
- Security group được dịch vụ tạo riêng: **không tự dừng, xóa hoặc sửa** node/quyền của control-plane, vì có thể làm hỏng I/O.
- Thời gian provision mount target; không kỳ vọng nó hoạt động tức thì khi vừa tạo.

### 5.2. CPFS-NFS protocol service

Với **CPFS General-purpose Edition**, protocol service hỗ trợ **NFSv3**. Nó cung cấp các **export directories/filesets** dùng làm mount target; client ECS sử dụng CPFS-NFS client và thao tác `mount` theo hướng dẫn. **Không cần tạo POSIX mount target hoặc ba management ECS** nếu chỉ dùng NFS.

Protocol service có hai kiểu chính theo tài liệu:

- **General-purpose protocol service:** cung cấp NFS, băng thông gắn với CPFS, **không thu phí riêng cho service thường**.
- **Cache-accelerated protocol service:** thêm memory cache ở server; có thể tăng thông lượng khi cache HIT, nhưng **phát sinh phí bandwidth/service** theo chính sách, giai đoạn khả dụng và region.

NFS phù hợp với nhiều môi trường ECS/ACK và các ứng dụng cần file tương thích mà không cần hiệu năng metadata cực cao.

### 5.3. Bảng chọn client

| Yêu cầu | CPFS-POSIX | CPFS-NFS |
|---|---|---|
| Giao diện | POSIX/MPI-IO theo khả năng client | NFSv3 thông qua protocol service |
| Setup | Client cluster, POSIX mount target, management nodes | Protocol service, export directory và NFS client |
| Shared namespace | Toàn cây filesystem được mount | Cây dưới export directory |
| Nhiều file nhỏ dưới 100 KiB | Thường có lợi thế metadata/data IOPS | Có thể bị giới hạn bởi NFS |
| File từ 100 KiB trở lên | Phù hợp | Thường được khuyến nghị, đặc biệt trên container |
| ACK/Kubernetes | Phụ thuộc CSI hostpath và môi trường | Có thể dùng CSI NFS, static PV theo tài liệu |
| Chi phí control-plane | Có **ba ECS management nodes** | Không cần các node này |
| Cache service riêng | Không phải kiểu NFS cache | Có tùy chọn cache-accelerated có phí |
| Điều kiện | OS/instance/client/VPC tương thích | Protocol service version, VPC/network, NFS client tương thích |

**Các mốc kích thước file là guideline của sản phẩm**, không phải một bộ lọc tuyệt đối. Ví dụ dataset có nhiều file 64 KiB nhưng node chỉ cần đọc tuần tự, hãy benchmark cả hai đường, không ép chọn POSIX chỉ dựa vào kích thước.

### 5.4. NFS và POSIX có thể đồng thời truy cập cùng dữ liệu?

Có, với CPFS General-purpose theo chức năng hỗ trợ, **CPFS-POSIX và CPFS-NFS client có thể truy cập file cùng namespace**, những thay đổi từ một client có thể được nhìn thấy bởi client kia theo semantics của dịch vụ.

Nhưng **có thể nhìn thấy file không có nghĩa hai ứng dụng ghi đồng thời luôn đúng về mặt nghiệp vụ**. File lock, POSIX semantics, NFS cache, metadata refresh và tính nhất quán theo application vẫn cần thiết kế, thử nghiệm. Không cho nhiều worker cùng ghi một checkpoint filename mà không có coordination.

## 6. Hiệu năng cần đo: throughput, IOPS, metadata OPS và latency

### 6.1. Throughput khác IOPS

- **Throughput**: MB/s hoặc GiB/s đọc/ghi.
- **IOPS**: số operations đọc/ghi mỗi giây, phụ thuộc request size, queue depth và client.
- **Metadata operations (OPS)**: `create`, `open`, `stat`, `lookup`, `readdir`, `unlink` và thay đổi attributes.
- **Latency**: thời gian hoàn thành một thao tác, nên xem p50/p95/p99 khi benchmark.
- **Concurrency**: số client/process/IO depth có thể tạo tải lên storage.

Bài toán data loading có thể bị **metadata-bound**: nhiều file nhỏ yêu cầu mở và đóng file liên tục, tổng bytes/s không cao nhưng GPU vẫn chờ. Với video 4 GiB file lớn, throughput có thể là giới hạn chính.

Một ước lượng đơn giản:

\[
\text{Throughput (MiB/s)} \approx
\frac{\text{IOPS}\times \text{Average I/O size (KiB)}}{1024}
\]

Ví dụ 40.000 IOPS × 16 KiB ≈ **625 MiB/s**. Đây là quan hệ số học với I/O cố định, **không bảo đảm** CPFS hoặc client luôn đạt cả hai mức đồng thời.

### 6.2. Hiệu năng CPFS gắn với provisioned capacity

Đối với **CPFS General-purpose Edition**, tài liệu 2026 công bố thông số **100 MB/s/TiB** và **200 MB/s/TiB** baseline (còn có giới hạn tối đa theo tier/phiên bản). Để **ước lượng sơ bộ**:

\[
B_{\mathrm{theoretical}} \approx
\min(\text{Capacity (TiB)} \times \text{Baseline (MB/s/TiB)}, B_{\mathrm{cap}})
\]

Giả sử một filesystem có **3.600 GiB** cấu hình:

\[
3600\ \mathrm{GiB} / 1024 = 3{,}515625\ \mathrm{TiB}
\]

Với tier **100 MB/s/TiB**, baseline ước tính **351,6 MB/s**. Với tier **200 MB/s/TiB**, baseline ước tính **703,1 MB/s** trước khi xét giới hạn sản phẩm và môi trường.

| Cấu hình giả lập | Baseline lý thuyết | Vì sao thực tế có thể thấp hơn |
|---|---:|---|
| 3.600 GiB, 100 MB/s/TiB | ≈ 351,6 MB/s | Mạng node, protocol/client, ít concurrent jobs |
| 3.600 GiB, 200 MB/s/TiB | ≈ 703,1 MB/s | CPU, filesystem contention, cache, service cap |
| 7.200 GiB, 100 MB/s/TiB | ≈ 703,1 MB/s | Per-client bandwidth, số node, metadata |
| 7.200 GiB, 200 MB/s/TiB | ≈ 1.406,3 MB/s | Cấu hình mạng và performance cap của edition |

**Không nhầm đơn vị:** MB/s là megabyte mỗi giây; Mbps là megabit mỗi giây, xấp xỉ 1 byte = 8 bit nếu bỏ qua overhead. Với filesystem lý thuyết 703 MB/s, ít nhất cần **≈5,6 Gbps payload** trên toàn bộ đường kết nối và overhead còn làm tăng yêu cầu mạng.

### 6.3. Throughput tổng không bằng tốc độ một client

Nếu storage có năng lực tổng 1.400 MB/s nhưng một ECS chỉ có đường mạng hoặc khả năng xử lý tương đương 250 MB/s, một tiến trình đọc từ ECS đó **không thể mặc định đạt 1.400 MB/s**. Cần nhiều node/threads, file layout và concurrency phù hợp.

Cách kiểm thử:

1. Đo throughput **một node** với file lớn.
2. Đo throughput **nhiều node song song** với dữ liệu được phân bố.
3. Đo workload metadata-intensive với rất nhiều file nhỏ.
4. So sánh real dataset cache-cold và cache-warm.
5. Theo dõi client network, CPU, storage metrics và latency cùng lúc.

Một benchmark đọc file đã nằm trong **page cache của Linux** có thể đo RAM/cache thay vì CPFS. Muốn đánh giá storage backend, cần phương pháp bảo đảm kết quả không bị cache làm sai lệch — nhưng các thao tác như drop cache hay ghi tải lớn **không được thực hiện trên production** chỉ để benchmark.

### 6.4. Metadata và giới hạn ứng dụng

Đối với AI, lỗi thiết kế phổ biến là lưu **hàng triệu file siêu nhỏ**, mỗi minibatch mở hàng nghìn file. Dù throughput tối đa của CPFS cao, metadata vẫn có thể thành nút thắt. Có thể cân nhắc:

- Đóng gói dữ liệu thành **shards**/archive/index phù hợp framework.
- Dùng nhiều worker đọc song song nhưng giới hạn open-file concurrency theo tài nguyên.
- Prefetch/buffer bất đồng bộ trong pipeline để GPU không phải chờ từng `open`.
- Xác định thời gian xử lý và cache behavior với dataset thật.

Nếu app bị bottleneck từ Python preprocessing, augmentation, GPU scheduling hoặc RPC tới database, tăng capacity CPFS không chắc làm job nhanh hơn.

## 7. Capacity, mở rộng và ranh giới của LRS/ZRS

### 7.1. Các điều kiện capacity theo edition

Theo tài liệu CPFS General-purpose (được cập nhật trong năm 2026):

| Kiểu | Dung lượng khởi tạo nêu trong tài liệu | Bước mở rộng | Ghi chú |
|---|---:|---:|---|
| **LRS General-purpose** | **3.600 GiB** | **1.200 GiB** | Có giới hạn tối đa theo spec/region |
| **ZRS General-purpose** | **500 GiB** | **100 GiB** | Chỉ một số account/region/allowlist, baseline 100 MB/s/TiB |
| **CPFS for Lingjun** | Phụ thuộc edition/spec riêng | Theo quy định Lingjun | Không lấy min/max của General-purpose áp dụng |

**Capacity cấu hình không đồng nghĩa dung lượng dữ liệu đang chiếm.** Nếu cấp phát 3.600 GiB nhưng mới ghi 400 GiB, billing capacity vẫn có thể dựa trên **3.600 GiB đã provision**.

### 7.2. Mở rộng thường là thao tác một chiều

Tài liệu CPFS General-purpose mô tả **mở rộng capacity thủ công**, **không hỗ trợ thu nhỏ trực tiếp** theo quy định hiện hành. Một quyết định tạo CPFS quá lớn có thể khiến đội vận hành tiếp tục trả phí capacity dư thừa.

Trước khi mở rộng:

- Kiểm tra dung lượng đã dùng, tốc độ tăng trưởng và retention.
- Xem throughput target có thật sự cần capacity lớn hơn không.
- Xem các khách hàng đang mount có đủ network bandwidth để tận dụng tăng thêm không.
- Dự toán chi phí lâu dài, tránh capacity tăng vì lưu tệp trung gian đáng lẽ có thể chuyển OSS.
- Nếu muốn giảm footprint, cần **kế hoạch migration sang filesystem mới** và kiểm chứng dữ liệu trước khi hủy cũ; không coi resize-down là thao tác sẵn có.

### 7.3. LRS, ZRS và disaster recovery

**LRS — Locally Redundant Storage**: dữ liệu có bản sao trên nhiều thiết bị trong **một Availability Zone**. Bảo vệ được nhiều lỗi phần cứng nhưng **mất zone** vẫn là failure domain.

**ZRS — Zone-Redundant Storage**: dữ liệu được đồng bộ trên **nhiều zone trong cùng region** và có khả năng duy trì truy cập khi một zone lỗi theo điều kiện hỗ trợ. Theo tài liệu cập nhật 09/2026, ZRS General-purpose yêu cầu **allowlist**, hỗ trợ cấu hình/tier riêng và **không hỗ trợ DataFlow** trong bộ thông số liên quan.

| Câu hỏi | LRS | ZRS |
|---|---|---|
| Bảo vệ lỗi phần cứng trong cùng zone | Có theo cơ chế redundancy | Có |
| Rủi ro gián đoạn khi cả zone lỗi | Có | Giảm theo thiết kế ZRS |
| Tự động thành cross-region DR? | Không | Không, vẫn trong cùng region |
| Có thể dùng DataFlow với OSS? | Theo version/tier hỗ trợ | **Không** theo tài liệu product specifications 2026 |
| Có thay thế backup chống xóa nhầm? | Không | Không |

**Không đồng nhất ZRS với backup.** Xóa nhầm hoặc ứng dụng ghi hỏng dữ liệu có thể được đồng bộ sang nhiều bản sao. Muốn khôi phục trạng thái cũ cần **backup/version/history phù hợp**, kiểm tra restore và chính sách retention.

## 8. Thiết kế mạng: VPC, vSwitch, mount target và client

### 8.1. Luồng kết nối cơ bản

CPFS là filesystem được truy cập qua network từ compute. Trước khi tạo, cần xác định:

- **Region và zone** của filesystem, các ECS/ACK nodes và OSS bucket liên quan.
- **VPC/vSwitch**, subnet IP capacity, route và security rules.
- Loại mount: **POSIX** hay **NFS protocol service**.
- OS/CPU architecture và client compatibility.
- Độ trễ và throughput giữa client và CPFS, không chỉ giữa client và Internet.
- Chủ sở hữu tài nguyên: RAM role, tags, tài khoản project và môi trường.

~~~mermaid
flowchart LR
  subgraph VPC["VPC project-hpc"]
    A["ECS Worker Zone A"]
    B["ECS Worker Zone A"]
    C["ACK Node / x86 nếu được hỗ trợ"]
    PS["CPFS-POSIX mount target"]
    NS["CPFS NFS protocol service / export"]
    FS["CPFS General-purpose file system"]
    A -->|"POSIX client"| PS
    B -->|"POSIX client"| PS
    C -->|"NFS client / CSI"| NS
    PS --> FS
    NS --> FS
  end
  FS -. "DataFlow khi edition hỗ trợ" .-> OSS["OSS bucket cùng vùng hỗ trợ"]
~~~

Sơ đồ mô tả **hai lối truy cập tùy chọn**. Không cần dựng cả POSIX và NFS nếu workload chỉ dùng một loại. Các đường giao tiếp và quyền cụ thể phải tuân theo cấu hình dịch vụ.

### 8.2. IP capacity và node quản lý POSIX

Một POSIX mount target cần vSwitch có đủ IP. Tài liệu hướng dẫn nêu CPFS có thể tiêu thụ IP nội bộ theo tỷ lệ capacity, **có thể đến hàng trăm IP** trong cấu hình lớn; đồng thời tạo **ba ECS quản lý client**. Vì vậy:

- Không chọn vSwitch cực nhỏ chỉ vì compute nodes có ít IP.
- Chọn vSwitch phù hợp với zone CPFS và tính toán capacity growth.
- Theo dõi các ECS quản lý POSIX với tag/owner riêng, **không dừng hoặc xóa thủ công**.
- Nếu chỉ cần NFS, dùng protocol service để tránh các node quản lý này.

### 8.3. Permission và giao thức

**RAM** quản lý API tài nguyên CPFS, chẳng hạn tạo filesystem, mount target, fileset, dataflow. Quyền **đọc/ghi file** lại phụ thuộc client, VPC/allowlist, UID/GID, ACL và file mode.

Một người có RAM AdministratorAccess không tự khiến một process Linux với UID không đúng có thể ghi vào thư mục CPFS được mount. Ngược lại, một ECS có quyền mount vào namespace chia sẻ có thể nhìn thấy dữ liệu mà operator không dự định chia sẻ nếu export directory quá rộng.

Dùng **least privilege** ở cả hai lớp cloud và filesystem.

## 9. Tạo CPFS General-purpose: quy trình đề xuất

**Điều kiện:** tài khoản lab đã được cho phép tạo CPFS và chi trả phí. **Chỉ bật CPFS sau khi xác nhận ngân sách** vì storage capacity có phí ngay khi tạo, dù chưa mount hoặc chưa ghi dữ liệu.

### Bước 1 — Xác định yêu cầu

Ghi dataset size, số worker, file-size histogram, read/write mix, aggregate throughput target, metadata OPS target, mục tiêu RPO/RTO, loại OS/ACK cluster, region và ngân sách.

### Bước 2 — Kiểm tra tính năng sẵn có

Trong **File Storage NAS / CPFS Console**, chọn edition/region, kiểm tra quota, capacity tối thiểu, LRS/ZRS, client support, protocol version và tính năng DataFlow. Ví dụ **NFS protocol service yêu cầu CPFS version 2.3.0 trở lên** theo tài liệu 2026.

### Bước 3 — Tạo filesystem

Chọn General-purpose CPFS, **region/zone/VPC/vSwitch**, capacity, baseline throughput (100 hoặc 200 MB/s/TiB) và redundancy/encryption phù hợp. Gắn tags để theo dõi chi phí.

Không giả định có thể đổi encryption/redundancy hoặc chuyển region sau khi tạo; một số thuộc tính là **create-time choices**.

### Bước 4 — Chọn đường mount

**Nếu dùng NFS (được khuyến nghị cho nhiều ECS/ACK use cases):**

1. Bật **Protocol Service** kiểu General-purpose.
2. Tạo **export directory** hoặc fileset và giới hạn client VPC/CIDR/permissions.
3. Lấy **mount target** do Console trả về.
4. Cài CPFS-NFS client phiên bản tương thích trên máy được phép.
5. Mount theo **câu lệnh chính xác do Console/tài liệu cho instance và region đó** cung cấp.
6. Dùng `findmnt` và công cụ đọc file để xác nhận mount; kiểm tra từ node thứ hai.

**Nếu dùng POSIX:**

1. Xác nhận OS/client, điều kiện VPC và quota cho ba ECS quản lý.
2. Tạo **POSIX mount target**, chờ trạng thái Active.
3. Cài CPFS-POSIX client theo hướng dẫn edition/OS, kết nối client cluster.
4. Mount và kiểm tra file semantics; không sửa control-plane nodes.
5. Kiểm tra chi phí ECS management nodes ngoài phí CPFS.

### Bước 5 — Kiểm chứng multi-client và workload

Chạy phép đọc/ghi **trong thư mục test được cấp riêng**, kiểm tra file do node A tạo được node B truy cập đúng, quyền UID/GID, lock và dữ liệu sau sync. Đừng dùng thư mục checkpoint của production để kiểm tra bằng lệnh ghi.

### Bước 6 — Bật DataFlow nếu có kế hoạch dùng OSS

Chỉ thực hiện sau khi xác minh edition cho phép DataFlow và dataset/OSS bucket đã chuẩn bị đúng. Lựa chọn này không phù hợp với **ZRS General-purpose** theo product specs hiện hành.

### Bước 7 — Thiết lập vận hành

Bật CloudMonitor, alert capacity/throughput/errors, backup, quản lý IAM, cost tags và runbook kiểm chứng tính nhất quán từ OSS/DataFlow.

## 10. CPFS với ACK và CSI: cẩn trọng access mode

Trên **Container Service for Kubernetes (ACK)**, workloads thường gắn storage qua **PersistentVolume (PV)** và **PersistentVolumeClaim (PVC)**. CPFS General-purpose có thể xuất hiện như shared volume; tuy nhiên support matrix rất cụ thể:

- Tài liệu **CPFS General-purpose volumes** cập nhật 09/2026 nêu dùng **NFS protocol**, không dùng POSIX cho loại volume đó.
- **Chỉ hỗ trợ volume cấp tĩnh (statically provisioned)** trong kịch bản ACK General-purpose được mô tả; **không hỗ trợ dynamic provisioning** theo tài liệu này.
- Node thường yêu cầu **x86**, cùng **VPC** với CPFS; **ContainerOS** không được hỗ trợ trong kịch bản được mô tả.
- Với **CPFS for Lingjun**, khả năng tạo volume, CSI và cluster tương thích khác General-purpose: tra cứu tài liệu riêng của ACK Lingjun.

### Sơ đồ logic PV/PVC

~~~mermaid
flowchart LR
  D["DevOps tạo CPFS + NFS export"] --> PV["Static PV / CSI driver"]
  PV --> PVC["PVC của namespace ai-training"]
  PVC --> POD1["Worker Pod 1"]
  PVC --> POD2["Worker Pod 2"]
  POD1 --> FS["CPFS shared directory"]
  POD2 --> FS
~~~

**Ví dụ manifest mang tính minh họa**, KHÔNG được áp dụng nguyên trạng:

~~~yaml
# Minh họa cách workload yêu cầu một shared PVC đã được quản trị viên cấp.
# PVC name, StorageClass, PV, CSI driver và endpoint do cluster admin cấu hình.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: image-worker-demo
  namespace: ai-training
spec:
  replicas: 2
  selector:
    matchLabels:
      app: image-worker-demo
  template:
    metadata:
      labels:
        app: image-worker-demo
    spec:
      containers:
        - name: worker
          image: registry.example.invalid/demo/image-worker:1.0
          volumeMounts:
            - name: shared-data
              mountPath: /data
      volumes:
        - name: shared-data
          persistentVolumeClaim:
            claimName: cpfs-shared-pvc
~~~

Để lab thật, kiểm tra bằng `kubectl get storageclass`, `kubectl describe pv <PV>`, `kubectl describe pvc <PVC> -n ai-training` và tài liệu CSI đang được cài. Một PVC có `ReadWriteMany` không tự bảo đảm ứng dụng biết giải quyết xung đột ghi cùng một file.

**Không sử dụng container image giả** trong manifest trên làm bản triển khai thực tế. Cần thay image và các lệnh bằng artifact nội bộ đã được phê duyệt.

## 11. CPFS DataFlow với OSS: nóng khi compute, rẻ hơn khi lưu lâu dài

**DataFlow** kết nối **CPFS fileset** với **OSS bucket**, hỗ trợ import, export và quản lý metadata/data giữa hai hệ thống. Đây là đặc tính quan trọng vì nhiều pipeline có dữ liệu gốc lớn nhưng chỉ cần đọc/ghi tốc độ cao **trong vài giờ hoặc vài ngày xử lý**.

### 11.1. Vòng đời dữ liệu gợi ý

~~~mermaid
sequenceDiagram
  participant OSS as OSS bucket (source/long term)
  participant DF as CPFS DataFlow
  participant FS as CPFS fileset
  participant JOB as ECS/ACK compute
  OSS->>DF: Dataset objects
  DF->>FS: Import metadata / data
  JOB->>FS: Read datasets via POSIX/NFS
  JOB->>FS: Write derived outputs and checkpoints
  FS->>DF: Export task
  DF->>OSS: Derived objects + metadata
  JOB->>OSS: Optional object verification via SDK
~~~

**Không tự coi CPFS và OSS là hai mirror đồng bộ tức thì.** DataFlow có các chế độ cập nhật metadata và tác vụ import/export theo cấu hình. Sau khi task báo hoàn tất, phải **đối chiếu bản dữ liệu ở đích** (số file, size, checksum/manifest khi phù hợp).

### 11.2. Fileset và export directory là gì?

**Fileset** là không gian quản lý dữ liệu trong CPFS, có thể liên kết với một bucket OSS để DataFlow làm việc. **Export directory** là điểm NFS protocol service công bố cho client; có thể export fileset hoặc directory theo tính năng.

Một NFS client chỉ mount **nhánh được export**, còn POSIX client có thể truy cập cây filesystem theo quyền. Vì vậy hai khái niệm phục vụ mục tiêu khác nhau:

- **Fileset:** phạm vi quản lý dataset, DataFlow, quota hoặc các thao tác liên quan.
- **NFS export directory:** đường dẫn được client nhìn thấy và policy truy cập qua NFS.

### 11.3. Các chế độ DataFlow

| Hành động | Kết quả dự kiến | Cần xác minh |
|---|---|---|
| **Import metadata** | Đưa metadata của object vào namespace, dữ liệu có thể chưa tải toàn bộ | Lần đọc đầu có thể trigger lazy loading, tăng latency |
| **Import metadata + data** | Tải dữ liệu sẵn trước khi job chạy | Thời gian tải, configured bandwidth và dung lượng CPFS |
| **On-demand/lazy loading** | Chỉ tải data khi được truy cập | First-read latency và áp lực OSS |
| **Export** | Đưa file/metadata từ CPFS về OSS | Kiểm tra trạng thái task và object ở đích |
| **Evict** | Di chuyển/giải phóng dữ liệu cache theo tính năng | Không dùng khi chưa chắc bản dữ liệu ở OSS đầy đủ |
| **Auto metadata update** | Nhận thay đổi từ OSS theo khoảng/cơ chế event | Tính nhất quán cuối cùng và EventBridge billing |

**Cảnh báo:** DataFlow với OSS có thể chỉ cung cấp **eventual consistency cho thay đổi metadata** theo chế độ tự động cập nhật. Nếu nhiều job sửa **cùng object/key** ở hai phía, cần versioning, chính sách chủ sở hữu (single writer) và kiểm tra conflict. Không dùng DataFlow như transaction log đa hệ thống.

### 11.4. Điều kiện cấu hình quan trọng

Theo tài liệu chính thức 2026:

1. **DataFlow hỗ trợ từ CPFS 2.2.0 trở lên** theo version của General-purpose.
2. Fileset liên kết DataFlow phải ở trạng thái phù hợp, và khi tạo kết nối có thể yêu cầu **fileset rỗng**.
3. Bucket OSS nguồn có thể phải có tag **`cpfs-dataflow=true`** để CPFS được cấp quyền theo cơ chế dịch vụ; không xóa tag này khi DataFlow còn hoạt động.
4. Nếu nhiều DataFlow cùng truy cập một bucket, tài liệu yêu cầu **bật OSS versioning** để giảm xung đột.
5. Một số metadata được CPFS ghi vào object, ví dụ prefix **`x-oss-meta-afm-...`**; **không sửa/xóa** các trường này tùy tiện.
6. Có giới hạn về số fileset, số dataflow, kích thước directory và số bản ghi task; cần xem phiên bản sản phẩm đang dùng.
7. **DataFlow không hỗ trợ ZRS General-purpose** theo bảng specifications hiện hành.

Điều kiện chi tiết về bucket region, ownership, policy, SSL và dataflow bandwidth phải được kiểm tra trong Console. Không bật quyền public-read cho bucket chỉ để DataFlow truy cập được.

### 11.5. Kiểm chứng dữ liệu sau chuyển

Nếu import 100.000 tệp từ OSS:

- Đếm số tệp/đường dẫn theo manifest, không chỉ theo một lần `ls`.
- So sánh tổng bytes, sample checksum hoặc hash khi dataset format cho phép.
- Kiểm tra quyền file được chuyển; một object không có POSIX metadata có thể được gán UID/GID/mode mặc định khi import.
- Đo thời gian prefetch/lazy load và throughput thực.
- Export kết quả vào **prefix version mới** thay vì ghi đè trực tiếp dataset nguồn.
- Chỉ xóa dữ liệu tạm trên CPFS khi bản OSS đích đã được xác minh và backup/retention đáp ứng RPO.

## 12. LRS/ZRS, backup, availability và RPO/RTO

**Replication không giống backup.** LRS và ZRS bảo vệ lỗi phần cứng/zone trong phạm vi cụ thể, còn backup bảo vệ lỗi người dùng, xóa nhầm, ransomware hoặc ứng dụng ghi dữ liệu sai.

### Ví dụ yêu cầu nghiệp vụ

| Loại dữ liệu | RPO | RTO | Kiến trúc gợi ý |
|---|---|---|---|
| Dataset nguồn đã có ở OSS versioned | Có thể tái tạo | Tùy thời gian import | OSS làm nguồn lâu dài, CPFS workspace |
| Checkpoint training quan trọng | 15 phút (ví dụ) | 1 giờ (ví dụ) | Export/checkpoint định kỳ, xác minh restore |
| Output chưa xuất OSS | Càng thấp càng tốt | Phụ thuộc job | Incremental export và backup phù hợp |
| File tạm có thể tái tạo | Không yêu cầu khôi phục | Sau khi rerun | Dọn theo lifecycle để tiết kiệm |
| Metadata job và trạng thái điều phối | Theo SLA pipeline | Theo SLA pipeline | DB/control-plane riêng, không chỉ file trên CPFS |

RPO=15 phút **không có nghĩa bật backup 15 phút là đủ**. Phải đo thời gian flush/checkpoint, transfer/export, hoàn tất task và xác minh bản restore.

### Kiểm thử DR

1. Xác định đâu là bản dữ liệu authoritative: OSS hay CPFS.
2. Thiết kế lịch backup/export và retention theo dataset.
3. Mô phỏng mất một client (không xóa filesystem) và quan sát job retry.
4. Khôi phục một nhóm dữ liệu vào **môi trường test riêng**.
5. Đo thời gian đọc được dữ liệu và hoàn thành job, so với RTO.
6. Kiểm tra ACL, UID/GID, links, object metadata và checksums sau restore.

**Không dùng thao tác xóa production CPFS để thử disaster recovery.** Đường thử nên nằm trong account/test resources có dữ liệu giả.

## 13. Bảo mật: RAM, VPC, ACL, encryption và kiểm toán

### 13.1. Ba lớp quyền riêng biệt

| Lớp | Kiểm soát | Ví dụ |
|---|---|---|
| **Cloud API control plane** | RAM roles/policies | Ai được tạo, resize, xóa CPFS; sửa DataFlow/mount target? |
| **Network/mount access** | VPC, subnet, IP/CIDR allowlist, security group/NACL, client identity | ECS nào được kết nối NFS export? |
| **File/data permissions** | UID/GID, POSIX mode, ACL, ownership, app locking | Worker nào được đọc/ghi `/datasets/private`? |

**RAM cho phép gọi API không tự chuyển thành POSIX quyền ghi file.** Ngược lại, nếu thư mục NFS export có quyền 777 trên một subnet rộng, người sử dụng máy trong subnet có thể truy cập ngoài ý muốn ngay cả khi họ không có quyền Console.

### 13.2. Encryption và giới hạn edition

Một số tier General-purpose hỗ trợ **server-side encryption và encryption in transit** nhưng không phải mọi edition/tier dùng cùng cơ chế. ZRS có tùy chọn encryption at rest khi tạo và có thể không thay đổi sau đó. Với CPFS for Lingjun có cơ chế mã hóa/kiểm soát riêng.

Đánh giá riêng từng chặng:

- Client ↔ protocol service/CPFS data nodes.
- CPFS ↔ OSS khi DataFlow chạy (ví dụ lựa chọn HTTPS/SSL khi hỗ trợ).
- OSS object at rest và khóa KMS nếu dùng.
- TLS/mTLS của application control-plane/API.

Không ghi rằng “CPFS luôn tự mã hóa end-to-end” nếu chưa xác nhận **protocol, cipher, client support, edition** và chứng cứ cấu hình.

### 13.3. Audit và nguyên tắc vận hành an toàn

- RAM role riêng cho admin CPFS, pipeline DataFlow và operator chỉ đọc.
- Sử dụng **ActionTrail** cho thao tác quản trị khi sự kiện/loại API được hỗ trợ.
- Bật log/monitoring theo tính năng, giới hạn quyền tải log chứa tên file nhạy cảm.
- Không public bucket OSS dùng làm dataset nguồn.
- Dùng tag owner/environment/cost-center và change review với create/resize/delete.
- Quản lý **secret keys** qua dịch vụ phù hợp, không hardcode AccessKey trong scripts hoặc user data ECS.
- Áp dụng filesystem ACL để phân chia tenant/nhóm dự án; kiểm tra cross-project access khi share filesystem.

## 14. Vận hành: theo dõi performance và tìm nút thắt

### 14.1. Dashboard tối thiểu

| Nhóm quan sát | Metric cần theo dõi | Dấu hiệu vấn đề |
|---|---|---|
| **Capacity** | Provisioned/used/remaining capacity | Dataset tăng, sắp chạm giới hạn |
| **Data throughput** | Read/Write MB/s; peak/average | Saturation theo tier hoặc client |
| **IOPS** | Read/Write IOPS, I/O size | Random I/O nhỏ quá nhiều |
| **Metadata** | Metadata OPS, open/create/stat latency | Pipeline nhiều file nhỏ bị nghẽn |
| **Latency** | Average/p95 nếu có từ client/benchmark | Tăng bất thường dù bytes/s thấp |
| **Client network** | Băng thông NIC ECS, packet drops, retransmissions | Nút thắt nằm ở VM/VPC |
| **DataFlow** | Import/export task status, backlog, failure, transfer rate | Dataset chưa sẵn trước job |
| **Workload** | GPU utilization, job throughput, epoch time, CPU, queue | Storage có làm compute nhàn rỗi? |
| **Billing** | CPFS capacity, POSIX management ECS, optional bandwidth | Chi phí vượt baseline |

Dùng **CPFS Console, CloudMonitor và application metrics**. Tài liệu Alibaba Cloud hỗ trợ cảnh báo tài nguyên CPFS trong CloudMonitor. Không mặc định một metric trong dashboard là real-time tức thì; cần xem **granularity và ingestion delay**.

### 14.2. Chẩn đoán khi GPU usage thấp

Khi GPU training chỉ đạt 30% utilization:

1. Xác nhận batch size, số data loader workers và CPU preprocessing.
2. Đo thời gian **đọc file**, thời gian decode/augment và thời gian GPU xử lý.
3. So sánh tốc độ CPU/IO khi data đọc từ RAM cache với khi đọc CPFS.
4. Kiểm tra data bytes/s và metadata OPS; có thể nhiều small-file open.
5. Kiểm tra network NIC ECS/ACK nodes.
6. Nếu thiếu throughput thật, so sánh capacity/tier CPFS với target và per-client limit.
7. Thử sharding/prefetch trước khi quyết định tăng capacity.

**Nếu workload không tạo đủ I/O song song, storage hiệu năng lớn hơn vẫn có thể rỗi.**

### 14.3. Chẩn đoán mount lỗi

| Triệu chứng | Giả thuyết ưu tiên | Bước kiểm tra |
|---|---|---|
| Không thấy mount target | Sai edition, protocol service chưa tạo, chưa Active | Console, CPFS version và mount/export configuration |
| NFS `Connection timed out` | Sai VPC/CIDR, route, SG/NACL, protocol nodes không reachable | Network reachability và firewall |
| `Permission denied` khi mount | Export allowlist hoặc mount ACL | Export directory, CIDR và identity |
| `Permission denied` khi ghi file | POSIX permissions/UID/GID/ACL | `id`, `stat`, group mapping |
| POSIX mount target không tạo được | Thiếu quota/ECS instance type, vSwitch IP hoặc zone inventory | Trạng thái 3 management nodes, quota/console error |
| Đã mount nhưng throughput thấp | Client network/CPU, NFS vs POSIX, size/IO depth | Đo từng node + aggregate, storage metrics |
| NFS mount bị stale | Network/endpoint/metadata, remount policy | Logs, client mount options, service status |
| DataFlow import hoàn tất nhưng file chưa đúng | Dataflow metadata/consistency, OSS keys, incomplete transfers | Task report và kiểm tra object/file thực |
| Cost tăng ngay khi chưa ghi data | Tính phí provisioned capacity từ khi create | Billing by capacity/time, không chỉ used bytes |

**Không xử lý mount chập chờn bằng cách ép `umount -f` trên production** khi chưa đánh giá ứng dụng đang giữ file descriptor và job chưa checkpoint.

## 15. Dự toán chi phí đầy đủ trước khi tạo filesystem

Theo tài liệu **CPFS General-purpose Billing 2026**, dịch vụ có **phí capacity cấu hình theo giờ**, kèm các thành phần bổ sung khi bật chức năng.

| Thành phần | Khi phát sinh | Cách đưa vào ngân sách |
|---|---|---|
| **CPFS provisioned capacity** | Từ khi filesystem được tạo, dù chưa mount/ghi | GiB cấu hình × giá/giờ × thời gian |
| **POSIX client management ECS** | Khi tạo POSIX mount target | Ba ECS pay-as-you-go và tài nguyên phụ |
| **General-purpose NFS protocol service** | Khi bật NFS service thường | **Không có phí dịch vụ riêng** theo billing hiện hành |
| **Cache-accelerated NFS service** | Khi dùng cache type | Configured bandwidth/service fee theo giá hiện hành |
| **CPFS DataFlow bandwidth** | Khi bật chức năng/đặt băng thông theo quy tắc tính phí | Configured bandwidth và ưu đãi quota nếu có |
| **OSS** | Dataset gốc, GET/PUT, storage, egress, lifecycle | Storage class, request, transfer, retrieval |
| **EventBridge** | Auto metadata update dùng event theo cơ chế tích hợp | Đối chiếu mức phí và preview/free quota hiện hành |
| **Cloud Backup** | Backup policy/snapshot | Storage, backup tasks, cross-region nếu có |
| **Network/compute** | ECS/ACK/PAI, NAT/CEN, monitor/SLS nếu dùng | Billing riêng của compute/network/log |

### 15.1. Công thức minh họa

\[
C_{\text{CPFS}} \approx
\underbrace{G_{\text{configured}}\cdot P_{\text{GiB-hour}}\cdot H}_{\text{capacity}}
+\underbrace{C_{\text{DataFlow}}+C_{\text{ProtocolCache}}}_{\text{optional bandwidth}}
+\underbrace{C_{\text{POSIX nodes}}+C_{\text{backup}}}_{\text{related}}
\]

Sau đó:

\[
C_{\text{workflow}} \approx C_{\text{CPFS}}+C_{\text{ECS/ACK}}+
C_{\text{OSS}}+C_{\text{network}}+C_{\text{monitoring}}
\]

**Không tính phí theo dung lượng đã dùng nếu sản phẩm tính theo capacity cấu hình.** Nếu tạo CPFS 3.600 GiB chỉ lưu 10 GiB, vẫn có phí 3.600 GiB provisioned theo chu kỳ sản phẩm.

### 15.2. Ví dụ sizing chi phí không dùng đơn giá giả

Giả sử lab dự kiến chạy 14 ngày:

- CPFS General-purpose LRS 3.600 GiB.
- Chọn POSIX client nên có 3 management ECS phát sinh phí.
- Bật DataFlow import và export từ OSS.
- 16 ECS compute, chỉ bật trong 6 giờ mỗi ngày.
- Giữ dataset nguồn 10 TiB trong OSS; CPFS chứa tập working set đã chọn.

**Thời gian tính phí không giống nhau**:

- **CPFS capacity:** nếu tồn tại suốt 14 ngày thì có phí **336 giờ**.
- **POSIX control-plane ECS:** nếu mount target tồn tại suốt 14 ngày thì cũng tính thời gian tương ứng.
- **16 compute ECS:** 16 × 6 × 14 = **1.344 instance-hours** nếu thực sự được bật trong 6 giờ/ngày theo billing method hỗ trợ.
- **DataFlow bandwidth/OSS:** phụ thuộc cấu hình và số lần import/export, không giảm tự động chỉ vì tắt compute.

Nếu chỉ cần thử một kịch bản NFS, **chọn NFS general-purpose** có thể tránh phí ba management ECS. Không tự tạo POSIX mount target “cho đủ tính năng” rồi để idle.

### 15.3. Những quyết định có thể tạo phí khó đảo ngược

- Mua capacity quá lớn và **không có resize-down** trực tiếp.
- Bật POSIX mount target và quên ba ECS quản lý.
- Chọn cache-accelerated protocol khi workload không có hot-set đáng kể.
- Đặt DataFlow bandwidth cao suốt 24 giờ dù chỉ import một lần/ngày.
- Không dọn task reports/dataset tạm, để CPFS và OSS cùng giữ nhiều bản không cần thiết.
- Tạo backup/cross-region copy không có retention/owner.
- Xóa compute nhưng filesystem vẫn tồn tại và tiếp tục phát sinh phí.

**Xóa filesystem CPFS có thể làm dữ liệu mất không thể phục hồi**. Cleanup chỉ được thực hiện sau khi có backup/export được xác minh, có người phê duyệt và đã kiểm tra đúng FileSystemId.

## 16. Quy trình chọn CPFS theo tải thật

Thay vì chọn theo tên sản phẩm, hãy dùng **bảng điều kiện** này trong kiến trúc:

| Câu hỏi | Nếu trả lời “Có” | Hướng quyết định |
|---|---|---|
| Có bắt buộc filesystem paths và POSIX tools? | Có | NAS hoặc CPFS thay vì chỉ OSS API |
| Có nhiều node đồng thời đọc/ghi một namespace? | Có | Đánh giá NAS/CPFS |
| Throughput/metadata OPS NAS không đạt benchmark? | Có bằng chứng | Nghiêng về CPFS |
| Dataset chủ yếu là object độc lập, dễ shard? | Có | OSS SDK + local scratch có thể đơn giản/rẻ hơn |
| Workload thiên về nhiều file cực nhỏ/MPI-IO? | Có | Kiểm tra CPFS-POSIX |
| Workload là ACK shared volume hoặc video large files? | Có | Kiểm tra CPFS-NFS và CSI static PV |
| Dữ liệu cần giữ nhiều năm nhưng xử lý theo đợt? | Có | OSS là authoritative, CPFS nóng qua DataFlow |
| Yêu cầu availability vượt lỗi cả zone? | Có | Đánh giá ZRS/DR khác; lưu ý DataFlow compatibility |
| Ngân sách thấp, tải nhỏ, ít client? | Có | NAS/EBS/OSS có thể kinh tế hơn CPFS |
| Có sẵn process backup/restore, monitoring, owner và cost center? | Chưa | Chưa đủ điều kiện production |

### Ghi bằng chứng trong design review

**Ví dụ:** một team yêu cầu throughput aggregate 900 MB/s, 32 ECS và nhiều file 200 MiB. Một CPFS General-purpose 3.600 GiB ở tier 100 MB/s/TiB có baseline ước tính ~351,6 MB/s; tier 200 MB/s/TiB khoảng ~703,1 MB/s. **Cả hai đều chưa đạt 900 MB/s theo phép tính baseline** ở cùng capacity. Các hướng khả thi:

1. Tăng capacity theo bước hợp lệ để có bandwidth đủ.
2. Kiểm tra spec/edition phù hợp và các giới hạn bandwidth cap.
3. Kiểm tra 32 ECS, card mạng, protocol và workload có thể tận dụng tốc độ tổng.
4. Đo thực tế với data/metadata mix trước khi cam kết 900 MB/s.
5. Xem có thể chia jobs thành shard và stage trên local disk/OSS để giảm nhu cầu CPFS không.

Không “đặt thông số CPFS 900 MB/s” như thể baseline có thể tùy chỉnh độc lập khỏi capacity khi edition không cho phép.

## 17. Bài thực hành: đánh giá một pipeline AI 16 worker

**Bối cảnh:** nhóm có 16 ECS ở một VPC Alibaba Cloud; dữ liệu nguồn **8 TiB ảnh** trong OSS; mỗi đợt xử lý chỉ cần **2 TiB dữ liệu nóng**, sau xử lý sẽ export 300 GiB kết quả mới. Ứng dụng cần đọc file bằng POSIX path, nhưng có thể dùng NFS qua mount. Đội yêu cầu tổng throughput khoảng **500 MB/s**, có mục tiêu giảm thời gian GPU chờ I/O.

**Có hai cách làm:** (A) **lab thiết kế/đọc metrics giả lập** không phát sinh phí; (B) **triển khai CPFS thật** nếu tài khoản đã có phê duyệt ngân sách và quyền. Bài học có thể hoàn thành hoàn toàn bằng phương án A.

### Phần A — Phân tích workload trước khi chọn sản phẩm

Ghi lại:

| Thuộc tính | Dữ liệu lab giả lập | Câu hỏi |
|---|---|---|
| Số node | 16 ECS | Có cùng VPC/zone, băng thông NIC đủ không? |
| Dataset gốc | OSS 8 TiB | Có versioning, quyền và bucket đúng region? |
| Working set | 2 TiB | CPFS minimum capacity là bao nhiêu? |
| File size | 70% số file 1 MiB, 30% số file 40 KiB | Metadata workload nghiêng về loại nào? |
| Target throughput | 500 MB/s aggregate | Capacity/tier/clients cần đáp ứng gì? |
| Đầu ra | 300 GiB | Export DataFlow khi nào, verify ra sao? |
| RPO checkpoint | 30 phút | Cần lịch export/backup nào? |
| Compute activity | 6 giờ/ngày | CPFS vẫn bị tính phí nếu tồn tại cả ngày? |

### Phần B — So sánh hai cấu hình General-purpose

Sử dụng initial capacity 3.600 GiB LRS:

| Cấu hình | Baseline ước tính | So với mục tiêu 500 MB/s | Nhận xét |
|---|---:|---|---|
| 100 MB/s/TiB | ≈351,6 MB/s | **Thấp hơn** | Cần tăng capacity/tier hoặc xem lại pipeline |
| 200 MB/s/TiB | ≈703,1 MB/s | **Có headroom lý thuyết** | Còn phải đo client/protocol/metadata |
| 100 MB/s/TiB tại 4.800 GiB | ≈468,75 MB/s | **Vẫn thấp hơn** | Bước tăng theo 1.200 GiB |
| 100 MB/s/TiB tại 6.000 GiB | ≈585,94 MB/s | **Có headroom lý thuyết** | Tốn thêm capacity và cần benchmark |

**Đây là công thức sizing**, không phải cam kết thông lượng. Hãy nêu ít nhất ba yếu tố khiến throughput thực tế thấp hơn baseline.

### Phần C — Chọn NFS hay POSIX

Dựa trên đặc tính dataset:

- Nếu cần **mount đơn giản, hỗ trợ ACK/CSI, file chủ yếu lớn**, thử NFS protocol service.
- Nếu nhỏ-file metadata cực lớn hoặc MPI-IO là nút thắt đã đo được, thử POSIX, **bổ sung phí ba management ECS**.
- So sánh throughput và latency ở cùng số worker, cùng dữ liệu, cùng VPC và cache state.

Lập bảng kết quả (giả lập nếu chưa triển khai):

| Metric | NFS | POSIX | Quyết định |
|---|---|---|---|
| Time to mount/configure | … | … | … |
| Aggregate read MB/s | … | … | … |
| Metadata OPS | … | … | … |
| p95 read latency | … | … | … |
| GPU idle time (%) | … | … | … |
| Management ECS cost | 0 node | 3 node | … |
| Operational complexity | … | … | … |

### Phần D — Kiểm tra filesystem **chỉ đọc**

Nếu tổ chức đã cấp sẵn một CPFS filesystem và mount hợp lệ:

~~~bash
# Các lệnh chỉ đọc metadata; không làm thay đổi filesystem.
findmnt -T /mnt/cpfs
df -hT /mnt/cpfs
stat /mnt/cpfs
ls -ld /mnt/cpfs

# Nếu dùng NFS, xem mount options trên client.
nfsstat -m
~~~

Chỉ chạy sau khi xác nhận đúng mount path. **Không chạy `mkfs`, `rm -rf`, `fio --rw=write` hoặc thao tác xóa dữ liệu trên production**. Lệnh `du` đệ quy ở filesystem có hàng tỷ file cũng có thể tạo tải metadata lớn; dùng metrics Console trước.

### Phần E — Đọc tình huống DataFlow

Giả định team tạo một fileset gắn OSS bucket `ai-datasets-lab`, chạy import metadata và lazy load theo yêu cầu. Hãy trả lời:

1. Vì sao lần đọc đầu tiên của một file có thể chậm hơn lần sau?
2. Vì sao task hoàn tất vẫn cần kiểm tra object/manifest ở đích?
3. Khi người khác cập nhật cùng object key trong OSS, DataFlow auto-update có bảo đảm ngay lập tức không?
4. Nếu muốn ZRS cho DR zone, có thể giữ nguyên DataFlow như hiện tại không?
5. Bucket cần tag/permission và versioning trong điều kiện nào?
6. Chọn export prefix ra sao để tránh ghi đè dataset gốc?

### Phần F — Thiết kế monitoring và cost report

Mẫu báo cáo:

~~~text
Module: CLOUD_PROVIDERS_ALIBABA
Topic: Lựa chọn CPFS cho workload cần filesystem song song
Account / Region / VPC:
Edition / CPFS version:
Capacity (GiB) / Baseline (MB/s/TiB) / Redundancy:
Client type: CPFS-NFS or CPFS-POSIX
Number of clients / OS:
DataFlow enabled: Yes / No
OSS bucket and versioning:
Read/write mix / file-size distribution:
Target vs observed throughput:
Metadata OPS and p95 latency:
Compute/GPU utilization:
RPO / RTO and backup validation:
Provisioned capacity fee:
POSIX management ECS or protocol service fee:
DataFlow bandwidth / OSS / EventBridge fees:
Security/ACL review:
Decision: choose CPFS / NAS / OSS + scratch
Risks, owner, follow-up:
~~~

**Tiêu chí hoàn thành:** có cơ sở so sánh CPFS với NAS/OSS/EBS, lựa chọn đúng client, tính baseline capacity theo đơn vị chính xác, nhận diện phí CPFS khi chưa có dữ liệu, và lập được checklist kiểm chứng DataFlow/backup/permissions.

## 18. Ngộ nhận thường gặp

| Ngộ nhận | Thực tế |
|---|---|
| “CPFS luôn nhanh hơn NAS cho mọi ứng dụng.” | Lợi ích phụ thuộc concurrency, file size, metadata và client; phải benchmark. |
| “CPFS là một EBS disk gắn vào nhiều ECS.” | CPFS là distributed parallel filesystem có namespace dùng chung, không phải block device. |
| “CPFS-NFS và CPFS-POSIX là cùng một giao thức.” | POSIX client và NFSv3 protocol service có prereqs, hiệu năng và phí khác nhau. |
| “NFS cần ba ECS management nodes.” | Ba node phát sinh ở POSIX mount target; NFS service thường không cần. |
| “Đã mua CPFS là mọi ACK Pod tự mount được.” | Cần CSI/PV/PVC, NFS support, đúng VPC, OS/architecture và static provisioning theo use case. |
| “Mọi client đều đạt throughput tối đa của filesystem.” | Throughput tổng bị giới hạn bởi client NIC, protocol, concurrency và dữ liệu thực. |
| “Mua thêm capacity rồi hôm sau giảm lại.” | General-purpose có bước mở rộng và không hỗ trợ shrink trực tiếp theo tài liệu. |
| “ZRS bảo vệ cả mất region và đã có backup.” | ZRS trong cùng region và không thay thế backup; cần DR riêng. |
| “Bật ZRS vẫn dùng DataFlow với OSS y như LRS.” | DataFlow không hỗ trợ ZRS General-purpose trong spec hiện hành. |
| “DataFlow luôn đồng bộ tức thì và atomic như một database.” | Có lazy load, import/export và eventual consistency theo chế độ. |
| “OSS và CPFS đều chứa dữ liệu nên tự giữ hai bản nhất quán.” | Cần DataFlow/task/metadata/versioning/verification. |
| “CPFS chỉ tính phí theo số GiB đã ghi.” | General-purpose tính phí theo **capacity provisioned** từ khi tạo. |
| “Bật NFS cache acceleration là miễn phí.” | Protocol service thường miễn phí; cache-accelerated có phí riêng. |
| “Auto Scaling giảm ECS là hóa đơn CPFS giảm theo.” | CPFS tồn tại và provisioned capacity vẫn có phí. |
| “Dữ liệu được replication nên không cần backup.” | Xóa nhầm và ghi lỗi có thể replicate; cần recovery point. |

## 19. Câu hỏi tự đánh giá

1. Nêu ba đặc điểm khiến **CPFS** phù hợp hơn NAS cho một workflow HPC nhiều node, và một trường hợp ngược lại.
2. Vì sao bộ dữ liệu hàng triệu file 10 KiB có thể bị nghẽn metadata dù bytes/s thấp?
3. Phân biệt **CPFS-POSIX client** với **CPFS-NFS protocol service** về giao thức, cách mount và ba management ECS.
4. Một filesystem 3.600 GiB ở baseline 200 MB/s/TiB có throughput sơ bộ bao nhiêu MB/s?
5. Khi nào chọn DataFlow import metadata trước rồi lazy load; khi nào nên prefetch toàn bộ working set?
6. Vì sao fileset và NFS export directory không phải cùng một khái niệm?
7. Tại sao **LRS** không đủ nếu yêu cầu tiếp tục đọc/ghi khi cả một AZ lỗi?
8. Nếu đội chọn **ZRS General-purpose** nhưng vẫn dự định dùng DataFlow, điều kiện hỗ trợ nào phải được xem lại?
9. Một CKPT file vừa được cập nhật trên CPFS: tại sao chưa thể coi OSS có ngay bản mới?
10. Vì sao giới hạn network một ECS có thể làm benchmark kém hơn cấu hình throughput CPFS công bố?
11. Tại sao việc tạo POSIX mount target có thể phát sinh phí ECS dù team không tạo compute worker mới?
12. Tại sao RAM Admin không đồng nghĩa ứng dụng Linux có quyền ghi mọi thư mục trong CPFS?
13. Có thể thu nhỏ CPFS đã mua dư capacity ngay không? Nếu không, kế hoạch thay thế là gì?
14. Khi dùng CPFS cho ACK, vì sao phải kiểm tra static provisioning, OS, CPU architecture và cùng VPC?
15. Tính tổng **compute instance-hours** trong lab 16 ECS × 6 giờ/ngày × 14 ngày, và giải thích vì sao CPFS vẫn có thể bị tính **336 giờ**.

## 20. Tài liệu chính thức và hướng áp dụng

Các liên kết dưới đây từ tài liệu Alibaba Cloud được dùng để tham khảo kiến trúc/tính năng tính đến năm 2026. **Thông số, limit, billing và hỗ trợ có thể thay đổi theo version/region/edition**; trước production phải tra cứu tính năng trên account thực và các tài liệu tương ứng.

1. [CPFS — Product introduction](https://www.alibabacloud.com/help/en/cpfs/cpfs-product-introduction): đối chiếu General-purpose và CPFS for Lingjun, throughput/IOPS, redundancy.
2. [CPFS General-purpose — Product overview](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/product-overview/what-is-cpfs): high-throughput/IOPS, namespace và kịch bản HPC.
3. [CPFS General-purpose — Specifications](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/product-overview/product-specifications): 100/200 MB/s/TiB baseline, min capacity, step, LRS/ZRS và DataFlow support.
4. [NAS/CPFS — Selection guide](https://www.alibabacloud.com/help/en/nas/product-overview/how-do-i-select-file-systems): quyết định NAS/CPFS theo workload và giá.
5. [CPFS — Protocol services](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/user-guide/protocol-service-overview/): NFSv3, general-purpose/cache-accelerated, requirements và giới hạn.
6. [CPFS — Protocol service FAQ](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/user-guide/protocol-service-faq): POSIX vs NFS, chi phí và gợi ý file-size.
7. [CPFS — POSIX quick start](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/getting-started/getting-started-cpfs-posix): client, mount target và ba ECS quản lý.
8. [CPFS — NFS quick start](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/getting-started/getting-started-cpfs-nfs-recommended): protocol service, export directory và mount.
9. [CPFS — POSIX mount target management](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/user-guide/mount-targets-for-posix-clients): VPC, quota, client control-plane nodes.
10. [CPFS — DataFlow](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/user-guide/data-flow-overview/): import/export/lazy load/metadata và OSS.
11. [CPFS — DataFlow management](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/user-guide/manage-data-flows): fileset, OSS tags, versioning và điều kiện tạo.
12. [CPFS — Storage redundancy](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/user-guide/storage-redundancy): LRS/ZRS và vùng triển khai.
13. [CPFS — Billing overview](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/product-overview/cpfs-billing-overview): provisioned capacity, DataFlow, protocol service và POSIX nodes.
14. [CPFS — Billable items](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/product-overview/billable-items): công thức billing và phần miễn phí.
15. [CPFS — Monitor and alerts](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/user-guide/configure-a-basic-alert-rule): CloudMonitor alert rules.
16. [ACK — CPFS General-purpose volumes](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/user-guide/cpfs-volume-overview): CSI/static PV, NFS, node architecture và giới hạn.
17. [CPFS for Lingjun — Product overview](https://www.alibabacloud.com/help/en/cpfs/bmcpfs/product-overview/what-is-cpfs-for-lingjun): compute compatibility, AI training và performance.
18. [ACK Lingjun — CPFS volume](https://www.alibabacloud.com/help/en/ack/ack-lingjun-managed-clusters/user-guide/cpfs-for-lingjun-storage-volume/): CPFS for Lingjun với ACK Lingjun.

**Kết luận:** CPFS là lựa chọn đáng cân nhắc khi hệ thống cần **filesystem chia sẻ có parallel I/O**, đặc biệt là AI/HPC và xử lý dữ liệu từ nhiều node. Quyết định triển khai phải đi từ **workload measurement**, sau đó chọn **edition và client**, tính **capacity-to-throughput**, thiết kế **VPC/access/backup**, quyết định **DataFlow với OSS** nếu được hỗ trợ, và kiểm chứng **tổng chi phí vòng đời**. Với ứng dụng ít node, dữ liệu object hoặc I/O đơn giản, **NAS, OSS hoặc EBS có thể là phương án phù hợp hơn**.
