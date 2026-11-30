# Hệ thống trên chip, bộ tăng tốc và vai trò của GPU

## 1. Từ bộ xử lý đơn lẻ tới hệ thống trên chip

Một máy tính hiện đại không chỉ có CPU. Để xử lý đồ họa, âm thanh, video, tín hiệu cảm biến, mạng và các phép toán song song, hệ thống còn cần nhiều khối chuyên dụng. Trên điện thoại, thiết bị nhúng, máy tính cá nhân và máy chủ, các khối này có thể được tích hợp hoặc kết nối thành một nền tảng xử lý dị thể.

**System-on-Chip (SoC)** là một mạch tích hợp kết hợp nhiều thành phần quan trọng của một hệ thống máy tính trên cùng một chip. Tùy sản phẩm, SoC có thể chứa:

- CPU cores để chạy hệ điều hành, điều khiển chương trình và xử lý tác vụ tổng quát.
- GPU để dựng hình và thực hiện nhiều phép toán song song.
- NPU hoặc AI accelerator để tăng tốc một số phép toán học máy.
- DSP để xử lý tín hiệu số như âm thanh, modem hoặc cảm biến.
- ISP để xử lý ảnh từ camera.
- Bộ mã hóa/giải mã video chuyên dụng.
- Memory controller, cache, bộ điều khiển I/O và các giao tiếp ngoại vi.
- Interconnect/Network-on-Chip (NoC) để các khối trao đổi dữ liệu.

Không phải SoC nào cũng có đủ mọi khối trên. Cấu hình phụ thuộc mục tiêu: điện thoại ưu tiên năng lượng và camera; thiết bị mạng ưu tiên packet processing; SoC máy chủ có thể ưu tiên số core, memory bandwidth và I/O.

**Bộ tăng tốc (accelerator)** là phần cứng được thiết kế để thực hiện một nhóm tác vụ hiệu quả hơn CPU tổng quát. GPU là bộ tăng tốc linh hoạt cho workload song song; NPU, DSP, ISP và video codec là các ví dụ về khối chuyên dụng hơn.

## 2. Cấu trúc tổng quát của một SoC

### 2.1. Các khối chức năng

Một SoC có thể được nhìn như một hệ thống gồm các khối xử lý, bộ nhớ và giao tiếp:

    +------------------------------------------------------+
    |                         SoC                          |
    |                                                      |
    |  +---------+   +---------+   +---------+              |
    |  | CPU     |   | GPU     |   | NPU     |              |
    |  | cores   |   | cores   |   | engine  |              |
    |  +----+----+   +----+----+   +----+----+              |
    |       |             |             |                  |
    |  +----+-------------+-------------+----+             |
    |  |       Interconnect / NoC             |             |
    |  +----+-------------+-------------+----+             |
    |       |             |             |                  |
    |  +----+----+   +----+----+   +----+----+              |
    |  | Memory  |   | ISP /   |   | Video   |              |
    |  | ctrl/cache| | DSP     |   | codec   |              |
    |  +---------+   +---------+   +---------+              |
    |                                                      |
    |  I/O controllers, security, power management, etc.  |
    +------------------------------------------------------+

Sơ đồ là mô hình khái niệm. Các SoC thực tế có thể dùng nhiều cụm CPU, nhiều GPU slice, nhiều cache, memory controller và interconnect topology khác nhau.

### 2.2. Interconnect và Network-on-Chip

Các khối trong SoC cần trao đổi lệnh, dữ liệu và tín hiệu điều khiển. Interconnect có thể dùng bus, crossbar, ring, mesh hoặc Network-on-Chip.

Interconnect ảnh hưởng:

- Băng thông giữa CPU, GPU, memory controller và accelerator.
- Độ trễ khi truy cập bộ nhớ hoặc thiết bị.
- Mức độ tranh chấp khi nhiều khối cùng truyền dữ liệu.
- Khả năng mở rộng khi tăng số core hoặc accelerator.
- Công suất tiêu thụ do truyền dữ liệu trên chip.

Khi nhiều khối cùng truy cập RAM, interconnect và memory controller có thể trở thành nút thắt dù từng khối xử lý vẫn còn năng lực tính toán.

### 2.3. Tích hợp và đóng gói không hoàn toàn giống nhau

SoC thường tích hợp các khối trên cùng một die hoặc trong một thiết kế chip thống nhất. Tuy nhiên, các hệ thống hiện đại còn dùng chiplet và advanced packaging để ghép nhiều die trong cùng package.

Một CPU/GPU package có thể gồm nhiều die xử lý, die I/O và bộ nhớ xếp chồng. Vì vậy, “trên cùng một package” không nhất thiết đồng nghĩa “trên cùng một silicon die”.

## 3. CPU, GPU và các accelerator khác nhau thế nào?

### 3.1. CPU: tối ưu cho điều khiển và tác vụ tổng quát

CPU thường có:

- Một số core tương đối ít hơn GPU.
- Pipeline phức tạp và khả năng xử lý nhánh mạnh.
- Cache nhiều cấp để giảm độ trễ truy cập dữ liệu.
- Cơ chế dự đoán nhánh, thực thi ngoài thứ tự và xử lý ngắt.
- Khả năng chạy hệ điều hành, ứng dụng và nhiều loại workload khác nhau.

CPU phù hợp với tác vụ có nhiều nhánh điều kiện, phụ thuộc dữ liệu, xử lý tuần tự hoặc yêu cầu latency thấp cho từng luồng.

### 3.2. GPU: tối ưu throughput song song

GPU thường có nhiều đơn vị thực thi được tổ chức thành các nhóm. Nó có thể thực hiện cùng một loại phép toán trên nhiều phần tử dữ liệu song song.

GPU phù hợp với workload có:

- Nhiều phần tử độc lập hoặc gần độc lập.
- Phép toán lặp trên mảng, ma trận, ảnh hoặc tensor.
- Khả năng tổ chức dữ liệu để truy cập bộ nhớ hiệu quả.
- Đủ công việc để bù chi phí gửi lệnh và truyền dữ liệu.

GPU thường tối ưu **throughput** tổng thể, tức số lượng phép toán hoặc phần tử xử lý trong một đơn vị thời gian. CPU thường chú trọng hơn tới latency của một luồng hoặc một tác vụ đơn lẻ, dù ranh giới này không tuyệt đối.

### 3.3. NPU, DSP, ISP và video codec

| Khối xử lý | Công việc điển hình | Đặc điểm |
|---|---|---|
| NPU/AI accelerator | Neural network inference/training ở một số hệ thống | Tối ưu phép toán tensor/matrix và định dạng số phù hợp |
| DSP | Lọc tín hiệu, âm thanh, modem, cảm biến | Xử lý tín hiệu với độ trễ và năng lượng có kiểm soát |
| ISP | Demosaic, denoise, white balance, image pipeline | Nhận và biến đổi dữ liệu camera |
| Video encoder/decoder | H.264, HEVC, AV1 hoặc codec được hỗ trợ | Xử lý video chuyên dụng, giảm tải CPU/GPU |
| GPU | Đồ họa, compute, tensor workloads | Linh hoạt cho nhiều workload song song |

Một accelerator chỉ tăng tốc các thao tác mà phần cứng và runtime hỗ trợ. Nếu ứng dụng cần một toán tử không được accelerator hỗ trợ, hệ thống có thể fallback sang CPU hoặc GPU, làm tăng chi phí truyền dữ liệu và đồng bộ.

### 3.4. Vì sao không dùng GPU cho mọi việc?

GPU có chi phí dispatch kernel, quản lý bộ nhớ và truyền dữ liệu. Một tác vụ nhỏ hoặc tuần tự có thể chạy nhanh hơn trên CPU vì không phải trả các chi phí đó.

GPU cũng không phù hợp nếu workload có nhiều nhánh phân kỳ, phụ thuộc tuần tự hoặc truy cập bộ nhớ ngẫu nhiên khó tối ưu. Chọn bộ xử lý cần dựa trên cấu trúc workload và đo lường thực tế.

## 4. GPU tích hợp và GPU rời

### 4.1. Integrated GPU (iGPU)

GPU tích hợp thường nằm trong cùng SoC hoặc package với CPU và sử dụng chung hệ thống RAM. Nó có thể chia sẻ memory controller, cache hoặc vùng bộ nhớ với CPU.

Ưu điểm:

- Tiết kiệm diện tích, điện năng và chi phí.
- Không cần bộ nhớ đồ họa riêng trong nhiều thiết kế.
- Trao đổi dữ liệu với CPU có thể thuận tiện nhờ shared memory architecture.
- Phù hợp laptop mỏng nhẹ, điện thoại và thiết bị nhúng.

Đánh đổi: GPU và CPU tranh cùng băng thông RAM; khi cả hai cùng tải nặng, hiệu năng có thể bị giới hạn bởi memory bandwidth và power budget chung.

### 4.2. Discrete GPU (dGPU)

GPU rời thường là thiết bị riêng có VRAM và bộ xử lý đồ họa riêng. CPU và GPU trao đổi dữ liệu qua PCIe hoặc một interconnect tốc độ cao khác.

Ưu điểm:

- Có thể có số lượng đơn vị tính toán lớn.
- VRAM chuyên dụng với băng thông cao.
- Power/thermal budget riêng hơn so với SoC tích hợp.
- Phù hợp đồ họa chuyên nghiệp, game, compute và AI workload lớn.

Đánh đổi: truyền dữ liệu qua bus có latency và overhead; ứng dụng cần quản lý bộ nhớ host/device, đồng bộ và dung lượng VRAM.

### 4.3. So sánh tổng quan

| Tiêu chí | GPU tích hợp | GPU rời |
|---|---|---|
| Vị trí | Tích hợp trong SoC/package | Thiết bị riêng hoặc die/package riêng |
| Bộ nhớ | Thường dùng RAM hệ thống | Thường có VRAM riêng |
| Băng thông | Chia sẻ với CPU và các khối khác | VRAM có thể có băng thông rất cao |
| Truyền dữ liệu CPU-GPU | Có thể dùng chung vùng RAM | Thường qua PCIe/interconnect |
| Điện năng | Thường dùng chung power budget | Có thể có power budget lớn hơn |
| Ứng dụng | Thiết bị di động, văn phòng, đồ họa phổ thông | Game, render, AI và compute nặng |

Các thiết kế mới có thể dùng unified memory, cache coherence hoặc interconnect riêng; vì vậy bảng trên là xu hướng phổ biến, không phải quy tắc tuyệt đối.

## 5. Cách GPU thực thi workload song song

### 5.1. Data parallelism

Một ví dụ đơn giản là cộng hai mảng:

\[
C[i] = A[i] + B[i]
\]

Mỗi phần tử đầu ra có thể được tính độc lập. CPU có thể chạy vòng lặp tuần tự hoặc vector hóa; GPU có thể phân phối hàng nghìn phần tử cho nhiều thread.

Workload có nhiều phần tử độc lập là ứng viên tốt cho GPU vì có thể giữ nhiều đơn vị thực thi bận cùng lúc.

### 5.2. SIMT và SIMD

- **SIMD (Single Instruction, Multiple Data):** một lệnh thao tác trên nhiều lane dữ liệu.
- **SIMT (Single Instruction, Multiple Threads):** mô hình lập trình trong đó nhiều thread logic thực thi cùng kernel; phần cứng nhóm và điều phối chúng theo cách riêng.

GPU thường tổ chức thread thành nhóm như warp hoặc wavefront. Tên gọi, kích thước nhóm và semantics khác nhau giữa kiến trúc và API.

SIMT giúp lập trình viên nghĩ theo từng thread xử lý một phần tử, trong khi phần cứng thực thi nhiều thread theo nhóm.

### 5.3. Warp/wavefront và branch divergence

Các thread trong một warp/wavefront thường được thực thi theo nhóm. Nếu các thread cùng đi một nhánh điều kiện, phần cứng có thể thực thi hiệu quả.

Nếu thread trong cùng nhóm rẽ sang các nhánh khác nhau, **branch divergence** có thể khiến các nhánh được thực thi lần lượt với mask khác nhau. Điều này làm giảm số lane hoạt động hữu ích trong một khoảng thời gian.

Ví dụ:

~~~c
if (thread_id % 2 == 0) {
    output[thread_id] = expensive_a(input[thread_id]);
} else {
    output[thread_id] = expensive_b(input[thread_id]);
}
~~~

Đoạn code minh họa hai nhánh khác nhau giữa các thread. Divergence không phải lúc nào cũng làm chương trình sai hoặc chậm nghiêm trọng; ảnh hưởng phụ thuộc kích thước nhóm, chi phí nhánh và cấu trúc workload.

### 5.4. Thread block, workgroup và grid

Trong các mô hình như CUDA, OpenCL hoặc API compute khác, workload thường được chia thành:

- **Thread/work-item:** đơn vị công việc logic nhỏ nhất.
- **Block/workgroup:** nhóm thread có thể phối hợp và dùng vùng nhớ chia sẻ theo mô hình API.
- **Grid/NDRange:** tập hợp các block/workgroup xử lý toàn bộ dữ liệu.

Block/workgroup là đơn vị lập lịch và phối hợp ở mức API; mapping chính xác lên compute unit phụ thuộc GPU và runtime.

### 5.5. Occupancy và latency hiding

GPU có thể chuyển giữa các nhóm warp/wavefront để che giấu độ trễ khi một nhóm chờ dữ liệu từ memory. **Occupancy** thường mô tả tỷ lệ số warp/wavefront đang hoạt động trên một compute unit so với mức tối đa phần cứng hỗ trợ.

Occupancy có thể bị giới hạn bởi:

- Số register mỗi thread.
- Kích thước shared/local memory mỗi block.
- Số thread mỗi block.
- Giới hạn phần cứng của compute unit.

Occupancy cao không tự động đồng nghĩa kernel nhanh nhất. Một kernel có register reuse tốt hoặc instruction-level parallelism cao có thể đạt hiệu năng tốt ở occupancy thấp hơn.

## 6. Kiến trúc tính toán bên trong GPU

### 6.1. Streaming multiprocessor và compute unit

Nhiều GPU tổ chức tài nguyên thành các cụm tính toán như Streaming Multiprocessor (SM) trên một số kiến trúc NVIDIA hoặc Compute Unit (CU) trong một số kiến trúc AMD.

Một cụm có thể chứa:

- ALU/vector execution lanes.
- Register file.
- Scheduler và dispatch unit.
- Shared memory hoặc local data store.
- Cache và đường truy cập tới memory hierarchy.
- Đơn vị xử lý đặc thù như tensor/matrix engine.

Tên gọi và cấu trúc cụ thể khác nhau theo nhà sản xuất, thế hệ GPU và dòng sản phẩm.

### 6.2. Tensor core và matrix engine

Một số GPU có đơn vị chuyên dụng cho phép toán ma trận/tensor, thường dùng trong AI và một số ứng dụng HPC. Chúng có thể xử lý phép nhân ma trận-tích lũy với throughput cao và hỗ trợ một số định dạng số như FP16, BF16, TF32 hoặc integer quantized.

Để tận dụng chúng, workload và thư viện phải dùng toán tử, shape và datatype được hỗ trợ. Một phép toán tổng quát không tự động chạy trên tensor engine.

### 6.3. Đồ họa và compute dùng chung phần cứng

GPU ban đầu nổi bật với graphics pipeline: vertex processing, rasterization, fragment/pixel shading và output. GPU hiện đại còn cung cấp compute shader hoặc general-purpose compute.

Graphics workload thường có pipeline và yêu cầu thời gian khung hình; compute workload có thể tối ưu throughput và xử lý tensor/mảng. Chúng dùng chung một số tài nguyên GPU nên compute job nặng có thể làm frame rate giảm nếu không có scheduling và budget phù hợp.

## 7. Memory hierarchy của GPU

### 7.1. Register

Register là bộ nhớ rất nhanh gắn với đơn vị thực thi. Mỗi thread có một lượng register logic; nếu kernel dùng quá nhiều register, số thread/warp có thể đồng thời resident giảm.

### 7.2. Shared/local memory

Một số GPU cho phép thread trong cùng block/workgroup dùng vùng nhớ on-chip có độ trễ thấp hơn global memory. Nó hữu ích để tái sử dụng dữ liệu, phối hợp và giảm truy cập DRAM.

Shared memory có dung lượng hạn chế và cần đồng bộ đúng. Tranh chấp bank hoặc cách truy cập không phù hợp có thể làm giảm hiệu năng.

### 7.3. Cache

GPU có thể có cache riêng cho từng compute unit và cache dùng chung ở cấp lớn hơn. Cache giảm truy cập VRAM/DRAM, nhưng hiệu quả phụ thuộc locality và pattern truy cập.

### 7.4. Global memory và VRAM

Global memory là vùng bộ nhớ lớn mà kernel có thể truy cập. Trên dGPU, vùng này thường nằm trong VRAM chuyên dụng như GDDR hoặc HBM. Trên iGPU, global memory có thể nằm trong RAM hệ thống.

Băng thông memory thường là yếu tố quan trọng với workload đọc/ghi nhiều dữ liệu so với số phép toán.

### 7.5. Coalesced memory access

Khi các thread trong một warp truy cập các địa chỉ liên tiếp hoặc gần nhau theo pattern phù hợp, phần cứng có thể gộp yêu cầu thành ít giao dịch memory hơn. Đây gọi là **coalesced access**.

Truy cập phân tán hoặc ngẫu nhiên có thể tạo nhiều memory transaction, làm giảm bandwidth hữu ích và tăng latency.

### 7.6. Tối ưu bằng tiling

Tiling chia dữ liệu thành các tile nhỏ để tải vào shared memory/cache, tái sử dụng nhiều lần rồi mới ghi kết quả. Cách này thường có ích cho matrix multiplication, convolution và một số phép biến đổi ảnh.

Tiling cần cân bằng kích thước tile, số register, shared memory, occupancy và khả năng coalescing. Tile lớn hơn không luôn nhanh hơn.

## 8. Kết nối CPU và GPU: dữ liệu đi đâu?

### 8.1. Mô hình host/device

Trong mô hình truyền thống với dGPU:

- CPU là host, điều phối ứng dụng.
- GPU là device, chạy kernel.
- Dữ liệu đầu vào có thể nằm trong RAM của host.
- Ứng dụng cấp phát hoặc ánh xạ vùng nhớ device.
- Dữ liệu được copy qua PCIe hoặc interconnect.
- CPU dispatch kernel và đồng bộ khi cần kết quả.

Luồng khái quát:

    Host RAM
       |
       | Copy input
       v
    GPU VRAM
       |
       | Launch kernel
       v
    GPU compute
       |
       | Copy output
       v
    Host RAM

Copy dữ liệu và đồng bộ có thể tốn thời gian đáng kể. Một kernel rất nhanh nhưng phải copy dữ liệu nhỏ qua lại nhiều lần có thể không đem lại speedup tổng thể.

### 8.2. PCIe và interconnect chuyên dụng

PCIe là giao tiếp phổ biến giữa CPU và GPU rời. Băng thông phụ thuộc generation, số lane và topology. Một số hệ thống dùng interconnect chuyên dụng hoặc coherent link để tăng băng thông, giảm latency hoặc hỗ trợ chia sẻ bộ nhớ tốt hơn.

Không nên so sánh băng thông lý thuyết của bus với bandwidth VRAM mà bỏ qua chiều truyền, overhead, topology, DMA và mức độ sử dụng thực tế.

### 8.3. DMA

Direct Memory Access (DMA) cho phép thiết bị truyền dữ liệu giữa thiết bị và RAM mà CPU không phải copy từng byte. CPU vẫn thiết lập descriptor, mapping và điều phối quá trình.

DMA giúp giảm tải CPU nhưng cần quản lý quyền truy cập, cache coherency và IOMMU đúng cách. Buffer có thể cần pin hoặc map theo yêu cầu của driver/runtime.

### 8.4. Unified memory và shared memory architecture

Một số nền tảng cho phép CPU và GPU dùng chung không gian địa chỉ hoặc cơ chế quản lý bộ nhớ thống nhất. Điều này có thể giảm thao tác copy tường minh và đơn giản hóa lập trình.

Tuy nhiên, **shared virtual address** không nhất thiết có nghĩa dữ liệu luôn nằm ở một vị trí vật lý và cả CPU/GPU truy cập cùng lúc với cùng chi phí. Runtime có thể migration page, map vùng nhớ hoặc đồng bộ quyền truy cập. Cần hiểu semantics của nền tảng.

### 8.5. Cache coherence

Khi CPU và GPU cùng truy cập dữ liệu, hệ thống phải bảo đảm quan hệ nhất quán giữa các bản cache theo mô hình memory consistency của nền tảng.

Một số hệ thống cung cấp cache coherence phần cứng giữa CPU và accelerator; hệ thống khác yêu cầu flush/invalidate hoặc đồng bộ qua API. Không được giả định mọi thiết bị GPU đều coherent với CPU.

## 9. Lập trình dị thể

### 9.1. Chọn nơi chạy từng phần công việc

Một ứng dụng dị thể có thể chia công việc:

- CPU xử lý điều khiển, I/O, nhánh phức tạp và orchestration.
- GPU xử lý vector, matrix, ảnh và workload song song.
- NPU xử lý inference hoặc toán tử AI được hỗ trợ.
- DSP xử lý audio, modem hoặc sensor pipeline.
- ISP xử lý luồng ảnh camera.
- Video codec xử lý encode/decode.

Mục tiêu là đưa từng phần công việc tới bộ xử lý phù hợp, đồng thời giảm chi phí chuyển dữ liệu và đồng bộ.

### 9.2. Các mô hình lập trình

| Nền tảng/API | Mục tiêu điển hình |
|---|---|
| CUDA | Lập trình compute trên GPU NVIDIA |
| OpenCL | Mô hình compute dị thể trên nhiều loại thiết bị |
| Vulkan compute | Compute workload trong hệ sinh thái Vulkan |
| DirectCompute/DirectML | Compute và AI trên nền tảng Windows |
| Metal | Graphics và compute trên nền tảng Apple |
| SYCL | Mô hình C++ dị thể qua nhiều backend |
| Framework AI | Trừu tượng hóa tensor, graph và backend accelerator |

API và runtime quyết định cách cấp phát bộ nhớ, biên dịch kernel, dispatch, đồng bộ và xử lý lỗi. Khả năng hỗ trợ khác nhau theo thiết bị và phiên bản driver.

### 9.3. Ví dụ kernel CUDA đơn giản

Ví dụ dưới đây dùng CUDA C++ để cộng hai mảng. Mỗi thread tính một phần tử:

~~~cpp
__global__ void add_vectors(const float* a,
                            const float* b,
                            float* c,
                            int n) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;

    if (i < n) {
        c[i] = a[i] + b[i];
    }
}
~~~

Kernel dùng chỉ số block và thread để xác định phần tử cần xử lý. Điều kiện `i < n` bảo vệ phần tử cuối khi số phần tử không chia hết cho kích thước block.

Phần host cần cấp phát buffer, chuyển dữ liệu, launch kernel và đồng bộ/đọc kết quả. Đoạn kernel không phải chương trình hoàn chỉnh và chỉ chạy trong môi trường có CUDA compiler, runtime và GPU tương thích.

### 9.4. Đồng bộ và race condition

Các thread GPU có thể chạy đồng thời. Nếu nhiều thread ghi cùng một địa chỉ mà không có cơ chế phối hợp, kết quả có thể không xác định theo ý định chương trình.

Các cơ chế thường gặp:

- Barrier trong phạm vi block/workgroup.
- Atomic operation.
- Event và stream synchronization.
- Fence hoặc memory barrier theo API.
- Kernel boundary để tạo thứ tự giữa các pha công việc.

Barrier trong một block không tự đồng bộ tất cả block trong grid. Nếu cần đồng bộ toàn grid, phải dùng cơ chế được API hỗ trợ hoặc chia workload thành nhiều kernel/phase.

## 10. Khi nào GPU thực sự nhanh hơn CPU?

### 10.1. Workload có đủ song song

GPU phù hợp khi có nhiều phép toán độc lập và đủ lượng công việc để lấp đầy các compute unit. Nếu chỉ có vài phần tử, chi phí dispatch có thể lớn hơn lợi ích tính toán.

### 10.2. Arithmetic intensity

**Arithmetic intensity** là tỷ lệ số phép toán tính toán trên lượng dữ liệu truyền qua memory, thường được biểu diễn bằng FLOP/byte.

- Arithmetic intensity thấp: workload có thể bị giới hạn bởi memory bandwidth.
- Arithmetic intensity cao: workload có thể bị giới hạn bởi năng lực tính toán.
- Cả hai trường hợp đều có thể bị giới hạn bởi dispatch, synchronization hoặc transfer overhead.

Mô hình Roofline dùng arithmetic intensity cùng peak compute throughput và memory bandwidth để ước lượng giới hạn hiệu năng lý thuyết. Đây là công cụ phân tích, không phải dự báo chính xác nếu chưa đo workload thực tế.

### 10.3. Amdahl's Law

Nếu chỉ một phần chương trình có thể chạy song song, phần tuần tự sẽ giới hạn speedup tổng thể. Nếu tỷ lệ tuần tự là \(s\) và phần song song được tăng tốc lý tưởng \(N\) lần:

\[
Speedup = \frac{1}{s + \frac{1-s}{N}}
\]

Ngay cả khi GPU xử lý phần song song rất nhanh, phần chuẩn bị dữ liệu, truyền dữ liệu, điều phối và xử lý kết quả trên CPU vẫn có thể chiếm phần lớn thời gian.

### 10.4. Tổng thời gian cần đo

Thời gian một workload GPU nên được xem như tổng các thành phần:

\[
T_{total} = T_{prepare} + T_{transfer} + T_{dispatch} + T_{kernel} + T_{sync} + T_{result}
\]

Một benchmark chỉ đo thời gian kernel có thể gây hiểu nhầm nếu ứng dụng thật phải cấp phát, copy và đồng bộ mỗi lần chạy.

## 11. Các nút thắt hiệu năng thường gặp

### 11.1. Memory-bound kernel

Nếu kernel chờ dữ liệu từ memory, tăng số phép toán không giúp nhiều. Có thể cải thiện bằng:

- Tăng data reuse.
- Coalesced access.
- Tiling và cache locality.
- Giảm dữ liệu trung gian.
- Dùng datatype phù hợp nếu chất lượng kết quả cho phép.

### 11.2. Compute-bound kernel

Nếu kernel đã sử dụng compute unit hiệu quả, có thể cần tối ưu instruction count, vectorization, tensor/matrix engine hoặc precision. Nhưng tăng độ phức tạp kernel có thể làm register pressure tăng và occupancy giảm.

### 11.3. Transfer-bound workload

Nếu copy host/device chiếm phần lớn thời gian:

- Giữ dữ liệu trên GPU qua nhiều kernel.
- Gộp nhiều thao tác nhỏ thành batch.
- Giảm số lần round-trip.
- Dùng asynchronous transfer và overlap compute/copy nếu phần cứng/API hỗ trợ.
- Chỉ truyền phần dữ liệu cần thiết.

### 11.4. Launch-bound workload

Kernel rất nhỏ có thể tốn ít thời gian tính hơn thời gian launch. Có thể gộp thao tác, dùng graph/batching hoặc xử lý trên CPU nếu workload nhỏ.

### 11.5. Occupancy và register pressure

Kernel dùng quá nhiều register hoặc shared memory có thể giảm số block resident trên mỗi compute unit. Tuy nhiên, ép giảm register bằng cách spill ra local memory có thể còn chậm hơn. Cần đo và dùng profiler.

### 11.6. Thermal và power limit

GPU/SoC có power budget và giới hạn nhiệt. Khi tải kéo dài, thiết bị có thể giảm xung (thermal throttling/power throttling). Benchmark ngắn có thể cho kết quả cao hơn workload chạy liên tục.

Cần đo nhiệt độ, clock, power và hiệu năng ổn định theo thời gian, đặc biệt trên điện thoại và thiết bị nhúng.

## 12. GPU trong đồ họa, AI và tính toán khoa học

### 12.1. Đồ họa thời gian thực

GPU xử lý nhiều vertex, fragment/pixel và texture operation để tạo khung hình. Frame time quyết định độ mượt. Nếu một frame vượt ngân sách thời gian, frame rate giảm hoặc xuất hiện stutter.

CPU thường chuẩn bị scene, command buffer và logic game; GPU thực thi graphics pipeline. Cả hai phía đều có thể là bottleneck.

### 12.2. AI inference và training

AI workload thường dùng matrix multiplication, convolution, attention và tensor operations. GPU có thể tăng tốc các phép toán này nhờ số lượng compute unit lớn và matrix engine.

NPU có thể hiệu quả năng lượng hơn cho một tập toán tử inference cố định, đặc biệt trong thiết bị di động. Tuy nhiên, framework, model operator coverage, precision và memory capacity quyết định accelerator nào phù hợp.

### 12.3. Scientific computing

Mô phỏng vật lý, xử lý ảnh, linear algebra, molecular dynamics và một số workload HPC có thể khai thác data parallelism. Các workload này thường quan tâm tới numerical precision, reproducibility, memory bandwidth và communication giữa nhiều GPU.

Không phải mọi thuật toán khoa học đều dễ song song hóa. Dependency giữa các bước, reduction, communication và precision có thể giới hạn speedup.

### 12.4. Video và xử lý tín hiệu

Video encoder/decoder chuyên dụng có thể xử lý luồng video với năng lượng thấp hơn chạy toàn bộ bằng CPU/GPU. DSP và ISP có thể xử lý tín hiệu camera/audio theo pipeline chuyên biệt.

Một ứng dụng realtime có thể kết hợp camera → ISP → NPU/GPU → video encoder, trong đó mỗi bước có buffer, format và synchronization riêng.

## 13. Bộ nhớ, dữ liệu và độ chính xác số

### 13.1. Precision và throughput

Accelerator có thể hỗ trợ nhiều định dạng số: FP32, FP16, BF16, INT8 hoặc định dạng chuyên biệt. Định dạng nhỏ hơn thường giảm memory traffic và có thể tăng throughput, nhưng làm thay đổi độ chính xác và miền giá trị.

Việc giảm precision cần đánh giá chất lượng đầu ra, overflow/underflow, rounding và tính ổn định số học.

### 13.2. Quantization

Quantization ánh xạ giá trị thực sang biểu diễn số nguyên hoặc định dạng có độ rộng thấp hơn. Trong AI inference, INT8 hoặc định dạng thấp hơn có thể giảm memory và tăng throughput nếu model/runtime hỗ trợ.

Cần xác định scale, zero point, calibration và cách xử lý outlier. Quantization không chỉ là ép kiểu float sang integer.

### 13.3. Dung lượng bộ nhớ và working set

GPU có thể có throughput rất cao nhưng VRAM không đủ chứa model, texture hoặc working set. Khi phải chia batch nhỏ, chuyển dữ liệu liên tục hoặc dùng memory paging, hiệu năng có thể giảm.

Capacity planning cần tính cả:

- Model/texture/input/output.
- Intermediate activation và temporary buffer.
- Workspace của library.
- Runtime/driver allocation.
- Fragmentation và headroom.

## 14. Power management và hiệu quả năng lượng của SoC

### 14.1. DVFS

Dynamic Voltage and Frequency Scaling (DVFS) thay đổi điện áp và tần số theo tải, nhiệt độ và chính sách năng lượng. Khi workload tăng, SoC có thể tăng xung nếu còn headroom; khi quá nóng hoặc vượt power budget, nó giảm xung.

### 14.2. Power domain và clock gating

SoC có thể chia thành các power domain. Khối không hoạt động có thể giảm xung, clock gate hoặc power gate để tiết kiệm năng lượng.

Việc đánh thức accelerator có thể có latency và energy overhead. Với tác vụ rất nhỏ, chạy trên CPU có thể tiết kiệm năng lượng hơn gọi accelerator chuyên dụng.

### 14.3. Performance per watt

Đối với thiết bị di động, hiệu năng không chỉ đo bằng FLOPS hoặc frame rate. Cần xét performance per watt, năng lượng trên mỗi tác vụ, nhiệt độ bề mặt và hiệu năng duy trì sau thời gian dài.

Một accelerator có peak throughput cao nhưng tiêu thụ nhiều năng lượng hoặc nhanh chạm thermal limit chưa chắc là lựa chọn tốt cho workload liên tục.

## 15. Bảo mật và cách ly giữa CPU, GPU và accelerator

### 15.1. DMA và IOMMU

Thiết bị GPU hoặc accelerator có thể truy cập RAM qua DMA. IOMMU giới hạn vùng địa chỉ mà thiết bị được phép truy cập và giúp cô lập thiết bị khỏi vùng nhớ không được cấp quyền.

Driver và hypervisor cần cấu hình mapping đúng. Lỗi DMA mapping hoặc quyền thiết bị quá rộng có thể tạo rủi ro truy cập bộ nhớ ngoài phạm vi dự kiến.

### 15.2. Context và memory isolation

GPU runtime quản lý context, command queue và bộ nhớ của từng process. Driver/hardware cần bảo đảm một context không đọc hoặc ghi vùng nhớ của process khác ngoài các cơ chế chia sẻ được cho phép.

Trong môi trường multi-tenant hoặc GPU virtualization, cần kiểm tra cơ chế reset, memory clearing, partitioning và giới hạn tài nguyên.

### 15.3. Side-channel và dữ liệu nhạy cảm

GPU chia sẻ cache, memory controller và execution resources có thể tạo rủi ro side-channel trong một số threat model. Accelerator xử lý dữ liệu nhạy cảm cần chính sách về tenant isolation, driver update, firmware và xóa bộ nhớ khi context kết thúc.

## 16. Quy trình chọn accelerator cho một workload

Khi quyết định dùng CPU, GPU, NPU hay DSP:

1. Xác định phần công việc chiếm nhiều thời gian nhất.
2. Phân tích mức độ song song và dependency giữa các phần tử.
3. Xác định datatype, precision và toán tử cần dùng.
4. Ước lượng working set, memory capacity và bandwidth.
5. Tính chi phí truyền dữ liệu và dispatch.
6. Kiểm tra runtime, driver, API và operator support.
7. Đo baseline trên CPU.
8. Đo end-to-end trên accelerator, gồm transfer và synchronization.
9. Đo power, nhiệt độ và hiệu năng duy trì.
10. Kiểm tra tính đúng đắn và sai số đầu ra.
11. Kiểm thử khi nhiều workload cùng chia sẻ accelerator.
12. Chọn giải pháp theo latency, throughput, energy, cost và khả năng bảo trì.

Không nên chọn accelerator chỉ dựa trên peak FLOPS. Workload thực tế có thể bị giới hạn bởi memory, transfer, synchronization, precision hoặc thermal budget.

## 17. Tình huống thực tế: xử lý ảnh camera trên SoC

Một điện thoại chụp ảnh có thể dùng pipeline:

1. Sensor camera thu nhận dữ liệu ảnh thô.
2. ISP thực hiện demosaic, denoise, white balance và một số bước image processing.
3. CPU điều phối camera session, buffer và logic ứng dụng.
4. NPU hoặc GPU chạy một số tác vụ nhận diện/cải thiện ảnh nếu model phù hợp.
5. GPU hiển thị preview hoặc composition.
6. Video/image encoder hoặc CPU thực hiện bước encode/lưu file theo định dạng.

Nếu preview bị giật, nguyên nhân có thể là ISP throughput, memory bandwidth, buffer queue, CPU scheduling, GPU rendering hoặc thermal throttling. Cần đo từng stage và timestamp buffer thay vì chỉ tăng xung GPU.

## 18. Những nhầm lẫn thường gặp

**“SoC chỉ là CPU và RAM trên một chip.”** Không. SoC có thể tích hợp CPU, GPU, NPU, DSP, ISP, memory controller, I/O và interconnect.

**“GPU luôn nhanh hơn CPU.”** Không. GPU cần đủ song song và có thể chịu chi phí dispatch, transfer và synchronization.

**“Nhiều GPU core hơn luôn tăng tốc tuyến tính.”** Không. Memory bandwidth, branch divergence, occupancy, synchronization và phần tuần tự giới hạn speedup.

**“iGPU không có bộ nhớ riêng nên không dùng được cho compute.”** Không. iGPU có thể dùng RAM hệ thống và thực hiện compute; giới hạn thường nằm ở bandwidth và power budget chung.

**“Unified memory nghĩa CPU/GPU luôn truy cập cùng dữ liệu miễn phí.”** Không. Có thể vẫn có page migration, cache synchronization và chi phí truy cập khác nhau.

**“Kernel chạy nhanh là ứng dụng nhanh.”** Không. Transfer, dispatch, preparation và synchronization có thể chiếm phần lớn thời gian.

**“Occupancy càng cao càng tốt.”** Không. Occupancy là một yếu tố; register reuse, instruction-level parallelism và memory behavior cũng quan trọng.

**“NPU thay thế được GPU.”** Không. NPU thường tối ưu một tập toán tử AI; GPU linh hoạt hơn cho nhiều dạng compute và graphics.

**“Thêm accelerator không làm tăng tiêu thụ năng lượng.”** Không. Mỗi khối có power/thermal budget và chi phí đánh thức, truyền dữ liệu.

**“SoC tích hợp có nghĩa không còn tranh chấp tài nguyên.”** Không. CPU, GPU, NPU và các khối khác vẫn có thể tranh memory bandwidth, interconnect và năng lượng.

## 19. Nguyên tắc thiết kế hệ thống dị thể

Khi xây dựng phần mềm trên SoC hoặc hệ thống có GPU:

- Chia workload theo cấu trúc tính toán và đặc tính latency/throughput.
- Giữ dữ liệu gần accelerator cần sử dụng nếu có thể.
- Tối ưu data layout, coalescing và data reuse.
- Hạn chế round-trip CPU-GPU.
- Đồng bộ đúng giữa producer và consumer.
- Chọn precision theo yêu cầu chất lượng.
- Theo dõi occupancy, bandwidth, utilization và queue.
- Đo end-to-end latency và energy thay vì chỉ kernel time.
- Kiểm tra thermal throttling trong workload dài.
- Thiết kế fallback khi accelerator hoặc driver không hỗ trợ.
- Bảo vệ DMA, context và bộ nhớ giữa các process/tenant.
- Đánh giá performance per watt và chi phí triển khai.

## 20. Kết nối với nền tảng hệ thống máy tính

SoC và accelerator nối nhiều chủ đề kiến trúc máy tính:

- **CPU và ISA:** CPU điều phối, chạy logic tổng quát và dispatch công việc cho accelerator.
- **Biểu diễn dữ liệu:** precision, integer format, floating point và quantization quyết định cách dữ liệu được xử lý.
- **Bộ nhớ:** cache, register, shared memory, VRAM, unified memory và NUMA ảnh hưởng latency/bandwidth.
- **I/O và mạng:** PCIe, DMA, interconnect và device driver chuyển dữ liệu giữa các khối.
- **Hệ điều hành:** scheduler, memory manager, driver và runtime quản lý context và tài nguyên thiết bị.
- **Đồng thời:** thread, warp, workgroup, atomic và barrier điều phối xử lý song song.
- **Hiệu năng:** arithmetic intensity, Roofline, Amdahl, occupancy và tail latency giúp tìm giới hạn thực tế.
- **Bảo mật:** IOMMU, DMA isolation, context separation và side-channel bảo vệ dữ liệu.
- **Độ tin cậy:** power management, thermal limit, reset và fallback ảnh hưởng khả năng vận hành lâu dài.

Khi đánh giá một SoC hoặc GPU, hãy lần theo cả đường đi của lệnh và dữ liệu: khối nào thực hiện phép toán, dữ liệu nằm ở bộ nhớ nào, di chuyển qua interconnect nào, cần đồng bộ ra sao và giới hạn công suất/nhiệt nằm ở đâu. Cách nhìn toàn hệ thống giúp chọn đúng accelerator và tránh tối ưu một khối trong khi nút thắt nằm ở phần còn lại.

