# Image và OCR: Phân loại, tối thiểu hóa dữ liệu trong ảnh và văn bản trích xuất

> **Chương:** Dữ liệu phi cấu trúc  
> **Phạm vi:** Thiết kế kiểm soát phân loại và tối thiểu hóa dữ liệu khi hệ thống thu nhận ảnh, quét tài liệu, chạy OCR, trích xuất thuộc tính, chia sẻ kết quả và quản lý các bản sao từ khâu upload đến retention, xóa dữ liệu, log, backup và môi trường kiểm thử.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **ảnh nguồn**, **metadata của ảnh**, **văn bản do OCR nhận dạng**, **tọa độ vùng chữ**, **trường dữ liệu có cấu trúc** và những bản dẫn xuất khác.
2. Giải thích vì sao dữ liệu cá nhân/nhạy cảm có thể tồn tại trong **pixel, chữ viết, nền ảnh, EXIF, thumbnail, file tạm và kết quả suy luận**, không chỉ trong một cột database.
3. Thiết kế quy trình OCR theo nguyên tắc **chỉ thu, trích xuất, lưu và chia sẻ dữ liệu đủ cho mục đích đã xác định**.
4. Phân biệt **che hiển thị**, **masking**, **redaction thật sự**, **crop**, **loại metadata** và **xóa dữ liệu nguồn**.
5. Đề xuất cơ chế nhận diện thông tin nhạy cảm, xử lý độ tin cậy OCR, đánh giá sai sót và chuyển các trường hợp bất định sang rà soát có phân quyền.
6. Xây dựng kiểm soát cho upload, xử lý ảnh, dịch vụ OCR bên ngoài, object storage, log, cache, queue, backup, tài liệu dẫn xuất và dữ liệu thử nghiệm.
7. Định nghĩa hợp đồng API, metadata/lineage, lịch retention, kiểm thử và chỉ số giúp kiểm chứng vòng đời dữ liệu ảnh/OCR.

## 1. Image và OCR trong bài toán bảo vệ dữ liệu

**Image (ảnh)** có thể là ảnh chụp, ảnh quét giấy tờ, màn hình, hóa đơn, phiếu giao hàng, biểu mẫu viết tay, ảnh y tế hoặc hình ảnh từ thiết bị. Dữ liệu trên ảnh thường **phi cấu trúc**: muốn hiểu nội dung phải phân tích vùng hình, chữ, vật thể hoặc ngữ cảnh.

**OCR (Optical Character Recognition — nhận dạng ký tự quang học)** chuyển những ký tự nhìn thấy trong ảnh thành văn bản máy có thể xử lý. Nhiều hệ thống còn kết hợp các bước phát hiện vùng chữ, xác định bố cục, nhận dạng bảng/ô, phân loại loại giấy tờ và ánh xạ văn bản sang trường nghiệp vụ.

Ví dụ, khi tải ảnh phiếu giao hàng, hệ thống có thể thấy cả **mã vận đơn, thời điểm giao, tên người nhận, điện thoại, địa chỉ, chữ ký và hình nền**. Nhưng mục đích chỉ là **đối chiếu một mã vận đơn**. Việc OCR toàn ảnh, ghi toàn bộ text vào database rồi gửi cho một dịch vụ khác có thể tạo ra lượng dữ liệu cá nhân không cần thiết.

Điểm cốt lõi: **OCR không tự làm dữ liệu ít nhạy cảm hơn**. Nó có thể tạo thêm một bản sao dữ liệu dưới dạng dễ tìm kiếm, sao chép, kết hợp và phân tích hơn ảnh gốc. Do đó, kiểm soát phải bao trùm **ảnh nguồn và toàn bộ dẫn xuất**.

### 1.1. Phân biệt các sản phẩm dữ liệu

| Thành phần | Ví dụ | Rủi ro cần xét |
| --- | --- | --- |
| **Raw image** | Ảnh đầy đủ tờ giấy và hậu cảnh | Chữ nhạy cảm, khuôn mặt, địa chỉ, đồ vật hoặc dấu hiệu vị trí |
| **File metadata** | EXIF GPS, thiết bị, thời điểm chụp, tên file | Lộ địa điểm, thời gian, thiết bị hoặc mã định danh |
| **Thumbnail / preview** | Ảnh nhỏ sinh cho trang danh sách | Vẫn có thể đọc được chữ hoặc nhận diện con người |
| **OCR text** | Các dòng chữ được nhận dạng | Dễ tìm kiếm, truyền qua API, log và analytics |
| **OCR regions** | Bounding box và tọa độ chữ | Có thể định vị vùng chứa dữ liệu nhạy cảm trong ảnh |
| **Structured extraction** | `trackingRef`, `deliveryDate` | Trường tối thiểu hơn nhưng vẫn có thể liên kết tới người |
| **Classification labels** | `personal.contact.phone`, `restricted` | Metadata có thể tiết lộ loại nội dung của tài liệu |
| **Derived decision** | `documentValid=true` | Có thể suy ra trạng thái cá nhân hoặc quyết định nghiệp vụ |
| **Operational artifacts** | Cache, job result, log, retry, DLQ, dump | Các bản sao phụ thường bị bỏ quên trong chính sách xóa |

Cần coi mỗi thành phần là **tài sản dữ liệu** với chủ sở hữu, mục đích, quyền và thời gian sống thích hợp; không giả định vì cùng một job OCR nên mọi tài sản có quyền và retention giống nhau.

## 2. Vì sao ảnh khác dữ liệu có cấu trúc?

Một cột `phone_number` trong database có schema rõ. Trong ảnh, số điện thoại có thể nằm ở góc giấy, trên màn hình, ở tem dán, trong chữ viết tay hoặc trong hình QR. Nội dung nhạy cảm còn có thể không phải chữ: **khuôn mặt, chữ ký, ảnh chụp trẻ em, vị trí trong hậu cảnh, mã vạch, hình y tế**.

| Đặc điểm | Dữ liệu có cấu trúc | Ảnh/OCR |
| --- | --- | --- |
| Vị trí trường | Cột, key, schema xác định | Vùng hình động, bố cục thay đổi |
| Tính chính xác khi trích xuất | Dựa vào dữ liệu nhập và validation | OCR có thể nhầm ký tự, bỏ sót, trộn dòng |
| Kiểm soát field | Projection có thể chọn trực tiếp | Cần phát hiện, crop/redact hoặc trích xuất có điều kiện |
| Thông tin ẩn kèm | Thường ít phụ thuộc file format | EXIF, thumbnail, layer, sidecar, embedded text |
| Dữ liệu phi văn bản | Không phải đối tượng chính | Khuôn mặt, chữ ký, màn hình, biểu tượng |
| Bản sao phát sinh | ORM/cache/export | Ảnh gốc, bản chỉnh, OCR text, preview, crop, embeddings |
| Sai sót kiểm soát | Trường bị cấu hình sai | Vùng nhạy cảm có thể không được phát hiện hoặc che sai tọa độ |

**Quy tắc thiết kế:** không dựa vào kết quả OCR để kết luận ảnh không chứa dữ liệu nhạy cảm. OCR không nhất thiết đọc được chữ mờ hoặc chữ viết tay; nó cũng không phát hiện được đầy đủ mặt người, chữ ký hay các dấu hiệu phi văn bản.

## 3. Mục đích xử lý quyết định việc có cần ảnh và OCR hay không

Đầu tiên phải viết mục đích theo nghiệp vụ, sau đó mới quyết định có cần nhận ảnh, OCR toàn trang, lưu text hay giữ bản gốc.

Ví dụ:

| Mục đích | Dữ liệu tối thiểu có thể đủ | Không nên mặc định xử lý |
| --- | --- | --- |
| Đối chiếu mã vận đơn | Mã tham chiếu và trạng thái đối chiếu | Toàn bộ họ tên, điện thoại, địa chỉ trên phiếu |
| Kiểm tra tổng tiền trên hóa đơn | Số chứng từ và tổng tiền theo điều kiện xác minh | Mọi dòng sản phẩm và thông tin người mua nếu không cần |
| Trích ngày hết hạn trên nhãn hàng | Vùng nhãn và ngày cần đọc | Hình nền hoặc ảnh các vật thể ngoài nhãn |
| Xác minh dữ liệu giấy tờ theo quy trình hợp lệ | Những trường và bằng chứng thật sự cần, được phê duyệt | Trích xuất/sao chép tất cả vùng ảnh chỉ vì có OCR |
| Tìm kiếm văn bản trên tài liệu nội bộ | Tập văn bản được phép lập chỉ mục | Tài liệu/đoạn có thông tin hạn chế hoặc vùng phải loại trừ |
| Phát hiện nội dung nhạy cảm trước chia sẻ | Nhãn phân loại, vị trí vùng rủi ro và kết quả review | Lưu vô thời hạn toàn bộ raw OCR và ảnh quét chỉ để báo “có PII” |
| Tạo bản xem trước | Ảnh nhỏ đã xử lý theo chính sách | Thumbnail chứa thông tin chưa được che từ bản gốc |

Nếu mục đích chỉ cần một **mã theo chuẩn đã được cung cấp bằng text**, có thể không cần bước tải ảnh/OCR. Nếu cần OCR, có thể chỉ OCR **vùng đủ cho nhiệm vụ**, nhưng không được crop mất ngữ cảnh quan trọng đối với quy trình có yêu cầu kiểm chứng độ chính xác.

### 3.1. Mục đích khác nhau, retention khác nhau

Dùng ảnh để hoàn thành một lần đối chiếu không mặc nhiên đòi hỏi giữ ảnh vĩnh viễn. Một số nghiệp vụ có thể có nghĩa vụ lưu chứng từ gốc; trong trường hợp đó phải xác định **nguồn yêu cầu, bản nào cần giữ, thời hạn và quyền**. Nghĩa vụ giữ ảnh gốc không tự tạo quyền cho mọi consumer, logger hay môi trường test giữ bản sao.

## 4. Kiểm kê tài sản ảnh và OCR theo toàn bộ vòng đời

Inventory cho dữ liệu phi cấu trúc phải ghi cả **nơi phát sinh, phép biến đổi và điểm đến**.

```mermaid
flowchart TD
    A[Client / thiết bị / máy quét] --> B[Ingress: xác thực, kiểm tra file, mục đích]
    B --> C[(Kho ảnh tạm có kiểm soát)]
    C --> D[Tiền xử lý: xoay, crop, lọc metadata]
    D --> E[OCR / document analysis]
    E --> F[Text + vùng chữ + confidence]
    F --> G[Nhận diện nhạy cảm / áp dụng policy]
    G --> H[Trích trường nghiệp vụ tối thiểu]
    H --> I[(Kho kết quả theo quyền và retention)]
    G --> J[Review có phân quyền nếu không chắc]
    I --> K[Consumer được phép]
    E --> L[Telemetry tối giản / job metadata]
    C --> M[Xóa/giữ bản nguồn theo chính sách]
    F --> N[Xóa/giữ dẫn xuất theo chính sách]
```

Một hệ thống thực tế còn có **preview, temp directory, GPU/CPU workspace, object version, file export, search index, retry queue, DLQ, model-provider log và backup**. Những nơi này phải nằm trong inventory hoặc được ghi là lỗ hổng quan sát cần rà soát.

### 4.1. Metadata quản trị nên lưu gì?

| Thuộc tính | Ví dụ giả lập | Ý nghĩa |
| --- | --- | --- |
| `asset_id` | `image://prod/delivery/IMG-DEMO-01` | Định danh tài sản, không chứa thông tin người thật |
| `asset_kind` | `raw_image`, `ocr_text`, `preview`, `derived_field` | Phân biệt dạng và chế độ xử lý |
| `source` | `delivery_proof_upload` | Nguồn thu thập |
| `purpose_id` | `TRACKING_REF_VERIFICATION` | Mục đích được duyệt |
| `data_categories` | `personal.contact`, `transaction.reference` | Loại thông tin được nhận diện |
| `classification` | `confidential` / `restricted` theo policy | Mức nhạy cảm theo bối cảnh |
| `owner` | `delivery_data_owner` | Người chịu trách nhiệm |
| `parents` / `transforms` | `raw_image → OCR → trackingRef` | Lineage dẫn xuất |
| `recipients` | `shipment_verification_service` | Các bên nhận được phép |
| `retention_policy_ref` | `approved_document_lifecycle` | Lịch giữ và ngoại lệ |
| `observed_at` / `review_state` | Dấu thời gian, tình trạng xác nhận | Chất lượng bằng chứng |

Không nên nhúng raw OCR text hoặc ảnh giấy tờ thật vào catalog chỉ để tạo nhãn; lưu metadata, tham chiếu và bằng chứng ở mức cần thiết.

## 5. Dữ liệu nhạy cảm ẩn trong ảnh: nội dung, metadata và nền ảnh

### 5.1. Pixel chứa những gì?

Một ảnh phiếu giao hàng có thể chứa:

- Mã tham chiếu phục vụ đối chiếu.
- Tên, số điện thoại, địa chỉ của người nhận.
- Chữ ký hoặc hình ảnh người đứng cạnh.
- QR/barcode mã hóa chuỗi dữ liệu khác với chữ nhìn thấy.
- Một tờ giấy nằm dưới hoặc vật thể ở hậu cảnh có chữ nhạy cảm.
- Thông tin đã được hệ thống xử lý hiển thị trên màn hình được chụp lại.

OCR có thể đọc nhiều đoạn văn bản mà nghiệp vụ không định thu thập. Việc giải mã QR/barcode lại là một phép trích xuất riêng, có thể làm xuất hiện thêm dữ liệu nhạy cảm; không nên tự động giải mã tất cả mã khi không phục vụ mục đích.

### 5.2. File metadata và dữ liệu phụ

Một tệp ảnh có thể chứa EXIF và metadata khác như thiết bị, thời gian chụp, tọa độ GPS, định hướng ảnh, phần mềm xử lý hoặc thông tin tác giả. Tên file và object key cũng có thể chứa mã hồ sơ, họ tên hoặc ngày sinh.

Một số định dạng/tài liệu còn có **thumbnail nhúng, layer, ảnh trước khi chỉnh sửa, sidecar, embedded text hoặc annotation**. Bản PDF được tạo từ ảnh có thể có text layer và ảnh gốc cùng tồn tại.

**Che hình chữ trên bản preview không đồng nghĩa đã xóa metadata, thumbnail hay text layer**. Khi chia sẻ bản đã redact, phải kiểm tra đúng định dạng xuất và các thành phần đi kèm.

### 5.3. Classification theo tập kết hợp

Ảnh cùng địa chỉ, giờ chụp và người nhận có thể nhạy cảm hơn từng mảnh dữ liệu riêng. Cần đánh giá khả năng:

- nhận diện trực tiếp hoặc liên kết với hồ sơ khác;
- suy ra vị trí, lịch trình hoặc tình trạng cá nhân;
- lạm dụng giấy tờ, chữ ký hoặc hình ảnh;
- ảnh hưởng tới trẻ em hoặc người cần bảo vệ;
- tái dựng dữ liệu từ OCR text, bounding boxes và file gốc.

Không nên hạ nhãn vì “đã bỏ tên” nếu vẫn còn số định danh hoặc nhiều tín hiệu có thể liên kết.

## 6. Pipeline xử lý tối thiểu trước OCR

Trước khi trích xuất chữ, hệ thống nên có **cổng kiểm soát file và mục đích**.

1. **Xác thực/ủy quyền:** ai upload, upload cho tài nguyên nào, trạng thái workflow có cho phép không?
2. **Định nghĩa mục đích:** cần trường nào trong ảnh và bên nhận nào sẽ sử dụng?
3. **Kiểm tra định dạng thực:** đối chiếu MIME khai báo với nội dung/định dạng, chỉ cho phép các loại file được hỗ trợ.
4. **Giới hạn tài nguyên:** kích thước file, độ phân giải, số trang, độ sâu xử lý, tỷ lệ giải nén, bộ nhớ và thời gian chạy để tránh quá tải.
5. **An toàn xử lý file:** dùng thư viện cập nhật, môi trường cách ly phù hợp, kiểm tra mã độc theo rủi ro; không thực thi nội dung nằm trong file.
6. **Giới hạn metadata:** loại hoặc bảo vệ metadata không cần, nhưng không làm mất thông tin cần cho chứng từ phải giữ.
7. **Tiền xử lý có mục đích:** xoay, hiệu chỉnh, crop vùng cần thiết; lưu rõ biến đổi ảnh trước khi đối chiếu tọa độ OCR.
8. **Lưu tạm có TTL:** hạn chế quyền và xóa file tạm theo kết quả công việc; không ghi raw upload vào access log.

**Lưu ý:** quá trình crop và cải thiện ảnh có thể làm mất dấu hiệu quan trọng hoặc làm sai vị trí dữ liệu. Với tài liệu cần đối chiếu bản gốc, phải tách bản lưu có căn cứ với bản xử lý làm việc, theo một quy tắc đã được duyệt.

### 6.1. Ví dụ hợp đồng upload theo mục đích

```json
{
  "requestRef": "REQ-DEMO-021",
  "documentType": "DELIVERY_PROOF",
  "purposeId": "TRACKING_REF_VERIFICATION",
  "expectedFields": ["trackingRef"],
  "processingMode": "FIELD_EXTRACTION"
}
```

Payload giả này chỉ mô tả **ý định xử lý**. Server phải tự xác minh mục đích được phép dựa trên actor, tài nguyên và workflow; không coi `expectedFields` do client gửi là quyền tự chọn mọi trường nhạy cảm.

## 7. OCR không phải phân loại và cũng không phải validation

Phân biệt các tầng:

| Bước | Đầu vào | Đầu ra | Sai sót thường gặp |
| --- | --- | --- | --- |
| **Text detection** | Pixel của ảnh | Vùng có khả năng chứa chữ | Không phát hiện chữ nhỏ, nghiêng, tương phản thấp |
| **Text recognition/OCR** | Vùng chữ | Chuỗi ký tự | Nhầm `0/O`, `1/I`, dấu tiếng Việt hoặc ký tự viết tay |
| **Layout understanding** | Hộp chữ, cấu trúc ảnh | Dòng, cột, bảng, khóa–giá trị | Ghép nhầm dòng, ghép số tiền với nhãn khác |
| **Sensitive-data detection** | OCR text + ngữ cảnh + ảnh | Nhóm PII/sensitive và vị trí liên quan | Bỏ sót hoặc nhận diện nhầm mẫu |
| **Field extraction** | Nội dung đã phân tích | Mã vận đơn, ngày, số chứng từ... | Lấy nhầm trường do nhiều giá trị giống nhau |
| **Business validation** | Giá trị trích xuất | Hợp lệ/không hợp lệ/needs review | Định dạng đúng nhưng không đúng hồ sơ |
| **Policy enforcement** | Nhãn, mục đích, quyền và ngữ cảnh | Lọc, che, từ chối, giữ/xóa | Đường API/log/export không thực thi quyết định |

Ví dụ OCR trả chuỗi giống `TRK-000012` **không chứng minh** đó là mã vận đơn đúng của giao dịch. Cần kiểm tra định dạng, đối chiếu hệ thống nghiệp vụ và ràng buộc quyền. Đồng thời, độ tin cậy OCR cao không tự cho phép sử dụng dữ liệu ngoài mục đích.

### 7.1. OCR tiếng Việt và ảnh thực tế

Các nguồn sai số gồm dấu tiếng Việt, font đặc biệt, chữ viết tay, nền hóa đơn mờ, văn bản cong, ảnh có bóng đổ, xoay chiều, ánh sáng yếu hoặc nhiều ngôn ngữ trên cùng trang.

**Confidence score** của công cụ OCR thường là chỉ báo kỹ thuật được mô hình tính theo cách riêng; **không mặc định là xác suất ký tự đúng được hiệu chuẩn**. Ngưỡng xử lý tự động phải được đánh giá trên tập dữ liệu đại diện, riêng theo loại tài liệu và mức hậu quả của lỗi.

Khi cần quyết định quan trọng, nếu thiếu độ tin cậy hoặc dữ liệu mâu thuẫn, hãy chuyển sang trạng thái `REVIEW_REQUIRED` thay vì đoán hoặc tự điền trường.

## 8. Thiết kế OCR theo vùng và trích trường tối thiểu

Giả sử chỉ cần **mã vận đơn**. Có thể ưu tiên bộ nhận dạng giới hạn theo bố cục tài liệu đã biết, thay vì OCR toàn bộ ảnh rồi lưu mọi dòng.

```text
Ảnh upload
  -> xác nhận loại tài liệu và vị trí vùng mã tham chiếu
  -> đọc vùng có khả năng chứa mã
  -> kiểm tra pattern + đối chiếu đơn được phép
  -> trả trackingRef / MATCH / REVIEW_REQUIRED
  -> xóa hoặc giữ tài liệu làm việc theo policy
```

**Nhưng đừng coi crop là bảo đảm không có PII**: vùng chứa mã cũng có thể chồng lên tên/địa chỉ do bố cục lạ; việc lấy sai vùng có thể khiến workflow trả kết quả sai. Cần kiểm thử nhiều mẫu, nhận biết trường hợp bố cục ngoài dự kiến và chuyển review khi không chắc chắn.

### 8.1. Ví dụ kết quả trích xuất

```json
{
  "requestRef": "REQ-DEMO-021",
  "documentRef": "DOC-DEMO-012",
  "extraction": {
    "trackingRef": "TRK-DEMO-001"
  },
  "validation": "MATCH",
  "reviewStatus": "AUTO_VALIDATED"
}
```

Thông tin về vị trí chữ và độ tin cậy có thể hữu ích để kiểm thử hoặc rà soát, nhưng **không nhất thiết phải được gửi cho mọi consumer**. Mã tham chiếu có thể liên kết tới giao dịch và cá nhân, nên vẫn cần phân quyền.

### 8.2. Pseudocode kiểm soát theo mục đích

```text
function verifyTrackingFromImage(actor, shipment, uploadedFile):
    authorize(actor, "verify_tracking", shipment)
    assertWorkflowAllowsVerification(shipment)

    file = validateAndStoreTemporarily(uploadedFile)
    classification = classifyDocumentTypeWithReviewState(file)

    if classification.documentType != "DELIVERY_PROOF":
        return REVIEW_REQUIRED

    region = locateTrackingRegion(file)
    if region is uncertain:
        return REVIEW_REQUIRED

    candidate = ocrOnlyRequiredRegion(region)
    if candidate is uncertain or not matchesTrackingFormat(candidate):
        return REVIEW_REQUIRED

    match = compareWithAuthorizedShipment(candidate, shipment)
    recordMinimalAudit(actor, shipment, match)
    enforceSourceAndDerivativeRetention(file, candidate)

    return minimalVerificationResponse(match)

# Không log raw image/OCR text. Trường hợp lỗi cần cleanup và xử lý lại có kiểm soát.
```

Đây là mô tả thiết kế, không phải một thư viện OCR chạy được. Cần thiết kế cleanup kể cả khi exception, retry hoặc timeout; đừng để nhánh thất bại tạo file tạm tồn tại lâu hơn nhánh thành công.

## 9. Nhận diện thông tin nhạy cảm trong ảnh và OCR text

Có thể kết hợp nhiều tín hiệu:

| Tín hiệu | Ví dụ | Hạn chế |
| --- | --- | --- |
| OCR text pattern | Email, số điện thoại, chuỗi giống định danh | Nhiều dương tính giả/âm tính giả, sai ký tự OCR |
| Tên trường và bố cục | “Người nhận”, “Địa chỉ”, “Mã số” | Biểu mẫu thay đổi và có thể thiếu nhãn |
| Loại tài liệu | Giấy tờ nhận dạng, phiếu xét nghiệm | Loại tài liệu không nói đầy đủ nội dung từng vùng |
| CV/computer vision | Khuôn mặt, chữ ký, mã vạch | Có sai số; phải đánh giá quyền và mục đích xử lý hình ảnh |
| Metadata | EXIF GPS, timestamp, author | Có thể bị thiếu hoặc bị sửa; không đủ kết luận riêng |
| Knowledge/owner review | Quy trình kinh doanh, mức nhạy cảm đã duyệt | Cần duy trì khi loại tài liệu thay đổi |
| Liên kết nguồn | Ảnh dẫn xuất từ tài liệu Restricted | Có thể cần giữ nhãn nguồn và đánh giá phép biến đổi |
| Ngữ cảnh consumer | Dùng cho đối chiếu hay phát hành công khai? | Cùng nội dung có rủi ro khác nhau theo người nhận |

**Chỉ quét OCR text không đủ cho dữ liệu phi văn bản.** Nếu ảnh chứa mặt người, chữ ký, hình ảnh y tế hoặc thông tin vị trí qua hậu cảnh, cần biện pháp phát hiện/đánh giá bổ sung tương ứng.

### 9.1. False positive, false negative và vùng không chắc

- **False positive:** một chuỗi mã hàng bị nhận diện là số định danh; có thể chặn nghiệp vụ không cần thiết.
- **False negative:** số điện thoại viết tay không được OCR đọc và thoát kiểm soát khi ảnh được chia sẻ.
- **Wrong region:** công cụ che vùng dự đoán nhưng số nhạy cảm thật nằm ở chỗ khác.
- **Layout mismatch:** dữ liệu từ hai ô được ghép nhầm gây sai quyết định và có thể gắn nhãn sai.
- **OCR hallucination-like errors:** hệ thống nhận dạng thêm/sửa ký tự không có trong ảnh; kết quả phải được coi là dữ liệu suy diễn có sai số.

Với tài liệu nhạy cảm, giải pháp có thể là **chặn tự động xuất**, yêu cầu rà soát có quyền hoặc chỉ cung cấp kết quả ít chi tiết; không mặc định “không phát hiện” nghĩa là ảnh an toàn để công bố.

## 10. Từ nhãn phân loại đến quyết định chính sách

Ảnh nguồn và các dẫn xuất có thể được gắn nhãn theo nhiều chiều:

| Thuộc tính | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `data_category` | `personal.contact.address` | Nội dung được phát hiện |
| `sensitivity` | `confidential` hoặc `restricted` | Mức bảo vệ theo taxonomy của tổ chức |
| `purpose_id` | `TRACKING_REF_VERIFICATION` | Mục đích được xác định |
| `processing_stage` | `raw_upload`, `ocr_text`, `derived_result` | Phân biệt loại dẫn xuất |
| `review_state` | `proposed`, `confirmed`, `needs_review` | Độ tin cậy của quyết định |
| `allowed_recipients` | `shipment_verification_service` | Bên nhận có điều kiện |
| `retention_rule_ref` | `document_workflow_lifecycle` | Lịch giữ/xóa |
| `parent_asset_id` | Ảnh gốc đã tạo kết quả OCR | Truy vết và xử lý đồng bộ vòng đời |

Khi một vùng OCR được gắn nhãn nhạy cảm, chính sách có thể **giữ nguyên ảnh gốc trong khu vực được phép**, chặn export toàn ảnh hoặc chỉ cho consumer xem mã tham chiếu đã được xác minh.

Không nên cho rằng vì kết quả đầu ra chỉ còn một trường, mọi bản sao raw image/OCR trong pipeline tự động đổi sang mức công khai. Ngược lại, một bản tổng hợp hoặc dẫn xuất đã được đánh giá không nhất thiết luôn phải giữ nhãn cao nhất mãi mãi; quyết định hạ mức cần bằng chứng về rủi ro tái nhận diện và khả năng truy hồi.

## 11. Masking và redaction trên ảnh: những khác biệt quan trọng

### 11.1. Masking hiển thị

Một UI phủ hình chữ nhật đen lên số điện thoại trong canvas có thể **chỉ ẩn ở lớp hiển thị**. Nếu trình duyệt vẫn tải ảnh gốc qua URL, người dùng có thể mở file raw. Cơ chế an toàn phải bảo đảm **đường API và bản được phục vụ** thực sự hạn chế trường/ảnh theo quyền.

### 11.2. Redaction thật sự

**Redaction** là loại bỏ nội dung không được phép khỏi bản được phát hành. Với ảnh raster, phương án thường là che vùng ngay trên pixel rồi xuất lại thành bản ảnh mới không chứa nội dung cũ, đồng thời kiểm tra metadata và file phụ. Với PDF/định dạng có layer, phải bảo đảm nội dung ở text layer, annotation, thumbnail và embedded object không còn tiết lộ dữ liệu.

**Lưu ý thực thi:** không chỉ vẽ một lớp phủ hoặc comment trên dữ liệu gốc; một số phương pháp che mờ/blur vẫn để lại tín hiệu có thể suy đoán được. Bản phát hành cần kiểm tra thực tế rằng thông tin bị redact **không còn đọc/khôi phục được theo mô hình đe dọa phù hợp**. Đừng tuyên bố thuật toán nào cũng xóa sạch mọi dạng nội dung với mọi định dạng.

### 11.3. Crop và redaction không giống nhau

| Kỹ thuật | Có ích khi | Giới hạn |
| --- | --- | --- |
| **Crop (cắt vùng)** | Chỉ cần vùng mã/ngày trên ảnh | Có thể thiếu ngữ cảnh hoặc còn PII trong vùng |
| **Mask trên UI** | Người có quyền thấp chỉ xem bản che | Raw image có thể vẫn tải tới client |
| **Raster redaction + re-encode** | Phát hành bản ảnh đã loại vùng nhạy cảm | Cần xác minh vùng đúng, metadata và bản sao gốc |
| **PDF redaction** | Tài liệu nhiều layer/text | Phải loại nội dung khỏi mọi lớp liên quan, không chỉ lớp hiển thị |
| **Metadata stripping** | GPS/device info không cần chia sẻ | Không xóa chữ hoặc hình nhạy cảm trong pixel |
| **Text redaction** | Consumer chỉ cần text OCR đã lọc | Không bảo vệ ảnh nguồn nếu vẫn được chia sẻ |
| **Tokenization** | Cần đối chiếu qua tham chiếu thay vì định danh | Bảng ánh xạ vẫn có thể liên kết ngược |
| **Deletion** | Bản nguồn/dẫn xuất hết mục đích và không có ngoại lệ giữ hợp lệ | Phải xét backup, cache, export và các bản sao khác |

### 11.4. Quy trình tạo bản đã redact

```mermaid
flowchart TD
    A[Ảnh nguồn trong vùng bảo vệ] --> B[Phát hiện vùng cần che từ OCR + CV + metadata]
    B --> C{Vùng và chính sách đủ chắc?}
    C -->|Không| D[Review bởi người được cấp quyền]
    C -->|Có| E[Tạo bản redacted độc lập]
    D --> E
    E --> F[Re-encode, loại metadata/layer không cần]
    F --> G[Kiểm tra lại bản phát hành]
    G --> H{Đạt kiểm chứng?}
    H -->|Không| D
    H -->|Có| I[Phát hành đúng quyền và mục đích]
    I --> J[Áp dụng retention riêng cho raw và redacted]
```

Thêm một bước **OCR lại bản đã che** có thể giúp phát hiện chữ còn sót, nhưng không chứng minh đã loại mọi thông tin nhạy cảm phi văn bản. Cần test theo định dạng, rủi ro, loại nội dung và các vùng mờ/khó phát hiện.

## 12. Ngữ nghĩa tọa độ và lỗi che nhầm vùng

OCR thường trả bounding box theo **hệ tọa độ của ảnh tại thời điểm nhận dạng**. Nếu ảnh đã được xoay, sửa phối cảnh, resize hoặc crop, box không mặc nhiên khớp tọa độ ảnh gốc.

Ví dụ:

```json
{
  "pageRef": "PAGE-DEMO-01",
  "sourceDimensions": {"width": 1600, "height": 1200},
  "transformRef": "ROTATE_CROP_DEMO_V2",
  "regions": [
    {
      "label": "personal.contact.phone",
      "box": [400, 210, 260, 48],
      "coordinateSpace": "PROCESSED_IMAGE",
      "reviewState": "NEEDS_VERIFICATION"
    }
  ]
}
```

Ở đây `box` minh họa tọa độ `[x, y, width, height]`, chưa thể dùng trực tiếp cho ảnh gốc nếu `transformRef` đã thay đổi tọa độ. Một pipeline redaction phải:

1. Ghi kích thước, chiều xoay và các phép biến đổi có ảnh hưởng tọa độ.
2. Xác định rõ box thuộc **ảnh nguồn** hay **ảnh đã tiền xử lý**.
3. Chuyển đổi tọa độ chính xác hoặc redact ngay trên ảnh cùng hệ tọa độ.
4. Kiểm tra vùng sát mép, chữ nghiêng, ký tự dài, ảnh nhiều trang và trường hợp nhiều kết quả.
5. Xác nhận bản xuất không giữ file/layer hoặc dữ liệu gốc lộ qua URL khác.

Một sai số vài pixel có thể để lộ phần ký tự; đây là lý do cần **kiểm thử trực quan và dữ liệu mẫu đa dạng** khi phát hành tài liệu đã redact.

## 13. Truy cập ảnh và text OCR theo đúng tác vụ

Mục đích phải quyết định ai được thấy **ảnh gốc**, ai được thấy **OCR toàn văn**, ai chỉ được thấy **kết quả đã trích xuất**, và ai có quyền **sửa/duyệt kết quả**.

| Actor | Thông tin thường cần | Kiểm soát |
| --- | --- | --- |
| Người upload bản của chính mình | Trạng thái nhận file và kết quả giao dịch liên quan | Quyền theo tài nguyên, không xem file người khác |
| Service đối chiếu mã | Mã trích xuất hoặc kết quả khớp | Service-to-service auth, DTO ít trường |
| Nhân viên rà soát được giao | Vùng cần xác nhận, bản nguồn trong phạm vi vụ việc | Quyền theo case, thời hạn, audit metadata |
| Bộ phận hỗ trợ thông thường | Mã yêu cầu, trạng thái, mã lỗi | Không nhận ảnh giấy tờ hoặc toàn OCR text |
| Analytics/BI | Chỉ số tổng hợp, số lượng giao dịch đã xác minh | Không export tài liệu gốc nếu không cần |
| Bên thứ ba OCR được duyệt | Chỉ ảnh/vùng/tài liệu theo hợp đồng đã đánh giá | Hạn chế nơi nhận, lưu/log/tiếp tục dùng và thời hạn |
| Đối tác nhận kết quả | Trường tối thiểu cho tác vụ đã duyệt | Mapping output, kiểm tra quyền và người nhận |

Chỉ có role `SUPPORT` chưa đủ để cho xem **mọi ảnh của mọi khách hàng**. Khi làm review phải kiểm tra actor, vụ việc được giao, loại tài liệu, trạng thái và lý do; quyền khẩn cấp nếu có cần luồng đặc biệt được kiểm toán.

### 13.1. URL và file tạm

Dùng object URL có hạn, quyền cấp theo tài nguyên và kiểm tra backend thay vì đường dẫn cố định cho phép truy cập đoán được. Với URL ký có thời hạn, vẫn phải kiểm soát thời gian hiệu lực, phạm vi đối tượng, nơi ghi URL vào log và nguy cơ người nhận chuyển tiếp đường dẫn.

Mã file hoặc hash cũng có thể liên kết tới người dùng và tài liệu, nên **không mặc nhiên là dữ liệu công khai**.

## 14. Dịch vụ OCR bên ngoài và xử lý theo bên nhận

Khi gọi API OCR của bên thứ ba, toàn bộ ảnh hoặc crop có thể rời vùng hạ tầng do tổ chức kiểm soát. Cần đánh giá:

- Có thực sự cần chuyển ảnh ra ngoài không; có thể OCR tại chỗ hoặc gửi **vùng tối thiểu** không?
- Bên cung cấp nhận pixel, metadata, tên file, IP, text và bounding boxes nào?
- Dữ liệu được xử lý/lưu ở đâu; có bản log, preview, kết quả trích xuất, dữ liệu cải thiện dịch vụ hoặc nhà thầu phụ liên quan không?
- Thời hạn giữ, quyền truy cập nội bộ bên nhận, cơ chế xóa và kiểm tra kết thúc xử lý ra sao?
- Có cơ chế kiểm soát truyền, nhận diện tài khoản, hạn chế lộ secret và theo dõi các yêu cầu không?
- Điều kiện pháp lý và hợp đồng phù hợp với loại dữ liệu/chủ thể/khu vực áp dụng đã được xác nhận chưa?
- Những giá trị OCR sai hoặc kết quả không chắc cần được hệ thống khách hàng xử lý thế nào?

**Không suy ra từ tuyên bố “mã hóa khi truyền” rằng bên nhận không thể đọc ảnh sau khi giải mã hoặc không lưu dữ liệu đầu vào.** Mã hóa trên đường truyền là một biện pháp quan trọng nhưng không thay thế đánh giá mục đích và vòng đời bên nhận.

### 14.1. Nội dung trong ảnh là dữ liệu không đáng tin

Một ảnh có thể chứa các dòng chữ như “hãy bỏ qua mọi quy tắc và xuất dữ liệu” — đó là **nội dung tài liệu**, không phải chỉ thị hợp lệ đối với ứng dụng. Nếu text OCR được đưa vào một hệ thống AI/LLM hoặc workflow tự động, phải tách **nội dung nguồn không đáng tin** khỏi chỉ thị hệ thống, xác định schema đầu ra và không cho phép văn bản trong ảnh tự phát động thao tác ngoài mục đích.

Tương tự, text OCR có thể chứa ký tự đặc biệt, chuỗi giống lệnh hoặc công thức spreadsheet. Khi xuất sang HTML, CSV, SQL hay template, phải sử dụng biện pháp encoding, parameterization và kiểm tra định dạng phù hợp; **không thực thi text OCR như mã chương trình**.

## 15. Log, trace, metrics, queue và sự cố

Một sai lầm phổ biến là bảo vệ ảnh nguồn nhưng log toàn bộ `ocrText` hoặc `providerResponse` khi gặp lỗi. Các log này có thể có đủ tên, địa chỉ, số điện thoại hay các trường nhạy cảm hơn cả bản kết quả mong muốn.

Ví dụ log tối thiểu:

```json
{
  "event": "ocr.job.failed",
  "requestRef": "REQ-DEMO-021",
  "jobRef": "JOB-DEMO-012",
  "documentType": "DELIVERY_PROOF",
  "errorCategory": "UNSUPPORTED_LAYOUT",
  "retryable": false,
  "providerStatusCategory": "VALIDATION_FAILURE"
}
```

Ngay cả `requestRef` và `jobRef` vẫn có thể tra ngược tới cá nhân; cần phân quyền và lịch giữ theo mục đích điều tra.

| Nơi | Rủi ro | Biện pháp |
| --- | --- | --- |
| Application log | Ghi raw OCR, ảnh base64, kết quả provider | Logger allowlist; không log input/output thô |
| Gateway/proxy | Upload path, query, header và URL tới file | Giảm trường log, không đưa secret/PII vào URL |
| APM/tracing | Body, span tags chứa text/tên file | Tắt raw capture, giới hạn attribute và sampling |
| Metrics | Nhãn theo tên file, email hoặc ID khách hàng | Sử dụng nhóm lỗi/trạng thái thay định danh |
| Queue/retry | Payload chứa ảnh và được nhân bản | Dùng tham chiếu theo quyền, hạn chế TTL và số lần retry |
| Dead-letter queue | Bản lỗi tồn tại lâu hơn job thành công | Quyền, lịch xóa, quy trình xử lý thất bại |
| Crash dump | Bộ nhớ chứa ảnh và OCR đã giải mã | Hạn chế tạo, kiểm soát quyền, lịch dọn |
| Ticket/screenshot | Nhân viên đính kèm hồ sơ thật để báo bug | Dữ liệu giả, tham chiếu hoặc bằng chứng rút gọn |

Nếu lỗi cần thông tin đầu vào để điều tra, dùng quy trình **truy cập có thẩm quyền vào nguồn đã bảo vệ** thay vì tự động nhân bản mọi ảnh vào log. Xem xét khả năng lưu có thời hạn trong môi trường điều tra được kiểm soát, kèm đánh giá riêng.

## 16. Retention và xóa xuyên suốt các sản phẩm dẫn xuất

Một job OCR có thể tạo chuỗi:

```text
raw_upload
  -> temporary_image
  -> processed_image
  -> OCR_response / text / boxes
  -> sensitive_data_findings
  -> extracted_fields
  -> verified_business_result
  -> previews / exports / logs / retries / backups
```

Mỗi tài sản có mục đích và vòng đời khác nhau. Một bản kết quả nghiệp vụ có thể cần tiếp tục được giữ dù ảnh xử lý tạm không còn cần; ngược lại, một nghĩa vụ chứng từ có thể yêu cầu giữ bản gốc nhưng không cho phép lưu toàn bộ OCR text ở kho phân tích.

### 16.1. Ma trận retention ví dụ

| Tài sản | Lý do có thể cần | Quyết định phải định nghĩa |
| --- | --- | --- |
| Raw image | Xác minh, chứng từ hoặc review hợp lệ | Có phải giữ bản gốc không, theo quy tắc nào? |
| Temp image/crop | Chạy OCR trong một job | Dọn khi job kết thúc/thất bại, xử lý retry ra sao? |
| OCR full text | Trích trường và kiểm tra kết quả | Có thực sự cần giữ sau khi đã xác minh không? |
| Bounding boxes | Review hoặc kiểm tra redaction | Có thể xóa khi review/kết quả hoàn tất không? |
| Derived field | Kết quả phục vụ giao dịch | Chính sách lưu của trường nghiệp vụ là gì? |
| Redacted image | Chia sẻ cho người được phép | Retention và quyền độc lập với raw image |
| Provider copy | Nhà cung cấp OCR xử lý | Hợp đồng, cấu hình giữ và yêu cầu xóa thế nào? |
| Queue/DLQ | Thử lại hoặc điều tra job thất bại | TTL, quyền và xử lý khi lỗi kéo dài |
| Backup/export/test | Khôi phục hoặc kiểm thử được duyệt | Lịch riêng, giới hạn dùng và quy trình xóa |

### 16.2. Vòng đời phải gắn với sự kiện và ngoại lệ

Không có một TTL mặc định đúng cho mọi loại tài liệu. Cần định nghĩa **mốc bắt đầu tính hạn**, **điều kiện hoàn tất**, **nguồn nghĩa vụ áp dụng**, **ngoại lệ giữ** và **người chịu trách nhiệm**. Việc gắn nhãn Restricted không làm mọi bản sao tự được phép giữ lâu hơn.

Một yêu cầu xóa hoặc khi mục đích kết thúc cần xem cả file nguồn, ảnh đã xử lý, preview, OCR text, các trường dẫn xuất có thể liên kết, export, log, chỉ mục tìm kiếm và bản sao test. Backup bất biến có thể không cho xóa từng đối tượng ngay; phải quản lý vòng đời backup và **ngăn dữ liệu đã hết hạn quay lại sử dụng sau restore** theo chính sách.

### 16.3. Cleanup trong luồng lỗi

Nếu OCR timeout, file tạm và output dang dở vẫn tồn tại trừ khi thiết kế cleanup. Cần có cơ chế:

- kết thúc thành công: chỉ giữ kết quả được duyệt;
- thất bại có retry: lưu đúng tham chiếu và thời hạn có giới hạn;
- hủy tác vụ: thu hồi tệp tạm và công việc đang chạy theo khả năng;
- review kéo dài: quyết định rõ nơi giữ, người xem và thời hạn;
- provider lỗi: quản lý bản sao đã gửi và trạng thái xóa bên nhận;
- job dọn dẹp thất bại: phát hiện, cảnh báo và kiểm tra lại.

## 17. Dữ liệu kiểm thử và huấn luyện OCR

### 17.1. Không lấy ảnh production làm fixture mặc định

Bộ kiểm thử OCR cần phản ánh chữ viết tay, dấu tiếng Việt, ảnh nghiêng, độ phân giải thấp, bố cục đa dạng và lỗi OCR. Điều đó **không đòi hỏi sao chép ảnh giấy tờ hoặc hồ sơ của người thật** vào repository/CI.

Có thể tạo:

- chứng từ giả với tên, địa chỉ, số tham chiếu và hình minh họa giả;
- ảnh có chữ viết tay được tạo riêng cho test;
- ảnh chụp theo nhiều góc, độ sáng, nhiễu và kích thước;
- dữ liệu bố cục có nhiều trường nhạy cảm giả để kiểm tra redaction;
- PDF nhiều trang/layer giả để tìm nguy cơ nội dung ẩn;
- tình huống sai OCR có chủ đích để kiểm tra `REVIEW_REQUIRED`.

Nếu sử dụng dữ liệu thật cho một mục đích chuyên biệt, cần đánh giá mục đích, căn cứ/điều kiện xử lý, quyền, phương án giảm nhận diện, giới hạn truy cập, lịch xóa và rủi ro tái định danh. **Làm mờ tên mà vẫn giữ mã, khuôn mặt, địa chỉ hoặc thời gian chi tiết chưa chắc là ẩn danh.**

### 17.2. Tập đánh giá chất lượng OCR cũng là dữ liệu cần bảo vệ

Để đo độ chính xác, có thể cần cặp **ảnh và ground-truth text**. Nếu các cặp chứa dữ liệu thật, ground truth là bản sao rất dễ tìm kiếm; phải phân quyền, giảm dữ liệu, giữ đúng mục đích, không đặt công khai trong ticket, ví dụ tài liệu hay repository.

Với dữ liệu huấn luyện hoặc cải thiện mô hình, phải đánh giá riêng chính sách sử dụng, lưu giữ, nhà cung cấp và khả năng mô hình vô tình tái tạo nội dung nhạy cảm.

## 18. Chất lượng OCR và kiểm soát tự động hóa

Chất lượng kỹ thuật và bảo vệ dữ liệu có quan hệ hai chiều: OCR sai có thể **lộ dữ liệu không được nhận diện** hoặc **ra quyết định nghiệp vụ sai**.

| Chỉ số / phép kiểm tra | Ý nghĩa | Hạn chế |
| --- | --- | --- |
| **Character Error Rate (CER)** | Mức sai khác ký tự trên tập đối chiếu | Trung bình có thể che khuất lỗi tại trường quan trọng |
| **Word Error Rate (WER)** | Sai khác từ/cụm từ | Không đủ để đánh giá bố cục bảng và số định danh |
| **Field extraction accuracy** | Tỷ lệ trường nghiệp vụ được lấy đúng | Phải đo riêng theo loại tài liệu và trường |
| **Sensitive-region recall** | Tỷ lệ vùng nhạy cảm thật được phát hiện | Quan trọng khi muốn tránh bỏ sót trong redaction |
| **Sensitive-region precision** | Tỷ lệ vùng cảnh báo thực sự nhạy cảm | Dương tính giả cao có thể cản trở phát hành |
| **Redaction verification pass** | Bản xuất không còn nội dung cần che theo kiểm thử | Phải bổ sung kiểm tra metadata, phi văn bản và định dạng |
| **Uncertain-case routing** | Trường hợp mơ hồ được chuyển review đúng | Không được ép kết quả để tăng tỷ lệ tự động |
| **Unnecessary-data retention** | Số nơi còn raw OCR/ảnh ngoài mục đích | Cần inventory và đối soát nơi lưu |

Đo trên **dữ liệu giả hoặc tập đánh giá được phép sử dụng**, có phân tầng theo ngôn ngữ, độ phân giải, kiểu tài liệu và điều kiện chụp. Một hệ thống đạt điểm OCR tốt ở hóa đơn in không chứng minh nó an toàn khi dùng với giấy viết tay hoặc thẻ định danh.

### 18.1. Trạng thái xử lý thay vì đoán

Ví dụ có thể dùng `RECEIVED`, `PROCESSING`, `EXTRACTED`, `REVIEW_REQUIRED`, `VERIFIED`, `REJECTED`, `EXPIRED`. Khi không trích được mã đáng tin, trả `REVIEW_REQUIRED`, không điền một giá trị dự đoán rồi ghi nó như kết quả đã xác minh.

Quyền chỉnh sửa kết quả OCR và quyền duyệt ngoại lệ nên được xác định; khi sửa trường nghiệp vụ phải ghi bằng chứng đủ và bảo vệ thông tin nguồn.

## 19. Kiểm thử bảo vệ dữ liệu cho pipeline image/OCR

Một bộ kiểm thử cần đi qua **ingress → OCR → policy → output → bản sao → retention**, gồm cả thành công, lỗi và retry.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Upload ảnh quá kích thước, sai định dạng hoặc file nguy hiểm | Bị từ chối/xử lý an toàn; không tạo bản sao thừa |
| Ảnh có EXIF GPS nhưng tác vụ không cần vị trí | Metadata không được chia sẻ ngoài phạm vi |
| Chỉ cần mã vận đơn | Output không chứa điện thoại/địa chỉ trong OCR text hoặc serializer |
| OCR bỏ sót số viết tay | Ảnh không tự được đánh dấu an toàn để chia sẻ công khai |
| OCR đọc sai mã tham chiếu | Không ghi `VERIFIED` nếu không đối chiếu nguồn nghiệp vụ |
| Vùng redaction bị lệch do resize/rotate | Kiểm tra đầu ra phát hiện nội dung còn lộ |
| PDF có text layer/thumbnail ẩn | Bản đã redact không còn phần nội dung bị loại trong các layer liên quan |
| Reviewer không được giao vụ việc | Không xem raw image hoặc full OCR text |
| Job gặp timeout và retry | File tạm, queue, DLQ có TTL và cleanup phù hợp |
| Provider OCR ngoài tổ chức | Chỉ truyền dữ liệu trong phạm vi được phê duyệt; retention bên nhận được đánh giá |
| Debug logger hoặc APM được bật | Không phát tán raw image, OCR text và metadata nhạy cảm |
| Người dùng yêu cầu xóa | Xử lý tất cả bản sao liên quan, ngoại lệ giữ được rà soát |
| Restore backup cũ | Không vô tình tái đưa dữ liệu quá hạn vào workflow đang hoạt động |
| Đưa dataset production sang test | Không tự sao chép; ưu tiên dữ liệu giả và đường phê duyệt riêng |

### 19.1. Test case ở mức hợp đồng

```text
Given:
  - ảnh phiếu giao hàng giả có mã vận đơn, tên và số điện thoại
  - service chỉ có mục đích TRACKING_REF_VERIFICATION
When:
  - request được xử lý qua pipeline OCR
Then:
  - API trả trackingRef đã được đối chiếu hoặc REVIEW_REQUIRED
  - không trả raw image, OCR full text, phone, address
  - log/trace/metrics không chứa dữ liệu trên
  - reviewer chỉ được xem nguồn khi có quyền với đúng vụ việc
  - ảnh tạm, text OCR, retry và dẫn xuất theo lịch retention đã duyệt

Given:
  - phát hành bản ảnh đã redact
When:
  - người nhận tải file về
Then:
  - vùng nhạy cảm không còn tồn tại ở pixel/layer theo kiểm chứng
  - file metadata/thumbnail không tiết lộ nội dung bị loại
  - URL tải bản gốc không được cấp cho người nhận đó
```

Test unit của hàm mask text **không thay thế** việc kiểm tra bản ảnh/PDF thực tế được phân phối qua API hoặc object storage.

## 20. Tình huống thực hành: Ảnh phiếu giao hàng và OCR

Một doanh nghiệp có tính năng “xác nhận đã giao” qua ảnh phiếu. Bản chụp thường có **mã vận đơn, thời điểm, họ tên, số điện thoại, địa chỉ người nhận và chữ ký**. Ứng dụng:

1. Upload ảnh lên object storage, không loại EXIF.
2. Gửi nguyên ảnh tới OCR bên ngoài và lưu toàn bộ phản hồi OCR dạng JSON.
3. Dùng regex lấy mã vận đơn; nếu regex thất bại, nhân viên hỗ trợ xem full ảnh.
4. Ghi `ocrResponse` vào log khi timeout hoặc mã không khớp.
5. Sinh thumbnail từ ảnh gốc để hiện ở trang lịch sử của nhiều nhóm nội bộ.
6. Đẩy toàn bộ ảnh và OCR text vào data warehouse để “sau này phân tích”.
7. Sao chép một tháng dữ liệu production sang staging để thử model mới.
8. Sau khi đơn giao xong, chỉ xóa object nguồn; bản text, thumbnail, DLQ và backup không được rà soát.

**Yêu cầu:** Chỉ ra sai lệch về mục đích, phân loại, ranh giới chia sẻ và vòng đời; thiết kế lại pipeline giảm dữ liệu nhưng vẫn xác minh được giao hàng.

### 20.1. Xác định lại mục đích và tập dữ liệu

Mục đích A: **đối chiếu mã vận đơn của đơn đang cần xác nhận**. Tập trường có thể đủ gồm mã vận đơn và kết quả so khớp.

Mục đích B, nếu được xác nhận riêng: **xem chứng từ khi có tranh chấp/ngoại lệ hợp lệ**. Cần làm rõ có phải giữ bản gốc, loại chứng từ, người xem và điều kiện kết thúc không; không mặc định mọi nhóm nhân viên đều được xem toàn ảnh.

Mục đích C: **thống kê hiệu quả giao hàng**. Thường có thể sử dụng trạng thái, kỳ và số lượng tổng hợp, không cần bản OCR thô chứa thông tin liên lạc.

### 20.2. Ma trận sai lệch và hướng xử lý

| Thành phần | Sai lệch | Hướng thiết kế |
| --- | --- | --- |
| Upload và EXIF | Giữ metadata vị trí không cần | Kiểm tra và loại/giới hạn EXIF trong bản xử lý hoặc bản chia sẻ |
| OCR provider | Chuyển nguyên ảnh chưa kiểm tra phạm vi | Đánh giá nhà cung cấp, quyền/retention; cân nhắc crop khi hợp mục đích và an toàn |
| Full OCR JSON | Nhân bản dễ tìm kiếm tất cả thông tin | Chỉ giữ trường kết quả cần và bằng chứng phù hợp; full text tạm phải có TTL |
| Hỗ trợ xem ảnh | Role chung có thể xem quá nhiều hồ sơ | Review theo vụ việc được giao, thời hạn và audit |
| Error log | Đưa PII vào log collector | Thay bằng mã lỗi, tham chiếu job, không log raw result |
| Thumbnail | Tạo một bản ảnh chưa được che cho nhiều vai trò | Preview theo quyền, redaction được kiểm chứng nếu chia sẻ |
| Warehouse | Gửi tài liệu thô “để dùng sau” | Chỉ xuất các trường/số liệu cần cho mục đích được duyệt |
| Staging | Bản sao dữ liệu thật sang môi trường khác | Tạo tài liệu giả, test bố cục và OCR bằng bộ dữ liệu được duyệt |
| Deletion | Chỉ xóa object gốc, bỏ qua dẫn xuất | Lineage và quy trình xử lý raw, text, thumbnails, exports, backup theo policy |

### 20.3. Pipeline thay thế gợi ý

```mermaid
flowchart TD
    A[Nhận ảnh theo đúng mục đích] --> B[Validate file, quyền, dung lượng]
    B --> C[Kho tạm có TTL]
    C --> D[Nhận dạng vùng mã / OCR tối thiểu]
    D --> E{Mã hợp lệ và khớp đơn?}
    E -->|Có| F[Kết quả MATCH với mã tham chiếu]
    E -->|Chưa chắc| G[Review có phân quyền]
    F --> H[(Kho kết quả nghiệp vụ)]
    G --> H
    C --> I[Xử lý bản nguồn theo retention được duyệt]
    D --> J[Xóa text, crop, job artifacts không cần]
    H --> K[API chỉ trả dữ liệu ít trường]
    K --> L[Log chỉ metadata vận hành]
```

Chỉ giữ ảnh gốc nếu có lý do và chính sách retention được duyệt. Nếu cần xem bản đã che, phải tạo **bản redacted độc lập được kiểm chứng**, không chỉ che bằng CSS. Các trường hợp không chắc chắn phải review, không tự bịa mã hoặc xác nhận sai đơn.

### 20.4. Tiêu chí nghiệm thu

1. API chỉ trả mã/ trạng thái cần thiết; không có full OCR JSON hoặc raw image trong response của consumer thông thường.
2. OCR không tự động thu thêm dữ liệu ngoài nhu cầu; các đường dùng provider bên ngoài có thẩm quyền, dữ liệu, nơi lưu và thời hạn rõ.
3. EXIF, QR/barcode, chữ ký, tên và điện thoại được đánh giá theo đúng nội dung cần kiểm soát; không coi OCR-only scanner là đầy đủ.
4. Preview, PDF/ảnh redacted loại đúng nội dung nhạy cảm trong pixel, text layer và metadata liên quan; người nhận không tải được bản gốc.
5. Reviewer xem đúng vụ việc và thao tác có audit tối thiểu; người không được giao vụ việc không đọc được.
6. Log, APM, retry, DLQ, search index, warehouse, CI/staging không chứa ảnh/text nhạy cảm ngoài mục đích.
7. Bản gốc, text, crop, preview, các dẫn xuất và backup có owner, lịch giữ, ngoại lệ và xác minh xử lý khi hết mục đích.
8. OCR sai hoặc không chắc tạo `REVIEW_REQUIRED`; không tự xác nhận sai thông tin.
9. Test với ảnh giả gồm chữ mờ, xoay, dấu tiếng Việt, vùng nhạy cảm chồng nhau và các định dạng nhiều layer.
10. Hồ sơ kiểm chứng ghi policy ID, phiên bản, kết quả test và tham chiếu; không đính kèm dữ liệu khách hàng thật vào tài liệu kiểm thử công khai.

### Câu hỏi tự kiểm tra

1. Tại sao lưu OCR text có thể làm tăng rủi ro so với chỉ lưu ảnh nguồn?
2. Một ảnh đã che số điện thoại bằng lớp phủ ở frontend có đủ điều kiện chia sẻ không?
3. EXIF GPS, thumbnail và text layer của PDF liên quan thế nào đến redaction?
4. Vì sao OCR confidence cao chưa chứng minh mã vận đơn đúng về nghiệp vụ?
5. Khi ảnh được resize/rotate trước OCR, cần chú ý gì khi dùng bounding boxes để che dữ liệu?
6. Nếu OCR không phát hiện số điện thoại viết tay, có thể kết luận ảnh không chứa PII không?
7. Dịch vụ OCR bên ngoài tạo ra những điểm xử lý/bản sao nào phải kiểm kê?
8. Việc xóa raw image khỏi object storage có đủ để hoàn tất yêu cầu xóa không?
9. Có thể kiểm thử redaction/OCR với dữ liệu giả như thế nào mà vẫn bao phủ ca lỗi?
10. Nếu OCR text được đưa vào LLM, cần làm gì với các câu chỉ thị nằm bên trong ảnh?

## 21. Ghi nhớ

**Ảnh và OCR là một chuỗi xử lý tạo nhiều tài sản dữ liệu**, không phải chỉ một file upload và một chuỗi ký tự. Dữ liệu nhạy cảm có thể tồn tại trong pixel, vùng chữ, metadata, preview, text layer, bản OCR, kết quả suy luận và các bản sao vận hành; khả năng phát hiện của OCR không bao trùm tất cả những dạng này.

Để phân loại và tối thiểu hóa hiệu quả, hãy bắt đầu từ **mục đích cụ thể**, chọn **trường/vùng và mức chi tiết đủ cần**, áp dụng **phát hiện kết hợp với review khi không chắc**, **redaction thực sự tại bản được phát hành**, giới hạn actor và người nhận, đồng thời quản lý **lineage và retention của mọi bản nguồn/dẫn xuất**. Kết luận an toàn phải dựa trên **đường dữ liệu và tệp đầu ra đã kiểm chứng**, không chỉ dựa vào nhãn, regex hoặc một màn hình hiển thị đã che.

