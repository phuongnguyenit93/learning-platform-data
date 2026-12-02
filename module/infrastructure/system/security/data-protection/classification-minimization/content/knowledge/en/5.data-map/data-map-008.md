# Bản sao tạm thời trong Data map

**Bản sao tạm thời (temporary data copy)** là dữ liệu được sao chép hoặc tạo ra trong một khoảng thời gian nhằm phục vụ thao tác ngắn hạn như xử lý yêu cầu, truyền giữa các dịch vụ, tăng tốc truy vấn, chuyển đổi định dạng, tạo báo cáo hoặc khôi phục khi xử lý lỗi. Bản sao có thể nằm trong bộ nhớ, ổ đĩa, hàng đợi, cache, vùng staging, bộ đệm của agent hoặc kho lưu trữ bên ngoài. Từ “tạm thời” mô tả **mục đích và vòng đời dự kiến**, không bảo đảm dữ liệu được xóa ngay sau khi dùng.

Ví dụ, dịch vụ tiếp nhận yêu cầu hỗ trợ đọc địa chỉ giao hàng từ hệ thống chính và lưu phản hồi vào cache trong vài phút. Cache đó đang giữ một bản sao có thể chứa dữ liệu cá nhân; dù không phải nơi ghi nhận chính thức, nó vẫn cần được kiểm kê, phân loại, kiểm soát quyền đọc, giới hạn thời gian tồn tại và được xử lý khi dữ liệu gốc thay đổi hoặc phải xóa.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, bản đồ dữ liệu (data map) phải cho thấy dữ liệu đến từ đâu, đi qua đâu, được ai sử dụng và tồn tại trong bao lâu. Việc nhận diện bản sao tạm thời nối trực tiếp với phân loại nhạy cảm, mục đích sử dụng, phạm vi chia sẻ, masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao cùng dữ liệu kiểm thử trong toàn bộ vòng đời.

## 1. Thế nào là một bản sao tạm thời?

Giả sử cơ sở dữ liệu đơn hàng là nguồn có thẩm quyền về trạng thái giao hàng. Khi người dùng mở trang theo dõi, ứng dụng có thể:

1. Đọc trạng thái và địa chỉ giao từ database.
2. Đưa một phần dữ liệu vào cache để giảm tải.
3. Gửi event trạng thái vào message broker.
4. Tạo file trung gian cho job tổng hợp.
5. Ghi metadata sự kiện vào log và telemetry.
6. Kết xuất một file CSV để phục vụ kiểm tra ngắn hạn.

Các bước 2, 3, 4 và 6 tạo ra các bản sao hoặc dữ liệu dẫn xuất có vòng đời riêng. Bước 5 cũng có thể tạo ra bản sao của **thông tin nguồn** nếu cấu hình ghi log thiếu kiểm soát. Về quản trị, một dữ liệu nằm trong cache, hàng đợi hay file tạm vẫn là tài sản cần bảo vệ khi có thể đọc hoặc khôi phục nội dung của nó.

### Phân biệt với dữ liệu gốc và bản sao lâu dài

| Loại dữ liệu | Vai trò | Ví dụ | Lưu ý |
| --- | --- | --- | --- |
| **System of record (SoR)** | Nơi có thẩm quyền xác nhận và cập nhật giá trị nghiệp vụ trong phạm vi xác định | Database đơn hàng quản lý trạng thái đơn | Không nhất thiết chứa tất cả thuộc tính của thực thể |
| **Bản sao tạm thời** | Giữ dữ liệu để hoàn tất công việc ngắn hạn hoặc tăng hiệu năng | File upload tạm, queue message, cache có TTL | TTL có thể không được thực thi như dự kiến; có thể tồn tại bản sao phụ |
| **Read model / search index** | Bản sao phục vụ truy vấn và tìm kiếm | Index ticket, bảng trạng thái cho dashboard | Có thể được duy trì lâu dài, không nên mặc định gọi là tạm thời |
| **Backup / archive** | Phục vụ khôi phục hoặc lưu theo chính sách | Snapshot database, bản sao phục hồi thảm họa | Có retention và nghĩa vụ riêng; không cùng vòng đời với file tạm |
| **Dữ liệu dẫn xuất** | Tạo ra từ phép tổng hợp, biến đổi hoặc suy luận | Thống kê số đơn trễ theo tuần | Cần đánh giá khả năng liên kết và tái nhận diện, không mặc nhiên ít nhạy cảm |

Một hàng đợi vốn được thiết kế chỉ lưu message trong thời gian ngắn có thể trở thành nơi lưu giữ kéo dài khi consumer gặp lỗi. Tương tự, file tạm được tạo để xử lý một request có thể tồn tại hàng tuần nếu tiến trình bị dừng trước khi chạy bước xóa. Chính vì vậy cần xem **vòng đời thực tế**, không chỉ dự định thiết kế.

## 2. Vì sao bản sao tạm thời dễ bị bỏ sót trong data map?

Inventory thường bắt đầu từ database chính, bảng nghiệp vụ và kho tài liệu. Nhưng bản sao tạm lại có thể được tạo tự động bởi framework, thư viện, nền tảng cloud, công cụ giám sát hoặc quy trình xử lý bất đồng bộ:

- Ứng dụng tạo file tạm khi xử lý upload, giải nén, xuất PDF/CSV, chuyển đổi ảnh hoặc quét virus.
- Reverse proxy và API gateway có thể buffer body request/response; công cụ APM có thể giữ thông tin truy vấn.
- Database engine có thể dùng vùng tạm, temp table, spill-to-disk hoặc snapshot phục vụ truy vấn.
- Redis hay cache trong bộ nhớ giữ object để tăng tốc nhưng có thể tạo snapshot hoặc persistence tùy cấu hình.
- Message broker giữ message chờ xử lý, retry topic, dead-letter queue (DLQ) và log lưu trữ phía broker.
- Pipeline ETL/ELT đưa dữ liệu qua staging table, object storage và batch file trước khi tổng hợp.
- Job hỗ trợ khách hàng có thể tạo file export, file đính kèm hoặc bản copy trên máy của nhân viên.
- Công cụ kiểm thử, debug và crash dump có thể lưu request, memory snapshot hay dữ liệu production dùng để tái hiện lỗi.

Không thể kết luận một thành phần “chỉ chạy trong RAM” là không thể có bản sao trên đĩa. Khi hệ thống dùng swap, dump, snapshot, backup hoặc tracing của nền tảng, dữ liệu có thể tồn tại ở nơi khác. Phải xác minh đặc tính của hạ tầng và cấu hình đang vận hành.

### Rủi ro khi không kiểm kê

| Rủi ro | Tình huống | Hậu quả có thể xảy ra |
| --- | --- | --- |
| **Dữ liệu thừa** | Copy nguyên hồ sơ khách hàng vào cache chỉ để hiển thị trạng thái đơn | Tăng lượng thông tin phải bảo vệ ở nhiều nơi |
| **Quyền đọc rộng** | Nhiều service cùng đọc staging bucket | Truy cập vượt quá nhu cầu nghiệp vụ |
| **Hết hạn không đúng** | TTL được cấu hình nhưng job dọn dẹp ngừng chạy | File tạm tồn tại quá lâu |
| **Bản sao ẩn** | Temp file được backup hoặc agent thu thập | Dữ liệu còn tồn tại sau khi đã xóa file chính |
| **Thay đổi không lan truyền** | SoR cập nhật/xóa hồ sơ nhưng cache chưa invalidated | Người dùng nhận dữ liệu cũ hoặc dữ liệu đáng lẽ đã hết hiệu lực |
| **Lộ qua logging** | Ghi payload queue hoặc object vào log lỗi | Dữ liệu nhạy cảm xuất hiện trong hệ thống giám sát |
| **Rò rỉ giữa môi trường** | Dùng file production làm đầu vào kiểm thử | Dữ liệu thật xuất hiện trong dev/test có quyền truy cập rộng |

## 3. Các nhóm bản sao cần thể hiện trên data map

Mỗi nhóm có tính chất xử lý và thời hạn khác nhau. Bảng dưới dùng để bắt đầu khảo sát; thành phần cụ thể phụ thuộc kiến trúc.

| Vị trí phát sinh | Dữ liệu có thể tồn tại | Câu hỏi kiểm kê cần trả lời |
| --- | --- | --- |
| **Cache ứng dụng / Redis** | Bản ghi hoặc object đã serialize, cache key có định danh | TTL bao nhiêu? Có persistence/snapshot? Ai có quyền đọc? Invalidation diễn ra thế nào? |
| **File tạm / thư mục temp** | File upload, file chuyển đổi, bản xuất trung gian | Thư mục nào? Quyền file? Xóa khi thành công, lỗi, crash ra sao? Có bị backup không? |
| **Message broker / retry / DLQ** | Event, payload công việc, thông tin định danh | Retention và số lần retry? Có lưu message thất bại lâu hơn? Ai xem được DLQ? |
| **Staging ETL/ELT** | Bảng tạm, object CSV/Parquet, tập dữ liệu chưa lọc | Trường nào cần cho phép biến đổi? Job nào xóa? Có lịch sử phiên bản không? |
| **Object storage tạm** | Export, dữ liệu import, kết quả xử lý | Có lifecycle policy không? Versioning, replica và multipart upload ảnh hưởng thế nào? |
| **Proxy / CDN / edge** | Response cache, request body buffer, bản sao vùng biên | Có lưu dữ liệu riêng tư? Cache-Control, phân vùng key, purge và quyền truy cập ra sao? |
| **Log / trace / crash dump** | Bản ghi lỗi, payload, memory snapshot | Có chứa PII/token? Bao lâu? Gửi tới hệ thống nào? Có cần giữ bản dump không? |
| **Máy làm việc / công cụ hỗ trợ** | File tải về, bảng tính, bản dump thủ công | Ai tạo, mục đích gì, lưu ở đâu, khi nào xóa, có đồng bộ cloud không? |
| **Môi trường kiểm thử** | Snapshot production, dữ liệu bút danh hoặc dữ liệu giả | Dùng dữ liệu thật có bắt buộc không? Có thể tái nhận diện không? Vòng đời ra sao? |

Một bản sao có thể đi qua nhiều vị trí: ví dụ file CSV trong object storage được tải về máy người phân tích, đính vào ticket rồi tự động sao lưu. Mỗi điểm là **một nơi dữ liệu tồn tại** và có thể có chủ sở hữu, quyền truy cập và thời hạn khác nhau.

## 4. Liên hệ với classification: nhãn đi theo nội dung

Phân loại dữ liệu nhằm xác định mức bảo vệ phù hợp với tác động khi dữ liệu bị lộ, thay đổi sai hoặc mất. Việc tạo bản sao tạm **không làm giảm mức nhạy cảm** của dữ liệu.

Ví dụ theo mô hình nhãn tham khảo:

| Dữ liệu nguồn | Bản sao phát sinh | Đánh giá phân loại |
| --- | --- | --- |
| Trạng thái đơn không gắn danh tính, được phép công bố | Cache hiển thị thông tin công khai | Có thể PUBLIC nếu đã kiểm tra nội dung và điều kiện công bố |
| Ticket chứa email và nội dung yêu cầu riêng tư | Bản export CSV để điều tra lỗi | Vẫn cần bảo vệ ở mức CONFIDENTIAL theo chính sách minh họa |
| Bản ghi có thông tin định danh nhạy cảm | File tạm xử lý ảnh giấy tờ | Có thể cần RESTRICTED và yêu cầu truy cập rất hạn chế |
| Access token production | Token vô tình được đưa vào log/queue | Cần xử lý như sự cố lộ bí mật; không coi là log INTERNAL đơn thuần |
| Báo cáo thống kê đã tổng hợp | File staging thống kê | Chỉ cân nhắc hạ mức sau đánh giá khả năng suy luận/tái nhận diện và phê duyệt |

Hai lưu ý:

1. **Mã hóa, nén hoặc chuyển định dạng** không thay đổi tác động nếu dữ liệu gốc được giải mã. Đây là các biện pháp xử lý/bảo vệ, không phải lý do tự động giảm nhãn.
2. **Masking hay bút danh hóa** có thể giảm rủi ro cho bản sao được tạo đúng cách, nhưng cần đánh giá xem còn khả năng liên kết hoặc tái nhận diện hay không. Bản nguồn vẫn giữ mức phân loại phù hợp của nó.

Đối với kho lưu nhiều bản sao có mức khác nhau, quyền truy cập và chính sách bảo vệ phải xét **nội dung nhạy cảm nhất mà một người dùng thực sự có thể đọc**. Việc đặt nhãn INTERNAL cho cả thư mục chỉ vì tên “tmp” không thể thay thế kiểm soát phân loại.

## 5. Bản đồ dữ liệu phải thể hiện cả nhánh tạm thời

Sơ đồ sau mô tả một luồng xử lý yêu cầu hỗ trợ giao hàng. Các thành phần dùng để minh họa cách đặt câu hỏi kiểm kê, không phải kiến trúc bắt buộc.

~~~mermaid
flowchart TD
    A["Người dùng gửi yêu cầu"] --> B["Support API"]
    B --> C["SoR: Support DB"]
    B --> D["Cache / vùng nhớ tạm"]
    B --> E["Queue xử lý công việc"]
    E --> F["Worker tạo báo cáo"]
    F --> G["File tạm trong vùng xử lý"]
    G --> H["Object storage / kết quả chia sẻ"]
    E --> I["Retry queue / DLQ khi lỗi"]
    B --> J["Event log / trace"]
    F --> J
    C --> K["Backup"]
    D --> L["TTL / invalidation"]
    G --> M["Cleanup khi kết thúc"]
    H --> N["Expiry / thu hồi chia sẻ"]
    I --> O["Retention và xử lý thông điệp lỗi"]
    J --> P["Chính sách log"]
~~~

Sơ đồ nên chú thích cho từng **nút và mũi tên**:

- Tập trường hoặc loại dữ liệu được truyền, gồm định danh có thể liên kết với cá nhân.
- Nguồn, đích, môi trường, khu vực/vị trí lưu, nhà cung cấp và người nhận.
- Mục đích cần bản sao, người sở hữu và trường hợp nào được phép truy cập.
- Mức phân loại, biện pháp bảo vệ khi truyền và khi lưu.
- Thời điểm tạo, thời gian sống dự kiến, chính sách hết hạn và người chịu trách nhiệm xóa.
- Quan hệ với dữ liệu gốc: một chiều, có đồng bộ, có thể tái tạo hay có bản xuất độc lập.
- Đường đi khi lỗi: retry, DLQ, snapshot, backup, dump, file còn sót.
- Yêu cầu lan truyền cập nhật hoặc xóa từ nguồn.

**Một mũi tên không đủ để thể hiện vòng đời**. Nếu data map chỉ có “Support API → Queue”, cần bổ sung nơi broker giữ message, thời hạn giữ, retry/DLQ và quyền đọc của consumer. Đó thường là phần bị bỏ sót khiến dữ liệu tạm tồn tại lâu hơn dự kiến.

## 6. Metadata tối thiểu để kiểm kê một bản sao

Có thể thiết lập catalog cho từng nhóm bản sao với cấu trúc như sau:

| Trường | Mục đích | Ví dụ |
| --- | --- | --- |
| **copyId / assetId** | Định danh ổn định cho tập bản sao | support-report-staging |
| **sourceAsset / sourceOwner** | Truy nguyên nguồn và trách nhiệm dữ liệu | support-db / support-operations |
| **copyOwner / technicalOwner** | Người chịu trách nhiệm vận hành, xóa và sửa lỗi | support-analytics / platform |
| **storageLocation** | Vị trí logic, service, môi trường, vùng xử lý | restricted-staging / production |
| **copyPurpose** | Lý do tạo bản sao | Tạo báo cáo tổng hợp theo ngày |
| **fields / transformation** | Trường được sao chép và cách giảm dữ liệu | ticketId, createdAt, issueType; bỏ nội dung ticket |
| **classification** | Nhãn và lý do phân loại | CONFIDENTIAL nếu chứa định danh ticket liên kết khách hàng |
| **authorizedReaders** | Vai trò, dịch vụ hoặc đối tác cần truy cập | report-worker |
| **createdAt / expiryRule** | Điểm bắt đầu và điều kiện kết thúc | Sau khi job hoàn tất và trần thời gian theo chính sách |
| **cleanupMechanism** | Cách xóa trong thành công, lỗi, crash và orphan | finally + scheduled sweeper |
| **backup / replicas** | Nơi có thể có bản sao thứ cấp | Không backup vùng staging; kiểm tra cấu hình nền tảng |
| **deletePropagation** | Cách xử lý khi dữ liệu gốc bị sửa hoặc xóa | Hủy job chưa hoàn tất, purge các artifact liên quan |
| **verification** | Bằng chứng thực hiện chính sách | Job cleanup có metric, log trạng thái, cảnh báo tồn đọng |

### Ví dụ metadata bằng YAML

Các giá trị sau chỉ là mô hình để thảo luận và đưa vào data catalog; không phải cấu hình mặc định của một dịch vụ lưu trữ.

~~~yaml
copyId: support-report-staging
assetType: temporary_copy
sourceAsset: support-tickets-sor
sourceOwner: support_operations
technicalOwner: reporting_platform
purpose: "Tổng hợp số ticket theo ngày và loại lỗi"
environment: production
storageLocation: "private staging object storage"
classification: CONFIDENTIAL
allowedFields:
  - ticketId
  - createdAt
  - issueType
forbiddenFields:
  - customerEmail
  - customerMessage
  - accessToken
allowedReaders:
  - reporting_worker
expiry:
  event: "job_finished"
  maximumAgePolicyRef: TEMP_REPORT_MAX_AGE
cleanup:
  onSuccess: true
  onFailure: true
  orphanSweeper: true
  verifyDeletion: true
replicaPolicy: "No intentional backup; verify storage configuration"
reviewTriggers:
  - new_data_field
  - new_consumer
  - log_destination_change
  - retention_change
~~~

Ví dụ này không quy định số giờ/ngày lưu giữ vì thời hạn phải xuất phát từ nhu cầu và chính sách đã được tổ chức phê duyệt. Khi triển khai cần gắn giá trị thời hạn cụ thể và một cơ chế kiểm tra rằng hết hạn thực sự được thực hiện.

## 7. Thiết kế vòng đời: tạo, dùng, hết hạn, xóa

Một bản sao tạm có vòng đời cần được mô tả rõ:

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Created: nhu cầu hợp lệ và cấp quyền
    Created --> InUse: consumer bắt đầu xử lý
    InUse --> CleanupPending: thành công, hủy hoặc lỗi
    Created --> CleanupPending: quá hạn chưa được dùng
    InUse --> CleanupPending: quá hạn / thu hồi quyền
    CleanupPending --> Deleted: xóa và kiểm tra kết quả
    CleanupPending --> RetryCleanup: xóa lỗi
    RetryCleanup --> CleanupPending: thử lại / xử lý ngoại lệ
    Deleted --> [*]
~~~

**Bước tạo.** Chứng minh mục đích và phạm vi trường, sử dụng vị trí lưu đã phê duyệt, kiểm soát quyền và bảo vệ dữ liệu khi truyền hoặc lưu. Nếu việc tạo có thể bị lặp lại khi retry, định danh bản sao cần cho phép theo dõi và tránh tạo artifact không được quản lý.

**Bước sử dụng.** Chỉ cho consumer cần thiết đọc; giới hạn thời gian truy cập. Khi dữ liệu cần biến đổi, áp dụng masking hoặc giảm trường trước khi tiếp tục truyền sang nhánh khác. Không log toàn bộ payload chỉ để biết một job đã chạy.

**Bước hết hạn.** Xác định ít nhất hai loại điều kiện: kết thúc nghiệp vụ (job xong, người dùng hủy, file đã được xử lý) và giới hạn thời gian tối đa trong trường hợp job kẹt. Nếu có yêu cầu xóa hợp lệ từ dữ liệu nguồn, cần xem liệu bản sao phải được xóa/sửa ngay theo quy trình hay có nghĩa vụ giữ đặc biệt.

**Bước xóa.** Xử lý cả thành công và lỗi, có cơ chế thu gom bản sao mồ côi (orphan) khi tiến trình crash hoặc mất kết nối. Kiểm tra kết quả xóa trên hệ thống lưu trữ và ghi nhận lỗi để retry/điều tra.

**Bước kiểm chứng.** Theo dõi lượng bản sao quá hạn, tuổi lớn nhất, tỷ lệ xóa lỗi, số DLQ chưa xử lý, các export còn chia sẻ và bản sao xuất hiện ngoài vị trí được phép. Một lời hứa “sẽ xóa sau khi dùng” chưa đủ nếu không có cách quan sát việc thực hiện.

### TTL không đồng nghĩa xóa tức thời hoặc xóa hoàn toàn

Time-to-live (TTL) thường mô tả khi một mục không còn hợp lệ cho truy xuất, trong khi việc dọn dẹp vật lý có thể diễn ra bất đồng bộ, tùy sản phẩm và cấu hình. Ngay cả khi khóa cache đã hết hạn, dữ liệu có thể còn nằm trong snapshot, replica, log, backup hoặc bộ đệm liên quan.

Các điều cần xác minh:

1. TTL bắt đầu từ thời điểm tạo hay được gia hạn khi truy cập?
2. Cơ chế hết hạn là chặn đọc logic, dọn dẹp vật lý hay cả hai?
3. Có persistence, backup, replication, versioning hoặc recycle bin không?
4. Điều gì xảy ra nếu tiến trình dừng giữa chừng hoặc job dọn dẹp thất bại?
5. Khi khôi phục backup, bản sao đã hết hạn có thể xuất hiện lại không?
6. Ai xác nhận dữ liệu đã được xóa **trong phạm vi đã kiểm chứng**?

Đặc biệt, tính năng xóa file hoặc xóa object logic không bảo đảm ghi đè được mọi bản dữ liệu trên thiết bị vật lý. Khi cần yêu cầu xóa chặt hơn, phải lựa chọn cơ chế phù hợp với nền tảng và chính sách, ví dụ mã hóa có quản trị khóa phù hợp hoặc hết hạn vòng đời của các bản sao lưu.

## 8. Biện pháp kiểm soát kỹ thuật theo từng lớp

| Lớp kiểm soát | Cách thực hiện | Điều cần tránh |
| --- | --- | --- |
| **Data minimization** | Chỉ sao chép trường và bản ghi phục vụ thao tác cụ thể | Copy toàn bộ entity vì tiện serialize |
| **Quyền truy cập** | Phân tách service account, giới hạn quyền đọc/ghi/xóa, tách vùng staging | Dùng bucket chung hoặc thư mục temp dùng chung không kiểm soát |
| **Bảo vệ dữ liệu** | Kênh truyền bảo vệ, mã hóa khi lưu khi phù hợp, quản lý khóa và quyền giải mã | Cho rằng mã hóa tự động khiến bản sao được công khai |
| **Tên và metadata** | Đặt ID ngẫu nhiên/không dự đoán được, tránh đưa PII vào tên file/key | Đưa email, token, số căn cước vào đường dẫn hoặc object key |
| **Validation và xử lý nội dung** | Kiểm tra loại và kích thước đầu vào, giới hạn số bản sao, bảo vệ file upload | Tin tên file do người dùng cung cấp hoặc ghi thẳng payload ra log |
| **Vòng đời** | Xóa trong đường thành công/lỗi, TTL, sweeper, kiểm soát retry và DLQ | Chỉ xóa ở luồng thành công |
| **Giám sát** | Metric số bản sao, tuổi, dung lượng, lỗi xóa, truy cập bất thường | Đợi sự cố mới tìm file tạm |
| **Chia sẻ** | URL tải xuống có quyền và thời hạn phù hợp, theo dõi export | Link công khai lâu dài, gửi file thật vào chat không có quyền |
| **Khôi phục** | Kiểm tra snapshot, backup, replica, cấu hình restore | Cho rằng đã xóa ở nguồn thì mọi replica cũng biến mất |

### Ví dụ: tạo file tạm để xử lý báo cáo

Mã giả sau minh họa quy tắc vòng đời của một job cần tạo file trung gian. Đối với ứng dụng thật, hàm xử lý phải triển khai các bước theo API và cơ chế bảo vệ cụ thể của nền tảng.

~~~text
function buildTemporaryReport(request, requester):
    assert authorized(requester, "CREATE_REPORT", request.scope)

    selected = queryOnlyRequiredFields(
        source = "support-tickets",
        fields = ["ticketId", "createdAt", "issueType"],
        scope = request.scope
    )

    tempRef = createPrivateTemporaryObject(
        randomName = true,
        restrictedReaders = ["report-worker"],
        encryption = "approved-storage-policy",
        expiryPolicy = "TEMP_REPORT_MAX_AGE"
    )

    try:
        writeValidatedRows(tempRef, selected)
        result = aggregateTicketCounts(tempRef)
        return publishOnlyApprovedAggregate(result, requester)
    finally:
        # Ghi nhận kết quả và retry cleanup nếu thao tác xóa thất bại.
        tryDeleteTemporaryObject(tempRef)

# Một scheduled sweeper riêng tìm object quá hạn/orphan
# kể cả khi worker bị dừng trước khi chạy finally.
~~~

Ba điểm phải chú ý:

- Khối finally là lớp xử lý lỗi thông thường, **không bảo đảm chạy nếu tiến trình bị kill hoặc máy bị lỗi**. Cần cơ chế thu gom độc lập.
- Mã giả không triển khai cơ chế xóa an toàn của hệ thống lưu trữ; sự thành công của lời gọi xóa cần được xác minh theo API, versioning và retention thực tế.
- Nếu chỉ cần số lượng ticket, có thể tính tổng hợp trực tiếp tại nguồn hoặc trên dữ liệu giới hạn mà **không tạo file tạm**; đây thường là phương án tốt hơn để giảm bề mặt rủi ro.

### Giảm độ chi tiết trước khi tạo bản sao

Giả sử job chỉ cần tính số yêu cầu theo ngày và loại:

**Bản sao dư thừa:**

~~~json
{
  "ticketId": "T-17",
  "customerEmail": "user@example.test",
  "customerMessage": "Nội dung trao đổi riêng tư",
  "issueType": "DELIVERY_DELAY",
  "createdAt": "2026-11-30T08:00:00Z"
}
~~~

**Đầu ra phục vụ báo cáo:**

~~~json
{
  "date": "2026-11-30",
  "issueType": "DELIVERY_DELAY",
  "ticketCount": 1
}
~~~

Nếu số lượng quá nhỏ hoặc có thể liên kết với nguồn khác, bản tổng hợp vẫn cần đánh giá rủi ro suy luận. Chọn ít trường không tự động đồng nghĩa với ẩn danh hay PUBLIC.

## 9. Cập nhật, retention và yêu cầu xóa từ dữ liệu gốc

Khi SoR cập nhật hoặc xóa một bản ghi, bản sao tạm có thể không tự thay đổi. Ví dụ, người dùng sửa số liên hệ nhưng cache vẫn giữ số cũ; một job export đang chạy có thể tiếp tục dùng dữ liệu không còn phù hợp. Data map cần có **quy tắc đồng bộ hoặc vô hiệu hóa** phù hợp với mục đích từng bản sao.

| Loại bản sao | Khi dữ liệu nguồn đổi | Khi có yêu cầu xóa hoặc hết mục đích |
| --- | --- | --- |
| **Cache trạng thái** | Invalidate hoặc cập nhật theo version/TTL | Purge key liên quan; kiểm tra persistence và replica theo cấu hình |
| **Queue message** | Xem xét message đang chờ có còn hợp lệ không | Hủy/loại bỏ khi có thể; với message đã phát cần xử lý ở consumer theo chính sách |
| **Retry/DLQ** | Đánh giá payload có còn cần thiết cho retry không | Rà soát retention và khả năng purge, tránh replay dữ liệu đã bị thu hồi |
| **File staging** | Hủy hoặc tạo lại nếu kết quả phụ thuộc dữ liệu đã sửa | Xóa artifact và theo dõi cleanup thất bại |
| **File xuất** | Có thể đã rời khỏi hệ thống kiểm soát trực tiếp | Theo dõi người nhận, thời hạn chia sẻ và quy trình thu hồi/xóa được áp dụng |
| **Log/audit** | Không nhất thiết ghi đè sự kiện quá khứ | Xử lý theo mục đích và nghĩa vụ lưu giữ riêng; tránh xóa chứng cứ không đúng quy trình |
| **Backup** | Không luôn cập nhật từng bản ghi | Quản lý vòng đời backup, phục hồi và ngăn tái xuất hiện dữ liệu không còn hợp lệ |

Không phải yêu cầu xóa nào cũng dẫn đến việc xóa lập tức ở mọi loại kho. Có thể tồn tại nghĩa vụ giữ dữ liệu giao dịch hoặc bằng chứng điều tra. Quyết định phải dựa trên mục đích, căn cứ xử lý và retention riêng, được ghi nhận với người chịu trách nhiệm. Mặt khác, không thể viện lý do “có backup” để giữ bản export phục vụ công việc đã kết thúc mãi mãi.

### Hạn chế dữ liệu khôi phục trở lại

Khi restore một bản backup, dữ liệu đã bị sửa/xóa sau thời điểm snapshot có thể xuất hiện lại trong môi trường khôi phục. Quy trình restore cần tái áp dụng những thay đổi hoặc danh sách yêu cầu xử lý phù hợp, kiểm tra quyền truy cập và đánh giá các bản sao được tạo thêm trong quá trình khôi phục.

Việc hoàn tất yêu cầu xóa nên được báo cáo trong **phạm vi có bằng chứng xác minh**, nêu rõ đích nào đã xử lý, đích nào có ngoại lệ giữ dữ liệu và các cơ chế hết hạn tiếp theo.

## 10. Những điểm cần chú ý với log và dữ liệu kiểm thử

### Log có thể là bản sao của thông tin nguồn

Đường đi “request → file tạm → job → response” thường phát sinh log lỗi và trace. Nếu code ghi nguyên request hoặc kết quả chuyển đổi, log có thể chứa thông tin cá nhân như trong bản sao tạm. Khi đó kho log phải được phân loại theo nội dung thực tế, kiểm soát người đọc và retention; xóa file tạm **không xóa bản sao nằm trong log**.

Nên ghi sự kiện theo schema với trường tối thiểu: loại thao tác, kết quả, mã tương quan do hệ thống tạo, thời lượng, mã lỗi không chứa bí mật. Hạn chế ghi body, header xác thực, token, dữ liệu khách hàng và đường dẫn chứa giá trị nhạy cảm.

Ví dụ sự kiện xử lý tệp:

~~~json
{
  "event": "temporary_report_cleanup",
  "jobRef": "job-7cc3",
  "copyRef": "copy-581d",
  "result": "deleted",
  "durationMs": 27
}
~~~

Mã tham chiếu có thể vẫn liên kết tới nguồn và phải được quản trị phù hợp. Không dùng email hoặc số giấy tờ làm ID chỉ để tiện tìm kiếm.

### Test và staging không tự làm giảm độ nhạy cảm

Khi cần mô phỏng lỗi từ production, nhóm kỹ thuật có thể xuất một tập dữ liệu nhỏ vào test. Bản sao này vẫn có thể chứa dữ liệu cá nhân và quyền truy cập test thường khác production. Chính sách nên ưu tiên:

- Dùng **dữ liệu giả hoặc tổng hợp** cho những trường hợp kiểm thử thông thường.
- Nếu dữ liệu thực là cần thiết và được phê duyệt, chỉ lấy phần liên quan, giảm nhạy cảm bằng biện pháp phù hợp và bảo vệ khóa/bảng ánh xạ.
- Gán owner, mục đích, nhãn, quyền truy cập, thời hạn và cơ chế xóa cụ thể cho từng tập bản sao.
- Tránh đưa file test vào source control, log CI, artifact public, ticket hoặc backup chung ngoài phạm vi đã duyệt.

Một bản copy chỉ được mask tên và email nhưng còn mã đơn hoặc dữ liệu kết hợp đủ để suy ra khách hàng **chưa chắc đã được ẩn danh**.

## 11. Đo lường và kiểm chứng chính sách

Chính sách bản sao tạm thời có hiệu quả khi tổ chức biết **đã tạo bao nhiêu, còn bao nhiêu, cũ nhất bao lâu và bản sao nào vượt chính sách**. Có thể theo dõi một số chỉ báo:

| Chỉ báo | Mục đích | Dấu hiệu cần điều tra |
| --- | --- | --- |
| Số bản sao đang tồn tại theo loại và vị trí | Nhìn thấy phạm vi thực tế | Tăng bất thường sau release |
| Tuổi bản sao lớn nhất / phân vị tuổi | Phát hiện tồn đọng | Tuổi vượt trần thời gian đã duyệt |
| Số lần cleanup thất bại | Kiểm chứng cơ chế xóa | Retry liên tục nhưng không có xử lý ngoại lệ |
| Số file tạm không gắn owner/job | Phát hiện bản sao mồ côi | Không truy được mục đích hoặc nguồn |
| Số message trong retry/DLQ và tuổi message | Nhận diện dữ liệu bị giữ ngoài dự kiến | Payload nhạy cảm chờ quá lâu |
| Bản export còn quyền chia sẻ | Giám sát phạm vi người nhận | Link không hết hạn hoặc người nhận đã đổi vai trò |
| Số truy cập trái quyền vào staging/cache | Phát hiện vượt thẩm quyền | Tài khoản không liên quan đọc dữ liệu |
| Sai lệch giữa inventory và hạ tầng thực | Kiểm tra tính đầy đủ của data map | Kho dữ liệu hoặc bucket chưa được khai báo |

Không nên gắn một ngưỡng thời gian cố định cho mọi bản sao. Ví dụ cache phục vụ request có thể chỉ cần tồn tại rất ngắn; file phục vụ batch qua đêm có thể cần lâu hơn; retry queue còn tùy cơ chế khắc phục lỗi. Mỗi loại cần có **SLO/retention rule và lý do nghiệp vụ cụ thể**, phù hợp với chính sách tổ chức.

### Các ca kiểm thử có ý nghĩa

1. Job thành công: file tạm được xóa và có bằng chứng cleanup.
2. Job ném exception: vẫn có đường xóa hoặc retry cleanup, không log payload nhạy cảm.
3. Worker bị dừng đột ngột: sweeper phát hiện và xử lý artifact không có job sống.
4. Cache hết hạn: API không còn trả giá trị cũ; kiểm tra cấu hình persistence/snapshot liên quan.
5. Consumer không xử lý được message: retry/DLQ có thời hạn và quyền đọc đúng.
6. Có yêu cầu xóa từ nguồn: các bản sao thuộc phạm vi được tìm, cập nhật/xóa hoặc ghi nhận ngoại lệ.
7. Người dùng đổi vai trò: quyền đọc file staging và bản export được thu hồi phù hợp.
8. Restore backup: chính sách quyền và những thay đổi/xóa hợp lệ được xử lý lại.
9. Bật debug: log không tạo bản sao mới của access token hoặc nội dung nhạy cảm.

Nên dùng **dữ liệu giả có marker nhận diện được** khi kiểm thử luồng rò rỉ, thay vì chèn dữ liệu cá nhân thật hoặc bí mật sản xuất vào hệ thống chỉ để kiểm chứng.

## 12. Khi phát hiện một bản sao tồn tại ngoài dự kiến

Giả sử đội vận hành phát hiện một thư mục staging chứa file CSV có email khách hàng, tồn tại nhiều tuần dù job chỉ cần một vài phút. Cách xử lý theo từng bước:

1. **Xác định phạm vi:** nguồn tạo file, nội dung và mức nhạy cảm, quyền đã cấp, thời điểm tạo, các job và bản sao liên quan.
2. **Ngăn phát sinh mới:** sửa luồng tạo bản sao, giảm trường được trích xuất hoặc tạm dừng thao tác phát sinh thừa theo quy trình.
3. **Giảm rủi ro truy cập:** giới hạn người đọc, kiểm tra lịch sử truy cập, khóa chia sẻ không cần thiết và đánh giá nguy cơ lộ.
4. **Bảo toàn thông tin điều tra phù hợp:** phối hợp bộ phận xử lý sự cố nếu dữ liệu có thể đã bị truy cập sai; tránh tự ý xóa mất chứng cứ cần thiết.
5. **Khắc phục các đích:** xử lý file staging, bản export, snapshot, log và nơi nhận có liên quan theo chính sách và yêu cầu hợp lệ.
6. **Ngăn tái diễn:** bổ sung TTL, sweeper, metric tuổi bản sao, cảnh báo, test đường lỗi và cập nhật data map.

Nếu phát hiện token hoặc khóa bí mật trong bản sao, cần đánh giá việc thu hồi/đổi bí mật theo quy trình phù hợp. Không sao chép nguyên token vào ticket hoặc kênh trao đổi để mô tả sự cố.

## 13. Bài tập thực hành: lập bản đồ cho pipeline tạo báo cáo

Một ứng dụng hỗ trợ khách hàng tạo báo cáo số lượng ticket theo ngày. Pipeline hiện tại được mô tả như sau:

~~~text
Support DB (ticket + email + nội dung)
   → Export toàn bộ bảng ra CSV trên máy worker
   → Upload CSV lên staging bucket
   → Phát message chứa URL tải CSV qua queue
   → Worker tổng hợp
   → Gửi báo cáo kết quả qua email

Khi worker lỗi:
   → Message vào DLQ
   → Stack trace in một phần nội dung CSV
   → File trên máy worker và staging bucket có thể còn nguyên
~~~

**Yêu cầu:** (1) liệt kê bản sao cần kiểm kê; (2) đánh giá dữ liệu nào đang bị sao chép thừa; (3) đề xuất biện pháp kiểm soát phân loại, chia sẻ và xóa; (4) mô tả các kiểm tra cần có trước khi đưa pipeline vào vận hành.

### Hướng giải tham khảo

**Bước 1 – Lập inventory.** Ghi nhận ít nhất file CSV trên worker, object trong staging bucket, message và DLQ, log lỗi/trace, bản kết quả gửi qua email, cùng snapshot/backup nếu nền tảng có cấu hình. Với mỗi bản sao ghi nguồn, mục đích, owner, người đọc, trường dữ liệu, mức phân loại, thời điểm tạo và quy tắc xóa.

**Bước 2 – Tối thiểu hóa.** Nếu báo cáo chỉ cần số ticket theo ngày, có thể truy vấn hoặc tổng hợp ngay tại nơi có quyền truy cập hợp lệ để tạo đầu ra gồm ngày và số lượng. Khi vẫn cần staging, chỉ xuất các trường phục vụ phép tính; không sao chép email hay nội dung ticket.

**Bước 3 – Kiểm soát lưu trữ và chia sẻ.** Staging bucket ở vùng riêng có quyền truy cập tối thiểu, kênh truyền bảo vệ, object key không chứa PII; queue chỉ chuyển ID job hoặc tham chiếu có kiểm soát thay vì nội dung dữ liệu. Link tải nếu có phải có giới hạn người nhận, thời hạn và điều kiện truy cập. Đánh giá rủi ro của báo cáo tổng hợp với nhóm nhỏ.

**Bước 4 – Bảo vệ vòng đời.** Cleanup chạy khi job thành công hoặc lỗi; job độc lập thu gom file mồ côi; quy tắc hết hạn áp dụng cho staging, DLQ và kết quả; backup/versioning được kiểm kê và có vòng đời riêng. Không gửi nguyên stack trace chứa dữ liệu nhạy cảm ra email hoặc log.

**Bước 5 – Kiểm thử.** Gây lỗi có chủ đích sau mỗi chặng, dừng worker, thử retry, kiểm tra DLQ, đo số file còn tồn tại sau trần thời gian, xác minh quyền đọc/ghi và kiểm tra yêu cầu xóa được xử lý tại những đích liên quan.

### Checklist cuối bài

- Tôi có thể chỉ ra **mọi nơi một bản sao tạm có thể xuất hiện**, kể cả nhánh lỗi, retry, log, backup và test?
- Mỗi bản sao có **mục đích, owner, mức phân loại, trường dữ liệu, người nhận và thời hạn** rõ ràng?
- Có thể **không tạo bản sao**, hoặc chỉ tạo bản tổng hợp/ít trường hơn mà vẫn đủ chức năng?
- Cơ chế hết hạn và xóa có hoạt động **khi thành công, lỗi, crash và job bị bỏ dở**?
- TTL, versioning, replica, snapshot và restore có được xét đúng theo hành vi nền tảng?
- Có kiểm tra độc lập về **bản sao mồ côi, tuổi bản sao, lỗi cleanup và quyền chia sẻ**?
- Khi dữ liệu gốc thay đổi hoặc cần xóa, đã xác định cách xử lý ở **tất cả nơi chứa dữ liệu liên quan**?

**Kết quả học tập mong đợi:** người học có thể xây dựng data map ghi nhận cả bản sao tạm thời và đường đi khi lỗi, xác định rủi ro phân loại và chia sẻ, thiết kế tối thiểu hóa dữ liệu, quy định vòng đời, retention và xóa phù hợp, đồng thời kiểm chứng bằng quan sát và thử nghiệm rằng dữ liệu không tiếp tục tồn tại ngoài mục đích đã được phê duyệt.
