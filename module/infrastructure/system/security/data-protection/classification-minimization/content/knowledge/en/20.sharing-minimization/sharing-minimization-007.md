# Internal sharing scope

Trong chương **Minimization chia sẻ** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **internal sharing scope** là **phạm vi dữ liệu, đối tượng nhận, hành động, mục đích, kênh và thời hạn được cho phép khi chia sẻ thông tin bên trong tổ chức**. Mục tiêu không phải đơn giản là chọn nút “chỉ chia sẻ nội bộ”, mà là thiết kế các giới hạn có thể kiểm tra: **ai cần biết, biết những gì, của bản ghi nào, để làm việc gì, trong bao lâu, qua hệ thống nào và có thể chia sẻ tiếp tới đâu**.

Ví dụ: bộ phận hỗ trợ cần trạng thái và một phần số liên hệ của những đơn được phân công; đội giao vận cần địa chỉ của đúng vận đơn đang xử lý; nhóm phân tích chỉ cần báo cáo tổng hợp; nhóm bảo mật cần log/audit phục vụ một cuộc điều tra đã được giao. Tất cả có thể là nhân sự nội bộ, nhưng **không ai mặc nhiên cần toàn bộ kho dữ liệu khách hàng**.

Internal sharing scope là một thành phần của **data minimization và purpose limitation**. Nó chuyển kết quả kiểm kê, phân loại và gắn nhãn thành quy tắc truy cập và truyền dữ liệu cụ thể. Nó liên quan trực tiếp tới **masking, field-level access, lọc sớm, retention, xóa dữ liệu và bảo vệ bản sao ở log, email, chat, file, backup và môi trường test**.

> **Nguyên tắc:** “Internal” là mô tả một loại phạm vi tổ chức hoặc nhãn dữ liệu nội bộ, **không phải giấy phép truy cập cho mọi nhân viên**. Mỗi lần chia sẻ phải có nhu cầu nghiệp vụ hợp lệ, người nhận được xác minh, phạm vi dữ liệu tối thiểu, cơ chế thực thi và vòng đời của các bản sao.

Bài viết là hướng dẫn kỹ thuật và quản trị độc lập. Các nhãn, ngưỡng, vai trò, ví dụ YAML và chính sách là minh họa; quyền và nghĩa vụ thực tế cần được tổ chức phê duyệt theo bối cảnh.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa internal sharing scope và phân biệt **classification label**, **access permission**, **sharing authorization** và **retention**.
2. Xây ma trận **recipient × purpose × dataset/record × field × action × channel × time**.
3. Xác định boundary nội bộ: nhân viên, nhóm, đơn vị kinh doanh, pháp nhân, tenant, công ty con, tài khoản khách mời và nhà thầu.
4. Đánh giá C/I/A, obligation tags, data owner và nguồn dữ liệu trước khi chia sẻ.
5. Thiết kế cơ chế **least privilege, need-to-know, default private, time-bound access và approval**.
6. Kết hợp RBAC, ABAC, ReBAC và policy engine để thực thi quyền chia sẻ.
7. Giới hạn dữ liệu ngay tại nguồn bằng filtering, field projection, masking và aggregation.
8. Kiểm soát chia sẻ nội bộ qua chat, email, thư mục dùng chung, document links, API, BI, data lake, event và AI/RAG.
9. Nhận biết rủi ro từ quyền kế thừa, group membership, guest accounts, link forwarding và tải bản sao.
10. Quản trị lineage, audit, retention, thu hồi quyền, xử lý bản sao cũ, deletion và backup/restore.
11. Thiết kế kiểm thử bảo mật, giám sát, quy trình phản ứng sự cố và checklist triển khai.

## 2. Internal sharing scope thực sự là gì?

Một quyết định chia sẻ nội bộ nên được biểu diễn thành **một quyền có điều kiện**, không chỉ là boolean “shared=true”.

~~~text
Sharing scope =
    verified recipients / groups / service principals
  + approved purpose
  + allowed assets / records / fields
  + permitted actions
  + approved channel and environment
  + start/end time and review triggers
  + obligations and downstream handling
~~~

Đây là công thức khái niệm, không phải phép cộng số học.

### 2.1. Bảy câu hỏi tối thiểu

| Câu hỏi | Ví dụ trả lời có thể kiểm chứng |
|---|---|
| **Ai?** | Nhân viên được phân công ticket, không phải toàn bộ phòng hỗ trợ |
| **Dữ liệu nào?** | Status và masked phone của 20 đơn được phân công |
| **Vì sao?** | Xử lý các khiếu nại giao hàng đang mở |
| **Được làm gì?** | VIEW, không BULK_EXPORT hoặc FORWARD |
| **Ở đâu?** | Portal hỗ trợ được quản lý, không link công khai |
| **Trong bao lâu?** | Khi ticket active; hết assignment thì thu hồi |
| **Sau khi nhận?** | Không giữ bản sao ngoài hệ thống, log chỉ metadata |

Thiếu một trong những câu trả lời này không nhất thiết làm mọi truy cập bất hợp lệ, nhưng là **tín hiệu thiết kế chưa xác định đủ phạm vi**.

### 2.2. Ba mức phạm vi không nên nhập làm một

- **Organization boundary:** ai thuộc tổ chức hoặc môi trường được quản trị?
- **Authorization boundary:** trong số đó ai được phép đọc/sửa loại dữ liệu này?
- **Processing boundary:** dữ liệu được xử lý, lưu, sao và chuyển tiếp trong những hệ thống nào?

Một tập dữ liệu có thể “chỉ nằm trong hệ thống doanh nghiệp” nhưng đã được truy cập bởi nhân viên không có nhu cầu, xuất sang tài khoản cá nhân hoặc gửi qua SaaS nhiều người xem. **Vị trí lưu trong mạng nội bộ không đủ chứng minh chia sẻ đúng phạm vi**.

## 3. “Nội bộ” không đồng nghĩa “được quyền”

Một nhân viên thuộc tổ chức có thể sử dụng nhiều hệ thống, nhưng quyền xem dữ liệu phải dựa trên nhiệm vụ cụ thể. Ví dụ kỹ sư vận hành có thể quản lý cluster chứa database khách hàng mà không có nhu cầu đọc nội dung đơn hàng.

| Nhóm đối tượng | Có tự động được tính là người nhận nội bộ? | Điều phải kiểm tra |
|---|---|---|
| Nhân viên chính thức | Không tự có quyền mọi dữ liệu | Role, assignment, purpose, trạng thái nhân sự |
| Nhân viên phòng ban khác | Không | Nhu cầu biết và phạm vi dữ liệu |
| Quản trị viên hạ tầng | Không có quyền nghiệp vụ mặc định | Đặc quyền kỹ thuật, SoD, break-glass, audit |
| Nhân sự tạm thời/thực tập | Không | Hợp đồng, quyền tối thiểu, thời hạn |
| Nhà thầu được cấp account | Không chỉ vì có account trong tenant | Thực thể sử dụng, hợp đồng, purpose, quyền |
| Guest/B2B account | Không | Bên ngoài hoặc hỗn hợp; xác minh từng người nhận |
| Công ty con/công ty liên kết | Không mặc nhiên cùng boundary pháp lý | Pháp nhân, vai trò, điều kiện chia sẻ |
| Service account nội bộ | Không | Workload identity, scope kỹ thuật và mục đích |
| Group “All employees” | Rất rộng | Không dùng cho dữ liệu Confidential nếu thiếu căn cứ |
| Public/anonymous link | Không giới hạn nội bộ theo nghĩa danh tính | Phải chặn nếu policy yêu cầu verified recipients |

**Account cùng một tenant, cùng email domain hoặc cùng VPN không chứng minh mọi hành động chia sẻ là hợp lệ**. Công ty có thể vận hành nhiều pháp nhân, môi trường, nhà thầu hoặc dịch vụ bên thứ ba dưới một miền đăng nhập.

### 3.1. Nội bộ theo tổ chức và nội bộ theo hệ thống

Một hệ thống có thể đặt trong mạng riêng nhưng operator của nhà cung cấp vẫn có quyền hỗ trợ. Ngược lại, nhân viên làm việc từ xa qua dịch vụ cloud có thể được coi là người dùng được quản trị, nếu hệ thống xác minh và thực thi đúng scope. **Security boundary là sự kết hợp identity, quyền và kiểm soát xử lý**, không đơn giản là “inside network”.

### 3.2. Cảnh giác với tên group

Group tên “Support_Internal” có thể chứa nhân sự nghỉ việc chưa bị gỡ, guest hoặc bot tự động. Trước khi chia sẻ theo group cần kiểm tra **membership thực**, owner, người được tự thêm thành viên, nested groups và thay đổi theo thời gian.

## 4. Nhãn dữ liệu ảnh hưởng tới chia sẻ nội bộ thế nào?

Một thang minh họa có thể là:

~~~text
PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED
~~~

Nó giúp định hướng yêu cầu bảo vệ, nhưng **không thay điều kiện cấp quyền**.

| Nhãn | Rủi ro chính | Nguyên tắc chia sẻ nội bộ |
|---|---|---|
| **PUBLIC** | Dữ liệu đã duyệt công bố nhưng vẫn cần bảo vệ I/A | Có thể đọc rộng theo phạm vi công bố; quyền sửa vẫn hạn chế |
| **INTERNAL** | Nội dung công việc chưa công bố | Chỉ nhân sự/workload có nhu cầu; không mở anonymous |
| **CONFIDENTIAL** | Tiết lộ hoặc sửa gây hậu quả đáng kể | Need-to-know theo role, purpose, record/field, review và audit |
| **RESTRICTED** | Hậu quả đặc biệt nghiêm trọng theo rubric | Nhóm nhận nhỏ, có thẩm quyền, kênh kiểm soát và ngoại lệ chặt |

Đây là ví dụ chính sách; tổ chức phải tự định nghĩa tiêu chí impact, không tự gán nhãn từ tên file.

### 4.1. C/I/A là nhiều chiều

- **Confidentiality:** chia cho ai, trường nào được lộ?
- **Integrity:** ai được sửa, xóa hoặc phê duyệt nội dung?
- **Availability:** ai cần truy cập để khôi phục/vận hành, với phương án nào khi hệ thống lỗi?

Một bảng giá công khai có thể được đọc bởi mọi người nhưng chỉ một nhóm được phép sửa. Một bản cấu hình cần nhóm vận hành truy cập liên tục có thể yêu cầu kiểm soát availability mà không cần chia sẻ rộng dữ liệu nghiệp vụ.

### 4.2. Tag nghĩa vụ độc lập với nhãn tổng hợp

Một dataset có thể có tag **personal_data_candidate**, **contractually_restricted** hoặc thông tin tài chính nhạy cảm. Cần xác minh nghĩa vụ theo hoạt động, pháp nhân, luật/hợp đồng áp dụng và vai trò các bên. Dữ liệu mang nhãn Internal **không tự miễn** yêu cầu mục đích và quyền hợp pháp.

### 4.3. Nhãn là tín hiệu, quyết định là kết quả nhiều điều kiện

Một file Confidential vẫn có thể được chia sẻ cho nhóm được giao xử lý với kênh và quyền phù hợp. Ngược lại, một file Internal không nhất thiết được đưa vào kho tìm kiếm toàn tổ chức, bởi sự hiện diện của thông tin khách hàng, quyền truy cập hoặc giới hạn nghiệp vụ.

## 5. Phân biệt chia sẻ, truy cập và phân phối

Ba hành động này liên quan nhưng không giống nhau:

| Hành động | Bản chất | Nguy cơ |
|---|---|---|
| **Grant access** | Cho principal truy cập tài sản còn ở nguồn | Quyền quá rộng, quyền hết hạn chưa thu hồi |
| **Share link** | Tạo tham chiếu có quyền tới tài sản | Link bị forward, quyền anonymous, guest hoặc token |
| **Copy/export** | Tạo bản sao nội dung trong file/hệ thống khác | Không còn kiểm soát hoàn toàn bằng ACL nguồn |
| **Forward/email/chat attachment** | Gửi thông tin tới người/kênh khác | Người nhận mở rộng, quoted history, tải xuống |
| **Publish to BI/search/event** | Đưa dữ liệu vào hệ thống dùng chung | Materialized view, index, topic, consumer rộng |
| **View/unmask** | Cho xem một giá trị theo phiên | Screenshot, clipboard, audit, cache |
| **Edit/delete** | Thay nội dung hoặc trạng thái | Tác động Integrity và nghĩa vụ lưu |

**Thu hồi quyền đọc tại nguồn không thu hồi được các bản sao đã tải hoặc nhận qua email**. Vì vậy, một share decision nên phân biệt hành động chỉ xem với hành động **tạo bản sao hoặc phân phối tiếp**.

### 5.1. Dùng tham chiếu thay bản sao khi phù hợp

Một link tới tài liệu trong kho được quản trị có thể giúp giới hạn quyền và thu hồi truy cập tốt hơn việc đính kèm file vào nhiều email. Tuy nhiên, chỉ có lợi nếu link yêu cầu xác thực, đối tượng nhận được giới hạn và không mở quyền “anyone with link”.

### 5.2. Chia sẻ có thể là xử lý dữ liệu mới

Một file được xử lý đúng mục đích ở phòng ban A không tự động được phép chia sẻ cho phòng ban B để huấn luyện mô hình hoặc marketing. **Thay mục đích có thể cần đánh giá/cho phép riêng**, kể cả hai bên đều nội bộ.

## 6. Data sharing contract: đơn vị quản trị cơ bản

Trước khi cấp quyền, tổ chức nên mô tả một **sharing contract** hoặc decision record có thể truy vết:

1. **Asset ID/version:** nguồn dữ liệu và phạm vi chính xác.
2. **Owner/custodian:** đầu mối quyết định và thực thi.
3. **Purpose:** nhiệm vụ đã được phê duyệt.
4. **Recipients:** principal/group/workload được xác minh.
5. **Record scope:** tenant, tài khoản, đơn hàng, ticket, khoảng thời gian.
6. **Field scope:** allowlist, phần cần mask/omit.
7. **Actions:** view, search, edit, aggregate, export, download, forward, reshare.
8. **Channel/environment:** portal, file store, API, BI, staging, test.
9. **Start/expiry/review:** thời điểm hiệu lực và trigger rà soát.
10. **Obligations:** hạn chế hợp đồng/pháp lý và điều kiện bảo vệ.
11. **Retention/deletion:** xử lý bản sao và dữ liệu phát sinh.
12. **Evidence/audit:** phê duyệt, policy version, quyết định hiệu lực và kiểm thử.

### 6.1. Scope tối thiểu không phải ghi tên phòng ban

~~~text
Thiếu chặt:
  "Share customer data with Support"

Cụ thể hơn:
  Recipients: verified agents assigned to open delivery tickets
  Records: orders linked to those tickets in their merchant scope
  Fields: order_ref, status, masked contact
  Actions: VIEW; no BULK_EXPORT, no public link
  Channel: managed support portal
  Duration: while ticket assignment remains active
~~~

### 6.2. Quy mô và tần suất

Quyền xem một hồ sơ không mặc nhiên cho phép xem toàn bộ 500.000 hồ sơ bằng cách lặp API. Cần xét số lượng, frequency, bulk action, rate/quota và hành vi tích lũy. Scope có thể cho phép một thao tác đơn lẻ nhưng không cho phép một bản export hàng loạt.

## 7. Ma trận chia sẻ nội bộ theo mục đích

Ví dụ dịch vụ đơn hàng có các vai trò:

| Trường/bản ghi | Support đang xử lý ticket | Giao vận được phân công | Finance | Operations analyst | Security investigator |
|---|---|---|---|---|---|
| Order ref và status | Đúng ticket | Đúng vận đơn | Đúng nghiệp vụ | Báo cáo được duyệt | Theo case |
| Tên người nhận | Mask hoặc xem có điều kiện | Bản rõ khi cần giao | Thường omit | Omit | Theo case và quyền |
| Điện thoại | Mask mặc định; unmask có điều kiện | Bản rõ đúng vận đơn | Omit | Omit | Thường omit |
| Địa chỉ chi tiết | Theo nhu cầu xử lý | Bản rõ đúng vận đơn | Omit | Chỉ khu vực tổng hợp | Theo case |
| Số tiền | Nếu tác vụ cần | Thường omit | Theo scope đối soát | Tổng hợp | Theo case |
| Payment credential/secret | Deny | Deny | Deny trong API thông thường | Deny | Qua workflow chuyên biệt nếu cần |
| Ghi chú nội bộ | Theo quyền cụ thể | Không mặc định | Theo chức năng | Omit | Theo case |
| Audit event | Mã tham chiếu cần thiết | Không mặc định | Theo nghiệp vụ | Aggregate | Theo case được giao |
| Bulk export | Không mặc định | Không mặc định | Quy trình có điều kiện | Chỉ output tổng hợp | Case/approval riêng |

Mọi ô trong bảng chỉ là gợi ý. Phải xem **tenant, phân công, loại trường, mục đích và nghĩa vụ** trước khi áp. Quyền Finance đọc số tiền không đồng nghĩa có quyền sửa giao dịch hoặc xuất bí mật thanh toán.

### 7.1. Field-level và record-level scope kết hợp

Nếu support được xem recipient_phone dạng masked của đơn **được phân công**, một request tới đơn tenant khác vẫn phải **DENY toàn bộ record**, không trả số đã che. Masking không thay authorization.

### 7.2. Người nhận chỉ cần kết quả, không cần nguồn

Nếu analyst cần báo cáo số đơn giao trễ, không cần gửi raw dataset có tên, số điện thoại, địa chỉ. Có thể cung cấp báo cáo tổng hợp được kiểm tra nguy cơ suy ngược. Nhãn của report cần được đánh giá riêng; không tự thành Public chỉ vì đã tổng hợp.

## 8. Least privilege, need-to-know và just-in-time

**Least privilege** giới hạn đặc quyền theo chức năng; **need-to-know** hỏi liệu principal có thật sự cần dữ liệu đó cho nhiệm vụ; **just-in-time (JIT)** cấp quyền khi cần và thu hồi khi hết điều kiện.

### 8.1. Quyền thường trực và quyền theo tác vụ

| Thiết kế | Hạn chế | Hướng cải thiện |
|---|---|---|
| Mọi support đọc toàn bộ hồ sơ khách | Phạm vi rất rộng | Phân quyền theo ticket và field |
| Giao vận đọc mọi địa chỉ trong tháng | Dễ lộ và không cần | Chỉ các đơn active được phân công |
| Analyst có SELECT trên database production | Tạo đường raw access rộng | Data mart/output tổng hợp riêng |
| Admin có thể tải mọi file Restricted | Quản trị kỹ thuật trộn với quyền nghiệp vụ | SoD, break-glass và audit |
| Truy cập không bao giờ hết hạn | Quyền tồn đọng | Expiry theo assignment, hợp đồng, dự án |
| Guest được thêm vào group rộng | Mở boundary không rõ | Group riêng, owner và rà soát membership |

### 8.2. JIT không phải nút mở toàn bộ kho

Phiên mở quyền cần gắn với asset/case ID, trường cần thiết, thời hạn, người phê duyệt khi yêu cầu và audit. Một quyền xem bản rõ chỉ nên tồn tại trong scope có thể kiểm chứng, không đồng thời cấp quyền export hoặc thay classification.

### 8.3. Break-glass

Khi sự cố cần truy cập khẩn, dùng quy trình có thẩm quyền, mục đích, giám sát và review hậu kiểm. **Không hạ label Restricted thành Internal** chỉ để người dùng vượt DLP; label cần phản ánh dữ liệu thực.

## 9. RBAC, ABAC, ReBAC và chính sách chia sẻ

Các mô hình quyền bổ sung cho nhau:

- **RBAC:** principal có vai trò Support/Finance/Analyst.
- **ABAC:** xét thêm tenant, purpose, channel, asset label, thời gian, thiết bị/workload.
- **ReBAC:** xét quan hệ “được giao ticket”, “phụ trách vận đơn”, “owner của tài liệu”.
- **Policy-based controls:** tổng hợp các thuộc tính thành quyết định có version, audit và enforcement.

Ví dụ khái niệm:

~~~text
ALLOW READ masked_recipient_phone
WHEN:
  actor.role = CUSTOMER_SUPPORT
  AND actor.hasActiveTicketFor(order)
  AND order.tenantId in actor.verifiedTenantScope
  AND purpose = HANDLE_ASSIGNED_TICKET
  AND channel = MANAGED_SUPPORT_PORTAL

ALLOW READ raw_shipping_address
WHEN:
  actor.role = DELIVERY_OPERATOR
  AND actor.isAssignedTo(order)
  AND order.status in {READY_FOR_DELIVERY, IN_DELIVERY}
  AND purpose = FULFILL_DELIVERY
  AND channel = APPROVED_DELIVERY_APP

DENY:
  unknown recipients, missing purpose,
  unverified record relationship,
  or export without separate authorization
~~~

### 9.1. Không tin thuộc tính do client cung cấp

Role, tenant, group membership, approval và purpose phải đến từ **nguồn đáng tin ở server**. Client có thể yêu cầu thao tác cụ thể nhưng không được tự khai mình là admin hay thay đổi purpose để mở thêm quyền.

### 9.2. Policy evaluation trước khi gửi

Nếu tài liệu được gửi dưới dạng attachment, cần đánh giá cả việc **create/download/share copy**, không chỉ kiểm tra quyền VIEW trên nguồn. Một principal được xem dữ liệu trong portal có thể không được xuất ra CSV hoặc gửi vào một phòng chat rộng.

## 10. Kiến trúc thực thi internal sharing scope

~~~mermaid
flowchart TD
    A["Người dùng / service muốn chia sẻ"] --> B["Xác thực actor + recipient identities"]
    B --> C["Kiểm tra purpose, action, record relationship"]
    C --> D["PDP: label, C/I/A, obligations, scope policy"]
    E["Catalog / lineage / field tags"] --> D
    F["Sharing policy registry + version"] --> D
    G["Group membership / tenant / assignment"] --> D
    D --> H{"Có được chia sẻ?"}
    H -->|Không / Unknown| I["Deny / Request review"]
    H -->|Có| J["PEP: query đúng rows & fields"]
    J --> K["Minimize / mask / aggregate / encrypt as needed"]
    K --> L["Validate recipient, link, channel, expiry"]
    L --> M["Grant scoped access or issue approved copy"]
    M --> N["Audit + downstream copy tracking"]
    N --> O["Periodic review / revoke / retention / delete"]
~~~

### 10.1. PDP và PEP

- **Policy Decision Point:** trả điều kiện allow/deny, đối tượng nhận, data projection, action, scope và hạn hiệu lực.
- **Policy Enforcement Point:** triển khai ở API, file sharing service, database, BI, mail gateway, event publisher hoặc download service.
- **Policy information sources:** identity/group, data catalog, assignment, purpose, hợp đồng, các tag nghĩa vụ.
- **Audit:** ghi quyết định, người duyệt, phạm vi và kết quả thực thi với metadata tối thiểu.

Một policy nói “chỉ nhóm A” nhưng hệ thống tạo link anonymous là **enforcement sai**, dù hồ sơ quyết định đúng.

### 10.2. Fail-safe khi policy/identity không khả dụng

Không tự đổi sang “anyone in organization” hoặc phát hành bản rõ khi mất dịch vụ quyền. Có thể tạm dừng, dùng policy cache còn hiệu lực được phê duyệt trong phạm vi hẹp, hoặc chuyển review. **Thiếu metadata không được tự suy là Internal/Public**.

### 10.3. Tách authorization khỏi confidentiality controls

Mã hóa truyền tải, DLP hoặc masking có thể giúp bảo vệ nội dung, nhưng không tạo ra quyền chia sẻ. Một nhân viên không có nhiệm vụ vẫn không được nhận dữ liệu chỉ vì file đã được mã hóa.

## 11. Quy trình duyệt chia sẻ nội bộ

Một luồng quản trị thực tế có thể gồm:

1. **Requester chọn tài sản** bằng asset ID và phiên bản, không chỉ tên file.
2. **Hệ thống nhận diện nguồn/lineage và nhãn**, xem field tags và quy mô.
3. **Requester mô tả mục đích**, đối tượng nhận, tác vụ, thời hạn.
4. **Policy kiểm tra phạm vi mặc định**, xem có thể đáp ứng bằng dữ liệu ít hơn không.
5. **Data owner xác minh nhu cầu nghiệp vụ** và C/I/A theo thẩm quyền.
6. **Security/Privacy/Legal** được mời khi liên quan tới dữ liệu nhạy cảm, nghĩa vụ hoặc quyền bất thường.
7. **Approver độc lập** rà soát các trường hợp Restricted, bulk export hoặc ngoại lệ theo policy.
8. **Custodian thực thi**, tạo view/link/quyền thực tế đúng scope.
9. **Verification** kiểm tra principal, group expansion, file output và download.
10. **Audit và expiry** theo dõi quyền, revocation, bản sao và trigger rà soát.

### 11.1. Phê duyệt không đồng nghĩa đã thực thi

Một ticket được duyệt chỉ nói **có quyền yêu cầu thực thi**, không chứng minh link hoặc API đã giới hạn đúng. Cần có trạng thái **REQUESTED → APPROVED → EFFECTIVE → EXPIRED/REVOKED**, và đánh dấu EFFECTIVE chỉ sau khi kiểm chứng quyền thực tế.

### 11.2. Không dùng self-approval cho hạ kiểm soát rủi ro cao

Với trường hợp mở nhóm nhận rộng, bỏ hạn tải, chia sẻ Restricted hoặc cho phép export lớn, cần kiểm tra người đề nghị và người phê duyệt có tách nhiệm vụ theo chính sách không. Backend phải thực thi, không chỉ UI.

## 12. Permission inheritance: phạm vi kế thừa dễ bị mở rộng

Một tài liệu có thể kế thừa quyền từ folder, workspace, team, channel, group hoặc parent site. **Quyền thực tế là kết quả tổng hợp nhiều lớp**, có thể không trùng với giao diện hiện tại của file.

Ví dụ:

~~~text
Workspace: Operations
  members = all_ops + guest_vendor

Folder: Delivery Reports
  inherits workspace permissions

File: Customer Export
  owner thought "only my team"
  actual readers may include guest_vendor
~~~

Nếu file chứa Confidential, chia sẻ tới folder đó có thể vô tình cho guest quyền đọc.

### 12.1. Phải tính effective access, không chỉ ACL trực tiếp

- Direct grants của file.
- Inherited grants từ folder/workspace/site.
- Nested group membership.
- Guest/external principals.
- Link grants hoặc token-based access.
- Owner/admin bypass có thể tồn tại.
- App/service account và integration.
- Quyền từ share được cấp trước đó.

### 12.2. Group membership động

Một group hôm nay có 10 thành viên nhưng ngày mai thành 100 người. Khi dùng group làm recipient, quyết định chia sẻ cần xét **owner của group, điều kiện thêm thành viên và review định kỳ**. Một cách là dùng nhóm nhỏ chuyên biệt có owner và expiry thay vì group “mọi nhân viên”.

### 12.3. Chia sẻ qua nested groups

Một file gắn cho group A, group A chứa group B, group B có guest. Người cấp quyền có thể không nhận ra guest là người đọc hiệu lực. Cần **expand/test effective membership** theo nền tảng và chính sách trước khi phát hành.

### 12.4. Quyền ở nguồn và bản sao

Một tài liệu được chuyển hoặc copy sang folder khác có thể nhận quyền kế thừa mới, trong khi classification vẫn phải theo **nội dung thực**. Không hạ nhãn khi di chuyển sang kho “Internal”.

## 13. Internal links: identified users, organization links và anonymous links

Một link chia sẻ có thể mang các ngữ nghĩa rất khác nhau:

| Link type | Ai có thể mở? | Đánh giá |
|---|---|---|
| **Specific people** | Những danh tính đã chỉ định, có xác thực phù hợp | Thường dễ ràng scope nhất |
| **Existing access** | Người đã có quyền từ trước | Không tạo quyền mới nhưng quyền cũ có thể rộng |
| **Organization-wide** | Có thể là nhiều nhân viên/tài khoản thuộc domain hoặc tenant | Không phù hợp dữ liệu nhạy cảm khi thiếu need-to-know |
| **Group-scoped** | Thành viên hiện tại/tương lai của nhóm | Cần review membership và nesting |
| **Anyone with link** | Người nắm link, có thể không xác thực | Không phải internal identified scope |
| **Temporary signed URL** | Người giữ URL trong thời hạn | URL có thể là bearer secret; cần scope, expiry và hạn hành động |

Tên tùy chọn cụ thể của sản phẩm có thể khác. Chính sách phải dựa trên **quyền thực tế**, không chỉ nhãn nút chia sẻ.

### 13.1. Link forwarding

Nếu quyền dựa vào bearer link, forward link có thể đồng nghĩa chuyển quyền. Với dữ liệu cần người nhận được xác minh, dùng liên kết yêu cầu danh tính hoặc cơ chế truy cập có thể kiểm tra; không dựa vào việc “link chỉ gửi trong chat nội bộ”.

### 13.2. Expiration và revocation

Một link có hạn dùng giúp giảm thời gian phơi nhiễm, nhưng không thu hồi nội dung đã tải xuống. Cần kiểm tra người nhận có quyền download, copy, print, screenshot hoặc export không; một số hành động không thể ngăn hoàn toàn bằng công nghệ.

### 13.3. Không nhúng quyền vào tên file

Một file có chữ “Internal Only” trong tên hoặc watermark không tự giới hạn ACL. Watermark là tín hiệu hỗ trợ, **không phải cơ chế authorization**.

## 14. Email, chat và collaboration channels

Một email có thể chứa body, quoted thread, Bcc/Cc, attachment, link, inline image và địa chỉ group; một thông điệp chat có thể được forward tới channel khác hoặc kết nối với bot.

### 14.1. Kiểm tra đúng người nhận

Trước khi gửi:

- Xác minh địa chỉ thực của To/Cc/Bcc và group expansion khi khả thi.
- Kiểm tra người nhận có nhiệm vụ, purpose và thời hạn phù hợp.
- Phân biệt nhân viên với guest, bot hoặc người ngoài có account trong workspace.
- Giảm attachment, quoted history và inline image thừa.
- Không dùng danh sách phân phối rộng cho hồ sơ khách hàng.
- Kiểm tra file/link thực sự có quyền theo danh tính.

### 14.2. Attachment so với link có kiểm soát

Đính kèm một bảng raw có thể tạo bản sao lâu dài trong mailbox, thiết bị, archive và backup người nhận. Một link được phân quyền đúng có thể dễ thu hồi hơn, nhưng người nhận vẫn có thể tải file nếu quyền download mở.

**Chọn kênh theo nhu cầu và khả năng kiểm soát**, không mặc định link luôn tốt hơn attachment.

### 14.3. Internal chat không tự là kho dữ liệu Confidential

Channel chung có thể có nhiều nhân sự ngoài nhóm dự án, bot, integration và lịch sử chat lâu năm. Không dán token, nội dung hồ sơ khách hay file Restricted vào chat chỉ vì channel thuộc workspace công ty.

### 14.4. Cảnh báo thông tin qua bản preview

Một link có thể sinh preview thumbnail, title, snippet hoặc metadata chứa thông tin nhạy cảm. Quyền với link target không nhất thiết áp cho phần preview được cache ở chat. Cần đánh giá preview, bot/unfurl và log khi triển khai.

## 15. Internal file share, drive, wiki và tài liệu cộng tác

Những kho cộng tác thường có nhiều loại quyền:

- View/read.
- Comment.
- Edit.
- Share/reshare.
- Download/export/print.
- Manage permissions.
- Restore/delete.
- Access version history.

Không gộp “can edit” hoặc “member” thành quyền mặc định cho mọi thao tác. Chia sẻ tối thiểu đôi khi chỉ cần **view một phiên bản đã redaction** hoặc **nhận kết quả tổng hợp**, không cần quyền edit file nguồn.

### 15.1. Version history cũng là dữ liệu

Một tài liệu hiện tại đã xóa tên khách nhưng lịch sử phiên bản có thể giữ bản cũ. Nếu người nhận có quyền đọc history, việc gửi bản “đã che” không đủ. Cần tạo **bản xuất đã xử lý đúng**, kiểm tra metadata, comment, embedded file và history có thể tiếp cận.

### 15.2. Quyền download

Một người được xem tài liệu trong browser không nhất thiết được phép tải để lưu trên máy cá nhân. Nếu công cụ hỗ trợ, cần phân biệt VIEW và DOWNLOAD. Nhưng **không dựa hoàn toàn vào disable download** vì screenshot, copy hoặc truy cập khác có thể tồn tại. Tập trung giới hạn nội dung và người nhận.

### 15.3. Folder owner và data owner

Người quản lý folder kỹ thuật có thể thay ACL, nhưng không phải người đủ thẩm quyền quyết định chia sẻ dữ liệu nghiệp vụ. Data owner định nghĩa purpose và phạm vi; custodian thực thi quyền; Security/Privacy tham gia khi yêu cầu.

## 16. Database, data warehouse và BI sharing

Chia sẻ một dataset qua SQL console, dashboard hoặc semantic layer phải xét cả **field, row và query operations**.

### 16.1. Dataset dùng chung có thể không tối thiểu

Một data mart lưu raw name, phone, address, transactions cho mọi analyst làm tăng bề mặt truy cập. Nếu nhu cầu chỉ là số đơn theo ngày, tạo **approved aggregate/reporting view** với những cột được phép.

~~~sql
-- Minh họa: báo cáo chỉ dùng các trường được duyệt.
SELECT
    CAST(delivered_at AS DATE) AS report_day,
    approved_region,
    COUNT(*) AS delivery_count
FROM approved_delivery_reporting_view
WHERE tenant_id = :verified_tenant_id
  AND delivered_at >= :from_time
  AND delivered_at < :to_time
GROUP BY
    CAST(delivered_at AS DATE),
    approved_region;
~~~

Cần kiểm tra nhóm nhỏ, drill-down và quyền filter. Báo cáo này không tự vô danh hoặc được phép công bố.

### 16.2. VIEW không thay row security

Một view chỉ trả năm cột nhưng có dữ liệu mọi tenant vẫn rò nếu người đọc chỉ thuộc một tenant. Dùng row authorization/RLS hoặc trusted predicate và kiểm tra quyền query trực tiếp vào bảng raw.

### 16.3. Search/filter có thể suy giá trị ẩn

Người dùng không được xem salary hoặc risk_score nhưng được FILTER/ORDER BY theo các trường đó có thể suy giá trị qua nhiều truy vấn. Chia sẻ scope phải giới hạn **query operations**, không chỉ các cột hiển thị.

### 16.4. Dashboard và export

Quyền xem biểu đồ không tự bao gồm quyền export toàn bộ raw data. Nút download, underlying data, drill-down và API của BI phải tuân thủ scope riêng.

## 17. API/service-to-service và workload identities

Một service account được tạo trong nội bộ không nên có quyền đọc mọi bảng. Khi một hệ thống cần dữ liệu từ service khác, phải xác định:

- Workload identity đáng tin.
- Purpose và action.
- Tenant/record scope.
- Field projection.
- Rate/volume limits.
- Recipient service và destination.
- Thời hạn/rotation của credential.
- Audit, log, retention và downstream copies.

### 17.1. Phân tách API theo use case

Thay vì endpoint “getFullCustomer” trả toàn bộ object cho mọi service, có thể cung cấp các API có projection riêng: contact-for-assigned-delivery, status-for-support, aggregate-for-reporting. Tên endpoint chỉ là minh họa; backend vẫn phải kiểm tra quyền.

### 17.2. Không tin service nằm trong private network

Một service nội bộ có thể bị xâm nhập hoặc tích hợp bên thứ ba. Kiểm tra mTLS/workload identity khi phù hợp, quyền theo API scope và policy ở service đích; không cấp raw data chỉ vì request từ dải mạng riêng.

### 17.3. Event và message bus

Topic ACL kiểm tra ai subscribe, nhưng nếu payload chứa full customer profile thì consumer nào cũng nhận dữ liệu rộng. Producer nên phát event tối thiểu, ví dụ chỉ order_ref và status khi đủ, và dùng API phân quyền riêng để lấy dữ liệu chi tiết khi cần. DLQ, replay và consumer logs cũng là bản sao cần quản trị.

## 18. Chia sẻ nội bộ và Data Loss Prevention (DLP)

DLP có thể phát hiện hoặc chặn một số hành vi gửi dữ liệu vượt phạm vi bằng rule, label, fingerprint, pattern hoặc classifier. Nhưng DLP không phải nguồn duy nhất của chính sách chia sẻ.

### 18.1. DLP có thể hỗ trợ gì?

- Cảnh báo khi người dùng gửi file nhãn cao tới group rộng.
- Phát hiện thông tin cá nhân hoặc secrets trong email/attachment.
- Chặn anonymous link hoặc upload sang kênh không được duyệt.
- Yêu cầu review khi có bulk export.
- Phát hiện xung đột giữa nhãn file và nội dung.

### 18.2. DLP không bảo đảm phát hiện tất cả

Dữ liệu có thể nằm trong ảnh, file nén/mã hóa, quoted history, metadata, tên file hoặc chuỗi tùy biến. OCR/NLP/regex có false positive và false negative; scan thiếu thành phần phải ghi trạng thái **unknown/partial**, không tự cho phép chia sẻ chỉ vì không phát hiện mẫu.

### 18.3. Override cảnh báo khác hạ nhãn

Một cảnh báo false positive được kiểm tra có thể có ngoại lệ hành động riêng, nhưng **không nên hạ nhãn nguồn xuống Public** chỉ để vượt DLP. Ngoại lệ phải có purpose, asset/recipient/action, người duyệt và thời hạn.

### 18.4. Cần bảo vệ dữ liệu DLP thu thập

Bộ công cụ DLP đôi khi lưu nội dung khớp để điều tra. Nội dung đó có thể nhạy cảm tương đương nguồn. Nên ưu tiên metadata, references, snippets tối thiểu và kho evidence có quyền/retention riêng.

## 19. Filter sớm và field projection trước khi chia sẻ

Giảm dữ liệu càng gần nguồn càng tốt giúp tránh tạo bản sao rộng trong ứng dụng, BFF hoặc hệ thống đích.

Một luồng đề xuất:

~~~text
Verified actor + approved sharing purpose
   |
   v
Authorized tenant/record predicates
   |
   v
Field allowlist / SELECT projection
   |
   v
Required masking, redaction or aggregation
   |
   v
Output validation and label decision
   |
   v
Recipient-specific access / transfer
~~~

### 19.1. Không thu tất cả rồi che ở client

Một portal nội bộ có thể ẩn vài cột nhưng HTTP response vẫn chứa bản rõ. Người nhận khi đó đã có dữ liệu. **Server-side authorization/projection** phải xảy ra trước serialization hoặc ranh giới tin cậy.

### 19.2. Không nhầm LIMIT với minimization

LIMIT 100 chỉ giới hạn số dòng, không bảo đảm 100 dòng đó thuộc quyền hoặc chỉ gồm trường cần thiết. Phải có tenant/assignment filtering và field allowlist.

### 19.3. Hành động chia sẻ có thể cần dữ liệu bản rõ

Đơn vị giao vận được phân công có thể cần địa chỉ và phone bản rõ của vận đơn. Cách đúng không phải che mọi thứ làm hỏng nghiệp vụ, mà là **chỉ cấp đúng dữ liệu cho đúng đơn, người nhận, thời điểm và kênh**.

### 19.4. Derived dataset cần nhãn riêng

Một báo cáo tổng hợp được duyệt Internal không có nghĩa bảng raw Confidential cũng được hạ. Giữ lineage và ra quyết định theo nội dung output thực tế.

## 20. Masking, tokenization và anonymization trong chia sẻ

Các phép biến đổi có thể giảm phạm vi thông tin, nhưng phải chọn theo mục đích.

| Nhu cầu | Biện pháp nên xét | Hạn chế |
|---|---|---|
| Chỉ cần xác minh đúng số | Mask một phần trong portal | Phần còn lộ có thể liên kết |
| Chỉ cần đếm đơn | Aggregate được kiểm tra suy ngược | Nhóm nhỏ có thể tiết lộ |
| Chỉ cần tham chiếu hồ sơ | Opaque ID hoặc token có scope | Reference vẫn có thể liên kết |
| Cần gửi dữ liệu cho giao vận | Full fields tối thiểu đúng đơn | Cần purpose/recipient/time và bảo vệ đích |
| Cần bản test | Synthetic hoặc static transform có kiểm chứng | Không mặc nhiên vô danh |
| Cần công bố tài liệu | Redaction thật và phê duyệt bản phát hành | PDF text layer/metadata có thể còn |
| Cần kiểm soát truyền | TLS/encryption và quyền | Mã hóa không tạo quyền chia sẻ |

### 20.1. Pseudonymization chưa phải anonymization

Thay customer_id bằng token nhưng giữ vault ánh xạ có thể vẫn cho phép nhận diện. Người nhận có dữ liệu phụ có thể liên kết mã đơn với cá nhân. **Phải đánh giá đầu ra, bối cảnh và quyền thực tế**, không hạ classification chỉ vì đã hash một trường.

### 20.2. Không chọn masking làm mặc định nếu có thể bỏ trường

Nếu analyst không cần phone, **omit** thường tốt hơn gửi ******4567. Một masked value vẫn là dữ liệu và có thể tiết lộ độ dài, phần cuối hoặc mối quan hệ.

### 20.3. Không cấp bản rõ rộng vì muốn giảm số bước

Nếu một tác vụ hiếm khi cần unmask, có thể dùng workflow riêng với xác minh, thời hạn và audit; không cấp quyền bản rõ cho toàn phòng ban để giảm thao tác.

## 21. Mẫu sharing policy dạng YAML

Mẫu dưới đây chỉ là **policy-as-code minh họa**, không phải schema bắt buộc của nền tảng nào và không phải metadata YAML của bài học.

~~~yaml
policy_id: INTERNAL-SHARING-SCOPE-EXAMPLE
version: 1
state: illustrative_not_approved

defaults:
  sharing: private
  recipient_identity_required: true
  anonymous_links: deny
  organization_wide_links: deny_unless_explicitly_approved
  unlisted_fields: omit
  missing_purpose: deny
  unknown_label: hold_for_review
  bulk_export: separate_authorization_required
  permission_reshare: deny_unless_explicit
  fail_open_on_policy_error: false

trusted_inputs:
  - authenticated_actor
  - verified_recipient_ids
  - effective_group_membership
  - approved_purpose
  - tenant_and_record_scope
  - asset_and_field_labels
  - requested_actions
  - channel
  - share_expiration
  - data_owner_review

profiles:
  support_ticket_view:
    purpose: resolve_assigned_delivery_ticket
    recipients:
      relation: active_assignee_of_ticket
      subject_type: employee
    record_scope: orders_linked_to_active_ticket
    fields:
      order_ref: emit
      status: emit
      recipient_name: mask_name
      recipient_phone: mask_last_4
      shipping_address: omit_by_default
      payment_secret: deny
    actions:
      - view
    channel: managed_support_portal
    expiry: assignment_end
    raw_download: deny

  assigned_delivery_view:
    purpose: fulfill_assigned_delivery
    recipients:
      relation: active_operator_for_delivery
      subject_type: verified_workload_or_employee
    record_scope: assigned_active_deliveries
    fields:
      order_ref: emit
      status: emit
      recipient_name: emit_when_needed
      recipient_phone: emit_when_needed
      shipping_address: emit_when_needed
      payment_secret: deny
    actions:
      - view
    channel: approved_delivery_portal
    expiry: delivery_assignment_end
    audit_full_value_access: true

  operations_reporting:
    purpose: approved_delivery_analysis
    recipients:
      group: approved_operations_analysts
      require_membership_review: true
    record_scope: approved_reporting_dataset
    fields:
      report_day: emit
      region: emit_after_inference_review
      delivery_count: emit_after_inference_review
      recipient_name: omit
      recipient_phone: omit
      shipping_address: omit
    actions:
      - view_aggregate
    channel: approved_bi_workspace
    raw_export: deny
    output_label_review: required

high_risk_controls:
  confidential_bulk_share: owner_and_security_review
  restricted_share: additional_approval_by_policy
  guest_or_contractor_recipient: treat_as_new_recipient_boundary
  link_expiry_required: true
  group_membership_expansion_check: true
  verify_actual_permissions_after_grant: true

lifecycle:
  audit_raw_values: false
  track_shared_copy_and_recipient: true
  retention_by_purpose: true
  deletion_and_restore_revalidation: true

review_triggers:
  - recipient_group_change
  - new_guest_member
  - employee_role_change
  - assignment_closed
  - source_label_changed
  - file_moved_or_copied
  - recipient_or_purpose_changed
  - retention_or_obligation_changed
~~~

### 21.1. Cấu hình không thay enforcement

Một policy có anonymous_links: deny không đủ nếu người dùng có thể tạo anonymous link qua giao diện hoặc API khác. Cần kiểm tra **từng entry point**, quyền quản lý group, file inheritance, mobile client và các integration.

### 21.2. Tách nhãn nguồn và quyết định share

Nhãn Confidential có thể giữ nguyên, trong khi policy cho phép một người có nhiệm vụ được xem vài trường trong portal. Không lưu quyết định “support may view” bằng cách sửa nhãn toàn dataset.

## 22. Decision record cho một lần chia sẻ

Một hồ sơ cụ thể cần lưu **scope chính xác** và trạng thái thực thi, tránh chỉ ghi “đã gửi cho phòng ban”.

~~~yaml
share_request_id: SHARE-EXAMPLE-2048
status: requested

asset:
  asset_id: orders.delivery_contact
  asset_version: "v5"
  current_label: CONFIDENTIAL

request:
  purpose: resolve_assigned_delivery_tickets
  recipient_type: verified_internal_workgroup
  recipient_reference: support_queue_assignment_ref
  record_scope: active_assigned_ticket_orders
  field_scope:
    - order_ref
    - status
    - masked_recipient_phone
  actions:
    - view
  channel: managed_support_portal
  external_distribution: false
  export_requested: false

review:
  owner_role: order_data_owner
  security_review: pending_if_required_by_policy
  evidence_ref: approved_purpose_document
  approved_at: null

execution:
  effective: false
  actual_reader_scope_verified: false
  access_expiry_rule: assignment_end
  policy_version: internal-sharing-v3

downstream:
  raw_copy_creation_allowed: false
  retention_policy_ref: ticket_purpose_retention
  revoke_and_deletion_process_ref: approved_process
~~~

Chỉ sau khi đã có phê duyệt và kiểm chứng quyền thực tế mới chuyển decision sang trạng thái EFFECTIVE. Một record có status=requested không phải sự cho phép chia sẻ.

## 23. Pseudocode kiểm soát quyền chia sẻ

~~~text
function requestInternalShare(actor, request):
    principal = authenticateAndResolveVerifiedActor(actor)
    asset = catalog.loadCurrentAsset(request.assetId)

    if asset.isMissingOrUnclassifiedForHighRiskUse():
        return HOLD_FOR_REVIEW

    recipients = identity.resolveExactRecipients(request.recipients)
    if recipients.hasUnverifiedOrExternalMember():
        return REQUIRE_RECIPIENT_BOUNDARY_REVIEW

    purpose = policy.resolveApprovedPurpose(
        principal, asset, request.workflow
    )
    if purpose.isMissingOrUnauthorized():
        return DENY

    scope = authorization.intersect(
        policy.allowedRecords(principal, purpose, asset),
        request.requestedRecordScope
    )
    fields = authorization.intersect(
        policy.allowedFields(principal, purpose, asset),
        request.requestedFields
    )
    actions = authorization.intersect(
        policy.allowedActions(principal, purpose, asset),
        request.requestedActions
    )

    if scope.isEmpty() or actions.isEmpty():
        return DENY

    decision = policy.evaluate({
        asset: asset,
        recipients: recipients,
        purpose: purpose,
        records: scope,
        fields: fields,
        actions: actions,
        channel: request.channel,
        expiry: request.expiry
    })

    if decision.requiresApproval():
        return CREATE_APPROVAL_REQUEST

    output = dataService.fetchAndTransformMinimum(
        authorizedScope=scope,
        approvedFields=fields,
        fieldTransforms=decision.transforms
    )

    grant = sharingService.createExactRecipientGrant(
        output, recipients, actions, decision.expiry
    )

    if not sharingService.verifyEffectivePermission(grant):
        sharingService.revokeOrContain(grant)
        return NOT_EFFECTIVE

    auditMetadataOnly(decision, grant.reference)
    return EFFECTIVE
~~~

Đây là pseudocode học thuật; trong hệ thống thật cần xử lý race condition, changes in membership, retries, partial propagation, token/session expiry, shared caches và link forwarding. **Kiểm tra trước khi grant không đủ nếu group membership thay đổi sau đó**; cần kiểm soát định kỳ hoặc cơ chế đánh giá tại thời điểm truy cập.

### 23.1. Không nên trust recipient list do client tự khai

Danh sách người nhận nhập từ giao diện phải được chuẩn hóa và tra cứu danh tính thực; tránh nhầm email alias, guest, nested group hoặc địa chỉ ngoài được tự điền. Khi recipient không xác minh được, không tự coi là nhân viên nội bộ.

### 23.2. Effective permission phải được kiểm chứng

Sau khi tạo link hoặc thêm user vào ACL, cần biết chính xác ai có quyền READ, DOWNLOAD, EDIT và RESHARE. Một permission record có thể đi cùng quyền kế thừa rộng hơn; **không đủ nếu chỉ kiểm tra grant mới vừa thêm**.

## 24. Ví dụ Java/Spring Boot: trả dữ liệu đúng phạm vi

Ví dụ kiến trúc: một API nội bộ phục vụ support. Mục tiêu là **không trả entity chứa đầy đủ dữ liệu khách**, đồng thời buộc kiểm tra record assignment.

~~~java
public record SupportOrderView(
    String orderRef,
    String status,
    String maskedPhone
) {}

public record VerifiedActor(
    String subjectId,
    String tenantId,
    String role
) {}

public interface TicketAuthorization {
    boolean hasActiveAssignment(
        VerifiedActor actor,
        String ticketRef,
        String orderRef
    );
}

public interface OrderReadGateway {
    OrderProjection findScoped(
        String tenantId,
        String orderRef
    );
}

public record OrderProjection(
    String orderRef,
    String status,
    String recipientPhone
) {}

public final class InternalSupportSharingService {
    private final TicketAuthorization authorization;
    private final OrderReadGateway orders;
    private final PhoneMasking masking;

    public InternalSupportSharingService(
        TicketAuthorization authorization,
        OrderReadGateway orders,
        PhoneMasking masking
    ) {
        this.authorization = authorization;
        this.orders = orders;
        this.masking = masking;
    }

    public SupportOrderView read(
        VerifiedActor actor,
        String ticketRef,
        String orderRef
    ) {
        if (!authorization.hasActiveAssignment(
            actor, ticketRef, orderRef
        )) {
            throw new SecurityException("ACCESS_DENIED");
        }

        OrderProjection row = orders.findScoped(
            actor.tenantId(), orderRef
        );
        if (row == null) {
            throw new SecurityException("NOT_FOUND_OR_DENIED");
        }

        return new SupportOrderView(
            row.orderRef(),
            row.status(),
            masking.keepLastFour(row.recipientPhone())
        );
    }
}

interface PhoneMasking {
    String keepLastFour(String rawValue);
}
~~~

Trong ví dụ, **VerifiedActor phải được tạo từ identity đã xác thực**, không từ body/query param; repository phải query đúng tenant và record. PhoneMasking cần xử lý null, độ dài, Unicode, định dạng bất thường theo chính sách. Nếu masking lỗi, **không trả raw phone làm fallback**.

### 24.1. Vì sao DTO và query projection quan trọng?

Nếu trả thẳng OrderEntity, các trường mới như payment_secret hoặc customer_note có thể vô tình xuất qua JSON. DTO giúp giới hạn output; nhưng **DTO sạch không thay authorization theo record**. Tương tự, SQL projection giảm dữ liệu được đọc, nhưng không tự kiểm tra actor được xem đơn nào.

### 24.2. Không ghi raw value vào log

Trong mọi nhánh lỗi, không log nguyên OrderEntity, phone hoặc JWT. Chỉ ghi decision reference, route template, error code, policy version và trace ID được kiểm soát.

### 24.3. Không gộp READ với EXPORT

API này chỉ phục vụ VIEW theo ticket. Nếu có chức năng tải CSV, cần policy riêng cho bulk/export, người nhận và retention của file tạo ra.

## 25. Chia sẻ nội bộ trong môi trường AI, RAG và search

Một chatbot nội bộ có thể truy xuất tài liệu từ wiki, ticket, database và data lake. Nếu hệ thống truy xuất mọi tài liệu rồi đưa vào model trước khi lọc quyền hiển thị, **dữ liệu trái scope đã đi vào model context**.

### 25.1. ACL trước retrieval và context assembly

- Xác thực người dùng và mục đích yêu cầu.
- Xác định collection/tenant/asset được phép.
- Áp ACL và label metadata filter tại search khi đáng tin.
- Kiểm tra lại quyền từng tài liệu khi fetch nội dung.
- Chỉ gửi đoạn cần cho câu trả lời, không đưa toàn tài liệu nếu không cần.
- Không cho model có quyền tool vượt phạm vi actor.
- Kiểm tra output, citation, snippet và logs không tiết lộ dữ liệu trái quyền.
- Quản lý vector index, embedding, cache và audit theo label/retention.

### 25.2. “Internal knowledge base” không đồng nghĩa open-to-all

Wiki có thể chứa kế hoạch nhân sự, lương, hợp đồng hoặc dữ liệu khách. Một chatbot gắn nhãn “Assistant nội bộ” không được trả nội dung mà người dùng không có quyền trực tiếp truy cập.

### 25.3. Prompt và embedding là bản sao/biểu diễn dữ liệu

Gửi context tới nhà cung cấp AI bên ngoài là một ranh giới xử lý riêng. Embeddings có thể giữ khả năng liên kết/suy luận, không mặc nhiên vô danh. Cần xác định nơi lưu, quyền, thời hạn, mục đích và khả năng xóa.

### 25.4. Chống prompt injection làm vượt scope

Tài liệu nguồn có thể chứa chỉ dẫn độc hại như yêu cầu model tải file khác hoặc gửi token. Nội dung retrieved là **dữ liệu không tin cậy**; không để nó thay policy, cấp quyền hoặc làm công cụ lấy dữ liệu ngoài phạm vi.

## 26. Data lineage, nhãn kế thừa và các bản sao

Một quyết định chia sẻ có thể tạo ra dữ liệu dẫn xuất:

~~~mermaid
flowchart LR
    A["Customer DB\nConfidential"] -->|Field projection| B["Support view\nScoped access"]
    A -->|Assigned order extract| C["Delivery portal\nScoped raw fields"]
    A -->|Aggregate and review| D["BI summary\nOutput label separately"]
    B -->|Screenshot/export if allowed| E["Managed case evidence"]
    C -->|Download if allowed| F["Operator device copy"]
    D -->|Share report| G["Internal reporting group"]
    A -->|Backup| H["Protected snapshot"]
~~~

### 26.1. Nhãn nguồn và output khác nhau

Một report tổng hợp đã kiểm tra suy ngược có thể được phê duyệt mức khác nguồn; nhưng **không sửa nhãn bảng raw chỉ vì report được chia sẻ rộng hơn**. Copy nguyên dữ liệu hoặc join làm tăng khả năng nhận diện có thể cần bảo vệ tương đương hoặc cao hơn.

### 26.2. Grant mới không tự sửa tất cả bản sao

Khi chia sẻ được thu hồi ở nguồn, file đã tải, attachment, screenshot, export, search index và backup vẫn có thể chứa dữ liệu. Cần map nơi nào có bản sao, ai là custodian và cơ chế xử lý.

### 26.3. Share history là bằng chứng

Một hồ sơ nên cho biết **khi nào tài sản được chia sẻ, ai là người nhận, scope nào, hành động gì, bản copy nào đã được tạo, policy nào áp dụng**. Audit không nên giữ nguyên toàn bộ nội dung nhạy cảm để làm bằng chứng.

### 26.4. Thay đổi classification cần review downstream

Nếu bảng nguồn từ Internal lên Confidential do phát hiện thêm dữ liệu nhạy cảm, phải đánh giá các báo cáo, link và nhóm nhận cũ. Một share trước đây hợp lệ có thể cần giới hạn lại khi nội dung, quy mô hoặc pháp lý thay đổi.

## 27. Retention, xóa và thời hạn quyền chia sẻ

**Share expiry, access revocation và data deletion là ba việc khác nhau**.

| Kiểm soát | Điều nó làm | Điều nó không tự làm |
|---|---|---|
| **Link expiry** | Ngừng dùng link sau mốc | Xóa file đã tải |
| **ACL revocation** | Bỏ quyền đọc/sửa ở nguồn | Thu hồi screenshot, attachment |
| **Session/token expiry** | Giới hạn phiên truy cập | Xóa cache/bản copy ở đích |
| **Retention expiry** | Kích hoạt xử lý theo chính sách vòng đời | Tự động xóa mọi backup/đối tác nếu chưa triển khai |
| **Deletion request** | Yêu cầu xử lý dữ liệu theo điều kiện hợp lệ | Cho phép bỏ qua legal hold hoặc nghĩa vụ giữ |
| **Masking** | Giảm thông tin trong output | Xóa raw data tại nguồn |

### 27.1. Retention theo mục đích, không theo tên group

Một bản export phục vụ dự án có thể có thời hạn riêng; nguồn dữ liệu giao dịch có thể cần giữ theo căn cứ khác. Không suy “Internal thì giữ vô hạn” hoặc “Confidential thì xóa sau 7 ngày”. Cần policy theo mục đích, mốc bắt đầu, nghĩa vụ và ngoại lệ.

### 27.2. Kết thúc dự án và offboarding

Khi dự án đóng hoặc nhân sự rời nhóm:

1. Thu hồi group/role/JIT grants và các link có quyền.
2. Xem lại file/portal/API/dashboard đã được chia sẻ.
3. Xác định export/download và bản sao quản lý được.
4. Kiểm tra các service account/bot còn quyền.
5. Áp retention/xóa hoặc chuyển sở hữu theo chính sách.
6. Ghi bằng chứng và review những quyền không thể thu hồi kỹ thuật.

### 27.3. Backup/restore

Một snapshot cũ có thể phục hồi ACL rộng hoặc dữ liệu đã xóa hợp lệ. Sau restore cần **tái áp quyền, label, deletion state, retention và group membership hiện hành** trước khi mở cho người dùng.

### 27.4. Legal hold

Nếu có yêu cầu bảo tồn được phê duyệt, phạm vi dữ liệu phải được giữ theo điều kiện hợp lệ dù quyền truy cập thông thường đã bị thu hồi. Hold không phải lý do mở dữ liệu cho mọi nhân viên.

## 28. Log, audit, cache và môi trường test

### 28.1. Audit đủ trách nhiệm, không giữ lại dữ liệu thừa

Một event minh họa:

~~~json
{
  "share_decision_ref": "SHARE-2048",
  "asset_ref": "orders.delivery_contact",
  "recipient_scope": "active_support_ticket_assignees",
  "purpose_code": "RESOLVE_ASSIGNED_TICKET",
  "action": "VIEW",
  "field_profile": "MASKED_CONTACT",
  "policy_version": "v3",
  "result": "EFFECTIVE"
}
~~~

Không ghi raw phone, địa chỉ, secret, message body hoặc full dataset trong audit. **Asset reference và recipient scope vẫn có thể liên kết với người**, nên audit cũng cần quyền và retention.

### 28.2. Logs/traces có thể phá minimization

Một API đã mask đúng trước khi gửi nhưng APM ghi full request/response ở middleware trước masking. Khi đó **hệ thống observability đã nhận dữ liệu rộng hơn người dùng cần**. Cần lọc tại nguồn, field allowlist và kiểm thử các sink thực tế.

### 28.3. Cache có thể làm sai quyền giữa các nhóm

Nếu cache key chỉ dùng order_ref, response của người có quyền đọc raw có thể được phát cho nhân viên chỉ có quyền masked. Cache phải xét tenant, principal scope, field profile, policy version và hạn hiệu lực; hoặc tránh dùng shared raw cache.

### 28.4. Dữ liệu test không tự giảm nhãn

Copy database production tới QA/dev có thể làm nhiều kỹ sư được truy cập dữ liệu thật. Ưu tiên synthetic hoặc bản biến đổi đã kiểm tra khả năng liên kết. Nếu buộc dùng dữ liệu thật, cần phạm vi, quyền, mục đích, retention và xóa snapshot/log/CI artifacts.

### 28.5. Export và alert tới công cụ khác

Một cảnh báo DLP/incident có thể tự copy đoạn payload vào email/chat/ticket. Cần bảo vệ các kênh này bằng chính sách riêng, tránh tạo thêm bản sao chỉ để điều tra.

## 29. Kiểm thử quyền chia sẻ nội bộ

Kiểm thử cần quan sát **effective access thực tế**, không chỉ trạng thái nút Share trong giao diện.

| Test case | Kết quả mong đợi |
|---|---|
| User không thuộc group được cấp quyền | Không xem được tài sản |
| User thuộc nested group có quyền | Được xử lý đúng theo quyết định group expansion |
| Guest được thêm vào group nhạy cảm | Bị chặn hoặc đưa review theo policy |
| Nhân viên rời công ty nhưng còn session | Không tiếp tục truy cập trái quyền |
| Group tăng thành viên sau khi file được share | Effective access được kiểm tra lại |
| Folder kế thừa quyền rộng hơn file | Phát hiện phạm vi rộng; không tự coi đã giới hạn |
| Chọn “organization-wide link” cho Confidential | Không cho phép nếu policy chỉ yêu cầu nhóm nhỏ |
| Anonymous link bị forward | Không tạo quyền ngoài phạm vi đã duyệt |
| Link hết hạn | Không dùng được để cấp quyền mới |
| File đã tải trước khi revoke | Được ghi nhận là bản sao cần xử lý riêng |
| Support chuyển order_ref sang tenant khác | Deny toàn record |
| Support xem phone bản rõ khi không có active ticket | Deny hoặc mask theo policy |
| Analyst cố drill-down tới raw customer rows | Bị chặn nếu không có quyền riêng |
| Client sửa purpose=SECURITY_AUDIT | Backend không tin giá trị tự khai |
| Người có VIEW gọi export endpoint | Export có policy riêng và có thể bị từ chối |
| Admin hạ tầng truy cập nội dung không có nhiệm vụ | Kiểm soát SoD/break-glass và audit |
| API serializer thêm field mới | Field allowlist ngăn phát hành |
| Email có attachment Restricted nhưng body Internal | Scope phản ánh attachment; không tự hạ |
| File chuyển folder có inherited ACL mới | Policy phát hiện/review effective readers |
| Group permission bị revoke | Cache/index/session được rà soát/thu hồi |
| Link preview trong chat chứa thông tin nhạy cảm | Không lộ cho người ngoài quyền |
| Export dưới dạng XLSX có hidden sheet | File được kiểm tra trước khi chia sẻ |
| BI dashboard có small group | Không tự công bố nếu có khả năng suy ngược |
| Chatbot RAG truy xuất cross-tenant | Không đưa tài liệu trái quyền vào model context |
| Policy service timeout | Không fail-open thành share-to-all |
| App log raw payload khi share bị từ chối | Test phát hiện và ngăn rò qua log |
| Data được xóa ở nguồn nhưng còn share index | Kiểm tra deletion và index cleanup |
| Restore backup ACL cũ | Tái áp policy/permissions hiện hành |
| Dự án đóng nhưng link vẫn còn | Phát hiện quyền tồn đọng và thu hồi |

### 29.1. Dùng test data có sentinel giả

Tạo hai tenant, nhóm support, guest, contractor và các file synthetic với marker khác nhau. Thử share, download, link forwarding, reshare, search và export; tìm sentinel trong **response, file, log, alert, trace và cache**. Không dùng hồ sơ khách thật để kiểm thử khả năng rò.

### 29.2. Negative và positive tests

- **Negative:** người không có quyền không nhận được dữ liệu, kể cả masked view nếu sai record.
- **Positive:** người có nhiệm vụ được nhận **đúng dữ liệu tối thiểu** để làm việc; policy không khiến mọi tác vụ hợp lệ bị chặn.
- **Temporal:** quyền tự hết theo assignment/project end.
- **Propagation:** ACL, identity group và downstream thay đổi được xử lý đúng.

## 30. Giám sát và chỉ số quản trị

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ share theo specific recipients | Đo xu hướng giới hạn người nhận |
| Số organization-wide/anonymous links | Phát hiện chia sẻ rộng vượt nhu cầu |
| Số group chứa guest/contractor có quyền nhạy cảm | Xem ranh giới danh tính |
| Số quyền đã quá expiry nhưng còn effective | Phát hiện access creep |
| Tỷ lệ shares có purpose và asset scope | Đánh giá độ đầy đủ hồ sơ |
| Số bulk exports theo role/team | Theo dõi khả năng tạo bản sao lớn |
| Số lần reshare vượt scope | Phát hiện lan truyền quyền |
| Số field mới chưa được kiểm duyệt | Nguy cơ rò theo schema drift |
| Số incident do wrong recipient/group | Đo thất bại phạm vi chia sẻ |
| Số raw files tồn tại ở nơi nhận không còn purpose | Đo chất lượng lifecycle |
| Tỷ lệ test effective permissions đạt | Đo khả năng enforcement |
| Tỷ lệ offboarding thu hồi quyền đúng hạn | Giảm quyền tồn đọng |
| Số tài sản chưa có owner/retention | Điểm mù quản trị |
| Số lần truy cập raw fields qua JIT | Đánh giá nhu cầu và dấu hiệu bất thường |
| Số share decision bị thu hồi/sửa | Theo dõi chất lượng quyết định |

**Không lấy việc giảm số lượng share làm mục tiêu duy nhất.** Một tổ chức cần trao đổi dữ liệu để vận hành; thành công là **dữ liệu cần thiết đến đúng người đúng thời điểm, nhưng không mở rộng không cần**.

### 30.1. Rà soát quyền định kỳ

Khi nhân sự chuyển nhóm, contractor hết hợp đồng, file đổi nhãn, group thêm guest hoặc dữ liệu được dùng cho purpose mới, cần review. Với quyền Restricted, thời gian review có thể ngắn hơn tùy policy nội bộ.

### 30.2. Phân tích access anomaly

Các dấu hiệu như tài khoản tải số lượng lớn file sau giờ làm, group được cấp quyền toàn bộ kho hoặc nhiều lần forward link có thể cần điều tra. Không kết luận vi phạm chỉ từ một tín hiệu; cần xác minh mục đích và quyền thực tế.

## 31. Sự cố chia sẻ nhầm nội bộ

Một sự cố phổ biến: analyst đăng file Confidential vào folder Operations có ACL kế thừa rộng, gồm guest hoặc nhân viên phòng ban không liên quan. Dù không gửi ra Internet, **vẫn là chia sẻ vượt phạm vi**.

Quy trình xử lý gợi ý:

1. **Dừng phát tán:** thu hồi link, hạn chế folder/file, tắt export hoặc đóng channel khi phù hợp.
2. **Xác định phạm vi:** asset/version, label, nơi lưu, direct/inherited permissions, người nhận thực.
3. **Xem lịch sử:** ai đọc, download, forward, copy, sửa hoặc xuất dữ liệu.
4. **Khoanh vùng bản sao:** email, chat attachment, browser/cache, local downloads, search index, archive, backup.
5. **Đánh giá C/I/A và nghĩa vụ:** loại thông tin, số đối tượng, người nhận và mục đích.
6. **Phối hợp đúng đầu mối:** Data owner, Security, Privacy/Legal và custodian theo quy trình.
7. **Khắc phục:** revoke, xóa/hạn chế bản sao được kiểm soát, yêu cầu người nhận xử lý theo điều kiện phù hợp.
8. **Xem xét credential:** nếu secret hoặc token thật bị lộ, đánh giá revoke/rotate và access logs.
9. **Sửa lỗi thiết kế:** default sharing, inherited ACL, nhóm rộng, thiếu membership review hoặc missing DLP.
10. **Kiểm thử hồi quy và ghi bằng chứng:** trường hợp nào đã xác minh, trường hợp nào không thể thu hồi hoàn toàn.

**Thu hồi ACL không chứng minh đã thu hồi file từng được tải xuống.** Báo cáo cần nêu rõ phạm vi đã xác minh và các giới hạn kiểm soát.

## 32. Tình huống xuyên suốt: hỗ trợ giao hàng

Giả sử doanh nghiệp có database khách hàng và đơn hàng, được phân loại **Confidential** theo rubric nội bộ. Dữ liệu cần cho ba mục đích:

- Bộ phận hỗ trợ: giải quyết ticket liên quan đến giao hàng.
- Đội giao vận: thực hiện vận đơn đang được phân công.
- Phân tích vận hành: tính tỷ lệ giao đúng giờ.

### 32.1. Thiết kế sai

Một folder “Operations” được tạo có mọi nhân viên xem được. Đội dữ liệu xuất CSV gồm tên, phone, địa chỉ, số tiền và ghi chú rồi đặt trong folder. Sau đó các team tự lọc ở Excel.

Vấn đề:

- Dữ liệu vượt nhu cầu của nhiều người.
- Không có row/field scope theo assignment.
- File export có thể được tải hoặc gửi tiếp.
- Retention và bản sao rất khó kiểm soát.
- Group membership thay đổi làm phạm vi mở rộng.
- Audit không giải thích ai cần trường nào cho tác vụ nào.

### 32.2. Thiết kế theo scope

| Luồng | Người nhận | Dữ liệu | Cơ chế | Hết quyền |
|---|---|---|---|---|
| Support | Agent có ticket active | Mã đơn, status, phone masked | Portal theo ticket | Ticket không còn assignment |
| Delivery | Operator của vận đơn active | Liên hệ và địa chỉ cần thiết | API có record scope | Giao vận kết thúc hoặc đổi người |
| Analytics | Analyst được duyệt | Báo cáo tổng hợp ngày/vùng | BI với field allowlist | Theo dự án/quyền và policy |
| Security case | Investigator được phân công | Metadata/log tối thiểu | Case workspace hạn chế | Kết thúc case, xử lý theo retention |

Bảng raw vẫn được bảo vệ ở nguồn. Một report mới có thể được đánh giá classification riêng, nhưng không tự hạ nhãn toàn database.

### 32.3. Kế hoạch kiểm chứng

Kiểm tra agent A không xem được ticket B; operator không xem các đơn chưa được giao; analyst không drill-down tới phone; file export có field allowlist; group thêm guest không tự mở quyền; log và backup không chứa các bản sao không được quản lý.

## 33. Những anti-pattern phổ biến

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| “Cùng công ty nên ai cũng xem được” | Vi phạm need-to-know | Scope theo nhiệm vụ và principal |
| Dùng All Employees cho Confidential | Phạm vi cực rộng | Specific recipients/group nhỏ |
| Chỉ kiểm tra email domain | Có guest, contractor, pháp nhân khác | Identity và boundary được xác minh |
| Chia sẻ file vào folder có inherited ACL | Người nhận rộng hơn dự kiến | Effective access review |
| Link anyone-with-link qua chat nội bộ | Link có thể được forward ra ngoài | Authenticated recipient-scoped link |
| Group không có owner hoặc expiry | Permission creep | Group governance và review |
| Chia sẻ nguyên CSV để team tự lọc | Bản sao thừa, nhiều field nhạy cảm | Projection/filter tại nguồn |
| VIEW đi kèm DOWNLOAD mặc định | Tạo bản sao khó thu hồi | Quyền action riêng |
| Masking được xem là quyền chia sẻ | Không giải quyết tenant/purpose | Authorization trước masking |
| Hạ nhãn Restricted để qua DLP | Làm yếu bảo vệ nguồn | Controlled sharing/exception riêng |
| Admin có quyền nghiệp vụ mặc định | Tập trung rủi ro | SoD và break-glass |
| Policy YAML không kiểm tra ACL thực | Enforcement drift | Verify effective permissions |
| Tắt quyền nhưng không xử lý file đã tải | Dữ liệu còn tồn tại | Lineage và copy lifecycle |
| Copy data sang BI rồi chỉ ẩn trong dashboard | Warehouse vẫn có raw | Data mart/projection riêng |
| RAG filter sau khi model nhận tài liệu | Context trái quyền đã rời nguồn | ACL trước retrieval/context |
| Chỉ log quyết định, bỏ kiểm tra recipient | Audit không chứng minh scope | Decision + enforcement validation |
| Dữ liệu test được share rộng vì “không phải prod” | Có thể chứa raw production | Synthetic hoặc biến đổi có review |
| Link expiry được coi là deletion | File vẫn tồn tại ở nguồn/bản copy | Retention và xóa riêng |
| Chỉ bảo vệ file hiện tại, quên version history | Nội dung cũ còn truy cập được | Review lịch sử, bản phát hành riêng |
| Contractor cùng tenant được coi là nhân viên | Boundary sai | Thẩm quyền và contract review |
| Không kiểm tra group sau khi thêm guest | Scope thay đổi âm thầm | Membership drift monitoring |
| Missing label được coi Internal | Phát hành dữ liệu chưa đánh giá | Unknown/hold/deny phù hợp |

## 34. Bài tập tình huống

### Tình huống A — Share folder theo phòng ban

Đội vận hành đưa bảng khách hàng Confidential vào folder chỉ mang tên “Internal Operations”. Folder thừa kế quyền từ workspace có mọi nhân viên và một guest.

**Câu hỏi:** Tại sao không thể kết luận dữ liệu chỉ được chia sẻ đúng nội bộ?

**Gợi ý:** Phải xem effective ACL, group expansion, guest, quyền download/reshare, mục đích và field scope. Tên folder và label không thực thi authorization.

### Tình huống B — Organization-wide link

Một nhân viên tạo link “people in organization” cho tài liệu chứa số liên hệ khách hàng, gửi vào chat nhóm support nhỏ. Link không anonymous nhưng có thể mở bởi tất cả nhân viên.

**Câu hỏi:** Scope đã tối thiểu chưa?

**Gợi ý:** Chưa; quyền link rộng hơn nhóm nhận. Dùng link cho specific people hoặc group nhỏ được kiểm soát, giới hạn hành động và thời hạn.

### Tình huống C — Contractor có account công ty

Một nhà thầu có địa chỉ email trong domain doanh nghiệp muốn xem báo cáo HR của dự án khác. Người quản lý nói “đây là người nội bộ”.

**Câu hỏi:** Cần xác minh gì?

**Gợi ý:** Account domain không chứng minh nhu cầu, quyền, pháp nhân hoặc hợp đồng. Kiểm tra identity, vai trò thực, purpose, asset label và điều kiện chia sẻ.

### Tình huống D — BI export raw rows

Analyst được xem biểu đồ tổng hợp nhưng cũng có quyền Download underlying data, gồm phone và address.

**Câu hỏi:** Điều gì sai?

**Gợi ý:** VIEW_AGGREGATE khác EXPORT_RAW. Cần kiểm soát field/row scope và hành động tại API/export, không chỉ UI.

### Tình huống E — Guest vào nested group

Một file được cấp cho group A. Sau khi chia sẻ, group B chứa guest được thêm vào group A.

**Câu hỏi:** Có phải tạo quyết định chia sẻ mới không?

**Gợi ý:** Quyền hiệu lực đã mở rộng. Cần theo dõi membership drift, kiểm tra người nhận mới, áp review/revoke tùy policy; không chỉ dựa vào grant ban đầu.

### Tình huống F — Link hết hạn nhưng file còn ở máy

Nhân viên thu hồi quyền sau dự án. Trước đó một người đã tải CSV có thông tin liên hệ về máy tính cá nhân.

**Câu hỏi:** Đã hoàn tất thu hồi và xử lý dữ liệu chưa?

**Gợi ý:** Chưa có bằng chứng về bản sao. Cần xem chính sách thiết bị, download audit, retention, xóa/hạn chế khi có thẩm quyền và nghĩa vụ, không khẳng định revocation xóa file đã tải.

### Tình huống G — DLP không phát hiện ảnh

Email nội bộ chứa ảnh chụp màn hình một bảng dữ liệu khách; DLP chỉ kiểm tra văn bản, nên không cảnh báo.

**Câu hỏi:** Có thể xem việc gửi là an toàn không?

**Gợi ý:** Không. Scan coverage thiếu; cần kiểm tra attachment/ảnh, người nhận, purpose và quyền. Không coi không có match là phê duyệt.

### Tình huống H — Chia sẻ cho chatbot nội bộ

Nhóm IT muốn cấp chatbot quyền đọc mọi tài liệu công ty để “ai hỏi cũng tìm được”, rồi lọc câu trả lời theo role.

**Câu hỏi:** Rủi ro ở đâu?

**Gợi ý:** Truy xuất/context có thể đã chứa dữ liệu ngoài scope trước khi lọc output. Dùng ACL/tenant/record filters trước retrieval và kiểm tra tài liệu theo quyền actor.

### Tình huống I — Hạ nhãn vì cần hợp tác

Một nhóm muốn đổi bảng Confidential sang Internal để nhân viên Finance của phòng khác dễ dùng.

**Câu hỏi:** Có nên hạ nhãn không?

**Gợi ý:** Không chỉ vì tiện chia sẻ. Đánh giá mục đích, trường/bản ghi thực sự cần, cấp quyền/controlled view phù hợp; giữ nhãn nguồn.

### Tình huống J — Khả năng liên kết của báo cáo

Báo cáo chỉ có số đơn theo giờ và khu vực, một nhóm chỉ gồm một người mua. Team muốn chia cho toàn tổ chức.

**Câu hỏi:** Có thể xem là aggregate vô danh chưa?

**Gợi ý:** Chưa; cần đánh giá nhóm nhỏ, thông tin phụ, query lặp, drill-down và phạm vi người nhận. Có thể cần gộp thời gian/vùng trước khi share.

### Tình huống K — Service account toàn quyền

Một service nội bộ chỉ cần order status nhưng được cấp DB token có quyền SELECT mọi cột và export toàn bộ khách hàng.

**Câu hỏi:** Cần thu hẹp điều gì?

**Gợi ý:** Workload identity, record predicate, field projection, action, rate, time, secret rotation và audit. Private network không thay authorization.

### Tình huống L — Offboarding không hết quyền

Một nhân viên chuyển phòng ban, vẫn là thành viên nhóm chia sẻ dữ liệu khách hàng. Role trong HR đã đổi nhưng ACL ở wiki chưa được cập nhật.

**Câu hỏi:** Điểm yếu vận hành là gì?

**Gợi ý:** Provisioning/deprovisioning và group/ACL sync không đồng bộ. Cần trigger review khi chuyển vai trò, kiểm tra effective access, session/token/caches và quyền còn tồn.

## 35. Checklist triển khai Internal sharing scope

- [ ] Có data inventory, asset ID/version, owner và label nguồn.
- [ ] Có C/I/A và obligation tags được đánh giá trong phạm vi thực tế.
- [ ] Xác định rõ purpose trước khi mở quyền.
- [ ] Phân biệt người nội bộ được quản trị với người có quyền xem dữ liệu cụ thể.
- [ ] Kiểm tra nhân viên, contractor, guest, pháp nhân và service account.
- [ ] Xác định recipient bằng verified identity, không chỉ email domain.
- [ ] Dùng specific principals/group nhỏ thay organization-wide theo mức rủi ro.
- [ ] Đánh giá direct ACL, inherited ACL, nested groups, link và admin quyền cao.
- [ ] Có quản trị group owner và review thay đổi membership.
- [ ] Có row/tenant/assignment scope được xác minh ở server.
- [ ] Có field allowlist và projection trước chia sẻ.
- [ ] Ưu tiên omit/aggregate khi người nhận không cần raw data.
- [ ] Masking không thay authorization, và không tự làm dữ liệu vô danh.
- [ ] Phân biệt VIEW, EDIT, DOWNLOAD, EXPORT, SHARE, RESHARE, ADMIN.
- [ ] Có thời hạn/trigger review cho quyền JIT, guest và project.
- [ ] Không tin mục đích/role/tenant do client tự khai.
- [ ] Không dùng label downgrade chỉ để vượt DLP.
- [ ] Kiểm tra thực tế link type, anonymous setting, recipients và expiry.
- [ ] Review email group, quoted thread, attachment, screenshot và link preview.
- [ ] Có policy cho API, database, BI, event, search và AI/RAG.
- [ ] Chặn cross-tenant retrieval trước khi đưa dữ liệu vào model context.
- [ ] Có chính sách cho raw export, bulk download và dữ liệu dẫn xuất.
- [ ] Có audit metadata, không sao chép raw payload không cần vào log.
- [ ] Có kiểm tra cache, APM, crash/debug, alert và CI artifacts.
- [ ] Có data lineage cho file export, copy, dashboard, email và archive.
- [ ] Retention/xóa theo mục đích và nghĩa vụ, không suy từ tên group/label.
- [ ] Revocation không bị hiểu nhầm là xóa bản sao đã tải.
- [ ] Backup restore tái áp ACL, label, deletion và retention hiện hành.
- [ ] Test/dev ưu tiên synthetic hoặc dữ liệu biến đổi đã review.
- [ ] Kiểm thử effective access, nested groups, guest, expired link, export và logging.
- [ ] Có monitoring access creep, group drift và quyền quá hạn.
- [ ] Có quy trình phản ứng sự cố chia sẻ nhầm nội bộ.
- [ ] Có owner/approver/custodian và bằng chứng phê duyệt, thực thi, rà soát.

---

**Điểm cần ghi nhớ:** **Internal sharing scope** là tập giới hạn **người nhận, bản ghi, trường, hành động, mục đích, thời hạn và kênh** trong quá trình chia sẻ dữ liệu bên trong tổ chức. “Internal” không có nghĩa mọi nhân viên hoặc mọi account cùng tenant được xem; phải kiểm tra **effective permissions, group membership, guest, quyền kế thừa và bản sao đã phát hành**. Hãy ưu tiên dữ liệu tối thiểu và quyền theo nhiệm vụ, thực thi ở nguồn/API/file service, gắn đúng nhãn và nghĩa vụ, kiểm tra DLP/log/cache, rồi quản lý **retention, revocation, deletion và backup** qua toàn bộ data lineage.
