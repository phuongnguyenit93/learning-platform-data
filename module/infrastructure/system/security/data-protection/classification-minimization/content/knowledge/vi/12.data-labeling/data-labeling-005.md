# Label trên object

## 1. Vì sao cần gắn nhãn ở cấp đối tượng?

Một nền tảng học trực tuyến có bucket lưu tài liệu và tệp do học viên tải lên. Cùng một bucket có thể chứa giáo trình đã công bố, bài nộp cá nhân, bảng điểm, giấy tờ xác minh chứng chỉ và bản xuất tạm để xử lý sự cố. Nếu tổ chức chỉ phân loại cả bucket là `INTERNAL`, một quy tắc chung sẽ không mô tả đúng nhu cầu: giáo trình cần công bố; bảng điểm phải giới hạn theo lớp; giấy tờ định danh cần phạm vi truy cập nghiêm ngặt hơn.

Ngược lại, nếu chỉ dựa vào tên file như `public-outline.pdf` hay `private-score.csv`, hệ thống dễ phân loại sai khi file bị đổi tên, sao chép hoặc thêm nội dung mới. Một tệp mang tên “public” vẫn có thể chứa số điện thoại trong metadata, comment hoặc trang bị ẩn.

**Label trên object (object-level labeling)** là việc gắn và quản lý **thuộc tính phân loại/quản trị dữ liệu** tại **một đối tượng cụ thể**, chẳng hạn tệp, blob, bản ghi, sự kiện, phiên bản tài liệu hoặc sản phẩm dữ liệu dẫn xuất. Nhãn mô tả cách tổ chức **đánh giá và phải xử lý** nội dung của đối tượng: mức nhạy cảm, loại dữ liệu, mục đích, người chịu trách nhiệm và các ràng buộc bảo vệ liên quan.

Nhãn phải dẫn tới những quyết định kiểm soát có thể kiểm chứng: đối tượng được lưu ở đâu, ai được đọc hoặc ghi, có được chia sẻ bên ngoài hay không, có cần masking, giữ đến bao giờ và xóa những bản sao nào. **Việc ghi một chuỗi `classification=RESTRICTED` vào metadata không tự động bảo vệ object**, trừ khi các điểm truy cập và quy trình vận hành thực sự sử dụng giá trị đó để thực thi chính sách.

Bài học thuộc chương **Label** trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`: *thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ; áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời*.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích label cấp object khác label của bucket, bảng, folder, field và chủ thể truy cập như thế nào.
2. Thiết kế schema label với mức phân loại, tag loại dữ liệu, owner, nguồn xác minh, trạng thái, phiên bản và điều kiện rà soát.
3. Phân biệt **label**, **metadata/tag**, **ACL**, **policy**, **mã hóa** và **retention**, tránh đánh đồng chúng.
4. Gắn nhãn tại thời điểm tạo object, nhập từ nguồn ngoài, sao chép, biến đổi, tổng hợp và xuất dữ liệu.
5. Dùng label làm đầu vào cho kiểm soát đọc, tải, chia sẻ, chỉnh sửa, tìm kiếm và xóa theo ngữ cảnh.
6. Phân tích những rủi ro như mất nhãn khi copy, thay nhãn trái phép, lệch phiên bản, scan false negative và label không được thực thi.
7. Kết hợp nhãn với minimization, purpose limitation, data lineage, retention và kiểm soát log/backup/test.
8. Xây dựng quy trình vận hành và bài kiểm thử cho một kho object chứa tài liệu học tập.

## 2. Object là gì trong bài toán phân loại?

Từ **object** không chỉ có nghĩa “một file trên object storage”. Nó là một đơn vị dữ liệu mà hệ thống **có thể nhận diện, cấp quyền, gắn thuộc tính và quản lý vòng đời**.

| Loại object | Ví dụ | Độ hạt gắn nhãn khả thi |
| --- | --- | --- |
| **Object storage blob** | `submissions/L-101/essay.pdf` | Object, object version, bộ sưu tập theo prefix |
| **File share document** | `Scores_2026.xlsx` | File, phiên bản; folder làm mặc định |
| **Database record** | Hồ sơ `learner_id=L-101` | Row/document, nhóm field hoặc cả dataset |
| **Event/message** | `certificate_issued`, `user_registered` | Event schema, từng message/payload khi cần |
| **Data product** | `monthly_completion_report` | Dataset, partition, artifact xuất bản |
| **Archive/package** | `verification_bundle.zip` | Gói và từng file bên trong nếu công cụ/quy trình hỗ trợ |
| **API response artifact** | PDF chứng chỉ được tạo theo yêu cầu | File được phát hành, phiên bản hoặc bản xuất |
| **Backup/snapshot** | Snapshot dữ liệu tiến độ học | Bản sao toàn khối, phạm vi chứa dữ liệu bên trong |

Hệ thống cần lựa chọn **độ hạt hợp lý**. Gắn nhãn một folder nhanh nhưng có thể che sự khác biệt giữa các file; gắn nhãn cho từng ô trong mọi spreadsheet có thể tạo chi phí lớn. Quy tắc thực dụng là: **phân loại ở độ hạt đủ để áp quyền, quản lý chia sẻ và retention đúng mục đích**, kết hợp biện pháp bảo vệ toàn vùng khi không thể tách nội dung.

### 2.1. Các đối tượng hỗn hợp

Một tài liệu có 12 trang giới thiệu khóa học và 1 trang bảng điểm cá nhân. Nếu không thể chia quyền hoặc phân phối riêng từng trang, **toàn object cần được xử lý tương xứng với phần nhạy cảm nhất**. Để công bố 12 trang đầu, hãy tạo một **object dẫn xuất** đã loại nội dung nhạy cảm thực sự, kiểm tra comment/metadata và gắn nhãn mới có bằng chứng.

Một file ZIP có tên vô hại cũng có thể chứa tài liệu `RESTRICTED`. Scan chỉ tên ZIP không đủ. Nếu không đọc được nội dung do mã hóa hoặc định dạng chưa hỗ trợ, phải đánh dấu trạng thái **chưa xác minh**, không mặc định `PUBLIC`.

### 2.2. Object ID khác đường dẫn

Đường dẫn hoặc tên file có thể thay đổi. Một hệ thống tốt nên sử dụng `object_id` ổn định (và `version_id` nếu cần) trong catalog để không nhầm object bị đổi tên với object mới. Cũng cần ghi `container_id`, đường dẫn hiện tại và mối liên hệ với bản gốc.

Đừng sử dụng chính đường dẫn chứa email, số định danh hoặc tên khách hàng làm nhãn bảo mật. Metadata và đường dẫn cũng có thể lộ thông tin riêng tư qua log, URL hoặc thông báo.

## 3. Label, tag, metadata, ACL và policy: năm lớp khác nhau

| Khái niệm | Vai trò | Ví dụ | Sai lầm thường gặp |
| --- | --- | --- | --- |
| **Classification label** | Thể hiện đánh giá về độ nhạy cảm/yêu cầu bảo vệ | `CONFIDENTIAL` | Coi nhãn là quyền truy cập tự động |
| **Data category tag** | Mô tả loại dữ liệu/nghĩa vụ | `personal_data`, `authentication_data` | Coi một tag là mức phân loại hoàn chỉnh |
| **Object metadata/tag kỹ thuật** | Nơi lưu thuộc tính hoặc tham chiếu | `label_id=LBL-827` | Tin rằng metadata không thể bị sửa hoặc luôn được giữ qua copy |
| **ACL/IAM/authorization** | Quyết định danh tính có được làm hành động không | Nhóm giảng viên được đọc bài nộp lớp mình | Coi một người có quyền đọc folder là được chia sẻ mọi file |
| **Policy và điểm thực thi** | Dùng nhãn, chủ thể, hành động, ngữ cảnh để quyết định | Chặn download `RESTRICTED` ra ngoài tổ chức | Ghi policy trên giấy nhưng API/CDN không kiểm tra |

Ngoài ra, **encryption** bảo vệ dữ liệu theo cơ chế mật mã; **retention/lifecycle** điều khiển thời gian giữ và xử lý sau hết hạn. Chúng có thể dùng label làm điều kiện nhưng không tự đồng nghĩa với label.

Ví dụ một object có:

```text
Object ID: obj-417
Label: CONFIDENTIAL
Category: personal_data, assessment_result
Owner: learning-operations
ACL: readers = assigned-instructors
Policy: external_public_link = denied
Retention: assessment-record-policy
```

Nếu URL tải trực tiếp bỏ qua bước authorization của ứng dụng, label và ACL ứng dụng không bảo đảm object đã được bảo vệ. Điểm thực thi phải bao phủ **mọi đường truy cập có thể sử dụng**, gồm object API, web frontend, link chia sẻ, CDN/preview và export.

### 3.1. Nhãn ở object khác nhãn ở container

Container (bucket, folder, bảng, workspace) có thể áp **nhãn mặc định** cho object mới. Nhưng nhãn mặc định không chứng minh mọi object bên trong đều có mức nhạy cảm giống nhau.

- Object mới chưa kiểm tra có thể nhận nhãn tạm `UNVERIFIED` cùng quyền hạn chế.
- Object chứa giấy tờ xác minh cần nhãn cao hơn default của folder.
- Object đã được phê duyệt công bố có thể có nhãn phù hợp với bản xuất cuối, trong khi bản nguồn chưa công bố vẫn hạn chế.
- Khi move object giữa container, **không được tự hạ nhãn** chỉ vì đích có default thấp hơn.

### 3.2. Nhãn ở field khác nhãn ở object

Một bảng `learners` có cột `email`, `course_id` và `progress`. Nếu có kiểm soát theo cột, mỗi field có thể mang category riêng. Nếu bảng xuất thành CSV chứa đủ các cột, bản CSV là object mới cần được đánh giá theo **nội dung thực tế được xuất**, không chỉ nhãn của `course_id`.

Phép tổng hợp tạo `course_id, month, completed_count` có thể giảm lượng dữ liệu cá nhân trong output, nhưng vẫn phải kiểm tra khả năng suy luận nhóm nhỏ và các quyền liên quan trước khi đổi mức bảo vệ.

## 4. Thiết kế taxonomy cho label cấp object

Một tổ chức có thể chọn bốn mức minh họa:

| Level | Ý nghĩa gợi ý | Ví dụ object | Hành động kiểm soát điển hình |
| --- | --- | --- | --- |
| `PUBLIC` | Đã được phê duyệt phát hành công khai | Giáo trình công bố và được làm sạch metadata | Công bố qua kênh chính thức; giữ quyền sửa hạn chế |
| `INTERNAL` | Phạm vi sử dụng nội bộ đã xác định | Bản nháp lịch đào tạo, quy trình vận hành | Tránh link public; cấp quyền nhóm cần thiết |
| `CONFIDENTIAL` | Thông tin cá nhân hoặc nghiệp vụ cần giới hạn | Danh sách học viên, bảng điểm, phiếu hỗ trợ | Người nhận cụ thể, kiểm tra mục đích, hạn chế export |
| `RESTRICTED` | Rủi ro lớn nếu bị lộ hoặc sửa sai, yêu cầu đặc biệt | Giấy tờ xác minh, bí mật xác thực, bằng chứng điều tra nhạy cảm | Kho và luồng được phê duyệt, quyền chặt, kiểm soát bản sao |

Tên level và biện pháp trên **không phải chuẩn pháp lý phổ quát**. Đơn vị phải phê duyệt taxonomy cùng định nghĩa, người có quyền hạ nhãn và các yêu cầu kỹ thuật tương ứng.

Nhãn đơn chiều đôi khi chưa đủ. Có thể gắn các tag bổ sung:

- **Loại dữ liệu:** `personal_data`, `student_assessment`, `credential_material`, `payment_record`.
- **Mục đích:** `course_delivery`, `certificate_verification`, `support_investigation`.
- **Bối cảnh chia sẻ:** `external_transfer_review_required`, `contract_limited`.
- **Trạng thái vòng đời:** `retention_hold`, `expires_on_event`, `deletion_pending`.
- **Tác động bảo mật:** `integrity_critical` cho điểm/chứng chỉ hoặc policy.

**Không lạm dụng tag như một cách thay thế đánh giá pháp lý.** Tag `personal_data` không tự trả lời hoạt động xử lý dựa trên căn cứ nào, và `retention_hold` không tự tạo nghĩa vụ giữ nếu thiếu chứng cứ và phê duyệt.

### 4.1. Quy tắc chọn nhãn khi có nhiều loại dữ liệu

Có thể áp dụng quy tắc khởi đầu: **mức bảo vệ không được thấp hơn mức cần thiết cho thành phần nhạy cảm nhất trong object**, khi không thể phân quyền hoặc phát hành riêng từng thành phần. Tuy nhiên, kết quả phân loại cuối còn phụ thuộc ngữ cảnh, khả năng ghép nối và quy tắc tổ chức.

Ví dụ, tệp chỉ có mã học viên và điểm số có thể vẫn là dữ liệu cá nhân nếu có thể liên kết mã với người; việc thay tên bằng ID giả không mặc nhiên làm tệp `PUBLIC`.

### 4.2. Khi hai nhãn hoặc quy tắc xung đột

Một object có nhãn `INTERNAL` từ thư mục nhưng scanner phát hiện dữ liệu chứng nhận định danh; hoặc owner đánh dấu `PUBLIC` trong khi retention policy xác nhận chứa thông tin cá nhân. Không được tự chọn mức thấp nhất.

Quy trình nên:

1. Đánh dấu `CONFLICT` hoặc `NEEDS_REVIEW`.
2. Giữ kiểm soát thận trọng theo chính sách tạm thời.
3. Ghi nguồn và bằng chứng của từng đánh giá.
4. Giao owner/đơn vị phân loại xem nội dung và mục đích.
5. Phê duyệt nhãn cuối và kiểm tra hiệu lực của quyền chia sẻ.

## 5. Schema label và nguồn bằng chứng

Label là một thuộc tính quản trị có vòng đời: **ai gắn, từ đâu, đã được xác minh chưa và áp dụng cho phiên bản nào?**

### 5.1. Mẫu record minh họa

```yaml
object:
  object_id: OBJ-2026-0417
  version_id: ver-3
  storage_ref: learning-submissions/2026/course-07/submission.pdf
  owner: learning-operations
  purpose_id: review_learner_submission
  classification:
    level: CONFIDENTIAL
    categories: [personal_data, learner_assessment]
    integrity_impact: HIGH
    status: OWNER_VERIFIED
    assigned_by: authorized_data_steward
    assigned_at: "2026-11-30"
    taxonomy_version: classification-policy-v2
    evidence_ref: review-case-417
  sharing:
    external_public_link: false
    permitted_roles: [assigned_instructor, authorized_learning_admin]
  retention:
    policy_ref: assessment-record-lifecycle
    trigger: assessment_finalized
  lineage:
    source_ref: learner-upload-417
    transformation: validated_ingest
  review_triggers:
    - content_updated
    - recipient_changed
    - owner_changed
    - policy_updated
    - retention_due
```

Đây là schema **giáo dục**, không phải định dạng riêng của một dịch vụ cloud. Các giá trị `HIGH`, `CONFIDENTIAL` và tên policy cần ánh xạ với taxonomy của tổ chức. `evidence_ref` trỏ tới bằng chứng có quyền thay vì chèn nguyên trang thông tin cá nhân vào catalog.

### 5.2. Những trường thường cần thiết

| Thuộc tính | Lý do |
| --- | --- |
| `object_id` và `version_id` | Gắn nhãn đúng đối tượng và phiên bản |
| `classification_level` | Mức xử lý chung |
| `data_categories` | Loại thông tin và nghĩa vụ |
| `owner`/`steward` | Ai chịu trách nhiệm về ý nghĩa và quyền |
| `purpose_id` | Vì sao object tồn tại và được sử dụng |
| `source`/`lineage_ref` | Dữ liệu đến từ đâu và dẫn xuất từ gì |
| `label_status` | Chưa biết, scanner gợi ý, owner xác nhận, chờ rà soát |
| `policy_version` | Nhãn được đánh giá theo taxonomy nào |
| `assigned_at`/`reviewed_at` | Thời gian và độ mới của quyết định |
| `retention_policy_ref` | Vòng đời và điều kiện xóa |
| `sharing_scope` | Phạm vi người nhận hoặc ranh giới |
| `integrity_impact` nếu cần | Tác động khi object bị sửa sai |

**Minimization cho chính metadata:** chỉ lưu thông tin cần để quản trị, không sao chép nội dung gốc, token, OTP, ảnh giấy tờ hay thông tin bí mật vào nhãn hoặc tag. Metadata có thể được trả cho các principal khác với quyền đọc content; không giả định metadata là kênh bí mật.

### 5.3. Label confidence không phải quyết định cuối

Quét tự động có thể nhận diện email, số định danh hoặc các cụm nhạy cảm trong nội dung, nhưng:

- **False positive:** văn bản giả lập hoặc chuỗi trùng mẫu bị gắn nhãn quá cao.
- **False negative:** ảnh scan, handwriting, audio, archive mã hóa hoặc định dạng lạ bị bỏ sót.
- **Sai ngữ cảnh:** số định danh thuộc dữ liệu kiểm thử hay hồ sơ người thật; nội dung đã công bố hay bản nháp có hạn?

Đề xuất label từ scanner nên có trạng thái và confidence, còn các object rủi ro cao hoặc chia sẻ ngoài cần owner review theo chính sách. Không coi `scanner_found_no_PII` là chứng cứ đã đủ để công bố.

## 6. Label được lưu ở đâu?

Có nhiều mô hình lưu và đồng bộ nhãn; chọn dựa trên khả năng của nền tảng và yêu cầu nhất quán.

### 6.1. Nhãn trong object metadata/tag

Object storage thường hỗ trợ các thuộc tính metadata hoặc tag gắn với object. Chúng hữu ích để lọc lifecycle, kiểm kê hoặc dùng làm một điều kiện trong chính sách nếu nền tảng hỗ trợ.

Rủi ro cần xét:

- Ai có quyền **sửa tag/metadata**? Thao tác cập nhật nhãn có thể cần quyền riêng với sửa nội dung.
- Tag có được giữ khi **copy, replicate, restore, rewrite hoặc tạo version mới** không? Phụ thuộc nền tảng và thao tác.
- Chính sách truy cập có thật sự dùng tag tại thời điểm ra quyết định hay chỉ hiển thị trong console?
- Metadata có bị lộ qua API/listing/log hoặc xuất sang dịch vụ phụ trợ không?
- Có giới hạn về số tag, độ dài, cách đặt tên hay độ trễ khi cập nhật không?

Không tự giả định mọi sản phẩm cloud có cùng khả năng điều khiển truy cập bằng object tag. Khi dùng một nhà cung cấp cụ thể, phải kiểm tra tài liệu sản phẩm, giới hạn API và cơ chế policy thật sự hỗ trợ.

### 6.2. Nhãn trong catalog/metadata service riêng

Một catalog quản lý `object_id → classification` giúp kết nối nhiều storage và policy, lưu lịch sử phê duyệt, owner, purpose và lineage. Tuy nhiên nó tạo rủi ro **lệch trạng thái**:

- Object được upload thành công nhưng catalog chưa gắn nhãn.
- File bị sao chép hoặc đổi version nhưng label vẫn trỏ tới bản cũ.
- Policy engine không đọc được catalog hoặc cache nhãn đã lỗi thời.
- Object bị xóa nhưng catalog vẫn giữ tham chiếu; ngược lại catalog bị xóa trong khi object còn tồn tại.

Khi quyết định cấp quyền phụ thuộc nhãn, cần thiết kế **quy tắc khi nhãn vắng mặt/lỗi thời**. Đối với tài sản nhạy cảm, không nên tự cấp truy cập rộng chỉ vì catalog đang lỗi.

### 6.3. Nhãn trong nội dung hoặc định dạng tài liệu

Một số tài liệu có nhãn hiển thị, watermark hoặc thuộc tính nhúng. Điều này hữu ích khi tệp được tải xuống hoặc di chuyển, nhưng:

- Watermark có thể bị sửa hoặc xóa.
- Nhãn nhúng không chắc được mọi ứng dụng đọc và thực thi.
- Bản chuyển định dạng có thể làm mất nhãn.
- Một nhãn nhìn thấy bằng mắt không phải bằng chứng có đủ authorization.

Nên kết hợp nhãn có thể đọc bởi máy và **các chính sách thực thi tại kho/cổng chia sẻ**, thay vì chỉ dựa vào dòng chữ “Confidential” trên trang đầu.

### 6.4. Kết hợp các nguồn nhãn

Một thiết kế phổ biến là **catalog có thẩm quyền**, cùng một số tag/metadata trên object để hỗ trợ enforcement hoặc tìm kiếm. Khi áp dụng phải định nghĩa:

- Nguồn nào là **source of truth** của label?
- Ai được cập nhật, quy trình phê duyệt và version?
- Khi hai nguồn xung đột sẽ áp quyền gì?
- Có cơ chế reconcile, kiểm tra định kỳ và xử lý stale cache không?
- Làm sao bảo đảm label ứng với đúng content version?

Không nên đặt một trường boolean `isPublic` trên API do client gửi rồi coi đó là quyết định phân loại đã được phê duyệt.

## 7. Khi nào gắn nhãn và cập nhật nhãn?

### 7.1. Lúc ingest hoặc tạo object

Đối với dữ liệu tải lên từ người dùng:

1. **Xác minh chủ thể và mục đích upload**; xác định kiểu file cho phép.
2. Tạo object trong **vùng tiếp nhận chưa công khai**.
3. Gắn metadata nguồn, owner, mục đích và trạng thái `UNVERIFIED`.
4. Kiểm tra file theo chính sách: định dạng, giới hạn kích thước, nội dung nhạy cảm và mối đe dọa kỹ thuật bằng công cụ phù hợp.
5. Xác định nhãn từ category, nguồn, nội dung và review khi cần.
6. Chỉ đưa object vào nơi phục vụ hoặc cấp link sau khi **policy cho phép**.
7. Ghi event và bằng chứng kiểm tra đủ cho truy vết, tránh lưu nội dung không cần vào log.

Phải tránh **khoảng trống giữa upload và label**: nếu file vừa upload đã được public trong khi scanner còn chạy, việc gắn nhãn sau đó có thể quá muộn.

### 7.2. Sơ đồ vòng đời nhãn

```mermaid
flowchart TD
    A["Object mới / bản nhập"] --> B["Quarantine: UNVERIFIED"]
    B --> C["Quét nội dung và đọc metadata có quyền"]
    C --> D{"Đủ căn cứ phân loại?"}
    D -->|"Chưa"| R["NEEDS_REVIEW; giới hạn quyền"]
    D -->|"Có"| E["Gán level, categories, purpose, owner"]
    R --> E
    E --> F["Policy check và xuất bản trong phạm vi phù hợp"]
    F --> G["Giám sát content, ACL, bản sao, retention"]
    G --> H{"Có thay đổi ảnh hưởng nhãn?"}
    H -->|"Có"| C
    H -->|"Không"| I{"Hết mục đích/retention?"}
    I -->|"Chưa"| G
    I -->|"Có"| J["Xóa, hạn chế hoặc xử lý ngoại lệ đúng quy trình"]
```

Sơ đồ minh họa một pipeline; hệ thống thực tế có thể sử dụng scan bất đồng bộ, job theo lô hoặc reviewer. Điều quan trọng là **quyền và khả năng chia sẻ vẫn được giới hạn trước khi trạng thái nhãn được xác minh**.

### 7.3. Khi object thay đổi nội dung

Nếu sửa `scores.xlsx` để thêm một sheet thông tin định danh, nhãn cũ có thể không còn đủ. Cần phát hiện content/version change và đánh giá lại. Không được chỉ cập nhật `modified_at` rồi giữ nguyên label vô thời hạn khi nội dung hoặc mục đích đã đổi.

Với hệ thống versioning, mỗi version có thể có nội dung và nhãn khác nhau. Một phiên bản hiện tại đã được làm sạch không đồng nghĩa các phiên bản cũ chứa dữ liệu nhạy cảm đã biến mất.

### 7.4. Khi người nhận hoặc mục đích thay đổi

Nếu một tệp chỉ phục vụ giảng viên nay được gửi cho nhà kiểm định, cần đánh giá **mục đích và data contract mới**. Không phải cứ label `CONFIDENTIAL` là cấm mọi xử lý có mục đích; phải kiểm tra người nhận, phạm vi trường/trang cần, thỏa thuận và rủi ro.

Nếu bên nhận chỉ cần thống kê, việc tạo bản dẫn xuất đã tổng hợp có thể giảm dữ liệu truyền và thay đổi nhãn được đánh giá cho **bản dẫn xuất**, không hạ nhãn của bản gốc.

## 8. Lan truyền nhãn qua copy, transform và lineage

### 8.1. Không được mất nhãn trên đường dữ liệu

Một object có thể được:

- Copy sang bucket hoặc folder khác.
- Đồng bộ sang kho phân tích, search index hoặc CDN.
- Chuyển định dạng PDF → ảnh, CSV → Excel.
- Đóng gói vào ZIP hoặc tạo bản preview/thumbnail/OCR.
- Lọc cột, masking, pseudonymization hoặc aggregate.
- Export cho bên thứ ba hoặc nhân viên tải xuống.

Mỗi thao tác có thể tạo **object mới** với owner, quyền, retention và khả năng nhận diện khác nhau. Data lineage nên ghi `derived_from` hoặc `copied_from`, transform và phiên bản nguồn.

### 8.2. Ma trận quy tắc lan truyền

| Hành động | Quy tắc khởi đầu | Điều phải kiểm tra |
| --- | --- | --- |
| Copy nguyên byte | Giữ cùng nghĩa vụ bảo vệ/nhãn phù hợp | Quyền và thời hạn ở đích, có giữ metadata/tag không |
| Move không đổi nội dung | Không tự hạ nhãn theo folder đích | Ranh giới, quyền kế thừa, URL/link cũ |
| Ghép nhiều nguồn | Đánh giá phần nhạy cảm nhất và rủi ro ghép nối | Có xuất hiện thông tin định danh/suy luận mới không |
| Tách tệp | Xác định nhãn riêng cho từng phần sau khi tách | Object con còn chứa dữ liệu nhạy cảm ngầm không |
| Masking/redaction | Giữ nhãn gốc, đánh giá lại bản dẫn xuất | Có loại nội dung thật hay chỉ che hiển thị |
| Tokenization/pseudonymization | Không tự mặc định là công khai | Khả năng liên kết với kho ánh xạ/nguồn khác |
| Aggregation | Đánh giá theo nhóm, độ hạt, khả năng suy luận | Nhóm nhỏ, truy vấn liên tiếp và metadata |
| Backup/restore | Bảo toàn nghĩa vụ/metadata theo quy trình | Trạng thái label, quyền, xóa và hold sau snapshot |

Một quy tắc “lấy nhãn cao nhất trong nguồn” là **mặc định bảo thủ hữu ích khi chưa đánh giá biến đổi**, nhưng chưa phải quyết định cuối cho mọi dữ liệu tổng hợp. Việc giảm nhãn cần dựa trên kết quả biến đổi thực tế và phê duyệt phù hợp.

### 8.3. Sơ đồ hai luồng sản phẩm dữ liệu

```mermaid
flowchart LR
    RAW[("Learner records<br/>CONFIDENTIAL")]
    DOC["Xuất hồ sơ từng học viên"]
    MIN["Tổng hợp, loại định danh"]
    FILE[("Review bundle<br/>cần bảo vệ theo mục đích")]
    AGG[("Course counts<br/>nhãn đánh giá riêng")]
    BI["Dashboard có quyền"]
    RAW -->|"bản ghi cá nhân"| DOC
    DOC -->|"chỉ tài liệu cần thiết"| FILE
    RAW -->|"xử lý trong vùng tin cậy"| MIN
    MIN -->|"course_id, month, count"| AGG
    AGG --> BI
```

**Hai câu hỏi độc lập:** output có còn thông tin nhận diện/nhạy cảm không? Và output có thể bị **sửa sai** gây hậu quả gì? Một bảng tổng hợp có thể có confidentiality thấp hơn nguồn nhưng integrity impact cao nếu dùng để phân bổ ngân sách hoặc công bố thành tích.

### 8.4. Rủi ro của bản sao chưa được catalog

Một job `COPY object` có thể tạo bản không mang tag, hoặc nhân viên tải tệp sang thiết bị ngoài quản lý. Nhãn của object gốc **không kiểm soát phép sao chép đã xảy ra** nếu đích không đọc/enforce nhãn. Do đó phải kết hợp:

- Hạn chế người được xuất/chuyển.
- Kiểm soát link tải, vùng nhận và quyền.
- Ghi lineage/copy event khi có thể.
- Quản lý backup, bản xuất, test và phía bên nhận.
- Quy trình xử lý khi nhãn bị mất trong lúc chuyển đổi.

## 9. Thực thi quyền dựa trên nhãn object

### 9.1. ABAC và policy theo thuộc tính

**Attribute-Based Access Control (ABAC)** có thể dùng:

- Thuộc tính **chủ thể:** vai trò, đơn vị, tenant, nhóm nhiệm vụ, tình trạng xác thực.
- Thuộc tính **object:** nhãn, category, owner, tenant, purpose, trạng thái.
- Thuộc tính **hành động:** read, edit, export, share, delete, relabel.
- Thuộc tính **ngữ cảnh:** ranh giới mạng, thiết bị, phương thức xác thực, thời điểm, loại người nhận.

Quy tắc khái niệm:

```text
ALLOW READ if
  subject.authenticated
  AND subject.assignedCourse contains object.courseId
  AND object.classification <= subject.approvedClearance
  AND purposePermits(subject.requestPurpose, object.purpose)
  AND object.status == VERIFIED
  AND contextMeetsRequirements(subject, object, action)
otherwise DENY or REQUIRE_REVIEW
```

Phép so sánh `<=` chỉ minh họa thứ tự level nếu tổ chức định nghĩa quan hệ thứ tự phù hợp; không đủ cho các tag có yêu cầu đặc biệt hoặc các compartment. **Có clearance cao không đồng nghĩa có mục đích hợp lệ hoặc quyền đọc mọi học viên**.

### 9.2. Kiểm soát trên mọi đường truy cập

Mô hình tốt cần xét:

| Đường truy cập | Điều phải thực thi |
| --- | --- |
| API đọc object | Xác thực, phân quyền theo owner/tenant, nhãn và mục đích |
| Tải file trực tiếp | Không phát URL truy cập rộng trước kiểm tra; giới hạn phạm vi và hạn |
| List/search | Không để lộ tên file, path hoặc snippet không được xem |
| Preview/thumbnail | Áp quyền tương đương với nguồn; kiểm tra cache |
| Copy/export | Xem xét người nhận, nơi đích, trường cần, nhãn và retention |
| Update/replace | Kiểm tra quyền ghi và tái phân loại khi nội dung đổi |
| Delete/change retention | Quyền thích hợp, nghĩa vụ và hold |
| Relabel | Phê duyệt khác nhau cho nâng/hạ nhãn, audit và điều kiện |

**Label không thay authorization trên từng tài nguyên.** Một giảng viên được phép xem file `CONFIDENTIAL` của lớp phụ trách nhưng không tự được xem file cùng nhãn của lớp khác.

### 9.3. Link chia sẻ và presigned URL

Một link hoặc URL được ký trước có thể mang quyền truy cập trong thời hạn cụ thể. Việc người gọi đã qua kiểm tra khi **tạo link** không bảo đảm mọi lần sử dụng sau đều có thể kiểm tra lại trạng thái nhãn/ACL; tùy nền tảng, link có thể hoạt động đến khi hết hạn hoặc bị thu hồi bằng cơ chế được hỗ trợ.

Với dữ liệu nhạy cảm, cần cân nhắc:

- Người nhận có được định danh hoặc ràng buộc phù hợp không?
- Link có hạn đủ ngắn, scope object/action cụ thể không?
- Có nguy cơ link lọt qua URL log, referrer, email hoặc hệ thống hỗ trợ không?
- Nếu nhãn tăng hoặc quyền bị thu hồi, link cũ có còn sử dụng được không?
- Bản đã tải/download có thể bị sao chép tiếp ngoài kiểm soát không?

Không phát link công khai dài hạn cho object `RESTRICTED` chỉ vì tên tệp khó đoán.

## 10. Label integrity: bảo vệ chính bản ghi phân loại

Nếu nhãn quyết định quyền và việc chia sẻ, **đổi nhãn trái phép** có thể là một cuộc tấn công vào hệ thống bảo vệ dữ liệu.

### 10.1. Những rủi ro phổ biến

- Kẻ có quyền upload tự gửi `classification=PUBLIC` và ứng dụng tin ngay.
- Worker xử lý thiếu nhãn rồi hệ thống mặc định cho tải.
- Một bản copy được gắn tag thấp hơn nguồn.
- Nhãn trong catalog đã thay nhưng cache policy vẫn giữ giá trị cũ.
- Có thể sửa tag đối tượng mà không có quyền thay chính sách dữ liệu.
- Một file được sửa nội dung sau khi quét nhưng giữ kết quả scan của phiên bản trước.
- Quy trình giảm nhãn bỏ qua owner và audit.

**Dữ liệu điều khiển chính sách cũng cần integrity cao.** Mọi thao tác gắn/sửa/hạ nhãn phải được kiểm soát theo danh tính, trách nhiệm và trạng thái.

### 10.2. Tách các quyền

| Hành động | Ví dụ quyền được phân công |
| --- | --- |
| Tạo object | Người dùng/ứng dụng trong phạm vi upload |
| Gắn nhãn ban đầu | Ingestion service theo rule hoặc steward |
| Gợi ý nhãn | Scanner trong vùng được quản lý |
| Xác minh nhãn | Data owner/steward được ủy quyền |
| Tăng mức bảo vệ | Có thể tự động khi có bằng chứng rủi ro, theo policy |
| Hạ mức bảo vệ | Quy trình phê duyệt và kiểm chứng phù hợp |
| Chia sẻ ngoài | Quyết định riêng theo label, purpose và recipient |
| Xóa hoặc đặt hold | Owner/hệ thống được ủy quyền, có ràng buộc nghĩa vụ |

Phân tách trách nhiệm cụ thể tùy quy mô tổ chức, nhưng việc người dùng **tự gắn nhãn thấp rồi tự xuất ra ngoài** là đường tắt nguy hiểm.

### 10.3. Gắn nhãn và nội dung phải cùng phiên bản

Để tránh race condition:

1. Ghi object mới vào vùng chưa được phục vụ hoặc ở trạng thái `PENDING`.
2. Lấy identifier/version hoặc content digest do hệ thống quản lý.
3. Quét và đánh giá **đúng phiên bản đó**.
4. Ghi label với reference đến version, ghi nguồn và timestamp.
5. Trước khi phát hành, xác nhận phiên bản hiện tại vẫn tương ứng với phiên bản đã quét.
6. Khi nội dung đổi, đánh dấu lại và đánh giá cần quét lại.

Một content hash có thể hỗ trợ phát hiện thay đổi nếu được lưu và đối chiếu với nguồn tin cậy, nhưng **không chứng minh nội dung ban đầu chính xác hoặc được phép chia sẻ**.

## 11. Object storage: mẫu kỹ thuật và chính sách minh họa

Các hệ thống object storage thường có những thuộc tính như bucket/container, object key, version/ETag, metadata/tag, encryption settings và lifecycle rules. Semantics cụ thể khác nhau giữa nhà cung cấp.

### 11.1. Mẫu kiến trúc ingest

```mermaid
flowchart LR
    USER["Người nộp tài liệu"] --> API["Upload API / auth"]
    API --> Q[("Quarantine storage")]
    Q --> SCAN["Scan nội dung & kiểm tra loại dữ liệu"]
    SCAN --> CAT[("Label catalog")]
    CAT --> OWNER["Owner review nếu cần"]
    OWNER --> GATE["Policy decision / publish gate"]
    SCAN --> GATE
    GATE -->|"Chỉ sau khi được duyệt"| STORE[("Managed object store")]
    STORE --> READ["Download/preview gateway"]
    READ --> USER2["Người nhận được phân quyền"]
    GATE --> AUDIT[("Audit không chứa payload nhạy cảm")]
```

Quarantine không nên là bucket public; scanner là một workload có quyền tối thiểu, chỉ xử lý file trong phạm vi. Tài liệu có thể cần kiểm tra nội dung độc hại (malware) **bên cạnh** phân loại nhạy cảm; hai mục tiêu là khác nhau.

### 11.2. Pseudocode gắn nhãn và xuất bản

```text
function ingestObject(upload, actor, declaredPurpose):
    assertAuthorizedToUpload(actor, declaredPurpose)
    candidate = quarantine.put(
        bytes=upload.stream,
        immutableReference=true,
        initialState="UNVERIFIED"
    )
    result = scanner.classify(candidate.versionId)
    label = buildLabel(
        source=candidate,
        purpose=declaredPurpose,
        categories=result.categories,
        confidence=result.confidence,
        verified=false
    )
    catalog.save(label)

    if needsOwnerReview(label) or result.inconclusive:
        return PENDING_REVIEW

    approved = policyApproveLabelAndPublish(actor, label)
    if not approved:
        return DENIED

    if candidate.currentVersionId != label.versionId:
        return RECLASSIFICATION_REQUIRED

    publishWithConstraints(candidate, label)
    auditWithoutSensitivePayload(candidate.id, label.id, "PUBLISHED")
    return PUBLISHED
```

Đây là **pseudocode mô tả nguyên tắc**, chưa xử lý đầy đủ giao dịch phân tán, lỗi mạng, retry, scan malware, callback bất đồng bộ hoặc quản lý phiên bản cụ thể của vendor. Khi triển khai phải có cơ chế chống race, idempotency và đối soát object/catalog.

### 11.3. Ví dụ interface Java cho quyết định cấp quyền

```java
import java.util.Set;

enum Classification {
    PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED
}

enum DataAction {
    READ, WRITE, EXPORT, SHARE, DELETE, RELABEL
}

record DataObjectLabel(
        String objectId,
        String versionId,
        Classification classification,
        Set<String> categories,
        String purposeId,
        String ownerId,
        boolean verified
) {}

record AccessContext(
        String actorId,
        String tenantId,
        String requestedPurpose,
        String recipientId
) {}

interface ObjectPolicy {
    boolean allows(
            DataObjectLabel label,
            DataAction action,
            AccessContext context
    );
}
```

Interface cố ý không chứa `allows` implementation vì việc cấp quyền không thể suy ra từ enum level đơn thuần. Thực thi thật cần kiểm tra identity/tenant, quyền thao tác, người nhận, purpose, tag hạn chế, hiệu lực quyết định và khả năng revoke; mọi trường hợp thiếu dữ liệu quan trọng cần được xử lý an toàn theo policy.

### 11.4. Lưu label trong database

Khi catalog là nguồn có thẩm quyền, một bảng có thể lưu lịch sử:

```sql
CREATE TABLE object_labels (
    object_id VARCHAR(200) NOT NULL,
    version_id VARCHAR(200) NOT NULL,
    policy_version VARCHAR(80) NOT NULL,
    classification VARCHAR(30) NOT NULL,
    purpose_id VARCHAR(120) NOT NULL,
    label_state VARCHAR(30) NOT NULL,
    reviewed_by VARCHAR(120),
    reviewed_at TIMESTAMP,
    PRIMARY KEY (object_id, version_id)
);
```

Đây chỉ là schema tối giản để minh họa quan hệ phiên bản. Cần thêm owner, category, audit/version, ràng buộc giá trị, quyền row, trạng thái giữ/xóa và metadata khác nếu hệ thống đòi hỏi; `reviewed_by` phải được xác thực từ ngữ cảnh đáng tin, không lấy trực tiếp từ request của người upload.

Không dùng table label như một bản dump nội dung của tệp. Catalog cần được bảo vệ confidentiality và integrity, có quy tắc lưu giữ riêng.

## 12. Minimization trước và sau khi gắn nhãn

### 12.1. Nhãn không hợp thức hóa dữ liệu thu thập thừa

Giả sử công cụ phân tích chỉ cần số người hoàn thành từng khóa. Việc dán `RESTRICTED` lên một file chứa email, ngày sinh, điểm, IP và toàn bộ câu trả lời của người học **không giải thích vì sao file ấy cần tồn tại**.

Cần đặt câu hỏi từ đầu:

- Có cần export toàn bộ bảng hay có thể tính ở nguồn?
- Người nhận cần số liệu tổng hợp hay hồ sơ từng người?
- Có cần giữ email và định danh lâu sau khi báo cáo hoàn tất không?
- Có thể chỉ dùng trạng thái xác minh thay cho ảnh giấy tờ?
- File tạm có được xóa khi hoàn thành một tác vụ không?

Label bảo vệ dữ liệu còn cần thiết; **minimization giảm dữ liệu không cần được tạo, chuyển và lưu**.

### 12.2. Tạo object riêng theo mục đích

| Mục đích | Object được tạo | Dữ liệu không nên đưa vào |
| --- | --- | --- |
| Phát hành giáo trình | PDF đã duyệt, chỉ nội dung công khai | Bình luận nội bộ, thông tin học viên |
| Giảng viên chấm bài | File bài nộp và rubric phù hợp quyền | Hồ sơ định danh/hoạt động ngoài nhiệm vụ |
| Dashboard khóa học | Số đếm theo khóa/kỳ | Email, số điện thoại, nội dung bài làm |
| Xác minh chứng chỉ | Bộ hồ sơ tối thiểu theo yêu cầu đã đánh giá | Toàn bộ lịch sử học hoặc metadata không liên quan |
| Hỗ trợ lỗi upload | Mã yêu cầu, mã lỗi, trạng thái xử lý | Nội dung tệp và bí mật trong log không cần |

Việc **tách object theo purpose** giúp gắn nhãn và retention khác nhau mà không phải cấp quyền rộng cho một gói dữ liệu hỗn hợp.

### 12.3. Masking/redaction và nhãn của bản xuất

Một file PDF chứa thông tin liên hệ có thể được tạo bản xem chỉ còn vài chữ số cuối. Nhưng nếu văn bản gốc vẫn nằm trong text layer, bản xuất chưa được redacted thực sự. Cần kiểm tra file cuối cùng về:

1. Nội dung hiển thị.
2. Văn bản có thể select/search/copy.
3. Comment, change history, attachment, form field và metadata.
4. Bản preview và chỉ mục tìm kiếm sau phát hành.
5. Khả năng ghép với dữ liệu khác để tái nhận diện.

Chỉ sau khi kiểm chứng kết quả biến đổi mới đánh giá lại nhãn của **object mới**; object gốc vẫn giữ nghĩa vụ bảo vệ.

## 13. Retention và xóa ở cấp object

### 13.1. Nhãn và thời hạn lưu là hai thuộc tính khác nhau

Hai file cùng `CONFIDENTIAL` có thể có retention khác nhau: file xuất tạm để đối soát và hồ sơ học tập được lưu theo nghĩa vụ cụ thể. Không thể suy ra “tất cả CONFIDENTIAL giữ 3 năm” từ nhãn nếu chính sách chưa đánh giá mục đích và nghĩa vụ.

Một hồ sơ vòng đời cần:

- `retention_policy_ref` và chủ thể chịu trách nhiệm.
- **Sự kiện bắt đầu tính hạn:** tạo tệp, hoàn thành khóa, đóng đơn, kết thúc hợp đồng...
- Điều kiện **hết hạn**, sự kiện xóa/ẩn danh hóa hoặc chuyển kho.
- Ngoại lệ có thẩm quyền và mốc rà soát như hold.
- Các bản sao/phiên bản/preview/backup có liên quan.

### 13.2. Object versioning và delete marker

Khi nền tảng có versioning, “xóa file hiện tại” có thể chỉ tạo trạng thái không còn hiện ở danh sách hoặc thêm delete marker; các version cũ vẫn tồn tại theo cấu hình. Thùng rác, snapshot và backup cũng có thể giữ dữ liệu cũ.

Đối với yêu cầu xóa hợp lệ, cần kiểm tra **cách nền tảng thực sự xóa từng phiên bản**, điều kiện object lock/hold, retention và quyền của người thực thi. Không tuyên bố dữ liệu đã biến mất khỏi mọi bản sao nếu chỉ đổi trạng thái object hiện tại.

### 13.3. Hold và quyết định ngoại lệ

Một object có thể bị giữ để phục vụ vụ việc hoặc nghĩa vụ có căn cứ. Việc gắn tag `legal_hold` chưa tự chứng minh căn cứ; cần hồ sơ lý do, phạm vi bản ghi, người có thẩm quyền, thời điểm rà soát và điều kiện kết thúc.

Không tự đặt `never_delete=true` cho mọi file vì “có thể cần”. Khi hold hết hiệu lực, phải đánh giá retention còn lại và xử lý các phiên bản/bản sao liên quan.

### 13.4. Xóa object không chỉ là xóa byte trong kho chính

```mermaid
flowchart TD
    REQ["Hết retention / yêu cầu xóa hợp lệ"]
    CHECK["Xác định căn cứ, object_id, version"]
    LINEAGE["Truy vết các bản sao và đích dẫn xuất"]
    PRIMARY["Object gốc và các version"]
    DERIVED["Preview, search, export, cache"]
    REMOTE["Guest, đối tác, bản đã chuyển"]
    BACKUP["Snapshot và backup"]
    VERIFY["Đối chiếu trạng thái thực tế và bằng chứng"]
    REQ --> CHECK --> LINEAGE
    LINEAGE --> PRIMARY --> VERIFY
    LINEAGE --> DERIVED --> VERIFY
    LINEAGE --> REMOTE --> VERIFY
    LINEAGE --> BACKUP --> VERIFY
```

Đối với bản đã tải xuống hoặc gửi ra ngoài, khả năng xử lý tùy thỏa thuận, nghĩa vụ và quyền kiểm soát thực tế. Với backup không thể sửa từng bản ghi, cần cơ chế hết hạn và xử lý các yêu cầu xóa/thu hồi khi khôi phục. **Báo cáo trạng thái phải trung thực**, không coi việc đóng ticket là bằng chứng mọi bản sao đã được xóa.

## 14. Log, index, backup và môi trường kiểm thử

### 14.1. Những bản sao mang nội dung hoặc dấu vết dữ liệu

| Nơi | Dữ liệu có thể bị giữ | Câu hỏi cần kiểm tra |
| --- | --- | --- |
| Application log | Object ID, path, requester, đôi khi URL/token hoặc nội dung | Có log thừa secret/payload không? |
| Audit | Ai thay nhãn, sửa quyền, xuất và xóa object | Có được bảo vệ khỏi sửa/xóa trái phép? |
| Search index | OCR, snippet, tên file, văn bản nhúng | Khi label/ACL đổi, quyền tìm kiếm cập nhật không? |
| Preview/thumbnail | Ảnh trang đầu hoặc nội dung rút gọn | Có rò hình/PII dù nguồn đã hạn chế không? |
| Cache/CDN | Nội dung đã được phục vụ trước đây | Có thể vô hiệu khi quyền/nhãn thay đổi không? |
| Version history | Nội dung các phiên bản cũ | Ai có quyền xem/khôi phục, giữ bao lâu? |
| Backup/replica | Object và metadata theo snapshot | Nhãn, hold, thu hồi và xóa sau restore thế nào? |
| Test/dev | Bản copy production hoặc tài liệu minh họa | Có thể thay bằng synthetic data không? |
| Third-party scan/OCR | Nội dung gửi để phân loại | Nhà cung cấp giữ gì và có dùng lại không? |

### 14.2. Nhật ký có cấu trúc, không ghi dữ liệu gốc

Không nên log toàn bộ object metadata nếu chứa URL ký sẵn, credential, thông tin cá nhân hoặc đường dẫn nhạy cảm. Một sự kiện audit có thể là:

```json
{
  "eventType": "object_label_changed",
  "objectId": "OBJ-2026-0417",
  "versionId": "ver-3",
  "previousLevel": "CONFIDENTIAL",
  "newLevel": "RESTRICTED",
  "actorRef": "authorized-steward-ref",
  "decisionRef": "review-case-417",
  "outcome": "approved",
  "requestId": "req-987"
}
```

Ví dụ không có timestamp để tránh ngụ ý định dạng cố định; hệ thống thật cần timestamp có kiểm soát, nguồn sự kiện và các thông tin audit đủ để điều tra. Các tham chiếu vẫn có thể là dữ liệu cần bảo vệ khi liên kết được với người dùng. Log phải có retention riêng và quyền truy cập phù hợp.

### 14.3. Khi restore từ bản sao cũ

Backup được tạo trước khi một object bị hạ quyền, thu hồi link, thay nhãn hoặc xóa có thể mang trạng thái cũ. Sau restore phải đối chiếu:

1. Object ID và version với catalog có thẩm quyền.
2. Các lần nâng/hạ nhãn, thay owner và quyền.
3. Các sự kiện hết hạn, yêu cầu xóa/hold và chính sách mới.
4. Link chia sẻ hoặc token đã bị thu hồi.
5. Search index/preview có cần xây lại và áp quyền lại không.

Không đưa bản restore chưa đối soát vào vùng phục vụ rộng. Việc có checksum hợp lệ chỉ giúp kiểm chứng nội dung so với mốc tin cậy, **không chứng minh bản sao đã phù hợp trạng thái bảo mật hiện tại**.

### 14.4. Phân loại trong test

Nếu file test được tạo từ dữ liệu thật, nhãn và nghĩa vụ của dữ liệu nguồn không tự biến mất khi đặt trong folder `test`. Ưu tiên dữ liệu tổng hợp giả lập cho các bài kiểm tra phân loại và luồng quyền.

Nếu cần dùng mẫu thật để kiểm tra chức năng đặc biệt, phải có mục đích, phạm vi, phê duyệt/điều kiện áp dụng, xử lý giảm dữ liệu, môi trường an toàn và hạn lưu. Tránh copy toàn bộ bucket production sang máy phát triển chỉ để kiểm tra object labeling.

## 15. Tình huống xuyên suốt: bucket tài liệu của nền tảng học

### 15.1. Bối cảnh

Một nền tảng lưu các object sau:

| Object | Nguồn và mục đích | Bối cảnh dữ liệu |
| --- | --- | --- |
| `courses/C07/overview.pdf` | Giáo trình phát hành | Có thể công khai sau rà soát |
| `courses/C07/draft-exam.docx` | Đề thi chưa công bố | Nội dung cần bảo vệ integrity/confidentiality |
| `submissions/C07/L101/answer.pdf` | Bài nộp riêng của học viên | Có thông tin cá nhân và nội dung bài làm |
| `grades/C07/scores.xlsx` | Bảng điểm nội bộ | Dữ liệu đánh giá cá nhân, có thể có sheet ẩn |
| `certificates/L101/verification.zip` | Tài liệu xác minh chứng chỉ | Có thể chứa dữ liệu định danh nhạy cảm |
| `exports/monthly-report.csv` | Báo cáo hoàn thành | Có thể chỉ cần số liệu tổng hợp |
| `debug/failed-upload.zip` | Gói phục vụ điều tra lỗi | Có nguy cơ chứa payload hoặc token |

Ứng dụng muốn tạo URL tải để giảng viên chấm bài; nhóm marketing muốn phát giáo trình công khai; nhà kiểm định cần kết quả tổng hợp; SRE cần điều tra lỗi tải lên. Các mục đích khác nhau **không được dùng chung chính sách “bucket có quyền đọc”**.

### 15.2. Đánh giá label đề xuất

| Object | Label tham khảo | Người nhận hợp lý | Những gì cần kiểm chứng |
| --- | --- | --- | --- |
| `overview.pdf` | `PUBLIC` sau phê duyệt | Người đọc khóa học | Không còn comment/metadata nội bộ, đúng version |
| `draft-exam.docx` | `INTERNAL` hoặc cao hơn | Nhóm soạn đề | Không có link public, hạn chế sửa |
| `answer.pdf` | `CONFIDENTIAL`, `personal_data` | Học viên nộp bài và giảng viên được phân công | Scope theo learner/course, version và retention |
| `scores.xlsx` | `CONFIDENTIAL`, `assessment_result`, `integrity_critical` | Người phụ trách lớp | Sheet ẩn, export thừa, audit thay điểm |
| `verification.zip` | `RESTRICTED` khi xác minh có dữ liệu tương ứng | Nhóm xác minh có quyền | Nội dung archive, hạn lưu, bản scan, đối tác |
| `monthly-report.csv` | Đánh giá riêng sau tổng hợp | Người phân tích được phép | Nhóm nhỏ, khả năng suy luận, số liệu đúng |
| `failed-upload.zip` | `NEEDS_REVIEW` cho đến khi xác minh | SRE theo ticket | Secret/token trong log, giới hạn thời gian |

Các nhãn trên là kết quả **dự kiến để luyện đánh giá**, không thay thế kiểm tra file thật. `overview.pdf` không trở thành PUBLIC chỉ vì path có chữ `courses`. `monthly-report.csv` không mặc nhiên vô danh vì có cột `count`.

### 15.3. Thiết kế quy tắc truy cập

**Bài nộp:** một học viên chỉ xem bài của họ; giảng viên được chỉ định xem bài lớp phụ trách. Cùng nhãn `CONFIDENTIAL` không cho giảng viên xem mọi khóa.

**Bảng điểm:** backend kiểm tra role, course assignment và loại thao tác. Quyền xem bảng điểm không tự bao gồm quyền sửa điểm hoặc export toàn bộ.

**Giấy tờ xác minh:** không phát URL public; xem trong quy trình đã xác thực và giới hạn dữ liệu cần thiết. Trường hợp đối tác nhận tài liệu phải có mục đích/điều kiện cụ thể.

**Giáo trình công khai:** object phát hành được tạo từ bản đã phê duyệt và loại metadata nhạy cảm. Chỉ nhóm xuất bản được thay version công bố.

**Debug:** chỉ tạo bản gói chứa dữ liệu kỹ thuật tối thiểu, bảo vệ như object có nguy cơ chứa thông tin nhạy cảm và xóa theo hạn điều tra.

### 15.4. Sự cố A: object mới được public trước khi scanner hoàn tất

Một học viên upload `answer.pdf`. Workflow mặc định copy ngay file vào thư mục phục vụ và trả URL tải có quyền rộng; scanner gắn nhãn `CONFIDENTIAL` sau vài phút.

**Vấn đề:** quyết định chia sẻ xảy ra **trước quyết định phân loại**. Hành động sửa nên bao gồm:

1. Ngăn public serving trước bước xét nhãn.
2. Đưa object mới vào quarantine với quyền hẹp.
3. Ràng buộc label với version đã scan.
4. Chỉ mở quyền tương ứng sau phê duyệt của policy engine.
5. Rà soát các object đã tồn tại và link đã phát, xử lý ảnh hưởng theo thực tế.

Không kết luận “đã an toàn” chỉ vì file hiện giờ có tag `CONFIDENTIAL`: phải kiểm tra quyền và lịch sử chia sẻ.

### 15.5. Sự cố B: tạo bản export không mang label

Một job tạo `monthly-report.csv` từ dữ liệu tiến độ. File mới không có metadata phân loại; môi trường analytics mặc định coi object không nhãn là có thể đọc toàn bộ.

**Vấn đề:** luồng copy/transform thiếu cơ chế label và policy mặc định không an toàn.

Giải pháp:

- Chặn phát hành khi thiếu nhãn hoặc bằng chứng đánh giá theo chính sách.
- Ghi `derived_from`, mục đích báo cáo, dataset đầu vào và phép tổng hợp.
- Xác minh file chỉ chứa trường cần và nhóm không tạo rủi ro suy luận vượt ngưỡng đã định.
- Gắn label được owner/policy xác nhận cho bản dẫn xuất.
- Kiểm tra downstream preview, index, URL và các bản copy đã tạo.

### 15.6. Sự cố C: sửa nhãn để xuất file xác minh

Một nhân viên có quyền edit object tag nhưng không được phép chia sẻ tài liệu `RESTRICTED`. Họ sửa `classification=INTERNAL` rồi tạo link ra ngoài.

Biện pháp:

- Tách quyền `RECLASSIFY` và `SHARE` khỏi quyền sửa nội dung.
- Dùng nguồn nhãn đáng tin, kiểm soát role và phê duyệt giảm nhãn.
- Ghi audit thay đổi nhãn và kiểm tra bất thường.
- Tại điểm chia sẻ, xác thực label đang hiệu lực, owner và purpose, không chỉ tin tag do một actor có thể tùy sửa.
- Thu hồi quyền/link, điều tra phạm vi truy cập và xử lý các bản sao theo quy trình nếu đã xảy ra.

### 15.7. Sự cố D: restore làm sống lại file đã xóa

Người học có yêu cầu xóa hợp lệ; phiên bản bài nộp đã được xử lý ở kho chính. Một backup cũ được phục hồi khi sửa lỗi storage khiến object và label cũ xuất hiện lại trong bucket phục vụ.

Cần đối chiếu danh sách xử lý xóa/retention sau snapshot, cập nhật catalog và quyền, vô hiệu đường chia sẻ cũ, kiểm chứng object không được phục vụ ngoài phạm vi. **Đúng nhãn trong bản backup không có nghĩa restore đúng nghĩa vụ hiện hành**.

## 16. Chỉ số, kiểm thử và chất lượng vận hành

### 16.1. Chỉ số gợi ý

| Chỉ số | Dùng để đánh giá |
| --- | --- |
| Tỷ lệ object có owner, purpose và label được xác minh | Mức bao phủ quản trị |
| Tỷ lệ object có label khớp content version | Tránh scan/label lỗi thời |
| Số object `UNVERIFIED` đang có đường public | Phát hiện lỗ hổng xuất bản |
| Số lần hạ nhãn không có phê duyệt | Phát hiện lạm dụng label |
| Số object `CONFIDENTIAL/RESTRICTED` có link ngoài phạm vi | Tác động hiệu lực của policy |
| Số object dẫn xuất mất tag/lineage | Lỗ hổng propagation |
| Tỷ lệ object có retention policy và mốc xóa | Khả năng kiểm soát vòng đời |
| Số bản copy trong test/preview/index không cùng mức bảo vệ | Điểm mù downstream |
| Thời gian rà soát trạng thái `NEEDS_REVIEW` | Khả năng xử lý ngoại lệ |
| Tỷ lệ khôi phục test đối chiếu thành công nhãn/quyền/xóa | Khả năng phục hồi đúng trạng thái |
| Số false positive/negative từ scanner đã được xác minh | Chất lượng nhận diện dữ liệu |

Một chỉ số đơn lẻ như “99% object có tag” không đủ để chứng minh an toàn. Tag có thể sai, stale hoặc không được enforce. Cần đo **hiệu lực truy cập** và chất lượng bằng chứng.

### 16.2. Test matrix

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Upload object thiếu label | Không được tự public |
| Scanner không đọc được archive | `NEEDS_REVIEW`, quyền thận trọng |
| File thay đổi sau khi scan | Label cần đánh giá lại hoặc ràng buộc đúng version |
| Copy object sang bucket khác | Nghĩa vụ/label và access policy được áp phù hợp |
| Copy không giữ tag | Bị phát hiện, không được hạ bảo vệ mặc định |
| Client tự gửi `classification=PUBLIC` | Không được tin nếu chưa có thẩm quyền |
| Người đọc thiếu quyền course/tenant | Bị từ chối dù có clearance cao |
| Người có quyền read xin share/export | Kiểm tra hành động và người nhận riêng |
| URL tải tạo trước khi label tăng | Cơ chế thu hồi/hết hạn được kiểm tra |
| Bản preview/search của object nhạy cảm | Không lộ nội dung/snippet trái quyền |
| Hạ nhãn sau masking | Có bằng chứng redaction, review, policy |
| Retention đến hạn nhưng object có hold hợp lệ | Xử lý theo ngoại lệ có scope và review |
| Xóa phiên bản hiện tại | Kiểm tra version cũ, trash, backup, index |
| Restore snapshot cũ | Áp trạng thái nhãn/quyền/xóa hiện hành |
| Test copy production | Có review phù hợp hoặc thay dữ liệu tổng hợp |

Test nên dùng **đối tượng giả lập và tài khoản thử nghiệm được ủy quyền**. Không cần xuất dữ liệu nhạy cảm thật để chứng minh chính sách có áp dụng đúng.

### 16.3. Quy trình xử lý label không đúng

Khi phát hiện object có nhãn quá thấp hoặc đang bị chia sẻ vượt phạm vi:

1. **Contain:** hạn chế thêm quyền/link phù hợp với mức rủi ro; bảo toàn bằng chứng cần thiết.
2. **Identify:** xác định object/version, dữ liệu thực và người đã có khả năng truy cập.
3. **Trace:** kiểm tra log, copy, index, export, CDN và downstream lineage.
4. **Correct:** gắn nhãn đúng với người có thẩm quyền, sửa policy/ACL, xử lý bản sao và retention.
5. **Verify:** kiểm tra effective access, link cũ, phiên bản và cảnh báo.
6. **Improve:** sửa nguyên nhân gốc như pipeline làm mất tag hoặc policy cho phép object chưa phân loại.

**Có khả năng truy cập** không tự chứng minh đã có người tải dữ liệu; nhưng **không thấy log** cũng không tự chứng minh chưa xảy ra truy cập. Báo cáo ảnh hưởng cần tách điều đã xác minh khỏi điều còn chưa rõ.

## 17. Bài tập vận dụng

Một tổ chức triển khai object storage cho hệ thống học tập và quy trình cấp chứng chỉ. Có bốn nhóm object:

- Giáo trình công khai.
- Bài tập và bảng điểm có dữ liệu học viên.
- Tài liệu xác minh cá nhân.
- File export tạm cho báo cáo và hỗ trợ.

Mỗi nhóm có thể tạo preview, version, bản sao dự phòng và đối tượng chuyển cho đối tác. Nhóm phát triển đề xuất gắn `classification` trên object tag, không có catalog hay bước phê duyệt; sau upload file được phát URL ngay.

**Yêu cầu thực hành:**

1. Định nghĩa taxonomy bốn mức và các tag `personal_data`, `assessment`, `verification`, `integrity_critical` phù hợp bối cảnh.
2. Xác định những trường metadata tối thiểu một object cần có: ID, version, owner, purpose, label, trạng thái, nguồn và retention.
3. Vẽ đường upload → quarantine → scan → owner review → label → policy → publish.
4. Giải thích vì sao object tag đơn thuần không đủ để bảo vệ file, nhất là khi có direct URL, guest và copy.
5. Viết quy tắc cho phép giảng viên xem bài nộp lớp được phân công nhưng không được xem bài lớp khác.
6. Xử lý tình huống scanner nhận diện sai một file ảnh giấy tờ thành `PUBLIC`.
7. Thiết kế cơ chế thay version và ngăn file đã sửa tiếp tục dùng nhãn từ phiên bản cũ.
8. Mô tả propagation khi tạo bản PDF đã redacted hoặc bảng số đếm tổng hợp từ dữ liệu có định danh.
9. Đề xuất cách quản lý object bị xóa, version history, search index và bản sao backup.
10. Xác định cách kiểm thử khi người dùng có quyền sửa tag nhưng không có quyền hạ nhãn.
11. Thiết kế báo cáo phát hiện object nhạy cảm có link ngoài không phù hợp và hồ sơ khắc phục.
12. Nêu cách dữ liệu thử nghiệm được tạo mà không cần sao chép toàn bộ bucket production.

**Gợi ý đối chiếu:** ưu tiên một quy trình không public object trước khi nhãn được kiểm chứng. Label cần gắn với đúng phiên bản và nguồn thẩm quyền; quyền chia sẻ phải do policy engine/điểm thực thi quyết định dựa trên danh tính, dữ liệu, mục đích và hành động. Khi giảm nội dung để tạo bản xuất, đánh giá nhãn cho **object dẫn xuất**, không hạ nhãn bản gốc. Cần kiểm tra mọi bản sao và retention liên quan.

### Checklist triển khai Label trên object

- [ ] Đã xác định đơn vị object, ID ổn định, version và nơi lưu.
- [ ] Có taxonomy level, category tag và tiêu chí integrity khi cần.
- [ ] Mỗi object có owner, mục đích và nguồn dữ liệu/lineage rõ ràng.
- [ ] Phân biệt label, metadata/tag, ACL, policy, encryption và retention.
- [ ] Object chưa có nhãn hợp lệ không tự được phát hành trong phạm vi rộng.
- [ ] Có cơ chế phân loại nội dung không quét được và scanner chưa chắc chắn.
- [ ] Label gắn với content version và được đánh giá lại khi file thay đổi.
- [ ] Copy, move, transform, masking và export có quy tắc propagation.
- [ ] Hạ nhãn/đổi mục đích cần quyền và bằng chứng phù hợp.
- [ ] Read, write, list, search, preview, download, export, share, delete đều có điểm thực thi.
- [ ] Kiểm tra theo owner, tenant/course, mục đích, người nhận và ngữ cảnh chứ không chỉ clearance.
- [ ] Link tạm, guest, CDN/cache và bản đã tải xuống được đánh giá rủi ro.
- [ ] Catalog, object tags và cache chính sách được đồng bộ/đối soát.
- [ ] Audit thay nhãn, sửa quyền và chia sẻ đủ để điều tra nhưng không ghi payload thừa.
- [ ] Retention và hold gắn với căn cứ/sự kiện thực tế; đã tính tới version/trash.
- [ ] Backup/restore, search index, preview, log, bản export và test được kiểm kê.
- [ ] Có owner và quy trình đo chất lượng nhãn, xử lý mâu thuẫn và sự cố.

## 18. Ghi nhớ

**Label trên object là cách đưa quyết định phân loại xuống đúng đơn vị dữ liệu được lưu, truy cập và chia sẻ.** Nó có giá trị khi nhãn có **ngữ nghĩa rõ, owner, nguồn bằng chứng, phiên bản và chính sách thực thi**. Tag và metadata chỉ là cách biểu diễn; chúng không thay thế phân quyền, kiểm soát người nhận, quản lý vòng đời hoặc đánh giá tính cần thiết của dữ liệu.

Trong `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, hãy thực hiện chuỗi **kiểm kê object và nguồn → xác định mục đích → phân loại nội dung và nhãn → kiểm tra quyền trên mọi đường truy cập → tối thiểu hóa/masking trước chia sẻ → lan truyền nhãn qua copy và transform → retention, xóa, log, backup và kiểm thử có kiểm chứng**. Mỗi bản sao, phiên bản và sản phẩm dẫn xuất phải được xem là một đối tượng cần trách nhiệm quản trị, không phải phần phụ tự động an toàn theo object gốc.

**Tài liệu tham khảo định hướng:** NIST SP 800-53 về quản lý truy cập, audit và bảo vệ thông tin; NIST Privacy Framework về quản trị rủi ro dữ liệu cá nhân; các khái niệm ABAC, data catalog và data lineage; tài liệu chính thức của nền tảng object storage hoặc file share được dùng để xác minh giới hạn tag/metadata, IAM, versioning và lifecycle. Các ví dụ trong bài phục vụ học tập, không thay thế chính sách và nghĩa vụ áp dụng của tổ chức.
