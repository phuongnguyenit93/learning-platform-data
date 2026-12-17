# Đánh giá an toàn khi nạp mô hình và kiểm soát nguồn artifact

## Mục tiêu học tập

Trong chương **Triển khai mô hình** của module **AI_MACHINE_LEARNING**, nạp một mô hình vào bộ nhớ là một thao tác có thể tạo ra rủi ro bảo mật. Một tệp có đuôi .pt, .pkl, .joblib, .onnx hoặc .safetensors không tự động đáng tin chỉ vì nó được gọi là model artifact. Một số định dạng có thể chứa cấu trúc được giải tuần tự thành object; một số runtime có thể nạp custom operator hoặc thành phần mở rộng; một gói mô hình còn có thể kéo theo dependency, mã nguồn và tệp cấu hình.

Quy trình triển khai an toàn phải xác minh nguồn gốc và tính toàn vẹn của artifact trước khi nạp, giới hạn định dạng được phép, cô lập môi trường xử lý, kiểm tra dependency và kiểm soát quyền thực thi. Việc kiểm tra hash, chữ ký, manifest và registry cần được kết hợp với đánh giá hành vi mô hình và kiểm thử runtime.

Sau bài học, bạn có thể:

1. Xây dựng threat model cho quy trình nhận và nạp model artifact.
2. Giải thích rủi ro thực thi mã khi deserialize định dạng dựa trên pickle.
3. Phân biệt tính toàn vẹn bằng hash với tính xác thực nguồn bằng chữ ký số.
4. Thiết kế manifest và provenance để truy xuất nguồn gốc artifact.
5. Xác minh chữ ký và digest trước khi gọi loader.
6. Chọn định dạng lưu trữ phù hợp như safetensors hoặc định dạng portable đã kiểm soát.
7. Nhận diện rủi ro từ custom code, custom operator và dependency.
8. Thiết kế vùng quarantine và quy trình intake artifact.
9. Áp dụng nguyên tắc least privilege, sandbox và giới hạn tài nguyên.
10. Kiểm tra schema, kích thước, đường dẫn và nội dung package.
11. Thiết kế audit log, xử lý sự cố và thu hồi artifact.
12. Viết mã Python minh họa kiểm tra chữ ký, hash và nạp tensor an toàn.

**Nguyên tắc quan trọng:** Không deserialize artifact chưa xác minh. Xác minh nguồn phát hành, chữ ký và toàn vẹn trước; sau đó mới kiểm tra định dạng, nạp trong môi trường giới hạn và xác nhận hành vi theo hợp đồng inference.

## 1. Vì sao thao tác nạp mô hình cần được bảo vệ?

### 1.1. Artifact là đầu vào từ bên ngoài ranh giới tin cậy

Một mô hình có thể được tạo bởi:
- Nhóm nghiên cứu nội bộ.
- Pipeline CI/CD.
- Nhà cung cấp bên ngoài.
- Kho mô hình công khai.
- Đối tác hoặc khách hàng.
- Một máy huấn luyện khác trong cùng tổ chức.

Dù nguồn có vẻ quen thuộc, tệp vẫn có thể bị thay thế, sửa đổi, tải nhầm phiên bản hoặc đóng gói từ môi trường không đáng tin. Artifact có thể đi qua nhiều hệ thống lưu trữ và truyền tải trước khi đến runtime.

Do đó, hệ thống triển khai phải trả lời được:

- Ai hoặc pipeline nào đã tạo artifact?
- Artifact thuộc model, run và version nào?
- Dữ liệu, code và dependency nào đã tham gia tạo nó?
- Nội dung hiện tại có khớp với nội dung được phát hành không?
- Ai đã ký và phê duyệt?
- Định dạng và loader nào được phép xử lý?
- Artifact được phép chạy ở môi trường và mục đích nào?

### 1.2. Phân biệt các lớp rủi ro

| Lớp | Ví dụ | Hậu quả có thể xảy ra |
| --- | --- | --- |
| Nguồn gốc | Tải nhầm hoặc bị thay thế artifact | Nạp mô hình không được phê duyệt |
| Serialization | Deserialize pickle độc hại | Thực thi mã trong tiến trình loader |
| Package | Đường dẫn traversal, file nén bất thường | Ghi file ngoài thư mục hoặc tiêu thụ tài nguyên quá mức |
| Dependency | Package bị chiếm quyền hoặc dependency giả | Thực thi mã trong build/load/runtime |
| Runtime | Custom operator hoặc native extension không tin cậy | Lỗi bộ nhớ, thực thi mã hoặc thoát sandbox |
| Model behavior | Model bị cài backdoor hoặc dữ liệu huấn luyện bị đầu độc | Output sai có chủ đích trong một số điều kiện |
| Inference input | Input quá lớn hoặc được tạo để gây quá tải | Từ chối dịch vụ hoặc rò rỉ dữ liệu qua luồng xử lý |
| Quản trị | Không có audit, quyền ghi quá rộng | Khó phát hiện và xử lý thay thế artifact |

Không phải mọi lỗi mô hình đều là lỗi bảo mật. Tuy nhiên, một quy trình nạp an toàn phải xem xét cả rủi ro file, mã, dependency, runtime và hành vi mô hình.

### 1.3. Threat model tối thiểu

Xác định tài sản cần bảo vệ:

- Model weights và cấu hình.
- Dữ liệu, feature schema và tokenizer.
- Khóa ký và thông tin xác thực.
- Registry và release history.
- Runtime inference.
- Dữ liệu đầu vào và kết quả dự đoán.
- Tính liên tục của dịch vụ.

Xác định ranh giới tin cậy:

1. Nguồn artifact và hệ thống bên ngoài.
2. Vùng nhận file/quarantine.
3. Pipeline kiểm tra và xác minh.
4. Registry đã xác thực.
5. Runtime nạp và phục vụ mô hình.
6. Hệ thống downstream nhận output.

Ở mỗi ranh giới, cần xác định ai có thể ghi, ai có thể đọc, dữ liệu nào được phép đi qua và bằng chứng nào chứng minh artifact hợp lệ.

### 1.4. Mô hình luồng an toàn

~~~text
Nguồn phát hành / Registry tin cậy
              |
              v
       Nhận artifact
              |
              v
      Vùng quarantine
              |
              v
  Xác minh chữ ký và manifest
              |
              v
   Kiểm tra digest và file list
              |
              v
 Kiểm tra schema, định dạng, size
              |
              v
   Nạp trong môi trường cô lập
              |
              v
  Smoke / contract / security tests
              |
              v
       Release được phép
              |
              v
     Runtime có giới hạn quyền
              |
              v
      Audit và monitoring
~~~

Bất kỳ bước xác minh quan trọng nào thất bại đều phải chặn luồng nạp. Không được bỏ qua lỗi chữ ký hoặc digest để “thử xem model có chạy không” trong môi trường có quyền truy cập dữ liệu hoặc hệ thống thật.

## 2. Rủi ro của serialization và deserialization

### 2.1. Serialization là gì?

Serialization chuyển object hoặc tensor thành dạng có thể lưu trữ hoặc truyền đi. Deserialization khôi phục dữ liệu đó thành cấu trúc trong bộ nhớ.

Đối với mô hình, file có thể chứa:
- Tensor weights.
- Metadata.
- Kiến trúc hoặc object Python.
- Optimizer state.
- Các tham chiếu đến class hoặc module.
- Thành phần mở rộng do người dùng định nghĩa.

Rủi ro phụ thuộc vào định dạng và cách loader xử lý nội dung. Định dạng lưu tensor thuần thường có bề mặt tấn công nhỏ hơn định dạng có thể khôi phục object tùy ý, nhưng không định dạng nào nên được xem là an toàn tuyệt đối.

### 2.2. Pickle và khả năng thực thi mã

Python pickle có thể gọi callable trong quá trình giải tuần tự. Vì vậy, nạp pickle từ nguồn không tin cậy có thể dẫn đến thực thi mã với quyền của tiến trình đang chạy loader.

Các API hoặc thư viện có thể dựa trên pickle gồm:
- pickle.load và pickle.loads.
- joblib.load với các file dựa trên pickle.
- Một số cách lưu toàn bộ Python object.
- Các checkpoint framework chứa object tùy biến.

Không nên gọi các loader này trên file chưa xác minh chỉ vì file có tên model hoặc có đuôi quen thuộc.

Rủi ro không giới hạn ở việc model trả về dự đoán sai. Nếu mã chạy trong quá trình deserialize, nó có thể đọc file, truy cập biến môi trường, sử dụng credential, mở kết nối mạng hoặc thay đổi dữ liệu mà tiến trình được phép truy cập.

### 2.3. PyTorch và weights_only

PyTorch hỗ trợ chế độ nạp giới hạn bằng tham số weights_only trong torch.load ở các phiên bản tương ứng. Chế độ này giới hạn những object được phép khôi phục và phù hợp hơn với checkpoint chỉ chứa tensor cùng kiểu dữ liệu cơ bản.

Thực hành nên áp dụng:
- Chỉ nạp từ nguồn đã xác thực.
- Ghi rõ weights_only=True khi cấu trúc checkpoint tương thích.
- Dùng map_location phù hợp, thường bắt đầu trên CPU trong bước kiểm tra.
- Không tự động thêm mọi class vào safe globals để làm cho file lạ nạp được.
- Pin phiên bản PyTorch và kiểm tra hành vi của phiên bản đang triển khai.
- Tách checkpoint cần resume training khỏi gói inference tối giản.

weights_only không biến một file không rõ nguồn thành file đáng tin. Vẫn cần xác minh nguồn, chữ ký, digest, schema và chạy trong môi trường có giới hạn quyền.

### 2.4. Định dạng tensor an toàn hơn

Safetensors là định dạng tập trung vào lưu tensor và metadata đơn giản, tránh cơ chế khôi phục object Python tùy ý của pickle. Đây là lựa chọn phù hợp cho weights khi kiến trúc mô hình được cung cấp bởi code đã tin cậy và version hóa.

Tuy nhiên:
- Safetensors không xác nhận nguồn gốc người phát hành.
- File vẫn có thể bị thay đổi hoặc thay bằng weights độc hại về hành vi.
- Kích thước tensor lớn có thể gây áp lực bộ nhớ.
- Loader và thư viện vẫn cần được cập nhật và chạy trong môi trường phù hợp.
- Metadata không nên được xem là bằng chứng phê duyệt.

Định dạng an toàn hơn giảm một số rủi ro deserialization; nó không thay thế xác minh provenance hoặc kiểm thử model.

### 2.5. ONNX và các định dạng portable

ONNX giúp trao đổi mô hình giữa framework và runtime. Nó có thể giảm sự phụ thuộc vào Python object, nhưng việc parse graph, nạp external tensor data, custom operator hoặc native runtime vẫn có bề mặt tấn công.

Cần:
- Xác minh toàn bộ file graph và external data.
- Không cho phép custom operator tùy ý từ nguồn không tin cậy.
- Pin phiên bản runtime.
- Kiểm tra graph và input/output schema.
- Chạy parser/runtime trong môi trường cô lập.
- Đặt giới hạn kích thước và tài nguyên.

Việc checker chấp nhận graph không đồng nghĩa graph an toàn để chạy với quyền production.

### 2.6. So sánh định dạng và cách dùng

| Định dạng/cách lưu | Đặc điểm | Kiểm soát cần có |
| --- | --- | --- |
| Pickle | Có thể khôi phục object Python và gọi callable | Không nạp từ nguồn không tin cậy; xác minh và cô lập |
| PyTorch checkpoint với weights_only | Hạn chế loại object được phép nạp | Pin phiên bản, schema, nguồn tin cậy và giới hạn quyền |
| Safetensors | Tập trung lưu tensor và metadata | Xác minh chữ ký/digest, giới hạn tensor và kiểm tra model behavior |
| ONNX | Đồ thị mô hình portable | Kiểm tra graph, external data, custom ops và runtime |
| Joblib | Thường dựa trên pickle cho object Python | Xử lý như pickle; không nạp file không tin cậy |
| Định dạng chuyên biệt khác | Có thể có parser hoặc extension riêng | Đánh giá loader, parser, plugin và dependency |

Không chọn định dạng chỉ theo phần mở rộng file. Hãy kiểm tra định dạng thực, loader được dùng và hành vi khi nạp.

## 3. Hash, checksum và chữ ký số

### 3.1. Hash kiểm tra tính toàn vẹn

Hash như SHA-256 ánh xạ nội dung file thành digest có độ dài cố định. Khi tính lại digest và so sánh với giá trị đã biết, hệ thống có thể phát hiện nội dung đã thay đổi.

Ví dụ:

\[
d=\operatorname{SHA256}(\text{artifact bytes}).
\]

Nếu digest thực tế khác digest trong manifest đã được tin cậy, file không còn khớp với nội dung được mô tả.

Nhưng hash không tự xác nhận nguồn phát hành. Kẻ tấn công có thể thay cả file và manifest nếu cả hai đều nằm trong vùng ghi không được bảo vệ.

### 3.2. Chữ ký số xác minh nguồn

Chữ ký số dùng private key để ký nội dung và public key tương ứng để xác minh. Nếu xác minh thành công, hệ thống có bằng chứng rằng nội dung được ký bởi bên sở hữu private key tương ứng, với điều kiện public key được tin cậy và quản lý đúng.

Một quy trình thường dùng:
1. Pipeline phát hành tạo manifest.
2. Pipeline tính digest của từng file.
3. Manifest chứa digest và metadata.
4. Pipeline ký chính xác bytes của manifest.
5. Artifact, manifest và signature được chuyển vào registry.
6. Loader lấy public key tin cậy từ cấu hình được bảo vệ.
7. Loader xác minh chữ ký trước khi tin metadata trong manifest.
8. Loader tính lại digest của từng file và so sánh.

### 3.3. Hash và signature không thay thế nhau

| Cơ chế | Trả lời câu hỏi | Không chứng minh |
| --- | --- | --- |
| SHA-256 | Nội dung có khớp digest đã biết không? | Ai tạo nội dung |
| Digital signature | Nội dung có được ký bởi khóa tương ứng không? | Model có chất lượng tốt hay không |
| Access control | Ai được phép đọc/ghi/thực hiện hành động? | File không có lỗi |
| Audit log | Hành động nào đã diễn ra, bởi ai, khi nào? | Log không bị sửa nếu không được bảo vệ |
| Validation report | Artifact có vượt qua các tiêu chí đã kiểm tra không? | Mọi hành vi tương lai đều an toàn |

Một artifact có chữ ký hợp lệ vẫn có thể chứa mô hình kém chất lượng hoặc có backdoor nếu pipeline phát hành bị xâm phạm hoặc quy trình đánh giá thiếu sót.

### 3.4. Bảo vệ khóa ký

Private key cần:
- Được lưu trong hệ thống quản lý khóa phù hợp.
- Không đặt trong source code, notebook hoặc manifest.
- Không cấp cho mọi developer hoặc runtime inference.
- Có quy trình rotation và thu hồi.
- Có audit cho hoạt động ký.
- Chỉ được dùng bởi pipeline hoặc vai trò phát hành được phép.

Public key hoặc trust store dùng để xác minh phải được phân phối qua kênh tin cậy. Không lấy public key từ chính package đang được kiểm tra rồi mặc nhiên tin nó.

### 3.5. Ký chính xác nội dung

Nếu signature được tạo trên bytes gốc của manifest, bên xác minh phải dùng đúng bytes đó. Đọc JSON rồi serialize lại có thể thay đổi khoảng trắng, thứ tự key hoặc encoding, làm chữ ký không còn hợp lệ.

Một lựa chọn khác là dùng quy ước canonical JSON được thống nhất giữa signer và verifier. Dù dùng cách nào, quy tắc canonicalization phải được xác định rõ và kiểm thử.

## 4. Manifest và provenance

### 4.1. Manifest cần mô tả gì?

Manifest là bản kê khai có cấu trúc của artifact. Một manifest có thể chứa:

- Artifact ID, model name và version.
- Task và intended use.
- Format và entrypoint.
- Danh sách file tương ứng với digest.
- Model code version hoặc commit.
- Training run ID.
- Dataset snapshot/version.
- Feature schema và preprocessing version.
- Dependency/runtime versions.
- Evaluation report references.
- Build pipeline identity.
- Approval reference.
- Ngày tạo và thời điểm hết hạn review nếu có.

Manifest cần có schema version. Khi cấu trúc thay đổi, loader phải biết cách từ chối hoặc xử lý version không hỗ trợ.

### 4.2. Ví dụ manifest

~~~json
{
  "manifest_schema": "1.0",
  "artifact_id": "risk-model:2.3.1",
  "artifact_type": "inference",
  "model_task": "binary_classification",
  "weights": {
    "path": "weights/model.safetensors",
    "format": "safetensors"
  },
  "files": [
    {
      "path": "weights/model.safetensors",
      "sha256": "<sha256-digest>"
    }
  ],
  "lineage": {
    "training_run_id": "run-2026-00421",
    "data_snapshot": "dataset-snapshot-18",
    "source_commit": "<source-commit>"
  },
  "contracts": {
    "input_schema_version": "features-4",
    "preprocessing_version": "prep-7",
    "output_schema_version": "prediction-2"
  },
  "runtime": {
    "python": "3.x",
    "framework": "pinned-version"
  },
  "intended_use": "approved-use-case-reference",
  "approval_record": "approval-record-reference"
}
~~~

Các giá trị trong ví dụ là minh họa. Trong thực tế, manifest cần dùng ID/version bất biến và đường dẫn artifact thuộc registry được kiểm soát.

### 4.3. Provenance rộng hơn manifest

Provenance là chuỗi bằng chứng về cách artifact được tạo và chuyển giao:
- Dữ liệu nào được dùng?
- Pipeline nào chạy?
- Code và dependency nào được sử dụng?
- Ai hoặc hệ thống nào khởi tạo?
- Những bước build nào đã thực hiện?
- Những kiểm tra nào đạt?
- Ai phê duyệt?
- Artifact đã được release và deploy ở đâu?

Manifest có thể tham chiếu đến provenance record trong experiment tracker hoặc registry. Các tham chiếu cần ổn định và có quyền truy cập phù hợp.

### 4.4. Không tin metadata chỉ vì nó nằm trong file

Tên model, version, approval status và intended use trong manifest đều là dữ liệu do người phát hành ghi. Chỉ được tin sau khi chữ ký của manifest đã được xác minh bằng public key đáng tin.

Ngay cả sau khi xác minh chữ ký, hệ thống vẫn cần kiểm tra policy: signer có quyền phát hành model này không, version có được phép dùng ở môi trường hiện tại không, và approval record có còn hiệu lực không.

## 5. Tiếp nhận artifact bằng vùng quarantine

### 5.1. Vì sao cần quarantine?

Không đưa file vừa tải về hoặc vừa nhận từ bên ngoài thẳng vào thư mục được runtime production nạp.

Quarantine là vùng lưu tạm có quyền hạn thấp, nơi artifact được:
- Nhận và định danh.
- Kiểm tra dung lượng và loại file.
- Xác minh signature và digest.
- Quét theo chính sách bảo mật.
- Kiểm tra manifest và schema.
- Đánh giá định dạng.
- Chuyển sang registry tin cậy nếu đạt yêu cầu.

Quarantine không nên có quyền truy cập dữ liệu production, secret hoặc network nội bộ không cần thiết.

### 5.2. Các kiểm tra ở bước intake

- Giới hạn kích thước tổng và từng file.
- Chỉ chấp nhận phần mở rộng và định dạng được allowlist.
- Từ chối archive có đường dẫn tuyệt đối hoặc traversal.
- Kiểm tra symbolic link và file đặc biệt.
- Giới hạn số lượng file trong archive.
- Giới hạn tỷ lệ giải nén và dung lượng sau giải nén.
- Từ chối file trùng tên hoặc cấu trúc không rõ ràng.
- Xác minh chữ ký và digest.
- Kiểm tra schema manifest.
- Ghi nhận nguồn nhận, thời gian và người gửi.

Không nên giải nén archive chưa kiểm tra trực tiếp vào thư mục có file quan trọng. Archive có thể chứa đường dẫn được tạo để ghi đè file bên ngoài đích dự kiến.

### 5.3. Kiểm tra path traversal

Một đường dẫn như ../../config/secrets có thể thoát khỏi thư mục artifact nếu được nối chuỗi mà không xác minh. Dùng đường dẫn tương đối đã chuẩn hóa, kiểm tra nó nằm bên trong root được phép và từ chối symlink không được phép.

Ngoài ra, không để tên file trong manifest quyết định tùy ý vị trí ghi vào filesystem. Loader nên chỉ đọc từ một thư mục staging riêng, đã được tạo với quyền hạn hạn chế.

### 5.4. Giới hạn tài nguyên

File có thể gây tiêu thụ quá mức CPU, RAM, GPU memory hoặc thời gian parse dù không thực thi mã. Đặt giới hạn cho:
- Tổng dung lượng package.
- Kích thước từng tensor.
- Số tensor và số node graph.
- Thời gian load.
- Bộ nhớ tối đa.
- Số thread.
- Số process.
- GPU memory.
- Kích thước request inference.

Các giới hạn nên được cấu hình ở cấp hệ điều hành/container/runtime, không chỉ dựa vào kiểm tra trong Python.

## 6. Chính sách định dạng và loader

### 6.1. Allowlist thay vì tự động chấp nhận

Xây dựng danh sách định dạng và loader được phép. Ví dụ:
- Safetensors cho tensor weights.
- PyTorch weights-only checkpoint với schema đã định nghĩa.
- ONNX trong runtime/version đã kiểm thử.
- Một số định dạng chuyên biệt được security review.

Từ chối định dạng không nhận diện, loader tùy biến không được duyệt và package yêu cầu tải mã từ nguồn ngoài khi khởi tạo.

### 6.2. Không thực thi mã từ model package

Tránh:
- Import Python module trực tiếp từ thư mục artifact.
- Chạy script setup do nhà cung cấp đóng gói mà chưa review.
- Cho phép model tự tải code hoặc dependency khi load.
- Bật chế độ trust remote code mà không có quy trình kiểm tra và phê duyệt.
- Nạp custom operator hoặc plugin tùy ý.
- Chạy notebook hoặc shell script đi kèm package trong môi trường serving.

Kiến trúc mô hình nên được cung cấp bởi package code đã được version hóa và kiểm tra độc lập. Artifact chủ yếu cung cấp weights và metadata cần thiết.

### 6.3. Custom operator và native extension

Custom operator có thể chứa mã native. Rủi ro bao gồm lỗi memory safety, truy cập file hoặc thực thi mã trong quyền của runtime.

Nếu cần custom operator:
- Review source code.
- Build trong pipeline được kiểm soát.
- Pin compiler và dependency.
- Quét binary và lưu provenance.
- Chỉ cho phép operator đã được phê duyệt.
- Chạy trong môi trường cô lập.
- Kiểm thử tương thích với runtime mục tiêu.

### 6.4. Không dùng loader debug trong production

Các chế độ debug có thể:
- Bật verbose logging chứa dữ liệu nhạy cảm.
- Cho phép custom object.
- Bỏ qua schema validation.
- Tải code động.
- Dùng quyền filesystem rộng hơn.

Production loader cần một cấu hình riêng, tối giản và được kiểm thử.

## 7. Xác minh trước khi nạp

### 7.1. Thứ tự xử lý

Thứ tự khuyến nghị:

1. Nhận package vào vùng quarantine.
2. Kiểm tra dung lượng và cấu trúc file mà không deserialize.
3. Đọc bytes manifest và xác minh signature bằng public key tin cậy.
4. Parse manifest theo schema được hỗ trợ.
5. Kiểm tra signer, model ID, version, intended use và approval reference theo policy.
6. Xác minh đường dẫn tương đối và digest của mọi file được tham chiếu.
7. Kiểm tra định dạng và dependency.
8. Chuyển sang môi trường nạp cô lập.
9. Nạp weights bằng loader được allowlist.
10. Chạy contract, smoke và security tests.
11. Chỉ đăng ký hoặc phát hành nếu tất cả gate bắt buộc đạt.

Không gọi torch.load, pickle.load, joblib.load hoặc loader tương tự trước bước xác minh nguồn và nội dung.

### 7.2. Kiểm tra chữ ký trước khi tin manifest

Metadata trong manifest có thể chứa tên file và version. Nếu manifest chưa được xác minh, không dùng các giá trị đó để:
- Chọn thư mục tùy ý.
- Chạy code.
- Tải dependency.
- Chọn public key.
- Thay đổi policy.
- Cấp quyền.

Hãy dùng một trust store độc lập để xác định public key và quyền của signer.

### 7.3. Xác minh toàn bộ package

Không chỉ hash weights. Nếu package chứa preprocessing, tokenizer, config, vocabulary hoặc custom operator thì các thành phần đó cũng phải được bao phủ bởi manifest đã ký.

Có thể:
- Ghi digest từng file trong manifest.
- Tạo digest package tổng thể.
- Dùng định dạng archive có quy tắc canonical rõ ràng.
- Ký manifest chứa danh sách file và digest.

Phải xác định rõ file nào bắt buộc và file nào tùy chọn. Loader nên từ chối file bắt buộc bị thiếu hoặc có digest không khớp.

## 8. Ví dụ Python: kiểm tra chữ ký và digest trước khi load

Ví dụ dưới đây dùng Ed25519 từ thư viện cryptography. Public key được lấy từ trust store đã cấu hình độc lập. Signature là file detached ký trên đúng bytes của manifest.

### 8.1. Xác minh chữ ký manifest

~~~python
from pathlib import Path
import json

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PublicKey,
)

def verify_manifest_signature(
    manifest_path,
    signature_path,
    trusted_public_key_bytes,
):
    manifest_bytes = Path(manifest_path).read_bytes()
    signature_bytes = Path(signature_path).read_bytes()

    public_key = Ed25519PublicKey.from_public_bytes(
        trusted_public_key_bytes
    )

    # Raises InvalidSignature if the signature does not match.
    public_key.verify(signature_bytes, manifest_bytes)

    # Parse only after signature verification.
    manifest = json.loads(manifest_bytes.decode("utf-8"))
    return manifest
~~~

Điểm quan trọng:
- Public key phải đến từ trust store đáng tin.
- Signature phải được xác minh trên đúng bytes mà bên phát hành đã ký.
- Nếu signature không hợp lệ, dừng ngay.
- Sau xác minh chữ ký vẫn cần kiểm tra signer có quyền phát hành artifact cho model và môi trường tương ứng.

### 8.2. Kiểm tra đường dẫn và SHA-256

~~~python
from pathlib import Path
import hashlib
import os

def resolve_artifact_file(artifact_root, relative_path):
    root = Path(artifact_root).resolve(strict=True)
    relative = Path(relative_path)

    if relative.is_absolute():
        raise ValueError("Absolute artifact paths are forbidden")

    if ".." in relative.parts:
        raise ValueError("Path traversal is forbidden")

    candidate = (root / relative).resolve(strict=True)

    if os.path.commonpath([str(root), str(candidate)]) != str(root):
        raise ValueError("Artifact path escapes its root")

    if not candidate.is_file():
        raise ValueError("Artifact entry is not a regular file")

    return candidate


def sha256_file(path, max_bytes):
    path = Path(path)
    size = path.stat().st_size

    if size > max_bytes:
        raise ValueError("Artifact file exceeds size limit")

    digest = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def verify_manifest_files(artifact_root, manifest):
    verified_paths = {}

    for entry in manifest["files"]:
        relative_path = entry["path"]
        expected_digest = entry["sha256"].lower()

        path = resolve_artifact_file(
            artifact_root,
            relative_path,
        )

        actual_digest = sha256_file(
            path,
            max_bytes=2 * 1024 * 1024 * 1024,
        )

        if actual_digest != expected_digest:
            raise ValueError(
                "Digest mismatch for {}".format(relative_path)
            )

        verified_paths[relative_path] = path

    return verified_paths
~~~

Đây là ví dụ minh họa. Một triển khai production cần:
- Kiểm tra schema và kiểu dữ liệu của manifest.
- Từ chối duplicate path và duplicate key nếu schema yêu cầu.
- Kiểm tra symlink theo policy.
- Kiểm tra tổng dung lượng và số lượng file.
- Xử lý race condition giữa verify và load.
- Mở file từ vùng staging bất biến hoặc dùng file descriptor phù hợp để tránh file bị thay đổi sau khi xác minh.
- Xác minh digest cho toàn bộ thành phần cần thiết.

Việc kiểm tra common path giúp tránh đường dẫn thoát khỏi root, nhưng không tự giải quyết mọi race condition hoặc symbolic link. Cần kiểm soát quyền ghi vào staging và không cho tiến trình khác thay đổi file trong khoảng giữa xác minh và nạp.

### 8.3. Nạp tensor bằng Safetensors

~~~python
from safetensors.torch import load_file

# verified_paths comes from the previous verification step.
weights_path = verified_paths["weights/model.safetensors"]

state_dict = load_file(
    str(weights_path),
    device="cpu",
)

# Architecture code must come from a trusted, versioned package.
model = build_model_from_trusted_code()
model.load_state_dict(state_dict, strict=True)
model.eval()
~~~

Không import kiến trúc từ package chưa xác minh. Model code phải đến từ package hoặc image đã được kiểm soát, tương thích với manifest.

### 8.4. Phương án PyTorch weights-only

~~~python
import torch

checkpoint = torch.load(
    verified_checkpoint_path,
    map_location="cpu",
    weights_only=True,
)

if not isinstance(checkpoint, dict):
    raise ValueError("Unexpected checkpoint structure")

if "model_state_dict" not in checkpoint:
    raise ValueError("Missing model_state_dict")

model = build_model_from_trusted_code()
model.load_state_dict(
    checkpoint["model_state_dict"],
    strict=True,
)
model.eval()
~~~

Chỉ dùng ví dụ này khi checkpoint đã được tạo theo schema được kiểm soát và tương thích với weights_only của phiên bản PyTorch đã pin. Không tắt weights_only chỉ để làm cho checkpoint không rõ nguồn nạp được.

## 9. Kiểm soát dependency và chuỗi cung ứng phần mềm

### 9.1. Model artifact không tồn tại độc lập

Để chạy inference, hệ thống có thể cần:
- Python runtime.
- Framework và backend.
- CUDA/cuDNN hoặc runtime tăng tốc.
- Tokenizer và thư viện xử lý dữ liệu.
- Custom operator.
- Package nội bộ.
- Image/container base.

Một dependency bị thay thế có thể làm thay đổi hành vi hoặc thực thi mã khi import. Vì vậy, nguồn gốc và phiên bản dependency cũng cần được quản lý.

### 9.2. Pin và lock dependency

Nên:
- Pin phiên bản dependency trực tiếp và gián tiếp.
- Dùng lockfile hoặc image digest.
- Hạn chế cài package động lúc runtime.
- Xác minh package từ index hoặc registry được phép.
- Ghi lại phiên bản runtime trong manifest.
- Kiểm tra compatibility trước khi phát hành.

Không dùng constraint rộng kiểu “phiên bản mới nhất” trong production nếu không có quy trình cập nhật và kiểm tra.

### 9.3. Software Bill of Materials

SBOM (Software Bill of Materials) liệt kê các thành phần phần mềm trong package hoặc container. Nó hỗ trợ:
- Nhận diện dependency.
- Tìm package bị ảnh hưởng khi có lỗ hổng.
- Theo dõi license.
- Phân tích supply chain.
- Lập kế hoạch cập nhật.

SBOM cần được gắn với version hoặc digest cụ thể. Một SBOM không có liên kết đến artifact cụ thể sẽ khó dùng để audit.

### 9.4. Vulnerability scanning

Có thể quét:
- Package dependency.
- Container image.
- Native library.
- Base image.
- File archive.
- License.
- Secret bị vô tình đóng gói.

Kết quả scanner không chứng minh artifact an toàn tuyệt đối. Cần đánh giá mức nghiêm trọng, khả năng khai thác, môi trường sử dụng và biện pháp giảm thiểu.

### 9.5. Không tải dependency khi khởi động inference

Serving runtime nên dùng image đã build và kiểm tra trước. Nếu runtime tự pip install hoặc tải model code khi khởi động, nguồn dependency có thể thay đổi theo thời gian và mở rộng bề mặt tấn công.

Nếu cần tải thành phần:
- Chỉ tải từ registry được allowlist.
- Xác minh digest/signature.
- Cache theo version bất biến.
- Kiểm tra quyền ghi và nguồn.
- Ghi audit event.

## 10. Sandbox và least privilege

### 10.1. Vì sao cần cô lập?

Ngay cả khi đã xác minh chữ ký, một artifact hoặc parser vẫn có thể có lỗi. Chạy trong môi trường cô lập giúp giảm hậu quả nếu xảy ra lỗi.

Môi trường nạp nên:
- Không có quyền truy cập secret production.
- Không có quyền ghi vào registry release.
- Hạn chế network egress.
- Dùng filesystem read-only khi có thể.
- Chỉ mount đúng thư mục artifact cần thiết.
- Chạy bằng user không đặc quyền.
- Giới hạn CPU, RAM, GPU và thời gian.
- Tắt capability không cần thiết.
- Ghi log nhưng không ghi dữ liệu nhạy cảm.

### 10.2. Least privilege

Một tiến trình chỉ nên có quyền tối thiểu để hoàn thành nhiệm vụ.

Ví dụ:
- Validator chỉ đọc artifact và ghi report vào vùng kiểm tra.
- Loader không có quyền ký artifact.
- Inference service không có quyền sửa model registry.
- Deployment controller có quyền lấy artifact đã release nhưng không thay nội dung.
- Signing service chỉ được gọi bởi pipeline phát hành được xác thực.

Tách quyền giúp một tiến trình bị xâm phạm không thể tự nâng artifact lên trạng thái approved hoặc thay thế release.

### 10.3. Network isolation

Không để model loader tự do truy cập Internet hoặc mạng nội bộ nếu không cần thiết. Điều này giảm nguy cơ:
- Tải mã từ xa.
- Exfiltrate dữ liệu.
- Truy cập metadata service.
- Gọi endpoint nội bộ.
- Lấy credential từ dịch vụ khác.

Nếu cần truy cập network, chỉ cho phép endpoint cụ thể và ghi log.

### 10.4. Resource limits

Đặt giới hạn:
- CPU quota.
- Memory limit.
- GPU memory.
- Process/thread count.
- Load timeout.
- File descriptor.
- Disk quota.
- Inference request size.
- Request rate và queue length.

Giới hạn trong ứng dụng nên được hỗ trợ bằng container, OS hoặc orchestration policy. Không dựa hoàn toàn vào kiểm tra tự viết trong loader.

### 10.5. Không mount dữ liệu huấn luyện vào serving

Serving runtime thường chỉ cần artifact và dữ liệu inference được phép. Không mount toàn bộ dataset huấn luyện hoặc thư mục nghiên cứu vào container phục vụ model. Điều này giảm rủi ro rò rỉ và truy cập vượt nhu cầu.

## 11. Kiểm tra model và runtime sau khi nạp

### 11.1. Integrity không phải quality

Chữ ký hợp lệ và hash khớp chứng minh nội dung đến từ nguồn ký và không bị thay đổi so với nội dung đã ký, nếu trust chain đúng. Chúng không chứng minh:
- Model được huấn luyện đúng.
- Dataset không bị đầu độc.
- Metric trung thực.
- Không có backdoor.
- Model phù hợp intended use.
- Runtime không có lỗi.

Cần kết hợp provenance với validation độc lập.

### 11.2. Contract test

Kiểm tra:
- Tên và thứ tự feature.
- Dtype và shape.
- Đơn vị.
- Missing-value behavior.
- Category mapping.
- Tokenizer/version.
- Output shape và range.
- Ý nghĩa logits, probabilities hoặc labels.

Nếu input contract sai, model vẫn có thể chạy nhưng output không có ý nghĩa.

### 11.3. Golden test và smoke test

Dùng một tập input đại diện đã được phê duyệt để:
- Xác nhận model nạp được.
- Xác nhận output có shape đúng.
- Kiểm tra kết quả trong tolerance.
- Phát hiện preprocessing bị thay đổi.
- So sánh runtime mới với runtime đã được xác nhận.

Golden data cần được bảo vệ và không chứa dữ liệu cá nhân không cần thiết.

### 11.4. Robustness và behavior test

Kiểm tra:
- Input thiếu hoặc sai định dạng.
- Giá trị ngoài miền.
- Tensor có kích thước lớn.
- Văn bản quá dài.
- Category không nhận diện.
- Batch rỗng hoặc quá lớn.
- Input có thể làm tăng thời gian xử lý.
- Các nhóm hoặc tình huống có rủi ro cao.

Không nên mặc định model sẽ xử lý tốt input chỉ vì parser chấp nhận được.

### 11.5. Model behavior và backdoor

Một artifact được ký có thể vẫn chứa weights độc hại hoặc bị đầu độc trong training. Kiểm tra có thể bao gồm:
- Phân tích hiệu năng theo nhóm và lát cắt dữ liệu.
- Kiểm thử trigger hoặc input bất thường khi threat model yêu cầu.
- So sánh với baseline đáng tin.
- Kiểm tra sự thay đổi bất thường của weights hoặc behavior.
- Review nguồn dữ liệu và training pipeline.
- Theo dõi output sau triển khai.

Không có một phép quét đơn lẻ nào chứng minh không tồn tại backdoor. Cần đánh giá theo mức rủi ro và nguồn gốc.

## 12. Bảo vệ inference input và output

### 12.1. Kiểm tra input trước khi đưa vào model

Inference endpoint cần kiểm tra:
- Authentication và authorization.
- Request size.
- Số lượng bản ghi trong batch.
- Kiểu dữ liệu và schema.
- Giới hạn độ dài văn bản/ảnh/chuỗi.
- Giá trị hợp lệ và missing.
- Rate limit.
- Timeout.

Không nên cho phép client tự chỉ định file path hoặc URL mà model runtime sẽ đọc nếu chưa có cơ chế kiểm soát.

### 12.2. Chống resource exhaustion

Một request có thể hợp lệ về cú pháp nhưng quá lớn để xử lý. Ví dụ:
- Ảnh độ phân giải rất cao.
- Văn bản có độ dài vượt mức.
- Batch chứa hàng triệu dòng.
- Tensor có shape bất thường.

Đặt giới hạn trước khi cấp phát tensor hoặc đưa vào GPU. Có thể từ chối request, chia nhỏ batch hoặc đưa vào queue có giới hạn.

### 12.3. Bảo vệ output

Output có thể chứa:
- Dữ liệu nhạy cảm được mô hình ghi nhớ.
- Thông tin nội bộ.
- Score hoặc lý do quyết định không nên công khai.
- Nội dung cần kiểm tra trước khi hiển thị.

Áp dụng authorization, redaction và logging phù hợp. Không ghi toàn bộ input/output nhạy cảm vào log mặc định.

### 12.4. Tách model output khỏi quyền hành động

Một score hoặc nhãn không nên tự động có quyền thực hiện hành động hệ thống nếu chưa qua policy layer được phê duyệt. Giữ ranh giới giữa inference và decision execution giúp giới hạn tác động khi model hoặc runtime gặp lỗi.

## 13. Audit, monitoring và xử lý sự cố

### 13.1. Audit trail cần ghi gì?

Tùy chính sách, có thể ghi:
- Artifact ID, version và digest.
- Manifest schema/version.
- Signer identity hoặc key ID.
- Approval record.
- Loader/runtime version.
- Thời gian nạp.
- Môi trường và deployment ID.
- Kết quả kiểm tra.
- Người hoặc service account thực hiện.
- Lỗi xác minh và lý do từ chối.

Không ghi private key, token hoặc dữ liệu đầu vào nhạy cảm vào audit log.

### 13.2. Theo dõi thay đổi

Cảnh báo khi:
- Digest không khớp.
- Signature không hợp lệ.
- Signer không được phép.
- Artifact version ngoài allowlist.
- Model bị thay thế sau release.
- Dependency có lỗ hổng nghiêm trọng.
- Runtime nạp custom code ngoài policy.
- Model load vượt thời gian hoặc tài nguyên.
- Inference error rate hoặc latency tăng bất thường.

### 13.3. Khi xác minh thất bại

Nếu signature hoặc digest không hợp lệ:
1. Từ chối nạp.
2. Giữ file trong quarantine để điều tra.
3. Ghi lại artifact ID, nguồn, thời điểm và lỗi.
4. Không sửa manifest hoặc tính lại digest rồi tiếp tục như thể file hợp lệ.
5. Thông báo cho chủ sở hữu registry/security theo quy trình.
6. Kiểm tra các deployment khác có dùng cùng digest hoặc nguồn phát hành không.

### 13.4. Thu hồi và rollback

Nếu artifact đã được phát hành nhưng phát hiện vấn đề:
- Đánh dấu suspended/revoked.
- Chặn deployment mới.
- Tìm deployment đang dùng version/digest.
- Rollback về release trước đã được phê duyệt hoặc chuyển sang fallback.
- Giữ bằng chứng và log.
- Đánh giá ảnh hưởng đến output đã phát sinh.
- Phát hành version mới sau khi khắc phục và kiểm tra lại.

Không chỉ đổi tag latest hoặc production. Cần xác định digest cụ thể đã chạy ở từng môi trường.

## 14. Ví dụ quy trình intake an toàn

Một pipeline intake có thể thực hiện:

~~~text
1. Nhận artifact vào quarantine
2. Kiểm tra kích thước và cấu trúc package
3. Đọc manifest bytes
4. Xác minh signature bằng trusted public key
5. Parse manifest theo schema allowlist
6. Kiểm tra signer và approval scope
7. Kiểm tra đường dẫn file an toàn
8. Tính lại SHA-256 cho tất cả file
9. Kiểm tra format, dependency và custom operator
10. Nạp bằng loader an toàn trong sandbox
11. Chạy contract, smoke và behavior tests
12. Tạo validation report
13. Chuyển vào registry đã xác thực
14. Release theo approval policy
~~~

Mỗi bước cần trả về trạng thái rõ ràng: pass, fail hoặc not applicable kèm lý do. Không coi lỗi scanner hoặc lỗi xác minh là cảnh báo có thể bỏ qua.

### 14.1. Xử lý fail closed

Fail closed nghĩa là khi hệ thống không thể xác minh điều kiện bảo mật bắt buộc, nó không tiếp tục nạp artifact.

Ví dụ:
- Không có public key tin cậy: dừng.
- Signature không hợp lệ: dừng.
- Digest không khớp: dừng.
- Manifest schema không hỗ trợ: dừng.
- File bắt buộc bị thiếu: dừng.
- Model format không nằm trong allowlist: dừng.
- Runtime không đạt yêu cầu: dừng.

Chỉ những kiểm tra được xác định là không bắt buộc mới có thể được đánh dấu not applicable theo policy. Không tự hạ một lỗi bắt buộc thành warning.

## 15. Các lỗi thường gặp

| Lỗi | Rủi ro | Cách khắc phục |
| --- | --- | --- |
| Gọi pickle.load trên file tải từ Internet | Có thể thực thi mã trong lúc deserialize | Không nạp file không tin cậy; xác minh và dùng định dạng phù hợp |
| Chỉ kiểm tra đuôi file | Nội dung thực có thể khác định dạng khai báo | Kiểm tra format bằng parser/loader được allowlist |
| Tin digest nằm trong manifest chưa ký | Kẻ tấn công có thể thay cả file và digest | Xác minh signature manifest bằng trust key độc lập |
| Dùng public key lấy từ chính package | Package có thể tự cung cấp khóa giả | Dùng trust store ngoài package |
| Chỉ hash weights | Config, tokenizer hoặc preprocessing có thể bị thay | Ký manifest bao phủ mọi file quan trọng |
| Load trước, verify sau | Mã độc có thể chạy trước khi kiểm tra | Verify signature và digest trước loader |
| Cho phép remote code | Model có thể kéo mã tùy ý khi load | Dùng code đã version hóa và phê duyệt |
| Không cô lập parser | Lỗi parser có thể ảnh hưởng host | Sandbox, least privilege và resource limits |
| Không kiểm tra archive path | Có thể ghi file ngoài thư mục staging | Chuẩn hóa path, chặn traversal và symlink |
| Không giới hạn kích thước tensor | Có thể cạn RAM/GPU memory | Giới hạn package, tensor và tài nguyên |
| Tin rằng chữ ký chứng minh model tốt | Artifact ký hợp lệ vẫn có thể bị lỗi hoặc đầu độc | Kết hợp provenance với independent validation |
| Cài dependency mới khi runtime khởi động | Supply chain thay đổi theo thời gian | Pin dependency và build image trước |
| Không kiểm tra custom operator | Native code có thể mở rộng bề mặt tấn công | Review, build và allowlist operator |
| Không lưu digest trong deployment log | Không biết version nội dung nào đã chạy | Log artifact version và digest cụ thể |
| Bỏ qua lỗi signature để debug production | Có thể đưa artifact không tin cậy vào runtime | Điều tra trong sandbox riêng, không dùng quyền production |

## 16. Bài tập tự kiểm tra

### Bài 1. Pickle

Một nhóm nhận file model.pkl từ đối tác và muốn chạy pickle.load để xem model có hoạt động không.

**Câu hỏi:** Có nên load trực tiếp không?

**Tự đối chiếu:** Không. Pickle có thể thực thi mã khi deserialize. Cần xác minh nguồn, kiểm soát định dạng và dùng môi trường cô lập; ưu tiên định dạng chỉ chứa weights khi phù hợp.

### Bài 2. Hash và chữ ký

Manifest chứa SHA-256 của weights nhưng không có chữ ký. Kẻ tấn công có thể ghi vào cả weights và manifest.

**Câu hỏi:** Hash trong manifest có đủ bảo vệ không?

**Tự đối chiếu:** Không. Kẻ tấn công có thể thay cả hai. Cần chữ ký trên manifest bằng private key được bảo vệ và public key tin cậy độc lập.

### Bài 3. Safetensors

Một file safetensors có digest khớp và chữ ký hợp lệ.

**Câu hỏi:** Có thể kết luận model chắc chắn an toàn và chất lượng tốt không?

**Tự đối chiếu:** Không. Điều đó hỗ trợ xác minh nguồn và tính toàn vẹn. Vẫn cần đánh giá behavior, chất lượng, dependency, runtime và mục đích sử dụng.

### Bài 4. Public key

Manifest chứa trường public_key và chữ ký hợp lệ theo khóa đó.

**Câu hỏi:** Có thể tin khóa này không?

**Tự đối chiếu:** Không chỉ dựa vào manifest. Public key phải được lấy từ trust store hoặc kênh phân phối tin cậy độc lập.

### Bài 5. Verify order

Một loader gọi torch.load rồi mới kiểm tra SHA-256.

**Câu hỏi:** Vì sao thứ tự này không an toàn?

**Tự đối chiếu:** Loader có thể deserialize và thực thi hành vi trước khi hash được kiểm tra. Phải xác minh signature và digest trước khi gọi loader.

### Bài 6. Path traversal

Manifest chỉ tới file ../../shared/secrets.txt.

**Câu hỏi:** Loader nên làm gì?

**Tự đối chiếu:** Từ chối đường dẫn traversal, chỉ cho phép file tương đối nằm bên trong artifact root và kiểm tra symlink theo policy.

### Bài 7. Custom operator

ONNX graph cần một custom operator được tải từ thư mục đi kèm artifact.

**Câu hỏi:** Có thể nạp ngay vì graph là ONNX không?

**Tự đối chiếu:** Không. Custom operator có thể là native code. Cần review source/build, pin version, allowlist và chạy trong sandbox.

### Bài 8. Signed but compromised

Artifact được ký hợp lệ nhưng pipeline ký đã bị xâm phạm.

**Câu hỏi:** Chữ ký còn bảo đảm điều gì?

**Tự đối chiếu:** Chữ ký cho thấy nội dung được ký bằng khóa tương ứng, nhưng nếu pipeline hoặc khóa bị chiếm quyền thì nguồn ký không còn đáng tin. Cần bảo vệ key, audit pipeline và kiểm tra độc lập.

### Bài 9. Resource exhaustion

Một file tensor có kích thước rất lớn nhưng chữ ký hợp lệ.

**Câu hỏi:** Có cần giới hạn tài nguyên không?

**Tự đối chiếu:** Có. Chữ ký không bảo đảm kích thước hợp lý. Cần giới hạn dung lượng file, tensor, RAM/GPU, thời gian và số thread.

### Bài 10. Deployment traceability

Production log chỉ ghi model tag là production.

**Câu hỏi:** Vì sao chưa đủ để điều tra sự cố?

**Tự đối chiếu:** Tag có thể đổi. Cần ghi artifact version và digest cụ thể cùng deployment ID và runtime version.

## 17. Checklist nạp artifact an toàn

### Nguồn và provenance

- [ ] Artifact đến từ registry hoặc nguồn đã được allowlist.
- [ ] Có artifact ID, version và training run ID.
- [ ] Có data snapshot, source commit và dependency provenance.
- [ ] Manifest có schema version và được xác minh chữ ký.
- [ ] Public key đến từ trust store độc lập.
- [ ] Signer có quyền phát hành đúng model và môi trường.

### Integrity và package

- [ ] Digest được tính lại trước khi nạp.
- [ ] Manifest bao phủ weights và các file quan trọng.
- [ ] File path là tương đối và nằm trong artifact root.
- [ ] Không có path traversal hoặc symlink trái policy.
- [ ] Kích thước, số lượng file và tensor nằm trong giới hạn.
- [ ] Archive được kiểm tra trước khi giải nén.
- [ ] File bắt buộc đầy đủ, không có duplicate hoặc file lạ.

### Format và loader

- [ ] Định dạng nằm trong allowlist.
- [ ] Không deserialize pickle không tin cậy.
- [ ] PyTorch dùng weights_only khi schema tương thích.
- [ ] Safetensors hoặc portable format được nạp bằng runtime đã kiểm tra.
- [ ] Không bật remote code hoặc custom operator ngoài policy.
- [ ] Dependency và runtime được pin.

### Môi trường

- [ ] Nạp trong quarantine/sandbox.
- [ ] Chạy bằng user không đặc quyền.
- [ ] Không có secret production không cần thiết.
- [ ] Network egress bị giới hạn.
- [ ] Filesystem và quyền ghi bị giới hạn.
- [ ] CPU, RAM, GPU và thời gian được giới hạn.

### Sau khi nạp

- [ ] Input/output contract tests đạt.
- [ ] Smoke và golden tests đạt.
- [ ] Robustness và behavior tests phù hợp đã chạy.
- [ ] Latency, memory và throughput đạt yêu cầu.
- [ ] Có validation report và approval record.
- [ ] Registry lưu version và digest bất biến.
- [ ] Deployment log ghi digest cụ thể.
- [ ] Có monitoring, incident response và rollback.

## Ghi nhớ

Nạp mô hình là một ranh giới bảo mật. Một artifact có thể chứa weights, object Python, custom operator, dependency hoặc dữ liệu cấu hình; một số cơ chế deserialize có thể thực thi mã. Không nạp pickle hoặc artifact không rõ nguồn trực tiếp trong tiến trình có quyền production.

Hash giúp kiểm tra tính toàn vẹn so với digest đã biết. Chữ ký số xác minh nội dung được ký bởi khóa tương ứng, nếu trust store và quy trình quản lý khóa đáng tin. Manifest và provenance nối artifact với model version, run, dữ liệu, code, dependency, validation và approval. Không tin metadata hoặc public key chỉ vì chúng nằm trong package.

Quy trình an toàn tiếp nhận artifact vào quarantine, xác minh signature và digest trước loader, kiểm tra schema/path/format, dùng allowlist, nạp trong sandbox và chạy contract/behavior tests. Safetensors và PyTorch weights-only có thể giảm rủi ro deserialize object tùy ý nhưng không thay thế xác minh nguồn, kiểm tra dependency hoặc đánh giá chất lượng.

Runtime cần least privilege, network và filesystem hạn chế, resource limits, dependency pinning, audit log và rollback. Khi signature, digest hoặc policy thất bại, phải fail closed và điều tra trong môi trường riêng. Một artifact chỉ được đưa vào sử dụng khi nguồn gốc, nội dung, runtime, phạm vi phê duyệt và bằng chứng kiểm tra đều đáp ứng yêu cầu đã định nghĩa.

