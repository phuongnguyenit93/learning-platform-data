# Quản lý lỗi dữ liệu và khôi phục tác vụ huấn luyện

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Quy trình huấn luyện  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; tổ chức dữ liệu, theo dõi lỗi và khôi phục thí nghiệm có thể tái lập.

Một tác vụ huấn luyện có thể dừng vì nhiều nguyên nhân: tệp ảnh hỏng, nhãn nằm ngoài miền cho phép, batch có giá trị `NaN`, DataLoader không đọc được dữ liệu, GPU hết bộ nhớ, tiến trình bị hệ thống thu hồi hoặc máy chủ mất điện. Nếu chỉ lưu trọng số mô hình, nhóm có thể mất trạng thái optimizer, lịch learning rate, bộ đếm early stopping và trạng thái ngẫu nhiên; nếu bỏ qua mẫu lỗi mà không ghi nhận, tập dữ liệu thực tế dùng để học sẽ thay đổi âm thầm.

Quản lý lỗi vì vậy gồm hai phần gắn liền nhau:

1. **Ngăn và cô lập lỗi dữ liệu:** xác định mẫu, kiểm tra hợp đồng dữ liệu, ghi lại lỗi, sửa hoặc cách ly theo chính sách có thể kiểm toán.
2. **Khôi phục tác vụ huấn luyện:** lưu checkpoint nhất quán, khôi phục đúng trạng thái cần thiết và tiếp tục từ điểm an toàn mà không vô tình cập nhật lặp hoặc bỏ mất dữ liệu.

Bài học sử dụng một hệ thống phân loại sản phẩm lỗi làm ví dụ xuyên suốt, đồng thời mở rộng sang ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Sau bài này, người học có thể thiết kế data validation, phân biệt lỗi có thể retry với lỗi dữ liệu xác định, xây dựng checkpoint đầy đủ, xử lý gián đoạn và kiểm chứng quy trình phục hồi bằng fault injection.

## 1. Phân loại lỗi theo giai đoạn của pipeline

Một pipeline học sâu thường đi qua các bước:

~~~mermaid
flowchart LR
    A["Nguồn dữ liệu"] --> B["Kiểm tra / lập manifest"]
    B --> C["Dataset và DataLoader"]
    C --> D["Forward"]
    D --> E["Loss và backward"]
    E --> F["Optimizer / scheduler"]
    F --> G["Checkpoint và metric"]
    G --> H["Đánh giá / triển khai"]
    B -. "Lỗi dữ liệu" .-> Q["Quarantine / sửa dữ liệu"]
    C -. "Lỗi đọc batch" .-> Q
    D -. "NaN / OOM" .-> R["Chẩn đoán và khôi phục"]
    E -. "Gradient bất thường" .-> R
    F -. "Tiến trình bị ngắt" .-> R
    G -. "Checkpoint hỏng" .-> R
    R --> G
~~~

Phân loại theo **nơi phát sinh** giúp tìm đúng nguyên nhân:

| Giai đoạn | Ví dụ lỗi | Dấu hiệu thường thấy | Phản ứng ban đầu |
|---|---|---|---|
| Thu thập / lưu trữ | Tệp thiếu, quyền truy cập, checksum sai, object storage timeout | Không mở được tài nguyên | Phân biệt lỗi tạm thời và tài nguyên thực sự không tồn tại |
| Giải mã | Ảnh hỏng, audio codec không hỗ trợ, JSON sai cú pháp | Lỗi decode/parse gắn với sample ID | Cách ly mẫu hoặc chuyển bộ giải mã đúng |
| Kiểm tra schema | Thiếu trường, sai dtype, shape khác hợp đồng, nhãn ngoài miền | Assertion/schema validation thất bại | Chặn trước khi train; sửa nguồn dữ liệu |
| Batch / collation | Shape không đồng nhất, chuỗi rỗng, graph edge index sai | Lỗi trong `collate_fn` hoặc batch | Ghi sample ID của cả batch và tái hiện với `num_workers=0` |
| Forward | `NaN`, `Inf`, tensor trên sai device, OOM | Loss không hữu hạn hoặc runtime error | Kiểm tra input, dtype, kích thước và phép toán |
| Backward | Gradient không hữu hạn, graph bị detach ngoài ý muốn | Gradient `NaN`, `Inf` hoặc `None` | Kiểm tra loss, autograd, AMP và gradient |
| Optimizer | State không khớp, learning rate sai, tham số không được cập nhật | Loss bất thường sau step | Kiểm tra optimizer state, param groups và checkpoint |
| Lưu checkpoint | Thiếu dung lượng, file ghi dở, version không tương thích | Không load được hoặc checksum sai | Giữ bản checkpoint tốt gần nhất, ghi file theo cách nguyên tử |
| Hệ thống / điều phối | Preemption, mất GPU, worker chết, hết thời gian chạy | Tiến trình dừng đột ngột | Khôi phục từ checkpoint đã xác minh |

**Không phải mọi lỗi đều nên xử lý giống nhau.** Lỗi timeout khi đọc dữ liệu từ mạng có thể retry; tệp JPEG bị cắt cụt thường không tự lành khi đọc lại. OOM có thể cần điều chỉnh batch/sequence length; nhãn sai cần quy trình sửa dữ liệu. Chỉ ghi một dòng “bỏ qua lỗi” sẽ làm mất thông tin cần để quyết định.

## 2. Hợp đồng dữ liệu: phát hiện lỗi trước khi huấn luyện

### 2.1. Định nghĩa schema và invariant

Mỗi mẫu nên có một định danh ổn định (`sample_id`) và các thuộc tính cần thiết cho tác vụ. Ví dụ bài toán phân loại sản phẩm:

| Trường | Kiểu / quy tắc | Ví dụ |
|---|---|---|
| `sample_id` | Chuỗi duy nhất, không rỗng | `unit-000184` |
| `image_path` | Đường dẫn tương đối trong kho dữ liệu | `images/line-2/000184.jpg` |
| `label` | Số nguyên thuộc `{0,1}` | `1` = lỗi |
| `width`, `height` | Số nguyên dương trong miền cho phép | `640`, `480` |
| `split` | `train`, `validation` hoặc `test` | `train` |
| `source_id` | Mã dây chuyền/camera/phiên thu nếu có | `camera-02` |
| `checksum` | Hash nội dung hoặc định danh phiên bản | SHA-256 |

Schema cần phản ánh **ý nghĩa nghiệp vụ**, không chỉ kiểu dữ liệu. Một nhãn `1` có thể hợp lệ về dtype nhưng sai quy ước nếu hệ thống khác dùng `1` cho sản phẩm đạt. Tương tự, ảnh RGB và ảnh grayscale đều có thể decode thành tensor, nhưng không thể thay thế lẫn nhau nếu mô hình mong đợi 3 kênh.

Một hợp đồng dữ liệu tốt trả lời:

- Mẫu nào được chấp nhận và vì sao?
- Miền giá trị, shape, đơn vị và quy ước nhãn là gì?
- Thiếu trường nào có thể được mặc định, trường nào phải báo lỗi?
- Dữ liệu trùng lặp được xử lý theo sample, đối tượng hay thời điểm?
- Một lỗi có thể sửa tự động không, và sửa có làm thay đổi nhãn/ngữ nghĩa không?
- Tập dữ liệu được version hóa ra sao để tái lập một run?

### 2.2. Kiểm tra theo từng loại dữ liệu

| Loại dữ liệu | Kiểm tra cần có | Lỗi thường gặp |
|---|---|---|
| **Ảnh** | Decode được; số kênh, chiều cao/rộng, color space, dtype, miền pixel, orientation; kiểm tra file trùng/checksum | File bị cắt, ảnh rỗng, kênh alpha ngoài dự kiến, ảnh đen toàn bộ, nhãn lệch |
| **Âm thanh** | Sample rate, số kênh, số mẫu, thời lượng, codec, clipping, giá trị hữu hạn; quy ước mono/stereo | Tệp 0 byte, sample rate không thống nhất, waveform `NaN`, nhầm đơn vị giây/millisecond |
| **Văn bản** | Encoding, parse, token length, trường rỗng, ký tự điều khiển, ngôn ngữ/nhãn theo hợp đồng | UTF-8 lỗi, chuỗi chỉ có khoảng trắng, tokenizer version khác, padding/mask sai |
| **Chuỗi thời gian** | Timestamp tăng đúng quy tắc, tần suất lấy mẫu, timezone, đơn vị, missingness, khoảng cách giữa các mốc | Thứ tự thời gian sai, trùng timestamp, rò rỉ tương lai, đơn vị giây/phút lẫn lộn |
| **Đồ thị** | Node/edge ID hợp lệ, index trong miền, feature shape, graph ID, self-loop/duplicate edge theo quy ước | Edge trỏ ngoài số nút, graph rỗng, trộn cạnh giữa hai graph, node label lệch |

Kiểm tra phải được thực hiện ở **đúng ranh giới**. Ví dụ, phát hiện timestamp không tăng nên làm trước khi tạo cửa sổ huấn luyện; nếu chỉ kiểm tra tensor sau khi batching, rất khó biết lỗi bắt nguồn từ bản ghi nào.

### 2.3. Phân biệt lỗi xác định và lỗi tạm thời

| Nhóm | Ví dụ | Chính sách hợp lý |
|---|---|---|
| **Deterministic data error** | File hỏng, nhãn không hợp lệ, schema sai | Không retry vô hạn; cách ly và ghi manifest lỗi |
| **Transient I/O error** | Timeout, connection reset, rate limit tạm thời | Retry có giới hạn, exponential backoff và jitter |
| **Resource error** | OOM, hết đĩa, hết file descriptor | Dừng bước an toàn, giải phóng/điều chỉnh tài nguyên, khôi phục |
| **Programming error** | Sai shape, index out of range do bug, dùng sai API | Dừng và sửa code; không biến thành “mẫu dữ liệu xấu” |
| **Numerical error** | `NaN`, `Inf`, overflow, gradient bất thường | Lưu ngữ cảnh batch, kiểm tra forward/loss/precision và optimizer |
| **Infrastructure interruption** | Preemption, mất máy, tiến trình bị kill | Khôi phục từ checkpoint đã xác minh |

Retry chỉ phù hợp khi **lần thử tiếp theo có cơ hội thành công**. Retry file không tồn tại, nhãn sai hoặc tensor có shape sai sẽ chỉ lặp lại cùng lỗi và che khuất nguyên nhân.

## 3. Tiền kiểm dữ liệu và manifest lỗi

### 3.1. Quét trước khi tạo run

Một lần quét tiền kiểm (preflight) nên xác minh:

1. Số lượng mẫu, số lượng sample ID duy nhất và số mẫu theo nhãn/split.
2. Tệp tồn tại, mở được, checksum hoặc phiên bản đúng.
3. Shape, dtype, miền giá trị và đơn vị.
4. Tỷ lệ missing/corrupt/duplicate theo nguồn và theo lớp.
5. Không có rò rỉ giữa train/validation/test theo đối tượng, người dùng, thiết bị hoặc thời gian khi các mẫu phụ thuộc.
6. Manifest đầu vào và kết quả kiểm tra được lưu theo phiên bản.

Với tập dữ liệu lớn, có thể quét toàn bộ một lần khi tạo phiên bản dữ liệu, rồi chỉ kiểm tra checksum/metadata cho những phần thay đổi. Không nên tin rằng một mẫu đã hợp lệ vĩnh viễn nếu file lưu trữ có thể bị ghi đè.

### 3.2. Mã kiểm tra tensor số

Ví dụ hàm kiểm tra dữ liệu đặc trưng sau decode:

~~~python
import torch

def validate_feature_tensor(
    sample_id,
    features,
    expected_shape=None,
    min_value=None,
    max_value=None,
):
    if not isinstance(features, torch.Tensor):
        raise TypeError(f"{sample_id}: features must be a Tensor")
    if expected_shape is not None and tuple(features.shape) != tuple(expected_shape):
        raise ValueError(
            f"{sample_id}: shape={tuple(features.shape)}, "
            f"expected={tuple(expected_shape)}"
        )
    if features.numel() == 0:
        raise ValueError(f"{sample_id}: empty feature tensor")
    if not torch.isfinite(features).all():
        raise ValueError(f"{sample_id}: features contain NaN or Inf")
    if min_value is not None and features.min().item() < min_value:
        raise ValueError(f"{sample_id}: value below {min_value}")
    if max_value is not None and features.max().item() > max_value:
        raise ValueError(f"{sample_id}: value above {max_value}")
    return features

def validate_binary_label(sample_id, label):
    if label not in (0, 1):
        raise ValueError(f"{sample_id}: invalid binary label {label!r}")
    return int(label)
~~~

Không phải mọi feature đều có miền `[0,1]`: ảnh đã chuẩn hóa có thể âm/dương; waveform có thể có peak ngoài miền kỳ vọng; feature embedding không có giới hạn đơn giản. Truyền `min_value`/`max_value` chỉ khi hợp đồng dữ liệu quy định rõ.

### 3.3. Manifest lỗi có thể kiểm toán

Một bản ghi quarantine tối thiểu nên có:

| Trường | Mục đích |
|---|---|
| `sample_id` | Định danh mẫu |
| `dataset_version` | Phiên bản dữ liệu chứa mẫu |
| `source_uri` | Nguồn gốc hoặc đường dẫn tương đối |
| `error_code` | Mã lỗi chuẩn hóa, ví dụ `DECODE_FAILED` |
| `error_message` | Mô tả kỹ thuật đã làm sạch |
| `detected_at` | Thời điểm phát hiện |
| `checksum` | Hash để xác định nội dung đã kiểm tra |
| `action` | `quarantined`, `repaired`, `retry_exhausted`... |
| `review_status` | Chưa xem, đã xác nhận, đã sửa, loại bỏ có phê duyệt |

Ví dụ một dòng JSONL:

~~~json
{"sample_id":"unit-000184","dataset_version":"products-v3","source_uri":"images/line-2/000184.jpg","error_code":"IMAGE_DECODE_FAILED","error_message":"decoder could not read image","checksum":"sha256:...","action":"quarantined","review_status":"pending"}
~~~

**Không ghi dữ liệu nhạy cảm hoặc toàn bộ nội dung mẫu vào log lỗi** nếu không cần thiết. Với văn bản/audio, lỗi có thể chứa đoạn nội dung riêng tư; nên log sample ID, vị trí và mã lỗi, còn nội dung gốc ở kho được phân quyền.

## 4. Sửa, cách ly hay loại bỏ mẫu?

### 4.1. Quyết định theo chính sách, không theo sự tiện lợi

| Tình huống | Có thể sửa tự động? | Hành động nên cân nhắc |
|---|---|---|
| Ảnh có orientation metadata nhưng pixel hợp lệ | Có, nếu hợp đồng quy định | Chuẩn hóa orientation và ghi phiên bản biến đổi |
| Ảnh decode lỗi do tệp hỏng | Thường không | Quarantine, tìm bản gốc hoặc yêu cầu thu thập lại |
| Nhãn ngoài miền | Không nên tự đoán | Đối chiếu nguồn gán nhãn, đưa vào review |
| Thiếu feature có thể tính lại từ dữ liệu gốc | Có, nếu quy trình xác định | Tính lại có version và ghi audit |
| Timestamp trùng do bản ghi lặp | Có thể | Deduplicate theo khóa và quy tắc thời gian được phê duyệt |
| Waveform khác sample rate | Có thể resample | Ghi rõ target rate và bộ resampler |
| Graph edge index ngoài miền | Không nên clamp tùy tiện | Kiểm tra nguồn graph, sửa mapping hoặc quarantine |
| Chuỗi rỗng | Phụ thuộc tác vụ | Giữ như trường hợp nghiệp vụ hợp lệ hay loại theo schema |

**Không tự động thay nhãn bằng lớp phổ biến** hoặc bỏ mẫu lỗi mà không phân tích. Nếu mẫu lỗi tập trung ở một camera, một nhóm người dùng hoặc lớp hiếm, loại bỏ chúng có thể tạo thiên lệch dữ liệu và làm metric đánh giá sai.

### 4.2. Quarantine không có nghĩa xóa dữ liệu gốc

Quarantine nên là một **danh sách định danh/manifest tách biệt**, không phá hủy bản gốc. Cần giữ:

- File nguồn và checksum (theo chính sách lưu trữ).
- Lý do cách ly, thời điểm, phiên bản validator.
- Người/quy trình đã phê duyệt sửa hoặc loại.
- Phiên bản dữ liệu mới được tạo sau sửa.

Khi sửa dữ liệu, hãy tạo **dataset version mới** hoặc manifest mới. Không thay nội dung file đang được một run dùng mà không ghi nhận, vì khi khôi phục run, cùng một sample ID có thể trả về tensor khác.

### 4.3. Không bỏ qua lỗi trong Dataset một cách im lặng

Mẫu lỗi có thể được bỏ qua theo chính sách đã định, nhưng cần ghi rõ **mẫu nào, lý do gì, trong run nào và tỷ lệ bỏ qua bao nhiêu**. Nếu số mẫu bị bỏ vượt ngưỡng kiểm soát, nên dừng run thay vì tiếp tục với tập dữ liệu bị biến dạng.

Một quy tắc đơn giản:

\[
\mathrm{bad\_rate}
=\frac{N_{\mathrm{quarantined}}}
{N_{\mathrm{scanned}}}.
\]

Ngoài tỷ lệ chung, hãy tính theo lớp, nguồn, thời gian và nhóm dữ liệu. Tỷ lệ lỗi 0,2% toàn tập có thể che giấu việc 30% mẫu của một lớp hiếm bị lỗi.

## 5. DataLoader: làm cho lỗi đọc mẫu có thể truy vết

### 5.1. Gắn sample ID vào lỗi

Dataset nên bổ sung định danh vào thông báo lỗi. Ví dụ:

~~~python
from torch.utils.data import Dataset

class ProductDataset(Dataset):
    def __init__(self, records, image_loader):
        self.records = records
        self.image_loader = image_loader

    def __len__(self):
        return len(self.records)

    def __getitem__(self, index):
        record = self.records[index]
        sample_id = record["sample_id"]
        try:
            image = self.image_loader(record["image_path"])
            raw_label = record["label"]
            if raw_label not in (0, 1):
                raise ValueError(f"label outside {{0,1}}: {raw_label!r}")
            label = int(raw_label)
            return {
                "sample_id": sample_id,
                "image": image,
                "label": label,
            }
        except (OSError, ValueError, RuntimeError) as exc:
            raise RuntimeError(
                f"Failed to load sample_id={sample_id}, "
                f"path={record['image_path']}"
            ) from exc
~~~

Ở ví dụ này, `image_loader` là hàm decode do ứng dụng cung cấp. Chỉ bắt các nhóm lỗi dự kiến và gắn ngữ cảnh; không dùng `except Exception: return None` vì điều đó có thể che lỗi lập trình, trả batch không hợp lệ và làm sai số lượng mẫu.

### 5.2. Bắt lỗi ở collate với danh sách sample ID

Khi các mẫu có shape khác nhau, lỗi có thể phát sinh trong `collate_fn`, không phải trong `__getitem__`:

~~~python
from torch.utils.data._utils.collate import default_collate

def collate_with_ids(samples):
    sample_ids = [item["sample_id"] for item in samples]
    try:
        return {
            "sample_ids": sample_ids,
            "image": default_collate([item["image"] for item in samples]),
            "label": default_collate([item["label"] for item in samples]),
        }
    except (RuntimeError, TypeError, ValueError) as exc:
        raise RuntimeError(
            f"Collation failed for sample_ids={sample_ids}"
        ) from exc
~~~

Với ảnh có độ phân giải khác nhau, cần quy định resize/crop/pad hoặc batch theo bucket. Với văn bản và âm thanh có độ dài khác nhau, cần padding và mask; với graph, cần batch graph theo cấu trúc node/edge phù hợp. Không nên sửa lỗi shape bằng cách cắt dữ liệu tùy tiện nếu làm mất thông tin.

### 5.3. Debug worker trước khi tăng số worker

Khi DataLoader lỗi khó tái hiện:

1. Chạy lại với `num_workers=0` để traceback thường gắn trực tiếp với tiến trình chính.
2. Tắt augmentation ngẫu nhiên để kiểm tra decode/schema.
3. Chạy đúng `sample_id` gây lỗi riêng lẻ.
4. Kiểm tra đường dẫn, quyền đọc, checksum và dung lượng file.
5. Sau khi sửa, chạy lại với số worker và `persistent_workers` dự kiến triển khai.

Ví dụ:

~~~python
from torch.utils.data import DataLoader

loader = DataLoader(
    dataset,
    batch_size=32,
    shuffle=False,
    num_workers=0,          # Chế độ chẩn đoán
    collate_fn=collate_with_ids,
)

for batch in loader:
    # Kiểm tra batch trước khi chạy model.
    assert batch["image"].ndim == 4
    assert batch["label"].shape[0] == len(batch["sample_ids"])
~~~

Sau khi xác nhận, khôi phục `num_workers` theo cấu hình sản xuất. `num_workers=0` là **chế độ gỡ lỗi**, không mặc định là cấu hình throughput tốt nhất.

### 5.4. Retry I/O có giới hạn

Với nguồn dữ liệu mạng, chỉ retry lỗi có thể tạm thời:

~~~python
import random
import time

def read_with_retry(read_fn, attempts=4, base_delay=0.25):
    for attempt in range(attempts):
        try:
            return read_fn()
        except (TimeoutError, ConnectionError):
            if attempt == attempts - 1:
                raise
            delay = base_delay * (2 ** attempt)
            delay *= random.uniform(0.8, 1.2)  # jitter
            time.sleep(delay)
~~~

Đây là mã minh họa cho API đọc có thể phát sinh `TimeoutError`/`ConnectionError`. Cần thay đúng loại ngoại lệ của SDK lưu trữ đang dùng; không bắt `ValueError` hay lỗi decode để retry như lỗi mạng. Giới hạn số lần, tổng thời gian chờ và ghi nhận số lần retry để tránh một mẫu làm treo pipeline.

## 6. Khi forward hoặc loss gặp lỗi

### 6.1. Gắn ngữ cảnh batch vào lỗi số học

Một batch nên giữ sample ID để khi loss hoặc gradient không hữu hạn có thể truy ra dữ liệu nguồn:

~~~python
import torch
import torch.nn.functional as F

def checked_training_step(model, batch, optimizer):
    optimizer.zero_grad(set_to_none=True)
    logits = model(batch["image"])
    loss = F.binary_cross_entropy_with_logits(
        logits, batch["label"].float().view(-1, 1)
    )

    if not torch.isfinite(loss):
        raise FloatingPointError(
            "Non-finite loss for sample_ids="
            + repr(batch["sample_ids"])
        )

    loss.backward()
    bad_parameters = [
        name for name, parameter in model.named_parameters()
        if parameter.grad is not None
        and not torch.isfinite(parameter.grad).all()
    ]
    if bad_parameters:
        optimizer.zero_grad(set_to_none=True)
        raise FloatingPointError(
            f"Non-finite gradients in {bad_parameters}; "
            f"sample_ids={batch['sample_ids']}"
        )

    optimizer.step()
    return loss.detach()
~~~

Trong hệ thống thật, cần cân nhắc chuyển `sample_ids` vào log cấu trúc thay vì tạo chuỗi quá dài. Nếu dùng AMP, kiểm tra gradient sau khi unscale theo đúng quy trình; nếu dùng gradient accumulation, lỗi phải gắn với **toàn bộ tập microbatch** đang đóng góp cho optimizer step.

### 6.2. Không tự ý bỏ batch có loss NaN

Nếu một batch có loss `NaN`, bỏ qua và tiếp tục có thể che lỗi:

- Mẫu có giá trị không hợp lệ hoặc nhãn sai.
- Phép chia/log/exp không ổn định.
- Learning rate quá lớn hoặc gradient bùng nổ.
- Precision/AMP không phù hợp.
- Lỗi trong masking, padding hoặc phép chuẩn hóa.

Chỉ loại batch nếu đã có **quy tắc dữ liệu được phê duyệt** và biết rõ các sample ID liên quan. Nếu nguyên nhân là bug forward/loss hoặc trạng thái optimizer đã hỏng, cần dừng và sửa, không đổ lỗi cho dữ liệu.

### 6.3. OOM: phục hồi an toàn

Khi CUDA out of memory:

1. Không gọi `optimizer.step()` cho batch chưa hoàn thành backward.
2. Xóa gradient dở dang bằng `optimizer.zero_grad(set_to_none=True)` trước lần thử lại.
3. Ghi batch shape, sequence length, số node/edge, dtype, peak memory và vị trí phát sinh.
4. Kiểm tra có giữ tensor/graph không cần thiết trong list/log, hoặc vô tình giữ computation graph qua nhiều bước không.
5. Nếu phải giảm batch size, ghi **cấu hình run mới** hoặc phiên bản resume có chủ đích; thay batch size làm thay đổi thống kê gradient và có thể thay hiệu quả BatchNorm.
6. Có thể dùng gradient accumulation để giữ gần cùng effective batch size, nhưng phải tính loss scaling và clipping đúng; BatchNorm vẫn nhìn microbatch riêng.

Không bắt OOM rồi tiếp tục cùng batch vô hạn. Nếu thay shape/batch để phục hồi, ghi rõ thay đổi và không gộp kết quả với run có cấu hình khác mà không chú thích.

## 7. Checkpoint: lưu gì để có thể tiếp tục?

### 7.1. Trọng số mô hình chưa đủ

`model.state_dict()` lưu các tham số và buffer của mô hình. Để **tiếp tục quá trình huấn luyện** gần đúng trạng thái trước gián đoạn, thường cần lưu thêm:

| Thành phần | Vì sao cần |
|---|---|
| Model state | Khôi phục tham số/buffer như BatchNorm |
| Optimizer state | Khôi phục momentum, moment của Adam/AdamW và bộ đếm nội bộ |
| Scheduler state | Tiếp tục đúng lịch learning rate |
| AMP GradScaler state | Giữ scale và trạng thái phát hiện overflow |
| Epoch/global step | Biết tiến độ, tránh lặp hoặc bỏ bước |
| Best metric/checkpoint | Tiếp tục early stopping và giữ mô hình tốt nhất |
| Patience/bad evaluation count | Không reset bộ đếm early stopping sau khi resume |
| RNG states | Tái lập dropout, augmentation, shuffle và các phép ngẫu nhiên |
| Sampler/DataLoader state | Khôi phục đúng vị trí dữ liệu nếu hỗ trợ |
| Dataset manifest/version | Đảm bảo sample ID vẫn ánh xạ đến cùng dữ liệu |
| Training config | Xác minh batch, LR, optimizer, loss, precision không bị đổi |
| Code/environment metadata | Biết phiên bản code, thư viện và thiết bị khi tạo checkpoint |

Nếu chỉ tải trọng số vào model mới rồi tạo optimizer mới, đó là **warm start/fine-tuning từ trọng số**, không phải resume chính xác trạng thái optimizer.

### 7.2. Phân biệt `last` và `best`

Nên giữ hai khái niệm:

- **Last/recovery checkpoint:** trạng thái gần nhất đã lưu an toàn để tiếp tục run sau lỗi hoặc preemption. Nó gồm model, optimizer, scheduler, scaler, RNG và tiến độ.
- **Best/model-selection checkpoint:** trạng thái được chọn theo validation metric để đánh giá hoặc triển khai. Nếu muốn tiếp tục train từ chính checkpoint này, cần lưu cả trạng thái optimizer và tiến độ tương ứng.

`last` có thể có validation loss kém hơn `best` nhưng vẫn là điểm phục hồi đúng của quá trình. Không ghi đè `last` bằng `best` chỉ vì best metric tốt hơn; điều đó có thể làm quỹ đạo huấn luyện bị lùi và optimizer state không đồng bộ.

### 7.3. Lưu tại ranh giới an toàn

Checkpoint nên được tạo sau một **optimizer step hoàn chỉnh**. Nếu scheduler được step theo epoch, lưu sau khi đã gọi scheduler đúng thời điểm. Với gradient accumulation, chỉ lưu khi đã hoàn tất optimizer step và đã xử lý/đặt lại gradient theo quy ước; không lưu giữa lúc gradient đang tích lũy trừ khi payload chứa đầy đủ trạng thái tích lũy.

Một checkpoint giữa epoch còn cần biết chính xác:

- Epoch hiện tại và vị trí batch/microbatch.
- Sampler permutation và offset.
- RNG state của tiến trình chính, từng worker và augmentation.
- Gradient đang tích lũy nếu checkpoint trước optimizer step.

Nếu không lưu được những trạng thái đó, chiến lược an toàn hơn là **checkpoint ở cuối epoch** và resume từ epoch kế tiếp. Khi cần checkpoint thường xuyên hơn, thiết kế sampler có `state_dict/load_state_dict` và worker seeding có thể tái lập.

## 8. Ghi checkpoint nguyên tử và xác minh tính toàn vẹn

### 8.1. Vì sao không ghi đè trực tiếp file đang dùng?

Nếu tiến trình bị kill giữa lúc ghi, file checkpoint có thể chỉ chứa một phần dữ liệu. Ghi ra file tạm cùng filesystem rồi thay thế bằng `os.replace` giúp tên checkpoint chính thức chỉ trỏ đến bản mới sau khi ghi hoàn tất.

~~~python
import os
from pathlib import Path
import torch

def atomic_torch_save(payload, destination):
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".tmp")

    with open(temporary, "wb") as file_obj:
        torch.save(payload, file_obj)
        file_obj.flush()
        os.fsync(file_obj.fileno())

    # temporary và destination phải nằm cùng filesystem.
    os.replace(temporary, destination)
~~~

Nếu máy dừng trước `os.replace`, bản checkpoint chính thức cũ vẫn còn và file `.tmp` có thể được dọn sau khi xác minh. `os.replace` trên cùng filesystem giúp thay tên nguyên tử ở mức hệ điều hành thông dụng; chính sách độ bền sau mất điện còn phụ thuộc filesystem, thiết bị lưu trữ và đồng bộ metadata.

Không ghi nhiều tiến trình vào cùng một đường dẫn checkpoint. Với huấn luyện phân tán, chỉ rank được chỉ định ghi checkpoint hoặc dùng cơ chế state-dict/sharding do framework hỗ trợ.

### 8.2. Payload checkpoint có version

~~~python
import random
import numpy as np
import torch

def make_checkpoint(
    model,
    optimizer,
    epoch,
    global_step,
    scheduler=None,
    scaler=None,
    best_metric=None,
    bad_evaluations=0,
    loader_generator=None,
    sampler=None,
    data_manifest_hash=None,
    config=None,
):
    return {
        "format_version": 1,
        "epoch": int(epoch),
        "global_step": int(global_step),
        "model": model.state_dict(),
        "optimizer": optimizer.state_dict(),
        "scheduler": scheduler.state_dict() if scheduler else None,
        "scaler": scaler.state_dict() if scaler else None,
        "best_metric": best_metric,
        "bad_evaluations": int(bad_evaluations),
        "python_rng": random.getstate(),
        "numpy_rng": np.random.get_state(),
        "torch_rng": torch.get_rng_state(),
        "cuda_rng": (
            torch.cuda.get_rng_state_all()
            if torch.cuda.is_available() else None
        ),
        "loader_rng": (
            loader_generator.get_state()
            if loader_generator is not None else None
        ),
        "sampler_state": (
            sampler.state_dict()
            if sampler is not None and hasattr(sampler, "state_dict")
            else None
        ),
        "data_manifest_hash": data_manifest_hash,
        "config": config,
    }
~~~

Trong code thật, `config` nên là cấu hình đã chuẩn hóa/serializable; không lưu object Python tùy ý nếu không cần. `data_manifest_hash` đại diện hash của manifest hoặc phiên bản dữ liệu đã dùng; nó giúp phát hiện trường hợp resume bằng dataset khác.

Nếu cần khôi phục chính xác trong huấn luyện phân tán, phải lưu RNG/sampler state **theo từng rank** và dùng API checkpoint phù hợp với DDP/FSDP/ZeRO. Một payload của rank 0 không đủ mô tả mọi trạng thái cục bộ của worker khác.

### 8.3. Lưu `last` và `best`

~~~python
from pathlib import Path

checkpoint_dir = Path("runs/experiment-001/checkpoints")
last_path = checkpoint_dir / "last.pt"
best_path = checkpoint_dir / "best.pt"

payload = make_checkpoint(
    model=model,
    optimizer=optimizer,
    epoch=epoch,
    global_step=global_step,
    scheduler=scheduler,
    scaler=scaler,
    best_metric=best_val_loss,
    bad_evaluations=bad_epochs,
    loader_generator=loader_generator,
    sampler=sampler,
    data_manifest_hash=manifest_sha256,
    config=training_config,
)

# Recovery point: ghi sau mỗi epoch hoặc theo chu kỳ step đã định.
atomic_torch_save(payload, last_path)

# Khi validation cải thiện, ghi một bản best riêng.
if validation_improved:
    atomic_torch_save(payload, best_path)
~~~

Đây là **đoạn tích hợp minh họa**: các biến `model`, `optimizer`, `scheduler`, `scaler`, `loader_generator`, `sampler`, `manifest_sha256`, `training_config`, `epoch`, `global_step`, `best_val_loss`, `bad_epochs` và `validation_improved` phải được tạo trong vòng train tương ứng. Không chạy đoạn riêng lẻ nếu chưa định nghĩa các biến này.

Nếu checkpoint lớn và tần suất lưu cao, có thể tốn băng thông và dung lượng. Cần quy định retention: giữ last gần nhất, best, một số mốc lịch sử và manifest/log cần thiết; không xóa bản duy nhất đã xác minh.

## 9. Khôi phục model, optimizer, scheduler, scaler và RNG

### 9.1. Resume từ checkpoint đáng tin cậy

~~~python
import random
import numpy as np
import torch

def restore_checkpoint(
    path,
    model,
    optimizer,
    scheduler=None,
    scaler=None,
    loader_generator=None,
    sampler=None,
):
    # Chỉ load checkpoint do chính hệ thống tin cậy tạo ra.
    checkpoint = torch.load(
        path, map_location="cpu", weights_only=False
    )
    if checkpoint.get("format_version") != 1:
        raise ValueError("Unsupported checkpoint format")

    # model phải được đưa lên device trước khi tạo optimizer.
    model.load_state_dict(checkpoint["model"])
    optimizer.load_state_dict(checkpoint["optimizer"])

    if scheduler is not None:
        state = checkpoint.get("scheduler")
        if state is None:
            raise ValueError("Checkpoint has no scheduler state")
        scheduler.load_state_dict(state)

    if scaler is not None:
        state = checkpoint.get("scaler")
        if state is None:
            raise ValueError("Checkpoint has no AMP scaler state")
        scaler.load_state_dict(state)

    random.setstate(checkpoint["python_rng"])
    np.random.set_state(checkpoint["numpy_rng"])
    torch.set_rng_state(checkpoint["torch_rng"])

    cuda_rng = checkpoint.get("cuda_rng")
    if torch.cuda.is_available() and cuda_rng is not None:
        torch.cuda.set_rng_state_all(cuda_rng)

    loader_rng = checkpoint.get("loader_rng")
    if loader_generator is not None and loader_rng is not None:
        loader_generator.set_state(loader_rng)

    sampler_state = checkpoint.get("sampler_state")
    if sampler is not None and sampler_state is not None:
        sampler.load_state_dict(sampler_state)

    return {
        "epoch": checkpoint["epoch"],
        "global_step": checkpoint["global_step"],
        "best_metric": checkpoint["best_metric"],
        "bad_evaluations": checkpoint["bad_evaluations"],
        "data_manifest_hash": checkpoint["data_manifest_hash"],
        "config": checkpoint["config"],
    }
~~~

`weights_only=False` cho phép khôi phục các trạng thái Python/NumPy được lưu trong payload như ví dụ trên, nhưng **chỉ dùng với checkpoint tin cậy do hệ thống của mình tạo**. Không tải checkpoint không rõ nguồn gốc bằng chế độ cho phép unpickle object tùy ý. Với môi trường cần chia sẻ artifact không tin cậy, thiết kế format an toàn hơn (ví dụ tensor-only hoặc JSON cho metadata và tensor state riêng) và kiểm tra hash/chữ ký.

Nên kiểm tra `data_manifest_hash`, cấu hình và phiên bản model **trước khi tiếp tục**. Nếu không khớp, dừng và yêu cầu quyết định rõ ràng: đây là resume cùng run hay khởi tạo run mới từ trọng số. Không tự động tiếp tục với dataset/config khác.

### 9.2. Thứ tự khởi tạo khi restore

Một trình tự thực hành:

1. Đọc cấu hình run đã lưu và xác minh dataset version.
2. Tạo đúng kiến trúc model, đưa model lên device đích và tạo parameter groups.
3. Tạo optimizer/scheduler/scaler với cùng cấu hình từ chính các parameter trên device đó.
4. Load model state và optimizer state.
5. Load scheduler/scaler state.
6. Khôi phục RNG và sampler/DataLoader state **sau khi đã tạo các object cần thiết**, vì việc tạo object có thể tiêu thụ RNG.
7. Tiếp tục tại epoch/step kế tiếp theo quy ước checkpoint.

Nếu tạo DataLoader/iterator sau khi khôi phục RNG, thao tác tạo iterator có thể tiêu thụ RNG để khởi tạo worker. Với yêu cầu tái lập chặt, cần kiểm soát thứ tự khởi tạo và worker seeding; sampler state là một phần của hợp đồng resume.

### 9.3. Resume và warm start khác nhau

| Hành động | Khôi phục model | Khôi phục optimizer/scheduler | Ý nghĩa |
|---|---|---|---|
| **Exact/faithful resume** | Có | Có, cùng tiến độ và RNG cần thiết | Tiếp tục run đã dừng |
| **Warm start** | Có | Thường tạo mới | Bắt đầu run mới từ trọng số cũ |
| **Inference restore** | Có | Không cần | Chỉ dùng để dự đoán |
| **Fine-tuning** | Có thể có | Tạo mới hoặc theo chính sách đã định | Huấn luyện nhiệm vụ/dữ liệu mới |

Nếu đổi số lớp đầu ra, tokenizer, kích thước embedding hoặc schema dữ liệu, có thể không load được toàn bộ model state; đó là **chuyển mô hình** chứ không phải resume chính xác.

## 10. Khôi phục đúng tiến độ và tính tái lập

### 10.1. Checkpoint ở cuối epoch

Đây là lựa chọn đơn giản và đáng tin cậy cho nhiều tác vụ:

- Hoàn tất mọi batch trong epoch.
- Đánh giá validation.
- Cập nhật best metric và patience.
- Step scheduler nếu lịch được định nghĩa theo epoch.
- Lưu checkpoint `last` sau khi các trạng thái đã nhất quán.
- Bắt đầu epoch tiếp theo với sampler/lịch batch mới theo seed đã định.

Nếu tiến trình bị ngắt giữa epoch, resume từ checkpoint cuối epoch có thể phải chạy lại epoch đó. Điều này **không lặp optimizer step đã được lưu**, nhưng sẽ tốn thời gian tính lại phần chưa hoàn tất của epoch.

### 10.2. Checkpoint giữa epoch

Muốn resume tại global step, cần lưu thêm sampler permutation và offset batch. Pseudocode:

~~~python
class StatefulBatchSampler:
    def __init__(self, indices, batch_size):
        self.indices = list(indices)
        self.batch_size = batch_size
        self.epoch = 0
        self.offset = 0

    def state_dict(self):
        return {
            "indices": self.indices,
            "batch_size": self.batch_size,
            "epoch": self.epoch,
            "offset": self.offset,
        }

    def load_state_dict(self, state):
        if state["batch_size"] != self.batch_size:
            raise ValueError("Batch size changed; cannot exact-resume")
        self.indices = list(state["indices"])
        self.epoch = state["epoch"]
        self.offset = state["offset"]

    def remaining_batches(self):
        while self.offset < len(self.indices):
            start = self.offset
            end = min(start + self.batch_size, len(self.indices))
            self.offset = end
            yield self.indices[start:end]
~~~

Đây là **khung ý tưởng**, chưa phải một `Sampler`/`BatchSampler` hoàn chỉnh cho mọi DataLoader. Trong triển khai thực, cần tích hợp đúng protocol `__iter__`, `__len__`, `set_epoch`, cách tăng offset sau khi batch được tiêu thụ và cách xử lý worker prefetch. Không cập nhật offset quá sớm khi DataLoader mới chỉ prefetch batch nhưng optimizer chưa xử lý xong.

Đặc biệt, DataLoader nhiều worker có thể đã lấy trước nhiều batch. Để resume chính xác, trạng thái sampler cần phản ánh **batch đã được train step hoàn tất**, không chỉ batch đã được worker đọc. Với pipeline có augmentation ngẫu nhiên trong worker, còn cần tái lập RNG từng worker hoặc thiết kế augmentation xác định theo `(sample_id, epoch, transform_id)`.

### 10.3. Những yếu tố cản trở bitwise reproducibility

Ngay cả khi lưu mọi RNG state, kết quả có thể không bitwise giống trên lần chạy tiếp theo vì:

- Kernel GPU không deterministic hoặc thứ tự phép cộng song song thay đổi.
- Phiên bản CUDA/cuDNN/PyTorch hoặc driver khác.
- Worker DataLoader, prefetch và scheduling khác nhau.
- Distributed all-reduce có thứ tự/partition khác.
- Mixed precision và kernel fused có thể thay đổi rounding.
- Dataset file bị cập nhật mà manifest không phát hiện.

Vì thế nên phân biệt:

1. **Resume đúng về trạng thái logic:** model/optimizer/scheduler/step/dataset/config được khôi phục.
2. **Reproducibility thống kê:** kết quả gần nhau trong sai số/biến thiên chấp nhận được.
3. **Bitwise reproducibility:** mọi tensor/kết quả giống từng bit; yêu cầu cao và phụ thuộc môi trường.

Không tuyên bố “resume chính xác tuyệt đối” nếu chưa kiểm chứng các điều kiện của cấp độ thứ ba.

## 11. Khôi phục khi có gián đoạn hệ thống

### 11.1. Preemption hoặc hết thời gian chạy

Với môi trường cloud/cluster có thể thu hồi tiến trình, nên:

- Lưu checkpoint định kỳ theo thời gian hoặc số optimizer steps.
- Đặt checkpoint gần nhất trên storage còn tồn tại sau khi worker bị thu hồi.
- Khi nhận tín hiệu dừng, đặt cờ yêu cầu dừng và lưu ở **ranh giới an toàn** sau optimizer step.
- Dành đủ thời gian cho serialize, upload và xác minh checkpoint.
- Không thực hiện thao tác ghi phức tạp trực tiếp trong signal handler; handler chỉ nên báo cờ cho vòng train xử lý.

Khoảng cách giữa hai checkpoint quyết định lượng công việc có thể mất. Lưu quá thưa làm tăng thời gian chạy lại; lưu quá dày làm tăng I/O và có thể trở thành nút thắt.

### 11.2. Lỗi storage hoặc checkpoint không đọc được

Quy trình:

1. Giữ nguyên checkpoint lỗi để điều tra, không ghi đè ngay.
2. Kiểm tra file size, thời gian tạo, checksum và lỗi upload.
3. Thử bản checkpoint trước đó đã xác minh.
4. Kiểm tra version format và tương thích code/model.
5. Nếu phải warm start từ `best`, tạo **run ID mới** và ghi rõ mất optimizer/scheduler/RNG state.

Không thử load liên tục các file không rõ nguồn gốc hoặc sửa bytes checkpoint bằng tay.

### 11.3. Worker chết trong DataLoader

Nếu worker bị chết:

- Tái hiện với `num_workers=0` để phân biệt lỗi decode/schema với lỗi multiprocessing.
- Kiểm tra memory leak, file handle, timeout, deadlock, thư viện decode không an toàn trong worker.
- Giảm worker/prefetch để kiểm tra áp lực RAM và số file descriptor.
- Bảo đảm Dataset không giữ connection/file handle dùng chung không an toàn qua fork/spawn.
- Không khởi động lại vô hạn mà không ghi sample ID và stack trace.

## 12. Huấn luyện phân tán và checkpoint theo rank

Với DistributedDataParallel (DDP), các replica thường đồng bộ gradient nhưng mỗi rank có RNG, sampler và worker state riêng. Một chiến lược phổ biến:

1. Tất cả rank hoàn thành cùng optimizer step và đồng bộ tại điểm phù hợp.
2. Rank được chỉ định (thường rank 0) ghi model/optimizer checkpoint chung nếu trạng thái đã được đồng bộ và API cho phép.
3. Mỗi rank lưu RNG/sampler state riêng nếu cần resume sát trạng thái.
4. Khi khôi phục, mọi rank đọc/nhận checkpoint đúng cách và thiết lập sampler epoch/rank tương ứng.
5. Đồng bộ trước khi tiếp tục huấn luyện để tránh rank chạy với state khác nhau.

Với Fully Sharded Data Parallel (FSDP), ZeRO hoặc optimizer state sharding, không thể mặc định rank 0 có toàn bộ state. Dùng **state-dict/checkpoint API được thiết kế cho chiến lược sharding và phiên bản framework**; lưu cấu hình world size, shard metadata và chính sách resharding.

Không để mọi rank cùng gọi `torch.save` vào một đường dẫn chung. Việc ghi đồng thời có thể làm hỏng checkpoint hoặc tạo file không xác định.

### 12.1. Lỗi một rank phải được phối hợp

Nếu một rank gặp OOM hoặc lỗi dữ liệu mà các rank khác tiếp tục collective, toàn job có thể treo. Cần cơ chế truyền lỗi và dừng đồng bộ theo framework/orchestrator. Log tối thiểu gồm rank, worker, sample IDs, step, batch shape và lỗi gốc.

Với dữ liệu sharded, manifest và quarantine phải xác định được **toàn cục**; cùng một sample không được âm thầm bị loại ở một rank nhưng vẫn tồn tại ở rank khác trong cùng một run nếu điều đó phá tính nhất quán của batch/distributed sampler.

## 13. Theo dõi sức khỏe dữ liệu và run

### 13.1. Metric dữ liệu

| Metric | Cách hiểu |
|---|---|
| `records_scanned` | Tổng số bản ghi đã kiểm tra |
| `records_valid` | Số mẫu qua validation |
| `records_quarantined` | Số mẫu bị cách ly |
| `bad_rate` | Tỷ lệ mẫu không hợp lệ |
| `decode_error_rate` | Tỷ lệ lỗi giải mã theo modality |
| `missing_feature_rate` | Tỷ lệ thiếu trường/feature |
| `duplicate_rate` | Tỷ lệ bản ghi trùng theo khóa quy định |
| `label_distribution` | Phân bố lớp sau kiểm tra |
| `errors_by_source` | Lỗi theo camera, thiết bị, người gửi, partition hoặc thời gian |
| `manifest_hash` | Dấu vân tay phiên bản dữ liệu đã dùng |

Metric dữ liệu nên được lưu cùng run, không chỉ ở log console. Nếu `bad_rate` tăng đột biến so với phiên bản trước, có thể dừng run và điều tra thay vì tiếp tục.

### 13.2. Metric huấn luyện và checkpoint

Ghi tối thiểu:

- `run_id`, model/config version, dataset version/hash, code commit.
- Epoch, global optimizer step, số mẫu/token/node đã xử lý.
- Train/validation task loss và metric theo lịch cố định.
- Learning rate, weight decay, batch size, precision, gradient norm nếu có.
- Thời điểm và đường dẫn checkpoint last/best, checksum và kích thước.
- Lỗi/retry/quarantine, thời gian I/O, DataLoader wait, GPU memory và thời gian step.
- Lý do kết thúc: `completed`, `early_stopped`, `preempted`, `OOM`, `data_error`, `numerical_error` hoặc `manual_stop`.

**Run log phải cho phép trả lời:** checkpoint này dùng phiên bản dữ liệu nào, được train đến step nào, optimizer đang ở trạng thái nào, có bao nhiêu mẫu bị cách ly và vì sao run kết thúc?

## 14. Tình huống thực hành: phục hồi run phân loại sản phẩm lỗi

Giả sử một hệ thống có dữ kiện minh họa:

| Thuộc tính | Giá trị giả định |
|---|---:|
| Phiên bản dữ liệu | `product-inspection-v3` |
| Tổng bản ghi trong manifest | 120.000 |
| Bản ghi qua preflight | 119.760 |
| Bản ghi cần cách ly | 240 |
| Số lớp | 2: đạt (0), lỗi (1) |
| Tập train sau split | 95.808 |
| Tập validation | 11.976 |
| Tập test | 11.976 |
| Batch size | 64 |
| Optimizer | AdamW |
| Lưu recovery checkpoint | Mỗi 500 optimizer steps |

Các con số này là **tình huống giả định để luyện quy trình**, không phải dữ liệu đo từ một hệ thống thực. Tỷ lệ cách ly chung là:

\[
\frac{240}{120\,000}=0{,}002=0{,}2\%.
\]

Nhóm còn phải xem phân bố 240 mẫu theo lớp, camera và thời gian. Nếu 180/240 mẫu lỗi đến từ camera dùng cho lớp lỗi hiếm, tỷ lệ tổng 0,2% có thể che giấu thiên lệch nghiêm trọng.

### 14.1. Lỗi dữ liệu trong epoch

Ở optimizer step 1.350, DataLoader báo không decode được `unit-000184`.

Quy trình:

1. Dừng run và ghi batch/sample ID, đường dẫn tương đối, checksum, decoder version và stack trace.
2. Kiểm tra file gốc. Nếu lỗi decode xác định, ghi vào quarantine manifest; không retry vô hạn.
3. Xác định sample thuộc split nào và lớp nào; tính lại tỷ lệ lỗi theo nhóm.
4. Tạo manifest dataset version mới hoặc xác nhận run tiếp tục với manifest đã cố định và danh sách mẫu bị loại theo policy.
5. Nếu thay đổi tập train, đây là thay đổi dữ liệu có ảnh hưởng kết quả; nên tạo run mới hoặc ghi rõ resume có chủ đích và không so trực tiếp như cùng dataset.

### 14.2. OOM sau checkpoint step 1.000

Giả sử run đã lưu `last.pt` tại step 1.000 và OOM ở step 1.350:

1. Không cập nhật optimizer với batch gây OOM.
2. Dừng tiến trình lỗi, ghi shape ảnh/batch, dtype, GPU memory và step.
3. Xác minh `last.pt` có checksum và load thử trong môi trường tương thích.
4. Khôi phục model, optimizer, scheduler, scaler và RNG từ step 1.000.
5. Nếu giảm batch size từ 64 xuống 32, quyết định đây là **cấu hình run mới** hoặc thay đổi có version; nếu muốn giữ effective batch gần 64, cân nhắc accumulation 2 microbatch và điều chỉnh quy tắc loss/clipping.
6. Ghi rõ 350 step sau checkpoint có thể phải chạy lại; không tính chúng là công việc đã hoàn thành.

### 14.3. Máy chủ bị thu hồi sau step 2.400

Nếu checkpoint gần nhất ở step 2.000:

- Khôi phục từ checkpoint 2.000.
- Xác minh data manifest và config hash khớp.
- Tiếp tục từ step kế tiếp theo chính sách checkpoint.
- Ghi lại khoảng 400 step phải chạy lại.
- Sau khi hoàn thành, so sánh validation metric và log với run trước; nếu môi trường/phần cứng thay đổi, ghi giới hạn reproducibility.

### 14.4. Checklist kết thúc tình huống

| Câu hỏi | Trạng thái cần xác nhận |
|---|---|
| Sample ID lỗi đã được ghi? | Có |
| Quarantine có lý do/checksum/split? | Có |
| Manifest dữ liệu đã version hóa? | Có |
| Checkpoint step 1.000 load được? | Có |
| Optimizer/scheduler/scaler/RNG được khôi phục? | Có |
| Thay batch size có được ghi thành thay đổi config? | Có |
| Run ID và lý do resume có được ghi? | Có |
| Test set chưa tham gia quyết định xử lý? | Có |

## 15. Fault injection: kiểm tra khả năng phục hồi trước khi vận hành

Một quy trình chỉ được xem là đáng tin cậy sau khi đã **thử cố ý gây lỗi** trong môi trường kiểm thử.

| Ca kiểm thử | Cách mô phỏng | Kết quả mong đợi |
|---|---|---|
| File ảnh hỏng | Thay một fixture bằng file bytes không hợp lệ | Lỗi gắn sample ID; quarantine được ghi; không crash không kiểm soát |
| Thiếu file | Đổi path của một sample sang file không tồn tại | Phân biệt not-found với timeout; không retry vô hạn |
| Nhãn ngoài miền | Đặt label = 7 cho tác vụ nhị phân | Preflight fail trước train hoặc cách ly theo policy |
| Feature `NaN` | Đưa một giá trị `NaN` vào tensor | Validator/loss check phát hiện và ghi batch ID |
| Worker lỗi | Tạo Dataset fixture phát sinh exception | Traceback có sample ID; có thể tái hiện với `num_workers=0` |
| OOM giả lập | Giảm giới hạn memory trong test hoặc ném exception có kiểm soát | Không optimizer step dở; resume từ checkpoint gần nhất |
| Ngắt khi ghi checkpoint | Kết thúc tiến trình khi đang ghi file tạm | Bản checkpoint chính thức cũ vẫn load được; file tạm không được coi là hợp lệ |
| Resume | Dừng sau một mốc, khôi phục và chạy tiếp | Step/epoch, model/optimizer state và metric nhất quán trong mức deterministic đã đặt |
| Manifest đổi | Sửa hash hoặc dataset version | Resume bị chặn hoặc yêu cầu quyết định rõ ràng |
| Early stopping | Dừng sau nhiều lần validation không cải thiện | Patience và best checkpoint được khôi phục đúng |

### 15.1. So sánh run liên tục và run bị ngắt rồi resume

Để kiểm tra logic checkpoint:

1. Chạy A liên tục đến \(S\) optimizer steps.
2. Chạy B đến \(K<S\), lưu checkpoint, kết thúc tiến trình.
3. Khởi động lại B, load đầy đủ trạng thái và chạy đến \(S\).
4. So sánh global step, model state, optimizer state, learning rate, metric và batch sequence.
5. Nếu yêu cầu bitwise reproducibility, chạy trên môi trường hỗ trợ deterministic và xác minh từng tensor; nếu không, định nghĩa tolerance/metric phù hợp.

Nếu B bị lệch ngay sau resume, kiểm tra thứ tự khôi phục RNG, DataLoader iterator, sampler offset, scheduler step và AMP scaler. Không chỉ so sánh trọng số cuối vì hai run có thể vô tình dùng batch khác nhau.

### 15.2. Kiểm thử checkpoint bị ghi dở

Trong môi trường test, có thể mô phỏng bằng cách ghi một file tạm không hoàn chỉnh nhưng **không thay thế file chính thức**, sau đó xác minh checkpoint cũ vẫn load được. Kiểm tra thêm:

- File chính thức có checksum đã ghi trong manifest.
- Payload có `format_version` hỗ trợ.
- Model state load được vào đúng kiến trúc.
- Optimizer/scheduler/scaler state tương thích.
- Data manifest hash và config hash khớp.

Không thử nghiệm bằng cách làm hỏng checkpoint duy nhất của run thật.

## 16. Runbook xử lý sự cố trong một tác vụ huấn luyện

Khi run dừng bất thường, thực hiện theo thứ tự:

1. **Đóng băng bằng chứng:** lưu log, run ID, step, rank, sample ID, exception và thông tin môi trường.
2. **Phân loại lỗi:** dữ liệu, DataLoader, forward/loss, gradient, optimizer, storage hay hạ tầng.
3. **Xác định phạm vi ảnh hưởng:** một mẫu, một batch, một worker, một rank hay toàn run.
4. **Bảo vệ checkpoint:** không ghi đè last/best; xác minh bản gần nhất bằng hash và thử load.
5. **Quyết định retry/sửa/quarantine/dừng:** theo loại lỗi; ghi người/quy trình phê duyệt nếu thay dữ liệu.
6. **Xác minh điều kiện resume:** code/config/dataset/optimizer/scheduler/precision/world size.
7. **Khôi phục:** tạo object đúng cấu hình, load checkpoint và trạng thái RNG/sampler; tiếp tục ở ranh giới an toàn.
8. **Kiểm tra sau resume:** so batch ID, global step, learning rate, loss và trạng thái checkpoint.
9. **Ghi nhận run:** thời điểm gián đoạn, số step phải chạy lại, dữ liệu bị cách ly và thay đổi config.
10. **Đánh giá cuối:** dùng validation để chọn; test chỉ đánh giá sau khi lựa chọn đã khóa.

### 16.1. Bảng quyết định nhanh

| Lỗi | Retry? | Quarantine? | Resume? |
|---|---|---|---|
| Timeout đọc object storage | Có, giới hạn | Không nếu đọc lại thành công | Tiếp tục nếu chưa thay đổi trạng thái train |
| File hỏng xác định | Không lặp vô hạn | Có, theo policy | Chỉ sau khi xác định manifest/run tiếp theo |
| Schema/label sai | Không | Có hoặc dừng chờ sửa | Dùng dataset version được xác nhận |
| DataLoader worker chết | Tùy nguyên nhân | Không mặc định | Sau khi tái hiện/sửa lỗi và xác minh checkpoint |
| Loss/gradient `NaN` | Không bỏ batch tự động | Chỉ khi chứng minh do mẫu dữ liệu | Sau khi xác định nguyên nhân và checkpoint an toàn |
| CUDA OOM | Không lặp cùng cấu hình vô hạn | Không | Có, nếu batch/config mới được ghi nhận |
| Preemption/mất máy | Không | Không | Có, từ last checkpoint đã xác minh |
| Checkpoint không load được | Không ghi đè | Không | Dùng bản trước; nếu warm start phải tạo run mới |

## 17. Bài tập thực hành và lời giải tự đối chiếu

Các dữ kiện dưới đây là tình huống giả định độc lập. Hãy tự xác định chính sách trước khi xem gợi ý.

### Bài 1 — Tính tỷ lệ mẫu bị cách ly

Một manifest có 80.000 mẫu; preflight phát hiện 120 file ảnh hỏng và 40 nhãn không hợp lệ. Nếu hai nhóm không trùng nhau, tỷ lệ mẫu không hợp lệ là bao nhiêu? Vì sao cần báo theo lớp/camera chứ không chỉ tỷ lệ tổng?

### Bài 2 — Phân biệt lỗi có thể retry

Phân loại các lỗi sau thành deterministic data error, transient I/O error, programming error hoặc resource error:

- A. Object storage timeout.
- B. Ảnh có bytes bị cắt cụt, decode thất bại lặp lại.
- C. `IndexError` do code truy cập `features[12]` trong tensor chỉ có 8 phần tử.
- D. CUDA out of memory khi batch size quá lớn.

Nêu phản ứng phù hợp cho từng lỗi.

### Bài 3 — Trạng thái cần lưu

Một run dùng AdamW, cosine scheduler, AMP GradScaler và DataLoader shuffle. Nếu chỉ lưu `model.state_dict()`, hãy liệt kê ít nhất năm trạng thái bị thiếu có thể khiến resume không còn tương đương.

### Bài 4 — Checkpoint ở step nào?

Một optimizer step gồm 4 microbatch gradient accumulation. Tiến trình bị ngắt sau khi backward xong microbatch thứ 3 nhưng trước microbatch thứ 4. Nếu checkpoint chỉ lưu model/optimizer state từ trước step này, resume an toàn theo cách nào? Vì sao không được coi ba microbatch đó là một optimizer step đã hoàn tất?

### Bài 5 — Early stopping sau resume

Trước gián đoạn, validation loss tốt nhất là 0,32 ở epoch 20; patience = 8; đã có 6 lần đánh giá liên tiếp không cải thiện ở epoch 26. Nếu chỉ khôi phục model/optimizer mà không khôi phục `best_metric` và `bad_evaluations`, chuyện gì có thể xảy ra?

### Bài 6 — Data leakage khi sửa dữ liệu

Nhóm phát hiện 50 ảnh lỗi và quyết định thay bằng ảnh mới. Một số ảnh thay thế được thu sau thời điểm chia test. Cần kiểm tra những gì trước khi cập nhật dataset và chạy lại?

### Bài 7 — Kiểm thử resume

Thiết kế một phép thử để xác minh run liên tục 100 optimizer steps và run dừng tại step 60 rồi resume đến step 100 là tương đương. Nêu các trạng thái và điều kiện cần kiểm soát.

### Lời giải tự đối chiếu

**Bài 1.** Có 160 mẫu lỗi nếu hai nhóm không trùng. Tỷ lệ \(160/80.000=0{,}002=0{,}2\%\). Báo theo lớp/camera để phát hiện lỗi tập trung ở lớp hiếm hoặc nguồn dữ liệu cụ thể; tỷ lệ tổng có thể che giấu thiên lệch.

**Bài 2.**

- A: transient I/O error — retry có giới hạn, backoff và jitter.
- B: deterministic data error — quarantine, kiểm tra bản gốc/checksum, không retry vô hạn.
- C: programming error — dừng, sửa logic index và viết test.
- D: resource error — giảm/tổ chức lại batch, kiểm tra memory/graph; nếu đổi cấu hình phải ghi run mới hoặc resume có kiểm soát.

**Bài 3.** Thiếu optimizer state (moment AdamW), scheduler state (vị trí cosine), GradScaler state, epoch/global step, RNG Python/NumPy/PyTorch/CUDA, DataLoader generator/sampler state, best metric/patience, dataset manifest hash và training config.

**Bài 4.** Khôi phục checkpoint của optimizer step trước đó, xóa gradient dở dang và chạy lại **cả bốn microbatch** theo cùng lịch. Ba microbatch mới chỉ tạo gradient chưa được cập nhật tham số; nếu không lưu đầy đủ gradient accumulation và vị trí batch, không thể coi đó là step đã hoàn thành.

**Bài 5.** Nếu reset bộ đếm, early stopping có thể chạy lâu hơn quy định; nếu reset best metric, checkpoint tốt nhất cũ có thể bị mất và mô hình kém hơn được chọn. Cần lưu/khôi phục `best_metric`, `bad_evaluations`, checkpoint best và lịch validation.

**Bài 6.** Xác minh nguồn, sample ID, thời điểm thu, nhãn, checksum, quyền sử dụng, split và nguy cơ cùng đối tượng xuất hiện ở train/test. Nếu ảnh thay thế mang thông tin sau thời điểm dự báo hoặc từ cùng sản phẩm test, có thể tạo leakage. Tạo dataset version mới, ghi audit và chạy lại toàn bộ kiểm tra.

**Bài 7.** Dùng cùng code, dataset manifest, model init, batch schedule, optimizer, scheduler, AMP, seed và backend deterministic nếu yêu cầu. A chạy liên tục 100 step; B chạy 60 step, checkpoint nguyên tử, dừng tiến trình và restore mọi state rồi chạy 40 step. So sánh batch ID theo step, LR, scaler, optimizer state, global step, model tensor và metric. Nếu không deterministic, định nghĩa tolerance và so sánh kết quả thống kê.

## 18. Checklist trước khi chạy và trước khi resume

### Trước khi huấn luyện

- [ ] Dataset manifest có version/hash và sample ID ổn định.
- [ ] Schema, shape, dtype, nhãn, đơn vị và miền giá trị được xác định.
- [ ] Preflight đã kiểm tra file, decode, duplicate, missing và phân bố lỗi.
- [ ] Quarantine manifest ghi rõ lý do và không phá hủy dữ liệu gốc.
- [ ] Train/validation/test được chia tránh rò rỉ theo nhóm/thời gian.
- [ ] DataLoader có cách gắn sample ID vào lỗi và chế độ debug `num_workers=0`.
- [ ] Retry chỉ áp dụng cho lỗi transient, có giới hạn.
- [ ] Run config, code version, optimizer, precision và seed được lưu.

### Trước khi resume

- [ ] Checkpoint `last` có file size/hash và load thử thành công.
- [ ] Format version và model architecture tương thích.
- [ ] Dataset manifest hash và config khớp run gốc.
- [ ] Model, optimizer, scheduler và GradScaler state được khôi phục.
- [ ] Epoch/global step, best metric và patience được khôi phục.
- [ ] RNG, DataLoader generator và sampler state được xử lý theo mức reproducibility yêu cầu.
- [ ] Batch size, world size, dtype và optimizer không đổi ngoài chủ đích.
- [ ] Không có gradient dở dang hoặc optimizer step bị lặp.
- [ ] Lý do gián đoạn và số bước phải chạy lại được ghi.
- [ ] Sau resume, batch ID, learning rate và metric được kiểm tra tại vài bước đầu.

**Ghi nhớ:** quản lý lỗi dữ liệu bắt đầu từ hợp đồng và manifest có thể kiểm toán; khôi phục huấn luyện cần nhiều hơn trọng số mô hình. Hãy phân biệt lỗi dữ liệu xác định với lỗi I/O tạm thời, không bỏ mẫu hoặc batch một cách im lặng, lưu checkpoint nguyên tử sau ranh giới cập nhật an toàn và khôi phục đầy đủ optimizer, scheduler, scaler, RNG, sampler cùng phiên bản dữ liệu. Một run chỉ thực sự có thể tiếp tục đáng tin cậy khi **biết nó đã học trên dữ liệu nào, đã hoàn tất bước nào và đang giữ trạng thái tối ưu nào**.
