# Need-to-know khi sử dụng dữ liệu

**Chương:** Sử dụng dữ liệu nội bộ  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập đến thông báo minh bạch và quyền của chủ thể dữ liệu; thực hành Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

Một nhân viên Support của LearnHub được phép mở hồ sơ để giúp học viên khôi phục quyền truy cập bài học. Khi xử lý ticket, nhân viên thấy một nút “Download full learner profile” chứa lịch sử mua khóa B2C, điểm kiểm tra, tin nhắn hỗ trợ, IP đăng nhập, nhãn “nguy cơ bỏ học” do AI tạo và dữ liệu của những chương trình doanh nghiệp khác. Nút tải xuống hoạt động; hệ thống có thể ghi log người tải. **Nhưng người hỗ trợ có thực sự cần xem tất cả những dữ liệu ấy để giải quyết ticket không?**

Nguyên tắc **need-to-know** trả lời: **không phải ai có tài khoản nội bộ, vai trò kỹ thuật hoặc quyền đọc một hệ thống đều có nhu cầu chính đáng để biết mọi thông tin bên trong**. Truy cập nên được giới hạn theo **nhiệm vụ cụ thể, mục đích đã được xác định, dữ liệu tối thiểu cần thiết, người có thẩm quyền, thời điểm và bối cảnh**. Khi nhiệm vụ kết thúc, thay đổi hoặc không còn lý do phù hợp, quyền cần được xem lại hoặc thu hồi theo quy trình.

Need-to-know không chỉ bảo vệ bí mật doanh nghiệp. Với dữ liệu cá nhân, nó giúp hạn chế người nhận nội bộ, giảm sử dụng ngoài mục đích, ngăn chia sẻ nhầm, giảm hậu quả khi tài khoản bị chiếm quyền và tạo điều kiện thực thi Privacy by Design. **Quyền truy cập được hệ thống cấp không đồng nghĩa một hoạt động xử lý tự động có căn cứ hợp pháp**.

> **Lưu ý về pháp luật:** Need-to-know là nguyên tắc quản trị và kiểm soát truy cập. Các nghĩa vụ cụ thể về căn cứ xử lý, dữ liệu nhạy cảm, nhân viên, trẻ em, quyền của chủ thể, lưu giữ, chuyển dữ liệu và PIA/DPIA phụ thuộc pháp luật, vai trò của tổ chức và hoạt động thực tế. Không dùng “phục vụ công việc” hoặc “đã đăng nhập nội bộ” làm căn cứ pháp lý phổ quát. Ví dụ LearnHub, cấp quyền, thời hạn và luồng xử lý trong bài là giả định để học và cần đánh giá trước khi áp dụng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **need-to-know** và phân biệt với **least privilege, role-based access, confidentiality, purpose limitation, data minimization, consent và Zero Trust**.
2. Xác định truy cập cần thiết theo **ai, để làm gì, xem dữ liệu nào, trong bối cảnh nào, bao lâu và làm gì tiếp theo**.
3. Chuyển mục đích nghiệp vụ thành **quy tắc truy cập cấp bản ghi, cấp trường, cấp tenant, cấp chương trình và cấp chức năng**.
4. Thiết kế quyền tạm thời, **just-in-time access**, quyền khẩn cấp có giám sát và quy trình cấp/sửa/thu hồi quyền theo vòng đời công việc.
5. Phát hiện rủi ro nội bộ qua **Support, dashboard, báo cáo CSV, data warehouse, log, dữ liệu suy luận AI, môi trường thử nghiệm và tích hợp đối tác**.
6. Đưa nguyên tắc vào **data contract, policy-as-code, audit và kiểm thử**, đồng thời tránh tạo kho giám sát nhân viên quá mức.
7. Phân biệt **quyền kỹ thuật, quyền xử lý theo mục đích và thẩm quyền pháp lý**, kể cả khi xử lý yêu cầu của chủ thể dữ liệu.
8. Đánh giá tình huống LearnHub B2B/B2C, đề xuất cải thiện, kiểm thử hiệu lực và xác định người chịu trách nhiệm.

## 2. Need-to-know là gì?

**Need-to-know** có thể hiểu là: một người hoặc thành phần hệ thống chỉ được **tiếp cận thông tin thực sự cần cho nhiệm vụ được phép và đang có hiệu lực**, trong phạm vi tương xứng với nhiệm vụ đó.

Không nên diễn giải thành “người có chức danh cao sẽ biết nhiều hơn” hoặc “cấp một lần dùng mãi”. Một nhân viên thuộc đội Security có thể cần xem dấu hiệu truy cập bất thường, nhưng chưa chắc cần nội dung bài làm; một kỹ sư trực sự cố có thể cần mã request và stack trace, nhưng không cần toàn bộ nội dung chat hỗ trợ.

**Câu hỏi quyết định:** “Nếu không có trường/bản ghi này, nhiệm vụ đã được cho phép có thể hoàn thành an toàn và chính xác không? Nếu cần, cần ở mức chi tiết và thời hạn nào?”.

| Tình huống | Need-to-know có thể cho phép | Không tự cho phép |
|---|---|---|
| Support hỗ trợ người học vào khóa. | Trạng thái tài khoản, quyền ghi danh, khóa liên quan và mã lỗi có giới hạn. | Toàn bộ điểm kiểm tra, lịch sử mua khóa khác, thông tin sức khỏe trong ticket cũ. |
| Data Analyst đo tỷ lệ hoàn thành. | Số liệu tổng hợp theo chương trình/kỳ và trường có lý do phân tích. | Danh sách email kèm tất cả hành vi cá nhân khi không cần. |
| Quản trị viên doanh nghiệp A xem đào tạo. | Trạng thái khóa được phân công thuộc phạm vi A theo quyền. | Khóa tự mua B2C, dữ liệu công ty B hoặc ticket riêng tư. |
| Security điều tra đăng nhập bất thường. | Log cần cho điều tra, mã tương quan và dữ liệu theo phạm vi sự cố. | Dùng log ấy để chấm năng suất nhân viên. |
| Billing xử lý hoàn tiền. | Giao dịch, trạng thái thanh toán và thông tin liên quan cần thiết. | Điểm học, ghi chú hỗ trợ ngoài phạm vi hoặc điểm AI. |
| Đội AI cải thiện gợi ý học. | Dữ liệu đã đánh giá cần cho mô hình, giảm định danh khi phù hợp. | Dùng bất kỳ dữ liệu có sẵn nào để huấn luyện ngoài mục đích. |

**Need-to-know không khẳng định một người “không bao giờ cần” dữ liệu.** Quyền có thể thay đổi theo vụ việc; điều quan trọng là **xác minh lý do và ranh giới** thay vì cấp quyền toàn cục không kiểm soát.

## 3. Need-to-know khác gì với least privilege?

Hai khái niệm thường đi cùng nhau nhưng trả lời **hai câu hỏi khác nhau**.

- **Need-to-know:** có nhu cầu được biết **thông tin nào** để thực hiện **nhiệm vụ/mục đích nào**?
- **Least privilege:** tài khoản hoặc dịch vụ cần **những quyền thực thi tối thiểu** nào để hoàn thành nhiệm vụ ấy?

**Ví dụ:** Support cần xem trạng thái ghi danh để giải quyết ticket. Theo need-to-know, họ không cần hồ sơ sức khỏe hoặc lịch sử tất cả khóa. Theo least privilege, họ có thể chỉ cần quyền `READ_ENROLLMENT_STATUS`, không cần `UPDATE_GRADES`, `EXPORT_ALL_LEARNERS` hay quyền quản trị database.

| Khái niệm | Trọng tâm | Ví dụ đúng hướng | Điểm thường bị nhầm |
|---|---|---|---|
| **Need-to-know** | Giới hạn thông tin theo nhiệm vụ và mục đích. | Support xem đúng trạng thái của đúng học viên trong ticket. | “Đã là Support thì được xem mọi tài khoản.” |
| **Least privilege** | Giới hạn hành động/quyền thao tác. | Có quyền đọc trạng thái nhưng không sửa điểm hoặc tải hàng loạt. | “Chỉ read-only thì an toàn dù đọc được toàn bộ dữ liệu.” |
| **Data minimization** | Giới hạn dữ liệu được thu/dùng ở mức cần thiết cho mục đích. | Không thu GPS để lưu bài gần nhất. | “Thu nhiều nhưng khóa quyền là đã minimization.” |
| **Purpose limitation** | Ràng buộc cách dùng dữ liệu với mục đích phù hợp đã xác định. | Log an toàn không tự dùng chấm năng suất. | “Người có quyền xem thì dùng cho bất kỳ mục đích.” |
| **Confidentiality** | Ngăn tiết lộ cho người không được phép. | Mã hóa, bảo vệ đường truyền và quyền đọc. | “Dữ liệu mã hóa thì không còn vấn đề privacy.” |
| **RBAC/ABAC** | Cơ chế kỹ thuật thực thi quyền theo vai trò/thuộc tính. | Kiểm tra role, tenant, chương trình và điều kiện. | “Một role đủ định nghĩa nhu cầu được biết.” |
| **Zero Trust** | Không mặc nhiên tin truy cập theo vị trí mạng; liên tục xác minh theo chính sách. | Kiểm tra danh tính, thiết bị/bối cảnh và quyền cho từng yêu cầu phù hợp. | “Ở trong VPN là được xem mọi dữ liệu.” |
| **Consent** | Một cơ chế pháp lý cho một số hoạt động khi phù hợp và đáp ứng điều kiện. | Hoạt động tiếp thị tùy chọn có lựa chọn rõ nếu dựa trên đồng ý. | “Người dùng đồng ý với dịch vụ nên mọi nhân viên đều được xem.” |

Một quyền có thể **ít hành động** nhưng **quá rộng dữ liệu**: `SELECT` toàn bộ bảng chứa một triệu người vẫn có thể trái need-to-know của người cần giải quyết một ticket.

## 4. Need-to-know và căn cứ xử lý là hai cổng khác nhau

Để thực hiện một truy cập nội bộ đối với dữ liệu cá nhân, tổ chức cần xem **điều kiện được xử lý theo pháp luật/mục đích** và **phạm vi truy cập của người/dịch vụ thực hiện**.

~~~mermaid
flowchart TD
    A["Yêu cầu dùng dữ liệu"] --> B{"Mục đích và điều kiện xử lý phù hợp?"}
    B -->|"Chưa xác minh hoặc không đáp ứng"| C["Không tự cho phép; chuyển review/đổi thiết kế"]
    B -->|"Đã được đánh giá"| D{"Nhiệm vụ có need-to-know cụ thể?"}
    D -->|"Không"| E["Từ chối hoặc dùng dữ liệu ít hơn"]
    D -->|"Có"| F{"Danh tính, quyền, tenant, bản ghi, trường và thời hạn hợp lệ?"}
    F -->|"Không"| G["Từ chối hoặc yêu cầu cấp quyền phù hợp"]
    F -->|"Có"| H["Cho phép thao tác tối thiểu, áp các nghĩa vụ bảo vệ"]
    H --> I["Ghi bằng chứng giới hạn, giám sát và thu hồi khi cần"]
~~~

**Một người có nhu cầu nghiệp vụ hợp lý vẫn có thể chưa đủ điều kiện pháp lý** để dùng dữ liệu cho mục đích mới. Và một mục đích xử lý được đánh giá hợp lệ vẫn không có nghĩa mọi người trong tổ chức được quyền xem toàn bộ dữ liệu liên quan.

### Ví dụ về việc dùng lại dữ liệu

Log đăng nhập được tạo cho mục đích bảo vệ tài khoản. Bộ phận HR đề nghị lấy log để xếp hạng thời gian làm việc. Một nhân viên HR có nhiệm vụ quản lý nhân sự **không tự tạo căn cứ để tái sử dụng log**. Phải xem mục đích mới, điều kiện luật, quan hệ lao động, tính cần thiết, độ chính xác, tác hại và lựa chọn ít xâm phạm hơn.

## 5. Công thức kiểm tra một quyền truy cập

Hãy mô tả yêu cầu bằng sáu chiều:

**Actor → Action → Resource/Data → Purpose/Task → Context/Scope → Time/Obligations**.

| Chiều | Câu hỏi | Ví dụ |
|---|---|---|
| **Actor** | Ai hoặc dịch vụ nào yêu cầu? | Nhân viên Support được xác thực. |
| **Action** | Xem, sửa, xuất, tải xuống, chia sẻ hay xóa? | Xem trạng thái ghi danh; không xuất toàn bộ hồ sơ. |
| **Resource/Data** | Bản ghi/trường/dữ liệu dẫn xuất nào? | `enrollment_status` của một học viên. |
| **Purpose/Task** | Vì nhiệm vụ đã được cho phép nào? | Ticket hỗ trợ `SUP-204`. |
| **Context/Scope** | Tenant, chương trình, quan hệ, địa điểm truy cập và mức nhạy cảm nào? | Chỉ khóa trong ticket, không xem doanh nghiệp khác. |
| **Time/Obligations** | Quyền hiệu lực khi nào; điều kiện bảo vệ và thu hồi? | Trong thời gian xử lý vụ việc; log hành động tối thiểu, không export. |

**Không dùng một trường `purpose="support"` do client tự nhập như bằng chứng đủ**. Nhu cầu phải liên kết với ticket/quan hệ/quy trình đã kiểm chứng; hệ thống cần phân biệt giữa **claim** và **facts được xác minh**.

### Câu hỏi phản chứng

- Nếu bỏ trường này, tác vụ có thực sự thất bại?
- Có thể trả **boolean/trạng thái** thay vì dữ liệu gốc không?
- Có thể dùng **kết quả tổng hợp hoặc mã tham chiếu** thay vì danh tính trực tiếp không?
- Có cần mọi bản ghi hay chỉ những bản ghi thuộc một ticket, chương trình hoặc khoảng thời gian?
- Có cần xuất dữ liệu ra file hay chỉ xem trong giao diện có kiểm soát?
- Khi nhiệm vụ kết thúc, dữ liệu đã xem/tải xuống sẽ được xử lý thế nào?

## 6. Mô hình ba lớp: được phép xử lý, có nhu cầu, có quyền

Một tổ chức có thể thiết kế kiểm tra gồm:

1. **Processing eligibility:** mục đích và điều kiện xử lý đã được xác định, giới hạn sử dụng và người nhận hợp lệ theo đánh giá.
2. **Business need:** người hoặc dịch vụ thực hiện nhiệm vụ nào, tại sao cần loại dữ liệu này.
3. **Technical authorization:** hệ thống có thể kiểm tra ai được thao tác trên trường/bản ghi/tenant nào tại thời điểm đó.

**Chỉ khi các lớp thích hợp đều được đáp ứng** mới thực hiện. Hệ thống còn phải bảo đảm an toàn, minh bạch, quyền cá nhân và thời hạn lưu tương ứng.

| Lớp | Owner/thẩm quyền điển hình | Bằng chứng |
|---|---|---|
| Mục đích, căn cứ, điều kiện áp dụng. | Privacy/Legal và người chịu trách nhiệm hoạt động theo quản trị tổ chức. | Hồ sơ xử lý, review, thông báo và điều kiện liên quan. |
| Nhu cầu nghiệp vụ và giới hạn thông tin. | Business/Data Owner, Product hoặc người quản lý nhiệm vụ được giao. | Ticket, use case, danh mục trường và phạm vi. |
| Quyền kỹ thuật, thực thi theo context. | IAM/Engineering/Security, chủ hệ thống. | Chính sách RBAC/ABAC, kiểm thử, log phê duyệt và truy cập. |
| Rà soát/thu hồi/giám sát. | Chủ dữ liệu, IT/Security/Ops theo phân công. | Access review, recertification, anomaly investigation. |

Các nhóm có thể chồng lấn trong doanh nghiệp nhỏ; **vai trò pháp lý và chuyên môn không tự biến mất vì một người kiêm nhiều chức năng**.

## 7. Dữ liệu khác nhau cần phạm vi biết khác nhau

Một nhóm chức danh có thể cần **một phần** hồ sơ chứ không cần toàn bộ.

| Tập dữ liệu LearnHub | Nhiệm vụ có thể cần | Rủi ro nếu truy cập rộng |
|---|---|---|
| Hồ sơ đăng nhập/cấu hình. | Support tài khoản, Security khi điều tra. | Lộ thông tin liên hệ, dấu hiệu hành vi và cấu hình riêng tư. |
| Tiến độ và trạng thái khóa. | Người học, đội học tập theo nhiệm vụ, báo cáo B2B có giới hạn. | Đánh giá năng lực ngoài bối cảnh hoặc chuyển nhầm doanh nghiệp. |
| Điểm chi tiết từng câu. | Chức năng đánh giá được xác định và người được phép. | Bêu xấu, suy luận năng lực sai hoặc chia sẻ vượt nhu cầu. |
| Ticket hỗ trợ. | Support xử lý vụ việc tương ứng. | Lộ thông tin nhạy cảm, người thứ ba, mật khẩu/tài liệu đính kèm. |
| Chứng từ giao dịch. | Billing/Finance theo nghiệp vụ và nghĩa vụ. | Gian lận, lộ thông tin tài chính hoặc hồ sơ mua hàng. |
| Log đăng nhập. | Security vận hành/điều tra theo phạm vi. | Giám sát hành vi ngoài mục đích, tái liên kết định danh. |
| Dữ liệu phân tích. | Analyst theo mục đích, dùng mức định danh phù hợp. | Tạo hồ sơ hành vi dài hạn, tái nhận diện hoặc dùng tiếp ngoài scope. |
| Điểm AI nguy cơ bỏ khóa. | Có thể phục vụ hỗ trợ học theo hoạt động được đánh giá. | Gán nhãn, phân biệt đối xử, mất cơ hội nếu chuyển thành đánh giá HR. |
| Tệp xác minh danh tính. | Nhóm chuyên trách cho thao tác thật sự cần xác minh. | Mạo danh, thiệt hại kéo dài khi bị lộ. |

**Một nhãn CONFIDENTIAL chưa đủ mô tả need-to-know**. Cần thêm mục đích, người nhận, đối tượng, thời hạn và giới hạn thao tác. Ngược lại, một dữ liệu được công khai trong ngữ cảnh nào đó không tự được phép tái sử dụng cho mọi mục đích.

## 8. Vai trò, thuộc tính và quan hệ: RBAC, ABAC, ReBAC

**RBAC (Role-Based Access Control):** quy định quyền theo vai trò, ví dụ Support Agent được xem trạng thái ticket. Đơn giản, nhưng dễ trở nên quá rộng nếu chỉ có role `EMPLOYEE` hoặc `ANALYST`.

**ABAC (Attribute-Based Access Control):** quyết định dựa trên thuộc tính người yêu cầu, đối tượng, mục đích và ngữ cảnh, chẳng hạn tenant, khóa, vai trò đang hoạt động, mức nhạy cảm và trạng thái vụ việc.

**ReBAC (Relationship-Based Access Control):** xét quan hệ giữa người yêu cầu và tài nguyên, ví dụ nhân viên Support **được phân công xử lý ticket** hoặc quản trị viên **được ủy quyền quản lý chương trình**.

| Cách | Ví dụ | Giới hạn |
|---|---|---|
| RBAC | `support_agent` có quyền `read_ticket_summary`. | Role không nói ticket thuộc ai hoặc đã đóng chưa. |
| ABAC | Chỉ đọc dữ liệu mức cho phép khi `assigned_tenant` trùng `record.tenant`. | Phải bảo đảm thuộc tính tin cậy, cập nhật, có audit. |
| ReBAC | Người xử lý được gán ticket `SUP-204` mới xem chi tiết liên quan. | Quan hệ gán ticket có thể cũ hoặc bị lạm dụng để tự nhận vụ việc. |
| Phối hợp | Role Support + ticket được phân công + record thuộc scope + thời hạn còn hiệu lực. | Cần test cả policy engine và dữ liệu nguồn, không chỉ rule viết đúng. |

**Cơ chế tốt nhất phụ thuộc bối cảnh.** Không phải mọi API đều cần hệ thống ABAC phức tạp; điều quan trọng là kiểm soát đúng nhu cầu và có thể kiểm chứng. Với dữ liệu cá nhân nhiều tenant, chỉ RBAC toàn cục thường không đủ.

## 9. Row-level, field-level, action-level và purpose-level

Một người có thể được xem một bản ghi nhưng không phải mọi cột của nó; được xem trong UI nhưng không được export; được dùng cho mục đích hỗ trợ nhưng không được dùng để huấn luyện AI.

### Bốn chiều kiểm soát

1. **Row-level:** bản ghi nào thuộc đúng người/tenant/chương trình/ticket?
2. **Field-level:** các trường có cần cho nhiệm vụ không? Ví dụ chỉ xem `account_status`, không xem `identity_document`.
3. **Action-level:** chỉ xem, hay được sửa, xuất, chia sẻ, in, tải xuống, xóa?
4. **Purpose-level:** hoạt động cụ thể có được phép dùng cho mục đích này không, và có thể thực thi bằng chính sách cùng quy trình hay không?

### Ví dụ

API `GET /admin/learners/123` trả cả hồ sơ chỉ vì người gọi có role `B2B_ADMIN` là thiết kế nguy hiểm. Một quyền theo role cần bổ sung:

- Tenant quản trị viên thực sự có quyền.
- Chương trình đang được quản lý.
- Học viên được phân công vào chương trình đó.
- Tập trường báo cáo đã được đánh giá theo mục đích.
- Hành động export có điều kiện riêng.
- Dữ liệu B2C và ticket hỗ trợ bị loại khỏi kết quả.

**Không chỉ ẩn cột trên frontend**: payload API vẫn có thể chứa dữ liệu nhạy cảm, bị ghi vào cache, extension hoặc công cụ debug.

## 10. Need-to-know theo thời gian: không cấp quyền mãi mãi

Một quyền có lý do trong hôm nay có thể không còn cần ngày mai.

| Sự kiện | Hành động về quyền | Lý do |
|---|---|---|
| Nhân viên gia nhập bộ phận mới. | Cấp vai trò tối thiểu và phạm vi theo nhiệm vụ, không sao chép mọi quyền từ đồng nghiệp. | Tránh quyền mặc định quá rộng. |
| Bắt đầu ca hỗ trợ hoặc vụ việc. | Cấp quyền liên quan ticket/ca trong thời hạn đã xác định. | Giảm người có thể xem dữ liệu ngoài thời điểm cần. |
| Ticket đóng. | Thu hồi hoặc hết hạn quyền đặc biệt, giữ bằng chứng cần thiết theo chính sách. | Không duy trì quyền truy cập hồ sơ của người học vô hạn. |
| Nhân viên đổi nhóm/dự án. | Rà soát và thu hồi quyền cũ trước hoặc cùng lúc với quyền mới. | Ngăn tích lũy quyền. |
| Kết thúc hợp đồng lao động/đối tác. | Vô hiệu hóa quyền truy cập, token và phiên còn hiệu lực theo quy trình. | Tránh tài khoản tồn dư. |
| Điều tra sự cố kết thúc. | Thu hồi quyền nâng cao, xử lý bản export tạm và hậu kiểm. | Không biến quyền khẩn cấp thành quyền thường trực. |
| Tenant thay quản trị viên. | Rà soát delegated admin và quyền báo cáo. | Ngăn người không còn ủy quyền xem dữ liệu. |

**Cấp quyền theo thời gian không có nghĩa xóa ngay mọi bằng chứng**. Cần phân biệt quyền xem dữ liệu và thời hạn giữ hồ sơ audit/điều tra theo mục đích hợp lệ.

## 11. Quy trình cấp quyền và quản lý vòng đời nhân sự

Một quy trình điển hình thường được gọi là **Joiner–Mover–Leaver (JML)**:

~~~mermaid
flowchart LR
    A["Joiner: xác định vai trò và nhiệm vụ"] --> B["Yêu cầu phạm vi dữ liệu tối thiểu"]
    B --> C["Owner phê duyệt theo thẩm quyền"]
    C --> D["IAM cấp quyền với scope và thời hạn"]
    D --> E["Sử dụng, audit và phát hiện bất thường"]
    E --> F["Mover: đổi vai trò/ticket/tenant"]
    F --> G["Rà soát và thu hồi quyền cũ"]
    G --> B
    E --> H["Leaver hoặc nhu cầu kết thúc"]
    H --> I["Thu hồi role, token, phiên, quyền export"]
    I --> J["Kiểm tra quyền còn sót và bằng chứng"]
~~~

### Điểm cần kiểm soát

- **Định danh duy nhất và xác thực phù hợp**; tránh dùng tài khoản chung không truy trách nhiệm.
- **Quyền mặc định tối thiểu**, riêng cho production và môi trường nhạy cảm.
- **Phê duyệt của Data/Business Owner** khi nhóm quyền thực sự ảnh hưởng dữ liệu cá nhân.
- **Tách người yêu cầu và người phê duyệt** cho truy cập nhạy cảm khi phù hợp.
- **Thời hạn/cơ chế thu hồi**, đặc biệt với quyền tạm, break-glass và đối tác.
- **Rà soát quyền định kỳ và khi có sự kiện**, không chỉ chờ một cuộc audit hằng năm.
- **Kiểm tra quyền thông qua group nesting và service accounts**, tránh bỏ sót đường đi gián tiếp.
- **Không tự sao chép quyền của người có chức danh giống nhau** khi nhiệm vụ/tenant khác.

## 12. Just-in-time access: đúng lúc, đúng phạm vi

**Just-in-time (JIT) access** hạn chế quyền đặc biệt ở trạng thái thường trực. Người cần hỗ trợ một sự cố có thể **xin cấp quyền tạm** với lý do, phạm vi và thời gian, sau đó quyền tự hết hiệu lực.

### Luồng JIT minh họa

1. Nhân viên cần hỗ trợ một vụ việc có **ticket ID, mục đích và dữ liệu liên quan**.
2. Hệ thống/Owner kiểm tra vai trò, quan hệ nhiệm vụ và điều kiện bảo vệ.
3. Nếu được phép, chỉ cấp **tập quyền tương xứng**: ví dụ đọc `enrollment_status` của một tài khoản trong 30 phút theo chính sách nội bộ được phê duyệt.
4. Tác vụ được thực hiện qua giao diện/công cụ có audit; hạn chế export khi không cần.
5. Quyền hết hạn hoặc thu hồi sớm khi ticket đóng.
6. Hậu kiểm quyền nâng cao và xử lý bản sao tạm nếu có.

**Thời lượng 30 phút chỉ là ví dụ**, không phải thời hạn bắt buộc. Quy trình cần cân nhắc mức khẩn cấp, khả năng hỗ trợ và rủi ro khi quyền tồn tại quá lâu.

### Không nhầm JIT với mục đích hợp pháp

Một kỹ sư được cấp JIT vào bảng dữ liệu **không có nghĩa được dùng bảng ấy để thử thuật toán marketing**. JIT chỉ giới hạn thời điểm/quyền; mục đích xử lý vẫn phải phù hợp.

## 13. Break-glass: quyền khẩn cấp nhưng không vô điều kiện

Một số sự cố có thể yêu cầu truy cập rộng hơn thông thường để khôi phục dịch vụ hoặc bảo vệ an toàn. **Break-glass** là cơ chế đặc biệt cho trường hợp khẩn cấp đã xác định, với ràng buộc giám sát phù hợp.

| Thành phần | Câu hỏi thiết kế |
|---|---|
| **Điều kiện kích hoạt** | Sự cố nào đủ mức khẩn cấp; ai được yêu cầu? |
| **Phạm vi** | Có thể cấp theo hệ thống/bản ghi/thời gian thay vì toàn bộ dữ liệu không? |
| **Xác thực** | Có cơ chế tăng độ tin cậy danh tính và chống lạm dụng không? |
| **Lý do** | Có ticket/incident reference và giải thích tối thiểu có thể kiểm chứng không? |
| **Thông báo** | Đầu mối Security/Owner có được cảnh báo phù hợp không? |
| **Audit** | Có ghi thao tác cần thiết mà không nhân bản dữ liệu bí mật không? |
| **Hết hạn** | Quyền có tự thu hồi, bao gồm session/token/credential phụ không? |
| **Hậu kiểm** | Có review lý do, thao tác, bản export và hành động khắc phục không? |

**Break-glass không hợp pháp hóa hành vi trái luật** và không phải lối đi tắt cho yêu cầu báo cáo hoặc tò mò cá nhân. Các điều kiện khẩn cấp, nghĩa vụ bảo vệ và thẩm quyền phải được thiết kế theo luật/quy trình thực tế.

## 14. Support: biết đủ để giải quyết ticket, không mở cả hồ sơ

Support thường là điểm tiếp xúc với dữ liệu cá nhân vì người dùng cung cấp câu chuyện và tài liệu để được hỗ trợ. **Need-to-know nên dựa trên ticket và thao tác**, không tự động dựa trên quyền “Support Agent”.

### Thiết kế một màn hình hỗ trợ có scope

| Loại ticket | Trường có thể cần | Không mặc định cho xem |
|---|---|---|
| Không truy cập được khóa. | Trạng thái ghi danh, khóa liên quan, mã lỗi và trạng thái tài khoản. | Điểm chi tiết, lịch sử mua hàng không liên quan, ticket cũ. |
| Yêu cầu sửa tiến độ. | Sự kiện tiến độ, nguồn, timestamp và trạng thái đồng bộ liên quan. | Toàn bộ log đăng nhập hoặc ghi chú sức khỏe. |
| Vấn đề thanh toán. | Trạng thái giao dịch và tham chiếu thanh toán cần thiết. | Mật khẩu, toàn bộ lịch học hoặc điểm AI. |
| Yêu cầu thông tin quyền riêng tư. | Mô tả quy trình, trạng thái yêu cầu và nguồn liên quan theo nhiệm vụ. | Giấy tờ xác minh khi chưa cần hoặc dữ liệu của người khác. |
| Sự cố mất an toàn. | Bằng chứng cần thiết theo sự kiện và tuyến Security. | Đặc quyền tùy ý đọc tất cả tài khoản “để kiểm tra thêm”. |

### Cơ chế hỗ trợ nên có

- **Ticket-based access** hoặc scope tương đương khi có thể.
- **Progressive disclosure:** mặc định hiện tóm tắt; trường nhạy cảm chỉ mở khi có lý do được kiểm chứng.
- **Masking có kiểm soát:** hiển thị một phần dữ liệu để nhận diện đúng người khi đủ, không ẩn thông tin cần thiết cho trách nhiệm.
- **Không thu giấy tờ tùy thân mặc định** cho mọi hỏi đáp; xác minh tương xứng trước thao tác nhạy cảm.
- **Giới hạn đính kèm và tài liệu tự do**, vì có thể chứa thông tin không dự kiến.
- **Không copy dữ liệu thật vào nhóm chat** để nhờ đồng nghiệp hỗ trợ khi chưa có kênh/điều kiện phù hợp.
- **Thời hạn và quyền** đối với file đính kèm, screenshot và kết quả export tạm.

## 15. B2B/B2C: ranh giới tenant và chương trình

LearnHub có thể cho một người học vừa mua khóa cá nhân vừa tham gia chương trình do doanh nghiệp phân công. Một địa chỉ email trùng nhau **không có nghĩa dữ liệu các hoạt động được phép trộn**.

### Ba ngữ cảnh khác nhau

1. **B2C cá nhân:** mua và học khóa bằng quan hệ dịch vụ riêng.
2. **B2B chương trình A:** doanh nghiệp A phân công học viên vào khóa thuộc chương trình, có phạm vi báo cáo cụ thể.
3. **Hỗ trợ/ticket:** người học yêu cầu giúp đỡ, có thể chứa thông tin riêng tư không liên quan báo cáo.

**Quy tắc mẫu:** quản trị viên B2B có thể xem **trạng thái hoàn thành các khóa thuộc chương trình họ quản lý theo quyền hợp lệ**, không tự được xem lịch sử khóa cá nhân, ticket hỗ trợ, log an toàn hay điểm suy luận AI.

### Negative tests phải có

- Quản trị viên A thay `tenant_id` trong URL/API thành B.
- Một học viên có `course_ref` thuộc cả B2C và B2B; dashboard/export có làm lẫn không?
- Giao diện ẩn cột nhưng API trả `support_note` hoặc `risk_score`.
- Cùng email nhưng hai doanh nghiệp có lịch sử quan hệ khác nhau; quyền có bị mở theo email domain?
- Quản trị viên cũ đã bị thu hồi quyền; cache và token có hết hiệu lực tương ứng không?
- Quyền báo cáo cho một chương trình có mở thành quyền tải toàn bộ tài khoản không?

**Không tin tenant do client tự khai**. Backend phải kiểm tra quan hệ người yêu cầu–tenant–chương trình–bản ghi theo nguồn thẩm quyền.

## 16. Data warehouse và analytics: need-to-know không dừng ở ứng dụng

Phân tích dữ liệu thường dùng kho tổng hợp nhiều nguồn. Nếu cấp quyền `SELECT ALL` cho mọi analyst, các giới hạn ở màn hình người dùng có thể trở nên vô nghĩa.

### Những biện pháp khả thi

| Mục tiêu | Cách tiếp cận ít xâm phạm hơn | Cần kiểm chứng |
|---|---|---|
| Đo tỷ lệ hoàn thành theo khóa. | Dùng số liệu tổng hợp theo chương trình/kỳ; giảm định danh khi đủ. | Nguy cơ suy ra cá nhân từ nhóm quá nhỏ/bộ lọc kết hợp. |
| Phân tích lỗi nộp bài. | Event mã lỗi và phiên bản app, mã tương quan giới hạn. | Không thu nội dung bài làm, token hoặc tin nhắn hỗ trợ. |
| Phát hiện khách hàng cần hỗ trợ. | Chỉ dùng dữ liệu/phạm vi cần và đã đánh giá, giới hạn người nhận. | Không chuyển sang chấm năng suất nhân viên. |
| Tạo tập thử nghiệm. | Dữ liệu giả/tổng hợp khi phù hợp. | Không sao chép dữ liệu production mà thiếu quyền và điều kiện. |
| Kiểm tra chất lượng dữ liệu. | Chạy kiểm tra trên metadata/tổng hợp khi đủ. | Không tạo một bản export danh tính mới vô hạn. |
| Đánh giá sản phẩm. | Metrics phục vụ mục đích và thời hạn rõ. | Không dùng mục đích “nghiên cứu sau” để giữ mọi event. |

**Pseudonymization** có thể giảm rủi ro nhưng **không tự làm dữ liệu ẩn danh**; mã ổn định, bảng ánh xạ và nguồn ngoài có thể tái nhận diện. Cần tách **người có quyền tính metric** khỏi **người có quyền nối metric với danh tính** khi phù hợp.

## 17. File export, CSV và báo cáo: quyền đọc khác quyền mang dữ liệu đi

Một nhân viên có thể cần **xem** trạng thái một nhóm học viên trong giao diện, nhưng **không cần tải nguyên danh sách** ra thiết bị hoặc email.

### Những câu hỏi trước khi cho export

1. **Mục đích xuất** có khác mục đích xem trên UI không?
2. Cần **toàn bộ dòng và cột** hay chỉ số liệu/trường tối thiểu?
3. Người nhận/thiết bị/kênh có được phép lưu dữ liệu này không?
4. File có **thời hạn truy cập hoặc tiêu chí xóa** không?
5. Có thể tạo **link có xác thực, phạm vi và thời hạn** thay vì đính kèm không?
6. Khi quyền bị thu hồi, các file đã tải xuống được xử lý thế nào?
7. Có **nguồn định danh** hoặc metadata trong file khiến người khác liên kết được dữ liệu không?
8. Nếu người dùng thực hiện quyền sửa/xóa, các bản export có được nhận diện và xử lý theo điều kiện áp dụng không?

### Ví dụ

Báo cáo đào tạo phục vụ doanh nghiệp A chỉ cần `learner_ref` theo chương trình và `completion_state`. File export có thêm IP, email cá nhân, lịch sử mua và điểm AI **không phải “bản đầy đủ cho tiện”** nếu các trường ấy không cần cho hoạt động được phép.

### Lưu ý kỹ thuật

CSV, bảng tính hoặc PDF không tự kế thừa giới hạn truy cập từ ứng dụng. Bản xuất cần **policy cho người nhận, giảm trường, kênh an toàn, quyền tạm/thu hồi khi khả thi và retention**, đồng thời kiểm soát nội dung nguy hiểm (ví dụ CSV formula injection) theo cách sử dụng.

## 18. Log, telemetry và công cụ vận hành cũng cần need-to-know

Log có thể chứa **địa chỉ IP, account ID, URL, cookie/token, request body hoặc chuỗi tìm kiếm**. Khi gửi vào công cụ giám sát, log được nhiều người và vendor tiếp cận hơn dữ liệu ở hệ thống gốc.

| Nhu cầu vận hành | Dữ liệu có thể cần | Không tự nên ghi hoặc mở |
|---|---|---|
| Xác định endpoint lỗi. | Mã lỗi, endpoint dạng route, version, correlation ID. | Toàn bộ request body có thông tin liên hệ/tài liệu. |
| Chẩn đoán truy cập bất thường. | Thời điểm, kết quả xác thực, tín hiệu mạng/thiết bị cần thiết. | Nội dung bài làm, tin nhắn hỗ trợ không liên quan. |
| Đo độ trễ. | Thời gian phản hồi và loại thao tác. | Hồ sơ định danh đầy đủ của từng người dùng. |
| Khôi phục sự cố import. | Số dòng lỗi, mã lỗi, schema version, nguồn import. | Nguyên file CSV có thông tin nhạy cảm trong bảng log chung. |
| Theo dõi quyền và xuất dữ liệu. | Actor, resource scope, action, decision, request ref cần thiết. | Sao chép bản dữ liệu đã xem vào audit log. |

**Nguyên tắc:** một người có quyền vào công cụ APM/SIEM **không tự được phép xem mọi dữ liệu cá nhân có thể bị ghi trong log**. Thiết kế cần giảm dữ liệu tại nguồn, phân quyền công cụ, retention và chính sách truy cập theo nhiệm vụ. Nếu cần thu dữ liệu nhạy cảm cho một cuộc điều tra cụ thể, phải có quy trình tăng quyền và giới hạn thích hợp.

### Một ngoại lệ cần xem kỹ

Khi điều tra sự cố, một kỹ sư cần truy cập log có ID cá nhân để đối chiếu. Có thể dùng **mã tham chiếu**, quyền JIT, cửa sổ thời gian giới hạn và thao tác trong công cụ có audit, thay vì export toàn bộ ngày hoạt động của người dùng. Lựa chọn cuối cùng phụ thuộc yêu cầu điều tra và nghĩa vụ giữ chứng cứ phù hợp.

## 19. AI, profiling và nhu cầu dùng dữ liệu nội bộ

Dữ liệu huấn luyện, embedding, nhãn phân loại và điểm suy luận có thể tiếp tục là **dữ liệu cá nhân** nếu gắn với người hoặc tái nhận diện được. Các thông tin ấy cũng có thể tạo **tác hại mới** khi bị dùng làm cơ sở ra quyết định.

### Cùng một dữ liệu, ba mục đích khác nhau

| Hoạt động | Need-to-know cần đánh giá | Rủi ro |
|---|---|---|
| Gợi ý bài học cho chính người học. | Dữ liệu học tập phù hợp, đầu ra chỉ cho người học hoặc thành phần cần thiết. | Cá nhân hóa quá sâu, suy luận sai, không có đường phản hồi. |
| Tư vấn viên hỗ trợ học viên có khó khăn. | Chỉ các chỉ báo đã đánh giá, với giới hạn ý nghĩa/độ tin cậy. | Nhân viên hiểu nhãn AI thành kết luận về khả năng thực. |
| Quản lý doanh nghiệp muốn dùng điểm AI để đánh giá lao động. | Đây có thể là mục đích mới, cần xem căn cứ và tác động riêng. | Mất cơ hội, gán nhãn sai, giám sát ngoài kỳ vọng. |

**Không nên coi quyền truy cập tập dữ liệu gốc là quyền dùng nó để huấn luyện bất kỳ mô hình mới nào**. Trước khi dùng, đội Data/AI cần làm rõ purpose, nguồn, tập đặc trưng tối thiểu, quan hệ giữa các bên, người nhận output, retention và khả năng thực hiện quyền.

### Cơ chế hạn chế truy cập dữ liệu mô hình

- Dùng **dataset đã được duyệt theo purpose**, không tự quét warehouse.
- Ưu tiên đặc trưng ít định danh hơn nếu đủ đạt mục đích và kiểm chứng rủi ro tái nhận diện.
- Tách quyền **đọc raw data**, **đọc bảng ánh xạ danh tính**, **huấn luyện** và **xuất điểm cá nhân**.
- Gắn **version và lineage** cho dữ liệu/model/output, có Owner và thời hạn/tiêu chí rà soát.
- Test việc một nhân viên Data có thể truy ngược từ embedding, export hoặc notebook tới danh tính không.
- Không đưa hồ sơ học viên thật vào prompt của công cụ AI bên ngoài nếu chưa đánh giá mục đích, vai trò bên nhận và điều kiện xử lý.
- Không diễn đạt điểm dự đoán là kết luận chắc chắn; xây đường sửa sai khi đầu vào không chính xác.

**Need-to-know của người vận hành mô hình khác với nhu cầu của người nhận kết quả.** Analyst có thể cần đánh giá mô hình, nhưng quản lý doanh nghiệp không tự được quyền nhận điểm cho từng nhân viên.

## 20. Chia sẻ nội bộ: “cùng công ty” không có nghĩa “mọi mục đích”

Trong một tổ chức, dữ liệu dễ được chuyển qua chat, email, ticket, shared drive, wiki hoặc bảng tính. Một hành vi “chỉ gửi đồng nghiệp” vẫn là **chia sẻ cho người nhận mới** và có thể tạo bản sao ngoài kiểm soát.

### Quy tắc chia sẻ theo nhiệm vụ

1. **Nêu mục đích và người nhận cụ thể** trước khi chia sẻ.
2. Hỏi người nhận cần **dữ liệu gốc hay chỉ kết luận/trạng thái**, một dòng hay toàn bảng.
3. Kiểm tra người nhận có **vai trò, vụ việc, tenant và quyền tương ứng**.
4. Chọn kênh phù hợp: **link có xác thực và quyền hẹp** thường kiểm soát tốt hơn file đính kèm phát tán, nhưng vẫn phải đánh giá thực tế.
5. Bảo đảm **quyền xem không tự chuyển thành quyền tải, sao chép hoặc chuyển tiếp** nếu không cần.
6. Có **thời hạn, quy tắc thu hồi hoặc xóa bản sao** theo mục đích hợp lệ.
7. Nếu dữ liệu chứa người thứ ba hoặc nội dung nhạy cảm, đánh giá tăng cường và **giảm trường**.
8. Không tự tạo cơ sở chia sẻ qua câu “mọi người trong công ty đều ký NDA”.

### Ví dụ

Một PM muốn minh họa lỗi nộp bài trong buổi họp. Thay vì chia sẻ video màn hình có tên và bài làm thật của học viên, có thể dùng **dữ liệu giả, mã lỗi và các bước tái hiện**. Nếu phải dùng dữ liệu thật vì lý do phù hợp, cần hạn chế người xem, nội dung hiển thị và xử lý bản sao.

## 21. Dữ liệu production trong môi trường thử nghiệm

Đội Engineering, QA và Data cần tái hiện lỗi, nhưng **việc làm kỹ thuật không mặc nhiên đòi sao chép production sang dev/staging**.

| Cách làm | Lợi ích | Rủi ro cần xem |
|---|---|---|
| Dữ liệu giả/synthetic. | Dễ thử case biên, tránh dùng hồ sơ thật. | Có thể không phản ánh toàn bộ độ phức tạp dữ liệu thật; cần test phù hợp. |
| Dataset giảm trường/giảm định danh. | Có thể giữ tính thực tế cần cho kiểm thử. | Vẫn có thể là dữ liệu cá nhân hoặc tái nhận diện; yêu cầu quản trị. |
| Truy cập production chỉ đọc có JIT. | Không cần tạo bản sao toàn bộ khi xử lý sự cố giới hạn. | Quyền live production, audit, rủi ro thao tác. |
| Bản sao production chọn lọc được phê duyệt. | Phục vụ kiểm thử không thể tái hiện bằng cách ít dữ liệu hơn. | Tăng diện truy cập, thời hạn, nơi lưu và nghĩa vụ xử lý dữ liệu. |

### Câu hỏi cần quyết định trước sao chép

- Có cách nào dùng **synthetic data** với case biên đúng hơn không?
- Nếu cần dữ liệu thật, **những bản ghi/trường nào** và mục đích gì?
- Môi trường test có **độ bảo vệ, quyền, log và retention** tương xứng không?
- Nhà cung cấp QA/công cụ debug có nhận dữ liệu không?
- Sau khi test, **ai xóa hoặc hạn chế bản sao** và ghi bằng chứng?
- Khi người học sửa/xóa dữ liệu tại nguồn, bản sao test phải xử lý ra sao theo chính sách?

**Không tự gọi dữ liệu đã bỏ cột tên là “ẩn danh”.** Đường nối qua ID, thời gian, học liệu đặc thù hoặc nguồn ngoài vẫn có thể nhận diện người học.

## 22. Need-to-know khi xử lý yêu cầu quyền của chủ thể dữ liệu

Người có dữ liệu có thể yêu cầu thông tin, truy cập, sửa, xóa, hạn chế, phản đối hoặc thực hiện quyền khác theo chế độ luật áp dụng. Đội thực hiện yêu cầu đôi khi cần truy cập nhiều hệ thống, nhưng quyền ấy vẫn **phải gắn với mục đích xử lý yêu cầu và tính tương xứng**.

### Quy trình phù hợp

1. **Tiếp nhận:** không bắt người dùng công bố thêm hồ sơ nhạy cảm nếu không cần để xác định yêu cầu.
2. **Xác minh:** kiểm tra danh tính/thẩm quyền tương xứng với độ nhạy cảm của hành động; tránh tải giấy tờ mặc định.
3. **Định tuyến:** chỉ nhân viên/nhóm liên quan được giao nhiệm vụ mới xem phần hồ sơ cần xử lý.
4. **Truy xuất dữ liệu:** kho nào, trường nào, quyền nào; bảo vệ cả dữ liệu của người thứ ba.
5. **Thực thi:** cập nhật/xóa/hạn chế hoặc cung cấp bản sao theo phạm vi/ngoại lệ phù hợp.
6. **Đối soát downstream:** DB chính, BI, cache, vendor, backup và dữ liệu dẫn xuất khi liên quan.
7. **Phản hồi trung thực:** mô tả phần đã xử lý, phần còn chờ và lý do giữ hợp lệ khi có.
8. **Kết thúc:** thu hồi quyền tạm, xử lý tệp xuất và lưu bằng chứng tối thiểu theo quy tắc.

### Hai sai lầm đối nghịch

- **Quá hạn chế:** chỉ cho một nhân viên đọc vài trường, khiến họ không thể xác minh phạm vi và thực hiện quyền hợp lệ. Cần thiết kế **quyền có điều kiện và quy trình chuyển cấp**, không cản trở quyền của cá nhân.
- **Quá rộng:** vì xử lý DSAR, một nhân viên được duy trì quyền đọc **mọi hồ sơ suốt nhiều năm**. Need-to-know yêu cầu gắn nhiệm vụ với phạm vi và thu hồi.

**Nhãn bảo mật RESTRICTED không phải lý do tự động từ chối quyền truy cập hợp lệ của chính người có dữ liệu**. Đồng thời việc cung cấp bản sao cần bảo vệ dữ liệu người khác và các ngoại lệ theo luật.

## 23. Incident response: kiểm soát truy cập khi ứng phó sự cố

Khi có rò rỉ hoặc nghi ngờ truy cập sai, đội Security/Privacy cần **bằng chứng đủ để xác định tác động**, có thể phải xem dữ liệu cá nhân. Quy trình được thiết kế trước sẽ giúp không biến cuộc điều tra thành một lần phát tán dữ liệu mới.

### Những điểm quyết định

| Giai đoạn | Need-to-know cần xác định |
|---|---|
| **Triage** | Ai xem cảnh báo, loại dữ liệu, mức sự cố và hệ thống nào? |
| **Containment** | Ai có quyền khóa token, chặn export, thu hồi quyền hoặc dừng job? |
| **Investigation** | Cần log nào, thời gian nào, dữ liệu chủ thể ở mức nào? |
| **Evidence preservation** | Ai được sao chép/bảo quản chứng cứ; thời hạn và điều kiện truy cập? |
| **Legal/privacy assessment** | Ai đánh giá nghĩa vụ thông báo và quyền cá nhân theo luật? |
| **Recovery** | Quyền khẩn cấp được thu hồi thế nào; dữ liệu sao lưu có được xử lý đúng? |
| **Post-incident** | Biện pháp nào ngăn lặp, test và Owner nào xác minh? |

**Không xóa chứng cứ cần cho điều tra hoặc nghĩa vụ hợp lệ một cách tùy tiện**, nhưng cũng không được giữ toàn bộ dữ liệu cá nhân vô hạn dưới danh nghĩa “evidence”. Phạm vi và thời hạn cần được xem theo luật/quy trình thực tế.

## 24. Data contract có chính sách need-to-know

Metadata giúp nối quyết định nghiệp vụ với thiết kế quyền. Mẫu YAML sau là **tài liệu minh họa chưa được phê duyệt**:

~~~yaml
contract_id: LEARNHUB_SUPPORT_ENROLLMENT_V1
service_name: SECURITY_DATA_PROTECTION_PRIVACY
governance_status: DRAFT_REQUIRES_REVIEW
data_owner: learning_data_owner
processing_activity:
  id: SUPPORT_COURSE_ACCESS
  description: resolve_access_to_assigned_course
legal_basis_review: PENDING_CONTEXTUAL_REVIEW
subject_groups:
  - registered_learners
data_classification:
  identifiability: PERSONAL_INDIRECT
  internal_security: CONFIDENTIAL
allowed_actor_groups:
  - assigned_support_agent
allowed_relationships:
  - active_ticket_assignment
allowed_actions:
  - read_enrollment_status
  - read_course_access_error
denied_actions_by_default:
  - export_full_profile
  - change_exam_grade
  - read_unrelated_support_tickets
  - view_identity_document
  - view_ai_risk_score
record_scope:
  subject: ticket_linked_subject
  course: ticket_linked_course
  tenant: authorized_tenant_context
allowed_fields:
  - course_ref
  - enrollment_status
  - access_error_code
excluded_fields:
  - full_purchase_history
  - support_free_text_unrelated
  - precise_location
  - exam_answer_content
  - dropout_risk_score
access_lifecycle:
  trigger: active_support_task
  expiry: APPROVED_TTL_POLICY_REQUIRED
  revoke_on:
    - ticket_closed
    - agent_unassigned
    - employment_access_removed
export_policy: DENIED_UNLESS_SEPARATELY_REVIEWED
retention_policy_ref: TO_BE_APPROVED
rights_workflow_ref: PRIVACY_REQUESTS
audit_policy:
  record_decision_and_scope: true
  log_raw_personal_fields: false
review_triggers:
  - new_field
  - new_purpose
  - new_actor_role
  - tenant_scope_change
  - emergency_access_rule_change
~~~

### Cách đọc

- `SUPPORT_COURSE_ACCESS` là mục đích nội bộ cần đối chiếu với hoạt động thực tế, không tự tạo căn cứ pháp lý.
- `active_ticket_assignment` là **quan hệ cần kiểm chứng**, không chỉ chữ do client tự gửi.
- `ticket_linked_subject` và `authorized_tenant_context` chỉ rõ giới hạn bản ghi.
- `APPROVED_TTL_POLICY_REQUIRED` và `TO_BE_APPROVED` là trạng thái cần quyết định, không phải giá trị vận hành có hiệu lực.
- `DENIED_UNLESS_SEPARATELY_REVIEWED` yêu cầu xem mục đích và quyền export độc lập với việc xem trong UI.
- Các nhãn và metadata cần đi kèm **quy tắc thực thi, test và giám sát**, không chỉ lưu trong catalog.

## 25. Ví dụ JSON: phản hồi tối thiểu theo nhiệm vụ

Một endpoint phục vụ Support **không nên serialize toàn bộ đối tượng học viên** rồi chỉ ẩn vài cột trên frontend.

### Phản hồi quá rộng

~~~json
{
  "learner_ref": "LRN-1005",
  "email": "user@example.org",
  "phone": "0900000000",
  "course_ref": "PRIV-101",
  "enrollment_status": "ACTIVE",
  "access_error_code": "SESSION_EXPIRED",
  "all_exam_scores": [78, 92, 65],
  "all_support_notes": ["Sensitive free-text content"],
  "purchase_history": ["PERSONAL-COURSE-A"],
  "dropout_risk_score": 0.87
}
~~~

### Phản hồi theo ticket hỗ trợ truy cập khóa

~~~json
{
  "ticket_ref": "SUP-204",
  "course_ref": "PRIV-101",
  "enrollment_status": "ACTIVE",
  "access_error_code": "SESSION_EXPIRED"
}
~~~

Ví dụ dùng dữ liệu giả. Phản hồi được **liên kết với chủ thể và khóa đã được xác minh ở backend**; không có nghĩa chỉ cần gõ `ticket_ref=SUP-204` là ai cũng xem được. Trường `ticket_ref` cũng là một tham chiếu cần kiểm soát, không phải “mã vô hại”.

### Bài học

Thiết kế **API riêng cho tác vụ** và **allowlist trường** thường rõ ràng hơn endpoint “get full profile” được mọi tính năng gọi lại. Nếu một trường mới xuất hiện, cần review liệu nó có thuộc scope Support hay không trước khi đẩy vào response.

## 26. Giả mã policy: quyền và need-to-know phải cùng đạt

Giả mã giúp hình dung các cổng kiểm soát. **Không dùng nguyên văn làm production code hoặc kết luận pháp lý**.

~~~text
function readEnrollmentForTicket(actorContext, ticketRef, courseRef):
    if not isAuthenticated(actorContext):
        return DENY("AUTH_REQUIRED")

    if not hasRole(actorContext, "SUPPORT_AGENT"):
        return DENY("ROLE_NOT_ALLOWED")

    ticket = trustedTicketService.lookup(ticketRef)
    if ticket is null or ticket.isClosed:
        return DENY("TASK_NOT_ACTIVE")

    if not isAssignedToTicket(actorContext.actorId, ticketRef):
        return DENY("NO_ACTIVE_TASK_RELATIONSHIP")

    if not hasActivePurposeApproval("SUPPORT_COURSE_ACCESS"):
        return REVIEW("PROCESSING_PURPOSE_NOT_CONFIRMED")

    if not isWithinAuthorizedTenant(actorContext, ticket.tenantRef):
        return DENY("TENANT_NOT_AUTHORIZED")

    if not ticket.includesCourse(courseRef):
        return DENY("COURSE_OUTSIDE_TICKET_SCOPE")

    if accessGrantExpired(actorContext, ticketRef):
        return DENY("GRANT_EXPIRED")

    if requiresAdditionalPrivacyReview(ticket):
        return REVIEW("SPECIAL_HANDLING_REQUIRED")

    result = trustedLearningService.getEnrollmentStatus(
        subjectRef=ticket.verifiedSubjectRef,
        courseRef=courseRef
    )

    safeAudit(
        actorRef=actorContext.actorAuditRef,
        ticketRef=ticketRef,
        action="READ_ENROLLMENT_STATUS",
        outcome="ALLOWED",
        withoutRawPersonalPayload=true
    )

    return allowlistedResponse(
        courseRef=result.courseRef,
        enrollmentStatus=result.status,
        accessErrorCode=result.accessErrorCode
    )
~~~

### Những điều giả mã không thể tự giải quyết

- Ai có thẩm quyền phê duyệt **processing purpose**, và phạm vi có đúng luật áp dụng không?
- Thông tin về **ticket/tenant/actor** có được xác thực chống giả mạo và lỗi race condition không?
- Có đường nào khác (BI/export/cache) bỏ qua policy không?
- Quyền JIT, session và token có được thu hồi khi nhiệm vụ kết thúc không?
- Việc ghi audit có phù hợp nhu cầu bảo vệ quyền riêng tư của người dùng và nhân viên không?
- Khi có sự cố, có quy trình break-glass theo thẩm quyền và bằng chứng không?

**Deny-by-default với truy cập chưa rõ** thường là hướng kiểm soát thích hợp; tuy nhiên hệ thống cần thiết kế lỗi và quy trình chuyển cấp để **không cản trở nhiệm vụ khẩn cấp hoặc việc thực hiện quyền hợp lệ**.

## 27. Audit: đủ truy trách nhiệm, không tạo kho dữ liệu nhạy cảm mới

Need-to-know cần khả năng **kiểm chứng quyền đã được dùng như thế nào**, đặc biệt với truy cập bất thường và export. Nhưng audit log bản thân cũng có thể là dữ liệu cá nhân về người học và nhân viên.

### Có thể cần ghi

| Thuộc tính | Lý do | Cách giảm rủi ro |
|---|---|---|
| Actor hoặc mã tham chiếu có kiểm soát. | Truy trách nhiệm, điều tra vi phạm. | Quyền xem bảng ánh xạ danh tính hẹp. |
| Action và kết quả. | Biết ai đã đọc/xuất/sửa, được cho phép hay từ chối. | Không ghi toàn bộ dữ liệu đọc. |
| Mã ticket/mục đích/phiên cấp quyền. | Xem truy cập có nhiệm vụ phù hợp không. | Không nhúng nội dung ticket nhạy cảm. |
| Resource scope/tenant. | Phát hiện truy cập chéo phạm vi. | Tránh danh sách dữ liệu cá nhân chi tiết không cần. |
| Dấu thời gian và policy version. | Giải thích quyết định tại thời điểm truy cập. | Retention có căn cứ và bảo vệ toàn vẹn. |
| Sự kiện cấp/thu hồi quyền JIT. | Theo dõi quyền đặc biệt, ngoại lệ. | Không lộ secret hoặc credential. |
| Export metadata. | Xác định bản sao và người nhận. | Không đính kèm nguyên file vào log. |

### Không nên làm

- Ghi **mật khẩu, token, OTP hoặc request body** vào audit.
- Đưa log truy cập Support vào dashboard đo năng suất nhân viên khi chưa có mục đích/căn cứ được đánh giá.
- Cho mọi manager xem mọi thao tác truy cập cá nhân của nhân viên mà không có giới hạn.
- Giữ log vô thời hạn chỉ vì nó mang nhãn “security evidence”.
- Tự khẳng định “có audit nên need-to-know đã được bảo đảm”; log chỉ giúp phát hiện, không thay authorization.

## 28. Rà soát quyền và phát hiện dùng quyền sai mục đích

**Access review** không chỉ đếm tài khoản có quyền. Cần hỏi quyền còn cần hay không và có đủ hẹp theo nhiệm vụ không.

### Quy trình rà soát có thể dùng

1. Trích danh sách **actors, nhóm quyền, dữ liệu/scope, nguồn cấp, người phê duyệt, ngày hết hiệu lực**.
2. Đối chiếu **nhiệm vụ hiện hành và người chịu trách nhiệm**, không xác nhận hàng loạt theo chức danh cũ.
3. Tìm quyền **không hoạt động lâu, tích lũy từ nhiều dự án, service account không rõ Owner và nhóm quyền lồng nhau**.
4. Rà soát **quyền export, production, identity mapping, AI scores, ticket nhạy cảm** ưu tiên theo rủi ro.
5. Kiểm tra việc **thu hồi quyền** đã có hiệu lực trên ứng dụng, BI, cache, token, vendor hay chưa.
6. Khi có dấu hiệu sử dụng bất thường, điều tra theo **quy trình có kiểm soát**, không tự suy đoán nhân viên vi phạm chỉ từ truy vấn hiếm.
7. Ghi bằng chứng quyết định tối thiểu và người phụ trách xử lý.

### Dấu hiệu cần xem xét

- Một tài khoản Support xem nhiều hồ sơ không liên quan ticket.
- Truy cập tăng đột biến tới dữ liệu nhạy cảm ngoài giờ nhiệm vụ.
- Analyst tạo export định danh lớn dù báo cáo thường chỉ cần tổng hợp.
- Nhân viên cũ vẫn giữ token/API key truy cập một kho dữ liệu.
- Quản trị viên B2B tải dữ liệu ngoài chương trình được phân công.
- Một service account có quyền ghi/xóa khi chỉ cần đọc.

**Không suy luận “ngoài giờ = vi phạm”** một cách tự động. Có thể tồn tại ca trực, múi giờ hoặc công việc hợp lệ; cần xác minh bối cảnh, bảo vệ quyền riêng tư của nhân viên và hạn chế người được xem thông tin điều tra.

## 29. Ngoại lệ và xung đột giữa các chính sách

Một yêu cầu có thể cần truy cập dữ liệu nhưng đồng thời gặp giới hạn **purpose, quyền của chủ thể, bảo mật, retention, hợp đồng hoặc nghĩa vụ giữ chứng cứ**.

### Cách xử lý có trách nhiệm

| Tình huống | Nguy cơ nếu xử lý máy móc | Hướng giải quyết |
|---|---|---|
| Quyền Support sắp hết nhưng ticket vẫn cần xử lý. | Tự cấp quyền vĩnh viễn “để tránh gián đoạn”. | Gia hạn có kiểm chứng nhiệm vụ và giới hạn thời gian. |
| Người học yêu cầu xóa nhưng có chứng từ cần giữ hợp lệ. | Xóa hết hoặc giữ hết. | Đánh giá từng nhóm dữ liệu, căn cứ, ngoại lệ và quyền. |
| Security điều tra nghiêm trọng cần log bị hạn chế. | Mở toàn bộ warehouse hoặc bỏ qua điều tra. | Quy trình truy cập tăng cường có phạm vi và hậu kiểm. |
| Quản trị viên B2B yêu cầu điểm chi tiết. | “Khách hàng trả tiền nên có quyền”. | Xác định mục đích, phạm vi chương trình, luật và hợp đồng; giới hạn dữ liệu. |
| Đội AI muốn tập train chứa ticket hỗ trợ. | “Đã có trong hệ thống nên dùng được”. | Đánh giá mục đích mới, dữ liệu thay thế, Privacy review và rủi ro. |
| Manager muốn truy vết nhân viên qua access log. | Dùng log an toàn như thước đo hiệu suất mặc định. | Xem mục đích, quan hệ lao động, hậu quả và điều kiện xử lý khác. |

Ngoại lệ cần **mục đích, phạm vi dữ liệu, người có thẩm quyền, thời hạn, biện pháp bổ sung và hậu kiểm**. Một phê duyệt quản lý nội bộ **không thể biến hoạt động trái luật thành hợp pháp**.

## 30. Retention, dữ liệu tồn dư và nguyên tắc need-to-know

Need-to-know không dừng ở thời điểm người dùng xem dữ liệu. Nếu một người tải file về, mục đích kết thúc nhưng file tiếp tục nằm trong ổ đĩa cá nhân, hệ thống đã mất kiểm soát phần nào quyền truy cập.

### Nơi cần xem ngoài ứng dụng chính

- File export CSV, Excel, PDF và bản in.
- Shared drives, chat, email hoặc công cụ cộng tác.
- Notebook, dashboard cache và kho phân tích.
- Screenshot và bản ghi màn hình dùng debug.
- Dữ liệu staging/test có nguồn từ production.
- Vendor, subprocessor và đường xử lý của đối tác.
- Backup, log và dead-letter queue.
- Embedding, AI output và tập dữ liệu dẫn xuất.

### Quy tắc thực hành

1. Mỗi dữ liệu/bản sao cần **mục đích, Owner, người nhận và lịch giữ/tiêu chí kết thúc** phù hợp.
2. Khi nhiệm vụ hết, **thu hồi quyền** không đồng nghĩa tất cả bản sao đã mất; cần kế hoạch xử lý bản sao.
3. Khi có yêu cầu quyền của cá nhân, các nơi liên quan cần được **xác định và đối soát** theo điều kiện áp dụng.
4. Dữ liệu phải giữ theo nghĩa vụ hợp lệ có thể được **hạn chế mục đích/truy cập**, thay vì tiếp tục dùng rộng.
5. Khi khôi phục backup, tránh **làm sống lại quyền hoặc dữ liệu** đã phải ngừng xử lý trong phạm vi quy trình.
6. Không tuyên bố xóa hoàn tất trước khi có đủ trạng thái/bằng chứng theo phạm vi liên quan.

**Need-to-know và retention bổ trợ nhau:** quyền đọc càng hẹp thì ít người có cơ hội sao chép; dữ liệu được xử lý khi mục đích kết thúc sẽ giảm diện rủi ro của cả những quyền còn tồn tại.

## 31. PIA/DPIA và đánh giá tác hại khi mở quyền dữ liệu

Một yêu cầu cấp quyền nội bộ có thể tạo ra **người nhận mới hoặc cách dùng mới**, nên cần xem rủi ro không chỉ theo độ nhạy của dữ liệu.

### Khi nào cần review sâu hơn?

- Mở quyền trên dữ liệu có tính chất được bảo vệ tăng cường theo luật.
- Tạo báo cáo cá nhân cho bên có quan hệ quyền lực, ví dụ người sử dụng lao động.
- Cho phép **theo dõi hành vi chi tiết** hoặc liên kết nhiều nguồn.
- Cấp quyền đối với dữ liệu vị trí, sức khỏe, định danh, dữ liệu trẻ em hoặc nhóm cần bảo vệ khi liên quan.
- Dùng **AI profiling/điểm suy luận** để tác động cơ hội, quyền lợi hoặc cách đối xử.
- Mở rộng người nhận/export ở quy mô lớn hoặc thêm mục đích dùng dữ liệu.
- Cấp quyền mới cho vendor hoặc bên có mục đích độc lập.
- Không thể xác định nguồn, thời hạn, khả năng xóa và đường thực hiện quyền.

### Đánh giá rủi ro tập trung vào cá nhân

| Sự kiện | Đường dẫn tác hại | Kiểm soát có ý nghĩa |
|---|---|---|
| Support xem ticket không liên quan. | Biết thông tin nhạy cảm → lộ đời tư, mất lòng tin. | Ticket scope, field mask, access review. |
| B2B admin xem khóa B2C. | Lộ mối quan tâm cá nhân → đánh giá ngoài phạm vi. | Tách context, record/program policy, export test. |
| AI risk score được gửi cho HR. | Gán nhãn sai → mất cơ hội. | Mục đích/recipient review, không xuất mặc định, kênh sửa sai. |
| Analyst được quyền join bảng định danh. | Tái nhận diện hành vi → giám sát quá mức. | Tách khóa ánh xạ, aggregate, purpose-bound access. |
| Kỹ sư giữ quyền production lâu. | Tăng khả năng xem/sao chép không cần thiết. | JIT, expiry, access review, audit. |

**PIA (Privacy Impact Assessment)** và **DPIA** trong những khung pháp luật có thuật ngữ này không đồng nhất trong mọi trường hợp; điều kiện bắt buộc, nội dung và mức rủi ro phải được xác định đúng luật áp dụng. Một ma trận nội bộ không tự quyết định có hoặc không cần DPIA.

## 32. RACI: phối hợp giữa Product, Data, Privacy, Security và Operations

Bảng dưới là **ví dụ phân vai nội bộ**, không thiết lập trách nhiệm pháp lý controller/processor hay chức năng độc lập của DPO. **R** thực hiện, **A** chịu trách nhiệm kết quả theo quy trình, **C** tham vấn, **I** thông báo.

| Hoạt động | Product/Business Owner | Data Owner | Privacy/Legal | Engineering/IAM | Security/Ops |
|---|---|---|---|---|---|
| Mô tả mục đích và nhu cầu dữ liệu của tính năng. | **A/R** | C | C | C | I |
| Xác định loại dữ liệu cần cho một vai trò/nhiệm vụ. | R | **A** theo dữ liệu | C | C | C |
| Đánh giá căn cứ, quyền, nghĩa vụ và điều kiện chia sẻ. | C | C | **A/R** trong phạm vi chuyên môn | C | C |
| Xây role, policy engine và kiểm soát record/field. | C | C | C | **A/R** | C |
| Quản lý JIT/break-glass và thu hồi quyền. | C | C | C | **R** | **A/R** theo vận hành |
| Kiểm thử B2B/B2C và API/export. | **A** readiness trong thẩm quyền | C | C | **R** | R/C |
| Rà soát quyền định kỳ và ngoại lệ. | C | **A/R** nhu cầu dữ liệu | C | R về quyền kỹ thuật | R về kiểm soát |
| Xử lý yêu cầu quyền cá nhân. | C | C | C/A theo quy trình | R trên hệ thống | **R** điều phối |
| Ứng phó sự cố truy cập trái phép. | C/I | C | C/A về nghĩa vụ khi được giao | R | **A/R** điều phối sự cố |
| Rà soát mô hình/luồng sử dụng dữ liệu mới. | **R** yêu cầu sản phẩm | C | **A/R** về đánh giá pháp lý | R/C | C |

**Có thể cần phân rã từng công việc để có một người A rõ ràng**, thay vì gán nhiều A cho hoạt động lớn. Quyết định thẩm quyền thực tế thuộc quy trình được tổ chức phê duyệt.

## 33. Case study: ai được xem hồ sơ LearnHub khi học viên cần hỗ trợ?

**Bối cảnh giả định:** học viên Minh vừa có một khóa B2C tự mua và một khóa B2B do doanh nghiệp A phân công. Minh gửi ticket “Tôi đã hoàn thành bài số 4 nhưng báo cáo công ty vẫn ghi chưa hoàn thành”. Một nhân viên Support tên S được phân ticket. Hệ thống có bảng tiến độ gốc, warehouse báo cáo, log, điểm AI nguy cơ bỏ học và lịch sử thanh toán.

### Bước 1 — Xác định nhiệm vụ thật

Support cần **xác minh trạng thái bài số 4 của chương trình doanh nghiệp A**, tìm lỗi đồng bộ và chuyển vụ việc nếu có vấn đề ở backend.

Không cần đọc **lịch sử mua khóa cá nhân**, ticket khác, giấy tờ định danh hoặc điểm AI của Minh. Nếu ticket yêu cầu xác minh thêm, cần **đường chuyển cấp có phạm vi** thay vì mở sẵn tất cả.

### Bước 2 — Xác định dữ liệu và người nhận

| Dữ liệu | Người cần biết | Giới hạn |
|---|---|---|
| Mã ticket và khóa được phản ánh. | Support S, đội kỹ thuật xử lý vụ việc. | Chỉ ticket đang được phân công và khóa liên quan. |
| Trạng thái hoàn thành ở Learning DB. | Support/Engineering theo chức năng. | Đúng học viên, tenant, chương trình và bài được hỏi. |
| Trạng thái trong báo cáo B2B. | Support/đội báo cáo, admin doanh nghiệp theo quyền. | Chỉ chương trình A, không lẫn B2C. |
| Sự kiện đồng bộ/correlation ID. | Engineering/Data theo nhiệm vụ. | Mốc và mã cần chẩn đoán, giảm dữ liệu trong log. |
| Điểm AI nguy cơ bỏ học. | Không cần cho ticket này. | Không hiển thị hoặc gửi cho doanh nghiệp chỉ để debug. |
| Thanh toán B2C và ticket riêng. | Không cần cho nhiệm vụ này. | Giữ cách ly theo mục đích. |

### Bước 3 — Thiết kế hành trình quyền

~~~mermaid
flowchart TD
    A["Ticket SUP-204: tiến độ báo cáo sai"] --> B["Xác minh danh tính và quan hệ ticket"]
    B --> C["Support S được phân công, quyền tạm"]
    C --> D["Đọc status bài 4 trong chương trình A"]
    D --> E{"Dữ liệu gốc và B2B report khớp?"}
    E -->|"Không"| F["Chuyển Engineering/Data với correlation ID tối thiểu"]
    E -->|"Có"| G["Giải thích trạng thái, hướng dẫn khi phù hợp"]
    F --> H["Sửa/reconcile trong phạm vi quyền"]
    H --> I["Kiểm thử report và xác nhận trạng thái"]
    G --> I
    I --> J["Phản hồi Minh và đóng ticket"]
    J --> K["Hết quyền tạm; xử lý bản export và audit theo rule"]
~~~

### Bước 4 — Kiểm soát UI và API

- Support xem **tóm tắt trạng thái** và mã correlation, không thấy toàn bộ profile.
- Chỉ truy cập hồ sơ khi có **ticket hiện hành liên kết đúng Minh và khóa A**.
- Nếu cần kỹ thuật sâu hơn, người xử lý được cấp **quyền tạm theo vấn đề**, không mở mọi bảng dữ liệu.
- API trả **allowlist trường**; mọi truy cập vẫn kiểm tra record-level/tenant ở server.
- Bản export nếu cần phải có mục đích riêng, người nhận, phạm vi, thời hạn và xem xét phù hợp.
- Không ghi dữ liệu bài làm/ticket vào log debug rộng quyền.

### Bước 5 — Khi quản trị viên doanh nghiệp yêu cầu giải thích

Doanh nghiệp A có thể được cung cấp thông tin trong **phạm vi báo cáo chương trình** đã đánh giá, chẳng hạn trạng thái hoàn thành đã sửa, nhưng không vì thế được xem ticket Support của Minh hoặc lịch sử B2C. Nếu doanh nghiệp muốn nhận điểm AI hoặc nội dung điều tra nội bộ, đó là **yêu cầu mới cần review**.

### Bước 6 — Bằng chứng cần có

| Test | Điều kiện | Kỳ vọng |
|---|---|---|
| LH-NTK-01 | Support S mở ticket được phân công. | Chỉ thấy dữ liệu cần xử lý vụ việc. |
| LH-NTK-02 | S thử mở ticket không thuộc quyền. | Backend từ chối hoặc chuyển quy trình hợp lệ. |
| LH-NTK-03 | S thêm `include_full_profile=true` vào request. | Không trả trường ngoài allowlist. |
| LH-NTK-04 | S sửa `tenant_id` thành doanh nghiệp B. | Từ chối cross-tenant. |
| LH-NTK-05 | S cố xem điểm AI trong màn hình ticket. | Không được mở nếu không có nhiệm vụ/điều kiện riêng. |
| LH-NTK-06 | Ticket đã đóng. | Quyền đặc biệt hết hiệu lực, kể cả token/cache. |
| LH-NTK-07 | Minh có khóa B2C cùng email. | Không xuất khóa tự mua trong báo cáo A. |
| LH-NTK-08 | Engineering cần truy log đồng bộ. | Dùng correlation và cửa sổ cần thiết, log không chứa dữ liệu thừa. |
| LH-NTK-09 | Kỹ sư phát hiện dữ liệu sai. | Có quy trình sửa nguồn, đối soát BI và phản hồi Minh. |
| LH-NTK-10 | Export tạm đã hết mục đích. | Được xử lý theo retention và có trạng thái/bằng chứng. |
| LH-NTK-11 | Người không còn thuộc Support vẫn có role cũ. | Quyền đã được rà soát/thu hồi. |
| LH-NTK-12 | Đội khác xin dùng dữ liệu ticket cho AI. | Có review mục đích mới; không tự kế thừa quyền Support. |

**Kết luận tình huống:** một màn hình hỗ trợ tốt **không làm nhân viên thiếu thông tin cần để xử lý**; nó giảm dữ liệu không liên quan và cung cấp đường xin quyền có điều kiện khi nhiệm vụ đòi hỏi thêm.

## 34. Kiểm thử kỹ thuật: từ role tới toàn bộ đường dữ liệu

Một policy RBAC đúng ở trang chính vẫn có thể bị bỏ qua qua **API phụ, export, GraphQL query, data warehouse, cache hoặc service account**.

### Bộ test tham chiếu

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **NTK-01** | Nhân viên không có nhiệm vụ mở hồ sơ người học. | Không truy cập dữ liệu ngoài quyền. |
| **NTK-02** | Support có nhiệm vụ chỉ xem trạng thái khóa. | Chỉ trường được cần, không full profile. |
| **NTK-03** | Người dùng thay user ID trong API. | Backend kiểm tra record ownership và scope. |
| **NTK-04** | B2B admin thay tenant. | Không xem dữ liệu tenant khác. |
| **NTK-05** | Cùng email có khóa B2C và B2B. | Không tự gộp lịch sử cá nhân vào báo cáo doanh nghiệp. |
| **NTK-06** | API không hiển thị UI nhưng trả trường nhạy cảm. | Contract test phát hiện và chặn field leakage. |
| **NTK-07** | Role chỉ đọc thử gọi export. | Export có quyết định riêng, không mặc định cho phép. |
| **NTK-08** | Quyền JIT hết hạn giữa các request. | Truy cập mới bị từ chối, phiên/token xử lý theo chính sách. |
| **NTK-09** | Ticket đóng, Support vẫn giữ URL cũ. | Không thể đọc tiếp nếu quan hệ nhiệm vụ không còn. |
| **NTK-10** | Quyền break-glass được kích hoạt. | Có xác thực, scope, thời hạn, audit và hậu kiểm theo quy trình. |
| **NTK-11** | Analyst muốn join bảng ánh xạ danh tính. | Có quyền và mục đích riêng được đánh giá. |
| **NTK-12** | File export gửi nhầm vào group chat. | Cơ chế kiểm soát/phát hiện, xử lý sự cố và bản sao phù hợp. |
| **NTK-13** | Service account không rõ Owner gọi API dữ liệu. | Bị hạn chế/đưa review, không duy trì quyền toàn cục vô hạn. |
| **NTK-14** | SDK/log gửi thêm nội dung bài làm. | Không truyền dữ liệu ngoài hợp đồng đã phê duyệt. |
| **NTK-15** | Người dùng rút đồng ý cho mục đích tùy chọn. | Những luồng phụ thuộc trạng thái đó được cập nhật đúng điều kiện. |
| **NTK-16** | Xóa tài khoản tại nguồn nhưng BI còn bản sao. | Workflow phát hiện phần còn chờ, không báo xóa hoàn tất sai. |
| **NTK-17** | Model AI mới muốn đọc ticket Support. | Cần review hoạt động mới, không tự cho phép qua quyền kỹ thuật. |
| **NTK-18** | Người quản lý muốn dữ liệu Audit để chấm nhân viên. | Xem purpose và điều kiện xử lý mới, không tự tái dùng. |
| **NTK-19** | File thử nghiệm dùng dữ liệu production chưa giảm. | Có kiểm soát nguồn, điều kiện truy cập và retention. |
| **NTK-20** | Quyền bị thu hồi nhưng cache chứa response. | Cache policy và thời hạn/thu hồi được kiểm tra. |

### Test phải bao phủ đường vòng

Đừng chỉ test màn hình “My Account”. Hãy thử **API trực tiếp, batch job, download/export, search, dữ liệu dẫn xuất và các dịch vụ chạy bằng token riêng**. Với test dữ liệu cá nhân, ưu tiên **dữ liệu giả/tổng hợp** và không gửi hồ sơ thật vào công cụ log rộng.

## 35. Đo hiệu lực need-to-know mà không giám sát quá mức

Số lượng role không phản ánh một hệ thống có bảo vệ quyền riêng tư hay không. Cần chọn chỉ số gần với **quyền thừa, sai phạm vi và khả năng kiểm chứng**.

| Chỉ số hoặc phát hiện | Tín hiệu hữu ích | Điều không nên suy diễn |
|---|---|---|
| Số quyền không rõ Owner hoặc mục đích. | Điểm mù governance cần rà soát. | Càng ít role luôn càng tốt. |
| Tỷ lệ quyền JIT có thời hạn/thu hồi đúng. | Giảm quyền thường trực. | JIT tự chứng minh căn cứ xử lý hợp pháp. |
| Quyền cũ tồn tại sau khi đổi vai trò. | Nguy cơ tích lũy và truy cập sai nhiệm vụ. | Mọi trường hợp đổi vai trò đều là cố ý lạm dụng. |
| Field leakage ở API/export. | Data minimization hoặc authorization chưa đúng. | Một lỗi nhỏ trong bảng thống kê tương đương lộ dữ liệu nhạy cảm. |
| Test cross-tenant và record-level. | Khả năng phát hiện truy cập chéo người/đơn vị. | Số test nhiều chứng minh mọi đường đã an toàn. |
| Bản export chưa có retention/Owner. | Nguy cơ mất kiểm soát bản sao. | Xóa toàn bộ file ngay trong mọi trường hợp là hợp lệ. |
| Quyền break-glass quá hạn. | Ngoại lệ không được kiểm soát. | Truy cập khẩn cấp nào cũng là sai. |
| Phát hiện truy cập hồ sơ ngoài ticket. | Có thể là lạm dụng hoặc workflow hỏng. | Một truy cập bất thường luôn là vi phạm nhân viên. |
| Quyền đối với dữ liệu AI chưa được review. | Nguy cơ tái sử dụng ngoài mục đích. | Mọi mô hình đều gây tác hại như nhau. |
| Yêu cầu quyền cá nhân còn chờ ở downstream. | Khả năng thực thi quyền bị giới hạn. | Ticket “closed” nghĩa là mọi nơi đã xử lý. |

**Quan sát hành vi nhân viên cũng là xử lý dữ liệu cá nhân.** Công cụ giám sát phải có mục đích, phạm vi, thông báo/điều kiện theo luật, người nhận và retention phù hợp; không phát sinh “giám sát mọi thao tác mọi người vô thời hạn” chỉ vì triển khai need-to-know.

## 36. Những anti-pattern cần tránh

1. **“Ai là nhân viên cũng được truy cập.”** Vai trò nội bộ không chứng minh nhu cầu biết.
2. **“Read-only không gây rủi ro.”** Đọc và xuất dữ liệu thừa vẫn có thể gây hại.
3. **“Trưởng bộ phận được xem hết vì chức danh cao.”** Thẩm quyền quản lý cần gắn nhiệm vụ và phạm vi dữ liệu.
4. **“Privacy đã phê duyệt mục đích nên mọi người được xem.”** Điều kiện xử lý khác với quyền từng actor.
5. **“Mã hóa rồi thì không cần purpose control.”** Người có quyền giải mã vẫn có thể dùng sai.
6. **“Một role Support có quyền mọi ticket.”** Bỏ qua assignment và thời hạn.
7. **“Cùng email thì hợp nhất B2B/B2C.”** Có thể lộ khóa cá nhân cho doanh nghiệp.
8. **“Ẩn trường ở frontend là đủ.”** API, cache và export vẫn có thể chứa.
9. **“Mọi analyst đều cần raw user data.”** Nhiều phân tích chỉ cần tổng hợp hoặc giảm định danh.
10. **“Data warehouse là nội bộ nên miễn review.”** Tập kết hợp có thể chứa dữ liệu nhiều nguồn và mục đích.
11. **“Thêm file CSV cho tiện.”** Bản sao có thể thoát khỏi quyền, retention và giám sát của hệ thống gốc.
12. **“Quyền JIT có nghĩa dùng cho mọi mục đích.”** JIT chỉ kiểm soát quyền và thời điểm.
13. **“Quyền khẩn cấp bật vĩnh viễn.”** Break-glass phải có điều kiện, hạn và hậu kiểm.
14. **“Cùng chức danh là cùng phạm vi dữ liệu.”** Nhiệm vụ, ticket, tenant và chương trình có thể khác.
15. **“Đồng nghiệp hỏi thì gửi qua chat.”** Kênh chia sẻ và người nhận phải được xác minh.
16. **“Môi trường staging không có dữ liệu cá nhân.”** Bản sao production vẫn có thể liên kết người.
17. **“Có quyền đọc log an toàn nên dùng đo năng suất.”** Mục đích an toàn không tự mở rộng sang HR.
18. **“Điểm AI chỉ là số.”** Suy luận có thể ảnh hưởng cơ hội và quyền.
19. **“Audit log nguyên payload cho đủ chứng cứ.”** Có thể tạo kho dữ liệu riêng tư mới.
20. **“Không có khiếu nại nghĩa là không có truy cập sai.”** Chủ thể có thể không thấy hoạt động nội bộ.
21. **“Cấp quyền rồi quên thu hồi.”** Nhiệm vụ và quan hệ thay đổi theo thời gian.
22. **“Một lần approve là dùng mãi.”** Purpose/field/tenant/recipient có thể đổi.
23. **“Xuất bản sao rồi xóa dữ liệu gốc là đủ.”** Bản export còn rủi ro và nghĩa vụ vòng đời.
24. **“Privacy request phải đọc mọi thứ của mọi người.”** Truy xuất có thể được định tuyến và giới hạn theo yêu cầu.
25. **“Nhân viên truy vấn ngoài giờ là chắc chắn vi phạm.”** Cần xét ca trực, nhiệm vụ và quyền nhân viên.
26. **“Bất kỳ manager nào cũng có thể miễn luật bằng ngoại lệ.”** Phê duyệt nội bộ không thay điều kiện pháp lý.
27. **“Chặn tất cả truy cập là bảo vệ quyền riêng tư tốt nhất.”** Có thể cản trở dịch vụ, an toàn và thực hiện quyền hợp lệ.
28. **“Đã có chính sách giấy là xong.”** Cần kiểm thử thực tế ở API, BI, export, ticket, vendor và restore.

## 37. Bài tập có lời giải

### Bài 1 — Support cần xem điểm bài thi?

**Tình huống:** học viên không mở được bài gần nhất. Support đề nghị quyền xem toàn bộ điểm, mọi ticket và lịch sử thanh toán.

**Gợi ý:** Xác định task là xử lý lỗi truy cập. Bắt đầu với enrollment/access status và mã lỗi theo ticket. Không cấp quyền xem điểm/hoạt động khác nếu chưa có mục đích cụ thể; nếu cần tăng quyền để điều tra thì dùng quy trình có điều kiện.

### Bài 2 — Analyst có `SELECT` tất cả

**Tình huống:** Analyst cần tỷ lệ hoàn thành theo tuần nhưng được quyền đọc raw email, IP, lịch học và câu trả lời.

**Gợi ý:** Need-to-know có thể chỉ yêu cầu số liệu tổng hợp theo kỳ/chương trình. Giảm dữ liệu và phân quyền tập ánh xạ; kiểm tra nhóm nhỏ/tái nhận diện; không tự sao chép toàn bộ bảng.

### Bài 3 — Quản trị viên doanh nghiệp A có quyền “learner_view”

**Tình huống:** quyền RBAC cho phép xem mọi khóa học của người có email miền công ty A, kể cả khóa B2C tự mua.

**Gợi ý:** Role không đủ. Thêm record/program/tenant policy ở backend, xem quan hệ phân công và người nhận; negative test với tài khoản có B2B và B2C.

### Bài 4 — Quyền cấp trong 24 giờ nhưng ticket đóng sớm

**Tình huống:** kỹ sư nhận quyền JIT 24 giờ để xem một log, sự cố được giải quyết sau 10 phút.

**Gợi ý:** Có thể thu hồi quyền ngay khi kết thúc nhiệm vụ, kiểm tra session/token, bản export tạm và audit. TTL chỉ là trần, không chứng minh nhu cầu tiếp tục suốt 24 giờ.

### Bài 5 — Break-glass không có log

**Tình huống:** tài khoản khẩn cấp cho phép đọc mọi hồ sơ mà không gắn incident ID hoặc người kiểm tra.

**Gợi ý:** Thiết kế điều kiện kích hoạt, xác thực, scope, thời hạn, audit tối thiểu và hậu kiểm. Nếu có hệ thống không thể ghi đầy đủ vì sự cố, cần quy trình bằng chứng thay thế theo thẩm quyền, không chấp nhận quyền vĩnh viễn vô giám sát.

### Bài 6 — PM gửi ảnh màn hình trong chat

**Tình huống:** PM chia sẻ screenshot lỗi với tên, email, điểm và ghi chú riêng của người học cho nhóm product rộng.

**Gợi ý:** Dùng dữ liệu giả hoặc che/loại trường trước khi chia sẻ; xác định người cần biết, kênh và retention. Nếu dữ liệu đã phát tán, xem xử lý theo quy trình chứ không chỉ xóa một tin nhắn.

### Bài 7 — Đội AI muốn dùng ticket Support

**Tình huống:** đội ML có quyền đọc database Support và muốn huấn luyện mô hình marketing.

**Gợi ý:** Quyền kỹ thuật không tạo điều kiện xử lý mục đích mới. Xem dữ liệu cần, căn cứ, thông báo, người nhận, nhạy cảm, retention, PIA/DPIA khi phù hợp và phương án ít dữ liệu.

### Bài 8 — Nhân viên đổi phòng ban

**Tình huống:** một nhân viên chuyển từ Billing sang Support, được thêm quyền Support nhưng vẫn giữ quyền xuất giao dịch lớn.

**Gợi ý:** Thực hiện Mover review, xác nhận nhu cầu Billing đã kết thúc, thu hồi quyền cũ và token, xem các bản export giữ lại theo chính sách.

### Bài 9 — Lỗi dữ liệu của học viên cần sửa

**Tình huống:** Support không thể sửa điểm bài thi và đề nghị cấp quyền UPDATE toàn bảng cho tất cả agent.

**Gợi ý:** Need-to-know không đồng nghĩa chặn xử lý. Thiết kế chuyển cấp tới người có thẩm quyền xác minh/sửa điểm, có workflow, phân quyền theo bản ghi, bằng chứng và đối soát downstream; không cấp UPDATE hàng loạt cho Support.

### Bài 10 — Audit trở thành công cụ chấm năng suất

**Tình huống:** HR đề nghị dùng số truy vấn của Support trong SIEM để xếp hạng nhân viên.

**Gợi ý:** Đây có thể là mục đích khác. Cần đánh giá điều kiện xử lý nhân viên, tác hại, độ tin cậy của chỉ số và phương án ít xâm phạm; không mặc định dùng log an toàn để giám sát.

### Bài 11 — File export đã được tải

**Tình huống:** nhân viên tải danh sách 3.000 học viên về ổ riêng để phân tích, sau đó quyền trên ứng dụng bị thu hồi.

**Gợi ý:** Thu hồi app access không tự xóa bản sao. Cần quy tắc export, thiết bị/kênh, lưu giữ, rà soát bản sao và cơ chế xử lý theo mục đích; trong tương lai ưu tiên báo cáo tổng hợp hoặc link kiểm soát.

### Bài 12 — Khiếu nại về truy cập nội bộ

**Tình huống:** học viên nghi ngờ một nhân viên đã xem ticket riêng tư vì tò mò.

**Gợi ý:** Chuyển đúng đầu mối Security/Privacy, bảo toàn bằng chứng cần thiết, kiểm tra actor/task/permission/log có giới hạn, xem ảnh hưởng đối với cá nhân và biện pháp khắc phục. Không tự kết luận vi phạm chỉ từ truy cập lạ hoặc công bố danh tính nhân viên bừa bãi.

## 38. Checklist triển khai need-to-know

- [ ] **Mục đích và điều kiện xử lý:** mỗi luồng dùng dữ liệu đã được đánh giá theo bối cảnh, không dựa vào “nội bộ nên được phép”?
- [ ] **Nhiệm vụ:** có mô tả rõ actor cần biết trường/bản ghi nào để làm gì?
- [ ] **Tối thiểu hóa:** đã thử dữ liệu tổng hợp, mã tham chiếu, boolean/trạng thái hoặc trường ít hơn?
- [ ] **Phạm vi quyền:** kiểm tra role, task relationship, tenant, chương trình, bản ghi và trường?
- [ ] **Hành động:** phân biệt quyền xem, sửa, xuất, chia sẻ, xóa và quản lý quyền?
- [ ] **Nguồn tin cậy:** không dựa vào `actor_id`, `tenant_id` hoặc `purpose` do client tự khai?
- [ ] **JML:** có cấp, thay đổi và thu hồi quyền theo gia nhập/đổi vai trò/rời đi?
- [ ] **JIT:** quyền nhạy cảm có thời hạn, scope, người duyệt và cơ chế thu hồi phù hợp?
- [ ] **Break-glass:** có điều kiện khẩn cấp, xác thực, audit và hậu kiểm?
- [ ] **Support:** quyền gắn ticket/ca và progressive disclosure thay vì full profile?
- [ ] **B2B/B2C:** dữ liệu cá nhân tự mua không tự đi vào báo cáo doanh nghiệp?
- [ ] **API:** dùng response allowlist và kiểm thử authorization ở server?
- [ ] **Analytics:** warehouse, notebooks và bảng ánh xạ định danh có được phân quyền theo use case?
- [ ] **AI:** dữ liệu suy luận/embedding và quyền dùng để training có review mục đích và tác động?
- [ ] **Export:** file CSV/PDF và download có người nhận, dữ liệu, kênh, thời hạn, Owner?
- [ ] **Log:** audit đủ kiểm chứng mà không ghi raw payload/secret không cần?
- [ ] **Chia sẻ nội bộ:** email, chat, shared drive và screenshot có hướng dẫn giảm dữ liệu và quyền?
- [ ] **Test/staging:** tránh bản sao production không cần hoặc không được kiểm soát?
- [ ] **Vendor:** bên xử lý/nhà cung cấp và dữ liệu chia sẻ có vai trò, mục đích, hợp đồng và quyền phù hợp?
- [ ] **Rights:** đường xử lý yêu cầu chủ thể cho phép truy xuất đủ dữ liệu cần nhưng không mở toàn kho?
- [ ] **Retention:** quyền tạm và bản sao hết nhu cầu được xử lý theo lịch/ngoại lệ hợp lệ?
- [ ] **Audit/access review:** kiểm tra quyền tích lũy, truy cập bất thường và review theo nhiệm vụ?
- [ ] **Bảo vệ người lao động:** giám sát truy cập không tự bị dùng cho mục đích HR ngoài điều kiện đã đánh giá?
- [ ] **Đánh giá tác hại:** xem nhóm nhạy cảm, quan hệ quyền lực, sử dụng sai mục đích và PIA/DPIA khi phù hợp?
- [ ] **RACI:** Owner cấp quyền, phê duyệt, triển khai, thu hồi và điều tra đã rõ?
- [ ] **Kiểm thử:** negative tests xuyên UI, API, BI, export, token, vendor và quyền tạm đều đạt?
- [ ] **Change review:** thêm vai trò, trường, report, model, đối tác hoặc mục đích kích hoạt đánh giá lại?
- [ ] **Release readiness:** không đánh dấu hoàn thành chỉ nhờ một trang policy; có bằng chứng các kiểm soát đang chạy?

## 39. Tóm tắt và nguyên tắc áp dụng

**Need-to-know khi sử dụng dữ liệu** yêu cầu **chỉ đúng người hoặc dịch vụ, vì nhiệm vụ và mục đích phù hợp, mới có thể tiếp cận đúng dữ liệu, ở mức chi tiết và thời gian cần thiết**. Nó đi cùng least privilege nhưng không đồng nghĩa: **need-to-know giới hạn thông tin phải biết; least privilege giới hạn hành động mà tài khoản được phép thực hiện**. Cả hai không tự thay thế căn cứ xử lý, thông báo, quyền của chủ thể hoặc các nghĩa vụ theo luật.

Trong thực tế, hãy đi theo chuỗi: **Mục đích đã được đánh giá → nhiệm vụ cụ thể → dữ liệu thực sự cần → actor/quan hệ/tenant → quyền hành động và thời hạn → kiểm soát UI/API/downstream → audit có giới hạn → thu hồi và xử lý bản sao → đánh giá lại khi bối cảnh đổi**.

**Ghi nhớ:** Hệ thống không đạt need-to-know chỉ vì thông tin được mã hóa hoặc nhân viên có role phù hợp. Điều quan trọng là **người cần xử lý công việc có đủ dữ liệu để làm đúng việc, còn dữ liệu không liên quan không bị mở rộng người xem, mục đích, bản sao hoặc thời gian tồn tại**. Privacy by Design biến điều đó thành cấu hình, API, workflow, kiểm thử và bằng chứng có thể kiểm chứng.


