# Theo dõi nguồn gốc, phiên bản và thay đổi phân phối dữ liệu

Trong học sâu, việc thay đổi tập dữ liệu đôi khi ảnh hưởng đến kết quả mạnh hơn việc thay đổi kiến trúc mạng. Một mô hình phân loại ảnh có thể đạt độ chính xác cao trên dữ liệu huấn luyện nhưng giảm hiệu quả khi camera hoặc điều kiện ánh sáng đổi khác; mô hình âm thanh có thể kém đi khi loại micro thay đổi; bộ mã hóa văn bản có thể gặp từ vựng và ngôn ngữ mới; mô hình chuỗi thời gian có thể sai khi mùa vụ thay đổi; mô hình trên đồ thị có thể suy giảm khi các quan hệ giữa nút phát triển theo thời gian.

Để so sánh kiến trúc, phương pháp học biểu diễn và kỹ thuật tối ưu một cách đáng tin cậy, cần quản lý ba vấn đề liên quan:

1. **Nguồn gốc dữ liệu (data provenance/lineage):** Mẫu đến từ đâu, qua những phép xử lý nào và trở thành đầu vào của thí nghiệm nào?
2. **Phiên bản dữ liệu (data versioning):** Tập dữ liệu, nhãn, phép chia và pipeline đã dùng trong một lần chạy có được xác định, kiểm chứng và tái tạo không?
3. **Thay đổi phân phối dữ liệu (data drift/distribution shift):** Dữ liệu hiện tại khác dữ liệu tham chiếu ở điểm nào, khác đến mức nào và điều đó có ảnh hưởng đến chất lượng dự đoán không?

Bài học thuộc chương **Dữ liệu và pipeline** của module **AI_DEEP_LEARNING**, với phạm vi thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Mô tả một chuỗi **source → ingest → validate → transform → split → train/evaluate → serve/monitor** và truy vết một dự đoán về phiên bản dữ liệu đã tạo ra mô hình.
- Lập manifest cho một dataset với nguồn, thời điểm, schema, nhãn, phép chia, pipeline và dấu kiểm tra toàn vẹn.
- Phân biệt **data drift**, **label shift**, **concept drift**, lỗi chất lượng dữ liệu và sự khác biệt do thay đổi cách xử lý.
- Tính và giải thích một phép đo drift đơn giản từ hai phân phối phân nhóm; chọn thêm phép đo thích hợp với đặc trưng số, phân loại và embedding.
- Thiết kế quy trình giám sát tránh rò rỉ dữ liệu, so sánh sai cửa sổ thời gian và phản ứng vội khi thấy cảnh báo.
- Thực hành Python để tạo dấu vân tay phiên bản và đo thay đổi phân phối mà không phụ thuộc vào một nền tảng quản lý dữ liệu cụ thể.

## 1. Nhìn toàn bộ vòng đời dữ liệu

Một pipeline học sâu thường trải qua các bước:

~~~mermaid
flowchart LR
    S["Nguồn dữ liệu"] --> I["Thu nhận"]
    I --> Q["Kiểm tra chất lượng"]
    Q --> T["Biến đổi/đặc trưng"]
    T --> D["Chia tập"]
    D --> A["Huấn luyện & đánh giá"]
    A --> M["Mô hình đã chọn"]
    M --> P["Dự đoán"]
    P --> R["Giám sát dữ liệu & hiệu năng"]
    R -. "Phản hồi để điều tra" .-> Q
~~~

Ví dụ một dự án phân loại ảnh bệnh cây có thể đi qua các bước: nhận ảnh từ nhiều thiết bị, gắn nhãn loại bệnh, phát hiện ảnh hỏng, điều chỉnh kích thước, chia tập theo nông trại, huấn luyện CNN, lưu checkpoint và ghi phân phối ảnh được đưa vào dịch vụ suy luận.

Bước **giám sát** không có nghĩa là tự động đưa mọi dữ liệu mới vào huấn luyện. Trước hết cần kiểm tra chất lượng, quyền sử dụng, phương pháp gán nhãn và khả năng kết quả mới phản ánh đúng mục tiêu vận hành.

Ba câu hỏi cần trả lời cho **bất kỳ** checkpoint nào:

- **Dữ liệu nào?** Tên tập, phạm vi, phiên bản tệp, phiên bản nhãn và số mẫu dùng để train/validation/test.
- **Biến đổi thế nào?** Mã pipeline, tham số chuẩn hóa, tokenizer hoặc bộ mã hóa, thứ tự phép xử lý, seed và phép chia.
- **Đánh giá với cái gì?** Bộ kiểm thử, định nghĩa metric, mô hình dự đoán ở thời điểm nào và dữ liệu vận hành thuộc cửa sổ nào.

Nếu không trả lời được cả ba, một khác biệt metric có thể xuất phát từ dữ liệu chứ không phải kiến trúc hoặc optimizer.

## 2. Nguồn gốc dữ liệu: provenance và lineage

**Provenance** ghi nhận bối cảnh hình thành dữ liệu: nguồn, phương pháp thu thập, chủ sở hữu, giấy phép/quyền sử dụng, thời gian, thiết bị và quy trình gắn nhãn. **Lineage** nhấn mạnh các quan hệ đầu vào–đầu ra xuyên suốt các phép biến đổi. Trong thực hành, hai khái niệm thường cùng xuất hiện trong một hệ thống theo dõi.

Hình dung một bản ghi âm:

1. Micro A thu tín hiệu ở 16 kHz vào thời điểm đã xác định.
2. Tệp WAV thô được lưu với ID và checksum.
3. Pipeline loại bỏ các mẫu lỗi và chuyển thành phổ log-Mel.
4. Người gán nhãn gắn transcript theo một bộ quy tắc.
5. Hệ thống chia tập theo người nói.
6. Một phiên bản mô hình được huấn luyện từ tập train, đánh giá trên tập validation.

Đường đi từ **tệp WAV → spectrogram → nhãn → split → checkpoint** là lineage; thông tin **ai thu, thiết bị nào, khi nào, theo quyền gì** là phần provenance quan trọng.

### 2.1. Thông tin tối thiểu cần lưu

| Nhóm | Trường thông tin ví dụ | Vì sao cần |
|---|---|---|
| Định danh nguồn | Tên nguồn, URI/ID nội bộ ổn định, revision hoặc snapshot | Tìm đúng dữ liệu gốc khi cần truy xuất. |
| Thời gian | Thời gian phát sinh sự kiện, thời gian thu nhận, thời gian xử lý | Phân tích dữ liệu đến muộn và mô phỏng dự đoán theo thời gian. |
| Chủ sở hữu và quyền | Nhóm phụ trách, mục đích sử dụng, phạm vi cho phép | Bảo đảm dữ liệu được dùng trong ngữ cảnh phù hợp. |
| Schema và đơn vị | Các trường, kiểu, đơn vị, shape, chuẩn mã hóa | Phát hiện thay đổi đầu vào hoặc đổi đơn vị bất ngờ. |
| Nhãn | Bộ quy tắc gán nhãn, phiên bản nhãn, chất lượng nhãn | Phân biệt thay đổi nhãn với thay đổi mô hình. |
| Phép biến đổi | Mã/phiên bản pipeline, tham số, seed, artifact đầu vào | Tái tạo tập đặc trưng từ nguồn gốc. |
| Phép chia | Quy tắc split, khóa nhóm, khoảng thời gian, số mẫu | Ngăn rò rỉ train–validation–test. |
| Kiểm tra chất lượng | Tỷ lệ thiếu, trùng, lỗi, ngoại lệ, bản ghi bị loại | Hiểu bộ lọc đã thay đổi phân phối như thế nào. |
| Dấu kiểm tra toàn vẹn | SHA-256 hoặc hash nội dung phù hợp | Xác nhận tệp/đối tượng có đúng byte như đã ghi nhận. |

**ID bản ghi** và **thời điểm sự kiện** cần bền vững qua các bước xử lý. Nếu pipeline xóa mất định danh gốc và chỉ giữ số thứ tự dòng, việc truy nguyên một dự đoán bất thường sẽ khó khăn khi dữ liệu được xáo trộn, nối bảng hoặc cập nhật.

### 2.2. Lineage theo cấp độ

- **Cấp nguồn:** Dataset đã được tạo từ tập nguồn và snapshot nào?
- **Cấp thao tác:** Kết quả này được sinh bởi bước lọc, chuẩn hóa, resize, tokenize, join hoặc aggregate nào?
- **Cấp bản ghi:** Một ví dụ đầu ra bắt nguồn từ những ID gốc nào?
- **Cấp mô hình:** Run, checkpoint và báo cáo metric sử dụng phiên bản dữ liệu và pipeline nào?

Không phải hệ thống nào cũng lưu lineage đến từng pixel hoặc từng token. Cần chọn mức chi tiết phù hợp với độ rủi ro, chi phí và khả năng điều tra. Chẳng hạn, với pipeline nối nhiều bảng dữ liệu, bản ghi về **khóa join** và **phiên bản bảng** có thể quan trọng hơn chỉ ghi tên file xuất cuối cùng.

### 2.3. Đồ thị lineage và bất biến quan trọng

~~~mermaid
flowchart LR
    R["raw_images@v3"] --> C["cleaning@c18"]
    L["labels@v5"] --> C
    C --> F["processed_images@v8"]
    F --> S["split@group_rule_2"]
    S --> Tr["train@v8"]
    S --> Va["validation@v8"]
    Tr --> Run["run_042 / model checkpoint"]
    Va --> Run
    Run --> E["evaluation@report_042"]
~~~

Các tên trong sơ đồ chỉ minh họa một quan hệ phiên bản. Để lineage đáng tin cậy:

1. Từ một đầu ra, truy vết được các đầu vào và cấu hình ảnh hưởng đến nó.
2. Một artifact đã công bố giữ nguyên nội dung; nếu phải sửa, phát hành phiên bản/ID mới.
3. Các liên kết đầu vào–đầu ra được ghi khi pipeline chạy, thay vì cố đoán lại từ tên file.
4. Nếu dữ liệu chứa thông tin nhạy cảm, metadata vẫn phải tuân theo phân quyền; một hash hoặc một ID vẫn có thể có rủi ro riêng tư khi kết hợp với dữ liệu khác.

## 3. Phiên bản dữ liệu: định danh chính xác cái đã được sử dụng

Một tên thư mục như \`dataset_final\` hoặc \`dataset_v2_final_new\` không đủ xác định nội dung. Phiên bản thực nghiệm phải bao gồm **tất cả thành phần có thể làm thay đổi kết quả**.

Có thể xem một phiên bản dữ liệu huấn luyện là một bộ:

\[
D^{(v)}
=
\bigl(
R,\ L,\ S,\ T,\ C,\ E
\bigr),
\]

trong đó:

- \(R\): snapshot dữ liệu gốc;
- \(L\): phiên bản nhãn và quy tắc gán nhãn;
- \(S\): quy tắc/phân hoạch train–validation–test;
- \(T\): các phép biến đổi, tham số và mô hình tiền xử lý;
- \(C\): mã nguồn và cấu hình pipeline;
- \(E\): thông tin môi trường đủ để chạy lại, chẳng hạn phiên bản thư viện hoặc container.

Trong một hệ thống lớn, không nhất thiết lưu lặp lại toàn bộ \(R\) cho mỗi run. Ta có thể tham chiếu snapshot bất biến và dùng checksum để xác minh.

### 3.1. Ba cấp độ “đổi phiên bản”

| Thay đổi | Ví dụ | Tác động |
|---|---|---|
| **Đổi nguồn** | Nhận thêm ảnh từ camera mới, thêm dữ liệu tháng tiếp theo | Phân phối đầu vào hoặc số mẫu thay đổi. |
| **Đổi nhãn** | Sửa nhãn sai, thay sơ đồ phân loại, cập nhật transcript | Mục tiêu huấn luyện/metric có thể thay đổi. |
| **Đổi xử lý/split** | Thay tokenizer, kích thước ảnh, chuẩn hóa, quy tắc chia | Tensor đưa vào mô hình hoặc tính độc lập giữa các tập thay đổi. |

Nếu thay một trong các yếu tố trên, nên coi tập sử dụng trong thí nghiệm là **một phiên bản mới** ngay cả khi tên tệp xuất cuối giống nhau.

### 3.2. Snapshot và manifest

**Snapshot** là ảnh chụp nội dung tại một mốc xác định. **Manifest** là bản mô tả có cấu trúc về snapshot và cách tạo ra nó. Ví dụ JSON sau là **dữ liệu minh họa**, các giá trị hash được rút gọn để dễ đọc:

~~~json
{
  "dataset_id": "leaf_disease_images",
  "dataset_version": "2026-12-snapshot-03",
  "source": {
    "source_id": "internal_camera_collection",
    "source_revision": "capture-2026-12-01",
    "event_time_range_utc": [
      "2026-11-01T00:00:00Z",
      "2026-11-30T23:59:59Z"
    ]
  },
  "schema_version": "image-label-schema-v2",
  "labels_version": "annotation-guideline-v4",
  "raw_artifact": {
    "uri": "storage://dataset/leaf/raw-03",
    "sha256": "<full-sha256-of-immutable-artifact>"
  },
  "split": {
    "rule": "group_by_farm_id",
    "seed": 2026,
    "train_samples": 7000,
    "validation_samples": 1500,
    "test_samples": 1500
  },
  "transforms": {
    "code_revision": "commit-id-of-preprocessing",
    "resize": [224, 224],
    "normalization_fitted_on": "train_only"
  },
  "quality": {
    "invalid_images_removed": 12,
    "duplicate_policy": "exact_duplicate_reviewed"
  }
}
~~~

Các con số trong ví dụ không đại diện một dataset thật; checksum thực tế phải được điền bằng giá trị tính từ artifact thực, và một chuỗi đặt trong dấu \`<...>\` không phải checksum hợp lệ. URI nguồn nên phù hợp quyền truy cập của dự án.

Một manifest hoàn chỉnh cần trả lời: *Nếu có cùng dữ liệu gốc bất biến, cùng code, cùng cấu hình, cùng môi trường và seed, ta có tạo lại dataset được dùng trong run này không?* Khi các phép toán trên GPU không quyết định hoặc có dịch vụ gán nhãn thay đổi theo thời gian, vẫn cần ghi những giới hạn tái lập đó.

### 3.3. Hash và nội dung thực tế

SHA-256 tạo ra một chuỗi cố định từ **byte** của tệp. Nếu byte thay đổi, hash thông thường thay đổi; vì thế hash hữu ích để kiểm tra toàn vẹn. Tuy nhiên:

- Hash tệp CSV phụ thuộc thứ tự dòng, cách kết thúc dòng, encoding và thứ tự cột; hai tệp có cùng dữ liệu logic vẫn có thể khác hash.
- Nếu tính hash sau khi tạo ZIP với metadata thay đổi, hash của ZIP có thể đổi dù các tệp bên trong giống nhau.
- Hash không thay thế việc kiểm tra schema, độ đầy đủ nhãn, nguồn và quyền sử dụng.
- Không nên xem SHA-256 là cách ẩn danh dữ liệu cá nhân; một tập giá trị nhỏ có thể bị đoán và hash lại.

Để định danh **nội dung logic**, hệ thống có thể chuẩn hóa thứ tự bản ghi, kiểu và cách tuần tự hóa trước khi hash. Quy tắc chuẩn hóa chính nó cũng phải được ghi phiên bản.

### 3.4. Phiên bản từ các công cụ

Các hệ thống thường dùng kết hợp:

- **Git** quản lý mã nguồn pipeline, cấu hình và tài liệu metadata.
- **DVC** hoặc cơ chế lưu trữ artifact/snapshot tương đương liên kết phiên bản dữ liệu lớn với code và pipeline.
- **MLflow** hoặc công cụ theo dõi thí nghiệm tương đương liên kết thông số, metric, artifact và checkpoint với mỗi run.
- Nền tảng bảng có snapshot hoặc time-travel hỗ trợ truy xuất trạng thái tại mốc cụ thể, nếu được cấu hình và giữ lịch sử đúng cách.

Lựa chọn công cụ phụ thuộc quy mô dữ liệu, quyền truy cập và hạ tầng. Hành vi “có phiên bản” phải được kiểm chứng bằng việc **đọc lại đúng artifact**, không chỉ bằng tên một tính năng trong giao diện.

## 4. Kiểm soát phép chia và rò rỉ dữ liệu

Một dataset có version vẫn có thể cho kết quả đánh giá sai nếu phép chia bị rò rỉ. Rò rỉ xảy ra khi thông tin vốn không có tại thời điểm suy luận xuất hiện trong quá trình huấn luyện, chọn đặc trưng hoặc đánh giá.

### 4.1. Các dạng rò rỉ thường gặp

| Dữ liệu | Rủi ro | Cách chia/kiểm soát phù hợp |
|---|---|---|
| Ảnh | Cùng một bệnh nhân, thiết bị hoặc cảnh chụp xuất hiện ở train và validation | Nhóm theo người/cảnh/thiết bị tùy mục tiêu tổng quát hóa; loại hoặc rà soát ảnh gần trùng. |
| Âm thanh | Các đoạn cắt từ cùng bản ghi hoặc cùng người nói phân tán giữa các split | Chia theo người nói, phiên ghi hoặc nguồn độc lập phù hợp mục tiêu. |
| Văn bản | Đoạn trích gần trùng hoặc cùng tài liệu ở cả train và test | Chia theo tài liệu/nguồn; rà soát trùng lặp trước và sau tokenize. |
| Chuỗi thời gian | Sử dụng tương lai trong biến đổi, chuẩn hóa hoặc chọn đặc trưng | Chia theo thời gian, rolling-origin validation và chỉ dùng dữ liệu có sẵn tại thời điểm dự đoán. |
| Đồ thị | Cạnh, nhãn hoặc thống kê từ vùng test lộ vào quá trình học trong thiết lập inductive | Xác định rõ transductive/inductive, mốc thời gian, chính sách dùng cạnh/nút và mask nhãn. |

**Ví dụ chuẩn hóa:** Nếu biến đổi \(z=(x-\mu)/\sigma\), các giá trị \(\mu,\sigma\) của feature phải được ước lượng từ tập **train** trong thiết lập đánh giá độc lập thông thường. Dùng \(\mu,\sigma\) tính từ toàn bộ train+validation+test có thể làm thông tin phân phối của tập đánh giá rò rỉ vào pipeline.

**Ví dụ chuỗi thời gian:** Với mục tiêu dự báo ngày \(t+1\) vào cuối ngày \(t\), mọi rolling mean hoặc feature đều phải dựa trên dữ liệu có trước hoặc tại \(t\), không được dùng giá trị ở \(t+1\).

### 4.2. Chia theo khóa nhóm ổn định

Khi mỗi đối tượng có nhiều bản ghi, có thể chia theo **group ID** để mọi bản ghi của một đối tượng vào cùng một split. Ví dụ sau dùng hash để quyết định split nhất quán theo nhóm:

~~~python
import hashlib

def split_from_group(group_id: str) -> str:
    key = f"split-v1:{group_id}".encode("utf-8")
    digest = hashlib.sha256(key).digest()
    u = int.from_bytes(digest[:8], "big") / 2**64

    if u < 0.70:
        return "train"
    if u < 0.85:
        return "validation"
    return "test"

records = [
    {"sample_id": "img-1", "group_id": "farm-A"},
    {"sample_id": "img-2", "group_id": "farm-A"},
    {"sample_id": "img-3", "group_id": "farm-B"},
]

for row in records:
    row["split"] = split_from_group(row["group_id"])

assert records[0]["split"] == records[1]["split"]
~~~

Cách chia trên ổn định khi thêm bản ghi mới của nhóm cũ và không phụ thuộc thứ tự dữ liệu. Tỷ lệ thực tế **không bảo đảm đúng 70/15/15** khi số nhóm ít hoặc kích thước nhóm chênh nhau. Cũng cần kiểm tra phân phối nhãn theo split; không dùng quy tắc hash này thay cho việc chia **theo thời gian** trong dự báo có thứ tự thời gian. Nếu ID nhóm có tính riêng tư, không phát tán danh sách ID hoặc suy rằng băm ID đã khiến chúng vô danh.

Đưa **tên quy tắc chia**, khóa, seed hoặc namespace cùng danh sách ID thuộc mỗi split vào manifest là cách bảo đảm có thể kiểm tra phép chia về sau.

## 5. Thay đổi phân phối: drift được hiểu như thế nào?

Gọi \((X,Y)\) là dữ liệu đầu vào và nhãn/mục tiêu. Một mô hình thường được tối ưu trên phân phối huấn luyện \(P_{\mathrm{train}}(X,Y)\), còn khi vận hành gặp \(P_{\mathrm{current}}(X,Y)\). **Distribution shift** xảy ra khi hai phân phối không giống nhau.

Một số dạng quan trọng:

| Dạng thay đổi | Điều thay đổi | Ví dụ | Cần dữ liệu nào để quan sát? |
|---|---|---|---|
| **Data drift / input drift** | Phân phối đầu vào \(P(X)\) | Độ sáng ảnh, độ dài câu, cường độ tín hiệu thay đổi | Đặc trưng đầu vào từ cửa sổ tham chiếu và cửa sổ hiện tại. |
| **Label shift** | Tỷ lệ nhãn \(P(Y)\) thay đổi; trong mô hình lý thuyết thường giả định \(P(X\mid Y)\) ổn định | Tỷ lệ từng loại yêu cầu hỗ trợ thay đổi theo mùa | Nhãn đủ tin cậy; đôi khi cần phương pháp ước lượng khi nhãn chậm. |
| **Concept drift** | Quan hệ \(P(Y\mid X)\) thay đổi | Cùng mẫu hành vi nhưng tiêu chí xác định gian lận thay đổi | Nhãn hoặc phản hồi kết quả đáng tin cậy; thường khó phát hiện tức thời. |
| **Data quality incident** | Tệp lỗi, trường null, sai đơn vị/schema, mất kênh dữ liệu | Ảnh có kích thước sai, sensor trả 0 vì lỗi | Kiểm tra hợp lệ theo schema và luật chất lượng. |
| **Pipeline/representation change** | Biến đổi đầu vào hoặc phiên bản encoder/tokenizer thay đổi | Đổi kích thước ảnh, tokenizer, chuẩn hóa | Metadata phiên bản và kiểm tra tương thích trước khi so phân phối. |

Cách dùng thuật ngữ có thể khác giữa dự án, vì vậy nên ghi rõ **phân phối nào** đang được so sánh. Chẳng hạn, thấy \(P(X)\) đổi **không đủ chứng minh** \(P(Y\mid X)\) đổi, cũng không đủ chứng minh độ chính xác mô hình giảm.

### 5.1. Ví dụ trực giác

Mạng nhận dạng giọng nói được học từ âm thanh phòng yên tĩnh, sau đó sử dụng ở ngoài đường. Phân phối cường độ nhiễu và phổ âm thay đổi: đó là dấu hiệu **input drift**. Nếu độ chính xác phiên âm giảm, ta quan sát được vấn đề **hiệu năng**, nhưng nguyên nhân có thể gồm nhiễu, microphone, ngôn ngữ hoặc nhóm người nói.

Một tình huống khác: tỷ lệ bản ghi thuộc lớp “khẩn cấp” tăng cao dù cách tạo đặc trưng trong từng lớp không đổi. Đó có thể là **label shift**. Để phân biệt chính xác cần nhãn đáng tin cậy và kiểm tra các giả định; chỉ nhìn tần suất dự đoán của mô hình có thể gây nhầm nếu mô hình vốn sai lệch.

### 5.2. Những câu hỏi phải xác định trước khi đo drift

1. **Đối tượng nào?** Tensor thô, đặc trưng sau tiền xử lý, embedding, dự đoán hay nhãn?
2. **Baseline nào?** Tập train đã cố định, validation, tập dữ liệu vận hành ổn định trước đó hay cửa sổ tương đương của mùa trước?
3. **Cửa sổ nào?** Hôm nay so với tuần trước, tháng này so với tháng tương đương năm trước, hay một số lượng bản ghi gần nhất?
4. **Đơn vị phân tích nào?** Ảnh, frame, câu, token, đoạn âm thanh, người dùng, phiên truy cập, nút hoặc cả đồ thị?
5. **Phân đoạn nào?** Theo thiết bị, vùng, ngôn ngữ, loại đối tượng, nhãn dự đoán hoặc khoảng thời gian?
6. **Đổi phiên bản không?** Schema, bộ trích xuất, cấu hình chuẩn hóa và cách gán nhãn có giống nhau không?

Nếu baseline và current đo các đối tượng khác đơn vị hoặc qua pipeline khác nhau, một “cảnh báo drift” có thể chỉ phản ánh sai lệch quy trình đo.

## 6. Đo drift bằng các phép đo thống kê

Không có một phép đo tốt nhất cho mọi dạng dữ liệu. Lựa chọn phụ thuộc loại biến, số lượng mẫu, số chiều và điều mà mô hình thực sự sử dụng.

### 6.1. Các bước trước khi tính thống kê

Trước hết cần kiểm tra:

- Tỷ lệ bản ghi thiếu trường, null, NaN/Inf, tệp hỏng, trùng lặp.
- Tỷ lệ bị loại bởi các bước lọc; bản thân sự thay đổi tỷ lệ loại có thể là cảnh báo quan trọng.
- Dải giá trị, đơn vị, số chiều, độ dài chuỗi, tần suất lấy mẫu.
- Số mẫu hợp lệ của baseline và current, cùng cửa sổ thời gian và nhóm dữ liệu.
- Định nghĩa của một quan sát có độc lập hay có nhiều bản ghi cùng người/thiết bị.

Không nên chỉ giữ các bản ghi hợp lệ rồi tính drift mà **bỏ qua số lượng bản ghi bị loại**. Làm vậy có thể khiến dashboard “ổn định” trong khi một phần lớn dữ liệu hiện tại không còn được xử lý.

### 6.2. Biến số liên tục: KS, Wasserstein và phân nhóm

Với đặc trưng số thực một chiều, có thể dùng:

- **Khoảng cách Kolmogorov–Smirnov (KS):** so sánh hai hàm phân phối tích lũy thực nghiệm:
  
  \[
  D_{\mathrm{KS}}=\sup_x|F_{\mathrm{ref}}(x)-F_{\mathrm{cur}}(x)|.
  \]
  
  Đây là độ chênh tối đa giữa hai CDF. Kiểm định KS hai mẫu có các giả định thống kê (đặc biệt liên quan tính độc lập/định nghĩa mẫu), và p-value có thể rất nhỏ khi cỡ mẫu lớn dù hiệu ứng thực tế nhỏ.

- **Khoảng cách Wasserstein bậc 1 trong một chiều:** trực giác là lượng dịch chuyển cần thiết để biến một phân phối thành phân phối kia. Nó giữ thông tin về **thang đo và đơn vị** của biến số; một thay đổi 10 đơn vị có ý nghĩa khác một thay đổi 0,01 đơn vị.
- **Phân nhóm theo ngưỡng (binning):** cố định biên nhóm bằng baseline để theo dõi tỷ lệ trong từng nhóm. Trực quan, dễ giải thích và thuận tiện cho bảng điều khiển; độ nhạy phụ thuộc cách chọn bin.

Đối với dữ liệu có nhiều chiều, tính drift riêng từng chiều có thể bỏ sót thay đổi trong **quan hệ giữa các chiều**. Khi dùng embedding hoặc đặc trưng đa chiều, có thể bổ sung phân tích theo nhóm, khoảng cách giữa phân phối embedding hoặc những phép kiểm tra đa biến phù hợp.

### 6.3. Biến phân loại: tỷ lệ và độ lệch tổng biến thiên

Giả sử có \(K\) nhóm/categorical values. Ký hiệu:

\[
p_i=P_{\mathrm{ref}}(X\in B_i),\quad
q_i=P_{\mathrm{cur}}(X\in B_i),\quad
\sum_i p_i=\sum_i q_i=1.
\]

**Total variation distance (TVD)** trên các nhóm rời rạc:

\[
\boxed{
D_{\mathrm{TV}}(p,q)=\frac12\sum_{i=1}^K|p_i-q_i|
}
\qquad (0\le D_{\mathrm{TV}}\le 1).
\]

Giá trị 0 nghĩa là hai phân phối nhóm giống nhau; giá trị càng lớn thì tỷ lệ giữa các nhóm càng khác. Với biến liên tục đã phân nhóm, TVD phản ánh **phân phối trong các bin đã chọn**, không cho biết mọi thay đổi bên trong từng bin.

Một chỉ số khác thường dùng trong ứng dụng giám sát là **Population Stability Index (PSI)**:

\[
\mathrm{PSI}(p,q)
=\sum_{i=1}^K(q_i-p_i)\ln\frac{q_i}{p_i}.
\]

Chỉ số này cần quy ước riêng cho các bin có \(p_i=0\) hoặc \(q_i=0\), chẳng hạn smoothing đã được kiểm soát; kết quả phụ thuộc biên bin. Những ngưỡng PSI thường thấy trong một số ngành **không phải quy luật phổ quát**: cần hiệu chuẩn với baseline, biến số, tỷ lệ báo động giả và tác động thực tế.

### 6.4. Ví dụ tính tay có dữ liệu cụ thể

Cho độ sáng trung bình của ảnh đầu vào được chia thành ba nhóm cố định theo baseline:

- **Tối:** \(x<0.3\).
- **Trung bình:** \(0.3\le x<0.7\).
- **Sáng:** \(x\ge0.7\).

Có 100 ảnh tham chiếu và 100 ảnh hiện tại:

| Nhóm | Baseline (số ảnh) | Baseline \(p_i\) | Current (số ảnh) | Current \(q_i\) |
|---|---:|---:|---:|---:|
| Tối | 40 | 0.40 | 20 | 0.20 |
| Trung bình | 40 | 0.40 | 30 | 0.30 |
| Sáng | 20 | 0.20 | 50 | 0.50 |
| **Tổng** | **100** | **1.00** | **100** | **1.00** |

TVD được tính:

\[
D_{\mathrm{TV}}
=\frac12(|0.4-0.2|+|0.4-0.3|+|0.2-0.5|)
=\frac12(0.2+0.1+0.3)=\boxed{0.30}.
\]

Tỷ lệ ảnh “sáng” tăng từ **20% lên 50%**, tức tăng **30 điểm phần trăm**. Đó là bằng chứng của sự thay đổi **phân phối độ sáng đã phân nhóm**. Nó chưa chứng minh camera có vấn đề hoặc mô hình sẽ suy giảm; cần đối chiếu ảnh mẫu, thiết bị, thời điểm và hiệu năng theo nhóm.

Tính PSI với ba bin có tỷ lệ khác 0:

\[
\begin{aligned}
\mathrm{PSI}
&=(0.2-0.4)\ln(0.2/0.4)\\
&\quad +(0.3-0.4)\ln(0.3/0.4)\\
&\quad +(0.5-0.2)\ln(0.5/0.2)\\
&\approx 0.1386+0.0288+0.2749
=\boxed{0.4423}.
\end{aligned}
\]

PSI dương cho thấy khác biệt theo thang đo của chính chỉ số; không nên biến giá trị 0.4423 thành kết luận “mô hình hỏng” nếu chưa có bằng chứng khác.

### 6.5. Đặc trưng đa chiều và embedding

Nếu mô hình học sâu tạo embedding \(\mathbf{z}=f_\theta(x)\in\mathbb{R}^d\), ta có thể theo dõi:

- Chuẩn \(\|\mathbf{z}\|_2\), giá trị trung bình và độ phân tán theo từng chiều.
- Khoảng cách hoặc cosine similarity giữa embedding của tập tham chiếu và các mẫu hiện tại.
- Phân bố embedding theo lớp dự đoán, thiết bị, thời điểm hoặc phân khúc dữ liệu.
- Các phép đo hai mẫu đa biến, ví dụ Maximum Mean Discrepancy (MMD) với kernel xác định.

Với MMD, biểu thức bình phương ở mức phân phối là:

\[
\operatorname{MMD}^2(P,Q)
=\mathbb E_{x,x'\sim P}[k(x,x')]
+\mathbb E_{y,y'\sim Q}[k(y,y')]
-2\mathbb E_{x\sim P,y\sim Q}[k(x,y)].
\]

Mọi kỳ vọng cần các cặp mẫu được lấy phù hợp với giả định và cách ước lượng. Chọn kernel, bandwidth, cỡ mẫu và cách lấy mẫu có thể ảnh hưởng lớn đến kết quả. Khi encoder \(f_\theta\) được cập nhật, **tọa độ biểu diễn có thể đổi**; để so sánh drift embedding giữa hai cửa sổ một cách rõ ràng, nên cố định phiên bản encoder hoặc có cơ chế căn chỉnh được kiểm chứng.

## 7. Bài thực hành: đo drift theo một baseline cố định

Đoạn Python sau chỉ dùng thư viện chuẩn; nó minh họa cách xác định bin bằng baseline, đếm tần suất, tính TVD và đóng gói một bản ghi giám sát nhỏ. Dữ liệu được tạo **trực tiếp trong mã** để có thể tính tay và đối chiếu.

~~~python
from bisect import bisect_right
from datetime import datetime, timezone
from math import isfinite
import json

# Biên nhóm cố định: (-inf, 0.3), [0.3, 0.7), [0.7, +inf).
edges = [0.3, 0.7]

reference = [0.15] * 40 + [0.50] * 40 + [0.90] * 20
current = [0.15] * 20 + [0.50] * 30 + [0.90] * 50

def histogram(values, boundaries):
    if not values:
        raise ValueError("Không thể đo drift khi không có quan sát")
    if boundaries != sorted(boundaries) or len(set(boundaries)) != len(boundaries):
        raise ValueError("Biên nhóm phải tăng nghiêm ngặt")
    counts = [0] * (len(boundaries) + 1)
    for value in values:
        if not isfinite(value):
            raise ValueError("Có giá trị không hữu hạn; kiểm tra riêng")
        # Giá trị đúng bằng biên được xếp vào nhóm bên phải.
        counts[bisect_right(boundaries, value)] += 1
    total = sum(counts)
    proportions = [count / total for count in counts]
    return counts, proportions

ref_counts, p = histogram(reference, edges)
cur_counts, q = histogram(current, edges)

tvd = 0.5 * sum(abs(a - b) for a, b in zip(p, q))

report = {
    "metric": "binned_total_variation",
    "feature": "mean_image_brightness",
    "feature_definition": "brightness in [0,1], same preprocessing",
    "baseline_id": "brightness_ref_v1",
    "monitor_window": "demo_current_window",
    "generated_at_utc": datetime.now(timezone.utc).isoformat(),
    "bin_edges": edges,
    "reference_count": len(reference),
    "current_count": len(current),
    "reference_bin_counts": ref_counts,
    "current_bin_counts": cur_counts,
    "reference_proportions": p,
    "current_proportions": q,
    "tvd": tvd,
}

print(json.dumps(report, indent=2, ensure_ascii=False))
assert ref_counts == [40, 40, 20]
assert cur_counts == [20, 30, 50]
assert abs(tvd - 0.30) < 1e-12
~~~

**Đọc kết quả:** TVD bằng 0.30 đối với ba nhóm độ sáng. Để dùng trong sản phẩm thật, cần thêm thông tin về phiên bản pipeline, schema, thời gian sự kiện, tần suất cập nhật, số bản ghi lỗi và phân phối theo phân đoạn. Không nên dùng \`datetime.now()\` làm **thời gian xảy ra sự kiện**; nó chỉ là thời gian tạo báo cáo.

**Một quyết định thiết kế quan trọng:** các \`edges\` phải được cố định từ baseline hoặc chính sách đo đã chốt. Nếu tự tính lại các quantile riêng cho current, hai histogram không còn cùng hệ quy chiếu và có thể che giấu thay đổi phân phối.

### 7.1. Cảnh báo đi kèm mức tin cậy vận hành

Một cảnh báo nên trả lời:

- **Thay đổi gì?** Trường, đơn vị, baseline, cửa sổ current, phép đo và giá trị.
- **Mẫu đủ tin cậy chưa?** Số mẫu, độ bao phủ, tỷ lệ lỗi, nhóm liên quan và độ trễ dữ liệu.
- **Đáng chú ý đến mức nào?** So với biến thiên lịch sử ở các cửa sổ tương tự, ý nghĩa nghiệp vụ và chi phí báo động giả.
- **Có tác động không?** Metric mô hình khi nhãn đến đủ; phân bố xác suất dự đoán hoặc chỉ số proxy trước đó.
- **Ai xử lý?** Chủ sở hữu pipeline, dữ liệu nguồn và mô hình; ngưỡng và quy trình phản hồi.

**Ngưỡng cảnh báo nên được hiệu chuẩn** từ những cửa sổ lịch sử ổn định cùng kiểu ngày/tuần/mùa, sau đó kiểm tra với các ca thay đổi thực tế. Một thay đổi nhỏ nhưng kéo dài hoặc chỉ ảnh hưởng một nhóm trọng yếu có thể đáng quan tâm hơn một biến động lớn ngắn hạn của toàn bộ dữ liệu.

## 8. Thực hành tạo manifest và checksum bằng Python

Ví dụ sau kiểm tra hash SHA-256 cho các artifact đã tồn tại và xuất một manifest riêng. Nó minh họa **dấu vân tay của tệp**, không thay thế một hệ thống versioning toàn diện.

Giả sử bạn đã chuẩn bị hai artifact đầu vào tại \`data/raw/images_index.csv\` và \`data/labels/annotations.csv\`. Chương trình sẽ báo lỗi rõ ràng nếu không tìm thấy chúng, tránh việc âm thầm tạo ra manifest sai.

~~~python
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json

ARTIFACTS = [
    Path("data/raw/images_index.csv"),
    Path("data/labels/annotations.csv"),
]

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

manifest = {
    "dataset_id": "leaf_images_example",
    "dataset_version": "snapshot-001",
    "created_at_utc": datetime.now(timezone.utc).isoformat(),
    "schema_version": "schema-v1",
    "label_policy_version": "labels-v1",
    "pipeline_revision": "replace-with-exact-code-commit",
    "split_rule": "group-by-farm, split-v1",
    "artifacts": [],
}

for path in ARTIFACTS:
    if not path.is_file():
        raise FileNotFoundError(f"Missing source artifact: {path}")

    manifest["artifacts"].append({
        "path": path.as_posix(),
        "size_bytes": path.stat().st_size,
        "sha256": sha256_file(path),
    })

out = Path("data/manifests/leaf_images_snapshot-001.json")
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(
    json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True)
    + "\n",
    encoding="utf-8",
)
print(f"Manifest created: {out}")
~~~

Trong quy trình thực tế, thay các giá trị \`replace-with-...\` bằng mã phiên bản xác thực, gắn thông tin về quyền sử dụng, timestamp sự kiện, các ID split hoặc checksum split và tham số transform. Để quản lý đồng thời các phiên bản, lưu manifest và artifact dưới ID mới, tránh ghi đè bản đã dùng trong các run cũ.

### 8.1. Đảm bảo version gắn với run huấn luyện

Tại thời điểm bắt đầu train, ghi rõ:

~~~text
experiment_id         = cnn_brightness_2026_12
model_architecture    = CNN-baseline-v2
dataset_id            = leaf_images_example
dataset_version       = snapshot-001
manifest_sha256       = <hash-of-manifest-file>
preprocess_revision   = <code-commit-of-preprocessing>
train_split_revision  = split-v1
seed                  = 2026
loss                  = cross_entropy
evaluation_dataset    = validation@split-v1
checkpoint_reference  = <immutable-model-artifact-id>
~~~

Các giá trị trong dấu \`<...>\` chỉ là chỗ điền vào. Mỗi chỉ số đánh giá cũng nên liên kết tới **checkpoint cụ thể** và phiên bản tập đánh giá; không mặc định chỉ có một checkpoint cho cả run.

Một manifest của dataset không bảo đảm toàn bộ run tất định: còn có trạng thái số ngẫu nhiên, thứ tự batch, phiên bản backend và các phép toán không quyết định. Khi cần tái lập chặt chẽ, phải ghi những yếu tố này cùng hạn chế môi trường.

## 9. Theo dõi thay đổi theo loại dữ liệu học sâu

Các dữ liệu đa phương thức có đặc trưng và cơ chế drift khác nhau. Bảng sau đưa ra các phép theo dõi khởi đầu.

| Miền dữ liệu | Nguồn/phiên bản cần truy vết | Dấu hiệu cần theo dõi | Điều kiện đo đúng |
|---|---|---|---|
| **Ảnh** | Camera, mã thiết bị, độ phân giải, phiên bản nhãn, phép resize/augmentation | Độ sáng, độ sắc nét, phân bố kênh màu, kích thước, embedding ảnh | Phân biệt ảnh raw với ảnh sau transform; giám sát theo thiết bị và điều kiện chụp. |
| **Âm thanh** | Thiết bị thu, sample rate, codec, thời lượng, phiên bản transcript | Độ ồn, năng lượng, thời lượng, tỷ lệ câm/lỗi, embedding âm thanh | Quy đổi sample rate và window đúng; tránh nhầm gain với nội dung lời nói. |
| **Văn bản** | Nguồn tài liệu, ngôn ngữ, thời gian, phiên bản tokenizer/nhãn | Phân bố ngôn ngữ, độ dài token, tỷ lệ từ mới, embedding câu, nhóm chủ đề | Cố định tokenizer/encoder khi so sánh theo thời gian hoặc ghi phiên bản rõ ràng. |
| **Chuỗi thời gian** | Sensor, tần suất thu, timezone, thời gian sự kiện, phiên bản feature window | Missing rate, mức nền, mùa vụ, dao động, độ trễ, lỗi theo horizon | So cùng khung giờ/mùa; tách dữ liệu đến muộn với giá trị thực. |
| **Đồ thị** | Quy tắc tạo nút/cạnh, snapshot đồ thị, thời gian phát sinh liên kết | Phân bố bậc nút, tỷ lệ cạnh mới, loại nút/cạnh, thành phần liên thông, embedding | So snapshot có cùng quy tắc trích xuất; tránh rò rỉ cạnh tương lai. |

### 9.1. Trường hợp văn bản và tokenizer

Giả sử tăng tỷ lệ token \`[UNK]\` hoặc các token con hiếm sau khi một lĩnh vực mới xuất hiện. Đây là dấu hiệu thay đổi đầu vào, nhưng cách đo phụ thuộc phiên bản tokenizer. Nếu chính tokenizer được cập nhật, việc so sánh trực tiếp số lượng token hoặc tỷ lệ token hiếm với phiên bản cũ thường không còn cùng ý nghĩa.

Có thể lưu một bộ câu đối chứng cố định để chạy qua cả tokenizer cũ và mới, từ đó tách **thay đổi thuật toán mã hóa** khỏi **thay đổi dữ liệu đầu vào**.

### 9.2. Trường hợp chuỗi thời gian và mùa vụ

Một mô hình dự báo tiêu thụ điện có thể thấy phân phối nhu cầu ban đêm khác ban ngày hoặc mùa nóng khác mùa lạnh. Nếu baseline là tháng mát còn current là tháng nóng, một kiểm định drift có thể báo đúng rằng phân phối khác nhưng không có sự cố vận hành.

Giải pháp là so sánh **cùng điều kiện có ý nghĩa**: cùng giờ, thứ trong tuần, mùa hoặc điều kiện thời tiết (nếu có dữ liệu phù hợp), đồng thời theo dõi hiệu năng dự báo khi giá trị thật xuất hiện. Cần giữ thứ tự thời gian và độ trễ nhãn trong mọi phép đo.

### 9.3. Trường hợp đồ thị động

Trong bài toán dự đoán cạnh hoặc phân loại nút, đồ thị có thể lớn dần. Nếu số nút và loại cạnh thay đổi, cả phân phối bậc nút lẫn embedding có thể thay đổi. Cần lưu phiên bản **graph snapshot**, quy tắc xây dựng cạnh, thời điểm cắt dữ liệu và chính sách dùng hàng xóm khi dự đoán.

Trong thiết lập **transductive**, mô hình có thể được phép nhìn thấy cấu trúc của các nút chưa có nhãn, còn trong **inductive**, mục tiêu có thể là tổng quát hóa sang các nút/đồ thị mới. Việc dùng cạnh không được phép trong bài kiểm thử tương lai có thể gây rò rỉ dù không trực tiếp đọc nhãn test.

## 10. Từ cảnh báo đến hành động

Giám sát phân phối có ích khi được nối với một quy trình xử lý có trách nhiệm:

~~~mermaid
flowchart TD
    W["Đã nhận cửa sổ dữ liệu"] --> V{"Schema, tính đầy đủ, phiên bản đúng?"}
    V -->|Không| Q["Xử lý sự cố chất lượng/nguồn"]
    V -->|Có| D["Đo drift với baseline phù hợp"]
    D --> C{"Đủ bằng chứng thay đổi đáng kể?"}
    C -->|Chưa| K["Theo dõi tiếp, ghi nhận độ bất định"]
    C -->|Có| I["Phân tích phân đoạn & nguyên nhân"]
    I --> E{"Có nhãn/feedback đủ tin cậy?"}
    E -->|Có| F["Đánh giá hiệu năng mô hình"]
    E -->|Chưa| P["Theo dõi proxy, chờ nhãn đến"]
    F --> A["Quyết định xử lý và kiểm thử"]
    P --> A
    A --> R["Cập nhật phiên bản nếu thay đổi được chấp nhận"]
~~~

### 10.1. Một ví dụ xử lý có thứ tự

Một dịch vụ phân loại ảnh phát hiện tỷ lệ ảnh thiếu sáng tăng rõ rệt:

1. **Xác minh phiên bản:** kiểm tra camera, thời điểm, quy tắc resize và chuẩn hóa có bị đổi không.
2. **Kiểm tra chất lượng:** đếm ảnh lỗi, ảnh không đọc được, giá trị pixel bất thường; xem ảnh mẫu.
3. **Phân tích nhóm:** liệu chỉ một dòng camera hoặc ca vận hành bị ảnh hưởng?
4. **Kiểm tra metric:** khi có nhãn thật, tính accuracy/F1 theo nhóm thiếu sáng và nhóm bình thường.
5. **Chọn biện pháp:** sửa lỗi camera/pipeline nếu có; nếu thay đổi thực, cân nhắc augmentation, bổ sung dữ liệu được phép sử dụng hoặc hiệu chỉnh mô hình.
6. **Đánh giá lại:** so sánh cùng tập kiểm thử đã cố định và một tập đánh giá đại diện tình huống mới.
7. **Ghi phiên bản:** nếu cập nhật preprocessing, nhãn hay dữ liệu train, phát hành artifact/manifest mới và liên kết đến checkpoint mới.

**Drift không tự động đồng nghĩa “phải retrain”.** Có trường hợp chỉ cần sửa pipeline, thay baseline mùa vụ, chờ nhãn đến hoặc cải thiện khâu thu thập. Ngược lại, hiệu năng có thể suy giảm ngay cả khi vài đặc trưng đơn lẻ không báo drift.

### 10.2. Đừng chỉ theo dõi một con số toàn cục

Một chỉ số tổng thể có thể che khuất thay đổi theo nhóm. Ví dụ 95% dữ liệu đến từ thiết bị A ổn định, 5% đến từ thiết bị B mới nhưng độ chính xác trên B giảm mạnh. Metric gộp có thể gần như không đổi.

Nên theo dõi các nhóm có ý nghĩa thực tế, kiểm soát cỡ mẫu tối thiểu và tránh công bố chỉ số nhóm quá nhỏ có thể làm lộ thông tin. Khi giám sát rất nhiều đặc trưng, số lượng cảnh báo giả tăng lên; cần xem xét hiệu chỉnh ngưỡng và ưu tiên những chỉ số có liên hệ rõ với mục tiêu mô hình.

## 11. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| Ghi tên tập nhưng không có checksum hoặc snapshot | Không biết nội dung đã thay đổi chưa | Lưu URI/ID bất biến và dấu kiểm tra toàn vẹn. |
| Chỉ version dữ liệu raw, bỏ quên nhãn và transform | Cùng raw nhưng kết quả train khác | Version nhãn, phép chia, code, tham số và môi trường liên quan. |
| Đổi phương pháp chuẩn hóa mà vẫn so drift trên đặc trưng sau chuẩn hóa | So hai hệ tọa độ không tương thích | So raw trước; giữ version/encoder cố định hoặc căn chỉnh có kiểm chứng. |
| Chia ngẫu nhiên theo hàng khi các mẫu có quan hệ | Rò rỉ giữa train và validation | Dùng group/time split phù hợp với câu hỏi đánh giá. |
| Tính thống kê chuẩn hóa từ toàn bộ train + validation/test | Thông tin đánh giá rò vào train | Fit chỉ trên train; lưu tham số và áp dụng nhất quán. |
| Lấy baseline bất kỳ không xét mùa vụ | Cảnh báo giả do thay đổi định kỳ | Chọn cửa sổ tham chiếu tương đồng và kiểm chứng lịch sử. |
| Xem p-value nhỏ là suy giảm hiệu năng chắc chắn | Dễ báo động giả khi cỡ mẫu lớn | Báo cả kích thước hiệu ứng, cỡ mẫu và metric chất lượng. |
| Bỏ các bản ghi lỗi trước khi đo mà không ghi tỷ lệ lỗi | Che giấu vấn đề chất lượng nguồn | Theo dõi riêng số bản ghi thiếu, hỏng, bị loại. |
| Chỉ xem phân phối dự đoán và suy ra phân phối nhãn | Có thể lẫn thiên lệch của mô hình với thực tế | Đợi nhãn đáng tin cậy hoặc dùng phương pháp ước lượng có giả định rõ. |
| Tự động retrain ngay khi drift vượt ngưỡng | Có thể huấn luyện trên dữ liệu lỗi hoặc gây suy giảm | Phân tích nguyên nhân, xác nhận nguồn, đánh giá ngoại tuyến trước khi triển khai. |

## 12. Bài tập tự luyện

**Bài 1 — Lineage.** Một mô hình nhận dạng tiếng nói được huấn luyện với tệp âm thanh v2, transcript v3, phép đổi sample rate v1 và split theo người nói. Sau đó nhóm sửa transcript của 20 bản ghi nhưng vẫn giữ tên dataset v2. Hãy nêu thành phần nào phải tăng phiên bản, metadata nào cần lưu và lý do không nên ghi đè checkpoint cũ.

**Bài 2 — Tính drift.** Có hai nhóm tài liệu “ngắn” và “dài”. Phân phối baseline là \(p=(0.7,0.3)\), current là \(q=(0.4,0.6)\). Tính TVD. Có thể kết luận bộ phân loại văn bản sẽ giảm accuracy từ con số này không?

**Bài 3 — Leakage.** Với dữ liệu chuỗi thời gian theo từng cửa hàng, nhóm nghiên cứu (a) chuẩn hóa trên toàn bộ lịch sử gồm cả giai đoạn test, (b) chia ngẫu nhiên từng ngày vào train/test, (c) báo accuracy từ một mốc trong tương lai. Hãy phân tích vì sao (a) và (b) có thể làm sai đánh giá và đề xuất phép chia thay thế.

**Bài 4 — Chọn baseline.** Tỷ lệ truy vấn bằng tiếng Anh tăng vào tháng 12. Hãy đề xuất hai baseline khác nhau và giải thích khi nào nên ưu tiên so với tháng 11 hoặc tháng 12 của năm trước. Cần đối chiếu metric nào nếu mô hình là bộ truy xuất văn bản?

**Bài 5 — Cảnh báo vận hành.** Drift trên embedding ảnh tăng sau khi cập nhật bộ mã hóa từ encoder-v1 sang encoder-v2. Chưa có nhãn mới, còn thống kê độ sáng ảnh raw ổn định. Hãy nêu ít nhất ba kiểm tra nên làm trước khi kết luận nguồn ảnh đã thay đổi.

<details>
<summary>Gợi ý đáp án tự đối chiếu</summary>

1. Phải version **nhãn** và dataset dẫn xuất sau khi thay nhãn, đồng thời ghi hash của transcript, quy tắc xử lý, split, liên kết run/checkpoint. Checkpoint cũ cần tiếp tục tham chiếu đúng phiên bản nhãn ban đầu để có thể tái lập và so sánh.
2. \(D_{\mathrm{TV}}=\frac12(|0.7-0.4|+|0.3-0.6|)=\frac12(0.3+0.3)=0.30\). Không thể kết luận accuracy giảm chỉ từ drift đầu vào; cần kiểm tra khả năng mô hình xử lý văn bản dài và metric trên dữ liệu có nhãn.
3. (a) làm thống kê của tương lai tác động lên tiền xử lý trong quá khứ. (b) có thể để các ngày tương lai hoặc bản ghi liên quan nằm trong train của mẫu test, khiến kiểm tra không mô phỏng dự báo thực. Nên dùng mốc thời gian: train trước, validation sau, test cuối; tính mọi biến đổi chỉ từ train tại mốc tương ứng.
4. So tháng 11 giúp phát hiện dịch chuyển ngắn hạn; so tháng 12 năm trước giúp kiểm soát mùa vụ nếu nguồn và cách xử lý còn tương thích. Cần thêm recall@k, MRR hoặc nDCG tùy định nghĩa truy xuất, trên tập truy vấn có nhãn relevance và theo từng ngôn ngữ.
5. Xác minh version encoder và cùng preprocessing; chạy cùng bộ ảnh cố định qua cả hai encoder; phân tích drift trên raw features và ở từng model space với baseline được mã hóa lại bằng đúng encoder; kiểm tra schema, tỷ lệ lỗi, thiết bị nguồn và chất lượng ảnh. Không so embedding khác hệ tọa độ như thể chúng cùng biểu diễn.

</details>

## Tổng kết kiến thức cần nhớ

- **Nguồn gốc và lineage** cho biết một tensor, dataset, run hoặc checkpoint được tạo từ những nguồn và phép biến đổi nào.
- **Phiên bản dữ liệu** gồm dữ liệu raw, nhãn, split, preprocessing, cấu hình và code; manifest kết hợp dấu kiểm tra toàn vẹn để xác định đúng artifact.
- **Drift** là sự khác biệt giữa các phân phối theo một định nghĩa cụ thể, khác với lỗi dữ liệu và không tự nó chứng minh suy giảm chất lượng mô hình.
- **Baseline, cửa sổ quan sát, đơn vị, nhóm dữ liệu và phiên bản biểu diễn** phải nhất quán trước khi tính hoặc so sánh bất kỳ thống kê drift nào.
- **Các phép đo** như TVD, KS, Wasserstein, PSI hoặc MMD mang thông tin khác nhau; cần xem cỡ mẫu, giả định và mục tiêu ứng dụng.
- **Quy trình phản hồi** nên kiểm tra nguồn và pipeline, phân đoạn dữ liệu, đối chiếu hiệu năng khi có nhãn, sau đó mới quyết định sửa lỗi, thu thập bổ sung hay huấn luyện lại.
