# Xóa, hủy và kết thúc xử lý

Một người học đóng tài khoản trên nền tảng đào tạo. Giao diện lập tức hiển thị “Tài khoản đã xóa”, nhưng bản ghi tiến độ vẫn tồn tại ở kho phân tích, ảnh đại diện còn trong bộ nhớ đệm, email còn ở nhà cung cấp gửi thông báo và bản sao lưu có thể khôi phục dữ liệu cũ. Nếu hệ thống chỉ xóa một dòng trong bảng `users`, việc xử lý dữ liệu cá nhân chưa chắc đã thật sự kết thúc.

Bài thuộc chương **Vòng đời dữ liệu** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Trọng tâm là biến các nguyên tắc về **mục đích xử lý, giảm thu thập, giới hạn lưu giữ, thông báo minh bạch, quyền của chủ thể dữ liệu và Privacy by Design** thành các biện pháp kỹ thuật và quy trình có thể kiểm chứng đối với **xóa, hủy và kết thúc xử lý dữ liệu**. Việc kết thúc xử lý phải được đánh giá xuyên suốt tất cả kho và bên nhận có liên quan, đồng thời tôn trọng các nghĩa vụ lưu giữ hợp lệ.

> **Nguyên tắc cốt lõi:** Kết thúc xử lý là trạng thái cần đạt được của **hoạt động và mục đích sử dụng dữ liệu**, không chỉ là một lệnh `DELETE`. Tổ chức cần biết **dữ liệu nào**, **ở đâu**, **vì sao còn tồn tại**, **ai được giữ hoặc sử dụng**, **khi nào phải xử lý** và **bằng chứng nào xác nhận kết quả**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt xóa logic, xóa vật lý, hủy an toàn, giảm/loại khả năng định danh và kết thúc hoạt động xử lý.
2. Xác định các sự kiện kích hoạt kết thúc xử lý: hết mục đích, hết hạn lưu, yêu cầu hợp lệ của chủ thể, chấm dứt hợp đồng, thay đổi căn cứ hoặc rút lựa chọn khi có hiệu lực.
3. Thiết kế quy tắc lưu giữ theo mục đích, loại dữ liệu, mốc bắt đầu tính hạn và ngoại lệ hợp lệ.
4. Truy vết dữ liệu qua hệ thống chính, cache, log, hàng đợi, search index, kho phân tích, bản sao lưu, bản xuất và bên thứ ba.
5. Thiết kế quy trình xóa an toàn, có thể chạy lại, kiểm soát quyền và xác nhận kết quả trong kiến trúc phân tán.
6. Giải thích cách xử lý các trường hợp phải giữ lại một phần dữ liệu, sao lưu bất biến, sự cố xóa thất bại và bằng chứng kiểm toán.
7. Đề xuất kiểm thử kỹ thuật, chỉ số vận hành và đánh giá tác động quyền riêng tư cho tính năng kết thúc xử lý.

## 2. Xóa, hủy và kết thúc xử lý không hoàn toàn đồng nghĩa

| Khái niệm | Hành động | Điều đạt được | Điểm cần cảnh giác |
| --- | --- | --- | --- |
| **Ẩn khỏi giao diện** | Không hiển thị tài khoản hoặc bản ghi | Người dùng không nhìn thấy dữ liệu tại màn hình đó | Backend và các bản sao có thể còn nguyên |
| **Xóa logic** (*soft delete*) | Gắn trạng thái `deleted`, vô hiệu hóa tài khoản hoặc chặn truy cập | Hệ thống nghiệp vụ thôi dùng bản ghi theo quy tắc | Dữ liệu gốc vẫn tồn tại; cần hạn và cơ chế xử lý tiếp theo |
| **Xóa vật lý** (*hard delete*) | Loại bản ghi hoặc đối tượng khỏi kho lưu theo cơ chế hệ thống | Dữ liệu không còn ở phần lưu trữ logic đang xét | Có thể còn index, replica, log giao dịch, backup và bản xuất |
| **Hủy dữ liệu an toàn** (*secure disposal/destruction*) | Làm cho dữ liệu không thể khôi phục trong mức bảo đảm phù hợp, có thể gồm hủy khóa, ghi đè đúng phương pháp hoặc hủy phương tiện | Giảm khả năng phục hồi dữ liệu đã kết thúc vòng đời | Phương pháp phụ thuộc thiết bị, mã hóa, công nghệ và bản sao |
| **Ẩn danh hóa** (*anonymization*) | Biến đổi dữ liệu nhằm loại khả năng nhận diện cá nhân theo tiêu chí và bối cảnh đánh giá | Có thể duy trì thông tin không còn là dữ liệu cá nhân nếu đạt chuẩn thực tế | Chỉ bỏ tên hoặc băm ID thường chưa đủ; cần đánh giá rủi ro tái định danh |
| **Kết thúc xử lý** | Ngừng các hoạt động xử lý cho một mục đích, xử lý dữ liệu còn lại và mọi ngoại lệ hợp lệ | Mục đích đã kết thúc có trạng thái rõ ràng, có chứng cứ thực thi | Có thể cần ngừng thu, ngừng chia sẻ, hạn chế sử dụng, xóa/hủy hoặc lưu giữ giới hạn |

**Ví dụ:** Người học đóng tài khoản. Xóa logic có thể khóa đăng nhập ngay để tránh phát sinh xử lý mới. Sau đó, công việc xóa vật lý xử lý dữ liệu đã hết căn cứ giữ; một số hóa đơn có thể phải giữ trong phạm vi nghĩa vụ áp dụng và chỉ còn được truy cập theo mục đích hợp lệ. Công việc chỉ hoàn tất khi các kho liên quan và bên nhận đã được đối soát theo kế hoạch.

Không nên khẳng định “đã xóa vĩnh viễn mọi dữ liệu” chỉ dựa trên trạng thái giao diện hoặc một lời gọi API. Cách truyền đạt với chủ thể phải phù hợp với phạm vi và kết quả thực tế.

## 3. Khi nào một hoạt động xử lý cần kết thúc?

Một hệ thống tốt có **sự kiện kích hoạt** thay vì phụ thuộc vào việc nhân viên nhớ xóa thủ công.

| Tình huống | Câu hỏi quyết định | Hoạt động có thể cần thực hiện |
| --- | --- | --- |
| **Đã đạt mục đích** | Dữ liệu còn cần cho mục đích ban đầu không? | Ngừng dùng cho mục đích đó; đánh giá xóa/ẩn danh/lưu giữ khác |
| **Hết hạn lưu giữ** | Mốc hết hạn được tính đúng cho từng nhóm dữ liệu chưa? | Đưa vào hàng đợi xóa hoặc hủy có kiểm chứng |
| **Yêu cầu xóa hợp lệ** | Đã xác minh quyền yêu cầu, phạm vi và ngoại lệ chưa? | Hạn chế/loại dữ liệu liên quan theo nghĩa vụ áp dụng |
| **Rút đồng ý hoặc thay đổi lựa chọn** | Hoạt động nào dựa trên lựa chọn đó, hiệu lực thay đổi ra sao? | Ngừng xử lý thuộc phạm vi lựa chọn, đánh giá dữ liệu đã lưu |
| **Chấm dứt dịch vụ/hợp đồng** | Bên kiểm soát và xử lý còn nghĩa vụ nào, dữ liệu nào phải trả lại? | Ngừng thu/chia sẻ, thu hồi quyền, hoàn trả/xóa/hủy có chứng cứ |
| **Thay đổi hoặc mất căn cứ xử lý** | Còn cơ sở hợp lệ nào cho mục đích này không? | Ngừng hoạt động không còn căn cứ, rà soát lưu giữ |
| **Thay nhà cung cấp/hạ tầng** | Bản sao và quyền tại dịch vụ cũ đã được xử lý chưa? | Di chuyển có kiểm soát; xóa/thu hồi khóa, token, export |
| **Phát hiện dữ liệu thu thập thừa** | Dữ liệu này có từng cần cho mục đích đã duyệt không? | Ngừng thu và loại dữ liệu dư, kiểm tra bên nhận |

Một yêu cầu xóa **không mặc nhiên dẫn đến hủy toàn bộ dữ liệu ngay lập tức**: tùy bối cảnh, tổ chức có thể phải giữ một số chứng từ, hồ sơ giao dịch hoặc thông tin cần thiết cho nghĩa vụ khác. Ngược lại, viện dẫn “có thể cần sau này” không phải cách thay thế việc chứng minh căn cứ và giới hạn lưu giữ.

### 3.1. Tách mục đích trước khi quyết định xóa

Cùng một email có thể xuất hiện trong các hoạt động:

- Xác thực tài khoản học viên;
- Nhắc lịch học;
- Gửi bản tin tiếp thị theo lựa chọn phù hợp;
- Hỗ trợ khách hàng;
- Lưu chứng từ giao dịch.

Khi học viên hủy nhận tiếp thị, cần ngừng xử lý cho **mục đích tiếp thị** theo điều kiện áp dụng, nhưng không nhất thiết xóa ngay email trong hồ sơ học tập đang được vận hành hợp lệ. Khi đóng tài khoản, phải đánh giá lại **từng hoạt động** và những bản sao phát sinh từ chúng.

Không nên triển khai quy tắc “ngừng gửi quảng cáo = xóa mọi bản ghi email trong mọi bảng” nếu việc đó làm mất hồ sơ còn cần cho nghiệp vụ hợp lệ. Cũng không được giữ dữ liệu tiếp thị dưới danh nghĩa hỗ trợ nếu thực tế vẫn dùng để tiếp thị.

## 4. Quy tắc lưu giữ: thiết kế để biết lúc nào cần xóa

Thời hạn lưu giữ là một **quy tắc nghiệp vụ và trách nhiệm giải trình**; kỹ thuật chỉ thực thi quy tắc đã được phê duyệt. Mỗi nhóm dữ liệu cần có tiêu chí hết hạn rõ ràng.

### 4.1. Các thành phần của một quy tắc lưu giữ

| Thành phần | Nội dung cần xác định | Minh họa |
| --- | --- | --- |
| Loại dữ liệu | Bản ghi hoặc nhóm trường thuộc hoạt động nào? | Phiên đăng nhập, ticket hỗ trợ, bài làm, chứng từ thanh toán |
| Mục đích | Giữ để làm gì và có thực sự cần ở cấp cá nhân không? | Khôi phục phiên, trả lời yêu cầu, cấp chứng nhận |
| Mốc tính hạn | Sự kiện nào bắt đầu tính? | Thời điểm tạo, ngày đóng ticket, ngày kết thúc hợp đồng |
| Thời hạn/điều kiện | Giữ đến khi nào và theo quy định nào? | Thời hạn do chính sách được duyệt xác định; không dùng mặc định chung |
| Ngoại lệ | Trường hợp phải tạm giữ có kiểm soát? | Nghĩa vụ lưu giữ hoặc tranh chấp cần đánh giá |
| Đầu ra khi hết hạn | Xóa, hủy, ẩn danh hóa hay hạn chế xử lý? | Xóa bản ghi hoạt động; chỉ giữ thống kê đạt tiêu chí phù hợp |
| Hệ thống bị ảnh hưởng | Có những bản sao và bên nhận nào? | Database, search, cache, analytics, export, processor |
| Chủ sở hữu | Ai duyệt quy tắc, ai thực thi và ai xác nhận? | Chủ dữ liệu, privacy/legal, kỹ thuật và vận hành |

Mẫu khai báo mang tính khái niệm:

```yaml
dataClass: support_ticket
purpose: customer_support
retention:
  startsAt: ticket_closed_at
  duration: APPROVED_POLICY_VALUE
  expiryAction: DELETE_OR_APPROVED_ANONYMIZE
  exception:
    allowLegalHold: true
    requireReasonAndReviewDate: true
owner: support_data_owner
systems:
  - ticket_database
  - search_index
  - analytics_projection
  - approved_processors
```

Các giá trị `APPROVED_POLICY_VALUE` và `DELETE_OR_APPROVED_ANONYMIZE` là **placeholder cho chính sách cần được phê duyệt**, không phải cấu hình chạy được. Không tự đặt một hạn lưu tùy tiện khi chưa biết nghĩa vụ thực tế.

### 4.2. Mốc hết hạn không phải lúc nào cũng là ngày tạo

Ví dụ, ticket hỗ trợ có thể tính từ **ngày đóng yêu cầu**; hồ sơ khóa học có thể dựa trên **ngày kết thúc khóa**; bản ghi đăng nhập phục vụ an ninh có thể dựa trên **ngày ghi sự kiện**. Nếu hệ thống dùng sai mốc, có thể xóa quá sớm hoặc giữ quá lâu.

Cần xử lý các trường hợp thay đổi trạng thái:

- Ticket mở lại: mốc tính hạn có thay đổi không?
- Tài khoản ngừng hoạt động nhưng còn hợp đồng: hạn lưu tính từ đâu?
- Hồ sơ có nhiều mục đích: trường nào có thể xóa theo mục đích đã kết thúc?
- Khi dữ liệu bị đồng bộ trễ: phải dùng thời điểm sự kiện hay thời điểm đồng bộ?
- Khi chuyển kho: có được ghi lại ngày tạo khiến hạn lưu kéo dài vô hạn không?

Quy tắc nên xác định rõ **mốc nghiệp vụ**, múi giờ, định dạng thời gian, độ trễ chấp nhận được và cách xử lý dữ liệu lỗi/thiếu mốc.

## 5. Bản đồ dữ liệu cần xóa: nhiều nơi hơn một database

Một sự kiện “xóa tài khoản” có thể phải đi qua nhiều hệ thống.

```mermaid
flowchart LR
    U["Học viên yêu cầu đóng tài khoản"] --> R["Dịch vụ điều phối yêu cầu"]
    R --> I[("Kho danh tính")]
    R --> P[("Kho tiến độ học")]
    R --> S["Search index"]
    R --> C["Cache/CDN"]
    R --> A[("Analytics / data warehouse")]
    R --> L["Log và hàng đợi"]
    R --> E["Nhà cung cấp email / đối tác"]
    R --> B["Quy trình vòng đời backup"]
    I --> V["Đối soát kết quả"]
    P --> V
    S --> V
    C --> V
    A --> V
    L --> V
    E --> V
    B --> V
```

Đối với mỗi điểm nhận dữ liệu, lập **data inventory** nêu loại thông tin, ID để tìm, mục đích, nơi lưu, quyền truy cập, thời hạn và hình thức xử lý khi hết hạn.

| Vị trí | Dữ liệu có thể còn | Vấn đề thường gặp | Cách tiếp cận |
| --- | --- | --- | --- |
| Database chính | Hồ sơ tài khoản, điểm, bài làm | Chỉ xóa hàng `users`, bỏ sót bảng liên quan | Bản đồ quan hệ, giao dịch, ràng buộc tham chiếu |
| Database replica | Bản sao từ kho chính | Chưa đồng bộ hoặc replica phục hồi từ snapshot cũ | Theo dõi độ trễ, cơ chế phát lại lệnh xóa |
| Object storage | Avatar, tài liệu tải lên, bản xuất | Object không có khóa liên kết hồ sơ | Gắn metadata và chỉ mục sở hữu phù hợp |
| Search index | Nội dung được đánh chỉ mục | Xóa bản gốc nhưng kết quả tìm kiếm vẫn xuất hiện | Event xóa/reindex có đối soát |
| Cache/CDN | Ảnh, phiên, dữ liệu API | TTL dài, cache key khó tra | Invalidate, hạn chế TTL, đánh giá bản sao CDN |
| Queue/event bus | Payload sự kiện, thông báo chờ gửi | Sự kiện cũ phát lại làm tạo bản ghi mới | Giảm PII trong event, tombstone/version và xử lý replay |
| Log/tracing | IP, ID, email, payload lỗi | Log vô tình chứa nội dung cá nhân | Không log thừa từ đầu, retention và quyền phù hợp |
| Analytics/data lake | Sự kiện hành vi, mã giả danh, export | ID khác nhau, nhiều bảng dẫn xuất | Data lineage, mapping và job xóa/biến đổi tương ứng |
| Backup/snapshot | Bản sao theo thời điểm | Khó sửa từng đối tượng trong bản sao bất biến | Chính sách vòng đời, hạn chế truy cập, xử lý khi restore |
| Processor/đối tác | Danh sách gửi thư, dữ liệu hỗ trợ, bản sao phân tích | Không có API hoặc xác nhận xóa | Hợp đồng, quy trình yêu cầu và chứng cứ đối soát |
| Thiết bị người dùng | Dữ liệu offline, cache ứng dụng | Server không trực tiếp kiểm soát từng thiết bị | Thiết kế hết hạn/đồng bộ xóa theo khả năng và phạm vi phù hợp |

**Data lineage** (dòng dõi dữ liệu) rất quan trọng: một bảng không có `user_id` rõ ràng vẫn có thể chứa dữ liệu liên kết qua `device_id`, `ticket_id` hoặc mã giả danh. Khi xóa, phải biết cách tra các ID liên quan hoặc hạn chế ngay từ đầu việc tạo bản sao không thể truy vết.

## 6. Kết thúc xử lý phải bao gồm ngừng thu và ngừng sử dụng

Xóa dữ liệu quá khứ sẽ không có ý nghĩa nếu hệ thống tiếp tục **thu lại dữ liệu mới cho cùng mục đích đã chấm dứt**.

Ví dụ, học viên rút lựa chọn nhận bản tin:

1. Hệ thống cập nhật lựa chọn với phiên bản/thời điểm rõ ràng.
2. Dịch vụ gửi mail không còn chọn học viên vào chiến dịch thuộc phạm vi đó.
3. Hàng đợi đã tạo cần được xử lý theo quy tắc thay đổi lựa chọn (hủy hoặc kiểm tra trước gửi).
4. Dịch vụ phân tích/tiếp thị không tiếp tục thêm sự kiện nhận dạng vào hồ sơ không còn được phép.
5. Dữ liệu lịch sử được đánh giá xóa, hạn chế hoặc lưu theo mục đích/căn cứ còn lại.
6. Có bằng chứng kiểm tra rằng yêu cầu đã có hiệu lực trên các kênh liên quan.

Cần tránh **race condition**: một job gửi mail đã lấy danh sách trước khi người dùng thay đổi lựa chọn. Job nên kiểm tra trạng thái có hiệu lực ở điểm gửi, hoặc có cơ chế chặn các sự kiện đã lỗi thời.

### 6.1. Phân biệt ngừng một mục đích với đóng hoàn toàn tài khoản

- **Ngừng tiếp thị:** không gửi và không dùng dữ liệu cho mục đích tiếp thị nếu không còn cơ sở hợp lệ; các mục đích khác được phân tích riêng.
- **Ngừng khóa học:** kết thúc thu tiến độ cho khóa đó; xem xét lưu điểm/chứng nhận trong phạm vi còn cần.
- **Đóng tài khoản:** chấm dứt quyền truy cập và xử lý dữ liệu theo các nghĩa vụ tương ứng; cần xử lý token, phiên đăng nhập, khóa API, dữ liệu dẫn xuất.
- **Hết hợp đồng với tổ chức:** ngừng chia sẻ, thu hồi quyền tenant, xác định dữ liệu phải trả/xóa và bản sao của các bên.

Chỉ “xóa phần người dùng nhìn thấy” sẽ không giải quyết được các hoạt động chưa bị dừng.

## 7. Mô hình trạng thái cho một yêu cầu xóa

Một yêu cầu nên có **trạng thái, người chịu trách nhiệm và kết quả từng hệ thống**. Mô hình gợi ý:

```mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Verified: Xác minh hợp lệ
    Received --> Rejected: Không xác minh được / ngoài phạm vi
    Verified --> Assessed: Xác định mục đích và ngoại lệ
    Assessed --> Restricted: Tạm hạn chế xử lý khi phù hợp
    Assessed --> Planned: Lập danh sách hành động
    Restricted --> Planned
    Planned --> Executing: Điều phối từng hệ thống
    Executing --> Reconciling: Thu nhận kết quả
    Reconciling --> Completed: Tất cả điều kiện cần đã đạt
    Reconciling --> Partial: Còn lỗi hoặc ngoại lệ cần giải quyết
    Partial --> Executing: Thử lại / xử lý bổ sung
    Rejected --> [*]
    Completed --> [*]
```

Các nhãn trạng thái chỉ là mô hình tham khảo. Không nên tự động từ chối yêu cầu chỉ vì hệ thống gặp lỗi kỹ thuật; phải phân biệt **yêu cầu không hợp lệ**, **yêu cầu có ngoại lệ hợp pháp** và **việc thực thi bị lỗi**.

### 7.1. Các bước xử lý có thể kiểm chứng

1. **Tiếp nhận:** ghi nhận yêu cầu, nguồn tiếp nhận, loại quyền và thời điểm. Giữ ít thông tin nhất cần thiết để theo dõi.
2. **Xác minh:** kiểm tra danh tính/thẩm quyền phù hợp với độ nhạy cảm của thông tin; tránh cung cấp dữ liệu cho người giả mạo.
3. **Xác định phạm vi:** đối tượng dữ liệu, mục đích, tenant, kho dữ liệu, bên nhận, liên kết định danh, luật và ngoại lệ áp dụng.
4. **Ngăn tái tạo dữ liệu:** ngừng hoặc hạn chế các nguồn thu/đồng bộ không còn được phép.
5. **Lập kế hoạch:** xác định hành động `DELETE`, `ANONYMIZE`, `RESTRICT`, `RETAIN_UNDER_HOLD` cho từng nhóm.
6. **Thực thi:** gửi công việc đến đúng hệ thống, xác thực quyền dịch vụ, dùng cơ chế có thể chạy lại và kiểm tra phản hồi.
7. **Đối soát:** xác nhận kết quả thực tế ở mỗi hệ thống, xử lý bản sao và bên thứ ba, theo dõi các hạng mục treo.
8. **Phản hồi:** thông báo kết quả và ngoại lệ một cách chính xác, theo thời hạn/điều kiện thực tế áp dụng.
9. **Lưu bằng chứng tối thiểu:** chỉ giữ dữ liệu cần để chứng minh việc xử lý, quản lý ngoại lệ và phòng việc tái nhập sai phạm vi.

Các thời hạn trả lời, căn cứ giữ lại và quyền cụ thể **phụ thuộc pháp luật áp dụng**; không nên tự đặt một hạn thống nhất cho mọi loại yêu cầu.

## 8. Kiến trúc xóa trong hệ thống phân tán

Không thể dựa vào một giao dịch SQL xuyên qua mọi dịch vụ, kho dữ liệu, đối tác và bản sao lưu. Kiến trúc thường cần **điều phối công việc**, **idempotency**, **theo dõi tiến trình** và **đối soát trạng thái cuối**.

### 8.1. Sự kiện xóa và người nhận

```mermaid
sequenceDiagram
    participant O as Deletion Orchestrator
    participant D as Identity DB
    participant A as Analytics
    participant N as Notification Service
    participant P as External Processor
    O->>D: Delete/Restrict (requestId, subjectKey)
    D-->>O: Result + evidence reference
    O->>A: Delete/Anonymize (requestId, subjectKey)
    A-->>O: Completed / Retryable failure
    O->>N: Cancel pending work + delete eligible records
    N-->>O: Completed
    O->>P: Erasure instruction where required
    P-->>O: Acknowledgement and result
    O->>O: Reconcile and close only when criteria pass
```

`requestId` giúp theo dõi một yêu cầu cụ thể, còn `subjectKey` là khóa nhận diện nội bộ được bảo vệ. **Không phát tán email, số giấy tờ hoặc thông tin không cần thiết trên event bus** nếu có cách gửi token/tham chiếu giới hạn phạm vi.

Từng dịch vụ nên công bố một **hợp đồng xóa**: có thể tìm dữ liệu theo khóa nào, thao tác nào được hỗ trợ, dấu hiệu thành công, độ trễ dự kiến, xử lý lỗi, chính sách replica/cache và cách xác minh. Nếu thiếu hợp đồng này, công việc điều phối khó chứng minh hoàn tất.

### 8.2. Tính idempotent và thông điệp lặp

Lệnh xóa có thể được gửi lại do timeout hoặc worker khởi động lại. Một handler tốt:

- Nhận cùng `requestId` nhiều lần mà không phá hủy dữ liệu ngoài phạm vi.
- Xem “bản ghi đã không còn” là kết quả chấp nhận được cho thao tác xóa phù hợp.
- Không lấy một phản hồi HTTP 200 làm bằng chứng duy nhất rằng mọi bước đã hoàn thành.
- Ghi trạng thái ở kho có thể khôi phục sau lỗi và có retry theo chính sách.
- Không dùng sự kiện cũ để vô tình **tái tạo bản ghi** đã được xóa.

Ví dụ TypeScript minh họa một handler cho **một kho tiến độ học tập**:

```ts
type DeletionJob = {
  requestId: string;
  subjectKey: string;
  tenantId: string;
  scope: "learning_progress";
};

type DeletionResult = {
  requestId: string;
  target: "learning_progress";
  status: "completed";
  checkedAt: string;
};

async function deleteLearningProgress(
  job: DeletionJob,
  actor: ServiceIdentity,
): Promise<DeletionResult> {
  // Hàm thực tế phải được bảo vệ bằng xác thực dịch vụ
  // và kiểm tra ủy quyền đối với tenant, mục đích, scope.
  await authorization.assertCanRunDeletion(actor, job);

  // requestId phải có khóa duy nhất và được lưu bền vững.
  const previous = await deletionLedger.find(job.requestId, "learning_progress");
  if (previous?.status === "completed") {
    return previous.result;
  }

  // Chỉ xóa bản ghi đúng subject/tenant/scope; kiểm tra
  // legal hold và các ngoại lệ đã được quyết định ở bước trước.
  await learningProgressRepository.deleteBySubjectAndTenant(
    job.subjectKey,
    job.tenantId,
  );

  const remaining = await learningProgressRepository.countBySubjectAndTenant(
    job.subjectKey,
    job.tenantId,
  );
  if (remaining !== 0) {
    throw new Error("Deletion verification failed");
  }

  const result: DeletionResult = {
    requestId: job.requestId,
    target: "learning_progress",
    status: "completed",
    checkedAt: new Date().toISOString(),
  };
  await deletionLedger.recordCompleted(result);
  return result;
}
```

Đây là **mã mô tả ý tưởng**, không phải giải pháp production hoàn chỉnh. Trong hệ thống thực tế cần giải quyết atomicity giữa thao tác xóa và ghi ledger (giao dịch hoặc outbox/inbox), xử lý chạy song song, khóa duy nhất, replay, retry, quyền hạn dịch vụ, bản sao liên quan, dữ liệu đang được ghi mới và bảo vệ thông tin trong ledger. Việc `remaining === 0` tại một kho chỉ xác nhận **một phần phạm vi**, không đồng nghĩa mọi dữ liệu cá nhân trên toàn hệ thống đã được xử lý.

### 8.3. Chặn việc tạo lại dữ liệu đã xóa

Những nguồn có thể “hồi sinh” dữ liệu gồm:

- CDC/event replay làm đẩy bản ghi từ log cũ sang kho mới.
- Kết nối offline đồng bộ hồ sơ từ thiết bị sau khi tài khoản đã đóng.
- Job ETL lấy dữ liệu từ snapshot cũ.
- Bên nhận phát lại file CSV đã nhận trước đó.
- Restore backup làm quay lại trạng thái trước khi xóa.

Một cơ chế **tombstone** hoặc trạng thái chặn tái tạo có thể giúp pipeline nhận biết những đối tượng phải loại bỏ. Tuy nhiên, tombstone cũng có thể chứa định danh và cần **mục đích, quyền truy cập và thời hạn riêng**. Có thể dùng mã giả danh/ngẫu nhiên phù hợp, phiên bản sự kiện và quy trình lọc khi replay, thay vì giữ danh sách email thuần vô thời hạn.

## 9. Xóa logic, xóa vật lý và các vấn đề ở database

### 9.1. Soft delete không phải đích cuối nếu yêu cầu là hủy dữ liệu

Ví dụ SQL:

```sql
UPDATE student_account
SET status = 'deleted', disabled_at = CURRENT_TIMESTAMP
WHERE tenant_id = :tenant_id
  AND student_id = :student_id;
```

Thao tác này có thể hữu ích để khóa tài khoản nhanh, nhưng bản ghi và dữ liệu liên quan vẫn tồn tại. Nếu mục tiêu cuối là loại bỏ dữ liệu đủ điều kiện xóa, cần **quy trình tiếp theo** có hạn xử lý, theo dõi và kiểm tra.

### 9.2. Xóa dữ liệu có quan hệ

Ví dụ mô tả khái niệm với kho tiến độ:

```sql
BEGIN;

DELETE FROM learning_progress
WHERE tenant_id = :tenant_id
  AND student_id = :student_id;

DELETE FROM student_profile
WHERE tenant_id = :tenant_id
  AND student_id = :student_id;

COMMIT;
```

Đây là mã minh họa **không được chạy trên dữ liệu thật nếu chưa xác nhận phạm vi và ngoại lệ**. Trong hệ thống thực tế cần xem khóa ngoại, audit, partition, trigger, quyền, ranh giới giao dịch và bảng khác. Thứ tự xử lý phụ thuộc schema, và ngay cả khi transaction thành công cũng chưa phản ánh cache, search, analytics, replica, backup.

### 9.3. Các bẫy kỹ thuật thường gặp

| Vấn đề | Rủi ro | Hướng xử lý |
| --- | --- | --- |
| Cascade không đúng | Xóa dữ liệu của người khác hoặc bản ghi chung vẫn cần giữ | Xác định ownership và khóa theo tenant/subject, review schema |
| Join không có scope | Xóa nhầm dữ liệu đa tenant | Kiểm tra tenant, quyền và điều kiện truy vấn |
| Lưu lâu trong bảng audit | Tạo bản sao đầy đủ của dữ liệu đã xóa | Thiết kế audit tối thiểu, có hạn lưu riêng |
| Trigger tạo lại dữ liệu | Xóa làm phát sự kiện ghi sang hệ thống khác | Kiểm soát thứ tự sự kiện và consumer |
| Search/index chưa cập nhật | Dữ liệu vẫn được tìm thấy | Reindex/invalidate có xác minh |
| Replica trễ | Kho phụ vẫn còn dữ liệu | Đối soát replication, kiểm tra đọc từ bản sao |
| Xóa quá nhiều một lần | Lock lâu, giảm hiệu năng, job timeout | Batch theo scope an toàn, checkpoint và retry |
| Định danh không ổn định | Bỏ sót dữ liệu qua nhiều ID | Duy trì mapping có kiểm soát phục vụ xử lý quyền |
| Chỉ đặt `NULL` | Các trường khác vẫn cho phép định danh | Đánh giá toàn bộ tập dữ liệu và khả năng liên kết |

Nếu dùng **hủy khóa mã hóa** như một hình thức xóa bằng mật mã (*cryptographic erasure*), cần chứng minh dữ liệu chỉ còn dưới dạng được mã hóa với khóa thực sự không thể khôi phục và không có bản sao bản rõ hoặc khóa còn hiệu lực. Chỉ xóa một tham chiếu khóa trong ứng dụng chưa đủ nếu khóa hoặc dữ liệu tồn tại trong backup/replica khác.

## 10. Backup và snapshot bất biến: phải lập kế hoạch ngay từ đầu

Bản sao lưu có mục đích phục hồi hệ thống. Nó có thể bất biến, nén hoặc không hỗ trợ xóa từng bản ghi mà không ảnh hưởng tính toàn vẹn. Vì vậy, không nên tuyên bố rằng xóa dữ liệu trong database chính đồng nghĩa các backup đều được xóa ngay.

Một cách quản trị có điều kiện, tùy quy định áp dụng và đánh giá rủi ro, gồm:

1. **Giới hạn thời gian vòng đời backup** theo chính sách đã duyệt, không giữ vô hạn.
2. **Hạn chế nghiêm quyền** truy cập/khôi phục backup, mã hóa và quản lý khóa phù hợp.
3. **Không dùng backup như kho dữ liệu phục vụ hoạt động thường ngày** hoặc mục đích mới.
4. **Ghi nhận yêu cầu xóa đã xử lý** theo cơ chế bảo vệ thích hợp để áp dụng lại khi restore.
5. **Quy trình restore có kiểm soát:** không đưa một snapshot cũ trực tiếp trở lại phục vụ người dùng trước khi tái áp dụng những thay đổi/xóa cần thiết.
6. **Theo dõi backup hết hạn và xác nhận hủy** theo công nghệ đang dùng.
7. **Đánh giá yêu cầu cụ thể** về thời hạn và mức xóa ở backup theo luật/hợp đồng; nếu cần xóa sớm nhưng công nghệ không hỗ trợ, phải xử lý khoảng trống trong thiết kế hoặc thay phương án lưu trữ.

### 10.1. Quy trình khôi phục không làm hồi sinh dữ liệu

```mermaid
flowchart TD
    A["Yêu cầu restore từ snapshot"] --> B["Khôi phục vào vùng cô lập"]
    B --> C["Xác định thời điểm snapshot và các lệnh xóa sau đó"]
    C --> D["Phát lại lệnh xóa/hạn chế và thay đổi quyền cần thiết"]
    D --> E["Đối soát dữ liệu không được xuất hiện lại"]
    E --> F{"Kiểm tra đạt?"}
    F -->|"Có"| G["Cho phép đưa dịch vụ trở lại phục vụ"]
    F -->|"Không"| H["Tiếp tục xử lý, giữ vùng cô lập"]
```

Sơ đồ là mô hình kiểm soát; triển khai thực tế còn phụ thuộc khả năng restore, cơ chế log, điểm phục hồi và tính toàn vẹn dữ liệu. Không được dựa vào một danh sách xóa thiếu bảo vệ rồi coi đó là bằng chứng duy nhất.

## 11. Hủy dữ liệu trên phương tiện lưu trữ và thiết bị

Khi ổ cứng, máy chủ, thiết bị di động hoặc phương tiện lưu trữ hết vòng đời, xóa một file trong hệ điều hành **không chắc đã khiến dữ liệu không thể khôi phục**. Phương pháp hủy phải phù hợp với công nghệ và mức độ nhạy cảm, khả năng quản lý thiết bị và tiêu chuẩn/quy trình tổ chức áp dụng.

| Phương pháp | Phù hợp khi nào | Giới hạn cần đánh giá |
| --- | --- | --- |
| Xóa logic qua hệ điều hành | Loại file khỏi công việc thường ngày | Không bảo đảm hủy an toàn dữ liệu vật lý |
| Lệnh vệ sinh dữ liệu của thiết bị (*sanitize/secure erase*) | Thiết bị hỗ trợ cơ chế đáng tin cậy, quy trình đã kiểm chứng | Cần xác nhận thực thi thành công theo model/công nghệ |
| Hủy khóa mã hóa | Dữ liệu được mã hóa đúng cách và khóa không thể phục hồi | Không đủ nếu có bản rõ, khóa phụ hoặc backup khóa |
| Hủy vật lý | Phương tiện không tái sử dụng hoặc cần mức bảo đảm phù hợp | Cần quy trình, theo dõi thiết bị và bằng chứng phù hợp |
| Dịch vụ hủy được kiểm soát | Tổ chức thuê bên xử lý phương tiện | Cần hợp đồng, giám sát, biên bản/certificate và đánh giá thực chất |

Không áp dụng cùng một cách “ghi đè nhiều lần” cho mọi SSD, thiết bị đám mây hoặc phương tiện mới: wear-leveling và lớp trừu tượng lưu trữ có thể khiến một số thao tác không chạm tới mọi bản sao vật lý. Phải dựa vào khả năng thiết bị, công nghệ mã hóa, quy trình hủy được phê duyệt và cách xác minh.

### 11.1. Chuỗi quản lý thiết bị cần hủy

- Xác định **ID tài sản**, chủ sở hữu và loại dữ liệu có thể chứa.
- Phê duyệt phương án hủy phù hợp.
- Bảo vệ phương tiện khi vận chuyển/bàn giao; ghi nhận bên nhận.
- Thực hiện hủy và kiểm tra kết quả theo phương pháp.
- Ghi biên bản với ID tài sản, thời điểm, đơn vị thực hiện và hình thức xác nhận.
- Không đưa dữ liệu cá nhân không cần thiết vào biên bản; lưu bằng chứng có giới hạn.

Khi dùng nền tảng cloud, tổ chức thường không tự hủy thiết bị vật lý. Thay vào đó cần quản lý vòng đời object/volume, khóa mã hóa, chính sách nhà cung cấp và chứng cứ/điều khoản thích hợp.

## 12. Ngoại lệ phải giữ lại: cách tránh lạm dụng

Không phải dữ liệu nào cũng được xóa cùng lúc. Có thể tồn tại nghĩa vụ lưu giữ sổ sách, tranh chấp đang diễn ra hoặc nhu cầu xử lý dựa trên căn cứ độc lập hợp lệ. Tuy nhiên, một ngoại lệ cần được **thu hẹp phạm vi** và **xem xét lại**.

Một hồ sơ ngoại lệ có thể gồm:

| Trường | Ví dụ minh họa |
| --- | --- |
| Mã hồ sơ | `hold_case_001` |
| Loại dữ liệu | Một chứng từ giao dịch liên quan khóa học |
| Lý do và căn cứ | Nghĩa vụ lưu giữ hoặc vụ việc được xác minh; do đơn vị có thẩm quyền phê duyệt |
| Phạm vi | Chỉ dữ liệu/chứng từ liên quan, không toàn bộ hồ sơ học tập |
| Quyền truy cập | Nhóm có nhiệm vụ cần thiết, ghi nhận truy cập |
| Hạn xem xét lại | Mốc dựa trên nghĩa vụ và tiến triển vụ việc |
| Người phê duyệt | Chủ dữ liệu cùng bộ phận chuyên trách phù hợp |
| Hành động khi hết ngoại lệ | Bổ sung vào quy trình xóa/ẩn danh/hủy đã phê duyệt |

**Legal hold** là một cơ chế thường thấy để tạm ngừng xóa tài liệu liên quan một vấn đề pháp lý. Đây không phải giấy phép tiếp tục dùng dữ liệu cho mọi mục đích: dữ liệu bị giữ lại có thể cần **hạn chế xử lý**, cách ly và giảm quyền truy cập.

Nếu dữ liệu có nhiều mục đích, hãy tách phần cần giữ và ngừng xử lý phần đã hết mục đích thay vì kéo dài hạn của mọi bảng chỉ vì một trường phải giữ.

## 13. Xóa dữ liệu đã chia sẻ cho nhà cung cấp và đối tác

Công việc không kết thúc ở hệ thống do tổ chức trực tiếp quản lý. Cần xem danh mục bên nhận và quan hệ giữa các bên:

- **Processor/subprocessor:** có nghĩa vụ theo chỉ dẫn, thỏa thuận và pháp luật áp dụng; cần cơ chế yêu cầu và chứng cứ xử lý, kể cả khi kết thúc hợp đồng.
- **Bên kiểm soát độc lập:** họ có thể có mục đích và căn cứ riêng; yêu cầu xóa/chia sẻ cần phân tích theo trách nhiệm của mỗi bên.
- **Các bên đồng kiểm soát:** cần thỏa thuận phân trách nhiệm rõ ràng và cơ chế phối hợp để quyền chủ thể không bị bỏ sót.
- **Bản xuất dữ liệu, API tiêu thụ dữ liệu:** phải có dấu vết ai đã nhận, nhận dữ liệu gì, lúc nào và theo mục đích nào.

### 13.1. Mẫu bản ghi nhiệm vụ gửi bên xử lý

```json
{
  "requestId": "req-example-001",
  "recipient": "notification-processor",
  "subjectReference": "scoped-pseudonymous-key",
  "action": "DELETE_ELIGIBLE_DATA",
  "scope": ["contact-list", "pending-messages"],
  "policyVersion": "approved-v3",
  "status": "requested"
}
```

Bản ghi trên là ví dụ **tối thiểu hóa thông tin điều phối**. Một giải pháp thật cần xác thực hai chiều, kênh an toàn, hợp đồng về phạm vi dữ liệu, kiểm tra phản hồi và cơ chế xử lý trường hợp processor không xác nhận. Không gửi thông tin nhạy cảm hoặc danh sách dữ liệu cá nhân vào log/ticket không cần thiết.

**Không nhầm lẫn:**
- `requested` = đã yêu cầu nhà cung cấp;
- `acknowledged` = đã tiếp nhận yêu cầu;
- `completed` = đã xử lý theo phạm vi xác nhận;
- `verified` = đã thu được bằng chứng/đối soát cần thiết để kết luận phạm vi đó hoàn thành.

Nếu bên nhận không thể cung cấp kết quả, hồ sơ cần được đánh dấu **đang chờ/ngoại lệ**, có đầu mối xử lý và đánh giá ảnh hưởng; không tự nâng trạng thái thành hoàn tất.

## 14. Đánh giá tác động quyền riêng tư khi thiết kế quy trình xóa

Xóa dữ liệu tưởng như chỉ là thao tác kỹ thuật, nhưng thiết kế sai có thể tạo rủi ro mới:

- **Xóa nhầm người:** dùng email không xác minh, ID không có tenant scope hoặc khoá trùng.
- **Rò rỉ qua quy trình yêu cầu:** tiết lộ rằng một cá nhân có tài khoản/hoạt động tại hệ thống.
- **Xóa thiếu:** bỏ sót ID khác, index, log, cache, đối tác hoặc sự kiện đã xuất.
- **Xóa quá mức:** hủy nhầm chứng từ hợp lệ, hồ sơ của người khác hoặc dữ liệu không thể khôi phục.
- **Khôi phục trái ý định:** backup, đồng bộ offline hoặc replay tạo lại dữ liệu.
- **Giữ bằng chứng quá chi tiết:** ledger xóa chứa nguyên hồ sơ cá nhân, tự trở thành kho mới.
- **Không đồng nhất nhiều khu vực:** quy tắc giữ/xóa khác nhau theo nghĩa vụ áp dụng nhưng job dùng một hạn mặc định.

Đánh giá tác động quyền riêng tư (*Privacy Impact Assessment*, PIA) hoặc quy trình tương ứng có thể cần thiết khi hệ thống xử lý dữ liệu nhạy cảm/quy mô lớn, kết hợp nhiều nguồn, chia sẻ rộng hoặc thay đổi công nghệ và quy trình xóa. Cần làm rõ chủ thể, dữ liệu, mục đích, các hệ thống, nguồn gây rủi ro, biện pháp giảm thiểu, rủi ro còn lại và người phê duyệt. Yêu cầu đánh giá chính thức phụ thuộc pháp luật áp dụng và hoàn cảnh cụ thể.

### 14.1. Truy vết rủi ro thành kiểm soát

| Rủi ro | Biện pháp | Bằng chứng có thể kiểm tra |
| --- | --- | --- |
| Xóa nhầm tài khoản khác | Xác minh phù hợp; khóa theo subject và tenant | Test truy vấn sai subject/tenant bị từ chối |
| Xóa thiếu bản sao | Data catalog và danh sách đích trong workflow | Báo cáo đối soát từ các hệ thống |
| Dữ liệu bị hồi sinh | Tombstone/version, chặn replay và quy trình restore | Test restore snapshot cũ có tái áp dụng xóa |
| Xóa khi đang có nghĩa vụ giữ | Cơ chế hold được phê duyệt theo scope | Test giữ đúng hồ sơ và xóa phần ngoài scope |
| Job bị kẹt | Retry, timeout, dead-letter và cảnh báo | Dashboard tồn đọng, biên bản khắc phục |
| Đối tác chưa xử lý | Điều khoản, request ID, xác nhận, theo dõi | Audit theo recipient và trạng thái |
| Lộ dữ liệu qua log xóa | ID giới hạn, log metadata tối thiểu | Kiểm thử log không chứa payload nhạy cảm |

## 15. Kiểm thử kết thúc xử lý: tiêu chí pass/fail

Kiểm thử phải kiểm tra **kết quả trong từng hệ thống**, không chỉ lời gọi API thành công.

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Người dùng đóng tài khoản hợp lệ | Không còn đăng nhập bằng phiên/token cũ; luồng thu mới bị chặn theo phạm vi |
| API xóa nhận ID của tenant khác | Từ chối và không tác động bản ghi ngoài tenant |
| Yêu cầu xóa gửi lặp cùng `requestId` | Xử lý idempotent, không gây lỗi dữ liệu ngoài phạm vi |
| Job xóa database thành công nhưng search index không cập nhật | Workflow không kết luận hoàn tất; có cảnh báo/thử lại |
| Dữ liệu hết hạn nằm trong kho analytics | Được xóa/biến đổi theo chính sách; có xác minh |
| Backfill từ event cũ sau khi xóa | Không tái tạo hồ sơ đã ngừng xử lý |
| Khôi phục backup có bản ghi đã xóa | Vùng restore cô lập, áp dụng lại xóa trước khi phục vụ |
| Người dùng rút lựa chọn gửi tin | Hàng đợi và job gửi mới kiểm tra trạng thái có hiệu lực |
| Hồ sơ có legal hold hợp lệ | Chỉ dữ liệu thuộc phạm vi hold được giữ; các phần khác xử lý đúng |
| Processor chưa phản hồi xóa | Trạng thái còn chờ, không báo mọi bên đã hoàn tất |
| Nhân viên không có quyền mở deletion ledger | Backend từ chối; log không tiết lộ dữ liệu cá nhân |
| Hạn lưu tính sai do timezone hoặc mốc mở lại ticket | Kiểm thử biên ngăn xóa quá sớm hoặc giữ quá hạn |

### 15.1. Kiểm thử thời gian và tính đúng

Cần xét các biên:

1. Hồ sơ vừa hết hạn / chưa hết hạn vài giây.
2. Mốc tính hạn thay đổi hợp lệ vì ticket mở lại hoặc trạng thái hợp đồng cập nhật.
3. Hệ thống ở nhiều múi giờ, chuyển đổi UTC và ngày lịch nghiệp vụ.
4. Retry trùng, nhận thông điệp sai thứ tự, worker dừng giữa chừng.
5. Khối lượng xóa lớn khiến truy vấn timeout, chỉ một phần batch thành công.
6. Luồng dữ liệu ở nhiều nơi với độ trễ replication khác nhau.
7. Chủ thể có nhiều ID và hồ sơ ở nhiều tenant hoặc mục đích.

Với thao tác không thể hoàn tác, kiểm thử cần dùng dữ liệu giả lập trong môi trường kiểm soát và đánh giá logic scope kỹ trước khi triển khai.

## 16. Giám sát và bằng chứng: khi nào được coi là hoàn thành?

Một hệ thống xử lý xóa tốt nên đo được:

| Chỉ số | Ý nghĩa thực tế |
| --- | --- |
| Số yêu cầu theo trạng thái | Phát hiện công việc còn chờ, bị từ chối, ngoại lệ |
| Thời gian đến khi xử lý xong | Theo dõi năng lực đáp ứng yêu cầu và mục tiêu vận hành |
| Số tác vụ xóa thất bại / cần retry | Nhìn ra điểm nghẽn tại dịch vụ hoặc đối tác |
| Số bản ghi quá hạn | Phát hiện job retention không chạy hoặc phạm vi sai |
| Tuổi công việc tồn đọng | Ưu tiên sự cố lâu chưa giải quyết |
| Tỷ lệ đối soát thành công theo đích | Tránh kết luận quá sớm dựa vào một hệ thống |
| Số lần dữ liệu bị tạo lại sau xóa | Phát hiện replay, backfill, restore sai |
| Số ngoại lệ giữ lại quá ngày xem xét | Ngăn hold trở thành lưu trữ không thời hạn |

### 16.1. Bằng chứng nên chứng minh điều gì?

Hồ sơ xác nhận có thể gồm:

- Mã yêu cầu và mốc tiếp nhận.
- Cơ sở xử lý yêu cầu và phạm vi (không đưa toàn bộ nội dung cá nhân vào log).
- Quy tắc retention/hold áp dụng và phiên bản chính sách.
- Các hệ thống đích, thao tác, kết quả, thời điểm.
- Các ngoại lệ, thất bại, retry và người phụ trách.
- Trạng thái đối soát cuối cùng và thời điểm phản hồi.
- Bằng chứng xử lý bên nhận nếu nghĩa vụ áp dụng.

**Bằng chứng xóa cũng là dữ liệu cần bảo vệ.** Nếu còn chứa ID có thể liên kết với cá nhân, áp dụng phân quyền, giảm thông tin, thời hạn lưu và mục đích rõ ràng. Không tạo “bản sao dự phòng của mọi thứ đã xóa” chỉ để chứng minh việc xóa.

### 16.2. Định nghĩa hoàn tất có điều kiện

Một yêu cầu có thể được đánh dấu “đã hoàn tất” khi:

1. Mọi hành động thuộc phạm vi bắt buộc đã được xử lý và đối soát.
2. Các ngoại lệ hợp lệ được ghi rõ và chỉ giữ dữ liệu tối thiểu theo phạm vi.
3. Dữ liệu chưa xử lý ở backup/bên nhận, nếu có và được phép tồn tại theo kế hoạch, được kiểm soát với mốc/điều kiện và cách xử lý đã định.
4. Không còn luồng thu/sử dụng dữ liệu cho mục đích đã chấm dứt nếu không có cơ sở khác.
5. Đã phản hồi trung thực cho chủ thể về phần được xử lý, phần có giới hạn và kênh hỏi tiếp phù hợp.

Không được đánh dấu “đã hoàn tất” nếu còn một kho chính chưa xóa mà workflow chỉ đang chờ retry; tùy thực tế có thể cần trạng thái “hoàn tất một phần / đang giải quyết ngoại lệ”.

## 17. Tình huống tổng hợp: học viên kết thúc tài khoản

**Bối cảnh:** Nền tảng học tập lưu hồ sơ, bài làm và tiến độ tại hệ thống chính; dùng cache ảnh, kho sự kiện analytics, dịch vụ gửi email, một bộ backup có vòng đời riêng và xuất báo cáo tiến độ cho doanh nghiệp tài trợ khóa học. Học viên đề nghị đóng tài khoản và xử lý dữ liệu cá nhân theo quyền áp dụng.

### 17.1. Phân tích trước khi thao tác

| Nguồn dữ liệu | Mục đích | Hành động dự kiến cần đánh giá | Ai quyết định/xác nhận? |
| --- | --- | --- | --- |
| Hồ sơ tài khoản và phiên | Đăng nhập, quản trị khóa học | Vô hiệu hóa ngay; xóa phần không còn căn cứ | Bên kiểm soát hồ sơ + kỹ thuật |
| Bài làm và tiến độ | Quản lý kết quả học tập | Xem xét mục đích còn hiệu lực, nghĩa vụ giữ và phạm vi xóa | Chủ dữ liệu/đơn vị vận hành khóa |
| Ảnh đại diện và cache | Hiển thị hồ sơ | Xóa object và invalidate cache theo phạm vi | Backend + vận hành |
| Sự kiện phân tích | Phân tích học tập | Xóa/ẩn danh hóa phần có thể liên kết nếu không còn được phép giữ | Data owner + nhóm phân tích |
| Email nhắc lịch | Thông báo vận hành | Hủy thông báo đang chờ, ngừng gửi phù hợp | Nhóm sản phẩm + processor |
| Báo cáo đã chia sẻ | Theo dõi khóa học của đối tác | Xác định vai trò bên nhận và nghĩa vụ phối hợp | Bên kiểm soát và đối tác |
| Hóa đơn/chứng từ | Nghĩa vụ giao dịch | Giữ đúng phạm vi và thời hạn hợp lệ, hạn chế mục đích khác | Finance + legal/privacy |
| Backup | Khôi phục hệ thống | Hạn chế truy cập, vòng đời và áp dụng lại xóa khi restore | Vận hành + bảo mật |

**Điểm then chốt:** Không thể chọn một hành động duy nhất cho tất cả nhóm dữ liệu. Có thể vừa xóa tiến độ cá nhân không còn mục đích, vừa giữ một chứng từ trong phạm vi nghĩa vụ, vừa phải ngăn nhà cung cấp email tiếp tục gửi thông báo.

### 17.2. Luồng xử lý đề xuất

1. Xác minh yêu cầu và ghi nhận phạm vi; không yêu cầu cung cấp quá nhiều thông tin định danh.
2. Khóa phiên/token và ngừng các luồng thu/đồng bộ không còn căn cứ theo phạm vi.
3. Xem xét nghĩa vụ và ngoại lệ; lập kế hoạch xử lý cho từng nhóm dữ liệu.
4. Điều phối xóa/ẩn danh/giới hạn các kho chính, cache, search, analytics, queue và bên xử lý.
5. Kiểm tra trạng thái của bản xuất đã chia sẻ và xử lý phối hợp với bên nhận phù hợp.
6. Quản lý backup theo kế hoạch có kiểm soát và quy trình restore không hồi sinh dữ liệu.
7. Đối soát trạng thái, retry lỗi, ghi nhận ngoại lệ và phản hồi người học.
8. Theo dõi để phát hiện dữ liệu tái xuất hiện sau backfill hoặc đồng bộ chậm.

### 17.3. Bảng truy vết chính sách → kiểm soát → bằng chứng

| Mã | Cam kết/điều kiện | Thực thi | Bằng chứng |
| --- | --- | --- | --- |
| LIFE-01 | Không tiếp tục dùng tài khoản đã đóng để phát sinh sự kiện mới | Khóa token, chặn đồng bộ và worker | Test đăng nhập/replay, log trạng thái |
| LIFE-02 | Xử lý dữ liệu đúng từng mục đích và ngoại lệ | Retention policy, rule engine, phân quyền hold | Biên bản quyết định phạm vi, test hold |
| LIFE-03 | Xóa từ kho chính và bản sao dẫn xuất đủ điều kiện | Job xóa, event tombstone, cache/search invalidation | Báo cáo đối soát theo hệ thống |
| LIFE-04 | Không tái tạo hồ sơ sau restore | Quy trình restore cô lập, replay lệnh xóa | Kết quả diễn tập restore |
| LIFE-05 | Bên xử lý/đối tác nhận yêu cầu xử lý đúng phạm vi | Hợp đồng, API hoặc workflow bên nhận | Xác nhận và kết quả đối soát |
| LIFE-06 | Thông báo phản ánh đúng kết quả | Workflow trạng thái, đầu mối phản hồi | Bản phản hồi và trạng thái thực tế |
| LIFE-07 | Bằng chứng không trở thành kho cá nhân vô thời hạn | Ledger tối thiểu, quyền và hạn lưu | Kiểm thử truy cập, rà soát retention ledger |

## 18. Phản mẫu thường gặp và cách sửa

| Phản mẫu | Hậu quả | Cách sửa |
| --- | --- | --- |
| “Xóa trên UI là xong” | Dữ liệu còn trong backend và bản sao | Xác định kết quả xuyên hệ thống, kiểm tra thực tế |
| “Có soft delete là đã đáp ứng mọi yêu cầu xóa” | Dữ liệu vẫn có thể truy cập và bị giữ quá hạn | Thiết kế xử lý tiếp theo, giới hạn truy cập, deadline |
| “Xóa bảng users sẽ tự xóa tất cả” | Bỏ sót analytics, object, search, backup, processor | Data inventory và lineage |
| “Đã gửi email cho đối tác nên coi như đã xóa” | Không biết bên nhận có xử lý không | Theo dõi acknowledgement, completed và verified |
| “Backup bất biến nên được giữ vô hạn” | Dữ liệu hết mục đích vẫn có thể bị khôi phục | Vòng đời backup, quyền hạn, kế hoạch restore |
| “Một yêu cầu xóa thì hủy hết dữ liệu” | Có thể vi phạm nghĩa vụ giữ hoặc xóa nhầm bên khác | Phân loại theo mục đích, scope và ngoại lệ |
| “Giữ vì có thể cần phân tích sau này” | Lưu dữ liệu không có mục đích rõ ràng | Giới hạn hạn lưu, đánh giá thay thế bằng dữ liệu tổng hợp |
| “Lưu nguyên hồ sơ vào deletion audit” | Tạo kho bản sao của dữ liệu cần xóa | Lưu bằng chứng tối thiểu |
| “Xóa thành công một lần nên không cần theo dõi” | Event replay hoặc restore hồi sinh dữ liệu | Đối soát và giám sát liên tục |
| “Tài khoản đã xóa thì job cũ không còn ảnh hưởng” | Queue/scheduler vẫn gửi thông báo hoặc thu dữ liệu | Kiểm tra trạng thái tại thời điểm xử lý |
| “Mọi loại dữ liệu giữ cùng số ngày” | Xóa quá sớm hoặc giữ quá lâu | Quy tắc theo loại dữ liệu, mục đích và mốc tính hạn |
| “Ẩn danh bằng cách xóa cột email” | Các cột khác vẫn định danh gián tiếp | Đánh giá linkability, re-identification và phương pháp phù hợp |

## 19. Checklist trước khi phát hành tính năng xóa/hủy

- [ ] Mỗi hoạt động xử lý có mục đích, loại dữ liệu, mốc tính hạn và thời hạn được duyệt.
- [ ] Đã xác định các sự kiện kết thúc xử lý và sự khác nhau giữa ngừng mục đích, đóng tài khoản, hết hợp đồng.
- [ ] Phân biệt rõ `soft delete`, `hard delete`, ẩn danh, hủy vật mang tin, ngoại lệ giữ lại.
- [ ] Có bản đồ dữ liệu, bản sao, quan hệ ID, bên nhận và hệ thống xử lý phụ.
- [ ] Luồng thu thập, truyền dữ liệu và job cũ không tiếp tục tạo dữ liệu sau khi mục đích chấm dứt.
- [ ] Kiểm tra quyền và xác minh chủ thể; không thể xóa nhầm tenant hay tài khoản khác.
- [ ] Tác vụ xóa có request ID, retry an toàn, idempotency, trạng thái từng đích và điều kiện đóng hồ sơ.
- [ ] Cache, search, queue, log, kho phân tích, bản xuất và đối tác đã có cơ chế xử lý theo phạm vi.
- [ ] Backup có vòng đời, hạn chế truy cập và quy trình restore không hồi sinh dữ liệu.
- [ ] Ngoại lệ lưu giữ có căn cứ, phạm vi, chủ sở hữu và ngày xem xét lại.
- [ ] Bằng chứng và log xóa được tối thiểu hóa, phân quyền và có hạn lưu riêng.
- [ ] Có test cho lỗi một phần, xử lý đồng thời, dữ liệu chậm, replay và khác biệt timezone.
- [ ] Có người xử lý job quá hạn/thất bại và cơ chế phản hồi chủ thể trung thực.
- [ ] Có đánh giá tác động/rủi ro khi thay đổi lớn và cách quản trị bên nhận dữ liệu.

## 20. Câu hỏi tự kiểm tra và bài tập

### Câu hỏi

1. Vì sao `status = "deleted"` trong database chưa chứng minh dữ liệu đã bị hủy?
2. Nêu ba nguồn dữ liệu có thể tạo lại hồ sơ cá nhân sau khi database chính đã xóa.
3. Khi một học viên ngừng nhận tiếp thị nhưng vẫn tham gia khóa học, nên phân biệt những mục đích nào?
4. Làm sao xác định một hồ sơ đủ điều kiện xóa nếu đồng thời có nghĩa vụ giữ chứng từ?
5. Tại sao job xóa phân tán cần `requestId`, trạng thái từng đích và khả năng chạy lại?
6. Một processor phản hồi “đã tiếp nhận yêu cầu”. Khi nào có thể ghi nhận việc xóa đã được hoàn tất?
7. Backup không hỗ trợ xóa một bản ghi. Cần những biện pháp nào để quản trị rủi ro và ngăn dữ liệu bị phục hồi?
8. Nếu hệ thống dùng timestamp UTC còn hạn lưu tính theo ngày lịch nghiệp vụ, cần kiểm thử điều gì?
9. Một đối tác đã nhận bản CSV trước khi hợp đồng kết thúc. Trách nhiệm xử lý và đối soát được xác định thế nào?
10. Vì sao hủy khóa mã hóa chưa đủ nếu có bản rõ hoặc bản sao khóa ở nơi khác?

### Bài tập thực hành

Giả sử nền tảng có các kho:

- `accounts`: tài khoản và trạng thái hoạt động;
- `learning_progress`: tiến độ và điểm;
- `support_tickets`: yêu cầu hỗ trợ;
- `analytics_events`: sự kiện truy cập với ID giả danh;
- `media_objects`: avatar và file đính kèm;
- `email_provider`: danh sách gửi thư;
- `backups`: snapshot định kỳ.

Người học đề nghị đóng tài khoản và thực hiện quyền xóa theo phạm vi hợp lệ. Hãy:

1. Xác định các hoạt động xử lý liên quan, người quyết định mục đích, trường dữ liệu và các ngoại lệ có thể cần đánh giá.
2. Vẽ luồng tìm dữ liệu đến từng kho, kể cả liên kết qua ID giả danh.
3. Đề xuất một workflow gồm xác minh, ngừng xử lý, kế hoạch, thực thi, đối soát, phản hồi và xử lý thất bại.
4. Viết **ít nhất năm tiêu chí pass/fail**, trong đó bắt buộc có: truy cập trái tenant, lỗi xóa một kho, sự kiện cũ được phát lại, restore backup và email đang chờ gửi.
5. Chọn ba chỉ số cho dashboard vận hành và nêu ngưỡng/cách xử lý do chính sách nội bộ cần quyết định.

**Tiêu chí đánh giá:** Lời giải cần chỉ ra **dữ liệu nào, vì sao phải xử lý, thực thi ở đâu, ngoại lệ nào còn hợp lệ, ai chịu trách nhiệm và bằng chứng nào xác nhận trạng thái cuối cùng**.

## 21. Ghi nhớ

- **Kết thúc xử lý không chỉ là xóa một bản ghi.** Cần ngừng mục đích không còn căn cứ, chặn luồng dữ liệu mới và quản lý các bản sao liên quan.
- **Xóa logic, xóa vật lý, hủy an toàn và ẩn danh hóa khác nhau** về kết quả và mức bảo đảm; không dùng chúng thay thế nhau khi chưa đánh giá.
- **Lưu giữ phải theo mục đích và nghĩa vụ thực tế.** Ngoại lệ hợp lệ cần giới hạn dữ liệu, quyền truy cập và thời điểm xem lại.
- **Xóa xuyên hệ thống cần quy trình có thể kiểm chứng:** inventory, request ID, phân quyền, idempotency, retry, đối soát, giám sát và phản hồi.
- **Backup và bên thứ ba là một phần của vòng đời.** Phải quản lý trạng thái và rủi ro khôi phục/tái tạo dữ liệu thay vì bỏ qua vì khó thao tác.
- **Privacy by Design bắt đầu từ trước khi thu thập.** Thu ít dữ liệu hơn, ít bản sao hơn và có phương án hủy ngay khi thiết kế sẽ làm giảm rủi ro và chi phí kết thúc xử lý.

Khi thiết kế hoặc rà soát tính năng bất kỳ, hãy hỏi: **“Ngày mai nếu mục đích này kết thúc hoặc người dùng có yêu cầu hợp lệ, chúng ta có biết phải ngừng, xóa, hủy hay giữ lại những dữ liệu nào ở mọi nơi, và có thể chứng minh kết quả không?”**
