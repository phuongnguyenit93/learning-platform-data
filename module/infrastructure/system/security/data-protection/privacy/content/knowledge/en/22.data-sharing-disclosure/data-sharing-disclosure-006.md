# Xuất dữ liệu qua file và báo cáo

> **Chương:** Chia sẻ và tiết lộ dữ liệu  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — tìm hiểu cách bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và quyền của chủ thể dữ liệu đến Privacy by Design, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động.  
> **Trọng tâm:** Thiết kế, thực hiện và kiểm chứng hoạt động **xuất dữ liệu thành file hoặc báo cáo** sao cho chỉ những dữ liệu cần thiết đến đúng người, đúng mục đích, đúng thời điểm và trong phạm vi quyền được duyệt; đồng thời quản lý các bản sao tạo ra sau khi tải, gửi, chia sẻ hoặc tích hợp với hệ thống khác.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao xuất file hoặc báo cáo là một hoạt động **sử dụng, sao chép và có thể tiết lộ dữ liệu cá nhân**, dù thao tác được thực hiện bởi nhân viên đã đăng nhập.
2. Phân biệt **xuất dữ liệu vận hành**, **báo cáo nội bộ**, **báo cáo cho khách hàng tổ chức**, **chia sẻ cho vendor**, **công bố cho công chúng** và **cung cấp dữ liệu theo quyền của chủ thể dữ liệu**.
3. Xác định ranh giới **mục đích, điều kiện xử lý, bên nhận, bản ghi, trường dữ liệu, thời kỳ, mức chi tiết và thời hạn** trước khi tạo bản xuất.
4. Áp dụng **row-level và field-level authorization**, data minimization, masking, tổng hợp và giới hạn nhóm nhỏ cho file và báo cáo.
5. Nhận diện rủi ro riêng của **CSV, XLSX, PDF, JSON, ZIP**: dữ liệu ẩn, metadata, công thức bảng tính, định dạng sai, dữ liệu dẫn xuất và nội dung nhúng.
6. Thiết kế quy trình **yêu cầu xuất → đánh giá quyền → tạo file → lưu tạm → giao an toàn → hết hạn/xóa → kiểm chứng**, kể cả export chạy nền.
7. Bảo vệ file trong **object storage, email, link chia sẻ, ứng dụng, thiết bị đầu cuối và vendor**, hiểu giới hạn thực tế của TTL, chữ ký URL và thu hồi truy cập.
8. Thiết kế audit metadata, bằng chứng đối soát và phản ứng sự cố mà không tạo thêm kho dữ liệu cá nhân quá mức.
9. Kiểm tra nguy cơ **nhận diện lại từ báo cáo tổng hợp, nhóm nhỏ và các lần truy vấn chênh lệch**, không tự coi việc bỏ tên là đủ ẩn danh.
10. Xây dựng ma trận kiểm thử và đánh giá tác động cho tình huống xuất báo cáo học tập trong môi trường SaaS nhiều tổ chức.

## 1. Tình huống mở đầu: một nút Export có thể phá ranh giới quyền

Một nền tảng học trực tuyến có dashboard “Tiến độ học viên”. Giảng viên được phép xem số học viên hoàn thành và điểm trung bình trong lớp đang phụ trách. Product thêm nút **Export CSV** để giảng viên tải báo cáo.

Trên giao diện, bảng chỉ có:

- Tên lớp.
- Số học viên.
- Số người hoàn thành.
- Tỷ lệ hoàn thành.

Nhưng hệ thống tạo CSV bằng truy vấn chung của bộ phận Data:

~~~sql
SELECT * FROM learner_progress
WHERE tenant_id = :tenant_id;
~~~

File tải xuống chứa thêm `learner_id`, email, điểm từng bài, ghi chú nội bộ và lịch sử truy cập của toàn bộ học viên thuộc tenant, kể cả lớp giảng viên không phụ trách.

Không có hacker. Người dùng đã đăng nhập. Nút được Product xây đúng yêu cầu “tải CSV”. Tuy nhiên bản export đã **vượt quyền truy cập theo hàng, vượt phạm vi trường và vượt mục đích báo cáo**.

> **Điểm mấu chốt:** An toàn xuất dữ liệu không được xác định bằng việc nút Export chỉ xuất hiện với role hợp lệ. Phải xác minh **nội dung file được tạo, phạm vi bản ghi, trường dữ liệu, nơi lưu, bên nhận và điều gì xảy ra với file sau khi tải**.

Bài học này tập trung vào **đường biên rời khỏi hệ thống**: mỗi file hoặc báo cáo có thể tồn tại ngoài các cơ chế phân quyền, sửa, xóa và giám sát mà database ban đầu đang áp dụng.

## 2. “Xuất dữ liệu” có nhiều hình thức và hậu quả khác nhau

**Export** là thao tác tạo hoặc cung cấp một biểu diễn dữ liệu có thể sử dụng ngoài nguồn ban đầu. **Disclosure** là làm dữ liệu được biết hoặc truy cập bởi một bên nhận. Không phải mọi export đều là tiết lộ cho bên ngoài, nhưng **mỗi export tạo thêm đường sử dụng và bản sao cần quản trị**.

| Loại xuất | Ví dụ | Đích | Điều cần kiểm tra riêng |
| --- | --- | --- | --- |
| **Báo cáo xem trực tuyến** | Dashboard tỷ lệ hoàn thành khóa học | Người dùng nội bộ có quyền | Row/field, filter, nhóm nhỏ, caching |
| **Tải file nội bộ** | CSV cho Data Analyst được phân công | Máy/không gian làm việc của nhân viên | Nhiệm vụ, export permission, nơi lưu, hạn dùng |
| **Báo cáo khách hàng tổ chức** | XLSX tiến độ lớp theo hợp đồng | Quản trị viên của khách hàng SaaS | Vai trò pháp lý, tenant, người nhận, phạm vi |
| **Báo cáo định kỳ** | PDF gửi quản lý mỗi tháng | Danh sách nhận theo lịch | Review người nhận, quyền thay đổi, retention |
| **Tích hợp máy–máy** | JSON/CSV chuyển qua API/SFTP được duyệt | Hệ thống khác hoặc vendor | Purpose, data contract, hợp đồng, địa chỉ đích |
| **Xuất theo quyền cá nhân** | Cung cấp dữ liệu cho người gửi yêu cầu hợp lệ | Chủ thể dữ liệu/người đại diện đủ điều kiện | Xác minh, phạm vi quyền, ngoại lệ, định dạng và giao đúng người |
| **Công khai/tải trên website** | Danh sách chứng chỉ người dùng chủ động chia sẻ | Công chúng hoặc ai có link | Mức công khai, tìm kiếm/lập chỉ mục, thu hồi và sao chép |
| **Hồ sơ phục vụ điều tra** | File kiểm tra một sự cố cụ thể | Nhóm xử lý được chỉ định | Thẩm quyền, bảo toàn chứng cứ, quyền và thời hạn |
| **Bản backup/khôi phục** | Snapshot hệ thống | Hạ tầng vận hành | Không đồng nhất backup với export nghiệp vụ; cần hạn quyền và retention |

**Tải về ≠ đồng ý chia sẻ tiếp.** Một người có thể được phép nhận báo cáo để làm công việc cụ thể nhưng không được phép tải lên cloud cá nhân, gửi cho bạn bè, dùng cho quảng cáo hoặc tạo hồ sơ mới.

### 2.1. Cần làm rõ “ai là bên nhận”

Bên nhận có thể là:

- Người học xem dữ liệu của chính mình.
- Giảng viên hoặc nhân viên hỗ trợ được phân công.
- Khách hàng tổ chức dùng dịch vụ SaaS.
- Nhà xử lý, nhà thầu phụ hoặc vendor.
- Cơ quan có thẩm quyền trong hoàn cảnh và điều kiện áp dụng.
- Công chúng hoặc mọi người có URL.

Tên “internal report” không bảo đảm bên nhận chỉ là người có nhu cầu. Một nhóm chat công ty có hàng trăm thành viên hoặc kho cloud có quyền mở link có thể tạo phạm vi tiết lộ lớn hơn nhiều so với dự định.

### 2.2. Việc tạo file tự nó đã là một hoạt động xử lý

Ngay cả trước khi gửi, job đã có thể **truy xuất, tập hợp, chuyển đổi và lưu** dữ liệu cá nhân. Nếu không có nhu cầu hợp lệ, không nên tạo bản xuất chỉ để “có sẵn phòng khi cần”.

## 3. Sáu câu hỏi phải trả lời trước khi export

Mọi yêu cầu xuất dữ liệu nên có câu trả lời cụ thể:

1. **Mục đích:** cần file/báo cáo để đạt kết quả gì? Có cách dùng metric hoặc xem trực tuyến ít xâm phạm hơn không?
2. **Người yêu cầu và bên nhận:** ai có quyền thực hiện, ai cần biết kết quả, ai có thể truy cập link?
3. **Nguồn và đối tượng:** tenant, lớp, nhóm người học, thời kỳ và các nguồn dữ liệu nào?
4. **Trường và độ chi tiết:** cần ID cá nhân, điểm từng bài, email hay chỉ thống kê?
5. **Điều kiện và nghĩa vụ:** căn cứ/điều kiện xử lý, quyền dữ liệu, thỏa thuận với khách hàng/vendor, hạn chế pháp lý hoặc kiểm soát nào?
6. **Vòng đời:** file được tạo, mã hóa, lưu, gửi, tải, hết hạn, hủy và đối soát thế nào?

Nếu không trả lời được mục đích hoặc người nhận, chưa nên tạo export dữ liệu mức cá nhân chỉ vì API hỗ trợ.

### 3.1. “Cần dữ liệu” khác “muốn bản sao”

Một nhóm chỉ cần biết tỷ lệ học viên hoàn thành không nhất thiết phải nhận `learner_id`. Một người muốn kiểm tra lỗi đồng bộ có thể dùng `trace_id` và dữ liệu được che, không cần file toàn bộ lịch sử học.

### 3.2. Mục đích được duyệt không tự cho phép mọi định dạng

Một báo cáo được phép xem trên dashboard có thể không được phép **tải hàng loạt**, vì file mở rộng khả năng lan truyền. Cần quyền riêng cho `VIEW`, `EXPORT`, `SHARE` và `PUBLISH` khi rủi ro khác nhau.

## 4. Kiểm kê luồng dữ liệu trước khi thiết kế export

Không thể kiểm soát việc tiết lộ nếu không biết **dữ liệu đến từ đâu và đi đâu**.

~~~mermaid
flowchart LR
    SRC["Learning DB / Profile DB"] --> Q["Authorized Query"]
    ENR["Enrollment + Role Registry"] --> Q
    POL["Purpose / Export Policy"] --> Q
    Q --> MASK["Row + Field Projection<br/>Minimize / Aggregate"]
    MASK --> JOB["Export Worker"]
    JOB --> OBJ[("Restricted Object Storage")]
    JOB --> AUD[("Evidence / Audit Metadata")]
    OBJ --> DL["Authenticated Download API"]
    DL --> REC["Authorized Recipient"]
    OBJ -.-> TTL["Expiry / Deletion Job"]
    REC -.-> OUT["Local Device / External Copy"]
    OUT -.-> LIMIT["Ngoài phạm vi thu hồi<br/>tự động của hệ thống"]
    JOB --> VEN["Approved Vendor Transfer"]
    VEN --> VREC["Vendor Receipt / Reconciliation"]
    VREC --> AUD
~~~

Sơ đồ trên mô tả một thiết kế có thể kiểm soát, không phải mọi luồng export đều cần dùng cùng công nghệ. Đường **Local Device / External Copy** nhấn mạnh rằng sau khi file đã rời hệ thống, tổ chức không thể mặc định xóa hoặc thu hồi được mọi bản sao.

### 4.1. Data lineage của một file

File báo cáo có thể kết hợp:

- Hồ sơ học viên.
- Enrollment và quan hệ lớp/giảng viên.
- Điểm số và tiến độ.
- Thông tin thanh toán.
- Event/telemetry.
- Dữ liệu suy luận hoặc nhãn nội bộ.

Từng nguồn có mục đích, thời hạn và quyền truy cập khác nhau. **Join nhiều bảng** có thể tạo đầu ra nhạy cảm hơn từng bảng riêng.

### 4.2. Những điểm dễ bị bỏ qua

- File tạm trên máy worker.
- Bộ nhớ hoặc disk của trình duyệt.
- Queue payload chứa raw data.
- Log job in đường dẫn hoặc một vài dòng dữ liệu.
- Email attachment và bản sao mail archive.
- Object storage versioning và backup.
- Đường share/link trước đó.
- Data warehouse hoặc BI cache.
- CDN/object preview và indexing.
- Vendor batch/import sau khi nhận file.

## 5. Phân biệt xuất nghiệp vụ và xuất theo quyền chủ thể dữ liệu

Một câu “người dùng có quyền tải dữ liệu của mình” có thể chỉ một **tính năng sản phẩm** hoặc một **quy trình đáp ứng quyền theo pháp luật**. Hai việc có thể liên quan nhưng không đồng nhất.

### 5.1. Xuất nghiệp vụ

Ví dụ giảng viên tải danh sách tiến độ lớp đã phân công để tổ chức bài học. Phạm vi được xác định theo **mục đích quản lý lớp, vai trò, quan hệ với người học, dữ liệu cần thiết và nghĩa vụ áp dụng**.

### 5.2. Xuất theo yêu cầu quyền

Khi cá nhân yêu cầu truy cập hoặc cung cấp dữ liệu, tổ chức cần xem:

- Người yêu cầu hoặc người đại diện có tư cách phù hợp không?
- Loại quyền gì đang được thực hiện?
- Phạm vi dữ liệu, nguồn, bên nhận và ngoại lệ nào áp dụng?
- Dữ liệu của người khác có cần được bảo vệ khi cung cấp không?
- Định dạng, cách giao và thời hạn theo luật áp dụng là gì?
- Có cần giải thích dữ liệu, mục đích hoặc thông tin liên quan ngoài tệp thô không?

Trong **GDPR**, quyền truy cập ở Điều 15 và quyền chuyển dữ liệu (data portability) ở Điều 20 có **điều kiện và phạm vi khác nhau**. Không được xem `Download All` là đã đáp ứng mọi yêu cầu quyền hay mặc định “portability” bao gồm mọi dữ liệu và mọi suy luận nội bộ.

### 5.3. Một luồng kỹ thuật, nhiều quyết định chuyên môn

Có thể tái sử dụng hạ tầng tạo file/giao file, nhưng phải tách **policy** giữa:

- `business_export`.
- `subject_access_response`.
- `data_portability_request`.
- `contractual_reporting`.
- `regulatory_disclosure`.

Tự gắn nhãn `dsar=true` vào request client không đủ; quyền cần được quyết định bởi workflow có thẩm quyền.

## 6. Row-level và field-level authorization ở export

Phân quyền trên dashboard **không tự áp dụng** cho job export nếu job chạy bằng tài khoản khác hoặc query khác.

### 6.1. Row-level scope

Cần xác định bản ghi theo:

- Tenant đã được xác minh.
- Người học hoặc lớp đúng quan hệ.
- Khoảng thời gian báo cáo.
- Trạng thái lớp/assignment còn hiệu lực.
- Case/ticket/incident khi là quyền truy cập hỗ trợ.
- Giới hạn đối với dữ liệu bị hạn chế xử lý khi có điều kiện.
- Những quyền đặc biệt đã được phê duyệt theo nhiệm vụ.

Ví dụ giảng viên T của School-A chỉ được xuất tiến độ **lớp đang phụ trách**, không phải toàn bộ School-A hoặc School-B.

### 6.2. Field-level scope

Cần chọn **field allowlist theo action export**, có thể hẹp hơn quyền xem trên UI:

| Dữ liệu | Báo cáo tổng hợp giảng viên | Báo cáo nội bộ có mục đích | Export cho học viên theo quyền |
| --- | --- | --- | --- |
| Mã khóa học | Có thể cần | Tùy use case | Xét phạm vi yêu cầu |
| Số lượt hoàn thành | Có thể cần | Có thể cần | Không thay dữ liệu cá nhân nếu quyền yêu cầu |
| Tên/email người học | Không mặc định | Chỉ khi cần và được phép | Xét phạm vi yêu cầu và ngoại lệ |
| Điểm từng bài | Thường không cần cho metric tổng hợp | Cần quyền và mục đích cụ thể | Xét quyền, dữ liệu của người khác |
| Billing details | Không | Chỉ use case giao dịch | Theo quyền và phạm vi áp dụng |
| Staff private note | Không | Thường hạn chế | Phải đánh giá riêng, không tự loại/bao gồm |
| Device/IP telemetry | Không | Chỉ mục đích kỹ thuật được duyệt | Theo phạm vi quyền và luật |
| Suy luận nhạy cảm | Không mặc định | Phải review tác động | Không mặc định mọi quyền đều bao gồm/loại trừ |

### 6.3. Mã giả query có giới hạn

~~~text
function createInstructorReport(requester, classId, period):
    assertAuthenticated(requester)
    context = loadTrustedClassAndTenant(classId)

    decision = authorize(
        subject = requester,
        action = EXPORT_CLASS_SUMMARY,
        resource = context,
        period = period,
        purpose = "course_management"
    )

    if decision != ALLOW:
        return DENIED

    rows = queryOnlyAuthorizedClassRows(
        tenantId = context.tenantId,
        classId = classId,
        instructorId = requester.id,
        period = period
    )

    summary = aggregateAndApplyDisclosureControls(rows)
    return serializeOnlyApprovedSummaryFields(summary)
~~~

Giới hạn quan trọng: `requester.id`, quan hệ giảng viên và tenant phải lấy từ nguồn tin cậy. Đừng dựa vào `teacher_id` hoặc `tenant_id` do client tự đặt.

### 6.4. Không xuất dữ liệu dư rồi lọc trong file

Cách sai là query `SELECT *`, ghi file toàn bộ, sau đó xóa vài cột trước khi gửi. Dữ liệu đã xuất hiện trong **bộ nhớ, file tạm, log, backup và nguy cơ lỗi khi lọc**. Ưu tiên tối thiểu hóa ngay ở query/transform được kiểm soát.

## 7. Quyền VIEW, EXPORT, SHARE, PUBLISH và DELETE không giống nhau

| Action | Ý nghĩa | Rủi ro riêng |
| --- | --- | --- |
| `VIEW_REPORT` | Xem kết quả trong UI theo scope | Thông tin từ response, cache, screenshot |
| `EXPORT_REPORT` | Tạo file có thể dùng ngoài hệ thống | Bản sao lâu dài, export hàng loạt |
| `DOWNLOAD_EXPORT` | Tải một artifact đã được tạo | Người có link, quyền tại thời điểm tải |
| `SHARE_EXPORT` | Chỉ định người nhận hoặc hệ thống đích | Tiết lộ sang bên khác, phạm vi rộng hơn |
| `PUBLISH_REPORT` | Công bố cho tập đối tượng rộng/công chúng | Indexing, nhân bản và khó thu hồi |
| `RESEND_REPORT` | Gửi lại một file hoặc kết quả mới | Người nhận/quyền đã đổi, file có thể cũ |
| `REVOKE_LINK` | Không cho sử dụng đường tải tiếp | Không xóa mọi bản sao đã tải |
| `DELETE_EXPORT_ARTIFACT` | Xóa bản xuất trong kho do tổ chức quản lý | Không tương đương xóa dữ liệu ở nguồn |

Một giảng viên có thể xem dashboard nhưng không được tải danh sách chi tiết. Một người được tải báo cáo của mình không mặc nhiên có quyền gửi sang vendor thay mặt cả lớp.

### 7.1. Tách quyền theo rủi ro

Có thể yêu cầu phê duyệt bổ sung đối với:

- File chứa thông tin nhạy cảm.
- Nhiều người hoặc phạm vi lớn.
- Dữ liệu mức cá nhân thay vì tổng hợp.
- Bên nhận bên ngoài.
- Tải về thiết bị không được quản lý.
- Xuất sang khu vực pháp lý hoặc bên nhận mới.
- Export vượt giới hạn thông thường.

Không nhất thiết mọi file đều cần hai người ký, nhưng **ngưỡng phân quyền và escalations cần được thiết kế theo tác động thực tế**.

## 8. Giảm dữ liệu trong file: chọn đầu ra trước, query sau

Đừng bắt đầu bằng “xuất tất cả rồi người nhận tự lọc”. Hãy mô tả trước **chỉ tiêu hoặc tác vụ**.

### 8.1. Ba mức đầu ra

**Mức 1 — Aggregate:** số học viên hoàn thành, phần trăm theo lớp hoặc nhóm đủ lớn. Có thể đáp ứng nhiều nhu cầu vận hành mà không cần bản ghi cá nhân ở đầu ra.

**Mức 2 — Pseudonymous/limited rows:** mã tham chiếu, trạng thái, dữ liệu cần xử lý cụ thể. Vẫn có thể là dữ liệu cá nhân nếu liên kết được với người.

**Mức 3 — Identified rows:** tên, email, điểm và nội dung riêng. Chỉ dùng khi có nhu cầu, quyền và điều kiện tương ứng.

### 8.2. Giảm độ chi tiết

| Chiều | Dữ liệu thô | Đầu ra có thể phù hợp hơn |
| --- | --- | --- |
| Thời gian | Timestamp chính xác từng giây | Tuần/tháng hoặc khoảng cần thiết |
| Vị trí | GPS hoặc IP thô | Khu vực rộng/múi giờ nếu đủ |
| Tiến độ | Từng lần mở bài và click | Trạng thái hoàn thành |
| Điểm số | Toàn bộ đáp án và phản hồi | Thống kê nhóm hoặc kết quả cần cho nhiệm vụ |
| Định danh | Họ tên, email, số điện thoại | Mã tham chiếu hoặc không định danh khi đủ |
| Thiết bị | Fingerprint và metadata đầy đủ | Loại nền tảng/major version nếu cần |
| Nhóm báo cáo | Lớp nhỏ, lọc theo nhiều chiều | Gộp nhóm hoặc không xuất ô quá nhỏ |

**Giảm trường không tự biến dữ liệu thành anonymous.** Tổ hợp số liệu, khóa học hiếm hoặc số người quá ít vẫn có thể cho phép nhận diện lại.

### 8.3. Tối thiểu hóa các bản sao

Nếu người nhận chỉ cần báo cáo tháng, có thể hiển thị trong portal có kiểm soát thay vì gửi file đính kèm hàng tháng. Việc **không tạo file** là một lựa chọn Privacy by Design.

## 9. CSV: đơn giản để xử lý nhưng có nhiều góc rủi ro

CSV là định dạng văn bản theo hàng/cột, dễ xuất và mở bằng công cụ bảng tính. Chính tính phổ biến làm CSV dễ bị tải, chuyển tiếp hoặc nhập vào nơi khác.

### 9.1. Rủi ro thường gặp

- Toàn bộ trường của query bị xuất vì `SELECT *`.
- Khác biệt encoding làm sai tên, số hoặc ngày.
- Dấu phẩy/dấu xuống dòng/dấu nháy kép trong dữ liệu dẫn đến parse lệch hàng.
- Giá trị có đầu `=`, `+`, `-`, `@` được công cụ bảng tính diễn giải như **công thức**, tùy ứng dụng và cách import.
- Dữ liệu cá nhân trong header hoặc tên tệp.
- Tệp trống nhưng tên file tiết lộ “người học thuộc nhóm nhạy cảm”.
- Dữ liệu thô được nhập lại và kết hợp với dataset khác ngoài phạm vi.

### 9.2. CSV formula injection

Giả sử một học viên có thể nhập `display_name` bắt đầu bằng ký tự công thức. Nếu được ghi nguyên vào CSV, công cụ bảng tính của người tải có thể **diễn giải giá trị như một công thức**.

~~~csv
learner_ref,display_name,completion_status
L-1,"=SUM(1,1)",COMPLETED
L-2,"Nguyễn A",IN_PROGRESS
~~~

`=SUM(1,1)` chỉ là ví dụ vô hại minh họa **cách phân tích công thức**, không phải payload khai thác. Những chuỗi do người dùng kiểm soát không nên được phép trở thành lệnh/công thức ngoài ý định.

### 9.3. Biện pháp xử lý

- Dùng thư viện serialize CSV đúng chuẩn quote/escape, **không nối chuỗi bằng dấu phẩy thủ công**.
- Xác định rõ quy tắc xử lý **các ô văn bản có thể được diễn giải thành công thức** dựa trên ứng dụng đích và cách import.
- Kiểm thử việc mở file bằng những công cụ bảng tính dự kiến sử dụng.
- Kiểm tra trường văn bản sau khi trim/normalize, kể cả ký tự điều khiển có thể che prefix.
- Không dựa vào một ký tự prefix cố định như dấu nháy đơn cho mọi phiên bản công cụ mà chưa test; một số workflow import/round-trip có thể biến đổi hoặc loại prefix.
- Khi dữ liệu thực sự phải giữ nguyên, cân nhắc kênh/định dạng có semantics kiểu dữ liệu rõ và hướng dẫn nhập an toàn.
- Không làm sai dữ liệu gốc chỉ để tránh công thức; xử lý ở **lớp xuất**, nêu giới hạn định dạng.

Đây là an toàn nội dung file, bên cạnh **quyền riêng tư và quyền export**.

## 10. XLSX: kiểm tra sheet ẩn, công thức, comment và metadata

File bảng tính có thể chứa nhiều thành phần ngoài ô đang hiển thị.

| Thành phần | Rủi ro | Kiểm tra trước gửi |
| --- | --- | --- |
| **Hidden/very hidden sheets** | Giữ dữ liệu thô, lookup, danh sách cá nhân ngoài báo cáo | Quét tất cả sheet và vùng dữ liệu |
| **Hidden rows/columns** | Dữ liệu cá nhân vẫn tồn tại dù người xem không thấy | Kiểm tra cấu trúc file, không chỉ ảnh preview |
| **Cell formulas** | Có thể liên kết/suy luận hoặc thực hiện logic ngoài dự kiến | Xem công thức, external links và đầu vào do người dùng kiểm soát |
| **Comments/notes** | Có tên, email hoặc giải thích nội bộ nhạy cảm | Quét comments/notes |
| **Named ranges/tables** | Trỏ đến vùng dữ liệu nhạy cảm | Kiểm tra workbook metadata |
| **External connections** | Liên kết tới nguồn không được duyệt | Loại bỏ/kiểm soát kết nối theo nhu cầu |
| **Document properties** | Author, công ty, đường dẫn, lịch sử chỉnh sửa | Chuẩn hóa metadata phù hợp |
| **Pivot cache** | Có thể giữ dữ liệu nguồn chi tiết | Kiểm tra dữ liệu lưu trong cache |
| **Embedded objects/images** | Nội dung/ảnh chụp tài khoản, tài liệu khác | Kiểm tra attachments và media |
| **Macros (khi định dạng hỗ trợ)** | Nội dung có thể chạy code hoặc dữ liệu nhúng | Chọn định dạng phù hợp; kiểm tra nội dung thực |

**Ẩn sheet hoặc khóa chỉnh sửa không tương đương xóa dữ liệu.** Người được nhận file có thể dùng công cụ khác để đọc các phần chứa trong package.

### 10.1. Không lấy mẫu workbook đầy đủ rồi xóa mỗi sheet cuối

Một nhóm thường dùng template chứa bản dữ liệu production, sau đó tạo báo cáo và ẩn tab `RawData`. Cách an toàn hơn là **tạo workbook sạch từ allowlist đầu ra**, không sao chép những phần không cần ngay từ đầu.

### 10.2. Format và công thức

Nếu báo cáo chỉ cần dữ liệu tĩnh, tránh external links và công thức kết nối nguồn. Nếu cần công thức, xác định rõ ai được thêm, ô nào được tính và việc mở file có làm lộ metadata hoặc kết nối không.

## 11. PDF: không mặc nhiên là ảnh chụp tĩnh an toàn

PDF thường được dùng cho báo cáo chính thức, chứng chỉ và phản hồi quyền dữ liệu. Nhưng PDF có thể chứa:

- Văn bản có thể trích xuất, kể cả phần tưởng đã che.
- Metadata về tác giả, thời điểm, công cụ hoặc đường dẫn.
- Annotation/comment và file đính kèm.
- Form fields, tài liệu nhúng hoặc liên kết bên ngoài.
- Những lớp nội dung bị che bằng hình chữ nhật nhưng **văn bản gốc vẫn tồn tại**.
- Một trang có nhiều người học, tạo disclosure ngoài scope.

### 11.1. Redaction không phải che hình trên trang

Nếu cần che tên hoặc điểm của một cá nhân, phải sử dụng **quy trình redaction loại bỏ thông tin khỏi nội dung và các cấu trúc liên quan**, rồi kiểm tra lại bằng trích xuất và hiển thị phù hợp. Vẽ một hình chữ nhật màu đen lên chữ có thể chỉ che về mặt thị giác.

### 11.2. Metadata cũng cần review

Tên người tạo báo cáo hoặc đường dẫn nội bộ trong document properties không nhất thiết là cần cho bên nhận. Cần lựa chọn metadata phù hợp và loại các phần không phục vụ mục đích.

### 11.3. Password trên PDF không thay kiểm tra người nhận

Mật khẩu file có thể thêm lớp bảo vệ khi được thiết kế đúng, nhưng nếu gửi mật khẩu cùng email/đường truyền, hoặc bản copy đã được giải mã được chia sẻ tiếp, khả năng bảo vệ bị giới hạn. Không dùng “đặt password” làm lý do gửi file tới địa chỉ chưa xác minh.

## 12. JSON, ZIP và các định dạng export khác

### 12.1. JSON

Ưu điểm: cấu trúc rõ, có thể phục vụ tích hợp và một số yêu cầu xuất dữ liệu. Rủi ro:

- Trường lồng nhau hoặc nested object bị serialize ngoài allowlist.
- `null` hoặc key tồn tại tiết lộ dữ liệu nhạy cảm.
- Tham chiếu ID của người khác trong object.
- Metadata nguồn/trace/headers bị chèn tự động.
- Định dạng thiếu mô tả khiến người nhận hiểu sai bản ghi.
- Dữ liệu dẫn xuất và event history dài hạn bị trả quá phạm vi.

Nên có **versioned schema, field allowlist, documented semantics** và kiểm thử khi thêm trường.

### 12.2. ZIP

ZIP có thể gom nhiều tệp phục vụ download lớn hoặc DSAR. Cần xem:

- Mỗi file con và đường dẫn trong archive.
- Tên file/folder có chứa dữ liệu cá nhân hay không.
- File thừa, log, tệp tạm, manifest nội bộ.
- Mật khẩu/mã hóa phù hợp với phương pháp nhận.
- Khả năng giải nén và path traversal khi nhập archive từ bên ngoài.
- Dung lượng và số lượng file để tránh vận hành mất kiểm soát.
- File đã hết hạn hoặc không thuộc phạm vi nhưng bị gộp vào.

### 12.3. Không có “định dạng an toàn tuyệt đối”

CSV, XLSX, PDF hoặc JSON đều có thể gây disclosure. Chọn định dạng theo **người nhận, mục đích, tính dễ sử dụng, dữ liệu tối thiểu và biện pháp bảo vệ**, không chỉ theo thói quen của đội phát triển.

## 13. Báo cáo tổng hợp vẫn có thể tiết lộ thông tin cá nhân

Một nhóm thường cho rằng “đã cộng tổng và bỏ email” thì báo cáo không còn rủi ro privacy. Điều này sai khi **quy mô nhóm quá nhỏ hoặc có thể kết hợp nhiều truy vấn**.

### 13.1. Ví dụ nhóm một người

Một công ty chỉ có một nhân viên học khóa `SensitiveTopic`. Báo cáo:

| Department | Course | Completed | Avg score |
| --- | --- | --- | --- |
| Team-X | SensitiveTopic | 1 | 98 |

Dù không có tên, người quản lý biết người duy nhất trong nhóm đã học và đạt điểm 98.

### 13.2. Differencing attack

Giả sử báo cáo A có điểm trung bình của 6 học viên, báo cáo B lọc ra 5 học viên. So sánh các tổng có thể suy ra giá trị của người còn lại.

Không có số ngưỡng nhóm **phổ quát** đảm bảo mọi báo cáo không nhận diện lại. Quy tắc phải xét bối cảnh, dữ liệu biết trước của người nhận, quyền filter, khả năng nối nhiều báo cáo và tác động.

### 13.3. Biện pháp minh họa

- Gom nhóm ở độ lớn phù hợp hoặc không trả những ô quá nhỏ.
- Giới hạn tổ hợp filter và export drill-down.
- Xem nguy cơ suy luận khi chạy nhiều báo cáo có nhóm giao nhau.
- Phân quyền theo vai trò; không cho mọi người xuất bảng chi tiết.
- Giảm precision, thời gian và số chiều phân nhóm nếu mục đích cho phép.
- Đánh giá kỹ thuật tổng hợp tăng cường như differential privacy **chỉ khi có thiết kế và tham số đúng**, không tự gắn nhãn.
- Có biện pháp kiểm soát đầu ra ngay tại engine báo cáo, không trông chờ người dùng “đừng suy luận”.

### 13.4. “Suppress một ô” chưa chắc đủ

Nếu tổng toàn bộ và mọi ô khác đều có sẵn, người nhận có thể tính ngược ô bị ẩn. Cần kiểm tra **complementary suppression** hoặc thiết kế tổng hợp khác tùy ngữ cảnh, đặc biệt với báo cáo có nhiều chiều.

## 14. Kiểm tra quyền ở thời điểm yêu cầu và thời điểm tải

Export chạy bất đồng bộ tạo khoảng cách giữa **đặt job**, **đọc dữ liệu**, **tạo file** và **tải file**.

Ví dụ:

~~~text
09:00  Giảng viên T yêu cầu export lớp CLASS-7
09:02  Job được đưa vào queue
09:10  T bị gỡ khỏi nhiệm vụ giảng dạy CLASS-7
09:20  Worker bắt đầu tạo file
09:25  File sẵn sàng
10:00  T nhấn Download
~~~

Nếu hệ thống chỉ kiểm tra quyền lúc 09:00, T có thể tiếp tục nhận dữ liệu sau khi không còn quyền.

### 14.1. Những cổng kiểm tra cần quyết định

| Mốc | Câu hỏi |
| --- | --- |
| **Request accepted** | Caller có thể yêu cầu loại export này với scope đó không? |
| **Job starts** | Quyền, tenant, nhiệm vụ và điều kiện xử lý còn phù hợp không? |
| **Data query** | Row/field/purpose được ràng buộc từ nguồn tin cậy không? |
| **Artifact finalized** | File có đúng schema, dữ liệu và giới hạn phê duyệt không? |
| **Download** | Người nhận hiện tại còn được lấy file và file có còn hiệu lực không? |
| **Resend/share** | Người nhận mới có quyền và mục đích phù hợp không? |
| **Expiry/cleanup** | File tạm, bản sao và link còn tồn tại ở đâu? |

### 14.2. Không dùng authorization snapshot cũ vô thời hạn

Có thể cần giữ một **decision reference/version** để truy vết, nhưng việc đó không cho phép bỏ qua các thay đổi quyền quan trọng. Chính sách phải xác định trường hợp nào cần revalidate ở thời điểm **thực thi** và **download**.

### 14.3. Quyền đã mất thì sao với file đã tải?

Hệ thống có thể thu hồi quyền tải tiếp, nhưng **không tự xóa bản đã nằm trên thiết bị người nhận**. Cần quản trị việc sử dụng sau khi nhận theo hợp đồng, policy và khả năng kỹ thuật thực tế.

## 15. Thiết kế export job: trạng thái, idempotency và cleanup

Một export job có thể gồm các trạng thái:

~~~text
REQUESTED
    -> AUTHORIZATION_PENDING
    -> APPROVED
    -> QUEUED
    -> GENERATING
    -> VALIDATING
    -> READY
    -> DOWNLOADED (optional observation)
    -> EXPIRED
    -> DELETED

Branches:
    DENIED
    FAILED
    CANCELLED
    REVOKED
    QUARANTINED
~~~

**Trạng thái** phải có semantics rõ:

- `APPROVED`: đã duyệt điều kiện/loại export trong phạm vi.
- `GENERATING`: đang đọc và tạo file; có thể có dữ liệu tạm.
- `VALIDATING`: kiểm tra cấu trúc, số hàng, trường nhạy cảm, metadata.
- `READY`: file đã có trong kho được quản trị và được phép tải theo policy hiện hành.
- `DOWNLOADED`: một lần tải đã được ghi; không có nghĩa người nhận không thể sao chép tiếp.
- `REVOKED`: không cho tải tiếp trong phạm vi kiểm soát, không xóa mọi bản đã tải.
- `DELETED`: artifact trong các vị trí được quản trị đã được xử lý theo bằng chứng; không tự bao hàm backup, email hay vendor.

### 15.1. Trạng thái không đồng nghĩa bảo đảm toàn bộ

Một job trả `READY` chưa chứng minh:

- Bên nhận hợp lệ tại thời điểm tải.
- File không có cột ẩn/metadata nhạy cảm.
- File đã được mã hóa phù hợp.
- Không còn bản ở tmp directory.
- Vendor đã nhận đúng hoặc đã xóa bản cũ.

Mỗi trạng thái phải có **acceptance criteria và evidence** tương ứng.

### 15.2. Idempotency

Khi client retry do mất mạng, không nên sinh nhiều file chứa dữ liệu giống nhau ngoài kiểm soát. Có thể dùng `idempotency_key` trong phạm vi requester/tenant/report type/parameter và thời hạn, nhưng không để người này reuse key rồi truy cập artifact của người khác.

### 15.3. Job cancellation

Khi người dùng hủy export, cần xác định:

- Job đang chạy có dừng đọc dữ liệu được không?
- File tạm có bị xóa phù hợp không?
- Link đã tạo có bị vô hiệu không?
- Dữ liệu đã gửi vendor có cơ chế dừng/xử lý không?

Không hứa “Cancel xóa mọi dữ liệu” nếu workflow không thể bảo đảm.

## 16. Kiến trúc xuất file an toàn qua object storage

Một thiết kế phổ biến là worker tạo file trong object storage riêng tư, sau đó cung cấp tải qua backend đã xác thực.

~~~mermaid
sequenceDiagram
    participant U as Người yêu cầu
    participant API as Export API
    participant PDP as Authorization / Purpose Policy
    participant Q as Queue
    participant W as Export Worker
    participant DB as Authorized Data Sources
    participant S as Restricted Object Storage
    participant D as Download Gateway
    participant AUD as Audit / Cleanup

    U->>API: Yêu cầu export + phạm vi
    API->>PDP: Xác minh action, tenant, purpose, scope
    PDP-->>API: Cho phép có điều kiện / từ chối
    API->>Q: Job reference (không nhồi full dữ liệu)
    Q->>W: Chạy job
    W->>PDP: Revalidate theo policy
    W->>DB: Query row/field đã được giới hạn
    DB-->>W: Dữ liệu tối thiểu
    W->>W: Aggregate, sanitize, validate file
    W->>S: Lưu artifact riêng tư có TTL
    W->>AUD: Evidence + checksum + scope metadata
    U->>D: Yêu cầu tải artifact ID
    D->>PDP: Kiểm tra quyền hiện hành và recipient
    PDP-->>D: Allow / Deny
    D->>S: Lấy file theo phạm vi
    S-->>D: Nội dung file
    D-->>U: Download được phép
    D->>AUD: Download outcome metadata
    AUD->>S: Xóa artifact khi hết hạn theo policy
~~~

### 16.1. Không lưu file ở public bucket

Mặc định **private**; cấu hình IAM theo service và nhiệm vụ, hạn liệt kê object, tránh đường dẫn có thể đoán được và kiểm tra public access controls. Một object ID ngẫu nhiên không thay authentication/authorization.

### 16.2. Mã hóa và quản lý khóa

- Bảo vệ dữ liệu khi truyền.
- Mã hóa lưu trữ theo bối cảnh và tiêu chuẩn phù hợp.
- Giới hạn vai trò có thể giải mã/tải.
- Quản lý key, rotation và quyền dịch vụ theo chính sách.
- Nếu gửi file mã hóa cho người nhận bên ngoài, **chuyển khóa/mật khẩu qua kênh được thiết kế an toàn và độc lập khi cần**.
- Không cho rằng “encrypt at rest” ngăn một tài khoản có quyền tải dữ liệu sử dụng sai mục đích.

### 16.3. Object metadata

Tên object, tag, path và notification không nên chứa email, số định danh hoặc nhãn nhạy cảm của người học. Dùng export ID không có nghĩa nghiệp vụ, lưu mapping trong hệ thống có quyền.

## 17. Signed URL, link chia sẻ và giới hạn thu hồi

**Pre-signed URL** hoặc link chia sẻ có token có thể tiện cho download, nhưng khi URL tự đóng vai trò quyền truy cập, **ai có URL có thể có khả năng dùng nó** trong thời hạn được cấp.

### 17.1. Các rủi ro thường gặp

- URL được copy vào email/chat/ticket ngoài phạm vi.
- Link lọt vào browser history, proxy log hoặc analytics.
- TTL dài hơn thời gian cần thiết.
- File bị tải nhiều lần bởi người khác nếu URL không ràng buộc.
- User mất quyền sau khi link được ký nhưng link vẫn còn hiệu lực.
- Object storage version vẫn tồn tại sau khi đường tải hết hạn.
- Link được gửi cho sai địa chỉ.
- Các trình đọc link tự động hoặc preview tool có thể truy cập URL.

### 17.2. Biện pháp

- **TTL ngắn và phù hợp**, không coi TTL là quyền vĩnh viễn.
- Tạo URL chỉ sau khi kiểm tra quyền tại thời điểm nhận request tải.
- Khi cần kiểm tra quyền liên tục, dùng **download gateway/proxy** thay vì chỉ phát link truy cập trực tiếp dài hạn.
- Hạn quyền object và phương thức, không cấp quyền list/modify bằng link download.
- Cân nhắc cơ chế tải một lần khi thực sự có thể bảo đảm ngữ nghĩa phù hợp (download retry, mất mạng và concurrency cần được xử lý).
- Không log token/link đầy đủ ở analytics hoặc error monitoring.
- Hỗ trợ revoke bằng policy, gateway hoặc object/key control phù hợp.
- Đánh giá xem copy đã được tải cần được quản trị thế nào theo mục đích/điều kiện.

### 17.3. Cần nói đúng khả năng revoke

**Thu hồi link** có thể chặn lần tải sau. **Không đảm bảo** thu hồi bản đã lưu trên laptop, email, backup, vendor hoặc hệ thống nhận ngoài quyền kiểm soát.

## 18. Gửi báo cáo qua email: nhầm người nhận là rủi ro lớn

Email attachment phổ biến nhưng dễ bị chuyển tiếp, nhập sai địa chỉ và giữ bản sao lâu dài trong hòm thư hoặc archive.

### 18.1. Kiểm soát trước khi gửi

| Thành phần | Câu hỏi |
| --- | --- |
| **Địa chỉ người nhận** | Có được lấy từ nguồn đã xác minh và còn phù hợp không? |
| **Quan hệ với dữ liệu** | Người nhận có quyền với đúng tenant/lớp/học viên không? |
| **Danh sách phân phối** | Có thêm thành viên ngoài phạm vi hoặc group alias thay đổi không? |
| **Nội dung file** | Có chứa dữ liệu mức cá nhân không cần thiết không? |
| **Tiêu đề/preview** | Có lộ thông tin nhạy cảm ngay ở subject hoặc tên file không? |
| **Bảo vệ đường truyền và file** | Có thể dùng portal hạn quyền thay attachment không? |
| **Lịch định kỳ** | Quyền người nhận có được kiểm tra lại mỗi lần gửi không? |
| **Từ chối/hủy** | Có thể dừng những lần gửi sau khi điều kiện thay đổi không? |
| **Bằng chứng** | Lưu message ID, outcome, scope mà không sao chép full payload vào audit không? |

### 18.2. Dùng portal có thể giảm rủi ro

Thay vì email kèm CSV toàn bộ điểm số, có thể gửi **thông báo có báo cáo** và yêu cầu người nhận đăng nhập portal. Khi đó quyền tải được kiểm tra lại. Nhưng cần xem khả năng truy cập, hạn lưu và thông báo, không áp dụng máy móc khi người nhận có nhu cầu hợp pháp về bản sao.

### 18.3. Email “sent” khác “đúng người đã nhận”

Mail provider trả `accepted` không khẳng định email đã đến đúng hộp thư hoặc không được chuyển tiếp. Nếu phát hiện gửi nhầm, không xem thao tác “Recall email” là đã thu hồi chắc chắn.

## 19. Báo cáo định kỳ và lịch tự động: quyền có thể đã thay đổi

Các email/batch hàng ngày, hàng tuần, hàng tháng dễ bị bỏ quên sau khi nhân viên chuyển vị trí, lớp chuyển giảng viên hoặc hợp đồng chấm dứt.

### 19.1. Trước mỗi lần chạy cần kiểm tra

- Purpose vẫn được duyệt không?
- Recipient và role còn hiệu lực không?
- Tenant/class assignment có thay đổi không?
- Schema/field set có thêm trường nhạy cảm không?
- Có ticket hủy subscription hoặc thay đổi lựa chọn hợp lệ nào không?
- Có thay retention, hợp đồng hoặc vendor không?
- Có export tồn từ kỳ trước cần xóa không?

### 19.2. Tránh snapshot quyền dài hạn

Một scheduler lưu danh sách email năm trước rồi gửi báo cáo mãi có thể rò dữ liệu sau khi người nhận rời tổ chức. Nên lấy danh sách từ **nguồn tin cậy hiện hành** hoặc có cơ chế review quyền theo chu kỳ.

### 19.3. Chậm, retry và trùng lặp

Job có thể được retry; cần chống gửi nhiều lần không cần thiết, tránh “resend” tới danh sách người nhận mới mà chưa được duyệt, và có idempotency theo kỳ báo cáo/phạm vi.

## 20. Chia sẻ cho vendor, khách hàng SaaS và bên nhận bên ngoài

Một báo cáo chuyển cho vendor có thể liên quan nhiều chủ thể pháp lý, hợp đồng và khu vực xử lý.

### 20.1. Xem vai trò pháp lý theo hoạt động

Trong phạm vi GDPR, *controller* và *processor* được xác định theo việc quyết định mục đích/phương tiện và xử lý thay mặt; các trường hợp joint controller cần được xem riêng. Thuật ngữ/quy định của Việt Nam hoặc nơi khác có thể khác nhau. **Không thể xác định vai trò chỉ từ chữ “vendor” hoặc “khách hàng”.**

Một nền tảng học có thể:

- Cung cấp báo cáo đào tạo cho khách hàng tổ chức theo phạm vi hợp đồng.
- Tự vận hành phân tích dịch vụ theo hoạt động xử lý riêng đã xác định.
- Thuê nhà cung cấp email hoặc lưu trữ để chuyển file.
- Dùng dữ liệu xuất cho một bên phân tích mới chỉ khi các điều kiện cần thiết được đánh giá.

### 20.2. Checklist dữ liệu xuất cho bên ngoài

| Khía cạnh | Câu hỏi |
| --- | --- |
| Mục đích | Bên nhận cần dữ liệu để làm gì, có dùng tiếp cho mục đích riêng không? |
| Vai trò | Bên nào quyết định mục đích, ai xử lý thay mặt, có đồng quyết định không? |
| Căn cứ/điều kiện | Hoạt động xuất/chia sẻ đáp ứng luật và hợp đồng nào? |
| Phạm vi | Những bản ghi/trường nào thật sự cần? |
| Vị trí xử lý | Dữ liệu được lưu/đọc ở đâu, có chuyển sang khu vực khác không? |
| Nhà thầu phụ | Bên nhận sử dụng subprocessor hay kênh khác không? |
| Bảo mật | Xác thực, phân quyền, truyền, lưu và kiểm toán như thế nào? |
| Quyền cá nhân | Cách xử lý yêu cầu truy cập/sửa/xóa/hạn chế khi áp dụng? |
| Retention | Bên nhận giữ file và bản sao trong bao lâu? |
| Sự cố | Ai báo, thời hạn/cơ chế phối hợp và bằng chứng nào? |
| Dừng hợp đồng | Hoàn trả/xóa, chứng minh kết quả và hạn chế lưu tiếp ra sao? |

**Hợp đồng không thay bằng chứng kỹ thuật.** Một điều khoản yêu cầu vendor không dùng dữ liệu ngoài mục đích không tự chứng minh file export không có trường thừa hoặc vendor đã xóa bản sao.

### 20.3. “Đã gửi” khác “đã áp dụng”

Cần phân biệt:

- `TRANSFER_REQUESTED`.
- `TRANSFER_ACCEPTED`.
- `TRANSFER_COMPLETED`.
- `VENDOR_INGESTED`.
- `VENDOR_REJECTED`.
- `RETENTION_OR_DELETE_APPLIED`.

Một HTTP 202 hoặc email “received” có thể chỉ chứng minh tiếp nhận, không phải đã xóa/giới hạn dữ liệu ở đích.

## 21. Công bố chứng chỉ và hồ sơ học tập: privacy by default

Một nền tảng có thể cho người dùng tạo link chia sẻ chứng chỉ hoặc portfolio học tập. Đây là trường hợp khác với export nội bộ.

### 21.1. Những lựa chọn cần có thiết kế rõ

- Mặc định `private` hay công khai?
- Bên nào được phép xem: người nhận chỉ định, mọi người có link hay công chúng?
- Link có chứa định danh, điểm số, ngày học hoặc thông tin nhạy cảm không?
- Có cho phép công cụ tìm kiếm lập chỉ mục không?
- Có thời hạn và cơ chế vô hiệu hóa không?
- Khi người dùng đổi lựa chọn, link cũ và cache/search cần xử lý ra sao?
- Có phải hiển thị toàn bộ dữ liệu hay chỉ phần chứng chỉ đã chọn?
- Có thể người khác chụp màn hình, tải và chia sẻ lại không?

### 21.2. Hiểu giới hạn của public link

Một link “không quảng bá” không nhất thiết là **riêng tư** nếu ai có URL cũng truy cập. URL có thể được gửi lại hoặc xuất hiện ở logs/referrer. Không gọi “unlisted” là tương đương tài khoản được xác thực và quyền theo người nhận.

### 21.3. Không hứa xóa mọi bản sao Internet

Đóng link của LearningHub có thể chặn truy cập từ hệ thống, nhưng không thể mặc định xóa screenshot, bản in, bản download hoặc dữ liệu được bên thứ ba lưu trước đó. Cần giải thích trung thực khả năng thu hồi.

## 22. Retention và xóa file export: dữ liệu không chỉ nằm ở DB nguồn

Một bản export là **bản sao mới**. Chính sách retention của database không tự xóa file đã tải hoặc các bản copy trong hạ tầng.

### 22.1. Các nơi cần rà soát

| Nơi tồn tại | Ví dụ | Cơ chế có thể dùng |
| --- | --- | --- |
| Worker memory/temp disk | File đang tạo, file lỗi | Cleanup sau job, hạn tệp và quyền filesystem |
| Object storage | Artifact sẵn sàng tải | Lifecycle expiration, access controls, versioning review |
| CDN/gateway cache | Bản tải hoặc preview | Cache-control và invalidation theo khả năng |
| Browser/local device | File đã download | Chính sách thiết bị/retention và thông tin giới hạn |
| Email attachment | Hòm thư người nhận, archive | Thay bằng portal khi phù hợp; chính sách bên nhận |
| Data warehouse/export cache | Snapshot báo cáo | TTL và review scope |
| Vendor import | File hoặc bản ghi đã ingest | Hợp đồng, workflow dừng/xóa và đối soát |
| Backup | Snapshot của object/dataset | Backup retention và kiểm tra restore |
| Audit evidence | Metadata export, quyết định, outcome | Lưu tối thiểu theo nhu cầu giải trình |

### 22.2. Không lưu “tạm” vô hạn

Một thư mục `/tmp/exports` hoặc bucket `reports-archive` dễ thành kho giữ dữ liệu vô hạn nếu thiếu owner/TTL. Đặt retention cụ thể theo loại export, dựa trên mục đích/điều kiện và yêu cầu liên quan; kiểm tra job cleanup có hoạt động thật.

### 22.3. Dữ liệu nguồn bị xóa có kéo theo artifact không?

Phải đánh giá theo quyền, phạm vi, nghĩa vụ lưu và quy trình thực tế. Không tự giả định mọi export trong lịch sử phải bị xóa ngay hoặc được giữ mãi. Đối với artifact trong quyền kiểm soát, cần biết **nó chứa dữ liệu nào, của ai, mục đích nào và bản sao nào** để xử lý khi đủ điều kiện.

### 22.4. Restore và quyền đã thay đổi

Một backup khôi phục file trước khi người nhận bị thu hồi quyền hoặc trước khi một yêu cầu xóa được thực hiện có thể làm bản copy xuất hiện lại. Cần test restore kết hợp **replay/đối soát quyết định mới hơn** và chặn tải trước khi quyền được xác minh.

## 23. Audit và bằng chứng: chứng minh đúng phạm vi mà không lưu toàn bộ file

Muốn giải trình một file đã xuất cho ai và với phạm vi nào, tổ chức cần evidence phù hợp. Nhưng không nên sao chép toàn bộ dữ liệu cá nhân vào audit log chỉ để chứng minh đã xuất.

### 23.1. Audit metadata minh họa

~~~json
{
  "export_id": "EXPORT-EXAMPLE-304",
  "processing_activity_id": "course_progress_reporting",
  "purpose_id": "course_management",
  "requester_role_ref": "instructor-ref-17",
  "tenant_ref": "school-a",
  "scope_ref": "class-7-period-2026-11",
  "action": "EXPORT_CLASS_SUMMARY",
  "field_set_id": "class_completion_summary_v3",
  "policy_version": "2026.11",
  "format": "csv",
  "row_count": 12,
  "artifact_ref": "restricted-object-ref-304",
  "artifact_integrity_ref": "restricted-checksum-ref-304",
  "request_at": "2026-11-30T03:10:00Z",
  "generated_at": "2026-11-30T03:12:00Z",
  "expires_at": "SET_BY_APPROVED_RETENTION_POLICY",
  "status": "READY",
  "download_recipient_verified": false,
  "raw_personal_payload_logged": false
}
~~~

Dữ liệu giả cho học tập. `requester_role_ref`, `scope_ref` và `artifact_ref` vẫn có thể liên kết tới cá nhân, cần phân quyền và retention.

### 23.2. Các nhóm evidence

- **Quyết định:** action, mục đích, phạm vi, người nhận, policy version và điều kiện.
- **Thực thi:** job ID, dữ liệu nguồn/phạm vi, số hàng/trường, validation outcome.
- **Artifact:** object reference, định dạng, version, checksum/integrity nếu phù hợp.
- **Giao file:** thời điểm download hoặc transfer, người nhận đã xác minh, kết quả.
- **Vòng đời:** TTL, revoke, cleanup, kết quả đối soát.
- **Ngoại lệ/sự cố:** phát hiện dữ liệu thừa, sai người nhận, việc khắc phục và retest.

### 23.3. Không suy kết luận quá mức

- `EXPORT_CREATED` không chứng minh file đã được tải.
- `DOWNLOAD_STARTED` không chắc người nhận nhận đủ file.
- `EMAIL_SENT` không chắc email đến đúng người.
- `LINK_REVOKED` không xóa bản đã tải.
- `ARTIFACT_DELETED` không đồng nghĩa xóa mọi bản ở email, vendor và backup.
- `CSV_SANITIZED` không tự chứng minh người nhận có quyền và việc chia sẻ hợp pháp.

## 24. RACI cho hoạt động xuất và chia sẻ

Một nhiệm vụ export có thể đi qua Product, Data, Engineering, Privacy, Legal, Security, Operations, Vendor và Business Owner. Trách nhiệm cần rõ ở **từng đầu ra**.

| Đầu ra | A gợi ý | R gợi ý | C/I quan trọng |
| --- | --- | --- | --- |
| Định nghĩa mục đích và nhu cầu báo cáo | Processing Owner | Product/Business Analyst | Privacy, Legal |
| Xác định điều kiện xuất/chia sẻ áp dụng | Processing Owner | Privacy + Legal | Data Owner, DPO nếu có |
| Quy định row/field scope và dữ liệu tối thiểu | Data/Processing Owner | Engineering + Data Team | Privacy, Security |
| Thiết kế file schema và làm sạch nội dung | Engineering Owner | Export/Reporting Team | Data Owner, Security |
| Đánh giá recipient/vendor và hợp đồng | Vendor/Processing Owner | Vendor Ops + Legal | Privacy, Security |
| Bảo vệ object storage, link và download API | Security/Platform Owner | Platform + Engineering | Privacy |
| Triển khai cleanup, retention và backup control | Data Platform Owner | Operations + Engineering | Privacy, Legal |
| Đáp ứng yêu cầu quyền dữ liệu | Privacy Rights Owner | Rights Team + Service Owners | Legal, DPO khi áp dụng |
| Xử lý gửi nhầm/lộ bản export | Incident Owner | Security + Privacy + Operations | Legal, Business Owner |
| Kiểm chứng audit, test và release gate | Engineering/Control Owner | QA + Data + Security | Privacy |
| Review định kỳ mẫu báo cáo và bên nhận | Processing Owner | Data Owner + Privacy | Security, Legal |

Mỗi hàng cần **một A có thẩm quyền trong phạm vi đầu ra** và người R có khả năng thực hiện. Đây là RACI minh họa; nghĩa vụ pháp lý của tổ chức không tự chuyển cho người A trong bảng.

### 24.1. Phân biệt chủ hoạt động với người tạo file

Một Data Engineer có thể là R cho job tạo PDF, nhưng không tự được quyết định **lý do pháp lý và người nhận**. Một Processing Owner có thể là A cho mục đích nhưng không có quyền bỏ qua kiểm soát kỹ thuật hoặc đánh giá bắt buộc.

## 25. Mẫu hợp đồng xuất dữ liệu (export contract)

Một **export contract** là mô tả có version về loại dữ liệu, scope, trường, định dạng, người nhận, điều kiện và vòng đời. Nó giúp ngăn nhóm báo cáo tự mở rộng tập dữ liệu qua thời gian.

~~~yaml
export_type: class_completion_summary
export_version: "3.0"
processing_activity_id: course_progress_reporting
purpose_id: course_management

legal_and_governance:
  applicable_conditions_ref: APPROVED_REVIEW_REQUIRED
  controller_processor_role_ref: ACTIVITY_ROLE_ASSESSMENT_REQUIRED
  approval_policy_ref: APPROVED_EXPORT_POLICY_REQUIRED

request:
  action: EXPORT_CLASS_SUMMARY
  allowed_requester_roles:
    - assigned_instructor
    - authorized_tenant_reporting_admin
  require_trusted_tenant_context: true
  require_current_class_assignment: true
  max_scope: assigned_classes_only
  requested_period: bounded

data:
  source: learner_progress
  row_scope: verified_tenant_and_assigned_class
  allowed_fields:
    - class_reference
    - course_category
    - reporting_period
    - learner_count
    - completed_count
    - completion_rate
  prohibited_fields:
    - raw_email
    - phone_number
    - private_support_note
    - precise_ip
    - device_fingerprint
    - raw_auth_token
  aggregate_only: true
  small_group_disclosure_control: REQUIRED

formats:
  - csv
  - pdf

delivery:
  channel: authenticated_download
  recipient_revalidation_at_download: true
  private_object_storage: true
  artifact_ttl: APPROVED_RETENTION_REQUIRED
  allow_public_link: false
  allow_unapproved_email_attachment: false

security:
  validate_row_field_and_group_scope: true
  prevent_csv_formula_interpretation: true
  sanitize_document_metadata: true
  audit_download_without_full_payload: true

governance:
  accountable_owner: course_reporting_owner
  review_on:
    - new_field_or_filter
    - new_recipient_or_vendor
    - tenant_role_change
    - retention_change
    - legal_or_policy_change
~~~

Các giá trị `REQUIRED` chỉ ra việc **chưa có quyết định hoặc cấu hình được duyệt**. Không được đưa nguyên template vào production rồi xem như đã tuân thủ.

### 25.1. Vì sao cần version?

Nếu `v3.0` bổ sung điểm trung bình theo nhóm, phải review suy luận nhóm nhỏ và trường nguồn. Một job tạo theo version cũ không được tự chuyển sang schema mới mà bỏ qua đánh giá.

## 26. API tạo và tải file: mã giả phòng lỗi thường gặp

### 26.1. Yêu cầu export

~~~http
POST /v1/reports/class-completion/exports
Authorization: Bearer <verified-token>
Content-Type: application/json

{
  "class_id": "class-7",
  "period": "2026-11",
  "format": "csv"
}
~~~

Server không tin rằng `class-7` thuộc tenant hợp lệ chỉ vì client gửi ID. Không cho client đặt `include_private_notes=true` để vượt field set.

### 26.2. Mã giả đặt job

~~~text
function requestReportExport(auth, input):
    actor = requireAuthenticatedActor(auth)

    reportPolicy = loadApprovedExportContract(
        "class_completion_summary",
        currentVersion = true
    )

    scope = resolveAndVerifyScope(
        actor,
        input.class_id,
        input.period,
        reportPolicy
    )

    decision = authorize(
        subject = actor,
        action = EXPORT_CLASS_SUMMARY,
        resource = scope,
        purpose = reportPolicy.purposeId
    )

    if decision != ALLOW:
        return DENIED

    export = createExportRecord(
        actorReference = actor.auditRef,
        scopeReference = scope.ref,
        contractVersion = reportPolicy.version,
        format = input.format,
        status = QUEUED
    )

    enqueueOnlyExportReference(export.id)
    return { export_id: export.id, status: QUEUED }
~~~

### 26.3. Mã giả worker

~~~text
function generateExport(exportId):
    job = loadExportRecord(exportId)
    policy = loadPinnedOrCurrentPolicyAsRequired(job)

    if not revalidateExportAuthorization(job, policy):
        mark(job, REVOKED_OR_DENIED)
        return

    rows = queryOnlyAuthorizedRows(job.verifiedScope, policy)
    output = applyFieldAllowlistAndAggregate(rows, policy)

    if violatesSmallGroupDisclosureControls(output, policy):
        mark(job, QUARANTINED)
        return

    file = serializeSafely(output, policy.format)
    validateFilePackage(file, policy)

    objectRef = storePrivateArtifact(
        file,
        retention = policy.approvedArtifactRetention
    )

    saveArtifactReferenceAndMinimalEvidence(job, objectRef)
    mark(job, READY)
~~~

### 26.4. Mã giả download

~~~text
function downloadExport(auth, exportId):
    actor = requireAuthenticatedActor(auth)
    job = loadExportMetadata(exportId)

    if job.status != READY or job.isExpired():
        return NOT_AVAILABLE

    if not authorizeCurrentRecipient(actor, job):
        return NOT_AVAILABLE

    if not artifactStillMatchesApprovedPolicy(job):
        return NOT_AVAILABLE

    recordMinimalDownloadAudit(actor, job)
    return streamPrivateArtifact(job.artifactRef)
~~~

**Đây là mã giả thiết kế**, không phải mã production. Trong hệ thống thật cần quản lý transaction, concurrency, lỗi, object cleanup, đồng bộ quyền, retry, checksum và chính sách lỗi để không làm lộ tồn tại của export người khác.

### 26.5. Tránh IDOR/BOLA ở download

Endpoint `GET /exports/{id}` phải xác minh người gọi được xem chính export đó. Một export ID ngẫu nhiên **không thay** kiểm tra owner/tenant/recipient/action.

## 27. Mối nguy khi dùng file làm input cho AI, BI hoặc notebook

Sau khi export, người nhận có thể tải vào:

- Công cụ bảng tính hoặc BI.
- Notebook dữ liệu.
- AI assistant hoặc dịch vụ phân tích.
- Công cụ marketing.
- Cloud cá nhân.
- Repository hoặc ticket hỗ trợ.

Một file được tạo cho **báo cáo lớp học** không được tự dùng cho huấn luyện mô hình, quảng cáo hoặc dự án riêng.

### 27.1. Xem mọi bên nhận mới là thay đổi luồng dữ liệu

Trước khi đưa file sang công cụ mới, cần kiểm tra:

- Công cụ và tài khoản đã được phê duyệt chưa?
- Mục đích mới có phù hợp, có điều kiện xử lý và thông báo cần thiết không?
- Có thể dùng file tổng hợp/giả lập/thông tin đã giảm thay không?
- Bên nhận lưu dữ liệu, dùng cho mục đích khác, chia sẻ với subprocessor thế nào?
- Quyền, retention và khả năng xóa/dừng xử lý có được quản trị không?
- Output sinh từ AI/BI có còn dữ liệu cá nhân hoặc suy luận nhạy cảm không?

### 27.2. Không coi “chỉ dùng nội bộ” là miễn quản trị

Một dashboard BI được mở cho toàn công ty hoặc notebook chia sẻ rộng vẫn có thể tiết lộ dữ liệu vượt nhiệm vụ. Phải áp **need-to-know, dataset permissions, export rights và purpose limitations**.

## 28. Sự cố gửi nhầm hoặc xuất thừa: ứng phó có bằng chứng

Một export có thể rò dữ liệu khi:

- Chọn sai tenant/class.
- Gửi email nhầm người.
- Link chia sẻ công khai.
- Ẩn sheet thay vì loại raw data.
- CSV chứa trường nhạy cảm hoặc giá trị có công thức.
- API download không kiểm tra owner.
- Job định kỳ gửi cho nhân viên đã nghỉ.
- Vendor nhận file ngoài data contract.
- Artifact không được xóa sau hạn.
- Báo cáo nhóm nhỏ lộ dữ liệu cá nhân.

### 28.1. Quy trình xử lý minh họa

1. **Phát hiện và ghi nhận:** biết file nào, thời điểm, ai yêu cầu, nguồn và bên nhận có thể có.
2. **Chặn tiếp diễn:** dừng job, vô hiệu download/link, hạn quyền và kênh gửi khi có thể.
3. **Bảo vệ bằng chứng:** lưu audit metadata và artifact cần thiết theo quy trình an toàn, không phân phối lại file cho quá nhiều người.
4. **Đánh giá phạm vi:** loại dữ liệu, số/chủ thể, nhóm nhạy cảm, các bản sao và các lần tải đã xảy ra.
5. **Đánh giá tác động:** rủi ro với cá nhân, khả năng nhận diện, hậu quả và mức kiểm soát.
6. **Legal/Privacy review:** xác định nghĩa vụ thông báo/báo cáo/sự cố theo luật và hợp đồng áp dụng.
7. **Liên hệ bên nhận khi phù hợp:** yêu cầu dừng sử dụng, xóa/thu hồi và xác nhận phạm vi thực tế.
8. **Khắc phục kỹ thuật:** sửa row/field policy, recipient check, export schema hoặc retention.
9. **Kiểm thử hồi quy:** kiểm tra mọi đường tương tự, kể cả cache/export định kỳ.
10. **Kết luận có giới hạn:** ghi điều đã biết, điều chưa thể xác minh và kế hoạch tiếp theo.

### 28.2. Không hứa “đã thu hồi toàn bộ”

Nếu file đã được tải hoặc gửi qua email, việc vô hiệu link không chứng minh mọi bản copy đã biến mất. Báo cáo sự cố phải phân biệt:

`LINK_REVOKED` ≠ `REMOTE_FILE_DELETED` ≠ `ALL_COPIES_VERIFIED_GONE`.

### 28.3. Sự cố có thể xuất phát từ thiết kế quá rộng

Đừng chỉ quy lỗi nhân viên “đã nhấn Export”. Nếu dashboard cho mọi Support tải toàn bộ người học mà không cần case, tổ chức phải xem lại quyền và thiết kế, không chỉ yêu cầu đào tạo lại.

## 29. Đánh giá rủi ro privacy cho file và báo cáo

Một ma trận rủi ro có thể giúp ưu tiên, nhưng **không thay kiểm tra điều kiện pháp lý bắt buộc**.

| Kịch bản | Hậu quả có thể xảy ra | Biện pháp cần xem |
| --- | --- | --- |
| Báo cáo cross-tenant | Tiết lộ dữ liệu học viên của khách hàng khác | Row/tenant policy, negative tests |
| Export chứa cột thừa | Dữ liệu nhạy cảm ngoài mục đích | Field allowlist và file inspection |
| Nhóm báo cáo quá nhỏ | Suy ra điểm/thuộc tính cá nhân | Suppression, limit filters, aggregation review |
| Link download bị chuyển tiếp | Người không có quyền nhận file | Authenticated gateway, TTL, revalidation |
| File gửi email nhầm | Tiết lộ nội dung cho người khác | Recipient verification, portal thay attachment |
| Worker lưu tạm vô hạn | Tăng bản sao và bề mặt lộ | Artifact lifecycle và cleanup test |
| Vendor giữ dữ liệu quá hạn | Hồ sơ cá nhân bị xử lý kéo dài | Contract, retention, reconciliation |
| Export theo role cũ | Nhân viên nghỉ việc vẫn nhận dữ liệu | Revalidation job và recipient theo kỳ |
| PDF che bằng hình đen | Văn bản nhạy cảm vẫn trích xuất | Redaction thật và kiểm tra cấu trúc |
| XLSX hidden raw sheet | Dữ liệu chi tiết bị lộ | Generate clean workbook, inspect all parts |
| CSV formula interpretation | Công cụ của người nhận thực thi/diễn giải ô bất ngờ | Safe serialization, spreadsheet import tests |
| DSAR gửi nhầm người | Dữ liệu cá nhân tới bên không có quyền | Identity verification, secure delivery |
| Backup khôi phục artifact đã xóa | File xuất cũ lại có thể truy cập | Restore test và policy reconciliation |

### 29.1. Quy tắc ưu tiên

Một export chứa dữ liệu nhạy cảm của một người có thể gây hậu quả nghiêm trọng, dù chỉ một file. Không dùng số lượng bản ghi hoặc tác động tài chính với doanh nghiệp làm thước đo duy nhất.

### 29.2. PIA/DPIA khi cần

Xem đánh giá tác động chuyên sâu khi quy mô, loại dữ liệu, profiling, nhóm dễ bị tổn thương, chia sẻ, chuyển dữ liệu hoặc tác động dự kiến có thể gây rủi ro cao và luật áp dụng đòi hỏi. **Một file DPIA đã ký không chứng minh cấu hình export và quyền download đang hoạt động đúng**; cần bằng chứng kỹ thuật.

## 30. Ma trận kiểm thử export end-to-end

| Test case | Kết quả mong đợi |
| --- | --- |
| Learner A yêu cầu export nghiệp vụ của B | Server không tạo file ngoài quyền |
| Giảng viên T export lớp được phân công | Chỉ scope lớp/tenant/thời kỳ hợp lệ |
| T thay `class_id` sang lớp khác | Từ chối trước query hoặc không lộ dữ liệu |
| T chọn filter vượt phạm vi | Không trả count/preview ngoài row scope |
| Tenant A dùng export ID của tenant B | Download bị từ chối dù biết ID |
| Quyền người nhận mất sau lúc đặt job | Revalidation theo policy trước tạo/tải |
| File CSV có ô bắt đầu bằng `=` | Không bị diễn giải thành công thức ngoài ý định trong công cụ mục tiêu |
| Giá trị có dấu phẩy, dấu quote và xuống dòng | File parse chính xác, không lệch hàng |
| XLSX có hidden sheet/pivot cache | Không chứa raw dữ liệu ngoài allowlist |
| PDF redaction được áp dụng | Văn bản bị che không còn trích xuất theo kiểm tra |
| JSON có nested field mới | Schema allowlist chặn field chưa duyệt |
| ZIP gồm nhiều file | Không có file thừa, path và metadata nhạy cảm |
| Nhóm thống kê có 1 người | Hạn/suppress theo chính sách được kiểm thử |
| Hai báo cáo giao nhau | Không suy ra dữ liệu bị hạn qua chênh lệch dễ đoán trong phạm vi đánh giá |
| Download link hết hạn | Không thể tải tiếp qua đường được quản trị |
| Link bị thu hồi | Tải mới bị chặn; không tuyên bố xóa file đã nhận |
| Object bucket bị cấu hình public | Security test phát hiện/chặn phát hành |
| Exporter dùng role bypass RLS | Policy đường batch vẫn có kiểm soát; không tạo file ngoài quyền |
| Worker chết khi đang ghi | File tạm/partial không phát hành, cleanup có kết quả |
| Retry request nhiều lần | Không tạo bản sao thừa không kiểm soát |
| Job định kỳ với người nhận đã rời tổ chức | Không gửi kỳ mới tới người không còn quyền |
| Email group đổi thành viên | Scope recipient được xác minh theo policy |
| Vendor chỉ trả Accepted | Không ghi trạng thái Applied khi chưa có bằng chứng |
| Dữ liệu được xóa ở nguồn | Artifact tồn tại được xử lý theo quyền/retention áp dụng |
| Backup restore artifact cũ | Không mở lại quyền tải đã hết hoặc bị thu hồi |
| Audit khi export | Có hành động, phạm vi, bên nhận và outcome, không log full payload |
| Browser/SDK theo dõi tải | Không làm lộ URL token hoặc nội dung file cho analytics |
| Người dùng đổi tenant trong một session | Không tải nhầm artifact/recipient tenant khác |
| Admin tải file cho điều tra | Có nhiệm vụ, quyền tạm, phạm vi, audit và retention phù hợp |
| Báo cáo chứa dữ liệu trẻ em | Có quyền/điều kiện và giảm dữ liệu phù hợp với tác động |

### 30.1. Tính đầy đủ của test

Một test `PASS` cần ghi:

- Build/export contract version.
- Policy version và role/tenant.
- Định dạng file.
- Tập trường và điều kiện lọc.
- Môi trường và nơi lưu.
- Kết quả kiểm tra file **thực tế**, không chỉ API status.
- Thời điểm, owner, evidence và giới hạn chưa kiểm tra.

Không suy ra production đạt chỉ vì một unit test trên file giả chưa kiểm tra object storage, vendor hoặc điều kiện quyền.

### 30.2. Negative tests quan trọng

Thử người **không được quyền**, ID khác tenant, quyền bị thu hồi, trường không có trong allowlist, report nhóm nhỏ và file do worker chạy với quyền rộng. Những case này thường phát hiện lỗ hổng không thấy trong happy path.

## 31. Tình huống tổng hợp: báo cáo tiến độ cho khách hàng LearningHub

### 31.1. Bối cảnh giả định

`LearningHub` có hai khách hàng tổ chức: `School-A` và `School-B`. School-A đề nghị hệ thống gửi báo cáo tiến độ hàng tháng cho người phụ trách đào tạo. Product ban đầu muốn xuất:

~~~csv
tenant_id,learner_id,full_name,email,course_id,score,progress,staff_note,last_login_ip
school-a,L-1,Example A,example-a@test.invalid,C-101,82,COMPLETED,internal-note,192.0.2.10
~~~

Đây là dữ liệu **hoàn toàn giả lập**. Các trường `staff_note` và `last_login_ip` không tự cần thiết cho việc xem tỷ lệ hoàn thành. Email và tên có thể cũng không cần nếu báo cáo chỉ là thống kê.

### 31.2. Mục đích thật sự

Khách hàng muốn biết:

- Trong từng khóa học, bao nhiêu người được ghi danh.
- Bao nhiêu người hoàn thành trong tháng.
- Tỷ lệ hoàn thành.
- Những lớp nào cần thêm hỗ trợ.

Không yêu cầu chi tiết mỗi bài của từng học viên, địa chỉ IP hoặc ghi chú hỗ trợ.

### 31.3. Thiết kế lại dữ liệu

| Thành phần | Phương án ban đầu | Phương án giảm dữ liệu |
| --- | --- | --- |
| Đối tượng | Mọi learner thuộc tenant | Chỉ enrollment/course trong phạm vi báo cáo được duyệt |
| Trường | Tên, email, điểm, IP, ghi chú | Class/course reference, số lượng, completion rate |
| Thời gian | Mọi lịch sử | Kỳ tháng được yêu cầu |
| Người nhận | Email phân phối cũ | Recipient registry đã xác minh tại kỳ gửi |
| Giao file | CSV đính kèm | Portal được xác thực và tải có hạn |
| Storage | Bucket chung không TTL | Private storage có retention/cleanup |
| Quyền | Có role tenant admin là đủ | Action `EXPORT_SUMMARY` + scope/role hiện hành |
| Nhóm nhỏ | Xuất tất cả | Kiểm soát suy luận nhóm nhỏ và differencing |
| Evidence | Ghi `export done` | Contract, policy, file validation, download/cleanup audit |

### 31.4. Điểm cần quyết định về khách hàng SaaS

Không tự kết luận School-A được phép nhận tất cả dữ liệu chỉ vì “là khách hàng”. Cần xác định vai trò pháp lý các bên đối với hoạt động, phạm vi hợp đồng, quyền của người quản trị khách hàng và những điều kiện áp dụng. Nếu yêu cầu mới mở rộng mục đích hoặc trường dữ liệu, **phải review trước khi thực hiện**.

### 31.5. Rủi ro từ nhóm nhỏ

Giả sử `CLASS-7` chỉ có một học viên, báo cáo hoàn thành của lớp ấy vẫn có thể tiết lộ tình trạng của người đó. LearningHub cần áp dụng quy tắc giảm suy luận phù hợp và xem cả khả năng kết hợp nhiều báo cáo theo tháng.

### 31.6. Quy trình release

1. Processing Owner xác nhận mục đích/phạm vi.
2. Privacy/Legal xem nghĩa vụ và vai trò các bên.
3. Data Owner xây dataset/reporting contract.
4. Engineering giới hạn row/field và chuẩn hóa file.
5. Security/Platform bảo vệ artifact/link/recipient.
6. QA chạy negative tests và kiểm tra CSV/PDF/XLSX được hỗ trợ.
7. Operations thiết lập retention và giám sát.
8. Người có thẩm quyền xem bằng chứng và quyết định phát hành.
9. Mọi kỳ báo cáo xác minh lại người nhận và trạng thái quyền.
10. Khi đổi schema, vendor, mục đích, người nhận hoặc thời hạn, mở lại review.

### 31.7. Sự cố giả định sau khi phát hành

Nhóm phát hiện một bản XLSX dùng template cũ có sheet `RawLearners` bị ẩn chứa email của toàn bộ School-A. File đã được tải bởi hai tài khoản.

Cách xử lý không phải chỉ “xóa sheet và tải lại”. Cần:

- Chặn download bản lỗi và kiểm tra file tương tự.
- Xác định **hai tài khoản đã tải**, không suy đoán ai đã mở nội dung.
- Đánh giá nhóm dữ liệu, phạm vi và hậu quả.
- Phối hợp với bên nhận để hạn chế tiếp tục dùng/tiết lộ và thu thập xác nhận phù hợp.
- Đánh giá nghĩa vụ sự cố, thông báo/báo cáo nếu áp dụng.
- Tạo file sạch mới từ schema allowlist, không copy workbook cũ.
- Kiểm tra hidden sheets, pivot caches, metadata và file tạm.
- Ghi audit, findings, owner, remediation và retest.

**Kết luận:** một file báo cáo có thể phá vỡ các ranh giới bảo vệ ngay cả khi dashboard đúng, nếu quá trình serialize/delivery không được coi là một phần của thiết kế privacy.

## 32. Bài tập thực hành

### Bài tập A — Chọn dữ liệu tối thiểu

Một khách hàng tổ chức yêu cầu: “Cho tôi báo cáo các phòng ban có tỷ lệ hoàn thành thấp để sắp xếp đào tạo bổ sung”.

Các trường sẵn có:

`employee_id`, `full_name`, `email`, `phone`, `department`, `course`, `completion_status`, `score`, `precise_login_time`, `device_ip`, `support_note`.

Hãy thực hiện:

1. Mô tả mục đích và đầu ra đo lường.
2. Chọn những trường thật sự cần ở báo cáo cuối.
3. Chỉ ra trường nào không nên xuất mặc định.
4. Thiết kế báo cáo khi một phòng ban chỉ có một nhân viên.
5. Xác định người được phép yêu cầu/tải theo vai trò và quyền hiện hành.
6. Chọn cách giao dữ liệu và retention.
7. Nêu các nguồn dữ liệu/bên nhận phải xem trong data map.
8. Viết test bảo đảm các trường nhạy cảm không lọt vào file.

### Bài tập B — Thiết kế hệ thống export bất đồng bộ

Yêu cầu:

- Người dùng có thể chọn định dạng CSV hoặc PDF.
- Tạo file có thể mất vài phút.
- Link phải hết hạn và quyền có thể thay đổi trong lúc job chạy.
- Báo cáo không được chứa thông tin người học ngoài lớp.
- Nếu job lỗi phải dọn file tạm.
- Hệ thống cần giải trình ai đã yêu cầu và tải.

Hãy thiết kế:

1. Các trạng thái job và ý nghĩa.
2. Các điểm kiểm tra authorization.
3. Payload queue tối thiểu.
4. Đường lưu file và phân quyền.
5. Cơ chế download không lộ export của người khác.
6. Cleanup/TTL và backup considerations.
7. Audit metadata và retention.
8. Test khi requester mất quyền giữa lúc job chạy.
9. Test khi người dùng retry hoặc cancel.
10. Cách mô tả trung thực khả năng revoke.

### Bài tập C — Phân tích một incident

Một quản trị viên gửi email báo cáo tháng có file CSV chứa email và điểm của một lớp tới địa chỉ nhập sai. Sau 10 phút, nhân viên phát hiện và dùng chức năng “Recall” của mail client.

Hãy trả lời:

- Có thể kết luận người nhận chưa xem file không?
- Cần thu thập bằng chứng gì, giới hạn ra sao?
- Có nên gửi email tiếp chứa file gốc để hỏi người nhận không?
- Cần ngăn các kỳ báo cáo sau thế nào?
- Quy trình Privacy/Legal/Security/Business Owner đánh giá những gì?
- Làm sao xác định khả năng phát sinh nghĩa vụ thông báo?
- Những biện pháp thiết kế nào giảm khả năng lặp lại?
- Điều gì không thể bảo đảm sau khi file đã rời tổ chức?

### Gợi ý phân tích

**Trọng tâm không phải làm phức tạp thao tác tải file**, mà là xác định **phạm vi quyền, trường cần, nhóm người bị ảnh hưởng, người nhận hợp lệ và vòng đời bản sao**. Một sự cố cần được đánh giá theo bằng chứng, không suy đoán rằng chức năng Recall hoặc link hết hạn đã xóa mọi bản copy.

## 33. Checklist triển khai xuất file và báo cáo

### Mục đích và điều kiện xử lý

- [ ] Mục đích và người nhận của từng loại export được xác định.
- [ ] Có phân biệt export nghiệp vụ, báo cáo khách hàng, vendor transfer, công bố và quyền dữ liệu.
- [ ] Căn cứ/điều kiện xử lý và nghĩa vụ pháp lý/hợp đồng đã được đánh giá khi áp dụng.
- [ ] Đã xem liệu có thể dùng báo cáo tổng hợp hoặc portal thay file mức cá nhân không.
- [ ] Export contract và data map có owner/version; thay đổi schema kích hoạt review.

### Phạm vi bản ghi và trường

- [ ] Tenant, class, case, owner và thời kỳ được xác minh từ nguồn tin cậy.
- [ ] VIEW, EXPORT, SHARE, PUBLISH và DELETE có quyền riêng khi cần.
- [ ] Field allowlist áp dụng ngay tại query/transform; không xuất `SELECT *`.
- [ ] Không có file, sheet, nested field, pivot cache hoặc metadata chứa dữ liệu thừa.
- [ ] Nhóm nhỏ, filter, differencing và rủi ro nhận diện lại được đánh giá.
- [ ] Dữ liệu dẫn xuất/nhạy cảm được xem xét riêng.

### Định dạng và kiểm tra nội dung

- [ ] CSV được serialize đúng và kiểm thử an toàn với công thức.
- [ ] XLSX không có hidden raw sheets, comments, external links hoặc caches ngoài phạm vi.
- [ ] PDF redaction loại nội dung thật, không chỉ che hình.
- [ ] JSON dùng schema có version và field allowlist.
- [ ] ZIP không gộp file tạm/log và không lộ metadata nhạy cảm.
- [ ] File thực tế được kiểm tra, không chỉ tin API status `READY`.

### Lưu, giao và thu hồi

- [ ] Artifact lưu ở nơi private với quyền tối thiểu và mã hóa phù hợp.
- [ ] Link download được giới hạn và kiểm tra người nhận hiện hành.
- [ ] Không gửi URL token trong log/analytics hoặc dùng link public ngoài chủ đích.
- [ ] Email recipient và distribution list được xác minh theo kỳ.
- [ ] Có TTL/cleanup cho file tạm, object, cache và link.
- [ ] Retention của vendor, email, backup và dữ liệu dẫn xuất được đánh giá trong phạm vi.
- [ ] Tuyên bố về revoke/xóa phản ánh đúng khả năng kỹ thuật; không hứa xóa mọi bản đã tải.

### Vận hành và bằng chứng

- [ ] Export job có trạng thái, idempotency, cancel/retry và owner rõ.
- [ ] Authorization được xét lại ở điểm cần thiết khi job chạy hoặc download.
- [ ] Có audit metadata về action, scope, recipient, policy, artifact và outcome.
- [ ] Không log nguyên nội dung cá nhân/token/file để phục vụ audit chung.
- [ ] Có test BOLA/IDOR, cross-tenant, field leaks, nhóm nhỏ, file metadata và download.
- [ ] Có quy trình xử lý gửi nhầm hoặc xuất thừa và đánh giá nghĩa vụ sự cố.
- [ ] Có review định kỳ về người nhận, quyền, vendor, dữ liệu và file đang tồn tại.
- [ ] Rủi ro cao được chuyển sang đánh giá tác động sâu hơn khi cần theo luật áp dụng.

## Tài liệu tham khảo định hướng

- **GDPR — Regulation (EU) 2016/679:** [Văn bản chính thức tại EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/). Xem các nguyên tắc mục đích/tối thiểu hóa/an ninh, quyền truy cập Điều 15, quyền chuyển dữ liệu Điều 20, bảo vệ theo thiết kế Điều 25 và các nghĩa vụ liên quan khi áp dụng.
- **EDPB:** [Hướng dẫn chính thức của European Data Protection Board](https://www.edpb.europa.eu/) để tham khảo minh bạch, quyền, vai trò bên kiểm soát/bên xử lý và đánh giá tác động trong phạm vi GDPR.
- **OWASP API Security Top 10:** [OWASP API Security](https://owasp.org/API-Security/) — kiểm tra BOLA/IDOR, dữ liệu object/field vượt quyền, quyền download và endpoints export.
- **OWASP Cheat Sheet Series:** [Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/) — deny-by-default, least privilege, đối chiếu quyền ở từng request và các đường dữ liệu phụ.
- **OWASP CSV Injection:** Tham khảo tài liệu tại [OWASP](https://owasp.org/www-community/attacks/CSV_Injection) để hiểu xử lý nội dung do người dùng kiểm soát trong file CSV mở bằng công cụ bảng tính; luôn test đúng workflow đích.
- **NIST Privacy Framework:** [NIST](https://www.nist.gov/privacy-framework) — khung tham khảo quản trị rủi ro privacy và kiểm soát ở vòng đời dữ liệu.
- **Việt Nam:** Đối chiếu Luật Bảo vệ dữ liệu cá nhân số **91/2025/QH15**, các quy định chi tiết, pháp luật chuyên ngành và điều kiện có hiệu lực **tại thời điểm xử lý**. Không tự dùng một mẫu export contract hoặc cấu hình kỹ thuật để kết luận đã đáp ứng toàn bộ nghĩa vụ.

Các tài liệu trên phục vụ nghiên cứu. **Thẩm quyền cung cấp, phạm vi quyền, điều kiện chuyển/chia sẻ, lưu giữ và nghĩa vụ sự cố phụ thuộc pháp luật, loại hoạt động và vai trò pháp lý thực tế**; cần được đánh giá thay vì áp một ma trận cố định cho mọi tổ chức.

## Ghi nhớ

**Xuất dữ liệu qua file và báo cáo là một hoạt động xử lý và có thể là tiết lộ dữ liệu, không đơn thuần là tính năng tạo CSV/PDF.** Hãy bắt đầu từ **mục đích và bên nhận**, chỉ truy vấn **bản ghi và trường cần thiết**, cân nhắc tổng hợp và rủi ro suy luận nhóm nhỏ, rồi kiểm tra **cấu trúc file thực tế** trước khi phát hành. Đừng để XLSX có sheet ẩn, PDF che giả, CSV bị diễn giải thành công thức hoặc JSON tự serialize field mới phá ranh giới quyền. Quản lý **job bất đồng bộ, object storage, download, email, link chia sẻ, vendor, retention và backup** như một chuỗi kiểm soát thống nhất; dùng audit tối thiểu và negative tests để chứng minh kết quả. Cuối cùng, **thu hồi link không đồng nghĩa xóa mọi bản sao đã tải**, và file được chia sẻ hợp lệ cho một mục đích không tự được phép dùng cho mục đích khác. Privacy by Design cần làm cho dữ liệu tối thiểu đến đúng người ngay từ đầu, thay vì cố thu hồi một bản sao đã lan rộng.
