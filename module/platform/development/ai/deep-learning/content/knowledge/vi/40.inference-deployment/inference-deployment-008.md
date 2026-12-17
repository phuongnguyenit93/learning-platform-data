# Quản lý phiên bản model, schema dữ liệu và khả năng tương thích

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt phiên bản model artifact, API contract, input/output schema và preprocessing pipeline.
2. Thiết kế manifest mô tả model checkpoint, kiến trúc, dữ liệu, tokenizer, runtime và metric đánh giá.
3. Áp dụng quy tắc versioning cho model và schema theo mức độ thay đổi tương thích.
4. Phân tích backward compatibility, forward compatibility và reader/writer compatibility.
5. Xác định các thay đổi nguy hiểm như đổi feature order, đơn vị đo, null semantics, label mapping hoặc tokenizer.
6. Thiết kế contract tests và compatibility matrix giữa client, schema, model và runtime.
7. Quản lý schema evolution, migration và giai đoạn chuyển tiếp giữa các phiên bản.
8. Triển khai kiểm tra manifest và input validation trước khi nạp model hoặc phục vụ request.
9. Triển khai rollout, canary, shadow evaluation và rollback có kiểm soát.
10. Lập hồ sơ provenance để có thể tái lập, kiểm toán và xử lý sự cố triển khai.

Bài thuộc chương **Triển khai suy luận** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Sau khi huấn luyện, model cần được đóng gói và đưa vào một môi trường có dữ liệu, client, runtime và hệ thống giám sát cụ thể. Nếu model được cập nhật mà schema hoặc preprocessing không đổi tương ứng, inference có thể chạy thành công về mặt kỹ thuật nhưng tạo ra dự đoán sai. Quản lý phiên bản và hợp đồng tương thích giúp phát hiện loại lỗi này trước khi phát hành.

> **Ý chính:** Một model version không chỉ là tên file weights. Cần gắn artifact với kiến trúc/code revision, preprocessing, input/output schema, label map/tokenizer, runtime requirements và evaluation evidence. Schema/API version có vòng đời riêng. Mọi thay đổi phải được phân loại theo compatibility, kiểm thử với producer/consumer thực tế và có kế hoạch rollout/rollback.

## 1. Các loại phiên bản cần quản lý

Một hệ thống inference thường có nhiều thành phần được version độc lập:

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| Model artifact | image-classifier 2.3.1 | Weights, architecture config và metadata |
| Model interface | predict API v2 | Cách client gọi model và nhận kết quả |
| Input schema | image-request v3 | Tên trường, kiểu, shape, đơn vị và constraints |
| Output schema | prediction-response v2 | Label, score, boxes hoặc structured outputs |
| Preprocessing | image-pipeline 4.1 | Resize, normalization, tokenizer, feature transforms |
| Label/token vocabulary | labels 5, tokenizer 7 | Ý nghĩa và mapping của output/input IDs |
| Runtime | PyTorch/CUDA/ONNX Runtime version | Môi trường thực thi và operator support |
| Dataset/evaluation | Dataset snapshot và split version | Bằng chứng chất lượng của artifact |

Các phiên bản có quan hệ nhưng không nhất thiết tăng cùng nhau. Ví dụ, model weights có thể thay đổi trong khi API schema giữ nguyên; ngược lại, schema có thể bổ sung metadata mà model weights không đổi.

### 1.1. Model version khác file name

Đổi tên file không tạo ra một model version có thể truy vết. Một version nên xác định được:

- Artifact bytes hoặc immutable artifact URI.
- Checkpoint hash/checksum.
- Architecture và model configuration.
- Preprocessing/tokenizer/label-map versions.
- Training run, dataset snapshot và code revision.
- Evaluation metrics và deployment constraints.

Hai file có tên giống nhau nhưng checksum khác nhau là hai artifacts khác nhau. Không ghi đè artifact đã phát hành; tạo version mới và giữ lại manifest cũ.

## 2. Model artifact và manifest

Model artifact là đơn vị được lưu trữ và nạp vào inference runtime. Artifact có thể gồm weights, architecture config, tokenizer, label map, preprocessing config và metadata. Với PyTorch, state_dict thường lưu parameters và persistent buffers, nhưng không tự chứa định nghĩa class/model architecture hay toàn bộ preprocessing code.

Manifest là metadata có cấu trúc đi kèm artifact. Ví dụ:

~~~yaml
model:
  name: image-classifier
  version: 2.3.1
  artifact_uri: registry://vision/image-classifier/2.3.1
  sha256: 8f2a...example
  architecture: resnet-family
  architecture_config:
    num_classes: 12
    input_channels: 3
    input_size: [224, 224]

contracts:
  input_schema: image-request@3.0.0
  output_schema: class-prediction@2.1.0
  preprocessing: image-pipeline@4.1.0
  label_map: product-labels@5.0.0

runtime:
  framework: pytorch
  framework_version: "2.x"
  required_dtype: float32
  supported_devices: [cpu, cuda]

provenance:
  training_run: vision-run-2026-042
  dataset_snapshot: product-images-2026-03
  code_revision: 1a2b3c4
  evaluation_report: reports/vision-run-2026-042
~~~

Các giá trị trong manifest là minh họa. Trong hệ thống thật, URI, checksum, version và revision phải là giá trị được tạo từ pipeline phát hành.

### 2.1. Artifact bất biến

Sau khi phát hành:

- Không thay weights dưới cùng một version.
- Không cập nhật manifest của version cũ để trỏ sang preprocessing mới.
- Lưu checksum và xác minh trước khi load.
- Lưu code/config cần thiết để khởi tạo kiến trúc.
- Giữ lại artifact cũ trong thời gian rollback và audit yêu cầu.

Nếu phát hiện lỗi trong artifact, đánh dấu version đó là revoked/deprecated theo registry policy và phát hành version thay thế. Không âm thầm thay nội dung tại cùng URI.

### 2.2. Model package cần gì?

Một package triển khai có thể chứa:

1. Weights/checkpoint.
2. Architecture/config hoặc exported graph.
3. Input/output schema.
4. Preprocessing và postprocessing config.
5. Label map/tokenizer/feature map.
6. Runtime dependencies và supported hardware.
7. Manifest, checksum và evaluation report.

Với ONNX hoặc các exported formats, lưu thêm opset, exporter version, dynamic/static shapes và provider constraints. Exported graph cũng cần được kiểm thử so với reference model.

## 3. Quy tắc versioning

Semantic Versioning (SemVer) thường biểu diễn version dạng:

\[
\text{MAJOR.MINOR.PATCH}
\]

Chuỗi version gồm ba thành phần theo thứ tự MAJOR.MINOR.PATCH; ví dụ 2.4.1 có major 2, minor 4 và patch 1.

- **MAJOR:** thay đổi không tương thích với consumer hoặc contract đã công bố.
- **MINOR:** bổ sung chức năng theo cách tương thích ngược.
- **PATCH:** sửa lỗi tương thích, không thay đổi contract công khai.

Với model, SemVer là một quy ước quản trị hữu ích, không phải bảo đảm rằng quality hay behavior chỉ thay đổi theo số version. Một model mới có thể giữ cùng API nhưng thay đổi prediction distribution đáng kể; cần model release notes và evaluation evidence riêng.

### 3.1. Ví dụ thay đổi model

| Thay đổi | Cách quản lý version gợi ý | Vì sao |
|---|---|---|
| Re-train weights, giữ nguyên input/output contract | Model MINOR hoặc PATCH theo release policy | Artifact/behavior đổi dù interface không đổi |
| Sửa bug trong preprocessing nhưng giữ semantics dự kiến | PATCH nếu tương thích và đã kiểm chứng | Fix implementation |
| Đổi số classes hoặc label IDs | MAJOR cho output contract/label map | Consumer diễn giải kết quả khác |
| Đổi input feature order hoặc đơn vị | MAJOR cho input schema | Giá trị cũ có thể bị hiểu sai |
| Bổ sung output field optional | MINOR nếu consumer cũ bỏ qua được | Mở rộng tương thích |
| Đổi architecture nhưng giữ API | Model artifact version mới | Runtime/latency/memory có thể thay đổi |

Versioning model nên phản ánh cả artifact identity lẫn contract compatibility. Không dùng một số version duy nhất thay cho mọi thành phần.

## 4. Schema dữ liệu là hợp đồng

Schema định nghĩa cấu trúc và ý nghĩa của dữ liệu đi qua ranh giới giữa producer, preprocessing, model và consumer. Một schema tốt mô tả:

- Field name và field type.
- Required/optional và default behavior.
- Shape, dimensions, layout và dtype.
- Đơn vị đo và quy ước scale.
- Quy tắc null/missing semantics.
- Range constraints và enum values.
- Timestamp/timezone và ordering.
- Encoding, vocabulary hoặc label mapping.
- Version và compatibility policy.

### 4.1. Ví dụ input schema

~~~json
{
  "schema_name": "sensor-window",
  "schema_version": "2.1.0",
  "fields": {
    "device_id": {"type": "string", "required": true},
    "timestamp_ms": {"type": "int64", "unit": "unix_milliseconds"},
    "temperature_c": {
      "type": "float32",
      "unit": "celsius",
      "nullable": false
    },
    "vibration": {
      "type": "array<float32>",
      "shape": [128],
      "nullable": false
    },
    "quality_flag": {
      "type": "string",
      "enum": ["valid", "estimated", "missing"],
      "required": false
    }
  }
}
~~~

Schema không chỉ mô tả kiểu dữ liệu. Hai trường cùng kiểu float nhưng một trường tính Celsius và trường kia Fahrenheit không thể hoán đổi. Tương tự, timestamp seconds và milliseconds đều là integer nhưng có ý nghĩa khác nhau.

### 4.2. Schema tensor cho model

| Tensor | Shape | Dtype | Semantics |
|---|---|---|---|
| Image | [B, 3, 224, 224] | float32 | RGB, NCHW, normalized |
| Token IDs | [B, L] | int64 | Tokenizer version cố định |
| Attention mask | [B, L] | int64/bool | 1 là token hợp lệ |
| Time series | [B, T, F] | float32 | Thứ tự feature và đơn vị được cố định |
| Graph edge index | [2, E] | int64 | Node indexing và directedness được định nghĩa |

Shape và dtype đúng vẫn chưa đủ nếu layout, channel order, normalization hoặc feature order sai.

## 5. Backward, forward và reader/writer compatibility

Các từ compatibility thường được dùng theo nhiều quy ước. Cần định nghĩa theo hướng dữ liệu và consumer cụ thể.

- **Backward compatibility:** consumer/reader mới vẫn đọc được dữ liệu cũ hoặc client cũ vẫn hoạt động với provider mới, tùy ngữ cảnh được nêu rõ.
- **Forward compatibility:** consumer/reader cũ có thể bỏ qua hoặc xử lý an toàn dữ liệu mới trong giới hạn contract.
- **Reader compatibility:** phiên bản reader có thể đọc records được ghi bởi writer version nào.
- **Writer compatibility:** writer version tạo dữ liệu mà reader version nào có thể hiểu.

Vì các thuật ngữ có thể đảo hướng theo hệ thống, nên luôn ghi rõ cặp producer/consumer và hướng tương thích thay vì chỉ ghi “compatible”.

### 5.1. Thay đổi thường tương thích

Thường có thể tương thích nếu consumer được thiết kế đúng:

- Thêm field optional có default rõ ràng.
- Thêm metadata mà consumer cũ bỏ qua unknown fields.
- Mở rộng enum khi consumer xử lý unknown values an toàn.
- Thêm output field optional mà client cũ không yêu cầu schema exact-match.

### 5.2. Thay đổi thường phá vỡ tương thích

- Xóa hoặc đổi tên required field.
- Đổi type hoặc shape của field.
- Đổi đơn vị, scale hoặc timezone semantics.
- Đổi feature order nhưng giữ tensor shape.
- Đổi class index/label meaning.
- Đổi tokenizer vocabulary hoặc special token IDs.
- Đổi null từ missing thành zero hoặc ngược lại.
- Thay đổi thứ tự channel RGB/BGR hoặc layout NCHW/NHWC.

Đặc biệt, thay đổi semantics mà không đổi schema version nguy hiểm hơn lỗi type rõ ràng: pipeline có thể chạy hết nhưng model dự đoán sai.

## 6. Schema evolution

Schema evolution là quá trình thay đổi cấu trúc dữ liệu mà vẫn quản lý được producer/consumer đang tồn tại.

Một quy trình an toàn:

1. Xác định nhu cầu thay đổi và consumer bị ảnh hưởng.
2. Phân loại additive, compatible hay breaking change.
3. Tạo schema version mới và ghi migration rule.
4. Kiểm thử reader/writer compatibility trên dữ liệu mẫu và dữ liệu thực tế đã ẩn danh phù hợp.
5. Triển khai producer có thể phát cả format cũ/mới hoặc dual-write trong giai đoạn chuyển tiếp.
6. Nâng cấp consumers và theo dõi adoption.
7. Ngừng schema cũ sau khi không còn consumer hợp lệ.

### 6.1. Additive migration

Ví dụ thêm field quality_flag optional:

- Writer mới phát field khi có dữ liệu.
- Reader cũ bỏ qua unknown fields.
- Reader mới dùng default khi field vắng mặt.
- Schema version tăng theo policy.

Điều này chỉ tương thích nếu parser cũ thực sự cho phép unknown fields. Một số validator dùng strict mode sẽ từ chối field lạ; phải kiểm tra hành vi thật thay vì giả định.

### 6.2. Breaking migration

Ví dụ đổi timestamp từ seconds sang milliseconds:

- Tạo field/version mới hoặc đổi MAJOR schema version.
- Cung cấp migration rõ ràng, tránh suy đoán đơn vị.
- Có thể dual-read/dual-write trong giai đoạn chuyển tiếp.
- Kiểm tra range và plausibility để phát hiện sai scale.
- Xác định deadline ngừng field cũ.

Không nên âm thầm đổi unit dưới cùng tên field.

## 7. Preprocessing là một phần của model contract

Model học trên phân phối input sau preprocessing. Vì vậy, preprocessing version phải gắn với model artifact:

- Image resize/crop/interpolation, channel order, normalization mean/std.
- Audio sample rate, channel mixing, windowing, mel parameters và normalization.
- Text tokenizer, vocabulary, casing, truncation, padding và special tokens.
- Time-series imputation, scaling, resampling, window length và feature order.
- Graph node/edge feature encoding, normalization và neighborhood sampling.

Nếu model được train với normalization (x-mu)/sigma nhưng serving dùng mu' hoặc sigma', input distribution thay đổi. Model vẫn có thể chạy và trả output hợp lệ về type, nhưng quality có thể giảm mạnh.

### 7.1. Feature order và feature registry

Với tabular/time-series models, lưu danh sách feature theo thứ tự chính xác:

~~~yaml
feature_schema:
  version: 4.0.0
  ordered_features:
    - temperature_c
    - pressure_kpa
    - vibration_rms
  transforms:
    temperature_c: standardize
    pressure_kpa: standardize
    vibration_rms: log1p_then_standardize
  missing_policy:
    temperature_c: reject
    pressure_kpa: median_imputation
    vibration_rms: reject
~~~

Không chỉ lưu set tên feature; model tensor phụ thuộc thứ tự. Khi thêm feature, không chèn giữa vector theo cách làm dịch vị trí các feature cũ mà không cập nhật model contract.

## 8. Output schema và label mapping

Output schema phải mô tả ý nghĩa của từng giá trị:

- Class ID và label string.
- Score là probability, logit, similarity hay uncalibrated confidence.
- Box coordinate format (xyxy/xywh), normalized hay pixel units.
- Segmentation mask class IDs và ignore index.
- Forecast horizon, units và quantile levels.
- Sequence token IDs và tokenizer version.

### 8.1. Label map versioning

Giả sử model cũ trả class ID 0 = cat, 1 = dog. Model mới thêm fox và sắp xếp lại IDs. Nếu consumer vẫn dùng label map cũ, output có thể bị diễn giải sai mà không có lỗi runtime.

Label map phải là artifact có version và checksum riêng hoặc được nhúng trong manifest. Không suy luận label meaning từ vị trí class nếu mapping có thể thay đổi.

### 8.2. Score semantics

Một field tên confidence có thể mang nhiều ý nghĩa. Nên dùng tên/metadata rõ:

- probability: xác suất đã được định nghĩa/calibrated theo protocol.
- logit: giá trị trước softmax/sigmoid.
- similarity: score của retrieval metric.
- objectness: score tồn tại object theo detector.

Nếu đổi score semantics, cần thay contract và thông báo cho consumers.

## 9. Kiểm tra tương thích trước khi nạp model

Trước khi serving:

1. Xác minh artifact checksum.
2. Kiểm tra model version và manifest format.
3. Kiểm tra schema version nằm trong supported range.
4. Kiểm tra preprocessing, tokenizer và label map versions.
5. Kiểm tra framework/runtime, operator và hardware requirements.
6. Load model trong staging và chạy smoke tests.
7. Kiểm tra input/output contract với representative examples.

### 9.1. PyTorch: xác minh checkpoint và metadata

Ví dụ này giả định manifest được lưu ở JSON riêng và weights chỉ chứa state dict. Với checkpoint nội bộ đáng tin cậy có pickle objects, cần chính sách load riêng; không tắt chế độ an toàn một cách tùy tiện.

~~~python
import hashlib
import json
from pathlib import Path
import torch


def sha256_file(path, chunk_size=1024 * 1024):
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        while True:
            chunk = file.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def verify_model_package(
    manifest_path,
    weights_path,
    supported_input_schemas,
    supported_preprocessing,
):
    manifest = json.loads(
        Path(manifest_path).read_text(encoding="utf-8")
    )
    expected_hash = manifest["artifact"]["sha256"]
    actual_hash = sha256_file(weights_path)
    if actual_hash != expected_hash:
        raise ValueError("checkpoint checksum không khớp manifest")

    input_schema = manifest["contracts"]["input_schema"]
    preprocessing = manifest["contracts"]["preprocessing"]
    if input_schema not in supported_input_schemas:
        raise ValueError("input schema version không được hỗ trợ")
    if preprocessing not in supported_preprocessing:
        raise ValueError("preprocessing version không được hỗ trợ")

    return manifest


def load_weights(model, weights_path, device):
    state_dict = torch.load(
        weights_path,
        map_location="cpu",
        weights_only=True,
    )
    model.load_state_dict(state_dict, strict=True)
    return model.to(device).eval()
~~~

Code chỉ kiểm tra các trường cơ bản và checksum; production loader cần validate manifest schema đầy đủ, artifact URI, runtime requirements, model architecture config và signature. strict=True giúp phát hiện missing/unexpected keys nhưng không chứng minh input preprocessing đúng.

## 10. Input validation và contract tests

Input validation cần kiểm tra cả cấu trúc lẫn semantics:

- Required fields có mặt.
- Type, shape, dtype và finite values hợp lệ.
- Feature order đúng schema.
- Units, ranges, timestamp và timezone hợp lệ.
- Null/missing policy được tuân thủ.
- Tokenizer/label-map versions tương thích.
- Batch size/sequence length nằm trong serving limits.

Ví dụ validator cho tensor ảnh:

~~~python
import torch


def validate_image_batch(
    images,
    expected_channels=3,
    expected_height=224,
    expected_width=224,
):
    if not isinstance(images, torch.Tensor):
        raise TypeError("images phải là torch.Tensor")
    if images.ndim != 4:
        raise ValueError("images phải có shape [B, C, H, W]")
    if images.shape[0] < 1:
        raise ValueError("batch không được rỗng")
    if images.shape[1:] != (
        expected_channels, expected_height, expected_width
    ):
        raise ValueError("image shape không khớp input schema")
    if images.dtype != torch.float32:
        raise TypeError("images phải có dtype float32")
    if not torch.isfinite(images).all():
        raise ValueError("images chứa NaN hoặc Inf")
    return True
~~~

Shape validation không phát hiện RGB/BGR hoặc normalization sai nếu cả hai đều có cùng shape và dtype. Cần metadata hoặc test fixtures có giá trị đã biết để kiểm tra semantics.

### 10.1. Contract tests

Contract tests kiểm tra producer, preprocessing, model và consumer có tuân thủ cùng một interface:

- Producer output phù hợp input schema.
- Preprocessing tạo đúng tensor shape/dtype/range.
- Model output phù hợp output schema.
- Label map giải mã đúng class IDs.
- Optional/unknown fields được xử lý đúng.
- Error response có cấu trúc ổn định.

Nên giữ test fixtures đại diện cho edge cases: missing values, empty inputs, maximum lengths, unknown enum values, malformed timestamps và boundary values.

## 11. Compatibility matrix

Một compatibility matrix ghi rõ tổ hợp nào được hỗ trợ:

| Model | Input schema | Preprocessing | Runtime | Trạng thái |
|---|---|---|---|---|
| 2.3.1 | image-request 3.0 | image-pipeline 4.1 | PyTorch 2.x | Supported |
| 2.3.1 | image-request 2.0 | image-pipeline 3.2 | PyTorch 2.x | Rejected |
| 2.4.0 | image-request 3.0 | image-pipeline 4.2 | PyTorch 2.x | Staging |
| 2.4.0 | image-request 3.1 | image-pipeline 4.2 | PyTorch 2.x | Pending tests |

Không suy ra tương thích chỉ vì hai version có cùng major. Model 2.3.1 có thể chỉ hỗ trợ một preprocessing range cụ thể. Matrix nên được kiểm tra tự động trong CI/CD và phát hành cùng model package.

## 12. Rollout và rollback model

Version mới nên đi qua các bước:

1. **Offline validation:** quality, calibration, robustness và resource tests.
2. **Staging:** load artifact trong runtime gần production.
3. **Shadow:** gửi bản sao traffic để so sánh output, không dùng output mới làm response chính.
4. **Canary:** chuyển một tỷ lệ nhỏ traffic sang model mới.
5. **Progressive rollout:** tăng traffic theo tiêu chí đã định.
6. **Full deployment:** chỉ khi quality, latency, error rate và business metrics đạt ngưỡng.

### 12.1. Shadow evaluation

Shadow mode cho phép so sánh model cũ/mới trên cùng requests:

- Prediction agreement và disagreement.
- Confidence/score distribution.
- Latency, memory và error rates.
- Subgroup/domain performance khi có labels trễ.

Không coi agreement cao là chứng minh model mới đúng; hai model có thể cùng sai. Khi labels đến, đánh giá quality thật theo protocol.

### 12.2. Rollback

Rollback cần biết:

- Model artifact version trước đó.
- Schema/preprocessing versions tương thích.
- Runtime/container image tương ứng.
- Feature/label/token mapping.
- Routing configuration và cache behavior.

Nếu schema đã migrate theo kiểu breaking change, chỉ rollback model có thể không đủ. Cần rollback cả adapter/schema route hoặc duy trì dual-read compatibility trong giai đoạn chuyển tiếp.

## 13. Deprecation và lifecycle

Một model/schema version có thể có trạng thái:

- **Draft:** đang phát triển.
- **Staging:** đang kiểm thử trước phát hành.
- **Active:** được phép phục vụ traffic.
- **Deprecated:** không khuyến nghị cho tích hợp mới, có ngày ngừng hỗ trợ.
- **Retired:** không còn được phục vụ.
- **Revoked:** bị thu hồi do lỗi nghiêm trọng hoặc rủi ro.

Thông báo deprecation cần có thời điểm, version thay thế, migration guide và owner/contact. Không xóa artifact cũ trước khi hết retention/rollback window và audit requirements.

## 14. Monitoring compatibility sau triển khai

Giám sát không chỉ model quality mà cả contract drift:

- Tỷ lệ request schema version theo client.
- Missing/unknown fields và validation errors.
- Feature distribution, range violations và missingness.
- Tokenizer/label-map version mismatch.
- Output schema violations.
- Model/runtime version đang phục vụ từng request.
- Latency, throughput, memory, timeout và error rates.
- Prediction drift và delayed quality metrics.

Log nên ghi model version, schema version, preprocessing version và request correlation ID. Tránh ghi raw sensitive payload hoặc dữ liệu cá nhân không cần thiết; dùng sampled/aggregated diagnostics và chính sách retention phù hợp.

## 15. Lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ version weights | Không biết preprocessing/labels tương ứng | Manifest toàn bộ package |
| Ghi đè artifact đã phát hành | Không tái lập hoặc rollback được | Immutable artifacts và checksum |
| Đổi feature order nhưng giữ shape | Model nhận sai feature silently | Ordered feature schema và contract tests |
| Đổi unit dưới cùng field name | Input scale sai | Schema major version/migration |
| Đổi label IDs mà không version label map | Client hiển thị nhãn sai | Version label map cùng model |
| Thay tokenizer nhưng giữ token IDs | Language model input bị lệch nghĩa | Gắn tokenizer version và vocabulary hash |
| Chỉ kiểm tra tensor shape | Không phát hiện semantics mismatch | Unit/range/layout/known-fixture tests |
| Giả định unknown fields luôn được bỏ qua | Strict consumer bị lỗi | Kiểm tra reader/writer compatibility thực |
| Rollback model nhưng không rollback schema | Model cũ không đọc được request mới | Compatibility adapter/dual-read |
| Dùng một version cho mọi thành phần | Không biết thành phần nào thay đổi | Version model, schema, preprocessing độc lập |
| Shadow agreement được coi là quality | Hai model cùng sai vẫn agreement | Đánh giá bằng labels khi có |
| Không ghi runtime requirements | Load fail hoặc behavior khác môi trường | Manifest và staging compatibility tests |

## 16. Bài tập tự kiểm tra

### Bài 1 — Phân biệt version

Một model classifier được retrain, weights đổi nhưng input/output schema và preprocessing giữ nguyên.

1. Thành phần nào cần version mới?
2. Có nhất thiết phải tăng API major version không?
3. Manifest cần thay đổi những trường nào?

### Bài 2 — Breaking schema change

Input field distance trước đây dùng meters, nay producer gửi centimeters nhưng giữ nguyên tên và kiểu float.

1. Vì sao type validation không phát hiện lỗi?
2. Nên thay schema/field thế nào?
3. Thiết kế migration để producer và consumer chuyển đổi an toàn.

### Bài 3 — Feature order

Model nhận vector [temperature, pressure, vibration]. Client mới gửi [pressure, temperature, vibration], shape vẫn là [3].

1. Vì sao inference không báo lỗi?
2. Kết quả có thể sai theo cách nào?
3. Test nào phát hiện lỗi này?

### Bài 4 — Label mapping

Version cũ class ID 0 = cat, 1 = dog. Version mới class ID 0 = dog, 1 = cat.

1. Vì sao output schema shape không đổi nhưng contract đã breaking?
2. Cần version label map ra sao?
3. Client cũ nên được xử lý thế nào trong giai đoạn chuyển tiếp?

### Bài 5 — Compatibility direction

Reader cũ strict mode từ chối unknown fields. Writer mới bổ sung một field optional.

1. Thay đổi này có backward-compatible với reader cũ không?
2. Có thể làm gì để rollout?
3. Cần test cặp writer/reader nào?

### Bài 6 — Model rollback

Model mới yêu cầu input schema v4; model cũ chỉ hỗ trợ v3. Sau rollout, cần rollback model.

1. Vì sao chỉ đổi model pointer có thể không đủ?
2. Hai cách giữ khả năng rollback là gì?
3. Cần theo dõi migration status nào?

### Bài 7 — Manifest

Một artifact có checksum đúng nhưng runtime thiếu operator mà exported model yêu cầu.

1. Checksum chứng minh điều gì và không chứng minh điều gì?
2. Manifest cần chứa runtime metadata nào?
3. Test nào nên chạy trước khi canary?

### Bài 8 — Thiết kế release

Bạn phát hành model forecasting mới với feature schema thay đổi, preprocessing scaler mới và output có thêm quantiles.

1. Liệt kê các thành phần cần version.
2. Phân loại breaking và additive changes.
3. Thiết kế compatibility matrix, contract tests, canary và rollback.
4. Đề xuất monitoring sau triển khai.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Model artifact version mới vì weights và behavior thay đổi; API major không nhất thiết tăng nếu contract giữ nguyên. Cập nhật artifact URI/hash, training run, code revision, evaluation report và model version.

**Bài 2.** Type float không mã hóa unit nên validation không phát hiện semantics mismatch. Dùng field distance_m hoặc schema major mới có unit explicit. Trong migration, dual-read/convert có kiểm tra, theo dõi producer adoption và ngừng field cũ theo deadline.

**Bài 3.** Shape vẫn đúng nên tensor operation hợp lệ. Model diễn giải pressure như temperature và ngược lại, gây dự đoán sai. Dùng ordered feature schema, named mapping và fixture kiểm tra từng feature position.

**Bài 4.** Class IDs có semantics khác dù shape không đổi. Label map cần version mới và checksum trong manifest. Duy trì client adapter/dual mapping hoặc route versioned endpoint cho client cũ trong migration.

**Bài 5.** Không tương thích với reader strict. Có thể nâng reader trước, bật tolerant unknown-field handling hoặc dual-write schema cũ/mới. Test writer mới với reader cũ và reader mới với writer cũ.

**Bài 6.** Request mới có thể không hợp lệ với model cũ. Duy trì adapter v4-to-v3 hoặc dual-read schema trong rollout; giữ route/contract v3 cho rollback. Theo dõi tỷ lệ client đã migrate và payload version theo client.

**Bài 7.** Checksum chứng minh bytes khớp artifact manifest, không chứng minh runtime có thể thực thi. Ghi framework/runtime version, opset, required operators, device/provider và precision. Chạy load test, smoke inference và representative contract tests ở staging.

**Bài 8.** Version model artifact, feature schema, preprocessing/scaler, output schema và runtime package. Thêm quantiles có thể additive nếu optional; thay feature meaning/order hoặc required inputs là breaking. Dùng compatibility matrix và fixture-based tests, shadow/canary theo quality/latency/error thresholds, giữ adapter hoặc route cũ cho rollback. Theo dõi feature drift, missingness, quantile validity, latency và delayed forecast errors.

</details>

## 17. Checklist trước khi phát hành model

- [ ] Model artifact có version bất biến và checksum.
- [ ] Architecture/config, code revision và training provenance được lưu.
- [ ] Input/output schema có version và semantics rõ.
- [ ] Preprocessing, tokenizer, feature order và label map được version riêng.
- [ ] Runtime/framework/hardware requirements được ghi.
- [ ] Compatibility matrix liệt kê các tổ hợp được hỗ trợ.
- [ ] Schema changes được phân loại additive hay breaking.
- [ ] Migration guide và deprecation window được xác định.
- [ ] Contract tests kiểm tra type, shape, units, null, ranges và field order.
- [ ] Staging smoke tests xác minh load và output behavior.
- [ ] Shadow/canary có thresholds và stop conditions.
- [ ] Rollback bao gồm model, schema, preprocessing và routing khi cần.
- [ ] Monitoring ghi model/schema/preprocessing versions và contract errors.
- [ ] Evaluation evidence và resource metrics gắn với đúng artifact hash.

**Kết luận:** Quản lý phiên bản model là quản lý toàn bộ hợp đồng giữa artifact, dữ liệu, preprocessing, runtime và consumer. Version weights riêng lẻ không đủ để bảo đảm inference đúng. Manifest bất biến, schema semantics rõ, compatibility matrix, contract tests và migration có kiểm soát giúp ngăn lỗi silent mismatch. Rollout và rollback phải xét đồng thời model cùng schema/preprocessing để hệ thống có thể thay đổi an toàn và truy vết được.
