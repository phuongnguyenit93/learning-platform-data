# Ước lượng CPU, RAM, dung lượng và hiệu năng lưu trữ cho Sonatype Nexus Repository

> **Chương:** Cài đặt  
> **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`  
> **Mục tiêu:** Lập cấu hình hạ tầng cho Nexus Repository phục vụ chuỗi build và phát hành với Maven, npm, Docker; giải thích được cách chọn CPU, RAM, database, blob store và ngân sách I/O dựa trên lưu lượng thật.  
> **Phạm vi:** Nexus Repository 3 self-hosted, một node hoặc HA; số liệu tham chiếu tài liệu chính thức tại thời điểm 30/11/2026. Khuyến nghị theo profile chỉ là điểm khởi đầu; cần benchmark với workload và phiên bản được triển khai.

## 1. Vì sao phải sizing trước khi cài đặt?

Một Nexus Repository có thể vừa làm **hosted repository** để lưu artifact do CI/CD publish, vừa làm **proxy repository** để cache dependency từ Maven Central/npm registry/Docker Hub, rồi công bố một **group repository** để build agent tiêu thụ qua URL thống nhất. Dung lượng ổ đĩa tăng khi team release nhiều phiên bản hoặc cache phình to; độ trễ tăng khi lượng request đồng thời, thao tác metadata hoặc I/O database vượt khả năng phục vụ.

Sáu câu hỏi cần trả lời trước khi đặt máy:

1. Bao nhiêu request **trung bình, giờ cao điểm và đột biến ngắn**? Tỷ lệ đọc/ghi, cache hit/miss, kích thước response và concurrency là bao nhiêu?
2. Bao nhiêu artifact/asset cần giữ, theo từng định dạng Maven, npm, Docker? Retention, proxy cache, yêu cầu rollback và quy định sao lưu?
3. Chọn Community, Pro hay edition khác; license và cơ sở dữ liệu nào được hỗ trợ cho mức tải dự kiến?
4. Metadata/database ở đâu, blob store nằm ở ổ đĩa cục bộ, NFSv4 hay object storage? Độ trễ tới PostgreSQL/blob store?
5. Mức phục vụ chấp nhận được khi CI đông nhất là gì: p95/p99 latency, tỷ lệ request lỗi, thời gian publish/pull, RTO và RPO?
6. Khi nào cần mở rộng và ai chịu trách nhiệm giám sát dung lượng, IOPS, độ trễ và việc khôi phục?

**Không có cấu hình CPU/RAM/GB duy nhất phù hợp mọi Nexus.** Phần lớn độ trễ phụ thuộc I/O đĩa, mạng, backend database và cách client sử dụng repository; CPU vẫn quan trọng cho xử lý request, metadata, nén/giải nén, TLS và tác vụ nền. Sonatype cũng nhấn mạnh I/O là giới hạn hiệu năng phổ biến hơn CPU trong [System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html).

## 2. Hiểu đường đi dữ liệu để cấp đúng tài nguyên

```mermaid
flowchart LR
  CI["CI agents / developers\nMaven · npm · Docker"] -->|HTTPS: GET, HEAD, PUT, POST| LB["Reverse proxy / LB"]
  LB --> NR["Nexus Repository\nCPU · JVM heap · direct memory"]
  NR -->|Tra cứu metadata| DB["H2 nhúng hoặc\nPostgreSQL ngoài"]
  NR -->|Đọc / ghi file artifact| BS["Blob store\nSSD · NFSv4 · object store"]
  NR -->|Proxy cache miss| UP["Upstream registries"]
  BS -.-> BK["Sao lưu / DR"]
  DB -.-> BK
```

| Thành phần | Vai trò và kiểu tải | Chỉ báo bottleneck |
|---|---|---|
| Node Nexus | Xử lý giao thức repository, xác thực, truy vấn, tác vụ nền | CPU saturation, GC pause, heap/direct memory, queue, latency HTTP |
| Database H2/PostgreSQL | Cấu hình, component/asset metadata, chỉ mục và trạng thái | I/O latency, transaction time, active/pending connections, locks, dung lượng database |
| Blob store | Lưu binaries, manifests, metadata file và checksum | Đọc/ghi MiB/s, IOPS, latency, object API timeouts, số file/inode |
| Mạng | Trao đổi giữa client ↔ Nexus ↔ DB/blob store/upstream | Bandwidth, packet loss, RTT, số connection |
| Vùng tạm và log | Upload, tải tạm, log JVM/request và task | Ổ đĩa đầy, inodes cạn, filesystem read-only |

Trong cấu hình một node dùng H2, metadata và blob store có thể cùng nằm dưới **data directory**. Trong mô hình production dùng PostgreSQL, dữ liệu metadata thuộc database riêng; binary nằm trong blob store. **Group repository** là tập hợp đường truy cập tới các hosted/proxy thành viên, không phải một bản sao đầy đủ của mọi artifact; không nhân đôi nhu cầu storage chỉ vì một artifact được truy vấn qua URL group.

## 3. Tạo hồ sơ workload có thể đo được

Để tránh suy đoán từ số developer hoặc số repo, hãy thu thập dữ liệu ít nhất một chu kỳ release điển hình; nên có cả ngày build cao điểm và kỳ cleanup/backup.

| Đầu vào | Cách thu thập | Tại sao quan trọng |
|---|---|---|
| Request/s trung bình, p95/p99 theo các khoảng 1–5 phút, mức burst | Reverse proxy, access log, dashboard metrics | Chọn CPU, kết nối và dung lượng thông lượng |
| Tỷ lệ GET/HEAD, PUT/POST, response 2xx/4xx/5xx | Log Nexus/ingress | Đọc, ghi và request metadata gây tải khác nhau |
| MiB/s egress/ingress, phân vị kích thước artifact | Proxy/LB/network, repository metadata | Dự tính băng thông và hiệu năng blob store |
| Số request đồng thời và thời gian phục vụ | APM, load test, thời gian các job CI | Nhìn thấy queue và giới hạn thread |
| Số component, số asset, số blob, tổng bytes thực dùng | Nexus UI, blob store/metrics | Tính storage và theo dõi tăng trưởng |
| Số bản build giữ lại theo định dạng và retention | Chính sách release, lịch sử deploy | Xác định dữ liệu *phải* bảo toàn |
| Cache miss và tần suất cập nhật proxy | Proxy request logs và upstream logs | Ước lượng ghi cache và phụ thuộc mạng ngoài |
| Lịch task nền (cleanup, compact, backup, index) | Nexus Tasks, scheduler | Dự phòng I/O và thời gian bảo trì |

**Phân biệt bốn đại lượng dễ nhầm:**

- `rps` (*requests per second*) là tốc độ request, khác tổng request/ngày.
- `concurrency` là số request đang xử lý cùng lúc, không đồng nghĩa rps. Có thể ước lượng số request đồng thời ≈ throughput × response time, với các đại lượng cùng đơn vị và hệ thống ổn định.
- `component` là đơn vị package/version hoặc manifest theo format; `asset`/`blob` là file và dữ liệu nhị phân. Không lấy số component nhân kích thước trung bình một file khi một component có nhiều asset.
- Dung lượng **logical image** Docker không đồng nghĩa dữ liệu **unique bytes** thực ghi vào blob store do layer có thể được dùng chung. Đo byte tăng thực tế sau mỗi chu kỳ để hiệu chỉnh mô hình.

## 4. Lựa chọn profile CPU và RAM theo Sonatype

[System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html) công bố các profile của kiến trúc cloud-native tham khảo. Các giá trị dưới đây là **khuyến nghị mỗi node Nexus**, chưa bao gồm tài nguyên PostgreSQL ngoài, load balancer, object storage, backup, monitoring hoặc bộ nhớ hệ điều hành của dịch vụ khác.

| Profile | Lưu lượng mục tiêu (duy trì; burst) | Số node Nexus tối thiểu | vCPU mỗi node | RAM mỗi node |
|---|---|---:|---:|---:|
| XS | 100 rps; 150–200 rps | 1 | 4 | 16 GiB |
| S | 500 rps; 900–1.200 rps | 1 | 8 | 32 GiB |
| M | 4.000 rps; 6.000–8.000 rps | 3 | 8 | 32 GiB |
| L | 8.000 rps; 12.000–16.000 rps | 3 | 32 | 128 GiB |
| XL | 15.000 rps; tối đa 50.000 rps | 4 | 48 | 192 GiB |

Bảng phản ánh **kiến trúc tham khảo với giả định workload của Sonatype**, không phải hiệu năng bảo đảm cho mọi định dạng file hoặc đường truyền. Với Docker image nhiều GB, bottleneck mạng và blob store có thể đến trước CPU; với npm/Maven metadata dày đặc, số I/O nhỏ và database latency có thể chi phối.

### 4.1. Kiểm tra giới hạn edition và database trước khi dùng bảng

Hai nhóm giới hạn **khác nhau** cần đánh giá đồng thời:

- **Community Edition:** ngưỡng sử dụng được Sonatype công bố là **40.000 components** và **100.000 HTTP requests/ngày**; vượt ngưỡng có thể ngăn bổ sung component mới. Đây là hạn mức edition.
- **Embedded H2:** Sonatype chỉ hỗ trợ workload tối đa **100.000 components** hoặc **200.000 requests/ngày** trên H2 và **không hỗ trợ triển khai Nexus chạy H2 trong container**. Đây là giới hạn kiến trúc/database; **không mở rộng được quota của CE**.
- **PostgreSQL ngoài:** Sonatype khuyến nghị cho các triển khai production; **bắt buộc** với HA. Đặt PostgreSQL gần Nexus về network latency, cùng region nếu là cloud managed DB.
- Để đi qua 100.000 requests/ngày CE, trung bình ngày chỉ khoảng **1,16 rps** nếu trải đều 24 giờ. Do đó profile XS **100 rps duy trì** trong bảng không thể dùng để suy ra CE hoặc H2 có quyền/chịu được 8,64 triệu request mỗi ngày. Đối chiếu cả **quota, database support và profile**.

Tài liệu ref architecture đôi khi đưa H2 làm cấu hình XS tối giản dù baseline throughput của profile lớn hơn giới hạn H2 theo ngày. Trong thiết kế thực, **không lấy baseline rps để bỏ qua giới hạn H2**; chuyển PostgreSQL trước khi vận hành vượt ngưỡng được hỗ trợ.

### 4.2. CPU cần bao nhiêu?

Bắt đầu từ profile tương ứng, sau đó đo CPU thực tế theo **từng node** với workload gồm:

- Nhiều Maven build resolve dependency cùng lúc và upload SNAPSHOT.
- Npm install với hàng trăm package metadata/tarball, nơi nhiều HTTP request nhỏ.
- Docker pull/push có manifest và layer lớn, đặc biệt khi cùng lúc nhiều runner tải image.
- Nhiệm vụ nền: cleanup, compact blob store, backup, rebuild index, export/import.

Nếu CPU thường dưới giới hạn mà p95 latency vẫn tăng, xem I/O, DB pool, network và GC trước khi tăng vCPU. Với HA, số CPU tổng bằng **CPU mỗi node × số node**, nhưng phải tính **khả năng còn phục vụ sau khi một node mất**; không lấy tổng CPU chia đều và coi service vẫn đủ khi một node ngừng.

## 5. Tính RAM của JVM đúng cách

Nexus chạy trên JVM với ít nhất ba nhóm dùng RAM:

1. **Java heap** (cấu hình `-Xms` và `-Xmx`): object, metadata/cache trong ứng dụng.
2. **Direct/off-heap memory** (cấu hình `-XX:MaxDirectMemorySize`): NIO buffers và dữ liệu trao đổi ngoài heap.
3. **RAM khác:** metaspace, thread stacks, JIT/native allocations, page cache, kernel, hệ điều hành, agent giám sát.

Theo [Nexus Repository Memory Overview](https://help.sonatype.com/en/nexus-repository-memory-overview.html):

- `-Xms` và `-Xmx` **phải bằng nhau**; giới hạn heap thấp nhất theo tài liệu là **2703M**.
- Cần ngân sách RAM **cho cả heap và direct memory**; tránh cấp hết RAM cho `-Xmx`.
- Sonatype đặt nguyên tắc dự phòng **khoảng một phần ba RAM vật lý** cho hệ điều hành và hoạt động bên ngoài JVM. Với host riêng biệt, tổng giới hạn heap + direct memory nên nằm trong ngân sách khoảng **2/3 host RAM** và phải còn dư cho native overhead.
- Giá trị heap lớn hơn 8 GiB cần xem xét thu gom rác, heap occupancy, thời gian pause và thời gian warmup; với các bản dùng Java 21, kiểm tra bộ thu gom rác của runtime hiện tại thay vì sao chép flag dành riêng Java 8.
- Cấu hình ví dụ trong tài liệu Sonatype cũng có bảng memory cho PostgreSQL/H2 với heap và direct memory khá cao; **tự kiểm tra tổng giới hạn theo RAM host/container** khi lựa chọn, nhất là trong Kubernetes.

**Ví dụ ngân sách bảo thủ để bắt đầu đo thử**, không phải preset Sonatype bắt buộc:

| RAM dành riêng cho Nexus | Ví dụ max heap | Ví dụ max direct | Dự phòng danh nghĩa |
|---|---:|---:|---:|
| 16 GiB | 6 GiB | 4 GiB | ≥6 GiB cho OS/native/cache |
| 32 GiB | 12 GiB | 8 GiB | ≥12 GiB cho OS/native/cache |

Sự chênh giữa RAM vật lý và heap + direct **không hoàn toàn là RAM rảnh**: JVM còn metaspace/native, thread stacks và page cache. Những giá trị trên là **khởi điểm thận trọng cho benchmark**, không thể thay điều kiện sizing chính thức theo profile hoặc kết quả đo. Với tải yêu cầu heap cao hơn, tăng RAM host/container phù hợp thay vì chỉ tăng `-Xmx`.

### 5.1. Cấu hình trên máy cài bằng archive

Trên bản self-hosted dùng archive/native installation, chỉnh từng dòng trong `$install-dir/bin/nexus.vmoptions`:

```properties
-Xms6g
-Xmx6g
-XX:MaxDirectMemorySize=4g
```

Đây là **ba dòng memory minh họa** của host 16 GiB trong bảng trên; không xóa các option khác trong file cấu hình. Đảm bảo file thuộc quyền user chạy Nexus, thay đổi trong cửa sổ bảo trì và **restart** để JVM nhận cấu hình. `nexus.vmoptions` nằm trong installation directory nên phải kiểm tra sau mỗi lần nâng version.

### 5.2. Container và Kubernetes

Với **Nexus Repository 3.78 trở lên**, Sonatype hướng dẫn cấu hình JVM cho Docker image bằng biến **`INSTALL4J_ADD_VM_PARAMS`**; việc sửa `nexus.vmoptions` bên trong image không còn là cách có hiệu lực như trên archive.

```yaml
# Trích đoạn minh họa môi trường chạy Docker/Kubernetes.
env:
  - name: INSTALL4J_ADD_VM_PARAMS
    value: "-Xms6g -Xmx6g -XX:MaxDirectMemorySize=4g"
resources:
  requests:
    cpu: "4"
    memory: 16Gi
  limits:
    cpu: "4"
    memory: 16Gi
```

Chỉ dùng ví dụ làm ý tưởng khi triển khai. **Không copy nguyên khối YAML** vào `docker-compose.yml`: khóa `resources` ở ví dụ là của `containers[]` trong Kubernetes. Với Docker Compose phải khai báo theo cấu trúc file Compose tương ứng. Nếu chạy Pro/HA, xem thêm chart/operator được Sonatype hỗ trợ.

RAM limit của pod/container phải chứa cả heap, direct, native và overhead. Nếu `memory.limit` quá thấp, có thể bị OOMKilled dù heap chưa tới `-Xmx`. Nếu CPU limit đặt chặt, đo CPU throttling trước khi kết luận cần tăng heap.

## 6. Tính dung lượng lưu trữ từ vòng đời artifact

Nexus có ít nhất các loại dữ liệu sau; nên dự trù riêng để có thể mở rộng và sao lưu:

| Nhóm | Dữ liệu chứa | Cách dự trù |
|---|---|---|
| Installation directory | Binary ứng dụng, phiên bản cũ phục vụ rollback | Vài GB cộng chỗ cho bộ cài, update; tính theo số bản giữ lại |
| Data directory | Cấu hình, logs, temp, dữ liệu nhúng nếu H2, blob mặc định | Có đĩa nhanh, dư sức ghi và mở rộng; theo dõi riêng filesystem |
| Blob store file/object | Asset Maven/npm/Docker, index và metadata file trong blob | Tính theo bytes thực ghi, retention, cache và tăng trưởng |
| PostgreSQL | Database metadata và WAL/backups nếu external | Volume/managed DB riêng, IOPS và free space riêng |
| Backup, snapshot, DR | Bản chụp database, blob, cấu hình và khóa cần thiết | Dự trù bên ngoài volume production; tính số phiên bản lưu và thời gian restore |

[System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html) yêu cầu **luôn có ít nhất 4 GB dung lượng trống**; nếu dưới ngưỡng này database có thể chuyển sang **read-only mode**. Trong thực hành, phải cảnh báo và tăng dung lượng **từ rất trước** 4 GB, chẳng hạn ở mức 70%, 80%, 90% sử dụng tùy rủi ro và tốc độ tăng. Ngưỡng cảnh báo này là **quy tắc nội bộ đề xuất**, không phải số do Sonatype áp đặt.

### 6.1. Công thức ước lượng blob store

Sử dụng lượng dữ liệu thực giữ lại trong hosted repository, lượng cache có thể tăng của proxy và chi phí metadata:

\[
S_{\text{blob}} \approx S_{\text{Maven}} + S_{\text{npm}} + S_{\text{Docker}} + S_{\text{proxy}} + S_{\text{overhead}}
\]

Với từng lớp hosted có retention hữu hạn:

\[
S_{\text{format}} \approx
(\text{số bản phát hành/ngày}) \times
(\text{bytes mới thực ghi/bản}) \times
(\text{số ngày giữ})
\]

Sau đó chọn capacity provision:

\[
S_{\text{provision}} \geq S_{\text{blob}} \times (1+h)
\]

trong đó `h` là hệ số headroom vận hành do đội tự chọn (ví dụ **30%** trên dữ liệu dự báo). Nếu thiết kế mục tiêu “không quá 70% đầy”, thay vì cộng 30%, phải tính `S_blob / 0,70`, tương đương dự phòng lớn hơn. Hai công thức là **hai chính sách khác nhau**, không tráo đổi.

Trong [Storage Planning](https://help.sonatype.com/en/storage-planning.html), Sonatype mô tả blob dạng file có binary `.bytes` và tệp properties nhỏ, cùng metadata/block allocation. Khi đo dung lượng, số file rất lớn dù mỗi file nhỏ cũng tốn inode và block. Ước lượng overhead theo tài liệu cho file blob store là khoảng **1,5 × số blob × block size**; cần hiệu chỉnh bằng số thực tế và filesystem, không coi ước lượng này bao hết log, database hoặc backup.

**Lưu ý theo định dạng:**

- **Maven:** một GAV version có thể gồm POM, JAR, source, javadoc, checksum, metadata; tính **tổng asset bytes**, chú ý SNAPSHOT nhiều build.
- **npm:** tính package tarballs và metadata, số version giữ lại của hosted, proxy cache tăng theo số dependency.
- **Docker/OCI:** tính **bytes layer/manifest mới duy nhất**, không mặc định mỗi tag chứa một image đầy đủ; tags, manifests và layer có thể dùng chung dữ liệu. Ước lượng bằng thực đo, có xét image lớn hay không.
- **Hosted vs proxy:** release nội bộ bắt buộc giữ theo retention; cache proxy có thể thay đổi khi nhiều pipeline đổi dependency, dùng thêm headroom cho cache miss/pull mới.
- **Group repository:** không lấy dung lượng một hosted và nhân thêm vì nằm trong group.

### 6.2. Bài toán ví dụ có đơn vị

Giả sử số liệu giả định của ba team CI/CD trong 1 tháng, quy đổi theo **GB thập phân** (1 GB = 10^9 bytes):

| Nguồn | Dữ liệu đầu vào | Dung lượng dự báo |
|---|---|---:|
| Maven hosted | 30 builds/ngày × 150 MB asset mới/build × 14 ngày giữ | 63 GB |
| Docker hosted | 12 images/ngày × 650 MB layer mới thực ghi/image × 30 ngày giữ | 234 GB |
| npm hosted | 20 versions/ngày × 15 MB/version × 30 ngày giữ | 9 GB |
| Proxy caches | Hiện đo 120 GB; giả định tăng 30% | 156 GB |
| File metadata và block overhead | Giả định kiểm tra bằng đo thử | 6 GB |
| **Tổng blob dự báo** | | **468 GB** |

Nếu đội chọn **headroom cộng 30%** thì:

\[
S_{\text{provision}} \geq 468 \times 1,30 = 608,4\ \text{GB}
\]

Chọn volume blob có thể mở rộng, ví dụ **750 GB đến 1 TB**, tùy thời gian mua thêm đĩa, nhu cầu phát hành và rủi ro growth; **không bao gồm** PostgreSQL, log/tmp, vùng thao tác khi migrate, snapshot và backup riêng. Nếu chính sách yêu cầu chỉ sử dụng tối đa 70% dung lượng thì cần tối thiểu `468 / 0,70 ≈ 669 GB` trước các khoản riêng.

Con số **650 MB layer mới/image** là giả định của ví dụ, **không** lấy từ kích thước `docker images` hoặc size hiển thị của manifest. Nếu team chia sẻ base image/layer thì bytes mới thực ghi có thể thấp hơn nhiều; nếu mỗi image đóng gói dữ liệu độc lập sẽ cao hơn. Đo tăng trưởng từ blob store giữa hai đợt build để thay giả định.

### 6.3. Tính tăng trưởng và cửa sổ mở rộng

Với usage hiện tại `U`, capacity `C`, tăng trưởng ròng trung bình `g` GB/ngày, mức an toàn nội bộ `q` (ví dụ q = 0,8), số ngày ước lượng trước khi chạm ngưỡng:

\[
T = \frac{qC-U}{g}, \qquad g>0
\]

Ví dụ volume 1.000 GB, đang dùng 650 GB, tăng ròng 5 GB/ngày, ngưỡng cảnh báo 80%:

\[
T = \frac{0,8 \times 1000 - 650}{5} = 30\ \text{ngày}
\]

Lên lịch mở rộng trước thời điểm đó, có xét thời gian phê duyệt, bảo trì, kiểm tra backup và mùa release. Nếu tốc độ tăng không đều, dùng p95 hoặc kịch bản cao điểm thay vì chỉ lấy trung bình tháng.

### 6.4. Xóa logic không chắc đã thu hồi ngay dung lượng vật lý

Xóa component hoặc chạy cleanup có thể **soft-delete** blob; dung lượng vật lý chỉ được thu hồi sau các tác vụ compact phù hợp. Vì vậy:

- Không ước lượng dung lượng dựa vào “đã xóa bao nhiêu component” mà thiếu số **bytes thực thu hồi**.
- Dự phòng tạm thời cho bulk migration, import, restore và công việc có thể tạo bản sao trung gian.
- Không sửa/xóa trực tiếp file trong blob store bằng thao tác shell; điều này có thể gây lệch dữ liệu với database.
- Không chạy compact hoặc task sửa chữa nặng đúng lúc release cao điểm; kiểm tra ảnh hưởng I/O và phiên bản trước khi vận hành.

## 7. Hiệu năng I/O: latency, IOPS, throughput và mạng

Disk size chỉ giải quyết “chứa được bao nhiêu”. Hệ thống còn phải **đọc và ghi đủ nhanh**.

| Metric | Ý nghĩa | Dấu hiệu cần xem |
|---|---|---|
| **IOPS** | Số thao tác I/O mỗi giây | Nhiều file nhỏ, metadata, PostgreSQL random I/O |
| **Throughput (MiB/s)** | Số bytes đọc/ghi mỗi giây | Docker layer lớn, file Maven, backup/restore |
| **Latency p95/p99 (ms)** | Độ trễ của I/O hoặc HTTP request | Độ trễ DB/blob tăng theo concurrency |
| **Queue depth / await** | Đợi thiết bị lưu trữ | Device đạt IOPS limit, write backlog |
| **Network bandwidth / RTT** | Trao đổi dữ liệu giữa client-Nexus-DB-blob | Egress bão hòa, object store khác region, timeout |

Công thức xấp xỉ lưu lượng tải nhị phân:

\[
B_{\text{read}}(\text{MiB/s}) \approx
R_{\text{read}}(\text{req/s})\times
\overline{s}(\text{MiB/request})
\]

Nếu có **40 GET/s** thực sự truyền file trung bình **2 MiB**, cần khoảng **80 MiB/s** payload egress, tương đương **~671 Mbit/s** chưa tính TLS, HTTP, retry và overhead. Đường truyền 1 Gbit/s có thể sát trần khi thêm spike, upload và request từ upstream. Đây là ví dụ **cho gói thương mại/kiểm thử lưu lượng**, không giả định CE hoặc H2 hỗ trợ duy trì 40 rps cả ngày. Khi phần lớn request là `HEAD` hoặc metadata nhỏ, dùng kích thước thực thay vì 2 MiB.

### 7.1. Chọn lưu trữ theo độ nhạy latency

**Metadata database và dữ liệu nhúng cần đĩa nhanh:** ưu tiên SSD/NVMe có IOPS ổn định, latency thấp; PostgreSQL nên đặt gần Nexus và dùng volume hỗ trợ random I/O/WAL. **Blob store** cần capacity và throughput; SSD file-based thường nhanh hơn object storage trong kịch bản I/O đồng bộ.

Theo [Storage Planning](https://help.sonatype.com/en/storage-planning.html):

- **Local filesystem/blob:** thường là lựa chọn có độ trễ thấp; sizing cả IOPS và throughput, không chọn chỉ theo GB.
- **NFSv4-compatible** có thể dùng nếu bảo đảm tính năng, latency và mount đúng; **NFSv3 không được hỗ trợ**, tương tự những filesystem bị Sonatype đánh dấu không hỗ trợ. Không coi một NFS share chậm là tương đương SSD.
- **Cloud object store (S3, Azure, GCS tùy edition/version):** cần chạy Nexus trong **cùng cloud/region** với object store. Sonatype lưu ý object store có thể chậm hơn file blob store tới khoảng ba lần trong một số điều kiện; cần benchmark với request pattern thật.
- **S3-compatible storage:** từ Nexus 3.87.x, Sonatype chuyển AWS SDK lên nhánh 2.x; kiểm tra compatibility của backend S3 tương thích trước khi nâng cấp.
- **Group blob store:** cấu hình tính năng Pro khi phù hợp; không chia blob thành quá nhiều store nhỏ theo từng repo vì ảnh hưởng quản lý, tìm kiếm, cleanup và hiệu năng.

[Kiến trúc AWS profile XS](https://help.sonatype.com/en/nexus-repository-xs-aws-reference-architecture.html) sử dụng NVMe SSD cục bộ, **tối thiểu 200 GB cho application/operational data**, **200 GB cho blob storage** và **tối thiểu 2.000 IOPS** trong thiết kế tham khảo. Đây là baseline của một **kiến trúc cụ thể**, không phải “mọi Nexus cần chính xác 2.000 IOPS” hay dữ liệu Docker lớn sẽ vừa trong 200 GB.

### 7.2. Mạng và đồng bộ dữ liệu

Các đường mạng cần tính riêng:

1. **CI/client ↔ Nexus:** tải artifact, push Docker, metadata; ưu tiên cấu hình HTTPS reverse proxy và đường truyền đủ băng thông.
2. **Nexus ↔ PostgreSQL:** nhạy latency; database cùng region, không đặt qua WAN.
3. **Nexus ↔ blob store/cloud:** thông lượng large objects và số round-trip có thể rất lớn; đo retry/timeout.
4. **Nexus ↔ upstream proxy:** khi cache miss, response time phụ thuộc CDN/registry bên ngoài; nhiều request từ client đồng thời có thể khuếch đại traffic.
5. **Nexus ↔ backup/DR:** đồng bộ/snapshot chiếm I/O và mạng, nên lên lịch cùng nhu cầu restore.

Không tối ưu bằng cách tăng số thread Jetty hàng loạt để “đạt rps” khi backend I/O đã nghẽn; điều đó có thể làm tăng queue và áp lực lên database/blob.

## 8. Sizing PostgreSQL và HA

**PostgreSQL không miễn phí tài nguyên.** Trên một VM chạy cùng Nexus, RAM/CPU dành cho PostgreSQL phải được trừ khỏi ngân sách host trước khi cấp JVM; với production nên xem xét tách database để tránh cạnh tranh I/O. Sonatype khuyến nghị **external PostgreSQL** và yêu cầu kết nối độ trễ thấp. Các phiên bản hiện tại cần PostgreSQL còn được upstream hỗ trợ và extension **`pg_trgm`**; database user phải là owner theo hướng dẫn Sonatype.

Theo bảng PostgreSQL tại [System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html), profile cloud-native tham khảo:

| Profile | PostgreSQL tham khảo | vCPU | RAM |
|---|---|---:|---:|
| XS | Có thể dùng H2 trong mẫu tối giản, nếu vẫn thỏa mọi giới hạn H2 | — | — |
| S | `db.r8g.large` | 2 | 16 GiB |
| M | `db.r8g.2xlarge` (HA) | 8 | 64 GiB |
| L | `db.r8g.4xlarge` (HA) | 16 | 128 GiB |
| XL | `db.r8g.8xlarge` (HA) | 32 | 128 GiB |

Giá trị theo **profile tham khảo** cần kiểm tra engine/version/region và mô hình managed DB tương ứng. PostgreSQL active/active với hai writer **không** được Nexus hỗ trợ; thiết kế HA database theo một writer và standby/read replica/failover được nhà cung cấp hỗ trợ. Dung lượng database, WAL, connection limits, latency và backup phải sizing riêng bằng thử tải.

**HA Nexus** cần các node Nexus và external PostgreSQL, các storage backend dùng chung/phù hợp và routing từ load balancer. Không đạt HA bằng cách trỏ hai process Nexus độc lập vào cùng data directory mà thiếu topology được hỗ trợ. Từng node phải đạt khuyến nghị CPU/RAM **riêng**, đồng thời chừa headroom khi mất một node, bảo trì rolling upgrade hoặc backend chậm.

## 9. Kiểm tra trên máy Linux và trong Nexus

Các lệnh sau **chỉ đọc**, áp dụng khi có quyền truy cập host và công cụ tương ứng. Chạy trên đúng node, đúng mount và khoảng tải đại diện. Với instance lớn, thao tác thống kê toàn bộ blob store có thể tốn I/O: ưu tiên dashboard/storage metrics hoặc phép đo lấy mẫu.

### 9.1. Linux host và filesystem

```bash
# CPU, RAM, swap và load (Linux)
nproc
free -h
uptime
vmstat 1 5

# Dung lượng filesystem và inode
df -h /opt/sonatype-work/nexus3
df -i /opt/sonatype-work/nexus3

# I/O theo device; cần gói sysstat
iostat -xz 1 5
```

Các đường dẫn là ví dụ. Nếu blob store nằm trên volume khác, chạy `df`/`iostat` trên đúng volume. Không kết luận SSD đủ nhanh chỉ từ %util; xem độ trễ await, queue, throughput trong cùng thời điểm xảy ra chậm và đối chiếu giới hạn do nhà cung cấp volume công bố.

### 9.2. Quan sát container/Kubernetes

```bash
# Docker: thay tên container theo môi trường
docker stats nexus

# Kubernetes: cần metrics-server và quyền phù hợp
kubectl top pods -n <namespace>
kubectl top nodes

# Kiểm tra requests/limits và tình trạng OOMKilled, restart
kubectl describe pod <nexus-pod> -n <namespace>
```

Phân biệt CPU thực sự dùng, CPU throttling và network I/O. Nếu OOMKilled, kiểm tra **container memory limit** cùng `-Xmx`, direct memory, native overhead và các sidecar thay vì chỉ xem tổng RAM VM.

### 9.3. API trạng thái và Prometheus

Nexus cung cấp:

- `GET /service/rest/v1/status`: có thể phục vụ **đọc**.
- `GET /service/rest/v1/status/writable`: có thể phục vụ **đọc và ghi**.
- Từ Nexus **3.81+**, Prometheus metrics ở `/service/rest/metrics/prometheus`; các bản cũ hơn dùng `/service/metrics/prometheus`. Cần quyền `nx-metrics-all` khi truy cập metrics.

Ví dụ:

```bash
# NEXUS_URL được thiết lập sẵn, ví dụ https://nexus.example.internal
curl --fail --silent --show-error "$NEXUS_URL/service/rest/v1/status"
curl --fail --silent --show-error "$NEXUS_URL/service/rest/v1/status/writable"

# Truy cập endpoint Prometheus bằng account/credential chỉ-đọc đã cấp
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  "$NEXUS_URL/service/rest/metrics/prometheus"
```

Không hardcode password trong script CI hoặc file cấu hình public; dùng secret manager. [Status API](https://help.sonatype.com/en/status-api.html) **không thay health check của ổ đĩa, network, database ngoài**, dù HTTP 200; cần monitoring hệ điều hành, DB và blob store riêng.

### 9.4. Bộ biểu đồ và cảnh báo khởi đầu

| Theo dõi | Tín hiệu và hành động |
|---|---|
| Request/s, lỗi 5xx, p95/p99 HTTP theo route/format | Phân tích biến động CI, cache miss, overload và tác vụ nền |
| Heap used/committed, direct memory, GC pause, OOM | Điều chỉnh memory budget dựa trên áp lực thực tế |
| CPU vCPU saturation, throttling | Tăng tài nguyên nếu CPU thực sự là nút thắt |
| DB query latency, connections active/pending, WAL, disk queue | Kiểm tra index, IOPS, network latency, DB instance |
| Blob store used/available, growth GB/ngày, read/write latency | Mở rộng volume, tối ưu retention, đặt lịch compact |
| Disk free bytes, inodes, filesystem latency | Cảnh báo sớm trước khi đụng ngưỡng 4 GB |
| Băng thông/RTT client, DB, blob, upstream | Kiểm tra NIC/egress, route, cùng region và timeout |
| Backup duration, size, restore time | Bảo đảm dung lượng và RTO/RPO thực tế |

Các ngưỡng cụ thể như “cảnh báo 80% disk” hay “p95 dưới 500 ms” là **mục tiêu nội bộ** cần ghi rõ, không phải SLA mặc định của Nexus. Với trường hợp không có số liệu, phải tạo baseline trước khi chỉnh cấu hình hoặc mua thêm thiết bị.

## 10. Benchmark theo đường đi thực tế của CI/CD

Thử tải trên môi trường tương tự production và dữ liệu đại diện. Một quy trình kiểm thử hữu ích:

1. **Baseline:** ghi version Nexus, edition, backend DB/blob, JVM options, CPU/RAM, volume IOPS/throughput, round-trip DB/object store, size dữ liệu và số repo.
2. **Maven:** chạy đồng thời nhiều `mvn dependency:go-offline` hoặc build thật qua group repo; đo cold-cache, warm-cache và upload `SNAPSHOT`. Phân biệt lỗi 404 upstream với lỗi do tải.
3. **npm:** chạy `npm ci` với lockfile thật qua proxy/group; ghi tổng requests, metadata vs tarball, cold/warm response và số version cache.
4. **Docker:** pull/push images nhiều layer kích thước khác nhau ở concurrency thực; đo bytes truyền, latency của manifest, layer, registry authentication.
5. **Task nền:** lặp bài thử khi cleanup, compact, backup hoặc reindex hoạt động trong cửa sổ được phép; đánh giá tác động tới publish/download.
6. **Sự cố và khả năng phục hồi:** kiểm thử reboot/rolling restart, failover DB/network/storage (nếu hạ tầng hỗ trợ), khả năng khôi phục từ backup và thời gian phục vụ trở lại.
7. **Kết luận:** đối chiếu SLO, sử dụng CPU/heap/direct/DB/IOPS/băng thông, xác định bottleneck và chỉ điều chỉnh **một nhóm biến mỗi vòng** rồi đo lại.

**Tách hai chế độ thử:** cold cache cần chuẩn bị sạch trên môi trường test; warm cache kiểm tra tải lặp. Không xóa dữ liệu hoặc ép tái cache proxy trên instance production chỉ để benchmark. Tránh load-test vượt quota/giới hạn của edition và database mà hệ thống được phép sử dụng.

```mermaid
flowchart TD
  A["Đo traffic và storage thực"] --> B["Chọn edition + DB + profile"]
  B --> C["Tính RAM, blob GB, IOPS, mạng"]
  C --> D["Chạy test Maven/npm/Docker"]
  D --> E{"Đạt SLO + đủ headroom?"}
  E -->|Có| F["Chốt thiết kế và ngưỡng giám sát"]
  E -->|Không| G["Xác định bottleneck: CPU / JVM / DB / blob / mạng"]
  G --> H["Điều chỉnh đúng tầng và kiểm thử lại"]
  H --> D
```

## 11. Các sai lầm gây under-provisioning

| Lỗi phổ biến | Hệ quả | Cách sửa |
|---|---|---|
| Cấp RAM chỉ dựa trên `-Xmx` | OOMKilled dù Java heap chưa đầy | Tính thêm direct/native/cache và giới hạn container |
| Lấy GB Docker image nhân số tag | Thường sai vì manifest và layer có thể tái sử dụng | Dùng tốc độ tăng **unique bytes thực ghi** |
| Dùng H2 cho mọi quy mô vì cài đặt đơn giản | Vượt giới hạn hỗ trợ H2, không phù hợp HA | Sizing và triển khai PostgreSQL theo profile |
| Cho rằng 100 rps profile XS = CE được chạy 100 rps 24/7 | Vượt hạn mức request/ngày của CE | Kiểm tra edition quota song song với throughput |
| Cấp đủ GB nhưng bỏ qua IOPS/latency | Publish/download chậm khi nhiều request | Benchmark I/O và đặt DB/blob gần Nexus |
| Đặt Nexus và object store khác region | Nhiều round-trip, timeout và chi phí mạng | Triển khai cùng region, đo thực tế |
| Xóa artifact để giải phóng dung lượng ngay | Soft-delete còn chiếm chỗ trước compact | Theo dõi bytes vật lý, thực hiện cleanup/compact đúng quy trình |
| Dùng cùng volume cho data, WAL, backup mà không phân ngân sách | Cùng lúc full disk hoặc nghẽn I/O | Tách quota/volume và tính cả không gian recovery |
| Xem HTTP status 200 là đủ khỏe | Không phát hiện filesystem/DB chậm | Kết hợp status API với host/DB/blob telemetry |
| Thêm nhiều blob stores theo từng repo | Chi phí quản trị/task/index tăng | Tổ chức theo loại tải và vòng đời, hạn chế phân mảnh |

## 12. Bài tập thực hành và mẫu sizing

**Bài toán:** một nhóm có 20 service Java, 10 service Node.js, 15 image Docker. Pipeline tập trung trong 2 giờ sau giờ làm việc; dependency đi qua Maven/npm/Docker proxy, release được publish lên hosted. Nhóm cần giữ release 60 ngày, bản preview 14 ngày, backup có thể phục hồi trong 2 giờ.

Điền bảng bằng **số đo hoặc giả định có ghi nguồn**:

```text
Nexus version / edition: _________________________________________
H2 hay PostgreSQL; nếu PostgreSQL, vị trí và profile: ______________
Deployment: VM / container / Kubernetes / HA: ______________________
Requests trong 24h và cao điểm req/s (1 phút, 5 phút): _____________
GET/HEAD/PUT/POST; % cache miss: __________________________________
p50/p95/p99 response size (MiB), egress/ingress MiB/s: ______________
Client concurrency / burst concurrency: ___________________________
Số hosted Maven/npm/Docker artifacts và retention: _________________
Số proxy cache hiện tại và tăng trưởng GB/ngày: ____________________
Bytes blob mới/ngày theo loại (đo thực tế): ________________________
Tổng file blob dự báo + metadata/block overhead: __________________
Headroom policy / dung lượng cấp mới: _____________________________
App node(s): số node, vCPU/node, RAM/node: _________________________
JVM heap/direct; RAM native + OS còn lại: __________________________
DB IOPS, p95 latency, capacity + WAL: _____________________________
Blob store backend, IOPS, throughput, p95 latency: _________________
Băng thông client-Nexus, Nexus-DB, Nexus-blob, Nexus-upstream: _____
Backup/snapshot riêng, retention, RPO và RTO: ______________________
Ngưỡng alert & ngày phải mở rộng: __________________________________
Kết quả load test & nút thắt: _____________________________________
Quyết định cuối cùng và người chịu trách nhiệm: ___________________
```

**Yêu cầu giải thích:** (a) chọn profile XS/S/M hoặc lớn hơn dựa trên rps và mix artifact; (b) chứng minh dung lượng blob theo retention và số bytes mới; (c) chứng minh RAM đủ cho heap/direct/native; (d) kiểm tra hỗ trợ H2/CE hay cần PostgreSQL/edition phù hợp; (e) nêu rủi ro khi mất một node hoặc full disk.

### Câu hỏi tự kiểm tra

1. Vì sao 4 vCPU, 16 GiB RAM và 200 GB blob của một kiến trúc tham khảo không đủ để khẳng định một hệ thống Docker registry đã được sizing đúng?
2. Một pod bị OOMKilled nhưng metrics cho thấy heap mới dùng 60%. Còn những vùng memory nào phải xem?
3. H2 có giới hạn hỗ trợ 200.000 requests/ngày, CE có quota 100.000 requests/ngày. Với CE chạy H2, lấy ngưỡng nào để bảo vệ quy trình publish?
4. Vì sao database cần storage latency thấp ngay cả khi blob store có throughput cao?
5. Nếu cleanup đã xóa phiên bản cũ mà `df -h` chưa giảm, phải kiểm tra điều gì?
6. Khi lưu Docker image trên object store khác region với Nexus, request có thể chậm vì những yếu tố gì?
7. Nếu 40 GET/s chuyển 2 MiB/request, 1 Gbit/s có đủ headroom cho toàn bộ request publish/pull và backup không?
8. Để giữ 14 ngày artifact thử nghiệm và 90 ngày release production, tại sao không thể chỉ lấy số artifact trung bình/ngày nhân 14?
9. Có thể cộng RAM của hai node HA để kết luận một node còn lại đủ tải khi node kia chết không?
10. Trước khi nâng volume từ 750 GB lên 1 TB, cần kiểm tra những thông số nào ngoài `used bytes`?

## 13. Tài liệu nguồn để đối chiếu

Nội dung và số liệu khuyến nghị cần kiểm tra lại tại thời điểm triển khai vì Sonatype cập nhật database support, edition, reference architecture và JVM options theo từng phiên bản.

1. [Sonatype Nexus Repository System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html) — CPU/RAM theo profile, database, file system, dung lượng trống tối thiểu.
2. [Nexus Repository Memory Overview](https://help.sonatype.com/en/nexus-repository-memory-overview.html) — heap/direct/native và nguyên tắc dự phòng RAM.
3. [Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html) — `nexus.vmoptions`, `INSTALL4J_ADD_VM_PARAMS`, data directory và tmp.
4. [Storage Planning](https://help.sonatype.com/en/storage-planning.html) — cách ước lượng blob store, I/O và bố trí file/object storage.
5. [Storage Guide](https://help.sonatype.com/en/storage-guide.html) — binary, metadata, soft delete/hard delete.
6. [Blob Stores](https://help.sonatype.com/en/blob-stores.html) — filesystem backend, NFSv4 và cloud stores.
7. [Nexus Repository AWS Size XS Reference Architecture](https://help.sonatype.com/en/nexus-repository-xs-aws-reference-architecture.html) — ví dụ baseline SSD/IOPS cụ thể.
8. [Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html) — quota CE và quyền tính năng storage/HA.
9. [Prometheus](https://help.sonatype.com/en/prometheus.html) và [Status API](https://help.sonatype.com/en/status-api.html) — quan sát tình trạng dịch vụ.
10. [Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html) — retention, blob store, monitoring và lịch tác vụ.

> **Tiêu chí hoàn thành sizing:** bảng ước lượng có **đầu vào đo được**, từng profile và backend được kiểm tra **giới hạn hỗ trợ**, dung lượng dự phòng và restore được tính, benchmark đạt SLO trong **giờ CI cao điểm** và có cảnh báo mở rộng trước khi chạm giới hạn tài nguyên.
