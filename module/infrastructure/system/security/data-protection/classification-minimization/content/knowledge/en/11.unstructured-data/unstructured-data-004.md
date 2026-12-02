# File share classification

## 1. Vì sao phân loại tệp chia sẻ là một bài toán riêng?

Một nền tảng học tập lưu tài liệu khóa học trong thư mục dùng chung, nhận bài tập từ người học, trao đổi kết quả chấm qua tệp bảng tính và gửi tài liệu cho cộng tác viên. Cùng một không gian lưu trữ có thể chứa:

- Slide bài giảng đã được công bố cho mọi người.
- Bản nháp nội dung khóa học, chưa được xuất bản.
- File CSV gồm tên, email, điểm và nhận xét của từng học viên.
- Ảnh giấy tờ xác minh danh tính phục vụ một số chứng chỉ.
- File ZIP xuất từ hệ thống đăng ký kèm nhật ký và dữ liệu tạm.
- Liên kết chia sẻ được tạo cho một nhà cung cấp bên ngoài rồi bị quên sau dự án.

Chỉ dựa vào tên thư mục `Training` hoặc phần mở rộng `.pdf`, `.xlsx` sẽ không biết tệp nào có thể công khai, tệp nào cần bảo vệ nghiêm ngặt, hay ai **thực sự** có thể xem và tải xuống. Một tài liệu được gắn nhãn nội bộ có thể bị lộ nếu có liên kết “ai có link cũng xem được”; một tệp công khai lại có thể mang thông tin cá nhân trong metadata, phần nhận xét hoặc trang bị ẩn.

**File share classification (phân loại dữ liệu trên không gian chia sẻ tệp)** là hoạt động phát hiện, kiểm kê, xác định mức nhạy cảm và gắn chính sách xử lý cho **tệp, thư mục, đường dẫn chia sẻ và các bản sao liên quan**, dựa trên nội dung, mục đích, chủ sở hữu, bối cảnh sử dụng và khả năng truy cập thực tế.

Nó không chỉ là đổi tên folder hay tô màu nhãn. Phân loại cần dẫn tới quyết định cụ thể: **ai được xem/sửa/tải/chia sẻ, chia sẻ ra ngoài có được phép không, có cần masking hoặc loại dữ liệu không cần thiết không, giữ đến khi nào và xóa ở những đâu**.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, đây là một phần của quy trình **kiểm kê dữ liệu → gắn nhãn nhạy cảm → xác định mục đích và phạm vi chia sẻ → tối thiểu hóa → masking → retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt phân loại nội dung tệp với cấu hình quyền truy cập, quyền thư mục và loại liên kết chia sẻ.
2. Kiểm kê các loại file share như SMB/NFS, ổ mạng, cloud drive, thư viện tài liệu và hệ thống cộng tác.
3. Đánh giá độ nhạy cảm của nội dung có cấu trúc lẫn phi cấu trúc, kể cả metadata, bản nháp, comment, ảnh, bản scan và tệp nén.
4. Xác định **effective access** trên nhiều tầng: ACL, nhóm, thư mục cha, quyền chia sẻ, khách ngoài tổ chức, link và token.
5. Thiết kế nhãn dữ liệu và quy tắc xử lý tương ứng với mục đích, owner, nơi nhận, retention và trạng thái tài liệu.
6. Áp dụng kiểm soát phòng ngừa/phát hiện như least privilege, expiration, DLP, masking, monitoring và review.
7. Quản lý bản sao đồng bộ, bản tải xuống, phiên bản cũ, thumbnail, index, backup và dữ liệu thử nghiệm.
8. Xây dựng quy trình khắc phục tệp bị chia sẻ quá rộng mà không phá hỏng nghiệp vụ hoặc xóa nhầm dữ liệu cần giữ.

## 2. File share là những gì?

**File share** là cách một hệ thống cung cấp khả năng lưu, truy cập hoặc cộng tác trên tệp cho nhiều chủ thể. Các mô hình phổ biến:

| Mô hình | Ví dụ khái niệm | Đặc điểm cần kiểm kê |
| --- | --- | --- |
| **SMB/Windows file share** | Ổ mạng được ánh xạ, thư mục nhóm | Share permissions, NTFS ACL, nhóm, kế thừa, quyền hiệu lực |
| **NFS/POSIX file system** | Export cho máy chủ hoặc ứng dụng | Export options, POSIX mode/ACL, danh tính, quyền máy khách |
| **Cloud drive** | Kho tệp cá nhân hoặc nhóm trên nền tảng cộng tác | Owner, nhóm, guest, liên kết, quyền edit/comment/view, đồng bộ |
| **Document library/workspace** | Không gian dự án, thư viện nhóm | Quyền cấp site/library/folder/file, kế thừa và chia sẻ ngoài |
| **Object storage kèm chia sẻ tệp** | Bucket chứa tài liệu và URL truy cập | Bucket policy, object permission, URL ký có hạn, metadata |
| **Ứng dụng nghiệp vụ có attachment** | Ticket hỗ trợ, CRM, hệ thống học tập | Quyền truy cập theo bản ghi, link đính kèm, file tải xuống |
| **Email và tệp xuất** | Đính kèm, CSV/PDF gửi cho đối tác | Mất khả năng kiểm soát bản sao sau khi gửi, retention ở người nhận |

Với SMB, quyền hiệu lực có thể phụ thuộc cả quyền share và quyền trên file system cùng với danh tính/nhóm. Với NFS, cần xét cấu hình export, quyền POSIX/ACL và cách ánh xạ danh tính. Với cloud drive, một “liên kết” có thể tạo đường truy cập khác ACL của thư mục. **Không có một thuật toán quyền hiệu lực áp dụng giống nhau cho mọi nền tảng**; phải kiểm tra semantics cụ thể của sản phẩm.

### 2.1. Nguồn dữ liệu phi cấu trúc

Các định dạng thường gặp:

- Văn bản, PDF, Word, slide, bảng tính, HTML, Markdown.
- Ảnh, ảnh scan, chữ viết tay, sơ đồ, video và audio.
- Tệp nén, bản export, gói cài đặt hoặc archive.
- Bình luận, ghi chú, track changes, thuộc tính tài liệu và lịch sử phiên bản.
- Đường dẫn tới tệp, shortcut, bản thumbnail/preview và chỉ mục tìm kiếm.

“Phi cấu trúc” không đồng nghĩa hoàn toàn không có schema: spreadsheet có cột dữ liệu, PDF có metadata, file ảnh có EXIF, tệp JSON có cấu trúc. Nhóm này được gọi là phi cấu trúc vì **kiểm kê và phân loại nội dung không thể chỉ dựa vào một schema database đã xác định**.

### 2.2. Ba cấp cần đánh giá

1. **Nội dung tệp (content):** giá trị thực tế, dữ liệu cá nhân, thông tin nghiệp vụ và các thành phần nhạy cảm.
2. **Vùng chứa và quyền (container/access):** thư mục, ổ chia sẻ, workspace, nhóm, liên kết và người nhận.
3. **Vòng đời và bản sao (lifecycle):** bản gốc, phiên bản, bản xuất, đồng bộ ngoại tuyến, thumbnail, index, log và backup.

Thiếu một trong ba cấp sẽ tạo điểm mù: phân loại đúng nội dung nhưng cấp quyền sai; đóng quyền tệp gốc nhưng các bản cũ vẫn lộ; xóa folder nhưng file đã tải về hoặc gửi qua email vẫn tồn tại.

## 3. Phân loại dữ liệu khác quyền truy cập như thế nào?

**Classification label** diễn đạt bản chất và yêu cầu bảo vệ của dữ liệu. **Access permission** là quy tắc cho phép chủ thể thực hiện hành động trên tài nguyên. Hai lớp phải liên kết nhưng không thể thay thế nhau.

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Nhãn nội dung | Dữ liệu nhạy cảm đến mức nào và có nghĩa vụ gì? | `CONFIDENTIAL`, tag `personal_data` |
| Chủ sở hữu | Ai chịu trách nhiệm về mục đích, nhãn, retention và người nhận? | Learning Operations |
| Quyền truy cập | Ai xem, sửa, tải, xóa, chia sẻ lại được? | Nhóm giảng viên được xem điểm lớp phụ trách |
| Loại liên kết | Link cho người cụ thể, thành viên tổ chức hay bất kỳ ai? | Link `specific_people` |
| Ranh giới chia sẻ | Dữ liệu có ra ngoài tổ chức/tenant/môi trường không? | Khách ngoài tổ chức, nhà cung cấp kiểm định |
| Chính sách xử lý | Có được tải/đồng bộ/in, cần mã hóa, kiểm soát ở đâu? | Chặn tải cho nhóm chỉ cần xem khi nền tảng hỗ trợ |
| Retention và xóa | Khi nào hết mục đích, xử lý bản sao ra sao? | Xóa bản export tạm sau khi hoàn tất đối soát |

**Ví dụ:** file `scores.xlsx` có nhãn `CONFIDENTIAL` nhưng đường dẫn có chế độ “anyone with link can view”. Nhãn không tự thu hồi link; quyền truy cập thực tế đang mâu thuẫn với chính sách. Ngược lại, một file đã được phê duyệt công khai nhưng đặt trong thư mục nội bộ có thể cần mở quyền chính xác cho nhóm người nhận, không mặc định bỏ tất cả kiểm soát.

### 3.1. Phân loại là thuộc tính của dữ liệu, không chỉ của vị trí

Một tệp có thể bị chuyển từ folder hạn chế sang folder công khai. Nếu chính sách gắn nhãn theo dữ liệu, việc di chuyển **không tự giảm độ nhạy cảm**. Bản sao hoặc file được tạo từ dữ liệu gốc cũng cần được đánh giá:

- Copy nguyên trạng: duy trì các nghĩa vụ bảo vệ và nhãn phù hợp.
- Ghép nhiều nguồn: có thể tăng khả năng suy luận hoặc độ nhạy cảm.
- Masking hoặc tổng hợp: đánh giá kết quả thực tế trước khi giảm nhãn.
- Xóa trang, ẩn sheet, đổi định dạng: không đủ để kết luận dữ liệu nhạy cảm đã biến mất.

### 3.2. Nhãn và quyền có thể thay đổi độc lập

File có thể được **tái phân loại** vì nội dung đổi; **thu hẹp quyền** vì nhân sự đổi nhóm; hoặc **hết hiệu lực link** khi dự án kết thúc. Hệ thống nên ghi sự kiện tương ứng và kiểm tra lại tính tương thích giữa nội dung và người nhận.

Một nhãn `RESTRICTED` cần dẫn tới yêu cầu xử lý cụ thể qua chính sách, nhưng cũng phải xét nhu cầu nghiệp vụ: nếu người dùng được ủy quyền cần dữ liệu để xác minh chứng chỉ, hệ thống có thể tạo đường xem hạn chế thay vì chặn mọi người.

## 4. Xây dựng taxonomy cho tệp chia sẻ

Một taxonomy minh họa có thể có bốn mức:

| Mức | Định nghĩa sử dụng minh họa | Ví dụ | Quy tắc xử lý gợi ý |
| --- | --- | --- | --- |
| **PUBLIC** | Đã được owner có thẩm quyền chấp thuận công bố | Slide khóa học được xuất bản, tài liệu hướng dẫn công khai | Cho phép phát hành trong kênh chính thức; kiểm tra metadata trước xuất |
| **INTERNAL** | Chỉ dùng trong phạm vi nội bộ được chỉ định | Kế hoạch biên tập chưa công bố, lịch họp nội bộ | Nhóm nội bộ theo nhiệm vụ; hạn chế liên kết public |
| **CONFIDENTIAL** | Có thông tin cá nhân, kinh doanh hoặc nghiệp vụ cần giới hạn | Danh sách email học viên, bảng điểm lớp | Người nhận cụ thể, phân quyền theo lớp/đội, log phù hợp, hạn chế xuất |
| **RESTRICTED** | Tổn hại lớn nếu lộ hoặc bị sửa; có thể chịu yêu cầu đặc biệt | Giấy tờ định danh, bí mật xác thực, tài liệu điều tra rất nhạy cảm | Kho/hệ thống được phê duyệt, quyền tối thiểu, kiểm soát chặt chia sẻ ngoài và bản sao |

Tên và thứ tự cấp là **minh họa**, không phải chuẩn toàn cầu. Tổ chức có thể dùng các cấp hoặc tag khác, nhưng cần công bố định nghĩa, điều kiện áp dụng và quy tắc xử lý rõ ràng.

Ngoài nhãn tổng quát, có thể có **tag loại dữ liệu** như `personal_data`, `authentication_data`, `payment_related`, `children_data`, `legal_hold` hoặc `third_party_confidential`. Tag và level giải quyết các chiều khác nhau: một tag pháp lý không tự xác định tất cả quyền hoặc thời hạn.

### 4.1. Đánh giá cả tác động bí mật và toàn vẹn

Một bảng điểm cần bảo vệ **confidentiality** vì chứa thông tin cá nhân, đồng thời có **integrity impact** cao vì ảnh hưởng chứng chỉ. Tài liệu hướng dẫn công khai có thể không cần giữ bí mật nhưng vẫn cần bảo vệ khỏi sửa sai. Tùy quy trình, inventory có thể ghi hai chiều này riêng.

### 4.2. Phân loại theo nội dung hỗn hợp

Một file PDF gồm 20 trang công khai và 1 trang chứa ảnh giấy tờ xác minh không trở thành `PUBLIC` vì phần lớn nội dung công khai. Khi không thể kiểm soát riêng từng phần, cần xử lý toàn tệp theo mức phù hợp với thành phần nhạy cảm nhất.

Nếu cần chia sẻ công khai phần tài liệu, giải pháp tốt có thể là **tạo một bản xuất đã loại hẳn phần nhạy cảm**, kiểm tra metadata, comment và dữ liệu ẩn, rồi đánh giá và cấp nhãn cho bản xuất mới. Bản gốc vẫn giữ nhãn và quyền riêng.

### 4.3. Phân loại theo mục đích sử dụng

Tài liệu `learner_export.csv` có thể phục vụ đối soát danh sách lớp; mục đích này không biện minh cho việc gửi toàn bộ địa chỉ, số giấy tờ hoặc dữ liệu không liên quan. Trước khi quyết định nơi chia sẻ, cần hỏi:

1. Bên nhận cần làm gì?
2. Họ cần những cột/hàng/trang nào?
3. Có thể dùng kết quả tổng hợp, mã tham chiếu hoặc bản đã masking không?
4. Có thể cấp quyền xem thay vì tạo bản copy tải xuống không?
5. Khi hoàn thành việc, dữ liệu và quyền truy cập còn cần không?

Nhãn bảo vệ phần dữ liệu **phải tồn tại**; minimization đặt câu hỏi **dữ liệu đó có cần tồn tại và đi tới bên nhận này không**.

## 5. Khám phá và kiểm kê file share

### 5.1. Định nghĩa phạm vi trước khi quét

Chốt rõ:

- Hệ thống/tenant, thư mục gốc, nhóm workspace, bucket hoặc vùng lưu trữ nào thuộc phạm vi.
- File share production, test, lưu trữ lịch sử, workspace của đối tác và những nơi nhân viên đồng bộ cục bộ.
- Loại dữ liệu cần tìm và các mục đích xử lý liên quan.
- Owner kỹ thuật của nền tảng và data owner của nội dung.
- Quyền quét được ủy quyền, mức truy cập nội dung và giới hạn xuất dữ liệu.

Không chạy một công cụ quét lấy toàn bộ nội dung của mọi file về máy cá nhân “để phân loại”; bản thân bản sao do công cụ tạo ra có thể là nguồn rò rỉ mới. Ưu tiên API/metadata, công cụ quét được phê duyệt và phân tích tại vùng kiểm soát.

### 5.2. Kiểm kê metadata trước, nội dung khi cần

Một bản ghi inventory có thể gồm:

| Thuộc tính | Vai trò |
| --- | --- |
| `asset_id`, `file_id`, `version_id` | Định danh ổn định của tài sản và phiên bản |
| `path`/`workspace_id` | Vị trí logic; có thể thay đổi khi di chuyển |
| `name`, `type`, `size` | Nhận diện loại tài liệu; không đủ để suy mức nhạy cảm |
| `owner`, `steward` | Người phụ trách nội dung và chính sách |
| `created_at`, `modified_at`, `last_reviewed_at` | Vòng đời và độ mới của lần phân loại |
| `classification`, `data_tags` | Nhãn và loại dữ liệu |
| `classification_source` | Owner xác nhận, quy tắc DLP, công cụ suy luận hoặc kế thừa |
| `confidence`/`review_state` | Mức tin cậy và trạng thái kiểm tra |
| `direct_permissions`, `inherited_permissions` | Nguồn quyền |
| `sharing_links`, `external_recipients` | Đường chia sẻ khác ACL thông thường |
| `purpose_id`, `retention_policy` | Mục đích và vòng đời |
| `data_lineage`, `copy_origin` | Quan hệ với bản gốc và bản xuất |
| `evidence_ref` | Bằng chứng kiểm tra, không chứa nội dung nhạy cảm nguyên bản |

Đường dẫn file không luôn là định danh lâu dài: tệp có thể được rename, move hoặc sync sang kho khác. Nếu nền tảng cung cấp ID ổn định, dùng ID để truy vết và lưu path như thuộc tính có thể thay đổi.

### 5.3. Dữ liệu ẩn và nội dung dẫn xuất

Một file share có thể lộ thông tin ngoài phần người dùng nhìn thấy:

- **Word/PDF:** comment, track changes, tác giả, metadata tùy chỉnh, lớp nội dung ẩn.
- **Spreadsheet:** sheet ẩn, ô ngoài vùng in, công thức, external links, pivot cache, dữ liệu bên trong biểu đồ.
- **Ảnh/Video:** EXIF, vị trí, timestamp, âm thanh nền, khuôn mặt hoặc chữ trên bảng.
- **Slide:** speaker notes, ảnh chưa cắt thực sự, phần tử nằm ngoài slide, object nhúng.
- **Archive:** file con và cấu trúc thư mục có thể chứa dữ liệu nhạy cảm dù tên ZIP vô hại.
- **Preview/search:** thumbnail, OCR text, search index có thể tạo bản sao nội dung.

**Đổi đuôi, nén ZIP hoặc chuyển PDF không tự tạo dữ liệu ít nhạy cảm hơn.** Ngay cả việc “che” bằng một hình chữ nhật trong trình xem có thể chỉ là che trực quan, không loại văn bản nhạy cảm khỏi file gốc. Khi cần redaction, phải dùng quy trình xóa nội dung thực sự và kiểm tra bản xuất.

### 5.4. Khi không thể phân tích nội dung

Tệp mã hóa, password-protected archive, file hỏng hoặc định dạng không hỗ trợ có thể khiến công cụ quét không xác định được nội dung. Cách xử lý phù hợp:

1. Ghi `scan_status: UNKNOWN_CONTENT` và lý do.
2. Kế thừa mức bảo vệ tối thiểu theo vị trí/nguồn nếu chính sách quy định, hoặc áp kiểm soát thận trọng trong khi chờ xác minh.
3. Giao owner xác nhận theo cách được phép; không tự bẻ khóa/giải mã tệp.
4. Tránh gắn `PUBLIC` chỉ vì scan không phát hiện PII.
5. Xác định hạn đánh giá lại, giữ bằng chứng và tránh dùng trạng thái “unknown” vô thời hạn.

**Không phát hiện nội dung nhạy cảm** khác với **đã chứng minh không có nội dung nhạy cảm**. Công cụ DLP/ML/OCR đều có thể có false negative hoặc false positive.

## 6. Effective permissions: ai thực sự có thể truy cập?

Một file có thể được chia sẻ qua nhiều con đường. Muốn đánh giá rủi ro phải xem quyền **hiệu lực thực tế**, không chỉ chủ sở hữu nhìn thấy trong giao diện.

### 6.1. Các nguồn quyền

- Quyền trực tiếp trên file.
- Quyền kế thừa từ folder, thư viện, site hoặc workspace.
- Nhóm người dùng, nhóm lồng nhau, vai trò người quản trị và danh tính service.
- Quyền chia sẻ cấp mạng/share (ví dụ môi trường SMB) kết hợp ACL file system.
- Link chia sẻ cho **người cụ thể**, **người trong tổ chức** hoặc **bất kỳ ai sở hữu link**.
- Khách ngoài tổ chức, tài khoản đã rời nhóm hoặc quyền còn tồn tại từ dự án cũ.
- Chính sách tenant, điều kiện thiết bị hoặc quyền download/export.
- Đồng bộ cục bộ, bản tải xuống và file đã gửi ra ngoài, không thể bị thu hồi chỉ bằng sửa ACL file gốc.

Độ rộng truy cập và độ rộng **khả năng lan truyền** cũng khác nhau: người được quyền xem có thể có quyền copy, in, chụp màn hình hoặc chia sẻ lại tùy nền tảng và phương thức truy cập.

### 6.2. Ví dụ đánh giá quyền qua một share

Giả sử:

```text
Workspace: TeachingTeam
└── Shared
    ├── PublicCourseOutline.pdf
    ├── DraftAssessment.docx
    └── LearnerScores.xlsx
```

Nhóm `TeachingTeam` có quyền xem thư mục; riêng file `LearnerScores.xlsx` được gửi thêm link loại `anyone_with_link`. Thư mục có tên `Shared` không cho phép suy ra mọi file đều có cùng mức an toàn.

| Tệp | Nhãn minh họa | Quyền mong đợi | Dấu hiệu vi phạm |
| --- | --- | --- | --- |
| `PublicCourseOutline.pdf` | `PUBLIC` sau phê duyệt | Công bố tại kênh chính thức | Chưa kiểm tra comment/metadata |
| `DraftAssessment.docx` | `INTERNAL` hoặc cao hơn | Nhóm biên tập được duyệt | Link rộng tạo trước thời điểm công bố |
| `LearnerScores.xlsx` | `CONFIDENTIAL`, `personal_data` | Giảng viên phụ trách và bộ phận có nhiệm vụ | `anyone_with_link` không giới hạn người nhận |

**Quyết định xử lý:** thu hồi hoặc thay link rộng của file điểm bằng quyền cho người cụ thể; rà soát log chia sẻ/tải và các bản sao đã được gửi trước đó. Không chỉ đổi tên link rồi coi như đã khắc phục toàn bộ ảnh hưởng.

### 6.3. Quyền hiệu lực và nhóm lồng nhau

Nếu nhân viên A thuộc nhóm X, nhóm X thuộc nhóm Y và nhóm Y có quyền đọc folder, A có thể đọc file dù không được ghi trong ACL trực tiếp. Trong một số nền tảng, quyền share và quyền file system kết hợp theo quy tắc giới hạn nhất; ở nền tảng khác, link chia sẻ là đường cấp quyền khác. Các quyền `Deny`, `Allow`, owner và administrator có thể có semantics riêng.

Không tự viết một phép cộng/ghép ACL đơn giản rồi khẳng định tính được quyền hiệu lực trên mọi hệ thống. Cần dùng API/kiểm tra phù hợp nền tảng, kết hợp **đánh giá với danh tính kiểm thử được ủy quyền** khi cần.

### 6.4. Ma trận người nhận và hành động

| Người nhận | View | Edit | Download | Share onward | Nhận xét |
| --- | --- | --- | --- | --- | --- |
| Owner đã xác minh | Theo trách nhiệm | Khi cần | Khi cần | Theo policy | Không phải mọi owner đều cần chia sẻ không giới hạn |
| Giảng viên phụ trách lớp | Bảng điểm lớp được phân công | Chỉ theo workflow duyệt | Theo nhu cầu | Hạn chế | Cần scope theo lớp và kỳ |
| Học viên | Kết quả của chính họ | Không sửa điểm chính thức | Theo chức năng | Không có quyền chia sẻ bảng điểm toàn lớp | Kiểm soát row/file, không chỉ ẩn UI |
| Nhà kiểm định được duyệt | Bộ hồ sơ tối thiểu theo đợt | Thường không | Có thể bị giới hạn | Theo hợp đồng và quyền | Có thời hạn và rà soát bên nhận |
| Người nhận link public | Chỉ tài liệu đã được phê duyệt công bố | Không | Tùy kênh công bố | Có thể phát tán lại | Không dùng cho dữ liệu cá nhân nhạy cảm |

Đây là chính sách minh họa; quyền thực tế phải khớp nghiệp vụ, quy định và năng lực của nền tảng. Chặn tải trên giao diện không thể bảo đảm tuyệt đối chống sao chép thông tin đã xem.

## 7. Phân loại và chính sách chia sẻ theo nhãn

### 7.1. Quy tắc điển hình

| Nhãn | Link public | Chia sẻ guest | Quyền chỉnh sửa | Yêu cầu bổ sung |
| --- | --- | --- | --- | --- |
| `PUBLIC` | Có thể sau phê duyệt công bố | Theo mục đích | Chỉ người biên tập | Kiểm tra nội dung, phiên bản, metadata |
| `INTERNAL` | Mặc định không | Khi có nhu cầu và đánh giá | Nhóm phụ trách | Kiểm soát thời hạn và đối tượng |
| `CONFIDENTIAL` | Không | Chỉ luồng được phép, người nhận xác định | Theo nhiệm vụ | Hạn chế export, audit, masking nếu có thể |
| `RESTRICTED` | Không | Chỉ nếu có căn cứ/kiểm soát đặc biệt được duyệt | Rất giới hạn | Kho phù hợp, review/phê duyệt và bảo vệ nghiêm ngặt |

Không biến bảng này thành một cơ chế cấp quyền đơn giản chỉ dựa vào label. Người nhận còn phải được kiểm tra **mục đích, vai trò, tài nguyên, ngữ cảnh và điều kiện chia sẻ**.

### 7.2. “Specific people” khác “anyone with the link”

Một link được gắn với người nhận cụ thể có thể yêu cầu xác thực hoặc bước kiểm tra khác. Một link dạng ai có link cũng xem được có thể bị chuyển tiếp ngoài ý muốn. Mật khẩu link hoặc hạn link (nếu có) là biện pháp bổ sung, **không đồng nghĩa link trở thành quyền theo danh tính**.

Một link nội bộ tổ chức vẫn có thể quá rộng nếu file chỉ dành cho một nhóm nhỏ. “Không ra Internet công khai” không có nghĩa đúng nguyên tắc least privilege.

### 7.3. Quyền truy cập nên có vòng đời

Khi cộng tác viên hoàn thành công việc, người học rời khóa, nhân viên chuyển bộ phận hoặc nhà cung cấp hết hợp đồng, cần thu hồi hoặc đánh giá lại quyền. Có thể dùng:

- Thời hạn link chia sẻ khi nền tảng hỗ trợ.
- Review định kỳ quyền nhóm và khách ngoài.
- Quyền theo nhóm dự án và vòng đời thành viên.
- Tự động hóa thu hồi khi sự kiện nghiệp vụ kết thúc.
- Kiểm tra link tồn tại không có owner hoặc không còn mục đích.

Không để một link guest từ nhiều năm trước tồn tại chỉ vì người tạo đã nghỉ việc và không ai biết file còn được sử dụng hay không.

## 8. Quy trình phân loại file share có thể thực thi

### 8.1. Chu trình sáu bước

```mermaid
flowchart TD
    A["Khám phá tài sản và quyền chia sẻ"]
    B["Xác định owner, mục đích và dữ liệu"]
    C["Phân loại nội dung, metadata và rủi ro"]
    D["Đối chiếu nhãn với quyền hiệu lực"]
    E["Áp chính sách: giảm dữ liệu, quyền, DLP, retention"]
    F["Kiểm chứng, audit, review và cập nhật"]
    A --> B --> C --> D --> E --> F
    F -->|"Tệp/owner/quyền thay đổi"| A
```

**Bước 1 — Khám phá:** liệt kê share, thư mục, file và các đường chia sẻ. Ưu tiên những vùng có dữ liệu cá nhân, các quyền khách ngoài, link public và bản xuất từ ứng dụng nghiệp vụ.

**Bước 2 — Xác định owner và mục đích:** tệp phục vụ công bố, giảng dạy, hỗ trợ, kiểm toán, cấp chứng chỉ hay kiểm thử? Ai phê duyệt sử dụng và chịu trách nhiệm retention?

**Bước 3 — Phân loại:** đọc nội dung khi được phép; kết hợp tag, metadata, quy tắc và owner review. Không suy nhãn chỉ theo filename, extension hoặc kết quả regex.

**Bước 4 — Đối chiếu quyền:** kiểm tra direct/inherited ACL, nhóm, link, guest, đồng bộ/tải về, effective access và các nơi nhận.

**Bước 5 — Thực thi:** giảm phạm vi nội dung, di chuyển tới nơi phù hợp khi cần, thu hồi link quá rộng, áp access policy và retention. Với dữ liệu nhạy cảm không nên “gỡ nhãn” để tránh cảnh báo.

**Bước 6 — Xác minh:** kiểm tra quyền thực tế đã đổi, file mới không lộ qua index/preview, bản sao còn được quản lý và không phát sinh lỗi chức năng.

### 8.2. Trạng thái phân loại

Một file có thể ở các trạng thái:

- `UNCLASSIFIED`: chưa được đánh giá, không đồng nghĩa `PUBLIC`.
- `AUTO_SUGGESTED`: công cụ dự đoán nhãn; cần kiểm tra theo độ tin cậy và rủi ro.
- `OWNER_CONFIRMED`: owner xác nhận nội dung và nhãn theo chính sách.
- `POLICY_ENFORCED`: nhãn và quyền đã được áp phù hợp.
- `NEEDS_REVIEW`: mâu thuẫn quyền/nội dung, định dạng không đọc được hoặc thiếu owner.
- `RETIRED`: không còn phục vụ công việc; phải xử lý retention và bản sao.

Các trạng thái có thể dùng khác trong tổ chức. Quan trọng là **không đánh đồng kết quả dự đoán tự động với quyết định đã được kiểm chứng**.

### 8.3. Khi folder và tệp có nhãn khác nhau

Một folder dự án có thể mặc định `INTERNAL`, còn một file điểm số bên trong cần `CONFIDENTIAL`. Nếu nền tảng chỉ hỗ trợ nhãn tại folder, có thể cần tách file nhạy cảm sang vùng được quản lý riêng. Không nên ép nhãn của mọi tệp bằng nhãn thấp nhất của folder.

Ngược lại, một folder chứa toàn tài liệu công khai vẫn có thể cần bảo vệ quyền **chỉnh sửa** để chống thay đổi nội dung trái phép. Phân loại tác động integrity giúp thiết kế khác biệt giữa quyền đọc và quyền ghi.

## 9. DLP và phát hiện dữ liệu nhạy cảm

**Data Loss Prevention (DLP)** có thể giúp tìm, cảnh báo hoặc chặn một số đường chia sẻ dữ liệu nhạy cảm theo chính sách. Nhưng DLP không thay thế purpose review, data owner hoặc phân quyền.

### 9.1. Những tín hiệu có thể phối hợp

| Tín hiệu | Điều phát hiện | Hạn chế |
| --- | --- | --- |
| Regex/định dạng | Chuỗi có cấu trúc như email, số tham chiếu, mẫu định danh | False positive và không hiểu mục đích |
| Mẫu có từ khóa/ngữ cảnh | Nội dung liên quan hồ sơ học viên hoặc chứng từ | Có thể bỏ sót cách viết khác |
| Classification label có sẵn | Tệp được owner/công cụ gắn nhãn | Nhãn có thể thiếu hoặc bị gắn sai |
| Fingerprint/tập mẫu đã phê duyệt | Khớp nội dung với nguồn dữ liệu được quản lý | Cần kiểm soát dữ liệu tham chiếu |
| OCR/ASR theo quyền | Văn bản trong ảnh scan hoặc audio/video | Sai nhận dạng, tốn tài nguyên, tăng rủi ro xử lý |
| Metadata/file origin | Tệp được xuất từ nguồn có nhãn nhạy cảm | Không chứng minh nội dung hiện tại giữ nguyên |
| Mối quan hệ nhóm và người nhận | Link guest/public trên file có nhãn cao | Có thể cần xử lý exception hợp lệ |
| Owner review | Xác nhận nghiệp vụ, mục đích và hoàn cảnh | Tốn công, cần giám sát tính nhất quán |

Với dữ liệu định danh, mẫu ký tự đơn thuần thường không đủ để phân biệt số hợp lệ, dữ liệu giả lập hoặc chuỗi vô tình trùng. Cần dùng kiểm tra ngữ cảnh, quy tắc xác minh và review theo mức rủi ro.

### 9.2. Giới hạn dữ liệu khi quét

Công cụ quét có thể trở thành kho nội dung nhạy cảm nếu lưu toàn văn mọi file và nhiều trang preview. Thiết kế nên:

1. Chỉ quét tài sản thuộc phạm vi và quyền được cho phép.
2. Ưu tiên quét tại chỗ hoặc môi trường xử lý được kiểm soát.
3. Lưu kết quả tối thiểu: `file_id`, loại dữ liệu, vị trí phát hiện khái quát, confidence, policy ID; không mặc định lưu mọi giá trị tìm thấy.
4. Nếu cần đoạn trích để review, masking và giới hạn người xem/thời hạn.
5. Có quyền truy cập, audit và retention riêng cho metadata scan.
6. Kiểm soát dữ liệu gửi tới nhà cung cấp dịch vụ phân tích, OCR hoặc AI; không mặc định cho phép dùng lại để huấn luyện.

Không nên đưa toàn bộ thư mục người dùng vào dịch vụ AI bên ngoài chỉ vì cần gắn nhãn. **Quy trình phân loại phải tự tuân thủ nguyên tắc minimization.**

### 9.3. Auto-block, warn và review

Một chính sách có thể sử dụng nhiều mức phản ứng:

- **Block:** ngăn chia sẻ `RESTRICTED` qua public link.
- **Require approval:** yêu cầu owner/nhóm có thẩm quyền xét chia sẻ `CONFIDENTIAL` tới guest cụ thể.
- **Warn:** cảnh báo khi share thư mục internal rộng hơn nhóm cần thiết.
- **Monitor:** ghi nhận file chưa rõ nhãn để ưu tiên review mà không ngắt công việc ngay.

Chọn mức phải dựa trên rủi ro và khả năng phục hồi chức năng. Chặn tự động sai có thể làm gián đoạn công việc, nhưng cho phép mặc định cũng có thể khiến dữ liệu nhạy cảm bị phát tán. Cần quy trình exception có thẩm quyền và bằng chứng.

## 10. Masking, redaction và chia sẻ bản tối thiểu

### 10.1. Từ file gốc đến bản cho người nhận

Giả sử bảng tính gốc có:

| learner_id | email | course_id | score | identity_document |
| --- | --- | --- | --- | --- |
| L-101 | learner-a@example.test | COURSE-07 | 85 | doc-ref-01 |
| L-102 | learner-b@example.test | COURSE-07 | 92 | doc-ref-02 |

Một nhà tư vấn chỉ cần số liệu để đánh giá chất lượng khóa. Gửi nguyên file với email và tham chiếu giấy tờ là **chia sẻ quá mức**. Có thể tạo một kết quả:

```csv
course_id,learner_count,average_score
COURSE-07,2,88.5
```

Chỉ số nhóm có hai người trong ví dụ dễ dẫn tới suy luận nếu người nhận biết danh sách lớp. Vì vậy, trước khi phát hành cần xem kích thước nhóm, các bộ lọc, khả năng liên kết với thông tin ngoài và chính sách thống kê. **Tổng hợp không tự động đồng nghĩa ẩn danh**.

### 10.2. Những kỹ thuật khác nhau

| Kỹ thuật | Tác dụng | Lưu ý |
| --- | --- | --- |
| **Projection/selection** | Chỉ xuất trang, hàng, cột cần thiết | Kiểm tra sheet ẩn, comment, metadata và object nhúng |
| **Masking** | Che một phần giá trị cho người xem | Backend vẫn có thể giữ dữ liệu gốc; không dùng giá trị che cho mọi phép đối soát |
| **Redaction thực sự** | Loại nội dung khỏi bản xuất | Kiểm tra text layer, history, attachment, comment sau xuất |
| **Pseudonymization/tokenization** | Thay định danh bằng mã | Mã và kho ánh xạ còn có thể liên kết người dùng |
| **Aggregation** | Chuyển dữ liệu từng người thành thống kê nhóm | Cần kiểm tra nhóm nhỏ và suy luận qua nhiều báo cáo |
| **View-only access** | Hạn chế thao tác trong nền tảng | Không bảo đảm không chụp màn hình hoặc sao chép thủ công |
| **Watermark** | Hỗ trợ nhắc mục đích và truy vết bản chia sẻ | Không tự ngăn file bị phát tán |

Một bản PDF “đã che tên bằng hộp màu” chưa được coi là redacted nếu có thể chọn/copy nội dung gốc hoặc xem object/lớp ẩn. Khi cần bản phát hành an toàn, kiểm tra trên **file cuối cùng tải xuống**, không chỉ giao diện soạn thảo.

### 10.3. Không tự gộp nhiều mục đích thành một tệp

Nếu nhóm chứng chỉ cần ảnh xác minh, nhóm học tập cần điểm và nhóm phân tích chỉ cần chỉ số, không tạo một “master export” chứa đủ ba loại cho mọi nhóm. Tách **data contract và file output** theo mục đích; mỗi file nhận nhãn, quyền, người nhận và retention riêng.

## 11. Bản sao, đồng bộ, phiên bản và tìm kiếm

### 11.1. Đường lan truyền sau khi chia sẻ

```mermaid
flowchart LR
  ROOT[("File gốc trong workspace")]
  LINK["Link chia sẻ"]
  GUEST["Guest / nhóm nội bộ"]
  SYNC[("Thư mục đồng bộ trên thiết bị")]
  EXPORT[("File tải xuống / email")]
  INDEX[("Search index / preview")]
  VERSION[("Version history / snapshot")]
  BACKUP[("Backup")]
  ROOT --> LINK --> GUEST
  ROOT --> SYNC
  GUEST --> EXPORT
  ROOT --> INDEX
  ROOT --> VERSION
  ROOT --> BACKUP
```

Sau khi thu hồi link gốc, **bản đã tải xuống hoặc gửi qua email có thể tiếp tục tồn tại**. Nền tảng có thể xóa quyền truy cập online, nhưng không tự thu hồi được mọi bản cục bộ. Vì vậy phải xác định ai nhận dữ liệu và cơ chế thông báo/thu hồi phù hợp trong phạm vi có thể kiểm soát.

### 11.2. Version history và thùng rác

Một file điểm được sửa để xóa cột email có thể vẫn có phiên bản cũ chứa email. “Đã sửa file hiện tại” không chứng minh đã xóa toàn bộ dữ liệu khỏi lịch sử phiên bản. Cần đánh giá:

- Quyền xem/khôi phục phiên bản cũ.
- Thời hạn giữ lịch sử, thùng rác và snapshot.
- Các cơ chế xóa theo chính sách, kể cả ngoại lệ pháp lý hợp lệ.
- Chỉ mục tìm kiếm hoặc preview tạo từ bản cũ có cập nhật hay không.

Việc xóa phiên bản cần được thực hiện theo tính năng và quy định cụ thể của nền tảng; không tự ý xóa chứng cứ đang có nghĩa vụ giữ.

### 11.3. Đồng bộ và thiết bị cá nhân

Quyền truy cập đã cấp có thể khiến file được tải hoặc đồng bộ về thiết bị. Khi nhân viên rời dự án, chính sách cần xem **trạng thái thiết bị, tài khoản, dữ liệu cục bộ và quyền tải**. Có thể áp quản lý thiết bị, hạn chế sync hoặc cơ chế wipe được cho phép; hiệu quả và quyền hạn phụ thuộc nền tảng.

Không hứa xóa toàn bộ bản sao offline nếu chưa xác minh thiết bị và cơ chế thực thi. Cần báo cáo rõ phạm vi đã kiểm soát.

### 11.4. Search index, preview và AI assistant

Nhiều hệ thống tạo OCR text, thumbnail và embedding/index để tìm nội dung. Điều đó có thể phát sinh **dữ liệu dẫn xuất** cần nhãn, quyền, mục đích và retention. Nếu quyền file gốc thay đổi, cần kiểm tra search/assistant có còn trả snippet, nội dung hoặc kết quả tìm kiếm cho người không được phép không.

Một hệ thống truy hồi/AI nội bộ không được xem việc file nằm trong index là quyền cho mọi người dùng đọc nội dung. Phải áp quyền trong truy vấn và đầu ra, kiểm tra mất đồng bộ ACL, tránh gửi tài liệu nhạy cảm sang nhà cung cấp ngoài phạm vi và đánh giá khả năng rò thông tin từ log prompt/response.

## 12. Retention, xóa và legal hold

### 12.1. Tệp chia sẻ có nhiều đồng hồ vòng đời

Ví dụ:

- File bài tập của học viên phục vụ chấm và khiếu nại theo chính sách học tập.
- Bản export CSV tạm phục vụ đối soát chỉ cần trong thời gian tác vụ.
- Tài liệu hợp đồng có thể chịu nghĩa vụ lưu giữ dài hơn một bản nháp.
- Link guest chỉ cần trong thời gian cộng tác.
- Backup, version history và trash có chính sách vòng đời riêng.

**Không đặt một TTL cố định cho mọi file** chỉ vì chúng ở cùng folder. Retention cần gắn với mục đích, loại dữ liệu, sự kiện bắt đầu tính hạn và ngoại lệ có căn cứ.

### 12.2. Kế hoạch xóa một tệp

Để xử lý yêu cầu xóa hợp lệ hoặc dữ liệu hết hạn:

1. Xác định `file_id`, version, owner, dữ liệu cá nhân và mục đích liên quan.
2. Xem có nghĩa vụ lưu giữ hoặc ngoại lệ được phê duyệt không.
3. Ngừng chia sẻ/thu hồi link nếu mục đích đã kết thúc.
4. Xử lý file gốc và những bản online mà tổ chức kiểm soát.
5. Kiểm tra version history, trash, search index, preview, cache và các bản xuất có thể truy vết.
6. Đánh giá backup và phương án khi khôi phục; không hứa xóa ngay mọi snapshot khi nền tảng không hỗ trợ.
7. Xác định các bên nhận ngoài tổ chức và cơ chế yêu cầu xử lý phù hợp.
8. Ghi bằng chứng trạng thái thực tế, dữ liệu còn giữ vì lý do hợp lệ và mốc tiếp theo.

### 12.3. Không dùng legal hold như nhãn mặc định

Một tranh chấp hoặc yêu cầu kiểm toán có thể dẫn tới việc giữ một tập file cụ thể theo nghĩa vụ áp dụng. Phải có **phạm vi, chủ thể phê duyệt, căn cứ, mốc rà soát và điều kiện kết thúc**, không chỉ gắn `legal_hold: true` cho mọi file trong workspace.

Khi hết lý do giữ, đánh giá và áp lại chính sách xử lý dữ liệu đã đến hạn. Không để một file được miễn xóa vô thời hạn vì owner quên cập nhật cờ.

## 13. Tình huống thực hành: workspace khóa học và nhà kiểm định

### 13.1. Bối cảnh

Một nhóm đào tạo dùng không gian chia sẻ:

```text
LearningWorkspace/
├── PublicMaterials/
│   └── CourseOverview.pdf
├── CurriculumDrafts/
│   └── DraftAssessment.docx
├── LearnerRecords/
│   ├── Scores_2026.xlsx
│   ├── CertificateVerifications.zip
│   └── SupportExports.csv
├── VendorReview/
│   └── ExternalAuditPackage.zip
└── Operations/
    ├── FailedUploadLogs.txt
    └── TestDataSnapshot.xlsx
```

Nhóm giảng viên cần chỉnh slide; nhà kiểm định bên ngoài cần xác nhận tỷ lệ hoàn thành một số khóa; nhóm hỗ trợ cần xử lý lỗi tải bài. Trong quá trình cộng tác, có người tạo link cho mọi người có URL tới toàn bộ thư mục `LearnerRecords`.

### 13.2. Phân tích từng loại tài sản

| Tài sản | Mục đích và dữ liệu tiềm ẩn | Nhãn đề xuất để đánh giá | Kiểm soát ưu tiên |
| --- | --- | --- | --- |
| `CourseOverview.pdf` | Thông tin khóa đã được duyệt công bố | `PUBLIC` sau review | Kiểm tra tác giả, chú thích, phiên bản và metadata |
| `DraftAssessment.docx` | Câu hỏi thi trước ngày phát hành | `INTERNAL` hoặc cao hơn theo tác động | Chỉ nhóm biên soạn, hạn chế chia sẻ trước kỳ |
| `Scores_2026.xlsx` | Điểm, email, nhận xét | `CONFIDENTIAL`, `personal_data` | Chặn public link; quyền theo lớp và nhiệm vụ |
| `CertificateVerifications.zip` | Có thể chứa giấy tờ nhận dạng | `RESTRICTED` nếu xác minh có nội dung nhạy cảm tương ứng | Review nội dung có quyền, kho hạn chế, không gửi nguyên ZIP |
| `SupportExports.csv` | Hồ sơ yêu cầu hỗ trợ, có thể gồm PII | `CONFIDENTIAL` hoặc cao hơn sau phân tích | Giảm trường, xóa bản export tạm theo policy |
| `ExternalAuditPackage.zip` | Bộ hồ sơ chuẩn bị gửi đối tác | Phụ thuộc **nội dung sau khi rút gọn** | Tạo bản đã chọn dữ liệu, xác minh người nhận, hạn link |
| `FailedUploadLogs.txt` | Log lỗi có nguy cơ chứa tên file, token, đường dẫn | Cần quét và review | Không gửi log thô, loại secret và PII không cần |
| `TestDataSnapshot.xlsx` | Có thể là bản copy production | `NEEDS_REVIEW` cho tới khi xác minh | Thay bằng synthetic data hoặc xử lý bản copy theo quy trình |

Nhãn đề xuất chưa phải kết luận: cần xác minh thực tế nội dung và mục đích từng file, kể cả những object nhúng, sheet ẩn và archive không đọc được.

### 13.3. Lộ trình xử lý link quá rộng

**Bước 1 — Contain:** xác định link, file và người nhận có thể truy cập; tắt hoặc thu hẹp quyền theo thẩm quyền để hạn chế phát tán thêm. Nếu cần bảo toàn chứng cứ sự cố, phối hợp quy trình an ninh trước khi làm mất dấu vết.

**Bước 2 — Assess:** đối chiếu nội dung, tag cá nhân/nhạy cảm, phân loại, thời gian tồn tại link và các sự kiện truy cập/tải có thể quan sát. Không mặc định rằng có link nghĩa là đã bị tải; cũng không mặc định rằng chưa thấy log thì chưa có ai truy cập.

**Bước 3 — Minimize:** nhà kiểm định chỉ cần thống kê hoặc bằng chứng tối thiểu theo phạm vi được phê duyệt. Tạo tệp riêng đã rút gọn thay vì mở folder nguồn.

**Bước 4 — Share safely:** cấp quyền cho người nhận cụ thể, thời hạn, thao tác phù hợp và điều kiện bảo vệ bổ sung. Kiểm tra có guest nào không còn liên quan.

**Bước 5 — Handle copies:** xác định những bản đã tải, email, version, index, export và backup liên quan trong phạm vi tổ chức có thể kiểm soát; thông báo và thu hồi theo quy trình.

**Bước 6 — Verify:** dùng danh tính kiểm thử được ủy quyền để xác nhận người không có quyền không truy cập được; ghi bằng chứng, owner, review date và trạng thái xử lý.

### 13.4. Tạo gói dữ liệu tối thiểu

Giả sử nhà kiểm định cần số lượng hoàn thành theo khóa/quý, không cần dữ liệu theo từng người:

```json
{
  "purpose": "course_completion_external_review",
  "period": "2026-Q4",
  "records": [
    {"courseId": "COURSE-07", "completedLearners": 138},
    {"courseId": "COURSE-12", "completedLearners": 92}
  ]
}
```

Đây là dữ liệu giả lập để minh họa. Cần kiểm tra định nghĩa “hoàn thành”, đối soát nguồn, các nhóm nhỏ và điều kiện chia sẻ trước khi công bố. Nếu nhà kiểm định yêu cầu bằng chứng hồ sơ từng học viên theo thẩm quyền và hợp đồng, phải đánh giá yêu cầu riêng và giới hạn tập hồ sơ thay vì cho quyền toàn thư mục.

### 13.5. Kiểm soát sau khi ra mắt

- Owner mới tạo file trong `LearnerRecords` phải xác nhận nhãn và người nhận.
- Link public trên tài liệu nhạy cảm bị chặn hoặc đưa vào phê duyệt theo policy.
- Tệp lâu không còn owner hoặc không rõ mục đích được đưa vào review, không mặc định xóa ngay.
- Báo cáo định kỳ những file có nhãn cao nhưng guest access rộng.
- Bản export và snapshot thử nghiệm có chính sách vòng đời riêng.
- Quy trình rời dự án thu hồi guest, group membership và xem xét bản đồng bộ/tải về.

## 14. Mẫu biểu inventory và chính sách kiểm soát

### 14.1. Một record phân loại file

```yaml
file_asset:
  id: FILE-LEARNER-SCORES-2026
  workspace: learning-records
  owner: learning-operations
  purpose: administer_course_assessment
  data_categories: [personal_data, assessment_results]
  classification:
    level: CONFIDENTIAL
    source: owner_verified
    reviewed_at: "2026-11-30"
  sharing:
    allowed_recipient_groups: [assigned-instructors, authorized-learning-admins]
    public_link_allowed: false
    guest_access: requires_review
    downloading: purpose_limited
  retention:
    policy_ref: learner-assessment-lifecycle
    start_event: assessment_record_finalized
  copies:
    export_review_required: true
    backup_policy_ref: managed-backup-policy
  scan:
    status: reviewed
    evidence_ref: approved-review-ticket
  review_triggers:
    - new_external_recipient
    - content_change
    - link_permission_change
    - owner_change
    - retention_expiry
```

Các giá trị là **minh họa**. Không được coi `guest_access: requires_review` là một cơ chế kiểm soát thật nếu nền tảng không có chính sách, workflow và điểm thực thi tương ứng. Ngày review, tên nhóm, nhãn và retention phải gắn với dữ liệu thực tế.

### 14.2. Ví dụ quy tắc kiểm tra không cấp quyền quá mức

Pseudocode cho một thao tác chia sẻ:

```text
function requestShare(file, actor, recipient, action):
    classification = loadVerifiedClassification(file)
    purpose = loadApprovedPurpose(file, recipient)
    effectiveRecipients = resolveRecipientsAndLinks(file, recipient)

    if classification is UNKNOWN or purpose is UNKNOWN:
        return REQUIRE_REVIEW
    if not isAuthorizedToShare(actor, file, action):
        return DENY
    if not policyAllows(classification, purpose, effectiveRecipients, action):
        return DENY
    if requiresAdditionalApproval(classification, recipient):
        return REQUIRE_APPROVAL

    return ALLOW_WITH_CONSTRAINTS(
        recipients=effectiveRecipients,
        permissions=minimalActions(action),
        expiry=approvedExpiry(file, recipient)
    )
```

**Điều kiện quan trọng:** điểm thực thi thật sự phải áp các ràng buộc trước khi tạo quyền/link. `resolveRecipientsAndLinks` phải dùng semantics của nền tảng và kiểm soát nhóm lồng nhau; không được suy quyền từ tên hiển thị. Nếu hệ thống không thể thực thi một điều kiện bắt buộc, phải từ chối hoặc chuyển tới một luồng chia sẻ an toàn khác.

### 14.3. Bảng ngoại lệ chia sẻ

| Trường | Cần ghi nhận |
| --- | --- |
| `request_id` | ID và người yêu cầu |
| `file_ids` | Danh sách file cụ thể, không chỉ tên folder chung |
| `classification` | Nhãn và loại dữ liệu |
| `purpose` | Vì sao bên nhận cần dữ liệu |
| `recipient_identity` | Người nhận xác minh, tổ chức, phạm vi |
| `fields/pages_needed` | Phần thực sự phải chia sẻ |
| `alternatives` | Vì sao masking/tổng hợp/view-only chưa đủ nếu yêu cầu bản gốc |
| `approved_actions` | View, edit, download, onward share |
| `validity` | Thời hạn, trigger thu hồi, mốc rà soát |
| `approvals` | Owner, security/privacy khi phù hợp |
| `evidence_and_closure` | Link, quyền thực thi, kết quả kiểm chứng và thu hồi |

Không để ngoại lệ “đã được một lần” tự mở quyền vĩnh viễn. Nếu có nghĩa vụ giữ chứng cứ, phải đánh giá riêng với mục đích và chính sách retention.

## 15. Kiểm thử, chỉ số và duy trì phân loại

### 15.1. Một số kiểm thử kiểm soát

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| File `CONFIDENTIAL` được tạo link `anyone_with_link` | Chặn hoặc yêu cầu giải quyết mâu thuẫn trước khi cấp quyền |
| Guest hết hợp đồng vẫn thuộc nhóm | Quyền được thu hồi theo quy trình |
| File trong folder `INTERNAL` chứa giấy tờ định danh | Không tự gắn nhãn thấp chỉ vì folder |
| Spreadsheet có sheet ẩn/metadata cá nhân | Được phát hiện hoặc chuyển owner review |
| ZIP không thể scan do mã hóa | Không coi là “không nhạy cảm”; xử lý trạng thái unknown |
| Redacted PDF được tải | Không thể truy hồi nội dung đã loại theo kiểm tra phù hợp |
| Link gốc đã thu hồi nhưng file có version cũ | Version và quyền còn lại được rà soát |
| Bản export rút gọn cho đối tác | Chỉ có trường cần, nhãn và người nhận đúng |
| Quyền file thay đổi | Search index/preview và cache không trả nội dung trái quyền |
| Xóa tệp hết retention | Kiểm tra trash, version, index, backup và bản xuất theo phạm vi |
| Cấu hình DLP sai tạo false positive | Có cơ chế xử lý không làm mất chức năng hợp lệ |
| Bản test dùng copy dữ liệu người học thật | Bị phát hiện, chuyển về xử lý theo quy trình hoặc thay synthetic |

### 15.2. Chỉ số quản trị

| Chỉ số | Giá trị sử dụng |
| --- | --- |
| Tỷ lệ file có owner và nhãn được xác minh | Biết mức bao phủ phân loại |
| Số file có nhãn cao nhưng link public/guest không phù hợp | Phát hiện rủi ro chia sẻ quá rộng |
| Số file chưa thể quét hoặc chưa có owner | Ưu tiên điều tra điểm mù |
| Tỷ lệ link guest có thời hạn và mục đích | Đánh giá quản lý vòng đời quyền |
| Số bản export chứa dữ liệu vượt mục đích | Cơ hội minimization |
| Tỷ lệ retention policy gắn với file và version | Đo quản trị vòng đời |
| Thời gian phát hiện và xử lý chia sẻ sai | Đo năng lực ứng phó |
| Tỷ lệ thay đổi owner/nhãn/quyền có audit và review | Đo khả năng duy trì |
| Số dữ liệu cá nhân tìm thấy trong log, test, preview | Phát hiện bản sao phi dự kiến |
| Tỷ lệ giảm quyền sau review có kiểm chứng | Đo kết quả thực thi chứ không chỉ số phiếu đóng |

Chỉ số phải được diễn giải theo mục đích và độ rủi ro: một tệp chưa phân loại mới xuất hiện không có cùng tác động với thư mục chứa hàng nghìn giấy tờ có link công khai. Tránh tối ưu số đếm bằng cách tự động hạ nhãn hoặc không ghi nhận những file khó xử lý.

### 15.3. Quản trị theo thay đổi

Những sự kiện cần kích hoạt xem xét lại:

- Owner thay đổi; nhân viên chuyển nhóm hoặc rời tổ chức.
- File được copy/move sang workspace khác hoặc được export.
- Tạo link mới, đổi kiểu link, thêm guest hoặc đổi quyền download.
- Nội dung thêm trường nhạy cảm, comment hoặc attachment.
- Bản mới được đăng tải để công bố công khai.
- Tích hợp search/OCR/AI assistant hoặc công cụ bên thứ ba mới.
- Hết hạn dự án, mục đích, retention hoặc điều kiện chia sẻ.
- Phát hiện sự cố hoặc dữ liệu không rõ nguồn gốc trong test/log.

Nếu phân loại chỉ diễn ra một lần khi khởi tạo folder, chính sách sẽ sớm sai lệch so với hệ thống thực tế.

## 16. Các nhầm lẫn thường gặp

| Nhầm lẫn | Vấn đề | Cách làm phù hợp |
| --- | --- | --- |
| “Folder tên Public nghĩa là dữ liệu công khai.” | Nội dung có thể vẫn có PII hoặc bí mật | Kiểm tra nội dung và quyết định công bố |
| “File được gắn nhãn là đã an toàn.” | ACL/link/guest có thể quá rộng | Đối chiếu nhãn với effective access |
| “Đã đặt password cho ZIP là phân loại xong.” | Không biết nội dung hoặc mức bảo vệ thực | Ghi unknown, owner review và kiểm soát thận trọng |
| “PDF không chứa dữ liệu ẩn.” | Text layer/comment/metadata có thể còn dữ liệu | Redaction thực sự và kiểm tra file xuất |
| “Đổi tên, chuyển định dạng làm hạ nhãn.” | Dữ liệu có thể còn nguyên hoặc dễ tái nhận diện | Đánh giá phép biến đổi và bản xuất |
| “Không scan thấy PII là được gắn PUBLIC.” | DLP có false negative và vùng không hỗ trợ | Kết hợp owner, mục đích, ngữ cảnh và bằng chứng |
| “Chỉ người nội bộ có link nên đủ an toàn.” | Có thể quá nhiều nhân viên không cần dữ liệu | Least privilege theo nhiệm vụ |
| “Hủy link là đã thu hồi mọi bản sao.” | Bản tải xuống, email, cache và index có thể còn | Quản lý lineage, bản sao và quy trình thu hồi |
| “Chỉ cần xóa file hiện tại.” | Version, trash, backup, preview còn dữ liệu | Kiểm kê và xử lý theo nền tảng/vòng đời |
| “Cho phép xem thì không thể sao chép.” | Người xem có thể ghi lại nội dung bằng cách khác | Quản lý người nhận và đánh giá rủi ro còn lại |
| “Mọi báo cáo tổng hợp đều vô danh.” | Nhóm nhỏ, lọc nhiều chiều gây suy luận | Đánh giá tái nhận diện trước chia sẻ |
| “Quét nội dung để phân loại không tạo rủi ro.” | Scanner có thể lưu toàn văn/preview | Minimization cho chính quá trình scan |
| “Data classification tự xác định retention.” | Thời hạn phụ thuộc mục đích/nghĩa vụ | Quy tắc vòng đời riêng cho từng loại dữ liệu |

## 17. Bài tập vận dụng

Một doanh nghiệp dùng ổ chia sẻ nhóm và cloud drive cho chương trình đào tạo đối tác. Trong dự án có: hồ sơ đăng ký, slide công khai, video lớp học, bảng điểm, giấy tờ xác minh, dự thảo hợp đồng, file log lỗi tải tài liệu, bản xuất phục vụ đối soát và bản test từ dữ liệu production. Người quản lý muốn chia sẻ “toàn bộ thư mục dự án” cho một nhà thầu kiểm định trong hai tuần.

Hãy thực hiện:

1. Xác định những file share, folder, link, group, guest và kho bản sao cần kiểm kê.
2. Tạo taxonomy bốn mức với mô tả và quy tắc quyền cho từng mức.
3. Gắn nhãn đề xuất cho từng loại file, ghi rõ điểm nào cần kiểm chứng nội dung.
4. Xác định quyền hiệu lực trong trường hợp file kế thừa quyền từ folder và được chia sẻ thêm qua link.
5. Chỉ ra các nơi có thể chứa dữ liệu ẩn: sheet, comment, video, EXIF, archive, thumbnail, search index.
6. Thiết kế bộ hồ sơ tối thiểu nhà thầu thực sự cần, tách khỏi thư mục nguồn.
7. Nêu hành động nếu link public tồn tại trước khi phát hiện; phân biệt “có khả năng truy cập” và “đã truy cập/tải”.
8. Định nghĩa điều kiện cấp guest, thời hạn link, quyền view/download và người phê duyệt.
9. Mô tả cách kiểm chứng sau hai tuần: link, guest membership, file đã tải, backup, phiên bản và dữ liệu còn ở đối tác.
10. Thiết kế kịch bản xóa một bản export chứa email sau khi đối soát, có đánh giá retention và các bản sao.

**Hướng đối chiếu:** không cấp quyền toàn thư mục chỉ vì nhà thầu được phép đánh giá một số chỉ số. Tách dữ liệu cần chia sẻ theo mục đích, áp nhãn phù hợp, kiểm tra nội dung/metadata, xác minh người nhận và giới hạn thời hạn. Link/ACL cần được kiểm soát song song với DLP và retention. Không được khẳng định bản đã tải biến mất sau khi thu hồi link.

### Checklist File share classification

- [ ] Đã kiểm kê nền tảng, folder, file, owner, phiên bản và nguồn dữ liệu.
- [ ] Đã xác định mục đích của file và người nhận cần thiết.
- [ ] Đã phân loại cả nội dung, metadata, sheet ẩn, comment, ảnh/scan, archive và dữ liệu dẫn xuất khi phù hợp.
- [ ] Có cơ chế xử lý file không thể scan hoặc owner chưa xác định.
- [ ] Nhãn độ nhạy cảm và yêu cầu integrity được đánh giá đúng ngữ cảnh.
- [ ] Đã kiểm tra effective permissions, quyền kế thừa, nhóm, guest và link.
- [ ] Link public/guest được giới hạn và phê duyệt tương xứng với nhãn.
- [ ] Đã xem xét projection, masking, redaction và aggregate trước khi export.
- [ ] File được chia sẻ có người nhận, hành động, thời hạn và trạng thái rõ ràng.
- [ ] DLP/scan không giữ nội dung nhạy cảm dư thừa và có cơ chế giải quyết false positive/negative.
- [ ] Đã kiểm kê bản đồng bộ, tải về, email, version, trash, index, preview, backup và test.
- [ ] Có retention và cơ chế xử lý khi hết mục đích hoặc phát sinh yêu cầu hợp lệ.
- [ ] Có audit và kiểm tra quyền hiệu lực sau thay đổi, không chỉ ghi trạng thái ticket.
- [ ] Có owner và trigger review khi nội dung, nhãn, nhóm hoặc bên nhận thay đổi.

## 18. Ghi nhớ

**File share classification là phân loại dữ liệu trong bối cảnh có nhiều đường truy cập và nhiều bản sao.** Một nhãn đúng nhưng link sai vẫn gây rủi ro; một ACL chặt nhưng bản export, phiên bản cũ hoặc dữ liệu thử nghiệm bị bỏ quên vẫn tạo điểm lộ. Vì vậy cần kết hợp **nội dung và metadata → owner, mục đích → nhãn → quyền hiệu lực và bên nhận → giảm dữ liệu trước chia sẻ → DLP và giám sát → retention, xóa và quản lý bản sao**.

Trong `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, mục tiêu cuối cùng không phải tạo thật nhiều nhãn mà là **mỗi người chỉ nhận phần dữ liệu cần cho công việc được phép, trong khoảng thời gian phù hợp, với khả năng truy vết và xử lý khi hết mục đích**. Hãy kiểm tra trên file và quyền thực tế, không chỉ dựa vào tên folder, nhãn hiển thị hoặc mô tả chính sách.

**Tài liệu tham khảo định hướng:** NIST SP 800-53 về kiểm soát truy cập, kiểm kê và bảo vệ thông tin; NIST Privacy Framework về giảm rủi ro dữ liệu cá nhân; hướng dẫn quản trị và kiểm soát chia sẻ từ nhà cung cấp nền tảng file share đang sử dụng; OWASP Logging Cheat Sheet để tránh ghi dữ liệu nhạy cảm không cần thiết trong audit/log. Các nhãn, schema và quy tắc trong bài là ví dụ giáo dục; khi triển khai phải xác nhận semantics quyền, retention và yêu cầu pháp lý của hệ thống cụ thể.
