# Đặt security objective cho từng thành phần

## 1. Vì sao cần mục tiêu bảo mật ở cấp thành phần?

Trong **Security by design**, bảo mật là một yêu cầu được đưa vào quyết định kiến trúc ngay từ đầu. Tuy nhiên, câu “hệ thống phải an toàn” quá chung để chỉ dẫn cách thiết kế hoặc kiểm thử. Một hệ thống có nhiều thành phần với tài sản, quyền hạn, điểm vào và kiểu lỗi khác nhau: giao diện người dùng, API Gateway, dịch vụ định danh, dịch vụ nghiệp vụ, cơ sở dữ liệu, hàng đợi, worker và hệ thống giám sát. Mỗi thành phần cần biết rõ **điều kiện an toàn nào nó chịu trách nhiệm duy trì**.

**Security objective (mục tiêu bảo mật)** là phát biểu về kết quả bảo vệ cần đạt được trước một rủi ro xác định. Mục tiêu tốt cho biết:

- **Bảo vệ cái gì:** dữ liệu, tác vụ, bí mật, tính sẵn sàng hoặc khả năng truy vết.
- **Chống lại tình huống nào:** truy cập trái quyền, sửa dữ liệu, giả mạo, lạm dụng, mất dịch vụ, rò rỉ qua log, v.v.
- **Tại ranh giới nào:** trước và sau khi dữ liệu hoặc quyền điều khiển đi qua thành phần.
- **Đạt đến mức nào và kiểm chứng bằng gì:** điều kiện chấp nhận, phép thử, quan sát vận hành.
- **Ai chịu trách nhiệm:** nhóm sở hữu thành phần, kể cả khi một biện pháp bảo vệ do nền tảng dùng chung cung cấp.

Ví dụ, “API phải bảo mật” không xác định được hành vi phải kiểm thử. Một mục tiêu có thể xác minh là: *Mọi yêu cầu đọc đơn hàng phải được kiểm tra quyền trên chính đơn hàng đó; người dùng thuộc tenant A không thể nhận dữ liệu đơn hàng của tenant B, kể cả khi biết định danh đơn hàng.* Mục tiêu này dẫn trực tiếp đến thiết kế kiểm soát truy cập và phép thử âm tính.

Cần phân biệt ba cấp độ:

| Cấp độ | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Yêu cầu bảo mật của hệ thống** | Toàn hệ thống phải bảo đảm điều gì? | Không khách hàng nào đọc được đơn hàng của khách hàng khác. |
| **Security objective của thành phần** | Thành phần nào phải giữ điều kiện nào để đáp ứng yêu cầu? | Order API kiểm tra tenant và quyền trên từng đơn hàng trước khi trả dữ liệu. |
| **Security control (biện pháp kiểm soát)** | Cơ chế kỹ thuật nào hiện thực hóa mục tiêu? | Xác thực phiên, truy vấn ràng buộc `tenant_id`, kiểm tra chính sách, phép thử tích hợp. |

Một control có thể hỗ trợ nhiều objective; một objective quan trọng thường cần nhiều control độc lập. Có TLS không đồng nghĩa với có phân quyền đối tượng; có mã hóa ổ đĩa không ngăn được một API đã được cấp quyền đọc sai dữ liệu.

## 2. Bắt đầu bằng tài sản và ranh giới tin cậy

Trước khi gán mục tiêu, hãy vẽ đường đi của dữ liệu và xác định **trust boundary**: nơi dữ liệu hoặc lệnh chuyển từ miền có giả định tin cậy này sang miền khác. Ranh giới có thể nằm giữa Internet và API, giữa hai microservice, giữa ứng dụng và cơ sở dữ liệu, hoặc giữa worker nội bộ và dịch vụ bên thứ ba. Lưu lượng nội bộ vẫn cần được kiểm chứng; “ở cùng mạng” không đủ để tin cậy.

Ví dụ kiến trúc giản lược cho dịch vụ đặt hàng đa tenant:

```mermaid
flowchart LR
    U["Người dùng / trình duyệt"]
    subgraph Edge["Ranh giới Internet"]
        G["API Gateway"]
    end
    subgraph Internal["Ranh giới dịch vụ nội bộ"]
        I["Identity Service"]
        O["Order API"]
        D[("Orders DB")]
        Q[("Event Queue")]
        W["Payment Worker"]
        L[("Audit Logs")]
    end
    P["Đối tác thanh toán"]

    U --> G
    G --> I
    G --> O
    O --> D
    O --> Q
    Q --> W
    W --> P
    I --> L
    O --> L
    W --> L
```

Sơ đồ thể hiện các đường trao đổi thông tin, **không** có nghĩa một mũi tên tự động cấp quyền tin cậy. Ví dụ: Gateway đã xác thực danh tính vẫn không thay Order API quyết định người đó có quyền đọc *đơn hàng cụ thể* hay không; thông điệp đến từ hàng đợi vẫn có thể bị gửi lặp hoặc mang dữ liệu không hợp lệ.

Với mỗi thành phần, ghi lại tối thiểu:

1. **Vai trò và tài sản:** thành phần xử lý dữ liệu nào (công khai, nội bộ, cá nhân, nhạy cảm), thao tác nào có tác động tài chính hoặc vận hành.
2. **Đầu vào và đầu ra:** API, webhook, event, tệp, truy cập quản trị, bản sao lưu và log; nguồn nào có thể bị điều khiển.
3. **Danh tính và quyền:** người dùng, service account, khóa/secret, quyền truy cập tài nguyên phía sau.
4. **Giả định tin cậy và phụ thuộc:** thành phần dựa vào identity provider, DNS, KMS, hàng đợi, đối tác hay hệ thống chính sách nào.
5. **Kiểu lỗi có hậu quả:** dịch vụ xác thực không sẵn sàng, sai cấu hình, dữ liệu đến trễ, thông điệp lặp, khóa bị lộ, kho dữ liệu bị truy vấn trái quyền.

**Tài sản càng quan trọng và đặc quyền càng lớn thì yêu cầu bảo vệ, độ sâu phòng vệ và bằng chứng kiểm chứng càng phải chặt.** Không nhất thiết áp một bộ mục tiêu giống hệt nhau cho tất cả thành phần.

## 3. Chuyển rủi ro thành security objective

Cách tiếp cận thực tế là đi từ **tài sản → tình huống đe dọa → hậu quả → điều kiện phải luôn đúng → cách kiểm chứng**.

### 3.1. Tìm tình huống có ý nghĩa với thành phần

Khi rà soát kiến trúc, có thể dùng STRIDE để không bỏ sót các nhóm đe dọa phổ biến:

| Nhóm đe dọa | Câu hỏi gợi mở |
| --- | --- |
| **Spoofing — giả mạo** | Thành phần có chấp nhận nhầm danh tính người dùng, dịch vụ, webhook không? |
| **Tampering — sửa đổi** | Ai có thể thay đổi đơn hàng, số tiền, lệnh thanh toán hoặc sự kiện trên đường đi? |
| **Repudiation — chối bỏ** | Có đủ bằng chứng để xác định ai thực hiện thao tác quan trọng, khi nào và kết quả ra sao không? |
| **Information disclosure — lộ thông tin** | Dữ liệu có thể rò qua API, log, cache, thông báo lỗi, backup hay quyền DB không? |
| **Denial of service — mất khả dụng** | Lưu lượng bất thường, phụ thuộc hỏng hoặc hàng đợi nghẽn có thể làm ngừng chức năng trọng yếu không? |
| **Elevation of privilege — leo thang quyền** | Tài khoản/worker ít quyền có thể gọi hành động quản trị hay truy cập tài nguyên tenant khác không? |

STRIDE chỉ là công cụ gợi ý, không thay thế hiểu biết nghiệp vụ. Với thanh toán, còn cần xét **gọi lặp gây tính phí nhiều lần**, sai thứ tự sự kiện, thao tác hoàn tiền nhầm quyền, hoặc mất đồng bộ trạng thái khi hệ thống bên ngoài lỗi.

### 3.2. Phát biểu mục tiêu dưới dạng bất biến có thể kiểm chứng

Một mẫu hữu dụng:

> **[Trong bối cảnh/đường đi X]**, thành phần **[tên]** phải **[bảo vệ tài sản/thao tác Y]** khỏi **[rủi ro Z]**, kể cả khi **[điều kiện lỗi hợp lý]**. Thành công được xác nhận bằng **[tiêu chí đo được hoặc bài kiểm thử]**.

Ví dụ:

- **Bảo mật dữ liệu:** “Order API không được trả thông tin đơn hàng nếu danh tính đã xác thực không có quyền với đối tượng và tenant tương ứng; kiểm thử truy cập chéo tenant phải luôn bị từ chối.”
- **Toàn vẹn nghiệp vụ:** “Payment Worker không được tạo thêm giao dịch thu tiền cho cùng một yêu cầu nghiệp vụ khi sự kiện bị gửi lại; kiểm thử phát lại sự kiện phải chứng minh tính idempotent.”
- **Mặc định an toàn:** “Khi không kiểm chứng được quyền truy cập do dịch vụ chính sách lỗi, chức năng có tác động nhạy cảm phải từ chối xử lý và không tiết lộ dữ liệu.”
- **Truy vết:** “Mọi thay đổi quyền quản trị phải có audit record chứa danh tính người thực hiện, đối tượng, thời điểm, hành động và kết quả; log không chứa token hoặc secret.”
- **Khả dụng:** “Nếu Order API cần phục vụ đơn hàng liên tục, phải có SLO khả dụng và kế hoạch khôi phục được kiểm tra.” Các ngưỡng như 99,9%/tháng, RTO 4 giờ hay RPO 15 phút **chỉ là ví dụ**; cần chọn theo tác động kinh doanh và khả năng thực hiện.

Các từ như “an toàn tuyệt đối”, “mã hóa đầy đủ”, “chống mọi tấn công” không tạo thành tiêu chí chấp nhận hữu ích. Một security objective nên nói rõ hành vi quan sát được, nhưng cũng không cần biến toàn bộ chi tiết triển khai thành mục tiêu. Chẳng hạn “không có truy cập trái phép vào đơn hàng” là mục tiêu; “dùng thư viện X phiên bản Y” là một quyết định triển khai phải được đánh giá và cập nhật riêng.

## 4. Ánh xạ mục tiêu theo từng thành phần

Bảng dưới đây là **ví dụ thiết kế**, không phải checklist bắt buộc áp dụng máy móc. Mỗi dòng bắt đầu từ trách nhiệm thực tế của thành phần và có thể tách thành nhiều objective riêng khi triển khai.

| Thành phần và tài sản chính | Security objective tiêu biểu | Bằng chứng/điều kiện chấp nhận gợi ý |
| --- | --- | --- |
| **Web/mobile client**: phiên đăng nhập, dữ liệu hiển thị | Dữ liệu nhạy cảm không bị phơi bày qua giao diện, bộ nhớ trình duyệt hoặc nội dung do người dùng nhập; client không tự quyết quyền cuối cùng. | Kiểm thử XSS và hiển thị dữ liệu theo quyền; xác nhận không đưa secret phía server vào bundle/client log. |
| **API Gateway**: điểm vào từ Internet | Chỉ chuyển tiếp yêu cầu có định danh hợp lệ tới tuyến yêu cầu xác thực; giới hạn lạm dụng ở các điểm vào trọng yếu; không tạo đường đi bỏ qua kiểm soát. | Kiểm thử token thiếu/sai, tuyến chưa đăng ký, rate limit và cấu hình routing; xác nhận chính sách ở phía sau vẫn hoạt động. |
| **Identity Service**: thông tin xác thực, token | Không chấp nhận danh tính giả mạo hoặc token hết hạn/sai đối tượng nhận; chỉ cấp quyền sau quy trình kiểm chứng phù hợp mức rủi ro. | Kiểm thử chữ ký, issuer, audience, thời hạn, thay đổi vai trò; rà soát đăng nhập và thao tác đặc quyền. |
| **Order API**: đơn hàng và thao tác nghiệp vụ | Mọi truy cập đối tượng và thay đổi trạng thái phải được xác thực và phân quyền trên *tài nguyên cụ thể*, bao gồm ranh giới tenant. | Kiểm thử đọc/sửa/xóa chéo tenant, đổi định danh đối tượng, nâng quyền, chuyển trạng thái trái phép. |
| **Orders DB**: dữ liệu gốc và backup | Chỉ danh tính dịch vụ được phê duyệt có quyền tối thiểu; dữ liệu và bản sao lưu được bảo vệ khi lưu/truyền; có thể phục hồi sau sự cố. | Rà soát quyền DB, mã hóa và quản lý khóa, quyền backup; kiểm thử restore và theo dõi truy cập bất thường. |
| **Event Queue**: sự kiện và dữ liệu trung gian | Chỉ publisher/consumer được cấp quyền mới có thể truy cập đúng topic/queue; dữ liệu không bị xử lý sai do event trùng, sai định dạng hay tồn đọng. | Kiểm thử ACL, phân tách topic, schema validation, replay, retry, dead-letter và xử lý lỗi. |
| **Payment Worker**: lệnh tác động tài chính | Chỉ thực hiện nghiệp vụ đã được phép; không tính phí trùng; chỉ có quyền tối thiểu ở hệ thống thanh toán và kho dữ liệu. | Kiểm thử idempotency, phê duyệt thao tác, event bị giả/lặp, lỗi đối tác và quyền của service account. |
| **Audit/Monitoring**: dấu vết và cảnh báo | Thao tác nhạy cảm có thể truy vết mà không rò token, mật khẩu hay thông tin thanh toán; bản ghi khó bị xóa/sửa trái quyền. | Kiểm tra trường log, quyền ghi/đọc/xóa, thời gian lưu, kiểm thử cảnh báo và truy vết một giao dịch. |
| **CI/CD và cấu hình hạ tầng**: artifact, secret, quyền triển khai | Chỉ pipeline và người được phép mới có thể thay đổi thành phần chạy production; secret không bị nhúng vào mã hay artifact. | Review quyền triển khai, kiểm thử policy IaC, quét secret/dependency, kiểm chứng nguồn artifact và quy trình rollback. |

Một số mục tiêu **cắt ngang nhiều thành phần**: bảo vệ dữ liệu cá nhân, khóa bí mật, giám sát, khôi phục và quản trị cấu hình. Với mỗi mục tiêu như vậy, cần chỉ rõ **ai kiểm tra điều gì ở từng điểm**. “Identity Service đã xác thực” không miễn cho Order API nghĩa vụ phân quyền; “database đã mã hóa” không miễn cho ứng dụng nghĩa vụ hạn chế dữ liệu trả về; “Gateway rate-limit” không miễn cho worker nghĩa vụ chống tác vụ lặp.

### 4.1. Ví dụ chi tiết: phân quyền trên Order API

Giả sử API `GET /orders/{order_id}` nhận một định danh có thể đoán hoặc rò rỉ. Rủi ro là người dùng A gọi ID thuộc tenant B. Đặt mục tiêu:

**OBJ-ORDER-01 — Chống truy cập đơn hàng chéo tenant**

- **Thành phần/chủ sở hữu:** Order API / nhóm Order.
- **Tài sản/ranh giới:** dữ liệu đơn hàng; yêu cầu từ Gateway đi vào dịch vụ nghiệp vụ và truy vấn DB.
- **Điều kiện bất biến:** chỉ actor đã xác thực và có quyền trên đối tượng thuộc tenant phù hợp mới nhận được dữ liệu; đầu vào `tenant_id` tự khai từ client không được dùng làm căn cứ cấp quyền.
- **Phản ứng an toàn:** thiếu danh tính hoặc không đủ quyền phải bị từ chối; lỗi kiểm tra quyền không được khiến API trả dữ liệu mặc định.
- **Bằng chứng:** bộ integration test cho truy cập hợp lệ, không đăng nhập, người dùng cùng tenant nhưng thiếu quyền, truy cập chéo tenant, quyền vừa bị thu hồi và lỗi hệ thống chính sách.

Một luồng xử lý minh họa bằng **pseudocode**:

```python
def read_order(request, order_id):
    actor = authenticate_and_verify(request)
    if actor is None:
        raise Unauthorized()

    # tenant_id phải được lấy từ ngữ cảnh danh tính đã kiểm chứng.
    order = orders.find_one(
        order_id=order_id,
        tenant_id=actor.active_tenant_id
    )
    if order is None:
        raise NotFound()

    decision = authorization_policy.can_read_order(actor, order)
    if decision is not True:  # gồm DENY và lỗi/không xác định
        raise Forbidden()

    return serialize_only_allowed_fields(actor, order)
```

Đây là ví dụ cho trình tự **xác thực → giới hạn phạm vi dữ liệu → phân quyền đối tượng → lọc trường trả về**, không phải mã hoàn chỉnh để đưa thẳng vào production. Ngoài API này, mọi đường truy xuất khác như export, batch job, GraphQL resolver hoặc endpoint quản trị cũng phải được xem xét; nếu một đường bỏ qua kiểm tra thì objective vẫn thất bại.

### 4.2. Ví dụ chi tiết: Payment Worker và lỗi bất đồng bộ

Worker đọc thông điệp `PaymentRequested` từ queue. Trong mô hình giao nhận *at least once*, cùng một thông điệp có thể xuất hiện nhiều lần khi consumer lỗi hoặc timeout. Nếu chỉ “thử lại khi thất bại”, hệ thống có thể tạo hai lệnh thu tiền.

**OBJ-PAY-02 — Không tạo tác động tài chính trùng do xử lý lặp**

- Mỗi ý định thanh toán có một **business operation ID** ổn định; worker không dùng mã message mới để suy ra đó là giao dịch mới.
- Hệ thống lưu trạng thái idempotency một cách nhất quán và dùng khóa idempotency tương ứng khi nhà cung cấp hỗ trợ; xử lý cạnh tranh giữa nhiều worker.
- Khi chưa rõ đối tác đã xử lý hay chưa, worker phải đối soát trạng thái trước khi gửi lại một lệnh có nguy cơ tạo tác động mới.
- Test cần bao phủ gửi lặp, hai worker xử lý đồng thời, timeout sau khi đối tác đã nhận yêu cầu, retry sau restart và event sai quyền.

Thiết kế này gắn **toàn vẹn nghiệp vụ** với **phòng vệ chiều sâu**: kiểm tra quyền publisher/consumer, xác thực nguồn sự kiện, schema validation, idempotency và đối soát cùng bảo vệ một mục tiêu nhưng trước những kiểu lỗi khác nhau. Không nên hứa “exactly once” chỉ vì broker ghi nhận giao nhận một lần; hiệu ứng bên ngoài như thu tiền vẫn phải được bảo vệ riêng.

## 5. Quy trình thực hành để đặt và ưu tiên mục tiêu

### Bước 1. Lập bản đồ thành phần và trách nhiệm

Liệt kê các thành phần có thể triển khai hoặc cấu hình độc lập, các luồng dữ liệu, các tài sản quan trọng, danh tính sử dụng và người sở hữu. Bao gồm cả nơi thường bị bỏ qua: scheduler, admin dashboard, job di trú dữ liệu, object storage, webhook, log, backup và pipeline triển khai.

### Bước 2. Xác định rủi ro theo ranh giới tin cậy

Với từng điểm vào và quyền mà thành phần có, hỏi: “Nếu input bị làm giả, phụ thuộc bị lỗi, thông điệp bị lặp, hoặc quyền bị cấu hình quá rộng thì hậu quả nào xảy ra?” Chấm mức ưu tiên theo **tác động × khả năng xảy ra**, có xét mức phơi bày, độ nhạy dữ liệu và năng lực phát hiện/khôi phục. Ghi lại giả định quan trọng; không gán mọi rủi ro cùng một mức.

### Bước 3. Viết objective như một yêu cầu về hành vi

Mỗi objective phải có **mã ID, tài sản, tình huống đe dọa, bất biến an toàn và tiêu chí chấp nhận**. Dùng ngôn ngữ “không được”, “chỉ khi”, “khi thất bại phải” đối với điều kiện bảo mật; bổ sung ngưỡng định lượng nếu phù hợp. Tách một objective quá rộng thành các mục tiêu có thể kiểm chứng độc lập.

### Bước 4. Ánh xạ từ objective sang control

Chọn control dựa trên nguyên tắc thiết kế an toàn:

| Nguyên tắc | Tác động lên cách đặt và thực hiện objective |
| --- | --- |
| **Least privilege — đặc quyền tối thiểu** | Định rõ tập tài nguyên và thao tác hợp lệ cho từng danh tính, kể cả máy và pipeline; tránh quyền `*` hoặc tài khoản dùng chung. |
| **Secure by default — mặc định an toàn** | Quyền chưa được cấp phải là từ chối; tính năng nhạy cảm, cổng quản trị và đường debug cần mặc định đóng. |
| **Fail securely — lỗi theo hướng an toàn** | Lỗi xác thực/phân quyền không được biến thành cho phép; vẫn phải định nghĩa cách cung cấp thông báo lỗi và khả năng khôi phục hợp lý. |
| **Complete mediation — kiểm tra mọi lần truy cập** | Mọi đường vào tài nguyên phải được kiểm soát, kể cả cache, export, async consumer và API nội bộ. |
| **Defense in depth — phòng vệ chiều sâu** | Có nhiều lớp có chức năng bổ sung: Gateway giảm lạm dụng, API kiểm tra quyền nghiệp vụ, DB giới hạn danh tính và dữ liệu. |
| **Reduce attack surface — giảm bề mặt tấn công** | Chỉ phơi bày endpoint, port, thao tác và quyền thực sự cần; loại bỏ chức năng cũ và cấu hình thử nghiệm. |

Control cần phù hợp với mức đe dọa. Chẳng hạn yêu cầu MFA cho người quản trị tác động lớn có thể hợp lý hơn áp bừa một cơ chế quá nặng lên toàn bộ đường xử lý đọc thông thường. Nếu hai control phụ thuộc cùng một cấu hình sai, chúng có thể không tạo ra phòng vệ độc lập.

### Bước 5. Gắn phép kiểm chứng, người chịu trách nhiệm và ngưỡng chặn phát hành

Từ mỗi objective, tạo các acceptance criteria **dương tính** (người hợp lệ làm được việc) và **âm tính** (người sai quyền, input bất thường, phụ thuộc lỗi đều không làm lộ hoặc thay đổi trái phép). Kết hợp kiểm thử tự động, review threat model, kiểm tra cấu hình/IaC và kiểm thử khôi phục thực tế.

Ví dụ phân loại để ra quyết định:

- **Release blocker:** mục tiêu ngăn lộ dữ liệu giữa tenant, cấp quyền trái phép hoặc thu tiền trùng chưa đạt.
- **Cần xử lý có thời hạn:** thiếu cảnh báo cho một sự kiện có tác động vừa phải, đã có biện pháp bù trừ và chủ sở hữu rủi ro chấp nhận.
- **Theo dõi cải tiến:** tăng độ bao phủ test, tinh chỉnh thời gian giữ log hoặc diễn tập phục hồi theo chu kỳ.

Đây là cách phân loại minh họa; tổ chức phải dùng tiêu chuẩn chấp nhận rủi ro và trách nhiệm phê duyệt của mình. Một mục tiêu chưa đạt cần được ghi nhận rõ là **rủi ro còn lại**, chứ không tự động coi là “đã an toàn” vì đã triển khai một control.

### Bước 6. Xem lại objective khi kiến trúc thay đổi

Thêm endpoint, đổi quyền service account, gom/tách microservice, thay nhà cung cấp, thêm tenant, đổi cơ chế retry hoặc mở cổng quản trị đều có thể làm xuất hiện ranh giới tin cậy mới. Cập nhật mục tiêu và test cùng lúc với thay đổi thiết kế; đánh giá lại sau sự cố hoặc khi quan sát vận hành cho thấy giả định cũ không đúng.

## 6. Mẫu security objective có thể đưa vào tài liệu thiết kế

Dùng một mẫu ngắn, đủ để thiết kế, kiểm thử và vận hành cùng tham chiếu:

```text
ID / Mức ưu tiên:
Thành phần / Chủ sở hữu:
Tài sản & dữ liệu cần bảo vệ:
Điểm vào / Ranh giới tin cậy:
Tình huống đe dọa và hậu quả:
Security objective (điều kiện phải được giữ):
Giả định và phụ thuộc:
Control đề xuất & lớp bảo vệ bổ sung:
Acceptance criteria / Negative tests:
Bằng chứng (test, cấu hình, log, diễn tập):
Quyết định / Rủi ro còn lại / Ngày rà soát:
```

Ví dụ điền rút gọn cho dịch vụ định danh:

| Trường | Nội dung |
| --- | --- |
| ID / Ưu tiên | `OBJ-ID-01` / Cao |
| Thành phần | Identity Service / Nhóm Identity |
| Tài sản / Đe dọa | Phiên và định danh người dùng; token giả, hết hạn hoặc phát cho dịch vụ khác |
| Objective | Không chấp nhận token có chữ ký không hợp lệ, hết hạn hoặc không khớp `issuer`/`audience` kỳ vọng; tài khoản không được phép không thể đổi vai trò qua yêu cầu client |
| Control | Bộ xác minh token được cấu hình cố định thuật toán/issuer/audience, kiểm tra phiên và chính sách cấp quyền ở phía server |
| Acceptance criteria | Bộ kiểm thử với token hợp lệ, sửa chữ ký, hết hạn, sai issuer/audience và cập nhật quyền không được phép đều có kết quả đúng |
| Bằng chứng / Chủ sở hữu | Báo cáo integration test và rà soát cấu hình theo release; nhóm Identity xác nhận |

Một bảng theo dõi triển khai có thể thêm cột `Status` (Draft / Accepted / Verified / Risk accepted), nhưng **Verified** chỉ được dùng khi có bằng chứng phù hợp với tiêu chí. Nếu một control được dùng chung, chỉ rõ nhà cung cấp control và người kiểm tra khả năng hoạt động của nó.

## 7. Những lỗi thường gặp khi thiết lập security objective

**Lấy công nghệ làm mục tiêu.** “Dùng HTTPS, JWT và WAF” mô tả công cụ, không nói tài sản được bảo vệ trước rủi ro nào. Hãy ghi trước mục tiêu (ví dụ chống giả mạo danh tính, ngăn đọc trái quyền), sau đó chọn công nghệ và phép kiểm thử đáp ứng.

**Chỉ kiểm tra ở vành đai.** Nếu Gateway xác thực nhưng Order API tin hoàn toàn vào `user_id` hay `tenant_id` từ request thì truy cập đối tượng có thể vẫn bị sai. Mỗi thành phần phải kiểm tra điều kiện thuộc trách nhiệm của mình tại điểm sử dụng.

**Không xác định xử lý khi lỗi.** Nếu authorization provider timeout mà API tự coi là cho phép, mục tiêu bảo mật thất bại. Với thao tác nhạy cảm, phải đặt đường thất bại an toàn và thiết kế retry/quan sát sao cho sự cố không bị che giấu.

**Bỏ quên hệ thống phụ trợ.** Backup, log, CI/CD, queue và worker có thể mang dữ liệu hoặc đặc quyền tương đương dịch vụ chính. Chúng cần objective riêng theo mức phơi bày và hậu quả.

**Không có negative test.** Một bài kiểm thử “người A xem đơn của A thành công” không chứng minh rằng A không xem được đơn của B. Luôn kiểm tra trường hợp trái quyền, dữ liệu sai, input bị giả và phụ thuộc lỗi.

**Không gắn người chịu trách nhiệm hoặc không cập nhật.** Một bảng objective không có owner và bằng chứng sẽ nhanh chóng lỗi thời. Mục tiêu phải theo sát thay đổi quyền, luồng dữ liệu và phương thức triển khai.

## 8. Bài tập áp dụng

Một nền tảng học trực tuyến có ba thành phần: `Course API` trả nội dung khóa học, `Enrollment Service` quản lý quyền đăng ký, và `Video CDN` phân phối nội dung. Người chưa mua khóa học có thể biết URL video từ người đã mua.

**Yêu cầu:** Với *mỗi* thành phần, xác định một tài sản, một tình huống đe dọa, một security objective và ít nhất hai kiểm thử (một hợp lệ, một trái quyền). Làm rõ ranh giới tin cậy từ trình duyệt đến CDN và cách xử lý khi Enrollment Service tạm thời không đáp ứng.

**Gợi ý đáp án:**

| Thành phần | Objective cần đạt | Phép kiểm thử cốt lõi |
| --- | --- | --- |
| Course API | Chỉ trả metadata/nội dung hạn chế khi người dùng có quyền với khóa học; không tin mã khóa học hoặc trạng thái “đã mua” do client tự gửi. | Người đã đăng ký đọc được; người chưa đăng ký bị từ chối ở các endpoint bảo vệ. |
| Enrollment Service | Chỉ trạng thái đăng ký hợp lệ, đã được xác minh ở phía server mới tạo quyền truy cập; lỗi tra cứu không tự biến thành quyền cho phép. | Trạng thái đăng ký hợp lệ được công nhận; yêu cầu giả mạo hoặc lỗi kiểm chứng không cấp quyền. |
| Video CDN / dịch vụ cấp URL | Việc biết URL thô không đủ để truy cập video được bảo vệ; quyền cấp phát và thời hạn truy cập phải bị giới hạn phù hợp. | URL/hình thức cấp quyền hợp lệ phát được; URL hết hạn, sai khóa hoặc không có quyền bị từ chối. |

Một giải pháp có thể dùng token/URL ký ngắn hạn và kiểm soát quyền tại thời điểm cấp phát; thời hạn, khả năng thu hồi và cách chặn chia sẻ cần được lựa chọn theo rủi ro thực tế. CDN không nên được giả định là tự hiểu quyền enrollment của ứng dụng. Bài tập này cho thấy một yêu cầu cấp hệ thống (“chỉ người có quyền xem video”) phải được phân rã thành trách nhiệm cụ thể ở nhiều thành phần và kiểm thử theo **toàn bộ đường đi dữ liệu**.

## 9. Checklist trước khi chốt thiết kế

- [ ] Mỗi thành phần và các luồng phụ trợ quan trọng đều có owner, tài sản và điểm vào rõ ràng.
- [ ] Các ranh giới tin cậy, danh tính và quyền đặc quyền đã được chỉ ra trên sơ đồ luồng dữ liệu.
- [ ] Mục tiêu quan trọng có ID, tình huống đe dọa, bất biến an toàn và mức ưu tiên theo rủi ro.
- [ ] Mỗi mục tiêu ánh xạ được đến control cụ thể, nơi thực thi và lớp phòng vệ bổ sung.
- [ ] Quy tắc mặc định từ chối, xử lý lỗi, thu hồi quyền và dữ liệu/secret nhạy cảm đã được cân nhắc.
- [ ] Có acceptance criteria cùng test hợp lệ, trái quyền, lỗi phụ thuộc và trường hợp lặp/bất thường phù hợp.
- [ ] Có bằng chứng, người xác nhận, tình trạng hoàn thành và cách ghi nhận rủi ro còn lại.
- [ ] Thay đổi kiến trúc hoặc phát hành mới có điểm kiểm tra để rà soát objective.

**Kết quả mong đợi của bước này** là một bản đồ truy vết rõ ràng: *yêu cầu bảo mật hệ thống → thành phần chịu trách nhiệm → security objective → control → kiểm thử/bằng chứng*. Nhờ đó đội phát triển có thể tranh luận về quyết định kiến trúc bằng điều kiện bảo vệ cụ thể, phát hiện lỗ hổng trách nhiệm giữa các dịch vụ và biết chính xác thế nào là “đạt yêu cầu” trước khi triển khai.
