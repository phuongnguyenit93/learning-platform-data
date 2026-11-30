# Lưu trữ trong object storage và backup

**Chương:** Lưu trữ và thời hạn  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — tìm hiểu bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập đến thông báo minh bạch và quyền của chủ thể; thực hành Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

LearnHub cho phép người học tải ảnh đại diện, chứng chỉ, tệp đính kèm trong yêu cầu hỗ trợ và bài làm. Những tệp này được lưu trong **object storage**. Hệ thống đồng thời có **versioning**, bản sao phục hồi ở vùng khác, một **backup** hàng ngày và mạng phân phối nội dung (**CDN**) để tải ảnh nhanh hơn.

Một người học yêu cầu xóa tệp tài liệu cá nhân theo điều kiện hợp lệ. Backend trả HTTP 204, giao diện không còn hiển thị tệp và bảng metadata đổi thành `DELETED`. Vài tuần sau, đội vận hành phục hồi từ bản backup cũ sau sự cố. Tệp lại xuất hiện trong danh sách tải xuống, một phiên bản cũ vẫn còn trong bucket và link chia sẻ đã phát hành trước đó có thể truy cập theo cách ngoài dự kiến.

**Điều gì sai?** Không phải chỉ do “quên xóa file”. Hệ thống đã nhầm **xóa tham chiếu ứng dụng**, **xóa object hiện hành**, **xóa mọi version/bản nhân bản**, **xóa tại backup** và **bảo đảm dữ liệu không tái xuất hiện sau restore** là cùng một thao tác.

Bài học này giải thích cách thiết kế **object storage và backup** sao cho vừa bảo vệ **tính sẵn sàng, toàn vẹn, phục hồi**, vừa thực hiện **giới hạn thời gian lưu giữ, giảm dữ liệu, kiểm soát người nhận và quyền của chủ thể dữ liệu**. Đây là bài về **kiến trúc và vận hành vòng đời dữ liệu cá nhân**, không chỉ về lệnh xóa một object.

> **Giới hạn pháp lý:** Thời hạn lưu, quyền xóa, hạn chế xử lý, nghĩa vụ giữ chứng cứ, yêu cầu sao lưu, điều kiện pháp lý với dữ liệu tại nước ngoài và trường hợp ngoại lệ phụ thuộc **dữ liệu, mục đích, vai trò tổ chức, pháp luật đang áp dụng và quy định chuyên ngành**. Không có một số ngày universal cho mọi object hay mọi backup. Một số bản sao bất biến hoặc backup phục hồi có thể cần cách xử lý khác dữ liệu hoạt động, nhưng **không được mặc nhiên xem backup là vùng miễn trách nhiệm quyền riêng tư**. Tài liệu dùng các khoảng thời gian ví dụ chỉ để luyện thiết kế; cần Owner/Privacy/Legal phê duyệt từng lịch thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **bucket, object, key, metadata, object version, storage class, lifecycle rule, replication, backup và restore point** theo góc nhìn quyền riêng tư.
2. Phân biệt **production object, version cũ, delete marker, noncurrent version, replica, snapshot, bản backup, CDN cache, file export và tệp tạm**.
3. Thiết kế **retention schedule dựa trên mục đích**, không nhầm chi phí storage hoặc thời hạn backup kỹ thuật với quyền được giữ dữ liệu.
4. Phân tích sự khác nhau giữa **xóa logic, xóa vật lý, hết hạn theo lifecycle, dọn phiên bản, xóa khóa mã hóa và xóa sau restore**.
5. Áp dụng **least privilege, tenant isolation, mã hóa, key management, signed URLs, chặn public bucket, bảo vệ metadata và audit tối thiểu**.
6. Xác định các ràng buộc khi dùng **object lock/immutable backup, legal hold, WORM, ransomware protection và quyền xóa dữ liệu**.
7. Hiểu **full/incremental/differential backup, snapshot, PITR, RPO, RTO, restore testing** và ý nghĩa đối với bản sao dữ liệu cá nhân.
8. Thiết kế quy trình quyền cá nhân có trạng thái trung thực, **không khẳng định xóa mọi nơi khi bản sao còn chờ**.
9. Xây cơ chế **deletion ledger/tombstone, restore gate và tái áp dụng xóa** để tránh dữ liệu bị khôi phục sai.
10. Viết **data contract/lifecycle policy**, giả mã thao tác xóa an toàn, ma trận kiểm thử và runbook vận hành.
11. Phân tích tình huống LearnHub B2C/B2B, file hỗ trợ nhạy cảm, khóa học cá nhân và bản backup bị nhiễm mã độc.
12. Đánh giá vòng đời của dữ liệu ở vendor, vùng khác, CDN và khi ngừng dịch vụ theo nguyên tắc **Privacy by Design**.

## 2. Object storage lưu gì, khác database ở đâu?

**Object storage** lưu dữ liệu dưới dạng **object**: thường gồm phần nội dung (**payload/bytes**), một **key** nhận diện trong namespace/bucket và metadata hoặc thuộc tính đi kèm. Nó phù hợp với ảnh, tài liệu, video, chứng chỉ, tệp xuất, log hoặc dữ liệu lớn.

**Database ứng dụng** thường quản lý trạng thái và quan hệ: tệp thuộc học viên nào, mục đích lưu, cấp quyền, ngày hết hạn, ticket nào liên quan. Object storage giữ bytes; hai hệ thống **không tự bảo đảm đồng nhất** nếu không thiết kế quy trình.

| Thành phần | Ví dụ LearnHub | Rủi ro dữ liệu cá nhân |
|---|---|---|
| **Bucket/container** | `learner-attachments-prod`. | Chính sách bucket quá rộng có thể làm lộ nhiều đối tượng. |
| **Object key** | `tenants/A/tickets/T18/file-001.pdf`. | Key có thể tiết lộ tenant, ticket hoặc định danh; đôi khi xuất hiện trong URL/log. |
| **Object body** | Ảnh, bài làm, tài liệu xác minh. | Có thể chứa dữ liệu nhạy cảm, dữ liệu người thứ ba, metadata nhúng. |
| **Object metadata** | Content type, checksum, uploader ref, purpose tag. | Có thể là dữ liệu cá nhân; không đặt secrets/PII trong metadata không cần. |
| **Object version** | Bản cũ của tệp sau khi ghi đè. | Xóa bản mới không nhất thiết xóa bản cũ. |
| **Storage class/tier** | Tầng truy cập thường xuyên hoặc lưu trữ lạnh. | Chuyển tier **không** đồng nghĩa hết quyền giữ; restore có độ trễ/công việc riêng. |
| **Lifecycle rule** | Chuyển sang cold, xóa sau điều kiện. | Áp sai rule có thể giữ dư hoặc xóa mất dữ liệu cần giữ hợp lệ. |
| **Access policy/IAM** | Service chỉ được đọc object của tenant đã xác minh. | Role global làm lộ chéo B2B/B2C. |
| **Application metadata** | `object_id`, `owner_ref`, `purpose_ref`, `delete_state`. | Nếu mất bảng này có thể phát sinh **orphaned objects** không ai quản. |

**Không tự coi tên key, tags hoặc metadata là “không chứa dữ liệu cá nhân”**. Ví dụ `email=...`, tên học viên, mã hồ sơ hay đường dẫn bài thi có thể là thông tin nhận diện hoặc tiết lộ hoạt động học.

## 3. Object storage không tự tạo một lịch lưu hợp lệ

Object store có thể lưu đối tượng **vô thời hạn** cho tới khi có lệnh xóa hoặc lifecycle chính xác; đặc tính “bền vững” của nền tảng không phải căn cứ để giữ dữ liệu vô hạn.

Một **retention schedule** cần trả lời: *Đối tượng nào, được giữ vì mục đích nào, ai quyết định thời hạn/tiêu chí hết hạn, trường hợp ngoại lệ hợp lệ nào và cần xử lý thế nào khi hết nhu cầu?*

| Phân loại đối tượng | Mục đích minh họa | Tiêu chí lưu hợp lý cần xác định | Không được mặc định |
|---|---|---|---|
| Ảnh đại diện. | Hiển thị tài khoản. | Khi tài khoản/ảnh còn cần cho tính năng, ngoại lệ cụ thể. | Giữ mọi phiên bản ảnh vĩnh viễn. |
| Tệp đính kèm ticket. | Giải quyết yêu cầu hỗ trợ. | Sau giải quyết và theo lịch/điều kiện được phê duyệt. | Giữ giống chứng từ kế toán. |
| Chứng chỉ đã cấp. | Chứng minh hoàn thành theo dịch vụ. | Theo nhu cầu, hợp đồng/quy định và quyền liên quan. | Cùng hạn với file tạm upload. |
| File export CSV. | Gửi kết quả được phép cho người nhận. | Hạn sử dụng/kênh/bản sao sau xuất được quản trị. | Dùng thời hạn của database nguồn. |
| Upload chưa hoàn tất. | Chuyển file trong phiên. | Thời gian ngắn theo vận hành, dọn tài nguyên. | Lưu như tài liệu hoàn chỉnh. |
| Log truy cập object. | Bảo mật, điều tra. | Theo mục đích an toàn và điều kiện pháp luật. | Log lâu hơn object mà không xét lý do. |
| Backup phục hồi. | Khôi phục sau lỗi/sự cố. | Theo chiến lược phục hồi và ràng buộc quyền/luật. | Backup là bản sao lưu trữ dài hạn mặc định. |

**Một bảng “retention: 365 days” không đủ** nếu chưa có căn cứ/tiêu chí theo từng nhóm dữ liệu, sự kiện bắt đầu đếm, nơi đặt bản sao và ngoại lệ.

## 4. Ba khái niệm dễ nhầm: retention, recovery và archival

| Khái niệm | Câu hỏi | Mục tiêu | Rủi ro nhầm lẫn |
|---|---|---|---|
| **Retention** | Được phép/cần giữ dữ liệu vì lý do gì, đến khi nào? | Giới hạn thời gian giữ theo mục đích và nghĩa vụ. | Dùng “backup có thể giữ” để biện minh giữ vô hạn. |
| **Recovery/backup** | Nếu hệ thống hỏng, làm sao khôi phục một trạng thái đáng tin? | Tính sẵn sàng và toàn vẹn. | Phục hồi bản cũ rồi **tái phát hành dữ liệu đã xóa**. |
| **Archival** | Có cần lưu dài hạn cho một mục đích, quyền và chính sách cụ thể? | Lưu ít truy cập theo điều kiện hợp lệ. | Chuyển sang cold storage và gọi đó là “đã xóa”. |

**Cold tier** chỉ thay đổi đặc tính truy cập/chi phí; **backup** phục vụ phục hồi; **archive** là chính sách lưu cho mục đích phù hợp. Chúng có thể dùng chung công nghệ object storage, nhưng **không có cùng quyền truy cập, lưu giữ và xóa**.

## 5. Phân biệt dữ liệu hoạt động với mọi bản sao

Một đối tượng cá nhân có thể hiện diện nhiều lần mà người học chỉ thấy một tệp trên giao diện.

~~~mermaid
flowchart LR
    USER["Người học tải tệp lên"] --> APP["LearnHub API / Upload Service"]
    APP --> META["Metadata DB: owner, purpose, retention"]
    APP --> OBJ["Active Object Storage"]
    OBJ --> VER["Object Versions / Noncurrent"]
    OBJ --> REP["Cross-region Replicas"]
    OBJ --> BAK["Backup / Snapshot / Restore Points"]
    OBJ --> CDN["CDN / Edge Cache"]
    OBJ --> EVENT["Events / Thumbnails / Derivatives"]
    APP --> TEMP["Multipart / Temporary Uploads"]
    OBJ --> EX["CSV / Export / Shared Copy"]
    META --> RULE["Retention + Rights Workflow"]
    RULE --> OBJ
    RULE --> VER
    RULE --> REP
    RULE --> BAK
    RULE --> CDN
    RULE --> EVENT
    RULE --> TEMP
    RULE --> EX
~~~

### Những nơi thường bị quên

- **Versions:** khi bật versioning, đối tượng cũ có thể tồn tại riêng.
- **Replicas:** dữ liệu nhân bản để tăng sẵn sàng, có quy tắc và độ trễ riêng.
- **Backups:** có thể chứa trạng thái ở thời điểm trước khi xóa.
- **Derivatives:** thumbnail, OCR text, transcript, embeddings, nội dung tối ưu hóa.
- **CDN:** cache có TTL/invalidation khác nguồn; signed URL có thể tiếp tục được giữ nơi người nhận.
- **Multipart uploads:** phần upload chưa ghép có thể còn khi tiến trình bị lỗi.
- **Temporary files:** file scan malware, preview conversion, worker scratch space.
- **Exports/shares:** bản copy ở thiết bị, BI, vendor hoặc báo cáo đã phát hành.
- **Logs:** object key, URL, headers, email trong metadata, errors hoặc audit trails.
- **Restore staging:** bản tạm tạo ra khi kiểm thử hoặc phục hồi hệ thống.

**Một sơ đồ lưu trữ có vẽ bucket chính nhưng bỏ các đường này chưa phải bản đồ vòng đời dữ liệu cá nhân đầy đủ.**

## 6. Thiết kế object key và metadata theo privacy

Một key có thể xuất hiện trong URL, log, sự kiện và công cụ giám sát. Không nên để tên tệp chứa email, số điện thoại hoặc mô tả nhạy cảm làm thành **định danh rộng rãi**.

### So sánh

~~~text
Không nên:
learners/nguyen.van.a@example.org/health-issue-upload.pdf
b2b/CompanyA/employee-personal-course-history.json

Nên cân nhắc:
tenant-scope/TENANT-REF-27/obj/OBJ-68F2/vers/opaque-ref
attachments/cases/CASE-REF-310/objects/OBJ-0124
~~~

Các mã ở ví dụ sau **không tự biến dữ liệu thành anonymous**. Chúng vẫn có thể liên kết với chủ thể trong bảng metadata; điều quan trọng là **giới hạn sự tiết lộ trực tiếp, phân quyền và khả năng đoán**. Nên xem tính chất key, độ entropy và quản trị mapping.

### Metadata tối thiểu hữu ích

| Trường | Công dụng | Rủi ro nếu thiếu hoặc đặt sai |
|---|---|---|
| `object_ref` | Định danh nội bộ bền vững. | Khó đối soát backup và phiên bản. |
| `tenant_ref` | Cách ly B2B/B2C. | Cross-tenant access và disclosure. |
| `subject_ref` hoặc quan hệ bảo vệ | Xác định dữ liệu thuộc ai khi cần quyền. | Không tìm đủ object khi DSAR. |
| `purpose_ref` | Nối với hoạt động xử lý được đánh giá. | Không biết khi nào hết mục đích. |
| `classification` | Xác định mức kiểm soát. | File nhạy cảm dùng cùng quyền link với tài liệu công khai. |
| `created_at` / `retention_start` | Tính lịch theo sự kiện thích hợp. | Xóa quá sớm hoặc giữ quá lâu. |
| `retention_policy_ref` | Phiên bản chính sách áp dụng. | Không giải thích tại sao file còn tồn tại. |
| `state` | Active, pending deletion, restricted, hold, deleted. | UI nói đã xóa nhưng object còn hiển thị. |
| `version/replica refs` | Liên kết bản sao liên quan. | Xóa sai phiên bản hoặc bỏ sót bản phụ. |
| `owner/system_of_record` | Người chịu trách nhiệm và nguồn sự thật. | Orphaned object không có Owner. |

**Metadata/tags trong object store không nên được coi là nguồn sự thật duy nhất cho căn cứ pháp luật hoặc legal hold.** Cần mô hình thẩm quyền và đối soát với policy/data catalog; tags cũng có thể bị sửa nhầm, không được đồng bộ sang replicas hoặc không phù hợp cho mọi yêu cầu truy vấn.

## 7. Upload không hoàn tất và file tạm là dữ liệu đang được xử lý

Người dùng tải tài liệu lên qua multipart upload hoặc chunked upload. Khi trình duyệt bị đóng, các phần upload có thể còn ở backend; service antivirus/OCR/thumbnail có thể tạo file tạm, log hoặc bản dẫn xuất.

### Các kiểm soát cần nghĩ đến

1. **Temp bucket/container** riêng nếu phù hợp, có Owner và policy chặt.
2. Giới hạn thời gian tồn tại của các phần upload **chưa hoàn tất** bằng lifecycle phù hợp.
3. Không cho public link chỉ vì tệp đang ở “temporary”.
4. Scan nội dung tệp trước khi cho chức năng khác sử dụng khi phù hợp, tránh dùng dữ liệu thật làm ví dụ debug.
5. Có cách **xử lý file lỗi/không được gán owner**, không biến thất bại thành lưu vĩnh viễn.
6. Không ghi raw file hoặc URL chứa token trong log workers.
7. Kiểm tra thumbnail/OCR/transcript có **cùng scope và thời hạn** hoặc chính sách rõ với tệp nguồn.
8. Khi upload bị hủy hoặc chủ thể yêu cầu xóa hợp lệ, kiểm tra các bản tạm theo lifecycle.

**Tệp tạm có thể chứa dữ liệu cá nhân nhạy cảm y hệt tệp hoàn chỉnh.** “Chưa commit vào DB” không có nghĩa file chưa được thu hoặc xử lý.

## 8. Versioning: xóa object hiện tại có thể không xóa version cũ

Versioning giúp phục hồi tệp bị ghi đè/xóa nhầm. Nhưng trong nhiều hệ thống object storage, khi versioning hoạt động, một lệnh xóa **không chỉ định version** có thể tạo **delete marker** hoặc trạng thái tương đương; các **noncurrent versions** vẫn tồn tại cho tới khi được xử lý theo chính sách.

### Ví dụ minh họa

| Thời điểm | Sự kiện | Trạng thái |
|---|---|---|
| T1 | Upload ảnh `V1`. | Phiên bản V1 tồn tại. |
| T2 | Người học thay ảnh `V2`. | V2 hiện hành; V1 còn nếu versioning bật. |
| T3 | Ứng dụng gọi delete không xác định version. | Có thể thêm delete marker; V1/V2 vẫn còn trong hệ thống versioning. |
| T4 | UI không còn trả ảnh. | Không chứng minh V1/V2 đã bị xóa vật lý. |
| T5 | Operator bỏ marker hoặc restore V1. | Ảnh cũ có thể tái xuất hiện nếu không có policy/ngăn tái hiển thị. |

### Kiểm tra bắt buộc

- Dịch vụ có versioning không? **Dạng hỗ trợ và hành vi xóa của provider cụ thể** là gì?
- Khi xóa, **version IDs** có được tìm và xử lý theo chính sách?
- **Lifecycle noncurrent versions** có thời hạn/điều kiện được phê duyệt?
- Replication có sao cả version hoặc delete marker không? Có độ trễ/ngoại lệ nào?
- **Object lock/WORM/legal hold** có chặn xóa một số version không?
- Restore có tự đưa object đã bị hạn chế/xóa quay lại giao diện không?

**Không đưa ví dụ delete marker thành quy tắc cho mọi object store.** Từng nền tảng có khác biệt về versioning và API; cần xác minh bằng tài liệu/cấu hình/test của hệ thống đang dùng.

## 9. Lifecycle rules: engine kỹ thuật khác retention policy có thẩm quyền

Lifecycle rule có thể **chuyển tầng, hết hạn đối tượng, xóa phiên bản không còn hiện hành hoặc dọn multipart uploads**. Đây là **công cụ thực thi**, không tự quyết định bao lâu là hợp lệ.

### Luồng chính sách

~~~mermaid
flowchart TD
    A["Processing purpose + legal/contractual obligations"] --> B["Retention schedule được Data Owner/Privacy review"]
    B --> C["Mapping loại object, event bắt đầu, scope, exceptions"]
    C --> D["Cấu hình lifecycle + deletion workflow + backup policy"]
    D --> E["Test: active/version/replica/temp/export/restore"]
    E --> F{"Kết quả đúng policy?"}
    F -->|"Không"| G["Fix mapping/config, xử lý bản còn sót"]
    F -->|"Có"| H["Theo dõi expiry, error queue, rights, retention evidence"]
    H --> I["Review khi mục đích, luật, vendor, schema thay đổi"]
    I --> B
~~~

### Phân biệt rule và quyết định

| Chính sách/hành vi | Ai quyết định? | Điểm kiểm chứng |
|---|---|---|
| Dữ liệu dùng cho mục đích nào. | Business/Data Owner với đánh giá Privacy/Legal khi cần. | Purpose record. |
| Ngày hoặc sự kiện bắt đầu tính thời hạn. | Retention schedule theo loại dữ liệu và luật. | Event metadata chính xác. |
| Dữ liệu nào có legal hold hợp lệ. | Người/đơn vị được ủy quyền theo quy trình. | Hold record và scope. |
| Lifecycle chuyển/xóa ở object store. | Engineering/Ops triển khai từ policy đã duyệt. | Config, dry-run và runtime evidence. |
| Backup giữ phục hồi bao lâu. | BCP/Operations phối hợp Data/Privacy và nghĩa vụ. | Restore strategy và backup retention. |
| Khi nào báo yêu cầu xóa hoàn thành. | Workflow quyền dựa trên bằng chứng các thành phần. | Case state và thông tin phản hồi chính xác. |

**Sai lệch có thể hai chiều:** lifecycle xóa sớm bản cần giữ hợp lệ, hoặc version/replica giữ lâu hơn lịch. Cần cả **positive test và negative test**.

## 10. Storage class: hot, cool, archive không thay đổi ý nghĩa pháp lý

Object storage có thể hỗ trợ các lớp với **tốc độ truy cập, giá, thời gian khôi phục và cơ chế tính phí** khác nhau. Nâng hoặc hạ tầng lưu **không tự kéo dài thời hạn hợp lệ**.

### Những điểm cần cân nhắc

- Archive có thể cần **thời gian restore**; việc thực hiện quyền truy cập/sửa/xóa hoặc điều tra incident cần thiết kế phù hợp.
- Một lệnh chuyển sang cold tier **không xóa object**, không tự hủy mọi version hoặc bản sao.
- Có thể có **điều kiện phí hoặc thời gian lưu tối thiểu theo dịch vụ**; đó là yếu tố chi phí/vận hành, không phải căn cứ pháp lý giữ dữ liệu cá nhân.
- Đổi tier có thể tạo **staging objects** khi phục hồi; cần có quy tắc xóa staging và giới hạn quyền.
- Đặt bucket archive riêng cũng cần IAM, encryption, logging và retention.
- Đối tượng được chọn lưu theo legal hold cần **tách quyết định hold với chính sách backup**, tránh mở rộng vô hạn.

### Ví dụ

Đội kỹ thuật chuyển tệp ticket đã đóng sang archive vì “rẻ”. Nếu thời gian lưu theo mục đích hỗ trợ đã hết và không có ngoại lệ hợp lệ, **giá rẻ không biện minh giữ tệp mãi mãi**.

## 11. Replication, multi-region và nơi dữ liệu thực sự tồn tại

Replication giúp sẵn sàng khi vùng bị sự cố, nhưng tăng số bản sao phải quản lý. Một số hệ thống có **cross-region replication**, có thể liên quan nhiều vùng/quốc gia.

| Câu hỏi | Lý do |
|---|---|
| Replica ở **region/country nào**, ai vận hành? | Đánh giá data flow, recipient và transfer khi luật liên quan. |
| Có copy cả **metadata, tags, version hoặc delete marker** không? | Quyết định xóa phải được thể hiện đúng trên replicas. |
| Replication là **đồng bộ hay bất đồng bộ**? | Có độ trễ và khoảng thời gian khác biệt trạng thái. |
| Khi source xóa version, replica xử lý ra sao? | Không giả định source delete tự xóa toàn bộ replica. |
| Có **failover/read-from-replica** không? | UI có thể vô tình trả dữ liệu cũ từ vùng dự phòng. |
| Khóa mã hóa và KMS có giống quyền giữa vùng không? | Xem ai có quyền giải mã. |
| Có **replication loops hoặc fan-out** thêm nhiều bản copy? | Tăng phạm vi xóa/retention và incident. |
| Quyền chủ thể được thực hiện theo đường nào? | Không để vùng dự phòng ngoài workflow xóa/sửa. |

**Lưu chính trong một quốc gia không chứng minh tất cả bản backup, log, CDN và quyền hỗ trợ đều ở đó.** Phân tích cross-border phải dựa trên thực tế và luật phù hợp, không chỉ chọn region chính của bucket.

## 12. Tính bất biến, object lock và WORM: lợi ích và xung đột

**Immutability/object lock/WORM (write once, read many)** là cơ chế khiến một số object hoặc version **khó/không thể sửa/xóa trong một khoảng thời gian hoặc dưới những điều kiện xác định**. Chúng có giá trị chống ransomware, giả mạo chứng cứ và xóa phá hoại.

Tuy nhiên, nếu dùng sai cho dữ liệu cá nhân, immutable retention có thể **ngăn thực hiện xóa hợp lệ** hoặc khiến bản sao tồn tại lâu hơn cần thiết.

### Bốn điều phải tách

1. **Retention period:** thời hạn bất biến áp dụng cho object/version theo tính năng cụ thể.
2. **Legal hold:** tình trạng giữ vì nghĩa vụ/vụ việc hợp lệ, với thẩm quyền và điều kiện chấm dứt.
3. **Backup retention:** lịch giữ bản khôi phục cho BCP/DR, không đồng nghĩa legal hold.
4. **Privacy retention:** mục đích và thời hạn được phép giữ dữ liệu cá nhân trong toàn bộ vòng đời.

Không gộp bốn khái niệm thành một field `keep_forever=true`.

### Trước khi bật immutability

| Cần xác định | Câu hỏi |
|---|---|
| **Tính cần thiết** | Object nào thực sự cần WORM vì chứng cứ/khôi phục, thay vì toàn bucket? |
| **Phạm vi** | Từng version, prefix, dataset, backup set hay mọi đối tượng? |
| **Thời hạn/điều kiện** | Ai quyết, lúc nào bắt đầu và có khả năng hết hạn phù hợp? |
| **Thẩm quyền thay đổi** | Ai có thể đặt/gỡ hold hoặc thay policy theo sản phẩm/luật? |
| **Khả năng xóa** | Khi có yêu cầu xóa hợp lệ, có đường đáp ứng hoặc hạn chế hợp pháp không? |
| **Giám sát** | Có phát hiện hold bất thường, quá hạn, orphan và sai scope? |
| **Restore** | Bản immutability cũ có làm tái hiện thông tin đáng lẽ phải hạn chế không? |
| **Hợp đồng/vùng** | Vendor, location, bản sao và nghĩa vụ liên quan đã được đánh giá? |

**Không tự nói “quyền xóa cho phép phá mọi legal hold”** hoặc “cứ WORM thì được miễn xóa”. Cần phân tích ngoại lệ, mục đích, luật và phương án hạn chế truy cập/sử dụng thích hợp.

## 13. Legal hold và nhu cầu giữ chứng cứ: quản lý theo case

Một hold hợp lệ có thể yêu cầu giữ dữ liệu liên quan tới tranh chấp, điều tra hoặc nghĩa vụ pháp lý. Để không biến hold thành lý do giữ toàn bộ tệp vô hạn, cần hồ sơ:

- **Hold reference** và căn cứ/đơn vị có thẩm quyền.
- **Object/subject/dataset scope** thật sự cần, không mặc định mọi bucket.
- **Reason và ngày bắt đầu**, người quyết định và người review.
- **Giới hạn sử dụng:** dữ liệu được giữ để làm gì; ai được quyền xem.
- **Cơ chế kiểm tra còn hiệu lực** và điều kiện gỡ hold.
- **Tác động tới rights requests** và cách giải thích phù hợp theo luật.
- **Các phiên bản/replicas/backup** liên quan đến hold.
- **Bằng chứng quyết định** nhưng không sao chép raw PII sang hồ sơ quản trị không cần.

### Tình huống minh họa

Ticket hỗ trợ đã đóng; bình thường tệp đính kèm sẽ hết retention theo lịch. Một vụ việc hợp lệ khiến **một tệp** cần được giữ thêm trong phạm vi đã xác định. **Không gắn hold cho toàn bộ bucket Support** chỉ vì dễ thao tác. Khi hold hết hiệu lực, workflow cần xem lại các tệp đã quá lịch và xử lý theo chính sách.

## 14. Xóa logic, xóa vật lý và xóa có kiểm chứng

Không nên dùng một từ “deleted” cho mọi trạng thái. Một mô hình giúp người dùng/vận hành hiểu **điều gì đã được làm**.

| Loại/trạng thái | Ý nghĩa | Có thể còn ở đâu? |
|---|---|---|
| **Removed from UI** | Không còn hiển thị trong ứng dụng. | Object và phiên bản có thể còn. |
| **Access revoked / restricted** | Không cho actor thường xem hoặc xử lý tiếp. | Nội dung có thể tồn tại trong kho hoặc backup. |
| **Logical delete/tombstone** | Hệ thống đánh dấu không phục vụ trở lại. | Bytes có thể còn trong version/replica/backup. |
| **Current object removed** | Object đang hoạt động được xóa hoặc không còn truy cập qua key hiện hành. | Noncurrent versions, replicas, caches. |
| **Version cleanup** | Xử lý phiên bản cũ theo policy. | Backup và bản sao ngoài kho có thể còn. |
| **Replica/cache invalidation** | Dừng cung cấp bản sao đã đồng bộ/cache. | Backup hoặc file đã chia sẻ còn. |
| **Backup expiration/purge** | Bản khôi phục hết hạn/được xử lý theo kế hoạch. | Bản copy khác cần đối soát. |
| **Cryptographic erasure** | Hủy vật liệu khóa khiến dữ liệu đã mã hóa không còn giải mã được trong điều kiện thiết kế. | Metadata/khóa sao lưu/những bản rõ hoặc bản copy dùng khóa khác có thể còn. |
| **Deletion verified within defined scope** | Có chứng cứ các tầng được đánh giá đã đạt trạng thái mục tiêu. | Phải ghi rõ scope/ngoại lệ, không khẳng định vô hạn. |

**Lệnh HTTP 204 hoặc một trạng thái `DELETED` là bằng chứng một thao tác ứng dụng**, không tự chứng minh mọi phiên bản, replica, backup và bản copy bên nhận đã bị xóa.

## 15. Cơ chế xóa cần có trạng thái và bằng chứng riêng

Một workflow xóa có thể trải qua: yêu cầu → xác minh/quyết định → hạn chế dùng → xóa active → xử lý version/replica/derivatives → kiểm tra backup semantics → hoàn tất trong phạm vi hoặc chờ ngoại lệ.

~~~mermaid
flowchart TD
    A["Yêu cầu xóa hoặc retention expiry"] --> B["Xác định subject, object, purpose, data categories"]
    B --> C{"Có quyền/điều kiện xóa và nghĩa vụ giữ hợp lệ?"}
    C -->|"Cần review"| D["Privacy/Legal/Data Owner xác định scope, hold, exceptions"]
    C -->|"Đã xác định"| E["Tạo deletion case, ledger entry, deny normal access"]
    D --> E
    E --> F["Xóa active + phiên bản đủ điều kiện"]
    F --> G["Xử lý replicas, derivatives, cache, temp, export khi thuộc phạm vi"]
    G --> H["Đánh giá backup retention / hold / restore protection"]
    H --> I["Verify và đối soát kết quả downstream"]
    I --> J{"Đạt trạng thái và nghĩa vụ?"}
    J -->|"Chưa"| K["PENDING / PARTIAL / EXCEPTION có giải thích và Owner"]
    J -->|"Có"| L["COMPLETED trong scope đã xác minh"]
    K --> I
~~~

### Lời hứa phản hồi phải chính xác

Thay vì “đã xóa vĩnh viễn khỏi mọi máy chủ” khi backup còn giữ theo kế hoạch, hãy giải thích **phần đã xóa/hạn chế, bản sao còn được giữ theo điều kiện nào, cách ngăn phục hồi vào hệ thống hoạt động và lịch/trạng thái xử lý khi có thể** theo quy định và kênh phù hợp. Không tiết lộ chi tiết hạ tầng nhạy cảm không cần, nhưng cũng không **nói sai trạng thái**.

## 16. Backup là gì và khác bản sao replication thế nào?

**Backup** là bản dữ liệu được chuẩn bị để **khôi phục trạng thái đã biết** khi có lỗi, mất mát, hỏng dữ liệu, sự cố ransomware hoặc thao tác nhầm. **Replication** thường sao chép thay đổi để tăng sẵn sàng; nó cũng có thể **sao chép nhầm thao tác xóa hoặc nội dung bị mã độc làm hỏng**.

| Cơ chế | Mục tiêu chính | Có giúp khôi phục bản trước không? | Rủi ro quyền riêng tư |
|---|---|---|---|
| **Replication** | Đảm bảo dữ liệu sẵn ở nơi khác và giảm downtime. | Tùy cơ chế/versioning; không mặc định. | Tăng số nơi lưu; lỗi/xóa có thể lan hoặc trạng thái stale. |
| **Object versioning** | Giữ nhiều phiên bản cùng key. | Có thể, nếu version chưa hết hạn/bị khóa. | Noncurrent versions giữ PII ngoài lịch. |
| **Snapshot** | Ghi nhận một trạng thái tại mốc thời gian. | Có, theo scope snapshot và công cụ restore. | Snapshot chứa object đã xóa sau mốc đó. |
| **Full backup** | Bản copy đầy đủ của phạm vi xác định. | Có nếu dữ liệu và metadata cần thiết đầy đủ. | Sao chép nhiều PII, chi phí quyền và lưu giữ cao. |
| **Incremental backup** | Ghi thay đổi từ mốc backup liên quan. | Có nếu đủ chuỗi phụ thuộc. | Xóa một mắt xích có thể ảnh hưởng restore. |
| **Differential backup** | Ghi thay đổi từ lần full backup tham chiếu. | Có với full + bản differential thích hợp. | Retention phải xét tập phục hồi chứ không chỉ một file. |
| **Point-in-time recovery (PITR)** | Khôi phục gần một thời điểm bằng snapshot/log/change stream. | Có trong cửa sổ đã cấu hình. | Có thể phục hồi cả dữ liệu đã xóa sau mốc. |
| **Archive** | Lưu phục vụ mục đích dài hạn đã xác định. | Tùy định dạng và chính sách. | Không phải backup mặc định; có retention riêng. |

**Một bản backup vẫn là dữ liệu cá nhân khi chứa dữ liệu có thể liên kết với người**. Nó phải được quản lý về quyền, mục đích, thời hạn, người nhận và sự cố dù không được mở hàng ngày.

## 17. Backup full, incremental và differential: hiểu phụ thuộc khôi phục

### Full backup

Chụp lại toàn bộ tập dữ liệu được chọn tại thời điểm T. Ưu điểm: đường khôi phục trực quan. Nhược điểm: dung lượng, thời gian tạo và bề mặt dữ liệu bị nhân bản.

### Incremental backup

Chỉ lưu phần thay đổi kể từ lần backup thích hợp gần nhất. Phục hồi có thể cần **full backup nền + nhiều bản incremental**. Nếu xóa nhầm bản incremental thuộc chuỗi, restore có thể không hoàn chỉnh.

### Differential backup

Lưu phần thay đổi kể từ full backup gần nhất. Khôi phục thường cần full nền + differential được chọn; cách tính cụ thể tùy hệ thống.

### Ví dụ thời gian mang tính giả định

~~~text
T0: Full backup F0 — chứa object A version V1
T1: Incremental I1 — A được cập nhật lên V2
T2: Incremental I2 — B được tạo
T3: Người học yêu cầu xóa A và hệ thống xử lý tại active store
T4: Incremental I3 — ghi thay đổi/xóa A tùy cơ chế backup
T5: Sự cố production; operator chọn restore đến T2
    => A có thể xuất hiện trở lại vì T2 đứng trước yêu cầu xóa
~~~

**Không tự kết luận backup nào ghi “sự kiện xóa” theo cách giống nhau.** Một hệ thống restore object versions có thể khác database PITR/logical backup. Cần test cách công cụ **thực sự áp dụng tombstone, delete marker và snapshots**.

### Chính sách giữ cần xét chuỗi

Retention của từng file backup phải bảo đảm **chuỗi restore hợp lệ**, không khiến bản đã hết hạn theo policy còn bị giữ vô hạn vì phụ thuộc kỹ thuật. Khi không thể vừa duy trì yêu cầu khôi phục vừa giới hạn thời hạn hợp lệ, cần **đổi chiến lược backup hoặc chia tập dữ liệu**, không dùng khó khăn kỹ thuật làm lý do giữ vô hạn.

## 18. RPO và RTO: mục tiêu phục hồi không phải thời hạn lưu

- **Recovery Point Objective (RPO):** mức mất dữ liệu theo thời gian mà tổ chức chấp nhận đối với chức năng/dịch vụ khi sự cố xảy ra.
- **Recovery Time Objective (RTO):** thời gian mục tiêu để khôi phục dịch vụ ở mức yêu cầu sau sự cố.
- **Retention period:** thời gian/tiêu chí tổ chức được giữ loại dữ liệu cho mục đích và nghĩa vụ liên quan.

Ba đại lượng **phục vụ những câu hỏi khác nhau**. Có RPO ngắn không đồng nghĩa cần giữ tất cả bản backup dài hạn.

| Nhu cầu | Quyết định kỹ thuật | Kiểm soát riêng tư phải phối hợp |
|---|---|---|
| Khôi phục trạng thái người học mới nhất. | Snapshot/PITR hoặc replication theo mục tiêu. | Restore không tái hiển thị đối tượng đã xóa hợp lệ. |
| Bảo vệ ransomware. | Backup tách quyền/bất biến có phạm vi. | Không dùng immutability vượt retention cần thiết. |
| Phục hồi báo cáo B2B. | Backup schema, tenant mapping và bản tổng hợp. | Không gộp khóa B2C tự mua vào chương trình doanh nghiệp. |
| Khôi phục file đính kèm. | Full/incremental và object version mapping. | Có owner/purpose/version và quyền sau restore. |
| Khôi phục nhanh ứng dụng. | Failover/replicas, cấu hình được chuẩn bị. | Bản stale không tự mở lại hồ sơ bị hạn chế/xóa. |

### Ví dụ kiến trúc

Một hệ thống có thể đặt **mục tiêu khôi phục nhanh đối với tiến độ khóa học** nhưng lịch giữ **tệp upload nhạy cảm** lại ngắn hơn do không còn mục đích sau ticket. Vì vậy không nên đưa mọi loại dữ liệu vào một backup set với lịch giống nhau chỉ vì tiện backup.

## 19. Backup object content phải đi cùng metadata và quan hệ

Khôi phục object bytes **không đủ** nếu quyền/tenant, purpose, retention và trạng thái xóa nằm trong database khác được khôi phục ở thời điểm không tương thích.

### Các kiểu lệch mốc thời gian

| Metadata DB | Object store | Hậu quả |
|---|---|---|
| DB cho biết file đang ACTIVE, object chưa được restore. | Thiếu file hoặc phiên bản. | Ứng dụng báo có tệp nhưng tải thất bại. |
| DB ở thời điểm mới hơn, file đã DELETED. | Object bytes ở thời điểm cũ được phục hồi. | Có thể tái hiển thị nếu API truy trực tiếp key. |
| DB cũ chưa thấy yêu cầu xóa. | Object store cũ còn file. | Dữ liệu đã bị xóa hợp lệ sau mốc có thể sống lại. |
| DB restore trước khi đổi tenant/quan hệ. | Object còn phiên bản mới. | Có thể cung cấp tệp sai tenant/chương trình. |
| DB phục hồi nhưng ledger quyền/hold không được giữ độc lập. | Nhiều object được phục hồi. | Không biết phải chặn bản nào theo quyết định gần nhất. |

### Nguyên tắc vận hành

- Có **restore manifest** nêu mốc của metadata, object version, backup và change stream.
- Backup/restore cần đảm bảo **tham chiếu object và policy/quyền tương thích**.
- Quyết định xóa hoặc hạn chế đã được phê duyệt phải được bảo vệ để **không biến mất khi restore mốc cũ**.
- Test với dữ liệu đã xóa/sửa sau mốc backup, không chỉ với file đang ACTIVE.
- Tránh trả nội dung cho user trước khi **reconciliation và authorization** hoàn tất.

**Consistency không chỉ là data integrity**: một file có checksum đúng nhưng thuộc sai chủ thể hoặc được khôi phục trái trạng thái quyền riêng tư vẫn là lỗi nghiêm trọng.

## 20. “Backup resurrection”: dữ liệu đã xóa xuất hiện lại sau restore

Đây là một thất bại điển hình khi thiết kế lưu trữ hướng phục hồi mà không gắn lifecycle quyền riêng tư.

### Kịch bản LearnHub

1. Người học H tải file lên ngày 01 (ví dụ).
2. Ngày 05, hệ thống backup toàn bộ.
3. Ngày 08, yêu cầu xóa được xác minh và file active bị xóa/hạn chế.
4. Ngày 12, production gặp sự cố, đội vận hành restore bản ngày 05.
5. Metadata và object được trả về trạng thái cũ — file lại hiển thị trên hồ sơ H.

**Điểm gãy:** Restore có thể đã làm đúng yêu cầu **khôi phục bit dữ liệu theo mốc** nhưng sai yêu cầu **duy trì quyết định quyền/xóa phát sinh sau mốc**.

### Mô hình giải pháp theo tầng

- Ghi **deletion/restriction decision** ở một **ledger có tính bền vững độc lập thích hợp** so với backup được restore.
- Trong restore, **khóa truy cập thông thường** đến dữ liệu phục hồi cho tới khi đối soát.
- **Reapply** các quyết định xóa/hạn chế có hiệu lực sau restore point đối với object và metadata tương ứng.
- Đồng bộ cả **versioning, replicas, derivatives, CDN và export/recipient** khi trong phạm vi.
- Xác nhận **không có object đã xóa xuất hiện trên API/web/search** sau khôi phục.
- Thực hiện chứng cứ và phân công Owner cho các lỗi không thể tự giải quyết.

### Giới hạn cần nói rõ

Không phải mọi deletion ledger đều nên lưu **danh tính thô** hoặc tồn tại vĩnh viễn. Ledger có thể chứa mã tham chiếu/phiên bản chính sách, trạng thái và thời hạn phù hợp; **bản thân ledger là dữ liệu cần quản trị**. Mục tiêu là giữ thông tin cần để ngăn tái phục hồi sai **trong khoảng thời gian và bối cảnh phù hợp**, không tạo thêm một kho định danh không giới hạn.

## 21. Thiết kế deletion ledger và tombstone an toàn

**Tombstone** là dấu vết biểu thị đối tượng hoặc quan hệ **không còn được phục vụ** hoặc đã được quyết định xóa. Nó giúp xử lý các luồng bất đồng bộ, restore và consumer/downstream; không tự thay xóa vật lý.

### Ví dụ schema khái niệm

| Trường | Ý nghĩa | Kiểm soát |
|---|---|---|
| `deletion_case_ref` | Hồ sơ quyết định/giao dịch xóa. | Không dùng email/secret làm ID công khai. |
| `object_ref` | Đối tượng liên quan. | Mapping được bảo vệ. |
| `subject_ref` | Chủ thể khi cần truy vết quyền. | Giới hạn quyền và thời hạn ledger. |
| `effective_at` | Mốc quyết định có hiệu lực theo policy. | Không dùng đồng hồ client không tin cậy. |
| `decision_type` | Delete, restrict, correct, hold exception. | Không trộn quyết định trái ngược. |
| `basis_or_policy_ref` | Lý do/quy tắc áp dụng. | Chỉ reference đủ, tránh raw case text. |
| `scope` | Active/version/replica/derivatives/recipient. | Không nói hoàn tất khi mới xử lý một phần. |
| `ledger_revision` | Phân giải thứ tự/đối soát sau restore. | Chống replay và cập nhật không nhất quán. |
| `workflow_state` | Pending, in progress, complete, exception. | Có Owner xử lý lỗi và timeout. |
| `expires_or_review_at` | Điều kiện lưu ledger/hậu kiểm. | Ledger cũng phải có retention. |

### Một rule quan trọng

**Một sự kiện “đã xóa” không nên bị replay ngược bởi event cũ “file created”**. Consumer cần xác định trạng thái/phiên bản authoritative và xử lý thứ tự một cách an toàn. Với sự kiện bất đồng bộ, phải có **idempotency, retry, dead-letter handling và reconciliation**.

## 22. Restore gate: không mở dữ liệu trước khi đối soát quyền

Một quy trình phục hồi an toàn có thể gồm:

~~~mermaid
flowchart TD
    A["Incident / Restore request"] --> B["Xác định restore point và scope"]
    B --> C["Dựng môi trường cô lập, hạn chế user access"]
    C --> D["Khôi phục object bytes + metadata + ACL + versions"]
    D --> E["Tải policy và deletion/restriction ledger đủ tin cậy"]
    E --> F["Đối soát delete/correction/hold và tenant mapping sau restore point"]
    F --> G["Reapply xóa/hạn chế; xử lý version, replica, cache, derivative"]
    G --> H["Kiểm tra object integrity, authorization, no-resurrection tests"]
    H --> I{"Đạt cả recovery và privacy gates?"}
    I -->|"Không"| J["Không mở phục vụ; sửa/điều tra hoặc cô lập phạm vi lỗi"]
    I -->|"Có"| K["Mở dịch vụ theo phạm vi được phép"]
    K --> L["Theo dõi hậu restore, audit và xử lý downstream"]
~~~

### Tại sao phải cô lập tạm thời?

Nếu UI/API được mở trong vài phút trước khi áp lại deletion ledger, dữ liệu bị xóa hợp lệ có thể bị đọc/tải. **RPO/RTO quan trọng nhưng không nên bỏ qua privacy reconciliation**. Cần thiết kế từ trước để việc đối soát nhanh, đáng tin và nằm trong kế hoạch phục hồi, thay vì thêm thủ công sau sự cố.

### Mục tiêu kiểm thử

Một restore pass khi **dịch vụ hoạt động và các quyết định xử lý dữ liệu có hiệu lực vẫn được tôn trọng**. Không chỉ kiểm tra website trả 200 và tệp có checksum đúng.

## 23. Backup immutable và ransomware: bảo vệ cần thiết nhưng phải có hạn

Backup bất biến có thể chống kẻ tấn công sửa/xóa bản khôi phục. Vấn đề là **khi giữ theo cơ chế bất biến, không thể giả định luôn xóa riêng từng record ngay khi có yêu cầu**.

### Cân bằng thực tế

| Nhu cầu | Biện pháp gợi ý | Lưu ý riêng tư |
|---|---|---|
| Chống xóa phá hoại backup. | Immutability/WORM có scope và thời hạn được phê duyệt. | Không bật vô hạn hoặc toàn bộ kho PII mà thiếu căn cứ. |
| Giảm nguy cơ ransomware truy backup. | Tách quyền/identity, MFA, hạn chế delete/modify, audit. | Đảm bảo quyền phục hồi không mở rộng truy cập nội dung cho mọi admin. |
| Khôi phục từ bản sạch. | Có restore points và kiểm thử trên môi trường cô lập. | Xem chứa dữ liệu đã xóa, sai hoặc không còn mục đích. |
| Quyền xóa/hạn chế. | Xử lý active, hạn chế mọi truy cập thường nhật, kiểm soát expiry backup, restore ledger. | Không nói backup đã bị xóa tức thì nếu chưa thể/không được làm. |
| Chứng cứ bắt buộc. | Legal hold riêng theo case. | Không coi ransomware protection là lý do legal hold toàn bộ cá nhân. |

**Câu hỏi đúng không phải “có nên bật immutable backup không?” mà là “cho tập dữ liệu nào, trong phạm vi thời gian nào, với quyền và quá trình phục hồi ra sao?”**

## 24. Crypto-shredding và hủy khóa: giá trị và giới hạn

**Cryptographic erasure/crypto-shredding** dùng việc hủy hoặc làm không thể truy cập **vật liệu khóa cần để giải mã** như một biện pháp khiến bản ciphertext không còn khả năng sử dụng theo kiến trúc đã thiết kế.

### Khi có thể có giá trị

- Dữ liệu được mã hóa mạnh, đúng cấu hình, với **khóa tách đủ hẹp** theo dataset/object/tenant tùy thiết kế.
- Không có **bản rõ/khóa sao** còn khả dụng ở log, RAM dump, archive, vendor, backups hoặc nơi khác.
- Có thể chứng minh khóa, các bản sao khóa và đường giải mã đã được xử lý.
- Việc hủy khóa không phá dữ liệu khác **phải giữ hợp lệ** cùng dùng chung khóa.
- Có quy trình xem **nghĩa vụ pháp lý, hold và quyền cá nhân**.

### Những trường hợp dễ overclaim

| Kiến trúc | Hạn chế |
|---|---|
| Một khóa cho toàn bộ tenant và hàng nghìn object. | Hủy khóa để xóa một file làm mất cả dữ liệu còn phải giữ. |
| Vendor giữ bản backup khóa/KMS grant. | Hủy một key alias không chứng minh không còn khả năng giải mã. |
| Có bản export plaintext. | Hủy khóa của object store không xóa file đã tải. |
| Dữ liệu đã được OCR/thumbnails/AI embedding. | Hủy khóa nguồn không tự làm mất dữ liệu dẫn xuất. |
| Metadata object key có email. | Ciphertext không giải quyết metadata bị tiết lộ. |
| Dữ liệu phục vụ tìm kiếm/index ngoài vùng mã hóa. | Index có thể giữ thông tin cá nhân riêng. |

**Không tuyên bố crypto-shredding luôn tương đương xóa theo luật.** Tính hiệu lực phụ thuộc kiến trúc kỹ thuật, bằng chứng và tiêu chuẩn/pháp luật áp dụng.

## 25. Mã hóa, KMS và quyền giải mã trong object storage

**Encryption in transit** và **encryption at rest** là lớp kiểm soát quan trọng, nhưng bản chất privacy còn phụ thuộc **ai có thể giải mã và dùng bản rõ**.

### Các câu hỏi thiết kế

1. Dữ liệu có mã hóa từ client/source đến object store hoặc chỉ khi nằm ở disk?
2. Trên server có điểm nào **ghi tạm bản rõ** không?
3. Key được quản lý bởi nhà cung cấp, tổ chức hay kết hợp?
4. KMS policy có giới hạn role, resource, purpose, tenant và môi trường không?
5. Có tách quyền **admin storage**, **admin key** và **data reader** khi phù hợp?
6. Cross-region replication yêu cầu key/grant nào ở vùng nhận?
7. Backup restore có thể dùng khóa từ bản cũ không? Có lifecycle và rotation phù hợp?
8. Khi hết thời hạn, quy trình xóa object và khóa được phối hợp thế nào?
9. Có tránh ghi key, plaintext hoặc signed URL vào log/incident ticket không?
10. Vendor/người hỗ trợ từ xa có thể xem plaintext qua console hoặc export API không?

### BYOK/HYOK và nhãn sản phẩm

Các mô hình thường gọi **bring your own key (BYOK)** hoặc **hold your own key (HYOK)** có thể khác nhau về **khả năng vendor giải mã thực tế**. Không suy từ nhãn rằng vendor hoàn toàn không thể đọc dữ liệu; phải xem hoạt động giải mã và quyền triển khai.

## 26. IAM cho bucket, object, backup và restore

Có ít nhất bốn hành động cần phân quyền **riêng**: đọc object, ghi/xóa object, quản lý lifecycle/retention và **khôi phục backup**. Một service account chỉ cần ghi file không nên tự có quyền thay retention hoặc đọc tất cả phiên bản.

| Principal/role | Nhu cầu minh họa | Không tự cấp |
|---|---|---|
| **Upload Service** | Ghi object vào path được ủy quyền. | Liệt kê/read mọi người học, sửa legal hold. |
| **Content Delivery Service** | Đọc object đã xác minh quyền qua app. | Phát public URL vĩnh viễn hoặc đọc cross-tenant. |
| **Thumbnail Worker** | Đọc file được giao, ghi derivative có scope. | Truy cập mọi bucket production. |
| **Support Agent** | Xem attachment theo ticket đang được giao. | Đọc file của ticket khác hoặc xuất toàn bộ. |
| **B2B Program Admin** | Xem chứng chỉ/tiến độ chương trình được ủy quyền khi phù hợp. | Xem ảnh/tệp riêng tư B2C. |
| **Backup Operator** | Quản lý lịch backup/restore trong phạm vi được phân công. | Có quyền tự xóa immutable backup hoặc đọc mọi bản rõ không giới hạn. |
| **Security Responder** | Phục hồi/điều tra theo incident, JIT khi cần. | Quyền production thường trực và export cá nhân tùy ý. |
| **Retention Administrator** | Áp cấu hình policy/lifecycle đã phê duyệt. | Tự sửa căn cứ/phạm vi legal hold. |
| **Privacy Request Operator** | Điều phối xóa/truy xuất theo case. | `READ_ALL_OBJECTS` vĩnh viễn. |
| **Service Integrator/Vendor** | Phạm vi tích hợp cụ thể, theo hợp đồng. | Toàn bộ bucket, mọi vùng và bản backup. |

**Kiểm tra quyền ở backend đối với object ID/tenant/case**, không dựa vào prefix mà client tự gửi. Signed URL nên được cấp sau kiểm tra quyền, có phạm vi và thời hạn phù hợp, tránh dùng làm “token vĩnh viễn”.

## 27. Public buckets, ACL và URL ký sẵn

Một số hệ thống cho phép cấu hình object public hoặc tạo **pre-signed/signed URL** để bên nhận tải nội dung trong thời gian cho phép. Điều này hữu ích cho file công khai được phép, nhưng nguy hiểm với tệp cá nhân.

### Các nguy cơ

- Bucket policy vô tình public hoặc object ACL bỏ qua chính sách chung.
- Signed URL quá dài hạn, có thể bị **chuyển tiếp** ngoài người nhận dự kiến.
- URL hoặc token xuất hiện trong **access logs, analytics, referrer, screenshot, support chat**.
- CDN/cache vẫn giữ bản sau khi object đã hết hạn hoặc bị xóa.
- Người nhận tải file rồi tạo bản sao ngoài hệ thống; thu hồi URL không tự thu hồi file đã tải.
- Endpoint tạo signed URL không kiểm tra **tenant/object ownership**.
- Filename/key có PII và xuất hiện trong URL ngay cả khi bytes được kiểm soát.
- Link được tạo trước khi quyền chủ thể bị thu hồi, cơ chế cache còn chấp nhận link.

### Biện pháp

1. Mặc định không public các bucket/tệp cá nhân; có **guardrails và kiểm thử** đối với policy/ACL.
2. Tạo URL **ngắn hạn và theo nhiệm vụ**, không phải mã định danh vĩnh viễn.
3. Chỉ cấp sau khi server xác minh **actor, resource, action, tenant, trạng thái retention/deletion**.
4. Giới hạn method, object version và nội dung được phép khi hệ thống hỗ trợ.
5. Bảo vệ URL khỏi log và kênh không an toàn, không đưa vào third-party analytics.
6. Xử lý CDN invalidation/cache semantics và phản hồi cho người dùng đúng phạm vi.
7. Ghi audit cấp link/đối tượng/recipient scope ở mức cần, không lưu nguyên token.
8. Với dữ liệu rủi ro cao, cân nhắc **ủy quyền qua application gateway** hoặc cơ chế chỉ cho recipient phù hợp thay vì URL có thể chia sẻ tùy ý.

**Signed URL hợp lệ về chữ ký không chứng minh bên đang dùng là người nhận ban đầu**, trừ khi kiến trúc có cơ chế ràng buộc phù hợp.

## 28. Tách tenant B2B/B2C ở cả active và backup

Một học viên có thể vừa học chương trình doanh nghiệp A, vừa tự mua khóa cá nhân B2C. Cả hai có thể có tệp, chứng chỉ hoặc bản export ở object storage.

### Ranh giới cần kiểm tra

| Tình huống | Sai phạm dễ xảy ra | Kiểm soát cần có |
|---|---|---|
| B2B admin tạo báo cáo tệp chứng chỉ. | API quét cùng email và trả cả chứng chỉ tự mua. | Scope theo chương trình/tenant thực, không theo domain/email. |
| Backup một bucket dùng chung. | Restore dùng quyền B2B admin để tải object B2C. | Phân quyền object theo metadata đáng tin cả sau restore. |
| Cross-region replica. | Chính sách tenant ở vùng phụ lỏng hơn. | Policy/ACL/KMS/identity consistency tests. |
| Versioning. | Phiên bản trước khi đối tượng đổi quan hệ vẫn mở. | Reauthorize theo trạng thái hiện hành và policy version. |
| CDN/signed link. | Link cũ của công ty A tiếp tục tải sau khi học viên rời chương trình. | Giới hạn scope, TTL, invalidation và quyền quản lý bản sao. |
| Export CSV/PDF. | Báo cáo chứa field từ profile B2C. | Field allowlist và export permission riêng. |
| Backup metadata DB. | Khôi phục quan hệ membership cũ sau khi admin bị thu hồi. | Reapply revocation và tenant scope trước mở dịch vụ. |
| Vendor quản lý backup. | Vendor có credential đọc mọi tenant. | Least privilege, KMS, audit, hợp đồng và access review. |

**Cùng email không đồng nghĩa cùng chủ thể nhận báo cáo hoặc quyền truy cập mọi mục đích**. Thiết kế object key, IAM, policy và restore cần đồng bộ với **quyền nghiệp vụ thực tế**, không chỉ đường dẫn lưu.

## 29. Logging và observability: kho phụ chứa thông tin cá nhân

Truy cập object storage thường tạo access log, event, telemetry, exception, tracing hoặc inventory report. Những dữ liệu này có thể chứa:

- IP, user agent, device ID, account/actor reference.
- Object key có mã người học, tenant hoặc tên tài liệu.
- Signed URLs hoặc query parameters nếu cấu hình log sai.
- Bucket/path, version ID, request time, result, error code.
- Correlation ID có thể nối hành vi của một cá nhân qua nhiều hệ thống.
- Nội dung request/response hoặc file sample khi debug thô.
- Audit role, incident reference và thông tin người quản trị.

### Giảm dữ liệu trong log

| Trường hợp | Không nên mặc định | Cách kiểm soát |
|---|---|---|
| Ghi URL tải file. | Lưu nguyên token và tên file nhạy cảm. | Redact signed portion, dùng object ref được bảo vệ. |
| Ghi response lỗi upload. | Copy nguyên multipart body. | Chỉ error category/correlation ở mức cần. |
| Security investigation. | Xuất mọi access log cho nhóm lớn. | Giới hạn case, role và retention. |
| Retention audit. | Lưu object payload vào log chứng minh đã xóa. | Ghi trạng thái, policy version, object ref và evidence tối thiểu. |
| BI phân tích lưu trữ. | Nối log IP/email với hồ sơ học để đo năng suất. | Review mục đích và giới hạn recipient. |

**Log là một tập dữ liệu cần retention riêng**, không tự được giữ lâu hơn object chỉ vì tên là “security log”. Cũng không tự xóa mọi log nếu có nghĩa vụ điều tra hoặc giữ hợp lệ; cần phân loại.

## 30. CDN, thumbnail, OCR, index và dữ liệu dẫn xuất

Một object có thể sinh nhiều tệp/dataset:

- **Thumbnail** cho ảnh/video.
- **OCR text** trích từ ảnh/tài liệu.
- **Transcript** từ audio/video.
- **Search index** chứa từ khóa và định danh.
- **Embedding/vector representation** từ tài liệu hoặc hành vi.
- **Preview PDF** hoặc bản chuyển định dạng.
- **Cache CDN** ở điểm gần người dùng.
- **Derivative AI labels** hoặc chất lượng/chỉ số kỹ thuật gắn cá nhân.

### Lineage graph

~~~mermaid
flowchart TD
    SRC["Source object: attachment"] --> META["Metadata & rights mapping"]
    SRC --> TH["Thumbnail / Preview"]
    SRC --> OCR["OCR / Search index"]
    SRC --> AI["Embeddings / AI output"]
    SRC --> CDN["CDN cache"]
    SRC --> BAK["Backup and versions"]
    META --> DEL["Deletion/retention decision"]
    DEL --> SRC
    DEL --> TH
    DEL --> OCR
    DEL --> AI
    DEL --> CDN
    DEL --> BAK
~~~

Một yêu cầu xóa hợp lệ với source có thể kéo theo xử lý **các bản dẫn xuất gắn với dữ liệu đó** theo phạm vi luật và mục đích. Nhưng không tự tuyên bố **mọi tham số mô hình đã học sẽ bị xóa** chỉ vì xóa object; đây là câu hỏi kỹ thuật/pháp lý cần đánh giá riêng trong vòng đời AI.

### Kiểm soát quan trọng

- Gắn **source object/version reference** vào derivative.
- Có **owner, purpose, retention và access scope** cho derivative.
- Hạn chế việc một worker sao chép file sang bucket kiểm thử không kiểm soát.
- Khi source bị restricted/deleted, hệ thống **không phục vụ derivative trái trạng thái**.
- Kiểm tra cache TTL/invalidation và bản copy sau khi xóa.
- Không dùng full personal content làm **tập dữ liệu huấn luyện** chỉ vì file đang nằm trong object storage.

## 31. Retention contract: chính sách theo loại object, không theo tên bucket

Mỗi object cần được gắn với **mục đích xử lý và lịch lưu có thẩm quyền**. Công cụ lifecycle thực thi quy tắc, không tự quyết việc giữ là hợp pháp. Một hợp đồng chính sách cần trả lời **loại dữ liệu nào, điều kiện bắt đầu đếm, thao tác khi hết hạn, các bản sao và ngoại lệ**.

| Trường | Vai trò | Ví dụ minh họa |
|---|---|---|
| `data_category` | Phân biệt avatar, chứng chỉ, đính kèm Support, tệp tạm. | `support_attachment`. |
| `purpose_ref` | Nối việc giữ với mục đích đã xem xét. | `SUPPORT_CASE_RESOLUTION`. |
| `retention_start_event` | Mốc phù hợp tính lịch. | Ticket closed, enrollment ended, upload aborted. |
| `retention_policy_ref` | Lịch và điều kiện đã được phê duyệt. | `SUPPORT_ATTACHMENTS_V2`. |
| `authorized_exceptions` | Legal hold/obligation và người có thẩm quyền. | Case-specific hold. |
| `active_disposition` | Xóa, hạn chế hay archive khi mục đích còn phù hợp. | Delete active when eligible. |
| `versions_and_replicas` | Dọn noncurrent, replica và delete marker ra sao. | Reconcile per provider semantics. |
| `backup_treatment` | Retention phục hồi và chống phục sinh. | Backup set policy + restore gate. |
| `derived_object_rules` | Thumbnail, OCR, CDN, export và bản tạm. | Link to source state. |
| `verification_and_owner` | Ai phê duyệt, kiểm tra, xử lý lỗi. | Data Owner, Ops, Privacy review. |

Không lấy tag `keep_forever=true` do client tự gắn làm bằng chứng legal hold. Không suy thời hạn từ prefix `/archive/`. Việc lưu trong tier rẻ **không có nghĩa đã đáp ứng nguyên tắc giới hạn lưu giữ**.

## 32. Mẫu YAML chính sách object storage và backup

Đây là **mô hình quản trị DRAFT**, không phải cú pháp của một cloud provider và không phải lịch lưu được luật quy định. Tất cả trường `TO_BE_APPROVED` cần được giải quyết trước khi áp dụng.

~~~yaml
policy_id: LEARNHUB_OBJECT_RETENTION_V1
service_name: SECURITY_DATA_PROTECTION_PRIVACY
topic: OBJECT_STORAGE_AND_BACKUP
governance_status: DRAFT_REQUIRES_REVIEW

scope:
  categories:
    - learner_avatar
    - support_attachment
    - issued_certificate
    - incomplete_upload
  tenant_authority: server_verified
  object_identity: authoritative_metadata_registry

retention:
  learner_avatar:
    purpose: profile_display
    trigger: account_or_avatar_use_ended
    duration_or_criteria: TO_BE_APPROVED
  support_attachment:
    purpose: support_case_resolution
    trigger: ticket_closed
    duration_or_criteria: TO_BE_APPROVED
  issued_certificate:
    purpose: evidence_of_completion
    trigger: certificate_issued_or_policy_event
    duration_or_criteria: TO_BE_APPROVED
  incomplete_upload:
    purpose: temporary_upload_processing
    trigger: upload_aborted_or_unfinished
    duration_or_criteria: SHORT_TTL_TO_BE_APPROVED
  legal_hold:
    source: authorized_case_scoped_hold_registry
    owner_and_review: required
    global_hold_by_default: prohibited

object_storage:
  public_objects_for_private_data: prohibited
  direct_identifiers_in_object_key: prohibited_by_default
  server_side_authorization: required
  versions_and_delete_markers: enumerate_and_reconcile
  noncurrent_version_retention: TO_BE_APPROVED
  multipart_cleanup: required
  replication_regions_and_delete_behavior: REVIEW_PER_PROVIDER
  derivative_cleanup: required
  cdn_invalidation_as_applicable: required

security:
  encryption_in_transit: required_with_approved_configuration
  encryption_at_rest: required_as_risk_appropriate
  kms_key_custody: review_required
  restrict_restore_and_export_roles: true
  signed_url_duration: scope_and_risk_specific
  audit_raw_personal_payload: false

backup:
  coverage_and_recovery_objectives: PENDING_OPERATIONAL_REVIEW
  full_incremental_snapshot_plan: TO_BE_APPROVED
  immutable_scope_and_duration: PENDING_REVIEW
  backup_set_retention: TO_BE_APPROVED
  isolate_before_restore: true
  separately_protected_deletion_ledger: required
  reconcile_rights_after_restore: required
  no_resurrection_test: required
  regions_and_processors: PENDING_DATA_FLOW_REVIEW

rights:
  case_source: PRIVACY_REQUESTS
  object_and_subject_discovery: required
  response_status: never_overstate_completion
  downstream_reconciliation: required_when_applicable

verification:
  lifecycle_config_test: required
  noncurrent_version_test: required
  restore_and_rights_regression: required
  orphaned_object_scan: required
  owner: storage_operations_team
  data_owner: learning_data_owner
  privacy_legal_review: PENDING
release_gate: BLOCK_WHILE_REQUIRED_CONDITIONS_UNRESOLVED

review_triggers:
  - processing_purpose_change
  - new_object_or_sensitive_field
  - region_replica_or_vendor_change
  - versioning_or_immutability_change
  - legal_hold_or_retention_change
  - new_ai_derivative_or_export
  - incident_or_disaster_restore
  - offboarding_or_migration
~~~

**Lưu ý:** `noncurrent_version_retention`, `replication_regions_and_delete_behavior`, `immutable_scope_and_duration` cần được ánh xạ tới tính năng/giới hạn thật của provider. Có YAML không chứng minh lifecycle chạy đúng. Phải có test và giám sát; những trường còn `PENDING` không phải phê duyệt.

## 33. Mẫu JSON manifest: một object, nhiều nơi tồn tại

Manifest giúp tìm các thành phần liên quan mà không phải trao cho operator toàn bộ nội dung file. Mã và thời điểm dưới đây là giả lập, **không phải thông tin người học thật**.

~~~json
{
  "logical_object_ref": "OBJ-SUP-2742",
  "subject_ref": "SUBJECT-REF-84",
  "tenant_ref": "TENANT-B2C",
  "purpose_ref": "SUPPORT_CASE_RESOLUTION",
  "classification": "PRIVATE_SUPPORT_ATTACHMENT",
  "metadata_state": "DELETION_PENDING",
  "retention_policy_ref": "SUPPORT_ATTACHMENTS_V2",
  "legal_hold_ref": null,
  "deletion_case_ref": "CASE-054",
  "active_storage": {
    "bucket_ref": "PRIVATE_ATTACHMENTS",
    "object_key_ref": "OPAQUE-OBJECT-KEY",
    "version_refs": ["VERS-001", "VERS-002"],
    "state": "ACCESS_RESTRICTED"
  },
  "replicas": [
    {
      "region_ref": "APPROVED_REPLICA_REGION",
      "reconciliation_state": "PENDING"
    }
  ],
  "derived_objects": [
    {"ref": "THUMB-2742", "state": "DELETION_QUEUED"},
    {"ref": "OCR-2742", "state": "DELETION_QUEUED"}
  ],
  "backup": {
    "set_refs": ["BACKUP-SET-006"],
    "erasure_handling": "RESTRICT_AND_PREVENT_RESURRECTION",
    "restore_ledger_required": true
  },
  "audit": {
    "policy_revision": 12,
    "last_reconciled_at": "2026-11-30T08:00:00Z"
  }
}
~~~

Manifest/ledger có thể chứa **thông tin liên kết với chủ thể**, nên cần quản lý quyền truy cập, mục đích, bảo mật và retention riêng. Không lưu raw signed URL, bí mật giải mã hoặc nội dung ticket không cần.

## 34. Giả mã: xóa object, versions và các bản dẫn xuất

~~~text
function processObjectDeletion(caseRef, logicalObjectRef):
    decision = privacyOrRetentionAuthority.getDecision(caseRef)
    if decision is null or not decision.isAuthorized:
        return REVIEW("INVALID_OR_MISSING_DECISION")

    meta = authoritativeObjectRegistry.get(logicalObjectRef)
    if meta is null:
        return REVIEW("UNINDEXED_OR_MISSING_OBJECT")

    if not decision.covers(meta.subjectRef, meta.purposeRef):
        return DENY("OUTSIDE_APPROVED_SCOPE")

    if approvedLegalHoldRegistry.hasApplicableHold(meta):
        return EXCEPTION_FOR_AUTHORIZED_REVIEW("VALID_HOLD")

    entry = protectedDeletionLedger.recordIdempotently(
        objectRef=logicalObjectRef,
        caseRef=caseRef,
        revision=decision.revision,
        approvedScope=decision.scope
    )

    authoritativeObjectRegistry.restrictNormalAccess(meta, entry.ref)

    versions = objectStore.enumerateVersionsWithTrustedScope(meta)
    for version in versions:
        if retentionAndHoldPolicy.permitsDeletion(version):
            objectStore.deleteSpecificVersion(version)
        else:
            recordScopedException(version, entry.ref)

    for replica in replicaCatalog.findRelated(meta):
        enqueueScopedReconciliation(replica, entry.ref)

    for derivative in lineageCatalog.findDerived(meta):
        enqueueScopedDeletion(derivative, entry.ref)

    invalidateAuthorizedCachesAndSignedLinks(meta, entry.ref)
    backupCatalog.registerRestoreProtection(meta, entry.revision)

    outcome = reconcileObjectAndAllApplicableCopies(meta, entry)
    if outcome.hasUnresolvedCopiesOrExceptions:
        return PENDING_WITH_OWNER_AND_SCOPE(outcome)
    return COMPLETED_WITH_VERIFIED_SCOPE(outcome)
~~~

Giả mã **không tự quyết định căn cứ pháp luật hoặc xóa được immutable backup**. Phải xử lý queue, retries, idempotency, record/version IDs, race conditions với uploads, hold đúng thẩm quyền, scoped deletion, replica lag, vendor copies và kết quả từng phần. Không dùng response “200” thay evidence.

## 35. Giả mã: restore gate ngăn dữ liệu cũ tái xuất hiện

~~~text
function privacySafeRestore(request):
    requireApprovedRecoveryAuthority(request)
    point = backupCatalog.verifyAndSelectRestorePoint(request)
    isolated = recoveryEnvironment.createQuarantine(point)

    recoveryEngine.restoreObjectBytesVersionsMetadata(point, isolated)

    decisions = protectedRightsLedger.getEffectiveDecisionsAfter(
        restorePointTime=point.timestamp,
        scope=request.dataScope
    )

    for decision in decisions:
        isolated.reapplyDeletionRestrictionOrCorrection(decision)
        isolated.reconcileVersionsAndDerivedRecords(decision)

    isolated.rebuildCurrentTenantAndAccessPolicyFromTrustedSources()
    isolated.reconcileAuthorizedLegalHolds()
    isolated.verifyKeyGrantsAndRegionControls()
    isolated.runTests([
        "no_deleted_object_visible",
        "no_restricted_derivative_visible",
        "no_cross_tenant_object_access",
        "no_stale_grants_or_signed_links",
        "metadata_and_object_versions_consistent"
    ])

    if not isolated.requiredPrivacyAndRecoveryChecksPass():
        return BLOCK_GO_LIVE_WITH_FINDINGS()

    approvedReleaseManager.enableVerifiedRecovery(isolated)
    startPostRestoreAuditAndDownstreamReconciliation()

    return RECOVERY_RELEASED_WITH_SCOPED_EVIDENCE()
~~~

**Kiểm thử restore** phải thực sự tạo tình huống file đã xóa/sửa/thu hồi quyền *sau ngày backup* rồi khôi phục *trước ngày đó*. Một test chỉ mở được website và tải một file ACTIVE không phát hiện privacy resurrection.

## 36. Runbook phục hồi an toàn

### Trước sự cố

1. Có inventory các bucket, versions, metadata, replicas, derivative và backup set.
2. Xác định RPO/RTO **cùng** quyền riêng tư/retention, không đặt mục tiêu phục hồi tách biệt.
3. Bảo vệ deletion/restriction ledger để tồn tại qua restore point cũ.
4. Có kế hoạch key recovery và quản lý quyền giải mã, không dùng admin shared credential.
5. Chuẩn bị **môi trường khôi phục cô lập**, quyền hạn tối thiểu và kiểm tra integrity.
6. Tạo test với object B2C/B2B, object có legal hold, tệp đã xóa và quyền admin đã thu hồi.
7. Xác định Owner quyết định đưa dữ liệu trở lại phục vụ; có quyền chặn khi privacy gate fail.
8. Kiểm tra token, signed URL, CDN và quy trình đồng bộ replicas.
9. Tập dượt incident playbook với Security, Privacy, Data Owner và Operations.
10. Quản lý dữ liệu giả/test trong restore staging, có TTL và quyền phù hợp.

### Khi phục hồi

- Xác minh backup/restore point, mốc metadata và khả năng giải mã.
- Khôi phục trong vùng cô lập, không trả tệp cho người dùng trước reconcile.
- Đối soát deletion ledger, record ownership, tenant, legal hold và version.
- Xử lý file/thumbnail/OCR đã bị xóa, hạn chế hoặc sửa sau restore point.
- Test không tái hiện dữ liệu sai tenant, link cũ và role cũ.
- Có bản ghi kết quả/khoảng trống và quyết định phát hành.

### Sau phục hồi

- Kiểm tra replica/CDN đã đồng bộ, staging files được dọn theo policy.
- Rà soát các yêu cầu quyền đang xử lý, không báo sai trạng thái.
- Theo dõi bất thường về read/export sau restore.
- Nếu phát hiện đối tượng đã bị xóa xuất hiện lại, chuyển đúng quy trình Privacy/Security/incident.
- Cập nhật test và chính sách backup để tránh tái diễn.

**Khôi phục thành công = dữ liệu và dịch vụ phục hồi đúng phạm vi + quyết định quyền riêng tư còn hiệu lực**.

## 37. Case study LearnHub A: xóa tệp ticket rồi restore làm xuất hiện lại

### Bối cảnh giả định

Học viên H gửi ticket kèm ảnh chụp màn hình có thông tin cá nhân. LearnHub tạo object chính, thumbnail và phiên bản dự phòng, lưu mối liên hệ ở Support DB. Sau khi ticket đóng và hết mục đích/điều kiện giữ theo kịch bản, một yêu cầu xóa hợp lệ được chấp thuận. UI bỏ file nhưng noncurrent versions vẫn tồn tại.

Vài tuần sau, hệ thống bị ransomware; đội Ops restore DB và object store từ backup trước ngày xóa. File lại hiển thị, dù trước đó học viên đã được báo “đã xóa hoàn toàn”.

### Phân tích nhiều tầng

| Tầng | Trạng thái lỗ hổng | Kiểm soát cần bổ sung |
|---|---|---|
| **Metadata DB** | Restore bản cũ chưa biết quyết định xóa. | Reapply rights ledger sau restore point. |
| **Object versioning** | Noncurrent version còn. | Liệt kê/xử lý versions theo lifecycle hợp lệ. |
| **Thumbnail/OCR** | Chưa tham gia deletion workflow. | Lineage + quyền/xóa dẫn xuất. |
| **CDN** | Có thể còn bản cache/link. | Invalidation, TTL/recipient control. |
| **Backup** | Chứa trạng thái trước khi xóa. | Retention phục hồi + restore gate, không khai xóa tức thì. |
| **IAM** | Role hỗ trợ có thể đọc trực tiếp object cũ. | Reauthorize theo trạng thái hiện hành. |
| **Audit** | Chỉ lưu “HTTP 204”. | Scoped status cho từng bản sao và bằng chứng. |

**Thiết kế lại:** Khi quyết định xóa có hiệu lực, hệ thống hạn chế truy cập, ghi ledger, xử lý active/versions/derivatives/replicas trong phạm vi được phép và kiểm soát bản sao backup theo chiến lược riêng. Mọi restore phải đối soát ledger trong vùng cô lập **trước khi API phục vụ**. Nếu có ngoại lệ giữ hợp lệ, phải báo đúng phạm vi và hạn chế dùng.

### Bài học

Restore theo bit đúng **có thể vẫn sai về quyền riêng tư**. Một bản backup cũ không được tự ghi đè quyết định xóa/sửa hoặc phân quyền mới hơn.

## 38. Case study LearnHub B: chứng chỉ B2B/B2C và replication đa vùng

Một học viên có khóa cá nhân B2C và khóa do doanh nghiệp A phân công. LearnHub lưu chứng chỉ trong cùng object store, dùng mã học viên và liên kết program ở metadata DB. Báo cáo doanh nghiệp có thể tạo signed link để admin tải chứng chỉ hợp lệ.

Nhóm kỹ thuật nâng report service, cho URL tồn tại quá lâu và truy object theo email thay vì **program assignment**. Replica ở vùng khác có policy khác nguồn, khiến một số file B2C được truy cập nhầm qua link.

### Ma trận xử lý

| Vấn đề | Nguy cơ | Hướng sửa |
|---|---|---|
| **Email matching** | Gộp dữ liệu B2C/B2B dù mục đích khác. | Record scope theo tenant và chương trình được ủy quyền. |
| **Key/metadata** | Không phân biệt nguồn chứng chỉ. | Purpose/owner/program authority đáng tin. |
| **Signed URL** | Link bị chuyển tiếp ngoài recipient ban đầu. | TTL và scope, gateway khi phù hợp. |
| **Replica** | Phiên bản/link cũ tồn tại tại vùng khác. | Reconcile version/deletion/IAM/key/region. |
| **Backup** | Admin grant cũ xuất hiện sau restore. | Reapply revocation và test cross-tenant. |
| **Export** | CSV chứa link chứng chỉ cá nhân. | Field allowlist và export action riêng. |
| **Rights** | Tệp đã sửa/hạn chế nhưng dẫn xuất còn. | Lifecycle và downstream reconciliation. |
| **Cross-border** | Replica/vendor ở vùng khác. | Đánh giá data flow, luật/điều kiện theo bối cảnh. |

**Tiêu chí phát hành:** API phải kiểm tra đúng **actor, role, program/tenant, object record, status và purpose**; test trường hợp người học đa ngữ cảnh và quyền đã bị thu hồi. Private bucket **không tự bảo đảm đúng người nhận** nếu cơ chế cấp link hoặc authorize sai.

## 39. RACI: trách nhiệm của Data Owner, Storage Ops, Security và Privacy

**RACI** chỉ là ví dụ phân công nội bộ: **R** = trực tiếp thực hiện; **A** = chịu trách nhiệm kết quả theo quy trình; **C** = tham vấn; **I** = được thông báo. Nó **không xác lập** vai trò pháp lý controller/processor hoặc thẩm quyền DPO trong mọi trường hợp.

| Công việc | Product/Business | Data Owner | Privacy/Legal | Storage/Engineering | Security/BCP | Vendor/Ops |
|---|---|---|---|---|---|---|
| Xác định mục đích và dữ liệu cần lưu. | **A/R** | R | C | C | C | I |
| Phân loại object và retention trigger. | C | **A/R** | C | R metadata mapping | C | C |
| Đánh giá thời hạn, ngoại lệ và yêu cầu quyền theo luật. | C | C | **A/R** chuyên môn | C | C | C |
| Viết lifecycle/versions/replicas rules. | I | **A** về dữ liệu | C | **R** thực thi | C | R vận hành |
| Thiết kế backup, RPO/RTO và immutability. | C | C | C về privacy | **R** kiến trúc | **A/R** resilience | R vendor |
| Thiết kế IAM, signed URL và KMS. | C | C | C | **R** | **A/R** security | R/C |
| Ghi/điều phối deletion ledger. | C | **A** nhu cầu | C về quyền/ngoại lệ | **R** triển khai | C | R vận hành |
| Đánh giá/gỡ legal hold có thẩm quyền. | I | C | **A/R** khi được giao | R thực thi | C | I |
| Đáp ứng yêu cầu xóa/sửa/truy xuất. | C | C | **A** theo quy trình | **R** kỹ thuật | C | R downstream |
| Diễn tập restore không phục sinh dữ liệu. | I | C | C | **R** | **A/R** phối hợp | R nếu liên quan |
| Xử lý disclosure sai hoặc storage incident. | C | C | C/A về nghĩa vụ nếu được giao | R cô lập/sửa | **A/R** ứng phó | R vendor |
| Offboarding bucket/backup/vendor. | **A** dịch vụ | **A** dữ liệu theo phạm vi | C | **R** xóa/di chuyển | R thu hồi quyền | R xác minh |
| Review khi đổi vùng/AI/export/retention. | **R** đề xuất | **A** xử lý dữ liệu | C | R kỹ thuật | C | C |

Một hoạt động có thể cần tách thành **nhiều quyết định con** để mỗi kết quả có một A rõ. Ví dụ BCP có A cho thời gian phục hồi, Data Owner có A cho tập dữ liệu phải quản, Privacy/Legal có thẩm quyền với việc giữ/xóa theo điều kiện luật; **không bộ phận nào một mình bỏ qua điều kiện bắt buộc**.

## 40. Bộ kiểm thử object storage, retention và backup

Các test dưới đây là **mẫu tiêu chí chấp nhận**, có thể chuyển thành integration tests, policy-as-code checks, chaos/recovery drills hoặc thủ tục kiểm tra vendor. Dùng **dữ liệu giả có cấu trúc và test tenant**, không đưa hồ sơ cá nhân thật vào môi trường backup thử nghiệm không kiểm soát.

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **OS-01** | User chưa xác thực tải object cá nhân. | Từ chối tại backend/gateway; không trả object. |
| **OS-02** | User đoán object key của người khác. | Không truy cập chỉ nhờ biết key/URL. |
| **OS-03** | Admin B2B A thử tải chứng chỉ B2C tự mua của học viên. | Tenant/program/record check từ chối. |
| **OS-04** | Object key chứa email hoặc tên file nhạy cảm. | Linter/test phát hiện và yêu cầu opaque naming. |
| **OS-05** | Bucket/tệp cá nhân bị bật public ACL. | Policy guardrail ngăn hoặc cảnh báo/block release. |
| **OS-06** | Client tự gắn `legal_hold=true`. | Không thay được nguồn hold có thẩm quyền. |
| **OS-07** | Upload bị lỗi giữa chừng. | Multipart/temp parts được cleanup theo lịch đã duyệt. |
| **OS-08** | Worker thumbnail lỗi sau khi tạo file tạm. | Có TTL/cleanup/owner; không tạo orphan vô hạn. |
| **OS-09** | Đối tượng đã xóa nhưng noncurrent version còn truy được. | Workflow nhận diện và áp xử lý phù hợp trước báo hoàn tất. |
| **OS-10** | Delete tạo marker nhưng version cũ chưa xóa. | Trạng thái xóa phản ánh đúng bytes còn lại. |
| **OS-11** | Lifecycle xóa version trước khi hết thời hạn hợp lệ. | Test retention/hold chặn xóa sớm. |
| **OS-12** | Lifecycle không dọn version đã quá hạn. | Đối soát phát hiện drift và xử lý/escale. |
| **OS-13** | Object có hold hợp lệ và yêu cầu xóa. | Chuyển ngoại lệ có thẩm quyền, hạn chế truy cập thích hợp. |
| **OS-14** | Object không thuộc hold bị giữ do prefix toàn bucket. | Phát hiện overbroad hold/retention và điều chỉnh. |
| **OS-15** | Replica chưa áp deletion do lag. | Có trạng thái pending, retry/reconciliation; không báo hoàn tất sai. |
| **OS-16** | Failover chuyển đọc sang vùng phụ có object cũ. | Policy ngăn phục sinh/đọc ngoài trạng thái hiện hành. |
| **OS-17** | Vùng backup khác quốc gia chưa được đánh giá. | Review data flow, người nhận/luật khi áp dụng trước bật. |
| **OS-18** | Bản backup nằm trong storage class lạnh. | Không tự coi là đã xóa hoặc ẩn danh. |
| **OS-19** | Một file nằm trong nhiều incremental backups. | Kiểm tra dependency/retention chuỗi restore, không xóa mù. |
| **OS-20** | Restore mốc trước quyết định xóa của H. | Áp lại ledger, không phục vụ file của H. |
| **OS-21** | Restore metadata cũ nhưng object versions mới. | Reconciliation phát hiện sai tham chiếu/trạng thái. |
| **OS-22** | Restore làm sống lại role admin đã thu hồi. | Reapply IAM/membership phiên bản đáng tin. |
| **OS-23** | Restore đưa thumbnail/OCR đã bị hạn chế trở lại. | Privacy gate chặn derivative trước go-live. |
| **OS-24** | Backup bị ransomware, kho immutable còn bản sạch. | Thử restore cô lập, integrity và privacy gates. |
| **OS-25** | Admin backup có quyền xóa bất biến và đọc full object. | Separation/JIT/access review theo rủi ro. |
| **OS-26** | Hủy khóa KMS nhưng còn key backups và plaintext export. | Không claim cryptographic erasure hoàn tất. |
| **OS-27** | Cross-region replica không giải mã được khi restore. | Key custody và DR plan được kiểm thử trước sự cố. |
| **OS-28** | Signed URL được tạo trước khi quyền học viên bị thu hồi. | Hết hạn/kiểm soát phù hợp; không phục vụ ngoài scope. |
| **OS-29** | CDN cache giữ ảnh đã được xóa hợp lệ. | Invalidation và hạn chế cung cấp được kiểm chứng. |
| **OS-30** | BI/search index còn OCR text sau khi nguồn bị xóa. | Dẫn xuất nằm trong lifecycle/rights workflow. |
| **OS-31** | Vendor backup giữ tệp sau khi dịch vụ chấm dứt. | Có dữ liệu/quyền/lịch và confirmation phù hợp. |
| **OS-32** | Bản backup chứa log token/signed URL. | Test log minimization và giảm quyền lộ secret. |
| **OS-33** | Deletion ledger bị restore ngược về mốc cũ. | Ledger được bảo vệ độc lập và đối soát revision. |
| **OS-34** | Event “file created” đến sau tombstone xóa. | Consumer không tạo lại object đang bị hạn chế. |
| **OS-35** | Worker retry delete nhiều lần. | Idempotency, không xóa nhầm ID/version tái sử dụng. |
| **OS-36** | Người học yêu cầu bản sao dữ liệu trong archive. | Có đường xử lý quyền theo luật, kể cả thời gian restore. |
| **OS-37** | Support agent xem object ngoài ticket được giao. | Ticket/subject/action scope ngăn. |
| **OS-38** | Export CSV của B2B chứa liên kết B2C. | Field/program allowlist chặn trước tải. |
| **OS-39** | Endpoint xóa trả 204 nhưng replica vẫn pending. | Phản hồi tiến độ đúng, không nói mọi bản sao đã xóa. |
| **OS-40** | Vendor thay policy retention mà không có change record. | Drift detection, review và không tự chấp thuận. |
| **OS-41** | Restore staging bị bỏ quên sau diễn tập. | Temp files/credentials/backup copies có TTL và cleanup. |
| **OS-42** | Thêm AI embedding từ nội dung tệp Support. | Review mục đích, lineage, retention và quyền riêng. |
| **OS-43** | Một báo cáo KPI chỉ cần số lượng, nhưng yêu cầu full attachments. | Data minimization chặn luồng thừa. |
| **OS-44** | Thay RPO làm tăng số bản backup và vùng lưu. | Đánh giá lại retention, chi phí, privacy và quyền. |
| **OS-45** | Bucket không có Owner hoặc object không có metadata. | Orphan scan gắn Owner/kiểm soát, không tự giữ vô hạn. |
| **OS-46** | Quyết định legal hold hết hiệu lực nhưng object vẫn bị khóa. | Review hold, giải phóng theo quy trình và disposition khi đủ điều kiện. |

### Bộ test tối thiểu theo mục tiêu

- **Authorization:** anonymous, sai record, sai tenant, sai mục đích, role hết hiệu lực, signed link.
- **Lifecycle:** versions, delete marker, multipart, TTL, object lock, legal hold, replica, derivative.
- **Backup/restore:** restore point trước quyết định xóa/sửa, metadata mismatch, no-resurrection, key recovery, RPO/RTO.
- **Rights:** deletion case, exception, trạng thái pending, lời hứa phản hồi, downstream copies.
- **Resilience:** ransomware/backup corruption, restore staging isolation và diễn tập hậu kiểm.
- **Privacy security:** public ACL, metadata PII, logs, secrets, KMS/admin/export access.
- **Change management:** new region/vendor, retention, AI derivative, default policy, failover.

Không có test nào chỉ dựa vào **ảnh UI** đủ chứng minh API/object versions/replicas/backup đã xử lý đúng. Ngược lại, một API test pass không chứng minh **công cụ restore vendor** sẽ hoạt động đúng trong tình huống khẩn cấp; cần diễn tập thực tế.

## 41. Các chỉ số vận hành hữu ích

Chỉ số cần giúp phát hiện **đối tượng thiếu lịch/Owner, xóa chưa hoàn tất hoặc khả năng phục hồi xung đột với quyền riêng tư**, không chỉ tối ưu chi phí storage.

| Chỉ số | Câu hỏi | Giới hạn |
|---|---|---|
| Object thiếu `purpose_ref`/`retention_policy_ref`. | Có dữ liệu không biết vì sao đang giữ? | Metadata có mặt chưa chứng minh purpose hợp lệ. |
| Orphaned objects không có mapping tới chủ thể/Owner. | Có object bị bỏ quên sau lỗi upload/DB? | Không tự xóa mù khi có thể còn nghĩa vụ giữ. |
| Noncurrent versions đã quá hạn điều kiện giữ. | Lifecycle cleanup có đúng? | Phải xem hold và khả năng phục hồi liên quan. |
| Multipart uploads/tệp tạm tồn dư. | Có dữ liệu nhạy cảm ngoài danh sách chính? | Dọn sai có thể phá upload đang hoạt động. |
| Replica/delete lag vượt ngưỡng vận hành. | Có thời gian trạng thái bất nhất? | Không gọi pending = đã hoàn tất. |
| DSAR/deletion cases còn unresolved copies. | Có nơi nào chưa xử lý? | Cần phản ánh ngoại lệ/retention hợp lệ. |
| Backup sets không có Owner hoặc hết mục đích. | Có kho dữ liệu vô chủ? | Một backup phục hồi cần giữ hợp lệ vẫn cần Owner. |
| Backup immutability quá rộng/quá hạn. | Bảo vệ ransomware có biến thành giữ vô hạn? | Immutability có ích khi scope/TTL phù hợp. |
| Tỷ lệ restore drill pass cả privacy tests. | Khôi phục có tránh resurrection? | Test phải bao gồm dữ liệu xóa sau backup point. |
| Quyền admin/KMS/export quá rộng. | Ai có thể đọc/xóa/giải mã toàn bộ dữ liệu? | Read-only cũng có rủi ro tiết lộ. |
| Public/signed URL không có hạn/recipient. | Có dữ liệu bị chia sẻ rộng hoặc quá lâu? | Link hết hạn không thu hồi file đã được tải. |
| Thời hạn/log/cache/derivative lệch source policy. | Các bản copy có vượt mục đích? | Một derivative có thể có policy riêng nếu được đánh giá. |
| Backup/replica vùng chưa được review. | Có nơi lưu/đối tác/pháp luật mới? | Region chính không nêu hết luồng dữ liệu. |
| Số sự cố chứa bản sao phục hồi sai. | Có lỗi privacy xuất hiện sau failover? | Không phát hiện lỗi có thể do thiếu monitoring. |
| Tỷ lệ xóa có evidence ở từng tầng. | Có thể phản hồi chính xác cho người yêu cầu? | Bằng chứng không cần raw personal file. |

**Không diễn giải chỉ số “xóa càng nhanh càng tốt” một cách tuyệt đối**: cần tránh xóa sớm chứng từ hoặc dữ liệu phải giữ theo nghĩa vụ hợp lệ. Mục tiêu là **đúng thời điểm, đúng phạm vi, đúng quyền và có bằng chứng**.

## 42. Quản trị thay đổi storage/backup mà không phá retention

Các thay đổi có thể ảnh hưởng quyền riêng tư dù không sửa giao diện: bật versioning, đổi lifecycle, cấu hình replica, bật object lock, chọn cold tier, đổi KMS key custody, tăng backup frequency, thêm vendor, đổi CDN hoặc đưa file sang AI pipeline.

### Ma trận thay đổi

| Thay đổi | Điều phải kiểm tra lại |
|---|---|
| **Bật versioning** | Noncurrent cleanup, delete markers, object versions và storage cost. |
| **Đổi lifecycle rule** | TTL/triggers đúng theo retention schedule; test không xóa nhầm dữ liệu cần giữ. |
| **Thêm replica/region** | Luật/điều kiện cross-border khi cần, quyền, KMS, delete propagation. |
| **Tăng backup retention** | Purpose phục hồi, tính cần thiết, dữ liệu nhạy cảm, quyền và immutability. |
| **Bật immutable backup** | Scope/duration, legal hold, DSAR và restore protection. |
| **Chuyển provider** | Metadata/versions/multipart, quyền, hợp đồng, bản sao ở bên cũ. |
| **Đổi signed URL/CDN** | Thời hạn, kênh, sự kiện hết quyền, cache và recipient. |
| **Thêm OCR/thumbnail/AI** | Derivatives, lineage, purpose, field minimization, quyền và retention. |
| **Dùng log mới/monitoring SaaS** | PII trong key/log, bên nhận, retention và access. |
| **Thay restore runbook** | Không phục sinh xóa/hạn chế, restore staging, integrity và chính sách tenant. |

**Quy trình thay đổi:** diff chính sách → Owner/Privacy/Security review theo rủi ro → test trước phát hành → triển khai có rollback hợp lý → giám sát drift → kiểm tra hậu deploy → cập nhật inventory/policy version. Nếu phát hiện dữ liệu đã bị cung cấp hoặc phục hồi ngoài phạm vi, cần chuyển **incident/privacy assessment**, không chỉ đổi lại config.

## 43. Những hiểu lầm thường gặp

1. **“Xóa record DB nghĩa là xóa file.”** Object bytes có thể còn.
2. **“HTTP 204 chứng minh mọi bản sao đã xóa.”** Chỉ chứng minh kết quả giao tiếp của thao tác cụ thể.
3. **“Tắt hiển thị là xóa vật lý.”** UI không cho biết versions/backup.
4. **“Delete marker xóa sạch các version cũ.”** Nhiều hệ thống còn noncurrent versions.
5. **“Bật lifecycle rule là được giữ bao lâu tùy thích.”** Cần căn cứ và policy có thẩm quyền.
6. **“Đưa sang cold tier là đã xóa.”** Đó là chuyển lớp lưu trữ.
7. **“Backup là archival.”** Mục đích/phạm vi khác.
8. **“Có replica là không cần backup.”** Replication có thể sao lỗi/xóa.
9. **“Có backup là không cần versioning.”** Tùy mục tiêu và kiến trúc; mỗi cơ chế có giới hạn.
10. **“RPO ngắn yêu cầu giữ mọi backup vô hạn.”** RPO khác retention.
11. **“Backup không phải dữ liệu cá nhân vì không ai mở.”** Nội dung vẫn có thể nhận diện.
12. **“WORM miễn mọi nghĩa vụ xóa.”** Cần xem luật, scope, thời hạn và điều kiện giữ.
13. **“Legal hold áp toàn bucket cho tiện.”** Có thể giữ dư dữ liệu.
14. **“Bật immutability càng lâu càng an toàn.”** Có thể tăng lưu giữ và xung đột privacy.
15. **“Khôi phục checksum đúng nghĩa là privacy đúng.”** Có thể trả sai chủ thể hoặc dữ liệu đã xóa.
16. **“Restore không cần deletion ledger.”** Restore point cũ có thể hồi sinh file đã xóa.
17. **“Tombstone chính là xóa vật lý.”** Thường là trạng thái cần phối hợp downstream.
18. **“Ledger được giữ vĩnh viễn, không cần quản trị.”** Ledger có thể là dữ liệu cá nhân.
19. **“Xóa active có nghĩa replica cũng xóa.”** Tùy cách replication và độ trễ.
20. **“CDN hết hạn source là hết hạn cache.”** Cần kiểm tra TTL/invalidation.
21. **“Signed URL không thể chia sẻ vì đã ký.”** Có thể là bearer link.
22. **“Private bucket bảo đảm đúng người nhận.”** API cấp URL có thể authorize sai.
23. **“Object key không phải PII.”** Có thể chứa tên/email/ID có thể nhận diện.
24. **“Metadata không cần retention.”** Metadata và logs có thể là dữ liệu cá nhân.
25. **“Tệp tạm chưa commit nên không xử lý dữ liệu.”** Multipart/temp vẫn có nội dung.
26. **“Thumbnail/OCR không phải bản copy.”** Có thể làm lộ nội dung nguồn.
27. **“Hủy KMS alias là crypto-shred.”** Có thể còn key backup và plaintext.
28. **“BYOK nghĩa là vendor không thể giải mã.”** Phải xem key custody và quyền thực.
29. **“Backup operator đương nhiên cần đọc hết PII.”** Cần tách quyền phục hồi và quyền xem bản rõ khi phù hợp.
30. **“Cùng email = cùng quyền B2B/B2C.”** Tenant/program context khác.
31. **“Khôi phục membership cũ không ảnh hưởng privacy.”** Có thể tái cấp quyền bị thu hồi.
32. **“Vendor cũ hết hợp đồng nên dữ liệu biến mất.”** Còn backup, log, snapshots.
33. **“Backup ở nước khác tự hợp lệ vì chỉ phục hồi.”** Cần đánh giá data flow/luật khi áp dụng.
34. **“Một policy 365 ngày dùng cho mọi file.”** Mục đích và nghĩa vụ khác.
35. **“Giữ càng nhiều càng giúp DSAR.”** Thu dư làm tăng rủi ro và trái minimization.
36. **“Đã có audit nên khỏi chặn public ACL.”** Audit thường phát hiện sau lộ.
37. **“Không có báo cáo lộ nghĩa là an toàn.”** Người dùng có thể không biết.
38. **“Restoration và xóa là trách nhiệm riêng hai team.”** Phải phối hợp trên cùng vòng đời.
39. **“Chỉ cần test UI sau restore.”** Cần test object versions, access, cache và ledger.
40. **“Nếu khó xóa backup, nói đã xóa mọi nơi cho đơn giản.”** Phải phản hồi chính xác và quản trị ngoại lệ.
41. **“Bản sao encrypted chắc chắn không là PII.”** Quyền giải mã/metadata vẫn cần đánh giá.
42. **“Một bản restore thành công đủ dùng mãi.”** Cần test lại khi kiến trúc/vendor/policy đổi.

## 44. Bài tập tình huống có lời giải

### Bài 1 — Xóa current object nhưng còn version cũ

**Tình huống:** avatar có V1 và V2. UI xóa ảnh, nhưng version API vẫn truy được V1.

**Lời giải gợi ý:** Kiểm tra versioning, delete marker, noncurrent lifecycle và điều kiện giữ. Không gọi “xóa hoàn tất” khi còn version phải xử lý. Có thể cần hạn chế truy cập trước và reconciliation sau.

### Bài 2 — Một chính sách cho mọi bucket

**Tình huống:** đội Storage đặt mọi tệp giữ cùng một khoảng thời gian vì thuận tiện chi phí.

**Lời giải gợi ý:** Phân loại avatar, ticket, chứng chỉ, tệp tạm, log và backup; xác định purpose, retention trigger, luật/hợp đồng và ngoại lệ. Một thời hạn kỹ thuật không thay lịch có thẩm quyền.

### Bài 3 — Backup phục hồi tệp đã xóa

**Tình huống:** người học xóa file sau backup T1; restore T1 làm file hiện lại.

**Lời giải gợi ý:** Cần ledger quyết định xóa độc lập, quarantine restore, reapply deletion/restriction và test trước go-live. RPO/RTO không cho phép phục vụ dữ liệu đã xóa ngoài phạm vi.

### Bài 4 — Snapshot và replication

**Tình huống:** đội hạ tầng nói có replication nên không cần backup riêng.

**Lời giải gợi ý:** Replication có thể sao lỗi/xóa, không bảo đảm restore point trước sự cố. Chọn chiến lược theo BCP, RPO/RTO và privacy retention; không nhân dữ liệu không cần.

### Bài 5 — WORM trên mọi đính kèm Support

**Tình huống:** Security muốn giữ tất cả tệp hỗ trợ bất biến vĩnh viễn để chống ransomware.

**Lời giải gợi ý:** Đánh giá phạm vi/TTL và tác hại; WORM có thể cần cho backup set có mục tiêu phục hồi, nhưng không biện minh giữ mọi attachment mãi mãi. Phối hợp pháp luật, quyền xóa, immutability và restore gate.

### Bài 6 — Signed URL và quyền bị thu hồi

**Tình huống:** admin doanh nghiệp A nhận link chứng chỉ có thời hạn dài; sau đó mất quyền chương trình.

**Lời giải gợi ý:** Phân biệt cấp link và quyền download thực, hạn TTL/kênh/gateway nếu cần, đối soát quyền còn hiệu lực, không coi chữ ký URL là recipient authentication.

### Bài 7 — Tên object chứa email

**Tình huống:** bucket private nhưng logs lưu URL `user@example.org/medical.pdf`.

**Lời giải gợi ý:** Key/log chứa PII, có thể tới SIEM/vendor. Dùng opaque IDs, giới hạn log/retention, xem người nhận và chuyển đổi dần key; không chỉ sửa UI.

### Bài 8 — Crypto-shredding nhầm

**Tình huống:** đội vận hành hủy một khóa, nhưng backup khóa và file CSV bản rõ vẫn còn.

**Lời giải gợi ý:** Không kết luận dữ liệu không thể đọc. Kiểm tra key hierarchy, backups, phiên bản/copy khác, derivative và quyền recipient; crypto-erasure có điều kiện và cần chứng cứ.

### Bài 9 — Chứng chỉ B2C và báo cáo B2B

**Tình huống:** admin doanh nghiệp lọc theo email để tải mọi chứng chỉ của nhân viên.

**Lời giải gợi ý:** Email không chứng minh program scope. Cần mapping khóa được phân công, role tenant/program, field allowlist, test B2C/B2B và bảo vệ signed URLs.

### Bài 10 — Backup khác region

**Tình huống:** bản sao dự phòng được tạo ở một vùng ngoài quốc gia lưu trữ chính.

**Lời giải gợi ý:** Xác định vùng, bên nhận, key custody, quyền hỗ trợ, retention/replication và điều kiện luật chuyển dữ liệu khi áp dụng. Không chỉ nhìn region chính.

### Bài 11 — Thumbnail chưa bị xóa

**Tình huống:** file nguồn của ticket bị xóa hợp lệ, nhưng thumbnail công khai vẫn tồn tại.

**Lời giải gợi ý:** Cần lineage source→derivative, hạn chế truy cập, CDN invalidation và verify. Không chỉ xử lý bytes nguồn.

### Bài 12 — Object lock và legal hold

**Tình huống:** một object bị lock dù hold case đã kết thúc.

**Lời giải gợi ý:** Xác minh quyền, điều kiện lock/retention theo provider, thẩm quyền gỡ hold và policy disposition. Không xóa mù nếu có nghĩa vụ khác; không giữ quá hạn vì không có Owner.

### Bài 13 — Ransomware và restore staging

**Tình huống:** đội Ops test restore trên bucket công khai để thao tác nhanh.

**Lời giải gợi ý:** Dữ liệu backup vẫn là dữ liệu cá nhân; dùng vùng cô lập với quyền, mã hóa, TTL, không public; dọn staging, test privacy và hậu kiểm.

### Bài 14 — DSAR báo hoàn thành sai

**Tình huống:** hệ thống trả “xóa mọi nơi” sau khi xóa một object current, nhưng replica và backup còn theo quy trình.

**Lời giải gợi ý:** Ghi status đúng từng tầng và ngoại lệ hợp lệ, hạn chế truy cập, backup expiry và restore protection. Phản hồi người học trung thực trong phạm vi luật/quy trình, không hứa điều chưa chứng minh.

### Bài 15 — Kéo dài backup để giảm rủi ro mất dữ liệu

**Tình huống:** BCP muốn tăng thời gian giữ bản sao gấp nhiều lần.

**Lời giải gợi ý:** Đánh giá RPO/RTO và nhu cầu phục hồi, phân loại dữ liệu, số bản sao, mục đích, quyền, backup immutability, chi phí và điều kiện luật. Tăng retention là thay đổi processing cần review tương xứng.

## 45. Checklist trước khi phát hành object storage và backup

- [ ] **Inventory:** mọi bucket, object category, Owner và mục đích xử lý đã rõ?
- [ ] **Object identity:** có opaque object ref và mapping tenant/subject tin cậy?
- [ ] **Data minimization:** không thu tệp/field/metadata ngoài mục đích cần?
- [ ] **Key naming:** không đưa trực tiếp email, số điện thoại, thông tin nhạy cảm vào key/URL?
- [ ] **Classification:** avatar, ticket, chứng chỉ, file tạm, log và export có chính sách riêng?
- [ ] **Retention trigger:** mốc bắt đầu tính theo sự kiện đúng, không đếm tùy tiện?
- [ ] **Thời hạn:** lịch/tiêu chí đã được Data Owner và đầu mối thẩm quyền phê duyệt?
- [ ] **Legal hold:** case-scoped, có Owner/review/điều kiện gỡ; không áp vô hạn toàn bucket?
- [ ] **Lifecycle mapping:** policy được thực thi thật theo provider và đã test sai lệch?
- [ ] **Noncurrent versions:** cách xử lý và thời hạn version cũ đã có?
- [ ] **Delete markers:** hiểu hành vi xóa theo provider, không nhầm với xóa hết bytes?
- [ ] **Object lock/WORM:** phạm vi/thời hạn/ngoại lệ được đánh giá với quyền riêng tư?
- [ ] **Storage classes:** chuyển cold/archive không thay căn cứ giữ dữ liệu?
- [ ] **Multipart/temp:** upload bỏ dở, scan/OCR worker scratch files được cleanup?
- [ ] **Derivatives:** thumbnail, OCR, transcript, embedding và index có lineage và quyền?
- [ ] **Replication:** vùng, deletion semantics, độ trễ và quyền vùng phụ đã được test?
- [ ] **Cross-border:** vendor/region/support/backup có xem điều kiện luật/chia sẻ khi áp dụng?
- [ ] **CDN:** TTL/invalidation và cache sau xóa/thu hồi được đánh giá?
- [ ] **IAM:** roles theo nhiệm vụ; không có `READ_ALL` hoặc `EXPORT_ALL` vô cớ?
- [ ] **B2B/B2C:** program/tenant/record authorization tại backend, không dựa email domain?
- [ ] **Public access:** private data không public; bucket ACL/policy có guardrails?
- [ ] **Signed URLs:** cấp sau authorization, TTL/method/recipient phù hợp, không lộ token trong log?
- [ ] **Encryption:** in transit/at rest phù hợp, không dùng mã hóa để bỏ qua purpose?
- [ ] **Key custody:** ai giải mã, backup key, rotation và restore access đã được xem?
- [ ] **Crypto-erasure:** không claim khi còn plaintext, key copies hoặc bản dẫn xuất?
- [ ] **Backup types:** full/incremental/differential/snapshot/PITR và chuỗi phụ thuộc rõ?
- [ ] **RPO/RTO:** đáp ứng BCP và không dùng mục tiêu phục hồi để giữ PII vô hạn?
- [ ] **Backup retention:** có scope/Owner/thời hạn, tách với active và legal hold?
- [ ] **Backup immutability:** có đủ chống ransomware nhưng không vượt mục đích?
- [ ] **Restore ledger:** quyết định xóa/sửa/hạn chế có thể tồn tại qua bản backup cũ?
- [ ] **Restore quarantine:** dữ liệu không mở phục vụ trước reconcile?
- [ ] **No-resurrection test:** test file xóa sau backup point và role bị thu hồi?
- [ ] **Metadata consistency:** object/DB/tenant/versions và chính sách có đồng bộ sau restore?
- [ ] **Rights workflow:** search, xóa/sửa/hạn chế/truy xuất và exceptions theo luật?
- [ ] **DSAR response:** không báo “đã xóa hoàn toàn” khi chưa có bằng chứng hoặc còn ngoại lệ?
- [ ] **Backups/vendors:** có data flow, hợp đồng, quyền hỗ trợ và status bản sao?
- [ ] **Offboarding:** khóa/service account, logs, snapshots, backups và vendor copies được đối soát?
- [ ] **Audit:** ghi quyết định/scope/version, không lưu raw PII/signed URLs/keys dư?
- [ ] **Orphan detection:** có quét object thiếu metadata, worker files và version cũ?
- [ ] **Change review:** đổi lifecycle, tier, region, lock, AI, KMS, export, backup có trigger?
- [ ] **Incident response:** có đường xử lý data exposure hoặc resurrection sau restore?
- [ ] **Testing:** negative tests cho cross-tenant, old version, CDN, restore, hold và rights?
- [ ] **RACI:** Data Owner, Privacy/Legal, Ops, Security, Product/Vendor rõ?
- [ ] **Evidence:** có kết quả thực, log đã giảm dữ liệu và Owner cho blockers?
- [ ] **Không overclaim:** không tuyên bố “xóa mọi nơi” từ một response HTTP hoặc giao diện trống?

## 46. Tóm tắt và ghi nhớ

**Object storage** có nhiều dạng tồn tại của cùng dữ liệu: **object hiện hành, noncurrent versions, metadata, replicas, storage tiers, multipart/temp files, derivatives, cache và exports**. **Backup** giữ những trạng thái để phục hồi khi lỗi; nó có thể chứa dữ liệu **đã bị xóa hoặc hạn chế sau thời điểm backup**. Vì vậy, bài toán không chỉ là “có backup để tránh mất dữ liệu” mà còn là **có cơ chế không tái đưa dữ liệu trái trạng thái quyền riêng tư vào phục vụ**.

Hãy áp dụng chuỗi: **Mục đích và retention có thẩm quyền → phân loại object và metadata → IAM/mã hóa/signed URL → lifecycle của active, versions, replica, temp và dẫn xuất → backup/immutability/RPO-RTO → deletion ledger → restore cách ly và privacy reconciliation → quyền chủ thể và phản hồi đúng trạng thái → kiểm thử, bằng chứng và rà soát khi thay đổi**.

**Thông điệp cuối:** **Sao lưu tốt phải giúp khôi phục dữ liệu cần giữ, không làm sống lại dữ liệu đã được xóa hoặc hạn chế hợp lệ; xóa tốt phải kiểm soát cả bản hoạt động và vòng đời bản sao mà không phá những nghĩa vụ lưu giữ hoặc phục hồi chính đáng.** Quyền riêng tư trong object storage và backup được chứng minh bằng **chính sách đúng mục đích, giới hạn người truy cập, xử lý bản sao thực tế, khôi phục an toàn và bằng chứng kiểm chứng xuyên suốt vòng đời dữ liệu cá nhân**.
