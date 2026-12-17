# Kiểm kê nguồn dữ liệu, nhãn và điều kiện được phép sử dụng

Một mô hình Deep Learning có thể đạt điểm đánh giá cao nhưng vẫn không đủ điều kiện triển khai nếu dữ liệu huấn luyện thiếu nguồn gốc, nhãn không đáng tin hoặc chưa được phép dùng cho mục đích dự định. Ví dụ: có thể tải ảnh từ một trang web không có nghĩa là được quyền dùng ảnh đó để huấn luyện thương mại; dữ liệu cuộc gọi được phép phân tích chất lượng dịch vụ chưa chắc được phép dùng để tạo giọng nói tổng hợp.

Bài học thuộc chương **Dữ liệu và pipeline** của mô-đun **AI_DEEP_LEARNING**. Phạm vi mô-đun là thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng thực nghiệm. Những thí nghiệm đó chỉ có thể tái lập và đánh giá công bằng khi biết **dữ liệu từ đâu, nhãn có ý nghĩa gì và nguồn được phép dùng để làm gì**.

> **Nguyên tắc:** Truy cập được dữ liệu không đồng nghĩa với có quyền sử dụng cho mọi hoạt động. Nếu chưa xác minh được quyền và điều kiện đối với mục đích cụ thể, giữ nguồn ở trạng thái chờ đánh giá; không tự động đưa vào tập huấn luyện.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Lập sổ kiểm kê nguồn, bản chụp dữ liệu, bộ nhãn và các tập dữ liệu dẫn xuất.
2. Ghi nhận chuỗi nguồn gốc (*provenance*) và lịch sử biến đổi (*lineage*) để truy vết một mẫu từ nơi phát sinh tới lần huấn luyện.
3. Thiết kế định nghĩa nhãn, hướng dẫn gán nhãn, kiểm tra bất đồng và đánh giá chất lượng nhãn.
4. Phân biệt quyền truy cập, sao lưu, tiền xử lý, gán nhãn, huấn luyện, đánh giá, triển khai, chia sẻ và công bố.
5. Thiết lập bước kiểm tra điều kiện sử dụng trước khi pipeline ingest, train, evaluate hoặc publish dữ liệu.

## 2. Đối tượng kiểm kê và đơn vị quản lý

Không nên coi “dataset” là một khối không thể tách. Một dự án thường có những đối tượng sau:

| Đối tượng | Ví dụ | Lý do phải nhận diện riêng |
| --- | --- | --- |
| **Nguồn** (*source*) | Camera nội bộ, API đối tác, kho tài liệu được cấp phép | Mỗi nguồn có chủ thể cung cấp và điều kiện sử dụng khác nhau. |
| **Bản chụp** (*snapshot*) | Dữ liệu cảm biến trong tháng 3, bản xuất ngày 01/04 | Nguồn có thể thay đổi; cần biết bản nào được dùng tại thời điểm nào. |
| **Dữ liệu dẫn xuất** | Ảnh resize, audio được cắt, văn bản bỏ định danh | Cần biết đã sinh ra từ nguồn và phép biến đổi nào. |
| **Bộ nhãn** (*label set*) | Nhãn vùng lỗi trên ảnh, transcript, nhãn sự kiện | Nhãn có phiên bản, nguồn tạo và mức tin cậy riêng. |
| **Tập phục vụ thí nghiệm** | Train/validation/test, benchmark, embedding | Cần truy ngược từng mẫu và kiểm soát rò rỉ giữa tập. |
| **Artifact mô hình** | Checkpoint, báo cáo đánh giá, mô hình triển khai | Một số nguồn có thể hạn chế chia sẻ dữ liệu dẫn xuất hoặc sản phẩm học từ nguồn. |

Với mỗi **nguồn + phiên bản + phạm vi quyền**, cần có bản ghi riêng. Nếu một dataset được ghép từ ba nguồn với quyền khác nhau, dataset tổng hợp có thể dùng một mã chung, nhưng từng mẫu vẫn phải truy ngược đến nguồn gốc và điều kiện thích hợp.

Ví dụ quy ước ID minh họa:

- `source_id: SRC_CAM_A` — hệ thống hoặc đơn vị phát sinh dữ liệu.
- `snapshot_id: SNAP_CAM_A_2026_03` — bản chụp nguồn cố định.
- `labelset_id: LAB_DEFECT_V2` — bộ nhãn kèm phiên bản quy tắc.
- `dataset_id: DS_DEFECT_V3` — dữ liệu đã lọc, ghép nhãn, chia tập.
- `run_id: RUN_RESNET_042` — lần thử nghiệm sử dụng dataset đó.

Các ID ở đây **chỉ là ví dụ giả định**.

## 3. Trường tối thiểu trong sổ kiểm kê

Một sổ kiểm kê tốt cần trả lời được **ai cung cấp, thu thập bằng cách nào, dùng cho mục tiêu gì, có bằng chứng cho phép nào, ai đã duyệt và khi nào phải đánh giá lại**.

| Nhóm thông tin | Trường gợi ý | Nội dung cần ghi |
| --- | --- | --- |
| Định danh | `source_id`, `snapshot_id`, `version` | Mã ổn định và phiên bản nguồn cụ thể. |
| Chủ thể phụ trách | `provider`, `owner`, `steward` | Bên cung cấp, chủ thể chịu trách nhiệm và người quản lý. |
| Xuất xứ | `origin`, `collection_method`, `collection_period` | Phương thức thu thập, thời gian sự kiện và thời gian nhận dữ liệu. |
| Cấu trúc | `modality`, `schema_version`, `format`, `records` | Ảnh, audio, text, chuỗi hoặc graph; số mẫu, định dạng và schema. |
| Tính toàn vẹn | `manifest_id`, `checksum`, `storage_ref` | Danh sách mẫu, checksum, vị trí lưu có phân quyền. |
| Mục đích | `intended_purpose`, `prohibited_purposes` | Mục tiêu đang duyệt và các hành động/mục tiêu bị hạn chế. |
| Bằng chứng quyền | `rights_basis`, `evidence_ref` | Giấy phép, hợp đồng hoặc hồ sơ thẩm định phù hợp. |
| Phạm vi quyền | `allowed_actions`, `commercial_use` | Hành động nào được phép, có được thương mại hóa hay không. |
| Giới hạn | `expiry`, `geography`, `third_party_transfer` | Thời hạn, phạm vi địa lý, điều kiện chuyển giao/thuê xử lý. |
| Quyền riêng tư | `personal_data`, `sensitive_data`, `purpose_basis` | Có dữ liệu cá nhân/nhạy cảm không và căn cứ xử lý được ghi nhận. |
| Lưu giữ | `retention_review_date`, `deletion_process` | Mốc tái đánh giá, xóa dữ liệu hoặc gia hạn. |
| Nhãn | `labelset_id`, `label_schema_version`, `annotation_source` | Đơn vị gán nhãn, định nghĩa nhãn và xuất xứ. |
| Chất lượng | `quality_report`, `duplicates`, `missingness` | Kiểm tra thiếu, trùng, sai định dạng và sai lệch lấy mẫu. |
| Phê duyệt | `review_status`, `reviewer`, `reviewed_at` | Quyết định, người có thẩm quyền và ngày đánh giá. |

**Không ghi “nguồn: Internet” hoặc “giấy phép: công khai”** như bằng chứng đầy đủ. Bản ghi cần tham chiếu tới tài liệu có thể kiểm tra: giấy phép và phiên bản áp dụng, hợp đồng hoặc phụ lục, quy trình đồng ý, quy định nội bộ, bản lưu điều khoản phù hợp. Bằng chứng nhạy cảm có thể nằm trong kho bảo mật; sổ kiểm kê chỉ trỏ tới mã tham chiếu.

## 4. Provenance và lineage: giữ được đường truy vết

**Provenance** trả lời: *dữ liệu đến từ đâu, do ai/công cụ nào thu thập, theo điều kiện nào?* **Lineage** trả lời: *dữ liệu thô đã đi qua những bước nào để trở thành dữ liệu mô hình dùng?*

```mermaid
flowchart LR
    A[Nguồn và căn cứ quyền] --> B[Snapshot thô]
    B --> C[Làm sạch và lọc]
    D[Quy ước nhãn và người gán] --> E[Gán nhãn và kiểm tra]
    C --> E
    E --> F[Dataset đã duyệt]
    F --> G[Train val test]
    G --> H[Huấn luyện và đánh giá]
    H --> I[Checkpoint và báo cáo]
```

Mỗi phép biến đổi nên ghi đầu vào, phiên bản mã/config, thời gian thực thi, đầu ra, số mẫu bị loại và lý do. Bản chụp bất biến giúp so sánh hai kiến trúc trên **đúng cùng một tập dữ liệu**. Khi phải thu hồi một nguồn, đường truy vết cho biết những bản dẫn xuất, thí nghiệm và checkpoint nào liên quan.

Một manifest thực hành thường chứa danh sách ID mẫu, ID nguồn, phiên bản nhãn, checksum, split và thời điểm tạo. Checksum giúp phát hiện thay đổi tệp nhưng **không chứng minh quyền sử dụng**; cũng không thay thế bảo vệ dữ liệu cá nhân.

Tránh sửa âm thầm một snapshot đã được dùng để công bố kết quả. Khi thêm, xóa hoặc hiệu chỉnh bản ghi, tạo phiên bản dữ liệu mới và duy trì lịch sử thay đổi phù hợp.

## 5. Khác biệt khi kiểm kê theo loại dữ liệu

| Dữ liệu | Đơn vị và nhãn thường gặp | Rủi ro và kiểm tra đặc thù |
| --- | --- | --- |
| **Ảnh/video** | Ảnh, frame, bounding box, segmentation mask, keypoint | Quyền ảnh, đối tượng trong ảnh, khuôn mặt/biển số, ảnh gần trùng, ảnh cắt từ cùng ảnh gốc. |
| **Âm thanh** | Đoạn ghi, transcript, nhãn người nói, sự kiện âm thanh | Quyền với bản ghi và giọng nói, hội thoại cá nhân, chất lượng transcript, đoạn lấy từ cùng cuộc gọi. |
| **Văn bản** | Tài liệu, câu, token, sentiment, NER, câu hỏi–đáp án | Bản quyền, bí mật nội bộ, thông tin cá nhân, quyền train khác quyền tìm kiếm hoặc đọc. |
| **Chuỗi thời gian** | Bản ghi tại mốc thời gian, cửa sổ, nhãn dự báo/bất thường | Múi giờ, lỗi đồng hồ, tính liên tục, leakage từ tương lai, nhãn có sau thời điểm dự báo. |
| **Đồ thị** | Nút, cạnh, bộ ba tri thức; nhãn nút/cạnh/đồ thị | Thông tin nhận dạng qua quan hệ, cạnh nhạy cảm, leakage qua liên kết giữa các tập. |

Ví dụ, mô hình dự báo hỏng máy có thể sử dụng giá trị rung và nhiệt độ, nhưng trường `operator_id` liên kết tới người vận hành có thể là dữ liệu cá nhân. Phải đánh giá quyền và mục đích xử lý riêng thay vì đưa tất cả cột vào feature.

## 6. Kiểm kê và kiểm soát chất lượng nhãn

Một nhãn không chỉ là giá trị `0` hay `1`. Nó là **khẳng định về dữ liệu theo một quy tắc cụ thể**, được tạo bởi người, hệ thống luật, mô hình khác hoặc sự kiện đo được. Vì vậy, dữ liệu đầu vào và **nguồn nhãn** có thể có các quyền và sai sót khác nhau.

### Hồ sơ bắt buộc cho một bộ nhãn

| Trường | Câu hỏi cần trả lời |
| --- | --- |
| `task_type` và `label_unit` | Phân loại ảnh, phát hiện đối tượng, ASR, NER, dự báo hay link prediction? Nhãn gắn với ảnh, token, cửa sổ thời gian, nút hay cạnh? |
| `classes` / `ontology_version` | Tập nhãn gồm những lớp nào, mỗi lớp được định nghĩa ra sao? |
| `guideline_version` | Hướng dẫn gán nhãn và xử lý trường hợp biên ở phiên bản nào? |
| `annotation_source` | Người có chuyên môn, nhà thầu, quy tắc, mô hình sinh nhãn hoặc nhãn sẵn có từ đối tác? |
| `annotated_at` / `reviewed_by` | Ai/đơn vị nào gán, lúc nào, ai phân xử? |
| `confidence` / `quality_flags` | Mức tin cậy và lý do cần xem lại? |
| `rights_reference` | Có được sử dụng và chia sẻ bộ nhãn, đặc biệt nếu thuê ngoài gán nhãn không? |

### Ví dụ định nghĩa nhãn

Giả sử bài toán **phát hiện tiếng va đập bất thường của máy** với audio 2 giây. Các lớp sau chỉ là **quy ước minh họa**, phải được chuyên gia của dự án thật xác nhận.

| Nhãn | Quy tắc | Trường hợp không rõ |
| --- | --- | --- |
| `normal` | Máy chạy đều, không có sự kiện va đập đáng chú ý | Nếu có âm lạ nhưng tín hiệu không rõ, chuyển `needs_review`. |
| `impact` | Có tiếng va đập phù hợp định nghĩa của chuyên gia | Ghi khoảng thời gian sự kiện nếu bài toán cần định vị. |
| `unusable` | Tệp hỏng, mất tín hiệu hoặc méo quá mức | Không dùng như âm thanh bình thường; giữ dấu vết loại mẫu. |

Nếu ảnh quá mờ hoặc đoạn audio quá nhiễu, không nên gán `normal` chỉ vì không quan sát thấy lỗi. Nên có nhãn **không xác định** hoặc cờ loại mẫu, tách khỏi nhãn phủ định có căn cứ.

### Quy trình đảm bảo chất lượng nhãn

1. **Chọn mẫu pilot đa dạng:** bao phủ nguồn, thời gian, điều kiện ghi, nhóm trường hợp hiếm và trường hợp biên.
2. **Gán độc lập:** cho ít nhất một phần mẫu được nhiều người đánh giá độc lập; làm rõ tình huống dễ bất đồng.
3. **Đo thỏa thuận:** tỷ lệ đồng thuận, Cohen's kappa khi phù hợp cho hai người/nhãn phân loại, F1 hoặc IoU khi có chuẩn đối chiếu, sai lệch thời gian cho nhãn sự kiện.
4. **Phân xử:** lưu nhãn ban đầu, nhãn được chấp nhận, người phân xử và lý do; không âm thầm ghi đè lịch sử.
5. **Đánh giá theo lát cắt:** phân tích chất lượng theo nguồn, ngôn ngữ, thiết bị, lớp hiếm và điều kiện ghi. Đồng thuận cao chưa chứng minh nhãn đúng nếu quy ước cùng sai.
6. **Phiên bản hóa guideline:** nếu định nghĩa lớp thay đổi, chỉ rõ mẫu bị ảnh hưởng, cập nhật `labelset_id` và đánh giá tác động tới train/test.

**Nhãn yếu** (*weak label*) do luật hoặc mô hình sinh ra hữu ích để mở rộng dữ liệu nhưng phải lưu nguồn, độ tin cậy, tỷ lệ kiểm chứng và phiên bản thuật toán. Không coi tất cả nhãn yếu là *ground truth*.

## 7. Kiểm kê quyền và điều kiện được phép sử dụng

Quyền sử dụng phải được xác minh theo **nguồn + phiên bản + hành động + mục đích + chủ thể dùng + thời điểm**. Một nguồn có thể được phép làm benchmark nghiên cứu nhưng không được phép fine-tune hoặc thương mại hóa.

| Hoạt động | Câu hỏi cần kiểm tra |
| --- | --- |
| `collect` / `access` | Có quyền thu thập bằng API/crawl/thiết bị này không? Người truy cập có đủ quyền không? |
| `store` | Có được lưu, sao lưu, giữ ở vùng/nhà cung cấp này trong khoảng thời gian dự định không? |
| `transform` | Có được lọc, cắt, chuẩn hóa, trích embedding hoặc tạo dữ liệu dẫn xuất không? |
| `annotate` | Có được chuyển dữ liệu tới chuyên gia/nhà thầu, và họ được phép giữ bản sao đến khi nào? |
| `train` | Có được dùng để huấn luyện/tinh chỉnh, với kiểu mô hình và mục đích thương mại dự định không? |
| `evaluate` | Có được dùng làm tập validation/test hoặc benchmark không? |
| `deploy` | Có hạn chế về việc đưa mô hình đã học vào sản phẩm/dịch vụ không? |
| `share` | Có được gửi dữ liệu gốc, nhãn, embedding hoặc dataset dẫn xuất cho đơn vị khác không? |
| `publish` | Có được công khai dữ liệu mẫu, benchmark, nhãn, trọng số hoặc sản phẩm phái sinh không? |
| `retain` / `delete` | Có hạn lưu, điều kiện xóa hoặc ngừng dùng khi quyền thay đổi không? |

**Những phân biệt quan trọng:**

- “Công khai trên Internet” không tự động có nghĩa “được phép huấn luyện mô hình”.
- Có quyền xem một ảnh không đồng nghĩa với quyền sao chép, phân phối lại ảnh hay dùng cho mục đích khác.
- Được phép phân tích cuộc gọi để cải thiện dịch vụ không mặc nhiên được quyền tạo hệ thống bắt chước giọng người.
- Giấy phép dữ liệu mở có thể kèm điều kiện ghi công, chia sẻ theo điều kiện cụ thể, giới hạn mục đích hoặc thương mại. Phải đọc đúng phiên bản giấy phép và phạm vi áp dụng.
- Dữ liệu tổng hợp hoặc do mô hình tạo ra cũng cần kiểm tra nguồn đầu vào, điều khoản công cụ, khả năng lặp lại dữ liệu cá nhân và quyền sử dụng đầu ra.
- Quy tắc cho phép bot truy cập website không thay thế giấy phép sử dụng nội dung; điều khoản dịch vụ và quyền của chủ thể nội dung cần được xét riêng.

Khi tài liệu **thiếu hoặc mơ hồ**, dùng trạng thái `PENDING_REVIEW`. Không suy luận “không thấy cấm thì chắc được phép”. Các kết luận có tính pháp lý cụ thể phải được người có thẩm quyền về quản trị dữ liệu, hợp đồng hoặc pháp chế xác nhận.

### Bằng chứng phù hợp với từng loại nguồn

| Nguồn | Bằng chứng cần xem |
| --- | --- |
| Tự tạo nội bộ | Hồ sơ thu thập, quyền với nội dung, quy định nội bộ và căn cứ xử lý dữ liệu cá nhân nếu có. |
| Đối tác cung cấp | Hợp đồng/phụ lục về mục đích, thời hạn, bên nhận, chia sẻ, lưu giữ và xóa. |
| Dataset công khai | Tên và phiên bản giấy phép, điều kiện của từng thành phần, giới hạn sử dụng và công bố. |
| Website, mạng xã hội | Quyền nội dung, điều khoản truy cập/thu thập, thông tin cá nhân và phạm vi dùng. |
| Gán nhãn thuê ngoài | Quyền xử lý dữ liệu gốc, sở hữu/khai thác kết quả nhãn, nghĩa vụ bảo mật, thời hạn giữ bản sao. |
| Sinh hoặc tổng hợp | Nguồn tạo đầu vào, phương thức sinh, điều khoản dịch vụ và rủi ro tái tạo dữ liệu gốc. |

Quyền đối với tệp, quyền tác giả, điều kiện hợp đồng, nghĩa vụ bí mật và quy định về dữ liệu cá nhân là **các lớp yêu cầu có thể đồng thời áp dụng**. Một hợp đồng cấp quyền sử dụng nội dung chưa chắc giải quyết hết những lớp còn lại.

## 8. Dữ liệu cá nhân và bảo vệ thông tin nhạy cảm

Dữ liệu có thể liên quan đến một người xác định được **trực tiếp hoặc gián tiếp**. Không chỉ tên, email, số điện thoại: khuôn mặt, giọng nói, định danh thiết bị, vị trí, lịch sử tương tác hoặc các mối liên kết cũng có thể nhận diện cá nhân trong bối cảnh cụ thể.

Khi kiểm kê cần:

1. **Xác định mục đích và căn cứ:** nêu rõ hoạt động dự kiến, người chịu trách nhiệm, căn cứ xử lý và điều kiện hạn chế. Không suy ra sự đồng ý chỉ từ việc nội dung từng được đăng công khai.
2. **Tối thiểu hóa dữ liệu:** chỉ thu thuộc tính cần cho mục tiêu. Nếu dự báo lỗi máy không cần tên người vận hành, bỏ tên khỏi pipeline feature.
3. **Phân loại nhạy cảm:** đánh giá dữ liệu sức khỏe, tài chính, vị trí, sinh trắc, trẻ em và những nhóm cần bảo vệ theo quy định áp dụng.
4. **Giảm khả năng nhận diện:** làm mờ, ẩn, tách bảng ánh xạ, tổng hợp hoặc biện pháp phù hợp. **Đổi ID, mã hóa hoặc băm không mặc nhiên làm dữ liệu thành ẩn danh**.
5. **Giới hạn truy cập:** phân quyền theo vai trò, mã hóa khi lưu/truyền, theo dõi truy cập và kiểm soát dịch vụ/nhà thầu được tiếp cận.
6. **Kiểm soát thời hạn và xóa:** có lịch rà soát, quy trình xóa khỏi bản sao/cache/dẫn xuất, người xử lý yêu cầu thay đổi hoặc thu hồi.
7. **Truy vết tác động:** liên kết các bản ghi tới tập huấn luyện và checkpoint để xác định những gì cần rà soát khi quyền sử dụng thay đổi.

Xóa dữ liệu thô khỏi một thư mục **không bảo đảm** mọi ảnh hưởng của dữ liệu ấy đã biến mất khỏi mô hình được huấn luyện trước đó. Cần xử lý riêng bản sao, dataset dẫn xuất và checkpoint liên quan theo chính sách và đánh giá thực tế.

## 9. Cổng kiểm tra trước khi đưa dữ liệu vào pipeline

Một quy trình hiệu quả phải có **trạng thái có nghĩa cụ thể** và cơ chế từ chối khi chưa đủ điều kiện:

```mermaid
flowchart TD
    A[Đề xuất nguồn] --> B[Kiểm kê nguồn và nhãn]
    B --> C{Đủ xuất xứ và bằng chứng quyền?}
    C -- Không --> Q[Giữ cách ly và yêu cầu bổ sung]
    C -- Có --> D{Quyền bao phủ mục đích và hành động?}
    D -- Không hoặc chưa rõ --> Q
    D -- Có --> E[Đánh giá dữ liệu cá nhân và bảo mật]
    E --> F{Điều kiện bảo vệ được đáp ứng?}
    F -- Không --> Q
    F -- Có --> G[Kiểm tra nhãn, chất lượng và leakage]
    G --> H{Đạt tiêu chí?}
    H -- Không --> Q
    H -- Có --> I[Phê duyệt theo phạm vi và phiên bản]
    I --> J[Ingest train hoặc evaluate theo quyền]
```

| Trạng thái | Nghĩa | Quy tắc vận hành |
| --- | --- | --- |
| `PENDING_REVIEW` | Thiếu bằng chứng hoặc chờ quyết định | Chưa dùng cho hoạt động chưa được xác nhận. |
| `APPROVED_SCOPED` | Được duyệt cho **phạm vi chỉ định** | Chỉ chạy hành động, mục đích, môi trường, thời gian đã được duyệt. |
| `RESTRICTED` | Có điều kiện hạn chế/chưa được đáp ứng | Chặn những hành động ngoài phạm vi hoặc chưa thỏa điều kiện. |
| `EXPIRED` | Quyền hoặc lần đánh giá đã hết hiệu lực | Rà soát hoặc gia hạn trước khi thực hiện hoạt động tiếp theo. |
| `REVOKED` | Quyền bị thu hồi hoặc có quyết định ngừng sử dụng | Chặn sử dụng mới và kích hoạt quy trình xử lý nguồn/dẫn xuất liên quan. |

Không dùng chỉ một cờ `public=true` hoặc `license_ok=true` để phê duyệt mọi thao tác. Nguồn có thể chỉ được dùng để **đánh giá nội bộ**, trong khi `train` và `publish` chưa được phép.

Nên kiểm tra lại khi mục đích chuyển từ nghiên cứu sang thương mại; gửi dữ liệu cho nhà thầu hoặc nền tảng khác; thêm nguồn/loại nhãn; giấy phép hết hạn; yêu cầu xóa xuất hiện; hoặc phát hiện nguồn, nhãn, dữ liệu cá nhân có sai sót.

## 10. Mẫu metadata có cấu trúc

Mẫu dưới đây minh họa cách ghi hồ sơ cho **bộ audio máy móc hoàn toàn giả định**. Các quyền ghi trong mẫu chỉ có ý nghĩa nếu dự án thật đã được phê duyệt và có bằng chứng tương ứng.

```yaml
source_id: SRC_FACTORY_AUDIO_A
snapshot_id: SNAP_AUDIO_2026_03
dataset_id: DS_MACHINE_EVENT_V1
modality: audio
provider: "Nhà máy A (giả định)"
owner: "Bộ phận vận hành"
steward: "Phụ trách dữ liệu dự án"
collection_method: "Thiết bị ghi tại khu vực máy"
collection_period: "2026-03-01/2026-03-31"
snapshot_time: "2026-04-01T00:00:00Z"
records: 12000
format: "wav mono 16 kHz"
manifest_ref: "MANIFEST_MACHINE_AUDIO_V1"
labelset_id: LAB_MACHINE_EVENT_V2
label_schema_version: "2"
intended_purpose: "Phát hiện tiếng máy bất thường"
prohibited_purposes:
  - "Nhận dạng hoặc giả giọng người"
rights_basis: "Thỏa thuận nội bộ giả định"
evidence_ref: "EVIDENCE_AUDIO_001"
allowed_actions:
  - store
  - transform
  - annotate_internal
  - train_internal
  - evaluate_internal
commercial_deployment: false
third_party_transfer: false
public_release: false
personal_data_review: "completed_with_conditions"
controls:
  - "Loại đoạn hội thoại không phục vụ mục tiêu"
  - "Phân quyền và ghi log truy cập"
rights_expiry: "2027-03-31"
retention_review_date: "2027-03-31"
review_status: APPROVED_SCOPED
reviewed_at: "2026-04-05"
reviewer: "Người có thẩm quyền (giả định)"
```

Trong hồ sơ thật, `evidence_ref` phải trỏ tới tài liệu được bảo vệ và kiểm soát phiên bản. **Ngày hết hạn quyền** và **ngày phải rà soát lưu giữ** không nhất thiết giống nhau; cần ghi hai loại thông tin riêng nếu chúng có căn cứ khác nhau.

### Ví dụ kiểm tra metadata bằng Python

Đây là bộ lọc kỹ thuật minh họa quy tắc **mặc định từ chối** khi thiếu dữ kiện. Nó không thay thế việc đánh giá giấy phép, dữ liệu cá nhân và ràng buộc hợp đồng của người có thẩm quyền.

```python
from datetime import date


def can_use_source(record: dict, action: str, purpose: str, on_date: date):
    if record.get("review_status") != "APPROVED_SCOPED":
        return False, "Nguồn chưa được phê duyệt"

    if not record.get("evidence_ref"):
        return False, "Thiếu bằng chứng quyền"

    if purpose != record.get("intended_purpose"):
        return False, "Mục đích ngoài phạm vi đã duyệt"

    if action not in (record.get("allowed_actions") or []):
        return False, "Hành động chưa được cấp quyền"

    expiry = record.get("rights_expiry")
    if not expiry:
        return False, "Thiếu mốc xác nhận quyền còn hiệu lực"
    try:
        if on_date > date.fromisoformat(expiry):
            return False, "Quyền đã hết hạn"
    except ValueError:
        return False, "Ngày hết hạn không hợp lệ"

    if record.get("pending_privacy_incident", False):
        return False, "Nguồn đang tạm giữ để kiểm tra sự cố"

    return True, "Khớp metadata đã duyệt; vẫn phải áp dụng điều kiện bảo vệ"


example = {
    "review_status": "APPROVED_SCOPED",
    "evidence_ref": "EVIDENCE_AUDIO_001",
    "intended_purpose": "Phát hiện tiếng máy bất thường",
    "allowed_actions": ["store", "train_internal", "evaluate_internal"],
    "rights_expiry": "2027-03-31",
    "pending_privacy_incident": False,
}

print(can_use_source(
    example, "train_internal", "Phát hiện tiếng máy bất thường",
    date(2026, 6, 1)
))
# (True, 'Khớp metadata đã duyệt; vẫn phải áp dụng điều kiện bảo vệ')

print(can_use_source(
    example, "publish", "Phát hiện tiếng máy bất thường",
    date(2026, 6, 1)
))
# (False, 'Hành động chưa được cấp quyền')
```

Trong hệ thống thật, bộ lọc còn cần thông tin người dùng, môi trường, khu vực, nhà thầu, mục đích chi tiết, hạn lưu giữ, điều kiện xóa và trạng thái thu hồi từ hệ thống quản trị. Giá trị `True` ở ví dụ **chỉ biểu thị điều kiện kỹ thuật đã mã hóa được đáp ứng**, không tự chứng minh tính hợp pháp.

## 11. Kiểm soát leakage khi chia tập và đánh giá

Dù nguồn đã được phép sử dụng, kết quả thí nghiệm vẫn có thể sai vì **rò rỉ dữ liệu** (*data leakage*): thông tin chỉ có sau thời điểm dự báo hoặc từ tập đánh giá bị đưa vào train/feature.

| Nguy cơ | Ví dụ | Cách phòng ngừa |
| --- | --- | --- |
| Trùng train/test | Các crop của cùng một ảnh gốc nằm ở hai tập | Tách theo ảnh gốc trước khi crop/augmentation; phát hiện gần trùng. |
| Rò rỉ theo thực thể | Âm thanh cùng người nói xuất hiện ở train và test | Chia theo người/phiên nếu muốn đo khả năng tổng quát sang thực thể mới. |
| Rò rỉ theo thời gian | Feature dùng số liệu sau thời điểm cần dự báo | Chỉ lấy dữ liệu sẵn có tại thời điểm dự báo; chia theo mốc thời gian. |
| Rò rỉ từ tiền xử lý | Tính mean/std bằng cả train, validation và test | Fit transform trên train rồi áp dụng cho các tập còn lại. |
| Rò rỉ nhãn | Dùng thông tin phiếu sửa chữa **sau** sự cố làm feature dự báo sự cố | Tách rõ thông tin dùng để tạo nhãn và thông tin hợp lệ khi dự báo. |
| Rò rỉ qua đồ thị | Cạnh cần dự đoán xuất hiện trong dữ liệu đầu vào hoặc đường liên kết truyền thông tin | Định nghĩa rõ train graph, cạnh ẩn và điều kiện tách theo tác vụ. |

Một nhãn sự cố được xác minh nhờ phiếu bảo trì lập sau khi máy hỏng có thể dùng để tạo **ground truth**; nhưng các thuộc tính chỉ phát sinh từ phiếu đó về sau không được dùng để dự báo ở thời điểm trước sự cố.

Đối với benchmark của mô hình sinh, nếu bộ câu hỏi/đáp án benchmark đã đi vào dữ liệu tinh chỉnh, điểm số trên bộ đó không còn là phép đo độc lập cho khả năng tổng quát hóa.

## 12. Tình huống thực hành: quyết định dùng nguồn nào

Bảng sau là **tình huống giả định** cho ba dự án nhận biết âm thanh, phân loại ảnh và phân loại văn bản:

| Nguồn | Hồ sơ quyền giả định | Hoạt động nhóm muốn làm |
| --- | --- | --- |
| **A — Âm thanh máy nội bộ** | Đã duyệt train/evaluate **nội bộ**, có kiểm soát dữ liệu người vận hành; không chia sẻ ra ngoài; quyền còn hiệu lực | Huấn luyện phát hiện bất thường trên hạ tầng nội bộ. |
| **B — Ảnh từ diễn đàn** | Truy cập công khai; chưa có bằng chứng quyền huấn luyện hoặc căn cứ xử lý phù hợp | Huấn luyện mô hình ảnh thương mại. |
| **C — Văn bản đối tác** | Hợp đồng chỉ cấp quyền **đánh giá nội bộ**, không cho fine-tune hoặc chuyển cho nhà thầu | Fine-tune mô hình phân loại văn bản. |
| **D — Ảnh theo giấy phép** | Đã xác minh quyền sử dụng để train nội bộ, có nghĩa vụ ghi công; chưa xác nhận quyền phát hành dẫn xuất | Train nội bộ rồi công bố dataset đã xử lý. |

Phân tích:

- **A:** Có thể train **trong phạm vi đã duyệt**, nếu các biện pháp bảo vệ vẫn đạt và nguồn chưa hết hạn.
- **B:** Phải đặt `PENDING_REVIEW`; không dùng để train thương mại chỉ vì có thể tải về.
- **C:** Không đủ quyền fine-tune; chỉ đánh giá nội bộ theo hợp đồng và các điều kiện khác.
- **D:** Có thể train nội bộ nếu đáp ứng điều kiện; **công bố dẫn xuất phải được duyệt riêng**. Không suy ra quyền publish từ quyền train.

Khi so sánh kiến trúc và bộ tối ưu, hãy cố định **phiên bản dữ liệu, nhãn, split, quy tắc tiền xử lý và quyền sử dụng**. Khác biệt ẩn về nguồn hoặc nhãn có thể làm sai kết luận về chất lượng mô hình.

## 13. Chỉ số theo dõi chất lượng kiểm kê

| Chỉ số | Cách tính gợi ý | Mục đích |
| --- | --- | --- |
| Độ bao phủ nguồn | Nguồn đủ trường bắt buộc / tổng nguồn được phát hiện | Đo mức hoàn thành sổ kiểm kê. |
| Độ bao phủ quyền cho hành động X | Nguồn đủ quyền làm X / nguồn dự kiến sử dụng cho X | Xem nguồn nào sẵn sàng cho mục tiêu cụ thể. |
| Tỷ lệ mẫu truy vết được | Mẫu nối về nguồn, snapshot và labelset / tổng mẫu | Khả năng kiểm toán và xử lý thu hồi. |
| Tỷ lệ nhãn cần phân xử | Nhãn `needs_review` hoặc bất đồng / nhãn đã kiểm tra | Đo độ rõ ràng hướng dẫn và chất lượng nhãn. |
| Tỷ lệ nhãn thiếu | Mẫu thiếu nhãn cần thiết / tổng mẫu yêu cầu nhãn | Đánh giá mức hoàn chỉnh dữ liệu. |
| Mẫu trùng giữa split | Số mẫu/cặp trùng được phát hiện qua split | Phát hiện nguy cơ đánh giá quá lạc quan. |
| Nguồn sắp hết hạn | Số nguồn trong ngưỡng ngày theo chính sách dự án | Chủ động rà soát, gia hạn hoặc ngừng sử dụng. |

Phải định nghĩa đơn vị đếm, mốc thời gian và mẫu số. Một nguồn có 10 triệu mẫu có thể mang mức độ ảnh hưởng khác nguồn có 10 mẫu; khi cần, theo dõi cả **tỷ lệ theo nguồn** và **tỷ lệ theo số mẫu**.

## 14. Bài tập tự luyện

**Bài A — Sổ kiểm kê:** Bạn nhận 20.000 ảnh: 12.000 ảnh camera nội bộ, 5.000 ảnh đối tác, 3.000 ảnh website. Nêu những trường cần kiểm tra trước khi train. Có thể gộp tất cả thành một nguồn duy nhất không?

**Bài B — Nhãn bất đồng:** Dataset ảnh gồm `normal` và `defect`, nhưng hai người gán nhãn thường bất đồng với ảnh ánh sáng yếu. Đề xuất cách xử lý, kiểm tra và lưu lịch sử nhãn.

**Bài C — Phạm vi sử dụng:** Đối tác cấp quyền dùng transcript để **đánh giá nội bộ**, không nói về fine-tune hay thuê ngoài. Nhóm muốn fine-tune trên transcript và gửi transcript cho nhà thầu gán nhãn. Có thực hiện được ngay không? Cần những bằng chứng gì?

**Bài D — Leakage thời gian:** Mô hình dự báo máy hỏng trong 7 ngày tới dùng feature là trung bình cảm biến của **14 ngày quanh thời điểm dự báo**. Feature này có hợp lệ trong hệ thống dự báo thực tế không? Sửa như thế nào?

### Đáp án đối chiếu

- **A:** Ghi nguồn và phiên bản, chủ thể cung cấp, cách thu, thời gian, phạm vi quyền cho train, mục đích, bằng chứng, người phê duyệt, dữ liệu cá nhân, nhãn, chất lượng và thời hạn. Nên quản lý **ba nguồn riêng** rồi tạo dataset tổng hợp truy vết từng ảnh. Nguồn website chờ xác minh quyền train.
- **B:** Bổ sung guideline và ví dụ trường hợp biên, nhãn `needs_review` hoặc `unusable`, gán pilot độc lập, đo mức bất đồng theo ánh sáng, cho người có chuyên môn phân xử, lưu nhãn trước/sau và lý do, tăng phiên bản labelset. Không coi ảnh khó là `normal` theo mặc định.
- **C:** Không thực hiện ngay. Cần xác nhận và ghi bằng chứng cho phép fine-tune, cho phép chuyển dữ liệu tới nhà thầu, phạm vi dữ liệu cá nhân, bảo mật, thời hạn lưu/xóa và quyền trên nhãn dẫn xuất.
- **D:** Không phù hợp nếu cửa sổ 14 ngày bao gồm giá trị **sau** mốc dự báo. Chỉ dùng các quan sát đã có tại thời điểm dự báo, chẳng hạn trung bình 14 ngày **trước** mốc; tạo feature và chia tập theo thời gian đúng quy tắc.

## 15. Checklist trước khi huấn luyện

- [ ] Mỗi mẫu truy ngược được về `source_id`, `snapshot_id` và phiên bản dataset.
- [ ] Có hồ sơ phương pháp, thời gian thu thập, quy mô, cấu trúc và manifest.
- [ ] Có bằng chứng quyền, người đánh giá và **phạm vi cho đúng hành động/mục đích hiện tại**.
- [ ] Đã xử lý điều kiện riêng tư, dữ liệu nhạy cảm, lưu giữ, chia sẻ và truy cập.
- [ ] Có định nghĩa nhãn, hướng dẫn gán, nguồn nhãn, cơ chế phân xử và kiểm tra chất lượng.
- [ ] Đã kiểm tra lệch mẫu, dữ liệu trùng, rò rỉ nhãn/tương lai và tách train/validation/test.
- [ ] Đã chốt snapshot, labelset, split, seed, cấu hình pipeline và liên kết tới lần huấn luyện.
- [ ] Có cổng chặn khi nguồn bị thu hồi, hết hạn, đổi mục đích hoặc thiếu phê duyệt.

Kiểm kê dữ liệu là một **khâu liên tục của pipeline học máy**. Nó giúp tái lập kết quả thực nghiệm, so sánh mô hình có căn cứ, xử lý yêu cầu thay đổi đối với nguồn và phát hiện khi nguồn không còn đủ điều kiện dùng. Một dataset hữu ích cần đồng thời có **xuất xứ truy vết được, nhãn đủ tin cậy, chất lượng phù hợp và quyền sử dụng rõ ràng cho từng mục đích**.
