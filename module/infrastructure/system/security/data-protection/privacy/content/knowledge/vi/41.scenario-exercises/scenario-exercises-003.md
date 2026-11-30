# Xử lý yêu cầu xóa tài khoản

> **Chương:** Thực hành theo tình huống  
> **Bối cảnh mô-đun:** Bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và quyền của chủ thể dữ liệu đến Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Tình huống: người dùng yêu cầu xóa tài khoản

Một người dùng gửi yêu cầu: **“Tôi không muốn sử dụng dịch vụ nữa. Hãy xóa tài khoản và toàn bộ dữ liệu cá nhân của tôi.”** Đội hỗ trợ có thể thấy hồ sơ trong ứng dụng, nhưng dữ liệu còn tồn tại ở hệ thống đơn hàng, CRM, cổng thanh toán, dịch vụ email, analytics, log, bản sao lưu và nhà cung cấp AI. Một số dữ liệu có thể phải được lưu theo nghĩa vụ pháp lý hoặc để xử lý tranh chấp; số khác chỉ cần giữ trong thời gian ngắn.

Nếu nhân viên chỉ xóa một dòng trong bảng users, hệ thống có thể vẫn gửi email, tiếp tục phân tích lịch sử, giữ embedding chứa nội dung riêng tư hoặc khôi phục dữ liệu từ backup. Nếu xóa tất cả mà không kiểm tra nghĩa vụ lưu giữ, tổ chức có thể làm mất hồ sơ cần thiết cho giao dịch, kế toán hoặc một yêu cầu pháp lý hợp lệ.

**Xử lý yêu cầu xóa tài khoản** là quy trình tiếp nhận, xác minh, đánh giá phạm vi và điều kiện áp dụng, tìm dữ liệu liên quan, thực hiện xóa hoặc biện pháp phù hợp, phối hợp với bên nhận dữ liệu, kiểm chứng kết quả và thông báo cho người yêu cầu.

### Mục tiêu học tập

Sau bài thực hành, người học có thể:

1. Phân biệt đóng tài khoản, ngừng dịch vụ và yêu cầu xóa dữ liệu cá nhân.
2. Tiếp nhận, xác minh danh tính và thẩm quyền của người yêu cầu một cách tương xứng.
3. Xác định đúng người, tài khoản, dữ liệu, mục đích xử lý, hệ thống và bên nhận nằm trong phạm vi.
4. Phân biệt dữ liệu cần xóa, dữ liệu có thể được giữ theo ngoại lệ hợp lệ và dữ liệu cần hạn chế xử lý.
5. Điều phối việc xóa qua database, file, log, cache, backup, analytics, vendor và hệ thống AI.
6. Xử lý queue, bản sao, retry và nguy cơ dữ liệu bị tạo lại sau khi xóa.
7. Kiểm chứng, ghi nhận bằng chứng và phản hồi kết quả rõ ràng.

## 2. Phân biệt các yêu cầu liên quan

Trong hội thoại thường ngày, người dùng có thể dùng “xóa tài khoản”, “xóa dữ liệu”, “ngừng nhận email” hoặc “hủy dịch vụ” như những cách nói tương tự. Về kỹ thuật và pháp lý, đây có thể là các yêu cầu khác nhau.

| Yêu cầu | Điều người dùng có thể mong muốn | Phạm vi cần xử lý |
| --- | --- | --- |
| **Xóa tài khoản** | Không còn tài khoản hoạt động hoặc hồ sơ đăng nhập | Vô hiệu hóa credential, profile, liên kết đăng nhập và dữ liệu gắn tài khoản; đánh giá dữ liệu liên quan riêng. |
| **Xóa dữ liệu cá nhân** | Xóa dữ liệu thuộc phạm vi quyền và điều kiện áp dụng | Xác định dữ liệu trong các hệ thống, bản sao và bên nhận; đánh giá ngoại lệ hợp lệ. |
| **Đóng/hủy dịch vụ** | Dừng cung cấp dịch vụ hoặc giao dịch định kỳ | Dừng subscription, tác vụ, thông báo hoặc quyền sử dụng; không mặc định mọi dữ liệu đã được xóa. |
| **Rút lại sự đồng ý** | Ngừng hoạt động xử lý dựa trên sự đồng ý trong phạm vi áp dụng | Cập nhật trạng thái lựa chọn, dừng thu thập/chia sẻ tương ứng; đánh giá dữ liệu đã xử lý trước đó. |
| **Phản đối xử lý** | Không muốn một hoạt động xử lý tiếp tục | Xác định hoạt động, cơ sở, điều kiện và cách xử lý theo luật áp dụng. |
| **Hạn chế xử lý** | Tạm dừng một số thao tác trong khi làm rõ yêu cầu/tranh chấp | Ngăn sử dụng ngoài phạm vi được phép, bảo toàn dữ liệu cần thiết theo điều kiện. |
| **Xóa khỏi thiết bị** | Xóa ứng dụng hoặc dữ liệu cục bộ | Thực hiện trên thiết bị; không tự động xóa hồ sơ máy chủ hoặc dữ liệu nhà cung cấp. |

Không nên bắt người dùng phải dùng thuật ngữ pháp lý chính xác mới tiếp nhận yêu cầu. Nhân viên cần làm rõ mong muốn theo cách dễ hiểu, ghi nhận phạm vi và đánh giá quyền tương ứng.

Một giao dịch đã hoàn thành có thể phải được lưu theo nghĩa vụ kế toán hoặc giải quyết tranh chấp. Tuy nhiên, việc phải giữ một phần chứng từ không tự cho phép giữ toàn bộ hồ sơ hành vi, lịch sử tìm kiếm, thông tin quảng cáo hoặc dữ liệu không liên quan. Cần phân loại từng mục đích và trường dữ liệu.

Điều kiện thực hiện, ngoại lệ, thời hạn phản hồi và phạm vi người đại diện có thể khác theo quốc gia, loại dịch vụ, loại dữ liệu và vai trò của tổ chức. Bộ phận privacy/pháp lý phải xác nhận quy định hiện hành áp dụng cho từng yêu cầu; không dùng một thời hạn hoặc ngoại lệ giả định như quy tắc chung cho mọi thị trường.

## 3. Quy trình tổng thể

```mermaid
flowchart TD
    A[Tiếp nhận yêu cầu] --> B[Ghi mã yêu cầu và thời điểm nhận]
    B --> C[Xác minh danh tính / thẩm quyền]
    C --> D{Đủ thông tin?}
    D -->|Chưa| E[Liên hệ người yêu cầu]
    E --> C
    D -->|Đủ| F[Xác định phạm vi và dữ liệu]
    F --> G[Đánh giá nghĩa vụ lưu giữ / ngoại lệ]
    G --> H[Lập kế hoạch xóa, hạn chế hoặc giữ]
    H --> I[Điều phối hệ thống nội bộ và bên nhận]
    I --> J[Kiểm chứng và ngăn tái tạo]
    J --> K{Còn phần chưa hoàn tất?}
    K -->|Có| L[Điều tra, escalation, cập nhật]
    L --> J
    K -->|Không| M[Phê duyệt, thông báo và đóng]
```

### Bảy giai đoạn vận hành

1. **Tiếp nhận:** tạo mã yêu cầu, ghi nhận thời điểm và kênh liên hệ.
2. **Xác minh:** xác nhận người gửi hoặc thẩm quyền đại diện mà không thu thêm giấy tờ không cần.
3. **Phân tích phạm vi:** xác định tài khoản, dữ liệu, mục đích và các nơi nhận/lưu.
4. **Đánh giá điều kiện:** xác định phần được xóa, phần cần hạn chế hoặc phần phải lưu theo ngoại lệ đã xác minh.
5. **Thực thi:** điều phối xóa, vô hiệu hóa, gỡ liên kết hoặc hạn chế xử lý.
6. **Kiểm chứng:** xác nhận kết quả, kiểm tra bản sao, queue, backup và khả năng dữ liệu xuất hiện trở lại.
7. **Thông báo và đóng:** phản hồi phạm vi kết quả, ngoại lệ, phần chưa thể hoàn tất và hướng liên hệ.

## 4. Tiếp nhận và ghi nhận yêu cầu

Yêu cầu có thể đến từ nút xóa tài khoản trong ứng dụng, cổng quyền riêng tư, email hoặc biểu mẫu chính thức, tổng đài/chat hỗ trợ, người đại diện được xác minh hoặc cơ quan có thẩm quyền. Quy trình cần nhận diện yêu cầu ngay cả khi người dùng diễn đạt bằng ngôn ngữ thông thường như “hãy gỡ thông tin của tôi” hoặc “tôi muốn xóa hồ sơ của con tôi”.

| Trường | Mục đích | Nguyên tắc |
| --- | --- | --- |
| Request ID | Theo dõi trạng thái | Mã ngẫu nhiên, không đưa tên/email vào ID. |
| Thời điểm nhận | Theo dõi mốc quy trình | Chuẩn hóa thời gian, ghi múi giờ. |
| Kênh nhận | Biết nguồn yêu cầu | Lưu loại kênh, không cần chép toàn bộ hội thoại. |
| Tài khoản/mã tham chiếu | Tìm đúng hồ sơ | Chỉ lưu thông tin cần để đối chiếu, phân quyền chặt. |
| Loại yêu cầu | Xóa tài khoản, xóa dữ liệu, hạn chế, rút lại... | Có thể có nhiều loại. |
| Người yêu cầu/đại diện | Xác định thẩm quyền | Không lưu giấy tờ định danh đầy đủ nếu không cần. |
| Phạm vi ban đầu | Nêu dữ liệu/hệ thống người dùng đề cập | Đánh dấu “chưa xác minh” cho các hệ thống khác. |
| Trạng thái và owner | Điều phối công việc | Có đầu mối rõ ràng; trạng thái không thay thế bằng chứng. |

Xác nhận ban đầu nên cho biết tổ chức đã nhận yêu cầu và mã tham chiếu; có thể cần xác minh thêm; kênh an toàn để trao đổi; cách người dùng liên hệ nếu không nhận được phản hồi. Không hứa “mọi dữ liệu sẽ bị xóa ngay lập tức” trước khi đánh giá phạm vi và điều kiện áp dụng.

## 5. Xác minh danh tính và thẩm quyền

Xác minh nhằm tránh xóa nhầm tài khoản hoặc tiết lộ dữ liệu cho người không có quyền. Tuy nhiên, **xác minh quá mức** có thể khiến người dùng phải cung cấp thêm giấy tờ nhạy cảm, tạo rủi ro mới hoặc cản trở quyền của họ.

| Tình huống | Cách xác minh có thể phù hợp | Điều cần tránh |
| --- | --- | --- |
| Người dùng đang đăng nhập và gửi yêu cầu trong trang cài đặt | Kiểm tra phiên, xác nhận lại bằng cơ chế phù hợp rủi ro | Yêu cầu bản sao giấy tờ trong mọi trường hợp |
| Yêu cầu đến từ email đã đăng ký | Xác minh qua kênh đã liên kết nếu phù hợp | Chỉ dựa vào email người gửi tự nhập |
| Tài khoản có rủi ro chiếm đoạt cao | Xác minh bổ sung đã thiết kế | Thu sinh trắc/giấy tờ không cần thiết |
| Người đại diện yêu cầu xóa dữ liệu trẻ em | Xác minh vai trò và thẩm quyền theo luật/ngữ cảnh | Mặc định mọi người tự nhận là cha mẹ đều có quyền |
| Người dùng không còn truy cập tài khoản | Quy trình hỗ trợ thay thế và đối chiếu dữ liệu đã có | Tạo rào cản không hợp lý |

Với trẻ em hoặc người cần đại diện, cần xem xét quy định về độ tuổi, năng lực tự quyết, thẩm quyền đại diện, quyền riêng tư của chính người có dữ liệu và phạm vi được phép tiết lộ. Không tự động gửi toàn bộ hồ sơ của trẻ cho người lớn chỉ vì họ biết mã tài khoản.

Nếu không thể xác minh ngay, ghi rõ thông tin còn thiếu, lý do và cách hỗ trợ phù hợp. Chỉ yêu cầu phần bổ sung cần thiết; không xóa nhầm trước khi xác định đúng đối tượng yêu cầu.

## 6. Xác định phạm vi dữ liệu

Yêu cầu “xóa tài khoản” không có nghĩa người dùng biết tất cả hệ thống đã lưu dữ liệu. Tổ chức phải dùng **data inventory, data lineage, sơ đồ tích hợp và quan hệ định danh** để tìm các bản ghi liên quan.

| Nhóm hệ thống | Ví dụ dữ liệu | Hành động cần xem xét |
| --- | --- | --- |
| Identity/authentication | Email đăng nhập, password hash, MFA, OAuth link, session, recovery token | Vô hiệu hóa credential/session và xử lý định danh theo quy trình. |
| Profile/application DB | Tên, địa chỉ, tùy chọn, hồ sơ cá nhân | Xóa trường/bản ghi thuộc phạm vi; kiểm tra quan hệ và bảng phụ. |
| Transactional DB | Đơn hàng, hóa đơn, hợp đồng, giao dịch | Phân biệt trường cần xóa với hồ sơ phải giữ có căn cứ. |
| File/object storage | Ảnh đại diện, file tải lên, bản scan, tệp chat | Tìm theo owner/object ID; xử lý version và metadata. |
| Search/cache | Search index, Redis, CDN, cache ứng dụng | Invalidate và xóa chỉ mục/bản sao phù hợp. |
| Analytics/advertising | Event, ID thiết bị, cookie, audience, profile suy luận | Dừng event mới, xóa/loại trừ theo phạm vi và điều kiện. |
| Support/CRM | Ticket, hội thoại, ghi chú, bản export | Xóa/làm sạch dữ liệu không cần giữ; giới hạn phần phải giữ. |
| Logging/monitoring | IP, request ID, trace, crash report, prompt log | Áp dụng retention, redaction, xóa hoặc hạn chế. |
| AI/ML/RAG | Dataset, embedding, vector, prompt/response, model feedback | Tìm lineage và đánh giá từng asset. |
| Queue/job | Event đang chờ, retry, DLQ, batch export | Hủy hoặc lọc để không tái tạo dữ liệu. |
| Backup/archive | Snapshot, bản sao lưu, bản lưu dài hạn | Thực hiện quy trình xóa/ghi đè hoặc hạn chế; không giả định đã biến mất. |
| Nhà cung cấp | Email, SMS, thanh toán, giao vận, cloud, AI, analytics | Gửi yêu cầu theo đầu mối/API và xác minh phản hồi. |

Một người có thể có nhiều tài khoản đăng nhập, ID khách hàng, ID thiết bị, ID giao dịch, hồ sơ hỗ trợ và liên kết với người đại diện. Cần dùng dữ liệu định danh nội bộ và quan hệ đã được kiểm tra để tìm đúng phạm vi. Xóa email đăng nhập nhưng giữ cookie ID gắn với hồ sơ có thể khiến hệ thống tiếp tục liên kết hành vi. Ngược lại, xóa mọi giao dịch có cùng địa chỉ giao hàng có thể ảnh hưởng thành viên khác trong gia đình.

```mermaid
flowchart LR
    A[Account ID] --> B[Profile DB]
    A --> C[Orders / invoices]
    A --> D[Support / CRM]
    A --> E[Analytics IDs]
    A --> F[Uploaded files]
    E --> G[Analytics vendor]
    C --> H[Payment provider]
    C --> I[Delivery provider]
    D --> J[Support SaaS]
    A --> K[AI prompts / embeddings]
    B --> L[Search / cache / replicas]
```

Mỗi liên kết phải chỉ ra khóa nối, độ tin cậy, mục đích và phạm vi. Không chạy truy vấn xóa hàng loạt theo tên hoặc email gần giống mà chưa kiểm tra quan hệ.

## 7. Phân loại dữ liệu: xóa, hạn chế hay giữ có căn cứ?

| Phân loại | Tình huống | Hành động điển hình |
| --- | --- | --- |
| Xóa được theo yêu cầu | Profile, ảnh đại diện, dữ liệu tùy chọn không còn mục đích | Xóa trong hệ thống và bản sao thuộc phạm vi; xác minh kết quả. |
| Ngừng xử lý và xóa theo lịch | Dữ liệu trong queue hoặc bản sao kỹ thuật cần xử lý có kiểm soát | Chặn xử lý mới, điều phối job xóa/ghi đè theo quy trình. |
| Hạn chế truy cập/xử lý | Dữ liệu cần giữ trong thời gian xác minh nghĩa vụ/tranh chấp | Cô lập, gắn trạng thái hạn chế, chỉ cho phép mục đích được phép. |
| Giữ có căn cứ hợp lệ | Chứng từ giao dịch/kế toán phải lưu theo quy định | Giữ đúng trường và thời hạn; giới hạn mục đích/truy cập. |
| Dữ liệu của bên thứ ba | Tin nhắn/giao dịch có cả người gửi và người nhận | Đánh giá quyền các bên; xóa/làm sạch phần thuộc người yêu cầu nếu có thể. |
| Không tìm thấy dữ liệu | Không có bản ghi sau kiểm tra hợp lý | Ghi phạm vi/phương pháp tra cứu; không tuyên bố đã xóa mọi nơi. |
| Chưa thể kết luận | Inventory thiếu hoặc vendor chưa phản hồi | Mở việc tiếp theo, nêu khoảng trống và escalation. |

### 7.1. Ngoại lệ lưu giữ phải cụ thể

Một phần dữ liệu có thể phải được giữ để tuân thủ nghĩa vụ pháp lý, bảo vệ quyền lợi hợp pháp, giải quyết tranh chấp hoặc căn cứ khác được pháp luật áp dụng cho phép. Cần xác định loại dữ liệu, căn cứ, người xác nhận, mục đích sử dụng trong thời gian giữ, thời hạn hoặc sự kiện kết thúc, ai được truy cập và liệu có thể xóa phần không liên quan hay không.

Không chấp nhận lý do chung chung như “công ty có thể cần trong tương lai” hoặc “backup luôn phải giữ”. Ngoại lệ cho một nhóm trường không kéo theo quyền giữ toàn bộ tài khoản.

### 7.2. Hạn chế xử lý trong thời gian giữ

Nếu dữ liệu cần giữ, có thể cần chặn marketing, profiling, cá nhân hóa, hiển thị cho nhân viên không có nhiệm vụ, đồng bộ sang analytics/AI hoặc chia sẻ tiếp. Hạn chế cần được thực thi tại API, worker, search và quyền người dùng; chỉ đặt cờ trong giao diện là chưa đủ.

## 8. Thực hiện xóa ở hệ thống nội bộ

### Thứ tự xử lý tham khảo

1. Đặt trạng thái yêu cầu đang xử lý và khóa các luồng tạo dữ liệu mới thuộc mục đích cần dừng.
2. Thu hồi session, refresh token, API token người dùng và liên kết đăng nhập theo thiết kế.
3. Hủy subscription/tác vụ định kỳ và thông báo không còn cần thiết.
4. Xác định bản ghi được xóa ngay, bản ghi phải hạn chế và bản ghi cần giữ.
5. Xóa hoặc ẩn danh phù hợp ở database, object storage, search index, cache và kho phân tích.
6. Xử lý queue, retry và job đang chạy để dữ liệu không được tạo lại.
7. Điều phối yêu cầu tới bên nhận và nhà cung cấp.
8. Kiểm tra backup/archive và retention theo chính sách.
9. Đối chiếu dữ liệu còn lại, ngoại lệ và bằng chứng.

### 8.1. Xóa vật lý, xóa logic và ẩn danh

| Cơ chế | Ý nghĩa | Cần kiểm tra |
| --- | --- | --- |
| Physical deletion | Gỡ dữ liệu khỏi nơi lưu hoạt động | Replica, backup, snapshot và bản sao |
| Logical deletion/tombstone | Đánh dấu bản ghi đã xóa hoặc không còn hoạt động | Tác vụ khác có bỏ qua tombstone và đọc lại dữ liệu cũ không? |
| Access revocation | Thu hồi credential hoặc quyền truy cập | Còn token, cache, session hoặc API key hoạt động không? |
| De-linking | Gỡ ánh xạ định danh với dữ liệu còn được giữ | Có thể liên kết lại bằng khóa hoặc dữ liệu phụ trợ không? |
| Anonymization | Xử lý để cá nhân không còn nhận diện được theo tiêu chí áp dụng | Rủi ro tái định danh qua nhóm nhỏ/nguồn ngoài |

Ẩn danh hóa không tự động tương đương xóa nếu vẫn có thể liên kết lại. Pseudonymization chỉ giảm định danh trực tiếp; bảng mapping hoặc khóa liên kết vẫn cần bảo vệ.

### 8.2. Pseudocode điều phối

```text
function processDeletionRequest(request):
    require request.status == VERIFIED
    setRequestStatus(request.id, EXECUTING)
    account = resolveAccount(request.subjectRef)
    pauseOptionalProcessing(account)
    revokeSessionsAndCredentials(account)
    cancelRecurringJobs(account)
    inventory = discoverRelatedAssets(account)
    decisions = assessEachAsset(inventory, request, legalReview)
    for asset in decisions:
        if asset.action == DELETE:
            enqueueDeletion(asset.reference, request.id)
        else if asset.action == RESTRICT:
            enforceRestrictedAccess(asset.reference)
        else if asset.action == RETAIN:
            recordRetentionBasis(asset.reference, asset.basis, asset.reviewDate)
        else:
            createInvestigationTask(asset.reference)
    sendDeletionInstructionsToApprovedRecipients(request, decisions)
    verifyInternalDeletion(request.id)
    verifyRecipientResponses(request.id)
    verifyNoRecreation(request.id)
    finalizeOnlyWhenEvidenceIsSufficient(request.id)
```

Đây là pseudocode mô tả quy trình, không phải chương trình có thể chạy trực tiếp. Trong hệ thống thật phải kiểm tra trạng thái, chống xử lý trùng, phân quyền, giao dịch từng phần, retry, audit, điều kiện pháp lý và khả năng phục hồi. Không nên có một hàm xóa mọi bảng theo user ID mà không đánh giá từng loại dữ liệu.

## 9. Queue, job và nguy cơ dữ liệu bị tạo lại

Một lỗi thường gặp là xóa dữ liệu trong database nhưng worker đang chờ vẫn ghi lại hồ sơ. Email marketing có thể nằm trong queue; batch analytics chạy ban đêm có thể tái nhập event; webhook giao dịch có thể gửi lại hồ sơ vào CRM; job đồng bộ có thể ghi đè trạng thái xóa; backup restore có thể phát sinh lại bản ghi.

### Kiểm soát chống tái tạo

1. Gắn deletion state hoặc suppression marker có phạm vi và thời gian phù hợp.
2. Worker kiểm tra trạng thái mới nhất trước khi gửi/ghi, không chỉ lúc enqueue.
3. Hủy hoặc lọc event thuộc mục đích đã dừng.
4. Dùng idempotency key để không xử lý yêu cầu xóa nhiều lần gây trạng thái sai.
5. Đồng bộ trạng thái xóa với CRM, analytics, vendor và hệ thống nhận.
6. Khi restore backup, đối soát deletion/tombstone trước khi mở hệ thống.
7. Kiểm thử retry, dead-letter queue, delayed event và xử lý ngoài thứ tự.

Một nhà cung cấp có thể gửi dữ liệu cũ sau khi tổ chức đã xóa tài khoản. Hệ thống cần biết event thuộc người/tài khoản nào, thuộc mục đích gì và trạng thái yêu cầu tại thời điểm xử lý. Nếu không thể xác định chính xác, cần cách ly và điều tra thay vì nhập thẳng vào kho hoạt động.

## 10. Xóa dữ liệu ở nhà cung cấp và bên nhận

Nếu tổ chức đã chia sẻ dữ liệu cho bên xử lý hoặc bên nhận khác, việc xử lý yêu cầu có thể cần điều phối các bên đó theo luật, hợp đồng và vai trò thực tế.

| Bên nhận | Loại dữ liệu có thể nhận | Hành động |
| --- | --- | --- |
| Email/SMS provider | Địa chỉ liên hệ, template, trạng thái gửi | Dừng gửi mới, tìm/xóa dữ liệu theo cơ chế hỗ trợ. |
| Payment provider | Mã giao dịch, thông tin thanh toán token hóa | Xác định bản ghi phải giữ theo nghĩa vụ; hạn chế mục đích khác. |
| Delivery provider | Người nhận, địa chỉ giao, trạng thái đơn | Xử lý dữ liệu hoàn tất và bản sao theo điều kiện. |
| Analytics provider | Event, ID thiết bị, phân nhóm | Dừng tracking, xóa/loại trừ theo API/hợp đồng. |
| CRM/support SaaS | Ticket, hội thoại, ghi chú | Xóa/làm sạch trường thuộc phạm vi; giới hạn phần phải giữ. |
| Cloud/backup provider | File, snapshot, bản sao | Thực hiện lifecycle và retention theo kiến trúc/thỏa thuận. |
| AI/model provider | Prompt, file, vector, feedback | Xóa theo phạm vi hỗ trợ; xác minh log, retention, training use và model artifact. |

Yêu cầu xóa cho vendor nên có mã tham chiếu, mã tài khoản/vendor ID, phạm vi dữ liệu, hành động đề nghị, căn cứ/thỏa thuận phù hợp, kênh gửi được xác thực, thời điểm, owner, thời hạn phản hồi theo quy định/thỏa thuận và cách nhận bằng chứng. Không gửi toàn bộ hồ sơ khách hàng cho nhà cung cấp chỉ để hỏi họ có dữ liệu hay không.

Phản hồi API có thể chỉ cho biết yêu cầu đã được tiếp nhận. Cần phân biệt accepted/queued, processing, completed, partially completed và rejected/failed. Đối chiếu phạm vi xác nhận, sản phẩm, log, backup và dữ liệu dùng cho mục đích riêng của nhà cung cấp.

## 11. Backup, archive và thời hạn lưu giữ

Backup thường không được thiết kế để xóa từng người dùng ngay lập tức. Điều này không có nghĩa có thể bỏ qua yêu cầu; phải xác định quy trình thực tế và cách ngăn dữ liệu đã xóa quay lại môi trường hoạt động.

- **TTL/rotation:** bản backup hết hạn và bị ghi đè theo chu kỳ được xác định.
- **Deletion ledger/tombstone:** khi khôi phục, đối chiếu yêu cầu xóa và áp dụng lại trước khi mở hệ thống.
- **Selective purge:** nếu nền tảng hỗ trợ xóa đối tượng cụ thể trong archive, dùng quy trình đã kiểm chứng.
- **Crypto-erasure:** trong kiến trúc phù hợp, hủy khóa riêng cho đối tượng/nhóm dữ liệu; đánh giá khóa dùng chung, bản sao khóa và khả năng khôi phục.
- **Restore isolation:** khôi phục vào môi trường cách ly; chạy đối soát trước khi phục vụ.

Nếu dữ liệu trong backup phải chờ chu kỳ hết hạn, hồ sơ yêu cầu cần ghi loại bản sao, lý do, căn cứ/quy trình, thời hạn hoặc điều kiện kết thúc giữ, biện pháp ngăn truy cập/sử dụng, quy tắc đối soát khi restore và người chịu trách nhiệm. Không tuyên bố crypto-erasure bảo đảm xóa nếu khóa dùng chung hoặc có bản sao khóa/plaintext ở nơi khác.

## 12. Dữ liệu AI/ML, embedding và dữ liệu suy luận

Nếu tài khoản từng dùng trợ lý AI, dữ liệu có thể xuất hiện trong prompt log, file tải lên, vector store, bộ nhớ hội thoại, feedback, dataset hoặc model checkpoint. Xóa account ở CRM không tự xóa những dữ liệu đó.

| Thành phần | Hành động cần đánh giá |
| --- | --- |
| Prompt/response log | Tìm theo mã tham chiếu, xóa hoặc hạn chế; kiểm tra vendor log. |
| Conversation history | Xóa nội dung và bản sao trong cache/export nếu thuộc phạm vi. |
| RAG chunks/vector | Tìm document/chunk lineage, xóa index và cache tương ứng. |
| Embedding | Xác định nguồn và phiên bản; không mặc định vector là vô danh. |
| Dataset đã dùng | Tìm dataset revision, đánh giá loại bản ghi khỏi lần huấn luyện sau. |
| Model checkpoint | Đánh giá ảnh hưởng, khả năng unlearning hoặc huấn luyện lại. |
| Output/feedback | Tìm dữ liệu phái sinh, nhãn và phản hồi gắn tài khoản. |

Machine unlearning nhằm loại bỏ hoặc giảm ảnh hưởng của dữ liệu cụ thể trong một số mô hình. Khả năng thực hiện phụ thuộc kiến trúc, quy trình huấn luyện, checkpoint, dữ liệu và phương pháp kiểm chứng. Không được hứa “xóa một dòng trong training data sẽ tự xóa khỏi model”. Nếu không thể xóa chọn lọc, cần đội ML, privacy và pháp lý đánh giá phương án phù hợp như ngừng sử dụng checkpoint bị ảnh hưởng, huấn luyện lại hoặc phương pháp unlearning đã kiểm chứng.

## 13. Dữ liệu của người thứ ba và dữ liệu chung

Một tài khoản có thể chứa thông tin của người khác: người nhận quà, người trong ảnh, người được nhắc trong hội thoại, thành viên gia đình hoặc người cùng giao dịch. Yêu cầu xóa của một chủ thể không mặc nhiên cho phép xóa dữ liệu thuộc người khác hoặc tiết lộ cho người yêu cầu.

Ví dụ: người dùng xóa tài khoản mua hàng có đơn giao cho người thân; người dùng xóa tài khoản chat có tin nhắn chứa thông tin người khác; cha mẹ yêu cầu xóa tài khoản của trẻ; người dùng yêu cầu xóa đánh giá công khai có nhắc tên nhân viên. Mỗi tình huống cần tách dữ liệu của các bên và đánh giá quyền, nghĩa vụ cũng như phạm vi có thể xóa.

Nếu dữ liệu liên quan vụ việc đang được điều tra hoặc có nghĩa vụ bảo toàn hợp lệ, phải đánh giá xung đột giữa quyền xóa và yêu cầu bảo toàn. Không tự giữ toàn bộ hồ sơ vô thời hạn; xác định phần cần thiết, hạn chế truy cập và thời hạn review.

## 14. Thông báo kết quả cho người yêu cầu

Phản hồi cuối nên trung thực, dễ hiểu và phân biệt rõ phần đã hoàn tất, phần không tìm thấy và phần được giữ hoặc đang chờ xử lý có căn cứ.

1. Mã yêu cầu và thời điểm xử lý.
2. Xác nhận tài khoản đã bị vô hiệu hóa/đóng hoặc xóa theo phạm vi nào.
3. Nhóm dữ liệu đã xóa và các hệ thống/bên nhận đã được xử lý trong phạm vi có thể nêu.
4. Dữ liệu còn được giữ: nhóm dữ liệu, lý do chung, mục đích và thời hạn/điều kiện review nếu có thể thông báo.
5. Phần chưa hoàn tất hoặc đang chờ vendor/backup, lý do và bước tiếp theo.
6. Hướng liên hệ, yêu cầu xem xét lại hoặc khiếu nại theo quy định.

### Mẫu thông báo giả lập

```text
Tiêu đề: Cập nhật yêu cầu xóa tài khoản [mã yêu cầu]

Xin chào,

Chúng tôi đã xử lý yêu cầu xóa tài khoản của bạn.

Tài khoản truy cập đã được vô hiệu hóa. Dữ liệu hồ sơ và các dữ liệu
tùy chọn không còn cần cho mục đích dịch vụ đã được đưa vào quy trình
xóa theo phạm vi đã xác định. Các bên nhận dữ liệu liên quan đã được
gửi yêu cầu xử lý tương ứng.

Một số chứng từ giao dịch có thể cần được giữ trong thời hạn theo
nghĩa vụ áp dụng. Những dữ liệu này được giới hạn truy cập và chỉ sử
dụng cho mục đích lưu giữ hợp lệ. Một số bản sao lưu sẽ được xử lý
theo chu kỳ lưu giữ và cơ chế đối soát khi khôi phục.

Nếu bạn cần làm rõ phạm vi xử lý hoặc muốn yêu cầu xem xét lại,
hãy sử dụng kênh hỗ trợ quyền riêng tư được công bố trong dịch vụ.

Trân trọng,
Bộ phận hỗ trợ quyền riêng tư
```

Mẫu trên chỉ dùng khi đúng với trạng thái thực tế. Không gửi thông báo rằng vendor đã hoàn tất nếu mới chỉ gửi yêu cầu; thay nội dung bằng trạng thái chính xác và mốc cập nhật tiếp theo.

## 15. Bằng chứng và hồ sơ kiểm toán

| Bằng chứng | Nội dung |
| --- | --- |
| Request record | Mã yêu cầu, thời điểm, loại yêu cầu, trạng thái và owner |
| Verification record | Phương pháp xác minh, kết quả, phạm vi tối thiểu; tránh lưu giấy tờ thô nếu không cần |
| Scope assessment | Hệ thống, loại dữ liệu, quan hệ định danh và bên nhận đã kiểm tra |
| Retention decision | Nhóm dữ liệu được giữ, căn cứ, hạn review và người phê duyệt |
| Execution log | ID job, hệ thống, số lượng trạng thái xử lý, thời gian; không log giá trị nhạy cảm |
| Vendor confirmation | Mã yêu cầu, trạng thái, phạm vi và ngoại lệ được xác nhận |
| Verification | Kết quả truy vấn/test trong phạm vi hoạt động đã kiểm tra |
| Exception record | Bản sao hoặc mục dữ liệu còn giữ, lý do và biện pháp giới hạn |
| Communication | Phiên bản phản hồi, thời điểm gửi và kênh |

“Delete API trả 200” chỉ chứng minh endpoint phản hồi, không tự chứng minh toàn bộ bản sao đã xóa. “Không tìm thấy trong database chính” không chứng minh dữ liệu không còn ở log, cache, vendor hoặc backup. “Tài khoản đăng nhập không được nữa” không chứng minh dữ liệu cá nhân đã được xóa.

Hồ sơ DSAR có thể chứa thông tin định danh và trao đổi riêng tư. Cần phân quyền, không đưa giấy tờ xác minh vào chat/ticket rộng quyền, dùng mã tham chiếu, đặt retention và có cách thực hiện quyền đối với chính hồ sơ yêu cầu theo điều kiện áp dụng.

## 16. Tình huống khó và cách xử lý

| Tình huống | Cách phân tích | Hướng xử lý |
| --- | --- | --- |
| Người dùng không còn quyền truy cập email đăng ký | Cần xác minh thay thế tương xứng | Quy trình hỗ trợ có kiểm tra, không yêu cầu giấy tờ quá mức |
| Có đơn hàng đang giao | Xóa tài khoản có thể ảnh hưởng giao dịch | Phân biệt đóng dịch vụ, hoàn tất/hủy đơn, giữ dữ liệu tối thiểu |
| Có tranh chấp hoặc legal hold | Có thể có nghĩa vụ bảo toàn một phần dữ liệu | Privacy/legal xác định phạm vi, thời hạn và hạn chế sử dụng |
| Backup theo chu kỳ | Không hỗ trợ xóa từng đối tượng ngay | Ghi ngoại lệ, hạn chế truy cập, TTL/rotation và tombstone |
| Vendor chưa phản hồi | Chưa đủ bằng chứng xóa ở bên nhận | Escalate theo SLA/hợp đồng, cập nhật trạng thái |
| Queue còn event | Dữ liệu có thể được tạo lại hoặc gửi sau xóa | Chặn worker, lọc sự kiện, đối soát và test retry |
| Tài khoản liên kết SSO | Bản ghi có thể do tổ chức khác quản lý | Xác định vai trò/nguồn dữ liệu; điều phối đúng bên |
| Người đại diện yêu cầu xóa hồ sơ trẻ | Cần xác minh quyền và lợi ích của trẻ | Đánh giá theo pháp luật/ngữ cảnh |
| Chỉ muốn ngừng marketing | Có thể không yêu cầu xóa toàn tài khoản | Thực hiện opt-out đúng mục đích |
| Dữ liệu đã vào model checkpoint | Không thể xóa như một row | Đánh giá lineage, unlearning/retraining |
| Có dữ liệu người khác trong hội thoại | Quyền nhiều bên có thể xung đột | Tách nội dung, xóa/làm sạch phần thuộc phạm vi |
| Yêu cầu lặp nhiều lần | Có thể tạo công việc trùng/mâu thuẫn | Idempotency, liên kết request và cập nhật cùng hồ sơ |

## 17. Trạng thái xử lý yêu cầu

```mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Verifying
    Verifying --> NeedMoreInfo
    NeedMoreInfo --> Verifying
    Verifying --> Scoped
    Scoped --> LegalReview
    LegalReview --> ApprovedForExecution
    LegalReview --> PartialRetention
    LegalReview --> RejectedWithReason
    PartialRetention --> ApprovedForExecution
    ApprovedForExecution --> Executing
    Executing --> Verification
    Verification --> Executing: retry / incomplete
    Verification --> ReadyToNotify
    ReadyToNotify --> Completed
    RejectedWithReason --> Closed
    Completed --> [*]
    Closed --> [*]
```

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
| --- | --- | --- |
| Received | Đã nhận yêu cầu | Có Request ID và mốc thời gian |
| Verifying | Xác minh người gửi/thẩm quyền | Hoàn tất kiểm tra tương xứng |
| NeedMoreInfo | Thiếu thông tin cần thiết | Có yêu cầu bổ sung và lý do |
| Scoped | Đã xác định phạm vi dữ liệu/hệ thống | Có data map và danh sách bên nhận |
| LegalReview | Đánh giá ngoại lệ/căn cứ | Có quyết định được ghi nhận |
| Executing | Đang xóa/hạn chế/điều phối | Job và owner đã xác định |
| Verification | Kiểm chứng sau thực thi | Có kết quả từng nơi và ngoại lệ |
| ReadyToNotify | Đã đủ cơ sở phản hồi | Nội dung phản hồi được rà soát |
| Completed | Đã đóng theo phạm vi và nghĩa vụ áp dụng | Có bằng chứng và thông báo |
| Closed | Đóng với lý do khác, ví dụ không đủ thẩm quyền | Lý do và quyền xem xét được ghi nhận |

Không chuyển Completed chỉ vì xóa profile thành công. Trạng thái phải phản ánh đúng phạm vi, các bên liên quan và ngoại lệ còn lại.

## 18. Bài tập tình huống tổng hợp

### Tình huống A — Tài khoản thương mại điện tử

Người dùng đang đăng nhập gửi yêu cầu xóa tài khoản. Hồ sơ có tên, email, địa chỉ, lịch sử đơn hàng, hóa đơn, ticket hỗ trợ và cookie analytics. Một đơn hàng đang được hoàn tiền. Dữ liệu thanh toán được lưu bởi nhà cung cấp; một số log chứa mã người dùng và địa chỉ IP. Hệ thống backup được giữ theo chu kỳ.

**Câu hỏi:** Những bước xác minh nào phù hợp? Phần dữ liệu nào có thể xóa ngay, phần nào cần đánh giá thêm? Cần gửi yêu cầu đến nhà cung cấp nào? Làm thế nào ngăn email marketing hoặc event analytics tiếp tục chạy? Bằng chứng nào cần có trước khi thông báo hoàn tất?

**Gợi ý giải:** Xác minh phiên và bước xác nhận phù hợp; không mặc định cần giấy tờ tùy thân. Tắt đăng nhập, session, tracking và marketing mới; xác định trạng thái hoàn tiền và nghĩa vụ giữ chứng từ. Xóa profile, dữ liệu tùy chọn và dữ liệu không còn mục đích; đánh giá riêng hóa đơn, giao dịch, log và ticket. Điều phối payment, email, analytics và support theo ID tham chiếu tối thiểu. Kiểm tra queue, retry, cache, vendor response và backup/tombstone; phản hồi rõ dữ liệu đã xóa và dữ liệu còn giữ có căn cứ.

### Tình huống B — Tài khoản học tập của trẻ

Người đại diện yêu cầu xóa tài khoản của học sinh. Dữ liệu gồm hồ sơ học tập, bài làm, ảnh bài tập, ghi chú giáo viên, email người đại diện, lịch sử AI tutor và embedding của tài liệu. Nhà trường cũng lưu một số hồ sơ theo quy định riêng.

**Câu hỏi:** Cần xác minh gì về người đại diện và quyền của trẻ? Có thể xóa tất cả dữ liệu trong một giao dịch không? Cần kiểm tra những lớp dữ liệu AI nào? Làm sao tách dữ liệu phải lưu của nhà trường khỏi dữ liệu tùy chọn? Thông báo kết quả cần nêu gì?

**Gợi ý giải:** Xác định quy định độ tuổi, quan hệ/ủy quyền, quyền của trẻ và phạm vi nhà trường quản lý. Phân biệt hồ sơ cần lưu theo nghĩa vụ, dữ liệu ứng dụng tùy chọn và dữ liệu bên thứ ba. Tìm prompt/response, log, feedback, vector/chunk/index, dataset và checkpoint; đánh giá theo khả năng kỹ thuật và nghĩa vụ. Hạn chế truy cập phần lưu bắt buộc; không dùng cho marketing, profiling hoặc huấn luyện ngoài mục đích được phép. Thông báo phạm vi đã xóa, phần còn lưu và lý do chung, thời hạn/điều kiện review và đầu mối liên hệ.

### Tình huống C — Vendor không xác nhận xóa

Tổ chức đã xóa tài khoản trong hệ thống chính nhưng vendor analytics không cung cấp API xóa theo người dùng. Hợp đồng chỉ nói vendor có retention tiêu chuẩn; không có bằng chứng về cách xóa individual record.

**Câu hỏi:** Có thể đánh dấu yêu cầu hoàn tất không? Cần làm gì với luồng gửi dữ liệu mới? Cần xin vendor bằng chứng nào? Khi nào phải escalation hoặc thay đổi kiến trúc?

**Gợi ý giải:** Không tuyên bố đã xóa hoàn toàn ở bên nhận nếu chưa biết phạm vi và trạng thái. Dừng event mới hoặc loại ID khỏi luồng tương ứng; kiểm tra cookie/device ID/server-side event. Yêu cầu vendor giải thích khả năng tìm/xóa/ẩn danh, retention, backup, subprocessors và ngoại lệ. Escalate privacy/legal/vendor owner theo nghĩa vụ và hợp đồng; đánh giá giới hạn lưu, biện pháp hạn chế hoặc thay vendor nếu không đáp ứng. Thông báo trung thực về phần đã hoàn tất và phần còn chờ/ngoại lệ.

## 19. Bài tập thực hành: lập kế hoạch và kiểm chứng xóa

Một người dùng đã xác minh yêu cầu xóa tài khoản. Inventory cho thấy dữ liệu ở identity DB, profile DB, CRM, object storage, queue, analytics vendor và backup. Một số giao dịch còn trong thời hạn cần lưu theo xác nhận của pháp chế. Có một file tải lên và một event analytics đang chờ gửi.

### Nhiệm vụ

1. Viết danh sách việc theo thứ tự, chỉ rõ owner.
2. Phân loại từng hệ thống thành DELETE, RESTRICT, RETAIN hoặc INVESTIGATE.
3. Nêu cách xử lý queue và ngăn dữ liệu tái tạo.
4. Viết tiêu chí pass/fail cho xác minh end-to-end.
5. Viết bản phản hồi cuối cho người dùng với ngoại lệ lưu giữ hợp lệ.

### Mẫu kế hoạch xử lý

| Hệ thống | Quyết định | Owner | Bằng chứng cần có |
| --- | --- | --- | --- |
| Identity DB | DELETE/REVOKE | Identity team | Credential/session không còn hiệu lực; bản ghi thuộc phạm vi được xử lý |
| Profile DB | DELETE | Product data owner | Truy vấn kiểm tra theo mã tham chiếu và trạng thái |
| CRM | DELETE hoặc RESTRICT phần phải lưu | Support/CRM owner | Phản hồi API, kết quả kiểm tra bản sao |
| Object storage | DELETE | Storage owner | Kiểm tra object/version/metadata |
| Queue | CANCEL/FILTER | Platform team | Không còn event gửi sau yêu cầu; retry được chặn |
| Analytics vendor | DELETE/OPT-OUT theo phạm vi | Vendor owner | Request ID, phản hồi và xác minh vendor |
| Backup | RETAIN theo TTL + suppression | Infrastructure owner | Retention config, deletion ledger, restore test |
| Giao dịch phải lưu | RESTRICT/RETAIN | Finance + Legal | Căn cứ, trường giữ, thời hạn, quyền truy cập |

### Tiêu chí xác minh

- Tài khoản không còn đăng nhập được; session/token liên quan đã bị thu hồi.
- Không còn dữ liệu profile thuộc phạm vi trong kho hoạt động và index/cache đã xác định.
- File tải lên cùng version/metadata thuộc phạm vi đã được xử lý.
- Event đang chờ bị hủy/lọc; worker retry không gửi lại.
- Analytics vendor có phản hồi có phạm vi rõ hoặc yêu cầu được theo dõi như việc chưa hoàn tất.
- Phần giao dịch phải giữ có căn cứ, được giới hạn truy cập và không dùng cho mục đích khác.
- Backup được xử lý theo chính sách, có cơ chế suppression khi restore.
- Bằng chứng không chứa nội dung cá nhân thô không cần thiết.

**Điều kiện fail:** còn credential hoạt động, bản ghi tùy chọn vẫn hiển thị, queue gửi lại dữ liệu, vendor chưa được điều phối, ngoại lệ lưu giữ không có căn cứ hoặc trạng thái completed không phản ánh phần còn tồn tại.

## 20. Checklist xử lý yêu cầu xóa tài khoản

- [ ] Đã ghi mã yêu cầu, thời điểm nhận, kênh và owner.
- [ ] Đã hiểu mong muốn: xóa tài khoản, xóa dữ liệu, hủy dịch vụ, rút lại lựa chọn hay nhiều yêu cầu.
- [ ] Đã xác minh danh tính/thẩm quyền tương xứng, không thu giấy tờ không cần thiết.
- [ ] Đã xem xét trẻ em, người đại diện, dữ liệu người thứ ba và quyền của các bên.
- [ ] Đã xác định mục đích, cơ sở và quy định áp dụng cho yêu cầu.
- [ ] Đã tra data inventory, lineage, hệ thống, file, log, queue, backup và bên nhận.
- [ ] Đã phân loại mỗi nhóm dữ liệu: xóa, hạn chế, giữ có căn cứ hoặc cần điều tra.
- [ ] Ngoại lệ lưu giữ có căn cứ cụ thể, phạm vi, owner, thời hạn và quyền truy cập.
- [ ] Đã dừng hoạt động xử lý mới thuộc phạm vi cần dừng và thu hồi credential/session.
- [ ] Đã xóa hoặc hạn chế ở hệ thống nội bộ, object storage, search, cache và analytics.
- [ ] Đã xử lý queue, retry, webhook, job và quy trình restore để ngăn dữ liệu tái tạo.
- [ ] Đã gửi và theo dõi yêu cầu tới nhà cung cấp/bên nhận theo vai trò và thỏa thuận.
- [ ] Đã kiểm tra prompt, embedding, vector, dataset, model artifact nếu tài khoản từng dùng AI/ML.
- [ ] Đã đối chiếu backup/archive với retention và suppression.
- [ ] Đã kiểm chứng end-to-end; không coi HTTP 200 hoặc xóa profile là hoàn tất toàn bộ.
- [ ] Đã thông báo kết quả trung thực, nêu phần còn giữ/chưa hoàn tất và lý do phù hợp.
- [ ] Hồ sơ yêu cầu và bằng chứng có quyền truy cập, retention và nội dung tối thiểu.
- [ ] Đã có người có thẩm quyền phê duyệt đóng yêu cầu theo quy trình.

## 21. Ghi nhớ

**Xử lý yêu cầu xóa tài khoản là một quy trình quyền dữ liệu xuyên suốt, không phải một thao tác xóa bản ghi.** Cần tiếp nhận dễ dàng, xác minh tương xứng, tìm đúng dữ liệu ở mọi hệ thống và bên nhận, đánh giá ngoại lệ lưu giữ cụ thể, dừng luồng xử lý mới, thực hiện xóa hoặc hạn chế, xử lý queue/backup/vendor/AI và kiểm chứng trước khi phản hồi. Dữ liệu phải giữ theo nghĩa vụ hợp lệ cần được giới hạn mục đích, quyền truy cập và thời hạn; không dùng ngoại lệ để giữ toàn bộ hồ sơ. Bằng chứng phải đủ giải trình nhưng không tạo thêm kho dữ liệu cá nhân. Khi có data lineage, quy trình phối hợp và test ngăn dữ liệu tái tạo, tổ chức có thể thực hiện quyền của chủ thể một cách nhất quán và duy trì **Privacy by Design** đến cuối vòng đời dữ liệu.
