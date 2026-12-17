# Ghi nhận phần cứng, thư viện, thời gian và tài nguyên thực thi

Một kết quả học máy không chỉ phụ thuộc vào dữ liệu, thuật toán và siêu tham số. Cùng một mã nguồn có thể chạy trên CPU hoặc GPU khác nhau, dùng phiên bản thư viện khác nhau, số luồng khác nhau và điều kiện tải hệ thống khác nhau. Những khác biệt này có thể làm thay đổi kết quả số, thời gian huấn luyện, độ trễ suy luận và mức tiêu thụ tài nguyên.

Để một thực nghiệm có thể được kiểm tra và tái lập, cần ghi lại môi trường thực thi một cách có cấu trúc: phần cứng, hệ điều hành, phiên bản runtime và thư viện, cấu hình thực nghiệm, thời gian, bộ nhớ và các tài nguyên liên quan. Một con số như “huấn luyện mất 12 phút” chưa đủ nếu không biết mô hình chạy trên phần cứng nào, đo từ thời điểm nào, có tính thời gian tải dữ liệu hay không và có bao nhiêu tiến trình cùng chia sẻ máy.

Bài học thuộc chương **Tái lập thực nghiệm** của module **AI_MACHINE_LEARNING**. Module hướng dẫn chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Ghi nhận môi trường và tài nguyên giúp so sánh thực nghiệm công bằng, giải thích chênh lệch kết quả và xác định chi phí vận hành khi chuyển mô hình sang môi trường thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao phần cứng và phiên bản thư viện là một phần của hồ sơ thực nghiệm.
2. Ghi nhận CPU, RAM, GPU, VRAM, hệ điều hành, driver và runtime.
3. Phân biệt phiên bản Python, package, CUDA runtime, CUDA driver và cuDNN.
4. Tạo manifest môi trường có thể lưu cùng kết quả thực nghiệm.
5. Ghi nhận commit mã nguồn, cấu hình, dữ liệu và seed để truy nguyên một lần chạy.
6. Phân biệt wall-clock time, CPU time và thời gian kernel trên GPU.
7. Đo thời gian đúng khi tác vụ GPU được thực thi bất đồng bộ.
8. Thiết kế benchmark có warm-up, lặp lại và điều kiện so sánh nhất quán.
9. Theo dõi RAM, VRAM, CPU/GPU utilization, I/O và tài nguyên theo tiến trình.
10. Báo cáo chi phí theo số mẫu, batch, epoch hoặc đơn vị công việc.
11. Nhận biết ảnh hưởng của đa luồng, tải hệ thống, thermal throttling và nondeterminism.
12. Xây dựng báo cáo thực nghiệm đủ thông tin để người khác kiểm tra và tái lập.

## 2. Vì sao phải ghi nhận môi trường thực thi?

Giả sử hai nhóm huấn luyện cùng một Random Forest và báo cáo F1 gần như bằng nhau. Nhóm A mất 4 phút trên máy 32 lõi, nhóm B mất 18 phút trên máy 4 lõi. Nếu chỉ so sánh metric, ta bỏ qua chi phí tính toán và điều kiện thực thi.

Một trường hợp khác: mô hình deep learning chạy nhanh trên GPU thế hệ mới nhưng chậm hơn trên GPU cũ do khác kiến trúc, băng thông bộ nhớ hoặc thư viện kernel. Nếu báo cáo không ghi GPU và driver, người đọc khó giải thích khác biệt.

Thông tin môi trường giúp trả lời:

- Thực nghiệm chạy trên thiết bị và hệ điều hành nào?
- Phiên bản phần mềm nào đã tạo ra kết quả?
- Có bao nhiêu CPU core, GPU và bộ nhớ khả dụng?
- Thời gian được đo cho toàn pipeline hay riêng bước huấn luyện?
- Mức dùng RAM/VRAM cao nhất là bao nhiêu?
- Máy có bị chia sẻ tài nguyên hoặc giới hạn bởi container không?
- Có thể tái tạo cùng cấu hình ở một lần chạy khác không?

## 3. Một manifest thực nghiệm gồm những gì?

Manifest là bản ghi có cấu trúc về một lần chạy. Có thể chia thành các nhóm:

| Nhóm | Trường nên ghi |
| --- | --- |
| Định danh | run ID, thời điểm bắt đầu/kết thúc, người hoặc hệ thống khởi chạy |
| Mã nguồn | repository, commit hash, trạng thái working tree, entry point |
| Dữ liệu | dataset version/fingerprint, số mẫu, số feature, cách chia tập |
| Cấu hình | model, hyperparameter, seed, batch size, số epoch |
| Phần cứng | CPU, core, RAM, GPU, VRAM, kiến trúc thiết bị |
| Phần mềm | OS, kernel, Python, package, driver, CUDA, cuDNN |
| Thời gian | wall time, CPU time, thời gian tải dữ liệu, huấn luyện, đánh giá |
| Tài nguyên | peak RAM/VRAM, CPU/GPU utilization, I/O, năng lượng nếu đo |
| Kết quả | metric, artifact path, log, trạng thái hoàn thành hoặc lỗi |

Không phải mọi thực nghiệm đều cần mọi trường. Tuy nhiên, các trường ảnh hưởng đến hiệu năng hoặc tính toán phải được ghi nhất quán để có thể so sánh.

## 4. Ghi nhận CPU

Các thông tin CPU hữu ích:

- Nhà sản xuất và model CPU.
- Số socket, số physical core và số logical processor.
- Tần số cơ bản và tần số hoạt động nếu có thể đo.
- Kiến trúc lệnh, chẳng hạn x86-64 hoặc ARM64.
- CPU affinity hoặc giới hạn core của container/job scheduler.
- Cấu hình thread pool của thư viện tính toán.

Hàm os.cpu_count() thường trả số logical CPU mà Python nhìn thấy, không nhất thiết là số core thực tế được cấp cho tiến trình. Trong môi trường container, cần ghi cả giới hạn CPU của cgroup hoặc scheduler nếu có.

Tốc độ CPU thay đổi theo tải, chế độ tiết kiệm điện, nhiệt độ và turbo boost. Vì vậy, tên CPU và số core chưa đủ để mô tả toàn bộ điều kiện benchmark; nên ghi thêm điều kiện tải và giới hạn tài nguyên.

## 5. Ghi nhận RAM và bộ nhớ hệ thống

Nên phân biệt:

- **Physical RAM:** tổng dung lượng RAM vật lý của máy.
- **Available memory:** lượng bộ nhớ hệ thống có thể cấp mà không phải swap đáng kể.
- **Process RSS:** lượng RAM vật lý hiện đang được tiến trình chiếm giữ theo cách đo của hệ điều hành.
- **Virtual memory:** không gian địa chỉ ảo, không đồng nghĩa RAM thực tế.
- **Container memory limit:** giới hạn RAM mà container hoặc job được phép dùng.

Trong thực nghiệm, peak RAM có thể quan trọng hơn RAM tại thời điểm kết thúc. Một tiến trình có thể tăng bộ nhớ rất nhanh trong bước tạo ma trận hoặc nạp batch rồi giải phóng trước khi chụp snapshot cuối.

Nếu chỉ ghi tổng RAM của máy, người đọc không biết tiến trình thực nghiệm thực sự được phép dùng bao nhiêu. Hãy ghi cả giới hạn container/job và peak memory của tiến trình nếu có.

## 6. Ghi nhận GPU và accelerator

Với GPU hoặc accelerator, nên ghi:

- Tên model và số lượng thiết bị.
- Dung lượng VRAM.
- Compute capability hoặc kiến trúc thiết bị nếu có.
- Driver version.
- Runtime version như CUDA hoặc ROCm.
- Thư viện kernel liên quan như cuDNN.
- Thiết bị thực tế được chọn cho tiến trình.
- Chế độ chia sẻ GPU, MIG hoặc giới hạn thiết bị nếu có.

Không ghi đơn giản “máy có GPU NVIDIA” nếu mô hình thực tế chạy trên CPU. Cần ghi device mà framework sử dụng trong lần chạy.

Driver và runtime không phải cùng một thành phần. CUDA driver do hệ thống cung cấp, còn CUDA runtime có thể được đóng gói hoặc phụ thuộc vào phiên bản framework. Một package có thể cài thành công nhưng không sử dụng được GPU nếu driver hoặc runtime không tương thích.

## 7. Hệ điều hành, kernel và môi trường chạy

Thông tin hệ thống nên có:

- Tên hệ điều hành và phiên bản.
- Kernel version, đặc biệt với Linux.
- Kiến trúc hệ thống.
- Loại môi trường: máy vật lý, máy ảo, container hay job trên cluster.
- Container image và digest nếu dùng container.
- Giới hạn CPU, RAM, GPU và storage do môi trường cấp.
- Biến môi trường có ảnh hưởng đến tính toán.

Container giúp đóng gói user-space dependencies, nhưng không đóng gói toàn bộ phần cứng hoặc kernel host. Khi chạy GPU trong container, driver trên host và cấu hình GPU passthrough vẫn có thể ảnh hưởng đến thực nghiệm.

## 8. Phiên bản Python và thư viện

Các package thường cần ghi gồm:

- Python interpreter.
- NumPy, SciPy và pandas.
- scikit-learn và imbalanced-learn nếu dùng.
- PyTorch hoặc TensorFlow.
- Thư viện xử lý ảnh, NLP hoặc dữ liệu chuyên biệt.
- Công cụ tăng tốc như JAX, CuPy hoặc các package liên quan.

Phiên bản package có thể làm thay đổi API, thuật toán mặc định, thứ tự xử lý, kernel hoặc cách tính metric. Vì vậy, chỉ ghi tên thư viện là chưa đủ; cần ghi phiên bản chính xác.

Nên lưu lockfile hoặc danh sách dependency đã giải quyết, ví dụ uv.lock, poetry.lock, conda-lock hoặc environment export tương ứng. Lệnh pip freeze hữu ích để chụp trạng thái package đang cài, nhưng không thay thế hoàn toàn lockfile có metadata về nền tảng và nguồn package.

## 9. Driver, CUDA runtime và thư viện tính toán

Trong môi trường GPU, hãy ghi riêng:

| Thành phần | Vai trò |
| --- | --- |
| GPU driver | Giao tiếp giữa hệ điều hành và thiết bị |
| CUDA runtime | Các thành phần runtime mà chương trình CUDA sử dụng |
| cuDNN | Thư viện primitive cho deep learning trên NVIDIA GPU |
| Framework | PyTorch, TensorFlow hoặc framework khác |
| BLAS/LAPACK | Thư viện đại số tuyến tính có thể ảnh hưởng hiệu năng CPU |
| OpenMP/MKL/OpenBLAS | Runtime và backend đa luồng cho phép tính CPU |

Hai môi trường cùng cài PyTorch có thể dùng CUDA runtime, cuDNN hoặc backend CPU khác nhau. Những khác biệt này có thể làm thay đổi tốc độ và đôi khi cả kết quả số do thứ tự phép tính khác nhau.

Không suy ra CUDA runtime chỉ từ phiên bản driver hoặc chỉ từ tên GPU. Ghi giá trị do framework và công cụ hệ thống báo cáo, đồng thời lưu output chẩn đoán khi có sự cố tương thích.

## 10. Chụp manifest môi trường bằng Python

Đoạn mã sau ghi nhận thông tin cơ bản về Python, OS, CPU, RAM và các package quan trọng. psutil là package tùy chọn; nếu không có, phần thông tin hệ thống nâng cao sẽ được bỏ qua.

~~~python
import json
import os
import platform
import sys
from datetime import datetime, timezone
from importlib import metadata

packages = [
    "numpy",
    "scipy",
    "pandas",
    "scikit-learn",
    "imbalanced-learn",
    "torch",
    "tensorflow",
]

package_versions = {}
for package in packages:
    try:
        package_versions[package] = metadata.version(package)
    except metadata.PackageNotFoundError:
        package_versions[package] = None

manifest = {
    "captured_at_utc": datetime.now(timezone.utc).isoformat(),
    "python": {
        "version": sys.version,
        "executable": sys.executable,
        "implementation": platform.python_implementation(),
    },
    "system": {
        "platform": platform.platform(),
        "system": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "logical_cpu_count": os.cpu_count(),
    },
    "packages": package_versions,
    "environment": {
        key: os.environ.get(key)
        for key in [
            "OMP_NUM_THREADS",
            "MKL_NUM_THREADS",
            "OPENBLAS_NUM_THREADS",
            "CUDA_VISIBLE_DEVICES",
        ]
    },
}

try:
    import psutil

    manifest["system"]["physical_cpu_count"] = psutil.cpu_count(logical=False)
    manifest["memory"] = {
        "total_bytes": psutil.virtual_memory().total,
        "available_bytes": psutil.virtual_memory().available,
    }
except ImportError:
    manifest["psutil_available"] = False

try:
    import torch

    manifest["torch_runtime"] = {
        "version": torch.__version__,
        "cuda_available": torch.cuda.is_available(),
        "cuda_runtime": torch.version.cuda,
        "cudnn_version": torch.backends.cudnn.version(),
        "gpu_devices": [
            {
                "index": index,
                "name": torch.cuda.get_device_name(index),
                "total_memory_bytes": torch.cuda.get_device_properties(index).total_memory,
                "compute_capability": list(
                    torch.cuda.get_device_capability(index)
                ),
            }
            for index in range(torch.cuda.device_count())
        ],
    }
except ImportError:
    manifest["torch_runtime"] = None

print(json.dumps(manifest, indent=2, ensure_ascii=False))
~~~

Manifest này là điểm bắt đầu, không phải bản kiểm kê đầy đủ mọi thành phần. Nên bổ sung driver GPU, container digest, cgroup limits, CPU frequency và thông tin backend tính toán bằng công cụ phù hợp với môi trường.

## 11. Chụp danh sách package và dependency đã giải quyết

Một số lệnh hữu ích:

~~~bash
python --version
python -m pip freeze --all
python -m pip check
python -m pip debug --verbose
~~~

Với Conda, có thể lưu cả mô tả môi trường và danh sách package đã giải quyết:

~~~bash
conda env export
conda list --explicit
~~~

Với container, ghi image tag cùng digest, ví dụ digest SHA-256 do registry cung cấp. Tag có thể được trỏ sang image mới theo thời gian; digest xác định nội dung image cụ thể hơn.

Không chỉ lưu file dependency mà còn cần lưu Python version và nền tảng hệ điều hành. Cùng một danh sách package có thể giải quyết thành wheel hoặc binary khác nhau trên Windows, Linux, ARM và x86-64.

## 12. Ghi nhận driver và trạng thái GPU

Trên máy NVIDIA có nvidia-smi, có thể lấy thông tin cơ bản:

~~~bash
nvidia-smi
nvidia-smi --query-gpu=name,uuid,driver_version,memory.total,power.limit --format=csv
~~~

Lệnh đầu cung cấp snapshot trạng thái thiết bị; lệnh thứ hai tạo output dễ lưu vào log. Tùy driver và thiết bị, một số trường có thể không được hỗ trợ hoặc trả về N/A.

Để theo dõi GPU utilization, bộ nhớ và công suất trong suốt một lần chạy, cần lấy mẫu định kỳ bằng NVML, DCGM hoặc công cụ giám sát tương ứng. Một snapshot trước khi chạy không thể đại diện cho peak utilization hoặc peak VRAM trong cả thực nghiệm.

Với AMD GPU, Apple Silicon hoặc accelerator khác, dùng công cụ hệ thống tương ứng và ghi rõ nguồn dữ liệu đo.

## 13. Ghi nhận mã nguồn, cấu hình và dữ liệu

Môi trường phần cứng/phần mềm chưa đủ để tái lập nếu không xác định được mã và dữ liệu:

- Git commit hash và branch.
- Working tree có thay đổi chưa commit hay không.
- File cấu hình thực nghiệm và hash của file.
- Phiên bản dataset, query hoặc snapshot dữ liệu.
- Hash/checksum của dữ liệu hoặc manifest dữ liệu.
- Seed và cách tạo split.
- Command line, entry point và tham số truyền vào.
- Artifact mô hình, tokenizer, scaler và các bước preprocessing.

Không đưa dữ liệu nhạy cảm vào log nếu không có quyền. Có thể lưu fingerprint, ID phiên bản hoặc metadata đã khử định danh thay cho bản sao dữ liệu.

Nếu working tree có thay đổi, ghi lại patch hoặc commit tương ứng. Chỉ ghi commit hash trong khi mã thực tế có chỉnh sửa chưa commit sẽ khiến người khác không thể tái tạo chính xác lần chạy.

## 14. Phân biệt các loại thời gian

Một thực nghiệm có thể có nhiều loại thời gian:

| Loại | Ý nghĩa |
| --- | --- |
| Wall-clock time | Thời gian thực trôi qua từ lúc bắt đầu đến lúc kết thúc |
| CPU time | Thời gian CPU thực sự được tiến trình sử dụng |
| User CPU time | CPU time chạy mã user-space |
| System CPU time | CPU time chạy trong kernel thay mặt tiến trình |
| GPU execution time | Thời gian thiết bị thực hiện công việc GPU |
| Queue/wait time | Thời gian chờ I/O, scheduler hoặc tài nguyên |
| Data loading time | Thời gian đọc, giải mã và chuyển dữ liệu |

Wall time phản ánh trải nghiệm vận hành nhưng chịu ảnh hưởng từ tiến trình khác, I/O và scheduler. CPU time giúp biết tiến trình đã dùng bao nhiêu thời gian CPU; nó có thể lớn hơn wall time khi nhiều core chạy song song.

GPU execution time cần đo đúng vì nhiều framework gửi lệnh bất đồng bộ. Nếu chỉ đo thời gian Python gọi hàm, kết quả có thể chỉ là thời gian enqueue công việc, chưa phải thời gian GPU hoàn tất.

## 15. Dùng đồng hồ phù hợp

Trong Python:

- time.perf_counter() đo thời lượng bằng đồng hồ monotonic có độ phân giải cao, phù hợp benchmark.
- time.perf_counter_ns() trả thời lượng theo nanosecond dưới dạng số nguyên.
- time.process_time() đo CPU time của tiến trình, không tính thời gian chờ ngủ.
- time.time() trả thời gian lịch (wall-clock timestamp), có thể thay đổi do đồng bộ hoặc chỉnh đồng hồ hệ thống.
- datetime.now(timezone.utc) phù hợp ghi timestamp có múi giờ để đối chiếu log.

Đo thời lượng nên dùng monotonic clock như perf_counter, còn ghi thời điểm sự kiện nên lưu timestamp UTC có timezone. Không lấy hiệu hai timestamp lịch nếu hệ thống có thể điều chỉnh đồng hồ trong lúc chạy.

## 16. Đo thời gian CPU và GPU đúng cách

Với CPU, có thể dùng perf_counter quanh đoạn code cần đo. Với GPU, phải đồng bộ thiết bị trước và sau vùng đo để thời gian bao gồm công việc đã gửi tới GPU hoàn tất.

Ví dụ PyTorch:

~~~python
import time
import torch

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = model.to(device)
model.eval()
batch = batch.to(device)

# Warm-up để khởi tạo kernel, allocator và các đường chạy cần thiết.
with torch.inference_mode():
    for _ in range(10):
        _ = model(batch)

if device.type == "cuda":
    torch.cuda.synchronize(device)

start = time.perf_counter()
with torch.inference_mode():
    for _ in range(100):
        _ = model(batch)
if device.type == "cuda":
    torch.cuda.synchronize(device)
elapsed = time.perf_counter() - start

print("Average batch wall time (s):", elapsed / 100)
~~~

Đoạn mã trên minh họa thời gian batch sau warm-up; nó chưa phải benchmark inference production hoàn chỉnh. Cần xác định có tính preprocessing, data transfer, postprocessing và đồng bộ kết quả hay không. Nếu đo riêng kernel, có thể dùng CUDA events và đồng bộ event cuối.

## 17. Warm-up, số lần lặp và thống kê thời gian

Lần chạy đầu có thể bao gồm import, cấp phát bộ nhớ, khởi tạo thread pool, biên dịch kernel, autotuning hoặc cache lạnh. Vì vậy, không nên dùng một lần chạy đầu tiên làm đại diện cho hiệu năng ổn định.

Quy trình benchmark:

1. Khởi tạo môi trường và model.
2. Chạy warm-up đủ số lượt để loại chi phí khởi tạo khỏi vùng đo.
3. Đồng bộ thiết bị nếu có GPU.
4. Đo nhiều lần với cùng input và batch size.
5. Báo median, IQR hoặc percentile cùng số lần lặp.
6. Báo cả mean/std nếu cần so sánh độ phân tán, nhưng tránh chỉ báo một con số trung bình.
7. Tách thời gian khởi động, tải dữ liệu và thời gian steady-state.

Nếu mục tiêu là thời gian end-to-end của một request lạnh, không loại warm-up khỏi phép đo đó. Điều quan trọng là định nghĩa rõ đang đo cold-start hay steady-state.

## 18. Đo thời gian theo giai đoạn

Một pipeline ML có nhiều giai đoạn:

- Đọc dữ liệu từ disk hoặc object storage.
- Tiền xử lý và tạo feature.
- Chuyển dữ liệu lên GPU.
- Forward/backward pass.
- Optimizer step.
- Validation và checkpoint.
- Lưu model/artifact.
- Nạp model và inference.

Không gộp tất cả thành “training time” nếu mục tiêu là hiểu bottleneck. Có thể ghi riêng:

| Giai đoạn | Chỉ số |
| --- | --- |
| Data loading | giây/epoch, samples/second |
| Preprocessing | giây/tập dữ liệu, CPU time |
| Training | giây/epoch, thời gian tổng |
| Validation | giây/lần đánh giá |
| Checkpoint | giây/lần ghi, dung lượng file |
| Inference | latency/request, throughput |

Khi báo thời gian huấn luyện, ghi rõ có tính validation, checkpoint, compile và data loading hay không.

## 19. Đo latency và throughput khi suy luận

Latency là thời gian để xử lý một request hoặc batch. Throughput là số đơn vị công việc xử lý được trong một đơn vị thời gian.

Ví dụ:

- Latency p50 = 12 ms, p95 = 25 ms, p99 = 48 ms.
- Throughput = 800 requests/second ở batch size 32.

Latency phụ thuộc batch size, concurrency, độ dài đầu vào, queueing, serialization, mạng và phần cứng. Throughput tăng khi batch lớn không đồng nghĩa trải nghiệm từng request tốt hơn.

Khi benchmark inference, cần ghi:

- Batch size và phân phối kích thước đầu vào.
- Số request đồng thời và concurrency.
- Warm-up và thời gian đo.
- p50/p95/p99 latency.
- Throughput và tỷ lệ lỗi/timeout.
- Có tính thời gian truyền dữ liệu qua mạng hay không.

## 20. Theo dõi RAM, VRAM và mức sử dụng tài nguyên

Các chỉ số nên cân nhắc:

- Peak RSS của tiến trình.
- Available RAM của hệ thống.
- Peak GPU memory allocated và reserved.
- CPU utilization theo thời gian.
- GPU utilization, memory utilization và power draw.
- Disk read/write throughput và dung lượng tạm.
- Network throughput nếu dữ liệu hoặc inference đi qua mạng.

Với PyTorch, torch.cuda.max_memory_allocated() đo peak bộ nhớ tensor được allocator quản lý; torch.cuda.max_memory_reserved() đo bộ nhớ allocator đã giữ lại. Hai giá trị không giống tổng VRAM đang dùng trên thiết bị.

Snapshot đầu/cuối có thể bỏ lỡ spike ngắn. Với tác vụ nhạy bộ nhớ, nên lấy mẫu định kỳ hoặc dùng công cụ profiler/monitoring của hệ thống. Ghi chu kỳ lấy mẫu vì sampling thưa có thể đánh giá thấp peak.

## 21. Ví dụ Python: snapshot tài nguyên tiến trình

Ví dụ dưới đây dùng psutil để lấy CPU và RAM của tiến trình hiện tại. cpu_percent(interval=...) chờ trong khoảng đo và có thể trả giá trị trên 100% khi tiến trình sử dụng nhiều core, tùy cách biểu diễn của hệ thống.

~~~python
import os
import time
import psutil

process = psutil.Process(os.getpid())

def resource_snapshot(label):
    memory = process.memory_info()
    return {
        "label": label,
        "captured_at": time.time(),
        "rss_bytes": memory.rss,
        "vms_bytes": memory.vms,
        "cpu_percent_over_interval": process.cpu_percent(interval=1.0),
        "system_available_memory_bytes": psutil.virtual_memory().available,
    }

print(resource_snapshot("before_training"))
train_model()
print(resource_snapshot("after_training"))
~~~

Đây chỉ là hai snapshot, không bảo đảm bắt được peak trong lúc huấn luyện. Để đo peak RSS, cần sampler chạy định kỳ trong suốt giai đoạn hoặc công cụ giám sát tiến trình. Nếu dùng nhiều worker process, phải quyết định ghi riêng từng worker hay tổng hợp cây tiến trình.

## 22. Ví dụ Python: đo peak GPU memory

Với PyTorch CUDA, có thể reset peak counter trước giai đoạn cần đo:

~~~python
import torch

if torch.cuda.is_available():
    device = torch.device("cuda")
    torch.cuda.reset_peak_memory_stats(device)

    train_one_epoch()
    torch.cuda.synchronize(device)

    peak_allocated = torch.cuda.max_memory_allocated(device)
    peak_reserved = torch.cuda.max_memory_reserved(device)
    print("Peak allocated bytes:", peak_allocated)
    print("Peak reserved bytes:", peak_reserved)
~~~

Nếu mô hình dùng nhiều GPU, cần lặp qua từng device và ghi rõ rank/process tương ứng. Nếu framework hoặc thư viện ngoài PyTorch cấp phát GPU memory, bộ đếm của PyTorch có thể không phản ánh toàn bộ mức sử dụng VRAM; đối chiếu với NVML hoặc công cụ hệ thống.

## 23. Tài nguyên song song và điều kiện benchmark

Kết quả hiệu năng có thể bị ảnh hưởng bởi:

- Số thread của OpenMP, MKL, OpenBLAS hoặc framework.
- Số worker của DataLoader.
- CPU affinity và NUMA placement.
- Các tiến trình khác đang dùng CPU, GPU hoặc disk.
- Chế độ điện năng, nhiệt độ và thermal throttling.
- GPU sharing, MIG partition hoặc scheduler trên cluster.
- Cache dữ liệu và cache filesystem.

Nên ghi các biến môi trường như OMP_NUM_THREADS, MKL_NUM_THREADS, OPENBLAS_NUM_THREADS, CUDA_VISIBLE_DEVICES và cấu hình worker. Khi so sánh hai mô hình, giữ điều kiện thread và tài nguyên nhất quán hoặc giải thích rõ khác biệt.

Không nên chạy benchmark đồng thời nhiều workload trên cùng GPU nếu mục tiêu là đo latency/throughput đơn tác vụ. Nếu mục tiêu là kiểm tra môi trường chia sẻ, phải mô tả concurrency và tải nền như một phần của kịch bản.

Nếu cần tái lập theo hướng deterministic, hãy ghi seed cho Python, NumPy và framework; ghi các cờ deterministic của framework và backend. Với PyTorch, có thể cân nhắc torch.use_deterministic_algorithms(True), torch.backends.cudnn.deterministic=True và torch.backends.cudnn.benchmark=False. Một số phép toán có thể không có triển khai deterministic, khiến framework báo lỗi hoặc yêu cầu đổi thuật toán; các cờ này cũng có thể làm chậm thực nghiệm. Một số cấu hình CUDA cần biến môi trường được đặt trước khi khởi động process. Vì vậy, phải ghi cấu hình thực tế và không diễn giải “đã đặt seed” thành bảo đảm kết quả từng bit giống nhau trên mọi thiết bị.

## 24. Báo cáo, chuẩn hóa tài nguyên và lỗi thường gặp

### 24.1. Chuẩn hóa chi phí

Để so sánh giữa kích thước dữ liệu khác nhau, báo cáo thêm:

- Seconds per epoch và seconds per sample.
- Samples/second hoặc tokens/second.
- Peak RAM/VRAM trên mỗi worker hoặc mỗi GPU.
- Joules/sample hoặc energy/run nếu có thiết bị đo đáng tin cậy.
- Cost per 1.000 requests nếu chạy trên hạ tầng tính phí.

Không so sánh trực tiếp thời gian của hai mô hình nếu số mẫu, số epoch, batch size, precision hoặc điều kiện tài nguyên khác nhau mà không nêu rõ.

### 24.2. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ ghi tên GPU | Không biết driver, VRAM và thiết bị thực tế | Ghi model, UUID, driver, runtime và memory |
| Chỉ ghi pip freeze | Thiếu OS, Python, driver hoặc image digest | Lưu manifest và lockfile cùng nhau |
| Dùng time.time() để đo duration | Đồng hồ hệ thống có thể bị điều chỉnh | Dùng perf_counter() |
| Đo GPU mà không synchronize | Chỉ đo thời gian enqueue | Đồng bộ trước/sau hoặc dùng GPU events |
| Đo đúng một lần | Kết quả nhạy với warm-up và tải nền | Warm-up, lặp lại và báo phân phối |
| Chỉ ghi RAM lúc kết thúc | Bỏ lỡ peak memory | Theo dõi định kỳ hoặc dùng peak counter |
| Không ghi batch size/concurrency | Benchmark không thể so sánh | Ghi workload và cấu hình phục vụ |
| Không ghi thread count | Hiệu năng thay đổi do backend song song | Ghi biến môi trường và số worker |
| So sánh máy đang tải với máy rảnh | Kết luận sai về mô hình | Kiểm soát hoặc ghi tải nền |
| Cho rằng cùng seed là bitwise identical | Bỏ qua nondeterministic kernels và khác biệt phần cứng | Ghi mức tái lập và cấu hình deterministic |

### 24.3. Quy trình ghi nhận một lần chạy

1. Tạo run ID và timestamp UTC.
2. Ghi git commit, working tree, cấu hình và dataset fingerprint.
3. Chụp manifest phần cứng, hệ điều hành, Python, package và driver.
4. Ghi giới hạn CPU/RAM/GPU và biến môi trường thread.
5. Xác định các giai đoạn và quy tắc đo thời gian.
6. Chạy warm-up nếu benchmark steady-state.
7. Đo lặp lại wall time, CPU time, latency hoặc throughput.
8. Theo dõi peak RAM/VRAM và mức sử dụng tài nguyên.
9. Lưu log, metric, checkpoint và manifest cùng run ID.
10. Kiểm tra lại artifact và ghi trạng thái thành công/lỗi.

## 25. Bài tập, đáp án và checklist

Các số liệu trong bài tập là **giả định để luyện tập**, không phải kết quả của một lần benchmark thực tế.

### Bài A — Hai kết quả huấn luyện khác thời gian

Hai nhóm huấn luyện cùng mô hình và cùng số mẫu. Nhóm A báo 5 phút trên CPU 16 logical threads; nhóm B báo 9 phút trên GPU. Không có thông tin khác.

1. Vì sao chưa thể kết luận CPU nhanh hơn GPU?
2. Cần ghi thêm những thông tin phần cứng và phần mềm nào?
3. Cần xác định lại phạm vi đo thời gian ra sao?

### Bài B — Đo thời gian GPU

Một đoạn PyTorch forward pass mất 2 ms theo perf_counter() nhưng GPU utilization vẫn cao sau khi hàm trả về.

1. Nguyên nhân có thể là gì?
2. Cần đồng bộ ở đâu để đo thời gian hoàn tất?
3. Khi nào nên dùng CUDA events?

### Bài C — RAM và VRAM

Một tiến trình có RSS cuối cùng là 2 GB nhưng hệ thống giám sát ghi nhận peak RSS là 7 GB. GPU có 24 GB VRAM, PyTorch báo peak allocated 8 GB và reserved 11 GB.

1. Vì sao RSS cuối không đại diện peak RAM?
2. Phân biệt allocated và reserved.
3. Vì sao số liệu PyTorch có thể khác mức VRAM của NVML?

### Bài D — Benchmark inference

Hai mô hình có throughput lần lượt 1.000 và 1.300 requests/second. Mô hình thứ hai dùng batch size lớn gấp bốn lần và p99 latency cao hơn.

1. Vì sao không thể chỉ kết luận mô hình thứ hai tốt hơn?
2. Cần báo thêm những metric nào?
3. Khi nào batch lớn vẫn là lựa chọn phù hợp?

### Bài E — Môi trường thư viện

Một notebook chạy được trên máy của tác giả nhưng lỗi trên máy đồng nghiệp dù cả hai đều cài scikit-learn.

1. Những khác biệt môi trường nào cần kiểm tra?
2. Vì sao tên package không đủ?
3. Nên lưu artifact môi trường nào?

### Bài F — Tái lập bitwise

Hai lần chạy dùng cùng seed nhưng một lần trên CPU và một lần trên GPU cho metric hơi khác nhau.

1. Cùng seed có bảo đảm cùng kết quả từng bit không?
2. Những nguồn nondeterminism nào có thể xuất hiện?
3. Cần ghi gì để giải thích chênh lệch?

### Gợi ý đáp án

**Bài A.**

1. Khác loại thiết bị, workload, batch size, mức song song và cách đo; GPU có thể chưa được sử dụng hiệu quả hoặc thời gian có thể chưa tính đủ.
2. CPU model/core, GPU model/VRAM/driver/runtime, Python và package versions, RAM, backend tính toán, thread và giới hạn container.
3. Tách thời gian tải dữ liệu, preprocessing, training, validation và checkpoint; nêu wall time hay CPU/GPU execution time.

**Bài B.**

1. CUDA thường thực thi bất đồng bộ; Python trả về sau khi enqueue kernel.
2. Đồng bộ trước khi bắt đầu và sau khi công việc kết thúc, chẳng hạn torch.cuda.synchronize().
3. Khi cần đo thời gian trên GPU giữa hai mốc thực thi thiết bị, tránh nhầm thời gian enqueue với thời gian kernel.

**Bài C.**

1. Bộ nhớ đã được giải phóng trước snapshot cuối nhưng peak đã xảy ra trong giai đoạn trước.
2. Allocated là bộ nhớ tensor đang được allocator sử dụng; reserved là bộ nhớ allocator giữ lại từ GPU.
3. Thư viện ngoài PyTorch, context, driver hoặc tiến trình khác cũng có thể dùng VRAM nhưng không nằm trong counter của PyTorch.

**Bài D.**

1. Batch lớn có thể tăng throughput nhưng tăng latency và không phù hợp SLA từng request.
2. p50/p95/p99 latency, batch size, concurrency, input size, error rate và điều kiện tải.
3. Khi workload xử lý batch/offline, độ trễ không phải ràng buộc chính và tài nguyên được sử dụng hiệu quả.

**Bài E.**

1. Python version, OS, dependency versions, binary backend, kiến trúc CPU, biến môi trường và lockfile.
2. Cùng tên package có thể khác phiên bản, build, dependency và API.
3. Lockfile hoặc environment export, pip freeze, manifest hệ thống và container image digest nếu dùng container.

**Bài F.**

1. Không. Seed kiểm soát một số nguồn ngẫu nhiên nhưng không bảo đảm bitwise equality trên mọi thiết bị.
2. Parallel reduction, kernel không deterministic, backend khác nhau, thứ tự phép tính floating point và thuật toán phần cứng.
3. Hardware, driver, runtime, package, deterministic settings, seed, cấu hình thread và mức sai khác metric.

### Checklist

**Môi trường**

- [ ] Đã ghi CPU model, core, RAM và giới hạn tài nguyên.
- [ ] Đã ghi GPU/accelerator, VRAM, driver, runtime và thiết bị được dùng.
- [ ] Đã ghi OS, kernel, Python và package versions.
- [ ] Đã lưu lockfile/environment export và container digest nếu có.
- [ ] Đã ghi thread settings, worker count và biến môi trường quan trọng.

**Thời gian và tài nguyên**

- [ ] Đã định nghĩa rõ wall time, CPU time và GPU execution time.
- [ ] Dùng monotonic clock để đo duration.
- [ ] Đã đồng bộ GPU khi đo tác vụ bất đồng bộ.
- [ ] Đã tách warm-up, data loading, preprocessing, training và inference.
- [ ] Đã lặp benchmark và báo median/percentile cùng số lần đo.
- [ ] Đã theo dõi peak RAM/VRAM và mức sử dụng tài nguyên.

**Tái lập và báo cáo**

- [ ] Đã ghi run ID, timestamp UTC, commit và trạng thái working tree.
- [ ] Đã ghi dataset fingerprint, cấu hình và seed.
- [ ] Đã lưu log, metric và artifact cùng run ID.
- [ ] Đã ghi batch size, workload, concurrency và điều kiện tải.
- [ ] Đã nêu giới hạn về nondeterminism và khác biệt phần cứng.
- [ ] Báo cáo đủ thông tin để người khác hiểu và tái tạo điều kiện thực nghiệm.

Ghi nhớ:

- Phần cứng, hệ điều hành, driver, runtime và phiên bản thư viện là một phần của hồ sơ thực nghiệm.
- Ghi manifest có cấu trúc thay vì chỉ ghi một dòng “máy có CPU/GPU”.
- Dùng perf_counter để đo thời lượng; dùng timestamp UTC để ghi thời điểm sự kiện.
- Tác vụ GPU thường bất đồng bộ; phải đồng bộ hoặc dùng GPU events khi đo execution time.
- Benchmark cần định nghĩa workload, warm-up, số lần lặp, batch size và concurrency.
- Theo dõi peak RAM/VRAM, CPU/GPU utilization và I/O; snapshot cuối không đại diện cho peak.
- Cùng seed không bảo đảm bitwise reproducibility trên phần cứng và backend khác nhau.
- Lưu manifest, lockfile, commit, cấu hình, dataset fingerprint, log và artifact để truy nguyên kết quả.

Trong module **AI_MACHINE_LEARNING**, ghi nhận phần cứng, thư viện, thời gian và tài nguyên thực thi giúp biến một kết quả huấn luyện thành một thực nghiệm có thể kiểm tra. Khi điều kiện chạy được mô tả rõ, nhóm có thể so sánh mô hình công bằng hơn, giải thích khác biệt hiệu năng và ước lượng chi phí triển khai đáng tin cậy hơn.
