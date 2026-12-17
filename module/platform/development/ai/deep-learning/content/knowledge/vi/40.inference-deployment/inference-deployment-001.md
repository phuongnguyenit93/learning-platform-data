# Đóng gói mô hình cùng tiền xử lý, hậu xử lý và cấu hình

## 1. Vì sao phải đóng gói cả pipeline suy luận?

Một mô hình đã huấn luyện chỉ là một thành phần của hệ thống dự đoán. Để biến input thực tế thành kết quả có thể sử dụng, hệ thống còn cần giải mã dữ liệu, tiền xử lý, cấu hình kiến trúc, weights, hậu xử lý và quy tắc diễn giải đầu ra. Nếu chỉ chuyển file weights sang môi trường triển khai, model có thể chạy được nhưng cho kết quả sai vì preprocessing hoặc label mapping không khớp lúc huấn luyện.

Ví dụ, một image classifier được huấn luyện với ảnh RGB, resize cạnh ngắn lên 256, center crop 224 × 224 và chuẩn hóa theo mean/std cố định. Nếu service triển khai đọc ảnh BGR, resize trực tiếp thành 224 × 224 hoặc bỏ chuẩn hóa, đầu ra vẫn có shape hợp lệ nhưng phân phối input đã thay đổi. Tương tự, một mô hình văn bản có thể cho kết quả sai nếu tokenizer, vocabulary hoặc quy tắc truncation khác với lúc train.

Vì vậy, đơn vị bàn giao nên là **inference bundle**: một gói có phiên bản chứa model artifact và toàn bộ thành phần cần thiết để thực thi hợp đồng input/output. Bundle phải đủ thông tin để một runtime khác nạp mô hình, xử lý input và diễn giải output theo cùng quy tắc.

Trong chương **Triển khai suy luận** của module **AI_DEEP_LEARNING**, bài học này tập trung vào đóng gói mô hình cùng tiền xử lý, hậu xử lý và cấu hình. Module hướng đến thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc:** Weights, kiến trúc, preprocessing, postprocessing, label mapping và runtime configuration tạo thành một đơn vị triển khai thống nhất. Thay đổi một thành phần có thể làm thay đổi ý nghĩa dự đoán dù file weights không đổi.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

- Xác định các thành phần cần có trong một inference bundle.
- Thiết kế cấu trúc thư mục và manifest có version.
- Mô tả input/output contract và cấu hình preprocessing/postprocessing.
- Giữ nhất quán giữa pipeline huấn luyện và pipeline suy luận.
- Nạp model weights an toàn và kiểm tra tính toàn vẹn của artifact.
- Viết loader và inference wrapper bằng PyTorch.
- Quản lý label mapping, thresholds, tokenizer và modality-specific assets.
- Kiểm thử correctness, compatibility, performance và edge cases trước phát hành.
- Triển khai artifact theo version, rollback và theo dõi model/data drift.

## 2. Pipeline suy luận và ranh giới trách nhiệm

### 2.1. Luồng xử lý

Một pipeline phân loại thường gồm:

1. Nhận request và xác thực input schema.
2. Decode input và kiểm tra kích thước/định dạng.
3. Preprocess thành tensor theo đúng training contract.
4. Nạp model đã khởi tạo với đúng architecture/configuration.
5. Chạy forward trong inference mode.
6. Postprocess logits/probabilities thành kết quả ứng dụng.
7. Áp dụng threshold, calibration, top-k hoặc business rules.
8. Trả response theo output schema đã công bố.

### 2.2. Tách model khỏi pipeline

Model thường nhận tensors đã chuẩn hóa và trả logits hoặc predictions thô. Preprocessing chuyển dữ liệu ngoài đời sang tensor đúng shape, dtype, channel order, sampling rate hoặc token IDs. Postprocessing chuyển output thô thành quyết định có ý nghĩa, ví dụ class name, bounding boxes trên ảnh gốc, transcript hoặc forecast theo đơn vị thực tế.

Việc tách thành phần giúp kiểm thử từng phần và tái sử dụng model trong nhiều runtime. Tuy nhiên, ranh giới phải rõ: nếu resize/crop đã nằm trong exported model thì service không được lặp lại cùng bước đó bên ngoài.

### 2.3. Input/output contract

Contract nên ghi:

- Input modality và encoding.
- Shape, layout, dtype, range và đơn vị.
- Quy tắc missing values, padding và truncation.
- Batch behavior và giới hạn kích thước.
- Output tensor names, shapes, class order hoặc units.
- Postprocessing và decision thresholds.
- Error responses và hành vi khi input không hợp lệ.

Ví dụ image classifier nhận một ảnh RGB đã decode và trả danh sách class scores cùng nhãn top-1. Nếu service nhận URL hoặc file bytes, việc tải/giải mã ảnh là một phần của request adapter và phải có timeout, giới hạn kích thước cũng như kiểm tra định dạng.

## 3. Cấu trúc inference bundle

Một cấu trúc đơn giản có thể là:

```text
image-classifier-v1/
├── manifest.json
├── config.json
├── weights.pt
├── labels.json
├── model.py
├── preprocess.py
├── postprocess.py
├── inference.py
├── requirements-lock.txt
└── tests/
    ├── golden_inputs/
    └── expected_outputs.json
```

Vai trò từng file:

| Thành phần | Nội dung |
| --- | --- |
| manifest.json | Artifact ID/version, checksum, framework/runtime và schema version |
| config.json | Architecture arguments, preprocessing, postprocessing và limits |
| weights.pt | State dictionary hoặc weights artifact |
| labels.json | Danh sách nhãn theo đúng index của output |
| model.py | Factory/định nghĩa kiến trúc tương ứng |
| preprocess.py | Decode và transform input |
| postprocess.py | Chuyển logits thành kết quả ứng dụng |
| inference.py | Loader và API suy luận thống nhất |
| requirements-lock.txt | Phiên bản dependencies đã khóa |
| tests/ | Golden samples và expected outputs |

Không phải dự án nào cũng cần từng file riêng. Với mô hình đã export thành một artifact độc lập, một số logic có thể nằm trong graph; manifest vẫn cần mô tả contract và runtime dependencies.

## 4. Manifest và cấu hình có phiên bản

### 4.1. Manifest

Manifest mô tả danh tính và tính toàn vẹn của bundle, không nên chứa secrets hoặc thông tin môi trường nhạy cảm. Ví dụ:

```json
{
  "artifact_id": "product-image-classifier",
  "artifact_version": "1.2.0",
  "schema_version": 1,
  "framework": "pytorch",
  "framework_version": "2.x",
  "architecture": "resnet18",
  "weights_file": "weights.pt",
  "weights_sha256": "REPLACE_WITH_REAL_SHA256",
  "config_file": "config.json",
  "labels_file": "labels.json",
  "model_code_version": "git-commit-or-package-version",
  "created_utc": "2026-01-15T00:00:00Z"
}
```

Các giá trị trên là ví dụ cấu trúc, không phải checksum hay phiên bản artifact có thật. Khi build bundle, phải ghi giá trị thực và không để placeholder trong artifact phát hành.

### 4.2. Model configuration

Config nên chứa những tham số ảnh hưởng đến cách dựng model và cách diễn giải input/output:

```json
{
  "model": {
    "architecture": "resnet18",
    "num_classes": 3
  },
  "input": {
    "modality": "image",
    "encoding": "jpeg-or-png",
    "color_space": "RGB",
    "layout": "CHW",
    "dtype": "float32",
    "batch_limit": 32
  },
  "preprocessing": {
    "resize_shorter": 256,
    "crop_size": [224, 224],
    "interpolation": "bilinear",
    "scale_uint8_to_unit": true,
    "mean": [0.485, 0.456, 0.406],
    "std": [0.229, 0.224, 0.225]
  },
  "postprocessing": {
    "activation": "softmax",
    "top_k": 3,
    "minimum_confidence": 0.55
  }
}
```

Config phải được validate trước khi model nhận request. Không âm thầm thay default khi thiếu trường quan trọng vì điều đó có thể tạo pipeline khác với pipeline đã đánh giá.

### 4.3. Schema version và backward compatibility

Khi cấu trúc config thay đổi, tăng schema version và cung cấp migration rõ ràng nếu cần hỗ trợ bundle cũ. Runtime nên từ chối schema version không hỗ trợ với thông báo cụ thể thay vì tự đoán cách diễn giải.

## 5. Giữ preprocessing nhất quán với huấn luyện

### 5.1. Vì sao preprocessing là một phần của model?

Model chỉ học trên phân phối input được tạo bởi training pipeline. Các thay đổi tưởng nhỏ có thể làm thay đổi phân phối:

- RGB so với BGR.
- Resize giữ tỷ lệ so với resize méo ảnh.
- Center crop so với random crop.
- Pixel range [0,1] so với [0,255].
- Mean/std normalization.
- Sample rate, channel count và audio normalization.
- Tokenizer version, vocabulary và special tokens.
- Timezone, resampling và missing-value imputation.
- Node/edge ordering và feature normalization trong graph.

Inference preprocessing phải tái tạo deterministic phần transform cần dùng ở deployment. Random augmentation dành cho training thường không được bật ở inference, trừ khi hệ thống có thiết kế test-time augmentation rõ ràng.

### 5.2. Lưu tham số, không chỉ tên transform

Ghi cụ thể interpolation mode, resize/crop dimensions, padding policy, normalization values, tokenizer revision, max sequence length, sample rate và feature extraction parameters. Chỉ ghi “ImageNet preprocessing” là chưa đủ để tái lập chính xác.

### 5.3. Tiền xử lý trong hay ngoài graph?

Có thể đặt preprocessing trong exported graph nếu operators được hỗ trợ và điều đó giúp runtime đơn giản hơn. Có thể để decode/tokenization bên ngoài khi phụ thuộc thư viện chuyên biệt hoặc input không phải tensor. Trong cả hai trường hợp, contract phải chỉ rõ component nào thực hiện mỗi bước để tránh thiếu hoặc lặp transform.

## 6. Postprocessing và quy tắc quyết định

### 6.1. Logits, probabilities và labels

Với classification, model thường trả logits \(z\). Softmax tạo phân phối xác suất:

\[
p_c=\frac{\exp(z_c)}{\sum_j\exp(z_j)}.
\]

Chỉ số top-1 là:

\[
\hat c=\arg\max_c p_c.
\]

Label mapping phải khớp đúng thứ tự class index được dùng khi train. Không sắp xếp lại labels theo alphabet nếu output head được huấn luyện với class-to-index mapping khác.

### 6.2. Threshold và abstention

Top-1 class không phải lúc nào cũng nên được trả như một quyết định chắc chắn. Có thể đặt minimum confidence hoặc per-class thresholds; nếu không đạt, trả trạng thái review/unknown. Threshold phải được chọn trên validation/calibration data theo chi phí false positive và false negative, sau đó khóa trong artifact version.

### 6.3. Calibration

Nếu output probabilities được dùng để ước lượng rủi ro, có thể đóng gói temperature hoặc calibrator đã fit cùng version. Calibrator cần đúng model checkpoint và đúng output logits. Không fit calibrator trên test data hoặc thay đổi threshold tùy tiện sau khi phát hành.

### 6.4. Detection và segmentation

Detection postprocessing có thể gồm confidence filtering, non-maximum suppression (NMS), chuyển tọa độ về ảnh gốc và map class IDs. Segmentation có thể cần argmax, threshold từng class, resize mask về kích thước gốc và chuyển class IDs thành labels. Những tham số như IoU threshold, score threshold và coordinate convention phải nằm trong config.

### 6.5. Regression và forecasting

Regression có thể cần inverse scaling để đổi output về đơn vị gốc. Forecasting có thể cần ghép dự báo theo horizon, chuyển đơn vị, tạo prediction intervals và áp dụng business constraints. Phải lưu scaler parameters và horizon ordering; không fit lại scaler trên từng request.

## 7. Đóng gói weights và kiến trúc

### 7.1. State dictionary và model definition

Một state dictionary lưu tensors của parameters/buffers, nhưng không tự mô tả đầy đủ kiến trúc Python. Runtime cần đúng model factory và đúng arguments để khởi tạo module có keys/shapes tương thích trước khi load weights.

Nên lưu:

- Architecture identifier và version.
- Model constructor arguments.
- State dictionary.
- Label mapping.
- Framework/runtime compatibility.
- Training code/package revision.

### 7.2. Ví dụ lưu weights

```python
import torch


model.eval()
torch.save(model.state_dict(), "weights.pt")
```

State dictionary chỉ chứa tensors và buffers của model. Không cần serialize toàn bộ Python model object để tái tạo kiến trúc.

### 7.3. Nạp weights

```python
import torch
from torchvision.models import resnet18


def build_model(num_classes):
    return resnet18(weights=None, num_classes=num_classes)


device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = build_model(num_classes=3)
state_dict = torch.load(
    "weights.pt",
    map_location="cpu",
    weights_only=True,
)
model.load_state_dict(state_dict, strict=True)
model.to(device)
model.eval()
```

Chỉ nạp artifacts từ nguồn đáng tin cậy và dùng cơ chế load an toàn phù hợp phiên bản PyTorch. Với weights-only state dictionaries, tham số weights_only=True giảm rủi ro từ deserialization tùy ý so với nạp một Python object tùy ý. Có thể dùng định dạng tensor-only như safetensors nếu hệ sinh thái hỗ trợ.

### 7.4. Strict loading

Giữ strict=True trong quy trình phát hành để phát hiện missing/unexpected keys. Không bỏ qua lỗi load để “cho chạy được”; mismatch có thể khiến một phần model dùng random initialization hoặc sai kiến trúc.

## 8. PyTorch: loader cho inference bundle

### 8.1. Kiểm tra checksum

Checksum giúp phát hiện weights bị thay đổi hoặc hỏng trong quá trình lưu/chuyển giao:

```python
import hashlib
from pathlib import Path


def sha256_file(path, chunk_size=1024 * 1024):
    digest = hashlib.sha256()
    with Path(path).open("rb") as file:
        while True:
            chunk = file.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()
```

Checksum không chứng minh artifact đến từ nhà phát hành hợp lệ; cần xác thực nguồn và quyền truy cập bundle. Chữ ký số hoặc artifact registry có thể bổ sung xác thực provenance.

### 8.2. Đọc config và dựng model

```python
import json
from pathlib import Path
import torch
from torchvision.models import resnet18


def build_model(model_config):
    architecture = model_config["architecture"]
    num_classes = int(model_config["num_classes"])

    if architecture == "resnet18":
        return resnet18(weights=None, num_classes=num_classes)
    raise ValueError(f"Unsupported architecture: {architecture}")


def load_bundle(bundle_dir, device):
    bundle_dir = Path(bundle_dir)
    manifest = json.loads(
        (bundle_dir / "manifest.json").read_text(encoding="utf-8")
    )
    config = json.loads(
        (bundle_dir / manifest["config_file"]).read_text(encoding="utf-8")
    )
    labels = json.loads(
        (bundle_dir / manifest["labels_file"]).read_text(encoding="utf-8")
    )

    weights_path = bundle_dir / manifest["weights_file"]
    actual_hash = sha256_file(weights_path)
    if actual_hash != manifest["weights_sha256"]:
        raise ValueError("Weights checksum mismatch")

    model = build_model(config["model"])
    state_dict = torch.load(
        weights_path,
        map_location="cpu",
        weights_only=True,
    )
    model.load_state_dict(state_dict, strict=True)
    model.to(device)
    model.eval()

    if len(labels) != int(config["model"]["num_classes"]):
        raise ValueError("Label count does not match model output size")

    return model, config, labels
```

Ví dụ trên cố ý chỉ hỗ trợ ResNet-18 để minh họa. Production loader cần validate manifest/schema version, giới hạn file paths trong bundle directory, kiểm tra framework compatibility và xử lý lỗi file/config rõ ràng.

## 9. PyTorch: preprocessing và postprocessing

### 9.1. Dựng transform từ config

```python
from torchvision import transforms
from torchvision.transforms import InterpolationMode


def build_image_transform(preprocess_config):
    interpolation_names = {
        "bilinear": InterpolationMode.BILINEAR,
        "bicubic": InterpolationMode.BICUBIC,
        "nearest": InterpolationMode.NEAREST,
    }
    interpolation = interpolation_names[
        preprocess_config["interpolation"]
    ]

    crop_height, crop_width = preprocess_config["crop_size"]
    return transforms.Compose([
        transforms.Resize(
            preprocess_config["resize_shorter"],
            interpolation=interpolation,
        ),
        transforms.CenterCrop((crop_height, crop_width)),
        transforms.ToTensor(),
        transforms.Normalize(
            mean=preprocess_config["mean"],
            std=preprocess_config["std"],
        ),
    ])
```

Hàm này giả định input là PIL RGB image. Resize theo cạnh ngắn giữ tỷ lệ ảnh trước CenterCrop; nếu training dùng một quy tắc khác, phải thay transform tương ứng và kiểm thử parity.

### 9.2. Inference và top-k

```python
from PIL import Image, ImageOps
import torch


def predict_image(
    image_path, model, transform, labels, device,
    minimum_confidence=0.55, top_k=3
):
    if not 0.0 <= minimum_confidence <= 1.0:
        raise ValueError("minimum_confidence must be in [0, 1]")
    if top_k < 1:
        raise ValueError("top_k must be >= 1")

    with Image.open(image_path) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
        input_tensor = transform(image).unsqueeze(0).to(device)

    with torch.inference_mode():
        logits = model(input_tensor)
        probabilities = torch.softmax(logits.float(), dim=1)[0]
        scores, indices = torch.topk(
            probabilities,
            k=min(top_k, probabilities.numel()),
        )

    best_index = int(indices[0].item())
    best_score = float(scores[0].item())
    accepted = best_score >= minimum_confidence

    return {
        "status": "accepted" if accepted else "review",
        "label": labels[best_index] if accepted else None,
        "confidence": best_score,
        "top_k": [
            {
                "label": labels[int(index.item())],
                "score": float(score.item()),
            }
            for score, index in zip(scores, indices)
        ],
    }
```

### 9.4. Nối các thành phần thành pipeline

```python
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model, config, labels = load_bundle("./image-classifier-v1", device)
transform = build_image_transform(config["preprocessing"])
post_config = config["postprocessing"]

result = predict_image(
    image_path="sample.jpg",
    model=model,
    transform=transform,
    labels=labels,
    device=device,
    minimum_confidence=post_config["minimum_confidence"],
    top_k=post_config["top_k"],
)
print(result)
```

Đây là ví dụ wiring cho một ảnh cục bộ trong môi trường tin cậy. API service thực tế nên nhận bytes hoặc object đã được validate qua request adapter.

Trong service có throughput cao, tránh đọc file path trực tiếp từ request không tin cậy; nhận bytes qua adapter đã giới hạn kích thước, decode có timeout/validation và truyền PIL image hoặc tensor vào pipeline. Với batch inference, gom nhiều ảnh thành tensor batch để giảm dispatch overhead.

### 9.3. Hợp đồng output

Output nên ổn định và có version. Ví dụ response:

```json
{
  "artifact_id": "product-image-classifier",
  "artifact_version": "1.2.0",
  "status": "accepted",
  "label": "class_b",
  "confidence": 0.91,
  "top_k": [
    {"label": "class_b", "score": 0.91},
    {"label": "class_a", "score": 0.06},
    {"label": "class_c", "score": 0.03}
  ]
}
```

Các score trong ví dụ chỉ minh họa schema. Không nên trả raw internal paths, stack traces hoặc metadata nhạy cảm trong response công khai.

## 10. Đóng gói theo từng modality

### 10.1. Ảnh

Bundle ảnh cần ghi format decode, orientation handling, color space, channel order, resize/crop, interpolation, pixel range, normalization và label order. Detection/segmentation còn cần coordinate conventions, NMS/IoU thresholds, mask resize và inverse transform về ảnh gốc.

### 10.2. Âm thanh

Ghi sample rate, số channels, mono/stereo conversion, codec/decode policy, waveform scale, clipping, window/hop length, FFT parameters, mel filters, normalization và chunking/overlap. Nếu model trả frame-level events, cần postprocess merge intervals và quy tắc timestamp.

### 10.3. Văn bản

Đóng gói tokenizer files/revision, vocabulary, merges, special tokens, casing, Unicode normalization, truncation/padding side, maximum length và attention mask semantics. Với generative models, ghi decoding parameters như temperature, top-p, max tokens và stop sequences.

### 10.4. Chuỗi thời gian

Ghi feature order, units, timezone, sampling frequency, resampling, missing-value policy, normalization statistics, lookback window, forecast horizon và target inverse scaling. Không dùng dữ liệu tương lai để tính features của thời điểm dự đoán.

### 10.5. Đồ thị

Ghi node/edge type mapping, feature schema, graph construction, self-loop policy, directionality, neighbor sampling, feature normalization và output node/graph ordering. Graph inference có thể cần version của knowledge graph hoặc entity mapping để kết quả tái lập.

## 11. Dependency và runtime compatibility

### 11.1. Khóa dependencies

Ghi chính xác phiên bản Python, PyTorch, torchvision/torchaudio, CUDA runtime tương ứng, tokenizer libraries và custom extensions. Một bundle có thể load được nhưng chạy khác hoặc không chạy nếu dependency/API thay đổi.

### 11.2. CPU và GPU

Model nên được load bằng map_location phù hợp rồi chuyển sang device đã chọn. Kiểm tra CPU fallback nếu sản phẩm yêu cầu. GPU-specific optimizations như TensorRT/CUDA Graphs cần artifact/runtime variant riêng hoặc metadata tương ứng.

### 11.3. Không phụ thuộc working directory

Loader nên resolve asset paths tương đối từ bundle directory, không dựa vào current working directory của service. Không hardcode đường dẫn máy phát triển.

### 11.4. Configuration validation

Validate:

- Required keys và schema version.
- Numeric ranges như std > 0, threshold trong [0,1].
- Label count khớp output dimension.
- Input dimensions và batch limits.
- File tồn tại và nằm trong bundle root.
- Runtime/device compatibility.

Fail fast với thông báo cụ thể trước khi nhận traffic.

## 12. Reproducibility, provenance và artifact integrity

### 12.1. Ghi nguồn gốc artifact

Một bundle có thể ghi:

- Model version và training run ID.
- Source code commit/package revision.
- Dataset version hoặc immutable data reference.
- Training configuration và checkpoint selection rule.
- Preprocessing/postprocessing config versions.
- Framework/runtime versions.
- Artifact creation time và checksum.

Không cần nhúng dữ liệu huấn luyện vào bundle. Chỉ lưu reference có quyền truy cập và đủ bền vững để truy xuất provenance.

### 12.2. Checksums và chữ ký

SHA-256 giúp phát hiện file thay đổi so với manifest. Nếu cần xác minh nhà phát hành, dùng signed manifest hoặc artifact registry có access control; checksum đơn lẻ không xác thực danh tính người tạo.

### 12.3. Atomic publishing

Build bundle trong thư mục staging, chạy validation và tests, tạo manifest/checksums cuối cùng, sau đó publish toàn bộ bundle như một version immutable. Không ghi đè weights đang được service sử dụng trong lúc request chạy.

### 12.4. Rollback

Giữ artifact version trước đó và config tương ứng. Khi version mới lỗi, chuyển traffic về bundle đã xác minh. Model version, preprocessing version và postprocessing version phải rollback cùng nhau.

## 13. Kiểm thử bundle trước triển khai

### 13.1. Unit tests

Kiểm tra riêng:

- Config schema validation.
- Checksum verification.
- Label mapping và output dimensions.
- Preprocessing shape/dtype/range.
- Postprocessing threshold/top-k.
- Input validation và error handling.

### 13.2. Golden tests

Lưu một tập input đại diện và expected outputs được tạo từ pipeline chuẩn đã khóa. So sánh output mới trong tolerance phù hợp thay vì yêu cầu bitwise equality giữa hardware/precision khác nhau.

Golden set cần bao gồm edge cases: ảnh grayscale/alpha, input kích thước biên, audio im lặng, text rỗng/quá dài, missing time steps hoặc graph không có neighbor.

### 13.3. Parity tests

So sánh pipeline train/evaluation gốc với bundle inference trên cùng raw inputs:

1. So sánh tensor sau preprocessing.
2. So sánh logits trước postprocessing.
3. So sánh probabilities/decoded outputs.
4. So sánh quyết định cuối cùng và thresholds.

Điều này giúp khoanh vùng lỗi do preprocessing, model loading hay postprocessing.

### 13.4. Integration và load tests

Kiểm tra request/response schema, batch behavior, concurrency, timeout, memory growth, cold start và steady-state latency. Test trên đúng runtime/container và phần cứng dự kiến triển khai.

## 14. Hiệu năng và tài nguyên khi đóng gói

### 14.1. Cold start và warm inference

Cold start bao gồm đọc artifact, dựng model, nạp weights và có thể khởi tạo kernels/compile. Warm inference chỉ đo thời gian xử lý request sau khi model đã sẵn sàng. Báo riêng hai loại latency.

### 14.2. Model singleton và concurrency

Trong một worker process, thường load model một lần và tái sử dụng cho nhiều requests. Không load lại weights cho từng request. Xác định concurrency phù hợp memory; GPU batch serving có thể gom requests theo thời gian ngắn để tăng throughput nhưng phải giới hạn queueing latency.

### 14.3. Inference mode và precision

Dùng eval mode để tắt training behavior như dropout và dùng inference_mode/no_grad để tránh autograd overhead. Mixed precision/quantization có thể giảm latency/memory nhưng phải kiểm tra accuracy, calibration và numerical tolerance sau chuyển đổi.

### 14.4. Batch và dynamic input

Batching tăng throughput nhưng có thể tăng latency do chờ gom request. Với variable-length inputs, bucketing hoặc padding policy cần được ghi trong contract và kiểm thử. Giới hạn max batch, max tokens, image pixels hoặc graph nodes để tránh request chiếm tài nguyên quá mức.

## 15. An toàn và vận hành artifact

- Chỉ nạp artifacts từ nguồn tin cậy; không load serialized Python objects tùy ý từ người dùng.
- Kiểm tra checksum, provenance và quyền truy cập registry.
- Không đưa credentials, API keys hoặc secrets vào config bundle.
- Giới hạn file size, decompression ratio, image dimensions, audio duration và input lengths.
- Xác thực schema trước decode/model execution.
- Không trả stack traces hoặc local filesystem paths cho client.
- Ghi log artifact version, latency, error category và aggregate metrics; tránh log raw sensitive inputs.
- Tách model artifact immutable khỏi runtime secrets và environment-specific configuration.

## 16. Ví dụ quy trình phát hành một image classifier

Giả sử nhóm đã huấn luyện ResNet-18 cho ba lớp sản phẩm:

**Bước 1 — Chốt model:** chọn checkpoint theo validation protocol, lưu state_dict và architecture arguments.

**Bước 2 — Chốt preprocessing:** ghi RGB, resize shorter side 256, center crop 224, ToTensor và mean/std đã dùng trong evaluation.

**Bước 3 — Chốt labels:** xuất labels theo đúng class index của training mapping, không sắp xếp lại.

**Bước 4 — Chốt postprocessing:** ghi softmax, top-3 và minimum confidence đã chọn trên validation/calibration split.

**Bước 5 — Build bundle:** đặt weights, config, labels, loader code, dependencies và manifest vào một version directory; tạo SHA-256 từ weights thực.

**Bước 6 — Validate:** load bundle trong clean environment, chạy golden tests và so tensor preprocessing/logits với evaluation pipeline.

**Bước 7 — Benchmark:** đo cold start, warm latency, throughput, peak memory và batch behavior trên target device.

**Bước 8 — Publish:** phát hành version immutable, triển khai canary, theo dõi error/latency và giữ rollback version.

Ví dụ này mô tả quy trình và không khẳng định có một model hoặc kết quả benchmark cụ thể đã được tạo trong module.

## 17. Bài tập tự kiểm tra

Các dữ kiện sau là tình huống luyện tập, không phải kết quả benchmark.

### Bài 1 — Preprocessing mismatch

Model được train với RGB và Normalize mean/std, nhưng production nhận BGR và pixel range [0,255]. Vì sao shape vẫn đúng mà prediction có thể sai? Cần lưu trường nào trong config?

### Bài 2 — Bundle contents

Một file state_dict load thành công nhưng output labels bị đảo. Thành phần nào bị thiếu hoặc sai? Đề xuất cách kiểm tra.

### Bài 3 — Threshold

Một model có top-1 confidence 0,48 và minimum confidence 0,60. Response nên biểu diễn thế nào để client không hiểu nhầm đây là dự đoán chắc chắn?

### Bài 4 — Artifact integrity

Weights file bị thay đổi sau khi copy sang deployment host. Checksum xử lý vấn đề gì và không xử lý vấn đề gì?

### Bài 5 — Tokenizer version

Text model dùng tokenizer revision khác trong production. Nêu những thay đổi có thể ảnh hưởng input tensor và cách đưa tokenizer assets vào bundle.

### Bài 6 — Golden tests

Vì sao chỉ so sánh final class label là chưa đủ để phát hiện preprocessing mismatch? Nên so sánh thêm những điểm nào trong pipeline?

### Bài 7 — Rollback

Version mới chỉ thay config resize/crop, weights không đổi nhưng latency/error tăng. Vì sao rollback chỉ weights không giải quyết vấn đề?

### Bài 8 — Cold start

Một endpoint có cold start 2 giây nhưng warm inference 15 ms. Cần báo cáo và tối ưu những phần nào riêng biệt?

### Đáp án và hướng tự đối chiếu

**Bài 1.** Channel order và scale khác làm giá trị/ý nghĩa channel đầu vào thay đổi dù shape không đổi. Config cần ghi color space/channel order, input range, resize/crop và normalization mean/std.

**Bài 2.** Label mapping/class-to-index mapping không được đóng gói hoặc bị sắp xếp lại. Kiểm tra labels.json, training mapping và output head index trên golden examples.

**Bài 3.** Trả trạng thái review/abstain, confidence và có thể top-k scores; không gán label cuối như một quyết định được chấp nhận. Threshold phải được version hóa.

**Bài 4.** Checksum phát hiện file khác với hash đã ghi trong manifest. Nó không chứng minh ai tạo artifact hoặc file gốc có đáng tin cậy không; cần provenance/signature và registry access control.

**Bài 5.** Token IDs, special tokens, vocabulary, normalization, truncation và padding có thể thay đổi. Đóng gói tokenizer files/revision cùng max length và tokenization config.

**Bài 6.** Preprocessing mismatch có thể không đổi argmax ở một số mẫu nhưng làm logits/probabilities lệch. So raw decoded input, preprocessed tensors, logits, probabilities và final decisions.

**Bài 7.** Runtime behavior phụ thuộc cả preprocessing config. Cần rollback toàn bundle version gồm weights, config, preprocessing, postprocessing và labels như một đơn vị.

**Bài 8.** Báo cold-start/load/initialization riêng với warm latency/throughput. Profile file I/O, model construction, weight loading, compilation và device initialization; không trộn chúng thành một latency duy nhất.

## 18. Checklist đóng gói mô hình suy luận

### Artifact và contract

- [ ] Có artifact ID/version và schema version.
- [ ] Ghi architecture identifier, arguments và model code revision.
- [ ] Ghi input/output schema, dtype, shape, units và limits.
- [ ] Đóng gói label mapping/tokenizer/scalers/graph schema cần thiết.

### Preprocessing và postprocessing

- [ ] Preprocessing khớp evaluation/training contract.
- [ ] Ghi rõ decode, color/channel order, resize, normalization hoặc modality parameters.
- [ ] Ghi rõ output activation, thresholds, calibration, NMS/inverse transforms hoặc inverse scaling.
- [ ] Không lặp hoặc bỏ sót bước đã nằm trong exported graph.

### Integrity và compatibility

- [ ] Có checksum và xác minh trước khi load.
- [ ] Dùng weights-only/safe tensor format từ nguồn tin cậy.
- [ ] Validate config/schema và label count.
- [ ] Khóa dependencies/runtime versions và kiểm tra target device.
- [ ] Asset paths tương đối với bundle root; không hardcode đường dẫn máy phát triển.

### Kiểm thử và phát hành

- [ ] Có unit tests, golden tests và parity tests.
- [ ] Có edge cases và invalid-input tests.
- [ ] Đo cold start, warm latency, throughput và peak memory.
- [ ] Publish bundle immutable sau validation.
- [ ] Có canary monitoring và rollback toàn bundle version.

**Ghi nhớ:** Một inference bundle hoàn chỉnh phải đóng gói model weights cùng kiến trúc, preprocessing, postprocessing, labels/assets, configuration và runtime dependencies. Manifest xác định version, schema và integrity; loader dựng đúng model rồi xác minh weights; golden/parity tests kiểm tra pipeline từ raw input đến response. Phát hành bundle immutable, theo dõi cold start và warm performance, đồng thời rollback cả pipeline khi bất kỳ thành phần nào thay đổi.
