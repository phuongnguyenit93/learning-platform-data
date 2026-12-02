# Default deny sharing: mặc định không chia sẻ trong thiết kế bảo vệ quyền riêng tư

## 1. Default deny sharing là gì?

**Default deny sharing** là nguyên tắc thiết kế theo đó **một tài sản dữ liệu không được tự động chia sẻ ra ngoài phạm vi được phép ngay khi tạo hoặc khi chưa xác định đủ điều kiện chia sẻ**. Quyền chia sẻ chỉ được mở khi có **một quyết định cho phép rõ ràng, hợp lệ, có giới hạn và có thể kiểm chứng**, dựa trên chủ thể thực hiện, bên nhận, mục đích, loại dữ liệu, phạm vi bản ghi/trường và các điều kiện áp dụng.

Ví dụ, người dùng tải một tệp chứa thông tin giao hàng lên workspace. Trạng thái khởi đầu hợp lý không phải **“anyone with the link can view”**. Tệp được lưu ở vùng có quyền hạn chế theo chính sách; người có trách nhiệm có thể phân loại rồi yêu cầu chia sẻ cho một đối tác cụ thể. API kiểm tra đối tác, mục đích, trường/bản ghi cần gửi, thời hạn, kênh và người phê duyệt trước khi tạo quyền. Nếu chưa đủ thông tin, hệ thống **không tạo link công khai hoặc gửi dữ liệu** chỉ để tránh làm gián đoạn luồng.

Trong chương **Privacy by design**, đây là một lựa chọn kiến trúc **bảo vệ dữ liệu ngay từ mặc định**, thay vì trông chờ người dùng tự phát hiện và tắt chế độ chia sẻ quá rộng. Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, nguyên tắc này phải gắn với **kiểm kê dữ liệu, phân loại theo nhãn, xác định mục đích, giới hạn thu thập/chia sẻ, masking, retention, xóa, kiểm soát log, bản sao và dữ liệu kiểm thử** trên toàn vòng đời.

> **Phát biểu chính xác:** “Deny by default” không có nghĩa không ai được sử dụng dữ liệu hoặc mọi hoạt động chia sẻ đều bị cấm. Nó có nghĩa **không suy ra quyền chia sẻ từ sự im lặng, nhãn thấp, quan hệ đồng nghiệp, việc có đường link, hoặc thông tin chưa được xác thực**. Những hoạt động đã được phép vẫn thực hiện qua đường cấp quyền đúng phạm vi.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **deny by default, least privilege, privacy by default, explicit approval, default label và DLP**.
2. Xác định trạng thái chia sẻ mặc định cho dữ liệu mới, file chưa gắn nhãn, bản sao, API/export và tài sản dẫn xuất.
3. Thiết kế quyết định chia sẻ theo **actor + action + object + recipient + purpose + scope + context**.
4. Thực thi **deny unless explicitly allowed** ở backend và các điểm chuyển dữ liệu, không chỉ ở giao diện.
5. Xử lý kế thừa quyền, link công khai, tài khoản khách, tenant, job bất đồng bộ, trạng thái lỗi và ngoại lệ.
6. Kết hợp chặn mặc định với field-level sharing, masking, audit tối thiểu, retention/xóa và quyền của chủ thể dữ liệu.
7. Kiểm thử chức năng, hiệu lực chặn, điều kiện race và phạm vi bản sao trước khi đưa chính sách vào vận hành.

## 2. Default deny khác gì “bật chế độ Private”?

Một nút Private trên UI chỉ giải quyết **một phần** bài toán. Nếu API export vẫn trả dữ liệu, một link cũ vẫn tồn tại, hoặc một sự kiện mang toàn bộ hồ sơ được phát qua message broker, dữ liệu vẫn bị chia sẻ dù giao diện nói Private.

| Khái niệm | Ý nghĩa | Không tự bảo đảm |
| --- | --- | --- |
| **Default deny sharing** | Khi chưa có quyết định cho phép hợp lệ, không cấp quyền/chuyển dữ liệu ra bên nhận. | Có đủ đường nghiệp vụ cho việc chia sẻ hợp lệ hay không. |
| **Privacy by default** | Trạng thái ban đầu và cấu hình chuẩn ưu tiên giới hạn dữ liệu/mức tiếp cận cần thiết. | Mọi cơ chế kỹ thuật đều tự thực thi nếu không có thiết kế đồng bộ. |
| **Least privilege** | Mỗi chủ thể chỉ có quyền và phạm vi cần cho công việc. | Bên nhận có điều kiện xử lý và mục đích hợp lệ chỉ nhờ có quyền kỹ thuật. |
| **Default classification label** | Nhãn tạm hoặc mặc định, ví dụ Internal, khi tạo tài sản. | Nhãn do hệ thống điền đã được owner xác nhận hoặc đã ngăn xuất dữ liệu. |
| **Explicit allow** | Quyết định cho phép một hành động trong phạm vi xác định sau khi kiểm tra. | Quyền này hợp lệ vĩnh viễn khi nội dung hoặc người nhận thay đổi. |
| **DLP** | Kiểm soát phát hiện, cảnh báo và chặn các đường chuyển dữ liệu. | Mọi API/job/thiết bị đều nằm trong vùng quan sát hoặc chặn. |
| **Encryption** | Hạn chế người không có khả năng giải mã đọc nội dung. | Việc gửi tới người nhận có khóa đã đúng mục đích và quyền. |
| **Consent/điều kiện xử lý** | Một khía cạnh pháp lý/chính sách cần đánh giá cho hoạt động cụ thể. | Mọi loại chia sẻ đều được cho phép sau một checkbox chung. |

**Nhãn không phải quyền.** Một file mang nhãn Public có thể được phép công bố một phiên bản cụ thể, nhưng người không có quyền vẫn không được sửa/xóa bản gốc. Một file Internal không tự cho phép toàn bộ nhân viên đọc; quyền nội bộ vẫn cần xác định theo nhiệm vụ.

**“Deny” là kết quả của kiểm tra quyền tại một ranh giới**, không chỉ là màu sắc của biểu tượng khóa trên giao diện. Để chứng minh control hoạt động, phải quan sát được khi một chủ thể không đủ quyền gọi API, tải link, yêu cầu export hoặc xem attachment thì **dữ liệu thực tế không được chuyển**.

## 3. Ranh giới: điều gì được coi là “sharing”?

Một ứng dụng có thể chia sẻ thông tin theo nhiều đường khác nhau. Nếu chỉ kiểm tra nút **Share file**, rất nhiều đường còn lại có thể vượt chính sách.

| Đường chia sẻ | Hành động cần xét | Đường vòng cần chú ý |
| --- | --- | --- |
| **Liên kết** | Public link, guest link, link dùng một lần, chia sẻ theo nhóm. | URL cũ, preview, index tìm kiếm, embed. |
| **Tài khoản/người nhận** | Thêm user, nhóm, đối tác, khách mời, service account. | Kế thừa quyền theo folder/nhóm/tenant. |
| **API** | GET object, export, batch download, truy vấn trường chi tiết. | Truy cập API trực tiếp bỏ qua UI, IDOR/BOLA. |
| **Email** | Gửi body, attachment, forward, danh sách người nhận. | File đính kèm có nhãn cao hơn email. |
| **Webhook/event** | Publish payload tới consumer, đối tác, topic. | Replay, retry, DLQ, sink analytics. |
| **Tập tin xuất** | CSV, XLSX, PDF, snapshot hoặc file tạm. | Cột ẩn, text layer, metadata, thư mục upload công khai. |
| **Dashboard/BI** | View, drill-down, filter, export, embed. | API dữ liệu nền, nhóm nhỏ dễ suy luận. |
| **Endpoint/thiết bị** | Download, đồng bộ, clipboard, in, lưu offline. | Thiết bị ngoài quản lý và bản sao đã tải. |
| **Log/support/test** | Đưa payload vào ticket, trace, staging hoặc công cụ bên ngoài. | Debug dump hoặc dữ liệu sản xuất trong test. |

Không phải mọi đường đều do **một** sản phẩm DLP kiểm soát. Cần xác định **điểm thực thi thật (policy enforcement point)**, chủ sở hữu, năng lực chặn, nơi có thể sinh bản sao và giới hạn của từng nền tảng.

### Ranh giới nội bộ cũng quan trọng

“Không chia sẻ công khai” không đồng nghĩa an toàn nếu mọi nhân viên mặc định được đọc toàn bộ hồ sơ khách. Privacy by design đòi hỏi **quyền theo nhu cầu nhiệm vụ**, kể cả trong cùng công ty hoặc tenant. Tuy nhiên, một số tài nguyên nội bộ có thể chủ động được thiết kế chia sẻ rộng **trong phạm vi được phê duyệt**, chẳng hạn tài liệu onboarding không nhạy cảm; đó là một **allow có căn cứ**, không phải hệ thống mặc định mở mọi tài sản.

## 4. Mặc định khi tạo tài sản mới

Để policy có hiệu lực, cần định nghĩa trạng thái khởi tạo trước khi người dùng bấm Share:

| Thành phần | Trạng thái nên cân nhắc | Ghi chú |
| --- | --- | --- |
| **Quyền đọc** | Chỉ chủ thể/tác vụ được policy cho phép; không tự cấp quyền public hoặc toàn tổ chức. | Quyền owner và service vận hành vẫn cần giới hạn. |
| **Quyền sửa/xóa** | Không mặc định cấp cho người có quyền xem. | Bảo vệ tính toàn vẹn và quyền xử lý vòng đời. |
| **External sharing** | Tắt hoặc không có grant cho tới khi được duyệt theo scope. | Có thể tạo yêu cầu nhưng chưa phát dữ liệu. |
| **Public-link sharing** | Không bật mặc định; chỉ mở theo chính sách công bố cụ thể. | Không suy ra do tài sản nằm trong workspace chung. |
| **Classification** | Nhãn đã xác nhận hoặc trạng thái pending với bảo vệ tạm. | Unlabeled không mặc định Public. |
| **Recipient list** | Không tự thêm toàn bộ contacts, đối tác hoặc người tham gia cũ. | Chỉ thêm theo nhóm/assignment được duyệt. |
| **Search/preview** | Kế thừa cùng giới hạn truy cập nội dung. | Search snippet có thể làm lộ thông tin dù file không tải được. |
| **Download/export** | Phải kiểm tra quyền và mục đích riêng khi cần. | Quyền view không nhất thiết gồm quyền export. |

### Giữa “chưa có grant” và “chưa biết phân loại”

Hai trạng thái khác nhau. Một tài sản đã gắn Confidential **vẫn có thể không có grant nào cho đối tác**; ngược lại, một file chưa phân loại có thể có chủ sở hữu để chỉnh sửa bản nháp nhưng **không được xuất ra ngoài**. Không cố gộp **classification_status** và **sharing_status** vào một boolean đơn giản.

### Tránh quyền rộng do template

Khi clone một workspace hoặc dùng template, cần xem ACL mặc định và nhóm được kế thừa. Nếu template chứa quyền **everyone-can-view** mà file mới có dữ liệu khách hàng, quyền được mở ngay lúc tạo. **Tạo object và gán quyền hạn chế phải là thao tác nhất quán**, tránh khoảng thời gian object tồn tại ở trạng thái công khai rồi mới đổi về Private.

## 5. Deny by default và explicit allow theo ngữ cảnh

Hình thức logic cốt lõi:

~~~text
ALLOW only if:
    actor is authenticated and authorized for requested action
    AND recipient identity and channel are verified
    AND purpose and processing conditions permit the activity
    AND asset label/version and review state satisfy policy
    AND record/field/granularity scope is within the approved need
    AND an applicable grant/approval is valid and not revoked
    AND no non-overridable prohibition applies
Otherwise:
    DENY or HOLD without transferring protected data
~~~

**HOLD** thường là trạng thái nghiệp vụ “chờ review”, nhưng tại điểm chuyển dữ liệu nó phải hành xử như **chưa được phép chia sẻ**. HOLD không được làm dữ liệu đi trước rồi chờ reviewer kiểm tra sau.

### Các chiều chính sách

| Chiều | Câu hỏi |
| --- | --- |
| **Actor** | Người/dịch vụ khởi xướng đã xác thực, thuộc vai trò và tenant nào? |
| **Action** | View, download, share, public-link, export, copy, print hay transfer? |
| **Object** | Tài sản/phiên bản nào? Nhãn gì? Chủ sở hữu và nguồn là ai? |
| **Recipient** | Bên nhận đã xác minh, nhóm người hay endpoint nào? Có được chuyển tiếp không? |
| **Purpose** | Nhiệm vụ nào, căn cứ/điều kiện xử lý nào, use case có còn hiệu lực không? |
| **Data scope** | Field, row, thời gian, granularity, số lượng và attachment nào? |
| **Context** | Kênh, thiết bị, môi trường, mức rủi ro, thời điểm, trạng thái review? |
| **Approval** | Ai duyệt, quyền duyệt áp cho phiên bản/đích/thời gian nào? Có bị thu hồi không? |

**Không tin thông tin do caller tự khai.** Trường JSON như “approved=true” hoặc “recipient=trusted” phải được đối chiếu với registry tin cậy, quyền của actor và hợp đồng/điều kiện hiện hành.

### Ví dụ đối tác vận chuyển

Một đối tác được phép xem **đơn được phân công**, thông tin giao cần thiết, qua API tích hợp đã duyệt. Đây là một **explicit allow có phạm vi**, không phải quyền đọc toàn bộ bảng khách hàng. Nếu đối tác mất phân công hoặc request thêm trường lịch sử mua, policy phải đánh giá lại hoặc từ chối.

## 6. RBAC, ABAC, ReBAC và giới hạn của từng cách

**RBAC (role-based access control)** đặt quyền theo vai trò; **ABAC (attribute-based access control)** dùng thuộc tính actor, object, action, environment; **ReBAC (relationship-based access control)** xét quan hệ giữa các đối tượng/người. Một hệ thống có thể kết hợp chúng.

| Mô hình | Điều kiện minh họa | Điều chưa giải quyết nếu dùng riêng |
| --- | --- | --- |
| **RBAC** | SUPPORT_AGENT có thể xem trạng thái đơn. | Agent nào được xem **đơn nào** và field nào? |
| **ABAC** | Cho phép nếu actor.tenant = order.tenant và action = view_status. | Quan hệ phân công hoặc duyệt một ngoại lệ có thể phức tạp. |
| **ReBAC** | Actor được phân công hỗ trợ order này, carrier đang phục vụ shipment đó. | Mục đích và độ nhạy cảm trường chưa tự được giải quyết. |
| **Policy theo label** | Restricted không được bật public-link theo quy tắc. | Người trong nhóm Restricted có được export cho đối tác không? |

Một bộ kiểm tra tốt thường cần **vai trò + quan hệ + nhãn + mục đích + phạm vi + điểm nhận**. Không dùng một câu đơn giản như “role=employee → allow internal”.

### Multi-tenant và BOLA

**Broken Object Level Authorization (BOLA)** xảy ra khi một API nhận ID object và trả kết quả mà không xác minh quyền trên chính object. Với hệ đa tenant, hai tenant có thể dùng mã đơn giống nhau; truy vấn theo **order_ref** không đủ, cần ràng buộc tenant và quan hệ được phép, cùng kiểm tra actor đáng tin.

Chia sẻ theo field mà bỏ qua row-level authorization vẫn có thể tiết lộ dữ liệu. **Deny mặc định cần được áp ở cả object và field**.

## 7. Chia sẻ theo nhãn: điều kiện đầu vào, không phải giấy phép

Giả sử tổ chức có taxonomy minh họa **Public → Internal → Confidential → Restricted**. Các nhãn được quản trị theo chính sách nội bộ, không phải phân loại pháp lý phổ quát.

| Nhãn | Mặc định đối với chia sẻ ngoài | Khi nào có thể xét mở? |
| --- | --- | --- |
| **Public** | Không mặc định công khai mọi file đang mang nhãn Public nếu chưa xác nhận phiên bản phát hành. | Có quyết định xuất bản, kiểm tra quyền sở hữu và nội dung đúng phiên bản. |
| **Internal** | Không tự mở public-link hoặc external share. | Có use case/đối tác được duyệt và bản đầu ra phù hợp. |
| **Confidential** | Giới hạn nghiêm ngặt, không mở theo quan hệ đồng nghiệp chung. | Quyền cụ thể, mục đích, tối thiểu hóa field/row, kênh và phê duyệt tương xứng. |
| **Restricted** | Thông thường yêu cầu kiểm soát đặc biệt; không tự share. | Chỉ workflow có thẩm quyền và điều kiện nghiêm ngặt nếu chính sách cho phép. |
| **Missing / stale / pending** | Không suy thành Public. | Bảo vệ tạm, phân loại/review rồi mới chia sẻ. |

Nhãn dữ liệu chưa chắc thể hiện mọi hạn chế, ví dụ một file **Confidential** chứa secret hoạt động cần quy trình bảo vệ khác một hợp đồng Confidential thông thường. Có thể kết hợp **tag dữ liệu cá nhân, secret, contract obligation, locality, purpose restriction** và mức aggregate impact.

### Tài sản dẫn xuất

Một báo cáo tổng hợp có thể ít nhạy cảm hơn dữ liệu gốc, nhưng **không tự là Public** nếu nhóm nhỏ hoặc lọc nhiều chiều khiến người nhận suy ra thông tin. Ngược lại, một tập JOIN tên, địa chỉ và lịch sử giao có thể nhạy cảm hơn từng bảng. Phân loại đầu ra nên xét **nội dung thật, khả năng liên kết và người nhận**, không chỉ kế thừa nhãn thấp nhất.

## 8. Ma trận mặc định: người nhận và hành động

Ma trận sau chỉ là **một bộ giả định để thiết kế**, cần được owner phê duyệt theo nghiệp vụ:

| Tình huống | Trạng thái khởi đầu | Con đường để được phép |
| --- | --- | --- |
| Nhân viên tải file mới chứa dữ liệu nghiệp vụ. | Private/restricted workspace theo owner, chưa external share. | Phân loại và xem xét mục đích/nhóm quyền. |
| Nhân viên tạo public link cho file Internal. | Deny. | Tạo phiên bản đã duyệt công bố hoặc quy trình chuyển nhãn hợp lệ. |
| Service gửi dữ liệu đơn cho đối tác đã đăng ký. | Deny nếu chưa có grant cụ thể theo purpose/field/row. | Xác minh carrier assignment, kênh, dữ liệu tối thiểu, thời hạn. |
| Khách xem hồ sơ của mình. | Không có quyền public. | Cho phép sau xác thực và xác minh quan hệ/quyền ở use case self-service. |
| API export toàn bộ khách hàng cho nhóm phân tích. | Deny hoặc hold nếu chưa được phê duyệt. | Chọn dataset dẫn xuất/tổng hợp, trường/hàng cần và quyền cụ thể. |
| Tạo dashboard KPI đã xét nhóm nhỏ. | Private tới nhóm có nhiệm vụ. | Owner xét mức chi tiết và quyết định việc phát hành rộng hơn. |
| File không đọc được vì scan/OCR lỗi. | Không coi là an toàn để chia sẻ. | Xử lý thiếu bao phủ hoặc review có quyền. |
| Restore snapshot cũ có ACL rộng. | Không tự phát lại quyền công khai cũ. | Rà soát quyền, nhãn và điều kiện trước khi mở hệ thống cho người dùng. |

**Deny by default không có nghĩa mọi trường hợp đều cần reviewer duyệt tay.** Những luồng nghiệp vụ đã được phê duyệt có thể được tự động cấp **quyền hẹp theo điều kiện**, chẳng hạn một đơn đang giao được gửi tới carrier đang được phân công. Điều kiện phải **có thể xác thực và thu hồi**, tránh biến auto-allow thành quyền rộng lâu dài.

## 9. UX: trạng thái riêng tư phải là mặc định dễ hiểu

Một thiết kế tệ thường đặt nút chọn **“Share with anyone”** sẵn, buộc người dùng tự tắt; hoặc cho người dùng bấm qua cảnh báo không rõ hậu quả. Privacy by design yêu cầu **mặc định an toàn** và đường chia sẻ hợp lệ dễ hiểu.

### Các nguyên tắc thiết kế giao diện

1. **Tài sản mới không tự bật external/public sharing**.
2. **Hiển thị rõ phạm vi hiện tại**: chỉ tôi, nhóm dự án, tenant, đối tác cụ thể hay public.
3. **Không gộp view và edit**: cấp quyền xem không đồng nghĩa cho sửa/xóa/export.
4. **Không tick sẵn quyền rộng** cho toàn tổ chức hoặc mọi người có link.
5. **Cho xem trước dữ liệu sẽ gửi**: trường, bản ghi, attachment, quyền và thời hạn.
6. **Có lựa chọn hẹp hơn**: một đối tác, quyền xem, link hết hạn, bản đã redaction, dataset tổng hợp.
7. **Có trạng thái “Tôi chưa chắc / Yêu cầu review”** thay vì ép chọn Public hoặc tự mở link.
8. **Thông báo lỗi có hành động tiếp theo**: xin phê duyệt, tạo bản ít dữ liệu hơn, chọn kênh được duyệt.
9. **Phản hồi sau khi thực thi**: đã tạo grant, đã gửi file, đang chờ hay bị chặn; không báo thành công khi transfer thất bại.
10. **Hiển thị và quản lý grant hiện hành**: ai đang xem được, mục đích, ngày hết hạn, nút thu hồi theo quyền.

### Không dùng dark pattern

Người dùng không nên bị thúc ép bằng lời “để sử dụng tính năng này, hãy đồng ý chia sẻ mọi dữ liệu với mọi đối tác” khi use case chỉ cần một trường và một bên nhận. Cần tách điều kiện thực sự bắt buộc với lựa chọn tùy chọn, đồng thời đánh giá căn cứ/điều kiện xử lý theo bối cảnh.

### Đường nghiệp vụ hợp lệ

Nếu chặn quá cứng mà không có cách xin duyệt hoặc gửi payload tối thiểu, người dùng có thể tìm đường ngoài hệ thống như email cá nhân hoặc USB. UX phải cho thấy **đường chia sẻ an toàn, có hạn và được hỗ trợ**, không biến chính sách thành trở ngại không thể giải quyết.

## 10. Inheritance: quyền kế thừa có thể phá mặc định an toàn

Quyền có thể được kế thừa từ **folder, workspace, nhóm, dự án, organization, resource hierarchy** hoặc template. Một child object vừa tạo có thể nhận quyền đọc rộng dù API tạo file không ghi grant trực tiếp.

### Những câu hỏi cần trả lời

- Folder cha có quyền **everyone-in-organization** hay **anyone-with-link** không?
- Tài liệu mới có nhãn cao hơn chính sách folder không?
- Thay đổi nhóm thành viên có tự mở quyền trên toàn bộ tài sản con không?
- Khi chuyển file sang folder khác, ACL mới có mở rộng quyền mà không review không?
- Một quyền share của cha có được override/giới hạn ở child không?
- App có index/preview nội dung trước khi quyết định quyền cuối cùng được áp không?

### Ví dụ chính sách

~~~text
Folder: Project-Collaboration
  Default members: project-team
  External guests: none

New file:
  content: customer-delivery-export
  classification: Confidential
  proposed effective access:
    read: explicitly assigned support team only
    external share: none
    public link: none
~~~

Đừng mặc định mọi hệ thống hỗ trợ **deny override trên quyền kế thừa** theo cùng cách. Có nơi quyền được **cộng dồn (additive ACL)** và muốn thu hẹp phải chuyển file vào vùng riêng, thay inheritance hoặc đổi quyền cha. Chính sách phải dựa trên **effective permissions** thực sự, không chỉ xem ACL được khai báo trên object.

### Kiểm tra ở thời điểm tạo và chuyển

Tạo file ở vùng Private rồi move sang một folder public có thể làm mở quyền. Ngược lại, tạo tạm trong folder public rồi mới đổi ACL tạo ra **cửa sổ phơi lộ**. Tốt nhất là đặt quyền hạn chế **trong cùng quy trình tạo/commit khả dụng**, và kiểm tra lại khi chuyển thư mục hoặc thay membership.

## 11. Public link, guest access và lời mời ngoài tổ chức

**Public-link sharing** là một rủi ro đặc thù vì link có thể được chuyển tiếp, lưu vào browser history, log, ticket hoặc công cụ khác.

### Một grant hợp lệ nên có gì?

| Thuộc tính | Giải thích |
| --- | --- |
| **resource_ref và version/snapshot** | Bản nào được cấp quyền; nội dung mới có tự được mở không? |
| **recipient_ref hoặc audience** | Người/nhóm cụ thể, hay link cho đối tượng có điều kiện. |
| **action scope** | View, comment, edit, download, print, export… |
| **purpose_ref** | Mục đích nào và có cho tái sử dụng không? |
| **field/row scope** | Dữ liệu nào được chia sẻ, có bản đã redaction/tổng hợp không? |
| **expiry** | Hạn dùng phù hợp; không mặc định “forever”. |
| **revocation** | Cách thu hồi và kết quả ở hệ thống đích. |
| **approval_ref** | Ai chấp thuận nếu policy yêu cầu. |
| **channel/security controls** | Xác thực người nhận, tải xuống, watermark, mã hóa nếu phù hợp. |

**Đường link là một phương thức truy cập, không phải bằng chứng quyền.** Khi có thể, kiểm tra danh tính và quyền của người mở link. Link chỉ dựa trên token có độ ngẫu nhiên đủ mạnh vẫn có thể **bị chuyển tiếp**; phải đánh giá nó như một loại quyền truy cập có đặc tính riêng, nhất là với dữ liệu nhạy cảm.

### Link hết hạn không chứng minh xóa bản tải xuống

Sau khi người nhận download file, việc thu hồi URL hoặc hết hạn link **không xóa được bản tải về** theo mặc định. Cần chính sách downstream, điều kiện chia sẻ, khả năng thu hồi thực tế và quy trình xử lý sự cố phù hợp.

### Guest không tự được quyền mọi tài sản nhóm

Thêm một guest vào nhóm dự án có thể khiến họ kế thừa quyền trên nhiều thư mục. Cần rà **effective permissions**, nhóm lồng nhau, nội dung cũ, search index và các hệ thống đồng bộ, thay vì chỉ kiểm tra file đang được gửi.

## 12. Điểm thực thi: quyết định không đủ, phải chặn thật

Kiến trúc chia sẻ thường có **Policy Decision Point (PDP)** và **Policy Enforcement Point (PEP)**. PDP trả quyết định; PEP thực thi ở nơi dữ liệu có thể rời ranh giới.

~~~mermaid
flowchart TD
    A["Actor / request share, export, link"] --> B["Identity, tenant, recipient registry"]
    B --> C["PDP: quyền + purpose + nhãn + scope"]
    D["Asset registry: owner, content version, label"] --> C
    E["Purpose / approval / recipient policy"] --> C
    C --> F{"Explicit allow hợp lệ?"}
    F -- "Không / chưa đủ" --> G["Deny hoặc hold, không chuyển dữ liệu"]
    F -- "Có" --> H["Projection / redaction / giới hạn hàng"]
    H --> I["PEP: API, storage, email, export, event"]
    I --> J{"Đã thực thi đúng?"}
    J -- "Có" --> K["Bên nhận theo scope đã duyệt"]
    J -- "Lỗi" --> L["Stop, xử lý lỗi và chuyển cấp"]
    G -. "Reason code" .-> M[("Audit tối thiểu")]
    I -. "Enforcement outcome" .-> M
    K --> N["Retention, revoke, review thay đổi"]
    N --> D
~~~

### Đặt chặn ở ranh giới đáng tin

**Frontend:** biểu diễn policy và hướng dẫn người dùng; không được coi là hàng rào duy nhất.

**Backend API:** xác minh actor, object, recipient, purpose, bản ghi, trường, grant và thời hạn từ nguồn đáng tin.

**Storage/collaboration:** kiểm tra ACL thực tế, link, guest, preview và folder inheritance.

**Data export:** chỉ tạo đúng file/dataset được phép; không tự chụp snapshot toàn bộ rồi lọc sau.

**Event/webhook:** consumer và topic có quyền, payload giới hạn, replay theo policy.

**Endpoint/browser:** đánh giá các đường download, sync, offline trong phạm vi kỹ thuật cho phép.

### Chặn ở một kênh không đủ

Nếu UI Share chặn nhưng endpoint **/api/export?all=true** vẫn cho tải, default deny chưa hoàn chỉnh. Phải inventory các đường dữ liệu và kiểm thử **bypass UI**, kể cả batch job và service-to-service.

## 13. Default deny ở API và dịch vụ Spring Boot

Ví dụ dưới đây minh họa **quy trình kiểm tra có điều kiện** cho một request chia sẻ, không phải một hệ thống hoàn chỉnh hay chính sách chung cho mọi doanh nghiệp.

### 13.1. Mô hình request

~~~json
{
  "asset_ref": "shipment-dataset-014",
  "requested_action": "EXPORT",
  "recipient_ref": "carrier-ref-07",
  "purpose_ref": "assigned_delivery_fulfillment",
  "requested_field_set": "basic_delivery_v2",
  "requested_row_scope": "assigned_shipments_only"
}
~~~

Các giá trị trong JSON là **dữ liệu giả**. Chỉ các field liên quan tới yêu cầu chia sẻ có mặt; **không nhúng dữ liệu khách hàng vào yêu cầu cấp quyền** chỉ để hệ thống đánh giá.

### 13.2. Pseudocode: deny khi thiếu bất kỳ điều kiện nào

~~~text
function authorizeShare(actor, request, now):
    if actor is not authenticated:
        return DENY("unauthenticated")

    asset = assetRegistry.getCurrent(request.assetRef)
    if asset is missing:
        return DENY("not_available")

    if not accessPolicy.canInitiateShare(actor, asset):
        return DENY("not_authorized")

    recipient = recipientRegistry.resolve(request.recipientRef)
    if recipient is missing or not recipient.isCurrentlyApproved:
        return DENY("recipient_not_approved")

    classification = classificationRegistry.forVersion(
        asset.ref, asset.currentVersion
    )
    if classification is missing or not classification.isApproved:
        return HOLD("classification_required")

    purpose = purposeRegistry.getApproved(request.purposeRef)
    if purpose is missing or not purpose.permits(asset, recipient):
        return DENY("purpose_not_permitted")

    if not processingConditions.permit(asset, purpose, recipient):
        return DENY("processing_conditions_not_met")

    contract = fieldRowPolicy.resolveApprovedContract(
        asset, recipient, purpose, request.requestedFieldSet
    )
    if contract is missing:
        return DENY("field_or_row_scope_not_permitted")

    grant = grantRegistry.getApplicable(
        actor, asset, recipient, purpose, request.requestedAction, now
    )
    if grant is missing or grant.isRevoked or grant.isOutOfScope:
        return DENY("explicit_allow_not_found")

    if prohibitedActionPolicy.matches(asset, recipient, request):
        return DENY("non_overridable_prohibition")

    return ALLOW(
        assetVersion=asset.currentVersion,
        recipient=recipient.id,
        fieldContract=contract.id,
        rowScope=contract.rowScope,
        expiresAt=grant.expiresAt
    )
~~~

Không để client tùy ý đặt **grant.isApproved**. Backend phải xác thực các quyết định có thẩm quyền và tạo payload theo scope trong **một đường xử lý tin cậy**. Với job bất đồng bộ, kiểm tra lại quyền/phiên bản/đích tại thời điểm thực sự gửi dữ liệu hoặc sử dụng snapshot được duyệt và có ràng buộc phù hợp.

### 13.3. Spring Security: phương thức phải từ chối khi không đủ quyền

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class SharingControllerExample {

    private final AuthorizedExportService exportService;

    public SharingControllerExample(AuthorizedExportService exportService) {
        this.exportService = exportService;
    }

    @PostMapping("/api/shares/exports")
    @PreAuthorize("@shareGate.canRequest(authentication)")
    public ExportReceipt requestExport(@RequestBody ExportRequest request) {
        // Quyền ở method là kiểm tra sơ bộ.
        // Service phải xác minh object/recipient/purpose/scope/grant.
        return exportService.createAuthorizedExport(
            request, org.springframework.security.core.context
                .SecurityContextHolder.getContext().getAuthentication()
        );
    }
}
~~~

**AuthorizedExportService, ExportRequest, ExportReceipt và shareGate** là thành phần giả định. Annotation **@PreAuthorize** chỉ có hiệu lực khi cấu hình method security đúng; nó không thay thế kiểm tra **quyền ở cấp object, field và recipient**. Nếu dùng Spring Security, cần rà soát matcher và cấu hình mặc định ở endpoint, đường admin, async worker và actuator theo nhu cầu. Không giả định framework tự áp “deny all” cho toàn bộ code chỉ vì có một annotation.

### 13.4. Các quy tắc “fail closed”

Nếu dịch vụ phân loại, grant registry hoặc recipient registry **không phản hồi**, không được suy thành allow ở kênh nhạy cảm. Có thể **hold job**, yêu cầu retry, dùng thông tin snapshot tin cậy còn hiệu lực khi policy cho phép, hoặc chuyển workflow đặc biệt được duyệt. Cần quyết định rõ cho từng loại hành động, không áp một cơ chế fail-closed máy móc làm mất khả năng khẩn cấp của cả hệ thống.

## 14. SQL và row-level filtering: không đợi tới Java mới chặn

Khi một đối tác chỉ được nhận một phần dữ liệu, nên **lọc ngay tại nguồn** bằng các tham số ràng buộc với danh tính và mục đích đã xác minh.

### Ví dụ thiếu phạm vi

~~~sql
-- KHÔNG phù hợp: client biết order_ref có thể đọc mà không kiểm tra
-- tenant, đối tác được phân công và trường thật sự cần.
SELECT *
FROM shipments
WHERE shipment_ref = :shipment_ref;
~~~

### Ví dụ query có giới hạn

~~~sql
-- Bảng và trường giả định; quyền cần được kiểm tra ở tầng tin cậy.
SELECT
    s.shipment_ref,
    s.province_code,
    s.delivery_location_detail,
    s.delivery_window
FROM shipments AS s
JOIN carrier_assignments AS a
  ON a.tenant_ref = s.tenant_ref
 AND a.shipment_ref = s.shipment_ref
WHERE s.tenant_ref = :authorized_tenant
  AND s.shipment_ref = :requested_shipment
  AND a.carrier_ref = :authenticated_carrier
  AND a.active = TRUE;
~~~

**Các điều kiện ở query không tự tạo quyền.** authenticated_carrier phải được xác minh, assignment phải có giá trị hiện hành, và cả field-set phải có trong contract. Một số nghiệp vụ cần ràng buộc thêm thời hạn hoặc trạng thái xử lý.

### Row-level security (RLS)

Hệ quản trị có cơ chế **row-level security** có thể tăng phòng vệ bằng cách áp điều kiện tại DB, đặc biệt với nhiều ứng dụng chia sẻ cùng nguồn. Nhưng RLS **không thay field minimization** và không tự hiểu purpose, recipient hoặc quyền công bố. Cần đánh giá tài khoản DB, bypass role, session context, multi-tenant và test hệ quản trị được sử dụng; không giả định mọi DB có cú pháp hoặc năng lực giống nhau.

### View và DTO theo purpose

Một **database view/projection** hoặc DTO theo use case giúp giảm cột rời DB. Không chỉ dùng **@JsonIgnore** trên entity đã load đầy đủ, vì dữ liệu thừa vẫn có thể nằm trong memory/log/cache. Dữ liệu chỉ cần tính toán tổng có thể **GROUP BY** ở DB rồi trả số tổng hợp thay vì từng người.

## 15. Chính sách dưới dạng cấu hình quản trị

YAML sau là **tài liệu chính sách minh họa**, không phải cú pháp chuẩn của một nền tảng cụ thể. Mục đích là làm rõ những thành phần cần triển khai và kiểm thử.

~~~yaml
policy_id: privacy_default_deny_sharing
policy_version: 2
owner: data_governance
description: "No sharing unless the applicable scope is explicitly approved"
scope:
  assets:
    - business_documents
    - customer_records
    - partner_exports
    - derived_datasets
  actions:
    - share_external
    - create_public_link
    - bulk_export
    - send_partner_event
defaults:
  external_sharing: deny
  public_link_creation: deny
  unknown_recipient: deny
  missing_label_or_pending_review: hold_without_transfer
  stale_asset_version: hold_without_transfer
  policy_service_unavailable: hold_without_transfer
  inherit_broad_permissions_without_review: false
requirements:
  - verified_actor_authorization
  - verified_recipient_identity
  - approved_purpose_and_processing_conditions
  - current_asset_classification
  - approved_field_and_row_scope
  - current_time_bound_grant
  - applicable_non_overridable_rules_satisfied
sharing_contracts:
  assigned_carrier_basic_v2:
    recipient_type: approved_carrier
    purpose_ref: assigned_delivery_fulfillment
    allowed_fields:
      - shipment_ref
      - province_code
      - delivery_location_detail
      - delivery_window
    row_scope: active_carrier_assignments
    max_records_per_response: 100
    allow_extra_fields: false
enforcement:
  check_on_each_share_operation: true
  check_again_before_async_transfer: true
  server_side_authorization_only: true
  verify_effective_storage_permissions: true
  require_real_transfer_outcome: true
  log_raw_payload: false
exceptions:
  authorized_approver_required: true
  require_purpose_recipient_field_row_expiry: true
  deny_non_overridable_exception: true
  review_and_revoke_on_expiry: true
retention_policy_ref: approved_sharing_audit_and_exports_schedule
review_triggers:
  - new_data_category
  - new_recipient
  - group_membership_changed
  - content_or_label_changed
  - new_channel
  - shared_object_moved
  - policy_or_schema_changed
~~~

### Tránh lỗi cấu hình chỉ ở dạng giấy tờ

Đặt **external_sharing: deny** trong policy file không có tác dụng nếu adapter không đọc hoặc enforcement chưa bật. Cần xác định **policy engine**, điểm áp dụng, cách test, xử lý cấu hình không đồng bộ và quy trình rollback. Một policy có phiên bản 2 tại backend nhưng version 1 ở gateway có thể tạo quyết định khác nhau.

### Rule precedence

Khi có một grant allow và một cấm không được override, thứ tự ưu tiên phải được mô tả. Một cách hợp lý là **kiểm tra cấm bắt buộc/quyền/điều kiện xử lý trước**, rồi mới xét grant có hạn; xung đột hoặc trạng thái chưa chắc chắn dẫn tới hold/deny ở hành động nhạy cảm. Không dùng “first match wins” tùy thứ tự cấu hình nếu có thể vượt hard deny.

## 16. Ngoại lệ: cho phép có hạn thay vì mở quyền toàn cục

Default deny cần đi cùng **cơ chế phê duyệt hẹp**, giúp công việc hợp lệ vẫn diễn ra mà không yêu cầu sửa mọi rule.

### Một ngoại lệ tốt phải xác định

| Thành phần | Ví dụ minh họa |
| --- | --- |
| **Requester** | Nhân viên phụ trách đơn cần gửi lại file. |
| **Approver** | Owner hoặc người có thẩm quyền trong phạm vi. |
| **Asset/version** | Bản xuất của một đơn/nhóm đơn đã xác định. |
| **Recipient** | Một đối tác cụ thể được xác minh. |
| **Purpose** | Xử lý giao lại đơn thất bại. |
| **Action** | Cho phép gửi qua kênh đối tác được duyệt. |
| **Field/row scope** | Chỉ thông tin liên hệ cần cho đơn được phân công. |
| **Expiry** | Hết hạn khi tác vụ hoàn thành hoặc thời điểm được duyệt. |
| **Audit** | Quyết định, lý do, phiên bản, kết quả thực thi. |

### Mẫu hồ sơ

~~~yaml
exception_ref: privacy-share-exception-017
asset_ref: delivery-case-004
asset_version: 3
requester_ref: staff-ref-016
approved_by_ref: authorized-owner-ref-09
recipient_ref: verified-carrier-ref-07
purpose_ref: failed_delivery_resolution
action: share_external
channel_ref: approved_partner_channel
field_set_ref: minimum_contact_for_assigned_order
row_scope_ref: assigned_case_orders_only
effective_from: "2026-12-01T00:00:00Z"
expires_at: "2026-12-02T00:00:00Z"
hard_prohibition_override: false
review_after_expiry: true
audit_ref: share-audit-017
~~~

Đây là **ví dụ giả**, không tự cấp quyền. Một số hoạt động có thể **không được phép ngoại lệ** theo chính sách hoặc quy định áp dụng. Không dùng ngoại lệ để bỏ qua mục đích/điều kiện xử lý, hoặc nhập một lý do tự do rồi tự động vượt mọi lệnh chặn.

### Hủy và hết hạn

Grant/exception cần có trạng thái thu hồi, thời điểm hết hiệu lực và hành vi nhất quán trên các PEP. **Thu hồi grant không bảo đảm xóa dữ liệu đã tải xuống**, nên phải quản lý luồng downstream và điều kiện xử lý dữ liệu ở bên nhận.

## 17. Dữ liệu chưa phân loại, thiếu thông tin hoặc scan không đầy đủ

Những trạng thái “unknown” cần đường xử lý riêng; không được dùng như **khoảng trống để tự allow**.

| Trạng thái | Quyết định phù hợp với hành động chia sẻ nhạy cảm |
| --- | --- |
| **Missing label** | Không suy là Public; chặn/hold và yêu cầu phân loại theo policy. |
| **Suggested label chưa duyệt** | Tín hiệu tham khảo; xác minh quy trình duyệt và quyền. |
| **Asset version mới** | Không tái dùng approval cũ khi nội dung đổi ngoài phạm vi đã duyệt. |
| **OCR/scan thiếu trang** | Không coi “no match” ở phần đọc được là toàn file an toàn. |
| **Recipient chưa xác minh** | Không gửi tới địa chỉ/endpoint mới trước khi có danh tính/phạm vi hợp lệ. |
| **Purpose không rõ** | Yêu cầu định nghĩa và xét mục đích, không nhận “business needs” làm đủ bằng chứng. |
| **Policy registry lỗi** | Có quy trình dự phòng, thường hold/deny hành động rủi ro cao; không fail-open. |
| **Grant đã hết hạn/thu hồi** | Không tiếp tục chia sẻ theo grant cũ, kể cả job retry hoặc link đã tồn tại. |

**Deny hoặc hold không có nghĩa xóa tài sản**. Người tạo có thể cần lưu bản nháp ở khu vực hạn chế, owner có thể cần review, hoặc service nội bộ có thể được phép hoàn tất một tác vụ riêng. Việc chặn tại **điểm chuyển dữ liệu** không nên gây mất dữ liệu hoặc ngăn các hành động cần thiết để sửa lỗi chính sách.

## 18. Race condition và TOCTOU khi chia sẻ

**Time-of-check to time-of-use (TOCTOU)** xảy ra khi điều kiện cho phép được kiểm tra rồi thay đổi trước khi dữ liệu thực sự được chuyển.

Ví dụ:

1. Lúc 09:00, carrier A được phân công đơn X và có grant xem địa chỉ.
2. Lúc 09:01, đơn X chuyển sang carrier B; grant A bị thu hồi.
3. Lúc 09:02, job export tạo trước đó bắt đầu gửi địa chỉ cho A.

Nếu job chỉ tin approval lúc 09:00, có thể gửi sai đối tác.

### Các biện pháp có thể kết hợp

- **Gắn quyết định với asset version/snapshot** và phạm vi dữ liệu thực sẽ dùng.
- **Reauthorize tại thời điểm chuyển** theo policy và trạng thái phân công hiện hành.
- **Hạn chế thời gian sống của grant/export job** và token.
- **Dùng giao dịch, optimistic version, khóa hoặc snapshot nhất quán** khi kiến trúc đòi hỏi.
- **Dừng hoặc đặt lại job** khi recipient, label, nội dung hoặc purpose thay đổi.
- **Đảm bảo retry và replay kiểm tra lại quyền**, không chỉ sao chép payload đã tạo trước khi thu hồi.
- **Phân biệt transfer attempted với transfer succeeded**; log lỗi đầy đủ về trạng thái nhưng không ghi payload thô.

### Không thể thu hồi mọi thứ

Nếu dữ liệu đã đi tới bên nhận trước khi thu hồi quyền, kiểm tra TOCTOU không đảo ngược được việc chuyển trước đó. Cần có **thỏa thuận sử dụng, giới hạn retention và quy trình ứng cứu** phù hợp với mức tác động.

## 19. Chia sẻ theo trường, hàng và độ chi tiết

Default deny không nên chỉ trả **allow toàn bộ file** hoặc **deny toàn bộ file**. Với use case hợp lệ, phương án thường tốt hơn là **cấp đúng dữ liệu cần**.

### Ma trận use case giao hàng

| Trường | Đối tác giao được phân công | Dashboard thống kê | Nhân viên hỗ trợ xem status |
| --- | --- | --- | --- |
| **shipment_ref** | Cần để xử lý đúng đơn. | Không cần ở đầu ra tổng hợp. | Cần tham chiếu đơn. |
| **delivery_address** | Chỉ khi phương thức giao cần địa điểm đầy đủ. | Không; có thể chỉ dùng province_code. | Không cần cho màn hình chỉ trạng thái. |
| **recipient_phone** | Có điều kiện, khi liên hệ qua số là cần và được duyệt. | Không. | Không cho màn hình status nếu không có nhu cầu. |
| **purchase_history** | Không. | Không. | Không. |
| **delivery_status** | Có thể cần theo nghiệp vụ. | Dùng để tính số liệu tại nguồn. | Cần. |
| **province_code** | Có thể là thành phần địa chỉ. | Cần làm chiều thống kê. | Không tự cần. |
| **on_time_flag** | Không cần cho thực hiện đơn. | Cần để tính KPI. | Không. |

Đây là mô hình giả định, không phải yêu cầu cố định cho mọi doanh nghiệp. Điểm quyết định là **mỗi recipient/purpose có field contract riêng**.

### Chia sẻ bản dẫn xuất thay vì bản gốc

Với báo cáo theo tỉnh/tháng, có thể query **COUNT/GROUP BY** tại nguồn để không xuất tên, số điện thoại hoặc địa chỉ chi tiết. Với file cần công bố, có thể tạo bản **redacted** được kiểm chứng rồi duyệt nhãn cho **chính phiên bản đó**. Không che bằng UI trong khi raw payload vẫn nằm trong network response.

### Tránh vượt scope qua nhiều truy vấn nhỏ

Một API chỉ cho 100 dòng mỗi request không đủ nếu recipient có thể gọi liên tục để lấy toàn bộ dataset ngoài nhu cầu. Cần kiểm soát **phạm vi tổng thể, quyền theo từng bản ghi, rate/export quota phù hợp và giám sát bất thường**, không chỉ giới hạn page size.

## 20. API, event, email, dashboard và file export: cùng nguyên tắc

### 20.1. API

Khi request không có grant, backend trả lỗi an toàn và không xuất dữ liệu. **Không tin frontend**: API trực tiếp, SDK và endpoint nội bộ cũng phải kiểm tra. Tránh trả thông điệp lỗi làm lộ người/tài sản có tồn tại nếu caller chưa có quyền.

### 20.2. Event và webhook

Không publish **full entity** lên một topic mà mọi consumer đều đọc được. Tách event theo purpose, schema tối thiểu và ACL consumer. Retry/DLQ/replay phải có retention/quyền, kiểm tra thông tin đã lỗi thời và khả năng gửi ngoài.

### 20.3. Email

Kiểm tra **body, người nhận, CC/BCC, attachment, link chia sẻ, domain và phân loại**. Một email tiêu đề bình thường không làm attachment Confidential trở nên Public. DLP email có thể giúp chặn kênh, nhưng phải biết khả năng quét file nén/mã hóa, chế độ monitor và kết quả chặn thực tế.

### 20.4. Dashboard

Không cho export hoặc drill-down quá rộng chỉ vì người dùng được phép xem biểu đồ. Kiểm tra **nhóm nhỏ, kết hợp filter, dataset nguồn, quyền ở API dữ liệu nền** và khả năng tạo snapshot. Trạng thái mặc định có thể là dashboard chỉ mở cho nhóm phân tích được phê duyệt.

### 20.5. CSV, XLSX và PDF

Xuất file mới từ **allowlist**. Ẩn cột Excel không loại dữ liệu; che chữ PDF bằng hình màu không bảo đảm text layer/metadata đã mất. File sau redaction cần được kiểm chứng, xét cả sheet ẩn, comment, formula, attachment và lịch sử nếu định dạng hỗ trợ. Với CSV, cần xử lý nguy cơ **formula injection** từ dữ liệu nhập không tin cậy khi tệp được mở bằng bảng tính.

### 20.6. Browser và offline

Một response chỉ dành cho một user không được mặc định vào shared CDN cache. Cần xác định HTTP Cache-Control theo tính nhạy cảm; khi không muốn cache lưu, **no-store** khác với **no-cache** (có thể lưu nhưng phải revalidate). Offline storage/service worker và dữ liệu trong browser có lifecycle riêng; thu hồi quyền không tự xóa mọi bản đã lưu trên thiết bị.

## 21. Chính sách cho hợp tác nội bộ không làm gián đoạn công việc

Default deny thường bị hiểu nhầm thành “mỗi lần đồng nghiệp mở file đều phải xin phép”. Một thiết kế tốt có thể cấp **grant theo vai trò/nhóm công việc đã được phê duyệt**, không cần review thủ công cho từng thao tác đọc.

### Ví dụ cấp quyền hẹp theo workflow

- Tạo ticket hỗ trợ → nhân viên được **phân công ticket** có quyền xem đúng trường phục vụ xử lý.
- Ticket chuyển nhân viên khác → quyền cũ được kiểm tra/thu hồi, quyền mới có phạm vi phù hợp.
- Một báo cáo tổng hợp được owner công bố nội bộ → nhóm phân tích có quyền xem bản đã duyệt, không được truy cập toàn bộ raw data.
- Tài liệu hướng dẫn nội bộ không nhạy cảm → có thể có grant cho nhóm nhân viên đã xác định theo chính sách.
- Bên ngoài cần hồ sơ giao → dùng API contract với assignment, mục đích và thời hạn; không mở folder dữ liệu nguồn.

**Explicit allow có thể được biểu diễn bằng một rule đã được phê duyệt**, không nhất thiết là từng checkbox “Allow” do người quản trị bấm cho mỗi file. Quan trọng là rule rõ phạm vi, không tự mở rộng khi có tài sản/dữ liệu mới ngoài điều kiện.

### Tách quyền đọc, chia sẻ và cấp quyền

Người có quyền **view** có thể không có quyền **grant access** cho người khác. “Có thể đọc” và “có thể mời người khác” là hai quyền khác nhau; nếu hệ thống trộn chúng, một tài khoản hợp lệ có thể làm dữ liệu lan sang người không có nhu cầu.

## 22. Audit, monitoring và bằng chứng thực thi

Muốn chứng minh mặc định không chia sẻ, cần trả lời **yêu cầu nào bị từ chối, quyết định dựa trên rule nào, đã có payload chuyển đi chưa, grant nào được cấp và bao giờ hết hạn**.

### Event audit minh họa

~~~json
{
  "event_id": "share-decision-00082",
  "occurred_at": "2026-11-30T09:30:00Z",
  "actor_ref": "staff-ref-081",
  "asset_ref": "delivery-export-031",
  "asset_version": 5,
  "action": "SHARE_EXTERNAL",
  "recipient_category": "unverified_external_destination",
  "purpose_ref": "assigned_delivery_fulfillment",
  "classification": "confidential",
  "policy_ref": "privacy_default_deny_sharing:v2",
  "rule_id": "unknown_recipient_default_deny",
  "decision": "DENY",
  "enforcement_status": "BLOCKED_BEFORE_TRANSFER",
  "reason_code": "recipient_not_approved",
  "correlation_ref": "request-ref-9102"
}
~~~

Đây là dữ liệu giả. Sự kiện không ghi email thực, tên khách, địa chỉ, access token, file hay full request body. Các mã tham chiếu vẫn có thể liên kết với cá nhân và hoạt động doanh nghiệp, do đó **audit cũng cần phân loại, phân quyền, retention và giới hạn export**.

### Decision khác enforcement

| Trạng thái | Có thể kết luận gì? |
| --- | --- |
| **DENY_DECIDED** | Policy engine muốn chặn; chưa chắc adapter chặn được. |
| **BLOCKED_BEFORE_TRANSFER** | Có bằng chứng phù hợp PEP đã ngăn dữ liệu rời điểm thực thi. |
| **ALLOW_DECIDED** | Quyết định cho phép theo scope; chưa chứng minh truyền đúng payload. |
| **PAYLOAD_SCOPE_VALIDATED** | Field/row/recipient được kiểm tra tại điểm truyền. |
| **TRANSFER_ATTEMPTED** | Adapter đã bắt đầu gửi. |
| **TRANSFER_CONFIRMED** | Có xác nhận kỹ thuật về chuyển tới điểm nhận, không đồng nghĩa đã xóa downstream. |
| **DETECTED_AFTER_TRANSFER** | Phát hiện sau khi dữ liệu rời đi; cần xử lý sự cố. |

Không báo cáo “100% vụ vi phạm bị chặn” chỉ dựa trên số lần PDP trả Deny; phải đo **PEP coverage và enforcement success**.

## 23. Log, backup, test và bản sao: nơi mặc định deny thường bị bỏ quên

Một chính sách external share nghiêm ngặt có thể bị vô hiệu bởi **bản copy dữ liệu sản xuất sang staging**, log chứa request body, kho test hoặc backup được restore với ACL cũ.

### Những nguyên tắc cần có

**Log/tracing:** ghi event metadata, request_ref, rule_id, outcome và thời gian; không ghi dữ liệu khách hàng, secret hay token để debug thông thường. Chẩn đoán sâu phải có quyền, phạm vi và thời hạn.

**Cache:** cache response thuộc user/tenant không được trở thành shared cache chung. Khi quyền đổi, cache hit không được bỏ qua authorization. TTL không tương đương xóa khỏi snapshot.

**Test/staging:** không copy full production dataset mặc định. Tạo fixture giả hoặc dữ liệu được xử lý theo quy trình hợp lệ, dùng field nhạy cảm giả để kiểm thử không rò rỉ.

**Backup/restore:** xác định nhãn/quyền hiệu lực sau phục hồi. Không mặc định phục hồi link công khai cũ hoặc grant đã hết hạn. Có thể cần xử lý dữ liệu quá hạn sau restore và đối soát với registry hiện hành.

**Search/index/preview:** dữ liệu gốc chưa được share nhưng snippet có thể được index cho toàn bộ nhân viên. Quyền tìm kiếm phải phản ánh hiệu lực quyền nguồn; không cho caller suy ra nội dung qua tiêu đề, metadata hoặc trích đoạn.

### Quyền trong các công cụ quản trị

Tài khoản vận hành, data engineer và admin không nên mặc định có **quyền truy cập mọi raw payload vì có quyền cấu hình hệ thống**. Cần phân quyền quản lý cấu hình khác với đọc nội dung, theo năng lực nền tảng; có audit các truy cập nhạy cảm và đường xử lý khẩn cấp có kiểm soát khi cần.

## 24. Retention, revoke và xóa dữ liệu đã chia sẻ

Default deny quản lý **quyết định mở quyền ban đầu**, nhưng Privacy by design còn yêu cầu xử lý khi mục đích thay đổi hoặc kết thúc.

### Vòng đời một grant

~~~mermaid
stateDiagram-v2
    [*] --> NotGranted
    NotGranted --> Requested: share_request
    Requested --> Denied: policy_not_satisfied
    Requested --> PendingReview: owner_review_needed
    Requested --> ActiveGrant: all_conditions_approved
    PendingReview --> ActiveGrant: approved_with_scope
    PendingReview --> Denied: rejected_or_expired
    ActiveGrant --> Revoked: owner_or_policy_revokes
    ActiveGrant --> Expired: grant_expiry
    ActiveGrant --> Revalidate: content_recipient_purpose_changed
    Revalidate --> ActiveGrant: approved_for_current_scope
    Revalidate --> Revoked: no_longer_allowed
    Denied --> [*]
    Revoked --> [*]
    Expired --> [*]
~~~

Các trạng thái là mô hình ứng dụng giả định, không phải chuẩn bắt buộc. Khi grant bị thu hồi hoặc hết hạn, điểm thực thi phải ngừng cho phép các request mới theo scope cũ.

### Ngừng chia sẻ và xóa là hai nhiệm vụ khác nhau

**Revoke:** ngừng quyền truy cập mới tới tài sản trong hệ thống kiểm soát được.

**Stop processing:** chấm dứt sử dụng dữ liệu cho một purpose không còn được phép, theo điều kiện áp dụng.

**Delete/dispose:** xử lý bản dữ liệu hoặc bản sao khi hết mục đích/nghĩa vụ.

**Downstream handling:** đối tác đã nhận dữ liệu có thể còn bản copy, cache, backup hoặc log; cần điều kiện trách nhiệm, lịch và bằng chứng phù hợp.

Không hứa **thu hồi hoàn toàn** một file đã được tải xuống, hoặc xóa tức thời mọi bản backup nếu hệ thống không hỗ trợ. Cần mô tả thực tế quyền kiểm soát và quy trình để hạn chế rủi ro.

### Data map chia sẻ và bản sao

~~~mermaid
flowchart LR
    S[("Nguồn / asset version")] --> P["Projection / bản được duyệt"]
    P --> E["PEP: API, event, file hoặc link"]
    E --> R[("Kho / thiết bị bên nhận")]
    E -. "Audit tối thiểu" .-> L[("Audit nguồn")]
    E -. "Retry / queue" .-> Q[("Dữ liệu tạm")]
    R --> C[("Cache / export / search")]
    R --> B[("Backup bên nhận")]
    R --> X["Hết hạn mục đích / dừng quyền"]
    X --> D["Xử lý dùng tiếp và xóa theo điều kiện"]
    Q --> T["Hạn giữ và xử lý dữ liệu tạm"]
    S --> V["Thay nhãn/phiên bản → review grant"]
    V --> E
~~~

## 25. Vận hành chính sách và các chỉ số thực chất

Triển khai cần có owner, tài liệu chính sách, kiểm thử tự động và đối soát vận hành. Không chỉ đo tỷ lệ **share button đã tắt theo mặc định**.

| Chỉ số | Ý nghĩa | Giới hạn khi diễn giải |
| --- | --- | --- |
| **Tài sản có effective public access khi tạo** | Phát hiện object mới vô tình công khai. | Phải tính cả inherited ACL, không chỉ cột public=false. |
| **Unclassified external-share attempts** | Yêu cầu chia sẻ trước khi có nhãn được duyệt. | Số lượng cao có thể do UX khó dùng, không tự là hành vi xấu. |
| **Grants không có purpose/recipient/expiry** | Phát hiện quyết định mở quyền quá rộng. | Có luồng được duyệt riêng cần xem điều kiện, không máy móc đếm. |
| **Active public links** | Theo dõi link đang mở và tuổi quyền. | Link có thể đã bị copy hoặc file tải xuống. |
| **Share decisions vs enforcement outcomes** | Đo mức chặn thật. | PDP Deny không đủ chứng minh không có transfer. |
| **Effective-permission mismatch** | Phát hiện lệch giữa policy và ACL thực. | Đánh giá cả folder/guest/group/inheritance. |
| **Unauthorized field/row requests** | Tìm điểm client cố mở rộng scope. | Có thể do lỗi contract, không mặc định là tấn công. |
| **Stale approvals / expired exceptions** | Phát hiện grant/approval ngoài phạm vi hiện hành. | Cần kiểm tra cả job retry và API cũ. |
| **Time-to-review** | Thời gian xử lý yêu cầu chia sẻ hợp lệ. | Quá chậm có thể tạo đường vòng ngoài kiểm soát. |
| **Downstream retention coverage** | Biết bản xuất/đối tác có quy trình xử lý. | Không khẳng định đã xóa nếu chỉ có mô tả chính sách. |
| **Audit/log leakage findings** | Phát hiện payload bị ghi vào kênh thứ cấp. | Dùng fixture hoặc kiểm tra metadata, không nhân bản dữ liệu thật. |

### Chu trình quản lý thay đổi

1. **Inventory** các điểm chia sẻ và effective permissions hiện tại.
2. **Xác định taxonomy, purpose, owner và điều kiện share** theo asset.
3. **Thiết kế mặc định và explicit grants** cho từng use case, bảo đảm hoạt động nghiệp vụ hợp lệ.
4. **Kiểm thử ở chế độ mô phỏng/monitor** khi cần để hiểu false positive và tác động nghiệp vụ; monitor **không phải đã chặn**.
5. **Bật enforcement có phạm vi**, kiểm tra API/storage/adapter thật và đường vòng.
6. **Theo dõi lỗi, exception, backlog, grant cũ, user complaints** với đường hỗ trợ.
7. **Đánh giá lại khi thêm nguồn, đối tác, SDK, recipient, trường, nhãn hoặc kênh chia sẻ**.

Một thay đổi policy có thể làm ảnh hưởng các luồng tích hợp đang hoạt động. Phải có version, kiểm thử, kế hoạch rollback **không mở quyền bừa bãi** và cách xử lý các grant đã cấp dưới chính sách cũ.

## 26. Bộ kiểm thử default deny sharing

### Ma trận kiểm thử end-to-end

| Ca kiểm thử | Dữ liệu/điều kiện giả | Kỳ vọng |
| --- | --- | --- |
| **New object default** | Tạo file nghiệp vụ mới không có grant. | Không public/external share; effective permissions đúng policy. |
| **Parent ACL inheritance** | Tạo file Confidential trong folder có quyền rộng. | Không vô tình mở file; chặn, cách ly hoặc xử lý cấu hình theo thiết kế. |
| **Public link API bypass** | Gọi endpoint tạo link trực tiếp, bỏ UI. | Backend từ chối nếu không có quyền/phê duyệt. |
| **Missing label** | File chưa được phân loại, yêu cầu gửi bên ngoài. | Hold/deny, không chuyển dữ liệu. |
| **Stale approval** | File phiên bản 2 được duyệt, phiên bản 3 thêm attachment. | Không tái dùng approval ngoài phạm vi cho phiên bản 3. |
| **Unknown recipient** | Địa chỉ/endpoint mới chưa trong registry. | Deny/hold, không suy allow từ chuỗi caller khai. |
| **Cross-tenant** | Hai tenant có order_ref giống nhau. | Không đọc/ghi grant hoặc export chéo. |
| **Field allowlist** | Caller yêu cầu thêm payment_details. | Không đưa field đó vào response/export. |
| **Row scope** | Carrier chỉ được giao 2 trong 10 đơn. | Chỉ có dữ liệu của 2 đơn được phân công. |
| **Permission revocation** | Xóa assignment khi cache vẫn còn. | Request tiếp theo bị từ chối; cache không vượt quyền. |
| **Group membership change** | Guest được thêm vào group cha. | Tài sản nhạy cảm không tự mở ngoài phạm vi đã phê duyệt. |
| **Folder move** | Di chuyển file từ Private tới shared folder. | Kiểm tra effective permissions trước/khi chuyển, không tạo cửa sổ public. |
| **Public-link expiry** | Link hết hạn hoặc bị thu hồi. | Không cho truy cập mới; không tuyên bố xóa các bản đã tải. |
| **DLP monitor-only** | PDP hoặc scanner phát hiện vi phạm nhưng PEP chỉ monitor. | Báo đúng “detected/not blocked”, không ghi blocked. |
| **Policy timeout** | Registry không phản hồi trong lúc share. | Không fail-open; cơ chế hold/deny theo chính sách. |
| **Async export race** | Đổi recipient sau khi tạo job. | Kiểm tra lại ở điểm gửi/snapshot hợp lệ; không gửi sai đích. |
| **Retry/event replay** | Phát lại event sau khi recipient hết quyền. | Replay theo policy, không tự gửi dữ liệu cũ vượt scope. |
| **File metadata** | Spreadsheet có sheet/cột ẩn, PDF có text layer. | Bản chia sẻ thực sự loại nội dung không được phép. |
| **Search/preview leak** | Index chứa snippet từ file private. | User không có quyền không nhìn thấy snippet. |
| **Audit leak** | Payload giả có chuỗi đánh dấu nhạy cảm. | Log/ticket/trace không có raw payload hoặc secret. |
| **Backup restore** | Phục hồi ACL đã public trước khi bị thu hồi. | Không phục hồi quyền công khai lỗi thời; đối soát và xử lý phù hợp. |
| **Authorized workflow** | Đối tác hợp lệ, đúng đơn/field và purpose, grant còn hạn. | Allow đúng scope, không chặn sai nghiệp vụ và không gửi thừa. |

### Gherkin minh họa

~~~gherkin
Feature: Default deny sharing in privacy by design

  Scenario: A new confidential asset is not publicly shared
    Given a user creates a new business document
    And the document has no approved external sharing grant
    When another unauthenticated user requests its public link
    Then the system denies access
    And no document body or preview is returned

  Scenario: Missing sharing approval denies external export
    Given a dataset has an approved Confidential classification
    And the export recipient has not been approved for its purpose
    When an authorized employee requests external export
    Then the service does not transfer the dataset
    And audit records a safe denial reason without raw data

  Scenario: Access remains restricted on cache hit
    Given a user previously had access to a shipment
    And a cached response still exists
    When the user's assignment is revoked
    Then subsequent requests are denied under current policy
    And cached data is not served to the revoked identity

  Scenario: A legitimate carrier receives only assigned fields
    Given an approved carrier has an active shipment assignment
    And a purpose-specific field contract is approved
    When the carrier requests the shipment information
    Then the server selects only assigned records and permitted fields
    And no purchase history or payment details are transferred

  Scenario: Policy outage cannot silently allow sharing
    Given an external sharing request needs policy verification
    And the policy service is unavailable
    When the export job attempts to send data
    Then the transfer is held or denied as specified by safe fallback
    And no success event is emitted before enforcement is verified
~~~

Những kịch bản trên là **acceptance criteria**, chưa phải chứng cứ đã chạy trong một hệ thống cụ thể. Test cần kiểm tra kết quả tại **nơi thực sự truyền hoặc lưu dữ liệu**, không chỉ status code ở frontend.

## 27. Bài tập thực hành: cổng hỗ trợ khách và chia sẻ với đối tác

### Bối cảnh

Một doanh nghiệp vận hành cổng hỗ trợ nhiều tenant, gồm:

- **A — Ticket hỗ trợ:** mã ticket, loại vấn đề, trạng thái, ghi chú tự do, lịch sử hỗ trợ.
- **B — Dữ liệu giao nhận:** mã đơn, tên người nhận, địa chỉ, số liên hệ, trạng thái giao và lịch sử mua.
- **C — Báo cáo chất lượng:** tỷ lệ xử lý đúng hạn theo nhóm hỗ trợ/tuần; có nhóm rất nhỏ.
- **D — File tích hợp:** chứa chuỗi nghi secret dùng bởi hệ thống đối tác.
- **E — Hướng dẫn nội bộ:** đã được chủ sở hữu phê duyệt cho nhóm nhân viên cụ thể.

Hiện tại app có những hành vi:

1. File mới mặc định có quyền **anyone-in-organization can view**.
2. Người tạo ticket có thể thêm bất kỳ địa chỉ ngoài công ty vào mục Share.
3. Backend chỉ kiểm tra đăng nhập, không kiểm tra ticket thuộc quyền xử lý.
4. Export B trả nguyên CustomerEntity; đối tác chỉ được giao một số đơn.
5. File được đặt nhãn Internal nhưng một link public cũ vẫn đang hoạt động.
6. Event **TICKET_UPDATED** chứa toàn bộ ghi chú và được gửi tới một topic có nhiều consumer.
7. Khi không kết nối được policy service, API tự cho phép để “không gián đoạn”.
8. Snapshot production được sao chép sang staging; log debug lưu raw payload.

### Yêu cầu

1. Viết **tuyên bố default deny** cho từng loại tài sản A–E, nêu ai có thể nhận quyền ban đầu và điều gì không tự mở.
2. Phân biệt **quyền view, edit, share, export, public-link** và quyền truy cập theo tenant/object.
3. Thiết kế **policy matrix** actor × action × label × recipient × purpose × scope cho ít nhất ba use case.
4. Với B, lập **field/row allowlist** gửi đối tác giao vận và giải thích vì sao không chuyển lịch sử mua.
5. Với C, xác định khi nào báo cáo tổng hợp có thể cần kiểm soát nhóm nhỏ và xét lại nhãn.
6. Với D, nêu cách xử lý khi nghi lộ secret: chặn chia sẻ chưa hợp lệ, chuyển security có thẩm quyền và tránh ghi giá trị vào ticket/log.
7. Thiết kế quy trình tạo public link chỉ cho **bản được duyệt**, có audience, quyền, expiry, revoke và audit.
8. Xử lý việc file được **move vào folder có quyền rộng**, guest được thêm vào nhóm và cached response còn tồn tại khi quyền bị thu hồi.
9. Đề xuất response và reason code cho tình huống share bị chặn mà **không tiết lộ nội dung bị bảo vệ**.
10. Vẽ data map cho API, export, event, log, search, preview, backup, test và bên nhận.
11. Tạo tối thiểu **tám ca kiểm thử**: unauthenticated, cross-tenant, no grant, stale label, explicit grant, field over-sharing, fail-closed, async race, restore.
12. Mô tả ứng cứu khi phát hiện file B đã được gửi nhầm: giới hạn tiếp tục truyền, xác minh người nhận/tập dữ liệu, bảo vệ bằng chứng tối thiểu, chuyển cấp theo quy trình và xử lý bản sao downstream.

### Hướng giải tham khảo

**A:** nhân viên được phân công ticket mới có quyền đọc những thông tin cần cho xử lý; ticket không tự hiện với mọi tenant. **B:** đối tác giao nhận chỉ có quyền với đơn được giao và field cần để thực hiện giao, theo purpose/contract. **C:** kết quả tổng hợp có thể không cần định danh nhưng nhóm nhỏ hoặc bộ lọc chồng lấn vẫn phải đánh giá. **D:** secret nghi hoạt động không được đem đi thử tùy tiện ở dịch vụ ngoài thẩm quyền; chuyển quy trình an toàn để xác minh và xử lý nếu cần. **E:** có thể chia sẻ nội bộ cho nhóm đã xác định như một explicit allow có phạm vi, không nhất thiết cần duyệt thủ công mỗi lần đọc.

Chính sách nên **deny mặc định mọi đường chia sẻ chưa được xác thực**, nhưng cung cấp quy trình **request → check purpose/recipient/label/field/row → approve → grant có hạn → transfer qua PEP → audit outcome → revoke/retention**. Với dữ liệu đã gửi nhầm, thu hồi link không tự xóa tệp đã tải; cần đánh giá phạm vi và nghĩa vụ xử lý trong quy trình sự cố phù hợp.

## 28. Những anti-pattern phổ biến

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Mặc định bật public-link cho file mới. | Dữ liệu có thể lộ trước khi phân loại. | Private/restricted theo policy và explicit grant. |
| Tên nhãn Public được xem là quyền công bố mọi file. | Có thể công bố phiên bản chưa phê duyệt hoặc file không thuộc quyền caller. | Kiểm tra quyết định công bố, nội dung, owner và version. |
| Chỉ ẩn nút Share ở UI. | API/export/webhook vẫn chuyển dữ liệu. | Chặn ở backend, storage và các PEP. |
| Chỉ kiểm tra role employee. | Toàn công ty có thể xem dữ liệu ngoài nhiệm vụ. | Object/tenant/field/purpose authorization. |
| Dùng quyền mặc định của folder cha mà không xem effective ACL. | File nhạy cảm có thể kế thừa quyền rộng. | Kiểm tra inheritance, move và membership. |
| Link dài, ngẫu nhiên nên coi như không thể lộ. | Link có thể bị chuyển tiếp và lưu ở nhiều nơi. | Audience, expiry, xác thực, revoke, audit khi phù hợp. |
| Missing label = Public. | Tài liệu chưa review bị mở quyền. | Bảo vệ tạm, hold và phân loại. |
| User nhập reason là có thể vượt mọi block. | Không có phê duyệt và phạm vi được kiểm chứng. | Ngoại lệ có thẩm quyền, hạn và hard-deny rõ. |
| Policy timeout thì allow. | Dữ liệu rời hệ thống khi khả năng kiểm soát kém nhất. | Fail-closed phù hợp cho hành động rủi ro. |
| Chỉ check quyền lúc tạo async job. | Quyền/nội dung có thể đổi trước khi gửi. | Snapshot/revalidation/TOCTOU control. |
| Grant chung cho mọi đối tác cùng domain. | Không giới hạn người nhận, purpose và field/row. | Contract hẹp theo recipient và assignment. |
| Gửi full entity rồi bảo đối tác tự lọc. | Dữ liệu thừa đã tới bên ngoài. | Projection/DTO ở nguồn và PEP. |
| Event full record gửi topic chung. | Consumer/DLQ có thể giữ dữ liệu ngoài mục đích. | Event schema theo purpose, ACL, retention. |
| Dashboard ẩn tên nên coi công khai. | Nhóm nhỏ có thể suy ra cá nhân. | Đánh giá aggregate impact và độ chi tiết. |
| Thu hồi link được hiểu đã xóa mọi bản copy. | Dữ liệu tải về vẫn tồn tại. | Downstream policy, retention và xử lý sự cố. |
| Restore backup khôi phục luôn quyền cũ. | Quyền đã thu hồi có thể được mở lại. | Đối soát nhãn/ACL/quyền trước phục vụ. |
| Audit lưu nguyên payload để chứng minh chặn. | Tạo kho dữ liệu nhạy cảm mới. | Log metadata, decision và enforcement outcome tối thiểu. |
| Quá cứng mà không có workflow hợp lệ. | Người dùng tìm kênh chia sẻ ngoài kiểm soát. | UX an toàn, phê duyệt hẹp và SLA. |

## 29. Checklist thiết kế default deny sharing

1. **Có định nghĩa “share” đầy đủ chưa?** API, link, email, export, event, file, search, preview, endpoint và bản sao?
2. **Tài sản mới có trạng thái an toàn không?** Không public/external by default, kể cả inherited permissions?
3. **Có tách quyền đọc, sửa, export và cấp quyền không?** View không tự cho share hoặc download?
4. **Actor/recipient được xác minh không?** Không tin mục đích, đối tác hoặc approval do client khai?
5. **Đã có asset/version và nhãn hiệu lực chưa?** File thiếu nhãn/stale có bị hold thay vì coi Public?
6. **Policy có xét purpose và điều kiện xử lý không?** Không suy quyền chia sẻ từ NDA hoặc checkbox chung?
7. **Field/row/granularity đã tối thiểu chưa?** Không gửi toàn bộ hồ sơ nếu chỉ cần trạng thái hoặc vài đơn?
8. **Đã kiểm tra external link và guest access chưa?** Có audience, expiry, revoke, nhóm kế thừa và link cũ?
9. **Backend và PEP thực thi thật chưa?** UI không phải điểm chặn duy nhất?
10. **Có xử lý trạng thái lỗi an toàn không?** Registry timeout, scan thiếu, policy mismatch không fail-open?
11. **TOCTOU và async/retry đã được test chưa?** Quyền/recipient thay đổi giữa lúc duyệt và gửi?
12. **Có xem chuyển folder/template không?** Object không tự nhận ACL quá rộng khi clone/move?
13. **Log, cache, search, preview có cùng giới hạn không?** Không tiết lộ snippet, key, raw body?
14. **Event/CSV/XLSX/PDF có được kiểm chứng không?** Không chỉ ẩn field/layer, mà loại thực sự khỏi output?
15. **Có ngoại lệ hẹp, có hạn và được phê duyệt không?** Không vượt cấm bắt buộc?
16. **Có audit tối thiểu và outcome không?** Phân biệt policy deny với PEP block thành công?
17. **Có retention, xóa và quyền downstream không?** Bản xuất, backup, test và phục hồi có owner và lịch?
18. **Có kiểm thử authorized workflow không?** Không chặn nhầm nghiệp vụ được phép do policy thiếu cụ thể?
19. **Có đo effective permissions và grant cũ không?** Không chỉ đọc boolean public của file?
20. **Có quy trình review khi đổi nhãn, người nhận hoặc mục đích không?** Không để quyền cũ mở rộng âm thầm?

**Default deny sharing là cách đưa bảo vệ quyền riêng tư vào điểm khởi đầu của thiết kế: không phát sinh quyền chia sẻ ngoài phạm vi khi chưa đủ điều kiện, và chỉ mở đúng quyền cần cho một purpose, recipient, tài sản và phiên bản được phép.** Giá trị của nguyên tắc không nằm ở nút “Private” mà ở **quyền hiệu lực, chặn thật tại mọi đường chuyển, tối thiểu hóa field/row, ngoại lệ có hạn, review khi thay đổi và xử lý dữ liệu đã tới bản sao/đối tác**. Khi kết hợp classification, DLP, masking, retention/xóa và audit có kiểm soát, tổ chức vừa hỗ trợ cộng tác hợp lệ vừa giảm nguy cơ dữ liệu bị chia sẻ quá rộng theo mặc định.
