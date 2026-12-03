# Complete mediation là gì?

## 1. Vấn đề cốt lõi: có quyền ở bước đầu chưa chắc có quyền ở bước tiếp theo

**Complete mediation** (kiểm tra quyền đầy đủ tại mọi lần truy cập) là nguyên tắc thiết kế bảo mật yêu cầu **mọi lần truy cập tới một đối tượng được bảo vệ đều phải chịu cơ chế kiểm tra thẩm quyền thích hợp**. Đây là một trong các nguyên tắc thiết kế an toàn kinh điển thường gắn với công trình của Saltzer và Schroeder. Nội dung cốt lõi có thể diễn đạt ngắn gọn:

> Mọi lần truy cập vào mọi đối tượng được bảo vệ phải được kiểm tra về quyền.

Nếu một người đã đăng nhập hoặc từng được phép xem một bản ghi, điều đó **không tự cho phép** họ đọc, sửa, xuất hoặc xóa mọi bản ghi khác, cũng không tự chứng minh quyền vẫn còn sau khi thay đổi vai trò hoặc tài nguyên.

**Ví dụ:** khách hàng A xem được đơn hàng số 101 của mình. Họ thay số ID trong URL thành 102, là đơn của khách hàng B. Nếu API chỉ kiểm tra người dùng đã đăng nhập mà không kiểm tra quyền trên **đơn 102**, một đường truy cập trái phép xuất hiện. Đây là lỗi điển hình khi một bước xác thực ban đầu bị nhầm thành quyết định cấp quyền cho mọi đối tượng.

Bài thuộc chương **Complete mediation** của module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. Chủ đề gắn với đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi để bảo vệ hệ thống, xác định ranh giới tin cậy và giảm bề mặt tấn công khi đánh giá kiến trúc trước triển khai.

Sau bài học, bạn có thể:

1. Diễn giải complete mediation và phân biệt **xác thực danh tính** với **kiểm tra quyền trên từng hành động/tài nguyên**.
2. Xác định các điểm thực thi chính sách (PEP), đường truy cập và những điểm có thể bỏ qua kiểm tra.
3. Thiết kế kiểm soát đúng chủ thể, hành động, đối tượng, tenant và ngữ cảnh ở thời điểm sử dụng.
4. Lý giải quan hệ giữa complete mediation, reference monitor, đặc quyền tối thiểu, default deny và phòng vệ chiều sâu.
5. Đánh giá cache, phiên, token, quyền tạm, tác vụ bất đồng bộ và điều kiện tranh chấp thời gian mà không tạo quyền tồn dư không kiểm soát.
6. Xây dựng test bảo mật và quyết định kiến trúc dựa trên bằng chứng truy cập thực tế.

## 2. “Mọi lần truy cập” có nghĩa gì trong thực tiễn?

Một lần truy cập là một hành động có thể tác động đến một đối tượng cần bảo vệ: xem bản ghi, cập nhật trạng thái, tải tệp, đọc secret, gửi lệnh hoàn tiền, thay chính sách, phát hành liên kết chia sẻ hoặc thực hiện thao tác quản trị.

| Thành phần trong quyết định | Ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Subject / principal** | Khách hàng, nhân viên, tài khoản workload | **Ai** đang yêu cầu? Danh tính có được xác minh không? |
| **Action** | Read, update, delete, refund, export, deploy | **Hành động nào** được yêu cầu? |
| **Object / resource** | Đơn hàng 102, tệp báo cáo, secret X, policy Y | **Đối tượng cụ thể nào** bị truy cập? |
| **Scope** | Tenant A, dự án D, bản ghi được phân công | **Phạm vi** của quyền là gì? |
| **Context** | Trạng thái đơn, thời hạn, IP nguồn, bước phê duyệt | **Điều kiện hiện tại** nào có ảnh hưởng? |
| **Policy / decision** | Permit hoặc Deny theo chính sách hợp lệ | Căn cứ nào cho phép hoặc từ chối? |
| **Enforcement** | Middleware, service guard, DB RLS, API gateway | Điểm nào thực sự **chặn** thao tác khi không có quyền? |

Một yêu cầu HTTP có thể chứa **nhiều thao tác**: mở đơn hàng, truy vấn thông tin thanh toán, tạo file export, đẩy sự kiện sang queue. Một quyết định cho phép xem đơn không tự động cho phép xuất toàn bộ dữ liệu hay gọi dịch vụ thanh toán.

Complete mediation hướng tới **mọi đường truy cập có hiệu lực**, không chỉ mọi endpoint được liệt kê trong tài liệu API. Nó bao gồm gọi nội bộ, hàng đợi, batch job, trang quản trị, kết nối WebSocket, hàm import, ứng dụng bên thứ ba và quyền truy cập dữ liệu trực tiếp.

### Phân biệt xác thực và phân quyền

- **Authentication (xác thực):** chứng minh danh tính hoặc nguồn gọi, ví dụ xác minh chữ ký token, session, chứng thư workload.
- **Authorization (phân quyền):** xác định danh tính đó có được thực hiện **hành động cụ thể trên đối tượng cụ thể**, trong điều kiện cụ thể hay không.
- **Enforcement (thực thi):** bảo đảm thao tác **không xảy ra** nếu thiếu quyết định cho phép hợp lệ.

Một người đã xác thực có thể không có quyền xóa đơn; một service account hợp lệ có thể chỉ được đọc dữ liệu của một tenant; một quản trị viên có thể cần phê duyệt độc lập trước khi thay policy production.

## 3. Reference monitor: điểm kiểm soát phải không thể bị bỏ qua

**Reference monitor** là mô hình cơ chế trung gian giám sát việc truy cập đối tượng. Trong thiết kế kinh điển, các thuộc tính mong muốn gồm:

1. **Complete mediation:** mọi lần truy cập cần bảo vệ đều đi qua bước kiểm tra.
2. **Tamper resistance:** bên không có quyền không thể sửa hoặc vô hiệu hóa cơ chế kiểm soát.
3. **Verifiability / economy:** cơ chế đủ nhỏ và rõ ràng để có thể đánh giá, kiểm tra.

Trong một ứng dụng hiện đại, không nhất thiết có đúng một chương trình duy nhất tên là reference monitor. Kiểm soát có thể được phân bố giữa API/PEP, chính sách dịch vụ, DB, IAM, cloud policy và workload. Nhưng phải có **chuỗi thực thi thực sự bao phủ mọi đường vào tài nguyên**.

| Vai trò | Nhiệm vụ | Giới hạn cần nhận thức |
| --- | --- | --- |
| **Policy Enforcement Point (PEP)** | Áp dụng quyết định: cho phép hoặc chặn hành động thực tế | Một PEP chỉ bảo vệ đường thực thi **đi qua nó** |
| **Policy Decision Point (PDP)** | Quyết định quyền dựa trên policy và các thuộc tính | Quyết định đúng không có ích nếu PEP bỏ qua |
| **Policy Information Point (PIP)** | Cung cấp thuộc tính đáng tin như tenant, role, owner, trạng thái tài nguyên | Thuộc tính do client tự khai không mặc nhiên đáng tin |
| **Policy Administration** | Quản lý chính sách, version, quy trình phê duyệt | Phải ngăn sửa policy trái quyền và áp dụng thiếu một phần |
| **Data plane / DB** | Thực hiện đọc/ghi dữ liệu, có thể thêm RLS/quyền DB | Chính sách dữ liệu không tự bảo vệ mọi hành động bên ngoài DB |

### Sơ đồ đặt điểm kiểm tra trên các đường thực thi

~~~mermaid
flowchart LR
    U[Khách hàng] -->|Yêu cầu HTTP| G[Gateway: xác thực đầu vào]
    G -->|B1| API[Order API / PEP]
    M[Ứng dụng nội bộ] -->|B2| API
    Q[Queue / background worker] -->|B3| API
    API -->|Subject, action, resource, context| PDP[PDP / chính sách]
    PDP <-->|Thuộc tính xác minh| PIP[PIP / nguồn dữ liệu]
    PDP -->|Permit hoặc không Permit| API
    API -->|Chỉ khi được phép| DB[(Orders DB)]
    API -->|Chỉ khi được phép| EXT[Payment Provider]
    ADMIN[Quản trị dữ liệu] -->|B4| DBA[DB permission / RLS]
    DBA --> DB
~~~

**B1–B4** là những đường tin cậy cần đánh giá riêng, không phải một bộ phân loại bắt buộc. Nếu background worker hoặc tài khoản DBA có thể tác động trực tiếp đến dữ liệu mà không đi qua Order API, phải có kiểm soát độc lập ở đường đó. Vẽ đúng luồng dữ liệu giúp phát hiện nơi “đã kiểm tra ở gateway” không còn đúng.

## 4. Quy tắc cốt lõi: kiểm tra đúng đối tượng tại thời điểm thực thi

Một hệ thống đơn hàng nhiều tenant có API **GET /orders/{id}**, **PATCH /orders/{id}** và **POST /orders/{id}/refund**.

| Actor | Hành động | Resource | Quyết định mẫu |
| --- | --- | --- | --- |
| Khách hàng A | Read | Đơn của A trong tenant của A | Permit nếu đúng người sở hữu và điều kiện |
| Khách hàng A | Read | Đơn của B | Deny |
| Khách hàng A | Refund | Đơn của A | Deny nếu khách không có quyền phát lệnh hoàn tiền |
| Nhân viên hỗ trợ X | Read | Hồ sơ được phân công cùng tenant | Permit trong phạm vi nhiệm vụ |
| Nhân viên hỗ trợ X | Read | Hồ sơ tenant khác | Deny dù có role support |
| Nhân viên X | Refund | Đơn đã đóng hoặc số tiền vượt hạn | Deny theo quyền/nghiệp vụ |
| Workload thông báo | Read | Thông tin tối thiểu phục vụ gửi thông báo | Permit trong phạm vi dữ liệu được phép |
| Workload thông báo | Refund | Mọi đơn | Deny |

**Phân quyền theo vai trò chưa đủ nếu tài nguyên có phạm vi**. Một role support có thể cho phép xử lý khiếu nại, nhưng không cho đọc mọi hồ sơ hoặc hoàn tiền mọi đơn. Chính sách phải lấy dữ liệu đối tượng từ **nguồn đáng tin ở server**, không chỉ từ các trường chủ thể tự khai.

Ở điểm thực thi, điều kiện an toàn có dạng khái niệm:

~~~text
MAY_EXECUTE(subject, action, resource, context) =
    subject_identity_verified
    AND resource_identity_verified
    AND current_policy_decision_is_valid_Permit
    AND request_scope_matches_resource
    AND required_conditions_and_obligations_satisfied

if NOT MAY_EXECUTE:
    do_not_perform_protected_action
~~~

Mô hình trên không có nghĩa mọi hệ thống bắt buộc gọi PDP từ xa cho mỗi dòng dữ liệu; nó có nghĩa **mỗi hành động/đối tượng được bảo vệ phải nằm trong phạm vi của một quyết định thẩm quyền hợp lệ** và không có đường bỏ qua. Cơ chế cache, token hoặc capability có thể tham gia nếu kiểm soát được phạm vi và thời hạn, như thảo luận ở phần sau.

## 5. Đặt kiểm tra quyền trước side effect

Một sai lầm nguy hiểm là truy vấn, ghi dữ liệu hoặc phát sự kiện **trước** khi kiểm tra người gọi có quyền hay không. Khi đó API có thể trả lỗi 403 nhưng hệ thống đã hoàn tiền hoặc tạo file export.

### Ví dụ giả mã sai

~~~python
def refund_handler(request, order_id, amount):
    order = orders.find(order_id)
    payments.send_refund(order_id, amount)  # Side effect xảy ra trước.

    if not authorization.can(request.user, "refund", order):
        return forbidden()
    return success()
~~~

### Hướng tiếp cận đúng

~~~python
# Mã minh họa tư duy thiết kế; tên hàm được giả định.
def refund_handler(request, order_id, amount):
    actor = authenticate_request(request)
    order = trusted_orders_repository.find(order_id)

    if actor is None or order is None:
        return deny_without_side_effect()
    if actor.tenant_id != order.tenant_id:
        return deny_without_side_effect()
    if amount <= 0:
        return deny_without_side_effect()

    try:
        decision = policy.evaluate(
            subject=actor,
            action="orders.refund",
            resource=order,
            context={"amount": amount, "state": order.state},
        )
    except (TimeoutError, ConnectionError, ValueError):
        return service_error_without_side_effect()

    if not valid_permit_for_request(decision, actor, order, amount):
        return deny_without_side_effect()

    # Tầng nghiệp vụ tiếp tục bảo đảm trạng thái, hạn mức,
    # idempotency và tính nhất quán tại thời điểm ghi.
    return execute_refund_with_transactional_guards(
        order_id, amount, actor.id
    )
~~~

**Lưu ý:** ví dụ trên chưa phải mã production. Các hàm xác minh nguồn policy, nghĩa vụ, trạng thái giao dịch, thông báo lỗi và ủy quyền xuyên hệ thống cần được triển khai theo kiến trúc. Những thao tác ghi hoặc gửi đến đối tác cần có ràng buộc chống tác động lặp, kiểm tra lại trạng thái phù hợp để hạn chế thay đổi đồng thời.

### Những gì phải được tính là side effect

- Thay đổi DB, ghi file, lưu dữ liệu, gửi lệnh tài chính.
- Đưa một message vào queue để worker sau đó thực hiện hành động.
- Tạo đường dẫn tải dữ liệu, cấp quyền share hoặc presigned URL.
- Thay policy hoặc secret, tạo session/credential mới.
- Đẩy dữ liệu nhạy cảm vào response, log, cache không được bảo vệ.

Không phải mọi thao tác đọc metadata cần phải bị chặn trước, nhưng **không được để dữ liệu nhạy cảm hoặc tác động nghiệp vụ thoát khỏi hàng rào quyền**. Chỉ trả thông tin tối thiểu theo hợp đồng API khi quyết định bị từ chối.

## 6. Những đường bỏ qua thường thấy

Một thiết kế chỉ mô tả “có kiểm tra quyền tại API” là chưa đủ nếu cùng tài nguyên còn được truy cập từ nơi khác.

| Đường | Lỗi dễ gặp | Câu hỏi kiểm tra complete mediation |
| --- | --- | --- |
| **Endpoint chi tiết** | Thay ID để đọc tài nguyên người khác | Mọi ID có kiểm tra chủ sở hữu/tenant/scope? |
| **API danh sách/tìm kiếm** | Danh sách không lọc theo quyền trên từng dòng | Query có giới hạn dữ liệu trước khi trả kết quả? |
| **API cập nhật hàng loạt** | Chỉ kiểm tra phần tử đầu hoặc một role chung | Mọi đối tượng/hành động trong batch được kiểm soát? |
| **GraphQL** | Bảo vệ root resolver nhưng để field nhạy cảm lộ ở resolver con | Các object/field nhạy cảm và đường truy vấn lồng nhau có policy? |
| **WebSocket** | Chỉ xác thực khi bắt đầu kết nối | Mỗi message/subscription có scope và quyền còn hiệu lực? |
| **Webhook** | Tin mọi request đến listener là của đối tác | Xác minh nguồn/chữ ký và quyền cho hành động nghiệp vụ? |
| **Background job** | Tin nội dung queue là đã được duyệt | Kiểm tra lại quyền hoặc bằng chứng ủy quyền còn hiệu lực khi chạy? |
| **Export/download** | API bảo vệ nhưng liên kết download public vô thời hạn | Quyền của tệp và URL chia sẻ có phạm vi, hạn, đối tượng? |
| **CDN/object storage** | Backend có quyền, bucket lại truy cập trực tiếp | Bảo vệ ở đường phân phối/tài nguyên, không chỉ UI |
| **Admin/maintenance** | Gọi DB hoặc endpoint admin ngoài API bình thường | Có IAM/DB grant, xác thực quản trị và dấu vết riêng? |
| **Service-to-service** | Thấy request “nội bộ” nên bỏ authz | Workload có danh tính riêng và scope tối thiểu? |
| **Cache** | Cache chứa response của tenant A trả cho tenant B | Khóa cache có phân biệt quyền/scope và invalidation? |

**Bảo vệ giao diện không thay thế bảo vệ dịch vụ.** Việc ẩn nút Delete hoặc Export chỉ cải thiện trải nghiệm; người gọi vẫn có thể gửi yêu cầu trực tiếp. **Bảo vệ gateway không bảo vệ tự động đường DB trực tiếp**; cần áp dụng kiểm soát nơi dữ liệu hoặc tác động cuối cùng diễn ra.

## 7. Complete mediation và các nguyên tắc thiết kế khác

| Nguyên tắc | Vai trò bổ trợ |
| --- | --- |
| **Least privilege** | Quyền cấp cho subject/workload nhỏ nhất có thể; complete mediation bảo đảm quyền ấy được kiểm tra ở mọi đường dùng |
| **Secure defaults / fail secure** | Khi không xác minh được thẩm quyền hoặc gặp lỗi, không tự chuyển thành cho phép |
| **Defense in depth** | Các lớp gateway, service, DB, network kiểm tra các nghĩa vụ độc lập; lỗi một lớp không phải dẫn tới mất toàn bộ bảo vệ |
| **Separation of duties** | Một người không được vừa đề xuất vừa tự phê duyệt thao tác nhạy cảm; mọi bước workflow phải thực thi guard |
| **Economy of mechanism** | Tập trung hóa logic chính sách để dễ review nhưng không xóa PEP cần thiết trên các đường truy cập |
| **Attack surface reduction** | Ít entry point hơn làm giảm số đường phải kiểm soát; không để các đường còn lại bypass |

**Complete mediation không đồng nghĩa với “kiểm tra đúng một lần khi đăng nhập”.** Đăng nhập xác minh danh tính, còn mỗi lần tác động lên resource phải có bằng chứng quyền đủ phạm vi và còn hiệu lực.

**Complete mediation cũng không có nghĩa bắt buộc kiểm tra trực tuyến một máy chủ cho mỗi byte dữ liệu.** Một capability hoặc phiên đã được phát hành có thể chứng minh thẩm quyền trong phạm vi được định nghĩa, miễn nó không thể bị dùng vượt scope, bị giả mạo, áp dụng cho đối tượng khác hoặc kéo dài quá thời hạn/ràng buộc thu hồi đã chấp thuận.

## 8. Cache quyết định quyền: tối ưu nhưng không làm biến mất điều kiện hiệu lực

Đánh giá quyền có thể cần truy vấn policy engine, nhóm người dùng hoặc thuộc tính tài nguyên. Để giảm độ trễ, hệ thống thường **cache quyết định Permit/Deny**. Tuy nhiên, kết quả được cache không tự nhiên đúng cho mọi yêu cầu sau đó.

**Tình huống:** một nhân viên được phép xem hồ sơ hỗ trợ lúc 09:00. Đến 09:05, nhiệm vụ chuyển sang nhân viên khác và quyền người cũ bị rút. Nếu API dùng Permit cache trong một giờ mà không kiểm soát thay đổi, người cũ có thể tiếp tục đọc hồ sơ. Dù code có chạy bước “kiểm tra cache” cho mỗi request, kết quả có thể **không còn là quyết định có hiệu lực**.

### Một quyết định cache cần được ràng buộc như thế nào?

| Yếu tố | Vì sao phải xét? | Ví dụ lỗi nếu bỏ |
| --- | --- | --- |
| Subject | Permit chỉ áp dụng cho danh tính được cấp | Nhân viên B dùng lại kết quả của A |
| Action | Read không tự bao gồm Delete hoặc Export | Cache Read được tái sử dụng cho Export |
| Resource | Phải đúng đối tượng cụ thể hoặc phạm vi cho phép | Permit cho đơn 101 bị dùng cho đơn 102 |
| Tenant / scope | Quyền có thể giới hạn theo tenant/dự án | Dữ liệu tenant khác bị lộ |
| Policy version | Chính sách mới có thể thu hẹp hoặc thu hồi quyền | Cache dùng rule cũ |
| Thuộc tính liên quan | Role, owner, status, risk context có thể thay đổi | Đơn đã đóng vẫn được hoàn |
| Validity / TTL | Giới hạn thời gian quyết định được phép tái sử dụng | Permit kéo dài vô thời hạn |
| Revocation handling | Cần cơ chế vô hiệu phù hợp yêu cầu thu hồi | Quyền đã rút vẫn dùng được |

**Quy tắc:** chỉ tái sử dụng quyết định khi các thuộc tính làm căn cứ cấp quyền vẫn đúng theo mô hình nhất quán và giới hạn thời gian đã chấp thuận. Với thao tác rủi ro cao như hoàn tiền, nâng quyền, cấp khóa hoặc xuất dữ liệu nhạy cảm, việc bắt buộc đánh giá lại gần thời điểm thực thi có thể hợp lý hơn sử dụng cache Permit cũ.

Cache Deny cũng có vấn đề về khả dụng: người vừa được cấp quyền có thể tiếp tục bị chặn. Vì vậy cần quy tắc invalidation và nhất quán cho **cả hai chiều thay đổi quyền**, trong khi rủi ro bảo mật nghiêm trọng thường nằm ở việc **Permit cũ còn hiệu lực ngoài ý muốn**.

### Kiểm tra quyền có thể được trung gian qua capability

**Capability** là bằng chứng không thể tùy tiện giả mạo, dùng để chứng minh quyền truy cập một tài nguyên/hành động nhất định; ví dụ một liên kết tải tệp đã ký, có thời hạn và phạm vi cụ thể. Điểm sử dụng capability phải **xác minh chữ ký hoặc tính hợp lệ, scope, expiry và các điều kiện** trước khi cho truy cập. Đây có thể là một cách thực hiện mediation mà không gọi PDP từ xa mỗi lần.

Nhưng capability cũng tạo đánh đổi:

- Một liên kết chia sẻ kiểu bearer có thể bị chuyển cho người khác nếu chính sách không ràng buộc đối tượng nhận.
- Khóa dùng để ký và xác minh capability phải được bảo vệ, luân chuyển và thu hồi theo thiết kế.
- Nếu cần **thu hồi ngay lập tức** trước thời hạn, cơ chế xác minh offline thuần túy thường không đủ trừ khi có đường chặn/denylist/epoch hoặc giới hạn thời gian phù hợp.
- Scope của capability phải nhỏ: đúng tài nguyên, thao tác, đối tượng nếu cần, giới hạn thời gian, phạm vi dữ liệu.

Không nên mô tả “đã ký URL” là đủ an toàn nếu URL có thể truy cập mọi tài liệu, sống quá lâu hoặc không có quy trình thu hồi tương ứng với độ nhạy tài sản.

## 9. TOCTOU: quyền hợp lệ khi kiểm tra nhưng đã thay đổi khi sử dụng

**Time-of-check to time-of-use (TOCTOU)** xảy ra khi trạng thái cần kiểm tra thay đổi giữa thời điểm kiểm tra và thời điểm thực hiện hành động.

Ví dụ:

1. API đọc đơn hàng 101 đang ở trạng thái **Paid** và người gọi có quyền hoàn tiền.
2. Trong lúc chờ kết quả từ dịch vụ khác, một yêu cầu khác đã hoàn tiền đơn này hoặc người gọi bị thu hồi quyền.
3. API đầu tiên tiếp tục thực thi bằng kết quả kiểm tra cũ và có thể hoàn tiền lần hai.

Complete mediation không có nghĩa hệ thống phân tán có thể đóng băng mọi thứ. Nó yêu cầu **xác định rõ điểm hiệu lực của quyết định** và bảo vệ bất biến cho đúng thời điểm hành động.

Những chiến lược có thể phối hợp:

- **Giao dịch và điều kiện cập nhật:** kiểm tra trạng thái và thay đổi dữ liệu trong cùng giao dịch khi cơ sở dữ liệu hỗ trợ; dùng điều kiện version/state ở câu lệnh cập nhật.
- **Optimistic concurrency:** khi phiên bản tài nguyên thay đổi, không dùng điều kiện đã kiểm tra trên bản cũ; đánh giá lại.
- **Idempotency:** cùng một yêu cầu nghiệp vụ không tạo tác động lặp do retry hoặc event duplicate.
- **Quyết định gắn vào phiên bản:** nếu subject/resource/policy bị đổi và chính sách yêu cầu, không tiếp tục dùng quyết định cũ.
- **Kiểm tra tại executor:** job bất đồng bộ cần đánh giá quyền hoặc bằng chứng ủy quyền hợp lệ ở thời điểm chạy, chứ không chỉ lúc được enqueue.
- **Quy tắc với thao tác không thể thu hồi:** xác định thời điểm cam kết, điều kiện dừng và cách đối soát/compensation nếu có sự cố.

### Ví dụ ràng buộc trạng thái tại DB

~~~sql
-- Mô tả bước bảo vệ trạng thái nghiệp vụ sau khi quyền đã được
-- kiểm tra; không phải một câu lệnh thay thế phân quyền.
UPDATE orders
SET refund_state = 'processing', version = version + 1
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND status = 'paid'
  AND refund_state = 'not_requested'
  AND version = :expected_version;
~~~

Ứng dụng chỉ tiếp tục nếu bản ghi được cập nhật đúng số lượng mong đợi và các giới hạn nghiệp vụ còn đáp ứng. **Câu lệnh trên không thay cho authorization:** giá trị tenant và order ID cần được xác định và ràng buộc từ nguồn đáng tin, người gọi phải có quyền trước khi tiến hành. Đối với lệnh thanh toán ngoài hệ thống, cần thêm cách xử lý idempotency, outbox/đối soát và chính sách khi không biết chắc lệnh đã được xử lý.

## 10. Kiểm tra mọi object trong truy cập danh sách và xử lý hàng loạt

Một API danh sách có thể trả nhiều đối tượng, vì vậy quyền cần áp dụng cho **toàn bộ tập dữ liệu trả về**, không chỉ object đầu tiên hoặc role của người gọi.

### Anti-pattern trong API list

~~~python
# SAI: người dùng support được trả tất cả đơn của mọi tenant.
def list_orders(actor):
    if "support" in actor.roles:
        return repository.all_orders()
    return forbidden()
~~~

Hướng tiếp cận an toàn hơn là lọc theo quyền ở tầng dữ liệu và kiểm soát các điều kiện còn lại:

~~~python
def list_orders(actor, query):
    if not actor or not actor.authenticated:
        return forbidden()
    scope = authorization.allowed_order_scope(actor, action="orders.read")
    if scope is None:
        return forbidden()

    # Query dùng phạm vi đáng tin từ policy, không dùng
    # tenant ID do client tự đặt để mở rộng truy vấn.
    return repository.query_orders(
        tenant_ids=scope.tenant_ids,
        permitted_order_ids=scope.order_ids,
        filters=validate_filters(query),
    )
~~~

**Giả mã chỉ minh họa.** Cần xử lý phân quyền dựa trên thuộc tính động, chia trang, kết quả phân trang, join, search, count, aggregate và policy biến đổi để không rò rỉ dữ liệu ngoài scope. Khi danh sách quá lớn, có thể dùng query ràng buộc theo policy hoặc cơ chế row-level security được thiết kế đúng thay vì tải tất cả rồi lọc ở memory.

### Truy cập hàng loạt (batch)

Với lệnh **POST /orders/bulk-delete** chứa nhiều ID, đừng chỉ kiểm tra quyền trên ID đầu. Cần một chính sách rõ ràng:

- **All-or-nothing:** chỉ thực thi khi mọi đối tượng trong tập đủ điều kiện; nếu có một đối tượng không hợp lệ, không xóa đối tượng nào.
- **Partial result được cho phép tường minh:** chỉ thực thi phần đủ quyền, trả kết quả phù hợp và không tiết lộ dữ liệu của đối tượng trái quyền.

Lựa chọn nào phù hợp phụ thuộc nghiệp vụ, tính nhất quán và nguy cơ rò rỉ. Không âm thầm xóa một phần nếu hợp đồng API hứa giao dịch nguyên tử. Dù chọn cách nào, **mỗi phần tử chịu tác động phải nằm trong phạm vi quyền hợp lệ**.

## 11. Bất đồng bộ, WebSocket, object storage: những điểm cần đánh giá lại

### Tác vụ qua hàng đợi

Một yêu cầu được cấp quyền khi **enqueue** chưa đủ chứng minh mọi hành động sau đó đều an toàn. Nếu người dùng bị rút quyền, tài nguyên đổi owner hoặc policy thay đổi trước lúc worker chạy, thiết kế cần quy tắc:

1. Lưu **principal, action, resource, scope, ngữ cảnh, request ID và thời điểm** đã được xác thực, không tin vào chuỗi tùy ý trong message.
2. Khi worker nhận job, kiểm tra provenance/cấu trúc message và quyết định có cần **re-authorize** ở thời điểm thực thi hay sử dụng một bằng chứng ủy quyền có phạm vi và thời hạn đã duyệt.
3. Nếu không xác minh được quyền trong trường hợp bắt buộc, không phát tác động nhạy cảm; ghi trạng thái cần khôi phục và cảnh báo.
4. Đảm bảo idempotency, bảo vệ trạng thái tài nguyên và không tái phát job trái quyền khi retry.

**Không có một chính sách chung cho mọi job.** Một job xuất dữ liệu khách hàng có thể cần đánh giá lại quyền sát thời điểm chạy. Một job nội bộ thực hiện nghĩa vụ đã cam kết có thể dùng một capability giao dịch do hệ thống cấp, có hạn và phạm vi rõ ràng. Cần ghi lý do, hiệu lực và điều kiện hủy theo rủi ro.

### Kết nối WebSocket và subscription

Xác thực lúc **handshake** xác định nguồn của kết nối ban đầu. Nhưng trong một kết nối kéo dài nhiều giờ, client có thể đăng ký thêm chủ đề, gửi lệnh quản trị hoặc xem dữ liệu mới. Hãy:

- Kiểm tra quyền của **từng hành động/subscribe** và đúng topic/resource.
- Định nghĩa khi nào phải kiểm tra lại đối với thông điệp/subscription còn mở, nhất là khi quyền bị thu hồi.
- Không dùng quyền đọc một kênh để mặc định cấp quyền ghi mọi kênh.
- Chấm dứt hoặc thu hẹp subscription theo giới hạn thu hồi đã công bố.

### Tệp và liên kết tải

Khi backend trả một đường dẫn tới object storage hoặc CDN, **đường phân phối cuối** cũng là điểm thực thi quyền. Nếu bucket public hoặc URL bearer quá rộng, kiểm tra ở endpoint tạo link có thể không ngăn được việc người khác dùng URL sau đó.

Hướng thiết kế có thể gồm: bucket private, proxy kiểm tra quyền mỗi lần tải hoặc URL ký ngắn hạn có scope cụ thể, chế độ ràng buộc người nhận nếu cần, kiểm soát hết hạn và thu hồi. Quyết định phụ thuộc độ nhạy tài liệu và yêu cầu chia sẻ.

## 12. Thiết kế đường từ chối và tình huống phụ thuộc bị lỗi

Một PEP phải có hành vi được xác định cho **Permit**, **Deny**, **NotApplicable**, **Indeterminate**, timeout, phản hồi không đúng schema và thiếu thuộc tính. Đây là các trạng thái khái niệm thường gặp của policy engine; sản phẩm cụ thể có thể dùng tên khác.

| Tình huống | Ý nghĩa | Có thực thi thao tác được bảo vệ không? |
| --- | --- | --- |
| Permit hợp lệ, đúng request, đúng scope | Có bằng chứng cấp quyền | Có, sau khi thỏa nghĩa vụ và điều kiện nghiệp vụ |
| Deny | Chính sách từ chối | Không |
| NotApplicable | Không có rule nào áp dụng | Không |
| Indeterminate | Không thể kết luận do lỗi hoặc thiếu dữ liệu | Không |
| PDP timeout/mất kết nối | Không có quyết định tin cậy | Không |
| Response sai schema hoặc nguồn không hợp lệ | Quyết định không thể sử dụng | Không |
| Token/session không hợp lệ hoặc bị thu hồi | Không có danh tính/quyền còn hiệu lực | Không |
| Tài nguyên không tồn tại hoặc không được xác minh | Không thể xác nhận quyền trên đối tượng | Không |

**Fail secure không buộc mọi lỗi phải trả HTTP 403.** Khi thiếu quyền, 403 có thể phù hợp; không xác thực, 401 thường phù hợp; PDP không khả dụng có thể trả 503; 404 có thể được dùng theo chính sách nhằm hạn chế tiết lộ đối tượng. Điểm bất biến là **không lộ dữ liệu hoặc thực hiện tác động trái quyền**, bất kể mã phản hồi.

Không nên viết:

~~~python
# SAI: NotApplicable, Indeterminate, None đều vượt qua.
if decision != "Deny":
    execute_protected_action()

# SAI: hỏng phân quyền biến thành cho phép.
try:
    decision = pdp.evaluate(...)
except Exception:
    decision = "Permit"
~~~

Nhánh đúng chỉ chấp nhận **Permit tường minh và đáng tin**, kiểm tra các nghĩa vụ bắt buộc, rồi mới gọi thực thi. Nếu policy/cache/secret bị lỗi, hệ thống phải báo lỗi vận hành có cấu trúc, giới hạn thông tin nhạy cảm trong log và khôi phục theo chính sách đã định.

### Không bỏ qua các nghĩa vụ đi kèm Permit

Một số policy yêu cầu thêm **MFA/step-up**, che trường dữ liệu, ghi audit, giới hạn thời gian hoặc yêu cầu phê duyệt độc lập. Nếu PEP không thực hiện được một nghĩa vụ **bắt buộc**, nó không được coi Permit đó là quyền vô điều kiện.

Đặc biệt, khi lỗi ghi audit là yếu tố bắt buộc của hành động nguy cơ cao, thiết kế phải xác định có được tiếp tục không; nếu nghĩa vụ được định nghĩa là bắt buộc để cấp quyền, hành động nhạy cảm cần dừng khi không đáp ứng được.

## 13. Quy trình rà soát kiến trúc để phát hiện thiếu mediation

Một quy trình có thể áp dụng trước khi triển khai:

1. **Liệt kê tài sản:** dữ liệu cá nhân, đơn hàng, cấu hình quyền, khóa/secret, hệ thống thanh toán, kênh quản trị và các thao tác ảnh hưởng hệ thống.
2. **Vẽ tất cả đường truy cập:** UI, API, trực tiếp service, import, webhook, batch, queue, worker, WebSocket, DB, object storage và đối tác. Đánh dấu vùng nguồn, đích và trust boundary.
3. **Ghi ma trận quyền:** principal/actor nào được thực hiện action gì trên resource/scope nào, trong điều kiện gì.
4. **Đánh dấu PEP trên từng đường:** xác định cơ chế nào có thể chặn thao tác thực tế; không chấp nhận mô tả chung chung “đã kiểm tra ở đâu đó”.
5. **Kiểm tra đầu vào của quyết định:** chủ thể xác thực, tài nguyên được nạp từ nguồn đáng tin, tenant không do client quyết định, policy/schema còn hiệu lực.
6. **Xác định độ hạt:** kiểm tra ở cấp endpoint, object, field, dòng dữ liệu, message, subscription hoặc thao tác tài chính; nếu một request gồm nhiều đối tượng, phải bao phủ tất cả.
7. **Phân tích thời gian và bộ nhớ đệm:** token, phiên, cache quyết định, link chia sẻ, quyền tạm, ủy quyền, batch job; nêu rõ điều kiện dùng lại và thu hồi.
8. **Kiểm tra luồng lỗi:** timeout, thiếu thuộc tính, policy chưa nạp, cache cũ, race condition, sự kiện lặp, dữ liệu đổi tenant và workflow hết hạn.
9. **Kiểm thử cả tác động:** ngoài HTTP response còn cần kiểm tra trạng thái DB, sự kiện queue, lệnh ra hệ thống ngoài, tệp export và dữ liệu có thể tải.
10. **Ghi ADR và rủi ro tồn dư:** lý do lựa chọn, điều kiện nghiệm thu, giới hạn hiệu lực thu hồi, người chịu trách nhiệm và kế hoạch quan sát.

### Cách xây một bảng mediation coverage

| Đường truy cập | Tài nguyên/hành động | Điểm thực thi quyền | Kiểm tra phạm vi | Failure behavior | Bằng chứng |
| --- | --- | --- | --- | --- | --- |
| Browser → Orders API | Read một đơn | Service/API PEP | Owner, tenant, trạng thái phù hợp | Không có Permit → không trả đơn | Test đúng owner/cross-tenant |
| Browser → List API | Read danh sách | Query scope/DB policy | Mọi dòng và field nhạy cảm | Scope thiếu → không trả tập rộng | Test danh sách phân trang, search |
| Support → Refund API | Refund đơn | Service PEP + giao dịch | Role, tenant, hạn mức, state | PDP lỗi → không phát lệnh | Test vượt hạn, timeout, DB/Payment |
| Webhook → Worker | Thay trạng thái thanh toán | Receiver + worker | Nguồn, chữ ký, event/order | Xác minh lỗi → không đổi trạng thái | Event giả, lặp, sai scope |
| Queue → Export worker | Export hồ sơ | Worker/executor PEP | User/workload, phạm vi, hiệu lực | Quyền không còn → không xuất | Test job chờ sau thu hồi |
| Link → Object storage | Download tệp | Storage/proxy/capability | Đúng tệp, người nhận, hạn | Link sai/hết hạn → không trả | Test URL sửa ID, hết hạn |
| Operator → DB | Chỉnh dữ liệu | DB IAM/role + quy trình | Bảng, tenant, thao tác | Thiếu quyền → không ghi | Test tài khoản giới hạn |

Một ô **PEP trống** hoặc **bằng chứng chưa xác minh** trong bảng là đầu mối cho review, không phải lý do tự động ghi “đạt”. Nêu các đường chưa biết hoặc chưa có quyền thử nghiệm; phân công owner và thời điểm giải quyết.

### Từ coverage tới phát hiện bypass

Hãy hỏi đối với mỗi tài nguyên: “Có đường nào để chủ thể gây ra hành động mà **không đi qua điểm thực thi này** không?” Ví dụ:

- API có kiểm tra quyền nhưng bucket lưu file export đang public.
- Gateway có middleware nhưng một đường internal URL gọi thẳng service.
- Service kiểm tra quyền ở controller nhưng một job chạy thẳng repository.
- UI vô hiệu nút Export nhưng GraphQL resolver vẫn cung cấp field dữ liệu nhạy cảm.
- Quyền trên đơn được kiểm tra nhưng một endpoint download hóa đơn dùng object ID không ràng buộc tenant.

Với mỗi bypass phát hiện, cần đặt kiểm tra quyền tại đường đó, đóng đường không cần thiết hoặc chuyển quyền kiểm soát vào điểm chung mà **mọi đường còn lại bắt buộc phải đi qua**.

## 14. Ma trận kiểm thử Complete mediation

Để chứng minh các điểm kiểm tra bảo vệ được mục tiêu, kiểm thử cả luồng cho phép hợp lệ, truy cập trái quyền, dữ liệu thay đổi, lỗi hạ tầng và đường đi thay thế.

| Mã | Tình huống | Điều phải chứng minh |
| --- | --- | --- |
| C01 | Người dùng đọc đơn của mình, đúng tenant | Trả đúng dữ liệu theo phạm vi được duyệt |
| C02 | Người dùng đổi ID sang đơn của người khác | Không trả dữ liệu đơn kia |
| C03 | Đúng role nhưng không có assignment trên đơn | Không cấp quyền chỉ từ role chung |
| C04 | Người chưa đăng nhập gọi API chi tiết | Không truy cập được đối tượng bảo vệ |
| C05 | Token sai chữ ký, issuer, audience hoặc hết hạn | Không cấp quyền dựa trên claim không hợp lệ |
| C06 | Người dùng đọc danh sách đơn | Mọi dòng/field trong danh sách thuộc scope của người gọi |
| C07 | Phân trang, tìm kiếm, count hoặc aggregate | Không lộ thông tin ngoài phạm vi trong biến thể truy vấn |
| C08 | Batch request gồm một object hợp lệ và một object khác tenant | Không xử lý object trái quyền; hành vi partial/atomic đúng hợp đồng |
| C09 | API update/refund bị gọi trực tiếp qua URL nội bộ | Không bypass kiểm tra ở service |
| C10 | Gọi endpoint quản trị bằng tài khoản support | Không được thực hiện thao tác admin |
| C11 | PDP timeout/mất kết nối | Không có tác động bảo vệ; có lỗi vận hành phù hợp |
| C12 | PDP trả NotApplicable, Indeterminate, phản hồi sai schema | Không suy diễn thành Permit |
| C13 | Decision cache của người A được gắn nhầm người B | Không tái sử dụng quyết định sai subject/scope |
| C14 | Quyền bị thu hồi trong khi access token/cache còn tồn tại | Đáp ứng giới hạn thu hồi đã thiết kế; không tuyên bố tức thì nếu cơ chế không hỗ trợ |
| C15 | Resource đổi tenant/owner sau bước đánh giá | Quyết định cũ không cho truy cập ngoài scope mới |
| C16 | Hai lệnh refund đồng thời trên một đơn | Bất biến trạng thái/giới hạn và idempotency được giữ |
| C17 | Job xuất dữ liệu chạy sau khi quyền người tạo đã bị thu hồi | Không xuất trái quyền theo mô hình ủy quyền đã chọn |
| C18 | Queue gửi lặp một event | Không tạo tác động trùng ngoài chính sách |
| C19 | WebSocket đã mở, client đăng ký topic tenant khác | Kiểm tra quyền trên subscription/message, không chỉ handshake |
| C20 | URL tải tệp bị sửa resource ID hoặc hết hạn | Không trả tệp ngoài scope/expiry |
| C21 | Tệp export còn trên object storage sau khi thu hồi quyền | Cơ chế download/thu hồi tuân theo giới hạn đã duyệt |
| C22 | Người dùng chỉ truy cập được UI nhưng gọi API Export trực tiếp | API vẫn kiểm tra quyền, không chỉ ẩn nút |
| C23 | Workload không có DB grant cần thiết | DB từ chối đường truy cập ngoài vai trò |
| C24 | Request được từ chối sau khi một phần pipeline đã chạy | Không có side effect trái quyền ở DB, queue hoặc đối tác |
| C25 | Policy trả Permit nhưng nghĩa vụ MFA/che dữ liệu chưa thỏa | PEP không thực hiện quyền vượt điều kiện |
| C26 | Thêm API hoặc field GraphQL mới chưa có policy | Mặc định từ chối hoặc không trả field nhạy cảm |
| C27 | Cấu hình tenant hoặc policy bị thiếu lúc khởi động | Route bảo vệ không báo sẵn sàng ở trạng thái thiếu kiểm soát |
| C28 | Người dùng có quyền đọc nhưng gọi Delete/Export | Kiểm tra đúng action, không tái sử dụng Permit đọc |

**Không chỉ đối chiếu HTTP 401/403/503.** Khi kiểm thử Refund, cần xác minh số lệnh đã gọi hệ thống thanh toán, trạng thái đơn và event; khi kiểm thử Export, cần xác minh không có tệp hoặc liên kết có thể tải; khi kiểm thử API Read, cần xác minh không có field, count hay lỗi tiết lộ dữ liệu.

### Kiểm thử trực tiếp và kiểm thử tích hợp

Unit test của hàm **authorize** giúp xác minh quy tắc policy. Integration test cần chứng minh **mọi đường thực thi thật gọi tới guard**. Ngoài test endpoint, có thể kiểm tra đường repository, worker, listener, GraphQL resolver, tài khoản DB và object storage. Với hệ thống phân tán, fault injection nên thử timeout, phản hồi lặp, thay đổi quyền khi job chờ và xung đột trạng thái.

Không suy ra “tất cả đường đã được bảo vệ” chỉ từ một tập test hữu hạn. Kết hợp review sơ đồ kiến trúc, kiểm kê entry point, kiểm tra cấu hình triển khai và quan sát production phù hợp.

## 15. Bài thực hành: tìm chỗ thiếu complete mediation trong hệ thống đơn hàng

### Bối cảnh

Một nền tảng thương mại điện tử đa tenant có các thành phần:

- Web app đăng nhập bằng IdP, gọi gateway public.
- Gateway xác thực token và kiểm tra một số role chung.
- Orders API cung cấp đọc đơn, xem danh sách, hủy và hoàn tiền.
- Worker nhận event từ queue để xuất báo cáo và cập nhật trạng thái.
- Report service tạo tệp trên object storage rồi trả URL.
- Admin portal có API đổi chính sách phân quyền và cấu hình production.
- Database có tài khoản ứng dụng được cấp quyền rộng để “đỡ lỗi triển khai”.

Trong một đợt review, nhóm phát hiện:

1. API chi tiết kiểm tra tenant, nhưng API danh sách chỉ kiểm tra người dùng đã đăng nhập.
2. Worker tin mọi message từ queue là đã được cấp quyền ở thời điểm tạo.
3. Một file export được tải qua URL public dài hạn.
4. Admin API có thể gọi trực tiếp trong mạng nội bộ, bỏ qua bước phê duyệt ở portal.
5. Cache Permit có thời hạn dài, chưa có cơ chế invalidation khi thu hồi role.
6. Khi policy service timeout, một nhánh xử lý trả Permit để “giữ dịch vụ”.
7. Một tài khoản DB chung có thể sửa bảng của mọi tenant.

### Yêu cầu thực hiện

1. **Vẽ sơ đồ ranh giới tin cậy:** client/gateway/API, queue/worker, report/object storage, admin và DB; phân biệt đường trực tiếp và gián tiếp.
2. **Xây bảng Subject–Action–Resource–Context:** nêu quyền dự kiến cho khách hàng, support, admin, workload và đối tác.
3. **Lập mediation coverage:** với mỗi đường, ghi PEP, policy, nguồn thuộc tính, điều kiện thất bại, tài sản và bằng chứng.
4. **Định nghĩa bất biến:** tối thiểu sáu điều về tenant, action, trạng thái, quyền còn hiệu lực, thực thi job, tệp export và hành động quản trị.
5. **Đề xuất cải tiến:** bổ sung lọc theo scope ở API danh sách, kiểm tra quyền/bằng chứng của worker, download có scope, guard trên Admin API, cache invalidation và quyền DB tối thiểu.
6. **Thiết kế lỗi an toàn:** thay nhánh timeout→Permit bằng không cho thao tác; xác định mã lỗi và tín hiệu giám sát phù hợp.
7. **Xử lý thời gian:** giải thích cách tránh dùng Permit sau thu hồi và cách xử lý job đang chờ khi người dùng mất quyền.
8. **Viết ít nhất mười ca kiểm thử:** phải có cross-tenant list, direct Admin API, token cũ, worker queue, URL hết hạn, PDP timeout và DB grant.
9. **Đánh giá đánh đổi:** chi phí kiểm tra quyền theo object, caching, policy engine dùng chung, latency, điểm lỗi tập trung và độ phức tạp vận hành.
10. **Viết ADR:** ghi quyết định kiến trúc, rủi ro tồn dư và điều kiện phát hành.

### Mẫu bảng đầu ra

| Đường | Rủi ro trước cải tiến | Điều kiện mediation cần có | Cách kiểm chứng |
| --- | --- | --- | --- |
| Orders list | Trả đơn cross-tenant | Lọc/query theo quyền trên mọi dòng/field | Kết quả phân trang không chứa đơn của tenant khác |
| Queue → Export worker | Dùng quyền cũ hoặc message giả | Quyền/bằng chứng scope còn hiệu lực khi chạy | Không tạo file khi thiếu quyền |
| URL → Object storage | Bất kỳ ai có URL có thể tải vô thời hạn | URL ký đúng tệp, hết hạn/thu hồi hoặc proxy kiểm tra quyền | URL sai/hết hạn không trả dữ liệu |
| Internal → Admin API | Bỏ qua quy trình phê duyệt | Check role, workflow, policy tại API/executor | Không thể deploy policy chưa duyệt |
| API → DB | Quyền DB quá rộng | DB grant theo workload, kiểm soát tenant phù hợp | Workload trái quyền bị DB từ chối |
| API → PDP | Timeout bị chuyển thành Permit | Chỉ Permit hợp lệ mới thực thi | Không ghi/sửa khi PDP không sẵn sàng |

**Tiêu chí đạt:** các đường tới tài sản nhạy cảm được liệt kê và có điểm chặn phù hợp; không có đường sử dụng token/cache/job cũ vượt cam kết; khi lỗi phụ thuộc không thực hiện hành động trái quyền; các luồng được cho phép vẫn chạy bình thường.

## 16. Mẫu quyết định kiến trúc (ADR)

~~~text
ADR-SEC-MEDIATION-01 — Kiểm tra quyền cho mọi đường truy cập đơn hàng

Bối cảnh:
  Gateway xác thực nhưng các API, worker và URL tải có đường bypass.
Tài sản:
  Đơn hàng nhiều tenant, dữ liệu khách hàng, quyền admin, tiền hoàn.
Ranh giới:
  Client -> Gateway; Gateway -> API; Queue -> Worker;
  API -> DB/Payment; Client -> Object storage; Admin -> Policy.
Bất biến:
  Không đọc/sửa/xuất ngoài scope; không có side effect thiếu quyền;
  chỉ Permit hợp lệ được thực thi; quyền thu hồi theo thời hạn đã duyệt.
Phương án:
  A. Giữ kiểm soát chỉ tại gateway.
  B. Đặt PEP tại điểm thực thi nghiệp vụ và bảo vệ từng đường riêng.
  C. Tập trung policy dùng chung, giữ PEP trên các boundary bắt buộc.
Quyết định:
  Chọn C; Orders API kiểm tra subject/action/resource/context.
  API list áp dụng scope cho toàn bộ tập kết quả.
  Worker xác minh quyền/bằng chứng tại lúc chạy theo chính sách.
  Object storage sử dụng phạm vi và hiệu lực tải được kiểm soát.
  Admin executor xác minh workflow trước khi đổi policy.
  DB grant chỉ cho phép quyền cần thiết theo workload.
  Lỗi policy hoặc thiếu thuộc tính => không cấp quyền.
Đánh đổi:
  Tăng chi phí kiểm tra và quản lý hiệu lực token/cache;
  policy dùng chung có thể tạo dependency tập trung.
Rủi ro còn lại:
  Propagation delay của thu hồi; job đang thực thi; dữ liệu đã tải;
  lỗi logic policy và khả năng còn đường chưa được kiểm kê.
Bằng chứng:
  Coverage matrix, test C01-C28, review route/queue/storage/DB;
  log quyết định và xác minh không có side effect trái quyền.
Chủ sở hữu:
  Chủ dịch vụ, nhóm IAM/Security, dữ liệu và vận hành.
Điều kiện phát hành:
  Mọi đường nhạy cảm trong phạm vi có PEP kiểm chứng được;
  test âm, test lỗi và test tác động nghiệp vụ đều đạt.
~~~

ADR không thể thay thế kiểm tra trên triển khai thực tế. Các mốc đo về độ trễ kiểm tra quyền, hiệu lực thu hồi và quyền dữ liệu phải được điền theo yêu cầu của hệ thống đang vận hành, không lấy số ví dụ làm cam kết.

## 17. Checklist và câu hỏi tự đánh giá

### Checklist rà soát trước triển khai

- [ ] Đã lập danh mục đối tượng nhạy cảm, các thao tác cần bảo vệ và mọi đường truy cập thực tế.
- [ ] Có sơ đồ trust boundary cho HTTP, nội bộ, queue/worker, quản trị, tệp và dữ liệu.
- [ ] Mỗi đường thực thi có PEP hoặc cơ chế kiểm soát tương đương không thể tùy tiện bỏ qua.
- [ ] Danh tính, action, resource, tenant/scope, context được xác định từ nguồn đáng tin.
- [ ] Phân quyền không dừng ở xác thực đầu vào hoặc role chung khi đối tượng có phạm vi riêng.
- [ ] API list/batch, field, subscription, message và URL tải đều nằm trong phạm vi kiểm soát.
- [ ] Chỉ Permit còn hiệu lực, đúng yêu cầu và đủ nghĩa vụ bắt buộc mới cho phép hành động.
- [ ] Cache, token, capability và session có scope, thời hạn và quy tắc thu hồi được duyệt.
- [ ] Không có thay đổi DB, event, lệnh tài chính hoặc phát URL trước kiểm tra cần thiết.
- [ ] Có kiểm soát cạnh tranh dữ liệu, idempotency và kiểm tra ở thời điểm thực thi thích hợp.
- [ ] Service/workload và DB account được cấp đặc quyền tối thiểu; không tự tin cậy mạng nội bộ.
- [ ] Lỗi PDP, thiếu thuộc tính, policy sai schema hoặc timeout không tạo Permit.
- [ ] Quy trình phê duyệt nhạy cảm được kiểm tra tại executor, không chỉ tại giao diện.
- [ ] Các test âm, test đường bypass, test lỗi và đối chiếu tác động nghiệp vụ đã được thực hiện.
- [ ] Có bằng chứng coverage, log vận hành phù hợp, người chịu trách nhiệm và ADR ghi nhận rủi ro tồn dư.

### Câu hỏi tự đánh giá

1. Complete mediation nói về **mọi lần truy cập** hay chỉ lúc người dùng đăng nhập? Vì sao?
2. Một khách hàng đã được phép đọc đơn 101. Khi họ yêu cầu đơn 102, hệ thống phải kiểm tra những gì?
3. Vì sao gateway xác thực hợp lệ chưa đủ để bảo vệ DB hoặc một service có đường gọi trực tiếp?
4. Trong một API list trả 1.000 đối tượng, có bắt buộc gọi PDP 1.000 lần không? Điều gì mới là yêu cầu bảo mật thực chất?
5. Quyết định Permit cache có thể dùng lại khi nào? Những thay đổi nào làm nó không còn hợp lệ?
6. Một access token còn hạn sau khi role bị thu hồi có thể gây vấn đề gì? Hệ thống nên mô tả giới hạn thu hồi ra sao?
7. Một job xuất dữ liệu nằm trong queue hai giờ. Có thể dùng nguyên quyết định quyền khi enqueue không? Cần dựa vào yếu tố nào?
8. Vì sao bảo vệ endpoint tạo URL chưa chắc đã bảo vệ thao tác tải file trực tiếp từ object storage?
9. TOCTOU biểu hiện thế nào trong nghiệp vụ hoàn tiền? Tầng nghiệp vụ và DB có thể dùng những cách nào để giảm nguy cơ?
10. Nếu PDP timeout hoặc trả Indeterminate, tại sao điều kiện “decision khác Deny” nguy hiểm?
11. Khi HTTP trả 403, cần kiểm tra thêm những gì để chứng minh không có tác động nghiệp vụ trái phép?
12. Complete mediation liên hệ với đặc quyền tối thiểu và phòng vệ chiều sâu ra sao?

**Ghi nhớ:** **complete mediation không phải một hàm authorize gọi ở đầu quy trình**, mà là một thuộc tính của toàn bộ kiến trúc: **không có đường truy cập tới tài nguyên được bảo vệ có thể đi vòng qua kiểm tra thẩm quyền còn hiệu lực**. Hãy kiểm tra đúng người, hành động, đối tượng, ngữ cảnh và thời điểm; xử lý lỗi theo hướng từ chối, giữ các bất biến nghiệp vụ và xác minh bằng chứng trên mọi đường thực thi.
