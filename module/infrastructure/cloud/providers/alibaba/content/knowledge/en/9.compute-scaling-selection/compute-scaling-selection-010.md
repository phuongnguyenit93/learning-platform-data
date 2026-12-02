# Đánh giá GPU và compute chuyên dụng cho xử lý theo lô trên Alibaba Cloud

## 1. Bối cảnh và mục tiêu

Một hệ thống thương mại điện tử có thể cần xử lý 500.000 ảnh sản phẩm mỗi đêm, dựng thumbnail nhiều kích thước, nhận diện đối tượng bằng mô hình AI, làm sạch dữ liệu log hoặc huấn luyện mô hình gợi ý. Các tác vụ này khác API phục vụ người dùng theo thời gian thực: chúng thường có **đầu vào xác định, kết thúc sau khi xử lý xong, có hạn chót (deadline)** và có thể chia thành nhiều công việc độc lập.

Bài học **“Đánh giá GPU và compute chuyên dụng cho xử lý theo lô”** thuộc chương **Co giãn và lựa chọn compute**, mô-đun **CLOUD_PROVIDERS_ALIBABA**. Nó nối phần VPC/ECS/OSS/RDS với container, serverless, xử lý sự kiện, giám sát và kiểm soát chi phí. Trọng tâm không phải “GPU luôn nhanh hơn CPU”, mà là **chọn đúng phần cứng, phương thức vận hành và kiến trúc job để hoàn tất khối lượng công việc đúng hạn với chi phí hợp lý**.

Sau bài này, người học có thể:

1. Phân biệt batch, online serving, streaming và tác vụ HPC phân tán.
2. Nhận diện workload cần CPU tối ưu, memory-optimized, GPU, bare metal hoặc cụm HPC.
3. So sánh ECS GPU, GPU container trên ACK/ECI, PAI-DLC, Elastic High Performance Computing (E-HPC) và ECS Auto Scaling.
4. Đánh giá **GPU compute, VRAM, CPU/RAM, storage I/O, network, dependency, quota và region** trước khi chọn instance.
5. Thiết kế batch pipeline dùng OSS và một hàng đợi/orchestrator, có checkpoint, retry và khả năng chạy lại.
6. Xây dựng benchmark cùng dữ liệu và SLA; tính **chi phí cho một đơn vị công việc thành công** thay vì chỉ xem giá/giờ.
7. Đề xuất kế hoạch Spot/Pay-as-you-go, capacity fallback, quan sát vận hành và thu hồi tài nguyên.

**Phạm vi:** phần cứng và điều phối job. Bài không nhằm biến một workload Java/Spring Boot đơn giản thành bài toán machine learning; GPU chỉ là một lựa chọn khi đặc điểm tính toán thực sự phù hợp.

## 2. Hiểu đúng “xử lý theo lô” (batch processing)

Batch là cách chạy một tập công việc ở thời điểm hoặc theo lịch định trước, không yêu cầu trả kết quả tức thì cho từng HTTP request. Ví dụ:

- Chuyển đổi 100.000 ảnh JPEG sang WebP vào ban đêm.
- Nhận dạng hình ảnh/video bằng model đã huấn luyện rồi ghi metadata vào OSS/RDS.
- Tổng hợp log từ OSS và tính báo cáo cuối ngày.
- Huấn luyện mô hình ML trong vài giờ, lưu checkpoint định kỳ.
- Dựng khung hình 3D, giải hệ phương trình khoa học hoặc mô phỏng Monte Carlo.
- Xử lý dữ liệu ETL, nén/giải nén hoặc mã hóa hàng triệu tệp.

| Loại tải | Đặc điểm | Thiết kế compute phù hợp |
|---|---|---|
| Online API | Độ trễ từng request, chạy liên tục | ECS/ACK/Function Compute có autoscaling và health check |
| Batch độc lập | Nhiều file/record, hoàn thành trước deadline | CPU/GPU worker co giãn, ECS/ECI/ACK Jobs |
| Batch có phụ thuộc | Stage A → B → C, retry theo bước | Workflow/DAG + scheduler + lưu trạng thái |
| AI training | Model, dataset lớn, GPU/VRAM, checkpoint | ECS GPU, PAI-DLC, E-HPC nếu có yêu cầu HPC |
| HPC tightly coupled | Các tiến trình giao tiếp tốc độ cao/MPI | E-HPC, SCC/bare metal, mạng và storage phù hợp |
| Streaming liên tục | Sự kiện đến liên tục, cửa sổ thời gian | Dịch vụ stream/event và consumer ổn định; chỉ tách batch khi phù hợp |

**Đặc điểm có lợi cho GPU:** phép toán vector/matrix lớn, đủ dữ liệu để chạy song song, kernel GPU hiệu quả, dữ liệu/batch đủ lớn để bù thời gian khởi tạo và copy từ CPU sang GPU.

**Đặc điểm có thể không phù hợp GPU:** số lượng công việc ít, thao tác I/O lớn so với compute, logic phân nhánh/tuần tự, đọc hàng triệu file nhỏ từ mạng, mô hình quá nhỏ hoặc code/library không dùng GPU.

### 2.1. Các chỉ số cần biết trước khi chọn máy

| Chỉ số | Ví dụ | Vai trò |
|---|---|---|
| Input volume | 500.000 ảnh/ngày, 2 TiB dữ liệu | Sizing throughput và storage |
| Deadline | Hoàn thành trong 4 giờ | Tính số worker tối thiểu |
| Đơn vị song song | 1 ảnh/job, 500 ảnh/shard | Chọn queue, kích cỡ job |
| Compute profile | Decode JPEG, resize, inference | Đo phần CPU/GPU và I/O |
| Peak memory / VRAM | 12 GiB host RAM, 8 GiB VRAM | Chọn instance type |
| Runtime phân vị | p50 300 ms, p95 1,5 s/tệp | Tính công suất bảo thủ |
| Data locality | OSS Singapore, ECS Singapore | Giảm độ trễ, egress và bottleneck |
| Recovery budget | Cho phép chạy lại 2% job | Chọn Spot, checkpoint/retry |
| Success definition | Đầu ra đúng, không thiếu/trùng | Thiết kế idempotency và kiểm tra dữ liệu |
| Cost budget | Số tiền/100.000 tệp | So sánh phương án theo kết quả |

Không tính số node chỉ theo **tổng dữ liệu / băng thông lý thuyết**. Năng suất thực còn phụ thuộc tải dữ liệu, warm-up, kích cỡ batch, hiệu suất code, lượng file lỗi và số lần retry.

## 3. Những họ tài nguyên compute cần so sánh

Alibaba Cloud có nhiều lựa chọn; tên family, đời GPU và khả dụng thay đổi theo **region, zone, quota và thời điểm**. Cần kiểm tra trang *Instance families* và *ECS instance type selection* trước khi quyết định.

| Nhóm | Ví dụ | Điểm mạnh | Giới hạn cần đánh giá |
|---|---|---|---|
| General-purpose ECS | Họ **g** hoặc universal **u** phù hợp | Nhiều CPU/RAM cân đối | Không có CUDA GPU |
| Compute-optimized ECS | Họ **c** / high-frequency **hfc** | CPU throughput, tác vụ nhiều luồng | Không thay GPU cho tensor compute lớn |
| Memory-optimized ECS | Họ **r** | Dataset, cache và xử lý in-memory | RAM nhiều nhưng CPU/I/O có thể thành bottleneck |
| Local storage/big data | Họ **i** / **d** được hỗ trợ | I/O cục bộ, data-intensive | Local disk có vòng đời/rủi ro khác ESSD; hạn chế đổi type |
| GPU compute ECS | **gn**, ví dụ gn7i, gn7e, gn8is, gn9gc | ML training/inference, CUDA, render/GPGPU | VRAM, GPU-hour cost, quota, driver, CPU/GPU ratio |
| vGPU/shared GPU | **vgn/sgn** theo tính năng | Phân chia GPU cho workload nhẹ/đồ họa | Isolation, hiệu năng và quyền truy cập GPU khác full GPU |
| GPU bare metal / SCC | **ebmgn**, **scc** phù hợp | Workload quy mô lớn, interconnect/HPC | Chi phí, topology và yêu cầu vận hành |
| ECI GPU | Elastic Container Instance chỉ định GPU instance type | Batch container ngắn hạn, ít quản lý node | Instance type/driver được hỗ trợ tùy region |
| PAI-DLC | Managed AI training jobs trên GPU | Workflow huấn luyện, framework phân tán | Phù hợp AI; không mặc định dành cho ETL tùy ý |
| E-HPC | Cluster scheduler Slurm/OpenPBS, E-HPC Instant | HPC/batch queue, quản lý job, chia sẻ compute | Thiết kế cluster, queue, filesystem và dữ liệu |
| ACK GPU nodes | Kubernetes Job trên node GPU | Tận dụng hệ sinh thái container và job scheduling | Vận hành ACK, device plugin, quota, lifecycle node |

### 3.1. Phân biệt các family GPU để tránh sai kỳ vọng

Trong tài liệu GPU ECS, **gn7i** có loại GPU **NVIDIA A10 (24 GiB VRAM/card)**, **gn8is** sử dụng **NVIDIA L20 (48 GiB/card)** ở các region được cung cấp, còn các family khác có thể có GPU memory và compute khác. Không suy luận khả năng chạy từ tên **gn** đơn thuần; phải đọc dòng type cụ thể để biết:

- Số **GPU vật lý**, model và VRAM **mỗi card** (không cộng VRAM tùy ý khi model không hỗ trợ sharding).
- Hỗ trợ precision như FP32/FP16/BF16/FP8, Tensor Cores và phiên bản CUDA/framework.
- Số vCPU, host RAM, network bandwidth/PPS, disk IOPS và giới hạn ENI.
- Giao tiếp giữa GPU/node như NVLink hoặc RDMA/eRDMA nếu workload thật sự cần.
- Driver được hỗ trợ, image/OS, tính khả dụng của resource và giới hạn billing/instance change.

**Ví dụ quan trọng:** một model cần 32 GiB VRAM để chạy một tiến trình không tự động chạy trên **hai GPU 24 GiB**. Phải kiểm tra model/tensor parallel, phân hoạch, quantization hoặc chọn GPU có VRAM đủ trên một card.

Đời GPU mới không tự động cho **chi phí trên mỗi job** thấp hơn: tốc độ decode, kích cỡ batch, transfer CPU↔GPU và giá thuê có thể chi phối kết quả.

### 3.2. Cập nhật vòng đời dịch vụ Batch Compute

Dịch vụ **Alibaba Cloud Batch Compute (BatchCompute) cũ đã ngừng hoạt động từ ngày 15/05/2026** theo thông báo chính thức. Alibaba Cloud đã khuyến nghị di chuyển sang **E-HPC Instant Computing**. Vì vậy, **không khởi tạo thiết kế mới dựa trên BatchCompute cũ**; khi đọc tutorial cũ có tên này, phải đối chiếu tính năng với E-HPC/PAI/ACK/ECI hiện được hỗ trợ.

## 4. Chọn CPU hay GPU bằng đặc tính thuật toán

Một công việc có nhiều file không đồng nghĩa GPU là lựa chọn đúng. Cần xem phần thời gian có thể tăng tốc và chi phí di chuyển dữ liệu.

### 4.1. Mô hình thời gian end-to-end

Với một shard dữ liệu:

\[
T_{\text{job}} = T_{\text{queue}} + T_{\text{provision}} + T_{\text{stage}} + T_{\text{preprocess}} + T_{\text{compute}} + T_{\text{write}} + T_{\text{verify}}
\]

Trong đó:

- **Queue/provision:** chờ instance/GPU và khởi tạo container, tải image/driver.
- **Stage/preprocess:** đọc OSS, giải mã ảnh, tokenization, chuẩn hóa dữ liệu.
- **Compute:** CPU hoặc GPU thực thi thuật toán.
- **Write/verify:** ghi output bền vững, kiểm tra completeness, metadata, checksum.

GPU chỉ có thể tăng tốc các phần được chuyển lên GPU. Nếu **80% thời gian là đọc OSS và decode CPU**, GPU compute tăng 10 lần vẫn có mức tăng tốc tổng thấp.

Theo ý tưởng **Amdahl's Law**:

\[
S_{\text{max}} = \frac{1}{(1-p)+p/s}
\]

Với \(p\) là tỷ lệ thời gian có thể tăng tốc và \(s\) là tốc độ tăng tốc phần đó. Ví dụ 60% công việc dùng GPU nhanh hơn 8 lần thì **tổng speedup lý tưởng** chỉ khoảng \(1/(0{,}4+0{,}6/8) \approx 2{,}1\) lần, **chưa kể thời gian copy dữ liệu và khởi động**. Vì vậy không mua GPU đắt chỉ dựa vào benchmark kernel đơn lẻ.

### 4.2. Bảng lựa chọn theo workload

| Tình huống | Điểm nghẽn dự kiến | Thử phương án nào trước? |
|---|---|---|
| Giải nén/nén log, parse JSON, ETL cơ bản | CPU, bộ nhớ hoặc storage I/O | ECS compute-optimized / Spark nếu dữ liệu lớn |
| Nhiều phép hash, mã hóa, phân nhánh | CPU hoặc accelerator chuyên biệt | CPU benchmark trước; chỉ dùng GPU nếu lib hỗ trợ |
| Resize ảnh đơn giản | JPEG decode/encode, I/O | CPU nhiều luồng; GPU nếu batch lớn và lib được tối ưu |
| Inference ảnh/video hàng loạt | Tensor compute, VRAM | ECS GPU/ACK/ECI GPU; benchmark batch size |
| Fine-tune/training mô hình | GPU compute, VRAM, gradient sync | PAI-DLC, GPU ECS hoặc HPC chuyên dụng |
| Monte Carlo vector hóa rất lớn | Compute song song | GPU hoặc CPU vectorized; đo độ chính xác số |
| MPI tightly coupled | Low-latency network, collective communication | E-HPC/SCC, kiểm tra topology interconnect |
| Sorting/graph dataset quá RAM | Memory, disk bandwidth | Memory-optimized / big-data family trước |
| Render nhiều frame độc lập | GPU/CPU render engine | GPU/CPU pool + Spot, checkpoint theo frame |
| Chạy job rất ngắn và hiếm | Startup overhead | ECI/Function Compute/ECS warm pool tùy runtime |

### 4.3. Khi nào GPU trở thành lựa chọn sai?

- Library chỉ chạy CPU, GPU driver hiện diện nhưng code không gửi kernel lên GPU.
- Dataset nằm ở nhiều object nhỏ, mỗi object phải gọi mạng nhiều lần.
- Batch size quá nhỏ nên GPU luôn chờ CPU cấp dữ liệu.
- Model vượt VRAM và liên tục swap/chuyển dữ liệu.
- Dung lượng CPU/RAM của GPU instance không tương xứng với số CPU worker tiền xử lý.
- Công việc cần tính đúng tuyệt đối một kiểu dữ liệu/precision không được accelerator hỗ trợ.
- GPU có phí giờ cao nhưng thời gian tăng tốc không đủ bù.
- Spot GPU không có capacity ổn định, thời gian chờ và retry vượt deadline.

**Quyết định phải dựa vào end-to-end benchmark**, không lấy đỉnh TFLOPS hay mức GPU utilization cao làm bằng chứng duy nhất.
## 5. Chọn dịch vụ chạy batch theo mức độ quản trị

Phần cứng trả lời “chạy bằng gì”; **nền tảng điều phối** trả lời “ai tạo máy, chia job, retry, giám sát, thu hồi và xử lý khi mất máy”.

| Giải pháp | Chọn khi | Việc nhóm phải quản lý |
|---|---|---|
| **ECS + script + queue** | Workload nhỏ, kiểm soát môi trường cao, cần thử nghiệm đầu tiên | Image, package, OS, GPU driver, startup, shutdown, retry, instance lifecycle |
| **ECS Auto Scaling + queue** | Có nhiều worker giống nhau, nhu cầu dao động | Scaling signal theo queue, bootstrap, termination, spot fallback |
| **ACK Kubernetes Job + GPU node pool** | Nhóm đã có Kubernetes, job containerized, cần quota/namespace và scheduling | Cluster, GPU driver/device plugin, node pool, pod scheduling, cleanup |
| **Elastic Container Instance (ECI) GPU** | Job container ngắn hạn, không muốn duy trì worker node | Chọn GPU instance type, image, tài nguyên, latency startup và quota |
| **PAI Distributed Training (DLC)** | ML training PyTorch/TensorFlow, single-/multi-node, GPU/AI framework | Dataset, image, model, training config, checkpoint, tiêu chí hội tụ |
| **E-HPC / E-HPC Instant** | Simulation khoa học, MPI/Slurm/OpenPBS, batch queue đa tài nguyên | Cluster account, job script, storage, MPI/network, phân phối dữ liệu |
| **Function Compute** | Job nhẹ/ngắn theo sự kiện không cần GPU đặc thù | Giới hạn timeout/memory/concurrency và runtime của function |
| **SCC/bare metal/ECS specialized** | HPC rất lớn, yêu cầu topology và hiệu năng cao | Đảm bảo độ phù hợp phần cứng, scheduling, quota và chi phí |

**Không có một sản phẩm duy nhất tối ưu mọi batch.** Ví dụ, dùng PAI-DLC để nén log JSON thuần CPU có thể làm đội phải học AI training orchestration không cần thiết; dùng Kubernetes cho một job Python chạy mỗi quý có thể tạo thêm gánh quản trị lớn hơn giá trị.

### 5.1. ECS truyền thống hoặc Auto Scaling

Với bài toán nhiều task độc lập, mỗi ECS worker có thể lấy một message từ queue, tải input OSS, xử lý rồi ghi output. **Auto Scaling (ESS)** thêm hoặc loại instance khi chính sách/metric kích hoạt; nó điều chỉnh **số lượng ECS/ECI**, không tự thay vCPU/RAM của một instance đã chạy. Với batch, có thể dùng alarm/signal dựa trên backlog và job duration thay vì chỉ CPU utilization.

Ưu điểm: dễ kiểm soát OS, thư viện C/C++, driver và cache dữ liệu cục bộ. Nhược điểm: phải xây dựng worker lifecycle, log, drain, kết quả job và xử lý khi instance lỗi hoặc bị Spot reclaim.

**Auto Provisioning** là lựa chọn bổ trợ khi cần cấp một nhóm ECS trên nhiều type/zone/billing method trong một lần; nó giúp chọn khả dụng tốt hơn, nhưng **không phải job queue hay workflow scheduler**. Hàng đợi công việc vẫn cần quản lý trạng thái và retry.

### 5.2. Kubernetes Jobs trên ACK

Dùng khi ứng dụng được đóng gói thành container và nhóm đã vận hành ACK. Kubernetes hỗ trợ Job chạy đến khi hoàn thành, parallelism/completions, retry và giới hạn active deadline. Với GPU, node phải có driver, thiết bị được phát hiện bởi device plugin/tính năng scheduling phù hợp và request GPU được khai báo rõ.

Ví dụ **Kubernetes Job minh họa**, giả định image đã có ứng dụng xử lý và GPU node pool đã được chuẩn bị:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: render-shard-042
  namespace: batch
  labels:
    application: image-pipeline
    environment: staging
spec:
  backoffLimit: 2
  ttlSecondsAfterFinished: 86400
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: renderer
          image: registry.example.com/batch/renderer:1.2.0
          imagePullPolicy: IfNotPresent
          args: ["--input-manifest", "oss://example-input/manifests/042.json",
                 "--output-prefix", "oss://example-output/rendered/042/"]
          resources:
            requests:
              cpu: "4"
              memory: "16Gi"
            limits:
              cpu: "4"
              memory: "16Gi"
              nvidia.com/gpu: "1"
~~~

**Quan trọng:** image, endpoint OSS và tham số ở đây là ví dụ, không đủ để triển khai ngay. Thực tế cần RAM role hoặc cơ chế ủy quyền cho pod được hỗ trợ, network, credentials tạm thời, GPU device plugin, namespace quota và luồng xác minh output. Nếu dùng **ECI GPU pod**, tính khả dụng của dòng GPU/driver phụ thuộc region và type; không thể yêu cầu mọi model GPU bằng một giá trị chung.

Kubernetes **Job succeeded** chỉ cho biết container thoát với mã hợp lệ theo controller, **không chứng minh output đúng hoặc đầy đủ**. Worker phải kiểm tra dữ liệu, checksum, số lượng record và chỉ đánh dấu hoàn thành sau khi commit.

### 5.3. PAI-DLC cho training AI

**Platform for AI (PAI) – Deep Learning Containers (DLC)** hỗ trợ job single-node/distributed training trên resource phù hợp, có framework phổ biến như PyTorch và TensorFlow, quản lý job/log và một số khả năng fault tolerance/checkpoint theo cấu hình. Người dùng tập trung vào code và tài nguyên huấn luyện thay vì tự tạo mọi node.

Quy trình thường gặp:

1. Chuẩn bị dataset và version trong OSS hoặc storage được hỗ trợ.
2. Chọn PAI workspace, network, image/framework, GPU specification và số worker.
3. Định nghĩa entrypoint training, checkpoint path, log và metric.
4. Submit job; theo dõi trạng thái, GPU utilization, loss/accuracy và thông số distributed training.
5. Ghi model artifact, cấu hình và metadata vào nơi lưu bền vững.
6. Dừng hoặc giải phóng quota/compute phù hợp để ngừng phát sinh phí.

**Không nhầm distributed training với chạy nhiều bản sao độc lập:** distributed training có đồng bộ gradient/parameter, yêu cầu băng thông/năng lực interconnect và mô hình dữ liệu. Tăng số GPU từ 1 lên 8 không tự tăng throughput 8 lần; synchronization và batch scaling có thể giới hạn.

### 5.4. E-HPC cho batch/HPC chuyên dụng

**Elastic High Performance Computing (E-HPC)** tổ chức compute nodes, shared storage và scheduler như **Slurm hoặc OpenPBS** (tùy phiên bản/tính năng). Job có request tài nguyên, queue, trạng thái và logic phân phối phù hợp. E-HPC Instant Computing là hướng được Alibaba Cloud khuyến nghị sau khi BatchCompute cũ ngừng hoạt động.

Ví dụ **Slurm job script**, giả định cluster đã có GPU node và scheduler hỗ trợ GPU resources:

~~~bash
#!/bin/bash
#SBATCH --job-name=batch-inference
#SBATCH --partition=gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --gpus=1
#SBATCH --mem=32G
#SBATCH --time=02:00:00
#SBATCH --output=logs/%x-%j.out

set -euo pipefail
module load cuda   # Chỉ dùng nếu cluster đã khai báo module này
python /shared/jobs/infer.py \
  --manifest /shared/manifests/shard-042.json \
  --output /shared/results/shard-042/
~~~

Lệnh nộp Slurm (trong cluster đã được cài scheduler):

~~~bash
sbatch jobscript.slurm
squeue -u "$USER"
sacct -j <JOB_ID> --format=JobID,State,Elapsed,ExitCode
~~~

Tên **partition**, lệnh module, đường shared filesystem và cách dùng GPU resource phải được điều chỉnh theo cluster. Trên hệ thống dùng OpenPBS, script và lệnh nộp job khác Slurm. Đây **không phải** script có thể chạy trên ECS trống chưa có E-HPC.

## 6. Pipeline batch dùng OSS, queue và compute co giãn

Một kiến trúc phổ biến dùng OSS làm nguồn dữ liệu bền vững, **Simple Message Queue (SMQ, tên trước đây MNS)** hoặc hàng đợi tương đương để phân phối task, compute worker xử lý và OSS lưu output. RDS/Tablestore hoặc hệ thống metadata khác lưu trạng thái job tùy thiết kế.

~~~mermaid
flowchart LR
    SRC["OSS input\nảnh, video, dataset"] --> INGEST["Manifest / Job submitter"]
    INGEST --> Q["SMQ / queue\nTask IDs, không nhét file lớn vào message"]
    Q --> SCALE["Scheduler + scaling policy"]
    SCALE --> CPU["CPU worker pool"]
    SCALE --> GPU["GPU worker pool"]
    CPU --> OSS["OSS output\nversioned & idempotent"]
    GPU --> OSS
    CPU --> META["Job metadata store"]
    GPU --> META
    META --> OBS["SLS / CloudMonitor\nalert, audit, cost"]
    Q -. "retry / dead-letter" .-> DLQ["DLQ + operator review"]
~~~

Luồng cơ bản:

1. **Job submitter** liệt kê input và tạo manifest bất biến: job ID, input object key/version, checksum, algorithm version và output path.
2. Tạo task/shard với ID ổn định; đẩy **tham chiếu**, không phải nội dung file lớn, vào queue.
3. Scheduler chọn pool CPU/GPU tùy yêu cầu được đánh dấu trong manifest hoặc profile thực nghiệm.
4. Worker lấy task và quyền truy cập OSS bằng role/credential tạm thời.
5. Worker đọc input, xử lý, ghi output vào **đường tạm hoặc object key được version hóa**.
6. Xác minh output (count/checksum/schema), commit trạng thái **Succeeded** theo cơ chế chống chạy trùng.
7. Nếu lỗi có thể phục hồi, retry với giới hạn; lỗi dữ liệu/logic không phục hồi phải đưa ra DLQ để phân loại.
8. Scaling giảm khi queue cạn; thu hồi compute theo quy trình, không xóa dữ liệu đang ghi dở.

### 6.1. Vì sao manifest và idempotency quan trọng?

Message queue thường có cơ chế **at-least-once delivery**: cùng task có thể được gửi lại khi worker crash hoặc timeout trước ACK. Vì vậy không thể chỉ “nhận message rồi ghi output” mà không có cơ chế xử lý trùng.

Ví dụ:

~~~json
{
  "jobId": "product-images-2026-11-29",
  "shardId": "042",
  "algorithmVersion": "resize-webp-v3",
  "inputs": [
    {"bucket": "shop-assets-input", "key": "raw/sku-1001.jpg", "version": "v1"},
    {"bucket": "shop-assets-input", "key": "raw/sku-1002.jpg", "version": "v3"}
  ],
  "outputPrefix": "processed/resize-webp-v3/shard-042/",
  "attempt": 1
}
~~~

Đây là cấu trúc nội bộ minh họa, **không phải message schema bắt buộc của SMQ**. Field version phải tương ứng versioning thật nếu bucket bật tính năng này; nếu không, dùng checksum/manifest version.

Nguyên tắc:

- **jobId + shardId + algorithmVersion** xác định một đơn vị công việc logic.
- Output key ổn định theo ID, hỗ trợ PUT có điều kiện hoặc commit marker; tránh tạo hàng trăm bản sao do retry.
- Chỉ ACK sau khi output đã được xác minh và commit.
- Nếu worker crash sau khi ghi output nhưng trước ACK, lần retry phải phát hiện kết quả đã hoàn tất và không ghi/ghi phí trùng một cách không kiểm soát.
- Dùng trạng thái **Pending → Running (lease) → Succeeded/Failed** với compare-and-set/transaction nếu hệ thống metadata hỗ trợ.
- Nếu batch phụ thuộc nhiều bước, checkpoint và trạng thái phải ghi rõ dependency; không để stage sau đọc output chưa commit.

## 7. Dữ liệu và network có thể quyết định hiệu năng hơn GPU

### 7.1. Đặt compute gần dữ liệu

Thông thường nên chọn **compute và OSS cùng region** khi chính sách dữ liệu cho phép. Nếu GPU ở region A nhưng dataset ở region B, độ trễ và phí truyền dữ liệu liên region có thể ăn hết lợi ích tính toán.

Đối với dữ liệu dung lượng lớn, xem xét:

- Dùng **OSS endpoint nội bộ/VPC** phù hợp và quyền RAM đúng khi resource nằm trong cùng region theo hướng dẫn dịch vụ.
- Định nghĩa số luồng đọc/ghi, hạn mức request/throughput và kích thước object.
- Đọc dữ liệu theo **shard lớn vừa đủ** thay vì gọi hàng triệu GET tuần tự cho file vài kilobyte.
- Khi xử lý nhiều epoch, cân nhắc **staging dữ liệu tới ESSD hoặc storage local/parallel filesystem** phù hợp, có kế hoạch xóa cache sau job.
- Với training nhiều node, shared filesystem/CPFS hoặc nguồn dữ liệu hiệu suất cao có thể phù hợp hơn việc mỗi rank cùng tải lại một object từ OSS.
- Với kết quả xử lý quan trọng, phải ghi vào **OSS hoặc storage bền vững**, không chỉ disk tạm có thể mất khi Spot instance bị thu hồi.

### 7.2. Tránh thiếu CPU khi dùng GPU

Pipeline ảnh thường gồm đọc file → JPEG decode → resize/crop → normalize → copy sang GPU → inference → copy output → encode/ghi OSS. Nếu CPU có quá ít core, **nvidia-smi** có thể báo GPU bận dưới 20% dù GPU chưa hề thiếu năng lực.

Tối ưu có thứ tự:

1. Dùng **profiling** để xem CPU decode, disk I/O, network, GPU kernel và copy.
2. Tăng prefetch và số data-loader workers trong ngưỡng RAM/I/O cho phép.
3. Batch các input tương đồng; không đẩy 1 ảnh/lần lên GPU nếu kernel có overhead lớn.
4. Chuyển một số bước tiền xử lý sang GPU **nếu có library được hỗ trợ** và kết quả đúng.
5. Cân nhắc pinned memory, async data transfer và streams khi framework/hardware hỗ trợ.
6. Đo lại **files/sec end-to-end**, không chỉ GPU utilization.

Đưa GPU utilization từ 30% lên 90% không tự động tốt nếu số file hoàn thành, accuracy hoặc chi phí/record không cải thiện.

### 7.3. Kiểm soát dữ liệu và quyền

- Bucket input thường chỉ cần **GetObject/ListObjects** trong prefix được phép.
- Bucket output cần **PutObject** cho đúng prefix; quyền DeleteObject nếu cần phải phê duyệt riêng.
- Tránh nhúng AccessKey vào container image, job script, log hoặc notebook; dùng **RAM role/STS**.
- Mã hóa dữ liệu và backup/checkpoint theo mức độ nhạy cảm; quản lý khóa KMS nếu áp dụng.
- Giữ worker trong VPC/subnet phù hợp, Security Group tối thiểu, không mở SSH/public IP cho mọi GPU worker.
- Gắn **owner, application, environment, cost-center, jobId, expires-at** để truy vết và thu hồi.
- Đối với dữ liệu cá nhân, quy định retention của bản trung gian, output, checkpoint và log; không mặc định dữ liệu thử nghiệm được dùng vô thời hạn.
## 8. Benchmark CPU và GPU trước khi quyết định

Một benchmark chỉ có giá trị nếu **cùng dữ liệu, cùng thuật toán, cùng mức độ chính xác và cùng điểm bắt đầu/kết thúc**. Không so GPU chạy riêng kernel matrix với CPU chạy cả download, decode và upload.

### 8.1. Quy trình benchmark

1. Chọn tập mẫu đại diện: tệp nhỏ/lớn, dữ liệu bình thường/ngoại lệ, độ phức tạp ở p50/p95, và tỷ lệ file lỗi.
2. Khóa phiên bản code, framework, driver, CUDA/cuDNN, model weights, precision, seed, image và manifest.
3. Đo riêng thời gian **đợi tài nguyên**, **pull image**, **tải model**, **đọc OSS**, **preprocess**, **compute**, **ghi output**, **verify**.
4. Chạy CPU và GPU ở cùng đầu vào, so sánh output bằng checksum/schema và tiêu chí accuracy nếu là AI.
5. Đo cold cache và warm cache; lặp nhiều lần để thấy biến thiên theo thời gian và region/zone.
6. Với GPU, thử nhiều batch size, số data-loader workers, concurrency và kiểu precision.
7. Đo tỷ lệ thất bại, retries, output chính xác và chi phí lưu trữ/log/network.
8. So sánh cả **makespan**, **throughput** và **chi phí cho 1.000 output thành công**.
9. Chỉ đưa phương án vào production khi đã chứng minh đạt deadline có thêm biên cho retry/thiếu hàng.

| Metric | Ý nghĩa |
|---|---|
| Throughput | Số object/tokens/frames hợp lệ trên giây |
| Makespan | Thời gian từ khi nhận job đến khi toàn bộ output được commit |
| GPU utilization/VRAM | GPU có bận không, bộ nhớ card có đủ không |
| CPU usage/host memory | Decode, data loading, preprocessing có bị nghẽn không |
| Disk/network/OSS throughput | Kiểm tra thời gian tải và lưu dữ liệu |
| Retry/failure | Số job chạy lại hoặc output sai |
| Data quality | Checksum, schema, inference accuracy, tính lặp lại |
| Cost per successful item | Chỉ số kinh tế để so sánh |
| Time-to-ready | Thời gian chờ capacity, tạo instance, pull image và tải model |

### 8.2. Công cụ quan sát an toàn

Trên máy GPU có NVIDIA driver hợp lệ, có thể xem thông số bằng các lệnh **chỉ đọc**:

~~~bash
nvidia-smi

# GPU utilization và VRAM (lấy mẫu 5 giây một lần).
nvidia-smi --query-gpu=index,name,utilization.gpu,memory.used,memory.total,power.draw \
  --format=csv -l 5

nproc
free -h
df -h
uptime
~~~

Nếu có sysstat có thể dùng iostat/sar; với training, dùng profiler của PyTorch/TensorFlow hoặc exporter phù hợp như DCGM. **nvidia-smi hiển thị khả năng CUDA tối đa của driver**, không nhất thiết là CUDA Toolkit/library của image. Khi lỗi tương thích, kiểm tra thêm **torch.version.cuda**, framework, driver và kiến trúc GPU.

GPU utilization 90% không bảo đảm throughput cao hoặc tiết kiệm phí; VRAM sử dụng nhiều cũng có thể là cache của framework. Phải đặt số liệu này cạnh **số file thực sự hoàn thành đúng**.

### 8.3. Chọn batch size và VRAM

Bộ nhớ GPU phải chứa model, tensors, activations, buffers và runtime overhead; training còn cần gradients/optimizer states, còn LLM inference có thể cần KV cache. Không ước tính chỉ bằng dung lượng file model trên disk.

- Batch nhỏ: kernel launch/copy overhead chiếm tỷ lệ lớn, GPU thường không được lấp đầy.
- Batch tăng: throughput có thể tăng cho đến ngưỡng, đồng thời VRAM và latency/batch tăng.
- Batch quá lớn: lỗi CUDA out of memory, chuyển dữ liệu hoặc kernel thất bại.
- Mixed precision/quantization: có thể giảm VRAM, nhưng cần kiểm tra accuracy và GPU/framework support.

**Quy tắc:** benchmark nhiều batch size, ghi VRAM peak, throughput, lỗi, correctness; không lấy kích cỡ lớn nhất vừa chạy được làm mặc định.

## 9. Đánh giá chi phí theo kết quả, không chỉ giá/giờ

Tổng chi phí của pipeline gồm:

\[
C_{\mathrm{total}}=C_{\mathrm{compute}}+C_{\mathrm{storage}}+C_{\mathrm{network}}+C_{\mathrm{requests}}+C_{\mathrm{orchestration}}+C_{\mathrm{observability}}+C_{\mathrm{retry}}
\]

\[
C_{\mathrm{per\ success}}=\frac{C_{\mathrm{total}}}{N_{\mathrm{verified\ outputs}}}
\]

Chi phí **provision, queue, tải image/model và chạy lại** phải được tính theo điều kiện billing của sản phẩm. Tương tự, compute rẻ nhưng chờ GPU hàng giờ có thể làm trễ deadline.

### 9.1. Ví dụ số liệu giả định

Giả sử có **50.000 ảnh**, deadline 3 giờ. Giá và tốc độ dưới đây **chỉ là số liệu giả lập phục vụ bài tập**, không phải giá Alibaba Cloud. Giả định mọi worker độc lập, dữ liệu đủ nhanh và output đạt chất lượng giống nhau.

| Kịch bản | Thời gian mỗi ảnh/worker | Số worker | Giá/worker-giờ | Startup overhead | Makespan ước tính | Compute cost ước tính |
|---|---:|---:|---:|---:|---:|---:|
| CPU 8 worker | 2,4 giây | 8 | 0,60 USD | 0 | 4,17 giờ | 20,00 USD |
| CPU 12 worker | 2,4 giây | 12 | 0,60 USD | 0 | 2,78 giờ | 20,00 USD |
| GPU 2 worker | 0,4 giây | 2 | 3,60 USD | 10 phút | 2,95 giờ | 21,20 USD |

Tốc độ mỗi ảnh trên GPU nhanh hơn CPU **6 lần**, nhưng phương án GPU 2 worker lại **đắt hơn CPU 12 worker** trong mô hình giả định. CPU 8 worker rẻ về số lượng máy nhưng **trễ deadline**; CPU 12 và GPU 2 đều đạt. Nếu quota không cho tạo 12 CPU worker, GPU có thể hợp lý hơn; ngược lại nếu phải thêm thời gian tải model và phí OSS, kết quả có thể đảo ngược.

Các số này chưa tính khả năng chia task không đồng đều, lỗi và retry. **Không biến bảng ví dụ thành benchmark hoặc đơn giá thật**. Khi lập quyết định thực, lấy giá theo region và instance type tại thời điểm đặt hàng.

### 9.2. Thứ tự chọn phương án

1. Loại phương án **không đáp ứng bảo mật, correctness, license/driver và deadline**.
2. So sánh chi phí cho **mỗi output hợp lệ** của phương án còn lại.
3. Thêm headroom cho dữ liệu tăng, retries và thiếu capacity.
4. Kiểm tra **region/zone, quota, billing method, bandwidth và chi phí truyền dữ liệu**.
5. Tính công vận hành: quản lý cả cluster chỉ để chạy 1 job ngắn có thể kém hợp lý hơn dịch vụ được quản lý.
6. Lưu benchmark, giả định và phiên bản, đánh giá lại khi code, model, GPU hoặc giá thay đổi.

## 10. Spot GPU, khả dụng tài nguyên và thiết kế chịu lỗi

**Spot ECS** dùng compute capacity còn trống, có giá biến động và có thể bị thu hồi khi market price vượt bid hoặc thiếu tài nguyên. Theo tài liệu ECS hiện hành, người dùng có thể nhận thông báo interruption với khoảng thời gian chuẩn bị **ngắn, thường khoảng năm phút** trước khi release. Không phụ thuộc vào thông báo để bảo đảm checkpoint thành công.

| Tiêu chí | Spot | Pay-as-you-go |
|---|---|---|
| Giá | Có thể tiết kiệm đáng kể, biến động | Theo giá phương thức thanh toán tại thời điểm sử dụng |
| Capacity | Có thể thiếu hoặc bị reclaim | Vẫn phụ thuộc quota/khả dụng |
| Deadline | Cần buffer và fallback | Phù hợp hơn cho công suất nền |
| Dữ liệu | Phải lưu output/checkpoint ngoài node có thể bị release | Vẫn cần backup và phục hồi |
| Workload | Shard độc lập, rendering, inference, training có checkpoint | Stateful batch, deadline sát hoặc khó retry |
| Vận hành | Có xử lý interruption, retry, scale fallback | Ít preemption nhưng vẫn có lỗi thường |

**Chiến lược lai:** giữ một nhóm Pay-as-you-go đảm nhiệm backlog bắt buộc, tăng thêm Spot khi có capacity; nếu Spot thiếu, có ngưỡng kích hoạt thêm Pay-as-you-go hoặc chuyển quota đã duyệt.

### 10.1. Checkpoint và idempotency

Với job chạy bốn giờ, nếu chỉ lưu kết quả cuối, một lần Spot reclaim ở giờ thứ ba có thể mất gần như toàn bộ phần compute đã trả tiền. Thiết kế:

1. Chia job lớn thành shard đủ nhỏ để chạy lại (theo số ảnh, frame, epoch hoặc timestep).
2. Mỗi shard ghi **output bền vững lên OSS** và commit trạng thái khi verify đạt.
3. Training lưu **model, optimizer và scheduler state** vào storage bền vững theo chu kỳ.
4. Worker nhận thông báo reclaim thì **drain**: ngừng nhận job mới, cố checkpoint trong thời gian cho phép.
5. Retry chỉ những shard chưa commit; cùng shard ID/algorithm version không tạo output trùng.
6. Đặt retry budget và DLQ; không retry vô hạn với dữ liệu lỗi schema.
7. Khi worker mới khởi động, đọc manifest/checkpoint để tiếp tục; không giả định local disk cũ còn tồn tại.

~~~mermaid
stateDiagram-v2
    [*] --> Queued
    Queued --> Running: Worker lấy task
    Running --> Succeeded: Verify output & commit
    Running --> Retrying: Crash / timeout / reclaim
    Retrying --> Queued: Retry còn cho phép
    Retrying --> Failed: Hết retry budget
    Running --> Failed: Lỗi không thể phục hồi
    Succeeded --> [*]
    Failed --> [*]
~~~

ECS Spot có chế độ **Release** và trong điều kiện hỗ trợ có **Stop in Economical Mode**; chế độ thứ hai giữ disk/snapshot/EIP nhưng không bảo đảm restart vì có thể thiếu capacity hoặc market price vượt bid. Đừng để dữ liệu quan trọng chỉ trên disk tạm/instance có thể release.

### 10.2. Capacity fallback

- Kiểm tra **availability theo zone, region, instance type và quota GPU** trước khi chạy.
- Chuẩn bị một vài type tương đương có **VRAM, precision, driver và network** đáp ứng yêu cầu thực.
- Dùng nhiều zone trong cùng region nếu workflow và data locality cho phép.
- Với giai đoạn không cần CUDA, chuyển preprocess thành CPU pool thay vì đợi GPU.
- Tính **time-to-ready** gồm chờ cấp máy, pull image và tải model.
- Khi còn quá ít thời gian trước deadline, kích hoạt công suất đã đặt trước/Pay-as-you-go theo chính sách thay vì hy vọng Spot xuất hiện.
- Không coi mọi GPU type thay thế là tương đương về throughput; cần benchmark từng lựa chọn.
## 11. Tính số worker và thiết kế scaling theo backlog

Với batch, **CPU utilization hay GPU utilization không đủ để dự đoán việc hoàn thành trước deadline**. Hệ thống cần biết còn bao nhiêu task, mất bao lâu để xử lý và thời gian còn lại.

Ước lượng đơn giản khi mỗi worker xử lý tối đa \(k\) task song song:

\[
N_{\mathrm{workers}} \approx
\left\lceil
\frac{B \times t_{\mathrm{task}}}
{k \times (D - T_{\mathrm{startup}} - T_{\mathrm{reserve}})}
\right\rceil
\]

Trong đó:

- \(B\): số task còn tồn.
- \(t_{\mathrm{task}}\): thời gian xử lý mỗi task ở worker type đã benchmark.
- \(k\): concurrency thực tế trên mỗi worker (không lấy lớn hơn mức CPU/GPU/VRAM chịu được).
- \(D\): thời gian còn lại đến deadline.
- \(T_{\mathrm{startup}}\): provision, pull image, load model.
- \(T_{\mathrm{reserve}}\): buffer cho lỗi, skew và retry.

Công thức chỉ là **ước lượng sơ bộ**, bỏ qua contention, chênh lệch task duration và giới hạn quota. Với bài toán có đuôi tác vụ dài, dùng phân phối p95/p99 và mô phỏng queue để tránh tính thiếu node.

### 11.1. Metric điều khiển scaling

| Metric | Vai trò |
|---|---|
| Visible queue depth | Số task chưa được nhận |
| In-flight/leased tasks | Số task đã giao nhưng chưa commit |
| Arrival rate | Task mới sinh ra mỗi giây |
| Completion rate | Output hợp lệ hoàn tất mỗi giây |
| Oldest message age | Task cũ nhất chờ bao lâu; phát hiện backlog gây trễ |
| Provision time | Từ yêu cầu tạo worker đến lúc có thể nhận việc |
| Effective concurrency | Task thực sự xử lý song song/worker |
| Spot interruption rate | Tỷ lệ mất worker trong cửa sổ vận hành |
| Deadline forecast | Thời điểm dự kiến hoàn tất nếu giữ công suất hiện tại |

**Scale-out** khi backlog tăng và forecast vượt ngưỡng, nhưng đặt max capacity theo ngân sách và quota. **Scale-in** khi queue giảm phải có **drain lifecycle**: worker ngừng nhận task mới, commit những task đang chạy, giải phóng lease hoặc cho chúng timeout/retry an toàn. Nếu chỉ giết worker khi CPU thấp, có thể làm mất cả batch đang chờ flush output.

### 11.2. Phân chia CPU preprocessing và GPU inference

Một pool hỗn hợp thường hiệu quả hơn gán cả pipeline cho GPU instance:

~~~mermaid
flowchart LR
    IN["OSS raw objects"] --> Q1["Queue: decode/preprocess"]
    Q1 --> CPU["CPU pool\nnormalize, resize, package"]
    CPU --> STAGE["OSS intermediate / manifests"]
    STAGE --> Q2["Queue: GPU inference"]
    Q2 --> GPU["GPU pool\nbatch inference"]
    GPU --> OUT["OSS result + verified metadata"]
    CPU -. "metrics & logs" .-> OBS["CloudMonitor / SLS"]
    GPU -. "metrics & logs" .-> OBS
~~~

Lợi ích: CPU pool có thể scale theo I/O/decode, GPU pool scale theo tensor workload, và GPU không trả phí chỉ để đợi preprocess. Đổi lại có thêm **intermediate storage, ghi/đọc hai lần, nhiều stage và failure paths**. Chỉ chia thành hai pool khi benchmark chứng minh lợi ích lớn hơn overhead.

## 12. Runbook triển khai GPU batch có kiểm soát

### 12.1. Preflight

| Kiểm tra | Câu hỏi bắt buộc |
|---|---|
| Nghiệp vụ | Job ID/owner, deadline, input volume, tiêu chí kết quả đúng? |
| Dữ liệu | OSS bucket/region, classification, checksum, retention, output key? |
| Compute | CPU/GPU type, VRAM, driver/framework, quota và availability? |
| Network | VPC/vSwitch, route tới OSS, yêu cầu Internet, SG? |
| Security | RAM role, quyền input/output, KMS, log không lộ secret? |
| Scheduler | ECS/ACK/ECI/PAI/E-HPC, retry, DLQ, checkpoint, worker TTL? |
| Chi phí | Budget, pay-as-you-go/Spot, cap, cảnh báo và đường rollback? |
| Observability | Job metrics, GPU metrics, task count, dead letter và log? |
| Thu hồi | Khi hoàn thành/lỗi/timeout thì máy, disk, cache, log được xử lý ra sao? |

### 12.2. Quy trình triển khai

1. **Đăng ký manifest**: job ID, algorithm version, input object versions/checksums, output prefix, deadline, owner và cost center.
2. **Chạy CPU baseline** trên mẫu nhỏ. Nếu có GPU, chọn 1 GPU instance để kiểm thử driver, CUDA framework và correctness trước khi scale.
3. **Benchmark** theo mục 8; ghi throughput, output validity, startup, data staging và cost.
4. **Duyệt kế hoạch**: loại compute, số lượng tối đa, region, budget và phương án Spot fallback.
5. **Cấp quyền tối thiểu**, chuẩn bị image/container digest bất biến và private network.
6. **Submit thử một shard** và xác minh file, checksum, log, metadata, idempotency.
7. **Scale theo backlog** trong mức max capacity đã duyệt. Quan sát cả GPU lẫn OSS/RDS, queue và deadline forecast.
8. **Phản ứng lỗi**: retry lỗi transient có backoff, quarantined shard lỗi dữ liệu, checkpoint với Spot interruption.
9. **Tổng kết output**: kiểm tra tổng số shard, manifest và kết quả cuối, không chỉ dựa vào process exit code.
10. **Thu hồi**: scale pool về 0 hoặc release resource tạm, giữ output/checkpoint theo retention; đối soát phí.

### 12.3. Pseudocode của worker có thể chạy lại

~~~text
function process(shard):
    key = (shard.jobId, shard.shardId, shard.algorithmVersion)

    if committed_output_exists(key):
        acknowledge(shard)
        return

    lease = acquire_lease(key, bounded_timeout)
    if not lease:
        retry_later(shard)
        return

    try:
        inputs = fetch_and_verify_objects(shard.manifest)
        outputs = transform(inputs, pinned_code_and_model_version)

        write_outputs_to_versioned_or_staging_keys(outputs)
        verify_outputs_count_checksum_schema()
        commit_manifest_once(key, output_locations)

        acknowledge(shard)
    catch transient_error:
        record_attempt_and_retry_with_backoff()
    catch invalid_input:
        quarantine_and_record_failure()
    finally:
        release_lease_if_owned()
~~~

Đây là giả mã, không phải API của một sản phẩm cụ thể. **Commit và ACK phải được phối hợp chống race condition** nếu nhiều worker xử lý lại cùng shard. Lease có timeout để tránh job kẹt vĩnh viễn nếu worker biến mất.

### 12.4. Ngừng job và cleanup

- Ngừng đưa input mới vào queue; xác định task đang in-flight.
- Nếu dừng bình thường, cho task hoàn tất hoặc checkpoint; nếu cần hủy khẩn cấp, giữ dấu vết để xác định task phải chạy lại.
- Tổng hợp thành công/thất bại, lưu danh sách object lỗi trong DLQ hoặc report.
- Tắt GPU pool khi không còn task; không giữ instance đắt chạy idle qua đêm chỉ vì script kết thúc.
- Thu hồi EIP, temporary disk, image cache, worker/cluster resource không còn cần; **không xóa OSS input/output hoặc shared cluster của dự án khác**.
- Đối chiếu hóa đơn compute, storage, network/requests, log; ghi bài học tối ưu cho batch sau.

## 13. Giám sát chuyên dụng cho batch GPU/HPC

### 13.1. Bốn lớp quan sát

1. **Business/job:** submitted, queued, running, success, failed, completed records, deadline forecast.
2. **Compute:** GPU SM utilization, VRAM used/peak, CPU, host RAM, disk I/O, network, node health, GPU error/ECC.
3. **Data:** OSS GET/PUT rate, latency, data read errors, checksum, total bytes processed, data skew.
4. **Cost/governance:** GPU-hours billed, Spot savings thực tế, idle capacity, cost center, budget, quota consumption.

Kết hợp **CloudMonitor**, **Simple Log Service (SLS)**, logs của scheduler/PAI/ACK và exporter GPU nếu môi trường hỗ trợ. Với NVIDIA GPU, có thể dùng NVIDIA DCGM exporter hoặc giải pháp giám sát được Alibaba Cloud/ACK hỗ trợ; cần chú ý namespace và quyền truy cập. Không coi mọi metric GPU đều có sẵn mặc định trên một ECS vừa tạo.

### 13.2. Các cảnh báo hữu ích

| Cảnh báo | Ví dụ điều kiện | Hành động |
|---|---|---|
| Deadline at risk | Forecast hoàn thành muộn hơn deadline | Mở rộng đúng pool hoặc giảm đầu vào ưu tiên thấp |
| GPU idle but billed | Utilization thấp lâu trong khi có backlog | Kiểm tra data loader, I/O, driver và scheduling |
| GPU OOM | CUDA allocation failed | Giảm batch, kiểm tra model/VRAM và memory leak |
| High queue age | Message cũ chờ lâu | Kiểm tra worker capacity và lease stuck |
| Retry storm | Retry rate tăng liên tục | Kiểm tra lỗi hệ thống, chặn retry vô hạn |
| Spot interruption burst | Nhiều worker bị thu hồi | Kích hoạt Pay-as-you-go fallback |
| OSS bottleneck | Nhiều 429/5xx/timeout hoặc request latency cao | Backoff/jitter, tối ưu shard và concurrency |
| Cost overrun | Dự toán vượt budget | Dừng scale-out, điều tra idle/duplicate/egress |
| Silent partial success | Job kết thúc nhưng thiếu output | So khớp manifest và committed outputs |
| Checkpoint stale | Không có checkpoint mới theo policy | Xác minh worker và storage trước khi rủi ro thu hồi tăng |

Các ngưỡng nên dựa trên **baseline đo được**. Ví dụ GPU utilization thấp không luôn là lỗi nếu job chủ yếu tiền xử lý; ngược lại GPU 100% liên tục không đồng nghĩa có output đúng.

## 14. Bảng xử lý sự cố thường gặp

| Triệu chứng | Giả thuyết | Kiểm tra/giải pháp |
|---|---|---|
| Không tạo được GPU ECS/ECI | GPU type hết hàng, quota/region hoặc billing restriction | Kiểm tra zone, quota, type khác tương thích, fallback |
| Container không thấy GPU | Device plugin/driver/runtime/resource request sai | Kiểm tra node GPU, plugin và giới hạn nvidia.com/gpu |
| nvidia-smi lỗi | Driver không cài hoặc bị xung đột với kernel | Chọn image/driver hỗ trợ, kiểm tra phiên bản trước khi sửa |
| PyTorch báo CUDA unavailable | Framework image CPU-only, CUDA/driver mismatch | Kiểm tra build framework, nvidia-smi, runtime và container device |
| CUDA out of memory | Batch size/model/activation/fragmentation lớn | Giảm batch, mixed precision có kiểm thử, chọn VRAM đủ |
| GPU utilization thấp | Đợi OSS, decode CPU, nhiều object nhỏ | Profile data loader, prefetch, local staging, shard |
| Throughput không tăng khi thêm GPU | Sync, I/O, CPU, small batch, network | Đo strong/weak scaling và communication overhead |
| E-HPC job ở trạng thái Pending | Không đủ node, partition/queue/resource request sai | Kiểm tra scheduler, GPU count, quota và policy |
| ACK Job Failed/BackoffLimitExceeded | App exit nonzero, OOM, permission OSS, Spot loss | Xem pod logs, describe, events, output/queue |
| Job kết thúc nhưng thiếu output | ACK quá sớm, manifest không đầy đủ, retry race | Kiểm tra committed outputs/chunks, idempotency |
| Spot task mất dữ liệu | Chỉ lưu local disk, checkpoint quá thưa | Ghi OSS và giảm kích thước shard/checkpoint interval |
| Input download chậm | Khác region, OSS request overhead, đường mạng | Đặt compute gần dữ liệu, staged file, tăng song song trong giới hạn |
| Chi phí tăng bất ngờ | Idle GPU, duplicate retries, nhiều egress, disk/log | Đối soát billing theo jobId, dọn node/cache/resource |
| Accuracy sai khi dùng GPU | Precision khác, nondeterminism, preprocessing mismatch | Kiểm tra tolerance, seed, thư viện và version model |
| Worker scale-in làm mất job | Không drain/lease timeout | Lifecycle hook, checkpoint, retry có kiểm soát |

Phương pháp chẩn đoán: **job manifest → scheduler/queue → node allocation → driver/framework → input I/O → compute → output commit → hóa đơn**. Sửa một lớp một lần rồi đo lại.

## 15. Ba tình huống lựa chọn compute

### 15.1. Xử lý ảnh hàng đêm

Một hệ thống shop có 300.000 ảnh/ngày, cần resize nhiều kích cỡ và chạy nhận dạng nhãn sản phẩm trước 06:00. Đề xuất:

- Dùng **CPU pool** cho decode/resize nếu benchmark chứng minh CPU rẻ và đủ throughput.
- Dùng **GPU pool** cho image embedding/inference; batch ảnh vừa với VRAM.
- Input/output ở OSS cùng region, metadata ở DB, queue phân phối theo shard.
- Nếu nhiều shard độc lập, có thể dùng ECS Spot/ECI Spot với retry; giữ Pay-as-you-go baseline khi deadline sát.
- Đo số ảnh thành công/giờ, chất lượng output và phí mỗi 1.000 ảnh.

Đừng gắn GPU cho mọi job chỉ vì có bước AI; tách stage khi lợi ích vượt phí I/O và phức tạp pipeline.

### 15.2. Huấn luyện một mô hình gợi ý

Dataset nằm trong OSS, training nhiều epoch cần GPU và checkpoint. Đề xuất:

- Bắt đầu **PAI-DLC** nếu team muốn giảm quản trị cluster, có framework/hardware hỗ trợ.
- Chọn GPU theo **VRAM, precision, dataset và network**; thử single-node trước khi tăng multi-node.
- Nếu distributed training, kiểm tra gradient synchronization, interconnect, scaling efficiency và checkpoint khi node lỗi.
- Lưu checkpoint có version và metric loss/accuracy; không chỉ báo job succeeded.
- Chỉ dùng Spot nếu hệ thống có cơ chế tiếp tục training và chấp nhận hao hụt giữa các checkpoint.

### 15.3. Mô phỏng khoa học nhiều tiến trình MPI

Bài toán CFD hoặc mô phỏng phân tử có các rank giao tiếp liên tục. Đề xuất:

- Dùng **E-HPC** với scheduler Slurm/OpenPBS và cấu hình CPU/GPU, network, shared storage phù hợp.
- Benchmark cả **strong scaling** (cùng bài toán chia nhiều node) và **weak scaling** (mỗi node giữ lượng công việc tương đương).
- Xem độ trễ/giao tiếp giữa node, CPU/GPU placement và thuật toán collective operations.
- Không thay một cụm MPI bằng 100 worker queue độc lập nếu tiến trình cần đồng bộ chặt chẽ.
- Đặt checkpoint/timeout và sử dụng resource quota của scheduler để tránh job chiếm mọi GPU lâu ngày.

## 16. Bài thực hành: chọn GPU hay CPU cho batch ảnh

**Bối cảnh thực hành:** có 20.000 ảnh được lưu dưới một prefix OSS, cần tạo thumbnail và chạy một mô hình phân loại (nếu môi trường có GPU). Hạn chót 2 giờ. Mục tiêu là quyết định có cơ sở, **không phải bắt buộc phải mua GPU**.

### Phần A — Phân tích yêu cầu

1. Xác định kích cỡ input, phân phối độ phân giải, số ảnh lỗi, output size và yêu cầu chính xác.
2. Định nghĩa deadline, cách xử lý tệp lỗi, retention và chấp nhận rerun.
3. Tách giai đoạn decode/resize và inference; ước lượng tài nguyên CPU, RAM, VRAM, I/O.
4. Chọn region/zone của compute gần OSS và kiểm tra khả dụng/quota dự kiến.
5. Ghi rõ chủ sở hữu, cost center, budget và policy truy cập bucket.

### Phần B — Benchmark không phát sinh phí (thiết kế trên giấy)

Dữ liệu giả định:

| Chỉ số | CPU | GPU |
|---|---:|---:|
| Thời gian xử lý một ảnh (gồm I/O) | 2,0 s | 0,5 s |
| Giá 1 worker/giờ (giả định) | 0,50 USD | 3,00 USD |
| Thời gian startup mỗi pool | 3 phút | 12 phút |
| Tỷ lệ ảnh phải retry | 1% | 1% |

1. Tính thời gian xử lý 20.000 ảnh khi có 4 CPU workers so với 2 GPU workers.
2. Đánh giá deadline 2 giờ có đạt không (tính startup và retry).
3. Tính compute cost đơn giản theo thời gian bị tính phí; ghi rõ những phí chưa xét.
4. Nếu GPU vẫn có lợi, giải thích giai đoạn nào dùng GPU và cần VRAM bao nhiêu.
5. Thay đổi giả định I/O chậm gấp đôi để thấy lựa chọn có thể đảo chiều.

### Phần C — Thử trên sandbox khi được cấp quyền

1. Kiểm tra IAM role, network và dữ liệu demo không nhạy cảm; xem **ECS Price Calculator** và quota trước khi tạo nguồn lực.
2. Tạo một CPU worker trước, chạy tập mẫu 100–1.000 ảnh và lưu end-to-end benchmark.
3. Chỉ khi được cấp quyền và budget GPU, tạo 1 worker GPU hoặc ECI/PAI job phù hợp; kiểm tra driver và correctness.
4. Thu metric CPU/GPU/VRAM, startup, OSS read/write, job success và cost.
5. Tạo manifest/shard, chạy lại một shard chủ ý để chứng minh idempotency.
6. Mô phỏng lỗi worker bằng logic test ở sandbox; kiểm tra output không bị thiếu/trùng.
7. Tổng hợp số liệu và viết quyết định gồm **chọn loại compute, số lượng worker, cơ chế Spot, fallback và ngưỡng scale**.

**Không chạy lệnh tạo GPU thực tế trên production hoặc tài khoản chưa có budget.** Phần thiết kế và benchmark có thể hoàn thành chỉ với số liệu giả định.

### Phần D — Thu hồi và đối soát

- Đợi tất cả output được xác minh; không xóa input hoặc checkpoint đang được job khác dùng.
- Ngừng scheduler/queue consumer và scale worker về 0.
- Release ECS/ECI nodes hoặc tài nguyên tạm thuộc lab; kiểm tra disk, EIP, snapshot, log, image cache và phí.
- Giữ báo cáo benchmark và manifest theo retention; báo cáo những hạng mục còn tính phí.

**Tiêu chí đạt:** có bảng CPU/GPU theo cùng dữ liệu, tính được deadline/cost theo giả định, giải thích rõ lựa chọn, có sơ đồ pipeline, mô tả retry/checkpoint và kế hoạch dọn tài nguyên.

## 17. Câu hỏi tự đánh giá

1. Khi nào GPU xử lý batch tốt hơn CPU? Hãy nêu hai tình huống GPU không có lợi.
2. Vì sao benchmark chỉ đo kernel compute time có thể dẫn đến lựa chọn GPU sai?
3. VRAM của hai GPU 24 GiB có tự trở thành 48 GiB cho một model không?
4. Khác biệt giữa ECS GPU, ECI GPU, ACK GPU Job, PAI-DLC và E-HPC?
5. Vai trò của OSS trong batch pipeline và tại sao output cần lưu bền vững?
6. Vì sao một message/job có thể được xử lý hai lần dù queue đang hoạt động đúng?
7. Idempotency key và commit marker giúp tránh kết quả trùng ra sao?
8. GPU utilization 10% trong khi queue đầy có thể do những nguyên nhân nào?
9. Tại sao price/hour thấp nhất không nhất thiết dẫn đến cost/output thấp nhất?
10. Cần tính những chi phí ngoài GPU/CPU compute?
11. Spot ECS có thể bị thu hồi vì điều kiện nào? Cần thiết kế checkpoint như thế nào?
12. Nếu Spot GPU hết hàng vào gần deadline, có những fallback nào?
13. Vì sao Auto Scaling chỉ theo CPU utilization có thể sai đối với batch?
14. Khi một ACK Job Succeeded, vì sao vẫn cần verify object đầu ra?
15. Một bài toán MPI nhiều tiến trình có phù hợp với worker queue độc lập không?
16. Nếu thêm GPU nhưng training không nhanh hơn, cần kiểm tra gì?
17. Tại sao BatchCompute cũ không nên được chọn cho một triển khai mới năm 2026?
18. Những dữ liệu nào phải ghi trong báo cáo benchmark trước khi mua GPU production?

**Gợi ý:** (1) tính song song lớn và code hỗ trợ; workload I/O-bound/tuần tự thường không lợi; (2) bỏ qua staging/preprocessing/output; (3) không nếu không có cơ chế model sharding; (4) quyền kiểm soát node và scheduler/AI workflow khác nhau; (5) bền vững khi node bị thu hồi; (6) at-least-once delivery và timeout; (7) key ổn định và commit một lần; (8) data loader, network, startup, batch quá nhỏ; (9) throughput/overhead/retry quyết định makespan; (10) disk, OSS requests, network, logs, orchestration, retries; (11) bid/inventory, checkpoint trên OSS; (12) type/zone khác, Pay-as-you-go, CPU pool nếu phù hợp; (13) backlog/deadline mới là mục tiêu; (14) exit 0 chưa bảo đảm output đủ; (15) cần E-HPC và network liên tiến trình; (16) communication, I/O, CPU, data skew; (17) dịch vụ đã ngừng 15/05/2026; (18) data, accuracy, metrics, costs, quota, startup, version, failure rate.

## 18. Nguồn tham khảo chính thức

Các thông số, phiên bản driver, loại GPU, region hỗ trợ và giá có thể thay đổi. Phải xác nhận Console/đơn giá/khả dụng theo **đúng ngày triển khai** thay vì sao chép số liệu ví dụ.

- [ECS instance families](https://www.alibabacloud.com/help/en/ecs/user-guide/instance-families/): nhận diện compute, memory, storage, GPU, bare metal và SCC.
- [GPU ECS instance families](https://www.alibabacloud.com/help/en/ecs/user-guide/gpu-accelerated-compute-optimized-and-vgpu-accelerated-instance-families-1): GPU model, VRAM, vCPU/RAM, network và tương thích theo dòng.
- [GPU FAQ](https://www.alibabacloud.com/help/en/egs/support/gpu-faq): driver, CUDA và sự cố GPU.
- [Provisioning ECS instances](https://www.alibabacloud.com/help/en/ecs/user-guide/provisioning-methods-of-ecs-instances): Auto Provisioning, Auto Scaling và cách cấp instance hàng loạt.
- [Spot instances billing](https://www.alibabacloud.com/help/en/ecs/spot-instance) và [Spot instance creation](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-spot-instance): giá, bid, interruption và chế độ release/stop.
- [Batch Compute retirement announcement](https://www.alibabacloud.com/help/en/batchcompute/product-overview/batch-compute-discontinuation-and-migration-notice): mốc ngừng BatchCompute và hướng E-HPC Instant.
- [E-HPC job submission](https://www.alibabacloud.com/help/en/e-hpc/e-hpc-next/user-guide/submit-jobs-new): tạo và quản lý job với Slurm/OpenPBS.
- [E-HPC scheduler configuration](https://www.alibabacloud.com/help/en/e-hpc/e-hpc-1-0/user-guide/configure-scheduler-settings): scheduler, queue và cấp phát compute.
- [PAI-DLC overview](https://www.alibabacloud.com/help/en/pai/what-is-dlc) và [Create a training job](https://www.alibabacloud.com/help/en/pai/create-a-training-task): AI training single-/multi-node, quota và checkpoint.
- [ECI GPU instance](https://www.alibabacloud.com/help/en/eci/user-guide/create-an-instance-by-specifying-the-gpu-type): container GPU theo instance type.
- [ECI billing](https://www.alibabacloud.com/help/en/eci/product-overview/elastic-container-instances) và [Spot ECI pods](https://www.alibabacloud.com/help/en/eci/user-guide/create-a-preemptible-elastic-container-instance-2): chi phí và preemption cho job container.
- [ACK GPU sharing component](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/install-and-use-ack-ai-installer-and-the-gpu-inspection-tool): điều kiện GPU sharing/scheduling và giới hạn node.
- [Auto Scaling overview](https://www.alibabacloud.com/help/en/auto-scaling/product-overview/what-is-auto-scaling): scaling instance count, lifecycle và cảnh báo.
- [OSS synchronization](https://www.alibabacloud.com/help/en/oss/developer-reference/synchronize-oss-objects-to-your-computer): cách đồng bộ dữ liệu, quyền và công cụ ossutil.

**Kết luận:** bắt đầu từ **deadline, loại thuật toán và chi phí cho một output đúng**; chỉ dùng GPU khi benchmark end-to-end chứng minh lợi ích. ECS/ACK/ECI/PAI-DLC/E-HPC cung cấp các mức kiểm soát và điều phối khác nhau, nhưng mọi hệ thống batch bền vững đều cần **dữ liệu lưu ngoài worker, task có thể chạy lại, checkpoint, quan sát theo job và thu hồi compute khi hoàn thành**.
