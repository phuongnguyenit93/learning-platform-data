# Bằng chứng hoàn tất việc xóa

Trong chương **Xóa và hủy dữ liệu** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, một câu hỏi quan trọng là: **tổ chức dựa vào đâu để khẳng định một hoạt động xóa dữ liệu cá nhân đã được thực hiện đúng phạm vi?** Một lời báo “Delete successful”, một dòng log hoặc một email xác nhận chưa chắc cho biết dữ liệu đã được xử lý ở database, tệp, cache, backup, hệ thống phân tích và những bên nhận liên quan.

Giả sử học viên yêu cầu xóa một bộ hồ sơ theo quyền áp dụng. Ứng dụng đổi trạng thái tài khoản thành **deleted**, API trả thành công và giao diện không còn hiển thị dữ liệu. Tuy nhiên, tệp bài nộp có thể còn trong object storage, tiến độ còn trong search index, bản báo cáo vẫn ở data warehouse, dữ liệu nằm trong snapshot dự phòng theo lịch giữ riêng và đối tác in chứng chỉ chưa xác nhận xử lý bản đã nhận. Nói **“đã xóa hoàn toàn mọi dữ liệu ở mọi nơi”** trong trường hợp ấy là vượt quá những gì hệ thống đã chứng minh.

Ngược lại, một số bản ghi có thể cần được giữ có giới hạn do **nghĩa vụ pháp lý, hồ sơ chứng nhận, tranh chấp hoặc ngoại lệ hợp lệ**. Việc hoàn tất yêu cầu xóa khi đó có thể bao gồm **xóa phần phải xóa, hạn chế phần được giữ, xử lý bản sao, thông tin cho người yêu cầu theo luật và ghi rõ ngoại lệ**; không được ép hệ thống phá hủy mọi chứng cứ chỉ để tạo ra một trạng thái thành công duy nhất.

**Bằng chứng hoàn tất việc xóa** (*deletion completion evidence*) là tập dấu vết được quản trị, có nguồn gốc và khả năng đối chiếu, chứng minh **quyết định xóa có căn cứ, phạm vi được xác định, hành động đã thực thi, kết quả được kiểm tra, các ngoại lệ và bản sao được xử lý hoặc theo dõi đúng điều kiện**. Mục tiêu là **trung thực, đủ chi tiết để giải trình nhưng không biến kho chứng cứ thành bản sao mới của chính dữ liệu cần xóa**.

> **Nguyên tắc trung tâm:** “Đã yêu cầu”, “đã xếp hàng”, “đã chạy lệnh”, “dịch vụ báo thành công”, “đã đối soát tại từng nơi” và “đã đóng hồ sơ có căn cứ” là những trạng thái khác nhau. Một bằng chứng tốt phải nêu **điều đã xác minh, phương pháp, nguồn, thời điểm, phạm vi và điều chưa thể xác minh**.

Nội dung gắn với toàn bộ phạm vi dịch vụ **SECURITY_DATA_PROTECTION_PRIVACY**: xác định mục đích và giới hạn lưu giữ, giảm dữ liệu, minh bạch, quyền của chủ thể, **Privacy by Design**, chia sẻ và bên nhận, lưu giữ/xóa, bảo vệ dữ liệu tại các bản sao và đánh giá tác động.

**Lưu ý pháp lý:** Quyền xóa, ngoại lệ giữ dữ liệu, tiêu chuẩn chứng cứ, thời hạn phản hồi, lưu bằng chứng, nghĩa vụ với bên nhận và cơ chế hủy dữ liệu phụ thuộc **luật, vai trò, hợp đồng, lĩnh vực, dữ liệu và bối cảnh**. Bài mô tả mô hình quản trị và kỹ thuật tham khảo, không đặt ra một thời hạn hay hình thức chứng nhận bắt buộc chung.

## 1. Mục tiêu học tập

Sau khi học, người học có thể:

1. Phân biệt **yêu cầu xóa, quyết định về phạm vi, lệnh xóa, kết quả thực thi, kiểm chứng và đóng hồ sơ**.
2. Giải thích **logical delete, physical delete, secure disposal, cryptographic erasure, anonymization, de-indexing và revocation**.
3. Xác định bằng chứng cần có cho **database, object storage, search, cache, queue, warehouse, export, vendor, thiết bị và backup/restore**.
4. Thiết kế **deletion manifest, operation ID, policy version, coverage inventory, receipt và reconciliation record**.
5. Đánh giá **độ tin cậy của bằng chứng**, không tự suy từ HTTP 200, hàng bị ẩn, log API hay lời xác nhận của đối tác.
6. Xây quy trình **idempotent, retry, xử lý lỗi một phần, dữ liệu đến muộn, race conditions và tombstone/ledger**.
7. Xử lý **legal hold, nghĩa vụ giữ, hạn chế xử lý và trường hợp chỉ xóa một phần** theo quyết định hợp lệ.
8. Ghi nhận **bằng chứng tối thiểu**, không sao chép dữ liệu gốc, giấy tờ, payload hay token đang hoạt động vào audit.
9. Thiết kế **kiểm thử tự động và bằng chứng nghiệm thu** cho trạng thái xóa, khôi phục backup và bên nhận.
10. Giao tiếp chính xác với chủ thể và kiểm toán viên về **phạm vi hoàn tất và giới hạn**.

## 2. Xóa dữ liệu không phải một sự kiện đơn lẻ

Một hành trình xóa có thể bắt đầu từ:

- **Yêu cầu quyền chủ thể** đã được xác minh và đánh giá.
- **Hết thời hạn lưu giữ** của một loại dữ liệu.
- **Kết thúc mục đích** xử lý, hết hợp đồng hoặc kết thúc khóa.
- **Thu hồi sự lựa chọn** đối với hoạt động mà điều kiện xử lý liên quan thực sự chấm dứt.
- **Chấm dứt tích hợp nhà cung cấp** và yêu cầu hoàn trả/xóa.
- **Sự cố hoặc chia sẻ sai phạm vi** cần xử lý bản sao.
- **Xóa dữ liệu thừa** khi triển khai data minimization.
- **Hủy thiết bị/lưu trữ** theo chu kỳ tài sản.

Mỗi trigger có **người có thẩm quyền, scope, điều kiện và ngoại lệ** riêng. Không nên dùng một hàm deleteUser để xóa mọi dữ liệu ở mọi trường hợp mà không đánh giá.

### 2.1. Xóa theo retention khác yêu cầu quyền xóa

Retention job chạy theo **thời hạn đã được duyệt**. Yêu cầu của chủ thể có thể cần được xem xét **trước thời điểm hết hạn thường lệ**, nhưng cũng có thể gặp ngoại lệ hợp lệ. Hai quy trình nên dùng các adapter/bằng chứng thống nhất khi phù hợp, nhưng giữ **mã lý do và quyết định riêng**.

### 2.2. Thu hồi quyền không bằng hủy dữ liệu

Không còn nhìn thấy chứng chỉ trên UI có thể do **revoked access**. Dữ liệu vẫn có thể còn trong storage. Khi báo hoàn tất, phải nêu rõ xóa, ẩn/hạn chế hoặc chấm dứt truy cập là điều đã thực hiện.

### 2.3. Một hồ sơ có thể có nhiều mục đích

Email học viên dùng để đăng nhập, gửi bản tin và chứng minh một giao dịch có thể có lịch/điều kiện khác nhau. **Xóa bản marketing** không nhất thiết xóa tài khoản đang hoạt động; **giữ chứng từ hẹp** không tự cho phép giữ mọi log và nội dung học tập.

## 3. Những mức khẳng định phải tách biệt

| Mức trạng thái | Bằng chứng có thể hỗ trợ | Không được tự suy |
| --- | --- | --- |
| **RequestReceived** | Có yêu cầu/tín hiệu xóa. | Người yêu cầu đủ thẩm quyền hoặc có quyền xóa mọi trường. |
| **Validated** | Danh tính, phạm vi và điều kiện đã được xem xét theo quy trình. | Mọi bản dữ liệu đã được xử lý. |
| **DecisionApproved** | Có quyết định xóa hoặc giữ hẹp, cùng căn cứ. | Đã thực thi xóa. |
| **Planned** | Có deletion manifest và danh sách nơi phải xử lý. | Tất cả hệ thống đã nhận lệnh. |
| **Queued/RequestedDownstream** | Adapter, queue hoặc vendor đã nhận yêu cầu. | Dữ liệu đích đã bị xóa. |
| **ExecutionReported** | Job/API báo đã chạy xong. | Mọi bản, replica, file, index đã biến mất. |
| **VerifiedAtSource** | Có đối soát/kiểm tra phù hợp ở hệ thống nguồn. | Vendor, backup và bản ngoài phạm vi đã được xác minh. |
| **VerifiedAcrossInScopeSystems** | Các nơi trong phạm vi có kết quả đúng và ngoại lệ được ghi. | Tuyệt đối không còn bản sao ở nơi không kiểm soát. |
| **ExceptionDocumented** | Có bản được giữ theo điều kiện hoặc pending được nêu. | Toàn bộ yêu cầu đã bị từ chối hoặc mọi nghĩa vụ đã kết thúc. |
| **CaseClosedWithBasis** | Có quyết định đóng theo phạm vi, bằng chứng và ngoại lệ. | Không bao giờ còn rủi ro, tranh chấp hay bản khôi phục. |

Không nhất thiết dùng đúng tên trạng thái này; tổ chức có thể đặt khác. Nhưng **ngữ nghĩa từng trạng thái phải rõ và có nguồn chứng cứ hỗ trợ**.

## 4. Xóa logical, physical, archive và hủy vật lý

### 4.1. Logical delete / soft delete

Đặt một flag như deleted_at, thay trạng thái hoặc ẩn record khỏi truy vấn. Phù hợp cho một số workflow, nhưng **payload vẫn còn tại storage**, thường còn trong backup, log và truy vấn quản trị. Đây không tự là bằng chứng hủy vật lý.

### 4.2. Physical delete

Xóa record hoặc object khỏi hệ thống lưu trữ theo API/engine. Tuy nhiên, **MVCC, compaction, storage replicas, snapshots, backups và vùng lưu vật lý** có thể có vòng đời riêng. Không suy một lệnh SQL DELETE là đã hủy mọi byte trên thiết bị.

### 4.3. De-indexing

Loại document khỏi search index, autocomplete hoặc cache. Nó có thể là bước cần thiết để **ngăn xuất hiện thông tin**, nhưng **không thay xóa nguồn, bản xuất hoặc dữ liệu ở consumer**.

### 4.4. Archive và hạn chế xử lý

Chuyển dữ liệu sang kho ít truy cập hoặc giữ theo nghĩa vụ hẹp vẫn là **lưu dữ liệu**. Bằng chứng phải ghi **đã lưu hạn chế vì mục đích nào**, không gọi là đã xóa.

### 4.5. Anonymization

Chuyển thành dữ liệu không còn nhận diện được theo chuẩn và bối cảnh áp dụng có thể là hành động xử lý hợp lệ trong một số chính sách. Tuy nhiên, **bỏ tên hoặc hash email không mặc định là ẩn danh**; cần xem khả năng nhận diện lại và liên kết nguồn bổ trợ.

### 4.6. Cryptographic erasure

Nếu dữ liệu đã được mã hóa đúng cách và **khóa cần để giải mã bị hủy theo thiết kế có kiểm chứng**, việc mất khả năng giải mã có thể hỗ trợ một phương án hủy dữ liệu theo yêu cầu kỹ thuật thích hợp. Nhưng phải đánh giá **bản plaintext, bản sao khóa, key rotation/backups, shared keys, key escrow, khả năng tái tạo và các luồng khác**. Không khẳng định crypto-erasure hoàn tất chỉ vì xóa một key alias.

### 4.7. Hủy vật lý

Với ổ lưu, thiết bị, băng hoặc hồ sơ giấy, có thể dùng các kỹ thuật **xóa an toàn, hủy phương tiện hoặc biện pháp vệ sinh dữ liệu (media sanitization)** theo loại tài sản và chuẩn/quy trình phù hợp. Có thể cần chứng từ từ đơn vị hủy và đối soát tài sản, nhưng **một biên bản không tự chứng minh mọi bản sao cloud đã hết**.

## 5. Bằng chứng cần chứng minh điều gì?

Một hồ sơ có khả năng giải trình nên trả lời:

1. **Vì sao xóa:** yêu cầu quyền, hết retention, hết mục đích, sự cố hay quyết định khác?
2. **Ai quyết định:** tổ chức/role/actor có thẩm quyền nào?
3. **Chủ thể và dữ liệu nào:** reference, dataset, mục đích, loại trường và phạm vi?
4. **Điều kiện nào:** quyền, chính sách, nghĩa vụ giữ hoặc ngoại lệ?
5. **Từ hệ thống nào:** source, replicas, caches, BI, vendor, backup?
6. **Hành động gì:** revoke, logical delete, purge, anonymize, key destruction, destroy device?
7. **Lúc nào:** requested, planned, executed, verified, exception review?
8. **Kết quả nào:** bao nhiêu mục/đối tượng, phạm vi thành công, lỗi và pending?
9. **Ai/bộ phận nào xác nhận:** nguồn kỹ thuật, recipient attestation, kiểm toán độc lập?
10. **Bằng chứng đến từ đâu:** event ID, manifest, snapshot cấu hình, log và receipt?
11. **Phần nào vẫn giữ:** phạm vi, mục đích, thẩm quyền, hạn/review?
12. **Bản sao hoặc đường chuyển nào chưa thể xác minh?**
13. **Khi nào hồ sơ được phép đóng và bởi ai?**
14. **Cách kiểm tra lại và phục hồi bằng chứng tối thiểu** mà không tái tạo dữ liệu đã xóa?

### 5.1. Không nhầm “dữ liệu của A” với toàn bộ dữ liệu trong một bản ghi

Một file bài tập của A có thể chứa dữ liệu của B; một chứng chỉ có thể gắn với giao dịch hoặc nghĩa vụ chứng nhận. Quyết định xóa phải **xem phạm vi và quyền của người liên quan**, không tự xóa mọi dữ liệu có một ID.

### 5.2. Không suy phạm vi hoàn tất từ mã trạng thái

“Database DELETE 1 row” có thể đúng cho một bản nguồn, nhưng chưa nói **file, event, index, vendor, backup**. Bằng chứng nên trình bày **danh sách nơi bắt buộc và kết quả từng nơi**.

## 6. Phân biệt bằng chứng theo nguồn

| Nguồn | Hỗ trợ kết luận | Giới hạn |
| --- | --- | --- |
| **Quyết định xóa/retention policy** | Tại sao và phạm vi nào được phê duyệt. | Chưa chứng minh đã chạy. |
| **Job execution log** | Hệ thống báo chạy một tác vụ. | Có thể fail một phần hoặc ghi sai. |
| **Database result/verification query** | Bản ghi không còn hiện ở phạm vi truy vấn được kiểm tra. | Không chứng minh physical media, snapshot hay vendor. |
| **Object storage delete/version audit** | Đã xử lý object/version theo API và policy. | Delete marker chưa chắc xóa mọi version. |
| **Cache/index purge result** | Cache/index được xử lý theo API/đối soát. | Không tự bao phủ replica khác hoặc bản tải xuống. |
| **Queue/consumer ACK** | Consumer đã nhận/ báo xử lý lệnh. | ACK có thể chỉ xác nhận queue chứ chưa hoàn tất. |
| **Vendor deletion attestation** | Bên nhận xác nhận theo nội dung đã ký/nêu. | Cần xem phạm vi, nguồn, độc lập và ngoại lệ. |
| **Media destruction certificate** | Đơn vị xử lý báo hủy các tài sản được liệt kê. | Không chứng minh dữ liệu ở cloud hoặc thiết bị khác. |
| **Cryptographic key destruction event** | Một key operation đã xảy ra. | Phải xác minh key scope, replicas và plaintext. |
| **Restore test** | Bản phục hồi đã áp dụng lại xóa/hạn chế trong điều kiện test. | Không bao phủ mọi snapshot/tình huống hiếm. |
| **Independent audit/reconciliation** | Đối chiếu nhiều nguồn theo phạm vi được kiểm toán. | Cần nêu phương pháp và giới hạn. |

### 6.1. Chứng cứ mạnh hơn bằng đối chiếu

Với hoạt động rủi ro cao, chỉ log của bên xóa có thể chưa đủ. Kết hợp **request/decision → deletion manifest → adapter result → verification → reconciliation/recipient acknowledgment** giúp giảm rủi ro kết luận sai.

### 6.2. Bằng chứng bất biến vẫn có thể sai nội dung

Một log được khóa chống sửa có thể ghi sai do bug producer. **Tamper resistance** giúp bảo vệ lịch sử, không tự chứng minh dữ liệu đã biến mất. Cần kiểm tra logic và nguồn thực tế.

## 7. Đơn vị tính: người, bản ghi, trường và bản sao

Một yêu cầu xóa hồ sơ người A có thể tương ứng:

- Một **chủ thể dữ liệu**.
- Nhiều tài khoản/alias hoặc mã học viên lịch sử.
- Hàng trăm record ở các lớp và khóa.
- Nhiều trường có mục đích khác nhau.
- Một số tệp đính kèm lớn.
- Nhiều sự kiện ở search/queue/log.
- Bản xuất từng giao cho vendor.
- Bản backup định kỳ theo snapshot.

Không được đồng nhất **đã xử lý 120 dòng** với **đã xử lý toàn bộ dữ liệu của một người** nếu chưa xác định mapping. Tương tự, một lệnh xóa folder không tự chứng minh tất cả **object version** bên trong đã được xử lý.

### 7.1. Đặt count đúng nghĩa

Phân biệt **requested records, eligible records, matched records, deleted records, skipped-by-hold records, pending records, failed records và distinct subjects**. Dữ liệu có thể bị xóa trước đó, nên kết quả matched=0 **cần diễn giải theo trạng thái và nguồn**, không tự là lỗi hoặc thành công tuyệt đối.

### 7.2. Đối chiếu trước và sau

Dùng **mốc query có cùng scope, quyền và consistency model** để tránh so những dữ liệu không tương đương. Với database eventually consistent, có thể cần **poll/verify khi replica/index đồng bộ**.

### 7.3. Không lưu lại cả danh sách PII để đối chiếu

Một danh sách email/họ tên đầy đủ trong audit có thể tạo lại dữ liệu cần xóa. Ưu tiên **tham chiếu có phạm vi, manifest bảo vệ, số lượng, digest phù hợp và các phép kiểm tra không cần raw payload**.

## 8. Bản đồ dữ liệu và sự phụ thuộc của việc xóa

Trước khi tuyên bố hoàn tất, cần có **data lineage/asset inventory** đủ bao phủ các nơi có dữ liệu liên quan.

| Nơi dữ liệu có thể ở | Câu hỏi phải đặt |
| --- | --- |
| Primary database | Bản ghi/field nào có thể xử lý, có hold hay không? |
| Read replica | Đồng bộ lệnh xóa đã áp dụng đến mức nào? |
| Object storage | Object, version, multipart/temp copy, metadata? |
| Search index | Kết quả tìm kiếm và tài liệu index còn không? |
| Cache/CDN | TTL, invalidation, cache key, edge/bản offline? |
| Event bus/queue/DLQ | Payload, retry, replay và consumer retention? |
| Data warehouse/BI | Raw, transformed, views, notebook, export? |
| Log/APM/SIEM | Có raw PII, bản sao/điều kiện lưu riêng không? |
| AI/ML | Prompt, embedding, feature, evaluation set, model artifact? |
| Vendor/processor | Bên nhận nào đã có dữ liệu, có xác nhận xử lý không? |
| Client/offline | Bản tải của người dùng, thiết bị quản lý/không quản lý? |
| Backup/archive/DR | Snapshot, key, restore workflow, lịch hết hạn? |
| Hồ sơ giấy/thiết bị | Asset ID, đơn vị hủy, custody, kết quả? |

### 8.1. “Không có trong inventory” khác “không tồn tại”

Một hệ thống mới, shadow IT, notebook tự tạo hoặc vendor không được liệt kê vẫn có thể giữ dữ liệu. Khi coverage chưa đầy đủ, báo **phần chưa xác minh**, không biến thành “verified = true”.

### 8.2. Chia sẻ dữ liệu và deletion evidence liên quan chặt chẽ

Sharing register giúp tìm **bên nhận, lô đã giao, phạm vi dữ liệu và hợp đồng**. Nhưng approval chia sẻ không tự chứng minh bên nhận đã thực sự nhận; khi tạo deletion request, cần dựa vào **evidence luồng thực** và nghĩa vụ áp dụng.

### 8.3. Data minimization làm giảm công việc xóa

Nếu không gửi raw bài làm sang hệ phân tích, tổ chức ít bản sao phải xử lý hơn. **Giảm thu và giảm chia sẻ từ đầu** chính là kiểm soát hiệu quả nhất đối với rủi ro xóa không hết.

## 9. Vòng đời của một deletion case

Một workflow có thể gồm:

1. **Received:** yêu cầu hoặc trigger retention được ghi nhận.
2. **Verified/Qualified:** định danh, thẩm quyền và điều kiện được kiểm tra.
3. **DecisionRecorded:** quyết định xóa, hạn chế/giữ ngoại lệ, phạm vi và căn cứ.
4. **ScopeDiscovered:** các dataset, bản sao, bên nhận và data lineage được xác định.
5. **ManifestPrepared:** lệnh theo phạm vi và hệ thống được lập.
6. **ExecutionQueued:** mỗi adapter nhận công việc/operation ID.
7. **ExecutionReported:** adapter báo kết quả chính xác.
8. **VerificationPending:** chờ consistency, đối soát hoặc bên nhận.
9. **PartiallyVerified:** một số nơi đã xác minh, một số pending/exception.
10. **ExceptionReviewed:** giữ hợp lệ hoặc phần không kiểm soát được ghi lý do.
11. **EvidenceReconciled:** kết quả các nơi được tổng hợp theo mức chắc chắn.
12. **ClosedWithBasis:** owner có thẩm quyền đóng theo điều kiện và phạm vi.

### 9.1. Trạng thái terminal không nên mơ hồ

Dùng **CompletedWithinScope**, **CompletedWithDocumentedExceptions**, **PartiallyCompletedNeedsAction** hoặc trạng thái tương đương thay một cờ deleted=true cho toàn bộ tình huống.

### 9.2. Không đóng chỉ vì hết thời gian retry

Một downstream không phản hồi trong SLA có thể là **pending/escalated**. Thời gian chờ trôi qua không chứng minh dữ liệu đã bị xóa.

### 9.3. Có thể không được xóa ngay vì phải giữ hợp lệ

Một case có thể hoàn tất xét quyền bằng quyết định **không xóa phần thuộc nghĩa vụ, hạn chế sử dụng và thông báo phù hợp**, nhưng cần phân biệt đây là **decision completion**, không phải “deleted all”.

## 10. Deletion manifest là gì?

**Deletion manifest** mô tả **đối tượng phải xử lý và cách xử lý**, theo policy/decision, hệ thống, dữ liệu, mục đích và phạm vi. Nó có thể là tập metadata hoặc bản kê có bảo vệ; không cần chứa toàn bộ giá trị cá nhân.

### 10.1. Những trường nên cân nhắc

- **case_id**: yêu cầu/tình huống phát sinh.
- **operation_id**: lần thực thi có tính idempotent.
- **manifest_id/version**: danh sách target được xác định.
- **reason/type**: DSAR, retention, vendor exit, minimization, incident.
- **decision_ref**: quyết định có thẩm quyền.
- **policy_id/version**: retention/privacy rule và hành động.
- **scope**: data category, purpose, subject reference, dataset/time range.
- **targets**: service, store, index, queue, object/field sets.
- **hold exclusions**: phạm vi được bảo toàn hợp lệ.
- **expected action**: purge, restrict, anonymize, revoke, crypto-erasure.
- **recipient requirements**: vendor liên quan và cách yêu cầu xử lý.
- **verification method**: query, digest, status check, attestation, restore test.
- **expiry/review**: lịch xử lý/đối soát.
- **owner**: người vận hành và người quyết định đóng.

### 10.2. Manifest phải có phiên bản

Trong khi xử lý, có thể phát hiện một data warehouse hoặc vendor mới. Cần **thêm target/correction với audit**, không xóa lịch sử manifest cũ để tạo ảo giác rằng mọi nơi đã được biết từ đầu.

### 10.3. Không dùng tên file hoặc ID công khai làm bằng chứng đủ

Một filename có chứa họ tên, email hoặc token tải còn hiệu lực không nên được nhân bản vào audit. Dùng **reference an toàn có phạm vi và khả năng kiểm soát quyền**.

## 11. Ví dụ schema YAML của deletion case

Dữ liệu bên dưới hoàn toàn giả lập. Các trạng thái thể hiện **mức hoàn tất khác nhau**, không phải tuyên bố một hành động thật.

~~~yaml
deletion_case:
  case_id: DEL-DEMO-2026-007
  case_type: approved_subject_request
  status: partial_verification_pending
  data_subject:
    reference: scoped_subject_token_07
    identity_verification_ref: authorized_review_demo
  decision:
    decision_id: DECISION-DEMO-007
    approved_scope: learner_optional_activity_history
    policy_id: privacy_disposal_policy_v1
    legal_hold_review: completed
    exclusions:
      - category: certificate_record
        handling: retain_restricted_as_approved
        decision_ref: CERT-REVIEW-DEMO
  manifest:
    id: MANIFEST-DEL-DEMO-007
    version: 2
    field_set_ref: optional_activity_fields_v1
    target_count: 4
  operations:
    - target: primary_activity_db
      action: physical_delete
      operation_id: OP-DB-DEMO-007
      state: execution_reported
      verification: verified_absent_in_approved_scope
    - target: search_index
      action: deindex
      operation_id: OP-SEARCH-DEMO-007
      state: execution_reported
      verification: verified_absent_in_approved_scope
    - target: analytics_warehouse
      action: delete_scoped_rows
      operation_id: OP-WH-DEMO-007
      state: retry_pending
      verification: not_yet_verified
    - target: backup_lifecycle
      action: expire_under_approved_backup_schedule
      operation_id: OP-BACKUP-DEMO-007
      state: governed_by_backup_policy
      verification: restore_replay_test_required
  evidence:
    recorded_at_utc: "2026-11-30T03:00:00Z"
    evidence_refs:
      - EV-DB-DEMO-007
      - EV-SEARCH-DEMO-007
    raw_personal_data_logged: false
    reconciliation_status: pending_warehouse
  closure:
    eligible: false
    reason: downstream_verification_incomplete
~~~

**Cách đọc:** Database và index có dấu vết đã được xác minh trong phạm vi, warehouse vẫn chờ retry, backup tuân thủ lịch/biện pháp riêng, chứng chỉ được giữ hạn chế theo quyết định giả định. Vì vậy **không được ghi mọi dữ liệu đã xóa**. Kết quả có thể thay đổi sau đối soát và quyết định có thẩm quyền.

## 12. Bằng chứng ở database và các bản sao

### 12.1. Chạy lệnh khác xác nhận kết quả

Một SQL DELETE thành công có thể cho biết lệnh đã tác động lên số row theo engine và transaction. Nhưng cần xét **transaction commit, read replicas, materialized views, CDC, triggers, archive, WAL/snapshot và backup** theo kiến trúc.

### 12.2. Kiểm tra bằng truy vấn có phạm vi

Truy vấn kiểm chứng cần dùng **định danh/scoping đã phê duyệt**, cùng điều kiện tenant, mục đích và quyền. Không dùng một user ID có thể trùng giữa tenants rồi kết luận mọi dữ liệu người đó đã biến mất.

### 12.3. Eventual consistency

Một replica có thể trễ. Trạng thái của primary và replica khác nhau tại một thời điểm không tự cho phép tuyên bố xóa trên replica. Cần kiểm chứng **sau ngưỡng consistency có căn cứ**, theo dõi backlog và lỗi.

### 12.4. Foreign key/cascade

Cascade delete có thể xóa bản ghi phụ nhưng cũng có nguy cơ **xóa dữ liệu người khác hoặc xóa chứng cứ cần giữ**. Test positive và negative scope; đừng chỉ dựa vào số row affected.

### 12.5. Bản tồn tại trong historical table

Temporal table, change history hoặc audit table có thể giữ giá trị cũ. Cần chính sách riêng cho **dữ liệu lịch sử và bằng chứng**, thay vì coi việc xóa bảng hiện tại là xóa mọi dấu vết.

## 13. Bằng chứng ở object storage và file

Một tệp bài nộp có thể tồn tại dưới dạng **object hiện hành, object version, thumbnail, preview, converted format, multipart upload, bản export và file ở bên nhận**.

### 13.1. Delete marker không phải luôn hủy version

Một hệ thống object versioning có thể tạo delete marker khiến đường truy cập hiện hành trả not found nhưng **các version trước vẫn tồn tại**. Bằng chứng cần xét **cấu hình versioning, retention/lock, lifecycle và phạm vi các version**.

### 13.2. Multipart và tệp tạm

File được xử lý có thể tạo **upload part, thumbnail, transcoded copy, OCR/search text, preview cache**. Manifest phải bao phủ các bản có liên quan; không chỉ xóa key ban đầu.

### 13.3. Hash của file có vai trò giới hạn

Hash có thể giúp đối chiếu **đúng object hoặc version nào được xử lý** nếu có nguồn tin cậy, nhưng không tự chứng minh file đã bị xóa tại mọi nơi. Không lưu **hash trực tiếp của định danh thấp entropy** ở nơi có thể bị dò/đối chiếu tự do.

### 13.4. File trên máy người dùng

Một bản đã tải về thiết bị không quản lý có thể nằm ngoài khả năng cưỡng chế xóa trực tiếp của tổ chức. Cần **diễn đạt giới hạn thực tế, trách nhiệm bên nhận và biện pháp phù hợp**; không báo đã kiểm soát mọi thiết bị.

## 14. Cache, CDN và search index

### 14.1. Ẩn khỏi UI chưa đủ

Một tài khoản không hiện trong danh sách nhưng **API, search, cache, autocomplete hoặc CDN** vẫn có thể phục vụ dữ liệu cũ. Bằng chứng tốt phải kiểm tra **điểm thực sự trả dữ liệu**, không chỉ trang giao diện.

### 14.2. Cache key và user isolation

Cache được chia sẻ giữa nhiều user/tenant có thể lộ dữ liệu dù record nguồn đã xóa. Test phải xét **key theo user/tenant, TTL, invalidation và logout/login** trên thiết bị chung.

### 14.3. CDN edge và purge

Một lệnh purge được CDN chấp nhận có thể xử lý theo cơ chế eventual propagation. Cần tách **purge requested, provider accepted, observed invalidation và expiry** với các giới hạn tương ứng.

### 14.4. Search có thể lưu dữ liệu khác nguồn

Search index có thể lưu **snippet, embedding, suggest/autocomplete và bản sao field**. Xóa document chính không tự chắc mọi dạng dẫn xuất đã hết.

### 14.5. Khi chỉ hạn chế xử lý

Nếu một số thông tin phải giữ cho mục đích khác, có thể cần **loại khỏi search/analytics hoặc hạ quyền** dù không xóa record nguồn. Bằng chứng phải mô tả **restriction/deindex**, không tự gọi physical deletion.

## 15. Queue, stream, dead-letter và dữ liệu đến muộn

Một hệ thống phân tán có thể đã xóa dữ liệu nguồn nhưng sau đó **event cũ được replay**, khiến warehouse hoặc search index tạo lại bản ghi.

### 15.1. Đường tái sinh dữ liệu

- Consumer chậm mới xử lý event cũ.
- Queue retry một message từ trước khi xóa.
- Dead-letter queue được replay trong đợt sửa lỗi.
- CDC/ETL chạy backfill từ snapshot cũ.
- Job import hàng loạt đưa dữ liệu cũ trở lại.
- Kết quả AI inference hoặc cache được đồng bộ muộn.
- Vendor gửi file đối soát cũ và consumer tự nhập lại.

### 15.2. Tombstone và deletion ledger

Có thể dùng **tombstone hoặc ledger có giới hạn** để ngăn dữ liệu bị tái nhập khi event đến muộn. Cần đánh giá **mục đích, dữ liệu tối thiểu, retention, quyền và phiên bản** của chính marker đó, tránh tạo danh sách nhận diện lưu vô hạn.

### 15.3. Thứ tự sự kiện

Nếu event update và delete đến lệch thứ tự, dùng **version/sequence, thời điểm đáng tin, event ID và policy** để quyết định. Không chỉ dựa vào mốc log collector nhận event.

### 15.4. Bằng chứng consumer không chỉ là ACK

Broker accepted hoặc consumer ACK có thể chưa chứng minh index/warehouse đã thay đổi đúng. Cần **đối soát trạng thái downstream** với phạm vi đã yêu cầu.

### 15.5. Retry có thể xóa nhầm dữ liệu mới

Một operation cũ chạy lại sau khi người dùng tạo một account mới không được xóa **record mới không thuộc phạm vi quyết định**. Thiết kế idempotency phải bao gồm **resource generation, tenant, scope/version và mốc dữ liệu**, không chỉ một ID chung.


## 16. Backup, snapshot và khôi phục sau xóa

Backup là một trong những trường hợp cần **diễn đạt bằng chứng thật chính xác**. Nhiều giải pháp backup tạo bản sao không chỉnh từng record được hoặc có retention/immutability theo thiết kế. Điều này không tự miễn các nghĩa vụ về dữ liệu cá nhân, nhưng quy trình xử lý có thể khác **database hoạt động**.

### 16.1. Phân biệt những phạm vi

| Thành phần | Bằng chứng có thể xác minh | Điều không được khẳng định |
| --- | --- | --- |
| Production primary | Bản ghi/field được xử lý tại nguồn hiện hành. | Mọi snapshot đã được xóa. |
| Read replica | Trạng thái đã đồng bộ và có kết quả kiểm tra. | Backup lịch sử cũng tương ứng. |
| Snapshot định kỳ | Snapshot ID, lịch giữ, quyền và ngày dự kiến hết hạn. | Xóa một record ngay bên trong mọi snapshot. |
| Object archive/DR | Bản sao, vị trí, lifecycle, người có quyền restore. | Không thể còn plaintext ở đâu khác. |
| Encrypted backup | Dữ liệu được mã hóa với key có quản trị. | Tự hoàn thành crypto-erasure vì đã đổi key hiện hành. |
| Restore workflow | Reapply deletion/hold state trước khi phục vụ. | Mọi lần restore tương lai đều đúng nếu chưa kiểm soát. |

### 16.2. “Xóa ở primary, giữ snapshot theo lịch” cần diễn đạt đủ

Nếu có điều kiện cho backup còn tồn tại tạm thời theo lịch/biện pháp hợp lệ, hồ sơ nên ghi:

- Những backup/snapshot nào đang trong phạm vi.
- Loại dữ liệu có thể tồn tại trong chúng.
- Vì sao còn lưu, theo quyết định nào.
- Quyền ai được restore hoặc đọc.
- Chu kỳ hết hạn và cơ chế xử lý backup.
- Cách ngăn dữ liệu đã xóa **được tái phục vụ hoặc gửi cho consumer** sau restore.
- Bằng chứng test, kết quả và trường hợp chưa thể bảo đảm.
- Owner và lịch rà soát.

Không được rút gọn thành **“đã xóa hoàn toàn khỏi backup”** khi chưa có chứng cứ phù hợp.

### 16.3. Restore gate

Khi khôi phục bản snapshot chứa dữ liệu cũ:

1. Xác định snapshot/version và phạm vi có thể chứa dữ liệu đã xóa.
2. Khôi phục trong môi trường được kiểm soát, chưa cho consumer dùng dữ liệu.
3. Đọc **deletion ledger/restriction state** hiện hành theo cơ chế tin cậy.
4. Reapply các lệnh xóa/hạn chế liên quan hoặc dùng cách tương đương đã duyệt.
5. Kiểm tra trạng thái, quyền, chỉ mục và các downstream.
6. Chỉ mở phục vụ khi các kiểm tra bắt buộc đã đạt hoặc có quyết định ngoại lệ.

### 16.4. Disaster recovery có thể mở thêm vùng dữ liệu

Backup/replica ở region khác có thể liên quan **chuyển dữ liệu xuyên biên giới, vendor và bên xử lý phụ**. Bằng chứng xóa phải gắn đúng bản copy và phạm vi, không chỉ một label storage bucket.

### 16.5. Test restore bằng dữ liệu giả

Tạo subject giả với một số record bị xóa, vài record có hold hợp lệ, sau đó chạy restore có kiểm soát để xác minh **người dùng không thấy lại dữ liệu đã xử lý**. Không dùng hồ sơ thật khi có thể dùng dữ liệu tổng hợp giả.

## 17. Nhà cung cấp, processor và chia sẻ tiếp

Một bên nhận có thể có **file, event, logs, cache, backup và subprocessor**. Sau khi nguồn xóa, tổ chức cần xác định **nghĩa vụ liên quan tới dữ liệu đã chia sẻ** theo pháp luật/hợp đồng/quan hệ thực tế.

### 17.1. Các bước khi yêu cầu bên nhận xử lý

1. Xác định **recipient và phiên bản hợp đồng**.
2. Tra sharing register để biết loại dữ liệu/lô có liên quan.
3. Xác định **phạm vi xóa/hạn chế/hoàn trả** được yêu cầu.
4. Gửi yêu cầu qua kênh xác thực, có request ID, thời hạn/điều kiện theo thỏa thuận.
5. Ghi xác nhận đã **nhận yêu cầu** riêng với kết quả **đã thực thi**.
6. Nhận attestation/receipt có phạm vi, nguồn, thời gian và ngoại lệ.
7. Đối soát nếu kết quả thiếu, sai dữ liệu, thiếu subprocessor hoặc phát sinh bản sao.
8. Ghi lại phần đã xác minh và phần ngoài khả năng xác minh, báo owner khi cần.

### 17.2. Phê duyệt chia sẻ không chứng minh bên nhận đã có dữ liệu

Một vendor được cấp quyền nhưng chưa từng nhận lô có thể khác vendor đã tải file. Cần dựa vào **sự kiện giao, truy cập, biên nhận và bằng chứng khác có sẵn**, không chỉ danh mục hợp đồng.

### 17.3. Không dùng một kết quả “deleted” cho mọi vendor

Một vendor có thể xác nhận **đã xóa bản hoạt động nhưng bản backup theo lịch chưa hết**; một vendor khác chỉ xác nhận **đã xếp yêu cầu**. Phải ghi **từng mức bằng chứng và điều chưa xác minh**.

### 17.4. Bên nhận độc lập

Tùy vai trò pháp lý, tổ chức có thể có mức quyền/yêu cầu khác nhau đối với các bên nhận độc lập. Không tự khẳng định luôn có thể ra lệnh xóa bản của họ; cần xem **căn cứ, thỏa thuận, nghĩa vụ thông báo và quyền chủ thể**.

### 17.5. Khi nhà cung cấp không hợp tác

Ghi **quá hạn, số lần liên hệ, scope, trách nhiệm, rủi ro và phương án escalation**. Không tự ghi completed sau khi hết số lần retry.

## 18. Certificate of destruction và deletion attestation

Các thuật ngữ **certificate of destruction**, **certificate of data deletion**, **attestation**, **completion report** hoặc **sanitization record** có thể xuất hiện ở nhà cung cấp/tài sản khác nhau. Không phải tên gọi nào cũng có cùng giá trị hay phạm vi pháp lý.

### 18.1. Một xác nhận nên làm rõ

- Tổ chức phát hành và người/cơ chế xác nhận.
- Mã hợp đồng/yêu cầu và thời điểm.
- Loại dữ liệu, dataset, file/batch hay asset ID.
- Hệ thống, vùng, phương tiện và người nhận thuộc phạm vi.
- Hành động: physical wipe, purge, crypto-erase, archive expiry, shred.
- Tiêu chuẩn/quy trình được áp dụng nếu có.
- Kết quả đã thực hiện và cách kiểm tra.
- Những phần **không bao phủ**, đặc biệt backup/bản sao/thiết bị khác.
- Ngoại lệ giữ hợp lệ hoặc phần chưa xong.
- Nguồn, version và bằng chứng đối chiếu nếu có.

### 18.2. Chứng nhận hủy một ổ không chứng minh hủy mọi dữ liệu

Một giấy hủy ổ cứng có thể giúp đối soát **một asset**, nhưng không có nghĩa bản dữ liệu đã từng đồng bộ sang cloud, backup, laptop khác hoặc nhà cung cấp đã được xóa.

### 18.3. Đơn vị phát hành và tính độc lập

Xác nhận do chính bên vận hành tự gửi có thể phù hợp cho một số mục đích; với rủi ro cao cần xem **đối chiếu kỹ thuật, audit, chain of custody hoặc xác nhận độc lập**. Không mặc định chữ ký là bằng chứng kiểm toán toàn bộ.

### 18.4. Không tự đặt yêu cầu chứng chỉ cho mọi record

Việc phải có chứng nhận hủy dạng nào, theo chuẩn nào, phụ thuộc **loại hệ thống, hợp đồng, luật, chính sách và mức rủi ro**. Một clickstream event bình thường không nhất thiết cần một giấy chứng nhận riêng mỗi lần purge.

## 19. Hủy thiết bị và hồ sơ giấy

Bài tập trung dữ liệu số nhưng bằng chứng hoàn tất xóa cũng có thể áp với **ổ cứng, laptop, thiết bị di động, băng backup và hồ sơ giấy**.

### 19.1. Chain of custody

Với tài sản được giao đơn vị hủy, cần theo dõi **asset ID, serial/nhóm tài sản, tình trạng, người bàn giao/nhận, niêm phong, nơi xử lý, thời gian và kết quả** theo mức rủi ro. Không cần ghi tên mọi cá nhân từng có dữ liệu trên ổ vào chứng từ nếu có thể dùng asset reference.

### 19.2. Chọn phương pháp phù hợp media

Công nghệ lưu trữ khác nhau về khả năng overwrite, secure erase, crypto erase hoặc hủy vật lý. Cần dựa trên **phương tiện, nguy cơ và quy trình/tiêu chuẩn được tổ chức chấp nhận**, không dùng một câu lệnh chung cho SSD, HDD, băng và giấy.

### 19.3. Kiểm tra tài sản trùng hoặc thất lạc

Một hồ sơ hủy phải đối chiếu **danh sách được yêu cầu, tài sản đã nhận, tài sản đã xử lý và ngoại lệ**. Nếu thiếu một ổ, không thể đóng “100% asset destroyed” chỉ từ tổng số trong hóa đơn.

### 19.4. Dữ liệu nằm ngoài phương tiện

Hủy laptop không tự xử lý bản sao ở cloud sync, email, hệ thống hỗ trợ hoặc thiết bị khác. Phải xem **data flow và quyền truy cập** song song với asset disposal.

### 19.5. Giới hạn truy cập chứng từ

Chứng từ hủy có thể chứa thông tin nhân viên, hợp đồng, địa chỉ và mã tài sản. Nó cũng cần **purpose, quyền và retention**, tránh công khai quá mức.

## 20. Ngoại lệ giữ, legal hold và xóa một phần

Một bằng chứng hoàn tất đúng có thể nói: **“đã xóa các trường trong phạm vi được phép; dữ liệu Y được giữ hạn chế vì nghĩa vụ Z; bản sao W chờ kiểm tra”**. Đây là cách diễn đạt chính xác hơn trạng thái all-or-nothing không có căn cứ.

### 20.1. Những thành phần của một hold hợp lệ

- Hold ID và sự kiện/căn cứ.
- Người có thẩm quyền phê duyệt.
- Phạm vi **chủ thể, thời kỳ, trường, dữ liệu và hệ thống**.
- Mục đích chỉ cho giữ và giới hạn sử dụng.
- Ngày bắt đầu, owner và lịch review.
- Điều kiện giải phóng và cách tái tính retention.
- Bằng chứng đã kiểm tra hold khi chuẩn bị xóa.
- Cách xử lý quyền và thông tin cho chủ thể theo luật.

### 20.2. Hold không mở rộng vô hạn

Một khiếu nại về chứng chỉ của học viên A không tự cho phép giữ **toàn bộ clickstream của lớp A**, mọi log công ty hoặc dữ liệu học viên B. Chọn **scope tối thiểu**, không dùng cờ hold=true chung cho toàn platform nếu không có căn cứ.

### 20.3. Giữ không đồng nghĩa được sử dụng cho mọi mục đích

Một bản ghi phải giữ để giải trình có thể cần **hạn chế truy cập và cấm sử dụng cho quảng cáo, phân tích hoặc AI**. Bằng chứng nên ghi restriction state, không chỉ retention date.

### 20.4. Giải phóng hold

Khi hold kết thúc, phải **tái đánh giá theo trigger gốc và chính sách hiện hành được duyệt**; không tự bắt đầu lại toàn bộ thời hạn vì dữ liệu đã nằm trong hold.

### 20.5. Hoàn tất yêu cầu khác hoàn tất mọi lệnh xóa

Một yêu cầu quyền có thể được giải quyết bằng quyết định **xóa phần có căn cứ và giải thích phần không xóa**, theo điều kiện luật. Đây là **case resolution**, không nên được báo là “all copies permanently deleted”.

## 21. Bằng chứng xóa cho dữ liệu AI và suy diễn

Một ứng dụng AI có thể sinh **prompt, transcript, embeddings, vector index, feature store, cache, evaluation dataset, trace và mô hình** liên quan tới người dùng.

### 21.1. Không chỉ xóa cuộc hội thoại khỏi UI

Nếu chat đã được đẩy sang model provider, APM hoặc vector database, phải xem **bản copy nào nằm trong phạm vi và bên nhận có nghĩa vụ gì**. Xóa record chat ở frontend không chứng minh các bản khác đã được xử lý.

### 21.2. Embedding không tự là dữ liệu ẩn danh

Vector có thể được liên kết với tài liệu/cá nhân, suy luận hoặc đối sánh lại. Cần classification, index lineage và action theo scope được duyệt.

### 21.3. Model training đặt ra giới hạn thực tế

Xóa record khỏi training set không có nghĩa ảnh hưởng của nó đã biến mất khỏi mọi model checkpoint. Cần xác định **loại model, khả năng unlearning/retraining, nghĩa vụ theo luật/hợp đồng và phương án được đánh giá**. Không đưa ra cam kết tuyệt đối về xóa khỏi mô hình nếu thiếu bằng chứng.

### 21.4. Kết quả suy diễn cũng thuộc phạm vi khi liên quan

Một profile dự báo kết quả học có thể là dữ liệu cá nhân theo bối cảnh. Nếu phải xử lý, cần tìm **bảng feature, prediction output, dashboard, các hệ nhận và logs** chứ không chỉ dữ liệu đầu vào.

### 21.5. Đối tác AI

Vendor có thể có các điều khoản riêng về **prompt retention, safety logs, model improvements, regions, subprocessors và deletion API**. Bằng chứng xóa cần gắn **sản phẩm/endpoint/phiên bản và điều khoản** thực tế.

## 22. Cryptographic erasure: điều kiện và kiểm chứng

**Crypto-erasure** đáng cân nhắc trong môi trường có nhiều bản dữ liệu mã hóa, nhưng chỉ là một phương án nếu **threat model và quản trị khóa** cho phép.

### 22.1. Điều kiện kỹ thuật cần đánh giá

1. Dữ liệu trong phạm vi được **mã hóa trước khi lưu** bằng cơ chế phù hợp.
2. Khóa hoặc key material liên quan **thực sự cần thiết** để giải mã những bản còn tồn tại.
3. Không có **plaintext copy** tại cache, log, export, ứng dụng hoặc vendor ngoài phạm vi.
4. Không có **key backups, escrow, replicas hoặc derived keys** có thể khôi phục khả năng giải mã trái dự kiến.
5. Khóa không được chia sẻ với các dữ liệu còn phải giữ hợp lệ, hoặc có kiến trúc tách khóa phù hợp.
6. Có bằng chứng hủy key material và **không thể khôi phục** theo phương pháp đã chấp nhận.
7. Hệ thống đã xem tính tương thích của crypto-erasure với **nghĩa vụ pháp lý, retention và quyền**.
8. Có cách kiểm tra phạm vi và xác nhận hành động với độ tin cậy thích hợp.

### 22.2. Xóa một key alias có thể chưa đủ

Tên khóa hoặc mapping có thể bị xóa trong khi key material còn ở backup/HSM replica hoặc bản plaintext vẫn tồn tại. Bằng chứng cần từ **dịch vụ khóa và kiến trúc dữ liệu thực tế**.

### 22.3. Không làm mất khả năng đọc dữ liệu phải giữ

Nếu nhiều người/record dùng chung một key, hủy key để xóa dữ liệu A có thể đồng thời làm mất dữ liệu B đang phải giữ. Cần xét **granularity của khóa** trước khi chọn kỹ thuật này.

### 22.4. Không đánh đồng với xử lý vật lý

Crypto-erasure có thể khiến dữ liệu mã hóa mất khả năng giải mã trong threat model phù hợp, nhưng không tự có nghĩa media đã bị hủy hoặc mọi bản sao plaintext đã được thu hồi. Ghi **phương pháp, phạm vi và giới hạn**.

## 23. Bằng chứng và bảo vệ dữ liệu cá nhân trong chính audit

Kho bằng chứng có thể chứa **subject reference, ID tài khoản, IP, dữ liệu về quyền, tên nhân viên và thông tin vendor**. Nó vẫn cần chính sách quyền riêng tư.

### 23.1. Chỉ ghi đủ cho giải trình

Ưu tiên:

- Case/operation ID.
- Policy version và decision reference.
- Dataset/category, purpose và scope có thể kiểm soát.
- Target system/recipient reference.
- Kết quả, count, trạng thái và verification method.
- Mốc thời gian và source system.
- Mã ngoại lệ, hold và lịch review.
- Owner/approver theo role hoặc ID có quyền.

### 23.2. Không lưu nguyên giá trị đang cần xóa

Tránh **email, số điện thoại, hồ sơ, toàn bộ file, prompt, raw request body hoặc bản photo giấy tờ** trong chứng cứ nếu không có nhu cầu/điều kiện riêng đã được đánh giá.

### 23.3. Hạn chế pseudonymous ID ổn định tràn lan

Một token luôn giống nhau qua mọi hệ thống có thể cho phép liên kết hành vi. Có thể xem **reference theo case, keyed digest có phân quyền hoặc bảng mapping tách biệt**, nhưng vẫn cần đánh giá khả năng nhận diện và retention.

### 23.4. Hash không tự chứng minh an toàn

Hash email hay số điện thoại có thể bị dò trong không gian giá trị nhỏ. Không phát hành công khai danh sách hash rồi khẳng định đã ẩn danh.

### 23.5. Retention riêng của evidence

Bằng chứng phải có **mục đích, căn cứ giữ, thời hạn, owner, quyền và lịch xử lý**; không mặc định bất biến/vĩnh viễn chỉ vì được gọi là audit.

### 23.6. Log bất biến và quyền xóa

Nếu một bản audit cần giữ có căn cứ, có thể cần **giảm dữ liệu ngay khi tạo, phân quyền và giới hạn sử dụng**, thay vì cố xóa từng event đã được bảo toàn theo thiết kế. Quyết định cụ thể phải dựa trên luật và trách nhiệm thực tế.

## 24. Nguồn gốc, toàn vẹn và tính xác thực của bằng chứng

### 24.1. Provenance

Mỗi event cần thể hiện **hệ thống tạo, phiên bản, actor/service, thời điểm, operation ID và dữ liệu được khẳng định**. Không cho client tùy ý gửi verified=true rồi xem như sự thật.

### 24.2. Append-only/correction event

Thay vì âm thầm sửa một log “failed” thành “success”, dùng **sự kiện bổ sung/correction có nguyên nhân và nguồn** khi điều kiện xử lý cho phép. Có thể cần lưu dấu vết ai đã sửa và khi nào.

### 24.3. Bảo vệ chống sửa trái phép

Dựa trên rủi ro, có thể dùng **RBAC, tách quyền ghi/xóa, lưu trữ append-only/WORM phù hợp, chữ ký/MAC, hash chain, kiểm toán độc lập và giám sát thay đổi retention**.

### 24.4. Log chính xác nhưng thiếu bao phủ

Một kho audit có toàn vẹn cao vẫn có thể **không thu sự kiện ở vendor hoặc index khác**. Bằng chứng phải được đối chiếu với **target inventory**, không chỉ kiểm tra tính nguyên vẹn của những gì đã ghi.

### 24.5. Đồng hồ và thứ tự

Event time khác thời điểm audit ingest. Nếu record được gửi qua queue, ACK có thể đến trước log attempt ở collector. Dùng **correlation, source timestamp, sequence và version**, không kết luận chỉ từ sort thời gian.

## 25. Mức độ tin cậy và giới hạn khẳng định

| Mức tham khảo | Nguồn có thể có | Cách kết luận đúng |
| --- | --- | --- |
| **Decision only** | Có phiếu phê duyệt hoặc retention rule. | “Đã quyết định xử lý phạm vi X.” |
| **Request accepted** | Gateway/queue nhận lệnh. | “Đã tiếp nhận yêu cầu xử lý.” |
| **Execution reported** | Adapter/job báo thao tác hoàn thành. | “Dịch vụ X báo đã thực thi action Y.” |
| **Verified at target** | Query/scan/status check hoặc phương pháp phù hợp. | “Đã xác minh ở đích X trong phạm vi và thời điểm test.” |
| **Reconciled across scope** | Danh sách targets có bằng chứng/ngoại lệ. | “Đã đối soát các nơi trong scope được duyệt.” |
| **Independent corroboration** | Kiểm toán/test độc lập hoặc vendor xác nhận có kiểm chứng. | “Được kiểm chứng thêm trong phạm vi Y.” |

Đây là **thang diễn giải**, không phải chứng nhận pháp lý. Chưa có một mức phù hợp cho mọi loại dữ liệu; những hệ thống rủi ro cao có thể cần chứng cứ mạnh hơn.

### 25.1. Không tạo mức tin cậy bằng tên trường

Đổi verification_level thành audited mà không có audit thực tế không tăng độ tin cậy. Cần **tham chiếu phương pháp, người thực hiện, giới hạn và kết quả**.

### 25.2. Không tự suy việc không tìm thấy dữ liệu là đã xóa

Nếu một query trả 0 vì thiếu quyền, filter sai, index chưa khởi tạo hoặc nguồn không bao gồm tenant đó, đây không phải bằng chứng xóa. Cần kiểm tra **coverage, query correctness và quyền** bằng test dương/âm.

### 25.3. Kiểm chứng âm cần positive controls

Thử query một record giả **được phép còn tồn tại** để xác nhận hệ thống kiểm tra có khả năng tìm dữ liệu. Nếu cả record phải giữ và record phải xóa đều không hiện, có thể là lỗi query, không phải xóa thành công.

## 26. Kiến trúc đối soát xóa end-to-end

Một hệ thống có thể dùng các thành phần sau:

- **Deletion intake:** tiếp nhận trigger/yêu cầu quyền.
- **Decision service:** quyết định scope, căn cứ, hold và ngoại lệ.
- **Data catalog/lineage:** biết những nguồn và bản sao liên quan.
- **Manifest builder:** lập version danh sách targets và actions.
- **Orchestrator:** phân phát công việc có operation ID.
- **System adapters:** database, object, cache, search, warehouse, vendor.
- **Verification layer:** kiểm chứng từng adapter và consistency.
- **Evidence store:** metadata nguồn, kết quả, lỗi và exception.
- **Reconciliation engine:** tổng hợp trạng thái nhiều hệ thống.
- **Backup restore gate:** chống tái sinh dữ liệu sau restore.
- **Incident/escalation workflow:** xử lý pending, sai lệch và lỗi.
- **DSAR/Privacy interface:** cung cấp kết luận phù hợp theo quyền.
- **Monitoring:** phát hiện backlog, orphan targets và configuration drift.

### 26.1. Sơ đồ luồng tham khảo

~~~mermaid
flowchart TD
    A["Yêu cầu quyền / retention expiry / sự cố"] --> B["Xác minh điều kiện + quyết định"]
    B --> C["Data catalog + subject/data lineage"]
    C --> D["Deletion manifest theo mục đích và scope"]
    D --> E{"Có hold/ngoại lệ trong scope?"}
    E -- "Có" --> F["Giữ hạn chế phần hợp lệ + review"]
    E -- "Không, hoặc phần đủ điều kiện" --> G["Orchestrator tạo operation IDs"]
    G --> H["Database / object storage"]
    G --> I["Index / cache / warehouse / queue"]
    G --> J["Vendor / bên nhận khi áp dụng"]
    G --> K["Backup lifecycle + restore gate"]
    H --> L["Execution events + verification"]
    I --> L
    J --> L
    K --> L
    F --> M["Exception/retention evidence"]
    L --> N["Reconciliation engine"]
    M --> N
    N --> O{"Tất cả điều kiện đóng đã được đáp ứng?"}
    O -- "Chưa" --> P["Partial / retry / escalate / review"]
    P --> G
    O -- "Có" --> Q["Closure record với scope, nguồn và giới hạn"]
~~~

Sơ đồ không ngụ ý mọi dữ liệu cá nhân phải **đi qua kho bằng chứng**. Các adapter xử lý dữ liệu ở vị trí được quản lý; kho chứng cứ chủ yếu giữ **metadata và tham chiếu có quyền**.

### 26.2. Không để orchestration là điểm cấp quyền tuyệt đối

Orchestrator phải dựa trên **decision scope có thẩm quyền**, không cho phép một service account tùy ý xóa mọi tenant/nguồn chỉ vì có quyền gọi API.

### 26.3. Có thể chia nhiều bước

Một số hệ thống cần **tắt truy cập ngay rồi chờ purge theo lịch**. Điều đó có thể phù hợp theo thiết kế/luật nhưng phải có **trạng thái trung gian rõ**, không gọi là physical deletion complete.

## 27. Mã giả: xử lý lệnh và bằng chứng xóa

~~~text
function processDeletionCase(caseId):
    request = loadCase(caseId)
    decision = loadApprovedScopedDecision(request)

    if decision is missing:
        return HOLD_FOR_AUTHORIZED_REVIEW

    if not identityAndScopeValid(request, decision):
        return BLOCK_UNAUTHORIZED_ACTION

    manifest = buildVersionedManifest(
        approvedDataCategories = decision.dataCategories,
        approvedPurposes = decision.purposes,
        subjectScope = decision.subjectScope,
        affectedSystems = discoverCurrentLineage(decision)
    )

    holds = findActiveScopedHolds(manifest)
    plan = splitIntoEligibleAndRestrictedScopes(manifest, holds)

    for target in plan.eligibleTargets:
        operation = upsertIdempotentOperation(
            caseId, manifest.version, target.identityAndGeneration
        )

        if operation.isAlreadyVerified:
            continue

        outcome = invokeTargetAdapter(operation, target)

        appendMinimalEvidenceEvent({
            case_ref: caseId,
            manifest_ref: manifest.id,
            operation_ref: operation.id,
            target_ref: target.safeReference,
            action: target.action,
            execution_state: outcome.exactState,
            source: outcome.sourceId,
            timestamp: outcome.eventTime
        })

        if outcome.requiresVerification:
            scheduleTargetVerification(operation, outcome)

    reconciliation = reconcileTargetResults(
        manifest = manifest,
        holdScopes = plan.restrictedScopes,
        adapterEvidence = readAuthorizedEvidence(caseId),
        backupRestoreRules = loadApprovedRestoreSafeguards()
    )

    if reconciliation.hasUnknownOrFailedRequiredTargets:
        return PARTIAL_OR_PENDING_WITH_DETAILS

    if not closureConditionsSatisfied(decision, reconciliation):
        return HOLD_FOR_CLOSURE_REVIEW

    recordClosureWithEvidenceAndLimitations(caseId, reconciliation)
    return CLOSED_WITH_GROUNDED_SCOPE
~~~

### 27.1. Mã giả không thể đưa trực tiếp lên production

Cần thiết kế xác thực, transaction, concurrency, resource generation, tenant authorization, integrity, retention, queue delivery, DPA và legal review thực tế. Đây là **khung để chuyển yêu cầu privacy thành kiểm soát có thể thử**, không phải lời khuyên tự động xóa dữ liệu thật.

### 27.2. Idempotency không chỉ là gọi lại an toàn

Nếu cùng operation ID được retry, nó phải nhắm đúng **dataset, record generation, version và phạm vi**, tránh xóa một record mới được tạo sau khi bản cũ đã xóa.

### 27.3. Unknown không được biến thành success

Adapter mất kết nối có thể đã xử lý hoặc chưa. Ghi **unknown/pending reconciliation**, xác minh trạng thái đích và dùng retry theo chiến lược an toàn.

### 27.4. ClosedWithBasis không đồng nghĩa NoDataAnywhere

Một hồ sơ có thể được đóng khi **các bước bắt buộc đã hoàn tất và ngoại lệ hợp lệ/giới hạn được ghi theo chính sách**, chứ không tự chứng minh không có bản nào ở thiết bị người dùng hoặc ngoài kiểm soát.

## 28. Race conditions và dữ liệu sinh mới trong lúc xóa

### 28.1. Đối tượng bị cập nhật khi xóa

Nếu một job đang purge hồ sơ còn một API khác ghi thêm activity mới, kết quả có thể không nhất quán. Cần cơ chế **tắt phát sinh, snapshot scope, generation ID, transaction, event version hoặc gate** tùy hệ thống.

### 28.2. Dữ liệu từ import đến sau

Một CSV đã gửi đối tác trước đó có thể được nhập lại sau khi người dùng yêu cầu xóa. Nếu mục đích không cho phép tái nhập, cần **quy tắc chống tái sinh** tại import, không chỉ dựa trên lần xóa trước.

### 28.3. Thay đổi policy trong lúc job chạy

Một quyết định xóa được duyệt theo policy version V1 có thể không tự thích hợp khi luật/hold thay đổi trước lúc xóa. Cần xác định **thời điểm kiểm tra lại, trạng thái quyết định và logic xử lý change**.

### 28.4. Retention job và DSAR cùng lúc

Hai yêu cầu có thể cùng nhắm một record. Dùng **idempotency, tương thích scope và lý do** để tránh trạng thái báo lỗi giả hoặc xóa thêm tài liệu đang có hold.

### 28.5. Không chạy test gây gián đoạn trên production

Race tests nên dùng **data/tenant giả, môi trường cô lập, đồng hồ mock và barrier điều khiển**; không tạo lưu lượng xóa hàng loạt trên hệ thống thật khi chưa được phép.

## 29. Những trường hợp không đủ bằng chứng

Khi có khoảng trống, điều quan trọng là **nêu đúng và mở hành động xử lý**, không điền câu trả lời theo ý muốn.

| Tình huống | Kết luận phù hợp | Hành động |
| --- | --- | --- |
| API xóa trả timeout | Chưa rõ đích đã xử lý. | Đối soát, retry an toàn và xác minh. |
| Kho audit không có event | Thiếu bằng chứng quan sát. | Kiểm tra logging coverage và trạng thái đích. |
| Search trả 0 nhưng query cũng không thấy record test | Chưa kiểm chứng được. | Sửa query/permission và positive control. |
| Vendor chỉ báo “chúng tôi sẽ xóa” | Mới là cam kết/đã nhận yêu cầu. | Xin kết quả/attestation theo phạm vi. |
| Backup có retention nhưng không test restore | Chưa xác minh chống tái sinh. | Kiểm tra restore gate trong môi trường được phép. |
| Một trong mười systems chưa phản hồi | Kết quả một phần trong phạm vi. | Ghi pending, owner và escalation. |
| Legal hold không có hồ sơ | Không xác định được căn cứ/scope. | Chuyển review có thẩm quyền, tránh xóa liều. |
| Không tìm thấy recipient trong danh mục | Inventory có thể thiếu. | Data discovery và vendor mapping. |
| Crypto key alias bị xóa | Chưa đủ để kết luận crypto-erasure. | Kiểm tra key material, replicas và plaintext. |
| File bị xóa khỏi UI nhưng object version còn | Chỉ ẩn/bỏ phiên bản hiện hành. | Xem versioning/lifecycle và bằng chứng hủy. |

### 29.1. Độ tin cậy thấp không phải một tội lỗi báo cáo

Việc ghi **“chưa thể xác minh”** đúng thực tế giúp tổ chức tránh đưa thông tin sai và mở công việc bổ sung. Rủi ro nằm ở việc **tuyên bố tuyệt đối khi không có căn cứ**.

### 29.2. Thời điểm quan sát có hạn

Một test tại thời điểm T chỉ khẳng định trạng thái trong phạm vi được kiểm tra tại T, không tự chứng minh **không có bản sao ở nơi khác hoặc không có dữ liệu được tái nhập về sau**.

## 30. Hồ sơ bằng chứng tối thiểu theo từng target

Một chứng cứ cho adapter không cần raw payload nhưng phải đủ để **gắn đúng thao tác và kết quả**.

### 30.1. Mẫu JSON sự kiện

~~~json
{
  "evidence_id": "EVT-DELETE-DEMO-002",
  "case_ref": "DEL-DEMO-2026-007",
  "operation_ref": "OP-WH-DEMO-007",
  "manifest_ref": "MANIFEST-DEL-DEMO-007",
  "manifest_version": 2,
  "target": {
    "system_ref": "analytics_warehouse",
    "data_category": "optional_activity_history",
    "scope_ref": "approved_scope_07"
  },
  "action": "delete_scoped_rows",
  "event_type": "verification_report",
  "execution_state": "executed",
  "verification_state": "verified_absent_in_scope",
  "verification_method": "authorized_scoped_query_with_positive_control",
  "event_time_utc": "2026-11-30T03:30:00Z",
  "observed_at_utc": "2026-11-30T03:30:04Z",
  "actor_service": "retention_reconciler",
  "source_evidence_ref": "QUERY-VERIFY-DEMO-007",
  "raw_personal_data_logged": false,
  "limitations": [
    "backup_copies_governed_separately",
    "vendor_attestation_not_covered_by_this_event"
  ]
}
~~~

### 30.2. Không xác nhận ngoài phạm vi

Event trong ví dụ chỉ xác minh **warehouse theo query được duyệt tại thời điểm nêu**, chưa nói backup và vendor. Phải giữ nguyên **limitations**, không lược bỏ khi tổng hợp dashboard hoặc trả lời người dùng.

### 30.3. Trường bao phủ dữ liệu cá nhân vẫn cần được quản trị

Ngay cả scope_ref có thể là định danh liên kết một người. Audit store nên có **quyền, mục đích, retention và khả năng đối soát**, không là công cụ tra cứu mọi học viên của toàn bộ nhân viên.

### 30.4. Schema event có thể thay đổi

Thêm trường verification_method hay target_generation đòi **event version, contract test và consumer update**, tránh dashboard mới hiểu nhầm trạng thái từ record cũ.


## 31. Phân công trách nhiệm cho bằng chứng hoàn tất

Trong một hệ thống nhiều thành phần, **không có một API owner nào tự chứng minh được toàn bộ dữ liệu đã xóa**. Cần phân công trách nhiệm theo mục đích, hệ thống và khả năng xác minh.

| Vai trò | Trách nhiệm tham khảo |
| --- | --- |
| **Business/Product owner** | Xác định mục đích kết thúc và dữ liệu cần xử lý, phê duyệt tác động tính năng theo quy trình. |
| **Data owner** | Phân loại dữ liệu, xác nhận scope, dataset và những bản sao liên quan. |
| **Privacy/Legal/DPO theo tổ chức** | Xác định quyền, điều kiện, ngoại lệ giữ, nội dung phản hồi và nghĩa vụ pháp lý. |
| **Security** | Quyền thực thi, bảo vệ audit, kỹ thuật hủy phù hợp, điều tra sai phạm/vi phạm. |
| **Engineering** | Triển khai adapter, quyền, idempotency, deletion manifest và automated tests. |
| **Data/Analytics/AI owner** | Xử lý warehouse, feature store, embeddings, exports và các dẫn xuất. |
| **SRE/Infrastructure** | Backup, restore gate, replicas, lifecycle, queue, monitoring và lỗi vận hành. |
| **Vendor management** | Xác định bên nhận, hợp đồng, subprocessor và nhận/xác minh attestations. |
| **DSAR/Customer support** | Tiếp nhận, xác minh tương xứng, phản hồi đúng phạm vi và lưu evidence tối thiểu. |
| **Approver có thẩm quyền** | Ra quyết định về phạm vi, hold, ngoại lệ và điều kiện đóng hồ sơ. |
| **Independent reviewer/Audit khi cần** | Kiểm tra độc lập phương pháp và kết quả trong phạm vi đã giao. |

### 31.1. Người xác nhận không thể thay kết quả kỹ thuật

Một quản lý có thể phê duyệt đóng hồ sơ nhưng không thể biến target **pending** thành đã xác minh chỉ bằng việc ký. Bằng chứng kỹ thuật và quyết định quản trị cần **liên kết nhưng khác vai trò**.

### 31.2. Tách nhiệm vụ khi xóa dữ liệu rủi ro cao

Một service account có quyền xóa hàng loạt có thể làm mất dữ liệu hợp lệ. Cần xem **approval, dry-run/preview, quyền theo scope, bảo vệ thao tác bulk, audit và kiểm chứng riêng** theo rủi ro.

### 31.3. Người phê duyệt hold phải được nhận diện

Không để developer tự tạo hold=true để né cleanup. Hold phải có **căn cứ, owner, thời hạn review, phạm vi và quyền được phê duyệt**.

## 32. Ma trận kiểm thử hệ thống và bằng chứng

| Thành phần | Kịch bản kiểm thử | Kết quả/nguồn cần xác minh |
| --- | --- | --- |
| **Decision service** | Request không hợp lệ hoặc ngoài quyền. | Không chạy thao tác ngoài scope; decision/audit đúng. |
| **Retention trigger** | Hết hạn một data class nhưng class khác chưa hết. | Chỉ class đủ điều kiện được xử lý. |
| **Multi-purpose record** | Một trường còn mục đích giữ, trường khác cần xóa. | Tách phạm vi, không giữ/xóa quá mức. |
| **Legal hold** | Có hold hợp lệ với một record. | Chỉ scope giữ được bảo toàn và hạn chế. |
| **Hold release** | Hết hold khi retention đã quá hạn. | Tái đánh giá rule, không reset hạn tùy ý. |
| **Primary database** | DELETE trả success nhưng transaction rollback. | Không ghi verified nếu dữ liệu còn. |
| **Read replica** | Replica lag và trả dữ liệu cũ. | Chờ/đối soát consistency, không đóng sớm. |
| **Object storage** | Delete marker nhưng version cũ còn. | Cấu hình version và scope được kiểm tra. |
| **Search/index** | Query vẫn trả snippet/embedding. | Không lộ nội dung ngoài mục đích sau xử lý. |
| **Cache/CDN** | Cache giữ bản trước khi purge. | Invalidation/TTL và giới hạn verify được ghi. |
| **Queue/DLQ** | Event cũ replay sau khi xóa. | Không tái tạo dữ liệu trái policy. |
| **Warehouse** | Bảng transformed bị bỏ sót. | Data lineage, target verification, counts. |
| **AI** | Prompt xóa nhưng embedding còn. | Target có phạm vi đúng và ghi giới hạn model. |
| **Vendor** | Chỉ ACK nhận yêu cầu xóa. | Không coi ACK là thực thi; chờ attestation. |
| **Backup** | Restore snapshot trước sự kiện xóa. | Deletion ledger được áp lại trước khi mở dịch vụ. |
| **Crypto erasure** | Key alias mất nhưng key copy còn. | Không tuyên bố hủy thành công khi chưa đủ điều kiện. |
| **Media disposal** | Một ổ trong lô bị thiếu. | Chain of custody và exception. |
| **Audit** | Logger ghi payload của record bị xóa. | Bằng chứng tối thiểu, không tạo lại bản PII. |
| **Timeout/retry** | API timeout nhưng target có thể đã xử lý. | Unknown → reconciliation/idempotent retry. |
| **Concurrency** | Record mới được tạo cùng logical ID. | Generation/scope ngăn xóa nhầm bản mới. |
| **Closure** | Một target bắt buộc pending. | Không ghi all verified. |
| **DSAR response** | Bản sao ngoài phạm vi không xác minh. | Trình bày giới hạn, không hứa tuyệt đối. |

### 32.1. Positive và negative controls

Để chứng minh dữ liệu X đã biến mất, nên test rằng dữ liệu giả Y vẫn **có thể được tìm thấy khi được phép**. Nếu mọi query đều trả rỗng, có thể là sai quyền, sai index hoặc lỗi test.

### 32.2. Không dùng dữ liệu thật ngoài phạm vi kiểm thử

Test nên dùng **tenant giả, dữ liệu tổng hợp giả, mã canary và môi trường cô lập**; không quét hàng loạt ID người khác hoặc chạy lệnh xóa không có thẩm quyền trên production.

### 32.3. Test kết quả chứ không chỉ status

Một API HTTP 200 không đủ. Kiểm tra **record/field, file/version, index, cache, queue, adapter receipt, audit và trạng thái cuối** theo policy.

### 32.4. Bài test “được giữ” cũng phải đạt

Nếu bản ghi thuộc hold bị xóa, việc hoàn tất các target khác không thể là thành công. Kiểm thử phải bảo đảm **không xóa sai phạm vi**.

## 33. Gherkin: các trường hợp tiêu biểu

~~~gherkin
Feature: Bằng chứng hoàn tất xóa dữ liệu cá nhân theo phạm vi

  Scenario: Nhận yêu cầu nhưng chưa được duyệt
    Given người dùng A gửi yêu cầu xử lý hồ sơ A
    And chưa có quyết định về phạm vi và ngoại lệ
    When hệ thống tạo case
    Then trạng thái là Received hoặc UnderReview
    And không khẳng định dữ liệu đã được xóa
    And không chạy bulk deletion thiếu quyết định hợp lệ

  Scenario: Đã xóa primary nhưng index còn bản cũ
    Given có record giả A trong primary và search index
    And scope xóa A đã được phê duyệt
    When adapter primary báo và xác minh đã xử lý
    And index chưa xác nhận đã loại document
    Then case ở trạng thái partial hoặc pending
    And bằng chứng phân biệt primary với search
    And không gửi thông điệp all-copies-deleted

  Scenario: Object versioning còn version cũ
    Given file giả có nhiều object versions
    When dịch vụ tạo delete marker cho current version
    Then không tự ghi các version lịch sử đã được hủy
    And mở hành động hoặc lifecycle đúng theo policy
    And lưu bằng chứng về những version được kiểm tra

  Scenario: Legal hold chỉ bao phủ một tập con
    Given một ticket có file A và B
    And chỉ file A thuộc hold có thẩm quyền
    When retention job đánh giá ticket
    Then file A được bảo toàn hạn chế theo hold
    And file B được xử lý nếu đủ điều kiện
    And evidence nêu scope từng phần và review date

  Scenario: Retry sau timeout không xóa nhầm record mới
    Given operation cho record generation 1 đã được tạo
    And record generation 2 sau đó được tạo với cùng logical ID
    When operation generation 1 được retry
    Then không tác động lên generation 2 ngoài scope
    And ghi kết quả theo cùng operation ID và target version

  Scenario: Restore không tái sinh dữ liệu đã xóa
    Given một backup giả chứa record đã được xử lý ở primary
    And deletion ledger hiện hành có marker đúng scope
    When restore vào môi trường test cô lập
    Then dữ liệu chưa được mở cho consumer trước khi áp trạng thái
    And marker được áp lại và kết quả được xác minh
    And không phát event tái nhập trái điều kiện

  Scenario: Vendor mới chỉ xác nhận nhận yêu cầu
    Given hệ thống gửi deletion request có scope tới bên nhận hợp lệ
    When vendor trả ACK nhận ticket
    Then evidence ghi request_received_by_vendor
    And không tự ghi data_deleted_by_vendor
    And có owner và lịch đối soát kết quả

  Scenario: Crypto erasure có bản plaintext ngoài phạm vi
    Given một key destruction event đã được ghi
    And một file plaintext cùng dữ liệu còn trong export storage
    When hệ thống đánh giá completion
    Then không công bố dữ liệu đã hủy hoàn toàn
    And file plaintext được xử lý hoặc đưa vào exception
    And các điều kiện crypto-erasure được kiểm tra theo threat model

  Scenario: Audit không tái tạo dữ liệu đã xóa
    Given một hồ sơ giả đã đủ điều kiện xóa
    When deletion adapter ghi kết quả
    Then audit chỉ giữ metadata cần thiết và được phê duyệt
    And không sao chép raw file hoặc thông tin cá nhân thừa
    And kết quả vẫn truy được bằng case và operation references

  Scenario: DSAR có phần giữ hợp lệ
    Given quyết định yêu cầu xóa một phần dữ liệu học viên
    And thông tin chứng nhận tối thiểu thuộc điều kiện giữ riêng
    When các hệ thống hoàn tất phần được phép xóa
    Then hồ sơ ghi chính xác phần đã xóa và phần được giữ hạn chế
    And phản hồi theo quyền không tuyên bố mọi dữ liệu đã biến mất

  Scenario: Một target không phản hồi
    Given có bốn hệ thống bắt buộc trong manifest
    And ba hệ thống được xác minh thành công
    When hệ thống thứ tư không có kết quả đáng tin
    Then case không chuyển sang trạng thái all targets verified
    And tạo nhiệm vụ retry hoặc escalation
    And lưu giới hạn của kết luận

  Scenario: Kiểm tra bằng truy vấn âm thiếu positive control
    Given truy vấn kiểm chứng xóa trả danh sách rỗng
    And cùng query cũng không tìm thấy record giả còn tồn tại
    When hệ thống đánh giá chất lượng bằng chứng
    Then verification được đánh dấu inconclusive
    And không tự xác nhận xóa thành công
~~~

Kịch bản phải được cụ thể hóa theo **policy, data contract và nghĩa vụ đã duyệt**. Chúng không thay thế việc xác định hợp pháp dữ liệu nào cần xóa hoặc phải giữ.

## 34. Tình huống xuyên suốt: xóa dữ liệu hoạt động của học viên

**Bối cảnh giả định:** Học viên A kết thúc khóa, gửi yêu cầu xóa lịch sử hoạt động tùy chọn. Tổ chức đánh giá rằng **raw activity và một số dữ liệu gợi ý** được xử lý; **bản chứng nhận tối thiểu** thuộc mục đích lưu giữ riêng được bảo toàn hạn chế theo quyết định.

### 34.1. Hệ thống liên quan

- Database tài khoản và bản ghi tiến độ.
- Raw event store ghi hành vi học tập.
- Search index hỗ trợ tìm bài học.
- Warehouse phục vụ báo cáo.
- Cache/queue và job đồng bộ.
- Dịch vụ gợi ý dùng embedding.
- Snapshot backup đang theo lịch hợp lệ.
- Đối tác từng nhận file chứng chỉ.

### 34.2. Không dùng một lệnh “Delete all learner”

Quyết định phải xác định **activity và dữ liệu suy diễn cần xử lý**, đồng thời **không xóa nhầm chứng nhận hợp lệ**, bản ghi của học viên khác hoặc nghĩa vụ về giao dịch.

### 34.3. Manifest minh họa

| Target | Action | Bằng chứng cần | Trạng thái giả lập |
| --- | --- | --- | --- |
| Activity database | Purge scoped rows | Query đúng tenant/subject và count. | Verified |
| Search index | Remove related docs | Search check với controls. | Verified |
| Warehouse raw | Scoped delete | Adapter receipt và query kiểm tra. | Pending |
| AI embeddings | Delete linked vectors | Vector ID scope và check. | Verified |
| Cache/queue | Invalidate và ngăn replay | TTL/policy/replay test. | Verified |
| Certificate ledger | Retain restricted | Decision/exemption và access test. | Documented exception |
| Backup snapshots | Theo policy và restore gate | Lifecycle + restore control evidence. | Governed separately |
| Vendor printing | Xem scope theo sharing evidence | Quyết định vendor/receipt nếu liên quan. | Review required |

### 34.4. Những câu kết luận đúng và sai

**Sai:** “Tài khoản A đã hoàn toàn biến mất khỏi tất cả hệ thống và mọi nhà cung cấp.”

**Có cơ sở hơn:** “Đã xác minh việc xử lý dữ liệu hoạt động ở database, search và embedding trong phạm vi được duyệt; warehouse còn chờ đối soát. Hồ sơ chứng chỉ được giữ hạn chế theo quyết định đã đánh giá; backup và bên nhận được quản lý theo quy trình riêng.”

### 34.5. Tại sao ví dụ quan trọng?

Nó minh họa **case resolution** phải kết hợp chính sách, phạm vi, bằng chứng adapter, ngoại lệ và nơi còn pending. Một báo cáo trung thực còn pending **tốt hơn chứng nhận hoàn tất sai**.

## 35. Tình huống đối tác: xác nhận xóa sau kết thúc hợp đồng

**Bối cảnh:** Hết hợp đồng in chứng chỉ. Vendor từng nhận vài lô danh sách học viên và có hệ thống lưu file, email vận hành, backup và subprocessor giao nhận.

### 35.1. Yêu cầu trước khi đóng

1. Xác định những lô/file thực sự được giao.
2. Đối chiếu loại dữ liệu, quốc gia, bên nhận và điều kiện hợp đồng.
3. Xác định nghĩa vụ return/delete và ngoại lệ giữ.
4. Gửi yêu cầu có scope, thời điểm và yêu cầu phản hồi.
5. Nhận xác nhận **đã nhận yêu cầu**.
6. Nhận kết quả **đã xử lý** kèm loại dữ liệu, hệ thống, bản copy, thời điểm.
7. Đánh giá phạm vi backup/subprocessor và các ngoại lệ.
8. Nếu cần, kiểm tra độc lập hoặc đối soát phương pháp.
9. Ghi record đóng hợp đồng có giới hạn và owner.

### 35.2. Một câu “chúng tôi đã xóa” còn thiếu gì?

Nó chưa cho biết **lô nào, hệ thống nào, phương pháp, backup, quyền, ngoại lệ hoặc ai xác nhận**. Không nên điền các trường này bằng suy đoán.

### 35.3. Giới hạn kiểm chứng bên ngoài

Tổ chức không luôn có quyền kiểm tra storage của vendor. Khi không thể đối chiếu sâu, phải nêu **bằng chứng là attestation của bên nhận theo phạm vi**, không tự mô tả là đã kiểm tra từng ổ/bản sao độc lập.

### 35.4. Nếu vendor không phản hồi

Đưa vào **vendor risk/escalation workflow**, xem ảnh hưởng quyền và nghĩa vụ theo bối cảnh. Không đóng là completed chỉ vì hợp đồng đã hết.

## 36. Tình huống backup: bản dữ liệu cũ hồi sinh

**Bối cảnh:** Database nguồn đã xóa record hoạt động của học viên A. Hai tuần sau có sự cố, hệ thống được restore từ snapshot trước ngày xóa. Một consumer chạy lại CDC event và đẩy dữ liệu A vào search.

### 36.1. Gốc vấn đề

- Backup có bản lịch sử theo retention hợp lệ.
- Restore workflow không đọc deletion ledger hiện hành.
- Consumer phát lại dữ liệu trước khi xác minh.
- Hệ thống chỉ có bằng chứng xóa tại primary ở thời điểm cũ.
- Chưa có kiểm soát ngăn **resurrection**.

### 36.2. Thiết kế cải thiện

- Deletion ledger có **scope và version** được bảo vệ riêng.
- Restore ở trạng thái **isolated/read-restricted** ban đầu.
- Reapply các marker xóa/hạn chế và đối soát.
- Chặn consumer/backfill trước khi hoàn thành kiểm tra cần thiết.
- Test với record giả phải xóa và record giả phải giữ.
- Ghi kết quả game day và ngoại lệ.
- Xem ảnh hưởng khi ledger tạm không khả dụng.

### 36.3. Không tuyên bố snapshot đã bị sửa nếu không phải vậy

Một kiến trúc có thể giữ snapshot không chỉnh sửa trong chu kỳ hợp lệ nhưng có **quy trình ngăn tái phục vụ dữ liệu hết điều kiện sau restore**. Bằng chứng phải trình bày đúng phương án đó và các giới hạn.

### 36.4. Giá trị của test hồi quy

Một test “restore thành công và đọc được dữ liệu” là chưa đủ. Phải test **dữ liệu đã xóa không được phục vụ, dữ liệu phải giữ không bị mất, consumer không phát lặp ngoài phạm vi**.

## 37. Tình huống hủy thiết bị vật lý

**Bối cảnh:** Tổ chức ngừng sử dụng một lô máy chủ/laptop có thể chứa tệp học viên và hỗ trợ. Đơn vị xử lý bên ngoài phát hành chứng nhận hủy.

### 37.1. Cần kiểm tra phạm vi

- Danh mục asset ID thực tế được bàn giao.
- Đối chiếu số tài sản dự kiến, bàn giao và đã xử lý.
- Tình trạng niêm phong/chain of custody khi cần.
- Phương pháp được chọn phù hợp loại media.
- Tên đơn vị và thời điểm xác nhận.
- Ngoại lệ khi phương tiện thất lạc hoặc không thể xử lý.
- Nơi còn bản sao cloud, email, backup và thiết bị khác.

### 37.2. Test chứng từ

Một chứng nhận liệt kê 99/100 thiết bị không thể được dùng để ghi toàn bộ 100/100 đã hủy. Phải có **mục pending và hành động điều tra**.

### 37.3. Không lưu dữ liệu gốc trong chứng từ

Chứng từ có thể ghi **asset references** thay vì danh sách họ tên từng người có trên ổ; cần cân đối quyền, lưu giữ và nhu cầu kiểm toán.

### 37.4. Hủy tài sản khác xóa dữ liệu đã chia sẻ

Ngay cả khi toàn bộ thiết bị vật lý được hủy đúng, dữ liệu từ chúng từng đồng bộ sang SaaS hoặc cloud **có vòng đời riêng**.

## 38. Ứng phó khi phát hiện “đã xóa” nhưng dữ liệu vẫn còn

### Bước 1 — Xác thực phát hiện bằng dữ liệu được phép

Kiểm tra source/consumer, loại dữ liệu, môi trường, mốc và cách quan sát. Không xuất dữ liệu thật ra thiết bị/ứng dụng mới chỉ để chứng minh lỗi nếu không được phép.

### Bước 2 — Giới hạn xử lý/tiếp cận

Tùy thẩm quyền, ngăn dữ liệu tiếp tục được xuất, chia sẻ, phân tích hoặc tái nhập trong khi điều tra. Bảo toàn bằng chứng cần thiết một cách phân quyền.

### Bước 3 — Kiểm tra quyết định ban đầu

Xem scope, quyền, retention, exception, hold, data lineage và những nơi **thật sự đã được yêu cầu xử lý**. Không mặc định dữ liệu còn là lỗi nếu nó thuộc nghĩa vụ giữ hợp lệ, nhưng cũng không dùng nhãn hold thiếu căn cứ để che thiếu sót.

### Bước 4 — Phân loại kết quả

Có thể là:

- **False completion claim:** bằng chứng không hỗ trợ lời xác nhận.
- **Partial deletion:** một số target chưa xử lý.
- **Resurrection:** dữ liệu cũ được import/restore/replay.
- **Wrong scope:** query/identity mapping sai.
- **Unauthorized retention:** dữ liệu nằm ngoài mục đích/hạn.
- **Legitimate restricted retention:** bản phải giữ nhưng bị giải thích sai.
- **Insufficient evidence:** chưa xác minh được kết quả.

### Bước 5 — Đánh giá ảnh hưởng và nghĩa vụ

Phối hợp Privacy/Legal, Security, owner để xác định **rủi ro, quyền, nghĩa vụ phản hồi, báo cáo/thông báo nếu áp dụng**. Không tự khẳng định mọi lỗi là sự cố phải thông báo hoặc mọi lỗi đều không nghiêm trọng.

### Bước 6 — Sửa cả dữ liệu lẫn quá trình

Điều chỉnh adapter/job, bổ sung target, sửa status semantics, cập nhật test và reconciliation; xử lý dữ liệu đang tồn tại theo quyết định hợp lệ. **Không chỉ sửa dashboard từ đỏ thành xanh**.

### Bước 7 — Kiểm tra lại và cải thiện

Dùng canary giả, query có positive control, audit/receipt, restore test và vendor follow-up. Ghi trạng thái sau sửa, phần còn thiếu và owner.

### Bước 8 — Sửa thông tin đã thông báo nếu cần

Nếu tổ chức từng thông báo xóa hoàn tất nhưng phát hiện chưa đúng, xử lý thông tin/cập nhật với chủ thể hoặc bên liên quan **theo quy trình và nghĩa vụ áp dụng**. Không che giấu khoảng trống bằng cách thay audit lịch sử.

## 39. Chỉ số đánh giá chất lượng bằng chứng xóa

| Chỉ số | Cách đo tham khảo | Cần hiểu đúng |
| --- | --- | --- |
| **Deletion case coverage** | Case có scope/decision/owner và manifest hợp lệ. | Một manifest sai coverage không chứng minh đầy đủ. |
| **Target inventory coverage** | Nơi có dữ liệu đã được map với policy. | SaaS, logs và data exports có thể bị bỏ sót. |
| **Verified outcomes** | Target đủ điều kiện có verification đúng phương pháp. | HTTP accepted không tự là verified. |
| **Pending target backlog** | Target chưa có kết quả cuối trong phạm vi. | Không loại khỏi mẫu số để KPI đẹp. |
| **Partial failures** | Case có system nào chưa xử lý xong. | Cần owner và kế hoạch đối soát. |
| **Vendor attestation coverage** | Recipient cần xác nhận và đã có nguồn phù hợp. | Attestation khác kiểm toán độc lập. |
| **Backup restore regression** | Restore test có reapply deletion/restriction. | Test không bao phủ mọi snapshot hiếm. |
| **False positive verification** | Test trả “absent” dù positive control không tìm được. | Chỉ số chỉ có ý nghĩa khi query/test đáng tin. |
| **Resurrection incidents** | Dữ liệu đã xử lý xuất hiện lại do replay/restore. | Cần xem nguồn và nghĩa vụ. |
| **Hold review health** | Hold có scope, owner và review hiệu lực. | Không giữ vô hạn bằng cờ không ai quản lý. |
| **Audit minimization** | Bằng chứng không lưu raw PII/secret ngoài nhu cầu. | Không biến audit thành kho phụ. |
| **Correction frequency** | Số kết luận/record cần sửa do sai sự thật. | Tăng có thể phản ánh phát hiện tốt hơn. |
| **Time to reconciliation** | Thời gian từ execute đến verified/exception. | Không nên rút ngắn bằng đánh dấu success sớm. |
| **DSAR communication accuracy** | Kết luận gửi người dùng phù hợp evidence. | Không đo bằng tỷ lệ thông điệp “đã xóa tất cả”. |

### 39.1. Chỉ số cần mẫu số rõ

“98% deleted” không có nghĩa nếu **không biết 98% của những hệ thống nào, record nào và kiểm chứng theo phương pháp nào**.

### 39.2. Đừng tạo động cơ che giấu pending

Một dashboard luôn xanh vì tự động chuyển unknown thành success nguy hiểm hơn dashboard có backlog minh bạch. Ưu tiên **chất lượng và độ bao phủ bằng chứng**.

## 40. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao không đủ? | Cách tiếp cận |
| --- | --- | --- |
| “API trả 200 nghĩa đã xóa mọi nơi.” | Có thể mới accepted hoặc chỉ primary. | Tách execution và verification từng target. |
| “Ẩn khỏi UI là dữ liệu biến mất.” | Storage/index/export vẫn có thể còn. | Kiểm tra data plane thực tế. |
| “Đặt deleted_at là hủy vĩnh viễn.” | Soft delete vẫn giữ payload. | Nêu phương pháp và vòng đời purge. |
| “SQL DELETE xóa mọi byte vật lý.” | MVCC, snapshots, replicas có cơ chế khác. | Scope rõ, verify và backup policy. |
| “Delete marker là xóa mọi object version.” | Version cũ có thể còn. | Xem versioning và lifecycle. |
| “CDN purge accepted là edge sạch ngay.” | Propagation và cache khác nhau. | Ghi mức trạng thái, test/đối soát. |
| “Consumer ACK là index đã xóa.” | ACK có thể là nhận message. | Kiểm chứng trạng thái đích. |
| “Timeout nghĩa là job chưa chạy.” | Job có thể đã thực thi nhưng mất phản hồi. | Unknown + reconciliation. |
| “Một người bằng một row.” | Một chủ thể có nhiều tài nguyên và bản sao. | Identity mapping và manifest. |
| “Không thấy trong search nghĩa đã xóa.” | Query có thể sai/thiếu quyền. | Positive control và verification method. |
| “Hash email trong audit là ẩn danh.” | Có thể dò và liên kết. | Giảm metadata, keyed digest khi phù hợp. |
| “Crypto key alias đã xóa là mọi bản không đọc được.” | Key material/copy/plaintext có thể còn. | Key threat model và kiểm chứng. |
| “Certificate of destruction là mọi dữ liệu trên cloud đã hết.” | Chỉ bao phủ tài sản và phương pháp nêu. | Đối chiếu source/backup/vendor riêng. |
| “Xóa ở nguồn là xóa bên nhận.” | Vendor có bản và nghĩa vụ riêng. | Sharing register và attestation. |
| “Legal hold cho một vụ việc nghĩa giữ mọi dữ liệu.” | Hold có phạm vi hẹp. | Scope, quyền, review và release. |
| “Dữ liệu trong backup không liên quan quyền.” | Có thể hồi sinh sau restore. | Restore safeguards và lifecycle. |
| “Audit log bất biến luôn đúng sự thật.” | Producer có thể ghi sai hoặc thiếu nguồn. | Cross-check và correction event. |
| “Case đã đóng là không còn bản nào ở đâu.” | Closure có thể theo scope/exception. | Kết luận giới hạn, có nguồn. |
| “Giữ lại nguyên file để chứng minh đã xóa.” | Tạo bản sao mới của dữ liệu cần xóa. | Evidence tối thiểu và data minimization. |

## 41. Tình huống luyện tập

### Tình huống A — Backend trả thành công, file vẫn còn

API xóa tài khoản báo success nhưng file bài làm còn trong object storage.

**Gợi ý:** Tách trạng thái primary và object. Manifest phải chứa file version, adapter result và kiểm chứng; không ghi all targets verified.

### Tình huống B — Soft delete từ tháng trước

Hệ thống có flag deleted_at nhưng warehouse vẫn dùng dữ liệu để tạo báo cáo marketing.

**Gợi ý:** Soft delete không đủ; cần purpose enforcement, xử lý downstream và kiểm tra quyền sử dụng.

### Tình huống C — Biên nhận vendor mơ hồ

Đối tác gửi thư “xóa dữ liệu theo yêu cầu” nhưng không chỉ rõ lô và backup.

**Gợi ý:** Cần batch ID, phạm vi, phương pháp, thời điểm, hệ thống và ngoại lệ; ghi chính xác mức xác nhận.

### Tình huống D — Thử xóa bằng query sai

Query kiểm chứng trả 0 vì test đang kết nối nhầm database rỗng.

**Gợi ý:** Positive control, nguồn kết nối, tenant và permissions phải được xác minh; thiếu record không đủ.

### Tình huống E — Replay khôi phục hoạt động cũ

Sau xóa, DLQ được replay và record xuất hiện lại ở search.

**Gợi ý:** Tombstone/version, consumer gate, test restore và event replay.

### Tình huống F — Xóa một record nhưng giữ cả người

Hệ thống giữ toàn bộ hoạt động học tập vì chứng chỉ của người đó cần được xác minh.

**Gợi ý:** Giữ hẹp dữ liệu chứng chỉ theo nghĩa vụ, xử lý phần hoạt động không còn mục đích và giới hạn quyền.

### Tình huống G — Crypto-erasure dùng khóa chung

Một khóa mã hóa nhiều tài khoản; hủy khóa có thể làm mất dữ liệu người khác.

**Gợi ý:** Granularity, key architecture và negative test; không dùng crypto-erasure khi gây xóa ngoài scope.

### Tình huống H — Bản sao backup cũ

Bản ghi đã xóa vẫn ở snapshot theo lifecycle và có thể phục hồi.

**Gợi ý:** Đánh giá điều kiện lưu snapshot và restore gate; không nói đã xóa khỏi mọi backup nếu chưa đúng.

### Tình huống I — Chứng từ hủy thiếu một ổ

Danh mục 100 ổ, biên bản chỉ nêu 99.

**Gợi ý:** Chain of custody, trạng thái pending cho asset thiếu, điều tra và hạn chế tuyên bố hoàn tất.

### Tình huống J — Xóa file DSAR nhưng còn metadata

Sau giao bản sao quyền chủ thể, tệp tạm đã xóa, case record còn theo nghĩa vụ riêng.

**Gợi ý:** Đây có thể là kết quả đúng; nêu mục đích và scope còn giữ, không bắt buộc xóa toàn case.

### Tình huống K — Admin sửa evidence

Một quản trị viên sửa log từ partial thành completed mà không có kết quả adapter mới.

**Gợi ý:** Tamper-resistant log, correction event, quyền riêng và kiểm tra nguồn.

### Tình huống L — Model vẫn có dữ liệu liên quan

Xóa prompt và vector nhưng một model checkpoint được huấn luyện từ dữ liệu cũ vẫn tồn tại.

**Gợi ý:** Lineage, model lifecycle, giới hạn machine unlearning và nghĩa vụ thực tế; không hứa xóa khỏi mọi model thiếu căn cứ.

### Tình huống M — Một người tạo tài khoản mới

Retry lệnh xóa cũ dựa vào email và xóa nhầm tài khoản mới cùng địa chỉ.

**Gợi ý:** Generation/resource version, operation scope, identity mapping và idempotency.

### Tình huống N — Quyết định giữ chứng chỉ

Yêu cầu xóa hoạt động được hoàn tất phần lớn, nhưng chứng chỉ hợp lệ vẫn được giữ hạn chế.

**Gợi ý:** Tách case resolution và deletion completion, nêu ngoại lệ, nguồn quyết định và phạm vi.

### Tình huống O — Một hệ thống không có API xóa

Một SaaS chỉ hỗ trợ gửi ticket thủ công, chưa có chứng từ.

**Gợi ý:** Thiết kế owner, workflow xác nhận, SLA theo hợp đồng khi có, trạng thái pending và đánh giá rủi ro/biện pháp thay thế.

### Tình huống P — Dữ liệu người thứ ba trong bài nộp

Bài tập của A chứa thông tin cá nhân của B; A yêu cầu xóa bài.

**Gợi ý:** Xem scope, mục đích và nghĩa vụ, người thứ ba, phân quyền và biện pháp xử lý phù hợp, không chỉ xác định record owner.

## 42. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao HTTP 200 không tự là bằng chứng đã xóa mọi dữ liệu?

*Gợi ý:* Có thể chỉ xác nhận request/adapter, chưa bao phủ downstream và backup.

**Câu 2.** Khác nhau giữa soft delete và physical deletion?

*Gợi ý:* Soft delete thường chỉ đánh dấu/ẩn; physical delete xử lý record/object ở storage nhưng cũng có giới hạn về bản sao.

**Câu 3.** Vì sao một manifest cần data category, purpose và target version?

*Gợi ý:* Để xác định đúng phạm vi, phân biệt các thế hệ dữ liệu và tránh xóa nhầm.

**Câu 4.** Tại sao target absent test nên có positive control?

*Gợi ý:* Để chứng minh query/điểm quan sát có thể tìm record đang tồn tại.

**Câu 5.** Khi adapter timeout, nên đánh dấu failed hay unknown?

*Gợi ý:* Nếu chưa biết đã xử lý hay chưa thì unknown và đối soát.

**Câu 6.** Xóa object ở hệ versioning có tự loại mọi version cũ?

*Gợi ý:* Không; cần hiểu delete marker, version và lifecycle.

**Câu 7.** Xóa dữ liệu nguồn có chắc vendor đã xóa?

*Gợi ý:* Không; cần xác định bên nhận và bằng chứng theo phạm vi/hợp đồng.

**Câu 8.** Khi nào deletion attestation chưa đủ?

*Gợi ý:* Khi không nêu rõ dataset, hệ thống, phương pháp, thời điểm, ngoại lệ hoặc không phù hợp rủi ro.

**Câu 9.** Crypto-erasure cần những điều kiện chính?

*Gợi ý:* Mã hóa đầy đủ, không còn plaintext/key copy, key đúng phạm vi và phương pháp kiểm chứng.

**Câu 10.** Legal hold có buộc giữ mọi dữ liệu của một học viên không?

*Gợi ý:* Không mặc định; hold phải có scope, căn cứ và review.

**Câu 11.** Làm sao ngăn dữ liệu đã xóa tái xuất hiện sau restore?

*Gợi ý:* Restore gate và reapply deletion/restriction state trước khi phục vụ.

**Câu 12.** Vì sao không nên log nguyên giá trị đã xóa?

*Gợi ý:* Tạo bản sao dữ liệu cá nhân mới ở kho audit.

**Câu 13.** Đóng hồ sơ có nghĩa mọi nơi trên thế giới đều không còn bản sao?

*Gợi ý:* Không; đóng theo phạm vi được duyệt và các ngoại lệ/giới hạn có căn cứ.

**Câu 14.** Một operation cũ retry có thể gây lỗi gì khi account mới dùng cùng ID?

*Gợi ý:* Xóa nhầm generation mới ngoài scope.

**Câu 15.** Nếu có một target pending, câu trả lời nào trung thực?

*Gợi ý:* Mô tả phần đã xác minh và nơi chờ, không tuyên bố mọi bản đã xóa.

**Câu 16.** Tại sao bằng chứng xóa phải có thời hạn lưu riêng?

*Gợi ý:* Vì bản thân evidence có thể chứa dữ liệu cá nhân và chỉ nên lưu theo mục đích hợp lệ.

## 43. Checklist triển khai và nghiệm thu

### 43.1. Quyết định và phạm vi

- [ ] Xác định trigger: DSAR, retention, mục đích kết thúc, vendor exit hoặc sự cố.
- [ ] Có kiểm tra quyền, danh tính/thẩm quyền khi cần.
- [ ] Quyết định có căn cứ, người duyệt, loại dữ liệu, mục đích và phạm vi.
- [ ] Không dùng một quy tắc xóa toàn bộ cho dữ liệu nhiều mục đích.
- [ ] Có rà legal hold/ngoại lệ hợp lệ trong scope.
- [ ] Có lựa chọn xóa, hạn chế, archive hẹp hoặc giữ theo điều kiện.
- [ ] Có data inventory/lineage và giới hạn coverage được ghi.
- [ ] Có deletion manifest có version và owner.

### 43.2. Thực thi đa hệ thống

- [ ] Database và replicas có adapter, xác minh transaction và consistency.
- [ ] Object storage có kiểm tra object versions, file tạm và preview.
- [ ] Cache, CDN, search/autocomplete có action/verification phù hợp.
- [ ] Queue, DLQ, CDC và backfill không làm tái tạo record trái điều kiện.
- [ ] Warehouse, notebook, export và BI có scope rõ.
- [ ] AI prompt, embedding, feature, model artifact có đánh giá riêng.
- [ ] Vendor/subprocessor có danh sách, trách nhiệm và attestation theo phạm vi.
- [ ] Backup/DR có lifecycle và restore gate có thể kiểm thử.
- [ ] Thiết bị, ổ lưu và bản giấy có chain of custody khi liên quan.
- [ ] Không nhầm revoked/soft-deleted với physical deletion.

### 43.3. Bằng chứng và độ tin cậy

- [ ] Tách Requested, Accepted, Executed, Verified, Partial và Closed.
- [ ] Event ghi source, time, action, policy/version, manifest và operation ID.
- [ ] Verification method phù hợp từng target và có positive control khi cần.
- [ ] Số lượng record/subject/file không bị đánh đồng.
- [ ] Bằng chứng không chứa raw PII, token hoặc signed URL còn hiệu lực.
- [ ] Audit có phân quyền, integrity, version và correction events.
- [ ] Timeout/unknown không bị chuyển success tự động.
- [ ] Có xác minh đồng bộ/late event và test retry.
- [ ] Vendor ACK nhận yêu cầu khác xác nhận đã xử lý.
- [ ] Chứng từ hủy ghi scope, phương pháp, nguồn và ngoại lệ.
- [ ] Crypto-erasure được kiểm tra key material, plaintext và scope.
- [ ] Mỗi tuyên bố hoàn tất gắn được tới những nguồn hỗ trợ.

### 43.4. Kiểm thử và khôi phục

- [ ] Test data/tenant/subject đều là dữ liệu giả được phép.
- [ ] Positive test xác minh dữ liệu phải giữ vẫn còn.
- [ ] Negative test xác minh dữ liệu phải xóa không còn trong scope đã kiểm tra.
- [ ] Test wrong scope, tenant, field và generation.
- [ ] Test adapter rollback, timeout, partial và message replay.
- [ ] Test object versioning và cache/index invalidation.
- [ ] Test hold/release hold và dữ liệu nhiều mục đích.
- [ ] Test restore backup không tái phục vụ dữ liệu đã xử lý.
- [ ] Test không log payload khi job lỗi.
- [ ] Test closure không cho all-complete khi còn target bắt buộc pending.
- [ ] Có regression test sau thay schema, vendor hoặc service.

### 43.5. Quyền, phản hồi và vận hành

- [ ] DSAR response phân biệt phần xóa, phần giữ và phần chờ xác minh.
- [ ] Có owner và lịch xử lý những target pending/unknown.
- [ ] Có escalation khi vendor không xác nhận hoặc mất inventory.
- [ ] Có runbook khi dữ liệu đã báo xóa vẫn xuất hiện.
- [ ] Có cách xử lý thông tin đã thông báo sai khi cần.
- [ ] Không tuyên bố xóa mọi bản sao nếu không có bằng chứng.
- [ ] Có retention, access và minimization cho chính evidence store.
- [ ] Có KPI về coverage, verified, partial, restore và data resurrection.
- [ ] Đã xác định ranh giới giữa QA kỹ thuật và quyết định pháp lý/chuyên môn.

## 44. Tổng kết

**Bằng chứng hoàn tất việc xóa** không phải một cờ deleted=true, một mã HTTP hoặc một tờ giấy xác nhận độc lập với phạm vi dữ liệu. Nó là **chuỗi bằng chứng có thể đối chiếu** bắt đầu từ **mục đích và quyết định**, đi qua **deletion manifest, hoạt động thực thi từng hệ thống, kiểm chứng, các ngoại lệ được đánh giá và kết luận cuối với giới hạn rõ**.

Một cơ chế đủ tin cậy cần bao phủ **database, tệp và version, cache, search, queue, warehouse, AI, nhà cung cấp, backup, restore và thiết bị khi liên quan**. Nó phải nhận diện **thất bại một phần, timeout, sự kiện đến muộn, dữ liệu tái sinh và legal hold**, đồng thời không xóa dữ liệu còn phải giữ hoặc tạo một kho audit lưu lại toàn bộ nội dung đã xử lý.

Trong học phần **SECURITY_DATA_PROTECTION_PRIVACY**, bằng chứng hoàn tất xóa là một phần của **Privacy by Design trong toàn vòng đời dữ liệu**: giảm thu từ đầu, giới hạn mục đích, minh bạch, quản lý chia sẻ, lưu giữ có thời hạn, thực hiện quyền và xác minh tác động của những thay đổi.

**Kết luận:** Một hệ thống có thể giải trình tốt khi nói rõ **dữ liệu nào đã được xử lý, ở những nơi nào, bằng phương pháp nào, đã kiểm chứng đến mức nào, bản sao/ngoại lệ nào còn được quản trị và vì sao kết luận là đáng tin**, thay vì hứa rằng “mọi dữ liệu đã biến mất vĩnh viễn” khi bằng chứng không đủ.


