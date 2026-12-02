# Chọn instance family, CPU, RAM và kiến trúc bộ xử lý cho Alibaba Cloud ECS

## 1. Mục tiêu và phạm vi

**Elastic Compute Service (ECS)** là dịch vụ máy chủ ảo của Alibaba Cloud, giúp triển khai ứng dụng trong VPC mà không phải quản lý máy chủ vật lý. Trong module **CLOUD_PROVIDERS_ALIBABA**, ECS có thể chạy ứng dụng Spring Boot, web server, worker xử lý dữ liệu, thành phần container hoặc dịch vụ nội bộ kết nối OSS, cơ sở dữ liệu, serverless và hệ thống sự kiện. Chọn cấu hình ECS là quyết định ảnh hưởng trực tiếp đến **hiệu năng, độ ổn định, khả năng mở rộng, bảo mật và chi phí**.

Bài học thuộc chương **Máy chủ ảo ECS**, đi sâu vào câu hỏi **“Chọn instance family, CPU, RAM và kiến trúc bộ xử lý như thế nào?”**. Sau khi học, bạn có thể:

1. Đọc tên ECS instance type và suy ra họ tài nguyên, loại CPU, thế hệ và cấu hình vCPU/RAM theo quy ước.
2. Phân biệt các nhóm **general-purpose (g)**, **compute-optimized (c)**, **memory-optimized (r)** cùng những họ đặc thù.
3. Tính nhu cầu vCPU và bộ nhớ ban đầu từ các chỉ số vận hành, rồi chọn cấu hình có khoảng dự phòng hợp lý.
4. So sánh **x86-64 Intel/AMD** và **Arm64 YiTian** theo tính tương thích image, binary, container, Java và native dependency.
5. Nhận biết tình huống nghẽn CPU, RAM, network hoặc cloud disk để tránh nâng cấp sai tài nguyên.
6. Thiết kế cách thử tải, đo lường, lựa chọn chi phí và thay đổi cấu hình an toàn.

**Giới hạn:** Ví dụ instance type chỉ minh họa quy ước và tỷ lệ thông dụng. Alibaba Cloud có thể thay đổi loại instance có bán, số liệu hiệu năng, quota, giá và tính năng theo region/AZ. Khi đặt mua, phải đối chiếu trang **ECS Instance Families**, **ECS Instance Type Selection**, bảng giá và trạng thái còn tài nguyên trong vùng triển khai thực tế.

## 2. Tách instance family, instance type và máy chủ ECS

Một ECS hoàn chỉnh gồm nhiều quyết định:

| Quyết định | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Instance family** | Dòng phần cứng/hiệu năng theo nhu cầu | g9i, c9i, r9i |
| **Instance type/size** | Cấu hình cụ thể của dòng đó | ecs.g9i.xlarge |
| **Architecture** | Tập lệnh của CPU/kiến trúc chạy binary | x86-64 hoặc Arm64 |
| **Image** | Hệ điều hành/ảnh khởi tạo phù hợp kiến trúc | Linux x86_64 hay Linux aarch64 |
| **System/data disk** | Ổ đĩa, hiệu năng và dung lượng | ESSD phù hợp IOPS/throughput |
| **Network** | VPC, vSwitch, ENI, private/public IP, bandwidth | vSwitch trong AZ-A |
| **Billing** | Cách trả tiền và vòng đời | Pay-as-you-go, subscription, spot nếu hỗ trợ |

**Instance family** là nhóm các type có đặc điểm phần cứng và tỷ lệ CPU/RAM tương đồng. **Instance type** là một cấu hình cụ thể trong nhóm, xác định số vCPU, RAM và các hạn mức hiệu năng như network bandwidth, packet rate hoặc disk I/O.

Không thể đánh giá máy chủ chỉ bằng “có 8 vCPU và 32 GiB RAM”. Hai instance cùng số CPU/RAM nhưng khác thế hệ, CPU vendor, storage/network limit hoặc mô hình chia sẻ tài nguyên có thể cho hiệu năng khác nhau dưới cùng workload.

~~~mermaid
flowchart TD
    Goal["Yêu cầu ứng dụng và SLO"] --> Family["Chọn instance family"]
    Family --> Size["Chọn vCPU/RAM và instance size"]
    Size --> Arch["Chọn kiến trúc CPU và image"]
    Arch --> IO["Kiểm tra disk/network/ENI/GPU"]
    IO --> Avail["Kiểm tra region/AZ, quota và tồn kho"]
    Avail --> Benchmark["Benchmark và đánh giá chi phí"]
    Benchmark --> Deploy["Triển khai, đo và điều chỉnh"]
~~~

## 3. Đọc tên ECS instance type

Alibaba Cloud thường đặt tên theo mẫu:

~~~text
ecs.<family>.<size>
~~~

Ví dụ **ecs.g9i.xlarge**:

- **ecs**: mã dịch vụ Elastic Compute Service.
- **g**: nhóm general-purpose, thường 1 vCPU : 4 GiB RAM.
- **9**: thế hệ của family.
- **i**: hậu tố chỉ CPU Intel trong quy ước của những family này.
- **xlarge**: size thường tương ứng 4 vCPU; family g cho 16 GiB RAM.

Ví dụ **ecs.c9i.2xlarge**: family compute-optimized c9i; size 2xlarge thường là **8 vCPU** và tỷ lệ 1:2 nên RAM **16 GiB**.

Ví dụ **ecs.r9i.2xlarge**: family memory-optimized r9i; size 2xlarge thường là **8 vCPU**, tỷ lệ 1:8 nên RAM **64 GiB**.

### 3.1. Quy ước kích thước phổ biến

| Size | Số vCPU theo quy ước thông dụng |
| --- | ---: |
| small | 1 |
| large | 2 |
| xlarge | 4 |
| 2xlarge | 8 |
| 3xlarge | 12 |
| 4xlarge | 16 |
| 8xlarge | 32 |
| 16xlarge | 64 |

**Lưu ý:** Đây là quy tắc đọc tên cho nhiều họ ECS phổ biến; một số family đặc biệt có hậu tố và quy tắc kích thước khác. Luôn dùng bảng thông số chính thức của **đúng instance type** để xác nhận.

### 3.2. Hậu tố bộ xử lý và tính năng

| Hậu tố ví dụ | Ý nghĩa trong các family liên quan |
| --- | --- |
| **i** | Intel |
| **a** | AMD |
| **ae** | AMD-enhanced |
| **y** | Alibaba Cloud YiTian, kiến trúc Arm |
| **ne / nex** | Nâng cao khả năng network của một số family |
| **se** | Nâng cao khả năng storage của một số family |

Các ký tự không thể được diễn giải tách khỏi toàn bộ family. Đặc biệt, một ký tự **i** trong tên họ local SSD hoặc chuỗi GPU có thể mang ý nghĩa khác cách đọc hậu tố Intel. Bảng quy ước instance naming của ECS mới là nguồn quyết định.

**Thế hệ cao hơn** thường đem lại công nghệ mới, nhưng không thể suy ra rằng mỗi vCPU của mọi thế hệ cao hơn đều nhanh hơn với mọi workload. Việc đo CPU feature, tần số, latency, network, disk và giá phải dựa trên loại instance và ứng dụng thật.

## 4. Chọn nhóm instance family theo tài nguyên chi phối

Ba nhóm đầu tiên nên xem khi triển khai ứng dụng doanh nghiệp thường là **c**, **g** và **r**.

| Family | Tỷ lệ vCPU : RAM phổ biến | Phù hợp với | Cần chú ý |
| --- | --- | --- | --- |
| **c — compute-optimized** | 1 : 2 GiB | CPU-bound API, batch, mã hóa, phân tích và một số web worker | RAM có thể hạn chế với ứng dụng cache/JVM lớn |
| **g — general-purpose** | 1 : 4 GiB | Spring Boot, API, web server, ứng dụng doanh nghiệp, worker cân bằng | Cần kiểm tra bottleneck thực tế |
| **r — memory-optimized** | 1 : 8 GiB | Cache, in-memory analytics, JVM heap lớn, database nhiều cache | Không nên trả thêm RAM nếu workload không sử dụng |
| **u — universal** | Nhiều tỷ lệ (1:1, 1:2, 1:4, 1:8) tùy type | Workload thông dụng nhạy chi phí | Xác minh CPU platform, hiệu năng và thông số type |
| **e — economy** | Phụ thuộc type | Dev/test, workload nhỏ nhạy chi phí | Khả năng chia sẻ tài nguyên; phù hợp khi chấp nhận biến thiên |
| **t — burstable** | Phụ thuộc type | Ứng dụng tải thấp, thỉnh thoảng tăng CPU | CPU credits và baseline; nguy cơ giảm tốc độ khi hết credit |
| **hf** (hfc/hfg/hfr...) | Thường theo c/g/r | Game server hoặc workload nhạy hiệu năng đơn luồng/tần số | Không thay thế benchmark latency |
| **i / d / re / GPU** | Đặc thù | Local SSD, big data, rất nhiều RAM, AI/GPU | Storage lifecycle, phần cứng, chi phí và giới hạn riêng |

### 4.1. Khi nào chọn compute-optimized c?

Chọn khi **CPU là điểm nghẽn chính** và bộ nhớ cần cho mỗi vCPU tương đối thấp. Ví dụ:

- Worker chuyển đổi hình ảnh, nén dữ liệu hoặc chạy mã hóa/giải mã CPU.
- Dịch vụ tính toán nhiều thuật toán, thời gian chờ ngắn, dữ liệu trung gian không lớn.
- Nginx/API proxy xử lý nhiều kết nối và TLS nếu thực tế CPU là yếu tố giới hạn.

**Không nên chọn c chỉ vì request nhiều.** API nhận nhiều request nhưng mỗi request chờ truy vấn DB có thể nghẽn database hoặc network, trong khi CPU application thấp. Thêm vCPU không giúp nếu bottleneck nằm ngoài ECS.

### 4.2. Khi nào chọn general-purpose g?

Đây là điểm bắt đầu hữu ích cho web/API có hỗn hợp CPU, RAM, connection pool, cache và background jobs. Ví dụ một ứng dụng Spring Boot tiêu thụ 4 vCPU và khoảng 10–12 GiB RAM có thể được đánh giá trên một type g có 4 vCPU/16 GiB.

Tuy nhiên, cùng tỷ lệ 1:4 không phải lựa chọn tối ưu nếu ứng dụng thường xuyên dùng 15 GiB RAM nhưng CPU chỉ 10%; có thể cân nhắc r nhỏ hơn về mặt số CPU khi hiệu năng yêu cầu phù hợp, hoặc tách cache khỏi app.

### 4.3. Khi nào chọn memory-optimized r?

Chọn khi bộ nhớ là tài nguyên khan hiếm:

- Redis hoặc cache in-memory với dữ liệu lớn.
- Database tự quản lý cần nhiều page cache/buffer pool.
- Java application có heap lớn và các cấu trúc dữ liệu in-memory.
- Analytics hoặc search đòi hỏi dữ liệu/cấu trúc index nằm trong RAM.

**Cảnh báo:** Việc chuyển từ g sang r chỉ hợp lý sau khi hiểu memory working set. Nếu vấn đề là memory leak, r chỉ trì hoãn sự cố.

### 4.4. Các họ chuyên biệt không chỉ khác RAM

- **Local SSD (i)**: có thể phù hợp workload I/O cục bộ cao, nhưng cần hiểu vòng đời dữ liệu và rủi ro dữ liệu của **local disk** khi máy bị lỗi/đổi máy. Không thay thế backup hoặc replication.
- **Big data (d)**: phù hợp workload phân tích/lưu dữ liệu chuyên biệt, phải xem storage và network.
- **GPU (gn/gi và family liên quan)**: khi nhu cầu xử lý song song được thư viện/framework hỗ trợ. Không xem tăng RAM của CPU instance là thay thế GPU.
- **Bare metal/SCC**: phù hợp nhu cầu phần cứng, HPC hoặc kết nối đặc thù; thường không cần cho API thông dụng.

## 5. vCPU là gì và vì sao số vCPU chưa đo đủ sức mạnh CPU?

Một **vCPU** là đơn vị năng lực xử lý logic được ECS cấp cho instance. Trên nhiều family x86 enterprise, một vCPU có thể tương ứng với **một hardware thread** của CPU vật lý sử dụng SMT/Hyper-Threading. Vì vậy:

- **8 vCPU không mặc định bằng 8 physical cores độc lập.**
- Hai CPU kiến trúc khác nhau có IPC (instructions per cycle), tần số, cache và tập lệnh khác nhau.
- Một tác vụ đơn luồng không thể dùng hết 8 vCPU chỉ vì VM có 8 vCPU.
- CPU sử dụng 70% trung bình chưa chứng minh mọi request được xử lý nhanh nếu có thread contention hoặc tail latency cao.

### 5.1. Các chỉ số CPU quan trọng

| Chỉ số | Ý nghĩa | Tác động lựa chọn |
| --- | --- | --- |
| CPU utilization | Tỷ lệ thời gian CPU bận | Chọn khả năng tính toán trung bình và headroom |
| Load average / run queue | Mức độ tác vụ đang chạy/chờ CPU | Phát hiện tranh chấp CPU; cần kết hợp số vCPU và I/O wait |
| User/system CPU | Phần thời gian cho ứng dụng hoặc kernel | Xác định chi phí tính toán vs xử lý hệ thống |
| iowait | Thời gian chờ I/O ghi nhận trên Linux | Gợi ý bottleneck I/O, không đồng nghĩa CPU thiếu |
| p95/p99 latency | Độ trễ cao của request | Có thể xấu dù CPU trung bình chưa cao |
| CPU throttling/credits | Giới hạn công suất tại family hoặc container | Tránh đánh giá sai tài nguyên |
| Single-thread performance | Hiệu năng một luồng | Quan trọng với thread nóng, transaction tuần tự |
| CPU instructions | AVX/NEON/SVE, vector operations, crypto | Ảnh hưởng binary và benchmark giữa architecture |

Không nên dùng **CPU % trung bình cả ngày** làm dữ liệu chọn size. Cần xem phân vị và đoạn cao điểm (ví dụ phút cao điểm, promotion, batch). Theo dõi đồng thời CPU host, ứng dụng và container CPU throttling nếu workload chạy trên Docker/Kubernetes.

### 5.2. CPU model, cache và tần số

Loại CPU, xung nhịp cơ sở/turbo và cache L3 có thể ảnh hưởng đáng kể đến workload:

- Một service xử lý chủ yếu một luồng có thể hưởng lợi từ IPC hoặc tần số cao hơn.
- Mã số học/vector có thể tận dụng instruction set cụ thể.
- Workload nhiều thread phụ thuộc cả số vCPU, memory bandwidth, locks và scheduler.
- Tần số turbo/boost không phải mức hiệu năng liên tục được bảo đảm trong mọi điều kiện.

Vì vậy nếu workload nhạy CPU, hãy kiểm tra bảng instance family và **benchmark thực tế**, không chọn chỉ theo số vCPU.

### 5.3. Tùy chọn CPU cores và Hyper-Threading

Một số instance family hỗ trợ **CPU Options** để điều chỉnh số physical cores đang hoạt động hoặc số threads per core. Ví dụ các family x86 nhất định thuộc dòng g/c/r thế hệ mới hỗ trợ điều chỉnh theo tài liệu ECS.

Chức năng này không có trên mọi size/instance. Việc giảm số thread/core có thể phục vụ những yêu cầu licensing hoặc hiệu năng nhất định, nhưng phải kiểm tra CPU options và tính phí tương ứng; không mặc định giảm số vCPU tự động giảm tiền theo tỷ lệ.

### 5.4. Burstable CPU credits của t5/t6

Burstable instance dành cho ứng dụng có **baseline CPU thấp nhưng có đợt tăng tải ngắn**. CPU credits tích lũy khi sử dụng thấp hơn baseline và bị tiêu thụ khi chạy trên baseline.

Ví dụ lý thuyết: một instance có baseline CPU thấp nhưng đôi khi đạt 90% sử dụng. Khi credit còn đủ, burst có thể đáp ứng đợt tăng. Khi credit hết ở **standard mode**, hiệu năng không còn vượt baseline theo cơ chế sản phẩm. **Unlimited mode** có thể cho phép tiếp tục burst nhưng phát sinh phí cho credit bổ sung.

**Không dùng t-series làm mặc định** cho batch chạy CPU liên tục hoặc production có SLO chặt mà chưa mô phỏng được chu kỳ credit. Cần đọc baseline và chính sách credit/chi phí của chính type được chọn.

## 6. RAM: tính nhu cầu từ working set và vòng đời ứng dụng

**RAM là bộ nhớ vật lý ảo hóa cấp cho instance**, tính bằng **GiB** trong thông số ECS. Một GiB bằng 2^30 byte, không đồng nhất với một GB thập phân bằng 10^9 byte.

Dung lượng cần dựa vào các phần:

- Bộ nhớ hệ điều hành, agents, daemon, monitoring/log.
- Ứng dụng: heap, stack, runtime và thư viện.
- Off-heap/native allocations, direct buffers, mmap.
- Page cache dùng để tăng hiệu năng I/O.
- Tiến trình phụ: sidecar, cron, worker, container runtime.
- Khoảng dự phòng để hấp thụ spike và tránh OOM.

### 6.1. Công thức ước tính có thể kiểm tra

Một cách bắt đầu:

\[
RAM_{required}=RAM_{OS}+RAM_{app}+RAM_{native}+RAM_{sidecar}+RAM_{headroom}
\]

Các thành phần phải tránh đếm trùng. Ví dụ **RAM_app** chỉ tính Java heap thì native/direct memory cần tách riêng; nếu số đo là tổng RSS/working set của JVM thì đã bao gồm nhiều phần ngoài heap.

**Minh họa ứng dụng Spring Boot:**

| Thành phần | Ước lượng minh họa |
| --- | ---: |
| Java heap mục tiêu | 6 GiB |
| Non-heap, thread stack, direct buffer, JVM native | 1.5 GiB |
| OS, agents và sidecar | 1.5 GiB |
| Page cache/đệm sử dụng có ích | 1 GiB |
| Dự phòng spike và tăng trưởng | 2 GiB |
| **Tổng ước tính** | **12 GiB** |

Ứng dụng đó có thể cần ECS khoảng **16 GiB RAM** để tạo không gian an toàn, nhưng đây chỉ là giả định ban đầu; phải đo RSS, peak commit, swap và container memory limit khi thử tải.

### 6.2. Khi nào RAM chưa đủ?

Các tín hiệu:

- Linux liên tục dùng swap và tăng major page fault, thời gian phản hồi tăng.
- Kernel OOM killer dừng tiến trình hoặc container bị **OOMKilled**.
- JVM GC liên tục, heap dùng gần giới hạn và pause tăng.
- Database giảm hit ratio của buffer cache, I/O đọc đĩa tăng.
- Worker không đủ RAM để giữ batch, phải phân trang/đọc đĩa liên tục.

Không xem con số **used memory** trên Linux một cách đơn lẻ là dấu hiệu thiếu RAM: cache có thể được kernel thu hồi. Hãy xem **MemAvailable**, swap in/out, RSS, page faults và hiệu năng ứng dụng.

### 6.3. JVM và container cần xem giới hạn riêng

Một Java service có **-Xmx** bằng 8 GiB không có nghĩa RSS luôn <= 8 GiB. JVM còn dùng metaspace, thread stack, JIT code cache, direct buffers và phần native. Nếu chạy Docker/Kubernetes, phải đo cùng **container memory limit**; OOMKilled có thể xảy ra trước khi RAM của cả ECS cạn.

Tránh đặt **-Xmx** sát toàn bộ RAM VM, nhất là khi có nhiều Java process, Fluent Bit/agent hoặc sidecar.

## 7. Chọn kiến trúc CPU: x86-64 Intel/AMD và Arm64 YiTian

Alibaba Cloud ECS có các family dựa trên **x86-64** (Intel/AMD và các biến thể) và **Arm64** (nổi bật là Alibaba YiTian 710). Đây là lựa chọn có ảnh hưởng đến hệ điều hành, thư viện native, container image và quy trình CI/CD.

### 7.1. Bảng so sánh kiến trúc

| Tiêu chí | x86-64 (Intel/AMD) | Arm64 (YiTian) |
| --- | --- | --- |
| Binary machine code | Bộ lệnh x86-64 | Bộ lệnh AArch64 |
| Hệ điều hành | Dùng image x86-64 tương thích type | Dùng image Arm64 tương thích type |
| Java/Python/Node | Thường có runtime x86-64 phong phú | Nhiều runtime có bản Arm64, cần xác nhận |
| Native/JNI | Binary .so/.dll phù hợp x86 | Phải có bản biên dịch Arm64 |
| Container image | Manifest amd64/x86_64 | Manifest arm64 hoặc multi-arch |
| SIMD | Thường có SSE/AVX tùy CPU | NEON/SVE tùy CPU và compiler |
| Phần mềm đóng | Thường dễ tìm build x86 | Phải kiểm tra vendor hỗ trợ Arm |
| Chi phí/hiệu năng | Phụ thuộc model và region | Phụ thuộc workload, compiler và instance type |

**Không thể chạy nguyên một binary x86-64 native trên Arm64** mà không có lớp tương thích/emulation và điều kiện tương ứng, vốn có thể làm giảm hiệu năng. Với ứng dụng production, nên build artifact đúng kiến trúc thay vì dựa vào giả định emulation.

### 7.2. Intel hay AMD trong hệ sinh thái x86?

Cả hai sử dụng kiến trúc x86-64 nên nhiều ứng dụng và hệ điều hành có thể chạy trên cả hai mà không biên dịch lại. Tuy vậy, vẫn cần kiểm tra:

- Tập lệnh cụ thể ứng dụng đòi hỏi, như AVX2/AVX-512.
- IPC, tần số, cache và memory bandwidth.
- Nhu cầu phần mềm được vendor chứng nhận trên CPU model nào.
- Phần cứng/driver, virtualized features và giấy phép phần mềm.
- Giá/hiệu năng ở đúng region và AZ.

**Đừng mặc định AMD nhanh hơn/giá thấp hơn Intel trong mọi kịch bản** hoặc ngược lại. Benchmark thực tế và hỗ trợ của sản phẩm mới cho phép kết luận.

### 7.3. Arm64 và YiTian cho ứng dụng Java

Java bytecode thường có tính di động, miễn là **JDK/JRE hỗ trợ Arm64** và toàn bộ thư viện phụ thuộc tương thích. Dù vậy:

- JNI/JNA gọi thư viện native phải có bản Arm64.
- Hình ảnh container phải có architecture **linux/arm64** hoặc multi-platform manifest.
- JIT/runtime, cryptography, compression codec và các tối ưu SIMD có thể cho hiệu năng khác.
- Native executable (GraalVM Native Image, Go, C/C++, Rust) cần được build đúng target.
- Base image, monitoring agent, tracing agent, antivirus và thư viện đóng cần kiểm tra từ vendor.

Ví dụ:

~~~text
Artifact Java:
app.jar (bytecode) -- chạy được trên JDK Arm64 tương thích

Native dependency:
libfastcodec.so (x86_64) -- KHÔNG dùng trực tiếp trên Arm64
libfastcodec.so (aarch64) -- có thể dùng nếu ABI, version và dependencies phù hợp
~~~

### 7.4. Kiểm tra nhanh kiến trúc trong Linux

~~~bash
uname -m
lscpu
getconf LONG_BIT

# Kiểm tra binary khi có công cụ file
file /usr/bin/java

# Kiểm tra kiến trúc Java runtime khi có JDK
java -XshowSettings:properties -version
~~~

Đầu ra **x86_64** thường chỉ môi trường x86-64; **aarch64** thường chỉ Arm64. Lệnh cần chạy trên môi trường kiểm thử do tổ chức cho phép; không kết luận binary chạy được chỉ từ một dòng **uname -m** vì có thể còn dependency native không tương thích.

### 7.5. Migrate từ x86 sang Arm64 theo cách kiểm soát được

1. Liệt kê image OS, runtime, container, binary, native library, compiler và agent đang dùng.
2. Xác nhận tất cả dependency có bản Arm64 hợp lệ.
3. Build multi-architecture image; kiểm tra manifest, package manager và registry.
4. Triển khai bản Arm64 trên môi trường thử nghiệm với cấu hình tương đương.
5. Benchmark throughput, latency, memory RSS và chi phí trên cùng kịch bản.
6. So sánh functional tests, TLS/crypto, image processing, serialization và native features.
7. Chạy canary/blue-green nếu cần, giữ đường rollback sang x86.
8. Chỉ chuyển hết khi số liệu, tính tương thích và quy trình vận hành đạt yêu cầu.

Các family **g8y, c8y, r8y** là ví dụ YiTian 710 Arm64 trong tài liệu ECS; region, số lượng và mức giá phải xác minh ở thời điểm mua.

## 8. Đo workload trước khi quyết định vCPU/RAM

### 8.1. Tách tải thành các loại bottleneck

| Hiện tượng | Số liệu cần thu | Hướng lựa chọn |
| --- | --- | --- |
| CPU cao liên tục, run queue dài | CPU utilization, p95 latency, instruction profile | Tăng CPU, chọn c/hf hoặc scale-out nếu workload chia được |
| RAM thiếu, page fault/OOM | MemAvailable, RSS, heap, GC, swap | Tăng RAM/chọn r hoặc sửa memory leak |
| Đợi storage | IOPS, throughput, queue depth, await latency, iowait | Xem disk ESSD/instance I/O limit, không chỉ thêm CPU |
| Đợi network | PPS, connection count, bandwidth, retransmits | Chọn type có network capacity/ENI phù hợp |
| Database chậm | Query latency, lock wait, connections | Tối ưu DB hoặc managed DB, không chỉ tăng ECS app |
| Spike ngắn, tải nền thấp | CPU time series và credit balance | Cân nhắc t-series nếu credit/chi phí phù hợp |
| Nhiều request độc lập | RPS, latency, concurrent tasks | Xem scale-out qua ALB/NLB và Auto Scaling |
| Một tác vụ đơn luồng nóng | Single-core utilization và p99 | Chọn hiệu năng một luồng, chỉnh thuật toán/cache |

### 8.2. Thu thập số liệu đại diện

Cần ít nhất:

- Tải thấp, tải trung bình, **peak giờ cao điểm** và tăng trưởng dự kiến.
- CPU average và p95; RSS/heap peak, GC pauses, swap, OOM.
- RPS/QPS, request concurrency, p50/p95/p99 latency và error rate.
- Disk IOPS và throughput, read/write latency, cache hit rate nếu có.
- Network baseline/burst, số connection, PPS, retransmits.
- Thời gian khởi động, kích thước image, yêu cầu OS và license.
- Chi phí đang dùng và chi phí dự báo khi tăng tải.

Số liệu thường có thể thu từ **CloudMonitor**, host metrics, logs/metrics ứng dụng, APM và các công cụ đo hiệu năng của hệ điều hành. Phải định nghĩa kỳ đo và đơn vị rõ ràng để so sánh giữa các type.

### 8.3. Lệnh quan sát cơ bản trên Linux ECS

~~~bash
# Kiến trúc CPU, số logical CPU, cache và CPU model
lscpu

# Bộ nhớ tổng, phần còn có thể sử dụng
free -h

# Ảnh chụp tải và uptime
uptime

# Tài nguyên CPU/RAM theo tiến trình
top -b -n 1

# Chỉ số CPU/memory/IO theo thời gian nếu có công cụ
vmstat 1 5

# Dung lượng phân vùng hiện có
df -h
~~~

Các lệnh trên dùng để xem trạng thái; **một ảnh chụp ngắn không đủ** cho quyết định sizing. Với workload production, nên dùng metrics theo chuỗi thời gian và thử tải lặp lại nhiều lần để tránh nhiễu.

## 9. Tính sơ bộ số vCPU và RAM

Không có công thức duy nhất cho mọi workload, nhưng có thể bắt đầu từ số đo và mục tiêu headroom.

### 9.1. Ước tính CPU từ mức sử dụng đã đo

Giả sử dịch vụ hiện chạy **8 vCPU**, ở giờ cao điểm CPU trung bình mỗi vCPU được đo khoảng **75%**, và ứng dụng còn nhu cầu tăng tải **30%**. Số vCPU tương đương tải hiện tại:

\[
8 \times 0.75 = 6\ \text{vCPU-equivalent}
\]

Nếu tải tăng 30% và mong muốn CPU mục tiêu không quá 65%:

\[
vCPU_{candidate}=\left\lceil\frac{6\times1.30}{0.65}\right\rceil
=\lceil12\rceil=12
\]

Kết quả 12 vCPU là **ước tính dung lượng tính toán ban đầu**, không phải cam kết một instance 12 vCPU sẽ cho latency đúng. Nếu đổi thế hệ/architecture, vCPU không còn hoàn toàn tương đương; cần benchmark. Một số size 12 vCPU có thể không được cung cấp ở AZ đang chọn; có thể cân nhắc 16 vCPU hoặc chia tải thành nhiều instance.

### 9.2. Ước tính RAM theo peak memory

Nếu ứng dụng có peak RSS/working set tổng cộng **12 GiB** và muốn giữ khoảng dự phòng **25% trên mức nhu cầu**:

\[
RAM_{candidate} \ge 12\times 1.25=15\ \text{GiB}
\]

Một cấu hình **16 GiB** là lựa chọn ban đầu để kiểm thử. Tuy nhiên, nếu RAM đo được đã bao gồm page cache có thể thu hồi hoặc container đang overcommit, cách tính cần chỉnh theo dữ liệu thực tế. Không dùng một tỷ lệ headroom cố định để thay cho phép đo.

### 9.3. Kết hợp kết quả CPU và RAM

Giả sử nhu cầu đồng thời là **12 vCPU** và **16 GiB RAM**, so sánh các phương án:

| Phương án minh họa | Cấu hình gần nhu cầu | Nhận xét |
| --- | --- | --- |
| Family c, size 3xlarge (nếu có) | 12 vCPU / 24 GiB | Phù hợp CPU-heavy hơn |
| Family g, size 3xlarge (nếu có) | 12 vCPU / 48 GiB | Có thể dư RAM |
| Chia thành 3 ECS compute-optimized | Mỗi ECS khoảng 4 vCPU / 8 GiB | Cho khả năng scale-out, nhưng tăng số máy vận hành |
| Một ECS compute-optimized lớn hơn | 16 vCPU / 32 GiB | Headroom cao, chi phí lớn hơn và điểm lỗi tập trung |

Không xem các mẫu trên là inventory có sẵn ở mọi zone: phải kiểm tra loại instance thực. Việc **chia tải** chỉ hợp lý nếu ứng dụng cho phép nhiều replica và lưu trạng thái đúng cách.

## 10. Ví dụ so sánh các type cụ thể

Theo bảng thông số ECS được công bố tháng 10–11/2026, ba dòng Intel thế hệ 9 có cấu hình minh họa:

| Instance type | vCPU | RAM | Tỷ lệ | Điểm nổi bật |
| --- | ---: | ---: | --- | --- |
| **ecs.c9i.large** | 2 | 4 GiB | 1:2 | Compute-optimized |
| **ecs.g9i.large** | 2 | 8 GiB | 1:4 | General-purpose |
| **ecs.r9i.large** | 2 | 16 GiB | 1:8 | Memory-optimized |
| **ecs.c9i.xlarge** | 4 | 8 GiB | 1:2 | CPU-heavy application |
| **ecs.g9i.xlarge** | 4 | 16 GiB | 1:4 | API/JVM thông dụng |
| **ecs.r9i.xlarge** | 4 | 32 GiB | 1:8 | Memory-heavy service |

Bảng này chỉ nói đến **vCPU và RAM**, không nói hết hiệu năng. Những type cùng size có thể khác giới hạn network bandwidth, PPS, storage IOPS, ENI và tính năng máy chủ. Giá, loại type bán, quota và khả năng đặt mua phải xem lại tại region/AZ.

### 10.1. Nhìn rộng hơn CPU và RAM

Khi chọn hai type có cùng CPU/RAM, kiểm tra thêm:

- CPU vendor/model, generation và instruction set.
- Baseline/burst network bandwidth, PPS và concurrent connections.
- Disk IOPS baseline/burst, bandwidth của instance, loại cloud disk hỗ trợ.
- Số ENI và địa chỉ IP có thể gán.
- Hỗ trợ IPv6, eRDMA, jumbo frame, trusted computing/vTPM nếu cần.
- Image OS và boot mode tương thích.
- Quota, tồn kho theo AZ, khả năng thay instance type.
- Pricing và resource discount theo purchasing option.

**Network burst và disk IOPS burst không phải mức bền vững được bảo đảm.** Với workload chạy liên tục, ưu tiên số **baseline** và kết quả test ổn định.

## 11. Chọn loại ECS theo ứng dụng thực tế

| Workload | Tín hiệu chính | Family nên bắt đầu đánh giá | Lưu ý thêm |
| --- | --- | --- | --- |
| Spring Boot API nhiều route | CPU/RAM tương đối cân bằng | g | Đo heap, non-heap, GC, p95 latency |
| Nginx reverse proxy hoặc API tính toán nhẹ | CPU/net nhiều hơn memory | c hoặc g | PPS, bandwidth, TLS handshakes |
| Worker batch chuyển đổi ảnh/nén | CPU-bound | c | Có thể cần GPU nếu thuật toán hỗ trợ |
| Redis tự quản lý / memory cache | Working set lớn | r | Tránh OOM, replication, persistence và HA |
| Database tự quản lý | Cache/I/O/CPU, quy trình backup | r/g hoặc family storage chuyên biệt | Cân nhắc ApsaraDB RDS để giảm gánh vận hành |
| Small dev/test | Giá, ít tải, không nhạy tail latency | u/e/t tùy hỗ trợ | Burst credits, shared CPU và chi phí |
| Video encoding/AI | CPU vector hoặc GPU | c/hf hoặc GPU | So sánh throughput trên input thật |
| Search/Elasticsearch | RAM, CPU, disk I/O | r/g hoặc family local SSD được hỗ trợ | Indexing, page cache, IOPS |
| Gateway IoT | PPS, nhiều kết nối, throughput | c/g hoặc network-enhanced | Kết hợp NLB, kiểm tra connection quota |

Đây là **điểm xuất phát**. Mỗi dòng cần benchmark và đối chiếu chi phí, không phải danh sách “family tốt nhất” bất biến.

### 11.1. Ví dụ Spring Boot trên Alibaba Cloud

Một API Spring Boot có tính chất:

- 800 request/giây vào giờ cao điểm, p95 latency mục tiêu dưới 200 ms.
- Peak RAM đo được 10–12 GiB cho JVM + agents.
- CPU peak khoảng 60–70% trên 4 vCPU.
- Database nằm trên ApsaraDB RDS; các object lớn đặt OSS.
- Dịch vụ cần chịu lỗi một ECS/AZ.

Thay vì tạo một ECS rất lớn, có thể thử **2 ECS g family** ở hai AZ sau ALB, mỗi ECS 4 vCPU/16 GiB nếu phép đo cho thấy mỗi replica có đủ tải và RAM. Khi đó:

- Định tuyến và health check do ALB xử lý.
- App dùng RAM/CPU riêng cho từng replica.
- Phải đo xem tổng 800 RPS được chia như thế nào và database có chịu được số kết nối tăng lên hay không.
- RAM 16 GiB mỗi máy là một giả định, có thể dư/thừa tùy kết quả.
- Quyền OSS/RDS cần được cấu hình riêng bằng RAM, network, database user, không phải chỉ chọn ECS đúng size.

~~~mermaid
flowchart LR
    Users["Clients"] --> ALB["ALB HTTPS"]
    ALB --> A["ECS g-family AZ-A"]
    ALB --> B["ECS g-family AZ-B"]
    A --> DB["ApsaraDB RDS"]
    B --> DB
    A --> OSS["OSS"]
    B --> OSS
~~~

### 11.2. Nếu cùng workload có nhiều CPU hơn RAM?

Giả sử Spring Boot là xử lý ảnh CPU-bound, mỗi worker dùng 3–4 vCPU nhưng chỉ 4–6 GiB RAM và các tác vụ độc lập. Lúc này có thể thử **c family** hoặc tăng số worker ngang, với benchmark throughput/job, thời gian hàng đợi và giới hạn CPU.

### 11.3. Nếu heap và cache lớn hơn CPU?

Nếu service cần heap 24 GiB cộng native/OS nhưng chỉ 4 vCPU hoạt động đều, có thể thử **r family**. Song song đó, kiểm tra memory leak, cache policy và khả năng chuyển dữ liệu khỏi heap. Nếu nguyên nhân là thiết kế cache vô hạn, nâng RAM đơn thuần không giải quyết gốc rễ.

## 12. Cân nhắc network và storage khi chọn size

Một ECS có số vCPU/RAM phù hợp vẫn có thể bị giới hạn ở **network** hoặc **storage I/O**.

### 12.1. Network baseline, burst và PPS

Alibaba Cloud mô tả baseline bandwidth, khả năng burst của một số type, packet forwarding rate (PPS), giới hạn ENI/địa chỉ IP. Từ góc độ ứng dụng:

- API truyền tệp lớn quan tâm **bandwidth/throughput**.
- DNS proxy hoặc giao thức nhiều gói nhỏ quan tâm **PPS**.
- Workload có nhiều socket quan tâm **concurrent connections** và giới hạn hệ điều hành.
- Một số NIC/ENI nhiều queue có thể giúp throughput khi CPU và driver phù hợp.

Burst network performance có thể phụ thuộc tín dụng/điều kiện tài nguyên và không được bảo đảm như baseline. Đừng lấy burst tối đa làm dung lượng đường truyền chắc chắn trong thiết kế SLO.

### 12.2. Cloud disk throughput và IOPS

Cần tách:

- **Dung lượng (GiB):** có chứa đủ dữ liệu không?
- **IOPS:** số thao tác I/O/giây.
- **Throughput:** MB/s hoặc Gbit/s thực tế.
- **Latency:** thời gian hoàn tất một I/O.
- **Instance-level I/O limit:** giới hạn mà ECS có thể xử lý.
- **Disk-level I/O limit:** giới hạn theo loại và kích thước disk.

Hiệu năng cuối cùng có thể bị giới hạn bởi phần nhỏ hơn giữa **disk** và **instance** hoặc cấu hình ứng dụng. Mua ổ ESSD cao cấp nhưng chọn ECS với storage bandwidth/IOPS thấp vẫn có thể không đạt kỳ vọng.

### 12.3. Một số type cho phép điều chỉnh phân bổ network/storage

Tài liệu Alibaba Cloud tháng 9/2026 mô tả khả năng **Network and Storage Bandwidth Configuration** với một số type lớn thuộc g9i/g9ae, c9i/c9ae và r9i/r9ae. Tùy chọn có thể tăng baseline network bandwidth và giảm bandwidth cho cloud disk, hoặc ngược lại, **không tăng tổng ngân sách băng thông vật lý**.

Đây là tính năng **phụ thuộc instance family và size**, không phải công tắc có cho mọi ECS. Nếu tải đồng thời đòi hỏi cả network và disk throughput lớn, cần tính mức đánh đổi thay vì chọn một option theo cảm tính.

## 13. Chi phí và rủi ro của từng lựa chọn

Chi phí ECS không chỉ là giá instance mỗi giờ. Cần tính cả:

| Hạng mục | Điều phải tính |
| --- | --- |
| Compute instance | Pay-as-you-go, subscription, reserved capacity/discount, spot nếu hỗ trợ |
| Disk | System/data disk, loại ESSD/PL, dung lượng, snapshot |
| Network | Public bandwidth/EIP, traffic Internet, NAT, load balancer, cross-AZ/region nếu có |
| Vận hành | CloudMonitor/logging, backup, security, agent, license |
| Khả dụng | Nhiều replica/AZ, dự phòng, staging, capacity buffer |
| Di chuyển | Downtime, test, image, thay đổi architecture, chuyển dữ liệu |

### 13.1. Pay-as-you-go, subscription và Spot

- **Pay-as-you-go:** linh hoạt, hợp cho thử nghiệm hoặc tải biến thiên nhưng cần theo dõi giờ chạy và phí đĩa/network.
- **Subscription:** phù hợp tải ổn định trong một thời hạn và có kế hoạch mua; kiểm tra ràng buộc thanh toán, đổi cấu hình và hoàn tiền nếu có.
- **Spot:** có thể kinh tế cho batch, CI hoặc worker chấp nhận bị thu hồi. **Không đặt thành phần đơn nhất quan trọng lên Spot** khi không có cơ chế retry/checkpoint/recovery.

Giá và chính sách thay đổi theo region, AZ, type và thời điểm. Không đưa con số đơn giá cũ vào quyết định sản xuất; cần dùng **ECS Pricing Calculator** và trang mua của tài khoản thực tế.

### 13.2. Quy tắc chi phí theo kết quả công việc

Một cách so sánh workload batch:

\[
CostPerJob = \frac{InstanceCostDuringTest + RelatedCosts}{CompletedJobs}
\]

Hoặc với web/API:

\[
CostPerMillionRequests = \frac{TotalCostInPeriod}{SuccessfulRequests/1{,}000{,}000}
\]

Cùng lúc phải bảo đảm đạt **SLO latency và error rate**. Instance rẻ hơn theo giờ có thể đắt hơn theo số tác vụ hoàn tất, nếu hiệu năng thấp dẫn đến chạy lâu, timeout hoặc cần thêm replica.

### 13.3. Dự phòng và quyền quản trị

Một ECS lớn rẻ hơn hai ECS nhỏ trong một số phương án, nhưng rủi ro điểm lỗi đơn lẻ và downtime có thể không phù hợp. Hãy so tổng chi phí cả **ALB, hai AZ, backup, Auto Scaling** và chi phí vận hành.

Với ứng dụng cần quyền OSS/RDS, thiết lập RAM role/credentials theo cơ chế được hỗ trợ, SG chặt, backup và giám sát. Chọn instance family tốt không thay việc bảo vệ root account, mạng VPC hoặc quản lý secret.

## 14. Quy trình chọn và thử nghiệm instance type

### Bước 1 — Viết tiêu chí chấp nhận

Ghi rõ workload, concurrency, peak RPS/job throughput, p95 latency, CPU/memory peak, disk/network, thời gian khởi động, RTO/RPO nếu liên quan, SLA và ngân sách.

### Bước 2 — Chọn danh sách ngắn theo family

Ví dụ cho API Java: so sánh một type **g** x86, một type **c** nếu CPU-bound, và một type **r** nếu dữ liệu chứng minh memory-bound. Khi muốn đánh giá Arm64, thêm family **g8y/c8y/r8y** phù hợp với version phần mềm.

### Bước 3 — Kiểm tra điều kiện cung cấp

- Region và AZ có bán instance type không?
- Quota/capacity đủ cho production và HA không?
- Image OS, boot mode, driver và architecture có phù hợp không?
- Có đủ ENI, disk, baseline network/storage và tính năng bảo mật?
- Có đường thay đổi instance type hoặc scale-out khi tăng tải?

### Bước 4 — Tạo môi trường benchmark cô lập

Dùng image, version code, JVM flags, disk type và network topology tương đương. Chỉ thay một số yếu tố cần so sánh; nếu đổi x86 sang Arm, ghi rõ binary và JDK/OS được build tương ứng.

Đối với API, thử nhiều mức RPS; đối với batch, chạy cùng dữ liệu đầu vào; đối với cache, kiểm tra cả tải đọc/ghi; đối với database, so query latency, IOPS và buffer hit rate.

### Bước 5 — Ghi kết quả đủ để kết luận

| Mẫu kết quả | Loại cần đo |
| --- | --- |
| Throughput | Successful RPS hoặc completed jobs/giờ |
| Latency | p50, p95, p99 |
| CPU | Average/peak, run queue, throttling |
| RAM | RSS, heap, GC, swap, OOM |
| I/O và network | Disk latency, IOPS, throughput, PPS, retransmits |
| Chi phí | Instance + disk/network, cost per request/job |
| Sự ổn định | 30–60 phút steady state hoặc khoảng đo phù hợp workload; lặp lại khi cần |

Giả sử ba phương án đều đạt p95 mục tiêu, chọn phương án có **chi phí theo năng lực** và khả năng vận hành hợp lý; đừng chỉ chọn CPU usage thấp nhất. Nếu một phương án rẻ nhưng p99 có spike lớn, phải điều tra nguyên nhân trước khi quyết định.

### Bước 6 — Chọn size và kế hoạch mở rộng

Xác định ngưỡng tăng/giảm khi CPU/RAM/latency thay đổi. Ứng dụng stateless nên cân nhắc **scale-out** qua ALB + Auto Scaling. Ứng dụng stateful hoặc license theo core có thể ưu tiên **scale-up** nhưng phải cân nhắc downtime và HA.

### Bước 7 — Theo dõi sau triển khai

Đặt dashboard và cảnh báo CloudMonitor/APM, log ứng dụng, CPU/RAM, I/O, network, p95 latency và chi phí. Sau vài tuần hoặc sau đợt cao điểm đầu tiên, đối chiếu benchmark với số liệu thật để điều chỉnh.

## 15. Thay đổi instance type và chuyển kiến trúc an toàn

Thay đổi instance type có thể yêu cầu **stop/restart** hoặc áp dụng giới hạn theo billing/type. Các type có thể thay đổi sang nhau theo **ma trận tương thích** của Alibaba Cloud. Một số chuyển đổi liên thế hệ hoặc khác CPU architecture có thể không được hỗ trợ trực tiếp, cần tạo ECS mới.

Quy trình khuyến nghị:

1. Kiểm tra backup/snapshot và kế hoạch rollback.
2. Đọc ma trận thay đổi instance type, điều kiện stop/restart và phí.
3. Xác minh capacity target ở AZ; chuẩn bị vùng khác nếu loại mới hết hàng.
4. Kiểm tra image, disk driver, boot mode và CPU architecture, nhất là khi chuyển sang Arm.
5. Nếu không tương thích, dựng ECS mới từ image đúng architecture và triển khai code/data qua pipeline.
6. Chạy health check, smoke test, benchmark, kiểm tra log và metric.
7. Chuyển lưu lượng từng phần qua ALB/NLB hoặc dịch vụ điều phối thích hợp.
8. Theo dõi lỗi/latency và rollback khi vượt ngưỡng đã thỏa thuận.
9. Dọn tài nguyên cũ khi hết giai đoạn quan sát để tránh trả tiền hai nơi.

**Không giả định snapshot/image x86-64 có thể khởi động nguyên trạng trên ECS Arm64.** Cần image và binary đúng kiến trúc; dữ liệu có thể chuyển theo cơ chế lưu trữ riêng.

### 15.1. Scale-up và scale-out

| Chiến lược | Lợi ích | Giới hạn |
| --- | --- | --- |
| **Scale-up** (tăng size của một ECS) | Dễ áp dụng với workload khó phân tán | Giới hạn kích thước, có thể cần dừng máy, điểm lỗi tập trung |
| **Scale-out** (thêm replica) | Hỗ trợ HA, phân phối tải đa AZ | Cần ứng dụng stateless/cơ chế chia dữ liệu, LB và chi phí vận hành |
| **Chuyển family** | Cân bằng lại tỷ lệ CPU/RAM | Phải benchmark, có thể đổi cách tính phí và tương thích |
| **Chuyển architecture** | Có thể cải thiện cost/performance | Phải rebuild/test image, native dependencies và rollback |

Đối với việc mở rộng từ ECS sang ACK/container/serverless, nguyên tắc chọn CPU/RAM và kiểm tra kiến trúc vẫn cần áp dụng ở các node, container image, worker và backend.

## 16. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chọn c vì thấy API có nhiều request | Nghẽn DB/RAM vẫn còn | Đo bottleneck, RPS và p95 latency trước |
| Chọn r khi chỉ có memory leak | RAM tiếp tục tăng cho tới OOM | Profiling/heap dump theo quy trình, sửa leak |
| Dùng t-series cho CPU 90% liên tục | Hết credit, giảm hiệu năng hoặc phát sinh phí | Kiểm tra baseline/credit và đổi sang family phù hợp |
| Đồng nhất vCPU với physical cores | Dự báo sức mạnh CPU sai | Đọc CPU model, SMT và benchmark |
| Nhầm GB và GiB | Thiếu dung lượng bộ nhớ | Chuẩn hóa đơn vị |
| Chuyển sang Arm nhưng image/binary x86 | Không khởi chạy hoặc native library lỗi | Build Arm64, multi-arch images và kiểm thử dependencies |
| Mua ESSD nhanh nhưng ECS I/O thấp | Không đạt IOPS mong muốn | Kiểm tra disk-level và instance-level limit |
| Lấy network burst làm throughput bền vững | Đứt SLO khi hết burst | Tính trên baseline và đo peak dài |
| Chỉ xem CPU average | Bỏ sót p99 latency hoặc spike | Dùng metrics phân vị và thử tải |
| Chọn type chỉ vì giá/giờ thấp | Chi phí/job cao, nhiều retry | So cost per successful request/job |
| Không kiểm tra tồn kho tại AZ | Không tạo đủ replica khi scale | Kiểm tra region/AZ, quota, phương án type thay thế |
| Thay type production không có rollback | Downtime và lỗi tương thích | Có image/backup, canary và quy trình chuyển traffic |

## 17. Bài thực hành: chọn ECS cho ứng dụng Spring Boot

### 17.1. Đề bài

Một nhóm đang triển khai Spring Boot REST API kết nối ApsaraDB RDS và OSS. Nhóm dự kiến:

- 1.200 request/giây ở giờ cao điểm, p95 latency mục tiêu dưới 250 ms.
- Đã thử trên ECS 4 vCPU/16 GiB: CPU peak 78%, peak memory RSS 11 GiB.
- Ứng dụng không giữ session tại local memory; có thể chạy nhiều replica.
- Mỗi replica phải nằm ở AZ thích hợp; mục tiêu vẫn hoạt động khi một instance lỗi.
- Có một thư viện native nén ảnh hiện chỉ có binary x86-64.
- Ngân sách ưu tiên nhưng không được đánh đổi SLO và khả năng HA.

### 17.2. Phần A — Chọn family và kiến trúc

1. Giải thích vì sao **g family** là ứng viên xuất phát cho JVM API.
2. Khi nào **c family** sẽ đáng thử? Khi nào **r family** sẽ đáng thử?
3. Trong tình trạng dependency native chỉ có x86-64, có nên lập tức chọn **g8y Arm64** không? Hãy nêu điều kiện để đánh giá.
4. Tại sao không nên chuyển workload CPU cao liên tục sang **t-series** chỉ để tiết kiệm phí?

**Gợi ý:** Với các số liệu hiện có, g family x86-64 là ứng viên dễ thử. c family phù hợp nếu giảm RAM vẫn đủ an toàn và CPU chi phối. r family có thể dư RAM nếu peak chỉ 11 GiB. Arm64 chỉ đánh giá khi thư viện native có bản Arm64 và đã kiểm thử chức năng/hiệu năng.

### 17.3. Phần B — Tính CPU và RAM cần dự phòng

Giả sử CPU hiện tại 4 vCPU ở 78%, lượng request dự kiến tăng 25%, CPU mục tiêu 65%:

\[
vCPU_{candidate}=\left\lceil\frac{4\times0.78\times1.25}{0.65}\right\rceil
=\lceil6\rceil=6
\]

Đây là ước tính **năng lực CPU tổng** nếu công việc mỗi request không đổi. Không có nghĩa phải mua một ECS 6 vCPU: cần chọn size thực tế và xem scale-out.

Peak RSS 11 GiB, giả định cần dự phòng 25%:

\[
RAM_{candidate}\ge 11\times1.25=13.75\ \text{GiB}
\]

Một instance 16 GiB có thể đáp ứng trên giấy nếu phép đo và dữ liệu đúng. Nhưng nếu phải chịu lỗi một replica, cần xác định tổng tải mà replica còn lại nhận sau failover. Hãy thử thực tế với một ECS bị loại khỏi ALB.

### 17.4. Phần C — Đề xuất topology

~~~mermaid
flowchart TD
    Users["Client"] --> ALB["ALB HTTPS / health check"]
    ALB --> A["ECS API AZ-A"]
    ALB --> B["ECS API AZ-B"]
    A --> DB["ApsaraDB RDS"]
    B --> DB
    A --> OSS["OSS"]
    B --> OSS
~~~

**Yêu cầu nộp:**

- Một bảng ứng viên ít nhất ba cấu hình thuộc g/c/r hoặc g x86 vs g Arm.
- Một bảng benchmark trên cùng dữ liệu đầu vào, ghi CPU, RAM, RPS, latency, lỗi và cost per million requests.
- Một sơ đồ VPC/vSwitch/SG/ALB và cách đảm bảo backend RDS/OSS được truy cập đúng quyền.
- Một kế hoạch dùng hai AZ và kiểm thử khi một ECS lỗi.
- Một kết luận chọn family/architecture kèm bằng chứng, rủi ro và bước rollback.

Không tạo tài nguyên tính phí khi chưa được phép; nếu không có sandbox, hoàn thành bằng mô phỏng/giả định và nêu rõ kết quả chưa đo thực nghiệm.

## 18. Ma trận quyết định nhanh

| Điều kiện quan sát | Ứng viên ưu tiên |
| --- | --- |
| CPU-bound, ít RAM trên mỗi vCPU | **c** |
| Tải CPU/RAM cân bằng, web/API/JVM | **g** |
| In-memory, heap/cache rất lớn | **r** |
| Nhạy chi phí, dev/test, chấp nhận dao động hiệu năng | **u/e**, kiểm tra SLA và loại type |
| CPU baseline thấp, burst ngắn | **t**, kiểm tra CPU credits |
| Latency đơn luồng/tần số rất quan trọng | **hf** nếu workload chứng minh lợi ích |
| Cần SSD local, throughput đặc thù | **i/d** theo yêu cầu storage và vòng đời dữ liệu |
| Workload GPU/ML được tối ưu | **GPU family**, xác minh GPU model và framework |
| Mã và dependencies đã hỗ trợ Arm64 | So sánh **g8y/c8y/r8y** với x86 bằng benchmark |
| Binary đóng/JNI chỉ hỗ trợ x86-64 | Dùng family x86 tương thích cho đến khi có bản Arm64 |

**Đường ra quyết định nên là:** xác định tải → phân loại bottleneck → chọn family và architecture tương thích → chọn vCPU/RAM → kiểm tra network/disk và AZ/quota → benchmark → dự toán chi phí → triển khai với giám sát và đường khôi phục.

## 19. Tài liệu tham khảo chính thức

Những tài liệu Alibaba Cloud sau cung cấp thông tin về family, naming, kiến trúc và các giới hạn cần kiểm tra trong lúc triển khai:

1. [Instance families – ECS](https://www.alibabacloud.com/help/en/ecs/user-guide/instance-families/) — nhóm instance, tỷ lệ CPU/RAM và quy ước hậu tố.
2. [Instance type categorization and naming](https://www.alibabacloud.com/help/en/ecs/user-guide/instance-specification-naming-and-classification) — cách đọc ecs.family.size.
3. [Instance family overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-of-instance-families) — danh mục theo CPU và tính năng.
4. [General-purpose instance families](https://www.alibabacloud.com/help/en/ecs/user-guide/general-purpose-instance-families) — dòng g, thông số cụ thể.
5. [Compute-optimized instance families](https://www.alibabacloud.com/help/en/ecs/user-guide/compute-optimized-instance-families) — dòng c.
6. [Memory-optimized instance families](https://www.alibabacloud.com/help/en/ecs/user-guide/memory-optimized-instance-families-1) — dòng r.
7. [ECS instance type selection](https://www.alibabacloud.com/help/en/ecs/user-guide/best-practices-for-instance-type-selection) — cách chọn theo workload.
8. [Migrate x86 applications to YiTian ECS instances](https://www.alibabacloud.com/help/en/ecs/user-guide/summary-of-the-migration) — Arm64 và điều kiện chuyển ứng dụng.
9. [Overview of burstable instances](https://www.alibabacloud.com/help/en/ecs/user-guide/burst-performance-instance-overview) — CPU credits của t5/t6.
10. [CPU Options for ECS](https://www.alibabacloud.com/help/en/ecs/user-guide/specify-and-view-cpu-options) — khả năng thay CPU cores/threads.
11. [ECS instance network and storage bandwidth](https://www.alibabacloud.com/help/en/ecs/user-guide/network-and-storage-bandwidth-configuration-of-an-ecs-instance) — đánh đổi network/storage ở type được hỗ trợ.
12. [ECS storage I/O performance](https://www.alibabacloud.com/help/en/ecs/user-guide/storage-i-or-o-performance) và [Network bandwidth](https://www.alibabacloud.com/help/en/ecs/user-guide/network-bandwidth/) — baseline/burst và giới hạn.
13. [Instance type change compatibility](https://www.alibabacloud.com/help/en/ecs/user-guide/instance-families-that-support-instance-type-changes) — khi lên cấu hình/đổi thế hệ.

**Lưu ý vận hành:** Tên family, thông số, giá, image và số lượng instance còn hàng phụ thuộc region/AZ và có thể thay đổi. Ví dụ cấu hình trong bài là điểm khởi đầu để thực hành, không thay cho tài liệu sản phẩm hiện hành hoặc kết quả benchmark trên ứng dụng thật.
