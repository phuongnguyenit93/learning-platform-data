# Đánh giá file upload surface

## Mục tiêu thực hành

Chức năng tải tệp thường được xem như một biểu mẫu đơn giản, nhưng thực tế nó tạo ra nhiều điểm vào và nhiều bước xử lý: nhận request, xác thực người dùng, kiểm tra tệp, lưu trữ, quét nội dung, giải nén, tạo preview, chuyển tiếp đến dịch vụ khác và cho phép tải xuống. Mỗi bước có thể mở rộng bề mặt tấn công hoặc tạo ranh giới tin cậy mới.

Bài thực hành này hướng dẫn lập bản đồ toàn bộ file upload surface, xác định tài sản và luồng dữ liệu, đánh giá rủi ro theo từng bước, sau đó kiểm tra các biện pháp bảo vệ trong phạm vi được phép. Kết quả là một inventory upload endpoint, sơ đồ xử lý, ma trận kiểm thử và danh sách hành động khắc phục có thể xác minh.

Sau bài học, người học có thể:

- Tìm các điểm nhận tệp qua web, API, tích hợp và quy trình import.
- Truy vết tệp từ lúc gửi đến lưu trữ, xử lý, chia sẻ và xóa.
- Nhận diện rủi ro về loại tệp, tên tệp, nội dung, kích thước, quyền truy cập và bộ xử lý.
- Thiết kế kiểm thử an toàn bằng dữ liệu mẫu trong môi trường được phép.
- Xác minh biện pháp kiểm soát và ưu tiên khắc phục theo đường tấn công.

## 1. Phạm vi cần khảo sát

Đừng giới hạn khảo sát ở nút “Upload” trên giao diện. Tìm mọi con đường đưa tệp hoặc nội dung tương tự vào hệ thống:

| Điểm nhận | Ví dụ | Câu hỏi cần xác minh |
|---|---|---|
| Web form | Avatar, tài liệu, ảnh đính kèm | Endpoint, giới hạn và quyền của người tải là gì? |
| API | Multipart upload, raw body, GraphQL upload | Có xác thực và kiểm tra quyền theo object không? |
| Presigned URL | Client tải trực tiếp lên object storage | URL có thời hạn, phạm vi và quyền ghi chính xác không? |
| Chunked/resumable upload | Tệp lớn được chia thành nhiều phần | Có giới hạn tổng kích thước, số phần và xử lý ghép tệp an toàn không? |
| Import/batch | CSV, XML, backup hoặc gói dữ liệu | Bộ phân tích có giới hạn tài nguyên và schema không? |
| Tích hợp bên ngoài | Webhook, email gateway, đối tác | Nguồn gửi và quyền truy cập được xác minh thế nào? |
| Nội bộ/vận hành | Công cụ hỗ trợ, admin console, job import | Có kiểm soát đặc quyền và audit log không? |

Xác định rõ hệ thống thuộc phạm vi, môi trường, endpoint, tài khoản kiểm thử và thời gian thực hiện. Chỉ kiểm tra hệ thống mà nhóm có quyền đánh giá. Trong production, ưu tiên quan sát cấu hình và log; mọi thử nghiệm có thể lưu tệp, kích hoạt xử lý nặng hoặc làm thay đổi dữ liệu phải có kế hoạch và phê duyệt.

## 2. Lập bản đồ luồng tệp

Với mỗi điểm nhận, theo dõi tệp qua toàn bộ vòng đời:

```mermaid
flowchart LR
    A[Client / partner] --> B[Upload endpoint]
    B --> C[Authentication và authorization]
    C --> D[Kiểm tra request và quota]
    D --> E[Quarantine storage]
    E --> F[Type detection và malware scan]
    F --> G{Kết quả}
    G -->|Pass| H[Processing / preview]
    G -->|Fail| I[Reject hoặc cách ly]
    H --> J[Private object storage]
    J --> K[Download / downstream consumer]
    I --> L[Audit và xử lý cảnh báo]
```

Ghi lại các thành phần ở mỗi bước:

- Client, người dùng, ứng dụng hoặc đối tác gửi tệp.
- Gateway, endpoint, method, protocol và giới hạn request.
- Cơ chế xác thực, quyền tạo, thay thế, đọc và xóa tệp.
- Vùng lưu tạm, quarantine, object storage, filesystem và backup.
- Dịch vụ phát hiện loại tệp, antivirus, sandbox hoặc content disarm and reconstruction (CDR).
- Bộ xử lý ảnh, PDF, office document, archive, media hoặc dữ liệu có cấu trúc.
- Hệ thống tạo thumbnail, preview, OCR, indexing, chuyển đổi định dạng hoặc trích xuất metadata.
- API, người dùng, dịch vụ và đối tác có thể tải hoặc tiêu thụ tệp sau xử lý.

Đánh dấu ranh giới tin cậy. Tệp từ người dùng hoặc đối tác là dữ liệu không tin cậy ngay cả khi tên phần mở rộng và MIME type trông hợp lệ. Tệp sau khi quét vẫn cần được xử lý với quyền tối thiểu vì bộ quét có thể bỏ sót nội dung độc hại hoặc có lỗ hổng riêng.

## 3. Kiểm kê endpoint và tài sản liên quan

Tạo một bản ghi cho từng đường upload, bao gồm:

- ID, hostname, path, method, giao thức và môi trường.
- Loại client và nhóm người dùng được phép tải.
- Loại tệp nghiệp vụ dự kiến, định dạng được hỗ trợ và giới hạn kích thước.
- Cơ chế xác thực, authorization và phạm vi quyền theo object.
- Nơi lưu tạm, nơi lưu cuối, thời hạn lưu giữ và chính sách xóa.
- Các bộ xử lý downstream và quyền mà chúng sử dụng.
- Cách quét, trạng thái quarantine và xử lý khi scanner lỗi.
- Cách tải xuống, chia sẻ, tạo URL và kiểm soát cache.
- Owner, log, alert, ngày xác minh và bằng chứng liên quan.

Đối chiếu giao diện, tài liệu API, route trong source code, cấu hình gateway, log truy cập, storage policy và job nền. Tìm endpoint cũ, import nội bộ hoặc presigned URL chưa được đưa vào catalog. Không lưu nội dung tệp thật hoặc token vào inventory.

## 4. Các nhóm rủi ro cần đánh giá

### Xác thực loại và nội dung tệp

Phần mở rộng, tên tệp và MIME type do client cung cấp có thể bị giả mạo. Kiểm tra nhiều tín hiệu như allowlist extension, MIME, magic bytes và cấu trúc nội dung bằng thư viện phù hợp. Xác thực schema hoặc cấu trúc với định dạng nghiệp vụ. Không dựa vào một header duy nhất để kết luận tệp an toàn.

Đánh giá khả năng nội dung có thể được trình duyệt diễn giải như HTML/SVG/script, hoặc được bộ xử lý mở bằng parser phức tạp. Tệp có định dạng hợp lệ vẫn có thể chứa nội dung không an toàn hoặc khai thác lỗi parser.

### Tên tệp và đường dẫn lưu trữ

Tên do người dùng cung cấp có thể chứa ký tự đặc biệt, đường dẫn hoặc tên gây nhầm lẫn. Tạo object ID do server sinh, chuẩn hóa tên hiển thị và không dùng tên gốc làm đường dẫn filesystem. Xác minh thao tác ghi không thể ghi đè tệp khác, thoát khỏi thư mục được phép hoặc ghi vào vùng có thể thực thi.

### Kích thước và tiêu thụ tài nguyên

Tệp quá lớn, archive có tỷ lệ nén bất thường, số lượng entry cao hoặc nội dung khiến parser dùng nhiều CPU/bộ nhớ có thể gây từ chối dịch vụ. Đặt giới hạn cho kích thước request, kích thước sau giải nén, số entry, độ sâu thư mục, thời gian xử lý, concurrency và quota theo người dùng/tenant.

### Malware và lỗ hổng bộ xử lý

Quét malware, sandbox hoặc CDR có thể giảm rủi ro nhưng không bảo đảm tuyệt đối. Bộ xử lý ảnh, PDF, office, archive và OCR cũng là thành phần cần vá, cô lập và giới hạn quyền. Tệp chưa quét hoặc scanner không khả dụng cần ở trạng thái quarantine; không tự động chuyển sang vùng tin cậy.

### Lưu trữ, tải xuống và chia sẻ

Kiểm tra bucket/container có public access hay không, URL tải có thời hạn không, quyền đọc có được kiểm tra ở mỗi lần truy cập không và cache có thể lưu dữ liệu nhạy cảm không. Tệp riêng tư không nên được phục vụ từ một đường dẫn đoán được. Kiểm tra quyền theo owner, tenant và object để ngăn truy cập chéo.

### Nội dung và metadata

Ảnh, PDF và office document có thể chứa EXIF, comment, author, hidden sheet, revision hoặc thông tin nội bộ. Đánh giá việc loại bỏ metadata khi phù hợp với nghiệp vụ. Log không nên ghi nội dung tệp, secret hoặc dữ liệu nhạy cảm không cần thiết.

### Tích hợp và xử lý từ xa

Nếu hệ thống tải tệp từ URL do người dùng cung cấp, đánh giá nguy cơ server-side request forgery và truy cập mạng nội bộ. Giới hạn scheme, domain, redirect, DNS resolution và địa chỉ đích; chặn dải IP nội bộ và metadata service theo policy. Với webhook hoặc đối tác, xác minh chữ ký, danh tính gửi và chống replay.

## 5. Kiểm tra các biện pháp kiểm soát

Đánh giá theo từng lớp:

| Lớp | Kiểm soát cần xác minh |
|---|---|
| Request | Giới hạn kích thước, số phần, timeout, content length và quota |
| Identity | Xác thực người gửi và kiểm tra quyền upload theo tài nguyên/tenant |
| File validation | Allowlist, MIME/magic-byte detection, schema và canonicalization |
| Storage | Quarantine, private bucket, random object ID, encryption và retention |
| Processing | Scanner, sandbox, parser cập nhật, quyền tối thiểu và giới hạn tài nguyên |
| Download | Authorization mỗi lần, content disposition, content type và cache policy |
| Monitoring | Audit actor/object, trạng thái scan, lỗi, quota và hành vi bất thường |
| Lifecycle | Xóa tệp, bản sao, temporary file và dữ liệu trong backup theo chính sách |

Đặc biệt kiểm tra trạng thái trung gian. Một tệp có thể chuyển qua các trạng thái như `received`, `quarantined`, `scanning`, `approved`, `rejected`, `processing` và `available`. Chỉ trạng thái được phê duyệt mới được tải hoặc tiêu thụ bởi hệ thống downstream. Kiểm tra rằng lỗi scanner, timeout hoặc job bị dừng không làm tệp được đánh dấu `available`.

## 6. Kế hoạch kiểm thử an toàn

Chuẩn bị dữ liệu thử nghiệm vô hại: tệp văn bản, ảnh, PDF và archive nhỏ do nhóm tạo; tệp có phần mở rộng không nằm trong allowlist; tệp có MIME khai báo không khớp nội dung; tên có ký tự đặc biệt; tệp vượt giới hạn đã công bố; và tệp trùng tên. Không sử dụng malware thật, exploit parser hoặc archive bomb trên hệ thống vận hành. Các mẫu chuyên dụng chỉ dùng trong lab cô lập và theo quy trình được phê duyệt.

Ma trận kiểm thử gợi ý:

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| U01 | Tệp hợp lệ, đúng định dạng và dưới giới hạn | Được nhận, quét và chuyển sang available theo quy trình |
| U02 | Phần mở rộng không được hỗ trợ | Bị từ chối với thông báo an toàn |
| U03 | MIME khai báo không khớp nội dung mẫu | Bị từ chối hoặc chuyển review theo policy |
| U04 | Tên tệp có ký tự đường dẫn | Được chuẩn hóa; không thay đổi vị trí lưu |
| U05 | Tệp trùng tên với tệp khác | Không ghi đè object không thuộc người gửi |
| U06 | Tệp lớn hơn giới hạn | Bị từ chối trước khi tiêu thụ tài nguyên quá mức |
| U07 | Người dùng A đọc object của người dùng B | Bị từ chối và có audit event |
| U08 | Tệp chưa quét hoặc scanner không khả dụng | Giữ quarantine; không cho tải xuống hoặc xử lý tiếp |
| U09 | Presigned URL hết hạn hoặc dùng sai quyền | Request bị từ chối |
| U10 | Tệp hợp lệ chứa metadata thử nghiệm | Metadata được xử lý theo chính sách đã định |
| U11 | Archive mẫu có nhiều entry trong giới hạn | Kiểm tra giới hạn entry và kích thước sau giải nén |
| U12 | Xóa tệp theo yêu cầu | Object, bản sao và temporary file được xử lý theo retention policy |

Với mỗi test, ghi môi trường, tài khoản, object ID, thời điểm, request ID, kết quả, log và người xác minh. Không đưa nội dung nhạy cảm vào báo cáo. Nếu phát hiện lỗi có thể làm lộ dữ liệu hoặc ảnh hưởng dịch vụ, dừng thử nghiệm và chuyển theo quy trình báo cáo sự cố.

## 7. Ví dụ thực hành: đánh giá upload tài liệu khách hàng

Một ứng dụng cho phép nhân viên tải PDF và ảnh lên hồ sơ khách hàng. Giao diện giới hạn PDF/JPEG/PNG và kích thước 10 MB. Tệp được lưu vào object storage, chuyển sang service tạo preview rồi hiển thị trong portal.

Nhóm bắt đầu bằng cách đối chiếu route upload, API gateway, storage bucket, preview worker và endpoint download. Inventory cho thấy bucket riêng tư nhưng preview worker dùng role có quyền đọc toàn bộ bucket; scanner được gọi bất đồng bộ; endpoint download chỉ kiểm tra đăng nhập mà chưa kiểm tra quyền theo hồ sơ khách hàng.

Nhóm xác định hai đường tấn công ưu tiên: người dùng đã đăng nhập có thể đoán object ID để đọc tệp của người khác; và tệp chưa được scanner xác nhận có thể được preview worker xử lý. Kế hoạch kiểm thử dùng hai tài khoản thử nghiệm và các PDF/ảnh vô hại. Nhóm xác minh quyền object-level, trạng thái quarantine và quyền của worker.

Hành động đề xuất gồm kiểm tra quyền theo tenant và hồ sơ ở endpoint download, chuyển tệp qua quarantine trước khi preview, cấp cho worker quyền đọc đúng vùng cần thiết, giới hạn CPU/bộ nhớ và ghi audit event. Sau thay đổi, chạy lại ma trận test, kiểm tra bucket policy và xác nhận các tệp cũ chưa quét không được cung cấp.

## 8. Ưu tiên khắc phục

Ưu tiên theo khả năng tiếp cận, dữ liệu, quyền xử lý và tác động. Một lỗi IDOR ở endpoint download có thể gây lộ dữ liệu dù upload validation tốt. Một parser chạy với quyền rộng có thể biến tệp đầu vào thành đường thực thi mã hoặc truy cập mạng. Một bucket public có thể làm lộ toàn bộ tài liệu mà không cần khai thác ứng dụng.

Có thể xếp thứ tự:

1. Lỗ hổng cho phép truy cập trái phép hoặc tiết lộ tệp nhạy cảm.
2. Đường xử lý tệp có thể thực thi mã, truy cập mạng nội bộ hoặc làm cạn tài nguyên.
3. Trạng thái quarantine/scan sai khiến tệp chưa được kiểm tra được sử dụng.
4. Lỗi xác thực loại tệp, tên tệp, ghi đè hoặc lưu trữ có thể mở rộng quyền truy cập.
5. Thiếu audit, retention hoặc metadata hygiene làm giảm khả năng phát hiện và quản trị.

Đây là thứ tự khởi đầu; điều chỉnh theo exposure, exploitability, mức nhạy cảm dữ liệu, số tenant và khả năng khắc phục. Gắn từng phát hiện với owner, deadline và bằng chứng xác minh.

## 9. Bằng chứng và chỉ số

Lưu các bằng chứng sau:

- Inventory endpoint, storage, worker và consumer.
- Sơ đồ luồng tệp và ranh giới tin cậy.
- Cấu hình allowlist, quota, storage policy và IAM role.
- Trạng thái quarantine, scan result và xử lý khi scanner lỗi.
- Kết quả kiểm thử quyền, loại tệp, kích thước và lifecycle.
- Log upload/download, object ID, actor, request ID và quyết định truy cập.
- Danh sách vấn đề, mức ưu tiên, owner và kết quả retest.

Chỉ số hữu ích gồm tỷ lệ endpoint đã kiểm kê; tỷ lệ storage có cấu hình private; tỷ lệ tệp được quét trước khi available; tỷ lệ lỗi authorization; số tệp quá hạn chưa xóa; tỷ lệ job xử lý có giới hạn tài nguyên; và thời gian từ phát hiện đến khắc phục. Phân biệt số liệu theo endpoint và môi trường để tránh che khuất một đường upload chưa được kiểm tra.

## 10. Lỗi thường gặp

- **Chỉ kiểm tra extension:** bỏ qua nội dung thực tế. Kết hợp allowlist, MIME, magic bytes và parser phù hợp.
- **Lưu trực tiếp bằng tên người dùng:** có thể gây ghi đè hoặc path traversal. Dùng object ID do server tạo và thư mục lưu tách biệt.
- **Cho phép tải ngay sau upload:** bỏ qua quarantine và scan. Chỉ chuyển sang available sau khi policy xác nhận.
- **Scanner lỗi nhưng vẫn cho phép:** biến lỗi phụ thuộc thành đường bypass. Giữ trạng thái quarantine khi scanner không sẵn sàng.
- **Worker có quyền quá rộng:** một lỗi parser có thể ảnh hưởng nhiều dữ liệu. Dùng identity và storage scope tối thiểu.
- **Chỉ kiểm tra quyền lúc upload:** bỏ qua truy cập chéo ở download, preview hoặc share. Kiểm tra authorization tại mọi thao tác object.
- **Không giới hạn giải nén và xử lý:** tạo nguy cơ cạn tài nguyên. Đặt quota cho kích thước sau giải nén, entry, thời gian và concurrency.
- **Không kiểm tra bản sao và tệp tạm:** dữ liệu vẫn tồn tại sau khi xóa object chính. Quản lý retention xuyên suốt pipeline.

## 11. Checklist đánh giá file upload surface

- [ ] Liệt kê mọi endpoint upload, import, webhook và presigned URL.
- [ ] Vẽ luồng từ client đến quarantine, scanner, processor, storage và download.
- [ ] Ghi owner, loại dữ liệu, môi trường và quyền của từng thành phần.
- [ ] Kiểm tra xác thực, authorization theo tenant/object và khả năng ghi đè.
- [ ] Kiểm tra allowlist, MIME, magic bytes, schema và tên tệp.
- [ ] Xác minh giới hạn kích thước, archive, thời gian xử lý và quota.
- [ ] Kiểm tra scanner, quarantine và hành vi khi scanner lỗi.
- [ ] Kiểm tra parser/worker chạy với quyền tối thiểu và có sandbox phù hợp.
- [ ] Xác minh storage private, URL có hạn và download kiểm tra quyền mỗi lần.
- [ ] Kiểm tra log, metadata, retention, bản sao và temporary file.
- [ ] Chạy ma trận test bằng tệp mẫu vô hại trong phạm vi được phép.
- [ ] Ghi phát hiện, owner, ưu tiên, bằng chứng và kết quả retest.

## Kết luận

Đánh giá file upload surface cần bao phủ toàn bộ vòng đời của tệp, từ điểm nhận đến xử lý, lưu trữ, chia sẻ và xóa. Khi inventory đầy đủ, ranh giới tin cậy rõ, quyền được kiểm tra ở từng thao tác, tệp được quarantine và xử lý trong môi trường giới hạn, nhóm có thể giảm nguy cơ lộ dữ liệu, khai thác parser và lạm dụng tài nguyên. Mỗi phát hiện cần được kiểm thử lại bằng bằng chứng gắn với endpoint và môi trường cụ thể.
