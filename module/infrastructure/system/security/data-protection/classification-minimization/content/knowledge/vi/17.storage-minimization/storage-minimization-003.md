# Xóa dữ liệu tạm

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **dữ liệu tạm (temporary data)** trong ứng dụng, phân biệt dữ liệu tạm với dữ liệu nguồn, bản sao phục hồi, log/audit, dữ liệu dẫn xuất và dữ liệu đã hết thời hạn lưu.
- Xác định **vì sao dữ liệu tạm được tạo**, nó cần tồn tại đến lúc nào, ai có quyền truy cập và những nơi có thể còn bản sao.
- Thiết kế **data minimization trong lưu trữ** theo nguyên tắc: không tạo bản tạm khi không cần; nếu phải tạo thì giữ phạm vi nhỏ nhất và xóa sau khi hoàn thành mục đích.
- Chọn cơ chế **xóa theo sự kiện, TTL (time-to-live), lịch dọn dẹp, xử lý sự cố/crash** và biện pháp xử lý ngoại lệ phù hợp với rủi ro.
- Phân biệt **xóa tham chiếu, xóa logic, xóa vật lý và cryptographic erasure**, nhận biết giới hạn với SSD, snapshot, object versioning, cache, backup và processor.
- Áp dụng phân loại, phân quyền, mã hóa, kiểm soát đường xuất, log an toàn, retention và bằng chứng xóa cho file tạm, database staging, hàng đợi, cloud object và pipeline AI/RAG.
- Thiết kế quy trình dọn dẹp **idempotent, không xóa nhầm dữ liệu đang dùng hoặc đường dẫn ngoài phạm vi**, có giám sát, kiểm thử và khả năng truy vết.

Bài thuộc chương **Minimization lưu trữ** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mô-đun hướng đến kiểm kê, phân loại, gắn nhãn nhạy cảm, xác định mục đích/phạm vi chia sẻ, giảm thu thập và bảo vệ dữ liệu qua masking, retention, xóa, log, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời. **Xóa dữ liệu tạm** là một điểm kiểm soát thiết yếu vì dữ liệu vốn chỉ cần cho vài giây hoặc vài giờ có thể vô tình tồn tại nhiều tháng trong thư mục, bucket, queue hoặc dịch vụ bên thứ ba.

## 1. Dữ liệu tạm là gì?

**Dữ liệu tạm** là dữ liệu được tạo, sao chép, trích xuất hoặc lưu trong một **giai đoạn trung gian** nhằm hoàn thành một công việc xác định, thay vì là bản lưu chính thức lâu dài của nghiệp vụ. Tính “tạm” phải xuất phát từ **mục đích và vòng đời đã định nghĩa**, không phải chỉ vì tên file có đuôi `.tmp` hay được lưu trong thư mục `/tmp`.

Ví dụ:

- File upload được lưu trên ổ đĩa trước khi virus scan hoặc xử lý ảnh.
- Bản PDF trung gian khi tạo một báo cáo để người dùng tải xuống.
- Ảnh preview/thumbnail hoặc OCR text dùng trong bước xác minh tài liệu.
- Bản CSV export tạm tạo từ cơ sở dữ liệu có thông tin khách hàng.
- File staging khi job ETL nhập dữ liệu từ hệ thống nguồn.
- Bản lưu payload khi retry, hàng đợi dead-letter, cache hoặc bản snapshot xử lý lỗi.
- Dữ liệu prompt, response, file tạm và chunk/embedding trung gian khi chạy pipeline AI/RAG.
- Thư mục build, CI artifact hoặc dataset thử nghiệm được tạo để chạy một lần.

**Không phải mọi dữ liệu tạo ra trong một job đều có thể xóa ngay khi job dừng.** Có trường hợp kết quả cần bàn giao, có yêu cầu đối soát hoặc nghĩa vụ lưu bằng chứng hợp lệ. Ngược lại, một file có tên `final-report.pdf` vẫn có thể chỉ là bản xuất tạm nếu bản chuẩn nằm ở nơi khác.

### Phân biệt các loại tài sản

| Loại | Mục đích | Cách xác định vòng đời |
| --- | --- | --- |
| **Dữ liệu nguồn (source of truth)** | Phục vụ nghiệp vụ chính thức, trạng thái đáng tin cậy | Retention và điều kiện xóa theo mục đích/nghĩa vụ |
| **Dữ liệu tạm (temporary)** | Hỗ trợ một bước xử lý, chuyển đổi hoặc vận chuyển | Xóa khi kết thúc bước hoặc hết TTL đã phê duyệt |
| **Cache** | Tăng tốc đọc hoặc tính toán | TTL/invalidation theo nguồn và quyền; tránh giữ quá mức |
| **Dữ liệu staging** | Trung gian giữa các pipeline/nguồn | Xóa sau xác nhận ingest/đối soát; có chính sách lỗi |
| **Bản export/download** | Chia sẻ kết quả với người/bên nhận | Giới hạn link, thời gian sẵn có và bản lưu tại nơi phục vụ |
| **Log/audit** | Quan sát, truy vết quyết định, điều tra sự cố | Chế độ lưu riêng, giảm payload, không mặc nhiên xóa cùng temp |
| **Backup/snapshot** | Phục hồi dữ liệu/sự cố | Chính sách backup và xử lý sau restore riêng |
| **Dữ liệu dẫn xuất** | OCR, summary, index, feature, report | Có thể tạm hoặc có mục đích độc lập; phải đánh giá riêng |

Một asset có thể thay đổi vai trò. Ví dụ OCR text ban đầu là bản tạm; sau đó tổ chức muốn lưu như tài sản tìm kiếm. Đây là **mục đích và vòng đời mới** cần được đánh giá, không thể ngầm biến dữ liệu tạm thành dữ liệu lưu dài hạn vì “có thể dùng sau này”.

## 2. Vì sao dữ liệu tạm là rủi ro bảo mật?

Dữ liệu tạm thường được tạo ở những đường **ít được quản trị hơn database chính**. Nó có thể không có nhãn, quyền yếu hơn, nằm trên ổ dùng chung hoặc bị sao lưu ngoài dự kiến.

Các rủi ro điển hình:

1. **Rò rỉ thông tin nhạy cảm:** file upload hoặc CSV tạm chứa số giấy tờ, email, thông tin thanh toán hay token.
2. **Mở rộng người nhận:** hệ thống antivirus, OCR, queue, log hoặc AI provider nhận dữ liệu tạm mà owner chưa kiểm kê.
3. **Quá thời hạn cần thiết:** job xử lý thành công nhưng file tạm không được xóa; mỗi lần chạy sinh thêm một bản.
4. **Đường xóa thiếu:** ứng dụng xóa bản chính nhưng preview, cache, search index và data lake còn dữ liệu.
5. **Đọc sai tenant:** tên file đoán được hoặc bucket không giới hạn quyền khiến một người tải file của người khác.
6. **Xóa nhầm:** cleanup dùng đường dẫn không kiểm chứng, xóa cả dữ liệu đang xử lý hoặc tài sản không do job tạo.
7. **Sự cố phục hồi:** backup hoặc snapshot phục hồi lại dữ liệu tạm đã được xóa/hạn chế.
8. **Mất tính toàn vẹn:** xóa trước khi transaction/outbox/ETL đã commit và đối soát xong, không thể xây dựng lại dữ liệu.
9. **Tăng chi phí và độ phức tạp:** file rác, bucket tăng dung lượng, job kiểm kê chậm, xử lý sự cố khó.
10. **Khó chứng minh tuân thủ:** không biết ai tạo, khi nào hết hạn, bản nào đã xóa và bản nào chưa thể xử lý.

Lý do xóa không chỉ là tiết kiệm dung lượng. Đây là cách giảm **bề mặt phơi lộ**, giảm khả năng sử dụng sai mục đích và số bản sao cần bảo vệ.

## 3. Nguyên tắc: không lưu khi không cần, xóa sớm khi có thể

Thứ tự ưu tiên thiết kế:

1. **Không tạo dữ liệu tạm:** dùng xử lý stream, chuyển đúng trường cần thiết, trả kết quả trực tiếp nếu khả thi.
2. **Giảm nội dung phải lưu:** chọn trang/field cần xử lý, bỏ PII/secret không phục vụ purpose trước khi tạo bản trung gian.
3. **Giới hạn phạm vi:** mỗi job/tenant có vùng lưu và quyền phù hợp, không dùng một thư mục mở cho mọi service.
4. **Giới hạn thời gian:** định nghĩa chính xác sự kiện hoàn tất hoặc TTL; không đặt “lưu đến khi ai đó nhớ xóa”.
5. **Xóa có kiểm soát:** dọn dữ liệu khi công việc kết thúc, có cơ chế chạy lại sau crash và kiểm chứng kết quả.
6. **Kiểm kê bản sao:** log, queue, snapshot, cache, export, backup, processor, OCR/RAG và dữ liệu thử nghiệm.
7. **Bảo vệ trong thời gian tồn tại:** phân loại/nhãn, least privilege, mã hóa phù hợp, audit metadata.
8. **Đo lường:** số tài sản quá hạn, tuổi dữ liệu, lỗi xóa, đường tạo dữ liệu mới và số bản sao chưa kiểm soát.

### Ví dụ giảm dữ liệu trước khi tạo file tạm

Hệ thống tạo báo cáo chỉ cần `order_id`, `status` và `total_amount`. Việc trích toàn bộ bảng khách hàng chứa số giấy tờ và địa chỉ sang CSV tạm, rồi bỏ cột ở bước xuất file cuối, đã **thu thập/lưu dư** ở giai đoạn trung gian.

Thiết kế tốt hơn: truy vấn chỉ những trường cần và được phép, tạo output trong môi trường kiểm soát, cấp link tải có scope và thời hạn, sau đó xóa output theo chính sách. Nếu báo cáo chỉ cần số tổng hợp, có thể tổng hợp ngay từ query để không tạo từng bản ghi định danh.

## 4. Tìm dữ liệu tạm ở đâu?

Không giới hạn phạm vi kiểm kê ở `/tmp`. Dữ liệu tạm có thể nằm ở nhiều lớp:

| Lớp | Tài sản thường gặp | Câu hỏi cần hỏi |
| --- | --- | --- |
| **RAM/process** | Buffer, object trong memory, payload cache, heap dump | Dữ liệu có bị swap/dump/serialize vào disk hoặc monitoring không? |
| **File system** | Upload, render, spool, temp CSV/PDF, decompression | Ai tạo, ai đọc, tên file có lộ, quyền và cleanup ở đâu? |
| **Container/Kubernetes** | Writable layer, `emptyDir`, mounted temp volume | Dữ liệu mất khi pod bị xóa hay vẫn còn ở node/volume khác? |
| **Database** | Staging table, temp table, bảng import tạm | Ai đọc, có chạy xóa đúng commit và loại bản ghi cũ không? |
| **Message broker** | Retry message, DLQ, durable queue, event payload | Retention/ack/dead-letter có giữ raw PII hoặc token không? |
| **Cache** | Redis key, HTTP cache, CDN, query cache | TTL, key theo tenant, invalidation và khả năng backup/replica? |
| **Object storage** | File upload tạm, multipart parts, export bucket | Bucket versioning, lifecycle, replication, object lock? |
| **Search/AI** | OCR text, thumbnail, chunk, embedding, prompt cache | Tài sản nào là tạm, bản nào dùng lại, xóa theo source thế nào? |
| **CI/CD và test** | Build artifact, log, test fixture, debug dump | Có sao chép production, key thật hoặc tài liệu cá nhân không? |
| **Bên thứ ba** | OCR/ASR, email, analytics, AI provider, monitoring | Họ lưu input, output, log, cache và bản sao bao lâu? |
| **Backup/archive** | Snapshot volume, DB backup, export lưu trữ | Bản tạm đã lọt vào backup chưa, restore áp lại xóa thế nào? |

**Bộ nhớ tạm không luôn đồng nghĩa không lưu trên đĩa.** Hệ điều hành có thể swap, crash dump hoặc kernel buffer; một thư viện có thể spool upload lớn ra disk dù ứng dụng nghĩ nó đang xử lý trong memory. Cần hiểu các giới hạn và cấu hình của runtime, framework và hạ tầng đang dùng.

### Tên “ephemeral” không tự bảo đảm đã xóa an toàn

Một volume `emptyDir` trong Kubernetes thường tồn tại trong vòng đời pod và mất khi pod bị xóa; container restart trong cùng pod có thể vẫn thấy dữ liệu. Chi tiết phụ thuộc loại volume và môi trường. **Không coi ephemeral volume là bằng chứng đáp ứng mọi yêu cầu xóa vật lý**, đặc biệt khi node snapshot, swap, backup hoặc lớp lưu trữ khác có thể tham gia.

## 5. Mỗi dữ liệu tạm cần owner, mục đích và thời hạn

Một hồ sơ đơn giản nên ghi:

| Nhóm | Metadata gợi ý | Ý nghĩa |
| --- | --- | --- |
| Định danh | `temp_asset_id`, `source_asset_ref`, `job_id` | Liên kết dữ liệu tạm với bước xử lý |
| Nghiệp vụ | `processing_activity_id`, `purpose_ref` | Vì sao cần bản tạm |
| Chủ sở hữu | `owner_service`, `responsible_team` | Ai chịu trách nhiệm tạo/xóa |
| Phân loại | `classification`, `tenant_scope`, `sensitive_categories` | Quyền và bảo vệ trong thời gian tồn tại |
| Vị trí | `storage_backend`, `namespace_ref`, `object_id` | Nơi lưu trong phạm vi hệ thống kiểm soát |
| Thời gian | `created_at`, `expires_at`, `last_transition_at` | Khi nào dữ liệu được coi quá hạn |
| Trạng thái | `ACTIVE`, `FINALIZING`, `EXPIRED`, `DELETING`, `DELETED` | Tránh xóa khi còn được dùng hợp lệ |
| Phụ thuộc | `consumer_refs`, `lease_id`, `downstream_refs` | Ai đang sử dụng và cần đồng bộ |
| Xóa | `deletion_method_ref`, `cleanup_policy_ref` | Cách xóa dựa trên loại storage |
| Bằng chứng | `deletion_event_ref`, `exception_ref`, `last_verified_at` | Kết quả thực tế, không chứa payload |
| Vòng đời | `retention_policy_ref`, `backup_policy_ref` | Nghĩa vụ/giới hạn liên quan |

**Không lưu dữ liệu nhạy cảm thô trong catalog** để kiểm kê. Nếu tên file chứa họ tên hoặc số giấy tờ, nên dùng ID tham chiếu và giới hạn việc hiển thị đường dẫn. Số lượng, tuổi và trạng thái có thể được quan sát bằng metadata thay vì log raw file.

## 6. Xác định điểm kết thúc: event-driven hay TTL?

**Xóa theo sự kiện (event-driven cleanup)** áp dụng khi biết công việc nào đã kết thúc: upload được xử lý xong, báo cáo đã tải, import đã đối soát, job đã hủy hoặc phiên xác minh đã đóng.

**TTL (time-to-live)** là khoảng thời gian hoặc thời điểm dự kiến hết hạn. Nó tạo giới hạn dự phòng cho file bị bỏ quên hoặc công việc không phát sự kiện hoàn tất.

Nên cân nhắc **kết hợp cả hai**: xóa khi hết nhu cầu và sử dụng TTL/sweeper để dọn tài sản bị bỏ lại do lỗi.

| Cách tiếp cận | Ưu điểm | Giới hạn |
| --- | --- | --- |
| `try/finally` trong process | Dọn tốt khi luồng xử lý thoát bình thường hoặc có exception | Không chạy khi process bị kill, node mất hoặc storage không sẵn sàng |
| Xóa sau transaction/ack | Gắn với mốc nghiệp vụ đã hoàn thành | Cần bảo đảm mốc thật sự durable và downstream không còn cần dữ liệu |
| TTL tại cache/object | Giảm yêu cầu chạy cleanup riêng | Chỉ hỗ trợ trên backend cụ thể; lifecycle có thể không chạy đúng giây hết hạn |
| Scheduled sweeper | Thu hồi bản mồ côi do crash, timeout | Phải xác minh ownership, trạng thái và lease; tránh xóa dữ liệu đang chạy |
| Event/batch reconciliation | Theo dõi nguồn và bản sao xuống downstream | Có thể bất đồng bộ, phải đo lag và retry |
| Lifecycle policy của cloud storage | Dọn object/phiên upload theo điều kiện cấu hình | Version, multipart parts, replication và hold cần kiểm tra riêng |

**TTL không phải retention law hay quyền xóa tự động.** Nếu bản tạm nằm trong phạm vi legal hold hoặc nghĩa vụ giữ hợp lệ, phải có đường xử lý ngoại lệ và tách nội dung cần giữ khỏi bản phục vụ tạm. Ngược lại, không dùng yêu cầu giữ một bản chứng cứ tối thiểu làm lý do lưu mọi bản trung gian.

### TTL tính từ đâu?

- **`created_at + duration`:** tuổi tồn tại cố định; dễ kiểm soát giới hạn tối đa.
- **`last_accessed_at + duration`:** phù hợp cache có gia hạn; có thể bị giữ mãi bởi polling hoặc crawler.
- **`completed_at + duration`:** chỉ bắt đầu sau khi job hoàn thành; cần xử lý job không bao giờ hoàn thành.
- **`expires_at` do server quyết định:** dễ áp chính sách riêng cho mỗi activity, không tin client tự đặt vô hạn.
- **Sự kiện đóng activity:** có thể làm file hết mục đích trước TTL và cần xóa sớm hơn.

Với dữ liệu nhạy cảm, tránh gia hạn vô hạn dựa trên lượt đọc. Có thể đặt cả **idle TTL** và **absolute lifetime cap** nếu thực sự cần, kết hợp trạng thái công việc.

## 7. Vòng đời dữ liệu tạm an toàn

Một mô hình trạng thái giúp tách thời gian hợp lệ với quá trình xóa:

```mermaid
stateDiagram-v2
  [*] --> CREATED: Tạo bản tạm được phép
  CREATED --> ACTIVE: Bắt đầu xử lý
  ACTIVE --> FINALIZING: Output/transaction đã sẵn sàng
  FINALIZING --> ELIGIBLE: Hoàn tất, đã đối soát
  ACTIVE --> ELIGIBLE: Hủy/lỗi và không còn consumer
  CREATED --> ELIGIBLE: Quá TTL và không có lease hợp lệ
  ACTIVE --> REVIEW: TTL hết nhưng công việc chưa rõ trạng thái
  REVIEW --> ELIGIBLE: Xác minh an toàn để xóa
  REVIEW --> ACTIVE: Job còn cần và được phép tiếp tục
  ELIGIBLE --> DELETING: Worker nhận quyền cleanup
  DELETING --> DELETED: Backend xác nhận xóa theo phạm vi
  DELETING --> RETRY: Lỗi xóa/tạm không sẵn sàng
  RETRY --> DELETING: Retry có kiểm soát
  DELETED --> [*]
```

**Không áp máy móc một state machine cho mọi sản phẩm.** Đây là mô hình minh họa quan hệ giữa hoàn tất nghiệp vụ, hết hạn, trạng thái đang sử dụng và xóa. Trên hệ thống thật cần bổ sung branch `HELD`/`EXCEPTION` khi có nghĩa vụ giữ hoặc sự cố điều tra, và phân biệt `DELETED_AT_PRIMARY` với `ALL_COPIES_RECONCILED`.

### Mốc quan trọng: “hoàn tất” phải có bằng chứng

Với job ETL, “đã chạy hết câu lệnh” không đủ nếu transaction DB chưa commit hoặc consumer chưa ack. Với file upload, “đã nhận request” không đủ nếu bước kiểm tra virus hoặc chuyển tới storage chính còn chạy. Với export, cần xác định người nhận có thật sự cần khoảng thời gian tải lại hay không.

Một số hệ thống có thể lưu **kết quả/ticket tối thiểu** sau khi xóa file tạm. Việc lưu kết quả riêng cần purpose, nhãn và retention của chính nó.

## 8. Xóa logic, xóa vật lý và cryptographic erasure

Các từ “delete”, “purge”, “remove” và “erase” có thể được dùng không nhất quán. Trong tài liệu vận hành, nên ghi chính xác **phạm vi và ý nghĩa kỹ thuật**.

| Kiểu xử lý | Điều gì xảy ra? | Điều không thể mặc định |
| --- | --- | --- |
| **Ẩn/thu hồi quyền** | Người dùng/API không còn truy cập | Dữ liệu vẫn có thể tồn tại ở backend |
| **Xóa logic/soft delete** | Bản ghi bị đánh dấu xóa, không còn hiển thị trong nghiệp vụ thông thường | Bytes, lịch sử, replica và backup chưa chắc đã xóa |
| **Xóa tham chiếu** | Bỏ key/link/metadata trỏ tới object | Object có thể vẫn tồn tại hoặc bị truy cập bằng tham chiếu khác |
| **Hard delete ở ứng dụng/storage** | Backend xử lý lệnh xóa bản ghi/object theo cơ chế của nó | Không chứng minh mọi bản sao/physical block đã bị ghi đè |
| **Purge theo lifecycle** | Hệ thống dọn dữ liệu hết thời hạn và version liên quan | Thời điểm thực thi/replica/hold phải kiểm tra thực tế |
| **Cryptographic erasure** | Làm mất khả năng giải mã bằng cách hủy khóa thích hợp | Cần quản trị khóa độc lập, phạm vi mã hóa đúng, không còn bản plaintext/khóa sao lưu còn dùng được |
| **Sanitization ở cấp thiết bị** | Dùng cơ chế xóa/phá hủy phù hợp với phương tiện lưu trữ | Không đồng nghĩa một lệnh xóa file có thể thực hiện ở cấp block trên SSD/cloud |

### SSD, copy-on-write và storage bất biến

Trên SSD, filesystem copy-on-write, object store hoặc hệ thống có snapshot, **ghi đè file nhiều lần không phải bảo đảm xóa sạch bản vật lý**, do wear leveling, deduplication, block remapping hoặc versioning. Với cloud object, xóa phiên bản hiện hành có thể chỉ tạo **delete marker** nếu bucket bật versioning; các version cũ có thể tiếp tục tồn tại theo cấu hình.

Vì vậy, lựa chọn mức đảm bảo cần dựa trên **mô hình đe dọa, đặc tính storage, khóa mã hóa, quy trình của nhà cung cấp và nghĩa vụ áp dụng**. Đối với hệ thống cloud, không tự khẳng định đáp ứng yêu cầu xóa thiết bị vật lý từ một lệnh `DELETE` ở API.

### Khi cryptographic erasure có ích?

Nếu dữ liệu đã được mã hóa đúng phạm vi bằng khóa độc lập và không có bản plaintext hay bản backup khóa còn sử dụng, hủy khóa có thể làm dữ liệu trở nên không thể giải mã theo giả định mật mã. Nhưng:

- Khóa chia sẻ quá rộng có thể khiến hủy khóa ảnh hưởng cả dữ liệu còn phải giữ.
- Bản export/plaintext, log, cache và processor copies không được xử lý chỉ bằng hủy khóa nguồn.
- Mã khóa còn trong backup, key escrow hoặc cache có thể làm giả định hủy khóa không còn đúng.
- Cần bằng chứng quản trị khóa, loại bỏ version phù hợp và phép kiểm tra đáp ứng mục tiêu.

**Không dùng “đã mã hóa” làm lý do để bỏ qua minimization hoặc retention.**

## 9. Bảo vệ dữ liệu tạm khi nó còn tồn tại

Dữ liệu tạm không được phép có bảo vệ yếu hơn chỉ vì ngắn hạn. Với bản sao nguyên nội dung, nhãn và ràng buộc từ nguồn thường tiếp tục áp dụng trừ khi đã có đánh giá khác.

Những kiểm soát cần xem xét:

- **Không dùng đường dẫn do client quyết định** để tạo hoặc xóa file; đặt dưới namespace riêng của ứng dụng/tenant.
- **Tên ngẫu nhiên không chứa PII**, không lộ token hoặc đường dẫn thật trong response/log.
- **Phân quyền hạn chế**, tránh thư mục shared world-readable; thiết lập quyền phù hợp filesystem, container và workload identity.
- **Giới hạn dung lượng, số file và thời gian tồn tại** để giảm DoS hoặc tài nguyên bị chiếm.
- **Mã hóa khi lưu và truyền** theo rủi ro; kiểm soát key và quyền giải mã, kể cả cho người vận hành.
- **Scope theo tenant/job**, chống đoán ID và kiểm tra người đọc/download.
- **Không log raw upload, request body, file content, token hoặc key**; audit chỉ lưu metadata cần thiết.
- **Không gửi sang processor ngoài mục đích** chỉ để “quét” hoặc “backup tạm” nếu chưa đánh giá bên nhận.
- **Kiểm soát cache**, signed URL, object versioning, nội dung CDN và chính sách invalidation.
- **Chống race** giữa cleanup, consumer và retry bằng lease/version hoặc cơ chế phù hợp.

Một file tạm chứa định danh vẫn là dữ liệu liên quan cá nhân dù chỉ tồn tại vài phút. Quyền truy cập, thông báo, mục đích và dữ liệu lưu bổ sung cần dựa vào chính sách và quy định áp dụng.

## 10. Ví dụ Java: xử lý file tạm và dọn trong finally

Ví dụ dưới đây minh họa nguyên tắc với Java. Nội dung đầu vào là dữ liệu giả/được phép xử lý. **Không dùng đoạn mã này như một dịch vụ upload production hoàn chỉnh** vì còn cần kiểm tra quyền người dùng, content type thực, giới hạn kích thước, malware scan, timeouts, chống zip bomb và các biện pháp theo hệ thống.

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public final class TemporaryDocumentProcessor {
    private final Path appTempDirectory;

    public TemporaryDocumentProcessor(Path appTempDirectory) {
        // Đảm bảo thư mục do ứng dụng quản trị, quyền đã cấu hình
        // riêng và không dùng trực tiếp user-controlled path.
        this.appTempDirectory = appTempDirectory;
    }

    public void handle(InputStream approvedInput) throws IOException {
        // Tạo tên mới, khó đoán, không chứa PII/file name của user.
        Path tempFile = Files.createTempFile(
            appTempDirectory, "job-", ".bin"
        );

        try {
            // Production cần giới hạn số byte từ input và xác minh
            // định dạng, quyền, nội dung trước khi xử lý.
            Files.copy(approvedInput, tempFile,
                java.nio.file.StandardCopyOption.REPLACE_EXISTING);

            // Xử lý và lưu kết quả chính thức ở nơi được phép.
            processWithApprovedWorkflow(tempFile);
        } finally {
            // Dọn ở đường chạy thường/exception; không bảo vệ khi
            // process bị kill hoặc host crash. Cần sweeper dự phòng.
            try {
                Files.deleteIfExists(tempFile);
            } catch (IOException cleanupError) {
                // Ghi metadata an toàn (job ID / error code),
                // không log raw path chứa PII hoặc nội dung file.
                recordCleanupFailureWithoutPayload(cleanupError);
            }
        }
    }

    private void processWithApprovedWorkflow(Path path) throws IOException {
        // Minh họa: triển khai riêng theo activity được phép.
    }

    private void recordCleanupFailureWithoutPayload(IOException e) {
        // Đưa cleanup failure vào hệ thống theo dõi an toàn.
    }
}
```

### Giới hạn quan trọng của ví dụ

1. `finally` chỉ chạy khi quá trình thực thi tới phần đó. Nếu node mất, tiến trình bị kill hoặc container bị hủy đột ngột, cần cleanup job riêng.
2. Thư mục `appTempDirectory` phải được cấu hình, tạo với **quyền phù hợp** và cách ly tenant/job khi cần. `createTempFile` không tự thay thế việc kiểm soát ACL của thư mục trên mọi nền tảng.
3. `Files.copy` trong ví dụ **không giới hạn số byte**; triển khai thật phải chặn file quá lớn và giới hạn dung lượng trước/khi đọc stream.
4. Khi có asynchronous consumer, không được xóa file sau khi enqueue nếu consumer chưa nhận hoặc đã phụ thuộc vào path đó.
5. Nếu cleanup thất bại, cần retry/alert; không “nuốt lỗi” rồi cho rằng file đã bị xóa.
6. Thao tác delete file chỉ có nghĩa trong phạm vi filesystem; không chứng minh snapshot, SSD block hoặc backup đã được sanitization.
7. Ví dụ dùng `REPLACE_EXISTING` với file mới vừa tạo; ứng dụng production cần tránh các tình huống can thiệp vào đường dẫn, symlink, quyền chia sẻ và kiểm soát race theo môi trường.

### Nếu có thể, tránh tạo file ngay từ đầu

Một số hoạt động có thể xử lý bằng **stream**, sử dụng bộ giới hạn dung lượng và trả output trực tiếp hoặc chỉ lưu kết quả cần thiết. Tuy nhiên, thư viện parser, anti-malware hoặc xử lý ảnh có thể yêu cầu seekable file; cần đánh giá **khả năng streaming thực** của thư viện thay vì giả định tất cả thao tác ở RAM.

## 11. Scheduled cleanup chịu được crash, retry và concurrency

Một tiến trình dọn dẹp định kỳ có nhiệm vụ tìm tài sản hết hạn hoặc bị bỏ lại. Nó **không nên** quét một thư mục tùy ý rồi xóa mọi file cũ hơn số giờ nhất định.

### Thuật toán khái niệm

```text
For each candidate returned by authoritative temp-asset registry:
  1. Kiểm tra source, owner, tenant, storage namespace, policy version.
  2. Kiểm tra trạng thái: không còn consumer hợp lệ, đã quá hạn,
     không có legal hold/ngoại lệ, không còn lease còn hiệu lực.
  3. Claim cleanup bằng compare-and-set trên revision/lease.
  4. Kiểm tra lại quyền sở hữu/path/object_id và điều kiện an toàn.
  5. Xóa tại backend bằng API phù hợp; không dùng path do client gửi.
  6. Xác minh kết quả theo ngữ nghĩa của backend, xử lý version nếu có.
  7. Ghi outcome: DELETED / PARTIAL / RETRY / HELD / FAILED.
  8. Reconcile downstream/backup theo chính sách liên quan.
```

### Bốn thuộc tính thiết yếu

- **Idempotency:** chạy lại cùng cleanup không xóa nhầm tài sản khác, kể cả khi đã xóa thành công trước đó.
- **Ownership:** chỉ xóa asset do workflow được phép quản lý, đúng namespace, đúng tenant và đúng backend.
- **Concurrency safety:** tránh xóa file khi producer/consumer còn sử dụng hợp lệ; cần state/lease/version và xử lý stale worker.
- **Observability:** phát hiện quá hạn, lỗi dọn, vùng lưu mới bị bỏ sót, độ trễ và phần còn tồn tại.

Một công việc chạy quá TTL không nên bị xóa một cách mù quáng. Cần phân biệt **job bị treo** với job xử lý lâu có quyền tiếp tục, có heartbeat và giới hạn tuyệt đối phù hợp; mọi gia hạn phải có điều kiện.

### Vì sao không dùng age-only cleanup?

Một file có `mtime` cũ có thể vẫn đang được mở, hoặc bị sao chép giữ nguyên timestamp; một file mới hơn có thể đã hết mục đích. Trên hệ thống phân tán, đồng hồ lệch cũng gây sai lệch tuổi.

Registry/trạng thái nghiệp vụ đáng tin hơn quy tắc `mtime < now - N` trong nhiều luồng có rủi ro cao. Với thư mục cache thuần túy do ứng dụng quản lý, age-based cleanup có thể phù hợp sau khi xác định rằng tất cả nội dung đều có thể tái tạo và không có consumer cần giữ quá ngưỡng.

## 12. Mẫu metadata quản trị dữ liệu tạm

Mẫu YAML sau dùng **ID và dữ liệu giả**, chỉ minh họa cách mô tả policy; không phải cấu hình chuẩn của Kubernetes, AWS, một database hay framework cụ thể.

```yaml
temp_asset_id: TEMP-DOC-PROCESS-EXAMPLE-001
asset_type: intermediate_ocr_input
owner_service: document-processing-service
owner_team: identity-workflow
environment: production

source:
  source_asset_ref: DOC-UPLOAD-EXAMPLE-001
  processing_activity_id: ACT-VERIFY-CASE-IDENTITY
  purpose: extract_approved_fields_for_case_review

classification:
  confidentiality: RESTRICTED
  sensitive_categories:
    - identity_data
  tenant_scope: TENANT-EXAMPLE-A
  review_status: APPROVED_FOR_THIS_WORKFLOW

storage:
  backend: isolated_temp_object_namespace
  object_ref: OBJECT-ID-EXAMPLE-123
  raw_user_filename_stored_in_metadata: false
  encrypted_per_policy: true
  restricted_access_roles:
    - approved-document-worker

lifecycle:
  created_at: "2026-11-30T09:00:00+07:00"
  expires_at: "2026-11-30T10:00:00+07:00"
  delete_on:
    - successful_processing_and_reconciliation
    - canceled_without_active_consumer
    - approved_expiry_without_active_lease
  cleanup_policy_ref: "TEMP-DOC-CLEANUP-POLICY"
  lease_ref: null
  legal_hold_state: NONE
  state: ACTIVE

copies_and_derivatives:
  produced_assets:
    - OCR-TEXT-EXAMPLE-001
    - VERIFICATION-STATUS-EXAMPLE-001
  cache_refs:
    - OCR-CACHE-EXAMPLE-001
  approved_processor_ref: "OCR-PROCESSOR-REVIEWED"
  backup_policy_ref: "TEMP-STORAGE-BACKUP-REVIEW"

audit:
  log_raw_document: false
  log_raw_ocr_text: false
  deletion_event_ref: null
  last_cleanup_result: NOT_ATTEMPTED
  evidence_ref: null
```

Trong ví dụ, `expires_at` và `delete_on` chỉ mô tả **chính sách cần thực thi**; một dòng YAML không xóa được object. `OCR-TEXT-EXAMPLE-001` có thể là tài sản dẫn xuất cần retention riêng; không tự xóa hoặc giữ mãi mà không đánh giá mục đích. `legal_hold_state: NONE` phải được xác minh từ nguồn có thẩm quyền, không tin giá trị do client tự khai.

## 13. Object storage: xóa object chưa chắc xóa version

Đối với file tạm được lưu trong bucket/object storage, cần hiểu các lớp:

1. **Object hiện hành:** nơi API đọc bằng key.
2. **Object version cũ:** tồn tại khi bật versioning; delete có thể tạo marker thay vì xóa phiên bản trước.
3. **Multipart upload chưa hoàn tất:** những phần dữ liệu đã truyền có thể còn chiếm storage cho tới khi bị abort/lifecycle xử lý.
4. **Replica/cross-region copy:** có thể có độ trễ hoặc quy tắc retention khác.
5. **Snapshot/backup/archival tier:** có lifecycle riêng, không phụ thuộc một lệnh delete hiện tại.
6. **CDN/cache và signed URL:** đường truy cập có thể còn hiệu lực sau thay đổi metadata nếu backend/edge chưa đồng bộ.
7. **Object lock/hold:** có thể ngăn xóa hoặc trì hoãn theo chính sách.

### Checklist cho bucket chứa file tạm

| Mục | Cần xác minh |
| --- | --- |
| Namespace và IAM | Chỉ workload được phép đọc/ghi/xóa; tách môi trường và tenant khi cần |
| Object naming | Dùng ID opaque, không dùng filename có thông tin khách hàng |
| TTL/lifecycle | Có rule thực tế cho object, version và multipart upload theo thiết kế |
| Encryption | Quyền khóa, bản plaintext khác, key rotation và audit |
| Egress | Signed URL có TTL, phạm vi, revoke/invalidate khi khả thi |
| Replication | Phạm vi bản sao, vùng xử lý và thời gian đồng bộ |
| Legal hold | Không tự xóa khi chính sách giữ hợp lệ đang áp dụng |
| Verification | Hiểu ngữ nghĩa `DELETE` và cách xác nhận theo backend |
| Evidence | Ghi asset ID, object ref, version/loại xóa, outcome, không ghi raw nội dung |

**Cloud lifecycle không phải đồng hồ chính xác tuyệt đối.** Rule có thể đánh dấu object đủ điều kiện xóa trước khi dọn thực tế. Khi yêu cầu một mốc chặt, cần hiểu SLA/độ trễ của backend, thiết kế quyền chặn truy cập và giám sát trạng thái pending.

## 14. Database staging, temp table và job ETL

Trong ETL/ELT, dữ liệu tạm có thể chứa **toàn bộ bản ghi nguồn** trước khi lọc hoặc tổng hợp. Một chiến lược lưu trữ tối thiểu cần giới hạn cả schema staging và lifetime.

### Những trường hợp phổ biến

- Bảng staging nhận file nhập để kiểm tra schema, rồi merge sang nguồn chuẩn.
- Bảng tạm phục vụ JOIN hoặc aggregate; một số hệ quản trị tự quản lý bảng temp theo session/transaction.
- Bản snapshot để chạy thử migration hoặc validate dữ liệu.
- Data lake raw zone dùng làm vùng nhận dữ liệu trước khi curated.
- Bảng reject/error chứa các dòng lỗi trong lúc import.
- CDC/replay buffer chờ downstream xác nhận.

### Khi nào có thể xóa?

Chỉ sau khi xác định **điểm commit/ack** phù hợp:

- Input đã validate và dữ liệu đích đã commit đúng.
- Những record lỗi đã được xử lý theo một quy trình riêng, không để file tạm tồn tại vô thời hạn.
- Có bằng chứng đối soát số dòng, checksum/tổng cần thiết hoặc bất biến nghiệp vụ.
- Consumer hợp lệ không còn phụ thuộc vào raw staging.
- Không có hold/retention khác cần áp dụng cho bản dữ liệu này.

Với source of truth chứa giao dịch, không đánh đồng staging với **event ledger** hoặc dữ liệu phục hồi bắt buộc. Xóa sai dữ liệu còn dùng để replay hoặc đối soát có thể làm mất khả năng xử lý sự cố.

### Ví dụ mô tả chính sách staging

```yaml
staging_dataset:
  asset_id: TEMP-IMPORT-EXAMPLE
  source_ref: ORDER-IMPORT-FILE-EXAMPLE
  allowed_columns:
    - order_ref
    - status
    - quantity
  prohibited_columns:
    - identity_document_image
    - unrelated_customer_profile
  cleanup_trigger: successful_commit_and_reconciliation
  retry_policy_ref: IMPORT-RETRY-POLICY
  failed_rows_policy_ref: IMPORT-ERROR-RETENTION
  raw_payload_logging: false
```

Mẫu này chỉ mô tả mục tiêu quản trị. Database thật cần index/schema, quyền, transaction, quy trình migration và cơ chế purge riêng. Không tự chạy lệnh `TRUNCATE` hoặc `DROP` trên bảng được xem là “staging” khi chưa có bằng chứng sở hữu/phạm vi và tác động.

## 15. Cache, queue và thông tin hết hạn

### Cache

Cache có thể là dữ liệu tạm nhưng nhiều cache có **khả năng tái tạo** từ nguồn. Nếu cache chứa identity data, kết quả tìm kiếm hoặc trạng thái giao dịch, cần phân loại đúng và kiểm tra:

- Key có scope người dùng/tenant, không dùng chung cho câu hỏi nhạy cảm.
- TTL không vượt nhu cầu; không gia hạn vô hạn chỉ vì có một consumer polling.
- Invalidate ngay khi nguồn thay đổi quyền, nhãn, mục đích hoặc bị xóa.
- Không cache dữ liệu không cần hoặc raw token.
- Backups/replicas của cache có thể tồn tại và cần chính sách riêng.

### Queue, retry và dead-letter queue

Một message được xử lý xong và ack theo cơ chế broker có thể được xóa khỏi hàng đợi phục vụ, nhưng **không mặc nhiên xóa** các bản log, DLQ, snapshot hoặc consumer copy. Trong hệ thống at-least-once delivery, consumer cần idempotency và cơ chế xử lý retry.

Nếu message chứa bản scan giấy tờ hoặc request body đầy đủ, nên cân nhắc **gửi ID tham chiếu tới storage đã phân quyền** thay vì gửi raw payload tới nhiều consumer. Khi dữ liệu nguồn bị xóa, cần xác định message/bản retry có thể còn nội dung hay không.

### Một lỗi điển hình

Worker nhận message chứa đường dẫn file tạm, nhưng producer xóa file ngay sau khi publish. Broker có thể giữ message lâu hơn vòng đời file, dẫn đến **consumer thất bại**; nếu producer giữ file vô thời hạn để tránh lỗi, lại gây **tồn đọng dữ liệu nhạy cảm**.

Giải pháp cần thống nhất **mốc ack, lease/ownership, TTL tối đa, retry và trạng thái terminal**. Khi message thất bại vĩnh viễn, chuyển sang workflow lỗi với retention/cleanup rõ, thay vì để file tạm ở trạng thái “đang xử lý” mãi.

## 16. Pipeline AI/RAG, OCR và dữ liệu dẫn xuất tạm

Một pipeline tài liệu có thể tạo nhiều bản trung gian:

```mermaid
flowchart LR
  U["Upload được phép"] --> STORE["Temp input có TTL"]
  STORE --> OCR["OCR / parser"]
  OCR --> TXT["Văn bản trích xuất tạm"]
  TXT --> CHUNK["Chunk / embedding"]
  CHUNK --> INDEX["Index được duyệt nếu cần"]
  TXT --> CHECK["Kiểm tra dữ liệu tối thiểu"]
  CHECK --> RESULT["Kết quả nghiệp vụ tối thiểu"]
  STORE --> CLEAN["Cleanup theo sự kiện / TTL"]
  TXT --> CLEAN
  CHUNK --> CLEAN
  INDEX --> LIFE["Quyền nguồn, retention, sửa/xóa"]
  RESULT --> LIFE
  CLEAN --> AUDIT["Metadata audit, không lưu raw"]
```

### Không gộp tất cả thành một loại dữ liệu

- **File upload tạm:** có thể xóa sau khi bước xử lý hoàn tất.
- **OCR text:** có thể chỉ cần cho việc xác minh; nếu lưu lại phải có mục đích và thời hạn riêng.
- **Chunk/embedding:** nếu tạo để dùng trong RAG, trở thành tài sản dẫn xuất cần nhãn, owner, ACL, tenant và cơ chế xóa/reindex.
- **Prompt/response:** không nên ghi raw vào log hoặc data lake chỉ để debug.
- **Kết quả xác minh:** có thể được giữ theo activity riêng, nhưng phải hạn chế trường và retention.
- **Model/training artifact:** nếu sử dụng dữ liệu cho huấn luyện/evaluation, cần xét purpose và khả năng loại bỏ ảnh hưởng của dữ liệu, không mặc định xóa source đã đủ.

Khi tài liệu bị sửa, thu hồi quyền hoặc xóa, cần cập nhật/xóa bản dẫn xuất liên quan theo policy. **Vector không tự là dữ liệu ẩn danh**; việc xóa chunk trong index cũng chưa chắc xóa mọi cache, replica hoặc output đã tạo.

### Điểm xuất tới model provider

Trước khi gửi file/text sang provider, nên đánh giá dữ liệu thực sự cần gửi, vai trò của provider, điều kiện sử dụng input/output, việc ghi log/training, subprocessors, vùng xử lý và xóa/trả bản sao. Một “temp prompt” có thể trở thành dữ liệu lưu của một bên khác nếu hợp đồng/cấu hình cho phép; cần kiểm chứng thay vì giả định provider tự xóa cùng lúc ứng dụng xóa file.

## 17. Log, crash dump và observability cũng cần minimization

Một công cụ dọn file tạm có thể vô tình **tạo một bản sao mới** khi ghi log:

```text
BAD:  cleanup failed for /tmp/upload_NGUOI-DUNG_SO-GIAY-TO.jpg
BAD:  unable to parse document: <full OCR text>
BAD:  deleting temporary credential: <raw secret>

BETTER: temp_asset_id=TEMP-EXAMPLE-001
        operation=DELETE
        result=RETRY
        reason_code=STORAGE_TIMEOUT
        correlation_id=CORR-EXAMPLE-005
```

Audit cần đủ để trả lời **job nào, asset nào, policy nào, khi nào, đã xóa phần gì và còn gì pending**, nhưng không phải giữ nguyên nội dung cần xóa.

Những nguồn phụ cần kiểm tra:

- HTTP middleware log request/response body, header, cookie.
- Exception trace, APM span attribute và crash reporter.
- Core/heap dump chứa buffer hoặc object đã giải mã.
- OS swap/pagefile và vùng file tạm của thư viện thứ ba.
- CI log và debug artifact được giữ lâu hơn công việc.
- Log của cleanup worker chứa path/token truy cập storage.
- Monitoring SaaS và processor phụ tiếp tục giữ raw event.

**Không thể khẳng định “không còn dữ liệu tạm” chỉ vì thư mục được dọn**, nếu heap dump, telemetry hoặc backup vẫn có nội dung. Cần giảm việc tạo bản sao từ đầu và ghi rõ phạm vi xóa được xác minh.

## 18. Lỗi xóa và ngoại lệ cần xử lý ra sao?

Một cleanup workflow cần có kết quả rõ ràng thay vì chỉ hai trạng thái “success/fail”.

| Kết quả | Ý nghĩa | Hành động |
| --- | --- | --- |
| `DELETED` | Backend xác nhận thao tác xóa theo phạm vi đã định | Ghi thời điểm/bằng chứng; đối chiếu các bản sao liên quan |
| `NOT_FOUND` | Object không tìm thấy ở nơi dự kiến | Có thể thành công idempotent, nhưng cần xác minh đúng ID/namespace |
| `RETRYABLE_ERROR` | Timeout, lỗi kết nối hoặc backend tạm không sẵn sàng | Retry với backoff, deadline và giám sát |
| `PERMISSION_DENIED` | Worker không có quyền xóa | Điều tra quyền; không tăng quyền mù quáng |
| `ACTIVE_LEASE` | Consumer hợp lệ còn sử dụng | Hoãn có giới hạn, cảnh báo nếu quá tuổi tối đa |
| `HELD_BY_POLICY` | Có hold/nghĩa vụ lưu phù hợp | Tách sang vùng và chế độ retention được duyệt nếu cần |
| `PARTIAL_DELETION` | Xóa chính nhưng một số version/replica/processor còn pending | Ghi phạm vi và xử lý tiếp |
| `UNVERIFIED` | Lệnh xóa được gọi nhưng chưa có xác nhận theo ngữ nghĩa storage | Không báo “mọi bản sao đã xóa” |
| `INVALID_OWNERSHIP` | Object/path ngoài namespace hoặc metadata đáng ngờ | Không xóa; chuyển security review |
| `CONFLICT` | Revision/lease thay đổi trong khi cleanup | Đọc lại trạng thái và quyết định lại |

### Retry cần có giới hạn

- Backoff và jitter giúp tránh dồn tải khi storage lỗi.
- Idempotency tránh xóa sai hoặc tạo trùng evidence khi chạy lại.
- Giới hạn tuổi, số lần retry và cảnh báo khi backlog quá hạn.
- Không cấp quyền admin toàn bucket cho cleanup worker chỉ để “chạy được”.
- Một lệnh trả `404 Not Found` có thể là kết quả kỳ vọng sau delete trước đó nhưng không chứng minh **đúng object** đã từng bị xóa; phải đối chiếu key, namespace, revision và audit.

### Khi legal hold hoặc vụ việc điều tra đang diễn ra

Không để sweeper tự bỏ qua nghĩa vụ giữ hợp lệ. Hold phải đến từ **nguồn có thẩm quyền**, có owner, phạm vi, thời hạn rà soát và quyền hạn chế; không tin field do client tự khai. Có thể cần chuyển từ thư mục phục vụ rộng quyền sang vùng lưu có kiểm soát, nhưng phải tránh nhân bản dữ liệu không cần và ghi rõ quyết định.

## 19. Giám sát và bằng chứng xóa

**Không thể kiểm soát thứ không đo được.** Các metric nên cho thấy cả độ phủ và tính đúng, không chỉ số lượng file được dọn.

| Metric | Câu hỏi |
| --- | --- |
| `temp_assets_active` | Hiện còn bao nhiêu asset tạm theo backend, purpose, nhãn? |
| `temp_assets_expired` | Bao nhiêu asset quá hạn và chưa có quyết định xử lý? |
| `temp_bytes_expired` | Dung lượng quá hạn ước tính theo nguồn? |
| `cleanup_success_rate` | Tỷ lệ xử lý thành công theo backend và policy? |
| `cleanup_lag` | Thời gian từ khi đủ điều kiện tới khi backend xác nhận xóa? |
| `cleanup_retry_backlog` | Bao nhiêu lỗi đang chờ xử lý, tuổi lớn nhất? |
| `orphan_assets_found` | Có bao nhiêu asset nằm trong storage nhưng không khớp registry? |
| `active_lease_overdue` | Có công việc treo giữ dữ liệu tạm quá thời gian hợp lệ? |
| `downstream_deletion_pending` | Bao nhiêu bản cache/index/processor/backup chưa đối soát? |
| `unexpected_temp_egress` | Có file tạm xuất ra log, BI, email hoặc đối tác ngoài purpose? |
| `classification_coverage` | Bao nhiêu asset có nhãn, owner, tenant và policy? |
| `restored_deleted_data_incidents` | Có trường hợp restore làm dữ liệu bị xóa tái xuất hiện? |

### Bằng chứng cần ghi

Một deletion event có thể gồm:

```yaml
deletion_event:
  event_id: DELETE-EVENT-EXAMPLE-001
  temp_asset_id: TEMP-EXAMPLE-001
  actor_type: cleanup_worker
  activity_ref: ACT-DOC-PROCESS-EXAMPLE
  policy_version: TEMP-CLEANUP-V2
  reason_code: PROCESSING_COMPLETED
  requested_at: "2026-11-30T09:10:00+07:00"
  confirmed_at: "2026-11-30T09:10:02+07:00"
  backend_result: DELETED
  verified_scope: primary_temp_object
  downstream_state: PENDING_RECONCILIATION
  raw_payload_logged: false
```

`verified_scope: primary_temp_object` nói rõ chỉ xác nhận **bản object tạm chính**. Nếu còn backup, phiên bản object khác, log hoặc processor, chúng phải có kết quả riêng. Không ghi `ALL_COPIES_DELETED` khi chưa kiểm chứng.

Bằng chứng xóa cũng là tài sản quản trị: cần phân quyền, chống sửa, retention riêng và minimization. Không cần đưa nội dung file vào chứng cứ để chứng minh sự kiện xóa.

## 20. Kiểm thử: đường bình thường, lỗi và khôi phục

Bộ test cần dùng **dữ liệu giả**, nội dung không thuộc người thật, không có key đang sử dụng và một backend test cô lập.

| Ca kiểm thử | Kết quả kỳ vọng |
| --- | --- |
| Job xử lý hoàn tất đúng và không còn consumer | File tạm bị xóa theo trigger, có outcome |
| Job ném exception giữa chừng | `finally` cố dọn và ghi lỗi nếu không thành công |
| Process bị kill trước `finally` | Sweeper phát hiện asset mồ côi sau thời hạn và xử lý |
| Object còn active lease hợp lệ | Không xóa dù tuổi lớn; có kiểm soát absolute cap và review |
| Lease đã hết nhưng worker cũ còn chạy | CAS/revision/lease logic tránh xóa nhầm hoặc ghi đè trạng thái |
| Hai cleanup worker cùng nhận candidate | Chỉ một worker claim thành công; chạy lại idempotent |
| Retry lệnh xóa sau timeout | Không xóa object mới tái sử dụng key; đối chiếu identity/version |
| Backend trả 404 vì object đã xóa | Ghi kết quả idempotent có kiểm chứng, không tự kết luận tất cả bản sao |
| Path chứa `../` hoặc symlink tới ngoài vùng quản lý | Từ chối xóa, chuyển review; không dùng path do client gửi |
| Job tạo tên file chứa số giấy tờ | Test phát hiện; tên opaque được dùng thay thế |
| Debug log chứa nội dung upload/secret | Sanitizer và contract test chặn raw payload |
| Object store bật versioning | Phát hiện version/delete marker và áp policy theo từng loại bản |
| Multipart upload bị bỏ dở | Lifecycle/abort policy dọn parts theo điều kiện |
| Cache có dữ liệu tenant A rồi người B truy vấn cùng key | Không phục vụ sai tenant; kiểm tra cache scope |
| RAG chunk còn sau khi file nguồn bị xóa | Lineage/invalidation xử lý theo policy, không tiếp tục retrieval trái quyền |
| Processor OCR còn bản input tạm | Theo dõi xác nhận xóa/retention theo thỏa thuận |
| Backup restore file đã xóa | Áp lại quyết định xóa/giới hạn trước khi phục vụ |
| File tạm có hold hợp lệ | Không xóa sai; giới hạn quyền và ghi exception |
| Job ETL chưa commit dữ liệu đích | Không xóa staging còn cần cho khôi phục |
| Dữ liệu tạm đã xóa nhưng audit metadata còn | Audit retention độc lập, không chép raw nội dung |
| Cleanup storage mất quyền | Báo `PERMISSION_DENIED`, alert; không tự mở toàn bộ quyền bucket |
| New source tạo file trong vùng không được inventory | Orphan discovery và review, không xóa mù |
| Test dữ liệu nhạy cảm từ production bị đưa vào staging | Chặn/cần review, ưu tiên synthetic data |

### Ví dụ test tư duy cho state machine

```text
GIVEN temp_asset.state = ACTIVE
  AND lease.expires_at > server_now
WHEN cleanup_worker.scan()
THEN delete_requested = false

GIVEN temp_asset.state = ELIGIBLE
  AND owner_namespace is valid
  AND no active lease or hold exists
WHEN worker.claim_with_revision()
THEN exactly one worker may proceed to deletion

GIVEN primary object was deleted
  AND OCR cache remains
WHEN deletion status is queried
THEN report primary=DELETED, downstream=PARTIAL
  NOT "all copies deleted"

GIVEN snapshot is restored after the deletion decision
WHEN service opens for traffic
THEN replay/apply current access and deletion policies first
```

Các assertion trên phải được chuyển thành integration tests phù hợp với database, object store, queue và hạ tầng thật; chỉ kiểm thử trên mock chưa chứng minh hành vi của provider.

## 21. Các lỗi thiết kế thường gặp

1. **Chỉ xóa trong `finally`:** crash, force kill, node failure hoặc disk lỗi khiến file bị bỏ lại.
2. **Dùng một TTL chung không xét purpose:** có workflow cần dọn sớm, có workflow cần xác minh hoàn tất trước.
3. **Xóa dựa duy nhất trên tuổi file:** job còn hợp lệ hoặc timestamp sai có thể gây xóa nhầm.
4. **Dùng path do client cung cấp:** nguy cơ traversal, symlink hoặc xóa ngoài namespace.
5. **Không phân tách tenant/job:** file tạm bị đọc, ghi đè hoặc cleanup chéo.
6. **Đặt tên file bằng email/số giấy tờ:** metadata, log và list bucket tạo thêm rò rỉ.
7. **Coi soft delete là đã xóa dữ liệu:** bản gốc có thể vẫn ở database.
8. **Coi cloud DELETE là xóa mọi version:** bucket versioning, replication và hold có thể giữ bản cũ.
9. **Dùng ghi đè file để bảo đảm xóa sạch SSD:** không phù hợp với mọi lớp lưu trữ.
10. **Quên multipart upload, DLQ, retry payload:** dữ liệu mồ côi tiếp tục tồn tại.
11. **Coi file temp đã xóa là xong:** log, cache, OCR, search index, backup và vendor vẫn có thể giữ dữ liệu.
12. **Không có owner và registry:** không biết temp asset thuộc activity nào hoặc ai được phép xóa.
13. **Giữ dữ liệu tạm vô hạn vì debug:** cần telemetry tối thiểu, retention và cơ chế hỗ trợ có kiểm soát.
14. **Xóa staging trước khi commit/ack:** mất dữ liệu cần thiết để đối soát hoặc khôi phục giao dịch.
15. **Đánh nhãn temp thấp hơn nguồn:** copy của giấy tờ vẫn nhạy cảm dù ở `/tmp`.
16. **Ghi raw payload khi báo lỗi cleanup:** chính hệ thống xóa tạo bản sao nhạy cảm mới.
17. **Chỉ dựa vào lifecycle cloud mà không kiểm chứng:** rule chậm, sai prefix, thiếu version hoặc không được áp.
18. **Thử xóa trên production bằng script không có giới hạn:** dễ xóa dữ liệu ngoài phạm vi hoặc không có đường hồi phục.
19. **Giữ tất cả theo legal hold không có phạm vi:** mở rộng retention không cần và tăng quyền truy cập.
20. **Không kiểm thử sau restore:** dữ liệu đã xóa xuất hiện lại ở endpoint hoặc index.
21. **Không quản trị cryptographic erasure:** khóa được chia sẻ rộng hoặc bản plaintext còn tồn tại.
22. **Để allowlist/metadata do client quyết định:** kẻ gọi có thể đặt expiry dài vô hạn hoặc đánh dấu hold sai.
23. **Không có bộ đo cleanup lag:** backlog tích lũy mà tổ chức không biết.
24. **Tự khẳng định “đã xóa hoàn toàn”:** chỉ có bằng chứng xóa tại một backend và chưa đối chiếu các bản.

## 22. Bài thực hành: dọn dữ liệu tạm của hệ thống xử lý tài liệu

Một nền tảng hỗ trợ có luồng:

- Khách hàng tải ảnh giấy tờ để xác minh một yêu cầu đặc biệt.
- API lưu file vào `temp-upload-bucket`, phát event cho OCR worker.
- OCR worker tải ảnh về thư mục tạm, tạo `ocr_text.json`, ảnh preview và kết quả `verification_status`.
- Một dịch vụ khác dùng OCR text tạo chunk/embedding cho RAG dù chưa có nhu cầu rõ ràng.
- Middleware ghi full request body trong debug log; queue có DLQ; backup job chụp snapshot bucket.
- Kết quả đã xác minh được lưu vào ticket nhưng file upload và OCR text không có TTL.
- Bucket có thể bật versioning; một bên xử lý OCR bên ngoài cũng có bản input.
- Cleanup scheduler hiện xóa mọi file trong `/tmp` quá một ngày, không kiểm tra owner/lease.

### Nhiệm vụ

1. Phân loại những tài sản nào thực sự là **temp**, những tài sản nào cần retention riêng và những tài sản nào không nên được tạo.
2. Thiết kế **data map** chứa nguồn, consumer, điểm xuất, log, processor, cache/index, backup và bản dẫn xuất.
3. Đề xuất **trigger xóa sớm** và TTL dự phòng cho từng loại temp asset, không tự đặt thời hạn pháp lý.
4. Mô tả state machine với `ACTIVE`, `ELIGIBLE`, `DELETING`, `DELETED`, `RETRY`, `HELD`; giải thích hành vi khi job crash hoặc vẫn có lease.
5. Đề xuất cách ngăn cleanup xóa nhầm file ngoài namespace hoặc file mà consumer còn sử dụng.
6. Thiết kế phương án xử lý bucket versioning, multipart upload, processor copy, log và backup mà không tuyên bố sai rằng mọi bản đã xóa ngay.
7. Viết ba test dương, năm test âm và hai test sự cố/restore.
8. Định nghĩa mẫu audit event/metric để kiểm chứng từng phần của việc xóa, không lưu số giấy tờ hay OCR text.

### Gợi ý đáp án

| Tài sản | Đánh giá | Hướng xử lý |
| --- | --- | --- |
| File upload ban đầu | Temp input cho activity xác minh | Nhãn tương ứng dữ liệu nguồn, xóa sau bước hoàn tất được xác nhận, TTL dự phòng |
| File tải về trên worker | Bản temp của upload | Thư mục riêng, hạn chế quyền, cleanup `finally` và sweeper |
| OCR text trung gian | Dữ liệu dẫn xuất có thể chứa định danh tương tự ảnh | Chỉ giữ khi cần cho workflow; xóa theo purpose; đánh giá processor |
| Ảnh preview | Bản dẫn xuất phục vụ kiểm tra | Giới hạn người xem và thời gian tồn tại; dọn cache |
| `verification_status` | Kết quả có thể phục vụ nghiệp vụ riêng | Chỉ giữ trường cần thiết theo activity/retention riêng |
| Chunk/embedding RAG | Dẫn xuất không có mục đích rõ cho case này | Đánh giá có nên tạo không; nếu không, ngừng pipeline và xử lý bản đã có |
| Debug log | Có nguy cơ chứa raw giấy tờ/secret | Ngừng raw logging, xử lý log cũ theo policy, giảm quyền |
| DLQ/retry payload | Có thể là bản sao input | Hạn chế payload/retention và có quy trình xử lý terminal |
| Backup/version cũ | Có thể giữ những bản đã xóa ở primary | Xác minh lifecycle/versioning và xử lý sau restore theo policy |
| Processor OCR | Có thể có input/output/log riêng | Xác minh mục đích, bên nhận, deletion/retention và bằng chứng |

**Test dương:** xử lý tài liệu hoàn tất thì file temp input được dọn; job fail nhưng không còn consumer thì sweeper thu hồi sau khi đủ điều kiện; output `verification_status` đúng quyền và chỉ chứa thông tin cần thiết.

**Test âm:** người dùng tenant B đoán object ID của A; cleanup được cấp path `../`; job có lease còn hiệu lực bị đề nghị xóa; log lưu raw OCR text; RAG trả chunk từ source đã thu hồi quyền; bản debug thử nghiệm chứa giấy tờ thật không được duyệt.

**Test sự cố:** process bị kill trước `finally` và job dọn phải phát hiện; backup hoặc object version cũ đưa dữ liệu trở lại, hệ thống phải hạn chế quyền và áp lại quyết định xóa/trạng thái hiện hành trước phục vụ.

**Bằng chứng tối thiểu:** mỗi asset có `owner`, `purpose`, `classification`, `expires_at`, `deletion_trigger`, `cleanup_attempt`, `backend_result`, `verified_scope` và `downstream_state`. Không lưu raw tài liệu hoặc token trong audit; ghi rõ bản nào `DELETED`, bản nào còn `PENDING`.

### Câu hỏi tự kiểm tra

- Dữ liệu trong `/tmp` có luôn được hệ thống xóa khi ứng dụng crash không?
- Xóa object hiện hành trên bucket versioning có chắc xóa mọi version không?
- Một file có `mtime` cũ có chắc không còn consumer sử dụng không?
- `verification_status` có bắt buộc phải xóa đồng thời với OCR text không?
- Một event `DELETE_SUCCESS` tại primary có đủ chứng minh processor, log và backup đã xóa không?
- Mã hóa file tạm có thay thế việc hạn chế thời gian lưu không?

Cả sáu câu trả lời đều là **không**. Cần xác định ngữ nghĩa storage, nghiệp vụ, bản sao và mục đích/retention cho từng tài sản.

## Ghi nhớ

**Xóa dữ liệu tạm là thực thi nguyên tắc “chỉ lưu dữ liệu trong thời gian thật sự cần cho mục đích hợp lệ”.** Ưu tiên tránh tạo bản tạm; khi bắt buộc phải tạo, cần **owner, nhãn, tenant, phạm vi quyền, mốc hoàn tất/TTL, phương pháp xóa, cơ chế dọn sau crash, idempotency và bằng chứng**. Xóa tại một file hoặc object không mặc nhiên xử lý version, cache, queue, backup, log, processor hay dữ liệu dẫn xuất. Kiểm kê lineage, giới hạn điểm xuất, đối soát kết quả và quản trị retention riêng là điều kiện để giảm lưu trữ thực sự mà không xóa nhầm dữ liệu còn cần cho giao dịch, đối soát hoặc nghĩa vụ hợp lệ.
