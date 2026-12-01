# Giảm archive – Tối thiểu hóa dữ liệu trong kho lưu trữ dài hạn

**Giảm archive (archive minimization)** là quá trình **giới hạn những gì được chuyển vào kho lưu trữ dài hạn, giảm dữ liệu đã lưu khi không còn cần thiết, và kiểm chứng vòng đời của các bản lưu**. Mục tiêu không đơn thuần là tiết kiệm dung lượng. Một archive chứa dữ liệu cá nhân, bí mật, file xuất và các phiên bản cũ tạo thêm bề mặt truy cập, rủi ro khôi phục sai dữ liệu, nghĩa vụ bảo vệ và công việc xóa về sau.

Ví dụ, một hệ thống hỗ trợ khách hàng tự động chuyển mọi ticket đã đóng cùng toàn bộ file đính kèm, lịch sử chat và bản ghi debug vào kho archive. Trong thực tế, phần lớn nhu cầu báo cáo chỉ cần mã ticket, nhóm lỗi, mốc xử lý và số lượng; những ảnh giấy tờ hoặc số điện thoại dán nhầm vào nội dung có thể không cần cho mục đích lưu trữ ấy. Thay vì lưu toàn bộ nguyên trạng, tổ chức nên **phân tách mục đích và nghĩa vụ**, xác định trường/bản ghi/file cần giữ, tạo bản rút gọn khi phù hợp và có đường xóa các phần dư thừa.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, giảm archive liên kết **kiểm kê, phân loại mức nhạy cảm, xác định mục đích sử dụng và phạm vi chia sẻ** với các biện pháp lưu trữ tối thiểu, masking/redaction, retention, xóa, cũng như bảo vệ log, bản sao, dữ liệu thử nghiệm và backup trong suốt vòng đời.

> **Nguyên tắc cốt lõi:** chuyển dữ liệu từ storage nóng sang cold/archive **không phải là xóa hoặc tối thiểu hóa**. Chỉ giảm archive khi có quyết định về **dữ liệu cần giữ, lý do giữ, thời gian giữ và cách chứng minh kết quả**.

## 1. Archive là gì, và khác backup ở đâu?

**Archive** thường là tập hồ sơ hoặc bản dữ liệu được giữ để phục vụ tra cứu lịch sử, đáp ứng nghĩa vụ, chứng minh giao dịch, đối soát, hoặc mục đích dài hạn đã xác định. Một archive có thể vẫn cho phép tìm kiếm, trích xuất và khôi phục từng hồ sơ. **Backup** thường phục vụ phục hồi khi hệ thống bị lỗi, mất dữ liệu hoặc sự cố vận hành. Hai loại có thể dùng cùng object storage nhưng mục tiêu, quyền, retention và đường xử lý phải được định nghĩa riêng.

| Khái niệm | Mục tiêu thường gặp | Ví dụ | Lưu ý về tối thiểu hóa |
| --- | --- | --- | --- |
| **Operational/primary storage** | Phục vụ giao dịch đang hoạt động | Database ticket đang mở | Chỉ lưu trường cần cho tác vụ hiện tại. |
| **Archive** | Lưu hồ sơ lịch sử có mục đích hoặc nghĩa vụ | Ticket đã đóng, chứng từ, hợp đồng | Giảm nội dung trước khi chuyển; có vòng đời và quyền riêng. |
| **Cold storage** | Tầng lưu ít truy cập, chi phí truy xuất khác | Object ở lớp lưu lạnh | Đây là **lựa chọn tầng lưu**, không tự chứng minh dữ liệu cần giữ. |
| **Backup/snapshot** | Phục hồi tình trạng hệ thống | Snapshot hằng ngày, backup bất biến | Không nhầm backup với kho hồ sơ cần tra cứu; kiểm soát restore. |
| **Replica** | Sẵn sàng cao hoặc phân phối đọc | Bản sao database, replication cross-region | Replica vẫn có thể chứa mọi dữ liệu nhạy cảm của nguồn. |
| **Export/staging** | Trao đổi hoặc xử lý tạm thời | CSV gửi phân tích, file trung gian | Thường cần TTL/cleanup ngắn và kiểm soát người nhận. |
| **Legal/records hold** | Bảo toàn một phạm vi tài liệu vì quyết định hợp lệ | Một tập hồ sơ liên quan tranh chấp | Chỉ giữ phần thuộc phạm vi được phê duyệt, có lịch review. |

Không nên dùng một nhãn duy nhất như ARCHIVED để ngụ ý **đã ẩn danh**, **không còn người đọc**, **đã hết mục đích** hoặc **được giữ vĩnh viễn**. Trạng thái lưu trữ và sensitivity label là hai chiều metadata khác nhau.

## 2. Vì sao archive thường phình to?

Archive có thể tăng rất nhanh ngay cả khi lượng dữ liệu nghiệp vụ đang hoạt động không tăng tương ứng.

| Nguyên nhân | Ví dụ | Rủi ro |
| --- | --- | --- |
| **Archive nguyên bản mọi dữ liệu** | Chuyển cả bảng khách hàng, ticket và attachment | Giữ các trường không phục vụ mục đích lưu hồ sơ. |
| **Không có retention trigger** | File vẫn còn vì không biết tính hạn từ ngày nào | Archive tăng vô hạn dù nghiệp vụ đã kết thúc. |
| **Lưu nhiều phiên bản** | Mỗi lần sửa hợp đồng tạo một bản copy | Tồn tại dữ liệu cũ, có thể chứa thông tin chưa được che. |
| **Export và nhập lại** | CSV được tải rồi upload vào kho lưu trữ | Nhân bản dữ liệu ngoài SoR, nhãn hoặc quyền bị mất. |
| **Dùng archive như backup** | Đẩy snapshot toàn database vào kho lịch sử | Không phân biệt phục hồi sự cố với lưu hồ sơ. |
| **Không dọn object phụ** | Thumbnail, OCR text, index và log đi kèm tài liệu | Dữ liệu gốc đã xóa nhưng bản phụ còn nguyên. |
| **Hold quá rộng hoặc không hết hạn review** | Giữ mọi file của một phòng ban vì một vụ việc | Lưu quá mức phạm vi cần bảo toàn. |
| **Lớp lưu lạnh bị hiểu là xóa** | Đổi storage class và đóng ticket xử lý | Dữ liệu vẫn tồn tại, có thể restore hoặc đọc lại. |
| **Quên bản sao ở đối tác** | Nhà cung cấp lưu file đính kèm sau xử lý | Không kiểm soát được thực trạng các đích nhận. |

Giảm archive phải bắt đầu từ câu hỏi **tài liệu nào vẫn cần tồn tại**, chứ không chỉ tìm nơi có giá lưu trữ rẻ hơn.

## 3. Phân loại nội dung và kiểm kê kho archive

Trước khi xóa hoặc biến đổi, phải biết archive chứa những gì. Việc kiểm kê có thể dùng metadata trước, chỉ đọc nội dung khi có phạm vi và quyền phù hợp.

| Metadata | Ý nghĩa |
| --- | --- |
| **archiveAssetRef/objectRef** | Định danh ổn định hoặc opaque reference, tránh dùng PII trong đường dẫn. |
| **sourceAssetRef/SoR** | Hệ thống nguồn và quan hệ với bản ghi gốc. |
| **recordClass** | Hồ sơ hỗ trợ, chứng từ, thông báo, file tạm hay dữ liệu khác. |
| **purposeRefs** | Lý do lưu hồ sơ và các mục đích còn hiệu lực. |
| **dataCategories** | CONTACT_DATA, IDENTITY_DATA, AUTH_SECRET, FINANCIAL_DATA, FREE_TEXT... |
| **sensitivity** | Nhãn mức nhạy cảm theo phiên bản vocabulary đã phê duyệt. |
| **dataOwner/technicalOwner** | Người quyết định nội dung và người thực thi vòng đời. |
| **createdAt/archivedAt/triggerAt** | Phân biệt ngày tạo, ngày chuyển archive và mốc bắt đầu tính retention. |
| **retentionPolicyRef/expiryStatus** | Quy tắc và trạng thái đến hạn theo purpose/nghĩa vụ. |
| **holdState/holdScopeRef** | Có hold hợp lệ, phạm vi và lịch rà soát không. |
| **version/copy lineage** | Bản lưu là phiên bản, bản chuyển định dạng hay bản sao của đối tượng nào. |
| **encryption/accessScope** | Biện pháp bảo vệ và nhóm được phép truy cập. |
| **deleteCapability** | Có xóa từng object, từng phiên bản hay chỉ theo vòng đời snapshot? |
| **lastReviewAt/actionOutcome** | Trạng thái kiểm tra và bằng chứng xử lý. |

Metadata cũng có thể nhạy cảm: tên file, đường dẫn, người tạo, ID khách hàng và snippet có thể liên kết đến người thật. Catalog không nên được công bố rộng chỉ vì nó **không lưu toàn văn**.

### Ba nhóm đầu vào phải phân biệt

1. **Đủ thông tin để quyết định:** có owner, purpose, record class, trigger và retention policy còn hiệu lực.
2. **Có dữ liệu nhưng thiếu căn cứ:** chưa biết mục đích, không rõ owner hoặc không đọc được định dạng; cần trạng thái PENDING_REVIEW.
3. **Đối tượng không thuộc phạm vi được phép:** không tự quét/xóa, ghi NOT_ASSESSED hoặc ACCESS_DENIED kèm lý do.

Không coi dữ liệu chưa được kiểm tra là an toàn hoặc đã hết retention chỉ vì một bộ quét không tìm thấy PII.

## 4. Xác định lý do giữ trước khi quyết định giảm

Một archive có thể phục vụ nhiều mục đích. Mỗi mục đích cần chỉ rõ **các trường hoặc hồ sơ cần giữ**, thay vì dùng một thời hạn cố định cho mọi dữ liệu trong kho.

| Mục đích | Thông tin có thể cần giữ | Dữ liệu thường cần cân nhắc loại bỏ |
| --- | --- | --- |
| **Đối soát giao dịch** | Mã giao dịch, trạng thái, mốc hoàn tất, trường chứng từ được yêu cầu | Thông tin liên hệ không liên quan, bản nháp trùng lặp. |
| **Thống kê vận hành** | Số lượng, loại sự kiện, kỳ, nhóm kết quả | Email, số điện thoại, địa chỉ và file đính kèm nguyên bản nếu không cần. |
| **Chứng minh quy trình hỗ trợ** | Mã ticket, loại lỗi, tác vụ, thời điểm, kết luận | OTP, token dán nhầm, file tải lên ngoài yêu cầu hỗ trợ. |
| **Điều tra an ninh có thẩm quyền** | Bằng chứng liên quan đến phạm vi vụ việc | Toàn bộ bản sao không liên quan hoặc giữ quá phạm vi hold. |
| **Lưu hồ sơ theo nghĩa vụ** | Trường và tài liệu thực sự được yêu cầu | Dữ liệu thừa được thêm do thiết kế form rộng. |
| **Phục hồi hệ thống** | Snapshot cần để đáp ứng mục tiêu phục hồi | Không nên nhân danh backup để lưu vô hạn mọi bản cũ. |

**Sensitivity không quyết định thời gian lưu.** Một access token RESTRICTED có thể cần hết hạn nhanh; một hồ sơ CONFIDENTIAL có thể cần giữ theo nghĩa vụ được xác minh; một tài liệu PUBLIC có thể hết mục đích và cần gỡ khỏi kho. Thời hạn phải dựa trên **mục đích, loại hồ sơ, căn cứ/nghĩa vụ và retention trigger**, không chỉ nhãn.

Khi có nhiều quy tắc cùng áp dụng, nên xét khả năng **tách bản dữ liệu**: chỉ giữ metadata audit tối thiểu cho mục đích truy vết thay vì toàn bộ attachment đã hết nhu cầu, nếu phù hợp chính sách. Không tự động chọn thời hạn dài nhất để giữ mọi nội dung.

## 5. Giảm dữ liệu ngay trước khi chuyển sang archive

**Pre-archive minimization** thường an toàn và hiệu quả hơn dọn kho đã lưu lâu vì có đầy đủ ngữ cảnh nghiệp vụ tại thời điểm đóng hồ sơ.

### Quy trình đề xuất

1. **Nhận sự kiện nghiệp vụ từ SoR:** ticket đóng, đơn hoàn tất, hợp đồng kết thúc hoặc báo cáo chốt kỳ.
2. **Kiểm tra purpose và retention class:** dữ liệu nào cần archive, thời hạn bắt đầu từ trigger nào.
3. **Xác định field/file allowlist:** chỉ những thuộc tính cần cho hồ sơ lưu mới được chuyển.
4. **Loại dữ liệu ngoài mục đích:** token, trường không liên quan, bản nháp hoặc file tạm khi có đủ điều kiện.
5. **Giảm độ chi tiết:** tổng hợp, loại định danh, redaction hoặc giữ tham chiếu thay vì giá trị gốc khi đáp ứng mục đích.
6. **Đánh giá bản lưu dẫn xuất:** classification và nguy cơ liên kết/tái nhận diện; không tự coi masking là ẩn danh.
7. **Áp dụng quyền, mã hóa và integrity phù hợp:** dựa trên nhãn và đối tượng được phép đọc.
8. **Gắn retention/hold/version:** tạo metadata có owner, trigger và policyRef rõ ràng.
9. **Kiểm tra tính hoàn chỉnh cần thiết:** với hồ sơ có nghĩa vụ lưu giữ, không xóa mất những thành phần bắt buộc.
10. **Chỉ ghi bản lưu đã duyệt** và đối soát kết quả; không lưu song song bản thô không cần chỉ để “dự phòng”.

### Ví dụ hồ sơ hỗ trợ trước và sau

**Bản vận hành** có thể chứa nhiều thông tin phục vụ xử lý ticket:

~~~json
{
  "ticketRef": "T-508",
  "accountRef": "C-91",
  "contactEmail": "customer@example.test",
  "phone": "+84xxxxxxxxx",
  "issueType": "DELIVERY_DELAY",
  "freeText": "<noi-dung-ho-tro-day-du>",
  "attachments": ["screenshot-1.png", "draft-notes.pdf"],
  "openedAt": "2026-10-21T09:00:00Z",
  "closedAt": "2026-10-24T15:00:00Z",
  "resolutionCode": "CARRIER_UPDATED"
}
~~~

Nếu chính sách lưu vết xử lý chỉ cần dữ liệu tổng hợp về kết quả, **bản archive đề xuất** có thể là:

~~~json
{
  "ticketRef": "T-508",
  "issueType": "DELIVERY_DELAY",
  "openedAt": "2026-10-21T09:00:00Z",
  "closedAt": "2026-10-24T15:00:00Z",
  "resolutionCode": "CARRIER_UPDATED",
  "recordClass": "SUPPORT_RESOLUTION_RECORD",
  "retentionPolicyRef": "APPROVED_SUPPORT_RECORD_RETENTION"
}
~~~

Ví dụ này **không nói rằng mọi ticket thực tế có thể bỏ toàn bộ nội dung và attachment**. Với khiếu nại, nghĩa vụ chứng từ hoặc tranh chấp, một số tài liệu cần giữ theo phạm vi riêng. Điểm quan trọng là **quyết định giữ theo mục đích và căn cứ**, không tự động copy mọi trường.

## 6. Giảm kho archive đã tồn tại

Với archive cũ, tổ chức thường thiếu metadata hoặc đang có nhiều bản sao. Phải thực hiện **review và xử lý theo đợt có giới hạn**, không chạy một lệnh xóa hàng loạt dựa vào tuổi file.

| Bước | Công việc | Kết quả mong đợi |
| --- | --- | --- |
| **1. Khảo sát** | Liệt kê repository, object, phiên bản, owner, quyền, dung lượng, hold | Inventory có trạng thái coverage và các lỗ hổng. |
| **2. Phân nhóm** | Theo record class, purpose, sensitivity, ngày và nguồn | Nhóm có quy tắc chung, nhóm cần review riêng. |
| **3. Xác minh thời hạn** | Lấy trigger từ nguồn đáng tin cậy, áp dụng retention policy | Quyết định DUE, NOT_DUE, HOLD hoặc REVIEW_REQUIRED. |
| **4. Xác định bản sao** | Phân tích lineage, export, index, thumbnail, phiên bản | Kế hoạch xử lý các đích, không chỉ một bucket. |
| **5. Lập dry-run** | Tạo danh sách tham chiếu và tác vụ dự kiến không thực thi xóa | Data owner có thể rà soát tác động. |
| **6. Phê duyệt** | Kiểm tra nghĩa vụ, quyền, hold, số lượng và rủi ro | DecisionRef và phạm vi hành động rõ. |
| **7. Thực thi có phân đoạn** | Purge, transform, loại version hoặc archive lại phần tối thiểu | Job giới hạn phạm vi, quyền và tốc độ. |
| **8. Đối soát** | Xác minh SoR, object versions, index, bản phụ và kết quả lỗi | Bằng chứng hoàn thành hoặc ngoại lệ chưa xử lý. |
| **9. Ngăn tái diễn** | Sửa luồng pre-archive, schema, lifecycle/TTL và kiểm soát export | Không tiếp tục tạo cùng loại dữ liệu thừa. |

**Giảm archive cũ** có thể bao gồm xóa những bản đã hết hạn, loại bản sao giống nhau, thay bản thô bằng bản ít trường hơn hoặc rút bớt quyền truy cập trong lúc chờ quyết định. Không phải mọi trường hợp đều được phép xóa ngay; cần xem hồ sơ có nghĩa vụ giữ lại hoặc legal hold hay không.

## 7. Deduplication, phiên bản và snapshot

Archive thường có nhiều bản tương tự nhau nhưng quan hệ giữa chúng không đồng nhất.

| Quan hệ | Ví dụ | Cách đánh giá |
| --- | --- | --- |
| **Trùng byte** | Hai PDF giống hệt được copy vào hai thư mục | Hash có thể hỗ trợ tìm bản trùng; còn phải kiểm tra ownership và retention. |
| **Phiên bản tài liệu** | Hợp đồng nháp, đã sửa, đã ký | Không tự xóa các phiên bản cần cho mục đích/nghĩa vụ. |
| **Bản chuyển định dạng** | DOCX xuất sang PDF, PDF scan có OCR text | Nội dung, metadata, chú thích có thể khác nhau; cần so sánh. |
| **Bản trích đoạn** | Nội dung email được dán vào ticket | Có thể còn PII dù hash toàn file khác. |
| **Object version** | Object store có versioning hoặc delete marker | Xóa “bản hiện hành” có thể không xóa các version cũ. |
| **Database snapshot** | Snapshot toàn bộ bảng tại nhiều thời điểm | Không coi snapshot là tập hồ sơ độc lập có thể giữ vô hạn. |
| **Compressed bundle** | ZIP nhiều file đính kèm | Nén không loại dữ liệu thừa hay quyền đọc sau giải nén. |

**Hash không chứng minh ẩn danh hay dữ liệu tương đương nghiệp vụ.** Hash của file có thể hỗ trợ kiểm tra trùng byte, nhưng việc hai file giống nhau không tự cho phép xóa một bản nếu hai bên có nghĩa vụ giữ chứng cứ độc lập. Ngược lại, hai file chỉ khác vài ký tự vẫn có thể chứa cùng dữ liệu nhạy cảm.

### Với object versioning

Một thao tác DELETE có thể tạo delete marker trong khi phiên bản cũ vẫn tồn tại. Muốn giảm dung lượng và rủi ro thật sự, cần đánh giá **noncurrent versions**, retention, object lock, replication và khả năng purge của nhà cung cấp. Không dựa vào việc object đã biến mất khỏi danh sách mặc định để kết luận mọi byte đã bị loại.

## 8. Nén, tiering và mã hóa không thay thế minimization

| Biện pháp | Giá trị chính | Không giải quyết được |
| --- | --- | --- |
| **Compression** | Giảm dung lượng vật lý | Không làm giảm số hồ sơ hoặc thông tin có thể khôi phục. |
| **Deduplication** | Giảm trùng byte/bản lưu vật lý | Không thay quyết định loại trường dư hoặc vòng đời logic. |
| **Cold tiering** | Chuyển sang lớp lưu ít truy cập | Không rút ngắn retention hay xóa dữ liệu nhạy cảm. |
| **Encryption** | Giảm nguy cơ lộ khi lưu/truyền nếu quản lý khóa đúng | Không làm việc thu thập/lưu giữ quá mức trở thành cần thiết. |
| **Masking/redaction** | Giảm nội dung hiển thị hoặc bản dẫn xuất | Bản gốc và bảng ánh xạ vẫn phải được quản lý. |
| **Aggregation** | Giữ số liệu đáp ứng một mục đích mà không cần từng hồ sơ | Có thể còn rủi ro suy luận nhóm nhỏ hoặc kết hợp nguồn. |
| **Deletion/disposal** | Loại bản lưu không còn cần theo quy trình | Phải xét hold, bản sao, nghĩa vụ và cơ chế thực thi. |

**Không nên đánh đồng giảm chi phí với giảm dữ liệu.** Một kho giảm 50% dung lượng nhờ nén nhưng vẫn khôi phục được toàn bộ hồ sơ cũ thì về mặt nội dung dữ liệu lưu trữ chưa được tối thiểu hóa tương ứng.

## 9. Legal hold, archive bất biến và các ngoại lệ

Một số kho dùng **WORM (write once, read many)**, object lock, immutable backup hoặc cơ chế lưu giữ không cho xóa trước thời hạn. Các cơ chế này có thể cần thiết cho tính toàn vẹn và yêu cầu bảo toàn nhưng làm thay đổi phương án minimization.

### Khi gặp hold hoặc cơ chế bất biến

1. **Xác minh cơ sở và phạm vi:** tài sản hoặc kỳ dữ liệu nào thực sự thuộc hold.
2. **Phân biệt hold với retention thường:** hold là ngoại lệ được phê duyệt, không đồng nghĩa mọi archive phải giữ dài hơn.
3. **Ghi owner, quyết định, thời điểm hiệu lực, điều kiện kết thúc và lịch review.**
4. **Hạn chế truy cập trong thời gian giữ:** không vì không thể xóa mà cho phép export hoặc dùng cho mục đích mới.
5. **Không hứa xóa tức thì nếu hệ thống bị khóa hợp lệ:** ghi trạng thái không thể purge và mốc xem xét lại.
6. **Khi hold kết thúc, đánh giá lại** các nghĩa vụ/mục đích còn lại rồi thực thi hành động theo chính sách hiện hành.

### Tối thiểu hóa vẫn có thể thực hiện mà không phá bất biến

- Giảm và kiểm tra dữ liệu **trước** khi ghi vào vùng WORM cho các hồ sơ mới.
- Giới hạn quyền xem, tìm kiếm và khôi phục đối với archive đang bị khóa.
- Ngăn phát sinh bản sao khác không cần thiết từ hồ sơ thuộc hold.
- Với bản dẫn xuất không thuộc hold, đánh giá xóa/giảm chi tiết theo policy riêng.
- Lập danh sách các object sẽ xử lý khi điều kiện giữ kết thúc; kiểm tra lại trước khi chạy.

**Không được lách yêu cầu bảo toàn** bằng cách phá khóa, sửa bằng chứng hoặc xóa dữ liệu có hold hợp lệ. Ngược lại, cũng không dùng một hold quá rộng và không được rà soát để tiếp tục giữ mọi dữ liệu không liên quan.

## 10. Archive và các bản sao liên quan

Giảm một object trong archive chưa đủ nếu cùng dữ liệu nằm ở những nơi khác:

~~~mermaid
flowchart TD
    A["SoR: ticket / đơn / tài liệu"] --> B["Pre-archive filter theo purpose và policy"]
    B --> C["Archive đã giảm trường và được gắn nhãn"]
    A --> E["Backup / snapshot"]
    A --> F["Search index / cache"]
    A --> G["File export / đối tác"]
    B --> H["Temporary staging / OCR / thumbnail"]
    C --> I["Archive replica / object versions"]
    C --> J["Truy vấn archive có kiểm soát"]
    K["Retention decision + hold registry"] --> L["Delete / reduce / restrict theo phạm vi"]
    L --> C
    L --> E
    L --> F
    L --> G
    L --> H
    L --> I
    L --> M["Đối soát và báo ngoại lệ"]
~~~

Đối với mỗi nhánh cần ghi **dữ liệu được chuyển, mục đích, owner, người nhận, nơi lưu, nhãn, thời hạn và khả năng xử lý**. Ví dụ:

- **Search index:** khi archive được redaction hoặc xóa, đoạn trích và cache tìm kiếm phải được đồng bộ hoặc chặn hiển thị.
- **Temporary staging:** file đóng gói, bản OCR, thumbnail và dữ liệu tạm cần cleanup kể cả khi pipeline lỗi.
- **File export:** có thể mất metadata nhãn; cần quyền, người nhận và thời hạn được phê duyệt.
- **Provider bên ngoài:** phải theo dõi phạm vi đã chuyển và cách nhận xác nhận xóa/trả dữ liệu khi hợp lệ.
- **Backup/snapshot:** thường có vòng đời khôi phục riêng và khả năng xóa chọn lọc khác archive.
- **Analytics/test:** không được giữ bản production đầy đủ chỉ vì tài liệu đã chuyển archive.

**Lineage cần bao gồm cả nơi không kiểm soát trực tiếp.** Nếu một đối tác giữ bản copy, báo cáo phải phân biệt “đã xử lý tại hệ thống của mình” và “đã nhận/kiểm chứng bằng chứng xử lý tại đối tác”.

## 11. Quyền truy cập và nhãn dữ liệu khi chuyển archive

Đưa một tài liệu vào archive không làm sensitivity tự giảm. Một file PDF chứa thông tin cá nhân vẫn có thể là CONFIDENTIAL; bản sao chứa access token thật cần xử lý như bí mật dù ở cold storage.

| Nhóm kiểm soát | Câu hỏi |
| --- | --- |
| **Classification** | Nội dung bản archive còn những category nào và mức nhạy cảm là gì? |
| **Purpose-bound access** | Ai được đọc/xuất để thực hiện mục đích lưu hồ sơ đã duyệt? |
| **Search/list permission** | Người dùng có thấy tên file, owner hoặc snippet nhạy cảm qua catalog? |
| **Export/restore** | Ai phê duyệt khôi phục hàng loạt hoặc download toàn tập? |
| **Encryption/key management** | Khóa, quyền giải mã, vòng đời và audit có phù hợp không? |
| **Read-only integrity** | Hồ sơ cần bảo toàn có dấu vết thay đổi và kiểm tra toàn vẹn không? |
| **Classification propagation** | Khi chuyển storage class hoặc export, nhãn có được giữ hoặc áp chính sách tương đương? |
| **Retained subset** | Bản rút gọn đã được đánh giá lại, không tự coi là PUBLIC chỉ vì ít trường? |

Người có quyền tra cứu một mã hồ sơ **không nhất thiết** cần quyền tải toàn bộ tập tài liệu lưu trữ. Nên tách quyền tìm metadata, xem bản masking, xem nội dung chi tiết, xuất hàng loạt và thực thi xóa.

**Tối thiểu hóa và bảo vệ dữ liệu là hai lớp bổ sung**: có những hồ sơ cần giữ hợp lệ nhưng phải được bảo vệ; có những nội dung dù đã mã hóa vẫn không nên tiếp tục lưu khi không còn mục đích.

## 12. Thiết kế policy cho archive có version

Metadata dưới đây là **ví dụ cấu trúc logic**, không phải cấu hình chạy trực tiếp trên một nền tảng. Thời hạn phải do chính sách được phê duyệt xác định, không lấy từ một nhãn nhạy cảm.

~~~yaml
archiveGovernance:
  registryRef: ARCHIVE_POLICY_REGISTRY
  version: "2.0"
  ownerRole: records_and_data_governance
  labelVocabularyRef: DATA_LABELS@2.0
  defaultWhenUnknown: PENDING_REVIEW
  requireApprovedPurpose: true
  requireRetentionTrigger: true
  denyClientControlledExpiryExtension: true

  classes:
    - id: SUPPORT_RESOLUTION_RECORD
      purposeRef: SUPPORT_AUDIT
      sourceRef: support-service
      trigger: TICKET_CLOSED_AT
      retentionPolicyRef: APPROVED_SUPPORT_RETENTION
      archiveFieldAllowlist:
        - ticketRef
        - issueType
        - openedAt
        - closedAt
        - resolutionCode
      attachmentHandling: REVIEW_SEPARATELY
      copyLineageRef: SUPPORT_ARCHIVE_LINEAGE
      onExpiry: DELETE_IF_NO_VALID_HOLD

    - id: DELIVERY_METRICS_AGGREGATE
      purposeRef: OPERATIONAL_REPORTING
      sourceRef: delivery-reporting
      trigger: REPORT_APPROVED_AT
      retentionPolicyRef: APPROVED_REPORT_RETENTION
      archiveFieldAllowlist:
        - reportPeriod
        - region
        - completedCount
        - delayedCount
      smallGroupRiskReview: true
      onExpiry: DELETE_IF_NO_VALID_HOLD

  holdRegistryRef: APPROVED_ARCHIVE_HOLDS
  versioning:
    includeNoncurrentVersions: true
    verifyReplicationTargets: true

  execution:
    dryRunBeforeBulkDelete: true
    requireRecheckBeforeAction: true
    idempotentActions: true
    verifyCopyOutcomes: true
    auditMode: REFERENCES_AND_COUNTS_ONLY

  controls:
    archiveReadPolicyRef: ARCHIVE_READ_ACCESS
    exportPolicyRef: ARCHIVE_EXPORT_REVIEW
    keyManagementPolicyRef: ARCHIVE_ENCRYPTION_KEYS
~~~

**Giải thích:** retentionPolicyRef trỏ đến thời hạn đã được duyệt; archiveFieldAllowlist cho biết những trường được giữ trong bản dẫn xuất theo mục đích. Không nên áp dụng danh sách trường một cách máy móc nếu một hồ sơ cụ thể đang có nghĩa vụ chứng cứ khác. Giá trị attachmentHandling=REVIEW_SEPARATELY nhấn mạnh file đính kèm có thể có **nội dung và vòng đời riêng**.

### Ví dụ catalog cho một object archive

~~~yaml
archiveAsset:
  archiveObjectRef: archive-opaque-ref-081
  sourceAssetRef: ticket-T508
  sourceSystem: support-service
  archiveClass: SUPPORT_RESOLUTION_RECORD
  purposeRefs: [SUPPORT_AUDIT]
  dataOwner: support_operations
  sensitivity: CONFIDENTIAL
  vocabularyRef: DATA_LABELS@2.0
  categories: [TRANSACTION_DATA]
  retentionPolicyRef: APPROVED_SUPPORT_RETENTION
  retentionTriggerRef: ticket-closed-event-508
  holdState: NONE
  reviewStatus: APPROVED
  archivePolicyRef: ARCHIVE_POLICY_REGISTRY@2.0
  lineageRef: SUPPORT_ARCHIVE_LINEAGE
  objectVersionRef: version-3
  dispositionStatus: NOT_DUE
  verifiedAt: "2026-11-30T08:00:00Z"
~~~

Mẫu dùng các định danh giả. Trong hệ thống thật, reviewStatus và verifiedAt chỉ được ghi khi có bằng chứng tương ứng; không dùng trạng thái tự khai báo để cấp quyền hoặc xác nhận đã xóa.

## 13. Quy trình ra quyết định và xử lý archive

~~~mermaid
flowchart TD
    A["Lấy asset đã kiểm kê + lineage"] --> B["Đối chiếu purpose, record class và retention"]
    B --> C{"Thông tin chính sách đã đủ?"}
    C -->|Chưa| R["PENDING_REVIEW, không tự xóa / nới quyền"]
    C -->|Đủ| D{"Có hold hợp lệ trong phạm vi?"}
    D -->|Có| H["Giữ đúng phạm vi, hạn chế truy cập, lên lịch review"]
    D -->|Không| E{"Đã đến hạn xử lý?"}
    E -->|Chưa| F["Tiếp tục giữ phần cần thiết và giám sát"]
    E -->|Rồi| G["Dry-run và phê duyệt hành động"]
    G --> I["Purge / redact / thay bằng bản rút gọn"]
    I --> J["Xử lý version, index, cache và các bản sao"]
    J --> K{"Đã có bằng chứng đủ các đích?"}
    K -->|Chưa| L["FAILED/PARTIAL, retry và ngoại lệ"]
    L --> J
    K -->|Có| M["Audit tối thiểu, đóng tác vụ"]
~~~

### Mã giả có rào chắn giữ/xóa

~~~text
function minimizeArchivedAsset(assetRef, authorizedJob):
    assertAuthorizedRetentionWorker(authorizedJob)

    asset = trustedArchiveCatalog.get(assetRef)
    if asset is null:
        reportSafeError(assetRef, "NOT_FOUND")
        return

    policy = trustedPolicyRegistry.resolve(asset.archivePolicyRef)
    if policy is null or not policy.approved:
        markForReview(assetRef, "UNKNOWN_POLICY")
        return

    decision = policy.evaluate(
        asset = asset,
        purposeRefs = asset.approvedPurposes,
        trigger = trustedSoR.getVerifiedTrigger(asset.sourceAssetRef),
        holds = trustedHoldRegistry.getActiveScopedHolds(assetRef),
        objectVersions = trustedStorage.listRelevantVersions(assetRef)
    )

    if decision.status == "REVIEW_REQUIRED":
        markForReview(assetRef, decision.reason)
        return

    if decision.status == "HOLD_ACTIVE" or not decision.isDue:
        recordSafeState(assetRef, decision.status)
        return

    approvedAction = requireApprovedDispositionDecision(decision)
    assertPolicyAndHoldStillValid(assetRef, approvedAction)

    result = trustedStorage.applyIdempotentAction(
        assetRef = assetRef,
        expectedRevision = asset.revision,
        action = approvedAction.action,
        scope = approvedAction.scope
    )

    copyOutcomes = reconcileApprovedCopyTargets(
        lineageRef = asset.lineageRef,
        action = approvedAction.action
    )

    auditWithoutPayload(
        assetRef, approvedAction.policyRef, result, copyOutcomes
    )
    if not allRequiredTargetsVerified(copyOutcomes):
        markIncompleteAndScheduleReview(assetRef)
~~~

**Mã giả không phải hệ thống lưu trữ hoàn chỉnh.** Thực tế cần kiểm soát concurrency, phân vùng tenant, rate limit, quyền xóa, object lock, immutable snapshots, retry, versioned delete và giao dịch bất đồng bộ. Quan trọng là kiểm tra **policy/hold một lần nữa ngay trước hành động**, không chỉ tại thời điểm scheduler chọn job.

Không được đánh dấu COMPLETED khi chỉ gọi API xóa thành công ở một bucket mà các object version hoặc bản sao quan trọng vẫn chưa được xác minh.

## 14. Đặc biệt thận trọng với cryptographic erasure

**Cryptographic erasure** là cách làm dữ liệu được mã hóa trở nên không thể giải mã bằng cách loại bỏ khóa giải mã cần thiết, khi kiến trúc và điều kiện áp dụng cho phép. Phương pháp này đôi khi hữu ích với dữ liệu bất biến hoặc lưu trong các bản sao khó xóa chọn lọc.

Tuy nhiên:

- Cần xác minh dữ liệu thực sự được mã hóa bằng **khóa phù hợp với phạm vi cần hủy**; một khóa chung bảo vệ nhiều đối tượng không thể tự hủy mà không ảnh hưởng dữ liệu cần giữ.
- Phải xem khóa có **bản sao, escrow, backup hoặc cache** nào còn dùng được không.
- Các bản plaintext, index, log, thumbnail và export không được bảo vệ bởi cùng khóa vẫn có thể tồn tại.
- Cần xác định nghĩa vụ, yêu cầu bảo toàn và khả năng chứng minh kết quả; **hủy khóa không mặc nhiên tương đương mọi hình thức xóa vật lý hay đáp ứng mọi quy định**.
- Nếu có hold hoặc yêu cầu không được hủy chứng cứ, không sử dụng cryptographic erasure để lách cơ chế đó.

Đừng ghi báo cáo “đã xóa hoàn toàn” chỉ vì một tác vụ quản lý khóa trả về thành công. Kết luận phải dựa trên thiết kế mã hóa, phạm vi dữ liệu, bản sao và cách kiểm chứng phù hợp.

## 15. Retention clock và những thời điểm dễ tính sai

Thời gian lưu archive có thể được tính từ **ngày đóng ticket, ngày giao dịch hoàn tất, ngày hợp đồng kết thúc, ngày chốt báo cáo hoặc sự kiện được chính sách quy định**. Ngày chuyển dữ liệu vào archive thường **không phải** điểm bắt đầu retention mặc định.

| Trường hợp | Câu hỏi | Rủi ro |
| --- | --- | --- |
| Archive được tạo muộn | Trigger là ngày đóng hồ sơ hay ngày job chạy? | Dùng archivedAt có thể kéo dài retention ngoài dự kiến. |
| Ticket mở lại | Mốc bắt đầu có thay đổi theo lần đóng sau không? | Dùng updatedAt hoặc createdAt tùy tiện có thể sai. |
| Migrate sang kho mới | Có được reset expiry khi đổi storage class không? | Bản copy mới có thể tồn tại thêm nhiều năm vô căn cứ. |
| Hợp đồng có nhiều lần gia hạn | Sự kiện kết thúc nào có thẩm quyền? | Xóa sớm hoặc giữ thừa. |
| Một object chứa nhiều hồ sơ | Các record có cùng trigger và nghĩa vụ không? | TTL theo object có thể không phù hợp mọi phần. |
| Hold được gỡ | Có phải bắt đầu lại đồng hồ không? | Tự gia hạn retention nếu không có căn cứ. |

Nếu không xác định được trigger, phải chuyển review; không tự dùng ngày upload hay ngày copy làm thời điểm tính hạn.

## 16. Backup và restore sau khi giảm archive

Archive và backup có thể giao nhau nhưng cần quản lý khác nhau:

1. **Archive** là bản dữ liệu được giữ có chủ đích, có thể được đọc để phục vụ hồ sơ lịch sử.
2. **Backup** là phương tiện phục hồi hệ thống; thường có snapshot nhiều thời điểm và giới hạn xóa chọn lọc.
3. **Replica** giữ bản sao để tăng khả năng phục vụ, thường cần đồng bộ thay đổi từ nguồn.

Khi giảm archive, phải xác định backup nào chứa bản archive cũ. Có thể không thực hiện được xóa từng bản ghi ngay trong snapshot bất biến; khi đó cần ghi **giới hạn, lịch hết hạn, quyền restore và quy trình tái áp dụng quyết định xử lý sau khi khôi phục**.

### Quy trình restore an toàn

- Phê duyệt người thực hiện và lý do restore.
- Khôi phục trong vùng kiểm soát phù hợp với nhãn của nội dung.
- Đối chiếu catalog, policy version và các quyết định xóa/sửa/hold đã có hiệu lực từ thời điểm snapshot.
- Không mở lại quyền đọc/export dựa trên ACL cũ mà chưa kiểm tra.
- Chặn phục hồi các bản sao đã được xử lý hợp lệ vào đường phục vụ thông thường nếu chưa đối soát.
- Ghi kết quả, ngoại lệ và xử lý dữ liệu tạm sau restore.

Không nên thiết kế archive như một **đường vòng** để khôi phục những dữ liệu đã được xóa khỏi SoR vì hết mục đích.

## 17. Giảm archive của log, file test và tài liệu phi cấu trúc

Những loại dữ liệu này thường khó phân loại hoặc dễ sinh bản sao ngoài ý muốn.

### Log và sự kiện

Log phục vụ vận hành hoặc bảo mật không nên tự archive nguyên request body, OTP, access token, địa chỉ hoặc ảnh upload. Có thể giữ **event type, thời điểm, correlationRef, mã kết quả và policyRef** khi đủ cho nhu cầu kiểm tra. Nếu một phần log phải được lưu theo nghĩa vụ riêng, vẫn cần loại dữ liệu vượt mục đích và bảo vệ bản lưu phù hợp.

~~~json
{
  "event": "archive_minimization_completed",
  "assetRef": "archive-opaque-ref-081",
  "policyRef": "ARCHIVE_POLICY_REGISTRY@2.0",
  "action": "REMOVE_EXPIRED_COPY",
  "result": "SUCCESS",
  "verifiedTargets": 3,
  "pendingTargets": 0
}
~~~

Sự kiện không chứa nội dung đã xóa. Nhưng assetRef vẫn có thể liên kết đến người thật qua catalog, nên audit cũng cần quyền, thời hạn và giới hạn truy cập.

### Tài liệu phi cấu trúc

PDF, scan, ZIP, bảng tính hoặc file đính kèm có thể chứa dữ liệu không được khai báo trong schema. **Không chỉ dựa vào tên file hoặc phần mở rộng** để xác định an toàn. Có thể dùng document discovery, metadata và quét nội dung có quyền để đề xuất nhãn; file PARTIAL/UNREADABLE cần review, không tự đưa vào bản archive công khai.

Với tài liệu được redaction, cần xem bản gốc, bản thumbnail, OCR text, bản chuyển định dạng và index đã được xử lý tương ứng chưa. Không coi việc che bằng lớp hình ảnh ở trình xem PDF là loại bỏ vĩnh viễn nội dung bên dưới.

### Dev/test và mô hình dữ liệu

Không nên copy archive production đầy đủ sang test chỉ để tái hiện một lỗi cũ. Ưu tiên **synthetic data**, fixture đã giảm trường hoặc mẫu được duyệt có thời hạn. Dataset phục vụ đánh giá mô hình, checkpoint, notebook và các bản export test cũng cần có owner, mục đích, quyền và cleanup.

**Môi trường test không làm nhãn nhạy cảm tự giảm**; bản scan giấy tờ hoặc token thật vẫn có rủi ro như nội dung nguồn.

## 18. Chỉ số đo và kiểm thử archive minimization

Đo kết quả phải phân biệt **giảm byte**, **giảm bản sao** và **giảm dữ liệu nhạy cảm thực sự còn giữ**.

| Chỉ số | Ý nghĩa | Cảnh báo khi |
| --- | --- | --- |
| **Archive assets có owner/purpose/retention** | Mức độ quản trị vòng đời | Nhiều file không xác định được lý do giữ. |
| **Dữ liệu quá hạn chưa xử lý** | Khối lượng và tuổi của đối tượng đã đến hạn | Backlog tồn tại nhưng job vẫn báo hoàn tất. |
| **Raw-to-minimized payload ratio** | Mức giảm trường/nội dung so với bản nguyên | Tỷ lệ nhỏ nhưng vẫn giữ PII không phục vụ purpose. |
| **Số bản sao/phiên bản trên mỗi asset** | Mức trùng lặp và đường xóa | Version cũ tăng dù bản hiện hành đã hết hạn. |
| **Copy reconciliation coverage** | Bao nhiêu đích đã có kết quả kiểm chứng | Có đích ngoài tổ chức hoặc object version chưa kiểm tra. |
| **Hold không có ngày review** | Rủi ro giữ dữ liệu vì ngoại lệ không được giám sát | Hold mở vô thời hạn hoặc áp phạm vi quá rộng. |
| **Archive access/export events** | Ai đọc hoặc xuất dữ liệu lưu trữ | Quyền xuất hàng loạt mở rộng ngoài mục đích. |
| **Restore policy mismatch** | Phục hồi bản đã có quyết định giảm/xóa | Snapshot cũ đưa dữ liệu về production trái chính sách. |
| **Temporary artifact TTL** | File staging, OCR, index còn tồn tại quá hạn | Dữ liệu phụ sống lâu hơn tài liệu gốc. |
| **Disposal success vs partial/failed** | Tỷ lệ xử lý hoàn tất thật | Số job thành công cao nhưng còn bản sao chưa đối soát. |

### Bộ ca kiểm tra tối thiểu

1. **Archive đúng allowlist:** bản hỗ trợ lưu trữ không chứa email, điện thoại hoặc file không cần cho mục đích đã duyệt.
2. **Nhiều mục đích:** một hồ sơ có mục đích đã kết thúc nhưng nghĩa vụ khác còn hiệu lực; chỉ giữ phần phù hợp.
3. **Trigger đúng:** ngày archivedAt không làm reset retention clock.
4. **Legal hold có phạm vi:** không xử lý đối tượng thuộc hold, nhưng cũng không kéo dài mọi đối tượng ngoài phạm vi.
5. **Unknown metadata:** thiếu owner, policy hoặc trigger dẫn tới review, không xóa tùy tiện.
6. **Object versioning:** purge được kiểm tra với noncurrent versions và delete marker khi áp dụng.
7. **Replica/backup:** ghi rõ các đích chưa xử lý hoặc xử lý theo lịch riêng, không báo xóa toàn diện.
8. **Job xóa chạy lại:** idempotent, không xóa nhầm hồ sơ khác hay tenant khác.
9. **Crash giữa chừng:** retry/reconcile có trạng thái PARTIAL và không để file tạm tồn tại vô hạn.
10. **Restore:** dữ liệu đã được xử lý theo quyết định mới không tự được đưa lại vào đường truy cập chính.
11. **File scan/OCR:** file được gắn UNREADABLE hoặc PARTIAL không bị hạ nhãn chỉ vì detector không đọc được.
12. **Export:** người chỉ có quyền tìm catalog không thể tải toàn bộ archive hoặc bỏ qua masking.
13. **Dữ liệu test:** không còn archive production nguyên bản trong fixture hoặc log test khi không được duyệt.
14. **Audit:** sự kiện xóa lưu assetRef và kết quả, không ghi lại nội dung đã xóa.

Trong thử nghiệm, dùng **dữ liệu giả và token giả** khi có thể; không tạo thêm kho thật chứa PII để kiểm tra pipeline giảm dữ liệu.

## 19. Bài tập tình huống: giảm archive cho nền tảng hỗ trợ khách hàng

Một doanh nghiệp bán hàng có các kho:

~~~text
support-database:
  ticketId, accountId, contactEmail, customerMessage,
  status, createdAt, closedAt, resolutionCode

support-archive:
  mọi ticket đã đóng + toàn bộ attachment nguyên bản
  versioning = enabled
  thời hạn = chưa định nghĩa theo purpose

search-index:
  full-text ticket và một số attachment OCR

analytics-export:
  CSV hằng tháng gồm ticketId, email, message, resolutionCode

backup:
  snapshot support-database và support-archive

test-environment:
  bản copy archive của tháng trước

business-goals:
  1) báo cáo loại yêu cầu và thời gian xử lý
  2) giữ hồ sơ cần thiết cho yêu cầu hỗ trợ/tranh chấp hợp lệ
  3) tìm ticket được phép tra cứu khi cần
~~~

Đội vận hành đề xuất chuyển toàn bộ support-archive sang cold storage và nén ZIP để “hoàn thành data minimization”, đồng thời đặt retention tất cả dữ liệu CONFIDENTIAL bằng một thời gian cố định không dựa trên loại hồ sơ.

### Yêu cầu

1. Chỉ ra tại sao **cold tiering và nén ZIP** không đủ để giảm dữ liệu.
2. Thiết kế **archive field allowlist** hoặc bản tổng hợp cho mục tiêu báo cáo loại yêu cầu.
3. Xác định tài sản nào cần **retention review** trước khi xóa, nhất là ticket đang có tranh chấp.
4. Lập **data map** gồm archive, index, export, backup, test, attachment và phiên bản object.
5. Nêu cơ chế xử lý khi hồ sơ đến hạn nhưng có **hold hợp lệ**.
6. Đề xuất **dry-run, phê duyệt, thực thi, đối soát** và bằng chứng hoàn thành.
7. Chọn metric và ca kiểm tra để ngăn kho archive tiếp tục phình to.

### Gợi ý lời giải

**Câu 1 – Không nhầm giảm byte với giảm dữ liệu.** Nén và chuyển tầng giảm chi phí hoặc thời gian truy cập, nhưng toàn bộ email, free text và file vẫn có thể được giải nén/khôi phục. Để giảm rủi ro cần quyết định **thông tin nào không còn cần tồn tại**.

**Câu 2 – Bản tổng hợp.** Với mục tiêu báo cáo, có thể chỉ cần kỳ, issueType, resolutionCode, số ticket, thời gian xử lý tổng hợp và các dimension đã được đánh giá rủi ro nhóm nhỏ. Không cần email, message hay attachment nguyên bản. Bản tổng hợp phải được phân loại riêng theo khả năng liên kết.

**Câu 3 – Hồ sơ cần giữ.** Ticket có khiếu nại hoặc nghĩa vụ rõ cần review; các phần được giữ phải có purposeRef, recordClass, trigger, retentionPolicyRef, owner và điều kiện. Không xóa mọi ticket theo tuổi object và cũng không giữ toàn bộ trường vô thời hạn.

**Câu 4 – Bản sao.** Archive có object versioning; search index có full text/OCR; CSV export chứa email/message; backup có snapshot; test copy chứa dữ liệu thật. Tất cả cần được xác định owner, quyền, vòng đời và khả năng xóa/restore.

**Câu 5 – Hold.** Chỉ hoãn xóa phần được hold hợp lệ; hạn chế quyền, theo dõi review date và áp dụng chính sách sau khi hold được gỡ. Không lách cơ chế bất biến hoặc tự xem mọi hồ sơ cùng nhóm là thuộc hold.

**Câu 6 – Workflow.** Kiểm kê và chạy dry-run theo policy, người có thẩm quyền duyệt, worker xóa/biến đổi theo phiên bản có kiểm tra hold, xử lý bản sao, ghi trạng thái PARTIAL khi còn đích lỗi; audit chỉ lưu tham chiếu và outcome.

**Câu 7 – Kiểm chứng.** Đo số asset quá hạn, bản copy/version, phần trăm có retention rule, mức giảm trường nhạy cảm, số hold chưa review, trạng thái purge và restore. Test job idempotency, file PDF chưa đọc được, version cũ, snapshot và dữ liệu test.

## 20. Những sai lầm phổ biến

| Sai lầm | Vì sao không đúng | Cách làm đúng |
| --- | --- | --- |
| Archive = dữ liệu không còn nhạy cảm | Nội dung vẫn chứa PII hoặc bí mật | Phân loại theo dữ liệu thực và kiểm soát quyền. |
| Chuyển cold tier là xóa | Object vẫn tồn tại, có thể truy xuất lại | Tách tiering khỏi retention/disposal. |
| Nén hoặc mã hóa là tối thiểu hóa | Nội dung thừa vẫn có thể khôi phục | Loại trường/bản sao không cần theo purpose. |
| Giữ mọi thứ vì biết đâu cần | Không xác định được mục đích và điểm kết thúc | Record class, purpose, nghĩa vụ, trigger rõ. |
| Xóa dựa vào archivedAt | Có thể sai retention clock | Lấy trigger từ nguồn có thẩm quyền. |
| Nhãn RESTRICTED phải giữ lâu nhất | Nhãn nói về tác động, không phải số năm | Retention policy độc lập theo mục đích. |
| Xóa object hiện hành là đã xóa hết | Noncurrent version, replica, index vẫn còn | Xem từng phiên bản và đích bản sao. |
| Hash trùng nên có thể xóa mọi bản giống | Có thể có phạm vi nghĩa vụ khác nhau | Kiểm tra owner, hold và mục đích từng bản. |
| Hold không bao giờ hết | Dễ kéo dài dữ liệu ngoài phạm vi | Hold có phê duyệt, scope và ngày review. |
| Job success là bằng chứng xóa toàn diện | Có thể còn partner/backup chưa xử lý | Reconciliation và báo trạng thái theo đích. |
| Khôi phục backup là xong | Dữ liệu đã hết hạn có thể xuất hiện lại | Reapply quyết định xử lý và quyền hiện hành. |
| Archive production dùng cho test không sao | Copy test vẫn chứa dữ liệu thật | Ưu tiên synthetic, ngoại lệ có hạn và cleanup. |
| Redaction bản xem là xóa dữ liệu | Text/OCR/index/bản gốc còn thông tin | Kiểm tra mọi lớp và bản chuyển định dạng. |
| Báo giảm dung lượng nghĩa là giảm rủi ro | Nén có thể giảm byte nhưng không giảm nội dung | Đo cả bản ghi, trường, bản sao và dữ liệu nhạy cảm. |

## 21. Checklist tự đánh giá

- Tôi phân biệt được **archive, backup, replica, export và cold storage**?
- Mỗi archive asset có **owner, nguồn, mục đích, record class, sensitivity và retentionPolicyRef**?
- Việc giữ một trường/file có được **giải thích theo mục đích và nghĩa vụ**, không theo thói quen “lưu hết”?
- Có bước **pre-archive minimization** để tránh đưa dữ liệu thừa vào kho dài hạn?
- Có kiểm kê bản nháp, noncurrent versions, snapshot, OCR, thumbnail, index và bản export không?
- Công cụ dedup có phân biệt **trùng byte và cùng nội dung nghiệp vụ**, không tự xóa hồ sơ có nghĩa vụ?
- Tôi hiểu vì sao **nén, mã hóa, tiering không thay thế xóa/giảm nội dung**?
- Archive chưa có trigger hoặc policy có được đưa vào **PENDING_REVIEW** thay vì tự quyết định?
- Legal hold có **phạm vi, người duyệt, lý do và mốc review**, không giữ toàn bộ dữ liệu vô hạn?
- Nếu archive bất biến, có quy trình **giới hạn quyền, ghi ngoại lệ và xử lý sau khi hết điều kiện giữ**?
- Đã xét **SoR, cache, index, export, đối tác, backup và dữ liệu test** trong data map?
- Có phân biệt trạng thái **đã xử lý nguồn, đã xử lý bản sao và chưa có bằng chứng kiểm chứng**?
- Khi restore, hệ thống có kiểm tra quyết định xóa/sửa và quyền hiện hành để **tránh tái xuất hiện dữ liệu đã được xử lý hợp lệ**?
- Audit có lưu **tham chiếu, policy, người thực hiện, outcome** nhưng không tái lưu payload thô?
- Có **dry-run, phê duyệt, recheck hold, idempotency, retry và đối soát** trước khi báo hoàn tất?
- Metric có phản ánh **giảm nội dung nhạy cảm và số bản sao**, không chỉ giảm byte hoặc chi phí?

**Kết quả học tập mong đợi:** người học có thể lập inventory archive, xác định hồ sơ cần lưu dựa trên mục đích và nghĩa vụ, xây dựng bước giảm dữ liệu trước khi lưu dài hạn, xử lý kho cũ và bản sao có kiểm soát, phân biệt nén/tiering với minimization, thiết kế policy retention/xóa phù hợp với label, hold và điều kiện bất biến, đồng thời kiểm chứng việc giảm dữ liệu xuyên suốt index, log, backup, đối tác và môi trường kiểm thử.
