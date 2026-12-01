# Document discovery – Khám phá và kiểm kê tài liệu phi cấu trúc

**Document discovery (khám phá tài liệu)** là quá trình **xác định tài liệu đang tồn tại ở đâu, thuộc ai, chứa loại thông tin nào, được tạo hoặc sao chép vì mục đích gì và ai có thể truy cập**. Kết quả của quá trình này là một danh mục có khả năng truy vết để phục vụ phân loại, tối thiểu hóa, quản trị quyền, retention và xóa dữ liệu. Đây không chỉ là việc tìm tệp theo tên, cũng không đồng nghĩa với thu thập toàn bộ nội dung về một kho tập trung.

Ví dụ, hồ sơ hỗ trợ khách hàng có thể xuất hiện dưới dạng PDF đính kèm ticket, ảnh giấy tờ gửi qua email, file CSV xuất từ hệ thống vận hành, bản scan lưu trên ổ chia sẻ và bản nháp trong thư mục cá nhân. Những vị trí này có thể có quyền truy cập, bản sao, thời hạn lưu giữ và mức bảo vệ khác nhau. Chỉ kiểm kê database chính sẽ bỏ sót một phần đáng kể dữ liệu.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, document discovery cung cấp đầu vào cho **kiểm kê dữ liệu, gắn nhãn nhạy cảm, xác định mục đích xử lý, giới hạn chia sẻ và data minimization**. Từ kết quả khám phá, người học có thể đề xuất masking/redaction, hạn chế thu thập, quản trị retention và xóa dữ liệu, đồng thời bảo vệ log, bản sao và dữ liệu kiểm thử trong suốt vòng đời.

> Khám phá tài liệu giúp biết **cái gì đang có và nằm ở đâu**. Việc phát hiện một tệp không tự chứng minh tệp đó cần tiếp tục tồn tại, được phép dùng cho mục đích mới hoặc đã được phân loại chính xác.

## 1. Đặc điểm của tài liệu phi cấu trúc

**Dữ liệu phi cấu trúc (unstructured data)** thường không tuân theo một schema bảng cố định. Nội dung có thể là văn bản, hình ảnh, âm thanh hoặc tập tài liệu kết hợp nhiều định dạng. Một số file có cấu trúc nội bộ như DOCX, email hay PDF, nhưng việc nhận diện các trường nghiệp vụ và nội dung nhạy cảm vẫn khó hơn truy vấn một cột database đã đặt tên rõ ràng.

| Loại tài liệu | Ví dụ | Nội dung có thể cần phát hiện | Khó khăn |
| --- | --- | --- | --- |
| **Văn bản và tài liệu văn phòng** | TXT, DOCX, ODT, PDF | Họ tên, email, địa chỉ, hợp đồng, bảng giá, nội dung khách hàng | Có bảng, chú thích, nhận xét, lịch sử sửa đổi hoặc thành phần nhúng. |
| **Bảng tính và bản xuất** | XLSX, CSV, TSV | Danh sách liên hệ, giao dịch, số định danh, dữ liệu tài chính | Nhiều sheet, cột ẩn, công thức và metadata; file CSV có thể không có schema rõ. |
| **Email và hội thoại** | Email, bản lưu chat, ticket hỗ trợ | Người gửi/nhận, nội dung, file đính kèm, thông tin người thứ ba | Một luồng có nhiều người nhận, bản chuyển tiếp và bản sao. |
| **Ảnh và scan** | JPEG, PNG, TIFF, PDF scan | Ảnh giấy tờ, nhãn bưu kiện, chứng từ có chữ viết | Cần phương pháp nhận dạng hình ảnh/chữ phù hợp; dễ bỏ sót nội dung nhỏ hoặc mờ. |
| **Âm thanh/video** | File ghi âm, cuộc họp, màn hình quay lại | Giọng nói, hội thoại, thông tin hiển thị | Không thể chỉ dựa vào tên file; trích xuất có thể tạo thêm dữ liệu nhạy cảm. |
| **File nén hoặc gói dữ liệu** | ZIP, TAR, bản export đa tệp | Bản sao nhiều loại tài liệu | Có tệp con, đường dẫn, nén lồng nhau, mật khẩu hoặc nội dung không mong đợi. |
| **Tệp hệ thống phát sinh** | Log, dump, file temp, báo cáo lỗi | Token, request body, dữ liệu khách hàng hoặc thông tin vận hành | Được tạo tự động, khó thấy trong inventory nghiệp vụ. |

**Metadata** như tên, kích thước, ngày sửa, owner và quyền truy cập thường dễ lấy hơn nội dung. Tuy nhiên, chỉ dựa vào metadata không thể kết luận một file có chứa thông tin cá nhân hay bí mật. Ngược lại, mở hoặc sao chép toàn bộ nội dung để phân tích có thể tạo thêm rủi ro. Vì vậy discovery cần các **lớp kiểm tra tăng dần**, ưu tiên dữ liệu và quyền tối thiểu.

## 2. Document discovery khác những hoạt động nào?

| Hoạt động | Câu hỏi chính | Quan hệ với discovery |
| --- | --- | --- |
| **Data inventory** | Những tài sản dữ liệu nào đang có, ai quản lý và vì sao? | Discovery cung cấp danh sách và bằng chứng về tài liệu thực tế. |
| **Data mapping / lineage** | Dữ liệu đi từ đâu đến đâu, qua bản sao nào? | Discovery tìm các điểm lưu, sau đó liên kết chúng thành luồng. |
| **Data classification** | Tài liệu có mức nhạy cảm/rủi ro nào? | Discovery tạo đầu vào cho phân loại; quét tự động chỉ là tín hiệu, cần quy tắc xác nhận. |
| **Content indexing/search** | Làm sao tìm nội dung để phục vụ người dùng? | Công cụ tìm kiếm có thể hỗ trợ discovery nhưng index có thể tạo bản sao thông tin nhạy cảm. |
| **DLP (ngăn ngừa thất thoát dữ liệu)** | Có nội dung nhạy cảm bị chuyển hoặc dùng sai chính sách? | Kết quả discovery có thể cấp nhãn/quy tắc cho DLP; DLP không thay thế inventory đầy đủ. |
| **eDiscovery/điều tra** | Tìm và bảo toàn tài liệu liên quan một vụ việc có phạm vi cụ thể? | Có thể dùng kỹ thuật tương tự, nhưng mục đích, nghĩa vụ và cách giữ chứng cứ khác hoạt động inventory thường xuyên. |
| **Data minimization** | Có cần thu thập, sao chép hoặc giữ dữ liệu đó không? | Discovery chỉ ra những bản sao và trường hợp dùng thừa cần xử lý. |
| **Retention/deletion** | Khi nào và ở đâu phải giữ hoặc xóa? | Discovery xác định các nơi dữ liệu còn tồn tại để áp dụng chính sách. |

Một nền tảng search có thể trả được nội dung của mọi file nhưng điều đó không có nghĩa nó đã ghi rõ **chủ sở hữu, mục đích, người nhận, thời hạn và đường xóa**. Ngược lại, một catalog chứa danh sách hệ thống chưa chắc thấy những file xuất thủ công đang nằm trên máy nhân viên. Hai kết quả cần được đối chiếu.

## 3. Xác định phạm vi: tài liệu có thể ở đâu?

Khảo sát nên bắt đầu từ **luồng nghiệp vụ**, sau đó mở rộng đến các nơi tài liệu được tạo, sao chép, chia sẻ và lưu tạm.

| Nguồn | Dạng tài liệu có thể gặp | Câu hỏi khám phá |
| --- | --- | --- |
| **File server và NAS** | Hợp đồng, scan, file chia sẻ theo phòng ban | Ai sở hữu thư mục, ai đọc được, có thư mục cũ không còn người quản lý? |
| **Cloud object storage** | PDF, ảnh, backup, export, staging | Bucket/container nào, có versioning, replication, lifecycle và URL chia sẻ không? |
| **Cloud drive cộng tác** | Docs, file văn phòng, thư mục dùng chung | Ai là owner, quyền link, thành viên ngoài tổ chức, phiên bản và file đã xóa ở đâu? |
| **Email** | Nội dung thư, file đính kèm, bản chuyển tiếp | Có cần quét nội dung hay chỉ metadata; xử lý hộp thư cá nhân và người nhận thứ ba thế nào? |
| **Ticket, CRM, hỗ trợ** | Mô tả lỗi, ảnh đính kèm, bản xuất | Nội dung tự do có thể chứa dữ liệu vượt mục đích hay không? |
| **Ứng dụng nhắn tin/cộng tác** | File, ghi chú, trích dẫn tài liệu | Dữ liệu được chia sẻ vào kênh nào, thành viên hoặc khách nào có quyền? |
| **Git và hệ thống CI/CD** | Tài liệu, cấu hình, artifact, log build | Có token/khóa bí mật hoặc file thật vô tình được commit/upload không? |
| **Máy trạm và thiết bị người dùng** | Tệp tải xuống, thư mục temp, bản scan, bản export | Chính sách thiết bị và quyền riêng tư cho phép khảo sát đến đâu? |
| **Backup, archive và snapshot** | Bản sao lịch sử của các nguồn trên | Có thể tìm hoặc xóa ở mức nào; restore có làm dữ liệu cũ quay lại? |
| **Dev/test và công cụ phân tích** | Dataset thử nghiệm, notebook, file trung gian | Có dữ liệu production được sao chép mà thiếu phê duyệt không? |

Không nên mặc định rằng quyền quản trị một hệ thống đồng nghĩa **được phép đọc mọi nội dung** trong hệ thống đó. Trước khi chạy discovery cần xác định phạm vi được ủy quyền, dữ liệu bị giới hạn, trách nhiệm của nhà cung cấp và cơ chế kiểm soát việc truy cập.

### Những nơi thường bị bỏ sót

- File nén và tài liệu đính kèm bên trong file khác.
- Bản xuất được gửi qua email hoặc tải về máy trạm.
- Thùng rác, phiên bản cũ, snapshot, backup, vùng lưu lỗi.
- Tệp đã được chuyển tiếp cho đối tác hoặc nằm trong công cụ bên thứ ba.
- File tạm sinh bởi OCR, chuyển đổi PDF, xử lý ảnh, ETL và đánh chỉ mục.
- Log lỗi chứa đoạn văn bản hoặc bản dump được tạo khi xử lý tài liệu.

Một danh mục đầy đủ phải có cách ghi nhận **phạm vi chưa quét được** thay vì âm thầm coi những vị trí đó là không có dữ liệu.

## 4. Lập kế hoạch discovery theo rủi ro và mục đích

Discovery là một hoạt động xử lý dữ liệu: chính quá trình quét có thể truy cập thông tin nhạy cảm và tạo index, kết quả tìm kiếm, log hoặc bản sao tạm. Vì vậy cần phê duyệt **mục đích khám phá**, phạm vi, người vận hành, dữ liệu được thu thập từ nguồn và thời hạn tồn tại của kết quả.

Trước khi bắt đầu, cần xác định:

1. **Kết quả cần đạt:** tìm toàn bộ tài sản tài liệu, phát hiện tệp có dấu hiệu dữ liệu nhạy cảm hay phục vụ một đợt rà soát retention?
2. **Nguồn và giới hạn:** hệ thống, thư mục, tenant, tài khoản hoặc môi trường được phép quét; có khu vực loại trừ hay không.
3. **Chủ sở hữu và thẩm quyền:** data owner, technical owner, security/privacy reviewer khi cần, người phê duyệt việc đọc nội dung.
4. **Phương pháp:** lấy metadata trước, kiểm tra nội dung có chọn lọc, quét trên nguồn nếu có thể, hạn chế sao chép.
5. **Nhóm dữ liệu cần nhận diện:** dữ liệu liên hệ, giấy tờ định danh, bí mật truy cập, hồ sơ giao dịch, tài liệu hợp đồng hay các lớp khác theo chính sách.
6. **Biện pháp bảo vệ scanner:** quyền tối thiểu, xác thực dịch vụ, kênh truyền an toàn, hạn mức, cách cô lập bộ xử lý tệp.
7. **Nơi lưu kết quả:** metadata, nhãn, mức tin cậy, bằng chứng đã rút gọn; không tự động lưu toàn văn.
8. **Vòng đời:** retention của kết quả discovery, buffer, OCR output, index, log, tệp lỗi và cách xóa.
9. **Cách đánh giá:** tỷ lệ nguồn đã quét, trường hợp không đọc được, false positive/false negative và quy trình review.

Không nên “đọc hết rồi phân loại sau” nếu chưa đánh giá hậu quả của việc đưa tài liệu thật sang nền tảng phân tích hoặc nhà cung cấp OCR/AI. Ưu tiên **xử lý gần nguồn và chỉ gửi metadata/nhãn đã được kiểm soát** khi điều đó đáp ứng mục đích.

## 5. Quy trình khám phá nhiều tầng

Một quy trình thực hành thường gồm năm giai đoạn lớn: kiểm kê nguồn, thu thập metadata, nhận diện nội dung có kiểm soát, phân loại và xử lý sau phát hiện.

~~~mermaid
flowchart TD
    A["Xác định mục đích và nguồn đã được ủy quyền"] --> B["Liệt kê repository, thư mục và metadata"]
    B --> C["Kiểm tra owner, ACL, chia sẻ và vòng đời"]
    C --> D{"Có cần kiểm tra nội dung?"}
    D -->|Không| E["Ghi catalog dựa trên metadata và trạng thái cần review"]
    D -->|Có| F["Quét an toàn có giới hạn và không lấy thừa"]
    F --> G["Phát hiện loại dữ liệu và tín hiệu nhạy cảm"]
    G --> H{"Đủ tin cậy và đúng phạm vi?"}
    H -->|Chưa rõ| I["Review có phân quyền; ghi bất định"]
    H -->|Có| J["Đề xuất nhãn và biện pháp xử lý"]
    I --> J
    E --> K["Liên kết asset, bản sao, mục đích và owner"]
    J --> K
    K --> L["Phê duyệt, thực thi và giám sát"]
    L --> M["Rà soát theo thay đổi, retention và xóa"]
~~~

### Bước 1 – Khám phá repository

Tạo danh sách các kho và điểm tích hợp đã được cho phép: file share, cloud drive, object storage, ticket, email archive, backup, staging và các vị trí khác. Ghi nhận owner, phạm vi, phương thức kết nối và giới hạn. Nếu một nguồn không thể quét, đánh dấu **NOT_SCANNED** kèm lý do và người xử lý thay vì đánh dấu “không có dữ liệu nhạy cảm”.

### Bước 2 – Thu thập metadata

Đối với mỗi tài liệu, trước tiên cân nhắc ghi **mã tham chiếu nội bộ, loại file, kích thước, thời điểm tạo/sửa, owner, vị trí logic, quyền truy cập, trạng thái chia sẻ, retention hiện tại và quan hệ với nguồn**.

Tên file, đường dẫn và metadata cũng có thể chứa thông tin riêng tư, ví dụ tên người hoặc số hồ sơ. Không tự đưa chúng vào log công khai hoặc dashboard cho mọi người.

### Bước 3 – Kiểm tra nội dung khi có căn cứ

Chọn bộ xử lý theo loại file và cấu hình an toàn. Có thể kiểm tra MIME/type thực tế, cấu trúc tệp, nội dung văn bản trích xuất, ảnh scan hoặc các thành phần nhúng. Với tài liệu có mật khẩu, hỏng, không được hỗ trợ hoặc mã hóa, ghi nhận trạng thái **UNREADABLE / NEEDS_REVIEW** thay vì kết luận không chứa dữ liệu nhạy cảm.

### Bước 4 – Đề xuất classification và xác minh

Kết quả detector là **tín hiệu**. Nhãn có thể dựa trên quy tắc tổ chức về loại dữ liệu, bối cảnh, quyền chia sẻ và tác động khi lộ. Trường hợp không chắc chắn cần chuyển người có thẩm quyền xem xét, với quyền đọc nội dung được giới hạn.

### Bước 5 – Hành động và kiểm tra hiệu lực

Đối với tài liệu phù hợp, triển khai giới hạn quyền, nhãn, mục đích, retention và đường xóa. Với file thừa, bản sao không được phép hoặc bí mật bị lộ, thực hiện quy trình xử lý theo mức rủi ro. Theo dõi kết quả, lỗi xử lý và sự thay đổi ở nguồn.

## 6. Metadata cần lưu trong data catalog

Danh mục discovery phải **đủ dùng để quản trị** nhưng không biến thành một kho sao chép nội dung nhạy cảm mới.

| Nhóm metadata | Trường tham khảo | Ý nghĩa |
| --- | --- | --- |
| **Định danh tài sản** | assetId, repositoryRef, documentRef, versionRef | Phân biệt tài liệu và các phiên bản. |
| **Vị trí logic** | sourceSystem, containerRef, locationType | Tìm tài liệu mà không cần công bố đường dẫn nhạy cảm. |
| **Loại tài liệu** | format, mimeType, size, languageHint | Chọn bộ phân tích và giới hạn tài nguyên phù hợp. |
| **Chủ sở hữu** | dataOwner, technicalOwner, steward | Ai chịu trách nhiệm nội dung, vận hành và review. |
| **Quyền truy cập** | aclSummary, sharingScope, externalRecipients | Nhận diện tình trạng chia sẻ vượt phạm vi. |
| **Mục đích** | purposeRefs, businessProcessRef | Lý do tài liệu được tạo và lưu. |
| **Phân loại** | sensitivity, confidence, rationale, reviewer | Mức đề xuất/xác nhận và cơ sở đánh giá. |
| **Phát hiện nội dung** | findingTypes, countBands, reviewStatus | Loại rủi ro mà không cần lưu toàn văn hoặc giá trị nhạy cảm. |
| **Vòng đời** | createdAt, lastModified, retentionPolicyRef, expiryTrigger | Xác định khi nào cần review/xóa. |
| **Bản sao/lineage** | sourceAssetRef, duplicateGroup, derivedFrom | Biết tài liệu xuất phát từ đâu và có bản sao nào. |
| **Tiến độ quét** | lastScanAt, scanVersion, coverageStatus, scanErrors | Tránh hiểu nhầm kết quả quét cũ là hiện trạng. |
| **Xử lý sau phát hiện** | actionStatus, owner, decisionRef, evidenceRef | Theo dõi phân quyền, khắc phục hoặc ngoại lệ. |

### Ví dụ metadata YAML

Đây là cấu trúc tham khảo cho catalog, không phải định dạng bắt buộc của bất kỳ phần mềm nào.

~~~yaml
documentAsset:
  assetId: DOC-REF-0081
  repositoryRef: support-attachments
  documentRef: opaque-object-reference
  format: PDF
  sourceSystem: support-service
  environment: production
  dataOwner: support_operations
  technicalOwner: support_platform
  purposeRefs:
    - SUPPORT_RESOLUTION
  sharingScope: authorized_support_staff
  classification:
    proposedLevel: CONFIDENTIAL
    reviewStatus: PENDING_REVIEW
    findingTypes:
      - contact_data
      - free_text
    confidenceBand: MEDIUM
    rationale: "Tài liệu đính kèm ticket có thể chứa dữ liệu cá nhân"
  lineage:
    sourceAssetRef: support-ticket-asset
    copyType: uploaded_attachment
    duplicateGroupRef: null
  retentionPolicyRef: SUPPORT_ATTACHMENT_RETENTION
  scan:
    scanState: COMPLETED_WITH_LIMITATIONS
    parserVersionRef: DOCUMENT_SCANNER_V1
    unprocessedParts:
      - scanned_image_page
    lastScanAt: "2026-11-30T07:00:00Z"
  reviewTriggers:
    - permission_change
    - file_version_change
    - new_processing_purpose
    - retention_change
~~~

Một trạng thái như **COMPLETED_WITH_LIMITATIONS** cho biết công việc kỹ thuật đã chạy nhưng có thành phần chưa xử lý. Không nên chuyển nó thành “tài liệu an toàn” hay nhãn đã phê duyệt. Trong môi trường thật phải có người được chỉ định đánh giá phần còn thiếu và thực thi quyền trong thời gian chờ.

## 7. Phát hiện thông tin nhạy cảm trong nội dung tài liệu

Một bộ quét có thể tìm những tín hiệu như email, điện thoại, mã định danh, mẫu định dạng thẻ, khóa truy cập hoặc từ khóa nghiệp vụ. Tuy nhiên, **khớp mẫu chưa đủ để kết luận dữ liệu nhạy cảm**, và **không khớp mẫu không chứng minh tài liệu an toàn**.

| Phương pháp | Có thể hỗ trợ phát hiện | Hạn chế |
| --- | --- | --- |
| **Regex và pattern** | Chuỗi có cấu trúc rõ, email, số điện thoại, định dạng mã | False positive cao nếu thiếu ngữ cảnh; ký tự bị tách hoặc bị che sẽ không khớp. |
| **Từ điển và quy tắc nghiệp vụ** | Nhãn tài liệu, mẫu form, từ khóa liên quan hồ sơ | Thay đổi cách diễn đạt, ngôn ngữ và tên riêng làm giảm hiệu quả. |
| **Kiểm tra checksum/định dạng** | Một số mã có quy tắc kiểm tra nội bộ | Một chuỗi vượt qua phép kiểm tra vẫn chưa chứng minh là dữ liệu thật. |
| **NLP/NER/classifier** | Tên người, địa chỉ, ngữ cảnh đoạn văn | Có sai sót do miền dữ liệu, đa ngôn ngữ, viết tắt hoặc ngữ cảnh. |
| **OCR/nhận dạng ảnh** | Chữ trong scan, ảnh chụp hóa đơn, nhãn giao hàng | Chất lượng ảnh và bố cục ảnh hưởng; dễ mất ký tự hoặc sai vị trí. |
| **Phân tích cấu trúc và metadata** | Tên sheet, field, form, chú thích, file nhúng | Có thể bỏ qua nội dung ẩn hoặc chưa hỗ trợ. |
| **Review thủ công có chọn lọc** | Trường hợp phức tạp, nhãn mức cao, mẫu khó nhận dạng | Tốn công, cần giới hạn quyền và tránh sao chép bằng chứng quá mức. |

### Phân biệt precision và recall

- **Precision:** trong các phát hiện được gắn cờ, bao nhiêu trường hợp thực sự phù hợp với định nghĩa tìm kiếm?
- **Recall:** trong các trường hợp thực sự tồn tại, hệ thống đã phát hiện được bao nhiêu?

Tăng số lượng mẫu kiểm tra có thể làm tăng recall nhưng cũng gây thêm false positive. Một detector có precision tốt không đảm bảo recall cao, đặc biệt với tài liệu scan, tiếng Việt không dấu, ký tự lỗi hoặc dữ liệu lẫn trong hình ảnh. Cần kiểm tra trên **bộ dữ liệu giả hoặc mẫu được phê duyệt**, ghi rõ phạm vi định dạng và ngôn ngữ.

### Nội dung phi cấu trúc có thể chứa dữ liệu không được mong đợi

Một trường mô tả ticket có thể cần cho mục đích hỗ trợ, nhưng người dùng có thể tải lên giấy tờ, số tài khoản, mật khẩu, thông tin của người khác hoặc ảnh chụp màn hình chứa token. Việc trường đó được chấp thuận **không có nghĩa mọi nội dung người dùng đưa vào đều phù hợp**.

Khám phá cần phát hiện ngoại lệ và hỗ trợ quy trình giảm dữ liệu: hướng dẫn người dùng, giới hạn file đính kèm, xóa/redact trường không cần, chặn chia sẻ vượt mục đích và rà soát quyền.

## 8. Xử lý tài liệu khó đọc, file nhúng và bản scan

Một tài liệu có thể có phần văn bản trích xuất được và phần không thể trích xuất. Ví dụ PDF scan chứa ảnh; DOCX có ảnh màn hình; bảng tính có sheet ẩn; email có ZIP đính kèm.

Khi thiết kế pipeline:

1. **Nhận diện định dạng dựa trên nội dung và metadata phù hợp**, không tin riêng phần mở rộng do người dùng cung cấp.
2. **Liệt kê thành phần nhúng** khi công cụ hỗ trợ, với giới hạn độ sâu, số tệp con và tổng kích thước nhằm tránh xử lý vô hạn.
3. **Cô lập bộ phân tích** để giảm tác động của tài liệu lỗi hoặc chứa mã độc; dùng parser được duy trì và quyền tối thiểu.
4. **Chỉ chạy OCR khi được phép và có ích**; OCR có thể tạo text mới chứa dữ liệu nhạy cảm, do đó output tạm và log phải được bảo vệ/xóa.
5. **Đánh dấu phần không đọc được**, ví dụ file được bảo vệ mật khẩu, trang ảnh chưa xử lý hoặc định dạng không hỗ trợ.
6. **Hạn chế lưu bản trích xuất đầy đủ**; nếu chỉ cần nhãn/phát hiện, ưu tiên trả metadata và bằng chứng rút gọn.
7. **Không gửi file nhạy cảm mặc định tới dịch vụ bên thứ ba** chỉ để tăng khả năng phân tích; cần đánh giá người nhận, mục đích, điều kiện và retention.

Với tài liệu có dấu hiệu độc hại, không nên cho scanner thực thi macro, script hoặc thành phần nhúng. Bộ xử lý nên đọc dữ liệu ở chế độ an toàn, có giới hạn tài nguyên và cơ chế báo lỗi.

## 9. Phân loại sau discovery: gắn nhãn dựa trên nội dung và ngữ cảnh

Detection và classification là hai bước khác nhau. Một tệp chứa chuỗi trông giống email có thể là ví dụ trong tài liệu kỹ thuật; một tài liệu không chứa email vẫn có thể tiết lộ chiến lược giá hoặc bí mật vận hành.

Ví dụ với mô hình nhãn tham khảo:

| Tài liệu phát hiện | Mức đề xuất ban đầu | Câu hỏi cần xác nhận |
| --- | --- | --- |
| Hướng dẫn đã được công bố | PUBLIC nếu bản được duyệt công bố | Có thành phần nhúng, ghi chú hoặc bản nháp chưa được duyệt không? |
| Runbook chung không có bí mật | INTERNAL | Có đường dẫn hay cấu hình nhạy cảm không? |
| Ticket hỗ trợ chứa email và nội dung riêng tư | CONFIDENTIAL | Có ảnh giấy tờ hoặc dữ liệu đặc biệt nhạy cảm cần mức cao hơn không? |
| File scan giấy tờ định danh | RESTRICTED theo chính sách minh họa | Việc thu thập có căn cứ và mục đích riêng không, cần ai đọc? |
| File chứa token production | RESTRICTED | Bí mật đã bị lộ cho ai, có cần thu hồi/đổi và xử lý sự cố không? |
| Báo cáo tổng hợp theo vùng | Có thể INTERNAL sau đánh giá | Nhóm nhỏ hoặc nguồn kết hợp có thể tiết lộ cá nhân không? |

Nhãn PUBLIC, INTERNAL, CONFIDENTIAL và RESTRICTED là **ví dụ**, không phải chuẩn bắt buộc. Đơn vị có thẩm quyền cần ghi mức, lý do, reviewer và cách xử lý. Khi chưa đủ bằng chứng, dùng trạng thái **PENDING_REVIEW** với quyền chia sẻ thận trọng.

**Nhãn đi theo nội dung và phạm vi truy cập thực tế**: file được xuất từ hệ thống production sang test vẫn có thể chứa cùng dữ liệu nhạy cảm; PDF được nén hay mã hóa vẫn có nội dung gốc sau giải mã. Việc xóa cột tên khỏi một bản xuất không tự chứng minh dữ liệu đã ẩn danh.

## 10. Trùng lặp, phiên bản và lineage tài liệu

Một tài liệu có thể xuất hiện tại nhiều nơi do gửi email, đồng bộ drive, tải xuống, sao lưu hoặc xuất báo cáo. Nếu không nhận diện quan hệ bản sao, tổ chức khó giới hạn chia sẻ và thực hiện xóa đầy đủ.

### Các dạng quan hệ cần phân biệt

| Quan hệ | Ví dụ | Lưu ý |
| --- | --- | --- |
| **Bản sao giống hệt** | File PDF được copy nguyên vẹn vào hai thư mục | Hash có thể giúp phát hiện nội dung byte-for-byte giống nhau nếu được sử dụng an toàn. |
| **Phiên bản sửa đổi** | Hợp đồng bản nháp, bản ký, bản đã che thông tin | Hash khác nhau; cần metadata nguồn, phiên bản và chủ sở hữu. |
| **Bản chuyển định dạng** | DOCX được xuất thành PDF | Nội dung gần giống nhưng byte khác; có thể có metadata/ghi chú không giống nhau. |
| **Bản đã trích xuất** | OCR text của một tài liệu scan | Bản mới có thể chứa thông tin nhạy cảm như bản gốc, dù ít hình ảnh hơn. |
| **Bản chỉ chứa trích đoạn** | Một phần nội dung được dán vào ticket hoặc chat | Có thể lộ thông tin nhưng không được nhận ra bằng hash toàn file. |
| **Snapshot/backup** | Bản lưu phiên bản cũ của folder | Không luôn có thể xóa từng tài liệu ngay; cần quản trị vòng đời riêng. |

Hash nội dung hỗ trợ phát hiện bản sao byte giống nhau, nhưng **không phải cơ chế ẩn danh**, cũng không chứng minh hai file chỉ khác vài ký tự là cùng một tài liệu. Tên file giống nhau cũng không chứng minh nội dung giống nhau. Kết quả so khớp gần đúng cần đánh giá rủi ro kết hợp dữ liệu và có thể sai.

### Data map của một file hỗ trợ

~~~mermaid
flowchart TD
    U["Khách hàng gửi file đính kèm"] --> T["Support ticket + kho đính kèm"]
    T --> A["Agent xem file theo quyền"]
    T --> I["Search index có kiểm soát"]
    T --> B["Backup / archive"]
    T --> E["Export khi điều tra"]
    E --> S["Staging file"]
    S --> R["Báo cáo nội bộ"]
    T --> L["Log xử lý, không chứa payload"]
    I --> D["Retention / purge index"]
    B --> F["Vòng đời backup"]
    S --> C["Cleanup file tạm"]
    R --> G["Retention của bản xuất"]
~~~

Với mỗi mũi tên cần ghi: **mục đích, trường/nội dung được chuyển, người nhận, phân loại, quyền, thời hạn và cách xử lý khi tài liệu bị sửa hoặc xóa**. Nếu file đã được chuyển cho đối tác, inventory cần ghi thêm đích đó; không thể mặc định mọi bản sao nằm trong tổ chức.

## 11. Bảo vệ chính pipeline document discovery

Discovery có thể trở thành một công cụ truy xuất lượng lớn dữ liệu nhạy cảm nếu được cấp quyền quá rộng hoặc cho phép tải toàn văn tùy ý.

| Rủi ro | Biện pháp bảo vệ |
| --- | --- |
| **Tài khoản scanner có quyền cao** | Dùng danh tính dịch vụ riêng, quyền đọc giới hạn và thời hạn cấp quyền phù hợp; không cho phép sửa/xóa ngoài nhiệm vụ. |
| **Nội dung nguồn bị sao chép vào index** | Ưu tiên chỉ lưu metadata/nhãn; nếu cần index nội dung phải có phân quyền, retention và chính sách riêng. |
| **Snippet chứa PII trong kết quả** | Redaction, giới hạn người xem và không hiển thị toàn văn cho vai trò không cần. |
| **Log scanner ghi nguyên file** | Ghi documentRef, trạng thái, mã lỗi và thống kê thay cho payload, token hoặc nội dung trích xuất. |
| **Parser lỗi hoặc tài liệu độc hại** | Cô lập bộ xử lý, hạn chế tài nguyên, xử lý an toàn file nén/nhúng và cập nhật thành phần. |
| **OCR/AI provider ngoài tổ chức** | Đánh giá mục đích, người nhận, vị trí xử lý, hợp đồng, retention và quyền trước khi gửi nội dung. |
| **Tệp tạm, cache, queue và DLQ** | Giới hạn trường/nội dung, quyền truy cập, TTL, cleanup khi lỗi và cơ chế xử lý bản mồ côi. |
| **Kết quả discovery bị chia sẻ rộng** | Phân quyền catalog, tách quyền xem metadata khỏi quyền xem bằng chứng/nội dung gốc. |
| **Ảnh hưởng hiệu năng nguồn** | Giới hạn tốc độ quét, thời gian, kích thước tài liệu và khả năng hủy job. |
| **Phát hiện không chính xác** | Ghi confidence, lỗi/giới hạn, review có thẩm quyền và khả năng phân loại lại. |

Đặc biệt, **tên file, đường dẫn, vị trí, ID chủ sở hữu và snippet** đều có thể là dữ liệu nhạy cảm. Không nên coi catalog là PUBLIC chỉ vì nó “chỉ lưu metadata”.

### Sự kiện log an toàn hơn

~~~json
{
  "event": "document_scan_completed",
  "documentRef": "doc-opaque-81",
  "repositoryRef": "support-attachments",
  "scanStatus": "REVIEW_REQUIRED",
  "findingCategory": "CONTACT_DATA",
  "parserVersion": "scanner-v1",
  "durationMs": 183
}
~~~

Ví dụ không chứa nội dung tài liệu, email, số định danh, đường dẫn gốc hoặc token. Tuy nhiên mã tham chiếu vẫn có thể truy ngược về một cá nhân nếu kết hợp với catalog; log cần được phân loại và kiểm soát quyền/retention theo bối cảnh.

## 12. Thiết kế kết quả discovery và cách duyệt phát hiện

Một phát hiện tự động có thể dùng để **ưu tiên người xem xét** hoặc kích hoạt một kiểm soát tạm thời. Trước khi thực hiện hành động ảnh hưởng lớn như xóa file, khóa quyền toàn nhóm hoặc công bố nhãn thấp hơn, cần có chính sách và mức tin cậy phù hợp.

### Trạng thái nên phân biệt

- **DISCOVERED:** đã nhận diện tài liệu, chưa kiểm tra nội dung đầy đủ.
- **SCANNED:** đã chạy bộ phân tích trong phạm vi được hỗ trợ.
- **PARTIAL:** chỉ quét được một phần; có file nhúng/ảnh/định dạng chưa xử lý.
- **UNREADABLE:** không thể truy xuất hoặc giải mã nội dung trong quyền và công cụ hiện có.
- **FINDING_REVIEW_REQUIRED:** có tín hiệu dữ liệu nhạy cảm hoặc rủi ro, cần xác minh.
- **CLASSIFIED:** có quyết định mức nhạy cảm đã được phê duyệt.
- **REMEDIATION_PENDING / RESOLVED:** đang xử lý hoặc đã xác minh hoàn thành biện pháp.

Tránh dùng một cờ duy nhất “sensitive: false” cho mọi trường hợp không tìm thấy pattern. Kết quả âm tính chỉ có ý nghĩa trong **phạm vi detector và phần nội dung thực sự đọc được**.

### Ví dụ quyết định sau phát hiện

Một file CSV được phát hiện có nhiều chuỗi giống email và nằm trong thư mục dùng chung với người ngoài tổ chức.

1. Scanner ghi **nhãn đề xuất** và đánh dấu phạm vi quyền chia sẻ, không đưa toàn bộ email vào log.
2. Data owner xác minh mục đích: file có cần tồn tại trong thư mục chia sẻ này không?
3. Nếu chỉ cần thống kê số lượng, nhóm tạo bản tổng hợp và **không tiếp tục chia sẻ bản danh sách gốc**.
4. Chủ sở hữu kiểm tra liên kết ngoài, lịch sử export, đối tác đã nhận và các bản sao liên quan.
5. Áp dụng quy trình thu hồi quyền, retention hoặc xử lý sự cố phù hợp với kết quả điều tra.
6. Lưu bằng chứng tối thiểu về quyết định, người duyệt, trạng thái và ngày kiểm tra.

Không thể mặc định xóa ngay một tài liệu chỉ vì quét thấy email: có thể tồn tại nghĩa vụ giữ lại hoặc nhu cầu nghiệp vụ hợp lệ. Quyết định phải dựa trên **mục đích, điều kiện xử lý và chính sách áp dụng**, không chỉ số lượng pattern.

## 13. Tối thiểu hóa, retention và xóa sau discovery

Document discovery chỉ thực sự có ích cho bảo vệ dữ liệu khi phát hiện được chuyển thành **quyết định sử dụng và vòng đời cụ thể**.

| Kết quả phát hiện | Câu hỏi tiếp theo | Hành động có thể cân nhắc |
| --- | --- | --- |
| File đính kèm chứa trường không cần thiết | Nghiệp vụ có cần dữ liệu đầy đủ không? | Redaction, yêu cầu gửi lại bản ít dữ liệu hơn, hạn chế quyền. |
| Nhiều bản export giống nhau | Mỗi bản sao có mục đích còn hiệu lực không? | Giảm bản sao, quản trị nơi nhận, xóa theo quy trình khi hết nhu cầu. |
| Thư mục cũ không có owner | Ai chịu trách nhiệm nội dung và nghĩa vụ lưu giữ? | Gán owner, hạn chế chia sẻ tạm, đánh giá retention. |
| File scan giấy tờ trong test | Dữ liệu thật có cần cho kiểm thử không? | Ưu tiên dữ liệu giả; nếu có ngoại lệ, phê duyệt, bảo vệ và xóa. |
| PDF có thông tin khách hàng được tải lên công cụ AI ngoài | Có căn cứ, người nhận và mục đích phù hợp không? | Đánh giá luồng, kiểm soát upload, giảm dữ liệu, xử lý bản sao đã gửi. |
| Secret nằm trong tài liệu hoặc log | Bí mật có thể bị khai thác không? | Ngăn phát sinh, giới hạn truy cập, đánh giá xoay vòng/thu hồi và xử lý sự cố. |
| Backup chứa file đã hết retention | Backup được quản lý và khôi phục ra sao? | Theo vòng đời backup, hạn chế restore và tái áp dụng thay đổi/xóa hợp lệ. |

### Khi tài liệu bị sửa hoặc xóa

1. Xác định hệ thống có thẩm quyền hoặc nguồn lưu quản lý phiên bản.
2. Tra data map để tìm search index, preview, cache, bản OCR, bản export, file đính kèm, backup và bên nhận.
3. Xử lý bản gốc và các bản sao theo chính sách và nghĩa vụ cụ thể; phân biệt xóa logic, hết hạn và xóa khỏi các kho vật lý.
4. Ghi trạng thái từng đích, lỗi, ngoại lệ và người chịu trách nhiệm.
5. Kiểm tra việc khôi phục từ snapshot hoặc replay queue không khiến dữ liệu đã bị xử lý hợp lệ xuất hiện trở lại ngoài kiểm soát.

**Không có một retention chung cho mọi tài liệu PDF hay DOCX.** Thời hạn phải gắn với mục đích, loại hồ sơ, nghĩa vụ và chính sách. Cũng không nên dùng lý do “có thể còn giá trị phân tích” để giữ toàn bộ bản scan hoặc file xuất vô hạn.

## 14. Ví dụ pipeline discovery an toàn

Mã giả dưới đây nhấn mạnh các giới hạn quyền và cách không tạo bản sao nội dung không cần thiết. Đây không phải chương trình hoàn chỉnh; từng hệ thống cần bộ parser, ACL, cơ chế lưu và xử lý lỗi tương ứng.

~~~text
function discoverRepository(repositoryRef, approvedJob):
    assert jobHasAuthorizedPurpose(approvedJob, "DOCUMENT_DISCOVERY")
    assert repositoryInApprovedScope(repositoryRef, approvedJob)

    for document in listDocumentsMetadataOnly(repositoryRef):
        if jobCancelled() or limitsExceeded():
            stopSafelyAndRecordCoverage()
            break

        docRef = createOpaqueReference(document)
        metadata = getMinimalMetadata(document)
        access = summarizeEffectiveAccess(document)

        catalog.upsert({
            documentRef: docRef,
            repositoryRef: repositoryRef,
            format: metadata.format,
            sizeBand: metadata.sizeBand,
            sharingScope: access.sharingScope,
            scanState: "DISCOVERED"
        })

        if not approvedJob.allowsContentInspection(document):
            catalog.mark(docRef, "METADATA_ONLY")
            continue

        try:
            with openReadOnlyStream(document) as stream:
                findings = inspectWithResourceLimits(
                    stream,
                    approvedDetectors = approvedJob.detectors,
                    saveFullText = false,
                    executeMacros = false
                )
            catalog.recordFindingSummary(
                docRef,
                types = findings.categories,
                confidence = findings.confidence,
                coverage = findings.coverage,
                reviewRequired = findings.hasSensitiveSignal
            )
        catch UnsupportedOrEncryptedDocument:
            catalog.mark(docRef, "UNREADABLE_REVIEW_REQUIRED")
        catch ParserFailure:
            catalog.mark(docRef, "SCAN_ERROR")
        finally:
            cleanupTemporaryArtifacts(docRef)

    scheduleOrphanCleanup()
    publishCoverageAndErrorMetricsWithoutDocumentContent()
~~~

**Lưu ý kỹ thuật:** Khối finally không được bảo đảm chạy nếu tiến trình bị dừng đột ngột; cần một cơ chế độc lập dọn artifact mồ côi. Kết quả scanner có thể bị lỗi, bỏ sót hoặc không đọc hết file; dữ liệu đầu ra phải ghi rõ coverage. Kiểm tra quyền truy cập hiệu lực trong các hệ thống có nhiều lớp ACL có thể phức tạp hơn hàm summarizeEffectiveAccess ở ví dụ.

Không dùng pipeline discovery làm đường vòng để cấp cho nhóm phân tích quyền xem tài liệu mà họ không được phép mở ở nguồn. Nếu cần xét nội dung cho mục đích quản trị, phải có thẩm quyền và kiểm soát riêng, đồng thời quản lý việc hiển thị kết quả.

## 15. Kiểm chứng độ bao phủ và chất lượng discovery

Một đợt quét “chạy thành công” không đồng nghĩa đã tìm đủ tài liệu hoặc đã nhận diện đúng nội dung nhạy cảm. Cần ghi các chỉ số và giới hạn:

| Chỉ số/kiểm tra | Ý nghĩa | Dấu hiệu cần điều tra |
| --- | --- | --- |
| **Nguồn đã kiểm kê / nguồn dự kiến** | Độ đầy đủ của repository inventory | Có nguồn chưa được cho phép hoặc chưa có connector. |
| **Số tệp phát hiện theo nguồn/loại** | Phân bố tài sản thực tế | File xuất/tạm tăng bất thường sau một release. |
| **Tỷ lệ quét nội dung thực sự** | Phần nội dung đã được parser xử lý | Nhiều file được chỉ đọc metadata nhưng báo cáo như đã quét đầy đủ. |
| **Tệp PARTIAL/UNREADABLE** | Phạm vi mù của detector | Nhiều scan ảnh, file nén, tài liệu có mật khẩu. |
| **Tỷ lệ finding cần review** | Khối lượng công việc xác minh | Tồn đọng làm nhãn PENDING_REVIEW không được xử lý. |
| **Precision/recall trên bộ mẫu đã duyệt** | Chất lượng tín hiệu nội dung | Thay phiên bản parser làm tăng bỏ sót hoặc báo sai. |
| **File có quyền chia sẻ rộng bất thường** | Rủi ro người đọc vượt mục đích | Tệp CONFIDENTIAL có link công khai hoặc người nhận ngoài. |
| **Bản sao không có owner** | Lỗ hổng trách nhiệm | Không ai chịu trách nhiệm xóa hoặc cấp quyền. |
| **Tệp quá thời hạn hoặc không có retention** | Rủi ro lưu giữ vượt nhu cầu | Bản xuất và staging không có expiry. |
| **Độ trễ cập nhật catalog** | Kết quả có phản ánh nguồn hiện tại? | Tài liệu đổi quyền/xóa nhưng nhãn và index chưa đồng bộ. |

### Các ca kiểm tra quan trọng

1. Tài liệu PDF có trang văn bản và trang scan: hệ thống ghi rõ phần được đọc, phần chưa được OCR.
2. ZIP chứa tài liệu nhạy cảm và file không hỗ trợ: scanner giới hạn độ sâu, không tự nhận định cả ZIP an toàn.
3. File chứa email giả trong hướng dẫn: detector có thể báo tín hiệu nhưng không tự kết luận đó là hồ sơ khách hàng thật.
4. File chứa token giả có marker test: hệ thống phát hiện theo phạm vi detector, không ghi nguyên token trong log.
5. Tài liệu được chuyển từ private sang public link: quyền chia sẻ được phát hiện thay đổi và kích hoạt review.
6. Job scanner bị dừng giữa chừng: catalog ghi PARTIAL/INTERRUPTED; file tạm được xử lý bởi sweeper.
7. Người dùng không có quyền xem nội dung: không thể đọc toàn văn từ catalog, index hoặc snippet của scanner.
8. Tệp được xóa ở nguồn: index/cache được cập nhật và backup được quản lý theo vòng đời; không báo xóa hoàn toàn khi chưa có bằng chứng.
9. Tệp mới được thêm sau đợt quét: có cơ chế quét tăng dần hoặc lịch rà soát phù hợp, không coi snapshot cũ là hiện trạng.

Sử dụng **tài liệu giả, định danh thử và token giả** trong bài test. Nếu phải dùng mẫu thực vì một ngoại lệ có căn cứ, cần được phê duyệt, giới hạn và xóa theo chính sách; không gửi toàn văn mẫu đó qua công cụ không phù hợp.

## 16. Tình huống thực hành: tài liệu hỗ trợ phân tán

Một doanh nghiệp bán hàng phát hiện những nơi lưu:

~~~text
support-drive:
  PDF hóa đơn, file đính kèm ticket, bản scan chứng từ
team-email:
  Email khách hàng, file đính kèm, chuỗi chuyển tiếp
analytics-staging:
  CSV xuất toàn bộ ticket để kiểm tra chất lượng
search-index:
  Trích đoạn nội dung tài liệu hỗ trợ
backup-archive:
  Snapshot của support-drive và email archive
test-repository:
  Một phần tài liệu production được sao chép để tái hiện lỗi
~~~

Nhóm bảo mật được giao mục tiêu: **“Xác định những tài liệu có contact data, giấy tờ định danh hoặc bí mật xác thực và đề xuất phạm vi lưu giữ, chia sẻ phù hợp”**. Một số tài liệu có thể chứa cả ba loại thông tin; một số file scan chưa thể trích xuất chữ bằng công cụ hiện tại.

### Yêu cầu

1. Xác định **nguồn, chủ sở hữu, quyền và mục đích** cần ghi vào discovery plan.
2. Đề xuất **quy trình quét tăng dần** và cách đánh dấu file chưa đọc được.
3. Mô tả những metadata nên ghi trong catalog mà **không sao chép nội dung gốc**.
4. Phân loại các tài sản theo nội dung và bối cảnh, nêu trường hợp cần review.
5. Xác định các bản sao và đường chia sẻ để xử lý khi một tài liệu phải xóa hoặc thu hồi quyền.
6. Nêu kiểm soát cho scanner, OCR, log, môi trường test và các bên nhận ngoài tổ chức.

### Hướng giải tham khảo

**Bước 1 – Phạm vi và thẩm quyền.** Ghi repositoryRef, owner, nhóm tài liệu, quyền người dùng và quyền scanner, mục đích discovery. Không tự quét hộp thư cá nhân hay thư mục ngoài phạm vi được phép. Kết quả quét thiếu quyền cần ghi NOT_SCANNED hoặc ACCESS_DENIED.

**Bước 2 – Quét hai tầng.** Trước tiên liệt kê metadata, quyền và bản sao; sau đó kiểm tra nội dung trong phạm vi được phê duyệt bằng parser phù hợp. Với file scan có trang chưa đọc hoặc ZIP lồng nhau vượt giới hạn, ghi PARTIAL/UNREADABLE kèm lý do và yêu cầu review, không tự coi là “không nhạy cảm”.

**Bước 3 – Catalog ít dữ liệu.** Chỉ lưu documentRef, sourceRef, owner, định dạng, trạng thái chia sẻ, nhãn đề xuất, loại finding, confidence, coverage, retentionPolicyRef và đường tham chiếu có quyền. Không lưu toàn bộ email, số định danh, token hoặc snippet chưa kiểm soát trong bảng kết quả.

**Bước 4 – Phân loại theo nội dung.** File hỗ trợ chứa email có thể cần mức CONFIDENTIAL trong ma trận tham khảo; giấy tờ định danh hoặc token có thể cần RESTRICTED. File đã mask hoặc chuyển sang test không tự giảm mức. Dữ liệu tổng hợp có thể được xem xét riêng sau đánh giá khả năng suy luận.

**Bước 5 – Xử lý bản sao.** Data map phải bao gồm drive, email, staging CSV, index/snippet, archive, backup và test repository. Nếu nguồn bị xóa hoặc đổi quyền, xác định các đích cần cập nhật/xử lý theo chính sách; ghi ngoại lệ của backup và nghĩa vụ lưu giữ thay vì khẳng định mọi bản sao đã biến mất.

**Bước 6 – Khắc phục và kiểm chứng.** Ưu tiên bỏ CSV thừa, giới hạn quyền chia sẻ, dùng dữ liệu giả trong test, không log nội dung tài liệu và kiểm tra đường tạo file OCR tạm. Nếu phát hiện token thật, thực hiện quy trình sự cố, đánh giá việc vô hiệu hóa/đổi bí mật và rà soát mọi nơi token có thể đã được sao chép.

## 17. Checklist tự đánh giá

- Tôi có phân biệt **document discovery, data inventory, classification và data mapping**?
- Phạm vi quét đã có **mục đích, quyền, owner, nguồn và giới hạn rõ ràng**?
- Tôi có xét cả **file server, cloud storage, email, ticket, backup, test, export, log và file tạm**?
- Metadata catalog có đủ để **truy vết tài sản và quyền chia sẻ**, nhưng không nhân bản thông tin nhạy cảm không cần thiết?
- Kết quả detector được xem là **tín hiệu có độ tin cậy và phạm vi giới hạn**, không tự động là kết luận cuối?
- File scan, mã hóa, nhúng, không hỗ trợ hoặc không đọc được có được gắn **trạng thái rõ ràng**?
- Khi OCR hoặc quét nội dung, có kiểm soát **tệp tạm, index, log, nhà cung cấp, quyền và retention**?
- Có phân biệt bản sao giống hệt, phiên bản, bản chuyển định dạng, bản trích đoạn và bản backup?
- Người dùng có quyền xem metadata nhưng không được xem nội dung có bị giới hạn **snippet và bản tìm kiếm** đúng không?
- Nhãn nhạy cảm được đánh giá theo **nội dung và ngữ cảnh**, không chỉ tên file, định dạng hoặc môi trường?
- Sau phát hiện, có quy trình **minimization, review, chia sẻ, retention, xóa và xử lý ngoại lệ**?
- Có chỉ số về **coverage, file chưa đọc, lỗi quét, review tồn đọng, quyền chia sẻ và bản sao quá hạn**?

**Kết quả học tập mong đợi:** người học có thể thiết kế quy trình document discovery trong môi trường có dữ liệu phi cấu trúc, lựa chọn phạm vi và phương pháp phát hiện an toàn, ghi metadata hữu ích mà không sao chép thừa nội dung, đề xuất phân loại có căn cứ, kết nối các bản sao với data map, đồng thời triển khai và kiểm chứng các quyết định về quyền truy cập, masking/redaction, retention và xóa xuyên suốt kho tài liệu, log, bản sao và môi trường kiểm thử.
